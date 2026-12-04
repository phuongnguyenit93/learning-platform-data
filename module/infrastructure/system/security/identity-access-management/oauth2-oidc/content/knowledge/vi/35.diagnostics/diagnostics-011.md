# Thu thập thông tin lỗi mà không sao chép token thật

Khi tích hợp OAuth 2.0 và OpenID Connect (OIDC), lỗi có thể xuất hiện ở nhiều chặng: chuyển hướng đến authorization server, đăng nhập và consent, callback, đổi authorization code, refresh token, xác minh ID token, gọi UserInfo hoặc truy cập resource server. Để tìm nguyên nhân, đội phát triển cần bằng chứng đủ chi tiết về thời điểm, thành phần, bước xử lý và mã lỗi. Tuy nhiên, token và dữ liệu xác thực là credential nhạy cảm. Sao chép chúng vào ticket, chat, email, ảnh chụp màn hình hoặc log có thể biến một lỗi vận hành thành sự cố lộ tài khoản.

Nguyên tắc chẩn đoán an toàn là **thu thập sự kiện và metadata cần thiết, không thu thập credential**. Ghi lại giai đoạn xảy ra lỗi, mã lỗi chuẩn, request ID, phiên bản ứng dụng, môi trường và kết quả kiểm tra. Loại bỏ access token, refresh token, ID token, authorization code, PKCE verifier, cookie, client secret, private key và proof khỏi log ngay tại nguồn. Không yêu cầu người dùng gửi token thật để chứng minh lỗi.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này hướng dẫn cách thu thập bằng chứng lỗi OAuth/OIDC an toàn, tạo log có cấu trúc, che dữ liệu nhạy cảm, tái hiện lỗi bằng tài khoản và credential thử nghiệm, đồng thời xử lý khi phát hiện token đã bị lộ. Nội dung áp dụng cho web, mobile, API và service-to-service; không phụ thuộc Java, Spring hoặc Spring Security.

## Chẩn đoán cần biết điều gì?

Một báo cáo hữu ích phải giúp người xử lý xác định:

1. Lỗi xảy ra ở bước nào trong flow?
2. Thành phần nào phát hiện lỗi: client, browser, authorization server, token endpoint, UserInfo hay resource server?
3. Request thuộc môi trường, ứng dụng và phiên bản nào?
4. Mã lỗi hoặc loại kiểm tra thất bại là gì?
5. Lỗi có thể tái hiện bằng tài khoản thử nghiệm không?
6. Có request ID hoặc trace ID để tìm sự kiện tương ứng ở phía server không?
7. Credential có dấu hiệu bị lộ hoặc bị sử dụng bất thường không?

Thông tin này thường đủ để phân biệt lỗi cấu hình, lỗi giao thức, lỗi mạng, lỗi đồng hồ, lỗi xác minh token và lỗi quyền truy cập. Giá trị token thật hiếm khi cần thiết để trả lời những câu hỏi trên.

## Những dữ liệu tuyệt đối không đưa vào ticket hoặc log thông thường

Không sao chép các giá trị sau vào ticket hỗ trợ, chat nhóm, email, ảnh chụp màn hình, telemetry hoặc log không được thiết kế để giữ credential:

