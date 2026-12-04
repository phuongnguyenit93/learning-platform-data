# Token leakage qua URL, log, referrer và browser storage

Access token, refresh token, authorization code và ID Token đều có thể làm lộ quyền truy cập hoặc thông tin xác thực nếu bị ghi vào nơi không phù hợp. Một token bị lộ có thể bị dùng lại bởi người khác, đặc biệt khi đó là bearer token. Rò rỉ không chỉ xảy ra khi gửi token qua mạng không mã hóa; token còn có thể xuất hiện trong URL, log máy chủ, hệ thống quan sát, HTTP Referer, lịch sử trình duyệt hoặc browser storage.

Khi thiết kế OAuth 2.0 và OpenID Connect (OIDC), cần xem token và authorization code là dữ liệu nhạy cảm trong toàn bộ vòng đời: lúc tạo authorization request, nhận callback, đổi code, lưu phiên, gọi API, làm mới token, logout và xử lý sự cố. Bài học này xây dựng threat model cho bốn đường rò rỉ thường gặp, phân biệt mức độ phơi lộ của query và fragment, rồi đưa ra biện pháp giảm thiểu cho SPA, ứng dụng web có backend, BFF và ứng dụng native.

## 1. Những dữ liệu nào cần được bảo vệ?

Không phải mọi giá trị trong luồng OAuth/OIDC đều có cùng mức độ nhạy cảm. Cần phân loại dữ liệu để biết thứ gì tuyệt đối không được ghi vào log hoặc URL và thứ gì cần được bảo vệ để chống giả mạo giao dịch.

| Dữ liệu | Vai trò | Rủi ro nếu bị lộ |
|---|---|---|
| Access token | Credential để truy cập resource server | Có thể bị dùng để gọi API trong phạm vi audience, scope và thời hạn của token |
| Refresh token | Credential để lấy access token mới | Có thể kéo dài quyền truy cập; rủi ro cao nếu token sống lâu hoặc chưa có rotation/sender constraint |
| Authorization code | Mã dùng một lần để đổi token | Có thể bị đổi lấy token nếu kẻ tấn công lấy được code và vượt qua các ràng buộc cần thiết |
| ID Token | Assertion OIDC về kết quả xác thực | Có thể làm lộ thông tin định danh; nếu dùng sai mục đích có thể gây nhầm lẫn xác thực và ủy quyền |
| `code_verifier` | Bí mật PKCE gắn với một giao dịch | Nếu bị lộ cùng authorization code, lớp bảo vệ PKCE mất tác dụng |
| Client secret/private key | Credential xác thực client | Có thể cho phép kẻ tấn công giả mạo confidential client hoặc ký/xác thực thay client |
| `state` và `nonce` | Giá trị ràng buộc giao dịch và ID Token | Có thể hỗ trợ giả mạo hoặc phát lại nếu bị lộ và được xử lý thiếu kiểm soát; không phải access credential thay token |

Một nguyên tắc hữu ích là chỉ đưa dữ liệu cần thiết qua từng ranh giới. API thường cần access token; trình duyệt không cần biết client secret; log vận hành thường chỉ cần client ID, correlation ID, kết quả và mã lỗi, không cần giá trị token hay authorization code.

## 2. Threat model và các đường dữ liệu

Hãy xác định nơi credential được tạo, nơi nó đi qua, nơi nó được lưu và các thành phần có thể quan sát nó. Một luồng Authorization Code điển hình có thể đi qua trình duyệt, authorization server, callback endpoint, reverse proxy, backend, token endpoint, resource server và hệ thống telemetry.

```text
                 +--------------------------+
                 | Authorization Server     |
                 +--------------------------+
                    | authorization code
                    v
 +-------------+  redirect  +------------------+
 | User-Agent  |----------->| Callback / App   |
 | Browser     |            +------------------+
 +-------------+                    |
       |                             | token request
       | URL/history/Referer          v
       |                    +------------------+
       |                    | Token Endpoint   |
       |                    +------------------+
       |                             |
       |                             | access/refresh token
       |                             v
       |                    +------------------+
       +------------------->| API / Resource   |
                            +------------------+

 URL, proxy, app logs, APM, traces, browser storage và extensions
 có thể tạo thêm bản sao của dữ liệu nhạy cảm tại các ranh giới này.
```

