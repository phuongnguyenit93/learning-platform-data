# DISCARD và hủy giao dịch chưa thực thi trong Redis

Một chương trình có thể bắt đầu xây dựng một giao dịch Redis, đưa nhiều lệnh vào hàng đợi, rồi phát hiện điều kiện nghiệp vụ không còn hợp lệ: người dùng đã hủy đơn hàng, dữ liệu kiểm tra đầu vào thất bại, hoặc worker không thể tiếp tục xử lý. Nếu các lệnh **chưa được thực thi**, ứng dụng cần một cách hủy toàn bộ phần công việc đã chuẩn bị mà không vô tình ghi dữ liệu. Trong Redis, lệnh dùng cho tình huống này là **`DISCARD`**.

Bài học thuộc chương **Giao dịch và đồng thời** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Các ví dụ áp dụng vào String, Hash, bộ đếm, TTL, hệ thống cache và ứng dụng Java; đồng thời làm rõ giới hạn với Redis Cluster, replication, persistence và xử lý lỗi. Trọng tâm không chỉ là nhớ cú pháp `DISCARD` mà còn là hiểu **ranh giới thời điểm có thể hủy**, mối liên hệ giữa `MULTI`, `EXEC`, `WATCH` và vòng đời kết nối Redis.

**Mục tiêu học tập:**

1. Mô tả chính xác vòng đời giao dịch Redis: `MULTI` → `QUEUED` → `EXEC` hoặc `DISCARD`.
2. Dùng `DISCARD` để bỏ toàn bộ lệnh đang chờ **trên đúng kết nối**, và hiểu việc xóa trạng thái `WATCH`.
3. Phân biệt hủy trước `EXEC` với rollback sau khi lệnh đã thực thi.
4. Phân tích lỗi lúc xếp hàng, lỗi lúc chạy trong `EXEC` và tình huống optimistic locking bị xung đột.
5. Viết luồng xử lý hủy an toàn trong Java, kể cả connection pool, timeout và trạng thái commit không chắc chắn.
6. Kiểm tra bằng `redis-cli` và thiết kế ứng dụng có idempotency, retry, giám sát và xử lý lỗi nhất quán.

## 1. Cơ chế giao dịch Redis: xếp hàng trước, thực thi sau

Redis hỗ trợ transaction bằng:

```text
MULTI
<command 1>
<command 2>
...
EXEC
```

Sau `MULTI`, các lệnh bình thường hợp lệ được **xếp vào hàng đợi giao dịch** thay vì được thực thi ngay. Trong `redis-cli` tương tác, chúng thường nhận phản hồi `QUEUED`. Khi client gửi `EXEC`, Redis thực thi các lệnh đã xếp hàng theo thứ tự, không cho lệnh của client khác chen vào giữa quá trình thực thi đó trên primary.

Ví dụ:

```redis
MULTI
SET lab:txn:002:state ready
INCR lab:txn:002:counter
EXEC
```

Phản hồi điển hình (trong **một kết nối tương tác**):

```text
OK
QUEUED
QUEUED
1) OK
2) (integer) 1
```

Các lệnh `SET` và `INCR` chỉ tác động lên dữ liệu **sau `EXEC`**. `EXEC` trả kết quả của từng lệnh; thứ tự trong phản hồi tương ứng thứ tự đã xếp hàng. Nếu dùng Redis client khác, cách hiển thị RESP2/RESP3 có thể khác nhưng ngữ nghĩa tương tự.

### 1.1. Phân biệt trạng thái của từng thời điểm

| Thời điểm | Trạng thái | Dữ liệu từ các lệnh đang chờ đã đổi chưa? |
| --- | --- | --- |
| Trước `MULTI` | Kết nối ở chế độ thường | Lệnh bình thường chạy ngay |
| Ngay sau `MULTI` | Đang ở chế độ transaction | Chưa, nếu chưa có lệnh giao dịch được thực thi |
| Sau một hoặc nhiều phản hồi `QUEUED` | Lệnh đã được ghi vào hàng đợi | **Chưa** |
| Sau `DISCARD` thành công | Hàng đợi bị bỏ, rời transaction | **Không có thay đổi từ hàng đợi** |
| Sau `EXEC` | Hàng đợi được thực thi | Có thể đã có thay đổi |

**Điểm quan trọng:** `MULTI` không tự tạo một snapshot bất biến cho các lệnh GET đã xếp hàng và cũng không giữ khóa trên các key trong suốt thời gian client chuẩn bị transaction. Những client khác **vẫn có thể ghi dữ liệu trước khi `EXEC` bắt đầu**.

## 2. DISCARD là gì và cú pháp chính xác

Cú pháp:

```text
DISCARD
```

`DISCARD` không nhận đối số. Khi kết nối đang ở chế độ transaction sau `MULTI`:

1. Redis **bỏ tất cả lệnh đã xếp hàng** của transaction đó.
2. Kết nối **thoát khỏi chế độ transaction**, trở lại chế độ xử lý lệnh bình thường.
3. Redis **bỏ theo dõi các key đã `WATCH`** trên kết nối đó.
4. Lệnh trả `OK` nếu hủy thành công.

**Không phải rollback:** `DISCARD` chỉ hủy **lệnh chưa được thực thi trong hàng đợi của transaction đang mở**. Nó không hoàn tác những lệnh đã chạy **trước `MULTI`**, không hoàn tác transaction đã `EXEC` và không đảo ngược thay đổi do client khác tạo ra.

### 2.1. Hình dung vòng đời

```mermaid
flowchart TD
    A["Kết nối ở chế độ bình thường"] -->|"MULTI"| B["Transaction đang mở"]
    B -->|"Lệnh hợp lệ"| Q["QUEUED: chưa thực thi"]
    Q -->|"Lệnh tiếp theo"| Q
    Q -->|"DISCARD"| D["Bỏ toàn bộ hàng đợi; bỏ WATCH"]
    D --> N["Trở lại chế độ bình thường"]
    Q -->|"EXEC"| E["Thử thực thi transaction"]
    E --> R["Đã kết thúc transaction; có thể đã ghi dữ liệu"]
    R -->|"DISCARD"| Err["Lỗi: không có MULTI để hủy"]
```

Trong một số tình huống, transaction có thể được mở bằng `MULTI` rồi `DISCARD` ngay mà không có lệnh nào được xếp hàng; việc hủy vẫn hợp lệ và giúp đưa kết nối trở lại trạng thái thường.

## 3. Ví dụ tối giản: hủy hai lệnh ghi chưa thực thi

