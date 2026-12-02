# API error response: kiểm kê và bảo vệ phản hồi lỗi

**API error response** là phản hồi mà API gửi về khi không thể hoàn tất một yêu cầu theo cách dự kiến. Lỗi có thể phát sinh từ cú pháp request, xác thực, phân quyền, quy tắc nghiệp vụ, giới hạn tài nguyên, dịch vụ phụ thuộc hoặc sự cố ngoài dự kiến. Phản hồi lỗi thường gồm HTTP status code, header, body và thông tin liên kết yêu cầu; với API dùng giao thức khác, nó có thể được biểu diễn bằng mã trạng thái và metadata riêng.

Phản hồi lỗi là một phần của bề mặt tấn công vì nó tiết lộ cách hệ thống xử lý yêu cầu không hợp lệ và có thể vô tình công bố thông tin nội bộ. Stack trace, tên bảng dữ liệu, đường dẫn tệp, phiên bản thư viện, hostname nội bộ, câu truy vấn, token hoặc chi tiết cấu hình trong thông báo lỗi có thể giúp người ngoài hiểu sâu hơn về hệ thống. Ngược lại, phản hồi quá chung chung hoặc không nhất quán có thể khiến client xử lý sai, retry không phù hợp hoặc che khuất dấu hiệu tấn công.

**API error response inventory** là danh mục ghi nhận các loại lỗi mà API có thể trả về, điều kiện phát sinh, status code, cấu trúc body, dữ liệu được tiết lộ, hành vi retry, header liên quan, logging, owner và kiểm soát. Mục tiêu là bảo đảm phản hồi hữu ích cho client nhưng chỉ tiết lộ thông tin cần thiết, có thể truy vết ở phía vận hành và nhất quán giữa gateway cùng backend.

## 1. Vì sao cần kiểm kê phản hồi lỗi?

API thường có nhiều lớp xử lý: CDN hoặc WAF, API gateway, xác thực, ứng dụng, dịch vụ dữ liệu và hệ thống bên thứ ba. Mỗi lớp có thể tạo phản hồi lỗi khác nhau. Nếu không kiểm kê, client có thể nhận nhiều định dạng hoặc nội dung không nhất quán; một lớp có thể trả stack trace trong khi lớp khác đã che thông tin; hoặc lỗi từ dịch vụ phụ thuộc bị chuyển nguyên văn ra bên ngoài.

Kiểm kê API error response giúp tổ chức:

- Xác định mọi lớp có thể tạo hoặc biến đổi phản hồi lỗi.
- Chuẩn hóa status code, error code, cấu trúc body và header.
- Phát hiện thông tin nhạy cảm hoặc chi tiết triển khai bị tiết lộ.
- Phân biệt lỗi do client, lỗi quyền truy cập, lỗi nghiệp vụ và lỗi hệ thống.
- Ngăn lỗi xác thực hoặc phân quyền làm lộ sự tồn tại của tài khoản và tài nguyên ngoài ý muốn.
- Xác định hành vi retry, timeout, rate limit và circuit breaker phù hợp.
- Bảo đảm log và trace hỗ trợ điều tra mà không lưu secret hoặc payload nhạy cảm.
- Theo dõi thay đổi hợp đồng lỗi để tránh phá vỡ client đang tích hợp.

Một phản hồi lỗi tốt cần phục vụ hai mục đích khác nhau: client biết cần làm gì tiếp theo, còn đội vận hành có đủ dữ liệu nội bộ để chẩn đoán. Hai mục đích này không đòi hỏi cùng một mức chi tiết. Thông tin chi tiết phục vụ điều tra nên được giữ trong log hoặc hệ thống quan sát có kiểm soát truy cập, thay vì đưa vào response công khai.

## 2. Các nhóm lỗi API cần đưa vào inventory

Phân loại theo nguyên nhân giúp xác định status, nội dung và hành vi phù hợp. Một status code đơn lẻ không phải lúc nào cũng mô tả đầy đủ nguyên nhân, vì cùng một mã có thể được dùng ở nhiều tình huống.

