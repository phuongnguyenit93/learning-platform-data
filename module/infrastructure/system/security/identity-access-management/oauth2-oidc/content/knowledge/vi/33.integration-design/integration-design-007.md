# Quản lý lỗi giao thức và trải nghiệm người dùng

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, một luồng đăng nhập hoặc cấp quyền đi qua nhiều thành phần: ứng dụng khách (client), trình duyệt, authorization server (AS), OpenID Provider (OP), token endpoint, UserInfo endpoint và resource server (RS). Mỗi thành phần có thể từ chối request vì lý do khác nhau. Nếu ứng dụng gom tất cả lỗi thành một thông báo “Đăng nhập thất bại”, người dùng không biết cần làm gì tiếp theo; nếu hiển thị nguyên văn lỗi giao thức, ứng dụng có thể làm lộ thông tin nội bộ hoặc chi tiết bảo mật.

Thiết kế tốt cần giữ hai góc nhìn nhất quán. Ở **góc nhìn giao thức**, client và dịch vụ phải diễn giải đúng OAuth/OIDC error code, HTTP status, state, issuer và ngữ cảnh transaction. Ở **góc nhìn trải nghiệm**, người dùng nhận thông báo ngắn, có hành động tiếp theo rõ ràng và không bị yêu cầu lặp lại thao tác nguy hiểm. Log vận hành lưu đủ dữ liệu chẩn đoán nhưng không chứa authorization code, access token, refresh token, client secret hoặc dữ liệu xác thực nhạy cảm.

Bài học này áp dụng cho ứng dụng web, mobile, CLI và service-to-service. OAuth 2.0 là cơ chế ủy quyền; OpenID Connect bổ sung xác thực danh tính. Cần phân biệt lỗi xác thực người dùng, lỗi client authentication, lỗi cấp quyền và lỗi truy cập resource. Các nguyên tắc dưới đây là kiến thức giao thức và thiết kế tích hợp đa nền tảng, không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Bản đồ lỗi theo từng chặng của luồng

Một lỗi cần được phân loại theo nơi phát sinh và transaction đang thực hiện:

| Chặng | Thành phần chính | Ví dụ lỗi | Điều client cần làm |
|---|---|---|---|
| Discovery | OIDC client và metadata endpoint | Issuer/metadata không hợp lệ, endpoint không truy cập được | Dừng flow, kiểm tra cấu hình issuer và kết nối |
| Authorization | Browser và AS/OP | access_denied, login_required, invalid_request | Kiểm tra state/issuer rồi hướng dẫn người dùng |
| Callback | Client | State mismatch, issuer mismatch, thiếu code | Từ chối response, không đổi code |
| Token exchange | Client và token endpoint | invalid_grant, invalid_client, invalid_scope | Phân loại credential, code, grant và cấu hình |
| ID token validation | OIDC client | Chữ ký, iss, aud, nonce hoặc exp không hợp lệ | Từ chối đăng nhập, ghi reason code an toàn |
| UserInfo | OIDC client và OP | invalid_token, subject mismatch | Làm mới/đăng nhập lại theo policy hoặc dừng |
| Resource API | Client, gateway và RS | invalid_token, insufficient_scope, policy deny | Xử lý 401/403 và quyền trên resource |
| Device authorization | Device client và AS | authorization_pending, slow_down, expired_token | Poll theo interval hoặc kết thúc transaction |
| Refresh | Client và token endpoint | invalid_grant, reuse, client authentication error | Đồng bộ refresh, yêu cầu đăng nhập lại khi cần |
| Logout/revocation | Client, OP và AS | Endpoint lỗi, callback sai state, revoke chưa xác nhận | Kết thúc local session an toàn và thông báo đúng trạng thái |

Không dùng một bộ xử lý lỗi duy nhất cho mọi chặng. Ví dụ, invalid_grant ở token endpoint không giống insufficient_scope tại resource server; login_required từ OP cũng không giống lỗi mạng khi gọi discovery.

## 2. Ba lớp cần phân biệt: giao thức, sản phẩm và vận hành

Một sự cố có thể có ba biểu hiện:

- **Lỗi giao thức:** request thiếu tham số, redirect URI không khớp, code hết hạn, client authentication thất bại hoặc token không hợp lệ.
- **Lỗi nghiệp vụ/sản phẩm:** tài khoản chưa được mời vào tổ chức, người dùng không có membership, consent bị từ chối hoặc quyền chưa được cấp.
- **Lỗi vận hành:** DNS/TLS/network timeout, OP tạm ngừng, JWKS chưa cập nhật hoặc hệ thống phụ thuộc quá tải.

Thông báo cho người dùng nên diễn đạt theo hành động, không buộc họ hiểu OAuth error code. Nhân viên vận hành cần reason code và correlation ID để tìm đúng request. Không biến lỗi vận hành thành thông báo “mật khẩu sai”, vì điều đó khiến người dùng thử đăng nhập liên tục và che khuất nguyên nhân thực.

## 3. Cấu trúc lỗi ở authorization endpoint

Khi authorization request không thể hoàn tất, AS thường trả lỗi qua redirect đến redirect URI đã đăng ký, với các tham số như:

- error: mã lỗi giao thức.
- error_description: mô tả dành cho client, nếu có.
- error_uri: URI tài liệu về lỗi, nếu có.
- state: giá trị liên kết response với request ban đầu.
- iss: issuer identifier trong authorization response khi AS hỗ trợ RFC 9207.

Ví dụ minh họa:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/oauth/callback?error=access_denied&state=RANDOM_STATE
~~~

Client phải xác minh state trước khi tin hoặc xử lý callback. Với nhiều issuer, cần xác minh issuer theo cấu hình và cơ chế mix-up protection. Không xử lý callback chỉ vì URL có tham số error hoặc code.

Không đưa error_description nguyên văn lên giao diện. Giá trị này có thể chứa chi tiết kỹ thuật, thông tin cấu hình hoặc văn bản do server bên ngoài kiểm soát. Client nên ánh xạ mã lỗi đã biết sang thông báo an toàn, còn nội dung thô chỉ được lưu trong log đã lọc nếu policy cho phép.

## 4. Các lỗi OAuth thường gặp tại authorization endpoint

| Error | Ý nghĩa thường gặp | Hành động phù hợp |
|---|---|---|
| invalid_request | Request thiếu tham số hoặc sai cấu trúc | Không retry nguyên request; kiểm tra client integration |
| unauthorized_client | Client không được phép dùng response type hoặc flow đó | Dừng flow và báo lỗi cấu hình cho vận hành |
| access_denied | Người dùng hoặc AS từ chối yêu cầu | Tôn trọng quyết định; cho phép quay lại khi người dùng chủ động |
| unsupported_response_type | AS không hỗ trợ response type được yêu cầu | Sửa cấu hình flow ở client/AS |
| invalid_scope | Scope không hợp lệ hoặc không được phép | Giảm scope theo use case và kiểm tra registration |
| server_error | AS gặp lỗi không dự kiến | Hiển thị lỗi tạm thời, cho phép thử lại có kiểm soát |
| temporarily_unavailable | AS tạm thời không thể xử lý | Thử lại sau, có backoff và giới hạn |

Danh sách cụ thể phụ thuộc endpoint, extension và profile. Client không nên giả định mọi AS đều trả cùng error_description hoặc cùng HTTP status cho lỗi front-channel. Hãy dựa vào error code chuẩn, state, issuer và hợp đồng tích hợp.

## 5. Các lỗi OIDC yêu cầu tương tác người dùng

OIDC có các lỗi cho biết OP không thể hoàn tất authentication request mà không có tương tác bổ sung:

| Error | Ý nghĩa | Trải nghiệm nên có |
|---|---|---|
| login_required | Người dùng cần đăng nhập | Mở lại đăng nhập tương tác |
| consent_required | Cần consent nhưng request không cho phép tương tác | Giải thích cần người dùng cấp quyền |
| interaction_required | OP cần tương tác khác | Khởi tạo lại flow có tương tác |
| account_selection_required | Cần chọn tài khoản | Cho người dùng chọn account tại OP |
| session_selection_required | Cần chọn phiên | Hướng dẫn chọn session nếu OP hỗ trợ |

