# Session identifier

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích session identifier và vai trò của nó trong việc duy trì trạng thái đăng nhập, phân biệt session identifier với access token và các loại token khác, thiết kế định danh phiên khó đoán và không mang thông tin nhạy cảm, đồng thời quản lý vòng đời phiên từ tạo, sử dụng, gia hạn đến hết hạn và thu hồi. Bạn cũng sẽ biết cách bảo vệ cookie, giảm rủi ro session fixation, theft và replay, theo dõi phiên trên nhiều máy chủ và kiểm thử trong phạm vi được phê duyệt.

## 1. Session identifier là gì?

**Session identifier** (mã định danh phiên) là một giá trị mà client gửi lại trong các request để server nhận biết những request đó thuộc cùng một phiên tương tác. Trong ứng dụng web, session identifier thường được lưu trong cookie và được gửi tự động theo các request phù hợp với domain, path và chính sách cookie.

HTTP về bản chất không duy trì trạng thái đăng nhập giữa các request. Sau khi người dùng xác thực thành công, ứng dụng cần một cơ chế để liên kết request tiếp theo với trạng thái đã xác thực. Một cách phổ biến là server tạo một session record, cấp cho client một định danh ngẫu nhiên và dùng định danh đó để tra cứu phiên ở các request sau.

Ví dụ, trình duyệt có thể nhận cookie:

```http
Set-Cookie: __Host-session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Trong ví dụ này, giá trị cookie là định danh phiên. Server dùng nó để tra cứu trạng thái phiên tương ứng. Cookie không nên chứa password, thông tin cá nhân, role có thể tự sửa hoặc dữ liệu bí mật không cần thiết.

Session identifier là một bearer credential: ai sở hữu giá trị hợp lệ có thể có khả năng sử dụng phiên tương ứng. Vì vậy, định danh cần đủ khó đoán, được truyền qua kênh bảo vệ, lưu trữ và ghi log đúng cách, có thời hạn và có thể thu hồi.

## 2. Session identifier khác gì access token?

Các thuật ngữ session, session ID, access token và refresh token có thể được dùng lẫn nhau trong trao đổi hằng ngày, nhưng chúng có vai trò khác nhau.

| Thành phần | Vai trò | Cách quản lý thường gặp |
|---|---|---|
| Session identifier | Tham chiếu đến phiên được server quản lý | Giá trị opaque, ngẫu nhiên; server tra cứu session store |
| Session record | Trạng thái phiên lưu phía server | Chứa user ID, thời hạn, trạng thái, quyền/ngữ cảnh cần thiết |
| Access token | Credential cho phép truy cập API trong scope và thời hạn nhất định | Có thể là token opaque hoặc token tự chứa như JWT; được xác minh theo thiết kế API |
| Refresh token | Credential dùng để xin access token mới | Lưu giữ cẩn thận, xoay vòng và phát hiện reuse theo chính sách |
| CSRF token | Giá trị hỗ trợ xác minh request phát sinh từ ứng dụng hợp lệ trong một số thiết kế | Không dùng thay session ID hoặc access token |
| Password reset token | Token dùng cho một hành động cụ thể, thường chỉ một lần và có thời hạn ngắn | Gắn với tài khoản và mục đích reset; thu hồi sau khi dùng |

Một ứng dụng có thể dùng session cookie để xác thực người dùng với web backend, trong khi backend gọi API khác bằng access token của service. Một ứng dụng khác có thể dùng access token trực tiếp cho API. Cần xác định chính xác credential nào được gửi trong từng luồng và hệ thống nào chịu trách nhiệm xác minh.

JWT không mặc nhiên là session identifier. JWT thường mang các claim được ký để bên nhận xác minh mà không cần tra cứu trạng thái ở mỗi request, trong khi session identifier opaque thường là khóa tham chiếu đến trạng thái server-side. Nếu dùng JWT cho phiên đăng nhập, vẫn cần thiết kế thời hạn, thu hồi, rotation và xử lý logout; chữ ký hợp lệ không tự làm token hết hiệu lực ngay khi người dùng đăng xuất.

## 3. Vòng đời của một phiên

Vòng đời phiên cần có các trạng thái và điều kiện chuyển đổi rõ ràng. Một luồng web phổ biến gồm:

```mermaid
flowchart TD
    A[Client chưa xác thực] --> B[Đăng nhập và xác minh]
    B --> C[Tạo session mới]
    C --> D[Cấp session identifier]
    D --> E[Request tiếp theo gửi cookie]
    E --> F[Server tra cứu và kiểm tra phiên]
    F --> G{Phiên hợp lệ?}
    G -->|Có| H[Thực thi theo quyền hiện tại]
    G -->|Không| I[Từ chối hoặc yêu cầu đăng nhập]
    H --> J{Sự kiện vòng đời?}
    J -->|Hoạt động| E
    J -->|Hết hạn / logout / thu hồi| K[Vô hiệu hóa session record]
    K --> L[Xóa cookie phía client]
