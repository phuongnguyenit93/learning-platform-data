# Tính an toàn, tính lũy đẳng và ý nghĩa của việc gửi lại yêu cầu

Trong một hệ thống mạng, client gửi yêu cầu đến server nhưng không phải lúc nào cũng nhận được phản hồi. Kết nối có thể bị ngắt, gói tin có thể bị mất, server có thể xử lý xong nhưng phản hồi không đến được client, hoặc gateway có thể hết thời gian chờ trước khi backend hoàn tất. Khi đó, client đứng trước một câu hỏi khó: yêu cầu đã được thực hiện hay chưa?

Nếu client gửi lại yêu cầu, hệ thống có thể hoạt động bình thường, nhưng cũng có thể tạo ra tác dụng phụ hai lần. Một yêu cầu đọc dữ liệu thường có thể gửi lại an toàn; một yêu cầu thanh toán hoặc tạo đơn hàng thì cần cơ chế bảo vệ khỏi việc xử lý trùng. Vì vậy, thiết kế giao thức ứng dụng cần hiểu rõ **tính an toàn (safe semantics)**, **tính lũy đẳng (idempotency)** và **ngữ nghĩa của retry**.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối kiến thức mạng và giao thức ứng dụng với độ tin cậy của hệ thống. Bài học này giải thích cách HTTP định nghĩa safe và idempotent method, vì sao timeout tạo ra kết quả không chắc chắn, và cách API sử dụng idempotency key, lưu dấu yêu cầu và chính sách retry để hạn chế tác dụng phụ trùng lặp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phương thức HTTP an toàn với phương thức HTTP lũy đẳng.
- Giải thích vì sao một yêu cầu có thể đã được xử lý dù client không nhận được phản hồi.
- Phân biệt gửi lại yêu cầu, xử lý ít nhất một lần, xử lý nhiều lần và hiệu ứng nghiệp vụ lũy đẳng.
- Thiết kế API có idempotency key để chống tạo tác dụng phụ trùng lặp.
- Chọn thời điểm retry dựa trên loại lỗi, phương thức, thời hạn và mức độ chắc chắn của kết quả.
- Áp dụng exponential backoff, jitter, retry budget và Retry-After.
- Nhận diện retry storm, duplicate request và các lỗi đồng thời khi nhiều bản yêu cầu đến cùng lúc.
- Xây dựng quy trình kiểm thử tính lũy đẳng và khả năng phục hồi của API.

## 1. Vấn đề cốt lõi: gửi yêu cầu và nhận phản hồi là hai việc khác nhau

Một trao đổi HTTP đơn giản có thể được mô tả như sau:

~~~text
Client                         Server
  |                               |
  | -------- Request ----------> |
  |                               | Xử lý nghiệp vụ
  | <------- Response ---------- |
  |                               |
~~~

Trong thực tế, phản hồi có thể bị mất sau khi server đã hoàn tất xử lý:

~~~text
Client                         Server
  |                               |
  | -------- Request ----------> |
  |                               | Ghi đơn hàng thành công
  |                               | Commit transaction
  |          X Response bị mất    |
  |                               |
  | Timeout                       |
  |                               |
  | -------- Retry ------------> |
  |                               | Có thể tạo đơn lần thứ hai
~~~

Client chỉ biết rằng nó không nhận được phản hồi trong thời hạn chờ. Nó không thể suy ra chắc chắn rằng server chưa nhận yêu cầu hoặc chưa thực hiện tác vụ.

Có ba tình huống thường gặp:

1. **Yêu cầu chưa đến server:** kết nối thất bại trước khi server nhận hoặc xử lý yêu cầu.
2. **Server chưa hoàn tất:** yêu cầu đã đến, nhưng server đang xử lý hoặc bị dừng giữa chừng.
3. **Server đã hoàn tất nhưng phản hồi bị mất:** tác dụng phụ đã xảy ra, nhưng client không biết kết quả.

Tình huống thứ ba đặc biệt nguy hiểm với thao tác tạo dữ liệu, thanh toán, gửi email hoặc đặt chỗ. Nếu client gửi lại mà server không có cơ chế nhận diện yêu cầu trùng, tác dụng phụ có thể lặp lại.

Đây là lý do retry không chỉ là một thao tác mạng. Nó là một quyết định về ngữ nghĩa nghiệp vụ.

## 2. Phương thức HTTP an toàn (safe method)

Theo ngữ nghĩa HTTP, một phương thức được gọi là **an toàn** khi client không yêu cầu server thực hiện thay đổi trạng thái nghiệp vụ thông qua yêu cầu đó. Client chỉ yêu cầu đọc hoặc quan sát thông tin.

Các phương thức HTTP được định nghĩa là safe gồm:

- **GET:** lấy biểu diễn của tài nguyên.
- **HEAD:** lấy metadata tương tự GET nhưng không yêu cầu phần thân phản hồi.
- **OPTIONS:** hỏi các tùy chọn hoặc khả năng giao tiếp của tài nguyên/server.
- **TRACE:** chẩn đoán đường đi của yêu cầu; thường bị vô hiệu hóa vì lý do bảo mật.

Safe không có nghĩa là server tuyệt đối không ghi bất cứ thứ gì. Server vẫn có thể ghi access log, cập nhật bộ đếm, đo telemetry hoặc lưu thông tin vận hành. Điều quan trọng là client không yêu cầu thay đổi trạng thái nghiệp vụ của tài nguyên.

Ví dụ, GET một trang sản phẩm có thể làm tăng bộ đếm lượt xem ở phía server. Việc ghi nhận lượt xem là tác dụng phụ phụ trợ; ý nghĩa được yêu cầu của GET vẫn là truy xuất thông tin sản phẩm.

