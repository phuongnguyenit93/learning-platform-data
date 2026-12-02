# Special category data

## 1. Khái niệm và mục tiêu bài học

**Special category data** là thuật ngữ thường gặp trong quản trị quyền riêng tư, đặc biệt trong **Quy định chung về bảo vệ dữ liệu của Liên minh châu Âu (GDPR)**, để chỉ một số **nhóm dữ liệu cá nhân cần điều kiện xử lý và biện pháp bảo vệ đặc biệt**. Chúng có thể tiết lộ những thuộc tính có nguy cơ gây phân biệt đối xử, xâm phạm quyền riêng tư, tổn hại danh dự hoặc ảnh hưởng nghiêm trọng đến cá nhân nếu bị sử dụng sai.

Trong chương **Phân loại mức độ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nhận diện special category data giúp gắn nhãn nhạy cảm chính xác và chọn chính sách tối thiểu hóa phù hợp. Phạm vi module bao gồm kiểm kê dữ liệu, xác định mục đích sử dụng và phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử suốt vòng đời.

Một điểm rất quan trọng: **“special category” là một cách phân nhóm theo quy định áp dụng; “Confidential/Restricted” là nhãn bảo vệ do tổ chức định nghĩa**. Hai cách phân nhóm liên quan nhưng không thể dùng thay thế cho nhau. Một dữ liệu có thể không thuộc danh mục pháp lý “special category” mà vẫn cần bảo vệ ở mức rất cao, ví dụ mật khẩu hay khóa bí mật.

Sau bài học, người học có thể:

1. Nhận diện các nhóm special category data điển hình và những trường hợp cần đánh giá ngữ cảnh.
2. Phân biệt **nhóm dữ liệu theo quy định**, **mức phân loại nội bộ** và **rủi ro của một hoạt động xử lý cụ thể**.
3. Xác định dữ liệu nhạy cảm **trực tiếp, suy luận và dẫn xuất**, kể cả khi không có trường tên người.
4. Gắn nhãn, áp dụng quy tắc nâng mức, kiểm soát chia sẻ và tối thiểu hóa theo mục đích.
5. Thiết kế bảo vệ cho API, hệ thống phân tích, log, test, backup, retention và xóa.
6. Xây dựng một hồ sơ quyết định có thẩm quyền, bằng chứng và quy trình rà soát khi nguồn dữ liệu hoặc mục đích thay đổi.

## 2. Những nhóm dữ liệu nào có thể là special category data?

Khi nói theo ngữ cảnh **GDPR Điều 9**, các nhóm dữ liệu cá nhân đặc biệt bao gồm dữ liệu tiết lộ hoặc liên quan đến:

| Nhóm trong ngữ cảnh GDPR | Ví dụ minh họa | Điểm cần lưu ý |
| --- | --- | --- |
| **Nguồn gốc chủng tộc hoặc dân tộc** | Trường khai báo hoặc dữ liệu suy ra nguồn gốc dân tộc của một cá nhân | Không thu chỉ vì tiện phân nhóm khách hàng; cần mục đích và điều kiện áp dụng |
| **Quan điểm chính trị** | Bản ghi cho thấy quan điểm hoặc hoạt động chính trị của cá nhân | Kể cả suy luận từ hành vi cũng có thể tiết lộ thông tin nhạy cảm |
| **Niềm tin tôn giáo hoặc triết học** | Thông tin thể hiện niềm tin tôn giáo cụ thể | Một lựa chọn nhu cầu dịch vụ có thể tiết lộ niềm tin tùy ngữ cảnh |
| **Tư cách thành viên công đoàn** | Dữ liệu xác định một người là thành viên công đoàn | Hồ sơ nhân sự, khấu trừ phí hoặc nhóm được hưởng quyền lợi có thể tạo dấu vết |
| **Dữ liệu di truyền** | Đặc điểm di truyền thu từ mẫu phân tích | Có thể liên quan người thân sinh học, không chỉ cá nhân cung cấp mẫu |
| **Dữ liệu sinh trắc học dùng để định danh duy nhất** | Mẫu khuôn mặt hoặc vân tay được xử lý để nhận dạng/xác thực một người | Ảnh chân dung thông thường không tự động thuộc nhóm này trong mọi cách dùng; mục đích và phương pháp xử lý là yếu tố quyết định |
| **Dữ liệu về sức khỏe** | Chẩn đoán, tình trạng điều trị, chỉ số xét nghiệm liên hệ với cá nhân | Có thể gồm thông tin gián tiếp tiết lộ tình trạng sức khỏe |
| **Dữ liệu về đời sống tình dục hoặc xu hướng tính dục** | Thông tin riêng tư thuộc các chủ đề này | Việc tiết lộ trái phép có thể gây tổn hại nghiêm trọng |

Danh sách trên mô tả **thuật ngữ GDPR**, không phải danh mục tự động áp dụng cho mọi quốc gia. Các khung pháp luật và chính sách nội bộ có thể có cách phân nhóm khác nhau; chẳng hạn dữ liệu tài chính, vị trí, định danh hoặc thông tin trẻ em có thể chịu yêu cầu bổ sung dù không nằm trong đúng danh sách Điều 9 của GDPR.

### 2.1. Những nhóm dễ nhầm

| Loại dữ liệu | Có mặc nhiên là special category theo Điều 9 GDPR? | Cách xử lý thực tế |
| --- | --- | --- |
| **Mật khẩu, token, khóa API** | Không chỉ vì chúng là secret | Bảo vệ nghiêm ngặt như bí mật xác thực; không log hoặc chia sẻ không cần thiết |
| **Số định danh, email, số điện thoại** | Không tự động | Vẫn là dữ liệu có khả năng nhận dạng; phân loại theo ngữ cảnh và yêu cầu áp dụng |
| **Lịch sử thanh toán hoặc dữ liệu ngân hàng** | Không tự động | Có thể cực kỳ nhạy cảm, chịu quy định và chính sách riêng |
| **Vị trí và lịch sử di chuyển** | Không tự động | Có thể suy ra nơi khám bệnh, niềm tin hoặc hành vi riêng tư; đánh giá khả năng suy luận |
| **Dữ liệu về án tích và hành vi phạm tội** | Không nằm trong cùng nhóm Điều 9; GDPR có điều khoản riêng về nhóm này | Không coi là “bình thường”; áp dụng chế độ xử lý đặc thù khi cần |
| **Ảnh chân dung** | Không nhất thiết | Nếu dùng xử lý sinh trắc để nhận dạng duy nhất, cần đánh giá theo nhóm đó |
| **Dữ liệu của trẻ em** | Không tự động chỉ vì độ tuổi | Có thể phát sinh yêu cầu bảo vệ bổ sung theo quy định áp dụng và mức rủi ro |
| **Báo cáo thống kê đã tổng hợp** | Phụ thuộc khả năng liên kết với cá nhân | Cần kiểm tra nhóm quá nhỏ, truy vấn chồng lấn và khả năng tái nhận dạng |

