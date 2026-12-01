# Chọn lịch sao lưu và thời hạn giữ bản theo RPO

Backup chỉ có ích khi tổ chức có thể khôi phục được dữ liệu về một thời điểm phù hợp với mức mất dữ liệu mà nghiệp vụ chấp nhận. Một lịch sao lưu mỗi ngày có thể đủ cho hệ thống báo cáo nội bộ, nhưng quá thưa đối với sổ giao dịch hoặc dữ liệu đơn hàng thay đổi liên tục. Ngược lại, sao lưu quá thường xuyên mà không kiểm tra khả năng restore có thể làm tăng chi phí, tải hệ thống và cảm giác an toàn sai lệch.

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa có thể chấp nhận được, được biểu diễn bằng khoảng thời gian giữa thời điểm xảy ra sự cố và điểm dữ liệu gần nhất có thể khôi phục. RPO giúp xác định tần suất tạo bản sao, độ trễ cho phép của log shipping hoặc replication, và thời hạn cần giữ các điểm khôi phục.

Khi thiết kế backup, cần kết hợp RPO với Recovery Time Objective (RTO), yêu cầu nghiệp vụ, tốc độ thay đổi dữ liệu, khả năng khôi phục của nền tảng và nghĩa vụ lưu giữ. Mục tiêu là tạo được các recovery point đáng tin cậy, giữ chúng đủ lâu và chứng minh rằng quy trình restore có thể hoàn thành trong thời gian cần thiết.

## 1. Phân biệt RPO và RTO

RPO và RTO trả lời hai câu hỏi khác nhau:

- **RPO:** tổ chức có thể chấp nhận mất dữ liệu của tối đa bao lâu?
- **RTO:** tổ chức có thể chấp nhận dịch vụ ngừng hoạt động trong bao lâu trước khi phải phục hồi?

Ví dụ, một dịch vụ có RPO 15 phút và RTO 2 giờ nghĩa là sau sự cố, điểm dữ liệu khôi phục không được cũ hơn quá 15 phút so với thời điểm sự cố theo cách đo đã thống nhất, và dịch vụ cần được phục hồi trong tối đa 2 giờ.

RPO không phải thời gian chạy một job backup. RTO cũng không chỉ là thời gian chép dữ liệu về. RTO có thể bao gồm phát hiện sự cố, quyết định phục hồi, cấp hạ tầng, lấy backup, áp dụng log, xác minh dữ liệu, khởi động dependency và mở lại traffic.

| Khái niệm | Nội dung | Ví dụ |
|---|---|---|
| RPO | Mức mất dữ liệu tối đa có thể chấp nhận | 15 phút |
| RTO | Thời gian tối đa để khôi phục dịch vụ | 2 giờ |
| Backup interval | Khoảng cách giữa các lần tạo recovery point | Mỗi 10 phút |
| Backup duration | Thời gian một lần sao lưu cần để hoàn tất | 4 phút |
| Recovery point age | Độ cũ của điểm dữ liệu gần nhất có thể phục hồi | 7 phút tại thời điểm sự cố |
| Retention | Khoảng thời gian giữ recovery point | 35 ngày |

Một hệ thống có thể đáp ứng RPO nhưng không đáp ứng RTO nếu restore quá lâu. Ngược lại, có thể khởi động dịch vụ nhanh từ một bản sao cũ nhưng vẫn vi phạm RPO vì mất quá nhiều dữ liệu mới.

## 2. Bắt đầu từ yêu cầu nghiệp vụ

Không nên chọn lịch backup chỉ dựa trên giới hạn mặc định của công cụ. Trước tiên cần xác định mức độ quan trọng của dữ liệu và hậu quả khi mất hoặc không thể truy cập dữ liệu.

Hãy trao đổi với Business Owner và Technical Owner để làm rõ:

1. Dữ liệu nào cần bảo vệ: giao dịch, đơn hàng, hồ sơ, cấu hình, file, log hay dữ liệu phân tích?
2. Dữ liệu thay đổi với tốc độ nào và có thể tái tạo từ nguồn khác không?
3. Mất 5 phút, 1 giờ hoặc 1 ngày dữ liệu sẽ gây tác động gì?
4. Có thời điểm cao điểm, batch window hoặc chu kỳ đối soát nào cần RPO chặt hơn không?
5. Có yêu cầu pháp lý, hợp đồng, kiểm toán hoặc thời hạn lưu giữ riêng không?
6. Ai có quyền quyết định mức mất dữ liệu chấp nhận được?
7. Khi restore, dịch vụ cần dữ liệu nhất quán tại một thời điểm hay có thể phục hồi từng phần?

