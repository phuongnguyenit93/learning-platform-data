# SPA trực tiếp và mô hình Backend for Frontend

Ứng dụng web hiện đại thường có giao diện chạy trong trình duyệt dưới dạng **Single Page Application (SPA)**. Khi SPA cần gọi API được bảo vệ bằng OAuth 2.0, kiến trúc cần quyết định token sẽ được giữ ở trình duyệt hay ở một backend cùng phục vụ riêng cho giao diện. Hai mô hình phổ biến là **SPA trực tiếp** (browser-based public client gọi API bằng access token) và **Backend for Frontend (BFF)** (backend giữ token, trình duyệt chỉ giữ phiên ứng dụng bằng cookie).

SPA chạy trong browser là **public client**: mã JavaScript, cấu hình và mọi secret được gửi đến trình duyệt đều có thể bị người dùng hoặc mã độc kiểm tra. Vì vậy SPA không thể giữ client secret như một confidential client. Với đăng nhập người dùng, lựa chọn hiện đại là Authorization Code Flow với PKCE, dùng redirect URI đã đăng ký và xác minh đầy đủ phản hồi OIDC. BFF có thể giảm việc token xuất hiện trong browser bằng cách giữ token ở server và proxy request đến API, nhưng cần quản lý cookie, CSRF, session và ranh giới giữa backend với các API.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này kết nối OAuth/OIDC với ứng dụng trình duyệt, access token, ID token, PKCE, quản lý phiên, CORS và bảo vệ trước XSS/CSRF. Mục tiêu là chọn mô hình phù hợp cho web app và SPA dựa trên mức rủi ro, khả năng vận hành và trải nghiệm người dùng. Các nguyên tắc áp dụng cho mọi nền tảng; không phụ thuộc Java, Spring hay Spring Security.

## 1. Hai kiến trúc chính

### SPA trực tiếp gọi API

Trong mô hình này, SPA thực hiện OIDC Authorization Code Flow với PKCE, nhận token response tại browser và dùng access token để gọi resource server. Browser là public client; không có client secret đáng tin cậy. Access token thường được giữ trong bộ nhớ của ứng dụng trong thời gian cần thiết.

```mermaid
sequenceDiagram
    participant U as Người dùng / Browser
    participant SPA as SPA
    participant OP as Authorization Server / OP
    participant API as Resource Server
    U->>SPA: Mở ứng dụng
    SPA->>SPA: Tạo state, nonce, PKCE verifier/challenge
    SPA->>OP: Redirect Authorization Code + PKCE
    OP->>U: Đăng nhập / consent nếu cần
    OP-->>SPA: Redirect callback với authorization code + state
    SPA->>SPA: Kiểm tra state và giao dịch
    SPA->>OP: Đổi code + code_verifier (không có client secret)
    OP-->>SPA: ID token + access token
    SPA->>SPA: Xác minh ID token, lưu token theo chính sách
    SPA->>API: API request với access token
    API->>API: Xác minh token, audience, scope và policy
    API-->>SPA: Dữ liệu API
```

SPA trực tiếp phù hợp khi API có thể được gọi từ browser, tổ chức chấp nhận token hiện diện trong runtime trình duyệt và có năng lực giảm thiểu XSS, quản lý token cùng CORS. Nó thường đơn giản hơn về hạ tầng vì không cần một backend riêng chỉ để proxy API.

### Backend for Frontend (BFF)

BFF là backend dành riêng cho một giao diện hoặc nhóm giao diện. Browser xác thực với BFF bằng cookie phiên; BFF thực hiện OIDC, lưu access token/refresh token phía server và gọi API thay mặt phiên đó. Browser không nhận OAuth token để gọi API trực tiếp.

```mermaid
sequenceDiagram
    participant U as Người dùng / Browser
    participant BFF as Backend for Frontend
    participant OP as Authorization Server / OP
    participant API as Resource Server
    U->>BFF: Mở ứng dụng
    BFF-->>U: Redirect đến OP
    U->>OP: Đăng nhập / consent
    OP-->>U: Redirect callback về BFF với code + state
    U->>BFF: Callback
    BFF->>BFF: Kiểm tra state, nonce, transaction
    BFF->>OP: Đổi code + PKCE verifier, xác thực client nếu được đăng ký
    OP-->>BFF: ID token + access token (+ refresh token nếu cấp)
    BFF->>BFF: Xác minh ID token, lưu token server-side, tạo session
    BFF-->>U: Set-Cookie phiên bảo mật
    U->>BFF: Request cùng cookie phiên
    BFF->>BFF: Xác minh session và CSRF
    BFF->>API: Gọi API với access token
    API->>API: Xác minh token và policy
    API-->>BFF: Dữ liệu API
    BFF-->>U: Response ứng dụng
```

