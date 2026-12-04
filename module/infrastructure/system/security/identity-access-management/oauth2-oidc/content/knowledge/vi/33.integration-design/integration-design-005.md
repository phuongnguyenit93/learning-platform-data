# Thiết kế session và nơi lưu credential

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào thiết kế session và lựa chọn nơi lưu credential trong các kiến trúc tích hợp OAuth/OIDC. Một hệ thống có thể đồng thời có phiên đăng nhập tại OpenID Provider (OP), phiên ứng dụng tại Relying Party (RP), access token dành cho API, refresh token, phiên thiết bị và danh tính workload. Những trạng thái này có quan hệ với nhau nhưng không phải một credential duy nhất.

Thiết kế tốt phải trả lời được:

- Phiên nào đang được quản lý: phiên SSO tại OP, phiên ứng dụng tại RP hay phiên thiết bị?
- Credential nào được lưu: session identifier, access token, refresh token, private key hay client secret?
- Ai cần sử dụng credential và trong thời gian bao lâu?
- Dữ liệu nằm ở browser, thiết bị, server, database hay secret manager?
- Làm sao xoay vòng, hết hạn, thu hồi và xử lý logout?
- Nhiều instance có thể cùng xác minh và cập nhật trạng thái phiên như thế nào?

Sau bài học, người học có thể:

- Phân biệt session với access token, refresh token và ID token.
- Chọn mô hình server-side session, cookie session hoặc token-based session phù hợp.
- Thiết kế session cho web app, SPA, BFF, native mobile và service-to-service.
- Chọn nơi lưu credential theo mức độ nhạy cảm và môi trường thực thi.
- Thiết lập session rotation, idle timeout, absolute lifetime và concurrent-session policy.
- Xử lý refresh-token rotation, token revocation và logout đúng phạm vi.
- Đồng bộ session trong hệ thống nhiều instance.
- Giảm rủi ro session fixation, session hijacking, XSS, CSRF và credential leakage.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát, không phụ thuộc ngôn ngữ hoặc framework. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Session, token và credential là các khái niệm khác nhau

**Session** là trạng thái duy trì quan hệ đăng nhập hoặc tương tác giữa một chủ thể và một ứng dụng trong một khoảng thời gian. **Credential** là dữ liệu hoặc vật chứng được dùng để xác thực hoặc chứng minh quyền. **Token** là một dạng credential có cấu trúc và ngữ nghĩa theo giao thức.

Một ứng dụng OIDC thường có nhiều lớp trạng thái:

| Thành phần | Được quản lý bởi | Mục đích |
|---|---|---|
| OP SSO session | OpenID Provider | Ghi nhận người dùng đã đăng nhập tại OP |
| RP application session | Ứng dụng/Relying Party | Duy trì trạng thái đăng nhập trong ứng dụng |
| Access token | Authorization Server cấp; client sử dụng | Gọi resource server theo audience và scope |
| Refresh token | Authorization Server cấp; client lưu | Xin access token mới theo grant/policy |
| ID token | OP cấp cho OIDC client | Assertion về sự kiện xác thực và subject |
| Device session | Ứng dụng hoặc dịch vụ quản lý thiết bị | Quản lý một lần cài đặt hoặc thiết bị cụ thể |
| Workload identity/credential | Nền tảng workload và authorization server | Xác thực dịch vụ hoặc workload |

Các trạng thái có thể kết thúc ở thời điểm khác nhau. Người dùng logout khỏi RP không nhất thiết đã logout khỏi OP. Thu hồi refresh token không nhất thiết vô hiệu hóa ngay JWT access token đã phát hành. Xóa cookie khỏi browser cũng không tự xóa session record phía server.

Vì vậy, cần xác định rõ phạm vi mỗi thao tác logout, revoke và expiry.

## 3. Không dùng ID token làm session credential cho API

ID token chứng minh một sự kiện xác thực OIDC cho client có audience phù hợp. Nó không phải access token dành cho resource server.

Ứng dụng có thể dùng ID token đã xác minh để hoàn tất quá trình đăng nhập và tạo RP session. Sau đó browser hoặc native app dùng session cookie hoặc cơ chế credential phù hợp để duy trì trạng thái tại ứng dụng.

Không:

- Gửi ID token tới API chỉ vì nó là JWT.
- Dùng ID token thay access token trong Authorization header.
- Lưu ID token như một session không hết hạn.
- Coi claim sub trong ID token là bằng chứng mọi request tiếp theo đều được xác thực mà không kiểm tra session.

ID token cần được xác minh theo OIDC: chữ ký, issuer, audience, thời hạn, nonce khi áp dụng và các quy tắc liên quan. Sau khi xác minh, ứng dụng thường tạo session nội bộ với subject được ràng buộc theo issuer và sub.

## 4. Các mô hình quản lý session

### 4.1. Server-side session với opaque identifier

Server tạo một session identifier ngẫu nhiên, khó đoán và gửi cho client qua cookie. Cookie chỉ chứa identifier; dữ liệu session được lưu phía server.

Luồng khái niệm:

    Browser
      |
      | Cookie: session_id=random_opaque_value
      v
    Web App / BFF
      |
      | lookup session record
      v
    Session Store
      |
      | subject, auth_time, expiry, grants, state
      v
    Application

Ưu điểm:

- Có thể invalidate session ngay ở server.
- Dữ liệu session không phải gửi qua browser trong mỗi request.
- Có thể quản lý concurrent sessions, idle timeout và logout tập trung.
- Dễ liên kết session với trạng thái tài khoản, tenant và policy.

