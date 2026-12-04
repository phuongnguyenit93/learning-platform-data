# Phishing qua consent hoặc device authorization

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, OAuth 2.0 cho phép một client được cấp quyền truy cập tài nguyên theo sự chấp thuận và policy của authorization server. Kẻ tấn công có thể lợi dụng chính quy trình hợp lệ này để lừa người dùng cấp quyền cho ứng dụng độc hại hoặc phê duyệt một phiên đăng nhập trên thiết bị do attacker khởi tạo. Hai tình huống thường gặp là **consent phishing** và **device authorization phishing**.

Consent phishing nhắm vào quyết định cấp quyền: người dùng được dẫn đến trang authorization hợp lệ, nhìn thấy một ứng dụng yêu cầu quyền truy cập dữ liệu rồi bấm chấp thuận mà không hiểu client đó là ai hoặc scope cho phép làm gì. Device authorization phishing nhắm vào luồng dành cho thiết bị có hạn chế nhập liệu: attacker khởi tạo một device authorization request, sau đó thuyết phục nạn nhân nhập user code của attacker tại verification page chính thức. Nếu nạn nhân phê duyệt, attacker có thể nhận token cho phiên thiết bị do họ kiểm soát.

Cả hai tình huống đều có thể sử dụng endpoint, TLS và chữ ký token hoàn toàn hợp lệ. Vì vậy, kiểm tra chữ ký, dùng PKCE hoặc bảo vệ mật khẩu vẫn chưa đủ. Cần mô hình hóa danh tính client, nội dung consent, ngữ cảnh thiết bị, scope/resource, hành vi người dùng, enforcement tại resource server và khả năng thu hồi sau khi phát hiện lạm dụng.

Bài học đặt phishing trong toàn bộ bối cảnh OAuth 2.0 dùng cho ủy quyền và OpenID Connect dùng cho xác thực: từ authorization code, PKCE, scope, access token và ID token đến xác minh token, quản lý phiên, consent, refresh và revocation. Các nguyên tắc áp dụng cho ứng dụng web, mobile và dịch vụ, độc lập với ngôn ngữ hoặc framework; không yêu cầu Java, Spring hay Spring Security.

## 1. Phân biệt consent phishing và device authorization phishing

| Đặc điểm | Consent phishing | Device authorization phishing |
|---|---|---|
| Mục tiêu trực tiếp | Khiến người dùng cấp quyền cho client độc hại | Khiến người dùng phê duyệt phiên thiết bị do attacker khởi tạo |
| Luồng thường bị lợi dụng | Authorization Code hoặc một authorization flow có consent | Device Authorization Grant theo RFC 8628 |
| Thao tác nạn nhân | Bấm Allow/Authorize cho client | Nhập hoặc xác nhận user code trên verification page |
| Tài sản attacker muốn có | Grant, access token, refresh token hoặc quyền API | Token được cấp cho device session do attacker kiểm soát |
| Tín hiệu cảnh báo | Client lạ, publisher không rõ, scope rộng hoặc lý do xin quyền không hợp lý | Người dùng không tự khởi tạo đăng nhập trên thiết bị nhưng nhận được yêu cầu nhập mã |
| Kiểm soát trọng tâm | Xác minh client/publisher, consent rõ ràng, scope tối thiểu và revoke | Xác nhận đúng thiết bị/client, user code ngắn hạn, rate limit và UX chống lừa |

Hai loại tấn công có thể kết hợp. Một client độc hại có thể vừa lừa người dùng cấp consent, vừa dùng device flow để lấy authorization từ người dùng trên một thiết bị khác.

## 2. OAuth consent là gì và vì sao có thể bị lợi dụng?

Consent là quyết định của người dùng cho phép một OAuth client truy cập một tập tài nguyên hoặc thực hiện một số hành động. Authorization server thường hiển thị client, publisher, scope và thông tin liên quan trước khi ghi nhận grant.

Consent không có nghĩa người dùng đang đăng nhập vào chính client đó theo nghĩa mật khẩu được chia sẻ. Người dùng có thể đang đăng nhập tại authorization server và cấp cho một client quyền truy cập API thay mặt mình.

