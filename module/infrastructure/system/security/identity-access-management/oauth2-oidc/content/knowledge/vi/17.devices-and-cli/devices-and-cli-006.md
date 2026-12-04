# Ràng buộc phiên thiết bị với yêu cầu cấp quyền

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, thiết bị như TV, máy in, thiết bị hội nghị, thiết bị IoT hoặc CLI chạy trên máy chủ có thể khó mở trình duyệt, nhập mật khẩu hoặc hoàn tất luồng đăng nhập tương tác. **OAuth 2.0 Device Authorization Grant** (Device Flow, RFC 8628) giải quyết tình huống này bằng cách để thiết bị khởi tạo một yêu cầu cấp quyền, hiển thị mã cho người dùng và yêu cầu người dùng hoàn tất xác thực/consent trên một thiết bị khác có trình duyệt.

Điểm bảo mật cốt lõi là phải ràng buộc đúng ba thành phần: **yêu cầu cấp quyền đang chờ**, **thiết bị/tiến trình đã khởi tạo yêu cầu**, và **phiên người dùng đã xác thực tại trang xác minh**. Nếu thiếu ràng buộc này, kẻ tấn công có thể dụ người dùng nhập mã của thiết bị do kẻ tấn công kiểm soát, khiến người dùng vô tình cấp quyền cho thiết bị đó. Đây là dạng device-code phishing hoặc authorization phishing.

Device Flow là một grant của OAuth 2.0; khi yêu cầu có scope openid và provider hỗ trợ OIDC Device Flow, token response có thể chứa ID token để client xác minh người dùng. Access token vẫn đại diện cho quyền truy cập resource theo audience và scope. Bài học áp dụng chung cho thiết bị, CLI, web, mobile và dịch vụ, không phụ thuộc Java hay Spring Security.

## 1. Khi nào dùng Device Authorization Grant?

Device Flow phù hợp với thiết bị có giao diện nhập liệu hạn chế hoặc không có trình duyệt đủ khả năng thực hiện đăng nhập trực tiếp. Thiết bị có thể hiển thị một URL và mã ngắn; người dùng mở URL trên điện thoại hoặc máy tính, đăng nhập tại authorization server và nhập mã để xác nhận yêu cầu.

Ví dụ:

- TV hiển thị mã để người dùng liên kết tài khoản xem nội dung.
- CLI trên máy chủ từ xa yêu cầu người vận hành xác thực bằng trình duyệt trên laptop.
- Thiết bị hội nghị cần truy cập lịch làm việc của tổ chức.
- Thiết bị kiểm kê cần được đăng ký vào tenant và cấp quyền đọc dữ liệu.
- Máy in doanh nghiệp cần kết nối dịch vụ quản lý thiết bị.

Device Flow không phải lựa chọn mặc định cho mọi ứng dụng. Nếu client có trình duyệt và có thể thực hiện Authorization Code Flow với PKCE, nên cân nhắc luồng đó. Device Flow dành cho trường hợp trải nghiệm tương tác trực tiếp trên thiết bị bị hạn chế.

## 2. Các thành phần và mã trong Device Flow

Device Authorization Grant dùng hai loại mã có vai trò khác nhau:

- **device_code:** mã dài, ngẫu nhiên và khó đoán mà thiết bị dùng để polling token endpoint. Đây là bí mật giao dịch; người khác lấy được mã có thể thử hoàn tất yêu cầu thay cho thiết bị.
- **user_code:** mã ngắn, dễ nhập mà người dùng nhập tại verification URI để tìm yêu cầu đang chờ. Mã này được thiết kế để nhập bằng tay, nên entropy thấp hơn và cần rate limit mạnh.
- **verification_uri:** địa chỉ chính thức nơi người dùng đăng nhập và nhập user_code.
- **verification_uri_complete:** URI có thể chứa sẵn user_code để giảm thao tác nhập. Cần bảo vệ vì nó mang thông tin liên kết đến giao dịch đang chờ.
- **expires_in:** thời gian yêu cầu cấp quyền còn hiệu lực.
- **interval:** khoảng thời gian tối thiểu giữa các lần polling token endpoint.

