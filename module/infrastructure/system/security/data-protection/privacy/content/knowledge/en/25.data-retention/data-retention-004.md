# Thời hạn theo loại dữ liệu

Trong chương **Lưu trữ và thời hạn** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, thời hạn lưu giữ không nên được quyết định bằng một quy tắc chung như “giữ mọi thứ năm năm” hoặc “xóa toàn bộ khi người dùng ngừng đăng nhập”. Mỗi loại dữ liệu cá nhân có thể phục vụ **mục đích, hoạt động, nghĩa vụ và nhóm người nhận khác nhau**, vì vậy cần có chính sách xác định **giữ những gì, từ lúc nào, đến khi nào và xử lý ra sao khi hết nhu cầu**.

Trên nền tảng học tập, cùng một học viên có thể phát sinh hồ sơ tài khoản, tiến độ, bài làm, điểm số, chứng chỉ, ticket hỗ trợ, lịch sử lựa chọn quyền riêng tư, log bảo mật, bản xuất và dữ liệu suy diễn. Tổ chức có thể cần giữ một số **thông tin chứng chỉ** phục vụ xác minh theo mục đích hợp lệ, nhưng không vì thế được mặc định giữ **mọi lần nhấp, raw crash log, bài nộp nháp và screenshot hỗ trợ** cùng thời hạn.

**Thời hạn theo loại dữ liệu** là cách xây dựng và thực thi **retention schedule** theo nhóm dữ liệu, mục đích xử lý, điểm bắt đầu tính hạn, điều kiện giữ và hành động kết thúc. Một quy tắc đầy đủ phải trả lời **dữ liệu gì, của ai, cho mục đích nào, mốc tính nào, dựa trên quyết định nào, tồn tại ở đâu, ai có trách nhiệm và có bằng chứng xử lý ra sao**.

> **Nguyên tắc:** Chỉ giữ dữ liệu trong phạm vi và thời gian cần thiết cho mục đích hoặc nghĩa vụ hợp lệ đã xác định. Nhưng cũng không xóa máy móc những hồ sơ còn phải bảo toàn theo điều kiện hợp pháp. Phải **tách mục đích, tách phạm vi, ghi rõ ngoại lệ và có khả năng kiểm chứng**.

Bài kết nối nội dung dịch vụ **SECURITY_DATA_PROTECTION_PRIVACY**: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể, **Privacy by Design**, chia sẻ, lưu giữ/xóa và đánh giá tác động quyền riêng tư trong toàn vòng đời.

**Giới hạn pháp lý:** Không có một thời hạn số ngày/năm chung cho mọi tài khoản, điểm số, chứng chỉ, consent, DSAR, log hoặc bản sao. Quy tắc cụ thể phải do nhóm có thẩm quyền đối chiếu **luật, hợp đồng, ngành, mục đích, tranh chấp và chính sách hiện hành**. Các mốc giả định trong bài chỉ dùng để **minh họa cách tính và kiểm thử**, không phải yêu cầu pháp luật hay khuyến nghị thời hạn thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích retention period, retention schedule, trigger, archive, disposal, anonymization, pseudonymization và legal hold.
2. Phân biệt **thời hạn theo loại dữ liệu** với một lịch xóa toàn bộ database hoặc tài khoản.
3. Lập bảng theo **loại dữ liệu × mục đích × nguồn × trigger × quy tắc × hành động × owner**.
4. Xác định điểm bắt đầu tính hạn cho tài khoản, tiến độ, bài làm, chứng chỉ, ticket, log, consent, DSAR và AI.
5. Giải quyết trường hợp **một bản ghi phục vụ nhiều mục đích** hoặc có nghĩa vụ giữ hẹp.
6. Thiết kế trạng thái hold, hạn chế xử lý, xóa, archive và giảm độ nhận diện.
7. Kiểm soát dữ liệu trong **backup, replica, cache, data warehouse, bản export, nhà cung cấp và AI**.
8. Thiết kế tự động hóa TTL, retention metadata, scheduled purge và policy-as-code.
9. Viết acceptance criteria, Gherkin và kiểm thử đường lỗi, retry, restore, thay đổi chính sách.
10. Tạo bằng chứng về phạm vi xử lý và hỗ trợ quyền chủ thể mà không lưu thừa dữ liệu mới.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Retention period** | Khoảng giữ dữ liệu theo mục đích/nghĩa vụ cụ thể. | Giữ thông tin chứng nhận trong thời hạn được duyệt. |
| **Retention schedule** | Bảng quy tắc cho nhiều loại dữ liệu và hệ thống. | Lịch của học phần, tài khoản, hỗ trợ và bảo mật. |
| **Retention trigger** | Mốc/sự kiện làm bắt đầu cách tính hạn. | Đóng ticket, chấm điểm xong, kết thúc khóa. |
| **Retention expiry** | Thời điểm quy tắc giữ thông thường hết hiệu lực. | Ngày được tính theo schedule version. |
| **Active storage** | Dữ liệu phục vụ xử lý nghiệp vụ đang hoạt động. | Database khóa học. |
| **Archive** | Giữ trong khu vực ít truy cập, cho mục đích cụ thể. | Hồ sơ chứng cứ có quyền hẹp. |
| **Deletion** | Hành động xóa theo phạm vi hệ thống. | Purge bản export tạm. |
| **Secure disposal** | Hủy/xóa bằng phương pháp phù hợp với môi trường. | Xóa file, xử lý version và hủy bản in. |
| **Anonymization** | Biến đổi để không còn nhận diện theo tiêu chí áp dụng. | Kết quả tổng hợp đã được đánh giá. |
| **Pseudonymization** | Giảm định danh trực tiếp nhưng vẫn có thể liên kết. | Mã learner có bảng ánh xạ. |
| **Legal/preservation hold** | Tạm dừng hủy trong phạm vi có nghĩa vụ/căn cứ giữ. | Hồ sơ liên quan tranh chấp. |
| **Restriction of processing** | Giới hạn hoạt động xử lý trong điều kiện cụ thể. | Giữ để đối soát nhưng không dùng cho marketing. |

### 2.1. Archive không phải là xóa

Chuyển dữ liệu sang cold storage có thể giảm chi phí, nhưng thông tin vẫn **tồn tại và có thể khôi phục**. Archive vẫn cần mục đích, người xem, hạn giữ và điểm kết thúc.

### 2.2. Bút danh hóa không đồng nghĩa ẩn danh

Mã ổn định gắn với lịch sử học, khóa hiếm và thời gian có thể nhận diện lại cá nhân khi kết hợp nguồn khác. Không coi băm email là đủ để bỏ mọi quy tắc dữ liệu cá nhân.

### 2.3. Xóa có nhiều tầng

Ẩn khỏi UI, soft delete, xóa record, xóa object, làm mất khả năng giải mã, loại khỏi index, xử lý backup và thu hồi bản chia sẻ **là những hành động khác nhau**. Phải ghi đúng điều đã làm và phần chưa xử lý.

## 3. Vì sao không dùng một thời hạn cho tất cả?

**Giữ quá lâu:** Một hệ thống tiếp tục lưu mọi clickstream và bản nháp chỉ vì cần giữ chứng chỉ. Điều này mở rộng dữ liệu mà người dùng hoặc người tấn công có thể tiếp cận.

**Xóa quá sớm:** Một job xóa toàn bộ tài khoản có thể phá hủy hồ sơ đang thuộc nghĩa vụ giữ hợp lệ hoặc chứng cứ liên quan khiếu nại.

### 3.1. Rủi ro thực tế

- Không giải thích được vì sao giữ một trường.
- Khó trả lời DSAR hoặc xác định bản sao cần xóa/hạn chế.
- Dữ liệu suy diễn/AI hoặc logs bị giữ vô thời hạn.
- Bên nhận và vendor giữ lâu hơn mục đích gốc.
- Backup và restore làm hồi sinh dữ liệu đã xử lý.
- Dữ liệu nhạy cảm trong free text hoặc tệp đính kèm bị giữ dư.
- Giữ tất cả vì một legal hold chỉ liên quan vài hồ sơ.
- Xóa nhầm hồ sơ chứng nhận hoặc giao dịch còn nghĩa vụ giữ.
- Những thay đổi luật/hợp đồng không đến được job kỹ thuật.
- Không có bằng chứng về việc xử lý hết hạn.

### 3.2. Retention là đặc tính của sản phẩm

Khi thêm một trường hoặc tạo một event, nên biết **purpose, owner, retention class, trigger, downstream và deletion strategy** ngay từ thiết kế. Không đợi storage tăng đột biến mới quyết định.

## 4. Những chiều quyết định thời hạn

Một quyết định có thể phụ thuộc:

1. **Loại dữ liệu:** hồ sơ, bài làm, điểm, log, ticket, chứng chỉ.
2. **Mục đích:** vận hành khóa, chứng minh kết quả, hỗ trợ, bảo mật, marketing.
3. **Căn cứ xử lý hoặc nghĩa vụ giữ** theo luật/hợp đồng được đánh giá.
4. **Chủ thể:** học viên, người đại diện, trẻ em, nhân viên, đối tác.
5. **Mức độ nhạy cảm:** nội dung tự do, sức khỏe, định danh, suy diễn.
6. **Mốc bắt đầu:** thu, hoàn thành, kết thúc hợp đồng, đóng ticket.
7. **Phạm vi dữ liệu cần giữ:** toàn record hay một số trường.
8. **Hệ thống và bản sao:** database, object, log, backup, BI, vendor.
9. **Trạng thái quyền:** yêu cầu xóa, đính chính, hạn chế hoặc consent liên quan.
10. **Legal hold:** điều kiện, hồ sơ, người phê duyệt và ngày review.
11. **Địa điểm và bên nhận:** vùng cloud, bên xử lý phụ, chuyển xuyên biên giới.
12. **Cách xử lý khi hết hạn:** delete, archive có mục đích, anonymize hoặc review.
13. **Khả năng kiểm chứng:** policy version, job, log tối thiểu và kết quả đối soát.

**Một trường expires_at đơn lẻ không diễn đạt tất cả điều kiện.** Nó có thể là kết quả tính từ policy, nhưng hệ thống cần biết policy và trigger nào tạo ra giá trị đó.

## 5. Bản đồ dữ liệu để xây lịch lưu giữ

| Loại dữ liệu | Ví dụ | Mục đích cần xác định | Trigger thường phải xem |
| --- | --- | --- | --- |
| Hồ sơ tài khoản | Tên, email, mã tài khoản. | Xác thực và vận hành dịch vụ. | Đóng quan hệ tài khoản. |
| Quan hệ khóa/lớp | Ghi danh, phân công, vai trò. | Quản lý đào tạo và quyền. | Kết thúc lớp/học kỳ. |
| Tiến độ | Bài đã học, trạng thái hoàn thành. | Hướng dẫn và theo dõi học tập. | Hoàn thành/ngừng khóa. |
| Điểm | Kết quả, rubric, nhận xét. | Đánh giá và chứng nhận. | Chốt kết quả, kết thúc xem xét. |
| Bài nộp | Bản nháp, tệp gốc, video. | Chấm/feedback và giải quyết kháng nghị. | Nộp/chấm/khép quy trình. |
| Chứng chỉ | Mã, ngày cấp, trạng thái. | Cấp và xác minh chứng nhận. | Hết hiệu lực hoặc hết nghĩa vụ xác minh. |
| Ticket hỗ trợ | Nội dung, trao đổi, file. | Giải quyết vấn đề. | Đóng ticket/đóng vụ việc. |
| Lựa chọn/consent | Mục đích, trạng thái, phiên bản. | Quản lý điều kiện và bằng chứng. | Thay/rút lựa chọn, hết nghĩa vụ. |
| Privacy notice | Bản đã công bố và thay đổi. | Minh bạch và giải trình. | Ngừng dùng version và hết nhu cầu chứng minh. |
| Hồ sơ quyền | DSAR, xác minh, quyết định, delivery. | Xử lý quyền/giải trình. | Đóng yêu cầu và kết thúc nghĩa vụ. |
| Security logs | Sự kiện xác thực, IP, access. | Phát hiện/điều tra sự cố. | Sinh sự kiện, đóng điều tra. |
| Debug logs | Stack trace, request metadata. | Chẩn đoán, khắc phục lỗi. | Sinh log, hết nhu cầu debug. |
| Analytics | Clickstream, hành vi, cohort. | Thống kê/cải thiện sản phẩm. | Thu event, hết kỳ đo. |
| AI/ML | Prompt, embedding, feature, nhãn. | Hỗ trợ học tập, đánh giá mô hình. | Hết phiên/mục đích/model. |
| Bản export | CSV, PDF, file chuyển cho đối tác. | Đối soát/chia sẻ cụ thể. | Hoàn thành giao nhận/mục đích. |
| Backup/DR | Snapshot, replica. | Khả năng khôi phục. | Chu kỳ backup và restore policy. |
| Giao dịch | Chứng từ, trạng thái thanh toán. | Kế toán/nghĩa vụ hợp lệ. | Mốc giao dịch/kỳ theo luật. |
| Audit evidence | Phê duyệt, sự kiện xử lý, biên nhận. | Giải trình. | Sự kiện kết thúc và nghĩa vụ chứng minh. |

