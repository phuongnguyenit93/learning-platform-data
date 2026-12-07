# Thử lại và điều kiện thao tác có thể thực hiện lặp an toàn

## 1. Vì sao retry có thể làm sai dữ liệu?

Trong **DATAFLOW_PROGRAMMING**, một tác vụ có thể gọi database, thanh toán, gửi thông báo hoặc ghi kết quả vào một hệ thống khác. Khi tác vụ gặp timeout hay mất kết nối, nó thường không biết yêu cầu đã được xử lý hay chưa. Nếu gửi lại yêu cầu, hệ thống đích có thể thực hiện cùng một tác động lần thứ hai.

Ví dụ một service nhận yêu cầu thanh toán 500.000 đồng. Service gọi cổng thanh toán, cổng đã trừ tiền thành công nhưng phản hồi bị mất trên mạng. Client thấy timeout và gửi lại. Nếu lần gọi thứ hai tạo một giao dịch mới, khách hàng có thể bị trừ tiền hai lần dù client chỉ nghĩ rằng mình đang thử lại một yêu cầu chưa rõ kết quả.

Đây là vấn đề **kết quả không xác định (ambiguous outcome)**: timeout chỉ cho biết caller không nhận được phản hồi đúng hạn; nó không chứng minh thao tác ở phía server đã thất bại.

Để retry an toàn, cần phân biệt:

- **Retry:** gửi lại một thao tác sau lỗi hoặc khi chưa nhận được kết quả.
- **Idempotent operation:** thực hiện một hay nhiều lần cho cùng một định danh và đầu vào tạo ra cùng trạng thái hiệu lực như thực hiện một lần.
- **Deduplication:** nhận diện và bỏ qua một yêu cầu/sự kiện đã được xử lý.
- **Idempotency key:** khóa ổn định giúp hệ thống nhận ra các lần gửi lại thuộc cùng một thao tác logic.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: Create payment, key K
    A->>D: Record payment + result
    D-->>A: Commit success
    Note over A,C: Response bị mất trên mạng
    C->>A: Retry cùng key K
    A->>D: Lookup key K
    D-->>A: Return stored result
    A-->>C: Same payment result
```

Bài học thuộc chương **Lỗi và khôi phục** của module **DATAFLOW_PROGRAMMING**. Module học cách biểu diễn quan hệ phụ thuộc thành đồ thị, điều phối pipeline và xử lý thực thi bất đồng bộ/phân tán. Bài này tập trung vào điều kiện để một task, message consumer hoặc sink có thể được chạy lại mà không nhân đôi tác động nghiệp vụ.

Sau bài học, bạn có thể:

- Giải thích vì sao timeout và retry có thể tạo side effect trùng.
- Phân biệt idempotency, deduplication và exactly-once.
- Thiết kế idempotency key, request fingerprint và nơi lưu kết quả.
- Phân loại lỗi có thể retry và lỗi không nên retry.
- Dùng exponential backoff, jitter, deadline và retry budget.
- Kết hợp idempotency với transaction, outbox/inbox và optimistic concurrency.
- Xử lý replay từ checkpoint và message broker an toàn.
- Hiện thực một API idempotent đơn giản bằng Java 17.

## 2. Retry không đồng nghĩa thao tác thất bại

Một request đi qua nhiều bước: client gửi, mạng truyền, server nhận, server thực hiện side effect, server ghi kết quả, rồi phản hồi quay về. Lỗi có thể xảy ra ở bất kỳ bước nào.

| Thời điểm lỗi | Trạng thái có thể có ở server | Caller nên hiểu thế nào? |
|---|---|---|
| Trước khi request tới server | Chưa thực hiện | Có thể gửi lại nếu request hợp lệ |
| Server nhận nhưng chưa xử lý | Chưa có side effect | Có thể gửi lại theo giao thức |
| Trong lúc xử lý | Có thể đã thực hiện một phần | Kết quả chưa rõ; cần tra cứu hoặc retry có idempotency |
| Sau khi commit, trước khi phản hồi | Side effect đã hoàn tất | Retry có thể lặp tác động nếu không deduplicate |
| Sau khi phản hồi đã tới caller | Caller có kết quả | Thường không cần retry |

Một timeout ở client không thể phân biệt chắc chắn hai trường hợp: server chưa nhận request và server đã commit nhưng response bị mất. Vì vậy, retry một thao tác có side effect phải dùng cùng một identity để server có thể trả lại kết quả cũ.

### 2.1. At-most-once, at-least-once và effect một lần

- **At-most-once delivery:** message được giao không quá một lần, nhưng có thể bị mất nếu lỗi xảy ra.
- **At-least-once delivery:** message được giao lại cho tới khi được xác nhận; consumer có thể nhận trùng.
- **Effectively-once effect:** message có thể được giao nhiều lần nhưng side effect nghiệp vụ chỉ được áp dụng một lần nhờ idempotency/deduplication và ranh giới lưu trữ phù hợp.

At-least-once thường được chọn vì ưu tiên không mất message. Đổi lại, consumer phải chịu được duplicate. Không nên tuyên bố exactly-once chỉ vì broker có transaction hoặc producer bật một cờ; bảo đảm phải bao phủ cả source, state và sink.

## 3. Idempotency là gì?

Một thao tác f là idempotent nếu áp dụng lặp lại cùng một yêu cầu không làm thay đổi trạng thái hiệu lực sau lần đầu:

\\[
f(f(S,r),r)=f(S,r)
\\]

Trong đó S là trạng thái ban đầu và r là cùng một request logic.

Ví dụ:

- Đặt trạng thái đơn hàng thành SHIPPED theo một phiên bản xác định có thể idempotent.
- Xóa tài nguyên theo ID có thể idempotent nếu xóa một tài nguyên đã vắng mặt vẫn trả kết quả phù hợp.
- Tạo một payment mới thường không idempotent nếu mỗi lần gọi tạo một payment ID khác.
- Cộng thêm 100 vào số dư không idempotent; gửi cùng lệnh hai lần làm số dư tăng 200.

Idempotency nói về **hiệu lực cuối cùng**, không nhất thiết về phản hồi giống từng byte. API nên quy định rõ retry cùng key trả về cùng kết quả nghiệp vụ ban đầu, kể cả khi trạng thái tài nguyên đã thay đổi thêm sau đó.

### 3.1. Idempotent theo trạng thái và idempotent theo request

PUT /users/42 đặt tên người dùng thành An có thể idempotent về trạng thái: gọi nhiều lần vẫn có tên An. Nhưng nếu mỗi lần PUT còn gửi email thông báo hoặc ghi một audit event mới, tổng tác động của request có thể không idempotent.

Do đó, cần kiểm tra toàn bộ side effect của handler: database write, message publish, email, thanh toán, webhook và metric nghiệp vụ. Một phép gán idempotent ở database không làm cho các tác động bên ngoài tự động idempotent.

## 4. Idempotency key

**Idempotency key** là định danh do caller tạo hoặc được hệ thống tạo một lần cho một thao tác logic. Mọi lần retry cùng thao tác phải dùng lại key đó.

Ví dụ:

```http
POST /payments
Idempotency-Key: pay-checkout-8f31...

