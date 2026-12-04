# Đăng xuất ứng dụng và đăng xuất provider

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này giải thích sự khác nhau giữa **đăng xuất khỏi ứng dụng (Relying Party - RP)** và **đăng xuất khỏi OpenID Provider (OP)**. Một lần đăng xuất ở ứng dụng không tự động kết thúc phiên đăng nhập tại OP. Ngược lại, kết thúc phiên tại OP cũng không bảo đảm mọi ứng dụng đã xóa phiên cục bộ của người dùng.

Để xử lý đúng, cần tách các trạng thái:

- Phiên cục bộ của ứng dụng RP.
- Phiên đăng nhập tại OP.
- Access token và refresh token đã được cấp.
- Phiên của các RP khác đang dùng cùng OP.
- Trạng thái đăng nhập ở các tab, thiết bị hoặc browser khác.

OIDC có các cơ chế RP-Initiated Logout, Front-Channel Logout và Back-Channel Logout để phối hợp đăng xuất giữa RP và OP. Các cơ chế này có mục tiêu và giới hạn khác nhau; không nên giả định một thông báo logout sẽ tự xóa mọi token hoặc kết thúc mọi phiên trên mọi thiết bị.

Sau bài học, người học có thể:

- Phân biệt local logout, OP logout và single logout.
- Thiết kế quy trình đăng xuất cục bộ an toàn.
- Khởi tạo RP-Initiated Logout bằng metadata và tham số OIDC phù hợp.
- Hiểu vai trò của id_token_hint, post_logout_redirect_uri và state.
- Phân biệt Front-Channel Logout với Back-Channel Logout.
- Xác minh Logout Token và ánh xạ thông báo logout tới đúng phiên.
- Phối hợp session invalidation, token revocation và cookie deletion.
- Phòng chống logout CSRF, replay, session mix-up và lỗi điều hướng sau logout.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát cho web app, SPA, BFF, mobile/native và dịch vụ. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Những phiên nào đang tồn tại?

Sau một lần đăng nhập OIDC, có thể tồn tại nhiều trạng thái phiên độc lập:

| Trạng thái | Nơi quản lý | Ví dụ |
|---|---|---|
| RP session | Ứng dụng của bên thứ ba | Cookie phiên của shop.example.com |
| OP session | OpenID Provider | Cookie đăng nhập tại login.example.com |
| API authorization | Authorization server và resource server | Access token, refresh token, trạng thái consent |
| Phiên ở RP khác | Từng ứng dụng độc lập | Mail, CRM và portal cùng đăng nhập qua một OP |
| Phiên trên thiết bị khác | Browser/app trên thiết bị đó | Laptop và điện thoại đang đăng nhập cùng tài khoản |

Ví dụ: Alice đăng nhập vào portal bằng OP của công ty. Portal xác minh ID token và tạo RP session riêng. Sau đó Alice mở mail và CRM; mỗi ứng dụng tạo phiên riêng của mình. Nếu Alice chỉ logout khỏi portal, cookie phiên của portal có thể bị xóa trong khi phiên OP, mail và CRM vẫn tồn tại.

Nếu Alice logout khỏi OP, OP kết thúc phiên của nó theo chính sách. Các RP khác chỉ biết sự kiện này nếu chúng được cấu hình cơ chế logout phối hợp và nhận được thông báo hợp lệ. Một RP không thể xóa cookie thuộc domain của RP khác hoặc domain OP.

## 3. Local logout: đăng xuất khỏi ứng dụng RP

Local logout kết thúc phiên của ứng dụng hiện tại. Đây là thao tác mà ứng dụng có thể kiểm soát trực tiếp.

Một quy trình local logout phía server thường gồm:

1. Xác định phiên hiện tại từ cookie hoặc credential phiên được hỗ trợ.
2. Kiểm tra request logout theo chính sách CSRF và session binding.
3. Đánh dấu RP session là revoked/terminated trong session store.
4. Xóa hoặc vô hiệu hóa token record gắn với phiên theo chính sách.
5. Thu hồi refresh token hoặc token liên quan nếu ứng dụng có quyền và chính sách yêu cầu.
6. Gửi Set-Cookie để xóa cookie phiên với đúng tên, Path, Domain và thuộc tính tương ứng.
7. Chuyển người dùng tới trang xác nhận đã đăng xuất hoặc trang công khai.
8. Ghi audit event không chứa session ID hay token.

### 3.1. Vô hiệu hóa server-side trước khi xóa cookie

Chỉ xóa cookie ở browser là chưa đủ. Một bản sao cookie đã bị đánh cắp vẫn có thể được gửi từ thiết bị khác nếu server còn chấp nhận session record tương ứng.