**Không dùng các trigger trong bảng làm chính sách được duyệt.** Từng tổ chức phải xác định thời hạn theo luật, mục đích, quan hệ và tài liệu thực tế.

## 6. Phân loại theo trường, không chỉ bảng

### 6.1. Cùng một bảng có nhiều loại dữ liệu

Bảng learner_profile có thể chứa email đăng nhập, ngôn ngữ, lựa chọn marketing, số điện thoại hỗ trợ và ghi chú đặc biệt. Nếu chúng có **mục đích khác**, có thể cần tách trường hoặc tách hệ thống để xử lý retention đúng.

### 6.2. Cùng tên trường ở nhiều bản sao

Email trong **tài khoản đăng nhập** khác email trong **bản xuất chiến dịch** và email trong **chứng từ giao dịch**. Không áp một hạn cho mọi bản chỉ vì cùng tên cột.

### 6.3. Dữ liệu free text và file

Nội dung ticket, bài luận và tệp có thể chứa dữ liệu nhạy cảm hoặc người thứ ba mà schema không dự báo. Lịch theo bảng vẫn cần **đánh giá nội dung, quyền và mục đích**.

### 6.4. Dữ liệu phái sinh

Những nhãn dự báo bỏ học, vector và profile hành vi không tự nằm ngoài retention vì được tạo bởi thuật toán. Cần nhận diện tính liên quan cá nhân và mục đích mới.

### 6.5. Không giữ toàn bộ bản gốc chỉ để lưu kết quả tối thiểu

Nếu cần xác minh trạng thái chứng chỉ, cân nhắc **một tập xác minh có phạm vi** thay vì giữ mọi log học tập cùng với nó.

## 7. Điểm bắt đầu tính hạn (trigger)

| Trigger | Ý nghĩa | Bẫy dễ gặp |
| --- | --- | --- |
| CreatedAt | Từ lúc tạo/thu record. | Mọi update không tự làm reset hạn. |
| LastActiveAt | Từ hoạt động hợp lệ cuối theo policy. | Email bot/cron không phải tương tác thực của user. |
| AccountClosedAt | Từ lúc đóng tài khoản/quan hệ. | Có dữ liệu cần giữ theo mục đích khác. |
| CourseEndedAt | Từ khi kết thúc khóa/kỳ. | Khác ngày cấp chứng chỉ. |
| AssessmentFinalizedAt | Từ khi điểm được chốt. | Cần quy tắc khi có kháng nghị. |
| TicketClosedAt | Từ khi ticket đóng thực. | Có reopen, ticket liên quan khác. |
| ConsentWithdrawnAt | Từ khi rút lựa chọn có liên quan. | Không ảnh hưởng mọi mục đích khác. |
| PurposeEndedAt | Từ khi mục đích cụ thể kết thúc. | Cần owner và tiêu chí rõ. |
| ContractTerminatedAt | Từ khi quan hệ hợp đồng chấm dứt. | Có thể còn chứng cứ hợp lệ. |
| IncidentClosedAt | Từ lúc kết thúc điều tra. | Legal hold có thể còn. |
| ExportCompletedAt | Từ khi hoàn thành tác vụ giao/đối soát. | Khác lúc tạo file hoặc gửi request. |

### 7.1. Không tự kéo dài vì có truy cập

Nhân viên đọc một bản log cũ không tự làm log có mục đích mới. Chính sách phải định nghĩa **sự kiện nào thật sự reset/đổi retention** để tránh lưu vô hạn.

### 7.2. Last active phải định nghĩa cụ thể

Đăng nhập, học một bài, thay email, bot gửi thông báo và tác vụ đồng bộ **không có cùng ý nghĩa**. Nếu dùng last activity, phải nêu nguồn event, actor, loại hoạt động và điều kiện hợp lệ.

### 7.3. Trigger có thể đến muộn

Event hoàn thành khóa có thể bị retry hoặc cập nhật hồi tố. Cần cơ chế **idempotency, version, đối soát và điều chỉnh ngày hết hạn có bằng chứng**.

### 7.4. Lịch, timezone và ngày đặc biệt

Dùng mốc có timezone, cách tính theo **ngày/tháng/năm lịch, năm nhuận, ngày cuối tháng và các quy định ngành khi áp dụng**. Không tự coi 30 ngày là một tháng trong mọi chính sách.

## 8. Xác định thời hạn từ mục đích và nghĩa vụ

Một khung quyết định là:

**Với mỗi dữ liệu và mục đích được phép:** chọn trigger có nguồn rõ → xác định quy tắc thời hạn được duyệt → kiểm tra ngoại lệ giữ hợp lệ → tính ngày xử lý → thực hiện đúng action và ghi bằng chứng tối thiểu.

### 8.1. Không đủ khi ghi “để sử dụng trong tương lai”

“Có thể hữu ích” chưa xác định **mục đích, trường dữ liệu, đối tượng cần và điểm kết thúc**. Người đề xuất cần mô tả kết quả nghiệp vụ cụ thể.

### 8.2. Nghĩa vụ giữ có phạm vi

Một nghĩa vụ giữ chứng từ giao dịch không tự buộc giữ bài nộp, raw clickstream, ảnh hồ sơ và log xác thực của cùng người. Phải **giữ đúng tập cần thiết**.

### 8.3. Retention và quyền sử dụng khác nhau

Dữ liệu giữ để chứng minh nghĩa vụ không tự được tiếp tục dùng cho **quảng cáo, profiling hoặc AI**. Có thể cần chuyển sang chế độ archive có phân quyền hẹp và cấm dùng cho mục đích khác.

### 8.4. Xung đột điều kiện không giải quyết bằng “max date” toàn bộ

Nếu bản ghi phục vụ nhiều mục đích, xác định **tập trường và quyền dùng cho từng mục đích**, cùng các nghĩa vụ giữ tương ứng. Không mặc định kéo dài toàn bộ payload chỉ bởi một nghĩa vụ hẹp.

## 9. Quy trình tạo retention schedule

1. **Inventory:** liệt kê dataset, trường, nguồn, bản sao, bên nhận và chủ sở hữu.
2. **Purpose mapping:** với từng nhóm, ghi mục đích và điều kiện xử lý.
3. **Legal/contract review:** xác minh nghĩa vụ giữ/ngoại lệ theo luật và bối cảnh.
4. **Classification:** xác định cá nhân/nhạy cảm, trẻ em, người thứ ba, suy diễn.
5. **Trigger:** chọn mốc và nguồn dữ liệu có thể kiểm chứng.
6. **Rule:** đặt thời hạn hoặc điều kiện review theo quyết định được duyệt.
7. **Action:** xóa, ẩn danh thực chất, giảm trường, archive có mục đích hoặc review.
8. **System coverage:** map tới database, logs, export, BI, vendor, backup.
9. **Holds/rights:** thiết kế ngoại lệ, hạn chế và xử lý yêu cầu quyền.
10. **Implementation:** policy version, job, storage lifecycle, permission.
11. **Test/reconciliation:** kiểm tra xóa đúng và giữ đúng.
12. **Change review:** rà soát khi mục đích, luật, dữ liệu hoặc hạ tầng đổi.

Không nên để một nhân viên tự điền retention vào spreadsheet rồi xem là quyết định đã đủ thẩm quyền. Cần **người phê duyệt, bằng chứng căn cứ và cách chuyển thành kiểm soát đang chạy**.

## 10. Hồ sơ tài khoản và định danh

Hồ sơ tài khoản có thể gồm **tên, email, mã tài khoản, trạng thái, thuộc tính hồ sơ và dữ liệu phục vụ xác thực**.

### 10.1. Tài khoản đang hoạt động

Giữ dữ liệu thực sự cần để cung cấp tài khoản và dịch vụ. Trường không còn dùng phải review **ngay cả khi account vẫn tồn tại**.

### 10.2. Đóng tài khoản

Đóng account có thể kích hoạt xử lý email, ảnh hồ sơ, session và dữ liệu đăng nhập theo các quy tắc riêng. Nhưng có thể tồn tại **chứng chỉ, giao dịch, tranh chấp hoặc bằng chứng hợp lệ** cần giữ hạn chế theo điều kiện riêng.

### 10.3. Authentication secrets có vòng đời khác

Password hash, recovery token, refresh token, session và thiết bị có các rủi ro và thời hạn riêng. Không mặc định giữ session cùng thời hạn tài khoản; **không lưu token đang hoạt động vào audit retention**.

### 10.4. Alias và định danh đổi theo thời gian

Email thay đổi, tài khoản hợp nhất hoặc học viên chuyển trường có thể gây lỗi mapping khi xóa. Cần identity mapping đáng tin và quyền truy cập hẹp, không dựa riêng vào tên/email chưa xác minh.

## 11. Ghi danh và tiến độ học tập

### 11.1. Phân loại bên trong tiến độ

- Quan hệ ghi danh và lớp.
- Trạng thái hoàn thành khóa.
- Từng lần xem bài.
- Thời lượng và sự kiện click.
- Điểm tiến độ và kỹ năng.
- Kết quả tổng hợp theo khóa.

### 11.2. Kết thúc khóa không có nghĩa giữ mọi clickstream

Tổ chức có thể cần giữ trạng thái hoàn thành phục vụ chứng nhận, nhưng **raw event từng thao tác** có thể hết nhu cầu trước. Hãy xác định trigger và hạn riêng.

### 11.3. Học viên bỏ dở

Nếu chỉ tính từ CourseCompletedAt, học viên rút khỏi khóa có thể không bao giờ có expiry. Cần thiết kế **course withdrawn, enrollment ended, abandoned theo chính sách rõ**, không tự giữ vô thời hạn.

### 11.4. Chuyển lớp và thay quyền

Dữ liệu lịch sử có thể cần lưu theo mục đích, nhưng giảng viên cũ **không tự còn quyền truy cập**. Retention phải đi với access control; còn lưu không có nghĩa cho mọi role xem.

### 11.5. Tổng hợp và nhóm nhỏ

Số liệu tổng hợp có thể được giữ với cách quản trị khác nếu thật sự không còn khả năng nhận diện. Nhưng nhóm quá nhỏ hoặc báo cáo chồng lặp có thể vẫn suy ra cá nhân.

## 12. Điểm, bài kiểm tra và bài nộp

| Nhóm | Dữ liệu | Câu hỏi về thời hạn |
| --- | --- | --- |
| Điểm chốt | Kết quả được công bố. | Cần giải trình/cấp chứng chỉ đến khi nào? |
| Lần làm thử | Câu trả lời nháp, lượt thử. | Hết nhu cầu phản hồi khi nào? |
| Bài nộp gốc | File, văn bản, video. | Có cần giữ sau chấm/kháng nghị không? |
| Rubric/feedback | Nhận xét chi tiết. | Cần hỗ trợ người học/giải quyết khiếu nại bao lâu? |
| Dữ liệu giám sát | IP, device, nếu có proctoring. | Mục đích và rủi ro riêng, trigger nào? |
| Kết quả suy diễn | Điểm AI, nhãn dự báo. | Có còn phục vụ mục đích đã đánh giá không? |

### 12.1. Bản nháp khác bản chính thức

Tự lưu nháp giúp người học tiếp tục làm bài; bản chính thức phục vụ đánh giá. Không tự kéo dài nháp theo hạn của chứng chỉ.

### 12.2. Khiếu nại/đính chính

Khi kết quả bị xem xét, có thể cần giữ **phạm vi hồ sơ liên quan** theo quy trình. Không kéo dài toàn bộ bài nộp của lớp chỉ vì một hồ sơ có tranh chấp.

### 12.3. Nội dung tự do chứa dữ liệu người khác

