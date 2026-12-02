# MULTI, EXEC và hàng đợi lệnh giao dịch trong Redis

Redis xử lý nhiều thao tác dữ liệu rất nhanh, nhưng ứng dụng thường phải thực hiện **một nhóm lệnh có liên hệ về mặt nghiệp vụ**: tăng bộ đếm rồi ghi lịch sử, thêm sự kiện mới rồi cắt List về độ dài cố định, hoặc cập nhật nhiều field và công bố trạng thái nhất quán. Nếu gửi từng lệnh độc lập, client khác có thể nhìn thấy **trạng thái trung gian** hoặc lệnh thứ hai không được gửi khi client gặp lỗi.

Redis cung cấp cặp lệnh **`MULTI`** và **`EXEC`** để gom một chuỗi lệnh thành **giao dịch Redis**:

- `MULTI` bắt đầu chế độ giao dịch trên **kết nối hiện tại**.
- Các lệnh gửi tiếp theo được đưa vào **hàng đợi của giao dịch**, thường nhận phản hồi `QUEUED` thay vì kết quả thực thi.
- `EXEC` yêu cầu Redis **thực thi lần lượt các lệnh đã xếp hàng**, không để lệnh từ client khác xen vào giữa giai đoạn thực thi đó.
- `DISCARD` bỏ hàng đợi, thoát chế độ giao dịch mà không chạy những lệnh đang chờ.

Điểm quan trọng nhất: **giao dịch Redis có tính nguyên tử về lịch thực thi của nhóm lệnh, nhưng không có rollback kiểu SQL khi một lệnh phát sinh lỗi lúc chạy**. Hiểu nhầm điều này dễ dẫn tới mất cập nhật, ghi dữ liệu nửa chừng về mặt nghiệp vụ hoặc xử lý retry không an toàn.

Bài thuộc chương **Giao dịch và đồng thời** của mô-đun Redis, liên hệ trực tiếp với String, Hash, Set, Sorted Set, Streams, TTL, cache, thiết kế khóa, replication, clustering, Java client và chẩn đoán hiệu năng. Nội dung tập trung vào **MULTI, EXEC và hàng đợi lệnh giao dịch**; `WATCH`, pipeline và Lua được giới thiệu trong vai trò làm rõ giới hạn và cách ứng dụng chúng an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vòng đời một giao dịch Redis từ `MULTI`, nhận `QUEUED`, đến `EXEC` hoặc `DISCARD`.
2. Giải thích sự khác nhau giữa **xếp hàng lệnh**, **thực thi lệnh** và **quan sát kết quả**.
3. Đọc đúng cấu trúc kết quả của `EXEC` và ánh xạ từng phần tử phản hồi với từng lệnh đã xếp hàng.
4. Phân biệt **lỗi lúc đưa lệnh vào hàng đợi** với **lỗi trong quá trình EXEC** và hệ quả của từng loại.
5. Nêu chính xác bảo đảm: các lệnh được chạy liền mạch, không có lệnh client khác xen vào, nhưng **không tự khôi phục mọi thay đổi đã chạy**.
6. Dùng `DISCARD` để hủy giao dịch chưa thực thi và hiểu trạng thái gắn với **một kết nối client**.
7. Nhận biết khi nào cần `WATCH` để thực hiện kiểm tra–cập nhật theo kiểu optimistic locking thay vì chỉ dùng `MULTI/EXEC`.
8. Phân biệt transaction, pipeline và Lua; chọn giải pháp phù hợp cho update dữ liệu trong ứng dụng Java.
9. Nhận diện những ràng buộc Redis Cluster, TTL, persistence, replication, timeout và idempotency.
10. Tự làm lab trên Redis CLI và diễn giải các tình huống nhiều client ghi đồng thời.

## 2. Tại sao gom lệnh thành giao dịch?

Xét một List lưu ba hoạt động gần nhất, phần tử mới ở bên trái:

```text
LPUSH recent:activities:user:42 new-event
LTRIM recent:activities:user:42 0 2
```

Nếu hai lệnh được gửi độc lập:

1. `LPUSH` thêm một phần tử.
2. Một client khác có thể chạy `LRANGE` **ngay sau LPUSH nhưng trước LTRIM** và thấy bốn phần tử.
3. Nếu writer mất kết nối hoặc ứng dụng crash trước `LTRIM`, danh sách có thể còn dài hơn giới hạn.

Nếu đặt trong transaction:

```text
MULTI
LPUSH recent:activities:user:42 new-event
LTRIM recent:activities:user:42 0 2
EXEC
```

Redis sẽ thực thi hai thao tác cập nhật **liên tiếp** khi nhận `EXEC`; client khác không thể đọc xen giữa `LPUSH` và `LTRIM` trong cùng một lần thực thi transaction.

Đây là giá trị chính của transaction: **nhóm các lệnh theo một ranh giới thực thi có tính cô lập**.

### 2.1. Những điều transaction không tự làm

- Không thực thi lệnh ngay khi nhận `QUEUED`.
- Không cung cấp khả năng dùng kết quả một lệnh đang chờ để quyết định câu lệnh kế tiếp **trong cùng giao dịch** ở phía client.
- Không tự rollback mọi lệnh đã thành công nếu một lệnh chạy sau đó gặp lỗi.
- Không ngăn các client khác sửa dữ liệu trong khoảng **sau `MULTI` nhưng trước `EXEC`**, vì các lệnh của transaction chưa chạy.
- Không tự làm nhiều bước ở Redis và database ngoài Redis thành một giao dịch phân tán.
- Không bảo đảm retry sau mất phản hồi sẽ an toàn với những lệnh không idempotent.

Vì vậy, transaction không thay thế thiết kế nghiệp vụ, kiểm soát concurrency và quan sát lỗi.

## 3. Cú pháp `MULTI`, `EXEC`, `DISCARD`

| Lệnh | Cú pháp | Vai trò | Phản hồi thường gặp |
| --- | --- | --- | --- |
| `MULTI` | `MULTI` | Bắt đầu transaction trên connection | `OK` |
| Một lệnh hợp lệ trong transaction | Ví dụ `INCR key` | Đưa lệnh vào hàng đợi, chưa chạy | `QUEUED` |
| `EXEC` | `EXEC` | Thực thi các lệnh đã xếp hàng | Mảng kết quả theo thứ tự lệnh |
| `DISCARD` | `DISCARD` | Hủy transaction chưa chạy | `OK` |
| `WATCH` | `WATCH key [key ...]` | Theo dõi key cho optimistic locking, **gọi trước MULTI** | `OK` |
| `UNWATCH` | `UNWATCH` | Bỏ cơ chế theo dõi key | `OK` |

Cách gửi trong một phiên `redis-cli` tương tác:

```redis
MULTI
INCR demo:tx:counter
GET demo:tx:counter
EXEC
```

**Mọi lệnh trên phải thuộc cùng một kết nối.** Gọi `redis-cli MULTI` trong tiến trình CLI thứ nhất, rồi `redis-cli INCR ...` ở tiến trình CLI thứ hai **không** làm lệnh thứ hai được đưa vào transaction thứ nhất.

### 3.1. Sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> Normal: Kết nối sẵn sàng
    Normal --> InMulti: MULTI -> OK
    InMulti --> InMulti: Lệnh hợp lệ -> QUEUED
    InMulti --> AbortedQueue: Lệnh lỗi lúc queue
    InMulti --> Normal: DISCARD -> OK
    InMulti --> Executing: EXEC
    AbortedQueue --> Normal: EXEC -> EXECABORT
    AbortedQueue --> Normal: DISCARD
    Executing --> Normal: Trả mảng kết quả
    Normal --> [*]
