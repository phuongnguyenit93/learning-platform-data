# Rò rỉ trong browser history của OAuth 2.0 opaque access token

**Chương:** Token leakage  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **opaque access token** là một credential thường có dạng chuỗi ngẫu nhiên không mang claims mà Resource Server (RS) có thể tự đọc. Khi nhận token, RS thường xác minh trạng thái với **Authorization Server (AS)** thông qua **token introspection (RFC 7662)**. Dù không đọc được nội dung token, người lấy được **raw bearer token** còn hiệu lực vẫn có thể thử sử dụng nó ở API có audience/scope phù hợp. Vì vậy, **nơi token xuất hiện** quan trọng không kém cơ chế phát hành và xác minh.

**Rò rỉ trong browser history** xảy ra khi một credential nhạy cảm được đưa vào URL mà trình duyệt có thể hiển thị, ghi lại hoặc đồng bộ trong lịch sử điều hướng. URL cũng có thể bị sao chép vào bookmark, clipboard, screenshot, crash report, analytics, log reverse proxy hoặc truyền một phần qua HTTP `Referer`. Khả năng ghi/đồng bộ URL khác nhau giữa trình duyệt, cấu hình, chế độ riêng tư và cách ứng dụng điều hướng; **không nên dựa vào một trình duyệt cụ thể không lưu URL để bảo vệ token**.

**Nguyên tắc cốt lõi:** **không đưa access token, refresh token hoặc credential dài hạn vào URL**, dù là query, path hay fragment. Với API, ưu tiên **`Authorization: Bearer <token>` qua HTTPS theo RFC 6750**; với ứng dụng trình duyệt, dùng luồng **Authorization Code + PKCE** hoặc kiến trúc **Backend for Frontend (BFF)** phù hợp. Cả hai vẫn phải xử lý **authorization code** trên callback cẩn thận, vì code thường xuất hiện ngắn hạn trong URL và cũng là credential có thể bị lạm dụng khi bị lộ.

Bài học đi qua **cơ chế URL/history**, các đường rò gián tiếp, giới hạn của `history.replaceState` và `Referrer-Policy`, lựa chọn luồng OAuth, bảo vệ introspection/cache/thu hồi, quy trình ứng cứu và bộ kiểm thử thực tế.

## 1. Browser history lưu điều gì, và vì sao token trong URL nguy hiểm?

Một URL có thể được chia thành:

```text
https://app.example.test/callback?access_token=TOKEN_VALUE#section
|_____| |______________| |_______| |________________________| |_____|
 scheme       host          path            query             fragment
```

Trình duyệt dùng URL để điều hướng, hiển thị địa chỉ và quản lý các mục trong **session history**. Một số trình duyệt còn có **lịch sử truy cập lâu dài**, tính năng khôi phục phiên, đồng bộ nhiều thiết bị hoặc gợi ý URL. Cách các thành phần đó lưu query/fragment và thời gian lưu giữ **phụ thuộc trình duyệt và cấu hình**, nhưng ứng dụng không kiểm soát được mọi bản sao.

Khi một **bearer access token** xuất hiện trong URL, rủi ro không chỉ là “người nhìn thấy thanh địa chỉ”. URL có thể được:

- Lưu vào mục lịch sử hoặc session restoration, sau đó được người khác sử dụng cùng profile trình duyệt xem lại.
- Sao chép khi người dùng bấm **Copy link**, tạo bookmark, chia sẻ qua chat hoặc chụp ảnh màn hình.
- Ghi vào **access log** của web server, reverse proxy, CDN hoặc WAF nếu nằm trong query/path của HTTP request.
- Gửi cho công cụ **analytics, APM, error reporting, session replay, link preview** khi chúng thu thập URL hiện tại.
- Lộ qua **`Referer`** trong một số điều kiện, đặc biệt khi điều hướng hoặc tải tài nguyên cùng origin; chính sách referrer hiện đại có thể hạn chế cross-origin nhưng không biến URL chứa token thành an toàn.
- Bị tiện ích trình duyệt, script cùng origin hoặc mã độc trên endpoint đọc, tùy quyền và môi trường.

**Hậu quả:** một người chỉ có URL đã sao chép có thể cũng có raw access token. Đối với token Bearer chưa hết hạn và chưa bị thu hồi, RS có thể trả `active: true` khi introspect. **Opaque không đồng nghĩa với vô dụng khi bị lộ**.

### Browser history khác HTTP cache và storage

| Thành phần | Chứa gì? | Điều không được nhầm |
|---|---|---|
| **History/session history** | Các URL hoặc trạng thái điều hướng mà trình duyệt lưu theo hành vi của nó. | `Cache-Control: no-store` **không tự xóa history**. |
| **HTTP cache** | Response có thể được lưu theo cache policy. | Một response không được cache **không bảo đảm URL request không từng được ghi lại**. |
| **localStorage/sessionStorage/IndexedDB** | Dữ liệu ứng dụng ghi vào storage phía Client. | Không phải history; vẫn có nguy cơ XSS, extension và chia sẻ quyền script. |
| **Cookie** | Dữ liệu phiên tự động gắn với request theo domain/path/SameSite. | Cookie `HttpOnly` giảm truy cập bằng JavaScript, nhưng vẫn cần CSRF/session protection và không nên nhầm nó với OAuth access token. |
| **Server/proxy log** | Request URL, status, metadata, headers tùy cấu hình. | `history.replaceState` **không xóa được** bản sao đã vào log. |

**Không dùng một biện pháp của lớp này để tuyên bố đã giải quyết lớp khác.**

## 2. Những loại dữ liệu OAuth nào không nên xuất hiện trong history?

Không phải mọi giá trị trong authorization redirect có mức rủi ro như nhau. Đánh giá theo khả năng được sử dụng lại và nội dung tiết lộ:

| Giá trị | Vai trò | Rủi ro khi nằm trong URL/history |
|---|---|---|
| **Access token** | Credential Client trình cho RS để truy cập tài nguyên. | Với bearer token còn active, người có bản sao có thể thử gọi đúng audience/scope; **mức ưu tiên bảo vệ cao**. |
| **Refresh token** | Credential dùng tại AS để lấy access token mới. | Có thể kéo dài quyền truy cập; **không bao giờ đưa vào URL**. |
| **Authorization code** | Credential ngắn hạn, một lần sử dụng để đổi token ở AS. | Nếu bị lấy trước khi đổi, có thể bị thử dùng; **PKCE, Client binding, hạn ngắn và one-time use** làm giảm khả năng khai thác. |
| **ID token** | Token danh tính trong OpenID Connect, có thể chứa claims người dùng. | Có thể lộ thông tin cá nhân/phiên; **không dùng thay access token cho API**, không đưa vào URL như mặc định an toàn. |
| **`state`** | Liên kết authorization request với callback, hỗ trợ bảo vệ CSRF theo thiết kế. | Có thể xuất hiện trong callback; phải khó đoán và không được chứa secret/PII thô. |
| **`nonce`** | Trong OpenID Connect, giúp ràng buộc ID token với request theo profile. | Không dùng như nơi chứa secret/PII tùy ý; phải tạo/kiểm đúng luồng. |
| **Session identifier hoặc magic link token** | Credential phiên/đăng nhập ngoài phạm vi access token thuần. | Cũng có thể bị lộ và phát lại; cần thời hạn ngắn, one-time use và làm sạch URL theo thiết kế. |

**Authorization code trong query không đồng nghĩa với access token trong query.** Code có thể xuất hiện như một phần của luồng Authorization Code tiêu chuẩn; vì vậy cần **giảm thời gian tồn tại và xóa khỏi URL hiển thị sớm**, không phải bằng mọi giá đưa access token trực tiếp vào callback để “tránh code”.