| Dữ liệu | Vì sao nhạy cảm | Cách xử lý |
|---|---|---|
| Access token | Có thể cho phép gọi API theo quyền được cấp | Loại bỏ hoàn toàn; chỉ ghi token validation result và request ID |
| Refresh token | Có thể xin access token mới và duy trì quyền truy cập | Không ghi hoặc gửi; nếu bị lộ, xử lý như credential compromise |
| ID token | Có thể chứa subject và claim cá nhân, thông tin xác thực | Không ghi toàn bộ token hoặc payload đã decode; chỉ ghi kết quả kiểm tra cần thiết |
| Authorization code | Có thể bị đổi lấy token nếu giao dịch và PKCE bị chiếm | Redact khỏi callback URL, proxy log và browser history capture |
| PKCE code_verifier | Bí mật gắn với giao dịch đổi code | Không ghi; chỉ ghi trạng thái verifier có khớp hay không |
| Client secret | Xác thực confidential client | Không ghi; lưu trong secret manager và chỉ tham chiếu bằng secret ID |
| Private key | Có thể giả mạo client hoặc ký token/proof | Không xuất hoặc đính kèm; dùng key ID/thumbprint đã được phê duyệt |
| Client assertion | Có thể dùng để xác thực client trong thời gian hiệu lực | Không ghi JWT assertion; chỉ ghi loại phương thức và kết quả xác minh |
| Cookie/session ID | Có thể chiếm phiên ứng dụng | Che toàn bộ giá trị; dùng request ID riêng để tương quan |
| DPoP proof | Có thể chứa public key, request binding và thông tin phiên | Không ghi JWT proof thô; ghi kết quả kiểm tra và mã lỗi |
| mTLS private key hoặc certificate bundle có khóa | Có thể giả mạo client | Không đính kèm; chỉ ghi certificate serial/thumbprint đã được phân loại phù hợp |
| SAML assertion hoặc token legacy | Có thể chứa claim và quyền truy cập | Không đính kèm nguyên văn; dùng công cụ kiểm tra trong môi trường bảo mật |

Authorization code thường chỉ dùng một lần và có thời hạn ngắn, nhưng vẫn là dữ liệu nhạy cảm. Không vì code nhanh hết hạn mà đưa nó vào ticket. PKCE verifier, state và nonce cũng cần được bảo vệ như dữ liệu giao dịch: state và nonce không phải access token, nhưng có thể giúp liên kết hoặc chiếm luồng xác thực nếu bị lộ đúng thời điểm.

JWT đã decode không phải dữ liệu vô hại. Payload có thể chứa sub, email, tenant, role, scope, địa chỉ hoặc thông tin cá nhân khác. Chữ ký JWS bảo vệ tính toàn vẹn, không mã hóa payload. Không dán JWT hoặc toàn bộ payload vào ticket chỉ vì token trông giống JSON.

## Những metadata an toàn nên thu thập

Ưu tiên allowlist các trường đã xác định trước thay vì ghi toàn bộ request rồi cố gắng redact sau. Một sự kiện chẩn đoán thường có thể gồm:

| Trường | Ví dụ | Lưu ý |
|---|---|---|
| timestamp | 2026-12-04T12:30:45Z | Dùng UTC và độ chính xác phù hợp |
| request_id | req-7d31c2 | Mã ngẫu nhiên, không chứa token hoặc PII |
| trace_id | 4bf92f3577b34da6a3ce929d0e0e4736 | Theo chuẩn tracing nếu có |
| environment | staging | Lấy từ cấu hình server, không tin giá trị do caller gửi |
| service | orders-api | Tên thành phần xử lý |
| app_version | 4.8.1 | Phiên bản client hoặc server liên quan |
| operation | token_exchange | Tên bước xử lý, không chứa request body |
| protocol_stage | token_endpoint | Authorization, callback, token, UserInfo hoặc resource API |
| issuer_alias | corporate-idp-prod | Alias đã cấu hình; tránh lấy issuer tùy ý từ request |
| client_id | portal-prod | Client ID thường là identifier công khai, nhưng vẫn kiểm soát theo chính sách |
| grant_type | authorization_code | Loại grant, không ghi code hoặc token |
| response_type | code | Tham số flow không chứa credential |
| http_status | 400 | Mã trạng thái HTTP |
| oauth_error | invalid_grant | Mã lỗi chuẩn nếu được trả về |
| validation_result | issuer_mismatch | Mã lý do nội bộ, không ghi token |
| duration_ms | 184 | Thời gian xử lý |
| correlation_id | corr-91a0 | ID dùng nối các log liên quan |

