# Phiên đăng nhập tại provider và phiên tại ứng dụng

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, một lần đăng nhập bằng OpenID Connect (OIDC) thường tạo ra hoặc sử dụng hai phiên ở hai miền tin cậy khác nhau: **phiên đăng nhập tại OpenID Provider (OP)** và **phiên tại ứng dụng (Relying Party, RP)**. Hai phiên có thể phối hợp để tạo trải nghiệm Single Sign-On (SSO), nhưng chúng có vòng đời, cookie, trạng thái và trách nhiệm bảo mật riêng.

Phiên tại OP cho biết người dùng đã xác thực với nhà cung cấp danh tính và OP có thể tiếp tục sử dụng phiên đó cho các client khác. Phiên tại RP cho biết ứng dụng đã chấp nhận kết quả xác thực và cho phép người dùng sử dụng ứng dụng theo policy nội bộ. Việc OP còn phiên không có nghĩa mọi ứng dụng đều còn phiên; việc RP còn phiên cũng không có nghĩa OP vẫn giữ phiên SSO hợp lệ.

OAuth 2.0 là framework ủy quyền; OIDC bổ sung lớp xác thực danh tính. Authorization Code Flow, ID token và các cơ chế OIDC giúp RP xác minh lần đăng nhập. Sau đó RP thường tạo phiên ứng dụng riêng để quản lý request, quyền, timeout và logout. Nội dung áp dụng cho web, SPA, mobile và dịch vụ nói chung, không phụ thuộc Java hay Spring Security.

## 1. Hai phiên trong một trải nghiệm đăng nhập

Khi người dùng mở ứng dụng, RP có thể chưa có phiên đăng nhập. Ứng dụng chuyển trình duyệt đến OP bằng OIDC Authentication Request. OP xác thực người dùng hoặc sử dụng phiên SSO đã có, sau đó trả authorization response về callback. RP đổi code lấy token, xác minh ID token và tạo phiên ứng dụng.

Có hai trạng thái riêng:

- **OP session:** phiên do nhà cung cấp danh tính quản lý, thường gắn với cookie của domain OP. Nó cho phép OP nhận biết trình duyệt hoặc thiết bị đã xác thực.
- **RP session:** phiên do ứng dụng quản lý, thường gắn với cookie của domain ứng dụng hoặc trạng thái phiên trên thiết bị. Nó cho phép ứng dụng nhận biết người dùng đã đăng nhập và áp dụng quyền nội bộ.

~~~mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant RP as Ứng dụng (RP)
    participant OP as Nhà cung cấp danh tính (OP)
    U->>RP: Mở ứng dụng
    RP->>U: Chuyển đến OP với OIDC request
    U->>OP: Gửi request
    OP->>OP: Kiểm tra OP session
    alt Chưa có OP session hoặc cần xác thực lại
        OP->>U: Hiển thị xác thực/MFA
        U->>OP: Hoàn tất xác thực
        OP->>OP: Tạo hoặc cập nhật OP session
    else OP session còn phù hợp
        OP->>OP: Tái sử dụng phiên SSO
    end
    OP->>U: Redirect callback với authorization code
    U->>RP: Callback
    RP->>OP: Đổi code bằng PKCE verifier
    OP->>RP: Token response và ID token
    RP->>RP: Xác minh ID token và policy
    RP->>RP: Tạo RP session mới
    RP->>U: Set cookie phiên ứng dụng
~~~

SSO có thể giúp người dùng không phải nhập lại thông tin đăng nhập khi chuyển từ ứng dụng A sang ứng dụng B. Tuy nhiên, mỗi RP vẫn cần tự xác minh response và tạo phiên của chính mình. OP không tự động tạo session nội bộ tại mọi ứng dụng.

## 2. So sánh OP session và RP session

