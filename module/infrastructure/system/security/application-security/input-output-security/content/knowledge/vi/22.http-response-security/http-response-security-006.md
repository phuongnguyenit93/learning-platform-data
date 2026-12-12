# Status code không lộ quá nhiều thông tin

## Mục tiêu và phạm vi

HTTP status code giúp client hiểu kết quả của request: thành công, cần xác thực, không có quyền, tài nguyên không tồn tại, request sai, bị giới hạn hoặc server gặp lỗi. Status code cũng là một phần của bề mặt thông tin mà ứng dụng công khai. Nếu endpoint trả `404` khi tài khoản không tồn tại nhưng trả `403` khi tài khoản tồn tại mà người gọi không có quyền, kẻ dò tìm có thể suy ra danh tính hoặc sự tồn tại của tài nguyên. Nếu server trả `500` kèm stack trace, tên bảng hoặc đường dẫn nội bộ, phản hồi có thể tiết lộ cấu trúc hệ thống.

Mục tiêu không phải che giấu mọi lỗi bằng một status code giống nhau. API cần giữ đúng semantics của HTTP để client có thể xử lý và vận hành có thể điều tra. Cần chọn status code đủ chính xác nhưng chỉ tiết lộ mức thông tin mà người gọi được phép biết; phần chi tiết nội bộ phải nằm trong log/telemetry có kiểm soát.

Bài học thuộc chương **HTTP response security** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Trong phạm vi response, status code, body, header và các khác biệt về thời gian đều có thể tiết lộ thông tin. Cần thiết kế chúng như một hợp đồng bảo mật nhất quán.

Nguyên tắc cốt lõi:

- Chọn status code theo semantics của giao thức và hợp đồng API.
- Chỉ che giấu sự tồn tại của tài khoản/tài nguyên khi policy yêu cầu; áp dụng nhất quán cho mọi đường truy cập.
- Không đưa stack trace, exception, SQL, path, hostname nội bộ, token hoặc dữ liệu cá nhân vào response.
- Giữ lỗi client đủ hữu ích để sửa request, nhưng không trả chi tiết nội bộ vượt quyền.
- Ghi chi tiết cần điều tra trong log có kiểm soát truy cập, gắn request/correlation ID với response.
- Kiểm tra cả status, body, header, cache và side channel; chỉ thống nhất status code là chưa đủ.

## 1. Status code là một phần của hợp đồng API

Status code thuộc lớp giao thức HTTP. Nó giúp client quyết định có nên thử lại, yêu cầu đăng nhập, sửa dữ liệu, chờ thêm hay hiển thị lỗi. Dùng sai status có thể làm client xử lý sai và tạo thêm rủi ro.

Ví dụ:

| Status | Ý nghĩa khái quát | Tình huống thường gặp |
| --- | --- | --- |
| `200 OK` | Request thành công | Đọc dữ liệu hoặc thao tác thành công có response body. |
| `201 Created` | Đã tạo tài nguyên | Tạo record mới; có thể trả `Location`. |
| `202 Accepted` | Đã nhận để xử lý bất đồng bộ | Job đã được tiếp nhận, chưa chắc đã hoàn tất. |
| `204 No Content` | Thành công, không có body | Cập nhật hoặc xóa thành công theo hợp đồng. |
| `400 Bad Request` | Request không hợp lệ | Cú pháp, framing hoặc dữ liệu request không thể xử lý. |
| `401 Unauthorized` | Thiếu hoặc không có credential hợp lệ | Cần xác thực; response thường kèm `WWW-Authenticate`. |
| `403 Forbidden` | Server hiểu request nhưng từ chối quyền | Principal đã xác thực không được phép thực hiện thao tác. |
| `404 Not Found` | Không tìm thấy tài nguyên hoặc server không tiết lộ nó | ID không tồn tại; hoặc policy che giấu tài nguyên không được phép xem. |
| `405 Method Not Allowed` | Method không được hỗ trợ cho resource | Response cần nêu method được phép qua `Allow`. |
| `409 Conflict` | Xung đột với trạng thái hiện tại | Revision cũ, trạng thái nghiệp vụ không tương thích. |
| `413 Content Too Large` | Request body vượt giới hạn | Upload hoặc JSON body quá lớn. |
| `415 Unsupported Media Type` | Media type không được hỗ trợ | Endpoint chỉ nhận JSON nhưng nhận loại body khác. |
| `422 Unprocessable Content` | Nội dung được hiểu nhưng không thỏa quy tắc xử lý | Schema/validation nghiệp vụ sai theo hợp đồng API. |
| `429 Too Many Requests` | Client vượt rate limit | Giới hạn theo user, token, IP hoặc tenant. |
| `500 Internal Server Error` | Lỗi không dự kiến phía server | Lỗi nội bộ không nên được mô tả chi tiết cho client. |
| `502 Bad Gateway` | Gateway nhận phản hồi không hợp lệ từ upstream | Lỗi giao tiếp giữa proxy và backend. |
| `503 Service Unavailable` | Service tạm thời không thể xử lý | Bảo trì hoặc quá tải; có thể kèm `Retry-After`. |
| `504 Gateway Timeout` | Gateway không nhận phản hồi kịp thời | Upstream vượt deadline. |