### Một URL có thể chứa nhiều bí mật

```text
KHÔNG AN TOÀN:
https://app.example.test/welcome?access_token=opa_DEMO&refresh_token=R_DEMO

KHÔNG AN TOÀN:
https://api.example.test/orders?token=opa_DEMO

KHÔNG AN TOÀN:
https://app.example.test/#access_token=opa_DEMO&token_type=Bearer

CẦN XỬ LÝ CẨN THẬN:
https://app.example.test/auth/callback?code=CODE_DEMO&state=STATE_DEMO

URL ĐIỀU HƯỚNG SAU KHI XỬ LÝ:
https://app.example.test/app/orders
```

Mọi token, code và giá trị trong các ví dụ là **placeholder**, không phải credential thật. URL “sau khi xử lý” chỉ có path không nhạy cảm; Client/BFF giữ credential ở kênh phù hợp với kiến trúc.

## 3. Query, path và fragment: đường lộ không giống nhau

### 3.1. Token trong query string

```http
GET /orders?access_token=opa_DEMO_TOKEN HTTP/1.1
Host: api.example.test
```

Query string là một phần của **request-target** gửi đến web server qua HTTP. Dù dùng HTTPS, các thành phần **kết thúc TLS** như server/proxy/CDN/WAF có thể thấy URL và ghi nó vào log. URL còn có thể đi vào history, analytics, clipboard hoặc referrer.

**RFC 6750** có mô tả phương thức truyền bearer token trong URI query parameter, nhưng **không khuyến nghị** cách này vì rủi ro bảo mật liên quan đến URL, trong đó có log và history. Thiết kế mới nên dùng `Authorization` header theo quy định thay vì lấy việc “RFC có hỗ trợ một cú pháp” làm bằng chứng nó là lựa chọn an toàn.

### 3.2. Token trong path

```text
https://api.example.test/token/opa_DEMO_TOKEN/orders/42
```

Đổi token từ query sang path **không loại bỏ rủi ro**: path vẫn có thể nằm trong browser history, server log, CDN cache key, hệ thống giám sát và URL chia sẻ. URL routing có thể còn làm token đi qua nhiều tầng ứng dụng hơn.

### 3.3. Token trong fragment (`#...`)

```text
https://app.example.test/callback#access_token=opa_DEMO_TOKEN
```

Theo ngữ nghĩa URL/HTTP, **fragment không được trình duyệt gửi như một phần của HTTP request-target** khi lấy tài nguyên ban đầu từ server. Điều này **giảm một loại lộ qua request-target** so với query/path, nhưng **không làm fragment trở thành nơi lưu access token an toàn**.

Fragment vẫn có thể:

- Xuất hiện ở thanh địa chỉ, trong các URL mà người dùng sao chép/chia sẻ.
- Được đọc bằng `window.location.hash` bởi JavaScript có quyền chạy trên trang.
- Xuất hiện trong thông tin điều hướng, session history hoặc các bản ghi Client-side tùy cách trình duyệt/ứng dụng hoạt động.
- Bị mã bên thứ ba, extension hoặc XSS lấy khi có quyền truy cập URL.

**Fragment không được đưa vào HTTP `Referer` theo chuẩn referrer**, nhưng điều này **không ngăn** script/analytics đọc fragment rồi gửi nó trong một telemetry request riêng. Vì vậy, lời khuyên “chuyển token vào dấu `#` để không bị log” là không đủ.

### Ma trận nhanh

| Vị trí trong URL | Gửi tới server trong HTTP request-target ban đầu? | Có thể xuất hiện trong URL hiển thị/history? | Có thể bị JavaScript ở trang đọc? |
|---|---|---|---|
| **Query `?token=...`** | **Có**. | **Có**, tùy hành vi lưu của trình duyệt. | **Có**, qua `location.search`/`location.href`. |
| **Path `/token/...`** | **Có**. | **Có**. | **Có**, qua `location.pathname`/`location.href`. |
| **Fragment `#token=...`** | **Không** qua request-target HTTP ban đầu. | **Có thể**, tùy history/navigation. | **Có**, qua `location.hash`/`location.href`. |
| **Authorization request header** | Không nằm trong URL; được gửi dưới dạng HTTP header riêng. | **Không do cơ chế URL history**. | Script có thể có token trong bộ nhớ nếu tự quản lý; vẫn có rủi ro XSS. |

**HTTPS mã hóa đường truyền**, không thay đổi việc các endpoint tin cậy hoặc hệ thống phụ trợ có thể thấy và ghi URL.

## 4. Đường đi của một URL chứa token trong trình duyệt

Một “lần lộ history” có thể lan ra nhiều thành phần:

```mermaid
flowchart LR
    U["URL chứa token"] --> H["Thanh địa chỉ / session history"]
    U --> Q["Server / reverse proxy request log"]
    U --> J["Script / analytics / APM"]
    H --> SY["Browser sync / shared profile"]
    H --> CP["Bookmark / copy link / screenshot"]
    J --> EX["Telemetry storage / vendor"]
    Q --> SI["Centralized logs / SIEM"]
    CP --> AT["Người nhận link không được phép"]
    EX --> AT
    SI --> AT
    AT --> RS["RS: replay bearer token nếu active"]
```

Sơ đồ là **các kênh có thể xảy ra**, không khẳng định tất cả trình duyệt tự đồng bộ toàn bộ URL hoặc mọi dịch vụ analytics mặc định ghi token. Cần kiểm cấu hình thực tế và coi các bản sao đã phát tán là **khó xóa hoàn toàn từ một điểm duy nhất**.

### Ví dụ lịch trình lộ

```text
T0: AS phát opaque bearer token A, exp = T0 + 600 giây
T1: App điều hướng đến /callback?access_token=A
T2: Trình duyệt hiển thị URL; proxy và script có thể quan sát URL
T3: App dùng history.replaceState() để bỏ query khỏi URL hiện tại
T4: Token A đã từng được log/copy/sync trước T3 (có thể)
T5: Một bên không có quyền tìm thấy bản sao A và thử gọi RS
T6: RS introspect A -> active=true nếu chưa hết hạn/thu hồi
```

**Làm sạch URL tại T3 là biện pháp giảm thiểu**, không chứng minh token chưa hề lộ ở T2 hoặc các bản sao đã được thu hồi. Với bearer token, phản ứng sau khi phát hiện lộ là **thu hồi/thay thế credential**, chứ không chỉ xóa nó khỏi thanh địa chỉ.

## 5. HTTP `Referer`: rủi ro thực tế và các giới hạn

Khi một trang tải tài nguyên hoặc điều hướng sang URL khác, trình duyệt có thể gửi `Referer` để cho biết URL của trang trước đó, tùy **Referrer-Policy** và quy định trình duyệt. Tên HTTP header theo chuẩn viết là **`Referer`** (lỗi chính tả lịch sử); tên policy vẫn là **`Referrer-Policy`**.

### Tình huống lộ qua referrer

Giả sử trang hiện tại là:

```text
https://app.example.test/callback?access_token=opa_DEMO_TOKEN
```

Một script/link/resource cùng origin có thể tạo request mà `Referer` bao gồm **path và query** của URL nguồn theo policy. Nếu log của endpoint đích ghi `Referer`, raw token có thể bị sao chép thêm một lần.

```http
GET /assets/app.js HTTP/1.1
Host: app.example.test
Referer: https://app.example.test/callback?access_token=opa_DEMO_TOKEN
```

Đây là **ví dụ về điều kiện policy có thể cho phép full URL**, không phải cam kết mọi browser sẽ luôn gửi chính xác header như trên.

### Đừng nói “mọi liên kết cross-origin đều lộ full query”