Bài luận có thể nhắc đến người thân hoặc học viên khác. Không tự coi mọi nội dung thuộc quyền và lịch giữ của riêng người nộp.

### 12.4. Sửa điểm không xóa lịch sử vô điều kiện

Có thể cần chứng minh điều chỉnh trong một phạm vi hợp lệ; nhưng cần giảm dữ liệu, phân quyền và thời hạn cho **audit of changes** thay vì giữ vô hạn mọi bản thô.

## 13. Chứng chỉ và xác nhận hoàn thành

### 13.1. Hồ sơ xác minh tối thiểu

Có thể gồm mã chứng chỉ, khóa, ngày cấp, trạng thái hợp lệ và thông tin định danh cần thiết. Nó không nhất thiết cần nội dung bài thi hoặc lịch sử click.

### 13.2. Bản ghi và file chứng chỉ khác nhau

Phân biệt **certificate record, PDF tạm để tải, bản nháp, bản in, mã tra cứu công khai, file gửi đối tác**. Mỗi loại có mục đích và khả năng kiểm soát riêng.

### 13.3. Chứng chỉ thu hồi

Đánh giá có cần giữ trạng thái thu hồi và bằng chứng hẹp để tránh xác minh nhầm. Không tự công bố thông tin riêng tư qua link tra cứu không hạn chế.

### 13.4. Bên nhận và bản chia sẻ

Một đối tác in chứng chỉ có thể giữ bản xuất. Retention schedule cần liên kết **sharing register, data contract, trách nhiệm vendor và quy trình xóa/hoàn trả**.

### 13.5. Không tự đặt thời hạn “vĩnh viễn”

Một số chứng nhận có nghĩa vụ đặc thù theo ngành/hợp đồng. Phải đối chiếu **quy định và loại chứng nhận cụ thể**, không dùng quyết định tùy ý cho mọi chứng chỉ.

## 14. Ticket hỗ trợ và giao tiếp

### 14.1. Ticket có thể chứa dữ liệu không dự kiến

Người học có thể gửi email, ảnh, giấy tờ, raw log hoặc thông tin sức khỏe trong free text. Cần quản lý **file đính kèm và nội dung thô** khác với status và metadata ticket.

### 14.2. Trigger đóng và mở lại

Đóng ticket thường là mốc để xem lịch giữ. Nếu reopen, cần quy tắc rõ **có reset đồng hồ hay tạo vụ việc mới**, không để mọi ping tự kéo dài vô hạn.

### 14.3. Support vendor và cloud ticket

Nếu dùng helpdesk SaaS, dữ liệu có thể nằm ở bên nhận khác vùng. Cần kiểm tra **retention phía vendor, quyền support và quy trình xóa/return**.

### 14.4. Hold liên quan vụ việc

Một ticket thuộc tranh chấp có thể phải giữ theo điều kiện hợp lệ. Hold cần **scope và owner**, không tự kéo dài tất cả ticket của mọi người.

## 15. Consent, notice và lựa chọn quyền riêng tư

### 15.1. Mục đích của bằng chứng consent

Bản ghi có thể lưu **mục đích, phiên bản thông tin, trạng thái, actor, thời điểm và cách thực hiện** để quản trị lựa chọn và giải trình. Nó không tự được sử dụng cho quảng cáo hoặc phân tích khác.

### 15.2. Rút lựa chọn ảnh hưởng xử lý, không đồng nghĩa hủy mọi bằng chứng ngay

Khi một mục đích phụ thuộc consent bị rút, các hoạt động tương ứng cần được xét dừng/xử lý theo điều kiện áp dụng. Bằng chứng tối thiểu về lựa chọn trước đó và thời điểm rút có thể có **mục đích/điều kiện giữ riêng**; cần được đánh giá.

### 15.3. Notice version và sự kiện xem

Có thể cần giữ nội dung bản thông báo đã phát hành để xác định người dùng được thông tin gì. Nhưng không tự cần giữ **mọi log cuộn trang hoặc lượt mở notice** của từng người.

### 15.4. Không phải mọi hoạt động đều dựa trên consent

Không gộp retention của mọi dữ liệu vào một cờ lựa chọn. **Mục đích, điều kiện và nghĩa vụ** có thể khác nhau; giữ chứng cứ không tự cho tiếp tục xử lý ngoài mục đích.


## 16. Hồ sơ quyền của chủ thể dữ liệu (DSAR)

Một yêu cầu quyền có thể tạo ra nhiều dữ liệu mới: **mã vụ việc, nội dung yêu cầu, thông tin xác minh, bằng chứng đại diện, quyết định, bản xuất, log giao nhận và thông tin người phụ trách**.

### 16.1. Case metadata khác file cung cấp dữ liệu

Một hồ sơ DSAR có thể cần giữ bằng chứng **đã tiếp nhận, xác minh tương xứng, đánh giá và phản hồi** theo quy định. File xuất chứa toàn bộ dữ liệu cá nhân lại là bản sao rủi ro cao phục vụ một lần giao; **không tự giữ bằng thời hạn của metadata vụ việc**.

### 16.2. Giấy tờ xác minh cần hạn riêng

Nếu từng cần giấy tờ hoặc dữ liệu bổ sung để xác minh, phải đánh giá **có thể loại bản gốc sau xác minh và chỉ giữ kết quả kiểm tra tối thiểu hay không**. Không mặc định giữ ảnh giấy tờ vô thời hạn chỉ vì vụ việc liên quan pháp lý.

### 16.3. Đại diện và ủy quyền

Chứng cứ đại diện có phạm vi và thời hạn. Khi đã hết mục đích hoặc quyền, cần xem việc lưu tối thiểu để giải trình; **không dùng hồ sơ cũ cấp quyền đại diện vĩnh viễn**.

### 16.4. Thời điểm đóng vụ việc

Định nghĩa rõ yêu cầu được coi là đóng khi nào: quyết định được ban hành, phản hồi đã gửi, hay khi xử lý follow-up hoàn tất? Một ticket chưa giải quyết tranh chấp có thể thuộc ngoại lệ giữ hợp lệ, nhưng **không phải mọi yêu cầu quyền đều bị giữ vì khả năng tranh chấp giả định**.

### 16.5. Quyền xóa đối với chính bằng chứng

Hồ sơ quyền có thể chứa dữ liệu cá nhân. Khi chủ thể yêu cầu xóa, tổ chức phải **xem xét nghĩa vụ giữ và phạm vi quyền**, không mặc định tất cả audit/DSAR data được miễn trừ hay luôn phải xóa ngay.

## 17. Nhật ký bảo mật và xác thực

### 17.1. Phục vụ mục đích bảo mật cụ thể

Security log có thể gồm **thời gian, user ID, IP, thiết bị, hành động, kết quả MFA, lỗi xác thực và truy cập tài nguyên**. Retention phải xuất phát từ nhu cầu **phát hiện, ứng phó, điều tra và các điều kiện hợp lệ**, không từ khẩu hiệu “log càng lâu càng an toàn”.

### 17.2. Một loại log có thể cần hai mức chi tiết

- **Sự kiện thô:** chi tiết cho điều tra gần thời điểm xảy ra.
- **Bản tổng hợp/an toàn hơn:** chỉ các dấu hiệu cần cho thống kê hoặc giám sát xu hướng.
- **Hồ sơ vụ việc:** trường liên quan sự cố đã được triage.
- **Bằng chứng cần giữ đặc biệt:** phần có điều kiện bảo toàn hợp lệ.

Không mặc định giữ tất cả raw log cùng thời hạn của hồ sơ sự cố.

### 17.3. Không log secret vì mục đích retention

Mật khẩu, OTP, token còn hiệu lực, private key và full Authorization header **không được biến thành chứng cứ log thông thường**. Việc có TTL ngắn không sửa được rủi ro lộ secret đã ghi.

### 17.4. Log đến từ nhiều hệ thống

Log có thể nằm ở **SIEM, observability, object archive, SOC vendor, alert email, notebook và backup**. Xóa trên một dashboard không tự chứng minh mọi bản copy được xử lý.

### 17.5. Incident hold có phạm vi

Nếu điều tra một vụ truy cập sai, cần bảo toàn **những event, tài khoản, khoảng thời gian và hệ thống liên quan** theo quyết định; không tự bật chế độ vô hạn cho mọi log toàn công ty.

## 18. Log gỡ lỗi, APM và telemetry

Debug log thường có vòng đời khác security evidence.

### 18.1. Dữ liệu có thể lộ trong log

- URL chứa email hoặc ID.
- Request body, query parameter, response snippet.
- Stack trace, crash dump.
- Device/IP, user-agent, session metadata.
- Nội dung ticket hoặc bài học được đính kèm lỗi.
- Correlation ID có thể liên kết một người qua nhiều dịch vụ.

### 18.2. Dữ liệu không cần lưu ngay từ đầu

**Retention ngắn không thay cho minimization khi thu.** Hạn chế raw payload, secret và free text trước lúc log đi vào APM, thay vì tạo bản sao cá nhân rồi hứa xóa sau.

### 18.3. Phân biệt log mức độ khác nhau

Log tạm phục vụ deploy, log sản xuất bình thường, log lỗi hiếm và crash dump có thể cần **trigger, quyền và thời hạn riêng**. Không dùng nhãn technical data để giữ vô hạn.

### 18.4. Vendor observability

Một dịch vụ log có thể lưu tại region khác, có nhân viên hỗ trợ hoặc export phụ. Lịch retention phải bao gồm **nơi nhận, hợp đồng, quyền và khả năng xóa ở vendor**.

### 18.5. Chế độ debug khẩn cấp phải tự hết hiệu lực

Nếu mở full debug trong sự cố, cần **phê duyệt, thời hạn, giảm dữ liệu, dừng chế độ và xử lý log phát sinh**. Không để cấu hình nhạy cảm tồn tại sau sự cố.

## 19. Analytics, clickstream và báo cáo

### 19.1. Raw event khác thống kê

Tập sự kiện từng click thường có độ chi tiết và khả năng liên kết cá nhân cao hơn báo cáo tổng hợp theo khóa. Một mục đích đo tỷ lệ hoàn thành có thể chỉ cần **số lượng hoặc nhóm được đánh giá thích hợp**.

### 19.2. Tránh lưu raw event chỉ vì tương lai có thể phân tích

Không dùng “có thể cần cho ML về sau” làm mục đích vô hạn. Khi mục đích mới xuất hiện, cần **review lại dữ liệu và điều kiện xử lý**; không tự kéo dài toàn bộ dữ liệu lịch sử.

### 19.3. Chuỗi dữ liệu nhiều tầng

Một pipeline có thể gồm **event bus → raw warehouse → transformed table → dashboard cache → export CSV**. Cùng nguồn nhưng **các bản có thể có hạn và người nhận khác**. Data lineage cần nối retention policy qua từng tầng.

### 19.4. Anonymization thực sự

Một bộ báo cáo chỉ chứa nhóm lớn hoặc thống kê đã được đánh giá có thể không còn dữ liệu cá nhân trong điều kiện cụ thể. Nhưng nhóm nhỏ, lọc chồng lặp và mã ổn định có thể **nhận diện lại**, nên phải đánh giá thực tế trước khi dùng lịch ẩn danh.

### 19.5. Thống kê còn đúng nhưng dữ liệu nguồn đã quá hạn

Có thể giữ **kết quả tổng hợp phù hợp** phục vụ phân tích xu hướng mà không giữ mọi hàng gốc. Cần lưu tiêu chí biến đổi, phạm vi và chất lượng theo cách không tăng rủi ro.

## 20. Dữ liệu AI, mô hình và dữ liệu suy diễn

Các hệ thống AI có thể tạo **prompt, transcript, cache, embedding, feature, kết quả suy luận, training dataset, evaluation set, model artifact và nhật ký**. Không nên có một nhãn “AI data” với retention chung không rõ mục đích.

### 20.1. Prompt và câu trả lời

Nếu trợ lý hỗ trợ giải thích bài học chỉ cần **lượt hỏi hiện tại**, không tự giữ lịch sử cá nhân dài hạn. Nếu có tính năng lịch sử chat, phải xác định **thời hạn, quyền, trạng thái đóng tài khoản, xóa và vendor**.

### 20.2. Embedding và vector index

Vector có thể liên quan đến người học hoặc nội dung bài nộp; **không mặc định là dữ liệu ẩn danh**. Có thể cần xóa/chỉnh các vector liên quan khi nguồn hết hạn, cùng những cache truy hồi.

### 20.3. Nhãn suy diễn

