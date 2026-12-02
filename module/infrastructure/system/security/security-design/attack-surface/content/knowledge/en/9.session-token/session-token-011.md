# Lưu trữ token (Token storage)

Token là dữ liệu mang quyền truy cập hoặc thông tin xác thực giữa người dùng, ứng dụng và dịch vụ. Khi token bị đánh cắp, tác nhân có thể sử dụng nó như chính chủ thể hợp lệ cho đến khi token hết hạn, bị thu hồi hoặc bị hệ thống từ chối. Vì vậy, cách lưu trữ token ảnh hưởng trực tiếp tới bề mặt tấn công của ứng dụng, kể cả khi quy trình đăng nhập và xác minh chữ ký đã được thiết kế đúng.

Token không phải lúc nào cũng có cùng mục đích hoặc mức độ nhạy cảm. Access token thường được gửi tới resource server để truy cập API; refresh token có thể cấp access token mới và thường có thời gian sống dài hơn; ID token mang thông tin xác thực người dùng cho client trong OpenID Connect; session identifier liên kết client với phiên được quản lý phía server. Mỗi loại cần được lưu, truyền, xoay vòng và thu hồi theo đúng vai trò.

Không có một vị trí lưu trữ phù hợp cho mọi ứng dụng. Trình duyệt, ứng dụng di động, backend, workload và hệ thống tích hợp có mô hình đe dọa khác nhau. Bài học này trình bày cách phân loại token, chọn nơi lưu phù hợp, bảo vệ token trong suốt vòng đời, giảm nguy cơ đánh cắp và sử dụng lại, đồng thời kiểm thử và giám sát việc lưu trữ token trong phạm vi được phép.

## 1. Token storage trong bề mặt tấn công

Token storage là cách một ứng dụng giữ token sau khi nhận được, trong thời gian token cần thiết cho request hoặc cho tới khi hết hạn hay bị thu hồi. Token có thể xuất hiện trong:

- Bộ nhớ của tiến trình hoặc tab trình duyệt.
- Cookie của trình duyệt.
- Local storage hoặc session storage.
- Keychain hoặc keystore của thiết bị di động.
- Secret manager, vault hoặc KMS.
- Cơ sở dữ liệu phiên hoặc kho token phía server.
- Cache phân tán.
- File cấu hình, biến môi trường hoặc mounted secret.
- Log, trace, crash report, backup và artifact nếu ứng dụng xử lý sai.

Rủi ro không chỉ nằm ở nơi lưu. Token còn có thể bị lộ khi truyền qua URL, redirect, header, telemetry, clipboard, crash dump, browser extension hoặc hệ thống hỗ trợ. Một token được mã hóa trong database vẫn có thể bị lộ khi ứng dụng giải mã và ghi nó vào log.

Cần đánh giá toàn bộ vòng đời:

1. Token được phát hành bởi issuer nào?
2. Client hoặc workload nhận token qua kênh nào?
3. Token được lưu ở đâu và trong bao lâu?
4. Thành phần nào có thể đọc hoặc sử dụng token?
5. Token được gửi tới resource server nào?
6. Token có thể được refresh, sao chép hoặc dùng lại không?
7. Cách thu hồi token và các phiên liên quan là gì?
8. Bằng chứng nào cho thấy token không xuất hiện ở nơi không được phép?

## 2. Phân biệt các loại token

Trước khi chọn nơi lưu, xác định token đang bảo vệ điều gì và ai là đối tượng sử dụng.

| Loại | Mục đích | Rủi ro khi bị lộ |
|---|---|---|
| Access token | Truy cập API hoặc resource server | Bị sử dụng như bearer credential trong scope và thời hạn còn hiệu lực |
| Refresh token | Xin access token mới | Duy trì hoặc mở rộng thời gian truy cập |
| ID token | Truyền thông tin xác thực người dùng tới client trong OIDC | Giả mạo kết quả xác thực nếu client xử lý sai |
| Session ID | Tham chiếu phiên phía server | Chiếm phiên người dùng |
| API token / API key | Xác thực client hoặc tích hợp | Gọi API theo quyền được cấp |
| CSRF token | Chứng minh request có ngữ cảnh hợp lệ trong cơ chế chống CSRF | Bỏ qua kiểm soát CSRF nếu bị lộ hoặc xử lý sai |
| Password reset token | Cho phép hoàn tất quy trình đặt lại mật khẩu | Chiếm tài khoản nếu token còn hiệu lực |
| Device token | Nhận diện hoặc liên kết thiết bị | Mạo danh thiết bị hoặc duy trì trạng thái tin cậy |

Access token và refresh token thường có giá trị bảo mật cao. ID token không nên được dùng thay access token để gọi API. CSRF token có mục đích riêng và không thay thế session authentication. Session ID thường là bearer secret dù không được gọi là access token.

Không suy luận quyền chỉ từ tên token. Cần kiểm tra issuer, audience, scope, subject, thời hạn, cơ chế xác minh và cách resource server sử dụng nó.

## 3. Bearer token và hệ quả của việc lưu trữ

Bearer token cho phép người sở hữu token sử dụng nó mà không cần chứng minh thêm một yếu tố sở hữu khác. Nếu token bị sao chép, tác nhân có thể gửi request tương tự client hợp lệ trong giới hạn token.

Do đó:

- Không coi token là dữ liệu cấu hình thông thường.
- Không chia sẻ token giữa người dùng hoặc workload nếu không có thiết kế delegation rõ ràng.
- Không đưa token vào URL, query string hoặc fragment dùng để điều hướng.
- Không lưu token trong tài liệu, ticket, chat hoặc source code.
- Giới hạn audience và scope theo resource server và nhiệm vụ.
- Dùng thời hạn phù hợp và refresh token rotation khi nền tảng hỗ trợ.
- Theo dõi việc sử dụng từ thiết bị, workload hoặc nguồn không dự kiến.
- Thu hồi token khi phát hiện lộ lọt hoặc thay đổi quyền quan trọng.

Với token ràng buộc người gửi (sender-constrained token), chẳng hạn cơ chế dựa trên chứng chỉ hoặc khóa thiết bị, việc đánh cắp riêng token có thể chưa đủ để sử dụng. Tuy nhiên, private key hoặc thiết bị có thể bị xâm nhập; cần bảo vệ cả token lẫn khóa liên kết.

## 4. Chọn nơi lưu theo loại client

Mô hình client quyết định những thành phần nào có thể truy cập token và mức độ kiểm soát có thể áp dụng.

| Môi trường | Phương án thường phù hợp | Điểm cần chú ý |
|---|---|---|
| Web truyền thống | Session phía server, session ID trong cookie bảo mật | CSRF, cookie scope, session rotation |
| SPA trong trình duyệt | BFF hoặc token ngắn hạn trong bộ nhớ khi cần | XSS, refresh flow, nhiều tab |
| Ứng dụng di động | Secure storage do hệ điều hành cung cấp | Backup, device compromise, root/jailbreak |
| Desktop app | OS credential store hoặc cơ chế bảo vệ tương đương | User profile, process memory, local malware |
| Backend service | Secret manager, vault hoặc workload identity | Least privilege, secret injection, rotation |
| Container / Kubernetes | Workload identity hoặc secret volume được bảo vệ | RBAC, token projection, node và pod boundary |
| CI/CD | Federation và token ngắn hạn | Trust policy, runner isolation |
| Server-side integration | Secret manager hoặc encrypted credential store | Owner, audit, revocation |

Một quyết định lưu trữ cần dựa trên khả năng của nền tảng, loại token, thời hạn, mức đặc quyền, yêu cầu offline và tác động khi thiết bị hoặc workload bị xâm nhập. Tránh chọn vị trí chỉ vì API lưu trữ tiện sử dụng.

## 5. Token trong trình duyệt

Trình duyệt là môi trường có nhiều mã JavaScript cùng hoạt động. Script từ ứng dụng, thư viện bên thứ ba hoặc nội dung bị chèn qua XSS có thể chạy trong origin của ứng dụng. Vì vậy, token mà JavaScript đọc được có nguy cơ bị lấy cắp khi có lỗi XSS hoặc dependency bị xâm nhập.

### 5.1. Local storage

Local storage tồn tại qua lần đóng và mở tab hoặc trình duyệt cho tới khi bị xóa. JavaScript cùng origin có thể đọc giá trị trong đó.

Rủi ro:

- XSS có thể đọc và gửi token ra ngoài.
- Token tồn tại lâu nếu ứng dụng không xóa đúng lúc.
- Người dùng hoặc công cụ trên máy có thể truy cập dữ liệu profile trình duyệt.
- Nhiều tab cùng origin có thể đọc cùng dữ liệu.
- Extension hoặc phần mềm độc hại trên thiết bị có thể làm tăng nguy cơ lộ.

Không nên lưu refresh token hoặc token có quyền cao, thời hạn dài trong local storage nếu có phương án an toàn hơn. Mã hóa token bằng khóa mà JavaScript cùng origin có thể truy cập không giải quyết được XSS: mã độc chạy trong cùng ngữ cảnh thường có thể gọi chức năng giải mã hoặc sử dụng token.

### 5.2. Session storage

Session storage thường gắn với một tab và được giữ trong phạm vi phiên tab. Nó có thể giảm chia sẻ giữa các tab nhưng vẫn được JavaScript cùng origin đọc. XSS vẫn có thể lấy token trong thời gian tab hoạt động.

Session storage không phải kho bí mật. Không dùng nó như biện pháp chống XSS hoặc thay thế kiểm soát quyền.

### 5.3. Bộ nhớ JavaScript

Giữ access token trong bộ nhớ của ứng dụng giúp tránh lưu token lâu dài vào storage bền vững. Khi tab hoặc tiến trình kết thúc, dữ liệu thường bị loại khỏi bộ nhớ của ứng dụng.

Giới hạn:

- XSS đang chạy có thể đọc biến hoặc sử dụng token để gọi API.
- Token có thể xuất hiện trong state dump, error report hoặc công cụ debug.
- Nhiều tab có thể cần cơ chế đồng bộ phiên.
- Reload trang có thể yêu cầu khởi tạo phiên lại hoặc gọi BFF.

Bộ nhớ giảm thời gian tồn tại bền vững của token, nhưng không loại bỏ nguy cơ token bị sử dụng trong một phiên đã bị xâm nhập.

### 5.4. Cookie HttpOnly

Cookie có thuộc tính HttpOnly không cho JavaScript thông thường đọc trực tiếp giá trị cookie. Kết hợp Secure và SameSite phù hợp có thể giảm một số nguy cơ đánh cắp và gửi request chéo site.

Thuộc tính quan trọng:

