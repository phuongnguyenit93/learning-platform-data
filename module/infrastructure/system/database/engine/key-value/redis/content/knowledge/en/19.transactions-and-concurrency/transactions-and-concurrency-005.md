# WATCH, UNWATCH và kiểm soát đồng thời lạc quan trong Redis

> **Chương:** Giao dịch và đồng thời  
> **Phạm vi:** Redis `WATCH`, `UNWATCH` và cơ chế optimistic concurrency control (OCC) cùng `MULTI`/`EXEC`/`DISCARD`; xử lý race condition, xung đột, retry, timeout, Redis Cluster và Java Jedis.  
> **Bối cảnh:** Module `DATABASE_ENGINE_KEY_VALUE_REDIS` nghiên cứu Redis như hệ thống khóa–giá trị, từ String, Hash, Set, Sorted Set và Streams đến TTL, persistence, replication, clustering và tích hợp Java. Bài này tập trung vào **điều kiện để một nhóm lệnh được thực thi an toàn khi nhiều client cùng sửa dữ liệu**.

Hai request đến cùng lúc cùng đọc số lượng hàng còn trong kho là 5. Cả hai quyết định “còn hàng” và ghi số lượng mới thành 2 sau khi đặt 3 sản phẩm. Nếu không có kiểm soát đồng thời, một lần cập nhật có thể **ghi đè** lần kia; hệ thống trả rằng cả hai đơn hàng thành công nhưng kho chỉ giảm 3 thay vì 6. Đây là ví dụ của **lost update**.

Redis thực hiện từng lệnh đơn lẻ một cách nguyên tử, nhưng **một chuỗi nhiều lệnh từ client** như `GET` → kiểm tra điều kiện → `SET` không tự trở thành một thao tác nguyên tử. `WATCH` cung cấp một hình thức **khóa lạc quan**: client theo dõi một hoặc nhiều key, đọc dữ liệu và chuẩn bị thay đổi; khi gọi `EXEC`, Redis chỉ thực thi transaction nếu **không key được theo dõi nào bị thay đổi** trong khoảng chờ. Nếu có xung đột, Redis **hủy toàn bộ transaction trước khi thực thi các lệnh đã xếp hàng**; ứng dụng phải đọc lại và quyết định thử lại hay báo xung đột.

`UNWATCH` giúp **hủy việc theo dõi key** khi không cần transaction nữa. Nó không xóa key, không mở khóa của người khác, cũng không phải lệnh hoàn tác các ghi đã thực thi.

Sau bài học, bạn có thể:

- Phân biệt atomic command, Redis transaction và optimistic check-and-set (CAS).
- Viết đúng thứ tự `WATCH → đọc → kiểm tra → MULTI → ghi vào hàng đợi → EXEC`.
- Hiểu `EXEC` trả kết quả bình thường hay null khi bị xung đột.
- Sử dụng `UNWATCH` khi bỏ nhánh xử lý, tránh sót trạng thái WATCH trên connection tái sử dụng.
- Phân tích xung đột do client khác, chính client hiện tại, key expire/evict và Redis Cluster.
- Thiết kế retry có giới hạn, backoff/jitter và idempotency khi client timeout.
- Chọn khi nào dùng `WATCH`, lệnh nguyên tử sẵn có, Lua/Redis Function hoặc transaction tại database nguồn.
- Viết Java Jedis an toàn về connection, transaction, xử lý lỗi và giám sát.
- Thực hành hai kết nối cạnh tranh và tự kiểm chứng tính đúng đắn.

## 1. Bài toán: Redis lệnh đơn nguyên tử nhưng tổ hợp nhiều lệnh có thể race

Giả sử String `stock:sku17` lưu số lượng còn lại:

```redis
SET lab:tx:005:stock 5
GET lab:tx:005:stock
```

Một ứng dụng Java muốn giữ 3 đơn vị:

```text
current = GET stock
if current >= 3:
    SET stock (current - 3)
    return SUCCESS
else:
    return OUT_OF_STOCK
```

Đây là thao tác **read–check–write**. Dù `GET` và `SET` riêng lẻ đều được Redis xử lý nguyên tử, chúng không bảo đảm tính nguyên tử **khi ghép vào cùng một quyết định nghiệp vụ**.

### 1.1. Lịch thực thi sai khi có hai client

```text
Stock ban đầu = 5

Client A                          Client B
--------                          --------
GET stock -> 5
                                  GET stock -> 5
kiểm tra 5 >= 3 -> đúng
                                  kiểm tra 5 >= 3 -> đúng
SET stock 2
                                  SET stock 2
return SUCCESS                    return SUCCESS

Stock cuối = 2, nhưng cả hai đã báo đặt 3 sản phẩm thành công!
```

Một trường hợp khác là hai client cùng tăng counter bằng `GET` rồi `SET`. Nếu cả hai đọc 10 rồi ghi 11, ta mất một lần tăng.

### 1.2. Vì sao không chỉ dùng MULTI/EXEC?

`MULTI`/`EXEC` thực thi các **lệnh đã được đưa vào transaction** theo thứ tự, không cho lệnh từ client khác chen vào trong giai đoạn `EXEC`. Nhưng nếu quyết định đã được tính từ dữ liệu đọc **trước MULTI**, Redis cần biết các giá trị đọc đó còn hợp lệ hay không.

Ví dụ chưa an toàn:

```redis
GET lab:tx:005:stock
MULTI
SET lab:tx:005:stock 2
EXEC
```

Một client khác vẫn có thể sửa stock giữa `GET` và `MULTI`, và lệnh `SET 2` trong transaction sẽ ghi đè giá trị mới. `WATCH` chính là cơ chế thêm **điều kiện về phiên bản/trạng thái key** cho `EXEC`.

## 2. Optimistic concurrency control (OCC) là gì?

**Kiểm soát đồng thời lạc quan** giả định xung đột không xảy ra thường xuyên. Thay vì giữ khóa độc quyền trong suốt thời gian client xử lý, hệ thống:

1. Đánh dấu những key cần theo dõi.
2. Đọc trạng thái hiện tại.
3. Tính toán thay đổi mong muốn.
4. Yêu cầu ghi có điều kiện.
5. Nếu một trong các key đã đổi, từ chối commit và cho client thử lại từ dữ liệu mới.

Redis cung cấp trình tự điển hình:

```redis
WATCH key
GET key
MULTI
SET key newValue
EXEC
```

`EXEC` là **điểm xác minh xung đột và thực thi transaction**, không phải `MULTI`. Các lệnh nằm giữa `MULTI` và `EXEC` được **xếp hàng** trên kết nối và trả `QUEUED`, chứ chưa sửa dữ liệu ngay tại thời điểm gửi.

### 2.1. WATCH theo dõi key, không phải một giá trị trả về

`WATCH key` đặt trạng thái theo dõi thay đổi trên **connection hiện tại**. Redis không yêu cầu client truyền giá trị kỳ vọng vào `WATCH`; việc đọc giá trị và quyết định tính gì vẫn do ứng dụng làm.

`WATCH` có thể theo dõi:

- String dùng làm stock hoặc counter.
- Hash dùng làm trạng thái đơn hàng.
- Set chứa thành viên, Sorted Set chứa score.
- Một key chưa tồn tại (việc tạo key có thể tạo xung đột).
- Nhiều key cùng lúc nếu transaction cần một điều kiện dựa trên nhiều nguồn.

Redis phát hiện thay đổi đối với **key được WATCH**, không chỉ một field Hash đã đọc. Nếu một client sửa field khác của cùng Hash, giao dịch đang theo dõi cả Hash có thể bị hủy dù field ứng dụng quan tâm chưa đổi.