Có thể phân loại dữ liệu theo mức độ quan trọng, nhưng không nên áp dụng một RPO chung cho mọi dữ liệu của dịch vụ. Database giao dịch, file đính kèm, cache và dữ liệu báo cáo có thể có khả năng tái tạo và yêu cầu khác nhau.

Ví dụ:

| Nhóm dữ liệu | Tác động khi mất | RPO tham khảo | Cách bảo vệ có thể cân nhắc |
|---|---|---:|---|
| Giao dịch tài chính | Cao, có thể gây sai lệch đối soát | Vài giây đến vài phút | Backup nền + transaction log/PITR và replication phù hợp |
| Đơn hàng và tồn kho | Cao, ảnh hưởng nghiệp vụ và khách hàng | 5–15 phút | Backup thường xuyên, log backup và kiểm tra consistency |
| Hồ sơ người dùng | Trung bình đến cao | 1 giờ | Backup định kỳ và PITR nếu nền tảng hỗ trợ |
| File đã tải lên | Phụ thuộc khả năng tải lại từ nguồn | 1–24 giờ | Object versioning, replication và backup độc lập |
| Dữ liệu phân tích có thể tái tạo | Thấp hơn nếu nguồn gốc còn nguyên | 24 giờ hoặc theo batch | Snapshot định kỳ và quy trình rebuild |
| Cache có thể tạo lại | Thấp | Có thể không yêu cầu backup | Rebuild từ nguồn dữ liệu chính |

Các giá trị trên chỉ là ví dụ để thảo luận. Business Owner cần xác nhận RPO theo tác động thực tế, hợp đồng và khả năng khôi phục.

## 3. Chọn tần suất sao lưu từ RPO

Với backup định kỳ, khoảng cách giữa các recovery point phải nhỏ hơn hoặc bằng mức mất dữ liệu cho phép. Trong thực tế, không nên đặt interval đúng bằng RPO mà không có khoảng dự phòng.

Ví dụ, nếu RPO là 60 phút, chạy backup mỗi 60 phút có thể không đủ vì:

- Job có thể bắt đầu trễ hoặc chạy lâu.
- Bản backup có thể chưa hoàn tất hoặc chưa được chuyển tới nơi lưu trữ an toàn.
- Có thể mất thêm thời gian phát hiện job thất bại.
- Bản backup mới có thể bị lỗi hoặc chưa được xác minh.
- Recovery point thực tế có thể cũ hơn thời điểm bắt đầu job.

Nên đặt khoảng backup ngắn hơn RPO để có margin. Chẳng hạn RPO 60 phút có thể dẫn tới lịch snapshot mỗi 30 phút, hoặc backup định kỳ kết hợp transaction log được chuyển liên tục. Interval cuối cùng cần được xác minh qua thời gian hoàn tất, độ trễ truyền và kết quả restore.

### Công thức lập kế hoạch sơ bộ

Với lịch backup định kỳ, có thể dùng quy tắc ban đầu:

**Backup interval + độ trễ hoàn tất/khả dụng + khoảng phát hiện lỗi** phải nằm trong RPO đã thống nhất.

Đây là cách lập kế hoạch thận trọng, không phải công thức thay thế việc đo recovery point thực tế. Với point-in-time recovery (PITR), cần đo độ trễ log capture, log shipping hoặc log ingest; điểm khôi phục gần nhất phụ thuộc vào log liên tục và khả năng replay, không chỉ thời điểm snapshot gần nhất.

Hãy theo dõi tuổi của recovery point gần nhất có thể restore, thay vì chỉ theo dõi thời điểm job bắt đầu.

## 4. Chọn phương pháp backup phù hợp

### Full backup

Full backup sao chép toàn bộ tập dữ liệu trong phạm vi đã chọn. Nó tạo điểm khôi phục độc lập và thường là nền tảng cho chuỗi incremental hoặc differential.

Ưu điểm:

- Dễ hiểu và thường dễ khôi phục hơn khi chỉ có một bản full.
- Có thể dùng làm baseline cho các bản sao tăng dần.
- Phù hợp với dữ liệu nhỏ hoặc lịch backup thưa.

Hạn chế:

- Tốn thời gian, băng thông và dung lượng.
- Có thể tạo tải đọc lớn lên hệ thống đang phục vụ.
- Thời gian hoàn tất tăng khi dữ liệu tăng.

### Incremental backup

Incremental backup chỉ lưu thay đổi kể từ lần backup trước đó, có thể là full hoặc incremental gần nhất tùy công cụ.