**Không đánh đồng “không thuộc special category” với “được tự do công khai”**. Ví dụ, mã thông báo cho phép truy cập hệ thống có thể là tài sản cần mức bảo vệ cao nhất dù không phải dữ liệu về sức khỏe, công đoàn hay di truyền.

## 3. Nhạy cảm phụ thuộc cả nội dung lẫn cách xử lý

Một hệ thống không nên chỉ dựa vào tên cột để phát hiện dữ liệu đặc biệt. Có ít nhất ba cách thông tin nhạy cảm xuất hiện:

1. **Trực tiếp:** trường medical_diagnosis ghi rõ chẩn đoán; trường union_membership ghi tư cách công đoàn.
2. **Gián tiếp hoặc suy luận:** danh sách người tham gia chương trình điều trị chuyên biệt, mô hình dự đoán tình trạng sức khỏe, kết quả phân loại hành vi có thể tiết lộ thuộc tính nhạy cảm.
3. **Do ghép nối:** dữ liệu lịch hẹn, địa điểm và định danh tưởng như ít nhạy cảm khi đứng riêng có thể tiết lộ việc một cá nhân đến cơ sở y tế hoặc tham gia một hoạt động riêng tư.

### 3.1. Ví dụ về sinh trắc học

Một ảnh chân dung được lưu để hiển thị ảnh đại diện là dữ liệu cá nhân cần bảo vệ theo ngữ cảnh. Khi cùng ảnh đó được chuyển thành **mẫu đặc trưng sinh trắc** và xử lý nhằm **định danh duy nhất** người dùng, cách dùng đã thay đổi bản chất rủi ro và có thể thuộc nhóm special category theo GDPR.

Khi lập inventory, ngoài nhãn **biometric** cần ghi **mục đích**: hiển thị ảnh, xác thực một-một hay nhận dạng một-nhiều; vì mục đích ảnh hưởng cách xác định nhóm dữ liệu và nghĩa vụ xử lý. Không thể chỉ nhìn phần mở rộng tệp JPG hoặc kích thước ảnh mà kết luận.

### 3.2. Ví dụ về dữ liệu sức khỏe dẫn xuất

Một ứng dụng đặt lịch khám có các trường:

~~~json
{
  "appointmentId": "APT-204",
  "patientRef": "P-018",
  "department": "Specialist Unit",
  "appointmentTime": "2026-12-02T09:00:00+07:00"
}
~~~

Dù không có chẩn đoán, **khoa khám hoặc loại dịch vụ** có thể tiết lộ thông tin về sức khỏe khi liên kết với một người. Việc thay tên bằng patientRef là **giả danh hóa (pseudonymization)** trong nhiều tình huống, không tự động làm dữ liệu thành ẩn danh.

Nhóm phân loại cần xét **những gì một người nhận có thể suy luận hợp lý**, kể cả khi nguồn dữ liệu dùng mã số thay cho tên. Một dashboard thống kê chi tiết đến từng cá nhân hoặc những nhóm rất nhỏ cũng có thể làm lộ thông tin từ dữ liệu dẫn xuất.

### 3.3. Dữ liệu công khai và dữ liệu được người dùng chủ động cung cấp

Việc một cá nhân từng chia sẻ thông tin nhạy cảm trên Internet **không tự động cho phép** mọi tổ chức thu thập, lập hồ sơ, ghép nối và tái sử dụng tùy ý. Một số quy định có ngoại lệ hoặc điều kiện riêng cho thông tin được cá nhân công khai rõ ràng, nhưng phải kiểm tra **đúng điều kiện áp dụng**, mục đích, tính cần thiết và phạm vi xử lý.

**Được nhìn thấy không có nghĩa được phép xử lý cho bất kỳ mục đích nào.** Phân loại và kiểm soát cần bám vào tác động khi thông tin được dùng sai hoặc tiết lộ tới người không có quyền, không chỉ tình trạng một trang web có thể truy cập.

## 4. Phân loại theo mức bảo vệ: từ nhóm pháp lý đến nhãn nội bộ

Một tổ chức thường có thang nhãn như Public, Internal, Confidential, Restricted. Nhãn phản ánh **hậu quả** nếu dữ liệu bị tiết lộ, sửa, sử dụng sai hoặc mất khả dụng; nhóm special category phản ánh **tính chất dữ liệu và điều kiện xử lý theo quy định**. Hai thuộc tính nên được quản lý **độc lập nhưng liên kết** trong catalog.

Ví dụ thang minh họa:

| Mức nội bộ | Nhãn | Đặc điểm chung | Hành động điển hình |
| --- | --- | --- | --- |
| **L0** | Công khai | Nội dung đã được phép công bố, tác động tiết lộ thấp | Bảo vệ tính toàn vẹn, quản lý phiên bản và quyền công bố |
| **L1** | Nội bộ | Chỉ sử dụng nội bộ, tác động tiết lộ hạn chế | Hạn chế truy cập theo danh tính, không chia sẻ tự do |
| **L2** | Mật | Thông tin cá nhân/nghiệp vụ có thể gây hại đáng kể khi xâm phạm | Quyền theo nhiệm vụ, masking, bảo vệ khi lưu/truyền, kiểm soát export |
| **L3** | Hạn chế nghiêm ngặt | Sự cố có thể gây hại rất nghiêm trọng, bao gồm nhiều nhóm dữ liệu đặc biệt hoặc secret quan trọng | Quyền tối thiểu, phê duyệt cụ thể, kiểm toán chặt, giới hạn sao chép và người nhận |