Với mỗi luồng, hãy đặt câu hỏi:

- **Tài sản:** token nào, code nào, phiên nào hoặc thông tin người dùng nào cần bảo vệ?
- **Tác nhân:** người dùng khác trên thiết bị, extension, script bên thứ ba, kẻ khai thác XSS, người có quyền đọc log, dịch vụ telemetry hoặc kẻ xâm nhập mạng có thể tiếp cận dữ liệu?
- **Ranh giới tin cậy:** trình duyệt sang ứng dụng, Internet sang reverse proxy, proxy sang backend, frontend sang storage, backend sang log platform và ứng dụng sang API.
- **Điểm phơi lộ:** query string, fragment, request body, header `Authorization`, cookie, exception, trace attribute, crash report, local/session storage, IndexedDB hoặc cache.
- **Tác động:** token có thể truy cập API nào, scope rộng đến đâu, tồn tại bao lâu và có bị ràng buộc người gửi hay không?

Một threat model tốt không chỉ liệt kê “token có thể bị lộ”. Nó xác định bản sao token được tạo ở đâu, ai có thể đọc, kẻ tấn công có thể làm gì với bản sao đó và biện pháp nào cắt đứt đường tấn công.

## 3. Token trong URL: query và fragment khác nhau thế nào?

URL có nhiều thành phần. Query bắt đầu bằng `?` và được gửi trong HTTP request target. Fragment bắt đầu bằng `#` và không được gửi trong HTTP request ban đầu đến server. Sự khác biệt này làm thay đổi nơi token có thể xuất hiện, nhưng không biến fragment thành nơi lưu credential an toàn.

| Vị trí | Ví dụ | Nơi có thể bị lộ |
|---|---|---|
| Query string | `https://app.example/callback?access_token=...` | Web server, reverse proxy, CDN, WAF, access log, lịch sử trình duyệt, hệ thống giám sát URL và Referer theo chính sách trình duyệt |
| Fragment | `https://app.example/callback#access_token=...` | JavaScript cùng trang, browser history, extension có quyền phù hợp, crash/diagnostic capture và mã ứng dụng đọc fragment |
| Path segment | `https://api.example/token/ACCESS_TOKEN` | Request log, proxy, routing telemetry, cache key và lịch sử trình duyệt |

Không đưa access token hoặc refresh token vào query, fragment hay path. OAuth Bearer Token Usage (RFC 6750) khuyến nghị không dùng phương thức truyền token trong URI query vì nguy cơ token bị ghi lại. OAuth 2.0 Security Best Current Practice (RFC 9700) cũng yêu cầu tránh phát hành access token trong authorization response qua front-channel.

### Query string

Query string là một phần của request target. Khi trình duyệt gọi `GET /callback?code=...`, giá trị query thường đi qua reverse proxy, load balancer, WAF, web server và có thể được lưu trong access log. Nhiều hệ thống ghi đầy đủ URL để phân tích lỗi, đo lường hoặc chống tấn công.

Authorization Code Flow vẫn thường trả authorization code qua query parameter của redirect URI. Code là credential nhạy cảm dù chỉ dùng một lần và có thời hạn ngắn. Vì vậy, callback endpoint phải hạn chế log query, đổi code nhanh với PKCE và làm sạch URL sau khi đã lấy tham số cần thiết. Không được xem authorization code là dữ liệu công khai chỉ vì nó không phải access token.

### Fragment

Fragment không được gửi trong HTTP request ban đầu, nên web server thông thường không nhận fragment trong access log của request callback. Tuy nhiên, JavaScript của trang có thể đọc `window.location.hash`. Script bên thứ ba chạy cùng origin, mã bị chèn qua XSS hoặc extension có quyền truy cập trang có thể đọc giá trị này. Fragment cũng có thể được giữ trong lịch sử trình duyệt và xuất hiện trong ảnh chụp màn hình hoặc báo cáo lỗi.