Ưu điểm:

- Dung lượng mỗi lần thường nhỏ hơn.
- Giảm tải truyền dữ liệu và thời gian sao lưu.
- Phù hợp với lịch backup thường xuyên.

Hạn chế:

- Restore có thể cần bản full và toàn bộ chuỗi incremental liên quan.
- Một mắt xích bị hỏng hoặc thiếu có thể ảnh hưởng khả năng phục hồi.
- Cần quản lý chain, metadata và thứ tự áp dụng.

### Differential backup

Differential backup lưu thay đổi kể từ lần full gần nhất. Các bản differential thường lớn dần cho tới lần full tiếp theo.

Ưu điểm:

- Restore thường cần bản full gần nhất và differential được chọn.
- Ít mắt xích hơn incremental chain.

Hạn chế:

- Dung lượng và thời gian backup có thể tăng dần trong chu kỳ.
- Có thể tốn tài nguyên hơn incremental khi gần cuối chu kỳ.

### Snapshot

Snapshot ghi nhận trạng thái của volume, filesystem hoặc tài nguyên tại một thời điểm theo cơ chế của nền tảng. Snapshot có thể nhanh và hữu ích cho khôi phục nhanh, nhưng thường phụ thuộc vào storage platform, account hoặc region chứa snapshot.

Snapshot không mặc nhiên là bản backup độc lập. Nếu snapshot nằm cùng hệ thống lưu trữ hoặc cùng quyền quản trị với dữ liệu nguồn, một lỗi diện rộng hoặc hành vi xóa độc hại có thể ảnh hưởng cả hai.

### Transaction log và point-in-time recovery

Database có thể lưu transaction log, write-ahead log hoặc binary log để phục hồi tới một thời điểm gần với sự cố sau khi áp dụng full/base backup. PITR hữu ích khi RPO cần ngắn hơn nhiều so với lịch full backup.

PITR yêu cầu chuỗi log liên tục, retention đủ dài và quy trình áp dụng đúng thứ tự. Nếu thiếu một đoạn log, điểm phục hồi có thể bị giới hạn ở thời điểm trước khoảng trống.

Không nên coi log shipping thành công là đủ. Cần theo dõi log generation, capture, transfer, ingest và replay lag.

## 5. Kết hợp full, incremental, snapshot và log backup

Một chiến lược thường kết hợp nhiều phương pháp để cân bằng RPO, RTO, chi phí và tải:

- Full backup tạo nền phục hồi theo chu kỳ.
- Incremental hoặc differential backup giảm lượng dữ liệu phải sao chép giữa các lần full.
- Transaction log backup/PITR cung cấp recovery point chi tiết hơn.
- Snapshot hỗ trợ khôi phục nhanh volume hoặc môi trường.
- Replica hoặc standby có thể giảm thời gian chuyển đổi, nhưng cần backup độc lập để xử lý lỗi logic hoặc xóa nhầm.

Ví dụ cho database giao dịch:

| Thành phần | Lịch mẫu | Mục đích |
|---|---|---|
| Full backup | Mỗi tuần | Tạo base recovery point |
| Incremental backup | Mỗi 6 giờ | Giảm lượng dữ liệu thay đổi cần lưu |
| Transaction log backup | Mỗi 5 phút hoặc liên tục theo nền tảng | Hỗ trợ PITR với RPO ngắn |
| Snapshot | Trước thay đổi lớn và theo lịch | Tăng tốc rollback/restore ở cấp volume |
| Restore test | Hàng tháng và sau thay đổi lớn | Kiểm tra chain và quy trình thực tế |

Đây là một ví dụ cấu trúc, không phải lịch mặc định. Database có thể cần full backup thường xuyên hơn, log backup liên tục hoặc snapshot khác tùy kích thước, throughput và tính năng của nền tảng.

## 6. Chọn lịch backup theo tốc độ thay đổi dữ liệu

RPO cần được xem cùng tốc độ dữ liệu thay đổi. Một hệ thống có hàng nghìn giao dịch mỗi phút có thể mất lượng dữ liệu đáng kể trong khoảng 15 phút, trong khi một hệ thống chỉ cập nhật vài lần mỗi ngày có thể chấp nhận lịch thưa hơn.

Các yếu tố cần xem:

- Số lần ghi và lượng dữ liệu thay đổi mỗi giây.
- Thời điểm có batch, import, settlement hoặc đồng bộ lớn.
- Tỷ lệ thay đổi dữ liệu theo ngày và theo mùa.
- Khả năng tạo lại dữ liệu từ hệ thống nguồn.
- Chi phí và thời gian lưu trữ các bản sao.
- Tải backup lên CPU, disk I/O, network và database.
- Thời gian cần để hoàn tất và xác minh bản backup.

