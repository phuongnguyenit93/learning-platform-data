# Lỗi trước EXEC và lỗi khi thực thi từng lệnh trong Redis

Giao dịch Redis dùng `MULTI` và `EXEC` để gom nhiều lệnh thành một chuỗi được thực thi **liên tiếp, không bị lệnh từ client khác xen vào giữa**. Nhưng một hiểu nhầm nguy hiểm là: “đã gọi `MULTI` thì nếu một lệnh lỗi, Redis sẽ tự rollback toàn bộ như một giao dịch SQL”. **Không đúng.** Redis phân biệt lỗi **khi xếp lệnh vào hàng đợi** và lỗi **khi các lệnh thực sự chạy trong `EXEC`**; hậu quả của hai nhóm lỗi này rất khác nhau.

Đây là chủ đề của chương **Giao dịch và đồng thời**, mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Trong hệ thống Java dùng Redis làm cache, counter, chỉ mục, quản lý trạng thái hay bộ phận phối hợp với database, hiểu sai lỗi giao dịch có thể khiến ứng dụng báo thất bại dù một số thay đổi đã xảy ra, tạo trạng thái lệch hoặc retry gây tác dụng phụ lặp lại.

Bài học giúp bạn đọc chính xác kết quả `QUEUED`, `EXECABORT`, lỗi theo từng phần tử của `EXEC` và kết quả nil khi `WATCH` phát hiện thay đổi; sau đó áp dụng vào kiểm tra lỗi phía Java, xử lý retry, thiết kế thao tác nguyên tử và chẩn đoán vận hành.

## 1. Cơ chế MULTI/EXEC: xếp hàng trước, chạy sau

Một giao dịch cơ bản có cấu trúc:

```redis
MULTI
SET lab:tx:intro:name "Redis"
INCR lab:tx:intro:views
GET lab:tx:intro:name
EXEC
```

Trong phiên `redis-cli` tương tác:

1. `MULTI` trả `OK` và đưa kết nối vào chế độ transaction.
2. Các lệnh `SET`, `INCR`, `GET` hợp lệ được **xếp vào hàng đợi**, Redis trả `QUEUED` thay vì kết quả thật.
3. `EXEC` bắt đầu thực thi các lệnh đã xếp theo **thứ tự nhận được**.
4. Kết quả `EXEC` là một **mảng phản hồi**, mỗi vị trí tương ứng với một lệnh trong giao dịch đã thực thi.

```text
Client                            Redis
  |-- MULTI --------------------->| OK
  |-- SET name "Redis" --------->| QUEUED
  |-- INCR views --------------->| QUEUED
  |-- GET name ----------------->| QUEUED
  |-- EXEC --------------------->| thực thi SET -> INCR -> GET
  |<-----------------------------| [OK, 1, "Redis"]
```

**`QUEUED` không có nghĩa lệnh đã ghi thành công**. Nó chỉ cho biết Redis chấp nhận đưa lệnh đó vào danh sách chờ. Muốn biết lệnh đã thực sự hoàn tất chưa và kết quả là gì, phải xem `EXEC`.

### Tính nguyên tử ở đây nghĩa là gì?

Redis không để lệnh từ kết nối khác **chen vào giữa** các lệnh của một lần `EXEC` đang chạy. Nhưng khái niệm này **không bao gồm rollback** nếu một lệnh bị lỗi khi thực thi. Có thể hiểu Redis bảo đảm **thứ tự thực thi và không xen kẽ**, chứ không bảo đảm mọi thao tác trong `EXEC` đều thành công hoặc mọi thay đổi sẽ bị hoàn tác.

```mermaid
flowchart TD
    A["MULTI: bắt đầu xếp hàng"] --> B["Nhận các lệnh"]
    B --> C{"Có lỗi trong lúc xếp hàng?"}
    C -->|"Có"| D["EXEC: EXECABORT"]
    D --> E["Không chạy các lệnh đã queue"]
    C -->|"Không"| F{"WATCH có bị thay đổi?"}
    F -->|"Có"| G["EXEC trả nil: hủy do xung đột"]
    F -->|"Không"| H["EXEC chạy lần lượt từng lệnh"]
    H --> I{"Lệnh nào lỗi khi chạy?"}
    I -->|"Có"| J["Vị trí tương ứng trong reply chứa lỗi; lệnh khác vẫn chạy"]
    I -->|"Không"| K["Mảng kết quả bình thường"]
```

Sơ đồ gồm ba loại kết cục khác nhau. Các phần tiếp theo sẽ tái hiện từng loại bằng Redis CLI.

## 2. Phân loại lỗi theo thời điểm phát hiện

| Tình huống | Khi nào Redis phát hiện? | Phản hồi đặc trưng | Lệnh đã queue có chạy không? |
| --- | --- | --- | --- |
| Gọi lệnh không tồn tại trong `MULTI` | Lúc xếp hàng | Lỗi ngay; `EXEC` báo `EXECABORT` | **Không lệnh nào** trong transaction được chạy |
| Sai số đối số như `SET key` | Lúc xếp hàng | Lỗi cú pháp/arity ngay; `EXECABORT` | **Không** |
| Một lệnh đã queue dùng key sai kiểu, chẳng hạn `LPUSH` trên String | Khi `EXEC` chạy tới lệnh đó | Một phần tử trong phản hồi `EXEC` là `WRONGTYPE` | Các lệnh khác **vẫn có thể chạy** |
| `INCR` trên String không phải số | Khi `EXEC` chạy `INCR` | Lỗi chuyển đổi số ở vị trí lệnh | Các lệnh khác **vẫn có thể chạy** |
| Key đã `WATCH` bị client khác thay đổi trước `EXEC` | Khi kiểm tra điều kiện `WATCH` | `EXEC` trả **nil/null**, không phải `EXECABORT` | Không chạy |
| Client mất kết nối trước hoặc trong lúc nhận `EXEC` | Mạng/client | Timeout hoặc disconnect | **Không thể kết luận** transaction đã chạy hay chưa chỉ từ lỗi client |

