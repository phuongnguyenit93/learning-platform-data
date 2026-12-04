# Giám sát lỗi đăng nhập, đổi code và refresh

Luồng đăng nhập OAuth 2.0 và OpenID Connect đi qua nhiều thành phần: ứng dụng client, trình duyệt, authorization server (AS), OpenID Provider (OP), token endpoint, kho phiên và đôi khi cả reverse proxy hoặc identity broker. Một lần đăng nhập thất bại có thể bắt nguồn từ redirect URI sai, state không khớp, PKCE verifier không đúng, client authentication lỗi, authorization code hết hạn, ID token không hợp lệ, đồng hồ lệch hoặc provider tạm thời không sẵn sàng.

Nếu chỉ theo dõi tỷ lệ HTTP 400/401 hoặc ghi toàn bộ request vào log, đội vận hành khó phân biệt lỗi cấu hình, lỗi người dùng, tấn công và sự cố phụ thuộc. Ghi quá nhiều dữ liệu còn có thể làm lộ authorization code, access token, refresh token, ID token hoặc thông tin cá nhân.

**Giám sát tốt phải nối được các bước của một giao dịch đăng nhập, phân loại lỗi theo nguyên nhân và đo tác động đến người dùng mà không thu thập credential nhạy cảm.** Với đổi authorization code và refresh token, cần quan sát cả trạng thái không xác định do timeout, rotation và xử lý đồng thời.

## 1. Những luồng cần quan sát

Một hệ thống nên theo dõi riêng các luồng có mục tiêu và đặc tính lỗi khác nhau.

### 1.1. Authorization Code Flow

Các bước chính:

1. Client tạo giao dịch đăng nhập và sinh state, PKCE verifier/challenge, cùng nonce nếu dùng OIDC.
2. Client chuyển trình duyệt đến authorization endpoint.
3. Người dùng xác thực và có thể thực hiện consent.
4. OP chuyển trình duyệt về redirect URI với authorization code hoặc error response.
5. Client kiểm tra state, issuer và callback context.
6. Client gửi code đến token endpoint cùng PKCE verifier và client authentication nếu cần.
7. Client nhận token response, xác minh ID token nếu là OIDC.
8. Client tạo phiên ứng dụng và chuyển người dùng đến trang đích.

Một giao dịch có thể lỗi ở từng bước. Chỉ đo kết quả cuối cùng sẽ không cho biết lỗi nằm ở trình duyệt, callback, token endpoint hay bước xác minh ID token.

### 1.2. OIDC authentication và thiết lập phiên

OIDC thêm ID token để client xác minh kết quả xác thực. Sau khi token response đến, client cần kiểm tra chữ ký, issuer, audience, thời hạn, nonce và các điều kiện profile. Một ID token hợp lệ không tự động bảo đảm ứng dụng đã tạo phiên đúng; cookie, session store và chính sách đăng nhập cũng có thể gặp lỗi.

Nên theo dõi riêng:

- Authorization flow đã hoàn tất hay bị từ chối.
- Token exchange có thành công hay không.
- ID token validation có đạt hay không.
- Phiên cục bộ có được tạo và lưu bền vững hay không.
- Redirect sau đăng nhập có hoàn tất hay không.

### 1.3. Refresh token

Refresh thường diễn ra ở nền và có thể lặp nhiều lần trong suốt phiên. Các tình huống quan trọng gồm:

- Access token hết hạn hoặc sắp hết hạn.
- Refresh token hết hạn, bị thu hồi hoặc không còn hợp lệ.
- Refresh token rotation thành công.
- Refresh token cũ bị dùng lại.
- Nhiều request cùng cố refresh một phiên.
- Response bị mất sau khi server đã xoay vòng token.
- Sender-constrained proof hoặc client authentication không hợp lệ.
- Authorization server không sẵn sàng.

Không gộp refresh failure vào login failure. Refresh lỗi có thể khiến một phiên đang hoạt động bị gián đoạn dù người dùng không thực hiện đăng nhập mới.

## 2. Xác định sự kiện và ranh giới đo lường

