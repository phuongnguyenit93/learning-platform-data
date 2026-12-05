# Rò rỉ trong referrer: bảo vệ opaque token và OAuth 2.0 callback

> **Chương:** Token leakage  
> **Bài học:** Rò rỉ trong referrer  
> **Ngữ cảnh:** OAuth 2.0 sử dụng opaque access token. Authorization Server (AS) phát token; Resource Server (RS) xác minh token qua introspection (RFC 7662) và kiểm scope, audience, expiry, revocation cùng quyền nghiệp vụ.  
> **Mục tiêu:** Giải thích HTTP `Referer` và `Referrer-Policy`, nhận diện cách URL mang credential bị truyền sang nơi không mong muốn, phân biệt query/fragment, xây dựng OAuth callback an toàn, lựa chọn chính sách browser và xử lý sự cố token/code/state bị lộ.

## 1. Rò rỉ trong referrer là gì?

**Referrer leakage** xảy ra khi địa chỉ URL của trang đang mở được browser đưa vào header HTTP `Referer` của request khác, từ đó tiết lộ dữ liệu nhạy cảm nằm trong URL cho bên nhận request.

Ví dụ một ứng dụng OAuth chuyển browser về callback:

```text
https://app.example.com/oauth/callback?code=AUTH_CODE_X&state=STATE_Y
```

Nếu callback hiển thị một trang có ảnh, script, iframe hoặc liên kết điều hướng, browser có thể tạo request tiếp theo và đưa một phần hoặc toàn bộ URL callback vào `Referer` **tùy chính sách referrer và kiểu request**:

```http
GET /pixel HTTP/1.1
Host: metrics.example.net
Referer: https://app.example.com/oauth/callback?code=AUTH_CODE_X&state=STATE_Y
```

Đây là **minh họa trường hợp chính sách cho phép gửi URL đầy đủ**, không phải hành vi mặc định của mọi browser hiện đại khi đi cross-origin. Nếu bên nhận là một dịch vụ do bên khác kiểm soát, `code` và `state` có thể bị lộ.

Vấn đề nghiêm trọng hơn nếu URL chứa **opaque access token** hoặc **refresh token** thay vì authorization code. Một bearer token bị lộ có thể được trình lại tới RS khi nó còn hiệu lực, bất kể token có phải opaque hay không.

**Nguyên tắc nền tảng:** không đưa bearer credential vào URL có thể xuất hiện trong history, log, referrer hoặc các hệ thống quan sát request.

## 2. `Referer` và `Referrer-Policy`: tên khác nhau có chủ đích

HTTP có hai tên dễ nhầm:

- **`Referer`** (thiếu chữ “r” so với *referrer*): request header gửi địa chỉ trang nguồn theo quy tắc.
- **`Referrer-Policy`** (đúng chính tả): response header để website kiểm soát lượng thông tin referrer browser được gửi trong các request phát sinh từ document.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: no-referrer
Cache-Control: no-store
```

Nếu browser tôn trọng policy này, request được phát sinh từ trang sẽ **không có header `Referer`**.

Đừng viết `Referrer` làm HTTP request header trong tài liệu hoặc cấu hình proxy rồi tin là đã xử lý; trường chuẩn lịch sử tên `Referer`.

**`Referer` không phải `Origin`.** `Origin` là một header khác dùng trong một số mô hình request/CORS/CSRF. `Referrer-Policy` không phải cơ chế phân quyền API và không thay thế kiểm `Origin`/CSRF phù hợp.

## 3. HTTP `Referer` có thể chứa những phần nào của URL?

Một URL thông thường:

```text
https://app.example.com/callback?code=AUTH_CODE_X&state=STATE_Y#section
|----- origin --------|-- path --|------------ query ----------|fragment
```

Theo HTTP semantics, giá trị `Referer` có thể chứa **origin, path và query**, tùy policy. **Fragment** (`#section`) và **userinfo** (`username:password@host`) **không được đưa vào Referer theo chuẩn**.

Ví dụ các trường hợp:

| Phần URL | Có thể xuất hiện trong `Referer` hợp chuẩn? | Rủi ro |
| --- | --- | --- |
| Scheme, host, port (origin) | Có | Có thể lộ tên host hoặc tenant nếu nhúng vào hostname |
| Path `/oauth/callback` | Có khi policy cho phép URL đầy đủ | Có thể lộ routing/session identifier nằm trong path |
| Query `?code=...&state=...` | Có khi policy cho phép URL đầy đủ | Rò authorization code/state hoặc credential |
| Fragment `#access_token=...` | **Không** theo HTTP semantics | Vẫn có thể bị JavaScript/extension/history rò; từng có browser bug |
| Userinfo trong URL | **Không** theo chuẩn | Dù vậy không nên đặt secret tại đây |

Điều này dẫn tới hai kết luận:

1. **Query và path là nguồn rủi ro referrer trực tiếp.**
2. **Fragment không phải vùng lưu token an toàn.** Nó không đi theo `Referer` hợp chuẩn, nhưng script cùng origin có thể đọc `location.hash` và truyền nội dung tới bên khác; RFC 9700 còn ghi nhận lịch sử browser bug liên quan fragment.

Cần xác định chính xác dữ liệu đang ở query, fragment, body, cookie hay header trước khi đánh giá đường rò.

## 4. Ba đường rò cần phân biệt

| Đường rò | Ví dụ | Lớp bảo vệ chính |
| --- | --- | --- |
| **Referrer của document** | Callback có `?code=...` tạo request tới asset/link | `Referrer-Policy`, trang callback không có third-party resources, làm sạch URL |
| **URL bị gửi như request target** | API `GET /orders?access_token=T` | Không đưa token vào URL; dùng `Authorization` header hoặc cơ chế được bảo vệ phù hợp |
| **JavaScript/extension đọc URL** | Script đọc `window.location.search/hash` | Không để secret trong URL; giới hạn script, CSP, callback tối giản |

`Referrer-Policy: no-referrer` xử lý **đường thứ nhất**, không tự sửa hai đường còn lại.

Nếu access token nằm ngay ở query của request tới RS, chính RS/proxy/CDN đã nhận token trong URL dù header `Referer` rỗng. Đây vẫn là token leakage vì URL thường xuất hiện trong log và monitoring.

Nếu một script bên thứ ba chạy trong document của ứng dụng, policy referrer **không ngăn script truy cập `window.location`** trong ngữ cảnh cùng trang. Cần tránh tải script ngoài trên trang callback và không để token trong URL từ đầu.

## 5. Opaque token có giúp tránh referrer leakage không?

**Không.** Opaque token chỉ nói rằng client/RS không đọc được claim trực tiếp từ token. Chuỗi vẫn có thể là một **bearer secret**.

Giả sử:

```text
Opaque access token T = chuỗi ngẫu nhiên dài
AS store: HMAC(T) -> active=true, aud=Orders, scope=orders:read
RS: introspect T và quyết định cho phép
```

Nếu một request `Referer` hoặc URL log tiết lộ `T`:

- Attacker không cần giải mã nội dung T để thử dùng T.
- Chỉ cần trình T đến RS đúng audience trong khi nó còn active.
- RS không biết nguồn token là client hợp lệ hay attacker nếu token chỉ là bearer.
- `active:true` từ introspection cho biết trạng thái token, không xác thực ai cầm nó.

Scope/audience/TTL làm giảm phạm vi và thời gian lạm dụng, còn revocation cho phép phản ứng khi bị lộ. Sender-constrained token như **DPoP/mTLS** giảm khả năng sử dụng bản sao token ở nơi khác nếu attacker **không** có key/certificate, nhưng **không** biến việc rò secret thành sự kiện an toàn có thể bỏ qua.

## 6. Rủi ro khi OAuth callback hiển thị tài nguyên ngoài

