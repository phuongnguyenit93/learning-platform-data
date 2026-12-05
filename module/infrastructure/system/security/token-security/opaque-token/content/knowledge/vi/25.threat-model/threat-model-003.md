# Token theft: mô hình đe dọa đánh cắp opaque access token trong OAuth 2.0

**Token theft (đánh cắp token)** là tình huống một bên không được phép lấy được token hoặc khả năng sử dụng token của OAuth 2.0 từ client, đường truyền, hệ thống lưu trữ, log, proxy hoặc môi trường chạy. Với **bearer access token**, việc nắm được nguyên chuỗi credential còn hiệu lực có thể đủ để kẻ tấn công trình bày nó với **Resource Server (RS)** và thực hiện request trong phạm vi token được cấp. Với **refresh token**, rủi ro có thể kéo dài hơn: kẻ tấn công có thể cố yêu cầu **Authorization Server (AS)** cấp access token mới nếu refresh credential và các điều kiện ràng buộc bị xâm phạm.

**Opaque access token** giảm việc để lộ trực tiếp claims trong chuỗi token và có thể được AS vô hiệu hóa thông qua token store. Tuy vậy, **opaque không đồng nghĩa chống đánh cắp hoặc chống replay**. Bất kỳ ai sao chép được bearer opaque token có thể thử dùng chính chuỗi đó như với một bearer JWT. AS/RS phải kết hợp **TLS, lưu trữ bí mật, scope và audience giới hạn, token expiration, token introspection RFC 7662, revocation RFC 7009, cache có giới hạn và sender-constrained token** khi cần.

Bài học thuộc chương **Threat model**, chủ đề trực tiếp **Token theft**, của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: hiểu cơ chế opaque access token trong OAuth 2.0, so sánh với JWT và cách Resource Server xác minh qua introspection; từ đó thiết kế quản lý scope, audience, thời hạn, thu hồi, caching và chịu lỗi an toàn. Bài trình bày mô hình đối thủ và tài sản, các đường token bị lộ, điều kiện khai thác, hậu quả, phòng ngừa, phát hiện, xử lý sự cố và kiểm thử end-to-end. Đây là tài liệu **phòng thủ**; các giá trị token trong ví dụ chỉ là placeholder, không phải credential thật.

## 1. Cần bảo vệ tài sản nào?

Trước khi liệt kê kỹ thuật đánh cắp, cần phân loại credential và những quyền mà chúng đại diện. Một hệ OAuth có thể có nhiều chuỗi bí mật cùng tồn tại nhưng **không cùng vai trò**.

| Tài sản | Nơi thường xuất hiện | Kẻ tấn công có thể đạt được điều gì? | Biện pháp trọng tâm |
|---|---|---|---|
| **Opaque access token (AT)** | Client token manager, `Authorization` request header, AS token store | Gọi API như bên trình bày token nếu AT là bearer, còn active và đúng quyền | Không để lộ, TTL phù hợp, scope/audience hẹp, introspection và revocation |
| **Refresh token (RT)** | Client/BFF secure storage, token endpoint request | Xin AT mới khi RT/client/grant còn hợp lệ; có thể kéo dài khả năng truy cập | RT rotation/reuse detection hoặc sender constraint, hạn vòng đời và thu hồi family |
| **Client secret/private key** | Confidential client, KMS/secret manager, CI | Xác thực với AS, có thể xin token mới theo grant/quyền client | Least privilege, bảo vệ secret, rotate/disable khi compromise |
| **DPoP private key** | Client keystore | Tạo proof cho DPoP-bound token nếu có AT liên quan | Không export key tùy tiện, kiểm soát chức năng ký, revoke khi compromise |
| **mTLS private key/certificate** | PKI, workload keystore | Chứng minh danh tính TLS/sender cho token có binding | Bảo vệ khóa, xác minh certificate và rotation |
| **Authorization code/PKCE verifier** | Authorization flow ngắn hạn | Có thể ảnh hưởng tới đổi code lấy token nếu các điều kiện khác bị xâm phạm | PKCE S256, exact redirect URI, one-time code, bảo vệ state |
| **Session cookie** | Browser/BFF | Chiếm phiên ứng dụng hoặc gọi BFF, không nhất thiết lấy được OAuth AT | `HttpOnly`, `Secure`, `SameSite`, CSRF/XSS controls, session rotation |
| **Token metadata và audit** | AS token store, introspection, log | Lộ subject/client/scope/audience; nếu chứa raw token có thể tạo khả năng replay | Không lưu raw bearer tùy tiện, phân quyền, encryption và redaction |

**Không đánh đồng AT, RT, ID token và session cookie.** ID token dùng cho ngữ cảnh xác thực OpenID Connect, **không nên được Resource Server chấp nhận thay OAuth access token**. RT dùng ở token endpoint, không phải trong `Authorization: Bearer` để gọi API.

### 1.1. Quyền của token là giới hạn đầu tiên của tác động

Kẻ đánh cắp AT `aud=orders-api`, `scope=orders:read` chỉ có thể sử dụng trong phạm vi mà API chấp nhận token đó. Nếu API thực thi audience, scope, tenant/object authorization đúng, token không tự cho phép gọi `payments-api` hoặc viết đơn hàng.

Ngược lại, nếu RS chỉ kiểm tra `active:true` rồi bỏ qua audience/scope/object-level policy, cùng một token bị lộ có thể gây hậu quả lớn hơn nhiều. **Blast radius không chỉ phụ thuộc giá trị token; nó phụ thuộc quyền được cấp và cách mọi RS thực thi quyền.**

## 2. Đối thủ và khả năng của họ

Một threat model cần chỉ ra **kẻ tấn công đã có quyền tiếp cận ở đâu**, thay vì mặc định “attacker kiểm soát toàn bộ mạng”.

| Đối thủ / bối cảnh | Khả năng | Không nên tự giả định |
|---|---|---|
| Người không có quyền đọc log | Xem log/trace bị chia sẻ sai, tìm credential bị ghi nguyên | Họ cũng có client secret hoặc private key |
| Kẻ chạy JavaScript qua XSS | Đọc dữ liệu web có thể truy cập và thực hiện request trong origin bị xâm phạm | Đọc được cookie `HttpOnly` hoặc khóa phần cứng không export |
| Browser extension độc hại | Có thể truy cập dữ liệu theo quyền extension và bề mặt trình duyệt | Mọi extension có quyền truy cập tương tự |
| Malware trên máy client | Có thể đọc bộ nhớ/file hoặc lạm dụng key API tùy quyền OS | TLS bảo vệ token khỏi chính môi trường client bị xâm nhập |
| Insider hoặc người bị lộ quyền CI | Đọc cấu hình, secret, output job, artifacts theo quyền hiện có | Họ tự động có quyền administrator của AS |
| Người kiểm soát proxy/telemetry | Thấy header/body sau TLS termination nếu cấu hình cho phép | Họ cần bẻ TLS để lấy dữ liệu đã giải mã ở proxy |
| Kẻ chặn mạng không có TLS termination/key | Có thể thấy metadata mạng, thử can thiệp kết nối | Đọc được nội dung HTTPS được xác minh đúng |
| Bên tích hợp downstream bị xâm nhập | Có thể thu token mà upstream gửi nhầm, hoặc dùng credential nội bộ | Token đó đúng audience của mọi API khác |
| Kẻ gửi request không có token | Thử các giá trị token/endpoint hoặc gây tải | Có thể đoán opaque token sinh đúng CSPRNG đủ entropy |

### 2.1. Phân biệt ba mức chiếm quyền

1. **Chỉ lấy được chuỗi token:** nguy hiểm với Bearer, nhưng có thể chưa đủ với token sender-constrained.
2. **Lấy được token và private key/certificate tương ứng:** có thể vượt qua phần lớn phòng thủ sender constraint, cần revoke/rotate.
3. **Kiểm soát trực tiếp client runtime hoặc account/grant:** có thể dùng client hợp lệ để xin/gọi token mới; **chỉ đổi một AT** có thể không giải quyết được sự cố.

Phản ứng sự cố phải xuất phát từ **mức bằng chứng thực tế**; không tự động thu hồi toàn tenant khi mới thấy một lỗi `401`, nhưng cũng không chỉ revoke một AT nếu confidential client secret đã bị công khai.

## 3. Ranh giới tin cậy và đường đi của opaque token

```mermaid
flowchart LR
    U[User / Device] --> C[OAuth Client / BFF]
    C -->|Authorization grant / refresh| A[Authorization Server]
    A -->|Metadata / state| S[(Opaque Token Store)]
    A -->|Access token response| C
    C -->|Authorization: Bearer AT| G[API Gateway / Proxy]
    G --> R[Resource Server]
    R -->|Authenticated introspection request| A
    A -->|active, aud, scope, exp, cnf| R
    G -.->|Redacted telemetry| L[(Logs / Traces)]
    R -.->|Redacted telemetry| L
    C -.->|Potential leakage if unsafe| L
```

Các **trust boundary** cần vẽ rõ:

- **Client → AS:** credential của client, authorization code/PKCE hoặc RT được AS kiểm tra; token response là dữ liệu nhạy cảm.
- **Client → Gateway/RS:** bearer token đi qua header; gateway/RS phải bảo vệ token khi nhận và forward.
- **Gateway → RS:** xác thực hop nội bộ và bảo vệ identity context; không tin header do Internet client tự gán.
- **RS → AS introspection:** RS xác thực riêng; token cần kiểm tra ở form body; AS giới hạn caller và metadata.
- **AS → Token store:** quyền đọc/ghi trạng thái token, grant/revoke, key fingerprint và metadata nhạy cảm.
- **Mỗi service → Logs/Observability:** đây thường là **đường sao chép token ra hệ khác**, cần redaction ở mọi lớp.

### 3.1. Token thường xuất hiện ở nhiều điểm hơn dự kiến

```text
OAuth token endpoint response
    -> client memory / session storage
    -> HTTP client interceptor
    -> Authorization header
    -> proxy / gateway
    -> RS middleware
    -> AS introspection body
    -> logs / traces / debug dump / incident capture  [PHẢI LOẠI BỎ RAW TOKEN]
```