Các lỗi này thường xuất hiện khi client dùng prompt=none hoặc yêu cầu xác thực không tương tác. Không lặp prompt=none liên tục; nếu OP cần tương tác thì client phải chuyển sang flow có giao diện hoặc báo rằng phiên hiện tại không đáp ứng policy.

Không coi login_required là lỗi mật khẩu. OP đang nói rằng không có session phù hợp để hoàn tất request im lặng.

## 6. Callback phải kiểm tra transaction trước khi hiển thị lỗi

Callback là một điểm tin cậy quan trọng. Trước khi xử lý success hoặc error response, client cần:

1. Tìm transaction đang chờ theo state.
2. So khớp state với giá trị ngẫu nhiên đã lưu khi bắt đầu flow.
3. Xác minh issuer/AS tương ứng với transaction.
4. Kiểm tra redirect/callback đúng endpoint đã đăng ký.
5. Chỉ sau đó mới diễn giải code hoặc error.
6. Xóa transaction tạm sau khi hoàn tất hoặc hết hạn.

Nếu state thiếu, sai hoặc transaction không tồn tại, từ chối callback. Không hiển thị error_description hoặc tiếp tục đăng nhập bằng dữ liệu trong callback chưa được ràng buộc.

Không ghi toàn bộ callback URL vào access log nếu URL có authorization code, state hoặc dữ liệu nhạy cảm. Cần redaction tại reverse proxy, analytics và crash reporting.

## 7. Lỗi tại token endpoint

Token endpoint thường trả lỗi bằng JSON trong response body. Với OAuth 2.0, các error code phổ biến gồm:

| Error | Ý nghĩa | Gợi ý chẩn đoán |
|---|---|---|
| invalid_request | Thiếu/sai tham số hoặc request không hợp lệ | Kiểm tra grant_type, code, redirect_uri, encoding |
| invalid_client | Client authentication thất bại | Kiểm tra phương thức xác thực và credential |
| invalid_grant | Code, refresh token hoặc grant không hợp lệ | Kiểm tra expiry, reuse, client binding và trạng thái grant |
| unauthorized_client | Client không được phép dùng grant type | Kiểm tra client registration và policy |
| unsupported_grant_type | AS không hỗ trợ grant type | Kiểm tra flow được cấu hình |
| invalid_scope | Scope yêu cầu không hợp lệ hoặc vượt quyền | Kiểm tra scope đã đăng ký và consent |

Extension có thể định nghĩa thêm lỗi, chẳng hạn invalid_target trong một số profile. Không tự coi mọi mã lỗi extension là lỗi chuẩn của mọi AS.

Ví dụ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant",
  "error_description": "The authorization code is expired or already used"
}
~~~

Client không nên hiển thị error_description nguyên văn. Có thể ghi nhận error code, endpoint, client reference, grant type và correlation ID; không ghi code hoặc refresh token.

## 8. Phân biệt invalid_client và invalid_grant

Hai lỗi này thường bị gộp nhầm:

- invalid_client: AS không chấp nhận cách client chứng minh danh tính. Nguyên nhân có thể là secret sai/hết hạn, assertion JWT sai chữ ký/audience/exp, certificate không hợp lệ hoặc phương thức không khớp registration.
- invalid_grant: client đã được nhận diện nhưng grant/token được gửi không còn hợp lệ. Ví dụ authorization code hết hạn/đã dùng, refresh token bị thu hồi, sai client binding hoặc refresh token rotation phát hiện reuse.

Hướng xử lý khác nhau. invalid_client thường cần đội vận hành kiểm tra client credential, key, certificate và cấu hình. invalid_grant có thể yêu cầu người dùng đăng nhập lại hoặc kiểm tra refresh-token reuse. Không yêu cầu người dùng đổi mật khẩu khi lỗi thực chất là client secret hoặc code đã dùng.

## 9. Lỗi refresh token và rotation

Refresh token là credential có thể cấp access token mới. Nếu rotation được bật, mỗi lần refresh thành công có thể trả refresh token mới và vô hiệu hóa token cũ.

Các tình huống cần xử lý:

- Refresh token hết hạn hoặc bị revoke: yêu cầu đăng nhập lại.
- Refresh token đã được sử dụng: có thể là request đồng thời hoặc reuse đáng ngờ.
- Hai request refresh đồng thời: có thể khiến một request dùng token cũ sau khi request kia đã rotate.
- Response bị mất sau khi AS đã rotate: client không biết token mới, cần recovery theo semantics của provider.
- Client authentication lỗi: cần xử lý cấu hình/credential, không lặp refresh vô hạn.

Dùng single-flight hoặc mutex theo session để chỉ có một refresh transaction chạy tại một thời điểm. Khi rotation phát hiện reuse, AS có thể thu hồi token family; client nên kết thúc phiên cục bộ và yêu cầu đăng nhập lại theo policy, thay vì thử lại token cũ liên tục.

## 10. Lỗi ở resource server và Bearer token

Resource server trả lỗi theo HTTP và Bearer Token Usage (RFC 6750). Các error thường gặp:

| Error | HTTP thường dùng | Ý nghĩa |
|---|---:|---|
| invalid_request | 400 | Authorization request dùng token sai định dạng hoặc có nhiều cách truyền token |
| invalid_token | 401 | Token hết hạn, sai chữ ký, issuer/audience hoặc không hợp lệ |
| insufficient_scope | 403 | Token hợp lệ nhưng không đủ scope cho thao tác |

Ví dụ challenge:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing", error="invalid_token"
Cache-Control: no-store
~~~

Và khi thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoices.write"
~~~

Client không nên tự động yêu cầu scope rộng hơn ngay khi nhận 403. Chỉ khởi tạo authorization request mới khi có use case rõ, người dùng hiểu quyền bổ sung và policy cho phép.

## 11. Phân biệt 401, 403 và 404

- **401 Unauthorized:** request thiếu credential hợp lệ hoặc token không hợp lệ; client có thể cần đăng nhập lại hoặc lấy token mới.
- **403 Forbidden:** danh tính/token được chấp nhận nhưng không đủ quyền cho hành động.
- **404 Not Found:** resource không tồn tại hoặc server chủ động che giấu sự tồn tại theo policy.

Không biến mọi 403 thành “phiên hết hạn”. Điều đó khiến client refresh token hoặc đăng nhập lại không cần thiết. Cũng không tự động thử lại API bằng một token mới nếu nguyên nhân là thiếu quyền object-level hoặc tenant membership.

Thông báo người dùng có thể nói “Bạn không có quyền thực hiện thao tác này” mà không tiết lộ resource có tồn tại hay không. Nội dung chi tiết hơn chỉ dành cho log nội bộ có kiểm soát.

## 12. Lỗi OIDC ID token validation

OIDC client phải từ chối ID token không vượt qua validation. Các lỗi có thể gồm:

- Chữ ký không hợp lệ hoặc thuật toán không nằm trong allow-list.
- Issuer không khớp issuer của transaction.
- Audience không chứa client_id.
- azp không phù hợp khi được yêu cầu.
- exp đã qua hoặc claim thời gian không hợp lý.
- nonce không khớp.
- kid không tìm thấy trong JWKS tin cậy.
- Token type hoặc profile không đúng ngữ cảnh.

Đây là lỗi bảo mật, không phải lỗi người dùng nhập sai mật khẩu. Không tạo application session từ ID token chưa xác minh. Ghi reason code cụ thể, issuer alias, kid và correlation ID; không ghi toàn bộ token.

Nếu JWKS endpoint tạm lỗi, không chấp nhận chữ ký chưa xác minh. Có thể dùng key đã cache theo policy và freshness đã định nghĩa; nếu không có key phù hợp thì dừng xác thực và thông báo lỗi dịch vụ tạm thời.

## 13. Lỗi UserInfo và subject mismatch

UserInfo endpoint cần access token hợp lệ dành cho OP/resource tương ứng. Nếu token hết hạn hoặc không hợp lệ, OP có thể trả lỗi theo profile. Ngoài ra, OIDC yêu cầu claim sub trong UserInfo response khớp subject của ID token đã xác minh.

Nếu subject mismatch:

- Không dùng profile response để cập nhật người dùng hiện tại.
- Không thử tìm tài khoản bằng email như đường dự phòng.
- Ghi security event với issuer, request ID và subject reference được bảo vệ.
- Dừng transaction hoặc yêu cầu xác thực lại theo policy.
- Kiểm tra token, issuer routing, cache và tích hợp UserInfo.