**Ranh giới không chỉ nằm ở cú pháp hay nghiệp vụ.** Redis có thể kiểm tra được lỗi sai tên lệnh/số lượng đối số ngay khi queue, nhưng chưa biết một thao tác `LPUSH` có bị `WRONGTYPE` hay không cho tới khi lệnh được chạy trên trạng thái thực của key. Một số lỗi server khác (ví dụ giới hạn bộ nhớ hoặc kiểm tra điều kiện) có hành vi phụ thuộc điểm phát hiện và phiên bản: không nên suy tất cả đều thuộc một nhóm chỉ từ câu chữ của lỗi.

Trong Redis hiện đại, lỗi xếp hàng khiến `EXEC` từ chối toàn transaction với `EXECABORT`. Lỗi khi chạy **không tự làm Redis dừng các lệnh phía sau** và **không rollback những lệnh phía trước**.

## 3. Chuẩn bị môi trường lab và quy ước kết quả

Tất cả các khóa thử nghiệm dùng tiền tố `lab:tx:`. **Chỉ chạy trên Redis riêng dành cho thực hành**, không chạy trên Redis chứa dữ liệu khách hàng. Có thể dùng Redis 7.4 trong Docker, không mở port cho máy host:

```bash
docker pull redis:7.4
docker run --name redis-tx-errors-lab --rm -d redis:7.4
docker exec redis-tx-errors-lab redis-cli PING
docker exec -it redis-tx-errors-lab redis-cli
```

Sau lệnh cuối, nhập các khối `redis` trong **cùng phiên `redis-cli`**. Đây là điều quan trọng vì `MULTI`, hàng đợi và `WATCH` gắn với **kết nối**; không thể gọi mỗi dòng qua một tiến trình `redis-cli` mới rồi mong transaction được giữ nguyên.

Trước khi thực hành:

```redis
PING
INFO server
DEL lab:tx:intro:name lab:tx:intro:views lab:tx:queue:before lab:tx:queue:after lab:tx:exec:type lab:tx:exec:marker lab:tx:exec:counter lab:tx:exec:state lab:tx:exec:finished lab:tx:watch:counter lab:tx:watch:flag lab:tx:discard:key
```

`DEL` chỉ gỡ các key lab được liệt kê. Số key thực sự bị xóa có thể nhỏ hơn số tên; không dùng `FLUSHDB`/`FLUSHALL` trên Redis dùng chung. Ví dụ dưới đây dựa vào trạng thái ban đầu sau khi dọn các khóa này.

Một số quy ước hiển thị:

- `(integer) 1` là cách `redis-cli` có thể hiển thị số nguyên; nội dung RESP không nhất thiết là chuỗi có chữ “integer”.
- `(nil)` nghĩa là phản hồi null/nil (có thể hiển thị khác nếu bật RESP3 hoặc dùng SDK khác).
- Trong `EXEC` thành công về mặt protocol, một **phần tử** có thể là lỗi; toàn bộ phản hồi có thể là một mảng gồm cả thành công và thất bại.
- Lỗi `EXECABORT` không giống mảng chứa lỗi từng lệnh.

## 4. Lỗi trước EXEC: một lệnh không được xếp hàng hợp lệ

### 4.1. Minh họa lỗi sai số lượng tham số

Thực hiện **nguyên khối trong một phiên CLI**:

```redis
MULTI
SET lab:tx:queue:before value
SET lab:tx:queue:broken
SET lab:tx:queue:after value
EXEC
GET lab:tx:queue:before
GET lab:tx:queue:after
```

Kết quả dự kiến theo thứ tự:

```text
MULTI                           -> OK
SET lab:tx:queue:before value   -> QUEUED
SET lab:tx:queue:broken         -> ERR wrong number of arguments ...
SET lab:tx:queue:after value    -> QUEUED
EXEC                            -> EXECABORT Transaction discarded because of previous errors.
GET lab:tx:queue:before         -> (nil)
GET lab:tx:queue:after          -> (nil)
```

Vì `SET lab:tx:queue:broken` thiếu đối số value nên Redis có thể phát hiện **trước EXEC**. Những lệnh `SET` hợp lệ trước/sau vẫn hiển thị `QUEUED`, nhưng cả transaction được **đánh dấu lỗi xếp hàng**. Khi `EXEC`, **không có lệnh nào của transaction đó được thực thi**.

**Ý quan trọng:** `QUEUED` của `SET ... before` **không cứu** được nó khỏi `EXECABORT`. Một transaction có lỗi queue-time không tự chạy phần còn hợp lệ.

### 4.2. Lệnh không tồn tại cũng là lỗi khi queue

```redis
MULTI
SET lab:tx:queue:before ok
NOT_A_REDIS_COMMAND lab:tx:queue:after
EXEC
GET lab:tx:queue:before
```

Lệnh không được Redis nhận diện sẽ báo lỗi ngay trong giai đoạn queue; `EXEC` tiếp tục trả `EXECABORT` và key `before` vẫn không tồn tại.

Lệnh không tồn tại là ví dụ **cố ý sai** để thực hành; không copy ví dụ này vào một script production. Tùy phiên bản server, wording cụ thể của thông báo lỗi có thể khác nhau. Điều cần kiểm tra là **không có thay đổi nào từ transaction**.

### 4.3. Khi phát hiện lỗi queue-time thì làm gì?

Trong Java client, nếu việc xây transaction gặp lỗi xếp hàng:

1. **Không coi các phản hồi `QUEUED` là commit.**
2. Nếu còn ở trạng thái transaction, **hủy bằng `DISCARD`**, hoặc để `EXEC` báo `EXECABORT` rồi xử lý thất bại (không tiếp tục mù quáng).
3. Ghi log mã lỗi, tên lệnh an toàn, key namespace và request correlation ID; tránh log token, bí mật hoặc toàn bộ payload nhạy cảm.
4. Sửa lệnh/số lượng tham số hoặc điều kiện gây lỗi rồi **thử lại toàn bộ thao tác ở một transaction mới** nếu retry là an toàn.

Sau `EXECABORT`, transaction cũ kết thúc. Không có ý nghĩa “chỉ gửi lại lệnh sai rồi chạy phần queue cũ” như thể queue vẫn còn.

## 5. Lỗi khi EXEC thực thi: WRONGTYPE không rollback các lệnh khác