Không được nhầm device_code với user_code. Thiết bị giữ device_code; người dùng nhập user_code. User_code không phải access token, không phải mật khẩu người dùng và không tự nó cấp quyền truy cập API.

## 3. Tổng quan luồng Device Authorization

Thiết bị trước tiên gửi Device Authorization Request đến device authorization endpoint. Authorization server trả device_code, user_code, verification_uri, expires_in và interval. Thiết bị hiển thị hướng dẫn cho người dùng và bắt đầu polling token endpoint theo interval.

Người dùng mở verification URI trên thiết bị thứ hai, xác thực với authorization server, nhập user_code và xem yêu cầu đang chờ. Sau khi người dùng chấp thuận, authorization server đánh dấu giao dịch đã được phê duyệt. Thiết bị tiếp tục polling và nhận token response khi yêu cầu hoàn tất.

~~~mermaid
sequenceDiagram
    participant D as Thiết bị / CLI
    participant AS as Authorization Server
    participant U as Người dùng
    participant B as Trình duyệt trên thiết bị khác
    participant API as Resource Server
    D->>AS: Device Authorization Request
    AS-->>D: device_code, user_code, verification_uri, interval, expires_in
    D->>U: Hiển thị URL và user_code
    U->>B: Mở verification_uri
    B->>AS: Đăng nhập và nhập user_code
    AS->>AS: Xác thực người dùng và hiển thị client/scope
    U->>AS: Chấp thuận hoặc từ chối
    AS->>AS: Gắn quyết định vào device authorization transaction
    loop Poll theo interval
        D->>AS: Token Request với device_code
        AS-->>D: authorization_pending hoặc slow_down
    end
    AS-->>D: Access token (và ID token nếu OIDC)
    D->>API: Gọi API bằng access token
    API-->>D: Tài nguyên được phép
~~~

Người dùng không gửi mật khẩu cho thiết bị. Việc xác thực diễn ra trực tiếp tại authorization server trên trình duyệt của người dùng. Thiết bị chỉ nhận kết quả cấp quyền qua token endpoint sau khi authorization server ghi nhận quyết định.

## 4. Bước 1: thiết bị yêu cầu mã

Thiết bị gửi yêu cầu đến device authorization endpoint bằng client_id và các tham số được provider hỗ trợ. Ví dụ:

~~~http
POST /oauth2/device_authorization HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

client_id=tv-client&
scope=openid%20profile%20media.play
~~~

Authorization server kiểm tra client registration, scope, policy và điều kiện áp dụng Device Flow. Nếu hợp lệ, server trả response dạng:

~~~json
{
  "device_code": "LONG_RANDOM_DEVICE_CODE",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://identity.example.com/device",
  "verification_uri_complete": "https://identity.example.com/device?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
~~~

Đây là dữ liệu minh họa. Client phải dùng chính xác endpoint, format, giới hạn mã và policy do issuer công bố. Không tự tạo user_code hoặc device_code ở phía client rồi kỳ vọng authorization server chấp nhận.

## 5. Bước 2: hiển thị hướng dẫn xác minh an toàn

Thiết bị nên hiển thị tối thiểu:

- Tên miền xác minh chính thức, dễ đọc và có thể kiểm tra.
- User code cần nhập.
- Thời hạn mã còn hiệu lực hoặc thông báo mã sẽ hết hạn.
- Hướng dẫn không chia sẻ mã với người khác.
- Tên ứng dụng/thiết bị để người dùng đối chiếu tại trang xác minh.

Ví dụ nội dung trên TV hoặc CLI:

~~~text
Để kết nối thiết bị này:
1. Mở https://identity.example.com/device trên điện thoại hoặc máy tính.
2. Nhập mã WDJB-MJHT.
3. Kiểm tra tên thiết bị "Phòng họp tầng 4" và quyền được yêu cầu.
4. Chỉ chấp thuận nếu bạn vừa khởi tạo yêu cầu trên thiết bị này.

Mã hết hạn sau 10 phút.
~~~

Không hướng người dùng đến một domain gần giống hoặc URL do một bên không tin cậy cung cấp. Không rút gọn URL theo cách che giấu domain. CLI có thể in URL rõ ràng và dùng thao tác mở trình duyệt mặc định, nhưng người dùng vẫn cần xác nhận đúng domain.

## 6. Bước 3: người dùng xác thực và nhập user_code

Người dùng mở verification_uri trên một trình duyệt tin cậy. Authorization server xác thực người dùng bằng phương thức đăng nhập của mình, có thể yêu cầu MFA hoặc step-up authentication theo policy. Sau đó người dùng nhập user_code hoặc mở verification_uri_complete.

Trang xác minh phải kiểm tra user_code có tồn tại, chưa hết hạn, chưa bị dùng và thuộc client registration được phép. Nếu hợp lệ, trang hiển thị thông tin yêu cầu trước khi chấp thuận.

Trang xác minh không nên tiết lộ quá nhiều thông tin khi mã sai. Cần rate limit theo địa chỉ mạng, tài khoản, thiết bị, user_code và các tín hiệu rủi ro phù hợp. Nếu người dùng nhập sai nhiều lần, server có thể tạm khóa giao dịch hoặc yêu cầu bắt đầu lại.

## 7. Xác nhận người dùng phải gắn với đúng thiết bị và yêu cầu

Sau khi tìm thấy user_code, authorization server cần hiển thị thông tin đủ để người dùng nhận ra giao dịch đang được chấp thuận. Tùy provider và loại client, thông tin có thể gồm:

- Tên ứng dụng hoặc client đã đăng ký.
- Tên/loại thiết bị do client cung cấp, nếu provider có cơ chế xác minh/hiển thị.
- Tổ chức hoặc tenant liên quan.
- Scope và tài nguyên sẽ được truy cập.
- Thời điểm yêu cầu và thời hạn.
- Hành động cụ thể mà client có thể thực hiện.

Tên thiết bị là thông tin gợi ý, không phải bằng chứng mật mã về phần cứng. Kẻ tấn công có thể đặt tên thiết bị giống tên hợp lệ. Vì vậy, cần hướng dẫn người dùng chỉ chấp thuận khi họ vừa bắt đầu yêu cầu trên thiết bị của mình và thông tin hiển thị khớp với ngữ cảnh.

Không nên hiển thị một nút “Approve” chung chung mà không cho người dùng biết họ đang cấp quyền cho client nào và scope nào. Nếu provider hỗ trợ consent, cần thể hiện quyền ở dạng dễ hiểu và chỉ xin phạm vi tối thiểu.

## 8. Ràng buộc user_code với device authorization transaction

User_code là khóa tra cứu ngắn để người dùng tìm yêu cầu đang chờ. Authorization server phải ánh xạ nó tới đúng một transaction record chứa thông tin giao dịch. Không được chỉ lưu user_code rời rạc rồi xử lý quyết định mà không kiểm tra trạng thái và thời hạn.

Transaction record phía server có thể gồm:

| Trường | Mục đích |
|---|---|
| transaction_id | Định danh nội bộ của yêu cầu |
| device_code_hash | Giá trị băm/đại diện bảo vệ cho device_code |
| user_code_hash | Giá trị băm/đại diện cho user_code nếu thiết kế cho phép |
| client_id | Client registration đã khởi tạo |
| scope | Quyền được yêu cầu |
| resource/audience | Tài nguyên đích nếu provider hỗ trợ |
| created_at / expires_at | Thời điểm tạo và hết hạn |
| polling_interval | Khoảng polling tối thiểu |
| status | pending, approved, denied, expired, consumed |
| authenticated_user_id | Người dùng đã xác thực và ra quyết định |
| approved_at | Thời điểm chấp thuận |
| device_context | Metadata thiết bị đã được kiểm soát và làm sạch |

Server cần bảo đảm user_code ánh xạ đến đúng transaction, device_code thuộc cùng transaction và quyết định của người dùng không thể bị áp dụng sang một giao dịch khác. Khi token được cấp, transaction phải được tiêu thụ theo cách nguyên tử để không cấp token nhiều lần từ cùng một device authorization request.

## 9. Ràng buộc phiên người dùng với quyết định cấp quyền

Người dùng có thể đã có phiên đăng nhập tại authorization server từ trước. Khi họ nhập user_code, authorization server phải gắn quyết định chấp thuận với principal đã được xác thực trong phiên hiện tại. Không chấp nhận một user ID do trình duyệt gửi lên làm bằng chứng danh tính.

Với yêu cầu nhạy cảm, provider có thể yêu cầu xác thực lại hoặc MFA trước khi approve. Chính sách có thể kiểm tra thời điểm xác thực, assurance level hoặc phương thức xác thực theo hợp đồng OIDC của provider. Không giả định một OP session cũ luôn đủ cho mọi giao dịch mới.

Cần tránh tình huống người dùng đang đăng nhập nhầm tài khoản trong trình duyệt. Trang xác minh nên hiển thị tài khoản đang đăng nhập và cho phép chuyển tài khoản trước khi chấp thuận. Nếu client cần gắn thiết bị vào một tổ chức, cần xác định tenant theo danh tính và policy đã xác minh, không tin tenant ID do thiết bị tự gửi.

## 10. Device-code phishing và authorization phishing

Kịch bản tấn công điển hình:

1. Kẻ tấn công khởi tạo Device Authorization Request cho client do chúng kiểm soát.
2. Authorization server trả user_code và verification URI.
3. Kẻ tấn công gửi user_code cho nạn nhân qua tin nhắn, cuộc gọi hoặc trang giả mạo, nói rằng đó là mã để xem nội dung, nhận quà hoặc sửa lỗi.
4. Nạn nhân mở đúng trang xác minh thật và nhập mã do kẻ tấn công cung cấp.
5. Trang xác minh có thể khiến nạn nhân chấp thuận client của kẻ tấn công nếu không hiển thị đủ thông tin hoặc người dùng không nhận ra giao dịch.
6. Kẻ tấn công tiếp tục polling bằng device_code của mình và nhận token.

Đây không nhất thiết là giả mạo trang đăng nhập. Người dùng có thể ở đúng domain thật nhưng vẫn cấp quyền cho sai thiết bị. Vì vậy, bảo vệ không chỉ là HTTPS và domain hợp lệ; phải làm rõ ai đang xin quyền và người dùng có thực sự vừa khởi tạo yêu cầu hay không.

Biện pháp giảm rủi ro:

- Hiển thị client name, thiết bị, scope, resource và tenant rõ ràng.
- Hướng dẫn người dùng không nhập mã do người khác gửi hoặc đọc qua điện thoại.
- Yêu cầu xác nhận giao dịch chủ động, không approve tự động.
- Rate limit user_code guessing và giới hạn số giao dịch đang chờ.
- Giới hạn thời gian sống của user_code/device_code.
- Gửi thông báo sau khi thiết bị được cấp quyền.
- Cho phép người dùng xem và thu hồi thiết bị đã liên kết.
- Giám sát mẫu tạo yêu cầu bất thường và nhiều lần approve từ cùng tài khoản.

## 11. Bảo vệ user_code và device_code

User_code ngắn nên có nguy cơ bị đoán hoặc dò tìm. Authorization server cần tạo mã với độ ngẫu nhiên phù hợp trong không gian mã được phép, tránh các ký tự dễ nhầm lẫn và áp dụng rate limiting. Không tiết lộ qua response hoặc thông báo liệu một mã cụ thể tồn tại nếu điều đó tạo điều kiện enumeration.

Device_code thường có entropy cao hơn và phải được coi là bí mật. Không ghi nó vào log, analytics, crash report hoặc URL hiển thị cho người dùng. Không đưa device_code vào clipboard hoặc giao diện không cần thiết.

Các kiểm soát:

- Device_code đủ dài, khó đoán, gắn một client và transaction.
- User_code ngắn gọn nhưng đủ không gian tìm kiếm khi kết hợp rate limit.
- Mỗi mã có TTL ngắn và chỉ dùng cho một giao dịch.
- Giới hạn số lần nhập sai và số giao dịch đang chờ.
- Xóa hoặc vô hiệu hóa mã khi approve, deny, expire hoặc cancel.
- Lưu trữ an toàn, không để mã xuất hiện trong log.
- Dùng HTTPS cho device authorization endpoint, verification URI và token endpoint.

Không sử dụng cùng một user_code lâu dài để liên kết thiết bị. Mỗi lần thiết bị yêu cầu cấp quyền cần một transaction mới.

## 12. Polling token endpoint đúng interval

Thiết bị không nhận callback redirect như Authorization Code Flow. Nó định kỳ polling token endpoint bằng device_code. Authorization server trả lỗi cho biết trạng thái giao dịch.

Các trạng thái thường gặp theo RFC 8628:

| Error | Ý nghĩa | Hành động của client |
|---|---|---|
| authorization_pending | Người dùng chưa hoàn tất xác minh/consent | Chờ và polling lại theo interval |
| slow_down | Client polling quá nhanh | Tăng interval theo yêu cầu server và tiếp tục chậm hơn |
| access_denied | Người dùng từ chối | Dừng polling và báo thất bại |
| expired_token | Device code hết hạn | Dừng polling, khởi tạo giao dịch mới nếu người dùng yêu cầu |
| invalid_request / invalid_grant tùy provider | Request sai hoặc giao dịch không còn hợp lệ | Dừng hoặc xử lý theo hợp đồng server |

Client phải tôn trọng interval ban đầu và phản hồi slow_down. Không polling liên tục hoặc tạo nhiều request song song cho cùng device_code. Polling quá nhanh gây tải, làm giảm khả năng phục vụ và có thể khiến authorization server tạm chặn client.

Ví dụ token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&
device_code=LONG_RANDOM_DEVICE_CODE&
client_id=tv-client
~~~

Đây là ví dụ tổng quát; phương thức client authentication và các tham số bổ sung phụ thuộc loại client và cấu hình provider. Public client không có client_secret tĩnh; confidential client phải dùng phương thức authentication đã đăng ký.

## 13. Token response và danh tính OIDC

Khi người dùng chấp thuận và client polling hợp lệ, authorization server trả access token. Nếu request có scope openid và provider hỗ trợ OIDC Device Flow, response có thể kèm ID token.

Ví dụ:

~~~json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "openid profile media.play",
  "id_token": "SIGNED_ID_TOKEN"
}
~~~

