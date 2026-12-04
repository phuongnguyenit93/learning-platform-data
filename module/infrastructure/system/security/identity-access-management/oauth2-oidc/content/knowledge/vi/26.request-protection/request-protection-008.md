# Điều kiện hỗ trợ và cách kết hợp các extension

OAuth 2.0 và OpenID Connect có nhiều extension để bảo vệ các giai đoạn khác nhau của giao dịch: gửi authorization request, nhận authorization response, mô tả quyền chi tiết và chứng minh client đang sở hữu khóa gắn với token. Các extension này không thay thế lẫn nhau. Một hệ thống chỉ an toàn khi Authorization Server, client, Resource Server, thư viện, client registration và hạ tầng vận hành cùng hỗ trợ đúng profile đã thống nhất.

Khi lựa chọn extension, cần xác định rõ nó bảo vệ phần nào của luồng. JWT-Secured Authorization Request (JAR) bảo vệ tính toàn vẹn và nguồn gốc của authorization request; Pushed Authorization Requests (PAR) chuyển request trực tiếp đến Authorization Server trước khi browser được điều hướng; JWT-Secured Authorization Response Mode (JARM) bảo vệ authorization response; Rich Authorization Requests (RAR) mô tả quyền có cấu trúc; DPoP và mTLS ràng buộc token với bằng chứng sở hữu khóa khi gọi API. Các cơ chế này có thể kết hợp, nhưng chỉ khi từng thành phần hỗ trợ và cấu hình đúng.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua kiến thức chỉ riêng Java, Spring hoặc Spring Security.

## 1. Bản đồ các extension và mục tiêu bảo vệ

| Cơ chế | Giai đoạn | Mục tiêu chính | Không thay thế |
|---|---|---|---|
| PKCE | Đổi authorization code | Ràng buộc code với client đã tạo `code_verifier`, giảm nguy cơ code interception. | Không ký toàn bộ authorization request hoặc bảo vệ token khỏi XSS. |
| JAR (RFC 9101) | Authorization request | Đóng request trong JWT có thể ký và/hoặc mã hóa; bảo vệ integrity, authenticity và tùy chọn confidentiality. | Không tự loại bỏ request khỏi front-channel. |
| PAR (RFC 9126) | Authorization request | Gửi tham số request trực tiếp đến PAR endpoint; browser chỉ mang `request_uri` tham chiếu đến request đã push. | Không tự ký request nếu không kết hợp JAR hoặc cơ chế xác thực phù hợp. |
| JARM | Authorization response | Đóng response parameters trong JWT được ký và có thể mã hóa. | Không thay thế xác minh ID token hoặc kiểm tra state/giao dịch. |
| Issuer identification (RFC 9207) | Authorization response | Cho client biết Authorization Server đã tạo response, hỗ trợ chống mix-up. | Không thay thế kiểm tra chữ ký/token và PKCE. |
| RAR (RFC 9396) | Yêu cầu quyền | Biểu diễn quyền chi tiết bằng `authorization_details` có cấu trúc. | Không phải cơ chế ký/mã hóa request hoặc ràng buộc token với khóa. |
| DPoP (RFC 9449) | Token endpoint và Resource Server | Ràng buộc token với khóa công khai của client và yêu cầu proof-of-possession theo từng request. | Không bảo vệ authorization request hoặc chống XSS đang hoạt động trong browser. |
| mTLS (RFC 8705) | Client authentication và Resource Server | Xác thực client bằng TLS client certificate; tùy chọn ràng buộc access token với chứng thư. | Không tự động biến mọi token lấy qua mTLS thành certificate-bound token. |

Các lớp này có thể được xếp theo luồng:

```mermaid
flowchart TD
    A[Client tạo authorization request] --> B[PKCE: tạo code challenge]
    B --> C{Cần bảo vệ request?}
    C -- Có --> D[JAR: ký/mã hóa request object]
    C -- Không --> E[Request parameters]
    D --> F{Cần đưa request khỏi front-channel?}
    E --> F
    F -- Có --> G[PAR: push request đến AS]
    F -- Không --> H[Authorization endpoint]
    G --> H
    H --> I[Người dùng xác thực và consent]
    I --> J{Response protection?}
    J -- Có --> K[JARM: JWT response]
    J -- Không --> L[Authorization response chuẩn]
    K --> M[Client xác minh response và issuer/state]
    L --> M
    M --> N[Đổi code + PKCE tại token endpoint]
    N --> O{Sender constraint?}
    O -- DPoP --> P[Token gắn với DPoP key]
    O -- mTLS --> Q[Token gắn với client certificate nếu được cấu hình]
    O -- Không --> R[Bearer access token]
    P --> S[Resource Server xác minh token + proof]
    Q --> S
    R --> T[Resource Server xác minh token và quyền]
```

## 2. Điều kiện chung trước khi bật extension

Không nên bật một extension chỉ vì thư viện client có tùy chọn tương ứng. Trước hết cần xác nhận các điều kiện ở cả hai phía.

