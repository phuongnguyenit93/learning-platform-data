# Đối chiếu status, header, body và tác dụng phụ

Một API có thể trả HTTP status đúng nhưng body sai, trả body hợp lệ nhưng thiếu header bắt buộc, hoặc phản hồi thành công trong khi dữ liệu và tác dụng phụ phía sau không được tạo. Với API xử lý bất đồng bộ, response còn có thể chỉ xác nhận đã tiếp nhận yêu cầu; công việc thực tế và side effect sẽ xảy ra sau đó. Vì vậy, kiểm thử API cần đánh giá toàn bộ hợp đồng và trạng thái hệ thống thay vì dừng ở một assertion về status code.

**Đối chiếu status, header, body và tác dụng phụ** là kiểm tra tính nhất quán giữa bốn lớp kết quả của một request: mã trạng thái HTTP, metadata trong response header, nội dung response body và những thay đổi quan sát được bên ngoài response như bản ghi database, event, message hoặc thông báo. Với luồng bất đồng bộ, cần xác minh thêm tiến trình chuyển trạng thái từ accepted/queued sang completed hoặc failed và thời điểm side effect trở nên quan sát được.

Bài học này trình bày cách xác định expected contract, chọn assertion phù hợp, kiểm tra response đồng bộ và bất đồng bộ, xác minh side effect, xử lý retry/idempotency và lưu bằng chứng để kết quả có thể tái lập.

Sau bài học, người học có thể:

- Giải thích ý nghĩa của HTTP status và đối chiếu nó với trạng thái nghiệp vụ.
- Kiểm tra header về content type, location, cache, retry, xác thực và truy vết.
- Xác minh body theo schema, kiểu dữ liệu, trường bắt buộc và quy tắc nghiệp vụ.
- Đối chiếu response với dữ liệu đã commit và các side effect được phát sinh.
- Phân biệt phản hồi hoàn tất đồng bộ với phản hồi accepted của API bất đồng bộ.
- Kiểm tra trạng thái job, polling, callback, event và message delivery.
- Xác minh idempotency và hành vi khi client retry request.
- Thiết kế test âm để bảo đảm request lỗi không tạo side effect ngoài dự kiến.
- Thu thập log, correlation ID và bằng chứng đủ để điều tra defect.

## 1. Bốn lớp kết quả cần đối chiếu

Một request API có thể tạo ra nhiều kết quả liên quan. Mỗi lớp trả lời một câu hỏi khác nhau.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| HTTP status | Server đã xử lý request ở mức giao thức nào? | 201 Created, 202 Accepted, 409 Conflict |
| Response headers | Response được mô tả, định tuyến, cache hoặc truy vết ra sao? | Content-Type, Location, ETag, Retry-After |
| Response body | Server trả dữ liệu hoặc thông tin lỗi nào? | order ID, trạng thái, số tiền, error code |
| Side effects | Request đã làm thay đổi hệ thống nào? | Database row, event, message, audit record |

Bốn lớp phải phù hợp với cùng một contract. Ví dụ, API tạo đơn trả 201 Created và body chứa order ID. Header Location cần chỉ tới tài nguyên đơn hàng đó. Database phải có đơn tương ứng ở trạng thái đã được định nghĩa. Nếu nghiệp vụ phát event OrderCreated, event cần tham chiếu cùng order ID và có correlation ID phù hợp.

Với API bất đồng bộ, status 202 Accepted có thể đi cùng job ID và URL theo dõi. Khi đó, không nên yêu cầu đơn hàng đã hoàn tất ngay tại thời điểm response được trả về. Thay vào đó, test cần kiểm tra trạng thái job và side effect sau khi công việc đạt trạng thái terminal theo hợp đồng.

### 1.1. Đối chiếu theo quan hệ, không chỉ từng giá trị riêng

Ví dụ một response có thể thỏa từng assertion đơn lẻ nhưng vẫn sai:

- Status là 201.
- Content-Type là application/json.
- Body có `id = ORD-100`.
- Database có một order, nhưng ID là ORD-101.
- Event được phát với ID ORD-102.

Từng thành phần có vẻ hợp lệ, nhưng chúng không mô tả cùng một thao tác. Test phải đối chiếu các khóa liên kết như resource ID, request ID, correlation ID và idempotency key để xác nhận tính nhất quán xuyên suốt.

### 1.2. Phân biệt giao thức và nghiệp vụ

HTTP status mô tả kết quả xử lý request ở tầng HTTP. Body có thể chứa trạng thái nghiệp vụ như PENDING, APPROVED hoặc REJECTED. Hai trạng thái này liên quan nhưng không nhất thiết giống nhau.

Ví dụ:

- HTTP 200 với body `paymentStatus = "DECLINED"`: request được xử lý thành công và kết quả nghiệp vụ là từ chối thanh toán.
- HTTP 202 với body `jobStatus = "QUEUED"`: yêu cầu đã được tiếp nhận nhưng chưa hoàn tất.
- HTTP 409 với body `code = "ORDER_ALREADY_CANCELLED"`: thao tác xung đột với trạng thái hiện tại.
- HTTP 500 với body Problem Details: server gặp lỗi khi xử lý request.

Không suy luận rằng mọi trạng thái nghiệp vụ không thành công đều phải dùng HTTP 4xx hoặc 5xx. Hãy theo contract của API và xác minh cả status lẫn business state.

## 2. Xác định expected contract trước khi viết test

Trước khi gửi request, cần biết response hợp lệ trông như thế nào và side effect nào được phép xảy ra.

### 2.1. Nguồn expected result

Expected contract có thể lấy từ:

- OpenAPI specification hoặc API schema được quản lý.
- Acceptance criteria của user story.
- Tài liệu thiết kế endpoint.
- Quy tắc nghiệp vụ đã được phê duyệt.
- Event schema và message contract.
- Chính sách bảo mật, cache và retry.
- Các test contract đã được xác nhận.

Không lấy response hiện tại của hệ thống làm expected một cách máy móc. Nếu implementation đang sai, snapshot từ implementation có thể khiến test hợp thức hóa defect.

### 2.2. Lập ma trận response contract

Mỗi endpoint nên có ma trận cho các trường hợp chính:

| Trường hợp | HTTP status | Header cần kiểm tra | Body cần kiểm tra | Side effect |
|---|---|---|---|---|
| Tạo tài nguyên thành công | 201 | Content-Type, Location | ID, state, dữ liệu trả về | Tạo đúng một tài nguyên |
| Chấp nhận xử lý nền | 202 | Content-Type, Location hoặc monitor URL nếu contract quy định | Job ID, trạng thái ban đầu | Tạo job hoặc message |
| Đọc tài nguyên | 200 | Content-Type, ETag/cache nếu có | ID và thuộc tính | Không tạo dữ liệu mới |
| Request không hợp lệ | 400 hoặc 422 theo contract | Content-Type | Error code và chi tiết validation | Không tạo tài nguyên |
| Chưa xác thực | 401 | WWW-Authenticate nếu áp dụng | Error body theo contract | Không thực hiện nghiệp vụ |
| Không đủ quyền | 403 | Header theo security contract | Error code | Không thay đổi tài nguyên |
| Xung đột trạng thái | 409 | Content-Type | Conflict code | Không tạo side effect trái phép |
| Bị giới hạn tốc độ | 429 | Retry-After nếu có | Error details | Request bị từ chối không được xử lý ngoài ý muốn |
| Lỗi server | 5xx | Request/correlation ID nếu có | Error response an toàn | Không để lại trạng thái dở dang ngoài contract |

Status và header cụ thể phải theo API contract. Ví dụ, một API có thể dùng 400 cho mọi validation error hoặc 422 cho nội dung không xử lý được về mặt ngữ nghĩa. Test cần cố định lựa chọn đã được thống nhất, không tự áp đặt một quy ước chung cho mọi hệ thống.

### 2.3. Xác định side effect mong đợi và side effect bị cấm

Với mỗi trường hợp, ghi rõ:

- Tài nguyên nào được tạo, cập nhật hoặc xóa.
- Số lượng bản ghi dự kiến.
- Trạng thái trước và sau.
- Event/message nào cần được phát.
- Hệ thống ngoài nào được gọi.
- Side effect nào tuyệt đối không được xảy ra.
- Khi nào side effect được xem là hoàn tất.
- Cách cleanup dữ liệu test.

Đối với request lỗi, việc không có side effect thường là một phần quan trọng của contract. Ví dụ, request tạo đơn thiếu địa chỉ giao hàng không được tạo đơn nháp, phát event OrderCreated hoặc trừ tồn kho nếu contract không quy định những hành vi đó.

## 3. Đối chiếu HTTP status

### 3.1. Các status thường gặp trong API

| Status | Ý nghĩa thường dùng | Điều cần xác minh |
|---|---|---|
| 200 OK | Request được xử lý thành công | Body và side effect đúng với thao tác |
| 201 Created | Tạo tài nguyên thành công | Resource ID, Location và dữ liệu đã được tạo |
| 202 Accepted | Đã tiếp nhận xử lý, chưa khẳng định hoàn tất | Job ID, monitor URL và trạng thái xử lý |
| 204 No Content | Thành công, không trả response body | Body rỗng; side effect đúng |
| 301/302/307/308 | Chuyển hướng | Location và chính sách redirect |
| 304 Not Modified | Không cần truyền lại representation | Cache validator và body theo quy tắc HTTP |
| 400 Bad Request | Request không hợp lệ ở mức cú pháp hoặc cấu trúc | Error details và không có side effect trái phép |
| 401 Unauthorized | Thiếu hoặc không hợp lệ thông tin xác thực | WWW-Authenticate nếu áp dụng |
| 403 Forbidden | Đã xác định danh tính nhưng không được phép | Không lộ dữ liệu hoặc thực hiện thao tác |
| 404 Not Found | Không tìm thấy tài nguyên hoặc endpoint | Không tiết lộ thông tin ngoài chính sách |
| 405 Method Not Allowed | Method không được hỗ trợ cho resource | Allow header nếu áp dụng |
| 409 Conflict | Xung đột với trạng thái hiện tại | Conflict code và trạng thái dữ liệu |
| 412 Precondition Failed | Điều kiện request như If-Match không đạt | Không ghi đè thay đổi mới hơn |
| 415 Unsupported Media Type | Media type request không được hỗ trợ | Error body và không xử lý payload |
| 422 Unprocessable Content | Nội dung đúng cú pháp nhưng không hợp lệ theo ngữ nghĩa | Chi tiết validation |
| 429 Too Many Requests | Vượt giới hạn tốc độ | Retry-After nếu contract cung cấp |
| 500 Internal Server Error | Lỗi server không dự kiến | Error ID, không lộ stack trace |
| 502/503/504 | Lỗi gateway, dịch vụ tạm thời không sẵn sàng hoặc timeout | Retry policy và trạng thái side effect |

### 3.2. Không chỉ kiểm tra status code

Một assertion như:

~~~java
assertEquals(201, response.statusCode());
~~~

chỉ xác nhận status. Nó không chứng minh tài nguyên đã được tạo đúng, Location trỏ đúng, body đúng schema hoặc event đã được phát.

Hãy dùng status làm điểm bắt đầu rồi kiểm tra các phần còn lại theo contract. Với status 204, không cố parse JSON body nếu contract yêu cầu không có nội dung. Với status 202, xác minh accepted state và cơ chế theo dõi thay vì đòi hỏi kết quả cuối ngay lập tức.

### 3.3. Kiểm tra nhất quán giữa status HTTP và body

Nếu body có trường `status` hoặc `code`, cần hiểu trường đó mô tả điều gì:

- `status` có thể là trạng thái nghiệp vụ.
- `code` có thể là mã lỗi ổn định dành cho client.
- Với Problem Details, thuộc tính `status` nếu được cung cấp cần phù hợp với HTTP status thực tế.
- Không so sánh HTTP status với business state nếu chúng thuộc hai miền khác nhau.

Ví dụ HTTP 200 và body `status = "DECLINED"` có thể hợp lệ nếu API trả kết quả thanh toán như một kết quả nghiệp vụ bình thường. Test phải kiểm tra đúng định nghĩa của contract.

### 3.4. Status khi có redirect hoặc cache

Nếu client tự động follow redirect, test có thể chỉ nhìn thấy status cuối cùng và bỏ qua response redirect ban đầu. Khi cần xác minh 302/307/308, cấu hình client không tự follow hoặc kiểm tra lịch sử redirect.

Với 304 Not Modified, response không trả representation mới; test cần xác minh ETag/Last-Modified và cache behavior. Không áp dụng cùng assertion body như response 200 thông thường.

## 4. Đối chiếu response headers

Header chứa metadata điều khiển cách client hiểu, cache, định tuyến, xác thực và truy vết response. Không phải mọi header đều cần kiểm tra ở mọi endpoint. Chọn header có ý nghĩa đối với contract.