Server cần vô hiệu hóa session ID trong session store. Với session phân tán, trạng thái thu hồi phải được chia sẻ giữa các instance. Nếu dùng cache, cần bảo đảm cache invalidation đủ nhanh cho mức rủi ro của ứng dụng.

### 3.2. Xóa cookie đúng cách

Cookie chỉ bị browser xóa khi response đặt lại cookie cùng tên và cùng phạm vi Domain/Path phù hợp, với thời hạn đã hết hoặc Max-Age bằng 0.

Ví dụ:

    Set-Cookie: __Host-app_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax

Thuộc tính trong ví dụ cần khớp với cookie đã tạo. Với tiền tố __Host-, cookie phải có Secure, Path=/ và không có Domain. Nếu cookie ban đầu dùng Path hoặc Domain khác, response xóa cookie phải xử lý đúng phạm vi đó.

### 3.3. Logout cần chống CSRF

Một website ngoài có thể cố khiến browser của người dùng gửi request logout tới ứng dụng. Đây là logout CSRF: nạn nhân bị đăng xuất ngoài ý muốn, có thể gây gián đoạn hoặc tạo điều kiện cho một số kịch bản đăng nhập nhầm tài khoản sau đó.

Biện pháp:

- Dùng POST cho thao tác logout làm thay đổi trạng thái.
- Áp dụng CSRF token hoặc cơ chế chống request giả mạo phù hợp.
- Kiểm tra Origin/Referer theo chính sách khi khả thi.
- Cấu hình SameSite cho cookie phiên như một lớp bổ sung.
- Không thực hiện logout chỉ bằng một GET không có kiểm soát.

Không dựa riêng vào SameSite hoặc CORS để bảo vệ endpoint logout.

## 4. RP logout và OP logout khác nhau thế nào?

| Hành động | Kết thúc phiên RP hiện tại? | Kết thúc phiên OP? | Tác động tới RP khác? |
|---|---|---|---|
| Local logout | Có, nếu server invalidates session | Không nhất thiết | Không trực tiếp |
| RP-Initiated Logout | RP nên kết thúc hoặc đánh dấu phiên theo quy trình của mình; đồng thời điều hướng tới OP | OP được yêu cầu kết thúc phiên | Có thể phối hợp qua front/back-channel nếu được cấu hình |
| OP logout trực tiếp | Không tự động nếu RP không nhận thông báo | Có | Các RP được tích hợp logout có thể nhận thông báo |
| Back-Channel Logout | RP nhận thông báo server-to-server và invalidates phiên phù hợp | Thường là một phần của quy trình logout OP | Có thể tác động nhiều RP đã đăng ký |
| Front-Channel Logout | RP được điều hướng/nhúng trong browser để thực hiện logout | Thường được OP khởi tạo | Phụ thuộc browser và cookie policy |

Đăng xuất khỏi RP là điều kiện quan trọng để bảo vệ dữ liệu cục bộ. Đăng xuất khỏi OP là thao tác khác, có thể cần điều hướng browser tới endpoint của OP. Cả hai cần được phối hợp theo thiết kế của ứng dụng.

## 5. RP-Initiated Logout

RP-Initiated Logout cho phép ứng dụng yêu cầu OP kết thúc phiên đăng nhập. OP công bố endpoint logout trong OpenID Provider Configuration, thường qua metadata có tên end_session_endpoint.

Quy trình khái quát:

1. RP xác định người dùng đã yêu cầu logout từ phiên hợp lệ.
2. RP lưu thông tin cần thiết cho giao dịch logout, bao gồm state ngẫu nhiên nếu cần quay lại ứng dụng.
3. RP có thể kết thúc local session trước khi điều hướng, hoặc đánh dấu phiên ở trạng thái logout-pending theo thiết kế để tránh tiếp tục truy cập tài nguyên.
4. RP điều hướng browser tới end_session_endpoint của OP.
5. RP gửi các tham số được hỗ trợ như id_token_hint, post_logout_redirect_uri và state.
6. OP xử lý yêu cầu, có thể hỏi người dùng xác nhận hoặc thực hiện logout theo policy.
7. OP điều hướng browser về post_logout_redirect_uri đã đăng ký nếu request và policy hợp lệ.
8. RP xác minh state được trả về, sau đó hiển thị kết quả hoặc trang công khai.

RP phải lấy end_session_endpoint từ metadata của issuer đã được tin cậy. Không nhận logout URL tùy ý từ query parameter, dữ liệu người dùng hoặc token chưa xác minh.

### 5.1. id_token_hint