BFF phù hợp khi muốn giữ access token và refresh token ngoài browser, cần tích hợp API nội bộ hoặc muốn gom quản lý phiên, token refresh, audit và authorization ở backend. BFF làm tăng thành phần server cần vận hành và biến cookie/session thành credential của browser; vì vậy phải bảo vệ CSRF, session fixation, cookie và các endpoint proxy.

## 2. SPA là public client, không thể giữ client secret

JavaScript gửi đến browser nằm trong môi trường do người dùng kiểm soát. Người dùng có thể xem source, bundle, network request, bộ nhớ runtime hoặc cấu hình. Extension độc hại, XSS hay phần mềm trên thiết bị có thể đọc hoặc sử dụng dữ liệu mà ứng dụng giữ.

Vì vậy:

- Không nhúng `client_secret` vào bundle, biến môi trường build, source map, file cấu hình tải xuống hoặc request browser.
- Không xem obfuscation/minification là cơ chế bảo vệ secret.
- Đăng ký SPA là public client và dùng phương thức token endpoint authentication phù hợp, thường là `none` đối với public client.
- Dùng Authorization Code Flow với PKCE `S256`; không dùng Implicit Flow cho ứng dụng mới.
- Không dùng Resource Owner Password Credentials Grant để thu thập mật khẩu người dùng trong SPA.
- Đăng ký redirect URI chính xác; tránh wildcard rộng hoặc redirect động theo input không tin cậy.
- Chỉ yêu cầu scope/resource cần thiết và kiểm tra access token tại API.

Client ID không phải secret; nó là định danh public của client. Việc lộ client ID không tương đương lộ credential, nhưng client registration vẫn cần giới hạn redirect URI, grant type, scope và resource.

## 3. Đăng nhập SPA bằng Authorization Code Flow + PKCE

SPA tạo một giao dịch đăng nhập mới trước khi redirect đến OP:

1. Sinh `state` ngẫu nhiên, khó đoán và liên kết với giao dịch hiện tại.
2. Sinh `nonce` ngẫu nhiên nếu thực hiện OIDC.
3. Sinh PKCE `code_verifier` ngẫu nhiên đủ entropy; tính `code_challenge` bằng SHA-256 và Base64URL theo `S256`.
4. Lưu state, nonce, verifier và metadata giao dịch ở nơi phù hợp trong browser, có thời hạn ngắn và liên kết với tab/request.
5. Gửi authorization request với `response_type=code`, `client_id`, redirect URI đã đăng ký, scope gồm `openid` nếu cần OIDC, state, nonce và PKCE challenge.
6. Khi callback quay về, kiểm tra state khớp giao dịch và xử lý lỗi trước khi dùng authorization code.
7. Gửi code cùng `code_verifier` đến token endpoint theo cấu hình public client; không gửi client secret.
8. Xác minh ID token: chữ ký, issuer, audience, thời hạn, nonce và các claim bắt buộc theo OIDC.
9. Chỉ sau khi xác minh thành công mới thiết lập trạng thái đăng nhập trong SPA.

Ví dụ authorization request rút gọn:

```http
GET /authorize?
  response_type=code&
  client_id=browser-portal&
  redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Đây là ví dụ minh họa. Client phải tuân thủ cấu hình issuer và client registration. `state`, `nonce`, verifier và code không được ghi vào log. Sau khi callback được xử lý, xóa transaction data và làm sạch URL để code không còn nằm trong address bar hoặc lịch sử điều hướng lâu hơn cần thiết.

### PKCE bảo vệ điều gì?

PKCE ràng buộc authorization code với client đã tạo `code_verifier`. Nếu kẻ tấn công chặn được code nhưng không có verifier tương ứng, nó không thể đổi code thành token. PKCE không bảo vệ access token sau khi token đã bị lấy từ browser; nó cũng không thay thế state, nonce, redirect URI validation hoặc bảo vệ khỏi XSS.

## 4. Lưu token trong SPA trực tiếp

Sau khi nhận token response, SPA phải quyết định token được giữ ở đâu và trong bao lâu. Không có nơi lưu browser nào hoàn toàn an toàn trước XSS đang chạy cùng origin, nhưng có thể giảm thời gian và bề mặt phơi nhiễm.

### Bộ nhớ runtime

Giữ access token trong memory của ứng dụng thường giảm rủi ro token tồn tại lâu trong browser storage. Khi reload trang hoặc đóng tab, token có thể mất và ứng dụng cần thực hiện lại luồng phù hợp. Tuy vậy, script độc hại đang chạy cùng trang vẫn có thể đọc biến runtime hoặc thực hiện request thay mặt người dùng.

### `localStorage` và `sessionStorage`

Hai loại storage này có thể được đọc bởi JavaScript cùng origin. Nếu XSS xảy ra, attacker có thể lấy token và gửi ra ngoài. `sessionStorage` có phạm vi tab và vòng đời khác `localStorage`, nhưng không phải vùng lưu bí mật. Không lưu refresh token dài hạn ở đây chỉ vì storage có tên “session”.

### IndexedDB và các cơ chế lưu browser khác

IndexedDB cũng có thể được truy cập bởi script cùng origin. Việc dùng Web Worker hoặc đóng gói token trong abstraction có thể giảm một số truy cập vô tình, nhưng không biến browser thành nơi lưu secret chống được XSS hoặc runtime compromise. Cần đánh giá theo threat model thực tế.

| Nơi lưu | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|
| Memory | Vòng đời ngắn, không tồn tại sau reload nếu không khôi phục | XSS có thể đọc hoặc sử dụng token trong runtime |
| `sessionStorage` | Gắn với tab/session browser | Script cùng origin có thể đọc; tab reload vẫn còn dữ liệu |
| `localStorage` | Dễ dùng, tồn tại qua reload | Script cùng origin có thể đọc; token sống lâu trong browser |
| IndexedDB | Hỗ trợ dữ liệu lớn và bất đồng bộ | Không phải secret vault; XSS cùng origin có thể truy cập |
| Cookie `HttpOnly` do BFF quản lý | JavaScript không đọc trực tiếp cookie | Cookie tự gửi theo request nên cần CSRF protection; browser vẫn có thể bị XSS điều khiển |

Đối với SPA trực tiếp, ưu tiên giảm token lifetime, giữ access token trong memory khi có thể và hạn chế lưu refresh token. Nếu cần phiên bền vững hoặc refresh token dài hạn, cân nhắc BFF thay vì mở rộng lưu trữ token trong browser.

## 5. XSS là rủi ro lớn đối với SPA

Cross-Site Scripting (XSS) cho phép mã độc chạy trong origin của ứng dụng. Với SPA trực tiếp, XSS có thể:

- Đọc access token/refresh token nếu token nằm trong JavaScript-accessible storage.
- Gọi API bằng quyền của người dùng ngay cả khi token không thể đọc trực tiếp.
- Thay đổi giao diện để lừa người dùng nhập thông tin.
- Đọc dữ liệu API đã tải vào DOM hoặc state.
- Gắn script theo dõi hành vi và gửi dữ liệu ra ngoài.

Với BFF, `HttpOnly` ngăn JavaScript đọc cookie phiên nhưng XSS vẫn có thể gửi request same-origin thông qua browser, đọc response mà trang được phép truy cập và thực hiện thao tác thay mặt người dùng. BFF giảm khả năng lấy token OAuth thô; nó không loại bỏ XSS.

Biện pháp giảm XSS:

- Encode output theo ngữ cảnh HTML, attribute, URL và JavaScript.
- Tránh đưa dữ liệu không tin cậy vào `innerHTML` hoặc DOM sink nguy hiểm; dùng API render an toàn.
- Dùng Content Security Policy (CSP) chặt, ưu tiên nonce/hash thay vì `unsafe-inline` rộng.
- Cân nhắc Trusted Types cho ứng dụng có hỗ trợ.
- Giảm script bên thứ ba, tag manager và dependency không cần thiết.
- Quản lý dependency, kiểm tra nguồn và cập nhật bản vá.
- Không để access token trong URL, fragment, analytics, crash report hoặc log.
- Giới hạn quyền API và thời hạn token để giảm tác động nếu token bị lộ.

## 6. BFF giữ token ở phía server

Trong mô hình BFF, browser chỉ giao tiếp với origin của ứng dụng/BFF bằng cookie phiên. BFF giữ OAuth token trong server-side session hoặc kho token được bảo vệ. Khi browser gọi chức năng, BFF xác minh session, kiểm tra CSRF, lấy access token phù hợp và gọi API phía sau.

Các lợi ích:

- Access token và refresh token không cần gửi xuống JavaScript.
- Client secret (nếu BFF là confidential client) được giữ ở server.
- Backend có thể kiểm soát audience, scope, token refresh, audit và timeout tập trung.
- Browser chỉ cần quản lý cookie phiên thay vì nhiều loại OAuth token.
- Có thể dùng same-origin endpoint để giảm cấu hình CORS giữa SPA và BFF.

Các chi phí và rủi ro:

- Cần vận hành backend, session store, scale-out và bảo vệ hạ tầng.
- Cookie tự động được gửi theo request nên CSRF phải được xử lý.
- BFF trở thành điểm tập trung có thể truy cập token và cần giới hạn quyền rất chặt.
- Nếu BFF trở thành proxy tùy ý, attacker có thể lợi dụng để gọi API ngoài phạm vi dự kiến.
- XSS vẫn có thể thao tác trong phiên người dùng dù không đọc được cookie `HttpOnly`.

### BFF không phải proxy mở

BFF nên cung cấp endpoint nghiệp vụ cụ thể, ví dụ `/api/orders` hoặc `/api/profile`, thay vì endpoint kiểu `/proxy?url=...` cho phép browser chỉ định host/path tùy ý. BFF cần:

- Allowlist downstream service và route được phép.
- Ràng buộc HTTP method, resource và scope theo chức năng.
- Không chuyển tiếp cookie/header tùy ý của browser đến downstream.
- Loại bỏ header identity do client tự đặt.
- Không trở thành SSRF proxy có thể truy cập metadata endpoint hoặc mạng nội bộ.
- Kiểm tra quyền người dùng trên tài nguyên trước khi gọi API.
- Dùng token có audience đúng API và quyền tối thiểu.

## 7. Quản lý cookie phiên của BFF

Browser nhận session cookie từ BFF, không phải access token. Cookie là bearer credential cho phiên ứng dụng nên phải được bảo vệ.

Các thuộc tính quan trọng:

| Thuộc tính | Mục đích |
|---|---|
| `Secure` | Chỉ gửi cookie qua HTTPS |
| `HttpOnly` | Không cho JavaScript đọc cookie trực tiếp |
| `SameSite` | Hạn chế cookie được gửi trong một số ngữ cảnh cross-site |
| `Path` | Giới hạn đường dẫn cookie được gửi; thường chọn `/` cho session cookie |
| `Domain` | Tránh mở rộng cookie sang subdomain không cần thiết; bỏ thuộc tính này nếu không cần chia sẻ |
| `Max-Age`/`Expires` | Kiểm soát thời hạn cookie phía browser |

Ví dụ cookie theo kiểu host-only:

```http
Set-Cookie: __Host-app_session=OPAQUE_RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Prefix `__Host-` yêu cầu cookie được đặt với `Secure`, `Path=/` và không có `Domain` trong các trình duyệt hỗ trợ quy tắc này. Session ID nên là giá trị ngẫu nhiên không chứa dữ liệu người dùng hoặc token. BFF tra cứu session ID ở server-side store.

