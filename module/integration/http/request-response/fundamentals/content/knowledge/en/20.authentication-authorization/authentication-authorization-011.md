# Tránh đưa thông tin xác thực vào URL, log và phản hồi lỗi

Một API hoạt động đúng về chức năng vẫn có thể bị lộ thông tin xác thực chỉ vì cách xây URL, ghi log hoặc trả lỗi. Ví dụ:

```http
GET /v1/orders/812?access_token=<SECRET_ACCESS_TOKEN> HTTP/1.1
Host: api.example.test
Accept: application/json

```

Nếu server chấp nhận cách gọi này, URL có thể xuất hiện trong **browser history, access log, proxy log, APM trace, hệ thống phân tích, ảnh chụp màn hình hoặc đường dẫn được chia sẻ**. Dù request đi qua HTTPS, bí mật vẫn có thể bị lưu ở những nơi khác ngoài kết nối mạng.

Một lỗi khác là server ghi lại toàn bộ request khi xác thực thất bại:

```text
2026-11-29T10:00:00Z WARN failed auth:
GET /v1/orders/812?api_key=<SECRET_KEY>
Authorization: Bearer <SECRET_ACCESS_TOKEN>
Cookie: __Host-session=<SECRET_SESSION_ID>
```

Hoặc trả phản hồi chứa token nguyên văn:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json

{
  "title": "Unauthorized",
  "detail": "Token <SECRET_ACCESS_TOKEN> hết hạn",
  "status": 401
}
```

**Cả ba trường hợp đều không an toàn.** Một người có quyền xem URL, log hoặc body lỗi có thể không phải là người được phép dùng credential ấy. Những giá trị như API key, Bearer token, session ID, refresh token, mật khẩu hoặc mã cấp quyền OAuth phải được coi là dữ liệu nhạy cảm có thể cấp quyền truy cập.

Bài **“Tránh đưa thông tin xác thực vào URL, log và phản hồi lỗi”** thuộc chương **Xác thực và phân quyền** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo phạm vi module, bài bám vào **hành trình HTTP request–response qua URL, method, status, headers, body, phiên bản giao thức và kết nối**, đồng thời giải thích ảnh hưởng của cache, redirect, content negotiation, gateway và lỗi truyền tải đến việc bảo vệ credential.

Mọi hostname `example.test`, ID, token, key và mật khẩu trong bài đều chỉ là **placeholder giả định**; không dùng credential thật trong ví dụ hoặc ảnh chụp màn hình.

> **Nguyên tắc trung tâm:** **Không đưa bí mật vào URL**, trừ khi giao thức/contract buộc phải sử dụng một giá trị tạm thời với các biện pháp bảo vệ cụ thể; **không ghi bí mật vào log hoặc trace**; **không phản chiếu bí mật trở lại thông báo lỗi**. Chuyển secret sang header/body giúp tránh một số kênh rò rỉ của URL nhưng **không tự động làm secret an toàn** nếu headers/body vẫn bị ghi log hoặc chuyển sai đích.

## 1. Đâu là “thông tin xác thực” cần bảo vệ?

Trong HTTP, thông tin xác thực (*credentials*) là các giá trị mà một bên chấp nhận để nhận diện, cấp quyền hoặc liên kết phiên. Không phải giá trị nào cũng giống nhau, nhưng nhiều giá trị **có thể bị tái sử dụng** nếu rơi vào tay người khác.

| Loại dữ liệu | Ví dụ hình thức | Mức độ cần bảo vệ / nguy cơ |
|---|---|---|
| **Bearer access token** | `Authorization: Bearer <TOKEN>` | Bên nắm giữ có thể replay trong phạm vi token nếu chưa có sender constraint |
| **Refresh token** | Giá trị trao đổi tại OAuth token endpoint | Có thể xin access token mới; thường có vòng đời/quyền đặc biệt |
| **API key** | `X-API-Key: <KEY>` theo API contract | Có thể đại diện project/service và quota/quyền được cấp |
| **Session ID / session cookie** | `Cookie: __Host-session=<SID>` | Có thể chiếm phiên nếu session còn hiệu lực |
| **Mật khẩu / Basic credentials** | `Authorization: Basic <BASE64>` | Base64 là encoding, **không mã hóa** mật khẩu |
| **Proxy credentials** | `Proxy-Authorization: Basic <...>` | Có thể cho phép sử dụng forward proxy |
| **OAuth authorization code** | `/callback?code=<CODE>` | Giá trị tạm thời để đổi token, cần bảo vệ và ràng buộc transaction |
| **One-time reset / verification token** | `/reset?token=<RESET_TOKEN>` | Có thể cho phép đổi mật khẩu/xác nhận thao tác |
| **Signed / pre-signed URL** | `...?X-Signature=<SIGNATURE>` | URL có thể là **bearer capability** cho một tài nguyên trong thời gian/phạm vi nhất định |
| **Mã OTP, recovery code, mTLS private key** | Giá trị hoặc tệp bí mật | Không bao giờ được phơi bày trong logs/error responses |
| **CSRF token** | Field/header được kiểm tra theo phiên | Không nên tùy tiện ghi lộ; không thay thế authentication |

### 1.1. “Token đã ký” không có nghĩa nội dung bí mật

Một JWT dùng JWS Compact Serialization thường gồm:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Payload có thể **đọc được** sau khi Base64URL decode dù signature hợp lệ; chữ ký giúp kiểm tra tính toàn vẹn/xuất xứ theo mô hình tin cậy, **không mã hóa payload**. Vì vậy:

- Không đưa password, API key hay thông tin riêng không cần thiết vào JWT claims.
- Không giả định một JWT đã ký được phép ghi log nguyên văn.
- Không tin dữ liệu từ JWT chỉ vì decode được; verifier vẫn cần signature, issuer, audience, time, token type/purpose và authorization policy.

### 1.2. Hash của secret có thể vẫn là dữ liệu nhạy cảm

Thay secret bằng `SHA256(secret)` không phải lúc nào cũng an toàn. Với **token entropy thấp**, hash có thể bị dò qua từ điển; với một fingerprint ổn định, logs có thể liên kết hành vi của cùng principal lâu dài. Khi cần correlation, ưu tiên **request ID ngẫu nhiên**, key ID an toàn do server cấp hoặc **HMAC fingerprint** với khóa riêng được quản lý, giới hạn truy cập và retention.

Không coi việc che vài ký tự cuối là đủ: `Bearer abc...xyz` có thể vẫn tiết lộ cấu trúc, account identifier hoặc làm lộ token qua một kênh khác. **Tốt nhất là không ghi giá trị credential**.

### 1.3. Những trường không được xem là bằng chứng quyền

User ID, email hoặc tenant ID trong URL **không phải credential** tự nó, nhưng vẫn có thể là **dữ liệu cá nhân/nhạy cảm**. Một request:

```http
GET /v1/users/123/orders HTTP/1.1
Authorization: Bearer <ACCESS_TOKEN>

```

vẫn cần kiểm tra owner/tenant/permissions, không chỉ vì `123` xuất hiện trong đường dẫn. Khi log route, ưu tiên template `/v1/users/{userId}/orders` hơn là URL chứa ID cụ thể nếu có nguy cơ phơi bày thông tin.

## 2. Mổ xẻ URL: những vị trí có thể làm lộ secret

Một URI/URL có thể có:

```text
https://user:password@api.example.test:443/v1/orders/812?token=<TOKEN>#section
\____/ \____________/ \______________/\__/ \____________/\___________/\_____/
scheme    userinfo      host           port      path         query      fragment
```

Đây là **hình minh họa rủi ro**, không phải URL nên sử dụng.

### 2.1. Query string: lỗi thường gặp nhất

**Không nên:**

```http
GET /v1/orders/812?api_key=<SECRET_API_KEY>&access_token=<TOKEN> HTTP/1.1
Host: api.example.test

```

Query có thể được lưu cùng URI trong access logs, browser history, analytics và cache keys. Việc request dùng HTTPS **không xóa** những bản sao ở client/proxy/server.

**Nên dùng theo API contract:**

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Với API key custom header, có thể là:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
X-API-Key: <SECRET_API_KEY>

```

**Không có chuẩn chung bắt buộc mọi API key phải dùng `X-API-Key`**; header thực tế phụ thuộc API contract. Điều quan trọng là **không tự đưa secret vào URL** vì tiện gõ.

### 2.2. Path segment cũng là URL

Một lối tắt khác:

```http
GET /v1/session/<SECRET_SESSION_ID>/profile HTTP/1.1
Host: api.example.test

```

Path cũng xuất hiện trong route/access logs, metrics, tracing, browser history và link previews. Đổi từ query sang path **không làm bí mật an toàn**.

Với thông tin thường như `orderId`, path có thể là resource identifier hợp lệ nhưng vẫn phải xét privacy và authorization. Với **session ID, password, refresh token, API key**, không đưa vào path.

### 2.3. Userinfo trong URL đặc biệt dễ bị lộ

**Không nên:**

```text
https://alice:<PASSWORD>@api.example.test/v1/orders/812
```

Userinfo có thể bị lưu trong browser history, shell history, process arguments, logs, lỗi HTTP client hoặc bị làm lộ khi URL được chia sẻ. Một số clients loại bỏ/giới hạn userinfo hoặc chuyển thành Basic header; **đừng phụ thuộc vào việc thư viện có che nó trong một ngữ cảnh**.

Nếu API sử dụng Basic authentication theo contract, dùng HTTP authentication mechanism được hỗ trợ **qua TLS được xác minh**, kết hợp secret management và log redaction; không hard-code password vào URL.

### 2.4. Fragment không tự được gửi trong HTTP request nhưng vẫn có rủi ro

```text
https://app.example.test/callback#access_token=<TOKEN>
```

Thông thường **URI fragment không nằm trong request-target HTTP gửi tới server**, nên origin access log của request HTTP ban đầu không nhận fragment như query. Tuy nhiên fragment:

- Nằm trong **browser address bar/history**.
- Có thể được **JavaScript của trang** đọc qua `location.hash`.
- Có thể bị lộ qua XSS, extension, screenshots, analytics hoặc code frontend gửi nó đi.
- Có thể xuất hiện trong đường dẫn được copy/chia sẻ.

Vì vậy **“đưa token vào #fragment để tránh server log” không phải một giải pháp tổng quát**. Các luồng OAuth/OIDC hiện đại cho browser thường ưu tiên **Authorization Code + PKCE** theo security profile hiện hành thay vì tự thiết kế token trong fragment.

### 2.5. URL trong QR code, email, thông báo và ảnh chụp

Một đường dẫn chứa reset token hoặc signed URL có thể bị lộ ngay cả khi không có request HTTP:

- QR code in công khai.
- Email được chuyển tiếp hoặc hộp thư bị xâm nhập.
- Screenshot của trình duyệt.
- Copy/paste link vào chat, ticket hỗ trợ hay công cụ phân tích.
- Link preview bot tự truy cập URL.
- Dữ liệu clipboard và trình quản lý bookmark/history.

**Đổi POST thành GET hay ngược lại không giải quyết được rò rỉ do URL đã được phân phối**; phải thiết kế lại cách cấp giá trị, phạm vi sử dụng và vòng đời token.

### 2.6. Query không phải dữ liệu bí mật nhưng vẫn cần giới hạn

Query phù hợp cho **filters, pagination, search keywords không nhạy cảm**:

```http
GET /v1/orders?status=PAID&page=2&size=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Tuy nhiên search terms có thể chứa thông tin sức khỏe, tài chính hoặc cá nhân, nên **không mặc định toàn bộ query được phép log nguyên văn**. Dù không phải authentication secret, dữ liệu query vẫn cần privacy policy và retention phù hợp.

## 3. Tại sao URL bị rò rỉ dù dùng HTTPS?

**HTTPS/TLS** bảo vệ nội dung request và response trên **chặng kết nối đã mã hóa và xác minh đúng**. Nó không bảo đảm mọi thành phần sau khi giải mã tại endpoint đều không ghi lại URI.

### 3.1. Những nơi URL thường xuất hiện

```mermaid
flowchart TD
    A["Browser / Mobile / CLI"] --> B["History, address bar, clipboard, crash reports"]
    A --> C["HTTP request URL"]
    C --> D["Forward proxy / VPN / egress"]
    D --> E["CDN / WAF / API Gateway"]
    E --> F["Origin application"]
    F --> G["Service / Data store"]
    E --> H["Access logs / APM / tracing / analytics"]
    F --> I["Application logs / exception / metrics"]
    B --> J["Screenshots / tickets / link sharing"]
    H --> K["Log storage / SIEM / exports"]
    I --> K
