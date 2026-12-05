# Rò rỉ token trong URL của hệ thống OAuth 2.0

## 1. Vì sao một URL có thể làm lộ access token?

Trong OAuth 2.0, **access token** là credential mà Client trình cho **Resource Server (RS)** để truy cập API. Với **opaque access token**, chuỗi token không tự bộc lộ thông tin quyền hạn cho Client hoặc RS, nhưng vẫn có thể là **bearer credential**: người sở hữu chuỗi đó có thể thử sử dụng nó khi token còn hiệu lực, đúng audience, scope và các điều kiện khác.

Một lỗi phổ biến là đưa token vào URL:

```http
GET /v1/tasks?access_token=opq_DEMO_DO_NOT_USE HTTP/1.1
Host: tasks-api.example.com
```

Hoặc gửi link:

```text
https://app.example.com/dashboard?token=opq_DEMO_DO_NOT_USE
```

URL không chỉ đi qua ứng dụng. Nó có thể xuất hiện trong **browser history, address bar, bookmark, screenshot, reverse-proxy logs, CDN logs, access logs, APM/tracing, analytics, error reports, redirect handling và các đường chia sẻ link**. Nếu giá trị token xuất hiện trong những nơi đó, nhiều bên hơn dự kiến có thể tiếp cận credential.

**Opaque không có nghĩa là token an toàn khi công khai.** Token có thể không giải mã được mà vẫn dùng để truy cập API. Việc xem URL chỉ là dữ liệu điều hướng, không phải bí mật, là nguyên nhân gốc của nhiều sự cố.

Bài này thuộc chương **Token leakage**, đề mục **Rò rỉ trong URL**, của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: học opaque access token trong OAuth 2.0, phân biệt JWT, dùng introspection để xác minh, quản lý scope, audience, expiration, revocation, caching và fault tolerance.

> **Nguyên tắc:** **Không đặt access token hoặc refresh token vào URL** như phương thức truyền thông thường. Dùng kênh và giao thức được thiết kế cho credential, giảm quyền của token và giả định URL có thể bị quan sát ở nhiều lớp ngoài mã ứng dụng.

## 2. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt rủi ro khi credential xuất hiện ở **URL path**, **query string** và **fragment**.
2. Giải thích cơ chế rò rỉ qua **Referer**, lịch sử, redirects, logs, monitoring, analytics, sharing, browser extension và deep links mà không đánh đồng mọi cơ chế.
3. Đọc đúng **RFC 6750** về Bearer token trong Authorization header, form body và URI query, cùng khuyến nghị bảo mật của RFC 9700.
4. Phân biệt **authorization code trong callback OAuth** với **access token hoặc refresh token bị đặt vào callback URL**.
5. Thiết kế **Authorization Code + PKCE** và quy trình xử lý callback hạn chế rò rỉ.
6. Thay cách truyền bearer token qua URL bằng cách phù hợp cho API/web/mobile/BFF và kênh ngoại lệ được review.
7. Xử lý sự cố khi token đã xuất hiện trong URL: phân loại, thu hồi, kiểm cache/introspection, điều tra dấu vết, xoay credential liên quan.
8. Thiết kế logging redaction, negative tests, CI scanning, telemetry và runbook để ngăn tái diễn.

## 3. URL chứa những thành phần nào?

Một URL minh họa:

```text
https://app.example.com/tokens/RT-DEMO?access_token=AT-DEMO&view=summary#session=FRAGMENT-DEMO
|----- scheme/host -----|--- path ---|------- query --------|-------- fragment ------|
```

| Vị trí | Ví dụ | Được gửi qua HTTP khi truy cập URL? | Rủi ro chính |
|---|---|---|---|
| **Path** | `/download/AT-DEMO` | Có, trong request target. | Server/proxy/CDN logs, browser history, copy/paste, tracking. |
| **Query string** | `?access_token=AT-DEMO` | Có, trong request target. | Request logs, history, redirects, Referer tùy chính sách, analytics. |
| **Fragment** | `#access_token=AT-DEMO` | **Không**, fragment không được gửi như phần của HTTP request target thông thường. | Browser history/UI, JavaScript trong origin, extension, client-side analytics, copy/paste. |
| **Username/password trong URL** | `https://user:secret@host/` | Không phải cách truyền OAuth token; cơ chế xử lý tùy client. | Secret exposure qua UI, logs và tooling; không dùng. |

**Quan trọng:** Chỉ vì fragment không được gửi tới server trong request ban đầu **không có nghĩa fragment là nơi an toàn để cất token**. Script trên trang có thể đọc `location.hash`, browser extension có thể quan sát URL và người dùng có thể sao chép cả URL gồm fragment.

### 3.1. Hostname và URL có thể đi vào bao nhiêu hệ thống?

```mermaid
flowchart LR
    C[Client / Browser] -->|URL path + query| EDGE[CDN / Edge Proxy]
    EDGE --> GW[API Gateway]
    GW --> WEB[Web App / Resource Server]
    EDGE --> LOG1[(Edge logs)]
    GW --> LOG2[(Access logs / APM)]
    WEB --> LOG3[(Application traces)]
    C --> HISTORY[(History / Bookmark / UI)]
    C --> JS[Page JavaScript]
    JS --> ANALYTICS[(Analytics / Error reporting)]
    C --> LINK[Copied links / Screenshots]
```

Fragment có thể hiện diện ở phía Client/JavaScript và lịch sử, nhưng không đi theo các đường `URL path + query` đến proxy/server trong HTTP request thông thường. Đánh giá phải nêu rõ **thành phần nào thấy phần URL nào**, không tuyên bố mọi bên đều thấy toàn bộ URL ở mọi thời điểm.

## 4. Rủi ro cụ thể của query string

Đây là mẫu anti-pattern:

```http
GET /v1/invoices?access_token=opq_ACCESS_TOKEN_DEMO HTTP/1.1
Host: billing-api.example.com
```

Khi query chứa access token, những hệ thống có thể lưu request URL gồm:

- Reverse proxy, ingress controller, web server access logs.
- CDN, API Gateway, WAF và load balancer có request logging.
- Application framework access/error logs.
- APM, distributed traces, request breadcrumbs.
- Proxy debugging, HTTP HAR exports, hỗ trợ kỹ thuật hoặc ticket attachments.
- Browser history, bookmarks và URL suggestions.
- Client-side analytics dùng `location.href`, nếu dữ liệu được gửi tới bên nhận analytics.
- Link được sao chép, chia sẻ hoặc gửi qua chat/email.

**HTTPS không ngăn endpoint nhận request hoặc proxy terminate TLS nhìn thấy path/query**. HTTPS bảo vệ trên đường truyền khi TLS được thiết lập và xác minh đúng, không biến request-target thành secret ở nơi đã giải mã.

### 4.1. “Dùng HTTPS nên query token an toàn” là kết luận sai

Giả sử Client gọi `https://tasks-api.example.com/v1/tasks?access_token=T`. TLS có thể ngăn bên nghe lén mạng thuần túy thấy request-target, nhưng edge proxy xử lý HTTPS vẫn thấy T sau khi giải mã; nếu log access URL theo mặc định, T sẽ tồn tại trong log.

Điều tra phải phân biệt:

- **Passive network observer** không kiểm soát TLS endpoint.
- **TLS termination proxy** được phép giải mã HTTP.
- **Operator đọc log proxy** hoặc attacker chiếm log storage.
- **Third-party monitoring** nhận request metadata.

Các bên này có năng lực khác nhau, không nên mô tả “mọi router Internet đều đọc query” khi có TLS đúng.

## 5. Rủi ro của URL path

Một số ứng dụng cho rằng “token trong path không phải query nên không bị ghi log”:

```text
https://api.example.com/session/opq_ACCESS_TOKEN_DEMO/resources
```

Sai. Path thường được ghi trong:

- Request line của access logs.
- Reverse-proxy/CDN route metrics và error reports.
- Application route parameters, traces hoặc audit.
- Browser history/bookmarks/copy link.
- Hệ thống cảnh báo hoặc hỗ trợ khách hàng khi URL lỗi.

**Thay `?token=...` bằng `/token/...` không giải quyết vấn đề.** Path vẫn là một phần của request-target và thường còn dễ xuất hiện trong route diagnostics.

### 5.1. Route có token làm identifier cũng nguy hiểm

```text
GET /v1/downloads/eyJ...JWT...
GET /sessions/refresh-token-opaque-string
```

Ngay cả khi framework ẩn query, nó vẫn có thể log đầy đủ path. Nếu token được sử dụng như resource ID, attacker có thể nhặt token từ APM/dashboard hoặc link preview.

Dùng **opaque resource ID không mang quyền tự thân** và áp authentication/authorization riêng; đừng nhầm resource ID với bearer token.

## 6. Fragment: không gửi tới HTTP server nhưng vẫn có thể rò rỉ

Ví dụ:

```text
https://app.example.com/callback#access_token=opq_ACCESS_TOKEN_DEMO&token_type=Bearer
```

Fragment bắt đầu bằng `#` được xử lý ở phía User Agent/browser. Trong HTTP request tải `/callback`, fragment **không nằm trong request-target** gửi tới server. Do đó không chính xác khi nói origin web server **luôn** nhận token trong fragment qua access log của request đầu.

