# XSS, CSRF và chiếm quyền client

Trong một hệ thống OAuth 2.0/OpenID Connect (OIDC), trình duyệt, ứng dụng native, backend, authorization server (AS) và resource server (RS) trao đổi nhiều loại dữ liệu có giá trị cao: authorization code, access token, refresh token, ID token, cookie phiên, client credential và khóa ký. XSS, CSRF và chiếm quyền client nhắm vào các ranh giới khác nhau nhưng có thể kết hợp để chiếm phiên, lấy token hoặc thực hiện hành động thay người dùng.

**XSS** xảy ra khi nội dung không tin cậy được thực thi như mã trong origin của ứng dụng. **CSRF** khiến trình duyệt gửi request ngoài ý muốn kèm credential tự động đính kèm, thường là cookie phiên. **Client takeover** là tình huống kẻ tấn công kiểm soát client hoặc credential/điểm tích hợp của client, chẳng hạn redirect URI, secret, private key, mã ứng dụng hoặc thiết bị chạy ứng dụng. Các biện pháp bảo vệ phải phù hợp từng mối đe dọa; PKCE không sửa được XSS, CSP không tự ngăn CSRF, và CORS không thay thế CSRF token.

## 1. Xác định tài sản, tác nhân và ranh giới tin cậy

Trước khi chọn biện pháp bảo vệ, cần xác định thứ gì có giá trị và nơi nó được lưu hoặc xử lý.

| Tài sản | Giá trị đối với kẻ tấn công | Vị trí thường gặp |
|---|---|---|
| Authorization code | Có thể đổi lấy token nếu thiếu ràng buộc phù hợp. | Redirect URI/callback, browser history, log hoặc network trace. |
| Access token | Truy cập API trong audience và scope được cấp. | Bộ nhớ ứng dụng, header request, token cache. |
| Refresh token | Xin access token mới trong thời gian dài hơn. | Backend secret store, secure storage của thiết bị hoặc runtime nếu client quản lý trực tiếp. |
| ID token | Chứa thông tin xác thực và claim danh tính dành cho OIDC client. | OIDC client/session bootstrap. |
| Session cookie | Duy trì phiên người dùng mà trình duyệt tự gửi theo cookie policy. | Cookie jar của browser. |
| Client secret/private key | Mạo danh confidential client hoặc ký assertion/request. | Backend, secret manager, KMS/HSM; có thể bị nhúng nhầm trong bundle/binary. |
| Redirect URI và client registration | Điều khiển nơi authorization response được gửi. | Cấu hình AS và client. |
| Account và quyền nghiệp vụ | Dữ liệu, tiền, hồ sơ và hành động nhạy cảm. | Ứng dụng và resource server. |

Các tác nhân cần xem xét gồm người dùng hợp pháp, website độc hại, kẻ gửi phishing, mã JavaScript bị chèn, browser extension độc hại, thiết bị bị kiểm soát, dependency/build pipeline bị xâm nhập trong chuỗi cung ứng phần mềm (software supply chain) và người có quyền đăng ký hoặc cấu hình OAuth client.

Ranh giới tin cậy quan trọng:

- Browser và nội dung web bên ngoài không được tin như backend.
- JavaScript chạy cùng origin có thể thao tác DOM và thực hiện request như ứng dụng; token có thể đọc được bởi JavaScript không được xem là an toàn trước XSS.
- AS chỉ tin client registration, redirect URI và credential được quản lý theo quy trình đăng ký.
- RS chỉ tin token sau khi xác minh issuer, audience, thời hạn, token type, scope và các ràng buộc cần thiết.
- Backend chỉ tin header danh tính được gateway/proxy đáng tin chuyển tiếp nếu ranh giới mạng bảo đảm client bên ngoài không thể giả mạo.

## 2. XSS: mã không tin cậy chạy trong origin của ứng dụng

Cross-Site Scripting (XSS) xảy ra khi ứng dụng đưa dữ liệu không tin cậy vào HTML, JavaScript, URL hoặc DOM theo cách khiến trình duyệt thực thi nó. Kẻ tấn công có thể chèn mã qua nội dung người dùng, tham số URL, dữ liệu API, template, nội dung Markdown/HTML hoặc dependency bị xâm nhập.

