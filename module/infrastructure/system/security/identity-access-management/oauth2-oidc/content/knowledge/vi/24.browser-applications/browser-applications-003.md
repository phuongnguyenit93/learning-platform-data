# Token trong bộ nhớ, cookie và web storage theo mô hình đe dọa

Ứng dụng trình duyệt có nhiều lựa chọn để giữ trạng thái đăng nhập và OAuth token: bộ nhớ của JavaScript, cookie, sessionStorage, localStorage và IndexedDB. Mỗi lựa chọn có cách trình duyệt gửi dữ liệu, thời gian tồn tại và bề mặt tấn công khác nhau. Không có nơi lưu nào an toàn tuyệt đối nếu mã chạy cùng origin bị xâm nhập; quyết định đúng phải bắt đầu từ việc xác định attacker có thể làm gì, token cần tồn tại bao lâu và thành phần nào cần sử dụng token.

Trong OAuth 2.0, access token được gửi đến Resource Server để truy cập API; refresh token được gửi đến Authorization Server để xin access token mới. Với OpenID Connect (OIDC), ID token truyền kết quả xác thực người dùng đến client. Các token này có mục đích khác nhau và cần được bảo vệ theo đúng vai trò. Đặc biệt, không nên coi web storage là một kho bí mật chỉ vì dữ liệu không hiển thị trên giao diện.

Với ứng dụng trình duyệt, hai kiến trúc thường gặp là SPA giữ token trong browser và Backend for Frontend (BFF) giữ token ở server, chỉ cấp cookie phiên opaque cho trình duyệt. BFF có thể giảm khả năng JavaScript đọc được OAuth token, nhưng cần bảo vệ cookie và chống CSRF. SPA giữ token trong bộ nhớ giúp tránh lưu credential lâu dài, nhưng mã JavaScript bị XSS vẫn có thể đọc hoặc sử dụng token trong runtime. Lựa chọn phụ thuộc threat model, độ nhạy dữ liệu, yêu cầu offline và năng lực vận hành.

Nội dung áp dụng cho browser application nói chung, kết hợp OAuth 2.0, OIDC và các cơ chế bảo mật web. Không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Xác định threat model trước khi chọn nơi lưu

Hãy xác định những gì cần bảo vệ, attacker có thể đạt được khả năng nào và hậu quả khi credential bị lộ.

### 1.1. Tài sản cần bảo vệ

- Access token: cho phép gọi API trong audience, scope và thời hạn được cấp.
- Refresh token: có thể tạo access token mới và thường có giá trị dài hạn hơn.
- ID token: chứa assertion về phiên xác thực OIDC, không dùng thay access token.
- Cookie phiên: cho phép browser tiếp tục sử dụng phiên đã xác thực tại ứng dụng.
- PKCE verifier, state và nonce: dữ liệu gắn với giao dịch đăng nhập; cần bảo vệ tính toàn vẹn và liên kết đúng giao dịch.
- Dữ liệu cá nhân, nội dung nghiệp vụ và thông tin tenant trong browser storage.
- Trạng thái CSRF, session metadata và thông tin đăng nhập của ứng dụng.

### 1.2. Các năng lực attacker cần xem xét

| Năng lực attacker | Rủi ro chính | Kiểm soát cần cân nhắc |
| --- | --- | --- |
| Chạy JavaScript trong origin qua XSS | Đọc dữ liệu trong web storage, truy cập biến runtime, gửi request thay người dùng. | Ngăn XSS, CSP, Trusted Types, output encoding, giảm quyền token và thời hạn. |
| Gửi request cross-site khiến browser tự đính kèm cookie | CSRF trên các endpoint thay đổi trạng thái. | SameSite, CSRF token, kiểm tra Origin/Fetch Metadata và thiết kế request. |
| Kiểm soát một dependency hoặc script bên thứ ba | Đọc DOM, token trong runtime hoặc dữ liệu ứng dụng. | Giảm third-party script, pin/version review, CSP, Subresource Integrity khi phù hợp. |
| Có quyền truy cập profile/browser storage của thiết bị | Đọc dữ liệu persistent, cookie không được bảo vệ hoặc backup. | Bảo vệ thiết bị, profile, OS account và giảm dữ liệu lưu lâu dài. |
| Kiểm soát extension có quyền rộng | Đọc hoặc thao tác trang và dữ liệu tùy quyền extension. | Khuyến nghị profile sạch, quản trị extension trên thiết bị doanh nghiệp. |
| Có khả năng quan sát URL, history, referrer hoặc log | Lộ token/code nếu credential xuất hiện trong URL hoặc telemetry. | Không đưa token vào URL; redaction và giới hạn log. |
| Kiểm soát mạng không mã hóa hoặc endpoint giả | Đánh cắp/sửa credential khi truyền. | HTTPS, kiểm tra issuer/endpoint, HSTS và xác minh chứng thư. |

