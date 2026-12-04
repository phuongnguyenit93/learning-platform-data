# Resource Owner Password Credentials và rủi ro chia sẻ mật khẩu

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Chuẩn và hệ cũ**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Resource Owner Password Credentials (ROPC), còn gọi là Password Grant, là grant type lịch sử của OAuth 2.0. Với grant này, người dùng nhập username và password trực tiếp vào ứng dụng client; client gửi thông tin đăng nhập đó đến Token Endpoint để đổi lấy access token. Cách làm khiến client nhìn thấy mật khẩu của người dùng và đặt client vào vị trí có thể thu thập, ghi log, lưu trữ hoặc sử dụng lại credential.

ROPC từng được đưa vào OAuth 2.0 trong RFC 6749 §4.3 cho một số hệ thống có mức tin cậy cao và không thể dùng các grant khác. Tuy nhiên, thực hành bảo mật OAuth hiện đại đã thay đổi. **OAuth 2.0 Security Best Current Practice (RFC 9700) quy định ROPC MUST NOT be used**. ROPC không phù hợp với mô hình xác thực hiện đại, đặc biệt khi cần MFA, passkey, đăng nhập liên kết, consent, step-up authentication hoặc chính sách truy cập thích ứng.

Sau bài học, người học có thể:

- Mô tả ROPC lịch sử và nhận diện request Password Grant.
- Giải thích vì sao client không nên thu thập hoặc chia sẻ mật khẩu người dùng.
- Phân biệt xác thực người dùng với client authentication.
- Giải thích các rủi ro về phishing, credential leakage, MFA, federation và account recovery.
- Hiểu vì sao ROPC không phải OIDC Authentication Flow và không được mặc định trả ID Token.
- Chọn Authorization Code + PKCE, Device Authorization Grant hoặc Client Credentials tùy loại ứng dụng.
- Lập kế hoạch loại bỏ Password Grant khỏi hệ thống legacy.

## ROPC là gì?

Trong Password Grant, Resource Owner cung cấp thông tin đăng nhập trực tiếp cho OAuth client. Client chuyển username/password đến Authorization Server qua Token Endpoint. Nếu xác thực thành công và policy cho phép, Authorization Server cấp access token.

Luồng lịch sử:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Ứng dụng client
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Nhập username và password
    Note over U,C: Client nhìn thấy mật khẩu người dùng
    C->>AS: POST /token với grant_type=password và credentials
    AS->>AS: Xác thực người dùng và kiểm tra policy
    AS-->>C: Access token (có thể có refresh token theo policy cũ)
    C->>API: Gọi API với access token
    API-->>C: Kết quả
```

Khác với Authorization Code Flow, browser không được điều hướng đến trang đăng nhập của Authorization Server để người dùng nhập credential tại đó. Client trực tiếp thu thập mật khẩu. Đây chính là ranh giới tin cậy bị phá vỡ: ứng dụng được cấp quyền truy cập tài nguyên lại nhận cả credential gốc dùng để đăng nhập vào hệ thống danh tính.

### Request Password Grant lịch sử

Ví dụ minh họa theo RFC 6749:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=password&username=alice&password=<user-password>&scope=profile%20records.read
```

Client authentication ở header chỉ áp dụng nếu client là confidential và đã đăng ký phương thức tương ứng. Public client có thể gửi `client_id` theo yêu cầu của server, nhưng `client_id` không phải bí mật và không chứng minh client đang nắm một credential an toàn.

Ví dụ trên chỉ nhằm nhận diện một giao thức legacy. Không triển khai Password Grant mới và không dùng ví dụ này làm mẫu đăng nhập cho ứng dụng hiện đại.

### Response lịch sử

Một response thành công có thể trông như sau:

```json
{
  "access_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "profile records.read"
}
```

Refresh token có thể được cấp tùy chính sách và triển khai lịch sử, nhưng không được bảo đảm. Password Grant không định nghĩa OIDC ID Token. Nếu một nhà cung cấp bổ sung ID Token cho luồng riêng của họ, đó là hành vi mở rộng theo provider; không được coi là OIDC Authentication Flow chuẩn.