Luồng authorization code:

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant AS as Authorization Server
    participant App as OAuth Client callback
    participant Ext as Third-party resource

    U->>AS: Authorization request
    AS-->>U: Redirect về callback?code=C&state=S
    U->>App: GET /oauth/callback?code=C&state=S
    App-->>U: HTML có ảnh/script/link bên ngoài
    U->>Ext: Tải tài nguyên hoặc điều hướng
    Note over U,Ext: Referer phụ thuộc policy; có thể tiết lộ URL callback
    Ext-->>U: Response tài nguyên
```

Nếu callback document được render với URL mang `code` và `state`, nó trở thành **nguồn referrer** cho các request tiếp theo. Theo [RFC 9700 `4.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.2), rò có thể xảy ra từ trang client hoặc trang AS khi chứa liên kết/tài nguyên bên ngoài.

Các ví dụ cần xét:

- Ảnh quảng cáo, pixel analytics hoặc iframe được tải từ domain khác.
- Nút “Support” trỏ sang hệ thống ticket của bên thứ ba.
- Script CDN của một thư viện hoặc widget hỗ trợ.
- Navigation tự động hoặc `meta refresh`.
- Link do người dùng tạo trong trang hiển thị.
- Tài nguyên **cùng origin** được phục vụ bởi đường CDN/proxy/logging khác.

Không phải mọi cross-origin request đều gửi query trong browser hiện đại. Nhưng **thiết kế bảo mật không nên phụ thuộc vào mặc định của một browser hoặc một bản policy** nếu tài liệu chứa authorization code/state.

## 7. Rò rỉ có thể xảy ra từ Authorization Server

Không chỉ callback client có rủi ro.

Authorization request đôi khi là:

```text
https://auth.example.com/authorize?
  response_type=code
  &client_id=storefront-web
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
  &state=STATE_Y
  &code_challenge=PKCE_CHALLENGE
  &code_challenge_method=S256
```

Nếu AS render trang login/consent với URL query này và nhúng third-party assets/link, referrer có thể tiết lộ **authorization request**, bao gồm `state`.

Một số dữ kiện trong authorization request có thể công khai về mặt giao thức (ví dụ `client_id` hoặc PKCE `code_challenge`), nhưng **`state` là giá trị tương quan chống CSRF của client** và không nên bị lộ. Còn có thể có resource, login hint hoặc thông tin riêng tư của người dùng trong request.

**Thời điểm rò quan trọng:** `state` bị lộ trên AS login/consent page **trước khi client xử lý callback**; client chưa thể đánh dấu nó consumed. Vì vậy chỉ dựa vào cơ chế `state` one-time sau callback để chống rò từ AS là không đủ.

AS cũng nên tránh third-party resources trên authorization endpoint, đặt policy nghiêm ngặt và hạn chế dữ liệu nhạy cảm trong authorization request URI.

## 8. Hệ quả nếu authorization code bị lộ

Authorization code là một credential ngắn hạn, dùng để đổi access token tại AS.

Nếu attacker lấy được code qua referrer:

1. Attacker có thể thử gửi code đến token endpoint trước client hợp lệ.
2. Nếu đổi code thành công, attacker có thể nhận token theo phạm vi grant.
3. Nếu client đổi code thành công trước, code phải bị AS đánh dấu đã sử dụng; attacker không được đổi lần nữa.
4. Nếu code bị dùng lại, AS cần xử lý theo chính sách phòng reuse, audit và các khuyến nghị của OAuth.

**PKCE** giúp giảm rủi ro: authorization code gắn với `code_challenge`, người đổi code cần đúng `code_verifier`. Confidential client authentication và ràng buộc redirect URI cũng là các lớp bảo vệ theo mô hình OAuth.

Nhưng PKCE **không biến referrer leak thành điều chấp nhận được**. Nếu client/attacker có thêm những dữ liệu cần thiết từ các đường khác, rủi ro vẫn tồn tại. PKCE cũng không bảo vệ một raw access token đã bị lộ và còn active; cơ chế đó không còn bước code exchange để từ chối attacker.

Theo RFC 6749, authorization code phải **bị vô hiệu sau lần dùng đầu**. Client không được “dùng lại code” để sửa lỗi callback, và AS không được cấp hai bộ token từ cùng một code.

## 9. Hệ quả nếu `state` bị lộ

`state` thường dùng để liên kết authorization response với authorization request mà client đã khởi tạo và chống một số dạng CSRF/login CSRF.

Nếu attacker biết `state` hợp lệ **trước khi callback được xử lý**, rào chắn dựa trên tính khó đoán của `state` có thể bị suy yếu. Rủi ro phụ thuộc toàn bộ luồng OAuth, cơ chế gắn browser session và các bảo vệ khác.

Một thiết kế tốt:

- Sinh `state` bằng CSPRNG với entropy đủ.
- Gắn `state` với phiên browser/request authorization đã khởi tạo.
- Kiểm `state` bằng so sánh an toàn và ngữ cảnh đúng.
- Đánh dấu `state` consumed/invalid sau khi callback hợp lệ.
- Giới hạn lifetime ngắn và không tái sử dụng qua nhiều authorization attempts.
- Không đặt `state` chứa PII hoặc secret khác dạng plaintext.
- Không lấy `state` từ giá trị dễ đoán như username/timestamp đơn thuần.
- Dùng PKCE phù hợp cùng các yêu cầu hiện đại của OAuth, không xem state thay thế tất cả.

Không kết luận “lộ state tức chắc chắn bị chiếm tài khoản” hoặc “PKCE nên bỏ state”: kết quả phụ thuộc kiến trúc và cách các biện pháp phối hợp.

## 10. Query, fragment và `response_mode`: hiểu đúng

So sánh ba kiểu trả dữ liệu qua browser:

| Cách trả về | Ví dụ | Nguy cơ điển hình |
| --- | --- | --- |
| Authorization code query | `/callback?code=C&state=S` | Code/state có thể xuất hiện trong referrer nếu URL đầy đủ được gửi, trong history/log |
| Access token qua fragment của implicit flow cũ | `/callback#access_token=T&state=S` | Fragment không nằm trong `Referer` chuẩn, nhưng bị script đọc/URL history/browser bugs |
| `response_mode=form_post` | AS trả HTML form POST chứa code/state tới callback | Tránh code nằm trong query callback theo luồng bình thường, nhưng phải bảo vệ POST/body/session/CSRF |

**Không hiểu sai:** Fragment `#access_token=...` không nằm trong HTTP request target gửi tới server ở navigation thông thường và không được đưa vào `Referer` chuẩn. Nhưng **không nên dùng fragment làm kho giữ token**; JS của trang, browser extension, browser history, script độc hại hoặc hành vi triển khai sai vẫn có thể làm lộ.

[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.2) khuyến nghị dùng **authorization code flow**, không ưu tiên response type phát access token trực tiếp tại authorization endpoint; cũng đề cập `form_post` như một biện pháp giảm rò qua referrer trong authorization response.

**`form_post` không tự giải quyết mọi vấn đề:** cần xử lý cookie, CSRF, state, cross-site POST, session fixation và không log request body chứa code/state. Với callback dạng POST, các chi tiết `SameSite` và browser behavior phải được kiểm thử.

## 11. Chính sách referrer mặc định hiện đại chưa đủ

Các browser hiện đại thường có mặc định **`strict-origin-when-cross-origin`** khi không có policy rõ. Theo policy này:

- **Same-origin:** có thể gửi origin + path + query.
- **Cross-origin HTTPS → HTTPS:** thường chỉ gửi origin, không gửi path/query.
- **HTTPS → HTTP:** không gửi `Referer` khi mức bảo mật giảm.

Ví dụ callback:

```text
https://app.example.com/oauth/callback?code=C&state=S
```