Đổi lại, session store trở thành thành phần quan trọng về tính sẵn sàng, độ trễ và bảo mật. Cần thiết kế replication, backup, access control, encryption và xử lý lỗi.

Đây thường là lựa chọn phù hợp cho web app truyền thống và BFF.

### 4.2. Stateless session bằng token

Trong mô hình stateless, client giữ một token chứa claims hoặc session context đã được ký. Server xác minh token mà không cần tra cứu session record cho mỗi request.

Ưu điểm:

- Giảm truy vấn session store ở đường request.
- Dễ xác minh ở nhiều instance nếu các instance cùng tin key và policy.
- Phù hợp với một số API hoặc hệ thống phân tán.

Hạn chế:

- Khó thu hồi tức thời nếu không có trạng thái revoke hoặc introspection.
- Token có thể tiếp tục hợp lệ tới exp nếu resource server chỉ kiểm tra chữ ký và thời hạn.
- Token lớn có thể làm tăng kích thước request.
- Thay đổi quyền hoặc trạng thái tài khoản có thể không phản ánh ngay trong token cũ.

Không nên mặc định JWT luôn tốt hơn session server-side. Chọn mô hình dựa trên yêu cầu thu hồi, tải, độ trễ, tính nhất quán và mức độ rủi ro.

### 4.3. Mô hình kết hợp

Một hệ thống có thể dùng session server-side cho browser, access token cho API và refresh token được lưu riêng. Session RP chứa reference tới grant/token set hoặc metadata cần thiết, không nhất thiết nhúng toàn bộ token vào cookie.

Mô hình kết hợp thường giúp cân bằng trải nghiệm web, khả năng thu hồi và tích hợp API.

## 5. Thiết kế session record

Session record nên lưu tối thiểu dữ liệu cần để xác định ai đang đăng nhập, phiên thuộc ứng dụng nào, được tạo lúc nào và có còn hợp lệ không.

Ví dụ cấu trúc khái niệm:

    session_record:
      session_id_hash
      issuer
      subject
      client_id
      tenant_id
      created_at
      last_seen_at
      idle_expires_at
      absolute_expires_at
      authenticated_at
      authentication_context
      device_reference
      status
      session_version

Đây là gợi ý thiết kế, không phải schema chuẩn OAuth/OIDC. Tùy ứng dụng, có thể lưu thêm locale, risk state, consent reference hoặc authorization context.

Không lưu mật khẩu người dùng, authorization code, PKCE verifier, client secret hoặc access token vào session record nếu không có nhu cầu rõ ràng. Nếu session cần liên kết tới token set, nên dùng credential reference và kho lưu riêng được bảo vệ.

### 5.1. Session identifier

Session identifier cần:

- Được sinh bằng nguồn ngẫu nhiên mật mã.
- Có entropy đủ lớn để không thể đoán thực tế.
- Không chứa user ID, email, timestamp hoặc thông tin có ý nghĩa.
- Không được đưa vào URL, log, analytics hoặc thông báo.
- Được xoay vòng sau login và các sự kiện bảo mật quan trọng.

Có thể lưu hash hoặc HMAC của session identifier trong session store. Khi nhận cookie, server tính hash/HMAC rồi tra cứu record. Cách này giảm tác động nếu database session bị đọc trái phép vì kẻ tấn công không trực tiếp có giá trị cookie đang hoạt động.

Nếu dùng HMAC để lookup, cần quản lý phiên bản khóa và kế hoạch xoay khóa để có thể đọc record cũ trong giai đoạn chuyển đổi.

### 5.2. Không đưa dữ liệu nhạy cảm vào cookie

Cookie phiên nên chứa một opaque identifier. Không nhúng profile, quyền, access token, refresh token hoặc dữ liệu cá nhân vào cookie chỉ vì cookie có HttpOnly.

HttpOnly ngăn JavaScript thông thường đọc cookie, nhưng cookie vẫn được browser gửi tự động theo quy tắc domain/path/SameSite. Dữ liệu trong cookie vẫn có thể xuất hiện trong bản sao lưu, công cụ debug hoặc thiết bị bị xâm nhập.

## 6. Cookie cho RP session

Với web app hoặc BFF, cookie phiên thường có dạng:

    Set-Cookie: __Host-app_session=OPAQUE_RANDOM_ID;
      Path=/;
      Secure;
      HttpOnly;
      SameSite=Lax;
      Max-Age=1800

Các thuộc tính:

| Thuộc tính | Vai trò |
|---|---|
| Secure | Chỉ gửi cookie qua kết nối an toàn |
| HttpOnly | Không cho JavaScript thông thường đọc cookie |
| SameSite | Hạn chế gửi cookie trong request cross-site |
| Path | Giới hạn đường dẫn browser gửi cookie; không phải ranh giới bảo mật |
| Domain | Nếu bỏ qua, cookie host-only |
| Max-Age/Expires | Giới hạn tuổi cookie phía browser |
| __Host- prefix | Yêu cầu Secure, Path=/ và không có Domain ở browser hỗ trợ prefix |

Cookie expiry không thay thế server-side session expiry. Server phải kiểm tra trạng thái và thời hạn session ở mỗi request được bảo vệ.

### 6.1. SameSite và OIDC callback

