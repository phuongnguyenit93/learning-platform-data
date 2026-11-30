# Evidence access review

Rà soát quyền truy cập (access review) là hoạt động định kỳ xác nhận rằng mỗi người dùng, tài khoản dịch vụ và nhóm vận hành chỉ có những quyền cần thiết để thực hiện công việc. Với hệ thống lưu password hash, salt, pepper và dữ liệu xác thực, việc rà soát cần bao phủ cả database chính, bản sao lưu, công cụ quản trị, secret manager, KMS/HSM, pipeline triển khai và kho lưu bằng chứng tuân thủ.

Một danh sách quyền được xuất ra không tự chứng minh rằng quyền đã được xem xét. Bằng chứng rà soát cần cho thấy phạm vi hệ thống đã đầy đủ, danh tính và quyền được đối chiếu với nhu cầu công việc, người có thẩm quyền đã đưa ra quyết định, ngoại lệ có thời hạn và quyền thừa đã được thu hồi. Bằng chứng cũng cần đủ tin cậy để người kiểm tra độc lập có thể tái dựng ai đã xem xét điều gì, vào lúc nào và kết quả ra sao.

Trong module password hashing, access review có ý nghĩa trực tiếp đối với rủi ro dò đoán ngoại tuyến. Người có quyền đọc database có thể lấy password hash để thử đoán mật khẩu ngoài luồng đăng nhập. Người có quyền truy cập pepper hoặc khóa bảo vệ có thể làm suy yếu một lớp bảo vệ bổ sung. Người có quyền đọc backup hoặc snapshot có thể lấy dữ liệu từ một bản sao ít được giám sát hơn production. Vì vậy, rà soát phải xem xét quyền hiệu lực trên từng đường dữ liệu, không chỉ nhóm quyền trên ứng dụng.

Sau bài học, người học có thể:

- Xác định hệ thống, dữ liệu và danh tính phải đưa vào một đợt access review.
- Đánh giá quyền của người dùng, nhóm, service account, nhà cung cấp và tài khoản khẩn cấp.
- Thu thập bằng chứng đầy đủ, có nguồn gốc và có thể kiểm tra lại.
- Ghi nhận quyết định giữ, sửa, thu hồi hoặc chấp nhận ngoại lệ với lý do rõ ràng.
- Theo dõi remediation và xác minh quyền đã được thay đổi thực tế.
- Bảo vệ bằng chứng rà soát để chính hồ sơ tuân thủ không trở thành nguồn rò rỉ credential.

## 1. Access review kiểm soát rủi ro nào?

Access review trả lời câu hỏi: “Ai có thể truy cập tài sản này, quyền đó có còn cần thiết và ai đã xác nhận?”. Hoạt động này giúp phát hiện quyền tồn tại quá lâu sau khi nhân sự chuyển nhóm, tài khoản dịch vụ không còn chủ sở hữu, quyền quản trị được cấp rộng, quyền của nhà cung cấp chưa thu hồi hoặc một tài khoản có thể đọc dữ liệu xác thực mà không cần cho công việc.

Với password hashing, hậu quả của quyền truy cập phụ thuộc vào dữ liệu và khả năng kết hợp với các quyền khác:

| Tài sản | Quyền cần rà soát | Rủi ro nếu cấp quá rộng |
| --- | --- | --- |
| Database tài khoản | SELECT trên bảng users/credentials; quyền dump, export, backup; quyền quản trị schema | Lấy password hash, salt, metadata xác thực hoặc dữ liệu cá nhân để dò đoán ngoại tuyến |
| Read replica và kho phân tích | Quyền đọc replica, data lake, bảng staging và dataset báo cáo | Bản sao có thể chứa cùng dữ liệu nhạy cảm nhưng có kiểm soát yếu hơn |
| Backup, snapshot, object storage | Quyền liệt kê, đọc, tải xuống, chia sẻ, tạo snapshot và đổi policy | Trích xuất toàn bộ database qua đường sao lưu |
| Secret manager | Quyền đọc, ghi, tạo phiên bản, xóa và cấp quyền cho secret | Lộ pepper, API key hoặc credential dịch vụ |
| KMS/HSM | Quyền dùng khóa, giải mã, ký, thay đổi policy, quản trị key | Có thể mở dữ liệu được mã hóa hoặc làm thay đổi khả năng bảo vệ secret |
| Hệ thống đăng nhập và quản trị | Quyền xem cấu hình xác thực, đổi chính sách, reset tài khoản, giả lập danh tính | Thay đổi cách xác minh mật khẩu hoặc chiếm quyền tài khoản |
| CI/CD và hệ thống vận hành | Quyền đọc biến môi trường, secret pipeline, triển khai mã và chạy migration | Lấy secret hoặc triển khai mã để trích xuất dữ liệu |
| Kho bằng chứng tuân thủ | Quyền đọc, tải, sửa, xóa và chia sẻ báo cáo, log, ảnh chụp cấu hình | Tiết lộ dữ liệu nhạy cảm trong bằng chứng hoặc sửa hồ sơ đã được phê duyệt |

