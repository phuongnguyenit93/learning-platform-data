# Cookie HttpOnly, Secure và SameSite

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào ba thuộc tính cookie quan trọng khi trình duyệt lưu thông tin phiên: **HttpOnly**, **Secure** và **SameSite**. Chúng giải quyết những rủi ro khác nhau và cần được cấu hình cùng với Domain, Path, thời hạn cookie, cơ chế chống CSRF và cách ứng dụng quản lý session.

Trong kiến trúc web dùng OIDC, trình duyệt thường nhận một cookie phiên của ứng dụng sau khi đăng nhập. Cookie đó có thể chứa một session identifier ngẫu nhiên; dữ liệu phiên và token được giữ phía server. Cấu hình cookie đúng giúp giảm nguy cơ JavaScript đọc cắp session identifier, hạn chế truyền cookie qua kết nối không an toàn và kiểm soát khi trình duyệt gửi cookie trong request cross-site.

Sau bài học, người học có thể:

- Giải thích tác dụng và giới hạn của HttpOnly, Secure và SameSite.
- Chọn SameSite Strict, Lax hoặc None theo luồng điều hướng thực tế.
- Phân biệt same-site với same-origin.
- Thiết kế cookie phiên host-only, giới hạn Domain/Path và dùng cookie prefix phù hợp.
- Hiểu tác động của SameSite tới OIDC redirect và response mode form_post.
- Kết hợp cookie attributes với CSRF defense và bảo vệ XSS.
- Quản lý vòng đời cookie, session rotation, logout và kiểm thử trên browser.

Phạm vi là giao thức và kiến trúc bảo mật web tổng quát, áp dụng cho SPA, BFF, web app và OIDC client. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Cookie được trình duyệt xử lý như thế nào?

Cookie là dữ liệu nhỏ mà server yêu cầu browser lưu và gửi lại trong những request phù hợp. Server phát cookie bằng header Set-Cookie; browser gửi các cookie đủ điều kiện trong header Cookie.

Ví dụ server tạo cookie phiên:

    Set-Cookie: app_session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

Trong request tiếp theo, browser có thể gửi:

    Cookie: app_session=RANDOM_OPAQUE_VALUE

Cookie có thể được dùng cho:

- Session identifier để liên kết request với phiên đăng nhập phía server.
- Tùy chọn giao diện hoặc ngôn ngữ.
- Trạng thái tạm thời phục vụ một quy trình.
- Một số credential theo thiết kế bảo mật của ứng dụng.

Với phiên đăng nhập, nên ưu tiên cookie chứa một giá trị opaque, ngẫu nhiên, khó đoán; server tra cứu session state tương ứng trong kho lưu trữ. Không nên nhúng access token, refresh token hoặc dữ liệu hồ sơ nhạy cảm vào cookie chỉ vì cookie được đánh dấu HttpOnly.

Cookie không tự chứng minh người dùng đã đăng nhập. Server phải xác minh session identifier, trạng thái phiên, thời hạn, quyền và các điều kiện liên quan trước khi xử lý request.

## 3. HttpOnly: hạn chế JavaScript đọc cookie

Thuộc tính **HttpOnly** yêu cầu browser không cho các API JavaScript thông thường truy cập cookie đó, chẳng hạn document.cookie.

Ví dụ:

    Set-Cookie: app_session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

### 3.1. HttpOnly bảo vệ điều gì?

Nếu trang bị lỗi Cross-Site Scripting (XSS), script độc hại chạy trong origin của ứng dụng thường không thể đọc trực tiếp giá trị cookie HttpOnly qua document.cookie. Điều này làm giảm khả năng kẻ tấn công lấy session identifier rồi mang sang máy khác sử dụng.

Với cookie phiên đăng nhập, HttpOnly là thuộc tính nên bật. Nó đặc biệt hữu ích khi browser tự gửi cookie theo quy tắc cookie, còn JavaScript không cần đọc giá trị cookie để thực hiện request.

### 3.2. HttpOnly không ngăn XSS thực hiện hành động

HttpOnly không ngăn script độc hại chạy trong trang gửi request tới ứng dụng. Browser vẫn có thể tự đính kèm cookie HttpOnly vào request phù hợp, kể cả request được tạo bằng fetch hoặc XMLHttpRequest.