Để quan sát nhất quán, cần định nghĩa một số sự kiện chuẩn ở từng ranh giới. Tên sự kiện có thể tùy hệ thống, nhưng ý nghĩa phải thống nhất giữa client, gateway và dịch vụ identity.

| Sự kiện | Thời điểm ghi nhận | Dữ liệu vận hành cần biết |
|---|---|---|
| `auth_transaction_started` | Client bắt đầu flow | Provider, client, flow, môi trường |
| `authorization_redirect_sent` | Trình duyệt được chuyển đến OP | Endpoint đã cấu hình, response type |
| `authorization_callback_received` | Callback nhận response | Có code hay error, state lookup result |
| `authorization_response_rejected` | State, issuer hoặc callback không hợp lệ | Nhóm nguyên nhân từ chối |
| `token_exchange_started` | Client gọi token endpoint | Provider, client auth method, attempt |
| `token_exchange_completed` | Nhận token response | Thành công/lỗi, latency, error class |
| `id_token_validation_completed` | Xác minh ID token | Kết quả và nhóm kiểm tra |
| `application_session_created` | Phiên cục bộ được lưu | Kết quả tạo phiên |
| `refresh_started` | Bắt đầu refresh | Token family reference đã bảo vệ, attempt |
| `refresh_completed` | Refresh thành công hoặc lỗi | Latency, rotation outcome, error class |
| `refresh_reuse_detected` | Phát hiện token cũ bị dùng lại | Client, grant reference, mức độ |
| `session_reauthentication_required` | Phiên cần đăng nhập lại | Lý do và tác động |

Một giao dịch có thể tạo nhiều sự kiện. Cần có correlation ID ngẫu nhiên để nối chúng trong một khoảng thời gian và một phạm vi tin cậy. Correlation ID không được chứa email, subject, session ID hoặc token. Không dùng state nguyên bản làm correlation ID vì state có vai trò bảo mật trong giao thức và có thể bị lộ qua callback, trình duyệt hoặc log.

### 2.1. Tách attempt, transaction và session

Ba khái niệm cần phân biệt:

- **Attempt:** một lần thử cụ thể, ví dụ một lần gọi token endpoint.
- **Transaction:** toàn bộ một authorization flow từ lúc bắt đầu đến kết quả cuối.
- **Session:** phiên ứng dụng được tạo sau khi xác thực thành công và có thể tồn tại qua nhiều request.

Một transaction có thể có nhiều attempt ở những bước đọc hoặc retry an toàn. Một session có thể có nhiều refresh transaction. Nếu dashboard đếm mỗi attempt là một lần đăng nhập mới, tỷ lệ đăng nhập thành công và số người dùng bị ảnh hưởng sẽ sai.

Nên ghi các định danh tương quan riêng, có thời hạn lưu giữ phù hợp và quyền truy cập giới hạn. Dùng mã tham chiếu đã bảo vệ thay vì lưu credential hoặc ID người dùng trực tiếp.

## 3. Bộ chỉ số cần theo dõi

Metric giúp phát hiện xu hướng và cảnh báo. Chúng nên phản ánh cả số lượng, tỷ lệ và độ trễ.

### 3.1. Chỉ số đăng nhập

- Số authorization transaction bắt đầu.
- Tỷ lệ callback nhận được trên số transaction bắt đầu.
- Tỷ lệ authorization response thành công, `access_denied` và các lỗi khác.
- Tỷ lệ state mismatch hoặc state không tìm thấy.
- Tỷ lệ issuer mismatch hoặc thiếu issuer khi profile yêu cầu.
- Tỷ lệ PKCE verification failure.
- Tỷ lệ token exchange thành công.
- Tỷ lệ ID token validation failure theo nhóm nguyên nhân.
- Tỷ lệ tạo application session thành công.
- Thời gian hoàn tất đăng nhập p50, p95 và p99.
- Tỷ lệ người dùng phải bắt đầu lại flow.

### 3.2. Chỉ số token exchange

- Số request token endpoint theo provider, client và grant type.
- Tỷ lệ thành công và lỗi theo error code đã chuẩn hóa.
- Latency của token endpoint.
- Timeout, connection reset, TLS error và HTTP 5xx.
- Tỷ lệ `invalid_grant`, `invalid_client`, `invalid_request` và `invalid_scope`.
- Tỷ lệ callback có code nhưng không hoàn tất exchange.
- Số giao dịch có kết quả không xác định sau timeout.
- Tỷ lệ retry trên mỗi giao dịch.

