# Nhận access token qua Authorization header

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, resource server nhận access token từ client để xác định request đang mang credential nào. Với Bearer access token, cách chuẩn thường dùng là gửi token trong HTTP request header:

~~~http
Authorization: Bearer ACCESS_TOKEN_VALUE
~~~

Theo mô hình Bearer, bên nào sở hữu token hợp lệ có thể sử dụng token trong phạm vi mà token cho phép. Vì vậy, token phải được bảo vệ như một bí mật xác thực: chỉ truyền qua HTTPS, không đưa vào URL, không ghi vào log và không chuyển tiếp đến host không đáng tin cậy.

Việc nhận token chỉ là bước vận chuyển và trích xuất credential. Resource server vẫn phải xác minh token, kiểm tra audience, thời hạn, scope và policy của tài nguyên trước khi xử lý request. Có header Authorization không đồng nghĩa request đã được xác thực hoặc được phép truy cập.

OAuth 2.0 là framework ủy quyền; OpenID Connect bổ sung xác thực danh tính người dùng. Access token được gửi đến resource server để truy cập API; ID token dành cho OIDC client để xác minh sự kiện đăng nhập. Bài học áp dụng cho API, web backend, SPA, mobile, CLI và service-to-service nói chung, không phụ thuộc Java hay Spring Security.

## 1. Vai trò của Authorization header

HTTP Authorization header mang thông tin xác thực của request. Header có cấu trúc gồm authentication scheme và credential tương ứng:

~~~http
Authorization: Bearer ACCESS_TOKEN_VALUE
~~~

Trong ví dụ này:

- Authorization là tên header.
- Bearer là authentication scheme.
- ACCESS_TOKEN_VALUE là access token do authorization server cấp.

Resource server nhận header ở mỗi request cần bảo vệ. Nó trích xuất token, xác minh token theo cấu hình issuer và quyết định có cho phép thao tác hay không.

Authorization header thuộc từng HTTP request. Nó không tạo một phiên đăng nhập tự động và không làm cho mọi request sau đó được xác thực. Client phải gửi credential trên những request cần truy cập protected resource; resource server phải xử lý từng request theo policy.

Tên header HTTP không phân biệt chữ hoa/chữ thường, nhưng token value phải được giữ nguyên chính xác. Không tự chuyển token sang chữ thường, cắt bớt ký tự hoặc chuẩn hóa nội dung token.

## 2. Bearer token có nghĩa gì?

Bearer token là credential mà quyền sử dụng gắn với việc nắm giữ token. Resource server không nhất thiết yêu cầu client ký từng request bằng một khóa riêng. Nếu kẻ tấn công lấy được Bearer token, họ có thể phát lại token trong thời gian nó còn hợp lệ và trong phạm vi quyền được cấp.

Đặc điểm này khiến Bearer token dễ tích hợp nhưng cần bảo vệ nghiêm ngặt:

- Chỉ gửi qua TLS/HTTPS.
- Chỉ gửi đến resource server đúng audience.
- Giới hạn scope và thời hạn.
- Không lưu hoặc hiển thị token ở nơi không cần thiết.
- Không đưa token vào URL, lịch sử trình duyệt hoặc referrer.
- Có quy trình thu hồi và xử lý token bị lộ.
- Dùng sender-constrained token khi mức rủi ro yêu cầu và hệ thống hỗ trợ.

Một access token dạng JWT vẫn có thể là Bearer token. Việc token là JWT hay opaque không thay đổi nguyên tắc bảo vệ credential khi gửi qua Authorization header.

## 3. Client gửi token trong request như thế nào?

Ví dụ request gọi API:

~~~http
GET /v1/orders/482 HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
~~~

Ví dụ dùng curl:

~~~bash
curl https://api.example.com/v1/orders/482 \
  -H "Authorization: Bearer ACCESS_TOKEN_VALUE"
~~~

Ví dụ dùng Fetch API trong trình duyệt:

~~~javascript
const response = await fetch("https://api.example.com/v1/orders/482", {
  method: "GET",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "application/json"
  }
});
~~~