**Chuẩn bị dữ liệu ngoài transaction** (có thể gửi từng lệnh `redis-cli`):

```bash
redis-cli DEL lab:txn:002:balance lab:txn:002:status
redis-cli SET lab:txn:002:balance 100
redis-cli SET lab:txn:002:status initial
```

Sau đó mở **một phiên `redis-cli` tương tác**:

```bash
redis-cli
```

Trong chính phiên đó, gửi liên tiếp:

```redis
MULTI
DECRBY lab:txn:002:balance 30
SET lab:txn:002:status changed
DISCARD
GET lab:txn:002:balance
GET lab:txn:002:status
```

Phản hồi khái quát:

```text
OK
QUEUED
QUEUED
OK
"100"
"initial"
```

Kết quả chứng minh:

- `DECRBY` chưa chạy, số dư vẫn là `100`.
- `SET` chưa chạy, trạng thái vẫn là `initial`.
- `DISCARD` bỏ **cả hai** lệnh; không cần hủy từng lệnh riêng.
- Hai lệnh `GET` sau `DISCARD` chạy **bình thường**, không trả `QUEUED`.

**Tại sao phải dùng cùng một phiên Redis CLI?** `MULTI`/`DISCARD` là trạng thái **theo kết nối**, không lưu thành transaction có tên toàn cục. Nếu chạy `redis-cli MULTI` rồi mở một tiến trình `redis-cli SET ...` riêng và cuối cùng `redis-cli DISCARD` riêng, mỗi tiến trình tạo kết nối khác nhau; ví dụ sẽ không tạo được cùng một transaction.

### 3.1. Tự kiểm chứng bằng client thứ hai

Mở terminal B trong lúc terminal A đã gửi hai lệnh ghi và **chưa** gửi `DISCARD`:

```bash
redis-cli GET lab:txn:002:balance
redis-cli GET lab:txn:002:status
```

Terminal B vẫn thấy `100` và `initial` nếu không có tác động khác, vì các lệnh ghi của terminal A vẫn đang **QUEUED**. Gửi `DISCARD` ở A cũng không làm thay đổi dữ liệu nhìn thấy từ B.

## 4. DISCARD không thực thi một phần hàng đợi

Giả sử transaction gồm nhiều lệnh:

```redis
MULTI
HSET lab:txn:002:order status paid
INCR lab:txn:002:processed-count
SET lab:txn:002:cache invalid
DISCARD
```

Không có lệnh nào trong ba lệnh đã xếp hàng được thực thi. `DISCARD` **không** có cú pháp “bỏ lệnh thứ hai nhưng giữ lệnh thứ nhất”, không cho chọn một tập con của hàng đợi.

Nếu muốn thay đổi transaction trước khi commit:

1. Hủy toàn bộ bằng `DISCARD`.
2. Kiểm tra điều kiện nghiệp vụ mới ở ứng dụng.
3. Nếu còn hợp lệ, mở `MULTI` **mới**, rồi xếp lại các lệnh phù hợp.

Tránh cố xây “undo” bằng một loạt lệnh ngược như `INCR` sau `DECR`, vì transaction chưa thực thi thì **không có gì cần hoàn tác**. Nếu đã thực thi, những lệnh đảo chiều không tự khôi phục dữ liệu trước đó trong mọi trường hợp và có thể xung đột với client khác.

## 5. DISCARD khác EXEC, WATCH và UNWATCH như thế nào?

| Lệnh | Khi dùng | Tác động chính |
| --- | --- | --- |
| `MULTI` | Bắt đầu transaction trên một kết nối | Các lệnh phù hợp tiếp theo được queue |
| `EXEC` | Sau `MULTI` | Thực thi các lệnh đã queue theo thứ tự, rồi kết thúc transaction |
| **`DISCARD`** | Sau `MULTI`, trước `EXEC` | Bỏ hàng đợi, kết thúc transaction, bỏ WATCH |
| `WATCH key ...` | **Trước** `MULTI` | Theo dõi key để `EXEC` có thể hủy khi key bị thay đổi |
| `UNWATCH` | Khi muốn bỏ theo dõi key | Xóa tập key đang WATCH mà không yêu cầu hủy một transaction đã queue |

Một vài quy tắc:

- `DISCARD` **chỉ có ý nghĩa khi kết nối đang trong `MULTI`**. Nếu chưa gọi `MULTI`, Redis trả lỗi `ERR DISCARD without MULTI`.
- `EXEC` và `DISCARD` là **hai nhánh kết thúc khác nhau**, không thể dùng lần lượt để “commit rồi hủy”.
- `UNWATCH` không thay thế `DISCARD` để bỏ một hàng đợi transaction đang mở.
- `WATCH` phải được dùng **trước `MULTI`**; không dùng `WATCH` như một điều kiện mới giữa các lệnh đã QUEUED.
- `EXEC` hoặc `DISCARD` đều giải phóng theo dõi `WATCH` của transaction tương ứng.

### 5.1. Hủy WATCH khi chưa MULTI

Ví dụ trên một kết nối tương tác:

```redis
WATCH lab:txn:002:balance
GET lab:txn:002:balance
UNWATCH
```

Nếu **chưa gọi `MULTI`**, cách bỏ việc theo dõi `WATCH` đúng là `UNWATCH`. Gọi `DISCARD` ở tình huống đó **không** thành công vì không có transaction đang mở.

### 5.2. Hủy cả transaction và WATCH

```redis
WATCH lab:txn:002:balance
MULTI
SET lab:txn:002:balance 200
DISCARD
```

Sau `DISCARD`, Redis không còn hàng đợi `SET` và không còn WATCH đang hoạt động trên kết nối. Nếu mở một transaction mới ngay sau đó mà không `WATCH` lại, transaction mới **không** được bảo vệ bởi WATCH trước đó.

## 6. WATCH và optimistic locking: khi nào DISCARD hữu ích?

`WATCH` là cơ chế **optimistic locking** của Redis: thay vì khóa key rồi cấm mọi client ghi, Redis theo dõi thay đổi và kiểm tra tại `EXEC`. Nếu một watched key bị thay đổi trước `EXEC`, transaction sẽ **không chạy** và `EXEC` trả **null reply** (theo RESP/client tương ứng).

Ví dụ mua một vé còn lại:

```text
WATCH tickets:remaining
GET tickets:remaining           # đọc ngoài MULTI để quyết định
<ứng dụng xác thực điều kiện>
MULTI
DECR tickets:remaining
EXEC
```

Nếu điều kiện nghiệp vụ **không còn đúng trước lúc bắt đầu transaction**, ứng dụng có hai trường hợp:

1. **Chưa `MULTI`:** gọi `UNWATCH` để bỏ optimistic lock.
2. **Đã `MULTI` và xếp lệnh:** gọi `DISCARD` để hủy hàng đợi **và bỏ WATCH**.

### 6.1. Hai terminal minh họa xung đột WATCH

Chuẩn bị:

```bash
redis-cli SET lab:txn:002:watched 10
```

**Terminal A**, trong một phiên `redis-cli`:

```redis
WATCH lab:txn:002:watched
GET lab:txn:002:watched
MULTI
SET lab:txn:002:watched 9
```

**Terminal B**, gửi trước khi A gọi `EXEC`:

```bash
redis-cli SET lab:txn:002:watched 20
```

**Terminal A** tiếp tục:

```redis
EXEC
```

`EXEC` trả null vì watched key đã bị thay đổi. Lệnh `SET ... 9` của A **không được thực thi**; giá trị hiện tại do B ghi là `20`, nếu không có thao tác khác. Sau `EXEC`, transaction đã kết thúc; nếu A gọi `DISCARD` sẽ nhận lỗi “without MULTI”, không phải là một lần hủy bổ sung.

**Phân biệt:** đây là **abort do WATCH khi `EXEC`**, không phải client chủ động gọi `DISCARD`. Hai đường dẫn đều dẫn tới “lệnh đã queue không được chạy”, nhưng kết quả và quyết định retry khác nhau.

### 6.2. Điều kiện đã sai ngay từ đầu

Nếu A gọi `WATCH` và đọc thấy `tickets:remaining = 0`, tốt nhất là **không mở MULTI**, dùng `UNWATCH` và trả kết quả “hết vé”. Nếu logic đã mở MULTI trước khi phát hiện ràng buộc thất bại, `DISCARD` là thao tác hủy thích hợp.

Không dùng `WATCH` một mình để thay thế giao dịch DB hay để bảo đảm tính đúng đắn xuyên nhiều hệ thống. Nó chỉ có hiệu lực trên các key Redis đã theo dõi và **trên kết nối cụ thể**.

## 7. Ranh giới quan trọng: lệnh QUEUED và lệnh đã chạy

Xét hai chuỗi thao tác:

**A. Hủy trước EXEC:**

```redis
MULTI
SET lab:txn:002:flag active
DISCARD
```

Redis **không ghi** `flag=active` từ hàng đợi.

**B. EXEC trước rồi mới hủy:**

```redis
MULTI
SET lab:txn:002:flag active
EXEC
DISCARD
```

`EXEC` đã thực thi `SET`. `DISCARD` tiếp theo trả lỗi vì không có `MULTI`; `flag` vẫn là `active`.

### 7.1. Các lệnh trước MULTI không bị hoàn tác

```redis
SET lab:txn:002:outside committed
MULTI
SET lab:txn:002:inside pending
DISCARD
GET lab:txn:002:outside
GET lab:txn:002:inside
```

Kết quả:

- `outside` giữ giá trị `committed` vì `SET` đó chạy **trước `MULTI`**.
- `inside` không có giá trị mới từ lệnh `SET` đã bị hủy.

Điều này quan trọng nếu ứng dụng Java đã ghi log, gửi HTTP request, trừ tiền ở hệ thống khác hoặc cập nhật DB **trước khi gọi `DISCARD`**. `DISCARD` không có quyền đảo ngược những tác động bên ngoài Redis.

## 8. Lỗi xảy ra khi xếp hàng: transaction có thể bị abort tại EXEC

Một lỗi phổ biến là nhầm **lệnh đã QUEUED** với **lệnh không hợp lệ ngay lúc gửi**.

Sau `MULTI`, Redis kiểm tra một số lỗi như cú pháp/số lượng đối số ngay khi client gửi lệnh. Ví dụ:

```redis
MULTI
SET lab:txn:002:good queued
SET lab:txn:002:missing-value
EXEC
```

Lệnh `SET` thiếu giá trị nên có thể trả lỗi số đối số **ngay lúc queue**, thay vì `QUEUED`. Trong Redis hiện đại, transaction được đánh dấu lỗi và `EXEC` sẽ báo **`EXECABORT`**, không thực thi bất kỳ lệnh nào đã queue trong transaction đó.

### 8.1. Chủ động DISCARD khi thấy queue-time error

Nếu ứng dụng phát hiện phản hồi queue-time error **trước khi gửi EXEC**, có thể hủy chủ động:

```redis
MULTI
SET lab:txn:002:good queued
SET lab:txn:002:missing-value
DISCARD
```

`DISCARD` dọn hàng đợi và trạng thái transaction, không cần cố `EXEC` một transaction đã được biết là không hợp lệ.

**Lưu ý về client:** thư viện có thể biến lỗi khi queue thành exception. Một số client vẫn đang giữ cùng kết nối trong trạng thái transaction. Mã ứng dụng cần đường cleanup rõ ràng để tránh để một connection đang `MULTI` quay về pool.

### 8.2. Không nhất thiết là “Redis tự thực thi một phần trước khi báo lỗi”

Lỗi queue-time không có nghĩa các lệnh `QUEUED` trước đó đã chạy. Chúng vẫn chỉ là hàng đợi chưa được thực thi. `DISCARD` không làm phép rollback; nó bỏ hàng đợi và đặt lại trạng thái.

## 9. Lỗi runtime trong EXEC: vì sao DISCARD không rollback?

Một lệnh có thể **hợp lệ khi xếp hàng** nhưng gặp lỗi **chỉ lúc thực thi**, chẳng hạn thao tác List trên một key hiện là String. Redis transaction **không có rollback tổng quát theo nghĩa SQL** cho các lỗi runtime này.

Ví dụ:

```redis
MULTI
SET lab:txn:002:marker written
LPUSH lab:txn:002:marker item
EXEC
```

Phản hồi khái quát:

```text
OK
QUEUED
QUEUED
1) OK
2) (error) WRONGTYPE Operation against a key holding the wrong kind of value
```

`SET` đã chạy thành công và key `marker` có giá trị String `written`. `LPUSH` lỗi vì nó yêu cầu List. Redis **không tự xóa thay đổi của `SET`** khi một lệnh khác trong `EXEC` thất bại.

Sau khi `EXEC` kết thúc:

- `DISCARD` **không thể** lấy lại trạng thái trước `EXEC`.
- Ứng dụng phải kiểm tra **từng kết quả của các lệnh** thay vì chỉ coi một phản hồi `EXEC` là “toàn bộ thành công”.
- Muốn duy trì bất biến nghiệp vụ phức tạp, nên kiểm tra trước, dùng lệnh Redis chuyên dụng, Lua/Redis Function hoặc thiết kế DB/transaction phù hợp, không trông chờ rollback từ `MULTI`.

| Lỗi | Xảy ra lúc nào? | Kết quả thường thấy | Có thể chủ động DISCARD trước EXEC? |
| --- | --- | --- | --- |
| Sai số đối số, tên lệnh không hợp lệ | Khi gửi để queue | Lỗi ngay; `EXECABORT` nếu vẫn EXEC | **Có**, khi MULTI vẫn đang mở |
| `WATCH` bị xung đột | Tại `EXEC` | Null reply, không chạy hàng đợi | Hủy trước EXEC cũng được, nhưng sau EXEC không cần |
| `WRONGTYPE` của lệnh hợp lệ | Khi các lệnh chạy trong `EXEC` | Lỗi ở một phần tử phản hồi; lệnh khác có thể đã chạy | **Không**, vì đã EXEC |
| Client mất kết nối sau khi gửi `EXEC` | Không rõ thời điểm thực thi | Outcome có thể không chắc chắn | Không thể coi DISCARD là rollback |

## 10. Lệnh GET được queue không trả dữ liệu để ra quyết định tại client

Ví dụ:

```redis
MULTI
GET lab:txn:002:balance
SET lab:txn:002:balance 0
EXEC
```

Lệnh `GET` trong transaction sẽ trả **`QUEUED` ngay lúc gửi**. Giá trị thực tế của `GET` chỉ xuất hiện trong mảng kết quả của `EXEC`. Do đó ứng dụng **không thể** dùng kết quả `GET` đã queue để tính giá trị `SET` tiếp theo **ở phía client trong cùng MULTI**.

Nếu cần “đọc giá trị, tính toán, rồi quyết định ghi”:

- Với phép tăng giảm thuần túy, dùng lệnh nguyên tử `INCR`/`DECR`/`HINCRBY` thay vì tách `GET` và `SET`.
- Với kiểm tra phiên bản trên Redis, có thể dùng `WATCH` + đọc trước `MULTI` + `EXEC`; nếu xung đột thì retry theo ngân sách.
- Với điều kiện phức tạp phải kiểm tra và ghi **trên server** trong một lần, dùng Lua hoặc Redis Function phù hợp, tránh script chạy quá lâu.
- Với nhiều hệ thống dữ liệu độc lập, cần thiết kế transaction và idempotency liên hệ nguồn sự thật tương ứng.

### 10.1. Tại sao WATCH và DISCARD thường đi cùng nhau?

Một luồng quyết định trước commit:

```text
WATCH inventory:sku42
stock = GET inventory:sku42
if stock <= 0:
    UNWATCH                  # chưa MULTI: chỉ bỏ WATCH
    return OUT_OF_STOCK

MULTI
DECR inventory:sku42
HSET reservations:<id> status reserved
if applicationPreCommitCheckFails:
    DISCARD                  # đã MULTI: bỏ hàng đợi và WATCH
    return CANCELED

reply = EXEC
if reply is null:
    return CONFLICT_RETRYABLE
return inspectReplies(reply)
```

Đây là **pseudocode**, không phải một script Redis chạy nguyên xi. Nó minh họa ranh giới: ứng dụng phải quyết định hủy **trước `EXEC`**, và điều kiện `WATCH` bảo vệ khỏi xung đột khi commit. Trong Redis Cluster, các key tham gia transaction đa-key phải được bố trí cùng hash slot.

## 11. DISCARD có phạm vi theo kết nối, không theo tên transaction

Redis không nhận cú pháp như:

```text
DISCARD transactionId
DISCARD order:42
```

`DISCARD` chỉ tác động đến **transaction đang mở trên chính connection gửi lệnh**. Mọi client khác có trạng thái transaction riêng.

### 11.1. Ví dụ hai client độc lập

**Client A:**

```redis
MULTI
SET lab:txn:002:a pending
```

**Client B:**

```redis
MULTI
SET lab:txn:002:b pending
DISCARD
```

Nếu client A tiếp tục `EXEC`, lệnh `SET ... a` của A vẫn được thực thi. `DISCARD` của B **không thể hủy transaction của A**, dù hai client cùng kết nối đến một Redis server.

### 11.2. Tác động tới connection pooling

Trong Java, một pool có thể cấp nhiều kết nối Redis. Nếu ứng dụng gọi:

```text
connection-1: MULTI
connection-1: SET key value  -> QUEUED
connection-2: DISCARD        -> ERR DISCARD without MULTI
```

Transaction trên `connection-1` **vẫn đang mở**. Vì thế, mã thư viện phải **ghim transaction vào cùng một kết nối** hoặc dùng API transaction/session thích hợp; không gửi từng bước qua các lời gọi độc lập mà không có bảo đảm connection affinity.

Không để một kết nối còn trạng thái `MULTI` lọt về pool: request sau có thể nhận `QUEUED` một cách khó hiểu, hoặc queue dữ liệu vào transaction sai. Client/driver cần xử lý cleanup và loại bỏ connection hỏng khi không thể xác nhận nó đã trở lại trạng thái thường.

## 12. Khi client mất kết nối trong khi transaction đang mở

Cần phân biệt **trước** và **sau** thời điểm gửi `EXEC`:

### 12.1. Kết nối bị đóng trước EXEC

Nếu client đã `MULTI` và queue các lệnh nhưng **chưa gửi `EXEC`**, khi server nhận thấy kết nối bị đóng, trạng thái transaction gắn với kết nối đó sẽ bị loại bỏ. Các lệnh đang queue không được commit chỉ vì client biến mất.

```mermaid
sequenceDiagram
    participant A as Java client
    participant R as Redis primary
    A->>R: MULTI
    R-->>A: OK
    A->>R: SET k v
    R-->>A: QUEUED
    A-xR: Mất kết nối trước EXEC
    Note over R: Hủy trạng thái giao dịch trên kết nối đã mất
    Note over R: SET k v chưa chạy
```

Tuy nhiên, ứng dụng không nên coi **mất kết nối** là cơ chế hủy ưu tiên. Nếu kết nối vẫn sống nhưng bị timeout ở client và bị trả về pool sai cách, trạng thái có thể gây lỗi tiếp. Khi còn khả năng, hãy `DISCARD` chủ động và xác nhận kết quả.

### 12.2. Kết nối bị mất khi hoặc sau khi gửi EXEC