### 2.2. WATCH không phải mutex

`WATCH` **không cấm** client B sửa key mà A đang theo dõi. B vẫn có thể thực hiện `SET`, `HSET`, `INCR`, `DEL`… như bình thường. Khi A gọi `EXEC`, Redis xác định những key được theo dõi có còn nguyên vẹn không.

Ưu điểm: không cần giữ distributed lock và không lo “quên unlock” sau crash. Nhược điểm: nếu xung đột nhiều, các client liên tục đọc lại và retry, tăng RTT và chi phí.

## 3. Cú pháp WATCH, UNWATCH, MULTI, EXEC và DISCARD

| Lệnh | Cú pháp | Vai trò |
| --- | --- | --- |
| `WATCH` | `WATCH key [key ...]` | Theo dõi thay đổi của một/nhiều key trước transaction |
| `UNWATCH` | `UNWATCH` | Hủy toàn bộ watched keys trên connection hiện tại |
| `MULTI` | `MULTI` | Bắt đầu hàng đợi lệnh transaction |
| `EXEC` | `EXEC` | Kiểm tra WATCH và thực thi các lệnh đã queue nếu hợp lệ |
| `DISCARD` | `DISCARD` | Bỏ hàng đợi transaction chưa chạy và kết thúc transaction |

### 3.1. Thứ tự phải nhớ

```text
WATCH <các key có ảnh hưởng đến điều kiện>
    |
    v
GET/HGET/... đọc trạng thái hiện tại
    |
    +-- Điều kiện không đạt --> UNWATCH --> kết thúc
    |
    v
Tính giá trị/chuỗi lệnh mới
    |
    v
MULTI
    |
    +-- SET/HSET/DECRBY/... → QUEUED
    |
    v
EXEC
    |
    +-- Kết quả transaction: thành công ở cấp thực thi
    |
    +-- Null: key được WATCH bị thay đổi → bỏ transaction và đọc lại
```

**WATCH phải diễn ra trước khi đọc** dữ liệu cần bảo vệ. Nếu đọc trước rồi mới WATCH, một client khác có thể sửa key đúng trong khoảng trống giữa hai bước, và giá trị cũ không được bảo vệ.

### 3.2. WATCH nhiều lần

`WATCH` có thể được gọi nhiều lần trên cùng connection:

```redis
WATCH lab:tx:005:stock
WATCH lab:tx:005:reserved
```

Kết quả có ý nghĩa giống theo dõi hai key, nhưng mỗi lệnh bắt đầu theo dõi key tại thời điểm gọi. Với logic đa key, nên WATCH **đủ các key trước khi bắt đầu đọc** chúng để tránh một snapshot kết hợp được xây từ trạng thái không đồng nhất.

### 3.3. WATCH không dùng bên trong MULTI

Không đặt `WATCH` vào hàng đợi giữa `MULTI` và `EXEC` với kỳ vọng nó kiểm tra giá trị đã đọc trước đó. Redis chỉ cho phép dùng cơ chế WATCH đúng quy trình trước transaction; đặt sai vị trí không tạo optimistic locking mong muốn.

Tương tự, đọc `GET` bên trong `MULTI` chỉ trả `QUEUED` tại thời điểm gửi, không có giá trị để ứng dụng Java dùng làm điều kiện cho những lệnh tiếp theo trong cùng transaction. Muốn kiểm tra điều kiện **trên server trong một thao tác nguyên tử**, có thể cân nhắc Lua script/Redis Function ở phần sau.

## 4. Ví dụ đơn luồng: tăng một String bằng WATCH

Để hiểu OCC, ta cố ý tự xây thao tác tăng số, dù Redis đã có lệnh `INCR`.

Khởi tạo trên Redis test:

```redis
SET lab:tx:005:counter 10
```

Thực hiện trên **một kết nối**:

```redis
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 11
EXEC
GET lab:tx:005:counter
```

Nếu không có ai sửa key trong khoảng WATCH→EXEC:

- `WATCH` trả `OK`.
- `GET` trả `"10"`.
- `MULTI` trả `OK`.
- `SET` trong transaction trả `QUEUED`.
- `EXEC` trả một mảng kết quả chứa `OK` của `SET`.
- `GET` cuối trả `"11"`.

**Đừng hardcode 11 trong code thật:** giá trị mới phải được tính từ kết quả `GET` thuộc **chính lần attempt hiện tại**. Nếu có retry, phải WATCH và GET lại từ đầu.

### 4.1. Cách đơn giản hơn: INCR

Với phép tăng không có điều kiện phức tạp:

```redis
INCR lab:tx:005:counter
```

`INCR` đã là một lệnh nguyên tử và thường tối ưu hơn `WATCH + GET + MULTI + SET + EXEC`. Bài toán dùng WATCH không phải vì Redis không biết tăng counter, mà vì ứng dụng cần **read–modify–write có điều kiện** chưa được một lệnh sẵn có biểu đạt đầy đủ.

Ví dụ có điều kiện “chỉ tăng quota nếu tổng chưa tới limit” hoặc “chuyển từ trạng thái DRAFT sang PAID khi version và các ràng buộc cùng hợp lệ” phù hợp để phân tích OCC hơn.

## 5. Thí nghiệm hai client: WATCH phát hiện lost update

Trên Redis test, mở **hai cửa sổ redis-cli** kết nối cùng Redis instance. Chuẩn bị:

```redis
SET lab:tx:005:counter 10
```

**Terminal A** (dừng trước EXEC):

```redis
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 11
```

Sau khi A nhận `QUEUED`, **Terminal B** thực hiện:

```redis
INCR lab:tx:005:counter
GET lab:tx:005:counter
```

Terminal B tăng từ 10 lên 11. Quay lại **Terminal A**:

```redis
EXEC
GET lab:tx:005:counter
```

Kỳ vọng:

- `EXEC` của A trả **null reply**/`(nil)` tùy RESP và redis-cli, không phải mảng kết quả của `SET`.
- `SET ... 11` của A **không được thực thi**.
- Giá trị cuối vẫn là `11`, do lần `INCR` của B.
- Để cập nhật theo ý định của A, A phải **WATCH, GET lại từ 11**, tính 12 và thực hiện transaction mới.

### 5.1. Lịch hai client

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: WATCH counter
    A->>R: GET counter
    R-->>A: 10
    A->>R: MULTI; SET counter 11
    R-->>A: QUEUED
    B->>R: INCR counter
    R-->>B: 11
    A->>R: EXEC
    R-->>A: Null, transaction bị hủy
    Note over R: Giá trị cuối là 11, không ghi đè thay đổi của B