| Tiêu chí | OP session | RP session |
|---|---|---|
| Chủ thể quản lý | OpenID Provider | Ứng dụng relying party |
| Mục đích | Duy trì trạng thái xác thực tại nhà cung cấp danh tính | Duy trì trạng thái đăng nhập và quyền trong ứng dụng |
| Phạm vi | Domain và policy của OP | Domain, ứng dụng và policy của RP |
| Cookie/trạng thái | Cookie hoặc cơ chế phiên do OP quản lý | Cookie phiên, token hoặc trạng thái phiên do RP quản lý |
| Nội dung | Người dùng, phương thức xác thực, thời điểm, assurance, trạng thái OP | Internal user ID, quyền, thời hạn, trạng thái thiết bị và policy ứng dụng |
| Hết hạn | Theo policy phiên của OP | Theo idle timeout, absolute timeout và policy RP |
| Logout | Kết thúc phiên tại OP | Kết thúc phiên tại ứng dụng |
| Quyền quyết định | OP quyết định có thể SSO hay cần xác thực lại | RP quyết định cho phép truy cập tài nguyên của mình |

Hai phiên có thể có thời hạn khác nhau. RP có thể chủ động kết thúc phiên ứng dụng dù OP session vẫn còn. Khi người dùng mở lại ứng dụng, RP có thể chuyển đến OP và được SSO trở lại mà không cần nhập mật khẩu. Ngược lại, OP session có thể hết hạn trong khi RP session vẫn còn; RP phải thực thi policy của mình và có thể yêu cầu xác thực lại khi cần.

## 3. ID token không phải là phiên ứng dụng

ID token là một tuyên bố xác thực được OP phát hành cho client. Nó chứa các claim như issuer, subject, audience, thời hạn và có thể có auth_time, acr hoặc amr. RP xác minh token để biết OP đã xác thực chủ thể nào.

ID token không tự tạo ra session cookie và cũng không phải một phiên có thể được dùng thay cho trạng thái ứng dụng. RP thường dùng kết quả xác minh ID token để tạo một phiên nội bộ có định danh riêng. Cookie phiên sau đó tham chiếu đến trạng thái phiên ở server hoặc cơ chế quản lý phiên phù hợp.

Access token có mục đích khác: nó cấp quyền gọi resource server theo audience, scope và policy. Refresh token được dùng để xin token mới theo điều kiện của authorization server. Ba loại token này không nên bị nhầm với cookie hoặc bản ghi RP session.

| Thành phần | Vai trò | Không nên dùng để |
|---|---|---|
| ID token | Chứng minh sự kiện xác thực với client OIDC | Gọi API thay access token hoặc làm cookie phiên |
| Access token | Truy cập protected resource | Xác nhận phiên đăng nhập của trình duyệt |
| Refresh token | Xin token mới theo grant được cấp | Dùng như access token hoặc session cookie |
| OP session | Duy trì trạng thái xác thực tại OP | Thay thế policy phiên của RP |
| RP session | Duy trì trạng thái đăng nhập trong ứng dụng | Chứng minh OP session vẫn còn hiệu lực |

## 4. Vòng đời của RP session

Sau khi xác minh ID token, RP cần tạo phiên ứng dụng theo policy. Một vòng đời điển hình:

~~~text
anonymous
   |
   | OIDC authentication thành công
   v
authenticated
   |
   | request hợp lệ, session còn hiệu lực
   v
active
   |
   +---- idle timeout --------> expired
   |
   +---- absolute timeout ----> expired
   |
   +---- logout --------------> terminated
   |
   +---- account disabled ----> invalidated
   |
   +---- security event ------> revoked/invalidated
~~~

RP session nên có các thuộc tính rõ ràng:

- **Session identifier:** giá trị ngẫu nhiên khó đoán, không chứa thông tin cá nhân hoặc quyền ở dạng dễ đọc.
- **User reference:** định danh tài khoản nội bộ đã được xác minh.
- **Created time:** thời điểm tạo phiên.
- **Last activity:** thời điểm hoạt động gần nhất để áp dụng idle timeout.
- **Absolute expiry:** thời điểm hết hạn tối đa kể từ lúc tạo, không kéo dài vô hạn chỉ vì có request.
- **Authentication context:** issuer, subject, auth_time và assurance đã xác minh nếu policy cần.
- **Session status:** active, expired, terminated hoặc revoked.
- **Device/client context:** thông tin thiết bị ở mức cần thiết để người dùng quản lý phiên.
- **Security version:** phiên bản hoặc mốc thay đổi bảo mật để vô hiệu hóa các phiên cũ khi cần.