Mismatch có thể là lỗi cấu hình hoặc dấu hiệu response/token bị tráo. Xử lý như một lỗi liên kết danh tính, không phải lỗi hiển thị tên người dùng.

## 14. Device Authorization Grant errors

Device client thường poll token endpoint trong khi chờ người dùng xác nhận. RFC 8628 định nghĩa một số lỗi đặc thù:

| Error | Ý nghĩa | Client cần làm |
|---|---|---|
| authorization_pending | Người dùng chưa hoàn tất phê duyệt | Tiếp tục poll theo interval |
| slow_down | Poll quá nhanh | Tăng interval theo quy định |
| access_denied | Người dùng từ chối | Kết thúc transaction và thông báo |
| expired_token | Device code hết hạn | Bắt đầu transaction mới khi người dùng chủ động |

Không poll liên tục khi nhận authorization_pending; phải tuân thủ interval. Khi slow_down, tăng khoảng chờ và có backoff. Sau expired_token, không tái sử dụng device_code cũ.

Thông báo trên thiết bị nên nói “Đang chờ bạn xác nhận trên trang đăng nhập” và hiển thị thời hạn rõ ràng. Khi người dùng từ chối hoặc hết hạn, không để thiết bị ở trạng thái chờ vô hạn.

## 15. Lỗi PAR, JAR và discovery

Các cơ chế mở rộng cũng có lỗi riêng:

- Pushed Authorization Requests (PAR): request_uri không hợp lệ/hết hạn, client không được phép dùng PAR hoặc AS không hỗ trợ.
- JWT-Secured Authorization Request (JAR): request object sai chữ ký, issuer/audience, exp hoặc client binding.
- Discovery: metadata không hợp lệ, issuer mismatch, endpoint không thuộc trust configuration hoặc JWKS fetch thất bại.

Không fallback âm thầm từ PAR/JAR sang authorization request không được bảo vệ nếu policy yêu cầu bắt buộc PAR/JAR. Nếu provider tạm lỗi, báo dịch vụ đăng nhập tạm thời không khả dụng và lưu correlation ID để support điều tra.

Không tự tải discovery metadata từ issuer chưa được xác minh. Lỗi trust configuration cần được xử lý như lỗi cấu hình/bảo mật, không phải yêu cầu người dùng thử một issuer khác.

## 16. Lỗi logout và revocation

Logout có nhiều phạm vi:

- Local logout: kết thúc phiên và xóa credential ở client.
- RP-Initiated Logout: yêu cầu OP kết thúc SSO session.
- Token revocation: yêu cầu AS thu hồi token hoặc grant.
- Remote session termination: kết thúc phiên ở backend hoặc các thiết bị khác theo tính năng.

Nếu OP logout endpoint lỗi mạng, ứng dụng vẫn có thể hoàn tất local logout và báo rằng phiên trên ứng dụng này đã kết thúc; không tuyên bố mọi phiên SSO đã kết thúc. Nếu revoke request timeout, trạng thái server-side revocation chưa được xác nhận. Không gửi lại refresh token đã bị xóa khỏi secure storage nếu không có recovery policy an toàn.

Revocation endpoint có thể trả thành công mà không tiết lộ token trước đó có còn active hay không. Client không nên suy diễn response thành bằng chứng rằng mọi access token tự chứa đã lập tức mất hiệu lực tại tất cả RS.

## 17. Retry: lỗi nào có thể thử lại?

Retry không phải phản xạ mặc định cho mọi lỗi OAuth. Phải phân loại theo tính idempotent và trạng thái transaction:

| Request/operation | Retry? | Điều kiện |
|---|---|---|
| Discovery GET/JWKS GET | Có thể | Timeout/5xx, backoff, giới hạn tần suất |
| Authorization request | Không tự lặp mù | Tạo transaction mới sau khi xử lý state và UX |
| Authorization code exchange | Không retry mù | Code dùng một lần; nếu response mất, xử lý theo provider/session recovery |
| Refresh token rotation | Không retry token cũ mù | Single-flight; xử lý ambiguous response theo policy |
| Introspection POST | Có thể theo policy | Request chỉ đọc trạng thái; backoff và timeout |
| Revocation POST | Có thể theo semantics endpoint | RFC 7009 response được thiết kế để hạn chế lộ trạng thái; không ghi token vào log |
| Device token polling | Có | Tuân thủ interval, slow_down và expiry |
| Resource API GET | Có thể | Kiểm tra lỗi mạng/5xx và idempotency |
| Resource API ghi/xóa | Chỉ khi có bảo đảm | Idempotency key hoặc cơ chế chống thao tác lặp |

