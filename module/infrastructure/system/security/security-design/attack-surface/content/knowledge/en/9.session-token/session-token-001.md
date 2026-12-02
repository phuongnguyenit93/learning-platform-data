# Session cookie

Session cookie là cơ chế trình duyệt lưu một mã tham chiếu phiên để gửi lại trong các yêu cầu tiếp theo. Sau khi người dùng đăng nhập thành công, ứng dụng thường tạo một session ở phía server và gửi mã phiên trong cookie. Khi trình duyệt gọi API hoặc mở trang được bảo vệ, cookie được gửi tự động theo quy tắc domain, path, bảo mật và chính sách SameSite. Server dùng mã phiên để tìm trạng thái xác thực, danh tính và quyền hiện tại của người dùng.

Cookie phiên là một phần quan trọng của bề mặt tấn công danh tính vì nó hoạt động như một thông tin xác thực có thể mang quyền truy cập. Người có được session ID hợp lệ có thể sử dụng phiên đó trong phạm vi quyền và thời hạn của nó. Vì vậy, bảo vệ mật khẩu lúc đăng nhập là chưa đủ; ứng dụng còn phải bảo vệ cookie trong quá trình tạo, truyền, lưu trữ, sử dụng, xoay vòng và thu hồi.

Bài học này trình bày cách thiết kế session cookie an toàn cho ứng dụng web. Nội dung bao gồm vòng đời phiên, thuộc tính cookie, lưu trữ session phía server, chống session fixation và CSRF, thời hạn, logout, thu hồi phiên, vận hành trên nhiều máy chủ, giám sát và kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích session cookie, session ID và quan hệ giữa cookie với trạng thái phiên phía server.
- Phân biệt session cookie với cookie lưu tùy chọn và access token.
- Thiết lập thuộc tính Secure, HttpOnly, SameSite, Domain, Path và thời hạn phù hợp.
- Bảo vệ phiên khỏi session fixation, session hijacking và CSRF.
- Xoay vòng session ID sau đăng nhập, nâng quyền và các sự kiện nhạy cảm.
- Thiết kế idle timeout, absolute timeout, logout và thu hồi phiên.
- Quản lý session store, khóa phiên và hoạt động trên hệ thống phân tán.
- Ghi log và kiểm thử vòng đời cookie mà không làm lộ thông tin xác thực.

## 1. Session cookie là gì?

Cookie là một cặp tên và giá trị do server gửi trong HTTP response bằng header Set-Cookie. Trình duyệt lưu cookie theo các thuộc tính đi kèm và tự động gửi lại trong những request phù hợp bằng header Cookie.

Với session cookie, giá trị thường là một mã định danh ngẫu nhiên, không chứa trực tiếp mật khẩu, vai trò hoặc dữ liệu cá nhân. Server dùng mã này để tra cứu session record trong bộ nhớ, database hoặc session store phân tán. Session record có thể chứa principal ID, thời điểm tạo, thời điểm hoạt động gần nhất, trạng thái MFA, tenant, quyền hoặc tham chiếu tới dữ liệu phiên.

Ví dụ luồng cơ bản:

1. Người dùng đăng nhập và hoàn tất các bước xác thực.
2. Server tạo session record mới với mã định danh ngẫu nhiên.
3. Server gửi mã định danh trong Set-Cookie với các thuộc tính bảo vệ.
4. Trình duyệt lưu cookie và tự động gửi trong các request phù hợp.
5. Server đọc cookie, tra cứu session record và xác minh phiên còn hiệu lực.
6. Khi logout, hết hạn hoặc có sự kiện thu hồi, server vô hiệu hóa session record và xóa cookie phía trình duyệt.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser
    participant A as Ứng dụng
    participant S as Session Store
    U->>B: Đăng nhập
    B->>A: Gửi credential qua HTTPS
    A->>A: Xác minh danh tính và MFA
    A->>S: Tạo session mới
    S-->>A: Session ID ngẫu nhiên
    A-->>B: Set-Cookie với thuộc tính bảo vệ
    B->>A: Request tiếp theo kèm Cookie
    A->>S: Tra cứu và xác minh session
    S-->>A: Trạng thái phiên hợp lệ
    A-->>B: Trả tài nguyên được phép
    U->>B: Logout
    B->>A: POST logout kèm cookie và CSRF token
    A->>S: Thu hồi session
    A-->>B: Xóa cookie
~~~

Cookie không tự chứng minh người dùng vẫn được phép truy cập. Server phải kiểm tra session còn tồn tại, chưa hết hạn, chưa bị thu hồi và phù hợp với trạng thái tài khoản cùng chính sách hiện hành.

## 2. Phân biệt session cookie với các loại cookie khác

Không phải cookie nào cũng mang quyền xác thực. Inventory cần phân loại để áp dụng đúng chính sách.

