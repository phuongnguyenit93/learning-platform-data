# Status code, error structure và tác dụng phụ

Một API có thể trả đúng mã HTTP nhưng vẫn vi phạm hợp đồng vì body sai cấu trúc, thông báo lỗi không ổn định hoặc dữ liệu đã bị thay đổi ngoài dự kiến. Ngược lại, body có vẻ hợp lý nhưng status code sai có thể khiến client retry nhầm, hiển thị sai thông báo hoặc xử lý một thao tác chưa hoàn tất như thể đã thành công. Vì vậy, khi thiết kế test cho API, cần xem **status code, error structure và side effects (tác dụng phụ)** như ba phần liên quan của cùng một hợp đồng phản hồi.

Status code mô tả kết quả xử lý ở mức giao thức HTTP. Error structure cung cấp thông tin có cấu trúc để client hiểu và xử lý lỗi. Side effects cho biết request đã làm thay đổi trạng thái hệ thống, phát sự kiện, gọi dịch vụ ngoài hoặc tạo tác vụ nào hay chưa. Một test API tốt xác minh cả ba theo quy tắc đã công bố, đồng thời kiểm tra header, dữ liệu và khả năng retry khi cần.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này giúp chuyển hợp đồng API và quy tắc nghiệp vụ thành test case có request, expected status, expected body, expected headers, trạng thái dữ liệu và bằng chứng truy vết. Các ví dụ dùng HTTP API phổ biến; dự án cần đối chiếu chính xác với OpenAPI, hợp đồng tích hợp và chính sách nghiệp vụ đã được phê duyệt.

## 1. Hợp đồng phản hồi API gồm những gì?

Một phản hồi API không chỉ là một con số status. Để đánh giá đúng hành vi, cần xem toàn bộ response và những thay đổi xảy ra trong hệ thống.

Các thành phần thường cần kiểm tra:

- **HTTP status code:** kết quả xử lý ở mức giao thức.
- **Headers:** metadata như Content-Type, Location, Allow, WWW-Authenticate, Retry-After, ETag và Cache-Control.
- **Response body:** dữ liệu thành công hoặc cấu trúc lỗi.
- **Domain state:** trạng thái đơn hàng, tài khoản, giao dịch, hồ sơ hoặc tài nguyên liên quan.
- **Side effects:** bản ghi được tạo/cập nhật, sự kiện phát ra, thông báo gửi đi, khoản tiền bị ghi nhận hoặc tài nguyên được giữ.
- **Correlation information:** request ID, trace ID hoặc correlation ID để liên kết log và các dịch vụ.

Ví dụ, API tạo đơn hàng có thể trả **201 Created** và body chứa order ID. Nhưng nếu tồn kho không được giữ theo hợp đồng, hoặc payment intent được tạo hai lần, response vẫn chưa đủ để kết luận request đúng.

### 1.1. Phân biệt status, application error code và business outcome

Ba khái niệm thường bị trộn lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| HTTP status | Kết quả ở mức HTTP | 409 Conflict |
| Application error code | Mã lỗi ổn định do API định nghĩa | ORDER_ALREADY_CONFIRMED |
| Business outcome | Kết quả nghiệp vụ | Đơn đã được xác nhận trước đó |

Một response có thể dùng status 409, application code ORDER_ALREADY_CONFIRMED và message giải thích rằng đơn không còn ở trạng thái cho phép xác nhận.

Client nên dựa vào status và application code theo hợp đồng, không phân tích chuỗi message tự do để quyết định logic. Message có thể được dịch, điều chỉnh cách diễn đạt hoặc cá nhân hóa.

### 1.2. Thành công về HTTP chưa chắc nghiệp vụ đã hoàn tất

202 Accepted cho biết request đã được chấp nhận để xử lý, không có nghĩa công việc nền đã hoàn tất. Một API cũng có thể trả 200 OK cho thao tác truy vấn trạng thái đang chờ.

Test phải dựa vào ý nghĩa status và hợp đồng cụ thể. Không được giả định mọi response 2xx đều đồng nghĩa với dữ liệu nghiệp vụ đã đạt trạng thái cuối.

## 2. Các nhóm HTTP status code

Status code được chia thành năm nhóm. Nhóm mã giúp client hiểu loại phản hồi, nhưng test vẫn cần kiểm tra mã cụ thể và các header/body đi kèm.

| Nhóm | Ý nghĩa tổng quát | Cách nhìn khi thiết kế test |
|---|---|---|
| 1xx | Thông tin, request đang tiếp tục | Thường do giao thức hoặc server xử lý; ít gặp trong test API nghiệp vụ thông thường |
| 2xx | Request được tiếp nhận hoặc xử lý thành công theo ngữ nghĩa của mã | Xác minh đúng loại thành công và trạng thái tài nguyên |
| 3xx | Cần hành động tiếp theo hoặc chuyển hướng | Kiểm tra Location và chính sách redirect |
| 4xx | Request có vấn đề hoặc không được chấp nhận trong ngữ cảnh hiện tại | Kiểm tra lỗi phía client, quyền, trạng thái và validation |
| 5xx | Server hoặc thành phần trung gian không thể hoàn thành request | Kiểm tra lỗi nội bộ, dependency, retry và tính nhất quán dữ liệu |

Không nên chỉ kiểm tra “status thuộc nhóm 2xx” hoặc “status thuộc nhóm 4xx” nếu hợp đồng yêu cầu mã cụ thể. 201 và 202 có ý nghĩa khác nhau; 401 và 403 cũng không thể thay thế tùy tiện.

## 3. Các status thành công thường gặp

### 3.1. 200 OK

Dùng khi request được xử lý thành công và response thường mang representation của kết quả. Có thể gặp với GET, cập nhật tài nguyên hoặc thao tác nghiệp vụ trả body theo hợp đồng.

Test cần xác minh:

- Body có schema và dữ liệu đúng.
- Header Content-Type phù hợp.
- Tài nguyên có trạng thái mong đợi.
- Tác dụng phụ chỉ xảy ra theo chính sách.
- Không có dữ liệu ngoài phạm vi quyền.

Không mặc định mọi request thành công đều phải trả 200.

### 3.2. 201 Created

Dùng khi request tạo ra một hoặc nhiều tài nguyên theo ngữ nghĩa API.

Test nên xác minh:

- Tài nguyên mới thực sự tồn tại.
- ID được trả về khớp tài nguyên đã tạo.
- Body có representation hoặc thông tin định vị theo hợp đồng.
- Header Location được trả khi hợp đồng yêu cầu hoặc thiết kế API quy định.
- Các liên kết và trạng thái ban đầu đúng.
- Tài nguyên không bị tạo trùng ngoài dự kiến.