## Vì sao ROPC không còn phù hợp?

### Client phải nhìn thấy mật khẩu người dùng

Ứng dụng client có thể bị xâm nhập, phân tích, debug hoặc thay thế. Khi client nhận mật khẩu, credential có thể bị lộ qua:

- Log ứng dụng, HTTP body logging, crash report, analytics hoặc telemetry.
- Bộ nhớ tiến trình, debug trace, clipboard, autofill hoặc crash dump.
- Mã độc, thư viện bên thứ ba hoặc script chạy trong cùng ứng dụng.
- Backend trung gian, reverse proxy, gateway hoặc hệ thống hỗ trợ khách hàng.
- Lưu trữ không an toàn trên thiết bị, file cấu hình hoặc database.

TLS bảo vệ dữ liệu trên đường truyền, nhưng không ngăn chính client, middleware hoặc hệ thống logging mà client kiểm soát nhìn thấy mật khẩu. Xóa mật khẩu sau khi đổi token cũng không thể bảo đảm rằng credential chưa bị sao chép hoặc ghi lại trước đó.

### Làm suy yếu ranh giới tin cậy và tạo điều kiện phishing

Người dùng được huấn luyện nhập mật khẩu tài khoản của mình vào nhiều ứng dụng khác nhau thay vì chỉ nhập tại trang đăng nhập của nhà cung cấp danh tính. Một ứng dụng giả mạo có thể tạo giao diện đăng nhập giống thật để lấy credential.

Khi mật khẩu bị lộ, kẻ tấn công có thể thử dùng nó trực tiếp với OP, email, VPN hoặc các hệ thống khác nếu người dùng tái sử dụng mật khẩu. Token có phạm vi hẹp vẫn không loại bỏ nguy cơ credential gốc bị đánh cắp.

### Không hỗ trợ tốt xác thực nhiều bước và phương thức hiện đại

ROPC yêu cầu client thu thập credential và gửi thẳng đến Token Endpoint. Mô hình này không cung cấp trải nghiệm tương tác chuẩn để OP tự điều phối nhiều bước như:

- Multi-Factor Authentication (MFA) với challenge hoặc phê duyệt trên thiết bị.
- Passkey/WebAuthn và xác thực không mật khẩu.
- Chọn tài khoản, đăng nhập liên kết hoặc chuyển đến nhà cung cấp danh tính bên ngoài.
- Consent có nội dung rõ ràng theo từng resource/scope.
- Step-up authentication theo rủi ro, mức assurance hoặc giao dịch.
- Password reset, account recovery, CAPTCHA và các bước chống credential stuffing.

Một số hệ thống có thể thêm cơ chế riêng vào Password Grant, nhưng các mở rộng này không sửa được vấn đề cốt lõi: client vẫn nhận mật khẩu và trở thành một phần của đường xác thực người dùng.

### Bỏ qua khả năng kiểm soát tập trung của Authorization Server

Khi người dùng nhập mật khẩu trong client, Authorization Server không còn kiểm soát đầy đủ giao diện, nguồn gốc trang đăng nhập và cách client xử lý credential. OP khó áp dụng nhất quán chính sách tương tác, điều kiện thiết bị, đăng nhập liên kết, consent và step-up.

Điều này cũng làm việc thay đổi phương thức xác thực khó khăn hơn. Ví dụ, OP muốn chuyển từ mật khẩu sang passkey phải phối hợp với mọi client đang thu thập password, thay vì thay đổi tại một điểm đăng nhập tập trung.

### Tăng rủi ro credential stuffing và password reuse

Nếu một ứng dụng bị xâm nhập và lưu trữ mật khẩu, dữ liệu bị lộ có thể được thử lại trên các dịch vụ khác. Nếu ứng dụng không xử lý lockout/rate limiting thống nhất, attacker có thể thử nhiều tài khoản hoặc tận dụng client để thực hiện credential stuffing.