Khi đánh giá token theft, chỉ kiểm tra “token có được mã hóa trong database không?” là chưa đủ. **Từng điểm sao chép** là một bề mặt rò rỉ cần owner, policy và test riêng.

## 4. Token theft, token replay và token forgery khác nhau

| Thuật ngữ | Diễn giải | Ví dụ |
|---|---|---|
| **Token theft** | Credential hoặc khả năng sử dụng credential bị truy cập trái phép | Access token lọt vào log mà người lạ đọc được |
| **Replay** | Credential/proof đã có được dùng lại trong request mới | Cùng Bearer AT được gửi từ môi trường khác |
| **Token forgery** | Tạo token không được AS phát hành nhưng cố làm RS chấp nhận | RS sai quy trình xác minh, chấp nhận chuỗi tự tạo |
| **Token substitution** | Dùng token đúng cho ngữ cảnh khác để vượt policy | Token audience A bị API B chấp nhận |
| **Session hijack** | Chiếm phiên ứng dụng, có thể không lấy được AT trực tiếp | Cookie BFF bị đánh cắp hoặc session bị lạm dụng |
| **Refresh token replay** | RT đã consumed/được dùng lại để xin token | RT1 bị gửi sau khi AS cấp RT2 |
| **Key compromise** | Private key/secret của client hoặc sender constraint bị lộ | DPoP private key bị export trái phép |

**Opaque token có entropy mạnh bảo vệ trước forgery/guessing**, nhưng không tự ngăn token theft hoặc replay sau khi chuỗi bị lộ. **Introspection bảo vệ hiệu lực**, còn **DPoP/mTLS bảo vệ sender**, scope/audience giới hạn quyền. Chúng là các lớp khác nhau.

## 5. Những đường đánh cắp phổ biến và biện pháp phòng ngừa

| Bề mặt | Đường lộ credential | Hệ quả | Kiểm soát ưu tiên |
|---|---|---|---|
| **Browser JavaScript** | XSS, dependency bị xâm nhập, extension đọc vùng lưu | Lộ AT/RT hoặc lạm dụng phiên | CSP, output encoding, dependency hygiene, BFF khi phù hợp |
| **Browser storage** | Local/session storage có thể truy cập bởi script trong origin | Token bị đọc khi XSS xảy ra | Tránh lưu RT dài hạn ở JS khi có kiến trúc an toàn hơn; tối thiểu hóa lifetime |
| **URL/query/fragment** | Token xuất hiện ở history, log, analytics, referer | Sao chép credential ngoài đường bảo vệ | Không đặt Bearer AT/RT trong URL; dùng Authorization header |
| **Reverse proxy/API gateway** | Ghi toàn bộ headers hoặc request body vào log | Lộ hàng loạt token | Central redaction, mTLS nội bộ, hạn quyền đọc telemetry |
| **Application log/exception** | `logger.info(req.headers)`, crash dump hoặc debugging | Secret tồn tại trong log lâu hơn token | Allowlist trường log, structured logging, scanner regression |
| **HTTP client instrumentation** | APM/HAR/tracing tự thu thập header | Token chuyển đến SaaS/vendor khác | Redact ở SDK và agent, tắt capture payload nhạy cảm |
| **CI/CD và environment** | Script in env var, artifact, job log | Lộ client credential, RT hoặc token build | Secret manager, output masking, least privilege |
| **Mobile/desktop** | Backup không bảo vệ, thiết bị compromise, debug log | Token bị lấy từ local storage/runtime | OS keystore, device integrity, short AT, RT protection |
| **Backend/BFF** | Memory dump, SSRF request có credential, dependency compromise | Lộ AT/RT/service credential | Egress allowlist, service isolation, secret manager, no token forward |
| **AS token store** | Lưu raw token làm DB/Redis key, backup bị đọc | Raw AT/RT lộ trên diện rộng | HMAC/fingerprint lookup, RBAC, encryption và backup controls |
| **Service-to-service** | Forward bearer token sang service không đúng audience | Credential bị lộ và có thể bị tái sử dụng | Audience enforcement, token exchange, hạn chế forwarding |
| **Support/incident process** | Gửi HAR, ảnh chụp request hoặc log không redacted | Token phát tán qua ticket/chat | Redaction trước export, retention, quyền truy cập hạn chế |

Không nên xem bảng này là danh sách mọi kỹ thuật tấn công. Nó là **bảng kiểm tra điểm lưu/chuyển token** để review kiến trúc và ưu tiên kiểm soát theo bối cảnh thực tế.

## 6. Bearer token bị lộ qua HTTP header và logging

### 6.1. Luồng chuẩn

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

Header `Authorization` là nơi gửi Bearer AT phổ biến theo RFC 6750. **Nó không tự mã hóa token**. HTTPS/TLS bảo vệ request khi truyền, nhưng sau TLS termination, thành phần nhận request có thể truy cập token. Nếu proxy log nguyên header, nội dung log trở thành **bản sao credential**.

**Ví dụ log không được phép:**

```text
INFO GET /orders/123 Authorization: Bearer AT1-SENSITIVE-SECRET
```

**Thay bằng log có kiểm soát:**

```text
INFO request_id=req-123 auth_scheme=Bearer
     token_fingerprint=<server-side-HMAC>
     audience_match=true scope_match=true decision=allow
```

Chỉ log fingerprint khi có mục đích điều tra chính đáng và quyền truy cập thích hợp; không gửi raw AT/RT, client secret, DPoP proof hoặc private key vào metrics.

### 6.2. Vì sao redaction ở một tầng là chưa đủ?

```text
Client SDK -> Load Balancer -> Gateway -> Service Mesh -> API -> APM
                          |               |
                       Access log      Trace payload
```

Nếu gateway đã mask token nhưng APM của API vẫn thu `req.headers.authorization`, bí mật tiếp tục bị lộ. Checklist phải bao phủ:

- HTTP access/error log của từng proxy.
- Structured log của ứng dụng và exception serializer.
- Tracing span attributes, baggage và diagnostic context.
- Monitoring dashboard, support export và hệ thống lưu log bên thứ ba.
- Request/response body ở token và introspection endpoints.

**Không chỉ xóa chuỗi `Bearer` và giữ phần credential phía sau.** Redaction phải bao phủ toàn bộ giá trị header, body field `token`/`refresh_token`/`client_secret` và các trường bí mật liên quan.

## 7. Token trong URL, Referrer và lịch sử trình duyệt

Một thiết kế nguy hiểm:

```text
GET https://api.example.test/orders?access_token=<opaque-access-token>
```

Token trong URL có thể xuất hiện ở access log, browser history, URL preview, analytics và các điểm quan sát khác. RFC 6750 có mô tả phương thức truyền token qua query trong những điều kiện giới hạn nhưng **khuyến nghị tránh nếu có cách an toàn hơn**. Với API mới, ưu tiên `Authorization: Bearer ...`.

### 7.1. Redirect và Referrer

Nếu một trang có token trong URL rồi điều hướng sang website khác hoặc tải tài nguyên bên thứ ba, các thành phần xử lý request, lịch sử, hoặc thông tin referrer có thể tạo đường rò tùy **Referrer-Policy**, trình duyệt và cách tải nội dung. Không dựa vào giả định “Referrer sẽ luôn bị che” để đặt credential trong URL.

**Hạn chế URL leakage tại nguồn:** không đưa bearer token vào path/query/fragment cho API request; tránh chia sẻ mã chẩn đoán chứa token trong ticket/email; kiểm tra redirect URI và không forward credential tới redirect target ngoài allowlist.

### 7.2. Redirect không có nghĩa tự forward Authorization header

Hành vi của HTTP client khi redirect có thể khác nhau. Một số thư viện bảo vệ header nhạy cảm khi chuyển origin, nhưng **không dựa duy nhất vào hành vi mặc định của thư viện**. Thiết kế nên:

1. Chỉ định host/origin được phép nhận token.
2. Không chuyển `Authorization` sang redirect khác origin hoặc đích chưa được tin cậy.
3. Giới hạn số redirect và kiểm tra lại destination.
4. Test HTTP client, SDK và gateway thật theo từng phiên bản.

Một access token có audience đúng **không được gửi bừa bãi** đến mọi URL mà client nhận được.

## 8. Browser: XSS, extension, token storage và BFF

### 8.1. Lưu token trong JavaScript-accessible storage

Trong Single Page Application (SPA), nếu AT/RT được lưu ở nơi JavaScript cùng origin truy cập được, một XSS thành công có thể **đọc hoặc sử dụng credential** tùy quyền chạy script.

| Cách lưu | Điểm mạnh | Hạn chế cần hiểu |
|---|---|---|
| JavaScript memory | Không tự nằm trong persistent storage, mất khi reload | XSS đang chạy vẫn có thể đọc/điều khiển app |
| `sessionStorage` | Vòng đời thường theo tab/session | JavaScript cùng origin có thể đọc; không chống XSS |
| `localStorage` | Dễ tái dùng qua reload | Persist lâu, JavaScript cùng origin có thể đọc |
| `HttpOnly` session cookie cho BFF | JavaScript không đọc được **giá trị cookie**; OAuth tokens có thể ở server | Cần CSRF/session controls; XSS vẫn có thể gửi request qua app |
| OS/device secure storage | Bảo vệ khóa/token tốt hơn file plaintext tùy nền tảng | Malware/compromised runtime vẫn là rủi ro |

**`HttpOnly` không có nghĩa chống mọi hậu quả XSS.** Script độc hại có thể tạo request trong phiên đã được browser xác thực. BFF làm giảm khả năng **trực tiếp trích xuất OAuth token** từ JavaScript nhưng vẫn cần bảo vệ nghiệp vụ và session.