```

Sơ đồ là **mô hình học tập**; nó biểu diễn hành vi cốt lõi. Một connection bị đóng trước `EXEC` cũng làm hàng đợi transaction chưa chạy trên connection đó không còn khả dụng để thực thi.

## 4. Lab 1: lần đầu quan sát `QUEUED` và `EXEC`

Giả định có một Redis standalone dành riêng cho lab tại `127.0.0.1:6379`. Ví dụ chỉ thao tác key `demo:tx:*`.

### 4.1. Chuẩn bị key

Từ terminal thường:

```bash
redis-cli SET demo:tx:counter 0
redis-cli GET demo:tx:counter
```

Kết quả `GET` là `"0"`. Sau đó mở **một phiên CLI tương tác**:

```bash
redis-cli
```

Nhập tuần tự:

```redis
MULTI
INCR demo:tx:counter
INCR demo:tx:counter
GET demo:tx:counter
EXEC
```

Phản hồi về mặt ngữ nghĩa:

```text
MULTI                       -> OK
INCR demo:tx:counter        -> QUEUED
INCR demo:tx:counter        -> QUEUED
GET demo:tx:counter         -> QUEUED

EXEC ->
1) (integer) 1
2) (integer) 2
3) "2"
```

**Giải thích:**

- Khi nhận `QUEUED`, Redis **chưa** tăng counter.
- `EXEC` chạy lệnh thứ nhất: `INCR` biến 0 thành 1.
- Lệnh thứ hai: `INCR` biến 1 thành 2.
- Lệnh thứ ba: `GET` đọc trạng thái sau hai lượt tăng, là `"2"`.
- Kết quả được trả về thành **mảng**, vị trí 1, 2, 3 tương ứng thứ tự ba lệnh đã đưa vào hàng đợi.

Trong thực tế, output của RESP2/RESP3 hoặc thư viện Java có thể hiển thị khác, nhưng **thứ tự kết quả vẫn theo thứ tự lệnh đã chạy**.

### 4.2. Vì sao lệnh `GET` cũng bị xếp hàng?

Giữa `MULTI` và `EXEC`, một lệnh `GET` bình thường không trả dữ liệu cho ứng dụng ngay. Nó nhận `QUEUED` và chỉ có kết quả thực sau khi `EXEC`.

Do đó, mã dạng:

```text
MULTI
GET inventory:42 -> ?
if value > 0 then DECR inventory:42
EXEC
```

**không phải một chương trình tương tác hợp lệ như nhiều người hình dung**: giá trị trả về của `GET` chưa có lúc ứng dụng muốn quyết định nhánh `if`.

Nếu logic phải đọc giá trị rồi **quyết định có ghi hay không**, hãy dùng `WATCH` trước transaction, hoặc dùng một script Lua/Redis Function ngắn để logic kiểm tra–cập nhật được thực thi phía Redis.

### 4.3. Lệnh `EXEC` rỗng

Một phiên tương tác:

```redis
MULTI
EXEC
```

Nếu không có lệnh nào được xếp hàng, `EXEC` trả một mảng rỗng, không làm thay đổi key. Đây là hành vi hợp lệ; đừng nhầm mảng rỗng với transaction bị hủy do `WATCH`. Trường hợp WATCH abort trả **null/nil**, khác mảng rỗng.

## 5. Hàng đợi lệnh giao dịch hoạt động thế nào?

Khi client gọi `MULTI`, connection chuyển sang chế độ transaction. Lệnh hợp lệ gửi sau đó được **ghi nhận theo đúng thứ tự gửi**, thay vì được thực thi ngay.

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: MULTI
    R-->>A: OK
    A->>R: SET demo:tx:state processing
    R-->>A: QUEUED
    B->>R: GET demo:tx:state
    R-->>B: Giá trị trước transaction
    A->>R: SET demo:tx:flag 1
    R-->>A: QUEUED
    A->>R: EXEC
    Note over R: Thực thi SET state rồi SET flag liền nhau
    R-->>A: [OK, OK]
    B->>R: GET demo:tx:state
    R-->>B: processing
```

Sơ đồ cho thấy **giữa `MULTI` và `EXEC`**, Redis vẫn phục vụ lệnh từ những connection khác, và những lệnh đã được queue của client A **chưa tác động lên dữ liệu**.

### 5.1. Hàng đợi gắn với connection, không gắn với key

Transaction state là trạng thái của **client connection**:

- Connection A gọi `MULTI` sẽ queue các lệnh tiếp theo của **A**.
- Connection B không tự tham gia transaction đó, dù cùng thao tác một key.
- Nếu ứng dụng dùng **connection pool**, không được gửi `MULTI` trên connection X rồi `EXEC` trên connection Y.
- Nếu nhiều request dùng chung một connection được để ở trạng thái transaction ngoài ý muốn, các lệnh của request khác có thể bị xếp hàng nhầm, gây lỗi rất khó tìm.

Một số thư viện Java cung cấp API transaction có thể giữ connection hoặc tạo callback riêng. Hãy hiểu **phạm vi sở hữu kết nối** của API đó, không chỉ gọi ba phương thức rồi giả định chúng cùng phiên.

### 5.2. Redis thực hiện thứ tự nào?

Các lệnh **trong một EXEC** được thực thi theo thứ tự chúng đã xếp hàng. Redis không tự sắp lại để tối ưu nghiệp vụ:

```text
MULTI
SET demo:tx:a 1
SET demo:tx:a 2
GET demo:tx:a
EXEC
```

`GET` trong kết quả `EXEC` thấy `"2"`. Hai lệnh `SET` trước không bị gộp thành một command từ góc nhìn transaction; chúng được chạy theo thứ tự.

### 5.3. Trả kết quả sau khi chạy xong

`EXEC` không trả ngay toàn bộ giá trị lúc bạn queue. Nếu một command trả mảng, số hoặc lỗi, phần tử kết quả trong mảng `EXEC` giữ đúng kiểu/ngữ nghĩa của command tương ứng.

Ứng dụng không nên chỉ kiểm tra rằng `EXEC` trả về “một mảng không rỗng” rồi kết luận **mọi lệnh đã thành công**: một phần tử của mảng có thể là **lỗi runtime**.

## 6. Bảo đảm nguyên tử của lịch thực thi

Trong giao dịch Redis, một khi `EXEC` bắt đầu chạy, **lệnh từ những client khác không được xen vào giữa các lệnh thuộc transaction đó** trên node thực thi. Đây là cơ sở để giữ các trạng thái liên quan nhất quán đối với những client khác.

Ví dụ một key có hai field Hash:

```redis
MULTI
HSET demo:tx:order:1001 status shipped
HSET demo:tx:order:1001 updatedBy worker-a
EXEC
```

Một client khác đọc Hash giữa hai lệnh trên **không được thực thi xen vào giữa** transaction. Khi transaction hoàn tất, cả hai cập nhật thành công nếu chúng đều hợp lệ.

**Nhưng** không có nghĩa việc đọc hai field bằng **hai request độc lập ở các thời điểm khác nhau** luôn tạo ra một snapshot nghiệp vụ thống nhất. Nếu consumer cần đọc một snapshot cùng thời điểm, dùng một lệnh như `HMGET`/`HGETALL` trong phạm vi phù hợp, hoặc thiết kế transaction đọc với cách diễn giải rõ.

### 6.1. Các tính chất cần phân biệt