Ví dụ response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/ORD-1042
~~~

~~~json
{
  "id": "ORD-1042",
  "status": "PENDING_PAYMENT",
  "total": 250000
}
~~~

Test không nên chỉ xác nhận status 201; cần truy vấn hoặc kiểm tra nguồn dữ liệu phù hợp để xác nhận tài nguyên đã được tạo đúng.

### 3.3. 202 Accepted

Dùng khi request đã được chấp nhận nhưng xử lý chưa hoàn tất. Thường gặp với tác vụ bất đồng bộ, import dữ liệu, tạo báo cáo hoặc xử lý nghiệp vụ dài.

Test cần xác minh:

- Request được ghi nhận hoặc đưa vào hàng đợi theo hợp đồng.
- Response mô tả trạng thái tiếp nhận.
- Có job ID hoặc URL theo dõi nếu API quy định.
- Chưa khẳng định kết quả cuối khi tác vụ chưa hoàn tất.
- Khi tác vụ chạy xong, trạng thái và kết quả cuối đúng.
- Retry hoặc gửi trùng không tạo nhiều job nếu hợp đồng yêu cầu idempotency.

Ví dụ:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/jobs/JOB-9001
~~~

~~~json
{
  "jobId": "JOB-9001",
  "status": "QUEUED",
  "statusUrl": "/api/jobs/JOB-9001"
}
~~~

202 vẫn có side effect: hệ thống có thể đã tạo job hoặc ghi nhận yêu cầu. Vì vậy, không được dùng quy tắc “2xx là không có tác dụng phụ” hoặc “chưa hoàn tất nên không có gì được ghi”.

### 3.4. 204 No Content

Dùng khi request thành công nhưng không trả nội dung response. Test cần xác minh:

- Status đúng là 204.
- Response không có body.
- Hành động đã xảy ra theo hợp đồng.
- Header không mâu thuẫn với việc không có representation.
- Tài nguyên hoặc trạng thái sau thao tác đúng.

Ví dụ DELETE có thể trả 204 khi xóa thành công. Nếu API quy định trả body, status phù hợp có thể khác. Không chấp nhận body ngoài hợp đồng chỉ vì client library vẫn đọc được.

### 3.5. 206 Partial Content

Có thể gặp khi client yêu cầu một phần representation bằng Range. Test cần xác minh status, Content-Range, kích thước và nội dung byte theo hợp đồng. Đây là trường hợp giao thức cụ thể; không nên xem 206 như một response thành công thông thường cho endpoint JSON nghiệp vụ.

## 4. Các status lỗi phía client thường gặp

### 4.1. 400 Bad Request

Thường dùng khi request không hợp lệ ở mức cú pháp hoặc cấu trúc, chẳng hạn JSON hỏng, tham số không thể parse hoặc request không đáp ứng yêu cầu cơ bản của API.

Test nên xác minh:
- Parser từ chối payload sai.
- Error structure đúng.
- Không tạo tài nguyên hoặc thực hiện nghiệp vụ khi request bị từ chối trước xử lý.
- Không lộ stack trace hoặc chi tiết nội bộ.

Một số API dùng 400 cho nhiều dạng validation. Hãy theo hợp đồng thay vì áp đặt một quy ước duy nhất cho mọi dự án.

### 4.2. 401 Unauthorized

Dùng khi request chưa được xác thực hoặc thông tin xác thực không hợp lệ. Tên gọi có chữ Unauthorized nhưng về ngữ nghĩa thường liên quan đến authentication.

Test các trường hợp:
- Không có credential.
- Token sai chữ ký.
- Token hết hạn.
- Token sai audience hoặc issuer.
- Token bị thu hồi nếu hệ thống hỗ trợ.
- Credential có định dạng không hợp lệ.

Theo HTTP semantics, response 401 cần có header WWW-Authenticate phù hợp với cơ chế xác thực được sử dụng. Test cần kiểm tra header này khi áp dụng.

### 4.3. 403 Forbidden

Dùng khi server hiểu request nhưng từ chối thực hiện. Một tình huống phổ biến là người dùng đã xác thực nhưng không có quyền.

Test cần phân biệt:
- Chưa xác thực.
- Đã xác thực nhưng thiếu quyền.
- Có quyền với tài nguyên này nhưng không có quyền với tài nguyên khác.
- Quyền vừa bị thu hồi.
- Người dùng thuộc tenant khác.

Một số hệ thống cố ý trả 404 để không tiết lộ sự tồn tại của tài nguyên. Nếu chính sách bảo mật quy định như vậy, test cần kiểm tra cả status và việc không rò rỉ dữ liệu.

### 4.4. 404 Not Found

Dùng khi tài nguyên không tồn tại hoặc server không muốn tiết lộ rằng tài nguyên có tồn tại.

Test nên xác minh:
- ID không tồn tại.
- Tài nguyên đã bị xóa hoặc không còn truy cập được.
- Tài nguyên ngoài phạm vi tenant nếu chính sách che giấu dùng 404.
- Error body không vô tình chứa tên, ID hoặc metadata nhạy cảm.

Không nên chỉ kiểm tra 404; cần xác minh không có side effect như tạo bản ghi phụ hoặc ghi nhận một thao tác thành công.

### 4.5. 405 Method Not Allowed

Dùng khi method không được hỗ trợ cho resource. Response cần thể hiện method được phép qua header Allow.

Test có thể gửi POST đến endpoint chỉ hỗ trợ GET, hoặc DELETE đến resource chỉ cho phép đọc. Xác minh:
- Status 405.
- Header Allow liệt kê các method được hỗ trợ theo hợp đồng.
- Không có tác dụng phụ từ method bị từ chối.

### 4.6. 409 Conflict

Dùng khi request xung đột với trạng thái hiện tại của resource hoặc quy tắc đồng thời.

Ví dụ:
- Xác nhận một đơn đã được xác nhận.
- Tạo tài nguyên có khóa duy nhất đã tồn tại.
- Cập nhật dữ liệu với version cũ.
- Thao tác không hợp lệ ở trạng thái hiện tại.

Test cần xác minh trạng thái trước và sau, error code, thông tin xung đột và việc không áp dụng cập nhật một phần nếu hợp đồng yêu cầu từ chối toàn bộ.

### 4.7. 412 Precondition Failed

Dùng khi điều kiện tiên quyết trong request không thỏa, thường liên quan đến conditional request như If-Match hoặc ETag.

Test có thể:
- Gửi If-Match với ETag hiện tại và xác minh cập nhật thành công.
- Gửi ETag cũ và xác minh 412.
- Kiểm tra tài nguyên không bị ghi đè khi precondition fail.

Không nhầm 412 với 409: 412 nói đến precondition trong request không đạt; 409 mô tả xung đột với trạng thái hiện tại theo ngữ nghĩa API.