| Nhóm lỗi | Ví dụ | Câu hỏi cần kiểm tra |
|---|---|---|
| Request không hợp lệ | JSON sai cú pháp, thiếu trường bắt buộc, kiểu dữ liệu không đúng | Phản hồi có chỉ rõ trường cần sửa mà không lộ dữ liệu nhạy cảm không? |
| Xác thực | Thiếu token, token hết hạn hoặc chữ ký không hợp lệ | Thông báo có làm lộ token, thuật toán hoặc trạng thái tài khoản không? |
| Phân quyền | Danh tính hợp lệ nhưng không được phép thực hiện hành động | Response có tiết lộ tài nguyên hoặc quyền của người khác không? |
| Không tìm thấy | Route, tài nguyên hoặc phiên bản không tồn tại | Có cần che sự tồn tại của tài nguyên trong ngữ cảnh cụ thể không? |
| Xung đột nghiệp vụ | Trạng thái đơn hàng không cho phép hủy, dữ liệu trùng | Phản hồi có mô tả quy tắc đủ dùng mà không lộ trạng thái nội bộ không? |
| Giới hạn tài nguyên | Rate limit, quota, payload quá lớn | Có thông tin retry hoặc giới hạn phù hợp không? |
| Timeout và phụ thuộc | Database chậm, upstream không sẵn sàng | Có phân biệt lỗi tạm thời và lỗi không thể retry không? |
| Lỗi máy chủ ngoài dự kiến | Exception chưa xử lý, lỗi lập trình | Response có giữ kín stack trace và thông tin nội bộ không? |
| Lỗi gateway hoặc proxy | Upstream lỗi, route sai, TLS hoặc DNS thất bại | Lỗi có được chuẩn hóa và liên kết với request ID không? |
| Lỗi giao thức hoặc nội dung | Content-Type không hỗ trợ, body không đọc được | Server có phản hồi đúng status và định dạng đã công bố không? |

Nên ghi nhận cả lỗi dự kiến lẫn lỗi bất thường. Lỗi dự kiến thường có thể được mô tả trong hợp đồng API; lỗi bất thường cần một phản hồi an toàn, ổn định và không phụ thuộc vào chi tiết exception.

## 3. HTTP status code và ý nghĩa bảo mật

Status code là tín hiệu đầu tiên để client quyết định xử lý. Dùng mã đúng ngữ nghĩa giúp tránh retry sai, đồng thời giảm khả năng tiết lộ thông tin không cần thiết.

| Status | Ý nghĩa thường dùng | Lưu ý bảo mật và vận hành |
|---|---|---|
| `400 Bad Request` | Request sai cú pháp hoặc không thể xử lý | Không phản chiếu nguyên văn dữ liệu đầu vào có thể chứa secret hoặc markup độc hại |
| `401 Unauthorized` | Thiếu hoặc không có thông tin xác thực hợp lệ | Dùng header `WWW-Authenticate` phù hợp; không tiết lộ lý do xác minh token quá chi tiết |
| `403 Forbidden` | Đã nhận diện caller nhưng không cho phép hành động | Không trả thông tin quyền hoặc dữ liệu của đối tượng không được phép truy cập |
| `404 Not Found` | Route hoặc tài nguyên không tồn tại | Trong một số ngữ cảnh có thể dùng để che sự tồn tại của tài nguyên; phải áp dụng nhất quán |
| `405 Method Not Allowed` | Method HTTP không được hỗ trợ cho resource | Header `Allow` nên phản ánh method được hỗ trợ theo hợp đồng |
| `409 Conflict` | Yêu cầu xung đột với trạng thái hiện tại | Mô tả điều kiện có thể xử lý mà không tiết lộ dữ liệu của bên khác |
| `413 Content Too Large` | Request body vượt giới hạn | Giới hạn phải được thực thi ở gateway và ứng dụng phù hợp |
| `415 Unsupported Media Type` | Content-Type không được hỗ trợ | Không trả parser exception hoặc nội dung body đã nhận |
| `422 Unprocessable Content` | Cú pháp hợp lệ nhưng dữ liệu không đáp ứng quy tắc xử lý | Thông báo validation cần giới hạn trường và dữ liệu được phản hồi |
| `429 Too Many Requests` | Caller vượt giới hạn tần suất hoặc quota | Có thể dùng `Retry-After`; tránh tiết lộ ngưỡng nội bộ không cần thiết |
| `500 Internal Server Error` | Lỗi máy chủ ngoài dự kiến | Nội dung công khai phải chung và có mã tham chiếu để điều tra |
| `502 Bad Gateway` | Gateway nhận phản hồi không hợp lệ từ upstream | Không chuyển nguyên văn lỗi nội bộ hoặc header nhạy cảm của upstream |
| `503 Service Unavailable` | Dịch vụ tạm thời không sẵn sàng | Có thể cung cấp `Retry-After` nếu có cơ sở; tránh retry dồn dập |
| `504 Gateway Timeout` | Gateway không nhận phản hồi kịp thời từ upstream | Cần phân biệt timeout gateway với deadline của ứng dụng và theo dõi upstream |