Ngược lại, không nên thiết kế một endpoint GET để xóa tài khoản hoặc trừ tiền chỉ vì thao tác gọi URL thuận tiện. Trình duyệt, proxy, crawler, prefetcher hoặc cache có thể tự động gửi GET. Nếu GET gây thay đổi nghiệp vụ, các thành phần này có thể vô tình kích hoạt hành động ngoài ý muốn.

### 2.1. Ví dụ endpoint an toàn

~~~http
GET /products/482 HTTP/1.1
Host: shop.example
Accept: application/json
~~~

Yêu cầu trên truy xuất thông tin sản phẩm. Gửi lại GET khi phản hồi bị mất thường không tạo thêm tác dụng phụ nghiệp vụ.

### 2.2. Safe không đồng nghĩa với idempotent

Một phương thức safe cũng là idempotent theo ngữ nghĩa HTTP, nhưng hai khái niệm trả lời hai câu hỏi khác nhau:

- Safe: yêu cầu có chủ đích thay đổi trạng thái nghiệp vụ hay không?
- Idempotent: thực hiện một lần hay lặp lại nhiều lần có cùng hiệu ứng dự kiến lên trạng thái server hay không?

Một yêu cầu đọc thường vừa safe vừa idempotent. Tuy nhiên, một thao tác xóa bằng DELETE không safe vì nó yêu cầu thay đổi trạng thái, nhưng lại idempotent theo ngữ nghĩa HTTP.

## 3. Tính lũy đẳng (idempotency)

Một thao tác là **lũy đẳng** nếu thực hiện một lần hoặc lặp lại nhiều lần đều tạo ra cùng hiệu ứng dự kiến trên trạng thái hệ thống.

Có thể mô tả bằng hàm trạng thái \(f\):

\[
f(f(S)) = f(S)
\]

Trong đó \(S\) là trạng thái ban đầu của hệ thống. Sau lần thực hiện đầu tiên, áp dụng thao tác đó lần nữa không làm thay đổi thêm hiệu ứng dự kiến.

### 3.1. Ví dụ thao tác lũy đẳng

**Đặt trạng thái tài khoản thành khóa:**

~~~http
PUT /accounts/73/status HTTP/1.1
Content-Type: application/json

{"status":"locked"}
~~~

Sau yêu cầu đầu tiên, tài khoản có trạng thái locked. Gửi lại cùng yêu cầu vẫn giữ tài khoản ở trạng thái locked; hiệu ứng dự kiến không thay đổi thêm.

**Xóa một tài nguyên:**

~~~http
DELETE /documents/91 HTTP/1.1
~~~

Lần đầu có thể xóa tài liệu. Lần tiếp theo tài liệu đã không còn, nên trạng thái cuối cùng vẫn là tài liệu không tồn tại. Server có thể trả mã phản hồi khác nhau giữa hai lần gọi, nhưng hiệu ứng dự kiến trên trạng thái tài nguyên vẫn lũy đẳng.

### 3.2. Ví dụ thao tác không lũy đẳng

**Tăng số lượng:**

~~~http
POST /counters/weekly/increment HTTP/1.1
Content-Type: application/json

{"amount":1}
~~~

Nếu yêu cầu được xử lý hai lần, bộ đếm tăng hai đơn vị. Hiệu ứng khác với việc chỉ xử lý một lần.

**Tạo giao dịch thanh toán mới:**

~~~http
POST /payments HTTP/1.1
Content-Type: application/json

{"order_id":"ORD-2048","amount":500000}
~~~

Nếu mỗi lần gọi đều tạo một payment mới, retry có thể tạo hai giao dịch cho cùng đơn hàng.

### 3.3. Lũy đẳng không yêu cầu phản hồi giống hệt nhau

Tính lũy đẳng nói về hiệu ứng dự kiến trên trạng thái server, không bắt buộc mọi lần gọi trả cùng mã HTTP hoặc cùng phần thân phản hồi.

Ví dụ:

- DELETE lần đầu trả 204 No Content vì tài nguyên vừa được xóa.
- DELETE lần sau trả 404 Not Found vì tài nguyên đã không còn.

Hai phản hồi khác nhau, nhưng trạng thái cuối cùng vẫn giống nhau: tài nguyên không tồn tại.

Tương tự, một yêu cầu PUT có thể trả 201 Created ở lần đầu và 200 OK hoặc 204 No Content ở lần sau tùy cách triển khai. Điều cần đánh giá là trạng thái nghiệp vụ cuối cùng và hiệu ứng được yêu cầu.

### 3.4. Lũy đẳng trong nghiệp vụ có phạm vi rõ ràng

Một API có thể lũy đẳng ở trạng thái tài nguyên chính nhưng vẫn tạo các sự kiện phụ như log, audit event hoặc thông báo. Khi thiết kế, cần chỉ rõ phần nào thuộc hiệu ứng nghiệp vụ được bảo vệ và phần nào là telemetry hoặc sự kiện phụ.

Nếu mỗi lần retry đều gửi thêm email, trừ phí hoặc phát hành hóa đơn mới thì toàn bộ thao tác nghiệp vụ chưa thực sự lũy đẳng, dù bản ghi chính có thể không đổi.

## 4. Safe và idempotent trong các phương thức HTTP

Ngữ nghĩa chuẩn của HTTP phân loại các phương thức như sau:

