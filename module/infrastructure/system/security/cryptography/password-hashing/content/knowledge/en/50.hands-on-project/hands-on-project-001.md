# Đánh giá mô hình đe dọa

Đây là dự án thực hành xây dựng mô hình đe dọa cho một dịch vụ xác thực lưu mật khẩu bằng password hashing. Người học sẽ xác định tài sản cần bảo vệ, vẽ luồng dữ liệu và ranh giới tin cậy, mô tả khả năng của đối thủ, tìm đường tấn công, đánh giá rủi ro và đề xuất kiểm soát có thể kiểm chứng.

Trọng tâm là nguy cơ dò đoán mật khẩu ngoại tuyến khi database hoặc bản sao bị lộ. Dự án cũng xem xét các đường tấn công liên quan đến pepper, backup, quyền truy cập, luồng đăng nhập, reset password, session và việc lạm dụng tài nguyên xác minh. Một mô hình đe dọa tốt phải mô tả hệ thống cụ thể và các quyết định có thể hành động; danh sách chung chung như “cần bảo mật database” chưa đủ để nhóm kỹ thuật triển khai.

Sau dự án, người học có thể:

- Xác định phạm vi, tài sản, tác nhân, ranh giới tin cậy và luồng dữ liệu của hệ thống xác thực.
- Phân tích các mối đe dọa đối với password hash, salt, pepper và credential liên quan.
- Xây dựng kịch bản tấn công từ khả năng của đối thủ và điểm yếu của hệ thống.
- Ước lượng mức rủi ro, ưu tiên xử lý và ghi lại giả định còn chưa được xác minh.
- Chọn biện pháp phòng ngừa, phát hiện và ứng phó gắn với từng kịch bản.
- Chuyển mô hình đe dọa thành yêu cầu kỹ thuật, ca kiểm thử và kế hoạch theo dõi.

## 1. Tổng quan dự án

Bạn là thành viên nhóm bảo mật được giao đánh giá một dịch vụ đăng nhập cho cổng khách hàng. Dịch vụ cho phép đăng ký bằng email và mật khẩu, đăng nhập, đổi mật khẩu và đặt lại mật khẩu. Ứng dụng lưu password hash trong database và dùng một thuật toán password hashing chuyên dụng. Nhóm vận hành có thể truy cập database để xử lý sự cố; tác vụ backup tạo bản sao định kỳ; secret manager lưu các secret của ứng dụng.

Một đợt kiểm tra gần đây cho thấy nhóm chưa có tài liệu thống nhất về:

- Ai có thể đọc password hash trong database, replica và backup.
- Pepper có được sử dụng hay không, được lưu ở đâu và ai có quyền truy cập.
- Cấu hình thuật toán và tham số có được benchmark, quản lý và nâng cấp không.
- Kẻ tấn công có thể lấy hash bằng những đường nào ngoài việc khai thác database production.
- Endpoint đăng nhập có thể bị lạm dụng để gây cạn tài nguyên xác minh hay không.
- Khi reset mật khẩu hoặc nghi ngờ lộ dữ liệu, session và token cũ có bị thu hồi không.

Nhiệm vụ của bạn là tạo một mô hình đe dọa đủ chi tiết để nhóm phát triển và vận hành có thể dùng nó khi thiết kế, triển khai và kiểm tra hệ thống.

### Phạm vi

**Trong phạm vi:**

- Đăng ký, lưu password hash và xác minh mật khẩu.
- Database tài khoản, replica, backup, snapshot và file export có chứa dữ liệu xác thực.
- Salt, pepper nếu có, metadata thuật toán và secret liên quan.
- Đăng nhập, rate limit, MFA, session, đổi và đặt lại mật khẩu.
- Quyền truy cập của nhân viên, service account, workload identity và nhà cung cấp.
- Log, monitoring, audit và quy trình ứng phó khi credential bị lộ.
- Dependency và cấu hình thư viện password hashing.

**Ngoài phạm vi chính:** phân tích toàn bộ bảo mật nghiệp vụ của cổng khách hàng, thanh toán, nội dung người dùng và hạ tầng mạng của tổ chức. Nếu phát hiện một mối đe dọa ngoài phạm vi nhưng ảnh hưởng trực tiếp đến credential, hãy ghi nhận như một phụ thuộc hoặc giả định cần chủ sở hữu hệ thống khác đánh giá.

Không dùng mật khẩu thật, hash người dùng thật, token phiên production hoặc dữ liệu khách hàng trong bài thực hành. Dùng dữ liệu giả lập và môi trường được phép kiểm thử.

## 2. Mô tả hệ thống giả định

Để các nhóm có cùng điểm xuất phát, dùng kiến trúc giả định sau. Nếu thực hiện dự án trong một hệ thống thật, thay các thành phần giả định bằng thông tin đã được chủ sở hữu xác nhận và ghi rõ những gì chưa biết.

| Thành phần | Mô tả |
| --- | --- |
| Web/mobile client | Người dùng nhập email và mật khẩu; gửi yêu cầu qua HTTPS |
| Authentication API | Xử lý đăng ký, đăng nhập, đổi mật khẩu, reset và tạo session |
| Password hashing library | Tạo và xác minh hash bằng thuật toán được phê duyệt, ví dụ Argon2id hoặc bcrypt |
| User database | Lưu định danh tài khoản, password hash, metadata và trạng thái tài khoản |
| Secret manager | Lưu API secret và pepper nếu kiến trúc có sử dụng pepper |
| Backup/object storage | Lưu backup, snapshot và file export theo lịch |
| Session service | Phát hành, làm mới và thu hồi session hoặc refresh token |
| Monitoring/SIEM | Nhận log xác thực, audit database, IAM và sự kiện cloud |
| Admin console | Cho phép nhân viên được ủy quyền hỗ trợ hoặc quản trị tài khoản |

### Luồng dữ liệu mức cao

