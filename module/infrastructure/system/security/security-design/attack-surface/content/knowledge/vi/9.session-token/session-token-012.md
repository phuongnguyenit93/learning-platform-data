# Token leakage

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích token leakage và phân biệt token bị lộ với token hết hạn hoặc bị thu hồi.
- Nhận diện các loại token và thông tin xác thực có thể bị lộ trong ứng dụng, API, trình duyệt, mobile, cloud và pipeline.
- Đánh giá tác động dựa trên quyền, phạm vi, thời hạn, audience, tenant và khả năng phát lại token.
- Tìm dấu hiệu token xuất hiện trong log, URL, mã nguồn, kho lưu trữ, telemetry và hệ thống hỗ trợ.
- Thiết kế biện pháp bảo vệ token trong quá trình phát hành, lưu trữ, truyền tải, sử dụng và thu hồi.
- Xây dựng quy trình ứng phó khi token bị lộ, bao gồm xác minh, containment, revocation, rotation và kiểm tra hậu quả.
- Duy trì inventory và giám sát để giảm thời gian phát hiện và xử lý token leakage.

## 1. Token leakage là gì?

**Token leakage (rò rỉ token)** là tình huống token xác thực hoặc ủy quyền bị tiết lộ tới người, hệ thống hoặc thành phần không được phép sử dụng nó. Token có thể bị sao chép từ log, URL, mã nguồn, trình duyệt, thiết bị, telemetry, ticket hỗ trợ hoặc một dịch vụ trung gian.

Token thường đại diện cho quyền truy cập. Nếu token là bearer token, bất kỳ bên nào nắm giữ token và đáp ứng các điều kiện sử dụng có thể dùng nó cho tới khi token hết hạn, bị thu hồi hoặc bị ràng buộc bởi một cơ chế kiểm soát khác.

Token leakage không đồng nghĩa mọi tài khoản hoặc hệ thống đã bị xâm nhập. Mức độ ảnh hưởng phụ thuộc vào loại token, audience, scope, quyền, thời hạn, cách ràng buộc token với client và những hành động đã được thực hiện bằng token đó.

Ví dụ:

- Access token của người dùng xuất hiện trong application log.
- Refresh token bị ghi vào crash report trên thiết bị di động.
- Session cookie được đưa vào ảnh chụp màn hình hoặc ticket hỗ trợ.
- API key có quyền quản trị bị commit vào repository.
- Token truy cập cloud bị lưu trong file cấu hình hoặc artifact CI.
- URL chứa token dùng một lần bị chuyển tiếp qua email hoặc hệ thống analytics.
- Token của service account xuất hiện trong biến môi trường bị dump.

Token có thể là dữ liệu ngắn hạn nhưng có giá trị cao. Cần quản lý token như thông tin xác thực và bảo vệ xuyên suốt vòng đời của nó.

## 2. Các loại token cần phân biệt

| Loại | Mục đích | Rủi ro khi bị lộ |
|---|---|---|
| Access token | Cho phép gọi API hoặc truy cập tài nguyên | Bên giữ token có thể thực hiện hành động trong scope và thời hạn |
| Refresh token | Cấp access token mới mà không cần đăng nhập lại | Có thể kéo dài quyền truy cập sau khi access token cũ hết hạn |
| ID token | Truyền thông tin xác thực người dùng cho client trong OpenID Connect | Có thể làm lộ thông tin danh tính hoặc bị dùng sai nếu ứng dụng nhầm nó với access token |
| Session cookie | Liên kết trình duyệt với phiên đã xác thực | Có thể cho phép chiếm phiên nếu bị sao chép và không có ràng buộc bổ sung |
| API key | Định danh ứng dụng hoặc cấp quyền truy cập API | Phạm vi ảnh hưởng phụ thuộc quyền và cách quản lý key |
| Personal access token | Đại diện người dùng hoặc tài khoản trong công cụ phát triển | Có thể truy cập repository, package, issue hoặc tài nguyên theo scope |
| Service token | Cho phép service hoặc workload gọi hệ thống khác | Có thể tạo đường truy cập liên hệ thống |
| Cloud credential/token | Cho phép gọi cloud API hoặc control plane | Có thể ảnh hưởng tài nguyên, dữ liệu và cấu hình cloud |
| Password reset/recovery token | Cho phép thực hiện một bước khôi phục tài khoản | Có thể dẫn tới chiếm tài khoản nếu còn hiệu lực và chưa được dùng |
| Signed URL | Cấp quyền truy cập một tài nguyên trong thời gian hoặc điều kiện nhất định | Có thể cho phép tải lên, tải xuống hoặc thao tác trên tài nguyên |