Một lệnh có cú pháp hợp lệ có thể được queue nhưng thất bại **khi chạy trên key hiện tại**.

### 5.1. Ví dụ SET trước, LPUSH sai kiểu, SET sau

```redis
DEL lab:tx:exec:type lab:tx:exec:marker
MULTI
SET lab:tx:exec:type "hello"
LPUSH lab:tx:exec:type item-1
SET lab:tx:exec:marker "finished"
EXEC
TYPE lab:tx:exec:type
GET lab:tx:exec:type
GET lab:tx:exec:marker
```

Trong giai đoạn queue, ba lệnh đều hợp lệ nên đều trả `QUEUED`. Khi `EXEC`:

| Vị trí phản hồi | Lệnh | Kết quả lúc thực thi |
| ---: | --- | --- |
| 1 | `SET ... type "hello"` | `OK` — tạo **String** |
| 2 | `LPUSH ... type item-1` | **`WRONGTYPE`** — không thể LPUSH lên String |
| 3 | `SET ... marker "finished"` | `OK` — **vẫn được thực thi** |

Sau `EXEC`, `TYPE ... type` là `string`, `GET ... type` trả `hello` và `GET ... marker` trả `finished`.

```text
EXEC -> [
  OK,
  WRONGTYPE Operation against a key holding the wrong kind of value,
  OK
]
```

Đây chính là bằng chứng cho sự khác biệt: **một phần tử lỗi trong mảng `EXEC` không khiến Redis hủy những thay đổi đã thành công**. Lệnh sai kiểu không có hiệu lực, nhưng các lệnh đúng trước và sau nó vẫn có hiệu lực.

### 5.2. Tại sao Redis không “biết trước” WRONGTYPE?

Trước `EXEC`, Redis chỉ queue lệnh `LPUSH key member` có cú pháp hợp lệ. Khi thực thi, một lệnh phía trước vừa có thể tạo/chuyển kiểu key. Bởi vậy, giá trị và kiểu **ở thời điểm chạy** mới quyết định lệnh đó có thể hoàn tất không.

Trong cùng transaction, một lệnh **có thể nhìn thấy thay đổi của lệnh đứng trước**:

```redis
MULTI
SET lab:tx:exec:type "temporary"
DEL lab:tx:exec:type
LPUSH lab:tx:exec:type item-1
LRANGE lab:tx:exec:type 0 -1
EXEC
```

Ở ví dụ này, lệnh `DEL` xóa String vừa được tạo, rồi `LPUSH` tạo lại key dưới dạng List, nên các lệnh có thể thành công. Kết quả phụ thuộc **thứ tự lệnh trong transaction**, không phải kiểu key ngay trước `MULTI`.

## 6. Lỗi dữ liệu khi thực thi: INCR trên giá trị không phải số

Một lệnh có cú pháp đúng nhưng dữ liệu không phù hợp cũng có thể thất bại khi chạy.

```redis
DEL lab:tx:exec:counter lab:tx:exec:state
SET lab:tx:exec:counter abc
MULTI
INCR lab:tx:exec:counter
SET lab:tx:exec:state "saved"
GET lab:tx:exec:counter
EXEC
GET lab:tx:exec:counter
GET lab:tx:exec:state
```

Kỳ vọng:

1. `INCR` được queue hợp lệ, nhưng trong `EXEC` trả lỗi vì `abc` **không phải số nguyên được Redis chấp nhận**.
2. `SET ... state` vẫn trả `OK` và ghi `saved`.
3. `GET ... counter` bên trong `EXEC` vẫn đọc được chuỗi `abc` (không bị thay đổi bởi `INCR` lỗi).
4. Hai lệnh `GET` sau transaction xác nhận `counter = abc` và `state = saved`.

Một trường hợp tương tự là số vượt ngoài miền cho phép của `INCR`; syntax không nhất thiết sai, nhưng kết quả số học không hợp lệ khi thực thi.

**Không suy luận “EXEC không trả lỗi tổng nên tất cả lệnh đều thành công”.** Client có thể nhận một mảng chứa phần tử lỗi mà không ném exception ở cấp `exec()`, hoặc SDK có thể chuyển một phần lỗi thành exception. Cần kiểm tra hợp đồng API của client đang dùng.

## 7. Ma trận nhận diện ba kết quả EXEC thường gặp

| Biểu hiện nhận được | Phân loại | Những thay đổi được thực hiện? | Cách xử lý |
| --- | --- | --- | --- |
| `EXECABORT Transaction discarded...` | Có lỗi trong giai đoạn queue | **Không chạy** các lệnh đã queue của transaction | Báo lỗi và sửa lệnh/điều kiện queue |
| `EXEC` trả **nil/null** khi đã `WATCH` | Key được watch thay đổi, transaction bị hủy | **Không chạy** các lệnh đã queue | Xung đột đồng thời, đọc lại trạng thái và retry có giới hạn |
| `EXEC` trả mảng `[OK, WRONGTYPE, OK]` | Lỗi khi lệnh thứ hai thực thi | Lệnh 1 và 3 **đã chạy** | Phân tích từng kết quả; không giả định rollback |
| `EXEC` trả mảng không có lỗi | Tất cả lệnh đã chạy và trả kết quả bình thường | Các thay đổi đã được Redis thực hiện | Xem tiếp yêu cầu durability, replication và nghiệp vụ |
| Timeout/mất kết nối khi chờ `EXEC` | Không chắc phía server đã nhận và chạy `EXEC` chưa | **Không xác định từ lỗi mạng** | Xác minh trạng thái bằng ID nghiệp vụ và chỉ retry khi idempotent |

Điểm mấu chốt là **cấp phản hồi**. `EXECABORT` là lỗi của cả transaction do queue đã sai; `WRONGTYPE` trong **một phần tử reply** là lỗi của riêng lệnh khi chạy; còn `nil` dưới `WATCH` là **hủy có chủ đích do cạnh tranh**, không phải lỗi lệnh.

## 8. DISCARD: hủy giao dịch trước khi EXEC

`DISCARD` xóa hàng đợi transaction và thoát chế độ `MULTI`. Đây là cách chủ động từ bỏ một giao dịch **chưa chạy**.