Một điểm cần phân biệt: trình duyệt hiện đại thường loại bỏ fragment khỏi HTTP Referer theo quy tắc URL, nhưng điều đó không ngăn script trên trang đọc fragment hoặc ngăn URL đầy đủ xuất hiện trong history/diagnostics. Không dùng fragment để vận chuyển access token như cách thay thế cho query.

## 4. Rò rỉ qua log, telemetry và hệ thống quan sát

Token có thể bị ghi lại ở nhiều tầng ngay cả khi ứng dụng không chủ động log nó. Các nguồn thường gặp gồm:

- **Reverse proxy/load balancer/CDN/WAF:** access log có thể lưu request target, query string, header hoặc body tùy cấu hình.
- **Web server và application log:** middleware ghi URL, request/response, exception, form field hoặc header để debug.
- **APM và distributed tracing:** instrumentation có thể thu thập HTTP header, query parameter, body, span attribute hoặc exception context.
- **Crash report và analytics:** ứng dụng có thể đính kèm URL hiện tại, state giao dịch, dữ liệu storage hoặc snapshot màn hình.
- **Hệ thống hỗ trợ và vận hành:** người dùng gửi HAR file, screenshot, console log hoặc diagnostic bundle có chứa credential.
- **Log tập trung và bản sao lưu:** log đã ghi có thể được chuyển đến nhiều hệ thống, giữ lâu, lập chỉ mục và cho phép nhiều nhóm truy cập.

Header `Authorization`, cookie phiên, `access_token`, `refresh_token`, `id_token`, `code`, `code_verifier` và client credential cần được che hoặc loại bỏ khỏi telemetry. Không chỉ dựa vào bộ lọc tên trường: token có thể nằm trong URL đã encode, JSON lồng nhau, exception message hoặc chuỗi tự do.

### Thiết kế logging an toàn

Ưu tiên allowlist các trường được phép ghi thay vì ghi toàn bộ request rồi cố gắng che những trường đã biết. Một log sự kiện OAuth/OIDC thường có thể ghi:

```json
{
  "event": "oauth.token_exchange",
  "client_id": "web-storefront",
  "issuer_id": "primary-idp",
  "correlation_id": "req-7f31a2",
  "result": "success",
  "http_status": 200,
  "duration_ms": 84
}
```

Không ghi token, authorization code, verifier, private key, client secret hoặc toàn bộ claim chứa dữ liệu cá nhân. Nếu cần đối soát một token cụ thể, dùng mã sự kiện hoặc fingerprint được thiết kế riêng, không dùng giá trị token nguyên văn. Hash token cũng cần được xem là dữ liệu nhạy cảm vì có thể tạo khả năng liên kết hoạt động giữa các hệ thống.

Áp dụng redaction tại nhiều tầng: ứng dụng, proxy, APM, trace collector và log pipeline. Kiểm thử bằng token giả có chuỗi dễ nhận biết để xác nhận nó không xuất hiện trong log, trace, metric label, crash report hay bản export. Hạn chế quyền truy cập log, thời gian lưu và khả năng tải dữ liệu thô.

## 5. Rò rỉ qua HTTP Referer

HTTP `Referer` có thể cho trang đích biết URL của trang nguồn khi trình duyệt điều hướng hoặc tải tài nguyên. Theo chính sách trình duyệt, URL nguồn có thể được gửi đầy đủ hoặc chỉ origin. Nếu trang nguồn chứa dữ liệu nhạy cảm trong query string, dữ liệu đó có thể bị gửi đến domain khác trong Referer khi tải ảnh, script, iframe, analytics hoặc điều hướng.

Ví dụ trang callback có query:

```text
https://app.example.com/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
```

Nếu trang callback tải tài nguyên từ `analytics.example.net`, request đến domain đó có thể mang Referer chứa URL nguồn, tùy `Referrer-Policy` và quy tắc trình duyệt. Authorization code khi đó có thể bị lộ cho bên thứ ba. Vì thế, callback nên là trang tối giản, không tải tài nguyên bên ngoài và phải có chính sách Referrer phù hợp.