Client dùng access token để gọi resource server theo audience và scope. Nếu nhận ID token, client phải xác minh chữ ký và các claim theo OIDC trước khi tin danh tính người dùng. Không dùng access token để thay thế ID token trong mục đích xác thực, và không gửi ID token đến API như access token.

Device Flow không tự tạo RP session giống trình duyệt. Thiết bị cần lưu trạng thái đăng nhập hoặc token theo nền tảng, bảo vệ token ở vùng lưu trữ phù hợp và có cơ chế logout/revoke. Với thiết bị dùng chung, cần hiển thị rõ tài khoản đã liên kết và cung cấp chức năng sign out.

## 14. Scope và resource cần tối thiểu

Device Flow thường cấp quyền cho thiết bị thực hiện một nhóm chức năng cụ thể. Thiết bị TV có thể cần media.play; CLI triển khai có thể cần deployment.read hoặc deployment.create; thiết bị hội nghị có thể cần calendar.read.

Không xin scope rộng như admin hoặc wildcard nếu chức năng chỉ cần đọc một loại tài nguyên. Nếu authorization server hỗ trợ resource indicator, hãy chỉ định resource/audience phù hợp để token không thể dùng tùy tiện ở API khác.

Trang xác minh cần diễn giải scope thành quyền người dùng hiểu được. Ví dụ, thay vì chỉ hiển thị calendar.read, có thể ghi “Đọc lịch làm việc của bạn”. Không che giấu quyền truy cập nhạy cảm sau một mô tả chung chung.