```

Các bước cần được xác định:

1. **Tạo phiên:** sau khi xác thực thành công, server tạo session identifier mới bằng nguồn ngẫu nhiên mật mã.
2. **Phát hành:** gửi định danh qua cookie hoặc cơ chế được thiết kế cho client.
3. **Xác minh request:** tra cứu phiên, kiểm tra trạng thái, thời hạn và ngữ cảnh cần thiết.
4. **Cập nhật:** cập nhật thời điểm hoạt động, quyền hoặc dữ liệu phiên theo chính sách.
5. **Rotation:** thay định danh sau những sự kiện làm thay đổi mức tin cậy hoặc quyền.
6. **Hết hạn/thu hồi:** vô hiệu hóa session record và ngăn sử dụng lại.
7. **Xóa phía client:** yêu cầu trình duyệt xóa cookie với cùng phạm vi thuộc tính phù hợp.

Việc xóa cookie ở trình duyệt không đủ để kết thúc phiên nếu server vẫn chấp nhận session identifier cũ. Ngược lại, vô hiệu hóa session record nhưng không xóa cookie có thể khiến trình duyệt tiếp tục gửi một giá trị không còn hợp lệ. Cần xử lý cả hai phía.

## 4. Thiết kế session identifier an toàn

### 4.1. Tính ngẫu nhiên và entropy

Session identifier cần được tạo bằng **cryptographically secure pseudorandom number generator (CSPRNG)** của nền tảng. Không dùng timestamp, số thứ tự, username, email, ID database tăng dần, giá trị hash đơn giản của dữ liệu dễ đoán hoặc PRNG thông thường.

Định danh cần có đủ entropy để việc đoán trúng một phiên đang hoạt động là không khả thi trong mô hình đe dọa của hệ thống. Mức tối thiểu thường được khuyến nghị là ít nhất 128 bit entropy cho session identifier được tạo ngẫu nhiên; hệ thống có thể dùng mức cao hơn theo chuẩn và thư viện nền tảng. Độ dài chuỗi ký tự không đồng nghĩa với entropy: một chuỗi dài nhưng được tạo từ timestamp hoặc dữ liệu dự đoán được vẫn yếu.

Hãy dùng API sinh số ngẫu nhiên an toàn của ngôn ngữ hoặc framework, thay vì tự xây dựng thuật toán. Nếu định danh được mã hóa dạng Base64URL hoặc hex, cần bảo đảm việc chuyển đổi không làm giảm entropy.

### 4.2. Opaque và không chứa dữ liệu nghiệp vụ

Session identifier nên là một giá trị opaque, không tiết lộ user ID, email, role, tenant, thời gian tạo hoặc trạng thái tài khoản. Client chỉ cần lưu và gửi lại giá trị; server giữ dữ liệu phiên trong session store.

Không dùng cấu trúc như `userId=123&role=admin` làm session identifier, kể cả khi chuỗi được mã hóa Base64. Mã hóa biểu diễn không cung cấp tính bí mật hoặc tính toàn vẹn. Nếu cần truyền dữ liệu tự chứa, phải dùng cơ chế token được thiết kế, ký và xác minh đúng cách; không nên biến session ID thành một gói dữ liệu tự chế.

### 4.3. Duy nhất và không tái sử dụng

Định danh mới cần có xác suất va chạm không đáng kể. Khi tạo phiên, server nên bảo đảm giá trị chưa được dùng cho một phiên đang tồn tại. Session ID cũ không nên được tái sử dụng cho người dùng khác, kể cả sau khi phiên đã hết hạn.

Không dùng lại session ID trước đăng nhập cho phiên đã xác thực. Sau khi người dùng đăng nhập hoặc nâng quyền, tạo định danh mới và vô hiệu hóa định danh trước đó để giảm rủi ro session fixation.

### 4.4. Không đưa session ID vào URL

Tránh truyền session identifier qua query string, path hoặc fragment của URL. URL có thể xuất hiện trong browser history, bookmark, access log, analytics, ảnh chụp màn hình, liên kết được chia sẻ và HTTP Referer. Cookie với thuộc tính phù hợp thường là lựa chọn tốt hơn cho session web.

Nếu một giao thức hoặc client đặc thù buộc phải truyền credential trong URL, cần đánh giá riêng rủi ro rò rỉ, giới hạn thời hạn, phạm vi và quyền, đồng thời không dùng cách đó cho phiên đăng nhập web thông thường.

## 5. Bảo vệ session cookie

Cookie là cơ chế phổ biến để lưu session identifier trong trình duyệt. Các thuộc tính của cookie ảnh hưởng đến cách trình duyệt lưu và gửi credential.

| Thuộc tính | Tác dụng | Lưu ý |
|---|---|---|
| `Secure` | Chỉ gửi cookie qua kết nối HTTPS | Cần dùng cho cookie phiên; toàn bộ luồng đăng nhập phải được bảo vệ bằng TLS |
| `HttpOnly` | Ngăn JavaScript đọc cookie qua API trình duyệt thông thường | Giảm khả năng lấy cookie trực tiếp qua XSS, nhưng không ngăn XSS thực hiện hành động thay người dùng |
| `SameSite` | Hạn chế gửi cookie trong một số ngữ cảnh cross-site | `Lax` thường là lựa chọn mặc định thực tế; `Strict` chặt hơn; `None` cần `Secure` và đánh giá CSRF riêng |
| `Path` | Giới hạn đường dẫn request mà trình duyệt gửi cookie | Không phải ranh giới bảo mật mạnh giữa các ứng dụng cùng host |
| `Domain` | Xác định host/domain nhận cookie | Bỏ thuộc tính này để tạo host-only cookie nếu không cần chia sẻ subdomain |
| `Max-Age` / `Expires` | Xác định thời gian cookie tồn tại ở client | Không thay thế thời hạn và trạng thái phiên ở server |

Ví dụ cookie host-only với prefix `__Host-`:

```http
Set-Cookie: __Host-session=<random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Prefix `__Host-` yêu cầu cookie được đặt với `Secure`, `Path=/` và không có thuộc tính `Domain` theo quy tắc của trình duyệt hỗ trợ prefix này. Điều đó giúp giới hạn cookie ở host phát hành. Nếu ứng dụng cần chia sẻ cookie giữa các subdomain, phải thiết kế domain scope và rủi ro tương ứng; không dùng phạm vi rộng hơn chỉ để tiện cấu hình.