Không phải mọi attacker đều có thể vượt qua sandbox của browser hoặc đọc mọi dữ liệu. Tuy vậy, nếu attacker đã thực thi JavaScript cùng origin, nhiều cơ chế lưu trữ phía client không thể ngăn attacker sử dụng quyền của phiên đang mở. Vì vậy, cần kết hợp phòng chống XSS với giới hạn quyền, thời hạn và khả năng thu hồi.

### 1.3. Hai câu hỏi quyết định kiến trúc

1. Ứng dụng có cần JavaScript phía browser trực tiếp cầm access token để gọi API không?
2. Có thể giữ OAuth token ở backend và để browser chỉ dùng session cookie không?

Nếu câu trả lời thứ hai là có, BFF thường giúp thu hẹp bề mặt lộ token. Nếu SPA phải gọi API trực tiếp, cần chọn cách giữ token giảm thời gian tồn tại và bảo vệ runtime, đồng thời hiểu rõ XSS vẫn có thể thực hiện request thay người dùng.

## 2. Bộ nhớ JavaScript (in-memory storage)

In-memory storage là giữ token trong biến, module state hoặc bộ nhớ ứng dụng khi trang đang chạy. Token không được ghi chủ động vào localStorage, sessionStorage hoặc IndexedDB.

### 2.1. Ưu điểm

- Token thường mất khi tab/app context bị đóng hoặc tải lại trang.
- Không tự động tồn tại lâu qua lần khởi động browser như localStorage.
- Không được browser tự động gửi theo mọi request cùng domain như cookie.
- Có thể giảm thời gian token tồn tại trên thiết bị dùng chung.
- Phù hợp với SPA cần gọi API trực tiếp nhưng muốn tránh lưu refresh token bền vững trong web storage.

### 2.2. Giới hạn

- XSS vẫn có thể đọc biến hoặc gọi API bằng token trong runtime.
- XSS không cần lấy token ra ngoài nếu chỉ cần gửi request từ trang bị xâm nhập.
- Reload trang có thể làm mất token và yêu cầu lấy lại phiên.
- Nhiều tab không tự chia sẻ trạng thái token; phải có cơ chế phối hợp an toàn.
- Một số thư viện hoặc công cụ debug có thể vô tình ghi token vào log hoặc snapshot.

In-memory storage giảm tính bền vững của credential nhưng không phải vùng bảo mật cách ly khỏi JavaScript cùng origin. Nếu attacker chạy được mã trong ứng dụng, họ thường có thể sử dụng quyền của ứng dụng trong thời gian mã độc còn chạy.

### 2.3. Khi nào phù hợp?

Phù hợp với SPA cần gọi API trực tiếp, không cần giữ token sau khi tab đóng và có thể chấp nhận đăng nhập/lấy token lại khi reload. Cần có chiến lược refresh được kiểm soát, chẳng hạn single-flight refresh và rotation theo khả năng AS. Tránh lưu refresh token dài hạn trong biến global có thể bị mọi module truy cập tùy tiện.

## 3. sessionStorage

sessionStorage lưu dữ liệu theo origin và browsing context (thường là tab). Dữ liệu tồn tại qua reload trong tab đó và thường bị xóa khi tab/window đóng. JavaScript cùng origin có thể đọc và ghi.

### 3.1. Ưu điểm

- Trạng thái thường tách theo tab, giảm chia sẻ ngoài ý muốn giữa các tab độc lập.
- Dữ liệu không tồn tại lâu như localStorage sau khi tab đóng.
- Có thể hữu ích cho trạng thái giao dịch tạm thời hoặc dữ liệu không nhạy cảm gắn với tab.

### 3.2. Rủi ro

- XSS cùng origin có thể đọc toàn bộ giá trị sessionStorage mà ứng dụng lưu.
- Không có thuộc tính HttpOnly để ngăn JavaScript đọc token.
- Dữ liệu có thể tồn tại qua reload, vì vậy không phải bộ nhớ chỉ tồn tại trong một request.
- Cơ chế mở tab mới hoặc duplicate tab có thể sao chép trạng thái ban đầu tùy hành vi browser.
- Không nên dựa vào sessionStorage như một ranh giới bảo mật giữa các ứng dụng cùng origin.

sessionStorage không tự chống CSRF theo cách cookie không tự chống XSS. Vì JavaScript phải đọc token để thêm Authorization header, XSS có thể lấy token hoặc gửi request thay người dùng.

## 4. localStorage

localStorage lưu dữ liệu persistent theo origin. Dữ liệu thường còn sau khi đóng/mở browser và được chia sẻ giữa các tab cùng origin.

### 4.1. Rủi ro với token

- JavaScript cùng origin có thể đọc token trực tiếp.
- XSS có thể lấy access token/refresh token và gửi ra ngoài.
- Token có thể tồn tại lâu trên thiết bị dùng chung hoặc profile browser không được khóa.
- Nhiều tab có thể cùng refresh một token và tạo race condition nếu không phối hợp.
- Dữ liệu có thể bị sao lưu, đồng bộ hoặc khôi phục theo chính sách browser/profile.