~~~mermaid
flowchart TD
    U[Người dùng] -->|Email và mật khẩu qua HTTPS| C[Web hoặc mobile client]
    C -->|Yêu cầu xác thực| A[Authentication API]
    A -->|Đọc hash và metadata| D[(User database)]
    A -->|Gọi secret khi cần| S[Secret manager]
    A -->|Tạo hoặc thu hồi phiên| T[Session service]
    D -->|Backup hoặc snapshot| B[(Backup object storage)]
    A -->|Sự kiện xác thực| L[Monitoring và SIEM]
    D -->|Database audit| L
    S -->|Secret access audit| L
    B -->|Object access audit| L
    O[Admin hoặc DBA] -->|Quản trị theo quyền| D
    O -->|Quản trị secret theo quyền| S
~~~

### Ranh giới tin cậy

Đánh dấu các ranh giới nơi dữ liệu hoặc quyền chuyển từ vùng kiểm soát này sang vùng khác:

1. **Thiết bị người dùng đến dịch vụ công khai:** trình duyệt hoặc ứng dụng gửi credential qua Internet đến API.
2. **API đến database:** workload identity truy cập dữ liệu tài khoản và hash.
3. **API đến secret manager:** dịch vụ có thể sử dụng pepper hoặc secret runtime.
4. **Production đến vùng backup:** dữ liệu được sao chép sang storage hoặc tài khoản cloud khác.
5. **Nhân viên đến hệ thống quản trị:** DBA, support và security dùng danh tính đặc quyền.
6. **Hệ thống nguồn đến monitoring:** log và metadata được chuyển đến nơi tập trung.
7. **Pipeline triển khai đến production:** người sửa mã hoặc cấu hình có thể tác động đến code chạy với quyền truy cập dữ liệu.

Mỗi ranh giới cần xác định cơ chế xác thực, quyền được cấp, cách bảo vệ dữ liệu khi truyền, log có thể quan sát và owner chịu trách nhiệm.

## 3. Bước 1 — Lập danh mục tài sản

Liệt kê dữ liệu, thành phần và khả năng hệ thống cần bảo vệ. Phân biệt tài sản trực tiếp với tài sản hỗ trợ: password hash là dữ liệu trực tiếp; secret manager, backup và audit log là thành phần có thể làm tăng hoặc giảm khả năng bảo vệ hash.

| Tài sản | Giá trị cần bảo vệ | Hậu quả khi bị xâm phạm |
| --- | --- | --- |
| Password hash | Giá trị xác minh mật khẩu và tham số thuật toán | Đối thủ có thể dò đoán ngoại tuyến |
| Salt | Salt riêng gắn với từng hash | Lộ salt hỗ trợ việc tính toán thử đoán nhưng salt vốn không cần bí mật |
| Pepper | Bí mật bổ sung nếu hệ thống dùng | Lộ pepper cùng hash có thể làm mất lớp bảo vệ bổ sung |
| Mật khẩu đang nhập | Credential dạng rõ trong quá trình xác thực | Có thể bị sử dụng trực tiếp nếu bị lấy cắp |
| Reset token | Khả năng đặt lại mật khẩu | Có thể bị dùng để chiếm tài khoản nếu còn hiệu lực |
| Session/refresh token | Quyền truy cập của phiên đã xác thực | Có thể bị dùng lại mà không cần biết mật khẩu |
| API key và secret dịch vụ | Quyền truy cập giữa các workload | Có thể mở đường đến database, backup hoặc dịch vụ khác |
| Backup/snapshot | Bản sao dữ liệu tài khoản | Có thể chứa lượng lớn hash và metadata |
| Audit log | Bằng chứng truy cập và thay đổi | Bị xóa hoặc sửa sẽ cản trở phát hiện và điều tra |
| Cấu hình và mã nguồn xác thực | Quy tắc tạo, xác minh và nâng cấp hash | Có thể bị sửa để bỏ qua xác minh hoặc trích xuất credential |

### Phân loại dữ liệu

Với từng tài sản, ghi mức nhạy cảm và yêu cầu xử lý. Ví dụ:

- **Bí mật xác thực:** mật khẩu dạng rõ, reset token, session token, API key và pepper. Không ghi vào log hoặc báo cáo.
- **Dữ liệu nhạy cảm cần kiểm soát chặt:** password hash, metadata xác thực, bản sao database và dữ liệu định danh tài khoản.
- **Metadata vận hành:** cost factor, phiên bản thư viện, thời điểm tạo hash, số lượng tài khoản theo định dạng và metric tổng hợp. Các dữ liệu này thường không phải bí mật xác thực nhưng vẫn có thể tiết lộ cấu hình nội bộ.
- **Bằng chứng kiểm soát:** danh sách quyền đã che dữ liệu, kết quả kiểm thử, audit metadata và quyết định phê duyệt. Bảo vệ tính toàn vẹn và giới hạn người đọc.

Đừng gọi salt là secret hoặc yêu cầu giữ salt tách khỏi hash như một khóa. Salt cần ngẫu nhiên và riêng cho mỗi mật khẩu; nó thường được lưu cùng hash. Pepper mới là bí mật bổ sung cần được quản lý tách biệt nếu kiến trúc có dùng.

**Đầu ra bước 1:** danh mục tài sản gồm tên, owner, mức nhạy cảm, nơi lưu, luồng đi và hậu quả khi bị lộ hoặc sửa.

## 4. Bước 2 — Xác định tác nhân và giả định của đối thủ

Mô hình đe dọa phải nói rõ ai có thể tấn công và họ có khả năng gì. Không nên giả định mọi đối thủ đều có quyền quản trị hoặc đều có thể truy cập trực tiếp database.