### 4.8. 415 Unsupported Media Type

Dùng khi server từ chối định dạng nội dung request. Test các Content-Type không được hỗ trợ, thiếu Content-Type khi bắt buộc hoặc định dạng không tương thích. Xác minh lỗi rõ ràng và không xử lý dữ liệu một phần.

### 4.9. 422 Unprocessable Content

Dùng khi nội dung request có cú pháp hợp lệ nhưng không thể xử lý theo ngữ nghĩa. Ví dụ JSON parse được nhưng một trường vi phạm quy tắc nghiệp vụ hoặc validation.

Ranh giới giữa 400 và 422 phụ thuộc quy ước API. Điều quan trọng là hợp đồng phải nhất quán và test phải xác minh đúng mã đã công bố.

### 4.10. 429 Too Many Requests

Dùng khi client vượt giới hạn tần suất hoặc quota request.

Test cần xác minh:
- Status 429.
- Error code ổn định.
- Header Retry-After nếu API cung cấp.
- Thời gian hoặc quota còn lại nếu hợp đồng công bố.
- Request bị giới hạn không thực hiện side effect nghiệp vụ.
- Sau khoảng chờ hoặc khi quota được khôi phục, request có thể được xử lý.

Nếu rate limit áp dụng theo user, API key, IP hoặc tenant, test phải dùng đúng danh tính và phạm vi giới hạn.

## 5. Các status lỗi phía server và gateway

### 5.1. 500 Internal Server Error

Dùng cho lỗi bất ngờ phía server khiến request không thể hoàn thành. Test cần xác minh:
- Response có cấu trúc lỗi theo hợp đồng.
- Không lộ stack trace, SQL, đường dẫn nội bộ hoặc secret.
- Correlation ID có thể dùng để tra log nếu API hỗ trợ.
- Dữ liệu không ở trạng thái dở dang ngoài chính sách.
- Lỗi được ghi log ở mức phù hợp.

Không nên cố định nội dung message kỹ thuật trong test nếu message đó không thuộc hợp đồng công khai.

### 5.2. 502 Bad Gateway

Có thể dùng khi gateway hoặc proxy nhận phản hồi không hợp lệ từ upstream. Test nên mô phỏng upstream trả dữ liệu sai giao thức, response hỏng hoặc lỗi mà gateway không thể xử lý theo hợp đồng.

Cần xác minh:
- Client nhận status và error structure phù hợp.
- Thông tin nội bộ của upstream không bị lộ.
- Trạng thái giao dịch và các side effect được xử lý nhất quán.
- Log có correlation ID để truy vết qua gateway và upstream.

### 5.3. 503 Service Unavailable

Dùng khi server tạm thời không thể xử lý request, ví dụ quá tải hoặc bảo trì. Test có thể kiểm tra:
- Status 503.
- Retry-After nếu được cung cấp.
- Client không retry quá mức hoặc gây bão request.
- Request có được xếp hàng hay bị từ chối theo chính sách.
- Khi dependency phục hồi, request tiếp theo được xử lý đúng.

### 5.4. 504 Gateway Timeout

Dùng khi gateway không nhận được phản hồi kịp thời từ upstream. Timeout tạo ra tình huống khó: client không biết upstream đã thực hiện side effect trước khi timeout hay chưa.

Test cần kiểm tra:
- Response timeout theo hợp đồng.
- Trạng thái giao dịch có thể xác định hoặc có API tra cứu.
- Retry không tạo giao dịch trùng.
- Các tác vụ đã được ghi nhận trước timeout được xử lý theo chính sách.
- Không khẳng định “không có side effect” chỉ vì client nhận 504.

## 6. Chọn status code nhất quán theo hợp đồng

Status code cần phản ánh ngữ nghĩa của thao tác và được dùng nhất quán giữa các endpoint. Không nên dùng một mã duy nhất cho mọi lỗi hoặc đổi mã tùy theo cách implementation xử lý nội bộ.

### 6.1. Bảng gợi ý status và mục tiêu test

| Tình huống | Status thường gặp | Điều cần xác minh |
|---|---:|---|
| Đọc dữ liệu thành công | 200 | Body và quyền truy cập |
| Tạo tài nguyên | 201 | Tài nguyên mới, ID và Location nếu có |
| Tiếp nhận tác vụ nền | 202 | Job được ghi nhận, chưa coi là hoàn tất |
| Thành công không có body | 204 | Không có body, side effect đúng |
| Request sai cú pháp | 400 | Parse fail, error schema, không ghi dữ liệu |
| Chưa xác thực | 401 | Credential và WWW-Authenticate |
| Thiếu quyền | 403 | Không truy cập hoặc thay đổi dữ liệu |
| Không tìm thấy/che giấu resource | 404 | Không rò rỉ và không tạo side effect |
| Method không hỗ trợ | 405 | Allow header và không thực hiện thao tác |
| Xung đột trạng thái | 409 | Trạng thái giữ đúng hoặc conflict được xử lý |
| Precondition không đạt | 412 | Không ghi đè dữ liệu |
| Media type không hỗ trợ | 415 | Từ chối định dạng |
| Nội dung không xử lý được | 422 | Validation và error details |
| Vượt rate limit | 429 | Retry policy và quota |
| Lỗi nội bộ | 500 | Error body an toàn và trạng thái nhất quán |
| Upstream response lỗi | 502 | Gateway error và trace |
| Tạm thời không sẵn sàng | 503 | Retry-After và phục hồi |
| Upstream timeout | 504 | Kết quả không chắc chắn và retry an toàn |

Đây là hướng tham khảo. API có thể định nghĩa mapping khác nếu phù hợp HTTP và được công bố rõ trong contract. Test phải theo hợp đồng đã phê duyệt.

### 6.2. Không dùng status để mã hóa mọi chi tiết nghiệp vụ

Một status có thể đại diện cho nhiều trường hợp. Ví dụ 409 có thể là duplicate key hoặc trạng thái không cho phép chuyển tiếp. Application error code giúp client phân biệt các trường hợp đó.

Tránh tạo hàng chục status tùy biến ngoài chuẩn HTTP. Dùng status có ngữ nghĩa phù hợp và mã lỗi ứng dụng ổn định.

## 7. Header là một phần của response contract

Status và body có thể đúng nhưng header sai vẫn khiến client xử lý không đúng.

Các header thường cần kiểm tra:

| Header | Mục đích | Tình huống test |
|---|---|---|
| Content-Type | Kiểu representation | JSON thành công hoặc Problem Details |
| Location | Định vị resource hoặc job | 201 hoặc 202 theo hợp đồng |
| WWW-Authenticate | Thử thách xác thực | 401 |
| Allow | Method được hỗ trợ | 405 |
| Retry-After | Gợi ý thời điểm thử lại | 429, 503 hoặc trường hợp hợp đồng quy định |
| ETag | Version/validator của representation | Conditional request |
| Cache-Control | Chính sách cache | Response nhạy cảm hoặc lỗi xác thực |
| Vary | Header ảnh hưởng representation | Content negotiation hoặc cache theo Accept |

### 7.1. Content-Type và body

Nếu API trả JSON, kiểm tra media type phù hợp. Với Problem Details theo chuẩn, media type thường là application/problem+json. Không chỉ kiểm tra header có chứa chữ “json”; cần xác minh đúng loại nội dung được contract công bố.

### 7.2. Header không được mâu thuẫn với status

Ví dụ:
- 201 trả Location trỏ tới resource vừa tạo nếu contract yêu cầu.
- 405 trả Allow.
- 401 trả WWW-Authenticate phù hợp.
- 204 không có body.
- 429 có Retry-After khi chính sách công bố thời gian chờ.

Không phải mọi header đều bắt buộc cho mọi endpoint. Test cần dựa trên HTTP semantics và contract cụ thể.

## 8. Cấu trúc error response

Error response cần đủ thông tin để client xử lý lỗi mà không phụ thuộc vào việc phân tích message tự do.

Một cấu trúc tốt thường có:
- Mã lỗi ổn định.
- Tiêu đề hoặc nhóm lỗi.
- Mô tả an toàn cho người dùng hoặc client.
- Chi tiết validation khi có.
- Tham chiếu request hoặc trace.
- Thông tin resource hoặc field liên quan nếu được phép công khai.

### 8.1. Dùng Problem Details

RFC 9457 định nghĩa Problem Details cho HTTP APIs. Một response có thể dùng các member tiêu chuẩn như type, title, status, detail, instance và các extension member theo nhu cầu.

Ví dụ:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/api/orders",
  "code": "VALIDATION_FAILED",
  "traceId": "tr-8f41a2",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "MINIMUM_VALUE",
      "message": "Quantity must be at least 1."
    }
  ]
}
~~~

Các member tiêu chuẩn và extension có vai trò khác nhau:
- type: định danh loại vấn đề, thường là URI.
- title: tóm tắt loại vấn đề.
- status: status HTTP được gắn với problem; nếu có, cần nhất quán với response status.
- detail: mô tả cụ thể cho lần xảy ra này.
- instance: định danh occurrence nếu API sử dụng.
- code, traceId, errors: ví dụ extension do API định nghĩa.

Không cần mọi API phải dùng đúng tên extension như ví dụ. Điều quan trọng là schema được công bố và giữ ổn định.

### 8.2. Mã lỗi phải ổn định

Ví dụ:
- VALIDATION_FAILED
- ORDER_NOT_FOUND
- ORDER_STATE_CONFLICT
- PAYMENT_DECLINED
- RATE_LIMIT_EXCEEDED

Client có thể dùng code để chọn hành vi. Không nên đổi code chỉ vì message được biên tập hoặc dịch.

Test nên xác minh:
- Code đúng với tình huống.
- Code không thay đổi giữa các lần chạy cùng điều kiện.
- Code phân biệt các lỗi có hành động xử lý khác nhau.
- Không trả code nội bộ không thuộc contract.

### 8.3. Message và detail

Message cần rõ ràng, nhưng không nên là khóa logic của client. Nếu API hỗ trợ localization, nội dung có thể thay đổi theo locale; code vẫn phải ổn định.

Test nên kiểm tra:
- Có message khi contract yêu cầu.
- Nội dung không rỗng hoặc không gây hiểu nhầm.
- Không chứa dữ liệu bí mật.
- Locale đúng nếu được hỗ trợ.
- Message không tiết lộ chi tiết nội bộ.

Tránh kiểm tra toàn bộ câu văn nếu chỉ cần kiểm tra mã lỗi và một số thuộc tính thiết yếu. Test exact string quá chặt có thể hỏng khi sửa wording dù hợp đồng không đổi.

### 8.4. Không để lộ thông tin nhạy cảm

Error response không nên chứa:
- Stack trace.
- SQL query hoặc connection string.
- Secret, token hoặc credential.
- Đường dẫn nội bộ.
- Thông tin cá nhân không cần thiết.
- Chi tiết cấu hình hạ tầng.
- Nội dung request nhạy cảm.

Có thể trả trace ID để đội vận hành tra log an toàn. Test bảo mật cần kiểm tra cả body, headers và log công khai.

## 9. Cấu trúc lỗi validation nhiều trường

Một request có thể có nhiều field sai. API cần quy định cách trả danh sách lỗi để client có thể hiển thị và sửa từng field.

Ví dụ:

~~~json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "pointer": "/customer/email",
      "code": "INVALID_FORMAT",
      "message": "Email address is invalid."
    },
    {
      "pointer": "/items/0/quantity",
      "code": "MINIMUM_VALUE",
      "message": "Quantity must be at least 1."
    }
  ]
}
~~~

### 9.1. Xác định vị trí field

API có thể dùng:
- JSON Pointer như /customer/email.
- Tên field như customer.email.
- Parameter name cho query hoặc path parameter.
- Mã định danh riêng cho trường.

Test cần xác minh cách biểu diễn thống nhất và đúng với schema. Không nên trộn nhiều định dạng trong cùng một API nếu không có quy ước rõ.

### 9.2. Kiểm tra nhiều lỗi cùng lúc

Test có thể gửi request có nhiều trường sai để xác minh:
- Có phát hiện tất cả lỗi theo contract không.
- Mỗi lỗi có đúng field và code không.
- Không bỏ sót lỗi độc lập.
- Lỗi trùng được xử lý theo chính sách.
- Thứ tự phần tử trong errors có ổn định hay không.

Nếu contract không cam kết thứ tự, test nên so sánh theo tập hoặc khóa field/code thay vì phụ thuộc thứ tự mảng.

### 9.3. Giá trị bị từ chối

Có API trả rejectedValue để client hiển thị dữ liệu sai. Điều này có thể hữu ích nhưng không phù hợp với password, token, số thẻ hoặc dữ liệu nhạy cảm.

Test cần xác minh:
- Chỉ trả giá trị khi contract cho phép.
- Dữ liệu nhạy cảm được che hoặc loại bỏ.
- Không phản chiếu nguyên request chứa secret vào error response.

## 10. Phân biệt lỗi validation, lỗi nghiệp vụ và lỗi hệ thống

Các loại lỗi có thể cần status và cấu trúc khác nhau.