{
  "orderId": "O-1042",
  "amount": 500000,
  "currency": "VND"
}
```

Nếu client timeout, nó gửi lại cùng request và cùng Idempotency-Key. Server tìm key đã lưu:

- Nếu key chưa tồn tại, server thực hiện thao tác và lưu kết quả.
- Nếu key đã hoàn tất với cùng nội dung request, server trả lại kết quả đã lưu.
- Nếu key đã được dùng với nội dung khác, server từ chối vì caller đang tái sử dụng key sai mục đích.
- Nếu thao tác đang được xử lý, server chờ, trả trạng thái đang xử lý hoặc yêu cầu caller thử lại sau theo hợp đồng.

### 4.1. Phạm vi của key

Key cần có phạm vi rõ ràng, thường gồm tenant/account, loại thao tác và key do client cung cấp. Nếu chỉ dùng key ngắn toàn cục, hai khách hàng khác nhau có thể vô tình đụng nhau. Một dạng identity logic:

```text
tenantId + operationType + idempotencyKey
```

Không dùng một key chung cho mọi thao tác của người dùng. Cũng không tạo UUID mới mỗi lần retry, vì như vậy server không thể biết các request thuộc cùng thao tác.

### 4.2. Request fingerprint

Server nên lưu fingerprint của payload hoặc các trường nghiệp vụ có ý nghĩa. Khi cùng key được gửi lại:

- fingerprint trùng: đây có thể là retry hợp lệ;
- fingerprint khác: từ chối vì cùng key đang đại diện cho hai request khác nhau.

Fingerprint cần được tạo từ biểu diễn chuẩn hóa. Không nên hash JSON tùy ý nếu thứ tự field, số dạng chuỗi/số hoặc giá trị mặc định có thể thay đổi dù request nghiệp vụ tương đương. Có thể canonicalize payload hoặc lưu trực tiếp các trường đã chuẩn hóa.

### 4.3. Thời gian lưu key

Nếu xóa idempotency record quá sớm, một retry rất muộn hoặc message replay có thể tạo side effect mới. Retention cần dài hơn thời gian retry tối đa, thời gian broker có thể replay, khoảng phục hồi checkpoint và thời gian client có thể gửi lại theo hợp đồng.

Với thao tác tài chính hoặc thao tác có hậu quả lâu dài, cần cân nhắc lưu identity lâu hơn hoặc dùng business key duy nhất trong bảng nghiệp vụ. TTL không được chọn chỉ để giảm kích thước bảng mà bỏ qua horizon replay.

## 5. Deduplication phải nguyên tử với side effect

Một lỗi thiết kế phổ biến là:

1. Kiểm tra key chưa tồn tại.
2. Thực hiện side effect.
3. Ghi key đã xử lý.

Hai request đồng thời có thể cùng kiểm tra và đều thấy key chưa tồn tại, sau đó cả hai cùng thực hiện side effect. Đây là race condition.

Một lỗi khác là thực hiện side effect trước rồi mới ghi dedup record. Nếu server crash giữa hai bước, request retry sẽ không thấy record và thực hiện side effect lần nữa.

Nếu side effect và idempotency record nằm trong cùng một database, hãy cập nhật chúng trong **cùng transaction**. Một transaction có thể:

1. Insert idempotency key với unique constraint.
2. Nếu key đã tồn tại, đọc fingerprint và kết quả đã lưu.
3. Nếu là request mới, thực hiện thay đổi nghiệp vụ.
4. Lưu response/result và đánh dấu hoàn tất.
5. Commit cả thay đổi nghiệp vụ lẫn idempotency record.

### 5.1. Ví dụ schema và transaction

Một bảng lưu kết quả idempotency có thể có:

| Cột | Mục đích |
|---|---|
| scope | Tenant và loại thao tác |
| idempotency_key | Key do caller cung cấp |
| request_hash | Fingerprint payload đã chuẩn hóa |
| status | IN_PROGRESS hoặc COMPLETED |
| response_code | Mã phản hồi đã lưu |
| response_body | Kết quả nghiệp vụ đã lưu |
| created_at, expires_at | Quản lý retention |

Đặt unique constraint trên (scope, idempotency_key). Luồng transaction ở mức khái niệm:

```sql
BEGIN;