```redis
DEL lab:tx:discard:key
MULTI
SET lab:tx:discard:key "not-committed"
DISCARD
GET lab:tx:discard:key
```

`SET` trả `QUEUED`; `DISCARD` trả `OK`; `GET` sau đó trả nil vì queued SET **chưa được chạy**.

### DISCARD không phải rollback sau EXEC

Sau khi `EXEC` đã thực thi xong, gọi `DISCARD` không thể hoàn tác những thay đổi trước đó. `DISCARD` có nghĩa là **bỏ queue chưa chạy**, không có chức năng “undo” trên dữ liệu đã thay đổi.

`DISCARD` cũng kết thúc việc theo dõi `WATCH` trên kết nối đó. Nếu một client quyết định không tiếp tục giao dịch, việc hủy/giải phóng trạng thái transaction đúng cách quan trọng hơn việc để connection được dùng lại trong trạng thái không rõ ràng.

## 9. WATCH: xung đột đồng thời không phải lỗi queue hoặc runtime

`WATCH` là cơ chế **optimistic locking**. Client theo dõi một hoặc nhiều key trước khi `MULTI`, đọc trạng thái hiện có, chuẩn bị các lệnh cập nhật, rồi `EXEC` chỉ chạy nếu các key đã watch **không bị thay đổi** kể từ lúc watch.

```text
WATCH key
GET key
MULTI
SET key newValue
EXEC
```

`WATCH` phải được gọi **trước `MULTI`**. Gọi `WATCH` bên trong transaction đang queue không phải cách hợp lệ để bắt đầu theo dõi. `WATCH`, `MULTI` và `EXEC` phải dùng **cùng một kết nối Redis**.

### 9.1. Lab hai kết nối: thấy EXEC trả nil

Để mô phỏng xung đột, cần **hai phiên `redis-cli` riêng**, ví dụ hai terminal cùng trỏ vào container lab:

```bash
docker exec -it redis-tx-errors-lab redis-cli
```

**Tại terminal A**, chuẩn bị:

```redis
DEL lab:tx:watch:counter lab:tx:watch:flag
SET lab:tx:watch:counter 0
WATCH lab:tx:watch:counter
GET lab:tx:watch:counter
MULTI
SET lab:tx:watch:counter 100
SET lab:tx:watch:flag "transaction-committed"
```

Hai lệnh `SET` cuối trả `QUEUED`. **Chưa gõ `EXEC` ở A**.

**Tại terminal B**, chạy:

```redis
INCR lab:tx:watch:counter
```

Lệnh B trả **1**, thay đổi key đang được terminal A theo dõi.

Quay lại **terminal A**:

```redis
EXEC
GET lab:tx:watch:counter
GET lab:tx:watch:flag
```

`EXEC` trả **nil/null** vì key được `WATCH` đã thay đổi. Không lệnh `SET` nào của transaction ở A được thực thi; `counter` vẫn là **1** (do B ghi) và `flag` không tồn tại.

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: WATCH counter
    A->>R: GET counter
    R-->>A: 0
    A->>R: MULTI
    A->>R: SET counter 100
    R-->>A: QUEUED
    B->>R: INCR counter
    R-->>B: 1
    A->>R: EXEC
    R-->>A: nil (WATCH conflict)