id_token_hint là ID token đã được OP phát hành trước đó, được RP gửi làm gợi ý về phiên/người dùng cần đăng xuất. Nó giúp OP xác định ngữ cảnh phiên mà RP đang yêu cầu kết thúc.

Lưu ý:

- Chỉ gửi ID token thuộc đúng issuer và client đã xác minh.
- Không dùng access token thay id_token_hint.
- Không đưa ID token vào URL log hoặc analytics không được bảo vệ.
- Không xem id_token_hint là bằng chứng duy nhất rằng người đang mở browser hiện tại là chủ thể của token.
- OP có thể có chính sách riêng về việc chấp nhận ID token đã hết hạn làm hint; RP cần tuân theo đặc tả và tài liệu của OP.

ID token hint là dữ liệu nhạy cảm. Tránh lưu hoặc truyền rộng hơn mức cần thiết.

### 5.2. post_logout_redirect_uri

post_logout_redirect_uri là địa chỉ OP được yêu cầu điều hướng browser về sau khi logout. Để ngăn open redirect, URI này phải được đăng ký trước với OP cho client tương ứng và phải khớp theo quy tắc đăng ký của OP.

Không:

- Nhận URI bất kỳ từ người dùng rồi chuyển thẳng cho OP.
- Dùng wildcard rộng cho domain hoặc path nếu không có policy an toàn.
- Cho phép URL ngoài danh sách đăng ký.
- Dựa vào việc URL dùng HTTPS mà bỏ qua kiểm tra đăng ký.

Nếu không có redirect URI hợp lệ, OP có thể hiển thị trang logout mặc định hoặc từ chối điều hướng theo policy.

### 5.3. state

state là giá trị ngẫu nhiên do RP tạo trước khi điều hướng tới OP. Nếu OP trả state về cùng kết quả logout, RP đối chiếu nó với giao dịch đang chờ để ràng buộc response với request ban đầu.

state nên:

- Đủ ngẫu nhiên và không thể đoán.
- Gắn với browser/session transaction đã khởi tạo.
- Có thời hạn ngắn và chỉ dùng một lần.
- Không chứa access token, refresh token, session ID hoặc dữ liệu nhạy cảm.
- Được kiểm tra trước khi xử lý nội dung callback.

Không dùng state như một URL tùy ý hoặc một nơi lưu thông tin người dùng không được mã hóa.

### 5.4. Ví dụ request logout

Request điều hướng minh họa:

    GET https://login.example.com/oidc/logout
        ?id_token_hint=ID_TOKEN
        &post_logout_redirect_uri=https%3A%2F%2Fportal.example.com%2Flogged-out
        &state=RANDOM_LOGOUT_STATE

Endpoint và tham số thực tế phải lấy từ metadata và cấu hình của OP. Ví dụ này chỉ mô tả dạng tổng quát; không được hard-code endpoint của nhà cung cấp khác vào mọi môi trường.

## 6. Xử lý callback sau logout

Khi OP điều hướng browser trở lại RP:

1. RP nhận callback tại URI đã đăng ký.
2. RP tìm logout transaction theo state.
3. RP xác minh state khớp, còn hạn, đúng browser/session context và chưa được sử dụng.
4. RP đánh dấu transaction hoàn tất.
5. RP hiển thị trang đã đăng xuất hoặc trang công khai.

Không tạo lại phiên đăng nhập chỉ vì callback thành công. Không coi callback là bằng chứng rằng mọi RP khác hoặc mọi token đã bị thu hồi.

Nếu state thiếu hoặc không khớp, không xử lý response như một logout transaction hợp lệ. Có thể hiển thị trạng thái logout cục bộ đã hoàn tất nếu RP đã invalidates local session trước khi redirect, nhưng không tin callback sai để thực hiện hành động bảo mật khác.

## 7. Front-Channel Logout

Front-Channel Logout cho phép OP yêu cầu RP thực hiện logout thông qua browser của người dùng, thường bằng cách điều hướng hoặc tải một URL của RP trong một iframe trên trang logout của OP.

OP và RP cần đăng ký endpoint front-channel phù hợp. Theo Front-Channel Logout specification, OP gửi tham số iss và, khi cần định danh phiên cụ thể, sid tới endpoint đã đăng ký qua browser. Cấu hình frontchannel_logout_session_required cho biết RP yêu cầu OP cung cấp sid hay không. Nếu không có sid, RP phải áp dụng phạm vi logout rộng hơn theo hợp đồng đăng ký, giới hạn trong các phiên gắn với issuer đó; không xóa phiên thuộc issuer khác.

### 7.1. Cách hoạt động

