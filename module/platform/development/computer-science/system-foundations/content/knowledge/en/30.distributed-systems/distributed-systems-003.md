# Lỗi từng phần, thông điệp thất lạc và trạng thái kết quả chưa biết

Trong một hệ thống phân tán, một yêu cầu có thể đã đến máy chủ nhưng phản hồi bị mất trên đường về. Máy khách hết thời gian chờ và không biết thao tác đã được thực hiện hay chưa. Nếu gửi lại yêu cầu, máy chủ có thể thực hiện thao tác lần thứ hai; nếu không gửi lại, một thao tác chưa từng đến máy chủ có thể bị bỏ dở. Đây là tình huống **kết quả chưa biết** (unknown outcome), một hệ quả điển hình của lỗi từng phần trong hệ phân tán.

Hệ phân tán gồm nhiều tiến trình hoặc máy tính giao tiếp qua mạng. Mỗi thành phần có thể hoạt động, chậm, mất kết nối hoặc dừng độc lập với những thành phần khác. Vì không có một quan sát toàn cục tức thời, một tiến trình thường khó biết thành phần ở xa đã hỏng, đang xử lý chậm hay chỉ có phản hồi bị thất lạc. Bài học này tập trung vào cách nhận diện sự mơ hồ đó và thiết kế giao thức để xử lý an toàn.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, chủ đề này kết nối mạng, tiến trình, lưu trữ, đồng bộ và độ tin cậy. Ta sẽ phân tích vòng đời một yêu cầu, phân biệt mất request với mất response, hiểu giới hạn của timeout và retry, rồi xây dựng các kỹ thuật như idempotency key, deduplication, trạng thái thao tác bền vững và reconciliation để tránh thực hiện tác dụng phụ nhiều lần.

## 1. Lỗi từng phần trong hệ phân tán

Trên một máy tính đơn, nếu một tiến trình dừng, hệ điều hành có thể phát hiện tiến trình đã thoát. Trong hệ phân tán, một máy không thể trực tiếp quan sát trạng thái bên trong của máy khác. Nó chỉ thấy thông điệp đến, phản hồi, kết nối và thời gian chờ.

Một **lỗi từng phần (partial failure)** xảy ra khi một phần của hệ thống gặp sự cố nhưng những phần khác vẫn tiếp tục hoạt động. Ví dụ:

- Web server vẫn chạy nhưng không truy cập được cơ sở dữ liệu.
- Máy chủ xử lý thanh toán đã ghi nhận giao dịch nhưng phản hồi bị mất.
- Message broker nhận message nhưng consumer dừng trước khi gửi acknowledgment.
- Một replica bị phân vùng mạng, trong khi các replica khác vẫn trao đổi được.
- Dịch vụ DNS, storage hoặc mạng chậm khiến một số request vượt quá deadline, còn những request khác vẫn thành công.

Điểm khó là trạng thái của hệ thống không nhất thiết là “hoạt động” hoặc “hỏng” một cách đồng nhất. Một dịch vụ có thể tiếp nhận request nhưng không hoàn thành được; một node có thể hoàn thành thao tác nhưng không truyền được kết quả; một consumer có thể đã xử lý message nhưng chưa kịp xác nhận với broker.

### Các kiểu lỗi thường gặp

| Kiểu lỗi | Biểu hiện | Ví dụ |
|---|---|---|
| Crash failure | Tiến trình hoặc node dừng và không tiếp tục xử lý | Worker bị kill hoặc máy chủ mất nguồn |
| Omission failure | Một thông điệp hoặc thao tác gửi/nhận không xảy ra | Request không đến server hoặc response không đến client |
| Timing failure | Thành phần phản hồi muộn hơn giới hạn được xem là chấp nhận được | Dịch vụ phản hồi sau deadline của request |
| Network partition | Một nhóm node không thể trao đổi với nhóm khác | Hai vùng mạng bị cô lập tạm thời |
| Byzantine behavior | Thành phần có thể gửi dữ liệu tùy ý, mâu thuẫn hoặc sai lệch | Node bị xâm nhập hoặc lỗi phần mềm nghiêm trọng |

Phần lớn hệ thống dịch vụ thông thường tập trung xử lý crash, omission, timing và partition. Byzantine failure đòi hỏi mô hình tin cậy và thuật toán chuyên biệt hơn; không thể giải quyết chỉ bằng retry hay timeout.

## 2. Vì sao không thể kết luận trạng thái từ một timeout?

Giả sử máy khách gửi yêu cầu `POST /payments` để thanh toán 500.000 đồng. Máy chủ có thể xử lý theo trình tự:

1. Nhận request.
2. Kiểm tra thông tin và ghi giao dịch vào cơ sở dữ liệu.
3. Gửi response `200 OK` về máy khách.