SameSite=Lax thường hỗ trợ top-level GET redirect của Authorization Code Flow. Nếu OP trả callback bằng cross-site POST với response_mode=form_post, cookie Lax thường không được gửi.

Không đổi cookie session chính sang SameSite=None chỉ để làm callback hoạt động mà chưa đánh giá CSRF. Có thể chọn response mode phù hợp hoặc dùng cookie transaction riêng, thời hạn ngắn, với SameSite=None; Secure nếu kiến trúc thực sự cần.

Cookie xác thực tự động được browser gửi nên các endpoint thay đổi trạng thái vẫn cần CSRF protection phù hợp. SameSite là một lớp giảm rủi ro, không thay thế toàn bộ kiểm tra CSRF.

## 7. Session fixation và session rotation

Session fixation xảy ra khi attacker khiến nạn nhân sử dụng một session identifier mà attacker đã biết hoặc kiểm soát. Nếu ứng dụng giữ nguyên identifier sau khi người dùng đăng nhập, attacker có thể tận dụng phiên đã được nâng quyền.

Biện pháp:

- Tạo session identifier mới sau khi xác thực thành công.
- Hủy hoặc vô hiệu hóa session identifier trước đăng nhập.
- Xoay session ID sau thay đổi quyền, nâng đặc quyền hoặc xác thực lại quan trọng.
- Không chấp nhận session ID do URL hoặc tham số client tự chọn.
- Không cho phép client tự đặt session state hoặc user identity.

Khi xoay vòng, server cần xử lý request đang chạy và request đồng thời để tránh tạo hai session hợp lệ ngoài ý muốn. Có thể dùng một khoảng chuyển tiếp rất ngắn hoặc cơ chế thay thế có kiểm soát, nhưng session cũ phải bị vô hiệu hóa theo policy.

## 8. Idle timeout và absolute lifetime

Hai loại thời hạn thường cần kết hợp:

- **Idle timeout:** phiên hết hạn sau một khoảng không có hoạt động hợp lệ.
- **Absolute lifetime:** phiên hết hạn sau một thời gian tối đa kể từ khi tạo hoặc xác thực, kể cả khi người dùng vẫn hoạt động.

Ví dụ minh họa:

| Loại phiên | Idle timeout | Absolute lifetime |
|---|---:|---:|
| Ứng dụng nội bộ ít nhạy cảm | 30 phút | 12 giờ |
| Cổng quản trị | 10 phút | 4 giờ |
| Phiên giao dịch nhạy cảm | 5 phút | 1 giờ |

Các giá trị chỉ là ví dụ. Cần chọn theo rủi ro, loại dữ liệu, yêu cầu vận hành và chính sách tổ chức.

Không chỉ dựa vào cookie Max-Age. Server phải lưu và kiểm tra last_seen_at, idle_expires_at, absolute_expires_at. Request nền hoặc heartbeat không nên tự động kéo dài absolute lifetime.

Với thao tác nhạy cảm, có thể yêu cầu re-authentication hoặc step-up authentication ngay cả khi session vẫn còn hiệu lực.

## 9. OP session và RP session

OIDC phân biệt phiên tại OP và phiên tại RP:

- OP session thể hiện trạng thái đăng nhập tại identity provider.
- RP session thể hiện trạng thái đăng nhập trong một ứng dụng cụ thể.

Một người dùng có thể có một OP session nhưng nhiều RP session ở nhiều ứng dụng. Người dùng logout khỏi một RP có thể vẫn đăng nhập tại OP và các RP khác.

Ngược lại, OP session bị kết thúc không tự động bảo đảm mọi RP session lập tức bị kết thúc. Muốn đồng bộ logout cần cơ chế như RP-Initiated Logout, Front-Channel Logout hoặc Back-Channel Logout, cùng việc xử lý session tại từng RP.

Không dùng một cờ logged_in toàn cục để đại diện cho tất cả session. Hãy quản lý session theo issuer, client/RP, subject và thiết bị hoặc phiên cụ thể.

## 10. Access token, refresh token và RP session

Access token dùng để gọi resource server. Refresh token dùng tại token endpoint để xin access token mới khi grant/policy cho phép. RP session là trạng thái đăng nhập trong ứng dụng. Ba thành phần có vòng đời riêng.

Một RP session có thể tồn tại dù access token đã hết hạn, nếu ứng dụng có refresh token hợp lệ và policy cho phép refresh. Ngược lại, refresh token có thể bị revoke trong khi RP session vẫn còn cookie; ứng dụng phải xử lý trạng thái đó và có thể yêu cầu người dùng đăng nhập lại.

Không lưu access token hoặc refresh token vào session cookie. Nếu BFF cần dùng token, lưu token ở server-side credential store và chỉ để session record tham chiếu tới token set.

## 11. Thiết kế cho web app và BFF

Với web app hoặc Backend for Frontend (BFF), browser thường chỉ cần cookie phiên opaque. BFF giữ access token và refresh token phía server rồi gọi resource API.

Sơ đồ:

    Browser
      |
      | Secure + HttpOnly + SameSite session cookie
      v
    BFF
      |
      | session lookup
      v
    Session Store ---- Credential Store
                         |
                         | access/refresh token
                         v
                      Resource API

Ưu điểm:

- Token không cần xuất hiện trong JavaScript của browser.
- Refresh token có thể được bảo vệ bằng server-side access control và encryption.
- Logout có thể invalidate RP session và thu hồi token.
- BFF có thể giới hạn audience/scope khi gọi từng API.