`SameSite` không thay thế toàn bộ cơ chế chống CSRF. Với ứng dụng dùng cookie tự động gửi kèm request, cần đánh giá CSRF theo kiến trúc và có thể kết hợp CSRF token, kiểm tra Origin/Referer, xác nhận lại thao tác nhạy cảm và quy tắc method/content type. XSS cũng có thể thực hiện request từ origin hợp lệ dù cookie có `HttpOnly`.

### 5.1. TLS và HSTS

Session cookie chỉ được bảo vệ trên đường truyền khi kết nối dùng TLS đúng cách. Chuyển hướng HTTP sang HTTPS nên được thực hiện sớm, tránh phát hành cookie phiên qua HTTP và cân nhắc HTTP Strict Transport Security (HSTS) cho domain phù hợp. Không để nội dung hỗn hợp hoặc endpoint không bảo vệ làm lộ credential.

### 5.2. Phạm vi domain và subdomain

Đặt cookie ở domain cha có thể khiến cookie được gửi đến nhiều subdomain. Nếu một subdomain cũ hoặc do nhà cung cấp quản lý bị xâm nhập, phạm vi rộng có thể làm tăng nguy cơ lộ hoặc lạm dụng phiên. Ưu tiên host-only cookie nếu kiến trúc cho phép. Nếu cần chia sẻ phiên, ghi rõ subdomain được tin cậy, owner và kiểm soát tương ứng.

## 6. Session fixation

**Session fixation** là tình huống kẻ tấn công khiến nạn nhân sử dụng một session identifier mà kẻ tấn công đã biết hoặc có thể kiểm soát. Nếu ứng dụng giữ nguyên định danh đó sau khi nạn nhân đăng nhập, kẻ tấn công có thể sử dụng cùng định danh để tiếp tục phiên đã được xác thực.

Biện pháp quan trọng nhất là **rotate session ID sau khi xác thực thành công**. Cũng cần rotate sau các sự kiện làm thay đổi mức tin cậy hoặc quyền, chẳng hạn hoàn tất MFA, chuyển tenant, nâng quyền, thay đổi mật khẩu hoặc xác nhận lại danh tính cho thao tác nhạy cảm theo chính sách.