Không phải mọi ứng dụng đều cần lưu tất cả trường này. Chỉ lưu dữ liệu phục vụ policy và vận hành, bảo vệ dữ liệu cá nhân và giới hạn thời gian lưu.

## 5. Tạo session identifier an toàn

Session identifier là bearer credential: ai sở hữu giá trị hợp lệ có thể được ứng dụng xem như đang có phiên tương ứng. Vì vậy, nó phải được sinh bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG), đủ entropy, không thể đoán và được truyền qua kênh bảo mật.

Các nguyên tắc:

- Sinh session ID mới sau khi đăng nhập thành công.
- Không dùng user ID, email, timestamp hoặc số thứ tự làm session ID.
- Không đưa session ID vào URL, query string, log, analytics hoặc referrer.
- Dùng HTTPS cho toàn bộ luồng có cookie phiên.
- Không chấp nhận session ID do người dùng tự chọn trước khi đăng nhập.
- Hủy session ID cũ sau khi xoay vòng; không giữ đồng thời hai ID có cùng quyền nếu không có lý do rõ ràng.
- Giới hạn phạm vi cookie theo host/path cần thiết.

Một session ID ngẫu nhiên vẫn có thể bị đánh cắp qua XSS, malware, thiết bị mất hoặc log bị lộ. Vì vậy, cần kết hợp bảo vệ cookie, chống XSS, kiểm soát truy cập, timeout và khả năng thu hồi.

## 6. Session fixation và xoay vòng phiên

Session fixation xảy ra khi kẻ tấn công khiến nạn nhân sử dụng một session identifier mà kẻ tấn công đã biết hoặc kiểm soát trước khi nạn nhân đăng nhập. Nếu ứng dụng giữ nguyên identifier đó sau khi xác thực, kẻ tấn công có thể dùng cùng ID để chiếm phiên đã đăng nhập.

Phòng vệ chính:

1. Không cho phép client chọn session ID tùy ý.
2. Dùng cơ chế session mới sau khi xác thực thành công.
3. Xoay session ID sau khi nâng quyền hoặc hoàn tất step-up authentication nếu policy yêu cầu.
4. Vô hiệu hóa session ID cũ và mọi bản sao phía server.
5. Không chuyển session ID qua URL hoặc thông điệp không bảo mật.

Việc xoay vòng phải được thực hiện nguyên tử để request đồng thời không tiếp tục dùng phiên cũ. Với ứng dụng phân tán, các node cần chia sẻ trạng thái vô hiệu hóa hoặc dùng kho phiên tập trung để session cũ không được chấp nhận ở node khác.

## 7. Cookie phiên và thuộc tính bảo vệ

Với ứng dụng web, cookie thường mang một session identifier ngẫu nhiên. Cookie nên được cấu hình theo nguyên tắc ít quyền nhất.

| Thuộc tính | Vai trò |
|---|---|
| Secure | Chỉ gửi cookie qua HTTPS |
| HttpOnly | Không cho JavaScript đọc cookie |
| SameSite | Giảm việc cookie được gửi trong một số ngữ cảnh cross-site |
| Path | Giới hạn đường dẫn nhận cookie |
| Domain | Giới hạn host được nhận cookie; tránh mở rộng không cần thiết |
| Max-Age / Expires | Giới hạn thời gian cookie tồn tại ở trình duyệt |

Ví dụ cookie minh họa:

~~~http
Set-Cookie: __Host-app_session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Tiền tố __Host- có các yêu cầu riêng của trình duyệt, gồm Secure, Path=/ và không đặt Domain. Đây là cách giúp giới hạn cookie vào host phát hành.