localStorage không có cờ HttpOnly. Không có cách đặt token vào localStorage rồi yêu cầu browser ngăn JavaScript cùng origin đọc nó. Mã hóa token bằng khóa nằm trong cùng JavaScript bundle cũng không tạo được ranh giới đáng tin cậy trước XSS, vì attacker có thể lấy khóa hoặc gọi logic giải mã.

### 4.2. Khi nào nên tránh?

Tránh lưu refresh token hoặc credential có tuổi thọ dài trong localStorage, đặc biệt với ứng dụng chứa dữ liệu nhạy cảm. Nếu vẫn lưu dữ liệu phiên persistent vì yêu cầu sản phẩm, cần đánh giá rủi ro XSS, profile browser, thiết bị dùng chung, logout, backup và thời gian thu hồi. Ưu tiên lưu dữ liệu không nhạy cảm; cân nhắc BFF hoặc secure backend session khi có thể.

## 5. IndexedDB và các kho persistent phía browser

IndexedDB là cơ sở dữ liệu bất đồng bộ theo origin, có thể lưu lượng dữ liệu lớn và tồn tại qua nhiều lần mở browser. Nó không phải kho bí mật trước JavaScript cùng origin.

| Đặc điểm | IndexedDB |
| --- | --- |
| API | Bất đồng bộ, phù hợp dữ liệu có cấu trúc. |
| Phạm vi | Origin và browser profile. |
| Thời gian tồn tại | Persistent cho đến khi bị xóa, eviction hoặc profile bị xóa. |
| Truy cập từ JavaScript | Có; script cùng origin có thể đọc dữ liệu mà ứng dụng được phép truy cập. |
| Bảo vệ token khỏi XSS | Không; XSS có thể gọi IndexedDB API hoặc logic ứng dụng để lấy token. |

IndexedDB có thể hữu ích cho dữ liệu offline đã được thiết kế để lưu phía client, nhưng không nên được gọi là “secure token vault”. Mã hóa dữ liệu trước khi lưu chỉ có giá trị khi khóa được bảo vệ ngoài vùng JavaScript mà attacker kiểm soát; nếu khóa và dữ liệu cùng truy cập được từ runtime, XSS vẫn có thể sử dụng chúng.

## 6. Cookie: browser tự động gửi credential

Cookie có hành vi khác web storage: browser tự động gửi cookie phù hợp theo domain/path và chính sách SameSite khi request được tạo. Đây là lợi thế cho session cookie, nhưng cũng tạo bề mặt CSRF.

### 6.1. Thuộc tính cookie quan trọng

| Thuộc tính | Tác dụng | Lưu ý |
| --- | --- | --- |
| **Secure** | Chỉ gửi cookie qua kết nối HTTPS. | Bật cho cookie phiên production. |
| **HttpOnly** | Ngăn JavaScript đọc cookie qua document.cookie. | Không ngăn XSS thực hiện request mà browser tự đính kèm cookie. |
| **SameSite=Strict** | Hạn chế gửi cookie trong nhiều ngữ cảnh cross-site. | Có thể ảnh hưởng luồng điều hướng từ nhà cung cấp danh tính. |
| **SameSite=Lax** | Cho phép một số điều hướng top-level an toàn, hạn chế nhiều request cross-site khác. | Thường là lựa chọn cân bằng cho session cookie; cần kiểm thử callback. |
| **SameSite=None** | Cho phép cookie trong ngữ cảnh cross-site. | Phải đi cùng Secure; cần CSRF protection mạnh và lý do kiến trúc rõ ràng. |
| **Path** | Giới hạn path mà browser gửi cookie. | Không phải ranh giới bảo mật đáng tin cậy giữa ứng dụng cùng host. |
| **Domain** | Mở rộng cookie cho domain/subdomain phù hợp. | Tránh đặt Domain rộng nếu không cần. |
| **Max-Age / Expires** | Thiết lập thời gian tồn tại. | Cookie phiên không thay thế timeout server-side. |

Ví dụ session cookie:

~~~http
Set-Cookie: __Host-app_session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Tiền tố __Host- yêu cầu cookie có Secure, Path=/ và không có Domain. Điều này giúp cookie bị giới hạn theo host. Cookie value nên là session identifier opaque, không phải access token hoặc refresh token nếu kiến trúc không có lý do và biện pháp bảo vệ riêng.

### 6.2. HttpOnly không ngăn XSS hoàn toàn

HttpOnly làm JavaScript không đọc trực tiếp được cookie. Nhưng nếu XSS chạy trong trang, attacker vẫn có thể gọi endpoint cùng origin; browser sẽ tự gửi cookie theo quy tắc cookie. Vì vậy, HttpOnly giảm khả năng đánh cắp cookie thô, nhưng không ngăn attacker thao tác phiên trong khi XSS còn hoạt động.

### 6.3. Cookie session khác cookie chứa OAuth token

Với BFF, cookie thường chứa một session ID ngẫu nhiên, không chứa OAuth token. Backend dùng session ID để tra cứu token trong kho server-side. Nếu cookie bị đánh cắp, attacker có thể chiếm phiên browser; tuy nhiên, token không cần được đưa vào JavaScript hoặc web storage.