Không phải quyền nào cũng có cùng mức rủi ro. Quyền đọc một dashboard tổng hợp khác với quyền đọc trực tiếp bảng credentials. Quyền sử dụng khóa cho một tác vụ xác định khác với quyền quản trị policy của khóa. Access review cần ghi rõ hành động có thể thực hiện, tài sản bị tác động và phạm vi dữ liệu mà hành động đó mở ra.

### Access review khác gì với audit log?

Audit log ghi lại sự kiện đã xảy ra, chẳng hạn một principal đọc bảng, tải object hoặc thay đổi quyền. Access review xem xét quyền có thể sử dụng, lý do cần quyền và quyết định của người chịu trách nhiệm. Hai hoạt động bổ sung cho nhau:

- Access review có thể phát hiện một tài khoản vẫn có quyền đọc database dù chưa từng sử dụng quyền đó.
- Audit log có thể cho thấy một tài khoản có quyền hợp lệ nhưng đã sử dụng quyền vào thời điểm, nguồn hoặc khối lượng bất thường.
- Khi kết hợp, người rà soát có thể so sánh quyền được cấp với hành vi thực tế và tìm quyền thừa hoặc cách sử dụng đáng ngờ.

“Không thấy sự kiện sử dụng” không tự động có nghĩa quyền có thể bị bỏ qua. Quyền chưa dùng vẫn có thể bị lạm dụng nếu tài khoản bị chiếm. Ngược lại, một tài khoản thường xuyên dùng quyền không chứng minh quyền đó vẫn phù hợp với nhiệm vụ hiện tại.

## 2. Xác định phạm vi và chu kỳ rà soát

Trước mỗi đợt rà soát, cần xác định mục tiêu, thời điểm chốt dữ liệu, tài sản, môi trường, loại danh tính và người chịu trách nhiệm phê duyệt. Phạm vi nên được xây dựng từ danh mục tài sản và luồng dữ liệu thực tế.

Đối với hệ thống xác thực, hãy lần theo dữ liệu từ lúc tạo tài khoản đến khi lưu trữ, xác minh, sao lưu và xóa:

1. Ứng dụng đăng ký hoặc đổi mật khẩu tạo password hash.
2. Database lưu hash, salt và metadata thuật toán.
3. Dịch vụ xác minh mật khẩu đọc bản ghi để kiểm tra đăng nhập.
4. Secret manager hoặc HSM giữ pepper nếu hệ thống có sử dụng.
5. Backup, snapshot và replica sao chép dữ liệu.
6. Pipeline phân tích, hỗ trợ và vận hành có thể truy cập một phần dữ liệu hoặc metadata.
7. Hệ thống giám sát và kho bằng chứng lưu lại cấu hình, log hoặc kết quả kiểm tra.

Từ sơ đồ này, lập danh sách các tài sản và danh tính có thể truy cập. Không chỉ rà soát quyền trực tiếp của người dùng; cần tính cả quyền được kế thừa từ group, role, policy, service principal, workload identity và quyền tạm thời.

Chu kỳ rà soát nên dựa trên mức độ nhạy cảm, thay đổi quyền và yêu cầu kiểm soát của tổ chức. Ví dụ:

| Phạm vi | Nhịp rà soát tham khảo | Sự kiện cần rà soát ngoài lịch |
| --- | --- | --- |
| Quyền quản trị database, secret manager, KMS/HSM | Hằng tháng hoặc theo chu kỳ ngắn do tổ chức quy định | Cấp quyền khẩn cấp, thay đổi quản trị viên, nghi ngờ lộ secret |
| Quyền đọc database và bảng credentials | Hằng quý hoặc thường xuyên hơn nếu dữ liệu/rủi ro cao | Thay đổi service account, di trú dữ liệu, sự cố truy cập |
| Backup, snapshot, object storage và replica | Hằng quý; kiểm tra policy sau thay đổi | Bucket đổi quyền, snapshot mới, phát hiện chia sẻ ngoài dự kiến |
| CI/CD, pipeline và workload identity | Hằng quý và sau thay đổi lớn | Thêm runner, thay đổi deployment role, secret mới |
| Kho bằng chứng tuân thủ | Hằng quý hoặc theo chu kỳ bảo đảm hồ sơ | Thay đổi người kiểm toán, yêu cầu chia sẻ hồ sơ, phát hiện sửa/xóa |