Client chỉ gửi token đến origin/API đã được cấu hình tin cậy. Không tự động gắn cùng một Authorization header vào mọi request hoặc mọi URL do người dùng cung cấp. Một redirect sang host khác có thể làm lộ credential nếu client hoặc HTTP library chuyển tiếp header không an toàn.

Không đặt token trong query string, ví dụ access_token=ACCESS_TOKEN_VALUE. URL thường xuất hiện trong browser history, reverse-proxy access log, analytics, monitoring, crash report và header Referer. Authorization header giảm nhiều đường rò rỉ phổ biến, nhưng bản thân header vẫn có thể bị ghi log nếu hệ thống cấu hình sai.

## 4. Resource server trích xuất Authorization header

Resource server cần có một quy tắc thống nhất để nhận Bearer credential:

1. Đọc Authorization header từ HTTP request.
2. Kiểm tra header có đúng scheme được hỗ trợ hay không.
3. Trích xuất đúng một token value theo cú pháp Bearer.
4. Từ chối header sai định dạng, nhiều credential mơ hồ hoặc token rỗng.
5. Chuyển token sang bước xác minh.
6. Chỉ tiếp tục xử lý API sau khi xác minh và authorization thành công.

Không nên tự tạo nhiều đường nhận token như Authorization header, query parameter, cookie và request body rồi chọn một giá trị bất kỳ. Nhiều nguồn credential có thể tạo hành vi mơ hồ, khiến proxy và ứng dụng hiểu khác nhau hoặc khiến attacker lợi dụng nguồn có ưu tiên thấp hơn.

Nếu hệ thống bắt buộc hỗ trợ một cơ chế khác cho client cũ, cần xác định rõ endpoint, thứ tự ưu tiên và quy tắc từ chối khi request gửi nhiều credential cùng lúc. Với API Bearer thông thường, nên yêu cầu một Authorization header duy nhất.

## 5. Xử lý header thiếu, sai scheme hoặc sai định dạng

Resource server cần phân biệt các trường hợp:

| Tình huống | Xử lý phù hợp |
|---|---|
| Không có Authorization header ở endpoint yêu cầu xác thực | Từ chối truy cập và gửi Bearer challenge |
| Scheme không được hỗ trợ | Không diễn giải credential đó thành Bearer token |
| Header chỉ có từ Bearer nhưng không có token | Từ chối request như credential không hợp lệ |
| Token có khoảng trắng hoặc ký tự sai cú pháp | Từ chối; không tự sửa token |
| Có nhiều Authorization header hoặc nhiều token | Từ chối request mơ hồ |
| Header vượt giới hạn kích thước | Từ chối theo giới hạn HTTP/server đã cấu hình |
| Token được gửi qua query hoặc body trong khi endpoint chỉ hỗ trợ header | Từ chối nguồn credential ngoài hợp đồng |

Authentication scheme trong HTTP không phân biệt chữ hoa/chữ thường. Tuy vậy, resource server nên dùng parser HTTP chuẩn, không viết logic chuỗi quá rộng hoặc chấp nhận định dạng gần đúng. Token value phải được chuyển nguyên vẹn đến bộ xác minh.

Không tự nối hai Authorization header thành một token. Một số proxy hoặc server có thể gộp header trùng tên; cần cấu hình gateway và ứng dụng thống nhất để phát hiện hoặc từ chối trường hợp này trước khi xử lý.

## 6. Nhận header chưa có nghĩa token hợp lệ

Nhận được một chuỗi sau từ Bearer chỉ chứng minh request đã mang một credential có hình dạng phù hợp. Resource server chưa thể tin token cho đến khi hoàn tất bước xác minh.

Các câu hỏi cần trả lời:

- Token do issuer tin cậy nào phát hành?
- Token được phát hành cho resource server này hay một API khác?
- Token còn hiệu lực không?
- Chữ ký hoặc trạng thái token có hợp lệ không?
- Token có scope cần thiết cho endpoint không?
- Client hoặc subject có được phép truy cập đối tượng cụ thể không?
- Token có bị thu hồi hoặc bị ràng buộc với một bằng chứng sở hữu khác không?

Việc parse JWT hoặc đọc payload không xác minh chữ ký. Với opaque token, không thể suy ra tính hợp lệ chỉ bằng cách nhìn chuỗi. Cần thực hiện đúng cơ chế xác minh được issuer công bố.