| Tác nhân | Khả năng có thể có | Mục tiêu |
| --- | --- | --- |
| Kẻ tấn công Internet | Gửi request đăng nhập, dò endpoint, khai thác lỗi ứng dụng hoặc dependency | Chiếm tài khoản hoặc làm gián đoạn đăng nhập |
| Kẻ tấn công có database dump | Có bản sao hash, salt và metadata | Dò đoán mật khẩu ngoại tuyến |
| Người dùng nội bộ có quyền quá rộng | Đọc dữ liệu, export, truy cập backup hoặc log | Lấy dữ liệu xác thực hoặc sử dụng sai mục đích |
| Tài khoản dịch vụ bị chiếm | Dùng quyền của workload để truy cập tài sản liên quan | Mở rộng quyền hoặc trích xuất dữ liệu |
| Nhà cung cấp/bên thứ ba | Truy cập từ xa theo hợp đồng hoặc tài khoản hỗ trợ | Lạm dụng quyền còn hiệu lực hoặc credential bị lộ |
| Kẻ tấn công chuỗi cung ứng | Khai thác dependency, pipeline hoặc artifact triển khai | Sửa logic xác thực hoặc lấy secret |
| Người có quyền truy cập thiết bị | Quan sát màn hình, lấy dữ liệu trình duyệt hoặc token | Lấy mật khẩu đang nhập hoặc phiên hoạt động |

Với mỗi tác nhân, ghi các giả định:

- Có quyền truy cập Internet hay mạng nội bộ?
- Có thể lấy database dump, backup hoặc snapshot không?
- Có thể đọc secret manager hoặc chỉ gọi một thao tác qua workload?
- Có thể sửa mã nguồn, pipeline hoặc cấu hình triển khai không?
- Có thể gửi nhiều request và tiêu thụ CPU của KDF không?
- Có thể quan sát log, thời gian phản hồi hoặc thông báo lỗi không?
- Có quyền truy cập thiết bị đầu cuối hoặc trình duyệt của người dùng không?

### Ví dụ giả định để bắt đầu

1. Đối thủ bên ngoài có thể gửi request đến endpoint công khai nhưng chưa có quyền hợp lệ trong hệ thống.
2. Một tài khoản dịch vụ có thể bị lộ qua pipeline hoặc cấu hình triển khai.
3. Backup có thể chứa cùng dữ liệu nhạy cảm như database chính.
4. Salt được lưu cùng password hash; pepper chỉ tồn tại nếu kiến trúc triển khai thực sự sử dụng.
5. Hệ thống có nhiều phiên bản hash do thay đổi thuật toán hoặc tham số qua thời gian.
6. Log có thể không đầy đủ nếu một nguồn audit chưa được bật hoặc pipeline log bị gián đoạn.

Các giả định này không phải sự thật về mọi hệ thống. Khi làm với hệ thống thật, đánh dấu từng giả định là đã xác minh, chưa xác minh hoặc không áp dụng. Mỗi giả định quan trọng chưa được xác minh phải trở thành câu hỏi cho owner hoặc một rủi ro cần theo dõi.

## 5. Bước 3 — Tìm mối đe dọa theo luồng dữ liệu

Đi theo từng luồng và đặt câu hỏi: ai có thể đọc, sửa, giả mạo, xóa hoặc làm gián đoạn? Có thể dùng STRIDE để không bỏ sót nhóm đe dọa:

| Nhóm STRIDE | Câu hỏi áp dụng cho hệ thống password hashing |
| --- | --- |
| Spoofing — giả mạo | Kẻ tấn công có thể giả danh người dùng, service account hoặc admin không? |
| Tampering — sửa đổi | Có thể thay password hash, cost, reset token, code xác minh hoặc policy không? |
| Repudiation — chối bỏ | Có đủ audit để xác định ai đọc/export dữ liệu hoặc thay đổi quyền không? |
| Information disclosure — tiết lộ | Hash, pepper, mật khẩu, session token hoặc backup có thể bị đọc ở đâu? |
| Denial of service — từ chối dịch vụ | Có thể gửi nhiều yêu cầu để KDF tiêu thụ hết CPU/RAM không? |
| Elevation of privilege — nâng quyền | Một tài khoản có thể dùng quyền gián tiếp để đọc database, secret hoặc backup không? |

### Các kịch bản đe dọa cần đánh giá

**T1 — Database dump bị lấy cắp.** Đối thủ khai thác lỗi ứng dụng hoặc credential quản trị để lấy bảng tài khoản. Họ có hash, salt và tham số, sau đó thử mật khẩu ngoại tuyến. Rủi ro phụ thuộc độ mạnh mật khẩu, thuật toán, tham số và việc pepper có bị lộ cùng lúc hay không.

**T2 — Backup hoặc snapshot bị chia sẻ sai.** Một bucket có quyền đọc rộng hoặc snapshot được tạo ngoài quy trình khiến bản sao chứa hash bị truy cập. Database production có thể không ghi nhận sự kiện tải bản backup nếu audit cloud không được bật.

**T3 — Pepper hoặc secret bị lộ.** Người có quyền đọc secret, sửa pipeline hoặc truy cập biến môi trường lấy được pepper. Nếu cùng lúc có hash, lớp bảo vệ bổ sung có thể mất hiệu lực. Cần xác minh pepper có thật sự được dùng và có được lưu tách khỏi database hay không.

**T4 — Endpoint đăng nhập bị lạm dụng.** Kẻ tấn công gửi nhiều yêu cầu xác minh để buộc hệ thống chạy KDF liên tục, làm CPU hoặc worker bão hòa. Người dùng hợp lệ không thể đăng nhập dù database không bị xâm nhập.

**T5 — Account enumeration.** Thông báo lỗi, mã phản hồi hoặc timing khác nhau giúp đối thủ xác định email nào có tài khoản, tạo dữ liệu đầu vào cho credential stuffing hoặc phishing.

**T6 — Reset token hoặc session token bị đánh cắp.** Đối thủ dùng token còn hiệu lực để đặt lại mật khẩu hoặc tiếp tục sử dụng phiên mà không cần dò hash.

**T7 — Quyền đọc dữ liệu xác thực quá rộng.** Tài khoản hỗ trợ, báo cáo hoặc service account có thể đọc bảng credentials dù nhiệm vụ không cần. Khi tài khoản bị chiếm, hash bị lấy qua đường hợp lệ.

**T8 — Sửa mã xác minh hoặc dependency.** Người có quyền sửa pipeline hoặc dependency đưa mã độc vào luồng xác thực để gửi mật khẩu hoặc hash đến nơi khác, hoặc bỏ qua bước kiểm tra.