### 8.2. BFF (Backend for Frontend)

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backend for Frontend
    participant A as Authorization Server
    participant R as Resource Server
    B->>F: Session cookie (HttpOnly, Secure)
    F->>A: OAuth code exchange / refresh theo policy
    A-->>F: AT / RT lưu phía server
    F->>R: Authorization: Bearer opaque AT
    R->>A: Introspection theo cấu hình RS
    A-->>R: active / aud / scope / exp
    R-->>F: Response
    F-->>B: Kết quả ứng dụng
```

Mô hình này hạn chế việc browser trực tiếp giữ AT/RT, nhưng tạo các trách nhiệm:

- BFF phải bảo vệ session cookie, chống **CSRF** khi dùng cookie authentication, kiểm soát SameSite phù hợp.
- Token/RT ở server phải nằm trong storage và log được bảo vệ.
- BFF vẫn có thể bị lạm dụng khi XSS/chiếm session cho phép gọi API qua BFF.
- Authorization trên **đối tượng nghiệp vụ** vẫn phải được RS kiểm tra.

Không trộn **CSRF** và **token theft** thành một: CSRF có thể làm browser gửi request với cookie mà attacker **không biết giá trị token**; token theft liên quan credential bị đọc hoặc khả năng sử dụng bị chiếm. Biện pháp phòng ngừa bổ sung cho nhau.

### 8.3. PKCE có chặn token theft không?

**PKCE S256** bảo vệ authorization code flow trước việc authorization code bị chặn/đổi ở một số bối cảnh. Nó **không trực tiếp khóa Bearer AT** sau khi token đã được phát hành. Một attacker lấy AT trong log không cần biết `code_verifier` để dùng AT.

Để giảm token theft, cần thêm bảo vệ lưu trữ/vòng đời, audience/scope, revocation và sender constraint nếu phù hợp.

## 9. Mobile, desktop và backend workload

### 9.1. Mobile/desktop

Các rủi ro cần xem xét:

- Token/RT nằm trong file cấu hình, cache hoặc backup dễ đọc.
- Debug build in toàn bộ `Authorization` hoặc token response.
- Thiết bị bị chiếm quyền, malware có quyền truy cập bộ nhớ/keystore API.
- Ứng dụng giả mạo deep link/redirect nhận nhầm callback.
- Copy/paste credential vào công cụ support hoặc QA.

Biện pháp: dùng OS keystore/keychain phù hợp, cấu hình deep link/redirect đúng, không hard-code secret, giới hạn log ở release build, AT lifetime hợp lý và RT rotation/sender constraint theo AS policy.

**Không có secure storage nào bảo đảm an toàn nếu toàn bộ thiết bị/runtime đã bị chiếm quyền.** Cần kết hợp xác minh trạng thái client/session và khả năng thu hồi.

### 9.2. Backend/daemon

Confidential client thường giữ **client secret/private key** và có thể xin AT theo `client_credentials`. Một backend bị xâm nhập có thể không cần đánh cắp AT đang tồn tại: nó có thể cố dùng **client credential** để xin **AT mới**.

Do đó:

1. Bảo vệ client credential bằng secret manager/KMS/HSM phù hợp.
2. Giới hạn scope/audience ở **client registration và token issuance policy**.
3. Không cấp cho mọi workload cùng một client secret hoặc token dùng toàn hệ.
4. Hạn egress và forwarding `Authorization` khi gọi service khác.
5. Khi client credential bị lộ, **rotate/disable credential và xử lý AT/grant đã cấp**, không chỉ revoke một AT.

### 9.3. CI/CD và scripting

Không truyền token thật dưới dạng tham số command line, ghi vào shell history, đính vào log của job hoặc file artifact có quyền chia sẻ rộng. Nếu công cụ bắt buộc nhận credential, ưu tiên secret injection an toàn và cấu hình không echo; kiểm tra kết quả telemetry redaction. Một “token dành cho môi trường test” vẫn là credential cần bảo vệ nếu có quyền trên dữ liệu hoặc hạ tầng.

## 10. Opaque token so với JWT khi bị đánh cắp

| Tiêu chí | Opaque access token | JWT access token |
|---|---|---|
| Chuỗi token có claims đọc được? | Thường không; metadata ở AS/token store | Payload thường có thể base64url-decode, **không mặc định mã hóa** |
| Khi raw Bearer token bị lộ | Attacker có thể replay nếu còn hợp lệ | Attacker cũng có thể replay nếu còn hợp lệ |
| Cách RS xác minh thông thường | Introspection RFC 7662 / cơ chế state check đáng tin | Chữ ký, issuer, audience, expiry, profile và policy |
| Thu hồi trước `exp` | AS có thể chuyển `active:false` ở store, nhưng RS cache có thể trễ | Cần denylist/epoch/short TTL/introspection hoặc thiết kế tương đương để có revoke nhanh |
| Lộ thông tin trong token string | Thường thấp hơn nếu secret ngẫu nhiên không chứa claims | JWT payload có thể tiết lộ claims nếu được đọc |
| Sender constraint | Có thể dùng DPoP/mTLS với metadata từ AS | Cũng có thể dùng DPoP/mTLS với claims/binding theo profile |
| Bảo vệ lớn nhất trước replay | Không phải “opaque” tự thân; cần secret hygiene và PoP khi cần | Tương tự; chữ ký hợp lệ không ngăn raw JWT bị replay |

**JWT có chữ ký không có nghĩa JWT được mã hóa.** Đồng thời, “opaque” không chứng minh bí mật được sinh đúng CSPRNG; nếu secret dễ đoán, attacker có thể đoán token mà không cần đọc log.

### 10.1. Token format không được quyết định bằng số dấu chấm

Resource Server không nên tự chọn nhánh xác thực chỉ vì chuỗi có ba phần ngăn dấu chấm. Token format, issuer và profile phải theo **hợp đồng AS–RS**. Không để một opaque token được chấp nhận như JWT hoặc ngược lại để né các bước kiểm tra bắt buộc.

## 11. CSPRNG, entropy và bí mật trong token store

Một opaque bearer token thường được sinh từ **CSPRNG** có entropy cao. Ví dụ 32 byte ngẫu nhiên cho khoảng **256 bit entropy**, sau đó mã hóa Base64URL để truyền qua HTTP. **Base64URL không tạo thêm entropy**; nó chỉ là biểu diễn.

```text
random_secret = CSPRNG(32 bytes)
access_token  = BASE64URL_NOPAD(random_secret)
```

Không dùng `user_id + timestamp`, bộ đếm hoặc hash các giá trị dễ đoán để thay thế nguồn ngẫu nhiên mạnh.

### 11.1. Không lưu raw bearer token làm khóa Redis tùy tiện

Vì key/value của KV store có thể xuất hiện trong backup, giám sát hoặc debug, AS có thể dùng lookup key:

```text
lookup_key = "at:v3:" + HEX(
    HMAC_SHA256(K_lookup, "access-token:" || access_token)
)
```

AS giữ `K_lookup` trong secret manager, không đặt cùng quyền với người đọc token store. Metadata record có thể chứa client, subject, scope, audience, `exp`, trạng thái, grant ID và sender binding.

**HMAC lookup key giúp tránh lưu raw token tại store nhưng không ngăn raw token bị lộ từ client/header/log.** Nếu user biết nguyên token, người đó không cần phá HMAC để trình bày nó với API. Nếu HMAC key/backup bị lộ, cần đánh giá riêng nguồn dữ liệu và incident scope.

### 11.2. Raw token và các dạng fingerprint

Fingerprint/HMAC giúp correlate sự kiện mà không log credential gốc. Cần:

- Domain separation giữa AT/RT/loại credential.
- HMAC key rotation có thời gian hỗ trợ key cũ nếu token còn sống.
- Không gắn fingerprint với thông tin cá nhân không cần thiết trong dashboard.
- Không dùng fingerprint như Bearer credential mới hoặc làm bằng chứng token đang active.

Nếu token bị thu hồi, **đừng làm nó sống lại** khi restore backup trước thời điểm revoke. Cần retention/version/epoch hoặc cơ chế recovery tương ứng.

## 12. Scope, audience và tenant là hàng rào khi token bị đánh cắp

Giả sử AS cấp AT1 cho Orders Portal:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000000
}
```

Một bên lấy được AT1 vẫn phải bị giới hạn:

| Request | Điều kiện | Kết quả an toàn |
|---|---|---|
| `GET /orders/123` của tenant được phép | AT active, aud/scope và quyền object đều đạt | Có thể cho phép, dù cần theo dõi rủi ro theft |
| `POST /orders/123` yêu cầu `orders:write` | AT chỉ `orders:read` | 403/`insufficient_scope` khi phù hợp |
| Gọi Payments API | `aud=orders-api`, không có `payments-api` | Từ chối token sai audience |
| Đọc đơn hàng tenant khác | AT active nhưng subject không có quyền object | Từ chối |
| Dùng RT trong API `Authorization` | Credential không đúng loại mục đích | Từ chối |
| AT bị AS revoke trước `exp` | Introspection mới `active:false` | Từ chối |

**Một token bị đánh cắp không tự trở thành “admin token”**. Nhưng nếu RS bỏ qua audience/scope/object authorization, hệ quả theft có thể nặng hơn nhiều. Không chỉ dựa vào scope `orders:read` để cho phép đọc **mọi đơn hàng**, vì **scope không thay thế tenant/object-level authorization**.

### 12.1. Không tự forward Bearer AT qua nhiều microservice

Nếu frontend API nhận token với `aud=frontend-api` rồi gọi `payments-api`, việc forward nguyên token đến Payments là sai thiết kế khi audience không cho phép. Nếu cần delegation, dùng token exchange RFC 8693 hoặc on-behalf-of flow được AS hỗ trợ; AS cấp token mới cho resource đích với actor, subject và quyền được kiểm soát.

Nguy cơ token theft còn nằm ở **mỗi nơi token bị forward thêm**. Giảm số điểm chạm token cũng giúp giảm bề mặt rò rỉ.

## 13. Sender-constrained token: giảm replay sau khi raw token bị lộ

**Sender-constrained access token** ràng buộc token với khóa hoặc chứng thư mà client phải chứng minh quyền sở hữu ở request hiện tại.

