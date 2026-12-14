# Che giấu dữ liệu nhạy cảm và giới hạn quyền truy cập

## 1. Dữ liệu kiểm thử hữu ích phải đi cùng bảo vệ phù hợp

Một nhóm kiểm thử ứng dụng đặt phòng họp cần dữ liệu để xác minh đăng nhập, đặt phòng, phân quyền, thông báo và báo cáo. Dữ liệu càng giống thực tế thì test càng có giá trị: tên có dấu, email, số điện thoại, lịch sử booking, người tham dự, tenant, vai trò và trạng thái. Tuy nhiên, một bản sao database production có thể chứa thông tin nhận dạng cá nhân, lịch họp riêng tư, địa chỉ email, mã định danh, token hoặc nội dung nội bộ. Đưa nguyên dữ liệu đó vào môi trường kiểm thử có thể khiến nhiều người hoặc công cụ truy cập thông tin họ không cần.

Giải pháp không phải là làm cho dữ liệu kiểm thử vô dụng. Nhóm cần tạo hoặc chuẩn bị dữ liệu đủ đại diện cho mục tiêu test, đồng thời **che giấu dữ liệu nhạy cảm và giới hạn quyền truy cập** theo đúng nhu cầu công việc.

Hai kiểm soát này bổ sung cho nhau:

- **Che giấu dữ liệu (data masking):** thay thế, biến đổi, loại bỏ hoặc trình bày dữ liệu theo cách giảm khả năng nhận diện hay tiết lộ thông tin nhạy cảm.
- **Giới hạn quyền truy cập (access restriction):** bảo đảm chỉ người, service account và quy trình được phép mới có thể đọc, sửa, xuất hoặc chia sẻ dữ liệu trong phạm vi được giao.

Che giấu dữ liệu không thay thế phân quyền. Phân quyền cũng không làm cho một bản sao dữ liệu production tự nhiên trở nên phù hợp để dùng ở mọi môi trường. Cần kết hợp lựa chọn dữ liệu, biến đổi dữ liệu, kiểm soát truy cập, lưu trữ, truyền tải, lưu giữ và xóa dữ liệu.

Trong chương **Dữ liệu kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này giúp bạn thiết kế cách sử dụng dữ liệu an toàn mà vẫn giữ được giá trị kiểm thử.

Sau bài học, bạn có thể:

1. Nhận diện dữ liệu nhạy cảm và phân loại dữ liệu theo mức độ bảo vệ.
2. Áp dụng nguyên tắc tối thiểu hóa dữ liệu và chọn dữ liệu tổng hợp khi phù hợp.
3. Phân biệt masking, anonymization, pseudonymization, tokenization và encryption.
4. Chọn phương pháp che giấu phù hợp với mục tiêu test và rủi ro tái nhận diện.
5. Bảo toàn quan hệ, tính nhất quán và đặc tính cần thiết của dữ liệu sau biến đổi.
6. Thiết kế quyền truy cập theo least privilege, role, scope và thời hạn.
7. Bảo vệ credential, log, screenshot, file export và bản sao lưu.
8. Xác định cách phê duyệt, theo dõi, lưu giữ, thu hồi và xóa dữ liệu kiểm thử.
9. Thu thập bằng chứng cho thấy dữ liệu và quyền truy cập đã được kiểm soát.

**Tình huống xuyên suốt (giả định học tập):** ứng dụng đặt phòng họp có thông tin nhân viên, email, số điện thoại, tên cuộc họp, người tham dự, tenant, booking và audit log. Các giá trị trong bài là dữ liệu minh họa; không sử dụng thông tin của cá nhân thật.

## 2. Nhận diện và phân loại dữ liệu nhạy cảm

### 2.1. Dữ liệu nào cần được bảo vệ?

Dữ liệu nhạy cảm không chỉ là mật khẩu hoặc số thẻ. Trong một hệ thống nghiệp vụ, dữ liệu có thể nhận diện cá nhân hoặc tiết lộ thông tin nội bộ khi đứng riêng lẻ hay khi kết hợp.

Ví dụ:

- **Thông tin nhận dạng:** họ tên, email, số điện thoại, địa chỉ, mã nhân viên, ảnh.
- **Thông tin tài khoản:** password, password hash, reset token, session ID, access token, API key.
- **Thông tin tổ chức:** tenant ID, cấu trúc phòng ban, vai trò, danh sách thành viên.
- **Thông tin lịch và hoạt động:** tiêu đề cuộc họp, người tham dự, thời gian, phòng, lịch sử booking.
- **Dữ liệu tài chính hoặc hợp đồng:** mã giao dịch, thông tin thanh toán, giá, hóa đơn.
- **Dữ liệu sức khỏe hoặc thông tin đặc biệt:** nếu sản phẩm có xử lý loại dữ liệu này.
- **Dữ liệu vận hành:** địa chỉ nội bộ, topology, log lỗi, cấu hình và thông tin hệ thống.
- **Metadata có thể nhận diện:** IP, device ID, timestamp chi tiết, correlation ID có thể liên kết về một người.

Một trường không chứa tên vẫn có thể nhạy cảm. Ví dụ, lịch sử đặt phòng của một người kết hợp với phòng, thời gian và danh sách tham dự có thể tiết lộ hoạt động của họ.

### 2.2. Phân loại theo mức bảo vệ

Tổ chức nên có phân loại chính thức. Nếu chưa có, nhóm cần hỏi data owner hoặc security/privacy owner thay vì tự tuyên bố dữ liệu thuộc mức nào.

Một mô hình minh họa:

| Nhóm | Ví dụ | Cách xử lý thường cần xem xét |
| --- | --- | --- |
| Công khai | Nội dung trợ giúp đã xuất bản | Có thể dùng rộng rãi trong phạm vi được phép |
| Nội bộ | Tên môi trường, mã tính năng không bí mật | Chỉ chia sẻ trong phạm vi tổ chức |
| Nhạy cảm | Email nhân viên, lịch sử booking, audit detail | Giới hạn người truy cập, masking hoặc synthetic data |
| Hạn chế cao | Credential, token, dữ liệu định danh đặc biệt, bí mật thương mại | Không đưa vào dataset test thông thường; dùng cơ chế bí mật chuyên biệt hoặc dữ liệu thay thế |

Tên nhóm và yêu cầu bảo vệ phải theo chính sách tổ chức. Một dữ liệu công khai trong bối cảnh này có thể nhạy cảm trong bối cảnh khác khi kết hợp với dữ liệu khác.

### 2.3. Xác định data owner và mục đích sử dụng

Với mỗi dataset, cần biết:

- Ai sở hữu hoặc chịu trách nhiệm về dữ liệu?
- Dữ liệu được thu thập cho mục đích nào?
- Mục tiêu kiểm thử nào cần trường dữ liệu đó?
- Ai được phép sử dụng?
- Môi trường nào được phép lưu?
- Có yêu cầu về thời hạn, vị trí lưu hoặc xóa không?
- Có thể thay bằng dữ liệu tổng hợp hoặc synthetic không?