```

Không phải mỗi thành phần đều thấy **toàn bộ URL** trong mọi cấu hình. Ví dụ forward proxy **chỉ chuyển CONNECT HTTPS tunnel** thường chỉ thấy destination hostname/port ở CONNECT, không mặc định thấy path/query bên trong TLS tới origin; nếu có TLS interception thì khả năng quan sát khác. Nhưng **CDN/reverse proxy/origin nơi TLS kết thúc** thường có thể thấy request-target đã giải mã.

### 3.2. Access logs thường ghi request target

Một dòng access log giả định:

```text
2026-11-29T10:00:00Z 203.0.113.17 "GET /v1/orders/812?api_key=<SECRET> HTTP/1.1" 200 821
```

Log template kiểu “request line” hoặc “full URL” có thể lưu query nguyên văn, khiến credential được sao chép vào log storage, backups, SIEM, dashboards và support exports.

**Giải pháp ưu tiên:** không truyền secret bằng URL từ đầu. Bổ sung **allowlist log fields** và redaction ở gateway/app để phòng khi client cũ hoặc attacker vẫn gửi query nhạy cảm.

### 3.3. Browser history, bookmarks và link sharing

Browser có thể lưu URL khi navigation, tạo history, bookmark hoặc autocomplete. Một link có token khi được copy vào email/chat có thể được **người khác hoặc bot preview** truy cập.

Việc gọi `history.replaceState` để bỏ query sau callback có thể **giảm tiếp xúc trong history/address bar**, nhưng **không xóa** những bản sao đã đi qua server/proxy/logs, và không thay cho PKCE/state/one-time code handling.

### 3.4. Referer: không chỉ là chuyện cross-origin

Khi một trang điều hướng hoặc tải subresource, browser có thể gửi header:

```http
Referer: https://app.example.test/reset?token=<RESET_TOKEN>
```

Đó là ví dụ rủi ro trong một số chính sách referrer/hành vi, **không phải cam kết mọi browser luôn gửi query đầy đủ**. Chính sách mặc định hiện đại thường giảm thông tin khi đi cross-origin (ví dụ chỉ gửi origin), nhưng **same-origin requests** hoặc cấu hình nới lỏng vẫn có thể gửi URL đầy đủ.

Các biện pháp:

- Không tạo tài liệu chứa secret trong URL nếu tránh được.
- Áp dụng `Referrer-Policy` phù hợp, có thể `no-referrer` cho trang nhạy cảm.
- Tránh third-party scripts/assets trên trang xử lý token nhạy cảm.
- Sau khi xử lý một code/token tạm thời, **điều hướng về URL sạch**.
- Không coi referrer policy là bằng chứng mọi link không thể rò rỉ.

### 3.5. Cache key và URL

Một CDN/reverse proxy có thể dùng query làm một phần cache key và lưu URL ở request logs/metrics. Credential trong query vừa tạo rủi ro **lộ secret**, vừa có thể:

- Tạo nhiều cache entries vô ích cho cùng tài nguyên.
- Bị vô tình xuất hiện trong cache diagnostics.
- Dẫn tới policy cache sai nếu bỏ qua/chuẩn hóa query không phù hợp.

Đừng “giải quyết” bằng cách bỏ query khỏi cache key một cách bừa bãi khi response riêng tư; điều đó có thể **trộn dữ liệu giữa principals**. Phải sửa phương thức truyền credential và thiết kế cache isolation cho dữ liệu được phân quyền.

### 3.6. Redirect và URI sang origin khác

Một response:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect?token=<SECRET>
Content-Length: 0

```

có thể **chuyển secret trong URL** sang một origin khác. Ngoài query, client HTTP cũng có thể tự forward `Authorization` qua redirect nếu thư viện/cấu hình không kiểm soát đúng.

Kiểm tra **scheme, hostname, port, audience và credential forwarding policy**; với API nhạy cảm, có thể tắt auto-follow redirects để quyết định từng hop. **Không tự thêm token vào Location** chỉ để đỡ truyền headers.

## 4. Ngoại lệ quan trọng: OAuth callback, reset link và signed URL

Có những protocol **thực sự dùng URL chứa một giá trị có khả năng cấp quyền**. Không thể sửa bằng câu “cấm mọi mã bí mật trong query” nếu nó làm hỏng giao thức. Cần hiểu **lý do ngoại lệ, thời hạn và các biện pháp giảm thiểu bắt buộc**.

### 4.1. Authorization Code Flow thường trả code trong callback

Sau khi user xác thực và authorization server xử lý ủy quyền, browser có thể được redirect:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=<AUTHORIZATION_CODE>&state=<RANDOM_STATE>
Cache-Control: no-store
Content-Length: 0

```

Đây là một **cấu trúc được giao thức OAuth 2.0 Authorization Code Flow sử dụng**, không phải lời khuyên thay access token bằng code trong mọi request. Authorization code:

- Được cấp cho client và redirect URI đã đăng ký phù hợp.
- Có **thời hạn ngắn** và **chỉ đổi token một lần** theo contract.
- Phải được liên kết với `state`/transaction của client.
- Với Authorization Code + PKCE, token endpoint xác minh **code_verifier** tương ứng code_challenge.
- **Không phải access token** và không gửi tới resource API.

Vì code nằm trong URL callback, cần đặc biệt tránh **ghi log nguyên query, open redirect, third-party scripts, referrer leak, copy link và browser history** ở trang callback.

### 4.2. Xử lý callback an toàn

Một backend web app có thể:

1. Nhận request `GET /callback?code=...&state=...` qua HTTPS.
2. Xác minh `state` ràng buộc với authorization transaction và issuer dự kiến.
3. Dùng code một lần tại token endpoint, kèm PKCE/client authentication và redirect URI theo flow.
4. Xác minh ID token nếu dùng OIDC.
5. Thiết lập session ứng dụng theo chính sách.
6. Trả **`303 See Other`** chuyển browser đến URL không có code:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Referrer-Policy: no-referrer
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Length: 0

```

**Làm sạch URL ở browser sau xử lý không đủ** nếu reverse proxy đã ghi `/callback?code=...` nguyên văn. Cần bảo vệ tại **mọi tầng logging**.

### 4.3. Không trộn authorization code với access token

Một access token dùng để gọi Orders API nên đi theo phương thức thích hợp:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Không dùng:

```http
GET /v1/orders/812?code=<AUTHORIZATION_CODE> HTTP/1.1
Host: api.example.test

```

Authorization code dành cho **token exchange ở authorization server**, còn access token dành cho resource server **đúng audience**. OIDC ID token cũng không phải access token API chỉ vì có JWT.

### 4.4. Password reset link và email verification link

Nhiều ứng dụng gửi link một lần qua email:

```text
https://app.example.test/reset-password?token=<ONE_TIME_RESET_TOKEN>
```

Nếu thiết kế buộc dùng link:

- Token phải **ngẫu nhiên khó đoán**, ngắn hạn và **single-use**.
- Server gắn token với mục đích cụ thể, tài khoản và trạng thái.
- Không đưa password hoặc session cookie vào URL.
- Trang xử lý dùng HTTPS, `Referrer-Policy` hạn chế và tránh tải third-party resources trước khi xóa/tiêu thụ token.
- Sau xác nhận/đổi mật khẩu, xóa token khỏi URL bằng redirect về trang sạch.
- Request **GET chỉ mở trang không nên tự thực hiện một thao tác nhạy cảm không thể đảo ngược**, vì link scanners/prefetchers có thể tự truy cập URL.
- Server không phản chiếu token trong message lỗi, logs hay email support.

Đặt reset token vào query có rủi ro nhưng là một mẫu triển khai có thể gặp; nó phải được bảo vệ như **bearer capability tạm thời**, không thể coi là một query parameter thông thường.

### 4.5. Signed/pre-signed URLs cho tải tài nguyên

Một object storage có thể cung cấp một signed URL:

```text
https://files.example.test/download/812?expires=<TIME>&signature=<SIGNED_CAPABILITY>
```

Khác với Bearer header, **toàn bộ URL có thể là credential cấp quyền truy cập một đối tượng**. Người có link có thể truy cập trong phạm vi/ thời gian đã cấp, tùy hệ thống.

Giảm rủi ro bằng:

1. Chỉ cấp cho **resource/method/quyền tối thiểu**.
2. **Expiry ngắn**, có thể dùng one-time token hoặc nonce nếu kiến trúc hỗ trợ.
3. HTTPS/TLS và giới hạn redirect.
4. Không chèn signed URL nguyên văn trong logs, tickets, analytics hoặc referrers.
5. Cân nhắc revocation, download audit và bảo vệ response body.
6. Không giả định URL hết hạn đồng nghĩa các bản sao file đã tải tự biến mất.

**Signed URL là ngoại lệ có chủ đích**, không phải lý do để mọi API tự cho phép `?api_key=...` hoặc `?access_token=...`.

### 4.6. OAuth state và nonce có phải secret không?

`state` là giá trị khó đoán liên kết authorization transaction; `nonce` được dùng trong OIDC để ràng buộc authentication response khi flow yêu cầu hoặc client gửi. Chúng **không phải access token** nhưng có ý nghĩa bảo mật, nên không ghi lộ tùy tiện.

Không dựa vào việc mọi query parameter của callback đều là công khai; hãy sử dụng **route-specific redaction** cho `code`, `state` và bất kỳ `id_token`/`access_token` nào do legacy flow hoặc response mode có thể đưa vào URI.

## 5. Chọn nơi truyền credential: header, cookie, body và rủi ro riêng

**Không đưa credential vào URL** là điều kiện quan trọng nhưng **không phải điều kiện đủ**. Header và body cũng bị lộ nếu giao thức, endpoint, TLS hoặc logging được thiết kế sai.

### 5.1. Bearer access token trong Authorization

Theo OAuth 2.0 Bearer Token Usage (RFC 6750), cách khuyến nghị cho resource requests là header:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Ưu điểm so với URL là token **không nằm trực tiếp trong request-target**, tránh nhiều kênh rò rỉ theo URL. Nhưng:

- Access logs/HTTP traces **có thể** được cấu hình ghi headers.
- Proxy hoặc CDN ở nơi kết thúc TLS có thể thấy header.
- Application debug logs có thể dump request headers.
- Redirect sai chính sách có thể gửi header tới origin ngoài phạm vi.
- Token bị trộm vẫn có thể replay nếu là Bearer thuần và chưa hết hạn/thu hồi.

Phải xác minh TLS, origin/audience, secret storage, redaction và authorization policy.

### 5.2. API key trong header theo contract

```http
GET /v1/usage HTTP/1.1
Host: api.example.test
X-API-Key: <PROJECT_API_KEY>

```

Đây chỉ là **ví dụ tùy nhà cung cấp**. Một API khác có thể sử dụng `Authorization: ApiKey ...` hoặc scheme riêng. Không giả định header name là chuẩn chung. Key có thể gắn với project/service chứ không chứng minh end user đã đăng nhập.

**Không hard-code API key bí mật trong JavaScript frontend**: mọi người có thể xem source/network, kể cả key được đặt trong header thay vì query. Nếu API chủ động có public project key, key đó không được dùng như một bí mật cấp quyền truy cập dữ liệu riêng.

### 5.3. Cookie/session qua Cookie và Set-Cookie

Server có thể thiết lập:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0

```

Browser sau đó gửi:

```http
GET /v1/account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>

```

Cookie session cũng là credential. **Cả `Cookie` và `Set-Cookie` đều không được ghi nguyên văn vào logs**, vì Set-Cookie cũng có thể chứa session ID vừa cấp.

Cookie attributes giải quyết các nguy cơ khác nhau:

- **`Secure`** yêu cầu browser giới hạn cookie theo kết nối bảo mật theo cookie policy.
- **`HttpOnly`** hạn chế JavaScript đọc cookie trực tiếp.
- **`SameSite`** giúp kiểm soát một số tình huống cross-site.
- **`Path=/`**, bỏ `Domain` và `__Host-` khi phù hợp giúp thu hẹp scope.

**HttpOnly không ngăn CSRF** vì browser vẫn có thể tự gửi cookie theo policy. CSRF token/Origin checks và authorization là các trách nhiệm riêng.

### 5.4. Username/password ở request body của login

Một endpoint login có thể nhận:

```http
POST /login HTTP/1.1
Host: app.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

username=alice&password=<USER_PASSWORD>
```

Đây là body form-urlencoded chứ không phải URL query. Nó tránh một số rò rỉ qua request-target, nhưng **chỉ an toàn khi dùng HTTPS và server không log request body**. Không dùng GET để gửi password trong query.

Server vẫn cần chống brute force, rate limiting, password hashing ở phía lưu trữ, session management và kiểm soát lỗi đăng nhập — không có phương thức HTTP nào tự giải quyết tất cả.

### 5.5. OAuth refresh token ở token endpoint

Ví dụ token endpoint theo OAuth contract có thể nhận:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=web-app
```

Refresh token **không** được gửi cho Orders API dưới dạng Bearer access token, không được gửi cho proxy authentication và không được đưa vào URL query. Token endpoint có thể yêu cầu client authentication bổ sung theo loại client; ví dụ trên chỉ minh họa cách truyền, không phải flow đầy đủ.

Phải bảo vệ body tại gateway/APM/tracing và response token mới bằng `Cache-Control: no-store` cùng secret management.

### 5.6. Không kết luận “POST = an toàn tuyệt đối”

Một POST qua HTTPS vẫn có thể rò credential khi:

- Proxy ghi request body.
- Framework log request payload ở mức DEBUG.
- Exception dump object chứa password/token.
- APM thu thập toàn bộ request/response.
- CI pipeline ghi stdout/stderr và lưu artifacts lâu dài.
- Client gửi body sang origin sai qua redirect.

**Method POST chỉ giúp phân biệt request body khỏi URL**, không phải một cơ chế mã hóa hay che log.