| Loại lỗi | Ví dụ | Kỳ vọng test |
|---|---|---|
| Lỗi cú pháp/parse | JSON thiếu dấu ngoặc | Từ chối request, không xử lý nghiệp vụ |
| Lỗi schema | Trường bắt buộc bị thiếu hoặc sai kiểu | Error gắn với field hoặc cấu trúc |
| Lỗi validation | Số lượng nhỏ hơn 1 | Error code và vị trí field |
| Lỗi nghiệp vụ | Đơn đã đóng nên không thể hủy | Conflict hoặc status theo contract |
| Lỗi xác thực | Token hết hạn | Yêu cầu xác thực lại |
| Lỗi phân quyền | User không có quyền cập nhật | Từ chối, không thay đổi dữ liệu |
| Lỗi dependency | Payment service không phản hồi | Error phù hợp, trạng thái giao dịch nhất quán |
| Lỗi nội bộ | Exception không dự kiến | Error an toàn, có trace để điều tra |

Không nên trả 500 cho mọi lỗi. Lỗi đầu vào hoặc xung đột nghiệp vụ đã được dự đoán cần được biểu diễn theo hợp đồng.

## 11. Side effects là gì?

**Side effect (tác dụng phụ)** là thay đổi hoặc hành động xảy ra ngoài giá trị response trực tiếp của request.

Ví dụ:
- Tạo, cập nhật hoặc xóa bản ghi.
- Thay đổi trạng thái nghiệp vụ.
- Giữ hoặc giải phóng tồn kho.
- Tạo payment intent hoặc ghi ledger.
- Phát event lên message broker.
- Gửi email, SMS hoặc push notification.
- Gọi dịch vụ bên ngoài.
- Tạo job nền.
- Ghi audit record.
- Cập nhật quota hoặc bộ đếm.

Một test chỉ xác minh status và body có thể bỏ sót tác dụng phụ sai. Đặc biệt với lỗi, cần xác định request đã làm gì trước khi trả response.

### 11.1. Phân loại side effects

| Nhóm | Ví dụ | Cách xác minh |
|---|---|---|
| Database | Tạo order, cập nhật status | Query qua repository hoặc test fixture |
| Event | Phát OrderCreated | Kiểm tra event sink hoặc broker test |
| External service | Tạo payment intent | Stub/sandbox và kiểm tra request |
| Notification | Gửi email | Notification sink hoặc mock |
| Inventory | Giữ/giải phóng hàng | Kiểm tra reservation |
| Audit | Ghi người thao tác | Kiểm tra audit record |
| Async job | Đưa tác vụ vào queue | Kiểm tra job ID và trạng thái |

Không phải mọi log kỹ thuật đều là side effect nghiệp vụ. Cần phân biệt log vận hành được phép ghi với thay đổi domain state không được phép xảy ra.

### 11.2. Side effect phải được xác định trước trong expected result

Với mỗi test, ghi rõ:
- Trạng thái trước request.
- Trạng thái sau request.
- Bản ghi nào được tạo, sửa hoặc xóa.
- Event nào được phát và số lần.
- Dependency nào được gọi.
- Notification nào được gửi.
- Side effect nào bị cấm.
- Thời điểm kiểm tra nếu có xử lý bất đồng bộ.

Câu “không có side effect” quá chung. Nên chỉ rõ “không tạo order”, “không giữ inventory”, “không gọi payment provider” hoặc “không phát OrderCreated”.

## 12. Failure atomicity và xử lý một phần

Một request có thể thực hiện nhiều bước. Nếu một bước thất bại, hệ thống cần có chính sách rõ về những bước đã hoàn tất và cách phục hồi.

### 12.1. Atomic operation

Với thao tác được cam kết nguyên tử, kết quả là toàn bộ thay đổi được áp dụng hoặc không có thay đổi nghiệp vụ nào được áp dụng.

Ví dụ, tạo đơn cần ghi order và order items trong cùng transaction. Nếu ghi item thất bại, order không được để lại ở trạng thái dở dang.

Test cần:
1. Ghi nhận snapshot dữ liệu ban đầu.
2. Kích hoạt lỗi tại một bước sau khi bắt đầu transaction.
3. Gửi request.
4. Xác minh response lỗi theo contract.
5. Kiểm tra order, items và các bản ghi liên quan.
6. Xác minh không có event hoặc tác dụng phụ bị phát sớm ngoài chính sách.

### 12.2. Partial success

Một số API cho phép xử lý một phần, ví dụ import hàng nghìn dòng hoặc bulk update. Khi đó, contract cần nói rõ:
- Dòng nào thành công.
- Dòng nào thất bại.
- Có transaction theo từng dòng hay toàn bộ batch.
- Status code tổng thể.
- Error structure cho từng phần tử.
- Cách retry phần thất bại.

Không áp đặt rollback toàn bộ nếu hợp đồng cho phép partial success.

### 12.3. Xử lý nhiều dịch vụ và compensation

Trong hệ thống nhiều dịch vụ, không thể luôn dùng một database transaction bao trùm mọi thành phần. Một bước có thể đã hoàn tất trước khi bước sau thất bại.

Ví dụ:
1. Order service tạo đơn.
2. Inventory service giữ hàng.
3. Payment provider từ chối thanh toán.
4. Hệ thống cần giải phóng reservation hoặc đưa đơn về trạng thái phù hợp.

Test cần xác minh kết quả cuối và từng bước compensation theo hợp đồng. Không giả định tất cả side effect có thể rollback tức thì.

### 12.4. Outbox và event delivery

Transactional outbox có thể giúp ghi thay đổi dữ liệu và event record trong cùng transaction nội bộ. Việc gửi event ra broker thường là bất đồng bộ và có thể được retry, nên consumer cần xử lý trùng theo chính sách.

Test nên xác minh:
- Transaction thất bại thì không có outbox record chưa hợp lệ.
- Transaction thành công thì event record được lưu.
- Publisher retry không làm mất event.
- Consumer xử lý event trùng mà không tạo side effect nghiệp vụ trùng.
- Trạng thái cuối nhất quán sau retry.

## 13. Idempotency và retry

Client có thể không nhận được response dù server đã xử lý request. Ví dụ server đã tạo đơn nhưng kết nối bị ngắt trước khi response tới client. Client retry có thể tạo đơn thứ hai nếu API không hỗ trợ idempotency.

### 13.1. Idempotent request

Một thao tác idempotent có cùng hiệu ứng dự kiến trên trạng thái server khi được thực hiện một hay nhiều lần với cùng điều kiện. HTTP định nghĩa một số method có ngữ nghĩa idempotent; nhưng API vẫn cần kiểm tra side effect theo contract.

- GET được thiết kế là safe và idempotent.
- PUT có ngữ nghĩa idempotent.
- DELETE có ngữ nghĩa idempotent dù response ở lần sau có thể khác.
- POST thường không idempotent theo mặc định; API có thể bổ sung cơ chế idempotency key.