Không sao chép toàn bộ bảng chỉ vì một test cần vài trường. Hãy xác định tập dữ liệu nhỏ nhất đủ để kiểm tra mục tiêu.

### 2.4. Lập data inventory

| Trường/nhóm dữ liệu | Phân loại | Mục đích test | Phương án |
| --- | --- | --- | --- |
| Employee name | Nhạy cảm | Kiểm tra hiển thị Unicode | Tên tổng hợp |
| Email | Nhạy cảm | Kiểm tra validation/notification | Domain dành cho test |
| Phone | Nhạy cảm | Kiểm tra format | Số giả lập theo quy ước |
| Meeting title | Có thể nhạy cảm | Kiểm tra ký tự và độ dài | Nội dung tổng hợp |
| Booking ID | Nội bộ/có thể liên kết | Kiểm tra quan hệ | ID test riêng |
| Access token | Hạn chế cao | Xác thực API | Token ngắn hạn trong secret store |
| Audit record | Nhạy cảm | Kiểm tra truy vết | Dữ liệu giả lập hoặc đã xử lý phù hợp |

## 3. Nguyên tắc lựa chọn và sử dụng dữ liệu kiểm thử

### 3.1. Data minimization — Tối thiểu hóa dữ liệu

Chỉ thu thập và sử dụng trường, bản ghi và khoảng thời gian cần thiết cho mục tiêu kiểm thử.

Ví dụ: để kiểm tra việc sắp xếp booking theo thời gian, có thể chỉ cần booking ID giả, start/end time, room ID giả và status. Không cần email, số điện thoại hay nội dung cuộc họp thật.

### 3.2. Purpose limitation — Giới hạn mục đích

Dữ liệu được chuẩn bị cho một mục tiêu phải được dùng đúng mục tiêu đã phê duyệt. Dataset dùng để kiểm tra migration không tự động được phép dùng cho demo, đào tạo, phân tích cá nhân hoặc chia sẻ cho nhà cung cấp.

Nếu mục đích thay đổi, cần đánh giá và phê duyệt lại theo quy trình.

### 3.3. Least privilege — Quyền tối thiểu

Người dùng và service chỉ được cấp quyền cần thiết cho nhiệm vụ:

- Tester chỉ đọc dataset cần cho test nếu không cần sửa.
- Automation account chỉ truy cập schema/API test tương ứng.
- Người điều tra defect chỉ xem bản ghi liên quan.
- Người quản trị dữ liệu không mặc nhiên cần quyền truy cập mọi hệ thống production.
- Quyền export hoặc download được giới hạn riêng nếu có rủi ro cao.

### 3.4. Separation of environments — Tách biệt môi trường

Phân biệt rõ production, staging, integration, QA, development và local. Mỗi môi trường cần:

- Tài khoản và credential riêng.
- Network boundary phù hợp.
- Dataset được phép sử dụng.
- Quyền truy cập riêng.
- Chính sách backup, retention và cleanup riêng.

Không dùng chung credential production cho automation test. Không để dữ liệu thật đi qua pipeline hoặc máy cá nhân chỉ vì môi trường test thiếu dữ liệu.

### 3.5. Accountability — Trách nhiệm và khả năng truy vết

Cần ghi nhận:

- Ai yêu cầu dataset?
- Ai phê duyệt?
- Ai tạo hoặc biến đổi dữ liệu?
- Ai được cấp quyền?
- Ai truy cập/export?
- Khi nào quyền hết hạn?
- Dataset được lưu ở đâu và xóa khi nào?

Mục tiêu là có thể giải thích nguồn gốc và vòng đời dữ liệu, không phải thu thập log vô hạn hoặc ghi lại nội dung nhạy cảm không cần thiết.

## 4. Các cách tạo dữ liệu kiểm thử an toàn

### 4.1. Synthetic data — Dữ liệu tổng hợp

**Synthetic data** là dữ liệu được tạo nhân tạo để mô phỏng cấu trúc, phân bố hoặc đặc tính cần kiểm tra, không lấy trực tiếp thông tin cá nhân của người thật.

Ví dụ:

- Tên: Nguyễn An, Trần Bình (chỉ là tên ví dụ tổng hợp).
- Email: employee001@example.test.
- Phòng: ROOM-TEST-01.
- Booking ID: BK-TEST-0001.
- Tiêu đề họp: Kiểm thử lịch định kỳ - mẫu 01.

Ưu điểm:

- Giảm nguy cơ lộ dữ liệu thật.
- Có thể tạo các giá trị biên và tình huống hiếm.
- Dễ reset và tái tạo.
- Có thể thiết kế cho nhiều tenant/role.
- Phù hợp với automation và CI.

Giới hạn:

- Có thể không phản ánh đúng phân bố, độ phức tạp hoặc lỗi dữ liệu production.
- Có thể thiếu các trường hợp dữ liệu lịch sử bất thường.
- Không chứng minh hệ thống xử lý tốt mọi dữ liệu thật.

### 4.2. Tạo dữ liệu dựa trên schema và business rule

Synthetic data nên tuân thủ schema, constraint và quy tắc nghiệp vụ:

- Foreign key tham chiếu tới record tồn tại.
- Start time nhỏ hơn end time.
- Booking không overlap nếu scenario yêu cầu.
- Tenant và owner hợp lệ.
- Trạng thái chuyển theo state model.
- Unique key không bị trùng.
- Dữ liệu ngày/giờ dùng timezone đã xác định.

Dữ liệu ngẫu nhiên nhưng vi phạm quá nhiều constraint có thể chỉ kiểm tra validation, không đại diện cho luồng nghiệp vụ hợp lệ.

### 4.3. Seed data có kiểm soát

**Seed data** là bộ dữ liệu khởi tạo có cấu trúc để chuẩn bị trạng thái ban đầu cho test.

Một seed set có thể chứa:

- Tenant A và Tenant B.
- Employee, Admin, Viewer.
- Phòng trống và phòng có booking.
- Booking Draft, Confirmed, Cancelled.
- Chuỗi định kỳ với nhiều occurrence.
- Event pending và event đã đồng bộ.
- Các giá trị biên về thời gian và độ dài.

Mỗi seed set nên có version, mục đích, owner và cách reset. Không đưa thông tin thật vào seed file.

### 4.4. Dùng dữ liệu đã được xử lý từ production khi thực sự cần

Một số tình huống cần phân bố hoặc quan hệ dữ liệu gần thực tế. Trước khi dùng dữ liệu nguồn production, cần đánh giá:

1. Có thể tạo synthetic dataset đủ đại diện không?
2. Trường nào thật sự cần thiết?
3. Data owner và privacy/security owner có phê duyệt không?
4. Phương pháp masking có phù hợp và được kiểm chứng không?
5. Có thể giảm bản ghi, trường và khoảng thời gian không?
6. Môi trường đích có kiểm soát truy cập, mã hóa và retention phù hợp không?
7. Ai chịu trách nhiệm kiểm tra và xóa dataset?

Chỉ sử dụng dữ liệu nguồn khi có cơ sở và quy trình được phê duyệt. Không tự export production dump sang QA để tiết kiệm thời gian.

## 5. Phân biệt masking, anonymization, pseudonymization, tokenization và encryption

### 5.1. Data masking

**Data masking (che giấu dữ liệu)** là tập hợp kỹ thuật biến đổi hoặc thay thế dữ liệu để giảm việc lộ giá trị nhạy cảm, trong khi vẫn giữ các đặc tính cần thiết cho mục tiêu test.

Ví dụ email thật có thể được thay bằng user001@example.test. Số điện thoại có thể được thay bằng chuỗi test theo đúng định dạng mà validator cần kiểm tra.

Masking có thể là:

- Static masking trên bản sao dữ liệu.
- Dynamic masking khi hiển thị.
- Deterministic masking để cùng input cho cùng output.
- Random masking để thay giá trị mỗi lần.
- Partial masking để chỉ hiện một phần.
- Substitution, shuffling, redaction hoặc generalization.

Masking không tự động bảo đảm dữ liệu đã ẩn danh. Nếu còn bảng mapping hoặc dữ liệu khác có thể liên kết ngược, vẫn có rủi ro nhận diện.

### 5.2. Anonymization — Ẩn danh hóa

**Anonymization** là xử lý dữ liệu nhằm làm cho cá nhân không còn có thể được nhận diện một cách hợp lý trong bối cảnh sử dụng, kể cả khi xem xét các nguồn dữ liệu có thể kết hợp theo mô hình rủi ro phù hợp.

Ẩn danh hóa khó hơn việc xóa tên. Ví dụ, bỏ tên nhưng giữ email, số điện thoại, mã nhân viên hoặc tổ hợp timestamp/phòng họp hiếm vẫn có thể nhận diện một người.

Không nên tuyên bố dataset đã anonymized chỉ vì đã bỏ một vài trường trực tiếp nhận dạng. Cần đánh giá nguy cơ tái nhận diện từ các trường còn lại và nguồn dữ liệu phụ trợ.

### 5.3. Pseudonymization — Giả danh hóa

**Pseudonymization** thay định danh trực tiếp bằng mã giả, nhưng vẫn có thể liên kết lại với cá nhân thông qua thông tin bổ sung được giữ riêng.

Ví dụ Employee ID thật được thay bằng EMP-PSEUDO-014. Nếu tồn tại bảng mapping được bảo vệ, người có quyền truy cập mapping có thể liên kết mã giả về người thật.

Pseudonymization giảm việc hiển thị định danh trực tiếp, nhưng dữ liệu vẫn có thể là dữ liệu cá nhân hoặc nhạy cảm theo bối cảnh và chính sách áp dụng. Không coi mã giả là dữ liệu công khai.

### 5.4. Tokenization — Mã hóa thay thế bằng token

**Tokenization** thay giá trị nhạy cảm bằng token đại diện. Một hệ thống quản lý token có thể lưu mapping hoặc cơ chế tra cứu được kiểm soát.

Ví dụ mã nhân viên thật được thay bằng token TOK-8F31. Token chỉ có ý nghĩa trong hệ thống được thiết kế và không nên tự giải mã ngoài dịch vụ quản lý token.

Tokenization có thể hữu ích khi cần giữ khả năng liên kết dữ liệu mà không để giá trị gốc xuất hiện trong môi trường test. Cần bảo vệ token vault/mapping và kiểm soát ai được phép resolve token.

### 5.5. Encryption — Mã hóa

**Encryption** biến dữ liệu thành dạng không đọc được nếu không có khóa phù hợp. Mã hóa bảo vệ dữ liệu khi lưu hoặc truyền, nhưng người có quyền giải mã vẫn có thể nhìn thấy nội dung gốc.

Vì vậy:

- Encryption bảo vệ tính bí mật của dữ liệu ở một số trạng thái.
- Masking thay đổi cách dữ liệu xuất hiện trong dataset hoặc giao diện.
- Pseudonymization/tokenization thay định danh nhưng có thể giữ khả năng liên kết.
- Anonymization hướng tới giảm khả năng nhận diện cá nhân một cách không thể đảo ngược hợp lý trong bối cảnh.

Các kỹ thuật có thể được kết hợp, nhưng không thay thế nhau.

### 5.6. Bảng so sánh

| Kỹ thuật | Giá trị gốc còn khôi phục/liên kết được không? | Mục đích thường gặp | Lưu ý |
| --- | --- | --- | --- |
| Masking | Tùy phương pháp; có thể có hoặc không | Dùng dữ liệu ít nhạy cảm hơn cho test | Phải đánh giá dữ liệu phụ và mapping |
| Anonymization | Hướng tới không thể nhận diện hợp lý | Phân tích hoặc chia sẻ dữ liệu đã xử lý | Cần đánh giá tái nhận diện |
| Pseudonymization | Có thể liên kết qua thông tin bổ sung | Giữ liên kết record mà ẩn định danh trực tiếp | Bảo vệ bảng mapping |
| Tokenization | Có thể resolve qua token service/vault | Thay giá trị bằng token | Bảo vệ vault và quyền resolve |
| Encryption | Có thể giải mã bằng khóa | Bảo vệ dữ liệu lưu/truyền | Không ẩn nội dung khỏi người được cấp khóa |

## 6. Chọn kỹ thuật masking phù hợp

### 6.1. Substitution — Thay thế

Thay giá trị thật bằng giá trị tổng hợp có cùng kiểu hoặc đặc tính cần kiểm tra.

Ví dụ:

- Tên thật → tên tổng hợp.
- Email thật → tester017@example.test.
- Meeting title thật → Cuộc họp mẫu 017.
- Địa chỉ thật → địa chỉ test không thuộc cá nhân thật.

Cần tránh dùng email hoặc số điện thoại có thể thuộc người thật. Dùng domain và dải dữ liệu được dành riêng cho kiểm thử theo quy ước của tổ chức.

### 6.2. Redaction — Loại bỏ hoặc che hoàn toàn

Xóa hoặc thay nội dung bằng ký hiệu che:

- Password → [REDACTED].
- Access token → [SECRET_REMOVED].
- Nội dung cuộc họp → [PRIVATE_CONTENT].

Redaction phù hợp khi test không cần giá trị gốc. Nhưng nếu trường là bắt buộc, phải thay bằng giá trị test hợp lệ để không làm hỏng schema.

### 6.3. Partial masking — Che một phần

Chỉ hiển thị một phần giá trị:

- Email → u***@example.test.
- Số điện thoại → ******1234.
- Mã tài khoản → ****-****-0421.

Partial masking hữu ích cho UI hiển thị hoặc xác minh quy tắc che. Nó không đủ an toàn nếu phần còn lại vẫn có thể nhận diện trong dataset, log hoặc khi kết hợp với thông tin khác.

### 6.4. Shuffling — Hoán đổi giá trị

Hoán đổi giá trị giữa các bản ghi để giữ một số phân bố nhưng phá liên kết trực tiếp với chủ thể.

Ví dụ hoán đổi các giá trị phòng hoặc tên hiển thị giữa những record test.

Rủi ro: shuffling có thể tạo tổ hợp không hợp lệ hoặc làm mất quan hệ đúng. Cần kiểm tra constraint, foreign key và logic nghiệp vụ sau khi biến đổi.

### 6.5. Generalization — Tổng quát hóa

Giảm độ chi tiết:

- Timestamp chính xác → ngày hoặc giờ làm tròn.
- Tuổi cụ thể → nhóm tuổi.
- Địa điểm chi tiết → khu vực rộng.
- Giá trị hiếm → nhóm giá trị.

Generalization giảm khả năng nhận diện nhưng cũng giảm khả năng test các hành vi phụ thuộc độ chính xác. Chỉ áp dụng khi mức chi tiết còn lại đủ cho test objective.

### 6.6. Deterministic masking — Che giấu xác định

Cùng một giá trị đầu vào luôn tạo ra cùng giá trị thay thế theo cơ chế được thiết kế.

Ví dụ một Employee ID được ánh xạ nhất quán thành một test ID trong các bảng liên quan. Điều này giữ khả năng join và kiểm tra quan hệ.

Cần lưu ý:

- Giá trị đầu vào có miền nhỏ dễ bị dò nếu dùng phép băm không có bảo vệ phù hợp.
- Output cần không va chạm trong phạm vi cần thiết.
- Không tự thiết kế thuật toán mật mã.
- Nếu cần mapping ngược, bảo vệ mapping bằng quyền riêng biệt.
- Ghi version của thuật toán/config để tái tạo dữ liệu.

### 6.7. Random masking — Che giấu ngẫu nhiên

Giá trị thay thế thay đổi giữa các lần tạo hoặc giữa record.

Ưu điểm là giảm khả năng liên kết ổn định với dữ liệu nguồn. Nhược điểm là có thể phá tính nhất quán giữa các bảng, làm test khó tái tạo và gây khó khăn khi đối chiếu nhiều lần chạy.

Dùng random masking khi tính nhất quán xuyên record không phải mục tiêu hoặc khi có cơ chế giữ quan hệ riêng.

### 6.8. Chọn phương pháp theo test objective

| Mục tiêu test | Kỹ thuật có thể phù hợp | Điều cần giữ |
| --- | --- | --- |
| Validation email | Substitution | Cú pháp, domain test |
| Hiển thị số điện thoại | Partial masking hoặc synthetic | Format và độ dài |
| Join nhiều bảng | Deterministic substitution/tokenization | Khóa liên kết ổn định |
| Thống kê phân bố | Generalization hoặc synthetic | Phân bố cần thiết |
| Bảo vệ nội dung nhạy cảm trong log | Redaction | Cấu trúc log và correlation ID không nhạy cảm |
| Kiểm tra UI che trường | Dynamic masking | Quy tắc hiển thị theo role |
| Phân tích dữ liệu lớn | Synthetic hoặc anonymization được đánh giá | Tính đại diện và rủi ro tái nhận diện |

## 7. Static masking và dynamic masking

### 7.1. Static data masking

**Static masking** biến đổi dữ liệu trong bản sao hoặc dataset trước khi đưa vào môi trường kiểm thử. Giá trị gốc được thay hoặc loại bỏ trong bản dataset đích.

~~~mermaid
flowchart LR
    A["Nguồn được phê duyệt"] --> B["Chọn trường và bản ghi tối thiểu"]
    B --> C["Mask / transform trong vùng kiểm soát"]
    C --> D["Validate schema và quan hệ"]
    D --> E["Dataset đã xử lý"]
    E --> F["QA / Staging được phép"]
~~~

Ưu điểm:

- Dataset đích không cần chứa giá trị gốc.
- Phù hợp với môi trường có nhiều người dùng.
- Có thể kiểm tra trước khi cấp quyền sử dụng.
- Có thể lưu dataset đã mask theo version.

Giới hạn:

- Cần quản lý pipeline tạo dataset.
- Có thể làm thay đổi phân bố hoặc quan hệ.
- Nếu mask không triệt để, trường phụ vẫn có thể nhận diện.
- Phải kiểm tra dữ liệu sau biến đổi trước khi phân phối.

### 7.2. Dynamic data masking

**Dynamic masking** che hoặc biến đổi dữ liệu khi người dùng truy cập/hiển thị dựa trên role hoặc policy, trong khi dữ liệu gốc có thể vẫn nằm ở nguồn.

Ví dụ:

- Tester chỉ thấy a***@example.test.
- Data steward có quyền xem đầy đủ trong môi trường được kiểm soát.
- API trả trường đã che cho role thông thường.

Ưu điểm:

- Có thể áp dụng chính sách hiển thị theo vai trò.
- Không cần tạo nhiều bản sao cho mọi nhóm người dùng.
- Hữu ích cho một số giao diện quản trị hoặc truy vấn.

Giới hạn:

- Giá trị gốc vẫn tồn tại ở nguồn.
- Có thể bị lộ qua export, query khác, log, cache hoặc API không áp dụng masking.
- Không thay thế authorization, row-level/column-level security hoặc kiểm soát database.
- Cần kiểm thử mọi đường truy cập, không chỉ UI.

### 7.3. So sánh

| Góc nhìn | Static masking | Dynamic masking |
| --- | --- | --- |
| Thời điểm | Trước khi dataset được sử dụng | Khi truy cập hoặc hiển thị |
| Dataset đích | Chứa giá trị đã biến đổi | Có thể vẫn chứa giá trị gốc |
| Mục tiêu | Giảm dữ liệu nhạy cảm trong bản sao | Giới hạn giá trị hiển thị theo policy |
| Rủi ro chính | Mask không đủ hoặc phá tính toàn vẹn | Lộ qua đường truy cập không áp dụng mask |
| Kiểm tra | Pipeline, dữ liệu đích, quan hệ và tái nhận diện | Role, API, export, cache, query và bypass |

Không dùng dynamic masking làm lý do để cấp quyền đọc dữ liệu gốc cho mọi tài khoản test.

## 8. Giữ tính nhất quán và giá trị kiểm thử sau masking

### 8.1. Referential integrity — Toàn vẹn tham chiếu

Khi thay định danh, các bảng liên quan cần dùng mapping nhất quán.

Ví dụ:

- employee_id trong bảng Employees.
- organizer_id trong Bookings.
- attendee_id trong MeetingAttendees.
- actor_id trong AuditEvents.

Nếu mỗi bảng mask độc lập, cùng một người có thể trở thành các ID khác nhau, làm hỏng join hoặc tạo quan hệ giả.

### 8.2. Giữ unique constraint và foreign key

Sau khi mask, kiểm tra:

- Khóa chính không bị trùng.
- Unique key vẫn duy nhất.
- Foreign key vẫn tham chiếu được.
- Quan hệ một-nhiều và nhiều-nhiều còn hợp lệ.
- Không có orphan record.
- Tenant boundary được giữ.
- State transition vẫn có thể tái hiện.

### 8.3. Giữ đặc tính dữ liệu cần cho test

Masking cần giữ các thuộc tính liên quan đến test objective, ví dụ:

- Độ dài và định dạng chuỗi.
- Kiểu và miền giá trị.
- Phân bố giá trị.
- Tương quan giữa các trường.
- Tần suất trùng.
- Quan hệ thời gian.
- Trạng thái và lịch sử.
- Đặc tính Unicode hoặc locale.

Không cần giữ mọi đặc tính nếu chúng không liên quan. Ví dụ test UI che email chỉ cần format hợp lệ; test thống kê phân bố cần cân nhắc phân bố tổng thể.

### 8.4. Kiểm tra nguy cơ tái nhận diện

Một dataset có thể không chứa tên nhưng vẫn có các tổ hợp hiếm:

- Một vai trò duy nhất trong một phòng ban nhỏ.
- Timestamp chính xác kết hợp với phòng họp.
- Một chuỗi booking đặc biệt.
- Mã nhân viên đã được hash nhưng có miền giá trị nhỏ.
- Nội dung cuộc họp có tên dự án hoặc khách hàng.

Cần đánh giá cả tổ hợp trường và nguồn dữ liệu có thể liên kết, không chỉ từng cột riêng lẻ.

### 8.5. Kiểm tra chất lượng sau masking

Một pipeline masking nên có bước xác minh:

1. Schema và kiểu dữ liệu hợp lệ.
2. Unique/FK constraint không bị phá.
3. Quan hệ tenant và quyền không bị đảo.
4. Trường nhạy cảm không còn xuất hiện ngoài phạm vi.
5. Dataset không chứa secret hoặc token thật.
6. Test case đại diện vẫn chạy được.
7. Mapping/key không nằm cùng nơi với dataset nếu cần tách.
8. Báo cáo kiểm tra không in giá trị gốc.

## 9. Kiểm soát quyền truy cập theo nguyên tắc least privilege

### 9.1. Authentication và authorization

- **Authentication:** xác minh danh tính người dùng hoặc service.
- **Authorization:** quyết định danh tính đó được phép làm gì trên tài nguyên nào.

Đăng nhập thành công không có nghĩa được quyền đọc mọi dataset. Mỗi request tới dữ liệu cần được kiểm tra quyền phù hợp.

### 9.2. Role-based access control (RBAC)

RBAC gán quyền thông qua role.

Ví dụ role cho môi trường QA:

| Role | Quyền ví dụ |
| --- | --- |
| Test Viewer | Đọc dataset test được chỉ định |
| Test Engineer | Đọc/ghi schema test thuộc dự án |
| Data Steward | Tạo, mask và xác minh dataset |
| Test Automation | Gọi API và truy cập dữ liệu cần cho suite |
| Environment Admin | Quản trị môi trường theo phạm vi |
| Security Auditor | Xem audit/access log theo quyền |

Role cần được thiết kế theo công việc thực tế. Không cấp role admin chỉ vì người dùng cần chạy một query.

### 9.3. Attribute-based access control (ABAC)

ABAC quyết định quyền dựa trên thuộc tính:

- User/team.
- Project/module.
- Data classification.
- Environment.
- Tenant.
- Thời gian hoặc trạng thái phê duyệt.
- Thiết bị hoặc network context nếu policy yêu cầu.

Ví dụ: một tester chỉ được đọc dataset booking-qa của project A trên môi trường staging trong thời hạn assignment.

### 9.4. Scope và row/column-level access

Ngoài role, có thể giới hạn:

- **Scope:** API token chỉ có quyền booking:test:read.
- **Row-level security:** chỉ đọc record thuộc tenant được giao.
- **Column-level security:** không đọc cột email hoặc phone.
- **Schema-level permission:** chỉ truy cập schema QA.
- **Operation-level permission:** đọc được nhưng không export hoặc delete.

Cần kiểm thử cả đường truy cập trực tiếp và gián tiếp. Ẩn nút trên UI không đủ nếu API hoặc database vẫn cho phép thao tác.

### 9.5. Least privilege và separation of duties

Nguyên tắc:

- Cấp quyền nhỏ nhất đủ hoàn thành nhiệm vụ.
- Tách quyền tạo dataset, phê duyệt và sử dụng khi rủi ro yêu cầu.
- Không dùng tài khoản chung không truy vết được.
- Dùng service account riêng cho automation.
- Quyền admin có thời hạn và được kiểm soát.
- Thu hồi quyền khi hết assignment.
- Review định kỳ role và membership.

### 9.6. Quyền truy cập theo vòng đời

~~~mermaid
flowchart TD
    A["Yêu cầu truy cập"] --> B["Xác định mục đích và dataset"]
    B --> C["Data owner / approver xem xét"]
    C --> D{"Được phê duyệt?"}
    D -->|"Không"| E["Từ chối và ghi lý do"]
    D -->|"Có"| F["Cấp quyền tối thiểu, có thời hạn"]
    F --> G["Theo dõi và audit"]
    G --> H["Hết hạn / đổi nhiệm vụ"]
    H --> I["Thu hồi quyền và xác minh"]
~~~

## 10. Bảo vệ credential, secret và dữ liệu xác thực

### 10.1. Credential không phải test data thông thường

Không lưu password thật, private key, API key, access token hoặc recovery code trong:

- Source code hoặc repository.
- Test fixture công khai.
- File cấu hình được commit.
- Screenshot hoặc bug ticket.
- Log/trace.
- Spreadsheet chia sẻ.
- Dataset seed.
- Tài liệu hướng dẫn không được bảo vệ.

Dùng credential test được cấp riêng, có scope tối thiểu và thời hạn phù hợp.

### 10.2. Secret management

Sử dụng cơ chế quản lý secret được tổ chức phê duyệt:

- Secret store hoặc vault.
- Cấp phát runtime thay vì hard-code.
- Rotation và expiration.
- Access audit.
- Tách secret giữa environment.
- Thu hồi khi lộ hoặc hết nhu cầu.
- Không hiển thị secret trong output của pipeline.

Không tự xây kho secret hoặc cơ chế mã hóa riêng cho dự án nếu đã có nền tảng được quản trị.