### 5.7. Proxy credentials là một cặp header khác

Nếu forward proxy yêu cầu:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

credential đáp lại thuộc:

```http
Proxy-Authorization: Basic <PROXY_USER_PASSWORD_BASE64>
```

**Không copy origin Bearer token sang Proxy-Authorization** hoặc ghi giá trị này vào access log. Đặc biệt, một HTTP proxy plaintext có thể thấy Basic credential trước khi tunnel TLS tới HTTPS origin được thiết lập. HTTPS của origin **không bảo vệ tự động chặng client–proxy**.

## 6. Thiết kế logging mặc định an toàn

Một hệ thống HTTP có thể ghi access log, application log, error log, audit trail, metrics, distributed trace, exception dump và debug capture. **Mỗi luồng quan sát là một bản sao dữ liệu có retention và quyền truy cập riêng**.

### 6.1. Chọn allowlist thay vì dump nguyên request

**Không nên**:

```text
log.info("HTTP request: " + request);
log.debug("all headers: " + request.headers());
log.warn("Auth failed for URL: " + request.url());
log.error("Request body: " + request.body());
```

Các ví dụ trên là **mã giả**, không phải API Java chuẩn. Tùy framework, `toString()` của request hoặc headers có thể chứa URI, Cookie, Authorization và body.

**Nên thiết kế allowlist sự kiện**:

```json
{
  "event": "http_auth_denied",
  "requestId": "req-8f0d2a",
  "route": "GET /v1/orders/{orderId}",
  "authScheme": "Bearer",
  "authResult": "invalid_token",
  "status": 401,
  "service": "orders-api",
  "durationMs": 17
}
```

Đây là log minh họa. Nó **không chứa token, session ID, password, raw query, nguyên request headers hoặc payload**.

### 6.2. Route template thay vì full URL

Thay vì:

```text
method=GET url=https://api.example.test/v1/users/123/orders?token=<SECRET>
```

ghi:

```text
method=GET route=/v1/users/{userId}/orders status=401 requestId=req-8f0d2a
```

Route template giúp vừa giảm rò rỉ ID/query vừa tránh **cardinality explosion** trong metrics. Với route chưa match, ghi **một sentinel** như `route=unmatched` hoặc một giá trị đã chuẩn hóa có giới hạn, không dump raw path tùy ý.

### 6.3. Những trường nên mặc định loại bỏ

**Danh sách tối thiểu** (cần mở rộng theo hệ thống):

| Nguồn | Các giá trị cần loại khỏi logs/traces |
|---|---|
| HTTP request headers | `Authorization`, `Proxy-Authorization`, `Cookie`, `X-API-Key` và custom auth headers |
| HTTP response headers | `Set-Cookie`, token headers, credential-bearing `Location` |
| Query parameters | `access_token`, `api_key`, `token`, `code`, `state`, `signature`, `password`, reset/verification tokens |
| Request bodies | `password`, `client_secret`, `refresh_token`, `code_verifier`, OTP, recovery code |
| Response bodies | `access_token`, `refresh_token`, `id_token`, PII nhạy cảm, lỗi có debug values |
| Exceptions | Original headers, HTTP client request object, token endpoint payload, signed URLs |
| Traces/APM baggage | Credential, full raw URI, user secret, session state |
| CLI/CI output | cURL verbose/trace, môi trường secret, token JSON, exit logs |

Không coi chỉ chặn đúng `Authorization` là đủ: schemes/custom fields, cookie và JSON body còn có thể chứa credentials.

### 6.4. Tên header không phân biệt chữ hoa/chữ thường

HTTP field names case-insensitive. Bộ lọc che secret phải nhận diện:

```text
Authorization
authorization
AUTHORIZATION
aUtHoRiZaTiOn
```

như cùng một trường. Với query parameters, nhiều ứng dụng có các tên khác nhau như `api-key`, `apikey`, `apiKey`, `accessToken`, v.v.; policy cần chuẩn hóa tên theo contract và test các biến thể.

### 6.5. Redaction trước khi dữ liệu rời tiến trình

Thứ tự ưu tiên:

1. **Không thu thập** dữ liệu nhạy cảm nếu không cần.
2. **Allowlist** field được phép ghi.
3. **Redact/mask trước khi xuất** sang logger, collector hoặc APM SDK.
4. Áp dụng **kiểm soát truy cập và retention** ở hệ thống lưu log.
5. Dò rỉ bằng scanner/test, có quy trình xử lý khi rule bị bỏ sót.

**Chỉ dựa vào regex ở cuối pipeline là dễ sai** khi có encoding, nested JSON, field names tùy biến, URL-encoding hoặc multiline. Redaction tại nguồn vẫn là biện pháp chính.

### 6.6. Sanitization còn liên quan log injection

Một attacker có thể đưa CRLF hoặc ký tự điều khiển vào dữ liệu được log để **giả mạo các dòng log**:

```text
input = "bad-user\r\n2026-11-29 INFO login_success admin"
```

Structured logging và escaping/sanitization giúp tránh format bị phá. Nhưng **escaping không biến secret thành dữ liệu có thể công khai**: token đã escape vẫn là token. Phải loại bỏ hoặc che giá trị theo allowlist.

## 7. Logging tại nhiều tầng: proxy, gateway, ứng dụng, APM, audit

Một thay đổi ở application logger không đủ nếu CDN hoặc gateway vẫn ghi full URL. **Mỗi tầng có cấu hình log riêng**.

### 7.1. Sơ đồ các bản sao có thể được tạo

```mermaid
flowchart LR
    C["Client"] --> P["Forward Proxy"]
    P --> G["CDN / WAF / API Gateway"]
    G --> A["Application"]
    A --> D["Data / Downstream"]
    P --> PL["Proxy access log"]
    G --> GL["Gateway access log"]
    A --> AL["App structured log"]
    A --> AP["APM / Tracing"]
    D --> DL["Downstream logs"]
    PL --> S["SIEM / Log archive"]
    GL --> S
    AL --> S
    AP --> S
    DL --> S
```

Để bảo vệ secret:

- **Forward proxy:** không ghi `Proxy-Authorization`; với CONNECT thông thường, chỉ cần metadata đã được cho phép về destination.
- **Gateway/WAF:** hạn chế query/header/body capture, nhất là `Authorization`, `Cookie`, `Set-Cookie` và `Location` chứa token.
- **Application:** log route template, status, request ID và policy decision thay vì toàn bộ request object.
- **APM:** cấu hình URL sanitization, HTTP header filters, span attributes, exception capture và sampling.
- **Downstream:** không tự đưa nguyên credentials của upstream vào log hoặc event payload.
- **Storage:** RBAC, mã hóa khi lưu, retention, audit ai đọc/export logs, tránh copy sang hệ thống kém bảo vệ.

### 7.2. Debug mode không phải ngoại lệ bảo mật

Trong production, bật mức `TRACE` cho HTTP client để điều tra 401 có thể làm lộ:

```text
Authorization: Bearer <ACCESS_TOKEN>
Cookie: __Host-session=<SESSION_ID>
POST /token
grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>
```

Không bật “log toàn bộ headers/body 10 phút” nếu pipeline chưa kiểm soát redaction. Một khoảng ngắn vẫn đủ để sao chép token còn hiệu lực; backups hoặc export có thể tồn tại rất lâu.

Hãy phát sinh **diagnostic event an toàn**: auth scheme, status, challenge error code đã cho phép, issuer alias, route template, timestamp và request ID. Tránh ghi raw `WWW-Authenticate` nếu challenge của một hệ thống không tin có thể chứa dữ liệu nhạy cảm.

### 7.3. Error tracking/exception có thể vô tình serialize request

Một exception được ghi:

```text
HttpRequestException:
  request.url = https://api.example.test/orders?token=<TOKEN>
  request.headers.Authorization = Bearer <TOKEN>
  response.body = {"message":"Bad token <TOKEN>"}
```

có thể được upload tự động tới error tracking service. Hãy dùng **exception message an toàn**, cấu hình sanitizer cho HTTP integrations và tests chứng minh secret không vào event attachment/breadcrumb.

Một exception an toàn hơn:

```text
error=UPSTREAM_AUTH_FAILURE route=GET_/v1/orders/{id}
upstreamStatus=401 requestId=req-8f0d2a
```

### 7.4. Audit log cần đủ truy vết nhưng không cần secret

Audit có thể cần biết:

- Sự kiện `token_issued`, `token_revoked`, `login_failed` hoặc `access_denied`.
- **Issuer ID, client ID/key ID đã được định nghĩa an toàn**, principal/tenant ID theo quyền truy cập audit.
- Action/resource route hoặc object ID khi thật sự cần điều tra.
- Quyết định policy (ALLOW/DENY), status và request ID.
- Time, source IP theo retention/privacy policy.

Audit **không cần nguyên access token, refresh token, session ID hoặc password**. Nếu cần liên kết một token qua nhiều requests, thiết kế một token identifier nội bộ có phạm vi hẹp; không tự lấy raw token làm correlation ID.

### 7.5. Logging sau khi xác thực thất bại càng cần thận trọng

Credential sai/cố ý độc hại là **đầu vào do attacker kiểm soát**. Một endpoint login hoặc API có thể nhận token dài bất thường, URL percent-encoded, control characters và dữ liệu nhị phân. Nếu dump nguyên token khi fail, attacker có thể:

1. Gây **log injection** hoặc phá JSON.
2. Làm tăng chi phí log storage.
3. Đưa thông tin bí mật của người khác vào logs dễ truy xuất.
4. Gây từ chối dịch vụ nếu log collector quá tải.
5. Tạo strings khiến secret scanner/alerting bị nhiễu.

Nên giới hạn độ dài credential được parse, xử lý lỗi an toàn, ghi **mã lỗi đã chuẩn hóa** và không phản chiếu input giá trị.

### 7.6. Test redaction bằng canary giả

Trong sandbox, có thể dùng **chuỗi giả không cấp quyền** với prefix dễ tìm:

```text
FAKE-SECRET-CANARY-DO-NOT-USE-011
```

Gửi canary giả vào các trường có thể bị log (query, `Authorization`, cookie, form body, response error test). Sau đó **kiểm tra log/traces/test artifacts được phép** xem chuỗi giả có xuất hiện không. Đừng dùng token production thật làm “mồi dò rỉ”.

Canary nên được thiết kế độc lập và rõ là **không phải credential hợp lệ**. Tránh đặt canary vào query production để kiểm tra nếu chưa có môi trường/ủy quyền phù hợp.

## 8. Phản hồi lỗi: nói đủ để sửa, không tiết lộ credential

Client cần một lỗi **có thể hành động** nhưng không cần raw token hoặc chi tiết nội bộ. Một response tốt thường gồm:

- **HTTP status** phù hợp.
- **Authentication challenge** khi HTTP semantics yêu cầu.
- **Mã lỗi ổn định** do API định nghĩa hoặc chuẩn protocol.
- **Thông báo ngắn, không phản chiếu secret**.
- **Request ID** hoặc correlation reference an toàn.
- **Cache-Control** phù hợp với dữ liệu nhạy cảm.

### 8.1. 401 khi thiếu hoặc token không hợp lệ

Ví dụ Bearer token sai:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-8f0d2a

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Unauthorized",
  "status": 401,
  "code": "AUTH_INVALID_TOKEN",
  "requestId": "req-8f0d2a"
}
```

Ở đây `code` và `requestId` là **extension fields theo contract** của API, không phải members bắt buộc trong RFC 9457. `status` trong Problem Details là thông tin advisory; client xử lý theo **HTTP response status thực nhận**.

Với HTTP authentication framework, **response 401 phải có ít nhất một `WWW-Authenticate` challenge phù hợp** (RFC 9110). Không bỏ challenge rồi thay bằng body JSON có chữ “unauthorized”.

### 8.2. Không phản chiếu giá trị token

**Không nên:**

```json
{
  "error": "invalid_token",
  "detail": "Bearer eyJhbGciOi... was rejected",
  "submittedAuthorization": "Bearer <ACCESS_TOKEN>",
  "expectedSignature": "<SIGNATURE_VALUE>"
}
```

**Nên:**

```json
{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Unauthorized",
  "status": 401,
  "requestId": "req-8f0d2a"
}
```

Không đưa vào lỗi:

- Raw Bearer/access/refresh/ID token.
- Secret dùng để ký JWT, HMAC key hoặc JWKS private key.
- Raw cookie/session ID hoặc API key.
- Mật khẩu, OTP, recovery code, CSRF token.
- Full signed URL hoặc OAuth callback URI chứa code/state.
- Nội dung request body của login/token exchange.

### 8.3. Có nên nói “token đã hết hạn” không?

Một API có thể sử dụng `error="invalid_token"` theo Bearer, trong khi thông điệp cụ thể “expired” là quyết định **security/diagnostic contract**. Có nơi client cần phân biệt refresh được hay không; có nơi cần tránh tiết lộ chi tiết xác minh để giảm thông tin cho attacker.

**Không bắt buộc phải phân biệt cryptographic failure, revoked token, bad audience, unknown issuer trong thông báo công khai.** Những nguyên nhân chi tiết có thể được ghi dưới dạng **reason code an toàn** trong audit nội bộ đã kiểm soát quyền truy cập, không bao giờ kèm raw credential.

### 8.4. 403 thiếu quyền và nguy cơ lộ thông tin

Ví dụ:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Forbidden",
  "status": 403
}
```