Không phải mọi trường đều cần ở mọi môi trường. Client ID, tenant ID, issuer, scope, IP address hoặc user identifier có thể là dữ liệu nhạy cảm theo chính sách tổ chức. Dùng alias, mã giả danh hoặc phân loại dữ liệu khi cần; chỉ thu thập trường có mục đích điều tra cụ thể.

Một request ID nên được tạo ngẫu nhiên và không suy ra từ token, email, số điện thoại hoặc session ID. Request ID có thể được truyền qua các thành phần tin cậy để nối log, nhưng không được dùng làm credential.

## Phân loại lỗi theo từng chặng OAuth/OIDC

Chẩn đoán hiệu quả bắt đầu bằng việc xác định flow đã đi đến đâu:

| Chặng | Dấu hiệu lỗi | Metadata hữu ích |
|---|---|---|
| Discovery | Không tải được metadata hoặc issuer không khớp | issuer alias, discovery host, HTTP status, metadata validation result |
| Authorization request | OP trả error hoặc request bị từ chối | response_type, client_id, scope names đã được phân loại, redirect URI alias, OAuth error |
| Login/consent | Người dùng hủy, bị khóa hoặc consent bị từ chối | kết quả tương tác, mã lỗi tổng quát, correlation ID; tránh ghi dữ liệu đăng nhập |
| Callback | state không khớp, response sai issuer hoặc lỗi redirect | callback route alias, state validation result, issuer check result |
| Token exchange | invalid_grant, invalid_client hoặc timeout | grant_type, client_id, endpoint alias, HTTP status, OAuth error |
| ID token validation | Sai chữ ký, issuer, audience, nonce hoặc thời hạn | validation failure code, kid alias, clock skew, issuer alias |
| UserInfo | Token không hợp lệ hoặc sub không khớp | endpoint alias, status, sub-match result; không ghi response chứa claim |
| Resource API | 401 invalid_token hoặc 403 insufficient_scope | API audience, scope decision, token validation result, request ID |
| Refresh | invalid_grant, rotation replay hoặc timeout | refresh operation ID, token family reference được bảo vệ, error code; không ghi refresh token |
| Logout/revocation | Endpoint lỗi hoặc session vẫn hoạt động | operation, provider alias, response status, session invalidation result |

Mã lỗi chỉ cho biết một phần nguyên nhân. Ví dụ invalid_grant có thể liên quan code hết hạn/đã dùng, redirect URI hoặc PKCE không khớp, refresh token bị thu hồi hoặc grant không còn hợp lệ. Cần xem thêm giai đoạn, thời điểm và log ở authorization server bằng correlation ID, không phỏng đoán từ một mã lỗi.

## OAuth error và HTTP status

OAuth/OIDC có thể trả error code trong authorization response hoặc token response. Một số lỗi thường gặp:

| Error | Ý nghĩa khái quát | Hướng điều tra |
|---|---|---|
| invalid_request | Request thiếu, sai hoặc có tham số không hợp lệ | Kiểm tra tên/thành phần tham số, redirect URI và request schema |
| unauthorized_client | Client không được phép dùng flow/grant đó | Kiểm tra client registration và grant type được bật |
| access_denied | Người dùng hoặc policy từ chối request | Kiểm tra consent, policy và trạng thái người dùng |
| unsupported_response_type | OP không hỗ trợ response type được yêu cầu | Kiểm tra flow và cấu hình client |
| invalid_scope | Scope không hợp lệ hoặc không được cấp | Kiểm tra scope được đăng ký và policy |
| server_error | OP gặp lỗi xử lý | Dùng request ID để tra log phía OP |
| temporarily_unavailable | Dịch vụ tạm thời không sẵn sàng | Kiểm tra trạng thái dịch vụ và retry policy |
| invalid_client | Client authentication không hợp lệ | Kiểm tra credential reference, key/certificate và client registration |
| invalid_grant | Authorization grant hoặc refresh grant không còn hợp lệ | Kiểm tra code/refresh lifecycle, PKCE, redirect URI, rotation và revocation |
| unsupported_grant_type | Token endpoint không hỗ trợ grant type | Kiểm tra request và capability của provider |