Không cần dùng mọi status cho mọi API. Hãy chọn tập status ổn định, ghi rõ trong tài liệu và giữ nhất quán giữa endpoint, gateway và phiên bản API.

### 1.1. Không dùng status code để thay thế authorization

Status code phản ánh kết quả xử lý, không phải cơ chế kiểm soát quyền. Server phải xác thực principal và kiểm tra authorization trước khi trả dữ liệu hoặc thực hiện thao tác. Đổi `403` thành `404` không làm tài nguyên tự được bảo vệ nếu endpoint vẫn trả nội dung qua một route khác.

Thứ tự xử lý thường là:

1. Parse request và kiểm tra cú pháp/giới hạn cơ bản.
2. Xác thực credential nếu endpoint yêu cầu.
3. Xác định tài nguyên và policy truy cập theo mô hình bảo mật.
4. Quyết định response theo policy, bao gồm việc có tiết lộ tài nguyên tồn tại hay không.
5. Chỉ sau khi được phép mới trả dữ liệu hoặc thực hiện thao tác.

Không tải dữ liệu nhạy cảm rồi serialize vào response trước khi kiểm tra quyền. Cũng không dựa vào ID khó đoán hoặc việc người dùng không biết URL để thay authorization.

## 2. Phân biệt 401, 403 và 404

Đây là nhóm status thường ảnh hưởng tới khả năng dò tìm tài khoản và tài nguyên.

### 2.1. 401: chưa xác thực hoặc credential không hợp lệ

`401 Unauthorized` có nghĩa request chưa có credential xác thực hợp lệ cho tài nguyên. Theo HTTP, response 401 phải có ít nhất một challenge `WWW-Authenticate` phù hợp với scheme xác thực được sử dụng.

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Authentication required",
  "status": 401,
  "code": "authentication_required"
}
```

Không trả lý do nội bộ như token được ký bằng key nào, user có bị khóa trong database hay credential thất bại ở bước nào nếu người gọi không được phép biết. Với đăng nhập bằng username/password, thông báo có thể dùng chung cho username không tồn tại và password sai để tránh account enumeration.

### 2.2. 403: đã xác thực nhưng không được phép

`403 Forbidden` phù hợp khi server hiểu request nhưng policy từ chối thao tác. Ví dụ principal đã đăng nhập nhưng không có quyền quản trị, không thuộc tenant sở hữu tài nguyên hoặc không có scope cần thiết.

Response nên nói rõ hành động bị từ chối ở mức phù hợp, ví dụ `insufficient_permissions`, nhưng không nhất thiết nêu tên role nội bộ, ACL, nhóm bảo mật hoặc rule engine.

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Access denied",
  "status": 403,
  "code": "insufficient_permissions"
}
```

Không dùng 403 cho mọi lỗi xác thực. Nếu credential thiếu hoặc không hợp lệ, 401 thường phản ánh đúng hơn. Với API dùng cookie/session, trang đăng nhập có thể là trải nghiệm giao diện riêng; không tự động redirect mọi request API sang HTML login page.

### 2.3. 404 để che giấu tài nguyên

HTTP cho phép server không tiết lộ rằng một tài nguyên bị cấm tồn tại bằng cách trả `404 Not Found`. Điều này hữu ích với tài nguyên mà bản thân sự tồn tại đã là thông tin nhạy cảm, chẳng hạn:

- Hồ sơ của người dùng khác trong hệ thống riêng tư.
- Tài liệu thuộc tenant khác.
- Đơn hàng, hóa đơn hoặc ticket không thuộc quyền truy cập của principal.
- Endpoint quản trị hoặc tài nguyên có ID không được phép khám phá.