| Phương thức | Safe | Idempotent | Ý nghĩa thường gặp |
|---|---|---|---|
| GET | Có | Có | Đọc tài nguyên |
| HEAD | Có | Có | Đọc metadata |
| OPTIONS | Có | Có | Hỏi khả năng giao tiếp |
| TRACE | Có | Có | Chẩn đoán yêu cầu |
| PUT | Không | Có | Tạo hoặc thay thế trạng thái tài nguyên theo biểu diễn gửi lên |
| DELETE | Không | Có | Xóa tài nguyên |
| POST | Không | Không mặc định | Xử lý nội dung hoặc thực hiện hành động |
| PATCH | Không | Không mặc định | Áp dụng thay đổi một phần |

Một số lưu ý:

- PUT được thiết kế để thay thế hoặc tạo trạng thái tài nguyên tại URI đích. Gửi lại cùng biểu diễn có thể giữ nguyên trạng thái cuối cùng.
- DELETE là idempotent dù lần xóa sau có thể trả 404.
- POST thường dùng để tạo tài nguyên hoặc thực hiện hành động, nên không mặc định lũy đẳng.
- PATCH có thể lũy đẳng hoặc không tùy nội dung patch và cách server thực hiện. Gán trường status thành locked có thể lũy đẳng; thao tác tăng số dư thêm 100 thì không.

Không nên suy luận chỉ từ tên phương thức. Cần kiểm tra hợp đồng API cụ thể, vì server có thể triển khai sai ngữ nghĩa HTTP hoặc endpoint có tác dụng phụ ngoài dự kiến.

## 5. Vì sao timeout tạo ra kết quả không chắc chắn?

Timeout là giới hạn thời gian chờ của một thành phần. Nó không phải bằng chứng rằng server đã hủy xử lý hoặc rollback transaction.

Giả sử client gửi yêu cầu tạo đơn hàng. Server ghi đơn hàng vào database rồi gửi phản hồi. Nếu kết nối bị ngắt sau commit nhưng trước khi phản hồi đến client, client thấy timeout trong khi đơn hàng đã tồn tại.

~~~text
Client                  API Server                 Database
  |                         |                          |
  | POST /orders            |                          |
  |------------------------>|                          |
  |                         | INSERT order             |
  |                         |------------------------->|
  |                         | COMMIT                   |
  |                         |<-------------------------|
  |      Response mất       |                          |
  |< - - - X - - - - - - - |                          |
  |                         |                          |
  | Timeout                 |                          |
  |                         |                          |
  | Không biết kết quả      |                          |
~~~

Client không thể phân biệt chắc chắn giữa:

- Yêu cầu chưa đến server.
- Server đang xử lý.
- Server đã commit nhưng phản hồi bị mất.

Một số hệ thống có thể hỗ trợ truy vấn trạng thái theo request ID hoặc operation ID để client kiểm tra kết quả. Nếu không có cơ chế này, retry một thao tác không lũy đẳng có thể gây tác dụng phụ trùng.

### 5.1. Timeout ở nhiều tầng

Một yêu cầu có thể đi qua client, load balancer, API gateway, service, queue và database. Mỗi tầng có timeout riêng. Ví dụ:

- Client chờ tối đa 10 giây.
- Gateway chờ backend tối đa 8 giây.
- Backend tiếp tục xử lý một tác vụ mất 12 giây.
- Client nhận timeout nhưng backend có thể vẫn chạy hoặc đã commit.

Việc gateway trả 504 Gateway Timeout không khẳng định backend chưa thực hiện tác vụ. Tương tự, client đóng kết nối không tự động đảm bảo server hủy công việc.

Thiết kế cần quy định timeout, cancellation và trạng thái tác vụ ở từng tầng. Với tác vụ dài, nên trả operation ID để client truy vấn tiến độ thay vì giữ một kết nối HTTP quá lâu.

## 6. Retry và các bảo đảm giao nhận

Retry là việc gửi lại yêu cầu sau khi gặp lỗi hoặc không nhận được phản hồi trong thời hạn. Cần phân biệt số lần gửi với số lần tác dụng nghiệp vụ được thực hiện.

### 6.1. At-most-once

Mô hình at-most-once cố gắng bảo đảm một thao tác được thực hiện không quá một lần. Nếu yêu cầu hoặc phản hồi bị mất, client có thể không biết thao tác đã xảy ra hay chưa; hệ thống có thể bỏ lỡ tác vụ.

At-most-once tránh xử lý trùng nhưng có thể không hoàn thành yêu cầu.

### 6.2. At-least-once

Mô hình at-least-once tiếp tục gửi hoặc giao lại cho đến khi nhận được xác nhận theo chính sách. Tác vụ có cơ hội được thực hiện, nhưng có thể được thực hiện nhiều lần nếu hệ thống không nhận diện bản trùng.

Queue có thể giao lại message khi consumer xử lý xong nhưng acknowledgement bị mất. Consumer cần có cơ chế deduplication hoặc thao tác lũy đẳng.

### 6.3. Exactly-once và giới hạn thực tế

Cụm từ **exactly-once** thường được dùng để mô tả một hiệu ứng nghiệp vụ chỉ xảy ra một lần dù thông điệp có thể được gửi lại. Trong hệ thống phân tán, việc bảo đảm điều này xuyên suốt client, mạng, service, database và hệ thống ngoài là rất khó.

Một hệ thống thường triển khai bằng cách kết hợp:

- Gửi lại ít nhất một lần.
- Nhận diện yêu cầu trùng bằng ID ổn định.
- Ghi nhận ID và kết quả một cách bền vững.
- Thực hiện thay đổi nghiệp vụ và ghi nhận chống trùng trong cùng transaction khi có thể.
- Thiết kế hệ thống ngoài hỗ trợ idempotency hoặc reconciliation.

