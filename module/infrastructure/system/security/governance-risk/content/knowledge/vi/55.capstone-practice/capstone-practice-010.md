# Hoàn thiện kế hoạch cải tiến

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích mục đích của kế hoạch cải tiến trong quản trị rủi ro an toàn thông tin và GRC.
- Tổng hợp dữ liệu từ risk register, kiểm toán, đánh giá kiểm soát, sự cố, nhà cung cấp và chỉ số vận hành.
- Phân tích hiện trạng, xác định khoảng cách và mô tả trạng thái mục tiêu có thể kiểm chứng.
- Ưu tiên sáng kiến dựa trên rủi ro, nghĩa vụ, mức ảnh hưởng, phụ thuộc, chi phí và khả năng thực hiện.
- Chuyển khuyến nghị thành mục tiêu, sáng kiến, hành động, mốc thời gian, nguồn lực và tiêu chí nghiệm thu.
- Phân công chủ sở hữu, trách nhiệm phê duyệt, cơ chế giám sát và chuyển cấp.
- Xây dựng chỉ số theo dõi tiến độ, hiệu lực kiểm soát và kết quả giảm rủi ro.
- Hoàn thiện kế hoạch có thể trình lãnh đạo xem xét, triển khai, kiểm tra và cập nhật.

## 1. Kế hoạch cải tiến là gì?

**Kế hoạch cải tiến (improvement plan) là tài liệu quản trị chuyển các vấn đề, rủi ro và khoảng cách đã được xác minh thành một tập hợp mục tiêu, sáng kiến, hành động, nguồn lực, trách nhiệm, thời hạn và cách đo kết quả.** Kế hoạch giúp tổ chức quyết định cần thay đổi điều gì, vì sao cần thay đổi, ai chịu trách nhiệm, thực hiện theo thứ tự nào và bằng chứng nào chứng minh cải tiến có hiệu lực.

Trong quản trị rủi ro an toàn thông tin, nhu cầu cải tiến có thể xuất phát từ nhiều nguồn: rủi ro vượt khẩu vị, kiểm soát vận hành không hiệu quả, phát hiện kiểm toán, sự cố, đánh giá nhà cung cấp, thay đổi nghĩa vụ, kết quả diễn tập khôi phục hoặc chỉ số KRI/KPI/KCI vượt ngưỡng. Các nguồn này thường mô tả những phần khác nhau của cùng một vấn đề. Kế hoạch cải tiến cần kết nối chúng thành một hướng hành động nhất quán.

Ví dụ, một tổ chức phát hiện tài khoản đặc quyền chưa được rà soát đúng hạn, một số tài khoản không có chủ sở hữu và nhật ký phiên chưa được lưu tập trung. Nếu xử lý từng phát hiện như các ticket rời rạc, tổ chức có thể khắc phục từng trường hợp nhưng vẫn bỏ sót nguyên nhân chung: quản trị quyền đặc quyền chưa được thiết kế đầy đủ. Một kế hoạch cải tiến có thể đặt mục tiêu quản lý toàn bộ vòng đời quyền đặc quyền, sau đó chia thành các sáng kiến về kiểm kê, phê duyệt, PAM/JIT, giám sát, rà soát và xác minh.

Kế hoạch cải tiến không chỉ là danh sách việc cần làm. Nó cần thể hiện mối liên hệ giữa vấn đề, mục tiêu, hành động và kết quả rủi ro. Hoàn thành hoạt động không đồng nghĩa đã cải thiện trạng thái bảo mật. Ví dụ, tổ chức có thể hoàn thành triển khai một công cụ nhưng nếu tài sản trọng yếu chưa được bao phủ hoặc cảnh báo không được xử lý, rủi ro vẫn còn.

## 2. Phân biệt kế hoạch cải tiến với các loại kế hoạch khác

Các tài liệu quản trị có thể dùng chung một số trường nhưng phục vụ mục đích khác nhau.

| Loại tài liệu | Mục đích | Ví dụ |
|---|---|---|
| Improvement plan | Điều phối nhiều thay đổi để cải thiện một năng lực, kiểm soát hoặc kết quả quản trị. | Nâng cao năng lực quản lý truy cập đặc quyền trong sáu tháng. |
| Risk treatment plan | Xử lý một hoặc nhiều rủi ro cụ thể bằng tránh, giảm thiểu, chuyển giao/chia sẻ hoặc chấp nhận. | Giảm rủi ro chiếm đoạt tài khoản quản trị. |
| Corrective action plan | Khắc phục nguyên nhân của một sai lệch hoặc phát hiện đã xảy ra. | Sửa quy trình rà soát quyền bị bỏ sót và ngăn tái diễn. |
| Project plan | Quản lý phạm vi, tiến độ, nguồn lực, phụ thuộc và kết quả của một dự án. | Triển khai nền tảng PAM. |
| Remediation tracker | Theo dõi từng phát hiện hoặc hành động khắc phục. | Danh sách lỗ hổng quá hạn và người xử lý. |
| Business continuity/DR plan | Duy trì hoặc khôi phục hoạt động khi gián đoạn. | Kế hoạch khôi phục dịch vụ định danh. |

Một kế hoạch cải tiến có thể bao gồm nhiều risk treatment plan, corrective action và project plan. Cần liên kết các tài liệu thay vì sao chép thông tin và tạo ra nhiều phiên bản không nhất quán.

Ví dụ, phát hiện kiểm toán về việc thiếu bằng chứng phê duyệt quyền có thể cần một corrective action. Nếu nguyên nhân liên quan đến quy trình IAM, hệ thống ticket và trách nhiệm chủ sở hữu, tổ chức có thể đưa các hành động đó vào một sáng kiến cải tiến quản trị truy cập. Nếu sáng kiến cần triển khai nền tảng mới, dự án công nghệ sẽ quản lý phần thực hiện kỹ thuật.

## 3. Bắt đầu từ bằng chứng và vấn đề đã xác minh

Kế hoạch tốt bắt đầu bằng việc hiểu đúng hiện trạng. Không nên đưa một giải pháp vào kế hoạch chỉ vì công cụ hoặc phương pháp đó đang được ưa chuộng.

### Nguồn thông tin đầu vào

| Nguồn | Thông tin cần khai thác | Câu hỏi cần trả lời |
|---|---|---|
| Risk register | Rủi ro cao, rủi ro vượt khẩu vị, owner, residual risk và treatment plan. | Rủi ro nào cần giảm hoặc có quyết định? |
| Audit findings | Tiêu chí không đạt, bằng chứng, nguyên nhân và khuyến nghị. | Khoảng cách nào đã được xác minh độc lập? |
| Control assessment | Thiết kế, vận hành, phạm vi và ngoại lệ của kiểm soát. | Kiểm soát nào không tồn tại hoặc chưa hiệu lực? |
| Incident/near miss | Nguyên nhân, tác động, phản ứng và hành động sau sự cố. | Điều gì cần thay đổi để giảm khả năng tái diễn? |
| KRI/KPI/KCI | Xu hướng, ngưỡng vượt, chất lượng dữ liệu và kết quả. | Năng lực hoặc rủi ro nào đang xấu đi? |
| Vulnerability/configuration review | Tài sản, lỗ hổng, sai lệch và tuổi tồn tại. | Điểm yếu nào cần xử lý theo mức phơi lộ? |
| IAM/PAM review | Quyền, tài khoản, xung đột SoD và kết quả recertification. | Quyền nào vượt nhu cầu hoặc thiếu trách nhiệm? |
| Vendor assessment | Nghĩa vụ, phát hiện, SLA và phụ thuộc nhà thầu phụ. | Rủi ro bên thứ ba nào cần xử lý? |
| BIA/DR exercise | MTPD, RTO, RPO và kết quả khôi phục. | Khả năng phục hồi nào chưa đáp ứng mục tiêu? |
| Regulatory/contract review | Nghĩa vụ, thời hạn và thay đổi yêu cầu. | Có khoảng cách tuân thủ nào cần ưu tiên? |
| Phản hồi nghiệp vụ | Khó khăn, điểm nghẽn và nhu cầu thay đổi. | Hành vi hoặc quy trình nào đang cản trở kiểm soát? |