Quy trình rotation cần bảo đảm:

- Server tạo session ID mới bằng CSPRNG.
- Session mới được liên kết với đúng người dùng và trạng thái xác thực mới.
- Session ID cũ bị vô hiệu hóa hoặc giới hạn theo quy trình chuyển tiếp rất ngắn nếu có lý do tương thích.
- Cookie mới được gửi với đầy đủ thuộc tính bảo vệ.
- Các request đồng thời không làm phiên cũ tiếp tục được chấp nhận ngoài dự kiến.
- Sự kiện rotation được ghi nhận mà không log giá trị session ID.

Không chỉ rotate sau login. Nếu ứng dụng có trạng thái anonymous session trước đăng nhập, phải bảo đảm định danh đó không trở thành định danh của phiên đã xác thực.

## 7. Session theft và replay

**Session theft** là việc kẻ tấn công lấy được session identifier hoặc credential tương đương. **Replay** là việc sử dụng lại credential hợp lệ đã bị thu thập để gửi request như chủ phiên.

Các nguồn rủi ro gồm:

- XSS hoặc script bên thứ ba có thể thực hiện hành động trong ngữ cảnh người dùng.
- Cookie bị gửi qua HTTP hoặc bị lộ trên mạng không bảo vệ.
- Session ID xuất hiện trong URL, log, analytics, error report hoặc ảnh chụp.
- Malware hoặc extension độc hại truy cập dữ liệu trình duyệt.
- Thiết bị dùng chung không được đăng xuất hoặc xóa phiên đúng cách.
- Backup, session store hoặc hệ thống giám sát lưu credential không an toàn.
- Credential bị lộ từ máy chủ, proxy hoặc công cụ hỗ trợ.

Các biện pháp giảm thiểu:

- Dùng HTTPS, `Secure`, `HttpOnly`, `SameSite` và scope cookie hẹp.
- Giảm XSS bằng output encoding, sanitization phù hợp, CSP và quản lý dependency.
- Không ghi session ID hoặc cookie nguyên dạng vào log và telemetry.
- Giới hạn thời gian sống, quyền và phạm vi của phiên.
- Rotate sau xác thực và sự kiện nhạy cảm.
- Thu hồi phiên khi logout, đổi mật khẩu, nghi ngờ xâm nhập hoặc thay đổi quyền theo policy.
- Giám sát hành vi bất thường và hỗ trợ người dùng kết thúc các phiên khác.
- Bảo vệ thiết bị và session store.

Không nên chỉ dựa vào IP hoặc User-Agent để ràng buộc phiên. Địa chỉ IP có thể thay đổi do mạng di động, VPN hoặc NAT; User-Agent có thể thay đổi và dễ giả mạo. Ràng buộc quá cứng có thể khóa nhầm người dùng hợp lệ mà không ngăn được kẻ tấn công có đủ thông tin. Nếu dùng tín hiệu thiết bị hoặc ngữ cảnh, hãy coi chúng là tín hiệu rủi ro bổ sung và có quy trình xử lý thay đổi hợp lệ.

## 8. Thời hạn phiên: idle timeout và absolute timeout

Phiên cần có giới hạn thời gian để giảm cửa sổ sử dụng credential bị lộ.

- **Idle timeout:** phiên hết hạn sau một khoảng thời gian không có hoạt động phù hợp.
- **Absolute timeout:** phiên hết hạn sau tổng thời gian tối đa kể từ khi được tạo hoặc xác thực, bất kể hoạt động.
- **Reauthentication:** yêu cầu xác thực lại trước hoặc khi thực hiện thao tác nhạy cảm, ngay cả khi phiên vẫn còn hiệu lực.

Idle timeout giúp kết thúc phiên bị bỏ quên. Absolute timeout giới hạn thời gian một phiên có thể tồn tại liên tục. Giá trị cụ thể cần dựa trên mức nhạy cảm, loại ứng dụng, thiết bị, quy định và trải nghiệm người dùng; phiên quản trị hoặc ứng dụng xử lý dữ liệu nhạy cảm thường cần chính sách chặt hơn.

Không nên để mọi request tự động kéo dài absolute timeout vô hạn. Nếu có sliding expiration, cần định nghĩa rõ hoạt động nào được tính là hoạt động hợp lệ, cách cập nhật thời gian và giới hạn tối đa. Các request nền hoặc heartbeat không nhất thiết phải giữ phiên đăng nhập mãi mãi.