Thiết lập header ví dụ:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`no-referrer` ngăn trình duyệt gửi Referer cho request phát sinh từ tài liệu đó. `strict-origin-when-cross-origin` là mặc định phổ biến ở nhiều trình duyệt hiện đại và chỉ gửi origin cho request cross-origin, nhưng callback chứa dữ liệu nhạy cảm nên có thể cần chính sách chặt hơn. Chính sách cần được kiểm thử trên các luồng điều hướng và tích hợp thực tế.

Referrer-Policy không thay thế việc loại bỏ credential khỏi URL. Nếu URL có access token, token vẫn có thể xuất hiện trong history, log của tầng xử lý URL hoặc JavaScript cùng trang.

## 6. Rò rỉ qua browser storage

SPA có thể lưu dữ liệu phiên trong nhiều nơi: JavaScript memory, `localStorage`, `sessionStorage`, IndexedDB, Cache Storage hoặc cookie. Mỗi nơi có đặc tính khác nhau về thời gian tồn tại, phạm vi truy cập và khả năng bị script đọc.

| Nơi lưu | Đặc điểm | Rủi ro chính |
|---|---|---|
| JavaScript memory | Thường mất khi trang/tiến trình bị đóng hoặc reload | XSS có thể đọc hoặc sử dụng token khi ứng dụng đang chạy |
| `localStorage` | Tồn tại qua lần đóng/mở tab và browser restart | Script cùng origin có thể đọc; token tồn tại lâu và dễ bị trích xuất qua XSS |
| `sessionStorage` | Thường gắn với tab và phiên tab | Script cùng origin vẫn đọc được; không phải ranh giới chống XSS |
| IndexedDB | Lưu dữ liệu có cấu trúc, tồn tại lâu | Script cùng origin có thể truy cập; token có thể nằm trong bản ghi hoặc cache |
| Cache Storage/service worker | Lưu response và dữ liệu offline | Response nhạy cảm hoặc token có thể bị lưu ngoài dự kiến nếu cache sai |
| Cookie `HttpOnly` | JavaScript không đọc trực tiếp được cookie | Trình duyệt tự gửi cookie; cần chống CSRF và cấu hình `Secure`, `SameSite`, domain/path chặt |

Không có một nơi lưu phù hợp cho mọi ứng dụng. Đối với SPA thuần, giữ access token trong memory làm giảm thời gian tồn tại lâu dài so với localStorage, nhưng XSS vẫn có thể sử dụng token khi mã độc chạy trong origin. Tránh lưu refresh token dài hạn trong browser storage nếu có thể dùng BFF hoặc một mô hình quản lý phiên phù hợp hơn.

### Cookie và BFF

Với mô hình BFF, browser giữ cookie phiên của ứng dụng, còn backend giữ access token và refresh token. Cookie thường nên có `HttpOnly`, `Secure` và `SameSite` phù hợp; giới hạn `Domain` và `Path` để giảm phạm vi gửi. BFF thực hiện token exchange hoặc gọi API thay trình duyệt.

Cookie `HttpOnly` ngăn JavaScript đọc giá trị cookie, nhưng trình duyệt vẫn tự động gửi cookie theo quy tắc cookie. Vì vậy, BFF phải có biện pháp chống CSRF như token CSRF, kiểm tra Origin/Referer phù hợp và không dùng GET cho thao tác thay đổi trạng thái. `SameSite` là lớp hỗ trợ, không phải biện pháp duy nhất.

Không đặt access token hoặc refresh token trong cookie chỉ vì cookie có thể mang thuộc tính `HttpOnly`. Nếu token được dùng như bearer credential trong cookie, cần hiểu rõ cơ chế gửi, CSRF, phạm vi domain/path và cách resource server xác minh. Mô hình BFF thường giữ OAuth token ở backend và dùng cookie riêng để quản lý phiên browser.

## 7. Callback và URL hygiene trong Authorization Code Flow

Authorization Code Flow giảm việc đưa access token qua front-channel, nhưng authorization code vẫn xuất hiện trên redirect URI và cần được bảo vệ. Một callback endpoint an toàn nên:

1. Dùng redirect URI đã đăng ký chính xác và không phải open redirect.
2. Nhận `code` và `state` qua đúng response mode đã cấu hình; từ chối tham số trùng lặp hoặc cấu trúc bất thường.
3. Kiểm tra `state` với giao dịch đang chờ, bảo đảm state chưa hết hạn và chỉ dùng một lần.
4. Đổi code ngay tại token endpoint qua HTTPS, dùng `code_verifier` đúng giao dịch khi PKCE được áp dụng.
5. Không tải analytics, pixel, script bên thứ ba hoặc nội dung không cần thiết trên trang callback trước khi xử lý xong code.
6. Sau khi lấy tham số cần thiết, dùng `history.replaceState` để loại query nhạy cảm khỏi thanh địa chỉ và lịch sử điều hướng hiện tại.
7. Chuyển người dùng đến URL sạch sau khi hoàn tất xử lý; không đưa code hoặc token vào URL đích.
8. Đặt `Referrer-Policy: no-referrer`, `Cache-Control: no-store` và tránh cache callback.
9. Không ghi request target hoặc body callback chứa code vào log, trace hay error report.

`history.replaceState` chỉ làm sạch URL hiển thị trong lịch sử hiện tại sau khi ứng dụng xử lý callback. Nó không xóa bản sao đã được ghi trong proxy log, APM, browser sync, crash report hoặc log trước đó. Do đó, phải ngăn việc ghi credential ngay từ các tầng đầu tiên.

Ví dụ pseudocode cho callback:

```text
function handleAuthorizationCallback(url):
    params = parseStrictly(url.query)
    transaction = loadPendingTransaction(params.state)
    require(transaction exists and not transaction.used)
    require(constantTimeEqual(params.state, transaction.state))

    cleanCurrentUrlWithoutSensitiveParameters()
    tokens = exchangeCodeAtTrustedTokenEndpoint(
        code = params.code,
        redirectUri = transaction.redirectUri,
        codeVerifier = transaction.codeVerifier
    )
    validateTokens(tokens, transaction.issuer, transaction.nonce)
    markTransactionUsed(transaction)
    establishApplicationSession(tokens)
```

Đây là pseudocode mô tả trình tự. Triển khai thật cần xử lý response lỗi, timeout, code đã dùng, state sai và giao dịch hết hạn; không tạo phiên trước khi token được xác minh đầy đủ.

## 8. Bảo vệ token theo từng loại ứng dụng

### Single-page application

- Dùng Authorization Code + PKCE S256; không dùng Implicit Grant để trả access token trong fragment.
- Dùng thư viện OAuth/OIDC được duy trì và xử lý callback theo chuẩn.
- Tránh lưu refresh token dài hạn trong localStorage hoặc IndexedDB; đánh giá BFF nếu ứng dụng cần phiên dài.
- Giữ access token trong memory nếu mô hình SPA yêu cầu token ở frontend, đồng thời giới hạn TTL, scope và audience.
- Dùng CSP, hạn chế script bên thứ ba, kiểm soát dependency và phòng chống XSS.
- Không log URL callback, token, verifier hoặc nội dung storage.

### Web application có backend

- Thực hiện Authorization Code Flow tại backend như confidential client.
- Backend đổi code và giữ access/refresh token phía server; browser nhận cookie phiên ứng dụng.
- Cookie phiên có `HttpOnly`, `Secure`, `SameSite` phù hợp; chống CSRF và fixation.
- Không chuyển token xuống JavaScript nếu browser không cần gọi API trực tiếp.
- Redact query callback, header Authorization và cookie tại proxy, ứng dụng và APM.

### Backend for Frontend

- BFF giữ token OAuth ở backend và cung cấp API cùng origin cho browser.
- Browser chỉ giữ cookie phiên; cookie không chứa access token hoặc refresh token.
- BFF xác thực phiên, kiểm tra CSRF, giới hạn API mà browser có thể gọi và không trở thành proxy tùy ý.
- Giữ token trong secret store hoặc kho phiên server-side phù hợp; kiểm soát quyền truy cập và TTL.