Tuy nhiên:

- JavaScript trên callback page có thể đọc `window.location.hash`.
- Script bên thứ ba chạy trong page origin/context có thể đọc giá trị đó.
- Browser extensions và một số công cụ chẩn đoán có thể thấy URL.
- Browser history, copied URLs, screenshots hoặc client-side error reports có thể chứa fragment.
- Ứng dụng có thể vô tình chuyển fragment thành query/body rồi gửi qua network.
- Deep-link handlers hoặc native application có thể nhận URI chứa fragment tùy cơ chế xử lý nền tảng.

### 6.1. Fragment và Referer

Theo hành vi HTTP/browser thông thường, **fragment không được đưa vào trường `Referer`**. Do đó không nên khẳng định token trong fragment tự động đến bên thứ ba chỉ nhờ HTTP Referer.

Mối nguy thực tế của fragment là **JavaScript, extension, UI/history, copy/share, thư viện analytics nhận `location.href` hoặc application code chủ động chuyển dữ liệu đi**.

### 6.2. Vì sao implicit flow là bối cảnh điển hình?

OAuth 2.0 từng mô tả **Implicit Grant** có thể trả access token trực tiếp về browser trong URI fragment. Các khuyến nghị bảo mật hiện đại trong **RFC 9700** không khuyến nghị dùng implicit grant để cấp access token cho browser: token lộ trong front channel và có những giới hạn của phương thức trả token này.

**Ưu tiên Authorization Code + PKCE** theo profile Client. Một authorization code ngắn hạn, dùng một lần và bị ràng buộc với Client/PKCE khác về tác động khi bị lộ so với access token Bearer được RS chấp nhận.

## 7. Referer: khi điều hướng vô tình gửi URL đang xem

Một trang nhạy cảm:

```text
https://app.example.com/callback?access_token=opq_ACCESS_TOKEN_DEMO
```

Nếu trang này tải resource hoặc điều hướng tới origin khác, browser **có thể** gửi header `Referer` tùy **Referrer-Policy**, browser, quan hệ origin và kiểu request.

Một ví dụ dễ hiểu:

```http
GET /pixel.png HTTP/1.1
Host: analytics.example.net
Referer: https://app.example.com/callback?access_token=opq_ACCESS_TOKEN_DEMO
```

Đây là **kịch bản có thể xảy ra khi chính sách cho phép gửi URL đầy đủ**, không phải hành vi mặc định của mọi browser hiện đại. Nhiều browser hiện dùng mặc định gần với `strict-origin-when-cross-origin`, thường chỉ chuyển **origin** cho cross-origin HTTPS→HTTPS; điều đó giảm một số rủi ro nhưng không bảo đảm mọi môi trường, trình duyệt cũ, request cùng origin hoặc custom policy đều an toàn.

### 7.1. Các chính sách Referrer-Policy

| Policy | Tác động liên quan URL token |
|---|---|
| `no-referrer` | Không gửi header `Referer` trong các request áp dụng. Phù hợp cho trang callback/credential-sensitive. |
| `same-origin` | Gửi referrer cho same-origin; không gửi cross-origin. Token trong query vẫn có thể lộ sang service cùng origin/log. |
| `strict-origin-when-cross-origin` | Thường gửi URL đầy đủ cho same-origin, chỉ origin khi cross-origin HTTPS phù hợp, không gửi khi downgrade HTTPS→HTTP. |
| `origin` | Gửi origin, không gửi path/query. |
| `unsafe-url` | Có thể gửi URL đầy đủ gồm path/query trong nhiều trường hợp, tăng nguy cơ lộ credential. |

**Không dùng Referrer-Policy làm kiểm soát duy nhất.** URL có token vẫn ở history, logs, telemetry và các nơi khác. `no-referrer` giảm một đường rò rỉ, không biến token trong URL thành an toàn.

### 7.2. Khi callback phải tải script/ảnh bên thứ ba

Một callback page chưa làm sạch URL đã tải analytics, tag manager, ads pixel, chat widget hoặc error reporter có thể làm lộ token qua script đọc `location.href` hoặc referrer theo môi trường. Trang xử lý OAuth callback nên **tối giản**, tránh third-party scripts trước khi xử lý/loại bỏ dữ liệu nhạy cảm.

### 7.3. Same-origin cũng có rủi ro

Ngay cả khi cross-origin referrer chỉ có origin, các request **same-origin** vẫn có thể mang path/query trong `Referer` theo policy. Nếu cùng origin có hệ thống logs, static server hoặc microservice route khác, token vẫn có thể xuất hiện ngoài nơi intended.

## 8. Browser history, bookmarks, clipboard và link sharing

Một URL chứa token có thể tồn tại ngoài ứng dụng dù server không ghi log:

- Address bar và autocomplete.
- Browser history, sync giữa thiết bị, saved sessions.
- Bookmarks hoặc "Copy link".
- Screenshot và screen recording.
- Collaboration apps/chat/email tự tạo preview links.
- Bug reports/HAR exports do người dùng gửi cho support.
- QR codes hoặc deep links được chia sẻ.

### 8.1. “Token sống 5 phút thì log không đáng lo” chưa đủ

Nếu token bị sao chép lúc còn hiệu lực, attacker có thể gọi API trong vài phút, và tác động đã xảy ra không biến mất khi token hết hạn.

Nếu URL chứa **refresh token**, thời gian bị lạm dụng có thể dài hơn nhiều. Hơn nữa, raw token được giữ trong backup/log còn tạo rủi ro tuân thủ và forensic dù token đã hết hạn.

### 8.2. Link preview có thể tạo request ngoài ý muốn

Một chat app/email client có thể truy cập link để lấy tiêu đề/hình xem trước. Nếu link chứa bearer token trong query/path, bên nhận preview có thể thấy token trong URL; một số hệ thống có thể gọi endpoint trước khi người dùng bấm.

Vì thế không thiết kế **hành động có quyền** chỉ dựa trên việc một link chứa credential được mở. Với link xác minh/khôi phục tài khoản có ticket một lần, cần chính sách khác và chống prefetch/preview; xem phần về one-time ticket bên dưới.

## 9. Redirect và open redirect làm khuếch đại rò rỉ

Một ứng dụng có thể nhận URL chứa token và chuyển hướng:

```text
https://app.example.com/go?next=https://partner.example.net/landing&token=opq_DEMO
```

Nếu ứng dụng xây dựng redirect target bằng cách tự động mang theo query hiện tại hoặc nhúng token vào URL đích, credential có thể đi sang **origin khác**. Một **open redirect** còn cho attacker kiểm soát địa chỉ đích và tận dụng luồng điều hướng.

### 9.1. Phân biệt redirect và Referer

- **Redirect Location:** server trả `Location` hướng browser tới URL khác. Nếu token được đưa vào `Location`, browser sẽ trực tiếp gửi nó đến destination.
- **Referer:** một request sau đó có thể mang URL trang nguồn theo policy; thường không gồm fragment.
- **Application forwarding:** JavaScript/native code tự đọc token rồi xây URL mới.

Đây là **ba cơ chế khác nhau**. Không gom thành câu “redirect luôn làm browser gửi mọi token sang domain khác”.

### 9.2. Redirect URI trong OAuth

AS phải kiểm `redirect_uri` theo Client registration và quy định profile. Một Client có open redirect trên callback path hoặc xử lý `next` không kiểm soát có thể khiến authorization response tới địa chỉ không được chủ đích.

Các biện pháp:

- Đăng ký redirect URI chặt chẽ, không wildcard rộng cho app nhạy cảm.
- Không chấp nhận `next` là external arbitrary URL; dùng allowlist hoặc internal route IDs.
- Không copy query/fragment chứa code/token sang destination.
- Dùng Authorization Code + PKCE và ràng buộc `state`/issuer.
- Loại bỏ dữ liệu callback nhạy cảm khỏi URL sớm, trước render đầy đủ/third-party code nếu phù hợp.
- Kiểm scripts, error pages và URL rewriting ở edge/proxy.

## 10. Authorization code trong URL: không đánh đồng với access token

Một callback Authorization Code Flow hợp lệ thường có dạng:

```text
https://app.example.com/oauth/callback?code=CODE_DEMO&state=STATE_DEMO
```

Điều này **khác bản chất** với:

```text
https://app.example.com/oauth/callback?access_token=ACCESS_TOKEN_DEMO
```

| Thuộc tính | Authorization code trong query | Access token trong query |
|---|---|---|
| Mục đích | Đổi một lần tại AS token endpoint. | Trình trực tiếp cho RS để truy cập API. |
| Thời hạn | Ngắn, một lần, ràng buộc Client/redirect và PKCE khi áp dụng. | Trong lifetime của access token; Bearer có thể dùng nhiều request. |
| Nếu lộ | Vẫn nguy hiểm; PKCE/Client binding hạn chế khả năng đổi. | Ai có Bearer token có thể thử gọi RS trong quyền được cấp. |
| Có nên đặt vào URL? | Authorization Code response dùng query theo luồng/profile phổ biến; cần giảm rò rỉ. | Tránh đưa access token vào URL. |
| Sau callback | Đổi code tại token endpoint rồi loại bỏ query khi có thể. | Không dùng callback URL để vận chuyển Bearer token. |