Rủi ro và kiểm soát:

- Cookie authentication cần CSRF defense.
- BFF phải kiểm tra session ở mọi endpoint được bảo vệ.
- Không tin header user ID do browser tự gửi.
- Không trả token từ BFF về frontend nếu không cần.
- Credential store phải có access control riêng, không để mọi service đọc mọi token.
- Cần kiểm soát cache và log để tránh lộ token response.

## 12. Thiết kế cho SPA chạy trực tiếp trong browser

SPA là public client. Không nhúng client secret trong JavaScript bundle vì mọi người dùng có thể trích xuất.

Nếu SPA gọi API trực tiếp:

- Dùng Authorization Code Flow với PKCE.
- Ưu tiên giữ access token trong memory và giới hạn thời gian tồn tại.
- Tránh localStorage hoặc persistent browser storage cho refresh token nếu có phương án an toàn hơn.
- Hiểu rằng XSS có thể đọc token trong memory hoặc dùng quyền của trang để gọi API.
- Không coi HttpOnly cookie là giải pháp cho token nằm trong localStorage.
- Áp dụng XSS defense, CSP, dependency hygiene và API authorization.

localStorage tồn tại qua lần đóng/mở browser và có thể đọc bởi JavaScript cùng origin. sessionStorage thường gắn với tab/session browsing nhưng cũng đọc được bởi JavaScript. Memory storage giảm tồn tại lâu dài nhưng không ngăn script độc hại đang chạy trong origin truy cập hoặc sử dụng token.

Nếu ứng dụng cần refresh token trong browser, phải tuân theo chính sách của authorization server và các hướng dẫn bảo mật cho browser-based apps. Một BFF thường giúp giảm việc phải giữ refresh token trong môi trường JavaScript.

## 13. Thiết kế cho native mobile

Native mobile app là public client. Không nhúng client secret dùng chung vào binary.

Thực hành:

- Dùng external user-agent cho OIDC login.
- Dùng Authorization Code Flow với PKCE S256.
- Lưu refresh token và credential dài hạn trong secure storage do hệ điều hành cung cấp.
- Tránh lưu token trong file thường, log, clipboard, notification hoặc backup không được bảo vệ.
- Xóa credential khi logout, account removal hoặc thiết bị bị thu hồi.
- Có thể liên kết token với thiết bị hoặc khóa phần cứng nếu authorization server và nền tảng hỗ trợ.
- Bảo vệ deep link callback và transaction state.

Secure storage giảm nguy cơ trích xuất khi thiết bị ở trạng thái khóa hoặc ứng dụng không hoạt động. Nó không bảo vệ tuyệt đối khi thiết bị đã bị root/jailbreak, mã độc có quyền cao hoặc app bị instrument khi đang chạy.

Mỗi lần cài đặt hoặc thiết bị có thể có token family riêng. Trang quản lý thiết bị nên cho phép người dùng xem và thu hồi từng thiết bị nếu sản phẩm cần.

## 14. Thiết kế cho service-to-service và workload

Workload thường không có RP browser session. Nó dùng workload identity hoặc client authentication để xin access token theo danh tính dịch vụ.

Ưu tiên các phương thức xác thực client phù hợp như:

- Workload identity được nền tảng cấp và xác minh.
- Mutual TLS khi kiến trúc yêu cầu ràng buộc credential với kết nối.
- private_key_jwt với private key được quản lý an toàn.
- Client secret chỉ khi cần và phải lưu trong secret manager.

Không hard-code secret trong source code, container image, environment file được commit hoặc pipeline log.

Token cache cho workload cần phân tách theo client identity, audience, scope và tenant. Không dùng một token có quyền rộng cho mọi downstream API. Với quyền đại diện người dùng, cần flow delegation hoặc Token Exchange phù hợp; không dùng client credentials để giả làm user.

## 15. Nơi lưu credential theo loại dữ liệu

Không có một kho lưu duy nhất phù hợp cho mọi credential. Hãy chọn nơi lưu theo nơi credential được sử dụng và mức độ ảnh hưởng nếu bị lộ.

| Credential/dữ liệu | Nơi lưu phù hợp | Tránh |
|---|---|---|
| Browser RP session ID | Cookie Secure, HttpOnly, SameSite; opaque value | URL, localStorage, log |
| Server-side session record | Session store/database có access control và encryption | Public cache, shared database user quá rộng |
| Access token của BFF | Server-side credential store, memory/cache bảo vệ phù hợp | Browser cookie tự chứa token, log, URL |
| Refresh token của BFF | Credential store mã hóa, giới hạn service access | Frontend, source code, telemetry |
| SPA access token | Memory trong runtime khi cần | Persistent storage nếu có phương án an toàn hơn |
| Native refresh token | OS secure storage/keystore/keychain | File thường, backup không bảo vệ |
| Client secret | Secret manager/vault hoặc secret store được bảo vệ | Git, image, script, log |
| Private key | HSM/KMS hoặc keystore có kiểm soát quyền ký | File key plaintext dùng chung |
| Workload credential | Workload identity hoặc secret manager | Credential tĩnh nhúng trong image |
| Consent/audit reference | Database có phân quyền và retention | Lưu token nguyên vẹn trong record |

Mã hóa ổ đĩa hoặc database không đủ nếu mọi process và operator đều có thể đọc credential. Cần giới hạn danh tính nào được phép lấy hoặc giải mã từng loại secret.