Cookie chứa access token vẫn có thể hoạt động theo một số thiết kế, nhưng browser tự gửi nó đến domain/path phù hợp và do đó cần xử lý CSRF, audience, cookie scope và rò rỉ token. Không nên dùng cookie như cách “HttpOnly hóa” mọi token mà bỏ qua threat model.

## 7. So sánh các lựa chọn lưu trữ

| Nơi lưu | JavaScript đọc được? | Tự động gửi theo request? | Tồn tại sau reload? | Rủi ro nổi bật |
| --- | --- | --- | --- | --- |
| Bộ nhớ JavaScript | Có | Không | Thường không | XSS có thể đọc/sử dụng token runtime. |
| sessionStorage | Có | Không | Có trong tab hiện tại | XSS đọc được; tồn tại qua reload. |
| localStorage | Có | Không | Có, persistent | XSS lấy token; tồn tại lâu; chia sẻ giữa tab. |
| IndexedDB | Có | Không | Có, persistent | XSS có thể truy cập; không phải secure vault. |
| Cookie HttpOnly | Không đọc bằng JS thông thường | Có, theo cookie rules | Theo expiry/session | CSRF và session hijacking; XSS vẫn có thể dùng phiên. |
| BFF session cookie | Cookie opaque không đọc bằng JS | Có | Theo session policy | Cần CSRF protection; backend phải bảo vệ token store. |

Không có lựa chọn nào loại bỏ mọi rủi ro. Quyết định phải dựa vào việc credential được đọc bởi ai, được gửi tự động trong tình huống nào, tồn tại bao lâu và có thể thu hồi ra sao.

## 8. Kiến trúc BFF (Backend for Frontend)

BFF là backend riêng phục vụ một browser application. Browser giữ cookie session opaque; BFF giữ access token và refresh token ở server-side. Khi browser gọi API, BFF xác định session, lấy token phù hợp và gọi Resource Server.

~~~mermaid
flowchart LR
    B[Browser] -->|Cookie session opaque| F[BFF]
    F --> S[(Server-side session/token store)]
    F -->|Access token| R[Resource Server]
    R --> F
    F --> B
    A[Authorization Server / OP] <-->|Authorization Code + PKCE / token| F
~~~

### 8.1. Ưu điểm

- OAuth token không cần xuất hiện trong JavaScript runtime.
- Refresh token có thể được lưu ở secret/session store phía server.
- Browser chỉ giữ session identifier opaque, dễ thu hồi ở backend.
- Có thể áp dụng access token audience/scope theo từng downstream API.
- Giảm rủi ro token bị lấy trực tiếp qua XSS; XSS vẫn có thể thao tác ứng dụng và gửi request qua BFF khi phiên còn hoạt động.

### 8.2. Rủi ro và yêu cầu

- Cookie được browser tự gửi, vì vậy BFF cần CSRF protection cho request thay đổi trạng thái.
- Session store phải được bảo vệ, có timeout, rotation và khả năng thu hồi.
- Backend phải bảo vệ refresh token, access token, client credential và secret manager.
- Không tạo endpoint proxy tùy ý cho browser chuyển tiếp request đến URL do người dùng cung cấp; tránh SSRF và confused deputy.
- Kiểm tra quyền tại BFF và Resource Server; không coi BFF là lý do bỏ authorization.
- Xác định rõ cách logout, token revocation và đồng bộ session giữa nhiều instance.

### 8.3. Khi nào cân nhắc BFF?

BFF thường phù hợp khi dữ liệu nhạy cảm, refresh token dài hạn, ứng dụng cần kiểm soát phiên tập trung hoặc tổ chức có khả năng vận hành backend. SPA thuần có thể phù hợp khi API cần được gọi trực tiếp từ browser, nhưng cần chấp nhận token có mặt trong runtime và tăng cường bảo vệ XSS.

## 9. SPA gọi API trực tiếp

SPA là public client: người dùng có thể xem mã JavaScript và cấu hình được tải xuống browser. Không nhúng client secret dùng chung vào bundle. Với OIDC/OAuth, dùng Authorization Code Flow với PKCE; tránh Implicit Flow cho ứng dụng mới.

Một mô hình có thể dùng:

1. Tạo state, nonce và PKCE verifier/challenge cho giao dịch đăng nhập.
2. Chuyển người dùng đến authorization endpoint của issuer tin cậy.
3. Xử lý callback và kiểm tra state; xác minh ID token nếu dùng OIDC.
4. Đổi authorization code với PKCE verifier.
5. Giữ access token trong bộ nhớ nếu ứng dụng phải gọi API trực tiếp.
6. Chỉ refresh theo chính sách và cơ chế được AS hỗ trợ; đồng bộ refresh giữa tab.
7. Xóa trạng thái local khi logout và thực hiện revocation/session termination theo thiết kế.