### 10.3. Password trong test

Để kiểm tra đăng nhập, dùng tài khoản test với password riêng trong secret store hoặc cơ chế fixture an toàn. Không lấy password production hoặc hash password thật làm dữ liệu kiểm thử.

Password hash cũng là dữ liệu nhạy cảm. Không xuất hash thật vào môi trường mà người dùng không được phép truy cập.

### 10.4. Token và session

- Token phải có audience, scope và expiry phù hợp.
- Dùng token test riêng.
- Không ghi token đầy đủ vào log.
- Không tái sử dụng token giữa nhiều test nếu làm mất khả năng truy vết hoặc tăng phạm vi quyền.
- Thu hồi session khi kết thúc test nếu cần.
- Kiểm tra refresh/expiry bằng dữ liệu test.

## 11. Bảo vệ dữ liệu trong log, screenshot và báo cáo

### 11.1. Log có thể làm lộ dữ liệu

Log thường chứa:

- Request/response body.
- Email hoặc phone.
- Authorization header.
- Session ID.
- Search query.
- Tên cuộc họp.
- Stack trace với biến nhạy cảm.
- SQL parameter hoặc dữ liệu record.

Thiết kế logging nên loại bỏ hoặc mask trường nhạy cảm ngay tại điểm ghi. Không dựa vào việc “chỉ team kỹ thuật xem log”.

### 11.2. Correlation ID thay cho định danh nhạy cảm

Để nối các bước xử lý, dùng correlation ID hoặc test entity ID không chứa thông tin cá nhân. Tránh đưa email hoặc phone vào URL, trace name hay metric label.

### 11.3. Screenshot và video

Trước khi đính kèm:

- Kiểm tra email, phone, avatar và tên người thật.
- Ẩn nội dung cuộc họp và lịch riêng tư.
- Xóa token hoặc URL có query nhạy cảm.
- Kiểm tra notification và browser autofill.
- Dùng tài khoản/dataset test.
- Giữ nguyên bằng chứng cần thiết nhưng loại thông tin không liên quan.

Không sửa ảnh theo cách làm sai lệch lỗi cần chứng minh. Nếu cần che thông tin, ghi rõ vùng đã redacted.

### 11.4. Bug report và ticket

Chỉ đưa dữ liệu tối thiểu để tái hiện:

- Test account ID giả hoặc mã hóa phù hợp.
- Booking ID test.
- Request ID/correlation ID.
- Expected/actual.
- Log đã làm sạch.
- Steps và build.

Không đính kèm full database dump hoặc file export lớn nếu ticket chỉ cần vài record.

## 12. Lưu trữ, truyền tải, retention và xóa dữ liệu

### 12.1. Lưu trữ an toàn

Dataset cần được lưu ở vị trí được phê duyệt:

- Storage có kiểm soát truy cập.
- Encryption at rest theo policy.
- Backup có bảo vệ tương ứng.
- Quyền chia sẻ hạn chế.
- Không lưu trên thiết bị cá nhân hoặc thư mục công khai nếu không được phép.
- Phân biệt bản gốc, bản đang xử lý và bản đã mask.

### 12.2. Truyền tải dữ liệu

- Dùng kênh truyền được phê duyệt và mã hóa.
- Xác minh người nhận và quyền.
- Không gửi file nhạy cảm qua kênh chat/email không được phép.
- Không đưa dữ liệu vào public paste, issue tracker công khai hoặc dịch vụ bên ngoài chưa được duyệt.
- Dùng checksum hoặc kiểm tra toàn vẹn khi quy trình yêu cầu.
- Ghi nhận nguồn, người gửi/nhận và thời điểm.

### 12.3. Retention — Thời hạn lưu

Mỗi dataset cần có thời hạn hoặc trigger xóa:

- Kết thúc test campaign.
- Hết release support window.
- Hết assignment.
- Hết thời hạn được phê duyệt.
- Có yêu cầu xóa hoặc incident.

Không giữ dataset “phòng khi cần” vô thời hạn. Nếu cần giữ lại để tái hiện, xác định lý do, owner và thời hạn review.

### 12.4. Secure deletion — Xóa an toàn

Xóa dataset cần xét cả:

- Bản chính.
- Bản export/download.
- Temporary files.
- CI artifacts.
- Cache.
- Backup và snapshot theo retention policy.
- Mapping/token vault nếu hết mục đích.
- Credential và service account liên quan.

Một lệnh xóa file không nhất thiết xóa mọi bản sao hoặc backup. Theo quy trình tổ chức để xác nhận phạm vi xóa và ghi nhận kết quả.

## 13. Thiết kế quy trình tạo và cấp phát dataset

### 13.1. Luồng chuẩn bị dataset

~~~mermaid
flowchart TD
    A["Xác định mục tiêu test và trường cần dùng"] --> B["Phân loại dữ liệu và đánh giá rủi ro"]
    B --> C{"Synthetic data đủ dùng?"}
    C -->|"Có"| D["Tạo synthetic / seed data"]
    C -->|"Không"| E["Xin phê duyệt nguồn và phương pháp xử lý"]
    E --> F["Chọn bản ghi/trường tối thiểu"]
    F --> G["Mask / tokenize / transform trong vùng kiểm soát"]
    D --> H["Validate schema, quan hệ và privacy"]
    G --> H
    H --> I{"Kiểm tra đạt?"}
    I -->|"Không"| J["Sửa phương pháp và kiểm tra lại"]
    J --> H
    I -->|"Có"| K["Lưu dataset ở môi trường được phép"]
    K --> L["Cấp quyền tối thiểu, có thời hạn"]
    L --> M["Theo dõi, thu hồi quyền và cleanup"]
~~~

### 13.2. Data request record

Một yêu cầu dữ liệu nên nêu:

- Mục tiêu kiểm thử.
- Dataset và trường cần thiết.
- Phân loại dữ liệu.
- Môi trường sử dụng.
- Người/nhóm sử dụng.
- Thời gian cần quyền.
- Phương pháp tạo/mask.
- Owner và approver.
- Retention/cleanup.
- Bằng chứng cần lưu.

### 13.3. Kiểm tra trước khi phát hành dataset

- [ ] Dataset có đúng mục tiêu và phạm vi?
- [ ] Có thể dùng synthetic thay nguồn nhạy cảm?
- [ ] Data owner đã phê duyệt nếu cần?
- [ ] Trường nhạy cảm đã được xử lý?
- [ ] Không còn secret hoặc credential?
- [ ] Mapping/token vault được bảo vệ riêng?
- [ ] Quan hệ và constraint còn hợp lệ?
- [ ] Tính đại diện đủ cho test?
- [ ] Nguy cơ tái nhận diện đã được xem xét?
- [ ] Storage, access và retention đã cấu hình?
- [ ] Có người chịu trách nhiệm cleanup?