| Cơ chế | Bằng chứng ngoài token | Binding đáng tin | Khi attacker chỉ có chuỗi token |
|---|---|---|---|
| **Bearer thuần** RFC 6750 | Không có proof-of-possession bắt buộc | Không có sender binding | Có thể replay nếu token còn active và đúng quyền |
| **DPoP** RFC 9449 | Signed JWT proof, gắn method/URI/token/nonce theo profile | `cnf.jkt` / public JWK thumbprint | Không tạo được proof bằng khóa của client nếu không có private key |
| **mTLS-bound token** RFC 8705 | Client certificate được xác minh trong kết nối TLS | `cnf["x5t#S256"]` / certificate thumbprint | Không xác thực được bằng cert/private key đã bind |

### 13.1. DPoP với opaque token

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <opaque-dpop-bound-access-token>
DPoP: <signed-proof-jwt-for-this-request>
```

RS phải kiểm tra proof signature/JWK, `htm`, `htu`, `iat`, `jti`, `ath` và nonce nếu được yêu cầu, rồi so JWK thumbprint với `cnf.jkt` do AS công bố qua introspection hoặc một cơ chế tin cậy tương đương. **Có proof ký đúng nhưng không khớp token cũng phải từ chối**.

### 13.2. mTLS-bound access token

```http
GET /inventory/items HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <opaque-mtls-bound-access-token>
```

Với mTLS-bound token, header có thể vẫn là `Bearer`, nhưng RS phải kiểm tra **chứng thư client của kết nối hiện tại** khớp `cnf["x5t#S256"]`. Nếu TLS terminate tại gateway, backend chỉ tin certificate/attestation được chuyển qua **kênh nội bộ được xác thực** và không thể bị Internet client giả mạo.

### 13.3. Giới hạn của sender constraint

- Attacker lấy **token và private key/cert** có thể vượt qua cơ chế ràng buộc.
- Malware hoặc XSS có quyền gọi **hàm ký** trong runtime hợp lệ vẫn có thể lạm dụng proof, dù key không export được.
- DPoP proof cũ vẫn có thể bị replay nếu RS bỏ kiểm tra `jti`/thời gian/nonce hoặc replay cache không nhất quán đa node.
- Một client hợp lệ có khóa vẫn có thể làm việc trái quyền nếu RS thiếu object authorization.
- **DPoP-bound token không được âm thầm hạ cấp sang `Authorization: Bearer`** để tránh lỗi triển khai.

Sender constraint giảm **một lớp nguy cơ replay**, không bảo đảm an toàn khi chính client/runtime đã bị chiếm quyền hoàn toàn.

## 14. Refresh token theft có hậu quả khác access token theft

Một AT thường có hạn ngắn và audience/scope cụ thể. RT có thể sống lâu hơn và **được dùng để xin AT mới**, nên khi RT bị lộ, việc chỉ đợi AT cũ `exp` có thể không đủ.

### 14.1. Ví dụ RT rotation

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant S as RT Family Store
    participant X as Suspicious Request
    C->>A: Refresh RT1 hợp lệ
    A->>S: Atomic consume RT1, issue RT2/AT2
    S-->>A: Commit
    A-->>C: AT2 + RT2
    X->>A: Trình bày RT1 lần nữa
    A->>S: Phát hiện RT1 đã consumed
    S-->>A: Reuse signal
    A->>S: Revoke current RT family theo policy
    A-->>X: invalid_grant hoặc lỗi phù hợp
```

Theo OAuth 2.0 Security BCP (RFC 9700), public client dùng RT phải có biện pháp chống replay phù hợp, như **refresh token rotation hoặc sender-constrained RT**. Khi RT đã consumed bị dùng lại, AS có thể không xác định ngay đâu là client hợp lệ và đâu là attacker; **revoke family** là một biện pháp giảm rủi ro theo policy.

### 14.2. Replay signal cũng có thể xuất phát từ race ở client

Hai tab hoặc BFF instance dùng RT1 cùng lúc có thể tạo reuse signal mà không có attacker. Tuy vậy, không vì giả thuyết “chắc do race” mà **tắt replay detection**. Cần:

- Client single-flight theo session/grant.
- AS atomic compare-and-swap/rotation, không cho RT1 tạo nhiều RT2 hợp lệ.
- Audit correlation ID và family generation.
- Chính sách điều tra/khôi phục khi family bị khóa.

**Refresh timeout là tình huống khó:** AS có thể đã consumed RT1 và cấp RT2 nhưng response bị mất; client retry RT1 mù quáng có thể bị xem là reuse. Cần recovery protocol phù hợp AS, không tự thêm reuse grace kéo dài vô hạn.

### 14.3. Chỉ revoke AT có đủ không?

Nếu attacker còn **RT hợp lệ hoặc client credential** có thể xin AT mới, revoke một AT sẽ không dập được đường tấn công. Ngược lại, nếu chỉ xác nhận một AT xuất hiện trong log và RT/client credential được bảo vệ, có thể cần revoke chính AT và điều tra đường rò trước khi mở rộng phạm vi.

**Phạm vi thu hồi phải dựa trên bằng chứng**, không áp dụng một mức cho mọi sự kiện.

## 15. Resource Server xác minh token bị đánh cắp thế nào?

Với opaque AT, RS không nên cố suy trạng thái từ độ dài chuỗi hoặc hình dạng Base64URL. Một bearer token bị đánh cắp và một token hợp lệ từ client có thể **giống hệt nhau về mặt byte**; nếu không có sender constraint, RS không thể nhận biết chỉ bằng chuỗi token ai là người thực sự trình bày.

RS phải xác minh **token được phép sử dụng**, thường bằng RFC 7662 introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

Ở ví dụ trên:

- `Authorization: Basic ...` xác thực **Resource Server với AS**, không phải bearer token của người dùng.
- `token=...` chứa **credential đang được hỏi trạng thái** theo RFC 7662.
- `token_type_hint` chỉ là gợi ý tra cứu; không được tự chứng minh token là access token hợp lệ.
- AS phải xác thực/phân quyền caller introspection và giới hạn metadata được phép công bố.

### 15.1. Một introspection response khả dụng

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000000
}
```

**`active:true` chỉ xác nhận trạng thái theo AS tại thời điểm đánh giá**, không chứng minh token chưa từng bị đánh cắp. RS còn cần kiểm tra token type, issuer/AS đáng tin, audience, scope, thời hạn, sender constraint nếu có, tenant và object-level authorization. Trong RFC 7662, `active` là trường bắt buộc; `aud`, `scope`, `exp` và các metadata khác có thể tùy chọn theo chuẩn, nên hợp đồng AS–RS phải chỉ rõ các field cần cho policy API.

### 15.2. Token bị thu hồi

Sau khi AS thực thi trạng thái revoke, một truy vấn introspection mới có thể nhận:

```json
{"active": false}
```

AS không bắt buộc tiết lộ lý do token inactive; có thể do hết hạn, revoke, token không tồn tại hoặc thông tin không được phép công bố cho caller. RS phải từ chối sử dụng token đó và không lấy scope từ cache cũ để cho qua.

**`HTTP 200 {"active":false}` khác với HTTP 401 từ introspection endpoint.** HTTP 401 ở introspection có thể báo credential của **Resource Server** không được AS xác thực; nó không chứng minh bearer AT của client đã bị revoke.

### 15.3. Decision flow tại RS

```mermaid
flowchart TD
    A[Nhận request và Authorization header] --> B{Một credential đúng định dạng?}
    B -->|Không| C[Từ chối request / challenge]
    B -->|Có| D[Tra introspection hoặc cache còn hạn]
    D --> E{AS response / cache tin cậy?}
    E -->|Không, lỗi hạ tầng| F[Fail closed, lỗi dịch vụ]
    E -->|Có| G{active đúng boolean true?}
    G -->|Không| H[401 invalid_token khi phù hợp]
    G -->|Có| I{Token type, issuer, aud, exp, sender binding đúng?}
    I -->|Không| H
    I -->|Có| J{Scope endpoint đủ?}
    J -->|Không| K[403 insufficient_scope khi phù hợp]
    J -->|Có| L{Chủ thể có quyền object/tenant?}
    L -->|Không| M[Từ chối theo policy 403 hoặc 404]
    L -->|Có| N[Thực hiện request]
```

### 15.4. Pseudocode fail closed

```text
authorize_request(request, endpoint_policy):
    token = parse_single_bearer_or_required_sender_credential(request)
    if token absent_or_ambiguous:
        return DENY

    result = introspect_or_read_current_verified_cache(
        token,
        configured_trusted_issuer,
        resource_server_identity
    )
    if result.transport_error or result.as_error:
        return SERVICE_UNAVAILABLE  # Không tự coi token active.

    metadata = result.body
    if metadata.active is not boolean true:
        return INVALID_TOKEN
    if not token_type_and_sender_binding_match(metadata, request):
        return INVALID_TOKEN
    if not audience_matches_exactly(metadata.aud, endpoint_policy.audience):
        return INVALID_TOKEN
    if not expiry_and_grant_policy_valid(metadata):
        return INVALID_TOKEN
    if not scope_contains_required_permissions(metadata.scope):
        return INSUFFICIENT_SCOPE
    if not subject_may_access_requested_object(metadata, request):
        return FORBIDDEN
    return ALLOW
```

**Lưu ý:** đây chỉ là mô hình logic để thảo luận, không phải parser/validator production. Authorization header lặp, HTTP/2, JSON schema, TLS và DPoP proof phải được xử lý bởi thành phần được kiểm thử.

## 16. Cache introspection và cửa sổ sử dụng token bị đánh cắp

Một RS có thể cache `active:true` để giảm round-trip tới AS. Khi token bị revoke, AS đã cập nhật nguồn trạng thái nhưng RS vẫn có thể dùng cache dương trước đó.

```mermaid
sequenceDiagram
    autonumber
    participant X as Bên giữ token bị lộ
    participant R as Orders API
    participant C as Introspection Cache
    participant A as Authorization Server
    X->>R: Authorization: Bearer AT1
    R->>A: Introspect AT1
    A-->>R: active=true, exp, aud, scope
    R->>C: Cache active=true trong TTL hợp lệ
    Note over A: AT1 bị thu hồi vì lộ credential
    X->>R: Gửi lại AT1
    R->>C: Cache lookup
    C-->>R: Có thể vẫn active=true khi TTL chưa hết
    R->>A: Introspect sau TTL / invalidation
    A-->>R: active=false
    R-->>X: 401 invalid_token