Không nên suy ra mọi endpoint POST đều phải tạo tài nguyên mới ở mỗi lần gọi nếu contract đã định nghĩa idempotency.

### 13.2. Idempotency key

Một API có thể yêu cầu header:

~~~http
Idempotency-Key: 7e4d8d6a-2c5f-4a88-a3c4-123456789abc
~~~

Test cần xác minh:
- Cùng key và cùng request trong thời hạn lưu key không tạo side effect trùng.
- Response lặp lại theo contract, có thể là kết quả ban đầu hoặc trạng thái hiện tại.
- Cùng key nhưng payload khác được xử lý theo quy tắc xung đột đã công bố.
- Key hết hạn được xử lý đúng.
- Key được cô lập theo user, tenant hoặc client nếu contract quy định.
- Request đồng thời dùng cùng key không tạo hai giao dịch.

### 13.3. Retry sau timeout

Timeout không chứng minh request chưa được xử lý. Test nên mô phỏng:
- Server commit rồi response bị mất.
- Dependency timeout trước khi commit.
- Dependency xử lý thành công nhưng callback về chậm.
- Client retry cùng idempotency key.
- Client retry với key khác.

Expected result cần xác minh số lượng tài nguyên, giao dịch, event và notification sau tất cả lần gọi.

### 13.4. Retry-After và backoff

Khi API trả 429 hoặc 503, có thể có Retry-After. Client cần tuân theo chính sách retry và backoff được thiết kế.

Test có thể xác minh:
- Header đúng định dạng.
- Client không retry trước thời điểm được phép nếu đó là yêu cầu.
- Số lần retry có giới hạn.
- Retry không tạo side effect trùng.
- Khi hết giới hạn, hệ thống có phản hồi phù hợp.

## 14. Thiết kế test cho status code, error structure và side effects

Một test case cần có đủ dữ liệu để kiểm tra response và trạng thái hệ thống.

### 14.1. Ma trận test theo status

| Nhóm tình huống | Request | Expected status | Expected body/header | Side effect cần kiểm tra |
|---|---|---:|---|---|
| Tạo thành công | Payload hợp lệ | 201 | Resource ID, Location nếu quy định | Tạo đúng một resource |
| Payload hỏng | JSON sai cú pháp | 400 | Error code và trace | Không tạo resource |
| Thiếu credential | Không gửi token | 401 | Error schema, WWW-Authenticate | Không thực hiện nghiệp vụ |
| Thiếu quyền | Token hợp lệ nhưng role không đủ | 403 hoặc 404 theo policy | Error code an toàn | Không thay đổi resource |
| Resource không tồn tại | ID không có | 404 | Error code | Không tạo dữ liệu phụ |
| Trạng thái xung đột | Hủy đơn đã giao | 409 | Conflict code | Trạng thái đơn giữ nguyên |
| Precondition cũ | If-Match cũ | 412 | Error theo contract | Không ghi đè |
| Validation fail | Số lượng âm | 422 hoặc 400 theo contract | Field errors | Không giữ hàng |
| Vượt rate limit | Vượt quota | 429 | Retry-After nếu có | Không xử lý request bị giới hạn |
| Dependency timeout | Upstream chậm | 504 hoặc mã theo contract | Error và trace | Trạng thái giao dịch có thể tra cứu |

### 14.2. Ma trận test theo error structure

| Trường | Cần xác minh |
|---|---|
| type | Định danh loại lỗi đúng |
| title | Tóm tắt đúng nhóm lỗi |
| status | Khớp HTTP status nếu được trả |
| detail | Mô tả an toàn, phù hợp trường hợp |
| instance | Đúng occurrence nếu sử dụng |
| code | Mã ứng dụng ổn định |
| errors | Field, pointer và validation code đúng |
| traceId | Có định dạng và dùng để truy vết |
| Content-Type | Đúng media type |
| Sensitive data | Không lộ secret hoặc dữ liệu cá nhân |

### 14.3. Ma trận side effect

| Kết quả | Side effect thường cần xác minh |
|---|---|
| Thành công tạo resource | Resource, liên kết, event và audit được tạo đúng |
| Validation fail trước xử lý | Không tạo resource hoặc gọi dependency |
| Authorization fail | Không đọc/ghi dữ liệu trái quyền |
| Conflict | Không áp dụng chuyển trạng thái bị từ chối |
| Dependency fail trước commit | Không để lại trạng thái dở dang |
| Timeout sau khi dependency xử lý | Có thể tra cứu kết quả và retry an toàn |
| Accepted async | Job được ghi nhận; trạng thái cuối được cập nhật sau |
| Partial success | Chỉ các phần được phép thành công được commit |

## 15. Ví dụ xuyên suốt: API tạo đơn hàng

Giả sử API:

~~~http
POST /api/orders
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: idem-ord-001
~~~

Payload:

~~~json
{
  "customerId": "CUS-100",
  "items": [
    {
      "productId": "PRD-10",
      "quantity": 2
    }
  ],
  "shippingAddressId": "ADDR-22"
}
~~~

Quy tắc minh họa:
- Khách hàng phải hoạt động.
- Sản phẩm phải được bán và còn đủ tồn kho.
- Số lượng phải là số nguyên dương.
- Một request hợp lệ tạo đơn ở trạng thái PENDING_PAYMENT.
- Hệ thống giữ tồn kho theo chính sách đã công bố.
- Chưa ghi nhận thanh toán thành công khi chưa có xác nhận từ payment provider.

### 15.1. Tạo đơn thành công

Expected:
- Status 201 Created.
- Body có order ID và status PENDING_PAYMENT.
- Location trỏ tới resource nếu contract yêu cầu.
- Một order record và các order item được tạo.
- Reservation được tạo đúng số lượng.
- Một event OrderCreated được phát theo contract.
- Không có payment ledger entry thành công nếu chưa thanh toán.

### 15.2. Payload không hợp lệ

Gửi quantity = 0.

Expected:
- Status theo contract, ví dụ 422.
- Error code VALIDATION_FAILED.
- Error pointer trỏ tới /items/0/quantity.
- Message không chứa stack trace.
- Không tạo order.
- Không giữ inventory.
- Không gọi payment provider.
- Audit log chỉ ghi nhận theo chính sách, không có event OrderCreated.

### 15.3. Tồn kho không đủ

Gửi request hợp lệ về schema nhưng số lượng vượt tồn kho.

Expected:
- Status theo contract, thường có thể là 409 Conflict hoặc status được API quy định.
- Error code phân biệt thiếu tồn kho.
- Không tạo order ở trạng thái đã xác nhận nếu quy tắc yêu cầu từ chối.
- Không giữ một phần tồn kho ngoài chính sách.
- Không gọi payment provider.