## 15. Hết hạn, từ chối, hủy và cấp lại

Mỗi device authorization transaction cần trạng thái vòng đời rõ ràng:

~~~text
pending
  |---- user approves ----> approved
  |---- user denies ------> denied
  |---- expires ----------> expired
  |---- client cancels ---> cancelled
approved
  |---- token issued -----> consumed
~~~

Khi giao dịch hết hạn, device_code và user_code không được tái sử dụng. Thiết bị cần dừng polling, xóa mã cũ khỏi bộ nhớ và hiển thị hướng dẫn bắt đầu lại. Không tự động khởi tạo giao dịch mới liên tục nếu người dùng chưa yêu cầu.

Nếu người dùng từ chối, thiết bị phải dừng polling và không được tiếp tục dùng mã cũ. Nếu thiết bị bị hủy hoặc đóng giữa chừng, client nên hủy transaction khi provider hỗ trợ hoặc để transaction hết hạn nhanh theo TTL. Authorization server cần đảm bảo trạng thái deny/cancel/expire không thể bị ghi đè thành approved bởi request đến muộn.

## 16. Gắn token và phiên thiết bị với đúng thiết bị

Sau khi token được cấp, client cần lưu trạng thái phiên thiết bị sao cho token không bị trộn giữa các thiết bị hoặc các tài khoản khác nhau.