1. Người dùng logout tại OP.
2. OP xác định các RP đã tham gia phiên và hỗ trợ front-channel logout.
3. OP tải endpoint logout của từng RP trong browser, thường thông qua iframe.
4. RP nhận thông báo và cố gắng xác định session liên quan.
5. RP invalidates phiên phù hợp và dọn trạng thái browser-side nếu có thể.

### 7.2. Giới hạn của front-channel

Front-channel phụ thuộc browser và chính sách cookie:

- Third-party cookie blocking có thể khiến RP không đọc được cookie phiên trong iframe.
- Tracking prevention hoặc extension có thể chặn iframe/request.
- Browser có thể đóng tab hoặc ngắt kết nối trước khi mọi RP hoàn tất.
- Một RP có thể không phản hồi hoặc endpoint lỗi.
- Một thông báo chỉ tới browser hiện tại không tự xóa phiên trên thiết bị khác.

Vì vậy, front-channel hữu ích để phối hợp trạng thái ở browser nhưng không nên là cơ chế duy nhất nếu ứng dụng cần logout đáng tin cậy giữa nhiều server/instance.

### 7.3. Xác minh nguồn và giới hạn tác động

Không nên xóa toàn bộ session store chỉ vì một request GET tới front-channel endpoint. RP phải kiểm tra issuer và định danh session theo đặc tả, đồng thời giới hạn thao tác vào phiên tương ứng.

Nếu không thể xác định phiên chính xác, cần xử lý theo policy an toàn đã thiết kế; không dùng tham số sid hoặc sub chưa được xác minh làm điều kiện xóa tài khoản hoặc dữ liệu nghiệp vụ.

## 8. Back-Channel Logout

Back-Channel Logout cho phép OP gửi thông báo logout trực tiếp từ server tới server của RP, không phụ thuộc browser đang mở. Đây là cơ chế phù hợp hơn cho việc invalidates phiên server-side khi người dùng đăng xuất khỏi OP hoặc khi OP kết thúc session theo policy.

OP gửi HTTP POST tới backchannel_logout_uri đã đăng ký của RP, với Logout Token trong tham số form logout_token theo đặc tả. Logout Token là JWT theo Back-Channel Logout specification, không phải access token và không được gửi tới resource API.

### 8.1. Các claim quan trọng của Logout Token

Logout Token cần được kiểm tra theo profile, bao gồm:

| Claim | Vai trò |
|---|---|
| iss | Issuer phải là OP đã được RP tin cậy |
| aud | Phải bao gồm client ID của RP |
| iat | Thời điểm phát hành; RP kiểm tra độ mới theo policy |
| jti | Định danh duy nhất để chống phát lại |
| events | Phải chứa sự kiện có tên URI **http://schemas.openid.net/event/backchannel-logout** |
| sid | Session ID tại OP để xác định phiên cụ thể nếu có |
| sub | Subject để xác định các phiên của người dùng nếu được dùng theo profile |

Logout Token phải có sid hoặc sub theo quy tắc của đặc tả; nếu có cả hai, RP có thể dùng chúng để xác định đúng phạm vi phiên. Logout Token không được có nonce. RP phải từ chối token có nonce vì nonce không thuộc profile logout token.

Header typ phải mang giá trị **logout+jwt** theo đặc tả Back-Channel Logout. Chữ ký phải được xác minh theo key set của OP đã tin cậy. Không dùng validator access token để xác minh Logout Token.

### 8.2. Xác minh Logout Token

RP cần:

1. Chỉ nhận Logout Token tại backchannel endpoint đã đăng ký.
2. Xác minh chữ ký bằng key thuộc JWKS của OP đã cấu hình.
3. Kiểm tra iss khớp OP.
4. Kiểm tra aud chứa client ID của RP.
5. Kiểm tra iat và giới hạn tuổi token theo policy.
6. Kiểm tra jti chưa được xử lý trước đó để chống replay.
7. Kiểm tra events chứa key **http://schemas.openid.net/event/backchannel-logout** với giá trị event object theo đặc tả.
8. Kiểm tra có sid hoặc sub và không có nonce.
9. Tìm các RP session phù hợp và invalidates đúng phạm vi.
10. Ghi nhận jti đã xử lý theo cách nguyên tử.

Không dùng sid hoặc sub để thực hiện hành động nếu token chưa được xác minh. Không chấp nhận Logout Token chỉ vì chữ ký hợp lệ mà bỏ qua issuer/audience/events.

### 8.3. Ánh xạ sid và sub tới phiên RP

Khi tạo RP session sau OIDC login, RP nên lưu mapping phù hợp:

    RP session:
      local_session_id
      issuer
      subject
      op_sid
      client_id
      created_at
      status

Khi nhận Logout Token:

- Nếu có sid, tìm các RP session thuộc issuer và OP session ID đó.
- Nếu chỉ có sub, xử lý phạm vi các phiên của subject theo quy tắc Back-Channel Logout và policy ứng dụng.
- Luôn giới hạn theo issuer và client registration.
- Không chỉ tìm theo sub toàn cục vì subject chỉ duy nhất trong phạm vi issuer.
- Không xóa các phiên của issuer khác có cùng chuỗi sub.

Việc mapping phải được tạo từ ID token đã xác minh và transaction đăng nhập hợp lệ. Không tin sid/sub do browser gửi lên.

## 9. Chống replay cho logout notification

Một Logout Token hợp lệ bị phát lại có thể làm RP lặp lại thao tác logout hoặc gây tải. RP nên lưu jti đã xử lý trong khoảng thời gian phù hợp với tuổi token và policy chống replay.

Thiết kế:

- Khóa replay cache theo issuer + client ID + jti.
- Thực hiện kiểm tra và ghi nhận jti nguyên tử.
- Giữ dấu vết đủ lâu để token không thể được chấp nhận lại trong cửa sổ hợp lệ.
- Rate limit endpoint và giới hạn kích thước request.
- Không ghi Logout Token nguyên vẹn vào log.

Logout là thao tác có thể được thực hiện idempotent: nếu phiên đã kết thúc, thông báo logout hợp lệ đến lần nữa không nên làm hệ thống khôi phục phiên hoặc gây lỗi dây chuyền. Tuy vậy, replay detection vẫn cần thiết để bảo vệ endpoint và phân biệt request mới với token bị phát lại.

## 10. Local logout, OP logout và token revocation

Đăng xuất và thu hồi token có liên quan nhưng không đồng nghĩa:

| Thao tác | Điều gì được thay đổi? | Điều gì không tự động xảy ra? |
|---|---|---|
| RP local logout | Phiên ứng dụng hiện tại bị invalidates | OP session và token có thể vẫn còn |
| RP-Initiated Logout | RP yêu cầu OP kết thúc phiên | Token đã phát hành không nhất thiết bị revoke |
| OP logout | Phiên đăng nhập tại OP kết thúc theo policy | RP session không tự mất nếu không có logout notification |
| Refresh token revocation | Không thể dùng refresh token bị revoke để xin token mới | Access token JWT đã phát hành có thể còn hợp lệ đến exp |
| Access token revocation | Token bị từ chối nếu resource server có cơ chế kiểm tra trạng thái phù hợp | Mọi API không kiểm tra trạng thái sẽ không tự biết ngay |
| Back-Channel Logout | RP nhận thông báo và invalidates phiên phù hợp | Không tự thay thế token revocation ở authorization server |

### 10.1. Vì sao local session cần bị invalidates độc lập?

Một RP có thể đã tạo cookie phiên và session record sau login. Nếu chỉ điều hướng tới OP logout nhưng không invalidates local session, người dùng có thể quay lại RP bằng cookie cũ và vẫn được đăng nhập.

Do đó, RP nên có quy trình local logout rõ ràng, độc lập với việc OP có sẵn sàng hay không. Có thể giữ một logout transaction tối thiểu để hoàn tất redirect/callback, nhưng quyền truy cập vào tài nguyên cần bị chặn ngay khi local session đã được kết thúc.

### 10.2. Vì sao revoke refresh token chưa đủ?

Refresh token revocation ngăn client lấy access token mới bằng refresh token đó. Một access token JWT đã phát hành có thể tiếp tục được resource server chấp nhận đến khi hết hạn nếu server chỉ kiểm tra chữ ký và claim thời gian.

Nếu cần thu hồi access token nhanh:

- Dùng opaque token với introspection nếu kiến trúc hỗ trợ.
- Dùng denylist hoặc trạng thái thu hồi có đồng bộ phù hợp.
- Dùng access token ngắn hạn để giảm cửa sổ rủi ro.
- Cân nhắc sender-constrained token theo khả năng của authorization server/resource server.

Không tuyên bố logout đã thu hồi mọi access token nếu hệ thống không có cơ chế thực hiện điều đó.

## 11. Logout nhiều thiết bị và nhiều phiên

Người dùng có thể đăng nhập trên nhiều thiết bị, browser profile hoặc ứng dụng. Logout tại một RP thường chỉ kết thúc phiên hiện tại. OP có thể hỗ trợ kết thúc một phiên hoặc mọi phiên, nhưng phạm vi phụ thuộc chức năng và policy của OP.

Một thiết kế quản lý phiên tốt nên:

- Cho người dùng xem các phiên/thiết bị đang hoạt động nếu sản phẩm hỗ trợ.
- Cho phép kết thúc phiên hiện tại hoặc tất cả phiên theo quyền và policy.
- Gắn RP session với issuer, subject và sid khi có.
- Xử lý Back-Channel Logout để cập nhật session store.
- Có cơ chế thu hồi refresh token/token family tương ứng.
- Không dùng sub đơn lẻ làm khóa toàn cục giữa các issuer.
- Gửi thông báo bảo mật cho người dùng khi có sự kiện logout/revoke bất thường nếu phù hợp.

Nếu OP không hỗ trợ logout liên kết, ứng dụng vẫn phải kết thúc phiên cục bộ và cung cấp chức năng revoke/re-authentication trong phạm vi mà mình kiểm soát.

## 12. Ứng dụng web, SPA và BFF

### 12.1. Web app/BFF

Với BFF, backend giữ RP session và token. Khi người dùng logout:

1. Backend xác thực logout request và kiểm tra CSRF.
2. Backend invalidates local session.
3. Backend xóa cookie phiên bằng Set-Cookie phù hợp.
4. Backend xử lý refresh token revocation theo policy.
5. Nếu người dùng chọn logout khỏi OP, backend điều hướng browser tới end_session_endpoint với tham số đã đăng ký.
6. Backend xác minh state khi browser quay lại.

BFF có thể nhận Back-Channel Logout trực tiếp và invalidates session record mà không cần browser. Đây là cách giảm phụ thuộc vào third-party cookie và iframe.

### 12.2. SPA

SPA có thể dùng OIDC client library để thực hiện RP-Initiated Logout và điều hướng browser tới OP. SPA vẫn phải xóa trạng thái local, nhưng nếu refresh token hoặc session state nằm ở backend/BFF thì việc kết thúc phiên cần được backend xác nhận.

Không chỉ xóa dữ liệu trong localStorage rồi tuyên bố OP session đã kết thúc. Browser có thể vẫn còn cookie đăng nhập tại OP và lần đăng nhập sau có thể được thực hiện im lặng.

Nếu SPA giữ token phía browser, cần xử lý xóa token khỏi memory/storage, refresh-token revocation theo khả năng và bảo vệ logout request khỏi CSRF hoặc open redirect.

### 12.3. Mobile/native

Ứng dụng native có thể mở browser hệ thống để thực hiện OP logout. Cookie OP thuộc browser/user-agent và không nhất thiết nằm trong cookie jar riêng của ứng dụng.

Ứng dụng cần:

- Xóa local app session và credential trong secure storage theo policy.
- Thực hiện OP logout qua endpoint đã tin cậy nếu người dùng chọn logout provider.
- Không giả định xóa dữ liệu app sẽ xóa phiên browser của OP.
- Xử lý callback bằng redirect URI/deep link đã đăng ký và state đã ràng buộc với giao dịch.
- Hỗ trợ thu hồi phiên hoặc refresh token khi có thể.

Đóng browser hoặc app không phải bằng chứng rằng logout đã hoàn tất.

## 13. Bảo vệ redirect và điều hướng sau logout

Logout thường có redirect qua nhiều domain, vì vậy open redirect là rủi ro quan trọng.

Biện pháp:

- Chỉ dùng end_session_endpoint từ metadata OP đã tin cậy.
- Chỉ dùng post_logout_redirect_uri đã đăng ký cho client.
- Kiểm tra state khi callback.
- Không nhận URL đích từ query parameter không được kiểm soát.
- Không đặt token hoặc session ID trong URL callback.
- Không hiển thị dữ liệu riêng tư trên trang logged-out.
- Dùng HTTPS cho endpoint và redirect URI.

Nếu OP không trả về callback hoặc người dùng đóng browser, local logout vẫn phải hoàn tất. Không giữ phiên cũ chỉ để đợi OP phản hồi.

## 14. Xử lý lỗi và trạng thái không đồng bộ

Logout liên quan nhiều hệ thống nên có thể xảy ra partial failure:

| Tình huống | Cách xử lý |
|---|---|
| RP local session đã invalidates nhưng OP endpoint lỗi | Giữ local logout hoàn tất; thông báo OP logout chưa xác nhận nếu cần |
| OP logout thành công nhưng callback bị mất | Không khôi phục RP session; có thể yêu cầu người dùng tiếp tục từ trang công khai |
| Back-channel endpoint của RP tạm thời lỗi | OP có thể retry theo policy; RP cần idempotent handler và telemetry |
| Front-channel iframe bị browser chặn | Không dựa vào front-channel làm cơ chế duy nhất; dùng back-channel nếu có |
| Refresh token revoke thành công nhưng access token còn hạn | API xử lý theo access-token validation/revocation policy |
| Logout Token bị phát lại | Từ chối jti đã xử lý và ghi nhận sự kiện |
| sid không tìm thấy trong RP session store | Xử lý idempotent, ghi log tham chiếu và không xóa phiên khác |
| state callback sai hoặc hết hạn | Không tin callback; local logout đã hoàn tất vẫn được giữ |