**Authorization code vẫn là credential ngắn hạn cần bảo vệ.** Không ghi code vào analytics/log hay công bố vì “có PKCE nên vô hại”. PKCE làm giảm nguy cơ code bị trộm được đổi thành token nhưng không hợp thức hóa việc rò rỉ.

### 10.1. `state` có phải access token không?

`state` thường dùng để gắn authorization response với phiên/yêu cầu, phòng các loại CSRF/mix-up theo thiết kế. Nó **không phải access token** để gọi RS, nhưng có thể là dữ liệu nhạy cảm nếu mang session state hoặc chứa thông tin người dùng.

Không đặt refresh token, Client secret hoặc thông tin cá nhân nhạy cảm nguyên văn trong `state`. Dùng một giá trị khó đoán tham chiếu tới dữ liệu server-side hoặc cấu trúc được bảo vệ theo profile và kiểm với session đã khởi tạo.

### 10.2. Tại sao PKCE là lớp bảo vệ đúng?

Authorization Code + PKCE (RFC 7636) dùng `code_challenge` trong authorization request và `code_verifier` khi đổi code. Nếu attacker lấy được **chỉ authorization code**, họ không nhất thiết đổi được nó nếu không có verifier phù hợp.

Nhưng PKCE **không** bảo vệ một Bearer access token đã bị lộ trong URL sau token exchange; cũng không thay Client authentication của confidential Client hay chống XSS trong browser runtime.

## 11. Luồng khuyến nghị: Authorization Code + PKCE

### 11.1. Chuỗi tương tác

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Browser
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Mở ứng dụng
    C->>C: Tạo state và PKCE verifier/challenge
    C-->>U: Chuyển tới AS authorize URL
    U->>AS: Authorization request với code_challenge
    AS-->>U: Redirect callback?code=...&state=...
    U->>C: Gửi authorization code về callback
    C->>C: Kiểm state, issuer/session và xử lý callback
    C->>AS: Đổi code + code_verifier tại token endpoint
    AS-->>C: Access token và refresh token nếu được cấp
    C->>RS: Authorization: Bearer access token
    RS->>AS: Introspection nếu cache miss
    AS-->>RS: active, aud, scope, exp
    RS-->>C: API response sau authorization
```

Trong kiến trúc **BFF**, token được giữ server-side, browser có session cookie được bảo vệ. Trong public native/browser Client, code exchange vẫn phải tuân profile của loại Client và bảo vệ token runtime.

### 11.2. Token không xuất hiện trong front-channel callback

Ý tưởng: **browser mang code**, Client/backend đổi code qua token endpoint thích hợp. Token response không được đặt lại vào browser URL như một bước "cho dễ dùng".

### 11.3. Nếu callback là SPA

SPA có thể dùng Authorization Code + PKCE trực tiếp theo thiết kế AS. Callback page phải kiểm `state` và issuer khi áp dụng, xử lý code một lần, giảm third-party scripts và dọn query URL cẩn thận. Dù vậy, token nằm trong browser runtime vẫn chịu rủi ro XSS; BFF có thể giảm exposure theo threat model.

## 12. Phương thức truyền Bearer token theo RFC 6750

**RFC 6750** định nghĩa ba phương thức Bearer token usage: header, form-encoded body và URI query, với các điều kiện riêng. Điều này **không có nghĩa cả ba an toàn tương đương**.

### 12.1. Authorization request header: ưu tiên

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_ACCESS_TOKEN_DEMO
```

**Authorization header** là phương thức được khuyến nghị sử dụng với Bearer token. Nó tránh đưa token vào URL path/query, nhưng vẫn phải dùng TLS, log redaction, giới hạn quyền và không cho proxy/agent ghi nguyên header.

### 12.2. Form-encoded body: chỉ khi đúng điều kiện

RFC 6750 cho phép token trong `application/x-www-form-urlencoded` body trong những trường hợp có điều kiện hạn chế (ví dụ không GET, body chỉ chứa ký tự phù hợp, Client không dùng phương thức nếu có thể dùng Authorization header theo tình huống).

```http
POST /v1/example-action HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=opq_ACCESS_TOKEN_DEMO&action=read
```

Đây là **ví dụ phương thức giao thức**, không phải khuyến nghị thiết kế API mới. Body cũng có thể bị lộ nếu request-body logging/APM/debug được bật. Không cho rằng “không nằm trong URL thì không cần redaction”.

### 12.3. URI query method: tiêu chuẩn mô tả nhưng **không khuyến nghị**

```http
GET /v1/tasks?access_token=opq_ACCESS_TOKEN_DEMO HTTP/1.1
Host: tasks-api.example.com
```