PKCE bảo vệ authorization code khỏi bị đổi bởi bên không có verifier. State liên kết callback với giao dịch đã khởi tạo; nonce liên kết ID token với yêu cầu OIDC. Các cơ chế này không thay thế CSRF protection cho mọi endpoint của ứng dụng và không bảo vệ JavaScript khỏi XSS.

### 9.1. Refresh token trong browser

Nếu AS cấp refresh token cho public client, cần tuân thủ OAuth Security Best Current Practice: refresh token phải được ràng buộc người gửi (sender-constrained) hoặc dùng rotation với reuse detection. Cần kiểm tra hỗ trợ của AS, chính sách absolute/idle lifetime và cách xử lý đồng thời.

Tránh lưu refresh token dài hạn trong localStorage. Nếu buộc phải giữ trong browser, giảm thời gian tồn tại, bảo vệ storage/runtime, dùng rotation hoặc sender constraint theo hỗ trợ, single-flight refresh và quy trình reauthentication. BFF có thể là lựa chọn tốt hơn nếu cần giảm credential persistent phía browser.

### 9.2. Nhiều tab và đồng bộ phiên

Nhiều tab có thể cùng phát hiện access token sắp hết hạn. Nếu mỗi tab cùng refresh một refresh token đã rotation, AS có thể phát hiện reuse và thu hồi token family. Cần chọn một nơi điều phối refresh:

- BFF/server-side session quản lý một refresh token state tập trung.
- Một tab/worker điều phối và các tab khác chờ kết quả theo cơ chế đã thiết kế.
- Dùng Web Locks/BroadcastChannel hoặc cơ chế đồng bộ phù hợp nếu browser hỗ trợ.
- Không broadcast raw refresh token/access token giữa các tab chỉ để đơn giản hóa phối hợp.

Có thể broadcast sự kiện “session changed” hoặc “logout” mà không gửi credential. Mỗi tab tự xóa state và chuyển sang màn hình phù hợp.

## 10. XSS: rủi ro chung của mọi JavaScript-accessible storage

Cross-Site Scripting (XSS) xảy ra khi attacker khiến mã JavaScript không đáng tin chạy trong origin của ứng dụng. Khi đó attacker có thể truy cập DOM, gọi API, đọc web storage và sử dụng các API mà trang được phép dùng.

### 10.1. Các nguồn XSS thường gặp

- Render dữ liệu người dùng như HTML mà không encode/sanitize đúng cách.
- Dùng DOM sink nguy hiểm với dữ liệu không tin cậy.
- Template hoặc markdown renderer cấu hình sai.
- Dependency, analytics hoặc script bên thứ ba bị xâm nhập.
- Nội dung rich text/URL không được kiểm tra.
- CSP quá rộng hoặc cho phép inline/eval tùy tiện.

### 10.2. Biện pháp giảm XSS

- Contextual output encoding cho HTML, attribute, URL, JavaScript và CSS.
- Tránh đưa dữ liệu không tin cậy vào HTML parser/DOM sink nguy hiểm.
- Sanitize HTML theo allowlist khi thật sự cần rich text.
- Dùng Content Security Policy với nonce/hash; tránh unsafe-inline và unsafe-eval nếu có thể.
- Dùng Trusted Types ở browser hỗ trợ để kiểm soát DOM injection sink.
- Hạn chế script bên thứ ba, rà soát quyền và cập nhật dependency.
- Không đặt token trong global variable có thể truy cập rộng hơn nhu cầu.
- Không log token hoặc expose qua error page, debug panel, telemetry.
- Dùng access token scope/audience hẹp và thời hạn phù hợp để giảm tác động.

Không có CSP hay output encoding nào biến localStorage thành kho bí mật. Phòng chống XSS là lớp bảo vệ chính cho mọi dữ liệu mà JavaScript có thể truy cập.

### 10.3. HttpOnly cookie khi có XSS

HttpOnly có thể ngăn attacker đọc cookie session trực tiếp qua JavaScript, nhưng attacker vẫn có thể gửi request từ trang đã bị xâm nhập. Nếu ứng dụng có thao tác nhạy cảm, cần xác thực lại/step-up, CSRF protection và kiểm soát policy phía server. Không coi HttpOnly là giải pháp thay thế phòng chống XSS.

## 11. CSRF: rủi ro đặc trưng của cookie

Cross-Site Request Forgery (CSRF) lợi dụng việc browser tự động gửi cookie trong request đến website đích. Nếu người dùng đã đăng nhập, một trang độc hại có thể khiến browser gửi request đến ứng dụng mà người dùng không chủ động thực hiện.

### 11.1. Các biện pháp phòng chống

- Đặt SameSite phù hợp; ưu tiên Lax/Strict nếu luồng ứng dụng cho phép.
- Dùng CSRF token cho request thay đổi trạng thái khi cookie được dùng làm credential.
- Kiểm tra Origin hoặc Referer theo allowlist cho endpoint nhạy cảm.
- Dùng Fetch Metadata headers như một lớp tín hiệu bổ sung nếu phù hợp.
- Không thực hiện thay đổi trạng thái qua GET.
- Cấu hình CORS chính xác; không phản chiếu origin tùy ý.
- Với credentialed cross-origin request, chỉ cho phép origin tin cậy và hiểu rõ SameSite=None.
- Xác minh CSRF token ở server; không chỉ ẩn nút hoặc dựa vào JavaScript.