Kẻ tấn công lợi dụng sự nhầm lẫn giữa:

- Đăng nhập vào một website.
- Cho phép một ứng dụng truy cập dữ liệu.
- Cấp quyền dài hạn cho một client.
- Chấp thuận một thao tác mà người dùng không hề yêu cầu.

Một trang giả mạo có thể nói “Đăng nhập để xem tài liệu” nhưng thực tế dẫn người dùng đến authorization server thật để cấp quyền cho một ứng dụng có tên gần giống dịch vụ quen thuộc. Vì trang authorization là thật và TLS hợp lệ, người dùng có thể tin rằng yêu cầu an toàn.

## 3. Kịch bản consent phishing

Một kịch bản khái quát:

1. Attacker đăng ký hoặc kiểm soát một OAuth client có tên, biểu tượng hoặc mô tả dễ gây nhầm lẫn.
2. Attacker gửi liên kết dụ người dùng mở một trang “xem tài liệu”, “kiểm tra lịch” hoặc “xác minh tài khoản”.
3. Liên kết khởi tạo authorization request cho client của attacker.
4. Người dùng được chuyển đến authorization server thật và đăng nhập bình thường.
5. Authorization server hiển thị consent cho client và các scope được yêu cầu.
6. Người dùng không nhận ra client lạ hoặc không hiểu scope, nên chấp thuận.
7. Client nhận authorization response và đổi code lấy token theo flow hợp lệ.
8. Attacker sử dụng token trong phạm vi được cấp cho đến khi token/grant hết hiệu lực hoặc bị thu hồi.

Đây không nhất thiết là đánh cắp mật khẩu. Nạn nhân có thể giữ nguyên mật khẩu và MFA nhưng vẫn cấp quyền API cho attacker.

## 4. Vì sao PKCE không ngăn được consent phishing?

PKCE bảo vệ authorization code khỏi bị đánh cắp hoặc chèn vào callback mà không có code_verifier tương ứng. Nó ràng buộc code với client đã khởi tạo transaction.

Consent phishing xảy ra ở một lớp khác: chính người dùng đang phê duyệt yêu cầu của client độc hại. Client đó có thể tự tạo code_verifier, nhận code và đổi token đúng quy trình. PKCE không thể tự xác định người dùng có hiểu client hoặc scope đang xin quyền hay không.

Do đó, cần kết hợp:

- Xác minh danh tính và publisher của client.
- Hiển thị rõ client và quyền được yêu cầu.
- Giới hạn scope và resource.
- Review client và redirect URI.
- Phát hiện hành vi consent bất thường.
- Cho người dùng xem và thu hồi các grant đang hoạt động.

PKCE vẫn cần thiết cho authorization code flow; chỉ cần hiểu rằng nó không phải biện pháp chống mọi hình thức phishing.

## 5. Device Authorization Grant được thiết kế cho trường hợp nào?

Device Authorization Grant theo RFC 8628 phù hợp với thiết bị có hạn chế nhập liệu hoặc trình duyệt, ví dụ TV, thiết bị hội nghị, thiết bị IoT có màn hình đơn giản hoặc CLI chạy trên máy không thuận tiện mở browser.

Thiết bị yêu cầu authorization server cấp một bộ giá trị gồm:

- device_code: credential bí mật để thiết bị poll token endpoint.
- user_code: mã ngắn để người dùng nhập hoặc xác nhận.
- verification_uri: địa chỉ trang xác minh chính thức.
- verification_uri_complete: URI có thể chứa sẵn user code, nếu server hỗ trợ.
- expires_in: thời gian hiệu lực của transaction.
- interval: khoảng thời gian poll tối thiểu.

Thiết bị hiển thị verification URI và user code. Người dùng mở trang xác minh trên điện thoại hoặc máy tính khác, đăng nhập và xác nhận yêu cầu. Thiết bị ban đầu poll token endpoint theo interval. Khi người dùng chấp thuận, authorization server có thể phát hành token cho thiết bị.

