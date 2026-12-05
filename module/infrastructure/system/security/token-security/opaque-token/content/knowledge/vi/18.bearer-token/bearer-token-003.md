# Token trong cookie: lưu và truyền bearer token an toàn trong ứng dụng web

Một **bearer token** được sử dụng theo nguyên tắc *ai đang sở hữu token thì có thể thử dùng token đó*; phía Resource Server (RS) phải kiểm tra tính hợp lệ và quyền truy cập. Trong trình duyệt, **cookie** là một cơ chế lưu và tự động gửi dữ liệu theo chính sách của browser. Khi đặt bearer access token vào cookie, người thiết kế đang kết hợp **một credential có quyền truy cập API** với **một cơ chế truyền credential tự động theo request**. Sự kết hợp này có thể thuận tiện nhưng kéo theo các rủi ro đặc thù như **CSRF, session hijacking, lộ token qua cookie, sự khác biệt SameSite/CORS và khó kiểm soát nơi token được gửi**.

Bài thuộc chương **Bearer token** với đề tài **Token trong cookie** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung tập trung vào **opaque access token** trong OAuth 2.0: phân biệt cookie chứa access token với **cookie chứa session ID cho BFF**, cách chuyển token đến RS, kiểm tra qua **introspection**, cùng scope, audience, thời hạn, refresh token, thu hồi, caching và tính sẵn sàng.

> **Thông điệp quan trọng:** **Cookie không biến bearer token thành token chống phát lại.** `HttpOnly` giảm nguy cơ JavaScript đọc token, `Secure` giới hạn truyền qua HTTPS và `SameSite` hỗ trợ chống một số kiểu CSRF; **không thuộc tính nào thay thế xác minh token, phân quyền API hoặc thiết kế phiên an toàn**. Đối với nhiều ứng dụng web, **cookie chứa session ID ngẫu nhiên và access/refresh token được giữ ở backend (BFF)** là lựa chọn dễ kiểm soát hơn việc đưa raw OAuth access token vào cookie của browser.

## 1. Phân biệt cookie, bearer access token và session ID

Ba thứ thường xuất hiện cùng nhau, nhưng không phải một:

| Khái niệm | Vai trò | Ai phát hành/quản lý? | Được gửi đi đâu? |
|---|---|---|---|
| **HTTP cookie** | Cơ chế browser lưu và tự gắn cặp tên–giá trị vào request phù hợp | Server đặt bằng `Set-Cookie`; browser thực thi thuộc tính cookie | Host/path/điều kiện SameSite phù hợp |
| **OAuth bearer access token** | Credential cho phép client yêu cầu truy cập tài nguyên được bảo vệ | Authorization Server (AS) | Thường trong `Authorization: Bearer ...` tới RS theo RFC 6750 |
| **Session ID** | Định danh phiên ứng dụng, liên kết tới trạng thái tại server | Ứng dụng/BFF hoặc session service | Thường nằm trong cookie gửi về ứng dụng |

**Một session ID có thể là bearer credential theo nghĩa bảo mật**: ai lấy được session cookie có thể thử chiếm phiên. Nhưng session ID đó **không tự động là OAuth access token**. Nó thường chỉ tra cứu phiên trong kho của ứng dụng/BFF; BFF mới là bên giữ access token dùng để gọi API phía sau.

### Hai cookie rất khác nhau

**A. Cookie chứa trực tiếp OAuth access token:**

```http
Set-Cookie: __Host-access_token=opq_R8f4Lz...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600
```

Browser giữ **giá trị access token**; server nhận request có cookie và phải có logic **chủ động chuyển hoặc xác minh** token. Cookie không tự trở thành header Bearer.

**B. Cookie chứa session ID cho BFF:**

```http
Set-Cookie: __Host-session=sess_8kQw4Y...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Browser chỉ giữ một **session ID khó đoán**. BFF tra cứu trạng thái phiên phía server rồi lấy access token/refresh token đã bảo vệ để gọi RS.

Hai ví dụ là thiết kế minh họa, không phải cấu hình áp dụng nguyên xi cho mọi trình duyệt, route hoặc luồng đăng nhập.

## 2. RFC 6750 quy định cách dùng Bearer token như thế nào?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** mô tả cách client sử dụng OAuth bearer access token khi gọi tài nguyên được bảo vệ. Phương thức phổ biến và được khuyến nghị là HTTP authorization header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_R8f4Lz...
Accept: application/json
```

RFC 6750 cũng mô tả những điều kiện giới hạn cho truyền token qua form body và query parameter, nhưng **đưa token vào HTTP cookie không phải phương thức truyền access token được chuẩn hóa bởi RFC 6750**.

Điều đó có những hệ quả:

1. **RS triển khai OAuth Bearer theo chuẩn không mặc nhiên đọc access token từ `Cookie`.**
2. Nếu một gateway/backend quyết định nhận token từ cookie, đó là **hợp đồng ứng dụng bổ sung**, phải thiết kế cách trích xuất, chống CSRF, chống nhiều nguồn credential và kiểm tra token.
3. Cookie tự động được browser gửi tới các request thỏa điều kiện, trong khi header Bearer thường được **mã ứng dụng chủ động thêm** vào request.
4. Không nên đặt access token trong query string vì URL có thể lọt vào history, access log, referrer, analytics và hệ thống giám sát.
5. Dù token nằm ở header hay cookie, RS vẫn phải xác minh token qua AS/introspection đối với opaque token và thực hiện phân quyền.

### Cookie không tự biến thành Authorization header

Request từ browser:

```http
GET /api/orders/42 HTTP/1.1
Host: app.example.com
Cookie: __Host-access_token=opq_R8f4Lz...
```

Khác với request:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_R8f4Lz...
```

**Không được giả định cả hai tương đương.** Nếu ứng dụng hỗ trợ cookie chứa token, một **gateway hoặc backend được tin cậy** phải biết lấy token từ cookie cho đúng route và chuyển thành credential mà RS xác minh. Nếu chuyển tiếp cookie nguyên vẹn tới API chưa có hợp đồng hỗ trợ, rất có thể RS sẽ trả 401 vì không thấy Bearer header.

## 3. Ba mô hình kiến trúc cần lựa chọn rõ ràng

| Mô hình | Browser giữ gì? | Ai gọi RS bằng Bearer header? | Ưu điểm | Rủi ro/chi phí chính |
|---|---|---|---|---|
| **A — BFF + session cookie** | Session ID, không giữ raw OAuth token | **BFF** | Token nằm server-side; scope cookie chỉ cho ứng dụng; dễ tách token API | Phải vận hành phiên, kho token, CSRF, session hijacking, BFF availability |
| **B — Access token trong HttpOnly cookie** | Raw OAuth access token trong cookie | Backend/gateway/RS được thiết kế đọc cookie rồi xác minh | Ít lớp session trung gian trong một số kiến trúc | Cookie tự gửi gây CSRF; token xuất hiện ở browser; domain/path/refresh phức tạp |
| **C — Client lưu token và chủ động gắn header** | Access token trong bộ nhớ ứng dụng hoặc nơi được thiết kế | Frontend/client | Phù hợp nhiều API dùng chuẩn Bearer, không dựa vào cookie tự gửi token | XSS có thể lấy hoặc dùng token; chính sách lưu/refresh là bài toán khó |

**Mô hình A** thường là lựa chọn ưu tiên khi ứng dụng web có thể vận hành BFF. Nó không loại bỏ mọi nguy cơ web session: cookie phiên vẫn là credential và cần CSRF, XSS, cookie/session hardening.

**Mô hình B** cần một **quyết định kiến trúc có chủ ý**. Không nên vô tình bật nhận access token từ cookie ở mọi endpoint. Chỉ hỗ trợ khi đã thiết kế chính sách parser, CSRF, domain, middleware và xử lý lỗi tương ứng.

**Mô hình C** tránh sử dụng cookie làm cách tự gắn OAuth access token nhưng không giải quyết tận gốc rủi ro JavaScript bị chiếm quyền. Lựa chọn phụ thuộc mối đe dọa, môi trường browser, khả năng bảo vệ backend và trải nghiệm người dùng.

## 4. Luồng chuẩn theo mô hình BFF: browser chỉ thấy session cookie

Giả sử ứng dụng `https://app.example.com` hiển thị đơn hàng lấy từ `https://api.example.com/orders`, và AS đặt tại `https://auth.example.com`.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Browser
    participant F as BFF tại app.example.com
    participant A as Authorization Server
    participant R as Orders API
    U->>B: Chọn đăng nhập
    B->>F: GET /login
    F->>F: Sinh state + PKCE verifier/challenge
    F-->>B: Redirect đến AS
    B->>A: Authorization request
    A->>U: Xác thực và consent nếu cần
    A-->>B: Redirect callback kèm code, state
    B->>F: GET /oauth/callback
    F->>F: Kiểm tra state, issuer, redirect và transaction
    F->>A: POST /token + code + PKCE + client authentication
    A-->>F: Opaque access token và refresh token nếu cấp
    F->>F: Lưu token server-side, tạo session ID ngẫu nhiên
    F-->>B: Set-Cookie HttpOnly Secure SameSite
    B->>F: GET /api/orders với session cookie
    F->>F: Xác minh session và chính sách CSRF nếu phù hợp
    F->>R: GET /orders + Authorization Bearer token
    R->>A: Introspection khi cache miss
    A-->>R: active, scope, aud và metadata phù hợp
    R->>R: Kiểm tra quyền trên order/tenant
    R-->>F: Dữ liệu hoặc lỗi
    F-->>B: Kết quả theo phiên ứng dụng