Nếu response bị mất sau bước 2, máy khách chờ đến deadline rồi nhận timeout. Từ phía máy khách, tình huống này không thể phân biệt chắc chắn với trường hợp request chưa bao giờ đến máy chủ.

| Tình huống | Điều xảy ra ở server | Điều client quan sát |
|---|---|---|
| A. Request bị mất | Không nhận được request, không thực hiện thanh toán | Timeout |
| B. Server dừng trước khi commit | Nhận request nhưng chưa ghi giao dịch bền vững | Timeout hoặc connection reset |
| C. Response bị mất | Đã commit giao dịch thành công | Timeout |
| D. Server xử lý quá chậm | Đang xử lý hoặc đã hoàn thành sau deadline phía client | Timeout |

Ở cả bốn tình huống, client có thể chỉ nhìn thấy timeout. Do đó:

- Timeout chứng minh rằng client không nhận được kết quả trong thời gian chờ.
- Timeout không chứng minh server chưa nhận request.
- Timeout không chứng minh thao tác thất bại.
- Timeout cũng không chứng minh thao tác đã thành công.

Kết quả đúng về mặt thông tin là **chưa biết**. Đây không phải lỗi diễn đạt; nó phản ánh giới hạn quan sát của hệ thống phân tán.

### Failure detector chỉ có thể phỏng đoán

Một node không nhận được heartbeat từ node khác có thể kết luận node kia đáng nghi ngờ (suspected), nhưng không thể chỉ từ việc thiếu heartbeat mà chứng minh node kia đã chết. Node có thể đang dừng để garbage collection, quá tải CPU, bị mất gói hoặc bị phân vùng mạng.

Trong một mạng bất đồng bộ, độ trễ không có giới hạn trên đã biết. Một thông điệp đến muộn có thể trông giống một thông điệp bị mất. Vì vậy, timeout và heartbeat thường tạo ra **failure suspicion** (nghi ngờ lỗi), không phải bằng chứng tuyệt đối về crash.

Hệ thống thực tế vẫn cần timeout để tiếp tục hoạt động. Điều quan trọng là chọn timeout theo mục tiêu dịch vụ, dùng cơ chế phục hồi an toàn và không biến suy đoán “node không phản hồi” thành kết luận “thao tác chắc chắn chưa xảy ra”.

## 3. Mất request và mất response tạo ra hai rủi ro khác nhau

Một trao đổi request-response có ít nhất hai chiều truyền thông:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request: tạo thanh toán
    Note over S: Kiểm tra và commit giao dịch
    S--xC: Response: thanh toán thành công (bị mất)
    Note over C: Hết deadline, kết quả chưa biết