### 11.2. CORS không phải CSRF protection

CORS kiểm soát việc JavaScript từ origin khác có được đọc response hay không và một số request có cần preflight. CORS không ngăn mọi cross-site request được gửi; form submission và một số request đơn giản có thể vẫn đến server. Vì vậy, không thể thay CSRF token bằng cách chỉ cấu hình CORS.

### 11.3. SameSite có giới hạn

SameSite dựa trên khái niệm site, không hoàn toàn tương đương origin. Các subdomain cùng site có thể nằm trong cùng ngữ cảnh site nhưng vẫn thuộc các ứng dụng khác nhau. Nếu có subdomain không tin cậy hoặc nội dung do người dùng kiểm soát, SameSite một mình có thể không đủ. Kiểm tra Origin, CSRF token và thiết kế domain vẫn quan trọng.

## 12. OAuth/OIDC redirect và bảo vệ state

Trong browser login, cần bảo vệ giao dịch redirect:

- State ngẫu nhiên, không đoán được, gắn với phiên/giao dịch đã khởi tạo và kiểm tra khi callback.
- PKCE verifier được giữ bí mật trong client context; authorization code chỉ đổi được khi có verifier phù hợp.
- OIDC nonce được kiểm tra trong ID token nếu đã gửi trong authentication request.
- Redirect URI phải khớp đăng ký và không trở thành open redirect.
- Không ghi authorization code, state, verifier, token hoặc callback URL nhạy cảm vào log/analytics.
- Làm sạch URL callback sau khi xử lý để giảm khả năng credential xuất hiện trong history/referrer.

State, nonce và PKCE giải quyết các rủi ro khác nhau trong luồng authorization. Chúng không thay thế CSRF token cho các thao tác ứng dụng thông thường như cập nhật hồ sơ, tạo giao dịch hoặc xóa tài nguyên.

## 13. Token trong URL, history và referrer

Không đặt access token, refresh token hoặc ID token trong query string hay fragment của URL. URL có thể xuất hiện trong:

- Browser history và bookmark.
- Server/proxy access log.
- Analytics và error tracking.
- Header Referer khi điều hướng/tải tài nguyên theo chính sách browser.
- Screenshot, clipboard, support transcript hoặc link được chia sẻ.

Authorization Code Flow với PKCE tránh đưa access token trực tiếp vào redirect URL như cách dùng Implicit Flow cũ. Authorization code vẫn là credential tạm thời; callback cần xử lý nhanh, kiểm tra state/PKCE và tránh log. Có thể dùng Referrer-Policy phù hợp, chẳng hạn no-referrer hoặc chính sách giới hạn referrer, cùng việc xóa query nhạy cảm khỏi URL sau callback.

## 14. Service worker và browser extension

Service worker có thể xử lý request trong scope của origin và giữ trạng thái/cache theo thiết kế. Nó không phải secure enclave. Nếu mã service worker hoặc script cùng origin bị xâm nhập, attacker có thể quan sát request, cache hoặc thao tác credential mà ứng dụng cấp quyền.

Các nguyên tắc:

- Không lưu refresh token vào Cache Storage.
- Không cache response nhạy cảm nếu không có chính sách rõ ràng.
- Bảo vệ script service worker khỏi XSS/supply-chain compromise.
- Giới hạn scope và cập nhật service worker có kiểm soát.
- Xóa cache nhạy cảm khi logout hoặc khi phiên bị thu hồi.
- Không dùng service worker như một nơi lưu bí mật mà JavaScript khác không thể truy cập.

Browser extension có thể có quyền rộng tùy permission mà người dùng cấp. Ứng dụng web không kiểm soát được mọi extension trên thiết bị. Với môi trường doanh nghiệp, có thể quản lý extension bằng policy thiết bị; với người dùng phổ thông, cần giảm thời gian và quyền của token để hạn chế tác động khi profile bị xâm nhập.

## 15. Logout và xóa credential phía browser

Logout phải xử lý cả trạng thái local và server-side:

1. Gửi logout request đến backend nếu dùng BFF/session cookie.
2. Backend vô hiệu hóa RP session và thu hồi refresh token/grant theo chính sách.
3. Browser xóa cookie bằng Set-Cookie có cùng name/path/domain phù hợp; với HttpOnly cookie, JavaScript không thể tự xóa trực tiếp.
4. SPA xóa access token/ID token khỏi bộ nhớ và mọi storage mà ứng dụng đã dùng.
5. Dừng refresh loop, request nền và worker liên quan.
6. Broadcast sự kiện logout cho các tab khác mà không phát tán token.
7. Điều hướng đến trang logout/OP logout nếu người dùng chọn kết thúc SSO.