Không được tự động đăng nhập lại người dùng sau logout chỉ vì một request nền còn chạy. Các request đang chờ cần nhận trạng thái session terminated và dừng xử lý.

## 15. Mô hình dữ liệu và xử lý sự kiện

Một mô hình khái niệm:

    rp_session:
      local_session_id
      issuer
      subject
      op_sid
      client_id
      status
      created_at
      terminated_at

    logout_transaction:
      transaction_id
      browser_session_reference
      state_hash
      issuer
      created_at
      expires_at
      status

    processed_logout_token:
      issuer
      client_id
      jti
      iat
      processed_at

Các ràng buộc:

- RP session mapping được tạo từ ID token đã xác minh.
- Subject luôn được hiểu trong phạm vi issuer.
- Logout transaction có thời hạn và chỉ dùng một lần.
- Logout Token jti được lưu theo issuer/client để chống replay.
- Xử lý logout idempotent.
- Session đã terminated không được chuyển lại active do callback hoặc request cũ.
- Không lưu ID token, Logout Token hoặc access token nguyên vẹn trong audit record.

Pseudocode khái niệm cho Back-Channel Logout:

    function handleBackChannelLogout(jwt):
        claims = verifyLogoutToken(
            jwt,
            trustedIssuer = configuredIssuer,
            expectedAudience = registeredClientId
        )

        require claims.events contains backchannelLogoutEvent
        require claims.iat is within accepted time window
        require claims.jti exists
        require claims.nonce is absent
        require claims.sid exists OR claims.sub exists

        atomically:
            if jtiAlreadyProcessed(claims.iss, clientId, claims.jti):
                return ALREADY_PROCESSED

            markJtiProcessed(claims.iss, clientId, claims.jti)

            sessions = findSessions(
                issuer = claims.iss,
                sid = claims.sid,
                sub = claims.sub,
                clientId = clientId
            )

            invalidateMatchingSessions(sessions)

        return ACCEPTED

Pseudocode chỉ mô tả logic. Việc xác minh chữ ký, claim, event URI và điều kiện token phải dùng thư viện OIDC/JOSE đáng tin cậy và tuân thủ Back-Channel Logout specification.

## 16. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ xóa cookie browser | Session ID bị đánh cắp vẫn có thể được server chấp nhận | Invalidate session record phía server |
| Local logout được coi là OP logout | Người dùng vẫn có phiên tại OP và có thể đăng nhập lại im lặng | Tách rõ hai hành động và giao diện |
| OP logout được coi là đã xóa mọi RP session | Ứng dụng khác vẫn có thể giữ phiên nếu không nhận notification | Dùng front/back-channel logout và local session handling |
| Revoke refresh token được coi là revoke access token tức thời | JWT access token có thể còn hiệu lực đến exp | Có introspection/denylist hoặc token lifetime phù hợp |
| Dùng redirect URI do người dùng gửi | Open redirect hoặc phishing sau logout | Chỉ dùng URI đã đăng ký |
| Không kiểm tra state | Callback logout có thể bị giả mạo hoặc gắn nhầm transaction | State ngẫu nhiên, ràng buộc session và dùng một lần |
| Dùng access token làm id_token_hint | Sai loại credential và có thể lộ token | Dùng ID token hợp lệ thuộc đúng RP |
| Chấp nhận Logout Token chỉ dựa chữ ký | Token từ issuer/audience sai hoặc sai event có thể kết thúc phiên | Kiểm tra đầy đủ Logout Token profile |
| Không chống replay jti | Logout notification bị phát lại | Lưu jti đã xử lý theo issuer/client |
| Xóa mọi phiên chỉ theo sub | Có thể xóa phiên của issuer hoặc client khác | Ràng buộc issuer, client, sid/sub |
| Phụ thuộc hoàn toàn vào front-channel iframe | Browser có thể chặn cookie hoặc iframe | Dùng back-channel và local invalidation |
| GET logout không có CSRF defense | Website khác có thể ép người dùng logout | POST, CSRF token, Origin và SameSite phù hợp |

## 17. Checklist triển khai logout