device_code là bí mật của client và không được hiển thị cho người dùng. user_code là mã xác định transaction ngắn hạn; không nên xem nó như mật khẩu dùng lại hoặc chia sẻ qua chat/email.

## 6. Kịch bản device authorization phishing

Trong device authorization phishing, attacker khởi tạo một transaction trên thiết bị hoặc client do họ kiểm soát. Attacker có user_code hợp lệ của transaction đó và tìm cách khiến nạn nhân nhập mã tại verification page chính thức.

Khi nạn nhân đăng nhập và chấp thuận, authorization server liên kết quyết định với transaction của attacker. Thiết bị attacker tiếp tục poll và nhận token. Người dùng có thể tưởng rằng họ đang xác thực TV, ứng dụng hội nghị hoặc một thiết bị của chính mình.

Tín hiệu rủi ro quan trọng là người dùng không tự bắt đầu một thao tác đăng nhập trên thiết bị đang hiển thị mã. Nếu ai đó bất ngờ gửi mã và yêu cầu nhập mã vào trang đăng nhập, người dùng nên từ chối.

## 7. Luồng Device Authorization và trust boundary

~~~mermaid
sequenceDiagram
    participant D as Device / CLI
    participant AS as Authorization Server
    participant U as User
    participant B as Browser trên thiết bị khác
    D->>AS: Device authorization request
    AS-->>D: device_code, user_code, verification_uri, expiry
    D->>D: Hiển thị client và user_code
    U->>B: Mở verification_uri chính thức
    B->>AS: Nhập hoặc xác nhận user_code
    AS->>U: Hiển thị client, resource và quyền yêu cầu
    U->>AS: Approve hoặc deny
    D->>AS: Poll token endpoint theo interval
    AS-->>D: authorization_pending hoặc access token
~~~

Trust boundary quan trọng nằm ở quyết định người dùng trên browser: authorization server phải cho người dùng biết họ đang phê duyệt client/thiết bị nào và quyền nào. Việc người dùng nhập đúng user_code chỉ liên kết họ với transaction; nó không chứng minh transaction đó do chính họ khởi tạo.

## 8. Những tài sản cần bảo vệ

Threat model nên liệt kê rõ tài sản có thể bị ảnh hưởng:

| Tài sản | Tác động nếu bị lạm dụng |
|---|---|
| Authorization grant/consent record | Client độc hại duy trì quyền truy cập dữ liệu |
| Access token | Attacker gọi API trong phạm vi scope/audience |
| Refresh token/token family | Attacker duy trì quyền truy cập lâu dài |
| Device authorization transaction | Attacker liên kết quyết định người dùng với thiết bị của họ |
| User session tại OP | Attacker có thể tận dụng phiên đăng nhập hiện hữu để xin consent |
| Client registration và metadata | Attacker giả mạo tên, logo hoặc publisher |
| Dữ liệu tại resource server | Rò rỉ email, file, lịch, hồ sơ hoặc dữ liệu doanh nghiệp |
| Audit và consent history | Không thể điều tra hoặc thu hồi chính xác grant bị lạm dụng |

Không chỉ bảo vệ token. Client identity, grant metadata, user code, thiết bị và audit record đều là một phần của chuỗi tin cậy.

## 9. Actor và trust boundary trong threat model

Các actor thường gặp:

- Người dùng hợp lệ.
- OAuth client hợp lệ.
- OAuth client độc hại hoặc bị chiếm quyền.
- Phishing site, email hoặc tin nhắn giả mạo.
- Authorization server/OpenID Provider.
- Resource server/API.
- Thiết bị khởi tạo Device Authorization Grant.
- Browser trên thiết bị thứ hai.
- Quản trị viên hoặc đội hỗ trợ.

Các trust boundary cần xem xét:

1. Người dùng ↔ website/email/tin nhắn bên ngoài.
2. Client ↔ browser/system browser.
3. Browser ↔ authorization server.
4. Thiết bị ↔ authorization server qua device endpoint.
5. Authorization server ↔ resource server.
6. Resource server ↔ dữ liệu tenant.
7. Client ↔ hệ thống log, analytics và telemetry.