Nhờ vậy, hệ thống có thể đạt **hiệu ứng nghiệp vụ một lần** trong một phạm vi được xác định. Điều này không có nghĩa mạng chỉ truyền một message hoặc server chỉ nhận một request.

Cần nói rõ phạm vi exactly-once: trong một database, trong một consumer, trong một transaction hay xuyên nhiều dịch vụ. Nếu một phần tác dụng phụ nằm ngoài transaction, chẳng hạn gọi cổng thanh toán hoặc gửi email, vẫn cần giao thức bổ sung.

## 7. Idempotency key: chống tác dụng phụ trùng lặp

Với thao tác POST không lũy đẳng theo mặc định, API có thể cung cấp cơ chế **idempotency key**. Client tạo một khóa duy nhất cho một ý định nghiệp vụ và gửi cùng khóa đó trong mọi lần retry của cùng thao tác.

Ví dụ:

~~~http
POST /payments HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Idempotency-Key: 2f0c3b2e-7d81-4d51-9d91-8b3f0a4a72c1

{
  "order_id": "ORD-2048",
  "amount": 500000,
  "currency": "VND"
}
~~~

Nếu client timeout, nó gửi lại cùng yêu cầu với cùng Idempotency-Key. Server tra cứu khóa:

- Nếu khóa chưa tồn tại, server xử lý yêu cầu và lưu kết quả gắn với khóa.
- Nếu khóa đã hoàn tất với cùng nội dung yêu cầu, server trả lại kết quả đã lưu.
- Nếu khóa đã được dùng với nội dung khác, server từ chối theo hợp đồng API.
- Nếu yêu cầu đang được xử lý, server có thể trả trạng thái đang xử lý hoặc hướng dẫn client truy vấn lại.

Điểm quan trọng: client phải tái sử dụng cùng khóa cho cùng một ý định nghiệp vụ. Nếu tạo khóa mới mỗi lần retry, server sẽ xem đó là yêu cầu mới và có thể tạo giao dịch trùng.

### 7.1. Tạo khóa và phạm vi khóa

Khóa thường được tạo ở client bằng UUID ngẫu nhiên hoặc một mã định danh đủ duy nhất. Server nên xác định phạm vi khóa, ví dụ kết hợp:

- Tài khoản hoặc tenant.
- API operation hoặc endpoint.
- Idempotency key.
- Có thể thêm phiên bản hoặc loại nghiệp vụ.

Không nên chỉ dựa vào một chuỗi khóa toàn cục mà bỏ qua danh tính người gọi. Hai khách hàng khác nhau có thể vô tình tạo cùng giá trị khóa; phạm vi tenant giúp tránh xung đột không mong muốn.

Idempotency key không phải mật khẩu và không thay thế xác thực hoặc phân quyền. Server vẫn phải kiểm tra người gọi có quyền thực hiện và truy vấn kết quả.

### 7.2. Lưu fingerprint của yêu cầu

Server thường lưu fingerprint hoặc hash của nội dung yêu cầu cùng khóa. Khi nhận lại khóa:

- Cùng khóa, cùng nội dung: trả kết quả đã lưu hoặc trạng thái đang xử lý.
- Cùng khóa, nội dung khác: trả lỗi xung đột theo hợp đồng.

Ví dụ, một khách hàng gửi khóa K cho khoản thanh toán 500.000 VND, sau đó dùng lại K cho 700.000 VND. Server không được âm thầm xem đó là cùng thao tác; cần từ chối vì nội dung khác.

Fingerprint có thể bao gồm các trường nghiệp vụ có ý nghĩa, phiên bản API và danh tính người gọi. Không nên băm toàn bộ HTTP request một cách máy móc nếu có các trường không ổn định như header tracing hoặc thứ tự trường JSON không có ý nghĩa.

### 7.3. Lưu trạng thái và kết quả

Một bảng idempotency có thể có các trường:

| Trường | Ý nghĩa |
|---|---|
| scope | Phạm vi người dùng, tenant hoặc thao tác |
| key | Idempotency key |
| request_hash | Fingerprint của yêu cầu |
| status | IN_PROGRESS, COMPLETED hoặc trạng thái lỗi được định nghĩa |
| response_code | Mã phản hồi đã ghi nhận |
| response_body | Kết quả có thể phát lại |
| resource_id | ID tài nguyên hoặc giao dịch đã tạo |
| created_at | Thời điểm tạo bản ghi |
| expires_at | Thời điểm hết hạn theo chính sách |

Server cần xác định chính xác những kết quả nào được lưu và phát lại. Ví dụ, lỗi validation xảy ra trước khi có tác dụng phụ có thể không cần giữ khóa lâu như một giao dịch đã commit. Hợp đồng phải nhất quán để client biết có thể gửi lại hay cần tạo ý định mới.

### 7.4. Xử lý đồng thời cùng một khóa

Hai request có cùng idempotency key có thể đến server gần như đồng thời. Nếu cả hai cùng kiểm tra “chưa tồn tại” rồi cùng tạo thanh toán, cơ chế chống trùng thất bại.

Server cần thao tác nguyên tử để giành quyền xử lý khóa, ví dụ:

- Unique constraint trên cặp scope và key.
- Insert-if-absent hoặc transaction có khóa phù hợp.
- Chuyển trạng thái IN_PROGRESS một cách nguyên tử.
- Request thứ hai đọc trạng thái hiện tại và chờ, trả kết quả đang xử lý hoặc phát lại kết quả đã hoàn tất.

Một thiết kế minh họa:

~~~text
BEGIN TRANSACTION
  Thử tạo bản ghi (scope, key, request_hash, IN_PROGRESS)
  Nếu khóa đã tồn tại:
      So sánh request_hash
      Nếu khác: trả lỗi xung đột
      Nếu COMPLETED: trả kết quả đã lưu
      Nếu IN_PROGRESS: trả trạng thái đang xử lý
  Nếu tạo mới thành công:
      Thực hiện thay đổi nghiệp vụ
      Lưu resource_id và kết quả
      Đổi trạng thái thành COMPLETED
COMMIT
~~~

Nếu thay đổi nghiệp vụ và bản ghi idempotency cùng nằm trong một database transaction, server có thể commit cả hai hoặc rollback cả hai. Nếu tác dụng phụ diễn ra ở hệ thống bên ngoài, cần thêm cơ chế điều phối để tránh trường hợp bên ngoài đã thực hiện nhưng transaction nội bộ thất bại.

### 7.5. Thời hạn lưu idempotency key

Không nên xóa khóa quá sớm. Nếu client retry sau khi khóa hết hạn, server có thể xem yêu cầu cũ là yêu cầu mới và tạo tác dụng phụ lần nữa.

Thời gian lưu giữ cần dựa trên:

- Thời gian client có thể retry.
- Thời gian queue hoặc gateway có thể giao lại.
- Thời gian người dùng có thể gửi lại thao tác.
- Quy định nghiệp vụ và yêu cầu kiểm toán.
- Khả năng truy vấn trạng thái giao dịch về sau.

Với giao dịch tài chính, có thể cần lưu dấu nghiệp vụ lâu hơn thời hạn idempotency key kỹ thuật. Idempotency record không nhất thiết là nguồn dữ liệu duy nhất để tra cứu lịch sử.

## 8. Thiết kế chính sách retry

Không nên retry mọi lỗi hoặc retry liên tục. Một chính sách retry cần xác định lỗi nào có thể tạm thời, thao tác nào có thể gửi lại và còn bao nhiêu thời gian trong deadline của yêu cầu.

### 8.1. Phân loại lỗi

| Tình huống | Ý nghĩa có thể có | Cách xử lý thường gặp |
|---|---|---|
| Lỗi DNS hoặc kết nối trước khi gửi | Server có thể chưa nhận request | Có thể retry có giới hạn |
| Connection reset sau khi gửi | Kết quả xử lý có thể chưa rõ | Chỉ retry nếu thao tác lũy đẳng hoặc có idempotency |
| Timeout | Server có thể vẫn xử lý hoặc đã commit | Xem là kết quả không chắc chắn |
| 408 Request Timeout | Server không nhận đủ request trong thời hạn | Có thể retry theo hợp đồng và deadline |
| 429 Too Many Requests | Bị giới hạn tốc độ | Tôn trọng Retry-After và giảm tốc |
| 500 Internal Server Error | Lỗi server; tác dụng phụ có thể đã xảy ra | Chỉ retry khi an toàn theo hợp đồng |
| 502 Bad Gateway | Gateway nhận phản hồi không hợp lệ từ upstream | Có thể là lỗi tạm thời; xét tính lũy đẳng |
| 503 Service Unavailable | Server tạm thời không sẵn sàng | Tôn trọng Retry-After nếu có |
| 504 Gateway Timeout | Gateway không nhận phản hồi kịp | Backend có thể đã thực hiện; cần bảo vệ chống trùng |
| 400 Bad Request | Request không hợp lệ | Sửa request, không retry nguyên trạng |
| 401 Unauthorized | Thiếu hoặc hết hạn thông tin xác thực | Làm mới xác thực theo quy trình rồi đánh giá lại |
| 403 Forbidden | Không có quyền | Không retry lặp lại nếu quyền chưa đổi |
| 404 Not Found | Không tìm thấy tài nguyên | Xử lý theo nghiệp vụ, không retry mù quáng |
| 409 Conflict | Xung đột trạng thái hoặc phiên bản | Đọc trạng thái và giải quyết xung đột |
| 501/505 | Tính năng hoặc phiên bản không được hỗ trợ | Thường không retry |

Mã HTTP chỉ là một phần thông tin. Cần xét header, body, loại thao tác, tầng phát sinh lỗi và hợp đồng của API. Ví dụ 500 có thể xảy ra trước hoặc sau commit; client không thể giả định mọi 500 đều có nghĩa chưa có tác dụng phụ.

### 8.2. Exponential backoff

Nếu nhiều client retry cùng lúc, server đang quá tải có thể càng quá tải. **Exponential backoff** tăng thời gian chờ giữa các lần thử:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Trong đó:

- \(d_0\): thời gian chờ ban đầu.
- \(n\): số lần retry đã thực hiện.
- \(d_{\max}\): giới hạn thời gian chờ.

Ví dụ với \(d_0 = 0.5\) giây và \(d_{\max} = 8\) giây:

| Lần thử lại | Thời gian chờ cơ sở |
|---:|---:|
| 1 | 0,5 giây |
| 2 | 1 giây |
| 3 | 2 giây |
| 4 | 4 giây |
| 5 | 8 giây |
| 6 | 8 giây |

Giới hạn tối đa ngăn thời gian chờ tăng vô hạn. Trong thực tế, client còn phải tính deadline tổng thể và số lần retry tối đa.

### 8.3. Jitter

Nếu mọi client dùng cùng lịch backoff, chúng có thể thức dậy và retry cùng lúc. **Jitter** thêm ngẫu nhiên vào thời gian chờ để phân tán tải.

Một dạng full jitter:

\[
d_n = \operatorname{random}(0,\min(d_{\max},d_0 \times 2^n))
\]

Ví dụ, nếu thời gian chờ cơ sở là 4 giây, client chọn ngẫu nhiên khoảng từ 0 đến 4 giây. Các client sẽ không đồng loạt gửi lại ở cùng một thời điểm.

### 8.4. Retry-After

Server có thể gửi header Retry-After để cho client biết thời điểm hoặc khoảng thời gian nên thử lại, thường gặp với 429 và 503.

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

Client nên tôn trọng chỉ dẫn này trong giới hạn deadline và chính sách của mình. Nếu giá trị quá dài so với thời hạn nghiệp vụ, client có thể dừng retry và chuyển tác vụ sang hàng đợi hoặc báo trạng thái chờ.

### 8.5. Giới hạn số lần thử và deadline

Một chính sách retry nên có:

- Số lần retry tối đa.
- Deadline tổng thể.
- Timeout cho từng lần thử.
- Backoff và jitter.
- Danh sách lỗi có thể retry.
- Điều kiện dừng khi người dùng hủy hoặc tác vụ hết hạn.
- Cách ghi nhận trạng thái chưa xác định để đối soát.

Không nên để mỗi tầng tự retry nhiều lần mà không có ngân sách chung. Ví dụ, client retry 3 lần, gateway retry 3 lần và service retry 3 lần có thể tạo ra tới 27 lần gọi backend cho một ý định ban đầu.

### 8.6. Retry budget và circuit breaker

**Retry budget** giới hạn phần lưu lượng được phép dùng cho retry trong một khoảng thời gian. Khi hệ thống suy giảm, budget ngăn retry chiếm phần lớn năng lực xử lý.

**Circuit breaker** tạm ngừng gửi yêu cầu đến một dịch vụ đang lỗi liên tục. Sau một khoảng chờ, nó cho phép một số yêu cầu thăm dò để xem dịch vụ đã phục hồi chưa.

Hai cơ chế này bổ trợ backoff. Backoff điều chỉnh thời điểm retry; retry budget giới hạn tổng lượng retry; circuit breaker giảm áp lực lên dependency đang lỗi.

## 9. Retry ở client, gateway, service và message queue

Một hệ thống phân tán có thể retry ở nhiều lớp. Nếu không có hợp đồng chung, một thao tác có thể bị nhân số lần thực hiện.

### 9.1. Client retry

Client thường retry khi lỗi mạng, timeout hoặc phản hồi cho biết dịch vụ tạm thời không sẵn sàng. Client cần giữ cùng idempotency key cho cùng một ý định nghiệp vụ.

Không nên tạo key mới mỗi lần timeout. Cũng không nên retry vô hạn khi người dùng đã hủy thao tác hoặc deadline đã hết.

### 9.2. Gateway retry

Gateway có thể retry backend khi gặp lỗi kết nối hoặc lỗi tạm thời. Tuy nhiên, gateway thường không hiểu đầy đủ ý nghĩa nghiệp vụ của request. Cấu hình retry cần dựa trên phương thức, endpoint và khả năng idempotency đã được API công bố.

Một gateway retry POST thanh toán mà không có idempotency key có thể gây thanh toán trùng.

### 9.3. Service retry dependency

Một service có thể retry khi gọi database, cache, queue hoặc API bên ngoài. Cần tránh retry lồng nhau với client và gateway. Các lần retry nội bộ cũng phải tôn trọng transaction, deadline và trạng thái tác dụng phụ.

### 9.4. Message queue và consumer

Message broker có thể giao lại message nếu consumer không xác nhận kịp hoặc bị dừng. Consumer nên lưu message ID hoặc business event ID đã xử lý và thực hiện thao tác nghiệp vụ lũy đẳng.

Một mẫu phổ biến là **inbox pattern**:

1. Consumer nhận message.
2. Trong một transaction, kiểm tra message ID đã được xử lý chưa.
3. Nếu chưa, ghi message ID và thay đổi nghiệp vụ.
4. Commit transaction.
5. Acknowledge message sau khi kết quả đã bền vững.

Nếu message được giao lại, consumer phát hiện ID đã tồn tại và không thực hiện lại tác dụng phụ.

### 9.5. Transactional outbox

Khi service vừa cập nhật database vừa cần phát sự kiện, có thể xảy ra tình huống database commit thành công nhưng gửi message thất bại, hoặc gửi message thành công nhưng transaction database rollback.

**Transactional outbox** ghi thay đổi nghiệp vụ và bản ghi sự kiện cần gửi trong cùng một transaction database. Một tiến trình riêng đọc outbox và gửi sự kiện; phía nhận dùng deduplication để xử lý message lặp.

Outbox không làm cho mạng chỉ gửi một lần. Nó giúp tránh mất liên kết giữa thay đổi dữ liệu và sự kiện, còn inbox hoặc idempotent consumer xử lý giao nhận lặp.

## 10. Các tình huống cần quyết định cẩn thận

### 10.1. Tạo đơn hàng sau timeout

Client gửi POST tạo đơn hàng nhưng timeout. Nếu API hỗ trợ idempotency key, client gửi lại cùng key. Server phát lại ID đơn hàng đã tạo nếu lần đầu đã commit.

Nếu không có key, client nên truy vấn theo mã yêu cầu nghiệp vụ hoặc trạng thái đơn hàng trước khi tạo một yêu cầu mới. Gửi POST mới ngay lập tức có thể tạo đơn trùng.

### 10.2. Thanh toán qua nhà cung cấp bên ngoài