Khi response của token exchange bị mất sau khi AS đã tiêu thụ code, code có thể không dùng lại được. Không retry liên tục cùng code; cần khởi tạo lại authorization flow theo cách an toàn và tránh tạo nhiều session ngoài ý muốn.

## 18. Thông báo lỗi cho người dùng

Thông báo nên ngắn, dễ hiểu và có hành động tiếp theo:

| Tình huống | Thông báo gợi ý |
|---|---|
| Người dùng từ chối consent | “Bạn đã từ chối cấp quyền. Không có quyền mới nào được cấp.” |
| Phiên đăng nhập hết hạn | “Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại để tiếp tục.” |
| Dịch vụ danh tính tạm lỗi | “Dịch vụ đăng nhập đang tạm thời không khả dụng. Vui lòng thử lại sau.” |
| Không đủ quyền | “Tài khoản của bạn chưa được cấp quyền thực hiện thao tác này.” |
| Tài khoản chưa thuộc tổ chức | “Tài khoản chưa được mời hoặc chưa được kích hoạt trong tổ chức này.” |
| Xác minh đăng nhập không hoàn tất | “Không thể xác minh phiên đăng nhập. Hãy bắt đầu lại từ ứng dụng.” |
| Thiết bị hết thời gian chờ | “Mã xác nhận đã hết hạn. Hãy yêu cầu mã mới trên thiết bị.” |

Không hiển thị stack trace, endpoint nội bộ, tên database, client secret, token, error_description thô hoặc thông tin giúp attacker phân biệt tài khoản tồn tại. Tránh thông báo “email không tồn tại” nếu điều đó làm lộ user enumeration.

## 19. Hướng dẫn hành động tiếp theo mà không gây vòng lặp

Mỗi thông báo nên có một hành động chính:

- “Đăng nhập lại” khi phiên thực sự hết hạn hoặc grant không còn hiệu lực.
- “Quay lại ứng dụng” khi người dùng từ chối consent.
- “Liên hệ quản trị viên” khi tenant membership hoặc client policy cần được cấp.
- “Thử lại sau” khi dịch vụ tạm thời không khả dụng.
- “Bắt đầu lại” khi transaction state/code/device code hết hạn.
- “Mở trang quản lý quyền” khi cần xem hoặc thu hồi consent.

Không đặt nút Retry tự động cho invalid_client, invalid_scope, redirect mismatch hoặc issuer mismatch. Đây thường là lỗi cấu hình hoặc trust; lặp lại không sửa được nguyên nhân.

## 20. Log và correlation ID an toàn

Mỗi transaction nên có correlation ID không chứa bí mật để liên kết sự kiện giữa client, AS, OP, gateway và RS.

Thông tin log hữu ích:

- Timestamp và service/component.
- Correlation ID, trace ID hoặc request ID.
- Endpoint/operation name.
- Issuer alias đã cấu hình.
- Client reference đã chuẩn hóa.
- Grant type hoặc flow name.
- OAuth/OIDC error code.
- HTTP status và latency.
- Validation reason code.
- Retry count và upstream dependency status.
- Decision allow/deny và policy reference nếu có.

Không log:

- Authorization code, access token, refresh token hoặc ID token thô.
- Client secret, private key, assertion JWT hoặc device_code.
- Password, OTP, recovery code hoặc cookie session.
- Full callback URL nếu chứa code/state.
- Dữ liệu cá nhân không cần thiết cho chẩn đoán.

Redaction phải áp dụng ở application log, reverse proxy, WAF, APM, distributed tracing, crash report và analytics. Chỉ che token ở một lớp là chưa đủ.

## 21. Phân loại severity và chuyển cấp hỗ trợ

