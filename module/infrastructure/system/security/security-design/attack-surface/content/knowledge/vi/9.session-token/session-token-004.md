# Session renewal: gia hạn phiên đăng nhập an toàn

**Session renewal** là quá trình gia hạn hoặc thay thế trạng thái phiên đã xác thực để người dùng tiếp tục sử dụng ứng dụng mà không phải đăng nhập lại ở mọi lần hết hạn ngắn. Việc gia hạn thường diễn ra khi phiên vẫn còn hợp lệ, người dùng có hoạt động phù hợp và ứng dụng xác nhận các điều kiện bảo mật cần thiết.

Gia hạn phiên giúp cân bằng giữa trải nghiệm sử dụng và giới hạn thời gian một thông tin xác thực có thể bị lạm dụng. Nếu phiên quá ngắn, người dùng thường xuyên bị gián đoạn. Nếu phiên được kéo dài vô hạn, cookie hoặc token bị đánh cắp có thể tiếp tục được sử dụng trong thời gian dài. Thiết kế tốt cần giới hạn thời gian không hoạt động, giới hạn tổng tuổi thọ, xác minh trạng thái tài khoản và thu hồi phiên khi có sự kiện rủi ro.

Trong quản lý bề mặt tấn công, session renewal cần được xem là một luồng xử lý danh tính có điểm vào, dữ liệu và quyền riêng. Endpoint gia hạn, cookie phiên, refresh token, session store, cơ chế đồng bộ giữa các máy chủ và quy trình thu hồi đều có thể tạo ra đường truy cập. Cần hiểu chính xác ứng dụng gia hạn loại phiên nào và điều kiện nào cho phép phiên tiếp tục.

## Phân biệt session renewal, access-token refresh và đăng nhập lại

Các thuật ngữ này thường bị dùng lẫn nhau, nhưng mô tả những hoạt động khác nhau:

| Hoạt động | Mục đích | Cơ chế điển hình |
|---|---|---|
| Session renewal | Gia hạn hoặc thay thế phiên của ứng dụng | Cập nhật thời hạn session phía máy chủ, phát hành session ID mới hoặc cập nhật cookie |
| Access-token refresh | Lấy access token mới khi token hiện tại sắp hết hạn hoặc đã hết hạn | Client gửi refresh token đến token endpoint để nhận token mới |
| Re-authentication | Xác minh lại người dùng bằng một lần đăng nhập hoặc xác thực bổ sung | Nhập lại thông tin đăng nhập, MFA hoặc xác thực mạnh theo yêu cầu |
| Session restoration | Khôi phục trạng thái phiên đã được lưu theo chính sách | Dùng cơ chế lưu phiên hoặc danh tính đã tin cậy, nhưng vẫn phải kiểm tra thời hạn và trạng thái |

Một ứng dụng web có thể dùng cookie session và lưu trạng thái phiên phía máy chủ. Khi gia hạn, server kiểm tra session record rồi cập nhật thời hạn và có thể phát hành cookie mới. Ứng dụng khác có thể dùng access token ngắn hạn cùng refresh token; khi access token hết hạn, client đổi refresh token lấy token mới. Sau đó ứng dụng có thể duy trì session logic riêng.

Gia hạn session không đồng nghĩa kéo dài thời hạn access token. Access token không nên được tự ý sửa hoặc gia hạn bằng cách thay đổi claim ở client. Với OAuth, refresh token được gửi đến authorization server theo quy trình token endpoint; ID token cũng không phải refresh token và không dùng để tự gia hạn phiên.

## Hai giới hạn thời gian quan trọng

Chính sách phiên thường kết hợp thời gian không hoạt động và thời gian tồn tại tối đa.

- **Idle timeout:** giới hạn thời gian phiên không có hoạt động đủ điều kiện. Hoạt động hợp lệ có thể làm mới thời điểm hết hạn do không hoạt động.
- **Absolute timeout:** giới hạn tổng thời gian phiên tồn tại kể từ khi được tạo hoặc xác thực lại. Hoạt động liên tục không được kéo dài phiên vượt quá giới hạn này.