- **Secure:** chỉ gửi cookie qua kết nối bảo mật theo quy tắc trình duyệt.
- **HttpOnly:** ngăn JavaScript truy cập cookie qua API thông thường.
- **SameSite:** giới hạn một số ngữ cảnh gửi cookie cross-site.
- **Domain:** xác định host hoặc phạm vi host nhận cookie.
- **Path:** giới hạn đường dẫn request gửi cookie.
- **Max-Age / Expires:** xác định thời gian tồn tại phía client.

Ưu tiên cookie host-only nếu không cần chia sẻ giữa subdomain. Chọn Path hẹp khi phù hợp và tránh Domain rộng làm tăng phạm vi nhận cookie.

HttpOnly không ngăn XSS thực hiện request dưới phiên của người dùng. Nếu mã độc chạy trong origin, nó vẫn có thể gửi request và đọc response mà người dùng được phép truy cập. Do đó, vẫn cần chống XSS, kiểm tra quyền phía server và giới hạn tác động của session.

### 5.5. Cookie và CSRF

Cookie được trình duyệt tự động gửi theo điều kiện domain, path, SameSite và secure context. Điều này tạo rủi ro CSRF nếu website khác có thể khiến trình duyệt gửi request thay người dùng.

Kiểm soát phù hợp có thể gồm:

- SameSite=Lax hoặc Strict theo luồng nghiệp vụ; dùng None; Secure chỉ khi thực sự cần cross-site.
- CSRF token được xác minh server-side cho thao tác thay đổi trạng thái.
- Kiểm tra Origin hoặc Referer theo allowlist trong các ngữ cảnh phù hợp.
- Không dùng GET cho thao tác thay đổi trạng thái.
- Yêu cầu xác nhận bổ sung cho thao tác nhạy cảm.
- Cấu hình CORS chính xác và không phản chiếu origin tùy ý cùng credential.

SameSite là lớp phòng vệ hữu ích nhưng không thay thế thiết kế CSRF đầy đủ, nhất là khi ứng dụng có subdomain, tích hợp cross-site hoặc trình duyệt cũ.

## 6. Backend for Frontend (BFF)

BFF là mô hình trong đó trình duyệt giao tiếp với backend dành riêng cho frontend; BFF giữ token truy cập dịch vụ phía server và trình duyệt chỉ giữ session cookie. BFF thay mặt client gọi API downstream.

Luồng khái quát:

~~~mermaid
flowchart LR
    B[Browser] -->|Session cookie| F[BFF]
    F -->|Server-side access token| API[Resource API]
    API --> F
    F -->|Response đã lọc| B
    F --> S[Session store]
    F --> V[Secret manager / token service]
~~~

Lợi ích:

- Refresh token không cần được đưa vào JavaScript của trình duyệt.
- Token downstream có thể được giữ ở phía server.
- BFF có thể giới hạn API và dữ liệu mà frontend được truy cập.
- Có một điểm kiểm soát session, logging và thu hồi.

Rủi ro và yêu cầu:

- BFF trở thành thành phần có quyền truy cập token và cần được bảo vệ.
- Session cookie vẫn cần Secure, HttpOnly, SameSite và CSRF protection.
- BFF phải kiểm tra authorization cho từng người dùng và tài nguyên.
- Không biến BFF thành proxy tùy ý cho mọi URL hoặc mọi API.
- Phân tách session theo user, tenant và client.
- Bảo vệ session store, backup và cache.
- Xoay vòng token server-side và xử lý logout/revocation.
- Giới hạn dữ liệu response để tránh BFF trả quá nhiều thông tin.

BFF hữu ích khi ứng dụng cần giảm việc token xuất hiện trong browser JavaScript. Nó không tự động giải quyết XSS, authorization hoặc lỗi logic nghiệp vụ.

## 7. OAuth 2.0 và OpenID Connect trong ứng dụng trình duyệt

Với ứng dụng web công khai, nên sử dụng Authorization Code Flow với PKCE theo hướng dẫn hiện hành của OAuth và OpenID Connect. Không nhúng client secret vào JavaScript hoặc binary có thể phân phối cho người dùng.

Các nguyên tắc:

- Dùng PKCE để ràng buộc authorization code với client khởi tạo.
- Kiểm tra state để liên kết response với yêu cầu đăng nhập ban đầu.
- Dùng nonce trong các luồng OIDC phù hợp để chống phát lại ID token.
- Kiểm tra issuer, audience, signature và thời hạn của token.
- Dùng redirect URI đã đăng ký chính xác.
- Không đưa access token hoặc refresh token vào URL.
- Không dùng ID token làm access token cho API.
- Lưu token theo mô hình phù hợp: BFF/session hoặc bộ nhớ ngắn hạn.
- Hạn chế scope và audience.
- Xử lý lỗi, timeout, logout và refresh rõ ràng.

PKCE bảo vệ quá trình trao đổi authorization code; nó không phải cơ chế lưu trữ token. Client vẫn cần bảo vệ token sau khi nhận được.

## 8. Ứng dụng di động và desktop

Ứng dụng native có thể sử dụng kho credential do hệ điều hành quản lý, thay vì lưu token trong file cấu hình hoặc database ứng dụng không được bảo vệ.

### 8.1. iOS và macOS Keychain

Keychain cung cấp cơ chế lưu credential được hệ điều hành quản lý. Khi sử dụng, cần chọn accessibility class và chính sách đồng bộ phù hợp với mức nhạy cảm. Không mặc định mọi item đều được bảo vệ giống nhau.