### Authorization Server

- Hỗ trợ đúng extension và phiên bản/profile cần dùng.
- Công bố endpoint, response mode, thuật toán và metadata tương ứng nếu chuẩn có quy định.
- Cho phép extension trong client registration hoặc policy của tenant.
- Xác minh đúng chữ ký, mã hóa, audience, thời hạn, replay và client binding.
- Có cách quản lý signing/encryption keys, certificate, DPoP nonce và rotation.
- Có giới hạn kích thước request, thời gian sống và chính sách lưu request đã push.

### OAuth/OIDC client

- Biết extension nào được yêu cầu bắt buộc và extension nào chỉ là tùy chọn.
- Có thư viện JOSE/TLS/DPoP phù hợp, kiểm tra thuật toán theo allowlist.
- Quản lý private key, certificate, `state`, `nonce`, PKCE verifier và `request_uri` đúng vòng đời.
- Xác minh response theo issuer/client registration; không chỉ decode JWT.
- Có hành vi fail-closed khi extension bắt buộc không được đáp ứng.

### Resource Server

- Biết access-token profile được phát hành: bearer, DPoP-bound hoặc certificate-bound.
- Xác minh issuer, audience, thời hạn, scope/permission và token type.
- Nếu token bị ràng buộc khóa, xác minh DPoP proof hoặc client certificate trên request API.
- Không chấp nhận bearer token ở endpoint yêu cầu sender-constrained token hoặc ngược lại nếu profile không cho phép.

### Client registration và vận hành

- Redirect URI, client type, token endpoint authentication method, thuật toán, key/JWKS và scope phải khớp.
- Có quy trình onboarding, rotation, thu hồi khóa/chứng thư và thay đổi cấu hình.
- Log không chứa request object nhạy cảm, authorization code, token, private key hoặc proof có thể bị replay.
- Kiểm thử trên đúng browser, mobile user-agent, proxy, gateway và môi trường triển khai thực tế.

## 3. Khám phá khả năng hỗ trợ và metadata

Client cần xác định khả năng từ metadata chuẩn hoặc tài liệu/registration của provider. Không được suy ra một extension được hỗ trợ chỉ vì endpoint trả HTTP 200 hoặc thư viện có thể tạo payload.

Một số metadata thường gặp:

| Extension | Metadata/đầu mối cần kiểm tra | Nguồn chuẩn |
|---|---|---|
| PAR | `pushed_authorization_request_endpoint`, `require_pushed_authorization_requests` | RFC 9126; Authorization Server Metadata. |
| JAR | `request_parameter_supported`, `request_uri_parameter_supported`; thuật toán/khóa được chấp nhận và registration cho request object | RFC 9101, RFC 8414 và tài liệu registration. |
| Issuer identification | `authorization_response_iss_parameter_supported` | RFC 9207. |
| DPoP | `dpop_signing_alg_values_supported` nếu được công bố; token response có thể báo `token_type=DPoP` | RFC 9449. |
| mTLS | `mtls_endpoint_aliases`, `tls_client_certificate_bound_access_tokens` nếu được công bố | RFC 8705. |
| JARM | Các response mode JWT và thuật toán ký/mã hóa mà OP hỗ trợ | Đặc tả OpenID Foundation JARM và provider metadata. |
| RAR | Hỗ trợ `authorization_details`, các `type` và schema quyền mà provider/resource công bố | RFC 9396 và tài liệu API/provider. |

Metadata chỉ là một phần của hợp đồng. Cần xác nhận client đã được đăng ký để sử dụng extension, thuật toán và key cụ thể. Một Authorization Server có thể hỗ trợ PAR toàn cục nhưng chỉ bắt buộc PAR với một số client; có thể hỗ trợ JAR nhưng giới hạn thuật toán; hoặc hỗ trợ DPoP ở token endpoint nhưng Resource Server cụ thể chưa hỗ trợ proof.

Khi metadata không công bố một khả năng, không được tự giả định là provider có hỗ trợ. Hãy dùng tài liệu chính thức, client registration và kiểm thử tích hợp. Không gọi endpoint tùy đoán hoặc hạ cấp sang luồng yếu hơn khi một extension bắt buộc bị thiếu.

## 4. JAR: bảo vệ authorization request bằng JWT

JWT-Secured Authorization Request (JAR, RFC 9101) cho phép client đóng authorization parameters trong một Request Object dạng JWT. Request Object có thể được ký để bảo vệ integrity và nguồn gốc; có thể được mã hóa để bảo vệ confidentiality khi request chứa dữ liệu không nên lộ cho bên trung gian.

Client có thể gửi Request Object bằng tham số `request`, hoặc tham chiếu bằng `request_uri` theo cơ chế được Authorization Server hỗ trợ. Các claim và parameter quan trọng phải nhất quán với client registration và authorization request đang thực hiện.

JAR hữu ích khi:

- Cần bảo vệ tính toàn vẹn của tập tham số authorization, tránh bị sửa trên đường truyền hoặc bởi thành phần trung gian.
- Cần chứng minh request object được tạo bởi client sở hữu signing key đã đăng ký.
- Cần mã hóa một số dữ liệu authorization nhạy cảm cho Authorization Server.
- Cần chuẩn hóa request phức tạp hoặc chứa nhiều tham số.

JAR không tự bảo vệ toàn bộ browser session. Client vẫn cần `state`, PKCE, `nonce` khi dùng OIDC và redirect URI đã đăng ký. Nếu gửi JWT trong `request` qua browser URL, request object có thể vẫn xuất hiện trong front-channel, browser history, proxy log hoặc telemetry; dùng PAR khi cần giảm việc truyền tham số qua browser.

### Điều kiện triển khai JAR

- Client có signing key phù hợp và Authorization Server đã đăng ký/trust đúng public key.
- Hai bên thống nhất thuật toán ký; không chấp nhận `alg=none` hoặc thuật toán ngoài allowlist.
- Nếu mã hóa, hai bên thống nhất encryption algorithm/key management algorithm và key rotation.
- Authorization Server xác minh chữ ký, `iss`, `aud`, `exp`, client binding và các tham số request theo RFC 9101.
- Chống replay bằng thời hạn ngắn, `jti`/request tracking theo profile và policy phù hợp.
- Client không đưa signing private key vào browser bundle của public SPA.

Ví dụ khái niệm Request Object (payload rút gọn):

```json
{
  "iss": "client-portal",
  "aud": "https://login.example.test",
  "client_id": "client-portal",
  "response_type": "code",
  "redirect_uri": "https://app.example.test/callback",
  "scope": "openid profile invoices.read",
  "state": "<random-state>",
  "nonce": "<random-nonce>",
  "code_challenge": "<S256-challenge>",
  "code_challenge_method": "S256",
  "exp": 1796386200,
  "jti": "req-7f2a91"
}
```

Đây chỉ là ví dụ minh họa. JWT thực tế cần ký theo thuật toán được đăng ký; payload không được coi là tin cậy chỉ vì decode thành công.

## 5. PAR: đưa authorization request ra khỏi front-channel

Pushed Authorization Requests (PAR, RFC 9126) cho phép client gửi authorization request trực tiếp đến PAR endpoint của Authorization Server qua HTTPS trước khi điều hướng browser. Authorization Server trả một `request_uri` ngắn hạn. Browser sau đó được điều hướng đến authorization endpoint với `client_id` và `request_uri`, thay vì mang toàn bộ tham số request.

Luồng cơ bản:

1. Client tạo authorization request với redirect URI, scope, state, PKCE challenge và các tham số cần thiết.
2. Client gửi request đến PAR endpoint bằng phương thức client authentication đã đăng ký nếu được yêu cầu.
3. Authorization Server kiểm tra client, request parameters và policy.
4. Authorization Server trả `request_uri` cùng `expires_in`.
5. Client chuyển browser đến authorization endpoint với `client_id` và `request_uri`.
6. Authorization Server lấy request đã lưu, kiểm tra còn hiệu lực và tiếp tục authorization.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization Server
    participant B as Browser
    C->>AS: POST PAR endpoint (request parameters)
    AS->>AS: Xác thực client và kiểm tra request
    AS-->>C: request_uri + expires_in
    C->>B: Điều hướng đến authorization endpoint
    B->>AS: client_id + request_uri
    AS->>AS: Nạp request đã push và xử lý authorization
    AS-->>B: Redirect callback với authorization response
```

PAR giảm việc đưa các tham số authorization đầy đủ qua browser và cho phép AS kiểm tra request trước khi hiển thị trang đăng nhập/consent. Nhưng PAR tự nó không ký request object: tính xác thực phụ thuộc cơ chế client authentication và cấu hình endpoint. Kết hợp PAR với JAR khi cần cả request object có integrity/authenticity và request parameters không đi qua front-channel.

### Điều kiện và lưu ý PAR

- AS công bố `pushed_authorization_request_endpoint` và client được phép dùng PAR.
- Client gửi request đến đúng endpoint HTTPS lấy từ metadata tin cậy.
- Client authentication phải khớp registration; public client không được nhúng secret để đáp ứng endpoint.
- `request_uri` phải được giữ đúng nguyên dạng, gắn với client/giao dịch và dùng trước khi hết hạn.
- Không ghi `request_uri` cùng dữ liệu nhạy cảm vào log công khai nếu nó có thể dùng để tham chiếu giao dịch đang chờ.
- Không tái sử dụng `request_uri` sau khi hết hạn hoặc cho một client/giao dịch khác.
- Nếu AS yêu cầu PAR (`require_pushed_authorization_requests=true`), client không được gửi authorization request trực tiếp như một fallback ngầm.

## 6. Kết hợp JAR và PAR

JAR và PAR giải quyết hai khía cạnh bổ sung:

- JAR bảo vệ cấu trúc và tính toàn vẹn của authorization request bằng Request Object có thể ký/mã hóa.
- PAR chuyển request trực tiếp đến AS và để browser chỉ mang một tham chiếu ngắn hạn.

Khi kết hợp, client tạo Request Object, gửi nó trong PAR request, rồi dùng `request_uri` do AS trả về để khởi tạo browser redirect. AS xác minh Request Object và xử lý request đã push theo profile đã thống nhất.

Ví dụ luồng:

```text
Client
  1. Tạo Request Object JWT (ký, có thể mã hóa)
  2. POST PAR endpoint: client_id + request=<signed-request-object>