RFC 6750 `2.3 mô tả URI query parameter method vì tính tương thích trong một số bối cảnh, nhưng nhấn mạnh các thiếu sót bảo mật và **không khuyến nghị** trừ khi không thể truyền token trong `Authorization` header hoặc form body.

Nếu buộc phải dùng theo phương thức này, RFC 6750 cũng đề cập các chỉ dẫn cache như **Client gửi `Cache-Control: no-store`** và **server trả `Cache-Control: private`**, nhưng **các header cache không xóa URL khỏi logs/history**. Trong hệ thống mới nên tránh cách này và tìm một protocol/architecture khác.

### 12.4. Không hỗ trợ "tất cả phương thức cùng lúc" tùy tiện

Một RS nên có hợp đồng xác thực rõ:

- Không âm thầm chấp nhận `?token=...` chỉ vì dễ tích hợp.
- Không cho token trong query **ghi đè** token trong header.
- Nếu request chứa nhiều phương thức truyền Bearer token, xử lý theo quy tắc RFC/profile thay vì đoán token nào đúng.
- Không cho URL parameter `access_token` tự động đi qua framework logging/analytics.
- Đọc credential qua một security middleware có redaction và validation nhất quán.

## 13. CORS, browser và WebSocket không phải lý do mặc định dùng token trong URL

### 13.1. CORS

CORS điều khiển browser script có được truy cập response cross-origin hay không; nó **không phải cách bảo vệ token trong URL**. Header `Authorization` có thể kích hoạt preflight, nhưng giải pháp đúng là cấu hình CORS an toàn theo Client origins, không chuyển bearer token sang query để tránh preflight.

### 13.2. Browser APIs có hạn chế header

Một số kênh như `EventSource` native hoặc WebSocket browser API có hạn chế trong việc thiết lập custom Authorization header trực tiếp từ JavaScript. Điều này không làm `?access_token=...` trở thành lựa chọn an toàn.

Các lựa chọn kiến trúc cần review:

- Backend/BFF làm trung gian cho kênh dài hạn.
- Session cookie `HttpOnly`, `Secure`, `SameSite` đúng ranh giới và CSRF/origin checks khi phù hợp.
- **Short-lived, one-time, resource-bound connection ticket** được đổi qua một endpoint được xác thực; không sử dụng access/refresh token OAuth trong URL.
- Subprotocol hoặc application-layer authentication phù hợp giao thức, nhưng không đặt raw long-lived credential vào handshake logs.
- Giới hạn origin/host, session/capability và xử lý reconnect.

**One-time ticket trong URL vẫn là một credential và vẫn có thể lộ.** Nếu dùng, nó cần thời hạn cực ngắn theo risk, ràng buộc một lần/đúng resource, chống preview/prefetch, log redaction, replay protection và threat review. Nó **giảm blast radius**, không xóa toàn bộ rủi ro.

### 13.3. Signed URL cho tải file có an toàn tuyệt đối không?

Signed URLs trong cloud storage/CDN thường hoạt động như **bearer capabilities trong URL**. Chúng có thể phù hợp với tác vụ giới hạn khi thiết kế có expiration, quyền read-only, object specificity, host/path restriction, chống reuse khi khả thi và logging phù hợp. Nhưng link vẫn có thể bị chia sẻ và quyền sở hữu link có thể đủ để truy cập file.

**Không thay OAuth access token bằng một signed URL sống lâu và coi sự cố đã hết.** Cần threat model và yêu cầu cụ thể.

## 14. Deep links và mobile callbacks

Một app mobile có thể nhận callback qua custom URL scheme hoặc app/universal link. Rò rỉ thường xảy ra khi ứng dụng chuyển access token/refresh token qua URL giữa browser và app.

### 14.1. Anti-pattern

```text
mytasks://callback?access_token=opq_ACCESS_TOKEN_DEMO
```

Rủi ro:

- Custom scheme handler có thể có nguy cơ tranh chấp/đăng ký bởi ứng dụng khác tùy OS.
- URL có thể xuất hiện trong logs, debugging, intent/deep-link tracing hoặc user share.
- App instrumentation hoặc SDK đo lường có thể gửi link sang bên thứ ba.
- Browser chuyển tiếp URL qua các lớp hệ điều hành mà app không kiểm soát hết.

### 14.2. Cách làm tốt hơn

- Dùng Authorization Code + PKCE theo best practices cho native apps (RFC 8252).
- Ưu tiên redirect mechanisms mà OS cho phép và ràng buộc app/host đáng tin; kiểm redirect URI và issuer.
- Chỉ nhận **authorization code**, không truyền refresh token trực tiếp trong deep link.
- Đổi code tại token endpoint qua kênh được bảo vệ theo Client profile.
- Lưu refresh token bằng Keychain/Keystore hoặc hệ thống lưu credential bảo vệ phù hợp.
- Loại bỏ token/code khỏi logs, crash reports và event analytics.

### 14.3. Đừng “tự đổi query sang fragment để an toàn”

Fragment vẫn có thể được browser/app đọc hoặc ghi và không giải quyết rủi ro app handler/deep-link receiver. Cách đúng là **không vận chuyển OAuth Bearer token qua deep-link URL**.

## 15. Email links, invitation links và password-reset links

Không phải mọi URL chứa một chuỗi khó đoán đều là **OAuth access token**. Hệ thống có thể dùng **invitation token, email verification ticket, password-reset ticket** hoặc download capability trong URL.

Những token này vẫn là **bearer secrets theo chức năng**, nên cần bảo vệ, nhưng chính sách và authority khác OAuth access token.

### 15.1. Yêu cầu cho one-time links

- Sinh ngẫu nhiên với entropy phù hợp.
- TTL ngắn theo mức rủi ro, dùng **một lần** khi có thể.
- Chỉ cấp quyền cho **một mục tiêu/hành động**, không dùng lại như API access token tổng quát.
- Không thực hiện tác động nhạy cảm chỉ do link prefetch/preview; yêu cầu xác nhận hoặc bước phù hợp sau khi mở.
- Không lưu raw token trong access logs, email analytics hoặc error tracking.
- Sau xác minh, xóa token khỏi URL hiển thị và tạo session/authorization riêng theo policy.
- Có revocation và anti-replay state nếu ticket có chức năng cấp quyền.

### 15.2. Giới hạn của link mang bí mật

Email forwarding, shared mailbox, compromised inbox và link preview có thể làm lộ link. One-time/short-lived giúp giảm thiểu nhưng không đảm bảo người đầu tiên mở là chủ thể có thẩm quyền. Với thao tác nhạy cảm, có thể cần thêm authentication/context binding.

## 16. Rò rỉ qua analytics, APM, error reporting và observability

Một sự cố thường không phải developer cố tình log token, mà do **hệ thống quan sát tự động thu thập full URL**.

Ví dụ một SDK gửi:

```json
{
  "event": "page_view",
  "url": "https://app.example.com/callback?access_token=opq_ACCESS_TOKEN_DEMO",
  "user_id": "user-42"
}
```

Với token trong URL, SDK có thể đưa token tới một bên thứ ba dù server-side application logs không chứa nó.

### 16.1. Những vị trí phải review

| Lớp | Trường cần kiểm |
|---|---|
| Browser analytics | `location.href`, page URL, query parameters, attribution labels. |
| Frontend error reporting | Current URL, breadcrumbs, navigation history, captured request metadata. |
| Backend APM | `http.url`, `url.full`, request target và headers. |
| API Gateway/Ingress | Request URI/query, redirect Location, sampled traffic dumps. |
| CDN/WAF | URL logs, threat events, request sampling, cache keys. |
| Web server | Access log `request`, `request_uri` hoặc equivalent. |
| Service logs | Route path params, query map, exception messages. |
| Support tools | HAR files, screenshots, copied links, client debug reports. |

### 16.2. Redact tại điểm thu thập

**Redaction càng sớm càng tốt**: trước khi URL rời process/agent/collector. Nếu token đã vào nhiều logging pipelines, xóa ở dashboard cuối không loại được token trong raw ingest, backup hoặc third-party storage.

### 16.3. Denylist hay allowlist?

Một denylist các key `access_token`, `refresh_token`, `token`, `code`, `id_token`, `client_secret` giúp giảm rủi ro phổ biến; nhưng ứng dụng có thể dùng tên `auth`, `key`, `session` hoặc encode token trong path.

**Tốt hơn:** logging schema allowlist, chỉ ghi các URL components cần thiết (route template, host/operation name), **không ghi raw query/path variable** ở các điểm quan trọng. Đặc biệt callback và auth routes nên được phân loại là nhạy cảm mặc định.

## 17. Thiết kế log an toàn: route template thay cho full URL

### 17.1. Ví dụ log không an toàn

```json
{
  "method": "GET",
  "url": "/v1/tasks?access_token=opq_ACCESS_TOKEN_DEMO&filter=open",
  "authorization": "Bearer opq_ACCESS_TOKEN_DEMO"
}
```

### 17.2. Ví dụ log nên dùng

```json
{
  "method": "GET",
  "route": "/v1/tasks",
  "request_id": "req-demo-17",
  "issuer_id": "auth-main",
  "auth_outcome": "DENIED_INVALID_TOKEN",
  "query_keys": ["filter"],
  "client_category": "web-bff"
}
```

Không ghi raw token, kể cả trong trường `query_keys` nếu nó vô tình chứa value; danh sách key cũng cần whitelist nếu có metadata nhạy cảm.

### 17.3. Token fingerprint cho forensic correlation

Nếu cần nối các sự kiện liên quan cùng credential mà không lưu raw token:

```text
fingerprint = HMAC_SHA256(
    server_secret_for_audit,
    token_kind + "|" + trusted_issuer_partition + "|" + raw_token
)
```

HMAC key được bảo vệ và rotation theo policy. Fingerprint hỗ trợ correlation, không phải token hay chứng cứ bearer possession; có thể là dữ liệu nhạy cảm cần access control. Không dùng raw token hoặc fingerprint có cardinality cao làm metric label.

### 17.4. Phân biệt mask với truncate

Ghi `opq_123...` hoặc “6 ký tự đầu/cuối token” vẫn có thể làm lộ một phần secret và hỗ trợ correlation trái phép. Với bearer credentials, **tránh ghi bất kỳ đoạn raw token nào** nếu không có yêu cầu bảo mật đã được đánh giá. Dùng một ID nội bộ hoặc fingerprint có khóa.

## 18. Truy vấn an toàn và làm sạch URL sau callback

Khi **authorization code** đã đến callback URL hợp lệ, ứng dụng có thể giảm thời gian dữ liệu nhạy cảm xuất hiện ở address bar/history bằng cách xử lý sớm và chuyển về URL không có `code`/`state`.

### 18.1. Ý tưởng cho SPA callback

```javascript
// Minh họa ý tưởng, không phải OAuth client implementation hoàn chỉnh.
const url = new URL(window.location.href);
const code = url.searchParams.get("code");
const state = url.searchParams.get("state");

// Đối chiếu state/session/issuer theo OAuth profile trước khi đổi code.
// Sau khi đã lưu thông tin tối thiểu cần thiết vào phạm vi an toàn,
// làm sạch URL HIỂN THỊ, tránh đưa code/state vào analytics hoặc route khác.
window.history.replaceState(null, "", "/oauth/callback");

// Client tiếp tục authorization code + PKCE exchange theo profile.
```

**Cảnh báo:** `replaceState` chỉ chỉnh URL hiển thị/entry history hiện tại theo giới hạn browser; nó **không xóa dữ liệu đã ghi trước đó** ở proxy, server logs, analytics, network requests, screenshots hoặc third-party telemetry. Cũng không thay kiểm tra `state`/PKCE. Phải thiết kế thứ tự xử lý để tránh làm mất code cần đổi hoặc phá URL routing.

### 18.2. Dọn token trong URL không phải giải pháp triệt để

Nếu phát hiện app đã để Bearer token trong URL, `history.replaceState` có thể giảm exposure trên Client **từ thời điểm đó**, nhưng token đã có thể đi vào nhiều hệ thống. Cần sửa luồng truyền token và **thu hồi token đã lộ** khi có nguy cơ compromise, không chỉ dọn address bar.

### 18.3. Header bảo vệ callback page

Một số biện pháp hữu ích:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'
```

Đây là **header minh họa**, CSP production cần được điều chỉnh theo app và kiểm tra tương thích, không copy nguyên như cấu hình chuẩn bắt buộc. Callback page nên tối giản, không tải third-party SDK trước khi thông tin nhạy cảm được xử lý.

## 19. Thiết kế API an toàn: không nhận Bearer access token trong URL

### 19.1. Contract rõ ràng

Một API có thể áp quy tắc:

```text
Credential transport:
    HTTPS
    Authorization: Bearer <opaque-access-token>

Disallowed:
    ?access_token=<token>
    ?token=<token>
    /sessions/<raw-access-token>
    #access_token=<token> as API authentication
```

Nếu framework tự động nhận nhiều cách truyền token, hãy cấu hình lại để **không có query fallback** ngoài một ngoại lệ được review. Không vô tình nhận `?access_token=...` khi middleware đã có header.

### 19.2. Trả lỗi an toàn