Cần xem xét:

- Token có được backup hoặc đồng bộ qua thiết bị khác không?
- Item có được truy cập khi thiết bị khóa không?
- Ứng dụng khác có thể truy cập item theo access group không?
- Chính sách có phụ thuộc passcode hoặc trạng thái thiết bị không?
- Token có cần gắn với thiết bị hoặc yêu cầu xác thực người dùng không?

### 8.2. Android Keystore

Android Keystore hỗ trợ quản lý khóa và thực hiện một số thao tác mật mã trong môi trường được bảo vệ. Ứng dụng có thể mã hóa token bằng khóa được quản lý bởi Keystore rồi lưu ciphertext trong vùng lưu trữ phù hợp.

Cần xem xét:

- Khóa có được hỗ trợ phần cứng hay không.
- Khóa có yêu cầu xác thực người dùng không.
- Hành vi khi người dùng thay đổi khóa màn hình hoặc xóa dữ liệu ứng dụng.
- Backup có mang theo ciphertext nhưng không có khóa tương ứng hay không.
- Thiết bị root hoặc tiến trình ứng dụng bị xâm nhập có thể sử dụng token ra sao.

### 8.3. Desktop app

Dùng credential store của hệ điều hành hoặc cơ chế bảo vệ tương đương. Hạn chế token trong file người dùng, registry, command-line argument, clipboard và log. Nếu ứng dụng cần lưu token lâu dài, thiết kế quy trình xóa khi logout, đổi tài khoản, thu hồi hoặc gỡ ứng dụng.

Kho lưu trữ của hệ điều hành làm giảm rủi ro đọc trực tiếp dữ liệu, nhưng không bảo vệ hoàn toàn khi thiết bị hoặc tiến trình đang chạy bị kiểm soát.

## 9. Token phía server và workload

Backend và workload thường có thể truy cập secret manager, workload identity hoặc kho credential được bảo vệ. Ưu tiên cấp token ngắn hạn thay vì lưu access key dài hạn.

Các nguyên tắc:

- Mỗi workload có identity riêng.
- Token chỉ có audience và scope cần thiết.
- Dùng managed identity hoặc federation khi nền tảng hỗ trợ.
- Chỉ lấy token khi cần và giữ trong bộ nhớ trong thời gian tối thiểu.
- Không ghi token vào log, trace, exception hoặc metric label.
- Không truyền token tới downstream service không cần nó.
- Không lưu token trong image, repository hoặc artifact.
- Giới hạn quyền của process, container và node có thể đọc secret.
- Xác định cách thu hồi token khi workload bị xâm nhập.

### 9.1. Biến môi trường và file

Biến môi trường thuận tiện cho cấu hình nhưng có thể xuất hiện trong process dump, debug output, crash report hoặc công cụ quản trị. File secret có thể bị đọc bởi user hoặc process có quyền filesystem rộng.

Nếu dùng:

- Hạn chế quyền file và user chạy process.
- Tránh hiển thị environment trong log hoặc diagnostics.
- Không đóng gói secret vào image layer.
- Dùng secret volume hoặc cơ chế injection của nền tảng.
- Không để file tạm chứa token tồn tại lâu hơn cần thiết.
- Bảo vệ backup và snapshot.
- Ưu tiên workload identity nếu có thể loại bỏ secret tĩnh.

### 9.2. Kubernetes

Kubernetes Secret là đối tượng quản lý dữ liệu nhạy cảm, nhưng việc lưu dưới dạng Secret không tự động đảm bảo bí mật. Base64 chỉ là encoding. Cần cấu hình encryption at rest cho dữ liệu trong etcd, giới hạn RBAC, bảo vệ backup, node và quyền đọc Secret.

Với token service account:

- Không tự động mount token nếu workload không cần.
- Dùng projected token có thời hạn và audience phù hợp khi hỗ trợ.
- Gán ServiceAccount riêng cho workload.
- Hạn chế quyền đọc Secret và tạo Pod.
- Theo dõi việc thay đổi ServiceAccount, RoleBinding và token.
- Tránh lưu token vào image hoặc ConfigMap.

## 10. Lưu token trong database: hash hay mã hóa?

Cách lưu phụ thuộc việc hệ thống cần xác minh token hay cần lấy lại token để gọi dịch vụ khác.

### 10.1. Chỉ cần xác minh token

Nếu server phát hành token ngẫu nhiên và chỉ cần so sánh khi token được trình lên, có thể lưu hash của token thay vì giá trị gốc. Khi nhận token, server tính hash theo thiết kế và so sánh với bản ghi.

Cần dùng token có entropy đủ cao và hash phù hợp cho dữ liệu token ngẫu nhiên. Không dùng cách này cho mật khẩu người dùng theo cùng giả định; mật khẩu có yêu cầu hash chậm chuyên dụng như Argon2id, scrypt hoặc bcrypt.

### 10.2. Cần sử dụng lại credential

Nếu backend phải lấy token hoặc client secret để gọi API bên ngoài, hệ thống cần khôi phục giá trị gốc. Khi đó, lưu ciphertext bằng cơ chế mã hóa có quản lý khóa:

- Dùng KMS hoặc envelope encryption.
- Tách quyền đọc dữ liệu khỏi quyền sử dụng khóa khi phù hợp.
- Giới hạn service và operator có thể giải mã.
- Ghi audit cho thao tác decrypt hoặc retrieve.
- Xoay vòng khóa mã hóa theo chính sách.
- Không ghi plaintext vào log hoặc error output.
- Bảo vệ backup, replica và môi trường khôi phục.