## 14. Kiểm thử chính các kiểm soát dữ liệu và quyền

### 14.1. Test masking completeness

Xác minh trường nhạy cảm đã được xử lý trên tất cả nơi có thể xuất hiện:

- Database tables/views.
- API response.
- Export/download.
- Log/trace.
- Cache/search index.
- Screenshot/test report.
- Backup và artifact pipeline.

Không chỉ kiểm tra một cột hoặc một UI.

### 14.2. Test role-based visibility

Tạo tài khoản theo role:

- Test Viewer.
- Test Engineer.
- Data Steward.
- Environment Admin.

Kiểm tra:

- Viewer chỉ đọc dataset được cấp.
- Engineer không đọc secret hoặc nguồn production.
- Data Steward chỉ dùng quyền quản lý dữ liệu trong phạm vi.
- Admin không vượt tenant hoặc project nếu policy giới hạn.
- Tài khoản hết hạn bị từ chối.
- User bị remove khỏi group mất quyền theo thời hạn yêu cầu.

### 14.3. Test direct access và bypass

Không chỉ kiểm tra giao diện. Thử các đường truy cập hợp lệ trong phạm vi được phép:

- Gọi API trực tiếp.
- Truy vấn endpoint export.
- Dùng URL hoặc object ID khác.
- Truy cập schema hoặc file storage.
- Dùng service account.
- Kiểm tra cache hoặc search API.

Mục tiêu là xác minh authorization được thực thi tại ranh giới phù hợp, không phụ thuộc việc UI ẩn nút.

### 14.4. Test tenant isolation

Với Tenant A và Tenant B:

- User A đọc record A: được phép theo policy.
- User A đọc record B: bị từ chối.
- User A sửa/export record B: bị từ chối.
- Query có filter tenant nhưng API không tin tenant ID do client tự gửi.
- Audit ghi nhận hành vi bị từ chối theo policy.

Kiểm tra side effect: request bị từ chối không được tạo bản sao, export file hoặc thay đổi dữ liệu.

### 14.5. Test access lifecycle

- Cấp quyền đúng scope.
- Thay đổi role.
- Hết hạn quyền.
- Thu hồi user khỏi group.
- Disable service account.
- Rotate secret.
- Kiểm tra session/token cũ không còn quyền nếu policy yêu cầu.

### 14.6. Test case mẫu: Viewer chỉ thấy email đã mask

**TC-DATA-MASK-ROLE-01 — Viewer không đọc email đầy đủ**

- **Mục tiêu:** xác minh role Viewer chỉ nhìn thấy giá trị đã che.
- **Test basis:** policy dữ liệu giả định DATA-PRIV-02.
- **Preconditions:** dataset QA có một record synthetic; Viewer và Data Steward là hai tài khoản riêng.
- **Steps:** đăng nhập Viewer → mở record → kiểm tra UI → gọi API đọc record theo quyền được phép → kiểm tra export nếu có.
- **Expected:** Viewer chỉ thấy email đã mask; không có endpoint hoặc export nào trả giá trị đầy đủ; Data Steward chỉ xem đầy đủ nếu policy cấp quyền và trong môi trường được phép.
- **Evidence:** role, response đã làm sạch, screenshot, audit và policy version.
- **Lưu ý:** không dùng email của người thật để chứng minh masking.

### 14.7. Test case mẫu: thu hồi quyền

**TC-DATA-ACCESS-REVOKE-02 — Người dùng mất quyền sau khi assignment kết thúc**

- **Preconditions:** Test Engineer có quyền đọc dataset booking-qa đến thời điểm hết hạn.
- **Steps:** xác minh truy cập trước expiry → kết thúc assignment/thu hồi quyền → dùng cùng tài khoản truy cập lại qua UI và API → kiểm tra audit.
- **Expected:** request sau khi quyền bị thu hồi bị từ chối; không trả dữ liệu trong cache hoặc export mới; sự kiện thu hồi được ghi theo policy.
- **Evidence:** access request IDs, timestamps, role membership trước/sau, audit.
- **Giới hạn:** kết quả chỉ hỗ trợ các đường truy cập và thời điểm đã kiểm tra.

## 15. Xử lý phát hiện và sự cố dữ liệu

### 15.1. Khi phát hiện dữ liệu thật trong môi trường test

- Dừng việc truy cập hoặc chia sẻ không cần thiết.
- Không copy sang nơi khác để “điều tra nhanh”.
- Giữ thông tin tối thiểu cần báo cáo theo quy trình.
- Thông báo data owner/security/privacy contact theo kênh được phê duyệt.
- Ghi môi trường, nguồn, loại dữ liệu và phạm vi đã biết mà không nhân bản dữ liệu.
- Làm theo hướng dẫn containment, cleanup và incident response.
- Không tự xóa evidence hoặc thay đổi nguồn khi chưa được hướng dẫn.

### 15.2. Khi masking không nhất quán

Ví dụ Employee ID ở bảng Employees đã mask thành EMP-001 nhưng Booking table vẫn chứa ID thật. Rủi ro:

- Có thể join ngược về người thật.
- Foreign key có thể không khớp.
- Một bảng có thể lộ định danh dù bảng khác đã xử lý.

Ghi finding, xác định các trường liên quan, ngừng phân phối dataset nếu có nguy cơ, sửa pipeline và chạy lại validation trước khi cấp quyền.

### 15.3. Khi quyền quá rộng

Nếu tester có thể đọc dataset ngoài phạm vi:

- Ghi role, resource, operation và evidence tối thiểu.
- Không tiếp tục truy cập dữ liệu ngoài phạm vi.
- Báo owner/security theo quy trình.
- Yêu cầu thu hẹp quyền và xác minh lại.
- Kiểm tra các service account hoặc nhóm tương tự nếu được giao.

### 15.4. Mẫu finding

**FIND-DATA-ACCESS-01 — API trả email chưa mask cho role Viewer**