`SameSite=Lax` thường phù hợp với nhiều ứng dụng web, nhưng lựa chọn thực tế phụ thuộc redirect/login flow và cách browser xử lý cookie. `Strict` có thể ảnh hưởng điều hướng từ site khác; `None` yêu cầu `Secure` và làm cookie được gửi trong ngữ cảnh cross-site phù hợp. Không chọn SameSite thay cho CSRF token và kiểm tra Origin đối với hành động nhạy cảm.

### Session lifecycle

- Sinh session ID mới sau khi đăng nhập thành công; không giữ session ID do browser cung cấp trước xác thực.
- Xoay session ID sau khi nâng quyền hoặc step-up authentication khi policy yêu cầu.
- Áp dụng idle timeout và absolute timeout.
- Thu hồi session phía server khi logout, account disable, refresh reuse hoặc sự kiện bảo mật theo policy.
- Xóa cookie ở browser khi logout bằng cùng tên, path và domain attributes.
- Không đặt access token/refresh token vào cookie browser chỉ vì cookie có `HttpOnly`.

## 8. CSRF trong mô hình BFF

Cross-Site Request Forgery (CSRF) xảy ra khi browser tự gửi cookie phiên đến BFF trong khi request được khởi tạo từ một site khác. Vì cookie được browser tự động đính kèm, attacker có thể khiến browser của người dùng thực hiện hành động nếu endpoint không có biện pháp chống CSRF.

Các biện pháp thường kết hợp:

- Synchronizer token: server tạo CSRF token gắn với session; browser gửi lại trong custom header hoặc request field.
- Double-submit cookie có chữ ký/ràng buộc phù hợp nếu kiến trúc sử dụng mô hình này.
- Kiểm tra `Origin` và/hoặc `Referer` theo allowlist origin chính xác cho request thay đổi trạng thái.
- Dùng `SameSite` như lớp phòng vệ bổ sung.
- Không dùng GET cho thao tác thay đổi dữ liệu.
- Kiểm tra content type và custom header theo hợp đồng endpoint.
- Giới hạn CORS và không cho origin không tin cậy dùng credential.

Không coi `SameSite` là giải pháp duy nhất. Một số luồng cross-site hợp lệ, browser cũ hoặc cấu hình cookie có thể làm giả định khác nhau. CSRF token phải được kiểm tra ở mọi endpoint có thể thay đổi trạng thái hoặc thực hiện hành động nhạy cảm.

## 9. CORS: kiểm soát browser origin, không phải authorization

Cross-Origin Resource Sharing (CORS) là cơ chế browser dùng để quyết định JavaScript từ origin nào được phép đọc response cross-origin. CORS không xác thực người dùng, không xác minh access token và không thay thế authorization tại API.

Nếu SPA trực tiếp gọi API ở origin khác, API cần cấu hình CORS phù hợp:

- Allowlist origin chính xác, ví dụ `https://app.example.org`.
- Chỉ cho phép method và header cần thiết.
- Chỉ bật credential nếu thật sự cần cookie; không kết hợp `Access-Control-Allow-Credentials: true` với wildcard origin `*`.
- Xử lý preflight `OPTIONS` đúng cách.
- Không phản chiếu tùy ý giá trị `Origin` do request gửi lên.
- Không coi việc request không bị CORS chặn là bằng chứng caller được phép.

Với BFF và SPA được triển khai cùng origin, có thể tránh phần lớn cấu hình CORS cho browser-to-BFF. Nếu BFF gọi API server-to-server, CORS của browser không áp dụng cho kết nối backend đó; BFF vẫn phải xác minh token và authorization như bình thường.

## 10. So sánh SPA trực tiếp và BFF

| Tiêu chí | SPA trực tiếp | Backend for Frontend |
|---|---|---|
| OAuth client | Public client | Thường là confidential client ở server |
| Nơi giữ access token | Browser runtime | Server-side session/token store |
| Nơi giữ refresh token | Tránh nếu có thể; nếu dùng cần policy rotation/sender constraint phù hợp | Server-side, được bảo vệ |
| Browser credential | Token có thể nằm trong JS runtime | Opaque session cookie |
| XSS | Có thể lấy token và thao tác API | Khó đọc cookie/token nhưng vẫn có thể thao tác phiên và đọc dữ liệu trang |
| CSRF | Token gửi tường minh trong Authorization header giảm CSRF cookie-based; vẫn cần chống XSS và kiểm tra request | Rủi ro cookie-based rõ ràng; cần CSRF token/Origin/SameSite |
| CORS | Thường cần nếu API khác origin | Có thể dùng same-origin cho browser-to-BFF |
| Vận hành | Ít backend hơn | Cần backend, session store và proxy policy |
| API integration | Browser gọi API trực tiếp | BFF gọi API server-to-server |
| Phù hợp | API được thiết kế cho browser và tổ chức chấp nhận token trong browser | Ứng dụng cần giữ token server-side, API nội bộ hoặc kiểm soát phiên tập trung |

Không có lựa chọn tốt nhất cho mọi hệ thống. Quyết định phụ thuộc mức nhạy cảm dữ liệu, threat model XSS/CSRF, yêu cầu offline, khả năng vận hành backend, loại API và chính sách IdP.

## 11. Refresh token trong SPA và BFF

Access token nên có thời hạn phù hợp với rủi ro. Khi token hết hạn, client có thể xin token mới bằng refresh token nếu AS cấp và policy cho phép. Tuy nhiên, refresh token là credential có giá trị cao, đặc biệt khi tồn tại lâu trong browser.

### SPA trực tiếp

Nếu AS cấp refresh token cho public client, cần áp dụng cơ chế theo OAuth Security BCP và khả năng provider, chẳng hạn refresh token rotation hoặc sender constraint, giới hạn lifetime và phát hiện reuse. Client phải cập nhật refresh token mới nguyên tử sau mỗi lần refresh, tránh hai request đồng thời dùng cùng một token. Nếu token cũ bị reuse, AS có thể thu hồi token family và yêu cầu đăng nhập lại.