Một số hệ thống còn dùng **renewal interval** hoặc ngưỡng gia hạn trước khi phiên hết hạn. Đây là thời điểm ứng dụng kiểm tra điều kiện và phát hành trạng thái phiên mới; nó không thay thế idle timeout hay absolute timeout.

~~~mermaid
flowchart TD
    LOGIN[Đăng nhập thành công] --> CREATE[Tạo session và thời điểm absolute expiry]
    CREATE --> ACTIVE[Request hợp lệ]
    ACTIVE --> CHECK{Session còn hợp lệ?}
    CHECK -->|Không| EXPIRE[Từ chối và yêu cầu đăng nhập]
    CHECK -->|Có| IDLE{Vượt idle timeout?}
    IDLE -->|Có| EXPIRE
    IDLE -->|Không| RISK{Có sự kiện rủi ro hoặc cần xác thực lại?}
    RISK -->|Có| REAUTH[Yêu cầu re-authentication / MFA]
    RISK -->|Không| ABS{Đã đến absolute expiry?}
    ABS -->|Có| EXPIRE
    ABS -->|Không| RENEW{Đến ngưỡng renewal?}
    RENEW -->|Có| ROTATE[Gia hạn hoặc rotate session theo chính sách]
    RENEW -->|Không| CONTINUE[Tiếp tục phiên hiện tại]
    ROTATE --> CONTINUE
    CONTINUE --> ACTIVE
~~~

Ví dụ minh họa: một cổng khách hàng có thể dùng idle timeout 20 phút và absolute timeout 8 giờ. Nếu người dùng thao tác hợp lệ trong thời gian cho phép, thời điểm idle expiry được cập nhật; nhưng sau 8 giờ, người dùng phải xác thực lại. Đây chỉ là giá trị giả định để giải thích cơ chế. Thời hạn thực tế cần dựa trên độ nhạy dữ liệu, loại ứng dụng, thiết bị, rủi ro và yêu cầu nội bộ.

Không phải mọi request đều nên làm mới idle timeout. Request nền, polling, tải tài nguyên tĩnh hoặc heartbeat có thể khiến phiên tồn tại lâu hơn ý định của người dùng. Cần định nghĩa hoạt động nào được xem là tương tác hợp lệ và tránh để tác vụ nền vô tình giữ phiên sống vô hạn.

## Luồng gia hạn session phía máy chủ

Với mô hình session truyền thống, trình duyệt giữ một session identifier ngẫu nhiên; trạng thái và thời hạn được lưu ở server-side session store. Luồng gia hạn có thể diễn ra như sau:

1. Người dùng gửi request kèm cookie phiên.
2. Ứng dụng xác minh session identifier và tìm session record.
3. Ứng dụng kiểm tra trạng thái tài khoản, thời điểm idle expiry, absolute expiry và trạng thái thu hồi.
4. Nếu phiên đủ điều kiện, ứng dụng cập nhật thời điểm hoạt động hoặc tạo session record mới theo chính sách.
5. Nếu cần rotate ID, server phát hành ID mới và vô hiệu hóa ID cũ theo cách an toàn.
6. Ứng dụng gửi cookie mới với thuộc tính bảo vệ phù hợp.
7. Server ghi nhận sự kiện gia hạn và liên kết session mới với cùng principal cùng lịch sử xác thực.

Session identifier cần được tạo bằng bộ sinh ngẫu nhiên mật mã, có entropy phù hợp và không chứa thông tin người dùng hoặc quyền dưới dạng có thể đoán. Không dùng email, user ID, timestamp hay giá trị tuần tự làm session ID.

### Khi nào cần rotate session ID?

Rotate session ID nghĩa là thay định danh phiên bằng một giá trị mới và làm cho định danh cũ không còn được chấp nhận. Việc này đặc biệt quan trọng:

- Sau khi đăng nhập thành công để ngăn session fixation.
- Sau khi người dùng hoàn tất MFA hoặc nâng mức bảo đảm xác thực.
- Khi chuyển từ phiên ít quyền sang phiên có quyền cao hơn.
- Sau thay đổi nhạy cảm như đổi mật khẩu hoặc khôi phục tài khoản, theo chính sách.
- Khi có dấu hiệu session identifier bị lộ hoặc có hoạt động bất thường.
- Theo chu kỳ nếu mô hình rủi ro yêu cầu rotation định kỳ.

Không nhất thiết phải rotate ở mọi request. Rotation quá thường xuyên có thể làm hỏng request đang chạy, nhiều tab hoặc tác vụ nền nếu ứng dụng không quản lý chuyển tiếp cẩn thận. Khi rotate, cần cập nhật session record một cách nhất quán, giới hạn thời gian chấp nhận ID cũ nếu có cơ chế chuyển tiếp, rồi vô hiệu hóa ID cũ. Cơ chế chuyển tiếp không được biến thành cửa sổ replay dài.

## Gia hạn bằng refresh token trong OAuth

Với ứng dụng dùng OAuth 2.0, refresh token cho phép client yêu cầu access token mới mà không cần người dùng thực hiện lại toàn bộ authorization flow mỗi lần access token hết hạn. Refresh token thường có thời hạn, scope và chính sách sử dụng riêng; authorization server có thể thu hồi nó hoặc yêu cầu xác thực lại.

Luồng cơ bản:

1. Client nhận access token và có thể nhận refresh token theo chính sách cấp quyền.
2. Client sử dụng access token để gọi resource server.
3. Khi access token sắp hết hạn hoặc đã hết hạn, client gửi refresh token đến token endpoint.
4. Authorization server xác minh client, refresh token, trạng thái grant, scope và các điều kiện liên quan.
5. Nếu hợp lệ, server cấp access token mới; có thể đồng thời cấp refresh token mới theo chính sách rotation.
6. Client lưu token mới an toàn và loại bỏ refresh token cũ nếu đã được thay thế.

### Refresh token rotation

Với rotation, mỗi lần refresh thành công, authorization server cấp refresh token mới và vô hiệu hóa token vừa sử dụng. Nếu token cũ được sử dụng lại, server có thể nhận diện dấu hiệu replay và thu hồi token family hoặc yêu cầu xác thực lại, tùy thiết kế.

Rotation giúp phát hiện một số trường hợp refresh token bị sao chép. Tuy nhiên, nó cần xử lý cạnh tranh giữa các request. Nếu hai tab hoặc hai tiến trình cùng dùng một refresh token gần như đồng thời, request đầu có thể làm token cũ mất hiệu lực trước khi request thứ hai đến. Client cần đồng bộ việc refresh, tránh nhiều request đổi token song song và xử lý lỗi theo chính sách.

Một số authorization server hỗ trợ grace period hoặc cơ chế phát hiện reuse với quy tắc riêng. Cần hiểu rõ hành vi của nhà cung cấp và tránh tự mở khoảng thời gian chấp nhận token cũ quá rộng, vì điều đó làm giảm giá trị phát hiện replay.

### Bảo vệ refresh token

- Lưu refresh token ở nơi phù hợp với loại client; không ghi vào URL, log, analytics hoặc báo cáo lỗi.
- Với ứng dụng web, cân nhắc mô hình Backend-for-Frontend (BFF) để giữ refresh token ở phía server và dùng cookie phiên bảo vệ cho trình duyệt.
- Với public client, áp dụng PKCE cho authorization code flow và tuân thủ chính sách refresh token của authorization server.
- Giới hạn scope và thời hạn; dùng rotation hoặc sender-constrained token khi nền tảng hỗ trợ và yêu cầu rủi ro phù hợp.
- Thu hồi refresh token khi logout, đổi mật khẩu, tài khoản bị khóa, phát hiện compromise hoặc người dùng thu hồi quyền, theo chính sách của hệ thống.
- Không lưu refresh token trong local storage nếu kiến trúc có lựa chọn an toàn hơn; script chạy cùng origin có thể đọc dữ liệu này nếu xảy ra XSS.