Không tự thiết kế thuật toán mã hóa hoặc lưu khóa cạnh ciphertext trong cùng nơi với quyền truy cập tương đương. Dùng thư viện và dịch vụ mật mã được duy trì, với nonce và chế độ xác thực phù hợp.

## 11. Bảo vệ refresh token

Refresh token thường có giá trị cao vì có thể cấp access token mới sau khi access token cũ hết hạn. Việc lưu và sử dụng refresh token cần được kiểm soát chặt.

Các biện pháp:

- Lưu ở server-side hoặc secure storage phù hợp với client.
- Giới hạn refresh token theo client, user, device hoặc session khi có thể.
- Dùng refresh token rotation nếu issuer hỗ trợ.
- Phát hiện reuse của refresh token cũ.
- Thu hồi token family khi phát hiện reuse hoặc compromise theo chính sách.
- Hạn chế thời hạn tuyệt đối và thời gian không hoạt động.
- Ràng buộc audience và scope của access token được cấp mới.
- Ghi nhận thời điểm phát hành, refresh, rotation và revocation.
- Không cho phép refresh token xuất hiện trong URL hoặc log.

### 11.1. Rotation và reuse detection

Một mô hình rotation phổ biến là mỗi lần refresh hợp lệ, issuer phát hành refresh token mới và vô hiệu hóa token cũ. Nếu token cũ được sử dụng lại, có thể có dấu hiệu bản sao bị đánh cắp.

Luồng minh họa:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Refresh token R1
    AS->>AS: Validate R1 and session
    AS->>AS: Revoke R1, issue R2
    AS-->>C: Access token A2 and refresh token R2
    C->>RS: API request with A2
    RS-->>C: API response
    Note over AS: Reuse of R1 can trigger token-family revocation
~~~

Cách xử lý reuse phụ thuộc issuer và chính sách. Một số hệ thống thu hồi toàn bộ token family hoặc session; một số có cơ chế phát hiện khác. Client cần xử lý race condition khi nhiều tab hoặc request đồng thời refresh cùng một token.

## 12. Access token, JWT và cache

Access token có thể là opaque token hoặc JWT. Cách lưu trữ không làm thay đổi yêu cầu bảo vệ token như bearer credential.

### 12.1. Opaque token

Opaque token không để client tự đọc claims. Resource server có thể gọi introspection hoặc dùng cơ chế tra cứu trạng thái. Token vẫn cần được bảo vệ vì người sở hữu có thể dùng nó để truy cập API.

### 12.2. JWT

JWT thường được ký và có thể chứa claims. Chữ ký giúp kiểm tra tính toàn vẹn và nguồn phát hành, nhưng không mã hóa payload nếu dùng dạng JWS thông thường. Không đặt secret hoặc dữ liệu nhạy cảm vào claims với giả định rằng JWT đã được mã hóa.

Không ghi toàn bộ JWT vào log. Không đưa JWT vào URL. Kiểm tra issuer, audience, expiry, not-before, algorithm và key theo cấu hình tin cậy. Thời hạn ngắn giảm thời gian sử dụng token bị lộ nhưng không thay thế cơ chế thu hồi phù hợp.

### 12.3. Cache token

Cache token giúp giảm số lần gọi issuer nhưng tạo thêm bản sao cần bảo vệ. Cần:

- Phân tách cache theo principal, client, tenant, audience và scope.
- Không dùng cùng một cache key cho token có quyền khác nhau.
- Giới hạn TTL không vượt quá thời hạn token.
- Xóa hoặc vô hiệu hóa cache khi logout, revocation hoặc đổi quyền.
- Bảo vệ Redis hoặc cache phân tán bằng xác thực, mã hóa truyền tải và network policy.
- Hạn chế quyền đọc cache.
- Không đưa token vào cache key, metric label hoặc log.
- Xác định hành vi khi cache không khả dụng.

Nếu cache dùng chung giữa các instance, cần xử lý race condition khi refresh và thu hồi. Một instance không được tiếp tục dùng token cũ chỉ vì cache chưa nhận được invalidation.

## 13. Token không được xuất hiện trong URL

Không truyền access token, refresh token, session ID hoặc reset token trong query string hay URL fragment như một phương thức thông thường.

URL có thể xuất hiện trong:

- Browser history.
- Referer header khi điều hướng.
- Proxy và CDN access log.
- Analytics và telemetry.
- Screenshot hoặc bản sao clipboard.
- Link được gửi qua email hoặc chat.
- Hệ thống hỗ trợ và báo cáo lỗi.

OAuth implicit flow từng sử dụng fragment để trả token cho một số client cũ; các ứng dụng mới nên sử dụng Authorization Code Flow với PKCE theo hướng dẫn hiện hành. Nếu hệ thống cũ có token trong URL, cần lập kế hoạch loại bỏ và thu hồi token đã có nguy cơ lộ.

## 14. XSS, CSRF và token theft

XSS và CSRF tác động tới token theo cách khác nhau.