**T9 — Tham số hash bị thao túng.** Bản ghi hash bị sửa để chứa cost hoặc tham số bất thường, khiến parser hoặc thư viện thực hiện công việc tốn tài nguyên quá mức. Hệ thống cần giới hạn tham số được chấp nhận trước khi thực hiện KDF.

**T10 — Audit log bị tắt hoặc sửa.** Principal có quyền quản trị database hoặc cloud làm gián đoạn log để che giấu truy cập, export hoặc thay đổi quyền.

**T11 — Mật khẩu bị lộ qua log và telemetry.** Debug log, crash report, analytics hoặc session replay ghi lại password, token hoặc request body. Đây là đường rò rỉ độc lập với database.

**T12 — Mật khẩu dài bị xử lý không nhất quán.** Một triển khai bcrypt có thể giới hạn hoặc cắt đầu vào theo byte. Nếu các luồng đăng ký, đăng nhập và di trú xử lý khác nhau, người dùng có thể gặp xác minh sai hoặc hai chuỗi khác nhau bị xem như cùng đầu vào.

**Đầu ra bước 3:** danh sách kịch bản đe dọa, tài sản bị ảnh hưởng, đường tấn công, điều kiện cần có và bằng chứng có thể dùng để xác minh.

## 6. Bước 4 — Xây dựng cây tấn công

Cây tấn công mô tả cách đối thủ đạt mục tiêu. Mục tiêu trong ví dụ là lấy được mật khẩu người dùng hoặc sử dụng quyền truy cập tài khoản.

~~~mermaid
flowchart TD
    G[Mục tiêu: chiếm tài khoản hoặc lấy credential]
    G --> A[Lấy password hash để dò ngoại tuyến]
    G --> B[Lấy mật khẩu hoặc token trực tiếp]
    G --> C[Lạm dụng endpoint xác thực]
    A --> A1[Khai thác ứng dụng và dump database]
    A --> A2[Tải backup hoặc snapshot]
    A --> A3[Dùng quyền nội bộ hoặc service account]
    A --> A4[Lấy hash qua export hoặc log]
    B --> B1[Đánh cắp session/reset token]
    B --> B2[Phishing hoặc malware trên thiết bị]
    B --> B3[Lộ secret hoặc mật khẩu trong log]
    C --> C1[Credential stuffing]
    C --> C2[Brute force trực tuyến]
    C --> C3[Gây cạn CPU bằng KDF]
~~~

Với mỗi nhánh, hãy ghi:

- Điều kiện tiên quyết của đối thủ.
- Thành phần hoặc quyền bị khai thác.
- Dữ liệu đối thủ có thể lấy hoặc hành động họ có thể thực hiện.
- Kiểm soát hiện có có thể ngăn hoặc phát hiện không.
- Một biện pháp bổ sung có thể làm đứt đường tấn công.

Ví dụ, nhánh “tải backup” có thể bị ngăn bằng policy bucket riêng tư, quyền đọc giới hạn theo workload, MFA cho quản trị viên, audit object access và cảnh báo tải xuống bất thường. Nếu chỉ mã hóa backup nhưng đối thủ có quyền đọc file và quyền dùng khóa giải mã, rủi ro vẫn còn. Cần đánh giá cả quyền truy cập dữ liệu và quyền sử dụng khóa.

## 7. Bước 5 — Đánh giá và ưu tiên rủi ro

Không phải mọi kịch bản đều có xác suất và tác động như nhau. Dùng thang điểm đơn giản để so sánh và thảo luận; không coi điểm số là xác suất toán học chính xác.

### Thang điểm

**Khả năng xảy ra (Likelihood):**

| Điểm | Mô tả |
| --- | --- |
| 1 | Khó xảy ra; cần nhiều điều kiện hiếm và có kiểm soát mạnh |
| 2 | Ít khả năng; có đường tấn công nhưng gặp nhiều trở ngại |
| 3 | Có thể xảy ra; một số điều kiện thực tế có thể bị khai thác |
| 4 | Dễ xảy ra; đường tấn công tương đối rõ hoặc đã có tín hiệu liên quan |
| 5 | Đã xảy ra hoặc rất dễ bị khai thác trong điều kiện hiện tại |

**Tác động (Impact):**

| Điểm | Mô tả |
| --- | --- |
| 1 | Ảnh hưởng nhỏ, phạm vi hẹp và dễ khôi phục |
| 2 | Ảnh hưởng hạn chế đến một nhóm nhỏ hoặc một chức năng |
| 3 | Ảnh hưởng đáng kể đến nhiều tài khoản hoặc một dịch vụ |
| 4 | Lộ dữ liệu xác thực diện rộng, gián đoạn lớn hoặc chiếm tài khoản quan trọng |
| 5 | Ảnh hưởng nghiêm trọng, có thể lan sang nhiều hệ thống hoặc gây tổn thất lớn |

Điểm rủi ro ban đầu = Likelihood × Impact. Có thể phân loại tham khảo: 1–4 thấp, 5–9 trung bình, 10–16 cao, 17–25 nghiêm trọng. Tổ chức cần thống nhất ngưỡng riêng và cân nhắc yếu tố pháp lý, dữ liệu cá nhân, khả năng lan rộng và nghĩa vụ hợp đồng.

### Ví dụ risk register

Các điểm dưới đây chỉ minh họa cách chấm điểm trước khi xác minh kiểm soát trong một hệ thống thật.