- **Environment:** QA, build RC-X (giả định).
- **Role:** Test Viewer.
- **Resource:** record synthetic EMP-TEST-014.
- **Expected:** email được mask theo policy.
- **Actual:** endpoint detail trả trường email đầy đủ.
- **Evidence:** request ID, response đã xử lý an toàn, policy version, audit.
- **Impact:** dữ liệu nhạy cảm có thể lộ cho role không được phép.
- **Status:** cần triage theo quy trình bảo mật.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Dùng nguyên production dump | Mở rộng người và hệ thống có thể truy cập dữ liệu thật | Ưu tiên synthetic; nếu cần nguồn thật phải phê duyệt và xử lý |
| Chỉ xóa tên | Trường kết hợp vẫn có thể nhận diện | Đánh giá toàn bộ trường và khả năng liên kết |
| Coi pseudonymized là anonymous | Bỏ qua mapping và rủi ro tái nhận diện | Bảo vệ mapping và phân loại đúng |
| Dùng hash đơn giản cho ID dễ đoán | Có thể dò ngược bằng từ điển | Dùng tokenization hoặc cơ chế keyed được quản trị |
| Mask từng bảng độc lập | Hỏng FK/join hoặc lộ ID qua bảng khác | Mask nhất quán theo quan hệ |
| Chỉ che trên UI | API/export/log vẫn lộ | Kiểm tra mọi đường truy cập |
| Cấp quyền admin để tiện test | Tăng phạm vi rủi ro | RBAC/ABAC và least privilege |
| Dùng chung tài khoản | Không truy vết ai đã truy cập | Account cá nhân và service account riêng |
| Ghi token vào log | Credential có thể bị lộ | Redaction và secret management |
| Không đặt thời hạn dữ liệu | Dataset tồn tại lâu hơn mục đích | Retention và cleanup có owner |
| Chỉ xóa bản chính | Artifact, backup và cache còn bản sao | Xác định toàn bộ vòng đời và theo policy |
| Không test tenant isolation | Có thể đọc/ghi chéo tenant | Test UI, API, export và storage boundary |

## 17. Bài thực hành: chuẩn bị dataset đặt phòng an toàn

### 17.1. Tình huống

Nhóm cần kiểm thử các chức năng:

- Hiển thị tên, email và số điện thoại người tổ chức.
- Phân quyền Employee, Admin và Viewer.
- Đọc lịch booking theo tenant.
- Đồng bộ Calendar Provider.
- Xuất báo cáo lịch sử booking.
- Kiểm tra audit trail.

Dataset nguồn được đề xuất có tên nhân viên, email, phone, tenant, room, meeting title, attendee, booking time, status và actor ID. Chưa có phê duyệt cho việc dùng bản sao production.

**Nhiệm vụ:**

1. Phân loại các trường theo mức độ nhạy cảm.
2. Xác định trường tối thiểu cần cho từng mục tiêu test.
3. Đề xuất synthetic dataset thay cho nguồn thật.
4. Chọn masking cho email, phone, meeting title và actor ID.
5. Xác định trường cần deterministic mapping để giữ quan hệ.
6. Thiết kế role và scope cho Viewer, Engineer, Data Steward và Automation.
7. Viết test cho API/export để xác minh masking không bị bypass.
8. Thiết kế test tenant isolation.
9. Đề xuất retention, cleanup và evidence cần lưu.
10. Nêu hành động nếu phát hiện một token hoặc email thật trong log QA.

### 17.2. Gợi ý phương án

| Trường | Phương án | Lý do |
| --- | --- | --- |
| Employee name | Synthetic name | Không cần định danh thật |
| Email | userNNN@example.test | Giữ format và tránh gửi thật |
| Phone | Số test theo quy ước | Kiểm tra format mà không liên hệ cá nhân |
| Tenant ID | ID test riêng | Giữ tenant isolation |
| Meeting title | Nội dung tổng hợp | Không lộ chủ đề cuộc họp thật |
| Booking ID | ID test duy nhất | Truy vết test |
| Actor ID | Deterministic test mapping | Giữ liên kết audit nếu cần |
| Token | Secret runtime ngắn hạn | Không lưu trong dataset |

### 17.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Mỗi trường có phân loại và mục đích.
- Synthetic data được ưu tiên khi đủ dùng.
- Masking giữ quan hệ cần thiết nhưng không để lộ mapping.
- Quyền theo role, tenant, resource và thời hạn.
- API/export/log được kiểm tra, không chỉ UI.
- Có retention, cleanup và owner.
- Evidence không chứa secret hoặc dữ liệu thật không cần thiết.

## 18. Mẫu hồ sơ sử dụng trong dự án

### 18.1. Test data request

~~~text
Request ID:
Project / test objective:
Dataset / fields required:
Data classification:
Source (synthetic / approved transformed source):
Environment:
Users / roles:
Purpose and scope:
Masking / transformation:
Owner / approver:
Access start / expiry:
Retention / cleanup:
Evidence required:
~~~

### 18.2. Masking specification

~~~text
Dataset / version:
Source classification:
Field:
Purpose in test:
Transformation method:
Deterministic or random:
Relationship / key constraints:
Re-identification considerations:
Validation checks:
Mapping/key location and owner:
Approval:
~~~

### 18.3. Access request and review

~~~text
User / service account:
Project / environment:
Dataset / resource:
Role / scope:
Operations allowed:
Tenant / row / column restrictions:
Business justification:
Approver:
Grant time:
Expiry:
Review date:
Revocation evidence:
~~~

### 18.4. Dataset release checklist

~~~text
Dataset ID / version:
Purpose:
Synthetic or transformed source:
Classification review:
Masking validation:
Schema / referential integrity:
Secret scan:
Re-identification review:
Storage / encryption:
Access policy:
Retention / deletion date:
Owner:
Release approval:
~~~

### 18.5. Data cleanup record

~~~text
Dataset ID / version:
Cleanup trigger:
Primary storage:
Exports / temporary copies:
CI artifacts / cache:
Backup scope:
Mapping / token vault:
Credential revocation:
Deletion method / policy:
Verification evidence:
Owner / date:
Exceptions:
~~~

## 19. Tổng kết: dữ liệu hữu ích phải đi cùng kiểm soát phù hợp

Dữ liệu kiểm thử cần đủ đại diện để kiểm tra chức năng, nhưng việc sử dụng dữ liệu nhạy cảm phải được giới hạn theo mục đích, môi trường và quyền. Synthetic data thường là lựa chọn ưu tiên khi đáp ứng được test objective. Nếu cần xử lý nguồn dữ liệu thật, phải có căn cứ, phê duyệt, phương pháp masking được kiểm chứng và vòng đời được kiểm soát.

Hãy giữ sáu nguyên tắc:

1. **Biết dữ liệu nào nhạy cảm:** phân loại cả trường đơn lẻ và tổ hợp có thể nhận diện.
2. **Chỉ dùng dữ liệu cần thiết:** tối thiểu hóa trường, bản ghi, thời gian và người truy cập.
3. **Chọn kỹ thuật đúng:** phân biệt masking, anonymization, pseudonymization, tokenization và encryption.
4. **Giữ tính nhất quán:** kiểm tra khóa, quan hệ, phân bố và đặc tính cần cho test.
5. **Cấp quyền tối thiểu:** role, scope, tenant, thời hạn và audit rõ ràng.
6. **Quản lý toàn vòng đời:** tạo, mask, xác minh, lưu, chia sẻ, review, thu hồi và xóa.

Một dataset an toàn không chỉ là dataset đã thay tên. Nó cần được đánh giá theo khả năng nhận diện, quan hệ dữ liệu, đường truy cập và cách sử dụng thực tế. Mỗi kết luận về masking hoặc quyền truy cập phải có bằng chứng từ đúng các lớp liên quan và nêu rõ giới hạn còn lại.