Không ghi nguyên văn error_description nếu chưa kiểm tra. Mô tả lỗi có thể chứa URL nội bộ, dữ liệu request, tên tài khoản hoặc thông tin triển khai. Chuẩn hóa thành mã lỗi nội bộ và giữ chi tiết cần thiết trong log bảo mật có kiểm soát truy cập.

HTTP status cũng cần được diễn giải theo ngữ cảnh:

- **400:** request hoặc grant có vấn đề; xem OAuth error code.
- **401:** thiếu hoặc token không hợp lệ; kiểm tra WWW-Authenticate và validation result.
- **403:** token có thể hợp lệ nhưng không đủ quyền hoặc policy từ chối.
- **429:** bị giới hạn tốc độ; xem quota và retry-after.
- **5xx:** lỗi phía server/gateway; dùng request ID và trace để xác định thành phần.
- **Timeout/TLS/DNS:** chưa chắc request đã đến server; kiểm tra network telemetry và server-side correlation.

Không retry vô hạn với invalid_grant hoặc invalid_client. Retry chỉ phù hợp với lỗi tạm thời và phải có backoff, jitter, giới hạn số lần cùng cơ chế chống gửi đồng thời refresh token.

## Chẩn đoán ID token validation mà không ghi token

Khi ID token validation thất bại, log nên ghi mã kiểm tra nào thất bại thay vì ghi toàn bộ token:

| Kiểm tra | Mã chẩn đoán gợi ý |
|---|---|
| Chữ ký không xác minh được | signature_invalid |
| Không tìm thấy key phù hợp | signing_key_not_found |
| Issuer không khớp | issuer_mismatch |
| Audience không chứa client ID | audience_mismatch |
| azp không hợp lệ khi cần kiểm tra | authorized_party_mismatch |
| Nonce không khớp | nonce_mismatch |
| Token hết hạn | token_expired |
| Token chưa có hiệu lực theo nbf | token_not_yet_valid |
| Thuật toán không được phép | signing_algorithm_rejected |
| Clock skew vượt ngưỡng | clock_skew_exceeded |

Có thể ghi kid hoặc thumbprint của public key nếu chính sách cho phép, nhưng không ghi private key, toàn bộ JWT header/payload hoặc token. kid là metadata tham chiếu đến khóa, không phải bí mật; tuy vậy cần tránh để nó trở thành dữ liệu do attacker điều khiển gây log injection hoặc làm phình log.

Nếu token validation phụ thuộc JWKS, ghi issuer alias, JWKS cache age, kết quả tải key, kid lookup result và trạng thái cache. Không ghi nội dung toàn bộ JWKS nếu không cần; không tự động tải key từ URL do token cung cấp.

## Chẩn đoán resource server và quyền truy cập

Khi API từ chối request, cần phân biệt:

- Token không hợp lệ: chữ ký, issuer, audience, exp, nbf hoặc token profile sai.
- Token hợp lệ nhưng thiếu scope/permission.
- Subject không có quyền trên resource cụ thể.
- Tenant context không khớp.
- Sender constraint không hợp lệ: DPoP proof hoặc mTLS certificate binding thất bại.
- Policy từ chối do trạng thái tài khoản, risk signal hoặc yêu cầu xác thực lại.

Log nên ghi kết quả kiểm tra theo mã có cấu trúc, ví dụ:

~~~json
{
  "timestamp": "2026-12-04T12:30:45Z",
  "request_id": "req-7d31c2",
  "service": "orders-api",
  "environment": "staging",
  "operation": "GET /orders",
  "authn_result": "valid",
  "issuer_alias": "idp-staging",
  "audience_result": "match",
  "scope_result": "missing_required_scope",
  "http_status": 403
}
~~~

Đây là ví dụ log đã loại credential. Không ghi Authorization header, cookie, token payload hoặc claim cá nhân chỉ để giải thích quyết định. Nếu cần xác định subject, dùng reference giả danh có kiểm soát và chỉ lưu khi có căn cứ nghiệp vụ.