Các dạng thường gặp:

- **Stored XSS:** payload được lưu trong hệ thống, sau đó chạy khi người dùng khác mở trang.
- **Reflected XSS:** payload từ request được phản chiếu vào response và thực thi.
- **DOM-based XSS:** JavaScript phía client đưa dữ liệu không tin cậy vào sink nguy hiểm như `innerHTML`, `document.write`, `eval` hoặc URL thực thi.

Ví dụ không an toàn:

```javascript
// Dữ liệu do người dùng hoặc API trả về không được tin cậy.
const name = new URLSearchParams(location.search).get("name");
document.querySelector("#welcome").innerHTML = `Hello ${name}`;
```

Nếu `name` chứa HTML/JavaScript độc hại, browser có thể thực thi payload trong origin của ứng dụng. Cách an toàn hơn là đưa dữ liệu vào text node:

```javascript
const name = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#welcome").textContent = `Hello ${name}`;
```

Khi cần hiển thị HTML có định dạng, dùng sanitizer đã được kiểm chứng với allowlist phần tử/thuộc tính tối thiểu. Không tự viết bộ lọc bằng regex. Tránh các sink thực thi mã hoặc parse HTML từ dữ liệu không tin cậy.

## 3. XSS ảnh hưởng OAuth/OIDC như thế nào?

XSS có thể chiếm quyền thao tác trong origin của client. Mức độ ảnh hưởng phụ thuộc nơi token được lưu, kiến trúc frontend/backend và quyền của phiên.

| Tình huống | Tác động có thể xảy ra |
|---|---|
| Access token nằm trong `localStorage` hoặc `sessionStorage` | Script XSS có thể đọc và gửi token đến máy chủ của kẻ tấn công. |
| Refresh token có thể truy cập từ JavaScript | Kẻ tấn công có thể duy trì quyền truy cập bằng cách đổi token mới. |
| Token chỉ nằm trong memory | XSS vẫn có thể đọc biến, hook hàm hoặc gọi API trong thời gian payload chạy. |
| Cookie phiên `HttpOnly` | JavaScript không đọc trực tiếp giá trị cookie, nhưng XSS vẫn có thể gửi request cùng origin bằng phiên người dùng và đọc response mà ứng dụng cho phép. |
| BFF giữ token phía server | XSS khó lấy token thô hơn, nhưng vẫn có thể thực hiện hành động qua endpoint BFF nếu trình duyệt đang có phiên. |
| Trang callback OAuth có script bên thứ ba | Script bị xâm nhập có thể quan sát URL, authorization code hoặc dữ liệu trước khi ứng dụng xử lý/xóa URL. |

`HttpOnly` giảm khả năng đánh cắp cookie qua JavaScript nhưng không biến XSS thành vô hại. Payload vẫn có thể thay đổi nội dung trang, đọc dữ liệu hiển thị, thực hiện thao tác thay người dùng và gọi endpoint trong phạm vi quyền của phiên.

PKCE bảo vệ authorization code khỏi bị bên khác đổi nếu họ không có `code_verifier`; nó không ngăn XSS chạy trong client đọc verifier hoặc gọi token endpoint trong chính phiên ứng dụng. `state` và OIDC `nonce` cũng không phải biện pháp chữa XSS.

### Ưu tiên kiến trúc BFF khi phù hợp

Với ứng dụng web, Backend for Frontend (BFF) có thể giữ access token và refresh token ở backend. Browser chỉ giữ cookie phiên được cấu hình an toàn. BFF gọi API phía sau và không trả token thô xuống JavaScript.

Kiến trúc này giảm hậu quả của việc token bị đọc trực tiếp, nhưng vẫn cần CSRF protection vì cookie được browser tự gửi. Nếu XSS xảy ra, script vẫn có thể gọi BFF thay người dùng. Vì vậy BFF phải kết hợp kiểm soát XSS, CSRF, authorization theo từng hành động và giới hạn dữ liệu trả về.