Ví dụ, nếu người dùng được phép xem hồ sơ của chính mình nhưng không được phép biết hồ sơ người khác có tồn tại hay không, cả trường hợp ID không tồn tại và ID tồn tại nhưng ngoài phạm vi quyền có thể trả cùng một response 404.

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Resource not found",
  "status": 404,
  "code": "resource_not_found"
}
```

Đây là lựa chọn policy, không phải quy tắc bắt buộc cho mọi tài nguyên. Nếu sản phẩm cho phép người dùng biết tài nguyên tồn tại nhưng không có quyền sửa, `403` có thể phù hợp và dễ hiểu hơn. Không nên che giấu thông tin mà người dùng cần để hoàn thành công việc hợp lệ.

### 2.4. Quyết định nhất quán

| Trạng thái thực tế | Policy công khai | Response có thể chọn |
| --- | --- | --- |
| Không có credential hoặc credential sai | Không tiết lộ chi tiết xác thực | `401` với challenge và lỗi chung. |
| Principal đã xác thực, tài nguyên tồn tại và policy cho phép biết nó tồn tại nhưng cấm thao tác | Có thể thông báo quyền bị từ chối | `403`. |
| Tài nguyên không tồn tại | Không có tài nguyên để trả | `404`. |
| Tài nguyên tồn tại nhưng sự tồn tại nằm ngoài quyền được biết | Che giấu sự tồn tại | Cùng `404` như trường hợp không tồn tại. |

Chọn policy theo loại tài nguyên và áp dụng trên mọi endpoint: GET, update, delete, export, search, nested route, GraphQL resolver và API phiên bản cũ. Nếu một endpoint trả 404 còn endpoint khác trả 403 hoặc 200 với metadata, kẻ dò tìm vẫn có thể phân biệt.

## 3. Ngăn account enumeration

Account enumeration là khả năng suy ra tài khoản có tồn tại hay không thông qua khác biệt response. Nó có thể xảy ra ở đăng nhập, đăng ký, quên mật khẩu, xác minh email, mời thành viên hoặc tra cứu username.

### 3.1. Đăng nhập

Không trả thông báo khác nhau cho:

- Username/email không tồn tại.
- Password sai.
- Tài khoản bị vô hiệu hóa hoặc đang ở trạng thái không được đăng nhập, nếu policy không cho phép tiết lộ.

Ví dụ response công khai thống nhất cho API dùng HTTP Bearer authentication; nếu hệ thống dùng scheme khác, challenge phải phản ánh scheme thực tế:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Unable to sign in",
  "status": 401,
  "code": "invalid_credentials"
}
```

Response không nên nêu “email không tồn tại” hoặc “password sai”. Tuy nhiên hệ thống vẫn phải log nguyên nhân cụ thể trong kênh nội bộ có kiểm soát, không ghi password hoặc credential.

### 3.2. Quên mật khẩu và xác minh tài khoản

Với yêu cầu gửi email đặt lại mật khẩu, có thể trả cùng một response dù địa chỉ có tài khoản hay không:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "Nếu thông tin phù hợp với tài khoản, hướng dẫn sẽ được gửi."
}
```

`202 Accepted` phù hợp nếu hệ thống đã tiếp nhận công việc xử lý bất đồng bộ; nó không khẳng định email đã gửi hoặc tài khoản chắc chắn tồn tại. Nếu API thực hiện đồng bộ, chọn status thành công phù hợp với hợp đồng nhưng vẫn giữ nội dung chung.

Áp dụng nguyên tắc tương tự cho đăng ký, gửi lại mã xác minh, mời thành viên hoặc kiểm tra username nếu việc xác nhận sự tồn tại có thể bị lạm dụng. Cân nhắc rate limit, CAPTCHA/risk control phù hợp và bảo vệ email/SMS delivery khỏi bị lợi dụng.

### 3.3. Status giống nhau nhưng timing khác nhau

Chỉ thống nhất status và body có thể chưa đủ. Nếu tài khoản tồn tại thì hệ thống tra password hash tốn thời gian, còn tài khoản không tồn tại thì trả ngay, attacker có thể đo thời gian phản hồi để suy đoán.

Biện pháp:

- Dùng password hashing có chi phí phù hợp cho cả tài khoản không tồn tại, ví dụ kiểm tra với một dummy hash có cùng cấu hình.
- Tránh nhánh xử lý quá khác nhau giữa account tồn tại và không tồn tại.
- Không thêm delay cố định thiếu kiểm soát khiến hệ thống dễ bị DoS; đánh giá timing distribution dưới tải thực tế.
- Giới hạn tần suất và theo dõi hành vi dò tìm.
- Không dùng response body, header hoặc độ dài payload khác nhau để tiết lộ trạng thái tài khoản.

Không cần hứa hẹn timing tuyệt đối bằng nhau ở mọi request; mục tiêu là loại bỏ khác biệt dễ khai thác và kiểm soát tốc độ dò tìm.

## 4. Status code và lỗi validation

Request sai cú pháp, sai kiểu hoặc vi phạm quy tắc nghiệp vụ nên trả lỗi phù hợp, đủ giúp client sửa dữ liệu mà không tiết lộ implementation.

| Lỗi | Status có thể dùng | Thông tin công khai phù hợp |
| --- | --- | --- |
| JSON không parse được | `400` | `invalid_json`, vị trí tổng quát nếu hữu ích. |
| Body quá lớn | `413` | `request_too_large`, giới hạn công khai nếu cần. |
| Media type không hỗ trợ | `415` | Loại media được endpoint chấp nhận. |
| Schema/field không hợp lệ | `400` hoặc `422` theo hợp đồng | Tên field và mã lỗi validation không chứa dữ liệu nhạy cảm. |
| Revision xung đột | `409` | `version_conflict`, hướng dẫn tải lại hoặc retry theo hợp đồng. |
| Rate limit | `429` | `rate_limited`, `Retry-After` nếu có. |

Không trả lỗi validator nội bộ chứa class name, SQL constraint name, tên bảng, câu truy vấn, đường dẫn source hoặc stack trace. Có thể trả field path và error code ổn định như `email_invalid` hoặc `quantity_out_of_range`.

### 4.1. Không gộp mọi lỗi thành 400

Trả `400` cho mọi trường hợp làm mất semantics và khiến client không thể phân biệt cần đăng nhập, thiếu quyền, xung đột, quá tải hay lỗi server. Một client có thể retry không đúng lúc hoặc bỏ qua bước xác thực.

Chỉ che giấu phần thông tin nhạy cảm trong body/headers; giữ status phù hợp. Ví dụ lỗi validation không nên thành 500; lỗi quyền không nên thành 400 chỉ để tránh lộ rằng endpoint tồn tại.

### 4.2. Không trả 200 cho lỗi nghiệp vụ

Trả `200 OK` cùng `{ "success": false }` cho lỗi xác thực hoặc quyền thường làm client, proxy, monitoring và retry policy hiểu sai. Một số middleware có thể cache response hoặc coi request là thành công.

Giữ status code phản ánh kết quả thực tế. Nếu API cũ bắt buộc dùng envelope chung, không để nó phá vỡ semantics HTTP ở những trường hợp bảo mật quan trọng.

## 5. Lỗi server: thông báo chung, chi tiết nội bộ

`500 Internal Server Error` nên cho client biết request không hoàn tất do lỗi server, nhưng không tiết lộ chi tiết implementation.

Ví dụ response công khai:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: 7f2c9b...

{
  "type": "about:blank",
  "title": "Internal server error",
  "status": 500,
  "code": "internal_error",
  "requestId": "7f2c9b..."
}
```