Các loại token không thể thay thế cho nhau. ID token chủ yếu truyền kết quả xác thực tới client; access token được trình bày cho resource server để truy cập API. Không nên gửi ID token tới API chỉ vì nó cũng là JWT.

JWT là một định dạng token có thể được ký hoặc mã hóa theo cấu hình. JWT có chữ ký nhưng không mã hóa nội dung thì payload có thể được đọc bởi người có token. Chữ ký giúp kiểm tra tính toàn vẹn và nguồn phát hành; nó không làm cho token trở thành bí mật.

## 3. Bearer token và token có ràng buộc người gửi

### 3.1. Bearer token

Bearer token được sử dụng bởi bên đang nắm giữ token. Nếu token bị sao chép, bên khác có thể sử dụng nó mà không cần sở hữu thiết bị hoặc khóa ban đầu.

Đây là lý do bearer token phải được bảo vệ như mật khẩu có quyền truy cập. Không đưa token vào URL, log hoặc kênh trao đổi không được kiểm soát.

### 3.2. Sender-constrained token

Một số kiến trúc ràng buộc token với khóa hoặc danh tính của client, khiến việc chỉ sao chép token không đủ để sử dụng.

Ví dụ:

- **DPoP:** ràng buộc token với khóa công khai của client thông qua proof cho request.
- **Mutual TLS (mTLS):** ràng buộc việc sử dụng token với chứng thư client trong kết nối TLS.
- **Device-bound credential:** gắn credential với thiết bị hoặc vùng lưu trữ khóa được bảo vệ, tùy nền tảng.

Sender constraint có thể giảm tác động khi token bị sao chép, nhưng không loại bỏ nhu cầu bảo vệ khóa riêng, thiết bị và phiên. Nếu cả token lẫn khóa bị lộ, hoặc endpoint hợp lệ bị chiếm, rủi ro vẫn tồn tại.

## 4. Vì sao token bị lộ?

### 4.1. Ghi token vào log

Ứng dụng có thể ghi toàn bộ request header, query string, cookie hoặc response body để debug. Nếu log chứa Authorization header, session cookie hoặc refresh token, người có quyền đọc log có thể lấy được credential.

Log thường được sao chép sang SIEM, APM, hệ thống lưu trữ, data lake và nhà cung cấp giám sát. Một lần ghi log không an toàn có thể tạo nhiều bản sao.

### 4.2. Đưa token vào URL

Token trong query string có thể xuất hiện trong:

- Browser history và bookmark.
- Access log của reverse proxy hoặc web server.
- Analytics và công cụ theo dõi.
- Header Referer khi trình duyệt điều hướng sang trang khác, tùy chính sách.
- Ảnh chụp màn hình, email, chat hoặc ticket có chứa URL.

Ưu tiên truyền token trong header hoặc cơ chế phù hợp của giao thức. Nếu một luồng đặc biệt cần URL token, phải giới hạn thời hạn, quyền, phạm vi và khả năng sử dụng lại, đồng thời tránh ghi nhận URL đầy đủ.

### 4.3. Mã nguồn và kho lưu trữ

Token có thể được commit trong source code, file cấu hình, notebook, script, test fixture, sample request hoặc tài liệu nội bộ. Việc xóa token khỏi commit mới không xóa nó khỏi lịch sử Git, fork, cache hoặc artifact đã phát hành.

### 4.4. Trình duyệt và frontend

Token có thể bị lộ qua local storage, session storage, IndexedDB, JavaScript state, extension, source map hoặc lỗi XSS. Mã chạy trong origin có quyền truy cập dữ liệu phía client có thể lấy token được lưu trong vùng mà JavaScript đọc được.

Cookie HttpOnly giúp ngăn JavaScript đọc trực tiếp cookie, nhưng không tự loại bỏ nguy cơ XSS thực hiện hành động thay người dùng trong phiên.

### 4.5. Thiết bị di động và desktop

Token có thể xuất hiện trong log ứng dụng, crash dump, backup, clipboard, notification, deep link, file cache hoặc storage không được bảo vệ. Việc lưu token trong vùng bảo mật của hệ điều hành có thể giảm rủi ro nhưng cần triển khai đúng cách.

### 4.6. CI/CD và hệ thống build

Token có thể bị lộ qua:

- Console output của job.
- Debug trace hoặc shell history.
- Artifact và cache.
- Biến môi trường bị in ra.
- Test report hoặc dependency scanner output.
- Runner dùng chung hoặc runner bị xâm nhập.
- File cấu hình được đóng gói vào image.

Secret masking là một lớp bảo vệ hữu ích nhưng không bảo đảm mọi dạng encoding hoặc cách hiển thị đều được che.

### 4.7. Telemetry và hệ thống bên thứ ba