### Xác minh chất lượng thông tin

Trước khi đưa vấn đề vào kế hoạch, cần xác định:

- Nguồn có đáng tin và còn phù hợp không?
- Phạm vi tài sản, dữ liệu, đơn vị và thời gian có rõ không?
- Phát hiện đã được xác minh hay mới là giả thuyết?
- Có hồ sơ trùng hoặc nhiều phát hiện cùng nguyên nhân không?
- Mức rủi ro và tác động đã được đánh giá theo phương pháp thống nhất chưa?
- Có ý kiến khác nhau giữa owner, kiểm toán và nhóm kỹ thuật không?
- Có nghĩa vụ hoặc thời hạn bắt buộc cần xử lý trước không?

Nếu thông tin chưa đầy đủ, ghi rõ giả định, người cần xác minh và thời hạn. Không biến một giả định thành kết luận chắc chắn chỉ để hoàn tất bảng kế hoạch.

### Phân biệt triệu chứng và nguyên nhân gốc

Một vấn đề có thể tạo ra nhiều triệu chứng. Ví dụ, nhiều ticket thu hồi quyền quá hạn có thể bắt nguồn từ việc HR không phát sự kiện thay đổi nhân sự kịp thời, IAM không có tích hợp tự động hoặc không có owner chịu trách nhiệm xác nhận. Nếu chỉ thêm người xử lý ticket, tổ chức có thể giảm tồn đọng trước mắt nhưng không loại bỏ nguyên nhân.

Có thể dùng các câu hỏi “vì sao” lặp lại, phân tích quy trình, sơ đồ nguyên nhân hoặc xem xét dữ liệu sự cố để tìm nguyên nhân gốc. Kết luận cần dựa trên bằng chứng và được người có hiểu biết về quy trình xác nhận.

## 4. Xác định hiện trạng và trạng thái mục tiêu

Một kế hoạch cần mô tả rõ khoảng cách giữa hiện trạng và trạng thái tổ chức muốn đạt.

### Mô tả hiện trạng

Hiện trạng nên bao gồm:

- Quy trình, chính sách và vai trò đang áp dụng.
- Công cụ, hệ thống, tài sản và phạm vi bao phủ.
- Mức độ thực hiện và bằng chứng vận hành.
- Kết quả đo hiện tại và xu hướng.
- Rủi ro vốn có, kiểm soát hiện tại và rủi ro còn lại.
- Hạn chế về nhân sự, kỹ năng, ngân sách và nhà cung cấp.
- Ngoại lệ, điểm nghẽn và phụ thuộc.

Không chỉ ghi “quy trình chưa tốt”. Hãy mô tả điều quan sát được, chẳng hạn “35% tài khoản đặc quyền trong mẫu không có owner xác nhận; hệ thống IAM chưa bao phủ hai ứng dụng trọng yếu; hồ sơ rà soát quý gần nhất thiếu quyết định thu hồi cho một số quyền không còn cần thiết”.

### Mô tả trạng thái mục tiêu

Trạng thái mục tiêu cần cụ thể, có thể kiểm chứng và gắn với kết quả quản trị. Ví dụ:

“Toàn bộ tài khoản đặc quyền thuộc phạm vi có chủ sở hữu được xác nhận, được phê duyệt theo ma trận thẩm quyền, sử dụng MFA và cơ chế quản lý phiên phù hợp; quyền tạm thời có ngày hết hạn; các đợt rà soát được hoàn tất đúng kỳ và có bằng chứng.”

Mô tả này cho biết phạm vi, kết quả và bằng chứng cần có. Có thể bổ sung mục tiêu định lượng sau khi baseline được xác minh.

### Phân tích khoảng cách

| Thành phần | Hiện trạng | Trạng thái mục tiêu | Khoảng cách |
|---|---|---|---|
| Chính sách | Quy định phân tán, một số nội dung lỗi thời. | Chính sách được phê duyệt, có owner và lịch rà soát. | Thiếu chuẩn thống nhất và quản lý phiên bản. |
| Quy trình | Phê duyệt qua email, khó truy vết. | Workflow có định tuyến, thẩm quyền và lịch sử quyết định. | Thiếu quy trình điện tử và điều kiện chuyển bước. |
| Công nghệ | IAM bao phủ chưa đầy đủ. | Tài khoản và quyền trọng yếu được quản lý tập trung hoặc có kiểm soát tương đương. | Thiếu tích hợp và khả năng hiển thị. |
| Con người | Owner chưa hiểu rõ trách nhiệm. | Owner được hướng dẫn và thực hiện trách nhiệm theo kỳ. | Thiếu đào tạo theo vai trò và cơ chế nhắc việc. |
| Đo lường | Báo cáo thủ công, định nghĩa không thống nhất. | KPI/KRI/KCI có công thức, nguồn và ngưỡng. | Thiếu metric catalog và kiểm tra chất lượng dữ liệu. |
| Bằng chứng | Hồ sơ nằm ở nhiều nơi. | Bằng chứng có tham chiếu, quyền truy cập và thời hạn lưu giữ. | Thiếu kho hoặc quy tắc quản lý evidence. |

Khoảng cách cần liên kết với nguyên nhân và rủi ro. Không phải mọi khác biệt giữa hiện trạng và trạng thái mong muốn đều có cùng mức ưu tiên.

## 5. Xác định mục tiêu cải tiến

Mục tiêu cải tiến cần mô tả thay đổi mà tổ chức muốn đạt, không chỉ nêu hoạt động sẽ thực hiện.

### Dùng cấu trúc mục tiêu SMART

- **Specific:** cụ thể về năng lực, phạm vi hoặc kết quả.
- **Measurable:** có cách đo và bằng chứng.
- **Achievable:** khả thi với nguồn lực và phụ thuộc.
- **Relevant:** liên quan đến rủi ro, nghĩa vụ hoặc mục tiêu kinh doanh.
- **Time-bound:** có thời hạn hoặc mốc đạt.

Ví dụ chưa tốt: “Nâng cao quản lý truy cập.”

Ví dụ rõ hơn: “Trong hai quý, xác định owner cho toàn bộ tài khoản đặc quyền thuộc phạm vi hệ thống trọng yếu, đưa các tài khoản vào quy trình phê duyệt và rà soát định kỳ, đồng thời xác minh bằng báo cáo IAM và lấy mẫu quyền thực tế.”

### Phân biệt mục tiêu, sáng kiến và hành động

| Cấp | Ý nghĩa | Ví dụ |
|---|---|---|
| Strategic objective | Kết quả tổng thể cần đạt. | Giảm rủi ro truy cập trái phép vào hệ thống trọng yếu. |
| Improvement initiative | Nhóm thay đổi phối hợp để đạt mục tiêu. | Thiết lập quản trị truy cập đặc quyền xuyên vòng đời. |
| Workstream | Nhánh công việc có chuyên môn hoặc phụ thuộc riêng. | Chính sách và quy trình; IAM/PAM; giám sát; đào tạo. |
| Action/task | Công việc cụ thể có owner và hạn. | Lập danh sách tài khoản quản trị và xác nhận owner. |
| Deliverable | Sản phẩm bàn giao có thể kiểm tra. | Danh mục tài khoản đặc quyền được owner xác nhận. |
| Outcome | Kết quả thay đổi sau khi sử dụng deliverable. | Không còn tài khoản đặc quyền không rõ owner trong phạm vi đã xác minh. |

Một sáng kiến có thể gồm nhiều workstream và hành động. Cần tránh biến mục tiêu cấp cao thành một task duy nhất hoặc tạo hàng trăm task không liên kết với kết quả.

## 6. Ưu tiên sáng kiến cải tiến

Nguồn lực luôn có giới hạn. Kế hoạch cần giải thích vì sao một sáng kiến được thực hiện trước sáng kiến khác.

### Tiêu chí ưu tiên

Có thể xem xét:

- Mức rủi ro còn lại và mức vượt khẩu vị.
- Mức độ nghiêm trọng của phát hiện hoặc sự cố.
- Nghĩa vụ pháp lý, quy định, hợp đồng và thời hạn bắt buộc.
- Mức quan trọng của tài sản, dữ liệu và dịch vụ.
- Khả năng tái diễn hoặc lan rộng.
- Mức độ phụ thuộc của các hoạt động khác.
- Số lượng đơn vị hoặc khách hàng được bảo vệ.
- Khả năng giảm rủi ro và hiệu quả của biện pháp.
- Chi phí, thời gian, nhân lực và độ phức tạp.
- Khả năng triển khai và mức độ sẵn sàng.
- Rủi ro phát sinh do thay đổi.

### Ma trận ưu tiên định tính

| Mức ưu tiên | Đặc điểm | Cách xử lý |
|---|---|---|
| P1 – Khẩn cấp | Rủi ro nghiêm trọng, vượt khẩu vị, có nghĩa vụ hoặc tác động lớn cần xử lý ngay. | Chỉ định sponsor và owner; xác định biện pháp tạm thời; chuyển cấp và theo dõi sát. |
| P2 – Cao | Khoảng cách kiểm soát đáng kể, có thể ảnh hưởng hệ thống/dữ liệu quan trọng hoặc cần hoàn thành trong kỳ gần. | Đưa vào roadmap ưu tiên, cấp nguồn lực và theo dõi theo mốc. |
| P3 – Trung bình | Cải thiện năng lực, giảm rủi ro có kiểm soát hoặc xử lý điểm yếu chưa gây tác động tức thời. | Lập kế hoạch theo quý hoặc giai đoạn phù hợp. |
| P4 – Thấp | Tối ưu hóa, chuẩn hóa hoặc cải thiện tiện ích với tác động rủi ro hạn chế. | Xem xét khi có nguồn lực hoặc kết hợp với sáng kiến khác. |

Mức ưu tiên là công cụ điều phối, không thay thế mức rủi ro. Một rủi ro cao có thể được xử lý bằng biện pháp tạm thời ngay trong khi dự án dài hạn đang triển khai.

### Chấm điểm hỗ trợ quyết định

Tổ chức có thể xây mô hình chấm điểm gồm tác động rủi ro, tính cấp bách, nghĩa vụ, mức phụ thuộc, chi phí và khả năng thực hiện. Ví dụ thang 1–5 cho từng tiêu chí, trong đó điểm cao thể hiện mức ưu tiên lớn hơn. Trọng số và quy tắc cần được phê duyệt.

Một mô hình minh họa:

Priority score = 0.35R + 0.25C + 0.20D + 0.10B + 0.10F

Trong đó R là mức rủi ro còn lại hoặc mức vượt khẩu vị; C là tính cấp bách và nghĩa vụ; D là mức phụ thuộc và ảnh hưởng dây chuyền; B là lợi ích giảm rủi ro dự kiến; F là khả năng thực hiện trong kỳ.

Đây chỉ là ví dụ phương pháp. Không dùng điểm tổng để bỏ qua nghĩa vụ bắt buộc, ngưỡng nghiêm trọng hoặc quyết định của người có thẩm quyền. Cần ghi rõ dữ liệu, trọng số, giả định và cách xử lý trường hợp thiếu thông tin.

### Phân biệt ưu tiên và khả năng thực hiện

Một sáng kiến có mức ưu tiên cao nhưng cần nhiều tháng triển khai. Điều đó không có nghĩa trì hoãn mọi hành động. Có thể chia thành:

- Biện pháp tạm thời để giảm phơi lộ ngay.
- Hành động nền tảng để giải quyết nguyên nhân.
- Hoạt động xác minh để chứng minh hiệu lực.

Ví dụ, trong khi chờ triển khai PAM, tổ chức có thể thu hẹp quyền quản trị, bật MFA, rà soát owner và tăng giám sát phiên theo khả năng hiện tại.

## 7. Xây dựng danh mục sáng kiến và hành động

Sau khi ưu tiên, chuyển từng khoảng cách thành sáng kiến và hành động cụ thể.

### Thành phần của một sáng kiến

Mỗi sáng kiến nên có:

- Initiative ID và tên.
- Vấn đề hoặc rủi ro cần xử lý.
- Mục tiêu và kết quả mong đợi.
- Phạm vi bao gồm và loại trừ.
- Deliverables và tiêu chí nghiệm thu.
- Sponsor, initiative owner và các owner chuyên môn.
- Workstream, hành động và mốc thời gian.
- Ngân sách, nhân lực và nguồn lực khác.
- Phụ thuộc và giả định.
- Rủi ro triển khai và biện pháp giảm thiểu.
- Chỉ số, baseline, target và tần suất báo cáo.
- Bằng chứng cần lưu và người xác minh.

### Viết hành động có thể kiểm chứng

Hành động cần dùng động từ rõ ràng và tạo ra một kết quả có thể kiểm tra.

| Hành động mơ hồ | Hành động cụ thể hơn |
|---|---|
| Cải thiện IAM. | Kiểm kê tài khoản đặc quyền trên các hệ thống thuộc phạm vi, đối chiếu với CMDB và xác nhận owner. |
| Tăng cường đào tạo. | Tổ chức thực hành phê duyệt truy cập theo vai trò cho quản lý và system owner; đo kết quả tình huống trước/sau. |
| Nâng cấp giám sát. | Xác định nguồn log bắt buộc, cấu hình cảnh báo cho hoạt động đặc quyền và kiểm thử kịch bản phát hiện. |
| Làm việc với nhà cung cấp. | Yêu cầu nhà cung cấp cung cấp kết quả diễn tập DR, đối chiếu SLA với RTO nội bộ và ghi nhận khoảng cách. |
| Hoàn thiện quy trình. | Ban hành quy trình có owner, điều kiện phê duyệt, SLA, chuyển cấp, bằng chứng và ngày hiệu lực. |

### Xác định tiêu chí nghiệm thu

Mỗi deliverable cần tiêu chí chấp nhận trước khi bắt đầu. Ví dụ, danh mục tài khoản được xem là hoàn tất khi có phạm vi hệ thống đã xác nhận, định danh duy nhất, owner, loại quyền, trạng thái và bằng chứng đối chiếu. Không nên nghiệm thu chỉ dựa trên việc có một tệp được tải lên.

## 8. Xây dựng roadmap và trình tự triển khai

Roadmap thể hiện sáng kiến nào được thực hiện khi nào, phụ thuộc vào điều gì và kết quả nào cần đạt ở từng giai đoạn.

### Các giai đoạn tham khảo

| Giai đoạn | Trọng tâm | Ví dụ đầu ra |
|---|---|---|
| 0 – Stabilize | Xử lý nguy cơ khẩn cấp và kiểm soát tạm thời. | Thu hẹp quyền, chặn cấu hình nguy hiểm, xử lý phát hiện vượt ngưỡng. |
| 1 – Discover | Xác minh phạm vi, dữ liệu, owner và baseline. | Danh mục tài sản/quyền, bản đồ phụ thuộc, kết quả đánh giá. |
| 2 – Design | Thiết kế chính sách, quy trình, kiến trúc và mô hình kiểm soát. | Quy trình được rà soát, kiến trúc mục tiêu và tiêu chí nghiệm thu. |
| 3 – Implement | Triển khai công nghệ, quy trình, đào tạo và tích hợp. | Cấu hình, workflow, hướng dẫn và hồ sơ vận hành. |
| 4 – Validate | Kiểm thử, lấy mẫu, xác minh hiệu lực và xử lý sai lệch. | Báo cáo kiểm thử, bằng chứng và residual risk mới. |
| 5 – Sustain | Chuyển giao vận hành, đo lường và rà soát liên tục. | Owner thường trực, dashboard, lịch rà soát và cơ chế cải tiến. |

Không phải sáng kiến nào cũng đi tuần tự qua tất cả giai đoạn. Một số hoạt động có thể song song; tuy nhiên, các phụ thuộc quan trọng cần được giải quyết trước khi triển khai bước sau.

### Xác định phụ thuộc

Ví dụ, triển khai tự động cấp/thu hồi quyền có thể phụ thuộc vào:

- Danh mục định danh và tài sản đủ chính xác.
- Quy tắc vai trò và ma trận thẩm quyền được phê duyệt.
- Tích hợp với HR, IAM và hệ thống đích.
- Quy trình xử lý ngoại lệ và tài khoản dịch vụ.
- Đào tạo người quản lý và chủ sở hữu ứng dụng.
- Kiểm thử bảo mật và kế hoạch quay lui.

Nếu phụ thuộc chưa sẵn sàng, mốc thời gian có thể không thực tế. Kế hoạch cần nêu rõ owner của phụ thuộc và cách xử lý khi chậm.

### Cân bằng quick wins và thay đổi nền tảng

Quick win là hành động có thể tạo lợi ích sớm với chi phí và độ phức tạp hợp lý. Ví dụ: thu hồi tài khoản không còn owner, sửa quyền chia sẻ mặc định hoặc chuẩn hóa biểu mẫu phê duyệt. Tuy nhiên, quick win không thay thế thay đổi nền tảng nếu nguyên nhân nằm ở kiến trúc hoặc quản trị.

Kế hoạch nên kết hợp hành động giảm rủi ro tức thời với sáng kiến dài hạn để tránh tình trạng chỉ xử lý triệu chứng.

## 9. Nguồn lực, ngân sách và business case

Kế hoạch chỉ khả thi khi nguồn lực tương xứng với phạm vi và thời hạn.

### Các loại nguồn lực

- Nhân sự nội bộ và thời gian tham gia của chuyên gia.
- Ngân sách phần mềm, hạ tầng, dịch vụ tư vấn và kiểm thử.
- Thời gian của chủ sở hữu nghiệp vụ và người phê duyệt.
- Năng lực đào tạo, truyền thông và hỗ trợ thay đổi.
- Hỗ trợ nhà cung cấp và nhà thầu phụ.
- Công cụ thu thập dữ liệu, quản lý bằng chứng và báo cáo.
- Nguồn lực vận hành sau khi sáng kiến hoàn tất.

### Ước lượng chi phí

| Nhóm chi phí | Ví dụ |
|---|---|
| One-time | Thiết kế, triển khai ban đầu, di chuyển dữ liệu, tích hợp và đào tạo khởi động. |
| Recurring | Giấy phép, hỗ trợ, vận hành, kiểm thử định kỳ và cập nhật. |
| Internal effort | Giờ công của IT, security, GRC, legal, procurement và nghiệp vụ. |
| Transition | Chi phí chạy song song, thay đổi quy trình, truyền thông và hỗ trợ người dùng. |
| Contingency | Dự phòng cho rủi ro triển khai và phụ thuộc chưa chắc chắn. |

Không nên chỉ tính giá mua công cụ. Tổng chi phí sở hữu còn gồm tích hợp, quản trị dữ liệu, vận hành, đào tạo, hỗ trợ và nâng cấp.

### Business case

Business case cần giải thích:

- Vấn đề và rủi ro hiện tại.
- Hậu quả nếu không hành động.
- Lợi ích giảm rủi ro và cải thiện vận hành.
- Chi phí và nguồn lực.
- Các phương án thay thế.
- Giả định, giới hạn và phụ thuộc.
- Rủi ro triển khai.
- Chỉ số dùng để đánh giá giá trị sau triển khai.

Không phải lợi ích nào cũng quy đổi được thành tiền. Có thể mô tả bằng khả năng giảm phơi lộ, cải thiện tuân thủ, rút ngắn thời gian xử lý, tăng khả năng phục hồi hoặc nâng chất lượng bằng chứng.

### Quyết định khi ngân sách không đủ

Nếu nguồn lực không đủ cho toàn bộ kế hoạch, cần xem xét mức rủi ro, nghĩa vụ, hành động tạm thời, phụ thuộc và hậu quả của việc trì hoãn. Những phần bị hoãn cần có owner, thời hạn mới, biện pháp bù trừ và quyết định chấp nhận rủi ro đúng thẩm quyền nếu cần.

## 10. Quản trị chương trình và phân công trách nhiệm

Một kế hoạch cải tiến nhiều sáng kiến cần cơ chế quản trị để xử lý phụ thuộc, thay đổi phạm vi và quyết định vượt cấp.

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Bảo trợ, xác định ưu tiên, tháo gỡ xung đột và bảo đảm nguồn lực. |
| Steering committee | Xem xét tiến độ, rủi ro, ngân sách, phụ thuộc và quyết định quan trọng. |
| Improvement program owner | Chịu trách nhiệm tổng thể về kết quả và phối hợp các sáng kiến. |
| Initiative owner | Quản lý phạm vi, deliverables, mốc và rủi ro của sáng kiến. |
| Workstream lead | Điều phối nhóm chuyên môn và các hành động liên quan. |
| Risk owner | Theo dõi rủi ro, xác nhận mục tiêu xử lý và đánh giá residual risk. |
| Control owner | Thiết kế/vận hành kiểm soát và cung cấp bằng chứng. |
| Action owner | Thực hiện công việc cụ thể và báo cáo kết quả. |
| GRC/security function | Hướng dẫn phương pháp, kiểm tra tính nhất quán và tổng hợp báo cáo. |
| Finance/procurement | Hỗ trợ ngân sách, mua sắm, hợp đồng và quản lý nhà cung cấp. |
| Legal/compliance/privacy | Đánh giá nghĩa vụ và các yêu cầu pháp lý/quyền riêng tư. |
| Assurance/internal audit | Đánh giá độc lập theo phạm vi và kế hoạch phù hợp. |

### RACI minh họa

RACI xác định Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | Sponsor | Program owner | Risk owner | Initiative owner | GRC/security | Approver |
|---|---|---|---|---|---|---|
| Phê duyệt mục tiêu chương trình | A | R | C | I | C | I |
| Xác minh hiện trạng và baseline | I | A | R/C | R | R/C | I |
| Ưu tiên sáng kiến | A | R | C | C | C | I |
| Xây dựng kế hoạch chi tiết | I | A | C | R | C | I |
| Phê duyệt ngân sách/phạm vi | A | R | C | C | C | A* |
| Thực hiện hành động | I | A | C | R | C | I |
| Xác minh hiệu lực kiểm soát | I | C | A | C | R/C | I |
| Chấp nhận residual risk | I/C | C | R | I | C | A |
| Báo cáo và đóng chương trình | A | R | C | C | C | I |

Thẩm quyền ngân sách và phê duyệt cần được điều chỉnh theo cơ cấu thực tế. Mỗi quyết định cần có một cấp chịu trách nhiệm phù hợp; không dùng bảng RACI để thay thế ma trận thẩm quyền chính thức.

## 11. Quản lý rủi ro của chính chương trình cải tiến

Thay đổi để giảm rủi ro cũng có thể tạo rủi ro mới. Ví dụ, triển khai công cụ IAM có thể gây gián đoạn đăng nhập, làm sai ánh xạ vai trò hoặc tạo quyền quá rộng nếu dữ liệu nguồn không chính xác.

Các rủi ro triển khai thường gặp:

- Phạm vi hoặc yêu cầu không rõ.
- Dữ liệu nền không chính xác hoặc thiếu.
- Nguồn lực chuyên gia không sẵn sàng.
- Phụ thuộc nhà cung cấp hoặc tích hợp bị chậm.
- Người dùng không chấp nhận quy trình mới.
- Thay đổi gây gián đoạn dịch vụ.
- Kiểm soát mới không được cấu hình đúng.
- Bằng chứng nghiệm thu không đầy đủ.
- Chi phí vận hành sau triển khai vượt dự kiến.
- Sáng kiến khác cạnh tranh cùng nguồn lực.

Mỗi rủi ro chương trình cần có owner, đánh giá, biện pháp xử lý và trigger chuyển cấp. Không nên chỉ theo dõi rủi ro an toàn thông tin ban đầu mà bỏ qua rủi ro phát sinh trong quá trình cải tiến.

### Quản lý issue, assumption và dependency