Không dùng `401`, `403` hoặc `404` tùy tiện chỉ để che một lỗi. Hãy chọn status theo ngữ nghĩa giao thức và chính sách bảo vệ dữ liệu. Nếu cần tránh dò tìm tài khoản hoặc tài nguyên, thiết kế phản hồi nên nhất quán về nội dung, status và các tín hiệu phụ có thể quan sát, đồng thời không làm suy giảm khả năng xử lý hợp lệ của client.

## 4. Cấu trúc phản hồi lỗi nhất quán

Hợp đồng lỗi nên có định dạng ổn định, có thể được client phân tích tự động và không phụ thuộc vào ngôn ngữ thông báo. Với HTTP API, có thể dùng định dạng Problem Details theo RFC 9457, thường được truyền với media type `application/problem+json`.

Các trường Problem Details phổ biến gồm:

- `type`: URI xác định loại vấn đề; có thể dùng `about:blank` khi không có loại cụ thể.
- `title`: mô tả ngắn, ổn định của loại lỗi.
- `status`: HTTP status tương ứng.
- `detail`: giải thích an toàn cho trường hợp cụ thể.
- `instance`: URI hoặc định danh tham chiếu đến lần xảy ra lỗi.

API có thể mở rộng bằng các trường như `code`, `errors` hoặc `traceId`, nhưng cần định nghĩa rõ ý nghĩa, kiểu dữ liệu và quy tắc tương thích. Không đưa stack trace, câu truy vấn, tên lớp exception, đường dẫn máy chủ hoặc dữ liệu xác thực vào extension.

Ví dụ phản hồi validation an toàn:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-7f31a9
```

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields do not meet the required format.",
  "instance": "/requests/req-7f31a9",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Enter a valid email address."
    }
  ]
}
```

Ví dụ này chỉ ra trường cần sửa và mã lỗi ổn định. Nó không phản hồi giá trị email mà client đã gửi và không công bố chi tiết validator hoặc exception nội bộ. Nếu tên trường hoặc quy tắc validation tự nó nhạy cảm trong một luồng cụ thể, cần giới hạn mức chi tiết thêm.

### 4.1. Mã lỗi máy đọc được và thông báo người dùng

Client nên dựa vào `code` hoặc loại vấn đề ổn định để quyết định hành vi, không phân tích chuỗi `detail` vốn có thể thay đổi theo ngôn ngữ. Mã lỗi cần có namespace hoặc quy ước tránh trùng lặp; không dùng nội dung exception làm mã công khai.

Thông báo dành cho người dùng cần ngắn gọn và đưa ra hành động phù hợp. Ví dụ, “Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại” hữu ích hơn “JWT validation failed at JwtVerifier.java:81”. Chi tiết triển khai nên nằm trong log có kiểm soát.