| Loại cookie | Mục đích | Dữ liệu thường chứa | Kiểm soát chính |
|---|---|---|---|
| Session cookie | Duy trì phiên đăng nhập | Session ID hoặc mã tham chiếu phiên | Secure, HttpOnly, SameSite, rotation, timeout, revocation |
| Persistent preference cookie | Lưu ngôn ngữ hoặc tùy chọn giao diện | Giá trị tùy chọn không nhạy cảm | Thời hạn, phạm vi domain/path, quyền riêng tư |
| Remember-me cookie | Duy trì khả năng đăng nhập lâu hơn | Token riêng có thể đổi lấy phiên mới | Token rotation, lưu hash, phát hiện reuse, thu hồi |
| CSRF cookie | Hỗ trợ cơ chế chống request giả mạo | CSRF token | Ràng buộc với phiên và xác minh ở server |
| Analytics cookie | Đo lường sử dụng | Mã nhận diện hoặc thông tin đo lường | Consent, giảm dữ liệu và thời hạn lưu |
| Access token cookie | Chứa token truy cập theo kiến trúc | Token có scope và audience | Giới hạn quyền, thời hạn, bảo vệ CSRF và XSS |

Session cookie thường không có Expires hoặc Max-Age nên được xem là cookie phiên của trình duyệt. Tuy nhiên, việc đóng cửa sổ trình duyệt không bảo đảm cookie luôn bị xóa ngay: một số trình duyệt có thể khôi phục phiên sau khi khởi động lại. Vì vậy, thời hạn bảo mật phải được kiểm soát ở server, không dựa vào khái niệm “đóng browser là logout”.

Cookie persistent không tự động kém an toàn hơn cookie session; rủi ro phụ thuộc vào nội dung, quyền và cách server sử dụng. Một remember-me token có thể có giá trị tương đương credential nên cần kiểm soát chặt hơn cookie tùy chọn thông thường.

## 3. Mô hình đe dọa cho session cookie

Session cookie là bearer credential: bất kỳ bên nào sở hữu giá trị hợp lệ và có thể gửi nó trong ngữ cảnh phù hợp đều có thể thử sử dụng phiên. Các rủi ro chính gồm:

| Mối đe dọa | Cách xảy ra | Tác động |
|---|---|---|
| Session hijacking | Kẻ tấn công lấy được cookie hợp lệ | Truy cập bằng phiên của nạn nhân |
| Session fixation | Nạn nhân bị ép dùng session ID mà kẻ tấn công đã biết | Kẻ tấn công dùng lại ID sau khi nạn nhân đăng nhập |
| Cross-site request forgery | Trình duyệt tự gửi cookie tới website đích từ một trang khác | Thực hiện hành động ngoài ý muốn bằng phiên hợp lệ |
| Cookie theft qua XSS | Script độc hại đọc cookie nếu cookie không được bảo vệ hoặc khai thác ngữ cảnh trình duyệt | Chiếm phiên |
| Cookie injection | Cookie cùng tên hoặc phạm vi rộng bị đặt từ subdomain hoặc response khác | Nhầm lẫn cookie và có thể gây lỗi xác thực |
| Weak session ID | ID dễ đoán hoặc entropy thấp | Dò và chiếm phiên |
| Stale session | Session còn hiệu lực sau logout, reset mật khẩu hoặc thu hồi quyền | Tiếp tục truy cập trái phép |
| Overlong session | Phiên tồn tại quá lâu hoặc không có idle timeout | Tăng thời gian sử dụng được khi cookie bị lộ |
| Insecure transport | Cookie bị gửi qua kết nối không mã hóa | Bị nghe lén hoặc đánh cắp trên đường truyền |
| Shared-device exposure | Phiên còn mở trên máy dùng chung | Người tiếp theo sử dụng phiên trước |
| Session store compromise | Kẻ tấn công đọc hoặc sửa session store | Giả mạo hoặc chiếm nhiều phiên |

Đánh giá cần xác định cookie được gửi từ đâu, server lưu trạng thái ở đâu, quyền của session là gì, thời hạn bao lâu và những sự kiện nào có thể thu hồi nó. Một cookie chỉ chứa chuỗi ngẫu nhiên vẫn rất nhạy cảm vì chuỗi đó có thể đại diện cho quyền truy cập.

## 4. Tạo session ID an toàn

Session ID nên là giá trị ngẫu nhiên, không thể dự đoán và không mang ý nghĩa nghiệp vụ. Không đưa username, email, timestamp, số thứ tự, tenant ID hoặc thông tin quyền vào session ID.

Các nguyên tắc:

- Dùng bộ sinh số ngẫu nhiên mật mã (CSPRNG) do nền tảng tin cậy cung cấp.
- Có entropy đủ lớn; với hệ thống mới, thường chọn ít nhất 128 bit entropy thực.
- Mã hóa giá trị bằng biểu diễn an toàn cho cookie, chẳng hạn Base64url hoặc chuỗi ký tự ngẫu nhiên phù hợp.
- Không tái sử dụng session ID đã hết hạn hoặc bị thu hồi.
- Không dùng session ID làm mã tham chiếu công khai cho dữ liệu nghiệp vụ.
- Không ghi session ID đầy đủ vào log, URL, analytics hoặc thông báo lỗi.
- Không cho client tự chọn ID phiên được server xem là đã xác thực.

Session ID không cần mã hóa để che nội dung nếu nó chỉ là một giá trị ngẫu nhiên không mang dữ liệu. Điều cần bảo vệ là tính bí mật, tính không thể đoán và khả năng thu hồi. Nếu session cookie chứa dữ liệu có cấu trúc thay vì mã tham chiếu, cần đánh giá chữ ký, mã hóa, luân chuyển khóa và nguy cơ phát lại riêng.