Vì vậy, XSS vẫn có thể:

- Đọc nội dung trang mà người dùng đang xem.
- Gửi request thay mặt người dùng trong phiên hiện tại.
- Thay đổi dữ liệu mà người dùng có quyền thay đổi.
- Đọc response mà script cùng origin được phép truy cập.
- Thực hiện hành động nghiệp vụ nếu server không có kiểm soát bổ sung.

HttpOnly giảm nguy cơ đánh cắp cookie trực tiếp; nó không thay thế việc phòng chống XSS bằng output encoding, sanitization, Content Security Policy, kiểm soát dependency và các biện pháp phù hợp khác.

### 3.3. Khi nào JavaScript cần đọc cookie?

Một số thiết kế dùng cookie chứa CSRF token không phải credential phiên và cho phép JavaScript đọc token đó để gửi trong header riêng. Khi áp dụng mô hình này, cookie CSRF có thể không đặt HttpOnly, nhưng phải được thiết kế riêng, không chứa session identifier hoặc access token.

Không bỏ HttpOnly khỏi cookie đăng nhập chỉ để JavaScript có thể đọc session ID. Nếu ứng dụng cần trạng thái đăng nhập trong giao diện, hãy cung cấp thông tin tối thiểu qua endpoint server-side hoặc state ứng dụng không chứa credential.

## 4. Secure: chỉ gửi cookie qua kết nối an toàn

Thuộc tính **Secure** yêu cầu browser chỉ gửi cookie qua kết nối an toàn, thông thường là HTTPS.

Ví dụ:

    Set-Cookie: app_session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

Không có Secure, cookie có thể bị gửi qua HTTP trong những tình huống phù hợp với quy tắc browser. Kẻ tấn công có khả năng quan sát hoặc can thiệp mạng có thể tìm cách lấy session identifier nếu ứng dụng cho phép truyền cookie qua kết nối không mã hóa.

### 4.1. Secure cần đi cùng HTTPS toàn bộ

Ứng dụng cần:

- Chuyển hướng HTTP sang HTTPS ở biên phù hợp.
- Dùng HTTPS cho mọi trang và endpoint nhận cookie phiên.
- Cấu hình HSTS sau khi xác nhận toàn bộ domain và subdomain liên quan đã hỗ trợ HTTPS.
- Tránh nội dung hỗn hợp và endpoint đăng nhập/logout qua HTTP.
- Bảo đảm reverse proxy/load balancer truyền thông tin scheme chính xác tới ứng dụng.

Secure không mã hóa nội dung cookie trong kho browser và không bảo vệ cookie khỏi mã độc hoặc extension có quyền cao trên thiết bị. Nó cũng không thay thế TLS certificate validation.

### 4.2. Secure không phải cơ chế xác thực server

Secure quyết định browser có gửi cookie qua kết nối an toàn hay không. Browser vẫn cần xác minh chứng thư TLS và hostname. Ứng dụng không được coi việc cookie có Secure là bằng chứng request đến từ đúng người dùng hoặc đúng server.

## 5. SameSite: kiểm soát gửi cookie trong request cross-site

Thuộc tính **SameSite** kiểm soát việc browser gửi cookie khi request được khởi tạo từ một site khác. Mục đích quan trọng là giảm một số kiểu Cross-Site Request Forgery (CSRF), vì browser có thể tự động gửi cookie đăng nhập tới website đích.

Ba giá trị thường dùng:

- **Strict:** browser chỉ gửi cookie trong ngữ cảnh same-site.
- **Lax:** browser cho phép cookie trong same-site và một số điều hướng top-level cross-site an toàn, thường là GET.
- **None:** cho phép cookie trong ngữ cảnh cross-site, nhưng cookie phải có Secure.

Nếu không khai báo SameSite, browser hiện đại thường áp dụng mặc định tương đương Lax, nhưng chi tiết có thể khác theo browser và chính sách tương thích. Cookie phiên nhạy cảm nên khai báo rõ thuộc tính thay vì phụ thuộc mặc định.

## 6. Same-site khác same-origin

Same-origin xét scheme, host và port. Same-site dựa trên scheme và registrable domain theo quy tắc site của browser; port không tạo site riêng. Vì vậy hai origin có thể khác nhau nhưng vẫn cùng site.