APM, analytics, error tracking, session replay và support tooling có thể thu thập URL, header, form field hoặc dữ liệu trình duyệt. Nếu chưa cấu hình masking, token có thể bị chuyển tới nhà cung cấp ngoài dự kiến.

### 4.8. Chia sẻ thủ công và thao tác hỗ trợ

Nhân viên có thể gửi token trong email, chat, ảnh chụp màn hình hoặc ticket để nhờ hỗ trợ. Token dùng để tái hiện lỗi có thể còn hiệu lực sau khi vấn đề được xử lý.

### 4.9. Proxy, gateway và hệ thống trung gian

Reverse proxy, API gateway, service mesh hoặc debug middleware có thể ghi hoặc chuyển tiếp header. Cần kiểm soát nơi token được đọc, lưu và chuyển tiếp, cũng như quyền truy cập của từng thành phần.

## 5. Tác động khi token bị lộ

Tác động cần được đánh giá theo quyền mà token đại diện và hệ thống có thể truy cập.

### 5.1. Chiếm phiên người dùng

Session cookie hoặc access token của người dùng có thể cho phép truy cập dữ liệu và chức năng trong phạm vi phiên. Nếu người dùng có quyền cao, tác động có thể lớn hơn nhiều so với tài khoản thông thường.

### 5.2. Truy cập dữ liệu

Token có scope đọc dữ liệu có thể làm lộ hồ sơ, tài liệu, đơn hàng, báo cáo hoặc dữ liệu cá nhân. Cần xác định loại dữ liệu, tenant, số lượng bản ghi và thời gian token có thể đã bị sử dụng.

### 5.3. Thay đổi hoặc xóa dữ liệu

Token có scope ghi, xóa hoặc quản trị có thể làm thay đổi trạng thái nghiệp vụ, cấu hình, tài khoản hoặc quyền truy cập. Không chỉ kiểm tra khả năng đọc dữ liệu.

### 5.4. Truy cập liên hệ thống

Token của service account hoặc workload có thể được dùng để gọi nhiều API khác. Một token ban đầu có vẻ chỉ dành cho một dịch vụ có thể mở đường tới database, message broker, cloud API hoặc hệ thống triển khai.

### 5.5. Duy trì quyền truy cập

Refresh token, API key dài hạn hoặc credential có thể tồn tại lâu hơn access token. Nếu chỉ thu hồi access token mà refresh token vẫn còn hiệu lực, kẻ nắm giữ có thể xin token mới.

### 5.6. Mở rộng phạm vi sự cố

Một token bị lộ trong log tập trung có thể được nhiều người hoặc hệ thống truy cập. Một token bị commit trong repository công khai có thể bị sao chép nhanh. Phạm vi sự cố cần tính tới tất cả bản sao, môi trường và client có thể đã nhận token.

## 6. Đánh giá mức độ nghiêm trọng của token leakage

Không nên đánh giá chỉ dựa trên tên token hoặc việc token còn hạn. Hãy xem xét các yếu tố sau:

| Yếu tố | Câu hỏi |
|---|---|
| Token type | Access, refresh, session, API key hay recovery token? |
| Identity | Token đại diện cho người dùng, service hay ứng dụng nào? |
| Privilege | Token có quyền đọc, ghi, quản trị hoặc cấp credential mới không? |
| Scope | Những API và hành động nào được phép? |
| Audience | Token được chấp nhận bởi resource server nào? |
| Tenant | Token chỉ giới hạn một tenant hay có quyền rộng hơn? |
| Expiration | Token hết hạn khi nào? |
| Revocation | Có thể thu hồi ngay hay phải chờ hết hạn? |
| Sender constraint | Token có bị ràng buộc với khóa hoặc thiết bị không? |
| Exposure channel | Token lộ ở repository công khai, log nội bộ hay ticket giới hạn? |
| Copies | Có bao nhiêu bản sao và ai có thể truy cập? |
| Observed use | Có dấu hiệu token đã được sử dụng ngoài dự kiến không? |

Refresh token có thể nguy hiểm hơn access token ngắn hạn vì nó giúp tạo credential mới. Tuy nhiên, một access token quản trị với thời hạn ngắn vẫn có thể gây tác động lớn nếu bị sử dụng ngay.

## 7. Phát hiện token leakage

### 7.1. Quét secret trong repository

Dùng công cụ secret scanning trong pull request, repository và lịch sử commit. Cần xử lý cả token mới và credential đã tồn tại trong lịch sử.

Khi phát hiện, không sao chép token vào ticket hoặc báo cáo. Chỉ lưu loại credential, vị trí, commit, thời điểm, owner và tham chiếu an toàn.

### 7.2. Rà soát log và telemetry