| ID | Kịch bản | L | I | Điểm | Ưu tiên ban đầu |
| --- | --- | ---: | ---: | ---: | --- |
| T1 | Database dump bị lấy, hash bị dò ngoại tuyến | 3 | 5 | 15 | Cao |
| T2 | Backup/snapshot bị truy cập trái phép | 4 | 5 | 20 | Nghiêm trọng |
| T3 | Pepper bị lộ cùng hash | 2 | 5 | 10 | Cao |
| T4 | KDF bị lạm dụng gây cạn CPU | 4 | 4 | 16 | Cao |
| T5 | Account enumeration hỗ trợ phishing | 3 | 3 | 9 | Trung bình |
| T6 | Reset/session token bị đánh cắp | 3 | 5 | 15 | Cao |
| T7 | Quyền đọc credentials quá rộng | 4 | 4 | 16 | Cao |
| T8 | Dependency/pipeline bị sửa | 2 | 5 | 10 | Cao |
| T9 | Tham số hash độc hại gây tiêu thụ tài nguyên | 2 | 4 | 8 | Trung bình |
| T10 | Audit log bị tắt hoặc sửa | 3 | 4 | 12 | Cao |
| T11 | Password/token lọt vào log | 3 | 5 | 15 | Cao |
| T12 | Xử lý mật khẩu dài không nhất quán | 3 | 3 | 9 | Trung bình |

Sau khi ghi kiểm soát hiện có, chấm lại rủi ro còn lại (residual risk). Không tự giảm điểm chỉ vì một kiểm soát được ghi trong tài liệu; cần bằng chứng rằng nó đã được triển khai và hoạt động.

## 8. Bước 6 — Chọn biện pháp kiểm soát

Với mỗi rủi ro, kết hợp phòng ngừa, phát hiện và ứng phó. Không phụ thuộc một biện pháp duy nhất.

| Kịch bản | Phòng ngừa | Phát hiện | Ứng phó |
| --- | --- | --- | --- |
| T1 — Database dump | KDF chuyên dụng, salt riêng, quyền tối thiểu, mã hóa dữ liệu và backup | Audit truy vấn hàng loạt, export, kết nối lạ | Khoanh vùng tài khoản, đánh giá hash, reset mật khẩu theo rủi ro, thu hồi phiên |
| T2 — Backup bị lộ | Bucket riêng tư, quyền theo workload, mã hóa và kiểm soát khóa | Audit object access, cảnh báo policy thay đổi và tải bất thường | Thu hồi quyền chia sẻ, bảo toàn bằng chứng, xác định file và tài khoản bị ảnh hưởng |
| T3 — Pepper bị lộ | Lưu tách database trong secret manager/HSM, tách quyền sử dụng và quyền đọc | Audit secret access, cảnh báo truy cập ngoài workload | Đánh giá khóa, xoay vòng theo kế hoạch tương thích, xử lý hash liên quan |
| T4 — KDF DoS | Rate limit, giới hạn concurrency, queue hữu hạn, timeout | Theo dõi verify in-flight, CPU, queue, p95/p99 | Điều tiết traffic, chặn nguồn lạm dụng, mở rộng có kiểm soát |
| T5 — Enumeration | Thông báo lỗi chung, xử lý nhất quán, dummy hash khi phù hợp | Theo dõi dò email hàng loạt và mẫu timing bất thường | Giới hạn nguồn, tăng giám sát, xử lý dữ liệu tài khoản bị thu thập |
| T6 — Token bị lộ | Token entropy cao, thời hạn ngắn, one-time reset token, cookie an toàn | Audit phát hành/sử dụng token và đăng nhập bất thường | Thu hồi token/phiên, đặt lại mật khẩu, xác minh hoạt động sau thời điểm lộ |
| T7 — Quyền quá rộng | Least privilege, tách role, recertification, service account riêng | Access review, audit đọc bảng credentials | Thu hồi quyền, điều tra truy cập đã xảy ra, xác minh grant hiệu lực |
| T8 — Supply chain/pipeline | Dependency được quản lý, bảo vệ pipeline, review và phê duyệt release | Theo dõi thay đổi dependency, artifact và quyền triển khai | Dừng release, cô lập runner, xoay vòng secret có thể bị truy cập |
| T9 — Tham số độc hại | Parser có allowlist và giới hạn cost/memory/time | Cảnh báo hash parse lỗi hoặc tham số ngoài phạm vi | Cách ly bản ghi, điều tra nguồn sửa đổi, bảo vệ endpoint |
| T10 — Audit bị sửa | Tách quyền log, lưu tập trung/bất biến, kiểm soát thay đổi | Cảnh báo log ngừng gửi hoặc policy bị sửa | Bảo toàn nguồn còn lại, phục hồi logging, mở rộng điều tra |
| T11 — Lộ qua log | Redaction, không ghi password/token/request body nhạy cảm | Quét log và kiểm thử dữ liệu nhạy cảm | Hạn chế truy cập, xóa theo quy trình, thu hồi token/credential liên quan |
| T12 — Input dài | Quy tắc byte rõ ràng, từ chối thay vì cắt im lặng, tương thích migration | Test boundary, theo dõi lỗi xác minh theo phiên bản | Hỗ trợ reset hoặc migration theo cohort bị ảnh hưởng |

### Các yêu cầu bảo mật tối thiểu cần xác minh

**Lưu mật khẩu:** dùng thuật toán chuyên dụng như Argon2id, bcrypt, scrypt hoặc PBKDF2 với cấu hình phù hợp; ưu tiên lựa chọn theo chính sách và khuyến nghị hiện hành. Không dùng MD5 hoặc SHA-256 đơn lẻ để lưu mật khẩu. Mỗi mật khẩu có salt riêng, ngẫu nhiên và được lưu cùng hash.

**Tham số:** lưu metadata đủ để verify và nâng cấp; benchmark trên phần cứng tương đương production; giới hạn tham số đọc từ hash để dữ liệu bị sửa không thể yêu cầu chi phí tùy ý.

**Pepper:** chỉ dùng nếu có thiết kế rõ ràng; lưu bí mật tách khỏi database, kiểm soát quyền và có quy trình xoay vòng. Không coi pepper là bắt buộc trong mọi kiến trúc.

**Đăng nhập:** bảo vệ bằng HTTPS, rate limit, giới hạn concurrency và thông báo lỗi không tiết lộ tài khoản. Có MFA hoặc xác minh tăng cường theo mức rủi ro.

**Phiên và phục hồi:** reset token có thời hạn ngắn và chỉ dùng một lần; có thể thu hồi session/refresh token sau reset hoặc sự cố; không ghi token vào log.