Ví dụ:

| URL | Quan hệ |
|---|---|
| https://app.example.com | Origin của ứng dụng |
| https://api.example.com | Khác origin nhưng thường cùng site với app.example.com |
| https://login.example.net | Khác site |
| http://app.example.com | Khác scheme; schemeful same-site xem là site khác với HTTPS |

SameSite không phải chính sách CORS và không quyết định JavaScript có được đọc response hay không. CORS kiểm soát quyền truy cập response giữa origin; SameSite điều khiển việc gửi cookie theo ngữ cảnh site. Hai cơ chế giải quyết vấn đề khác nhau.

## 7. SameSite=Strict

Strict là chế độ hạn chế nhất. Browser không gửi cookie trong request được khởi tạo từ site khác, kể cả khi người dùng bấm link từ một website ngoài để đi tới ứng dụng.

Phù hợp khi:

- Cookie dùng cho khu vực nhạy cảm và ứng dụng không cần giữ trạng thái ngay trong lần điều hướng từ site khác.
- Luồng nghiệp vụ có thể yêu cầu người dùng mở ứng dụng từ một trang cùng site trước.
- Ứng dụng đã kiểm thử kỹ tác động tới đăng nhập liên kết và các callback.

Hạn chế:

- Người dùng bấm link từ email hoặc website khác có thể vào ứng dụng ở trạng thái chưa đăng nhập trong request đầu tiên.
- Luồng OIDC quay từ OP về RP có thể không gửi cookie phiên/correlation cookie cần thiết.
- Một số luồng thanh toán, liên kết hoặc tích hợp ngoài có thể bị gián đoạn.

Strict không phải lựa chọn mặc định tốt cho mọi OIDC RP. Chọn nó sau khi kiểm thử tất cả luồng điều hướng cross-site.

## 8. SameSite=Lax

Lax thường là lựa chọn cân bằng cho cookie phiên ứng dụng web. Browser gửi cookie trong same-site request và cho phép cookie trong một số điều hướng top-level cross-site bằng phương thức an toàn, thường là GET.

Ví dụ: người dùng đang ở website tìm kiếm và bấm link GET tới https://app.example.com. Browser có thể gửi cookie Lax trong điều hướng top-level này.

Cookie Lax thường phù hợp với OIDC Authorization Code Flow dùng response mode query: OP điều hướng browser về redirect URI của RP bằng top-level GET với authorization code và state. Cookie phiên/correlation cookie có thể được gửi trong tình huống này nếu các điều kiện browser phù hợp.

Tuy nhiên, Lax thường không gửi cookie trong cross-site POST. Điều này quan trọng với OIDC response_mode=form_post, nơi OP gửi authorization response bằng một form POST từ site của OP tới RP.

Một số browser từng có hành vi tương thích đặc biệt với cookie mặc định không khai báo SameSite và mới được tạo. Không dựa vào ngoại lệ hoặc grace period này làm yêu cầu bảo mật.

## 9. SameSite=None

None cho phép browser gửi cookie trong ngữ cảnh cross-site theo các điều kiện cookie khác. Cookie có SameSite=None phải đồng thời có Secure.

Ví dụ:

    Set-Cookie: oidc_transaction=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=None; Max-Age=300

Có thể cần None cho một cookie giao dịch ngắn hạn khi OIDC response được gửi bằng cross-site POST (form_post), hoặc cho một số tích hợp iframe/cross-site đã được thiết kế rõ ràng.

### 9.1. None làm tăng yêu cầu chống CSRF

Cookie None có thể được gửi trong nhiều ngữ cảnh cross-site hơn. Nếu cookie đó xác thực request hoặc gắn với trạng thái nhạy cảm, ứng dụng cần CSRF protection phù hợp:

- Synchronizer token hoặc signed double-submit token theo mô hình phù hợp.
- Kiểm tra Origin và/hoặc Referer theo policy.
- Yêu cầu phương thức HTTP phù hợp cho thao tác thay đổi trạng thái.
- Không thực hiện hành động nhạy cảm chỉ dựa vào request tự động mang cookie.
- Giới hạn endpoint và dữ liệu được chấp nhận.

SameSite=None không có nghĩa là browser chắc chắn gửi cookie trong mọi môi trường. Chính sách chặn third-party cookies, tracking prevention và chế độ riêng tư của browser có thể ngăn cookie cross-site, đặc biệt trong iframe.