```mermaid
sequenceDiagram
    participant A as Java client
    participant R as Redis
    A->>R: MULTI
    A->>R: SET order:42 paid
    R-->>A: QUEUED
    A->>R: EXEC
    R->>R: Có thể đã thực thi transaction
    R-xA: Phản hồi bị mất trên mạng
    Note over A: Không biết chắc EXEC đã chạy hay chưa
```

Nếu timeout sau khi gửi `EXEC`, transaction **có thể đã commit** dù Java không nhận được phản hồi. Không được gửi `DISCARD` trên một kết nối mới rồi kết luận “đã rollback”. Trong trường hợp này, cần **reconcile** từ nguồn trạng thái đáng tin cậy và dùng idempotency/event ID để giảm nguy cơ tác động trùng khi retry.

### 12.3. Mối liên hệ với timeout và retry

| Tình huống | Quyết định phù hợp |
| --- | --- |
| Ứng dụng phát hiện lỗi trước `MULTI` | Không mở transaction |
| Lệnh đang `QUEUED` và kết nối còn hoạt động | `DISCARD`, kiểm tra `OK` |
| Kết nối đã đóng trước khi gửi `EXEC` | Transaction chưa thực thi, cleanup kết nối |
| `EXEC` được gửi nhưng phản hồi không chắc chắn | Đánh dấu outcome **UNKNOWN**, reconcile/idempotency |
| `EXEC` đã trả thành công nhưng một phần tử có lỗi runtime | Không rollback bằng DISCARD; xử lý kết quả từng lệnh |

## 13. Spring Data Redis: ví dụ hủy trên cùng RedisConnection

Trong Java, có thể dùng Lettuce, Jedis hoặc Spring Data Redis. Để giải thích rõ kết nối, ví dụ sau dùng `StringRedisTemplate` và `RedisCallback` trực tiếp thao tác trên **cùng `RedisConnection`** được cung cấp cho callback.

```java
import java.nio.charset.StandardCharsets;
import java.util.List;

import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisTransactionDemo {
    private final StringRedisTemplate redis;

    public RedisTransactionDemo(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    public List<Object> commitOrCancel(boolean approved) {
        return redis.execute((RedisCallback<List<Object>>) connection -> {
            boolean multiStarted = false;
            boolean execAttempted = false;
            try {
                connection.multi();
                multiStarted = true;

                // Khi MULTI đang mở, lệnh được queue.
                connection.stringCommands().set(
                    utf8("lab:txn:002:java-state"), utf8("ready"));
                connection.stringCommands().incr(
                    utf8("lab:txn:002:java-count"));

                if (!approved) {
                    connection.discard();
                    multiStarted = false;
                    return null; // Hủy theo quyết định ứng dụng.
                }

                execAttempted = true;
                List<Object> replies = connection.exec();
                multiStarted = false;
                return replies;
            } catch (RuntimeException ex) {
                if (multiStarted) {
                    try {
                        // Chỉ cleanup best-effort. Nếu EXEC đã được gửi,
                        // DISCARD không thể được coi là rollback.
                        connection.discard();
                    } catch (RuntimeException cleanupFailure) {
                        ex.addSuppressed(cleanupFailure);
                    }
                }
                if (execAttempted) {
                    // Ngoài ví dụ: đánh dấu trạng thái commit UNKNOWN
                    // và reconcile; không retry mù.
                }
                throw ex;
            }
        });
    }
}
```

**Giới hạn của đoạn mã minh họa:**

- Kết quả `null` ở ví dụ **được dùng để biểu thị “đã hủy” do code tự quy ước**; trong hệ thống thật, nên dùng enum hoặc kiểu `TransactionOutcome` rõ ràng, tránh nhầm với null do `WATCH` abort hoặc pipeline.
- `connection.stringCommands().set(...)` và `incr(...)` là cách gửi lệnh qua connection; phản hồi khi queue **không phải giá trị cuối**.
- Sau `connection.exec()`, phải kiểm tra **các phần tử `replies`** để phát hiện lỗi runtime. `replies` không có nghĩa tất cả bước nghiệp vụ đều thành công.
- Nếu `EXEC` đã được gửi nhưng mất kết nối, việc gọi `discard()` trong `catch` chỉ là **cleanup best-effort** trên connection còn dùng được; **không chứng minh rollback**.
- Trong production, nên dùng API transaction chuyên dụng của client, quản lý connection pool/exception theo phiên bản và đóng/loại bỏ kết nối có trạng thái không xác định thay vì cố tái sử dụng.

### 13.1. SessionCallback và connection affinity

Với API cấp cao hơn của `RedisTemplate`, `SessionCallback` thường được dùng để gom `multi()`, các lệnh queue, `exec()` hoặc `discard()` trong một session kết nối.

```java
// Pseudocode định hướng cấu trúc; thay bằng API generics đúng
// của phiên bản Spring Data Redis đang sử dụng.
redisTemplate.execute(sessionCallback(operations -> {
    operations.multi();
    try {
        operations.opsForValue().set("key1", "value1");
        if (!businessCheck()) {
            operations.discard();
            return Cancelled;
        }
        return inspectExec(operations.exec());
    } catch (Exception ex) {
        cleanupOpenTransactionIfPossible();
        throw ex;
    }
}));
```

Ví dụ này là **pseudocode**, không phải mã Java có thể copy/compile trực tiếp: `sessionCallback`, `Cancelled`, `businessCheck`, `inspectExec` và `cleanupOpenTransactionIfPossible` là những thành phần ứng dụng cần tự xây.

**Không hiểu nhầm Spring `@Transactional`:** một transaction ở JDBC hoặc JPA **không tự biến** `MULTI`/`EXEC` của Redis và SQL transaction thành một distributed transaction có rollback chung. Nếu có thao tác trên cả DB và Redis, hãy thiết kế giao tiếp bằng outbox, idempotency, compensation hoặc một mô hình nhất quán phù hợp.

## 14. Cơ chế bảo vệ kết nối và lỗi cleanup trong ứng dụng

Một transaction có thể được mở, nhưng mã gặp exception **trước `DISCARD` hoặc `EXEC`**:

```text
MULTI
SET key1 value1  -> QUEUED
Java exception   -> hàm thoát sớm
(không DISCARD, không EXEC)
```

Nếu connection vẫn được tái sử dụng mà không được reset, lệnh tiếp theo có thể bị queue trái ý muốn. Vì vậy ứng dụng phải có chính sách:

1. **Gắn transaction với một connection/session** từ đầu đến lúc kết thúc.
2. Ở nhánh hủy, gửi `DISCARD` và xác nhận thành công.
3. Ở nhánh lỗi trước `EXEC`, cố gắng cleanup bằng `DISCARD`; nếu không xác nhận được trạng thái connection, **loại bỏ kết nối khỏi pool** theo cơ chế client.
4. Ở nhánh `EXEC` đã được gửi, xử lý outcome không chắc chắn tách biệt với cleanup.
5. Không tái gửi một transaction quan trọng mà không có idempotency.
6. Ghi metric về `EXEC` thành công, `DISCARD` chủ động, abort do WATCH, EXECABORT và lỗi runtime.

### 14.1. Tránh giữ MULTI quá lâu

Một transaction có thể queue trong thời gian dài, nhưng đó không phải chiến lược tốt:

- Redis lưu trạng thái và hàng đợi trên kết nối, tiêu tốn tài nguyên.
- `WATCH` có thể bị xung đột khi client chờ quá lâu trước `EXEC`.
- Kết nối bị chiếm khiến pool phục vụ các request khác thiếu capacity.
- Client khác vẫn sửa key trong khoảng thời gian chờ, nên không có tính độc quyền hay snapshot.

Hãy hoàn thành các tính toán nặng, kiểm tra quyền và chuẩn bị payload **trước** khi mở `MULTI` khi có thể; sau đó queue và kết thúc nhanh.

### 14.2. Không dùng Redis transaction làm workflow kéo dài nhiều phút

Một nghiệp vụ gồm nhận đơn → thanh toán → chờ người dùng xác nhận → giao hàng thường kéo dài phút/giờ. Không thể giữ `MULTI` mở trong toàn bộ khoảng đó rồi hy vọng `DISCARD` hủy toàn bộ nghiệp vụ. Nên dùng **state machine**, outbox, saga/compensation và idempotency của từng bước; transaction Redis chỉ bảo vệ **phạm vi cập nhật Redis ngắn**.

## 15. Redis Cluster, Lua và phạm vi nguyên tử

Trong Redis Cluster, các lệnh đa-key/transaction cần đáp ứng ràng buộc hash slot theo kiến trúc Cluster. Với ứng dụng queue transaction liên quan nhiều key, hãy thiết kế namespace và kiểm thử đúng topology.

Ví dụ cùng hash tag:

```text
order:{tenant42}:42:status
order:{tenant42}:42:version
order:{tenant42}:42:events
```

Hash tag `{tenant42}` giúp các key trên cùng slot để có thể dùng các thao tác multi-key phù hợp. Nhưng gom toàn bộ tenant vào một slot cũng có thể tạo **hot slot**; chọn phạm vi tag thực tế như `{tenant42:order42}` khi chỉ cần transaction trong cùng đơn hàng.

### 15.1. DISCARD không giúp transaction đa-slot trở nên hợp lệ

Nếu transaction cần cập nhật các key ở hai slot khác nhau, không thể “giải quyết” bằng việc queue rồi `DISCARD` khi thất bại. Phải chọn kiến trúc tương ứng:

- Đặt những key **thật sự cần** transaction cùng slot.
- Tách quy trình thành các transaction độc lập và dùng cơ chế phối hợp nghiệp vụ.
- Chuyển thao tác cần điều kiện phức tạp vào DB/nguồn dữ liệu chính nếu Redis không phù hợp.

### 15.2. So sánh với Lua và Redis Functions

Lua/Redis Functions cho phép logic kiểm tra và thay đổi dữ liệu **trên server** theo phạm vi ràng buộc được hỗ trợ, hữu ích khi muốn vừa kiểm tra điều kiện vừa sửa một hoặc nhiều key mà không tách read/modify/write sang client.

Ví dụ Lua cho bộ đếm chỉ được giảm nếu đủ số lượng:

```lua
-- KEYS[1] = key tồn kho của sản phẩm
-- ARGV[1] = số lượng cần trừ (> 0)
local requested = tonumber(ARGV[1])
if not requested or requested <= 0 then
    return redis.error_reply('invalid quantity')
end

local current = tonumber(redis.call('GET', KEYS[1]) or '0')
if not current then
    return redis.error_reply('invalid stock value')
end

if current < requested then
    return 0 -- không ghi vì không đủ tồn kho
end

redis.call('DECRBY', KEYS[1], requested)
return 1
```

Script minh họa **kiểm tra và ghi trong cùng một lần thực thi**. Nó không có thao tác `DISCARD` vì không dùng hàng đợi `MULTI` từ client; việc hủy được thể hiện bằng **không gửi lệnh ghi khi điều kiện sai**. Script cũng cần được thiết kế ngắn, xác thực đầu vào, xử lý lỗi và tuân thủ ràng buộc Redis Cluster.

**Không suy Lua là một SQL transaction rollback toàn phần.** Nếu script đã thực hiện các lệnh ghi rồi gặp lỗi runtime, không được mặc định Redis khôi phục mọi thay đổi trước đó.

## 16. Persistence, replication và ý nghĩa của “transaction thành công”

Redis `MULTI`/`EXEC` bảo đảm các lệnh trong transaction được thực thi tuần tự, không bị lệnh của client khác chen giữa trên primary. Điều đó **không tự tương đương** với mọi bảo đảm:

- **Durability:** một reply `EXEC` không tự chứng minh dữ liệu đã fsync ra đĩa trong mọi cấu hình AOF/RDB.
- **Replication:** replica có thể theo sau primary; cần hiểu replication lag và failover.
- **External atomicity:** SQL, HTTP và message broker không tự tham gia một Redis transaction.
- **Exactly-once:** retry sau mất reply có thể lặp tác động nếu ứng dụng không có idempotency.
- **All-or-nothing đối với lỗi runtime:** Redis vẫn có thể để lại các thay đổi từ lệnh đã chạy dù một lệnh khác báo lỗi trong `EXEC`.

Khi hủy bằng `DISCARD` **trước `EXEC`**, các lệnh queue chưa chạy nên cũng **không có thay đổi từ các lệnh đó** để persist/replicate. Nhưng `DISCARD` không tác động đến những lệnh Redis bình thường trước `MULTI` hoặc giao dịch của client khác.

Các lệnh như `WAIT` hoặc cơ chế đồng bộ liên quan (nếu được hỗ trợ) có thể giúp quan sát/chờ replica đạt một mốc ghi trong phạm vi nhất định, nhưng **không tự biến Redis thành hệ thống commit đồng bộ bền vững tuyệt đối** và không có chức năng rollback sau `EXEC`.