Kiểm tra cấu hình logging, APM, error tracking và session replay để tìm trường có nguy cơ chứa token. Có thể dùng quy tắc phát hiện theo tên header, cookie hoặc mẫu credential đã được tổ chức phê duyệt.

Tránh xuất toàn bộ log chứa token vào một nơi khác để điều tra. Dùng cơ chế truy vấn có masking, quyền tối thiểu và lưu bằng chứng an toàn.

### 7.3. Phát hiện hành vi sử dụng bất thường

Một số tín hiệu:

- Cùng token xuất hiện từ các nguồn hoặc thiết bị không phù hợp.
- Token được dùng ngoài giờ hoặc vùng hoạt động thông thường.
- API được gọi với scope hoặc endpoint khác với hành vi dự kiến.
- Tần suất request tăng đột biến.
- Token được sử dụng sau khi người dùng đã đăng xuất hoặc thay đổi mật khẩu, tùy cơ chế phiên.
- Refresh token được dùng từ client hoặc vị trí khác.
- Service token truy cập tài nguyên ngoài quan hệ phụ thuộc đã biết.

IP khác nhau không tự động chứng minh token bị đánh cắp. Người dùng có thể chuyển mạng, dùng VPN hoặc đi qua proxy. Cần kết hợp nhiều tín hiệu.

### 7.4. Phát hiện qua cloud và identity audit

Rà soát sự kiện cấp token, consent, tạo API key, thay đổi scope, đăng ký ứng dụng, tạo service principal và thay đổi quyền. Sự kiện cấp credential bất thường có thể là dấu hiệu của việc duy trì truy cập.

### 7.5. Theo dõi token xuất hiện trong URL

Kiểm tra access log và telemetry để phát hiện query parameter có tên hoặc mẫu giống token. Khi phát hiện, che giá trị trong kết quả và xác định những thành phần đã thu thập URL đó.

## 8. Bảo vệ token trong quá trình truyền tải

### 8.1. Sử dụng TLS

Truyền token qua HTTPS với cấu hình TLS phù hợp. Tránh gửi token qua HTTP không mã hóa hoặc qua redirect tới origin không đáng tin cậy.

### 8.2. Không đặt bearer token trong URL

Với API, ưu tiên gửi access token trong Authorization header theo giao thức. Với cookie-based session, sử dụng cookie được cấu hình phù hợp và các biện pháp chống CSRF.

Nếu một luồng đặc biệt yêu cầu token trong URL, cần đánh giá riêng vì URL thường bị lưu và chia sẻ qua nhiều thành phần.

### 8.3. Kiểm soát redirect

Không chuyển token hoặc header Authorization tới host khác một cách tự động. Client và proxy cần xử lý redirect theo chính sách, đặc biệt khi đổi origin hoặc scheme.

### 8.4. Ràng buộc token với client khi phù hợp

Với hệ thống có yêu cầu bảo đảm cao, cân nhắc sender-constrained token như DPoP hoặc mTLS. Quản lý khóa và chứng thư tương ứng là một phần của kiểm soát này.

## 9. Bảo vệ token khi lưu trữ

### 9.1. Phía server

- Lưu token và secret trong secret manager hoặc kho credential phù hợp.
- Mã hóa khi lưu và giới hạn quyền đọc.
- Không hard-code token trong source code hoặc image.
- Không dùng chung một token dài hạn cho nhiều ứng dụng.
- Tách credential theo môi trường và workload.
- Theo dõi truy cập vào kho secret.
- Có quy trình rotation và revocation.

Nếu hệ thống cần lưu token để xác minh, chỉ lưu dạng băm khi thiết kế giao thức cho phép. Không áp dụng băm tùy tiện cho token cần gửi lại tới resource server.

### 9.2. Trình duyệt

Ưu tiên kiến trúc giảm thiểu việc JavaScript trực tiếp nắm giữ token dài hạn. Với cookie session, cân nhắc các thuộc tính Secure, HttpOnly và SameSite, đồng thời triển khai bảo vệ CSRF.

Local storage và session storage có thể đọc được bởi JavaScript trong cùng origin. Nếu ứng dụng lưu token tại đây, XSS hoặc script bên thứ ba có thể làm tăng nguy cơ lấy token.

Không có một lựa chọn storage phù hợp cho mọi kiến trúc. Cần đánh giá luồng OAuth/OIDC, mô hình frontend, backend-for-frontend, CSRF, XSS và khả năng thu hồi.

### 9.3. Mobile và desktop

Dùng kho lưu trữ credential được bảo vệ bởi hệ điều hành, chẳng hạn Keychain hoặc Keystore khi phù hợp. Tránh ghi token vào log, file cấu hình, clipboard hoặc notification. Kiểm tra backup, crash report và cơ chế debug.

### 9.4. CI/CD