### 9.2. Không đổi cookie phiên chính sang None chỉ để sửa callback

Nếu callback OIDC dùng form_post không nhận được cookie Lax, không nên lập tức đổi cookie phiên chính sang None mà không đánh giá CSRF. Có thể tách cookie giao dịch ngắn hạn khỏi cookie phiên ứng dụng, hoặc chọn response mode top-level GET nếu phù hợp với OP và thiết kế.

Cookie giao dịch cần có thời hạn ngắn, giá trị ngẫu nhiên, chỉ dùng một lần và chỉ chứa reference tới transaction server-side. State, nonce và PKCE vẫn phải được kiểm tra theo OIDC/OAuth; cookie không thay thế các cơ chế đó.

## 10. Tác động của cookie tới OIDC login

Trong Authorization Code Flow, browser đi từ RP tới OP rồi quay lại redirect URI của RP. Cookie SameSite quyết định cookie RP có được gửi trong request quay về hay không.

### 10.1. Response mode query

Luồng đơn giản:

    Browser -> RP: bắt đầu đăng nhập
    RP -> Browser: chuyển tới OP
    Browser -> OP: xác thực người dùng
    OP -> Browser: redirect top-level GET tới RP callback
    Browser -> RP: GET /callback?code=...&state=...

Với điều hướng top-level GET, cookie SameSite=Lax thường được gửi. RP vẫn phải kiểm tra state, PKCE verifier, issuer và các bước đổi code/xác minh token theo giao thức.

### 10.2. Response mode form_post

Luồng form_post:

    Browser -> RP: bắt đầu đăng nhập
    RP -> Browser: chuyển tới OP
    Browser -> OP: xác thực người dùng
    OP -> Browser: trả HTML form tự submit
    Browser -> RP: POST /callback với code và state

Đây là cross-site POST từ OP tới RP. Cookie Lax thường không được gửi trong request này. Nếu RP dựa vào cookie phiên để tìm transaction đăng nhập, callback có thể thất bại.

Các hướng xử lý:

- Dùng response mode query/top-level GET nếu phù hợp với yêu cầu bảo mật và OP hỗ trợ.
- Dùng cookie correlation riêng với SameSite=None; Secure và thời hạn ngắn, sau khi đánh giá CSRF và browser compatibility.
- Lưu transaction server-side và thiết kế cơ chế đối chiếu state/nonce/PKCE phù hợp mà không dựa vào cookie phiên chính bị chặn.

Không tắt state hoặc PKCE để làm callback hoạt động. Không chấp nhận callback chỉ vì nó đến đúng URL.

### 10.3. Cookie không thay thế state, nonce hoặc PKCE

Các cơ chế có mục tiêu riêng:

| Cơ chế | Vai trò |
|---|---|
| Cookie phiên RP | Liên kết request với phiên ứng dụng |
| state | Ràng buộc authorization response với transaction do RP khởi tạo, đồng thời hỗ trợ chống CSRF trong flow |
| nonce | Ràng buộc ID token với OIDC authentication request |
| PKCE | Ràng buộc authorization code với client giữ code_verifier |
| SameSite | Hạn chế browser gửi cookie trong một số ngữ cảnh cross-site |
| CSRF token | Chứng minh request thay đổi trạng thái có token chống giả mạo theo thiết kế ứng dụng |

Không dùng một cơ chế để thay thế cơ chế khác. Một callback có cookie hợp lệ vẫn cần state và PKCE; một request có state hợp lệ vẫn cần kiểm tra phiên và các quy tắc giao thức khác.

## 11. Domain và Path: giới hạn phạm vi cookie

### 11.1. Bỏ Domain để tạo host-only cookie

Nếu không khai báo Domain, cookie là host-only và chỉ được gửi tới host đã tạo cookie. Đây thường là lựa chọn an toàn hơn cho cookie phiên.

Ví dụ, app.example.com đặt cookie không có Domain thì cookie không tự động được gửi tới api.example.com hoặc blog.example.com.

Nếu khai báo Domain=example.com, cookie có thể được gửi tới các subdomain phù hợp. Điều này mở rộng phạm vi tin cậy và làm tăng rủi ro nếu một subdomain bị chiếm quyền hoặc có ứng dụng ít tin cậy.

