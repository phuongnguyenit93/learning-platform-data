# XSS có thể dẫn đến đánh cắp session và thao tác thay người dùng

Cross-site scripting (XSS) cho phép mã JavaScript không tin cậy chạy trong origin của ứng dụng trên trình duyệt nạn nhân. Khi điều đó xảy ra, mã độc có thể quan sát nội dung mà trang được phép đọc, truy cập dữ liệu mà JavaScript có thể nhìn thấy và gửi request tới API cùng origin bằng phiên đăng nhập hiện tại. Tùy cách ứng dụng lưu thông tin xác thực, XSS có thể đánh cắp session credential hoặc sử dụng phiên của nạn nhân để thực hiện thao tác thay họ.

Cần phân biệt hai hậu quả. **Đánh cắp session** xảy ra khi mã độc lấy được cookie hoặc token có thể dùng để xác thực ở nơi khác. **Session riding** xảy ra khi mã độc không cần biết giá trị session; nó lợi dụng trình duyệt đang đăng nhập để gửi các request được xác thực. Thuộc tính HttpOnly có thể ngăn JavaScript đọc cookie, nhưng không ngăn script cùng origin sử dụng trình duyệt để gọi API bằng cookie đó.

Do đó, bảo vệ session cần nhiều lớp: ngăn XSS tại điểm nhận và hiển thị dữ liệu, giảm khả năng đọc credential, giới hạn thời gian và phạm vi phiên, kiểm tra authorization ở server cho từng hành động, và có khả năng thu hồi phiên khi xảy ra sự cố.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích cách XSS chạy trong origin của ứng dụng và tác động tới dữ liệu, credential cùng phiên đăng nhập.
- Phân biệt đánh cắp session token với session riding khi cookie có HttpOnly.
- Hiểu vai trò và giới hạn của Secure, HttpOnly, SameSite, CSRF token, CSP và Trusted Types.
- Chọn cách lưu session và access token phù hợp, tránh để bearer secret trong nơi JavaScript không tin cậy có thể đọc.
- Thiết kế session lifecycle có rotation, timeout, logout và revoke phía server.
- Bảo vệ API bằng authentication, authorization theo tài nguyên và xác nhận bổ sung cho thao tác nhạy cảm.
- Lập kế hoạch phát hiện, ứng phó và kiểm thử khi có XSS ảnh hưởng tới session.

## 1. XSS chạy trong origin của ứng dụng

Trình duyệt áp dụng same-origin policy để giới hạn việc một origin đọc dữ liệu của origin khác. Origin thường được xác định bởi scheme, host và port. Khi XSS thực thi trong trang của ứng dụng, script được chạy với origin của trang đó. Vì vậy, nó có thể sử dụng nhiều quyền mà JavaScript hợp lệ của ứng dụng có, tùy sandbox và chính sách trình duyệt.

Một đoạn script không tin cậy chạy trong origin có thể:

- Đọc nội dung DOM mà trang hiện tại có quyền truy cập.
- Đọc dữ liệu hiển thị, thông tin hồ sơ, nội dung trang và các giá trị trong form.
- Đọc token hoặc credential được lưu trong nơi JavaScript truy cập được.
- Gửi request tới API cùng origin và đọc response mà trang được phép đọc.
- Thay đổi giao diện, thay link hoặc form, và gây nhầm lẫn cho người dùng.
- Theo dõi dữ liệu người dùng nhập vào các trường mà trang có thể quan sát.
- Thực hiện thao tác bằng quyền của phiên hiện tại nếu API cho phép actor đó.

XSS không tự động vượt qua mọi ranh giới bảo mật. Nó không biến người dùng thành quản trị viên nếu server thực thi authorization đúng. Tuy nhiên, script có thể hành động với quyền hiện có của nạn nhân, và quyền của nhân viên quản trị hoặc người dùng có quyền cao có thể khiến tác động nghiêm trọng hơn.

### Vì sao cùng origin quan trọng

Nếu một trang tại origin của ứng dụng chứa script không tin cậy, trình duyệt không coi script đó là một website bên ngoài đang cố truy cập ứng dụng. Script đang chạy trong ngữ cảnh trang được tin cậy. CORS thường không ngăn script gọi API cùng origin; same-origin request vốn được phép theo mô hình trình duyệt.