| Điều mong muốn | `MULTI/EXEC` cung cấp? | Ghi chú |
| --- | --- | --- |
| Chạy các lệnh đã queue theo thứ tự | **Có** | Lệnh chỉ chạy sau `EXEC` |
| Client khác chen lệnh giữa các lệnh trong EXEC | **Không** | Đây là tính cô lập lúc thực thi |
| Tự kiểm tra điều kiện theo giá trị GET đang queue | **Không** | Phải dùng WATCH / script cho read-modify-write |
| Rollback mọi cập nhật đã thành công nếu lệnh sau lỗi | **Không** | Phân biệt lỗi queue-time và runtime |
| Giao dịch xuyên Redis và database ngoài | **Không** | Cần thiết kế idempotency/outbox/saga theo nhu cầu |
| Giao dịch nhiều key khác slot trong Cluster | **Không** | Thường phải cùng hash slot và node |
| Bảo đảm không mất dữ liệu khi điện/máy chủ hỏng | **Không chỉ bằng MULTI/EXEC** | Phụ thuộc persistence/replication/backup |
| Tự chống retry trùng tác động | **Không** | Cần idempotency ở tầng nghiệp vụ |

### 6.2. Nguyên tử thực thi không đồng nghĩa rollback

Trong database quan hệ, người học thường chờ một transaction “hoặc tất cả thành công hoặc tất cả bị hoàn tác”. Redis **không hỗ trợ rollback lệnh đã thực thi bên trong `EXEC`** theo cách này.

Đối với các lệnh hợp lệ và dữ liệu đúng kiểu, cách chạy liền mạch có thể đáp ứng nhu cầu ứng dụng. Nhưng khi xảy ra **lỗi runtime**, trạng thái sau `EXEC` có thể bao gồm **một số thay đổi đã thành công** và các lệnh bị lỗi.

Đây là khác biệt phải nhớ trước khi dùng transaction cho chuyển tiền, trừ tồn kho hoặc những thao tác quan trọng.

## 7. Hai loại lỗi: lúc queue và lúc EXEC

Đây là phần thường gây nhầm lẫn nhất của `MULTI/EXEC`.

### 7.1. Lỗi **lúc đưa lệnh vào hàng đợi**

Một số lỗi Redis có thể xác định **trước khi chạy lệnh**, chẳng hạn cú pháp sai, sai số lượng argument, tên command không tồn tại hoặc tình trạng Redis không thể queue command theo cơ chế bảo vệ tài nguyên.

Ví dụ trong phiên `redis-cli` tương tác:

```bash
redis-cli UNLINK demo:tx:queue-error
redis-cli
```

```redis
MULTI
SET demo:tx:queue-error created
SET demo:tx:queue-error
EXEC
```

Diễn giải kết quả:

```text
MULTI                            -> OK
SET demo:tx:queue-error created  -> QUEUED
SET demo:tx:queue-error          -> ERR wrong number of arguments ...
EXEC                             -> EXECABORT Transaction discarded ...
```

Redis đánh dấu transaction có lỗi khi queue. Khi `EXEC`, **toàn bộ transaction chưa được thực thi và bị hủy**. Lệnh `SET ... created` hợp lệ đã queue cũng **không chạy**.

Do đó:

```bash
redis-cli GET demo:tx:queue-error
```

sẽ cho nil nếu key được chuẩn bị không tồn tại và không có client khác ghi.

**Đừng hiểu `QUEUED` của các lệnh hợp lệ trước đó là đã ghi dữ liệu.**

### 7.2. Lỗi **khi EXEC đang thực thi**

Một lệnh có cú pháp hợp lệ nhưng khi chạy lại gặp dữ liệu **sai kiểu** hoặc giá trị không hợp lệ về mặt dữ liệu. Redis không nhất thiết biết trước kiểu key lúc queue, vì dữ liệu có thể thay đổi trước `EXEC`.

Ví dụ:

```bash
redis-cli SET demo:tx:wrongtype "this-is-string"
redis-cli UNLINK demo:tx:marker
redis-cli
```

Trong CLI tương tác:

```redis
MULTI
LPUSH demo:tx:wrongtype item-1
SET demo:tx:marker done
EXEC
```

Phản hồi khái niệm:

```text
LPUSH ...  -> QUEUED
SET ...    -> QUEUED

EXEC ->
1) (error) WRONGTYPE Operation against a key holding the wrong kind of value
2) OK
```

`LPUSH` lỗi vì `demo:tx:wrongtype` đang là **String** chứ không phải List. Nhưng lệnh `SET demo:tx:marker done` **vẫn chạy thành công**. Sau đó:

```bash
redis-cli GET demo:tx:marker
redis-cli TYPE demo:tx:wrongtype
```

Kỳ vọng marker là `"done"` và key đầu vẫn có kiểu `string`.

**Đây không phải lỗi của Redis.** Nó là chủ đích: Redis không rollback những command khác vì một command bị lỗi runtime.

### 7.3. Bảng phân biệt ba kết quả của `EXEC`

| Tình huống | Trạng thái sau `EXEC` | Kết quả |
| --- | --- | --- |
| Tất cả lệnh đã queue hợp lệ, lúc chạy không lỗi | Chạy đủ mọi lệnh theo thứ tự | Mảng kết quả thành công |
| Một lệnh **lỗi lúc queue** | Transaction bị loại bỏ, không chạy lệnh nào | `EXECABORT` |
| Một lệnh **lỗi runtime** bên trong `EXEC` | Một số lệnh thành công vẫn giữ thay đổi | Mảng có phần tử lỗi và phần tử thành công |
| `WATCH` phát hiện key bị thay đổi trước `EXEC` | Không thực thi nhóm lệnh đã queue | Null/nil thay vì mảng kết quả |
| Client đã `DISCARD` trước `EXEC` | Không còn transaction để chạy | `DISCARD` trả OK; `EXEC` ngoài transaction sẽ lỗi |

Một ứng dụng Java phải phân biệt **lỗi của cả lần EXEC** với **lỗi nằm trong từng phần tử kết quả**. Không coi transaction là thành công chỉ vì kết nối không bị đóng.

## 8. `DISCARD`: hủy hàng đợi trước khi chạy

`DISCARD` dùng khi một transaction chưa `EXEC` phải bị bỏ:

```bash
redis-cli SET demo:tx:discard original
redis-cli
```

Trong phiên tương tác:

```redis
MULTI
SET demo:tx:discard changed
INCR demo:tx:counter
DISCARD
GET demo:tx:discard
```

Kỳ vọng:

- Hai lệnh `SET` và `INCR` trong transaction trả `QUEUED`.
- `DISCARD` trả `OK`.
- `GET demo:tx:discard` chạy **bình thường ngoài transaction** và vẫn đọc `"original"`.
- Bộ đếm không bị tăng bởi lệnh `INCR` đã bị loại bỏ.

Nếu bạn gọi `EXEC` ngay sau `DISCARD`, Redis trả lỗi kiểu **EXEC without MULTI**, vì connection đã thoát chế độ transaction.

### 8.1. DISCARD không phải rollback sau khi EXEC

`DISCARD` chỉ hủy **hàng đợi chưa thực thi**. Nó không thể hoàn tác những thay đổi của transaction đã hoàn tất.

Nếu công việc đã chạy một phần ở mức nghiệp vụ, cần một cơ chế **compensating action**, kiểm tra kết quả hoặc phục hồi từ nguồn dữ liệu khác. Không tìm cách gọi `DISCARD` như một lệnh `ROLLBACK` của SQL sau `EXEC`.

### 8.2. Hủy giữa lúc gặp lỗi ở ứng dụng

Nếu service xây một transaction rồi phát hiện lỗi **trước EXEC**, nên gọi `DISCARD` hoặc đóng đúng connection để không để transaction state tồn tại cho request sau. Tuy nhiên phải phân biệt giữa “biết chắc chưa EXEC” và “đã gửi EXEC nhưng mất phản hồi”; trường hợp thứ hai có kết quả **không xác định** ở phía client và không thể giải quyết bằng DISCARD.

## 9. Đồng thời: vì sao MULTI/EXEC chưa giải bài toán đọc–sửa–ghi?

Giả sử hai service cùng muốn đặt một đơn hàng bằng cách giảm tồn kho nếu còn hàng:

```text
stock:item:42 = 1

Client A: GET stock:item:42 -> 1
Client B: GET stock:item:42 -> 1

Client A: MULTI
          DECR stock:item:42
          EXEC           -> 0

Client B: MULTI
          DECR stock:item:42
          EXEC           -> -1
```

**Cả hai transaction đều được thực thi nguyên tử**, nhưng logic nghiệp vụ “không bán vượt tồn kho” bị vi phạm. Lý do: điều kiện `stock > 0` được kiểm tra **ở ngoài** giao dịch, tại những thời điểm khác nhau.

**Kết luận:** `MULTI/EXEC` đảm bảo không có xen lệnh **trong khi EXEC chạy**, nhưng **không tự kiểm tra một giá trị được đọc trước transaction có còn đúng vào lúc EXEC hay không**.

### 9.1. Khi chỉ cần tăng counter, ưu tiên lệnh nguyên tử đơn

Với một counter không cần điều kiện phức tạp, dùng:

```bash
redis-cli INCR demo:tx:counter
redis-cli DECR demo:tx:counter
redis-cli HINCRBY demo:tx:metrics hits 1
```

Mỗi lệnh cập nhật một giá trị của Redis theo cơ chế nguyên tử ở cấp lệnh, tránh mất cập nhật do `GET → tính ở Java → SET`.

**Không bọc mọi `INCR` đơn lẻ trong MULTI/EXEC nếu không có lệnh phụ thuộc**. Transaction không khiến một lệnh tăng đơn trở nên “nguyên tử hơn”.

## 10. `WATCH`: optimistic locking trước MULTI

`WATCH` giúp ứng dụng theo dõi một hoặc nhiều key. Nếu các key đang WATCH bị thay đổi bởi client khác (hoặc sự kiện thay đổi được Redis tính là modification) **trước khi EXEC**, Redis có thể từ chối transaction bằng kết quả null/nil.

**Thứ tự bắt buộc về ý tưởng:**

```text
WATCH key
GET key                 # đọc giá trị ở ngoài MULTI
kiểm tra điều kiện
MULTI
các lệnh cập nhật
EXEC                    # chạy hoặc trả null nếu WATCH thất bại
```

`WATCH` là cơ chế **optimistic concurrency**, không khóa key và không khiến writer khác phải chờ.

### 10.1. Lab hai client: quan sát WATCH abort

Chuẩn bị:

```bash
redis-cli SET demo:tx:watched 10
```

Mở **hai phiên `redis-cli` tương tác riêng**.

**Client A:**

```redis
WATCH demo:tx:watched
GET demo:tx:watched
```

A thấy `10`. Chưa gọi MULTI.

**Client B:**

```redis
INCR demo:tx:watched
```

B làm giá trị thành `11`.

**Client A tiếp tục:**

```redis
MULTI
SET demo:tx:watched 9
EXEC
```

Vì key được WATCH đã bị B thay đổi, `EXEC` của A trả **nil/null** và **không chạy `SET ... 9`**.

Sau đó:

```redis
GET demo:tx:watched
```

Giá trị vẫn là `11` trong ví dụ, giả sử không có writer khác.

### 10.2. WATCH hoạt động như vòng retry có điều kiện

Pseudocode thuật toán trừ tồn kho:

```text
reserveOne(key):
    loop with retry limit:
        WATCH key
        current = GET key

        if current is missing or current <= 0:
            UNWATCH
            return OUT_OF_STOCK

        MULTI
        DECR key
        result = EXEC

        if result == null:       # optimistic conflict
            backoff()
            continue

        validate every EXEC result
        return RESERVED

    return CONFLICT_RETRY_EXHAUSTED
```

Những điều cần làm ở code production:

- **Đọc GET ngoài MULTI** để biết giá trị hiện tại.
- Kiểm tra kiểu giá trị, độ lớn, số lượng cần trừ.
- `UNWATCH` nếu không dùng transaction sau bước kiểm tra.
- Sau `EXEC` thành công hoặc `DISCARD`, trạng thái WATCH được xóa theo cơ chế Redis.
- Giới hạn retry, backoff và đo conflict rate; không quay vòng vô hạn trên key nóng.
- Nếu nhiều key liên quan, đảm bảo WATCH đúng các key cần kiểm soát và tuân thủ Redis Cluster.

### 10.3. WATCH không phải giải pháp cho mọi nghiệp vụ

`WATCH` tránh stale-read overwrite khi điều kiện được kiểm tra đúng; nó **không**:

- Cung cấp transaction xuyên database ngoài.
- Cứu một lần side effect đã thực hiện trước khi EXEC.
- Khử duplicate request khi client retry sau timeout.
- Giúp xử lý thuận tiện những logic phức tạp có hàng trăm vòng kiểm tra trên một key rất nóng.

Với điều kiện ngắn, ví dụ **đọc stock, kiểm tra, trừ nếu đủ**, một script Lua hoặc Redis Function có thể gộp logic vào một lần gọi, tránh vòng WATCH conflict lặp lại. Nhưng script dài cũng có chi phí và **không có rollback tổng quát cho mọi lỗi runtime**.

## 11. `WATCH` và `UNWATCH`: thời điểm, expire và kết nối

### 11.1. WATCH phải được đặt trước MULTI

Ví dụ **đúng về ý tưởng**:

```redis
WATCH demo:tx:balance
GET demo:tx:balance
MULTI
SET demo:tx:balance 80
EXEC
```

Nếu trong cùng phiên bạn cố gọi `WATCH` sau `MULTI`, Redis sẽ không cung cấp cách thêm WATCH giống trình tự trên. Hãy dùng `WATCH` trước khi bắt đầu queue lệnh.

### 11.2. Những thao tác nào khiến WATCH thất bại?

Key được WATCH có thể bị sửa bởi writer khác: `SET`, `DEL`, `INCR`, sửa field Hash hoặc các thay đổi phù hợp với cơ chế theo dõi của Redis. **Key hết hạn hoặc bị eviction** cũng có thể khiến WATCH bị vô hiệu, theo hành vi của phiên bản Redis được triển khai (đặc biệt Redis 6.0.9 trở lên tính key expiration như modification của WATCH).

Khi làm việc với TTL, đừng chỉ suy luận “không có client nào sửa thì WATCH chắc chắn vẫn hợp lệ”. Các sự kiện tự động xóa key và cấu hình eviction cũng có thể tham gia.

### 11.3. UNWATCH dùng khi không tiếp tục commit

```redis
WATCH demo:tx:balance
GET demo:tx:balance
UNWATCH
```

`UNWATCH` bỏ các key đang được theo dõi. Nếu ứng dụng quyết định không giao dịch vì dữ liệu không hợp lệ hoặc không đủ số dư, nên làm sạch trạng thái connection trước khi trả về pool.

`EXEC` và `DISCARD` cũng bỏ trạng thái WATCH tương ứng, dù EXEC thành công hay transaction bị hủy. Với connection pool, luôn xét các nhánh exception, timeout và cancellation để không trả một connection đang mở transaction cho request khác.

## 12. Transaction khác gì với pipeline?

**Pipelining** là tối ưu **cách gửi lệnh qua mạng**: client gửi nhiều command mà không phải chờ từng phản hồi. **MULTI/EXEC** là cơ chế **gom lệnh để Redis thực thi liền mạch**.