### 4.2. Tương thích và phiên bản hợp đồng lỗi

Thêm trường tùy chọn thường ít ảnh hưởng hơn đổi kiểu hoặc xóa trường đang dùng. Không đổi ý nghĩa của một mã lỗi đã công bố mà không có kế hoạch tương thích. Client cần xử lý được mã lỗi chưa biết bằng hành vi an toàn mặc định, thay vì giả định mọi lỗi đều có cùng cấu trúc.

Khi API có nhiều phiên bản hoặc nhiều nhóm client, ghi nhận phiên bản hợp đồng lỗi áp dụng cho từng endpoint và thời điểm ngừng hỗ trợ định dạng cũ.

## 5. Thông tin không nên tiết lộ trong response

Phản hồi lỗi công khai chỉ nên chứa dữ liệu cần thiết để client hiểu và xử lý. Những thông tin sau thường cần được giữ trong hệ thống vận hành nội bộ:

- Stack trace, tên class, package, module và vị trí dòng mã.
- Đường dẫn tệp, thư mục triển khai, biến môi trường và cấu hình runtime.
- Tên máy chủ, địa chỉ IP nội bộ, hostname upstream và sơ đồ mạng.
- Câu truy vấn SQL/NoSQL, tên bảng, index và cấu trúc schema nội bộ.
- Token, cookie, API key, mật khẩu, secret, authorization code và session identifier.
- Nội dung request/response có dữ liệu cá nhân, dữ liệu thanh toán hoặc bí mật nghiệp vụ.
- Phiên bản thành phần dễ bị tổn thương hoặc thông tin debug không cần thiết.
- Chi tiết exception từ database, message broker, cloud provider hoặc nhà cung cấp bên thứ ba.

Ví dụ phản hồi không an toàn:

```json
{
  "error": "SQLException",
  "message": "Connection failed to db-prod-03.internal:5432; relation customer_tokens does not exist",
  "stack": "at com.example.auth.TokenRepository.find(TokenRepository.java:184)..."
}
```

Phản hồi này tiết lộ hostname nội bộ, cổng database, tên bảng và cấu trúc mã nguồn. Phản hồi công khai nên dùng thông báo tổng quát cùng mã tham chiếu; log nội bộ có thể lưu exception đã được làm sạch trong hệ thống giới hạn quyền.

### 5.1. Không phản chiếu dữ liệu đầu vào một cách mù quáng

Lỗi validation đôi khi đưa lại giá trị không hợp lệ để client biết trường nào sai. Cách này có thể làm lộ mật khẩu, token, thông tin cá nhân hoặc chuỗi được thiết kế để gây lỗi hiển thị. Nếu cần trả lại giá trị, chỉ trả trường không nhạy cảm và đã được chuẩn hóa; mặc định không phản chiếu trường xác thực, thanh toán hoặc bí mật.

### 5.2. Tránh dò tìm tài khoản và tài nguyên

Các luồng đăng nhập, khôi phục mật khẩu, mời người dùng và tra cứu định danh có thể bị dùng để xác định tài khoản tồn tại. Trong những luồng này, cân nhắc thông báo chung, status và thời gian xử lý nhất quán, đồng thời giới hạn tần suất và giám sát hành vi bất thường.

Với tài nguyên thuộc người dùng khác, response `403` có thể tiết lộ rằng tài nguyên tồn tại. Một số API chọn `404` để che sự tồn tại theo chính sách. Nếu áp dụng, cần nhất quán cho các trường hợp tương đương và bảo đảm client không dựa vào phân biệt đó để thực hiện thao tác sai.

## 6. Xử lý exception và lỗi từ dịch vụ phụ thuộc

Một nguyên tắc quan trọng là tách exception nội bộ khỏi hợp đồng lỗi công khai. Lớp xử lý lỗi tập trung nên chuyển exception thành loại lỗi đã định nghĩa, status phù hợp và mã tham chiếu. Không trả nguyên văn exception hoặc nội dung lỗi upstream.