Đây là **khung mẫu của tổ chức để học cách thiết kế chính sách**, không phải các mức do GDPR quy định. Tổ chức phải tự định nghĩa mức sàn và quy tắc nâng mức, đồng thời tuân theo các yêu cầu cụ thể của pháp luật áp dụng.

### 4.1. Quy tắc định mức đối với special category data

Trong một chính sách mẫu, có thể đặt **mức bảo vệ mặc định nghiêm ngặt (ví dụ L3)** cho dữ liệu special category **liên kết được với cá nhân**, rồi yêu cầu owner và bộ phận privacy/security xem xét từng trường hợp, thay vì để một kỹ sư tự hạ mức vì cần làm báo cáo.

Việc xác định mức có thể phụ thuộc vào:

- **Tác động lên cá nhân:** khả năng phân biệt đối xử, kỳ thị, tổn hại tài chính/tinh thần hoặc mất kiểm soát thông tin riêng tư.
- **Định danh và liên kết:** có tên trực tiếp, mã thay thế, khóa ánh xạ, siêu dữ liệu hay nguồn ngoài cho phép tái nhận dạng không?
- **Phạm vi và độ chi tiết:** một bản ghi, một tập dữ liệu lớn, lịch sử lâu dài, dữ liệu nhiều chiều hoặc dữ liệu về nhóm nhỏ.
- **Mục đích:** dịch vụ điều trị trực tiếp, thống kê theo vùng hay hồ sơ suy luận về cá nhân.
- **Bên được nhận:** bác sĩ phụ trách, hệ thống điều phối, nhà cung cấp công nghệ, nhóm quảng cáo hoặc bên thứ ba khác.
- **Điều kiện bắt buộc:** nghĩa vụ pháp lý, hợp đồng, chính sách nội bộ và những giới hạn không thể bỏ qua chỉ vì có phê duyệt nghiệp vụ.

**Lấy chiều tác động nghiêm trọng nhất có căn cứ** để đánh giá mức bảo vệ. Mã hóa, quyền truy cập và lưu trong mạng nội bộ có thể giảm rủi ro của một kịch bản nhưng **không tự đổi bản chất của dữ liệu gốc**.

### 4.2. Đánh giá riêng dữ liệu dẫn xuất

Đối với bảng thống kê số người sử dụng một dịch vụ y tế theo tháng:

- Nếu vẫn có hàng/cột, bộ lọc hoặc nhóm quá nhỏ khiến xác định hoặc suy ra một cá nhân, cần tiếp tục coi là dữ liệu nhạy cảm có liên kết cá nhân.
- Nếu đã tổng hợp đủ, loại bỏ khả năng liên kết hợp lý và được phê duyệt theo chính sách, tập kết quả có thể được đánh giá nhãn riêng.
- Nếu cần giữ khóa ánh xạ ở nơi khác, bảng dùng mã giả thường vẫn là **dữ liệu cá nhân**, vì có cơ chế liên kết ngược.
- Nếu tăng độ chi tiết hoặc ghép lại dữ liệu từ nguồn khác, phải **đánh giá lại nhãn và mục đích**, ngay cả khi bảng từng được phân loại thấp hơn.

## 5. Special category data và điều kiện xử lý

Trong ngữ cảnh GDPR, xử lý dữ liệu thuộc các nhóm của **Điều 9** thường chịu một **chế độ hạn chế riêng với các điều kiện ngoại lệ cụ thể**, và vẫn cần có **căn cứ xử lý phù hợp theo Điều 6** khi áp dụng. Không thể chỉ ghi “lợi ích kinh doanh” vào ticket rồi coi như đủ điều kiện xử lý nhóm đặc biệt.

Các ví dụ điều kiện được quy định có thể liên quan đến sự đồng ý rõ ràng trong trường hợp phù hợp, nghĩa vụ pháp luật, bảo vệ lợi ích sống còn trong điều kiện xác định, chăm sóc y tế, lợi ích công cộng đáng kể hoặc nghiên cứu với bảo đảm bắt buộc; **mỗi điều kiện có yêu cầu riêng**. Không nên chọn ngoại lệ theo tên nghe có vẻ gần đúng. Các trường hợp xử lý liên quan lao động, y tế, dữ liệu công khai hay nghiên cứu cần được bộ phận có thẩm quyền xác nhận phạm vi và điều kiện áp dụng.

Ở Việt Nam hoặc các khu vực pháp lý khác, **định nghĩa dữ liệu cá nhân nhạy cảm, căn cứ xử lý và nghĩa vụ bảo vệ có thể khác**, đồng thời có thể thay đổi theo văn bản hiện hành. Vì vậy, thiết kế kỹ thuật nên lưu **tham chiếu đến kết quả rà soát pháp lý đã được phê duyệt cho đúng vùng áp dụng**, thay vì nhúng cứng một danh sách ngoại lệ của một quốc gia để dùng trên toàn cầu.

### 5.1. Bốn quyết định không được nhập làm một

| Quyết định | Câu hỏi | Ai kiểm tra theo quy trình điển hình? |
| --- | --- | --- |
| **Có cần xử lý?** | Mục đích có cụ thể, hoạt động có thật sự cần trường này, có phương án ít dữ liệu hơn? | Business owner, data steward, data owner |
| **Có được phép xử lý?** | Có đáp ứng các căn cứ, điều kiện đặc biệt, thông báo hoặc nghĩa vụ áp dụng? | Privacy/legal/compliance và bên có thẩm quyền |
| **Cần bảo vệ ở mức nào?** | Nếu tiết lộ hoặc sử dụng sai sẽ gây hại gì? | Data owner phối hợp security và steward |
| **Ai được truy cập thực tế?** | Trong request hiện tại, danh tính, vai trò, mục đích và bản ghi có đúng phạm vi? | Chính sách IAM/API, ứng dụng và custodian |

**Sự đồng ý của cá nhân**, nếu là điều kiện cần trong tình huống cụ thể, **không thay thế** tối thiểu hóa, an ninh hệ thống, giới hạn mục đích hoặc các nghĩa vụ khác. Tương tự, phê duyệt của data owner không thể tự tạo căn cứ xử lý hợp lệ.