## 17. Monitoring và chẩn đoán sự cố transaction

Cần phân biệt các loại kết thúc:

| Sự kiện | Trạng thái nghiệp vụ | Quan sát hữu ích |
| --- | --- | --- |
| `DISCARD` do validation thất bại | **CanceledBeforeCommit** | Ghi lý do hủy, không coi là lỗi Redis |
| `EXEC` thành công toàn phần | **Committed** nếu đã kiểm tra reply | Ghi event/trace và latency |
| `EXEC` null vì WATCH | **OptimisticConflict** | Đếm retry/conflict, xem contention |
| `EXECABORT` vì queue-time error | **InvalidTransaction** | Log lệnh/schema lỗi; thường không retry y nguyên |
| `EXEC` có kết quả lẫn lỗi runtime | **PartiallyApplied** | Reconcile bất biến, cảnh báo |
| Mất phản hồi sau `EXEC` | **UnknownCommitOutcome** | Đối soát trạng thái và eventId |
| Không thể cleanup connection | **UnsafeConnectionState** | Hủy/loại connection, xem lại pool |

### 17.1. Không ghi dữ liệu nhạy cảm vào log

Không log toàn bộ mật khẩu, token, session secret hoặc dữ liệu cá nhân trong payload của những lệnh transaction. Nên log:

- Request ID / trace ID / business operation ID.
- Loại transaction và số lệnh đã xếp hàng.
- Quyết định `DISCARD`, `EXEC`, WATCH abort hoặc lỗi runtime.
- Độ trễ và mã lỗi đã được chuẩn hóa.
- Key prefix hoặc tên loại đối tượng nếu phù hợp chính sách bảo mật; tránh log đầy đủ khóa nhạy cảm.

### 17.2. Chẩn đoán trong môi trường lab

```bash
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli INFO memory
```

`SLOWLOG` giúp quan sát lệnh thực thi chậm phía Redis (theo ngưỡng cấu hình), nhưng không ghi mọi bước ứng dụng đã queue hay ý định hủy nghiệp vụ. Metric tại client Java vẫn cần thiết để biết tỷ lệ `DISCARD` chủ động, contention `WATCH` và commit không chắc chắn.

## 18. Lab thực hành: các tình huống hủy trước commit

Các ví dụ dưới đây dùng tiền tố `lab:txn:002:`. **Chỉ chạy trên Redis test riêng**; không dùng `FLUSHDB`, `FLUSHALL` hoặc key của ứng dụng đang phục vụ.

### Bài A — Hủy giao dịch có SET và INCR

Chuẩn bị từ shell:

```bash
redis-cli DEL lab:txn:002:lab-counter lab:txn:002:lab-flag
redis-cli SET lab:txn:002:lab-counter 10
redis-cli SET lab:txn:002:lab-flag old
```

Trong một phiên `redis-cli` tương tác:

```redis
MULTI
INCR lab:txn:002:lab-counter
SET lab:txn:002:lab-flag new
DISCARD
GET lab:txn:002:lab-counter
GET lab:txn:002:lab-flag
```

Kỳ vọng: phản hồi `DISCARD` là `OK`, counter vẫn là `10` và flag vẫn là `old`.

### Bài B — DISCARD khi MULTI không có lệnh

```redis
MULTI
DISCARD
GET lab:txn:002:lab-counter
```

`MULTI` và `DISCARD` đều trả `OK`, `GET` chạy bình thường. Thử thêm `DISCARD` một lần nữa để quan sát lỗi `ERR DISCARD without MULTI`.

### Bài C — WATCH trước MULTI, DISCARD bỏ cả WATCH

```redis
WATCH lab:txn:002:lab-counter
MULTI
SET lab:txn:002:lab-counter 777
DISCARD
GET lab:txn:002:lab-counter
```

Giá trị vẫn là `10` nếu không có lệnh khác ghi vào key. Sau đó mở `MULTI` mới và quan sát rằng WATCH cũ **không còn**, nên nếu cần optimistic locking bạn phải `WATCH` lại trước transaction mới.

### Bài D — Lỗi xếp hàng khác lỗi lúc chạy

**Lỗi số đối số khi queue:**

```redis
MULTI
SET lab:txn:002:lab-flag pending
SET lab:txn:002:missing-value
EXEC
```

Kỳ vọng `EXECABORT`, không đổi `lab-flag` từ các lệnh của transaction.

**Lỗi runtime sau EXEC:**

```redis
MULTI
SET lab:txn:002:runtime-flag saved
LPUSH lab:txn:002:runtime-flag x
EXEC
GET lab:txn:002:runtime-flag
```

Kỳ vọng: `SET` chạy; `LPUSH` trả `WRONGTYPE`; `GET` sau `EXEC` đọc được `saved`. Thử `DISCARD` sau đó và giải thích vì sao không undo được.

### Bài E — Hai terminal và optimistic conflict

Chuẩn bị:

```bash
redis-cli SET lab:txn:002:stock 1
```

Terminal A (cùng một phiên):

```redis
WATCH lab:txn:002:stock
GET lab:txn:002:stock
MULTI
DECR lab:txn:002:stock
```

Terminal B:

```bash
redis-cli SET lab:txn:002:stock 0
```

Terminal A:

```redis
EXEC
```

`EXEC` trả null do WATCH conflict; không trừ thành `-1`. Đây là **abort tại EXEC**, không phải `DISCARD` chủ động. Giải thích nên retry/đọc lại như thế nào nếu ứng dụng muốn xử lý tiếp.

### Bài F — DISCARD không tác động dữ liệu ngoài transaction

Trong một phiên:

```redis
SET lab:txn:002:outside already-written
MULTI
SET lab:txn:002:inside still-pending
DISCARD
GET lab:txn:002:outside
GET lab:txn:002:inside
```

Kết luận: key ngoài transaction vẫn giữ giá trị, key chỉ được xếp hàng trong transaction chưa được ghi.

### Bài G — Tự mô tả ứng dụng Java an toàn

Với một API “đặt hàng”, hãy mô phỏng:

1. Nhận lệnh tạo đơn, xác thực và kiểm tra input **trước MULTI**.
2. Cần thay đổi hai key Redis trong một transaction.
3. Nếu `preCommitApproved=false`, gọi `DISCARD` trên **cùng connection**.
4. Nếu `EXEC` đã gửi nhưng timeout, ghi outcome `UNKNOWN`, tra trạng thái theo `operationId` và không retry mù.
5. Nếu Redis báo lỗi runtime trong mảng EXEC, kiểm tra các lệnh đã chạy và đề xuất hướng reconcile.