```

**Xung đột không phải lỗi hạ tầng:** Redis đã làm đúng việc bảo vệ điều kiện. Ứng dụng nên phân loại nó là `CONFLICT/RETRYABLE`, tách khỏi `WRONGTYPE`, lỗi lệnh, timeout hoặc mất kết nối.

## 6. EXEC trả null nghĩa là gì?

Đây là điểm dễ bị diễn giải sai khi lập trình.

| Phản hồi của `EXEC` | Ý nghĩa |
| --- | --- |
| Mảng có các kết quả của lệnh queued | WATCH không báo xung đột; các lệnh được đưa vào giai đoạn thực thi |
| Null array trên RESP2 / null trên RESP3 | Một hoặc nhiều key watched bị sửa trước EXEC; **không thực thi các lệnh đã queue** |
| Lỗi lệnh trước EXEC (khi queue) | Transaction có thể bị đánh dấu không hợp lệ, `EXEC` từ chối thực thi |
| Mảng có chứa kết quả lỗi runtime của một lệnh | Transaction **đã được thực thi**; một lệnh lỗi không tự rollback các lệnh khác |
| Client timeout/connection reset khi gửi EXEC | Có thể **không biết chắc** EXEC đã chạy hay chưa; không suy ra tự động rằng đã hủy |

### 6.1. Null không phải mảng rỗng thành công

Khi `EXEC` bị WATCH abort, Redis trả null để báo **không có lệnh nào trong transaction được thực hiện**. Đây là kết quả bình thường khi xung đột.

Không viết:

```text
if (execResult == null) {
    return success; // SAI: transaction chưa được áp dụng
}
```

Đúng hơn:

```text
if (execResult == null) {
    retryFromWatchAndRead(); // hoặc trả CONFLICT khi hết số lần thử
}
```

Đối với một nhóm không có lệnh queued hoặc các phản hồi khác, xử lý theo contract driver. Trong Java Jedis phổ biến, `Transaction.exec()` trả `List<Object>` và trả `null` khi watched transaction bị hủy do xung đột.

### 6.2. Redis transaction không rollback lỗi runtime

Ví dụ:

```redis
SET lab:tx:005:wrongtype text
MULTI
INCR lab:tx:005:wrongtype
SET lab:tx:005:marker done
EXEC
GET lab:tx:005:marker
```

`INCR` trên String không phải số nguyên gây lỗi runtime; lệnh `SET marker done` sau đó vẫn có thể được thực thi trong cùng transaction. Redis không có rollback như một database SQL đầy đủ.

**Phải phân biệt:**
- WATCH conflict: **không lệnh queued nào chạy**.
- Lỗi cú pháp/queue làm transaction bị abort trước EXEC: **không thực thi**.
- Lỗi runtime của một lệnh sau khi EXEC bắt đầu: các lệnh khác **vẫn có thể chạy**, không có rollback.

Do đó, khi `EXEC` trả mảng, cần **kiểm tra từng phần tử phản hồi** nếu các lệnh có thể lỗi nghiệp vụ, chứ không chỉ xem mảng khác null rồi tuyên bố mọi bước thành công.

## 7. Những thay đổi nào làm WATCH bị xung đột?

Redis theo dõi thay đổi key, không so sánh text của giá trị cuối theo cách do client tự viết.

### 7.1. Client khác ghi dữ liệu

Một số ví dụ dễ hiểu:

```redis
WATCH lab:tx:005:key
```

Nếu sau đó có client khác thực hiện `SET key ...`, `INCR key`, `DEL key`, `HSET` hoặc thay đổi cấu trúc key tương ứng, `EXEC` sau đó có thể bị hủy.

**Thay đổi rồi trả về giá trị cũ không xóa dấu xung đột.** WATCH quan tâm key đã bị sửa trong khoảng quan sát, không chỉ hỏi “giá trị cuối có bằng giá trị ban đầu không?”.

### 7.2. Client đang WATCH tự sửa key cũng có thể làm abort

```redis
SET lab:tx:005:self 10
WATCH lab:tx:005:self
SET lab:tx:005:self 11
MULTI
SET lab:tx:005:self 12
EXEC
```

Lệnh `SET self 11` chạy **ngoài MULTI** sau WATCH; chính connection này đã sửa watched key nên `EXEC` bị hủy. Đây là bug phổ biến nếu service dùng chung connection cho cả bước đọc/chuẩn bị và những thao tác ghi ngoài transaction.

Ngược lại, các lệnh **được queue bên trong MULTI** không tự gây WATCH conflict với chính transaction vì chúng chỉ thực thi sau bước kiểm tra điều kiện tại EXEC.

### 7.3. Key expiry và eviction

Watch cũng có thể bị hủy nếu Redis làm thay đổi key được theo dõi do:

- **Expiration**: key đang WATCH hết TTL.
- **Eviction**: Redis loại key do chính sách bộ nhớ.
- Những thay đổi dữ liệu do lệnh/logic khác thực hiện.

Theo tài liệu Redis, **từ Redis 6.0.9** trở đi, key hết hạn trong thời gian WATCH có thể làm `EXEC` abort. Ở Redis cũ hơn 6.0.9, expired watched key có hành vi khác; không bỏ qua ảnh hưởng version khi thiết kế code còn chạy trên hệ thống cũ.

### 7.4. WATCH key không tồn tại vẫn hữu ích

```redis
DEL lab:tx:005:initially-absent
WATCH lab:tx:005:initially-absent
EXISTS lab:tx:005:initially-absent
```

Nếu không tồn tại lúc bắt đầu, ứng dụng có thể tính kế hoạch tạo key. Nếu client khác tạo key trước `EXEC`, WATCH có thể abort việc tạo từ ứng dụng đầu tiên.

Nhưng khi bài toán chỉ là “tạo key nếu chưa tồn tại”, **`SET key value NX`** đã biểu đạt điều kiện nguyên tử trong một lệnh, thường đơn giản và hiệu quả hơn dùng WATCH.

## 8. UNWATCH: chủ động bỏ theo dõi khi không cần commit

Cú pháp:

```redis
UNWATCH
```

`UNWATCH` **không nhận tên key**; nó hủy **tất cả watched keys** của connection hiện tại. Hành vi này hữu ích khi sau khi đọc, ứng dụng quyết định không tiếp tục transaction.

Ví dụ:

```redis
WATCH lab:tx:005:stock
GET lab:tx:005:stock
UNWATCH
```

Nếu stock không đủ, worker nên `UNWATCH` rồi trả về `OUT_OF_STOCK` thay vì giữ trạng thái WATCH trên connection.

### 8.1. Khi nào UNWATCH tự xảy ra?

| Sự kiện | Watched keys còn không? |
| --- | --- |
| `UNWATCH` | Không; xóa hết watch |
| `EXEC` thành công | Không; Redis tự unwatch |
| `EXEC` bị WATCH abort | Không; Redis cũng tự unwatch |
| `DISCARD` | Không; kết thúc transaction và unwatch |
| Connection đóng | Không; watch gắn với connection không còn |
| Một `GET` bình thường | Có; lệnh đọc không hủy watch |
| Gọi `WATCH` thêm key | Có; bổ sung phạm vi watch |

**Không cần `UNWATCH` sau mỗi `EXEC`**, nhưng cần cleanup khi đã WATCH rồi chọn nhánh thoát **mà chưa EXEC hoặc DISCARD**.

### 8.2. UNWATCH không thay thế DISCARD

Nếu đã vào `MULTI` và queue nhiều lệnh nhưng quyết định không thực thi, dùng `DISCARD`:

```redis
MULTI
SET lab:tx:005:discard-demo should-not-exist
DISCARD
EXISTS lab:tx:005:discard-demo
```

Kết quả `EXISTS = 0` nếu key chưa tồn tại. Chỉ gọi `UNWATCH` không phải cách “hủy hàng đợi transaction” đã bắt đầu: đây là trách nhiệm của `DISCARD`.

### 8.3. Connection pool và trạng thái WATCH

Redis WATCH là trạng thái **theo connection**, không theo HTTP request hoặc Java thread logic. Nếu application mượn một Jedis connection, gọi WATCH, rồi trả connection vào pool mà không cleanup, request khác dùng lại connection đó có thể bị ảnh hưởng bởi trạng thái còn sót tùy cách client/pool quản lý.

**Quy tắc an toàn:** toàn bộ `WATCH → đọc → MULTI → EXEC/UNWATCH/DISCARD` phải chạy trên **cùng một connection mượn riêng**, có nhánh cleanup rõ ràng. Không gửi WATCH bằng một Jedis rồi EXEC qua một Jedis khác.

## 9. Ví dụ nghiệp vụ: đặt hàng khi kho còn đủ

Giả sử cần giữ `quantity=3` nếu `stock >= 3`. Khi giữ thành công, giảm available và tăng reserved trong cùng transaction.

Khởi tạo:

```redis
SET lab:tx:005:stock 5
SET lab:tx:005:reserved 0
```

**Bước thực hiện cho một request (giá trị 5 được đọc ở chính lần attempt):**

```redis
WATCH lab:tx:005:stock
GET lab:tx:005:stock
MULTI
DECRBY lab:tx:005:stock 3
INCRBY lab:tx:005:reserved 3
EXEC
```

Nếu không ai sửa stock trước EXEC:

```text
stock:    5 → 2
reserved: 0 → 3
```

Nếu client khác giảm stock xuống 2 trước EXEC, transaction của request hiện tại bị WATCH abort và **không** giảm tiếp xuống âm.

### 9.1. Tại sao cần đọc và kiểm tra trước MULTI?

Thử tự suy luận phương án sai:

```redis
MULTI
DECRBY lab:tx:005:stock 3
EXEC
```

Lệnh `DECRBY` là nguyên tử, nhưng nó **không tự kiểm tra stock còn đủ**. Với stock=2, nó có thể trả -1 và số lượng trở thành âm. WATCH không thay thế điều kiện `current >= quantity` ở ứng dụng.

Một vòng xử lý đúng:

```text
WATCH stock
current = GET stock
if current is invalid:
    UNWATCH; fail with DATA_ERROR