INSERT INTO idempotency_record
    (scope, idempotency_key, request_hash, status)
VALUES
    (:scope, :key, :request_hash, 'IN_PROGRESS')
ON CONFLICT (scope, idempotency_key) DO NOTHING;

SELECT request_hash, status, response_code, response_body
FROM idempotency_record
WHERE scope = :scope AND idempotency_key = :key
FOR UPDATE;

-- Nếu hash khác: trả conflict.
-- Nếu COMPLETED: trả response đã lưu.
-- Nếu là request mới: cập nhật business row, lưu response và COMPLETED.

COMMIT;
```

Đây là phác thảo transaction; cú pháp và hành vi khóa phụ thuộc database. Với cách giữ transaction mở xuyên suốt thao tác, request đồng thời cùng key có thể phải chờ unique conflict/row lock. Cần đặt lock timeout và quy định phản hồi khi request đầu tiên đang xử lý.

Không nên commit một dòng IN_PROGRESS riêng rồi mới thực hiện side effect ở transaction khác mà không có lease/recovery protocol. Nếu tiến trình chết, record có thể bị kẹt vô thời hạn. Nếu dùng trạng thái processing bền vững, cần owner, lease expiry, fencing token và cơ chế phục hồi.

### 5.2. Nếu side effect nằm ngoài database?

Một transaction SQL không thể tự nguyên tử hóa việc ghi database và gọi cổng thanh toán/email/broker bên ngoài. Nếu database commit nhưng lời gọi ngoài thất bại, hoặc lời gọi ngoài thành công nhưng database rollback, hai hệ thống sẽ lệch nhau.

Các lựa chọn:

- dùng idempotency key mà nhà cung cấp bên ngoài hỗ trợ;
- dùng transactional outbox để phát lệnh sau khi transaction nghiệp vụ commit;
- dùng inbox/dedup ở consumer để áp dụng message một lần theo event ID;
- dùng saga/compensation khi quy trình nhiều dịch vụ không thể có một transaction chung;
- đối soát trạng thái với nhà cung cấp khi kết quả request không rõ.

## 6. Transactional outbox và inbox

**Transactional outbox** giải quyết khoảng trống giữa cập nhật database và publish event. Trong cùng transaction, ứng dụng cập nhật business data và thêm một outbox row. Một dispatcher đọc outbox rồi publish message. Nếu publish bị retry, message có thể được gửi nhiều lần; consumer cần idempotency.

**Inbox** lưu ID message đã được consumer xử lý. Consumer thực hiện dedup record và thay đổi nghiệp vụ trong cùng transaction, nhờ đó một message giao lại không áp dụng side effect lần nữa.

```mermaid
flowchart LR
    A["API command"] --> T["Database transaction"]
    T --> B["Business state"]
    T --> O["Outbox row"]
    O --> P["Publisher / dispatcher"]
    P --> Q["Message broker"]
    Q --> C["Consumer"]
    C --> I["Inbox dedup + business update"]
    I --> R["Consumer state"]