Lịch nên tránh tạo tải đỉnh lên cùng thời điểm với batch hoặc maintenance. Nếu dữ liệu thay đổi nhiều vào cuối ngày, một snapshot buổi sáng có thể không phản ánh được trạng thái cần phục hồi sau khi batch hoàn tất.

Với hệ thống có workload biến động, có thể dùng lịch kết hợp: snapshot theo chu kỳ, log backup liên tục và backup bổ sung trước các thao tác thay đổi lớn như migration hoặc bulk import.

## 7. Thiết kế retention theo mục đích phục hồi

**Retention** là thời gian hoặc số lượng recovery point được giữ trước khi hết hạn và bị xóa theo policy. Retention cần đủ dài để:

- Khôi phục sau khi lỗi được phát hiện muộn.
- Quay lại thời điểm trước khi dữ liệu bị xóa hoặc sửa sai.
- Phục hồi sau ransomware hoặc hành vi phá hoại đã tồn tại một thời gian.
- Đáp ứng yêu cầu pháp lý, hợp đồng, kiểm toán và điều tra.
- Hỗ trợ đối soát hoặc tái tạo báo cáo trong phạm vi cho phép.

Không nên chọn retention chỉ dựa trên số ngày lưu backup của nhà cung cấp. Hãy xác định thời gian phát hiện lỗi tối đa, thời gian cần điều tra và các yêu cầu lưu giữ dữ liệu.

### Retention theo lớp thời gian

Một chính sách có thể giữ nhiều lớp recovery point:

| Lớp | Ví dụ giữ bản | Mục đích |
|---|---|---|
| Rất gần | Log mỗi 5 phút trong 3 ngày | Phục hồi sự cố mới và PITR |
| Ngắn hạn | Snapshot mỗi ngày trong 30 ngày | Khôi phục lỗi gần đây |
| Trung hạn | Bản tuần trong 12 tuần | Điều tra lỗi phát hiện muộn |
| Dài hạn | Bản tháng trong 12 tháng | Báo cáo, kiểm toán hoặc yêu cầu lưu giữ |

Các khoảng thời gian chỉ mang tính minh họa. Retention dài hạn cần được rà soát với quy định về dữ liệu cá nhân, nghĩa vụ lưu trữ và chính sách xóa dữ liệu. Không giữ dữ liệu vô thời hạn nếu tổ chức không có căn cứ hợp lệ.

### Mô hình GFS

Grandfather-Father-Son (GFS) là cách phân lớp retention:

- Son: bản sao thường xuyên, ví dụ hằng ngày.
- Father: bản sao theo tuần.
- Grandfather: bản sao theo tháng hoặc năm.

GFS giúp giữ các điểm khôi phục gần và xa với chi phí có thể dự báo. Tuy nhiên, số bản giữ và thời hạn phải được chọn theo RPO, khả năng phát hiện lỗi muộn và yêu cầu nghiệp vụ.

## 8. Tính retention cho chuỗi backup

Retention của bản full, incremental và transaction log cần được thiết kế cùng nhau. Không thể xóa một bản full nếu các recovery point còn hiệu lực phụ thuộc vào nó. Tương tự, không thể xóa log cần thiết để phục hồi tới một thời điểm vẫn nằm trong retention.

Trước khi xóa một bản sao, công cụ cần xác định:

- Recovery point nào phụ thuộc vào bản full hoặc incremental đó?
- Log nào cần thiết cho PITR trong khoảng thời gian còn giữ?
- Có bản sao độc lập khác đã xác minh hay không?
- Có legal hold hoặc yêu cầu điều tra đang áp dụng không?
- Có thể restore từ các bản còn lại sau khi xóa không?

Retention nên được quản lý bằng policy của backup catalog thay vì xóa thủ công từng file. Nếu chain bị thiếu, dashboard cần cảnh báo trước khi một recovery point không còn khả năng phục hồi.

## 9. Tính dung lượng và chi phí

Backup frequency và retention tác động trực tiếp tới dung lượng lưu trữ, băng thông và chi phí. Cần ước lượng cả dữ liệu gốc, thay đổi hằng ngày, metadata, bản sao ngoài site và các bản được giữ dài hạn.

Một mô hình ước lượng đơn giản:

**Dung lượng lưu trữ** ≈ số bản full × dung lượng full + tổng dung lượng incremental/differential + log + metadata + bản sao bổ sung.