Điểm dự báo nguy cơ bỏ học phục vụ hỗ trợ khóa hiện tại có thể **không còn mục đích sau kỳ học**, dù điểm thi cuối còn cần giữ. Retention phải bám mục đích và tác động của dự đoán.

### 20.4. Training data và model

Một record bị xóa khỏi dataset hiện hành không tự chứng minh rằng **model, feature store, checkpoint, evaluation export** không còn chịu ảnh hưởng. Cần quản trị lineage, phương pháp xử lý yêu cầu và giới hạn kỹ thuật theo quyết định phù hợp. Không hứa “xóa khỏi mô hình ngay” nếu không có cơ sở chứng minh.

### 20.5. Nhà cung cấp AI

Các điều khoản về vùng xử lý, logging, sử dụng dữ liệu, retention và xóa có thể khác nhau theo sản phẩm/endpoint. Không tự suy cùng lịch với database ứng dụng.

## 21. Trẻ em, dữ liệu nhạy cảm và nhóm dễ chịu tác động

Thời hạn có thể cần **kiểm soát riêng** với những nhóm dữ liệu hoặc chủ thể có rủi ro cao theo bối cảnh.

### 21.1. Độ nhạy cảm không tự tạo con số pháp luật chung

Một bài có nội dung sức khỏe hoặc hồ sơ trẻ em không có nghĩa mọi nơi phải xóa đúng cùng một số ngày. Cần đối chiếu **luật, mục đích, loại dữ liệu, quyền và biện pháp cần thiết**.

### 21.2. Mục đích hẹp và quyền hẹp

Ghi chú hỗ trợ nhạy cảm có thể chỉ cần cho một ticket; không nên được sao chép vào báo cáo thành tích hoặc data lake rồi giữ bằng lịch chứng chỉ.

### 21.3. Data minimization trước retention

Nếu một trường không cần được thu, giải pháp tốt thường là **không thu**; không thu vô ích rồi dựa vào TTL để giảm hậu quả.

### 21.4. Dữ liệu người thứ ba trong hồ sơ

Một bài nộp hoặc ticket của học viên A có thể chứa dữ liệu của B. Cần đánh giá **nội dung và quyền** khi trả bản sao, lưu và xóa, không chỉ xem owner record.

## 22. Dữ liệu chia sẻ, export và bên nhận

### 22.1. Bản xuất có vòng đời độc lập

Một CSV được tạo để đối soát chứng chỉ có thể tồn tại tại:

- Export worker/temp storage.
- Object storage và link download.
- Email/chat attachment.
- Máy tính nhân viên.
- Workspace hoặc file server.
- Vendor portal hoặc hệ thống nhận.
- Bản sao backup/cache.
- BI export hoặc notebook artifact.

**Xóa ở database nguồn không tự xóa tất cả bản xuất**. Retention schedule phải xác định **người giữ bản, nơi lưu, mục đích và trách nhiệm kết thúc**.

### 22.2. Hợp đồng và vai trò bên nhận

Vendor có thể là processor, bên kiểm soát độc lập hoặc một vai trò khác theo luật. Cần xem **hợp đồng, data processing terms, return/delete, retention exceptions và onward sharing**. Không mặc định mọi bên nhận có cùng quyền và lịch.

### 22.3. Ghi nhận bằng chứng chia sẻ có thể cần thời hạn khác

Sharing register, manifest và biên nhận phục vụ **giải trình** có thể không cần giữ nguyên nội dung file đã gửi. Ưu tiên **metadata, scope, recipient, quyết định, trạng thái, thời điểm**.

### 22.4. Khi bên nhận tiếp tục xử lý

Nếu vendor dùng subprocessor hoặc chuyển vùng lưu, retention cần xem **tất cả những bản nằm trong phạm vi nghĩa vụ**, không chỉ đối tác đầu tiên.

### 22.5. Khi hợp đồng kết thúc

Cần phân biệt **ngừng truy cập, hoàn trả dữ liệu, xác nhận xóa, exception giữ và xử lý backup của vendor**. Một email “đã xóa” là xác nhận theo phạm vi nêu trong email, không tự là chứng minh kiểm toán mọi bản copy.

## 23. Backup, replica và disaster recovery

Backup có thể giữ **snapshot nguyên tập dữ liệu** phục vụ khả năng khôi phục. Nó là một lý do thiết kế cần quản trị riêng, nhưng không làm mọi dữ liệu được giữ vô thời hạn.

### 23.1. Các hình thức bản sao

- Replica đồng bộ trong cùng region.
- Backup theo lịch trong một vùng.
- Snapshot phiên bản nhiều kỳ.
- Archive dự phòng lạnh.
- Cross-region DR copy.
- Bản snapshot thủ công cho migration.
- Bản clone sản xuất sang môi trường test.

### 23.2. Active data khác backup data

Một bản ghi đã xóa tại hệ thống hoạt động có thể vẫn có trong backup cho tới khi chu kỳ backup xử lý. Phải xác định **vòng đời backup, điều kiện khôi phục, giới hạn truy cập và ngoại lệ**; không hứa xóa đồng thời ở mọi media nếu không có cơ chế/bằng chứng.

### 23.3. Restore phải không tái sinh xử lý ngoài điều kiện

Sau khôi phục từ snapshot cũ, có thể cần **replay deletion ledger/tombstone, khôi phục trạng thái hạn chế và ngăn đồng bộ lại dữ liệu đã hết hạn**. Test quy trình restore, không chỉ test lệnh delete thông thường.

### 23.4. Bảo vệ backup

Mã hóa, phân quyền restore, kiểm soát account/region và audit là cần thiết nhưng **không thay retention schedule**. Snapshot chứa toàn bộ dữ liệu nhạy cảm vẫn có rủi ro khi bị cấp quyền quá rộng.

### 23.5. Bản clone phục vụ debug không dùng lịch backup vô hạn

Một production snapshot tạo để điều tra lỗi là **một bản xử lý khác**, cần owner, mục đích, scope, nơi lưu và kết thúc rõ. Ưu tiên dữ liệu giả hoặc tập đã giảm dữ liệu.

## 24. Cache, tìm kiếm, queue và các bản dữ liệu phụ

### 24.1. Cache

Cache có TTL riêng; nhưng cache được phục vụ sau khi quyền bị thu hồi có thể lộ dữ liệu dù database đã sửa/xóa. Cần kiểm tra **invalidation theo event, user/tenant scope và thời hạn**.

### 24.2. Search index

Xóa source record không tự xóa document ở index hoặc bản search snapshot. Cần **de-indexing, kiểm tra kết quả và xử lý bản sao** trong phạm vi.

### 24.3. Queue và dead-letter queue

Message có thể chứa dữ liệu cá nhân. Queue retention, retry, DLQ, replay và consumer logs có thể giữ dữ liệu lâu hơn source. Có thể cần **chỉ giữ reference thay full payload** nếu phù hợp.

### 24.4. Event replay

Một pipeline replay lại event cũ có thể dựng lại dữ liệu đã hết hạn hoặc bị hạn chế xử lý. Cần kiểm tra **policy hiện hành, trạng thái quyền và deletion marker** tại consumer.

### 24.5. Bản sao trên thiết bị và offline storage

Ứng dụng di động có thể giữ local cache, file download và bản offline. Retention cần phối hợp **session/logout, device control, sync/invalidation và thông tin người dùng**; không tự tuyên bố xóa dữ liệu khỏi mọi thiết bị không quản lý.

## 25. Một bản ghi phục vụ nhiều mục đích

Đây là trường hợp quan trọng nhất khi thiết kế **thời hạn theo loại dữ liệu**.

### 25.1. Ví dụ

Hồ sơ học viên có email được dùng để:

1. Đăng nhập và thông báo vận hành tài khoản.
2. Giao chứng chỉ theo mục đích cụ thể.
3. Quản lý yêu cầu hỗ trợ.
4. Gửi tiếp thị nếu có điều kiện áp dụng riêng.
5. Chứng minh giao dịch hoặc quan hệ dịch vụ trong phạm vi nghĩa vụ.

Nếu tiếp thị kết thúc nhưng tài khoản vẫn hoạt động, không nhất thiết xóa email khỏi auth. Ngược lại, việc auth cần email **không tự cho phép giữ bản marketing hoặc tiếp tục gửi chiến dịch**.

### 25.2. Thiết kế tách mục đích

- Một hồ sơ định danh gốc với quyền hẹp.
- Dataset/field set riêng cho mỗi consumer.
- Chính sách retention cho từng **purpose × dataset**.
- Quyền sử dụng dựa trên purpose/status hiện hành.
- Chỉ giữ field/bằng chứng liên quan nghĩa vụ hẹp khi mục đích khác kết thúc.
- Kiểm soát export và bản phái sinh.
- Metadata lineage để xử lý quyền, đính chính và xóa.

### 25.3. Không dùng max(expiry) cho toàn bộ raw payload

Nếu một nhóm trường cần giữ lâu để chứng minh chứng nhận, không tự kéo dài **mọi click, prompt, file nháp và ghi chú riêng tư**. Tính hạn theo **phạm vi dữ liệu và mục đích thực sự**.

### 25.4. Không dùng min(expiry) để xóa trái nghĩa vụ

Ngược lại, chọn ngày ngắn nhất trên toàn hồ sơ có thể xóa chứng cứ đang phải bảo toàn hợp lệ. Cần **rule precedence, legal review và hành động theo tập dữ liệu**, không so số ngày máy móc.

## 26. Legal hold, preservation và ngoại lệ giữ

**Legal hold** hoặc cơ chế bảo toàn theo quyết định hợp lệ có thể tạm ngừng xóa thông thường cho một tập dữ liệu cụ thể. Điều này phải có **phạm vi, cơ sở, owner và thời điểm review**.

### 26.1. Những trường nên có

- Hold ID và loại vụ việc/căn cứ.
- Người ra quyết định có thẩm quyền.
- Phạm vi chủ thể, dataset, trường và thời kỳ.
- Ngày bắt đầu và điều kiện giải phóng.
- Mục đích chỉ cho giữ/bảo toàn.
- Quyền truy cập hẹp và hạn chế sử dụng.
- Hệ thống/bản sao liên quan.
- Review owner, kỳ kiểm tra và audit metadata.
- Quy trình release hold và tính lại lịch.
- Ghi nhận tác động lên DSAR/xóa khi liên quan.

### 26.2. Hold không phải quyền sử dụng mới

Giữ dữ liệu phục vụ vụ việc không tự cho phép dùng cho analytics, marketing hay AI. Có thể cần chuyển sang **kho bảo toàn có quyền hẹp và giới hạn mục đích**.

### 26.3. Tránh hold vô hạn không người chịu trách nhiệm

Một cờ hold=true không có hồ sơ và điều kiện review có thể khiến dữ liệu sống mãi. Cần kiểm tra **hold còn hiệu lực, đúng phạm vi, có owner và khi nào được giải phóng**.

### 26.4. Sau khi giải phóng hold

Không tự cho rằng thời hạn thường bắt đầu lại từ ngày release. Có trường hợp dữ liệu đã vượt hạn ngay trong lúc hold; sau release cần **tái tính theo policy và trigger gốc**, rồi xử lý khi không còn lý do giữ.

### 26.5. Không xóa khi đang có hold hợp lệ

Xóa quá sớm có thể ảnh hưởng nghĩa vụ lưu giữ và điều tra. Hệ thống phải **ngăn disposal trong đúng scope** nhưng không khóa toàn bộ dữ liệu không liên quan.

## 27. Mẫu bảng retention schedule có thể kiểm tra

Bảng dưới đây là **ví dụ cấu trúc**, các thời hạn để trống vì phải được quyết định theo luật, hợp đồng và mục đích thực tế.