Tấn công thường xuất hiện khi một bên tin thông tin do bên khác kiểm soát, ví dụ tin tên ứng dụng do client tự khai báo, tin URL trong tin nhắn hoặc tin rằng user_code được nhập đồng nghĩa người dùng đã khởi tạo thiết bị.

## 10. Kiểm soát client identity và publisher

Authorization server cần có quy trình quản lý client registration:

- Xác minh tổ chức hoặc publisher trước khi cấp trạng thái verified.
- Hiển thị tên, publisher và biểu tượng lấy từ metadata đã được kiểm duyệt.
- Phân biệt client verified với client chưa xác minh.
- Không cho phép client tự khai báo tên gần giống thương hiệu khác mà không kiểm tra.
- Giới hạn dynamic client registration và kiểm soát việc thay đổi redirect URI.
- Rà soát client không hoạt động, bị báo cáo hoặc có hành vi xin quyền bất thường.
- Có quy trình đình chỉ client và thu hồi grant khi client bị xâm phạm.

Tên hiển thị không phải bằng chứng duy nhất về danh tính. Authorization server nên cung cấp publisher/domain hoặc thông tin xác minh đủ rõ để người dùng nhận biết ứng dụng thực sự đang xin quyền.

## 11. Thiết kế consent screen chống lừa

Consent screen cần trả lời các câu hỏi mà người dùng có thể hiểu:

- Ứng dụng nào đang yêu cầu quyền?
- Ai phát hành hoặc vận hành ứng dụng?
- Ứng dụng sẽ truy cập loại dữ liệu nào?
- Có thể đọc, tạo, sửa, xóa hay chia sẻ dữ liệu?
- Quyền có duy trì khi người dùng đóng app không?
- Có yêu cầu quyền offline/refresh access không?
- Người dùng có thể thu hồi ở đâu?

Tránh mô tả mơ hồ như “truy cập tài khoản” hoặc “cải thiện trải nghiệm”. Hãy dùng mô tả cụ thể như “đọc lịch”, “xem danh sách file” hoặc “gửi email thay mặt bạn”.

Các scope nhạy cảm nên có consent riêng hoặc xác nhận tăng cường theo risk policy. Không gộp quyền đọc và quyền ghi/xóa vào một mô tả khó hiểu. Không pre-consent hoặc auto-approve scope rộng chỉ để giảm số lần nhấn.

## 12. Least privilege và giới hạn grant

Một consent an toàn chỉ cấp những quyền cần cho use case đang thực hiện:

- Yêu cầu scope tối thiểu.
- Giới hạn resource/audience cho API cụ thể.
- Tránh xin offline_access nếu không cần tác vụ nền.
- Dùng access token TTL phù hợp.
- Tách scope đọc, ghi, xóa, xuất và quản trị.
- Không mở rộng grant cũ âm thầm khi client thêm scope nhạy cảm.
- Yêu cầu consent lại hoặc approval bổ sung khi quyền tăng đáng kể.

Consent không thay thế authorization. Resource server vẫn phải kiểm tra scope, audience, tenant, ownership và quyền trên từng object. Nếu client được cấp invoices.read, nó không tự động có quyền đọc mọi hóa đơn của mọi tenant.

## 13. Kiểm soát user code trong Device Authorization Grant

Authorization server cần giảm khả năng đoán, phát lại hoặc lạm dụng user_code:

- Tạo user_code bằng nguồn ngẫu nhiên mật mã và có đủ entropy theo profile.
- Giới hạn thời gian sống của transaction.
- Rate limit số lần nhập sai theo user_code, IP, session và các tín hiệu phù hợp.
- Khóa hoặc vô hiệu hóa transaction khi vượt ngưỡng thử sai.
- Không tiết lộ quá nhiều thông tin khi user_code không tồn tại.
- Giới hạn số transaction đồng thời theo client và account khi phù hợp.
- Bảo đảm user_code chỉ dùng cho đúng một transaction và không thể tái sử dụng.
- Áp dụng interval và rate limit cho polling device_code.
- Không để device_code xuất hiện trên màn hình, QR công khai hoặc log.