| Tiêu chí | Pipelining | MULTI/EXEC |
| --- | --- | --- |
| Mục tiêu chính | Giảm round trips/network latency | Không cho lệnh client khác xen vào giữa khi chạy nhóm lệnh |
| Gửi nhiều lệnh trước khi đọc response | **Có** | Có thể, nhưng lệnh nhận QUEUED trước EXEC |
| Đảm bảo các lệnh không bị xen bởi client khác | **Không chỉ vì pipeline** | **Có trong giai đoạn EXEC** |
| Kết quả của lệnh đầu có dùng ngay để quyết định lệnh sau tại client? | Không, nếu client chưa đọc response | Không trong hàng đợi transaction |
| Lỗi một lệnh có rollback lệnh khác? | Không | Không đối với lỗi runtime khi EXEC |
| Dùng được với WATCH? | Có thể phối hợp bằng client API đúng trình tự | WATCH là cơ chế bổ sung cho transaction |
| Cần giữ đúng một connection? | Thường có để giữ thứ tự pipeline | **Bắt buộc** cho trạng thái MULTI/EXEC |
| Dùng chung được? | **Có** | Có thể pipeline cả MULTI, các lệnh, EXEC nếu client hỗ trợ |

### 12.1. Pipeline không phải “transaction âm thầm”

Giả sử Java gửi qua pipeline:

```text
LPUSH recent:list event-A
LTRIM recent:list 0 99
```

Nó giảm số round trip so với hai request chờ từng câu, nhưng Redis **không được yêu cầu** thực thi như một transaction; lệnh của client khác có thể xen giữa nếu dữ liệu đến/được xử lý trong các lượt khác nhau.

Nếu ứng dụng yêu cầu reader không thấy List vượt giới hạn, dùng:

```text
MULTI
LPUSH recent:list event-A
LTRIM recent:list 0 99
EXEC
```

**Cảnh báo:** Việc dùng connection pool và async API thay đổi cách response được nhận, không thay đổi ngữ nghĩa nguyên tử. Hãy kiểm tra client/library thật sự phát `MULTI` và `EXEC`.

## 13. Transaction hay Lua cho logic kiểm tra rồi ghi?

Khi cần cập nhật nhiều lệnh **không cần dựa vào kết quả giữa chừng**, MULTI/EXEC thường đơn giản:

```redis
MULTI
LPUSH recent:list new-event
LTRIM recent:list 0 99
EXEC
```

Khi cần điều kiện theo dữ liệu hiện tại, bạn có hai lựa chọn điển hình:

1. **`WATCH` + `MULTI/EXEC`:** đọc và tính ở client, bắt xung đột trước commit, rồi retry.
2. **Lua script / Redis Function:** chạy kiểm tra và cập nhật tại Redis trong một lần gọi nguyên tử, tránh khoảng trống giữa lần đọc và lần gửi lệnh ghi.

### 13.1. Ví dụ Lua: trừ tồn kho khi còn đủ

Script minh họa một key stock số nguyên không âm:

```lua
local key = KEYS[1]
local amount = tonumber(ARGV[1])

if not amount or amount < 1 or amount ~= math.floor(amount) then
    return redis.error_reply("invalid amount")
end

local raw = redis.call("GET", key)
if not raw then
    return redis.error_reply("stock key is missing")
end

local current = tonumber(raw)
if not current or current < 0 or current ~= math.floor(current) then
    return redis.error_reply("invalid stock value")
end

if current < amount then
    return 0
end

redis.call("DECRBY", key, amount)
return 1
```

Một ví dụ gọi trong lab bằng `EVAL` (script viết gọn):

```bash
redis-cli SET demo:tx:stock 2
redis-cli EVAL 'local n=tonumber(ARGV[1]); if not n or n<1 or n~=math.floor(n) then return redis.error_reply("bad amount") end; local s=tonumber(redis.call("GET",KEYS[1])); if not s or s<n then return 0 end; redis.call("DECRBY",KEYS[1],n); return 1' 1 demo:tx:stock 1
redis-cli GET demo:tx:stock
```

Trong ví dụ, nếu stock ban đầu là 2, `EVAL` trả `1` và còn 1 đơn vị. Đây là bản minh họa, không bao gồm đặt chỗ có TTL, idempotency cho order ID hay bù trừ khi thanh toán lỗi.

**Lợi ích:** kiểm tra và trừ được chạy liền mạch trong Redis, không có client khác xen vào giữa. **Giới hạn:** script phải ngắn, tránh làm nghẽn server; lỗi runtime sau một số lệnh ghi vẫn có thể để lại thay đổi, nên validate trước các side effect.

### 13.2. Không biến Lua thành mã nghiệp vụ khổng lồ

Redis thực thi Lua script nguyên tử đối với các client khác trong thời gian script đang chạy. Một script duyệt hàng triệu member hoặc chạy vòng lặp lớn có thể giữ Redis bận và làm tăng latency mọi request khác.

Chọn MULTI/EXEC cho nhóm lệnh ngắn, rõ ràng; dùng WATCH hoặc script khi logic cần điều kiện, và ưu tiên lệnh Redis đơn sẵn có như `INCR`/`HINCRBY` nếu chúng đã giải quyết trực tiếp bài toán.

## 14. TTL và transaction: giữ trạng thái có vòng đời

Một trường hợp phổ biến là ghi cache rồi đặt TTL:

```redis
MULTI
SET demo:tx:cache:42 '{"status":"ready"}'
EXPIRE demo:tx:cache:42 300
EXEC
```

Nếu cả hai lệnh thành công, key sẽ có giá trị mới và TTL 300 giây theo thứ tự thực thi. Client khác không thấy giai đoạn đã SET mà chưa EXPIRE **trong khi EXEC chạy**.

Tuy nhiên:

- `SET` String thông thường có thể **xóa TTL cũ** nếu không dùng tùy chọn phù hợp; cần kiểm tra chính sách `KEEPTTL`, `EX` hoặc `PX`.
- Nếu chỉ cần **một String value với TTL**, một lệnh `SET key value EX 300` đã đặt value và expiry **nguyên tử ở cấp lệnh**, đơn giản hơn MULTI.
- `EXPIRE` trả kết quả thành công/thất bại trong mảng EXEC; ứng dụng phải kiểm tra khi TTL quan trọng.
- Expiration/eviction có thể ảnh hưởng logic WATCH khi key được theo dõi.
- TTL áp dụng **cho key**, không có nghĩa tất cả field Hash hoặc phần tử List đều có TTL riêng.

### 14.1. Không dùng transaction để “trì hoãn” expiration

`EXEC` thực thi khi được gửi, không phải tại một timestamp đã lên lịch. Nếu cần chạy tác vụ vào thời điểm tương lai, dùng scheduler với Sorted Set, Streams hoặc cơ chế job phù hợp; `MULTI/EXEC` không phải hàng đợi trì hoãn thực thi theo giờ.

## 15. Redis Cluster: nhiều key trong transaction phải cùng hash slot

Trong Redis Cluster, các key được phân phối vào **16.384 hash slot**. Transaction với nhiều key phải tuân thủ giới hạn thao tác nhiều key, phổ biến là **mọi key thuộc cùng hash slot** và được định tuyến đúng primary sở hữu slot đó.

Ví dụ thiết kế key liên quan:

```text
order:{1001}:state
order:{1001}:history
order:{1001}:metrics
```

Ba key có cùng **hash tag `{1001}`**, vì vậy được tính vào cùng slot. Một transaction cập nhật state và lịch sử cùng order có thể được thiết kế trên slot đó.

Ví dụ sai phạm vi:

```text
user:{42}:balance
user:{43}:balance
```

Hai hash tag khác nhau **không bảo đảm cùng slot**, vì vậy không thể xem việc chuyển tiền giữa hai user là một transaction MULTI/EXEC thông thường xuyên nhiều shard.

### 15.1. Cùng node không đủ nếu khác slot

Trong Cluster, một primary có thể quản lý **nhiều slot**, nhưng điều kiện hợp lệ của các thao tác nhiều key không chỉ là hai key tạm nằm trên cùng host. Hai key ở slot khác nhau vẫn có thể gây lỗi `CROSSSLOT`.