Nhiều trình duyệt hiện đại áp dụng mặc định gần với **`strict-origin-when-cross-origin`**: request cùng origin có thể nhận URL referrer nhiều thông tin hơn, trong khi request HTTPS → HTTPS **khác origin** thường chỉ nhận origin; HTTPS → HTTP bị hạn chế. Tuy nhiên, policy có thể được **cấu hình khác**, các trình duyệt/phiên bản có thể khác, và vẫn còn đường lộ qua script, telemetry, log hoặc copy URL.

**Fragment không nằm trong HTTP `Referer`**. Nhưng đối với query/path, không được mặc định “trình duyệt hiện đại chắc chắn đã che token” nếu chưa kiểm chính sách và các nguồn ghi log khác.

### Referrer-Policy làm giảm nhưng không xóa rủi ro history

```http
HTTP/1.1 200 OK
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'self'; script-src 'self'
Cache-Control: no-store
```

Trong ví dụ, `Referrer-Policy: no-referrer` yêu cầu trình duyệt **không gửi referrer** từ tài liệu được trả về theo policy, còn CSP giúp hạn chế nguồn script theo cấu hình minh họa. `Cache-Control: no-store` liên quan đến HTTP caching. **Không header nào trong ba header trên tự xóa browser history** hoặc xóa bản sao token đã được ghi vào server log trước khi response được trả.

Nếu cần giới hạn referrer trên một liên kết cụ thể, ứng dụng có thể dùng `rel="noreferrer"` hoặc chính sách tương đương, nhưng **nó không biến URL mang credential thành an toàn để chia sẻ**.

## 6. OAuth Implicit Flow: vì sao fragment không còn là chiến lược phù hợp?

Luồng OAuth 2.0 **Implicit Grant** lịch sử có thể trả **access token trực tiếp trong fragment** của redirect URI:

```text
AS -> browser:
https://app.example.test/callback
    #access_token=opa_DEMO_TOKEN
    &token_type=Bearer
    &expires_in=600
    &state=STATE_DEMO
```

Ở dạng này, access token xuất hiện **ngay trong môi trường trình duyệt** trước khi ứng dụng có cơ hội dùng hoặc cất giữ. Dù fragment không được gửi trong request HTTP ban đầu, mã JavaScript và các thành phần Client-side có quyền vẫn có thể đọc; người dùng có thể vô tình sao chép URL cùng token.

**OAuth 2.0 Security Best Current Practice (RFC 9700)** khuyến nghị **không dùng các grant trả access token trực tiếp qua authorization response**, như Implicit, vì rủi ro token bị lộ/phát lại. Mô hình hiện đại cho browser-based public Client là **Authorization Code + PKCE**, hoặc dùng **BFF** nếu phù hợp.

### Không đánh đồng Implicit với mọi hash router

Một SPA có thể dùng fragment để biểu diễn route:

```text
https://app.example.test/#/orders/42
```

Fragment chứa **đường dẫn ứng dụng không nhạy cảm** khác với fragment chứa `access_token`. Nhưng nếu ứng dụng chuyển sang:

```text
https://app.example.test/#/orders/42?token=opa_DEMO_TOKEN
```

thì token vẫn **nằm trong URL**, có thể hiển thị, bị mã Client đọc hoặc bị copy/share. **Hash router không phải kho bí mật.**

### Vì sao Authorization Code có rủi ro nhưng vẫn tốt hơn?

Authorization Code là **credential ngắn hạn, dùng một lần**, có thể được bảo vệ bằng PKCE và Client/redirect binding. Nó vẫn nhạy cảm nếu bị lộ và phải xử lý sớm, nhưng khác một **bearer access token có thể dùng trực tiếp để gọi API**. Thiết kế code+PKCE tránh việc **đưa access token trực tiếp vào authorization response URL**.

## 7. Authorization Code + PKCE: giảm token xuất hiện trên URL

Với Client chạy trong browser, **Authorization Code + PKCE (RFC 7636)** dùng một bước trao đổi qua token endpoint thay vì trả access token trực tiếp qua URL.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser / OAuth Client
    participant AS as Authorization Server
    participant APP as App / BFF
    participant RS as Resource Server
    B->>AS: Authorization request + code_challenge + state
    AS->>B: Redirect /auth/callback?code=C&state=S
    B->>APP: Nhận callback hợp lệ
    APP->>APP: Kiểm state và định tuyến callback
    APP->>AS: Exchange C + PKCE code_verifier
    AS-->>APP: Token response qua kênh được bảo vệ
    APP-->>B: Điều hướng về /app (URL sạch)
    APP->>RS: Gọi API với access token qua Authorization header
    RS-->>APP: Dữ liệu nếu token hợp lệ và đủ quyền
```

Sơ đồ minh họa **BFF** làm việc với AS/RS; nếu là **SPA public Client tự exchange code**, phần exchange nằm ở browser và yêu cầu bảo vệ token theo kiến trúc SPA. **PKCE không có nghĩa token không thể bị lộ bởi XSS sau khi được cấp**; nó chủ yếu giảm rủi ro authorization code bị chặn và bị đem đổi token ở phía attacker khi không có `code_verifier`.

### Những kiểm tra quan trọng

1. **`state`** được tạo khó đoán, ràng buộc với authorization request và kiểm trên callback để giảm login CSRF/mix-up theo thiết kế.
2. **`code_challenge` và `code_verifier`** tuân thủ PKCE; ưu tiên `S256` và không gửi verifier trong authorization URL.
3. **Authorization code có TTL ngắn và single-use**; AS tiêu thụ atomically và ràng buộc với Client/redirect URI theo giao thức.
4. **`redirect_uri` được kiểm chặt**, không mở redirect tới origin do Client hay attacker tự chọn; dùng exact matching theo policy/chuẩn.
5. **Không log query của callback**; code vẫn có thể xuất hiện trong request-target ban đầu và proxy log dù đã dùng PKCE.
6. **Sau khi xử lý callback, chuyển tới URL không mang credential**; ưu tiên clean redirect từ server/BFF hoặc `replaceState` phù hợp SPA.
7. **Access token/refresh token không xuất hiện trong callback URL**. Bất kỳ chỗ nào dùng query/path/fragment để “trả lại token” là biến thể cần xem lại.

### PKCE không phải nút “hủy mọi nguy cơ URL”

Nếu attacker lấy được cả **code và code_verifier**, chiếm được trình duyệt/Client hoặc AS có lỗ hổng kiểm binding, code vẫn có thể bị lạm dụng. Một code còn hạn bị lộ trong log cũng có giá trị điều tra. Vì vậy, **không log code** và làm sạch callback nhanh vẫn cần thiết.

## 8. Kiến trúc BFF: hạn chế token ở phía trình duyệt

Trong **Backend for Frontend**, browser giao tiếp với backend ứng dụng bằng **session cookie**; BFF làm OAuth Client, giữ access/refresh token **ở server**, rồi gọi RS khi cần. Cách này giảm các vị trí nơi raw OAuth token tiếp xúc trực tiếp với JavaScript và URL của browser.

```mermaid
flowchart LR
    B["Browser"] -->|"Cookie phiên, không có OAuth token trong URL"| F["BFF"]
    F -->|"Authorization Code + PKCE / Client auth"| AS["Authorization Server"]
    F -->|"Authorization: Bearer opaque token"| RS["Resource Server"]
    B <-->|"HTML / JSON qua phiên BFF"| F