```

### 9.2. WATCH theo dõi việc key thay đổi, không so sánh “giá trị cuối”

Nếu client B đổi key từ 0 thành 1 rồi thành 0 trước khi A gọi `EXEC`, `WATCH` vẫn phát hiện **đã có thay đổi**. Vì vậy, đây không đơn thuần là phép so sánh giá trị hiện tại với giá trị A đã đọc.

Việc key bị `DEL`, `EXPIRE` hoặc eviction cũng có thể ảnh hưởng tới `WATCH` theo hành vi phiên bản Redis. Trên Redis từ 6.0.9, key đã hết hạn tự động trong khoảng watch cũng được tính là thay đổi khiến transaction bị hủy. Khi triển khai, hãy kiểm thử trên phiên bản server thực tế.

### 9.3. UNWATCH và những giới hạn

`UNWATCH` bỏ theo dõi các key của kết nối khi không còn cần optimistic locking; `EXEC` hoặc `DISCARD` cũng kết thúc trạng thái watch của transaction.

`WATCH` chỉ ngăn transaction khi phát hiện thay đổi trước `EXEC`; nó **không khóa key**, không làm client khác phải đợi, không tự tính toán điều kiện nghiệp vụ và **không rollback lỗi runtime** bên trong một lần `EXEC` đã bắt đầu.

## 10. Lập trình với WATCH: vòng retry có giới hạn

Một bài toán thường gặp là “chỉ cập nhật nếu số chỗ còn lại lớn hơn 0”. Nếu chỉ:

```text
GET available_seats -> 1
DECR available_seats
```

hai request Java đồng thời có thể cùng thấy 1 rồi đều `DECR`, tạo giá trị âm. `MULTI` đơn thuần không khắc phục vì kiểm tra đã xảy ra **ngoài** các lệnh queue. Có thể dùng `WATCH`:

```text
1. WATCH seats_key
2. GET seats_key
3. Nếu seats <= 0: UNWATCH, trả hết chỗ
4. MULTI
5. DECR seats_key
6. SET enrollment_marker_key ...
7. EXEC
8. Nếu EXEC trả nil: có xung đột, backoff rồi quay lại bước 1
9. Nếu EXEC trả array: kiểm tra TỪNG phản hồi, không bỏ qua lỗi runtime
```

Ví dụ lệnh trên một kết nối khi không có xung đột:

```redis
SET lab:tx:watch:counter 2
WATCH lab:tx:watch:counter
GET lab:tx:watch:counter
MULTI
DECR lab:tx:watch:counter
SET lab:tx:watch:flag "reserved"
EXEC
```

Trên Redis riêng, nếu không có client khác thay đổi counter, `EXEC` trả mảng gồm kết quả `DECR` (1) và `SET` (`OK`). Trong ứng dụng thật, marker phải là định danh reservation/learner cụ thể, và điều kiện số chỗ phải được kiểm soát cùng nguồn dữ liệu có thẩm quyền.

**Vòng retry cần giới hạn lần thử và thời gian**. Nếu contention cao, retry lập tức vô hạn có thể làm Redis quá tải; cần backoff có jitter, timeout và báo lỗi phù hợp. Khi `EXEC` trả **mảng chứa lỗi runtime**, **không** tự coi đó là “WATCH conflict, retry nguyên transaction” vì một phần thay đổi đã có thể được áp dụng.

## 11. Điều gì được bảo đảm, và điều gì không?

| Thuộc tính | MULTI/EXEC cung cấp? | Chi tiết |
| --- | --- | --- |
| Thực thi tuần tự các lệnh đã queue | **Có** | Theo thứ tự trong transaction |
| Không bị lệnh client khác chen giữa trong lúc EXEC | **Có** | Tính độc lập về lịch thực thi trong Redis |
| Kết quả trung gian của lệnh đang queue sẵn có trước EXEC | **Không** | Khi queue chỉ nhận `QUEUED` |
| Hủy toàn bộ nếu có lỗi queue-time | **Có** trên Redis hiện đại | `EXECABORT` |
| Rollback nếu có lỗi ở lệnh thứ N khi chạy | **Không** | Lệnh trước/sau vẫn có thể thành công |
| Kiểm tra điều kiện bằng đọc rồi rẽ nhánh trong cùng queue | **Không** tự động | Dùng `WATCH` + retry hoặc logic server-side phù hợp |
| Giao dịch nguyên tử với PostgreSQL/MySQL | **Không** | Hai hệ thống có vòng đời commit độc lập |
| Exactly-once qua HTTP retry/network failure | **Không** | Cần idempotency và trạng thái nghiệp vụ |
| Dữ liệu đã được ghi bền trên đĩa ngay khi EXEC trả | **Không mặc định** | Tùy cấu hình RDB/AOF, fsync và replication |

### Một mệnh đề dễ gây nhầm

“`MULTI/EXEC` là atomic” đúng theo nghĩa **các lệnh được chạy liên tiếp, không xen kẽ**, nhưng không nên diễn dịch thành “nếu lệnh thứ hai lỗi thì Redis đảo ngược lệnh thứ nhất”. Đối với ứng dụng, câu hỏi “transaction có lỗi hay không?” chưa đủ; phải hỏi **lỗi xảy ra ở giai đoạn nào và những thay đổi nào đã được áp dụng**.

## 12. Thiết kế để tránh trạng thái nghiệp vụ nửa thành công

Giả sử có hai key:

```text
course:42:seats-available -> số chỗ còn
course:42:enrolled        -> Set student IDs
```

Ứng dụng muốn giảm số chỗ và thêm học viên, nhưng viết:

```redis
MULTI
DECR course:42:seats-available
SADD course:42:enrolled student:7
EXEC
```

Nếu key `enrolled` đang là String do một lỗi cấu hình, `SADD` có thể báo **WRONGTYPE khi EXEC**, trong khi `DECR` trước đó **đã giảm số chỗ**. Điều này gây trạng thái không nhất quán trong Redis, dù cả hai lệnh ở cùng transaction.

### Cách giảm rủi ro

1. **Thiết kế namespace và loại dữ liệu ổn định.** Một key chỉ dùng cho một kiểu dữ liệu có chủ đích; không tái sử dụng tên key cho String/Set một cách ngẫu nhiên.
2. **Validate đầu vào và precondition trước khi có side effect.** Kiểm tra kiểu, số nguyên, giới hạn số chỗ và ID học viên. Nhưng nhớ rằng kiểm tra riêng lẻ trước transaction vẫn có race condition nếu các key bị client khác sửa.
3. **Kết hợp WATCH hoặc logic server-side.** Nếu điều kiện phụ thuộc trạng thái Redis thay đổi, dùng optimistic locking hoặc Lua/Redis Function để đọc–kiểm tra–ghi trong một lượt xử lý.
4. **Không trông chờ Redis tự rollback script.** Một Lua script cũng có thể gây lỗi runtime **sau khi đã thực hiện thay đổi**, nên cần sắp xếp kiểm tra kiểu/đầu vào **trước** các lệnh ghi.
5. **Bảo vệ side effect ngoài Redis.** Khi có database, email hoặc thanh toán, dùng outbox/event-driven workflow và idempotency phù hợp; `EXEC` không tạo distributed transaction.
6. **Quan sát và đối soát.** Nếu phản hồi `EXEC` chứa lỗi một phần, ghi nhận để reconciliation thay vì im lặng trả thành công.

### Ví dụ ý tưởng Lua: kiểm tra trước, ghi sau

Script minh họa xử lý chỗ học **chỉ trong Redis**. Nó vẫn cần triển khai đúng quyền và hash slot nếu chạy Redis Cluster:

```lua
-- KEYS[1]: số chỗ còn (String số nguyên)
-- KEYS[2]: Set học viên đã đăng ký
-- ARGV[1]: member student ID
-- Đặt kiểm tra trước thao tác ghi để tránh lỗi kiểu dữ liệu phổ biến.

local seatType = redis.call('TYPE', KEYS[1]).ok
local setType  = redis.call('TYPE', KEYS[2]).ok
if seatType ~= 'string' or (setType ~= 'set' and setType ~= 'none') then
    return redis.error_reply('invalid key type')
end

local seats = tonumber(redis.call('GET', KEYS[1]))
if not seats or seats < 0 or seats ~= math.floor(seats) then
    return redis.error_reply('invalid seat count')
end
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return 0 -- đã đăng ký: không giảm chỗ
end
if seats == 0 then
    return -1 -- hết chỗ
end

redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1 -- đăng ký mới
```

Với dữ liệu đúng kiểu và không có lỗi tài nguyên, script xử lý điều kiện và ghi mà không bị lệnh khác chen vào. **Không coi script là một giao dịch có rollback tự động**: nếu phát sinh lỗi sau một lệnh ghi, Redis không đảo ngược thay đổi đã thực hiện. Script trên chỉ là ví dụ giáo dục, chưa xử lý toàn bộ lỗi tài nguyên, mốc số nguyên, giới hạn ACL, bảo mật hay tương thích schema; không triển khai nguyên xi cho nghiệp vụ thanh toán.

## 13. Redis Cluster và lệnh trong transaction

Trong Redis Cluster, mỗi key thuộc một hash slot. Nhiều lệnh trong một transaction cần được client định tuyến đúng và thỏa các ràng buộc slot của môi trường Redis Cluster; transaction đa key khác slot có thể bị từ chối hoặc không được thực thi như bạn mong muốn.

Ví dụ các key cùng hash tag:

```text
edu:v1:course:{42}:seats
edu:v1:course:{42}:students
edu:v1:course:{42}:marker:student7
```

Các key có cùng phần `{42}` được hash tới cùng slot, phù hợp khi giao dịch cần thao tác chúng cùng nhau. Tuy nhiên, **không gom mọi course của mọi tenant vào cùng một tag** vì có thể tạo hotspot trên một shard.

Đặc biệt, nếu transaction thất bại trước khi chạy do sai slot, định tuyến hoặc quyền ACL, cần phân loại lỗi **trên đường gửi lệnh tới cluster** khác với lỗi dữ liệu khi lệnh đã chạy. Client có thể xử lý redirect/retry theo thư viện, nhưng không được tự suy rằng mọi lỗi mạng chỉ đơn giản là `EXECABORT`.

`WATCH`, `MULTI` và `EXEC` vẫn cần giữ đúng **kết nối** trong transaction; pool Java không được vô tình chuyển các lệnh sang các connection khác nhau.

## 14. Xử lý kết quả EXEC trong Java

Cách SDK biểu diễn kết quả khác nhau:

- Jedis có các lớp transaction/response; một số phiên bản báo lỗi qua exception khi lấy từng kết quả, trong khi phiên bản khác có thể expose lỗi ở danh sách `EXEC`.
- Lettuce có API đồng bộ/bất đồng bộ/reactive; trạng thái queue và kết quả trả về phải được chờ theo đúng contract.
- Spring Data Redis có thể trả list trong `exec()`, sử dụng serializer khác nhau theo cấu hình và đóng gói exception.

Vì các chữ ký thay đổi theo phiên bản, đoạn dưới là **pseudocode**, không phải Java có thể biên dịch nguyên xi:

```java
// Dùng MỘT Redis connection xuyên suốt MULTI -> EXEC.
RedisConnection connection = pool.borrowDedicatedConnection();
try {
    connection.multi();
    connection.queueSet("lab:tx:java:state", "started");
    connection.queueListPush("lab:tx:java:state", "item"); // WRONGTYPE khi chạy
    connection.queueSet("lab:tx:java:flag", "done");

    ExecResult result = connection.exec();

    if (result.isAbortedBeforeExecution()) {
        // Lỗi trước EXEC: không có lệnh trong transaction đã chạy.
        throw new QueuePhaseFailure(result.error());
    }
    if (result.isWatchConflict()) {
        // Nil: đọc lại dữ liệu và retry có giới hạn nếu an toàn.
        throw new OptimisticConflict();
    }

    // EXEC có thể trả một mảng gồm success + error xen kẽ.
    for (int i = 0; i < result.size(); i++) {
        if (result.item(i).isError()) {
            metrics.recordPartialTransactionFailure(i, result.item(i).error());
            // KHÔNG giả định rollback, KHÔNG retry mù quáng.
        }
    }
} finally {
    // Nếu chưa EXEC, hủy queue/unwatch trước khi trả connection cho pool.
    pool.releaseSafely(connection);
}
```

**Các class `ExecResult`, `QueuePhaseFailure`, `OptimisticConflict`, `RedisConnection` trong ví dụ là kiểu minh họa**, không phải API có sẵn của Jedis/Lettuce. Khi viết code thật, cần kiểm tra đúng method và behavior của thư viện đang dùng, đặc biệt trường hợp Redis trả nil, `EXECABORT` hoặc lỗi trong một item.

### Tại sao không được chỉ bắt một exception ở ngoài cùng?

Giả sử `EXEC` đã chạy `SET key1` thành công, `LPUSH key2` lỗi, rồi `SET key3` thành công. Nếu Java ném exception ngay khi đọc kết quả lệnh thứ hai và bỏ qua các kết quả còn lại, phần mềm có thể **báo “giao dịch thất bại, không ghi gì”** trong khi key1 và key3 đã thay đổi.

Một bộ xử lý transaction an toàn nên:

1. Phân biệt **queue-time failure**, **WATCH conflict**, **execution-time item error** và **network uncertainty**.
2. Biết tên lệnh/ý nghĩa nghiệp vụ tương ứng với từng vị trí trong mảng kết quả.
3. Không tái sử dụng kết nối có transaction dang dở mà không cleanup an toàn.
4. Dùng idempotency token/transaction ID ở tầng nghiệp vụ khi thao tác được phép retry.
5. Ghi metric và cảnh báo cho các transaction có **một phần thay đổi đã thành công**.

### Lưu ý với pipeline

Pipelining giảm round trip bằng cách gửi nhiều lệnh mà không đợi từng phản hồi; nó **không tự tạo transaction**. Một pipeline chứa `MULTI`/`EXEC` phải bảo toàn thứ tự, kết nối và cách ghép reply theo đúng contract client. Không đánh đồng “có pipeline” với “đã có rollback” hoặc “đã có khóa cạnh tranh”.

## 15. Retry, timeout và những kết quả không chắc chắn

Lỗi mạng có thể xảy ra ở nhiều thời điểm:

```text
Client                Redis
  MULTI --------------> OK
  SET ... ------------> QUEUED
  SET ... ------------> QUEUED
  EXEC --------------->
     [Mạng ngắt khi đang chờ reply]
  ???                 Redis có thể đã thực thi EXEC