Dùng secret manager hoặc cơ chế cấp credential ngắn hạn cho job. Hạn chế secret theo repository, environment và job. Không in biến môi trường hoặc token ra console. Giới hạn quyền runner và thời gian tồn tại của credential.

## 10. Bảo vệ access token

Access token nên có scope và audience tối thiểu cần thiết. Resource server phải kiểm tra token trước khi cho phép hành động.

Với JWT access token, các kiểm tra thường gồm:

- Chữ ký theo thuật toán và khóa được tin cậy.
- Issuer phù hợp.
- Audience đúng với API.
- Thời hạn và các claim thời gian.
- Scope hoặc quyền cần thiết.
- Tenant và subject phù hợp với tài nguyên.
- Các claim bổ sung theo profile đã thống nhất.

Không chấp nhận thuật toán hoặc khóa ký chỉ vì token tự khai báo. Không bỏ qua kiểm tra audience, issuer hoặc thời hạn.

Với opaque token, resource server có thể dùng introspection hoặc cơ chế kiểm tra trạng thái tương đương. Cần bảo vệ kênh introspection và quyền truy cập của resource server.

## 11. Bảo vệ refresh token

Refresh token thường có giá trị cao vì nó có thể cấp access token mới.

Các biện pháp quan trọng:

- Giới hạn client được phép sử dụng.
- Lưu trữ an toàn hơn access token.
- Dùng refresh token rotation khi nền tảng hỗ trợ.
- Phát hiện reuse của token đã bị thay thế.
- Thu hồi token family khi phát hiện reuse theo chính sách.
- Áp dụng thời hạn và idle timeout.
- Ràng buộc với client hoặc thiết bị khi phù hợp.
- Thu hồi khi người dùng đăng xuất, đổi mật khẩu hoặc có sự cố theo policy.

### 11.1. Refresh token rotation

Trong rotation, mỗi lần refresh thành công sẽ phát hành refresh token mới và làm token cũ mất hiệu lực. Nếu token cũ xuất hiện lại, đây có thể là dấu hiệu token đã bị sao chép.

Cần định nghĩa rõ cách xử lý race condition, retry và nhiều thiết bị để tránh khóa nhầm người dùng hợp lệ. Hệ thống nên ghi nhận token family hoặc grant theo cách không lưu giá trị token thô.

## 12. Bảo vệ session cookie

Session cookie thường là bearer credential gắn với phiên trình duyệt.

Các thuộc tính cần xem xét:

- **Secure:** chỉ gửi cookie qua HTTPS.
- **HttpOnly:** ngăn JavaScript đọc trực tiếp cookie.
- **SameSite:** kiểm soát việc gửi cookie trong ngữ cảnh cross-site.
- **Path/Domain:** giới hạn phạm vi gửi cookie phù hợp.
- Thời hạn hợp lý và cơ chế hết hạn phía server.
- Tạo lại session ID sau khi xác thực hoặc thay đổi quyền.
- Thu hồi session khi logout, khóa tài khoản hoặc có sự cố.

Cookie flags không thay thế authorization, bảo vệ CSRF, kiểm soát XSS hoặc thu hồi session phía server.

## 13. Ngăn token xuất hiện trong log, URL và telemetry

### 13.1. Redaction ở nhiều lớp

Cần che token trước khi dữ liệu được ghi vào log. Các lớp có thể gồm ứng dụng, framework, reverse proxy, API gateway, WAF, APM và hệ thống hỗ trợ.

Đừng chỉ che header Authorization nếu token còn có thể xuất hiện trong cookie, query string, request body hoặc exception message.

### 13.2. Allowlist trường log

Ưu tiên ghi các trường cần thiết như request ID, endpoint, client ID, kết quả xác thực, scope hoặc loại token. Không ghi toàn bộ header và body mặc định.

### 13.3. Masking trong telemetry

Cấu hình loại trừ hoặc che URL query, form field, cookie và header nhạy cảm. Với session replay, tránh ghi nội dung trang hoặc thao tác trên vùng chứa thông tin xác thực.

### 13.4. Kiểm tra bằng dữ liệu giả

Tạo token giả trong môi trường test để xác minh rằng log, APM, error report và ticket integration đã che giá trị. Không dùng token production thật để kiểm tra masking.

## 14. Phòng ngừa token leakage trong quy trình phát triển

### 14.1. Secret scanning

Bật quét secret trong commit, pull request, repository và artifact. Có quy trình xử lý false positive và credential thật được phát hiện.

### 14.2. Ngăn secret đi vào build artifact

Kiểm tra Docker image, package, frontend bundle, source map, mobile package và file cấu hình. Không đưa secret server-side vào ứng dụng frontend hoặc artifact công khai.

### 14.3. Giới hạn quyền pipeline