**Quyền và backup:** database, replica, backup, snapshot, secret manager và KMS có owner, quyền tối thiểu, audit và review định kỳ.

**Giám sát:** theo dõi truy vấn đọc dữ liệu xác thực, export, snapshot, thay đổi IAM, secret access và mất luồng log.

## 9. Bước 7 — Chuyển rủi ro thành yêu cầu và ca kiểm thử

Mỗi kiểm soát cần được diễn đạt thành yêu cầu có thể xác minh. Tránh các yêu cầu không đo được như “hệ thống phải an toàn” hoặc “database phải được bảo vệ tốt”.

### Ví dụ yêu cầu

| ID | Yêu cầu | Cách xác minh |
| --- | --- | --- |
| RQ-01 | Mỗi mật khẩu có salt ngẫu nhiên riêng | Tạo hai tài khoản thử cùng mật khẩu, xác nhận hash khác nhau và verify đúng |
| RQ-02 | Hash dùng KDF và tham số được phê duyệt | Kiểm kê metadata hash và đối chiếu cấu hình tạo mới |
| RQ-03 | API không ghi password, hash hoặc token vào log | Dùng dữ liệu canary giả, kiểm tra log, trace, crash report và analytics |
| RQ-04 | Principal ứng dụng chỉ đọc trường cần cho xác minh | Xuất grant và thử truy cập bằng tài khoản kiểm thử |
| RQ-05 | Endpoint có giới hạn concurrency và rate | Gửi tải thử có kiểm soát, xác nhận queue hữu hạn và phản hồi quá tải |
| RQ-06 | Lỗi đăng nhập không tiết lộ tài khoản tồn tại | So sánh nội dung, mã trạng thái và phân phối timing của các trường hợp |
| RQ-07 | Reset token chỉ dùng một lần và hết hạn | Dùng token thử hai lần hoặc sau thời hạn, xác nhận lần sau bị từ chối |
| RQ-08 | Có thể thu hồi session sau reset hoặc sự cố | Tạo session thử, thu hồi và xác nhận token cũ không còn hiệu lực |
| RQ-09 | Backup không công khai và có audit truy cập | Kiểm tra policy, quyền tải và log truy cập object |
| RQ-10 | Thay đổi quyền và mất audit được cảnh báo | Tạo sự kiện kiểm thử trong môi trường được phép, xác nhận cảnh báo đến đúng người |
| RQ-11 | Parser từ chối tham số KDF ngoài phạm vi | Kiểm thử hash giả có metadata sai hoặc vượt ngưỡng |
| RQ-12 | Xử lý mật khẩu dài nhất quán ở mọi luồng | Kiểm thử biên theo byte với ASCII và Unicode trên đăng ký, login, đổi và reset |

### Kiểm thử cần dùng dữ liệu giả

Ví dụ, tạo bộ tài khoản thử nghiệm có mật khẩu giả với các đặc điểm:

- Một mật khẩu ASCII ngắn nhưng đáp ứng chính sách.
- Một passphrase dài trong giới hạn của thuật toán.
- Một mật khẩu Unicode có số byte lớn hơn số ký tự.
- Hai tài khoản dùng cùng mật khẩu để kiểm tra salt.
- Một hash thử nghiệm có cost thấp để kiểm tra rehash.
- Một hash sai định dạng hoặc có tham số vượt giới hạn để kiểm tra parser.

Không đưa hash production vào test fixture hoặc gửi dữ liệu người dùng đến dịch vụ benchmark công khai. Nếu cần thử quy trình backup, tạo database giả chỉ chứa tài khoản thử nghiệm.

## 10. Bước 8 — Lập kế hoạch triển khai và theo dõi

Mô hình đe dọa phải được cập nhật khi hệ thống thay đổi. Mỗi hành động khắc phục cần có owner, hạn hoàn thành, độ ưu tiên và bằng chứng.

| Ưu tiên | Hành động ví dụ | Owner phù hợp | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| P0 | Thu hồi credential/token đã xác nhận bị lộ; khóa đường truy cập trái phép | Incident response và owner dịch vụ | Log thu hồi, kiểm tra token cũ không còn dùng được |
| P1 | Thu hẹp quyền đọc database, backup và secret | DBA, IAM, cloud owner | Grant/policy trước và sau, kết quả thử truy cập |
| P1 | Bật audit cho đọc credentials, export, snapshot và secret access | DBA, cloud/security operations | Sự kiện kiểm thử xuất hiện trong SIEM |
| P1 | Loại password/token khỏi log và telemetry | Application owner | Kiểm tra log mẫu và bài test canary |
| P1 | Benchmark và xác nhận tham số KDF | Authentication owner, security | Báo cáo benchmark và cấu hình được duyệt |
| P2 | Di trú hash cũ và hoàn thiện rehash-on-login | Authentication engineering | Báo cáo số lượng tài khoản theo định dạng, test migration |
| P2 | Cải thiện reset/session revocation | Identity engineering | Test token hết hạn, one-time use và revoke |
| P2 | Diễn tập kịch bản database/backup leak | Security và operations | Timeline diễn tập, thời gian phát hiện và phạm vi xác định |

### Chỉ số theo dõi

- Tỷ lệ tài khoản dùng thuật toán và tham số được phê duyệt.
- Số lượng hash cũ còn tồn tại và tuổi của nhóm tài khoản đó.
- p95/p99 của xác minh mật khẩu, CPU, concurrency và queue depth.
- Tỷ lệ truy vấn đọc dữ liệu xác thực có thể gắn với principal và nguồn.
- Tỷ lệ backup/snapshot có owner, policy và audit truy cập.
- Thời gian từ sự kiện bất thường đến cảnh báo và đến cô lập.
- Thời gian thu hồi session/token trong diễn tập.
- Số secret hoặc credential được phát hiện trong log, pipeline và artifact.
- Số quyền đặc quyền hoặc ngoại lệ access review đã quá hạn.