### 5.2. Đánh giá tác động và xử lý ở quy mô lớn

Khi hoạt động có nguy cơ cao, tổ chức có thể phải thực hiện các đánh giá tác động về bảo vệ dữ liệu hoặc quy trình tương đương theo quy định áp dụng. Các yếu tố cảnh báo gồm: xử lý dữ liệu đặc biệt ở quy mô lớn; ghép nhiều nguồn để suy luận; theo dõi, phân loại hoặc ra quyết định ảnh hưởng đáng kể đến cá nhân; đưa dữ liệu cho nhiều nhà cung cấp; chuyển vùng lưu hoặc mục đích mới.

Đánh giá tác động là một **quy trình nhận diện, giảm thiểu và ghi nhận rủi ro**, không phải giấy phép bỏ qua điều kiện xử lý. Nếu mức rủi ro còn lại vượt ngưỡng chấp nhận hoặc chưa đáp ứng điều kiện bắt buộc, hoạt động phải được điều chỉnh hoặc chuyển thẩm quyền xử lý trước khi triển khai.

## 6. Kiểm kê: nhận diện dữ liệu đặc biệt ở cả cấp trường và cấp luồng

Điểm khởi đầu là **data inventory**: hệ thống, dữ liệu logic, nguồn, bảng/trường, API, các điểm sao chép, chủ sở hữu, mục đích và người nhận. Một danh sách “có dữ liệu sức khỏe ở database A” chưa đủ để đảm bảo không có cùng dữ liệu trong log, queue, backup hoặc báo cáo.

### 6.1. Những vị trí dễ bỏ sót

| Vị trí | Cách special category data có thể xuất hiện | Việc cần xác minh |
| --- | --- | --- |
| **Database nguồn** | Thông tin sức khỏe, kết quả xét nghiệm, sinh trắc và định danh | Cột nào có dữ liệu, nhãn, quyền, retention |
| **API và webhook** | Payload trả quá nhiều trường, vô tình gửi chẩn đoán cho bên không cần | Hợp đồng trường, vai trò, phạm vi bản ghi, người nhận |
| **Log và tracing** | Request/response, error report, header hoặc truy vấn chứa thông tin nhạy cảm | Quy tắc không log, redaction tại nguồn, storage/archive |
| **Cache, queue, dead-letter queue** | Bản sao tạm sống lâu hơn phiên xử lý, payload lỗi không được dọn | TTL, quyền xem payload, retry và dọn dữ liệu |
| **BI, analytics, mô hình AI** | Dữ liệu dẫn xuất dự báo sức khỏe hoặc suy luận đặc điểm nhạy cảm | Tính cần thiết, mô hình ra quyết định, khả năng tái nhận dạng |
| **Search index/embedding** | Chỉ mục của hồ sơ nhạy cảm hoặc tệp tài liệu có tên người | Quyền truy vấn, liên kết nguồn, xóa và đánh giá đầu ra |
| **Môi trường thử nghiệm** | Snapshot production được đưa vào staging | Dữ liệu giả lập, secret test, thời hạn và ngoại lệ |
| **Backup và archive** | Bản copy nguyên vẹn, gồm dữ liệu đã xóa ở nguồn | Quyền restore, vòng đời, vùng lưu và kế hoạch khi khôi phục |
| **Bên thứ ba** | SaaS hỗ trợ, dịch vụ thống kê, nhà cung cấp hạ tầng | Hợp đồng, mục đích, nơi lưu, subprocessor, chia sẻ tiếp, xóa |

### 6.2. Sơ đồ dữ liệu minh họa

~~~mermaid
flowchart TD
    INPUT[Người dùng cung cấp thông tin khám] --> APP[Ứng dụng tiếp nhận]
    APP --> DB[(Hồ sơ sức khỏe: nhãn hạn chế)]
    DB --> CARE[Chức năng chuyên môn có quyền]
    APP --> EVENT[Log: mã yêu cầu và trạng thái]
    DB --> AGG[Xử lý tổng hợp đã kiểm tra]
    AGG --> BI[Thống kê: không có định danh cá nhân]
    DB --> BACKUP[(Backup có lịch hết hạn)]
    SYN[Dữ liệu giả lập] --> TEST[(Môi trường kiểm thử)]
    DB --> DELETE[Xóa/khử nhận dạng khi đủ điều kiện]
~~~

Sơ đồ là kiến trúc **dự kiến**. Trong triển khai, phải kiểm thử rằng log không chứa payload sức khỏe gốc và BI thực sự không cho suy luận về cá nhân. Mỗi bản sao hoặc bên nhận cần được mô tả trong data map, kể cả khi chỉ tồn tại tạm thời.

## 7. Mẫu metadata cho special category data

Không nên đưa thông tin nhạy cảm thật vào data catalog để “chứng minh nhãn”. Catalog chỉ cần **mô tả loại dữ liệu, phạm vi, nguồn và bằng chứng**. Ví dụ dưới đây là schema minh họa:

~~~yaml
asset_id: care.appointment_detail
display_name: "Thông tin phục vụ đặt lịch chuyên môn"
data_owner: clinical-operations-owner
data_steward: clinical-domain-steward
technical_owner: care-platform-team
environment: production
personal_data: true
special_category:
  category: health_data
  applies: true
  jurisdiction_review_ref: approved-applicable-rules-review
internal_classification: RESTRICTED
classification_reason: >
  Thông tin liên kết được với cá nhân và có thể tiết lộ
  việc sử dụng dịch vụ chăm sóc sức khỏe.
fields:
  - name: patient_ref
    purpose: identify_own_appointment
    linkage_risk: true
  - name: department
    purpose: route_appointment_to_appropriate_service
    reveals_sensitive_context: true
  - name: appointment_time
    purpose: schedule_appointment
    linkage_risk: true
approved_purposes:
  - schedule_and_manage_appointment
permitted_recipients:
  - role: authorized-scheduling-staff
    record_scope: assigned_appointments_only
  - role: authorized-clinical-team
    record_scope: assigned_patient_care_only