Service nội bộ gọi cổng thanh toán. Cổng thanh toán có thể đã thu tiền nhưng phản hồi bị mất. Service không nên gọi charge lần nữa với một ID mới.

Cần dùng khóa idempotency mà nhà cung cấp hỗ trợ, lưu payment operation ID và có quy trình truy vấn hoặc đối soát trạng thái. Nếu nhà cung cấp không hỗ trợ idempotency, phải thiết kế reconciliation dựa trên mã giao dịch và báo cáo của họ.

### 10.3. Gửi email hoặc tin nhắn

Gửi email là tác dụng phụ khó đảo ngược. Nếu server gửi email xong nhưng mất acknowledgement, retry có thể gửi email trùng.

Có thể dùng notification ID duy nhất, bảng deduplication hoặc nhà cung cấp hỗ trợ idempotency. Tuy nhiên, nếu nhà cung cấp không có hợp đồng chống trùng, vẫn cần chấp nhận hoặc xử lý khả năng gửi lặp.

### 10.4. Cập nhật trạng thái tài nguyên

Đặt trạng thái đơn hàng thành shipped là thao tác có thể lũy đẳng nếu API biểu diễn trạng thái đích. Nhưng phát hành thêm một lần lệnh “ship next package” có thể tạo tác dụng phụ mới. Nên thiết kế API thể hiện trạng thái mong muốn hoặc dùng operation ID để nhận diện hành động.

## 11. Kiểm thử tính lũy đẳng và retry

Một API chỉ nên được xem là có khả năng chống retry sau khi đã kiểm thử cả trường hợp tuần tự, đồng thời và lỗi giữa chừng.

### 11.1. Kiểm thử cùng yêu cầu nhiều lần

Gửi cùng một yêu cầu với cùng idempotency key nhiều lần:

- Số tài nguyên hoặc giao dịch được tạo phải là một.
- Các lần gọi lại phải trả kết quả nhất quán theo hợp đồng.
- Trạng thái nghiệp vụ không bị thay đổi thêm.
- Log và audit có thể ghi nhiều lần gọi, nhưng không được tạo thêm tác dụng phụ nghiệp vụ ngoài dự kiến.

### 11.2. Kiểm thử cùng key nhưng khác nội dung

Gửi cùng idempotency key nhưng thay đổi amount, order ID hoặc trường quan trọng. Server phải phát hiện xung đột và từ chối theo hợp đồng, thay vì áp dụng kết quả cũ cho nội dung mới.

### 11.3. Kiểm thử request đồng thời

Gửi nhiều request cùng key gần như đồng thời. Kiểm tra rằng:

- Chỉ một request giành quyền thực hiện tác dụng phụ.
- Các request còn lại nhận trạng thái đang xử lý hoặc kết quả đã lưu.
- Không có hai bản ghi nghiệp vụ trùng.
- Unique constraint và transaction hoạt động đúng dưới tải.

### 11.4. Kiểm thử mất phản hồi sau commit

Giả lập server commit thay đổi database rồi làm mất phản hồi trước khi client nhận được. Client retry cùng key. Kết quả cần là phát lại kết quả đã commit, không tạo tác dụng phụ lần thứ hai.

Đây là một trong những kiểm thử quan trọng nhất vì nó mô phỏng đúng tình huống không chắc chắn của timeout.

### 11.5. Kiểm thử hết hạn khóa và phục hồi server

Kiểm tra hành vi khi:

- Idempotency key đã hết hạn.
- Server khởi động lại khi request đang IN_PROGRESS.
- Database mất kết nối giữa transaction.
- Worker chết sau khi gọi hệ thống ngoài nhưng trước khi lưu kết quả.
- Client retry sau thời gian dài.
- Hai node API cùng nhận một key.

Cần có chính sách phục hồi trạng thái IN_PROGRESS, timeout xử lý và đối soát tác dụng phụ. Không nên để bản ghi IN_PROGRESS tồn tại vô hạn mà không có cách xác định công việc đã hoàn tất hay cần tiếp tục.

## 12. Thiết kế hợp đồng API rõ ràng

Tài liệu API cần mô tả cho client biết cách gửi lại yêu cầu và cách tra cứu kết quả.

Với endpoint có tác dụng phụ, hợp đồng nên nêu:

- Phương thức HTTP và ngữ nghĩa safe/idempotent.
- Có hỗ trợ Idempotency-Key hay không.
- Phạm vi và thời gian lưu khóa.
- Hành vi khi cùng key nhưng payload khác.
- Hành vi khi request trùng đang xử lý.
- Các mã lỗi có thể retry.
- Ý nghĩa của timeout và cách truy vấn trạng thái.
- Cách xử lý Retry-After.
- Deadline và giới hạn tốc độ.
- Những tác dụng phụ nào được bảo vệ khỏi trùng lặp.

Ví dụ hợp đồng cho endpoint tạo thanh toán:

~~~http
POST /payments
Idempotency-Key: <unique-operation-key>
~~~

Quy tắc:

1. Client tạo một key cho mỗi ý định thanh toán.
2. Mọi lần retry của ý định đó dùng lại cùng key và cùng payload.
3. Server lưu key, fingerprint, payment ID và kết quả.
4. Cùng key, cùng payload trả lại kết quả đã ghi nhận.
5. Cùng key, payload khác trả lỗi xung đột.
6. Request đang xử lý trả trạng thái theo quy định, không tạo thanh toán thứ hai.
7. Client có thể truy vấn trạng thái bằng payment ID hoặc operation ID.
8. Thời gian lưu key được công bố rõ ràng.

Một API có hợp đồng rõ ràng giúp client, gateway và service phối hợp mà không phải tự suy đoán liệu retry có an toàn hay không.