Authorization Server
  3. Xác minh client và Request Object
  4. Lưu authorization request, trả request_uri + expires_in
Browser
  5. GET authorization endpoint?client_id=...&request_uri=...
Authorization Server
  6. Nạp request đã push, xác minh và hiển thị login/consent
```

Không phải hệ thống nào cũng bắt buộc cả hai. Nếu AS chỉ hỗ trợ PAR, dùng PAR theo contract; nếu hỗ trợ JAR nhưng không PAR, Request Object có thể được gửi theo phương thức JAR được hỗ trợ. Nếu policy yêu cầu signed request object, client không được bỏ chữ ký khi có lỗi key hoặc thuật toán.

## 7. JARM: bảo vệ authorization response

JWT-Secured Authorization Response Mode (JARM) là đặc tả của OpenID Foundation, không phải một RFC IETF. JARM cho phép Authorization Server đóng authorization response parameters trong JWT được ký và có thể mã hóa, thay vì trả từng tham số code/state/error dưới dạng query/form thông thường.

Client nhận một tham số response JWT theo response mode được provider hỗ trợ. Client phải xác minh chữ ký, issuer, audience, thời hạn, state và các điều kiện của JARM trước khi sử dụng authorization code hoặc lỗi bên trong.

JARM hữu ích khi:

- Cần integrity và authenticity mạnh hơn cho authorization response.
- Có nhiều Authorization Server và cần response có nguồn gốc xác minh được.
- Cần giảm nguy cơ sửa đổi response parameters ở front-channel.
- Cần mã hóa response chứa thông tin nhạy cảm theo profile hỗ trợ.

JARM không thay thế ID token. Một JARM response chứng minh authorization response được phát hành bởi AS theo JARM profile; ID token vẫn phải được xác minh theo OIDC khi client thực hiện xác thực người dùng.

### Điều kiện JARM

- OP/AS hỗ trợ JARM response mode và client registration bật đúng mode.
- Hai bên thống nhất thuật toán ký và, nếu dùng, mã hóa response.
- Client có public verification key/metadata đúng để xác minh JWT response.
- Client kiểm tra `iss`, `aud`, `exp`, `state` và response parameters theo JARM specification.
- Không chấp nhận JWT response hết hạn, sai audience, sai issuer hoặc không gắn với authorization transaction đang chờ.
- Không decode JWT rồi sử dụng code trước khi xác minh chữ ký và claim.

## 8. Issuer identification và chống Authorization Server mix-up

Khi client làm việc với nhiều Authorization Server, một response có thể bị chuyển nhầm đến client hoặc endpoint không đúng issuer. RFC 9207 định nghĩa tham số `iss` trong authorization response để client kiểm tra Authorization Server nào đã tạo response.

Client nên:

1. Gắn authorization transaction với issuer đã chọn trước khi redirect.
2. Lưu issuer mong đợi cùng `state`, PKCE verifier, redirect URI và nonce.
3. Nhận `iss` trong response nếu AS hỗ trợ/cấu hình theo RFC 9207.
4. So sánh chính xác issuer trả về với issuer đã chọn; không dùng so sánh hostname gần đúng.
5. Từ chối response nếu issuer không khớp hoặc thiếu trong trường hợp profile yêu cầu.
6. Đổi code tại token endpoint thuộc đúng issuer đó.

Nếu dùng JARM, client cần tuân thủ cách issuer được biểu diễn và xác minh trong JARM profile, đồng thời tránh kiểm tra mâu thuẫn giữa issuer trong JWT và transaction đã lưu. Issuer identification bổ sung cho state/PKCE; không thay thế các cơ chế đó.

## 9. RAR: quyền chi tiết có cấu trúc

Rich Authorization Requests (RAR, RFC 9396) mở rộng authorization request với tham số `authorization_details`, cho phép client mô tả quyền có cấu trúc và gắn với ngữ cảnh nghiệp vụ cụ thể hơn một scope chuỗi.

Ví dụ một client thanh toán yêu cầu quyền thực hiện giao dịch với thông tin loại hành động, tài khoản và giới hạn:

```json
{
  "authorization_details": [
    {
      "type": "payment_initiation",
      "instructedAmount": {
        "currency": "VND",
        "amount": "2500000"
      },
      "creditorName": "Example Supplier",
      "creditorAccount": {
        "iban": "<account-reference>"
      }
    }
  ]
}
```

Đây là ví dụ minh họa; `type` và schema cụ thể phải được resource/provider công bố. RAR giúp người dùng và AS xem xét quyền theo nội dung nghiệp vụ, ví dụ một khoản thanh toán cụ thể, thay vì chỉ một scope tổng quát như `payments.write`.

RAR không tự bảo vệ integrity của request. Nếu cần request integrity, kết hợp với JAR; nếu cần đưa request khỏi front-channel, kết hợp thêm PAR. Resource Server vẫn phải kiểm tra access token và quyền trên giao dịch thực tế. Không được coi một `authorization_details` do client gửi là bằng chứng đã được người dùng chấp thuận nếu chưa xác minh grant/response theo profile.

## 10. DPoP và mTLS: bảo vệ việc sử dụng token

JAR, PAR và JARM chủ yếu bảo vệ trao đổi authorization request/response. DPoP và mTLS giải quyết một giai đoạn khác: giảm nguy cơ bearer token bị sử dụng lại bởi bên chỉ đánh cắp được chuỗi token.

### DPoP

DPoP (RFC 9449) dùng một khóa công khai/riêng do client quản lý. Client tạo DPoP proof JWT cho request đến token endpoint hoặc Resource Server. Access token được phát hành có thể gắn với thumbprint của khóa công khai (thường qua claim confirmation `cnf.jkt`). Khi gọi API, client gửi access token cùng DPoP proof; Resource Server xác minh proof, HTTP method, URI, thời điểm, ID proof và token binding theo RFC.

DPoP cần:

- AS và Resource Server hỗ trợ DPoP đúng profile.
- Client tạo/giữ private key an toàn và dùng thuật toán được chấp nhận.
- Client xử lý nonce nếu server yêu cầu.
- Resource Server xác minh `ath`, `htm`, `htu`, `iat`, `jti` và key binding theo RFC 9449.
- Không dùng DPoP proof cũ cho request khác hoặc replay sau thời hạn.

DPoP giảm rủi ro token replay khi token bị lấy riêng lẻ, nhưng không ngăn XSS đang chạy trong browser gọi API qua ứng dụng hoặc sử dụng khóa/proof operation mà ứng dụng cung cấp.

### mTLS

mTLS (RFC 8705) xác thực client bằng chứng thư TLS và có thể ràng buộc access token với chứng thư. Với certificate-bound token, Resource Server so khớp thumbprint chứng thư trong TLS connection với claim confirmation của token. mTLS phù hợp với backend, workload hoặc môi trường quản lý PKI; triển khai qua proxy cần trust boundary rõ ràng.

Không nhầm hai trường hợp:

- Client dùng mTLS để xác thực tại token endpoint nhưng AS phát hành bearer token thường.
- AS phát hành certificate-bound token và Resource Server bắt buộc xác minh chứng thư tương ứng.

Chỉ trường hợp thứ hai mới ràng buộc token với chứng thư ở API. DPoP và mTLS là hai phương án sender-constraining khác nhau; lựa chọn theo khả năng client, AS, Resource Server và hạ tầng.

## 11. Các cách kết hợp thường gặp

| Kịch bản | Tổ hợp hợp lý | Lý do |
|---|---|---|
| SPA public client, API thông thường | Authorization Code + PKCE, state, nonce; PAR nếu AS yêu cầu/hỗ trợ | PKCE bảo vệ code; PAR giảm tham số qua browser khi cần. Không nhúng client secret. |
| Web backend/BFF, request chứa nhiều tham số nhạy cảm | JAR + PAR + Authorization Code + PKCE | JAR bảo vệ request object; PAR giảm front-channel exposure; PKCE vẫn ràng buộc code. |
| Client kết nối nhiều Authorization Server | State + PKCE + issuer identification; JARM nếu hỗ trợ | Giảm mix-up và bảo vệ authorization response. |
| Thanh toán cần consent theo từng giao dịch | RAR + JAR/PAR; JARM nếu cần response protection | RAR mô tả giao dịch/quyền chi tiết; JAR/PAR bảo vệ cách gửi request. |
| Backend gọi API có nguy cơ token replay | mTLS-bound access token hoặc DPoP | Ràng buộc token với khóa/chứng thư ở Resource Server. |
| Mobile/native app | Authorization Code + PKCE qua external user-agent; PAR/JAR nếu provider hỗ trợ | Bảo vệ code và request; không nhúng secret trong binary. |
| Hệ thống yêu cầu cả request và response integrity | JAR + PAR + JARM + state/PKCE/issuer checks | Bảo vệ các giai đoạn khác nhau; cần kiểm tra tương thích và key lifecycle. |

Không nên bật tất cả extension theo kiểu “càng nhiều càng an toàn”. Mỗi extension thêm endpoint, key, metadata, trạng thái, thuật toán và failure mode. Chọn theo threat model, yêu cầu pháp lý/nghiệp vụ, khả năng provider và chi phí vận hành.

## 12. Ví dụ end-to-end: BFF dùng JAR + PAR + JARM

Giả sử BFF cần khởi tạo đăng nhập OIDC và yêu cầu quyền đọc dữ liệu tài chính:

1. BFF tạo `state`, `nonce`, PKCE verifier và challenge.
2. BFF tạo Request Object chứa `client_id`, issuer/audience, redirect URI, response type, scope, state, nonce, PKCE challenge và thời hạn; ký bằng private key đã đăng ký.
3. BFF gửi Request Object đến PAR endpoint qua HTTPS, xác thực client theo registration.
4. AS xác minh client và Request Object, lưu request, trả `request_uri` và `expires_in`.
5. BFF chuyển browser đến authorization endpoint bằng `client_id` và `request_uri`.
6. AS nạp request đã push, xác minh policy và hiển thị login/consent.
7. AS chuyển browser về callback bằng JARM response JWT theo response mode đã thống nhất.
8. BFF xác minh chữ ký, issuer, audience, thời hạn, state và response parameters; nếu có RFC 9207 issuer, so khớp issuer với transaction.
9. BFF đổi authorization code tại token endpoint với PKCE verifier và client authentication.
10. BFF xác minh ID token theo OIDC, lưu token server-side và tạo phiên browser mới.
11. BFF gọi API bằng access token; nếu dùng DPoP hoặc mTLS-bound token, BFF thực hiện proof/certificate binding tương ứng.

```mermaid
sequenceDiagram
    participant BFF as BFF client
    participant AS as Authorization Server
    participant Browser as Browser
    participant API as Resource Server
    BFF->>BFF: state + nonce + PKCE verifier/challenge
    BFF->>BFF: Tạo và ký JAR Request Object
    BFF->>AS: PAR request + Request Object
    AS->>AS: Xác minh client/JAR, lưu request
    AS-->>BFF: request_uri + expires_in
    BFF->>Browser: Redirect authorization endpoint + request_uri
    Browser->>AS: Authorization request
    AS->>Browser: Login/consent
    AS-->>Browser: Redirect callback với JARM response
    Browser->>BFF: Callback
    BFF->>BFF: Xác minh JARM, state và issuer
    BFF->>AS: Token request + code_verifier + client auth
    AS-->>BFF: Access token + ID token
    BFF->>BFF: Xác minh ID token và lưu token
    BFF->>API: API request + access token (+ DPoP/mTLS nếu cấu hình)
    API-->>BFF: API response