```

### 6.1. Outbox không tự bảo đảm broker chỉ nhận một lần

Dispatcher có thể publish thành công rồi crash trước khi đánh dấu outbox row đã gửi. Khi khởi động lại, nó publish lại. Đây là hành vi at-least-once có chủ đích. Consumer cần dùng eventId ổn định để dedup.

### 6.2. Inbox phải commit cùng business update

Nếu consumer ghi inbox trước rồi crash trước khi cập nhật business state, lần giao lại sẽ bị bỏ qua và side effect bị mất. Nếu cập nhật business state trước rồi crash trước khi ghi inbox, lần giao lại có thể áp dụng trùng. Hai thao tác phải cùng transaction nếu chúng nằm trong cùng database.

Nếu side effect cuối cùng là một API bên ngoài, inbox không đủ để bảo đảm nguyên tử; consumer cần truyền idempotency key tới API đó hoặc đưa lệnh vào outbox tiếp theo.

## 7. Phân loại lỗi trước khi retry

Không phải mọi lỗi đều tạm thời. Retry một lỗi vĩnh viễn chỉ làm tăng tải và trì hoãn phản hồi.

| Loại lỗi | Ví dụ | Chính sách thường dùng |
|---|---|---|
| Network transient | Connection reset, lỗi DNS tạm thời | Retry có giới hạn nếu thao tác an toàn |
| Timeout | Không nhận phản hồi đúng hạn | Kết quả có thể không rõ; retry cùng key hoặc tra cứu |
| Rate limit | HTTP 429 | Tôn trọng Retry-After, giảm tốc |
| Service unavailable | HTTP 503 hoặc lỗi phụ thuộc tạm thời | Retry có backoff nếu hợp đồng cho phép |
| Validation | Payload sai, trường bắt buộc thiếu | Không retry nếu request không đổi |
| Authentication/authorization | Token hết hạn, thiếu quyền | Làm mới credential hoặc sửa quyền; không lặp vô hạn |
| Business rejection | Số dư không đủ, đơn đã hủy | Không retry tự động nếu điều kiện nghiệp vụ chưa đổi |
| Version conflict | Optimistic lock conflict | Đọc lại state, tính lại lệnh rồi thử lại có kiểm soát |
| Programming error | Null bug, invariant violation | Không retry như lỗi mạng; báo lỗi và sửa code |

HTTP status chỉ là một tín hiệu. Ví dụ 409 có thể là conflict do version và có thể xử lý bằng read-modify-retry; nhưng 409 vì idempotency key được dùng với payload khác thì phải trả lỗi cho caller. Cần dựa trên mã lỗi và semantics API cụ thể.

### 7.1. Retry có điều kiện

Trước khi retry, xác định:

1. Lỗi có khả năng tự hết không?
2. Thao tác có thể đã tạo side effect chưa?
3. Request có idempotent hoặc có idempotency key không?
4. Deadline còn đủ để thử lại không?
5. Có Retry-After hoặc giới hạn từ dịch vụ đích không?
6. Lỗi đã được retry ở tầng khác chưa?

Nếu không thể xác định side effect và thao tác không an toàn khi lặp, hãy tra cứu theo business key/request ID hoặc chuyển sang quy trình reconciliation thay vì gửi lại mù quáng.

## 8. Exponential backoff và jitter

Retry liên tục ngay sau lỗi có thể làm dịch vụ đang quá tải càng quá tải. **Exponential backoff** tăng khoảng chờ sau mỗi lần thất bại:

\\[
d_n=min(d_{max},d_0\\times2^n)
\\]

Trong đó d0 là delay ban đầu, dmax là giới hạn và n là số lần retry đã thực hiện.

Nếu hàng nghìn client cùng lỗi tại một thời điểm, backoff thuần túy vẫn có thể khiến chúng retry đồng loạt. **Jitter** thêm ngẫu nhiên vào delay để phân tán các lần gọi:

\\[
sleep_n\\sim Uniform(0,d_n)
\\]

Đây là full jitter. Một số chính sách dùng equal jitter hoặc decorrelated jitter; cần chọn một chính sách nhất quán và quan sát tải thực tế.

### 8.1. Ví dụ lịch retry

Với delay ban đầu 200 ms, cap 5 giây:

| Lần retry | Delay tối đa trước jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 3.200 ms |
| 6 trở đi | 5.000 ms |

Thời gian thực tế của full jitter được chọn ngẫu nhiên trong khoảng từ 0 tới delay tối đa của lần đó. Nếu server trả Retry-After, client nên tôn trọng chỉ dẫn này, đồng thời vẫn áp dụng giới hạn deadline và chính sách tải của mình.

### 8.2. Không retry nhanh hơn deadline cho phép

Nếu caller có deadline còn 300 ms nhưng delay retry dự kiến là 2 giây, retry không còn giá trị. Hãy dừng và trả lỗi phù hợp. Retry phải nằm trong tổng deadline của request, không được tự tạo một chuỗi timeout mới vô hạn.

## 9. Retry budget, deadline và giới hạn số lần

Một chính sách retry cần giới hạn:

- số lần retry tối đa;
- tổng thời gian retry;
- deadline của request gốc;
- số request retry đồng thời;
- tỷ lệ retry so với request mới;
- số lần retry cho mỗi dependency hoặc tenant.

**Retry budget** giới hạn phần tải phát sinh do retry. Ví dụ nếu dịch vụ cho phép retry tối đa 10% số request mới trong một cửa sổ, khi budget cạn hệ thống có thể trả lỗi sớm hoặc đưa message vào hàng chờ retry có kiểm soát.

### 9.1. Retry amplification

Nếu API gateway, service và database client mỗi tầng cho phép 3 attempt tổng cộng, một request có thể tạo tới 27 lần gọi ở tầng sâu nhất trong trường hợp xấu. Đây là retry amplification.

Nên xác định một tầng chịu trách nhiệm retry cho mỗi loại lỗi, truyền deadline xuống các tầng dưới và tránh retry chồng lặp. Các tầng thấp vẫn có thể retry lỗi nội bộ rất hẹp, nhưng tổng attempt phải nằm trong một budget chung.

### 9.2. Circuit breaker

Khi dependency liên tục thất bại, circuit breaker có thể tạm ngừng gửi request, chuyển sang open state và thử lại sau thời gian chờ. Circuit breaker giảm tải cho dependency đang hỏng; nó không thay thế idempotency. Khi circuit đóng lại, các request được gửi tiếp vẫn cần retry policy an toàn.

## 10. Retry trong dataflow và message processing

Trong một đồ thị dataflow, retry có thể xảy ra ở nhiều cấp:

- source đọc lại message sau khi consumer chưa commit offset;
- operator thực hiện lại một task sau worker failure;
- async I/O operator gửi lại request tới service ngoài;
- sink ghi lại batch sau khi checkpoint chưa hoàn tất;
- runtime khôi phục từ checkpoint rồi replay dữ liệu sau điểm snapshot.

Một event có thể đi qua operator nhiều lần dù source chỉ phát một lần ban đầu. Vì vậy, side effect cần identity ổn định, thường lấy từ event ID, source partition + offset hoặc business command ID.

### 10.1. Retry một message hay retry cả batch?

Nếu một batch 1.000 record có một record lỗi, retry cả batch có thể lặp side effect của 999 record đã thành công. Có thể:

- thiết kế sink idempotent theo từng record;
- ghi batch theo transaction nếu sink hỗ trợ;
- tách record lỗi sang retry topic/dead-letter queue;
- lưu kết quả theo record ID để retry chỉ phần chưa hoàn tất.

### 10.2. Checkpoint và side effect ngoài hệ thống

Checkpoint chỉ phục hồi state/offset theo semantics runtime. Nếu operator gửi email rồi checkpoint chưa commit, khi replay operator có thể gửi email lần nữa. Cần outbox, idempotency key của nhà cung cấp hoặc một sink có transaction phối hợp với checkpoint.

Không được suy luận rằng task chạy đúng một lần đồng nghĩa side effect chỉ xảy ra một lần. Task có thể được chạy lại sau crash; điều quan trọng là hiệu lực bên ngoài có được bảo vệ hay không.

## 11. Optimistic concurrency và retry sau conflict

Idempotency key ngăn cùng một thao tác logic bị áp dụng nhiều lần. Nó không tự giải quyết hai thao tác khác nhau cùng cập nhật một bản ghi.

Ví dụ hai client cùng đọc số dư version 7. Client A cập nhật version 8; client B gửi thay đổi dựa trên version 7. Nếu B ghi đè mà không kiểm tra version, cập nhật của A có thể bị mất.

Với optimistic concurrency, lệnh ghi kèm version mong đợi:

```sql
UPDATE account
SET balance = :new_balance,
    version = version + 1