Mỗi job chỉ nên nhận credential cần cho nhiệm vụ. Dùng credential ngắn hạn khi có thể, tách runner không tin cậy và bảo vệ log.

### 14.4. Review thay đổi

Review các thay đổi liên quan tới OAuth scope, token lifetime, logging, redirect URI, cookie, storage, secret manager và quyền service account.

### 14.5. Hướng dẫn nhân viên

Không gửi token qua email, chat hoặc ticket. Khi cần hỗ trợ, cung cấp request ID, thời điểm, loại credential và thông tin đã che. Nếu token đã được chia sẻ, coi đó là một sự kiện cần đánh giá và thu hồi phù hợp.

## 15. Quy trình ứng phó khi token bị lộ

Khi phát hiện token leakage, cần phối hợp đội ứng phó sự cố, owner ứng dụng, identity team và owner của hệ thống nhận token.

### Bước 1: Ghi nhận và bảo toàn bằng chứng

Ghi loại token, vị trí phát hiện, thời điểm, owner, môi trường và nguồn. Che giá trị token trong ticket và báo cáo. Lưu bằng chứng qua kho được kiểm soát, không nhân bản token ra nhiều nơi.

### Bước 2: Xác định token và quyền

Tìm issuer, subject, client, audience, scope, tenant, expiration, refresh grant và quyền liên quan. Nếu token không thể giải mã hoặc không rõ nguồn, liên hệ owner/IdP để tra cứu theo ID hoặc fingerprint an toàn.

### Bước 3: Đánh giá mức độ phơi lộ

Xác định nơi token xuất hiện, ai có thể truy cập, thời gian tồn tại, số bản sao, khả năng token đã bị tải xuống và dấu hiệu sử dụng bất thường.

### Bước 4: Containment

Tùy loại credential và tác động, có thể:

- Thu hồi session hoặc grant liên quan.
- Thu hồi refresh token và token family.
- Vô hiệu hóa API key hoặc service credential.
- Tạm dừng client hoặc tích hợp bị ảnh hưởng.
- Giới hạn scope hoặc quyền.
- Chặn truy cập theo biện pháp được owner và incident commander phê duyệt.

Không xóa log hoặc bằng chứng trước khi đội ứng phó xác nhận đã bảo toàn dữ liệu cần thiết.

### Bước 5: Rotation

Cấp credential mới qua quy trình an toàn, cập nhật secret manager và workload phụ thuộc, sau đó vô hiệu hóa credential cũ. Kiểm tra mọi bản sao trong repository, pipeline, thiết bị và nhà cung cấp.

Không tự động xoay toàn bộ khóa ký hệ thống chỉ vì một access token bị lộ. Rotation khóa ký có phạm vi tác động lớn và chỉ cần thiết khi khóa ký hoặc cơ chế phát hành bị xâm phạm.

### Bước 6: Điều tra việc sử dụng

Rà soát log xác thực, API gateway, resource server, cloud audit và ứng dụng để xác định request được thực hiện bằng token. Kiểm tra dữ liệu bị đọc, thay đổi, xóa hoặc xuất; xác định các tài khoản và hệ thống liên quan.

### Bước 7: Khôi phục và xác minh

Xác nhận token cũ không còn được chấp nhận theo cơ chế thu hồi hoặc thời hạn. Kiểm tra client hợp lệ đã dùng credential mới, dịch vụ hoạt động bình thường và cảnh báo đã được bật.

### Bước 8: Rút kinh nghiệm

Xác định nguyên nhân gốc, đường phát tán, điểm kiểm soát thiếu và trách nhiệm owner. Cập nhật quy trình, logging, secret scanning, token lifetime và đào tạo.

## 16. Thu hồi và rotation: các điểm cần hiểu rõ

### 16.1. Hết hạn không giống thu hồi

Token hết hạn sẽ không còn được chấp nhận sau thời điểm exp nếu resource server kiểm tra đúng. Thu hồi là hành động làm mất hiệu lực trước thời hạn theo cơ chế của hệ thống.

### 16.2. JWT stateless có thể khó thu hồi tức thời

Nếu API chỉ xác minh chữ ký và thời hạn của JWT mà không tra trạng thái, token có thể tiếp tục hợp lệ tới khi hết hạn. Có thể giảm cửa sổ rủi ro bằng access token ngắn hạn, introspection, denylist có thời hạn, phiên bản credential hoặc cơ chế policy phù hợp.

### 16.3. Thu hồi refresh token

Thu hồi refresh token hoặc grant thường ngăn việc cấp access token mới. Tuy nhiên, access token đã được phát hành có thể còn hiệu lực cho tới khi hết hạn hoặc bị resource server từ chối qua cơ chế bổ sung.

### 16.4. Rotation credential