| Data category | Purpose | Trigger | Retention rule | End action | Owner |
| --- | --- | --- | --- | --- | --- |
| Session token | Xác thực phiên | Token issued/revoked | Theo policy xác thực được duyệt | Revoke và xóa token/cache | IAM owner |
| Account profile | Cung cấp tài khoản | Account closed | Theo quan hệ và điều kiện áp dụng | Xóa/giảm trường; giữ ngoại lệ hẹp | Product owner |
| Raw clickstream | Tính tiến độ/cải thiện tính năng | Event occurred hoặc kỳ đo kết thúc | Theo mục đích analytics được duyệt | Xóa raw, cân nhắc thống kê phù hợp | Analytics owner |
| Final assessment | Chứng nhận/khiếu nại | Finalized | Theo chứng nhận và các nghĩa vụ | Archive hẹp hoặc xử lý hết hạn | Education owner |
| Draft submission | Lưu nháp | Submitted/abandoned | Theo nhu cầu nháp riêng | Xóa bản nháp và tệp tạm | Course owner |
| Certificate record | Xác minh chứng chỉ | Issued/expired | Theo loại chứng chỉ và điều kiện | Lưu tối thiểu, xóa khi hết | Certificate owner |
| Support attachment | Xử lý ticket | Ticket closed | Theo loại tệp/ticket | Xóa/giảm dữ liệu tệp | Support owner |
| DSAR export | Cung cấp bản sao | Delivery completed | Theo quy trình giao file đã duyệt | Thu hồi và xử lý file tạm | Privacy operations |
| Security raw log | Phát hiện/điều tra | Event occurred | Theo risk/incident policy | Xóa raw hoặc chuyển case hold | Security owner |
| Consent evidence | Quản lý lựa chọn | Choice changed/end | Theo nhu cầu chứng minh hợp lệ | Giữ metadata tối thiểu/xử lý | Privacy owner |
| Backup copy | Khôi phục | Backup created | Theo backup lifecycle được duyệt | Expire snapshot, bảo vệ restore | SRE owner |
| Vendor export | Đối soát bên nhận | Work completed/contract end | Theo DPA/contract và luật | Return/delete và xác nhận phù hợp | Vendor owner |

### 27.1. Cột cần thêm khi vận hành thật

**Policy ID, version, legal/business reference, sensitivity, source system, downstream copy, date rule, exception process, approver, review date, evidence ref và implementation status**.

### 27.2. Không để ô trống bị hiểu là vô hạn

Nếu chưa rõ retention, trạng thái phải là **NeedsReview/Blocked** theo chính sách, không tự đặt null = never_delete.

### 27.3. Thời hạn theo sự kiện thay vì con số

Một chính sách có thể yêu cầu review khi **hoạt động/quan hệ kết thúc**, sau đó tính theo nghĩa vụ hoặc tiêu chí. Không phải mọi rule đều bắt đầu bằng một số ngày tuyệt đối.

## 28. Ví dụ policy YAML có trường chờ phê duyệt

~~~yaml
retention_schedule:
  schedule_id: learning_privacy_retention_v1
  language: vi
  status: draft_requires_approval
  owner: assigned_data_governance_owner
  legal_review: pending
  scope:
    platform: learning_platform
    personal_data: true
  rules:
    - policy_id: session_token_v1
      data_category: authentication_session
      purpose: secure_authenticated_session
      trigger: token_revoked_or_expired
      duration_ref: approved_iam_policy_required
      disposal_action: revoke_then_purge
      systems:
        - session_store
        - applicable_cache
    - policy_id: course_raw_event_v1
      data_category: raw_course_activity
      purpose: approved_learning_analytics
      trigger: event_occurred
      duration_ref: approved_analytics_retention_required
      disposal_action: purge_or_anonymize_if_verified
      systems:
        - event_pipeline
        - warehouse_raw_zone
    - policy_id: certificate_record_v1
      data_category: certificate_verification_record
      purpose: verify_valid_certificate
      trigger: certificate_issued
      duration_ref: sector_specific_review_required
      disposal_action: assess_then_minimize_or_purge
      systems:
        - certificate_database
    - policy_id: dsar_export_v1
      data_category: temporary_subject_data_export
      purpose: deliver_subject_copy
      trigger: approved_delivery_completed
      duration_ref: approved_delivery_ttl_required
      disposal_action: revoke_download_and_delete_managed_copy
      systems:
        - protected_export_storage
  exceptions:
    legal_hold:
      requires_case_ref: true
      requires_scope: true
      requires_authorized_approver: true
      requires_review_date: true
      restrict_non_hold_processing: true
  governance:
    no_default_infinite_retention: true
    field_level_minimization: true
    review_on_purpose_or_law_change: true
    backup_restore_reconciliation: required
    vendor_retention_mapping: required
  release_gate:
    active: false
    reason: durations_and_legal_conditions_pending
~~~

**Đây là mẫu minh họa, không phải policy đã có hiệu lực.** Những mục pending phải được hoàn thiện bằng quyết định có thẩm quyền. Không tự thay duration_ref bằng một thời hạn ngẫu nhiên hoặc biến status thành approved để qua CI.

## 29. Ví dụ tính hạn giả định và sơ đồ quyết định

Một ticket giả có ngày đóng **01/04/2026**. Để kiểm thử thuật toán, giả định policy demo đặt thời hạn **45 ngày lịch** sau khi đóng. Ngày expiry được tính theo quy tắc lịch đã định nghĩa và timezone nhất quán. Nếu cùng ticket có tệp đính kèm dùng để xác minh một sự cố và hold hợp lệ chỉ áp cho tệp đó, **không nhất thiết giữ tất cả các trường/tệp của ticket**.

**Con số 45 chỉ dùng cho bài kiểm thử thuật toán, không phải thời hạn được khuyến nghị hoặc bắt buộc cho ticket thật.**

### 29.1. Sơ đồ

~~~mermaid
flowchart TD
    A["Record hoặc dataset cần quyết định retention"] --> B["Xác định data category + purpose + owner"]
    B --> C{"Có policy đã được duyệt?"}
    C -- "Không" --> D["NeedsReview: không tự áp infinite"]
    C -- "Có" --> E["Xác định trigger và tính expiry"]
    E --> F["Kiểm tra nghĩa vụ giữ, quyền và exceptions"]
    F --> G{"Hold hoặc nghĩa vụ giữ còn hiệu lực trong scope?"}
    G -- "Có" --> H["Giữ phạm vi cần thiết, hạn chế sử dụng, đặt review"]
    H --> I["Review và giải phóng hold khi đủ điều kiện"]
    I --> F
    G -- "Không" --> J{"Đã hết hạn/mục đích?"}
    J -- "Chưa" --> K["Giữ đúng phạm vi, kiểm tra lại khi trigger đổi"]
    J -- "Rồi" --> L["Thực hiện action phù hợp từng hệ thống/bản sao"]
    L --> M["Kiểm tra kết quả, lỗi, backup và bên nhận"]
    M --> N["Ghi audit metadata tối thiểu và đóng/đối soát"]
~~~

### 29.2. Điểm dừng có ý nghĩa

Sơ đồ thể hiện **không đủ thông tin là trạng thái cần xử lý**, không phải một nhánh âm thầm lưu vô hạn. Ngoại lệ giữ phải **có cơ sở và phạm vi**, không tự tắt mọi cleanup của cả hệ thống.

## 30. Kiến trúc thực thi retention trong nền tảng học tập

Một thiết kế có thể gồm:

1. **Data catalog** gắn data category/purpose, nguồn và downstream.
2. **Policy registry** chứa schedule version, trigger, action và owner.
3. **Trigger service** thu sự kiện đóng khóa/ticket/account hoặc quyền.
4. **Eligibility evaluator** tính những bản ghi đủ điều kiện xử lý.
5. **Hold/exception registry** xác định phạm vi cần bảo toàn/hạn chế.
6. **Disposal orchestrator** gửi job xóa/anonymize/archive theo hệ thống.
7. **Downstream adapters** xử lý database, object, cache, search, BI, vendor.
8. **Backup/restore control** theo chính sách đã duyệt, ngăn tái sinh sau restore.
9. **Audit evidence** ghi metadata, policy version, số lượng và lỗi.
10. **Reconciliation dashboard** theo dõi backlog, retries, mismatches, exceptions.
11. **Change-review gate** kiểm tra loại dữ liệu, service hoặc luật thay đổi.
12. **Data owner/Privacy approval** quyết định quy tắc và ngoại lệ, không nằm trong cron job tự suy đoán.

### 30.1. Trigger nên idempotent

Một sự kiện account_closed được phát hai lần không nên làm hệ thống xóa hai tập khác nhau ngoài phạm vi. Job cần **request ID, policy version, trạng thái và cơ chế an toàn khi retry**.

### 30.2. Xóa là một workflow, không chỉ câu SQL

Thao tác DELETE thành công trong database chính chưa xác nhận **file, cache, index, warehouse, vendor, backup và quyền truy cập** đã phù hợp.

### 30.3. Thất bại một phần cần được thể hiện

Nếu database xử lý xong nhưng object storage lỗi, trạng thái phải là **partial/pending_reconciliation**, không tự ghi “all data deleted”.

## 31. Mã giả áp lịch giữ theo phạm vi

~~~text
function evaluateRetention(recordRef, now):
    metadata = loadMinimalRecordClassification(recordRef)

    policy = loadApprovedPolicy(
        dataCategory = metadata.category,
        purpose = metadata.purpose,
        policyVersion = metadata.policyRef
    )

    if policy is missing or policy not active:
        return NEEDS_REVIEW_WITHOUT_DELETING

    trigger = resolveTrustedTrigger(metadata, policy.trigger)
    if trigger is unknown:
        return HOLD_FOR_VALIDATION_WITH_OWNER

    expiry = calculateExpiry(trigger, policy.durationRule)

    holds = findActiveScopedHolds(
        subject = metadata.subjectRef,
        dataCategory = metadata.category,
        recordRef = recordRef
    )

    if holds cover all or part of recordRef:
        isolateAndRestrictCoveredScope(holds)
        return HOLD_SCOPE_AND_REVIEW_SCHEDULE

    if not expiryReached(expiry, now):
        return RETAIN_UNTIL_EXPIRY

    if not currentLegalBusinessConditionsPermitDisposal(recordRef, policy):
        return NEEDS_AUTHORIZED_REVIEW

    plan = buildMinimalDisposalPlan(
        recordRef,
        policy.endAction,
        affectedSystems = metadata.dataLineage
    )

    result = executeIdempotentDisposal(plan)

    recordMinimalEvidence({
        recordReference: recordRef,
        policyVersion: policy.version,
        triggerReference: trigger.reference,
        plannedScope: plan.scope,
        completedSystems: result.completed,
        pendingSystems: result.pending,
        timestamp: now
    })

    return result.status
~~~

### 31.1. Những gì mã giả chưa giải quyết

Đây không phải mã triển khai: cần transaction, race conditions, dữ liệu đa mục đích, event consistency, khóa, phân quyền, backup lifecycle, pháp lý và khả năng kiểm tra kết quả. **Không chạy purge trên production chỉ dựa vào pseudocode.**

### 31.2. Kiểm tra cả sự không-xóa

Test cần bảo đảm **dữ liệu chưa hết hạn hoặc có hold hợp lệ không bị xóa**. Xóa đúng một phần nhưng xóa nhầm tập khác không thể được coi thành công.

### 31.3. Không lưu nguyên payload vào evidence

Lưu **record reference có phạm vi, policy, thời gian, số lượng/kết quả, lỗi và ngoại lệ** khi đủ. Không tạo một bản sao toàn bộ dữ liệu đã xóa chỉ để chứng minh mình đã xóa.


## 32. Thực hiện xóa hoặc giảm dữ liệu khi hết hạn

Một workflow đủ tin cậy cần **điểm quyết định, kế hoạch theo phạm vi, xử lý hệ thống và đối soát**, thay vì chỉ một nút “Delete all”.

### 32.1. Những bước tham khảo

1. **Discovery:** tìm đúng dataset, bản ghi, subject và những bản sao liên quan.
2. **Classification:** xác định loại dữ liệu, mục đích, policy version.
3. **Eligibility:** tính trigger và hạn từ nguồn đáng tin.
4. **Hold check:** phát hiện phạm vi có nghĩa vụ giữ hoặc hạn chế xử lý.
5. **Scope planning:** tách trường/bản cần giữ và bản có thể xử lý.
6. **Authorize:** áp quy trình quyền với việc xóa có hậu quả cao.
7. **Execute:** xóa/ẩn danh thực chất/giảm trường/đổi trạng thái theo policy.
8. **Propagate:** phối hợp cache, search, BI, queue, bản xuất và bên nhận.
9. **Reconcile:** kiểm tra thành công, thất bại và phần không thể xác minh.
10. **Evidence:** ghi metadata về policy, phạm vi, hệ thống và kết quả.
11. **Review:** xử lý ngoại lệ, khiếu nại và cải thiện rule.

### 32.2. Soft delete khác physical purge

Đánh dấu deleted_at hoặc is_deleted có thể ngăn UI hiển thị, nhưng **raw record vẫn ở storage, replica và backup**. Nếu policy yêu cầu xóa thực sự, cần phương án backend và vòng đời bản sao phù hợp.