Cần tách `invalid_grant` do authorization code đã dùng hoặc hết hạn khỏi lỗi refresh token và các trường hợp khác nếu telemetry cho phép phân loại an toàn. Không suy đoán nguyên nhân chi tiết nếu provider chỉ trả một mã lỗi tổng quát.

### 3.3. Chỉ số refresh

- Số refresh attempt và số phiên có refresh.
- Tỷ lệ refresh thành công.
- Tỷ lệ `invalid_grant` và các lỗi xác thực client.
- Số lần rotation thành công.
- Số lần refresh token reuse được phát hiện.
- Số refresh request đồng thời trên cùng phiên.
- Số timeout sau khi gửi refresh request.
- Số phiên chuyển sang trạng thái cần xác thực lại.
- Độ trễ từ refresh bắt đầu đến khi token mới được lưu.
- Tỷ lệ refresh thành công theo tuổi access token và provider.

Tỷ lệ refresh failure tăng có thể phản ánh clock skew, rotation race, token store không đồng bộ, client credential hết hạn hoặc sự cố provider. Cần kết hợp nhiều metric trước khi kết luận.

### 3.4. Chỉ số phụ thuộc và hạ tầng

Theo dõi thêm:

- DNS/connect/TLS handshake latency.
- JWKS fetch success/failure và tuổi cache.
- Số lần gặp `kid` chưa biết.
- Introspection latency và lỗi nếu dùng opaque token.
- Session store read/write error.
- Queue backlog cho logout hoặc session cleanup.
- Clock offset của các node.
- HTTP 429 và Retry-After từ provider.
- Circuit breaker state và số request bị chặn.

Những metric này giúp phân biệt provider lỗi với ứng dụng lỗi hoặc hạ tầng nội bộ không truy cập được.

## 4. Chuẩn hóa phân loại lỗi

Không nên dùng một nhãn `login_failed` cho tất cả trường hợp. Hãy phân loại theo bước và nhóm nguyên nhân.

| Nhóm lỗi | Ví dụ | Hướng điều tra |
|---|---|---|
| User decision | `access_denied`, consent bị từ chối | UX, chính sách consent, lựa chọn người dùng |
| Callback integrity | state mismatch, callback URI sai, issuer mismatch | Cookie/session, proxy, mix-up defense |
| PKCE | verifier không khớp, verifier bị mất | Transaction store, concurrency, code challenge |
| Client authentication | `invalid_client`, assertion sai, certificate lỗi | Client registration, key/certificate rotation |
| Grant/code | `invalid_grant`, code hết hạn hoặc đã dùng | Callback retry, code replay, clock, token exchange |
| Scope/policy | `invalid_scope`, unauthorized client | Scope request, consent, policy và đăng ký |
| Token validation | signature, issuer, audience, nonce, expiry | JWKS, metadata, clock skew, token profile |
| Provider availability | timeout, 429, 5xx | Network, provider status, retry policy |
| Local session | session store lỗi, cookie không được lưu | Hạ tầng ứng dụng, cookie settings, domain |
| Refresh lifecycle | refresh reuse, rotation race, token revoked | Token family, đồng bộ và recovery |
| Security detection | nhiều state mismatch, issuer lạ, proof replay | Điều tra nguồn request và khả năng tấn công |

Phân loại cần giữ được mã lỗi nguyên gốc ở dạng an toàn nếu hợp đồng provider cho phép, đồng thời ánh xạ sang nhóm chuẩn nội bộ. Không biến mọi lỗi 401 thành `invalid_client`, hoặc mọi `invalid_grant` thành “người dùng nhập sai mật khẩu”.

### 4.1. Phân biệt lỗi người dùng và lỗi hệ thống

Người dùng từ chối consent là một kết quả nghiệp vụ hợp lệ, không nhất thiết là sự cố. Ngược lại, state mismatch tăng đột biến hoặc lỗi PKCE hàng loạt có thể là lỗi session/cookie hoặc dấu hiệu tấn công.