### 6.1. Phân loại lỗi tại ranh giới ứng dụng

Có thể phân loại thành:

- Lỗi đầu vào đã dự kiến: validation, parse, media type hoặc tham số không hợp lệ.
- Lỗi danh tính: thiếu, hết hạn hoặc không hợp lệ.
- Lỗi quyền: caller không được phép thực hiện hành động.
- Lỗi nghiệp vụ: trạng thái hiện tại không cho phép thao tác.
- Lỗi phụ thuộc: timeout, unavailable, quota hoặc phản hồi sai từ upstream.
- Lỗi hệ thống ngoài dự kiến: exception chưa được ánh xạ.

Mỗi loại cần có ánh xạ status, error code, thông báo, khả năng retry và mức log. Không bắt mọi exception rồi trả `200` với body `{ "success": false }`; cách đó làm sai ngữ nghĩa HTTP, gây nhầm lẫn cho gateway, cache, monitor và client.

### 6.2. Lỗi từ upstream và nhà cung cấp

Khi API gọi dịch vụ khác, không chuyển nguyên văn body, header hoặc status nội bộ ra client nếu chưa đánh giá. Một upstream có thể trả hostname, request ID, thông tin tenant hoặc chi tiết lỗi riêng. Backend nên ánh xạ lỗi sang hợp đồng công khai, giữ lại upstream status và correlation ID trong log nội bộ có kiểm soát.

Phân biệt lỗi tạm thời có thể retry với lỗi không thể khắc phục bằng retry. Timeout, `503` hoặc một số lỗi mạng có thể tạm thời; `400`, `401` hoặc lỗi validation thường cần thay đổi request hoặc thông tin xác thực. Client không nên retry vô hạn hoặc retry các thao tác ghi không có cơ chế idempotency.

### 6.3. Fallback và circuit breaker

Nếu dùng fallback hoặc circuit breaker, phản hồi cần thể hiện dịch vụ tạm thời không sẵn sàng mà không bịa ra kết quả thành công. Ghi nhận trạng thái phụ thuộc, thời gian timeout và trạng thái circuit trong telemetry. Với thao tác ghi, phải xác định liệu request đã được upstream xử lý trước khi timeout hay chưa; dùng idempotency key hoặc cơ chế truy vấn trạng thái để tránh giao dịch lặp.

## 7. Header, cache và nội dung phản hồi

Header lỗi cũng là một phần của bề mặt tấn công. Inventory nên ghi nhận những header được trả về theo từng nhóm lỗi.

| Header | Mục đích | Điểm cần kiểm soát |
|---|---|---|
| `Content-Type` | Xác định định dạng body | Đúng media type; tránh nội dung JSON bị diễn giải thành HTML |
| `Cache-Control` | Kiểm soát lưu cache | Lỗi chứa dữ liệu cá nhân hoặc phụ thuộc danh tính thường cần `no-store` hoặc chính sách phù hợp |
| `WWW-Authenticate` | Nêu cơ chế xác thực cần thiết cho `401` | Không đưa thông tin nhạy cảm vào challenge hoặc error description |
| `Retry-After` | Hướng dẫn thời điểm thử lại | Giá trị phải phù hợp với quota và tình trạng dịch vụ |
| `X-Request-ID` hoặc `traceparent` | Liên kết response với log/trace | Không dùng ID có thể đoán để cấp quyền hoặc chứa dữ liệu cá nhân |
| `Vary` | Nêu header ảnh hưởng đến representation | Cấu hình đúng để cache không trộn response giữa user hoặc tenant |
| `Access-Control-*` | Kiểm soát việc trình duyệt đọc phản hồi cross-origin | Không phản chiếu Origin tùy ý hoặc cho phép credential quá rộng |

Response lỗi chứa thông tin theo người dùng hoặc tenant không nên bị cache công khai. Cần kiểm tra cả cache tại CDN, gateway, reverse proxy và trình duyệt. `Vary` hoặc `Cache-Control` không thể bù cho việc cache key thiết kế sai.