## 13. Các nguyên tắc thực hành

- Dùng GET/HEAD cho thao tác đọc và giữ chúng safe theo ngữ nghĩa HTTP.
- Dùng PUT khi client biểu đạt trạng thái tài nguyên mong muốn; dùng DELETE cho yêu cầu xóa có ngữ nghĩa idempotent.
- Không giả định POST hoặc PATCH tự động lũy đẳng.
- Với thao tác tạo tài nguyên hoặc tác dụng phụ không lũy đẳng, cung cấp idempotency key hoặc mã thao tác ổn định.
- Giữ nguyên key và payload khi retry cùng một ý định.
- Ghi nhận key và kết quả một cách bền vững, xử lý request đồng thời bằng ràng buộc nguyên tử.
- Dùng exponential backoff và jitter, giới hạn số lần retry và deadline.
- Tôn trọng Retry-After và giới hạn tốc độ của server.
- Tránh retry lồng nhau không có ngân sách chung.
- Dùng inbox/outbox hoặc reconciliation khi tác dụng phụ trải qua nhiều dịch vụ.
- Kiểm thử mất phản hồi sau commit, request trùng đồng thời và server restart.
- Ghi log request ID, idempotency key, operation ID và kết quả để hỗ trợ điều tra; tránh ghi dữ liệu nhạy cảm không cần thiết.

## 14. Tự kiểm tra kiến thức

1. Một GET làm tăng bộ đếm lượt xem ở server có còn được xem là safe không? Vì sao?
2. DELETE cùng một tài nguyên được gửi hai lần. Vì sao phương thức vẫn được xem là idempotent dù phản hồi lần hai có thể là 404?
3. Client gửi POST thanh toán, server commit thành công nhưng phản hồi bị mất. Vì sao retry có thể gây thanh toán trùng?
4. Một yêu cầu PUT đặt trạng thái tài khoản thành locked có đặc điểm gì khiến nó lũy đẳng?
5. Tại sao PATCH không mặc định idempotent?
6. Idempotency key cần được tái sử dụng như thế nào khi client retry?
7. Hai request cùng idempotency key đến đồng thời. Server cần bảo vệ điểm nào?
8. Exponential backoff và jitter giải quyết vấn đề gì?
9. Vì sao 504 Gateway Timeout không chứng minh backend chưa thực hiện tác vụ?
10. Inbox pattern và transactional outbox hỗ trợ độ tin cậy ở những điểm nào?
11. Nếu idempotency key hết hạn quá sớm, rủi ro gì có thể xảy ra?
12. Exactly-once trong hệ thống phân tán cần được mô tả theo phạm vi nào?

**Gợi ý trả lời:**

1. Có, nếu ý nghĩa yêu cầu vẫn là đọc thông tin; bộ đếm telemetry hoặc log phụ trợ không biến GET thành yêu cầu thay đổi trạng thái nghiệp vụ.
2. Vì hiệu ứng dự kiến là tài nguyên không còn; lần lặp lại không làm thay đổi thêm trạng thái cuối cùng.
3. Client không biết server đã commit hay chưa; request thứ hai có thể tạo payment mới nếu server không nhận diện yêu cầu trùng.
4. Nó đặt tài nguyên vào cùng trạng thái đích; gửi lại không tạo thêm thay đổi nghiệp vụ.
5. PATCH có thể áp dụng phép tăng, nối thêm hoặc thao tác tương đối, khiến mỗi lần lặp tạo thêm thay đổi.
6. Dùng cùng key và cùng nội dung cho mọi lần thử của cùng một ý định nghiệp vụ.
7. Thao tác giành quyền xử lý key phải nguyên tử; cần unique constraint hoặc transaction phù hợp để chỉ một request thực hiện tác dụng phụ.
8. Backoff giảm tốc độ retry khi lỗi kéo dài; jitter phân tán các lần thử để tránh nhiều client retry đồng loạt.
9. Gateway có thể hết thời gian chờ trong khi backend vẫn xử lý hoặc đã commit.
10. Inbox giúp consumer nhận diện message đã xử lý; outbox gắn thay đổi database với sự kiện cần phát trong cùng transaction.
11. Retry muộn có thể bị xem như yêu cầu mới và tạo tác dụng phụ lần nữa.
12. Cần nêu rõ phạm vi, chẳng hạn trong một transaction database, một consumer hoặc một luồng nghiệp vụ xuyên dịch vụ; không nên tuyên bố chung chung rằng mạng chỉ giao đúng một lần.

## 15. Kết luận

Safe và idempotent là hai thuộc tính quan trọng để xác định một yêu cầu có thể được gửi lại như thế nào. Safe mô tả ý nghĩa không yêu cầu thay đổi trạng thái nghiệp vụ; idempotent mô tả hiệu ứng dự kiến không thay đổi khi thao tác được lặp lại.

Timeout khiến client không biết chắc server đã xử lý đến đâu. Vì vậy, retry cần dựa trên ngữ nghĩa phương thức, trạng thái tác vụ, idempotency key và chính sách giới hạn. Với thao tác có tác dụng phụ, server cần lưu dấu yêu cầu và kết quả một cách nguyên tử, xử lý request đồng thời và có cơ chế đối soát khi tác dụng phụ nằm ngoài transaction.

Một hệ thống đáng tin cậy không giả định rằng mạng chỉ gửi một lần. Nó thiết kế để việc gửi lại có thể được kiểm soát, kết quả có thể truy vấn và tác dụng phụ trùng lặp được ngăn chặn trong phạm vi nghiệp vụ đã xác định.


