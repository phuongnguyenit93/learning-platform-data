# Thử lại, thực thi trùng và yêu cầu lũy đẳng

Trong hệ thống phân tán, một request có thể đã được xử lý nhưng client không nhận được phản hồi. Kết nối bị ngắt, proxy hết thời gian chờ hoặc process bị dừng đúng lúc server gửi response. Client không thể biết chắc thao tác chưa chạy hay đã chạy thành công. Nếu gửi lại request, thao tác có thể được thực thi lần thứ hai.

Đây là tình huống phổ biến của retry và duplicate execution. Nó đặc biệt nguy hiểm với các thao tác tạo đơn hàng, trừ tiền, gửi email, cấp quyền, phát hành vé hoặc ghi nhận sự kiện. Một hệ thống đáng tin cậy cần xác định thao tác nào có thể lặp an toàn, cách nhận diện cùng một yêu cầu logic qua nhiều lần truyền, và cách lưu kết quả sao cho việc thử lại không tạo thêm tác dụng phụ.

**Tính lũy đẳng (idempotency)** là một thuộc tính quan trọng để đạt mục tiêu đó. Một thao tác lũy đẳng có thể được thực hiện nhiều lần với cùng ý định mà trạng thái cuối vẫn tương đương với việc thực hiện một lần. Retry là cơ chế truyền/thực thi lại; idempotency là thuộc tính của thao tác và hợp đồng xử lý giúp retry an toàn.

## 1. Retry và thực thi trùng xuất hiện như thế nào?

Giả sử client gọi API tạo thanh toán:

~~~text
Client                 Payment API                 Payment Provider
  |                         |                              |
  | POST /payments          |                              |
  |------------------------>|                              |
  |                         | charge card                  |
  |                         |----------------------------->|
  |                         |                 charge OK    |
  |                         |<-----------------------------|
  |                  server tạo payment record             |
  |                         |                              |
  |       response bị mất trên mạng                         |
  |<------------------------X                              |
  |                                                        |
  | timeout                                                |
  | POST /payments lần nữa                                 |
  |------------------------>|                              |
  |                         | charge card lần nữa          |
  |                         |----------------------------->|
~~~

Client timeout không chứng minh server chưa xử lý. Trong ví dụ, lần gọi đầu đã trừ tiền nhưng response bị mất. Nếu lần gọi thứ hai tạo một payment mới, khách hàng có thể bị tính tiền hai lần.

Các nguyên nhân thường gặp:

- Response bị mất hoặc đến sau thời hạn chờ của client.
- Load balancer, reverse proxy hoặc service mesh retry request.
- Message broker giao lại message khi consumer chưa xác nhận ACK.
- Consumer đã xử lý message nhưng process dừng trước khi ACK.
- Scheduler hoặc người vận hành chạy lại một job sau khi không rõ kết quả.
- Client retry do lỗi mạng dù server vẫn tiếp tục xử lý request đầu.
- Nhiều worker cùng nhận một công việc do lease hết hạn hoặc lock phân tán bị mất.

Vì vậy, hệ thống cần giả định một request hoặc message có thể đến nhiều lần, kể cả khi người gửi chỉ chủ ý thực hiện một thao tác logic.

## 2. Tính lũy đẳng là gì?

Trong toán học, hàm f là lũy đẳng nếu:

\[
f(f(x)) = f(x)
\]

Trong phần mềm, điều này có nghĩa thực hiện cùng một thao tác nhiều lần không làm trạng thái đích thay đổi thêm sau lần đầu.

Ví dụ đặt trạng thái tài khoản thành SUSPENDED:

~~~text
setStatus(account, SUSPENDED)
setStatus(account, SUSPENDED)
setStatus(account, SUSPENDED)
~~~

Sau lần đầu, các lần tiếp theo vẫn để tài khoản ở trạng thái SUSPENDED. Nếu thao tác này không phát sinh side effect bổ sung ngoài ý muốn, nó có thể được xem là lũy đẳng.

Ngược lại, thao tác cộng tiền:

~~~text
balance = balance + 100
~~~

Mỗi lần thực hiện đều tăng số dư thêm 100. Gửi lại cùng request sẽ tạo tác động mới, nên phép cộng này không lũy đẳng.

### Lũy đẳng không có nghĩa là không có side effect

Một thao tác lũy đẳng vẫn có thể ghi database, phát sinh log hoặc gửi một response. Thuộc tính cần bảo vệ là hiệu ứng nghiệp vụ quan sát được theo hợp đồng. Ví dụ, request PUT đặt địa chỉ giao hàng thành một giá trị cụ thể có thể cập nhật cùng một bản ghi nhiều lần nhưng vẫn cho trạng thái địa chỉ giống nhau.

Tuy nhiên, nếu mỗi lần PUT đều gửi email "địa chỉ đã thay đổi", thao tác tổng thể có side effect lặp. Muốn toàn bộ operation lũy đẳng, cần bảo vệ cả những side effect phụ thuộc vào việc thay đổi trạng thái, chẳng hạn chỉ phát event khi giá trị thực sự đổi hoặc dùng event ID để chống gửi trùng.

## 3. Phân biệt retry, duplicate và idempotency