if current < quantity:
    UNWATCH; return OUT_OF_STOCK
MULTI
DECRBY stock quantity
INCRBY reserved quantity
replies = EXEC
if replies == null:
    retry from WATCH
else:
    verify command results and report success
```

### 9.2. WATCH những key nào?

Nếu điều kiện chỉ là `stock >= quantity` và cập nhật `reserved` bằng `INCRBY` nguyên tử, WATCH `stock` có thể đủ để bảo vệ điều kiện tồn kho trong ví dụ. Nhưng nếu nghiệp vụ còn kiểm tra **giới hạn reserved** hoặc **phiên bản bảng giá** từ những key khác, tất cả key ảnh hưởng quyết định phải được WATCH từ trước khi đọc:

```redis
WATCH lab:tx:005:stock lab:tx:005:reserved lab:tx:005:price-version
```

Nếu bỏ sót key quan trọng, giao dịch có thể vẫn EXEC thành công trên **một giả định đã lỗi thời** vì Redis không theo dõi key bạn chưa WATCH.

### 9.3. Đừng quên idempotency đơn hàng

WATCH bảo vệ cạnh tranh **khi có cùng key thay đổi**, nhưng không tự ngăn một HTTP request bị gửi lại sau khi lần trước đã đặt thành công. Nếu client mất phản hồi sau EXEC, retry từ đầu có thể **giảm kho thêm lần nữa**.

Một hệ thống đặt hàng cần idempotency key, ví dụ `reservation:<orderId>`, và một nguồn trạng thái bền vững. Nếu muốn transaction Redis tự kiểm tra và ghi dấu, key idempotency cũng phải nằm trong tập WATCH, được đọc và ghi nguyên tử cùng bước đặt hàng; việc chuyển trạng thái đơn hàng trong database khác vẫn cần outbox/transaction hoặc cơ chế reconciliation.

## 10. Redis Cluster: tất cả key liên quan phải cùng hash slot

Trong Redis Cluster chuẩn, các lệnh nhiều key trong transaction và `WATCH` có ràng buộc hash slot. Một Redis key thuộc một trong **16.384 slots**; việc tất cả key có chung prefix không bảo đảm cùng slot.

Ví dụ không nên mặc định hợp lệ trên cluster:

```text
stock:sku17
reserved:sku17
reservation:order1001
```

Thiết kế hash tag cho một phạm vi nghiệp vụ có thể cần transaction nguyên tử:

```text
stock:{sku17}
reserved:{sku17}
reservation:{sku17}:order1001
```

Các key có phần trong ngoặc nhọn `{sku17}` giống nhau sẽ vào cùng slot, giúp WATCH và MULTI/EXEC trên cùng shard theo quy định.

### 10.1. Trade-off của hash tag

Đặt tất cả sản phẩm vào `{inventory}` làm chúng tập trung vào **một slot**, dù cluster có nhiều node. Điều này có thể biến một thao tác đặt hàng đông khách thành hot slot/hot node.

Chia theo SKU/tenant hoặc phần miền nghiệp vụ cần atomicity, nhưng nếu một đơn hàng cần trừ **nhiều SKU nằm ở nhiều slot**, `WATCH + MULTI/EXEC` **không tạo transaction toàn cluster**. Phải thiết kế saga, đặt chỗ theo từng item và bù trừ, hoặc dùng một hệ thống transaction phù hợp như database nguồn.

### 10.2. Chuyển slot và failover khi đang WATCH

Redis Cluster có thể reshard hoặc failover. Nếu client nhận `MOVED`/`ASK`, connection reset hay timeout giữa WATCH và EXEC, không nên tự động tiếp tục transaction trên một node mới mà giữ nguyên dữ liệu đọc từ node cũ. Hãy hủy attempt hiện tại, lấy connection đúng node và đọc lại. Nếu **không biết chắc EXEC đã được gửi hay thực thi**, không được coi đó chỉ là WATCH conflict; cần tra cứu trạng thái nghiệp vụ/idempotency.

## 11. Retry có giới hạn: OCC không phải vòng lặp vô hạn

Nếu `EXEC` bị WATCH abort, lời giải thường là **thử lại từ đầu**. Nhưng không nên viết:

```text
while true:
    WATCH; GET; MULTI; SET; EXEC
```

vì dưới contention cao, các worker có thể lặp vô hạn, chiếm CPU, network, connection pool và gây nghẽn dây chuyền.

### 11.1. Một chính sách retry hợp lý

Một chính sách minh họa:

1. Mỗi request tối đa **5 attempts**.
2. Mỗi attempt mượn một connection và kết thúc WATCH đúng cách.
3. Khi `EXEC` trả null, tăng metric `optimistic_conflict`.
4. Chờ ngắn với **exponential backoff + jitter** để các worker không retry đồng loạt.
5. Dừng khi request bị hủy, deadline HTTP hết hoặc vượt số lần thử.
6. Trả lỗi nghiệp vụ `CONFLICT_RETRY_LATER`/HTTP 409 hoặc 503 tùy contract; không giả vờ đã đặt hàng thành công.

Giá trị 5 attempts chỉ là ví dụ. Trong thực tế cần đo conflict rate, latency budget và độ nóng của key.

### 11.2. Không retry mọi lỗi Redis giống nhau

| Loại lỗi | Có thể retry ngay? | Cần lưu ý |
| --- | --- | --- |
| `EXEC` trả null vì WATCH | Có thể retry từ WATCH, đọc lại | Đây là OCC conflict được nhận biết |
| `WRONGTYPE` | Thường không | Lỗi schema/key ownership |
| Dữ liệu `GET` không phải số | Không, trừ khi đã sửa dữ liệu | Lỗi integrity |
| Không đủ stock theo dữ liệu vừa đọc | Không phải xung đột | Trả OUT_OF_STOCK; UNWATCH |
| Syntax/queue error | Không tự retry vô hạn | Sửa code/driver |
| Timeout khi gửi EXEC | **Không chắc** | Reconcile/idempotency, có thể đã thực thi |
| Failover/redirect khi WATCH đang mở | Retry ở connection mới sau khi xác minh | Không tái sử dụng snapshot cũ |
| Hết deadline request | Không | Ngừng thay vì giữ connection vô hạn |

### 11.3. Đo conflict rate

Một hệ thống nên có metric:

```text
transactions.attempts
transactions.exec_success
transactions.watch_conflicts
transactions.retries
transactions.retry_exhausted
transactions.exec_ambiguous
transactions.duration_ms
```

Conflict rate có thể ước lượng bằng `watch_conflicts / attempts` theo một cửa sổ thời gian. Tỉ lệ cao báo hiệu key quá nóng, thời gian từ WATCH đến EXEC quá dài, hoặc thao tác WATCH quá nhiều key không liên quan.

## 12. Java Jedis: CAS cho tồn kho với MULTI/EXEC

Ví dụ dưới đây minh họa API Jedis đồng bộ. Tùy phiên bản Jedis, transaction có thể được biểu diễn bởi `Transaction`/`AbstractTransaction`; cần kiểm tra chữ ký dependency thực tế, nhưng **thứ tự lệnh Redis và cách hiểu kết quả EXEC không thay đổi**.

```java
import java.util.List;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.AbstractTransaction;