## 16. Bảo vệ credential khi lưu ở server

Credential server-side cần:

- Encryption at rest bằng khóa được quản lý qua KMS/HSM hoặc cơ chế tương đương.
- Envelope encryption nếu phù hợp: dữ liệu được mã hóa bằng data key, data key được bảo vệ bởi key-encryption key.
- Bảo vệ dữ liệu khi truyền giữa ứng dụng, session store, credential store và secret manager bằng TLS; xác thực danh tính workload ở các kết nối nội bộ.
- Giới hạn network exposure của session/credential store; không mở endpoint quản trị hoặc database trực tiếp ra Internet.
- Access control theo service identity và mục đích.
- Audit việc đọc, ghi, giải mã, xoay vòng và xóa.
- Phân tách môi trường development, staging và production.
- Mã hóa backup/export, giới hạn người có thể khôi phục và kiểm thử quy trình restore an toàn.
- Redaction trong log, trace, error report và dashboard.
- Quy trình rotation và incident response.

Không dùng một khóa mã hóa duy nhất hard-code trong ứng dụng để bảo vệ mọi token. Nếu một khóa chung bị lộ, phạm vi ảnh hưởng có thể rất lớn.

### 16.1. Hash hay mã hóa?

Session identifier hoặc refresh token được authorization server phát hành có thể được lưu dưới dạng hash/HMAC nếu server chỉ cần so sánh giá trị khi client gửi lại. Khi đó database leak không trực tiếp tiết lộ credential gốc.

Client/BFF cần sử dụng refresh token về sau thì phải lưu giá trị có thể khôi phục, nên thường cần mã hóa chứ không chỉ hash. Phân biệt vai trò:

- Server xác minh credential: có thể lưu hash/HMAC.
- Client cần gửi lại credential: cần bảo vệ giá trị gốc bằng secure storage/encryption.

Không hash access token ở BFF nếu BFF cần gửi token đó tới resource server; hãy lưu trong credential store được bảo vệ.

## 17. Refresh token storage và rotation

Refresh token có thể sống lâu hơn access token và cho phép tiếp tục truy cập khi người dùng không hiện diện. Vì vậy nó thường có giá trị cao hơn và cần bảo vệ nghiêm ngặt.

Thực hành:

- Cấp refresh token chỉ khi client và use case cần.
- Dùng refresh-token rotation hoặc sender-constrained token theo khả năng/policy.
- Lưu token trong secure storage phù hợp với client.
- Giữ refresh token gắn với client, subject, grant và device/session reference.
- Không gửi refresh token tới resource server.
- Không ghi refresh token vào log hoặc URL.
- Thu hồi token family khi phát hiện reuse hoặc sự cố.

### 17.1. Rotation

Với rotation, mỗi lần refresh thành công, authorization server có thể cấp refresh token mới và vô hiệu hóa token cũ. Client phải cập nhật token set một cách nguyên tử.

Nếu hai request đồng thời dùng cùng refresh token, một request có thể thành công và request còn lại bị xem là reuse. Client nên dùng single-flight/lock theo token family để chỉ một refresh operation chạy tại một thời điểm.

Nếu refresh response đã được cấp nhưng client không lưu được token mới, trạng thái có thể không chắc chắn. Không retry token cũ liên tục. Cần xử lý theo rotation/reuse policy của authorization server và có thể yêu cầu đăng nhập lại.

### 17.2. Reuse detection

Authorization server có thể phát hiện refresh token cũ được dùng lại sau khi đã rotation. Tùy policy, server có thể revoke token family để giảm nguy cơ attacker và client cùng dùng một chuỗi credential.

Client cần xử lý invalid_grant/reuse bằng cách kết thúc hoặc khôi phục phiên theo quy trình an toàn; không tự tạo refresh token mới từ dữ liệu cũ.

## 18. Token cache và phân tách quyền

Token cache cần khóa theo các thuộc tính ảnh hưởng đến quyền:

- Client identity.
- Subject hoặc workload identity.
- Issuer/authorization server.
- Audience/resource.
- Scope hoặc quyền thực tế được cấp.
- Tenant.
- Sender-constraining key/certificate nếu có.

Không dùng cache key chỉ dựa trên user ID. Cùng một người dùng có thể có token khác nhau cho resource, client, tenant hoặc scope khác nhau.

Cache token phải kiểm tra expiry với clock skew hợp lý, không trả token hết hạn và có chiến lược xử lý revoke/invalid response. Token cache cũng là nơi chứa credential nhạy cảm; phải có access control và redaction.

## 19. Quản lý session trong hệ thống nhiều instance

Nếu nhiều application instance cùng phục vụ một người dùng, session state phải được chia sẻ hoặc có cơ chế định tuyến phù hợp.

### 19.1. Shared session store

Các instance đọc/ghi cùng một session store. Cách này hỗ trợ logout và revoke tập trung, nhưng cần xem xét:

- Tính sẵn sàng và replication.
- Consistency khi session bị invalidate.
- Race giữa request gia hạn session và logout.
- TTL và cleanup.
- Quyền truy cập của từng service.
- Backup, encryption và recovery.

### 19.2. Sticky session

Load balancer có thể định tuyến người dùng về cùng instance. Sticky session không tự giải quyết mọi vấn đề:

- Instance chết có thể làm mất session nếu state chỉ ở RAM.
- Người dùng có thể đi tới instance khác khi routing thay đổi.
- Logout và revoke vẫn cần đồng bộ.
- Không nên dựa sticky session như một biện pháp bảo mật.