### 32.3. Anonymization phải được đánh giá

Bỏ tên/email không đủ nếu một khóa hiếm, mốc thời gian hoặc ID ổn định có thể nhận diện lại. Cần đánh giá kỹ thuật và luật trước khi chuyển trạng thái “anonymous”.

### 32.4. Giảm trường thay vì giữ nguyên record

Nếu sau khóa học chỉ cần trạng thái đạt và mã xác minh, có thể xem cách **loại bài làm chi tiết/ghi chú/metadata không cần** trong khi giữ trường còn mục đích. Thiết kế schema tách nhóm sẽ giúp thực hiện điều này.

### 32.5. Không công bố hoàn thành trước khi đối soát

Một job trả exit code 0 nhưng warehouse không nhận lệnh hoặc vendor chưa xác nhận không tự là “xóa mọi dữ liệu”. Kết luận cần mô tả **phạm vi và mức chắc chắn**.

## 33. Tương tác với yêu cầu xóa, hạn chế và đính chính

**Retention expiry** là một trigger thường lệ; **yêu cầu quyền** có thể tạo yêu cầu xử lý vào thời điểm khác. Hai luồng phải phối hợp nhưng không đồng nhất.

### 33.1. Quyền xóa không phải luôn xóa toàn bộ ngay

Tùy luật và bối cảnh, yêu cầu có thể cần được đánh giá các **căn cứ lưu giữ, mục đích, ngoại lệ và phạm vi dữ liệu**. Không trả lời “đã xóa tất cả” nếu vẫn có chứng cứ hợp lệ còn giữ hoặc bản sao chưa xử lý.

### 33.2. Hạn chế xử lý khác xóa

Trong một tình huống, dữ liệu có thể cần **giữ nhưng không dùng cho hoạt động nhất định**, ví dụ trong khi tranh chấp tính chính xác. Cần enforcement ở **API, search, analytics, job, vendor** nếu luật/decision yêu cầu.

### 33.3. Đính chính và bản sao

Điểm số được sửa ở source có thể vẫn còn phiên bản cũ trong báo cáo, export hoặc hệ thống nhận. Retention schedule cần **lineage và quyền cập nhật/hạn chế bản cũ** theo phạm vi được đánh giá.

### 33.4. Rút consent

Rút lựa chọn có thể làm thay đổi điều kiện tiếp tục xử lý cho **mục đích cụ thể**, không tự thay mọi retention obligation. Phải phân biệt dữ liệu chỉ phục vụ mục đích đó với bằng chứng hợp lệ về lựa chọn.

### 33.5. Cách ghi kết quả cho người dùng

Nếu hệ thống giữ một số record do nghĩa vụ hợp lệ, phản hồi cần **trình bày đúng mức** theo quyền và luật, thay vì chỉ hiển thị “Xóa thành công” khi mới ẩn khỏi profile.

## 34. Case study: kết thúc một khóa học

**Bối cảnh giả định:** Một nền tảng đào tạo có dữ liệu của 700 học viên ở khóa X. Khóa kết thúc, đội vận hành muốn “giữ mọi dữ liệu cùng thời hạn với chứng chỉ”.

### 34.1. Dữ liệu thực tế

- Mã học viên và thông tin liên lạc.
- Quan hệ ghi danh khóa X.
- Trạng thái hoàn thành.
- Điểm tổng kết và từng bài.
- Bản nháp và bài nộp cuối.
- Clickstream từng bài học.
- Ghi chú trợ giảng và nội dung hỗ trợ.
- File chứng chỉ, mã chứng chỉ.
- Security logs, API logs và analytics events.
- Export sang đối tác in chứng chỉ.

### 34.2. Câu hỏi retention

| Nhóm | Câu hỏi đúng |
| --- | --- |
| Trạng thái hoàn thành | Cần chứng minh kết quả sau khóa đến khi nào? |
| Điểm từng bài | Có cần cho giải thích/chấm lại hay chỉ cần điểm cuối? |
| Bài nộp nháp | Có cần sau khi đã chốt bài cuối? |
| Clickstream | Mục đích gợi ý tiến độ còn tiếp tục hay đã hoàn thành? |
| Ticket | Có còn cần giải quyết lỗi hoặc khiếu nại? |
| Chứng chỉ | Loại chứng chỉ và nghĩa vụ xác minh là gì? |
| Logs | Mục đích bảo mật và policy riêng cho security/debug? |
| Vendor export | Khi nào đối tác cần xóa/hoàn trả? |
| Backup | Nếu restore có làm dữ liệu quá hạn xuất hiện lại? |

### 34.3. Phương án thiết kế

- Giữ **dữ liệu chứng chỉ tối thiểu** theo điều kiện được duyệt.
- Đánh giá riêng kết quả và bằng chứng chấm điểm.
- Xóa bản nháp và clickstream khi hết mục đích riêng.
- Không dùng legal hold của một học viên để giữ toàn khóa.
- Kiểm tra bản export, vendor và các bản sao.
- Ghi evidence về phạm vi và phần chưa thể xác minh.

### 34.4. Tránh câu kết luận sai

“Đã xóa mọi dữ liệu lớp X” là sai nếu còn chứng chỉ, backup, archive hợp lệ hoặc dữ liệu ở bên nhận. Thay bằng **kết luận theo data class, mục đích và hệ thống**.

## 35. Case study: một email với ba thời hạn

**Bối cảnh giả định:** Một người dùng có email được lưu tại ba nơi.

| Nơi | Mục đích | Trigger | Hành động khi hết mục đích |
| --- | --- | --- | --- |
| Auth database | Đăng nhập và phục vụ tài khoản. | Đóng tài khoản. | Xử lý account identifier/session theo policy. |
| Marketing list | Nhận bản tin tùy chọn. | Rút lựa chọn hoặc hết mục đích. | Dừng sử dụng, xử lý bản marketing theo điều kiện. |
| Giao dịch/chứng từ | Ghi nhận một dịch vụ đã cung cấp. | Mốc giao dịch/đóng quan hệ. | Giữ phạm vi chứng từ theo nghĩa vụ, sau đó xử lý. |

### 35.1. Không tính một expiry chung từ người dùng

Một người rút lựa chọn marketing không tự làm bản ghi auth không hợp lệ. Ngược lại, account đang hoạt động không tự cho phép dùng marketing list khi điều kiện đã hết.

### 35.2. Giảm trùng dữ liệu

Có thể dùng **mã tham chiếu hoặc tập dữ liệu theo mục đích** thay sao chép toàn bộ hồ sơ sang mỗi hệ thống. Nhưng phải kiểm soát việc liên kết và quyền truy cập để tránh một ID được dùng theo dõi không phù hợp.

### 35.3. Xóa account phải xét cả ba nơi

Nếu người dùng yêu cầu xóa theo quyền áp dụng, quy trình cần **quyết định theo từng mục đích**, không chỉ gọi một endpoint trên auth database rồi đóng vụ việc.

## 36. Ma trận kiểm thử retention

| Nhóm kiểm thử | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| **Trigger** | Khóa hoàn thành, học viên rút, account đóng. | Mốc dùng để tính hạn đúng với policy. |
| **Timezone** | Mốc gần nửa đêm ở hai múi giờ. | Không xóa sớm/muộn ngoài cách tính đã duyệt. |
| **Calendar** | Ngày cuối tháng, năm nhuận, thời hạn tháng/năm. | Date arithmetic theo rule rõ. |
| **Version** | Policy đổi sau khi record tồn tại. | Chuyển đổi có review, audit và cách áp dụng lịch sử. |
| **Multiple purpose** | Một bản ghi phục vụ hai mục đích. | Không giữ dư/xóa nhầm toàn payload. |
| **Field-level** | Chỉ vài trường cần giữ. | Những trường khác được xử lý đúng. |
| **Hold** | Một hồ sơ có legal hold hợp lệ. | Không xóa phạm vi giữ; phần ngoài scope vẫn theo hạn. |
| **Hold release** | Giải phóng hold sau khi hạn cũ đã qua. | Tái đánh giá và xử lý, không reset hạn vô cớ. |
| **DSAR** | Yêu cầu xóa trước hạn thường lệ. | Phân loại điều kiện/ngoại lệ và phản hồi đúng. |
| **Consent** | Rút lựa chọn mục đích tùy chọn. | Dừng xử lý liên quan, không ảnh hưởng mục đích khác vô cớ. |
| **Log** | Có raw PII trong debug event. | Không lưu/gửi quá phạm vi; xử lý khi hết hạn. |
| **Export** | File tạm hết hạn tải. | Link và bản managed copy được xử lý phù hợp. |
| **Vendor** | Bản export tại bên xử lý. | Có trách nhiệm/confirmation theo hợp đồng và scope. |
| **Search** | Record source đã bị xử lý. | Không còn xuất hiện không hợp lệ trong index. |
| **Cache** | Logout, xóa hoặc thu hồi quyền. | Không trả dữ liệu đã bị hạn chế cho account khác. |
| **Queue** | Event cũ được replay. | Không tái xử lý record ngoài điều kiện. |
| **Backup** | Restore snapshot cũ. | Reapply trạng thái xóa/hạn chế phù hợp. |
| **Retry** | Job xóa timeout rồi chạy lại. | Idempotent và không xóa nhầm dữ liệu mới. |
| **Partial** | DB xong, object storage lỗi. | Status partial, có retry và đối soát. |
| **Audit** | Log xử lý xong. | Metadata có đủ phạm vi, không chứa payload đã xóa. |
| **Security** | Actor thường cố sửa policy/hold. | Không được thay hạn hoặc bỏ hold ngoài quyền. |
| **Monitoring** | Purge backlog tăng. | Cảnh báo đúng owner, không lộ dữ liệu cá nhân. |

### 36.1. Test dữ liệu được giữ cũng quan trọng

Nếu hệ thống xóa đúng 1.000 record quá hạn nhưng vô tình xóa 20 record chưa hết hạn, test phải thất bại. Cần **negative assertions cho đối tượng chưa đủ điều kiện**.

### 36.2. Không dùng production data bừa bãi

Tạo dữ liệu giả với thời điểm, trường, hold và trigger có thể kiểm tra. Nếu cần thử trên production, phải theo **quy trình cho phép, phạm vi hạn chế và kiểm soát an toàn**.

## 37. Acceptance criteria bằng Gherkin

~~~gherkin
Feature: Áp thời hạn lưu giữ theo loại dữ liệu và mục đích

  Scenario: Bài nộp nháp hết mục đích
    Given bản nháp giả đã qua trigger và hạn theo policy được duyệt
    And không có nghĩa vụ giữ hoặc hold hợp lệ
    When retention worker đánh giá bản nháp
    Then hệ thống xử lý bản nháp theo action trong policy
    And không xóa điểm cuối hoặc chứng chỉ còn cần giữ
    And ghi bằng chứng tối thiểu về kết quả

  Scenario: Một hồ sơ có nhiều mục đích
    Given email giả xuất hiện trong auth và danh sách marketing
    And điều kiện sử dụng marketing đã kết thúc
    And tài khoản auth vẫn đang hoạt động theo mục đích riêng
    When chính sách marketing được thực thi
    Then việc sử dụng email cho marketing bị dừng/xử lý đúng điều kiện
    And auth không bị xóa chỉ vì mục đích marketing đã hết
    And quyết định có thể truy vết theo từng mục đích

  Scenario: Hold chỉ áp vào một hồ sơ
    Given một ticket giả đã quá hạn thông thường
    And một file trong ticket có hold hợp lệ theo vụ việc
    When chạy retention job
    Then file thuộc hold không bị xóa trái quyết định
    And những phần ngoài scope vẫn được đánh giá theo lịch riêng
    And hold có owner, scope và lịch review

  Scenario: Giải phóng hold khi hạn đã qua
    Given một bản ghi đã quá hạn gốc và đang giữ vì hold
    When hold được giải phóng theo quyết định
    Then hệ thống tái tính điều kiện với trigger và policy phù hợp
    And không tự khởi động lại toàn bộ đồng hồ retention
    And lên kế hoạch xử lý nếu không còn căn cứ giữ

  Scenario: Xóa dữ liệu ở nhiều nơi
    Given một record giả có bản nguồn, search index và export tạm
    When record đủ điều kiện disposal
    Then các adapter liên quan nhận yêu cầu xử lý đúng phạm vi
    And hệ thống theo dõi kết quả từng nơi
    And không đánh dấu hoàn tất toàn bộ nếu một nơi còn lỗi

  Scenario: Khôi phục từ backup cũ
    Given record test đã được xử lý xóa trong dữ liệu hoạt động
    And backup cũ còn tồn tại theo lịch backup
    When phục hồi một bản snapshot trong môi trường được phép
    Then trạng thái xóa/hạn chế được tái áp dụng
    And consumer không tái nhập record ngoài điều kiện

  Scenario: Policy chưa được phê duyệt
    Given một loại dữ liệu mới chưa có retention rule hợp lệ
    When hệ thống chuẩn bị release
    Then workflow mở yêu cầu review và owner
    And không tự biến null duration thành lưu vô hạn
    And không tự chạy xóa thiếu căn cứ

  Scenario: DSAR và nghĩa vụ giữ hợp lệ
    Given một yêu cầu xóa hợp lệ cần được đánh giá
    And một số trường đang thuộc nghĩa vụ lưu giữ có phạm vi
    When hệ thống lập quyết định xử lý
    Then chỉ giữ phần cần theo điều kiện đã được đánh giá
    And những trường ngoài phạm vi được xử lý theo quyết định
    And phản hồi không tự tuyên bố mọi bản sao đã biến mất

  Scenario: Thời hạn được tính nhất quán
    Given policy demo đã xác định trigger và phép tính ngày
    When job chạy ở hai múi giờ hệ thống
    Then cùng bản ghi có quyết định expiry nhất quán
    And không thay đổi hạn chỉ do giờ của worker

  Scenario: Xóa thử lại sau lỗi
    Given lần chạy trước đã xử lý một phần dữ liệu giả
    When job retry với cùng operation ID
    Then việc retry idempotent theo thiết kế
    And không xóa dữ liệu khác ngoài scope
    And audit giữ được lịch sử lần thử và kết quả