```

**Điểm bảo mật của luồng:** Browser **không nhận raw OAuth access token** ở response JavaScript hay trong cookie. Browser nhận **session ID**. BFF mới thực hiện token exchange, bảo vệ access/refresh token và gắn header Bearer ở request tới RS.

### Một cấu trúc lưu trữ session

```yaml
session_record:
  session_key_hash: "hmac-of-session-id"
  user_key: "trusted-issuer|user-123"
  oauth_client_id: "orders-web-backend"
  access_token_ref: "vault://sessions/8kQw/access"
  refresh_token_ref: "vault://sessions/8kQw/refresh"
  granted_scopes: ["orders:read"]
  granted_audience: "https://api.example.com/orders"
  session_expires_at: "2026-12-05T04:00:00Z"
  last_activity_at: "2026-12-05T03:20:00Z"
  revoked: false
```

Đây là **schema minh họa**, không phải một format OAuth hoặc session store bắt buộc. Trong triển khai thật, cần giới hạn truy cập kho session/token, bảo vệ dữ liệu ở trạng thái lưu, bảo vệ khóa HMAC/secret, áp dụng TTL và chính sách logout.

### Vì sao session ID khác access token?

- **Session ID** nhận diện phiên giữa browser và BFF. Nó chỉ có ý nghĩa trong **hợp đồng phiên của BFF**.
- **OAuth access token** cho phép BFF gọi RS theo scope/audience đã cấp.
- Khi session bị vô hiệu hóa, BFF ngừng sử dụng token trên behalf của phiên ngay cả khi AS chưa thu hồi access token.
- Khi access token hết hạn hoặc bị thu hồi, BFF cần xin token mới theo luồng hợp lệ hoặc từ chối; phiên browser không tự làm token của AS còn hiệu lực.

**Không bao giờ dùng session ID làm Bearer access token gửi trực tiếp tới Orders API** trừ khi hệ thống đã định nghĩa cơ chế chuyển đổi riêng rõ ràng. BFF không nên giả định chúng hoán đổi được.

## 5. Khi trực tiếp đặt OAuth access token trong cookie

Một ứng dụng có thể đặt opaque access token vào cookie `HttpOnly`:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-access_token=opq_a6N2...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600
Cache-Control: no-store
Content-Type: application/json

{"ok": true}
```

Browser sẽ tự gửi cookie tới `app.example.com` khi request phù hợp:

```http
POST /api/orders/42/confirm HTTP/1.1
Host: app.example.com
Cookie: __Host-access_token=opq_a6N2...
Content-Type: application/json

{"confirm": true}
```

Backend/gateway **có thể** được thiết kế để:

1. Đọc đúng cookie credential đã quy định, từ chối trùng tên hoặc nhiều nguồn xác thực mơ hồ.
2. Chỉ thực hiện xác thực cho endpoint được cấu hình nhận cookie.
3. Trích xuất token **nguyên vẹn**, kiểm tra nó có giá trị và phù hợp parser.
4. Nếu backend chính là RS: gọi introspection hoặc xác minh theo hợp đồng, kiểm tra `active`, audience, scope, thời hạn và quyền nghiệp vụ.
5. Nếu backend là proxy đến RS khác: **không chuyển cookie không cần thiết**; dùng `Authorization: Bearer` trong request back-channel, với các kiểm soát tin cậy.
6. Bảo vệ thao tác thay đổi trạng thái bằng **CSRF defense** vì browser tự gửi cookie.
7. Đảm bảo token không rò qua log `Cookie`, cache HTTP, tracing hoặc error reporting.

### Hạn chế quan trọng: cookie vẫn chứa token gốc

Dù `HttpOnly` ngăn JavaScript đọc `document.cookie`, token vẫn tồn tại trong **browser cookie store** và được gửi tới server theo điều kiện cookie. Với một số loại xâm nhập thiết bị, browser, proxy hay server, token vẫn có thể bị đánh cắp. Giá trị token đó thường có thể được **phát lại** ở nơi khác nếu chỉ là bearer token và chưa có sender constraint.

Đặt token trực tiếp trong cookie không mặc nhiên giải quyết hết bài toán bảo vệ token; nó **thay đổi nơi token nằm và cách request mang credential**.

## 6. Các thuộc tính cookie quyết định mức độ rủi ro

Khi browser giữ session cookie hoặc access-token cookie, cần xác định thuộc tính một cách có chủ đích.

| Thuộc tính | Chức năng | Khuyến nghị/thận trọng |
|---|---|---|
| **`Secure`** | Chỉ gửi cookie trên kết nối bảo mật (với các ngoại lệ localhost của browser) | Bắt buộc cho session/credential trên production HTTPS |
| **`HttpOnly`** | JavaScript phía trang không đọc được cookie qua API như `document.cookie` | Nên bật với session cookie và cookie chứa credential |
| **`SameSite=Strict`** | Hạn chế gửi cookie trên request cross-site | Chống nhiều CSRF hơn, nhưng có thể ảnh hưởng luồng điều hướng/đăng nhập |
| **`SameSite=Lax`** | Cho phép một số điều hướng top-level cross-site dùng phương thức an toàn | Thường hữu ích cho session cookie ở web app; **không phải chống CSRF tuyệt đối** |
| **`SameSite=None`** | Cho phép gửi cookie trong ngữ cảnh cross-site khi các điều kiện browser thỏa | Phải kèm `Secure`; cần phòng CSRF mạnh và xét third-party cookie blocking |
| **`Path`** | Giới hạn đường dẫn request nhận cookie | Không phải biên bảo mật đủ mạnh để cô lập nhiều ứng dụng trên cùng host |
| **`Domain`** | Có thể mở rộng cookie tới host con phù hợp | Tránh nếu không cần; host-only giảm bề mặt rủi ro |
| **`Max-Age` / `Expires`** | Điều khiển browser giữ cookie bao lâu | Tách biệt với thời hạn OAuth access token và hiệu lực phiên ở backend |
| **Tiền tố `__Host-`** | Browser hỗ trợ yêu cầu cookie `Secure`, `Path=/` và không có `Domain` | Hữu ích để cố định cookie vào đúng host |
| **Tiền tố `__Secure-`** | Browser hỗ trợ yêu cầu đặt cookie qua HTTPS với `Secure` | Không thay thế `HttpOnly`, `SameSite` hoặc phân quyền |

Ví dụ cookie phiên dạng host-only:

```http
Set-Cookie: __Host-session=sess_F6k7wB...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Tiền tố **`__Host-`** yêu cầu **không có `Domain`**, **`Path=/`** và **`Secure`** trên browser có hỗ trợ. Không viết:

```http
Set-Cookie: __Host-session=sess_F6k7wB...; Domain=example.com; Path=/; Secure; HttpOnly
```

vì việc đặt `Domain` không phù hợp với quy tắc tiền tố đó.

### `Path` có phải là cơ chế cô lập bảo mật?

Không nên dựa vào `Path=/app-a` để coi cookie an toàn tuyệt đối trước ứng dụng khác cùng host. Các route và script cùng origin có thể tương tác theo mô hình origin; riêng đường dẫn cookie **không phải một ranh giới bảo mật tương đương việc dùng host/origin và backend tách biệt**.

### `HttpOnly` có ngăn được XSS hoàn toàn?

Không. `HttpOnly` làm JavaScript khó đọc được giá trị cookie, nhưng mã độc chạy trong origin của ứng dụng **vẫn có thể gửi request cùng origin với cookie tự được browser đính kèm**, đọc các response mà origin cho phép, hoặc thay đổi giao diện để thực hiện hành động trái phép. Cần chống XSS bằng output encoding, CSP phù hợp, quản lý dependency, tránh DOM injection và các kiểm soát ứng dụng khác.

## 7. SameSite: hiểu đúng “site” và “origin”

Nhiều lỗi xuất phát từ việc coi **same-site** và **same-origin** là một.

| Địa chỉ | So với `https://app.example.com` | Hệ quả |
|---|---|---|
| `https://app.example.com/settings` | **Same-origin** và same-site | Cookie host-only của app có thể được gửi |
| `https://api.example.com` | **Cross-origin** nhưng thường **same-site** theo schemeful site | Cookie host-only của app **không tự được gửi tới api host** |
| `https://shop.other.example` | Cross-origin và cross-site | Chính sách SameSite áp dụng theo request |
| `http://app.example.com` | Khác scheme; với schemeful same-site thường được xét khác site | `Secure` ngăn gửi credential production qua HTTP |

**Origin** gồm scheme, hostname và port; **site** trong hành vi SameSite hiện đại thường dựa trên scheme và registrable domain. Bởi vậy:

- `app.example.com` và `api.example.com` có thể là **same-site nhưng khác origin**.
- Browser **không gửi cookie host-only của app tới API subdomain** chỉ vì chúng same-site.
- `SameSite=Strict`/`Lax` không chặn mọi request đến từ **một subdomain cùng site** nhưng khác origin.
- **CORS không phải tường chống CSRF hoàn chỉnh**: một số request có thể được gửi dù script không được đọc response, và request form điều hướng đơn giản có thể tạo side effect nếu server không kiểm soát.

### SameSite và OAuth callback

Luồng OAuth thường redirect browser từ `auth.example.com` hoặc domain của IdP về `app.example.com/oauth/callback`. Với `SameSite=Strict`, cookie phiên/giao dịch có thể **không được gửi trong lần điều hướng cross-site**, làm ứng dụng không tìm được giao dịch `state`/PKCE đang chờ.

Với `SameSite=Lax`, nhiều browser cho phép cookie trong điều hướng top-level **GET** cross-site phù hợp, nên có thể thuận lợi cho authorization code callback dùng GET. Nếu triển khai **`response_mode=form_post`** hoặc callback dùng POST cross-site, không được giả định Lax gửi cookie; cần thiết kế quản lý transaction an toàn theo browser và hợp đồng OIDC/OAuth thực tế.

Không được tắt `state`/PKCE validation để sửa một lỗi cookie trên callback. Đúng hơn, phải thiết kế **cookie giao dịch OAuth**, phương thức callback và SameSite theo yêu cầu bảo mật, rồi kiểm thử trên browser hỗ trợ.

## 8. CSRF: rủi ro lớn khi bearer token nằm trong cookie

**Cross-Site Request Forgery (CSRF)** xảy ra khi kẻ tấn công khiến browser của người dùng gửi một request **mang credential tự động** tới ứng dụng, mặc dù người dùng không chủ động yêu cầu hành động đó.

Nếu Bearer token được lưu trong cookie, browser có thể tự gửi token khi điều kiện cookie thỏa. Điều này tạo tính **ambient authority**: script/trang khác có thể cố kích hoạt request dựa trên cookie của người dùng.

### Ví dụ minh họa

Người dùng đã đăng nhập ứng dụng quản lý đơn hàng. Một trang tấn công cố khiến browser gửi request thay đổi địa chỉ giao hàng tới:

```text
POST https://app.example.com/api/orders/42/address
Cookie: __Host-access_token=opq_...   (browser tự thêm nếu chính sách cho phép)
```

Nếu server chỉ kiểm tra token có `active:true` mà không kiểm soát **nguồn khởi tạo và ý định request**, thao tác có thể được thực hiện trái ý người dùng.

**Lưu ý:** Thuộc tính `SameSite`, cách gửi form/request và cấu hình browser có thể chặn một số cuộc tấn công. Nhưng không nên dựa vào `SameSite` như cơ chế duy nhất, đặc biệt với request same-site từ subdomain không đáng tin hoặc khi ứng dụng cần `SameSite=None`.

### Các lớp chống CSRF nên phối hợp

| Cơ chế | Vai trò | Giới hạn |
|---|---|---|
| **Token chống CSRF gắn phiên** | Server cấp giá trị khó đoán, client gửi trong header/form của thao tác thay đổi trạng thái | Cần bảo vệ token, liên kết đúng session và chống injection |
| **Kiểm tra `Origin`** | Từ chối origin không nằm trong allowlist cho request nguy hiểm | Một số request/client thiếu Origin; cần chính sách fallback đáng tin |
| **Kiểm tra `Referer` khi phù hợp** | Bổ trợ khi thiếu Origin và chính sách cho phép | Có thể bị loại bởi privacy policy; không được dựa vào dữ liệu dễ giả mạo tại proxy |
| **Fetch Metadata headers** | Dùng `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest` để hạn chế request cross-site | Không thay thế kiểm tra token/CSRF trong mọi browser hoặc client |
| **`SameSite`** | Giảm việc browser tự gửi cookie ở một số ngữ cảnh cross-site | Same-site subdomain và các luồng callback là điểm cần lưu ý |
| **Không làm thay đổi dữ liệu bằng GET** | Giữ safe methods không có side effect | Cần kiểm tra tất cả route, kể cả link logout nhạy cảm |

**Hệ thống tốt thường kết hợp CSRF token gắn session với Origin/Fetch Metadata và SameSite phù hợp**, đặc biệt cho POST/PATCH/PUT/DELETE hoặc hành động xuất/chuyển dữ liệu nhạy cảm.

### Double-submit cookie có đủ không?

Một mẫu *double-submit cookie* đôi khi dùng cookie có thể đọc được và yêu cầu JavaScript gửi cùng token trong header. Tuy nhiên, mẫu **naive** không gắn token với phiên có thể bị ảnh hưởng bởi **cookie injection từ subdomain** hoặc cách định danh session sai. Nếu dùng, nên chọn biến thể có chữ ký và ràng buộc phiên thích hợp, cùng kiểm tra Origin. Đừng coi việc hai giá trị giống nhau là bằng chứng cuối cùng trong mọi threat model.

## 9. XSS: HttpOnly có ích nhưng không loại bỏ nguy cơ

Đặt access token trong `HttpOnly` cookie làm script phía trang không đọc được trực tiếp giá trị token. Tuy nhiên, một đoạn JavaScript độc hại được thực thi trong origin ứng dụng có thể:

- Gửi request cùng origin để API nhận cookie tự động.
- Kích hoạt thao tác ghi/xóa nếu không có bảo vệ bổ sung.
- Đọc và lấy cắp dữ liệu API mà trình duyệt được phép truy cập.
- Thay đổi giao diện, chèn form giả hoặc lừa người dùng thao tác.
- Tận dụng logic frontend có quyền gọi các endpoint nhạy cảm.

Vì vậy, khi so sánh:

| Nơi lưu | JavaScript đọc được raw token? | Browser tự gắn credential? | Nguy cơ chính |
|---|---|---|---|
| `localStorage` | **Có**, nếu script có quyền cùng origin | Không tự gắn vào Authorization header | XSS có thể lấy token để phát lại |
| Bộ nhớ JavaScript | **Có**, với XSS có khả năng thực thi trong ngữ cảnh liên quan | Không tự gắn vào header nếu ứng dụng không làm | XSS có thể lấy/điều khiển token, phát request |
| Cookie `HttpOnly` chứa raw access token | **Không qua `document.cookie`** | **Có**, theo cookie policy | CSRF, XSS request-forgery, browser/session theft |
| Cookie `HttpOnly` chứa session ID BFF | **Không qua `document.cookie`** | **Có** đến BFF | CSRF/session hijack, BFF phải bảo vệ token và quyền |