```

### Ví dụ callback server-side

```text
1. Browser tới /auth/callback?code=C&state=S
2. BFF xác minh state/session và code flow, đổi C tại AS
3. BFF lưu token server-side, tạo session có thời hạn
4. BFF trả Set-Cookie với thuộc tính bảo vệ thích hợp
5. BFF redirect 303 See Other -> /app/orders
6. Browser điều hướng vào /app/orders (URL không chứa code/token)
```

**HTTP response minh họa:**

```http
HTTP/1.1 303 See Other
Location: /app/orders
Set-Cookie: __Host-session=SESSION_REFERENCE_DEMO; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Referrer-Policy: no-referrer
```

`SESSION_REFERENCE_DEMO` là placeholder. Giá trị cookie phiên cũng là credential nên phải **có entropy đủ, rotation, TTL, bảo vệ CSRF và session management**. `HttpOnly` giảm khả năng JavaScript đọc cookie, nhưng **không chặn mọi XSS abuse hoặc CSRF**. `SameSite=Lax` chỉ là ví dụ có thể phù hợp tùy luồng đăng nhập/topology; không mặc định tối ưu cho mọi ứng dụng.

### Hạn chế vẫn tồn tại

- **Authorization code** có thể đã đi qua URL của callback trước khi BFF xử lý và redirect; cần bảo vệ server/proxy log.
- Browser có thể lưu URL callback trong history hoặc hệ thống quan sát **trước khi redirect sạch**; không được hứa rằng redirect luôn xóa mọi dấu vết.
- BFF là thành phần nhạy cảm vì giữ OAuth token; cần kiểm secret storage, token audience, scope, refresh, session hijack và quyền giữa các tenant.
- Cookie không được đưa qua một `redirect_uri` không tin cậy; cần giữ CSRF protection, tránh open redirect và token forwarding.

**BFF giảm bề mặt rò access token phía browser, không bảo đảm mọi credential trong OAuth chưa từng xuất hiện ở URL.**

## 9. SPA xử lý callback và làm sạch URL bằng History API

Nếu SPA tự xử lý Authorization Code + PKCE, callback thường đến dạng:

```text
https://app.example.test/auth/callback?code=C_DEMO&state=S_DEMO
```

Ứng dụng có thể **lấy code/state**, rồi gọi **`history.replaceState`** để thay URL của **entry hiện tại** bằng một URL nội bộ không chứa credential. Cần thực hiện **trước khi chạy analytics/third-party script có thể đọc URL**, khi kiến trúc cho phép.

### Mã TypeScript minh họa

```typescript
// Chạy trong callback route của SPA, qua mã tin cậy.
// verifyOAuthState và exchangeCodeWithPkce là hàm ứng dụng phải
// triển khai đúng chuẩn. Không dùng code này như OAuth client hoàn chỉnh.

async function handleOAuthCallback(): Promise<void> {
  const callbackUrl = new URL(window.location.href);
  const code = callbackUrl.searchParams.get("code");
  const returnedState = callbackUrl.searchParams.get("state");
  const error = callbackUrl.searchParams.get("error");

  // Sau khi đọc các giá trị cần thiết vào bộ nhớ, thay entry URL hiện tại.
  // Path được chọn cố định trong ứng dụng; không lấy từ query của attacker.
  window.history.replaceState(
    window.history.state,
    "",
    "/auth/callback"
  );

  if (error !== null) {
    throw new Error("OAuth authorization did not succeed");
  }
  if (code === null || returnedState === null) {
    throw new Error("Missing callback parameters");
  }
  if (!verifyOAuthState(returnedState)) {
    throw new Error("State mismatch");
  }

  // Token response phải được xử lý theo kiến trúc SPA+PKCE hoặc BFF.
  // Không ghi code, verifier hay access_token vào URL/log.
  await exchangeCodeWithPkce(code);

  window.location.replace("/app/orders");
}
```

**Đây là mã giả gần cú pháp TypeScript**, các hàm `verifyOAuthState` và `exchangeCodeWithPkce` phải được triển khai bằng thư viện OAuth phù hợp. Việc lưu state, verifier và xử lý callback lặp, refresh, lỗi mạng và token storage phải được thiết kế riêng. `window.location.replace` thay entry điều hướng hiện tại khi chuyển trang; nó cũng không xóa mọi bản sao lịch sử/telemetry có từ trước.

### Giới hạn đặc biệt của `history.replaceState`

| Biện pháp | Có thể làm gì? | Không làm được gì? |
|---|---|---|
| **`history.replaceState`** | Thay URL của **entry hiện tại** mà không thực hiện một HTTP navigation mới. | Không xóa request đã gửi, log, analytics, URL đã copy, bản đồng bộ trước đó hoặc mọi history entry khác. |
| **`window.location.replace`** | Điều hướng tới URL mới bằng cách thay entry hiện tại theo hành vi browser. | Không kiểm soát bản ghi của proxy/AS hay xóa thông tin đã phát tán. |
| **`Referrer-Policy: no-referrer`** | Giảm lộ URL nguồn qua HTTP `Referer`. | Không ngăn script/extension đọc URL hiện tại; không xóa history. |
| **`Cache-Control: no-store`** | Yêu cầu cache tuân thủ không lưu response theo semantics HTTP. | Không kiểm soát dữ liệu đã nằm trong log, clipboard hoặc URL history. |
| **CSP hạn chế script** | Giảm bề mặt thực thi script không tin cậy/XSS khi cấu hình đúng. | Không bảo đảm token trong URL không bị một script đáng tin nhưng cấu hình thu thập sai ghi lại. |

**Nếu access token đã từng xuất hiện trong URL**, làm sạch URL **không đủ** làm biện pháp xử lý sự cố. Cần đánh giá thu hồi token và kiểm tra phạm vi các bản sao đã được tạo.

### Callback có lỗi cũng phải được xử lý an toàn

Nếu AS trả `error` và `state` trên callback, app vẫn nên loại bỏ các tham số không cần thiết, xác minh correlation/state theo luồng lỗi và **không hiển thị raw query trên màn hình hoặc log lỗi**. Không dùng giá trị `return_to`/`next` do Client tự gửi để redirect sang một origin tùy ý, nhất là khi URL callback đang chứa credential.

## 10. Truyền access token tới API mà không đưa nó vào URL

Với API theo RFC 6750, phương thức thông dụng là dùng `Authorization` header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_EXAMPLE_ACCESS_TOKEN
Accept: application/json
```

Thao tác này tránh việc token nằm trong URL mà browser history ghi lại. **Nhưng header vẫn là secret**: proxy/APM không được log raw `Authorization`; request phải đi qua HTTPS; Client chỉ gửi token tới **origin/RS được phép**.

### Ví dụ `fetch` trong SPA, với điều kiện đã có token hợp lệ

```typescript
async function loadOrder(
  accessToken: string,
  orderId: string
): Promise<Response> {
  // API origin được cấu hình tin cậy, không lấy từ input không kiểm soát.
  const endpoint = new URL(
    "/orders/" + encodeURIComponent(orderId),
    "https://api.example.test"
  );

  const response = await fetch(endpoint.toString(), {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    },
    redirect: "error",
    cache: "no-store"
  });

  return response;
}
```

**Đoạn code chỉ minh họa cách đặt header**, không phải triển khai OAuth Client hoàn chỉnh. Nó không xử lý refresh, scope, retry, response parsing, XSS hoặc token storage. `redirect: "error"` giúp tránh tự động theo một HTTP redirect trong mẫu này; vẫn phải kiểm cách HTTP client/proxy của hệ thống xử lý redirect để không forward credential sang origin không tin cậy.

**Không thay header bằng:**

```typescript
// Sai: token nằm trong URL và có thể vào history/log.
const url = "https://api.example.test/orders?access_token=" + accessToken;

// Sai: điều hướng browser mang token để mở một trang "đã đăng nhập".
window.location.href = "/app?token=" + encodeURIComponent(accessToken);

// Sai: đưa token vào fragment rồi cho rằng chắc chắn không lộ.
window.location.hash = "access_token=" + encodeURIComponent(accessToken);
```