~~~

Các scenario mô phỏng hành vi hệ thống. **Kết quả “được giữ” hoặc “được xóa” vẫn phải dựa trên retention rule có thẩm quyền**, không suy từ kịch bản.

## 38. Quan sát, đối soát và bằng chứng disposal

### 38.1. Metadata nên có

- Retention job/operation ID.
- Data category và purpose/policy ID.
- Policy version và trigger reference.
- Phạm vi dataset, thời gian, partition hoặc object group.
- Số record/object xét, đủ điều kiện, đã xử lý, lỗi.
- Những nơi đã xử lý, nơi pending.
- Hold/exceptions theo mã tham chiếu, không lộ nội dung vụ việc.
- Thời gian, worker/service và nguồn kiểm tra kết quả.
- Liên kết incident/reconciliation hoặc ticket khi có.
- Kết luận chính xác ở mức được xác minh.

### 38.2. Không log payload để chứng minh đã xóa

Lưu nguyên những record vừa xóa vào audit là **tạo lại bản sao dữ liệu cá nhân**. Dùng metadata có phạm vi, kết quả count và bằng chứng kỹ thuật thích hợp.

### 38.3. Dấu vết “đã gửi lệnh xóa” chưa phải “đã xóa”

Một API nhận job nhưng xử lý ở background có thể chỉ báo accepted. Cần tách **requested, queued, executed, verified, partial, failed** theo nguồn chứng cứ.

### 38.4. Giới hạn kiểm chứng

Với thiết bị người dùng, bản in hoặc bản sao vendor không quản lý trực tiếp, tổ chức có thể không xác minh tuyệt đối. Hãy ghi **đã yêu cầu/đã xác nhận/đã kiểm tra**, không tự tăng mức khẳng định.

## 39. Runbook khi phát hiện dữ liệu quá hạn vẫn tồn tại

Ví dụ audit phát hiện raw clickstream của một khóa cũ vẫn hiện ở warehouse dù policy đã hết hạn.

### Bước 1 — Xác minh policy và trigger

Kiểm tra data category, purpose, version, điều kiện giữ và mốc bắt đầu. Không xóa ngay nếu có **nghĩa vụ hoặc hold hợp lệ** chưa được đối chiếu.

### Bước 2 — Khoanh vùng dữ liệu

Xác định source, bản sao, nhóm chủ thể, số lượng, thời kỳ, consumer, bên nhận và loại nhạy cảm. Không tạo thêm bản dump ngoài mục đích điều tra.

### Bước 3 — Giảm rủi ro tiếp tục sử dụng

Tùy thẩm quyền, hạn chế quyền truy cập, dừng job xuất, tạm ẩn dataset hoặc cô lập dữ liệu quá hạn trong khi đánh giá.

### Bước 4 — Xác định nguyên nhân

Có thể là trigger thiếu với khóa bỏ dở, job lỗi, schedule chưa duyệt, vendor không nhận lệnh, schema mới, backup restore hoặc biến last_activity sai.

### Bước 5 — Đánh giá tác động và nghĩa vụ

Security/Privacy/Legal cùng Data owner xác định rủi ro đối với cá nhân, nghĩa vụ xử lý/ thông báo nếu phát sinh sự cố theo luật, và cách xử lý ngoại lệ. Không mặc định mọi lỗi retention là cùng một loại sự cố.

### Bước 6 — Xử lý theo phạm vi

Chạy purge/giảm trường/điều chỉnh archive khi đủ điều kiện; theo dõi bản sao, index, export, vendor và backup lifecycle. Giữ evidence tối thiểu.

### Bước 7 — Regression và xác minh

Thêm test trigger, restore, sync, count và phân quyền; xem liệu thay đổi có khiến **dữ liệu chưa đủ điều kiện bị xóa nhầm**.

### Bước 8 — Đóng và phòng tái diễn

Ghi kết luận, số lượng đã xử lý, phần chưa xác minh, owner, backlog, policy/code change và ngày review. Không đóng chỉ vì đã chạy một script thành công.

## 40. Đánh giá rủi ro riêng tư của lịch giữ

### 40.1. Kịch bản rủi ro

> “Nền tảng giữ mọi hoạt động học tập dưới dạng raw event không có hạn. Một bản warehouse được chia sẻ rộng với nhóm không trực tiếp phụ trách, làm tăng nguy cơ suy luận hành vi cá nhân, dùng sai mục đích và không thể đáp ứng yêu cầu xử lý dữ liệu cũ.”

### 40.2. Cần đánh giá

- Mức nhận diện, độ nhạy cảm, số chủ thể.
- Khả năng liên kết dữ liệu với nguồn khác.
- Tác động khi lưu quá lâu, xóa sai hoặc không xóa được.
- Các nhóm dễ chịu tác động hoặc dữ liệu trẻ em.
- Quyền và người nhận ở source và downstream.
- Khu vực lưu, vendor, DR, AI, model artifacts.
- Mục đích/điều kiện xử lý, quyền và minh bạch.
- Bằng chứng về kiểm soát đang thực thi.
- Rủi ro còn lại sau khi kiểm thử, không chỉ sau khi lên kế hoạch.

### 40.3. PIA/DPIA và review khi thay đổi

Khi thay đổi lớn về mục đích, dữ liệu nhạy cảm, AI/profiling, số chủ thể, bên nhận hoặc retention, cần sàng lọc đánh giá tác động theo **luật và chương trình áp dụng**. Không có một ngưỡng số ngày duy nhất trong bài để quyết định mọi DPIA.

### 40.4. Mục tiêu không phải xóa nhanh nhất bằng mọi giá

Retention đúng là **tối thiểu cần thiết và hợp pháp**, đồng thời bảo đảm tính chính xác, khả năng giải trình và quyền. Xóa dữ liệu đang thuộc hold có căn cứ có thể là lỗi nghiêm trọng không kém giữ dư dữ liệu.

## 41. Các chỉ số vận hành có ý nghĩa

| Chỉ số | Cách đo tham khảo | Điều cần tránh |
| --- | --- | --- |
| **Coverage lịch giữ** | Dataset/field có rule được duyệt / dataset liên quan đã kiểm kê. | Bỏ qua logs, AI, SaaS, backup. |
| **Unclassified data** | Nhóm dữ liệu thiếu purpose/trigger/owner. | Null không được biến thành lưu vô hạn. |
| **Overdue objects** | Bản quá hạn chưa xử lý theo policy, sau khi xét hold. | Đếm hold hợp lệ như lỗi không phân loại. |
| **Disposal success** | Bản được xử lý và đối soát / bản đủ điều kiện. | API accepted chưa là completed. |
| **Partial processing backlog** | Lỗi ở các downstream adapter. | Không gộp vào success chung. |
| **Hold review coverage** | Hold có owner, scope và review hiệu lực. | Hold vô hạn không giám sát. |
| **Restore regression coverage** | Lần khôi phục thử kiểm tra reapply quyền/xóa. | Không chỉ test restore dữ liệu vẫn đọc được. |
| **Vendor deletion tracking** | Bản cần xử lý có phản hồi/xác minh. | Không coi mọi attestation là kiểm toán độc lập. |
| **Trigger accuracy** | Record có mốc đáng tin theo policy. | Không chỉ dùng created_at cho mọi loại. |
| **Retention drift** | Dataset/region/service lệch policy. | Không chỉ xem một database. |
| **DSAR integration** | Yêu cầu quyền được tra và xử lý trên data lineage. | Không công bố raw hồ sơ người khác. |
| **Audit minimization** | Bằng chứng không chứa payload/secret thừa. | Không tạo kho PII phụ để tăng KPI. |
| **Unreviewed exceptions** | Hold hoặc retention override thiếu căn cứ. | Không coi số lượng thấp là tốt nếu không phát hiện. |

Mỗi chỉ số cần **mẫu số, owner, chu kỳ và hành động khắc phục**. Số 0 không chứng minh không có dữ liệu quá hạn nếu inventory chưa bao phủ đầy đủ.

## 42. Những sai lầm cần tránh

| Ngộ nhận | Vì sao không đúng? | Cách tốt hơn |
| --- | --- | --- |
| “Mọi dữ liệu tài khoản giữ cùng một hạn.” | Nhiều mục đích và nghĩa vụ. | Phân loại theo purpose/field. |
| “Tài khoản còn hoạt động nên giữ mọi event.” | Dữ liệu hành vi có mục đích riêng. | Trigger riêng cho raw event. |
| “Đóng tài khoản là xóa mọi thứ ngay.” | Có thể có chứng từ/chứng chỉ/hold hợp lệ. | Xử lý theo mục đích và scope. |
| “Archive là đã xóa.” | Dữ liệu vẫn tồn tại và có thể khôi phục. | Lịch archive và disposal riêng. |
| “Băm email là ẩn danh.” | Có thể dò/liên kết lại. | Đánh giá nhận diện thực tế. |
| “Mọi log cần giữ vô hạn để an toàn.” | Tăng rủi ro, không gắn mục đích. | Giữ đúng raw/case evidence theo nhu cầu. |
| “Có một nghĩa vụ giữ nên không xóa bất cứ cột nào.” | Nghĩa vụ có thể chỉ áp tập hẹp. | Tách trường và hạn chế quyền. |
| “Consent rút là mọi record phải xóa ngay.” | Các mục đích/nghĩa vụ khác có thể khác. | Xác định điều kiện theo purpose. |
| “Retention TTL trong DB áp cho warehouse và vendor.” | Bản sao có lifecycle riêng. | Data lineage và propagation. |
| “Đã soft delete là đã xóa hoàn toàn.” | Raw data vẫn còn ở nhiều nơi. | Mô tả cấp xử lý và xác minh. |
| “Backup giữ lâu bao nhiêu cũng được.” | Backup là bản sao có mục đích và lịch. | Lifecycle, quyền và restore safeguards. |
| “Chỉ cần sửa ngày expiry sau mỗi lần đọc.” | Dễ tạo lưu vô hạn. | Trigger được định nghĩa và test. |
| “Hold=true là lý do giữ vĩnh viễn.” | Thiếu scope, owner và review. | Hold có quyết định, ngày xem xét và release. |
| “Xóa xong ở source thì trả lời hoàn tất.” | Cache/export/vendor/backup có thể còn. | Reconciliation theo phạm vi. |
| “Dữ liệu AI tạo ra không phải dữ liệu cá nhân.” | Có thể liên quan cá nhân hoặc suy diễn. | Classification, retention và lineage. |
| “Có audit nghĩa là dữ liệu đã được xóa.” | Audit là dấu vết, chưa chứng minh các hệ thống. | Verifiable disposal và nêu giới hạn. |

## 43. Tình huống thực hành