- **XSS:** mã độc chạy trong origin có thể đọc token mà JavaScript truy cập được hoặc thực hiện request bằng phiên hiện tại.
- **CSRF:** website khác có thể khiến trình duyệt gửi cookie tự động trong một số ngữ cảnh, dù script của website đó không đọc được response.
- **Session fixation:** tác nhân cố định hoặc biết trước session identifier rồi lợi dụng người dùng đăng nhập.
- **Token replay:** token bị lấy cắp được gửi lại từ client khác.
- **Malicious extension / local malware:** phần mềm trên thiết bị có thể truy cập dữ liệu hoặc thao tác với phiên.
- **Dependency compromise:** script bên thứ ba bị xâm nhập có thể chạy trong ngữ cảnh ứng dụng.

Kiểm soát nên kết hợp:

- CSP và các biện pháp giảm XSS.
- Output encoding theo ngữ cảnh và tránh unsafe DOM APIs.
- Kiểm soát dependency và script bên thứ ba.
- HttpOnly cookie cho session khi phù hợp.
- CSRF token và kiểm tra Origin cho cookie-authenticated state changes.
- Session rotation sau đăng nhập và thay đổi đặc quyền.
- Access token scope hẹp và thời hạn phù hợp.
- Refresh token rotation và reuse detection.
- Giám sát đăng nhập và hành vi session bất thường.

Không có một thuộc tính cookie hay một vị trí storage nào tự giải quyết cả XSS lẫn CSRF.

## 15. Logout, revocation và thu hồi token

Logout phía client có thể chỉ xóa token khỏi bộ nhớ hoặc cookie. Nếu issuer và resource server vẫn chấp nhận token, bản sao bị đánh cắp có thể tiếp tục được dùng.

Cần phân biệt:

- **Client-side logout:** client xóa token hoặc session state cục bộ.
- **Session termination:** server kết thúc phiên tương ứng.
- **Token revocation:** issuer đánh dấu token hoặc grant không còn hợp lệ theo cơ chế hỗ trợ.
- **Refresh token revocation:** ngăn phát hành access token mới từ refresh token.
- **Access token invalidation:** resource server ngừng chấp nhận token, thông qua introspection, denylist, version hoặc cơ chế khác.
- **Credential rotation:** thay secret hoặc key được dùng để xác thực hoặc ký token.

JWT tự xác minh có thể tiếp tục hợp lệ đến khi hết hạn nếu resource server không kiểm tra trạng thái thu hồi. Các lựa chọn gồm thời hạn ngắn, introspection, denylist có TTL, token version hoặc cơ chế key rotation có kế hoạch. Mỗi lựa chọn có trade-off về hiệu năng, độ trễ và khả năng thu hồi.

Khi người dùng đổi mật khẩu, bị khóa, rời tổ chức hoặc bị nghi ngờ xâm nhập, xác định chính sách cho toàn bộ session và token liên quan. Không giả định xóa cookie tại một trình duyệt sẽ thu hồi các bản sao ở thiết bị khác.

## 16. Logging, telemetry và dữ liệu nhạy cảm

Token không nên xuất hiện trong log hoặc telemetry. Một lần ghi log vô tình có thể tạo thêm nhiều bản sao ở hệ thống lưu trữ, tìm kiếm, backup và nhà cung cấp quan sát.

Các vị trí cần kiểm tra:

- Web server access log.
- API gateway và reverse proxy.
- Application log và exception.
- APM trace và distributed tracing.
- Analytics event.
- Crash report và mobile diagnostics.
- Support bundle và debug dump.
- CI/CD output và test report.
- Cache, message queue và dead-letter queue.

Quy tắc:

- Không ghi Authorization, Cookie, refresh token hoặc session ID dạng đầy đủ.
- Che hoặc loại bỏ token trước khi log và trước khi gửi telemetry.
- Không đưa token vào URL hoặc tên metric.
- Nếu cần tương quan, dùng request ID hoặc fingerprint không thể dùng để xác thực.
- Giới hạn quyền truy cập và thời gian lưu log.
- Có quy trình xóa hoặc hạn chế dữ liệu khi phát hiện token bị ghi nhầm.
- Kiểm tra redaction ở mọi lớp, không chỉ trong ứng dụng.

Không dùng hash đơn giản của token làm nhãn log nếu nó có thể hỗ trợ dò đoán hoặc tương quan nhạy cảm không cần thiết. Ưu tiên correlation identifier riêng, không thể dùng thay token.

## 17. Backup, đồng bộ và lưu giữ

Token có thể được sao chép qua backup database, snapshot máy ảo, đồng bộ thiết bị hoặc backup profile người dùng. Bảo vệ bản chính nhưng bỏ quên bản sao vẫn để lại rủi ro.

Cần xác định:

- Token có được đưa vào backup không?
- Backup được mã hóa và ai có thể khôi phục?
- Token trên thiết bị có được đồng bộ qua cloud không?
- Khi xóa ứng dụng hoặc logout, bản sao còn tồn tại ở đâu?
- Snapshot cũ có chứa credential đã thu hồi không?
- Quy trình khôi phục có vô tình khôi phục session đã hết hiệu lực không?
- Chính sách lưu giữ có phù hợp với yêu cầu nghiệp vụ và pháp lý không?

Không phục hồi token cũ như một phiên còn hợp lệ nếu chính sách yêu cầu session mới sau restore. Với token nhạy cảm, cân nhắc không đưa vào backup hoặc mã hóa bằng khóa có vòng đời riêng. Khi khôi phục, xác minh token và session theo trạng thái hiện tại tại issuer.

## 18. Quản lý khóa mã hóa và quyền truy cập kho token