Không lưu refresh token dài hạn trong `localStorage` chỉ để giữ đăng nhập qua reload. Nếu trải nghiệm yêu cầu phiên bền vững, đánh giá BFF hoặc cơ chế session của IdP. Không giả định `prompt=none` luôn hoạt động trong iframe vì browser privacy có thể chặn third-party cookies.

### BFF

BFF lưu refresh token phía server, điều phối refresh single-flight và không trả refresh token cho browser. Khi rotation thành công, cập nhật token server-side trước khi xử lý request tiếp theo. Nếu refresh thất bại với `invalid_grant`, xóa credential không còn hợp lệ, hủy/đánh dấu session cần xác thực lại và tránh retry vô hạn.

### Không nhầm refresh token với session cookie

Session cookie của BFF định danh phiên tại BFF; refresh token là credential OAuth gửi đến token endpoint. Hai thứ có vòng đời và phạm vi khác nhau. Xóa cookie ở browser không tự động thu hồi refresh token; thu hồi refresh token không nhất thiết lập tức vô hiệu hóa access token JWT đã phát hành.

## 12. ID token và access token trong ứng dụng trình duyệt

ID token dùng để client xác minh sự kiện đăng nhập OIDC. Access token dùng để gọi resource server. Không gửi ID token đến API như bearer credential. Không đọc claim từ access token chưa xác minh để tự quyết định danh tính.

| Token | Ai sử dụng? | Dùng cho việc gì? | Nơi lưu trong BFF? |
|---|---|---|---|
| ID token | OIDC client/BFF | Xác minh issuer, subject, audience, nonce và sự kiện xác thực | Có thể lưu claim/session context cần thiết; tránh lưu dư thừa |
| Access token | Resource server | Truy cập API đúng audience/scope | Server-side token store |
| Refresh token | Client/BFF và token endpoint | Xin access token mới theo grant | Server-side token store; không gửi xuống browser |
| Session cookie | Browser gửi đến BFF | Nhận diện phiên ứng dụng | Cookie chỉ chứa session ID opaque, không chứa OAuth token |

SPA trực tiếp cần xác minh ID token theo OIDC trước khi tạo trạng thái đăng nhập. API xác minh access token độc lập theo issuer, audience, chữ ký/trạng thái, thời hạn và scope. BFF cũng phải thực hiện các kiểm tra đó ở phía server.

## 13. Callback và bảo vệ URL

Authorization code thường quay về redirect URI trong query của callback. Code có thời hạn ngắn và dùng một lần, nhưng vẫn cần bảo vệ khỏi lộ qua browser history, referrer, log và script bên thứ ba.

Thực hành:

- Dùng callback route tối giản, không tải analytics hoặc script bên thứ ba trước khi xử lý code.
- Kiểm tra state và transaction trước khi đổi code.
- Đổi code ngay khi có thể, sau đó loại query parameters nhạy cảm khỏi URL bằng navigation/replace phù hợp.
- Dùng `Referrer-Policy: no-referrer` hoặc policy phù hợp để giảm gửi URL callback sang origin khác.
- Không log full callback URL, code, state, nonce hoặc PKCE verifier.
- Không cho redirect URI wildcard hoặc route callback chuyển tiếp đến URL do người dùng chỉ định.
- Với BFF, callback thường được xử lý server-side; browser chỉ nhận cookie phiên sau khi token đã được xác minh.

## 14. Logout và kết thúc phiên

Logout cần xác định rõ người dùng đang kết thúc phiên nào:

- **Logout cục bộ SPA:** xóa token trong memory và trạng thái ứng dụng; không nhất thiết kết thúc phiên OP.
- **Logout BFF:** thu hồi session phía server, xóa cookie browser và xử lý refresh token theo policy.
- **OP/IdP logout:** kết thúc phiên tại OP; có thể ảnh hưởng SSO cho các client khác theo cơ chế logout được hỗ trợ.
- **Token revocation:** gửi refresh/access token đến revocation endpoint khi AS hỗ trợ; tác động đến access token phụ thuộc resource server.
- **RP-initiated/front-channel/back-channel logout:** phối hợp kết thúc phiên giữa OP và relying parties theo profile triển khai.

Trong BFF, thứ tự thường là đánh dấu session không còn hợp lệ ở server, xử lý revoke refresh token nếu cần, xóa session store và gửi cookie hết hạn. Không chỉ xóa cookie rồi giữ session/token active vô thời hạn. Nếu logout OP được yêu cầu, dùng endpoint và quy trình OIDC đã đăng ký, kiểm tra `state` và redirect URI.

## 15. Bảo vệ BFF khỏi proxy abuse và SSRF