Giới hạn cần cân bằng giữa bảo mật và khả năng sử dụng. Không khóa tài khoản người dùng chỉ vì một nguồn IP chia sẻ có nhiều lần nhập sai; cần rate limit theo nhiều chiều và cơ chế chống denial-of-service.

## 14. Xác nhận đúng client và thiết bị trước khi approve

Verification page cần hiển thị thông tin giúp người dùng nhận ra yêu cầu:

- Tên client và publisher đã xác minh.
- Loại thiết bị hoặc mô tả client nếu có nguồn tin cậy.
- Resource/API sẽ được truy cập.
- Scope và hành động cụ thể.
- Thời hạn hoặc đặc điểm phiên nếu có.
- Cảnh báo nếu client chưa được xác minh hoặc yêu cầu quyền nhạy cảm.

Ứng dụng trên thiết bị gốc cũng nên hiển thị lời nhắc rõ: “Chỉ nhập mã này nếu chính bạn vừa bắt đầu đăng nhập trên thiết bị này.” Nếu thiết bị có màn hình, có thể hiển thị tên client và ngữ cảnh yêu cầu để người dùng đối chiếu.

Không chỉ hiển thị một nút Approve lớn. Cần có Deny dễ tìm và không gây áp lực người dùng. Với quyền nhạy cảm, cân nhắc step-up authentication hoặc xác nhận bổ sung theo policy.

## 15. Verification URI, QR code và liên kết giả mạo

Người dùng nên truy cập verification_uri chính thức được hiển thị trên thiết bị hoặc tài liệu đáng tin cậy. Attacker có thể gửi một domain gần giống, QR code giả hoặc liên kết có vẻ thuộc nhà cung cấp.

Biện pháp:

- Hiển thị domain chính thức dễ đọc trên thiết bị.
- Dùng system browser hoặc browser đáng tin cậy.
- Không yêu cầu người dùng đăng nhập tại trang được gửi qua chat nếu họ không khởi tạo device flow.
- Nếu dùng verification_uri_complete hoặc QR code, tạo từ URI do authorization server trả về và chỉ hiển thị trong ứng dụng/thiết bị tin cậy.
- Không để QR code chứa access token, refresh token hoặc device_code.
- Không tự rút gọn hoặc thay host của verification URI.
- Kiểm tra domain trong tài liệu hỗ trợ và cảnh báo khi URI không thuộc issuer mong đợi.

QR code tiện lợi nhưng không tự làm liên kết an toàn. Người dùng vẫn cần biết họ đang mở domain nào và client nào đang yêu cầu quyền.

## 16. Phòng chống polling abuse và transaction exhaustion

Device client poll token endpoint theo interval. Nếu nhiều client hoặc attacker poll quá nhanh, authorization server có thể chịu tải lớn hoặc bị làm cạn transaction store.

Kiểm soát:

- Bắt buộc client tôn trọng interval được trả về.
- Trả lỗi slow_down theo RFC 8628 khi client poll quá nhanh.
- Giới hạn số transaction đang hoạt động theo client/user/IP và toàn hệ thống.
- Xóa transaction hết hạn theo cơ chế an toàn.
- Dùng backoff và jitter trong client.
- Giới hạn request body/header và thời gian xử lý.
- Không cho phép unknown device_code tạo công việc nặng hoặc truy vấn không giới hạn.
- Giám sát tỷ lệ authorization_pending, slow_down, expired_token và access_denied.

Polling response không được tiết lộ user identity hoặc trạng thái tài khoản cho người không có quyền. Device code cần đủ entropy và được xử lý như credential bí mật.

## 17. Phát hiện dấu hiệu consent/device phishing

Không có một tín hiệu đơn lẻ đủ để kết luận phishing. Kết hợp nhiều dấu hiệu theo risk-based approach:

| Tín hiệu | Ý nghĩa cần điều tra |
|---|---|
| Client mới xin scope nhạy cảm hoặc offline access | Có thể là ứng dụng hợp lệ mới hoặc consent phishing |
| Một client nhận nhiều grant từ người dùng không liên quan | Có thể có chiến dịch lừa cấp quyền |
| Người dùng phê duyệt device flow ngay sau khi nhận tin nhắn hỗ trợ đáng ngờ | Có thể là device-code phishing |
| Nhiều user_code được tạo nhưng ít hoàn tất | Có thể là dò mã hoặc lạm dụng transaction |
| Nhiều user_code sai từ một nguồn | Có thể là brute force hoặc automation |
| Một tài khoản có nhiều device transaction bất thường | Cần xác minh người dùng có chủ động không |
| Token được dùng ngay từ IP/ASN/thiết bị khác thường | Có thể là token bị cấp cho attacker hoặc bị đánh cắp |
| Client đổi redirect URI hoặc metadata gần thời điểm xin consent | Cần rà soát client registration |

Risk scoring nên xét lịch sử, client reputation, scope, device context và hành vi. Không tự động chặn chỉ vì IP khác quốc gia; người dùng có thể đi du lịch hoặc dùng mạng di động.

## 18. Resource server vẫn phải kiểm tra quyền

Sau khi token được cấp, resource server không được mặc định request hợp lệ chỉ vì người dùng đã consent.

Resource server cần:

- Xác minh chữ ký hoặc introspection.
- Kiểm tra issuer và audience.
- Kiểm tra exp, nbf và token profile.
- Kiểm tra scope/action cần thiết.
- Kiểm tra tenant, ownership và object-level authorization.
- Giới hạn field dữ liệu được trả.
- Có cơ chế phản ánh revocation hoặc token expiry phù hợp.

Nếu consent phishing cấp scope files.read, API chỉ nên trả các file mà principal được phép đọc. Consent không cho phép client vượt tenant boundary hoặc bỏ qua policy nội bộ.

## 19. Thu hồi grant và xử lý khi người dùng bị lừa

Khi phát hiện người dùng đã cấp quyền cho client độc hại:

1. Xác định client_id, issuer, subject, grant và thời điểm consent.
2. Hiển thị client và scope đã được cấp cho người dùng.
3. Thu hồi grant/consent tại authorization server.
4. Thu hồi refresh token family và các token liên quan nếu provider hỗ trợ.
5. Kết thúc device session hoặc transaction còn hoạt động.
6. Vô hiệu hóa client nếu có bằng chứng client độc hại hoặc bị xâm nhập.
7. Đánh giá access token đã phát hành và khả năng resource server còn chấp nhận token.
8. Kiểm tra audit/API logs để xác định dữ liệu đã bị truy cập.
9. Thông báo người dùng và tổ chức theo quy trình sự cố.
10. Yêu cầu xác thực lại hoặc step-up khi có nguy cơ tài khoản bị xâm phạm.

Token revocation không phải lúc nào cũng làm JWT access token mất hiệu lực tức thời tại mọi resource server. Cần xem xét introspection, denylist, event propagation hoặc TTL ngắn theo mức rủi ro.

## 20. UX cho người dùng: thông điệp ngắn, hành động rõ

Thông điệp nên gắn với hành động người dùng có thể kiểm tra:

**Cảnh báo khi nhập device code**

> Chỉ nhập mã nếu bạn vừa tự bắt đầu đăng nhập trên TV, thiết bị hoặc ứng dụng đang ở trước mặt bạn. Không nhập mã do người lạ gửi qua điện thoại, email hoặc chat.

**Cảnh báo consent**

> Ứng dụng này sẽ được phép đọc lịch của bạn. Nếu bạn không chủ động kết nối ứng dụng này, hãy chọn Từ chối.

**Cảnh báo client chưa xác minh**

> Nhà phát hành ứng dụng chưa được xác minh. Hãy kiểm tra kỹ tên ứng dụng và quyền truy cập trước khi tiếp tục.