Đây là nhịp tham khảo để thiết kế quy trình. Tổ chức cần điều chỉnh theo phân loại dữ liệu, mô hình vận hành, yêu cầu hợp đồng và quy định áp dụng. Một số thay đổi phải được xử lý ngay khi phát sinh, không chờ đến kỳ rà soát tiếp theo.

## 3. Xác định đầy đủ danh tính và quyền hiệu lực

Một access review đáng tin cậy bắt đầu từ population đầy đủ: toàn bộ danh tính và quyền trong phạm vi tại thời điểm chốt. Nếu danh sách xuất ra bỏ sót role kế thừa, tài khoản cũ hoặc quyền qua nhà cung cấp, người phê duyệt không thể đưa ra kết luận đầy đủ.

### Các nhóm danh tính cần đưa vào

- **Nhân viên:** tài khoản người dùng, quản trị viên, hỗ trợ khách hàng, DBA, kỹ sư bảo mật và người vận hành.
- **Service account:** tài khoản ứng dụng, tác vụ backup, migration, báo cáo, giám sát và tích hợp.
- **Workload identity:** danh tính của container, máy ảo, function, runner CI/CD hoặc workload trên nền tảng cloud.
- **Nhà cung cấp và bên thứ ba:** tài khoản hỗ trợ, tư vấn, vận hành thuê ngoài và tài khoản truy cập từ xa.
- **Tài khoản khẩn cấp:** break-glass account, tài khoản quản trị dự phòng và quyền nâng cấp tạm thời.
- **Danh tính kỹ thuật khác:** role liên kết, group đồng bộ, token tự động, credential của hệ thống và tài khoản không tương tác.

Với từng danh tính, thu thập các thuộc tính phù hợp: định danh duy nhất, loại tài khoản, owner, đơn vị hoặc workload, trạng thái hoạt động, ngày tạo, ngày hết hạn, lần đăng nhập hoặc sử dụng gần nhất, nguồn cấp quyền và người phê duyệt. Không dựa vào tên hiển thị vì tên có thể thay đổi hoặc trùng nhau.

### Quyền trực tiếp, quyền kế thừa và quyền tạm thời

Đối chiếu cả:

- Quyền gán trực tiếp cho người dùng hoặc service account.
- Quyền qua group, role, nested group và policy.
- Quyền quản trị có thể cấp thêm quyền khác.
- Quyền impersonation, assume role hoặc delegate.
- Quyền tạm thời được cấp qua quy trình just-in-time.
- Quyền truy cập dữ liệu qua API, console, pipeline hoặc bản sao.

Một người có thể không có quyền SELECT trực tiếp trên database nhưng vẫn có quyền assume role của dịch vụ backup. Một kỹ sư có thể không đọc được secret trực tiếp nhưng có quyền sửa pipeline để in secret ra log. Cần xem xét đường đi thực tế để đánh giá quyền hiệu lực.

### Đọc quyền cùng với hoạt động thực tế

Lịch sử sử dụng là ngữ cảnh hữu ích. Có thể thu thập thời điểm hoạt động gần nhất, loại hành động, nguồn kết nối, số lần sử dụng và tài sản được truy cập. Dùng dữ liệu này để đặt câu hỏi với owner:

- Quyền này phục vụ chức năng nào?
- Công việc hiện tại có còn cần quyền đó không?
- Có thể thay quyền rộng bằng quyền hẹp theo bảng, hành động hoặc thời gian không?
- Tài khoản có còn được sử dụng bởi workload đang hoạt động không?
- Có cách nào xác thực owner và mục đích của tài khoản dịch vụ?

Không sử dụng “last used” làm tiêu chí duy nhất. Một tài khoản backup có thể chỉ chạy mỗi tháng; một tài khoản khẩn cấp có thể không được sử dụng trong nhiều tháng nhưng vẫn cần tồn tại với cơ chế bảo vệ đặc biệt. Các trường hợp này cần owner, lịch chạy hoặc điều kiện kích hoạt được ghi nhận.

## 4. Quy trình thực hiện một đợt access review

Một quy trình có thể chia thành các bước sau:

1. **Chốt phạm vi.** Ghi mục tiêu kiểm soát, hệ thống, tài sản, môi trường, khoảng thời gian, nhóm danh tính và người phê duyệt.
2. **Thu thập population.** Xuất danh sách danh tính, quyền trực tiếp, quyền kế thừa, quyền tạm thời và quan hệ owner từ nguồn có thẩm quyền.
3. **Kiểm tra độ đầy đủ.** Đối chiếu số lượng tài khoản, group, role và quyền với danh mục tài sản, IAM và cấu hình nền tảng. Giải thích các chênh lệch.
4. **Phân loại rủi ro.** Đánh dấu quyền quản trị, quyền đọc dữ liệu xác thực, quyền dùng khóa, quyền tải backup, quyền sửa log và quyền quản lý bằng chứng.
5. **Gửi cho owner có thẩm quyền.** Người quản lý dữ liệu hoặc hệ thống xác nhận nhu cầu nghiệp vụ; người quản lý danh tính hoặc bảo mật hỗ trợ đánh giá quyền kỹ thuật.
6. **Ghi quyết định.** Với mỗi quyền, chọn giữ nguyên, giảm phạm vi, thu hồi, chuyển owner hoặc chấp nhận ngoại lệ có thời hạn.
7. **Thực hiện remediation.** Tạo ticket cho quyền cần thay đổi, gắn người xử lý và thời hạn; các quyền rủi ro cao cần được ưu tiên.
8. **Xác minh sau thay đổi.** Kiểm tra cấu hình thực tế và thử xác nhận danh tính không còn thực hiện được hành động đã bị thu hồi.
9. **Đóng và lưu hồ sơ.** Lưu population ban đầu, quyết định, phê duyệt, ticket, bằng chứng hoàn thành, ngoại lệ và kết quả kiểm tra.

### Phân vai để quyết định có trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Chủ sở hữu hệ thống/dữ liệu | Xác nhận tài khoản và quyền có phục vụ nhu cầu nghiệp vụ không |
| Quản lý trực tiếp hoặc owner workload | Xác nhận nhân sự, nhiệm vụ và chủ sở hữu service account |
| IAM/DBA/Cloud administrator | Cung cấp dữ liệu quyền chính xác và thực hiện thay đổi đã được duyệt |
| Security hoặc compliance | Đặt tiêu chí rủi ro, kiểm tra tính đầy đủ và theo dõi ngoại lệ |
| Người rà soát độc lập | Kiểm tra quyết định, bằng chứng và remediation theo yêu cầu kiểm soát |

Người thực hiện thay đổi quyền không nên tự phê duyệt nhu cầu nghiệp vụ của chính quyền đó nếu có thể bố trí người độc lập. Với quyền đặc quyền, cần có cơ chế phê duyệt và kiểm tra tách biệt phù hợp với mô hình tổ chức.

## 5. Đánh giá quyền trong hệ thống password hashing

Không phải mọi người vận hành ứng dụng đều cần đọc password hash. Phân tích quyền theo từng thành phần giúp giảm khả năng một tài khoản bị chiếm có thể lấy toàn bộ dữ liệu xác thực.

### Database và bảng credentials

Rà soát:

- Ai có quyền SELECT trên bảng hoặc cột chứa password hash, salt và metadata?
- Ai có thể chạy dump, export, query hàng loạt hoặc tạo replica?
- Ai có quyền ALTER schema, tạo user, cấp role hoặc thay đổi audit?
- Ứng dụng có dùng principal riêng với quyền tối thiểu không?
- Tài khoản báo cáo hoặc hỗ trợ có thể đọc hash dù công việc không cần không?
- Quyền đọc có bị giới hạn theo database, schema, bảng, cột hoặc view không?

Một dịch vụ đăng nhập có thể cần truy xuất hash để xác minh mật khẩu. Tuy nhiên, tài khoản hỗ trợ khách hàng thường chỉ cần metadata tài khoản và trạng thái xác minh; nó không cần hiển thị hash. Các tác vụ báo cáo nên sử dụng dữ liệu đã loại bỏ hoặc che thông tin xác thực.

### Secret manager, pepper và KMS/HSM

Rà soát riêng quyền đọc và quyền quản trị. Người dùng có thể cần quyền gọi một thao tác xác minh qua dịch vụ mà không cần đọc giá trị pepper. Tách quyền sử dụng secret khỏi quyền xem, sửa, xuất hoặc xóa secret nếu nền tảng hỗ trợ.

Với KMS/HSM, xem xét:

- Ai có thể gọi thao tác decrypt hoặc unwrap?
- Ai có thể đổi key policy, cấp quyền hoặc tạo key mới?
- Ai có thể disable, schedule deletion hoặc thay đổi trạng thái khóa?
- Có principal nào vừa đọc database vừa dùng được khóa liên quan không?
- Quyền truy cập có bị giới hạn theo workload, key, môi trường và điều kiện mạng không?