## 7. Phân biệt access token và ID token

Resource server nhận access token. ID token là thông điệp xác thực dành cho OIDC client, không phải credential mặc định để gọi API.

| Token | Mục đích | Nơi sử dụng |
|---|---|---|
| Access token | Cấp quyền truy cập protected resource | Resource server/API |
| ID token | Cung cấp claim xác thực cho OIDC client | Client xử lý đăng nhập |
| Refresh token | Xin access token mới tại token endpoint | Client gửi đến authorization server |

Không chấp nhận ID token trong Authorization header chỉ vì nó là JWT có chữ ký hợp lệ. Audience của ID token thường là client_id của ứng dụng, không phải API. Resource server cần access token được phát hành cho audience/resource của chính nó và tuân thủ token profile đã thống nhất.

Tương tự, không gửi refresh token đến API. Refresh token chỉ được gửi đến token endpoint theo grant và client policy tương ứng.

## 8. Bảo vệ đường truyền bằng HTTPS

Bearer token có thể bị sử dụng bởi bất kỳ ai lấy được token. Nếu request đi qua HTTP không mã hóa, người có khả năng quan sát đường truyền có thể đọc và sao chép Authorization header.

Các yêu cầu bảo vệ:

- Chỉ cung cấp API qua HTTPS.
- Không cho phép hạ cấp từ HTTPS xuống HTTP đối với request có credential.
- Dùng TLS hiện đại và xác minh chứng thư server.
- Cấu hình reverse proxy/load balancer giữ TLS đúng ranh giới tin cậy.
- Không chuyển tiếp Authorization header đến backend hoặc host ngoài danh sách cho phép.
- Bảo vệ kết nối nội bộ giữa gateway và resource server theo threat model; mạng nội bộ không mặc nhiên đáng tin.
- Dùng HSTS cho web origin khi phù hợp để giảm nguy cơ truy cập nhầm qua HTTP.

Không gửi Bearer token trong URL để “tránh lỗi header”. Nếu một client hoặc proxy không hỗ trợ Authorization header, cần sửa cấu hình hoặc dùng một cơ chế giao tiếp được thiết kế rõ ràng, không chuyển token vào vị trí dễ rò rỉ hơn.

## 9. Không để token xuất hiện trong log, trace và telemetry

Authorization header là dữ liệu nhạy cảm. Nhiều thành phần có thể tự động ghi request headers:

- Web server và reverse proxy.
- API gateway và load balancer.
- APM agent, distributed tracing và error tracker.
- HTTP client debug logs.
- WAF, service mesh và hệ thống giám sát.
- Công cụ ghi phiên terminal hoặc crash report trên thiết bị.

Cần cấu hình redaction cho header Authorization ở mọi lớp. Không chỉ che token ở application log rồi bỏ quên access log của gateway.

Có thể ghi các metadata không nhạy cảm để điều tra, như request ID, endpoint, status code, issuer alias, client reference đã được bảo vệ và lý do từ chối ở mức tổng quát. Không ghi token thô, token prefix dài, refresh token hoặc toàn bộ JWT payload nếu chứa claim nhạy cảm.

Nếu cần liên kết một sự kiện với token cụ thể, dùng một định danh nội bộ hoặc fingerprint được tạo bằng cơ chế bảo vệ phù hợp, không dùng chính token làm correlation ID.

## 10. Reverse proxy và API gateway phải giữ ranh giới tin cậy

Trong kiến trúc phổ biến, request đi qua CDN, WAF, load balancer, API gateway rồi mới đến resource server. Mỗi lớp có thể đọc, loại bỏ hoặc chuyển tiếp Authorization header.

Các nguyên tắc:

- Chỉ gateway tin cậy mới được phép chuyển tiếp Authorization header đến backend.
- Xóa header xác thực giả do client tự khai báo nếu gateway dùng header nội bộ khác.
- Không tin X-Authenticated-User, X-User-ID hoặc X-Client-ID từ Internet trừ khi gateway đã xác thực, xóa giá trị do client gửi và tự ghi đè.
- Không chuyển tiếp token đến upstream tùy ý hoặc URL redirect do client kiểm soát.
- Giới hạn route và audience; token dành cho API A không được chuyển sang API B chỉ vì cùng nằm sau gateway.
- Bảo vệ kết nối gateway-backend và xác định rõ thành phần nào chịu trách nhiệm xác minh token.
- Tránh xác minh ở gateway rồi để backend tin mọi header nhận dạng mà không có ranh giới bảo vệ.