```

Ví dụ này chỉ đúng khi AS hỗ trợ JAR, PAR và JARM cho client đã đăng ký; token endpoint và Resource Server phải hỗ trợ phương thức sender-constraining nếu BFF sử dụng DPoP/mTLS-bound token.

## 13. Khi nào không nên kết hợp một extension?

- Không cần JAR nếu request đơn giản, không có yêu cầu ký/mã hóa request và provider không hỗ trợ; vẫn dùng PKCE/state/nonce theo flow.
- Không cần PAR nếu request nhỏ, provider không hỗ trợ và không có policy bắt buộc; nhưng không tự ý bỏ PAR khi AS yêu cầu.
- Không cần JARM nếu response protection không nằm trong threat model và provider không hỗ trợ; vẫn xác minh response/state theo OAuth/OIDC.
- Không cần RAR nếu scope/API permission đã biểu đạt đủ quyền và không có nhu cầu authorization details theo giao dịch.
- Không dùng DPoP nếu client/AS/Resource Server không thể quản lý proof/key/nonce đúng cách; đừng tự gửi header DPoP mà không có token binding.
- Không dùng mTLS-bound token nếu TLS termination và certificate propagation không bảo đảm Resource Server nhìn thấy đúng chứng thư đã xác thực.

Việc không dùng extension không đồng nghĩa bỏ baseline security. Authorization Code + PKCE, redirect URI chính xác, state, nonce khi dùng OIDC, xác minh token và kiểm tra quyền API vẫn phải được thực hiện theo flow/profile tương ứng.

## 14. Không downgrade khi extension bắt buộc thất bại

Một lỗi triển khai nguy hiểm là cố dùng extension trước, nhưng khi endpoint hoặc chữ ký thất bại lại tự chuyển sang request/response yếu hơn mà không có policy cho phép. Ví dụ:

- PAR thất bại thì gửi toàn bộ authorization parameters qua query string.
- JAR signature không hợp lệ thì bỏ Request Object và gửi tham số thường.
- JARM validation thất bại thì lấy `code` từ query parameter không được bảo vệ.
- DPoP proof bị từ chối thì gửi lại cùng access token như bearer token.
- mTLS handshake lỗi thì tự chuyển sang client secret hoặc bearer token không theo registration.

Nếu extension được policy/registration yêu cầu, lỗi phải làm giao dịch thất bại an toàn. Fallback chỉ được dùng khi đã được định nghĩa rõ trong profile, client registration, threat model và kiểm thử; không được quyết định tùy tiện ở runtime.

### Phân biệt lỗi tạm thời và lỗi bảo mật

| Tình huống | Hành vi |
|---|---|
| PAR endpoint tạm thời unavailable | Dừng giao dịch hoặc retry có giới hạn theo policy; không tự gửi request yếu hơn nếu PAR là bắt buộc. |
| JAR signature/issuer/audience không hợp lệ | Từ chối request; không fallback sang request parameters không ký. |
| `request_uri` hết hạn | Tạo giao dịch mới và PAR request mới; không tái sử dụng URI cũ. |
| JARM signature/issuer/audience/state sai | Từ chối response; không dùng authorization code bên trong JWT chưa xác minh. |
| DPoP nonce/proof không hợp lệ | Xử lý nonce/retry theo RFC/provider; không tự bỏ sender constraint. |
| Certificate mismatch/revoked | Từ chối xác thực; không chuyển sang credential khác nếu chưa có registration/policy cho phép. |

## 15. Quản lý khóa, thuật toán và replay

Các extension dựa trên JWT hoặc proof-of-possession làm tăng trách nhiệm quản lý khóa.

- Dùng thuật toán được chuẩn và provider hỗ trợ; cấu hình allowlist thay vì chấp nhận thuật toán do token tự chọn.
- Không dùng `alg=none`; xác minh thuật toán thực tế khớp cấu hình client/issuer.
- Tách signing key và encryption key khi profile yêu cầu; giới hạn quyền sử dụng từng khóa.
- Công bố/đăng ký public key qua JWKS hoặc cơ chế certificate registration đáng tin cậy.
- Xoay khóa có thời gian chồng lấn hợp lý; không xóa key cũ trước khi token/request hợp lệ hết thời hạn.
- Kiểm tra `iss`, `aud`, `exp`, `iat`, `jti` và transaction binding theo từng loại JWT; không dùng chung một validator cho JAR, JARM, ID token và access token nếu semantics khác nhau.
- Chống replay bằng thời hạn ngắn, `jti`/nonce tracking và one-time request URI theo profile.
- Đồng bộ đồng hồ hệ thống; giới hạn clock skew theo policy, không mở cửa sổ thời gian quá rộng.
- Không ghi JWT request/response chứa dữ liệu nhạy cảm, DPoP proof có thể replay hoặc token vào log.

Một chữ ký hợp lệ chỉ chứng minh JWT được ký bởi khóa tương ứng; nó không tự chứng minh JWT đúng issuer, audience, loại token, giao dịch hoặc thời hạn. Từng extension cần kiểm tra claim theo đúng đặc tả của nó.

## 16. Ma trận tương thích cần kiểm thử

Không chỉ kiểm thử từng extension riêng lẻ. Cần kiểm thử các tổ hợp mà sản phẩm thực sự sử dụng.

| Tổ hợp | Điều cần xác minh |
|---|---|
| JAR đơn lẻ | AS xác minh chữ ký/mã hóa, client binding, audience, thời hạn và replay. |
| PAR đơn lẻ | PAR endpoint được công bố, client được phép push, request URI đúng client và hết hạn đúng. |
| JAR + PAR | AS nhận Request Object tại PAR endpoint, xác minh đúng và browser chỉ dùng request URI. |
| JARM + RFC 9207 issuer | Issuer/transaction được so khớp đúng; client không chấp nhận response từ AS khác. |
| PAR + JARM | Request được push và response JWT được xác minh; callback parser không đọc nhầm tham số thường. |
| RAR + JAR/PAR | Authorization details giữ nguyên cấu trúc, được consent đúng và gắn với grant/token theo provider contract. |
| DPoP + refresh token rotation | Refresh proof và token binding đúng; concurrent refresh/reuse được xử lý. |
| mTLS + certificate-bound token | Token `cnf` khớp chứng thư tại Resource Server, kể cả qua proxy/TLS termination. |
| JAR + PAR + JARM + DPoP | Request, response, token issuance và API proof được xác minh độc lập; không nhầm key/issuer/audience giữa các JWT. |
| Extension bắt buộc bị thiếu hoặc lỗi | Client fail-closed; không tự downgrade. |

Kiểm thử thêm browser history, reverse proxy, load balancer, CDN, mobile external user-agent, clock skew, key rotation, request replay, retry và log redaction. Mỗi môi trường staging/production phải có metadata và client registration tương ứng; không dùng key hoặc redirect URI của môi trường khác.

## 17. Ví dụ bảng quyết định chọn extension

| Câu hỏi threat model | Cơ chế nên xem xét |
|---|---|
| Authorization request có thể bị sửa hoặc cần chứng minh nguồn gốc client? | JAR. |
| Request parameters nhạy cảm hoặc quá dài, không muốn đi qua browser? | PAR; kết hợp JAR nếu cần request integrity. |
| Cần bảo vệ authorization response bằng chữ ký/mã hóa? | JARM. |
| Client kết nối nhiều AS và cần xác định chính xác issuer của response? | RFC 9207 issuer identification cùng state/PKCE. |
| Quyền cần gắn với một giao dịch/tài nguyên cụ thể, không chỉ scope? | RAR. |
| Access token có nguy cơ bị đánh cắp và phát lại từ client khác? | DPoP hoặc mTLS certificate-bound token. |
| Workload có PKI và cần xác thực client ở tầng TLS? | mTLS client authentication; đánh giá riêng certificate-bound token. |
| Browser SPA không giữ được secret? | Public client + Authorization Code + PKCE; cân nhắc BFF; không nhúng key/secret. |

## 18. Những lỗi triển khai thường gặp

- **Coi PAR và JAR là cùng một cơ chế:** PAR đưa request đến AS; JAR bảo vệ request object bằng JWT. Chúng bổ sung cho nhau.
- **Cho rằng PAR tự ký request:** PAR không tự tạo chữ ký Request Object; dùng JAR khi cần integrity/authenticity của request.
- **Cho rằng JAR loại bỏ front-channel exposure:** nếu Request Object được gửi trong URL, nó vẫn có thể đi qua browser; kết hợp PAR khi phù hợp.
- **Coi JARM là ID token:** JARM bảo vệ authorization response; ID token vẫn có mục đích và validation riêng.
- **Coi RAR là chữ ký quyền:** `authorization_details` mô tả quyền; cần request/response/token validation và API enforcement.
- **Bật DPoP nhưng API không xác minh proof:** token binding không có tác dụng nếu Resource Server chỉ kiểm tra bearer string.
- **Dùng mTLS nhưng phát bearer token thường:** xác thực client tại token endpoint không tự ràng buộc token.
- **Chỉ kiểm tra chữ ký JWT:** bỏ qua issuer, audience, thời hạn, token type, state và transaction binding.
- **Dùng một JWT validator cho mọi extension:** JAR, JARM, ID token, DPoP proof và access token có semantics khác nhau.
- **Fallback khi extension bắt buộc lỗi:** tạo downgrade path mà kẻ tấn công có thể khai thác.
- **Không kiểm thử qua proxy:** certificate, DPoP header hoặc callback parameters có thể bị mất/sửa ở hạ tầng trung gian.
- **Nhúng private key vào SPA:** người dùng có thể trích xuất key; SPA là public client.

## 19. Checklist triển khai

- [ ] Threat model xác định rõ extension cần thiết và giai đoạn nó bảo vệ.
- [ ] Metadata/registration của AS xác nhận endpoint, response mode, thuật toán và client permission.
- [ ] Client type và phương thức client authentication phù hợp; không nhúng secret vào public client.
- [ ] JAR Request Object được ký/mã hóa và xác minh đúng `iss`, `aud`, `exp`, `jti`, client binding.
- [ ] PAR endpoint, `request_uri` và `expires_in` được xử lý đúng; không tái sử dụng URI hết hạn.
- [ ] JARM response được xác minh chữ ký, issuer, audience, thời hạn, state và transaction binding.
- [ ] RFC 9207 issuer được so khớp với AS đã chọn khi profile hỗ trợ/yêu cầu.
- [ ] RAR `authorization_details` được kiểm tra theo schema và grant thực tế; API vẫn enforce quyền.
- [ ] DPoP proof hoặc mTLS certificate binding được Resource Server xác minh, không chỉ token endpoint.
- [ ] PKCE, state, nonce và redirect URI validation vẫn được thực hiện theo flow.
- [ ] Có key rotation, revocation, replay detection, clock policy và log redaction.
- [ ] Extension bắt buộc lỗi thì fail-closed; không downgrade ngầm.
- [ ] Đã kiểm thử từng extension và các tổ hợp thực tế qua browser/proxy/mobile/API.

## 20. Ghi nhớ

Các extension OAuth/OIDC bảo vệ những phần khác nhau của giao dịch. JAR ký/mã hóa authorization request; PAR đẩy request đến Authorization Server để giảm dữ liệu đi qua browser; kết hợp JAR + PAR khi cần cả request integrity và giảm front-channel exposure. JARM bảo vệ authorization response; RFC 9207 giúp xác định issuer của response. RAR mô tả quyền chi tiết theo nghiệp vụ. DPoP và mTLS ràng buộc việc sử dụng access token với khóa/chứng thư tại Resource Server. Trước khi kết hợp, phải xác minh AS, client, Resource Server, metadata, registration, thuật toán, key lifecycle và thư viện đều hỗ trợ. PKCE, state, nonce, redirect URI validation và token validation vẫn là baseline. Không coi extension thay thế nhau, không bật tất cả một cách máy móc và không downgrade sang cơ chế yếu hơn khi extension bắt buộc gặp lỗi.

## Tài liệu chuẩn tham khảo

- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 9101 — *The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR)*.
- RFC 9126 — *OAuth 2.0 Pushed Authorization Requests (PAR)*.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- RFC 9396 — *OAuth 2.0 Rich Authorization Requests (RAR)*.
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Foundation — *JWT Secured Authorization Response Mode for OAuth 2.0 (JARM)*.
- OpenID Connect Core 1.0 — Authorization Request, ID Token và xác minh kết quả xác thực.