| Mức | Ví dụ | Xử lý |
|---|---|---|
| Informational | Người dùng chủ động deny consent | Ghi event, không tạo incident |
| User action required | login_required, consent_required, expired device code | Hướng dẫn hành động tiếp theo |
| Configuration issue | invalid_client, redirect mismatch, invalid_scope | Chuyển đội tích hợp/identity operations |
| Service degradation | timeout, temporarily_unavailable, JWKS fetch failure | Theo dõi SLO, retry có giới hạn, status page |
| Security event | state/issuer mismatch, signature failure, refresh reuse, client abuse | Tạo security event và điều tra |
| Critical incident | Signing key compromise, token theft quy mô lớn | Kích hoạt incident response và revoke/rotate |

Không coi mọi access_denied là tấn công. Người dùng có quyền từ chối. Cũng không coi state mismatch là lỗi UX thông thường; đây có thể là callback injection hoặc transaction confusion cần điều tra.

## 22. Localization và accessibility

Thông báo xác thực thường xuất hiện trong tình huống người dùng đang bị gián đoạn công việc. Cần:

- Dùng ngôn ngữ đã chọn của người dùng và nhất quán giữa app/OP nếu kiểm soát được.
- Dịch thông điệp theo ý nghĩa, không dịch literal error code.
- Không dựa riêng vào màu sắc để phân biệt lỗi và trạng thái.
- Đọc được bằng screen reader; đưa focus đến vùng thông báo phù hợp.
- Giữ thông báo đủ lâu để người dùng đọc và cung cấp hành động rõ.
- Không xóa form hoặc nội dung đang nhập nếu không cần.
- Không tạo vòng redirect vô hạn giữa app và OP.
- Cho phép hủy transaction và quay lại ứng dụng.

Không dịch hoặc sửa tên tham số, OAuth error code, issuer hoặc protocol value trong log kỹ thuật. Giao diện người dùng và dữ liệu chẩn đoán là hai lớp khác nhau.

## 23. Bảo vệ quyền riêng tư khi thông báo lỗi

Thông báo lỗi có thể vô tình tiết lộ người dùng tồn tại, thuộc tenant nào hoặc dùng phương thức xác thực nào.

Ví dụ, với login discovery hoặc account recovery, thông báo “Không có tài khoản này” có thể hỗ trợ attacker dò danh sách email. Có thể dùng thông báo trung tính như “Nếu thông tin phù hợp với một tài khoản, hướng dẫn tiếp theo sẽ được gửi”.

Tại resource server, 404 có thể được dùng thay 403 để che giấu resource theo policy. Tuy nhiên, cần nhất quán để không tạo side channel qua status, timing hoặc nội dung response.

Chỉ cung cấp chi tiết tenant membership, client registration hoặc policy cho người dùng đã xác thực và có quyền xem. Không đưa claim hoặc subject identifier của người khác vào lỗi.

## 24. Ví dụ end-to-end: refresh token bị reuse

Một ứng dụng mobile dùng refresh token rotation. Hai tác vụ nền đồng thời phát hiện access token sắp hết hạn và cùng gửi refresh request. Request đầu thành công, nhận refresh token mới; request thứ hai gửi token cũ và bị AS từ chối hoặc kích hoạt reuse detection.

Ứng dụng không nên hiển thị hai thông báo lỗi hoặc liên tục thử lại token cũ. Thiết kế đúng là:

1. Dùng single-flight để chỉ một refresh request chạy cho mỗi session.
2. Đồng bộ lưu token mới trước khi các tác vụ khác tiếp tục.
3. Nếu vẫn nhận invalid_grant, kiểm tra session state và policy reuse.
4. Khi grant/token family bị revoke, xóa credential cục bộ và kết thúc session.
5. Hiển thị một thông báo “Phiên đã hết hạn, hãy đăng nhập lại”.
6. Ghi correlation ID, client reference và reason code; không log refresh token.
7. Nếu có dấu hiệu reuse từ thiết bị khác, phát security event và điều tra.

Không tự động tạo lại session bằng cách dùng một refresh token cũ hoặc chuyển sang password grant.

## 25. Ví dụ end-to-end: thiếu scope ở resource API