Sticky routing có thể hỗ trợ hiệu năng nhưng không thay thế thiết kế session store có khả năng phục hồi.

### 19.3. Stateless token và revoke state

Nếu các instance xác minh JWT tại chỗ, chúng có thể không thấy revoke ngay. Có thể dùng access token ngắn hạn, introspection, denylist, event propagation hoặc kiểm tra grant/session version tùy yêu cầu.

Chọn cơ chế dựa trên mức chấp nhận cửa sổ revoke, tải và yêu cầu nhất quán. Không tuyên bố logout tức thời nếu kiến trúc chỉ đợi JWT hết hạn.

## 20. Session lifecycle

Một vòng đời session có thể được mô hình hóa:

    ANONYMOUS
       |
       | OIDC authentication succeeds
       v
    SESSION_CREATED
       |
       | rotate identifier, persist state
       v
    ACTIVE
       |
       | idle timeout / absolute expiry / logout / revoke
       v
    INVALIDATING
       |
       | remove session, revoke related credentials
       v
    TERMINATED

Các trạng thái bổ sung có thể gồm LOCKED, REAUTH_REQUIRED, COMPROMISED hoặc REVOKED. Tên trạng thái tùy hệ thống; điều quan trọng là transition phải rõ ràng và có tính nguyên tử.

### 20.1. Khi đăng nhập thành công

1. Hoàn tất OIDC flow và xác minh ID token.
2. Xác định subject bằng cặp issuer và sub.
3. Kiểm tra account/tenant policy.
4. Tạo session ID mới.
5. Lưu session record phía server.
6. Phát cookie hoặc credential phù hợp.
7. Lưu token set trong credential store nếu kiến trúc cần.
8. Ghi audit event không chứa credential.

Không tạo session chỉ vì nhận được authorization code. Phải hoàn tất token exchange và xác minh kết quả cần thiết trước khi thiết lập phiên ứng dụng.

### 20.2. Trong thời gian hoạt động

- Kiểm tra session status, expiry và account state.
- Cập nhật last_seen_at theo policy, tránh ghi database ở mọi request nếu có cơ chế batching an toàn.
- Gia hạn idle timeout có giới hạn.
- Giữ absolute lifetime.
- Xoay session ID sau sự kiện cần thiết.
- Yêu cầu re-authentication hoặc step-up cho thao tác nhạy cảm.

### 20.3. Khi logout

Logout local RP thường gồm:

1. Invalidate RP session phía server.
2. Xóa cookie bằng Set-Cookie cùng tên và phạm vi Domain/Path phù hợp.
3. Thu hồi refresh token hoặc token family nếu policy yêu cầu.
4. Thu hồi access token nếu server hỗ trợ và cần thiết.
5. Dừng tác vụ nền dùng credential của session.
6. Ghi audit event.

Nếu muốn kết thúc OP SSO session hoặc các RP session khác, cần dùng cơ chế logout OIDC phù hợp. Local logout và OP logout là hai phạm vi khác nhau.

## 21. Concurrent sessions và quản lý thiết bị

Ứng dụng có thể cho phép một người dùng đăng nhập trên nhiều browser hoặc thiết bị. Cần định nghĩa policy:

- Cho phép bao nhiêu session đồng thời?
- Có giới hạn theo user, tenant, device hay client không?
- Khi đổi mật khẩu hoặc phát hiện rủi ro, session nào bị thu hồi?
- Người dùng có thể xem và logout từng thiết bị không?
- Session mới có thay thế session cũ hay không?

Mỗi session nên có identifier riêng và metadata tối thiểu về thiết bị. Device fingerprint không nên được xem là bằng chứng xác thực mạnh vì có thể thay đổi hoặc giả mạo.

Nếu policy chỉ cho một session, cập nhật trạng thái cần atomic để hai login đồng thời không cùng vượt qua giới hạn.

## 22. CSRF, XSS và session hijacking

### 22.1. CSRF

Cookie được browser tự gửi nên attacker có thể tìm cách khiến browser gửi request mang session cookie. Bảo vệ:

- CSRF token cho thao tác thay đổi trạng thái.
- Kiểm tra Origin/Referer theo policy.
- SameSite phù hợp.
- Không dùng GET cho thao tác thay đổi dữ liệu.
- Xác thực lại hoặc step-up cho thao tác nhạy cảm.

### 22.2. XSS

HttpOnly ngăn JavaScript thông thường đọc cookie nhưng không ngăn script độc hại gửi request trong phiên hiện tại. Cần output encoding, sanitization, CSP, kiểm soát dependency và tránh đưa token vào DOM.

### 22.3. Session hijacking

Kẻ tấn công có thể chiếm session identifier qua malware, thiết bị bị xâm nhập, log, URL, backup hoặc kênh truyền không an toàn.

Biện pháp:

- HTTPS và Secure cookie.
- HttpOnly và SameSite phù hợp.
- Session ID ngẫu nhiên, opaque, rotation.
- Không truyền session ID qua URL.
- Idle/absolute timeout.
- Phát hiện hành vi bất thường và khả năng revoke.
- Bảo vệ session store và log.

Không coi IP address hoặc User-Agent là yếu tố đủ để xác thực session. Chúng có thể thay đổi và có thể bị giả mạo.

## 23. Logout, token revocation và session invalidation

Ba hành động này có ý nghĩa khác nhau:

| Hành động | Tác động |
|---|---|
| Cookie deletion | Browser ngừng gửi cookie tương ứng; không tự xóa session phía server |
| Session invalidation | RP từ chối session identifier ở ứng dụng |
| Token revocation | Authorization server vô hiệu hóa token/grant theo khả năng hỗ trợ |
| OP logout | Kết thúc hoặc thay đổi trạng thái đăng nhập tại OP |
| Device removal | Thu hồi session/token gắn với thiết bị cụ thể |

Một quy trình logout đầy đủ cần xác định phạm vi người dùng mong muốn. Ví dụ “Đăng xuất khỏi ứng dụng này” có thể chỉ invalidate RP session; “Đăng xuất mọi thiết bị” cần tìm và thu hồi nhiều session; “Ngắt kết nối ứng dụng” cần revoke grant/token.

Không khẳng định access token tự chứa đã mất hiệu lực ngay nếu resource server không kiểm tra trạng thái revoke.

## 24. Quan sát và audit session

Audit event nên giúp điều tra mà không lưu credential:

- Session created, renewed, rotated, expired, revoked.
- Subject reference, issuer, client ID và tenant.
- Device reference hoặc client context ở mức cần thiết.
- Thời điểm, nguồn sự kiện và correlation ID.
- Lý do logout/revoke/expiry.
- Kết quả refresh và token family status.

Không ghi:

- Session cookie hoặc session ID nguyên vẹn.
- Access token, refresh token, ID token nguyên vẹn.
- Authorization code, PKCE verifier hoặc client secret.
- Private key hoặc secret manager value.

Log cần được giới hạn truy cập, có retention và integrity protection. Có thể dùng hash/reference để nối các sự kiện liên quan mà không để lộ credential.

## 25. Lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Dùng ID token gọi resource API | Nhầm authentication assertion với access token | Dùng access token đúng audience |
| Lưu access/refresh token trong cookie browser | Token có thể bị gửi tới endpoint không phù hợp hoặc lộ qua client | Dùng BFF/credential store hoặc thiết kế SPA theo guidance |
| Dùng localStorage cho refresh token dài hạn | XSS có thể đọc và lấy credential | Ưu tiên BFF hoặc secure storage phù hợp |
| Giữ session ID sau login | Session fixation | Xoay ID sau xác thực |
| Chỉ xóa cookie khi logout | Session phía server vẫn hoạt động nếu cookie bị sao chép | Invalidate session record |
| Không có absolute lifetime | Phiên có thể sống vô hạn qua heartbeat | Kết hợp idle và absolute timeout |
| Dùng JWT nhưng không có chiến lược revoke | Token còn hiệu lực tới exp | Short lifetime, introspection hoặc revoke state |
| Dùng một token cache key theo user ID | Token sai audience/scope/tenant có thể bị dùng nhầm | Phân tách theo client, issuer, audience, scope, tenant |
| Refresh song song cùng token | Rotation race và reuse detection | Single-flight/atomic update |
| Lưu secret trong source hoặc image | Credential bị lộ qua repository/artifact | Secret manager/workload identity |
| Session store không có access control | Một service có thể đọc session của service khác | Least privilege, network isolation, encryption |
| Dựa vào sticky session để bảo mật | Mất state khi instance lỗi hoặc routing đổi | Shared state/recovery và revoke policy |
| Không phân biệt RP logout và OP logout | Người dùng hiểu sai trạng thái còn đăng nhập | Nêu rõ phạm vi logout và dùng OIDC logout khi cần |

## 26. Ví dụ kiến trúc tích hợp

### 26.1. Web app dùng BFF

    User Browser
       |
       | RP session cookie
       v
    BFF
       |---- Session Store
       |
       |---- Credential Store (access/refresh tokens)
       |
       | Authorization: Bearer access token
       v
    Resource API

Browser không giữ refresh token. BFF xác minh RP session, lấy token đúng audience/scope và gọi API. CSRF protection áp dụng cho các request dùng cookie.

### 26.2. Native mobile

    Mobile App
       |
       | external user-agent + PKCE
       v
    Authorization Server
       |
       | authorization code / token response
       v
    Mobile App
       |
       | secure storage
       v
    Device Credential Store
       |
       | access token
       v
    Resource API

Native app là public client; không có client secret dùng chung. Refresh token phải được bảo vệ trong secure storage và gắn với device/session policy.

### 26.3. Workload

    Service A
       |
       | workload identity / client authentication
       v
    Authorization Server
       |
       | access token audience=Service B
       v
    Service A Token Cache
       |
       v
    Service B

Workload không cần browser session. Credential dài hạn nên được thay bằng workload identity hoặc khóa được quản lý khi nền tảng hỗ trợ.

## 27. Xử lý tình huống lỗi

**Session store tạm thời không truy cập được:** Không tự coi mọi session là hợp lệ. Với thao tác nhạy cảm, fail closed; với thao tác ít nhạy cảm, hành vi fallback phải được policy xác định trước. Không tạo session mới từ cookie chưa xác minh.

**Refresh token hết hạn hoặc bị revoke:** Dừng dùng token cũ, đánh dấu token set cần re-authentication và chuyển người dùng qua login flow phù hợp. Không lặp refresh vô hạn.

**Một instance logout nhưng instance khác vẫn chấp nhận session:** Kiểm tra shared store, cache TTL, invalidation event và consistency. Giảm cache hoặc dùng version/revoke marker cho session nhạy cảm.