Nếu gateway xác minh token và truyền identity context nội bộ, backend chỉ được tin context đó khi request chắc chắn đến từ gateway tin cậy qua kênh bảo mật. Backend không được tiếp nhận trực tiếp cùng header nội bộ từ client bên ngoài.

## 11. Xác minh JWT access token sau khi nhận header

Nếu access token là JWT, resource server thường kiểm tra:

1. Chữ ký bằng public key tin cậy của issuer, lấy từ metadata/JWKS theo cấu hình.
2. Issuer claim khớp chính xác issuer được tin cậy.
3. Audience chứa định danh API/resource server.
4. exp chưa hết hạn và nbf/iat được xử lý theo profile.
5. Thuật toán ký thuộc allow-list được cấu hình; không tin thuật toán do token tự chọn.
6. Các claim scope/authorization có cấu trúc phù hợp với hợp đồng.
7. Token type hoặc profile phù hợp với access token nếu issuer quy định.
8. Trạng thái thu hồi hoặc sự kiện bảo mật được kiểm tra nếu kiến trúc yêu cầu.

Resource server cần hỗ trợ key rotation của issuer bằng cách tải metadata/JWKS từ endpoint tin cậy, cache hợp lý và xử lý key ID không nhận diện theo policy. Không tải khóa từ URL do token tự cung cấp.

Một JWT có chữ ký hợp lệ vẫn có thể bị từ chối nếu sai audience, hết hạn, sai issuer hoặc không đủ scope. Xác minh chữ ký chỉ là một phần của kiểm tra token.

## 12. Xác minh opaque access token bằng introspection

Opaque access token không chứa claim có thể đọc trực tiếp. Resource server có thể gọi introspection endpoint của authorization server bằng credential của resource server theo cấu hình được hỗ trợ.

Introspection response có thể cho biết token active hay không, subject/client, scope, audience, expiry và các thuộc tính khác theo profile. Resource server cần xác minh response đến từ endpoint tin cậy và áp dụng đúng policy.

Có thể cache kết quả introspection trong thời gian ngắn để giảm tải. Tuy nhiên, cache càng lâu thì thay đổi trạng thái thu hồi càng chậm có hiệu lực. Chọn TTL dựa trên độ nhạy cảm của API và yêu cầu vận hành.

Không gửi opaque token đến một dịch vụ introspection bất kỳ. Chỉ gọi endpoint của authorization server tin cậy qua HTTPS; bảo vệ credential dùng để introspect và redaction token khỏi log.

## 13. Kiểm tra scope và quyền tài nguyên sau xác minh token

Token hợp lệ chưa chắc đủ quyền cho endpoint. Sau khi xác minh token, resource server phải kiểm tra scope và policy của hành động.

Ví dụ:

~~~text
GET /v1/orders/482
Required scope: orders.read

POST /v1/orders/482/cancel
Required scope: orders.cancel
~~~

Nếu token chỉ có orders.read, resource server có thể cho phép đọc đơn hàng nhưng từ chối hủy đơn. Ngoài scope, API vẫn cần kiểm tra quyền trên đối tượng: đơn hàng có thuộc tenant của caller không, workload có được phép truy cập bản ghi này không, người dùng có quan hệ với tài nguyên không.

Scope thường biểu diễn nhóm quyền, không thay thế authorization policy theo từng bản ghi. Không dùng một scope chung như admin cho mọi endpoint nếu có thể chia quyền nhỏ hơn.

## 14. Phản hồi lỗi và WWW-Authenticate

Resource server cần phản hồi nhất quán khi thiếu hoặc sai Bearer credential. HTTP authentication challenge dùng WWW-Authenticate để cho client biết scheme được hỗ trợ và có thể cung cấp mã lỗi theo RFC 6750.

Ví dụ khi thiếu credential:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