public final class InventoryReservation {
    private static final String STOCK = "stock:{sku17}";
    private static final String RESERVED = "reserved:{sku17}";
    private static final int MAX_ATTEMPTS = 5;

    private final JedisPool pool;

    public InventoryReservation(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public boolean reserve(long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try (Jedis jedis = pool.getResource()) {
                // WATCH và EXEC phải dùng cùng một Jedis connection.
                jedis.watch(STOCK);

                String stockText = jedis.get(STOCK);
                if (stockText == null) {
                    jedis.unwatch();
                    throw new IllegalStateException("Missing stock key");
                }

                long available;
                try {
                    available = Long.parseLong(stockText);
                } catch (NumberFormatException invalid) {
                    jedis.unwatch();
                    throw new IllegalStateException("Invalid stock value", invalid);
                }

                if (available < quantity) {
                    jedis.unwatch(); // Không vào MULTI/EXEC.
                    return false;
                }

                try (AbstractTransaction tx = jedis.multi()) {
                    tx.decrBy(STOCK, quantity);
                    tx.incrBy(RESERVED, quantity);

                    List<Object> replies = tx.exec();
                    if (replies == null) {
                        // Có key WATCH bị sửa: không lệnh queued nào chạy.
                        // Retry phải đọc lại stock ở attempt tiếp theo.
                        continue;
                    }

                    if (replies.size() != 2) {
                        throw new IllegalStateException("Unexpected EXEC reply");
                    }
                    // Production: kiểm tra cả phần tử lỗi runtime của EXEC,
                    // không coi mọi mảng khác null là thành công.
                    return true;
                }
            }
        }

        throw new IllegalStateException("Too much contention; retry later");
    }
}
```

**Phạm vi ví dụ:** minh họa OCC và retry bằng lần đọc mới, chưa đủ production: chưa có idempotency theo orderId, chưa có backoff/jitter, metrics, retry budget/deadline, nhận diện ambiguous EXEC timeout và quy trình transaction của database ngoài Redis. Các dòng exception/return cố ý khác nhau để nhấn mạnh **xung đột** không phải **thiếu hàng**.

### 12.1. Vì sao không dùng GET rồi WATCH?

Sai:

```java
String old = jedis.get(STOCK); // đọc trước
jedis.watch(STOCK);           // WATCH quá muộn
```

Một writer khác có thể sửa stock giữa hai dòng. WATCH đặt **sau** lần đọc không bảo vệ snapshot mà ứng dụng đang dùng.

Đúng:

```java
jedis.watch(STOCK);
String old = jedis.get(STOCK);
```

### 12.2. Khi thiếu hàng, phải UNWATCH

```java
if (available < quantity) {
    jedis.unwatch();
    return false;
}
```

Nếu không có transaction để commit, việc gọi UNWATCH làm rõ và dọn trạng thái theo dõi trên connection. Khi nhiều request dùng pool, không để logic exit sớm tạo trạng thái WATCH rò rỉ.

### 12.3. Khi dùng nhiều key và một transaction

Đảm bảo các key trong `tx.decrBy` và `tx.incrBy` nằm cùng slot khi chạy Redis Cluster; các key mẫu có cùng hash tag `{sku17}`. Nếu muốn đảm bảo cả reserved không vượt một limit riêng, cần WATCH/đọc và kiểm tra cả key chứa reserved/limit ở đầu attempt.

### 12.4. Connection không biết kết quả của EXEC

Ví dụ:

```text
tx.exec() đã tới server và stock đã bị giảm
mạng đứt trước khi Java nhận List<Object>
ứng dụng thấy timeout
```

Không được retry `reserve(quantity)` như một request mới mà không có idempotency; có thể trừ stock hai lần. Hãy gắn `orderId` và lưu kết quả đặt chỗ tại nơi có thẩm quyền hoặc trong cùng transaction Redis, sau đó tra cứu/reconcile trước khi thử lại.

## 13. Transaction lỗi và cleanup an toàn

Trong vòng đời connection Jedis, có ba loại nhánh cần quản lý:

```mermaid
flowchart TD
    A[WATCH key] --> B[GET và validate]
    B --> C{Có tiếp tục không?}
    C -->|Không| D[UNWATCH, trả kết quả]
    C -->|Có| E[MULTI, queue commands]
    E --> F{EXEC}
    F -->|Null do WATCH| G[Thoát transaction, retry từ đầu]
    F -->|Mảng kết quả| H[Kiểm tra reply từng lệnh]
    F -->|Timeout không rõ| I[Không retry mù; reconcile]