Không khai báo Domain rộng chỉ để chia sẻ session cookie giữa nhiều subdomain. Nếu các ứng dụng cần chia sẻ trạng thái, hãy thiết kế cơ chế SSO/session riêng thay vì mở rộng cookie đăng nhập cho toàn bộ domain.

### 11.2. Path không phải ranh giới bảo mật

Path giới hạn những URL mà browser gửi cookie tới, nhưng không nên xem Path là ranh giới bảo mật giữa các ứng dụng cùng host. Ứng dụng cùng origin có thể có nhiều cách tiếp cận dữ liệu hoặc endpoint khác nhau.

Đặt Path=/ cho cookie phiên toàn ứng dụng. Nếu cần cookie riêng cho một ứng dụng con, hãy tách session và host phù hợp; không dựa vào Path để cô lập các thành phần không tin cậy.

## 12. Cookie prefix __Host- và __Secure-

Browser hiện đại hỗ trợ một số prefix giúp áp dụng ràng buộc cookie mạnh hơn.

### 12.1. __Host-

Cookie bắt đầu bằng __Host- phải đáp ứng các điều kiện:

- Có thuộc tính Secure.
- Có Path=/.
- Không có thuộc tính Domain.

Ví dụ:

    Set-Cookie: __Host-app_session=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

Prefix này giúp cookie được gắn với host đã đặt nó và ngăn subdomain đặt cookie cùng tên với phạm vi Domain rộng trong browser hỗ trợ quy tắc prefix.

### 12.2. __Secure-

Cookie bắt đầu bằng __Secure- phải có thuộc tính Secure. Prefix này hữu ích để thể hiện cookie chỉ được đặt qua ngữ cảnh secure, nhưng không ràng buộc host-only và Path=/ như __Host-.

Nếu phù hợp với cấu trúc ứng dụng, ưu tiên __Host- cho cookie phiên bảo mật. Cần kiểm thử hỗ trợ của browser và không coi prefix thay thế HttpOnly, SameSite hoặc session validation.

## 13. Cấu hình cookie phiên tham khảo

Với web app/BFF dùng session server-side, một cấu hình thường gặp:

    Set-Cookie: __Host-app_session=OPAQUE_RANDOM_SESSION_ID;
      Path=/;
      Secure;
      HttpOnly;
      SameSite=Lax;
      Max-Age=1800

Ý nghĩa:

- OPAQUE_RANDOM_SESSION_ID không chứa thông tin người dùng và không thể đoán.
- Secure giới hạn việc gửi cookie qua HTTPS.
- HttpOnly ngăn JavaScript đọc trực tiếp session cookie.
- SameSite=Lax giảm một số request CSRF mà vẫn hỗ trợ điều hướng top-level GET.
- Path=/ áp dụng cho toàn host.
- Không có Domain nên cookie host-only; prefix __Host- yêu cầu điều này.
- Max-Age giới hạn tuổi cookie ở browser; server vẫn phải áp dụng session expiry độc lập.

Thời hạn cụ thể phụ thuộc rủi ro, mức nhạy cảm và trải nghiệm ứng dụng. Không dùng cookie sống lâu để thay thế refresh-token policy hoặc session lifecycle.

Với cookie giao dịch OIDC ngắn hạn cần cross-site POST, có thể cân nhắc:

    Set-Cookie: __Secure-oidc_tx=RANDOM_TRANSACTION_REFERENCE;
      Path=/;
      Secure;
      HttpOnly;
      SameSite=None;
      Max-Age=300

Cookie giao dịch này chỉ là ví dụ. Nó phải được ràng buộc với transaction server-side, có thời hạn ngắn và không chứa token. Nếu cần prefix __Host-, phải dùng Path=/ và bỏ Domain; __Secure- không bắt buộc host-only.

## 14. CSRF: vì sao cookie tự động gửi cần được bảo vệ?

Browser tự gửi cookie khi request thỏa điều kiện domain, path, secure và SameSite. Đây là hành vi thuận tiện cho session-based authentication nhưng cũng tạo cơ hội cho CSRF.

Kịch bản:

1. Alice đăng nhập vào bank.example.com và browser giữ cookie phiên.
2. Alice mở một website do attacker kiểm soát.
3. Website đó cố gửi request tới bank.example.com.
4. Nếu browser gửi cookie và server không kiểm tra nguồn request, hành động có thể được thực hiện trong phiên của Alice.

SameSite giảm khả năng cookie được gửi cross-site, nhưng không phải lớp duy nhất:

- Dùng CSRF token cho request thay đổi trạng thái.
- Kiểm tra Origin/Referer theo chính sách.
- Dùng POST/PUT/PATCH/DELETE cho thao tác thay đổi trạng thái, không dùng GET.
- Kiểm tra Content-Type và custom header theo API contract.
- Thiết kế endpoint không thực hiện hành động chỉ vì browser tải một URL.
- Giữ SameSite ở mức chặt nhất mà luồng nghiệp vụ cho phép.

Không coi CORS là CSRF defense đầy đủ. Một số request có thể được gửi dù attacker không đọc được response.

## 15. XSS và cookie: các lớp bảo vệ bổ sung

HttpOnly làm khó việc đọc cookie bằng JavaScript, nhưng XSS vẫn có thể dùng quyền của trang. Vì vậy, bảo vệ cookie cần đi cùng bảo vệ nội dung:

- Escape/encode output theo đúng ngữ cảnh HTML, attribute, URL hoặc JavaScript.
- Sanitize HTML không tin cậy khi ứng dụng phải render rich text.
- Dùng Content Security Policy hạn chế script source và inline script theo thiết kế.
- Cân nhắc Trusted Types để giảm DOM XSS trong browser hỗ trợ.
- Kiểm soát dependency và script bên thứ ba.
- Tránh đưa token, session identifier hoặc secret vào DOM, URL và client-side logs.
- Giới hạn quyền và thời gian sống của session.

Nếu attacker đã chạy JavaScript trong origin ứng dụng, họ có thể thực hiện nhiều hành động trong quyền của người dùng ngay cả khi không đọc được cookie. Vì vậy, HttpOnly giảm hậu quả của một số kiểu đánh cắp credential, không biến XSS thành vô hại.

## 16. Vòng đời session và cookie

Cookie là phương tiện mang session identifier; server mới là nơi quyết định phiên còn hợp lệ hay không.

Khi đăng nhập thành công:

1. Xác thực người dùng qua OIDC và xác minh ID token theo đúng quy tắc.
2. Tạo session identifier mới, ngẫu nhiên, khó đoán.
3. Không giữ session ID trước đăng nhập nếu có nguy cơ session fixation.
4. Lưu session state phía server và gắn với subject/issuer/client phù hợp.
5. Phát cookie với Secure, HttpOnly, SameSite và phạm vi Domain/Path phù hợp.

Trong thời gian sử dụng:

- Kiểm tra session state phía server ở mỗi request cần xác thực.
- Áp dụng idle timeout và absolute lifetime.
- Xoay session ID sau thay đổi quyền hoặc sự kiện bảo mật quan trọng.
- Có thể yêu cầu xác thực lại cho hành động nhạy cảm.
- Không tin dữ liệu user/role do browser tự gửi.

Khi logout:

1. Invalidate session record phía server.
2. Thu hồi refresh token hoặc token liên quan theo policy.
3. Xóa cookie bằng Set-Cookie có cùng tên, Domain/Path và các thuộc tính phù hợp.
4. Không dựa riêng vào việc browser đóng hoặc cookie hết hạn.

Ví dụ xóa cookie host-only:

    Set-Cookie: __Host-app_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax

Cookie deletion cần khớp phạm vi cookie đã tạo. Nếu cookie cũ có Domain hoặc Path khác, cần xử lý đúng cookie đó; việc đặt cookie mới với Path khác không xóa cookie cũ.

## 17. SPA, BFF và lựa chọn nơi giữ token

### 17.1. SPA giữ token trong browser

SPA có thể giữ access token trong memory và gửi token bằng Authorization header. Trong mô hình này, API không nhất thiết dùng cookie phiên để xác thực request, nhưng ứng dụng vẫn có thể có cookie cho các mục đích khác.

Nếu SPA lưu access token hoặc refresh token trong storage có thể đọc bằng JavaScript, XSS có thể lấy token. HttpOnly không bảo vệ token nằm trong localStorage hoặc JavaScript memory.