Ví dụ token không hợp lệ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Ví dụ token hợp lệ nhưng thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.cancel"
~~~

Ý nghĩa phổ biến:

| Trường hợp | HTTP status thường dùng | Ý nghĩa |
|---|---:|---|
| Không có credential ở endpoint yêu cầu xác thực | 401 | Client cần gửi credential hợp lệ |
| invalid_token | 401 | Token hết hạn, sai, bị thu hồi hoặc không thể xác minh |
| insufficient_scope | 403 | Token hợp lệ nhưng không đủ quyền |
| invalid_request | 400 | Request dùng Bearer credential sai cú pháp hoặc nhiều phương thức không hợp lệ |

Không trả stack trace, chữ ký token, chi tiết khóa hoặc claim nhạy cảm trong error body. Thông tin chẩn đoán nội bộ nên được ghi qua request ID và log đã redaction.

## 15. CORS và Authorization header trong trình duyệt

Khi SPA gọi API ở origin khác, Authorization header thường khiến browser gửi CORS preflight request vì đây không phải header được phép tự do trong mọi cross-origin request.

API cần cấu hình CORS có chủ đích:

- Chỉ cho phép origin được tin cậy.
- Cho phép header Authorization trong Access-Control-Allow-Headers.
- Chỉ cho phép method cần thiết.
- Trả preflight response đúng với origin/method/header đã yêu cầu.
- Không phản chiếu mọi Origin tùy ý.
- Không dùng wildcard origin cùng credentialed cookie request.
- Không nhầm CORS với xác thực hoặc authorization.

CORS chỉ quyết định browser có cho phép JavaScript đọc response trong một số ngữ cảnh cross-origin hay không. Nó không thay thế token validation. Một request ngoài browser vẫn có thể gọi API; resource server phải xác thực và phân quyền độc lập.

Nếu dùng BFF và cookie phiên thay vì Bearer token trực tiếp từ SPA, cần cấu hình CSRF protection cho cookie-based request. Việc chuyển sang BFF thay đổi nơi giữ token, không loại bỏ trách nhiệm bảo vệ API.

## 16. Client gửi Authorization header an toàn trên từng nền tảng

### Web backend

Backend giữ access token ở server-side storage phù hợp và thêm Authorization header khi gọi resource server. Không đưa token xuống HTML, URL hoặc JavaScript nếu không cần. Nếu backend nhận token từ browser để proxy API, cần kiểm tra audience, scope và tránh trở thành confused deputy.

### SPA

SPA có thể gửi Authorization header từ access token lấy được qua Authorization Code + PKCE. Token có thể bị đánh cắp nếu mã JavaScript bị XSS hoặc dependency độc hại. Cân nhắc BFF để giữ token ở server; nếu SPA giữ token, giảm thời gian lưu, tránh localStorage khi threat model không chấp nhận và bảo vệ XSS nghiêm ngặt.

### Mobile

Ứng dụng mobile gửi header qua HTTP client của nền tảng và chỉ gọi origin đã cấu hình. Token cần được giữ trong bộ nhớ hoặc secure storage phù hợp; không ghi vào crash log, clipboard hoặc URL. Khi thiết bị mất, cần có khả năng revoke grant/token phía server.

### CLI và service-to-service

CLI nên lấy token qua luồng phù hợp như Device Authorization Grant hoặc cơ chế workload identity; không yêu cầu người dùng dán token vào command line nếu có lựa chọn an toàn hơn. Service-to-service có thể dùng Client Credentials và cache token theo client/audience/scope. Mỗi request gửi Authorization header đến API đích; không chia sẻ token giữa service không liên quan.

## 17. Chuyển tiếp token và nguy cơ confused deputy

Một backend có thể nhận request từ client A rồi gọi API B. Nếu backend tự động chuyển tiếp mọi Authorization header mà không kiểm tra audience, nó có thể gửi token đến API không được token dành cho.

Rủi ro này có thể dẫn đến:

- Token bị lộ cho upstream hoặc host không liên quan.
- Một API sử dụng token được cấp cho API khác.
- Backend vô tình dùng quyền của chính nó thay mặt người dùng mà không có delegated context phù hợp.
- Header do caller giả mạo được chuyển vào trust boundary nội bộ.
- Token bị phát lại giữa các môi trường hoặc tenant.