Nếu API hỗ trợ partial reservation hoặc backorder, expected side effects phải phản ánh chính sách đó.

### 15.4. Gửi lại cùng idempotency key

Gửi cùng payload và cùng key hai lần.

Expected:
- Không tạo hai order.
- Không giữ tồn kho hai lần.
- Không phát hai event nghiệp vụ trùng.
- Response của lần lặp theo contract, có thể trả lại order ID ban đầu.
- Dữ liệu cuối có một order tương ứng với key.

Gửi cùng key nhưng payload khác:
- Kiểm tra status và error code theo contract.
- Không thay đổi âm thầm request ban đầu.
- Không tạo order thứ hai.

### 15.5. Payment provider timeout

Giả lập provider xử lý payment intent nhưng gateway timeout trước khi API nhận được response.

Expected cần xác định rõ:
- API trả status timeout theo contract.
- Order có thể ở PENDING_PAYMENT hoặc trạng thái chờ đối soát.
- Không đánh dấu PAID chỉ dựa vào timeout.
- Có correlation ID hoặc payment reference để tra cứu.
- Retry với cùng key không tạo payment intent trùng.
- Callback hoặc bước reconciliation cập nhật trạng thái cuối đúng.

Đây là ví dụ cho thấy status lỗi không đồng nghĩa với không có side effect.

## 16. Kiểm thử phân quyền và không rò rỉ dữ liệu qua error response

Error response có thể vô tình tiết lộ sự tồn tại của tài nguyên hoặc dữ liệu nhạy cảm.

### 16.1. Các trường hợp cần kiểm tra

- Không có token.
- Token hợp lệ nhưng không có role.
- User cùng tenant nhưng không sở hữu resource.
- User thuộc tenant khác.
- Resource ID hợp lệ nhưng bị ẩn theo policy.
- Token hết hạn hoặc bị thu hồi.
- Quyền bị thu hồi giữa hai request.

### 16.2. So sánh response của các danh tính

Khi chính sách yêu cầu che giấu resource, so sánh:
- Status code.
- Error code.
- Body fields.
- Message và detail.
- Header có thể tiết lộ thông tin.
- Timing nếu chính sách bảo mật yêu cầu kiểm tra side channel.

Không nhất thiết mọi response phải giống byte-for-byte. Nhưng không được để lộ tên, trạng thái hoặc metadata của tài nguyên ngoài quyền.

### 16.3. Kiểm tra side effects bảo mật

Với request trái quyền:
- Không cập nhật resource.
- Không tạo event thành công.
- Không gửi notification.
- Không tạo reservation hoặc transaction.
- Không trả dữ liệu trong response hoặc error details.
- Audit record ghi nhận từ chối theo chính sách.

## 17. Kiểm thử error response với contract và schema

Nếu API có OpenAPI hoặc schema riêng, có thể xác minh response theo contract thay vì chỉ kiểm tra một vài field.

### 17.1. Kiểm tra schema

Với mỗi response status:
- Body có đúng kiểu object hoặc array không.
- Field bắt buộc có mặt.
- Field có đúng kiểu dữ liệu.
- Enum và format đúng.
- Không có field ngoài hợp đồng nếu schema cấm.
- Null và field bị bỏ qua được xử lý theo quy ước.
- Content-Type đúng.

### 17.2. Kiểm tra status-body consistency

Nếu body có field status:
- Body status phải khớp HTTP status.
- Application error code phải phù hợp với tình huống.
- Body success không được xuất hiện trong response lỗi nếu contract không cho phép.
- Error body không được chứa dữ liệu thành công một phần ngoài chính sách.

### 17.3. Kiểm tra backward compatibility

Khi API thay đổi:
- Field lỗi cũ có bị xóa hoặc đổi kiểu không?
- Code cũ có bị đổi ý nghĩa không?
- Client cũ có thể tiếp tục xử lý response không?
- Status code có thay đổi không?
- Error details có thêm trường mà client cũ không xử lý được không?

Nếu contract cho phép extension fields, client nên bỏ qua field chưa biết. Test consumer contract giúp phát hiện thay đổi phá vỡ tương thích.

## 18. Viết test case và expected result

Mẫu dưới đây giúp ghi đủ response và side effects.

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã test duy nhất |
| Requirement / Contract ID | Yêu cầu hoặc API contract |
| Endpoint / Method | Đường dẫn và HTTP method |
| Persona / Role | Danh tính và quyền |
| Preconditions | Trạng thái ban đầu |
| Request headers | Content-Type, Authorization, key, conditional headers |
| Request body | Payload cụ thể |
| Expected status | Mã HTTP chính xác |
| Expected headers | Header và giá trị cần có |
| Expected body schema | Cấu trúc response |
| Expected error code | Application code nếu lỗi |
| Expected domain state | Trạng thái sau request |
| Expected side effects | Bản ghi, event, external call, notification |
| Forbidden side effects | Những hành động không được xảy ra |
| Retry behavior | Hành vi khi gửi lại |
| Evidence | Response, DB snapshot, event log, trace |
| Cleanup | Khôi phục dữ liệu và dependency |

### 18.1. Gherkin minh họa

~~~gherkin
Scenario: Từ chối tạo đơn khi số lượng không hợp lệ
  Given khách hàng đang hoạt động
  And sản phẩm có tồn kho
  When khách hàng gửi request tạo đơn với quantity bằng 0
  Then API trả status 422
  And error code là VALIDATION_FAILED
  And lỗi chỉ tới trường /items/0/quantity
  And không có order record được tạo
  And không có inventory reservation
  And payment provider không được gọi
~~~

~~~gherkin
Scenario: Tạo đơn một lần khi request được gửi lại cùng idempotency key
  Given khách hàng và sản phẩm đủ điều kiện
  And Idempotency-Key là idem-ord-001
  When client gửi cùng request hai lần
  Then chỉ có một order tương ứng được tạo
  And inventory chỉ được giữ một lần
  And response của lần lặp tuân theo contract idempotency
~~~

### 18.2. Expected result phải kiểm tra ở đúng nơi

- Status và headers: kiểm tra trực tiếp HTTP response.
- Body: parse JSON và xác minh schema, code, field.
- Database: kiểm tra qua repository hoặc fixture được phép.
- Event: kiểm tra event sink hoặc broker test.
- External call: dùng stub/sandbox và xác minh request.
- Async result: poll trạng thái theo contract với timeout có giới hạn.