```

### 16.1. TTL dương phải bị chặn bởi `exp`

```text
positive_cache_ttl =
    min(policy_cache_ttl, max(0, token_exp - current_time))
```

Ví dụ cache policy 20 giây:

| Thời gian AT còn lại | Positive cache tối đa theo ví dụ | Hệ quả |
|---|---|---|
| 300 giây | 20 giây | Có cửa sổ trễ revoke tối đa theo cache, nếu không có invalidation |
| 8 giây | 8 giây | Không cho cache vượt `exp` |
| 0 giây | 0 giây | Không được tiếp tục dùng active cache |
| Đã hết hạn | 0 giây | AT không hợp lệ theo expiration |

Đây là công thức thực hành khi response có `exp` đáng tin và clock được đồng bộ. Nếu AS không cung cấp `exp`, RS cần TTL an toàn theo policy và hợp đồng metadata; **không cache vô hạn**. TTL còn chịu tác động clock skew, replication và nhiều tầng cache.

### 16.2. Các điểm làm chậm thu hồi

- AS chỉ ghi revoke ở một replica hoặc trạng thái grant chưa đồng bộ.
- Gateway và RS có nhiều cache dương độc lập.
- Event invalidation thất lạc hoặc tới sai thứ tự.
- Token store được restore từ snapshot trước revoke.
- Request đã được xác minh và đang xử lý khi lệnh revoke xảy ra.

**Không thể cam kết “thu hồi ngay lập tức trên toàn hệ thống” chỉ từ một lệnh `DEL` hay `status=REVOKED`**. Phải có **revocation-to-denial SLO** đo ở API thật.

### 16.3. Phối hợp push invalidation

Khi cần thu hồi nhanh hơn TTL, AS/token-state service có thể phát sự kiện invalidation. Sự kiện phải:

1. Được xác thực từ nguồn tin cậy và có revision/sequence chống event cũ ghi đè event mới.
2. Chỉ rõ phạm vi token, client, grant hoặc epoch để tránh invalidation nhầm tenant.
3. Có retry/recovery khi consumer tạm lỗi.
4. Không chứa raw AT/RT/secret.
5. **Không thay hoàn toàn TTL hữu hạn**; cần fallback khi event thất lạc.

## 17. Phân biệt lỗi xác thực với lỗi hạ tầng

Một client thấy `401` chưa chắc token bị đánh cắp; một AS timeout cũng chưa chứng minh token inactive. Gộp mọi lỗi thành “token theft” tạo false positive và dễ gây **logout storm**.

| Điều xảy ra | Diễn giải phù hợp | Hành động |
|---|---|---|
| RS trả `401`, `invalid_token` | Token không được chấp nhận; có thể expired/revoked/sai issuer/aud | Client xử lý giới hạn, theo dõi dấu hiệu bất thường |
| RS trả `403`, `insufficient_scope` | Token có thể active nhưng thiếu quyền | Không tự refresh để nâng scope |
| RS trả `403`/`404` theo object policy | Không đủ quyền trên dữ liệu cụ thể | Không coi là bằng chứng token bị lộ |
| AS introspection `200 {"active":false}` | AS không xác nhận token hoạt động | RS từ chối |
| AS introspection `401` | Credential/caller RS có thể không được AS chấp thuận | Điều tra cấu hình RS; không đánh dấu user token bị revoke |
| AS introspection `429/5xx/timeout` | Không có kết quả xác minh mới | Cache hợp lệ còn TTL hoặc fail closed, ví dụ `503` |
| Token endpoint `invalid_grant` | RT/grant bị AS từ chối; có thể expired/revoked/consumed | Ngừng dùng RT cũ; kiểm tra rotation và re-authorization |
| Token endpoint `invalid_client` | Client authentication bị từ chối | Kiểm tra secret/key/registration, không retry vô hạn |

Nếu RS không thể introspect token và không có cache đáng tin còn hạn, **không cho phép chỉ vì chuỗi token có dạng đúng**. Một lỗi dịch vụ như `503 Service Unavailable` phản ánh outage chính xác hơn `401 invalid_token` giả. Nhưng nếu token đã được xác minh là `active:false`, không được trả 503 để tránh từ chối.

## 18. Threat model theo STRIDE: ghi đủ cả đường mất bí mật và lạm dụng

**STRIDE** là một phương pháp đặt câu hỏi khi threat modeling, không phải bảng thay thế kiểm thử. Với token theft:

| Nhóm | Câu hỏi ở hệ OAuth opaque | Rủi ro liên quan |
|---|---|---|
| **Spoofing** | Có ai trình bày AT bị đánh cắp để giả client/subject không? | Bearer replay và chiếm quyền |
| **Tampering** | Có ai sửa token metadata, `active` hoặc identity header tại gateway không? | RS chấp nhận quyền không được AS cấp |
| **Repudiation** | Có đủ audit xác minh ai đã revoke và API nào chấp nhận token không? | Không thể điều tra/phân biệt incident |
| **Information disclosure** | AT/RT có lộ qua log, storage, header, URL hoặc debug dump không? | Token theft trực tiếp |
| **Denial of service** | Có ai dùng tín hiệu rủi ro giả để revoke hàng loạt user/client không? | Đăng xuất/khóa dịch vụ sai |
| **Elevation of privilege** | API có bỏ qua aud/scope/tenant khi AT bị replay không? | Vượt quyền được cấp |

### 18.1. Mô hình cây tấn công ở mức phòng thủ

```mermaid
flowchart TD
    G[Goal: sử dụng quyền API trái phép] --> A[Chiếm được credential hoặc khả năng gọi API]
    A --> B[Raw AT bị lộ]
    A --> C[RT hoặc client credential bị lộ]
    A --> D[Session/client runtime bị chiếm]
    B --> E{Bearer hay sender-constrained?}
    E -->|Bearer| F[Thử replay với API có aud phù hợp]
    E -->|DPoP/mTLS| H[Cần khóa hoặc quyền ký/chứng thư đúng]
    C --> I[Thử phát hành AT mới qua AS nếu grant còn hợp lệ]
    D --> J[Thử gọi API như phiên hợp lệ]
    F --> K[RS phải kiểm tra active/aud/scope/object]
    H --> K
    I --> K
    J --> K
    K --> L[Phòng thủ: bảo mật secret, PoP, revoke và monitor]
```

Cây này mô tả **điều kiện xảy ra sự cố và điểm đặt kiểm soát**, không phải chỉ dẫn thực hiện khai thác. Trong một assessment, cần bổ sung độ tin cậy của nguồn phát hiện, người sở hữu dữ liệu và đặc tính kỹ thuật của hệ đang dùng.

## 19. Đánh giá rủi ro: likelihood và impact phải tách riêng

Một **ma trận rủi ro** có thể giúp ưu tiên điều tra; giá trị bên dưới chỉ là minh họa, không phải thang chuẩn:

| Kịch bản | Khả năng xảy ra khi chưa có kiểm soát | Tác động tiềm năng | Kiểm soát giảm rủi ro |
|---|---|---|---|
| AT ngắn hạn lộ ở log nội bộ | Phụ thuộc quyền đọc log và tần suất capture | Có thể truy cập API trong TTL | Redaction, RBAC, short TTL, audience/scope, revoke |
| RT dài hạn nằm ở browser storage | Tăng nếu XSS/dependency compromise | Có thể xin nhiều AT, kéo dài xâm nhập | BFF hoặc bảo vệ storage, RT rotation/sender binding |
| AT và DPoP key cùng bị lộ | Thường cần compromise sâu hơn | Có thể tạo proof nếu key dùng được | Key isolation, revoke token/grant, client hardening |
| Secret client_credentials bị public | Phụ thuộc kênh lộ và cấp quyền client | Có thể xin AT mới cho tới khi vô hiệu secret | Rotate/disable secret, hạn quyền client, monitor issuance |
| Gateway bỏ audience check | Tùy policy và cách token bị lộ | Token bị dùng sai API, vượt blast radius | Exact audience enforcement, negative integration tests |
| Token store backup trước revoke được restore | Phụ thuộc recovery practices | Token đã revoke có thể hoạt động lại | Durable revocation log/epoch, restore validation |

**Không gán “cao/thấp” một cách chắc chắn khi chưa biết tài sản và kiểm soát thực tế.** Một AT chỉ có scope đọc dữ liệu công khai khác hẳn AT có scope thanh toán hoặc quản trị tenant.

### 19.1. Phạm vi cần đánh giá trong mỗi incident

Một cách đặt câu hỏi:

```text
Exposure:
  credential_type = AT / RT / client_secret / DPoP_key / mTLS_key / session
  verified_secret_exposed = yes / no / unknown
  first_possible_exposure = timestamp_or_unknown

Privilege:
  issuer, client_id, aud, scope, tenant, grant_id
  sender_binding = bearer / DPoP / mTLS
  remaining_lifetime / RT family lifetime

Propagation:
  token logged in additional systems?
  RS positive cache TTL?
  multi-region token store / replicas?

Response:
  smallest_sufficient_revocation_scope
  need_to_disable_new_issuance
  expected_revocation_to_denial_SLO