### Ứng dụng native

- Dùng Authorization Code + PKCE qua external user-agent.
- Không đưa token vào URL callback; callback nhận authorization code và state.
- Lưu token trong vùng lưu trữ bảo mật của nền tảng nếu cần lưu qua lần khởi động; hạn chế backup/sync không phù hợp.
- Không ghi token, code hoặc verifier vào console log, crash report hay clipboard.
- Xử lý callback giả, ứng dụng khác chiếm custom scheme và token bị lấy từ thiết bị theo threat model riêng.

## 9. Kiểm soát XSS và mã bên thứ ba

Browser storage và token trong memory đều chịu ảnh hưởng khi attacker thực thi JavaScript trong origin ứng dụng. Một lỗ hổng XSS có thể đọc localStorage, sessionStorage, IndexedDB hoặc gọi API bằng token mà ứng dụng đang giữ. Dù cookie là `HttpOnly`, script độc hại vẫn có thể gửi request cùng cookie phiên nếu không có biện pháp bảo vệ bổ sung.

Các biện pháp giảm thiểu:

- Dùng Content Security Policy (CSP) hạn chế script nguồn ngoài và tránh `unsafe-inline`/`unsafe-eval` khi có thể.
- Hạn chế tag manager, analytics, chat widget và script bên thứ ba trên trang callback hoặc trang có quyền truy cập phiên.
- Encode output theo ngữ cảnh, sanitize HTML không tin cậy và tránh các API DOM nguy hiểm.
- Quản lý dependency frontend, cập nhật thư viện và kiểm soát quyền publish package.
- Áp dụng Trusted Types khi phù hợp để giảm DOM XSS.
- Tách origin cho nội dung không tin cậy; không đặt trang upload hoặc nội dung do người dùng kiểm soát cùng origin với ứng dụng xác thực.
- Dùng token TTL ngắn, scope tối thiểu, audience cụ thể và sender constraint khi phù hợp để giảm tác động nếu token bị sử dụng trái phép.

Không nên xem CSP hoặc việc lưu token trong memory là giải pháp duy nhất. Phòng chống XSS, giảm quyền script, quản lý phiên và giới hạn token cần hoạt động cùng nhau.

## 10. Phát hiện và ứng phó khi token bị lộ

Nếu phát hiện token hoặc authorization code xuất hiện trong log, URL, trace hoặc báo cáo sự cố, hãy xử lý như một sự cố credential. Mức độ khẩn cấp phụ thuộc loại credential, thời hạn, audience, scope, sender constraint và khả năng xác định bên đã truy cập dữ liệu.

Các bước phản ứng thường gồm:

1. **Khoanh vùng:** xác định token/code nào bị lộ, hệ thống và khoảng thời gian có thể bị ảnh hưởng. Tránh sao chép credential vào ticket hoặc chat.
2. **Ngăn sử dụng tiếp:** revoke refresh token hoặc grant liên quan; vô hiệu hóa phiên; thu hồi access token nếu authorization server hỗ trợ; giảm TTL hoặc chặn credential theo chính sách.
3. **Bảo vệ client:** nếu client secret hoặc private key bị lộ, rotate credential, cập nhật cấu hình và xác minh workload/ứng dụng hợp lệ.
4. **Làm sạch bản sao:** hạn chế truy cập log, xóa hoặc redact bản ghi theo quy trình retention/legal hold phù hợp; kiểm tra bản sao trong APM, trace, crash report, export và backup.
5. **Điều tra:** tìm các lần sử dụng token bất thường theo client, subject, audience, IP, thời điểm và hành vi API. Không đưa giá trị token vào truy vấn hoặc báo cáo.
6. **Khôi phục:** cấp lại phiên/token cần thiết, kiểm tra các client đã cập nhật redaction và xác minh không còn log token trong luồng mới.
7. **Rút kinh nghiệm:** cập nhật threat model, logging policy, kiểm thử tự động và runbook ứng phó.