Scope trong `WWW-Authenticate` là ví dụ khi API chọn chỉ ra phạm vi cần thiết theo Bearer contract; nó phải được cân nhắc như metadata policy, **không tiết lộ role/tenant hay danh tính người khác không cần thiết**.

Không trả:

```json
{
  "detail": "Alice không thể xem order 913 vì owner là Bob, email bob@example.test"
}
```

vì body có thể tiết lộ tài nguyên tồn tại, chủ sở hữu hoặc thông tin cá nhân. Với object ngoài quyền, API có thể trả **403 hoặc 404 để che giấu** theo policy.

### 8.5. 404 masked resource

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

404 có thể là tài nguyên không tồn tại hoặc bị cố ý che giấu; client không nên suy ra chính xác tình trạng ownership từ nội dung lỗi. Server **vẫn phải kiểm tra quyền trên object**, không dùng 404 như “màn che” thay thế phân quyền.

### 8.6. 407 Proxy Authentication Required

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0
Cache-Control: no-store

```

407 là challenge của **forward proxy**, không phải access token origin. Không đưa proxy password vào body lỗi, không forward `Proxy-Authorization` tới origin, không log raw Basic value. Nếu proxy dùng HTTP plaintext, Basic được Base64-encode **chứ không mã hóa**; cần bảo vệ chặng client–proxy.

### 8.7. 429 và 503 không cần lộ token hay quota nội bộ

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Too Many Requests","status":429}
```

Một lỗi rate limit có thể cho client biết khoảng chờ mà **không cần tiết lộ đầy đủ client ID/tenant/billing plan/secret key**. `503 Service Unavailable` cũng có thể dùng `Retry-After`. Không gắn nguyên `Authorization` vào log để “xác minh ai vượt quota”.

### 8.8. 500 và lỗi framework: không gửi stack trace công khai

**Không nên:**

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

java.lang.IllegalArgumentException: Invalid token <SECRET>
 at AuthFilter.parseToken(AuthFilter.java:91)
 Database URL: jdbc:...
 Environment: AUTH_SIGNING_SECRET=<SECRET>
```

**Nên:**

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-39a61b

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal Server Error",
  "status": 500,
  "requestId": "req-39a61b"
}
```

Stack trace, source paths, SQL/connection strings và secrets không cần xuất hiện trong phản hồi công khai. **Ngay cả internal error log cũng không được ghi nguyên secret**; có thể giữ exception type và request ID trong log có quyền truy cập hạn chế.

### 8.9. Không trả client secret hay access token trong error của token endpoint

Token endpoint có thể trả lỗi theo OAuth:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

Không đưa `refresh_token`, authorization code, code_verifier, client_secret hay raw request body vào `error_description`/`error_uri`. `invalid_grant` của token endpoint khác `invalid_token` trong Bearer challenge của resource server; không nhầm hai context.

### 8.10. Content negotiation không bảo đảm lỗi luôn JSON

Client gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Nhưng gateway có thể trả HTML lỗi:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html

<html><body>Request denied</body></html>
```

Client cần kiểm tra **status + Content-Type thực nhận** trước khi parse. Không dump HTML body vào log nếu nó có thể chứa thông tin request nhạy cảm hoặc data từ upstream.

### 8.11. Các status không có response content

`HEAD`, `204 No Content` và `304 Not Modified` có quy tắc không mang response content. Không “chữa lỗi” bằng cách nhét credential vào body của HEAD/204 hoặc parse JSON từ response không có content.

`304` không bỏ qua authentication/authorization: **ETag khớp không cho phép trả dữ liệu cache của một user khác**. Việc không có body không khiến các quy tắc bảo mật credentials trở nên không cần thiết.

## 9. Java 11: HTTP client không ghi token và URL nhạy cảm vào log

Ví dụ Java 11 dưới đây minh họa client gửi Bearer token theo contract **mà chỉ log route template, status và một request ID mới được sinh**. Không log raw URI, header, body, exception message hoặc token. Đoạn code chỉ dùng endpoint giả định, không cấp access token thật.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class SafeLoggingHttpClient {
    private static final Logger LOG =
            Logger.getLogger(SafeLoggingHttpClient.class.getName());

    private static final String ROUTE =
            "GET /v1/orders/{orderId}";

    public static void main(String[] args) {
        String accessToken = System.getenv("ACCESS_TOKEN");
        if (accessToken == null || accessToken.isBlank()) {
            System.err.println("Thiếu access token thử nghiệm.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept",
                        "application/json, application/problem+json")
                .GET()
                .build();

        // Mỗi thao tác có request ID ngẫu nhiên độc lập với token.
        String requestId = UUID.randomUUID().toString();
        Instant begin = Instant.now();

        try {
            // Đọc hết rồi bỏ body hữu hạn để tránh giữ tài nguyên.
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();

            LOG.info(() ->
                    "event=http_request_complete"
                    + " requestId=" + requestId
                    + " route=" + ROUTE
                    + " status=" + status
                    + " durationMs="
                    + Duration.between(begin, Instant.now()).toMillis());

            if (status == 401) {
                System.out.println("Authentication không được chấp nhận.");
                // Không in WWW-Authenticate nếu server không tin cậy.
                // Parser challenge phải tuân theo HTTP grammar.
            } else if (status == 403) {
                System.out.println("Không có quyền truy cập tài nguyên.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Kiểm tra redirect trước khi follow.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP success.");
            }
        } catch (IOException ex) {
            // Exception message có thể chứa host/URL/header;
            // chỉ log loại lỗi, không tự serialize cả request.
            LOG.log(Level.WARNING,
                    "event=http_transport_failure requestId=" + requestId
                    + " route=" + ROUTE
                    + " exceptionType="
                    + ex.getClass().getSimpleName());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            LOG.warning("event=http_interrupted requestId=" + requestId);
        }
    }
}
```

### 9.1. Vì sao ví dụ này an toàn hơn khi log?

- URI thực được dùng trong HTTP request nhưng **không được ghi vào log**; log chỉ chứa route template.
- `accessToken` chỉ đi qua request header, **không được nối vào thông điệp log**.
- `UUID.randomUUID()` tạo request ID không liên quan token/session/user, tránh dùng secret làm correlation ID.
- `BodyHandlers.discarding()` xử lý response body hữu hạn mà không dump body lỗi ra log.
- Redirect tự động bị tắt để không chuyển Authorization sang origin lạ theo cấu hình bất ngờ.
- Không vô hiệu hóa TLS certificate/hostname verification.
- `IOException` được log theo exception type, tránh framework tự in nguyên request headers/URL qua `ex.getMessage()` hoặc stack trace attachments.

### 9.2. Giới hạn của ví dụ

Đoạn code **không** tự thực hiện OAuth login/refresh, JWT validation hoặc object-level authorization ở server. Token từ environment variable chỉ minh họa nguồn cấp bí mật đã có; production nên dùng secret management phù hợp, bảo vệ environment/process dumps và không để token tồn tại trong file cấu hình công khai.

Một `HttpClient.send()` thường trả `HttpResponse` đối với HTTP 401/403; chỉ lỗi transport mới thường ném `IOException`. **Không gán mọi IOException thành 401 hoặc “token hết hạn”**.

Đoạn code dùng route hằng; production nên lấy **route template đáng tin từ router/client metadata**, không tự ghép raw path hoặc query khi log. Nếu log exception type cần chính sách allowlist cho loại lỗi để không lộ tên lớp/tài nguyên nội bộ không phù hợp.

### 9.3. Đừng log response headers nguyên bản

Một thư viện có thể log:

```java
// CỐ Ý SAI trong một hệ thống không có sanitizer:
// LOG.info(response.headers().map().toString());
```

Response headers có thể chứa `Set-Cookie`, `Location` mang token hoặc challenge metadata. Ngay cả khi request header đã được redact, response header vẫn có thể rò session ID vừa cấp. Cần **allowlist response metadata**, ví dụ status, content type đã chuẩn hóa và request ID an toàn.

## 10. Java server: tạo lỗi 401 an toàn, không phản chiếu credential

Ví dụ sau sử dụng `com.sun.net.httpserver.HttpServer` trong Java 11 để **minh họa cách trả một lỗi 401 cố định**. Nó **không phải một hệ thống authentication hoàn chỉnh**: route demo này cố ý từ chối mọi request, không xác minh JWT, không có TLS listener hay phân quyền dữ liệu. Production phải đặt logic validation/authorization ở lớp phù hợp và sử dụng framework có security middleware.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.logging.Logger;

public final class SafeUnauthorizedDemo {
    private static final Logger LOG =
            Logger.getLogger(SafeUnauthorizedDemo.class.getName());