Chỉ chuyển tiếp token khi kiến trúc và audience cho phép. Nếu API B cần token riêng, backend có thể cần token exchange hoặc lấy token mới theo cơ chế được authorization server hỗ trợ. Không đổi audience hoặc scope bằng cách sửa payload JWT ở gateway.

## 18. Bearer header và sender-constrained token

Với Bearer token, việc có token là đủ để trình token đó. Một số kiến trúc dùng sender-constrained token để yêu cầu thêm bằng chứng sở hữu khóa hoặc certificate.

- **mTLS-bound access token:** client gửi access token trong Authorization header và đồng thời chứng minh sở hữu certificate tương ứng trong TLS connection. Resource server kiểm tra binding theo profile.
- **DPoP-bound access token:** client dùng scheme DPoP trong Authorization header và gửi DPoP proof ở header riêng. Resource server xác minh proof, method, URI, thời điểm, nonce nếu có và token binding theo DPoP profile.

Không gửi DPoP-bound token như Bearer token rồi bỏ qua proof. Không coi việc dùng mTLS ở token endpoint tự động tạo certificate-bound token; authorization server phải phát hành token có binding và resource server phải thực thi binding đó.

Sender constraint giảm khả năng phát lại token bị đánh cắp, nhưng không thay thế HTTPS, token validation, scope check, log redaction và bảo vệ thiết bị.

## 19. Cache, retry và xử lý token hết hạn

Client có thể cache access token theo đúng client, audience/resource và tập scope. Khi gửi request, client kiểm tra token còn đủ thời gian sống dự kiến cho API call. Không dùng một token có audience khác chỉ vì nó chưa hết hạn.

Nếu API trả 401 invalid_token, client có thể xin token mới theo grant phù hợp và thử lại một lần nếu thao tác có thể retry an toàn. Không lặp vô hạn hoặc retry mọi 401, vì lỗi có thể do audience sai, chữ ký sai hoặc token bị thu hồi.

Với request ghi dữ liệu, cần cân nhắc idempotency trước khi retry. Resource server không nên xử lý một request hai lần chỉ vì client không nhận được response đầu tiên.

Cache-control của protected response cần phù hợp với độ nhạy cảm dữ liệu và mô hình cache. Không để shared cache phục vụ nhầm response chứa dữ liệu cá nhân hoặc dữ liệu theo tenant cho caller khác.

## 20. Các lỗi và tấn công thường gặp

| Lỗi/tấn công | Hậu quả | Kiểm soát |
|---|---|---|
| Gửi token qua HTTP | Token bị nghe lén | Bắt buộc HTTPS và bảo vệ TLS |
| Đưa token vào URL | Rò rỉ qua history, log, referrer | Chỉ dùng Authorization header theo hợp đồng |
| Log toàn bộ Authorization | Lộ credential trong hệ thống quan sát | Redact header ở mọi lớp |
| Chấp nhận nhiều header mơ hồ | Proxy và app hiểu khác nhau | Từ chối duplicate/malformed credential |
| Tin header identity từ client | Giả mạo principal | Chỉ tin context do gateway xác thực và ghi đè |
| Chuyển token sang host khác | Credential leak | Allowlist upstream và kiểm tra audience |
| Chấp nhận ID token làm access token | Nhầm mục đích và audience | Yêu cầu access token dành cho API |
| Chỉ parse JWT mà không verify | Chấp nhận token giả | Xác minh chữ ký, issuer, audience và thời hạn |
| Bỏ kiểm tra scope/object policy | Truy cập vượt quyền | Authorization theo endpoint và tài nguyên |
| CORS cấu hình quá rộng | Tăng bề mặt tấn công browser | Allowlist origin/header/method |

## 21. Ví dụ tổng hợp: API đơn hàng nhận Bearer token

Một ứng dụng web gọi API đơn hàng để đọc đơn hàng 482. Client lấy access token từ authorization server theo luồng đăng nhập đã cấu hình và gửi:

~~~http
GET /v1/orders/482 HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
~~~