### 17.2. BFF giữ token server-side

BFF thực hiện OIDC flow, giữ access token/refresh token phía server và tạo session cookie cho browser. Browser chỉ cần cookie phiên opaque:

    Browser -- cookie HttpOnly/Secure/SameSite --> BFF
    BFF -- access token --> Resource API

Ưu điểm:

- JavaScript không cần đọc refresh token.
- Token được giữ trong môi trường server-side có thể kiểm soát.
- Cookie có thể dùng HttpOnly và host-only.
- BFF có thể quản lý refresh rotation, session invalidation và logout tập trung.

Cookie authentication vẫn tự động được browser gửi, nên BFF cần CSRF protection. SameSite là một lớp bổ sung, không thay thế kiểm tra CSRF cho thao tác nhạy cảm.

### 17.3. Chọn cookie theo luồng, không theo thói quen

Không có một cấu hình SameSite phù hợp cho mọi ứng dụng. Cần lập danh sách luồng:

- Điều hướng top-level GET từ OP về RP.
- Callback OIDC bằng cross-site POST.
- API same-site giữa subdomain.
- Iframe hoặc tích hợp third-party.
- Logout redirect và front-channel logout.
- Form thanh toán hoặc callback từ nhà cung cấp ngoài.

Sau đó chọn Strict/Lax/None cho từng cookie cụ thể. Có thể dùng cookie phiên chính Lax và cookie transaction ngắn hạn None; không nhất thiết phải đặt tất cả cookie cùng một giá trị.

## 18. Lỗi cấu hình thường gặp

| Lỗi | Rủi ro hoặc triệu chứng | Cách xử lý |
|---|---|---|
| Cookie phiên không có Secure | Có thể bị gửi qua HTTP | Chỉ phục vụ HTTPS và bật Secure |
| Cookie phiên không có HttpOnly | Script có thể đọc session identifier | Bật HttpOnly; phòng XSS độc lập |
| SameSite=None nhưng thiếu Secure | Browser hiện đại có thể từ chối cookie | Kết hợp None; Secure |
| Dùng Strict cho mọi cookie | Callback hoặc điều hướng từ ngoài có thể mất cookie | Kiểm thử luồng OIDC; cân nhắc Lax hoặc cookie transaction riêng |
| Dùng Lax với callback form_post | Cookie không được gửi trong cross-site POST | Dùng response mode phù hợp hoặc cookie transaction None; Secure |
| Không khai báo SameSite | Hành vi phụ thuộc mặc định browser | Khai báo rõ theo mục đích cookie |
| Domain=example.com cho mọi session | Cookie được chia sẻ tới nhiều subdomain | Bỏ Domain để tạo host-only cookie nếu có thể |
| Coi Path là ranh giới bảo mật | Ứng dụng cùng host vẫn có thể có rủi ro tương tác | Tách host/session; không dựa vào Path để cô lập |
| Dùng cookie đọc được bằng JS làm session credential | XSS có thể lấy credential | Dùng cookie HttpOnly hoặc BFF |
| Chỉ xóa cookie mà không revoke session server-side | Cookie bị sao chép vẫn có thể được dùng | Invalidate session record |
| Chỉ dựa vào SameSite chống CSRF | Một số luồng same-site hoặc browser behavior vẫn có thể tạo rủi ro | CSRF token và Origin checks |
| Đổi cookie phiên sang None để sửa mọi callback | Tăng bề mặt CSRF | Chỉ mở cross-site cho cookie transaction cần thiết |
| Cho rằng HttpOnly chặn mọi hành vi XSS | Script vẫn có thể gửi request trong phiên | Phòng XSS và giới hạn quyền session |

## 19. Checklist kiểm tra cookie