Dashboard nên phân biệt:

- Người dùng chủ động hủy.
- Người dùng không hoàn tất flow.
- Client cấu hình sai.
- Provider từ chối theo policy.
- Hệ thống không khả dụng.
- Kiểm tra bảo mật chủ động từ chối request.

Cách phân loại này giúp đội vận hành tránh cảnh báo giả và tránh quy lỗi hệ thống cho người dùng.

## 5. Log an toàn: đủ để điều tra, không chứa credential

Log cần hỗ trợ tái dựng luồng xử lý nhưng tuyệt đối không ghi token hoặc bí mật. Một bản ghi sự kiện có thể gồm:

- Timestamp UTC và clock source.
- Correlation ID và transaction reference ngẫu nhiên.
- Provider/issuer ID lấy từ cấu hình đã tin cậy.
- Client ID hoặc tên client nội bộ.
- Environment và flow type.
- Event name và stage.
- Outcome và error class.
- HTTP status, OAuth error code nếu an toàn.
- Latency và attempt number.
- Client authentication method (không ghi credential).
- PKCE method như `S256`, không ghi verifier hoặc challenge nếu không cần.
- Token endpoint/authorization endpoint dưới dạng endpoint ID hoặc hostname đã cấu hình.
- Phiên bản cấu hình provider và key set reference.
- Kết quả tạo phiên hoặc yêu cầu xác thực lại.

### 5.1. Không ghi các dữ liệu sau

Không ghi nguyên văn:

- Authorization code.
- Access token hoặc refresh token.
- ID token, logout token hoặc subject token.
- Client secret, private key, JWT client assertion.
- DPoP proof nếu có thể chứa dữ liệu liên kết hoặc proof replay.
- PKCE code verifier.
- Cookie phiên, session bearer identifier hoặc state.
- Mật khẩu, mã OTP, recovery code.
- Toàn bộ callback URL nếu URL có code, state hoặc dữ liệu cá nhân.

Không nên ghi request/response body của token endpoint ở chế độ debug. APM agent, reverse proxy, WAF và HTTP client tracing cũng cần cấu hình redaction; chỉ tắt logging ở ứng dụng là chưa đủ.

### 5.2. Bảo vệ định danh trong log

Email, subject, IP, tenant ID và session reference có thể là dữ liệu cá nhân hoặc dữ liệu nhạy cảm theo ngữ cảnh. Chỉ ghi khi có mục đích vận hành rõ ràng, giới hạn quyền đọc và thời hạn lưu giữ.

Nếu cần tương quan một subject qua nhiều sự kiện, dùng HMAC với khóa quản lý riêng và rotation có kế hoạch thay vì hash đơn giản. Hash email hoặc subject không tự động làm dữ liệu vô danh, vì không gian giá trị có thể đoán được. Không đưa giá trị định danh vào metric label vì sẽ tạo cardinality rất lớn và làm dữ liệu dễ bị truy ngược.

## 6. Tracing một giao dịch đăng nhập

Distributed tracing giúp nối các bước qua gateway, client backend, token endpoint adapter và session service. Trace nên dùng span riêng cho từng giai đoạn:

- `auth.start`
- `auth.redirect`
- `auth.callback`
- `oauth.token_exchange`
- `oidc.id_token_validation`
- `session.create`
- `oauth.refresh`
- `session.reauthentication`

Mỗi span ghi provider ID, client ID, flow, attempt, outcome, error class và latency. Không đưa token, code, verifier, cookie hoặc PII vào span attribute.

Trình duyệt và redirect đến OP thường vượt qua ranh giới trace nội bộ. Không giả định trace context sẽ được truyền an toàn qua mọi redirect. Có thể dùng transaction reference ngẫu nhiên lưu ở server để liên kết callback, nhưng không dùng credential giao thức làm trace ID.

### 6.1. Tracing khi không có callback

Nếu transaction bắt đầu nhưng callback không đến, có thể do người dùng đóng trình duyệt, OP không redirect, callback bị proxy chặn hoặc client không lưu được cookie. Không tự động coi mọi transaction thiếu callback là lỗi provider.