- **Issue:** vấn đề đã xảy ra và đang ảnh hưởng kế hoạch.
- **Assumption:** giả định cần xác minh, có thể ảnh hưởng thời gian hoặc chi phí.
- **Dependency:** đầu ra hoặc quyết định cần từ sáng kiến/đơn vị khác.

Các mục này nên có mã, owner, hạn và trạng thái. Nếu giả định quan trọng không còn đúng, cần đánh giá lại kế hoạch thay vì tiếp tục theo mốc cũ.

## 12. Quản lý thay đổi và truyền thông

Kế hoạch cải tiến thường thay đổi quy trình, quyền hạn, công cụ và trách nhiệm. Nếu người chịu ảnh hưởng không hiểu lý do hoặc không được hỗ trợ, thay đổi có thể bị né tránh hoặc thực hiện hình thức.

### Phân tích tác động thay đổi

Xác định:

- Nhóm người dùng và đơn vị bị ảnh hưởng.
- Công việc, quy trình và công cụ thay đổi.
- Quyền hạn, trách nhiệm và tuyến phê duyệt mới.
- Kỹ năng cần có và khoảng cách năng lực.
- Thời gian chuyển đổi và hoạt động chạy song song.
- Rủi ro vận hành, bảo mật và quyền riêng tư.
- Hỗ trợ, tài liệu và kênh phản hồi.

### Kế hoạch truyền thông

Thông điệp nên giải thích:

- Vì sao cần cải tiến và rủi ro nào cần giảm.
- Điều gì sẽ thay đổi và điều gì người dùng cần thực hiện.
- Thời điểm, phạm vi và cách nhận hỗ trợ.
- Tác động đến vai trò và trách nhiệm.
- Cách phản hồi vấn đề hoặc báo cáo sai lệch.

Truyền thông cần phù hợp từng đối tượng. Lãnh đạo cần hiểu quyết định và nguồn lực; quản lý cần hiểu trách nhiệm triển khai; người dùng cần hướng dẫn thao tác; nhóm vận hành cần tài liệu kỹ thuật và cơ chế chuyển cấp.

### Đào tạo và củng cố

Đào tạo cần dựa trên hành vi hoặc năng lực mới cần thiết. Ví dụ, sau khi triển khai quy trình phê duyệt quyền, người quản lý cần thực hành đánh giá mục đích, phạm vi và thời hạn; người cấp quyền cần thực hành đối chiếu với quyết định; chủ sở hữu cần biết cách rà soát và xử lý ngoại lệ.

Không nên chỉ đo số người tham gia. Cần xác minh người dùng có thực hiện đúng quy trình và các lỗi phổ biến có giảm không.

## 13. Xây dựng KPI, KRI và KCI cho kế hoạch

Kế hoạch cần chỉ số để theo dõi tiến độ và xác định cải tiến có tạo ra kết quả hay không.

### Phân biệt các loại chỉ số

- **KPI:** theo dõi hiệu suất thực hiện mục tiêu hoặc hoạt động.
- **KRI:** cảnh báo mức độ hoặc xu hướng rủi ro.
- **KCI:** theo dõi việc thiết kế và vận hành kiểm soát.
- **Outcome measure:** đo kết quả thực tế sau thay đổi.

Không nên dùng một chỉ số để đại diện cho toàn bộ hiệu quả. Tỷ lệ hoàn thành task cao không chứng minh rủi ro đã giảm; cần kết hợp chỉ số kiểm soát và kết quả.

### Ví dụ bộ chỉ số

| Mục tiêu | Chỉ số | Loại | Cách đo tham khảo |
|---|---|---|---|
| Hoàn thành roadmap | Tỷ lệ mốc hoàn tất đúng hạn và được nghiệm thu. | KPI | Mốc đạt tiêu chí / tổng mốc đến hạn. |
| Bao phủ tài sản | Tỷ lệ hệ thống trọng yếu có owner và kiểm kê quyền đầy đủ. | KCI | Hệ thống đạt tiêu chí / tổng hệ thống trọng yếu thuộc phạm vi. |
| Giảm rủi ro truy cập | Số tài khoản đặc quyền không owner. | KRI | Đếm tài khoản đang hoạt động không có owner xác nhận. |
| Cải thiện phê duyệt | Tỷ lệ yêu cầu truy cập có phê duyệt đúng thẩm quyền. | KCI | Yêu cầu có hồ sơ hợp lệ / tổng yêu cầu được lấy mẫu. |
| Nâng hiệu lực kiểm soát | Tỷ lệ kiểm soát trọng yếu đạt kiểm tra vận hành. | KCI | Kiểm soát đạt tiêu chí / tổng kiểm soát được kiểm tra. |
| Giảm tồn đọng | Số rủi ro cao có hành động quá hạn. | KRI | Đếm hồ sơ còn mở và quá hạn tại ngày chốt. |
| Duy trì hành vi | Tỷ lệ nhóm mục tiêu thực hiện đúng quy trình mới. | Outcome/KPI | Trường hợp đạt hành vi / tổng trường hợp quan sát hợp lệ. |
| Nâng chất lượng bằng chứng | Tỷ lệ hồ sơ có bằng chứng được xác minh. | KCI | Hồ sơ đủ bằng chứng / tổng hồ sơ thuộc phạm vi. |

### Định nghĩa chỉ số

Mỗi chỉ số cần có:

- Tên và mục tiêu.
- Loại chỉ số.
- Phạm vi và đối tượng đo.
- Tử số, mẫu số hoặc cách tính.
- Nguồn dữ liệu và người cung cấp.
- Tần suất đo và thời điểm chốt.
- Baseline, target và threshold.
- Owner và người nhận báo cáo.
- Giới hạn, giả định và cách xác minh.
- Hành động khi vượt ngưỡng.

### Chọn baseline và target

Baseline phải được đo bằng định nghĩa đã thống nhất. Target cần dựa trên mức rủi ro, nghĩa vụ, năng lực và thời hạn. Nếu chưa có dữ liệu đáng tin, có thể dành một giai đoạn đầu để xác minh baseline và ghi rõ quyết định tạm thời.

Ngưỡng cần gắn với hành động. Ví dụ, bất kỳ tài khoản đặc quyền nào không có owner trên hệ thống trọng yếu có thể kích hoạt xử lý ngay, dù tỷ lệ tổng thể vẫn đạt target.

## 14. Theo dõi tiến độ và báo cáo

Báo cáo cần giúp người đọc biết kế hoạch đang ở đâu, rủi ro nào đang tăng, quyết định nào cần đưa ra và kết quả nào đã được xác minh.

### Trạng thái sáng kiến

Có thể dùng các trạng thái:

- Not started: chưa bắt đầu.
- On track: tiến độ phù hợp với baseline.
- At risk: có dấu hiệu ảnh hưởng mốc hoặc kết quả.
- Delayed: mốc đã trễ.
- Blocked: phụ thuộc hoặc quyết định đang ngăn tiến triển.
- Completed pending validation: hành động báo hoàn tất nhưng chưa xác minh.
- Validated: deliverable và tiêu chí nghiệm thu đã được kiểm tra.
- Closed: chuyển giao vận hành và hoàn tất điều kiện đóng.

Không nên dùng trạng thái “Completed” chỉ dựa trên lời xác nhận của người thực hiện. Cần phân biệt hoàn thành hoạt động với nghiệm thu và xác minh hiệu lực.

### Báo cáo cho lãnh đạo

Thông tin chính nên gồm:

- Mục tiêu và phạm vi chương trình.
- Tiến độ tổng thể và xu hướng so với baseline.
- Sáng kiến P1/P2, mốc quan trọng và phụ thuộc.
- Rủi ro chương trình và rủi ro an toàn thông tin còn lại.
- Ngân sách đã sử dụng, dự báo và nhu cầu nguồn lực.
- KPI/KRI/KCI và các ngưỡng bị vượt.
- Hành động quá hạn, quyết định cần phê duyệt.
- Lợi ích đã xác minh và giới hạn còn tồn tại.

### Báo cáo cho owner

Owner cần danh sách hành động, deadline, phụ thuộc, tiêu chí nghiệm thu, bằng chứng cần nộp và việc cần chuyển cấp. Báo cáo nên hỗ trợ thực hiện công việc, không chỉ tổng hợp màu sắc.