Kiểm tra thiết kế trước:

```bash
# Chỉ hoạt động trên Redis Cluster lab có hỗ trợ CLUSTER KEYSLOT.
redis-cli -c -p 7000 CLUSTER KEYSLOT 'order:{1001}:state'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'order:{1001}:history'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:{42}:balance'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:{43}:balance'
```

Không giả định mọi key có cùng tiền tố `order:` sẽ cùng slot; chính hash tag hợp lệ hoặc kết quả tính slot xác định điều đó.

### 15.2. Hash tag cũng có đánh đổi

Ép mọi key vào một tag như `{global}` để mọi transaction “đều cùng slot” có thể tạo **hot slot/hot primary**, làm mất lợi ích mở rộng của Cluster. Chọn tag theo **thực thể hoặc nhóm dữ liệu thực sự cần cập nhật chung**, không theo toàn bộ hệ thống.

Nếu một nghiệp vụ đòi thay đổi nhiều shard và database khác nhau, cần thiết kế giao thức nhất quán ở tầng ứng dụng (ví dụ outbox, idempotency, các bước bù trừ), thay vì tin MULTI/EXEC sẽ tự giải bài toán giao dịch phân tán.

## 16. Client mất kết nối, timeout và câu hỏi “EXEC đã chạy chưa?”

Có một trường hợp khác với `DISCARD`:

```text
Client gửi MULTI
Client gửi INCR + LPUSH -> QUEUED
Client gửi EXEC
Mạng bị đứt trước khi client nhận phản hồi EXEC
```

Ứng dụng **không thể chắc chắn chỉ từ việc mất phản hồi** rằng `EXEC`:

- Chưa đến Redis, vì vậy chưa chạy; **hoặc**
- Đã đến Redis và đã chạy thành công, nhưng response bị mất.

**Không tự retry mù transaction có `INCR`, `LPUSH` hoặc side effect không idempotent.** Nếu EXEC đã chạy, retry có thể đếm hai lần hoặc ghi hai sự kiện.

### 16.1. Thiết kế idempotency

Ví dụ cập nhật điểm thưởng cho một order ID. Thay vì mỗi retry chạy `INCRBY points 10`, hãy lưu một dấu hiệu hoặc event ID “đã áp dụng order-1001” và chỉ thực hiện update nếu chưa tồn tại, trong một đơn vị cập nhật nguyên tử phù hợp.

Một cách làm có thể là dùng:

- Set/Hash lưu transaction ID đã xử lý, kết hợp kiểm tra và ghi nguyên tử.
- Lua script đọc idempotency key rồi kiểm tra/ghi trong cùng thao tác.
- Unique constraint hoặc conditional update ở cơ sở dữ liệu nguồn.
- Outbox/consumer có idempotency nếu công việc trải qua nhiều hệ thống.

Chọn cách cụ thể theo yêu cầu retention, TTL và tính nhất quán; một key dedup hết hạn quá sớm vẫn có thể cho retry cũ gây trùng sau thời hạn.

### 16.2. Lỗi client và lỗi trong EXEC là hai lớp khác nhau

| Lỗi | Client biết chắc điều gì? | Hướng xử lý |
| --- | --- | --- |
| `EXECABORT` do lỗi queue-time | Nhóm command chưa thực thi | Sửa cú pháp/schema rồi thử lại nếu hợp lệ |
| Mảng EXEC có một phần tử `WRONGTYPE` | Một số command đã được chạy; cần kiểm tra từng phần tử | Đối soát trạng thái và sửa dữ liệu/logic |
| WATCH abort (null/nil) | Transaction đã queue không chạy | Đọc lại và retry có giới hạn |
| Timeout **trước khi gửi EXEC**, đã xác nhận chưa gửi | Các command mới queue, chưa có tác động | Bỏ/đóng connection đúng cách |
| Timeout/mất phản hồi **sau khi gửi EXEC** | Kết quả có thể không rõ đối với client | Đối soát bằng ID nghiệp vụ, idempotent retry |
| Redis restart/failover | Cần xem persistence/replication và kết quả còn giữ | Khôi phục/đối soát từ nguồn đáng tin cậy |

Đừng chỉ bắt một Exception và coi tất cả trường hợp đều có thể retry theo cùng một nhánh xử lý.

## 17. Persistence, replication và mức độ bền vững

`MULTI/EXEC` đảm bảo các lệnh được tổ chức và thực thi theo ranh giới transaction của Redis. Tuy nhiên **độ bền sau sự cố** là vấn đề khác:

- Với **RDB**, dữ liệu khôi phục phụ thuộc snapshot đã tạo tới thời điểm nào.
- Với **AOF**, độ bền phụ thuộc cơ chế ghi log, `appendfsync`, trạng thái file và quá trình recovery.
- **Replication** thường bất đồng bộ; một replica có thể chưa nhận thay đổi mới nhất khi primary gặp sự cố.
- **Failover** có thể làm client phải kết nối lại, suy xét tình trạng kết quả EXEC và xử lý retry.

Không kết luận rằng “MULTI đảm bảo giao dịch không bao giờ mất” nếu chưa kiểm chứng cấu hình persistence và RPO/RTO của hệ thống.

### 17.1. Chọn đơn vị nghiệp vụ có thể tái dựng

Nếu một transaction cập nhật Redis cache nhưng nguồn dữ liệu chính nằm ở database, nên có khả năng **rebuild cache** sau mất dữ liệu. Nếu Redis là nguồn dữ liệu quan trọng, cần đánh giá backup/restore và các bảo đảm durability phù hợp.

Trong hệ thống sự kiện/đơn hàng, thường cần một **transaction/event ID** độc lập Redis để đối soát và xử lý lại có kiểm soát, đặc biệt khi transaction gồm cả side effect ngoài Redis.

## 18. Java Lettuce: transaction trên cùng connection

Ví dụ Java 17 sử dụng `lettuce-core` và Redis standalone. Bài này minh họa đúng nguyên tắc **một `StatefulRedisConnection`** cho `MULTI`, các lệnh queue và `EXEC`.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class MultiExecExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "demo:tx:java:recent:42";
            String newEvent = "order-created:1001";

            // Các lệnh này phải dùng chung một connection.
            redis.multi();
            redis.lpush(key, newEvent);  // được queue
            redis.ltrim(key, 0, 99);     // được queue

            TransactionResult result = redis.exec();

            if (result == null || result.wasDiscarded()) {
                throw new IllegalStateException("Transaction was discarded");
            }

            // Từng lệnh có kết quả riêng; đừng bỏ qua lỗi khi EXEC chạy.
            System.out.println("EXEC results = " + result);
            System.out.println("List length = " + redis.llen(key));
        } finally {
            client.shutdown();
        }
    }
}
```

**Giải thích:**

- `redis.multi()` bắt đầu transaction trên connection đang mở.
- `lpush` và `ltrim` được queue, không nên dựa vào giá trị trả về **ngay lúc gọi** để xác định kết quả update.
- `redis.exec()` trả `TransactionResult` theo API Lettuce tương thích, đại diện kết quả thực thi.
- `result.wasDiscarded()` giúp nhận diện trường hợp transaction bị hủy, ví dụ do WATCH conflict theo hành vi client/library.
- **Một kết quả EXEC không bị discard chưa đủ chứng minh từng command thành công**: trong code production phải xử lý lỗi ở từng kết quả và ngoại lệ do client cung cấp.
- `llen` chạy **sau EXEC**, bên ngoài transaction, để quan sát kết quả ở thời điểm khác.

Tên API/kiểu phản hồi phụ thuộc phiên bản Lettuce. Hãy chạy thử với dependency thật của dự án; ví dụ tập trung vào ngữ nghĩa Redis và phạm vi connection, không thay thế kiểm thử tích hợp.

### 18.1. Lỗi khi tạo transaction trong Java

Trong ứng dụng service thực tế, có thể có exception trước khi gửi `EXEC`. Khi transaction đã mở, cần giải phóng đúng trạng thái:

```java
// Pseudocode bổ sung cho API transaction của client:
beginMultiOnConnection();