Rate limit tại Token Endpoint không giải quyết hoàn toàn vấn đề vì credential đã đi qua client và có thể bị tấn công trước khi request đến OP.

## ROPC khác gì Client Authentication?

Hai loại thông tin xác thực này đại diện cho hai principal khác nhau:

| Cơ chế | Credential đại diện cho ai? | Mục đích |
|---|---|---|
| User authentication | End-User | Xác minh người đang đăng nhập là ai. |
| Client authentication | OAuth client | Xác minh ứng dụng confidential client đang gọi Token Endpoint là client nào. |
| ROPC | Client thu thập credential của End-User | Gửi username/password người dùng đến Token Endpoint để đổi token. |
| Client Credentials Grant | Client/service principal | Cấp token cho chính workload, không có người dùng tham gia grant. |

Một confidential client có thể xác thực bằng client secret hoặc private key trong khi vẫn gửi password của người dùng theo ROPC. Client authentication thành công không làm cho việc chia sẻ mật khẩu trở nên an toàn.

Không thay password của người dùng bằng client secret rồi gọi đó là đăng nhập người dùng. Client secret xác minh ứng dụng, không xác minh End-User.

## ROPC không phải OIDC Authentication Flow

OAuth 2.0 tập trung vào ủy quyền truy cập tài nguyên. OpenID Connect bổ sung một lớp xác thực người dùng chuẩn hóa trên OAuth 2.0, với các flow và ID Token được định nghĩa rõ.

ROPC của OAuth 2.0 không phải OIDC Authentication Flow. Vì vậy:

- Không giả định Password Grant sẽ trả ID Token.
- Không dùng access token như bằng chứng thay thế ID Token để đăng nhập RP.
- Không tự suy ra `auth_time`, `nonce`, `acr` hoặc `amr` từ response Password Grant.
- Không xem việc API trả `sub` trong access token là đủ để hoàn tất OIDC login.

Khi cần đăng nhập người dùng bằng OIDC, dùng Authorization Code Flow và xác minh ID Token theo OIDC Core. Với ứng dụng browser/native, kết hợp PKCE và dùng browser/system user-agent phù hợp.

## Các lựa chọn thay thế hiện đại

Thay thế ROPC bằng flow phù hợp với loại client và tương tác người dùng:

| Trường hợp | Phương án phù hợp | Vì sao |
|---|---|---|
| Web application có backend | OIDC Authorization Code Flow | Người dùng đăng nhập tại OP; backend đổi code qua back-channel. |
| SPA/browser application | Authorization Code + PKCE; cân nhắc BFF | Browser không phải giữ client secret; OP quản lý giao diện đăng nhập. |
| Mobile/native application | Authorization Code + PKCE qua system browser | Ứng dụng không thu thập password; hỗ trợ SSO và MFA của OP. |
| CLI hoặc thiết bị hạn chế nhập liệu | Device Authorization Grant (RFC 8628) | Thiết bị hiển thị mã; người dùng xác thực trên browser/thiết bị khác. |
| Service-to-service không có End-User | Client Credentials hoặc workload identity | Xác thực workload bằng danh tính riêng, không dùng mật khẩu nhân viên. |
| Service cần gọi API thay mặt người dùng | Authorization Code/delegated token; Token Exchange khi cần downstream audience | Giữ ngữ cảnh người dùng và actor theo policy. |

### Authorization Code Flow với PKCE

Đây là lựa chọn phổ biến để thay ROPC cho ứng dụng tương tác với người dùng:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Browser/App client
    participant OP as OpenID Provider / Authorization Server
    participant API as Resource Server
    U->>C: Chọn đăng nhập
    C->>C: Tạo state, nonce, code_verifier
    C->>OP: Redirect /authorize với code_challenge
    OP->>U: Hiển thị trang đăng nhập/MFA/passkey/consent
    U->>OP: Xác thực trực tiếp tại OP
    OP-->>C: Redirect callback với authorization code
    C->>OP: POST /token với code + code_verifier
    OP-->>C: Access token + ID Token (OIDC)
    C->>C: Kiểm tra state, nonce và xác minh ID Token
    C->>API: Gọi API bằng access token
    API-->>C: Kết quả