Vì BFF giữ token có thể gọi nhiều API, một endpoint proxy quá tổng quát có thể trở thành confused deputy hoặc SSRF primitive. Không cho browser chọn URL đích tùy ý. Thiết kế BFF theo nghiệp vụ:

- Route cố định cho từng chức năng.
- Downstream host/resource allowlist.
- HTTP method allowlist và kiểm tra dữ liệu đầu vào.
- Audience/scope riêng cho từng API.
- Kiểm tra quyền subject trên tài nguyên trước khi gọi downstream.
- Loại bỏ header `Authorization`, `Cookie`, `X-User`, `X-Role` do browser tự gửi trước khi tạo request server-side.
- Không chuyển tiếp redirect từ downstream đến host không tin cậy một cách tự động.
- Chặn truy cập metadata endpoint, loopback, link-local và mạng quản trị nếu không phải đích hợp lệ.
- Giới hạn kích thước request/response, timeout, rate và concurrency.
- Ghi audit subject, actor, resource và kết quả mà không ghi token.

BFF không được dùng quyền của chính nó để làm mọi việc mà caller yêu cầu. Cần giữ đúng subject, tenant và authorization context hoặc dùng token exchange/delegation theo policy.

## 16. Triển khai cùng origin và ranh giới tin cậy

Một cách triển khai thường gặp là phục vụ SPA và BFF dưới cùng origin, ví dụ `https://app.example.org` và các API ứng dụng dưới `/api/*`. Điều này có thể đơn giản hóa cookie và CORS. Tuy nhiên, same-origin không tự làm mọi endpoint an toàn.

- Không phục vụ nội dung người dùng không tin cậy từ cùng origin có quyền đọc session.
- Không dùng wildcard subdomain cho cookie Domain nếu subdomain không cùng mức tin cậy.
- Tách origin cho nội dung upload hoặc nội dung do người dùng kiểm soát khi phù hợp.
- Áp dụng CSP, HSTS, TLS, kiểm soát dependency và bảo vệ session.
- Xác minh Origin/CSRF cho endpoint thay đổi trạng thái.
- Không tin reverse proxy header nếu proxy không được xác thực và cấu hình đúng.
- Giới hạn quyền của BFF đến đúng downstream resource.

Nếu SPA và BFF ở các origin khác nhau, cần cấu hình CORS/credential cẩn thận, cookie SameSite phù hợp và CSRF protection. Không nới `Access-Control-Allow-Origin` để giải quyết lỗi tích hợp mà không xác định origin tin cậy.

## 17. Chọn mô hình theo tình huống

| Tình huống | Hướng cân nhắc | Lý do |
|---|---|---|
| SPA gọi API public được thiết kế cho browser, token ngắn hạn | SPA trực tiếp + Authorization Code/PKCE | Ít hạ tầng, API kiểm tra access token trực tiếp |
| Ứng dụng doanh nghiệp truy cập API nội bộ nhạy cảm | BFF | Giữ token server-side, kiểm soát API và phiên tập trung |
| Cần refresh token lâu dài cho browser | Ưu tiên đánh giá BFF | Tránh giữ refresh token dài hạn trong JS-accessible storage |
| Nhiều API nội bộ với audience/scope khác nhau | BFF hoặc gateway có policy/token exchange | Có thể xin token riêng theo resource và downscope |
| Ứng dụng cần hoạt động offline trong thời gian dài | Đánh giá kỹ SPA direct và refresh policy; có thể cần native client | Browser storage và XSS làm tăng rủi ro token tồn tại lâu |
| API hỗ trợ CORS chặt và tổ chức có năng lực bảo vệ browser | SPA trực tiếp có thể phù hợp | Browser gọi API cross-origin với allowlist chính xác |
| Muốn cookie phiên same-origin và không để token xuống browser | BFF | Browser chỉ giữ session cookie opaque |

Đây là hướng cân nhắc, không phải quy tắc cứng. Cần lập threat model, xác định dữ liệu, người dùng, browser, API, IdP và khả năng vận hành trước khi quyết định.