Thời hạn cookie phía client không thay thế timeout phía server. Người dùng có thể giữ lại hoặc gửi lại giá trị cookie trước đó; server phải kiểm tra thời hạn và trạng thái session record mỗi khi nhận request.

## 9. Thu hồi, logout và quản lý phiên đồng thời

Logout cần vô hiệu hóa phiên phía server và xóa cookie phía client. Nếu chỉ xóa cookie, session ID bị sao chép trước đó vẫn có thể hoạt động. Nếu chỉ vô hiệu hóa server record, trình duyệt vẫn gửi cookie cũ và có thể tạo trải nghiệm lỗi hoặc retry không cần thiết.

Các sự kiện nên kích hoạt thu hồi hoặc đánh giá lại phiên:

- Người dùng chủ động logout.
- Quản trị viên vô hiệu hóa tài khoản hoặc thu hồi phiên.
- Mật khẩu được thay đổi hoặc reset.
- Có dấu hiệu credential hoặc thiết bị bị xâm nhập.
- Quyền, role hoặc membership thay đổi theo chính sách.
- Tài khoản bị khóa, đình chỉ hoặc xóa.
- Phiên hết idle timeout hoặc absolute timeout.
- Hoàn tất một quy trình nhạy cảm cần kết thúc hoặc nâng cấp phiên.

Ứng dụng có thể hỗ trợ nhiều phiên đồng thời trên nhiều thiết bị. Cần quyết định người dùng có thể xem danh sách phiên, kết thúc một phiên cụ thể hoặc kết thúc tất cả phiên hay không. Mỗi session record nên có metadata tối thiểu để phân biệt thiết bị hoặc lần đăng nhập, nhưng không thu thập quá mức hoặc hiển thị thông tin nhạy cảm.

Khi người dùng chọn “đăng xuất khỏi tất cả thiết bị”, server phải vô hiệu hóa mọi phiên liên quan theo một thao tác có thể xác minh. Có thể dùng user-level session version hoặc cơ chế thu hồi tập trung, nhưng cần xử lý cache và replica để phiên cũ không tiếp tục được chấp nhận do độ trễ đồng bộ.

## 10. Lưu trữ session state phía server

Với session ID opaque, server thường lưu session record trong database, cache hoặc session store chuyên dụng. Bản ghi có thể chứa:

- Session ID hoặc giá trị tra cứu an toàn tương ứng.
- User ID và trạng thái xác thực.
- Thời điểm tạo, hoạt động gần nhất và thời điểm hết hạn tuyệt đối.
- Thông tin xác thực đã hoàn tất, ví dụ MFA level hoặc thời điểm reauthentication.
- Tenant hoặc context cần thiết, với cách xử lý khi membership thay đổi.
- Metadata thiết bị tối thiểu phục vụ quản lý phiên và điều tra.
- Trạng thái revoked/active và lý do kết thúc nếu cần.

Không lưu password, private key hoặc access token không cần thiết trong session record. Quyền có thể được tra cứu từ nguồn chính sách hiện hành thay vì giữ bản sao dài hạn; nếu lưu snapshot để tối ưu, cần có cơ chế cập nhật hoặc thu hồi khi quyền thay đổi.

### 10.1. Bảo vệ session store

Session store chứa credential tham chiếu đến tài khoản đã xác thực nên cần được bảo vệ như tài sản nhạy cảm. Giới hạn quyền đọc/ghi, mã hóa kết nối và dữ liệu theo yêu cầu, bảo vệ backup, giám sát truy cập và không công khai store ra mạng không cần thiết.

Có thể cân nhắc chỉ lưu hash hoặc HMAC của session ID trong store để giảm giá trị của dữ liệu bị đọc trái phép. Vì session ID có entropy cao và không cần khôi phục lại từ store, hệ thống có thể tính giá trị tra cứu từ ID nhận được. Nếu áp dụng, cần thiết kế key management, rotation và lookup nhất quán. Đây là lớp bảo vệ bổ sung; nó không thay thế quyền truy cập chặt chẽ, mã hóa và giám sát store.

### 10.2. Nhiều máy chủ và cache

Trong kiến trúc nhiều instance, mọi máy chủ cần xác minh cùng trạng thái phiên. Có thể dùng shared session store hoặc một cơ chế phân phối trạng thái nhất quán. Sticky session chỉ định tuyến người dùng về cùng instance; nó không tự giải quyết failover, thu hồi phiên tập trung hoặc phiên truy cập từ nhiều vùng.

Nếu cache session, cần xác định TTL, invalidation và hành vi khi store không khả dụng. Cache không được tiếp tục chấp nhận phiên đã bị thu hồi. Với thao tác nhạy cảm, có thể cần đọc trạng thái có tính nhất quán cao hơn hoặc kiểm tra phiên bản thu hồi.