API gateway nhận request qua HTTPS, redaction Authorization khỏi access log và chỉ chuyển tiếp request đến orders-api đã cấu hình. Resource server trích xuất đúng một Bearer token, xác minh chữ ký/issuer/audience/exp theo issuer tin cậy, sau đó kiểm tra scope orders.read.

Sau khi scope hợp lệ, API tiếp tục kiểm tra đơn hàng 482 thuộc tenant mà principal được phép truy cập. Nếu token hợp lệ nhưng thiếu orders.read, server trả 403. Nếu token hết hạn hoặc sai audience, server trả 401 và Bearer challenge phù hợp. Không trả nội dung token hoặc claim nhạy cảm trong lỗi.

Nếu API gateway phải gọi một API khác, nó không tự chuyển tiếp token hiện tại nếu audience không phù hợp. Nó dùng cơ chế lấy token dành cho API đích theo policy, hoặc từ chối request nếu không có delegated authorization phù hợp.

## 22. Checklist nhận access token qua Authorization header

Trước khi đưa resource server vào production, hãy xác nhận:

- [ ] API nhận Bearer access token qua Authorization header theo một quy tắc duy nhất.
- [ ] Parser xử lý scheme không phân biệt hoa/thường nhưng giữ nguyên token value.
- [ ] Từ chối header thiếu token, malformed, duplicate hoặc nhiều credential mơ hồ.
- [ ] Không nhận token qua URL/query string; không có fallback ngầm giữa header, cookie và body.
- [ ] Bắt buộc HTTPS cho client-to-gateway và các trust boundary cần bảo vệ.
- [ ] Authorization header được redaction khỏi proxy, gateway, app log, trace và telemetry.
- [ ] Gateway chỉ chuyển tiếp header đến upstream được cho phép.
- [ ] Backend không tin identity header do client gửi.
- [ ] Phân biệt access token, ID token và refresh token.
- [ ] Xác minh JWT hoặc introspect opaque token theo issuer tin cậy.
- [ ] Kiểm tra audience, expiry, issuer, scope và authorization trên từng tài nguyên.
- [ ] Trả 401/403 và WWW-Authenticate phù hợp; không tiết lộ dữ liệu nhạy cảm.
- [ ] CORS chỉ cho phép origin, method và Authorization header cần thiết.
- [ ] Client không gửi token đến host tùy ý hoặc chuyển tiếp qua redirect không an toàn.
- [ ] Có xử lý token hết hạn, retry có giới hạn, idempotency và revocation.
- [ ] Nếu dùng DPoP/mTLS sender constraint, resource server thực thi đầy đủ proof/binding.
- [ ] Có kiểm thử token sai audience, hết hạn, thiếu scope, header trùng, header quá dài, log redaction và proxy forwarding.

## 23. Những điểm cần ghi nhớ

- Bearer access token thường được gửi bằng Authorization header với scheme Bearer.
- Token là credential: ai sở hữu token có thể sử dụng trong phạm vi token cho phép nếu không có sender constraint.
- Nhận và trích xuất header chưa phải xác minh token; resource server còn phải kiểm tra issuer, chữ ký/trạng thái, audience, thời hạn và quyền.
- Access token dành cho API; ID token dành cho OIDC client; refresh token dành cho token endpoint.
- Không đưa token vào URL, query string, log, trace, analytics hoặc error report.
- HTTPS, redaction, proxy trust boundary và kiểm tra audience giúp hạn chế token leakage.
- Scope không thay thế kiểm tra quyền trên từng đối tượng và tenant.
- 401 thường dành cho credential thiếu/không hợp lệ; 403 dành cho token hợp lệ nhưng không đủ quyền.
- CORS không phải cơ chế xác thực; API vẫn phải xác minh token độc lập.
- DPoP và mTLS có thể ràng buộc token với bằng chứng sở hữu; phải thực thi đúng profile thay vì coi token là Bearer thông thường.

Khi nhận access token, hãy giữ một đường đi rõ ràng từ client qua HTTPS và gateway đến resource server: header được trích xuất nhất quán, credential không bị ghi log hoặc chuyển nhầm host, token được xác minh theo issuer/audience và quyền được kiểm tra trên tài nguyên cụ thể. Authorization header là cách vận chuyển credential; quyết định tin cậy vẫn nằm ở resource server.