Đặt đúng `Content-Type` và mã hóa đầu ra theo định dạng. Nếu thông báo lỗi chứa dữ liệu do người dùng gửi, phải tránh tạo HTML hoặc nội dung có thể thực thi. Không đưa thông báo lỗi trực tiếp vào trang HTML mà không escape theo ngữ cảnh.

## 8. Correlation ID, logging và giám sát

Client cần một mã tham chiếu để báo sự cố mà không phải nhận chi tiết nội bộ. Có thể dùng request ID hoặc trace ID được tạo hoặc xác minh ở ranh giới tin cậy. Nếu client được phép gửi correlation ID, server cần kiểm tra định dạng, giới hạn độ dài và tránh dùng giá trị đó làm bằng chứng danh tính.

Log nội bộ có thể ghi nhận:

- Request ID/trace ID, timestamp và service/method.
- HTTP status hoặc mã lỗi nội bộ đã chuẩn hóa.
- Loại exception, thành phần phát sinh và dependency liên quan.
- Caller identity ở dạng định danh phù hợp, không ghi token.
- Latency, retry, timeout và trạng thái circuit breaker.
- Dấu hiệu validation hoặc authorization thất bại ở mức không lưu payload nhạy cảm.
- Owner, phiên bản ứng dụng và môi trường để hỗ trợ điều tra.

Không ghi toàn bộ request body hoặc header theo mặc định. Cần che hoặc loại bỏ Authorization, Cookie, Set-Cookie, API key, password, token, mã khôi phục và dữ liệu cá nhân không cần thiết. Hệ thống log phải có phân quyền, thời hạn lưu giữ và bảo vệ tính toàn vẹn.

Các tín hiệu giám sát hữu ích gồm:

- Tỷ lệ lỗi theo endpoint, error code, caller và phiên bản.
- Tăng đột biến `401`, `403`, `404`, `422` hoặc `429`.
- Tăng lỗi `5xx`, timeout hoặc lỗi upstream.
- Một caller lặp lại nhiều biến thể đầu vào không hợp lệ.
- Lỗi tập trung vào một tenant, account hoặc resource ID.
- Response body hoặc header có kích thước bất thường.
- Thay đổi định dạng lỗi, status mapping hoặc header sau khi phát hành.

Giám sát cần tránh tạo cảnh báo quá nhiều từ lỗi người dùng bình thường. Kết hợp tần suất, mức độ nhạy cảm của endpoint, caller và xu hướng theo thời gian để phân biệt lỗi vận hành với hành vi dò quét.

## 9. Kiểm kê theo lớp API

Lỗi có thể được tạo ở nhiều lớp. Cần ghi rõ nơi phát sinh ban đầu và nơi response được biến đổi.

| Lớp | Ví dụ lỗi | Kiểm soát cần rà soát |
|---|---|---|
| CDN/WAF | Chặn request, rate limit, body quá lớn | Error template, header, cache và request ID |
| API gateway | Route không tồn tại, quota, auth policy | Status mapping, response transformation và log |
| Authentication layer | Token thiếu/hết hạn, chữ ký sai | Challenge, thông báo chung và chống dò tìm |
| Application | Validation, authorization, business conflict | Error schema, exception mapping và dữ liệu trả về |
| Database/cache | Constraint, connection, timeout | Không lộ query, schema, hostname hoặc credential |
| Downstream service | Unavailable, timeout, lỗi nghiệp vụ | Ánh xạ upstream, retry, circuit breaker và correlation |
| Runtime/platform | Resource exhausted, crash, startup failure | Generic response, telemetry và quy trình ứng phó |

Một lỗi có thể đi qua nhiều lớp. Ví dụ, database timeout có thể được ứng dụng chuyển thành `500`, gateway đổi thành `502`, rồi CDN thay body bằng trang lỗi HTML. Inventory cần kiểm tra response cuối cùng mà client nhận được và log tại các lớp trung gian để tránh chỉ kiểm thử backend.