WHERE account_id = :id
  AND version = :expected_version;
```

Nếu số dòng cập nhật bằng 0, state đã thay đổi. Client cần đọc lại, kiểm tra invariant và tính lại thao tác dựa trên state mới. Không nên chỉ gửi lại nguyên giá trị cũ với version mới vì điều đó có thể ghi đè cập nhật hợp lệ.

### 11.1. Idempotency key và version giải quyết hai vấn đề khác nhau

| Cơ chế | Câu hỏi |
|---|---|
| Idempotency key | Đây có phải cùng một thao tác được gửi lại không? |
| Version/sequence | Thao tác này có dựa trên phiên bản state còn hiện hành không? |
| Transaction | Các thay đổi liên quan có được commit cùng nhau không? |
| Deduplication | Event/request này đã được áp dụng chưa? |

Một hệ thống thường cần kết hợp nhiều cơ chế thay vì chọn duy nhất một.

## 12. Java 17: API tạo đơn hàng idempotent

Ví dụ sau mô phỏng API tạo đơn hàng trong một tiến trình. Client gửi cùng idempotency key và cùng request nhiều lần sẽ nhận cùng response, không tạo đơn hàng mới. Dùng lại key với request khác sẽ bị từ chối.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class IdempotentOrderService {
    record CreateOrderRequest(String customerId, long amountCents) {}
    record CreateOrderResponse(String orderId, String status) {}
    record StoredResult(
            CreateOrderRequest request,
            CreateOrderResponse response) {}

    private final Map<String, StoredResult> idempotency = new HashMap<>();
    private final Map<String, CreateOrderRequest> orders = new HashMap<>();
    private long nextOrderNumber;

    public synchronized CreateOrderResponse create(
            String idempotencyKey,
            CreateOrderRequest request) {
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException("idempotency key is required");
        }
        Objects.requireNonNull(request, "request");
        if (request.customerId() == null || request.customerId().isBlank()
                || request.amountCents() <= 0) {
            throw new IllegalArgumentException("invalid order request");
        }

        StoredResult previous = idempotency.get(idempotencyKey);
        if (previous != null) {
            if (!previous.request().equals(request)) {
                throw new IllegalArgumentException(
                        "idempotency key reused with a different request");
            }
            return previous.response();
        }

        String orderId = "O-" + (++nextOrderNumber);
        CreateOrderResponse response =
                new CreateOrderResponse(orderId, "CREATED");

        // Hai map được cập nhật trong cùng critical section của ví dụ.
        orders.put(orderId, request);
        idempotency.put(idempotencyKey, new StoredResult(request, response));
        return response;
    }

    public synchronized int orderCount() {
        return orders.size();
    }

    public static void main(String[] args) {
        var service = new IdempotentOrderService();
        var request = new CreateOrderRequest("customer-7", 50_000);

        var first = service.create("checkout-abc", request);
        var retry = service.create("checkout-abc", request);

        System.out.println(first); // O-1, CREATED
        System.out.println(retry); // Cùng O-1, CREATED
        System.out.println(service.orderCount()); // 1

        try {
            service.create("checkout-abc",
                    new CreateOrderRequest("customer-7", 70_000));
        } catch (IllegalArgumentException conflict) {
            System.out.println(conflict.getMessage());
        }
    }
}
```