Không có phương án nào khiến một origin bị XSS trở nên đáng tin. **Ưu điểm của BFF là giảm việc raw OAuth token hiện diện ở browser**; nó vẫn phải chống XSS và CSRF ở tầng session/app.

## 10. Cookie scope: host-only, Domain và đường đi của token

Một cookie không tự được gửi đến mọi subdomain. Ví dụ app phát:

```http
Set-Cookie: __Host-session=sess_A8k...; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookie đó là **host-only** cho `app.example.com` vì không có `Domain`. Browser không tự gửi nó tới `api.example.com`, kể cả khi cả hai cùng thuộc `example.com`.

Nếu thay bằng:

```http
Set-Cookie: session=sess_A8k...; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

cookie có thể được gửi tới nhiều subdomain phù hợp; điều này **mở rộng bề mặt rò rỉ**, đặc biệt nếu một subdomain có ứng dụng cũ, một bên thứ ba hoặc bị takeover.

**Không khắc phục lỗi “API không thấy cookie” bằng cách thêm `Domain=.example.com` một cách vội vàng.** Hãy xem lại mô hình: với BFF, browser gọi `app.example.com/api/...` bằng cookie host-only, rồi BFF gửi Bearer header tới `api.example.com` qua back-channel.

### Khi cần nhiều ứng dụng cùng domain

Nếu nhiều ứng dụng cùng host, nên kiểm soát:

- Route và session namespace của từng ứng dụng.
- Không dùng cùng cookie name cho những phiên có khác trust policy.
- Cookie prefix, path, expiration và host/domain đúng.
- Cách logout và invalidation đồng bộ.
- Khả năng một ứng dụng cùng origin ảnh hưởng ứng dụng khác; nên tách origin khi cần biên bảo mật mạnh.
- Proxy/gateway không tự thêm `Cookie` hoặc `Authorization` từ client sang backend khác miền tin cậy.

## 11. CORS và việc gửi cookie bằng fetch

Với request **cross-origin** từ frontend đến một API hỗ trợ cookie, mã browser có thể cần đặt `credentials: "include"`:

```javascript
fetch("https://api.example.com/orders/42", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});
```

Để frontend **đọc response** cross-origin có credentials, server cần cấu hình CORS phù hợp, chẳng hạn:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Với response có credentials, **không dùng `Access-Control-Allow-Origin: *`** để cho mọi origin đọc dữ liệu. Khi cho phép nhiều origin, cần allowlist chính xác, validate Origin và trả đúng header theo từng request. CORS preflight, methods và allowed headers cũng phải được xử lý phù hợp.

**Ba điểm không được nhầm:**

1. `credentials: "include"` không vượt qua `SameSite`, `Secure`, host/domain, path hoặc chính sách chặn third-party cookies của browser.
2. CORS kiểm soát việc **script đọc response**; nó **không thay thế bảo vệ CSRF** cho hành động thay đổi trạng thái.
3. `Set-Cookie` là response header được browser xử lý theo chính sách; JavaScript frontend **không được đọc nó như một header thông thường** chỉ vì CORS cho phép.

### Cross-site cookie trong trình duyệt hiện đại

Khi frontend và API ở **khác site**, cookie thường cần `SameSite=None; Secure` nếu kiến trúc đòi hỏi truyền cross-site. Tuy nhiên, browser có thể **chặn hoặc phân vùng third-party cookies** theo chính sách, làm mô hình này không đáng tin trên mọi môi trường.

Nếu có thể, ưu tiên **same-origin BFF** cho luồng browser ↔ ứng dụng. Không thiết kế bảo mật dựa trên giả định mọi browser luôn chấp nhận cookie third-party.

## 12. BFF xử lý request từ cookie tới Resource Server thế nào?

Một BFF nên triển khai **hai tầng tách biệt**:

- **Tầng browser–BFF:** Cookie phiên, kiểm tra CSRF, quản lý đăng nhập, bảo vệ session.
- **Tầng BFF–Resource Server:** HTTP back-channel có `Authorization: Bearer ...`, xác minh opaque token theo AS/introspection tại RS.

Ví dụ request:

```http
GET /api/orders/42 HTTP/1.1
Host: app.example.com
Cookie: __Host-session=sess_A8k...
```

BFF tra cứu session:

```text
session = session_store.get(HMAC(session_cookie_value))

if session is absent or expired or revoked:
    return HTTP_401

if request changes state:
    enforce_csrf_origin_and_session_bound_token(request, session)

access_token = secure_token_store.get(session.access_token_ref)

if access_token missing or expired:
    access_token = obtain_new_token_by_valid_grant_if_allowed(session)

if access_token not available:
    return appropriate_auth_or_service_error

response = backend_http.get(
    url = configured_orders_api_url,
    headers = {
        "Authorization": "Bearer " + access_token
    }
)

return sanitized_response_to_browser(response)
```

Đây là **pseudocode**; triển khai thật phải bảo vệ session store, phân biệt token refresh thất bại với AS outage, bảo vệ HTTP client khỏi SSRF, giữ audience đúng API, áp timeout/retry và chặn rò token qua log.

**Không copy toàn bộ Cookie header từ browser sang Orders API.** API không cần session ID của BFF. Chỉ truyền các dữ liệu và credential mà backend API có hợp đồng rõ ràng.

### Một quyết định dễ sai: dùng cookie session như Bearer token

Sai:

```text
Authorization: Bearer sess_A8k...
```

Nếu Orders API đang chờ **OAuth access token**, nó không thể tự coi session ID của BFF là token do AS phát hành. BFF cần dùng OAuth access token thực sự đã được cấp cho Orders API.

## 13. Opaque token và introspection: cookie không thay bước xác minh

Resource Server không thể suy ra `scope`, `aud`, `sub`, `exp` hoặc trạng thái thu hồi đáng tin cậy chỉ từ chuỗi opaque token.