Rotation cần đồng bộ giữa nơi phát hành, secret manager và workload sử dụng. Tránh thay credential đồng thời mà không có kế hoạch chuyển đổi, vì có thể làm gián đoạn dịch vụ hoặc khiến token mới bị lộ cùng đường cũ.

### 16.5. Rotation signing key

Nếu private signing key bị lộ, cần phối hợp IdP và resource server để thay khóa, cập nhật JWKS/trust configuration, xác định token bị ảnh hưởng và xử lý token đã phát hành. Đây là sự cố ở cấp hệ thống phát hành, khác với việc một token đơn lẻ bị sao chép.

## 17. Inventory và quản lý vòng đời token

Không nhất thiết lưu từng giá trị token. Cần quản lý metadata để biết credential nào tồn tại, ai sở hữu và cách thu hồi.

| Trường | Nội dung |
|---|---|
| Credential ID | Định danh nội bộ hoặc fingerprint an toàn |
| Token type | Access, refresh, session, API key hoặc service token |
| Issuer | Thành phần phát hành |
| Subject/owner | Người dùng, service hoặc ứng dụng |
| Client | Ứng dụng được phép sử dụng |
| Audience | Resource server hoặc API đích |
| Scope/privilege | Quyền được cấp |
| Environment | Production, staging hoặc development |
| Issued/expiry | Thời điểm phát hành và hết hạn |
| Storage location | Secret manager hoặc vùng lưu trữ được phê duyệt |
| Rotation policy | Chu kỳ hoặc điều kiện rotation |
| Revocation method | Cách thu hồi |
| Last reviewed | Ngày rà soát |
| Evidence | Tham chiếu cấp phát, audit hoặc test |

Ví dụ metadata minh họa:

~~~yaml
credential_id: CRED-API-042
type: service_access_token
issuer: enterprise-identity-provider
subject: reporting-service
client_id: reporting-worker
audience:
  - reporting-api
scopes:
  - reports.read
environment: production
storage:
  location: approved-secret-manager
  raw_value_stored_in_inventory: false
lifecycle:
  short_lived: true
  rotation: automatic
  revocation: revoke_client_grant
owner: data-platform
review_date: "2027-05-01"
~~~

Ví dụ chỉ mô tả metadata. Không lưu token thô, refresh token, cookie, private key hoặc secret trong inventory.

## 18. Ví dụ thực tế: access token bị ghi vào APM

Một ứng dụng web gọi API qua backend. Sau một lần bật debug, middleware ghi toàn bộ Authorization header vào APM trace. Trace được chia sẻ cho nhiều nhóm kỹ thuật và nhà cung cấp giám sát.

Quy trình xử lý:

1. **Phát hiện:** secret scanning hoặc rà soát trace phát hiện trường Authorization có dữ liệu giống token.
2. **Xác minh:** owner xác định loại token, issuer, client, audience, scope và thời hạn.
3. **Khoanh vùng:** xác định trace, dashboard, export, retention và nhóm người có quyền truy cập.
4. **Containment:** thu hồi grant hoặc session phù hợp; xử lý refresh token và token family nếu có.
5. **Điều tra:** kiểm tra API gateway và resource server để tìm hoạt động ngoài dự kiến.
6. **Rotation:** cấp credential mới nếu cần, cập nhật nơi sử dụng và vô hiệu hóa credential cũ.
7. **Khắc phục nguồn:** cấu hình middleware chỉ ghi metadata được allowlist và che Authorization, Cookie, query token.
8. **Xác minh:** dùng token giả trong môi trường test để xác nhận APM không lưu giá trị nhạy cảm.
9. **Ngăn tái diễn:** thêm kiểm tra cấu hình logging vào review và pipeline triển khai.

Ví dụ cho thấy token có thể bị lộ dù ứng dụng dùng HTTPS và API không có lỗ hổng trực tiếp. Một hệ thống quan sát được cấu hình không phù hợp cũng có thể trở thành nguồn rò rỉ credential.

## 19. Checklist phòng ngừa và xử lý token leakage