Ví dụ, một database có full backup 2 TB, thay đổi trung bình 80 GB/ngày và giữ 30 ngày. Nếu lưu một full mỗi tuần cùng incremental hằng ngày, dung lượng thực tế phụ thuộc mức nén, deduplication, thay đổi block và cách nền tảng tính snapshot. Không nên lấy 80 GB × 30 rồi coi đó là dung lượng chính xác nếu có nhiều chain hoặc bản full.

Các yếu tố cần dự báo:

- Tăng trưởng dữ liệu nguồn.
- Tỷ lệ thay đổi block hoặc log phát sinh.
- Compression và deduplication thực tế.
- Số bản full và số chain đồng thời.
- Retention theo ngày/tuần/tháng.
- Số bản sao ngoài site hoặc immutable.
- Chi phí retrieval, restore, egress và request.
- Dung lượng tạm thời cần trong quá trình restore.

Nên đặt cảnh báo dung lượng và chi phí theo xu hướng. Một lịch backup có thể hoạt động trong vài tuần rồi thất bại khi dữ liệu tăng hoặc retention hết chu kỳ đầu tiên.

## 10. Bảo đảm backup nhất quán với ứng dụng

Một bản backup hoàn tất không đồng nghĩa dữ liệu bên trong nhất quán về nghiệp vụ. Nếu sao chép file database khi đang ghi mà không dùng cơ chế snapshot hoặc backup được hỗ trợ, bản sao có thể không thể phục hồi.

Các mức nhất quán thường gặp:

- **Crash-consistent:** tương tự trạng thái sau khi máy bị tắt đột ngột; filesystem hoặc database cần cơ chế recovery để đưa dữ liệu về trạng thái hợp lệ.
- **Application-consistent:** ứng dụng hoặc database được phối hợp để đảm bảo dữ liệu được flush/quiesce theo cách hỗ trợ phục hồi.
- **Transaction-consistent:** điểm backup tương ứng với một trạng thái transaction có thể phục hồi theo semantics của hệ thống dữ liệu.

Với database, nên dùng công cụ backup native hoặc snapshot có tích hợp cơ chế freeze/quiesce và log phù hợp. Với ứng dụng nhiều thành phần, cần xác định thứ tự và thời điểm backup database, object storage, file và cấu hình để có thể khôi phục về trạng thái tương thích.

Ví dụ, database lưu metadata của file nhưng object storage chứa nội dung file. Nếu backup database sau khi file mới được ghi nhưng object storage snapshot được tạo trước đó, sau restore có thể tồn tại bản ghi trỏ tới file không có trong bản sao. Cần có cơ chế đồng bộ thời điểm, versioning hoặc quy trình kiểm tra tham chiếu sau restore.

## 11. Bảo vệ bản sao khỏi xóa nhầm và tấn công

Backup phải còn truy cập được khi môi trường production hoặc tài khoản quản trị chính bị xâm nhập.

Các nguyên tắc nên xem xét:

- Lưu bản sao ở failure domain, account, subscription hoặc region tách biệt.
- Dùng immutable storage, object lock hoặc retention lock nếu nền tảng hỗ trợ.
- Có bản offline hoặc air-gapped cho dữ liệu đặc biệt quan trọng khi phù hợp.
- Tách quyền tạo backup, xóa backup và restore.
- Dùng MFA hoặc approval cho thao tác phá hủy.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Quản lý encryption key độc lập, có backup và quy trình khôi phục key.
- Ghi audit log cho thao tác đọc, sửa retention, xóa và restore.
- Kiểm tra khả năng khôi phục khi credential hoặc control plane production không khả dụng.

Quy tắc 3-2-1-1-0 thường được dùng làm hướng dẫn: có ít nhất 3 bản dữ liệu, trên 2 loại phương tiện hoặc hệ thống lưu trữ, 1 bản ngoài site, 1 bản offline/immutable và 0 lỗi chưa được xác minh trong kiểm tra backup. Đây là nguyên tắc tham khảo; cần điều chỉnh theo kiến trúc, threat model và yêu cầu dịch vụ.

Replication không thay thế backup. Nếu dữ liệu bị xóa nhầm, mã hóa bởi ransomware hoặc ghi sai logic, thay đổi có thể được replicate sang replica gần như ngay lập tức. Backup có retention và khả năng chọn recovery point giúp quay lại trước thời điểm lỗi.

## 12. Quản lý encryption key cùng backup

Backup được mã hóa sẽ không thể restore nếu mất key hoặc không còn quyền giải mã. Vì vậy, key management là một dependency của recovery.