```

Nếu Java chỉ thấy timeout, **không thể kết luận** “`EXEC` chắc chắn chưa chạy”. Retry toàn transaction có thể gây tác dụng phụ lặp lại như `INCR` tăng hai lần, `LPUSH` tạo hai phần tử hoặc cập nhật trạng thái không còn đúng.

| Loại thao tác | Retry mù quáng có thể gây gì? | Hướng xử lý |
| --- | --- | --- |
| `SET key value` cùng giá trị | Thường đặt lại cùng giá trị | Vẫn cân nhắc TTL, version và thời điểm ghi |
| `INCR key` | Tăng thêm lần nữa | Dùng idempotency token hoặc kiểm tra trạng thái nguồn |
| `LPUSH key item` | Có thể thêm phần tử trùng | Cơ chế dedup theo ID |
| `SADD set member` | Member không trùng, thường lặp lại an toàn ở cấp Set | Vẫn cần đánh giá side effect khác trong transaction |
| `XADD stream * ...` | Sinh ID mới và thêm event trùng | Cần event ID/logic dedup phù hợp |
| Ghi Redis rồi cập nhật database | Có thể lệch hai hệ thống | Outbox, retry bền vững, đối soát |

**Phân biệt:** `WATCH` trả nil là trạng thái hủy giao dịch có thể được xử lý bằng đọc lại/retry; timeout khi nhận `EXEC` là tình huống **không biết chắc giao dịch đã chạy hay chưa**. Quy trình retry cho hai trường hợp không giống nhau.

## 16. Quan sát vận hành và checklist xử lý lỗi

Khi điều tra transaction lỗi, cần kiểm tra cả trạng thái key và các thành phần liên quan:

```redis
TYPE lab:tx:exec:type
GET lab:tx:exec:marker
GET lab:tx:exec:state
EXISTS lab:tx:queue:before
EXISTS lab:tx:queue:after
INFO stats
INFO memory
```

Các lệnh `GET`/`TYPE`/`EXISTS` giúp xác minh **trạng thái hiện tại**; chúng không phải nhật ký đầy đủ của transaction đã chạy trước đó. Nếu có client khác ghi đồng thời, kết quả đọc sau `EXEC` có thể phản ánh thay đổi mới hơn. Redis `MONITOR` có thể hỗ trợ điều tra trong môi trường cô lập nhưng rất tốn tài nguyên và có nguy cơ lộ dữ liệu nhạy cảm; không bật tùy tiện trên production.

| Triệu chứng | Cần kiểm tra | Kết luận không nên vội |
| --- | --- | --- |
| `QUEUED` rồi `EXECABORT` | Lỗi queue-time trong transaction | “Lệnh QUEUED đã chạy thành công” |
| `EXEC` có phần tử `WRONGTYPE` | Kiểu key tại lúc thực thi; các item còn lại | “Redis đã rollback tất cả” |
| `EXEC` có lỗi số học `INCR` | Giá trị String tại lúc chạy | “Chỉ lỗi cú pháp khi queue” |
| `EXEC` trả nil | Có dùng `WATCH` và key bị thay đổi không | “Redis server bị lỗi” |
| `XACK`/`SET` ngoài Redis transaction hoàn tất, database lỗi | Ranh giới hệ thống và thứ tự commit | “MULTI có rollback PostgreSQL” |
| Timeout khi chờ `EXEC` | Connection, request ID và trạng thái dữ liệu | “Chắc chắn chưa commit nên retry ngay” |
| `CROSSSLOT` ở Cluster | Hash slot, routing, tên key | “Lỗi dữ liệu runtime của riêng một lệnh” |
| Transaction lâu, p99 tăng | Số lệnh, payload, hot key, key contention | “MULTI tự tăng throughput” |

**Chỉ số hữu ích:** số transaction `EXECABORT`, số `WATCH` conflict, số phản hồi `EXEC` có lỗi item, số lần retry, timeout không xác định kết quả, độ dài transaction và thời gian p95/p99 phía Java. Có thể gắn transaction với một correlation ID bên ứng dụng để đối chiếu trạng thái trước/sau mà không log thông tin nhạy cảm.

### Checklist trước khi dùng MULTI/EXEC cho nghiệp vụ

- Biết chính xác **trường hợp lệnh nào có thể lỗi khi queue** và **trường hợp lệnh nào có thể lỗi lúc chạy**.
- Thống nhất kiểu và vòng đời của từng Redis key.
- Nếu có điều kiện phụ thuộc giá trị hiện tại, dùng `WATCH` hoặc phương thức server-side phù hợp.
- Kiểm tra từng phần tử của `EXEC`, không chỉ phản hồi tổng.
- Có chiến lược retry riêng cho `EXECABORT`, `WATCH` nil và lỗi mạng không rõ kết quả.
- Xác định các side effect của transaction có idempotent không.
- Không dựa vào rollback Redis cho lỗi runtime; cần cơ chế bù trừ/đối soát nếu có thể nửa thành công.
- Kiểm thử trên Redis Cluster, persistence và client Java đúng phiên bản triển khai.

## 17. Bài lab tổng hợp: dự đoán rồi kiểm chứng

Hãy đoán trước các phản hồi, sau đó chạy trong môi trường Redis lab của phần 3. Mỗi block phải thực thi trên **cùng kết nối** khi có `MULTI`.

### Bài A — Lỗi khi xếp hàng

```redis
DEL lab:tx:lab:a lab:tx:lab:b
MULTI
SET lab:tx:lab:a 1
SET lab:tx:lab:broken
SET lab:tx:lab:b 2
EXEC
EXISTS lab:tx:lab:a
EXISTS lab:tx:lab:b
```

**Đáp án:** lệnh `SET ... broken` lỗi sai số đối số **trước `EXEC`**; `EXECABORT`; cả hai `EXISTS` bằng **0**. Không có `SET` nào của transaction được thực thi.

### Bài B — Lỗi runtime giữa hai lệnh thành công

```redis
DEL lab:tx:lab:state lab:tx:lab:done
MULTI
SET lab:tx:lab:state text
LPUSH lab:tx:lab:state item
SET lab:tx:lab:done yes
EXEC
GET lab:tx:lab:state
GET lab:tx:lab:done
```

**Đáp án:** `EXEC` chứa **[OK, WRONGTYPE, OK]**. Hai `GET` sau đó trả **text** và **yes**. Đây là transaction có **một phần lệnh thất bại**, không có rollback.

### Bài C — DISCARD bỏ queue

```redis
DEL lab:tx:lab:discarded
MULTI
SET lab:tx:lab:discarded 100
DISCARD
EXISTS lab:tx:lab:discarded
```

**Đáp án:** `EXISTS` trả **0**, vì lệnh `SET` mới được queue, chưa hề được thực thi.

### Bài D — Phản hồi của EXEC có nhiều kiểu dữ liệu

```redis
DEL lab:tx:lab:counter lab:tx:lab:value
MULTI
SET lab:tx:lab:counter 0
INCR lab:tx:lab:counter
GET lab:tx:lab:counter
SET lab:tx:lab:value abc
INCR lab:tx:lab:value
GET lab:tx:lab:value
EXEC
```

**Đáp án:** mảng phản hồi theo thứ tự **[OK, 1, "1", OK, lỗi giá trị không phải số nguyên, "abc"]**. Một lỗi ở `INCR ... value` không làm mất kết quả của các lệnh khác.

### Bài E — WATCH phát hiện xung đột

Mở **hai kết nối** theo hướng dẫn phần 9. Tại A:

```redis
DEL lab:tx:lab:watched lab:tx:lab:watch-result
SET lab:tx:lab:watched 0
WATCH lab:tx:lab:watched
MULTI
SET lab:tx:lab:watched 100
SET lab:tx:lab:watch-result 1
```

Chưa gọi `EXEC`. Tại B:

```redis
INCR lab:tx:lab:watched
```

Quay lại A:

```redis
EXEC
GET lab:tx:lab:watched
EXISTS lab:tx:lab:watch-result
```

**Đáp án:** `EXEC` trả **nil**, `GET watched` trả **1** do B đã tăng và `EXISTS watch-result` trả **0**. Không có lệnh queue nào trong transaction A đã chạy.

### Dọn đúng những key đã sử dụng

Sau khi các phiên transaction đã kết thúc (không còn đang `MULTI`), trong Redis CLI lab chạy:

```redis
UNLINK lab:tx:intro:name lab:tx:intro:views lab:tx:queue:before lab:tx:queue:after lab:tx:exec:type lab:tx:exec:marker lab:tx:exec:counter lab:tx:exec:state lab:tx:exec:finished lab:tx:watch:counter lab:tx:watch:flag lab:tx:discard:key lab:tx:lab:a lab:tx:lab:b lab:tx:lab:state lab:tx:lab:done lab:tx:lab:discarded lab:tx:lab:counter lab:tx:lab:value lab:tx:lab:watched lab:tx:lab:watch-result
```

`UNLINK` gỡ những key được chỉ định. Giá trị trả về có thể nhỏ hơn số tên vì một số key chưa được tạo. Không dùng `FLUSHDB`/`FLUSHALL` trên Redis chia sẻ. Thoát CLI bằng `exit` và từ terminal host chạy `docker stop redis-tx-errors-lab` **chỉ nếu bạn đã tạo container lab đó**.

## 18. Câu hỏi tự kiểm tra

1. Trong Redis `MULTI`, phản hồi `QUEUED` có chứng minh một lệnh `SET` đã sửa key chưa? Vì sao?
2. Một transaction có ba lệnh: `SET a 1`, `SET b` (thiếu tham số), `SET c 3`. `EXEC` xử lý cả transaction như thế nào?
3. Vì sao `LPUSH key item` có thể queue thành công rồi chỉ báo `WRONGTYPE` bên trong `EXEC`?
4. `EXEC` trả mảng `[OK, WRONGTYPE, OK]`. Hai lệnh thành công có bị rollback không? Java nên ghi nhận kết quả ra sao?
5. `INCR` trên key chứa `abc` lỗi khi queue hay khi thực thi? Lệnh `GET` ở phía sau trong cùng transaction có thể trả gì?
6. `DISCARD` có thể hoàn tác một transaction mà `EXEC` đã chạy thành công không?
7. Khi `WATCH` phát hiện key được kết nối khác thay đổi, `EXEC` trả gì? Nó có giống `EXECABORT` không?
8. `WATCH` có khóa key khiến client B bị chặn không? Nếu B thay đổi rồi đặt giá trị cũ lại, A có bị hủy transaction không?
9. Khi client timeout trong lúc chờ phản hồi `EXEC`, tại sao retry tất cả `INCR` là không an toàn?
10. Với một thao tác `DECR seats` rồi `SADD student`, vì sao một lỗi `WRONGTYPE` ở `SADD` có thể khiến số chỗ bị giảm mà học viên chưa được thêm?
11. Một Lua script có bảo đảm rollback khi một lệnh ghi giữa script bị lỗi không? Tại sao cần kiểm tra trước các lệnh ghi?
12. Trong Redis Cluster, một transaction nhiều key cần chú ý điều gì về hash slot và connection?
13. Giao dịch Redis có thay thế transaction SQL giữa Redis và PostgreSQL không? Nếu không, ứng dụng cần những cơ chế nào?
14. Hãy phân biệt **lỗi queue-time**, **lỗi runtime trong mảng EXEC**, **WATCH conflict** và **timeout không rõ kết quả** bằng một ví dụ mỗi loại.

**Ghi nhớ:** Lỗi **trước `EXEC`** khi queue (sai số tham số, lệnh không tồn tại...) khiến Redis **`EXECABORT`** và không chạy các lệnh đã xếp. Lỗi **khi thực thi từng lệnh** (như `WRONGTYPE`, `INCR` gặp chuỗi không phải số) xuất hiện ở **phần tử tương ứng trong phản hồi `EXEC`**; các lệnh khác vẫn có thể thành công và Redis **không tự rollback**. `WATCH` phát hiện cạnh tranh trước commit thì `EXEC` trả **nil** và không chạy transaction. Khi tích hợp Java, hãy phân loại đúng lỗi, kiểm tra **từng kết quả**, hạn chế retry mù quáng và thiết kế idempotency/đối soát cho những thay đổi nghiệp vụ.

### Tài liệu tham khảo chính thức

- [Redis transactions — MULTI, EXEC, DISCARD, WATCH và lỗi](https://redis.io/docs/latest/develop/using-commands/transactions/).
- [MULTI — bắt đầu giao dịch](https://redis.io/docs/latest/commands/multi/).
- [EXEC — thực thi hàng đợi](https://redis.io/docs/latest/commands/exec/).
- [WATCH — optimistic locking](https://redis.io/docs/latest/commands/watch/).
- [DISCARD — bỏ giao dịch chưa thực thi](https://redis.io/docs/latest/commands/discard/).