Khi nhận Bearer header do BFF gửi, RS có thể gọi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-orders-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_R8f4Lz...&token_type_hint=access_token
```

Response ví dụ:

```json
{
  "active": true,
  "client_id": "orders-web-backend",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

**RFC 7662** định nghĩa `active` là trường trạng thái quan trọng cốt lõi; các metadata khác là tùy chọn theo AS và quyền của caller. Nếu RS yêu cầu một trường để quyết định cấp quyền mà AS không trả hoặc không có bằng chứng tương đương, **không tự suy giá trị cho phép**.

### RS kiểm tra nhiều hơn `active`

| Kiểm tra | Câu hỏi | Bên chịu trách nhiệm |
|---|---|---|
| **Token state** | AS xác nhận token đang hoạt động không? | RS + AS/introspection |
| **Issuer/tenant** | Kết quả thuộc đúng miền tin cậy được RS phép chấp nhận không? | RS |
| **Audience** | Token được cấp cho **Orders API** chứ không phải Billing API? | RS |
| **Scope** | Endpoint `GET /orders/42` cần `orders:read` và token có scope này? | RS |
| **Thời hạn** | Token chưa hết hạn/không vượt ràng buộc thời gian? | RS theo hợp đồng AS |
| **Quyền dữ liệu** | `user-123` có được xem **order 42** trong tenant hiện tại? | RS/authorization service |
| **Binding bên gửi** (nếu có) | Chứng minh sở hữu khóa/chứng chỉ có phù hợp token? | RS theo mTLS/DPoP profile |

**Token trong cookie ở browser không tự có audience của cookie host.** Cookie domain/path chỉ quy định request browser gửi cookie ở đâu, còn **`aud`** do AS cấp chỉ ra RS nào được phép chấp nhận access token.

### Session có thể còn nhưng token đã hết hạn

Một session BFF sống 30 phút không có nghĩa access token sống 30 phút. Nếu AS cấp access token 10 phút, BFF phải làm mới token theo cơ chế hợp lệ khi cần và xử lý trường hợp không thể làm mới. RS vẫn kiểm tra hiệu lực token mới.

## 14. Access token và refresh token có nên đặt chung cookie?

**Không nên mặc định đưa cả access token và refresh token vào browser cookie.** Refresh token thường cho phép xin access token mới và có vòng đời dài hơn, nên hậu quả rò rỉ có thể lớn.

Trong BFF:

- **Session ID** nằm trong cookie `HttpOnly` của browser.
- **Access token** nằm server-side, gắn với phiên, scope và audience thích hợp.
- **Refresh token** nếu được cấp nằm server-side với bảo vệ nghiêm ngặt, hạn chế truy cập, rotation/replay detection và quy tắc thu hồi theo AS.
- Browser không cần nhìn thấy hai token để gọi route BFF.

### Ví dụ vòng đời

```text
09:00  AS phát access token T1 (expires 09:10)
09:00  BFF tạo session S (expires 09:30), đặt cookie S
09:08  Browser dùng cookie S; BFF gọi API bằng T1
09:11  T1 hết hạn
09:11  BFF sử dụng refresh token hợp lệ (nếu có) -> T2
09:11  BFF gọi API bằng T2; cookie S có thể giữ nguyên
09:20  Người dùng logout -> BFF vô hiệu session S
09:20  BFF cân nhắc yêu cầu AS revoke token/grant theo policy
```

**Đổi access token không bắt buộc đổi session ID mỗi lần.** Tuy nhiên, hệ thống cần chống **session fixation**, rotate session ID khi đăng nhập/nâng quyền theo chính sách và xử lý token refresh đồng thời an toàn.

### Nếu refresh token bị thu hồi

BFF phải ngừng làm mới token với refresh token đó. Access token đã phát hành có bị vô hiệu ngay không **phụ thuộc chính sách AS**, không mặc định từ cookie logout hoặc việc thu hồi refresh token.

### Nếu lựa chọn lưu OAuth token trong cookie trực tiếp

Cần thiết kế rõ **thời hạn access cookie**, lưu/refresh token an toàn và chính sách xóa khi hết hạn. Một cookie `HttpOnly` chứa refresh token vẫn là bearer credential nhạy cảm có thể bị browser tự gửi tới host/path được chọn, tạo rủi ro CSRF tại endpoint refresh nếu không có phòng vệ phù hợp.

## 15. Cookie expiry khác token expiry và session expiry

Có ít nhất ba đồng hồ cần phân biệt:

| Mốc thời gian | Nơi quản lý | Hệ quả khi hết |
|---|---|---|
| **Cookie `Max-Age`/`Expires`** | Browser | Browser có thể ngừng gửi cookie |
| **Phiên ứng dụng ở BFF** | BFF/session store | BFF từ chối session dù browser vẫn giữ cookie |
| **OAuth access token `exp`/`expires_in`** | AS và RS | RS từ chối token đã hết hạn |
| **Refresh token expiry** | AS | BFF không thể dùng token đó làm mới access token |
| **Introspection cache TTL** | RS/cache | RS phải xác minh lại token khi hết TTL; không tự kéo dài kết quả |

**Không được dùng thời hạn cookie làm bằng chứng về hiệu lực OAuth access token.** Browser có thể vẫn gửi cookie sau khi token phía AS đã bị thu hồi. Ngược lại, cookie hết hạn không có nghĩa AS tự thu hồi mọi access token đã cấp.

### Ví dụ cấu hình thời hạn

```http
Set-Cookie: __Host-session=sess_A8k...; Secure; HttpOnly; Path=/; SameSite=Lax; Max-Age=1800
```

Cookie trên có thời hạn lưu ở browser tối đa khoảng 30 phút theo cấu hình. Nếu BFF giới hạn phiên chỉ 20 phút hoặc vô hiệu lúc logout, **server phải chặn ngay** thay vì dựa hoàn toàn vào việc browser xóa cookie.

**Đừng lưu timestamp token tại browser rồi tin giá trị đó để quyết định quyền.** AS và RS là nơi xác định hiệu lực access token; BFF cần quản lý refresh/session theo cơ chế tin cậy.

## 16. Logout, thu hồi và cache introspection

Với opaque token, AS có thể đánh dấu token bị thu hồi. RS chỉ nhận biết ở lần introspection sau hoặc qua cơ chế invalidation thích hợp. **Cookie bị xóa tại browser không tự buộc RS ngừng chấp nhận access token đã bị đánh cắp.**

Một logout an toàn theo BFF thường gồm:

1. Xác định session hiện tại theo cookie đã được bảo vệ.
2. **Vô hiệu hóa session tại server**, xóa reference tới token theo chính sách.
3. Xóa cookie tại browser với tên/`Path`/`Domain` phù hợp:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

4. Xem xét gọi **revocation endpoint** (RFC 7009) cho refresh/access token hoặc grant theo chính sách.
5. Cắt truy cập từ các phiên khác khi nghiệp vụ yêu cầu “logout all devices”.
6. Kiểm tra độ trễ token được RS chấp nhận sau thu hồi do cache introspection và độ trễ đồng bộ AS.

### Ví dụ độ trễ thu hồi

```text
10:00:00  RS introspect T -> active:true, cache 30 giây
10:00:08  BFF logout, AS thu hồi T
10:00:15  BFF từ chối session cookie cũ ngay
10:00:20  Một bản sao T bị đánh cắp có thể vẫn được RS nhận qua cache
10:00:30  Cache introspection hết TTL
10:00:31  RS introspect -> active:false
```

Có thể xuất hiện **hai ranh giới chặn khác nhau**:

- BFF từ chối session S ngay sau khi session store ghi trạng thái revoke.
- RS có thể tiếp tục nhận access token T bị đánh cắp trong cửa sổ cache còn hạn.

Nếu nghiệp vụ cam kết “logout chặn mọi API trong N giây”, phải đo cả hai đường và bổ sung cơ chế thu hồi/invalidation đáp ứng SLO.

## 17. Cache introspection và tính sẵn sàng khi AS gặp lỗi

Việc token nằm trong cookie không làm giảm nhu cầu xác minh token opaque tại RS. Nếu BFF gửi token không rỗng tới RS, RS có thể dùng cache introspection còn hạn hoặc gọi AS.

```mermaid
flowchart TD
    A["Browser gửi session cookie đến BFF"] --> B{"BFF xác minh phiên hợp lệ?"}
    B -- Không --> X["401; không gọi API"]
    B -- Có --> C["BFF lấy access token đúng audience"]
    C --> D["Gửi Authorization Bearer đến RS"]
    D --> E{"RS có cache introspection còn hạn?"}
    E -- Có --> F["Dùng metadata đã xác minh"]
    E -- Không --> G["Gọi AS introspection"]
    G --> H{"AS trả trạng thái gì?"}
    H -- "active:true" --> F
    H -- "active:false" --> Y["Từ chối token"]
    H -- "timeout/5xx/schema error" --> Z["Không có kết luận mới; fail closed"]
    F --> I{"aud, scope, exp, tenant và ACL đúng?"}
    I -- Có --> J["Cho phép dữ liệu"]
    I -- Không --> K["Từ chối"]
```

### Phân biệt kết quả xác minh

| Kết quả | Ý nghĩa | Cách xử lý phù hợp |
|---|---|---|
| `active:true` hợp lệ, metadata đủ | Token đang hoạt động theo AS ở thời điểm xác minh | RS kiểm tra aud/scope/ACL |
| `active:false` | AS không xác nhận token hoạt động trong ngữ cảnh | RS từ chối token |
| AS timeout/HTTP 5xx, cache miss | **Không biết trạng thái token** | RS fail closed, có thể trả 503 |
| AS trả 401 do credential introspection của RS sai | RS không được xác thực với AS | Không cấp quyền; sửa cấu hình RS |
| Cache dương còn hạn | Có metadata đã xác minh trước đó được phép sử dụng | Có thể dùng tới TTL được phép, không vượt `exp` |
| Cache dương hết hạn | Không có bằng chứng còn hạn | Không tự kéo dài cache khi AS lỗi |

**Timeout AS không phải bằng chứng “cookie hết hạn” hay “access token invalid”.** Cần tách lỗi xác minh và lỗi phiên để tránh buộc người dùng đăng nhập lại trong lúc AS đang gặp sự cố.

### Nguyên tắc cache

- Không đưa raw access token hoặc cookie vào cache key dạng dễ đọc trong log/metrics; cân nhắc fingerprint/HMAC.
- Tách ngữ cảnh AS/issuer, tenant, RS/caller và audience khi kết quả introspection phụ thuộc chúng.
- Giới hạn TTL dương và không dùng metadata qua `exp` đáng tin cậy.
- Không cache 5xx/timeout như `active:false`.
- Không cache quyền trên bản ghi nghiệp vụ cùng một lifetime mặc định với trạng thái token.
- Tôn trọng HTTP caching directives và hợp đồng AS–RS.
- Với endpoint nhạy cảm, cân nhắc TTL thấp/invalidation đáng tin cậy để đáp ứng yêu cầu thu hồi.

## 18. Một số lỗi triển khai cookie có thể gây bypass

### Lỗi 1 — Chỉ cần cookie tồn tại là cho phép

```text
if request.cookies["access_token"] != null:
    allow()
```

Sai vì một cookie có thể rỗng, bị sửa, hết hạn, bị thu hồi hoặc dành cho audience khác. Nếu cookie chứa OAuth access token, nó vẫn phải được xác minh bởi RS.

### Lỗi 2 — Dùng cùng một logic cho cookie và Bearer mà không xác định ưu tiên

```text
token = request.headers.Authorization || request.cookies.access_token
```

Nếu cả hai cùng tồn tại nhưng khác nhau, mã có thể bị **confused deputy** hoặc “credential shadowing”: downstream tưởng đang sử dụng danh tính từ cookie còn gateway lại tin header do client tự cung cấp.

Cần xác định **chính sách duy nhất cho từng route**, hoặc từ chối request có nhiều nguồn credential khi có nguy cơ mơ hồ. Không bao giờ ghi đè `Authorization` từ nguồn không tin cậy mà không kiểm tra.

### Lỗi 3 — Cookie host-only của app được kỳ vọng gửi tới API subdomain

```text
Browser -> https://api.example.com/orders
Cookie __Host-session được set bởi app.example.com
```

Browser không gửi host-only cookie đó tới `api.example.com`. Sửa bằng việc mở rộng `Domain` có thể làm tăng bề mặt rò. Với BFF, browser nên gọi app-origin; BFF gọi API bằng Bearer header.

### Lỗi 4 — Dùng SameSite=Lax làm biện pháp CSRF duy nhất

SameSite=Lax giảm một số cross-site requests nhưng không thay CSRF token, Origin check hoặc kiểm soát safe methods. Một subdomain cùng site hoặc route GET gây side effect có thể làm cơ chế này thất bại.

### Lỗi 5 — Dùng wildcard CORS với credentials

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Cấu hình này không hợp lệ cho credentialed CORS response mà script được phép đọc. Cần phản hồi với origin được phép **cụ thể**, kiểm tra Origin đúng và không dùng CORS như biện pháp chống CSRF duy nhất.

### Lỗi 6 — Cookie hết hạn là tự động revoke token

```text
clear_cookie("__Host-session")
assume_all_access_tokens_revoked()
```

Sai: cần vô hiệu server-side session và, nếu yêu cầu, gửi lệnh revocation tới AS. Token đã bị đánh cắp vẫn có thể được sử dụng nếu còn hiệu lực.

### Lỗi 7 — Đặt refresh token dài hạn trong cookie dùng chung toàn domain

Cookie có `Domain=example.com` có thể được gửi tới nhiều subdomain; nếu chứa refresh token, hệ quả rò rỉ rất lớn. Ưu tiên giữ refresh token phía backend và thu hẹp quyền cookie, host và session.

## 19. Một triển khai BFF tham khảo

Thiết kế sau nhấn mạnh các ranh giới bảo mật, không khóa vào framework.

### 19.1. Đăng nhập và tạo session

```text
oauth_callback(request):
    transaction = get_authorization_transaction(request)
    require_valid_state_and_expected_issuer(transaction, request)
    require_valid_redirect_context(transaction, request)

    tokens = exchange_code_with_pkce_and_client_auth(
        code=request.query.code,
        code_verifier=transaction.code_verifier
    )

    if tokens not granted or tokens lack_required_resource_scope:
        return login_error

    session_id = cryptographically_secure_random_secret()
    session_store.save(
        hash_or_hmac(session_id),
        tokens_protected_server_side,
        user_and_grant_context,
        session_expiry,
        revoked=false
    )

    set_cookie(
        name="__Host-session",
        value=session_id,
        secure=true,
        http_only=true,
        same_site="Lax",
        path="/",
        no_domain=true,
        max_age=policy_session_max_age
    )

    return redirect_to_app_without_code_in_url
```

Khi đổi authorization code, BFF phải kiểm tra PKCE, `state`, redirect URI/issuer, client authentication và mã code một lần dùng theo giao thức. Nếu callback cross-site cần cookie giao dịch, hãy kiểm tra SameSite thực tế; không vô hiệu hóa transaction binding cho tiện.

### 19.2. Middleware cookie session và chống CSRF

```text
require_bff_session(request):
    cookie_values = parse_exact_cookie_name(request, "__Host-session")

    if number_of_values != 1:
        return HTTP_401

    session = session_store.lookup_hmac(cookie_values[0])

    if session missing or expired or revoked:
        return HTTP_401

    if request.method in ["POST", "PUT", "PATCH", "DELETE"]:
        validate_allowed_origin(request)
        validate_session_bound_csrf_token(request, session)
        validate_fetch_metadata_when_available(request)

    return session
```

Đây là pseudocode; các cơ chế kiểm soát CSRF phải tương thích với client, route, CORS và chính sách request thực tế. Chặn side effect **trước khi** gọi handler nghiệp vụ.

### 19.3. Chuyển request đến API

```text
orders_proxy(request):
    session = require_bff_session(request)

    token = get_or_refresh_server_side_access_token(
        session, expected_resource="https://api.example.com/orders"
    )

    if token unavailable:
        return appropriate_authentication_or_service_error

    api_response = http_client.send(
        destination=CONFIGURED_ORDERS_API,
        method=request.method,
        path=safe_mapped_path(request),
        headers={"Authorization": "Bearer " + token}
    )

    return safe_response_mapping(api_response)
```

Không chuyển `Cookie`, CSRF token, session ID hoặc client secret vào back-channel nếu RS không có nhu cầu. API URL phải được cấu hình tin cậy, không lấy nguyên `destination` từ user input; tránh SSRF và rò bearer token.

### 19.4. Resource Server

```text
orders_api(request):
    token = require_valid_bearer_header(request)
    result = trusted_introspection_or_valid_cache(token)

    if verification_unavailable:
        return HTTP_503

    if result.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    require_expected_issuer_and_tenant(result)
    require_audience(result, "https://api.example.com/orders")
    require_scope(result, "orders:read")
    require_token_time_constraints(result)

    if not acl_allows(result.principal, request.order_id):
        return HTTP_403_OR_404_BY_POLICY

    return order_data
```

Như vậy browser cookie và OAuth opaque token được kiểm tra ở **hai lớp có nhiệm vụ riêng**. BFF session hợp lệ không thay RS authorization.

## 20. Cookie bảo mật hơn JWT hay opaque token?

**Cookie là cơ chế lưu/truyền, không phải định dạng access token.** Một cookie có thể chứa:

- Opaque OAuth access token.
- JWT OAuth access token.
- Session ID opaque của ứng dụng.
- Một giá trị được ký/mã hóa do ứng dụng tự thiết kế.

**Opaque** và **JWT** trả lời câu hỏi token được biểu diễn/xác minh thế nào; **cookie** trả lời browser giữ và gửi credential ra sao.

| Tiêu chí | Opaque token trong cookie | JWT access token trong cookie | Session cookie + BFF |
|---|---|---|---|
| Browser chứa raw OAuth token | Có | Có | **Không**, chỉ session ID |
| JS có thể đọc cookie `HttpOnly`? | Không qua `document.cookie` | Không qua `document.cookie` | Không qua `document.cookie` |
| Browser tự gửi cookie | Có | Có | Có, tới BFF |
| Bảo vệ CSRF | Cần | Cần | Cần |
| Xác minh token | AS/introspection hoặc cơ chế phù hợp | Chữ ký/claims, có thể thêm trạng thái | BFF bảo vệ session; RS xác minh access token do BFF gửi |
| Thu hồi sớm | Phụ thuộc AS/cache/introspection | Cần cơ chế thu hồi nếu yêu cầu trước `exp` | Session revoke có thể chặn browser–BFF nhanh; token AS vẫn có vòng đời riêng |
| Client có thể dùng token cho API khác nếu bị lộ | Có nếu bearer token còn hợp lệ và audience phù hợp | Có nếu bearer token còn hợp lệ và audience phù hợp | Browser không trực tiếp sở hữu raw OAuth token, nhưng session bị chiếm vẫn nguy hiểm |
| Quản lý refresh token | Nếu giữ ở browser, rất nhạy cảm | Tương tự | Có thể giữ server-side |

**Ký JWT không mã hóa payload.** Nếu JWT nằm trong cookie `HttpOnly`, JavaScript ở trang không đọc được cookie qua API cookie, nhưng khi giá trị token bị lấy từ kênh khác, payload của JWT ký thông thường có thể đọc được. Opaque handle giảm thông tin có thể đọc trực tiếp từ token, song **không ngăn việc phát lại token bị đánh cắp**.

## 21. Kiểm thử end-to-end: cookie và access token

Hệ thống cần kiểm thử **trên trình duyệt thực tế qua gateway**, bởi cookie, CORS, SameSite và redirect có thể khác với unit test gọi trực tiếp handler.

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | Không có session cookie ở route BFF bảo vệ | BFF trả 401, không gọi RS |
| 2 | Session cookie rỗng/sai định dạng | BFF từ chối |
| 3 | Session ID không tồn tại trong store | BFF từ chối; không tạo phiên ẩn danh cho route bảo vệ |
| 4 | Session đã revoke dù browser vẫn giữ cookie | BFF từ chối |
| 5 | Session hết hạn trước cookie Max-Age | BFF từ chối |
| 6 | `__Host-session` có `Domain` | Browser có hỗ trợ prefix không chấp nhận cookie sai quy tắc |
| 7 | Cookie `Secure` qua HTTP trên production | Không truyền credential qua HTTP |
| 8 | Browser cố đọc `HttpOnly` cookie bằng `document.cookie` | Không đọc được giá trị |
| 9 | Script độc hại chạy cùng origin | Vẫn đánh giá XSS request-forgery; không coi HttpOnly chống hết nguy cơ |
| 10 | POST thay đổi dữ liệu không có CSRF token | BFF từ chối trước side effect |
| 11 | POST có CSRF token không gắn phiên | Từ chối |
| 12 | Request có `Origin` ngoài allowlist | Từ chối theo chính sách CSRF/origin |
| 13 | Same-site subdomain không được tin cậy cố gửi request | Không vượt chính sách CSRF chỉ nhờ SameSite |
| 14 | GET gây thay đổi trạng thái bị request từ trang khác | Route phải sửa để safe GET không tạo side effect |
| 15 | OAuth callback GET cross-site với `SameSite=Lax` | Giao dịch state/PKCE được khôi phục đúng theo kiến trúc |
| 16 | OAuth callback POST cross-site với cookie Lax | Không giả định cookie được gửi; thiết kế riêng và kiểm thử |
| 17 | Cookie host-only của app gửi tới API subdomain | Browser không tự gửi cookie app sang api host |
| 18 | CORS dùng wildcard với credentials | Không cho script đọc response credentialed; sửa cấu hình |
| 19 | CORS allowlist đúng nhưng không có CSRF defense | Test phải xác định nguy cơ hành động cross-site vẫn tồn tại |
| 20 | Third-party cookie bị browser chặn | Ứng dụng xử lý thất bại đăng nhập/session đúng cách |
| 21 | BFF chuyển tiếp request tới RS | Có Bearer header; không chuyển session cookie không cần thiết |
| 22 | BFF cố dùng session ID như OAuth Bearer token | RS không chấp nhận |
| 23 | Opaque token `active:false` | RS từ chối |
| 24 | Token active nhưng audience sai | RS từ chối |
| 25 | Token active nhưng thiếu scope | RS từ chối |
| 26 | Token active/scope đúng nhưng người dùng khác tenant | RS từ chối theo ACL |
| 27 | AS introspection timeout, cache miss | RS fail closed, không cấp quyền |
| 28 | AS timeout, cache còn hạn | Dùng theo policy và vẫn kiểm tra aud/scope/ACL |
| 29 | Token bị thu hồi, RS còn cache dương | Đo cửa sổ chấp nhận trạng thái cũ |
| 30 | Access token hết hạn trước BFF session | BFF chỉ refresh theo grant hợp lệ hoặc từ chối |
| 31 | Refresh token bị thu hồi | BFF không tự phát token mới |
| 32 | Logout xóa cookie nhưng chưa revoke server session | Test phát hiện session fixation/replay và yêu cầu session invalidation |
| 33 | Logout server-side xong, cookie cũ bị phát lại | BFF từ chối |
| 34 | Bearer token/cookie xuất hiện trong access log | Hệ thống redaction/telemetry phải chặn |
| 35 | Header Bearer và cookie credential cùng tồn tại sai route | Từ chối ambiguity/áp dụng chính sách nguồn credential rõ |
| 36 | Gửi token trong query parameter | Chặn hoặc loại bỏ theo chính sách, không rò log |
| 37 | Session renewal/nâng quyền | Rotate session ID theo policy, không chấp nhận ID cũ sau rotation |
| 38 | BFF gọi API với bearer token nhưng sai AS issuer | RS không tin token ngoài miền phát hành được phép |

**Điểm quan trọng trong test bảo mật:** Khi một request bị từ chối, cần xác minh **không có side effect**: không thay đổi đơn hàng, không trả dữ liệu nhạy cảm, không tạo token mới trái phép và không ghi credential vào logs.

### Test mẫu cho CSRF

```text
Given:
  Browser has valid __Host-session cookie for app.example.com
  User owns order 42
  POST /api/orders/42/confirm requires a session-bound CSRF token

When:
  An untrusted origin triggers a POST without a valid CSRF token

Then:
  BFF rejects the request before business processing
  No call to Orders API is made
  Order 42 remains unchanged
  No raw cookie, session ID or OAuth access token is logged
```

## 22. Sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Đặt bearer token trong cookie là theo chuẩn RFC 6750.” | RFC 6750 chuẩn hóa Bearer header và những phương thức khác có giới hạn; cookie cần hợp đồng ứng dụng riêng |
| “Cookie tự chuyển thành header `Authorization`.” | Browser gửi `Cookie`; backend/gateway phải chuyển có chủ đích nếu thiết kế yêu cầu |
| “`HttpOnly` chống cả CSRF và XSS.” | HttpOnly giảm việc JS đọc cookie, nhưng không chặn request tự kèm cookie hay mọi hậu quả XSS |
| “`SameSite=Lax` chặn mọi CSRF.” | SameSite có giới hạn, nhất là same-site subdomain, callback và một số request |
| “CORS allowlist đã thay CSRF token.” | CORS kiểm soát đọc response bằng JS, không đủ chống request giả mạo |
| “Cookie app host-only sẽ tự gửi đến api subdomain.” | Host-only cookie chỉ gửi đến đúng host |
| “Thêm `Domain=example.com` luôn tốt hơn.” | Mở rộng bề mặt cookie tới nhiều subdomain, tăng nguy cơ rò |
| “Cookie hết hạn nghĩa là access token đã revoke.” | Cookie expiry, AS token expiry và revocation là ba trạng thái khác nhau |
| “Logout chỉ cần xóa cookie phía client.” | Cần vô hiệu server-side session; xem xét revoke access/refresh token theo policy |
| “Session ID trong cookie chính là OAuth access token.” | Session credential của BFF khác access token do AS phát hành |
| “RS thấy `active:true` thì không cần kiểm tra gì nữa.” | Vẫn kiểm tra issuer/tenant, aud, scope, exp và ACL |
| “Access token opaque không đọc được nên không thể bị replay.” | Bearer token bị đánh cắp có thể bị phát lại khi còn hiệu lực |
| “BFF giữ token là không cần bảo vệ XSS.” | XSS vẫn có thể gửi request với session cookie và đọc dữ liệu trong origin |
| “AS timeout chứng minh token invalid.” | Timeout là lỗi xác minh; không cấp quyền khi thiếu bằng chứng, nhưng không gán nhầm trạng thái |
| “JWT trong HttpOnly cookie luôn an toàn hơn opaque.” | Cookie và định dạng token giải quyết các chiều bảo mật khác nhau |

## 23. Checklist triển khai token/cookie an toàn

- [ ] Chọn rõ **BFF session cookie** hay **raw OAuth access token cookie**; không để hành vi phát sinh ngẫu nhiên từ framework.
- [ ] Ưu tiên BFF giữ access/refresh token phía server khi kiến trúc ứng dụng web cho phép.
- [ ] Cookie phiên dùng ID ngẫu nhiên có entropy đủ cao, khó đoán; BFF có session store đáng tin cậy.
- [ ] Bật `Secure`, `HttpOnly`, chọn `SameSite` phù hợp; cân nhắc `__Host-` và host-only cookie.
- [ ] Không đặt `Domain` rộng khi không có nhu cầu; không coi `Path` là ranh giới an toàn mạnh.
- [ ] Kiểm thử SameSite với OAuth callback, đặc biệt GET so với `form_post`.
- [ ] Áp dụng CSRF protection cho thao tác thay đổi trạng thái: token gắn phiên, Origin/Fetch Metadata và policy hợp lý.
- [ ] Chống XSS bằng output encoding, CSP phù hợp và quản lý nội dung động; không coi HttpOnly là đủ.
- [ ] CORS credentialed response chỉ cho origin được phép, không dùng wildcard và không nhầm với chống CSRF.
- [ ] Kiểm thử khả năng browser chặn third-party cookie nếu kiến trúc dùng cross-site cookies.
- [ ] Backend/Gateway phân biệt cookie credential, session ID và Bearer header; từ chối nguồn credential mơ hồ.
- [ ] BFF không chuyển nguyên cookie, session ID, CSRF token hoặc client secret tới RS nếu không cần thiết.
- [ ] BFF chỉ gửi Bearer token tới endpoint API đã cấu hình tin cậy, đúng audience/resource.
- [ ] RS thực hiện introspection opaque token và kiểm tra `active`, issuer, audience, scope, thời hạn và ACL/tenant.
- [ ] Phân biệt session expiry, cookie Max-Age, token expiry và refresh token lifetime.
- [ ] Refresh token được giữ/bảo vệ phù hợp; không tự đưa refresh token dài hạn vào cookie toàn domain.
- [ ] Logout vô hiệu hóa phiên ở server và xóa cookie đúng thuộc tính; đánh giá revocation token ở AS.
- [ ] Cache introspection có TTL giới hạn, không vượt `exp` và không cache lỗi AS thành token inactive.
- [ ] AS/introspection lỗi và không có cache còn hạn phải fail closed; phân loại lỗi phụ thuộc đúng.
- [ ] Cookie và bearer token không xuất hiện trong log, URL, trace hoặc metric label.
- [ ] Có kiểm thử side effect, XSS/CSRF, cookie injection, cross-subdomain, 401/403/503, logout/replay và thu hồi.
- [ ] Có metric về session invalidation, CSRF rejection, token refresh, introspection cache và độ trễ thu hồi.

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Browser gửi cookie `__Host-access_token=opq_...` tới ứng dụng. Resource Server theo RFC 6750 có tự nhận diện đây là Bearer header không?

**Đáp án:** Không. Cookie được gửi trong header `Cookie`, còn Bearer thông thường nằm trong `Authorization`. Muốn hỗ trợ token từ cookie phải thiết kế backend/gateway trích xuất và xác minh đúng cách.

**Câu 2.** Vì sao BFF session cookie khác việc đưa raw OAuth access token vào cookie?

**Đáp án:** Trong BFF, browser chỉ có session ID. Access/refresh token nằm server-side; BFF gắn Bearer header đến RS. Với cookie chứa raw token, chính browser giữ credential OAuth và tự gửi đến các request phù hợp, làm thay đổi rủi ro rò token và CSRF.

**Câu 3.** Cookie đã có `Secure; HttpOnly; SameSite=Lax`. Có thể bỏ kiểm tra CSRF cho mọi POST không?

**Đáp án:** Không. SameSite và HttpOnly có giới hạn; same-site subdomain, XSS và các luồng đặc biệt vẫn nguy hiểm. Nên dùng CSRF token gắn session và kiểm tra Origin/Fetch Metadata theo hợp đồng.

**Câu 4.** Cookie `__Host-session` được set bởi `app.example.com` có tự gửi đến `api.example.com` không?

**Đáp án:** Không. Cookie `__Host-` là host-only. Với BFF, browser gọi app-origin, rồi BFF gửi access token tới API qua back-channel.

**Câu 5.** User logout, BFF vô hiệu session ngay nhưng AS chưa thu hồi access token T. Nếu T đã bị lấy cắp, có thể dùng tiếp không?

**Đáp án:** Có thể nếu T còn hiệu lực và không có sender constraint/biện pháp khác chặn. Session logout không tự bảo đảm mọi token đã phát hành bị thu hồi; cần policy AS và đo cache RS.

**Câu 6.** BFF session sống 30 phút, access token sống 10 phút. Sau phút thứ 11, RS có cần chấp nhận token cũ vì cookie vẫn hợp lệ không?

**Đáp án:** Không. RS phải từ chối token hết hạn. BFF chỉ có thể dùng access token mới được cấp qua refresh/grant hợp lệ hoặc xử lý lỗi.

**Câu 7.** HTTP response có `Access-Control-Allow-Origin: *` và `Access-Control-Allow-Credentials: true`. Frontend credentialed fetch có đọc được response không?

**Đáp án:** Không theo quy tắc credentialed CORS response. Cần chỉ định origin được phép cụ thể và cấu hình phù hợp.

**Câu 8.** AS introspection timeout, token có trong cookie và RS không có cache còn hạn. RS có được tự cho phép vì cookie thuộc host đúng không?

**Đáp án:** Không. Cookie host/path không chứng minh trạng thái OAuth access token. RS phải fail closed khi không có bằng chứng xác minh còn hạn.

**Câu 9.** Một token opaque đặt trong HttpOnly cookie có tự chống được replay nếu attacker sao chép giá trị từ thiết bị bị xâm nhập không?

**Đáp án:** Không. Bearer token vẫn có thể bị phát lại khi còn hiệu lực. Cần giới hạn scope/audience/thời hạn, bảo vệ client, thu hồi và có thể áp dụng sender-constrained token nếu có yêu cầu.

**Câu 10.** Khi BFF nhận cookie phiên đúng, có được bỏ qua kiểm tra quyền sở hữu đơn hàng tại Orders API không?

**Đáp án:** Không. Phiên hợp lệ chỉ chứng minh người gọi có session ở BFF. RS vẫn xác minh access token, scope, audience và quyền trên bản ghi/tenant cụ thể.

## Ghi nhớ

**Token trong cookie là lựa chọn lưu trữ và vận chuyển credential trong browser, không phải một grant hoặc dạng OAuth access token riêng.** Với bearer token, browser có thể tự gửi cookie, vì vậy cần quản lý **CSRF, XSS, SameSite, Secure, HttpOnly, host/domain, CORS và session lifecycle**. Cookie không tự trở thành `Authorization: Bearer` theo RFC 6750.

**Với ứng dụng web có backend, session cookie + BFF thường giúp giữ raw opaque access token và refresh token khỏi browser.** BFF xác minh session rồi gửi access token theo header Bearer đến đúng RS. **Resource Server** vẫn phải introspect opaque token khi cần, kiểm tra `active`, issuer, audience, scope, thời hạn và quyền trên tài nguyên. **Cookie expiry không phải token revocation**; logout, caching và sự cố AS cần chính sách rõ, đo được và fail closed khi không có bằng chứng hợp lệ.

**Tài liệu tham khảo:** [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies); [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie); [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