## 4. Phòng vệ XSS theo nhiều lớp

### Xử lý đầu vào và đầu ra theo ngữ cảnh

- Ưu tiên API hiển thị text thay vì HTML (`textContent`, template auto-escaping).
- Encode dữ liệu đúng ngữ cảnh: HTML text, attribute, URL, JavaScript hoặc CSS không dùng chung một cách encode.
- Nếu cần HTML rich text, dùng sanitizer có allowlist và cập nhật thường xuyên.
- Không nối chuỗi dữ liệu không tin cậy vào script, event handler, CSS hoặc URL có scheme thực thi.
- Tránh `eval`, `Function`, `document.write`, `innerHTML` với dữ liệu không tin cậy và các thư viện template tắt auto-escape.

### Content Security Policy (CSP)

CSP giới hạn nguồn script, object và tài nguyên mà browser được phép tải/thực thi. Một chính sách khởi đầu có thể như sau:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; upgrade-insecure-requests
```

Đây là ví dụ cần điều chỉnh theo ứng dụng. Nonce phải ngẫu nhiên và riêng cho mỗi response; không tái sử dụng nonce cố định. Tránh thêm `'unsafe-inline'` hoặc `'unsafe-eval'` nếu không có lý do đã đánh giá. Triển khai CSP ở chế độ report-only trước có thể giúp phát hiện tài nguyên bị chặn trước khi bật enforcement.

CSP là lớp giảm tác động, không thay thế encode/sanitization. Nếu attacker có thể lấy nonce hoặc khai thác script hợp lệ trong allowlist, XSS vẫn có thể xảy ra.

### Trusted Types và giảm bề mặt script

Trusted Types có thể yêu cầu các sink DOM nhạy cảm chỉ nhận dữ liệu qua policy đã định nghĩa, giúp phát hiện hoặc ngăn một số DOM XSS. Kết hợp với dependency tối thiểu, kiểm soát script bên thứ ba, Subresource Integrity (SRI) khi phù hợp, review thay đổi frontend và quét dependency.

Không đưa token hoặc secret vào DOM, data attribute, URL fragment, analytics event hay crash report. Giữ callback OAuth càng tối giản càng tốt: xử lý code/state cần thiết, làm sạch URL và không tải script bên thứ ba trước khi xử lý response.

## 5. CSRF: request ngoài ý muốn dùng credential tự động gửi

Cross-Site Request Forgery (CSRF) xảy ra khi browser gửi request đến ứng dụng kèm credential tự động đính kèm, thường là cookie phiên, trong khi người dùng không chủ ý thực hiện hành động đó. Trang độc hại có thể kích hoạt form POST, navigation hoặc request khác đến ứng dụng đã đăng nhập.

Ví dụ: người dùng đang đăng nhập vào `bank.example`. Một trang khác chứa form gửi POST đến endpoint thay đổi địa chỉ nhận sao kê. Nếu browser gửi cookie phiên và server không có CSRF protection, hành động có thể được thực hiện mà người dùng không biết.

CSRF khác XSS:

| Đặc điểm | XSS | CSRF |
|---|---|---|
| Vị trí mã tấn công | Chạy trong origin ứng dụng bị ảnh hưởng. | Thường được kích hoạt từ origin khác. |
| Quyền chính | Đọc/ghi DOM và thực hiện request trong ngữ cảnh ứng dụng. | Khiến browser gửi request kèm credential tự động. |
| Có thể đọc response? | Thường có thể đọc dữ liệu cùng origin mà script được phép truy cập. | Same-Origin Policy thường ngăn đọc response cross-origin, nhưng request vẫn có thể được gửi. |
| Biện pháp chính | Output encoding, sanitizer, CSP, Trusted Types, giảm script. | CSRF token, SameSite cookie, Origin/Referer validation, kiểm soát method và custom header. |

Không coi CORS là biện pháp chống CSRF. CORS chủ yếu kiểm soát việc JavaScript ở origin khác đọc response hoặc gửi một số loại request; form và navigation vẫn có thể gửi nhiều request gây thay đổi trạng thái. Same-Origin Policy cũng không ngăn mọi request cross-site được gửi đi.

## 6. CSRF trong OAuth/OIDC: login CSRF, callback và phiên ứng dụng

OAuth/OIDC có nhiều điểm cần liên kết request với giao dịch do client khởi tạo:

- **Authorization response callback:** kẻ tấn công có thể cố đưa authorization response/code của một giao dịch khác vào browser nạn nhân. Client dùng `state` ngẫu nhiên, gắn với browser/session và kiểm tra đúng một lần.
- **PKCE:** ràng buộc code với `code_verifier` do client tạo; code bị chặn không thể dễ dàng đổi ở một client khác. PKCE không thay thế việc kiểm tra state/callback theo policy.
- **OIDC nonce:** liên kết ID token với Authentication Request; client so khớp `nonce` trong ID token khi đã gửi nonce.
- **Login CSRF/account confusion:** nếu client không gắn callback với giao dịch đã khởi tạo, kẻ tấn công có thể khiến nạn nhân đăng nhập vào tài khoản do attacker kiểm soát hoặc gắn nhầm danh tính.
- **Endpoint thay đổi trạng thái:** các thao tác như liên kết tài khoản, thay email, đổi mật khẩu, tạo API key hoặc thanh toán cần CSRF protection riêng nếu dựa trên cookie phiên.

`state` cần có entropy cao, thời hạn ngắn, gắn với giao dịch và được tiêu thụ một lần. Không dùng state cố định hoặc state chỉ là URL điều hướng do người dùng nhập. Nếu dùng state để tham chiếu dữ liệu server-side, chỉ lưu một mã ngẫu nhiên và kiểm tra giá trị đích theo allowlist.

PKCE `S256` là lớp bảo vệ bắt buộc cho public clients theo OAuth Security BCP và nên dùng cho các client khác. PKCE không tự chứng minh người dùng chủ động bấm nút logout hoặc thực hiện một hành động nghiệp vụ; endpoint ứng dụng vẫn cần biện pháp chống CSRF thích hợp.

## 7. CSRF protection cho ứng dụng dùng cookie

Khi browser dùng cookie phiên, các thao tác làm thay đổi trạng thái cần có cơ chế chống CSRF. Các biện pháp thường kết hợp:

### Synchronizer token hoặc double-submit token

- Server tạo CSRF token khó đoán gắn với phiên và yêu cầu client gửi token trong form hoặc custom header.
- Server xác minh token khớp với phiên trước khi thực hiện hành động.
- Với double-submit cookie, cookie token và giá trị gửi trong header/body phải được ràng buộc an toàn; cân nhắc signed token hoặc session binding để tránh cookie injection.
- Không đặt CSRF token trong URL hoặc log; token không thay thế xác thực/authorization.

Ví dụ request dùng custom header:

```http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: __Host-session=SESSION_VALUE
Content-Type: application/json
X-CSRF-Token: RANDOM_SESSION_BOUND_TOKEN