### Nhịp quản trị

Tần suất họp và báo cáo phụ thuộc quy mô, mức rủi ro và giai đoạn. Sáng kiến khẩn cấp có thể cần theo dõi hằng tuần hoặc theo mốc; chương trình ổn định có thể báo cáo hằng tháng. Rủi ro vượt ngưỡng cần chuyển cấp ngay theo quy định, không chờ kỳ báo cáo.

## 15. Quản lý bằng chứng và xác minh lợi ích

Mỗi hành động quan trọng cần bằng chứng chứng minh đã thực hiện và kết quả đáp ứng tiêu chí.

### Các loại bằng chứng

- Chính sách, quy trình và quyết định được phê duyệt.
- Cấu hình hệ thống và báo cáo bao phủ.
- Nhật ký cấp quyền, thu hồi và hoạt động đặc quyền.
- Kết quả quét, kiểm thử và đánh giá độc lập.
- Hồ sơ đào tạo và kết quả thực hành theo vai trò.
- Ticket, biên bản, xác nhận owner và kết quả nghiệm thu.
- Kết quả diễn tập, khôi phục và xác nhận nghiệp vụ.
- Báo cáo chỉ số và dữ liệu nguồn có thể tái tạo.
- Xác nhận nhà cung cấp và hồ sơ SLA.

### Tiêu chí bằng chứng

Bằng chứng nên có nguồn, thời điểm, phạm vi, người cung cấp, người xác minh và liên kết đến hành động. Cần kiểm tra tính đầy đủ, chính xác, phù hợp và tính toàn vẹn.

Ví dụ, ảnh chụp màn hình cấu hình MFA cho một tài khoản không chứng minh toàn bộ tài khoản quản trị đã được bảo vệ. Cần báo cáo phạm vi, đối chiếu danh mục định danh và lấy mẫu để xác minh.

### Xác minh hiệu lực

Sau khi triển khai, cần kiểm tra:

- Deliverable có đáp ứng tiêu chí nghiệm thu không?
- Kiểm soát có được áp dụng đúng phạm vi không?
- Kiểm soát có hoạt động trong thực tế không?
- Có tác động phụ hoặc rủi ro mới không?
- Chỉ số có cải thiện theo mục tiêu không?
- Residual risk đã được đánh giá lại chưa?
- Có cần hành động bổ sung hoặc thay đổi kế hoạch không?

Người xác minh nên độc lập phù hợp với mức rủi ro. Với thay đổi trọng yếu, không nên để người thực hiện là người duy nhất xác nhận thành công.

## 16. Chuyển giao sang vận hành và duy trì cải tiến

Một kế hoạch không hoàn tất chỉ vì dự án kết thúc. Cần chuyển trách nhiệm và năng lực sang các owner vận hành thường xuyên.

### Nội dung bàn giao

- Quy trình và chính sách được phê duyệt.
- Danh mục tài sản, quyền, kiểm soát và owner cập nhật.
- Cấu hình, hướng dẫn vận hành và tài liệu hỗ trợ.
- Tài khoản, quyền quản trị và thông tin liên hệ.
- Lịch kiểm tra, rà soát và bảo trì.
- KPI/KRI/KCI, dashboard và nguồn dữ liệu.
- Hợp đồng/SLA và trách nhiệm nhà cung cấp.
- Hồ sơ rủi ro còn lại, ngoại lệ và quyết định chấp nhận.
- Hành động còn mở, owner và hạn tiếp theo.
- Kế hoạch ứng phó khi kiểm soát thất bại.

### Tiêu chí đóng chương trình

Chương trình có thể đóng khi:

- Mục tiêu và phạm vi đã được đánh giá.
- Deliverable trọng yếu đã được nghiệm thu.
- Kiểm soát được xác minh theo tiêu chí.
- Owner vận hành đã nhận bàn giao và xác nhận trách nhiệm.
- Chỉ số và nhịp báo cáo đã hoạt động.
- Rủi ro còn lại đã được đánh giá và có quyết định phù hợp.
- Ngoại lệ và hành động còn mở có owner, thời hạn và biện pháp tạm thời.
- Bằng chứng được lưu theo chính sách.
- Sponsor hoặc cấp có thẩm quyền chấp thuận đóng.

Đóng chương trình không đồng nghĩa mọi rủi ro đã biến mất. Các rủi ro còn lại tiếp tục được quản lý trong risk register và quy trình vận hành.

### Chu trình cải tiến liên tục

Sau khi chuyển giao, tổ chức tiếp tục đo lường, rà soát, học từ sự cố và kiểm tra thay đổi bối cảnh. Khi mục tiêu không còn phù hợp hoặc kiểm soát suy giảm, cần mở hành động cải tiến mới. Có thể sử dụng chu trình Plan–Do–Check–Act:

1. Plan: xác định vấn đề, mục tiêu và phương án.
2. Do: triển khai thay đổi.
3. Check: đo kết quả và xác minh bằng chứng.
4. Act: chuẩn hóa, điều chỉnh hoặc khởi tạo vòng cải tiến tiếp theo.

## 17. Ví dụ tổng hợp: kế hoạch cải tiến quản trị truy cập đặc quyền

### Bối cảnh

Một doanh nghiệp cung cấp dịch vụ số có nhiều hệ thống trọng yếu trên hạ tầng đám mây và tại trung tâm dữ liệu. Đánh giá nội bộ cho thấy:

- Danh mục tài khoản đặc quyền chưa bao phủ đầy đủ một số hệ thống.
- Một số tài khoản không có owner xác nhận.
- Phê duyệt quyền quản trị được lưu rải rác trong email.
- Quyền tạm thời không phải lúc nào cũng tự hết hạn.
- Nhật ký phiên quản trị chưa tập trung.
- Kết quả rà soát quyền không có bằng chứng thu hồi đầy đủ.

Các vấn đề này làm tăng nguy cơ chiếm đoạt hoặc lạm dụng quyền, giảm khả năng truy vết và khó chứng minh việc kiểm soát.

### Mục tiêu chương trình

Trong hai quý, thiết lập quản trị quyền đặc quyền có phạm vi rõ, owner xác nhận, phê duyệt theo thẩm quyền, quyền tạm thời có thời hạn, hoạt động quản trị được giám sát và các đợt rà soát có bằng chứng.

### Sáng kiến và roadmap minh họa

| ID | Sáng kiến | Hành động chính | Thời gian minh họa | Owner |
|---|---|---|---|---|
| I-01 | Kiểm kê và ownership | Đối chiếu tài khoản với hệ thống, gán owner, xác định tài khoản mồ côi và xử lý. | Tháng 1 | IAM owner |
| I-02 | Chính sách và quy trình | Chuẩn hóa phân loại quyền, phê duyệt, ngoại lệ, thời hạn và recertification. | Tháng 1–2 | IAM governance |
| I-03 | Kiểm soát kỹ thuật | Mở rộng MFA, PAM/JIT, quản lý bí mật và ghi phiên theo mức rủi ro. | Tháng 2–5 | Infrastructure/security |
| I-04 | Giám sát và phản ứng | Tập trung log, xác định use case cảnh báo và quy trình điều tra. | Tháng 3–5 | SOC owner |
| I-05 | Đào tạo và thay đổi | Hướng dẫn owner, approver, operator và người dùng đặc quyền. | Tháng 2–6 | HR/L&D và IAM |
| I-06 | Xác minh và duy trì | Kiểm thử, lấy mẫu, recertification, dashboard và bàn giao vận hành. | Tháng 5–6 | GRC/assurance |

Các mốc thời gian chỉ là ví dụ. Kế hoạch thực tế cần xác minh số lượng hệ thống, năng lực tích hợp, thời gian mua sắm và lịch thay đổi sản xuất.

### Tiêu chí nghiệm thu