Theo dõi tuổi transaction đang mở, tỷ lệ hoàn tất theo thời gian và nhóm client. Đặt TTL cho transaction state; khi hết hạn, ghi nhận timeout theo nhóm riêng. Tránh giữ state hoặc PKCE verifier vô thời hạn.

## 7. Giám sát PKCE, state và issuer validation

Các kiểm tra bảo vệ authorization flow cũng là nguồn telemetry quan trọng.

### 7.1. State mismatch

Có thể xảy ra khi:

- Cookie hoặc transaction store không được lưu/đọc đúng.
- Người dùng mở nhiều tab và callback bị gắn sai transaction.
- State hết hạn hoặc đã được dùng.
- Callback đến sai client hoặc redirect URI.
- Request bị giả mạo hoặc replay.

Ghi nhóm nguyên nhân, client, flow và tỷ lệ theo thời gian. Không log state nguyên văn. Nếu state lookup thất bại, từ chối flow; không bỏ qua kiểm tra để “cứu” đăng nhập.

### 7.2. PKCE failure

PKCE failure có thể do verifier bị mất, transaction bị ghi đè, callback xử lý nhầm phiên hoặc client gửi verifier không khớp. Nó cũng có thể là dấu hiệu code interception hoặc request bất thường.

Theo dõi số lỗi theo client version, nền tảng và provider. Nếu lỗi chỉ tăng sau một bản phát hành mobile, kiểm tra transaction persistence và lifecycle ứng dụng. Không log code verifier để tìm lỗi.

### 7.3. Issuer và audience mismatch

Issuer mismatch trong authorization response có thể liên quan cấu hình nhiều provider hoặc mix-up attempt. Audience mismatch trong token có thể là token dành cho API khác hoặc client gửi nhầm ID token.

Những trường hợp này cần được ghi như security rejection riêng. Không tự động retry tại một issuer khác hoặc bỏ qua audience để khôi phục request.

## 8. Giám sát token exchange và ID token validation

Token exchange là bước quan trọng vì authorization code thường chỉ dùng một lần. Đo latency và outcome tại token endpoint, nhưng không lưu code hoặc token response.

Các kiểm tra ID token nên được phân loại riêng:

- Chữ ký không hợp lệ hoặc thuật toán không được cho phép.
- Không tìm thấy `kid` trong JWKS đã tin cậy.
- Issuer không khớp.
- Audience hoặc authorized party không khớp.
- ID token hết hạn hoặc chưa có hiệu lực.
- Nonce không khớp.
- Thiếu claim bắt buộc hoặc sai profile.
- Clock skew vượt giới hạn.

Nếu `kid` không biết, verifier có thể refresh JWKS từ URI tin cậy theo chính sách. Theo dõi số lần refresh, kết quả và tuổi JWKS cache. Không tải key từ URL do token header tùy ý cung cấp.

Một tỷ lệ validation failure tăng đột biến sau khi provider xoay vòng khóa có thể là vấn đề cache hoặc metadata. Tuy nhiên, không nới lỏng xác minh chữ ký, issuer hoặc audience để giảm cảnh báo. Khắc phục nguồn khóa và cấu hình tin cậy.

## 9. Giám sát refresh token rotation và reuse

Refresh là vùng dễ gặp race condition và trạng thái không xác định. Hãy theo dõi vòng đời token ở mức token family reference đã bảo vệ, không ghi token.

Các trạng thái vận hành có thể gồm:

- `refresh_started`
- `refresh_succeeded`
- `refresh_rejected`
- `refresh_outcome_unknown`
- `refresh_rotated`
- `refresh_reuse_detected`
- `session_reauth_required`

### 9.1. Phát hiện refresh race

Nếu nhiều request cùng refresh một session, server có thể nhận token cũ gần như đồng thời. Theo dõi:

- Số refresh đang chạy theo phiên (chỉ dùng reference nội bộ có bảo vệ).
- Tỷ lệ refresh request trùng trong khoảng ngắn.
- Tỷ lệ `invalid_grant` sau một lần refresh thành công.
- Số phiên bị đánh dấu reauthentication required.
- Thời gian lưu token mới vào storage sau response.