Đây là lý do XSS có thể làm suy yếu nhiều biện pháp bảo vệ vốn giả định rằng mã JavaScript chạy trong trang là mã của ứng dụng. Ngăn dữ liệu biến thành mã thực thi vẫn là lớp phòng thủ chính.

## 2. Hai con đường: đánh cắp credential và session riding

| Hậu quả | Điều kiện thường gặp | Tác động |
|---|---|---|
| Đánh cắp session credential | Cookie không có HttpOnly, token trong localStorage/sessionStorage hoặc credential khác JavaScript đọc được | Kẻ tấn công có thể mang credential sang môi trường khác cho tới khi credential hết hạn hoặc bị thu hồi |
| Session riding | Trình duyệt đang có phiên hợp lệ; script XSS chạy trong origin và có thể gửi request phù hợp | Hành động được thực hiện từ trình duyệt nạn nhân mà không cần đọc giá trị cookie |
| Đọc dữ liệu theo quyền phiên | API trả dữ liệu mà actor hiện tại được phép xem | Nội dung response có thể bị đọc và chuyển ra ngoài |
| Giả mạo giao diện | Script có thể sửa DOM hoặc nội dung trang | Nạn nhân có thể bị dẫn dụ nhập thông tin hoặc xác nhận hành động sai |

Hai con đường có thể xảy ra đồng thời. Việc ngăn đọc cookie giảm khả năng lấy credential để dùng ở nơi khác, nhưng không loại bỏ khả năng script sử dụng phiên đang hoạt động trong trình duyệt.

### Minh họa session riding

Giả sử người dùng đã đăng nhập và trình duyệt có session cookie hợp lệ. Một trang ứng dụng có lỗ hổng XSS khiến script không tin cậy chạy trong origin đó. Khi script gửi request cùng origin tới API, trình duyệt có thể tự đính kèm cookie nếu các thuộc tính cookie và quy tắc request cho phép.

Server nhận được request có thông tin xác thực hợp lệ. Nếu endpoint chỉ kiểm tra phiên đăng nhập mà không kiểm tra quyền của actor đối với tài nguyên và hành động cụ thể, script có thể thực hiện hành động ngoài ý muốn trong phạm vi phiên.

Điểm cần sửa là cả XSS và authorization của API. Chỉ che giấu cookie khỏi JavaScript không đủ để ngăn mọi thao tác thay người dùng.

## 3. Session credential là bearer secret

Session ID và access token thường hoạt động như bearer credential: bên nào sở hữu giá trị hợp lệ có thể sử dụng nó trong phạm vi và thời hạn được cấp. Nếu credential bị lộ, hệ thống khó phân biệt request của kẻ tấn công với request của người dùng hợp lệ chỉ dựa trên giá trị đó.

Vì vậy:

- Sinh session ID bằng nguồn ngẫu nhiên mật mã có entropy phù hợp.
- Không mã hóa thông tin cá nhân, role hoặc quyền vào session ID.
- Không đưa session ID hoặc access token vào URL, query, fragment, log hoặc analytics.
- Không trả credential trong response JSON nếu browser không cần đọc nó.
- Giới hạn scope, audience và thời hạn của access token.
- Có cơ chế revoke hoặc vô hiệu hóa session phía server.
- Bảo vệ nơi lưu trữ và đường truyền của session store.

Một session ID khó đoán không thay thế authorization. Nếu người dùng có quyền đọc một tài liệu, việc biết ID của tài liệu khác không được phép mở rộng quyền đó.

## 4. Cookie: HttpOnly, Secure và SameSite

Cookie là cách phổ biến để duy trì phiên đăng nhập trên web. Các thuộc tính cookie giảm một số rủi ro nhưng có vai trò khác nhau.

### HttpOnly

HttpOnly khiến JavaScript phía client không thể đọc giá trị cookie qua API như document.cookie. Đây là lớp bảo vệ quan trọng để giảm khả năng XSS lấy trực tiếp session cookie.

Tuy nhiên, HttpOnly **không ngăn trình duyệt gửi cookie** trong request phù hợp. Một script chạy cùng origin vẫn có thể gọi endpoint mà browser tự đính kèm cookie. Vì vậy, HttpOnly bảo vệ tính bí mật của cookie trước JavaScript, nhưng không bảo vệ tính toàn vẹn của mọi thao tác được xác thực bằng cookie.