SameSite cần được chọn theo cách callback và điều hướng của ứng dụng. SameSite=Lax thường phù hợp với nhiều luồng điều hướng top-level, nhưng không phải giải pháp CSRF duy nhất. Một số luồng cross-site POST hoặc tích hợp đặc biệt có thể cần cấu hình khác; nếu dùng SameSite=None, cookie phải có Secure và ứng dụng cần CSRF protection tương ứng.

HttpOnly giảm khả năng JavaScript đọc cookie, nhưng không ngăn mã XSS thực hiện request thay mặt người dùng trong origin hiện tại. Secure bảo vệ truyền tải qua mạng, không bảo vệ cookie trên thiết bị đã bị xâm nhập. Cookie flags cần đi cùng CSP, output encoding, CSRF defenses và quản lý phiên phía server.

## 8. Idle timeout và absolute timeout

RP nên có ít nhất hai giới hạn thời gian:

- **Idle timeout:** kết thúc phiên nếu người dùng không hoạt động trong một khoảng thời gian.
- **Absolute timeout:** kết thúc phiên sau một khoảng tối đa kể từ lúc tạo, kể cả khi người dùng vẫn hoạt động.

Ví dụ policy minh họa:

~~~text
Idle timeout:       20 phút
Absolute timeout:    8 giờ
Sensitive action:    yêu cầu xác thực trong 5 phút gần nhất
~~~

Đây chỉ là ví dụ, không phải giá trị phù hợp cho mọi ứng dụng. Policy cần cân bằng rủi ro, trải nghiệm, loại dữ liệu, thiết bị dùng chung và yêu cầu pháp lý.

Không nên kéo dài absolute timeout vô hạn bằng cách cập nhật cookie mỗi khi có request. Với thao tác nhạy cảm, RP có thể yêu cầu xác thực lại bằng OIDC prompt=login hoặc max_age phù hợp, rồi kiểm tra auth_time trong ID token. Việc RP session còn hoạt động không đồng nghĩa lần xác thực tại OP còn đủ mới.

## 9. Phiên OP, SSO và tái xác thực

Khi người dùng đăng nhập ứng dụng A, OP có thể tạo phiên SSO. Sau đó người dùng mở ứng dụng B cùng tin cậy OP. RP B gửi Authentication Request; nếu OP session còn phù hợp và policy cho phép, OP có thể trả response mà không yêu cầu người dùng nhập lại thông tin.

Tuy nhiên, OP có thể yêu cầu xác thực lại nếu:

- OP session đã hết hạn hoặc bị kết thúc.
- Chính sách yêu cầu xác thực mới hoặc MFA.
- Client gửi prompt=login.
- Client gửi max_age và thời gian xác thực trước đó vượt giới hạn.
- Tài khoản hoặc thiết bị có sự kiện rủi ro.
- Người dùng chọn tài khoản khác hoặc cần consent.

prompt=none yêu cầu OP xử lý không có giao diện; nếu cần tương tác, OP có thể trả login_required hoặc interaction_required. Client phải xử lý các lỗi này và chuyển người dùng sang luồng tương tác phù hợp. Silent authentication không bảo đảm luôn thành công, đặc biệt khi trình duyệt hạn chế cookie bên thứ ba.

## 10. Liên kết phiên với danh tính đã xác minh

RP cần gắn phiên nội bộ với danh tính OIDC đã xác minh, thường dựa trên issuer và subject. Không dùng riêng email làm khóa nhận diện người dùng.

Một bản ghi session có thể lưu:

~~~text
session_id: opaque-random-value
internal_user_id: user-482
issuer: https://identity.example.com
subject: 00u8a91
authenticated_at: 2026-12-04T09:30:00Z
acr: urn:example:assurance:standard
status: active
~~~

Thông tin trên chỉ minh họa. RP nên giữ các claim cần thiết cho policy và có thể lưu reference thay vì toàn bộ ID token. Không lưu token nguyên vẹn trong session nếu không cần thiết; nếu phải lưu, cần mã hóa, kiểm soát truy cập và thời hạn rõ ràng.