401 và 403 không nên bị gộp thành một lỗi chung. 401 thường liên quan xác thực credential; 403 thường biểu thị request đã xác thực nhưng không được phép. API cần trả error response nhất quán mà không tiết lộ thông tin nội bộ cho caller.

## Thiết kế redaction tại nguồn

Redaction cần xảy ra trước khi dữ liệu được ghi vào log, trace, crash report hoặc telemetry. Nếu ghi token vào log rồi mới chạy job che dữ liệu, token đã có thể bị sao chép sang hệ thống lưu trữ, backup, index hoặc alert.

### Ưu tiên allowlist

Thiết kế log theo danh sách trường được phép:

- timestamp, request ID, trace ID.
- environment và service name.
- operation/stage và HTTP status.
- mã lỗi chuẩn hóa.
- kết quả validation dạng boolean hoặc reason code.
- duration và retry count.
- issuer/client/resource alias đã được phân loại.

Không ghi toàn bộ request/response object, header map, cookie jar, token response hoặc exception context nguyên bản. Allowlist thường an toàn hơn denylist vì thư viện và giao thức có thể thêm trường mới mà bộ lọc cũ chưa biết.

### Redact header và body nhạy cảm

Các trường cần loại khỏi log gồm:

~~~text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
access_token
refresh_token
id_token
client_secret
client_assertion
code
code_verifier
assertion
DPoP
~~~

Danh sách thực tế cần bao gồm biến thể tên trường, header tùy chỉnh và trường lồng nhau theo cách triển khai. Không chỉ lọc đúng chữ thường/hoa; cần chuẩn hóa tên header và xử lý URL-encoded, JSON, form body và nested payload.

Đừng dùng regex đơn giản như phương án duy nhất để che JWT. Token có thể xuất hiện trong URL, chuỗi exception, object đã serialize hoặc header tùy chỉnh. Thiết kế logger để không capture dữ liệu nhạy cảm từ đầu, rồi bổ sung kiểm thử redaction.

### Kiểm tra redaction

- Tạo request thử nghiệm chứa token giả có marker dễ nhận biết.
- Gửi qua các luồng log, trace, proxy, analytics và crash reporting.
- Tìm marker trong mọi sink và index được phép kiểm tra.
- Xác nhận token giả không xuất hiện trong log thô hoặc bản sao.
- Kiểm tra cả header, query string, body, exception và retry log.
- Chạy lại khi nâng cấp SDK, HTTP client, gateway hoặc APM agent.

Không dùng token production làm dữ liệu kiểm thử redaction. Token giả phải có issuer/test key không được tin cậy ở production và không có quyền truy cập tài nguyên thật.

## Tạo báo cáo lỗi an toàn

Một báo cáo tốt mô tả cách tái hiện, kết quả mong đợi, kết quả thực tế và bằng chứng không chứa credential.

Mẫu:

~~~text
Title: Token exchange trả invalid_grant trong staging

Environment: staging
Application version: 4.8.1
Client ID: portal-staging
Issuer alias: idp-staging
Operation: authorization_code token exchange
Timestamp UTC: 2026-12-04T12:30:45Z
Request ID: req-7d31c2
HTTP status: 400
OAuth error: invalid_grant
Observed stage: token endpoint
Expected: access token được cấp sau callback hợp lệ
Actual: token endpoint từ chối grant
Reproduction: tài khoản thử nghiệm, browser sạch, thực hiện login và callback một lần
Credential attached: none
Sensitive data: redacted
~~~

Nếu cần đính kèm HAR, screenshot hoặc trace:

1. Tạo bản sao từ tài khoản và môi trường thử nghiệm.
2. Redact Authorization, Cookie, Set-Cookie, code, state, nonce, code_verifier và mọi token.
3. Kiểm tra query string, request body, response body, redirect URL và header.
4. Loại bỏ dữ liệu cá nhân không liên quan.
5. Mở file sau redaction và tìm lại các marker/token pattern.
6. Ghi rõ ai đã tạo, ai đã kiểm tra và kênh chia sẻ được phê duyệt.