- [ ] Phân biệt local RP logout với OP logout trong UX và xử lý server-side.
- [ ] Local logout invalidates session record trước khi chỉ xóa cookie.
- [ ] Cookie được xóa với đúng tên, Domain/Path và thuộc tính.
- [ ] Logout endpoint có CSRF protection; không thay đổi trạng thái chỉ bằng GET tùy tiện.
- [ ] OP end_session_endpoint lấy từ metadata của issuer đã tin cậy.
- [ ] id_token_hint là ID token thuộc đúng issuer/client, không phải access token.
- [ ] post_logout_redirect_uri đã đăng ký và khớp policy của OP.
- [ ] state ngẫu nhiên, gắn với browser transaction, có hạn và dùng một lần.
- [ ] Callback không khôi phục local session đã kết thúc.
- [ ] Front-Channel Logout có kiểm tra issuer/session và hiểu giới hạn third-party cookie.
- [ ] Back-Channel Logout xác minh typ=logout+jwt, chữ ký, iss, aud, iat, jti, event URI, sid/sub và không có nonce.
- [ ] jti được chống replay bằng lưu trữ nguyên tử.
- [ ] Mapping RP session gắn với issuer, client và sid/sub đã xác minh.
- [ ] Xử lý logout idempotent và không xóa phiên không liên quan.
- [ ] Token revocation được tách khỏi session invalidation.
- [ ] Có cách xử lý access token còn hiệu lực sau khi refresh token bị revoke.
- [ ] Multi-device/session được quản lý theo policy rõ ràng.
- [ ] Log/audit không chứa cookie, session ID, ID token, Logout Token hoặc access token nguyên vẹn.
- [ ] Có telemetry và kiểm thử partial failure, replay, state mismatch và browser cookie restrictions.

## 18. Bài tập thực hành

1. Alice logout khỏi portal nhưng vẫn có thể mở mail mà không nhập lại mật khẩu. Giải thích trạng thái nào đã kết thúc và trạng thái nào còn tồn tại.
2. Một ứng dụng chỉ xóa cookie nhưng không invalidates session store. Phân tích rủi ro nếu cookie bị đánh cắp trước đó.
3. Thiết kế RP-Initiated Logout request với id_token_hint, post_logout_redirect_uri và state. Nêu nguồn tin cậy của endpoint và redirect URI.
4. OP gửi Back-Channel Logout Token có sid nhưng không có sub. RP cần tìm và invalidates những session nào?
5. Một Logout Token có chữ ký hợp lệ nhưng aud không chứa client ID của RP. Giải thích vì sao phải từ chối.
6. Một browser chặn third-party cookies khiến front-channel iframe không đọc được session cookie. Đề xuất cơ chế bổ sung.
7. Refresh token đã bị revoke nhưng access token JWT còn hạn. Mô tả các cách resource server có thể giảm cửa sổ sử dụng token.
8. Hai request Back-Channel Logout cùng jti đến đồng thời. Thiết kế replay cache và session invalidation để xử lý nguyên tử.

## 19. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| RP | Relying Party, ứng dụng sử dụng OIDC |
| OP | OpenID Provider, bên xác thực người dùng và phát hành ID token |
| Local logout | Kết thúc phiên cục bộ tại RP |
| RP-Initiated Logout | RP yêu cầu OP kết thúc phiên |
| Front-Channel Logout | OP phối hợp logout thông qua browser |
| Back-Channel Logout | OP gửi Logout Token trực tiếp tới endpoint server của RP |
| end_session_endpoint | Endpoint logout do OP công bố trong metadata |
| id_token_hint | ID token được gửi làm gợi ý phiên cần logout |
| post_logout_redirect_uri | URI đã đăng ký để OP điều hướng browser sau logout |
| state | Giá trị ràng buộc logout response với transaction ban đầu |
| Logout Token | JWT thông báo logout theo Back-Channel Logout specification |
| sid | Session identifier do OP quản lý |
| jti | JWT ID, hỗ trợ chống replay |
| Session invalidation | Vô hiệu hóa phiên ở phía server |
| Token revocation | Thu hồi token theo cơ chế authorization server hỗ trợ |
| Logout CSRF | Tấn công khiến browser gửi request logout ngoài ý muốn |

Logout OIDC là một quy trình phối hợp giữa phiên cục bộ của RP, phiên đăng nhập tại OP và credential đã phát hành. Local logout phải invalidates phiên của ứng dụng ngay cả khi OP không phản hồi. RP-Initiated Logout giúp yêu cầu OP kết thúc phiên; Front-Channel và Back-Channel Logout giúp thông báo cho các RP khác. Token revocation vẫn là thao tác riêng. Phân biệt đúng các trạng thái và xác minh mọi callback/logout notification giúp tránh giữ phiên cũ, xóa nhầm phiên hoặc tuyên bố logout rộng hơn những gì hệ thống thực sự đã hoàn tất.