### Secure

Secure yêu cầu cookie chỉ được gửi qua kết nối HTTPS. Nó giúp tránh gửi cookie qua HTTP không mã hóa. Ứng dụng nên dùng HTTPS toàn bộ, bật HSTS phù hợp và tránh nội dung hỗn hợp có thể làm giảm an toàn của trang.

Secure không ngăn JavaScript cùng origin sử dụng request qua HTTPS.

### SameSite

SameSite kiểm soát việc cookie được gửi trong một số ngữ cảnh request cross-site:

- Strict hạn chế cookie trong hầu hết điều hướng cross-site.
- Lax cho phép một số điều hướng top-level an toàn theo quy tắc trình duyệt.
- None cho phép gửi trong ngữ cảnh cross-site và yêu cầu Secure.

SameSite giúp giảm CSRF từ website bên ngoài. XSS chạy trong chính origin của ứng dụng tạo ra request same-origin, vì vậy SameSite không phải biện pháp ngăn session riding do XSS.

### Domain, Path và prefix

Nếu không cần chia sẻ cookie cho subdomain, tránh đặt Domain rộng. Cookie host-only giới hạn phạm vi host tạo cookie. Path nên được cấu hình theo phạm vi ứng dụng cần dùng, nhưng Path không phải ranh giới bảo mật thay thế authorization.

Prefix __Host- có thể tăng tính chặt chẽ cho cookie phiên trong trình duyệt hỗ trợ: cookie phải có Secure, Path=/ và không có Domain. Ví dụ cấu hình:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

RANDOM_SESSION_ID là giá trị ngẫu nhiên do server tạo; ví dụ không phải credential thật. Nếu kiến trúc cần cookie cross-site, phải đánh giá SameSite=None; Secure và các biện pháp CSRF tương ứng.

## 5. Không lưu bearer token ở nơi XSS dễ đọc

### localStorage và sessionStorage

JavaScript của trang có thể đọc localStorage và sessionStorage. Nếu access token được lưu ở đó, XSS có thể đọc và gửi token ra ngoài. sessionStorage có phạm vi tab và vòng đời khác localStorage, nhưng vẫn có thể truy cập bởi script chạy trong cùng origin.

Không coi sessionStorage an toàn trước XSS chỉ vì dữ liệu biến mất khi tab đóng. Trong lúc phiên còn hoạt động, script có thể đọc giá trị.

### JavaScript memory

Giữ token trong bộ nhớ JavaScript có thể giảm việc credential tồn tại lâu trong storage bền vững. Tuy nhiên, khi XSS đang chạy trong cùng context, nó vẫn có thể tương tác với ứng dụng, gọi API hoặc truy cập dữ liệu mà mã trang có thể sử dụng. In-memory storage không phải biện pháp chống XSS.

### Backend-for-Frontend (BFF)

Một kiến trúc BFF có thể giữ access token ở server. Browser chỉ giữ session cookie HttpOnly, Secure và SameSite phù hợp; frontend gọi BFF, BFF xác thực session rồi gọi API phía sau bằng credential server-side.

Lợi ích là access token của dịch vụ không phải xuất hiện trong JavaScript hoặc browser storage. Nhưng XSS vẫn có thể sử dụng browser session để gọi BFF trong phạm vi mà người dùng có quyền. Vì vậy, BFF giảm rủi ro đánh cắp token dài hạn nhưng không thay thế ngăn XSS, CSRF protection và authorization.

### Không đặt token trong URL

Token trong query hoặc fragment có thể rò rỉ qua browser history, clipboard, screenshot, referrer, log hoặc telemetry. Fragment không được gửi trong HTTP request thông thường, nhưng JavaScript trên trang vẫn có thể đọc được. Không coi fragment là kho bí mật.

## 6. Session lifecycle: tạo mới, rotation và thu hồi

Session cần có vòng đời rõ ràng. Một phiên cũ hoặc không bị thu hồi có thể tiếp tục được sử dụng sau khi người dùng đổi mật khẩu, đăng xuất hoặc báo cáo sự cố.

### Rotation