```

Nếu request bị mất trước khi đến server, thao tác chưa bắt đầu. Nếu response bị mất sau khi server commit, thao tác đã có hiệu lực nhưng client không biết. Hai trường hợp này có cùng biểu hiện timeout ở client nhưng cần cách xử lý khác nhau.

Rủi ro xuất hiện khi client retry:

1. Client gửi yêu cầu tạo đơn hàng.
2. Server tạo đơn hàng và commit vào database.
3. Response bị mất.
4. Client gửi lại yêu cầu vì nghĩ lần đầu thất bại.
5. Server tạo đơn hàng thứ hai nếu không nhận diện đây là cùng một thao tác logic.

Retry có thể tăng khả năng request đến được server, nhưng cũng có thể lặp lại tác dụng phụ. Đối với thao tác đọc không có tác dụng phụ, rủi ro thường thấp hơn. Đối với thanh toán, đặt vé, gửi email, tạo tài khoản hoặc trừ kho, lặp lại có thể gây thiệt hại.

## 4. Phân biệt trạng thái truyền thông và trạng thái nghiệp vụ

Một response HTTP, TCP ACK hay message acknowledgment chỉ cho biết một phần tiến trình giao tiếp. Nó không nhất thiết chứng minh toàn bộ nghiệp vụ đã hoàn thành.

Ví dụ:

- TCP ACK xác nhận dữ liệu đã được TCP phía nhận tiếp nhận theo cơ chế của TCP; nó không chứng minh ứng dụng đã ghi dữ liệu vào database.
- HTTP `202 Accepted` thường có nghĩa yêu cầu đã được chấp nhận để xử lý, không có nghĩa công việc bất đồng bộ đã hoàn tất.
- Message broker ACK thường cho broker biết consumer đã xác nhận message; ý nghĩa chính xác phụ thuộc broker và vị trí gửi ACK trong luồng xử lý.
- Database commit xác nhận transaction đã commit theo bảo đảm của database; nhưng client vẫn có thể mất response báo commit.

Nên phân biệt các lớp trạng thái:

1. **Transport state:** kết nối, gói tin, ACK, timeout hoặc reset.
2. **Request state:** request đã được nhận, xác thực và đưa vào hàng đợi hay chưa.
3. **Operation state:** nghiệp vụ đang chờ, đang chạy, thành công, thất bại hay cần đối soát.
4. **External side-effect state:** hệ thống bên ngoài như ngân hàng, nhà vận chuyển hoặc email provider đã thực hiện tác dụng phụ chưa.

Không nên suy ra trạng thái nghiệp vụ chỉ từ trạng thái transport. Một giao dịch có thể thành công trong database trong khi client nhận lỗi kết nối; ngược lại, một request có thể được chấp nhận nhưng tác vụ nền vẫn chưa chạy.

## 5. At-most-once, at-least-once và exactly-once

Các thuật ngữ này mô tả số lần một thông điệp hoặc thao tác được xử lý trong một mô hình giao nhận. Cần xác định rõ đang nói về việc giao message, gọi handler hay tạo hiệu ứng nghiệp vụ.

| Ngữ nghĩa | Cách đạt thường gặp | Đánh đổi |
|---|---|---|
| At-most-once | Không retry hoặc loại bỏ bản trùng | Không lặp thao tác, nhưng có thể mất thao tác nếu message thất lạc |
| At-least-once | Retry cho đến khi có xác nhận hoặc đạt giới hạn | Tăng khả năng xử lý, nhưng handler có thể nhận cùng message nhiều lần |
| Exactly-once effect | Nhận diện thao tác logic, lưu kết quả và tác dụng phụ theo cách có thể phục hồi an toàn | Cần định danh ổn định, lưu trạng thái bền vững và kiểm soát tính nguyên tử; phạm vi bảo đảm phải được xác định |

### At-most-once

Client gửi một lần và không gửi lại khi không nhận được phản hồi. Cách này tránh lặp do retry nhưng request có thể bị mất. Nếu thao tác quan trọng, người dùng có thể không biết nó đã xảy ra hay chưa và hệ thống không có cơ chế tự phục hồi.

### At-least-once

Client hoặc broker gửi lại khi chưa nhận ACK. Cách này hữu ích khi mất message là điều không thể chấp nhận, nhưng consumer phải chịu được việc nhận trùng. Một message có thể được giao nhiều lần nếu consumer đã xử lý xong nhưng ACK bị mất.

### Exactly-once

“Exactly-once delivery” trên một mạng không đáng tin cậy là tuyên bố dễ gây hiểu lầm. Sender không thể biết chắc receiver đã thực hiện tác dụng phụ nếu ACK bị mất; retry có thể tạo bản sao. Hệ thống có thể xây dựng **exactly-once effect trong một phạm vi xác định** bằng cách kết hợp định danh thao tác, deduplication bền vững, transaction và cơ chế phát lại kết quả.

Ví dụ, một API có thể bảo đảm cùng một idempotency key chỉ tạo tối đa một giao dịch trong phạm vi tài khoản và thời hạn lưu khóa. Đó là bảo đảm hiệu ứng nghiệp vụ trong phạm vi đã thiết kế, không phải lời hứa rằng mọi message chỉ đi qua mạng đúng một lần.

## 6. Idempotency: gửi lại cùng thao tác mà không lặp hiệu ứng

Một thao tác \(f\) được gọi là idempotent nếu áp dụng nhiều lần cho cùng đầu vào không làm thay đổi kết quả cuối so với áp dụng một lần:

\[
f(f(x)) = f(x)
\]

Ví dụ, đặt trạng thái đơn hàng thành `CANCELLED` có thể idempotent nếu lần gọi sau vẫn để trạng thái đó. Ngược lại, thao tác “trừ 100.000 đồng khỏi số dư” không idempotent: gọi hai lần sẽ trừ hai lần.

HTTP method thường có ngữ nghĩa được định nghĩa như sau:

- `GET`, `HEAD`, `PUT` và `DELETE` được định nghĩa là idempotent theo ngữ nghĩa HTTP.
- `POST` không được mặc định là idempotent.
- Một API có thể thiết kế `POST` idempotent bằng khóa idempotency hoặc định danh tài nguyên do client cung cấp.

Idempotency không có nghĩa mọi lần gọi đều trả cùng mã HTTP hoặc cùng header. Điều quan trọng là hiệu ứng được yêu cầu trên trạng thái nghiệp vụ không bị nhân đôi. Ví dụ, lần đầu tạo đơn trả `201 Created`, lần retry có thể trả lại kết quả đã lưu hoặc một response tương đương.

### Idempotency key cho API tạo thanh toán

Client tạo một định danh duy nhất cho một ý định nghiệp vụ và gửi lại cùng khóa khi retry:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-intent-7f31c9

{
  "order_id": "order-1842",
  "amount": 500000,
  "currency": "VND"
}
```