Refresh token là credential có giá trị cao vì nó có thể cấp access token mới. Cần bảo vệ và giám sát nó chặt chẽ hơn access token ngắn hạn.

## Cookie và thông tin phiên trong trình duyệt

Với session dựa trên cookie, cookie nên có thuộc tính phù hợp:

- **Secure:** chỉ gửi cookie qua kết nối HTTPS.
- **HttpOnly:** ngăn JavaScript phía client đọc cookie trực tiếp.
- **SameSite:** giảm việc cookie tự động được gửi trong một số ngữ cảnh cross-site; chọn Lax, Strict hoặc None theo luồng ứng dụng.
- **Path và Domain:** giới hạn phạm vi gửi cookie ở mức cần thiết; tránh Domain rộng nếu không cần chia sẻ giữa subdomain.
- **Expires / Max-Age:** phản ánh thời hạn cookie phía trình duyệt, nhưng không thay thế kiểm tra expiry và revocation phía server.

Thuộc tính cookie cần tương thích với luồng xác thực. Ví dụ, callback OIDC dùng top-level navigation có thể cần chính sách SameSite phù hợp với response mode. Không đặt SameSite=None nếu không cần; khi dùng None, cookie phải có Secure theo yêu cầu trình duyệt hiện đại.

HttpOnly không ngăn XSS thực hiện request bằng cookie vì trình duyệt vẫn tự gửi cookie theo điều kiện phù hợp. Vì vậy, ứng dụng vẫn cần chống XSS, bảo vệ CSRF và giới hạn quyền của phiên.

Không đặt session ID trong query string hoặc fragment URL. URL có thể xuất hiện trong browser history, proxy log, referrer hoặc hệ thống analytics. Dùng cookie hoặc cơ chế lưu trữ phiên phù hợp và bảo vệ giá trị định danh.

## Điều kiện được phép gia hạn

Không nên gia hạn chỉ vì client gửi một request có session identifier. Trước khi gia hạn, ứng dụng cần xác minh:

- Session tồn tại, chưa hết hạn và chưa bị thu hồi.
- Principal vẫn đang hoạt động và tài khoản chưa bị khóa hoặc vô hiệu hóa.
- Session chưa vượt absolute timeout.
- Giao dịch refresh token hoặc session renewal phù hợp với client, issuer và transaction đã được tạo.
- Credential chưa bị đánh dấu compromise hoặc thuộc token family đã bị thu hồi.
- Mức xác thực hiện tại đủ cho chức năng đang truy cập.
- Không có tín hiệu rủi ro yêu cầu xác thực lại, chẳng hạn thay đổi quyền hoặc hoạt động bất thường.
- Thiết bị, tenant, client hoặc điều kiện mạng phù hợp với chính sách nếu ứng dụng sử dụng các tín hiệu này.

Với hành động nhạy cảm như thay đổi thông tin thanh toán, quản lý MFA, xuất dữ liệu lớn hoặc cấp quyền quản trị, ứng dụng có thể yêu cầu re-authentication hoặc step-up authentication dù session vẫn còn hạn.

## Thu hồi phiên và xử lý sự kiện bảo mật

Gia hạn phải tôn trọng trạng thái thu hồi. Một session hoặc refresh token đã bị thu hồi không được hồi sinh chỉ vì người dùng gửi request mới.

Những sự kiện thường cần thu hồi hoặc đánh giá lại phiên:

- Người dùng chủ động đăng xuất.
- Mật khẩu được thay đổi hoặc tài khoản được khôi phục.
- Tài khoản bị khóa, nhân sự kết thúc hợp đồng hoặc quyền truy cập bị thu hồi.
- Quản trị viên thu hồi toàn bộ phiên sau sự cố.
- Phát hiện session ID, refresh token hoặc thiết bị bị xâm phạm.
- Thay đổi vai trò hoặc quyền nhạy cảm.
- Người dùng xóa thiết bị tin cậy hoặc thu hồi một ứng dụng đã kết nối.
- Chính sách bảo mật hoặc trạng thái rủi ro yêu cầu xác thực lại.