## 18. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Nhúng client secret trong SPA | Secret có thể bị lấy từ bundle/runtime | SPA là public client; dùng PKCE và không có secret |
| Dùng Implicit Flow cho ứng dụng mới | Token xuất hiện trực tiếp trong browser redirect và rủi ro cũ | Authorization Code Flow + PKCE |
| Lưu refresh token lâu dài trong localStorage | XSS có thể đánh cắp credential duy trì phiên | Ưu tiên BFF hoặc rotation/sender constraint và lifetime phù hợp |
| Coi `HttpOnly` loại bỏ XSS | XSS vẫn có thể gửi request và đọc dữ liệu trang | CSP, output encoding, dependency hygiene, CSRF cho BFF |
| Coi SameSite thay thế CSRF token | Một số request cross-site hoặc cấu hình vẫn có thể rủi ro | CSRF token, Origin validation và SameSite kết hợp |
| Dùng CORS như authorization | Request có thể vẫn đến API từ non-browser client | API tự xác minh token và quyền |
| BFF proxy URL tùy ý | SSRF, confused deputy và token exfiltration | Route/downstream allowlist, policy và input validation |
| Gửi ID token đến API | API nhận sai loại token/audience | Chỉ gửi access token dành cho resource server |
| Dùng một access token cho mọi API | Token substitution/cross-resource acceptance | Audience riêng, token exchange/downscoping khi cần |
| Không kiểm tra state/nonce | CSRF, login mix-up hoặc token gắn nhầm giao dịch | Kiểm tra state, nonce, issuer và PKCE transaction |
| Không làm sạch callback URL | Code có thể lộ qua history/log/referrer | Xử lý callback nhanh và loại query nhạy cảm |
| Chỉ xóa cookie khi logout | Server-side session hoặc refresh token còn hoạt động | Thu hồi session phía server và revoke token theo policy |
| Refresh đồng thời ở nhiều tab | Rotation reuse detection có thể thu hồi token family | Single-flight/token broker hoặc BFF session trung tâm |

## 19. Danh sách kiểm tra triển khai

- SPA đã được đăng ký là public client và không chứa client secret chưa?
- Luồng đăng nhập có dùng Authorization Code + PKCE `S256` không?
- Redirect URI có chính xác, không wildcard rộng và không có open redirect không?
- Client có tạo/kiểm tra state và nonce, xác minh issuer và ID token không?
- SPA có giữ access token trong memory khi phù hợp và tránh lưu token dài hạn trong browser storage không?
- Nếu cấp refresh token cho SPA, có rotation hoặc sender constraint, reuse detection và giới hạn lifetime không?
- BFF có giữ token server-side và browser chỉ nhận session ID opaque không?
- Cookie BFF có `Secure`, `HttpOnly`, `SameSite` và scope Domain/Path phù hợp không?
- Session ID có được xoay sau đăng nhập/step-up và có idle/absolute timeout không?
- BFF có CSRF token/Origin validation cho request thay đổi trạng thái không?
- CORS có allowlist origin chính xác, method/header tối thiểu và không wildcard với credentials không?
- API có xác minh access token, issuer, audience, thời hạn và scope độc lập không?
- BFF có endpoint nghiệp vụ và downstream allowlist thay vì proxy URL tùy ý không?
- Header identity do browser gửi có bị loại bỏ trước khi tạo context tin cậy không?
- CSP, output encoding, dependency hygiene và kiểm soát script bên thứ ba có được áp dụng không?
- Callback có được xử lý nhanh, không log code/token và làm sạch URL không?
- Logout có kết thúc session phía server, xóa cookie và revoke token theo policy không?
- Có kiểm thử XSS, CSRF, CORS, session fixation, token theft, refresh race và proxy abuse không?

## 20. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** authorization code, access token, refresh token và client registration.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** ràng buộc authorization code với client khởi tạo giao dịch.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ OAuth client, redirect, token và refresh token.
- **OpenID Connect Core 1.0:** authentication request, ID token và xác minh danh tính.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi access token/refresh token tại AS.
- **OAuth 2.0 for Native Apps – RFC 8252:** nguyên tắc dùng external user-agent cho ứng dụng native; hữu ích khi so sánh SPA với mobile.
- **OWASP Cross-Site Scripting Prevention Cheat Sheet:** nguyên tắc giảm XSS.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** các biện pháp CSRF cho ứng dụng dùng cookie.
- **OWASP HTML5 Security Cheat Sheet:** rủi ro browser storage và ứng dụng web.

SPA trực tiếp và BFF là hai cách tổ chức ranh giới OAuth trong ứng dụng trình duyệt. SPA trực tiếp đơn giản hơn nhưng phải bảo vệ token trong môi trường JavaScript; BFF giữ token ở server và browser chỉ giữ cookie phiên, đổi lại cần quản lý CSRF, session và proxy policy. Dù chọn mô hình nào, ứng dụng vẫn cần Authorization Code + PKCE, xác minh token đúng mục đích, scope/audience tối thiểu và bảo vệ browser khỏi XSS.