Server lưu khóa cùng thông tin request và kết quả. Khi nhận lại cùng khóa:

- Nếu request đã hoàn thành, server trả kết quả đã lưu.
- Nếu request đang xử lý, server có thể trả trạng thái `IN_PROGRESS` hoặc thông tin để client tra cứu sau.
- Nếu khóa được dùng lại với payload khác, server từ chối để tránh nhập nhằng.
- Nếu khóa chưa từng được thấy, server tạo một operation record và bắt đầu xử lý.

Khóa nên được tạo theo ý định nghiệp vụ, không tạo khóa mới cho mỗi lần retry. Nếu mỗi lần retry dùng khóa khác, server không thể nhận diện chúng là cùng một thao tác.

### Phạm vi của idempotency key

Thiết kế cần xác định:

- Khóa duy nhất trong phạm vi nào: người dùng, tài khoản merchant, endpoint hay toàn hệ thống.
- Khóa được lưu bao lâu; thời hạn quá ngắn có thể cho phép retry muộn tạo tác dụng phụ mới.
- Cách chuẩn hóa và so sánh payload; cùng key nhưng payload khác phải được xử lý rõ ràng.
- Kết quả nào được lưu: response cuối, operation ID, mã lỗi nghiệp vụ hay trạng thái đang xử lý.
- Hai request đồng thời cùng key được tuần tự hóa hoặc bảo vệ bằng unique constraint ra sao.

Không nên chỉ kiểm tra khóa trong bộ nhớ của một instance. Nếu request retry đến instance khác hoặc server khởi động lại, bộ nhớ cục bộ không đủ để ngăn trùng. Trạng thái dedup cần được lưu trong một kho bền vững dùng chung hoặc được phân vùng nhất quán theo khóa.

## 7. Deduplication và cửa sổ chống xử lý trùng

Deduplication là quá trình nhận diện một message hoặc operation đã được xử lý trước đó. Một message thường mang ID ổn định:

```json
{
  "message_id": "msg-82a1",
  "operation_id": "payment-7f31c9",
  "type": "PaymentRequested",
  "payload": {
    "order_id": "order-1842",
    "amount": 500000,
    "currency": "VND"
  }
}
```

Consumer lưu `message_id` hoặc `operation_id` đã xử lý. Khi nhận lại cùng ID, consumer không lặp hiệu ứng và có thể ACK message sau khi xác nhận trạng thái đã được ghi bền vững.

Một bảng inbox đơn giản có thể gồm:

| Trường | Vai trò |
|---|---|
| `consumer_name` | Phân biệt consumer hoặc loại handler |
| `message_id` | Định danh message ổn định |
| `received_at` | Thời điểm nhận |
| `processed_at` | Thời điểm hoàn tất xử lý |
| `result_ref` | Tham chiếu đến kết quả nghiệp vụ |

Đặt unique constraint trên `(consumer_name, message_id)` để hai worker đồng thời không cùng ghi nhận một message là mới. Việc ghi inbox record và cập nhật dữ liệu nghiệp vụ nên nằm trong cùng database transaction nếu chúng thuộc cùng một database.

### Vì sao chỉ ghi ID đã xử lý là chưa đủ?

Giả sử consumer thực hiện:

1. Ghi số dư mới vào database.
2. Ghi `message_id` vào bảng dedup.
3. Commit transaction.
4. ACK message cho broker.

Nếu bước 1 và bước 2 không nằm trong cùng transaction, có thể xảy ra crash giữa hai bước:

- Hiệu ứng đã ghi nhưng ID chưa ghi: message được giao lại và hiệu ứng bị lặp.
- ID đã ghi nhưng hiệu ứng chưa ghi: lần giao lại bị bỏ qua dù nghiệp vụ chưa xảy ra.

Vì vậy, dedup record và hiệu ứng nghiệp vụ cần được commit nguyên tử trong cùng transaction khi có thể. Nếu hiệu ứng nằm ở hệ thống bên ngoài, cần thêm idempotency key phía bên ngoài, outbox/inbox hoặc quy trình đối soát; một bảng dedup cục bộ không thể tự tạo transaction nguyên tử xuyên nhiều hệ thống độc lập.

## 8. Lưu trạng thái thao tác bền vững

Một API có thể trả về `operation_id` để client tra cứu trạng thái sau khi request ban đầu bị timeout hoặc được chấp nhận xử lý bất đồng bộ.

Ví dụ một bản ghi operation:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `operation_id` | `payment-7f31c9` | Định danh thao tác logic |
| `idempotency_key` | `pay-intent-7f31c9` | Nhận diện retry của client |
| `request_hash` | SHA-256 của payload chuẩn hóa | Phát hiện key bị dùng với nội dung khác |
| `status` | `IN_PROGRESS` | Trạng thái hiện tại |
| `result` | ID giao dịch hoặc kết quả | Lưu kết quả đã hoàn tất |
| `created_at`, `updated_at` | Timestamp | Theo dõi vòng đời |
| `version` | Số nguyên tăng dần | Kiểm soát cập nhật cạnh tranh |