Nếu người dùng đăng nhập qua nhiều issuer, mỗi external identity cần được xác minh và ánh xạ sang tài khoản nội bộ theo policy. Không tự động hợp nhất tài khoản dựa trên email trùng nhau. Khi subject hoặc issuer thay đổi, ứng dụng phải xử lý theo quy trình identity linking/recovery đã được xác minh.

## 11. Access token và refresh token không điều khiển trực tiếp RP session

Một lỗi thiết kế thường gặp là xem access token còn hạn như bằng chứng duy nhất rằng người dùng còn đăng nhập trong ứng dụng. Access token được cấp cho resource server và có audience, scope, thời hạn riêng. RP session là trạng thái ứng dụng; hai thứ có thể có vòng đời khác nhau.

Ví dụ:

- RP session còn hiệu lực nhưng access token đã hết hạn. Backend có thể dùng refresh token hợp lệ để xin access token mới, nếu grant và policy cho phép.
- Access token còn hiệu lực nhưng người dùng đã logout khỏi RP. RP phải từ chối request dựa trên session đã kết thúc, ngay cả khi token vẫn chưa hết hạn.
- OP session đã hết hạn nhưng RP session vẫn còn. RP áp dụng timeout và reauthentication policy của mình.
- Refresh token bị thu hồi nhưng RP session còn hoạt động. Ứng dụng cần xử lý việc không thể làm mới token và quyết định có kết thúc phiên hay yêu cầu đăng nhập lại.

Không dùng refresh token như session cookie. Refresh token là credential dành cho token endpoint; cần lưu và bảo vệ nghiêm ngặt. Không gửi refresh token đến resource server.

## 12. Logout ở RP và logout ở OP

Có nhiều loại logout:

| Hành động | Điều gì kết thúc? | Điều gì có thể còn tồn tại? |
|---|---|---|
| RP local logout | Phiên tại ứng dụng hiện tại | OP session và phiên ở RP khác |
| OP logout | Phiên SSO tại provider theo cơ chế OP hỗ trợ | RP session ở các ứng dụng nếu chưa nhận logout event |
| RP-initiated logout | RP yêu cầu OP kết thúc phiên OIDC theo endpoint đã công bố | Phiên ở RP khác có thể cần thông báo riêng |
| Federated logout | Phối hợp kết thúc nhiều phiên RP/OP | Có thể không đồng bộ tức thời hoặc không phải mọi RP đều hỗ trợ |

Local logout thường cần xóa hoặc vô hiệu hóa server-side session, xóa cookie phiên bằng cùng path/domain và ghi nhận sự kiện logout. Xóa cookie ở trình duyệt mà không vô hiệu hóa session phía server có thể khiến bản sao cookie bị đánh cắp tiếp tục hoạt động.

RP-Initiated Logout cho phép RP điều hướng người dùng đến OP logout endpoint theo OIDC RP-Initiated Logout. RP cần dùng endpoint lấy từ metadata tin cậy, xử lý post_logout_redirect_uri đã đăng ký và tham số state nếu sử dụng. Không chuyển hướng sau logout đến URL tùy ý do người dùng gửi.

## 13. Front-channel và back-channel logout

OIDC có các cơ chế phối hợp logout giữa OP và RP:

- **Front-channel logout:** OP thông báo cho RP qua trình duyệt hoặc user agent. Cơ chế này phụ thuộc trình duyệt, cookie và khả năng tải nội dung cross-site; có thể bị hạn chế bởi chính sách quyền riêng tư của browser.
- **Back-channel logout:** OP gửi Logout Token đến endpoint của RP qua kênh server-to-server. RP xác minh Logout Token và vô hiệu hóa các phiên liên quan.

Back-channel logout thường đáng tin cậy hơn về khả năng server nhận sự kiện khi trình duyệt không mở, nhưng cần triển khai endpoint, xác minh token và xử lý sự kiện lặp an toàn.

Logout Token phải được xác minh theo quy tắc OIDC Back-Channel Logout, gồm chữ ký, issuer, audience, thời gian, event claim và các định danh phiên/subject phù hợp. RP cần dùng sid hoặc sub theo semantics được quy định để xác định phiên nào phải kết thúc. Không kết thúc tất cả phiên của mọi người dùng chỉ vì nhận một thông báo logout không được xác minh.