```

Những trường này không nên được biến thành dashboard chứa raw credential. Dùng fingerprint/ID được bảo vệ và hạn quyền truy cập.

## 20. Phát hiện token theft mà không thu thập thêm token

Phát hiện token theft thường dựa vào **nhiều nguồn bằng chứng**; chỉ IP hoặc User-Agent lạ chưa đủ để kết luận token đã bị đánh cắp.

### 20.1. Tín hiệu có độ tin cậy khác nhau

| Tín hiệu | Có thể cho thấy | Cần xác minh thêm |
|---|---|---|
| Credential thật được xác nhận nằm trong log/kho công khai | Secret bị lộ | Token còn active? Ai có thể đọc? Có RT/client secret liên quan? |
| RT đã consumed bị gửi lại | Replay hoặc race sau rotation | Single-flight, request ID, family generation, timeline |
| Một fingerprint AT xuất hiện từ nhiều ngữ cảnh bất thường | Có thể token bị sao chép | Proxy/NAT, load balancer, thiết bị hợp lệ, ràng buộc proof |
| DPoP `jti` trùng hoặc proof hash không khớp | Replay/proof lỗi | Replay cache consistency, client retry, key version |
| Client_credentials issuance tăng bất thường | Credential bị lạm dụng hoặc deploy lỗi | Client owner, release schedule, AS logs, aud/scope |
| Audience mismatch tăng mạnh | Client cấu hình sai hoặc token substitution attempts | Route/gateway policy, origin và client SDK |
| User báo phiên lạ / thiết bị mất | Khả năng mất quyền kiểm soát session | Xác thực report, khoanh vùng session/RT |
| Token query parameter xuất hiện trong logs | Thiết kế/call site làm lộ token | Xác định source và ngăn phát sinh thêm |

**Không thu raw token vào hệ phát hiện để tăng độ quan sát**. Phần lớn correlation có thể thực hiện bằng HMAC fingerprint, event ID, client ID đã phân quyền và metadata không nhạy cảm.

### 20.2. Khi nào cần cảnh báo?

Cảnh báo nên mô tả **tác động và mức chắc chắn**:

- **Confirmed token exposure:** chứng cứ có giá trị token thật bị lộ; cần containment ngay theo scope.
- **Suspected replay:** nhiều tín hiệu bất thường nhưng còn khả năng hợp lệ; điều tra, rate limit hoặc step-up theo policy.
- **Credential compromise:** client secret/private key bị lộ; ưu tiên chặn issuance mới và rotate.
- **Observation gap:** AS/RS/cache không thể xác minh tình trạng thu hồi trong SLO; đây cũng là sự cố cần xử lý.

Một detector chỉ dựa trên IP có thể gây false positive với VPN, carrier NAT và mobile roaming. Nếu detector tự revoke mọi token từ tín hiệu yếu, attacker còn có thể lợi dụng nó để gây **denial-of-service** cho người dùng khác.

## 21. Chuỗi ứng cứu: từ phát hiện tới API thực sự từ chối token

```mermaid
flowchart TD
    A[Nhận tín hiệu token theft] --> B{Xác thực nguồn và bằng chứng?}
    B -->|Chưa đủ| C[Theo dõi / hạn chế phù hợp / điều tra]
    B -->|Đủ| D[Liên kết fingerprint với AT, RT, grant, client]
    D --> E[Chọn phạm vi revoke nhỏ nhất đủ chặn rủi ro]
    E --> F[Commit revoke / disable issuer credential]
    F --> G[Invalidate cache và phát revision]
    G --> H[Kiểm chứng introspection mới inactive]
    H --> I[Kiểm chứng request qua RS / region bị từ chối]
    I --> J{Đạt SLO?}
    J -->|Không| K[Escalate / khắc phục propagation]
    J -->|Có| L[Điều tra root cause, cấp credential mới, audit]
```

### 21.1. Phạm vi hành động

| Bằng chứng | Phạm vi thường cân nhắc | Việc phải kiểm tra sau đó |
|---|---|---|
| Chỉ AT1 lộ, RT và client chưa có dấu hiệu ảnh hưởng | **Revoke AT1**, loại bỏ đường lộ | Introspection AT1 inactive và API từ chối |
| RT1 lộ/đã bị replay | Revoke RT family, cân nhắc AT từ grant | Không cấp RT/AT mới từ family, RS chặn AT liên quan theo policy |
| Client secret bị lộ | Disable/rotate credential, hạn chế AT/grant đã cấp | Không còn xin AT bằng secret cũ; AT cũ xử lý đúng scope |
| DPoP/mTLS private key bị lộ | Rotate key/cert, revoke token bound và grant liên quan khi cần | RS không chấp nhận proof/cert cũ theo policy |
| Thiết bị/session bị chiếm | Revoke session, RT family và AT theo mapping | Không dùng session cũ; có re-authorization an toàn |
| Compromise nhiều client/tenant được xác nhận | Revoke diện rộng theo phê duyệt và incident policy | Không khóa nhầm tenant ngoài phạm vi, xác minh qua nhiều region |

**Không có cascade tự động giống nhau ở mọi AS**. RFC 7009 định nghĩa token revocation; việc revoke RT có thể kéo theo AT từ cùng grant theo đặc tả/chính sách AS, nhưng cần kiểm chứng cụ thể. Không báo “tất cả AT đã revoke” chỉ vì đã thu hồi một RT.

### 21.2. Revocation endpoint RFC 7009

Ví dụ confidential client yêu cầu thu hồi một RT:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

AS phải xác thực client theo phương thức phù hợp, bảo đảm caller có quyền thu hồi và cập nhật state đáng tin. Theo RFC 7009, một yêu cầu hợp lệ có thể nhận **HTTP 200 kể cả khi token không tồn tại/đã bị vô hiệu**, tránh lộ token existence. **HTTP 200 ở revocation endpoint không chứng minh mọi RS/cache đã từ chối token**.

Risk engine/administration có thể dùng API nội bộ khác để revoke theo incident policy, nhưng phải có xác thực, phân quyền, audit, idempotency và giới hạn phạm vi.

### 21.3. Trạng thái pipeline nên theo dõi

```text
DETECTED
  -> EVIDENCE_VERIFIED
  -> REVOCATION_REQUESTED
  -> REVOCATION_COMMITTED
  -> INVALIDATION_PROPAGATING
  -> ENFORCEMENT_VERIFIED
```

Sự kiện đến hàng đợi nhưng chưa commit **không phải token đã revoke**. Một event invalidation đã gửi nhưng RS chưa xác nhận **không phải việc kiểm chứng đã hoàn tất**. Nếu không đạt SLO, phải báo degraded/incident chứ không tô trạng thái thành success.

## 22. Tình huống 1: access token bị ghi vào proxy log

Một doanh nghiệp có Orders Portal và Orders API. Opaque AT1 có:

```text
token_type = Bearer
aud        = orders-api
scope      = orders:read
expires_at = 10:30 UTC
RS positive introspection cache TTL = 15 giây
```

Lúc **10:20 UTC**, đội vận hành phát hiện proxy đã ghi nguyên `Authorization` vào một log bucket được cấp quyền đọc quá rộng.

| Thời điểm ví dụ | Hành động | Bằng chứng cần có |
|---|---|---|
| 10:20:00 | Xác thực log và khoanh vùng quyền đọc | Biết token nào/đường truy cập nào bị ảnh hưởng |
| 10:20:02 | Cô lập hoặc vô hiệu capture header mới | Token không tiếp tục phát tán |
| 10:20:04 | Revoke AT1 ở AS, ghi audit không chứa raw token | Token state chuyển inactive |
| 10:20:05 | Invalidate cache RS/gateway khi hỗ trợ | Giảm cửa sổ positive cache |
| 10:20:07 | Introspection từ caller được phép | Nhận `active:false` |
| 10:20:09 | Kiểm tra request bằng credential đã được kiểm soát tại API test path | API thực sự từ chối |
| Sau containment | Kiểm tra xem RT/client secret có trong log không | Quyết định có mở rộng revoke |
| Sau incident | Sửa pipeline redaction, quyền bucket, retention và test | Ngăn lặp lại sự cố |

Các mốc là **minh họa**, không phải SLA mặc định. Nếu không có cache invalidation, một RS có thể dùng positive cache tới khi TTL hết theo policy. **Không dùng token thật để “test” trên hệ production ngoài quy trình ứng cứu được phê duyệt**; nên dùng test credential/canary hoặc môi trường kiểm soát.

### 22.1. Điều phải điều tra thêm

Đừng chỉ xóa một log. Có thể token đã được:

- Đồng bộ tới hệ log dự phòng hoặc nhà cung cấp observability.
- Đưa vào cảnh báo, screenshot, HAR hoặc ticket hỗ trợ.
- Ghi ở cả gateway, backend và APM.
- Tải xuống trước khi quyền đọc bị thu hồi.

Containment gồm **ngăn phát sinh thêm, giới hạn bản sao đã tạo và revoke credential**, không chỉ sửa một dòng cấu hình.

## 23. Tình huống 2: token theft từ SPA qua XSS

Một SPA giữ AT trong JavaScript memory và RT trong JavaScript-accessible storage. Một lỗi XSS cho phép script không đáng tin chạy trong origin của ứng dụng.

**Threat path:**

```text
XSS trong SPA
  -> Script có quyền truy cập token storage / gọi chức năng ứng dụng
  -> AT hoặc RT có thể bị sử dụng trái phép
  -> Nếu RT bị lộ, AS có thể thấy reuse/refresh bất thường
  -> RS vẫn phải kiểm tra token state, aud, scope, object-level policy