Không nên chỉ kiểm tra mock call nếu mục tiêu là xác minh side effect đã được commit. Mock chứng minh code đã gọi collaborator; nó không chứng minh dữ liệu hoặc giao dịch bên ngoài đã hoàn tất.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ assert status code | Bỏ sót body, header và side effect sai | Kiểm tra toàn bộ response contract |
| Dùng 200 cho mọi trường hợp | Client khó phân biệt tạo mới, chấp nhận async và lỗi | Chọn status theo ngữ nghĩa HTTP |
| Dựa vào message để phân loại lỗi | Client dễ hỏng khi message đổi hoặc dịch | Dùng application error code ổn định |
| Nhầm 401 với 403 | Sai luồng đăng nhập hoặc phân quyền | Tách authentication và authorization |
| Gộp 400 và 422 không có quy ước | Hành vi giữa endpoint không nhất quán | Công bố mapping và test theo contract |
| Cho rằng 4xx luôn không có side effect | Bỏ sót xử lý một phần hoặc side effect trước lỗi | Xác minh trạng thái và dependency |
| Cho rằng timeout nghĩa là chưa xử lý | Retry tạo giao dịch trùng | Dùng idempotency và tra cứu trạng thái |
| Không kiểm tra body của 204 | Chấp nhận response sai hợp đồng | Xác minh body rỗng |
| Error trả stack trace hoặc secret | Rò rỉ thông tin nội bộ | Kiểm tra nội dung nhạy cảm |
| Kiểm tra thứ tự error array khi không có cam kết | Test brittle | So sánh theo field/code nếu thứ tự không quan trọng |
| Chỉ mock dependency | Không chứng minh side effect thật | Kiểm tra state hoặc sandbox tương ứng |
| Không kiểm tra rollback/compensation | Để lại dữ liệu dở dang | Chụp trạng thái trước/sau và kiểm tra phục hồi |
| Bỏ qua retry và request trùng | Có thể tạo side effect nhiều lần | Kiểm tra idempotency và concurrency |
| Không truy vết status với contract | Khó đánh giá tác động khi API đổi | Liên kết contract, test và evidence |

## 20. Mẫu báo cáo kiểm thử API

Có thể dùng mẫu sau để tổng hợp kết quả cho một endpoint:

~~~text
API: POST /api/orders
Contract: ORDER-API-v3
Build: api-build-245
Test Case: TC-ORD-VAL-014

Request:
  Content-Type: application/json
  Authorization: valid customer token
  Idempotency-Key: idem-ord-001
  quantity: 0

Expected:
  HTTP status: 422
  Content-Type: application/problem+json
  code: VALIDATION_FAILED
  error pointer: /items/0/quantity
  order created: no
  inventory reserved: no
  payment provider called: no

Actual:
  HTTP status: 422
  code: VALIDATION_FAILED
  error pointer: /items/0/quantity
  order created: no
  inventory reserved: no
  payment provider called: no

Evidence:
  response trace: tr-8f41a2
  database snapshot: DB-SNAP-014
  event query: EVT-QUERY-014

Result: PASS
~~~

Đây là định dạng minh họa. Giá trị thực tế cần lấy từ test run và môi trường. Không đưa token hoặc dữ liệu cá nhân thật vào báo cáo.

### 20.1. Tổng hợp theo endpoint

| Endpoint | Status coverage | Error schema | Side effects | Retry/idempotency | Kết quả |
|---|---|---|---|---|---|
| POST /orders | 201, 400, 401, 403, 409, 422, 5xx | Đã kiểm tra | Order, inventory, event | Có | Theo test run |
| DELETE /orders/{id} | 204, 401, 403, 404, 409 | Đã kiểm tra | Cancel, release inventory | Có | Theo test run |
| POST /payments | 201/202, 409, 429, 5xx | Đã kiểm tra | Payment intent, ledger | Có | Theo test run |

Không nên ghi “đã kiểm tra” nếu chưa có test ID và bằng chứng. Bảng tổng hợp cần liên kết đến test case cụ thể.

## 21. Checklist review status code, error structure và side effects

**Status và header**
- Status code có đúng ngữ nghĩa và contract không?
- Có phân biệt 200, 201, 202 và 204 không?
- 401, 403, 404 và 409 có được dùng nhất quán không?
- Header bắt buộc như Location, Allow, WWW-Authenticate hoặc Retry-After đã được kiểm tra chưa?
- 204 có body rỗng không?
- Content-Type có đúng không?

**Error structure**
- Error schema có ổn định và được công bố không?
- Application error code có ổn định không?
- Body status có khớp HTTP status không?
- Validation errors có chỉ đúng field và code không?
- Message có an toàn và không bị dùng làm khóa logic không?
- Có lộ stack trace, token, secret hoặc dữ liệu nhạy cảm không?
- Trace/correlation ID có thể dùng để điều tra không?

**Side effects và trạng thái**
- Trạng thái trước và sau request có được ghi nhận không?
- Resource, event, reservation và notification có đúng số lượng không?
- Request bị từ chối có tránh side effect bị cấm không?
- Transaction rollback hoặc compensation có đúng không?
- Partial success có được kiểm tra theo contract không?
- Async request có phân biệt accepted với completed không?

**Retry và tính nhất quán**
- Request idempotent có được thử lặp không?
- Idempotency key có xử lý payload trùng và payload khác không?
- Timeout sau commit có thể tra cứu và retry an toàn không?
- Event hoặc notification trùng có được kiểm soát không?
- Retry-After và backoff có được tuân thủ không?

**Truy vết**
- Test Case ID liên kết với endpoint và contract version chưa?
- Expected status, headers, body và side effects có cụ thể không?
- Evidence có response, state, event và trace cần thiết không?
- Test fail do ứng dụng có được phân biệt với lỗi môi trường không?
- Các ngoại lệ hoặc status mapping riêng đã được ghi căn cứ chưa?

## 22. Kết luận

Status code, error structure và side effects là ba phần cần được kiểm tra cùng nhau trong hợp đồng API. Status cho biết kết quả xử lý theo HTTP; error structure cung cấp mã và chi tiết ổn định để client xử lý; side effects xác định dữ liệu, event, giao dịch và tác vụ đã thay đổi như thế nào.

Một test case tốt cần xác minh status cụ thể, header liên quan, schema và application error code, đồng thời kiểm tra trạng thái dữ liệu và các tác dụng phụ được phép hoặc bị cấm. Đặc biệt, timeout, xử lý bất đồng bộ, retry và hệ thống nhiều dịch vụ đòi hỏi kiểm tra idempotency, khả năng tra cứu và compensation. Khi các kết quả được liên kết với API contract, Requirement ID, Test Case ID và evidence, nhóm có thể đánh giá chính xác API đã tuân thủ hợp đồng đến đâu và phát hiện lỗi trước khi client phụ thuộc vào hành vi không ổn định.