Request ID là mã tương quan ngẫu nhiên/khó đoán hoặc định danh phù hợp, không phải token truy cập. Nó giúp support tra log mà không cần gửi stack trace cho client.

### 5.1. Không đưa các chi tiết sau vào response

- Stack trace, exception message hoặc tên class/module nội bộ.
- SQL query, tên bảng/cột, database hostname, connection string hoặc lỗi driver.
- Đường dẫn file, thư mục triển khai, tên máy, IP nội bộ hoặc topology mạng.
- Tên phiên bản framework/library, banner server hoặc thông tin build không cần thiết.
- Credential, access token, refresh token, cookie, session ID hoặc secret.
- Raw request body, file upload, dữ liệu cá nhân hoặc giá trị header nhạy cảm.
- Nội dung từ upstream exception, proxy debug page hoặc cloud metadata.

Không nối `exception.message` trực tiếp vào response. Exception từ thư viện hoặc database thường chứa dữ liệu do hệ thống tạo và đôi khi cả input của attacker.

### 5.2. Phân biệt 500, 502, 503 và 504

Không cần che tất cả lỗi thành 500. Gateway có thể trả `502` khi upstream gửi response không hợp lệ, `503` khi service tạm thời không thể phục vụ hoặc `504` khi upstream vượt deadline. Những status này hữu ích cho client và monitoring nhưng không cần kèm hostname, IP, tên cluster hoặc exception cụ thể.

Với client bên ngoài, body có thể dùng mã lỗi chung như `service_unavailable` hoặc `upstream_timeout`. Chi tiết service nào lỗi, endpoint nội bộ nào timeout và stack trace cần nằm trong telemetry có kiểm soát.

### 5.3. Không bật debug mode trên môi trường public

Debug page có thể hiển thị request headers, biến môi trường, stack trace, đường dẫn source, local variables hoặc interactive console. Chỉ bật debug ở môi trường phát triển cô lập và dùng dữ liệu giả. Production cần error handler tập trung, response ổn định và kiểm thử để chắc chắn lỗi bất ngờ không rơi vào trang debug mặc định của framework.

## 6. Response body và header cũng có thể tiết lộ thông tin

Status code giống nhau không bảo đảm hai response không thể phân biệt. Kẻ dò tìm có thể quan sát body, header, độ dài, redirect, cache behavior hoặc timing.

### 6.1. Body

Tránh khác biệt không cần thiết như:

- `{"error":"user_not_found"}` so với `{"error":"wrong_password"}`.
- Trả profile metadata một phần cho tài nguyên bị cấm nhưng trả body rỗng khi ID không tồn tại.
- Trả danh sách role hoặc tên policy khi quyền bị từ chối.
- Đưa exception detail vào một trường `message` dù status code là 500.

Nếu policy yêu cầu che giấu sự tồn tại, dùng cùng schema, code và mức nội dung cho các trường hợp tương đương. Không cần ép mọi response có số byte giống tuyệt đối nếu điều đó không thực tế, nhưng tránh các khác biệt rõ ràng có thể tiết lộ trạng thái.

### 6.2. Header

Header có thể để lộ thông tin qua:

- `Server`, `X-Powered-By` hoặc banner phiên bản không cần thiết.
- `Location` redirect chứa hostname nội bộ, query secret hoặc đường dẫn không được phép.
- `WWW-Authenticate` nêu realm hoặc cấu hình nội bộ quá chi tiết.
- `Set-Cookie` có giá trị session hoặc thuộc tính bảo mật sai.
- Header debug, trace hoặc upstream metadata.
- `Retry-After` hoặc rate limit metadata tiết lộ quá nhiều về quota theo tài khoản.

Không xóa header chuẩn bắt buộc chỉ để giảm thông tin. Ví dụ 401 cần challenge `WWW-Authenticate`; 405 cần `Allow`; 429/503 có thể dùng `Retry-After`. Hãy giữ header có ý nghĩa giao thức nhưng không nhét dữ liệu bí mật hoặc chi tiết nội bộ vào đó.

### 6.3. Redirect

Response 3xx có thể tiết lộ hoặc chuyển người dùng tới đích không mong muốn nếu `Location` được tạo từ input:

- Parse và validate redirect target theo allowlist scheme/host/origin.
- Không đưa token, reset code hoặc dữ liệu nhạy cảm vào URL query nếu có thể tránh.
- Dùng URL nội bộ hoặc mã redirect được server ánh xạ sang đích đã cấu hình.
- Không trả internal host/path trong `Location` cho client ngoài.
- Chọn status redirect phù hợp với method semantics; không dùng redirect để che lỗi authorization.

### 6.4. Cache

Response khác nhau theo tài khoản hoặc quyền không nên bị cache dùng chung ngoài ý muốn. Đặc biệt response 404 dùng để che giấu tài nguyên có thể bị cache và ảnh hưởng người dùng khác nếu cache key hoặc cache policy không đúng.

Với response xác thực/quyền hoặc dữ liệu cá nhân, cân nhắc `Cache-Control: no-store` hoặc policy private phù hợp. Nếu cho phép cache, phải xác định cache key, `Vary` và partition theo identity/tenant một cách chính xác. Không dựa vào status code để bảo đảm cache không lưu response.

## 7. Thiết kế error response nhất quán

API có thể dùng một schema lỗi chung như Problem Details (`application/problem+json`) hoặc envelope riêng. Schema nên có trường ổn định:

```json
{
  "type": "about:blank",
  "title": "Request could not be completed",
  "status": 403,
  "code": "access_denied",
  "requestId": "7f2c9b..."
}
```

Chỉ trả thêm `detail` hoặc `errors` khi chúng an toàn và cần thiết. Với validation, field name và mã lỗi có thể giúp client sửa request. Với lỗi quyền, xác thực hoặc tài nguyên nhạy cảm, giữ thông điệp tổng quát.

Quy tắc:

- `status` trong body phải khớp HTTP status line.
- `code` là enum ổn định, không phải exception message.
- `requestId` không chứa thông tin nhận dạng nhạy cảm và không được dùng như credential.
- Không trả `stack`, `trace`, `sql`, `path`, `host`, `debug` hoặc raw input.
- `Content-Type` phản ánh đúng định dạng, ví dụ `application/problem+json`.
- Nội dung response được serialize bằng JSON serializer; không nối chuỗi hoặc HTML-escape toàn bộ JSON.

### 7.1. Ví dụ error handler

```ts
function sendInternalError(res, error, requestId) {
  // Chi tiết được ghi vào logger nội bộ có kiểm soát.
  logger.error({
    requestId,
    errorClass: safeErrorClass(error),
    errorCode: mapInternalErrorCode(error)
  }, "Request failed");

  return res
    .status(500)
    .set("Cache-Control", "no-store")
    .type("application/problem+json")
    .json({
      type: "about:blank",
      title: "Internal server error",
      status: 500,
      code: "internal_error",
      requestId
    });
}
```

`logger`, `safeErrorClass` và `mapInternalErrorCode` là hàm minh họa. Logger phải redact dữ liệu nhạy cảm; không truyền toàn bộ request hoặc exception object vào log nếu thư viện có thể serialize secrets. Không trả exception message cho client.

## 8. Che giấu tài nguyên theo policy