Một bản ghi thiết bị phía ứng dụng có thể gồm:

| Trường | Mục đích |
|---|---|
| device_record_id | Định danh bản ghi thiết bị nội bộ |
| client_id | Client registration |
| internal_user_id | Người dùng nội bộ đã được xác minh nếu có |
| issuer / subject | Danh tính OIDC đã xác minh khi dùng OIDC |
| token reference | Tham chiếu đến token/grant được lưu an toàn |
| granted_scope | Quyền được cấp |
| resource/audience | API đích |
| linked_at | Thời điểm liên kết |
| last_seen_at | Hoạt động gần nhất |
| status | active, revoked, expired |
| device_label | Tên thiết bị do policy cho phép hiển thị |

Không dùng device label làm bằng chứng danh tính. Không lưu token thô trong bảng hoặc log. Nên lưu token trong kho bí mật phù hợp, mã hóa và gắn với device record. Nếu token là bearer, cần bảo vệ khỏi truy cập trái phép và hỗ trợ thu hồi khi thiết bị mất.

## 17. CLI: hướng dẫn người vận hành mà không lộ bí mật

CLI thường chạy trên máy chủ từ xa hoặc terminal không có browser. Một trải nghiệm tốt có thể:

1. In verification URI chính thức.
2. In user_code đủ lớn và dễ sao chép.
3. Mở browser tự động nếu có thể, nhưng vẫn hiển thị hướng dẫn thủ công.
4. Poll theo interval được server trả về.
5. Hiển thị trạng thái pending/approved/denied/expired.
6. Không in device_code, access token, refresh token hoặc ID token.
7. Lưu token vào OS credential store hoặc secret store thích hợp nếu cần duy trì đăng nhập.
8. Có lệnh logout/revoke hoặc xóa credential cục bộ.

Ví dụ giao diện CLI:

~~~text
$ cloudctl login
Open https://identity.example.com/device
Enter code: WDJB-MJHT
Waiting for authorization...
Authorization completed.
Signed in to tenant: example-org
~~~

CLI không nên in toàn bộ token khi thành công. Nếu token bị đưa vào terminal history, shell transcript hoặc hệ thống ghi phiên, người khác có thể lấy và sử dụng. Cần tắt debug logging nhạy cảm và chỉ hiển thị thông tin phiên tối thiểu.

## 18. Thiết bị dùng chung và thay đổi người dùng

TV, kiosk, thiết bị hội nghị và máy tính dùng chung có thể được nhiều người sử dụng. Sau khi người dùng A cấp quyền, thiết bị không được tiếp tục hiển thị nội dung hoặc dữ liệu của A cho người dùng B mà không có policy rõ ràng.

Các kiểm soát:

- Hiển thị tài khoản hiện đang liên kết.
- Cung cấp sign out và unlink dễ tìm.
- Xóa token và local state khi sign out.
- Không lưu token trong vùng lưu trữ không bảo vệ.
- Có idle timeout và yêu cầu xác thực lại cho thao tác nhạy cảm.
- Xóa cache dữ liệu người dùng trước khi chuyển chủ thể.
- Hỗ trợ quản trị viên thu hồi thiết bị từ xa.
- Không coi việc reset giao diện là đã thu hồi token phía server.