### Header không tự giải quyết toàn bộ XSS

Nếu SPA giữ bearer token trong JavaScript và trang bị XSS, script độc hại có thể đọc token hoặc gọi API trong ngữ cảnh của ứng dụng. **Dùng header thay URL là đúng nhưng chưa đủ**: cần giảm XSS, cân nhắc BFF, bảo vệ storage và ràng buộc người gửi mTLS/DPoP nếu threat model yêu cầu.

## 11. Cấu hình HTTP, redirect và referrer theo tầng

Tránh điều kiện “ứng dụng có Referrer-Policy rồi là xong”. Một hệ thống có thể có nhiều điểm lưu URL hoặc tạo redirect:

| Tầng | Kiểm soát đề xuất | Giới hạn |
|---|---|---|
| **Authorization Server** | Chỉ redirect tới URI hợp lệ, không trả access token trong authorization response với flow hiện đại, bảo vệ code/state. | Authorization code vẫn có thể xuất hiện trong query callback. |
| **BFF/callback server** | Xử lý code rồi **303 về URL sạch**, không log raw callback query, response no-store theo policy. | Không xóa log của upstream đã nhận URL trước BFF. |
| **SPA callback** | Code+PKCE, kiểm state, thay current history entry sớm; không gửi full URL tới analytics. | Không thu hồi được token đã từng lộ hoặc các bản sao cũ. |
| **Reverse proxy/CDN/WAF** | Redact `Authorization` và nhạy cảm trong URL; giới hạn request logging, retention và quyền xem. | Không được dùng log redaction làm lý do cho phép token trong URL. |
| **API RS** | Bearer header, introspection, audience/scope/expiry/revocation, TLS. | Bản thân `active:true` không xác thực người đang trình bearer token. |
| **Browser page** | Referrer-Policy, CSP, trusted scripts, no sensitive query/fragment. | Script hợp lệ có thể vô tình gửi `location.href` tới telemetry. |

### Redirect an toàn sau callback

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Referrer-Policy: no-referrer
```

**`Location` không chứa token hoặc code**. Sử dụng địa chỉ nội bộ cố định hoặc redirect target đã được allowlist/canonicalize; không ghép `Location: https://somewhere/...?...` từ input không tin cậy khi callback còn chứa credential.

### CORS không phải cơ chế bảo vệ token trong history

CORS quyết định **mã chạy trong browser ở origin nào có quyền đọc phản hồi cross-origin**, chứ không xóa URL hoặc bảo vệ token đã copy. Đừng xử lý rò history bằng cách chỉ chỉnh `Access-Control-Allow-Origin`; Client vẫn phải **không đặt token trong URL**, RS vẫn phải kiểm token và quyền.

### HSTS và HTTPS

HTTPS/HSTS giảm rủi ro token bị quan sát trên kênh truyền không an toàn hoặc downgrade, nhưng **không xóa token khỏi URL**. Bên kết thúc TLS và hệ thống log vẫn có thể thấy URL request. Hãy coi bảo vệ transport và bảo vệ history là **hai control độc lập**.

## 12. Analytics, session replay và third-party script: một URL có nhiều bản sao

Ngay cả khi ứng dụng không gọi một URL chứa access token trực tiếp tới RS, **ứng dụng frontend** có thể vô tình gửi token đến công cụ giám sát:

```text
Browser callback:
  https://app.example.test/callback?code=C_DEMO&state=S_DEMO

Analytics event:
  page_url = window.location.href     # Có thể bao gồm code/state

Error reporter:
  current_url = window.location.href  # Có thể lưu đầy đủ URL

Session recorder:
  navigation_url = ...                # Tùy cấu hình masking/redaction
```

Nếu URL có **access token**, các bản sao này nguy hiểm hơn; nếu chỉ có **authorization code**, vẫn cần bảo vệ vì code nhạy cảm trước khi được dùng.

### Quy tắc data minimization

1. **Không gửi full URL có query/fragment nhạy cảm** vào analytics/APM; chỉ ghi route hoặc pathname đã được phân loại.
2. **Thiết lập allowlist cho telemetry fields** thay vì tin một denylist token parameter sẽ bao phủ mọi tên như `access_token`, `auth`, `jwt`, `credential`.
3. Với callback, **không khởi chạy third-party tracking trước khi URL được làm sạch**, khi kiến trúc cho phép; nếu server callback xử lý, không nhúng tracker vào trang chứa code.
4. Bảo đảm SDK error reporting **scrub URL, request headers và response body** có credential.
5. **Mask session replay** không chỉ field input; kiểm nó có chụp thanh địa chỉ, route changes, network metadata hoặc lỗi callback không.
6. **Kiểm quyền truy cập log, thời gian retention, bản sao backup và quyền vendor**, vì xóa một bản ghi hiển thị chưa chắc xóa mọi dữ liệu đã replicate.

**Cần thử bằng canary token giả**, không dùng raw credential production trong log để tự kiểm. Một token xuất hiện trong hệ thống quan sát chính là một **sự cố rò rỉ do hệ thống quan sát gây ra**.

## 13. Các kịch bản rò browser history cần phân tích

### Kịch bản A — App gửi access token qua query để mở trang

**Luồng lỗi:** sau đăng nhập, app redirect tới `/dashboard?access_token=A` để trang khác “nhận token”. Trình duyệt có thể lưu URL, proxy có thể log query, script đọc được token. Người dùng copy đường dẫn dashboard để nhờ hỗ trợ và gửi cả token.

**Nguyên nhân gốc:** dùng URL làm kênh chuyển credential giữa các phần ứng dụng.

**Khắc phục:** không đặt token vào navigation URL; với BFF sử dụng session cookie có bảo vệ, với SPA trao đổi qua flow/code và lưu/xử lý token theo kiến trúc. **Thu hồi A nếu có khả năng URL đã bị phát tán**.

### Kịch bản B — Legacy Implicit Flow giữ token trong fragment

**Luồng lỗi:** AS redirect `/callback#access_token=A`; app có hash router, code không xóa fragment trước analytics hoặc người dùng bookmark callback.

**Nguyên nhân gốc:** access token được đưa trực tiếp vào authorization response ở frontend.

**Khắc phục:** chuyển sang **Authorization Code + PKCE**, xử lý phiên/token theo BFF hoặc SPA an toàn; trong thời gian migration, làm sạch fragment sớm, khóa nguồn script và có kế hoạch token TTL/thu hồi. **Chỉ xóa fragment không biến Implicit Flow thành lựa chọn an toàn tương đương**.

### Kịch bản C — Query leak qua `Referer` cùng origin

**Luồng lỗi:** callback chứa `?token=A`; trang tải `/assets/app.js` hoặc gọi một route cùng origin, proxy lưu `Referer` có thể mang full URL query.

**Nguyên nhân gốc:** credential nằm trong URL và policy/referrer logging không giới hạn đủ.

**Khắc phục:** bỏ token khỏi URL, `Referrer-Policy: no-referrer` trên những trang nhạy cảm, redaction log, sạch callback sớm. **Không đặt kỳ vọng chỉ chỉnh Referrer-Policy sẽ xóa các URL request đã vào log**.

### Kịch bản D — Browser sync, profile dùng chung và screenshot

**Luồng lỗi:** người dùng mở một URL chứa token trên máy làm việc, lịch sử hoặc tab có thể được đồng bộ/khôi phục trên thiết bị khác; URL cũng có thể bị paste trong ticket hỗ trợ.

**Nguyên nhân gốc:** giả định token trong URL chỉ được nhìn thấy bởi một process ứng dụng.

**Khắc phục:** credential không đặt trong URL; nếu có dấu hiệu rò, revoke/reissue token và hướng dẫn làm sạch history/link/ticket **như bước giảm dư lượng**, không phải hành động duy nhất.