Tạo session ID mới khi:

- Người dùng đăng nhập thành công.
- Người dùng nâng quyền hoặc chuyển sang vùng chức năng nhạy cảm.
- Hoàn tất xác minh danh tính hoặc step-up authentication.
- Thực hiện thay đổi bảo mật quan trọng theo policy.

Rotation giúp giảm session fixation và giới hạn việc tiếp tục dùng một session ID được cấp trước khi xác thực hoặc trước khi quyền thay đổi. Khi rotation, vô hiệu hóa session ID cũ theo đúng luồng; không để cả hai phiên tồn tại vô thời hạn nếu không có chủ đích.

### Timeout

Kết hợp:

- **Idle timeout:** hết hạn sau một khoảng không hoạt động.
- **Absolute lifetime:** hết hạn sau tổng thời gian tối đa, kể cả khi có hoạt động liên tục.
- **Reauthentication:** yêu cầu xác thực lại trước hành động nhạy cảm hoặc khi tín hiệu rủi ro thay đổi.

Thời hạn cần phù hợp với mức độ nhạy cảm, trải nghiệm và chính sách tổ chức. Phiên quản trị hoặc phiên xử lý dữ liệu nhạy cảm thường cần giới hạn chặt hơn phiên đọc thông tin công khai.

### Logout và revoke

Logout nên vô hiệu hóa session ở server, đồng thời xóa cookie phía client bằng các thuộc tính phù hợp. Chỉ xóa cookie trên browser không đảm bảo credential đã bị thu hồi ở server hoặc các bản sao token khác đã hết hiệu lực.

Hệ thống nên hỗ trợ:

- Revoke một session cụ thể.
- Revoke toàn bộ session của một tài khoản khi có sự cố.
- Thu hồi refresh token và access token theo cơ chế của hệ thống.
- Theo dõi các thiết bị/phiên đang hoạt động để người dùng có thể kết thúc phiên đáng ngờ.
- Xử lý việc đổi mật khẩu, mất thiết bị hoặc thay đổi vai trò theo policy revoke.

## 7. Authorization phải được kiểm tra ở server cho từng hành động

XSS có thể sử dụng phiên hợp lệ, nhưng không nên được phép biến phiên đó thành quyền vô hạn. Server phải kiểm tra:

1. Actor đã được xác thực chưa?
2. Actor có quyền thực hiện hành động này không?
3. Tài nguyên có thuộc đúng user, tenant hoặc nhóm được phép không?
4. Trạng thái nghiệp vụ có cho phép hành động không?
5. Thao tác có cần xác nhận bổ sung không?

Không dựa vào việc nút bị ẩn trên giao diện hoặc route không xuất hiện trong menu. Script có thể tự gửi request tới endpoint mà UI không hiển thị. Mọi API cần thực thi authorization độc lập.

### Kiểm tra object-level authorization

Ví dụ pseudocode:

~~~text
actor = authenticateSession(request)
documentId = parseDocumentId(request.path)
document = loadDocumentWithinActorScope(documentId, actor.tenantId)

if document is null:
    return notFound()

authorize(actor, "update", document)
validateAllowedChanges(request.body)
applyChanges(document, validatedChanges)
save(document)
~~~

Mỗi request phải kiểm tra quyền trên đúng tài nguyên. Không chỉ kiểm tra người dùng có role "member" hay đã đăng nhập. Với multi-tenant, ràng buộc truy vấn và policy vào tenant của actor.

### Giới hạn tác động của endpoint

- Dùng allowlist field cho thao tác cập nhật.
- Không cho client gửi role, owner, tenant hoặc permission để tự gán.
- Áp dụng rate limit và giới hạn khối lượng thao tác.
- Với thao tác nhạy cảm, yêu cầu xác nhận lại mật khẩu, MFA hoặc step-up theo risk.
- Ghi audit event cho hành động quan trọng.
- Có thể áp dụng approval hoặc xác nhận ngoài kênh cho giao dịch có rủi ro cao.

Các lớp này không làm XSS biến mất, nhưng hạn chế mức thiệt hại nếu một lỗ hổng script vẫn xảy ra.

## 8. CSRF và XSS là hai vấn đề khác nhau