Không dùng ngôn ngữ gây hoảng sợ hoặc đổ lỗi cho người dùng. Nút từ chối cần dễ tìm; trang quản lý quyền cần cho phép xem client, scope, thời điểm cấp và thu hồi.

## 21. Kiểm thử security cho consent và device flow

Các nhóm kiểm thử cần bao gồm:

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Client identity | Client tên gần giống ứng dụng đáng tin | UI phân biệt publisher và trạng thái xác minh |
| Consent | Client xin scope nhạy cảm không cần thiết | Hiển thị chi tiết và yêu cầu xác nhận phù hợp |
| Consent replay | Người dùng thu hồi grant rồi client thử dùng refresh token cũ | Token bị từ chối theo revocation/reuse policy |
| Device code | User code hết hạn | Không thể approve hoặc đổi token |
| Device code | Nhập sai liên tục | Rate limit, không lộ thông tin account |
| Device flow | Người dùng không khởi tạo thiết bị nhưng nhận mã từ chat | UX cảnh báo và có thể deny |
| Device flow | Client poll nhanh hơn interval | AS trả slow_down và client backoff |
| Device flow | Hai transaction cùng user code hoặc code trùng | AS từ chối trạng thái mơ hồ |
| Resource server | Token có scope nhưng sai tenant/object | API deny |
| Revocation | Grant bị thu hồi khi JWT access token còn hạn | Hệ thống xử lý theo revocation architecture đã công bố |
| Telemetry | Token/code xuất hiện trong log | Redaction test phát hiện và chặn |

Kiểm thử cả browser, native mobile, TV/CLI, authorization server, resource server, gateway và quy trình hỗ trợ người dùng. Đừng chỉ kiểm thử trang consent bằng ảnh chụp hoặc kiểm thử flow thành công.

## 22. Threat model mẫu cho một tổ chức

Ví dụ tổ chức dùng OIDC để đăng nhập và OAuth để kết nối ứng dụng lịch bên ngoài:

- **Tài sản:** email, lịch, file, refresh token, grant và phiên thiết bị.
- **Actor:** nhân viên, ứng dụng đối tác, client độc hại, phishing site và helpdesk.
- **Entry point:** email link, consent screen, verification URI, QR code và device code.
- **Trust boundary:** browser, OP, OAuth client, API gateway và resource server.
- **Abuse case 1:** ứng dụng giả mạo tên đối tác xin files.read và offline_access.
- **Abuse case 2:** attacker khởi tạo device flow rồi thuyết phục nhân viên nhập mã.
- **Abuse case 3:** refresh token bị dùng lại sau khi grant bị thu hồi.
- **Abuse case 4:** API chấp nhận scope hợp lệ nhưng bỏ qua tenant/object authorization.

Controls cần gắn với từng abuse case: verified publisher, consent mô tả rõ quyền, device UX chống phishing, user_code rate limit, refresh token rotation, grant management, audit và resource-server enforcement. Mỗi control cần có owner, metric, test và quy trình xử lý khi thất bại.

## 23. Quy trình ứng phó sự cố

Khi có báo cáo phishing:

- Giữ lại request ID, client ID, issuer, grant reference, thời điểm và scope; không sao chép token vào ticket.
- Xác định consent phishing hay device authorization phishing.
- Tìm grant, refresh token family và device transaction liên quan.
- Revoke grant/token, chấm dứt session và vô hiệu hóa client khi cần.
- Kiểm tra API audit để biết dữ liệu đã được đọc hoặc thay đổi.
- Nếu có thay đổi tài khoản hoặc thông tin xác thực, thực hiện account recovery theo quy trình.
- Thông báo người dùng về client và quyền đã được cấp, cùng các bước cần làm.
- Điều chỉnh consent UX, publisher verification, device-code warning hoặc detection rule theo nguyên nhân gốc.

Không chỉ reset mật khẩu nếu người dùng đã cấp OAuth grant. Password reset không nhất thiết thu hồi consent hoặc refresh token đã cấp cho client độc hại.

## 24. Checklist triển khai chống consent và device authorization phishing