| Khái niệm | Ý nghĩa | Câu hỏi chính |
|---|---|---|
| Retry | Thử thực hiện lại sau một lỗi hoặc timeout. | Có nên thử lại và thử bao nhiêu lần? |
| Duplicate execution | Cùng một thao tác logic bị xử lý nhiều lần. | Hai lần nhận có phải cùng một ý định không? |
| Idempotency | Lặp thao tác không tạo thêm hiệu ứng nghiệp vụ. | Làm sao để nhiều lần thực hiện tương đương một lần? |
| Deduplication | Nhận diện và loại bỏ lần xử lý lặp theo một định danh. | Đã xử lý operation/message ID này chưa? |
| Compensation | Thực hiện hành động nghiệp vụ bù khi không thể rollback xuyên hệ thống. | Nếu một bước đã xảy ra, làm sao đưa quy trình về trạng thái chấp nhận được? |

Retry có thể gây duplicate, nhưng duplicate không chỉ đến từ retry. Message redelivery, người dùng bấm nút hai lần hoặc hai worker cạnh tranh cũng tạo thực thi trùng.

Deduplication là một kỹ thuật để đạt idempotency. Nó thường cần một định danh ổn định và một nơi lưu dấu đã xử lý. Compensation giải quyết vấn đề khác: nó không xóa lịch sử side effect trước đó mà tạo một hành động mới để bù lại.

## 4. At-most-once, at-least-once và exactly-once

Các hệ thống truyền thông điệp thường mô tả delivery semantics:

- **At-most-once:** message được giao không quá một lần. Có thể mất message nếu hệ thống lỗi ở thời điểm không thuận lợi.
- **At-least-once:** message được giao một hoặc nhiều lần cho tới khi được xác nhận theo chính sách của hệ thống. Có thể có duplicate.
- **Exactly-once:** mỗi message có hiệu ứng được áp dụng đúng một lần trong phạm vi bảo đảm được định nghĩa.

Không nên hiểu exactly-once như lời hứa rằng toàn bộ chuỗi từ client qua nhiều service, database và nhà cung cấp bên ngoài chỉ chạy đúng một lần. Một broker có thể hỗ trợ giao nhận hoặc xử lý exactly-once trong một phạm vi transaction nhất định, nhưng side effect ở hệ thống ngoài phạm vi đó vẫn cần cơ chế phối hợp.

Trong thực tế, nhiều kiến trúc chọn at-least-once delivery kết hợp idempotent consumer. Message có thể được giao lại, nhưng consumer đảm bảo cùng một message ID không tạo thêm hiệu ứng nghiệp vụ.

### Vì sao "gửi đúng một lần" rất khó?

Giả sử server đã commit database nhưng mất kết nối trước khi trả response. Client không biết commit đã thành công. Nếu không retry, thao tác có thể bị bỏ dở từ góc nhìn client; nếu retry, thao tác có thể lặp.

Đây là sự mơ hồ giữa trạng thái đã commit và phản hồi đã đến người gọi. Không có một transaction nguyên tử chung bao trùm mọi client, mạng, database và hệ thống bên ngoài. Do đó, thiết kế thường tập trung vào:

1. Định danh duy nhất một ý định nghiệp vụ.
2. Ghi nhận ý định và kết quả một cách nhất quán.
3. Cho phép gửi lại cùng ý định để nhận lại kết quả đã biết.
4. Dùng deduplication ở mỗi ranh giới có thể giao trùng.

## 5. Khi nào có thể retry?

Không phải lỗi nào cũng nên retry. Retry chỉ hữu ích khi lỗi có khả năng tạm thời và thao tác có thể được thực hiện lại an toàn.

| Tình huống | Có nên retry? | Lý do |
|---|---|---|
| DNS tạm thời không phân giải được | Có thể | Có thể là lỗi hạ tầng thoáng qua. |
| Kết nối bị reset trước khi biết kết quả | Có thể, nếu operation an toàn | Kết quả lần trước có thể chưa rõ. |
| HTTP 429 Too Many Requests | Theo hướng dẫn server | Cần tôn trọng Retry-After và giới hạn retry. |
| HTTP 503 Service Unavailable | Có thể | Dịch vụ có thể phục hồi sau thời gian ngắn. |
| HTTP 400 do payload sai | Không | Gửi lại cùng payload không sửa được lỗi. |
| HTTP 401/403 | Thường không retry mù quáng | Cần sửa xác thực hoặc quyền. |
| HTTP 404 cho tài nguyên không tồn tại | Thường không | Đây thường là kết quả nghiệp vụ hoặc định tuyến. |
| HTTP 409 do xung đột phiên bản | Không retry nguyên trạng | Cần đọc trạng thái mới và giải quyết conflict. |
| HTTP 500 | Phụ thuộc hợp đồng | Server có thể đã thực hiện side effect trước khi lỗi. |

Mã trạng thái HTTP không đủ để quyết định retry. Cần xem operation, response body, Retry-After, lỗi cụ thể và khả năng side effect đã xảy ra.

### Retry chỉ khi có chính sách rõ

Một retry policy nên xác định:

- Những lỗi nào được retry.
- Tổng số lần thử, tính cả lần đầu hay chỉ lần retry.
- Thời gian chờ giữa các lần.
- Deadline tổng của operation.
- Timeout của từng lần gọi.
- Cách xử lý Retry-After.
- Giới hạn tổng retry để tránh tạo tải dây chuyền.
- Cùng một idempotency key có được giữ qua mọi lần thử không.

Nếu không có các giới hạn này, retry có thể làm một dịch vụ đang quá tải càng quá tải hơn.

## 6. Exponential backoff và jitter

Retry liên tục ngay sau lỗi có thể tạo một đợt request dồn dập. Exponential backoff tăng thời gian chờ theo số lần thất bại.

Một công thức cơ bản:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Trong đó:

- \(d_0\) là khoảng chờ ban đầu.
- \(n\) là số thứ tự lần retry, bắt đầu từ 1.
- \(d_{\max}\) là khoảng chờ tối đa.

Ví dụ với khoảng chờ ban đầu 200 ms và giới hạn 5 giây:

| Lần retry | Khoảng chờ trước jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 3.200 ms |
| 6 | 5.000 ms (đã chạm giới hạn) |

Nếu nhiều client cùng retry theo một lịch giống hệt nhau, chúng có thể tiếp tục dồn request vào cùng một thời điểm. **Jitter** thêm độ ngẫu nhiên để phân tán tải.

Một cách thường dùng là full jitter:

\[
wait_n \sim Uniform(0, d_n)
\]

Tức thời gian chờ thực tế được chọn ngẫu nhiên trong khoảng từ 0 đến giá trị backoff đã tính. Một cách khác là equal jitter, kết hợp một nửa khoảng chờ cố định với một nửa ngẫu nhiên. Chọn một thuật toán và dùng nhất quán trong hệ thống.

### Tôn trọng Retry-After

Nếu server trả Retry-After, client nên xem đây là hướng dẫn thời điểm có thể thử lại. Header có thể biểu diễn số giây hoặc một HTTP-date. Client cần xử lý giá trị hợp lệ, deadline của operation và chính sách giới hạn của mình.

Không nên retry sớm hơn thời điểm server yêu cầu chỉ vì backoff cục bộ ngắn hơn. Nếu Retry-After vượt deadline tổng, operation có thể kết thúc với trạng thái chờ hoặc lỗi có thể thử lại sau thay vì tiếp tục giữ request mở.

## 7. Timeout, deadline và retry budget

Timeout là thời gian tối đa chờ một lần gọi. Deadline là thời điểm cuối cùng mà toàn bộ operation còn được phép hoàn tất. Một operation có ba lần thử, mỗi lần timeout 2 giây và chờ backoff 1 giây có thể kéo dài lâu hơn 7 giây do DNS, kết nối và xử lý phụ trợ.

Nên truyền deadline hoặc ngân sách thời gian xuyên các service để service phía dưới không tiếp tục làm việc sau khi caller đã hết thời gian chờ.

Ví dụ:

~~~text
Operation deadline: 5 giây
  attempt 1: timeout 1.5 giây
  backoff:   200 ms
  attempt 2: timeout tối đa 1.5 giây
  backoff:   400 ms
  attempt 3: phần thời gian còn lại
~~~

Đây là lịch minh họa; timeout mỗi lần phải được tính từ thời gian còn lại, không cộng vượt deadline.

**Retry budget** giới hạn tỷ lệ hoặc số lượng retry mà client/service được phép tạo trong một khoảng thời gian. Khi budget cạn, request mới có thể thất bại sớm hoặc được chuyển sang hàng đợi. Điều này ngăn retry amplification khi hệ thống gặp sự cố diện rộng.

### Circuit breaker không giống retry

- Retry thử lại một operation sau lỗi tạm thời.
- Circuit breaker tạm ngừng gọi một dependency đang thất bại nhiều lần.
- Rate limiter giới hạn tốc độ request.
- Bulkhead cô lập tài nguyên để một dependency không chiếm hết worker/thread/connection.

Các cơ chế này có thể phối hợp. Cần tránh xếp retry bên trong retry ở nhiều tầng mà không có ngân sách chung. Ví dụ client retry 3 lần, API gateway retry 3 lần và service retry 3 lần có thể tạo tối đa nhiều chục lần gọi tới dependency.

## 8. Idempotency tự nhiên và idempotency theo key

Một số operation có semantics lũy đẳng tự nhiên:

~~~http
PUT /users/42/preferences
Content-Type: application/json

{"language":"vi","theme":"dark"}
~~~

PUT biểu diễn việc đặt trạng thái tài nguyên thành nội dung cụ thể. Gửi lại cùng request sẽ giữ cùng trạng thái preferences, miễn là server thực thi đúng semantics và không phát side effect phụ lặp ngoài hợp đồng.

DELETE thường cũng có semantics lũy đẳng: xóa một tài nguyên đã bị xóa không làm trạng thái tài nguyên thay đổi thêm. Response ở các lần gọi có thể khác nhau, ví dụ lần đầu 204 và lần sau 404, nhưng hiệu ứng trạng thái vẫn tương đương.

POST thường dùng để tạo tài nguyên hoặc thực hiện command và không tự nhiên lũy đẳng:

~~~http
POST /orders
Content-Type: application/json

{"productId":"P-100","quantity":1}
~~~