Với session lưu phía server, có thể đánh dấu session record là revoked hoặc xóa record. Với JWT access token tự chứa, việc thu hồi tức thời khó hơn nếu resource server không tra cứu trạng thái. Các lựa chọn gồm access token ngắn hạn, token introspection, denylist, phiên bản xác thực hoặc cơ chế thu hồi ở gateway/resource server. Cần cân bằng độ trễ, tính sẵn sàng và khả năng thu hồi.

Logout phía client chỉ xóa cookie hoặc token ở trình duyệt chưa chắc đã vô hiệu hóa credential phía server. Quy trình logout cần thu hồi session hoặc refresh token theo thiết kế, đồng thời xử lý các phiên khác nếu người dùng chọn đăng xuất toàn bộ thiết bị.

## Các rủi ro thường gặp trong session renewal

| Rủi ro | Nguyên nhân | Kiểm soát cần có |
|---|---|---|
| Phiên sống quá lâu | Chỉ dùng sliding timeout mà không có absolute timeout | Đặt cả idle timeout và absolute timeout |
| Session fixation | Giữ nguyên session ID sau đăng nhập hoặc nâng quyền | Rotate ID sau xác thực và thay đổi mức quyền |
| Session replay | Session ID hoặc refresh token bị lộ vẫn được chấp nhận | Thu hồi, rotation, phát hiện reuse và giám sát bất thường |
| Refresh token reuse | Token cũ bị dùng lại sau khi đã rotation | Token family, reuse detection và xử lý đồng bộ refresh |
| Gia hạn phiên đã thu hồi | Endpoint renewal không kiểm tra trạng thái revoked hoặc account status | Kiểm tra trạng thái server-side ở mỗi lần renewal |
| Gia hạn bởi hoạt động nền | Polling hoặc heartbeat liên tục reset idle timeout | Chỉ tính tương tác phù hợp là hoạt động gia hạn |
| Race condition | Nhiều request đồng thời cập nhật hoặc rotate cùng session/token | Cập nhật atomic, khóa hoặc cơ chế đồng bộ phù hợp |
| Cookie bị lạm dụng | Cookie thiếu Secure/HttpOnly/SameSite hoặc domain quá rộng | Cookie flags, HTTPS, CSRF protection và phạm vi cookie tối thiểu |
| CSRF trên renewal endpoint | Endpoint thay đổi trạng thái được gọi tự động từ site khác | Dùng phương thức phù hợp, CSRF protection và kiểm tra nguồn theo kiến trúc |
| Quyền cũ vẫn còn sau thay đổi role | Session chứa claim hoặc quyền không được cập nhật | Invalidate/rotate session hoặc kiểm tra quyền động phía server |
| Token lộ qua log | Log toàn bộ request, URL hoặc response | Redaction và không ghi credential |
| Không đồng bộ giữa node | Mỗi instance có session state hoặc cache thu hồi khác nhau | Shared session store, invalidation và đồng bộ trạng thái |

## Thiết kế bản ghi session renewal inventory

Session renewal nên được ghi nhận như một phần của inventory danh tính và ứng dụng.

| Trường | Nội dung cần ghi |
|---|---|
| Session policy ID | Định danh chính sách phiên |
| Application / environment | Ứng dụng và môi trường áp dụng |
| Session type | Server-side session, cookie session, token-based session hoặc hybrid |
| Principal type | Người dùng, quản trị viên, service hoặc loại principal khác |
| Idle timeout | Thời gian tối đa không hoạt động |
| Absolute timeout | Tổng tuổi thọ tối đa của phiên |
| Renewal threshold | Thời điểm hoặc điều kiện bắt đầu gia hạn |
| Renewal method | Cập nhật session record, rotate ID hoặc refresh token |
| Rotation policy | Điều kiện, tần suất và xử lý session/token cũ |
| Re-authentication | Sự kiện hoặc hành động cần xác thực lại |
| Credential storage | Nơi lưu cookie, session record hoặc refresh token; chỉ lưu tham chiếu, không lưu giá trị bí mật |
| Revocation | Cơ chế logout, thu hồi phiên và thu hồi token |
| Cookie policy | Secure, HttpOnly, SameSite, Path, Domain và Max-Age |
| Concurrency handling | Cách xử lý nhiều tab, request hoặc tiến trình refresh đồng thời |
| Logging / monitoring | Sự kiện renewal, rotation, failure, reuse và revocation |
| Owner / evidence | Nhóm chịu trách nhiệm, cấu hình, test và ngày xác minh |