### Kịch bản E — Browser extension hoặc script đáng tin thu thập full URL

**Luồng lỗi:** một extension có quyền hoặc script analytics đọc `location.href`, đưa fragment/query chứa token vào telemetry; server app có thể không hề nhận fragment.

**Nguyên nhân gốc:** chỉ xét HTTP server log, bỏ qua bề mặt Client-side.

**Khắc phục:** không dùng fragment chứa token; kiểm nguồn script, quyền extension trong môi trường quản trị, data minimization và chính sách frontend CSP. **Không tin “server không thấy fragment” nghĩa là không ai thấy**.

### Kịch bản F — Authorization code query bị lộ nhưng PKCE làm giảm khai thác

**Luồng:** callback `?code=C&state=S` vô tình vào log; attacker biết code nhưng không có `code_verifier` hoặc code đã được AS tiêu thụ.

**Đánh giá:** mức nguy hiểm thường khác với leak raw bearer token; PKCE và one-time code giúp giảm rủi ro. Nhưng **không được kết luận code là dữ liệu vô hại**, đặc biệt nếu verifier cũng lộ, Client bị chiếm, hoặc flow có lỗi binding.

**Khắc phục:** giữ PKCE, single-use, TTL ngắn, exact redirect URI, clean callback, log redaction; xem xét điều tra và thu hồi token/grant nếu có dấu hiệu code bị dùng trái phép.

## 14. Introspection, scope, audience và expiration làm giảm hậu quả thế nào?

Giả sử bearer token `A` đã lộ qua một URL. RS nhận lại token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-minh-hoa>
Content-Type: application/x-www-form-urlencoded

token=opa_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "client_id": "orders-web",
  "exp": 2000000600
}
```

**`active:true` không chứng minh request đến từ Client ban đầu**. Nếu A là Bearer và attacker có raw token, việc introspection hợp lệ có thể không chặn dùng lại tại `orders-api`.

| Control | Có thể giảm rủi ro sau URL leak | Giới hạn |
|---|---|---|
| **Opaque token entropy cao** | Hạn chế đoán token chưa biết. | Không bảo vệ token đã bị đọc nguyên văn từ URL. |
| **`aud` cụ thể** | Token cho `orders-api` không dùng được ở `payments-api` nếu RS kiểm đúng. | Attacker vẫn có thể thử tại đúng API được cấp. |
| **`scope` tối thiểu** | Giảm các thao tác attacker có thể gọi. | Một scope đọc vẫn có thể lộ dữ liệu nhạy cảm. |
| **`exp` ngắn** | Giảm thời gian replay có ích. | Không chặn trong cửa sổ còn active. |
| **Revocation** | AS có thể vô hiệu token trước hạn. | RS cache/replica có thể chậm nhận biết. |
| **DPoP/mTLS-bound token** | Raw token **một mình** không đủ nếu RS bắt buộc kiểm sender binding. | Không bảo vệ nếu cả private key/khả năng ký bị chiếm hoặc bị bypass. |
| **Monitoring/rate limits** | Tăng khả năng phát hiện/giảm tốc độ abuse. | Không thay token validation, không chứng minh attacker từ IP lạ. |

**Không tự cấp quyền cho token không rõ trạng thái khi AS lỗi.** Nếu introspection timeout/HTTP 5xx và không có cache còn hạn được phép, RS phải **fail closed**, không vì “token đã từng active” mà tiếp tục dùng vô hạn.

### Revocation và cache sau khi phát hiện leak

```text
T0: AS phát token A, exp=T0+600
T1: Token A bị lộ qua history/log
T2: Người vận hành phát hiện leak và yêu cầu revoke A
T3: AS commit trạng thái A revoked
T4: RS có thể còn cache active trước T3 theo policy
T5: Cache hết TTL hoặc nhận invalidation; RS introspect -> active=false
```

**Khoảng T3–T5** là rủi ro thu hồi chưa hội tụ. Phải đo và ghi rõ SLA thu hồi trong hệ thống đa node. Nếu API đòi hiệu lực gần tức thời, cần cache policy/invalidation hoặc xác minh online đáp ứng yêu cầu; **không chỉ dựa vào việc `exp` sắp đến**.

## 15. Quy trình xử lý khi phát hiện token đã xuất hiện trong URL/history

Khi phát hiện một token có thể đã đi vào URL, hãy xử lý nó như một **sự kiện lộ credential**, theo mức độ rủi ro và bằng chứng thực tế.

### Bước 1 — Khoanh vùng và không làm lộ thêm

- Xác định **token type**: bearer access token, DPoP-bound token, refresh token, authorization code hay ID token.
- Xác định **issuer/Client/tenant/audience/scope** và khoảng thời gian token có thể còn hiệu lực.
- Xác định URL mang token ở **query, path, fragment** và các kênh có thể đã ghi bản sao: browser, proxy log, analytics, screenshot, ticket, CDN/WAF.
- **Không paste raw token** vào chat, issue tracker hay SIEM query để điều tra. Dùng token ID/audit reference nội bộ có phân quyền hoặc giá trị đã redacted.

### Bước 2 — Chặn lỗ hổng tạo URL chứa token

- Dừng ứng dụng đặt token trong callback/navigation URL hoặc API query/path.
- Thay flow bằng **Authorization Code + PKCE** và/hoặc **BFF** theo loại Client.
- Cập nhật `redirect_uri`, xử lý callback, referrer/telemetry/redaction và chặn open redirect.
- Kiểm **gateway/proxy/backend** có chuyển token sang một upstream khác ngoài audience hoặc không.

### Bước 3 — Thu hồi và thay credential khi cần

- Với **bearer access token còn khả năng sử dụng**, ưu tiên revoke tại AS và cấp lại qua luồng hợp lệ; cân nhắc các token liên quan nếu grant/refresh bị ảnh hưởng.
- Với **refresh token**, đánh giá family/session, refresh rotation và reuse detection theo chính sách; rủi ro có thể kéo dài hơn.
- Với **DPoP/mTLS-bound token** nếu chỉ raw token lộ và private key không lộ, replay từ nơi khác bị hạn chế khi RS kiểm binding đúng; vẫn cần điều tra, xét thu hồi phù hợp mức rủi ro và kiểm việc enforce ở mọi RS.
- Với **authorization code**, kiểm code đã bị đổi hay chưa, có PKCE đúng không, có dấu hiệu token được cấp trái phép không; không chỉ dựa vào TTL mà bỏ điều tra khi bằng chứng nghiêm trọng.

### Bước 4 — Xác minh trạng thái và độ trễ ở RS

Một token revoked phải dẫn tới **`active:false`** tại AS introspection sau khi trạng thái có hiệu lực, và RS phải từ chối credential cũ sau cửa sổ cache/invalidation đã cam kết. **HTTP 200 từ revocation endpoint** không chứng minh token từng tồn tại hoặc mọi RS đã cập nhật trạng thái.

### Bước 5 — Dọn bản sao và khôi phục

- Yêu cầu xóa/giới hạn quyền với những bản sao có thể xóa: logs, analytics, tickets, screenshots, cache nội bộ, backup retention theo quy trình.
- Hướng dẫn người dùng **xóa mục history/bookmark đã vô tình lưu credential** khi phù hợp và không làm rò lại token trong quá trình hỗ trợ.
- **Không hứa có thể xóa từ xa mọi history hoặc bản sao đã đồng bộ**, đặc biệt khi link đã được chia sẻ cho bên khác.
- Đối chiếu API access/audit, thay đổi nghiệp vụ và thời gian từ leak → revoke → các RS từ chối; báo cáo phạm vi đã xác minh, phần chưa chắc chắn và kế hoạch phòng ngừa tái diễn.

### Playbook ngắn

```text
DETECT token-in-URL
  -> CLASSIFY credential + issuer/audience/scope/TTL
  -> CONTAIN source of URL leak
  -> REVOKE/ROTATE impacted credentials when needed
  -> VERIFY AS introspection + RS rejection after policy window
  -> SCRUB authorized logs/telemetry/history copies where possible
  -> REVIEW protected API access and business side effects
  -> ADD regression tests preventing token-in-URL