Có thể có:

```http
GET /assets/app.js HTTP/1.1
Host: app.example.com
Referer: https://app.example.com/oauth/callback?code=C&state=S
```

Đây là **same-origin request**, nên ngay cả default hiện đại có thể lộ full query cho server nhận asset hoặc một lớp logging khác trong cùng origin.

Đối với cross-origin HTTPS bình thường, default hiện đại thường chỉ gửi:

```http
Referer: https://app.example.com/
```

Nhưng các hệ thống có thể chạy browser cũ, WebView, policy được cấu hình yếu (`unsafe-url`, `no-referrer-when-downgrade`) hoặc một đường xử lý bất thường. **Không dựa vào default browser để bảo vệ callback có code/state**.

## 12. Bảng so sánh `Referrer-Policy`

Giả sử document ở:

```text
https://app.example.com/oauth/callback?code=C&state=S
```

| Policy | Same-origin HTTPS asset | Cross-origin HTTPS | HTTPS → HTTP |
| --- | --- | --- | --- |
| `no-referrer` | Không gửi `Referer` | Không gửi | Không gửi |
| `same-origin` | Có thể gửi full origin/path/query | Không gửi | Không gửi |
| `origin` | Chỉ origin | Chỉ origin | Có thể gửi origin ngay cả downgrade; cân nhắc kỹ |
| `strict-origin` | Chỉ origin | Chỉ origin nếu không downgrade | Không gửi |
| `strict-origin-when-cross-origin` | Có thể gửi full origin/path/query | Chỉ origin | Không gửi |
| `no-referrer-when-downgrade` | Full origin/path/query | Full origin/path/query | Không gửi |
| `unsafe-url` | Full origin/path/query | Full origin/path/query | Full origin/path/query |

Bảng tóm tắt hành vi chuẩn; browser/legacy user agent có thể khác nhau. Xem [MDN Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy) để đối chiếu chi tiết.

**Khuyến nghị cho OAuth callback và authorization page có tham số nhạy cảm: `Referrer-Policy: no-referrer`.** Với phần website thông thường có thể chọn policy khác cân bằng analytics và quyền riêng tư, nhưng không nên giảm policy trên callback.

### Vì sao `same-origin` chưa đủ?

Nó chặn truyền referrer cross-origin, nhưng same-origin asset, API, reverse proxy và log vẫn có thể nhận callback URL chứa code/state. `no-referrer` loại bỏ trường nguồn trên cả same-origin requests xuất phát từ document.

## 13. Biện pháp gốc: không đặt access/refresh token vào URL