### 4.1. Content-Type

Content-Type mô tả media type của response body. Ví dụ:

- `application/json`
- `application/problem+json`
- `application/xml`
- `text/csv`

Nên kiểm tra media type, không so sánh chuỗi header cứng nhắc nếu charset hoặc parameter có thể thay đổi. Tên media type không phân biệt chữ hoa/thường theo quy tắc HTTP media type.

Ví dụ:

~~~java
assertNotNull(response.getContentType());
assertTrue(
    response.getContentType().toLowerCase().startsWith("application/json")
);
~~~

Nếu API trả lỗi theo Problem Details, media type có thể là `application/problem+json`; test không nên ép tất cả error response thành `application/json` nếu contract quy định loại riêng.

### 4.2. Location

Với 201 Created, Location thường chỉ tới tài nguyên vừa được tạo. Với 202 Accepted, Location có thể chỉ tới resource theo dõi trạng thái xử lý nếu contract chọn cách đó.

Cần xác minh:

- Header có tồn tại khi contract yêu cầu.
- URL thuộc đúng host/base path.
- Resource ID trong URL trùng với ID trong body.
- Client có thể truy cập resource theo URL đó.
- URL không chứa token hoặc thông tin nhạy cảm.

Không nên chỉ kiểm tra Location khác null. Một URL hợp lệ về cú pháp nhưng trỏ nhầm resource vẫn là lỗi.

### 4.3. Retry-After

Retry-After có thể xuất hiện trong response 429 hoặc 503 để hướng dẫn client thời điểm thử lại. Giá trị có thể là số giây hoặc HTTP-date theo định dạng được HTTP hỗ trợ.

Test cần kiểm tra:

- Header có mặt khi contract yêu cầu.
- Giá trị parse được.
- Giá trị nằm trong giới hạn policy.
- Client không retry sớm hơn quy tắc đã thống nhất.
- Retry không gây tạo trùng side effect.

Không assert một giá trị thời gian tuyệt đối nếu server có thể cấu hình động. Có thể kiểm tra khoảng giá trị hoặc parse thành thời điểm tương đối.

### 4.4. WWW-Authenticate, Allow và các header điều kiện

- `WWW-Authenticate`: challenge xác thực trong response 401 theo cơ chế auth.
- `Allow`: các HTTP method được hỗ trợ khi server trả 405.
- `ETag`: validator cho representation.
- `Last-Modified`: thời điểm representation được sửa đổi.
- `Cache-Control`: chính sách cache.
- `Vary`: header request ảnh hưởng tới representation được cache.

Ví dụ, test cập nhật tài nguyên với If-Match cần kiểm tra:

1. GET trả ETag.
2. PUT/PATCH gửi đúng If-Match.
3. Nếu ETag cũ, server trả 412 theo contract.
4. Dữ liệu mới không bị ghi đè.
5. ETag mới thay đổi sau lần cập nhật thành công nếu representation thay đổi.

### 4.5. Header truy vết và bảo mật

Các header như `X-Request-ID`, `X-Correlation-ID` hoặc `traceparent` có thể giúp nối request với log và trace. Tên header phụ thuộc hệ thống. Test cần xác minh ID được trả hoặc truyền xuyên suốt theo contract.

Một số header bảo mật có thể cần kiểm tra trên response web/API:

- Strict-Transport-Security.
- X-Content-Type-Options.
- Content-Security-Policy khi endpoint phục vụ nội dung trình duyệt.
- Cache-Control cho response chứa dữ liệu nhạy cảm.
- Set-Cookie với Secure, HttpOnly và SameSite theo yêu cầu.

Không áp đặt mọi security header cho mọi loại API. Kiểm tra theo bề mặt triển khai và policy thực tế.

### 4.6. Tránh assertion mong manh trên header

Không nên so sánh chính xác các header có giá trị thay đổi theo thời gian hoặc hạ tầng, ví dụ Date, Server hoặc một request ID được tạo mới. Hãy kiểm tra format, tồn tại, phạm vi hoặc quan hệ cần thiết.

Header names không phân biệt chữ hoa/thường. Một số header có thể xuất hiện nhiều lần hoặc được gộp theo quy tắc. Test nên dùng API header parser của HTTP client thay vì tự phân tích raw text theo giả định đơn giản.

## 5. Đối chiếu response body

### 5.1. Kiểm tra schema và kiểu dữ liệu

Body cần được xác minh theo schema:

- Trường bắt buộc có mặt.
- Kiểu dữ liệu đúng.
- Giá trị enum thuộc tập cho phép.
- Null và missing được phân biệt nếu contract quy định.
- Mảng có cardinality và phần tử phù hợp.
- Nested object có cấu trúc đúng.
- Format ngày, giờ, tiền tệ và ID hợp lệ.

Không chỉ kiểm tra một field quan trọng rồi bỏ qua cấu trúc còn lại. Tuy nhiên, cũng không nên assert mọi field nếu API cho phép bổ sung field mà không phá tương thích.

### 5.2. Missing, null và empty

Ba trạng thái sau không giống nhau:

- Field không xuất hiện trong JSON.
- Field có mặt với giá trị `null`.
- Field có mặt với chuỗi rỗng hoặc mảng rỗng.

Ví dụ `middleName` có thể được bỏ qua khi không biết, trong khi `items: []` thể hiện danh sách đã biết nhưng hiện không có phần tử. Contract cần xác định trường hợp nào hợp lệ.

### 5.3. Số tiền và số thực

Không so sánh số tiền bằng floating-point nếu API biểu diễn số thập phân chính xác. Dùng decimal type hoặc so sánh chuỗi/BigDecimal theo contract.

Ví dụ JSON:

~~~json
{
  "currency": "VND",
  "total": 180000,
  "discount": 20000
}
~~~

Nếu API trả số nguyên đơn vị nhỏ nhất, test phải hiểu đơn vị đó. Nếu trả decimal string, không parse sang double rồi so sánh bằng equality tùy tiện.

### 5.4. Error body

Error response nên có mã lỗi ổn định để client xử lý. Có thể dùng Problem Details theo RFC 9457 với media type `application/problem+json`, các thuộc tính phổ biến như `type`, `title`, `status`, `detail` và `instance`.

Test cần kiểm tra:

- HTTP status đúng.
- Content-Type là Problem Details nếu contract quy định.
- `status` trong body khớp HTTP status khi trường này có mặt.
- `type` hoặc error code nhận diện đúng loại lỗi.
- `detail` không làm lộ stack trace, SQL, secret hoặc dữ liệu cá nhân.
- `instance` hoặc request ID hỗ trợ truy vết nếu được cung cấp.

Không nên assert toàn bộ câu chữ detail nếu nội dung có thể được biên tập. Ưu tiên code/type ổn định, các field cần thiết và một số điều kiện an toàn.

### 5.5. Pagination và sorting

Với response danh sách, kiểm tra:

- `items` hoặc `content` có đúng cấu trúc.
- Page/size/totalElements hoặc cursor đúng.
- Thứ tự item theo sort contract.
- Link next/previous nếu API cung cấp.
- Không lặp hoặc bỏ sót item giữa các trang.
- Tổng số và nội dung nhất quán với dữ liệu fixture.

Nếu dữ liệu được thêm đồng thời, pagination theo offset có thể thay đổi kết quả. Test cần dùng dataset cô lập hoặc cursor semantics phù hợp.

## 6. Đối chiếu status, header và body trong một test

Một test response tốt nên thể hiện rõ từng phần cần xác minh và quan hệ giữa chúng.

Ví dụ dùng REST Assured và JUnit:

~~~java
Response response =
    given()
        .contentType("application/json")
        .header("Idempotency-Key", idempotencyKey)
        .body(createOrderRequest)
    .when()
        .post("/orders");

assertEquals(201, response.statusCode());
assertTrue(response.getContentType().contains("application/json"));

String orderId = response.jsonPath().getString("id");
assertNotNull(orderId);
assertEquals("CREATED", response.jsonPath().getString("status"));
assertEquals(180000, response.jsonPath().getInt("total"));

String location = response.getHeader("Location");
assertNotNull(location);
assertTrue(location.endsWith("/orders/" + orderId));
~~~

Đây là ví dụ minh họa; cần có fixture, imports và client configuration phù hợp với dự án. Các giá trị expected phải đến từ yêu cầu hoặc test data đã định nghĩa.

### 6.1. Tổ chức assertion theo lớp

Có thể chia assertion thành các nhóm:

- Transport: status và header.
- Representation: body schema và field.
- Business: trạng thái, số tiền, quy tắc nghiệp vụ.
- Side effect: database, event và tích hợp.
- Traceability: request ID và correlation ID.

Cách nhóm giúp report dễ triage. Không gom các bước phụ thuộc vào một nhóm assertion nếu lỗi ở bước trước khiến bước sau không thể thực hiện an toàn.

### 6.2. Xác minh ID xuyên suốt

Sau khi lấy ID từ body:

1. So sánh với ID trong Location.
2. Query resource qua GET endpoint.
3. Xác minh record trong database nếu test có quyền và mục tiêu yêu cầu.
4. Kiểm tra event/message có cùng resource ID.
5. Kiểm tra correlation ID nối được request với log và event.

Một response đúng hình thức nhưng các ID không khớp là defect về tính nhất quán.

## 7. Kiểm tra tác dụng phụ trong hệ thống

Side effect là thay đổi hoặc hành động phát sinh do request. Có thể nằm trong database hoặc hệ thống khác.

### 7.1. Các loại side effect phổ biến

| Side effect | Ví dụ | Bằng chứng |
|---|---|---|
| Database write | Tạo order, cập nhật balance | Query bằng ID/run namespace |
| Event publish | OrderCreated, PaymentAuthorized | Event envelope và correlation ID |
| Queue message | Job được đưa vào queue | Message metadata hoặc consumer observation |
| Audit record | Ghi lịch sử thay đổi | Audit row và actor |
| Notification | Gửi email/SMS/push | Sandbox sink hoặc notification record |
| External API | Gọi payment/shipping provider | Mock server, sandbox transaction ID |
| Cache update | Invalidate hoặc refresh cache | Cache state hoặc response tiếp theo |
| File/object storage | Tạo invoice PDF | Object ID, checksum, metadata |
| Scheduled job | Tạo tác vụ nền | Job record và trạng thái xử lý |

Không phải mọi side effect đều cần kiểm tra ở mọi test. Chọn các tác dụng phụ thuộc contract của endpoint và rủi ro cần kiểm soát.

### 7.2. Xác minh database state

Nếu API trả 201 nhưng không tạo record, response và persistence không nhất quán. Nếu API trả 400 nhưng đã tạo record, request lỗi có thể để lại dữ liệu dở dang.

Để kiểm tra:

- Dùng ID duy nhất cho mỗi test.
- Query đúng schema/tenant.
- Kiểm tra trạng thái và các trường quan trọng.
- Xác nhận số lượng record.
- Dùng transaction/connection độc lập nếu cần xác minh commit.
- Cleanup theo quyền sở hữu của test.

Với HTTP integration test, transaction của test thường không bao quanh transaction phía server. Không dựa vào rollback của test client để xóa dữ liệu server đã commit.

### 7.3. Xác minh event và message

Nếu endpoint cần phát event, kiểm tra:

- Event type và schema version.
- Aggregate/resource ID.
- Event ID duy nhất.
- Correlation ID hoặc causation ID.
- Timestamp và sequence/version nếu có.
- Payload đúng với trạng thái nghiệp vụ đã commit.
- Event chỉ được phát khi điều kiện contract đạt.
- Không phát event trùng ngoài chính sách idempotency.

Nếu hệ thống dùng transactional outbox, test có thể xác minh outbox row được ghi cùng transaction với business data. Một test khác có thể xác minh publisher chuyển outbox record thành message. Tách các ranh giới này giúp xác định lỗi ở bước ghi dữ liệu hay bước phát message.

### 7.4. Side effect và atomicity

Một API có thể cập nhật database rồi thất bại khi gửi message. Nếu contract yêu cầu hai hành động nhất quán, hệ thống cần cơ chế như transactional outbox, retry hoặc bù trừ.

Test nên xác minh trạng thái sau lỗi:

- Business data có bị commit không?
- Outbox record có được tạo không?
- Message có thể được publish lại không?
- Client retry có tạo duplicate không?
- Có trạng thái trung gian cần được phục hồi không?

Không giả định database transaction có thể rollback email, HTTP call hoặc message đã được broker chấp nhận. Những hệ thống này cần cơ chế điều phối riêng.

## 8. Đối chiếu tác dụng phụ với response trong API đồng bộ

API đồng bộ thường trả kết quả sau khi hoàn tất phần xử lý chính theo contract. Tuy nhiên, một số side effect có thể chạy sau response. Test phải biết chính xác điểm nào được cam kết hoàn tất.