Trạng thái có thể được mô hình hóa:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> FAILED
    IN_PROGRESS --> UNKNOWN
    UNKNOWN --> SUCCEEDED
    UNKNOWN --> FAILED
    UNKNOWN --> RECONCILING
    RECONCILING --> SUCCEEDED
    RECONCILING --> FAILED
    RECONCILING --> UNKNOWN
```

Ý nghĩa các trạng thái:

- `ACCEPTED`: server đã ghi nhận yêu cầu nhưng công việc chưa bắt đầu hoặc đang chờ worker.
- `IN_PROGRESS`: một worker đang xử lý.
- `SUCCEEDED`: hiệu ứng nghiệp vụ đã được xác nhận và kết quả đã lưu.
- `FAILED`: thao tác thất bại với kết quả xác định; cần phân biệt lỗi có thể retry với lỗi không thể retry.
- `UNKNOWN`: hệ thống chưa thể xác định hiệu ứng ở một thành phần phụ thuộc.
- `RECONCILING`: đang kiểm tra hoặc đối chiếu trạng thái để giải quyết kết quả chưa biết.

Không phải hệ thống nào cũng cần tất cả trạng thái. Nhưng hệ thống xử lý thanh toán, đặt chỗ hoặc gửi lệnh tới dịch vụ ngoài nên biểu diễn rõ trường hợp chưa thể kết luận, thay vì gộp nó vào `FAILED`.

### API tra cứu trạng thái

Một thiết kế có thể cung cấp:

```http
GET /operations/payment-7f31c9
```

Response đang xử lý:

```json
{
  "operation_id": "payment-7f31c9",
  "status": "IN_PROGRESS",
  "retry_after_seconds": 2
}
```

Response thành công:

```json
{
  "operation_id": "payment-7f31c9",
  "status": "SUCCEEDED",
  "result": {
    "payment_id": "txn-93421",
    "amount": 500000,
    "currency": "VND"
  }
}
```

Client dùng cùng `operation_id` để tra cứu sau timeout. API tra cứu phải đọc trạng thái từ nguồn có tính nhất quán phù hợp với bảo đảm mà hệ thống cam kết; nếu đọc từ replica trễ, client có thể tạm thời thấy trạng thái cũ.

## 9. Retry có kiểm soát

Retry hữu ích khi lỗi có thể tạm thời, nhưng retry không phải phản xạ đúng cho mọi lỗi. Trước khi retry, cần xem loại thao tác, mã lỗi, trạng thái operation và khả năng idempotent.

### Phân loại lỗi trước khi retry

| Loại kết quả | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Lỗi xác thực/ủy quyền | `401`, `403` | Sửa thông tin hoặc quyền; không retry lặp vô hạn |
| Lỗi đầu vào | `400`, validation error | Sửa request; retry cùng dữ liệu thường không giúp ích |
| Tài nguyên không tồn tại | `404` | Xác minh URL hoặc tài nguyên; xử lý theo ngữ nghĩa API |
| Xung đột nghiệp vụ | `409` | Đọc trạng thái và quyết định thao tác tiếp theo |
| Quá tải hoặc giới hạn tốc độ | `429`, `503` | Có thể retry theo `Retry-After` và chính sách backoff |
| Timeout/connection reset | Không nhận được kết quả cuối | Trạng thái chưa biết; tra cứu operation hoặc retry với cùng idempotency key |
| Lỗi nghiệp vụ cuối cùng | Tài khoản bị khóa, thanh toán bị từ chối | Ghi nhận thất bại; không retry tự động nếu điều kiện chưa đổi |

Mã HTTP chỉ là một tín hiệu. Một số API có thể trả lỗi sau khi tác dụng phụ đã xảy ra; client cần dựa vào hợp đồng API và operation state.

### Exponential backoff và jitter

Retry liên tục có thể làm dịch vụ đang quá tải càng quá tải. Exponential backoff tăng khoảng chờ theo số lần thử:

\[
delay_k = \min(delay_{max}, delay_{base}\times 2^k)
\]

Thêm jitter ngẫu nhiên giúp các client không đồng loạt retry cùng thời điểm:

\[
wait_k = random(0, delay_k)
\]

Ví dụ, với `delay_base = 200 ms` và `delay_max = 5 s`, khoảng chờ trần lần lượt là 200 ms, 400 ms, 800 ms, 1,6 s, 3,2 s rồi tối đa 5 s. Jitter làm thời điểm thực tế phân tán trong khoảng đó.

Retry cần có giới hạn: số lần thử, deadline tổng, ngân sách retry và chính sách hủy. Một client có thể dùng retry budget theo tỷ lệ request để tránh retry chiếm hết năng lực hệ thống. Nếu server trả `Retry-After`, client nên tuân thủ trong giới hạn deadline và chính sách dịch vụ.

### Tránh retry ở nhiều tầng cùng lúc

Nếu browser, API gateway, service A và service B đều tự retry ba lần, một request có thể tạo ra số lần gọi downstream lớn hơn nhiều lần. Hãy xác định tầng nào sở hữu retry, giới hạn tổng số lần thử và truyền deadline/correlation ID qua các lời gọi. Không retry một thao tác không idempotent nếu chưa có cơ chế nhận diện trùng.

## 10. Deadline, timeout và cancellation

Timeout là thời gian chờ tối đa cho một thao tác hoặc một bước. Deadline là thời điểm cuối cùng mà toàn bộ yêu cầu còn được phép hoàn thành. Một request có nhiều lời gọi downstream cần chia sẻ ngân sách thời gian.

Ví dụ, deadline tổng là 2 giây:

- Xác thực và đọc cache: 100 ms.
- Gọi dịch vụ tồn kho: tối đa 500 ms.
- Gọi dịch vụ thanh toán: tối đa 1.000 ms.
- Ghi kết quả và trả response: phần thời gian còn lại.

Nếu mỗi tầng tự đặt timeout 2 giây, request có thể kéo dài nhiều giây qua chuỗi lời gọi. Truyền deadline hoặc remaining timeout giúp tầng dưới biết thời gian còn lại và tránh tiếp tục công việc đã không còn hữu ích.

Hủy request ở client cũng không đảm bảo server đã dừng xử lý. Client có thể đóng socket hoặc gửi cancellation signal, nhưng server có thể đã commit transaction trước khi nhận cancellation. Do đó, cancellation không đảo ngược tác dụng phụ đã xảy ra; muốn hoàn tác cần một thao tác bù nghiệp vụ rõ ràng.

## 11. Mẫu xử lý an toàn cho API có tác dụng phụ

Một luồng thiết kế thường dùng:

1. Client tạo idempotency key một lần cho ý định nghiệp vụ.
2. Client gửi request cùng key và payload.
3. Server mở transaction, kiểm tra hoặc tạo operation record với unique key.
4. Nếu key đã tồn tại với payload tương đương và đã hoàn tất, server trả kết quả đã lưu.
5. Nếu key đang xử lý, server trả operation ID và trạng thái hiện tại.
6. Nếu key mới, server ghi nhận operation và công việc cần xử lý một cách bền vững.
7. Worker thực hiện tác dụng phụ bằng cùng operation ID/key nếu hệ thống đích hỗ trợ idempotency.
8. Server lưu kết quả cuối cùng và chỉ sau khi trạng thái được ghi bền vững mới trả kết quả/ACK phù hợp.
9. Nếu phản hồi bị mất, client tra cứu bằng operation ID hoặc gửi lại cùng key.

Ví dụ pseudocode phía server:

```text
handle(request, idempotency_key):
    request_hash = hash(canonicalize(request.body))

    begin transaction
      operation = insert operation_if_absent(
          key = idempotency_key,
          request_hash = request_hash,
          status = ACCEPTED
      )

      if operation.was_created == false:
          operation = load existing operation by key
          if operation.request_hash != request_hash:
              rollback
              return 409 KEY_REUSED_WITH_DIFFERENT_REQUEST
          rollback
          return stored status or result

      insert outbox event for operation.id
    commit

    return 202 with operation.id