Khi một danh tính có thể đọc database và truy cập pepper, mức rủi ro có thể cao hơn việc chỉ có một trong hai quyền. Hãy xem xét khả năng kết hợp quyền thay vì đánh giá từng permission riêng lẻ.

### Backup, snapshot và file export

Rà soát ai có thể tạo, đọc, tải, chia sẻ, xóa hoặc thay đổi retention của bản sao. Xác định owner cho mỗi tác vụ và đích lưu được phép. Bản backup thường chứa nhiều dữ liệu hơn ứng dụng cần cho một chức năng, do đó quyền đọc backup cần được xem xét như quyền đọc toàn bộ dữ liệu nguồn.

### CI/CD và quyền triển khai

Một pipeline có thể truy cập secret hoặc triển khai mã có quyền đọc database. Rà soát quyền của runner, repository environment, deployment role, người có quyền sửa pipeline và người có thể phê duyệt release. Nếu người sửa mã có thể thay đổi bước chạy để trích xuất secret, quyền triển khai cần được xem xét như một đường truy cập dữ liệu.

### Kho lưu bằng chứng tuân thủ

Evidence repository có thể chứa ảnh chụp IAM, log truy cập, danh sách tài khoản, cấu hình KMS, báo cáo sự cố hoặc metadata của database. Rà soát:

- Ai có thể xem và tải hồ sơ?
- Ai có thể thay thế, sửa hoặc xóa bằng chứng đã được phê duyệt?
- Ai có thể chia sẻ hồ sơ ra ngoài tổ chức?
- Quyền của kiểm toán viên hoặc nhà cung cấp có ngày hết hạn không?
- Có log cho việc truy cập và thay đổi hồ sơ không?

Không đưa password hash, pepper, session token, API key hoặc giá trị secret vào bộ bằng chứng chỉ để chứng minh kiểm soát tồn tại. Dùng cấu hình đã che giá trị, metadata, kết quả kiểm tra và tham chiếu đến hệ thống lưu secret an toàn.

## 6. Ghi quyết định, ngoại lệ và remediation

Mỗi quyền trong population cần có kết quả rõ ràng. Không để trạng thái trống hoặc ghi chung “đã xem” mà không nói quyền có được chấp nhận hay không.

Các quyết định thường dùng:

| Quyết định | Khi áp dụng | Hồ sơ cần lưu |
| --- | --- | --- |
| Giữ | Quyền cần thiết, owner xác nhận, phạm vi phù hợp | Lý do nghiệp vụ, người duyệt và ngày rà soát |
| Giảm quyền | Quyền có phần vượt quá nhu cầu | Quyền trước/sau và ticket thay đổi |
| Thu hồi | Tài khoản không còn cần hoặc quyền không được phép | Lý do, người duyệt, thời điểm thu hồi và kết quả xác minh |
| Chuyển owner | Service account hoặc tài sản không có owner đúng | Owner cũ/mới, trách nhiệm và xác nhận tiếp nhận |
| Ngoại lệ có thời hạn | Có nhu cầu tạm thời chưa thể đáp ứng bằng quyền chuẩn | Lý do, phạm vi, biện pháp bù, người phê duyệt, ngày hết hạn và điều kiện đóng |

Ngoại lệ cần cụ thể. Ví dụ “DBA cần quyền cao” không đủ; hồ sơ nên nêu thao tác cần thực hiện, database liên quan, khoảng thời gian, ticket công việc, người phê duyệt và cách giám sát. Quyền khẩn cấp cần được ghi nhận sau khi sử dụng và đưa vào đợt rà soát gần nhất.

Khi phát hiện tài khoản không có owner, cần tìm người chịu trách nhiệm cho workload hoặc dịch vụ trước khi giữ quyền lâu dài. Nếu chưa xác định được owner, đánh dấu rủi ro và chuyển xử lý theo quy trình của tổ chức. Không tự gán một cá nhân làm owner chỉ dựa trên tên tài khoản.

Remediation phải được theo dõi đến khi có bằng chứng. Một ticket ở trạng thái “Done” chưa chắc chứng minh quyền đã bị thu hồi. Xác minh từ nguồn cấu hình có thẩm quyền, thử hành động bị chặn bằng tài khoản kiểm thử phù hợp hoặc đối chiếu log sau thay đổi. Với quyền kế thừa, cần kiểm tra nguồn cấp quyền gốc; xóa một grant trực tiếp không loại bỏ quyền được cấp qua group.

## 7. Bộ bằng chứng access review có thể kiểm tra lại

Một bộ hồ sơ tốt cho phép người độc lập tái dựng toàn bộ quá trình. Tối thiểu nên có:

1. **Mục tiêu và tiêu chí:** kiểm soát được rà soát, phạm vi, chu kỳ, tiêu chí quyền phù hợp và người chịu trách nhiệm.
2. **Population tại thời điểm chốt:** danh sách tài sản, danh tính, quyền trực tiếp và quyền kế thừa; thời điểm xuất; hệ thống nguồn và người trích xuất.
3. **Kiểm tra độ đầy đủ:** đối chiếu với danh mục tài sản, IAM, database, cloud và các hệ thống liên quan; ghi chênh lệch và cách xử lý.
4. **Bản ghi quyết định:** danh tính, tài sản, permission, owner, kết quả giữ/sửa/thu hồi/ngoại lệ, lý do, người duyệt và thời điểm.
5. **Remediation:** ticket, người xử lý, thời hạn, trạng thái và bằng chứng quyền đã thay đổi.
6. **Xác minh độc lập:** kết quả kiểm tra sau thay đổi, người xác minh, phương pháp và ngày thực hiện.
7. **Ngoại lệ:** phạm vi, lý do, biện pháp bù, ngày hết hạn, người phê duyệt và trạng thái theo dõi.
8. **Kết luận đợt rà soát:** số quyền/tài khoản đã xem, số quyết định, số remediation còn mở, rủi ro tồn đọng và phê duyệt đóng đợt.

### Các thuộc tính của bằng chứng

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Tính đầy đủ | Population có bao gồm toàn bộ tài sản và quyền trong phạm vi không? |
| Tính chính xác | Dữ liệu có lấy từ nguồn có thẩm quyền và đúng thời điểm không? |
| Tính truy nguyên | Có xác định được ai trích xuất, ai xem xét, ai phê duyệt và ai thay đổi không? |
| Tính toàn vẹn | Có thể phát hiện hồ sơ bị sửa hoặc thay thế sau khi phê duyệt không? |
| Tính kịp thời | Rà soát và remediation có hoàn thành trong chu kỳ đã quy định không? |
| Tính phù hợp | Quyết định có gắn với nhu cầu công việc và rủi ro của tài sản không? |
| Tính bảo mật | Bằng chứng có tránh chứa secret hoặc dữ liệu nhạy cảm không cần thiết không? |

Một ảnh chụp màn hình có thể hữu ích để minh họa cấu hình, nhưng thường không đủ một mình. Ảnh có thể thiếu bộ lọc, thời điểm, tổng số bản ghi hoặc nguồn dữ liệu. Nên lưu bản xuất có metadata, truy vấn hoặc bộ lọc đã dùng, thông tin nguồn và ảnh chụp hỗ trợ khi cần.

### Bảo vệ tính toàn vẹn và chuỗi lưu giữ

Sau khi hoàn tất, lưu hồ sơ trong kho có kiểm soát quyền ghi và xóa. Ghi lại thời điểm, người tạo, nguồn, phiên bản và mã kiểm tra toàn vẹn của tệp nếu quy trình yêu cầu. Với hồ sơ quan trọng, dùng lưu trữ bất biến hoặc cơ chế versioning có audit để phát hiện sửa đổi. Quyền quản trị kho bằng chứng nên được tách khỏi người thực hiện access review khi có thể.

Không giữ bản dump database hoặc bản sao password hash trong kho bằng chứng chỉ vì chúng dễ chứng minh nội dung. Ưu tiên danh sách quyền đã che dữ liệu, báo cáo truy vấn, metadata và kết quả xác minh. Nếu một bằng chứng bắt buộc chứa dữ liệu nhạy cảm, cần giới hạn người đọc, mã hóa, thời hạn lưu giữ và quy trình hủy.

## 8. Ví dụ một access review cho dịch vụ xác thực

Giả sử một dịch vụ đăng nhập dùng Argon2id để lưu password hash. Hash và salt nằm trong database; pepper được giữ trong secret manager; backup được lưu ở object storage; pipeline CI/CD có quyền triển khai ứng dụng. Đợt rà soát phát hiện các quyền sau:

| Danh tính | Quyền hiện tại | Nhận định ban đầu | Quyết định |
| --- | --- | --- | --- |
| auth-service | Đọc các trường xác minh mật khẩu của tài khoản | Cần cho luồng đăng nhập; owner và workload đã xác định | Giữ, xác nhận giới hạn cột và môi trường |
| support-analyst | Đọc toàn bộ bảng users, gồm password hash | Không cần hash cho nhiệm vụ hỗ trợ | Thu hồi quyền đọc hash; chuyển sang view chỉ chứa trường hỗ trợ |
| backup-job | Đọc database và ghi backup vào bucket được chỉ định | Cần cho khôi phục; cần xác minh quyền tải và xóa | Giữ quyền tối thiểu, giới hạn đích và rà soát log |
| ci-runner-prod | Triển khai auth-service và đọc một số secret runtime | Cần cho deployment; owner của runner cần xác nhận | Giữ có điều kiện, tách quyền đọc secret khỏi quyền sửa pipeline |
| old-report-user | Đọc database nhưng không có owner hoạt động | Không có nhu cầu được xác nhận | Thu hồi sau khi kiểm tra phụ thuộc và lưu bằng chứng |
| security-admin | Quản trị secret manager và key policy | Quyền đặc quyền cao | Giữ theo phê duyệt độc lập, MFA và giám sát hành động |

Nhóm rà soát thu thập population từ IAM, database grants, secret manager, object storage và pipeline. Họ đối chiếu số lượng principal với danh mục tài sản, xác định support-analyst có quyền đọc hash qua group kế thừa, và phát hiện old-report-user vẫn tồn tại dù báo cáo đã ngừng sử dụng.

Các quyết định được gửi cho owner dịch vụ và owner dữ liệu. DBA thu hồi grant đọc bảng credentials của nhóm hỗ trợ; IAM gỡ group cấp quyền cho tài khoản báo cáo cũ; nhóm CI/CD tách quyền sửa pipeline khỏi quyền truy cập secret runtime. Mỗi thay đổi có ticket và người xác minh.

Sau khi triển khai, người xác minh kiểm tra grant hiệu lực, xác nhận tài khoản hỗ trợ chỉ đọc view đã che dữ liệu, xác nhận principal cũ không thể truy cập database và thử truy cập secret bằng runner kiểm thử có quyền tương đương. Kết quả, thời gian, người thực hiện và nguồn kiểm tra được lưu cùng hồ sơ đợt rà soát.

Ví dụ này cho thấy một quyết định “giữ” cũng cần lý do và giới hạn rõ ràng. Quyền của auth-service là cần thiết cho xác minh mật khẩu, nhưng vẫn phải giới hạn ở các trường và hành động cần dùng. Quyền của CI runner có thể tạo đường truy cập gián tiếp tới secret, nên cần được xem xét cùng khả năng sửa pipeline.

## 9. Chỉ số theo dõi chất lượng access review

Các chỉ số giúp nhận biết quy trình có đang bao phủ đúng tài sản và xử lý quyền thừa kịp thời hay không:

- Tỷ lệ tài sản nhạy cảm trong danh mục đã được đưa vào review.
- Tỷ lệ danh tính và quyền trong population có owner được xác nhận.
- Tỷ lệ quyết định có người duyệt và lý do nghiệp vụ.
- Số quyền đọc database credentials, secret hoặc backup vượt nhu cầu.
- Số tài khoản dịch vụ không có owner hoặc không có ngày đánh giá lại.
- Số quyền đặc quyền được cấp tạm thời nhưng chưa hết hạn hoặc chưa thu hồi.
- Tỷ lệ remediation hoàn thành đúng hạn.
- Thời gian trung bình từ quyết định thu hồi đến xác minh quyền không còn hiệu lực.
- Số ngoại lệ quá hạn và số lần tái diễn cùng một phát hiện.
- Tỷ lệ bằng chứng có population, nguồn, thời điểm, phê duyệt và xác minh đầy đủ.

Không chỉ tối ưu tỷ lệ hoàn thành biểu mẫu. Một đợt review có thể đạt 100% phản hồi nhưng vẫn không phát hiện quyền thừa nếu owner chỉ bấm xác nhận hàng loạt. Có thể lấy mẫu các quyền nhạy cảm để kiểm tra lý do, so sánh quyền với nhiệm vụ thực tế và xác minh remediation độc lập.

## 10. Các lỗi thường gặp khi thu thập bằng chứng