### 8.1. Xác định completion boundary

Ví dụ endpoint tạo order có thể cam kết:

- Order đã được ghi database.
- Outbox event đã được ghi trong cùng transaction.
- Email confirmation sẽ được gửi bất đồng bộ sau đó.

Trong trường hợp này, response 201 có thể bảo đảm order và outbox record đã được commit, nhưng không nhất thiết email đã đến inbox. Test nên xác minh order/outbox đồng bộ, còn email dùng test riêng hoặc sandbox sink với điều kiện eventual.

### 8.2. Kiểm tra thứ tự side effect

Nếu contract yêu cầu order được commit trước khi phát OrderCreated, test cần xác minh consumer không nhìn thấy event tham chiếu tới order chưa tồn tại. Có thể dùng event consumer test, outbox record hoặc trace để xác định thứ tự.

Không dùng sleep cố định để chờ side effect nếu có thể poll theo trạng thái hoặc chờ event với timeout hữu hạn.

### 8.3. Test âm cho request lỗi

Ví dụ request thiếu trường bắt buộc:

- Status trả 400/422 theo contract.
- Body có error code đúng.
- Content-Type đúng.
- Không tạo order.
- Không trừ tồn kho.
- Không ghi audit thành công nếu policy không yêu cầu.
- Không phát event OrderCreated.

Test âm cần query side effect bằng run ID hoặc test data riêng để không nhầm dữ liệu có sẵn.

## 9. Kiểm tra API bất đồng bộ

### 9.1. Accepted không đồng nghĩa completed

API bất đồng bộ thường tiếp nhận request, tạo job hoặc message rồi trả response trước khi công việc hoàn tất.

Ví dụ:

~~~http
POST /reports
HTTP/1.1
202 Accepted
Content-Type: application/json
Location: /jobs/job-100
~~~

~~~json
{
  "jobId": "job-100",
  "status": "QUEUED"
}
~~~

Response xác nhận yêu cầu đã được chấp nhận theo contract. Nó không chứng minh report đã được tạo hoặc gửi notification.

### 9.2. Trạng thái job

Một job có thể đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> RETRYING
    RETRYING --> RUNNING
    RETRYING --> FAILED
    COMPLETED --> [*]
    FAILED --> [*]
~~~

Tên trạng thái và chuyển tiếp phụ thuộc API. Một số hệ thống có CANCELLED, EXPIRED hoặc PARTIALLY_COMPLETED. Contract cần định nghĩa trạng thái terminal và side effect tương ứng.

### 9.3. Polling trạng thái có giới hạn

Nếu API cung cấp monitor URL, client có thể poll để theo dõi:

1. Gửi request tạo job.
2. Xác nhận 202 và job ID.
3. Lấy URL theo dõi từ body hoặc Location.
4. Poll theo khoảng thời gian có giới hạn.
5. Dừng khi job đạt trạng thái terminal.
6. Xác minh side effect sau trạng thái hoàn tất.

Ví dụ với Awaitility:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Response status = given().get(statusUrl);
        assertEquals(200, status.statusCode());
        assertEquals("COMPLETED", status.jsonPath().getString("status"));
    });
~~~

Đây là ví dụ minh họa. Cần cấu hình timeout theo SLA và tốc độ xử lý thực tế của hệ thống. Khi timeout, lưu trạng thái cuối, job ID và correlation ID để điều tra; không chỉ báo “test timeout”.

### 9.4. Xác minh side effect sau khi job hoàn tất

Sau khi job đạt COMPLETED, kiểm tra kết quả mà contract cam kết:

- File/report tồn tại và có metadata đúng.
- Database record có trạng thái hoàn tất.
- Event kết quả được phát.
- Notification được ghi nhận trong sink test.
- Job record tham chiếu đúng output.
- Resource ID trong kết quả khớp với request.

Nếu job status COMPLETED được cập nhật trước khi output sẵn sàng, API có thể có race condition. Contract cần xác định COMPLETED có nghĩa là toàn bộ output đã có thể truy cập hay chỉ worker đã hoàn tất bước xử lý.

### 9.5. Job thất bại

Nếu job FAILED:

- Kiểm tra status endpoint và error code.
- Xác minh error detail không lộ nội bộ.
- Kiểm tra dữ liệu trung gian có được cleanup hoặc giữ lại theo policy.
- Xác minh không phát event success.
- Kiểm tra retry count và trạng thái cuối.
- Lưu worker log và correlation ID.

Job FAILED không nhất thiết có nghĩa không có side effect. Có thể một bước đã commit trước khi bước sau thất bại. Test cần biết contract cho phép partial result hay yêu cầu rollback/compensation.

## 10. Callback, webhook và message consumer

### 10.1. Callback và webhook

Một API có thể trả 202 rồi gửi callback khi xử lý xong. Test cần xác minh:

- Callback được gửi tới endpoint test/sandbox.
- Signature hoặc authentication hợp lệ.
- Payload có job ID/resource ID đúng.
- Callback chỉ được gửi theo số lần retry và chính sách quy định.
- Consumer xử lý callback idempotent.
- Callback lỗi có được retry hoặc đưa vào dead-letter queue theo policy.

Không dùng endpoint public thật trong test nếu có nguy cơ gửi dữ liệu hoặc thông báo ra bên ngoài. Dùng mock server, callback receiver nội bộ hoặc sandbox.

### 10.2. Message consumer

Nếu API đưa message vào broker, test có thể xác minh:

- Message được publish vào đúng topic/queue.
- Key, headers và schema đúng.
- Correlation ID được giữ.
- Consumer nhận message và cập nhật trạng thái.
- Ack/nack và retry tuân thủ contract.
- Message trùng không tạo side effect trùng.

At-least-once delivery có thể khiến consumer nhận cùng message nhiều lần. Test cần kiểm tra idempotency của consumer, không giả định broker chỉ giao một lần.

### 10.3. Dead-letter và retry

Khi message không xử lý được, hệ thống có thể retry rồi chuyển vào dead-letter queue. Test cần xác định:

- Số lần retry tối đa.
- Khoảng backoff.
- Lỗi nào retry được và lỗi nào không.
- Trạng thái job khi retry hết.
- Metadata giữ lại trong dead-letter message.
- Cách replay an toàn.

Không assert thời điểm retry tuyệt đối nếu scheduler có độ trễ; kiểm tra số attempt, trạng thái và giới hạn theo contract.