```

### 13.1. DISCARD dành cho transaction đã bắt đầu

```redis
MULTI
SET lab:tx:005:discard-test value
DISCARD
EXISTS lab:tx:005:discard-test
```

Nếu chưa có key trước đó, `EXISTS` trả `0`. `DISCARD` bỏ các command queued, không thực thi chúng. Nó cũng bỏ trạng thái WATCH trên connection.

Sau `EXEC` hoặc `DISCARD`, thông thường không cần gọi thêm `UNWATCH`. Nhưng nếu ứng dụng dừng sau WATCH mà chưa MULTI, hãy gọi `UNWATCH`.

### 13.2. Không giấu lỗi runtime trong List<Object>

Một transaction có thể trả mảng chứa lỗi của lệnh. Với dữ liệu số không hợp lệ, một `INCR` lỗi vẫn có thể khiến các lệnh queued khác được chạy. Nếu nghiệp vụ yêu cầu “cả hai lệnh đều thành công hoặc không thay đổi gì”, **chỉ dùng MULTI/EXEC chưa đủ nếu có khả năng lỗi runtime**. Cần:

- Validate dữ liệu và types trước MULTI, WATCH đủ các key đầu vào.
- Tránh các lệnh có thể thất bại vì điều kiện runtime không được xác minh.
- Kiểm tra mọi reply từ EXEC.
- Cân nhắc Lua script/Function kiểm tra điều kiện trước khi viết; lưu ý script cũng không tự rollback nếu đã viết rồi mới gặp lỗi.
- Với giao dịch nhiều hệ thống, dùng database transaction/saga tương ứng.

### 13.3. Hạn chế chạy side effect ngoại vi giữa WATCH và EXEC

Không gọi API thanh toán hoặc gửi email trong đoạn:

```text
WATCH stock
GET stock
CALL external payment API
MULTI
...
EXEC
```

Nếu Redis abort do WATCH conflict, **side effect ngoài Redis đã xảy ra** và không được tự động hoàn tác. Đồng thời khoảng WATCH→EXEC dài tạo thêm xung đột.

Thiết kế nên tách bước xác nhận reservation/transaction phù hợp, rồi thực thi side effect theo outbox/idempotent workflow. Không giữ connection Redis đang WATCH trong suốt một HTTP call kéo dài vài giây nếu không có lý do rất rõ.

## 14. So sánh WATCH với các lựa chọn khác

| Tình huống | Lựa chọn thường phù hợp | Vì sao? |
| --- | --- | --- |
| Tăng counter đơn | `INCR`, `INCRBY`, `HINCRBY` | Đã nguyên tử, ít round-trip |
| Chỉ tạo key nếu chưa có | `SET key value NX` | Điều kiện được kiểm tra trong một lệnh |
| Lấy item từ List/Set | `LPOP`, `LMOVE`, `SPOP` | Có thao tác nguyên tử tích hợp |
| Read–check–write không có lệnh sẵn | `WATCH + MULTI/EXEC` | OCC dễ hiểu, tính toán có thể ở client |
| Điều kiện phức tạp cần kiểm tra và ghi ở Redis | Lua script hoặc Redis Function | Gộp logic vào một lần thực thi phía server |
| Độ tranh chấp cực cao một key | Lệnh chuyên dụng hoặc script; đổi data model | WATCH retry dễ bị conflict liên tục |
| Cần transaction ACID với nhiều bảng/dịch vụ | Database transaction, saga/outbox | Redis WATCH không bao phủ hệ thống khác |
| So sánh rồi SET String trên Redis hỗ trợ version mới | Conditional SET như `IFEQ`/`IFNE` trong Redis 8.4+ | Một số CAS đơn giản có lệnh chuyên dụng |

Theo tài liệu Redis, từ **Redis 8.4** có các tùy chọn `SET` compare-and-set như `IFEQ`, `IFNE`, `IFDEQ`, `IFDNE` và `DELEX` cho tình huống so sánh/xóa có điều kiện trên String. Phải kiểm tra phiên bản và semantics trước khi thay thế luồng WATCH; chúng **không tự thay thế mọi transaction nhiều key**.

### 14.1. Lua script như một phương án server-side

Ví dụ giới hạn stock trong một key:

```lua
-- KEYS[1] là key stock (String dạng số nguyên)
-- ARGV[1] là quantity > 0
local quantity = tonumber(ARGV[1])
if not quantity or quantity <= 0 or quantity ~= math.floor(quantity) then
    return redis.error_reply('INVALID_QUANTITY')
end

local raw = redis.call('GET', KEYS[1])
if not raw then
    return redis.error_reply('MISSING_STOCK')
end

local available = tonumber(raw)
if not available or available < 0 or available ~= math.floor(available) then
    return redis.error_reply('INVALID_STOCK')
end

if available < quantity then
    return 0
end

redis.call('DECRBY', KEYS[1], quantity)
return 1
```

Redis thực thi script như một thao tác server-side không bị lệnh của client khác chen vào giữa. Đây là lựa chọn khi cần tránh nhiều lần đi lại `WATCH → GET → MULTI → EXEC`. Script cần validate **trước lệnh ghi**; Redis không tự rollback những ghi script đã làm nếu script phát sinh lỗi sau đó.

**Không copy script thành cơ chế thanh toán có exactly-once**: vẫn phải xử lý retry khi mất phản hồi, ID nghiệp vụ, persistence và các hiệu ứng ở hệ thống khác.

## 15. Thiết kế OCC với Hash và phiên bản dữ liệu

Nhiều ứng dụng có Hash `order:<id>`:

```redis
HSET lab:tx:005:order:100 status DRAFT version 1
```

Yêu cầu: chỉ chuyển `DRAFT → CONFIRMED` khi version mong đợi là 1.

Tư duy:

```text
WATCH order:100
HGETALL order:100
if status != DRAFT or version != 1:
    UNWATCH; return PRECONDITION_FAILED