Thiết kế một interface trả `CANCELED`, `COMMITTED`, `CONFLICT`, `FAILED`, `UNKNOWN` thay vì dùng một boolean duy nhất cho mọi trạng thái.

## 19. Các lỗi hiểu sai thường gặp

| Nhận định sai | Điều đúng |
| --- | --- |
| “DISCARD undo mọi lệnh Redis trước đó.” | Chỉ bỏ các lệnh **QUEUED** của transaction đang mở |
| “MULTI bắt đầu ghi dữ liệu ngay.” | Sau MULTI, các lệnh thường chỉ trả `QUEUED` |
| “DISCARD xóa được transaction đã EXEC.” | Sau EXEC không còn transaction đang mở để DISCARD |
| “DISCARD không cần cùng connection với MULTI.” | Trạng thái giao dịch gắn với **kết nối** |
| “UNWATCH và DISCARD giống nhau.” | UNWATCH chỉ bỏ theo dõi; DISCARD còn hủy transaction đang queue |
| “WATCH có thể gọi sau MULTI để kiểm tra ngay trước EXEC.” | WATCH phải được thiết lập **trước MULTI** |
| “EXEC null do WATCH nghĩa là các lệnh đã chạy rồi rollback.” | Các lệnh queue **không được thực thi** |
| “Một lệnh thiếu đối số đã QUEUED như bình thường.” | Có thể lỗi ngay lúc queue, khiến EXECABORT |
| “WRONGTYPE trong EXEC làm Redis rollback các lệnh trước.” | Lệnh khác có thể đã thực thi và giữ thay đổi |
| “GET trong MULTI trả dữ liệu ngay để Java tính toán.” | GET trả QUEUED; giá trị xuất hiện sau EXEC |
| “Mất kết nối sau gửi EXEC có nghĩa transaction đã hủy.” | Outcome có thể **UNKNOWN** |
| “DISCARD của client A hủy MULTI client B.” | Mỗi kết nối có trạng thái riêng |
| “@Transactional JDBC rollback Redis cùng lúc.” | Không tự tạo distributed transaction |
| “Tăng thời gian chờ giữa MULTI và EXEC sẽ an toàn hơn.” | Dễ tăng contention và áp lực kết nối |
| “MULTI/EXEC là SQL transaction có rollback runtime.” | Không có rollback tổng quát cho lỗi trong EXEC |
| “EXEC thành công nghĩa là mọi replica đã fsync.” | Durability/replication là vấn đề riêng |
| “Cần undo bằng lệnh ngược sau DISCARD.” | Nếu chưa EXEC, lệnh QUEUED chưa ghi gì để undo |

## 20. Câu hỏi tự kiểm tra và tình huống thiết kế

1. `MULTI`, `EXEC` và `DISCARD` có tác dụng gì? Nêu rõ khác nhau giữa queue, commit và cancel.
2. `SET k v` trả `QUEUED` có nghĩa gì về trạng thái của key `k` tại thời điểm đó?
3. Nếu `MULTI; INCR k; DISCARD`, `k` thay đổi không? Nếu `INCR` xảy ra trước `MULTI` thì sao?
4. Vì sao không thể chạy `redis-cli MULTI` và `redis-cli DISCARD` qua hai tiến trình riêng để hủy cùng một giao dịch?
5. Gọi `DISCARD` khi không có transaction mở sẽ nhận phản hồi gì?
6. Khi `WATCH` trước `MULTI` mà điều kiện thất bại **trước MULTI**, nên dùng `UNWATCH` hay `DISCARD`?
7. Khi `WATCH` đã được đặt và transaction đã `MULTI`/queue, `DISCARD` tác động ra sao đến watched keys?
8. Một client B ghi vào watched key của client A trước khi A gọi `EXEC`. A nhận gì và vì sao không cần DISCARD sau đó?
9. Một lệnh có số đối số sai khi đang queue khác thế nào với lệnh hợp lệ nhưng `WRONGTYPE` khi `EXEC`?
10. Nếu `EXEC` gồm ba lệnh và lệnh thứ hai lỗi runtime, bạn có thể giả định hai lệnh còn lại bị rollback không?
11. Tại sao `GET` trong `MULTI` không giúp client tính giá trị `SET` tiếp theo trước `EXEC`?
12. Worker Java dùng connection pool. Rủi ro nếu `MULTI` ở connection A nhưng `DISCARD` gửi ở connection B?
13. Ứng dụng vừa gửi `EXEC` thì mất mạng. Khi nào được coi transaction đã hủy, khi nào phải đánh dấu outcome UNKNOWN?
14. `DISCARD` có ngăn được một HTTP request đã gửi trước đó hoặc SQL transaction đã commit không?
15. Vì sao cần idempotency/operation ID khi retry sau lỗi mạng?
16. Một transaction Redis Cluster cần hai key thuộc các slot khác nhau. Bạn sẽ thiết kế lại key/tag hoặc workflow như thế nào?
17. Với nghiệp vụ giữ hàng tồn kho, hãy so sánh `WATCH` + `MULTI`/`EXEC` với Lua kiểm tra–giảm số lượng nguyên tử.
18. Một kết nối bị exception sau `MULTI` chưa EXEC. Quy trình cleanup và quản lý pool hợp lý ra sao?
19. Viết một sơ đồ trạng thái gồm `OPEN/QUEUED/CANCELED/COMMITTED/CONFLICT/UNKNOWN`, chỉ rõ khi nào `DISCARD` còn ý nghĩa.
20. Hãy thiết kế metric phân biệt số giao dịch chủ động hủy, xung đột optimistic, EXECABORT, lỗi runtime và commit không chắc chắn.

**Ghi nhớ:** `DISCARD` là lệnh **hủy toàn bộ các lệnh đang QUEUED trong một transaction Redis chưa `EXEC`**, đồng thời kết thúc chế độ `MULTI` và bỏ trạng thái `WATCH` trên kết nối đó. Nó **không phải rollback** cho các lệnh đã chạy, transaction đã commit hoặc tác động bên ngoài Redis. Trong Java, phải đảm bảo cùng connection/session, cleanup khi lỗi và không trả kết nối trạng thái không rõ về pool. Nếu `EXEC` đã được gửi mà phản hồi bị mất, cần đối soát và idempotency; nếu `EXEC` có lỗi runtime, phải xử lý từng kết quả. Dùng `WATCH`, lệnh nguyên tử, Lua hoặc mô hình giao dịch nghiệp vụ khác khi cần kiểm tra–ghi phức tạp.