Gửi lại request có thể tạo thêm một order. Với thao tác POST cần retry an toàn, API thường dùng **Idempotency-Key**:

~~~http
POST /payments
Idempotency-Key: 6f1c2c90-7e8b-4b5e-9c31-2f6b2a2e5c10
Content-Type: application/json

{"orderId":"O-100","amount":250000}
~~~

Client tạo key cho một ý định thanh toán và giữ nguyên key đó khi retry. Mỗi thao tác logic mới phải có key mới.

## 9. Thiết kế Idempotency-Key

Idempotency key là định danh cho một operation logic, không phải định danh cho từng lần gửi HTTP.

Một hợp đồng tốt cần quy định:

- **Nguồn tạo:** client hoặc server tạo key; key phải đủ khó trùng trong phạm vi sử dụng.
- **Scope:** key duy nhất theo tenant, account, endpoint hoặc operation type nào?
- **Payload binding:** cùng key có bắt buộc cùng payload không?
- **Thời hạn:** key được giữ bao lâu trước khi có thể hết hiệu lực?
- **Kết quả lặp:** request lặp nhận lại response cũ, trạng thái đang xử lý hay lỗi conflict?
- **Concurrency:** hai request cùng key đến đồng thời thì chỉ một request được phép thực hiện side effect.
- **Failure recovery:** nếu process dừng giữa lúc xử lý, record key ở trạng thái nào và được phục hồi ra sao?

### Cùng key nhưng payload khác

Nếu client gửi cùng key nhưng đổi amount hoặc orderId, server không nên âm thầm trả kết quả cũ hoặc xử lý như một thao tác mới. Hợp đồng thường trả conflict vì một key đã gắn với payload khác.

Server có thể lưu hash của request đã chuẩn hóa:

~~~text
request_hash = SHA-256(canonicalized operation payload)
~~~

Chuẩn hóa phải ổn định: thứ tự field, encoding, số thập phân, giá trị mặc định và trường không ảnh hưởng nghiệp vụ cần được xử lý nhất quán. Không hash chuỗi JSON tùy ý nếu thứ tự key hoặc whitespace có thể thay đổi mà không làm đổi ý nghĩa.

### Thời hạn lưu key

Nếu record idempotency bị xóa quá sớm, một retry đến muộn có thể được coi như operation mới và tạo side effect lần nữa. Thời hạn cần dài hơn cửa sổ retry và redelivery tối đa, đồng thời phù hợp với quy định nghiệp vụ. Với thanh toán hoặc giao dịch quan trọng, có thể cần lưu dấu dedup lâu hơn hoặc dựa trên unique business reference.

## 10. Lưu idempotency record và bảo vệ bằng unique constraint

Một bảng idempotency có thể lưu scope, key, request hash, trạng thái và kết quả. Ví dụ dưới đây dùng kiểu JSONB của PostgreSQL; DBMS khác có thể dùng kiểu JSON hoặc kiểu văn bản tương ứng:

~~~sql
CREATE TABLE idempotency_record (
    tenant_id       VARCHAR(100) NOT NULL,
    operation_name  VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    response_code   INTEGER,
    response_body   JSONB,
    resource_id     VARCHAR(100),
    created_at      TIMESTAMP NOT NULL,
    expires_at      TIMESTAMP,
    PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
~~~

Unique key ở database là lớp bảo vệ cần thiết trước request đồng thời. Chỉ kiểm tra "đã tồn tại chưa" bằng SELECT rồi mới INSERT là chưa đủ: hai transaction có thể cùng đọc thấy chưa có record và cùng thực hiện operation.

Một luồng xử lý đơn giản trong cùng database transaction:

1. Cố gắng tạo idempotency record với key và request hash.
2. Nếu tạo thành công, transaction này sở hữu operation.
3. Thực hiện cập nhật nghiệp vụ trong cùng transaction.
4. Lưu resource ID và response cần phát lại.
5. Commit record cùng thay đổi nghiệp vụ.
6. Nếu key đã tồn tại, so sánh request hash và trả kết quả đã lưu hoặc trạng thái đang xử lý.

Khi transaction rollback, cả record mới và thay đổi nghiệp vụ trong cùng transaction đều rollback. Khi commit thành công, retry có thể tìm thấy kết quả đã lưu.

### Xử lý cạnh tranh ở database

Có thể dùng INSERT với unique constraint và xử lý unique violation, hoặc cú pháp upsert phù hợp DBMS. Không nên dựa vào một check-then-act ở tầng ứng dụng nếu thiếu khóa/constraint nguyên tử.

Tùy DBMS và isolation level, request trùng có thể chờ transaction đầu commit rồi mới thấy conflict. Sau đó server đọc lại record đã hoàn tất. Nếu record đầu rollback, request thứ hai có thể trở thành bên xử lý operation.

## 11. Trạng thái idempotency và xử lý crash

Một operation có thể cần các trạng thái:

~~~text
NEW
 |
 v
IN_PROGRESS
 |          \
 v           v
COMPLETED   FAILED_RETRYABLE
                |
                v
             IN_PROGRESS

IN_PROGRESS -> FAILED_FINAL
~~~

Ý nghĩa:

- NEW: chưa có operation record.
- IN_PROGRESS: một worker đã nhận quyền xử lý.
- COMPLETED: kết quả nghiệp vụ đã được commit và có thể phát lại.
- FAILED_RETRYABLE: lỗi tạm thời; có thể tiếp tục theo chính sách.
- FAILED_FINAL: lỗi cuối cùng; cùng key sẽ nhận lại kết quả lỗi đã xác định hoặc trạng thái terminal theo hợp đồng.

Không phải mọi API cần lưu đủ các trạng thái này. Nếu record và thay đổi nghiệp vụ nằm trong một transaction ngắn, trạng thái trung gian có thể không bao giờ được commit. Nếu xử lý kéo dài hoặc gọi dịch vụ ngoài, cần mô hình trạng thái bền vững, lease/lock và cơ chế phục hồi.

### Hai request cùng key đến đồng thời

Server cần quy định request thứ hai:

- Chờ request đầu hoàn tất rồi trả kết quả đã lưu.
- Trả 202 Accepted hoặc response tương đương với trạng thái đang xử lý.
- Trả conflict/retryable response để client thử lại sau.

Không nên để hai request cùng thực hiện side effect rồi mới ghi idempotency record. Unique constraint hoặc atomic claim phải được áp dụng trước phần side effect.

### Worker chết khi IN_PROGRESS

Nếu record IN_PROGRESS được commit trước khi xử lý, worker có thể chết và để record mắc kẹt. Cần có lease_until, owner token hoặc heartbeat để worker khác có thể tiếp quản sau thời gian an toàn. Việc tiếp quản vẫn phải đảm bảo operation không bị thực hiện trùng ở hệ thống ngoài; idempotency record cục bộ một mình không giải quyết được mọi crash window.

## 12. Giao dịch database không bao trùm side effect bên ngoài

Một transaction SQL có thể bảo đảm atomicity cho các thay đổi trong cùng database. Nó không tự rollback được:

- Một khoản charge đã được payment provider chấp nhận.
- Email đã được SMTP server gửi.
- Message đã được broker nhận.
- File đã được upload lên object storage.
- Lệnh đã được gửi tới hệ thống đối tác.

Ví dụ:

~~~text
BEGIN DATABASE TRANSACTION
  insert order
  call payment provider
  update order as PAID
COMMIT
~~~

Nếu payment provider đã charge thành công nhưng database transaction rollback, hệ thống có thể có khoản tiền đã thu nhưng order chưa được đánh dấu PAID. Giữ database transaction mở trong lúc gọi network cũng kéo dài lock và không tạo ra distributed atomicity.

Thiết kế tốt cần phân chia ranh giới transaction, định danh operation ở mỗi hệ thống và cơ chế phục hồi khi một bước thành công còn bước khác thất bại.

## 13. Idempotency khi gọi payment provider hoặc API ngoài

Nếu provider hỗ trợ idempotency key, hãy dùng một key ổn định cho cùng ý định thanh toán và truyền lại key đó khi retry.

~~~text
Order service
   |
   | create payment with key K
   v
Payment provider
   |
   | response lost
   v
Order service retries with same key K
   |
   v
Provider returns existing payment result
~~~

Không tạo key mới cho mỗi lần retry. Nếu tạo key mới, provider sẽ xem đó là một thanh toán khác.

Một số lưu ý:

- Dùng operation ID hoặc payment attempt ID ổn định làm cơ sở tạo key.
- Không dùng cùng key cho hai khoản charge khác nhau.
- Ghi lại provider reference và trạng thái đã biết.
- Khi timeout, truy vấn trạng thái operation theo provider reference/key nếu API hỗ trợ.
- Nếu provider không hỗ trợ idempotency, cần thiết kế reconciliation và đối soát; không thể giả định retry POST là an toàn.
- Đọc chính sách lưu key và phạm vi unique của provider; key có thể chỉ được giữ trong một khoảng thời gian nhất định.

## 14. Idempotent consumer cho message broker

Với at-least-once delivery, broker có thể giao cùng message nhiều lần. Consumer cần lưu dấu message đã xử lý và áp dụng thay đổi nghiệp vụ trong cùng transaction.

Ví dụ bảng inbox:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id    VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Luồng xử lý:

1. Nhận message có message_id ổn định.
2. Trong một transaction database, insert message ID vào processed_message.
3. Nếu insert mới thành công, thực hiện cập nhật nghiệp vụ.
4. Commit cả dấu processed và thay đổi nghiệp vụ.
5. Sau commit mới ACK message cho broker.
6. Nếu message ID đã tồn tại, bỏ qua hiệu ứng nghiệp vụ và ACK duplicate.

Nếu consumer cập nhật nghiệp vụ rồi mới ghi processed marker trong một transaction khác, process có thể dừng giữa hai bước. Message redelivery sẽ cập nhật nghiệp vụ lần nữa.

### Vì sao ACK sau commit?

Nếu ACK trước commit rồi process chết, broker có thể không giao lại message dù thay đổi nghiệp vụ chưa được lưu. Nếu commit trước ACK rồi process chết, broker có thể giao lại; inbox marker giúp consumer nhận diện duplicate và không áp dụng thay đổi lần nữa.

Đây là một ví dụ của at-least-once delivery kết hợp idempotent consumer.

## 15. Transactional Outbox giải quyết dual-write

Một lỗi phổ biến là cập nhật database rồi publish event:

~~~text
1. Commit order trong database.
2. Publish OrderCreated lên broker.
~~~

Nếu process chết sau bước 1 nhưng trước bước 2, database có order mà broker không có event. Nếu publish trước rồi database rollback, consumer có thể nhận event cho order không tồn tại.

Transactional Outbox ghi thay đổi nghiệp vụ và event vào cùng một database transaction:

~~~sql
BEGIN;

INSERT INTO orders(id, status)
VALUES ('O-100', 'CREATED');

INSERT INTO outbox_event(event_id, aggregate_id, event_type, payload, created_at)
VALUES (
    'E-100',
    'O-100',
    'OrderCreated',
    '{"orderId":"O-100"}',
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

Một relay/worker đọc outbox và publish event lên broker:

~~~text
Application transaction
   |                         |
   v                         v
Order table             Outbox table
   \                         /
    \---- cùng transaction -/
                 |
                 v
          Outbox relay
                 |
                 v
              Broker
                 |
                 v
        Idempotent consumer
~~~

Outbox bảo đảm thay đổi nghiệp vụ và ý định phát event được lưu cùng nhau. Nó không tự bảo đảm broker chỉ nhận event một lần. Relay có thể publish thành công rồi chết trước khi đánh dấu event đã gửi; khi chạy lại, nó có thể publish duplicate. Consumer vẫn cần deduplication bằng event ID.

### Trạng thái outbox và vận hành relay

Một outbox record thường có event ID, aggregate ID, loại event, payload, created_at và thông tin gửi. Relay có thể dùng polling hoặc CDC (Change Data Capture). Cần quy định:

- Cách claim record để nhiều relay không xử lý cùng một lô.
- Cách retry khi broker không khả dụng.
- Cách đánh dấu sent sau khi broker xác nhận.
- Cách xử lý event bị poison hoặc payload không hợp lệ.
- Cách giữ thứ tự event theo aggregate nếu nghiệp vụ yêu cầu.
- Chính sách lưu trữ/xóa outbox đã gửi.

Không nên xóa event trước khi có xác nhận publish theo hợp đồng broker. Đồng thời, không nên giữ outbox vô hạn mà không có archival/retention policy.

## 16. Thứ tự message, version và idempotency

Idempotency ngăn áp dụng cùng một message nhiều lần, nhưng không tự giải quyết message đến sai thứ tự.

Ví dụ:

~~~text
Order version 4: status = PAID
Order version 5: status = SHIPPED
~~~

Nếu consumer nhận version 5 trước rồi nhận lại version 4, chỉ dedup theo message ID vẫn có thể khiến trạng thái bị lùi về PAID.

Có thể dùng sequence/version:

~~~sql
UPDATE order_projection
SET status = :new_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version < :incoming_version;
~~~

Hoặc yêu cầu version kế tiếp đúng bằng current_version + 1 nếu không được phép bỏ qua event. Khi phát hiện gap, consumer có thể chờ, retry, đọc lại aggregate hoặc yêu cầu replay tùy kiến trúc.

Idempotency và ordering là hai hợp đồng riêng:

- Idempotency xử lý lặp cùng một operation/message.
- Ordering/version bảo vệ thứ tự và tính mới của thay đổi.

## 17. Saga và compensation không phải rollback

Một quy trình nghiệp vụ có thể đi qua nhiều service và nhiều database. Không có một transaction ACID duy nhất bao trùm tất cả. Saga chia quy trình thành các local transaction; khi một bước thất bại, hệ thống chạy các hành động bù cho những bước đã thành công.

Ví dụ đặt chuyến:

~~~text
Reserve seat
     |
     v
Charge payment
     |
     v
Issue ticket
~~~

Nếu charge payment thành công nhưng issue ticket thất bại, hệ thống có thể gọi refund payment và release seat. Refund là một giao dịch mới, không phải rollback transaction đã charge.

Compensation cũng cần idempotency. Nếu worker retry refund, provider hoặc service thanh toán phải nhận diện cùng refund operation để không hoàn tiền hai lần. Một saga step thường cần operation ID riêng và trạng thái bền vững để có thể tiếp tục sau crash.

Compensation không phải lúc nào cũng đảo ngược hoàn toàn tác động. Email đã gửi không thể thu hồi; một thông báo có thể cần gửi correction. Thiết kế saga phải xác định hành động bù khả thi và trạng thái cuối được chấp nhận.

## 18. Ví dụ API tạo đơn hàng có idempotency

Một endpoint tạo order có thể nhận Idempotency-Key:

~~~http
POST /orders
Idempotency-Key: order-request-7f3a
Content-Type: application/json

{
  "customerId": "C-42",
  "productId": "P-100",
  "quantity": 2
}
~~~

Hợp đồng đề xuất:

- Key có scope theo tenant và operation POST /orders.
- Cùng key và cùng payload trả lại cùng order ID.
- Cùng key nhưng payload khác trả conflict.
- Hai request đồng thời cùng key chỉ tạo một order.
- Kết quả thành công được lưu để retry có thể nhận lại.
- Validation lỗi trước khi operation được nhận có thể không chiếm key, tùy hợp đồng; nếu đã ghi nhận kết quả lỗi terminal thì các lần lặp phải nhận cùng kết quả.

Pseudo-code:

~~~java
public CreateOrderResult createOrder(
        TenantId tenant,
        String idempotencyKey,
        CreateOrderCommand command) {

    String requestHash = hashCanonicalCommand(command);

    return transactionTemplate.execute(status -> {
        IdempotencyClaim claim = idempotencyStore.claim(
            tenant,
            "POST:/orders",
            idempotencyKey,
            requestHash
        );

        switch (claim.state()) {
            case PAYLOAD_MISMATCH -> {
                throw new IdempotencyConflictException();
            }
            case COMPLETED -> {
                return claim.savedResult();
            }
            case IN_PROGRESS -> {
                throw new OperationInProgressException();
            }
            case ACQUIRED -> {
                // Request hiện tại đã claim thành công và được phép xử lý.
            }
        }

        Order order = orderRepository.save(
            Order.create(command)
        );

        CreateOrderResult result =
            CreateOrderResult.from(order);

        idempotencyStore.complete(claim, result);
        return result;
    });
}
~~~

Đây là pseudo-code minh họa. Phần claim phải được triển khai bằng thao tác nguyên tử ở database, chẳng hạn insert dựa trên unique constraint, và xử lý đúng trường hợp cạnh tranh. Không thể thay bằng một SELECT rồi INSERT không khóa.

Nếu order creation còn phải gọi payment provider hoặc phát event, cần mở rộng thiết kế bằng provider idempotency key và outbox. Không nên gọi một hệ thống ngoài trong transaction database rồi cho rằng rollback database sẽ hoàn tác side effect bên ngoài.

## 19. Phân biệt lỗi retryable và kết quả nghiệp vụ cuối

Không phải mọi response lỗi đều nên được lưu như kết quả terminal. Ví dụ:

- Thiếu trường bắt buộc: lỗi validation có thể trả ngay; client cần sửa payload.
- Không đủ tồn kho: có thể là lỗi nghiệp vụ cuối tại thời điểm đó, hoặc có thể thử lại sau nếu hợp đồng cho phép.
- Provider timeout: kết quả chưa rõ; cần giữ trạng thái operation và truy vấn/tiếp tục bằng cùng key.
- Provider từ chối thẻ: thường là kết quả cuối cho attempt hiện tại; người dùng cần phương thức khác.
- Database deadlock: transaction có thể retry nếu toàn bộ thao tác nằm trong transaction và không có side effect ngoài.

Với operation chưa rõ kết quả, không nên đánh dấu FAILED_FINAL chỉ vì client timeout. Server cần phân biệt "không thành công" với "chưa biết kết quả". Trạng thái UNKNOWN hoặc RECONCILING có thể cần thiết khi hệ thống ngoài đã nhận request nhưng phản hồi không xác định.

## 20. Retry ở nhiều tầng và nguy cơ khuếch đại tải

Một request có thể đi qua nhiều lớp:

~~~text
Mobile client
    |
API gateway
    |
Order service
    |
Payment service
    |
Payment provider
~~~

Nếu mỗi lớp tự retry mà không chia sẻ deadline và ngân sách, một lỗi nhỏ có thể tạo ra lượng request rất lớn. Retry không có jitter cũng có thể làm các client cùng đồng bộ hóa và tạo một đợt tải mới.

Nguyên tắc:

- Chọn một tầng chính chịu trách nhiệm retry cho mỗi operation.
- Các tầng dưới có thể retry nội bộ khi biết thao tác an toàn và có deadline còn lại.
- Truyền operation ID/idempotency key xuyên suốt chuỗi gọi.
- Giới hạn số lần retry và tổng thời gian.
- Dùng circuit breaker, bulkhead và rate limit khi phù hợp.
- Không retry lỗi validation, authorization hoặc conflict mà chưa xử lý nguyên nhân.
- Theo dõi tổng số lần thử, không chỉ số request logic.

## 21. Bảo mật và quyền riêng tư của idempotency record

Idempotency record có thể chứa response body, resource ID hoặc metadata nhạy cảm. Cần:

- Không lưu dữ liệu thẻ, token bí mật hoặc credential trong record nếu không cần.
- Mã hóa hoặc giới hạn quyền đọc các response có dữ liệu nhạy cảm.
- Scope key theo tenant/user/operation để tránh một người dùng đoán key và đọc kết quả của người khác.
- Không xem idempotency key là cơ chế xác thực; vẫn phải kiểm tra authorization ở mọi lần gọi.
- Đặt retention phù hợp và xóa/ẩn dữ liệu theo chính sách.
- Không ghi toàn bộ payload nhạy cảm vào log chỉ để debug duplicate.

Khi request lặp, server phải xác minh caller hiện tại có quyền xem lại kết quả của operation đó. Biết một idempotency key không đồng nghĩa có quyền truy cập resource.

## 22. Quan sát và vận hành retry

Để hiểu retry có đang bảo vệ hệ thống hay làm tăng sự cố, cần đo:

- Số operation logic.
- Số attempt trên mỗi operation.
- Tỷ lệ operation thành công ở lần đầu và sau retry.
- Tỷ lệ retry exhausted.
- Số duplicate bị deduplicate.
- Số key conflict do payload khác.
- Số operation mắc IN_PROGRESS quá lâu.
- Độ trễ từ lần đầu đến khi hoàn tất.
- Tỷ lệ circuit breaker mở và retry budget cạn.
- Tuổi của outbox record chưa gửi và inbox backlog.

Log nên có correlation ID, operation ID, idempotency key đã che hoặc hash, attempt number và dependency name. Không đưa key hoặc payload nhạy cảm vào log nguyên văn nếu chúng có thể dùng để truy cập dữ liệu.

Metric cần phân biệt request attempt với operation logic. Nếu chỉ đếm HTTP request, hệ thống có thể trông như lưu lượng tăng mạnh dù số thao tác nghiệp vụ không tăng; ngược lại, duplicate bị xử lý âm thầm có thể bị bỏ qua nếu không có metric riêng.

## 23. Kiểm thử retry, duplicate và idempotency

Kiểm thử happy path một lần gọi là chưa đủ. Cần mô phỏng các cửa sổ lỗi:

### Kiểm thử cùng key được gửi nhiều lần

- Gửi request lần đầu và nhận thành công.
- Gửi lại cùng key, cùng payload.
- Xác minh cùng resource ID hoặc kết quả được phát lại.
- Xác minh chỉ có một side effect nghiệp vụ.

### Kiểm thử key và payload xung đột

- Gửi cùng key với payload khác.
- Xác minh server trả lỗi conflict theo hợp đồng.
- Xác minh không tạo resource hoặc side effect thứ hai.

### Kiểm thử cạnh tranh

- Gửi nhiều request đồng thời với cùng key.
- Xác minh chỉ một request claim thành công.
- Các request còn lại nhận kết quả cũ hoặc trạng thái đang xử lý.
- Xác minh database unique constraint thực sự bảo vệ khi race.

### Kiểm thử crash window

- Process dừng sau khi claim key nhưng trước khi hoàn tất.
- Database transaction rollback.
- Process dừng sau commit nhưng trước response.
- Relay publish event rồi dừng trước khi đánh dấu sent.
- Consumer commit nghiệp vụ rồi dừng trước ACK.
- Message được broker giao lại.

Mỗi tình huống cần kết quả mong đợi rõ ràng: tiếp tục, trả lại response cũ, retry an toàn, reconcile hay yêu cầu can thiệp.

### Kiểm thử retry policy

- Chỉ retry lỗi được phân loại là tạm thời.
- Backoff tăng đúng và có jitter.
- Tôn trọng Retry-After.
- Không vượt deadline hoặc retry budget.
- Không tạo retry lồng không giới hạn.
- Cancellation/interrupt dừng retry theo hợp đồng.

Fault injection và test tích hợp với database/broker/provider giả lập giúp kiểm tra các cửa sổ lỗi mà unit test đơn giản không tái hiện được.

## 24. Quy trình thiết kế operation có thể retry an toàn

1. **Xác định ý định nghiệp vụ:** operation đại diện cho việc gì và hiệu ứng quan sát được là gì?
2. **Đánh giá idempotency tự nhiên:** thao tác đặt trạng thái hay tạo/cộng/trừ một giá trị?
3. **Định danh operation:** chọn operation ID hoặc idempotency key ổn định qua các lần thử.
4. **Ràng buộc payload:** cùng key phải gắn với cùng nội dung nghiệp vụ; quy định cách xử lý mismatch.
5. **Chọn nơi deduplicate:** database unique constraint, inbox table, provider key hoặc business unique reference.
6. **Xác định transaction boundary:** dữ liệu nào có thể commit nguyên tử trong cùng database?
7. **Bảo vệ side effect ngoài:** dùng provider idempotency, outbox, inbox hoặc saga.
8. **Phân loại lỗi:** transient, permanent, conflict hay unknown outcome.
9. **Thiết kế retry policy:** max attempts, backoff, jitter, timeout, deadline, Retry-After và budget.
10. **Thiết kế phục hồi:** xử lý IN_PROGRESS lâu, crash window, reconciliation và compensation.
11. **Quan sát:** đo operation, attempt, duplicate, retry exhaustion và backlog.
12. **Kiểm thử:** chạy lặp, cạnh tranh, mất response, crash và redelivery.

## Ghi nhớ

Retry là cơ chế thử lại; duplicate execution là việc một ý định bị xử lý nhiều lần; idempotency là thuộc tính giúp những lần lặp không tạo thêm hiệu ứng nghiệp vụ. Không thể suy ra server chưa xử lý chỉ từ client timeout. Hãy giữ operation ID/idempotency key ổn định, bảo vệ việc claim bằng unique constraint hoặc transaction, lưu và phát lại kết quả, đồng thời deduplicate message ở consumer. Với side effect ngoài database, dùng provider idempotency, transactional outbox/inbox hoặc saga; retry cần phân loại lỗi, backoff, jitter, deadline và budget. Exactly-once chỉ có ý nghĩa trong phạm vi bảo đảm cụ thể, vì vậy thiết kế thực tế thường dựa vào at-least-once delivery cùng các bước xử lý lũy đẳng.