Nếu thiết bị được tái phân bổ, cần xóa credential cục bộ theo quy trình an toàn và thu hồi grant/token phía authorization server nếu có thể. Thiết bị nên yêu cầu Device Authorization mới cho người dùng tiếp theo.

## 19. Logout, revocation và mất thiết bị

Logout cục bộ trên thiết bị cần xóa token và trạng thái phiên tại thiết bị. Tuy nhiên, nếu access token còn hiệu lực hoặc refresh token vẫn tồn tại ở server, việc xóa bản sao cục bộ không nhất thiết thu hồi credential đã bị sao chép.

Khi thiết bị bị mất hoặc nghi bị xâm nhập:

1. Người dùng hoặc quản trị viên xác định device record cần thu hồi.
2. Vô hiệu hóa grant/refresh token hoặc client session theo khả năng provider.
3. Thu hồi token tại authorization server nếu endpoint và policy hỗ trợ.
4. Đánh dấu device record revoked và chặn cấp quyền mới từ transaction liên quan.
5. Xóa hoặc vô hiệu hóa credential cục bộ khi thiết bị có thể kết nối lại.
6. Kiểm tra audit log và hoạt động API bất thường.
7. Cân nhắc xoay credential client nếu bí mật dùng chung có nguy cơ bị lộ.

JWT access token tự chứa có thể vẫn được resource server chấp nhận đến khi hết hạn nếu resource server không kiểm tra revocation hoặc denylist. Vì vậy, cần kết hợp thời hạn token ngắn, introspection hoặc cơ chế thu hồi phù hợp với mức độ rủi ro.

## 20. Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách sửa |
|---|---|---|
| Người dùng nhập mã do người lạ gửi | Cấp quyền cho thiết bị của kẻ tấn công | Hướng dẫn xác nhận chỉ yêu cầu do chính mình bắt đầu |
| Trang xác minh không hiển thị client/scope | Người dùng không biết đang cấp quyền gì | Hiển thị client, thiết bị, tenant, quyền và resource |
| User_code quá dễ đoán, không rate limit | Dò tìm giao dịch đang chờ | Mã ngẫu nhiên, TTL ngắn, rate limit và chống enumeration |
| Ghi device_code vào log | Rò rỉ bí mật giao dịch | Redact log, bảo vệ storage và crash report |
| Polling liên tục | Tăng tải, bị slow_down hoặc chặn | Tuân thủ interval và backoff |
| Chấp nhận quyết định cho transaction khác | Gắn nhầm quyền | Transaction binding và trạng thái nguyên tử |
| Dùng tên thiết bị làm bằng chứng | Tên có thể bị giả mạo | Dùng tên làm tín hiệu hiển thị, kết hợp xác nhận và policy |
| Không có logout/revoke | Thiết bị mất vẫn có quyền | Device inventory, remote revoke và token expiry |
| Dùng Device Flow cho SPA/browser đầy đủ | Luồng phức tạp và tăng rủi ro không cần thiết | Dùng Authorization Code + PKCE khi phù hợp |

## 21. Ví dụ tổng hợp: CLI đăng nhập vào môi trường cloud

Một kỹ sư chạy CLI trên máy chủ không có giao diện đồ họa. CLI gửi Device Authorization Request với client_id và scope deployment.read. Authorization server trả device_code, user_code, verification_uri và interval.

CLI in URL và user_code. Kỹ sư mở URL trên laptop cá nhân, đăng nhập vào đúng tài khoản tổ chức bằng MFA. Trang xác minh hiển thị tên ứng dụng CLI, tenant, scope deployment.read và yêu cầu xác nhận. Kỹ sư kiểm tra rằng họ vừa khởi tạo CLI trên máy chủ của mình rồi chấp thuận.