Xóa token ở browser không làm token đã sao chép nơi khác mất hiệu lực. Thu hồi refresh token không nhất thiết làm JWT access token đã phát hành mất hiệu lực tức thì nếu Resource Server chỉ xác minh chữ ký offline. Cần access token lifetime ngắn, introspection, denylist hoặc cơ chế trạng thái nếu có yêu cầu thu hồi nhanh.

## 16. Lựa chọn theo tình huống

| Tình huống | Kiến trúc thường phù hợp | Điểm cần đánh giá |
| --- | --- | --- |
| Ứng dụng nghiệp vụ nhạy cảm, có backend | BFF + HttpOnly session cookie | CSRF, server-side token store, session lifecycle và vận hành backend. |
| SPA gọi API trực tiếp, phiên ngắn | Access token in-memory | XSS, refresh strategy, reload, multi-tab coordination. |
| Ứng dụng browser cần hoạt động offline | Lưu dữ liệu offline không nhạy cảm; tránh giữ refresh token persistent nếu không cần | XSS, profile device, encryption key lifecycle và đồng bộ dữ liệu. |
| Kiosk/máy dùng chung | Phiên ngắn, in-memory hoặc BFF, idle timeout chặt | Logout tự động, xóa dữ liệu và không giữ token persistent. |
| Ứng dụng quản trị | BFF hoặc backend session có kiểm soát mạnh | Step-up authentication, CSRF, audit và thời hạn ngắn. |
| SPA có refresh token dài hạn | Cân nhắc chuyển BFF; nếu giữ ở browser cần sender constraint/rotation và kiểm soát XSS nghiêm | Reuse detection, race condition, storage và revocation. |

Không có bảng lựa chọn thay cho threat model. Một SPA có thể an toàn hơn một BFF triển khai sai; một BFF có thể giảm rủi ro token theft nhưng vẫn dễ bị CSRF hoặc session hijacking nếu cookie và server-side session cấu hình kém.

## 17. Ví dụ kiến trúc: BFF giữ token

Một cổng nhân sự cần gọi API hồ sơ và API lương. Browser không cần biết access token của hai API. BFF giữ token theo session và chỉ trả dữ liệu được phép:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant P as Profile API
    participant S as Payroll API

    U->>B: Mở cổng nhân sự
    B->>F: Yêu cầu đăng nhập
    F->>AS: Authorization Code Flow + PKCE
    AS-->>F: Authorization code
    F->>AS: Đổi code và xác minh phản hồi OIDC
    AS-->>F: Access token / refresh token / ID token
    F-->>B: Set-Cookie session opaque (HttpOnly, Secure)
    B->>F: GET hồ sơ với cookie
    F->>F: Xác minh session và policy
    F->>P: Gọi Profile API bằng access token
    P-->>F: Hồ sơ được phép
    F-->>B: Chỉ trả dữ liệu cần thiết
    B->>F: GET thông tin lương với cookie
    F->>F: Kiểm tra quyền nhạy cảm/step-up
    F->>S: Gọi Payroll API bằng token phù hợp
    S-->>F: Dữ liệu theo policy
    F-->>B: Trả response được phép
~~~

Trong mô hình này, browser vẫn cần CSRF protection vì cookie được gửi tự động. XSS vẫn có thể gọi BFF thay người dùng trong phiên đang mở, nên ứng dụng vẫn cần phòng chống XSS và authorization server-side. Lợi ích là OAuth token không nằm trong localStorage/sessionStorage hay JavaScript runtime thông thường.

## 18. Ví dụ kiến trúc: SPA giữ access token trong bộ nhớ

Một SPA nội bộ gọi API trực tiếp và không cần duy trì phiên qua lần đóng tab. Client dùng Authorization Code Flow với PKCE, xác minh OIDC response, giữ access token trong bộ nhớ và không lưu refresh token persistent.

~~~mermaid
flowchart TD
    A[Browser SPA] --> B[Authorization Code + PKCE]
    B --> C[Authorization Server]
    C --> D[Token response]
    D --> E[Access token in-memory]
    E --> F[API request với Authorization Bearer]
    F --> G[Resource Server xác minh token và policy]
    G --> H[Response]
    H --> A
    I[XSS prevention: CSP, encoding, Trusted Types, dependency review] --> A
    J[Short token lifetime + refresh coordination] --> E
~~~