Theo [RFC 6750 `5](https://www.rfc-editor.org/rfc/rfc6750.html#section-5), bearer token không nên được truyền trong page URL. Các vị trí URL điển hình gây rò:

```text
BAD:
  https://api.example.com/orders?access_token=T
  https://app.example.com/dashboard?refresh_token=R
  https://app.example.com/t/T
  https://app.example.com/callback?token=T
```

Trên API request, ưu tiên phương thức dùng **`Authorization` header** theo loại access token:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Nếu là DPoP-bound access token, dùng `Authorization: DPoP <token>` **cùng DPoP proof** đúng RFC 9449, không đổi thành Bearer.

Trên browser app/BFF, nên dùng **session cookie an toàn** để tham chiếu phiên phía server thay vì nhúng raw access/refresh token trong link. Cookie không phải lá bùa: vẫn cần `Secure`, `HttpOnly`, `SameSite` phù hợp, CSRF defense và kiểm quyền.

Một API server có thể bị thiết kế hỗ trợ `access_token` query theo một số bối cảnh chuẩn cũ, nhưng điều đó không có nghĩa **nên dùng nó trong thiết kế mới**. Query string thường rò qua history, log, analytics, proxy và Referer.

## 14. Đường phòng vệ ưu tiên cho OAuth authorization code flow

Một luồng browser/client được thiết kế an toàn nên:

1. Client tạo authorization request theo AS config tin cậy, dùng **authorization code** và PKCE khi áp dụng.
2. Client tạo `state` khó đoán và gắn với browser session/authorization attempt.
3. AS redirect đến callback URI đã đăng ký/chấp nhận đúng quy tắc.
4. Callback xử lý code/state **trước khi render nội dung có thể tạo request khác**.
5. Client đổi code tại token endpoint với PKCE verifier và client authentication nếu cần.
6. Callback **không render third-party resources** hoặc link external trên URL còn code/state.
7. Server đặt `Referrer-Policy: no-referrer`, `Cache-Control: no-store` cho callback.
8. Sau khi xử lý, điều hướng sang **URL sạch** không chứa `code`/`state`.
9. Trang đích dùng session/application state an toàn; token không xuất hiện trong URL.
10. Không log query chứa code/state và không gửi dữ liệu này sang telemetry.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant AS as Authorization Server
    participant C as Client callback
    participant T as Token endpoint
    B->>AS: Authorize với state + PKCE challenge
    AS-->>B: 302 /oauth/callback?code=C&state=S
    B->>C: GET /oauth/callback?code=C&state=S
    Note over C: Không render HTML/third-party asset
    C->>C: Verify state, dùng-once, lấy PKCE verifier
    C->>T: Exchange code bằng verifier + auth khi cần
    T-->>C: Token response
    C->>C: Tạo session server-side/hoàn tất đăng nhập
    C-->>B: 303 /app + no-referrer + no-store
    B->>C: GET /app (URL sạch)
```

**Thứ tự rất quan trọng:** phải thực hiện đúng các kiểm tra OAuth trước khi coi user đăng nhập; làm sạch URL không thay thế xác minh `state`/PKCE.

## 15. Server-side callback: xử lý rồi 303 sang URL sạch

Một pattern tốt đối với web backend/BFF là callback **không phục vụ một HTML page ở URL còn `code`/`state`**. Thay vào đó, backend xác minh, đổi code, thiết lập session rồi redirect sang đường dẫn sạch.

Ví dụ Node.js/Express **pseudocode**:

```javascript
app.get("/oauth/callback", async (req, res) => {
  // Đặt header trước khi bất kỳ response body/navigation nào được tạo.
  res.set("Referrer-Policy", "no-referrer");
  res.set("Cache-Control", "no-store");
  res.set("Pragma", "no-cache");

  try {
    const code = req.query.code;
    const state = req.query.state;

    // Phải kiểm state thuộc browser session đã khởi tạo và chỉ dùng 1 lần.
    const attempt = await authAttempts.consumeOnce(
      req.cookies.oauth_attempt,
      state
    );

    if (!attempt || typeof code !== "string") {
      return res.redirect(303, "/signin?error=authorization_failed");
    }

    // Kiểm redirect URI, token endpoint và PKCE verifier từ state server-side.
    const tokens = await oauth.exchangeCode({
      code,
      codeVerifier: attempt.codeVerifier,
      redirectUri: attempt.redirectUri
    });

    // Bảo vệ token phía backend, dùng cookie phiên opaque không lộ token.
    const session = await sessions.createForAuthorizedUser(tokens);

    res.cookie("app_session", session.id, {
      secure: true,
      httpOnly: true,
      sameSite: "lax",
      path: "/"
    });

    return res.redirect(303, "/app");
  } catch (err) {
    // Không log req.originalUrl/query chứa code/state.
    audit.record("oauth_callback_failed", { type: "internal_error" });
    return res.redirect(303, "/signin?error=authorization_failed");
  }
});
```

**Lưu ý:** `authAttempts`, `oauth`, `sessions`, `audit` là abstraction giả định; ví dụ chưa phải code production. Phải có bảo vệ session fixation, CSRF, cookie path/domain, PKCE verifier, exact redirect URI, code reuse, error state và các quy tắc OAuth khác.

Ở ví dụ, `sameSite:"lax"` có thể thích hợp cho **top-level GET callback**. Với `form_post`, cookie/CSRF cần đánh giá riêng vì cross-site POST có ngữ nghĩa cookie khác; đừng sao chép cấu hình mà chưa test.

**Không đưa code hoặc token vào query của redirect URL đích.** `/signin?error=authorization_failed` chỉ chứa mã lỗi không bí mật.

## 16. BFF bảo vệ browser khỏi raw token

Với **Backend for Frontend**, browser nhận session cookie còn access/refresh token được quản lý phía server.

```text
Browser:
  Cookie: app_session=<opaque-session-id>

BFF:
  session_id -> encrypted token material / grant mapping

BFF -> Orders RS:
  Authorization: Bearer <opaque-access-token>
```

Lợi ích:

- Browser không cần đọc raw access/refresh token.
- Callback không cần trả token trong query/fragment.
- Session có thể được revoke server-side.
- BFF có thể xử lý refresh-token rotation, sender constraint và introspection.
- Giảm bề mặt URL/history/referrer của browser.

Nhưng rủi ro vẫn còn ở:

- BFF access logs hoặc trace body chứa token.
- Session cookies bị lộ hoặc session fixation.
- CSRF khi browser tự động gửi cookie.
- XSS thực hiện hành động qua session đang mở.
- Backend log `Authorization` header khi debug.
- Third-party scripts trên trang ứng dụng lạm dụng session.

Không thay “leakage của access token trong URL” bằng “session token trong URL”. Session identifier cũng là credential cần giữ ngoài đường link.

## 17. SPA callback: xử lý URL trước khi tải nội dung ngoài

Đối với SPA dùng authorization code + PKCE, browser có thể nhận URL callback chứa `code` và `state`. Cần bootstrap tối giản:

- HTML callback không tải third-party scripts, pixel, iframe, widget hoặc external stylesheet trước khi xử lý callback.
- Response đặt `Referrer-Policy: no-referrer` ngay ở HTTP header.
- Client kiểm `state` và dùng PKCE verifier đã lưu an toàn theo flow.
- Sau khi tiếp nhận/hoàn tất xử lý callback theo thiết kế, **làm sạch URL** bằng `history.replaceState` hoặc điều hướng sang URL sạch.
- Không dùng query callback làm nguồn dữ liệu telemetry.
- Không để router ghi full URL vào error reporting.

Ví dụ thao tác **làm sạch thanh địa chỉ**, chỉ nên chạy trong callback flow được kiểm soát:

```javascript
function clearOAuthCallbackUrl() {
  const url = new URL(window.location.href);

  url.searchParams.delete("code");
  url.searchParams.delete("state");
  url.searchParams.delete("error");
  url.searchParams.delete("error_description");

  // Chỉ làm sạch fragment nếu flow đang dùng nó; đừng xóa hash
  // ngẫu nhiên của một SPA router mà chưa phân tích ngữ nghĩa.
  history.replaceState(history.state, "", url.pathname + url.search);
}
```

**Đừng gọi làm sạch trước khi logic callback lấy được `code`/`state` cần thiết.** Có thể parse vào biến tạm, kiểm flow, loại URL nhạy cảm sớm rồi đổi code theo policy. Thứ tự chi tiết phụ thuộc SDK/router.

`history.replaceState` không xóa bản sao URL đã ghi trước đó vào log, analytics, browser extension hay history sync khác. Nó **giảm cửa sổ lộ thông tin**, không thay thế no-referrer policy và thiết kế không tải external resources.

## 18. `response_mode=form_post`: giảm lộ query, không phải miễn bảo vệ

Trong OAuth/OIDC, `form_post` có thể được sử dụng nếu AS và client hỗ trợ, để authorization response tới callback qua **HTTP POST** thay vì URL query.

Ví dụ callback:

```http
POST /oauth/callback HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

code=AUTH_CODE_X&state=STATE_Y
```

Khi đó URL document không cần chứa `code` và `state` trong query. Điều này **giảm một đường rò referrer cụ thể**.

Tuy vậy:

- AS có thể tạo auto-submitting form; trang form cũng không nên nhúng tài nguyên ngoài.
- Backend/proxy/APM không được log body chứa code/state.
- Callback phải kiểm state/PKCE và xác thực browser context.
- Cấu hình cookies, đặc biệt `SameSite`, phải phù hợp với cross-site POST behavior.
- Không biến POST callback thành API chấp nhận bất kỳ code/state mà không kiểm CSRF/correlation.
- Sau xử lý vẫn nên trả `303 See Other` tới URL sạch.
- Không giả định mọi AS/SDK đều hỗ trợ response mode này; cần kiểm discovery/config.

**`form_post` là bổ sung**, không thay thế authorization code + PKCE, policy referrer và ngăn third-party content tại AS/callback.

## 19. Cấu hình `Referrer-Policy: no-referrer` tại web server

Với callback, policy cần đến **trước khi browser tạo request tài nguyên phụ**.

### Nginx minh họa

```nginx
location = /oauth/callback {
    add_header Referrer-Policy "no-referrer" always;
    add_header Cache-Control "no-store" always;

    proxy_pass http://oauth_callback_backend;
}
```

Đoạn này là minh họa; cần kiểm Nginx location inheritance, proxy routing, response header precedence và environment thực. Một cấu hình `add_header` ở location khác có thể khiến policy mặc định không được áp trên callback như mong đợi.

### Express/Node middleware minh họa

```javascript
function sensitiveOAuthPageHeaders(req, res, next) {
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("Pragma", "no-cache");
  next();
}

app.use("/oauth/callback", sensitiveOAuthPageHeaders);
app.use("/signin", sensitiveOAuthPageHeaders);
```

Nếu AS hoặc ứng dụng có **consent/login page** hiển thị authorization request query, nên áp policy nghiêm ngặt ở những route đó nữa. Đừng chỉ cấu hình callback mà quên trang `/authorize` của AS.

**HTTP response header thường tin cậy hơn việc chờ HTML meta tag được browser parse**, vì header áp sớm cho document.

## 20. HTML `meta` và link `rel=noreferrer`

Trên trang HTML, có thể dùng:

```html
<head>
  <meta name="referrer" content="no-referrer">
</head>
```

Để hạn chế referrer khi click một link ra ngoài:

```html
<a href="https://docs.example.net/help"
   rel="noreferrer noopener">
  Trợ giúp
</a>
```

Hoặc áp policy riêng cho một tài nguyên được browser hỗ trợ:

```html
<img src="https://assets.example.net/logo.svg"
     referrerpolicy="no-referrer"
     alt="Logo">
```

Tuy nhiên:

- `meta` có thể được xử lý **sau** một số hoạt động tải tài nguyên đã khởi đầu; ưu tiên response header.
- `rel=noreferrer` hữu ích cho link đó nhưng không sửa toàn bộ document.
- `referrerpolicy` trên một phần tử chỉ tác động request liên quan, không bảo vệ tất cả request khác.
- Không có thuộc tính nào ngăn JavaScript đã chạy đọc `location.href` và gửi dữ liệu đến bên thứ ba.
- Không nên đặt external link/script trên OAuth callback khi URL còn chứa code/state.

Trong browser hỗ trợ chuẩn, `rel=noreferrer` cũng ngăn truyền thông tin referrer khi điều hướng theo liên kết; `noopener` bảo vệ quan hệ opener ở trường hợp phù hợp.

## 21. CSP, third-party resources và analytics

[RFC 9700 `4.2.4](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.2.4) khuyến nghị trang kết quả authorization response và authorization endpoint **không chứa third-party resources hoặc external links**.

Một callback thực tế nên là **đường xử lý tối giản**, không phải một landing page quảng cáo.

Nếu phải render HTML, có thể cân nhắc một Content Security Policy (CSP) chặt:

```http
Content-Security-Policy: default-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
Referrer-Policy: no-referrer
Cache-Control: no-store
```

CSP trên chỉ là **ví dụ chính sách rất chặt**, không áp nguyên trạng cho mọi kiểu callback (nhất là form_post, SPA scripts hoặc một trang cần asset riêng). Cần thiết kế phù hợp use case và test browser thực.

### CSP giải quyết gì và không giải quyết gì?

- Có thể giảm khả năng tải script/resource từ domain không được phép.
- Có thể giảm một số đường exfiltration nếu cấu hình phù hợp.
- **Không biến một URL đang chứa bearer token thành an toàn**.
- Không thay thế ngăn third-party content hoặc `Referrer-Policy`.
- Không thay thế kiểm state/PKCE/client authentication.

Analytics SDK có thể tự gửi full page URL như một trường event ngoài cơ chế `Referer`. Ngay cả khi `Referrer-Policy: no-referrer`, analytics code chạy trong trang vẫn có thể gửi `location.href` nếu không được cấu hình loại bỏ thông tin nhạy cảm.

## 22. Same-origin không đồng nghĩa cùng mức tin cậy vận hành

Một lầm tưởng: “Chỉ có cross-origin mới gây rò.” Nhưng `strict-origin-when-cross-origin` vẫn có thể gửi full URL **trong same-origin requests**.

Ví dụ:

```text
Document: https://app.example.com/oauth/callback?code=C&state=S
Asset:    https://app.example.com/static/app.js
```

Request asset có thể chứa:

```http
Referer: https://app.example.com/oauth/callback?code=C&state=S
```

Dù origin giống nhau, những tuyến xử lý có thể đi qua:

- CDN hoặc WAF có đội vận hành khác.
- Proxy log giữ raw headers.
- Static asset service với retention log dài.
- APM và debugging middleware.
- Các đơn vị hỗ trợ vận hành không được phép xem code/state.

**Same-origin là một ranh giới browser, không phải bảo đảm mọi hệ thống phía sau cùng một mức quyền truy cập dữ liệu.**

Vì vậy callback cần `no-referrer` ngay cả khi không có external links, đồng thời tốt nhất **không hiển thị trang** ở URL mang code/state.

## 23. Redirect chain và trang lỗi: đừng chỉ bảo vệ đường thành công

Một OAuth callback có thể chuyển nhiều bước:

```text
AS -> /oauth/callback?code=C&state=S
   -> /auth/processing
   -> /welcome
   -> /dashboard
```

Nếu một bước trung gian render HTML, trang lỗi, debug screen hoặc analytics với query gốc, dữ liệu có thể bị phát tán.

Các rủi ro thường bị bỏ qua:

- Callback thất bại và trả một trang lỗi có ảnh/script external.
- Framework tự nhúng request URL vào error page.
- Redirect `Location` nối nguyên query callback sang trang khác.
- `next`/`returnUrl` cho phép chuyển browser sang host ngoài.
- Một route thay thế cho callback không có `Referrer-Policy`.
- AS error response `error_description` được render/đưa vào telemetry thiếu sanitization.

Tốt hơn:

1. **Đặt header no-referrer/no-store ngay cả khi callback lỗi.**
2. Không render raw code/state trong error page hoặc logs.
3. Chỉ redirect tới **URL nội bộ đã được allowlist**; không lấy open redirect từ query.
4. 302/303 sang đường sạch theo flow; đảm bảo không gắn `?code=...` sang `Location`.
5. Không tái sử dụng redirect URI như một proxy/open-redirect endpoint.
6. Kiểm cả 4xx/5xx và trang bảo trì do CDN/gateway tạo.

## 24. Browser history, log và URL: `no-referrer` không xóa được

`Referrer-Policy: no-referrer` chỉ kiểm một kênh. URL còn có thể lưu ở:

- Browser history, bookmark, tab/session restore.
- Synchronization history hoặc browser extension.
- Server access logs, reverse proxy, CDN và WAF.
- Monitoring/APM trace spans hoặc exception reports.
- Analytics events chứa `page_location`/`page_url`.
- Email/IM nếu người dùng copy-paste link.
- Screenshot, support ticket hoặc screen recording.
- Link preview bots, scanners hoặc indexing pipelines.

Do vậy chính sách phòng vệ phải có nhiều lớp:

| Lớp | Kiểm soát |
| --- | --- |
| Giao thức OAuth | Code flow + PKCE, không phát bearer token trong URL |
| Callback | Không render third-party content; xử lý và redirect sang URL sạch |
| Browser | `Referrer-Policy: no-referrer`, CSP phù hợp |
| Logging | Không ghi full URL/query của sensitive routes |
| Storage | Masking/redaction token và hạn retention |
| AS token | TTL, scope, audience, revocation và replay controls |
| Incident response | Phát hiện/thu hồi credential đã lộ, audit downstream |

Không thể “xóa toàn bộ history trên mọi máy” sau khi referrer leak đã xảy ra. Phải coi credential đã lộ có khả năng bị sao chép.

## 25. Server access log cần bảo vệ ra sao?

Mặc định của một số web servers ghi request URL có query:

```text
GET /oauth/callback?code=AUTH_CODE_X&state=STATE_Y HTTP/1.1
GET /resource?access_token=OPAQUE_T HTTP/1.1
```

Dù `Referer` bị tắt, **request target** vẫn có thể được log. Nên:

- Không log full query ở OAuth authorization/callback, token endpoints và sensitive routes.
- Mask `code`, `state`, `access_token`, `refresh_token` và cookie/session IDs.
- Tránh log HTTP `Authorization` và body token request.
- Dùng structured log với route template, status, duration và correlation ID.
- Đặt rule redaction **trước** khi log đi tới sink bên ngoài.
- Xử lý backup/log retention như dữ liệu có thể chứa credential.
- Kiểm cấu hình WAF/CDN/APM vì log có thể được ghi trước ứng dụng.

Ví dụ log nên là:

```json
{
  "event": "oauth_callback",
  "route": "/oauth/callback",
  "status": 303,
  "duration_ms": 128,
  "correlation_id": "req-2b43",
  "has_code_parameter": true,
  "has_state_parameter": true
}
```

**Không log code/state giá trị thật** để hỗ trợ debug. Nếu cần đối chiếu, dùng ID nội bộ hoặc fingerprint/HMAC được kiểm soát, thời gian lưu ngắn và quyền đọc giới hạn.

## 26. Khi nào `Referrer-Policy` không ảnh hưởng `Origin`/CSRF?

Một số người thấy `Referrer-Policy: no-referrer` rồi lo CSRF defense dùng `Referer` sẽ hỏng. Cần phân biệt:

- Chính sách referrer có thể làm browser bỏ `Referer`.
- Browser vẫn có thể gửi `Origin` ở nhiều loại request.
- Một số trường hợp policy cũng ảnh hưởng giá trị `Origin` (ví dụ có thể là `null`), tùy mode và security downgrade.
- Không nên dùng `Referer` như **duy nhất** kiểm tra CSRF.
- CSRF defense nên dựa trên session/anti-CSRF token/`Origin` validation/SameSite và policy phù hợp.

Đặc biệt, **OAuth `state` dùng để xác minh authorization response**, không phải thay thế mọi CSRF defense cho các endpoint nghiệp vụ dùng cookies.

Cần test thay đổi referrer policy với các form POST, SPA fetch và callback `form_post`. Đừng xóa header no-referrer chỉ vì một đoạn CSRF middleware cũ đòi bắt buộc có `Referer`; hãy thiết kế lại middleware theo ranh giới tin cậy đúng.

## 27. Reverse proxy, CDN và redirect URI validation

Với nhiều tầng mạng:

```mermaid
flowchart TB
    B[Browser OAuth callback URL] --> CDN[CDN / WAF]
    CDN --> PROXY[Reverse Proxy]
    PROXY --> APP[OAuth Client Backend]
    APP --> AS[Authorization Server]
    CDN -.-> LOG1[Edge logs]
    PROXY -.-> LOG2[Proxy access logs]
    APP -.-> LOG3[APM application logs]
```

Ba nơi logging có thể nhận URL query **trước khi backend xóa hoặc redirect**.

Tại từng tầng cần kiểm:

- Response header `Referrer-Policy: no-referrer` có được giữ qua proxy không?
- Header này có xuất hiện trên 302/303/4xx/5xx không?
- CDN có render custom error page chứa external assets không?
- Logs có ghi `$request_uri` hoặc biến tương đương mang query không?
- Có open redirect hoặc wildcard redirect URI làm code đi tới domain ngoài không?
- Host/scheme forwarded từ client có được tin tùy tiện không?
- Bên nào chịu trách nhiệm sanitize query trong traces và support logs?

**Redirect URI validation là rào chắn khác với referrer policy.** Nếu AS redirect trực tiếp authorization code tới domain do attacker kiểm soát vì redirect URI validation yếu, `no-referrer` không khắc phục được việc code đã gửi đến đích sai.

## 28. DPoP/mTLS và introspection có giải quyết leak không?

Nếu access token bị rò:

- **Bearer opaque token:** có thể bị trình lại nếu còn active và audience/scope cho phép.
- **DPoP-bound opaque token:** attacker chỉ có chuỗi token thường không có private key để ký proof phù hợp; RS phải kiểm `cnf.jkt`, `ath` và proof.
- **mTLS-bound opaque token:** RS phải kiểm certificate thumbprint `cnf.x5t#S256` với peer cert thực tế/nguồn trusted.
- **Introspection:** AS có thể trả `active:false` sau revocation, nhưng RS cache `active:true` có thể gây độ trễ.
- **Refresh token:** nếu rò sẽ cho khả năng xin access token mới; bảo vệ rotation/sender constraint và revoke family theo policy.

**Không dùng DPoP/mTLS như lý do hợp thức hóa việc đặt token trong URL.** URL vẫn lộ metadata và có thể bị lạm dụng trong một số mô hình nếu attacker có cả key/runtime.

Tương tự, **AS introspection không phải cơ chế phát hiện kênh rò**. Nó xác minh trạng thái credential; tự nó không biết token từng nằm trong `Referer` của một request analytics.

## 29. Playbook khi phát hiện token/code/state bị rò

Một quy trình ứng phó cần dựa trên **loại dữ liệu, thời điểm và khả năng bị sử dụng**:

### Giai đoạn 1 — Cô lập nguồn rò

1. Xác định route và policy: URL nào chứa code/state/token, request nào gửi `Referer`.
2. Loại bỏ external resources, link hoặc script không cần thiết trên AS/callback.
3. Áp `Referrer-Policy: no-referrer` và `Cache-Control: no-store` ở đúng route.
4. Chuyển callback sang xử lý rồi redirect sang URL sạch.
5. Vá logging/CDN/APM để không tiếp tục ghi/query credential.
6. Không tải và chia sẻ bản log chứa raw token vào chat/ticket không được bảo vệ.

### Giai đoạn 2 — Đánh giá credential

7. Rò **access token**: xác định issuer, client, audience, scope, expiry, sender constraint và revoke token/grant liên quan theo policy.
8. Rò **refresh token**: thu hồi refresh family/grant phù hợp, điều tra rotation/reuse và cấp lại authorization.
9. Rò **authorization code**: kiểm code đã consumed chưa, khả năng code exchange, PKCE/client auth; cân nhắc revoke các token phát sinh nếu có dấu hiệu sử dụng trái phép.
10. Rò **state**: xác định authorization attempts chưa hoàn tất; invalidate state/session attempts có thể bị ảnh hưởng.
11. Rà soát logs của AS/RS để phát hiện exchange/replay bất thường.

### Giai đoạn 3 — Phục hồi và thông báo

12. Kiểm RS cache invalidation và khoảng trễ revocation.
13. Rotate credential/key nếu có bằng chứng lộ key hoặc client secret, không mặc nhiên chỉ revoke một access token là đủ.
14. Giới hạn quyền truy cập/retention của logs đã nhận dữ liệu nhạy cảm.
15. Thực hiện thông báo, điều tra, bảo tồn bằng chứng và quy trình pháp lý nếu áp dụng.
16. Thêm regression test, review default middleware và owner của header/log config.

**Không dùng phương án “che code trong giao diện” thay việc revoke credential đã lộ**. Rò rỉ có thể đã xảy ra qua request trước khi giao diện được sửa.

## 30. Ví dụ thực tế: Orders BFF và analytics pixel

Hệ thống:

```text
AS issuer:     https://auth.example.com
OAuth client:  storefront-bff
Callback:      https://shop.example.com/oauth/callback
Resource:      https://api.example.com/orders
Access token:  opaque bearer, aud=Orders, scope=orders:read
Browser:       dùng cookie session, không giữ access token
```

### Thiết kế lỗi

Sau authorization, browser đến:

```text
https://shop.example.com/oauth/callback?code=C1&state=S1
```

Callback render một HTML template có:

```html
<img src="https://analytics.example.net/pixel" alt="">
<a href="https://help.example.net/support">Trợ giúp</a>
```

Nếu cấu hình `Referrer-Policy: unsafe-url` hoặc một policy gửi URL đầy đủ cross-origin, analytics/help có thể nhận:

```http
Referer: https://shop.example.com/oauth/callback?code=C1&state=S1
```

Ngay cả khi browser hiện đại chỉ gửi origin cross-origin theo mặc định, **same-origin assets** vẫn có thể nhận full URL chứa query, và JavaScript analytics có thể tự đọc `window.location.href` nếu được tải vào trang.

### Thiết kế sửa đúng

- AS login/consent và client callback không tải third-party content.
- Callback nhận code/state, kiểm state/PKCE, đổi code server-side.
- Backend lưu token an toàn, lập phiên server-side.
- Trả `303 Location: /app`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`.
- Browser vào `/app` với URL sạch; chỉ từ đây mới tải nội dung thường.
- Edge/proxy logs không giữ raw query callback.
- BFF gửi opaque access token qua `Authorization` header khi gọi Orders API.
- RS introspect token, kiểm `active`, `aud`, `scope`, expiry và owner/tenant.

### Nếu C1 đã bị rò?

PKCE và code one-time có thể ngăn hoặc giảm khả năng attacker đổi code; nhưng phải kiểm timeline và audit thay vì mặc định an toàn. Nếu có bằng chứng attacker đã đổi code hoặc token phát sinh bị lộ, cần áp revocation/incident process.

**Đích đúng:** không chỉ “analytics không nhìn thấy code” mà là **không để URL chứa credential trở thành một trang hoạt động có thể phát request ngoài hoặc bị log tùy tiện**.

## 31. Kiểm thử referrer leakage bằng browser thực

Các kiểm thử nên dùng browser automation hoặc DevTools và một server nhận request ở môi trường kiểm thử. **Chỉ sử dụng token/code giả, không đưa production credential vào hệ thống quan sát.**

Ví dụ test matrix:

| Ca kiểm | Điều cần quan sát | Kỳ vọng |
| --- | --- | --- |
| Callback trả `Referrer-Policy: no-referrer` | Network response headers | Có header trên 200/302/303/4xx/5xx liên quan |
| Callback tải same-origin asset | Asset request `Referer` | Không có header nếu document no-referrer |
| Callback có third-party image | Request tới image host | Không có `Referer`; tốt hơn không tải asset |
| Callback click external link | Navigation `Referer` | Không gửi |
| Callback HTTP 500 | Trang lỗi và header | Không render URL query/token, vẫn no-referrer |
| Callback xử lý xong | Address bar | Không còn `code`/`state` |
| Server 303 clean redirect | `Location` | Không có code/state |
| Error path 303 | URL cuối cùng | Không mang query OAuth gốc |
| AS authorization page | Referrer policy | no-referrer hoặc chính sách đủ nghiêm theo threat model |
| AS consent/login resources | Third-party scripts/images | Không có external content trên trang nhạy cảm |
| Browser default `strict-origin-when-cross-origin` | Same-origin request | Chứng minh full path/query vẫn có thể xuất hiện |
| Policy `unsafe-url` | Cross-origin request | Test chứng minh có thể lộ full URL, sau đó loại bỏ |
| URL fragment token giả | `Referer` | Fragment không xuất hiện theo HTTP chuẩn |
| Fragment trong JS | `location.hash` | Script có thể đọc; không coi fragment là kho secret an toàn |
| Access token in query (negative) | Proxy/CDN log | Test phát hiện và cấm dùng ở production |
| `Referrer-Policy` on only success | 4xx/5xx | Test phát hiện chỗ thiếu và sửa |
| Analytics event `page_location` | Event payload | Callback URL/code/state không bị gửi |
| Server access logs | Query string | Code/state đã được redact/không log |
| Proxy request logs | `Referer`/full URL | Không giữ code/state |
| WebView/mobile | Header behavior | Không dựa vào default desktop browser |
| `form_post` callback | Request body/log/cookie | Kiểm state/PKCE, không log, xử lý cross-site POST |
| Code reuse | AS token endpoint | Code đã dùng không đổi lần nữa |
| PKCE verifier sai | AS | Không đổi code thành token |
| State sai hoặc reused | Client callback | Từ chối |
| Redirect URI bị thao túng | AS | Không chuyển code tới domain ngoài |
| Token bị revoke | RS introspection | `active:false` khi AS state cập nhật |
| RS cache đang active | Revocation lag | Đo window theo policy |
| Browser history sau cleanup | History/location | URL sạch hiện tại; không tuyên bố xóa mọi bản ghi trước |
| `Origin`/CSRF sau no-referrer | App forms/API | CSRF middleware vẫn đúng |
| CDN custom error page | External requests | Không phát URL callback nhạy cảm |

Phải test **request thực** ở Network tab, không chỉ kiểm HTML source có một meta tag. Cấu hình policy tại CDN/proxy có thể bị ghi đè trong đường lỗi hoặc đường redirect.

## 32. Pseudocode kiểm tự động một callback không rò referrer

Một bài test browser automation minh họa, với dữ liệu **giả**, có thể kiểm header và redirect:

```javascript
// Pseudocode theo phong cách Playwright. Test environment phải
// có cơ chế fake AS / fake code exchange đáng tin để tránh dùng
// authorization code thật.

test("OAuth callback never exposes code in referrer", async ({ page }) => {
  const observedReferers = [];

  page.on("request", request => {
    const value = request.headers()["referer"];
    if (value) observedReferers.push(value);
  });

  // Fake callback phải dùng một session/state được tạo bởi test fixture.
  await page.goto(
    "https://shop.test.example/oauth/callback?code=FAKE_CODE&state=FAKE_STATE"
  );

  await page.waitForURL("https://shop.test.example/app");

  expect(page.url()).not.toContain("FAKE_CODE");
  expect(page.url()).not.toContain("FAKE_STATE");

  for (const value of observedReferers) {
    expect(value).not.toContain("FAKE_CODE");
    expect(value).not.toContain("FAKE_STATE");
  }
});
```

**Giới hạn:** test này chỉ thấy các request trong browser automation đã được instrument. Một bằng chứng mạnh hơn cần kiểm **request headers thực tại server nhận**, CDN/proxy logs, các loại navigation, error paths và browser versions. Test phải thiết lập state/PKCE giả hợp lệ để callback chạy đúng luồng.

Nếu test chỉ kiểm có `Referrer-Policy` trên response cuối `/app` mà bỏ response `/oauth/callback`, nó có thể bỏ sót đường rò chính.

## 33. Những sai lầm phổ biến

| Sai lầm | Tại sao nguy hiểm | Hướng sửa |
| --- | --- | --- |
| Cho opaque access token vào query | Bearer secret có thể bị log hoặc referrer leak | Dùng `Authorization` header/token exchange đúng |
| Nghĩ opaque token không thể bị sử dụng nếu bị lộ | Attacker không cần giải mã để trình bearer | Bảo vệ token, TTL, audience, revoke |
| Chỉ dựa vào default browser | Same-origin referrer vẫn có query; legacy/policy có thể khác | Explicit `no-referrer` trên callback |
| Đặt `same-origin` và nghĩ mọi request đều an toàn | Same-origin asset/log có thể nhận full URL | `no-referrer` cho trang nhạy cảm |
| Chỉ dùng `Referrer-Policy` mà vẫn tải third-party script | Script có thể đọc `location.href` | Callback không tải third-party content |
| Chỉ xóa query sau khi analytics khởi tạo | URL đã có thể được gửi | Callback bootstrap tối giản, xử lý trước |
| Chỉ bảo vệ success path | Error page/redirect có thể rò | Bảo vệ 4xx/5xx và mọi redirect |
| Tự gửi access token trong fragment vì “không có Referer” | JS/history/extensions và browser bugs | Authorization code + PKCE; không token trong URL |
| Coi PKCE là giải pháp chống referrer leak | PKCE giảm khả năng đổi code, không ngăn URL bị lộ | Kết hợp no-referrer/clean URL |
| Coi `form_post` là không cần state/CSRF | POST vẫn cần correlation và bảo vệ phiên | Kiểm state, PKCE, cookie policy |
| Log `req.originalUrl` trên callback | URL chứa code/state xuất hiện trong log | Structured route log không query |
| Proxy log `Referer` nguyên văn | Lưu credential do browser phát | Redaction/retention |
| Chuyển `Location` kèm code/state sang `/app` | URL vẫn mang secret | Redirect sang URL sạch |
| Tin user-controlled `next` redirect URI | Code có thể chuyển tới site attacker | Allowlist/exact redirect validation |
| Dùng `Referer` làm CSRF defense duy nhất | no-referrer có thể khiến header vắng | `Origin`, CSRF token, SameSite theo threat model |
| Coi `Referrer-Policy` xóa history/log | Header không xóa bản sao đã ghi | Giảm credential trong URL và IR khi lộ |
| Revoke access token mà quên refresh family | Attacker có refresh token vẫn xin token mới | Revoke đúng phạm vi grant/family |
| Mở RS cache active vô hạn sau revoke | Token có thể tiếp tục được nhận | TTL hữu hạn và invalidation |
| Tin JS analytic không gửi URL chỉ vì no-referrer | Script có thể đọc location trực tiếp | Không tải script trên callback, config redaction |

## 34. Checklist triển khai production

### Luồng OAuth

- [ ] Dùng authorization code + PKCE khi áp dụng; không phát access token trực tiếp trong redirect URL.
- [ ] Không đặt opaque access token, refresh token hoặc session ID trong query/path/fragment.
- [ ] `state` được sinh bằng CSPRNG, gắn với phiên và consumed sau callback.
- [ ] AS cấp authorization code short-lived, single-use và ràng buộc với client/PKCE.
- [ ] Callback xác minh đúng client, state, code, redirect URI và PKCE.
- [ ] Sau callback, chuyển sang URL sạch; không render trang có third-party resources khi query còn nhạy cảm.
- [ ] `form_post` nếu dùng phải kiểm cookie/session/CSRF và không log POST body.

### Browser, web và network

- [ ] Callback và AS authorization endpoint có `Referrer-Policy: no-referrer` theo threat model.
- [ ] Policy áp trên success/error/redirect responses thích hợp.
- [ ] Không nhúng third-party script, image, iframe, link ngoài tại trang nhạy cảm.
- [ ] CSP được thiết kế chặt, không xem là thay thế referrer policy.
- [ ] Tài nguyên cùng origin cũng được đánh giá vì `Referer` có thể mang full query.
- [ ] CDN/WAF/proxy không log raw callback query hoặc `Referer` nhạy cảm.
- [ ] Browser/WebView và các phiên bản được support đều được kiểm thử.
- [ ] External links ngoài vùng nhạy cảm dùng `noreferrer` nếu phù hợp.
- [ ] Không để open redirect hoặc redirect URI wildcard đưa code tới host khác.

### Token, vận hành và ứng phó

- [ ] Client/BFF gửi access token qua header theo token type, RS kiểm introspection.
- [ ] Token có scope/audience/TTL tối thiểu và chính sách revocation rõ.
- [ ] Nếu có DPoP/mTLS, RS thực sự kiểm sender binding, không chỉ `active:true`.
- [ ] RS cache TTL không mở rộng cửa sổ revocation vô hạn.
- [ ] Log/APM/analytics có redaction code, state, token, cookie và Authorization.
- [ ] Có kiểm thử callback, same-origin/cross-origin, error page và logs.
- [ ] Có playbook khi access/refresh token hoặc authorization code bị lộ.
- [ ] Không khẳng định đã hết rủi ro chỉ vì browser hiện tại không gửi query cross-origin.

## 35. Câu hỏi tự kiểm tra

**1. Header gửi địa chỉ trang nguồn trong HTTP tên gì?**  
`Referer`. Header điều khiển mức thông tin gửi là `Referrer-Policy`.

**2. `Referer` có thể mang authorization code không?**  
Có, nếu code nằm trong URL query/path và policy cho phép gửi URL đầy đủ.

**3. Có phải browser hiện đại mặc định luôn gửi full callback URL cho website khác?**  
Không. `strict-origin-when-cross-origin` thường chỉ gửi origin cross-origin HTTPS, nhưng same-origin vẫn có thể gửi full path/query, và client cấu hình/legacy có thể khác.

**4. Vì sao `same-origin` chưa đủ cho callback?**  
Nó vẫn cho same-origin assets/proxy nhận full callback URL mang code/state.

**5. Policy phù hợp cho trang callback nhạy cảm là gì?**  
`Referrer-Policy: no-referrer`, kết hợp không tải third-party content và redirect nhanh sang URL sạch.

**6. Fragment `#access_token=T` có xuất hiện trong `Referer` theo chuẩn không?**  
Không. Nhưng token vẫn có thể bị JavaScript/extension/history làm lộ; không nên dùng fragment làm nơi lưu secret.

**7. Vì sao opaque token bị rò vẫn nguy hiểm?**  
Vì nếu nó là bearer, attacker chỉ cần trình đúng chuỗi còn hạn, không cần giải mã token.

**8. `Referrer-Policy: no-referrer` có ngăn script thứ ba đọc `window.location.href` không?**  
Không. Chính sách chỉ điều khiển thông tin referrer của browser; script trong page có thể đọc URL.

**9. Vì sao PKCE quan trọng khi code bị lộ?**  
Attacker có code nhưng thiếu `code_verifier` phù hợp sẽ khó đổi code thành token tại AS.

**10. PKCE có giúp chặn raw access token bị rò qua URL không?**  
Không trực tiếp. Access token có thể được trình tới RS mà không qua bước code exchange.

**11. Có nên log `req.originalUrl` tại callback không?**  
Không nếu nó có `code`/`state`. Nên log route template và correlation ID, không raw query.

**12. `form_post` có bỏ yêu cầu kiểm `state` không?**  
Không. Client vẫn phải xác minh authorization response gắn đúng request/browser session.

**13. Vì sao HTTP 303 sang `/app` giúp giảm rủi ro?**  
Nó đưa browser tới URL sạch trước khi render trang ứng dụng và tải các tài nguyên khác.

**14. Nếu BFF giữ token phía server thì browser có hoàn toàn không có credential không?**  
Không. Browser thường vẫn có session cookie, cũng cần chống lộ/CSRF/session fixation.

**15. Nếu AS dùng no-referrer, client callback có cần no-referrer không?**  
Có. Hai document thuộc hai ranh giới khác nhau, có thể rò state từ AS và code/state từ client.

**16. Khi phát hiện refresh token bị lộ, chỉ revoke một access token có đủ không?**  
Thường không; cần đánh giá/revoke refresh family hoặc grant liên quan theo policy.

**17. Thế nào là same-origin referrer leak qua hệ thống log?**  
Browser gửi full callback URL trong `Referer` của asset request cùng origin; proxy/CDN/static service có thể ghi lại query.

**18. Vì sao không dùng `Referer` như tín hiệu CSRF duy nhất?**  
Header có thể vắng vì policy/privacy; CSRF defense cần mô hình session/token/`Origin` phù hợp.

**19. DPoP/mTLS giúp gì nếu access token bị sao chép?**  
Nếu RS kiểm đúng binding, bản sao token đơn thuần thường không đủ vì thiếu private key/chứng chỉ đúng.

**20. Kiểm thử `Referrer-Policy` chỉ bằng việc nhìn source HTML có đủ không?**  
Không. Cần kiểm browser request headers, redirect/error paths, CDN/proxy logs và tài nguyên same-origin/cross-origin.

## 36. Tài liệu tham khảo

- [RFC 9700 — Best Current Practice for OAuth 2.0 Security, `4.2 Credential Leakage via Referer Headers](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.2): tấn công và biện pháp khi code/state/token bị rò từ AS/client websites.
- [RFC 9110 — HTTP Semantics, `10.1.3 Referer](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.1.3): ngữ nghĩa header `Referer` và giới hạn fragment/userinfo.
- [MDN — Referrer-Policy HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): directives và `strict-origin-when-cross-origin` mặc định trong browser hiện đại.
- [MDN — Referer HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer): các thành phần URL browser được phép gửi.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage, `5 Security Considerations](https://www.rfc-editor.org/rfc/rfc6750.html#section-5): bearer token không nên nằm trong page URL.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): authorization code, redirect URI, token endpoint và `state`.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): code verifier/challenge và bảo vệ code exchange.
- [OAuth 2.0 Form Post Response Mode](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html): authorization response qua form POST.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS kiểm trạng thái opaque access token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): phản ứng khi token đã bị lộ/không còn cần dùng.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained access token ở tầng HTTP.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound token.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): bảo vệ luồng OAuth, redirect, PKCE và token.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh đưa secrets/credential vào logs.

> **Ghi nhớ:** **Rò rỉ trong referrer** là khi URL của trang chứa authorization code, state hoặc token được đưa vào `Referer` của request khác. **Opaque không có nghĩa an toàn khi bị lộ**: bearer token vẫn có thể được dùng nguyên chuỗi. Header `Referer` theo chuẩn không chứa fragment, còn browser hiện đại thường chỉ gửi origin cross-origin theo mặc định; nhưng **same-origin requests vẫn có thể gửi full path/query**, và script bên thứ ba có thể đọc URL trực tiếp. Bảo vệ đúng là **không đưa bearer secret vào URL**, dùng **authorization code + PKCE**, đặt **`Referrer-Policy: no-referrer`** trên AS authorization/callback nhạy cảm, **không render third-party content** trước khi xử lý, **đổi code rồi redirect sang URL sạch**, chống rò qua logs/CDN/analytics và có **revocation/incident response** khi credential đã bị lộ.