CLI polling token endpoint theo interval. Authorization server trả access token giới hạn audience deployment-api và scope deployment.read. CLI lưu token trong credential store phù hợp, không in token ra terminal. Khi gọi API, resource server xác minh token và kiểm tra quyền đọc deployment.

Nếu kỹ sư thấy yêu cầu không phải do mình khởi tạo, họ từ chối. Nếu máy chủ bị xâm nhập, quản trị viên thu hồi grant/token, đánh dấu thiết bị hoặc workload bị revoke và kiểm tra hoạt động đã xảy ra. Việc xóa file token ở máy chủ không thay thế thao tác thu hồi phía authorization server.

## 22. Checklist triển khai Device Flow

Trước khi bật Device Authorization Grant, hãy xác nhận:

- [ ] Chỉ dùng Device Flow cho thiết bị/CLI có hạn chế tương tác; cân nhắc Authorization Code + PKCE khi client có trình duyệt phù hợp.
- [ ] Client registration được cấu hình rõ là public hoặc confidential theo khả năng giữ credential.
- [ ] Device Authorization Request dùng client_id và scope tối thiểu.
- [ ] Authorization server sinh device_code và user_code riêng, ngẫu nhiên, có TTL.
- [ ] verification_uri là domain chính thức; không dùng URL rút gọn hoặc domain gây nhầm lẫn.
- [ ] Thiết bị hiển thị user_code, domain, thời hạn và hướng dẫn không chia sẻ mã.
- [ ] Trang xác minh xác thực người dùng và gắn quyết định với đúng transaction.
- [ ] Trang xác minh hiển thị client, thiết bị, tenant, scope và resource đủ rõ để người dùng đánh giá.
- [ ] Có rate limit, chống enumeration và giới hạn số giao dịch pending.
- [ ] Device_code được bảo vệ như bí mật; không ghi vào log hoặc URL.
- [ ] Client polling đúng interval, xử lý authorization_pending, slow_down, access_denied và expired_token.
- [ ] Transaction có trạng thái một lần và không thể approve/consume hai lần.
- [ ] OIDC ID token được xác minh đầy đủ nếu client yêu cầu scope openid.
- [ ] Token được lưu trong vùng bảo vệ phù hợp và gắn với đúng device record.
- [ ] Có sign out, remote revoke, inventory và quy trình xử lý thiết bị mất.
- [ ] Có kiểm thử phishing, nhập mã sai, code guessing, polling quá nhanh, transaction replay và thiết bị dùng chung.

## 23. Những điểm cần ghi nhớ

- Device Authorization Grant cho phép thiết bị hạn chế giao diện yêu cầu quyền qua một trình duyệt trên thiết bị khác.
- device_code là bí mật giao dịch mà thiết bị dùng để polling; user_code là mã ngắn người dùng nhập tại verification URI.
- Người dùng phải xác thực tại authorization server và xem rõ client, thiết bị, scope/resource trước khi approve.
- Device-code phishing có thể xảy ra ngay trên domain xác minh thật nếu nạn nhân nhập mã do kẻ tấn công cung cấp.
- Authorization server cần gắn user_code, device_code, client, scope, trạng thái và quyết định người dùng vào cùng transaction.
- Polling phải tuân thủ interval; slow_down yêu cầu client tăng khoảng chờ.
- Device Flow không có redirect callback như Authorization Code Flow; không nhầm state/PKCE của authorization-code transaction với device_code.
- Khi dùng OIDC, ID token phải được xác minh; access token dùng cho resource server.
- Thiết bị dùng chung cần quản lý chủ thể hiện tại, sign out, xóa local state và remote revocation.
- Xóa token cục bộ không tự động thu hồi bản sao token đã bị đánh cắp; cần phối hợp authorization server và resource server.

Khi triển khai Device Flow, hãy bảo đảm người dùng đang chấp thuận đúng yêu cầu mà thiết bị của họ vừa tạo, đúng tài khoản, đúng client và đúng quyền. Ràng buộc transaction, phiên xác thực và thiết bị cùng với rate limit, TTL, polling đúng nhịp và khả năng thu hồi giúp luồng đăng nhập thuận tiện mà vẫn giữ được ranh giới tin cậy.