```

**Kiểm soát theo lớp:**

1. Ngăn XSS bằng output encoding theo ngữ cảnh, framework template an toàn, CSP, dependency supply-chain review và kiểm tra DOM sinks.
2. Giảm token tồn tại ở JavaScript runtime; cân nhắc BFF và server-side RT storage khi kiến trúc phù hợp.
3. Dùng Authorization Code + PKCE theo profile public client; không coi PKCE là chống theft sau issuance.
4. Sử dụng RT rotation hoặc sender constraint theo chính sách AS.
5. Áp audience/scope ngắn/hẹp và object authorization ở RS.
6. Có cơ chế revoke AT/RT family, điều tra thiết bị và re-authorization.

Nếu chuyển sang BFF, **vẫn còn nguy cơ XSS gọi API qua phiên hợp lệ**. BFF giảm bề mặt lộ OAuth token chứ không biến browser thành vùng tin cậy.

## 24. Tình huống 3: client credential trong CI bị lộ

Service `inventory-sync` dùng `client_credentials` và có quyền `inventory:write`. Một secret của confidential client bị in ra log CI có quyền đọc rộng.

Chỉ revoke các AT đang biết là **chưa đủ**, vì bên có secret còn có thể xin token mới qua AS cho tới khi secret bị vô hiệu.

**Runbook minh họa:**

1. Ngăn secret tiếp tục xuất hiện trong CI logs/artifacts; thu hẹp quyền đọc.
2. Xác minh credential liên quan, thời gian lộ và token issuance history.
3. **Disable/rotate** client credential qua kênh tin cậy; chặn issuance với credential cũ.
4. Revoke AT/grant bị ảnh hưởng theo incident policy; dùng client/security epoch nếu cần khóa tập token.
5. Kiểm chứng credential cũ không xin được AT mới, và API không chấp nhận AT bị revoke.
6. Phân tích thao tác `inventory:write` trong cửa sổ nghi ngờ theo audit có hạn quyền.
7. Phát hành secret mới và rollout, không khôi phục secret đã lộ để xử lý lỗi deploy.

Nếu AS chỉ đặt `client.status=DISABLED` mà không có tombstone/epoch, khi re-enable client có thể làm các AT cũ chưa hết hạn **hoạt động lại** theo thiết kế thiếu an toàn. Cần policy không hồi sinh credential sau incident.

## 25. Tình huống 4: token bị chuyển nhầm xuống downstream

Một frontend gọi Orders API bằng AT1 với `aud=orders-api`. Orders API cần gọi Payments API để thực hiện thao tác khác.

Nếu Orders API forward nguyên `Authorization: Bearer AT1` đến Payments:

- Payments có thể **từ chối đúng** vì AT1 không dành cho `payments-api`.
- Nếu Payments bỏ audience check, token có thể bị **token substitution**.
- Nếu Payments/downstream bị xâm nhập, nó có thể trở thành một điểm thu thập token.
- Nếu dùng DPoP, proof của client dành cho request Orders không tự hợp lệ cho Payments; backend không sở hữu khóa client.

Thiết kế giảm rủi ro:

1. Xác định rõ mỗi API **audience** và scope tối thiểu.
2. Không forwarding raw token sang URL do client chỉ định hoặc service không thuộc policy.
3. Dùng **token exchange RFC 8693** hoặc mô hình delegation được AS hỗ trợ để nhận token đúng đích.
4. Ghi danh sách service được phép nhận Bearer header; test negative khi chuyển sai audience.
5. Không ghi raw token vào trace khi có request HTTP downstream.

## 26. Ví dụ code phòng ngừa: structured logging không chứa token

Một antipattern thường gặp:

```javascript
// KHÔNG dùng:
logger.info({
  headers: req.headers,
  url: req.originalUrl,
  body: req.body
});
```

Mẫu này có thể thu `Authorization`, URL có query token và body `refresh_token`/`client_secret`. Không nên cố lọc mọi chuỗi bằng một regex đơn lẻ rồi mặc định an toàn. **Ưu tiên allowlist trường nghiệp vụ an toàn**.

### 26.1. Logger chỉ lấy thông tin cần thiết

```typescript
type SafeRequestEvent = {
  requestId: string;
  method: string;
  routeTemplate: string;
  status: number;
  authScheme: "Bearer" | "DPoP" | "none" | "other";
  decision: "allow" | "deny" | "error";
};

function authSchemeFromHeaders(
  authorization: string | undefined
): SafeRequestEvent["authScheme"] {
  if (!authorization) return "none";
  if (/^Bearer +/i.test(authorization)) return "Bearer";
  if (/^DPoP +/i.test(authorization)) return "DPoP";
  return "other";
}

function createSafeEvent(args: {
  requestId: string;
  method: string;
  routeTemplate: string;
  status: number;
  decision: SafeRequestEvent["decision"];
  authorization?: string;
}): SafeRequestEvent {
  return {
    requestId: args.requestId,
    method: args.method,
    // Inject an approved route template, never a raw URL/query string.
    routeTemplate: args.routeTemplate,
    status: args.status,
    authScheme: authSchemeFromHeaders(args.authorization),
    decision: args.decision
  };
}