## 5. Thuộc tính bảo vệ cookie

Server cấu hình thuộc tính cookie trong Set-Cookie. Mỗi thuộc tính kiểm soát một khía cạnh và cần được chọn theo kiến trúc ứng dụng.

### 5.1. Secure

Secure yêu cầu trình duyệt chỉ gửi cookie qua kết nối an toàn HTTPS. Cookie xác thực nên luôn có Secure trong môi trường production.

HTTPS phải được dùng từ trình duyệt tới điểm kết thúc TLS đáng tin cậy. Nếu TLS kết thúc ở load balancer hoặc reverse proxy, cần bảo vệ kết nối từ proxy tới ứng dụng và cấu hình proxy để ứng dụng nhận diện đúng scheme gốc. Không dựa vào header do client tự gửi để quyết định bỏ Secure.

### 5.2. HttpOnly

HttpOnly ngăn JavaScript thông thường đọc cookie qua API document.cookie. Thuộc tính này giảm khả năng script độc hại lấy trực tiếp session ID trong một số tình huống XSS.

HttpOnly không ngăn XSS thực hiện request bằng phiên của người dùng, vì trình duyệt vẫn tự gửi cookie tới website đích. Do đó, vẫn cần chống XSS bằng output encoding, CSP phù hợp, kiểm soát dependency và các biện pháp bảo vệ ứng dụng khác.

### 5.3. SameSite

SameSite kiểm soát khi nào trình duyệt gửi cookie trong ngữ cảnh request cross-site.

| Giá trị | Hành vi khái quát | Trường hợp thường dùng |
|---|---|---|
| Strict | Hạn chế gửi cookie trong hầu hết điều hướng bắt nguồn từ site khác | Ứng dụng có thể hoạt động mà không cần luồng cross-site |
| Lax | Cho phép cookie trong một số điều hướng top-level an toàn, nhưng hạn chế nhiều request cross-site khác | Mặc định phù hợp cho nhiều ứng dụng web thông thường |
| None | Cho phép gửi trong ngữ cảnh cross-site | Một số luồng SSO, iframe hoặc tích hợp cross-site; bắt buộc kèm Secure |

SameSite là một lớp giảm CSRF, không thay thế hoàn toàn CSRF token hoặc kiểm tra Origin khi ứng dụng có các luồng cross-site. Cần kiểm thử hành vi thực tế của trình duyệt, phương thức HTTP, redirect và callback SSO.

### 5.4. Domain

Nếu bỏ thuộc tính Domain, cookie thường là host-only và chỉ được gửi tới host đã tạo cookie. Đây thường là lựa chọn an toàn hơn cho session.

Đặt Domain rộng như example.com có thể khiến cookie được gửi tới nhiều subdomain. Nếu một subdomain ít tin cậy bị chiếm quyền, nó có thể làm tăng nguy cơ rò rỉ hoặc chèn cookie. Chỉ đặt Domain khi có yêu cầu kiến trúc rõ ràng và đã đánh giá mọi subdomain được bao phủ.

### 5.5. Path

Path giới hạn những đường dẫn request mà trình duyệt gửi cookie tới. Có thể đặt Path=/ cho session dùng toàn ứng dụng hoặc phạm vi hẹp hơn nếu kiến trúc tách biệt.

Path không phải ranh giới bảo mật mạnh giữa các ứng dụng cùng host. Ứng dụng không nên dựa vào Path để cô lập các thành phần không tin cậy trên cùng domain. Hãy ưu tiên host riêng và cookie host-only khi cần ranh giới rõ ràng.

### 5.6. Expires và Max-Age

Expires chỉ thời điểm cookie hết hạn theo ngày giờ; Max-Age chỉ thời lượng tính từ lúc nhận cookie. Nếu cả hai được đặt, trình duyệt thường ưu tiên Max-Age.

Với session cookie, có thể bỏ cả hai để trình duyệt coi đó là cookie phiên. Tuy nhiên, server vẫn phải thực thi idle timeout và absolute timeout. Với cookie có thời hạn, không đặt thời hạn dài hơn thời gian mà server chấp nhận credential.

### 5.7. Prefix __Host- và __Secure-

Trình duyệt hỗ trợ cookie prefix có thể áp dụng thêm quy tắc:

- Cookie bắt đầu bằng __Host- phải có Secure, Path=/ và không có Domain.
- Cookie bắt đầu bằng __Secure- phải có Secure.

Với session cookie host-only trên HTTPS, prefix __Host- giúp giảm một số rủi ro cookie injection từ subdomain. Cần kiểm tra hỗ trợ của client và không dùng prefix nếu thuộc tính bắt buộc không đáp ứng.

## 6. Ví dụ cấu hình Set-Cookie

Một session cookie host-only có thể được thiết lập như sau:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Giá trị trong ví dụ chỉ là chỗ giữ chỗ. Server phải tạo mã phiên ngẫu nhiên thực tế và không đưa dữ liệu cá nhân hoặc quyền vào giá trị cookie.

Nếu ứng dụng cần luồng cross-site được xác định rõ, cookie có thể dùng SameSite=None; Secure, nhưng phải bổ sung kiểm soát CSRF phù hợp và đánh giá lý do cần gửi cookie cross-site.