Không lưu session ID, refresh token, access token, private key hoặc secret nguyên văn trong inventory. Chỉ lưu metadata, chính sách và tham chiếu đến kho lưu trữ an toàn.

## Quy trình thiết kế và xác minh session renewal

### 1. Xác định loại phiên và phạm vi

Liệt kê ứng dụng, môi trường, loại client, principal, cơ chế session và hệ thống phát hành token. Xác định phiên nào thuộc web, mobile, API hoặc hệ thống quản trị. Ghi rõ session store, identity provider và backend phụ thuộc.

### 2. Xác định chính sách thời hạn

Đặt idle timeout, absolute timeout, renewal threshold và thời hạn credential theo mức nhạy cảm. Xác định hoạt động nào được tính là tương tác của người dùng. Với thao tác đặc quyền, xác định thời điểm cần re-authentication hoặc step-up authentication.

### 3. Lập bản đồ luồng renewal

Theo dõi request từ client đến session middleware hoặc token endpoint, nơi xác minh trạng thái, nơi cập nhật session và nơi phát hành cookie/token mới. Ghi ranh giới tin cậy, dữ liệu đi qua và cách backend nhận biết phiên mới.

### 4. Xác định rotation và xử lý đồng thời

Quy định khi nào rotate session ID hoặc refresh token; cách vô hiệu hóa giá trị cũ; cách xử lý nhiều tab hoặc request song song; và cách phục hồi khi request refresh thất bại giữa chừng. Cập nhật phải nhất quán để không tạo hai phiên hợp lệ ngoài ý muốn.

### 5. Xác định thu hồi và re-authentication

Ghi các sự kiện buộc thu hồi, cách thu hồi trên mọi node, thời gian lan truyền trạng thái và hành vi khi IdP hoặc session store không khả dụng. Xác định các hành động cần xác thực lại dù session còn hiệu lực.

### 6. Kiểm tra bảo vệ cookie và credential

Xác minh cookie flags, HTTPS, phạm vi domain/path, CSRF protection, nơi lưu refresh token, log redaction và quyền truy cập session store. Không đưa giá trị bí mật vào inventory hoặc telemetry.

### 7. Kiểm thử các tình huống hợp lệ và lỗi

Dùng tài khoản, thiết bị và môi trường thử nghiệm được phê duyệt. Kiểm tra renewal khi hoạt động hợp lệ, idle timeout, absolute timeout, session bị thu hồi, account bị khóa, refresh token cũ, nhiều request đồng thời, logout và re-authentication.

### 8. Ghi nhận và duy trì

Lưu chính sách, kết quả, bằng chứng, owner, giới hạn và ngày xác minh. Cập nhật khi thay IdP, session store, cookie domain, token lifetime, ứng dụng client, quyền hoặc quy trình logout. Rà soát định kỳ các phiên tồn tại lâu, token không rõ chủ sở hữu và cơ chế thu hồi.

## Ví dụ: gia hạn phiên cho cổng khách hàng

Một cổng khách hàng dùng cookie session có trạng thái lưu ở server. Khi người dùng đăng nhập, server tạo session ID ngẫu nhiên, lưu principal, thời điểm xác thực, idle expiry và absolute expiry. Cookie được gửi với Secure, HttpOnly và SameSite phù hợp.