Nếu token được mã hóa trước khi lưu, khóa mã hóa trở thành tài sản cần bảo vệ độc lập.

Nguyên tắc:

- Dùng KMS hoặc HSM khi phù hợp.
- Tách quyền quản trị khóa khỏi quyền đọc dữ liệu.
- Dùng envelope encryption cho dữ liệu cần mã hóa ở quy mô lớn.
- Giới hạn workload nào được yêu cầu decrypt.
- Ghi audit cho thao tác encrypt/decrypt và thay đổi policy.
- Xoay vòng khóa theo chính sách và có phương án re-encryption.
- Bảo vệ backup của key metadata và quy trình khôi phục.
- Không đặt khóa và ciphertext trong cùng một vùng có cùng quyền truy cập.
- Kiểm tra quyền operator và break-glass.
- Không tự triển khai thuật toán mật mã.

Mã hóa at rest không ngăn một ứng dụng có quyền hợp lệ đọc token plaintext. Cần kiểm soát cả quyền truy cập ứng dụng, tiến trình, operator và hệ thống backup.

## 19. Kiểm thử token storage có phạm vi

Kiểm thử nên xác minh token chỉ xuất hiện ở nơi dự kiến và không bị lộ qua những đường phụ. Dùng tài khoản và token thử nghiệm trong môi trường được phép.

### 19.1. Ma trận kiểm thử

| Kiểm tra | Phương pháp | Kết quả mong đợi |
|---|---|---|
| Browser storage | Kiểm tra local/session storage, cookie và memory behavior | Token nhạy cảm không nằm trong storage không phù hợp |
| Cookie attributes | Xem Set-Cookie và cấu hình session | Secure, HttpOnly, SameSite và scope phù hợp |
| URL leakage | Kiểm tra redirect, history và request URL | Không có bearer token hoặc session secret trong URL |
| Log redaction | Kiểm tra log, trace và error report bằng token thử nghiệm | Giá trị token không xuất hiện |
| Refresh rotation | Thực hiện refresh theo luồng kiểm thử | Token cũ bị vô hiệu hóa theo chính sách |
| Reuse detection | Dùng token thử nghiệm đã rotate trong môi trường kiểm soát | Có phát hiện và xử lý theo thiết kế |
| Logout | Kết thúc session và thử lại theo chính sách | Phiên và token liên quan bị xử lý đúng |
| Expiry | Dùng token hết hạn | Resource server từ chối |
| Audience / scope | Dùng token thử nghiệm sai audience hoặc scope | API từ chối |
| Backup | Rà soát cấu hình và bản backup thử nghiệm | Token được bảo vệ hoặc loại trừ theo chính sách |
| Mobile storage | Kiểm tra secure storage và backup behavior | Token không nằm trong file hoặc log thông thường |
| Cache | Kiểm tra cache key, TTL và invalidation | Không chia sẻ token giữa principal hoặc tenant |

### 19.2. Giới hạn an toàn

- Không dùng token của người dùng hoặc khách hàng thật.
- Không gửi token tới endpoint ngoài phạm vi.
- Không xuất token plaintext vào báo cáo.
- Không thử replay token bị lộ trên production.
- Không tạo request làm thay đổi dữ liệu thật.
- Dùng token giả lập hoặc token thử nghiệm có scope nhỏ.
- Giới hạn số request và thời gian.
- Dừng khi phát hiện token hoặc dữ liệu không thuộc phạm vi.
- Ghi lại cấu hình, request ID và kết quả đã che dữ liệu.

## 20. Ứng phó khi token bị lộ

Khi token xuất hiện trong repository, log, URL, ticket, backup không được bảo vệ hoặc thiết bị bị xâm nhập, coi token là có khả năng bị sao chép.

Các bước xử lý:

1. Xác định loại token, issuer, subject, audience, scope và thời hạn bằng metadata.
2. Xác định nơi token bị lộ và các hệ thống có thể đã nhận bản sao.
3. Thu hồi token hoặc grant tại issuer nếu cơ chế hỗ trợ.
4. Kết thúc session, refresh token family hoặc device session liên quan.
5. Xoay credential hoặc signing key nếu nguyên nhân liên quan tới key bị lộ.
6. Kiểm tra log sử dụng từ thời điểm trước và sau khi phát hiện.
7. Xác định tài nguyên, dữ liệu và hành động có thể bị truy cập.
8. Xóa hoặc hạn chế bản sao lộ lọt theo quy trình lưu giữ bằng chứng.
9. Phát hành token mới theo scope tối thiểu và cập nhật consumer.
10. Xác minh token cũ không còn được chấp nhận theo thiết kế.
11. Khắc phục nguồn rò rỉ và bổ sung kiểm soát.
12. Cập nhật inventory, incident record và bài học sau sự cố.

Nếu token bị commit vào Git, xóa khỏi commit mới không thu hồi bản sao trong history, fork, cache hoặc clone. Thu hồi trước, sau đó xử lý lịch sử và các bản sao theo quy trình. Không dùng token bị lộ để thử xem nó còn hoạt động hay không.

## 21. Sai lầm thường gặp

**Lưu refresh token trong local storage.** XSS có thể đọc token và duy trì truy cập. Ưu tiên BFF hoặc secure storage phù hợp với client.

**Cho rằng HttpOnly ngăn mọi XSS.** HttpOnly ngăn JavaScript đọc cookie, nhưng XSS vẫn có thể gửi request bằng phiên hiện tại. Cần chống XSS và kiểm soát authorization.