Nếu ứng dụng cần refresh token, phải đánh giá rotation/sender constraint, concurrency giữa tab và xử lý timeout. Khi reload, token trong bộ nhớ mất; ứng dụng có thể cần authorization lại hoặc một cơ chế cấp token mới được AS hỗ trợ. Không khắc phục reload bằng cách tự động chuyển refresh token sang localStorage mà chưa đánh giá rủi ro.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi localStorage là kho bí mật | XSS đọc được access/refresh token và gửi ra ngoài. | Tránh lưu credential dài hạn; cân nhắc BFF hoặc in-memory. |
| Coi sessionStorage an toàn trước XSS | Script cùng origin vẫn đọc được dữ liệu. | Phòng chống XSS; không dựa vào storage API làm ranh giới bảo mật. |
| Coi in-memory miễn nhiễm XSS | Attacker có thể đọc hoặc sử dụng token khi trang chạy. | CSP, encoding, giảm quyền/thời hạn và bảo vệ dependency. |
| Đặt access token vào cookie nhưng không chống CSRF | Browser tự gửi credential trong request cross-site. | SameSite, CSRF token, Origin/Fetch Metadata và không dùng GET thay đổi trạng thái. |
| Nghĩ HttpOnly ngăn XSS thao tác phiên | XSS vẫn có thể gọi endpoint bằng cookie tự động gửi. | Phòng chống XSS và kiểm tra authorization phía server. |
| Dùng SameSite=None mà thiếu Secure/CSRF controls | Cookie cross-site có thể bị lạm dụng. | Chỉ bật khi cần; Secure và CSRF protection đầy đủ. |
| Lưu refresh token trong IndexedDB vì “khó đọc hơn” | XSS vẫn truy cập IndexedDB cùng origin. | Không coi IndexedDB là secure vault. |
| Broadcast token giữa các tab | Credential bị lộ cho nhiều ngữ cảnh hơn cần thiết. | Chỉ broadcast trạng thái; điều phối refresh an toàn. |
| Đưa token/code vào URL | Lộ qua history, log, referrer và analytics. | Authorization Code + PKCE; không đưa token vào URL. |
| Coi PKCE là biện pháp chống mọi CSRF | Endpoint ứng dụng khác vẫn có thể bị CSRF. | Dùng state cho authorization response và CSRF token cho request ứng dụng. |
| Coi CORS là CSRF protection | Request cross-site vẫn có thể được gửi. | Kiểm tra CSRF riêng. |
| Không xóa server-side session khi logout | Cookie bị xóa nhưng session bị đánh cắp vẫn có thể hoạt động. | Vô hiệu hóa session ở backend và xóa cookie. |
| Giả định revoke refresh token làm access token JWT mất hiệu lực ngay | API có thể chấp nhận token cũ đến exp. | Dùng lifetime ngắn, introspection hoặc state check khi cần. |

## 20. Checklist triển khai

**Threat model và kiến trúc**

- [ ] Xác định tài sản cần bảo vệ: access token, refresh token, ID token, session cookie và dữ liệu ứng dụng.
- [ ] Xác định attacker có thể thực thi JavaScript cùng origin, gửi CSRF, đọc browser profile hoặc kiểm soát dependency hay không.
- [ ] Cân nhắc BFF nếu browser không cần trực tiếp giữ OAuth token.
- [ ] Không nhúng client secret vào SPA hoặc ứng dụng browser.
- [ ] Chọn nơi lưu theo thời hạn, khả năng truy cập và yêu cầu offline.

**Token và storage**

- [ ] Không lưu refresh token dài hạn trong localStorage nếu có lựa chọn an toàn hơn.
- [ ] Không coi sessionStorage/IndexedDB/in-memory là ranh giới chống XSS.
- [ ] Nếu SPA giữ token, ưu tiên in-memory và giảm scope/audience/lifetime.
- [ ] Nếu public client được cấp refresh token, dùng rotation/reuse detection hoặc sender constraint theo hỗ trợ AS.
- [ ] Không đưa access token, refresh token, ID token hoặc authorization code vào URL/log/analytics.
- [ ] Có single-flight refresh và xử lý nhiều tab.

**Cookie và CSRF**

- [ ] Session cookie dùng Secure, HttpOnly và SameSite phù hợp.
- [ ] Ưu tiên cookie host-only; cân nhắc tiền tố __Host-.
- [ ] Có CSRF token/Origin validation cho thao tác thay đổi trạng thái.
- [ ] Không thay đổi trạng thái qua GET.
- [ ] CORS chỉ cho phép origin tin cậy; không coi CORS là CSRF protection.
- [ ] Cookie xóa đúng thuộc tính và server-side session bị vô hiệu hóa khi logout.

**XSS và vận hành**

- [ ] Có contextual output encoding và sanitization theo allowlist.
- [ ] CSP dùng nonce/hash phù hợp; hạn chế inline/eval.
- [ ] Rà soát dependency, script bên thứ ba và service worker.
- [ ] Không log token, cookie, PKCE verifier, device code hoặc dữ liệu phiên nhạy cảm.
- [ ] Có timeout, session rotation, revocation và audit.
- [ ] Kiểm thử XSS, CSRF, token theft, multi-tab refresh, logout và revoke propagation.

Lựa chọn nơi lưu token phải theo threat model. Web storage và bộ nhớ JavaScript đều có thể bị mã cùng origin đọc; cookie HttpOnly giảm khả năng đọc cookie bằng JavaScript nhưng browser tự gửi cookie nên cần chống CSRF. Với ứng dụng nhạy cảm, BFF giữ OAuth token phía server và dùng cookie phiên opaque thường thu hẹp bề mặt lộ token. Dù chọn kiến trúc nào, vẫn cần phòng chống XSS, xác minh token, phân quyền server-side, giới hạn thời hạn và quy trình logout/thu hồi rõ ràng.