### Tình huống A — Clickstream giữ theo hạn chứng chỉ

Dữ liệu click từng phút được giữ cùng thời hạn với certificate record vì chúng cùng học viên.

**Gợi ý:** Xem mục đích của clickstream và certificate, data minimization, trigger và việc chỉ giữ kết quả tối thiểu.

### Tình huống B — Ticket đóng nhưng file nhạy cảm còn

Support đã đóng vụ việc, nhưng ảnh giấy tờ vẫn ở cloud ticket và export.

**Gợi ý:** File có thể có retention riêng; xử lý source, object, vendor và bản sao.

### Tình huống C — Tài khoản nghỉ học

Học viên rời chương trình mà không hoàn thành nên không có course_completed_at, job xóa không bao giờ kích hoạt.

**Gợi ý:** Cần trigger cho withdrawn/relationship ended hoặc trạng thái riêng, không phụ thuộc một mốc không bao giờ đến.

### Tình huống D — Rút lựa chọn marketing

Người dùng rút đồng ý nhận quảng cáo nhưng vẫn học và đăng nhập bình thường.

**Gợi ý:** Dừng xử lý mục đích liên quan, không xóa dữ liệu auth khi vẫn có điều kiện riêng. Xem bằng chứng lựa chọn theo mục đích.

### Tình huống E — Legal hold toàn hệ thống

Một vụ khiếu nại của một người khiến quản trị bật giữ toàn bộ database và log vô hạn.

**Gợi ý:** Hold cần phạm vi chủ thể/dữ liệu/khoảng thời gian, owner và review; dữ liệu ngoài scope tiếp tục theo lịch.

### Tình huống F — Dữ liệu restore hồi sinh

Bản backup cũ đưa dữ liệu đã xử lý xóa trở lại search index và AI feature store.

**Gợi ý:** Restore phải tái áp dụng deletion/restriction state trước khi consumer dùng lại.

### Tình huống G — File DSAR vẫn có link

Sau khi gửi bản sao cho người đủ quyền, link còn tải được trong thời gian không xác định.

**Gợi ý:** File delivery có TTL/ACL và trách nhiệm riêng, khác hồ sơ DSAR.

### Tình huống H — AI training dataset không có owner

Một nhóm giữ embedding và prompt nhiều năm sau khi model thử nghiệm kết thúc vì “sẽ nghiên cứu tiếp”.

**Gợi ý:** Cần mục đích mới/đánh giá, owner, retention, data class, vendor và xử lý output/model artifacts.

### Tình huống I — Xóa nhầm hồ sơ chứng chỉ

Job xóa account xóa luôn certificate ledger, khiến người học không xác minh được bằng cấp đã cấp dù quy trình có điều kiện cần lưu.

**Gợi ý:** Tách record theo mục đích và scope; có negative tests và chính sách hợp lệ trước xóa.

### Tình huống J — Log gỡ lỗi bị gửi sang vendor

Ứng dụng xóa log trong production nhưng APM vendor còn giữ payload đã xuất.

**Gợi ý:** Data-flow inventory, vendor retention, data minimization trước ghi và đối soát bản nhận.

### Tình huống K — Thời hạn thay đổi sau khi triển khai

Một chính sách mới giảm thời hạn cho raw analytics, nhưng 10 năm dữ liệu cũ vẫn ở warehouse.

**Gợi ý:** Cần migration/backfill có kiểm soát và giải quyết hồ sơ cũ, không chỉ áp rule cho dữ liệu mới.

### Tình huống L — Một báo cáo nhỏ nhận diện được người

Nhóm Data giữ báo cáo tổng hợp một khóa chỉ có một học viên và coi không cần privacy retention.

**Gợi ý:** Đánh giá re-identification qua nhóm nhỏ/bộ lọc chồng lặp.

### Tình huống M — Email hỗ trợ tái kích hoạt expiry

Mỗi lần bot gửi auto-reply, last_activity được cập nhật và ticket không bao giờ quá hạn.

**Gợi ý:** Định nghĩa trigger bằng hoạt động nghiệp vụ hợp lệ, không phải mọi automation.

### Tình huống N — Job xóa chỉ chạy một lần

Một lần purge lỗi object storage, hệ thống vẫn đánh dấu completed và không retry.

**Gợi ý:** Trạng thái partial, idempotency, queue và reconciliation theo adapter.

## 44. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao cùng người học có thể có nhiều thời hạn lưu giữ?

*Gợi ý:* Nhiều loại dữ liệu phục vụ các mục đích, trigger và nghĩa vụ khác nhau.

**Câu 2.** Một bản archive có được coi đã xóa hoàn toàn không?

*Gợi ý:* Không; dữ liệu vẫn tồn tại và có thể khôi phục.

**Câu 3.** Vì sao retention trigger quan trọng không kém con số ngày/năm?

*Gợi ý:* Không biết tính từ sự kiện nào thì không thể quyết định hết hạn nhất quán.

**Câu 4.** Có thể reset hạn log khi nhân viên đọc nó không?

*Gợi ý:* Không tự động; phải có trigger hợp lệ theo policy.

**Câu 5.** Một legal hold cho ticket A có kéo dài tất cả dữ liệu của học viên A không?

*Gợi ý:* Không mặc định. Phải theo phạm vi và điều kiện giữ đã xác định.

**Câu 6.** Nếu account bị xóa, chứng chỉ có phải luôn bị xóa cùng lúc?

*Gợi ý:* Tùy mục đích/nghĩa vụ và phạm vi; cần đánh giá loại chứng chỉ.

**Câu 7.** Tại sao security log và debug log có thể có lịch khác nhau?

*Gợi ý:* Mục đích, mức chi tiết và rủi ro khác nhau.

**Câu 8.** Hash email có làm dữ liệu tự thành ẩn danh không?

*Gợi ý:* Không; có thể dò hoặc liên kết qua dữ liệu bổ trợ.

**Câu 9.** Khi database đã purge, những nơi nào còn cần xem xét?

*Gợi ý:* Cache, index, queue, BI, export, AI, backup, vendor và thiết bị.

**Câu 10.** Nếu job xóa một phần thành công, có được ghi hoàn tất không?

*Gợi ý:* Không. Phải theo dõi phần pending và đối soát.

**Câu 11.** Rút consent của một mục đích có thể ảnh hưởng hoạt động khác không?

*Gợi ý:* Phải xét điều kiện từng mục đích; không tự áp chung hay bỏ qua mục đích liên quan.

**Câu 12.** Vì sao phải test dữ liệu chưa hết hạn?

*Gợi ý:* Để ngăn xóa nhầm thông tin vẫn cần giữ hợp lệ.

**Câu 13.** Khi quy tắc thay đổi, xử lý dữ liệu cũ thế nào?

*Gợi ý:* Có review áp dụng lịch sử, migration/recalculation, exception và test.

**Câu 14.** Retention schedule tốt cần gắn với Privacy by Design như thế nào?

*Gợi ý:* Mục đích ngay từ thiết kế, tối thiểu hóa, quyền, quản lý bản sao, xóa và kiểm chứng.

## 45. Checklist triển khai thời hạn theo loại dữ liệu

### 45.1. Trước khi duyệt lịch

- [ ] Đã kiểm kê dữ liệu ở database, file, log, analytics, AI và bản sao.
- [ ] Mỗi data category có mục đích và owner rõ ràng.
- [ ] Không có mục đích “giữ để tương lai có thể cần” không xác định.
- [ ] Đã xác định luật, hợp đồng và nghĩa vụ áp dụng cho phạm vi cụ thể.
- [ ] Dữ liệu nhạy cảm/trẻ em/người thứ ba được xem xét khi liên quan.
- [ ] Đã phân biệt raw events, kết quả cuối, chứng chỉ và chứng cứ.
- [ ] Có trigger với nguồn dữ liệu, timezone và cách tính nhất quán.
- [ ] Không dùng duration trống làm phép giữ vô hạn.
- [ ] Các trường khác mục đích trong một bảng có phương án tách/giảm phù hợp.
- [ ] Có retention action và lịch review, không chỉ expiry date.
- [ ] Có approver và policy version; chưa duyệt không tự kích hoạt purge.
- [ ] Có xác định trigger cho người bỏ dở/đóng quan hệ, không chỉ người hoàn thành.

### 45.2. Hệ thống và bản sao

- [ ] Có mapping tới object storage, cache, search index, queue và DLQ.
- [ ] Warehouse, BI, export, notebook và model artifacts có quy tắc.
- [ ] Vendor/cloud/subprocessor có điều kiện và trách nhiệm retention.
- [ ] Backup/replica/DR có lifecycle và kế hoạch restore không tái sinh dữ liệu.
- [ ] Dữ liệu ở thiết bị offline/managed workspace được xem xét.
- [ ] Có quyền phân biệt active processing với chỉ giữ để chứng minh nghĩa vụ.
- [ ] Không dùng chuyển archive như bằng chứng dữ liệu đã xóa.
- [ ] Có cơ chế xử lý bản xuất tạm và link hết hạn.
- [ ] Có khả năng xử lý đổi mục đích, schema, region và người nhận.

### 45.3. Quyền và ngoại lệ

- [ ] Yêu cầu xóa/đính chính/hạn chế được xem theo luật và bối cảnh.
- [ ] Hồ sơ consent và notice có lịch riêng phục vụ mục đích phù hợp.
- [ ] Hồ sơ DSAR tách metadata khỏi bản export hoặc giấy tờ xác minh.
- [ ] Hold có căn cứ, phạm vi, owner, quyền và review date.
- [ ] Release hold tính lại theo rule, không tự reset hạn.
- [ ] Giữ do nghĩa vụ không được dùng cho mục đích khác vô điều kiện.
- [ ] Có quy trình phản hồi đúng về phần đã xử lý và ngoại lệ.

### 45.4. Thực thi và kiểm thử

- [ ] Có policy registry, version và owner.
- [ ] Trigger event đáng tin cậy và idempotent.
- [ ] Disposal job có scope, dry run/validation khi cần và cơ chế retry.
- [ ] Có test bảo vệ dữ liệu chưa hết hạn và có hold.
- [ ] Có test partial failure, race condition, calendar/timezone.
- [ ] Có test nhiều mục đích và field-level retention.
- [ ] Có test xóa ở source, cache, index, BI và export.
- [ ] Có game day restore/DR phù hợp và kiểm tra tombstone.
- [ ] Audit không sao chép raw data đã xử lý hoặc token.
- [ ] Có reconciliation về những nơi pending/unknown.
- [ ] Có cảnh báo overdue, orphan data và policy drift.
- [ ] Có runbook và owner xử lý dữ liệu quá hạn, xóa nhầm hoặc không thể xóa.

## 46. Tổng kết

**Thời hạn theo loại dữ liệu** chuyển nguyên tắc lưu giữ có giới hạn thành **lịch có thể thực thi và kiểm chứng**. Một record không chỉ có tên bảng và ngày tạo; nó gắn với **mục đích, nhóm dữ liệu, nghĩa vụ, trigger, phạm vi, người nhận, bản sao và hành động khi hết hạn**. Vì vậy, hồ sơ tài khoản, tiến độ, raw event, điểm số, chứng chỉ, support, consent, DSAR, log, AI và backup không nên mặc định dùng chung một đồng hồ.

Một hệ thống tốt không chỉ **xóa khi quá hạn**, mà còn **giữ đúng những phần đang có nghĩa vụ lưu**, giới hạn quyền khi chỉ còn mục đích chứng minh, xử lý yêu cầu chủ thể theo điều kiện, tránh bản sao bị quên và **kiểm thử việc dữ liệu không tái xuất hiện sau restore hoặc replay**. Legal hold phải có scope và review, trong khi việc tách dữ liệu theo mục đích giúp tránh cả giữ thừa lẫn xóa nhầm.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, retention schedule là thực hành **Privacy by Design** trên toàn vòng đời dữ liệu: **chỉ thu cần thiết, minh bạch mục đích, quản lý người nhận, giới hạn xử lý, hỗ trợ quyền, giảm dữ liệu lưu giữ và chứng minh việc xóa/hạn chế trong phạm vi có thể xác minh**.

**Kết luận:** Lịch giữ tốt không phải bảng có nhiều con số nhất, mà là **một tập quyết định có căn cứ, đúng loại dữ liệu và mục đích, có trigger rõ, triển khai tới cả bản sao, có ngoại lệ giới hạn và bằng chứng rằng hệ thống thực sự xử lý dữ liệu khi không còn lý do giữ**.