processing_condition_review_ref: approved-purpose-and-legal-review
controls:
  - server_side_field_and_record_authorization
  - audit_access_without_sensitive_payload
  - encryption_and_managed_key_access
  - restricted_export
  - synthetic_data_for_test
retention_rule_ref: approved-care-record-retention
deletion_workflow_ref: approved-care-erasure-workflow
storage_locations:
  - care-primary-db
  - care-controlled-backup
review_triggers:
  - new_purpose
  - new_recipient
  - new_sensitive_field
  - changed_retention
  - model_inference_added
~~~

Các chuỗi như approved-purpose-and-legal-review và approved-care-record-retention chỉ là **tham chiếu ví dụ**. Trên hệ thống thật, chúng phải trỏ đến hồ sơ đánh giá hợp lệ, bao gồm vùng pháp lý và phiên bản quyết định. Mẫu không thể hiện việc phê duyệt hay đáp ứng pháp luật đã xảy ra.

### 7.1. Gắn nhãn nhiều chiều thay vì chỉ một cờ

Một trường như department có thể có:

- **Category tag:** health_data hoặc potentially_health_revealing.
- **Internal protection level:** Restricted.
- **Purpose tag:** schedule_and_manage_appointment.
- **Scope tag:** assigned_appointments_only.
- **Control tags:** suppress_in_logs, mask_in_support_ui, no_test_copy.
- **Review status:** confirmed, pending_review hoặc requires_privacy_review.

Cấu trúc này giúp kiểm soát **vì sao dữ liệu được xử lý**, thay vì chỉ biết một cột có giá trị sensitive=true. Thẻ nhãn cần gắn với **nơi dữ liệu được biến đổi và sao chép**, không chỉ bảng gốc.

## 8. Tối thiểu hóa dữ liệu đặc biệt theo mục đích

Đối với special category data, việc ưu tiên **không thu, không sao chép, không chia sẻ hoặc không lưu khi chưa cần** thường mang lại lợi ích bảo vệ rõ rệt. Cần xét từng chiều:

| Chiều tối thiểu hóa | Câu hỏi | Phương án minh họa |
| --- | --- | --- |
| **Có thu không?** | Chức năng bắt buộc biết thông tin sức khỏe này? | Không hỏi chẩn đoán nếu đặt lịch chỉ cần giờ và loại dịch vụ |
| **Thu chi tiết tới đâu?** | Cần kết quả xác minh hay bản gốc? | Trả trạng thái đáp ứng điều kiện thay vì toàn bộ hồ sơ |
| **Bao nhiêu bản ghi?** | Người dùng cần mọi hồ sơ hay chỉ hồ sơ được phân công? | Giới hạn theo người xử lý, cá nhân, tenant và thời gian |
| **Ai được nhận?** | Bộ phận hỗ trợ, BI, nhà cung cấp có cần trường đó? | Phân tách DTO, ẩn chi tiết theo nhiệm vụ |
| **Giữ ở đâu?** | Có phải đưa sang log, cache, dashboard, staging? | Không log payload; dùng dữ liệu giả cho test |
| **Giữ bao lâu?** | Hết mục đích, nghĩa vụ hồ sơ hoặc khung phục hồi chưa? | Retention riêng theo loại bản gốc và từng bản sao |

**Tối thiểu hóa không đồng nghĩa xóa dữ liệu cần thiết để chăm sóc, an toàn, đối soát hoặc tuân thủ nghĩa vụ lưu giữ.** Mỗi quyết định phải có mục đích, căn cứ xử lý và người chịu trách nhiệm. Nhưng dữ liệu cần thiết trong phòng chuyên môn không mặc nhiên cần tồn tại ở dashboard vận hành hoặc môi trường test.

### 8.1. Ví dụ phân tách API theo nhiệm vụ

Một bộ phận điều phối lịch khám chỉ cần:

~~~json
{
  "appointmentId": "APT-204",
  "appointmentTime": "2026-12-02T09:00:00+07:00",
  "checkInStatus": "PENDING"
}
~~~

Trong khi bộ phận chuyên môn được ủy quyền có thể cần thêm thông tin về tình trạng sức khỏe cho đúng hồ sơ và đúng nhiệm vụ. **Server** phải kiểm tra quyền trước khi trả trường bổ sung; việc frontend ẩn trường sau khi đã nhận đủ payload không giảm dữ liệu tại các điểm trung gian như trình duyệt, proxy, log hoặc cache.

### 8.2. Analytics và khả năng tái nhận dạng

Đối với báo cáo tổng số lịch theo chuyên khoa, có thể tổng hợp theo tháng hoặc vùng và bỏ định danh. Tuy vậy, khi nhóm quá nhỏ hoặc cho phép lọc chồng lấn, số lượng thống kê có thể tiết lộ lịch sử của một người. Cần đánh giá kỹ thuật chống suy luận thích hợp, phạm vi người được xem, quyền export và thời hạn giữ.

**Pseudonymization** là thay định danh trực tiếp bằng mã nhưng dữ liệu vẫn có thể liên kết ngược; **anonymization** đòi hỏi đánh giá khả năng tái nhận dạng theo bối cảnh. Không khẳng định “đã ẩn danh” chỉ vì băm email, xóa tên hoặc làm tròn thời gian.

## 9. Biện pháp bảo vệ kỹ thuật tương ứng

Không có một cơ chế duy nhất phù hợp với mọi tình huống. Bảng sau gợi ý liên kết giữa rủi ro và biện pháp:

| Nguy cơ | Kiểm soát đề xuất | Cần xác minh |
| --- | --- | --- |
| **Nhân viên truy cập hồ sơ không thuộc trách nhiệm** | Quyền tối thiểu, kiểm tra quan hệ được phân công, giới hạn bản ghi | Test người dùng không được phép không đọc được hồ sơ |
| **API trả trường quá mức cho consumer** | DTO theo mục đích, field projection tại server, contract test | Payload không chứa trường nhạy cảm bị cấm |
| **Lộ khi lưu hoặc truyền** | Mã hóa phù hợp, quản lý khóa và bí mật riêng, kiểm soát tài khoản dịch vụ | Quyền giải mã, đường truyền và cấu hình vận hành |
| **Log hoặc trace lưu dữ liệu gốc** | Loại payload/secret tại nguồn, redaction, chặn debug không kiểm soát | Test đường lỗi, tracing, archive và quyền log |
| **Export khối lượng lớn** | Quyền export riêng, hạn mức, phê duyệt, giám sát bất thường | Log xuất, giới hạn bản ghi, người nhận và file tạm |
| **Tái nhận dạng thống kê** | Tổng hợp phù hợp, kiểm tra nhóm nhỏ và truy vấn chồng lấn | Thử các truy vấn hoặc tổ hợp nguồn có thể suy luận |
| **Sao chép production sang test** | Synthetic data, tài khoản/secret test riêng | Inventory staging và kiểm tra nội dung nhạy cảm |
| **Backup tồn tại quá lâu** | Lịch hết hạn, phân quyền khôi phục, bảo vệ tương đương nguồn | Lifecycle, tài khoản restore và thử phục hồi |
| **Sử dụng sau khi hết mục đích** | Retention theo mục đích, xóa/khử nhận dạng, thu hồi quyền | Kết quả job xóa, cache/index/downstream/đối tác |
| **Bên thứ ba dùng sai phạm vi** | Điều kiện hợp đồng, đánh giá trước chia sẻ, hạn chế dữ liệu và chia sẻ tiếp | Hồ sơ bên nhận, bản sao và xử lý khi kết thúc |

### 9.1. Pseudocode thực thi quyền theo mục đích

~~~python
def can_read_sensitive_record(actor, record, context, policy):
    if not actor.is_authenticated:
        return False
    if not policy.is_active_and_approved:
        return False
    if not policy.legal_and_privacy_review_is_valid:
        return False
    if context.purpose not in policy.allowed_purposes:
        return False
    if actor.role not in policy.allowed_roles:
        return False
    if actor.tenant_id != record.tenant_id:
        return False
    if not actor.is_assigned_to(record.subject_ref):
        return False
    return True

def build_scheduling_response(actor, appointment, context, policy):
    if not can_read_sensitive_record(actor, appointment, context, policy):
        raise PermissionError("Access denied")
    # Cấp đúng những trường phục vụ nghiệp vụ điều phối.
    return {
        "appointmentId": appointment.public_id,
        "appointmentTime": appointment.start_time,
        "checkInStatus": appointment.check_in_status,
    }
~~~

Đây là **mã giả về kiểm soát**, không phải hệ thống quyết định pháp lý tự động. Biến legal_and_privacy_review_is_valid chỉ được lấy từ **quyết định đã được cơ quan/bộ phận có thẩm quyền xác minh**; client không được tự truyền giá trị true hoặc tự đặt purpose để vượt chính sách. Triển khai thật phải xử lý nhiều tenant, quyền khẩn cấp, đường export, job nền và audit sao cho không ghi dữ liệu nhạy cảm vào log.

### 9.2. Trường hợp truy cập khẩn cấp

Một số nghiệp vụ có thể cần cơ chế **break-glass** khi có tình huống khẩn cấp thật sự. Không được dùng cơ chế này làm quyền đọc rộng mặc định. Nếu tổ chức cho phép, cần mô tả điều kiện kích hoạt, người được cấp, thời hạn, mức giám sát, lý do bắt buộc, đánh giá hậu kiểm và nghĩa vụ xử lý tương ứng. Không suy ra tính hợp lệ của mọi tình huống khẩn cấp chỉ vì ứng dụng có nút “Emergency access”.

## 10. Vòng đời của special category data

### 10.1. Thu thập và ghi nhận mục đích

Trước khi thêm trường thuộc nhóm đặc biệt, cần có **mục đích cụ thể**, bằng chứng sự cần thiết, điều kiện xử lý đã được xem xét, owner và người thực thi. Đánh giá liệu chỉ cần một kết quả boolean, mức chi tiết thấp hơn hoặc xử lý tại một thành phần riêng. Không gom trường “có thể có ích về sau” vào biểu mẫu bắt buộc.

### 10.2. Lưu trữ và quyền

Tách nhóm quyền theo vai trò và ngữ cảnh; với tập dữ liệu có mức nghiêm trọng cao, có thể cần hạn chế đặc biệt đối với bulk export, truy vấn quản trị và khả năng khôi phục backup. Kiểm soát truy cập **tại server** và theo bản ghi; không chỉ dựa vào việc che dữ liệu trên màn hình.

### 10.3. Chia sẻ và tích hợp

Mỗi bên nhận cần **mục đích, căn cứ/điều kiện phù hợp, phạm vi trường/bản ghi và thời gian giữ**. Nếu một dịch vụ bên thứ ba chỉ cần biết “lịch đã được xác nhận”, không truyền theo toàn bộ thông tin sức khỏe. Cần xét các bản sao do SaaS tạo, log hỗ trợ, vị trí xử lý và việc chia sẻ tiếp.

### 10.4. Log, cache và queue

Các công cụ quan sát thường không được thiết kế để truy cập dữ liệu sức khỏe gốc. Log nên ưu tiên request ID, loại sự kiện, mã lỗi và thời lượng xử lý; cache/queue chỉ chứa payload tối thiểu và có TTL phù hợp. Nếu lỡ ghi thông tin nhạy cảm vào log, cần **ngừng ghi, xác định phạm vi, kiểm soát truy cập và xử lý dữ liệu tồn tại** theo quy trình sự cố và chính sách lưu giữ.

### 10.5. Backup và môi trường kiểm thử

**Backup** chứa dữ liệu đặc biệt cần bảo vệ tương đương nguồn, có quyền khôi phục và lịch hết hạn. Nếu backup bất biến không hỗ trợ xóa chọn lọc ngay, phải có phương án quản lý tới thời hạn hết hạn, đồng thời ngăn khôi phục làm dữ liệu đã xóa sống lại mà không qua kiểm soát.

**Testing** nên dùng dữ liệu giả lập hoặc bộ test được tạo theo phân bố và trường hợp biên. Không đưa credential thật hay snapshot production chứa dữ liệu sức khỏe vào staging theo mặc định. Ngoại lệ, nếu có, cần lý do, thẩm quyền, phạm vi, biện pháp giảm dữ liệu và thời hạn xóa cụ thể.