Không nên thiết lập cookie session bằng JavaScript phía client nếu có thể gửi từ server qua Set-Cookie với HttpOnly. Khi dùng cookie có thể truy cập từ JavaScript cho mục đích CSRF, không được dùng cùng giá trị với session credential.

## 7. Lưu trữ session phía server

Mô hình phổ biến là cookie chỉ chứa session ID còn trạng thái phiên được lưu phía server. Cách này giúp server thu hồi phiên và cập nhật quyền mà không phải chờ token tự hết hạn.

Một session record có thể có các trường:

| Trường | Mục đích |
|---|---|
| Session ID hash | Định danh phiên ở dạng đã băm hoặc bảo vệ |
| Principal ID | Người dùng hoặc service đã xác thực |
| Tenant ID | Phạm vi tổ chức nếu ứng dụng đa tenant |
| Created at | Thời điểm tạo phiên |
| Last seen at | Thời điểm hoạt động gần nhất |
| Absolute expiry | Thời điểm hết hạn tuyệt đối |
| Authentication time | Thời điểm xác thực gần nhất |
| MFA state | Yếu tố đã hoàn tất và thời điểm xác minh |
| Authentication strength | Mức độ mạnh của lần xác thực |
| Session version | Phiên bản hoặc mốc thu hồi |
| Revoked at | Thời điểm thu hồi nếu có |
| Device/context reference | Tham chiếu ngữ cảnh cần thiết, không lưu dữ liệu thừa |

Có thể lưu hash của session ID thay vì giá trị thô để giảm tác động khi session store bị đọc. Khi nhận cookie, server băm giá trị rồi tìm bản ghi tương ứng. Cách làm này cần được triển khai nhất quán và không thay đổi định dạng ID một cách không tương thích.

Session store phải được bảo vệ bằng quyền tối thiểu, mã hóa khi truyền và khi lưu theo chính sách, kiểm soát truy cập quản trị, backup phù hợp và audit. Không ghi session ID thô vào log của database hoặc hệ thống giám sát.

## 8. Quản lý session trên nhiều máy chủ

Ứng dụng chạy nhiều instance cần một cơ chế để mọi instance xác minh cùng trạng thái phiên.

Các mô hình thường gặp:

- Shared session store như Redis hoặc database.
- Session affinity ở load balancer kết hợp cơ chế đồng bộ phù hợp.
- Store phân tán có TTL và cơ chế thu hồi.
- Kiến trúc token stateless với chiến lược thu hồi riêng.

Shared session store giúp thu hồi phiên tập trung và cập nhật trạng thái nhanh. Cần đánh giá tính sẵn sàng, độ trễ, replication, TTL, eviction và quyền quản trị. Nếu store lỗi, ứng dụng cần hành vi fail-closed cho tài nguyên yêu cầu xác thực; không được tự động coi phiên chưa xác minh là hợp lệ.

Session affinity có thể giảm truy vấn store nhưng không nên là cơ chế duy nhất bảo đảm bảo mật. Khi instance bị thay thế hoặc người dùng chuyển node, session vẫn cần được xử lý đúng.

Nếu dùng cache có TTL, cần bảo đảm TTL của record không vượt absolute expiry. Không chỉ dựa vào TTL cache vì logout, reset mật khẩu hoặc sự cố bảo mật có thể yêu cầu thu hồi ngay.

## 9. Chống session fixation

Session fixation xảy ra khi kẻ tấn công khiến nạn nhân sử dụng một session ID mà kẻ tấn công đã biết. Sau khi nạn nhân đăng nhập, nếu server giữ nguyên ID đó và nâng trạng thái thành authenticated, kẻ tấn công có thể dùng lại.

Biện pháp cốt lõi là xoay vòng session ID:

- Tạo session ID mới sau khi đăng nhập thành công.
- Hủy hoặc vô hiệu hóa session ID trước xác thực.
- Xoay vòng khi nâng quyền hoặc hoàn tất MFA nếu mức bảo đảm của phiên thay đổi.
- Xoay vòng sau các sự kiện nhạy cảm theo chính sách.
- Không chấp nhận session ID do client cung cấp làm ID phiên xác thực.
- Kiểm tra ứng dụng không tái sử dụng session cũ sau redirect hoặc callback SSO.

Việc chỉ đặt lại cookie với cùng giá trị không phải rotation. Rotation phải tạo mã mới và cập nhật trạng thái phía server, đồng thời vô hiệu hóa phiên cũ theo thiết kế.

## 10. Chống CSRF với cookie phiên

Trình duyệt tự động gửi cookie theo quy tắc domain, path và SameSite. Đây là tiện ích cho ứng dụng nhưng cũng tạo điều kiện cho Cross-Site Request Forgery (CSRF): một website khác có thể khiến trình duyệt gửi request tới ứng dụng đang đăng nhập.

Các kiểm soát thường dùng:

- Dùng CSRF token ngẫu nhiên gắn với session hoặc cơ chế double-submit được thiết kế đúng.
- Xác minh token ở server với các request thay đổi trạng thái.
- Kiểm tra Origin hoặc Referer theo chính sách khi phù hợp.
- Chọn SameSite phù hợp, thường Lax hoặc Strict nếu luồng ứng dụng cho phép.
- Không dùng GET cho thao tác thay đổi dữ liệu hoặc trạng thái.
- Hạn chế CORS credentialed request tới origin đã xác định.
- Không xem CORS là biện pháp thay thế CSRF token.