```

**Làm sạch history không hồi tố làm token an toàn nếu attacker đã sao chép nó.** Mục tiêu ứng cứu thực tế là **cắt giá trị credential**, hạn chế bản sao và đóng nguồn tạo URL chứa secret.

## 16. Kiểm thử tự động: điều gì có thể kiểm, điều gì không?

Kiểm thử nên bao phủ **luồng OAuth**, **URL được hiển thị**, **request outbound** và **dữ liệu quan sát**. Browser test có thể nhìn `page.url()`, request của test harness và navigation history ở mức mà framework hỗ trợ, nhưng **JavaScript trang web không được phép tự đọc toàn bộ browser history của người dùng**; không nên tuyên bố một bài test SPA có thể chứng minh mọi mục history/sync đã bị xóa.

### Kiểm thử callback không giữ code sau khi xử lý

Ví dụ dùng **Playwright** với ứng dụng test đã cấu hình một callback fixture:

```typescript
import { test, expect } from "@playwright/test";

test("callback cleans the current URL", async ({ page }) => {
  // TEST_CODE và TEST_STATE là fixture không có quyền thật.
  // Server/app trong môi trường test phải hỗ trợ callback này.
  await page.goto(
    "http://127.0.0.1:4173/auth/callback" +
    "?code=TEST_CODE&state=TEST_STATE"
  );

  // Sau khi handler callback đã xử lý, URL không giữ credential.
  await expect(page).not.toHaveURL(/code=TEST_CODE/);
  await expect(page).not.toHaveURL(/state=TEST_STATE/);
});
```

**Giới hạn:** test này **chỉ xác nhận URL cuối theo ứng dụng**, không chứng minh callback code chưa từng được gửi lên proxy hoặc analytics. Đối với flow thật, fixture phải có `state` và PKCE khớp, và test phải kiểm mọi request trước khi trang được điều hướng sạch.

### Kiểm outbound URL không chứa token

```typescript
import { test, expect } from "@playwright/test";

test("protected API does not put bearer token in the URL", async ({ page }) => {
  const observedUrls: string[] = [];
  page.on("request", request => {
    observedUrls.push(request.url());
  });

  await page.goto("http://127.0.0.1:4173/app/orders");
  // Test fixture tự đăng nhập/đặt session/token giả.
  // Thao tác tiếp theo phải trigger protected API.
  await page.getByRole("button", { name: "Load orders" }).click();

  expect(observedUrls.some(url => /access_token=|refresh_token=/i.test(url)))
    .toBe(false);
});
```

**Đây là test minh họa**, phụ thuộc fixture UI đã chuẩn bị. Để mạnh hơn, hãy dùng **canary token riêng** và kiểm không có byte của canary trong **bất kỳ URL request nào**, kể cả path/fragment và analytics endpoint; regex tên tham số không bắt được mọi biến thể như `token` hoặc token trong route.

### Kiểm log và telemetry bằng canary token giả

```text
Test canary = opa_FAKE_CANARY_ABC123  (không có quyền truy cập API)

1. Tạo luồng kiểm thử với callback/API fixture có canary.
2. Thu thập dữ liệu log/trace/analytics từ môi trường kiểm thử.
3. Assert không có raw canary trong URL, Referer, log message,
   captured headers, analytics payload, error report.
4. Assert request API đúng dạng Authorization header với TLS.
5. Assert không có token trong redirect Location/header error.
6. Ghi kết quả kiểm mà KHÔNG chụp hoặc lưu token thật.
```

**Không đẩy credential production qua một đường dễ lộ chỉ để xác nhận có rò.** Mục đích canary là kiểm **biện pháp redaction và kiểm soát đầu vào** trong môi trường an toàn.

### Browser history automation không phải bằng chứng tuyệt đối

Một test có thể dùng thao tác `goBack` hoặc quan sát URL hiện tại để kiểm ứng dụng **không tạo thêm navigation entry chứa token** theo hành vi đang test. Nhưng:

- Lịch sử dài hạn, browser sync và extension data nằm ngoài khả năng quan sát đầy đủ của Playwright page.
- `replaceState` thay **current entry**, không xóa mọi entry khác, và thời điểm script chạy có thể muộn hơn log/telemetry.
- Kết quả cần test trên những browser/topology được hỗ trợ, không ngoại suy “chắc chắn không có bản sao nào”.

## 17. Ma trận kiểm thử rò rỉ trong browser history

| Nhóm | Tình huống | Kỳ vọng |
|---|---|---|
| **URL query** | App cố điều hướng `/dashboard?access_token=A`. | Bị ngăn bởi thiết kế/test; raw A không xuất hiện trong URL. |
| **URL path** | Route chứa token như `/auth/A/profile`. | Không dùng credential trong path; server/proxy log không nhận A qua route. |
| **URL fragment** | Legacy `#access_token=A`. | Có kế hoạch loại bỏ/migration; không coi fragment là kho secret. |
| **Callback code** | Authorization Code + PKCE tạo `?code=C&state=S`. | Code dùng một lần, state hợp lệ, URL sau xử lý sạch; log/telemetry redacted. |
| **Implicit flow** | AS trả access token trực tiếp qua authorization response. | Không sử dụng trong kiến trúc OAuth mới theo chính sách. |
| **Referer cùng origin** | Trang callback tải resource trước khi làm sạch URL. | No-referrer policy phù hợp và không có secret trong referrer/log. |
| **Referer cross-origin** | Tải script/ảnh bên thứ ba từ callback. | Không truyền full sensitive URL; kiểm policy và telemetry thực tế. |
| **Analytics** | SDK gửi `location.href`. | Không xuất raw token/code trong event. |
| **Session replay** | SDK ghi navigation URL hoặc lỗi. | Mask/redact query/fragment nhạy cảm trước khi gửi. |
| **Browser history** | Điều hướng, quay lại, bookmark và copy URL. | URL sau xử lý không chứa credential; cảnh báo giới hạn với bản sao cũ. |
| **BFF callback** | BFF đổi code rồi trả 303. | `Location` là URL sạch, session cookie có bảo vệ, không trả token trong URL. |
| **SPA API** | Fetch tới RS. | Token trong `Authorization`, không trong URL; destination allowlist. |
| **Redirect** | API trả Location tới origin khác. | Không forward raw bearer token tới nơi không tin cậy. |
| **Revocation** | A lộ và AS revoke. | Introspection `active:false` tại nguồn tin cậy; RS từ chối sau SLA cache. |
| **Audience** | A chỉ dành `api://orders`, được thử ở `api://payments`. | RS từ chối ngay cả trước khi A hết hạn, không tin `active` một mình. |
| **Sender binding** | Chỉ raw DPoP/mTLS-bound A lộ. | Attacker thiếu khóa/chứng chỉ phù hợp không dùng được tại RS enforce binding. |
| **AS lỗi** | Introspection 5xx/timeout, cache quá hạn. | Không fail open; lỗi phụ thuộc được phân biệt với token inactive. |
| **Incident report** | Ticket hỗ trợ/chụp màn hình chứa URL cũ. | Redact trước chia sẻ; kiểm quyền và retention; không dùng token thật trong tài liệu. |

### Mức độ nghiêm trọng theo credential