- [ ] Client registration có quy trình xác minh publisher và metadata.
- [ ] Consent screen hiển thị tên client, publisher, resource và scope bằng ngôn ngữ dễ hiểu.
- [ ] Scope nhạy cảm và offline access được kiểm soát riêng.
- [ ] Client không thể tự khai báo metadata gây nhầm lẫn mà không bị kiểm tra.
- [ ] Có trang quản lý grant, xem client/scope và revoke.
- [ ] Device flow chỉ bật cho use case cần thiết; app có khả năng mở browser nên ưu tiên Authorization Code + PKCE.
- [ ] Device UI cảnh báo chỉ nhập mã cho thiết bị do chính người dùng khởi tạo.
- [ ] Verification page hiển thị client/publisher, resource và quyền trước khi approve.
- [ ] user_code có entropy, TTL, attempt limit và rate limit phù hợp.
- [ ] device_code được giữ bí mật, không hiển thị hoặc ghi log.
- [ ] Polling tuân thủ interval và xử lý slow_down.
- [ ] Verification URI/QR dùng domain chính thức và không bị thay host.
- [ ] Resource server xác minh token và kiểm tra scope, audience, tenant và object-level authorization.
- [ ] Refresh token có rotation hoặc sender constraint và phát hiện reuse.
- [ ] Có telemetry cho consent/device transaction bất thường.
- [ ] Có quy trình revoke grant, token family, device session và client.
- [ ] Có kiểm thử phishing scenario, revoke, log redaction và API access sau consent.

## 25. Tài liệu chuẩn cần tham chiếu

- **RFC 8628:** OAuth 2.0 Device Authorization Grant.
- **RFC 9700:** Best Current Practice for OAuth 2.0 Security.
- **RFC 6749:** The OAuth 2.0 Authorization Framework.
- **RFC 7636:** Proof Key for Code Exchange by OAuth Public Clients (PKCE).
- **RFC 7009:** OAuth 2.0 Token Revocation.
- **RFC 7662:** OAuth 2.0 Token Introspection.
- **OpenID Connect Core 1.0:** Authentication, ID Token và RP validation.

Cần đọc các RFC cùng profile triển khai của authorization server. Một giao diện consent hoặc device verification tốt không thể thay thế việc xác minh token, giới hạn scope và enforcement ở resource server.

## 26. Những điểm cần ghi nhớ

- Consent phishing lừa người dùng cấp quyền cho client; device authorization phishing lừa người dùng phê duyệt transaction do attacker khởi tạo.
- Trang authorization hoặc verification có thể là trang thật của nhà cung cấp nhưng yêu cầu vẫn thuộc client/thiết bị độc hại.
- PKCE bảo vệ authorization code; nó không chứng minh consent là có chủ đích.
- Device Authorization Grant phù hợp với thiết bị hạn chế nhập liệu; không nên dùng thay Authorization Code + PKCE khi client có thể mở browser.
- user_code là mã giao dịch ngắn hạn, không phải mật khẩu; device_code phải được giữ bí mật.
- Verification page phải hiển thị client, publisher, resource và scope để người dùng nhận biết yêu cầu.
- Least privilege, client verification, rate limit, audit và grant management giảm nguy cơ lạm dụng.
- Consent không thay thế authorization tại resource server; API vẫn kiểm tra audience, scope, tenant và object.
- Thu hồi grant/refresh token không phải lúc nào cũng làm JWT access token mất hiệu lực ngay tại mọi API.
- Password reset không tự động thu hồi OAuth grant; cần revoke và kiểm tra quyền đã cấp.

Khi người dùng được yêu cầu chấp thuận OAuth, câu hỏi quan trọng không chỉ là “trang này có phải của nhà cung cấp thật không?” mà còn là “client nào đang xin quyền, quyền đó cho phép làm gì và tôi có chủ động khởi tạo thao tác này không?”. Bảo vệ tốt cần làm cho những thông tin ấy rõ ràng trước khi approve, giới hạn quyền sau khi cấp và cho phép thu hồi nhanh khi phát hiện lạm dụng.