CSRF token không nên trùng với session ID. Nếu token được đặt trong cookie mà JavaScript cần đọc, cookie đó không được chứa session credential. Server phải xác minh token theo cơ chế đã chọn; chỉ kiểm tra sự hiện diện của một chuỗi bất kỳ là không đủ.

Đối với luồng SSO hoặc tích hợp cross-site, SameSite=None có thể cần thiết. Khi đó, phải kiểm tra state/nonce trong OAuth/OIDC, xác minh Origin phù hợp và bảo đảm endpoint không chấp nhận request thay đổi trạng thái ngoài dự kiến.

## 11. Cookie scope và cô lập ứng dụng

Cookie được gửi dựa trên host, domain, path, scheme và thuộc tính SameSite. Thiết kế domain cần phản ánh ranh giới tin cậy.

Ví dụ, nếu ứng dụng chính chạy tại app.example.com và một hệ thống nội dung do nhóm khác quản lý chạy tại uploads.example.com, dùng cookie Domain=example.com có thể khiến session cookie được gửi tới cả hai host. Nếu uploads có rủi ro hoặc quyền kiểm soát khác, đây là phạm vi quá rộng.

Các nguyên tắc:

- Ưu tiên host-only cookie bằng cách bỏ Domain.
- Dùng __Host- prefix nếu đáp ứng yêu cầu.
- Tách host cho ứng dụng có mức tin cậy khác nhau.
- Không cho subdomain không tin cậy thiết lập cookie có tên trùng và phạm vi rộng.
- Đặt Path phù hợp nhưng không coi Path là ranh giới cô lập.
- Kiểm tra cookie trùng tên và thứ tự gửi khi có nhiều cookie cùng tên.

Khi có nhiều ứng dụng cùng host, nên cân nhắc tên cookie riêng, session store riêng và kiến trúc host tách biệt. Không để một ứng dụng có thể vô tình đọc hoặc ghi session của ứng dụng khác.

## 12. Thời hạn phiên: idle timeout và absolute timeout

Session cần có thời hạn để giảm khoảng thời gian một cookie bị lộ có thể được sử dụng.

**Idle timeout** giới hạn thời gian không hoạt động. Nếu người dùng không gửi hoạt động hợp lệ trong khoảng thời gian quy định, server thu hồi hoặc yêu cầu xác thực lại.

**Absolute timeout** giới hạn tổng thời gian tồn tại của phiên kể từ khi tạo, kể cả khi người dùng vẫn hoạt động. Điều này ngăn phiên tồn tại vô hạn do request nền hoặc thao tác tự động.

Cần xác định:

- Idle timeout theo mức rủi ro và loại ứng dụng.
- Absolute lifetime theo yêu cầu nghiệp vụ và chính sách.
- Thời gian xác thực lại cho thao tác nhạy cảm.
- Hành vi khi người dùng đang tải dữ liệu hoặc làm việc chưa lưu.
- Quy tắc gia hạn session và thời điểm cập nhật last seen.
- Cách xử lý session trên thiết bị dùng chung.

Không nên cập nhật last seen cho mọi request vô điều kiện nếu có thể bị lạm dụng để giữ phiên sống mãi. Có thể dùng các hoạt động hợp lệ, giới hạn tần suất cập nhật và absolute timeout cố định.

Ứng dụng ngân hàng, quản trị hạ tầng hoặc hệ thống xử lý dữ liệu nhạy cảm có thể cần thời hạn ngắn hơn ứng dụng đọc nội dung công khai. Không sao chép một giá trị timeout cho mọi loại tài khoản.

## 13. Logout và thu hồi session

Logout phải làm mất hiệu lực phiên ở phía server. Xóa cookie trên trình duyệt là cần thiết nhưng chưa đủ nếu session record vẫn còn hợp lệ.

Một luồng logout an toàn nên:

1. Nhận yêu cầu logout bằng phương thức thay đổi trạng thái, thường là POST.
2. Xác minh CSRF token hoặc cơ chế chống request giả mạo.
3. Xác định session hiện tại từ cookie.
4. Đánh dấu session là revoked hoặc xóa session record.
5. Xóa cookie bằng Set-Cookie có cùng tên, Domain và Path tương ứng, đặt Max-Age=0 hoặc Expires trong quá khứ.
6. Ghi audit event không chứa session ID thô.
7. Trả phản hồi không tiết lộ dữ liệu phiên.

Các sự kiện có thể yêu cầu thu hồi phiên:

- Người dùng logout.
- Quản trị viên thu hồi phiên.
- Mật khẩu được thay đổi hoặc reset.
- MFA bị xóa hoặc thay đổi theo chính sách.
- Tài khoản bị vô hiệu hóa hoặc nghi ngờ bị xâm nhập.
- Quyền hoặc membership tenant bị thu hồi.
- Phát hiện session bất thường hoặc credential bị lộ.
- Kết thúc quan hệ lao động hoặc quyền truy cập.

Nếu người dùng có nhiều thiết bị, cần phân biệt logout phiên hiện tại với logout tất cả phiên. Giao diện quản lý thiết bị nên hiển thị thông tin đủ để người dùng nhận diện phiên mà không tiết lộ session ID.

## 14. Cookie, token và quyền sau khi thay đổi