Việc dùng 404 thay cho 403 cần được quyết định ở cấp tài nguyên và threat model, không thực hiện tùy tiện ở từng controller.

### 8.1. Khi nên cân nhắc 404

- Tài nguyên riêng tư mà người gọi không có quyền biết nó tồn tại.
- Multi-tenant data: user ở tenant A không được suy ra ID của tenant B.
- Hồ sơ cá nhân, ticket hỗ trợ, hóa đơn, hồ sơ y tế hoặc tài liệu riêng.
- Resource ID được tuần tự hóa và việc dò ID có thể giúp khám phá dữ liệu.

### 8.2. Khi 403 có thể phù hợp hơn

- Tài nguyên công khai có thể được nhìn thấy nhưng một thao tác cụ thể bị cấm.
- Người dùng cần biết họ thiếu quyền để yêu cầu cấp quyền hoặc liên hệ quản trị viên.
- API contract công khai trạng thái tài nguyên và không coi sự tồn tại là bí mật.
- Endpoint quản trị có policy công khai rằng principal đã xác thực nhưng thiếu scope.

### 8.3. Áp dụng nhất quán trên toàn bộ API

Không chỉ GET cần che giấu. Kẻ dò tìm có thể dùng:

- PUT/PATCH để thử xem ID có tồn tại.
- DELETE để quan sát khác biệt giữa not found và forbidden.
- Search/filter để kiểm tra một record có xuất hiện.
- Nested route như `/projects/{id}/members`.
- Export, download, thumbnail hoặc attachment endpoint.
- GraphQL resolver, batch API hoặc endpoint cũ.

Authorization phải được kiểm tra trên từng object và từng thao tác. Nếu policy là không tiết lộ existence, mọi route liên quan cần dùng cùng quyết định response, bao gồm body, header và cache policy.

### 8.4. Không để timing tiết lộ existence

Ngay cả khi trả cùng 404, đường code có thể khác: record tồn tại thì tải object, kiểm tra ACL, rồi trả 404; record không tồn tại thì dừng ngay. Nếu khác biệt timing rõ, attacker có thể suy đoán.

Biện pháp có thể gồm:

- Thiết kế query và authorization path giảm khác biệt dễ quan sát.
- Không thực hiện tác vụ tốn kém chỉ trong một nhánh có thể tiết lộ existence.
- Dùng response envelope và header thống nhất.
- Rate limit và phát hiện truy vấn tuần tự/bulk enumeration.
- Đo phân bố thời gian trong test; không thêm delay cố định gây DoS hoặc làm tăng latency cho mọi người.

Không phải mọi chênh lệch microsecond đều có thể hoặc cần loại bỏ. Ưu tiên khác biệt lớn, lặp lại được và có thể khai thác từ xa.

## 9. Rate limiting và status code

`429 Too Many Requests` giúp client biết request bị giới hạn. Tuy nhiên phản hồi rate limit cũng có thể tiết lộ quota hoặc trạng thái tài khoản.

Thiết kế nên:

- Giới hạn theo nhiều chiều phù hợp: principal, API key, tenant, IP/network và loại thao tác.
- Không chỉ dựa vào IP vì nhiều người dùng có thể dùng chung NAT; cũng không chỉ dựa vào username chưa xác thực.
- Dùng bucket/key có cardinality được kiểm soát và quota server-side.
- Trả mã lỗi chung như `rate_limited`; chỉ công khai thông tin retry cần thiết.
- Dùng `Retry-After` khi client có thể thử lại; không công khai ngưỡng phát hiện fraud hoặc rule nội bộ.
- Tránh để response khác nhau tiết lộ tài khoản có tồn tại trước khi xác thực.
- Theo dõi hành vi enumeration và áp dụng throttling/risk control.

Với service quá tải toàn cục, `503 Service Unavailable` có thể phù hợp hơn 429 theo user. Không dùng 429 để che mọi lỗi backend; status nên phản ánh nơi phát sinh giới hạn.

## 10. Logging, monitoring và điều tra

Response công khai nên tối giản, nhưng hệ thống vẫn cần đủ dữ liệu nội bộ để điều tra. Không giải quyết việc “không lộ thông tin” bằng cách xóa hết log.

Log nội bộ có thể ghi:

- Request/correlation ID.
- Principal/tenant identifier theo chính sách và đã hạn chế quyền đọc.
- Endpoint, method, status code và error code nội bộ.
- Quyết định authorization ở mức policy ID hoặc reason code không chứa secret.
- Exception class và stack trace trong hệ thống log bảo vệ, khi cần.
- Upstream/service identifier và latency.
- Rate-limit decision và counter theo nhãn hữu hạn.

Không ghi password, bearer token, cookie, reset token, raw secret, request body nhạy cảm hoặc thông tin thanh toán. Nếu cần dữ liệu để điều tra, dùng redaction, masking, access control, retention và audit.