## 11. Idempotency và request retry

### 11.1. Vì sao cần kiểm tra idempotency?

Client có thể gửi lại request do timeout, mất response hoặc retry tự động. Nếu server đã xử lý request đầu nhưng response bị mất, request thứ hai có thể tạo duplicate nếu API không có cơ chế idempotency.

Một số API dùng `Idempotency-Key` hoặc request token. Quy tắc cụ thể phải được ghi trong contract.

### 11.2. Test cùng idempotency key

Với cùng key và cùng payload, test có thể kỳ vọng:

- Không tạo thêm tài nguyên.
- Response thứ hai trả lại kết quả đã lưu hoặc trạng thái tương đương theo contract.
- Resource ID nhất quán.
- Chỉ có một business operation.
- Event hoặc message không bị nhân đôi ngoài chính sách.

### 11.3. Cùng key nhưng payload khác

Nếu client tái sử dụng key với payload khác, API có thể trả 409 Conflict hoặc lỗi contract khác. Test cần xác minh request thứ hai không ghi đè kết quả đầu và không tạo thêm side effect.

### 11.4. Retry sau timeout không rõ kết quả

Nếu client timeout, không thể biết chắc server đã xử lý hay chưa. Quy trình kiểm thử:

1. Gửi request với idempotency key.
2. Mô phỏng mất response hoặc timeout ở client.
3. Gửi lại cùng request và cùng key.
4. Xác minh chỉ có một business resource.
5. Kiểm tra số event/message và trạng thái cuối.
6. Đối chiếu request ID, idempotency key và correlation ID.

Không dùng hai key khác nhau nếu mục tiêu là kiểm tra retry idempotent của cùng một operation.

## 12. Thiết kế test âm và kiểm tra không có side effect

Test âm không chỉ xác nhận error status. Nó cần chứng minh hệ thống không thực hiện các hành động bị cấm.

| Trường hợp | Response kỳ vọng | Side effect cần kiểm tra |
|---|---|---|
| Thiếu field bắt buộc | 400/422 theo contract | Không tạo record |
| Token không hợp lệ | 401 | Không thực hiện nghiệp vụ |
| Không đủ quyền | 403 | Không đọc/ghi tài nguyên trái phép |
| Resource không tồn tại | 404 | Không tạo resource thay thế |
| Trạng thái không cho phép | 409 | Không đổi trạng thái |
| Media type sai | 415 | Không xử lý payload |
| Rate limit | 429 | Không tạo operation ngoài policy |
| Dependency lỗi trước commit | 5xx hoặc trạng thái theo contract | Không để lại dữ liệu dở dang ngoài ý muốn |

### 12.1. Kiểm tra trạng thái trước và sau

Để xác nhận không có side effect, lấy baseline trước request:

- Count bản ghi theo test namespace.
- Trạng thái resource.
- Outbox/event count theo correlation ID.
- Message count hoặc test consumer observation.
- Audit entry liên quan.
- External call count từ mock server.

Sau request, so sánh với baseline và chỉ kiểm tra phạm vi thuộc test. Không dùng count toàn bảng trong môi trường chia sẻ vì test khác có thể ghi đồng thời.

### 12.2. Phân biệt không có side effect với side effect bị trễ

Với hệ thống bất đồng bộ, không thấy event ngay sau response không chứng minh event không được phát. Test phải chờ trong giới hạn hợp lý hoặc quan sát outbox/job state theo contract.

Đối với test âm, xác định rõ request lỗi có được enqueue trước khi validation hoàn tất hay không. Nếu contract cấm side effect, kiểm tra sau một khoảng đồng bộ có kiểm soát và bằng chứng từ queue/outbox.

## 13. Tránh flaky test trong kiểm tra bất đồng bộ

### 13.1. Không dùng sleep cố định như bằng chứng hoàn tất

Ví dụ yếu:

~~~java
void waitsForJob() throws InterruptedException {
Thread.sleep(5000);
assertEquals("COMPLETED", jobRepository.findById(jobId).get().status());
}
~~~

Job có thể hoàn tất trong 100 ms hoặc cần hơn 5 giây. Sleep cố định làm test chậm khi job nhanh và flaky khi job chậm.

Ưu tiên poll trạng thái theo điều kiện với timeout hữu hạn, ghi nhận thời gian và trạng thái quan sát được.

### 13.2. Timeout phải dựa trên SLA

Đặt timeout theo loại test và môi trường. Smoke test có thể có giới hạn ngắn; integration test phụ thuộc queue hoặc external sandbox có thể cần giới hạn dài hơn. Ghi rõ:

- Timeout tổng.
- Poll interval.
- Số lần retry của worker nếu có.
- Thời gian xử lý dự kiến.
- Trạng thái cuối khi timeout.

Không tăng timeout liên tục chỉ để làm test pass nếu nguyên nhân là deadlock, queue backlog hoặc worker bị treo.

### 13.3. Dữ liệu và correlation ID riêng

Mỗi test nên dùng resource ID, idempotency key và correlation ID riêng. Điều này giúp:

- Tách message của test khỏi message khác.
- Tránh consumer xử lý nhầm dữ liệu.
- Tránh một test dọn dữ liệu của test khác.
- Truy vết request qua API, database, broker và worker.
- Xác định duplicate event trong một operation.

### 13.4. Đồng bộ test với consumer

Nếu test đọc message từ broker, cần consumer test hoặc test harness có cơ chế chờ message theo correlation ID. Tránh poll queue chung rồi lấy message đầu tiên vì nó có thể thuộc test khác.

Sau khi xác minh, ack hoặc cleanup message theo cơ chế test; không làm mất message cần cho consumer production-like nếu đang dùng shared environment.

## 14. Ví dụ end-to-end: tạo đơn hàng và phát event

Giả sử endpoint `POST /orders` tạo order, ghi outbox event và trả 201 Created.

### 14.1. Expected contract

- Status: 201.
- Content-Type: application/json.
- Location: `/orders/{orderId}`.
- Body có ID, trạng thái CREATED và tổng tiền.
- Database có đúng order trong test namespace.
- Outbox có một OrderCreated event cho order ID đó.
- Event có correlation ID khớp request.
- Không phát event nếu validation thất bại.

### 14.2. Thực thi và xác minh response

~~~java
String correlationId = UUID.randomUUID().toString();

Response response =
    given()
        .contentType("application/json")
        .header("X-Correlation-ID", correlationId)
        .body(request)
    .when()
        .post("/orders");