**Người dùng đổi mật khẩu hoặc bị khóa tài khoản:** Xác định policy có yêu cầu revoke mọi RP session, refresh token family và device session hay không. Không giả định việc đổi mật khẩu tự động làm mọi access token mất hiệu lực.

**Token store bị nghi lộ:** Thu hồi credential/token family, xoay khóa mã hóa theo incident plan, rà soát access log, giới hạn quyền service và đánh giá dữ liệu đã bị truy cập.

## 28. Checklist thiết kế session và credential storage

- [ ] Phân biệt OP session, RP session, device session và workload identity.
- [ ] Không dùng ID token làm access token cho resource API.
- [ ] Xác định mô hình server-side, stateless hay kết hợp theo yêu cầu revoke.
- [ ] Session identifier ngẫu nhiên, opaque và được xoay sau login.
- [ ] Cookie session có Secure, HttpOnly, SameSite và phạm vi host/path phù hợp.
- [ ] Không đưa token hoặc dữ liệu nhạy cảm vào cookie hay URL.
- [ ] Có idle timeout và absolute lifetime phía server.
- [ ] Có session fixation defense và rotation sau sự kiện bảo mật.
- [ ] Có policy concurrent sessions và quản lý thiết bị khi cần.
- [ ] BFF lưu token server-side; browser chỉ giữ session cookie nếu kiến trúc chọn BFF.
- [ ] SPA không nhúng client secret và có XSS defense.
- [ ] Native app dùng external user-agent, PKCE và secure storage.
- [ ] Workload dùng workload identity/secret manager phù hợp.
- [ ] Credential store có encryption, access control, audit và key rotation.
- [ ] Token cache tách theo issuer, client, subject/workload, audience, scope và tenant.
- [ ] Refresh rotation có atomic update/single-flight.
- [ ] Có quy trình reuse detection và xử lý invalid_grant.
- [ ] Logout invalidate RP session và xử lý token theo policy.
- [ ] Có cơ chế đồng bộ revoke giữa nhiều instance.
- [ ] Có CSRF/XSS/session hijacking defense phù hợp.
- [ ] Log không chứa session ID, token, code, verifier hoặc secret.
- [ ] Có quy trình incident response khi credential store bị lộ.

## 29. Bài tập thực hành

1. Một ứng dụng web lưu access token và refresh token trong cookie. Phân tích rủi ro và đề xuất kiến trúc thay thế.
2. Một BFF giữ refresh token server-side nhưng browser dùng session cookie. Mô tả các bước logout cần thực hiện.
3. Một người dùng có một OP session và ba RP session. Khi họ logout khỏi một RP, trạng thái nào còn tồn tại?
4. Thiết kế session record có idle timeout, absolute lifetime, issuer, subject và device reference.
5. Hai request đồng thời dùng cùng refresh token trong hệ thống rotation. Mô tả race và cách single-flight ngăn reuse giả.
6. Một JWT access token đã phát hành vẫn được API chấp nhận sau khi refresh token bị revoke. Giải thích và đề xuất cách giảm cửa sổ này.
7. So sánh localStorage, sessionStorage, memory và BFF về khả năng tồn tại credential và tác động của XSS.
8. Một session store bị lộ dữ liệu. Nếu server chỉ lưu hash của session ID, rủi ro nào được giảm và rủi ro nào vẫn còn?
9. Thiết kế token cache key cho hai tenant, ba audience và hai scope khác nhau.
10. Xây dựng quy trình “đăng xuất mọi thiết bị” gồm session, refresh token family, access token và audit.

## 30. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Session | Trạng thái duy trì tương tác/đăng nhập trong ứng dụng |
| Credential | Dữ liệu hoặc vật chứng dùng để xác thực/chứng minh quyền |
| OP session | Phiên đăng nhập tại OpenID Provider |
| RP session | Phiên ứng dụng tại Relying Party |
| Session identifier | Giá trị opaque dùng tra cứu session |
| Session fixation | Tấn công lợi dụng session ID được giữ qua thời điểm đăng nhập |
| Idle timeout | Hết hạn sau thời gian không hoạt động |
| Absolute lifetime | Thời hạn tối đa tính từ khi tạo/xác thực |
| Access token | Token gọi resource server |
| Refresh token | Token xin access token mới theo grant/policy |
| ID token | Assertion xác thực OIDC dành cho client |
| Token rotation | Thay refresh token bằng token mới sau refresh |
| Reuse detection | Phát hiện token cũ bị dùng lại sau rotation |
| BFF | Backend for Frontend, giữ token phía server cho browser app |
| Secure storage | Kho credential được bảo vệ bởi hệ điều hành hoặc nền tảng |
| Secret manager | Hệ thống lưu, cấp phát, xoay vòng và audit secret |
| Token cache | Bộ nhớ đệm token theo ngữ cảnh quyền và resource |
| Session invalidation | Đánh dấu session không còn được chấp nhận |

Thiết kế session và credential storage bắt đầu từ việc xác định rõ phiên nào đang được duy trì và credential nào chứng minh quyền ở từng chặng. Browser thường chỉ cần một session identifier opaque; BFF hoặc server giữ token; native app dùng secure storage; workload dùng identity và secret management phù hợp. Dù chọn mô hình nào, cần có vòng đời rõ ràng, rotation, expiry, revoke, audit và cách xử lý lỗi nhất quán giữa các instance.