    public static void main(String[] args) throws IOException {
        // Binds loopback only: educational demo, not production server.
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8081), 0);
        server.createContext("/v1/orders", SafeUnauthorizedDemo::deny);
        server.start();
        System.out.println("Demo HTTP server on 127.0.0.1:8081");
    }

    private static void deny(HttpExchange exchange)
            throws IOException {
        String requestId = UUID.randomUUID().toString();

        // Không log exchange.getRequestURI(), toàn bộ headers,
        // Cookie, Authorization hoặc body của request.
        LOG.info("event=auth_denied"
                + " route=/v1/orders/{orderId}"
                + " status=401 requestId=" + requestId);

        String body = "{"
                + "\"type\":\"about:blank\","
                + "\"title\":\"Unauthorized\","
                + "\"status\":401,"
                + "\"requestId\":\"" + requestId + "\""
                + "}";
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);

        exchange.getResponseHeaders().set("Content-Type",
                "application/problem+json; charset=utf-8");
        exchange.getResponseHeaders().set("Cache-Control", "no-store");
        exchange.getResponseHeaders().set("Referrer-Policy",
                "no-referrer");
        exchange.getResponseHeaders().set("WWW-Authenticate",
                "Bearer realm=\"orders\"");
        exchange.getResponseHeaders().set("X-Request-ID", requestId);

        // Demo chỉ minh họa GET-like error response có body.
        // HTTP HEAD phải được xử lý riêng, không gửi content.
        exchange.sendResponseHeaders(401, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

### 10.1. Những gì mẫu server này chứng minh

1. Lỗi `401` trả **`WWW-Authenticate`** challenge phù hợp với Bearer resource.
2. Body `application/problem+json` có **mã status và request ID**, không chứa raw token.
3. `Cache-Control: no-store` tránh yêu cầu cache lưu lỗi nhạy cảm.
4. Không ghi header Authorization, cookie, raw URI hoặc request body vào log.
5. Request ID được tạo ở server; không tự đưa giá trị arbitrary từ client vào logs/body.
6. Local demo chạy ở `127.0.0.1` không thay cho HTTPS/TLS, authentication và production authorization.

### 10.2. Những gì phải làm thêm trong sản phẩm thật

- **Xác thực access token đúng issuer, audience, expiry, signature/introspection và purpose**.
- Kiểm tra quyền owner/tenant/scope trên từng operation.
- Áp dụng HTTP HEAD/OPTIONS và bodyless responses theo semantics.
- Giới hạn request/response size; không tự xử lý mọi content type như JSON.
- Dùng TLS ở đúng trust boundary và giới hạn network listener.
- Rate-limit, monitoring/audit an toàn, xử lý exception không lộ stack trace.
- CORS/CSRF policy khi tương tác với browser.
- Vòng đời response streams, timeout và cancellation.

Trong môi trường Java 11 có module `jdk.httpserver`; nếu công cụ biên dịch yêu cầu, cấu hình module đó theo JDK đang dùng. Không dùng class demo như một authentication gateway production.

### 10.3. Cẩn trọng với lỗi do middleware tạo

Ngay cả khi controller trả Problem Details an toàn, một middleware có thể tạo HTML stack trace hoặc framework error JSON chứa:

```text
path = /login?password=<SECRET>
message = "Authentication failed: supplied token <SECRET>"
stackTrace = ...
```

Hãy cấu hình **global exception handler**, authentication filters, gateway error pages và logging adapters để **không phản chiếu raw inputs**. Không chỉ kiểm tra một nhánh 401.

## 11. JavaScript fetch: URL sạch, lỗi sạch và browser pitfalls

### 11.1. Gửi Bearer token bằng header, không đưa vào query

```javascript
async function fetchOrder(orderId, accessToken) {
  const route = "/v1/orders/"
    + encodeURIComponent(orderId);
  const operationId = crypto.randomUUID();

  const response = await fetch(
    "https://api.example.test" + route,
    {
      method: "GET",
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Accept": "application/json, application/problem+json"
      },
      redirect: "error"
    }
  );

  if (response.status === 401) {
    // Không in accessToken, request object hay body lỗi nguyên văn.
    console.warn("Auth failed", {
      route: "GET /v1/orders/{orderId}",
      operationId,
      status: 401
    });
    throw new Error("Credential không được chấp nhận");
  }

  if (response.status === 403) {
    throw new Error("Không đủ quyền trên tài nguyên");
  }
  if (response.status === 404) {
    throw new Error("Không tìm thấy hoặc không thể truy cập");
  }
  if (!response.ok) {
    throw new Error("Yêu cầu thất bại, HTTP " + response.status);
  }

  const type = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (type !== "application/json") {
    throw new Error("Response không đúng media type theo contract");
  }
  return await response.json();
}
```

**Giới hạn:** token ở đây **đã có từ luồng được phép**; code không nói cách lưu an toàn, không tạo OAuth access token. Trong browser, XSS có thể đánh cắp token mà JavaScript có quyền đọc, dù token truyền bằng header; một BFF/session cookie có thể giúp giảm một số nguy cơ nhưng cần CSRF/session protections.

### 11.2. Không log `window.location.href` nếu có code/token

**Không nên:**

```javascript
console.log("Current URL:", window.location.href);
analytics.track("page_view", { url: window.location.href });
```

Nếu user vừa tới trang:

```text
https://app.example.test/callback?code=<AUTH_CODE>&state=<STATE>
```

thì logger/analytics có thể ghi authorization code trước khi được sử dụng. Với signed URL hoặc reset token cũng tương tự. Chỉ gửi **page name/route template**, không gửi raw href/query/fragment.

### 11.3. Làm sạch URL sau OAuth callback

Với một ứng dụng đã xử lý và xác minh callback đúng flow, có thể điều hướng:

```javascript
// Chỉ gọi sau khi server/client đã xử lý authorization
// transaction và không còn cần code/state trong URL.
window.history.replaceState(
  null, "",
  "/dashboard"
);
```

Hành động này làm URL hiển thị sạch hơn, nhưng **không xóa** access logs, browser history đã đồng bộ, analytics đã gửi hoặc bất kỳ bản sao trước đó. Với backend login, trả `303 Location: /dashboard` kèm chính sách referrer/cache thường thích hợp hơn một trang callback giữ code lâu.

### 11.4. Fetch rejection không phải phản hồi lỗi 401

`fetch()` thường **resolve** Promise với HTTP response 401/403/500; mã phía client đọc `response.status`. Nhưng lỗi DNS, TLS, CORS hoặc redirect bị chặn có thể khiến Promise **reject** mà không có HTTP status:

```javascript
try {
  const result = await fetchOrder("812", accessToken);
  console.log("Đã nhận dữ liệu");
} catch (error) {
  // Không console.error(error) kèm request/URL/token context.
  console.warn("Request failed; kiểm tra network hoặc HTTP policy");
}
```

Không tự refresh token khi gặp mọi `TypeError: Failed to fetch`; trước hết cần phân biệt **transport/CORS** và HTTP 401 thực nhận.

### 11.5. Browser có thể tự gửi cookie

Khi API dùng cookie session:

```javascript
const response = await fetch("/v1/account", {
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});
```

JavaScript thường **không tự đặt header `Cookie`** vì browser quản lý cookie theo scope và security policy. Đừng ghi `document.cookie` vào logs, analytics hoặc error reports. `HttpOnly` giúp hạn chế JS đọc session cookie, nhưng không ngăn các request CSRF do browser tự gửi trong những điều kiện phù hợp.

### 11.6. CORS không phải giải pháp bảo vệ secret trong URL

Trong cross-origin requests, server có thể cấu hình:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

CORS ảnh hưởng **quyền JavaScript ở browser được gửi/đọc request/response cross-origin**; nó không ngăn cURL/backend clients gửi request, không xóa query khỏi logs và không thay JWT validation/authorization.

Nếu origin gửi `WWW-Authenticate` mà frontend cần đọc, có thể cần `Access-Control-Expose-Headers: WWW-Authenticate` theo policy; tuyệt đối không đưa token vào challenge để “frontend debug dễ hơn”.

## 12. cURL: kiểm tra HTTP mà không phơi bày credential

cURL rất hữu ích để xem request/response, nhưng cũng dễ lộ secret qua command history, process arguments, terminal recording, verbose/trace output và support tickets. Các lệnh sau chỉ dùng hostname giả định và credential **đã được cấp cho môi trường thử nghiệm**.

### 12.1. Quan sát response không cần credential

```bash
curl --http1.1 --max-time 10 -i \
  https://api.example.test/v1/orders/812
```

Nếu API dùng Bearer authentication, có thể thấy:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Không có token trong URL hay command line. Status và challenge giúp biết endpoint yêu cầu loại credentials nào theo contract.

### 12.2. Gửi Bearer bằng header khi cần

```bash
curl --http1.1 --max-time 10 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json' \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/orders/812
```

Ví dụ trên **không in response body**, nhưng shell có thể expand `$ACCESS_TOKEN` vào process arguments. Nó **không bảo đảm secret tuyệt đối không xuất hiện trong process inspection, debug tools hay lịch sử terminal recording**. Với production, dùng credential provider/secret manager hoặc cách cung cấp header an toàn hơn theo công cụ/hạ tầng.

**Không bật `-v`/`--trace` trong hệ thống thật nếu chưa kiểm soát masking**. cURL có thể hiển thị headers hoặc URL, kể cả credentials, trong diagnostic output tùy phiên bản/tùy chọn.

### 12.3. API key trong header theo contract

```bash
curl --http1.1 --max-time 10 \
  -H "X-API-Key: $TEST_API_KEY" \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/usage
```

Vẫn cần bảo vệ `TEST_API_KEY` trong process/environment và logs. Tránh:

```bash
# CỐ Ý SAI: đừng đưa API key vào URL.
curl 'https://api.example.test/v1/usage?api_key=<SECRET_KEY>'
```

Lệnh sai chỉ dùng để minh họa rủi ro, không chạy với secret thật.

### 12.4. HEAD không có response content

```bash
curl --http1.1 -I --max-time 10 \
  https://api.example.test/v1/orders/812
```

`-I` gửi HEAD, không phải GET “chỉ in headers”. Response HEAD không có content body theo semantics. Không cần yêu cầu server phản chiếu token trong body để phân tích lỗi 401.

### 12.5. Tránh follow redirect khi có credential nhạy cảm

```bash
curl --http1.1 --max-time 10 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -o /dev/null \
  -w 'HTTP=%{http_code} REDIRECT=%{redirect_url}\n' \
  https://api.example.test/v1/legacy-orders/812
```

**Chú ý:** `%{redirect_url}` có thể chứa **query hoặc signed URL nhạy cảm** do server trả; lệnh ví dụ này chỉ phù hợp khi redirect destination **đã được biết là không chứa secret** trong sandbox. Với production, **không in full redirect URL**; quan sát/chuẩn hóa host/scheme/route an toàn qua tooling.

Không tự thêm `-L`/auto-follow với Bearer token hoặc API key trừ khi client có chính sách origin/audience rõ ràng. Một số HTTP clients tự bỏ Authorization khi cross-origin, nhưng hành vi cụ thể phụ thuộc phiên bản/cấu hình.

### 12.6. Đọc status và exit code riêng

```bash
curl --http1.1 -sS \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/orders/812
```

Nếu TLS/DNS/connection thất bại trước khi có HTTP response, cURL có thể in `HTTP=000` theo write-out, nhưng **000 không phải HTTP status do server gửi**. Cần xem cURL exit code và diagnostic **đã được làm sạch**, không mặc định đó là 401 hoặc 407.

### 12.7. Cẩn thận với shell history và interactive prompts

Không chạy:

```bash
# CỐ Ý SAI: password/token xuất hiện nguyên văn trong arguments.
curl --user 'alice:<REAL_PASSWORD>' \
  'https://api.example.test/v1/private'
```

Nếu API sử dụng Basic, một cách của nhiều phiên bản cURL là chỉ cung cấp username bằng `--user 'alice'` để được hỏi password tương tác. **Kiểm tra hành vi của phiên bản thực tế**, vì interactive prompt, process arguments và cấu hình proxy có thể khác nhau. Dù nhập qua prompt, HTTP client vẫn phải gửi credential qua TLS được xác minh và không log nó.

### 12.8. Không tắt kiểm tra chứng chỉ

**Không dùng `curl -k` hoặc `--insecure`** để bỏ qua certificate/hostname validation chỉ vì gặp lỗi xác thực hoặc proxy. TLS failure là lỗi tầng kết nối, không phải HTTP 401/403; việc bỏ kiểm tra chứng chỉ có thể gửi secret tới endpoint giả mạo.

### 12.9. Không in response body lỗi tùy tiện

`curl -i` có thể in toàn bộ response body, kể cả dữ liệu cá nhân hoặc lỗi server lộ secret. Với kiểm tra status, dùng `-o /dev/null` hoặc công cụ giới hạn/che nội dung. Nếu cần body để chẩn đoán, thực hiện trên sandbox và **redact trước khi chia sẻ**.

### 12.10. Shell syntax và HTTP request là hai lớp khác nhau

Ví dụ dùng `$ACCESS_TOKEN`, dấu `\\` nối dòng và `/dev/null` theo shell Unix. PowerShell dùng biến môi trường kiểu `$env:ACCESS_TOKEN`, quy tắc quoting/null device khác. **Không vì shell lỗi trích dẫn mà đưa token vào URL để “chạy cho nhanh”.**

## 13. Gateway, reverse proxy, forward proxy và secret forwarding

Một request thường đi qua nhiều tầng HTTP. Cùng một credential có thể bị lộ ở một tầng dù tầng khác đã chặn logs.

### 13.1. Sơ đồ trust boundaries

```text
Browser / Mobile / Java client
    |
    | TLS/HTTPS (theo proxy/client routing thực tế)
    v
Forward Proxy (nếu có)
    | 407 + Proxy-Authenticate
    | Proxy-Authorization thuộc proxy
    v
CDN / WAF / API Gateway
    | TLS termination nếu có
    | Authorization, Cookie, URL có thể nhìn thấy tại đây
    v
Origin Service
    | AuthN/AuthZ, route, request body
    v
Downstream service / database / event
```

**Không mặc định forward proxy luôn thấy path/query của HTTPS qua CONNECT** khi không intercept TLS; tuy nhiên nếu TLS được chấm dứt/kiểm tra ở một tầng, tầng ấy có thể quan sát nội dung HTTP.

### 13.2. 401 khác 407 nhưng cả hai đều có thể lộ credential

| Phản hồi | Bên yêu cầu | Header challenge | Bí mật client không được log |
|---|---|---|---|
| `401 Unauthorized` | Origin/protected resource | `WWW-Authenticate` | `Authorization`, `Cookie`, auth body |
| `407 Proxy Authentication Required` | Forward proxy | `Proxy-Authenticate` | `Proxy-Authorization`, proxy account secret |

Proxy password không được chuyển thành Origin `Authorization`; Bearer token của Orders API không được gửi làm proxy credential. Một gateway kiểm tra token thay origin vẫn phải dùng **đúng authentication/authorization contract** của API, không tự đổi mọi 401 thành 407.

### 13.3. Gateway tạo lỗi phải tuân thủ chính sách che dữ liệu

Một WAF/gateway có thể phát `403`, `429` hoặc `502/503/504` trước origin. Cấu hình error templates nên **không phản chiếu**:

- Request-target đầy đủ chứa query.
- Authorization/Proxy-Authorization/Cookie.
- Request body chứa password, OTP hoặc token.
- Internal upstream hostname, access credentials hoặc stack trace.
- Rule expressions nhạy cảm có thể hỗ trợ bypass policy.

Gateway có thể cung cấp **request ID** và mã lỗi nội bộ có kiểm soát để hỗ trợ điều tra mà không phát tán bí mật.

### 13.4. Header identity của client không được tin chỉ vì qua proxy

Một client có thể tự gửi:

```http
X-Authenticated-User: admin
X-Tenant-ID: other-tenant
```

Nếu reverse proxy định nghĩa verified identity headers gửi vào origin, nó phải **strip/overwrite** các giá trị do Internet client tự khai và bảo vệ hop nội bộ. Nếu không, một request có thể bypass authorization mà không cần đánh cắp token.

Thêm header `X-Request-ID` do client tự chọn cũng cần **kiểm tra format, giới hạn độ dài và chống log injection** trước khi log. Có thể sinh request ID mới tại trusted ingress thay vì tin dữ liệu tùy ý của client.

### 13.5. Đừng chuyển secrets qua service-to-service nếu không cần

Một backend đã xác thực user có thể gọi downstream:

```text
Browser -- session --> BFF
BFF -- service access token / scoped user token --> Orders API
```

Không tự forward toàn bộ `Cookie`/`Authorization` của browser tới mọi downstream service. Dùng **credential có audience/scope phù hợp** và explicit delegation nếu được yêu cầu; từng downstream xác minh identity/authorization riêng.

### 13.6. Distributed tracing có thể làm secret lan rộng

Một span tự động có thể chứa attributes như:

```text
http.url=https://api.example.test/orders?token=<SECRET>
http.request.header.authorization=Bearer <SECRET>
http.response.header.set_cookie=__Host-session=<SID>
```

Thay bằng attributes an toàn:

```text
http.request.method=GET
http.route=/v1/orders/{orderId}
http.response.status_code=401
server.address=api.example.test
auth.scheme=Bearer
```

Các tên attributes tùy phiên bản OpenTelemetry/instrumentation, nhưng nguyên tắc là **không tự thu thập giá trị credential**. Tránh gửi user-supplied token vào baggage, vì baggage có thể được truyền **qua nhiều services**.

## 14. Cache, redirect, Referer và HTTP versions

### 14.1. HTTP Cache-Control bảo vệ cache, không xóa logs

Một response login/token endpoint thường nên có:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"access_token":"<ACCESS_TOKEN>","token_type":"Bearer","expires_in":900}
```

`no-store` hướng cache không lưu message theo HTTP caching rules. Nó **không làm mất** access log, error report, browser history, screenshot hoặc body đã bị debug logger ghi trước đó.

Không trả thông tin nhạy cảm trong cacheable public response. Với shared cache, request có `Authorization` chịu các quy tắc đặc biệt theo **RFC 9111**; với custom API key/Cookie, cần xét riêng cache key/isolation/directives. **`Vary: Accept` không tách được data Alice khỏi Bob**.

### 14.2. Redirect có thể làm lộ secrets qua Location

**Không nên:**

```http
HTTP/1.1 302 Found
Location: https://files.example.test/export?access_token=<SECRET>
Content-Length: 0