assertEquals(201, response.statusCode());

String orderId = response.jsonPath().getString("id");
assertNotNull(orderId);
assertEquals("CREATED", response.jsonPath().getString("status"));

String location = response.getHeader("Location");
assertNotNull(location);
assertTrue(
    location.endsWith("/orders/" + orderId)
);
~~~

### 14.3. Xác minh persistence và event

Sau khi request hoàn tất theo contract:

- Query order bằng order ID và tenant test.
- Xác nhận tổng tiền và trạng thái.
- Query outbox theo aggregate ID hoặc correlation ID.
- Xác nhận event type và schema version.
- Xác nhận chỉ có một event cho operation.
- Nếu publisher bất đồng bộ, chờ message ở test consumer theo correlation ID.

Nếu outbox row được commit cùng order, việc xác minh outbox có thể thực hiện ngay sau response. Việc message đã được broker nhận là một bước khác và cần test riêng hoặc chờ delivery.

### 14.4. Request lỗi

Gửi request thiếu customer ID:

- Kiểm tra status 400/422 theo contract.
- Kiểm tra error code và Content-Type.
- Xác minh không có order.
- Xác minh không có outbox event.
- Xác minh không có inventory reservation.
- Lưu request ID và error trace đã lọc.

## 15. Ví dụ end-to-end: tạo report bất đồng bộ

Giả sử `POST /reports` tiếp nhận yêu cầu và trả 202.

### 15.1. Response ban đầu

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /jobs/job-qa-42
Retry-After: 2
X-Correlation-ID: corr-qa-42
~~~

~~~json
{
  "jobId": "job-qa-42",
  "status": "QUEUED"
}
~~~

Test cần xác nhận:

- Status là 202.
- Content-Type đúng.
- Job ID không rỗng.
- Location trỏ tới đúng job.
- Retry-After parse được nếu contract yêu cầu.
- Correlation ID được giữ hoặc trả theo contract.
- Job record/message được tạo đúng một lần.

### 15.2. Theo dõi job

Poll status URL tới khi COMPLETED hoặc FAILED. Khi COMPLETED, lấy report URL và xác minh:

- Report tồn tại.
- Report thuộc đúng job.
- Nội dung phản ánh input.
- Checksum hoặc metadata hợp lệ nếu contract có.
- Notification/event được phát theo policy.
- Không có duplicate report hoặc notification khi worker retry.

### 15.3. Timeout hoặc job FAILED

Nếu hết timeout:

- Lưu job ID và trạng thái cuối.
- Lưu correlation ID và worker attempt.
- Kiểm tra queue backlog hoặc dependency status.
- Không tự động gửi request tạo job mới bằng key khác.
- Xác định có thể retry job hiện tại hay cần tạo operation mới.

Nếu job FAILED, xác minh error body và side effect dở dang. Job có thể đã tạo file tạm hoặc ghi dữ liệu trung gian; cleanup cần theo owner và TTL.

## 16. Bằng chứng và truy vết

Một defect API cần đủ thông tin để liên kết request với response và side effect.

| Nhóm | Thông tin nên lưu |
|---|---|
| Request | Method, path, sanitized headers, body fixture version |
| Response | Status, sanitized headers, body hoặc body hash |
| Runtime | Build, environment, config set, timestamp |
| Identity | Test ID, run ID, tenant/test namespace |
| Trace | Request ID, correlation ID, trace ID |
| Persistence | Resource ID, state before/after, query reference |
| Async | Job ID, event ID, message ID, worker attempt |
| Timing | Request duration, queue delay, processing duration |
| Result | Expected/actual, side effect count, final state |
| Evidence | Report, logs, trace, screenshot, mock server record |

Không lưu authorization header, cookie, token hoặc thông tin cá nhân nguyên văn. Dùng giá trị đã che hoặc tham chiếu secret an toàn.

### 16.1. Ví dụ test evidence manifest

~~~yaml
run_id: API-ASYNC-TEST-042
test_id: create-report-accepted-and-completed
build: build-1842
environment: integration-test
request:
  method: POST
  path: /reports
  correlation_id: corr-qa-42
  idempotency_key_ref: test-secret-ref-42
response:
  initial_status: 202
  content_type: application/json
  job_id: job-qa-42
  location: /jobs/job-qa-42
async:
  final_status: COMPLETED
  worker_attempts: 1
side_effects:
  job_record: PRESENT
  report_artifact: PRESENT
  completion_event_count: 1
result: PASS
evidence:
  api_report: api-test-report.xml
  worker_log_ref: worker-run-42
  trace_ref: trace-42
~~~

Đây là cấu trúc minh họa. Manifest thật cần chứa giá trị được thu thập từ lần chạy, không suy đoán trạng thái job hoặc số lượng event.

## 17. Tích hợp vào CI/CD và quản lý test suite

### 17.1. Các lớp test phù hợp

- **Contract test:** kiểm tra status, header, body schema và compatibility.
- **API integration test:** kiểm tra endpoint với service và database thật hoặc test container.
- **Component test:** kiểm tra side effect trong phạm vi service, mock dependency ngoài.
- **Async integration test:** kiểm tra queue, worker, polling và event delivery.
- **End-to-end test:** kiểm tra luồng người dùng và các hệ thống tích hợp quan trọng.

Không đưa mọi kiểm tra side effect vào một test end-to-end dài. Tách theo boundary giúp lỗi dễ định vị và test chạy ổn định hơn.

### 17.2. Gate trong pipeline

Pipeline có thể kiểm tra:

1. API schema/contract validation.
2. Status, headers và body assertions.
3. Persistence state và transaction outcome.
4. Event/outbox/message assertions.
5. Async completion trong timeout.
6. Idempotency và duplicate handling.
7. Security headers và dữ liệu lỗi.
8. Artifact/report completeness.

Nếu async worker chưa hoàn tất khi hết timeout, run cần thể hiện rõ timeout/blocked/failed theo policy; không coi 202 ban đầu là pass toàn bộ luồng.

### 17.3. Bảo trì test khi contract thay đổi

Khi API thay đổi:

- Cập nhật OpenAPI/event schema có version.
- Xem xét compatibility với client cũ.
- Cập nhật expected status/header/body.
- Kiểm tra side effect có thay đổi không.
- Cập nhật fixture và test data.
- Kiểm tra retry/idempotency behavior.
- Lưu liên kết giữa contract version, build và test report.