Dùng single-flight ở client hoặc khóa theo token family ở backend để chỉ có một refresh operation hoạt động. Nếu một response thành công, các request khác dùng token mới đã lưu. Không dùng metric label là session ID hoặc token family ID.

### 9.2. Reuse detection và tín hiệu bảo mật

Refresh token reuse có thể do token bị đánh cắp, client race, retry sau timeout hoặc lỗi lưu token. Không kết luận ngay rằng người dùng bị tấn công; cần đối chiếu thời điểm, thiết bị, client version, network, transaction reference và trạng thái rotation.

Tuy nhiên, không được bỏ qua cảnh báo hoặc tự động tắt reuse detection. Khi có dấu hiệu compromise, thực hiện quy trình thu hồi token family, kết thúc phiên liên quan, yêu cầu xác thực lại và điều tra nguồn rò rỉ.

### 9.3. Kết quả refresh không xác định

Nếu token endpoint đã xử lý refresh nhưng response bị mất, client có thể chỉ giữ refresh token cũ. Ghi `refresh_outcome_unknown`, không ghi token. Áp dụng recovery theo hợp đồng provider; nếu không có cơ chế an toàn, yêu cầu đăng nhập lại. Không retry mù token cũ vì có thể kích hoạt reuse detection.

## 10. Dashboard và SLO

Dashboard cần trả lời ba câu hỏi: người dùng có đăng nhập được không, hệ thống mất bao lâu và lỗi tập trung ở bước nào?

Một dashboard vận hành nên có các nhóm:

| Nhóm | Biểu đồ/metric | Cách đọc |
|---|---|---|
| Funnel đăng nhập | Started → callback → exchange → validation → session | Xác định bước có tỷ lệ rơi lớn |
| Token endpoint | Success rate, latency, timeout, 4xx/5xx | Phân biệt lỗi provider và request |
| PKCE/state | Failure rate theo client version/platform | Phát hiện regression và request bất thường |
| ID token | Validation failure theo nguyên nhân | Phát hiện key/config/clock issue |
| Refresh | Success, invalid_grant, reuse, outcome unknown | Theo dõi sức khỏe phiên dài hạn |
| Dependency | DNS/TLS/JWKS/session store latency | Xác định điểm nghẽn hạ tầng |
| Security | Issuer mismatch, replay, client auth failures | Theo dõi hành vi nghi vấn |
| User impact | Login completion, reauthentication rate | Đo ảnh hưởng thực tế |

### 10.1. Chọn SLI và SLO

Ví dụ SLI:

- Tỷ lệ authorization transaction hợp lệ hoàn tất trong một khoảng thời gian.
- Tỷ lệ token exchange thành công trên request hợp lệ, loại trừ user denial và lỗi cấu hình phía client theo định nghĩa.
- Tỷ lệ refresh thành công trên các refresh attempt đủ điều kiện.
- p95 thời gian từ bắt đầu đến thiết lập session.
- Tỷ lệ phiên phải đăng nhập lại ngoài dự kiến.

SLO cần xác định rõ mẫu số. Nếu tính cả `access_denied` do người dùng từ chối consent vào lỗi hạ tầng, chỉ số sẽ gây hiểu nhầm. Ngược lại, không được loại bỏ các lỗi hệ thống chỉ vì chúng xuất hiện dưới dạng 4xx do cấu hình client.

Đặt mục tiêu theo mức dịch vụ thực tế, loại client và provider. Không sao chép một con số phổ biến mà không có dữ liệu nền.

### 10.2. Cardinality và phân vùng metric

Các label phù hợp thường là provider ID, client ID đã kiểm soát, flow type, environment, platform và error class. Tránh label có giá trị không giới hạn như email, `sub`, state, code, session ID, IP đầy đủ hoặc URL callback chứa query.

Nếu cần phân tích theo tenant, dùng tập tenant được kiểm soát hoặc báo cáo tổng hợp có bảo vệ dữ liệu. Không để metric backend trở thành kho theo dõi từng người dùng.

## 11. Cảnh báo và ngưỡng điều tra

Cảnh báo nên dựa trên tỷ lệ, số lượng tối thiểu, xu hướng và tác động. Một spike nhỏ ở hệ thống có lưu lượng thấp không nhất thiết là sự cố nghiêm trọng.