{"email":"new@example.com"}
```

### Cookie attributes

Ví dụ cookie phiên:

```http
Set-Cookie: __Host-session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure`: chỉ gửi qua HTTPS.
- `HttpOnly`: JavaScript không đọc trực tiếp cookie.
- `SameSite=Lax` hoặc `Strict`: giảm cookie được gửi trong một số request cross-site; chọn theo luồng đăng nhập và điều hướng thực tế.
- Prefix `__Host-`: yêu cầu `Secure`, `Path=/` và không có `Domain`, giúp giới hạn cookie vào host.

`SameSite` là lớp phòng vệ bổ sung, không phải lúc nào cũng thay thế CSRF token. Luồng OAuth/OIDC có redirect từ OP về RP có thể cần cookie tương quan được gửi trong top-level navigation; chọn `SameSite` phải kiểm thử với response mode và trình duyệt mục tiêu. Không hạ cookie phiên chính xuống `SameSite=None` chỉ để làm callback hoạt động nếu không đánh giá các rủi ro đi kèm.

### Kiểm tra Origin và Referer

Với request thay đổi trạng thái từ browser, server có thể kiểm tra `Origin` và khi cần `Referer` so với origin chính xác của ứng dụng. Từ chối origin không tin cậy và xử lý cẩn thận trường hợp header bị thiếu theo policy. Đây là lớp bổ sung; không thay thế token CSRF khi kiến trúc cần token.

Không dùng GET cho thao tác thay đổi trạng thái như logout, xóa tài khoản, chuyển tiền hoặc liên kết danh tính. Dùng method phù hợp, CSRF token và xác nhận lại cho hành động nhạy cảm.

## 8. Chiếm quyền client và các đường tấn công thường gặp

Client takeover xảy ra khi kẻ tấn công kiểm soát được client, credential hoặc cấu hình làm AS tin nhầm một ứng dụng. Một số con đường phổ biến:

| Điểm yếu | Tác động | Biện pháp giảm thiểu |
|---|---|---|
| Redirect URI quá rộng hoặc có open redirect | Authorization code/response bị chuyển đến endpoint của attacker. | Đăng ký redirect URI chính xác; loại bỏ open redirect; không dùng wildcard rộng. |
| Client secret bị lộ | Attacker mạo danh confidential client tại token endpoint. | Secret manager, quyền tối thiểu, rotation, audit; không nhúng secret vào SPA/mobile. |
| Private key ký assertion bị lộ | Attacker tạo client assertion hoặc Request Object giả. | KMS/HSM, hạn chế quyền ký, key rotation, thu hồi và giám sát. |
| Dependency/build pipeline bị xâm nhập | Mã độc được phát hành hợp lệ trong ứng dụng. | Pin dependency, review, provenance, ký artifact, CI isolation và quản lý quyền pipeline. |
| Thiết bị người dùng bị kiểm soát | Token hoặc phiên có thể bị lấy từ memory/storage hoặc thao tác thay người dùng. | Secure storage, token lifetime ngắn, sender constraint, phát hiện thiết bị và khả năng revoke. |
| Browser extension độc hại | Đọc nội dung trang hoặc thao tác trên phiên tùy quyền extension. | Giảm dữ liệu nhạy cảm trên client, BFF, hướng dẫn quản trị thiết bị và kiểm soát extension trong môi trường doanh nghiệp. |
| Client registration bị chiếm | Attacker thay redirect URI, JWKS hoặc metadata client. | Quy trình thay đổi có phê duyệt, MFA, audit, least privilege và cảnh báo thay đổi. |
| Token bị phát lại | Token bearer bị đánh cắp được dùng ở môi trường khác. | Access token ngắn hạn, DPoP/mTLS khi phù hợp, introspection/revocation và giám sát bất thường. |

### Public client không thể giữ secret dùng chung

SPA, mobile và desktop app phân phối rộng là public client. Người dùng có thể phân tích JavaScript bundle, binary, memory hoặc thiết bị; vì vậy secret dùng chung được nhúng trong app không phải credential bí mật. Dùng Authorization Code + PKCE, redirect URI đã đăng ký và cơ chế lưu token phù hợp. Nếu cần giữ token khỏi JavaScript, cân nhắc BFF.

Confidential client chạy ở backend có thể dùng `client_secret_basic`, `private_key_jwt` hoặc mTLS tùy năng lực vận hành. Secret/private key phải có rotation, thu hồi và audit. Không tái sử dụng một credential cho nhiều client hoặc nhiều môi trường.

## 9. Bảo vệ token, callback và phiên sau sự cố

### Giảm giá trị token bị đánh cắp

- Access token có lifetime ngắn và audience hẹp; chỉ cấp scope cần thiết.
- Refresh token được bảo vệ trong backend/secure storage; public client áp dụng rotation với reuse detection hoặc sender constraint theo profile/policy.
- DPoP hoặc certificate-bound token có thể ràng buộc token với khóa/chứng thư của client.
- Không gửi token qua query string; dùng header hoặc cơ chế được profile quy định.
- Không log token, authorization code, client secret, CSRF token hoặc private key.
- Xóa token khỏi URL callback và lịch sử điều hướng sớm nhất có thể; dùng trang callback tối giản, không tải script bên thứ ba.

### Quản lý phiên và đăng xuất

Logout cục bộ phải vô hiệu hóa session ID phía server, xóa cookie và xóa token lưu tại client theo policy. Nếu cần kết thúc phiên SSO tại OP, dùng RP-Initiated Logout và kiểm tra `id_token_hint`, `post_logout_redirect_uri`, `state`. Nếu cần thu hồi token/grant, gọi revocation endpoint hoặc cơ chế AS hỗ trợ; logout không tự làm mọi access token mất hiệu lực tức thì.

### Khi nghi ngờ XSS hoặc client takeover

1. Cô lập điểm bị ảnh hưởng và dừng phát hành bản build/dependency nghi ngờ.
2. Xác định client, issuer, audience, user session và token có thể bị lộ.
3. Thu hồi client credential hoặc khóa bị lộ; xoay khóa và secret liên quan.
4. Thu hồi refresh token/grant hoặc session theo khả năng AS; vô hiệu hóa local session và yêu cầu đăng nhập lại khi cần.
5. Đánh giá access token đã phát hành còn hiệu lực đến khi nào; dùng introspection/denylist hoặc biện pháp RS phù hợp.
6. Rà soát audit log để xác định token exchange, API call, account linking hoặc thay đổi quyền bất thường.
7. Sửa nguồn XSS/CSRF, triển khai CSP và kiểm soát dependency; chỉ khôi phục sau khi xác minh bản sửa.
8. Thông báo và hỗ trợ người dùng nếu dữ liệu hoặc tài khoản bị ảnh hưởng.

Không chỉ xóa token ở browser rồi coi sự cố đã kết thúc. Cần đánh giá token phía AS, phiên RP, credential client và khả năng truy cập API phía RS.

## 10. Threat modeling theo luồng OAuth/OIDC

Có thể dùng STRIDE (Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege) hoặc phương pháp tương đương để rà soát từng bước trong luồng:

| Giai đoạn | Tài sản/đe dọa | Câu hỏi kiểm tra |
|---|---|---|
| Client registration | Chiếm client, redirect hijack | Ai được đăng ký/sửa redirect URI, JWKS và credential? Có audit/MFA/approval không? |
| Authorization request | CSRF, request tampering, login confusion | `state`, PKCE, nonce, JAR/PAR có được dùng và kiểm tra đúng không? |
| OP login/consent | Phishing, clickjacking, consent confusion | Người dùng có nhận diện đúng client, scope và resource không? |
| Redirect callback | Code interception, open redirect, XSS | URI có so khớp chính xác không? Callback có script bên thứ ba không? State/verifier có được kiểm tra không? |
| Token endpoint | Client impersonation, code replay | Client authentication, PKCE, code one-time use và TLS có đúng không? |
| Token storage | Token theft, device compromise | Token nằm ở đâu, ai đọc được, rotation/revocation thế nào? |
| API request | Replay, confused deputy, privilege escalation | Issuer/audience/scope/sender constraint và resource policy có được kiểm tra không? |
| Logout/revocation | Session fixation, stale session | Local session, OP session, refresh grant và access token có được xử lý riêng không? |

Sơ đồ ranh giới tin cậy:

```mermaid
flowchart LR
    B[Browser / Native Client] -->|Authorization request| OP[OpenID Provider / Authorization Server]
    OP -->|Code / ID token response| B
    B -->|Session cookie hoặc access token| APP[Application / BFF]
    APP -->|Access token| RS[Resource Server]
    OP -->|JWKS / introspection / revocation| RS
    X[Untrusted Web Content / Attacker] -. XSS / CSRF .-> B
    X -. phishing / malicious redirect .-> OP
    X -. stolen token replay .-> RS