Ví dụ API nhận query parameter `access_token` mà chính sách cấm:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "unsupported_credential_transport"
}
```

Đây là **error contract nội bộ minh họa**, không phải OAuth error chuẩn của RFC 6750. Một RS theo OAuth Bearer profile có thể dùng HTTP error code và `WWW-Authenticate` thích hợp; điều chính là **không phản chiếu giá trị token trong error body**, không đưa token vào redirect URL, không log raw query.

### 19.3. Cẩn thận ở lớp trước middleware

Nếu proxy/ingress đã log request URI **trước khi request đến middleware**, việc API reject query token **không ngăn leak vào proxy log**. Phải xử lý redaction ở mọi điểm thu thập và ngăn Client phát URL chứa token từ nguồn.

## 20. Introspection và tại sao token lộ vẫn nguy hiểm khi `active=true`

Với opaque access token, RS thường hỏi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_ACCESS_TOKEN_DEMO&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "tasks-web-bff",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

**`active=true` xác nhận AS đang nhận token theo hợp đồng của caller**, không chứng minh người đang gửi Bearer token đến RS là Client/user được cấp ban đầu. Nếu attacker đã lấy token từ URL và gọi Tasks API, introspection vẫn có thể trả `active=true` vì token chưa bị thu hồi.

### 20.1. Các lớp kiểm soát còn lại

RS phải:

1. Tin đúng AS/issuer/introspection endpoint đã cấu hình.
2. Kiểm `active===true` với kiểu Boolean và metadata cần thiết.
3. Kiểm audience **chính xác** cho API đang nhận.
4. Kiểm scope/operation và **object/tenant authorization**.
5. Kiểm expiration và revocation/cache policy.
6. Kiểm sender binding (DPoP/mTLS) nếu token thuộc profile đó.
7. Từ chối nếu introspection không xác minh được và không có cache còn hợp lệ.

**Scope/audience giúp thu hẹp hậu quả token lộ, không chứng minh không có leak.**

### 20.2. Opaque so với JWT khi token lộ qua URL

| Khía cạnh | Opaque bearer access token | JWT bearer access token |
|---|---|---|
| URL làm lộ raw token | Nguy hiểm: có thể dùng như bearer credential. | Nguy hiểm tương tự. |
| Người đọc token | Không dễ biết claims từ chuỗi. | Có thể đọc JWT payload không mã hóa để biết metadata, nếu là JWT thông thường. |
| RS xác minh | Thường introspection tại AS. | Có thể xác minh chữ ký/claims offline. |
| Revoke trước expiry | AS có thể trả `active=false`; RS cache có độ trễ. | Nếu RS chỉ kiểm offline, cần blocklist/epoch/status check hoặc chờ `exp`. |
| Cần audience/scope | Có. | Có. |
| Sender constraint | Có thể kết hợp profile phù hợp. | Có thể kết hợp profile phù hợp. |

**Không ưu tiên một loại token chỉ dựa trên nguy cơ URL leak**: phương thức vận chuyển, thời hạn, revocation và trust model mới quyết định rủi ro.

## 21. Thu hồi token đã lộ: phân biệt access, refresh, code và credential khác

Một URL leak không phải lúc nào cũng giống nhau. Trước khi xử lý phải phân loại credential.

| Giá trị xuất hiện trong URL | Rủi ro chính | Hành động ưu tiên |
|---|---|---|
| **Access token còn hiệu lực** | Truy cập RS trong quyền đã cấp. | Revoke token, kiểm RS cache và API access logs, sửa nguồn leak. |
| **Refresh token** | Xin access token mới trong thời gian dài nếu vượt Client binding. | Revoke refresh token/family/grant theo policy, đánh giá access tokens đã phát. |
| **Authorization code** | Đổi token khi còn hạn nếu attacker vượt được ràng buộc. | Kiểm code consumed/PKCE/Client binding, xử lý theo policy; giảm log exposure. |
| **DPoP private key/client secret** | Chứng minh sender/Client identity hoặc mint token mới. | Rotate key/secret, disable/revoke Client/grants theo scope, kiểm issued tokens. |
| **Signed URL / one-time ticket** | Dùng capability của link. | Invalidate ticket/object access, đánh giá lạm dụng và thiết kế one-time TTL. |
| **ID token** | Lộ dữ liệu identity claims và có thể bị lạm dụng bởi implementation sai. | Xác định OIDC context, không coi ID token là RS access token; revoke/session actions theo policy. |

**Không chỉ xóa local token**: bản sao trong URL logs có thể vẫn tồn tại và được attacker đọc. Nếu token đã bị lộ, cần xem khả năng sử dụng đến khi revoke/expire và những quyền đã được truy cập.

### 21.1. RFC 7009 và cơ chế admin

OAuth revocation endpoint theo RFC 7009 cho Client yêu cầu thu hồi token theo quyền của nó. Một **admin management API** có thể revoke theo family/grant/user/session với RBAC/approval và audit, nhưng không phải chức năng admin toàn quyền được RFC 7009 chuẩn hóa.

### 21.2. Cửa sổ hiệu lực của revocation

Nếu RS cache introspection `active=true` còn hạn, revoke ở AS không nhất thiết làm RS từ chối ngay. Cần định nghĩa và đo **revocation SLO**, event invalidation hoặc online check cho API nhạy cảm.

### 21.3. Refresh token lộ trong URL sau rotation

Nếu refresh token bị copy vào log nhưng đã consumed, AS vẫn cần xử lý **reuse/replay**. Không coi token cũ vô hại tuyệt đối nếu hệ thống có grace overlap rộng hoặc source-of-truth state có lỗi consistency.

## 22. Xử lý sự cố: ví dụ một link bị dán vào ticket hỗ trợ

Giả sử một người dùng báo lỗi bằng cách gửi:

```text
https://app.example.com/dashboard?access_token=opq_DEMO_EXPOSED
```

**Đây là credential exposure incident**, không chỉ là một issue UI.

### 22.1. Triage ban đầu

- Xác định giá trị đó là **raw OAuth token thật** hay placeholder, không dán lại vào các kênh mới.
- Xác định type/token owner/issuer/audience/exp qua **hệ thống có thẩm quyền**, chỉ khi người điều tra có quyền.
- Kiểm ticket/chat/attachments có được index, sync, notify hay chia sẻ với bên thứ ba không.
- Đánh giá mức độ rủi ro và quyết định revoke ngay theo incident policy.
- Bảo toàn **metadata tối thiểu** như request/ticket ID, timestamp và token fingerprint HMAC.

### 22.2. Điều tra phạm vi

- Token đã được dùng để gọi API nào và response authorization ra sao?
- Có refresh token cùng phiên/grant bị lộ không?
- Có logs/analytics/APM/CDN lưu URL chứa token không?
- Token đã expired/revoked ở AS chưa, và RS cache có còn active không?
- Có đối tác bên ngoài nhận URL/preview hay không?
- Có cần notification và hạn chế quyền xem incident/ticket không?

### 22.3. Khống chế

- Revoke token/family/grant theo loại credential và threat model.
- Không cho Client tiếp tục phát token vào URL; triển khai hotfix hoặc tắt feature bị lỗi theo policy.
- Hạn chế quyền truy cập bản ghi đã lộ, redaction/deletion theo quy trình được phép và khả thi.
- Review data retention và bên xử lý thứ ba; không khẳng định raw token đã biến mất khỏi backup nếu chưa xác minh.
- Kiểm hiệu lực RS denial trong SLO; không hứa “revoke tức thì trên mọi node” khi cache còn hạn.

## 23. Runbook rò rỉ token qua URL

### Bước 1 — Nhận diện và phân loại

Xác định **path/query/fragment**, loại credential, issuer, Client, RS audience, expiry, nơi URL đã xuất hiện. Không sao chép raw token sang report thông thường.

### Bước 2 — Đánh giá độ lan truyền

Kiểm browser/client telemetry, proxy/access logs, CDN/WAF, APM, analytics, support tools, HAR, crash reports và redirect destinations. Đánh dấu từng nguồn **confirmed / likely / unknown**.

### Bước 3 — Đánh giá tác động hiện tại

Xác minh token còn active không, có sender constraint không, scope/audience quyền gì, Client/grant còn cấp token mới được không, có các API actions đáng nghi không.

### Bước 4 — Containment

Revoke phù hợp; nếu refresh token hoặc Client secret bị lộ thì áp hành động rộng hơn access-token-only. Với mất Client credential, cần rotate/disable credential. Giới hạn leak surface tạm thời và chuẩn bị thông báo theo policy.

### Bước 5 — Sửa nguyên nhân gốc

Loại token khỏi URL, chuyển sang Authorization header/BFF/code flow, điều chỉnh redirects, Referrer-Policy, callback page, log redaction và third-party SDKs.

### Bước 6 — Xử lý dữ liệu đã thu thập

Xác định nơi lưu bản ghi chứa credential; hạn quyền, redaction/deletion theo luật/quy trình và retention. Đừng xóa audit cần thiết để điều tra một cách tùy tiện; cũng đừng giữ raw bearer token không giới hạn.

### Bước 7 — Kiểm kết quả

Dùng synthetic tokens/canaries trong môi trường kiểm thử để chắc chắn không còn log raw URL token, callback không gọi analytics trước khi dọn URL, RS từ chối token revoked trong SLO và Client không tái tạo anti-pattern.

### Bước 8 — Đóng sự cố

Ghi timeline, tài sản ảnh hưởng, nơi leak, evidence, impact, revocation/propagation results, owner và regression tests. Không công bố raw token trong postmortem.

## 24. Dòng thời gian leak và revoke: hiểu độ trễ

Ví dụ:

```text
10:00:00  Client mở /dashboard?access_token=T.
10:00:01  CDN/access log nhận URL chứa T.
10:00:02  Analytics SDK gửi current URL chứa T.
10:00:05  Security phát hiện T trong log.
10:00:08  AS commit revoke T.
10:00:10  RS còn cache active=true hợp lệ đến 10:00:15.
10:00:15  RS cache hết hạn, introspect lại -> active=false.
```

Bốn câu hỏi độc lập:

1. **T xuất hiện ở đâu?** Log CDN, analytics, browser, ticket?
2. **Bên nào có khả năng đọc T?** Operator, vendor, attacker đã compromise tài khoản?
3. **T có được dùng ngoài luồng hợp lệ trước revoke không?** Kiểm RS audit, đừng suy từ việc URL tồn tại.
4. **Đến khi nào RS ngừng chấp nhận T?** Dựa kết quả thực tế và revocation SLO.

Nếu AS đã commit revoke nhưng RS vẫn chấp nhận do positive cache còn hạn, đây có thể là giới hạn đã thiết kế hoặc vi phạm SLO, **không có nghĩa AS không thu hồi**.

### 24.1. Revoke không đảo ngược những hành động đã xảy ra

Một access token bị lộ lúc 10:00:00 có thể được dùng để đọc dữ liệu lúc 10:00:04. Revoke lúc 10:00:08 **ngăn sử dụng tiếp theo theo policy**, không thể thu hồi thông tin đã được tải xuống hoặc tự rollback mọi giao dịch đã commit.

## 25. Case study A — OAuth callback lộ code qua analytics

### 25.1. Bối cảnh

Một SPA dùng Authorization Code + PKCE. Callback:

```text
https://app.example.com/oauth/callback?code=CODE_DEMO&state=STATE_DEMO
```

Ứng dụng khởi động analytics SDK trước khi xử lý callback. SDK gửi `location.href` chứa code/state tới analytics provider.

### 25.2. Đánh giá rủi ro

- Giá trị trong URL là **authorization code**, không phải access token.
- Code thường ngắn hạn, một lần và ràng buộc với PKCE/Client.
- Lộ code vẫn cần xử lý, nhưng attacker không thể mặc định đổi code nếu thiếu verifier/binding.
- State có thể là dữ liệu liên kết phiên; không nên lộ.
- Provider analytics có thể giữ URL trước khi app gọi `replaceState`.

### 25.3. Khắc phục

Callback tối giản, xử lý code/state sớm và dọn URL, không gửi full callback URL tới analytics, bật `Referrer-Policy: no-referrer` và secure callback headers, kiểm PKCE/state/issuer, audit authorization-code reuse. Đánh giá retention dữ liệu đã gửi cho vendor và hạn chế quyền truy cập.

### 25.4. Bài học

**Đừng đánh đồng code với Bearer access token**, nhưng cũng không bỏ qua leak chỉ vì code là một lần. Đường leak thực tế nằm ở **Client analytics initialization order**.

## 26. Case study B — Backend đưa opaque access token vào download URL

### 26.1. Bối cảnh

Một Client muốn tải báo cáo và tạo link:

```text
https://reports-api.example.com/files/weekly.csv?access_token=opq_ACCESS_TOKEN_DEMO
```

Link được gửi qua email cho nhân viên; email service tạo preview, gateway và CDN log query. Một nhân viên khác có thể xem đường dẫn đầy đủ trong ticket.

### 26.2. Tác động

Bearer access token có thể được trình lại với Reports API khi còn active, đúng audience và scope. Người đọc link có thể không chỉ tải đúng file nếu token cấp scope rộng hơn (ví dụ `reports:read` áp dụng cho nhiều reports và business authorization yếu).

### 26.3. Sửa thiết kế

Ưu tiên yêu cầu Client được xác thực gửi `Authorization: Bearer T` qua HTTPS để tải file, hoặc dùng BFF/proxy. Nếu cần chia sẻ một link tải, cân nhắc **one-time or short-lived resource-specific ticket** (không phải OAuth access token), kèm policy về prefetch, expiry, scope đối tượng và revocation.

### 26.4. Giảm hậu quả

RS phải kiểm owner/tenant/report permissions, scope/audience chính xác. Không cho một token `reports:read` trở thành “quyền tải mọi file” chỉ vì API nhận đúng token.

## 27. Case study C — Mobile deep link chứa refresh token

### 27.1. Bối cảnh

Một app native thực hiện login trên browser, sau đó web backend redirect:

```text
mytasks://login-success?refresh_token=opq_REFRESH_TOKEN_DEMO
```

Người viết ứng dụng muốn “gửi token vào app để tránh một API call nữa”. Đây là anti-pattern có blast radius lớn: refresh token có thể sống lâu và dùng để xin access token mới.

### 27.2. Rủi ro

- URI có thể bị app handler/SDK/debugger quan sát.
- Token có thể được ghi ở OS logs/crash analytics tùy nền tảng.
- Có khả năng leak qua app links, clipboard, screenshots hoặc error reporting.
- Nếu token Bearer không sender-bound và AS Client binding yếu, attacker có thể làm mới access token.

### 27.3. Khắc phục

Dùng Authorization Code + PKCE dành cho native apps (RFC 8252), callback mang **code** chứ không mang refresh token, app đổi code qua token endpoint phù hợp. Lưu refresh token trong protected storage, rotation/sender constraint và revocation policy. Revoke những refresh tokens đã lộ theo scope.

## 28. Case study D — Referrer policy cấu hình sai

### 28.1. Bối cảnh

Legacy app vẫn có URL chứa credential trong query và một policy cho phép gửi full URL khi điều hướng. Trang tải tài nguyên bên thứ ba.

### 28.2. Quan sát

Một số requests có:

```http
Referer: https://legacy.example.com/view?access_token=opq_ACCESS_TOKEN_DEMO
```

Dấu vết được xác nhận trong request logs của destination được phép kiểm toán. Không giả định mọi browser đều gửi full referrer; hệ thống điều tra xác định **policy và request thực tế**.

### 28.3. Khắc phục

- Sửa **gốc**: không đưa access token vào URL.
- Tạm giảm rủi ro bằng `Referrer-Policy: no-referrer` trên trang nhạy cảm.
- Loại third-party resources trước khi dọn URL.
- Revoke token đã lộ, kiểm logs/vendor retention và hiệu lực ở RS.
- Tạo regression test đo referrer thực tế trên môi trường browser hỗ trợ.

## 29. Những sai lầm thiết kế hay gặp

| Sai lầm | Tại sao không an toàn | Cách sửa |
|---|---|---|
| `?access_token=T` cho GET API. | Query đi vào nhiều logs/history/analytics. | Authorization header với TLS và redaction. |
| Chuyển T từ query sang path. | Path vẫn bị log và chia sẻ. | Không đặt raw token trong URL. |
| Đưa T vào fragment để “server không thấy”. | JS/extension/history/analytics vẫn có thể thấy. | Code+PKCE; token exchange đúng kênh. |
| Dùng HTTPS rồi coi URL là secret. | TLS terminator và endpoint vẫn thấy URL. | Bảo vệ ở application/observability layer. |
| Tắt referrer rồi giữ token trong URL. | Chỉ chặn một đường leak. | Bỏ token khỏi URL, dọn logs và Client flow. |
| `replaceState` sau khi analytics đã chạy. | SDK có thể đã gửi URL trước đó. | Callback tối giản, dọn/không thu thập từ đầu. |
| Log nguyên `request_uri` mọi request. | Vô tình thu token/query/code/ticket. | Route template và allowlisted metadata. |
| SDK gửi `location.href` mặc định. | URL nhạy cảm rời ứng dụng. | Sanitize before capture/omit callback route. |
| `access_token` trong download link gửi email. | Link preview/forwarding tiết lộ credential API. | Resource-specific short-lived ticket/BFF. |
| Refresh token trong mobile deep link. | Credential dài hạn đi qua URL handlers. | Native code flow + PKCE. |
| Chỉ revoke access token khi refresh token cũng lộ. | Attacker tiếp tục xin token mới. | Revoke family/grant và xem xét Client credentials. |
| Coi `active=true` là xác thực người đang cầm token. | Bearer token bị lấy cắp vẫn có thể active. | Sender constraint khi phù hợp, scope/audience/object policy. |
| Không giới hạn introspection cache TTL. | Token revoked tiếp tục được RS chấp nhận. | TTL/SLO và invalidation. |
| Tin rằng xóa dashboard logs là xóa hết leak. | Raw ingests/backups/vendor có thể còn. | Data mapping, remediation/retention và audit. |
| Bật query Bearer fallback “để tương thích”. | Duy trì attack surface cũ. | Migrate Client có kế hoạch, cảnh báo và disable fallback. |
| Signed URL có TTL rất dài. | URL vẫn là bearer capability. | Resource/lifetime/one-time controls theo risk. |
| Dùng cùng access token cho Tasks và Billing vô hạn. | Một leak mở rộng blast radius. | Scope/audience hẹp và TTL phù hợp. |

## 30. Ma trận kiểm thử chống rò rỉ URL

Kiểm thử phải kiểm **đường token được truyền và dữ liệu bị lưu**, không chỉ thấy API trả HTTP 200.

| # | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| 1 | Client gửi Bearer token trong `Authorization` header. | RS xác minh hợp lệ, không phản chiếu token vào URL. |
| 2 | Client gửi `?access_token=T` tới RS đã cấm query method. | Từ chối theo contract, không log raw T. |
| 3 | Client gửi `/v1/token/T`. | Route không nhận raw Bearer token, không log giá trị. |
| 4 | Client gửi cả header và query token. | Không chọn token tùy tiện; xử lý error/contract nhất quán. |
| 5 | HTTPS request qua proxy có URL query T. | Proxy logging redacts hoặc không ghi query. |
| 6 | CDN/WAF access logs. | Không chứa bearer/refresh tokens trong URL. |
| 7 | APM thu thập `http.url`/`url.full`. | Mask/drop sensitive params, không giữ full raw URL. |
| 8 | Frontend analytics page-view của callback. | Không gửi `code`/`state`/token tới vendor. |
| 9 | Browser history sau callback. | URL hiển thị được dọn theo flow, không lưu token do Client tạo. |
| 10 | Browser `location.hash` chứa token. | Security test fail đối với implicit-style token delivery. |
| 11 | Third-party script đọc URL trước callback cleanup. | Callback script isolation hoặc order ngăn leak. |
| 12 | Cross-origin request có `Referer`. | Sensitive callback policy hạn chế đúng, không lộ query. |
| 13 | Same-origin request sau callback. | Không tiết lộ query token qua Referer/logs. |
| 14 | Redirect `Location` từ callback. | Không copy token/code/query nhạy cảm sang target. |
| 15 | Open redirect parameter `next`. | External unapproved destination bị từ chối. |
| 16 | Code Flow callback `?code=C&state=S`. | Client kiểm state/PKCE/issuer, xử lý một lần. |
| 17 | Authorization code bị replay. | AS từ chối và áp code reuse policy. |
| 18 | Refresh token ở query. | Test/scan phát hiện và ngăn Client phát URL. |
| 19 | Refresh token trong deep link native. | Không vận chuyển RT qua callback URL. |
| 20 | OAuth access token trong email link. | Không tạo link; cần resource-bound capability thay thế nếu cần. |
| 21 | One-time ticket bị email link-preview truy cập. | Không thực thi action nguy hiểm chỉ bởi prefetch; redemption policy an toàn. |
| 22 | Signed download URL bị forward. | Quyền chỉ trong object/time/action được cấp, không là OAuth API token. |
| 23 | Token còn hạn bị lộ trong ticket. | Incident workflow revoke và đánh giá blast radius. |
| 24 | Token revoked nhưng RS cache `active=true`. | Đo đúng revocation SLO, không hứa tức thì. |
| 25 | Token expired trong URL. | RS từ chối theo expiration, xử lý retained credential exposure. |
| 26 | Header `Authorization` xuất hiện trong log. | Redaction cả headers; không chỉ xử lý URL. |
| 27 | Lỗi API phản chiếu query token trong body. | Error response không chứa token. |
| 28 | Error/stack trace ghi raw request URL. | Exception sanitizer/route template hoạt động. |
| 29 | HAR file hỗ trợ kỹ thuật. | Quy trình sanitize trước khi upload/ticket. |
| 30 | Browser extension/third-party scripts trên trang login. | Review risk surface, callback tối giản, CSP. |
| 31 | Mobile crash reports ghi deep-link URI. | Token/code redacted/omitted. |
| 32 | CI scanner tìm `access_token=` trong source URL patterns. | Cảnh báo, chặn anti-pattern mới theo policy. |
| 33 | Automated test chụp request-target. | Không có token trong path/query, kể cả redirect chain. |
| 34 | BFF trả token bằng redirect URL tới browser. | BFF không đưa token vào `Location`. |
| 35 | Multiple issuer callback. | Issuer validation, không đổi code với AS sai. |
| 36 | Wrong-audience token được attacker trình tại Billing API. | RS từ chối dù AS có thể active=true cho Tasks. |
| 37 | Token đúng scope nhưng sai tenant/object. | Business authorization từ chối. |
| 38 | Opaque token lộ trong URL, AS introspection unavailable. | RS fail closed khi không có cache hợp lệ. |
| 39 | URL có query param tên lạ chứa secret. | Logging allowlist/structural redaction ngăn lộ, không chỉ denylist. |
| 40 | Token dài bị URL encode/double encode. | Sensitive credential handling phát hiện hoặc không ghi URL thô. |
| 41 | Redirect từ HTTPS tới HTTP. | Không gửi bearer token hay authorization code nhạy cảm sai kênh; policy/TLS chặn. |
| 42 | CDN cache response cho bearer URL. | Cache policy đúng, không chia sẻ dữ liệu riêng giữa users. |
| 43 | Bearer token có DPoP/mTLS sender binding. | Attacker chỉ có chuỗi token không dùng được khi thiếu proof/cert. |
| 44 | Attacker có cả token và sender key. | Không coi binding đủ; revoke/expiry/monitoring vẫn hoạt động. |
| 45 | Chat preview tự gọi URL có token. | Không có OAuth token trong URL; one-time link không gây action nhạy cảm tự động. |
| 46 | Analytics vendor lưu URL cũ. | Remediation đánh giá data retention/contract, không khẳng định đã xóa mọi bản sao. |
| 47 | Admin revoke token, RS ở hai regions. | Xác minh RS reject trong SLO sau commit. |
| 48 | Refresh family bị revoke. | Không còn cấp access token mới từ RT đã lộ. |
| 49 | URL không có token nhưng có `state` chứa PII. | State không mang PII/plain secrets; telemetry lọc callback params. |
| 50 | App copy link/share functionality. | Không chèn credentials vào URL chia sẻ. |

### 30.1. Synthetic-token test không tạo leak thật

Thay token production bằng **canary token giả** đủ nhận diện trong test:

```text
CANARY_DO_NOT_ACCEPT_AS_TOKEN_001
```

Tự động quét request targets, logs, analytics payloads, redirect URLs và error reports ở môi trường kiểm thử. Một test pass khi canary **không rời những phạm vi được phép** và Client không tạo bearer-token URLs; không dùng giá trị canary như credential có quyền thực.

### 30.2. Test URL/referrer trên trình duyệt

Cần kiểm cả:

- Browser có chính sách mặc định khác nhau và Referrer-Policy của ứng dụng.
- Redirect same-origin/cross-origin.
- Third-party scripts/analytics khởi tạo trước và sau callback cleanup.
- Fragment vs query/path ở HTTP request-target.
- Copy/share và history behavior có thể xác minh trong môi trường kiểm thử.

Không suy kết quả referrer chỉ từ một browser hoặc ghi nhận “fragment được gửi trong Referer” trái với hành vi chuẩn.

## 31. Detection và alerting cho token trong URL

### 31.1. Các tín hiệu có thể dùng

| Signal | Gợi ý xử lý |
|---|---|
| Số request có query key `access_token`, `refresh_token` tăng. | Báo chống anti-pattern, nhưng không log giá trị. |
| Callback có `access_token`/`id_token` trong front channel không được phép. | Security alert về flow sai/deprecated. |
| Edge logs chứa canary token trong URL. | Sửa logging/Client, đánh giá lưu trữ dữ liệu. |
| Analytics ingest URL callback chứa `code`. | Tắt/sanitize, remediation với vendor. |
| URL redirects đưa sensitive params sang origin ngoài allowlist. | Block redirect và audit. |
| Token revoke sau exposure nhưng RS vẫn chấp nhận quá SLO. | Incident về invalidation/caching. |
| Refresh token bị reuse sau khi xuất hiện trong URL. | Điều tra replay/family compromise. |
| Tăng unusual API calls dùng token lộ. | Triage access-token theft và data impact. |

### 31.2. Không thu raw token chỉ để detect

Detector có thể kiểm **tên query parameter, route template, sự tồn tại của pattern** mà không ghi raw giá trị. Nếu pipeline đã nhận URL thô ở memory để xử lý, redaction tại agent/edge phải diễn ra trước khi export.

Tạo HMAC fingerprint trong hệ thống được phép nếu cần correlation forensic; không đưa fingerprint có cardinality cao vào mọi metric label.

## 32. Checklist review thiết kế khi có URL mang credential

Trước khi duyệt luồng mới, cần trả lời:

1. URL có chứa **OAuth access token, refresh token, authorization code, state hay one-time ticket** không?
2. Thành phần đó nằm trong **path, query hay fragment**?
3. URL có đi qua browser history, redirect, analytics, referrer, copy link, email/chat hoặc deep link không?
4. CDN, gateway, WAF, reverse proxy, server logs và APM ghi những trường URL nào?
5. TLS kết thúc ở đâu, ai có quyền đọc request-target sau TLS termination?
6. Có dùng đúng **Authorization header** để truyền Bearer access token cho RS không?
7. Có đang bật URI query bearer fallback vì tương thích legacy không?
8. Có thể thay bằng **Authorization Code + PKCE** hoặc BFF/session cookie không?
9. Nếu dùng one-time ticket, quyền có bị giới hạn theo resource/action/expiry và chống replay không?
10. Có cách ngăn link preview/prefetch thực hiện hành động có quyền ngoài ý muốn không?
11. Callback có third-party scripts, error reporters, analytics trước khi dọn URL không?
12. Có `Referrer-Policy` phù hợp cho trang xử lý credential và callback không?
13. Có open redirect, untrusted `next` hoặc copy query sang `Location` không?
14. Native/mobile có đưa refresh token vào custom-scheme callback không?
15. Token có scope/audience/lifetime tối thiểu để giảm blast radius khi bị lộ không?
16. DPoP/mTLS sender constraint có được xác minh ở đúng AS/RS không?
17. Khi revoke token lộ, RS introspection cache bị giới hạn theo SLO thế nào?
18. Có quy trình dọn/hạn chế dữ liệu chứa credential ở logs, vendors, HAR, backups không?
19. Có test negative để chứng minh **không tạo URL token** và **không log raw URL** không?
20. Có incident runbook phân biệt access token, refresh token, authorization code và signed link không?
21. Người xử lý ticket có thể vô tình sao chép token sang công cụ khác không?
22. Có metric/cảnh báo phát hiện callback query nhạy cảm mà **không thu credential thô** không?

## 33. Những câu hỏi tự kiểm tra

**1.** Opaque access token không giải mã được. Đặt nó trong URL có an toàn không?  
**Trả lời:** Không. Token vẫn là Bearer credential; người có chuỗi token có thể thử gọi RS trong quyền được cấp.

**2.** Token trong URL query có đi qua proxy HTTPS không?  
**Trả lời:** Proxy là TLS endpoint có thể nhìn request-target sau khi giải mã và có thể log query. Một người chỉ nghe lén mạng với TLS đúng thì không tự thấy full query.

**3.** Chuyển `?access_token=T` thành `/tokens/T` có hết leak không?  
**Trả lời:** Không. Path cũng thường được ghi log/history và chia sẻ.

**4.** Fragment `#access_token=T` có xuất hiện trong HTTP request đầu tới web server không?  
**Trả lời:** Không, fragment không nằm trong HTTP request-target thông thường; nhưng JS, extension, history, copy/share và analytics có thể làm lộ nó.