Lưu thành IdempotentOrderService.java, biên dịch và chạy bằng JDK 17:

```bash
javac IdempotentOrderService.java
java IdempotentOrderService
```

Ví dụ cho thấy ba thuộc tính: cùng key/cùng request trả lại response đã lưu; cùng key/khác request bị từ chối; số đơn hàng chỉ tăng một lần. synchronized làm thao tác nguyên tử trong một instance JVM. Đây chưa phải triển khai production: map mất dữ liệu khi process restart, không chia sẻ giữa nhiều replica và không thể commit cùng database ngoài. Production cần unique constraint, transaction bền vững và retention phù hợp.

## 13. Retry với CompletableFuture

CompletableFuture biểu diễn kết quả bất đồng bộ, nhưng bản thân nó không cung cấp chính sách retry hoàn chỉnh. Có thể tạo một stage mới cho mỗi attempt, dùng scheduler để trì hoãn lần tiếp theo và truyền cùng idempotency key tới dependency.

Ví dụ minh họa phần tính delay với full jitter:

```java
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelay {
    public static long fullJitterMillis(
            int retryNumber,
            long initialDelayMillis,
            long maxDelayMillis) {
        if (retryNumber < 0 || initialDelayMillis <= 0
                || maxDelayMillis <= 0) {
            throw new IllegalArgumentException("invalid retry configuration");
        }

        long cap = Math.min(initialDelayMillis, maxDelayMillis);
        for (int i = 0; i < retryNumber && cap < maxDelayMillis; i++) {
            cap = cap > maxDelayMillis / 2
                    ? maxDelayMillis
                    : Math.min(maxDelayMillis, cap * 2);
        }
        return ThreadLocalRandom.current().nextLong(cap);
    }
}
```

Hàm nhận retryNumber=0 cho lần retry đầu tiên và trả delay ngẫu nhiên từ 0 tới nhỏ hơn cap. Trong code gọi API thực tế, chỉ gọi hàm này khi lỗi được phân loại là retryable, còn deadline và retry budget cho phép. Không dùng Thread.sleep() trên event loop hoặc thread xử lý Reactive Streams; hãy dùng scheduler/timer bất đồng bộ.

Một retry stage cần giữ nguyên:

- idempotency key của thao tác logic;
- request body đã chuẩn hóa;
- deadline ban đầu;
- số attempt và retry budget;
- correlation/trace ID để quan sát toàn bộ chuỗi retry.

Không tạo key mới bên trong callback retry. Nếu tạo key mới, mỗi attempt sẽ trở thành một thao tác nghiệp vụ mới.

## 14. Dead-letter queue và reconciliation

Khi đã hết retry budget hoặc lỗi là permanent, message có thể được chuyển vào **dead-letter queue (DLQ)** hoặc hàng chờ xử lý thủ công. DLQ cần giữ payload, event ID, số attempt, lỗi cuối, timestamp và thông tin nguồn để điều tra.

DLQ không phải nơi xóa lỗi khỏi tầm nhìn. Cần:

- cảnh báo theo số lượng và tuổi message;
- quy trình sửa dữ liệu rồi replay có kiểm soát;
- giữ nguyên event ID hoặc mapping tới operation identity;
- đảm bảo replay dùng cùng idempotency key;
- ghi nhận ai/điều gì đã replay và kết quả ra sao.

Với thao tác có kết quả không xác định, **reconciliation** có thể an toàn hơn retry ngay. Ví dụ tra cứu payment theo merchant reference hoặc idempotency key để biết giao dịch đã thành công chưa. Chỉ tạo giao dịch mới nếu xác minh được giao dịch trước không tồn tại hoặc đã thất bại theo hợp đồng nhà cung cấp.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tạo idempotency key mới mỗi lần retry | Mỗi lần gọi trở thành thao tác mới | Sinh key một lần và giữ xuyên suốt retry |
| Ghi dedup sau side effect | Crash giữa hai bước gây tác động trùng | Transaction chung hoặc outbox/inbox |
| Check key rồi mới insert không có unique constraint | Hai request đồng thời cùng lọt qua | Unique constraint và xử lý conflict |
| Cùng key nhưng payload khác | Trả nhầm kết quả cho request khác | Lưu fingerprint và từ chối mismatch |
| TTL quá ngắn | Replay muộn tạo side effect lần nữa | Retention theo retry/replay horizon |
| Retry lỗi validation | Tăng tải nhưng lỗi không đổi | Phân loại permanent/transient |
| Retry không backoff | Retry storm làm dependency quá tải | Exponential backoff và jitter |
| Retry ở mọi tầng | Số lần gọi bị nhân lên | Một retry owner và deadline chung |
| Không giữ kết quả cũ | Retry nhận kết quả khác hoặc tạo tài nguyên khác | Lưu response/result theo key |
| Dùng idempotency thay optimistic lock | Mất cập nhật do hai lệnh khác nhau | Kết hợp version/conditional write |
| Tin checkpoint ngăn side effect trùng | Email/payment có thể lặp sau replay | Idempotent sink, outbox hoặc provider key |
| Retry batch nguyên khối | Record đã thành công bị thực hiện lại | Idempotency theo record hoặc transaction |

## 16. Kiểm thử retry safety

Một bộ kiểm thử nên bao gồm:

1. Gửi một request lần đầu và xác nhận side effect xảy ra đúng một lần.
2. Gửi lại cùng key/cùng payload và xác nhận response được trả lại.
3. Gửi cùng key với payload khác và xác nhận bị từ chối.
4. Gửi hai request đồng thời cùng key và xác nhận chỉ có một side effect.
5. Giả lập server commit thành công nhưng response bị mất; retry phải trả kết quả cũ.
6. Giả lập crash trước commit; retry phải có thể thực hiện thao tác.
7. Giả lập crash sau commit trước khi client nhận response.
8. Kiểm tra dedup record và business state cùng commit hoặc cùng rollback.
9. Giao cùng message nhiều lần qua broker và xác nhận consumer chỉ áp dụng một lần.
10. Kiểm tra event stale bị bỏ qua theo version.
11. Kiểm tra backoff, jitter, deadline và retry budget.
12. Kiểm tra lỗi permanent không bị retry.
13. Kiểm tra Retry-After và rate limit.
14. Kiểm tra DLQ, replay và reconciliation.
15. Kiểm tra retention khi replay sát giới hạn thời gian.

Một bài kiểm thử đặc biệt quan trọng là **crash window**: đặt điểm dừng giả lập ngay sau side effect nhưng trước khi ghi dedup, rồi chạy lại. Nếu hệ thống tạo side effect lần thứ hai, ranh giới transaction chưa đủ an toàn.

### 16.1. Metric nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| retry_attempts_total | Tổng số lần retry |
| retry_success_total | Số request thành công sau retry |
| retry_exhausted_total | Request hết retry budget |
| idempotency_replay_total | Số lần trả lại kết quả đã lưu |
| idempotency_conflict_total | Cùng key nhưng payload khác |
| duplicate_message_total | Message bị nhận diện là trùng |
| retry_delay_seconds | Phân bố thời gian chờ retry |
| dependency_error_rate | Tỷ lệ lỗi của dependency |
| dlq_depth / dlq_oldest_age | Quy mô và tuổi message trong DLQ |
| reconciliation_pending | Thao tác có kết quả chưa xác định cần đối soát |

Theo dõi retry rate cùng request rate. Nếu request rate không đổi nhưng retry rate tăng nhanh, dependency có thể đang suy giảm và retry đang khuếch đại tải.

## 17. Bài tập tự thực hành

**Bài 1 — Timeout sau commit.** API tạo payment đã commit thành công nhưng response bị mất. Client retry. Vì sao timeout không chứng minh payment chưa được tạo? Thiết kế cách để client nhận lại kết quả cũ.