- [ ] Đã kiểm kê các loại token và credential được sử dụng.
- [ ] Mỗi token có owner, issuer, client, audience và scope rõ ràng.
- [ ] Token có thời hạn và quyền tối thiểu phù hợp.
- [ ] Refresh token được bảo vệ và có quy trình rotation/revocation.
- [ ] Token không được đưa vào URL nếu không có thiết kế ngoại lệ được phê duyệt.
- [ ] Authorization header, cookie và body nhạy cảm được che trong log.
- [ ] APM, analytics, crash report và session replay đã được rà soát masking.
- [ ] Repository, lịch sử Git, artifact và image được quét secret.
- [ ] Frontend không chứa secret server-side hoặc token dài hạn không cần thiết.
- [ ] Mobile/desktop dùng storage phù hợp và không ghi token vào crash/log.
- [ ] CI/CD cấp credential theo job và giới hạn thời gian.
- [ ] Redirect và proxy không chuyển token sang origin không tin cậy.
- [ ] JWT được kiểm tra chữ ký, issuer, audience, thời hạn và scope.
- [ ] API key và service token có khả năng thu hồi.
- [ ] Có phát hiện sử dụng token bất thường.
- [ ] Có quy trình containment, revocation, rotation và điều tra.
- [ ] Log và bằng chứng được bảo toàn nhưng không phát tán token.
- [ ] Sau khắc phục đã kiểm tra token cũ bị từ chối.
- [ ] Có kiểm thử masking bằng dữ liệu giả.
- [ ] Owner và ngày rà soát credential được ghi nhận.

## 20. Những sai lầm thường gặp

**Coi token như dữ liệu thông thường:** token là thông tin xác thực có thể cấp quyền. Phải áp dụng kiểm soát secret.

**Chỉ che Authorization header:** token còn có thể nằm trong cookie, URL, body, exception, telemetry hoặc crash report.

**Cho rằng HTTPS ngăn mọi rò rỉ:** TLS bảo vệ dữ liệu trên đường truyền nhưng không ngăn log, browser history, extension hoặc hệ thống trung gian lưu token.

**Chỉ xóa token khỏi commit mới:** lịch sử Git, fork, cache và artifact cũ vẫn có thể chứa credential.

**Chỉ thu hồi access token:** refresh token hoặc API key liên quan có thể tiếp tục cấp quyền.

**Cho rằng JWT đã ký là bí mật:** chữ ký không mã hóa payload. Tránh đưa dữ liệu nhạy cảm vào claim nếu không có thiết kế phù hợp.

**Dùng token dài hạn và quyền rộng:** tăng thời gian và phạm vi tác động khi token bị lộ.

**Tin secret masking tuyệt đối:** masking có thể bỏ sót encoding, định dạng hoặc cách log khác. Cần kiểm thử bằng dữ liệu giả.

**Xóa log ngay khi phát hiện:** có thể phá hủy bằng chứng điều tra. Hãy hạn chế truy cập và bảo toàn bằng quy trình sự cố.

**Xoay toàn bộ khóa ký cho mọi sự cố token:** rotation signing key có tác động rộng; chọn biện pháp theo loại credential thực sự bị lộ.

**Không xác minh sau thu hồi:** cần kiểm tra token cũ bị từ chối và client hợp lệ hoạt động với credential mới.

## 21. Kết luận

Token leakage có thể biến một lỗi logging, cấu hình hoặc chia sẻ thông tin thành quyền truy cập trái phép vào ứng dụng, API, cloud và hệ thống danh tính. Tác động phụ thuộc loại token, owner, scope, audience, thời hạn, khả năng thu hồi và bằng chứng sử dụng.

Quản lý tốt cần bảo vệ token ở mọi nơi: khi phát hành, truyền tải, lưu trữ, ghi log, dùng trong client, đưa vào pipeline và thu hồi. Khi phát hiện rò rỉ, cần bảo toàn bằng chứng, xác định quyền, containment, revocation, rotation đúng phạm vi, điều tra hoạt động và xác minh token cũ không còn được chấp nhận. Inventory, secret scanning, masking, token lifetime ngắn và giám sát liên tục giúp giảm xác suất cũng như thời gian tác động của sự cố.

## Thuật ngữ cần nhớ

- **Token leakage:** rò rỉ token tới người hoặc thành phần không được phép.
- **Bearer token:** token có thể được sử dụng bởi bên đang nắm giữ nó.
- **Access token:** credential dùng để truy cập API hoặc tài nguyên.
- **Refresh token:** credential dùng để xin access token mới.
- **ID token:** token truyền thông tin xác thực người dùng trong OpenID Connect.
- **Session cookie:** cookie liên kết trình duyệt với phiên đã xác thực.
- **JWT:** định dạng token có thể được ký hoặc mã hóa.
- **Audience:** resource server hoặc đối tượng mà token được phát hành để sử dụng.
- **Scope:** phạm vi hành động hoặc tài nguyên mà token được phép truy cập.
- **DPoP:** cơ chế ràng buộc token với khóa của client bằng proof cho request.
- **Token rotation:** thay token hoặc credential cũ bằng credential mới theo quy trình.
- **Revocation:** làm mất hiệu lực credential trước khi hết hạn tự nhiên.
- **Secret scanning:** phát hiện credential hoặc secret bị đưa vào mã nguồn và artifact.
- **Containment:** hành động giới hạn phạm vi và ngăn sự cố tiếp tục lan rộng.