## 10. Ưu tiên phát hiện cần xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Response chứa stack trace hoặc đường dẫn nội bộ | Tiết lộ chi tiết triển khai và công nghệ | Dùng thông báo chung, lưu exception trong log nội bộ |
| Response phản hồi token hoặc secret | Lộ thông tin xác thực | Loại dữ liệu khỏi response, thu hồi secret nếu đã lộ và rà soát log |
| Lỗi upstream được chuyển nguyên văn | Lộ hostname, schema hoặc chi tiết nhà cung cấp | Chuẩn hóa lỗi tại ranh giới ứng dụng/gateway |
| Khác biệt response làm lộ tài khoản tồn tại | Hỗ trợ enumeration | Chuẩn hóa phản hồi cho luồng nhạy cảm và giới hạn tần suất |
| Response cá nhân hóa bị cache công khai | Lộ dữ liệu giữa người dùng hoặc tenant | Sửa Cache-Control, cache key và chính sách CDN |
| Status code sai ngữ nghĩa | Client retry sai hoặc bỏ qua lỗi | Chuẩn hóa status và hợp đồng error code |
| Không có request ID hoặc log liên kết | Khó điều tra và đối chiếu sự cố | Thêm correlation ID và telemetry có kiểm soát |
| Log lưu token hoặc toàn bộ payload | Tạo thêm nơi lưu trữ bí mật | Redact dữ liệu và giới hạn quyền, retention |
| 429/503 không có hướng dẫn retry phù hợp | Retry dồn dập hoặc gián đoạn client | Dùng Retry-After và backoff có giới hạn |
| Error schema thay đổi không tương thích | Client cũ xử lý sai | Quản lý version, contract test và thông báo thay đổi |

Ưu tiên theo khả năng tiếp cận, mức độ nhạy cảm của thông tin, số endpoint bị ảnh hưởng, khả năng khai thác kết hợp và phạm vi client. Một lỗi 500 có stack trace trên endpoint công khai thường cần xử lý sớm; một lỗi validation chỉ nêu tên trường không nhạy cảm có thể có mức độ thấp hơn nếu không tạo thêm rủi ro.

## 11. Kiểm thử phản hồi lỗi có phạm vi

Trước khi kiểm thử, xác định API, phiên bản, môi trường, caller, dữ liệu thử nghiệm, giới hạn tần suất và người phê duyệt. Ưu tiên contract test, test trong môi trường staging và kiểm tra cấu hình đọc. Với production, chỉ thực hiện các request an toàn đã được cho phép.

Các bước xác minh có thể gồm:

1. Đối chiếu tài liệu API với status code và schema lỗi thực tế.
2. Gửi request thử nghiệm có cú pháp sai hoặc thiếu trường trong môi trường được duyệt.
3. Xác minh lỗi xác thực và phân quyền không tiết lộ token, tài khoản hoặc dữ liệu của người khác.
4. Kiểm tra response 404/403 theo chính sách che giấu tài nguyên.
5. Kiểm tra lỗi quota và rate limit, bao gồm `Retry-After` nếu được dùng.
6. Mô phỏng timeout hoặc lỗi dependency trong môi trường thử nghiệm để kiểm tra ánh xạ upstream.
7. Rà soát body, header, cache và log để phát hiện dữ liệu nhạy cảm.
8. Xác minh request ID có thể tìm thấy log tương ứng và log đã được làm sạch.
9. Chạy contract test với client hiện có để xác nhận tương thích.

Không cố tình gây cạn kiệt tài nguyên, làm sập dependency hoặc gửi payload quá lớn vào production nếu chưa có phê duyệt và giới hạn riêng. Không dùng token thật hoặc dữ liệu cá nhân thật để kiểm tra việc phản hồi dữ liệu. Ghi lại bằng chứng đã che thông tin nhạy cảm và phân biệt lỗi tái hiện được với giả định.