Các tình huống nên cảnh báo:

- Login completion giảm nhanh so với baseline.
- Token endpoint timeout hoặc 5xx tăng theo provider.
- PKCE hoặc state failure tăng đột biến theo client version.
- `invalid_client` tăng sau thời điểm xoay secret/certificate.
- `invalid_grant` refresh tăng cùng refresh reuse hoặc token store error.
- `kid` không biết xuất hiện liên tục hoặc JWKS refresh thất bại.
- Issuer/audience mismatch tăng từ một client hoặc nguồn.
- Session creation failure tăng dù token exchange vẫn thành công.
- Back-channel logout backlog tăng hoặc notification không được áp dụng.
- Refresh outcome unknown tăng do network instability.

Một cảnh báo tốt nêu rõ provider, môi trường, bước flow, error class, tỷ lệ so với baseline và số giao dịch bị ảnh hưởng. Tránh đưa PII hoặc token vào nội dung cảnh báo.

### 11.1. Phân biệt sự cố và tấn công

Một đợt state mismatch có thể do cookie SameSite hoặc domain cấu hình sai sau khi phát hành ứng dụng. Cũng có thể là CSRF hoặc request replay. Một đợt `invalid_client` có thể do secret hết hạn hoặc credential stuffing vào endpoint. Cần tương quan:

- Thời điểm bắt đầu và phạm vi client/provider.
- Client version, browser/platform và thay đổi triển khai gần nhất.
- Network/TLS/DNS errors.
- Error distribution và request rate.
- Security events khác như issuer mismatch, proof replay hoặc nhiều client authentication failure.

Không phản ứng bằng cách nới lỏng kiểm tra state, PKCE, issuer hoặc audience. Nếu cần giảm tác động, dùng rollback cấu hình hoặc khôi phục credential theo quy trình được kiểm soát.

## 12. Quy trình điều tra sự cố

Khi người dùng báo không đăng nhập được hoặc dashboard có spike lỗi, có thể điều tra theo trình tự:

1. Xác định thời gian, provider, client, môi trường và loại flow.
2. Tìm transaction reference hoặc correlation ID; không yêu cầu người dùng gửi token, code hay cookie.
3. Xem transaction bắt đầu, callback có đến hay không và callback mang success/error.
4. Kiểm tra state lookup, issuer validation và PKCE outcome.
5. Kiểm tra token endpoint latency, status và OAuth error code.
6. Nếu exchange thành công, kiểm tra ID token validation và session creation.
7. Nếu refresh lỗi, kiểm tra rotation state, concurrent refresh, reuse detection và outcome unknown.
8. Đối chiếu DNS, TLS, JWKS, session store, proxy và provider status.
9. Xác định số người dùng/phiên bị ảnh hưởng và thời điểm bắt đầu.
10. Áp dụng biện pháp khắc phục, xác minh phục hồi và ghi lại nguyên nhân.

Nếu nghi token hoặc client credential bị lộ, ưu tiên thu hồi hoặc xoay vòng theo quy trình, giới hạn quyền truy cập log và giữ bằng chứng cần thiết. Không sao chép token vào ticket hoặc chat để “debug”.

### 12.1. Ví dụ: login thất bại sau khi triển khai client mới

Sau khi phát hành phiên bản mới, tỷ lệ callback state mismatch tăng mạnh. Token endpoint vẫn bình thường và các provider khác không có lỗi tương tự.

Điều tra cho thấy ứng dụng mới đổi cookie domain và SameSite setting. Cookie chứa transaction reference không được gửi lại trong callback ở một số trình duyệt. Hệ thống từ chối callback đúng theo chính sách state.

Cách xử lý là khôi phục hoặc sửa cấu hình cookie, kiểm thử các trình duyệt và theo dõi state mismatch trở về baseline. Không bỏ qua state validation để khôi phục tỷ lệ đăng nhập.

### 12.2. Ví dụ: refresh lỗi sau rotation

Một backend có nhiều instance cùng xử lý request. Nhiều request phát hiện access token hết hạn và cùng gửi một refresh token. Một request thành công, các request còn lại gửi token cũ và nhận `invalid_grant`; provider phát hiện reuse.