### 10.6. Kết thúc xử lý và xóa

Khi hết mục đích và không còn nghĩa vụ giữ, thực hiện xóa hoặc khử nhận dạng theo chính sách và yêu cầu áp dụng. Kiểm tra **database, cache, chỉ mục tìm kiếm, file export, kho phân tích, log, backup và điểm nhận của đối tác**. Không tuyên bố hoàn tất nếu mới xóa dòng trong bảng chính mà các bản sao vẫn có thể bị sử dụng ngoài phạm vi.

## 11. Quy trình rà soát khi phát hiện dữ liệu đặc biệt

Một quy trình vận hành dễ áp dụng:

~~~mermaid
flowchart TD
    A[Phát hiện trường hoặc nguồn dữ liệu] --> B{Có thể tiết lộ thuộc tính nhạy cảm?}
    B -->|Chưa rõ| C[Đánh dấu cần rà soát, giới hạn chia sẻ tạm thời]
    B -->|Có| D[Xác định category và khả năng liên kết cá nhân]
    B -->|Không| E[Đánh giá nhãn bảo vệ thông thường]
    C --> D
    D --> F[Định nghĩa mục đích và necessity]
    F --> G[Kiểm tra điều kiện xử lý và thẩm quyền]
    G --> H{Được phép và cần thiết?}
    H -->|Không| I[Không thu/không dùng, thu hồi hoặc xử lý dữ liệu theo quy trình]
    H -->|Có| J[Phân loại, gắn nhãn và thiết kế kiểm soát]
    J --> K[Kiểm thử API, quyền, log, backup, retention, test]
    K --> L[Phê duyệt triển khai và lưu bằng chứng]
    L --> M[Giám sát, rà soát khi mục đích/luồng thay đổi]
~~~

### 11.1. Trách nhiệm của từng vai trò

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Data owner** | Chịu trách nhiệm phạm vi sử dụng, phê duyệt nhãn và chia sẻ trong thẩm quyền được giao |
| **Data steward** | Duy trì inventory, category tag, mục đích, nguồn, lineage và bằng chứng rà soát |
| **Business/Product owner** | Giải thích vì sao cần xử lý, đầu ra nào phải đạt và phương án ít dữ liệu |
| **Privacy/Legal/Compliance** | Xác định yêu cầu theo vùng pháp lý, điều kiện xử lý đặc biệt và nghĩa vụ khác |
| **Security** | Đánh giá hậu quả, rủi ro, kiểm soát truy cập, phơi lộ và sự cố |
| **Engineering/Custodian** | Thực thi nhãn và policy trên API, database, log, backup, test, xóa; cung cấp bằng chứng kiểm thử |
| **Bên nhận dữ liệu** | Tuân thủ mục đích, phạm vi, thời hạn và hạn chế chia sẻ tiếp được phê duyệt |

Nếu có mâu thuẫn giữa nhu cầu sản phẩm và một điều kiện bắt buộc, **quyết định triển khai phải chờ giải quyết đúng thẩm quyền**. Không dùng phê duyệt của data owner để vượt nghĩa vụ bảo vệ hoặc dùng nhãn “nội bộ” để hạ tác động của dữ liệu.

### 11.2. Những sự kiện buộc đánh giá lại

- Thêm trường mới có thể tiết lộ sức khỏe, tín ngưỡng, quan điểm hoặc thông tin khác thuộc nhóm đặc biệt.
- Thay cách xử lý ảnh giọng nói/khuôn mặt từ hiển thị sang nhận dạng sinh trắc.
- Thêm mô hình suy luận đặc điểm nhạy cảm từ dữ liệu hành vi.
- Chuyển dữ liệu sang SaaS/đối tác, mở API hoặc tăng quyền export.
- Kết hợp nhiều nguồn hoặc mở bộ lọc báo cáo tới nhóm rất nhỏ.
- Thay vị trí lưu, đối tượng người dùng, chính sách retention hoặc luồng xóa.
- Phát hiện dữ liệu nhạy cảm trong log, file export, backup cũ hoặc staging.
- Thay đổi nghĩa vụ áp dụng hoặc có sự cố bảo mật/quyền riêng tư.

## 12. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| “Có nhãn Internal nên không cần rà soát dữ liệu sức khỏe” | Nhãn nội bộ có thể không phản ánh tác động và điều kiện xử lý | Gắn category tag, nâng mức theo chính sách, kiểm tra điều kiện |
| “Đây chỉ là mã bệnh nhân nên không phải dữ liệu cá nhân” | Mã có thể liên kết với một người qua nguồn khác | Xem khả năng tái nhận dạng và quyền kho ánh xạ |
| “Ảnh nào cũng là special category biometric” | Cần xét cách xử lý và mục đích định danh duy nhất | Phân biệt ảnh thông thường với mẫu sinh trắc dùng định danh |
| “Dữ liệu tài chính không nằm Điều 9 nên không nhạy cảm” | Nhóm pháp lý và mức bảo vệ nội bộ là hai trục khác nhau | Đánh giá tác động và nghĩa vụ riêng |
| “Người dùng đồng ý thì giữ dữ liệu mãi được” | Đồng ý không bỏ qua giới hạn mục đích, thời hạn và các điều kiện khác | Kiểm tra căn cứ/điều kiện, retention và yêu cầu xóa |
| “Băm tên hoặc email nghĩa là đã ẩn danh” | Vẫn có thể ghép lại hoặc suy ra danh tính | Phân biệt pseudonymization và anonymization |
| “Đã mã hóa thì có thể export cho mọi bộ phận” | Người có quyền giải mã và nơi nhận vẫn có thể làm lộ dữ liệu | Giới hạn trường, bản ghi, mục đích và bên nhận |
| “Chỉ dữ liệu nguồn mới cần gắn nhãn” | Log, cache, backup và dữ liệu dẫn xuất có thể còn nhạy cảm | Theo dõi lineage và đánh giá từng bản sao |
| “Test cần chính xác nên phải copy production” | Nhiều test case có thể thực hiện bằng dữ liệu giả | Synthetic data mặc định; ngoại lệ có kiểm soát |
| “BI chỉ có số liệu tổng hợp nên chắc chắn công khai” | Nhóm nhỏ và truy vấn lặp có thể tiết lộ người cụ thể | Đánh giá suy luận và phê duyệt mức nhãn đầu ra |