**5.** HTTP `Referer` có luôn gửi full query cho third-party origin không?  
**Trả lời:** Không. Nó phụ thuộc Referrer-Policy/browser/request context; nhiều browser hiện đại giảm cross-origin referrer còn origin. Cần kiểm hành vi thực, không dựa vào giả định.

**6.** HTTP `Referer` thường có chứa fragment không?  
**Trả lời:** Không. Fragment bị loại khỏi referrer; rủi ro fragment thường đến từ Client script/extension/history và việc app chủ động gửi nó đi.

**7.** Có thể dùng `Referrer-Policy: no-referrer` rồi giữ access token trong URL không?  
**Trả lời:** Không nên. Header chỉ giảm một đường rò rỉ, không chặn logs/history/analytics/copy links.

**8.** Một callback `?code=C&state=S` có giống `?access_token=T` không?  
**Trả lời:** Không. Code dùng một lần, ngắn hạn, ràng buộc PKCE/Client; Bearer access token dùng trực tiếp tại RS. Tuy vậy code/state vẫn cần bảo vệ và giảm log exposure.

**9.** PKCE có bảo vệ access token bị đưa vào URL sau token exchange không?  
**Trả lời:** Không. PKCE bảo vệ authorization code flow; access token bị lộ vẫn là credential.