Telemetry cho thấy nhiều refresh attempt cùng token family reference trong một cửa sổ ngắn. Đội vận hành triển khai single-flight/lock ở tầng session, lưu cặp token mới nguyên tử và yêu cầu xác thực lại cho phiên đã bị thu hồi. Không tắt reuse detection để che lỗi race.

## 13. Quyền truy cập, lưu giữ và bảo vệ telemetry

Dữ liệu giám sát identity có thể tiết lộ hành vi đăng nhập, tổ chức, thiết bị, địa chỉ mạng và quan hệ tài khoản. Cần bảo vệ nó như dữ liệu nhạy cảm.

- Chỉ cấp quyền đọc log và trace cho nhóm cần thiết.
- Tách quyền vận hành khỏi quyền quản trị credential.
- Dùng mã hóa khi truyền và lưu trữ.
- Đặt retention theo mục đích và nghĩa vụ pháp lý.
- Redact dữ liệu ở application, gateway, proxy, APM và error tracker.
- Audit việc truy cập và export log.
- Dùng dữ liệu tổng hợp khi có thể.
- Kiểm tra định kỳ rằng debug mode không ghi token.
- Không dùng log identity làm nguồn phân tích hành vi cá nhân ngoài mục đích đã công bố.

Cần có quy trình xóa hoặc ẩn danh dữ liệu khi hết thời hạn lưu giữ. Việc giữ log lâu hơn không mặc nhiên làm hệ thống an toàn hơn; nó làm tăng lượng dữ liệu có thể bị lộ khi kho telemetry bị xâm phạm.

## 14. Checklist triển khai giám sát

Trước khi đưa flow OAuth/OIDC vào production, xác nhận:

- Mỗi bước có event name và outcome được chuẩn hóa.
- Có correlation ID riêng, không dùng state/code/token.
- Có metric cho login funnel, token exchange, ID token validation và refresh.
- Có phân loại user denial, client error, provider error và security rejection.
- Log, trace, APM và proxy đã redaction credential.
- Không ghi authorization code, token, PKCE verifier, cookie hoặc client secret.
- Metric labels không chứa subject, email, session ID hoặc dữ liệu cardinality cao.
- Có dashboard p50/p95/p99 và success rate theo provider/client/flow.
- Có cảnh báo cho timeout, 5xx, state/PKCE failure, invalid_client, refresh reuse và JWKS failure.
- Có SLI/SLO với mẫu số được định nghĩa rõ.
- Có runbook cho code exchange timeout và refresh outcome unknown.
- Có quy trình điều tra token compromise và thu hồi credential.
- Có retention, RBAC, encryption và audit cho telemetry.
- Kiểm thử telemetry bằng request lỗi và xác nhận dữ liệu nhạy cảm đã được che.

## 15. Nguyên tắc cần nhớ

- Quan sát từng giai đoạn của authorization, callback, token exchange, ID token validation và session creation.
- Tách attempt, transaction và session để đo đúng tỷ lệ và tác động.
- Chuẩn hóa lỗi theo bước và nguyên nhân; user denial không giống sự cố hạ tầng.
- Timeout ở token endpoint có thể để lại kết quả không xác định; refresh rotation cần theo dõi riêng.
- Dùng correlation ID ngẫu nhiên để nối log và trace; không dùng state, code hoặc token làm mã tương quan.
- Không ghi authorization code, access token, refresh token, ID token, client secret, PKCE verifier hoặc cookie.
- Theo dõi refresh reuse, concurrent refresh, JWKS rotation, issuer/audience mismatch và session store errors.
- Metric phải có cardinality được kiểm soát; không đưa định danh người dùng vào label.
- Dashboard và SLO phải phản ánh hoàn tất flow và tác động người dùng, với mẫu số rõ ràng.
- Bảo vệ telemetry bằng RBAC, encryption, retention và audit; chuẩn bị runbook cho các trạng thái không xác định.

Một hệ thống vận hành đáng tin cậy có thể xác định lỗi xảy ra ở bước nào, bao nhiêu giao dịch bị ảnh hưởng và credential nào cần được bảo vệ hoặc thu hồi, mà không phải lưu chính credential để điều tra.