CSRF khai thác việc trình duyệt tự gửi credential trong request do một site khác khởi tạo. XSS đưa script vào chính origin của ứng dụng. Hai vấn đề có thể cùng tồn tại nhưng cần biện pháp riêng.

| Kiểm soát | CSRF | XSS |
|---|---|---|
| SameSite cookie | Giảm một số request cross-site | Không ngăn script same-origin dùng phiên |
| CSRF token | Xác minh request đến từ luồng ứng dụng dự kiến | Script XSS có thể đọc token nếu token nằm trong DOM/response hoặc gọi luồng hợp lệ |
| Origin/Referer validation | Có thể bổ sung kiểm tra nguồn request | Không phân biệt script hợp lệ với script XSS cùng origin |
| HttpOnly | Không phải kiểm soát CSRF chính | Ngăn đọc cookie bằng JavaScript, nhưng không ngăn session riding |
| Output encoding và sanitizer | Không thay CSRF token | Là kiểm soát cốt lõi để ngăn XSS tại sink |

Vẫn cần CSRF protection cho ứng dụng dùng cookie: SameSite phù hợp, token CSRF hoặc kiểm tra Origin/Referer theo kiến trúc. Tuy nhiên, không tuyên bố CSRF token có thể bảo vệ ứng dụng khi attacker đã thực thi JavaScript trong origin. Trong trường hợp đó, script có thể có quyền tương tác với giao diện và dữ liệu mà mã ứng dụng có.

## 9. Ngăn XSS tại nguồn và tại sink

Bảo vệ session bắt đầu từ việc ngăn script không tin cậy được thực thi.

### Output encoding theo ngữ cảnh

- HTML text: dùng template auto-escaping hoặc textContent.
- HTML attribute: dùng template engine encode đúng attribute và đặt giá trị trong dấu nháy.
- JavaScript: tránh nội suy input vào inline script; truyền dữ liệu qua JSON an toàn hoặc API.
- URL: parse, kiểm tra scheme/host/path và encode từng component.
- CSS: không cho input quyết định CSS syntax; dùng class/token và allowlist.
- Rich text: dùng sanitizer allowlist được duy trì khi sản phẩm thực sự cần HTML.

Một chuỗi đã validation vẫn có thể gây XSS nếu được đưa vào sai context. Không dùng một hàm escape chung cho mọi sink.

### DOM API và unsafe sink

Ưu tiên textContent, createTextNode, createElement và API có semantics rõ. Tránh đưa chuỗi không tin cậy vào innerHTML, outerHTML, document.write, eval hoặc các API diễn giải chuỗi thành mã. Nếu cần rich HTML, sanitizer phải được cấu hình theo tính năng và cập nhật thường xuyên.

### CSP và Trusted Types

Content Security Policy có thể giới hạn script bằng nonce/hash, giảm quyền inline và hạn chế nguồn script. Trusted Types trên browser hỗ trợ có thể kiểm soát một số DOM XSS sink bằng cách yêu cầu dữ liệu qua policy đã định nghĩa.

CSP và Trusted Types là defense in depth. Một script được cấp nonce vẫn có thể xử lý dữ liệu không an toàn nếu ứng dụng nội suy input vào mã. Cần sửa nguồn dữ liệu và sink, không dựa vào CSP để hợp thức hóa code injection.

## 10. Phát hiện và xử lý khi nghi ngờ XSS đã ảnh hưởng session

Khi có bằng chứng script không tin cậy đã thực thi trong origin, hãy xem các session đang hoạt động và dữ liệu mà script có thể truy cập là có nguy cơ.

Quy trình ứng phó nên gồm:

1. **Khoanh vùng lỗ hổng:** xác định endpoint, template, component hoặc dependency tạo ra XSS; tạm vô hiệu hóa tính năng hoặc đường hiển thị nếu cần.
2. **Khắc phục nguồn thực thi:** vá output encoding, loại bỏ unsafe sink, cập nhật sanitizer hoặc dependency và triển khai CSP phù hợp.
3. **Thu hồi session:** revoke các session có nguy cơ, refresh token và credential liên quan theo phạm vi ảnh hưởng; yêu cầu người dùng đăng nhập lại khi cần.
4. **Đánh giá dữ liệu:** xác định loại dữ liệu mà trang có thể đọc và API mà actor có thể gọi; đánh giá cả tài khoản đặc quyền.
5. **Rà soát hành động:** kiểm tra audit log, hành động bất thường, thay đổi thông tin tài khoản, giao dịch và việc tạo token mới.
6. **Bảo vệ bí mật:** rotate secret phía server nếu chúng có thể bị lộ; không chỉ đổi session cookie nếu credential dài hạn đã bị truy cập.
7. **Thông báo và hỗ trợ:** thông báo cho nhóm vận hành và người dùng bị ảnh hưởng theo quy trình ứng phó của tổ chức.
8. **Kiểm thử hồi quy:** thêm test cho payload/context gây lỗi và xác minh session đã bị revoke thực sự.

Không ghi raw session ID hoặc access token vào log để điều tra. Dùng request ID, account ID nội bộ phù hợp, session correlation ID riêng và audit event không chứa bearer secret.

## 11. Ví dụ kiểm soát cookie và API

### Cookie phiên

Một response có thể thiết lập cookie phiên như sau:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Server lưu mapping giữa session ID và actor ở session store. Khi nhận request, server tra session, kiểm tra trạng thái, thời hạn và actor. Không mã hóa role vào cookie rồi tin nguyên giá trị do client gửi lại; nếu dùng token có chữ ký, vẫn phải kiểm tra issuer, audience, expiry, revocation strategy và authorization.

### API cập nhật tài nguyên

~~~text
actor = authenticateSession(request)
input = validateUpdateSchema(request.body)

resource = loadResourceWithinTenant(
    request.route.resourceId,
    actor.tenantId
)

authorize(actor, "update", resource)

if requiresStepUp(resource, input):
    requireRecentAuthentication(actor)

applyOnlyAllowedFields(resource, input)
recordAuditEvent(actor, "resource.updated", resource.id)
save(resource)
~~~

Ví dụ thể hiện các lớp: xác thực session, validate schema, truy vấn trong tenant, authorization, step-up khi cần, allowlist field và audit. Một request được xác thực không đồng nghĩa mọi hành động đều được phép.

## 12. Kiểm thử bảo vệ session trước XSS

Kiểm thử nên bao phủ cả khả năng thực thi script và tác động lên session.

### Kiểm thử XSS

- Stored XSS: dữ liệu lưu trữ được hiển thị ở trang hồ sơ, bình luận, quản trị và email preview.
- Reflected XSS: tham số request được đưa trở lại response.
- DOM XSS: fragment, query hoặc dữ liệu API được đưa vào DOM qua sink nguy hiểm.
- Context: HTML text, attribute, JavaScript, URL và CSS.
- Rich text: sanitizer chỉ cho phép tag/attribute/scheme theo tính năng.
- CSP/Trusted Types: browser nhận đúng policy và vi phạm được ghi nhận.

Dùng môi trường test và dữ liệu giả; xác minh script thử nghiệm không thể đọc hoặc thay đổi dữ liệu ngoài phạm vi dự kiến.

### Kiểm thử session và cookie

- Cookie phiên có HttpOnly, Secure và SameSite theo policy.
- Cookie không có Domain rộng nếu không cần; prefix __Host- được cấu hình đúng nếu dùng.
- Session ID thay đổi sau đăng nhập và thay đổi quyền quan trọng.
- Logout vô hiệu hóa session ở server.
- Revoke một session hoặc toàn bộ session làm credential cũ không còn dùng được.
- Token không xuất hiện trong URL, log, analytics hoặc browser storage không cần thiết.
- Session có idle timeout và absolute lifetime.
- XSS test không thể đọc cookie HttpOnly; đồng thời test xác nhận API vẫn yêu cầu authorization cho từng hành động.

### Kiểm thử authorization và hành động nhạy cảm

- Đổi resource ID không cho phép truy cập tài nguyên tenant khác.
- API từ chối field owner, role hoặc permission ngoài schema.
- Hành động nhạy cảm yêu cầu step-up theo policy.
- CSRF protection hoạt động với request cross-site, nhưng test không giả định CSRF token ngăn được XSS cùng origin.
- Audit log ghi actor, hành động, tài nguyên và kết quả mà không ghi bearer secret.

## 13. Lỗi thường gặp và cách xử lý