## 12. Ví dụ bản ghi API error response

Ví dụ dưới đây mô tả lỗi validation của một API tạo đơn hàng. Các giá trị chỉ nhằm minh họa cấu trúc inventory.

```yaml
api_error_response:
  id: ERR-ORDERS-VALIDATION-001
  service: order-api
  endpoint: POST /v1/orders
  environment: production
  trigger:
    category: request-validation
    condition: invalid-or-missing-field
  response:
    protocol: HTTP
    status: 422
    content_type: application/problem+json
    schema_version: problem-details-v1
    error_code: VALIDATION_FAILED
    client_detail: field-level-safe-message
  information_disclosure:
    stack_trace: prohibited
    internal_hostname: prohibited
    query_or_schema: prohibited
    credentials_and_tokens: prohibited
    sensitive_input_echo: prohibited
  headers:
    cache_control: no-store
    request_id: generated-at-trusted-edge
  operations:
    log_category: validation-failure
    redact_sensitive_fields: true
    correlation: request-id-and-trace-id
  ownership:
    owner_team: commerce-platform
    technical_contact: commerce-oncall
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: api-contract-and-staging-test
    validation_status: owner-confirmed
```

Khi xác minh, cần kiểm tra status và body khớp hợp đồng, response không phản chiếu giá trị nhạy cảm, cache không lưu nội dung không phù hợp và request ID tìm được log đã làm sạch. Cần kiểm tra thêm lỗi từ gateway và downstream để bảo đảm cùng endpoint không trả một định dạng khác khi lỗi phát sinh ở lớp khác.

## 13. Checklist kiểm kê API error response

- [ ] Đã xác định endpoint, phiên bản API, môi trường và các lớp có thể tạo lỗi.
- [ ] Đã phân loại lỗi request, xác thực, phân quyền, nghiệp vụ, quota, dependency và hệ thống.
- [ ] Status code phù hợp với ngữ nghĩa HTTP và hợp đồng API.
- [ ] Error code ổn định, có thể đọc bằng máy và không phụ thuộc chuỗi thông báo.
- [ ] Body có schema nhất quán và content type chính xác.
- [ ] Không trả stack trace, đường dẫn, hostname, query, schema hoặc cấu hình nội bộ.
- [ ] Không phản hồi token, secret, cookie hoặc dữ liệu nhạy cảm từ request.
- [ ] Luồng đăng nhập/khôi phục tài khoản hạn chế khả năng dò tìm khi phù hợp.
- [ ] Lỗi upstream được ánh xạ thay vì chuyển nguyên văn ra client.
- [ ] Retry, timeout, 429, 503 và `Retry-After` có hành vi được xác định.
- [ ] Cache-Control, Vary, CORS và Content-Type được rà soát.
- [ ] Request ID/trace ID liên kết được response với log nội bộ.
- [ ] Log được redact, phân quyền và có thời hạn lưu giữ phù hợp.
- [ ] Gateway và backend trả lỗi nhất quán theo hợp đồng.
- [ ] Contract test bao phủ lỗi phổ biến và kiểm tra tương thích client.
- [ ] Thay đổi error schema, status mapping và header được quản lý theo vòng đời.

## Kết luận

API error response là một phần của hợp đồng giao tiếp và bề mặt tấn công. Kiểm kê cần mô tả nguyên nhân, status, schema, header, dữ liệu được tiết lộ, hành vi retry, lớp phát sinh và chủ sở hữu. Phản hồi công khai nên cung cấp hướng xử lý vừa đủ cho client; chi tiết exception và dữ liệu chẩn đoán được lưu trong hệ thống log có kiểm soát. Khi chuẩn hóa lỗi giữa gateway và backend, bảo vệ dữ liệu trong response cùng log, liên kết request ID và kiểm thử tương thích, tổ chức có thể giảm rò rỉ thông tin và giúp client cùng đội vận hành xử lý lỗi an toàn hơn.