```

Đây là pseudocode để thể hiện ý tưởng, không phải cú pháp SQL hay transaction hoàn chỉnh. Nhánh key đã tồn tại chỉ trả trạng thái/kết quả hiện có và không tạo thêm công việc; nhánh key mới ghi outbox event trong cùng transaction với operation. Khi triển khai thật, cần xử lý xung đột insert đồng thời, quyền sở hữu worker, lease/lock hết hạn, retry của job, trạng thái trung gian và cách publisher chuyển outbox event sang broker. Transactional outbox là một mẫu phổ biến để ghi dữ liệu nghiệp vụ và sự kiện cần phát trong cùng transaction database.

### Transactional outbox và inbox

Nếu service A cập nhật database rồi gửi message sang broker, hai thao tác này không tự động nguyên tử:

- Database commit thành công nhưng publish message thất bại: hệ thống có dữ liệu nhưng không có sự kiện.
- Publish thành công nhưng database rollback: consumer nhận sự kiện cho thay đổi chưa tồn tại.

Transactional outbox giải quyết bằng cách ghi thay đổi nghiệp vụ và một outbox record trong cùng database transaction. Một publisher đọc outbox và gửi message; nếu publish lặp, consumer dùng inbox/dedup để loại hiệu ứng trùng. Publisher đánh dấu record đã gửi sau khi nhận xác nhận theo hợp đồng broker.

```mermaid
flowchart TD
    A["Service A nhận command"] --> B["DB transaction"]
    B --> C["Ghi dữ liệu nghiệp vụ"]
    B --> D["Ghi outbox event"]
    C --> E["Commit cùng transaction"]
    D --> E
    E --> F["Outbox publisher gửi message"]
    F --> G["Broker"]
    G --> H["Consumer nhận message"]
    H --> I["Inbox/dedup + cập nhật nghiệp vụ trong transaction"]
    I --> J["ACK broker"]