~~~mermaid
sequenceDiagram
    participant U as User Agent
    participant RP as Ứng dụng
    participant OP as OpenID Provider
    U->>RP: Yêu cầu logout
    RP->>RP: Kết thúc RP session và xóa cookie
    RP->>U: Điều hướng đến OP logout (nếu cần)
    U->>OP: RP-Initiated Logout
    OP->>OP: Kết thúc OP session theo policy
    OP-->>RP: Back-channel Logout Token (nếu hỗ trợ)
    RP->>RP: Xác minh token và vô hiệu hóa session tương ứng
    OP->>U: Điều hướng về trang sau logout đã đăng ký
~~~

Không phải mọi provider hoặc RP đều hỗ trợ cùng một cơ chế. Ứng dụng cần kiểm tra metadata, tài liệu provider và hành vi thực tế; không giả định local logout tự động logout toàn bộ hệ sinh thái SSO.

## 14. Thu hồi phiên và xử lý sự kiện bảo mật

RP cần có khả năng vô hiệu hóa phiên khi có sự kiện bảo mật:

- Người dùng đổi mật khẩu hoặc phương thức MFA.
- Tài khoản bị khóa, vô hiệu hóa hoặc nghi bị chiếm quyền.
- Quản trị viên yêu cầu kết thúc phiên.
- Thiết bị bị mất hoặc bị thu hồi.
- Có hoạt động bất thường hoặc vi phạm policy.
- Người dùng chọn “Đăng xuất khỏi tất cả thiết bị”.

Một cách phổ biến là duy trì danh sách session phía server và trạng thái active/revoked. Khi logout all, RP có thể tăng session version hoặc đánh dấu tất cả phiên thuộc user là revoked. Các request sau đó phải kiểm tra trạng thái này theo cách phù hợp với yêu cầu độ trễ và quy mô hệ thống.

Thu hồi access token hoặc refresh token tại authorization server là một hành động riêng với việc vô hiệu hóa RP session. Một token JWT tự chứa có thể vẫn được resource server chấp nhận đến khi hết hạn nếu resource server không kiểm tra revocation, introspection hoặc denylist. Vì vậy, thiết kế cần phối hợp thời hạn token ngắn, refresh token rotation, introspection hoặc cơ chế revocation phù hợp.

## 15. CSRF, XSS và bảo vệ request dựa trên phiên

Cookie được trình duyệt tự động gửi kèm request phù hợp, vì vậy ứng dụng dùng cookie phiên cần chống CSRF. SameSite là một lớp giảm rủi ro nhưng không thay thế toàn bộ CSRF defenses.

Các biện pháp:

- Dùng CSRF token cho thao tác thay đổi trạng thái theo mô hình ứng dụng.
- Kiểm tra Origin/Referer khi phù hợp và có thể tin cậy.
- Không dùng GET cho thao tác thay đổi dữ liệu.
- Cấu hình SameSite phù hợp với luồng điều hướng và callback.
- Bảo vệ endpoint logout, đổi email, đổi mật khẩu, liên kết tài khoản và thay đổi quyền.
- Xoay session ID sau xác thực và thay đổi mức quyền.

XSS có thể thực hiện request trong origin của ứng dụng ngay cả khi cookie có HttpOnly. Do đó cần output encoding, CSP, kiểm soát script, dependency và input. HttpOnly bảo vệ khả năng đọc cookie, không biến ứng dụng thành miễn nhiễm XSS.

Với callback OIDC, state phải được kiểm tra để liên kết response với giao dịch khởi tạo. PKCE ràng buộc code với verifier; nonce liên kết ID token với Authentication Request. Các cơ chế này bảo vệ giao dịch đăng nhập, còn CSRF token/session policy vẫn cần cho các endpoint ứng dụng khác.

## 16. Phiên trên nhiều thiết bị và quản lý phiên người dùng