Người dùng đăng nhập thành công và access token có scope invoices.read. Sau đó họ bấm “Phát hành hóa đơn”, API yêu cầu invoices.write và trả 403 với insufficient_scope.

Ứng dụng nên:

1. Không coi access token bị hỏng hoặc phiên hết hạn.
2. Kiểm tra chức năng có thực sự cần quyền ghi không.
3. Nếu use case hợp lệ và AS hỗ trợ incremental authorization, khởi tạo authorization request yêu cầu scope bổ sung.
4. Hiển thị rõ quyền mới và mục đích trước consent.
5. Sau khi được cấp, lấy token phù hợp với audience/resource.
6. Nếu người dùng từ chối hoặc policy không cấp quyền, giữ trạng thái không đủ quyền và không lặp prompt.

Không xin tất cả scope quản trị từ đầu để tránh gặp 403. Least privilege giúp giới hạn tác động khi token bị lộ.

## 26. Checklist thiết kế lỗi và UX OAuth/OIDC

- [ ] Mỗi endpoint có error taxonomy và owner rõ ràng.
- [ ] Authorization callback xác minh state và issuer trước khi xử lý cả success lẫn error.
- [ ] Không hiển thị error_description hoặc error_uri thô cho người dùng.
- [ ] Phân biệt invalid_client, invalid_grant, unauthorized_client và invalid_scope.
- [ ] Xử lý OIDC login_required, consent_required và interaction_required bằng flow có tương tác phù hợp.
- [ ] ID token validation failure luôn chặn tạo session.
- [ ] UserInfo subject phải khớp ID token subject.
- [ ] Resource server trả và client diễn giải đúng 401, 403, 404 cùng Bearer challenge.
- [ ] Device flow tuân thủ authorization_pending, slow_down, access_denied và expired_token.
- [ ] Refresh token rotation có single-flight và xử lý reuse/ambiguous response.
- [ ] Authorization code exchange không retry mù sau timeout.
- [ ] Retry có backoff, jitter, giới hạn và phân loại idempotency.
- [ ] Logout/revocation thông báo đúng phạm vi và trạng thái xác nhận.
- [ ] Correlation ID liên kết được các component mà không chứa bí mật.
- [ ] Log redaction áp dụng ở app, proxy, APM và analytics.
- [ ] Thông báo người dùng có hành động tiếp theo, không gây user enumeration.
- [ ] Có localization và accessibility.
- [ ] Có negative test cho state mismatch, issuer mismatch, token errors, scope deny, refresh reuse và callback replay.

## 27. Những điểm cần ghi nhớ

- Lỗi OAuth/OIDC phải được phân loại theo endpoint, transaction và lớp phát sinh.
- Error code dành cho client; người dùng cần thông báo dễ hiểu và hành động tiếp theo.
- Authorization callback phải xác minh state và issuer trước khi xử lý error hoặc code.
- invalid_client là lỗi client authentication; invalid_grant là grant/token không hợp lệ.
- OIDC login_required hoặc consent_required thường cần tương tác người dùng, không phải lặp request im lặng.
- ID token validation failure phải chặn tạo session; không dùng token chưa xác minh.
- Resource API cần phân biệt 401 invalid_token với 403 insufficient_scope hoặc policy deny.
- Device flow phải tôn trọng interval và slow_down.
- Authorization code và refresh rotation không được retry mù khi không biết server đã tiêu thụ credential hay chưa.
- Log cần correlation ID và reason code, không chứa code/token/secret.
- Thông báo phải trung thực về local logout, OP logout và revocation; không tuyên bố trạng thái chưa xác nhận.
- UX tốt phải hỗ trợ từ chối, hủy, thử lại an toàn, hỗ trợ đa ngôn ngữ và tránh tiết lộ dữ liệu.

Thiết kế lỗi tốt giữ nguyên ngữ nghĩa giao thức trong hệ thống, đồng thời giúp người dùng hiểu họ cần làm gì mà không tiết lộ bí mật. Khi mỗi endpoint có cách phân loại, log, retry và thông báo riêng phù hợp, ứng dụng có thể xử lý lỗi OAuth/OIDC rõ ràng, tránh vòng lặp đăng nhập và giữ được khả năng điều tra khi sự cố bảo mật xảy ra.