Không sửa assertion chỉ để phù hợp response mới nếu chưa xác nhận thay đổi đó là chủ đích và được phê duyệt.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ assert HTTP status | Body, header hoặc persistence có thể sai | Kiểm tra toàn bộ contract cần thiết |
| Coi business status là HTTP status | Diễn giải sai kết quả nghiệp vụ | Tách hai miền trạng thái |
| Không kiểm tra Location của 201/202 | URL có thể trỏ sai resource/job | Đối chiếu URL với ID trong body |
| Assert toàn bộ header động | Test flaky theo môi trường/thời gian | Kiểm tra format và điều kiện ổn định |
| Parse body mà không kiểm tra Content-Type | Client có thể nhận sai representation | Kiểm tra media type trước khi parse |
| Coi 202 là hoàn tất | Bỏ sót worker failure hoặc side effect chưa xảy ra | Poll trạng thái và xác minh kết quả cuối |
| Sleep cố định để chờ async | Test chậm và flaky | Poll theo điều kiện với timeout |
| Chỉ kiểm tra DB, bỏ qua event | Outbox/publisher có thể lỗi | Kiểm tra đúng boundary event cần xác minh |
| Chỉ kiểm tra event, bỏ qua persistence | Event có thể tham chiếu dữ liệu chưa commit | Đối chiếu resource ID và trạng thái DB |
| Retry không có idempotency key | Tạo duplicate operation | Test cùng key và kiểm tra side effect count |
| Dùng queue chung không lọc correlation | Nhận nhầm message của test khác | Dùng ID riêng và consumer test có filter |
| Không kiểm tra side effect của request lỗi | Dữ liệu dở dang có thể tồn tại | Lấy baseline và xác minh không thay đổi |
| Không lưu correlation ID | Khó nối request với worker/log | Truy vết ID xuyên các thành phần |

## 19. Checklist review API response và side effect

### Response contract

- [ ] HTTP status đúng với tình huống và contract.
- [ ] Content-Type đúng media type.
- [ ] Location trỏ tới đúng resource hoặc job khi được yêu cầu.
- [ ] Retry-After và header điều kiện được kiểm tra khi áp dụng.
- [ ] Header truy vết được giữ theo contract.
- [ ] Body đúng schema, kiểu dữ liệu, enum và trường bắt buộc.
- [ ] Missing, null và empty được phân biệt.
- [ ] Error body không lộ secret, stack trace hoặc dữ liệu nhạy cảm.
- [ ] Body status/error code nhất quán với HTTP status theo contract.

### Side effect

- [ ] Database state trước/sau được xác minh.
- [ ] Resource ID trong response khớp persistence.
- [ ] Event/outbox/message có schema và correlation ID đúng.
- [ ] Side effect count đúng, không duplicate ngoài policy.
- [ ] Request lỗi không tạo side effect trái phép.
- [ ] External integration dùng sandbox/mock phù hợp.
- [ ] Cleanup chỉ tác động dữ liệu thuộc test.

### Async và retry

- [ ] 202 được hiểu là accepted, chưa mặc định completed.
- [ ] Job ID và monitor URL được xác minh.
- [ ] Polling có timeout và điều kiện terminal rõ.
- [ ] Side effect được xác minh sau completion.
- [ ] Worker retry và message redelivery được kiểm tra.
- [ ] Idempotency key được giữ qua client retry.
- [ ] Job FAILED hoặc timeout có bằng chứng và trạng thái dữ liệu rõ.

### Truy vết

- [ ] Run ID, test ID và build được lưu.
- [ ] Request/correlation/trace ID được liên kết.
- [ ] Log và report đã lọc dữ liệu nhạy cảm.
- [ ] Expected/actual và trạng thái side effect được ghi.
- [ ] Defect có đủ bước tái hiện và artifact reference.

## 20. Chỉ số vận hành chất lượng API và async test

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Contract assertion coverage | Mức bao phủ status/header/body theo endpoint | Phát hiện endpoint chỉ được kiểm tra một phần |
| Response-side-effect consistency | Tỷ lệ response khớp trạng thái persistence/event | Tìm lỗi commit hoặc publish |
| Async completion rate | Tỷ lệ job đạt terminal success trong SLA | Theo dõi worker và dependency |
| Async completion latency | Thời gian từ accepted tới completed | Phát hiện queue backlog hoặc xử lý chậm |
| Duplicate side-effect rate | Tần suất tạo trùng khi retry/redelivery | Đánh giá idempotency |
| Orphan job/resource count | Job hoặc resource không có trạng thái kết thúc rõ | Cải thiện timeout, retry và cleanup |
| Negative side-effect violation | Số request lỗi nhưng vẫn tạo thay đổi trái phép | Phát hiện validation/transaction defect |
| Trace correlation completeness | Tỷ lệ run nối được request, DB, event và worker | Cải thiện observability |
| Flaky async test rate | Tỷ lệ test async không ổn định giữa các lần chạy | Rà timing, fixture và polling |

Không tối ưu một chỉ số đơn lẻ. Async completion rate cao không chứng minh response body đúng; contract coverage cao không chứng minh side effect không bị duplicate. Hãy đọc chỉ số cùng bằng chứng theo từng endpoint và luồng nghiệp vụ.

## 21. Nguyên tắc vận hành cần ghi nhớ

- Đối chiếu status, header, body và side effect như các phần của cùng một contract.
- Tách HTTP status khỏi business status.
- Kiểm tra Content-Type, Location, Retry-After và header truy vết khi contract yêu cầu.
- Xác minh body theo schema, kiểu dữ liệu và quy tắc nghiệp vụ.
- Đối chiếu resource ID và correlation ID giữa response, database và event.
- Với request lỗi, xác nhận không có side effect trái phép.
- Hiểu 202 là accepted; theo dõi job tới trạng thái terminal.
- Poll theo điều kiện với timeout hữu hạn, tránh sleep cố định.
- Kiểm tra idempotency khi client retry và consumer nhận message trùng.
- Lưu request/response đã lọc, log, trace và trạng thái side effect.
- Dùng test data riêng để tránh nhiễu giữa các test chạy song song.

Một API chỉ được kiểm chứng đầy đủ khi response mô tả đúng kết quả và các thay đổi phía sau phù hợp với contract. Khi nhóm đối chiếu status, header, body, persistence và luồng bất đồng bộ bằng cùng resource ID và correlation ID, test có thể phát hiện những lỗi mà một assertion status đơn lẻ sẽ bỏ qua, đồng thời cung cấp bằng chứng đủ để điều tra và sửa defect.