Metrics nên dùng label hữu hạn như status class, route template, error code và service name. Tránh label theo raw URL, user input, email hoặc ID tùy ý vì cardinality cao có thể làm hệ thống monitoring tốn tài nguyên và tạo thêm rò rỉ.

## 11. Ví dụ thiết kế response

### 11.1. Login

```ts
async function login(req, res) {
  const input = validateLogin(req.body);
  const user = await users.findByLogin(input.login);

  // Dùng dummy hash khi không tìm thấy user để giảm timing oracle.
  const hash = user?.passwordHash ?? DUMMY_PASSWORD_HASH;
  const passwordMatches = await verifyPassword(input.password, hash);

  if (!user || !passwordMatches || !user.canSignIn) {
    return res
      .status(401)
      .set("WWW-Authenticate", 'Bearer realm="api"')
      .set("Cache-Control", "no-store")
      .json({ code: "invalid_credentials", message: "Unable to sign in" });
  }

  const session = await createSession(user);
  return res.status(200).json({ session });
}
```

Ví dụ giả định API dùng Bearer challenge. Endpoint session/form-based cần challenge phù hợp với authentication scheme thực tế hoặc một hợp đồng đăng nhập riêng đã được thiết kế đúng. Hệ thống thực tế cũng cần xử lý MFA, lockout, password policy, session cookie an toàn, rate limiting và log sự kiện. Không log password hoặc dummy hash. Với trạng thái account bị khóa, policy có thể yêu cầu response chung để tránh enumeration.

### 11.2. Resource ngoài tenant

```ts
async function getInvoice(req, res) {
  const actor = requirePrincipal(req);
  const invoice = await invoices.findById(req.params.invoiceId);

  if (!invoice || invoice.tenantId !== actor.tenantId) {
    return res
      .status(404)
      .set("Cache-Control", "no-store")
      .json({ code: "resource_not_found" });
  }

  await authorize(actor, "invoice:read", invoice);
  return res.status(200).json(toInvoiceDto(invoice));
}
```

Đây là ví dụ cho policy che giấu tài nguyên ngoài tenant. Nếu sản phẩm cho phép người dùng biết invoice tồn tại nhưng không được xem, có thể trả 403 theo contract. Dù chọn policy nào, cần kiểm tra mọi route đọc, sửa, xóa, export và download; không chỉ một handler.

### 11.3. Internal error

```ts
try {
  const result = await service.execute(command);
  return res.status(200).json(result);
} catch (error) {
  const requestId = req.id;
  logger.error({
    requestId,
    errorClass: safeErrorClass(error),
    errorCode: mapInternalErrorCode(error)
  }, "Unhandled service failure");
  return sendInternalError(res, error, requestId);
}
```

`safeErrorClass` và `mapInternalErrorCode` là helper minh họa. Logger cần cấu hình redaction và quyền truy cập; không serialize toàn bộ request hoặc exception object có thể chứa secret. `sendInternalError` trả schema chung và status 500, còn chi tiết cần thiết chỉ nằm trong hệ thống log nội bộ được bảo vệ.

## 12. Kiểm thử rò rỉ qua response

Kiểm thử phải so sánh toàn bộ response, không chỉ status line.

### 12.1. Test account enumeration

- Username không tồn tại và password sai trả cùng status, schema body và thông điệp công khai.
- Tài khoản bị khóa/vô hiệu hóa không tiết lộ trạng thái nếu policy yêu cầu giữ bí mật.
- Password reset trả cùng response cho email có và không có tài khoản.
- Response header, content length và redirect không tạo khác biệt rõ ràng ngoài ý muốn.
- Timing distribution không có khác biệt lớn, lặp lại được và có thể dùng để dò tài khoản.
- Rate limit ngăn thử hàng loạt và không tiết lộ quota nội bộ.

### 12.2. Test resource enumeration

- ID không tồn tại và ID ngoài quyền trả cùng 404 nếu policy che giấu existence.
- Các method GET/PUT/PATCH/DELETE/export/download áp dụng cùng policy.
- Search, nested route, batch endpoint và GraphQL không tiết lộ existence qua error khác.
- Không có metadata, header hoặc `Location` làm lộ ID/tên tài nguyên ngoài quyền.
- Cache không chia sẻ response riêng tư giữa user hoặc tenant.

### 12.3. Test error disclosure

- Lỗi bất ngờ trả 500 chung, không có stack trace, SQL, path, hostname hoặc version nội bộ.
- Response chứa request ID hợp lệ để support tra log.
- Error body không chứa raw request, token, cookie, secret hoặc PII.
- Debug mode và framework default error page bị tắt ở production.
- Header `Server`, `X-Powered-By` và debug header được rà soát.
- 401 có `WWW-Authenticate`; 405 có `Allow`; các header chuẩn cần thiết vẫn được giữ.