Một tài khoản có thể có nhiều RP session: laptop công ty, điện thoại cá nhân và trình duyệt tại thiết bị dùng chung. Ứng dụng nên quản lý từng phiên độc lập và cung cấp giao diện để người dùng xem hoặc kết thúc phiên không còn sử dụng.

Thông tin hiển thị nên giới hạn ở mức cần thiết:

- Thiết bị hoặc loại trình duyệt ở mức khái quát.
- Thời điểm đăng nhập và hoạt động gần nhất.
- Vị trí gần đúng nếu có cơ sở hợp pháp và được thông báo.
- Trạng thái phiên và phương thức đăng nhập ở mức an toàn.
- Tùy chọn kết thúc phiên hiện tại hoặc phiên khác.

Không hiển thị session ID, token hoặc dữ liệu định danh nhạy cảm. Không coi địa chỉ IP hoặc user-agent là bằng chứng chắc chắn về danh tính thiết bị; chúng có thể thay đổi hoặc bị giả mạo.

Khi người dùng chọn kết thúc phiên trên thiết bị khác, backend phải vô hiệu hóa session phía server. Xóa một bản ghi UI hoặc cookie ở thiết bị hiện tại không kết thúc được phiên trên thiết bị từ xa.

## 17. Áp dụng cho Web backend, SPA, Mobile và dịch vụ

### Web backend

Backend thường giữ RP session phía server và gửi cookie opaque cho trình duyệt. Sau OIDC callback, backend xác minh ID token, ánh xạ subject sang user nội bộ, tạo session mới và xoay cookie. Token có thể được backend giữ trong kho bảo vệ nếu cần gọi API thay mặt người dùng.

Cookie cần Secure, HttpOnly và SameSite phù hợp. Backend thực thi idle/absolute timeout, CSRF protection, logout và session revocation.

### SPA

SPA có thể dùng Authorization Code + PKCE. Nếu ứng dụng lưu token trong JavaScript, XSS có thể đánh cắp token. Mô hình Backend-for-Frontend (BFF) có thể giữ token phía server và dùng cookie phiên bảo vệ cho browser. Khi dùng cookie, vẫn cần CSRF defense và quản lý session.

Không nên coi một biến trong bộ nhớ frontend là nguồn sự thật duy nhất về phiên. Backend/API phải kiểm tra phiên và quyền cho mọi hành động nhạy cảm.

### Mobile

Mobile có thể giữ trạng thái đăng nhập trong secure storage của hệ điều hành và dùng trình duyệt hệ thống cho OIDC. Ứng dụng cần quản lý refresh token, khóa thiết bị, thời hạn phiên, logout và callback an toàn. Khi thiết bị bị mất, backend cần có khả năng thu hồi phiên/token liên quan.

Không giả định đóng ứng dụng đồng nghĩa logout. Ứng dụng có thể được hệ điều hành giữ trạng thái hoặc khởi động lại; session lifecycle cần được xác định rõ.

### Dịch vụ

Service-to-service thường không có RP session của người dùng cuối. Client credentials đại diện cho workload và nên được quản lý bằng credential/token policy riêng. Nếu dịch vụ thực hiện hành động thay mặt người dùng, cần duy trì delegated user context và phân biệt phiên người dùng với phiên workload.

Không dùng cookie phiên người dùng để xác thực workload. Không áp dụng logout trình duyệt cho client credentials; thay vào đó quản lý credential, token lifetime, rotation và revocation theo vòng đời service identity.

## 18. Ví dụ tổng hợp: OP còn phiên nhưng ứng dụng đã logout

Một nhân viên đăng nhập cổng nội bộ. OP xác thực họ và tạo OP session. Cổng nội bộ xác minh ID token rồi tạo RP session có cookie riêng. Sau đó người dùng chọn “Đăng xuất khỏi cổng”.

Cổng nội bộ vô hiệu hóa RP session ở server, xóa cookie và hiển thị trang đã đăng xuất. OP session vẫn còn vì ứng dụng chỉ thực hiện local logout. Khi người dùng mở cổng lần nữa, RP khởi tạo OIDC Authentication Request. OP nhận ra trình duyệt vẫn có phiên SSO và có thể trả authorization response mà không cần nhập lại mật khẩu, nếu policy cho phép.