MULTI
HSET order:100 status CONFIRMED
HINCRBY order:100 version 1
EXEC
```

Trong Redis CLI:

```redis
WATCH lab:tx:005:order:100
HGETALL lab:tx:005:order:100
MULTI
HSET lab:tx:005:order:100 status CONFIRMED
HINCRBY lab:tx:005:order:100 version 1
EXEC
```

**Điều kiện must-check nằm ở client trước MULTI.** Redis WATCH giúp phát hiện mọi chỉnh sửa của key trong khoảng. Nhưng nếu yêu cầu chỉ cho phép cập nhật version cụ thể trên một hệ thống ghi khác (PostgreSQL), Redis không thể thay thế constraint/transaction của hệ thống đó.

### 15.1. WATCH toàn Hash có thể tạo conflict giả về mặt nghiệp vụ

Nếu một service khác cập nhật `last_viewed_at` của cùng Hash, transaction theo dõi Hash cũng có thể abort dù trường `status` và `version` không đổi. Khi xung đột không cần thiết quá cao, cân nhắc:

- Tách key của trạng thái quan trọng khỏi metadata biến động nhanh.
- Dùng lệnh/script kiểm tra riêng những field liên quan.
- Gộp update có điều kiện tại database có transactional locking phù hợp.
- Không cố giảm conflict bằng cách **bỏ WATCH key mà điều kiện thật sự phụ thuộc**.

### 15.2. Lost update có thể xảy ra khi không WATCH đầy đủ

Nếu client đọc `order status` từ Redis nhưng đọc `limit` ở một key khác mà không WATCH limit, transaction có thể EXEC sau khi limit đã bị giảm. Vì vậy OCC chỉ bảo vệ **đúng tập key đã khai báo**, không tự bảo đảm điều kiện từ database/HTTP ngoài Redis.

## 16. WATCH, key hết hạn và race với TTL

### 16.1. Ví dụ key bị expire

Trên một Redis test hiện đại:

**Terminal A:**

```redis
SET lab:tx:005:ttl 10 EX 30
WATCH lab:tx:005:ttl
GET lab:tx:005:ttl
```

**Terminal B** (trong khi A còn WATCH):

```redis
DEL lab:tx:005:ttl
```

**Terminal A:**

```redis
MULTI
SET lab:tx:005:ttl 11
EXEC
```

Vì B đã xóa watched key, EXEC của A bị abort. Trường hợp key **tự hết TTL** sau WATCH cũng có thể làm abort trên Redis 6.0.9+.

### 16.2. WATCH không gia hạn TTL

`WATCH` và `GET` không làm TTL tự được gia hạn. Nếu key còn 200 ms và transaction mất 1 giây chuẩn bị, key có thể hết hạn trước EXEC. Một Redis server có pressure eviction cũng có thể làm thay đổi key.

Đối với các bài toán session/lease, cần định nghĩa rõ `EXPIRE`/`PEXPIRE`, version và điều kiện TTL; không dùng WATCH như một thao tác giữ sống session.

### 16.3. Redis transaction không tự bảo vệ key khỏi expiration vô thời hạn

Một transaction `MULTI`/`EXEC` không giữ lock trong lúc ứng dụng đang tính toán; dữ liệu được bảo vệ thông qua kiểm tra WATCH tại thời điểm EXEC. Thời điểm key expire so với các lệnh queued và thời gian chạy transaction cần được hiểu theo Redis, không đồng nhất với snapshot isolation của database quan hệ.

## 17. Độ phức tạp, contention và chi phí network

`WATCH` có độ phức tạp khoảng `O(1)` cho mỗi key theo dõi, `UNWATCH` khoảng `O(1)`. Tuy nhiên, tổng chi phí của một attempt gồm:

```text
WATCH round-trip
+ GET/HGET round-trip(s)
+ tính toán ở client
+ MULTI round-trip
+ gửi lệnh queued
+ EXEC round-trip
+ nguy cơ phải lặp lại toàn bộ
```

Dùng pipeline phù hợp có thể giảm một số RTT ở tầng client khi đã biết các lệnh queued, nhưng **không được pipeline hóa lệnh đọc điều kiện rồi dùng giá trị chưa có để tính kế hoạch** như thể giá trị đã trả về. Pipeline cũng không tự thay WATCH.

### 17.1. Conflict rate tăng theo cửa sổ WATCH→EXEC

Giữ key WATCH trong 20 ms thường có xác suất xung đột thấp hơn giữ 2 giây, nhất là với hot key. Vì vậy:

- Chỉ WATCH những key thật sự ảnh hưởng quyết định.
- Giảm số Redis round-trip và xử lý nặng giữa WATCH và EXEC.
- Không gọi API ngoài trong cửa sổ WATCH.
- Tránh one giant Hash biến động liên tục nếu mỗi request chỉ quan tâm một field.
- Với hot counter đơn, thay `GET+WATCH+SET` bằng `INCRBY`.
- Nếu conflict liên tục, cân nhắc script hoặc phân vùng dữ liệu.

### 17.2. Không tăng retry vô hạn để “tăng độ tin cậy”

Thêm retry có thể làm tỷ lệ thành công tốt hơn trong xung đột nhẹ, nhưng dưới contention cao, các retry làm tăng lưu lượng và áp lực lên chính key nóng. Cần giới hạn request deadline, backoff/jitter, queueing hoặc chuyển mô hình concurrency.

## 18. Giám sát và vận hành

| Metric / công cụ | Ý nghĩa | Cần lưu ý |
| --- | --- | --- |
| `transaction_attempts` | Số lần thử `WATCH→EXEC` | Đếm attempt, không chỉ request |
| `watch_conflicts` | Số lần `EXEC` bị null do WATCH | Metric ứng dụng, Redis không tự gắn business key |
| `retry_exhausted` | Request hết ngân sách retry | Dấu hiệu contention/hot key |
| `ambiguous_exec` | Timeout/mất kết nối quanh EXEC | Không cùng nghĩa với WATCH conflict |
| `transaction_latency_ms` | Thời gian từ WATCH tới kết thúc | Phân biệt thời gian chờ client và server |
| `INFO commandstats` | Số lệnh/CPU theo command | Không biết lý do nghiệp vụ của xung đột |
| `SLOWLOG GET 10` | Lệnh xử lý chậm phía server | Không gồm RTT/client processing |
| `INFO clients` | Connection và pool pressure | Nhiều attempts có thể giữ nhiều connection |
| `INFO memory` | Memory, eviction, pressure | Eviction watched key có thể gây abort |
| `ACL LOG` khi được cấp quyền | Lỗi quyền Redis | Không phải authorization người dùng cuối |

Ví dụ lệnh đọc trên Redis test:

```redis
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 10
```

### 18.1. Phân loại lỗi đúng

| Triệu chứng | Khả năng | Hành động |
| --- | --- | --- |
| `EXEC` trả `(nil)` | Watched key đổi | Retry từ WATCH hoặc trả conflict |
| `EXEC` có mảng nhưng một phần tử lỗi | Runtime command error | Không coi transaction đã rollback; đánh giá partial effects |
| `UNWATCH` không đổi dữ liệu | Đúng ngữ nghĩa | UNWATCH chỉ bỏ watch |
| WATCH qua connection A, EXEC qua B | Sai thiết kế connection | Giữ cùng Jedis connection |
| Mỗi lần giữ stock đều conflict | Hot key/long watch window | Đo key contention, rút ngắn cửa sổ, script |
| Sau timeout kho bị giảm hai lần | Ambiguous EXEC + retry không idempotent | Dùng reservation ID, reconcile |
| `CROSSSLOT` | Nhiều key khác slot | Hash tag hoặc đổi kiến trúc |
| Không đủ hàng nhưng transaction vẫn chạy | Thiếu kiểm tra ở client | Validate sau WATCH, trước MULTI |
| `WRONGTYPE` | Key bị ghi sai kiểu | Schema/namespace và quyền ghi |
| TTL hết hạn khiến transaction abort | WATCH nhận thấy expiry | Kiểm tra TTL và version |
| Sai số lượng sau nhiều service | Trạng thái ngoài Redis không transaction | Database source truth/outbox/saga |

## 19. Bài thực hành: tự kiểm chứng WATCH và UNWATCH

**Điều kiện:** dùng Redis test riêng, mọi key có tiền tố `lab:tx:005:`. Không dùng `FLUSHDB`/`FLUSHALL` hoặc xóa namespace của ứng dụng khác. Để kiểm chứng xung đột, cần **hai cửa sổ redis-cli khác connection**.

### 19.1. WATCH thành công khi không có cạnh tranh

```redis
SET lab:tx:005:counter 10
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 11
EXEC
GET lab:tx:005:counter
```

Kỳ vọng `EXEC` trả mảng chứa `OK`, `GET` cuối là 11.

### 19.2. WATCH abort khi key bị client khác sửa

**Terminal A:**

```redis
SET lab:tx:005:counter 10
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 11
```

**Terminal B (chạy trước A gọi EXEC):**

```redis
INCR lab:tx:005:counter
```

**Terminal A:**

```redis
EXEC
GET lab:tx:005:counter
```

Kỳ vọng `EXEC` A trả nil; counter vẫn là 11 do B. Nếu A muốn tăng thêm, A phải khởi động **attempt mới**:

```redis
WATCH lab:tx:005:counter
GET lab:tx:005:counter
MULTI
SET lab:tx:005:counter 12
EXEC
```

Kết quả mới thành công nếu không có xung đột khác.

### 19.3. UNWATCH khi không cần commit

```redis
SET lab:tx:005:stock 2
WATCH lab:tx:005:stock
GET lab:tx:005:stock
UNWATCH
```

Giả định muốn lấy 3 sản phẩm, vì stock=2 nên không được vào MULTI. Mục tiêu là xác minh `UNWATCH` trả `OK` và không làm stock đổi.

### 19.4. DISCARD bỏ hàng đợi lệnh

```redis
MULTI
SET lab:tx:005:discard-test should-not-exist
DISCARD
EXISTS lab:tx:005:discard-test
```

Kỳ vọng `EXISTS=0`, với điều kiện key chưa có từ lần chạy trước.

### 19.5. Xung đột từ chính connection sau WATCH

```redis
SET lab:tx:005:self 10
WATCH lab:tx:005:self
SET lab:tx:005:self 11
MULTI
SET lab:tx:005:self 12
EXEC
GET lab:tx:005:self
```

Kỳ vọng `EXEC` nil vì lệnh SET ngoài MULTI đã sửa key watched; giá trị cuối là 11. Đây là lỗi thường gặp khi ứng dụng có nhiều câu lệnh viết trước khi bắt đầu transaction.

### 19.6. Nhiều key được theo dõi

**Terminal A:**

```redis
SET lab:tx:005:stock 5
SET lab:tx:005:reserved 0
WATCH lab:tx:005:stock lab:tx:005:reserved
GET lab:tx:005:stock
GET lab:tx:005:reserved
MULTI
DECRBY lab:tx:005:stock 3
INCRBY lab:tx:005:reserved 3
```

**Terminal B:**

```redis
INCR lab:tx:005:reserved
```

**Terminal A:**

```redis
EXEC
GET lab:tx:005:stock
GET lab:tx:005:reserved
```

Kỳ vọng `EXEC` A bị abort dù chỉ `reserved` thay đổi, vì A đã WATCH cả hai key. Sau cùng stock=5, reserved=1, trừ khi có thao tác ngoài bài test.

### 19.7. Khác biệt giữa lỗi runtime và WATCH conflict

```redis
SET lab:tx:005:wrongtype hello
MULTI
INCR lab:tx:005:wrongtype
SET lab:tx:005:marker updated
EXEC
GET lab:tx:005:marker
```

Kỳ vọng `EXEC` trả mảng gồm một lỗi của `INCR` và thành công của `SET`; `marker` thành `updated`. Đây **không** phải WATCH abort và transaction Redis **không rollback** lệnh khác.

### 19.8. Dọn đúng key của bài

```redis
UNLINK lab:tx:005:stock lab:tx:005:reserved lab:tx:005:counter
UNLINK lab:tx:005:self lab:tx:005:wrongtype lab:tx:005:marker
UNLINK lab:tx:005:discard-test lab:tx:005:discard-demo
UNLINK lab:tx:005:ttl lab:tx:005:initially-absent
UNLINK lab:tx:005:key lab:tx:005:order:100
```

Chỉ xóa những key **do bạn sở hữu** trên Redis test. Không chạy ví dụ có ghi đè trên hệ thống đang phục vụ người dùng.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `GET counter` rồi `SET counter old+1` có thể bị lost update dù từng lệnh Redis là nguyên tử?

**Câu 2.** `MULTI/EXEC` bảo đảm điều gì, và vì sao vẫn cần `WATCH` khi điều kiện nghiệp vụ phụ thuộc dữ liệu đọc trước đó?

**Câu 3.** Hãy viết thứ tự lệnh đúng để chỉ giảm stock nếu stock ≥ 3 và tránh hai client cùng dùng giá trị cũ.

**Câu 4.** Một client gọi `WATCH key` rồi `GET key`. Client khác sửa key, sau đó giá trị được trả lại như cũ. `EXEC` đầu tiên có chắc được phép commit không?

**Câu 5.** `EXEC` trả null trên RESP2/RESP3 có nghĩa gì? Các lệnh queued của attempt đó đã chạy chưa?

**Câu 6.** `EXEC` trả một mảng có chứa lỗi runtime của `INCR`. Có chắc mọi lệnh sau nó đã rollback không?

**Câu 7.** Nên dùng `UNWATCH` khi nào? `UNWATCH` khác `DISCARD` ra sao?

**Câu 8.** Sau một lần `EXEC` bị abort do watched key đổi, ứng dụng có cần `UNWATCH` rồi mới WATCH lại không?

**Câu 9.** Vì sao `WATCH` và `EXEC` phải chạy trên cùng một connection? Rủi ro khi mượn Jedis từ pool rồi trả lại trước EXEC?

**Câu 10.** Từ Redis 6.0.9, một key watched hết hạn có thể gây điều gì? `WATCH` có tự gia hạn TTL không?

**Câu 11.** Tại sao `INCRBY` thường tốt hơn việc dùng `WATCH + GET + MULTI + SET` cho một counter đơn?

**Câu 12.** Một request đặt hàng đã được Redis EXEC thành công nhưng Java timeout trước khi nhận kết quả. Có được retry vô điều kiện không? Cần cơ chế nào?

**Câu 13.** Redis Cluster chứa `stock:sku17` và `reserved:sku17` trên hai hash slot. Có dùng WATCH và transaction nhiều key như một transaction toàn cluster được không?

**Câu 14.** Tại sao WATCH một Hash có nhiều field cập nhật thường xuyên có thể gây xung đột dù trạng thái nghiệp vụ quan trọng chưa đổi?

**Câu 15.** Thế nào là retry có giới hạn, backoff/jitter, và vì sao chúng quan trọng khi stock là hot key?

**Câu 16.** Lua/Redis Function có lợi thế gì khi điều kiện và ghi cần nằm phía server? Lua script có tự rollback những ghi đã xảy ra trước một lỗi runtime không?

**Câu 17.** Nếu ứng dụng cần giao dịch tiền trên PostgreSQL và Redis trong cùng một thao tác, WATCH có giải quyết transaction phân tán không?

**Câu 18.** Hãy nêu hai tình huống OCC cần retry và hai tình huống nên dừng để sửa dữ liệu/logic thay vì retry vô hạn.

**Gợi ý đáp án:** (1) Lệnh xen kẽ làm hai client đọc cùng giá trị cũ. (2) MULTI/EXEC không cho chen lệnh trong giai đoạn EXEC nhưng không xác minh snapshot đọc trước; WATCH cho phép abort khi watched key đổi. (3) WATCH stock → GET → kiểm tra → MULTI → DECRBY → EXEC → xử lý null. (4) Không; WATCH theo dõi sửa đổi, không chỉ so giá trị cuối. (5) Transaction bị hủy, không lệnh queued nào thực thi. (6) Không; Redis không rollback lỗi runtime. (7) UNWATCH khi bỏ nhánh trước transaction, DISCARD bỏ hàng đợi đã MULTI. (8) Không bắt buộc; EXEC tự unwatch. (9) Watch gắn với connection; dùng khác connection không giữ điều kiện. (10) Có thể abort; WATCH không gia hạn TTL. (11) Một lệnh nguyên tử ít RTT hơn. (12) Không; cần idempotency/reconciliation. (13) Không; thiết kế cùng hash slot hoặc đổi kiến trúc. (14) Conflict ở cấp key toàn Hash. (15) Giới hạn tải khi cạnh tranh cao. (16) Kiểm tra và ghi nguyên tử ở server; script không có rollback tổng quát. (17) Không, dùng transaction DB/outbox/saga. (18) WATCH conflict/reshard có thể retry sau đọc lại; WRONGTYPE/malformed data cần sửa nguồn.

## Tài liệu tham khảo

- [Redis Transactions — MULTI, EXEC, DISCARD, WATCH và optimistic locking](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis WATCH — theo dõi key trong transaction](https://redis.io/docs/latest/commands/watch/)
- [Redis UNWATCH — xóa trạng thái theo dõi](https://redis.io/docs/latest/commands/unwatch/)
- [Redis MULTI — bắt đầu transaction](https://redis.io/docs/latest/commands/multi/)
- [Redis EXEC — kết quả và WATCH abort](https://redis.io/docs/latest/commands/exec/)
- [Redis DISCARD — hủy hàng đợi lệnh](https://redis.io/docs/latest/commands/discard/)
- [Redis EXPIRE — TTL và thay đổi watched key](https://redis.io/docs/latest/commands/expire/)
- [Redis FAQ — key hết hạn trong MULTI/EXEC](https://redis.io/faq/doc/11ed4zroc6/can-a-key-expire-within-a-multi-exec-transaction)
- [Redis Jedis — Pipelines and transactions](https://redis.io/docs/latest/develop/clients/jedis/transpipe/)
- [Redis scripting — server-side atomicity và lỗi script](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis SET — NX và các option CAS theo phiên bản](https://redis.io/docs/latest/commands/set/)
- [Redis Cluster specification — hash slot và multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis persistence — AOF, RDB, replication và durability](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)

**Ghi nhớ:** `WATCH` là cơ chế **optimistic concurrency control**: theo dõi key **trước khi đọc**, kiểm tra điều kiện ở client, rồi gọi `EXEC` để chỉ commit nếu key không thay đổi. `EXEC` trả null khi có xung đột và các lệnh queued **chưa chạy**; `UNWATCH` chủ động bỏ theo dõi nếu không tiếp tục. WATCH không phải mutex, không thay transaction của database ngoài Redis, không ngăn duplicate request và không cung cấp rollback runtime. Thiết kế thực tế cần retry giới hạn, xử lý timeout không chắc kết quả, idempotency và quan sát contention; khi có lệnh nguyên tử sẵn hoặc Lua/Function phù hợp, hãy cân nhắc chúng để giảm round-trip và cửa sổ xung đột.