### 12.4. Test status semantics

- Validation lỗi dùng status đã quy định; không biến thành 500.
- Credential thiếu/sai, quyền bị từ chối và resource not found được phân biệt theo policy.
- Conflict, rate limit, quá tải và upstream timeout dùng status đúng semantics.
- Client retry chỉ với status và điều kiện được hợp đồng cho phép.
- Status trong Problem Details khớp status HTTP.

## 13. Lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| 403 cho tài nguyên tồn tại nhưng 404 cho ID không tồn tại khi existence cần bí mật | Cho phép resource enumeration. | Trả cùng 404 theo policy trên mọi route. |
| Login phân biệt user không tồn tại và password sai | Account enumeration. | Thông báo/status chung, dummy password hash và rate limit. |
| Password reset trả lỗi khi email không tồn tại | Xác nhận danh sách tài khoản. | Response chung, xử lý gửi bất đồng bộ và throttling. |
| Trả stack trace hoặc exception message trong 500 | Lộ code, path, query và dữ liệu nội bộ. | Error handler chung; chi tiết trong log có kiểm soát. |
| Gộp mọi lỗi thành 400 hoặc 200 | Client hiểu sai semantics và retry/monitoring sai. | Giữ status theo hợp đồng HTTP. |
| Chỉ thống nhất status nhưng body/header khác nhau | Vẫn có thể suy ra trạng thái qua response. | Chuẩn hóa schema, header và nội dung công khai. |
| Ẩn mọi tài nguyên bằng 404 không theo policy | Làm UX/API khó dùng và che lỗi quyền cần biết. | Quyết định theo sensitivity và threat model. |
| Response 404 bị cache dùng chung | Một user có thể nhận response theo trạng thái/quyền của user khác. | Cache-Control và cache key theo identity/tenant. |
| Redirect chứa URL nội bộ hoặc token | Lộ topology hoặc credential qua URL/log/referrer. | Allowlist target, bỏ secret khỏi URL. |
| Dùng 429 để che lỗi server | Client áp dụng retry sai và monitoring sai. | Phân biệt rate limit với service overload. |
| Không log nguyên nhân nội bộ | Khó điều tra và phát hiện abuse. | Log có cấu trúc, redaction, access control và retention. |

## 14. Checklist review

- [ ] Status code phản ánh semantics HTTP và được ghi rõ trong API contract.
- [ ] 401 được dùng cho credential thiếu/sai và có `WWW-Authenticate` phù hợp.
- [ ] 403 được dùng khi có thể tiết lộ tài nguyên nhưng principal không có quyền thực hiện.
- [ ] 404 được dùng để che giấu existence chỉ khi policy yêu cầu và áp dụng nhất quán trên mọi route/method.
- [ ] Login, password reset, signup và account lookup không tiết lộ account existence ngoài policy.
- [ ] Response body, headers, redirect, content length và timing không tạo oracle dễ khai thác.
- [ ] Validation, conflict, rate limit, overload và server error dùng status phù hợp; không gộp tùy tiện.
- [ ] 500/502/503/504 không trả stack trace, SQL, path, hostname, version hoặc exception detail.
- [ ] Error response dùng schema ổn định, mã lỗi allowlist và request ID; status trong body khớp HTTP.
- [ ] Không trả credential, token, cookie, PII hoặc raw request trong lỗi.
- [ ] Header chuẩn cần thiết như `WWW-Authenticate`, `Allow` và `Retry-After` được giữ đúng; không nhét thông tin nội bộ vào header.
- [ ] Redirect target được parse/allowlist; URL không chứa secret.
- [ ] Response riêng tư có cache policy phù hợp; cache được partition theo identity/tenant nếu cần.
- [ ] Log nội bộ giữ đủ chi tiết để điều tra nhưng có redaction, access control, audit và retention.
- [ ] Có test account/resource enumeration, timing, cache, status semantics và error disclosure trên toàn bộ API.

## Kết luận

Status code cần chính xác về semantics nhưng không phải nơi công khai toàn bộ trạng thái nội bộ. Dùng 401 cho credential không hợp lệ, 403 khi có thể công khai việc tài nguyên tồn tại nhưng thao tác bị cấm, và 404 để che giấu existence khi policy yêu cầu. Với login, password reset và resource riêng tư, kiểm tra cả body, header, redirect, cache và timing vì status giống nhau vẫn có thể tạo oracle. Lỗi server nên trả thông báo chung cùng request ID; stack trace và nguyên nhân chi tiết thuộc log nội bộ được bảo vệ. Một hợp đồng response nhất quán, authorization đúng ở server và kiểm thử enumeration giúp giảm rò rỉ mà vẫn giữ API dễ dùng và dễ vận hành.