// Ở điểm log: chỉ chuyển kết quả allowlisted cho logger.
// logger.info(createSafeEvent(...));
```

**Giới hạn:** đây chỉ là mẫu quy tắc ghi log, không phải bộ lọc an toàn tổng thể. Client secret/RT còn có thể bị log ở reverse proxy, HTTP SDK, middleware trước đó hoặc APM agent. Cần kiểm tra **toàn bộ pipeline** và giới hạn quyền đọc telemetry.

### 26.2. Fingerprint phục vụ incident correlation

Khi cần liên kết các request cùng token **mà không ghi raw bearer**, server có thể tính HMAC:

```text
fingerprint = HEX(
  HMAC_SHA256(K_telemetry, "access-token-log:" || access_token)
)
```

`K_telemetry` nên được bảo vệ và tách biệt khỏi khóa khác bằng key hoặc domain separation rõ ràng. Cân nhắc rút ngắn fingerprint trong metric label theo policy và tránh tạo cardinality không kiểm soát. **Fingerprint không thay thế bảo vệ token raw ở memory và đường truyền**.

## 27. Kiểm thử bảo mật token theft end-to-end

Test phải chạy qua những điểm có thể làm lộ credential và những điểm có thể **cho phép sử dụng lại**. Unit test `active:true` hoặc middleware parse header đơn lẻ không đủ.

| Ca kiểm thử | Điều kiện/mô phỏng | Kỳ vọng |
|---|---|---|
| AT trong header đúng | `Authorization: Bearer AT1` | API chỉ cho qua khi introspection/policy đạt |
| Header bị thiếu | Request endpoint bảo vệ không có AT | 401/challenge phù hợp |
| Header lặp/nhập nhằng | Hai `Authorization` trong một request | Từ chối hoặc xử lý an toàn theo adapter policy |
| Token trong URL | `access_token=...` ở query | API mới không hỗ trợ; không ghi raw token |
| Redirect khác origin | Client đã có Bearer credential | Không forward credential sang origin không tin cậy |
| Log redaction tại gateway | Request có AT thật trong test | Không có raw AT trong access/error log |
| Redaction tại backend/APM | Request đi qua middleware và trace | Không có AT/RT/secret/proof trong telemetry |
| HAR/support export | Debug request có header nhạy cảm | Bí mật bị mask trước export |
| Browser XSS simulation | Script được chèn trong test origin | Đánh giá vùng token lộ; BFF giảm raw AT exposure |
| BFF session CSRF | Browser tự gửi cookie theo tình huống CSRF | Mutating request bị kiểm soát CSRF phù hợp |
| Mobile token storage | Device backup/debug log | Không chứa raw RT/AT theo policy |
| CSPRNG entropy | Token được phát hành liên tiếp | Không thể đoán từ timestamp/counter; uniqueness kiểm tra |
| KV backup | Token store dùng HMAC lookup | Không có raw bearer token trong key/value theo schema |
| AT sai một ký tự | Fingerprint khác token thật | Introspection inactive / RS từ chối |
| JWT/opaque confusion | Token có dấu chấm/không có dấu chấm | Không chọn validation profile chỉ từ hình dạng |
| AT sai audience | `aud=orders-api` gọi Payments | Payments từ chối |
| Scope thiếu | `orders:read` gọi write endpoint | 403/`insufficient_scope` khi phù hợp |
| Sai tenant/object | AT active, đúng scope | API vẫn từ chối |
| AT đã expired | `now >= exp` | Không được chấp nhận |
| AT bị revoke | AS trả `active:false` | RS từ chối theo cache SLO |
| Introspection credential RS sai | AS trả HTTP 401 | Lỗi tích hợp, không kết luận AT user bị revoke |
| AS timeout, không cache | Không có kết quả mới | RS fail closed, ví dụ 503 |
| Cache dương gần `exp` | AT còn 4 giây, policy cache 20 | Cache không quá 4 giây |
| Cache sau revoke | Revoke khi RS đã cache active | Đo revocation-to-denial, hỗ trợ invalidation |
| Multi-region revoke | Replica chậm/các RS ở vùng khác | Không vượt consistency/SLO đã công bố |
| Restore backup cũ | Snapshot trước thời điểm revoke | Không hồi sinh token đã revoked |
| RT rotation | RT1 → RT2 | RT1 consumed, single-use |
| RT replay | RT1 đã consumed bị dùng lại | Replay detection/family response đúng policy |
| RT race | 20 request refresh song song | Single-flight client và CAS tại AS |
| RT refresh timeout | AS commit nhưng response mất | Không retry RT1 mù quáng |
| Client secret compromise | Secret cũ bị disable | Không xin được AT mới bằng credential cũ |
| DPoP token leak | Attacker giả định chỉ có AT | Không vượt yêu cầu proof |
| DPoP proof replay | `jti` bị gửi lại | Từ chối, kể cả qua RS node khác |
| DPoP key compromise | AT và private key cùng bị lộ trong test model | Incident response cần revoke/rotate |
| mTLS binding | AT bound với C1 nhưng request dùng C2 | Từ chối |
| Token forwarding | Backend gọi service sai audience | Không forward raw bearer, dùng token mới theo policy |
| Event revoke trùng | Cùng incident ID xử lý nhiều lần | Idempotent, không re-enable token |
| Event revoke giả | Caller không đủ quyền | Không đổi token state |
| Incident telemetry | Token được thu hồi theo fingerprint | Audit không xuất raw AT/RT |

**Mỗi test liên quan token thật** nên dùng credential riêng của test, phạm vi quyền tối thiểu và môi trường được kiểm soát. Không phát tán token production qua screenshot, ticket hay log chỉ để chứng minh khả năng leak.

## 28. Metrics và SLO để biết phòng thủ có hiệu quả

| Nhóm | Metrics | Mục đích |
|---|---|---|
| **Exposure prevention** | Số cảnh báo raw `Authorization`/`refresh_token` trong log scan | Tìm nguồn rò |
| **Issuance** | Token endpoint QPS, client_credentials issuance anomaly, `invalid_client` | Phát hiện client credential bị lạm dụng |
| **Introspection** | `active:false` rate, HTTP error rate, p95/p99 latency | Phân biệt invalid token với outage |
| **Authorization** | 401/403 theo reason code đã chuẩn hóa, audience/scope mismatch | Tìm cấu hình lỗi hoặc token substitution |
| **RT replay** | Refresh token reuse detected, family revocation, CAS conflicts | Phát hiện replay và concurrency bug |
| **PoP** | DPoP `jti` replay, `ath` mismatch, mTLS cert mismatch | Theo dõi sender constraint |
| **Revocation** | Decision-to-commit latency, commit-to-AS-inactive latency | Đánh giá AS xử lý revoke |
| **RS enforcement** | Revocation-to-denial latency theo API/region/cache layer | Đo cửa sổ token bị đánh cắp còn dùng được |
| **Recovery** | Lỗi restore/failover làm token revoked trở lại active | Ngăn hồi sinh credential |
| **False positives** | Số incident phân loại lại, forced reauthorization rate | Tránh DoS vì detector nhạy quá mức |

**Ví dụ SLO nội bộ**: “99% lệnh revoke được phê duyệt sẽ khiến tất cả tuyến API thuộc phạm vi từ chối credential trong không quá 10 giây, không tính request đã vượt checkpoint authorization trước sự kiện.” Đây là **đề xuất cách viết SLO**, không phải mức bắt buộc của OAuth; hệ thống phải đo được p99/tail và các vùng thực tế để khẳng định đạt.

Không đặt raw token, user email, client secret hoặc `Authorization` header vào **metric label**. Cardinality cao và lộ credential ở telemetry đều là rủi ro.

## 29. Những hiểu lầm cần tránh

**“Opaque token không bị đánh cắp vì không giải mã được.”** Sai. Bearer opaque AT chỉ cần bị sao chép nguyên chuỗi là có thể bị trình bày lại nếu còn hợp lệ.

**“JWT có chữ ký thì không replay được.”** Sai. Chữ ký chứng minh tính toàn vẹn/nguồn phát hành, không chứng minh người đang gửi là chủ thể ban đầu.

**“Đã dùng HTTPS nên token không bao giờ bị lộ.”** Sai. Credential có thể lộ sau TLS termination, trong browser, log, backup hoặc runtime bị chiếm.

**“Tên header `Authorization` bảo vệ token khỏi log.”** Sai. Proxy/APM có thể log nguyên header nếu không được cấu hình redaction.

**“LocalStorage có cùng độ bảo vệ như HttpOnly cookie.”** Sai. JavaScript cùng origin có thể đọc localStorage; `HttpOnly` bảo vệ giá trị cookie khỏi JS đọc trực tiếp, nhưng không chống mọi XSS/CSRF.

**“PKCE bảo vệ access token đã phát hành khỏi bị đọc.”** Sai. PKCE bảo vệ authorization code flow, không là sender constraint cho AT.

**“Token entropy cao nghĩa không thể dùng token bị lộ.”** Sai. Entropy chống đoán, không chống sao chép.

**“Token bị lộ là có quyền admin.”** Không mặc nhiên. Blast radius phụ thuộc audience/scope/tenant và cách RS thực thi.

**“Có `client_id` trong introspection thì RS biết ai đang gửi token.”** Sai. Credential bị sao chép vẫn có cùng `client_id`; Bearer không có sender proof.

**“DPoP luôn chặn token theft.”** Không tuyệt đối. Nếu token và key/capability ký cùng bị chiếm, attacker vẫn có thể lạm dụng.

**“DPoP token có thể gửi qua `Authorization: Bearer` nếu client gặp lỗi proof.”** Không được hạ cấp cơ chế binding để giữ availability.

**“mTLS-bound access token không dùng Bearer header.”** Sai. Header có thể là `Bearer` nhưng RS còn phải xác minh client certificate khớp binding.

**“Token còn `exp` xa nghĩa chắc chắn active.”** Sai. AS có thể revoke/grant disable trước hạn.

**“Revoke tại token store nghĩa mọi API chặn tức thì.”** Sai. Có cache, replication và request in-flight; cần SLO end-to-end.

**“Introspection timeout có thể coi là `active:false` đã xác minh.”** Không đúng. Timeout là lỗi dịch vụ; RS phải fail closed nhưng phân loại lỗi chính xác.

**“Thu hồi RT chắc chắn thu hồi tất cả AT ở mọi AS.”** Không mặc nhiên. Phải xác nhận policy cascade và đo thực tế.

**“Một IP lạ là bằng chứng token bị đánh cắp.”** Không đủ. VPN, roaming, NAT và client deployment có thể tạo tín hiệu tương tự.

**“Sau khi rotate client secret không cần xem AT cũ.”** Sai. AT đã phát hành có thể còn active theo AS policy.

**“Backup cũ giúp rollback mọi sự cố revoke.”** Nguy hiểm. Restore snapshot trước revoke có thể hồi sinh token; cần durable epoch/tombstone/recovery.

**“Muốn điều tra tốt cần log toàn bộ token.”** Sai. Dùng fingerprint/HMAC, request ID và audit có hạn quyền thay vì tạo bản sao bí mật.

## 30. Checklist threat model Token theft

1. **Xác định tài sản cần bảo vệ:** AT, RT, client credential, sender key, session cookie, token metadata.
2. **Vẽ trust boundary** qua client, AS, RS, proxy/gateway, token store, observability và downstream.
3. **Liệt kê actor và quyền thực tế**, không mặc định attacker có toàn quyền trên client/AS/RS.
4. **Phân biệt theft, replay, token substitution, forgery và session hijack** để chọn đúng kiểm soát.
5. **Không lưu/gửi bearer token trong URL**, bảo vệ redirects và Referrer-Policy theo kiến trúc.
6. **Gửi AT qua `Authorization` và TLS** tới đúng Resource Server đã được phê duyệt.
7. **Redact credential ở mọi lớp log/tracing**, kiểm tra HAR, crash dump, support export và CI artifacts.
8. **Thiết kế storage cho từng loại client:** BFF khi phù hợp, OS keystore cho mobile, secret manager cho backend.
9. **Ngăn XSS/CSRF theo ngữ cảnh**; không coi `HttpOnly`, CORS hay PKCE là phòng thủ toàn diện.
10. **Tạo opaque token bằng CSPRNG** có entropy cao; không suy secret từ ID/timestamp.
11. **Hạn chế raw token trong AS token store**, dùng fingerprint/HMAC khi phù hợp và quản lý lookup key rotation.
12. **Giới hạn AT scope, audience, lifetime** và phân tách client/grant/tenant.
13. **RS kiểm tra active, aud, scope, expiry, type và quyền object**, không dựa vào header có hình dạng đúng.
14. **Áp sender constraint khi threat model yêu cầu**, kiểm tra DPoP/mTLS đúng profile và không downgrade.
15. **AS dùng client/grant/RT policy tại token endpoint**, không cấp token mới từ credential đã revoke/disabled.
16. **Bảo vệ RT theo RFC 9700**, dùng rotation hoặc sender constraint phù hợp public client, có replay detection.
17. **Single-flight/CAS cho RT refresh**, tránh phát sinh reuse do race nhưng không tắt replay detection.
18. **Introspection caller được xác thực riêng** và chỉ được nhận metadata cần thiết.
19. **Cache introspection dương có TTL không vượt `exp`**, ràng buộc issuer/RS và revocation policy.
20. **Fail closed khi AS/store không xác minh được**, phân biệt outage 503 với invalid token 401.
21. **Có kế hoạch revoke theo mức độ compromise**: một AT, RT family, grant, session, client, tenant.
22. **Chống attacker kích hoạt revoke giả**, xác thực security events và giữ audit/approval có kiểm soát.
23. **Đo revocation-to-denial ở RS thật**, kể cả cache, multi-region và request in-flight.
24. **Kiểm thử restore/failover** không làm token đã revoke sống lại.
25. **Kiểm thử negative path và observability**, không chỉ một API call thành công với token hợp lệ.
26. **Có runbook incident** gồm xác minh bằng chứng, chặn nguồn rò, revoke, kiểm chứng, phục hồi và postmortem.

## 31. Kết luận

**Token theft** là một rủi ro cốt lõi của OAuth 2.0 bởi token đại diện trực tiếp cho quyền truy cập. **Opaque token** giúp tránh đưa claims vào chuỗi và có thể được AS quản lý trạng thái/thu hồi nhanh qua introspection, nhưng **không chống replay nếu chỉ là Bearer token bị sao chép**. JWT có chữ ký cũng không tự chống replay. Lớp bảo vệ cần được thiết kế xuyên suốt **client → AS → gateway → RS → token store → observability**.

Một threat model hữu ích không chỉ hỏi “token có được mã hóa không?” mà phải trả lời: **token đi qua đâu, ai có thể đọc được, attacker có thêm khóa/RT/client secret không, token bị lộ có quyền gì, RS xác minh như thế nào, AS thu hồi bằng cách nào và bao lâu mọi RS mới thực sự từ chối?** Những câu hỏi đó dẫn đến các biện pháp cụ thể: **CSPRNG, TLS, secret hygiene, redaction, scope/audience hẹp, kiểm tra tenant/object, sender-constrained token, RT replay detection, introspection, revocation và fail-closed**.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework); **RFC 6750 (OAuth 2.0 Bearer Token Usage)**; RFC 7009 (OAuth 2.0 Token Revocation); **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 7638 (JSON Web Key Thumbprint); RFC 8693 (OAuth 2.0 Token Exchange); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 8707 (Resource Indicators); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); **RFC 9449 (Demonstrating Proof-of-Possession — DPoP)**; **RFC 9700 (OAuth 2.0 Security Best Current Practice)**; RFC 9110 (HTTP Semantics).