**Mã hóa token bằng khóa có thể đọc từ cùng JavaScript.** Mã độc cùng origin có thể gọi chức năng giải mã hoặc sử dụng token. Cần chọn kiến trúc và ranh giới tin cậy phù hợp.

**Đưa token vào URL.** URL có thể đi vào history, Referer và log. Dùng header hoặc cookie theo thiết kế.

**Ghi Authorization hoặc Cookie vào log.** Log tạo thêm bản sao credential. Dùng allowlist và redaction ở mọi lớp.

**Dùng ID token gọi API.** ID token phục vụ xác thực client trong OIDC; API cần access token với audience và scope phù hợp.

**Cho rằng JWT đã được mã hóa.** JWS thường chỉ ký, payload có thể đọc được. Không đặt secret hoặc dữ liệu nhạy cảm vào claims.

**Logout chỉ xóa token phía client.** Bản sao token có thể vẫn hợp lệ. Xử lý session, refresh token và cơ chế thu hồi ở server.

**Không xử lý refresh token reuse.** Token cũ bị dùng lại có thể là dấu hiệu bị sao chép. Dùng rotation và phát hiện reuse nếu issuer hỗ trợ.

**Không bảo vệ backup và cache.** Token có thể tồn tại trong snapshot hoặc cache sau khi bản chính đã bị xóa. Quản lý mọi bản sao và invalidation.

**Coi secret store là đủ.** Quyền đọc vault quá rộng hoặc log plaintext vẫn làm lộ token. Kiểm soát cả quyền ứng dụng và đường quan sát.

**Không tách token theo audience và scope.** Token có thể được dùng ở API không cần thiết. Giới hạn resource server và quyền ngay từ lúc phát hành.

## 22. Checklist rà soát token storage

- [ ] Đã phân loại access token, refresh token, ID token và session ID.
- [ ] Đã xác định issuer, subject, audience, scope và thời hạn.
- [ ] Đã lập sơ đồ token từ lúc phát hành tới khi thu hồi.
- [ ] Browser không lưu token nhạy cảm lâu dài trong local storage nếu có phương án an toàn hơn.
- [ ] Cookie session có Secure, HttpOnly, SameSite và phạm vi phù hợp.
- [ ] Cookie-based state change có CSRF protection.
- [ ] Ứng dụng trình duyệt dùng luồng OAuth phù hợp và PKCE khi áp dụng.
- [ ] BFF hoặc backend giữ token downstream khi kiến trúc phù hợp.
- [ ] Mobile/desktop dùng secure storage của hệ điều hành.
- [ ] Backend ưu tiên workload identity hoặc token ngắn hạn.
- [ ] Secret không nằm trong source code, image, log hoặc artifact.
- [ ] Database chỉ lưu hash nếu chỉ cần xác minh; mã hóa có quản lý khóa nếu cần khôi phục.
- [ ] Refresh token có rotation, reuse detection và expiry policy khi hỗ trợ.
- [ ] JWT được kiểm tra issuer, audience, signature, expiry và thuật toán.
- [ ] Cache token được phân tách theo principal, tenant, audience và scope.
- [ ] Logout và revocation xử lý session, refresh token và access token theo chính sách.
- [ ] Backup, snapshot và đồng bộ thiết bị được đưa vào threat model.
- [ ] Log, trace, crash report và analytics đã được redaction.
- [ ] Có kiểm thử storage, URL leakage, logging, expiry, rotation và revocation.
- [ ] Có quy trình ứng phó khi token bị lộ và xác minh token cũ không còn hợp lệ.

## 23. Đầu ra cần có

Một hoạt động rà soát token storage nên tạo ra:

1. **Token inventory:** loại token, issuer, client, subject, audience, scope, expiry và trạng thái.
2. **Data flow:** token được phát hành, truyền, lưu, sử dụng, refresh và thu hồi ở đâu.
3. **Storage decision record:** lý do chọn cookie, memory, secure storage, BFF, vault hoặc database.
4. **Threat model:** XSS, CSRF, replay, device compromise, log leakage, backup và cache.
5. **Access matrix:** principal và workload nào có thể đọc, sử dụng, giải mã hoặc thu hồi token.
6. **Key management record:** KMS/HSM, quyền decrypt, rotation và backup.
7. **Session lifecycle:** login, renewal, rotation, logout, revocation và expiry.
8. **Test evidence:** storage inspection, cookie attributes, redaction, refresh reuse và revocation.
9. **Incident procedure:** containment, token revocation, key rotation, log review và recovery.
10. **Exception register:** token tĩnh, storage không đạt yêu cầu, client cũ và kế hoạch khắc phục.

Các đầu ra phải liên kết token với principal, client, resource server, nơi lưu và người chịu trách nhiệm. Khi một ứng dụng đổi kiến trúc, thêm client, thay issuer hoặc chuyển sang BFF, quyết định lưu trữ và cơ chế thu hồi cần được rà soát lại.

Token storage là một phần của thiết kế danh tính và phiên. Khi token được lưu đúng nơi, chỉ được đọc bởi thành phần cần thiết, giới hạn scope và thời hạn, không rò rỉ qua log hoặc URL, và có thể thu hồi khi sự cố xảy ra, tổ chức sẽ giảm khả năng chiếm phiên và hạn chế tác động của credential bị đánh cắp.