Chỉ số phải tránh chứa giá trị password, hash, salt, pepper, token hoặc API key. Dùng số liệu tổng hợp và định danh đã giảm thiểu khi cần liên kết sự kiện.

## 11. Mẫu hồ sơ mô hình đe dọa

Hãy tạo một hồ sơ theo mẫu dưới đây. Mỗi mục cần ghi nội dung cụ thể hoặc đánh dấu “chưa xác minh” cùng người chịu trách nhiệm tìm câu trả lời.

~~~text
Tên hệ thống:
Phiên bản mô hình:
Ngày đánh giá:
Người tham gia:
Owner hệ thống:

1. Mục tiêu và phạm vi
   - Chức năng trong phạm vi:
   - Chức năng ngoài phạm vi:
   - Môi trường được đánh giá:

2. Kiến trúc và luồng dữ liệu
   - Thành phần:
   - Luồng mật khẩu:
   - Luồng password hash:
   - Luồng backup:
   - Luồng pepper/secret:
   - Ranh giới tin cậy:

3. Tài sản và phân loại
   - Tài sản:
   - Owner:
   - Mức nhạy cảm:
   - Nơi lưu:

4. Tác nhân và giả định
   - Tác nhân:
   - Khả năng:
   - Giả định đã xác minh:
   - Giả định chưa xác minh:

5. Kịch bản đe dọa
   - ID:
   - Mục tiêu đối thủ:
   - Đường tấn công:
   - Tài sản ảnh hưởng:
   - Điều kiện tiên quyết:
   - Kiểm soát hiện có:

6. Đánh giá rủi ro
   - Likelihood:
   - Impact:
   - Điểm rủi ro:
   - Lý do chấm điểm:
   - Residual risk:

7. Kế hoạch xử lý
   - Phòng ngừa:
   - Phát hiện:
   - Ứng phó:
   - Owner:
   - Hạn hoàn thành:
   - Bằng chứng:

8. Kiểm thử và xác minh
   - Ca kiểm thử:
   - Kết quả:
   - Vấn đề còn mở:

9. Phê duyệt và cập nhật
   - Người phê duyệt:
   - Rủi ro được chấp nhận:
   - Ngày review tiếp theo:
   - Sự kiện cần review sớm:
~~~

Không lưu password hash thật, pepper, token hoặc dữ liệu xác thực có thể sử dụng được vào hồ sơ này. Nếu cần tham chiếu một bằng chứng nhạy cảm, dùng mã định danh hồ sơ và đường dẫn trong kho có kiểm soát quyền.

## 12. Ví dụ hoàn chỉnh một kịch bản

**ID:** T2 — Backup database bị truy cập trái phép.

**Tài sản:** Bản backup chứa email, password hash, salt, metadata KDF và một phần thông tin tài khoản.

**Tác nhân:** Kẻ tấn công Internet chiếm được credential của một service account có quyền đọc object storage.

**Đường tấn công:** Credential của workload bị lộ trong pipeline; đối thủ dùng danh tính đó liệt kê bucket, tải bản backup và sao chép dữ liệu ra ngoài. Sau đó, họ thử đoán mật khẩu ngoại tuyến bằng hash.

**Điều kiện cần có:** Service account có quyền đọc backup; credential còn hiệu lực; bucket không giới hạn theo workload hoặc điều kiện mạng; audit object access không được giám sát kịp thời.

**Tác động:** Hash của nhiều tài khoản có thể bị dò đoán; email và metadata có thể hỗ trợ phishing; nếu backup chứa token hoặc secret khác, phạm vi ảnh hưởng tăng.

**Kiểm soát phòng ngừa:** Tách role backup khỏi role đọc ứng dụng; giới hạn bucket và object prefix; dùng workload identity ngắn hạn; không lưu secret lâu dài trong pipeline; mã hóa backup và quản lý khóa tách biệt; hạn chế dữ liệu không cần trong bản export.

**Kiểm soát phát hiện:** Audit tải object, cảnh báo liệt kê/tải hàng loạt, cảnh báo credential được dùng từ workload lạ, giám sát KMS decrypt và phát hiện log pipeline bị gián đoạn.

**Ứng phó:** Thu hồi credential, khóa hoặc giới hạn quyền bucket, bảo toàn audit log, xác định object và khoảng thời gian bị truy cập, đánh giá hash và token có trong backup, thu hồi session/token bị ảnh hưởng và yêu cầu đặt lại mật khẩu theo mức rủi ro.

**Kiểm thử:** Dùng bucket thử nghiệm và dữ liệu giả; xác minh principal không được phép không thể tải object; tạo một lượt tải hợp lệ từ workload được duyệt; xác nhận log và cảnh báo ghi đúng danh tính, object, thời gian và dung lượng.

**Rủi ro còn lại:** Nếu audit log thiếu trong một khoảng thời gian, không thể khẳng định không có lượt tải. Ghi khoảng trống này vào báo cáo, xác định nguồn log thay thế và cải thiện cơ chế lưu trữ bất biến.

Kịch bản này minh họa rằng mã hóa backup, password hashing và quyền truy cập giải quyết các vấn đề khác nhau. KDF làm tăng chi phí dò đoán khi hash bị lấy; mã hóa bảo vệ dữ liệu lưu trữ khi không có quyền giải mã; IAM và audit hạn chế, ghi nhận ai có thể đọc bản sao. Cần phối hợp các lớp này để giảm cả xác suất lộ dữ liệu lẫn hậu quả khi một kiểm soát thất bại.

## 13. Tiêu chí nghiệm thu dự án

Một mô hình đe dọa được xem là đủ để bàn giao khi:

- [ ] Phạm vi và kiến trúc được owner xác nhận hoặc có danh sách giả định rõ ràng.
- [ ] Tài sản bao gồm password hash, salt, pepper nếu có, reset/session token, backup và audit log.
- [ ] Luồng đăng ký, đăng nhập, đổi/reset mật khẩu và backup được mô tả.
- [ ] Ranh giới tin cậy và danh tính có quyền truy cập được đánh dấu.
- [ ] Có ít nhất năm kịch bản đe dọa cụ thể, trong đó có dò đoán ngoại tuyến và lạm dụng endpoint.
- [ ] Mỗi kịch bản có điều kiện tiên quyết, đường tấn công, tài sản và hậu quả.
- [ ] Điểm rủi ro có lý do và giả định; rủi ro còn lại được ghi riêng.
- [ ] Mỗi rủi ro ưu tiên cao có kiểm soát phòng ngừa, phát hiện hoặc ứng phó.
- [ ] Kiểm soát quan trọng có yêu cầu hoặc ca kiểm thử xác minh.
- [ ] Hành động có owner, hạn hoàn thành và bằng chứng dự kiến.
- [ ] Hồ sơ không chứa mật khẩu, hash, pepper hoặc token thật.
- [ ] Có ngày review lại và sự kiện kích hoạt review sớm.

## 14. Bài tập mở rộng

Sau khi hoàn tất mô hình cơ bản, chọn một trong các thay đổi sau và cập nhật tài liệu:

**Tình huống A — Chuyển từ bcrypt sang Argon2id.** Hệ thống có nhiều tài khoản cũ, một số hash bcrypt dùng cost thấp và có mật khẩu dài gần giới hạn đầu vào. Phân tích rủi ro tương thích, rehash-on-login, reset bắt buộc và cách đo tiến độ di trú.

**Tình huống B — Thêm pepper.** Nhóm muốn thêm pepper để giảm tác động khi chỉ database bị lộ. Xác định threat model mới, quyền secret manager, khả năng truy cập kết hợp, kế hoạch xoay vòng và hậu quả khi secret manager bị xâm nhập.

**Tình huống C — Đăng nhập tăng đột biến.** Một chiến dịch credential stuffing tạo nhiều yêu cầu xác minh đồng thời. Đánh giá KDF DoS, rate limit, queue, concurrency, MFA và khả năng mở rộng.

**Tình huống D — Backup bị chia sẻ nhầm.** Một snapshot có thể được truy cập bởi tài khoản bên ngoài trong 24 giờ nhưng audit log thiếu một phần. Xác định điều gì có thể kết luận, bằng chứng cần giữ, phạm vi tài khoản và cách xử lý rủi ro hash/token.

Với mỗi tình huống, hãy cập nhật luồng dữ liệu, tác nhân, kịch bản, điểm rủi ro, kiểm soát, ca kiểm thử và rủi ro còn lại. Không chỉ thêm một dòng vào risk register; thay đổi kiến trúc có thể tạo ra ranh giới tin cậy hoặc đường tấn công mới.

## 15. Câu hỏi tự đánh giá

1. Vì sao salt có thể lưu cùng password hash trong database mà vẫn có ích?
2. Pepper tạo thêm lớp bảo vệ nào và vì sao phải tách khỏi database?
3. Vì sao rate limit đăng nhập không ngăn được dò đoán ngoại tuyến?
4. Một tài khoản dịch vụ không có owner có thể tạo ra những đường tấn công nào?
5. Vì sao mã hóa backup không thay thế việc kiểm soát quyền đọc và audit?
6. Nếu endpoint đăng nhập chậm dưới tải, cần đo những yếu tố nào trước khi giảm cost KDF?
7. Rehash-on-login có giải quyết được trường hợp mật khẩu đã bị dò đoán sau database leak không?
8. Một mô hình đe dọa cần được cập nhật khi nào?

**Gợi ý trả lời:** Salt làm cho mỗi mật khẩu có đầu vào băm riêng và cản trở việc dùng bảng tra cứu tính sẵn; salt không phải khóa bí mật. Pepper là bí mật bổ sung có thể làm giảm khả năng sử dụng hash khi chỉ database bị lộ, nhưng nếu pepper cũng bị lấy thì lợi ích này giảm mạnh. Rate limit chỉ giới hạn yêu cầu trực tuyến đến dịch vụ; kẻ tấn công có bản hash có thể thử ngoại tuyến. Service account không owner có thể giữ quyền đọc database, backup hoặc secret mà không ai rà soát. Mã hóa backup không ngăn người có quyền giải mã hợp lệ hoặc credential bị chiếm truy cập dữ liệu. Khi endpoint chậm, cần đo thời gian KDF, database, CPU throttling, concurrency, queue, RAM, p95/p99 và tải thực tế. Rehash-on-login nâng cấp cách lưu cùng mật khẩu; nếu mật khẩu đã bị đoán thì cần đặt mật khẩu mới. Mô hình phải cập nhật khi kiến trúc, dữ liệu, thuật toán, quyền, dependency, đối thủ hoặc yêu cầu vận hành thay đổi.

## 16. Hoàn tất và duy trì mô hình

Mô hình đe dọa là tài liệu sống. Sau khi dự án hoàn tất, lưu phiên bản, owner, ngày đánh giá, giả định chưa xác minh, quyết định chấp nhận rủi ro và các hành động còn mở. Đưa các yêu cầu quan trọng vào backlog phát triển và checklist phát hành; đưa các tín hiệu phát hiện vào dashboard và quy trình trực.

Review lại mô hình khi có thay đổi thuật toán hoặc tham số KDF, thêm pepper, đổi database hoặc nhà cung cấp cloud, thay đổi luồng reset/session, mở rộng quyền nhà cung cấp, thay đổi pipeline triển khai hoặc xảy ra sự cố credential. Nếu một giả định quan trọng bị chứng minh sai, cập nhật đường tấn công và điểm rủi ro liên quan.

Kết quả cuối cùng của dự án không chỉ là sơ đồ hay bảng STRIDE. Đó là một tập hợp quyết định có thể truy nguyên: dữ liệu nào cần bảo vệ, ai có thể truy cập, đối thủ có thể đi theo đường nào, kiểm soát nào ngăn hoặc phát hiện hành vi đó, và bằng chứng nào chứng minh kiểm soát đang hoạt động. Khi gắn mô hình đe dọa với yêu cầu, kiểm thử và owner cụ thể, nhóm có thể duy trì password hashing an toàn trong suốt vòng đời của hệ thống.