```

**Nên:** dùng một resource authorization flow phù hợp, hoặc cấp **signed URL giới hạn phạm vi/thời hạn** chỉ khi API contract thực sự cần, với redaction tại mọi tầng. Nếu client có Bearer token, không tự append nó vào Location cho host mới.

Một `307`/`308` giữ method/body theo semantics, nên càng cần kiểm tra đích trước khi phát lại request có password/refresh token trong body. Không để token endpoint POST bị redirect tới một origin không tin cậy với body secret.

### 14.3. Referrer-Policy giúp giảm một kênh rò rỉ

Ví dụ response cho trang reset/callback nhạy cảm:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: no-referrer
Cache-Control: no-store

<html><body>Continue securely</body></html>
```

`no-referrer` ngăn user agent gửi header Referer cho requests từ tài liệu theo policy. Tuy nhiên nó **không xóa URL khỏi request đã vào server log**, không ngăn JS trong trang đọc `location.href`, không thu hồi reset token đã bị sao chép.

### 14.4. HTTP/1.1, HTTP/2, HTTP/3 vẫn mang cùng ngữ nghĩa

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Request target | Request line, ví dụ `GET /v1/orders?token=... HTTP/1.1` | `:path: /v1/orders?token=...` | Tương tự HTTP semantics với header block QPACK |
| Scheme/authority | URI/Host header | `:scheme`, `:authority` | `:scheme`, `:authority` |
| Authorization | `Authorization: Bearer ...` | `authorization: Bearer ...` | Cùng ngữ nghĩa |
| Response status | `HTTP/1.1 401 Unauthorized` | `:status: 401` | `:status: 401` |
| Body | Message framing theo Content-Length/chunked/close | DATA frames và stream completion | QUIC streams và HTTP/3 frames |
| Rủi ro logging | Raw request-target và headers | `:path` và headers có thể bị log | `:path` và headers có thể bị log |

**Đổi lên HTTP/2/3 không làm query biến mất khỏi URI**. HTTP/2/3 không dùng reason phrase trên wire, nhưng một logger vẫn có thể dựng lại URI và ghi path/query nguyên vẹn. TLS/QUIC bảo vệ chặng truyền phù hợp, không ngăn lộ dữ liệu sau khi giải mã ở endpoint.

### 14.5. TLS transport failure không có status HTTP

Nếu certificate/hostname verification thất bại trước khi có HTTP response:

```text
TLS handshake failed
No authenticated HTTP response available
```

Đừng báo đây là `401 invalid_token` hoặc in toàn bộ request/token để debug. Sửa trust chain/hostname và route một cách đúng đắn; không dùng `curl -k` hoặc trust-all SSLContext.

### 14.6. Body bị cắt và lỗi truyền tải

Một server có thể đã trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 12000

<PARTIAL_BODY_BEFORE_CONNECTION_RESET>
```

Client mới nhận một phần representation. Không dump body lỗi hoặc raw HTTP trace chứa credentials, và không coi JSON chưa hoàn chỉnh là dữ liệu hợp lệ. Với GET theo semantics an toàn có thể retry có giới hạn; với POST/PATCH có side effect, cần **idempotency/reconciliation** nếu kết quả thao tác không chắc chắn.

### 14.7. 304 không cấp quyền và HEAD không có body

Một conditional GET:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v4"

```

chỉ có thể trả 304 theo cache/revalidation rules **khi authentication/authorization của request được xử lý đúng**; validator không thay quyền. Với HEAD, client không có body để parse, nhưng headers vẫn có thể chứa nhạy cảm như `Set-Cookie` hoặc `Location` và cần chính sách redaction.

## 15. Khi secret đã lộ vào URL/log/error: xử lý sự cố

Nếu token thật đã xuất hiện trong access logs, support ticket hoặc response lỗi, **không đủ chỉ sửa code để các request tương lai không lặp lỗi**. Secret cũ có thể vẫn còn hiệu lực và tồn tại trong nhiều bản sao.

### 15.1. Quy trình xử lý theo mức độ rủi ro

```mermaid
flowchart TD
    A["Phát hiện secret trong URL/log/error"] --> B["Xác minh loại secret, phạm vi và thời gian"]
    B --> C["Ngăn lộ tiếp: tắt capture/redact/sửa response"]
    C --> D["Thu hồi/rotate/invalidate credential nếu phù hợp"]
    D --> E["Kiểm tra truy cập bất thường và tác động"]
    E --> F["Dọn bản sao logs, exports, tickets, traces theo policy"]
    F --> G["Kiểm thử canary, kiểm soát tái diễn, báo cáo sự cố"]
```

Đây là quy trình khái niệm, không thay thế chính sách incident response của tổ chức. Với môi trường thực, cần phối hợp chủ sở hữu hệ thống, an ninh và người có quyền quản lý credential/logs.

### 15.2. Phân loại secret trước khi thu hồi

| Loại bị lộ | Biện pháp khẩn cấp có thể cần | Lưu ý |
|---|---|---|
| Bearer access token | Revoke nếu hỗ trợ, giảm lifetime hoặc chặn token; điều tra usage | JWT self-contained có thể chưa bị chặn tức thì nếu resource server chỉ verify cục bộ |
| Refresh token | Thu hồi token family/session theo issuer policy, kiểm tra reuse | Rotation/reuse detection có thể ảnh hưởng các sessions liên quan |
| API key | Rotate/revoke key, kiểm tra quota/audit, cập nhật services | Cần rollout an toàn không tạo outage không cần thiết |
| Session ID | Invalidate session ở server, rotate ID, kiểm tra login events | Xóa cookie trong browser **chưa đủ** nếu session ID vẫn hoạt động |
| Password / Basic credential | Đổi/reset password, vô hiệu hóa credential cũ, kiểm tra reused accounts | Có thể ảnh hưởng nhiều hệ thống nếu password dùng chung |
| OAuth authorization code | Hết hạn/one-time, xác minh không bị đổi trái phép, bảo vệ callback | PKCE giảm nguy cơ code interception khi verifier vẫn bí mật |
| Signed URL | Revoke/hạ TTL nếu hỗ trợ, thay object permission/key theo policy | File đã tải về có thể còn bản sao ngoài hệ thống |
| Reset/verification link | Invalidate one-time token, cấp link mới, kiểm tra kết quả action | Link scanners/forwarding cũng có thể kích hoạt truy cập |

Không chia sẻ raw token bị lộ trong kênh incident response rộng rãi. Dùng **secret reference an toàn**, fingerprint có policy và request ID để trao đổi.

### 15.3. Dừng nguồn rò trước, sau đó xử lý bản sao

Các nguồn thường gặp:

1. Application code ghép token vào URL.
2. Gateway access log ghi raw query.
3. Framework debug capture headers/body.
4. APM tự collect HTTP URLs, exception metadata hoặc request payload.
5. Error handler phản chiếu input sai vào `detail`.
6. Client analytics gửi raw `location.href`.
7. Shell/CI logs in command line chứa secret.
8. Support tickets/export traces không được redact.

Nếu chỉ xóa một bản log mà **nguồn vẫn tiếp tục ghi**, secret mới sẽ xuất hiện ngay. Nếu chỉ sửa code nhưng không xem log archives/exports, bản sao cũ vẫn có thể còn.

### 15.4. Xóa logs cần theo đúng policy, không xóa bừa bằng script

Log systems có thể có:

- Hot storage và long-term archive.
- Replication, backups, snapshot, object storage.
- Security audit retention hoặc legal holds.
- Bản xuất cho SIEM, ticketing hoặc vendor support.

Xử lý phải theo quy trình có thẩm quyền, tránh phá hủy bằng chứng cần cho điều tra. **Thu hồi credential** thường quan trọng hơn việc cố xóa sạch một secret đã bị copy ở mọi nơi nếu điều đó không khả thi.

### 15.5. Kiểm tra lạm dụng sau khi lộ

Tìm trong telemetry an toàn:

- Credential/key ID hoặc principal đã được xác minh có hoạt động bất thường không.
- Địa chỉ nguồn/môi trường mới, route nhạy cảm hoặc quyền cao bất thường.
- Mẫu API call sau thời điểm token bị lộ.
- Thay đổi dữ liệu, payment, token issuance hoặc session creation đáng ngờ.
- Credential bị dùng sau logout/revocation hay không.

Không làm hành động “gửi token thật tới một service kiểm tra token online” ngoài trust boundary để điều tra. Điều đó tự tạo thêm một lần lộ.

### 15.6. Chính sách monitoring không nên làm lộ tiếp

Một alert:

```text
[SECURITY] Token leaked:
  Authorization: Bearer <ACTUAL_TOKEN>
```

vô tình phát tán credential tới email, chat ops hoặc phone notifications. Nên báo:

```text
[SECURITY] Credential exposure detected
credentialType=access_token
source=gateway_access_log
requestId=req-8f0d2a
severity=high
secretValue=[REDACTED]
```

Alert nhận diện incident bằng reference an toàn để người có thẩm quyền xử lý qua hệ thống chuyên trách.

## 16. Kiểm thử tự động: secret phải biến mất khỏi mọi bề mặt không được phép

### 16.1. Ma trận kiểm thử các nguồn rò

| Nơi đưa canary giả | Quan sát cần kiểm tra | Tiêu chí đạt |
|---|---|---|
| Query `?access_token=CANARY` | CDN/gateway/app access logs | Không có raw canary |
| Query `?api_key=CANARY` | WAF logs, cache diagnostics | Không có raw canary |
| Path `/session/CANARY` | Route logs/APM span | Route template hoặc dữ liệu đã loại bỏ |
| URL userinfo `user:CANARY@host` | HTTP client exceptions, shell/logs | Không ghi nguyên userinfo |
| Fragment `#token=CANARY` | Browser analytics/console | Không gửi raw fragment |
| Header `Authorization: Bearer CANARY` | Client/server/gateway traces | Credential được loại bỏ trước export |
| Header `authorization` chữ thường | Case-insensitive redaction | Không bị bỏ qua vì chữ hoa/thường |
| Header `Proxy-Authorization` | Proxy logs/CONNECT diagnostics | Không lộ Basic/Negotiate material |
| Request `Cookie: session=CANARY` | Access logs, APM | Không lộ session ID |
| Response `Set-Cookie: session=CANARY` | Response logs/traces | Không lộ cookie mới cấp |
| Login form `password=CANARY` | Request-body logger | Không ghi raw password |
| OAuth token form `refresh_token=CANARY` | AS/app logs | Không ghi refresh token |
| OAuth callback `code=CANARY` | Redirect logs, Referer, analytics | Không lộ code qua các bề mặt được kiểm tra |
| Signed URL query `signature=CANARY` | Cache/click tracking/export | Không lộ capability |
| JWT claim nhạy cảm trong error | 401 body, debug logs | Không phản chiếu token/claim nhạy cảm |
| Endpoint lỗi 500 | Response body, exception logs | Không có stack trace/secret |
| 403 cross-tenant | Body và request trace | Không lộ owner/email/object fields của user khác |
| 407 proxy challenge | Response body và proxy logs | Không lộ proxy secret |
| HTML error do gateway | Body + Content-Type | Không phản chiếu raw query/header |
| 302 redirect | Location header | Không nhét origin token vào URL khác |
| 204/304/HEAD | Response handling | Không parse body không có; không lộ headers |
| Retry/refresh vòng lặp | Logs ở nhiều attempts | Không lặp ghi token ở bất kỳ attempt nào |
| Broken TLS | Error report/stack metadata | Không dump credential để debug |
| cURL verbose/trace test | CI logs/artifacts | Chỉ xuất dữ liệu đã được làm sạch trong sandbox |

Canary phải **không phải credential thật**. Tests cần quyền đọc các sinks được kiểm chứng và tránh tự tạo bản sao canary không được phép trong production.

### 16.2. Test phản hồi lỗi không phản chiếu dữ liệu đầu vào

Ví dụ client giả gửi:

```http
GET /v1/orders/812?access_token=FAKE-CANARY-011 HTTP/1.1
Host: api.example.test
Authorization: Bearer FAKE-CANARY-011

```

Response không được chứa:

```text
FAKE-CANARY-011
```