| Tình huống | Đánh giá tương đối |
|---|---|
| Raw bearer access token đang active, scope nhạy cảm và audience RS quan trọng, lộ ra ngoài. | **Ưu tiên ứng cứu cao** vì có thể trực tiếp replay trong hạn token. |
| Refresh token bị lộ qua URL/history. | **Rất nghiêm trọng** khi có khả năng cấp token mới; cần xét rotation/family và hạn dài. |
| Authorization code còn hạn, có PKCE đúng và verifier không lộ. | Rủi ro khai thác thường giảm, nhưng vẫn cần kiểm log, binding và trạng thái code. |
| DPoP-bound access token lộ raw token nhưng private key không lộ. | Replay token riêng lẻ bị hạn chế khi RS kiểm sender binding đúng; vẫn xử lý lộ secret và policy. |
| URL chứa `state` ngẫu nhiên không nhúng dữ liệu nhạy cảm. | Không tương đương lộ access token; vẫn cần bảo vệ correlation và không để state dùng sai luồng. |

Không gán mức nghiêm trọng tuyệt đối nếu chưa biết **scope, audience, thời hạn, token type, khả năng bị sử dụng lại, người nhận bản sao và trạng thái AS/RS**.

## 18. Những anti-pattern thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Đặt `access_token` trong query rồi nói “đã có HTTPS”. | Endpoint/log/history vẫn có thể thấy URL. | Dùng Authorization header, bỏ token khỏi navigation URL. |
| Chuyển token từ query sang path. | Path vẫn xuất hiện trong history và request logs. | Không dùng URL làm kênh credential. |
| Chuyển token sang fragment rồi cho rằng “server không thấy thì an toàn”. | JavaScript, URL copy và client-side telemetry vẫn thấy. | Code+PKCE/BFF; không truyền access token trực tiếp trong authorization response. |
| Chỉ thêm `Cache-Control: no-store` để “xóa history”. | Header kiểm HTTP cache, không tự xóa browser history. | Làm sạch URL và chặn credential từ nguồn. |
| Chỉ dùng `history.replaceState` rồi đánh dấu sự cố đã khắc phục. | Có thể đã có bản sao ở proxy, analytics, history khác. | Revoke/reissue khi cần, điều tra/log scrub, sửa flow. |
| Tin mặc định cross-origin referrer luôn mang full query. | Có thể đánh giá sai do modern Referrer-Policy. | Kiểm policy thực tế, chú ý same-origin và SDK telemetry. |
| Tin mặc định cross-origin referrer không bao giờ lộ. | Policy có thể bị đổi, còn nhiều đường rò khác. | Không đặt token trong URL ngay từ đầu. |
| Cho SDK analytics nhận `location.href` ở callback. | SDK có thể gửi code/token vào vendor logs. | Data minimization, callback route redaction, thứ tự khởi tạo SDK. |
| Tắt CORS để “chặn browser history”. | CORS không kiểm soát lịch sử URL. | Xử lý flow, URL và referrer đúng lớp. |
| Cho rằng PKCE làm authorization code vô hại. | Code vẫn có thể bị lợi dụng nếu verifier/Client bị chiếm hoặc binding sai. | PKCE đúng, code single-use/hạn ngắn, clean/log redaction. |
| BFF giữ OAuth token ở server nhưng trả nó qua redirect URL cho browser. | Phá vỡ mục đích BFF. | Browser chỉ dùng session cookie, BFF giữ token server-side. |
| Đưa refresh token vào fragment để “tránh log server”. | Credential dài hạn vẫn xuất hiện trong URL Client-side. | Refresh token ở vị trí/phương thức phù hợp, không trong URL. |
| Trình duyệt lưu URL chứa token nhưng chỉ bảo người dùng xóa history. | Token có thể đã bị copy/sync; bearer vẫn hoạt động. | Revoke/reissue và chặn nguồn leak, sau đó mới dọn dư lượng. |
| Log raw `Referer`/`Authorization` để tiện debug. | Tạo thêm bản sao credential. | Redact, dùng correlation ID và telemetry tối thiểu. |
| RS có introspection nhưng không kiểm audience/scope. | Token bị lộ có thể dùng sai API/quyền. | Exact audience, scope và authorization nghiệp vụ. |
| AS revoke token nhưng RS giữ cache `active:true` quá SLA. | Attacker tiếp tục replay sau revoke. | TTL/invalidation/consistency theo ngân sách thu hồi. |

## 19. Checklist triển khai và ghi nhớ

Trước khi phát hành hệ thống OAuth có ứng dụng trình duyệt, kiểm tra:

1. **Không có OAuth access token hoặc refresh token trong URL**: query, path, fragment, redirect Location, route hoặc link chia sẻ.
2. **Không dùng Implicit Grant để trả access token trực tiếp**; chọn Authorization Code + PKCE hoặc kiến trúc BFF theo Client và threat model.
3. **Callback code/state được kiểm đúng**, code single-use, PKCE, redirect URI chặt chẽ và làm sạch URL sau khi lấy dữ liệu cần thiết.
4. **Biết giới hạn `history.replaceState`**: chỉ thay entry hiện tại, không xóa server log, referrer/analytics đã gửi hoặc bản sao trước đó.
5. **Kiểm `Referrer-Policy`**, hiểu fragment không nằm trong HTTP Referer nhưng query/path có thể lộ theo policy; không dựa hoàn toàn vào default browser.
6. **Server/proxy/CDN/WAF và analytics redact thông tin nhạy cảm**, không thu thập full callback URL, raw `Authorization` hoặc response token.
7. **Browser không giữ credential trong bookmark/copy link**; URL cuối cùng và luồng chia sẻ nội bộ không mang secret.
8. **API nhận token qua Authorization header và HTTPS**, kiểm đúng origin/RS đích, không forward credential qua redirect đến origin lạ.
9. **RS introspect opaque token qua AS đáng tin** và kiểm `active`, audience, scope, hạn, thu hồi và quyền nghiệp vụ.
10. **Có chiến lược sender-constraining khi cần**, DPoP/mTLS đúng binding; không tin chỉ `active:true` ngăn replay bearer token bị lộ.
11. **Cache introspection có TTL/invalidation phù hợp SLA thu hồi**, không vượt `exp` hoặc vi phạm `no-store`; lỗi AS không thành fail-open.
12. **Có playbook credential leak**: phát hiện, phân loại, revoke/rotate, xác minh AS/RS, dọn bản sao và đánh giá side effect.
13. **Có kiểm thử tự động và thủ công** cho URL, history hiện tại, request, referrer, analytics, redirect và log; không tự nhận đã xóa được lịch sử toàn bộ người dùng.
14. **Cập nhật regression tests khi thay flow/gateway/tracking SDK**, vì thêm một đoạn mã telemetry hoặc đổi redirect có thể tái đưa credential vào URL.

**Ghi nhớ cốt lõi:** **Rò rỉ trong browser history không phải vấn đề riêng của giao diện trình duyệt**. Một credential nằm trong URL có thể đi vào proxy log, telemetry, bookmark, đồng bộ thiết bị và đường chia sẻ, rồi bị dùng như **bearer token** ở Resource Server. **Opaque token không tự chống sao chép**; introspection giúp AS quản lý trạng thái, còn scope/audience/expiration/revocation giúp giới hạn thiệt hại và thời gian. Thiết kế an toàn phải **ngăn token đi vào URL ngay từ đầu**, dùng Authorization Code + PKCE/BFF phù hợp, bảo vệ referrer/log/analytics và có quy trình thu hồi khi lộ.

### Tài liệu tiêu chuẩn và tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics (Referer, request fields)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/)
- [WHATWG HTML — Session history and navigation](https://html.spec.whatwg.org/multipage/nav-history-apis.html)