Nếu chỉ authorization code bị lộ, PKCE và tính chất dùng một lần/hết hạn ngắn có thể giảm khả năng đổi code. Tuy nhiên, vẫn cần kiểm tra xem `code_verifier` có bị lộ cùng không, code đã được đổi chưa và authorization server có hỗ trợ phát hiện reuse hay không. Không kết luận code vô hại chỉ vì nó có thời hạn ngắn.

## 11. Kiểm thử để chứng minh token không bị ghi lộ

Kiểm thử nên tạo credential giả có dấu nhận diện rõ ràng, ví dụ `TEST_ACCESS_TOKEN_DO_NOT_USE`, rồi thực hiện các luồng đăng nhập, refresh, gọi API, logout và lỗi. Sau đó tìm dấu nhận diện trong tất cả nơi có khả năng lưu dữ liệu.

Danh sách kiểm tra:

- [ ] Query string không chứa access token hoặc refresh token.
- [ ] Authorization response không trả access token qua fragment/front-channel.
- [ ] Authorization code callback không bị ghi nguyên URL trong proxy, web server, application log hoặc APM.
- [ ] Header `Authorization` và cookie phiên được redact ở mọi tầng telemetry.
- [ ] Request/response body của token endpoint không bị thu thập vào log hoặc trace.
- [ ] `code_verifier`, client secret và private key không xuất hiện trong diagnostic bundle.
- [ ] Trang callback không tải script/analytics bên thứ ba trước khi xử lý xong code.
- [ ] `Referrer-Policy` được cấu hình và kiểm tra với điều hướng cross-origin.
- [ ] URL được làm sạch sau callback, nhưng hệ thống cũng đã ngăn log ở tầng trước đó.
- [ ] Browser storage không chứa refresh token dài hạn ngoài thiết kế đã được chấp thuận.
- [ ] XSS test xác nhận script không tin cậy không thể đọc dữ liệu phiên ngoài phạm vi được thiết kế.
- [ ] Log platform có phân quyền, retention và quy trình redact/xóa bản sao khi xảy ra sự cố.

## 12. Checklist thiết kế

Trước khi đưa luồng OAuth/OIDC vào vận hành, nhóm phát triển nên xác nhận:

- [ ] Không truyền access token hoặc refresh token trong URL dưới bất kỳ thành phần nào.
- [ ] Dùng Authorization Code + PKCE cho public client; không phát hành token qua Implicit Grant.
- [ ] Authorization code được xử lý nhanh, dùng một lần và ràng buộc với client, redirect URI cùng PKCE khi áp dụng.
- [ ] Callback tối giản, không tải tài nguyên bên thứ ba, có `Referrer-Policy: no-referrer` và `Cache-Control: no-store`.
- [ ] URL callback được làm sạch sau khi lấy tham số; log và telemetry đã được cấu hình redact từ trước.
- [ ] `Authorization`, cookie, code, token, verifier, client secret và private key bị loại khỏi log/trace/crash report.
- [ ] Dùng allowlist logging, kiểm thử redaction ở proxy, ứng dụng, APM và log pipeline.
- [ ] Chọn nơi lưu token theo loại ứng dụng; ưu tiên BFF cho web app cần giữ token phía server khi phù hợp.
- [ ] Cookie phiên có thuộc tính an toàn và cơ chế chống CSRF tương ứng.
- [ ] CSP, kiểm soát script bên thứ ba, phòng chống XSS và quản lý dependency được triển khai.
- [ ] Token có TTL, audience và scope tối thiểu; có refresh rotation, revocation hoặc sender constraint theo yêu cầu.
- [ ] Có quy trình ứng phó khi credential bị lộ và kiểm thử định kỳ bằng token giả.

Token leakage thường xảy ra do nhiều bản sao credential được tạo ra ngoài luồng xác thực chính: URL, log, Referer, browser storage và công cụ quan sát. Thiết kế an toàn cần giảm số nơi token xuất hiện, ngăn ghi credential từ đầu, ràng buộc authorization code bằng PKCE, chọn mô hình lưu phiên phù hợp và chuẩn bị quy trình thu hồi khi sự cố xảy ra.