trong body hoặc headers. Các nội dung khác có thể phụ thuộc API contract; **401** với challenge hợp lệ hoặc **400** để từ chối credential truyền sai vị trí có thể là chính sách hợp lý. Tránh giả định hệ thống buộc phải trả cùng status cho mọi loại input.

### 16.3. Test percent-encoding và aliases

Một secret có thể bị encode:

```text
token=FAKE-CANARY-011
%74%6F%6B%65%6E=FAKE-CANARY-011
access_token=FAKE%2DCANARY%2D011
AccessToken=FAKE-CANARY-011
```

Bộ lọc ở một tầng có thể đọc raw query, tầng khác đọc query đã decode. Cần áp dụng canonicalization/allowlist **ở đúng ranh giới dữ liệu** và kiểm thử các dạng tên trường được contract cho phép, không để attacker vượt sanitizer chỉ bằng encoding.

Không nên log raw input như “fallback” khi parse lỗi; chính các request malformed có thể chứa secret và payload injection.

### 16.4. Test cấu trúc lồng nhau

Body:

```json
{
  "login": {
    "user": "alice",
    "credentials": {
      "password": "FAKE-CANARY-011",
      "refreshToken": "FAKE-CANARY-011"
    }
  }
}
```

Regex chỉ kiểm tra key `password` ở cấp top-level có thể bỏ sót nested fields. Hãy giới hạn logging ở **business event schema allowlist**, thay vì cố “xóa tất cả key nhạy cảm” khỏi một JSON arbitrary.

### 16.5. Test phản hồi 401/403/404 không lộ việc tài nguyên tồn tại

Giả sử Bob gửi request với token hợp lệ nhưng order 812 thuộc Alice. Một lỗi:

```json
{"detail":"order 812 exists and is owned by alice@example.test"}
```

là thông tin không cần thiết; API nên trả phản hồi **theo policy che giấu** như generic 403/404 mà không lộ email người khác.

Không cố bảo đảm **mọi** API đều phải trả 404: lựa chọn 403 hay masked 404 phụ thuộc contract/threat model. Nhưng bất kể status, **không phản chiếu dữ liệu riêng** ngoài quyền.

### 16.6. Kiểm tra thay đổi trong monitoring pipeline

Khi nâng cấp logging library, gateway, HTTP SDK hoặc APM agent:

1. Re-run canary tests.
2. Kiểm tra các span attributes/headers mới được instrument.
3. Kiểm tra thay đổi access log format hoặc default capture.
4. Kiểm tra debug flags và production environment profile.
5. Kiểm tra error handlers ở nhánh 4xx/5xx/timeout.
6. Kiểm tra sample/export/retention ở log collector.
7. Đánh giá token claims/headers mới của feature vừa bổ sung.

Không vì tất cả tests application pass mà bỏ qua gateway/CDN/telemetry regression.

### 16.7. Phân loại coverage theo HTTP response lifecycle

```text
Request construction:
  URL/query/header/body chứa gì?

Transport:
  TLS, proxy CONNECT, redirect, retries?

Ingress:
  gateway/WAF access log ghi gì?

Application:
  auth filter, controller, exception, debug log?

Response:
  status, WWW-Authenticate, Location, Set-Cookie, body?

Observation:
  APM, tracing, metrics, SIEM, ticket export?

Retention:
  backup, archive, access rights, incident process?
```

Một thiết kế an toàn cần **kiểm tra từ đầu đến cuối**; chặn lỗi ở controller không đủ nếu ingress đã ghi raw request trước khi controller chạy.

## 17. Bài tập tình huống

### A — API key trong query qua HTTPS

```http
GET /v1/usage?api_key=<SECRET_API_KEY> HTTP/1.1
Host: api.example.test

```

**Hỏi:** Vì sao HTTPS vẫn chưa đủ để bảo vệ key? Cần sửa ở đâu?

### B — Token trong path thay query

```http
GET /session/<SECRET_SESSION_ID>/profile HTTP/1.1
Host: app.example.test

```

**Hỏi:** Đổi token từ query sang path có loại bỏ nguy cơ logging không?

### C — Mật khẩu trong URL userinfo

```text
https://alice:<PASSWORD>@api.example.test/v1/orders
```

**Hỏi:** Vì sao cách xây URL này nguy hiểm ngay cả khi origin dùng TLS?

### D — Fragment có access token

```text
https://app.example.test/callback#access_token=<TOKEN>
```

**Hỏi:** Fragment có được gửi nguyên vào request-target HTTP không? Nếu không thì token có hoàn toàn an toàn không?

### E — OAuth Authorization Code callback

```http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=<ONE_TIME_CODE>&state=<STATE>
```

**Hỏi:** Có thể cấm mọi `code` trong query mà không ảnh hưởng OAuth Authorization Code Flow không? Cần bảo vệ ngoại lệ này thế nào?

### F — Code đã xử lý nhưng URL vẫn còn

```text
Browser đang ở /callback?code=<CODE>&state=<STATE>.
Ứng dụng đã đổi code thành công nhưng không redirect về URL sạch.
Trang tải third-party analytics.
```

**Hỏi:** Những nguy cơ gì còn tồn tại?

### G — Signed URL được chia sẻ

```text
https://files.example.test/download/812?expires=...&signature=<SIGNED_CAPABILITY>
```

**Hỏi:** Đây có thể được xem là credential không? Vì sao không nên gửi link đầy đủ vào ticket?

### H — Reset link và email scanner

```text
User nhận một link reset-password.
GET link tự đổi mật khẩu ngay khi mở.
Email security scanner tự truy cập link trước user.
```

**Hỏi:** Có vấn đề gì với thiết kế kích hoạt side effect chỉ bằng GET?

### I — JWT đã ký

```text
JWT compact = header.payload.signature.
Payload chứa email và role của user.
Logger lưu nguyên JWT vì cho rằng "đã mã hóa".
```

**Hỏi:** Cách hiểu đó có đúng không?

### J — Authorization ở header

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

**Hỏi:** Đặt token trong header đã bảo đảm nó không bị log chưa?

### K — Logger case-sensitive

```text
Sanitizer chỉ xóa "Authorization".
Request dùng header "authorization".
```

**Hỏi:** Vì sao đây là một lỗ hổng redaction?

### L — Logging toàn bộ query vì muốn debug

```text
WARN HTTP request failed:
  url=https://api.example.test/search?access_token=<TOKEN>&q=...
```

**Hỏi:** Có thể thay log này bằng thông tin nào vẫn giúp chẩn đoán?

### M — Cookie không xuất hiện trong request URL

```http
Cookie: __Host-session=<SID>
Set-Cookie: __Host-session=<NEW_SID>; Secure; HttpOnly; Path=/
```

**Hỏi:** Request/response header logging có thể làm lộ phiên không?

### N — HttpOnly cookie và XSS

```text
Session cookie có HttpOnly.
Ứng dụng ghi Set-Cookie vào browser network trace export.
Trace gửi cho bên không được quyền.
```

**Hỏi:** HttpOnly có bảo vệ session ID trong trace không?

### O — Basic authentication là Base64

```http
Authorization: Basic <BASE64_USER_PASSWORD>
```

**Hỏi:** Tại sao không được log header này dù nó không hiển thị plaintext password?

### P — Proxy Basic credential

```http
CONNECT api.example.test:443 HTTP/1.1
Proxy-Authorization: Basic <PROXY_PASSWORD_BASE64>
```

**Hỏi:** HTTPS tới origin có tự bảo vệ proxy password gửi trong CONNECT qua HTTP proxy plaintext không?

### Q — 401 phản chiếu raw Bearer

```json
{
  "title": "Unauthorized",
  "detail": "Token <ACCESS_TOKEN> expired",
  "status": 401
}
```

**Hỏi:** Nên sửa body lỗi và challenge ra sao?

### R — 403 tiết lộ owner

```json
{
  "detail": "Order 812 is owned by bob@example.test"
}
```

**Hỏi:** Vì sao thông điệp này nguy hiểm khi Alice không có quyền xem order?

### S — 500 chứa stack trace và secret

```text
java.lang.IllegalArgumentException: JWT <TOKEN> invalid
at AuthFilter.java:91
AUTH_SIGNING_SECRET=<SECRET>
```

**Hỏi:** Điều gì không nên có trong response 500 và public logs?

### T — Bearer 401 và WWW-Authenticate

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json

{"title":"Unauthorized","status":401}
```

**Hỏi:** Thiếu thành phần gì đối với HTTP authentication framework?

### U — 407 của forward proxy

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0

```

**Hỏi:** Client có được dùng Orders API Bearer access token để đáp lại `Proxy-Authenticate` không?

### V — 429 được gửi kèm thông tin tài khoản

```json
{
  "title": "Too Many Requests",
  "apiKey": "<SECRET_API_KEY>",
  "billingAccount": "private-account"
}
```

**Hỏi:** Response lỗi cần giữ/bỏ trường nào?

### W — APM tự thu thập query

```text
Span:
  http.url=https://api.example.test/v1/users/123?token=<TOKEN>
  http.status_code=401
```

**Hỏi:** Thay những trường nào bằng metadata an toàn hơn?

### X — CORS không cho JS đọc response

```text
Gateway đã trả HTTP 401.
Response thiếu CORS allow-origin phù hợp.
Browser JS chỉ thấy TypeError: Failed to fetch.
```

**Hỏi:** Có thể nói chắc request chưa đến gateway không? Có nên log raw token để debug?

### Y — Redirect chuyển token sang host khác

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect?access_token=<TOKEN>
```

**Hỏi:** Lỗi thiết kế là gì? Có nên auto-follow redirect?

### Z — 304 với dữ liệu Alice đã cache

```text
Alice từng nhận order 812 và cache body.
Alice mất quyền truy cập.
Server trả 304 chỉ vì ETag khớp.
```

**Hỏi:** Vì sao ETag không thay kiểm tra quyền?

### AA — Canary test chỉ kiểm tra một header

```text
Test xác nhận Authorization đã được redact.
Không test Cookie, Set-Cookie, X-API-Key, Location hoặc request body.
```

**Hỏi:** Vì sao chưa thể kết luận hệ thống an toàn?

### AB — Redact bằng regex sau khi đã gửi log ra cloud

```text
App log nguyên Authorization sang external collector.
Batch job 24 giờ sau mới mask token trong file export.
```

**Hỏi:** Vì sao biện pháp này quá muộn?

### AC — Secret lộ trong ticket hỗ trợ

```text
Một nhân viên dán cURL -v output với Bearer token thật vào ticket.
Sau đó xóa token khỏi nội dung ticket.
```

**Hỏi:** Chỉ xóa dòng khỏi ticket đã đủ chưa?

### AD — Credential lộ trong log archive

```text
API key thật được ghi ở access log và backup.
Key vẫn còn hiệu lực 90 ngày.
Code đã được sửa để không ghi key nữa.
```

**Hỏi:** Cần làm gì với key và bản sao cũ?

### AE — Client truyền password bằng POST body

```http
POST /login HTTP/1.1
Content-Type: application/x-www-form-urlencoded