- **Chỉ xuất danh sách group.** Quyền hiệu lực có thể đến từ role lồng nhau, policy, assume role hoặc quyền tạm thời.
- **Bỏ sót tài khoản dịch vụ.** Tài khoản không tương tác vẫn có thể đọc database, backup hoặc secret.
- **Dựa vào tên tài khoản để đoán owner.** Tên cũ hoặc tên mô tả không chứng minh người chịu trách nhiệm hiện tại.
- **Chỉ xem lần sử dụng gần nhất.** Quyền ít dùng nhưng có tác động cao vẫn cần được xem xét.
- **Để người cấp quyền tự phê duyệt.** Thiếu kiểm tra độc lập có thể khiến quyền đặc quyền không được đánh giá khách quan.
- **Ghi “đã review” nhưng không lưu quyết định.** Không thể xác định quyền nào được giữ, thu hồi hoặc chấp nhận ngoại lệ.
- **Đóng ticket mà không xác minh cấu hình.** Quyền kế thừa hoặc credential khác có thể vẫn cho phép truy cập.
- **Lưu nguyên password hash hoặc secret vào evidence repository.** Hồ sơ tuân thủ trở thành một bản sao dữ liệu nhạy cảm và mở thêm bề mặt tấn công.
- **Không theo dõi ngoại lệ hết hạn.** Quyền tạm thời có thể trở thành quyền vĩnh viễn nếu không có cơ chế nhắc và thu hồi.
- **Không kiểm tra tính đầy đủ của population.** Một báo cáo đẹp vẫn có thể bỏ sót hệ thống hoặc danh tính quan trọng.

## 11. Bài tập áp dụng

Một công ty rà soát quyền truy cập của hệ thống xác thực. Danh sách IAM có 24 danh tính, nhưng khi đối chiếu database, secret manager và object storage, nhóm phát hiện thêm 3 service account, 2 role được assume và 1 tài khoản nhà cung cấp. Một chuyên viên hỗ trợ có quyền đọc bảng users qua group kế thừa; một tài khoản backup không có owner hiện tại; một kỹ sư CI/CD có thể sửa pipeline và đọc secret runtime. Kho bằng chứng hiện chỉ lưu ảnh chụp màn hình danh sách IAM và trạng thái “Reviewed”.

Hãy đề xuất cách hoàn thiện đợt access review:

1. Population nào cần được bổ sung và làm thế nào xác minh danh sách đã đầy đủ?
2. Quyền nào cần được ưu tiên đánh giá? Hãy giải thích nguy cơ của từng đường truy cập.
3. Ai nên xác nhận nhu cầu nghiệp vụ và ai nên xác minh việc thu hồi?
4. Bằng chứng nào cần lưu để người kiểm tra độc lập có thể tái dựng quyết định?
5. Kho bằng chứng cần được bảo vệ ra sao để không chứa hoặc làm lộ credential?

**Gợi ý trả lời:** Bổ sung service account, role assume và tài khoản nhà cung cấp vào population; đối chiếu nguồn IAM, database grants, policy secret manager, quyền bucket và danh mục workload. Ưu tiên quyền đọc bảng users, quyền không có owner và khả năng sửa pipeline đồng thời đọc secret. Owner dữ liệu hoặc dịch vụ xác nhận nhu cầu; DBA/IAM thực hiện thay đổi; người độc lập kiểm tra grant và khả năng truy cập sau thay đổi. Hồ sơ cần có population có thời điểm, nguồn xuất, kiểm tra độ đầy đủ, quyết định theo từng quyền, owner, người duyệt, ticket và bằng chứng xác minh. Kho evidence cần phân quyền, audit, versioning hoặc lưu trữ bất biến phù hợp; chỉ lưu metadata và cấu hình đã che secret.

## 12. Checklist hoàn tất một đợt review

- [ ] Phạm vi tài sản, môi trường và chu kỳ được xác định.
- [ ] Population gồm người dùng, service account, workload identity, nhà cung cấp, role và quyền tạm thời.
- [ ] Quyền trực tiếp, kế thừa, đặc quyền và quyền gián tiếp đã được đối chiếu.
- [ ] Owner và nhu cầu nghiệp vụ được xác nhận.
- [ ] Mỗi quyền có quyết định và lý do.
- [ ] Ngoại lệ có người phê duyệt, biện pháp bù và ngày hết hạn.
- [ ] Remediation có người xử lý, thời hạn và ticket.
- [ ] Quyền sau thay đổi đã được xác minh từ nguồn có thẩm quyền.
- [ ] Bằng chứng có nguồn, thời điểm, population, phê duyệt và tính toàn vẹn.
- [ ] Kho bằng chứng không lưu secret hoặc dữ liệu xác thực không cần thiết.
- [ ] Rủi ro tồn đọng và hành động quá hạn đã được báo cáo cho owner.

Một đợt evidence access review hoàn chỉnh chứng minh được cả quyết định và kết quả: tổ chức biết ai có thể truy cập dữ liệu xác thực, lý do quyền đó tồn tại, ai đã phê duyệt và những quyền không còn phù hợp đã được xử lý. Khi hồ sơ đầy đủ, có thể truy nguyên và được bảo vệ đúng mức, access review trở thành một kiểm soát thực chất giúp giảm nguy cơ lộ password hash, pepper, token và các dữ liệu xác thực liên quan.