## 11. CSRF, XSS và session security

Session cookie thường được trình duyệt tự động gửi kèm request phù hợp. Điều này tạo rủi ro CSRF: một trang bên ngoài có thể khiến trình duyệt gửi request đến ứng dụng đang đăng nhập. SameSite giúp giảm một số kịch bản, nhưng không nên coi là biện pháp duy nhất cho mọi kiến trúc.

Đối với thao tác thay đổi trạng thái, hãy đánh giá CSRF token, kiểm tra Origin/Referer, SameSite, method và content type, cùng yêu cầu xác nhận bổ sung cho hành động nhạy cảm. Không dùng GET cho thao tác thay đổi trạng thái.

XSS có thể cho phép script độc hại thực hiện request trong ngữ cảnh ứng dụng. `HttpOnly` ngăn script đọc trực tiếp cookie nhưng không ngăn script gửi request mà trình duyệt tự đính kèm cookie. Vì vậy, session security phải đi cùng phòng chống XSS: output encoding, sanitization theo ngữ cảnh, CSP, quản lý script bên thứ ba và cập nhật dependency.

## 12. Kiểm kê session và token trong attack surface

Session identifier và các credential liên quan nên được ghi nhận trong inventory cùng hệ thống phát hành và xác minh.

Các trường thông tin có thể gồm:

| Trường | Mục đích |
|---|---|
| Session mechanism ID | Định danh cơ chế phiên hoặc ứng dụng |
| Client/application | Web, mobile, admin console hoặc service client |
| Issuer/validator | Thành phần tạo và xác minh phiên |
| Transport/storage | Cookie, header hoặc cơ chế client khác; nơi lưu phía server |
| Cookie attributes | Secure, HttpOnly, SameSite, Path, Domain và prefix |
| Identifier design | Opaque, CSPRNG, entropy và định dạng |
| Rotation events | Login, MFA, privilege/tenant change hoặc reauthentication |
| Expiration policy | Idle timeout, absolute timeout và reauthentication |
| Revocation events | Logout, password reset, account disable và incident response |
| Session store | Loại store, vùng mạng, owner và quyền truy cập |
| Concurrent session policy | Số phiên, quản lý thiết bị và revoke-all |
| CSRF/XSS controls | Biện pháp bảo vệ request và nội dung client |
| Monitoring | Sự kiện, cảnh báo và chỉ số bất thường |
| Owner / last verified | Nhóm chịu trách nhiệm và thời điểm xác minh |

Ví dụ bản ghi minh họa:

```yaml
session_mechanism_id: WEB-CUSTOMER-SESSION
application: customer-portal
client: browser
identifier_type: opaque_random
generation: platform_cs_prng
entropy_bits: 128
transport: host_only_cookie
cookie:
  name: __Host-session
  secure: true
  http_only: true
  same_site: Lax
  path: /
  domain: omitted
rotation:
  after_login: true
  after_mfa: true
  after_privilege_change: true
expiration:
  idle_timeout: policy_defined
  absolute_timeout: policy_defined
revocation:
  logout: server_side
  password_reset: revoke_related_sessions
store: shared_session_store
owner: identity-platform-team
last_verified: 2026-11-15
```

Đây là ví dụ cấu trúc, không phải giá trị cấu hình bắt buộc cho mọi hệ thống. Không lưu session ID thực, cookie, token hoặc secret vào inventory.

## 13. Kiểm thử session identifier có kiểm soát

Kiểm thử cần có scope rõ ràng: ứng dụng, môi trường, tài khoản thử nghiệm, thiết bị, role, tenant và thao tác được phép. Không thu thập hoặc sử dụng session của người dùng thật; không thử replay credential ngoài tài khoản thử nghiệm.

Một quy trình kiểm tra an toàn:

1. **Xác nhận cơ chế:** xác định session cookie, validator, session store và luồng đăng nhập/logout.
2. **Kiểm tra cookie:** xác minh `Secure`, `HttpOnly`, `SameSite`, Path, Domain và prefix phù hợp.
3. **Kiểm tra định danh:** xác nhận session ID được tạo bằng CSPRNG, không chứa dữ liệu có thể suy ra và không xuất hiện trong URL hoặc log.
4. **Kiểm tra rotation:** so sánh session ID trước và sau login, MFA hoặc thay đổi quyền bằng tài khoản thử nghiệm; xác minh ID cũ bị vô hiệu hóa.
5. **Kiểm tra timeout:** xác minh idle và absolute timeout ở server, không chỉ dựa vào thời gian cookie phía client.
6. **Kiểm tra logout/revocation:** xác nhận cookie bị xóa và session ID cũ không còn được chấp nhận ở các instance liên quan.
7. **Kiểm tra CSRF/XSS controls:** xem chính sách cookie, CSRF token, CSP và cách xử lý nội dung; chỉ dùng payload thử nghiệm vô hại trong môi trường được phép.
8. **Kiểm tra phiên đồng thời:** xác minh revoke-one, revoke-all và hành vi sau đổi mật khẩu hoặc vô hiệu hóa tài khoản.
9. **Kiểm tra log/monitoring:** bảo đảm log không chứa credential và sự kiện bất thường được ghi nhận.
10. **Retest:** xác minh sửa lỗi trên mọi node, vùng và client nằm trong scope.

Không cần đoán session ID hoặc thử lấy cookie của người khác để đánh giá entropy. Có thể review cách gọi CSPRNG, độ dài/entropy theo thiết kế, kiểm tra cấu hình và dùng test harness. Không tạo tải lớn trên session store hoặc gửi request đồng thời quá mức nếu chưa có ngưỡng được phê duyệt.

## 14. Phát hiện và ứng phó bất thường

Các tín hiệu cần theo dõi có thể gồm:

- Một session ID xuất hiện từ các ngữ cảnh thiết bị hoặc vị trí bất thường trong thời gian ngắn.
- Nhiều request bị từ chối do session hết hạn, revoked hoặc không hợp lệ.
- Session ID cũ tiếp tục được gửi sau khi rotation hoặc logout.
- Một tài khoản có số phiên hoặc số lần đăng nhập tăng bất thường.
- Session được sử dụng sau khi mật khẩu đổi, tài khoản bị khóa hoặc role bị thu hồi.
- Thay đổi cookie policy, session timeout hoặc session store configuration ngoài quy trình.
- Truy cập bất thường vào session store, backup hoặc secret liên quan.
- Nhiều lỗi CSRF, XSS hoặc request nhạy cảm không có ngữ cảnh xác thực phù hợp.

Không nên kết luận session bị đánh cắp chỉ từ việc IP hoặc User-Agent thay đổi. Dùng nhiều tín hiệu, ngữ cảnh người dùng và mức độ nhạy cảm của thao tác để đánh giá. Với dấu hiệu có độ tin cậy cao, có thể yêu cầu xác thực lại, thu hồi phiên liên quan hoặc toàn bộ phiên của tài khoản theo quy trình ứng phó.

Khi nghi ngờ session bị xâm phạm:

1. Xác định tài khoản, session mechanism, thời gian và các request liên quan.
2. Thu hồi session ID hoặc credential bị ảnh hưởng ở server-side store.
3. Cân nhắc revoke-all và yêu cầu đăng nhập/MFA lại nếu phạm vi chưa rõ.
4. Bảo toàn log đã loại bỏ credential, audit event và bằng chứng session store.
5. Điều tra nguồn rò rỉ như XSS, malware, log, proxy, thiết bị hoặc cấu hình cookie.
6. Xoay vòng secret hoặc khóa liên quan nếu có dấu hiệu bị lộ.
7. Xác minh các node và replica không còn chấp nhận phiên cũ.
8. Cập nhật inventory, nguyên nhân gốc và biện pháp ngăn tái diễn.

## 15. Ví dụ: session đăng nhập của cổng khách hàng

Giả sử một cổng khách hàng dùng cookie để duy trì phiên sau khi người dùng đăng nhập bằng mật khẩu và MFA.

Quy trình được thiết kế như sau:

1. Người dùng gửi thông tin đăng nhập qua HTTPS; server xác minh mật khẩu và yêu cầu MFA theo policy.
2. Sau khi xác thực hoàn tất, server tạo session ID mới bằng CSPRNG với ít nhất 128 bit entropy.
3. Server lưu session record trong shared store với user ID, trạng thái MFA, thời điểm tạo, idle expiry và absolute expiry.
4. Server phát hành cookie host-only `__Host-session` với `Secure`, `HttpOnly`, `SameSite=Lax` và `Path=/`.
5. Mỗi request được kiểm tra session record, trạng thái tài khoản và quyền hiện hành.
6. Khi người dùng thay đổi mật khẩu hoặc membership, các phiên liên quan được rotate hoặc revoke theo policy.
7. Khi logout, server vô hiệu hóa session record rồi gửi cookie hết hạn với cùng tên và phạm vi phù hợp.