```

Với mỗi mũi tên, xác định credential được truyền, transport protection, bên xác minh, replay boundary, log exposure và hành vi khi xác minh thất bại. Không chỉ rà soát endpoint; cần rà soát cả trình duyệt, extension, pipeline, secret manager, gateway và vận hành client registration.

## 11. Kiểm thử bảo mật và tín hiệu giám sát

Các kiểm thử tối thiểu:

- Thử stored/reflected/DOM XSS ở mọi trường dữ liệu hiển thị; xác nhận encode, CSP và Trusted Types theo thiết kế.
- Kiểm tra CSP không cho phép script inline tùy ý; nonce thay đổi theo response và không xuất hiện trong nơi không cần thiết.
- Thử CSRF từ origin khác cho các endpoint thay đổi trạng thái; xác nhận thiếu/sai CSRF token bị từ chối.
- Kiểm tra `SameSite`, `Secure`, `HttpOnly`, `__Host-` và callback OAuth trên các browser mục tiêu.
- Thử callback OAuth replay, state thiếu/sai/replay, code từ giao dịch khác và PKCE verifier sai.
- Kiểm tra redirect URI gần giống, wildcard, open redirect và client registration thay đổi trái phép.
- Xác nhận public client không chứa secret dùng chung; kiểm tra bundle/binary và source map phát hành.
- Kiểm tra token không xuất hiện trong URL, log, trace, analytics, crash report hoặc command history.
- Thử refresh token rotation/reuse detection, DPoP/mTLS binding và token revocation theo policy.
- Thử quy trình ứng phó khi secret/private key, dependency trong software supply chain hoặc client registration bị xâm nhập.

Tín hiệu giám sát hữu ích gồm CSP violation report, lỗi CSRF, callback state mismatch, redirect URI bị từ chối, client authentication failure, refresh token reuse, token từ IP/thiết bị bất thường, thay đổi client registration, key rotation bất ngờ và hành vi API khác thường. Log chỉ nên lưu mã sự kiện, client ID, issuer, request ID và metadata tối thiểu; không lưu bearer token hoặc credential.

## 12. Checklist triển khai

Trước khi đưa ứng dụng OAuth/OIDC vào môi trường thật, hãy xác nhận:

1. Có threat model xác định tài sản, tác nhân, trust boundary và luồng dữ liệu.
2. Mọi dữ liệu không tin cậy được encode theo ngữ cảnh; HTML rich text dùng sanitizer; tránh DOM sink nguy hiểm.
3. CSP có nonce/hash phù hợp, không bật `unsafe-inline`/`unsafe-eval` tùy tiện; cân nhắc Trusted Types và SRI.
4. Token không nằm trong nơi JavaScript không tin cậy có thể đọc nếu có thể tránh; cân nhắc BFF cho web app.
5. Cookie phiên có `Secure`, `HttpOnly`, `SameSite` phù hợp và scope host/path chặt.
6. Endpoint thay đổi trạng thái có CSRF token và/hoặc Origin validation; không dựa riêng vào CORS.
7. Authorization callback kiểm tra state gắn với giao dịch; PKCE `S256` được áp dụng; OIDC nonce được kiểm tra khi sử dụng.
8. Redirect URI chính xác, không có open redirect; client registration được bảo vệ bằng MFA, approval và audit.
9. Public client không chứa client secret dùng chung; confidential credential được lưu và xoay vòng an toàn.
10. Access/refresh token có lifetime, audience, scope và storage phù hợp; có rotation/reuse detection, revocation hoặc sender constraint theo rủi ro.
11. Logout cục bộ, OP SSO logout và token revocation được xử lý riêng.
12. Có kiểm thử XSS, CSRF, login CSRF, callback replay, client takeover và quy trình ứng phó sự cố.

XSS, CSRF và chiếm quyền client có thể cùng dẫn đến việc kẻ tấn công hành động dưới danh nghĩa người dùng hoặc ứng dụng. XSS chiếm khả năng thực thi trong origin; CSRF lợi dụng credential browser tự gửi; client takeover nhắm vào cấu hình, khóa, secret hoặc mã chạy của client. Bảo vệ hiệu quả cần nhiều lớp: giảm khả năng chèn mã, chống request giả mạo, ràng buộc authorization response bằng state/PKCE/nonce, bảo vệ credential và kiểm tra quyền ở resource server. Không một extension OAuth đơn lẻ nào thay thế được toàn bộ các lớp này.