| Quan niệm hoặc cách làm | Vì sao không đủ | Cách xử lý |
|---|---|---|
| HttpOnly ngăn mọi tác động của XSS | Chỉ ngăn JavaScript đọc cookie; script vẫn có thể dùng browser session | Ngăn XSS, kiểm tra authorization và revoke session khi cần |
| SameSite ngăn XSS | SameSite chủ yếu kiểm soát cookie trong ngữ cảnh cross-site | Xử lý XSS tại source/sink và bảo vệ API |
| CSRF token ngăn mọi request do XSS | Script cùng origin có thể tương tác với token hoặc luồng ứng dụng | Giữ CSRF protection nhưng không coi đó là XSS defense |
| Token trong localStorage tiện và an toàn | JavaScript cùng origin có thể đọc token | Ưu tiên BFF/server-side token storage khi phù hợp |
| Chỉ đổi cookie phía browser khi logout | Session phía server hoặc refresh token có thể vẫn hợp lệ | Revoke phía server và xóa cookie |
| Chỉ kiểm tra role lúc đăng nhập | Quyền tài nguyên và trạng thái có thể thay đổi theo request | Authorization theo hành động và object ở server |
| CSP là biện pháp sửa XSS | Script được tin cậy vẫn có thể xử lý input nguy hiểm | Output encoding, DOM API, sanitizer và CSP |
| XSS luôn lấy được cookie | HttpOnly có thể chặn đọc cookie; tác động phụ thuộc cách lưu credential | Phân biệt credential theft với session riding |
| Session riding đồng nghĩa vượt quyền server | API có thể và phải kiểm tra quyền độc lập | Kiểm tra actor, tenant, resource và business rule |
| Log session ID để điều tra | Log có thể trở thành nơi lộ bearer secret | Dùng correlation ID và audit event không chứa token |

## 14. Checklist thiết kế và code review

- [ ] Xác định mọi điểm nhận dữ liệu và sink có thể dẫn tới stored, reflected hoặc DOM XSS.
- [ ] Output encoding được chọn theo HTML, attribute, JavaScript, URL hoặc CSS context.
- [ ] Rich text dùng sanitizer allowlist; unsafe DOM sink được loại bỏ hoặc kiểm soát.
- [ ] Cookie phiên có HttpOnly, Secure và SameSite phù hợp.
- [ ] Cookie không dùng Domain rộng khi không cần; cân nhắc prefix __Host-.
- [ ] Session ID và access token không nằm trong URL, log hoặc storage JavaScript đọc được nếu không có lý do rõ.
- [ ] Token phía server được bảo vệ bằng scope, audience, expiry và revoke strategy.
- [ ] Session ID được rotate sau xác thực và thay đổi quyền quan trọng.
- [ ] Logout và incident response có khả năng revoke phía server.
- [ ] Có idle timeout, absolute lifetime và reauthentication theo mức rủi ro.
- [ ] Mọi API kiểm tra authorization trên actor, hành động, tài nguyên và tenant.
- [ ] Field owner, role, permission và trạng thái nội bộ không được mass-assign từ payload.
- [ ] Thao tác nhạy cảm có step-up hoặc xác nhận bổ sung theo policy.
- [ ] CSRF protection được triển khai riêng và không bị xem là biện pháp chống XSS.
- [ ] CSP nonce/hash và Trusted Types được dùng như defense in depth.
- [ ] Log và audit không chứa session ID, access token hoặc bí mật có thể phát lại.
- [ ] Có test XSS, cookie flags, rotation, logout/revoke, authorization và session riding.

## Kết luận

XSS có thể dẫn đến đánh cắp session khi script đọc được cookie hoặc token, và có thể dẫn đến thao tác thay người dùng ngay cả khi cookie có HttpOnly vì trình duyệt vẫn sử dụng phiên hiện tại cho request hợp lệ cùng origin. Hãy phân biệt credential theft với session riding, ngăn XSS bằng validation và output encoding đúng ngữ cảnh, bảo vệ cookie/token, quản lý session lifecycle, và kiểm tra authorization ở server cho từng hành động. SameSite, CSRF token, CSP và Trusted Types đều có vai trò riêng; không biện pháp nào thay thế được việc loại bỏ XSS và giới hạn quyền của phiên.