**10.** RFC 6750 có mô tả query method không và có nên dùng không?  
**Trả lời:** Có mô tả URI query method (`2.3) nhưng không khuyến nghị vì rủi ro bảo mật; ưu tiên Authorization header.

**11.** `Cache-Control: no-store` có tự xóa access token khỏi CDN access logs không?  
**Trả lời:** Không. HTTP caching control và logging là hai cơ chế khác nhau.

**12.** BFF có thể trả refresh token bằng redirect URL để browser lưu không?  
**Trả lời:** Không nên. BFF thường giữ token server-side và dùng session cookie bảo vệ; trả token bằng `Location` làm lộ credential.

**13.** Signed URL cho download có phải hoàn toàn an toàn vì đã ký không?  
**Trả lời:** Không. Đó có thể là Bearer capability; ai có link còn hạn có thể tải trong giới hạn quyền. Cần TTL, object binding, chống lạm dụng và hạn chế logging.

**14.** Một WebSocket browser Client không đặt custom Authorization header được. Có nên cho raw refresh token vào query không?  
**Trả lời:** Không. Cần kiến trúc thay thế như BFF/session hoặc short-lived one-time connection ticket được review, không dùng refresh token OAuth trong URL.

**15.** Analytics SDK đã gửi full callback URL rồi app mới gọi `replaceState`. Token đã an toàn chưa?  
**Trả lời:** Chưa. Dữ liệu có thể đã đến vendor; dọn URL không đảo ngược việc đã gửi.

**16.** Admin revoke token lộ ở AS. Tại sao RS vẫn có thể nhận trong vài giây?  
**Trả lời:** RS/AS introspection cache và propagation có độ trễ; cần đo so với revocation SLO.

**17.** Token lộ trong URL là refresh token. Chỉ revoke một access token có đủ không?  
**Trả lời:** Không. Attacker có thể xin access token mới; cần revoke refresh family/grant theo policy và xem xét các token liên quan.

**18.** Có nên log 6 ký tự đầu của raw token để điều tra không?  
**Trả lời:** Tránh trong logging thường. Dùng ID nội bộ hoặc HMAC fingerprint được quản lý để correlation mà không lộ một phần secret.

**19.** RS introspection trả `active=true` cho access token bị lấy từ URL. Điều đó chứng minh người gọi là Client hợp lệ không?  
**Trả lời:** Không. Với Bearer-only token, `active=true` mô tả token state, không xác minh danh tính người đang cầm token.

**20.** Một Client gửi token Tasks tới Billing, AS trả active true. Billing có được chấp nhận không?  
**Trả lời:** Không. Billing phải kiểm exact audience và operation/scope/object authorization.

**21.** Nếu URL leak đã vào nhiều backups, có thể tuyên bố “đã xóa hoàn toàn” sau khi xóa dashboard không?  
**Trả lời:** Không. Cần kiểm raw ingests, retention, vendor copies/backups; revoke làm token không còn sử dụng theo policy nhưng không chứng minh dữ liệu đã được xóa mọi nơi.

**22.** Kiểm thử quan trọng nhất để ngăn tái diễn là gì?  
**Trả lời:** Xác minh không có OAuth bearer token trong URL ở bất kỳ bước Client/redirect/API nào, kiểm redaction tại mọi logging hop và kiểm revocation/introspection khi token giả lập bị lộ.

## 34. Tài liệu tiêu chuẩn tham khảo

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token, Authorization header (`2.1), form body (`2.2), URI query (`2.3) và cân nhắc bảo mật.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code/Implicit grants, token response và redirect URI, Client/AS/RS roles.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE, hạn chế authorization code interception.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): native authorization flow, external user-agent và redirect handling.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): giảm token leakage, không khuyến nghị implicit grant, bảo vệ refresh token và Client.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection `active`, metadata và caller authorization.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint và hiệu lực token liên quan.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience hạn chế blast radius khi token bị lộ.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens và mTLS identity.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender binding giảm rủi ro access/refresh token bị sao chép mà thiếu khóa.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token khác opaque trong validation/revocation, không khác ở rủi ro raw Bearer token được đặt trong URL.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): giảm issuer mix-up trong callback đa AS.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT type/key/issuer/audience validation và token confusion.

**Kết luận:** **Rò rỉ trong URL** là một rủi ro thiết kế thường gặp khi access token, refresh token hoặc secret khác đi vào **path, query hay fragment**. Query/path có thể tới proxy/server logs; fragment không đi trong HTTP request-target thông thường nhưng vẫn có thể bị browser scripts, extension, lịch sử hoặc analytics tiết lộ. **HTTPS, Referrer-Policy và dọn URL bằng `replaceState` không thay việc loại token khỏi URL ngay từ kiến trúc.** Đối với OAuth API, ưu tiên **`Authorization: Bearer` qua TLS**, với **Authorization Code + PKCE/BFF** phù hợp để không vận chuyển token qua front channel. Khi leak xảy ra, phải **phân loại token, giới hạn truy cập vào bản sao đã lộ, thu hồi đúng family/grant/token, kiểm introspection/cache SLO và sửa mọi logging/redirect/analytics hop**. Dù token là opaque hay JWT, scope, audience, lifetime, sender constraint, authorization tại RS và fail-closed vẫn là các lớp bảo vệ cần thiết.