```

Điểm quan trọng là client không nhận mật khẩu. OP kiểm soát trang đăng nhập và có thể áp dụng MFA, passkey, federation, consent hoặc step-up theo policy. Authorization code có thời hạn ngắn, dùng một lần và được ràng buộc với PKCE verifier.

Các bảo vệ chính:

- Dùng `code_challenge_method=S256`; không tự tạo PKCE yếu hoặc tái sử dụng verifier.
- Tạo và kiểm tra `state` để ràng buộc callback với transaction, chống CSRF.
- Với OIDC, tạo và xác minh `nonce` trong ID Token.
- Đăng ký redirect URI chính xác, tránh open redirect.
- Dùng issuer đã tin cậy và xác minh `iss`, `aud`, chữ ký, thời hạn cùng các claim bắt buộc.
- Không ghi authorization code, verifier, access token hoặc ID Token vào log.

### Device Authorization Grant cho CLI và thiết bị hạn chế

Thiết bị không có browser tốt hoặc khó nhập liệu có thể dùng Device Authorization Grant. Client yêu cầu device code và user code; hiển thị verification URI cùng mã cho người dùng. Người dùng mở browser trên thiết bị khác, đăng nhập tại OP và xác nhận yêu cầu. Thiết bị poll Token Endpoint theo interval được chỉ định để nhận token khi authorization hoàn tất.

Mô hình này vẫn để OP thu thập mật khẩu và thực hiện MFA/consent. CLI hoặc thiết bị không cần biết mật khẩu người dùng.

### Client Credentials cho workload

Nếu tác vụ không đại diện cho người dùng, dùng danh tính workload/service account. Client xác thực bằng phương thức được đăng ký, ví dụ `private_key_jwt`, mTLS hoặc credential được quản lý an toàn, rồi xin access token theo scope/resource tối thiểu.

Không dùng username/password của nhân viên cho cron job, worker hoặc service-to-service. Không giả mạo `sub` của người dùng trong Client Credentials để tạo cảm giác request được ủy quyền bởi End-User.

## Kế hoạch loại bỏ ROPC trong hệ thống legacy

Một hệ thống cũ có thể có nhiều ứng dụng đã tích hợp Password Grant. Việc loại bỏ cần có inventory, phân loại client và kế hoạch chuyển đổi để không vô tình duy trì đường xác thực nguy hiểm.

### 1. Lập inventory

Xác định tất cả client đang gửi `grant_type=password`:

- Client ID, owner, loại ứng dụng và môi trường.
- Số lượng request, người dùng và resource/scope đang dùng.
- Có lưu mật khẩu hay không; mật khẩu đi qua proxy, log hoặc hệ thống hỗ trợ nào.
- Có dùng MFA, federation, refresh token hoặc password reset riêng không.
- Hệ thống downstream nào phụ thuộc token được cấp từ ROPC.

Không đọc hoặc xuất mật khẩu thật để lập inventory. Dùng log đã redaction, client registration và telemetry an toàn.

### 2. Phân loại client và chọn flow thay thế

| Client legacy | Hướng chuyển đổi |
|---|---|
| Web app có backend | Authorization Code Flow; backend giữ client credential và xử lý callback. |
| SPA | Authorization Code + PKCE hoặc BFF; không nhúng secret. |
| Mobile app | Authorization Code + PKCE qua system browser. |
| CLI/terminal không thuận tiện đăng nhập trực tiếp | Device Authorization Grant. |
| Background service | Client Credentials/workload identity nếu không có user context; delegated flow/Token Exchange nếu cần đại diện người dùng. |
| Ứng dụng chỉ cần xác thực người dùng | OIDC Authorization Code Flow và ID Token validation. |

### 3. Chuyển giao diện đăng nhập về OP

Loại bỏ form username/password do client tự quản lý. Thay bằng redirect đến OP/Authorization Endpoint. OP sẽ xử lý mật khẩu, passkey, MFA, federation, consent và account recovery.

Nếu cần giữ trải nghiệm thương hiệu, có thể tùy biến giao diện tại OP theo khả năng provider; không sao chép trang đăng nhập OP vào client rồi gửi credential qua API riêng.

### 4. Chuyển token và session handling

Client cần xử lý authorization code, PKCE, state, nonce, callback và token lifecycle. Nếu dùng BFF, token có thể được giữ ở backend và browser chỉ giữ cookie phiên `HttpOnly`, `Secure`, `SameSite` phù hợp cùng CSRF protection.

Nếu client là SPA/mobile public client, không thêm client secret tĩnh vào bundle hoặc binary. Thiết kế storage, refresh token rotation/sender-constraining và logout theo hướng dẫn bảo mật của platform/provider.

### 5. Chuyển đổi theo nhóm và quan sát

- Thử nghiệm với một nhóm client nhỏ, có owner và rollback plan rõ ràng.
- Kiểm tra MFA, passkey, federation, consent, session renewal, logout và account recovery.
- Đo lỗi authorization callback, token exchange, login completion và API authorization.
- Không ghi password, authorization code, verifier hoặc token vào telemetry.
- Thông báo thời điểm ngừng Password Grant và hướng dẫn người dùng nếu cần đăng nhập lại.

### 6. Vô hiệu hóa Password Grant

Khi client đã chuyển đổi:

1. Ngừng cho client mới đăng ký Password Grant.
2. Từ chối `grant_type=password` đối với các client đã chuyển đổi.
3. Theo dõi request còn sót lại và liên hệ owner của client chưa chuyển.
4. Thu hồi refresh token/session legacy theo policy và thông báo người dùng nếu cần.
5. Tắt hẳn Password Grant tại Authorization Server khi không còn client hợp lệ phụ thuộc.
6. Xác minh token endpoint từ chối ROPC và không có đường thay thế nào tiếp tục thu thập mật khẩu.

Không giữ ROPC như một fallback im lặng khi Authorization Code Flow lỗi. Nếu client không thể chuyển đổi ngay, cần có kế hoạch loại bỏ có thời hạn và biện pháp cô lập rủi ro được người chịu trách nhiệm phê duyệt; điều đó không biến ROPC thành phương án phù hợp theo RFC 9700.

## Kiểm soát tạm thời khi đang di trú

Mục tiêu là giảm nguy cơ trong thời gian ngắn trước khi tắt ROPC, không phải hợp thức hóa việc tiếp tục dùng nó.

- Xác định chính xác client được phép gọi; không mở endpoint password cho client tùy ý.
- Giới hạn mạng và môi trường gọi Token Endpoint; dùng TLS bắt buộc.
- Redact password khỏi access log, application log, trace, APM, crash report và support tooling.
- Không lưu password trong database, cache, analytics hoặc thiết bị; không đưa vào URL/query string.
- Giới hạn tốc độ, phát hiện credential stuffing và giám sát bất thường theo tài khoản/client/IP.
- Thu hồi/đổi mật khẩu nếu có bằng chứng credential bị lộ; không chỉ rotate client secret.
- Giới hạn scope, audience và access token lifetime theo rủi ro; không cấp refresh token dài hạn một cách mặc định.
- Đặt ngày kết thúc và owner cho từng client còn phụ thuộc ROPC.

Những biện pháp này chỉ giảm một phần tác động. Chúng không giải quyết việc client vẫn nhận mật khẩu và không thay thế yêu cầu ngừng ROPC.

## Các hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| Dùng HTTPS là ROPC an toàn | TLS chỉ bảo vệ kênh; client vẫn nhìn thấy password và có thể ghi/lộ nó. |
| Client là ứng dụng nội bộ nên có thể giữ mật khẩu | Ứng dụng nội bộ vẫn có log, thư viện, admin, malware và rủi ro supply chain. RFC 9700 không cho phép dùng ROPC như lựa chọn mới. |
| Client authentication mạnh làm password grant an toàn | Client auth xác minh ứng dụng; nó không loại bỏ việc client nhận credential người dùng. |
| Password Grant luôn trả ID Token | ROPC là OAuth grant lịch sử; không phải OIDC Authentication Flow chuẩn. |
| Có MFA riêng trong app là tương đương OIDC MFA | Client tự xây MFA không tạo ra một giao thức tương tác/assurance chuẩn với OP và các RP khác. |
| Chỉ cần xóa password sau khi nhận token | Credential có thể đã bị log, sao chép hoặc đọc khỏi memory trước khi xóa. |
| Có thể dùng Client Credentials thay ROPC cho mọi trường hợp | Client Credentials đại diện cho service/client, không đại diện cho End-User. |
| ROPC chỉ nguy hiểm với public client | Confidential client cũng nhận mật khẩu người dùng; rủi ro kiến trúc vẫn tồn tại. |
| Giữ ROPC làm fallback khi SSO lỗi | Fallback tiếp tục huấn luyện người dùng chia sẻ password và tạo đường bypass policy. |

## Ví dụ tổng hợp

Một ứng dụng quản lý hồ sơ cũ có màn hình username/password riêng. Backend gửi credential đến Token Endpoint bằng `grant_type=password`, nhận access token rồi gọi Records API.

1. Nhóm bảo mật xác định client `legacy-records-ui` còn sử dụng Password Grant và tìm owner của ứng dụng.
2. Nhóm xác nhận client đang thu thập password, có middleware ghi request body trong môi trường staging và không hỗ trợ passkey/MFA tương tác của OP.
3. Ứng dụng được chuyển sang OIDC Authorization Code Flow. Browser redirect đến OP; OP xử lý login, MFA và consent.
4. Client tạo `state`, `nonce`, PKCE verifier/challenge; callback kiểm tra state, đổi code bằng verifier và xác minh ID Token.
5. Backend/BFF giữ access token theo thiết kế; browser không nhận client secret. Records API nhận access token có audience đúng và scope tối thiểu.
6. Nhóm triển khai theo cohort, theo dõi lỗi callback và hỗ trợ người dùng thiết lập passkey/MFA.
7. Khi client đã chuyển đổi, Authorization Server từ chối `grant_type=password`, thu hồi refresh token legacy theo policy và kiểm tra log để xác nhận không còn request ROPC.

Nếu ứng dụng cần chạy một tác vụ nền không gắn với người dùng, nhóm tạo service principal riêng và dùng Client Credentials/workload identity. Không giữ mật khẩu nhân viên trong job chỉ để tránh triển khai luồng service identity.

## Nguyên tắc ghi nhớ

- ROPC/Password Grant là grant lịch sử trong RFC 6749 §4.3; RFC 9700 quy định không được sử dụng.
- ROPC khiến client nhìn thấy mật khẩu người dùng; TLS, client authentication hoặc xóa password sau request không khắc phục được rủi ro cốt lõi.
- Client authentication xác minh ứng dụng; user authentication xác minh End-User. Hai loại credential không thay thế nhau.
- ROPC không phải OIDC Authentication Flow và không bảo đảm phát hành ID Token.
- Dùng Authorization Code + PKCE cho ứng dụng người dùng; dùng Device Authorization Grant cho thiết bị/CLI hạn chế; dùng Client Credentials/workload identity cho service-to-service không có user.
- Khi cần downstream API thay mặt người dùng, giữ delegation context và dùng Token Exchange nếu policy/Authorization Server hỗ trợ.
- Di trú phải inventory client, chuyển giao login về OP, xử lý token/session mới, theo dõi theo cohort và tắt Password Grant.
- Biện pháp giảm thiểu trong giai đoạn chuyển đổi không thay thế việc loại bỏ ROPC; không giữ nó làm fallback vô thời hạn.

## Tài liệu tham khảo

- [RFC 6749 §4.3 — Resource Owner Password Credentials Grant](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.3)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html)
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628.html)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