Trong review, nhóm dùng hai tài khoản thử nghiệm. Họ xác minh session ID thay đổi sau đăng nhập, giá trị cũ bị từ chối, cookie không được gửi qua HTTP, cookie không thể đọc bằng JavaScript thông thường và timeout được thực thi ở server. Nhóm cũng xác minh revoke-all trên nhiều instance và bảo đảm access log không chứa cookie.

Nếu một người dùng đăng nhập từ hai thiết bị, hệ thống tạo hai session record riêng. Người dùng có thể xem và kết thúc từng phiên; quản trị viên có thể thu hồi tất cả phiên khi tài khoản có dấu hiệu bị xâm nhập. Các hành động này được audit mà không ghi giá trị session ID nguyên dạng.

## 16. Những hiểu lầm thường gặp

- **“Session ID dài là đủ an toàn.”** Cần entropy thực sự từ CSPRNG; độ dài chuỗi không chứng minh tính khó đoán.
- **“Base64 làm session ID bí mật.”** Base64 chỉ mã hóa cách biểu diễn, không cung cấp bí mật hoặc tính toàn vẹn.
- **“Xóa cookie là logout.”** Server phải vô hiệu hóa session record để credential cũ không còn dùng được.
- **“HttpOnly ngăn mọi rủi ro XSS.”** Nó ngăn JavaScript đọc cookie trực tiếp, nhưng script độc hại vẫn có thể gửi request trong ngữ cảnh người dùng.
- **“SameSite thay thế CSRF token trong mọi trường hợp.”** Cần đánh giá cách trình duyệt gửi cookie và threat model của ứng dụng.
- **“Cookie hết hạn thì phiên hết hạn.”** Server phải tự kiểm tra idle và absolute timeout.
- **“Giữ session ID sau login không sao vì người dùng đã xác thực.”** Cần rotate để giảm session fixation.
- **“Ràng buộc IP ngăn được session theft.”** IP có thể thay đổi hoặc dùng chung; đây chỉ là một tín hiệu ngữ cảnh.
- **“Sticky session giải quyết session management.”** Nó không thay thế session store dùng chung, thu hồi tập trung hoặc xử lý failover.
- **“JWT luôn tốt hơn session ID.”** Hai mô hình có đặc tính và chi phí thu hồi khác nhau; lựa chọn cần dựa trên kiến trúc và yêu cầu.

## 17. Checklist session identifier review

- [ ] Session ID được tạo bằng CSPRNG và có entropy đủ mạnh chưa?
- [ ] Định danh opaque, không chứa user ID, role, tenant hoặc dữ liệu có thể suy ra chưa?
- [ ] Session ID có bị đưa vào URL, log, analytics hoặc error report không?
- [ ] Cookie có `Secure`, `HttpOnly`, `SameSite` và scope Domain/Path phù hợp không?
- [ ] HTTPS được áp dụng cho toàn bộ luồng và HSTS được xem xét chưa?
- [ ] Session ID được rotate sau login, MFA và thay đổi quyền nhạy cảm chưa?
- [ ] Session ID cũ bị vô hiệu hóa sau rotation chưa?
- [ ] Có idle timeout, absolute timeout và reauthentication theo rủi ro không?
- [ ] Logout, password reset, account disable và revoke-all có vô hiệu hóa phiên phía server không?
- [ ] Session store được giới hạn quyền, bảo vệ backup và giám sát chưa?
- [ ] Các instance/replica có nhận biết việc thu hồi phiên kịp thời không?
- [ ] CSRF và XSS được xử lý như các rủi ro liên quan đến cookie session chưa?
- [ ] Chính sách phiên đồng thời và quản lý thiết bị có rõ ràng không?
- [ ] Log và cảnh báo có hỗ trợ điều tra mà không ghi credential nguyên dạng không?
- [ ] Kiểm thử đã dùng tài khoản và môi trường thử nghiệm trong phạm vi được phê duyệt chưa?

## Kết luận

Session identifier liên kết các request với trạng thái đăng nhập và quyền của một phiên, vì vậy cần được bảo vệ như một bearer credential. Khi tạo định danh opaque bằng CSPRNG, dùng cookie an toàn, rotate sau thay đổi mức tin cậy, áp dụng timeout và thu hồi phía server, bảo vệ session store và giám sát hành vi bất thường, đội ngũ có thể giảm nguy cơ session fixation, theft và replay, đồng thời duy trì khả năng quản lý phiên nhất quán trên toàn bộ ứng dụng.