- [ ] Cookie phiên có Secure.
- [ ] Cookie phiên có HttpOnly.
- [ ] SameSite được khai báo rõ và phù hợp với các luồng browser thực tế.
- [ ] Cookie phiên dùng host-only bằng cách bỏ Domain nếu không cần chia sẻ subdomain.
- [ ] Path được đặt phù hợp; không coi Path là ranh giới bảo mật.
- [ ] Cân nhắc prefix __Host- cho cookie phiên host-only.
- [ ] SameSite=None luôn đi cùng Secure.
- [ ] Cookie giao dịch cross-site có thời hạn ngắn và không chứa token.
- [ ] OIDC callback GET và form_post đã được kiểm thử riêng.
- [ ] state, nonce và PKCE được xác minh độc lập với cookie.
- [ ] CSRF token/Origin checks được dùng cho thao tác thay đổi trạng thái khi phù hợp.
- [ ] XSS defense được triển khai; không dựa riêng vào HttpOnly.
- [ ] Session ID được tạo mới sau đăng nhập và sự kiện cần xoay vòng.
- [ ] Server có idle timeout, absolute lifetime và session invalidation.
- [ ] Logout xóa cookie đúng Domain/Path và vô hiệu hóa session phía server.
- [ ] Không ghi cookie hoặc session identifier nguyên vẹn vào log.
- [ ] Kiểm thử trên browser và cấu hình privacy/tracking prevention mà người dùng mục tiêu sử dụng.

## 20. Bài tập thực hành

1. Một cookie đăng nhập có Secure và HttpOnly nhưng không có SameSite. Phân tích hành vi browser có thể áp dụng và cách làm cấu hình rõ ràng hơn.
2. Một SPA dùng OIDC response_mode=form_post, nhưng cookie phiên có SameSite=Lax. Giải thích vì sao callback có thể không tìm thấy transaction và đưa ra hai cách thiết kế.
3. Một nhóm đặt Domain=example.com để chia sẻ cookie giữa app.example.com và blog.example.com. Phân tích rủi ro khi blog là ứng dụng ít tin cậy.
4. Một trang có XSS nhưng session cookie là HttpOnly. Nêu những hành động attacker vẫn có thể thực hiện và biện pháp bổ sung.
5. Một API thay đổi địa chỉ giao hàng bằng GET. Phân tích rủi ro CSRF dù cookie có SameSite=Lax.
6. Thiết kế cookie phiên dùng prefix __Host- và giải thích từng thuộc tính.
7. Sau logout, browser đã xóa cookie nhưng session store vẫn giữ session active. Mô tả cách kẻ tấn công có thể lợi dụng bản sao cookie.
8. So sánh SPA tự giữ token với BFF dùng cookie phiên HttpOnly/Secure/SameSite. Nêu trade-off về CSRF, XSS và vận hành token.

## 21. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Cookie | Dữ liệu browser lưu và gửi lại theo các quy tắc cookie |
| Set-Cookie | HTTP response header dùng để tạo/cập nhật cookie |
| HttpOnly | Ngăn JavaScript thông thường đọc cookie |
| Secure | Chỉ gửi cookie qua kết nối an toàn |
| SameSite | Kiểm soát gửi cookie trong ngữ cảnh same-site/cross-site |
| Strict | Chế độ SameSite hạn chế nhất |
| Lax | Cho phép same-site và một số top-level cross-site safe navigation |
| None | Cho phép cross-site theo policy browser; phải có Secure |
| Host-only cookie | Cookie không có Domain, chỉ áp dụng cho host tạo nó |
| Domain | Phạm vi host/subdomain được phép nhận cookie |
| Path | Phạm vi đường dẫn request gửi cookie; không phải ranh giới bảo mật |
| __Host- | Cookie prefix yêu cầu Secure, Path=/ và không có Domain |
| __Secure- | Cookie prefix yêu cầu Secure |
| CSRF | Tấn công lợi dụng browser tự gửi credential để giả mạo request |
| XSS | Chèn và thực thi script không tin cậy trong origin ứng dụng |
| BFF | Backend for Frontend, giữ token phía server và phục vụ browser |
| Session fixation | Tấn công lợi dụng session identifier bị giữ nguyên qua thời điểm đăng nhập |

HttpOnly, Secure và SameSite bảo vệ các khía cạnh khác nhau của cookie. HttpOnly hạn chế JavaScript đọc credential; Secure yêu cầu truyền qua kết nối an toàn; SameSite giảm việc cookie tự động đi theo request cross-site. Cấu hình tốt cần thêm host-only scope, session lifecycle, CSRF defense và phòng XSS. Với OIDC, hãy kiểm thử riêng callback GET và form_post, giữ state/nonce/PKCE đúng vai trò và chỉ mở cross-site cho cookie thực sự cần thiết.