Cần xác định:

- Key nào mã hóa từng loại backup?
- Key được lưu ở đâu và ai sở hữu?
- Key rotation có ảnh hưởng tới khả năng giải mã bản cũ không?
- Có cần giữ version key cũ trong toàn bộ retention không?
- Làm sao khôi phục key nếu KMS hoặc identity provider chính gặp sự cố?
- Có bản sao an toàn của recovery material theo chính sách không?
- Quyền sử dụng key khi restore có được thử nghiệm không?

Không nên xóa hoặc vô hiệu hóa key chỉ vì key không còn dùng để mã hóa bản mới. Nếu các backup còn trong retention phụ thuộc vào key đó, việc xóa key có thể làm toàn bộ recovery point không thể sử dụng.

## 13. Theo dõi backup và cảnh báo

Backup job cần được giám sát như một dịch vụ production. Trạng thái job thành công chỉ là một tín hiệu; nhóm còn cần biết recovery point có thể sử dụng, có nằm ngoài site và có đáp ứng RPO hay không.

Các chỉ số nên theo dõi:

- Thời điểm backup gần nhất hoàn tất thành công.
- Tuổi recovery point gần nhất đã xác minh.
- Backup duration và xu hướng tăng thời gian.
- Dung lượng dữ liệu nguồn, dữ liệu thay đổi và dung lượng backup.
- Log capture/ship lag và PITR availability.
- Số job thất bại, bị bỏ lỡ hoặc đang chạy quá lâu.
- Tính toàn vẹn, checksum hoặc kết quả verification.
- Trạng thái replication sang vùng hoặc account khác.
- Số ngày còn lại trước khi retention xóa recovery point.
- Kết quả restore test gần nhất và thời gian phục hồi đo được.

Alert nên dựa trên RPO. Ví dụ, nếu RPO là 30 phút, cảnh báo sớm khi recovery point gần nhất đã xác minh cũ hơn 15 phút và cảnh báo nghiêm trọng khi tiến gần hoặc vượt 30 phút. Ngưỡng cụ thể cần tính tới thời gian backup và khả năng phục hồi.

Một job thành công nhưng bản sao không thể giải mã hoặc thiếu log trong chain không nên được tính là recovery point hợp lệ. Cần phân biệt “backup completed” với “recoverable point verified”.

## 14. Kiểm thử restore để chứng minh khả năng phục hồi

Backup chưa từng được restore thành công chỉ là giả định. Cần kiểm thử định kỳ để chứng minh dữ liệu, key, quyền truy cập, catalog, runbook và hạ tầng phục hồi đều hoạt động.

Các mức kiểm thử:

- **Integrity check:** kiểm tra metadata, checksum hoặc cấu trúc bản sao.
- **Sample restore:** phục hồi một tập dữ liệu hoặc một database nhỏ để xác nhận khả năng đọc.
- **Full restore:** phục hồi toàn bộ workload vào môi trường cô lập.
- **Point-in-time restore:** khôi phục về thời điểm cụ thể, bao gồm áp dụng transaction log.
- **Cross-region/account restore:** khôi phục từ bản sao ở failure domain khác.
- **Disaster recovery exercise:** phục hồi dịch vụ theo quy trình end-to-end và đo RTO/RPO thực tế.

Mỗi lần test nên ghi:

- Recovery point được chọn và tuổi của điểm dữ liệu.
- Bản full, incremental và log chain đã sử dụng.
- Thời gian bắt đầu, thời gian hoàn tất từng bước.
- Kết quả kiểm tra tính toàn vẹn và invariant nghiệp vụ.
- Các dependency hoặc key cần thiết.
- RTO và RPO thực tế.
- Lỗi gặp phải, thao tác thủ công và action item.

Restore test cần được thực hiện trong môi trường an toàn, có kiểm soát dữ liệu nhạy cảm. Nếu dữ liệu production được phục hồi vào môi trường test, cần có biện pháp masking, giới hạn truy cập và ngăn gửi email hoặc gọi API thật ngoài ý muốn.

## 15. Quy trình restore và thứ tự phụ thuộc

Restore không phải lúc nào cũng chỉ là khởi chạy một lệnh. Một ứng dụng có thể cần network, identity, secret manager, database, object storage, message broker và cấu hình trước khi nhận traffic.

Một trình tự tổng quát:

~~~mermaid
flowchart TD
    A[Declare recovery event and scope] --> B[Select recovery point]
    B --> C[Prepare isolated recovery environment]
    C --> D[Restore keys, config and infrastructure access]
    D --> E[Restore base backup]
    E --> F[Apply incremental and transaction logs]
    F --> G[Validate data and business invariants]
    G --> H[Restore application and dependencies]
    H --> I[Run smoke tests and verify SLI]
    I --> J[Approve traffic cutover]
    J --> K[Monitor and reconcile post-recovery]
~~~

Thứ tự thực tế phụ thuộc kiến trúc. Cần xác định rõ thành phần nào là prerequisite và cách truy cập chúng khi môi trường chính không hoạt động.

Trước khi mở traffic:

- Xác minh recovery point và thời điểm dữ liệu.
- Kiểm tra schema, số lượng bản ghi và invariant quan trọng.
- Kiểm tra account, credential, certificate và secret.
- Tắt hoặc cô lập scheduler/consumer có thể xử lý lại job cũ ngoài ý muốn.
- Xác định message nào cần replay và message nào phải bỏ qua.
- Kiểm tra endpoint, DNS và route để không ghi đồng thời vào hai môi trường.
- Có người phê duyệt cutover và kế hoạch quay lại nếu smoke test thất bại.

## 16. Ví dụ chọn lịch backup cho dịch vụ đơn hàng

Giả sử Order Service có database 1,5 TB, dữ liệu thay đổi đáng kể trong giờ làm việc và yêu cầu nghiệp vụ xác định:

- RPO tối đa 15 phút.
- RTO tối đa 2 giờ.
- Khôi phục dữ liệu giao dịch trong 30 ngày gần nhất.
- Giữ bản tuần trong 12 tuần để điều tra lỗi phát hiện muộn.

Một thiết kế ban đầu có thể:

| Thành phần | Lịch đề xuất để kiểm thử | Retention mẫu |
|---|---|---|
| Full database backup | Hằng tuần | 12 tuần |
| Incremental backup | Mỗi 6 giờ | Theo chain full cần thiết để bao phủ cửa sổ PITR 30 ngày |
| Transaction log/PITR | Mỗi 5 phút hoặc cơ chế gần liên tục | Ít nhất 37 ngày với full backup mỗi tuần |
| Snapshot trước migration | Trước mỗi migration lớn | Xóa sau khi qua thời hạn rollback đã phê duyệt |
| Restore test | Hằng tháng và sau thay đổi lớn | Lưu báo cáo theo chính sách kiểm toán |

Với RPO 15 phút, log backup 5 phút tạo khoảng dự phòng cho capture/transfer lag, nhưng chỉ khi log chain liên tục và điểm khôi phục thực tế được xác minh. Full và incremental tạo nền phục hồi; PITR cho phép chọn điểm gần sự cố hơn.

RTO 2 giờ cần được chứng minh bằng restore test với dung lượng và hạ tầng gần production. Nếu restore 1,5 TB mất 4 giờ, lịch backup có thể đáp ứng RPO nhưng kiến trúc vẫn chưa đáp ứng RTO. Nhóm có thể cần snapshot nhanh hơn, standby, parallel restore, storage phù hợp hoặc quy trình phục hồi tối ưu.

PITR 30 ngày với full backup mỗi tuần cần giữ log từ bản full gần nhất nằm trước mốc đầu cửa sổ 30 ngày; trong lịch minh họa này, khoảng giữ log có thể cần tới xấp xỉ 37 ngày. Incremental và log liên quan phải được giữ theo chain của bản full cần dùng. Không được xóa một log segment còn cần thiết chỉ vì đã quá 30 ngày kể từ lúc tạo nếu recovery chain đang phụ thuộc vào nó theo policy.

## 17. Những sai lầm thường gặp

- **Đặt backup interval bằng đúng RPO:** không có margin cho job trễ, lỗi hoặc thời gian chuyển bản sao.
- **Chỉ theo dõi job success:** không chứng minh recovery point có thể restore.
- **Nhầm replication với backup:** lỗi logic hoặc xóa nhầm có thể lan sang replica.
- **Không tính thời gian restore:** backup nhanh nhưng phục hồi chậm có thể vi phạm RTO.
- **Retention không gắn với yêu cầu:** giữ quá ngắn khiến không thể điều tra lỗi phát hiện muộn; giữ quá dài tạo chi phí và rủi ro dữ liệu.
- **Xóa bản full còn được chain sử dụng:** làm incremental hoặc log backup không thể phục hồi.
- **Không kiểm tra application consistency:** các thành phần được backup ở thời điểm không tương thích.
- **Không bảo vệ bản sao khỏi tài khoản production:** kẻ tấn công có thể xóa cả dữ liệu và backup.
- **Mất encryption key:** còn backup nhưng không thể giải mã.
- **Không diễn tập restore:** runbook, quyền, network hoặc dependency chỉ lộ lỗi khi có sự cố thật.
- **Không kiểm tra dữ liệu sau restore:** database mở được nhưng invariant nghiệp vụ có thể sai.
- **Không có owner cho cảnh báo backup:** job lỗi kéo dài mà không ai xử lý.