**Bài 2 — Idempotency key.** Client tạo key mới cho mỗi attempt. Điều gì xảy ra khi server đã xử lý attempt đầu nhưng response bị mất? Sửa quy tắc tạo key.

**Bài 3 — Atomicity.** Server thực hiện chuyển tiền rồi mới ghi idempotency record. Nếu crash giữa hai bước, lần retry có thể gây hậu quả gì? Nêu giải pháp khi hai thay đổi nằm trong cùng database.

**Bài 4 — External side effect.** Ứng dụng cập nhật đơn hàng trong database rồi gọi broker publish event. Nếu database commit nhưng publish thất bại, làm sao bảo đảm event cuối cùng được phát? Nếu publish thành công nhưng dispatcher crash trước khi đánh dấu đã gửi, consumer cần làm gì?

**Bài 5 — Phân loại lỗi.** Với các lỗi validation 400, rate limit 429, service unavailable 503 và version conflict 409, lỗi nào có thể retry? Nêu điều kiện và hành động phù hợp.

**Bài 6 — Backoff.** Delay ban đầu 100 ms, cap 2.000 ms. Tính cap trước jitter cho năm lần retry đầu. Vì sao thêm jitter?

**Bài 7 — Retry amplification.** Gateway, service và database client mỗi tầng cho phép 3 attempt tổng cộng. Một request có thể tạo tối đa bao nhiêu attempt ở database nếu mỗi tầng retry lồng nhau? Nêu cách giảm amplification.

**Bài 8 — Idempotency và version.** Hai client khác nhau cùng cập nhật account từ version 7. Vì sao idempotency key không ngăn mất cập nhật? Cần thêm cơ chế nào?

**Bài 9 — Checkpoint replay.** Consumer gửi email rồi worker chết trước checkpoint. Khi restore, event được replay. Làm sao tránh gửi email trùng?

### Gợi ý đáp án

- **Bài 1:** Server có thể đã commit trước khi response bị mất. Client gửi lại cùng idempotency key; server tra record và trả lại response đã lưu.
- **Bài 2:** Key mới khiến mỗi attempt là một thao tác khác và có thể tạo nhiều payment. Sinh key một lần cho thao tác logic, lưu ở client và dùng lại cho mọi retry.
- **Bài 3:** Retry có thể chuyển tiền lần hai. Nếu cả business update và idempotency record cùng database, thực hiện chúng trong một transaction với unique constraint trên key.
- **Bài 4:** Ghi business update và outbox row trong cùng transaction; dispatcher retry publish. Vì publish có thể trùng, consumer dùng event ID và inbox dedup cùng transaction với business update.
- **Bài 5:** 400 validation thường permanent; 429 có thể retry sau Retry-After; 503 có thể retry với backoff nếu thao tác an toàn; 409 cần đọc lại state và quyết định có tính lại lệnh hay là conflict idempotency key.
- **Bài 6:** Cap lần lượt 100, 200, 400, 800 và 1.600 ms. Jitter phân tán client để tránh chúng retry đồng loạt sau một sự cố.
- **Bài 7:** Có thể tới 27 attempt ở tầng database nếu ba tầng lồng nhau và mỗi tầng cho ba attempt. Chỉ định một retry owner, truyền deadline/budget và giới hạn attempt tổng.
- **Bài 8:** Hai key khác nhau là hai thao tác riêng nên cả hai vẫn có thể ghi dựa trên version cũ. Dùng optimistic concurrency với conditional update theo version; client thua phải đọc lại và tính lại.
- **Bài 9:** Dùng provider idempotency key theo event ID, hoặc transactional outbox và consumer inbox; nếu nhà cung cấp không hỗ trợ, cần lưu trạng thái gửi và reconciliation, đồng thời chấp nhận giới hạn atomicity của side effect ngoài.

## 18. Tổng kết

Retry giúp phục hồi lỗi tạm thời nhưng không chứng minh lần gọi trước chưa tạo side effect. Với kết quả không xác định, caller phải dùng lại cùng idempotency key, còn server phải nhận diện request trùng, kiểm tra fingerprint và trả lại kết quả đã lưu. Dedup record cần được commit nguyên tử với thay đổi nghiệp vụ; nếu side effect nằm ngoài database, dùng idempotency của provider, transactional outbox/inbox, saga hoặc reconciliation.

Trong **DATAFLOW_PROGRAMMING**, task có thể chạy lại sau timeout, broker redelivery hoặc checkpoint restore. Vì vậy, identity của thao tác phải ổn định qua mọi attempt và replay. Chỉ retry lỗi tạm thời, dùng exponential backoff với jitter, deadline và retry budget, tránh retry lồng nhau và chuyển lỗi kéo dài sang DLQ hoặc quy trình đối soát. Idempotency, version checking và transaction giải quyết các vấn đề khác nhau; kết hợp đúng các cơ chế này mới giúp pipeline khôi phục mà không nhân đôi tác động nghiệp vụ.