try {
    queueCommandA();
    queueCommandB();
    execAndInspectEachResult();
} catch (Exception ex) {
    if (execWasDefinitelyNotSent()) {
        discardOrCloseConnection();
    } else {
        // Không tự kết luận transaction chưa chạy.
        reconcileTransactionByBusinessId();
    }
    throw ex;
}
```

Đây là **pseudocode**, không phải API Lettuce có các tên hàm trên. Khi dùng pool, phải bảo đảm connection không bị trả lại trong chế độ MULTI chưa kết thúc. Với async commands, các future `QUEUED` không thay thế cho việc kiểm tra kết quả `EXEC` cuối cùng.

### 18.2. WATCH với Java

Một luồng optimistic locking trong Java cần:

```text
same connection:
  WATCH key
  current = GET key
  if invalid:
      UNWATCH
      return

  MULTI
  SET/DECRBY/other queued updates
  result = EXEC

  if result == null/discarded:
      retry read from WATCH with backoff
  else:
      inspect all results
      return
```

Không dùng nhiều connection khác nhau giữa WATCH, GET, MULTI, EXEC. Không lặp vô hạn khi một key có hàng nghìn writer tranh chấp; đo xung đột và cân nhắc script hoặc thiết kế key ít nóng hơn.

## 19. Hiệu năng và quan sát transaction

Một transaction giúp loại bỏ interleaving giữa các lệnh trong `EXEC`, nhưng **nó không làm công việc bên trong miễn phí**.

Ví dụ:

```text
MULTI
SMEMBERS very:large:set
LRANGE huge:list 0 -1
HGETALL huge:hash
EXEC
```

Nếu những lệnh này trả lượng dữ liệu rất lớn, Redis vẫn phải xử lý chúng khi EXEC chạy, tạo mảng kết quả và truyền về client. Việc đóng gói trong transaction không làm giảm kích thước phản hồi; nó có thể còn kéo dài thời gian những client khác phải chờ.

### 19.1. Những dấu hiệu cần theo dõi

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

- `INFO commandstats` và `SLOWLOG` giúp phát hiện lệnh nặng; cần xem cả các command nằm trong EXEC và các số liệu theo bản Redis sử dụng.
- `INFO cpu` và `INFO memory` cho biết tình trạng server khi số request tăng.
- `INFO clients` hỗ trợ quan sát kết nối và tình trạng client.
- `LATENCY` có ích khi hệ thống đã bật theo dõi sự kiện độ trễ tương ứng.
- Đo p95/p99 ở Java: từ lúc bắt đầu transaction đến khi nhận kết quả EXEC, và riêng **tỷ lệ WATCH abort/retry** khi dùng optimistic locking.

### 19.2. Giới hạn kích thước transaction

Tránh queue **hàng trăm nghìn lệnh** trong một transaction chỉ vì muốn giảm round trips. Chúng có thể chiếm bộ nhớ hàng đợi, giữ đường thực thi Redis bận lâu trong `EXEC`, làm output buffer lớn và tăng latency những client khác.

Một quy tắc vận hành hợp lý:

- Chỉ gom những lệnh **thật sự cần cùng ranh giới thực thi**.
- Chia tác vụ batch lớn thành nhóm nhỏ nếu nghiệp vụ cho phép.
- Tránh các lệnh trả toàn bộ key khổng lồ.
- Theo dõi thời gian chạy và response bytes, không chỉ số lượng lệnh.
- Dùng script ngắn khi cần logic điều kiện, không chuyển toàn bộ batch logic nặng vào script.

## 20. Tình huống thực hành tổng hợp

### Bài A — List giữ ba hoạt động gần nhất

Chuẩn bị key:

```bash
redis-cli UNLINK demo:tx:recent:exercise
redis-cli LPUSH demo:tx:recent:exercise event-1 event-2 event-3
redis-cli LRANGE demo:tx:recent:exercise 0 -1
```

Vì `LPUSH` thêm vào bên trái, thứ tự ban đầu là:

```text
[event-3, event-2, event-1]
```

Trong **một phiên redis-cli tương tác**, chạy:

```redis
MULTI
LPUSH demo:tx:recent:exercise event-4
LTRIM demo:tx:recent:exercise 0 2
LRANGE demo:tx:recent:exercise 0 -1
EXEC
```

**Đáp án:**

- `LPUSH` trả độ dài `4` trong mảng EXEC.
- `LTRIM` trả `OK`.
- `LRANGE` trong cùng transaction trả `[event-4, event-3, event-2]`.
- Không có client khác đọc chen giữa LPUSH và LTRIM **trong lúc EXEC thực thi**.

### Bài B — lỗi queue-time hay runtime?

**Tình huống 1:**

```redis
MULTI
SET demo:tx:x 1
SET demo:tx:x
EXEC
```

**Đáp án:** Lệnh `SET` thứ hai sai số lượng argument, tạo lỗi **queue-time**; `EXEC` báo `EXECABORT` và lệnh `SET` thứ nhất không chạy.

**Tình huống 2:** `demo:tx:y` đang là String.

```redis
MULTI
LPUSH demo:tx:y abc
SET demo:tx:flag yes
EXEC
```

**Đáp án:** `LPUSH` có cú pháp hợp lệ nên được queue nhưng khi chạy sẽ `WRONGTYPE`. `SET demo:tx:flag yes` vẫn thành công. Không có rollback.

### Bài C — Xác định phản hồi trước và sau EXEC

**Câu hỏi:** Vì sao lệnh `GET` giữa `MULTI` và `EXEC` không trả ngay `"100"` dù key đã tồn tại?

**Đáp án:** Redis đưa `GET` vào hàng đợi và trả `QUEUED`. Kết quả đọc chỉ được trả trong mảng kết quả `EXEC`, theo trạng thái tại thời điểm lệnh GET thực sự chạy trong nhóm.

### Bài D — Hai client cùng đặt hàng

**Câu hỏi:** Stock = 1. Hai client cùng đọc stock ở ngoài transaction rồi mỗi client `MULTI; DECR; EXEC`. Vì sao vẫn bán vượt tồn?

**Đáp án:** Điều kiện được kiểm tra trước các transaction nhưng không được bảo vệ. `MULTI/EXEC` chỉ cô lập các lệnh bên trong mỗi EXEC, không tự bảo đảm giá trị `GET` cũ còn đúng. Dùng `WATCH`/CAS hoặc script đọc–kiểm tra–trừ nguyên tử.

### Bài E — DISCARD

**Câu hỏi:** Sau `MULTI`, hai lệnh `INCR` trả `QUEUED`, rồi client gọi `DISCARD`. Counter có thay đổi không?

**Đáp án:** Không do hai lệnh queue đó. `DISCARD` hủy hàng đợi, các lệnh chưa được chạy. `DISCARD` không hoàn tác các giao dịch đã EXEC trước đó.

### Bài F — Redis Cluster

**Câu hỏi:** Một transaction update `account:{u1}:balance` và `account:{u2}:balance` có chắc hợp lệ trong Redis Cluster không?

**Đáp án:** Không. Hai hash tag khác nhau không bảo đảm cùng slot. Giao dịch nhiều key cần đáp ứng yêu cầu cùng hash slot; chuyển tiền xuyên shard cần thiết kế nhất quán ở tầng ứng dụng.

### Bài G — Mất phản hồi

**Câu hỏi:** Java gửi `EXEC` rồi timeout. Có nên tự gọi lại `INCR` như chưa có gì xảy ra?

**Đáp án:** Không. Transaction có thể đã chạy nhưng response bị mất. Cần ID nghiệp vụ, đối soát trạng thái và retry idempotent, không tăng lại mù.

### Bài H — Chọn công cụ

**Câu hỏi:** Với ba nhu cầu sau, nên dùng gì?

1. Chỉ tăng lượt xem.
2. Ghi event rồi giữ 100 event gần nhất.
3. Trừ tồn kho nếu còn hàng.

**Đáp án:** (1) `INCR` đơn; (2) `MULTI/EXEC` chứa `LPUSH + LTRIM`, hoặc script ngắn; (3) `WATCH + MULTI/EXEC` hoặc Lua/Redis Function kiểm tra–trừ nguyên tử, có idempotency nếu nghiệp vụ yêu cầu.

## 21. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `EXEC without MULTI` | Không có transaction trên connection hiện tại | Đảm bảo MULTI/EXEC cùng phiên; tránh gọi EXEC sau DISCARD |
| Mọi lệnh trả `QUEUED` nhưng chưa thấy dữ liệu đổi | Chưa gọi EXEC | EXEC hoặc DISCARD rõ ràng; không đọc response QUEUED như kết quả |
| `EXECABORT` | Có lệnh lỗi lúc queue | Sửa cú pháp/số argument, kiểm tra error trước EXEC |
| Mảng EXEC có một `WRONGTYPE` nhưng dữ liệu khác vẫn đổi | Lỗi runtime, Redis không rollback | Kiểm tra từng phần tử; validate kiểu dữ liệu/schema |
| WATCH liên tục abort | Có writer khác đổi key hoặc key expire/evict | Retry có giới hạn, backoff, tối ưu hot key/script |
| WATCH trong MULTI không hoạt động | WATCH phải trước MULTI | Sửa trình tự WATCH → GET → MULTI → EXEC |
| Hai client vẫn làm stock âm | Chỉ dùng DECR trong MULTI mà không bảo vệ điều kiện | WATCH hoặc Lua kiểm tra–ghi nguyên tử |
| Queue dính sang request khác | Dùng lại connection còn ở MULTI | DISCARD/close connection và quản lý pool đúng |
| Một lần retry làm counter tăng hai lần | EXEC đã chạy nhưng client mất response | Idempotency key, đối soát state |
| Pipelining được hiểu là giao dịch | Pipeline không bảo đảm không interleaving | Dùng MULTI/EXEC nếu cần ranh giới thực thi |
| Transaction quá lớn làm Redis chậm | Nhiều lệnh nặng hoặc response lớn | Giới hạn batch, đo latency, chia workload |
| MULTI cross-slot lỗi | Các key không cùng hash slot trong Cluster | Thiết kế hash tag đúng phạm vi, kiểm tra KEYSLOT |
| Dùng `{global}` để tránh mọi CROSSSLOT | Hot slot, giảm scale ngang | Hash tag theo thực thể cần thao tác chung |
| SET trong transaction làm mất TTL cũ | SET có thể xóa TTL | Dùng SET EX/KEEPTTL hoặc EXPIRE theo chính sách |
| Chỉ kiểm tra kết quả “EXEC không null” | Bỏ qua lỗi runtime trong mảng | Đọc từng phần tử kết quả và xử lý chính xác |
| Sau EXEC Redis restart mất cập nhật | Persistence/replication không đạt yêu cầu | Kiểm tra AOF/RDB/replica, backup và RPO |
| Script dài giữ Redis bận | Lua nguyên tử nhưng chạy lâu | Giữ script ngắn, tránh vòng lặp lớn |
| Dùng DISCARD để “rollback” sau EXEC | DISCARD chỉ hủy transaction chưa chạy | Xây quy trình bù trừ/reconciliation riêng |

## 22. Checklist triển khai an toàn

Trước khi dùng `MULTI/EXEC` trong một service Java, hãy xác nhận:

1. **Mục đích:** có thật sự cần gom nhiều lệnh, hay một lệnh nguyên tử đã đủ?
2. **Connection:** mọi bước MULTI → lệnh queue → EXEC/DISCARD nằm trên đúng connection.
3. **Kết quả:** ứng dụng phân biệt `QUEUED`, mảng `EXEC`, `EXECABORT`, WATCH abort và runtime error.
4. **Atomicity:** đã hiểu không có rollback runtime và không có interleaving khi EXEC chạy?
5. **Điều kiện:** nếu phải đọc–kiểm tra–ghi, đã dùng WATCH hoặc script thay vì stale GET chưa?
6. **Kiểu key:** prefix/type thống nhất, tránh WRONGTYPE hoặc dữ liệu sai schema lúc EXEC.
7. **TTL:** lệnh SET, EXPIRE và vòng đời key có chính sách rõ ràng.
8. **Concurrent writers:** có kiểm thử với hai connection và trường hợp xung đột thực tế?
9. **Retry:** transaction có `INCR`/`LPUSH` không được chạy lại mù sau timeout.
10. **Redis Cluster:** các key nhiều khóa dùng cùng slot hợp lệ; không tạo hot tag toàn cục.
11. **Performance:** batch ngắn, phản hồi có giới hạn, p95/p99 và WATCH retry rate được giám sát.
12. **Durability:** persistence, replication, failover và nguồn dữ liệu khôi phục đáp ứng nhu cầu nghiệp vụ.
13. **Resource cleanup:** code xử lý exception/cancellation không trả connection còn trong trạng thái MULTI cho pool.
14. **Integration test:** có bài kiểm tra thực thi transaction bằng client version thật, gồm lỗi queue-time, runtime và WATCH conflict.

## 23. Ghi nhớ

- **`MULTI` bắt đầu queue, không bắt đầu chạy các lệnh.** Mỗi lệnh hợp lệ trong transaction nhận `QUEUED`; `EXEC` mới thực thi chúng.
- **`EXEC` trả mảng kết quả theo thứ tự lệnh đã xếp**, có thể chứa cả kết quả lỗi runtime.
- **Trong giai đoạn EXEC, không có lệnh client khác xen vào giữa các command của transaction** trên node thực thi.
- **Lỗi queue-time** làm transaction bị `EXECABORT` và không chạy lệnh nào; **lỗi runtime** không rollback những lệnh đã thành công.
- **`DISCARD` chỉ hủy hàng đợi chưa chạy**, không rollback một EXEC đã hoàn tất.
- **WATCH là optimistic locking trước MULTI**; khi key được WATCH thay đổi trước EXEC, transaction abort bằng null/nil và ứng dụng phải quyết định retry.
- **Pipeline giảm round trips, không tự tạo atomicity**; Lua/Redis Function phù hợp với kiểm tra–cập nhật nguyên tử có điều kiện nhưng phải giữ ngắn và kiểm soát lỗi.
- **Transaction thuộc một connection**. Trong Cluster, nhiều key cần cùng hash slot, không có transaction phân tán xuyên shard.
- **Timeout sau khi gửi EXEC tạo kết quả có thể không xác định đối với client**. Cần idempotency và đối soát nghiệp vụ trước khi retry.
- **MULTI/EXEC không thay cấu hình persistence hoặc bảo đảm không mất dữ liệu**; backup, replication, RPO/RTO vẫn cần được thiết kế và kiểm chứng.

Nắm chắc `MULTI`, `EXEC` và ngữ nghĩa `QUEUED` là nền tảng để thiết kế cập nhật đồng thời an toàn với Redis. Điều quyết định không chỉ là “có transaction hay không”, mà là **đặt ranh giới thực thi đúng chỗ, kiểm tra kết quả đúng cách, bảo vệ điều kiện nghiệp vụ và phục hồi được khi lỗi xảy ra**.