HAR thường lưu toàn bộ header, cookie, URL redirect và response body. Không gửi HAR nguyên bản chỉ vì công cụ browser xuất file tự động.

## Tái hiện lỗi bằng dữ liệu thử nghiệm

Khi cần phân tích sâu, hãy tạo điều kiện tái hiện không sử dụng credential production:

- Dùng tenant và tài khoản thử nghiệm có dữ liệu tổng hợp.
- Dùng client registration và issuer của môi trường test/staging.
- Dùng token giả hoặc token test có scope tối thiểu.
- Tạo request ID mới cho mỗi lần thử.
- Ghi lại phiên bản ứng dụng, cấu hình alias và thời gian UTC.
- Thử từng thay đổi một để xác định nguyên nhân.
- Không copy refresh token production sang thiết bị phát triển.
- Không yêu cầu người dùng gửi password, OTP, authorization code hoặc token.

Nếu lỗi chỉ xuất hiện ở production, thu thập log đã redact từ server và correlation ID. Không cần sao chép token thật sang máy cá nhân để debug. Nếu phải kiểm tra credential theo quy trình sự cố, thực hiện trong môi trường bảo mật được phê duyệt với quyền truy cập tối thiểu và audit.

## Đồng bộ thời gian và chẩn đoán clock skew

Token có các mốc thời gian như exp, nbf và iat. Đồng hồ giữa client, authorization server và resource server lệch có thể khiến token bị xem là hết hạn hoặc chưa có hiệu lực.

Thu thập:

- Thời gian UTC của từng thành phần.
- Trạng thái đồng bộ NTP hoặc time service.
- Clock offset ước tính và độ trễ request.
- Mã lỗi token_expired, token_not_yet_valid hoặc clock_skew_exceeded.
- Cấu hình clock tolerance/leeway đang dùng.

Không ghi toàn bộ token chỉ để xem exp/iat. Có thể log thời điểm kiểm tra và kết quả so sánh; nếu cần claim thời gian, dùng token thử nghiệm. Clock tolerance phải có giới hạn hợp lý, không tăng quá lớn để che lỗi đồng bộ.

## Chẩn đoán TLS, DNS, CORS và redirect

Không phải mọi lỗi đăng nhập đều là lỗi token. Một số lỗi xảy ra trước khi token được phát hành:

| Dấu hiệu | Bằng chứng an toàn |
|---|---|
| DNS không phân giải được endpoint | Host alias, resolver result, thời điểm và mã lỗi |
| TLS handshake thất bại | Endpoint alias, TLS version, certificate chain validation result, mã lỗi; không gửi private key |
| CORS chặn callback/API | Origin đã phân loại, method, preflight status, response header liên quan |
| Redirect URI mismatch | Redirect URI alias/registration ID và kết quả exact-match; tránh ghi query có code |
| Proxy timeout | Request ID, upstream alias, connect/read timeout và duration |
| JWKS fetch thất bại | Issuer alias, JWKS endpoint alias, status, cache age |

Không vô hiệu hóa TLS verification để “thử xem có chạy không”. Không thêm wildcard redirect URI hoặc CORS origin tùy ý để xử lý sự cố production. Thay đổi cấu hình phải theo quy trình được phê duyệt và có thời hạn.

## Quy trình chẩn đoán theo từng bước