| Sáng kiến | Tiêu chí nghiệm thu |
|---|---|
| I-01 | Danh mục tài khoản đặc quyền có phạm vi hệ thống đã xác nhận, owner, trạng thái, loại quyền và hồ sơ xử lý tài khoản không xác định. |
| I-02 | Chính sách và workflow được phê duyệt; có ma trận thẩm quyền, SLA, điều kiện ngoại lệ và ngày rà soát. |
| I-03 | Tài khoản thuộc phạm vi đáp ứng yêu cầu MFA/PAM/JIT đã phê duyệt; có báo cáo bao phủ và kết quả kiểm tra mẫu. |
| I-04 | Log từ nguồn trọng yếu được thu thập; cảnh báo được kiểm thử; có owner và quy trình xử lý. |
| I-05 | Nhóm mục tiêu hoàn thành thực hành theo vai trò; kết quả và phản hồi được đánh giá. |
| I-06 | Kết quả kiểm tra độc lập, residual risk cập nhật, dashboard hoạt động và owner vận hành xác nhận bàn giao. |

### Chỉ số

| Chỉ số | Baseline minh họa | Target minh họa | Loại |
|---|---:|---:|---|
| Tài khoản đặc quyền có owner xác nhận | 78% | 100% trong phạm vi đã xác minh | KCI |
| Tài khoản đặc quyền đáp ứng MFA | 82% | 100% trừ ngoại lệ được phê duyệt | KCI |
| Quyền tạm thời hết hạn đúng hạn | 70% | Ít nhất 98% | KPI/KCI |
| Đợt rà soát hoàn tất đúng hạn và đủ bằng chứng | 75% | Ít nhất 95% | KCI |
| Tài khoản đặc quyền không có owner | 14 | 0 tài khoản không có owner hoặc quyết định xử lý hợp lệ | KRI |
| Xung đột SoD chưa xử lý | 6 | 0 xung đột không có quyết định/biện pháp hợp lệ | KRI |

Các số liệu là giả định để minh họa cách trình bày, không phải baseline hoặc mục tiêu thực tế của tổ chức. Target cần được xác nhận theo phạm vi, rủi ro, nghĩa vụ và năng lực.

### Rủi ro chương trình

- Dữ liệu tài khoản không đầy đủ khiến kiểm kê thiếu phạm vi.
- Một số hệ thống cũ không hỗ trợ tích hợp PAM.
- Thay đổi xác thực có thể ảnh hưởng hoạt động trực ca.
- Người quản lý chậm phê duyệt hoặc không xác nhận owner.
- Nhà cung cấp triển khai chậm hoặc thiếu bằng chứng kiểm thử.

Biện pháp quản lý gồm đối chiếu nhiều nguồn, xử lý thủ công có kiểm soát cho hệ thống cũ, thử nghiệm theo nhóm, lập lịch thay đổi, xác định người thay thế và đưa điều kiện hợp đồng vào kế hoạch.

### Báo cáo và quyết định

Steering committee xem xét tiến độ theo tháng, tập trung vào hệ thống chưa được kiểm kê, ngoại lệ MFA/PAM, phụ thuộc nhà cung cấp, rủi ro vượt khẩu vị và nhu cầu nguồn lực. Các quyết định chấp nhận rủi ro cần được ghi trong hồ sơ riêng với phạm vi, owner, thời hạn và ngày xem xét lại.

## 18. Ví dụ khác: cải thiện quản lý lỗ hổng

Một tổ chức có nhiều lỗ hổng nghiêm trọng quá SLA. Báo cáo hiện tại chỉ thể hiện số lượng ticket, không phân biệt tài sản trọng yếu, khả năng khai thác hoặc phạm vi scanner. Nhóm vận hành thường đóng ticket sau khi cài bản vá nhưng không có kết quả quét lại.

Một kế hoạch cải tiến có thể gồm:

1. Chuẩn hóa inventory và chủ sở hữu tài sản.
2. Xác định phạm vi quét và xử lý tài sản chưa được quét.
3. Xây dựng SLA theo mức độ, mức phơi lộ và mức quan trọng tài sản.
4. Tích hợp scanner, CMDB và ITSM bằng mã tài sản ổn định.
5. Thiết lập phê duyệt ngoại lệ, thời hạn và biện pháp bù trừ.
6. Yêu cầu bằng chứng quét lại hoặc xác minh cấu hình trước khi đóng.
7. Báo cáo tuổi lỗ hổng, tỷ lệ quá hạn, phạm vi bao phủ và phát hiện tái diễn.
8. Rà soát residual risk với owner khi không thể vá trong thời hạn.

Kế hoạch cần đo kết quả bảo mật và chất lượng quy trình. Giảm số ticket mở không đủ để chứng minh cải tiến nếu tài sản bị loại khỏi phạm vi quét hoặc ticket được đóng khi chưa xác minh.

## 19. Lỗi thường gặp khi hoàn thiện kế hoạch cải tiến

- **Bắt đầu từ giải pháp có sẵn:** chọn mua công cụ trước khi xác minh nguyên nhân và yêu cầu.
- **Không có baseline:** không biết trạng thái ban đầu và không thể chứng minh tiến bộ.
- **Mục tiêu quá chung:** không xác định được kết quả, phạm vi hoặc tiêu chí nghiệm thu.
- **Chỉ xử lý triệu chứng:** đóng phát hiện riêng lẻ nhưng không giải quyết nguyên nhân gốc.
- **Không ưu tiên theo rủi ro:** phân bổ nguồn lực theo mức độ dễ làm hoặc tiếng nói của đơn vị.
- **Không phân biệt ưu tiên với khả năng thực hiện:** trì hoãn biện pháp khẩn cấp vì dự án dài hạn chưa sẵn sàng.
- **Hành động không có owner:** nhiệm vụ không có người chịu trách nhiệm cuối cùng.
- **Deadline thiếu căn cứ:** thời hạn không xét phụ thuộc, năng lực và nghĩa vụ.
- **Không có tiêu chí nghiệm thu:** báo hoàn tất nhưng không thể xác minh kết quả.
- **Thiếu ngân sách vận hành:** triển khai xong nhưng không có nguồn lực duy trì.
- **Không quản lý rủi ro thay đổi:** cải tiến tạo ra gián đoạn hoặc quyền truy cập sai.
- **Không có sự tham gia của nghiệp vụ:** thiết kế kỹ thuật không giải quyết được tác động thực tế.
- **Chỉ đo tiến độ:** báo cáo task hoàn thành mà không đo hiệu lực kiểm soát và residual risk.
- **Bằng chứng phân tán:** không thể truy vết từ mục tiêu đến hành động và kết quả.
- **Không chuyển giao:** dự án kết thúc nhưng owner vận hành không nhận trách nhiệm.
- **Chấp nhận rủi ro ngầm:** hành động bị hoãn nhưng không có quyết định, biện pháp tạm thời hoặc thời hạn mới.
- **Không cập nhật kế hoạch:** thay đổi bối cảnh nhưng roadmap và giả định vẫn giữ nguyên.

## 20. Bài tập tổng hợp: hoàn thiện kế hoạch cải tiến GRC

### Bối cảnh

Một doanh nghiệp cung cấp nền tảng dịch vụ số đã thực hiện đánh giá quản trị rủi ro an toàn thông tin. Kết quả cho thấy:

- Risk register có một số hồ sơ thiếu owner và risk statement chưa rõ nguyên nhân – sự kiện – tác động.
- Rủi ro cao quá hạn chưa được chuyển cấp nhất quán.
- Quyền đặc quyền ở một số hệ thống chưa được rà soát và thiếu bằng chứng phê duyệt.
- Lỗ hổng nghiêm trọng được theo dõi bằng nhiều bảng tính, chưa đối chiếu đầy đủ với inventory.
- Nhà cung cấp trọng yếu chưa cung cấp bằng chứng diễn tập khôi phục.
- Một số hành động sau sự cố được đóng khi chưa xác minh hiệu lực.
- Chỉ số GRC chưa có định nghĩa thống nhất và báo cáo chưa thể hiện rủi ro còn lại.
- Nhân viên chưa rõ kênh báo cáo email đáng ngờ và phản hồi sau báo cáo chưa nhất quán.