username=alice&password=<PASSWORD>
```

**Hỏi:** POST body có tự bảo vệ password khỏi gateway/APM logs không?

### AF — Đổi từ query sang custom header

```text
Trước: GET /usage?api_key=<SECRET>
Sau:   GET /usage với X-API-Key: <SECRET>
Gateway vẫn log tất cả request headers.
```

**Hỏi:** Thiết kế đã giải quyết trọn vẹn rò rỉ chưa?

### AG — Body bị cắt giữa response

```text
GET /orders/812 nhận status 200.
Mới nhận nửa body thì connection reset.
HTTP client dump toàn bộ error context gồm Authorization.
```

**Hỏi:** Lỗi transport có biện minh cho việc ghi credential vào log không?

### AH — Request ID từ client chứa newline

```text
X-Request-ID: user-value-with-CRLF-and-fake-log-line
Application ghi nguyên giá trị vào audit log.
```

**Hỏi:** Có rủi ro gì ngoài lộ token?

### AI — Hash secret làm correlation ID

```text
Logger ghi SHA256(accessToken) cho mỗi request.
Token có entropy thấp và dùng nhiều ngày.
```

**Hỏi:** Vì sao hash không tự bảo đảm an toàn? Lựa chọn thay thế là gì?

### AJ — Browser gửi raw href vào analytics

```javascript
analytics.track("page_view", { href: window.location.href });
```

**Hỏi:** Điều gì có thể xảy ra ở trang callback OAuth/reset-password?

### Đáp án và diễn giải

1. **A:** HTTPS bảo vệ đường truyền, nhưng query có thể vào history, access logs, proxy/CDN, analytics và cache diagnostics. Chuyển key sang header theo contract và **redact mọi tầng**.
2. **B:** Không. Path vẫn nằm trong request-target và có thể được log, cache, chia sẻ. Session ID nên đi qua session cookie/cơ chế được phép, không nằm trong path.
3. **C:** Userinfo có thể lộ trong history, process arguments, logs và URL được chia sẻ. Dùng authentication mechanism riêng qua TLS và secret storage, không đưa password vào URI.
4. **D:** Fragment thường **không được gửi trong HTTP request-target**, nhưng browser JS/history, XSS, extension, screenshots và copy link vẫn có thể làm lộ token. Không tự dùng fragment làm secret store.
5. **E:** OAuth Authorization Code Flow có thể trả code qua query callback như một **ngoại lệ protocol**. Bảo vệ bằng PKCE, state, one-time/short-lived code, redirect URI validation, HTTPS, URL cleanup và log redaction.
6. **F:** Code/state có thể còn trong address bar/history, analytics/third-party scripts hoặc Referrer tùy policy; chuyển về URL sạch sau khi xử lý và không ghi callback query tại ingress.
7. **G:** Signed URL có thể là **bearer capability**. Ai có link có thể truy cập trong TTL/scope. Không đưa link đầy đủ vào ticket; giới hạn method/resource/expiry và redaction.
8. **H:** Link scanners/prefetchers có thể tự truy cập GET. GET không nên thực hiện side effect không mong muốn; tách trang xác nhận và hành động POST/flow hợp lệ.
9. **I:** Sai. Signed JWT JWS thường chứa payload Base64URL **đọc được**, chữ ký không mã hóa. Không log token nguyên văn; không đưa claims nhạy cảm không cần thiết vào token.
10. **J:** Chưa. HTTP headers cũng có thể bị debug logger, gateway/APM hoặc TLS terminator ghi lại. Header giảm rủi ro riêng của URL nhưng vẫn cần TLS và redaction.
11. **K:** HTTP field names **case-insensitive**. Redactor phân biệt chữ hoa/thường có thể bỏ sót `authorization` và làm lộ token.
12. **L:** Log route template, method, status, request ID, policy/error code và duration; không ghi raw URL/query/headers/body.
13. **M:** Có. `Cookie` chứa session ID đang dùng, `Set-Cookie` có thể chứa ID mới cấp. Cả hai đều cần redaction.
14. **N:** Không. HttpOnly hạn chế JS đọc cookie, không che nó trong network trace hoặc export đã chứa headers. Cần kiểm soát dữ liệu trace và thu hồi phiên nếu lộ.
15. **O:** Basic dùng Base64 encoding, không encryption. Giá trị đó có thể decode và tái sử dụng password; phải được bảo vệ như secret.
16. **P:** Không. TLS tới origin chỉ được thiết lập **sau CONNECT**; nếu chặng client–proxy HTTP plaintext, Basic có thể lộ ở chặng đó.
17. **Q:** Không phản chiếu token; trả lỗi ngắn, status 401, `WWW-Authenticate: Bearer ...` với error code phù hợp, request ID an toàn và cache controls.
18. **R:** Lộ việc order tồn tại/owner/email của Bob cho Alice. Dùng generic 403 hoặc masked 404 theo policy, không tiết lộ thông tin ngoài quyền.
19. **S:** Không gửi stack trace, raw token, signing secret, đường dẫn/source internals hoặc DB credentials ra public response. Internal logs cũng phải redact secrets.
20. **T:** Thiếu `WWW-Authenticate` challenge; theo HTTP semantics, 401 của HTTP authentication framework phải có challenge phù hợp.
21. **U:** Không. 407 là proxy challenge; credential riêng của proxy theo scheme/trust được cấp mới hợp lệ. Orders API Bearer token có audience/purpose khác.
22. **V:** Bỏ raw API key và dữ liệu billing riêng. Giữ status 429, message an toàn, có thể `Retry-After` và request ID theo contract.
23. **W:** Thay raw `http.url` có query bằng route template/method/status/server name phù hợp; không thu thập header Authorization, chỉ ghi `auth.scheme=Bearer` nếu được phép.
24. **X:** Không. Gateway có thể đã xử lý và trả HTTP 401 nhưng browser CORS không expose. Kiểm tra CORS/network/gateway logs bằng metadata an toàn, không log token.
25. **Y:** Location đã mang token sang origin khác; rủi ro lộ query/credential. Không auto-follow mù; bỏ secret khỏi redirect hoặc dùng signed URL hạn chế nếu contract cần.
26. **Z:** ETag/304 chỉ nói về representation/cache validation, không cấp quyền. Server/cache phải tuân thủ authentication/authorization hiện tại và cô lập principal.
27. **AA:** Chưa. Session ID, API key, redirect Location, body và proxy credential là các kênh lộ độc lập. Test allowlist/redaction end-to-end.
28. **AB:** Quá muộn vì external collector đã giữ/có thể sao chép secret. Cần **không thu thập hoặc redact tại nguồn/trước export**, sau đó retention/access controls.
29. **AC:** Không chắc. Ticket có revisions, attachments, notifications hoặc backups. Cần thông báo đội bảo mật, revoke token nếu còn giá trị, kiểm tra access và xử lý bản sao theo policy.
30. **AD:** Rotate/revoke key còn hiệu lực, xem usage bất thường, ngăn lộ mới, xử lý logs/backups/exports theo incident response và retention policy.
31. **AE:** Không. POST body có thể bị log bởi gateway, framework hoặc APM. Vẫn cần TLS, redaction và policy không thu thập body nhạy cảm.
32. **AF:** Chưa. Dù key không còn trong URL, gateway vẫn ghi header `X-API-Key`. Cần sửa log policy và test redaction qua toàn bộ đường đi.
33. **AG:** Không. Transport failure có thể không có status/response hoàn chỉnh; không biện minh dump Authorization. Log exception type/status/route/request ID an toàn.
34. **AH:** Có nguy cơ **log injection/forgery**, phá cấu trúc log và làm sai audit. Giới hạn format/length, escape/sanitize hoặc tạo request ID mới ở trusted ingress.
35. **AI:** Hash có thể bị brute-force nếu secret entropy thấp, còn fingerprint ổn định liên kết hành vi. Ưu tiên request ID ngẫu nhiên, key ID an toàn hoặc HMAC fingerprint có policy khi thực sự cần.
36. **AJ:** Raw `window.location.href` có thể chứa code/state/reset token hoặc fragment, gửi chúng sang analytics vendor. Gửi route/page name đã chuẩn hóa, không raw href.

## 18. Checklist tránh lộ thông tin xác thực

### Vị trí truyền và quản lý credential

1. **Không đưa Bearer/access/refresh token vào URL query hoặc path** của API nghiệp vụ.
2. **Không đưa password vào URL userinfo** hoặc command line.
3. **Không coi fragment là nơi giữ secret an toàn:** JS/history/copy link vẫn có thể đọc nó.
4. **Dùng Authorization theo đúng API contract**; không gửi token sai audience/origin.
5. **Dùng custom API key header chỉ theo contract** và bảo vệ key như secret.
6. **Dùng Cookie/Set-Cookie với scope phù hợp**; không đưa session ID vào URL.
7. **Không gửi refresh token tới resource API hoặc proxy**, chỉ token endpoint được phép.
8. **Đánh giá ngoại lệ OAuth code trong query callback:** PKCE/state/HTTPS/one-time/short lifetime và log redaction.
9. **Đánh giá reset/verification links:** one-time, expiry, no-referrer và tránh GET side effect.
10. **Signed URL là bearer capability:** hạn chế resource/method/TTL và không chia sẻ nguyên link.
11. **POST body không tự bí mật:** không log password/client_secret/refresh_token.
12. **Dùng TLS được xác minh ở mọi trust boundary**, kể cả proxy hop cần bảo vệ.
13. **Không tắt certificate/hostname verification** để xử lý lỗi mạng/auth.

### Logging và observability

14. **Không dump nguyên HTTP request/response object** trong application logs.
15. **Không log raw URI/query/fragment** của trang/callback nhạy cảm.
16. **Dùng route template thay full path** khi có dữ liệu cá nhân hoặc secret.
17. **Allowlist event fields:** method, route, status, duration, request ID, mã lỗi an toàn.
18. **Redact request headers:** Authorization, Proxy-Authorization, Cookie, X-API-Key và custom headers.
19. **Redact response headers:** Set-Cookie, Location có credential và token-bearing headers.
20. **Redact body:** password, refresh token, client_secret, code_verifier, OTP và dữ liệu nhạy cảm.
21. **Case-insensitive header filtering** và kiểm thử query aliases/encoding/nested structures.
22. **Không log raw JWT** dù nó đã được ký; payload có thể đọc được.
23. **Không dùng raw token làm correlation ID**; cân nhắc fingerprint có policy nếu bắt buộc.
24. **Kiểm soát debug/TRACE và exception serialization** trước khi bật production diagnostics.
25. **Sanitize logs để tránh injection**, nhưng nhớ escaping không thay redaction.
26. **Kiểm soát APM/trace attributes và baggage**; không tự gửi secret xuyên services.
27. **Kiểm tra gateway, proxy, CDN, WAF, app và downstream logs** chứ không chỉ controller.
28. **Giới hạn access/retention/export logs**, backups và SIEM theo policy.
29. **Dùng canary giả để kiểm thử redaction**, không dùng token production.

### Lỗi HTTP và response

30. **HTTP status phải là nguồn xử lý chính**, không dựa vào body `"status"`.
31. **401 của HTTP auth có WWW-Authenticate challenge phù hợp**; body không cần raw credential.
32. **403 thiếu quyền không tiết lộ owner/tenant/PII**; cân nhắc masked 404 khi phù hợp.
33. **407 dùng Proxy-Authenticate/Proxy-Authorization** và bảo vệ secret của proxy.
34. **429/503 có thể dùng Retry-After** nhưng không lộ API key/quota/account nhạy cảm.
35. **500 không chứa stack trace, SQL string, env var hay signing key** trong public response.
36. **Problem Details nên có type/title/status/requestId an toàn**, không raw token/secret.
37. **Không phản chiếu raw `Authorization`, `Cookie` hoặc request body vào error_description/detail**.
38. **Đọc Content-Type thực nhận**, không giả định `Accept: application/json` buộc mọi gateway lỗi trả JSON.
39. **Tuân thủ HEAD/204/304 không có response content**; không parse body không tồn tại.
40. **Không dùng ETag/304 thay auth hoặc phục vụ dữ liệu cache của principal khác**.

### Browser, redirect, vận hành và ứng cứu

41. **Trên browser, không gửi raw `location.href` vào analytics** ở callback/reset page.
42. **Áp dụng Referrer-Policy thích hợp** nhưng không coi nó là giải pháp duy nhất.
43. **Dọn URL callback sau khi xử lý** bằng redirect/replaceState, đồng thời chặn logging trước đó.
44. **Kiểm tra redirect scheme/host/port/audience**, không forward credential ngoài phạm vi.
45. **CORS không ngăn rò secret trong URL/log**, không thay server authorization.
46. **Phân biệt HTTP 401/403/407 với lỗi TLS/DNS/timeout** trước khi debug.
47. **Giải phóng response stream** khi xảy ra 401/403/407 để tránh cạn connection pool.
48. **Không retry POST/PATCH chỉ vì mất response**, dùng idempotency/reconciliation theo contract.
49. **Khi phát hiện lộ: chặn nguồn, revoke/rotate/invalidate credential**, kiểm tra usage bất thường.
50. **Xử lý logs, exports, tickets, backups theo incident policy**, không giả định xóa một dòng là hết rủi ro.
51. **Kiểm thử lại khi nâng cấp instrumentation/gateway/framework**, vì default capture có thể đổi.
52. **Giám sát bằng request ID và mã sự kiện an toàn**, không đưa secret thật vào alert.

### 18.1. Bảng nhớ nhanh

```text
URL query/path/userinfo:
    Không để credential thường trú ở đó.
    OAuth callback/signed URL là ngoại lệ có contract và bảo vệ riêng.

Authorization / Cookie / Proxy-Authorization:
    Header không phải URL, nhưng vẫn phải bảo vệ và redact.

Request/response body:
    Không tự được che trong logs vì dùng POST hoặc HTTPS.

401 / 403 / 407 / 500 error:
    Trả status, challenge khi cần, mã lỗi và request ID an toàn;
    không phản chiếu raw token, cookie, password hoặc stack trace.

Log/APM/trace:
    Thu thập allowlist metadata; không dump raw URL, headers, body.

Khi credential đã lộ:
    Không chỉ sửa source; cần revoke/rotate, audit và xử lý bản sao.
```

**Kết luận:** Đưa thông tin xác thực vào **URL** tạo nhiều kênh rò rỉ qua browser history, referrer, logs, proxy/CDN, analytics, cache và redirect, ngay cả khi kết nối dùng HTTPS. Chuyển credential sang **`Authorization`, cookie hoặc body** theo API contract giúp tách nó khỏi request-target, nhưng **headers/body cũng phải được bảo vệ khỏi logging và chuyển sai đích**. Một phản hồi lỗi an toàn sử dụng **HTTP status, challenge phù hợp, mã lỗi và request ID đã chuẩn hóa**, không phản chiếu token, session ID, password hoặc stack trace. Với OAuth callback, reset link hoặc signed URL vốn có giá trị nhạy cảm trong URI, cần **thời hạn ngắn, ràng buộc mục đích, one-time/PKCE khi thích hợp, URL cleanup và redaction ngay tại ingress**. Sự an toàn phải được kiểm chứng **trên toàn hành trình HTTP request–response**, qua client, proxy, gateway, application, cache, logs và telemetry — và khi secret đã lộ, phải xử lý cả **credential đang còn hiệu lực lẫn những bản sao đã phát tán**.