## 18. Đưa backup policy vào Operational Readiness Review

ORR cần kiểm tra backup policy có xuất phát từ RPO/RTO đã được nghiệp vụ phê duyệt và có bằng chứng thực tế hay không.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Business requirement | RPO/RTO do ai xác nhận và áp dụng cho dữ liệu nào? | Service profile, BIA hoặc quyết định Business Owner |
| Schedule | Interval có margin so với RPO không? | Backup policy, job schedule, recovery point age |
| Coverage | Database, file, object, config và metadata quan trọng đã được bảo vệ chưa? | Backup inventory và dependency map |
| Consistency | Bản sao có application/transaction consistency không? | Native backup procedure, quiesce/snapshot config, test |
| Retention | Full, incremental và log chain được giữ bao lâu? | Retention policy, lifecycle rule và dependency chain |
| Security | Backup có immutable/offsite, encryption và quyền tách biệt không? | Storage policy, IAM, audit log và key management |
| Monitoring | Ai nhận cảnh báo khi recovery point vượt ngưỡng RPO? | Dashboard, alert rule và notification test |
| Restore | Restore đã được thử với dữ liệu và dung lượng phù hợp chưa? | Restore report, integrity check, measured RTO/RPO |
| Recovery dependency | Có thể truy cập key, network, identity và config khi production lỗi không? | DR architecture, recovery runbook và exercise result |
| Governance | Ai duyệt ngoại lệ, retention và xóa bản sao? | Ownership, approval workflow và audit record |

Trước buổi review, Technical Owner nên chuẩn bị backup schedule, retention matrix, RPO/RTO đã được xác nhận, kết quả backup gần nhất, tuổi recovery point đã xác minh và báo cáo restore test. Người review cần kiểm tra cả khả năng giải mã, quyền truy cập và dependency của quy trình khôi phục.

Nếu chưa có restore test end-to-end, ORR cần ghi rõ giới hạn bằng chứng, biện pháp giảm thiểu tạm thời, owner và thời hạn diễn tập. Một lịch backup được cấu hình không đủ để kết luận dịch vụ đã sẵn sàng phục hồi.

## 19. Checklist chọn lịch và retention trước production

1. RPO và RTO được Business Owner cùng Technical Owner xác nhận cho từng nhóm dữ liệu quan trọng.
2. Backup interval ngắn hơn RPO đủ để có margin cho thời gian chạy, truyền và xác minh.
3. Theo dõi recovery point age và log/PITR lag, không chỉ thời điểm job bắt đầu.
4. Phương pháp full, incremental, differential, snapshot hoặc log backup phù hợp với dữ liệu và nền tảng.
5. Chuỗi backup được kiểm tra để bảo đảm không thiếu mắt xích cần thiết cho restore.
6. Retention phản ánh thời gian phát hiện lỗi, nhu cầu điều tra, nghĩa vụ lưu giữ và chính sách xóa dữ liệu.
7. Retention của full, incremental và log được quản lý cùng nhau.
8. Dung lượng, tăng trưởng, băng thông, retrieval và chi phí restore đã được ước lượng.
9. Backup nhất quán với ứng dụng và các thành phần dữ liệu liên quan.
10. Có bản sao ở failure domain khác và biện pháp immutable/offline phù hợp.
11. Encryption key được bảo vệ, có owner và có thể khôi phục trong tình huống DR.
12. Job failure, recovery point age, chain gap, storage capacity và key expiry có cảnh báo.
13. Đã thực hiện restore test, kiểm tra invariant và đo RTO/RPO thực tế.
14. Runbook có thứ tự restore, dependency, cutover, replay và reconciliation.
15. Owner, escalation và quyết định ORR được lưu cùng bằng chứng.

Lịch backup và retention chỉ thực sự phù hợp khi chúng tạo ra các điểm khôi phục còn sử dụng được trong khoảng thời gian mà nghiệp vụ chấp nhận. Gắn tần suất với RPO, retention với thời gian phát hiện lỗi và kiểm thử restore với RTO giúp nhóm chứng minh khả năng phục hồi thay vì chỉ chứng minh rằng một job sao lưu đã chạy.