Khi quyền người dùng thay đổi, session có thể chứa thông tin cũ. Nếu ứng dụng lưu role hoặc membership trực tiếp trong session và không cập nhật, người dùng có thể giữ quyền đã bị thu hồi.

Các cách xử lý:

- Tra cứu quyền hiện hành từ nguồn có thẩm quyền khi truy cập tài nguyên nhạy cảm.
- Dùng session version hoặc security stamp để phát hiện phiên cũ.
- Thu hồi các session liên quan khi đổi role, tenant hoặc trạng thái tài khoản.
- Giới hạn thời gian cache quyền và có cơ chế invalidation.
- Yêu cầu xác thực lại khi thao tác có rủi ro cao.
- Không xem cookie hợp lệ là bằng chứng rằng mọi quyền trong phiên vẫn còn hiệu lực.

Nếu ứng dụng dùng access token stateless, thay đổi quyền có thể không có hiệu lực cho tới khi token hết hạn hoặc có cơ chế thu hồi. Cần phân biệt vòng đời session cookie với vòng đời access token và refresh token.

## 15. Remember-me và session kéo dài

Remember-me giúp người dùng duy trì đăng nhập sau khi session cookie hết hạn hoặc trình duyệt đóng. Đây là một cơ chế credential riêng, không nên chỉ kéo dài session cookie vô thời hạn.

Nếu triển khai:

- Dùng token ngẫu nhiên có entropy cao, gắn với thiết bị hoặc bản ghi token.
- Chỉ lưu hash của token trong database khi phù hợp.
- Xoay token sau mỗi lần sử dụng thành công.
- Phát hiện token cũ được dùng lại và thu hồi nhóm token liên quan.
- Giới hạn thời hạn tuyệt đối và hỗ trợ thu hồi.
- Yêu cầu xác thực lại cho thao tác nhạy cảm.
- Thông báo khi có thiết bị mới hoặc token bị sử dụng bất thường.

Không dùng mật khẩu, email hoặc user ID làm remember-me token. Không đặt cookie remember-me có quyền tương đương session quản trị nếu không có bước xác minh bổ sung.

## 16. Session trên thiết bị dùng chung và thiết bị di động

Trên máy dùng chung, người dùng có thể quên logout hoặc trình duyệt khôi phục phiên cũ. Ứng dụng nên cung cấp logout rõ ràng, timeout phù hợp và không giữ phiên nhạy cảm quá lâu.

Với ứng dụng di động, cookie jar có thể được chia sẻ hoặc quản lý khác nhau tùy nền tảng và webview. Cần xác minh:

- Cookie có được chia sẻ giữa webview và browser không.
- Token/session được lưu trong secure storage của hệ điều hành khi cần.
- Logout có xóa cookie và credential liên quan ở mọi nơi không.
- Thiết bị bị mất có thể bị thu hồi phiên từ phía server không.
- Deep link và redirect không làm lộ session hoặc authorization code.

Không lưu session cookie trong log ứng dụng, clipboard, file cấu hình hoặc storage không được bảo vệ. Với ứng dụng native, dùng thư viện và cơ chế lưu trữ được nền tảng hỗ trợ.

## 17. Cache, proxy và rò rỉ cookie

Cookie và response xác thực có thể đi qua reverse proxy, CDN, gateway và hệ thống log. Cần xác định thành phần nào được phép nhìn thấy header Cookie và Set-Cookie.

Các biện pháp:

- Không cache response cá nhân hoặc response chứa thông tin xác thực trong shared cache.
- Dùng Cache-Control phù hợp, thường private hoặc no-store cho trang nhạy cảm.
- Không ghi nguyên header Cookie hoặc Set-Cookie vào access log.
- Che giá trị cookie ở APM, tracing, error reporting và công cụ hỗ trợ.
- Giới hạn quyền truy cập log và đặt thời hạn lưu.
- Không chuyển tiếp cookie tới dịch vụ bên thứ ba nếu không có nhu cầu và phê duyệt.
- Kiểm tra proxy không loại bỏ Secure, HttpOnly hoặc SameSite khi chuyển tiếp response.

Khi TLS kết thúc ở proxy, bảo vệ đường truyền nội bộ tới ứng dụng và giới hạn những proxy được phép đặt header thể hiện scheme hoặc client IP. Cấu hình sai có thể khiến ứng dụng tạo cookie không Secure hoặc tin thông tin nguồn giả mạo.

## 18. Kiểm thử session cookie trong phạm vi được duyệt

Kiểm thử dùng tài khoản thử nghiệm, trình duyệt và môi trường đã được phê duyệt. Không lấy cookie của người dùng thật, không thử chiếm phiên bên ngoài phạm vi và không đưa session ID vào báo cáo.

### 18.1. Kiểm tra thuộc tính cookie

- Xác minh session cookie có Secure trong môi trường HTTPS.
- Xác minh HttpOnly được đặt khi JavaScript không cần đọc cookie.
- Xác minh SameSite phù hợp với luồng đăng nhập và SSO.
- Xác minh Domain không rộng hơn nhu cầu; ưu tiên host-only.
- Xác minh Path và thời hạn được thiết lập nhất quán.
- Nếu dùng __Host-, xác minh Secure, Path=/ và không có Domain.
- Kiểm tra cookie trùng tên hoặc phạm vi có thể gây nhầm lẫn.