Lãnh đạo yêu cầu xây dựng kế hoạch cải tiến trong hai quý, với ngân sách và nhân lực có giới hạn. Một số hệ thống cũ khó tích hợp ngay; nghĩa vụ hợp đồng và yêu cầu bảo vệ dữ liệu vẫn phải được đáp ứng.

### Nhiệm vụ

1. Xác định phạm vi kế hoạch và các mục tiêu quản trị cần bảo vệ.
2. Nhóm các phát hiện theo nguyên nhân chung, tránh tạo sáng kiến trùng lặp.
3. Mô tả hiện trạng, trạng thái mục tiêu và khoảng cách cho từng miền.
4. Xác định ít nhất năm mục tiêu cải tiến có thể đo lường.
5. Ưu tiên sáng kiến theo rủi ro, nghĩa vụ, phụ thuộc, chi phí và khả năng thực hiện.
6. Xây dựng roadmap hai quý, phân biệt biện pháp khẩn cấp, quick wins và thay đổi nền tảng.
7. Với mỗi sáng kiến, nêu deliverable, action owner, deadline, phụ thuộc và tiêu chí nghiệm thu.
8. Xây dựng RACI và cơ chế steering committee.
9. Đề xuất ngân sách/nguồn lực và nêu giả định.
10. Thiết kế KPI, KRI, KCI có baseline, target, threshold và nguồn dữ liệu.
11. Xác định rủi ro triển khai và biện pháp bù trừ.
12. Xây kế hoạch bằng chứng, xác minh hiệu lực và chuyển giao vận hành.
13. Chuẩn bị báo cáo lãnh đạo nêu quyết định, nguồn lực và rủi ro còn lại cần xem xét.

### Mẫu bảng tổng hợp kế hoạch

| ID | Vấn đề/rủi ro | Mục tiêu cải tiến | Sáng kiến/hành động | Ưu tiên | Owner | Mốc | Bằng chứng/tiêu chí |
|---|---|---|---|---|---|---|---|
| IMP-01 | Ghi vấn đề và nguồn xác minh. | Mô tả trạng thái cần đạt. | Ghi sáng kiến và hành động cụ thể. | P1–P4 | Vai trò chịu trách nhiệm. | Ngày/mốc. | Deliverable và tiêu chí nghiệm thu. |
| IMP-02 |  |  |  |  |  |  |  |
| IMP-03 |  |  |  |  |  |  |  |
| IMP-04 |  |  |  |  |  |  |  |
| IMP-05 |  |  |  |  |  |  |  |

### Gợi ý phân tích

- Các hồ sơ risk register thiếu owner, thiếu chất lượng mô tả và thiếu chuyển cấp có thể cùng thuộc sáng kiến cải thiện quy trình quản trị rủi ro.
- Vấn đề IAM và quyền đặc quyền cần có kiểm kê, thẩm quyền, recertification, kiểm soát kỹ thuật và bằng chứng.
- Quản lý lỗ hổng cần kết nối inventory, scanner, SLA, ticket và xác minh sau vá.
- Nhà cung cấp cần được ưu tiên theo mức trọng yếu và phụ thuộc; yêu cầu bằng chứng khôi phục và điều khoản hợp đồng.
- Hành động sau sự cố cần có tiêu chí đóng và xác minh độc lập phù hợp mức rủi ro.
- Chỉ số cần đo cả tiến độ, chất lượng kiểm soát và kết quả rủi ro; không chỉ đếm số task đóng.
- Với hệ thống cũ chưa tích hợp, có thể thiết kế kiểm soát bù trừ có thời hạn và kế hoạch thay thế.
- Ngân sách thiếu cần dẫn đến quyết định ưu tiên minh bạch, không được tự động bỏ qua nghĩa vụ hoặc chấp nhận residual risk.
- Kế hoạch chỉ hoàn tất khi owner vận hành nhận bàn giao và cơ chế giám sát tiếp tục hoạt động.

## 21. Checklist trước khi trình phê duyệt

### Căn cứ và mục tiêu

- [ ] Phạm vi, kỳ kế hoạch và mục tiêu kinh doanh được xác định.
- [ ] Nguồn phát hiện và bằng chứng đã được xác minh.
- [ ] Nguyên nhân gốc và tác động được mô tả rõ.
- [ ] Hiện trạng và baseline có dữ liệu hoặc giới hạn được ghi nhận.
- [ ] Trạng thái mục tiêu có thể kiểm chứng.

### Ưu tiên và thiết kế

- [ ] Sáng kiến liên kết với rủi ro, nghĩa vụ hoặc khoảng cách kiểm soát.
- [ ] Ưu tiên có căn cứ và được giải thích.
- [ ] Có biện pháp tạm thời cho rủi ro cần xử lý sớm.
- [ ] Hành động cụ thể, có owner và deadline.
- [ ] Phụ thuộc, giả định và tiêu chí nghiệm thu được xác định.
- [ ] Rủi ro triển khai và phương án dự phòng được đánh giá.

### Nguồn lực và quản trị

- [ ] Sponsor, program owner và initiative owner được phân công.
- [ ] RACI và thẩm quyền phê duyệt rõ ràng.
- [ ] Ngân sách, nhân lực và năng lực vận hành được xác nhận.
- [ ] Kế hoạch thay đổi, truyền thông và đào tạo phù hợp.
- [ ] Cơ chế báo cáo, chuyển cấp và xử lý ngoại lệ được thiết lập.

### Đo lường và bằng chứng

- [ ] KPI/KRI/KCI có định nghĩa, baseline, target và threshold.
- [ ] Nguồn dữ liệu và owner được xác định.
- [ ] Bằng chứng và người xác minh được quy định.
- [ ] Có tiêu chí đánh giá residual risk và khẩu vị.
- [ ] Có kế hoạch chuyển giao và giám sát sau triển khai.
- [ ] Hành động còn mở và ngoại lệ có owner, thời hạn và quyết định.

Checklist hỗ trợ chuẩn bị hồ sơ phê duyệt. Nó không thay thế đánh giá chuyên môn, kiểm tra nghĩa vụ hoặc quyết định chấp nhận rủi ro theo thẩm quyền.

## Ghi nhớ

- Kế hoạch cải tiến chuyển phát hiện, rủi ro và khoảng cách thành mục tiêu, sáng kiến, hành động, nguồn lực, trách nhiệm và kết quả có thể kiểm chứng.
- Bắt đầu từ bằng chứng và nguyên nhân đã xác minh; phân biệt triệu chứng với nguyên nhân gốc.
- Mô tả rõ hiện trạng, trạng thái mục tiêu và khoảng cách.
- Mục tiêu cần cụ thể, đo lường được, khả thi, liên quan và có thời hạn.
- Ưu tiên dựa trên rủi ro, nghĩa vụ, tác động, phụ thuộc, chi phí và khả năng thực hiện; không để điểm tổng che khuất ngưỡng bắt buộc.
- Kế hoạch cần có sáng kiến, workstream, hành động, deliverable, owner, deadline và tiêu chí nghiệm thu.
- Roadmap cần kết hợp biện pháp khẩn cấp, quick wins và thay đổi nền tảng.
- Ngân sách phải tính cả triển khai, chuyển đổi và vận hành dài hạn.
- RACI, sponsor, steering committee và cơ chế chuyển cấp giúp duy trì trách nhiệm.
- KPI/KRI/KCI cần đo tiến độ, hiệu lực kiểm soát và kết quả giảm rủi ro.
- Bằng chứng cần được xác minh; hoàn thành task không tự chứng minh residual risk đã giảm.
- Chuyển giao vận hành, theo dõi ngoại lệ và rà soát định kỳ là điều kiện để cải tiến được duy trì.

Hoàn thiện kế hoạch cải tiến giúp tổ chức chuyển các phát hiện rời rạc thành lộ trình thay đổi có thứ tự, có nguồn lực và có trách nhiệm. Khi mục tiêu gắn với rủi ro, hành động có tiêu chí nghiệm thu, kết quả được đo bằng dữ liệu đáng tin và residual risk được xem xét đúng thẩm quyền, kế hoạch trở thành công cụ điều hành GRC có thể kiểm chứng và duy trì qua thời gian.