1. **Xác định phạm vi:** môi trường, ứng dụng, phiên bản, người bị ảnh hưởng theo reference giả danh và thời điểm.
2. **Xác định protocol stage:** discovery, authorization, callback, token, UserInfo, API, refresh hay logout.
3. **Tìm request ID/trace ID:** nối sự kiện giữa client, gateway, OP và resource server.
4. **Đọc error code:** phân loại OAuth error, HTTP status hoặc validation reason.
5. **Kiểm tra cấu hình đã công bố:** issuer, client registration, redirect URI, audience, scope, endpoint alias và thời hạn.
6. **Kiểm tra hạ tầng:** DNS, TLS, clock sync, proxy, CORS, rate limit và trạng thái dịch vụ.
7. **Tái hiện bằng tài khoản test:** dùng credential test và dữ liệu tổng hợp.
8. **Thu thập bằng chứng đã redact:** log có cấu trúc, trace đã lọc, screenshot không có token.
9. **Đánh giá dấu hiệu compromise:** kiểm tra refresh replay, đăng nhập bất thường, key/certificate anomaly hoặc token xuất hiện ở sink không mong muốn.
10. **Khắc phục và xác minh:** sửa cấu hình/policy, chạy lại test, xác nhận không còn lộ dữ liệu và lưu kết quả điều tra.

Không thay đổi nhiều biến cùng lúc. Nếu vừa đổi issuer, redirect URI, scope và clock tolerance, sẽ khó xác định nguyên nhân thực sự và dễ che một lỗi bảo mật bằng một cấu hình yếu hơn.

## Nếu token thật đã bị lộ

Nếu phát hiện access token, refresh token, authorization code hoặc credential thật xuất hiện trong ticket/log/chat:

1. Không sao chép hoặc phát tán lại giá trị đó để “xác nhận”.
2. Giới hạn quyền truy cập vào nơi chứa dữ liệu bị lộ và lưu lại vị trí, thời điểm, phạm vi người đã truy cập.
3. Xác định loại credential, issuer, client, grant, thời hạn và resource liên quan bằng metadata an toàn.
4. Với refresh token hoặc credential còn khả năng sử dụng, thực hiện revocation/rotation theo quy trình incident response.
5. Với access token, đánh giá TTL, audience và khả năng chặn qua introspection, denylist hoặc trạng thái phiên; JWT tự xác minh có thể còn hiệu lực đến exp.
6. Nếu authorization code bị lộ, đánh giá giao dịch, PKCE binding, redirect URI và khả năng code đã được đổi; hủy grant/session liên quan nếu cần.
7. Xóa hoặc hạn chế bản sao ở ticket, chat, log index, trace, export và backup theo quy trình retention/incident.
8. Kiểm tra log truy cập để xác định credential có bị sử dụng bất thường không.
9. Ghi lại hành động ứng phó bằng request ID, credential reference và thời điểm, không ghi giá trị credential.

Không giả định xóa một message hoặc ticket là đủ. Credential có thể đã được lưu trong notification, export, backup, email hoặc hệ thống tích hợp. Xử lý theo quy trình sự cố và chính sách lưu giữ dữ liệu.

## Ví dụ: refresh token bị ghi vào debug log

Một ứng dụng backend gặp lỗi refresh và debug logger ghi toàn bộ token response. Đội vận hành phát hiện log chứa refresh token:

1. Tạm dừng logger hoặc phiên bản phát sinh log và chặn việc ghi thêm credential.
2. Xác định log sink, index, export, dashboard và thời gian dữ liệu đã tồn tại.
3. Dùng request ID và thời gian để xác định client/grant liên quan; không sao chép refresh token vào ticket.
4. Thu hồi refresh token/grant theo chính sách và kiểm tra refresh replay hoặc request bất thường.
5. Nếu access token đã được cấp từ refresh token, đánh giá khả năng vô hiệu hóa và thời gian còn hiệu lực.
6. Hạn chế quyền truy cập log, xóa/redact bản sao theo quy trình được phê duyệt và kiểm tra backup/retention.
7. Sửa logger theo allowlist, thêm test marker và xác minh token giả không còn xuất hiện.
8. Ghi incident report với phạm vi, thời gian, hành động thu hồi và kết quả kiểm tra.

Không chỉ che token ở giao diện log viewer. Dữ liệu phải được ngăn ghi từ đầu và các bản sao đã phát sinh phải được xử lý.