## 13. Tình huống thực hành: lịch khám và phân tích hiệu quả vận hành

**Bối cảnh:** Một nền tảng đặt lịch khám có bảng appointments lưu mã bệnh nhân, họ tên, liên hệ, chuyên khoa, giờ khám và ghi chú đặt lịch. Một nhóm BI muốn sao chép toàn bộ bảng sang SaaS bên ngoài để xem **số lượt đặt lịch theo tháng và chuyên khoa**. API vận hành còn ghi toàn bộ payload khi lỗi; staging sử dụng snapshot production. Nhóm sản phẩm lập luận rằng không có trường “diagnosis”, vì vậy dữ liệu là thông thường và không cần rà soát đặc biệt.

Hãy trả lời:

1. Những trường hoặc tổ hợp nào có thể tiết lộ thông tin về sức khỏe, trực tiếp hoặc gián tiếp?
2. Dữ liệu nguồn và bản sao nên được phân loại/đánh dấu thế nào trong chính sách mẫu?
3. Có cần chuyển họ tên, số điện thoại, mã bệnh nhân và ghi chú đặt lịch sang BI không?
4. Những điều kiện cần làm rõ trước khi chia sẻ với SaaS là gì?
5. Cách sửa log, staging, retention, backup và hoạt động xóa là gì?
6. Bằng chứng kiểm thử nào chứng minh biện pháp đã hoạt động?

### 13.1. Đáp án định hướng

**Nhận diện:** chuyên khoa liên kết với người bệnh và ghi chú có thể tiết lộ tình trạng sức khỏe hoặc nhu cầu chăm sóc, dù không có cột diagnosis. Mã bệnh nhân vẫn có khả năng liên kết cá nhân. Cần đánh giá cả trường trực tiếp và khả năng suy luận qua thời gian, khoa hoặc dữ liệu ngoài.

**Phân loại:** gắn category health_data hoặc potentially_health_revealing theo kết quả rà soát; áp dụng mức bảo vệ nghiêm ngặt cho bản ghi có liên kết cá nhân trong mô hình chính sách minh họa. Backup, file export, snapshot hoặc log chứa cùng dữ liệu phải có biện pháp tương ứng. Kết quả tổng hợp được đánh giá lại riêng sau khi kiểm tra nguy cơ suy luận.

**Tối thiểu hóa BI:** tính số lượt đặt lịch theo tháng/chuyên khoa ở tầng nguồn hoặc môi trường đã được phép xử lý; chỉ gửi các chỉ số cần cho dashboard. Kiểm tra nhóm quá nhỏ. Không gửi tên, số điện thoại, mã bệnh nhân hay ghi chú nếu đầu ra nghiệp vụ không cần.

**Điều kiện chia sẻ:** có mục đích cụ thể, đánh giá necessity, phê duyệt nội bộ, điều kiện xử lý theo quy định áp dụng, xác định bên nhận, nơi lưu, quyền truy cập, chia sẻ tiếp, retention/xóa và biện pháp bảo vệ tương ứng. Không mặc định một hợp đồng SaaS là đủ cho mọi nghĩa vụ.

**Bảo vệ vòng đời:** ngừng log payload và xử lý bản ghi đã lộ theo quy trình; dùng dữ liệu giả cho staging, không giữ secret thật; kiểm soát export và backup, xác định thời hạn phù hợp; xóa/khử nhận dạng khi hết mục đích và nghĩa vụ giữ, xét cả cache, chỉ mục và bản sao.

**Bằng chứng:** contract test cho dataset BI, kiểm thử không có payload nhạy cảm trong log lỗi, quyền role/record scope, danh mục dữ liệu staging, cấu hình backup/lifecycle và kết quả kiểm tra xóa. Phần việc nào còn chờ phê duyệt phải được ghi trạng thái chờ và không được cấp quyền mới.

## 14. Checklist phân loại special category data

- [ ] Đã kiểm tra **định nghĩa pháp lý áp dụng tại đúng vùng** và các nhóm dữ liệu có thể liên quan.
- [ ] Đã xem **thông tin trực tiếp, suy luận, dữ liệu ghép và dữ liệu dẫn xuất**.
- [ ] Đã tách **category tag** khỏi nhãn bảo vệ nội bộ và điểm rủi ro xử lý.
- [ ] Đã xác định khả năng nhận dạng/tái nhận dạng, quy mô, độ chi tiết và hậu quả sự cố.
- [ ] Đã ghi **mục đích cụ thể**, business necessity và phương án ít dữ liệu hơn.
- [ ] Điều kiện/căn cứ xử lý và thẩm quyền được xác minh theo yêu cầu áp dụng.
- [ ] Đã xác định data owner, steward, technical owner và các bên nhận.
- [ ] API, job nền và export kiểm tra đúng vai trò, bản ghi, mục đích và trường được phép.
- [ ] Log/tracing không lưu payload đặc biệt hoặc secret không cần thiết; có kiểm thử đường lỗi.
- [ ] Dữ liệu analytics đã được kiểm tra nguy cơ suy luận từ nhóm nhỏ và dữ liệu kết hợp.
- [ ] Staging/test ưu tiên dữ liệu giả; các bản sao thực tế được kiểm kê và có owner.
- [ ] Retention, xóa và backup có chính sách phù hợp từng điểm lưu, bao gồm khôi phục.
- [ ] Có bằng chứng, ngày rà soát, trigger thay đổi và quy trình xử lý sự cố.

**Ghi nhớ:** special category data cần được nhận diện theo **loại thông tin, khả năng tiết lộ đặc điểm của cá nhân và quy định thực sự áp dụng**. Chính sách tốt quản lý song song nhóm dữ liệu đặc biệt, mức nhạy cảm nội bộ, mục đích xử lý và quyền truy cập. Khi dữ liệu thật sự cần thiết và được phép xử lý, phải giới hạn trường, người nhận, bản sao và thời gian tồn tại; những nơi còn dữ liệu cần được bảo vệ và có thể kiểm chứng trong suốt vòng đời.