Trong lúc sử dụng, request hợp lệ cập nhật thời điểm hoạt động. Khi phiên đến ngưỡng renewal, server kiểm tra session chưa bị thu hồi, tài khoản còn hoạt động và chưa vượt absolute expiry. Nếu đủ điều kiện, server rotate session ID, tạo record mới liên kết với cùng principal, vô hiệu hóa ID cũ và gửi cookie mới. Nếu người dùng không hoạt động vượt idle timeout hoặc phiên đã đạt absolute timeout, server từ chối và yêu cầu đăng nhập lại.

| Tình huống | Kết quả mong đợi |
|---|---|
| Người dùng có hoạt động hợp lệ, phiên chưa hết hạn | Tiếp tục phiên; cập nhật idle expiry theo chính sách |
| Phiên đến ngưỡng renewal và đủ điều kiện | Gia hạn hoặc rotate session theo chính sách |
| Phiên vượt idle timeout | Từ chối phiên và yêu cầu đăng nhập lại |
| Phiên vượt absolute timeout | Không gia hạn chỉ vì người dùng vẫn hoạt động; yêu cầu xác thực lại |
| Tài khoản bị khóa | Không gia hạn; thu hồi hoặc từ chối phiên |
| Session ID cũ được gửi sau rotation | Từ chối ID cũ sau thời gian chuyển tiếp được thiết kế (nếu có) |
| Người dùng đăng xuất | Thu hồi session phía server và xóa cookie phía client |
| Người dùng mở nhiều tab | Các request được xử lý nhất quán; không tạo nhiều session ngoài ý muốn |

Nếu cổng chuyển sang dùng access token và refresh token, inventory cần ghi riêng thời hạn access token, refresh token, rotation, reuse detection và cơ chế thu hồi. Không nên gộp các giá trị này thành một trường “session timeout” vì chúng có vòng đời và cơ chế kiểm soát khác nhau.

## Kiểm thử session renewal trong phạm vi được phép

Kiểm thử nên dùng tài khoản thử nghiệm và dữ liệu không nhạy cảm. Xác nhận trước ứng dụng, môi trường, vai trò, thời hạn chính sách và các hành động được phép. Không dùng token của người khác hoặc cố kéo dài phiên production ngoài phạm vi.

Các trường hợp kiểm tra gồm:

- Phiên được gia hạn sau hoạt động hợp lệ theo chính sách.
- Request nền hoặc polling không vô tình giữ phiên sống vô hạn.
- Idle timeout và absolute timeout được áp dụng độc lập.
- Session đã logout hoặc bị thu hồi không thể renewal.
- Tài khoản bị khóa hoặc quyền bị thu hồi không tiếp tục nhận phiên.
- Session ID thay đổi sau đăng nhập và các sự kiện cần rotation.
- Session ID cũ không còn được chấp nhận sau rotation.
- Refresh token cũ bị từ chối sau rotation theo chính sách của authorization server.
- Hai request refresh đồng thời không làm mất trạng thái hoặc tạo hai token family không mong muốn.
- Reuse token bị phát hiện và xử lý theo chính sách.
- Cookie có Secure, HttpOnly, SameSite và phạm vi Path/Domain phù hợp.
- Endpoint renewal không bị lạm dụng qua CSRF hoặc request cross-site không được phép.
- Log không chứa session ID, refresh token, access token hoặc secret.
- Logout một thiết bị và logout toàn bộ thiết bị có hành vi đúng với lựa chọn người dùng.

Ghi kết quả mong đợi, kết quả thực tế, thời điểm, loại client, session policy, bằng chứng tối thiểu và giới hạn. Phân biệt lỗi cấu hình đã xác minh với trường hợp không thể kiểm tra do thiếu quyền hoặc môi trường không hỗ trợ.

## Duy trì chính sách renewal theo thay đổi

Session policy thay đổi khi ứng dụng thêm loại client, thay IdP, đổi session store, bổ sung MFA, thay domain cookie hoặc thay đổi mức nhạy cảm dữ liệu. Cần rà soát khi:

- Thay idle timeout, absolute timeout hoặc renewal threshold.
- Thay session identifier, cookie, token format hoặc storage.
- Bật/tắt refresh token rotation hoặc thay chính sách reuse detection.
- Thay issuer, client, scope hoặc token endpoint.
- Thay đổi quy trình logout, thu hồi toàn bộ phiên hoặc xử lý tài khoản bị khóa.
- Thêm chức năng đặc quyền hoặc dữ liệu nhạy cảm cần step-up authentication.
- Phát hiện session replay, token reuse hoặc lỗi đồng bộ giữa các node.

Mọi thay đổi cần có owner, lý do, phạm vi ảnh hưởng, review và kết quả kiểm thử. Theo dõi số phiên vượt thời hạn, số refresh token reuse, số lần renewal thất bại, độ trễ thu hồi và tỷ lệ ứng dụng áp dụng đầy đủ idle/absolute timeout. Các chỉ số cần được phân tích theo loại ứng dụng và client để tránh so sánh các mô hình phiên khác nhau.

## Những nhầm lẫn thường gặp

- **Session renewal và token refresh là một.** Session renewal quản lý phiên ứng dụng; access-token refresh dùng refresh token để lấy access token mới.
- **Hoạt động liên tục có thể giữ phiên mãi mãi.** Sliding idle timeout vẫn cần absolute timeout để giới hạn tổng tuổi thọ.
- **Mọi request đều là hoạt động của người dùng.** Polling và tác vụ nền có thể vô tình reset idle timeout.
- **Rotate session ID ở mọi request luôn an toàn hơn.** Rotation quá thường xuyên có thể gây race và lỗi nhiều tab; cần chọn sự kiện và xử lý chuyển tiếp phù hợp.
- **Logout phía trình duyệt đã thu hồi phiên.** Cần vô hiệu hóa session hoặc refresh token phía server theo thiết kế.
- **HttpOnly ngăn mọi tấn công XSS.** HttpOnly ngăn script đọc cookie nhưng không ngăn script thực hiện request bằng phiên của trình duyệt.
- **Refresh token có thể lưu như dữ liệu thông thường.** Đây là credential giá trị cao, cần bảo vệ, giới hạn và giám sát.
- **JWT tự chứa có thể thu hồi tức thời mà không cần cơ chế bổ sung.** Nếu resource server không tra cứu trạng thái, token có thể còn hiệu lực đến khi hết hạn.
- **Phiên hết hạn có thể được gia hạn nếu người dùng gửi request mới.** Phiên đã hết hạn hoặc bị thu hồi phải yêu cầu xác thực lại theo chính sách.
- **Chỉ cần kiểm tra thời hạn cookie.** Server-side session, token và trạng thái tài khoản cũng phải được xác minh.

## Tự kiểm tra

1. Phân biệt idle timeout và absolute timeout. Vì sao cần kết hợp cả hai?
2. Session renewal khác access-token refresh và re-authentication ở điểm nào?
3. Khi nào cần rotate session ID? Vì sao không nên rotate một cách thiếu kiểm soát ở mọi request?
4. Refresh token rotation giúp phát hiện replay như thế nào và có thể gặp race condition gì?
5. Những sự kiện nào cần thu hồi session hoặc refresh token?
6. Vì sao HttpOnly không thay thế biện pháp chống XSS và CSRF?
7. Những trường nào cần có trong inventory để mô tả chính sách session renewal?

## Kết luận

Session renewal duy trì phiên đã xác thực theo chính sách thời hạn và điều kiện rủi ro. Thiết kế cần phân biệt session renewal với access-token refresh và re-authentication; kết hợp idle timeout, absolute timeout, rotation, bảo vệ cookie, kiểm soát refresh token và thu hồi. Ứng dụng chỉ nên gia hạn phiên còn hợp lệ, thuộc tài khoản đang hoạt động và chưa vượt giới hạn tổng tuổi thọ. Khi luồng renewal được kiểm kê, kiểm thử với tình huống đồng thời và sự kiện thu hồi, đồng thời được giám sát theo vòng đời, tổ chức có thể giảm nguy cơ replay và chiếm phiên kéo dài mà vẫn duy trì trải nghiệm phù hợp.