```

Outbox không biến mạng thành exactly-once delivery. Publisher có thể gửi lại sau khi mất ACK; consumer vẫn cần idempotency/dedup. Mục tiêu là bảo đảm sự kiện không bị tách rời khỏi transaction dữ liệu nguồn và tác dụng phụ ở consumer có thể phục hồi an toàn.

## 12. Đối soát khi kết quả vẫn chưa biết

Không phải mọi hệ thống đích đều hỗ trợ idempotency key hoặc truy vấn trạng thái. Khi một thao tác ngoài hệ thống có kết quả chưa rõ, hệ thống gọi cần giữ operation ở trạng thái `UNKNOWN` và thực hiện reconciliation (đối soát).

Ví dụ quy trình thanh toán:

1. Service thanh toán gửi lệnh tới cổng thanh toán với merchant reference ổn định.
2. Kết nối timeout trước khi nhận response.
3. Service đánh dấu operation `UNKNOWN`, lưu request ID, merchant reference, thời điểm và dữ liệu cần tra cứu.
4. Service gọi API tra cứu giao dịch của cổng thanh toán hoặc nhận webhook có chữ ký.
5. Nếu tìm thấy giao dịch thành công, cập nhật `SUCCEEDED`.
6. Nếu cổng xác nhận từ chối hoặc không tồn tại theo hợp đồng nhất quán của nó, cập nhật trạng thái phù hợp.
7. Nếu vẫn không thể xác định, tiếp tục đối soát theo lịch và giữ trạng thái chưa biết; không tự động tạo một giao dịch mới bằng định danh khác.

Reconciliation có thể dùng:

- API tra cứu trạng thái bằng operation ID hoặc merchant reference.
- Webhook/sự kiện bất đồng bộ từ hệ thống ngoài.
- Báo cáo giao dịch hoặc đối chiếu cuối ngày.
- Kiểm tra database, ledger hoặc log có định danh tương quan.
- Quy trình can thiệp thủ công khi dữ liệu không đủ để tự kết luận.

Đối soát phải có quy tắc xử lý sự kiện đến trễ và sai thứ tự. Một webhook `SUCCEEDED` có thể đến sau response timeout; một sự kiện cũ không được ghi đè trạng thái mới hơn. Có thể dùng version, sequence number, timestamp đáng tin cậy theo hợp đồng, hoặc quy tắc chuyển trạng thái chỉ cho phép tiến về trạng thái hợp lệ.

## 13. Saga và thao tác bù

Một nghiệp vụ có thể gồm nhiều dịch vụ và không thể đặt trong một transaction ACID duy nhất. Ví dụ đặt hàng gồm giữ tồn kho, thanh toán, tạo vận đơn và gửi thông báo. Nếu một bước sau thất bại, hệ thống cần xác định cách bù các bước đã thành công.

Saga chia nghiệp vụ thành các bước cục bộ có commit riêng. Mỗi bước có thể có một hành động bù (compensating action):

| Bước | Tác dụng chính | Hành động bù ví dụ |
|---|---|---|
| Giữ hàng | Đánh dấu một lượng hàng được dành cho đơn | Giải phóng lượng hàng đã giữ |
| Thanh toán | Ghi nhận hoặc thu tiền | Hoàn tiền hoặc void giao dịch theo trạng thái thực tế |
| Tạo vận đơn | Tạo yêu cầu giao hàng | Hủy vận đơn nếu nhà vận chuyển cho phép |
| Gửi thông báo | Gửi email/SMS | Thường không thể thu hồi; có thể gửi thông báo đính chính |

Hành động bù không phải rollback vật lý như database transaction. Ví dụ, hoàn tiền tạo một giao dịch mới để bù giao dịch thu tiền; nó không xóa lịch sử thanh toán. Bù có thể thất bại hoặc bị timeout, nên bản thân nó cũng cần idempotency, trạng thái và reconciliation.

Saga không bảo đảm mọi bước được hoàn tác tức thì. Hệ thống cần thể hiện trạng thái trung gian, retry có kiểm soát và xử lý thủ công khi không thể tự động bù.

## 14. Quan sát và vận hành lỗi từng phần

Khi điều tra một thao tác có kết quả chưa biết, log riêng lẻ của một máy thường không đủ. Cần một định danh xuyên suốt để liên kết request ở client, gateway, service, worker, broker và hệ thống ngoài.

Những trường quan sát hữu ích:

- `request_id` hoặc `correlation_id`: nối các log thuộc cùng một luồng request.
- `operation_id`: định danh nghiệp vụ ổn định qua các lần retry.
- `idempotency_key` hoặc hash của khóa: hỗ trợ điều tra retry và dedup; tránh ghi dữ liệu nhạy cảm không cần thiết.
- `message_id`: định danh message qua broker và consumer.
- `attempt`: số lần thử hoặc lần giao message.
- `status` và `status_version`: trạng thái hiện tại và phiên bản cập nhật.
- `deadline`, `elapsed_ms`, `timeout_stage`: giúp xác định timeout ở tầng nào.
- `dependency` và `remote_reference`: xác định dịch vụ ngoài hoặc mã giao dịch đối tác.

Metric cần theo dõi gồm tỷ lệ timeout, số retry, retry amplification, số operation `UNKNOWN`, tuổi của operation chưa kết thúc, độ trễ hàng đợi, số message redelivery, số lỗi dedup và thời gian reconciliation. Cảnh báo nên tập trung vào mức độ ảnh hưởng nghiệp vụ, không chỉ số lượng exception.

Một số câu hỏi khi xử lý sự cố:

1. Client đã gửi request với operation ID hoặc idempotency key nào?
2. Server có ghi nhận operation bền vững không?
3. Có transaction nào đã commit không?
4. Message có được publish và consumer có xử lý chưa?
5. ACK bị mất hay handler thực sự thất bại?
6. Hệ thống ngoài có remote reference để tra cứu không?
7. Trạng thái nào được xác nhận và trạng thái nào vẫn chỉ là suy đoán?

## 15. Checklist thiết kế xử lý kết quả chưa biết

Trước khi phát hành một API hoặc consumer có tác dụng phụ, hãy kiểm tra:

- [ ] Mỗi ý định nghiệp vụ có định danh ổn định xuyên suốt retry không?
- [ ] API có định nghĩa rõ idempotency key, phạm vi duy nhất và thời hạn lưu không?
- [ ] Cùng một key với payload khác có bị từ chối không?
- [ ] Hai request đồng thời cùng key có thể tạo hai tác dụng phụ không?
- [ ] Operation state và kết quả có được lưu bền vững không?
- [ ] Dedup record và thay đổi nghiệp vụ có được commit nguyên tử khi cùng database không?
- [ ] Consumer có chịu được message redelivery không?
- [ ] ACK chỉ được gửi sau khi hiệu ứng cần bảo vệ đã được ghi bền vững không?
- [ ] Retry có backoff, jitter, giới hạn lần thử, deadline và ngân sách không?
- [ ] Client có thể tra cứu operation sau timeout không?
- [ ] Tác dụng phụ ở dịch vụ ngoài có idempotency key hoặc API reconciliation không?
- [ ] Trạng thái `UNKNOWN` có quy trình đối soát và xử lý thủ công không?
- [ ] Log và metric có liên kết request, operation, message và remote reference không?

## 16. Kết nối với mạng, lưu trữ và độ tin cậy

Lỗi từng phần xuất phát từ việc các tiến trình độc lập giao tiếp qua mạng và lưu trạng thái ở nhiều nơi. Mạng có thể mất request hoặc response; tiến trình có thể dừng giữa hai bước; database có thể commit nhưng client không nhận được kết quả; broker có thể giao lại message sau khi ACK bị mất. Không một timeout đơn lẻ nào cho phép suy ra chắc chắn toàn bộ trạng thái nghiệp vụ.

Thiết kế đáng tin cậy cần phân biệt điều đã biết và điều chưa biết. Định danh thao tác ổn định giúp nhận diện retry; idempotency và dedup hạn chế tác dụng phụ trùng; transaction bảo vệ cập nhật cục bộ; outbox/inbox nối database với message broker; operation state và reconciliation giải quyết những kết quả chưa rõ ở hệ thống ngoài. Retry và timeout hỗ trợ tiến triển, nhưng chỉ an toàn khi gắn với hợp đồng trạng thái và cơ chế chống lặp.

Khi một request timeout, câu hỏi quan trọng không phải chỉ là “có nên gửi lại không”, mà là **đây có phải cùng một ý định nghiệp vụ, hiệu ứng đã xảy ra ở đâu, và bằng chứng nào có thể xác nhận trạng thái đó**. Cách đặt câu hỏi này giúp hệ phân tán phục hồi sau mất kết nối mà vẫn bảo vệ tính đúng đắn của dữ liệu và tác vụ.