## Những lỗi thường gặp

- Yêu cầu người dùng gửi access token hoặc refresh token để tái hiện lỗi.
- Dán ID token đã decode vào ticket vì nghĩ payload không nhạy cảm.
- Ghi toàn bộ HTTP request/response hoặc Authorization header để debug.
- Cho rằng authorization code ngắn hạn nên có thể ghi log.
- Chỉ redact access_token mà bỏ quên refresh_token, id_token, code_verifier hoặc client_assertion.
- Redact sau khi log đã được gửi đến SIEM/APM.
- Dùng regex denylist làm lớp bảo vệ duy nhất.
- Dùng email hoặc sub thật làm correlation ID.
- Ghi error_description nguyên văn mà không kiểm tra dữ liệu bên trong.
- Dùng token production để kiểm thử logger hoặc chia sẻ HAR.
- Tăng clock tolerance quá mức hoặc tắt TLS validation để làm lỗi biến mất.
- Retry vô hạn với invalid_grant hoặc gửi đồng thời cùng refresh token.
- Chỉ xóa token khỏi ticket mà quên log index, export, notification và backup.
- Nhầm 401 invalid_token với 403 insufficient_scope.

## Checklist thu thập bằng chứng

- [ ] Xác định môi trường, service, phiên bản, thời gian UTC và protocol stage.
- [ ] Tạo request ID/trace ID ngẫu nhiên để nối log.
- [ ] Thu thập client ID, issuer alias, grant type và endpoint alias theo chính sách.
- [ ] Ghi OAuth error code, HTTP status, validation reason và duration.
- [ ] Không ghi access token, refresh token, ID token, authorization code hoặc PKCE verifier.
- [ ] Không ghi client secret, private key, client assertion, DPoP proof hoặc cookie.
- [ ] Không dán JWT payload, UserInfo response hoặc claim cá nhân vào ticket.
- [ ] Thiết kế logger theo allowlist và redact ngay tại nguồn.
- [ ] Kiểm thử header, query, body, redirect URL, exception, trace và crash report.
- [ ] Tái hiện bằng tài khoản, client và token test; dùng dữ liệu tổng hợp.
- [ ] Kiểm tra clock, DNS, TLS, CORS, redirect URI, JWKS và rate limit bằng metadata an toàn.
- [ ] Nếu credential thật bị lộ, khởi động incident response, revoke/rotate và kiểm tra các bản sao.
- [ ] Giới hạn quyền truy cập, retention và kênh chia sẻ của bằng chứng.
- [ ] Xác minh sau khắc phục rằng log không còn chứa credential.

## Tự kiểm tra

1. Vì sao không nên yêu cầu người dùng gửi access token hoặc refresh token khi báo lỗi?
2. Authorization code, state, nonce và PKCE verifier khác nhau thế nào về vai trò và cách bảo vệ?
3. Vì sao JWT đã decode vẫn có thể chứa dữ liệu nhạy cảm?
4. Những metadata nào đủ để điều tra lỗi token exchange mà không cần token thật?
5. Làm thế nào phân biệt invalid_grant, invalid_client, 401 invalid_token và 403 insufficient_scope?
6. Vì sao redaction phải xảy ra tại nguồn thay vì sau khi log được lưu?
7. Vì sao allowlist log thường an toàn hơn ghi toàn bộ request rồi dùng denylist?
8. Khi ID token validation thất bại, nên ghi reason code nào thay vì token?
9. Cần xử lý những nơi nào nếu refresh token đã xuất hiện trong log?
10. Vì sao cần tái hiện lỗi bằng tài khoản và credential thử nghiệm?

Người học nắm vững bài này khi có thể lập báo cáo lỗi OAuth/OIDC đủ để điều tra, phân loại lỗi theo protocol stage, tạo log có cấu trúc và redaction tại nguồn, tái hiện bằng dữ liệu thử nghiệm, đồng thời xử lý đúng quy trình khi credential thật bị lộ.