Nếu người dùng chọn logout toàn bộ SSO và provider hỗ trợ RP-Initiated Logout, RP có thể điều hướng đến OP logout endpoint. OP kết thúc phiên SSO và có thể gửi back-channel logout đến các RP đã đăng ký. Mỗi RP phải xác minh Logout Token và kết thúc đúng session liên quan.

Ví dụ cho thấy local logout, OP logout và federated logout có phạm vi khác nhau. Giao diện thông báo cần nói rõ người dùng đã đăng xuất khỏi ứng dụng hiện tại hay khỏi nhà cung cấp SSO/toàn bộ ứng dụng liên kết.

## 19. Checklist thiết kế và vận hành phiên

Trước khi đưa OIDC login vào production, hãy xác nhận:

- [ ] Phân biệt rõ OP session và RP session; mỗi phiên có policy và vòng đời riêng.
- [ ] Xác minh ID token trước khi tạo RP session.
- [ ] Session ID được sinh bằng CSPRNG, khó đoán và không mang dữ liệu người dùng.
- [ ] Xoay session ID sau đăng nhập và nâng quyền; vô hiệu hóa ID cũ.
- [ ] Cookie có Secure, HttpOnly, SameSite và phạm vi host/path phù hợp.
- [ ] Có idle timeout và absolute timeout; không kéo dài vô hạn.
- [ ] Có policy reauthentication cho hành động nhạy cảm, dùng max_age/auth_time khi phù hợp.
- [ ] Không nhầm ID token, access token, refresh token với RP session cookie.
- [ ] Logout local vô hiệu hóa session phía server và xóa cookie.
- [ ] Nếu hỗ trợ OP/federated logout, xác minh logout endpoint và Logout Token theo chuẩn.
- [ ] Có khả năng kết thúc phiên trên thiết bị khác và logout all.
- [ ] Thu hồi token và vô hiệu hóa RP session được xử lý như các hành động riêng nhưng phối hợp.
- [ ] Có CSRF protection cho request dựa trên cookie và bảo vệ XSS.
- [ ] Không ghi session ID, cookie hoặc token vào log, URL, analytics.
- [ ] Có giám sát sự kiện đăng nhập, logout, timeout, session rotation và revocation.

## 20. Những điểm cần ghi nhớ

- OP session thuộc nhà cung cấp danh tính; RP session thuộc ứng dụng. Hai phiên có thể tồn tại hoặc hết hạn độc lập.
- SSO tái sử dụng OP session để giảm việc đăng nhập lại; mỗi RP vẫn xác minh response và tạo phiên ứng dụng riêng.
- ID token xác nhận danh tính với client, access token gọi resource server, refresh token xin token mới; không token nào tự động thay thế RP session.
- RP session cần session ID ngẫu nhiên, timeout rõ ràng, trạng thái server-side và khả năng thu hồi.
- Xoay session ID sau đăng nhập để phòng session fixation.
- Cookie Secure, HttpOnly và SameSite là các lớp bảo vệ khác nhau; vẫn cần CSRF defense và chống XSS.
- Local logout không tự động kết thúc OP session hoặc phiên tại RP khác.
- Front-channel và back-channel logout có điều kiện vận hành khác nhau; RP phải xác minh Logout Token trước khi kết thúc phiên.
- Thu hồi token và vô hiệu hóa RP session là hai thao tác riêng cần phối hợp.
- Phiên người dùng và danh tính workload/service-to-service cần được quản lý tách biệt.

Khi thiết kế đăng nhập OIDC, hãy xác định rõ ai sở hữu mỗi phiên, cookie nào đại diện cho phiên nào, điều kiện nào làm phiên hết hạn và cách một sự kiện logout hoặc thu hồi lan đến các thành phần liên quan. Phân định rõ OP session và RP session giúp ứng dụng hỗ trợ SSO mà vẫn kiểm soát độc lập quyền truy cập, thời hạn và khả năng kết thúc phiên.