### 18.2. Kiểm tra vòng đời và rotation

- Xác minh session ID thay đổi sau đăng nhập.
- Kiểm tra session cũ không còn dùng được sau rotation.
- Kiểm tra nâng quyền hoặc hoàn tất MFA tạo trạng thái phiên phù hợp.
- Xác minh idle timeout và absolute timeout ở server.
- Kiểm tra logout làm session mất hiệu lực ngay theo chính sách.
- Kiểm tra reset mật khẩu hoặc vô hiệu hóa tài khoản thu hồi các phiên cần thiết.

### 18.3. Kiểm tra CSRF và trình duyệt

- Kiểm tra request thay đổi trạng thái thiếu CSRF token bị từ chối.
- Kiểm tra token sai hoặc token của phiên khác không được chấp nhận.
- Xác minh Origin/Referer được xử lý theo chính sách.
- Kiểm tra SameSite trong điều hướng nội bộ, cross-site và callback SSO.
- Xác minh GET không thực hiện thao tác thay đổi dữ liệu.

### 18.4. Kiểm tra lưu trữ và log

- Xác minh session ID không xuất hiện trong URL hoặc log.
- Kiểm tra Cookie và Set-Cookie được che ở proxy, APM và error reporting.
- Xác minh session store có quyền truy cập giới hạn.
- Kiểm tra failover hoặc chuyển instance không làm phiên được xác thực sai.
- Xác minh session bị thu hồi không được tái tạo từ cache cũ.

Dừng kiểm thử nếu phát hiện cookie hoặc phiên của người dùng thật, dữ liệu ngoài bộ thử nghiệm, lỗi dịch vụ tăng bất thường hoặc request vượt phạm vi. Ghi nhận tình huống và báo đầu mối theo Rules of Engagement.

## 19. Ví dụ thiết kế session cookie cho ứng dụng đa tenant

Một cổng quản lý tài liệu phục vụ nhiều doanh nghiệp. Người dùng đăng nhập qua password hoặc SSO, sau đó dùng session cookie để truy cập tài liệu thuộc tenant của mình.

Thiết kế tham chiếu:

| Thành phần | Kiểm soát |
|---|---|
| Cookie name | __Host-session |
| Cookie scope | Host-only, Path=/ |
| Transport | HTTPS, Secure |
| Script access | HttpOnly |
| SameSite | Lax nếu luồng nghiệp vụ cho phép |
| Session ID | Ngẫu nhiên, entropy cao, không chứa thông tin người dùng |
| Session store | Server-side store dùng chung, TTL và revocation |
| Tenant | Lấy từ session đã xác minh và kiểm tra quyền theo object |
| Idle timeout | Theo chính sách rủi ro của ứng dụng |
| Absolute timeout | Giới hạn tổng tuổi phiên |
| Rotation | Sau login, MFA completion và nâng quyền |
| CSRF | Token gắn với phiên và kiểm tra cho request thay đổi trạng thái |
| Logout | Thu hồi server-side và xóa cookie |
| Audit | Principal reference, session fingerprint, thời điểm và kết quả |

Khi người dùng thuộc tenant A truy cập tài liệu, backend phải xác minh quyền trên tài liệu và tenant từ dữ liệu phía server. Cookie hợp lệ chỉ xác nhận phiên đã được thiết lập; nó không tự cấp quyền tới mọi tenant hoặc mọi đối tượng.

## 20. Mẫu hồ sơ cấu hình session cookie

YAML sau minh họa cách ghi nhận các thuộc tính cần kiểm soát. Tên trường và giá trị cần được điều chỉnh theo framework, browser support và chính sách thực tế.

~~~yaml
session_cookie:
  id: web-session-v1
  cookie:
    name: __Host-session
    host_only: true
    path: /
    secure: true
    http_only: true
    same_site: Lax
    persistent: false
  session:
    id_source: cryptographically_secure_random
    minimum_entropy_bits: 128
    server_side_store: true
    store_session_id_as_hash: true
    idle_timeout_minutes: policy_defined
    absolute_timeout_hours: policy_defined
    rotate_after:
      - authentication
      - mfa_completion
      - privilege_change
    revoke_on:
      - logout
      - password_reset
      - account_disable
      - security_incident
      - tenant_membership_change
  csrf:
    protection_required: true
    token_bound_to_session: true
    validate_state_changing_requests: true
  logging:
    log_session_id: false
    log_cookie_header: false
    log_session_fingerprint: true
  ownership:
    asset_owner: web_application_team
    identity_owner: identity_platform_team
    review_date: "2026-11-28"
~~~

Các giá trị timeout và chính sách rotation trong ví dụ là placeholder. Cần xác định theo phân loại dữ liệu, mức quyền, yêu cầu nghiệp vụ và khả năng thu hồi. Không sao chép cấu hình mẫu thành mặc định chung cho mọi ứng dụng.

## 21. Chỉ số giám sát session

Các chỉ số giúp đánh giá chất lượng quản lý phiên và phát hiện lạm dụng:

| Chỉ số | Ý nghĩa |
|---|---|
| Active session count | Số phiên đang hoạt động theo ứng dụng và tenant |
| Session age distribution | Phân bố tuổi phiên và số phiên vượt ngưỡng |
| Idle expiration rate | Tỷ lệ phiên hết hạn do không hoạt động |
| Absolute expiration rate | Tỷ lệ phiên đạt giới hạn tuổi tuyệt đối |
| Session rotation success | Tỷ lệ sự kiện cần rotation được xử lý thành công |
| Revocation latency | Thời gian từ yêu cầu thu hồi tới khi phiên không còn hiệu lực |
| Concurrent session anomalies | Số phiên đồng thời có dấu hiệu bất thường |
| CSRF rejection rate | Tỷ lệ request bị từ chối do kiểm tra CSRF |
| Cookie configuration compliance | Tỷ lệ endpoint phát cookie đúng thuộc tính |
| Session store availability | Khả năng sẵn sàng và lỗi của session store |

Cần xây dựng baseline theo loại người dùng và chức năng. Nhiều session đồng thời có thể hợp lệ khi người dùng dùng nhiều thiết bị; cần kết hợp thời gian, thiết bị, địa chỉ nguồn và hành động sau đăng nhập trước khi cảnh báo.

## 22. Sai lầm thường gặp

**Chỉ xóa cookie ở trình duyệt khi logout.** Session record phía server có thể vẫn còn hiệu lực. Thu hồi phiên ở server rồi mới xóa cookie.

**Không xoay session ID sau đăng nhập.** Session trước xác thực có thể bị cố định. Tạo ID mới và vô hiệu hóa ID cũ.

**Dùng cookie không có Secure.** Cookie có thể bị gửi qua kết nối không an toàn. Bắt buộc HTTPS và Secure trong production.

**Cho JavaScript đọc session cookie không cần thiết.** Điều này làm tăng tác động khi có XSS. Dùng HttpOnly cho session credential.

**Coi SameSite là biện pháp CSRF duy nhất.** Luồng cross-site hoặc trình duyệt có hành vi khác nhau có thể làm chính sách không đủ. Dùng CSRF token và kiểm tra Origin phù hợp.

**Đặt Domain quá rộng.** Cookie bị gửi tới nhiều subdomain hơn cần thiết. Ưu tiên host-only cookie và đánh giá ranh giới subdomain.

**Dùng Path như ranh giới bảo mật.** Path chỉ điều khiển phạm vi gửi cookie, không cô lập ứng dụng mạnh. Tách host khi cần.

**Không có absolute timeout.** Hoạt động nền có thể giữ session sống mãi. Kết hợp idle timeout và absolute timeout.

**Chỉ dựa vào cookie hết hạn ở browser.** Server có thể vẫn chấp nhận session record cũ. Kiểm tra thời hạn và trạng thái ở server.

**Lưu session ID trong log.** Log trở thành nơi chứa bearer credential. Che cookie và chỉ ghi fingerprint hoặc mã tham chiếu.

**Không thu hồi phiên khi quyền thay đổi.** Session có thể giữ role hoặc tenant cũ. Dùng version, tra cứu quyền hiện hành và thu hồi phiên liên quan.

**Dùng remember-me như session kéo dài vô hạn.** Token lâu dài có thể bị lạm dụng. Tách token, xoay vòng, giới hạn thời hạn và hỗ trợ thu hồi.

## 23. Quy trình rà soát session cookie

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê mọi host và endpoint phát hoặc nhận session cookie.
2. Xác định ứng dụng, môi trường, Asset Owner, Identity Owner và phạm vi domain.
3. Kiểm tra tên cookie, host-only, Domain, Path, Secure, HttpOnly, SameSite và thời hạn.
4. Xác minh session ID có entropy đủ lớn và không chứa dữ liệu nhận diện.
5. Kiểm tra session store, quyền truy cập, TTL, backup, replication và log.
6. Xác minh rotation sau login, MFA, nâng quyền và các sự kiện nhạy cảm.
7. Kiểm tra idle timeout, absolute timeout, logout và thu hồi phiên.
8. Rà soát CSRF token, Origin/Referer, SameSite và các luồng cross-site.
9. Kiểm tra session trên subdomain, proxy, CDN, browser và mobile client.
10. Kiểm thử bằng tài khoản thử nghiệm trong phạm vi được duyệt.
11. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
12. Kiểm tra lại sau khi sửa và cập nhật attack surface inventory.

Mỗi ứng dụng cần duy trì bản ghi về cookie, session store, timeout, rotation, CSRF, logout, cơ chế thu hồi và phụ thuộc. Khi có thay đổi domain, proxy, Identity Provider hoặc cách lưu phiên, cần đánh giá lại tác động tới cookie scope và ranh giới tin cậy.

## Kết luận

Session cookie đại diện cho quyền truy cập của một phiên đã xác thực, vì vậy cần được bảo vệ như credential. Thiết kế an toàn bắt đầu bằng session ID ngẫu nhiên và không mang dữ liệu, cookie host-only với Secure, HttpOnly và SameSite phù hợp, session state được kiểm soát ở server, rotation sau đăng nhập và nâng quyền, CSRF protection, idle cùng absolute timeout và thu hồi thực sự khi logout hoặc có sự kiện bảo mật. Khi inventory và kiểm thử bao phủ cả cookie, session store, proxy, trình duyệt và các luồng cross-site, tổ chức có thể giảm nguy cơ chiếm phiên và duy trì quyền truy cập đúng trong suốt vòng đời xác thực.
