# Exercise và test trong quản trị liên tục kinh doanh

Kế hoạch liên tục kinh doanh (Business Continuity Plan — BCP) và kế hoạch khôi phục công nghệ thông tin (Disaster Recovery Plan — DRP) chỉ có giá trị khi tổ chức biết chúng có thể vận hành trong điều kiện gián đoạn thực tế. Một tài liệu có thể mô tả đúng vai trò, đầu mối, quy trình và phương án dự phòng, nhưng khi sự cố xảy ra, nhân sự có thể không liên lạc được, dữ liệu sao lưu có thể không khôi phục được, nhà cung cấp có thể không đáp ứng thời gian cam kết hoặc phương án làm việc thủ công có thể không đủ công suất.

**Exercise và test** là các hoạt động có kế hoạch nhằm kiểm tra, thực hành và đánh giá khả năng duy trì hoặc khôi phục hoạt động khi xảy ra gián đoạn. Chúng giúp xác minh con người hiểu vai trò, quy trình có thể thực hiện, công nghệ có thể khôi phục, nhà cung cấp có thể phối hợp và các mục tiêu phục hồi có khả năng đạt được. Kết quả phải tạo ra bằng chứng, phát hiện, hành động khắc phục và thông tin đầu vào cho việc cập nhật BCP, DRP, chiến lược liên tục kinh doanh và hồ sơ rủi ro.

Trong chương trình quản trị liên tục kinh doanh, exercise thường bao gồm hoạt động thảo luận, diễn tập hoặc mô phỏng một tình huống gián đoạn; test thường tập trung xác minh một năng lực, quy trình hoặc thành phần cụ thể. Cách dùng thuật ngữ có thể khác nhau giữa các tổ chức và tiêu chuẩn. Điều quan trọng là xác định rõ mục tiêu, phạm vi, phương pháp, tiêu chí thành công và bằng chứng cho từng hoạt động.

Một chương trình hiệu quả không chỉ tổ chức diễn tập để hoàn thành lịch. Nó lựa chọn tình huống dựa trên phân tích tác động kinh doanh (BIA), đánh giá rủi ro, mức độ trọng yếu, thay đổi hệ thống và bài học từ sự cố; sau đó kiểm tra các giả định quan trọng và theo dõi đến khi các điểm yếu được xử lý.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích của exercise và test trong hệ thống quản lý liên tục kinh doanh.
- Phân biệt exercise, test, drill, rehearsal, simulation và hoạt động kiểm tra thông thường.
- Lựa chọn hình thức thực hành phù hợp với mục tiêu và mức độ trọng yếu.
- Xây dựng chương trình exercise/test dựa trên BIA, rủi ro và chiến lược phục hồi.
- Thiết kế mục tiêu, kịch bản, phạm vi, giả định, vai trò và tiêu chí đánh giá.
- Tổ chức thực hiện an toàn, có kiểm soát và có bằng chứng.
- Đánh giá kết quả theo RTO, RPO, MTPD và các chỉ số vận hành phù hợp.
- Lập báo cáo sau diễn tập, theo dõi hành động khắc phục và kiểm tra lại.
- Tích hợp kết quả vào BCP, DRP, quản lý nhà cung cấp và hồ sơ rủi ro.

## 1. Exercise và test là gì?

Exercise là hoạt động có cấu trúc để con người, nhóm hoặc tổ chức thực hành một phần hay toàn bộ năng lực ứng phó và duy trì hoạt động trong tình huống gián đoạn. Hoạt động có thể diễn ra trên bàn thảo luận, trong môi trường mô phỏng hoặc tại môi trường vận hành được kiểm soát.

Test là hoạt động xác minh một thành phần, quy trình, công nghệ hoặc khả năng cụ thể có đáp ứng yêu cầu đã xác định hay không. Ví dụ, khôi phục một bản sao lưu vào môi trường kiểm thử để đo thời gian phục hồi và kiểm tra tính toàn vẹn dữ liệu.

Exercise và test bổ trợ cho nhau. Exercise có thể phát hiện rằng vai trò ra quyết định chưa rõ, trong khi test kỹ thuật xác minh hệ thống dự phòng có thể khởi động. Một exercise có thể bao gồm nhiều test; kết quả test cũng có thể trở thành đầu vào cho exercise rộng hơn.

### Mục đích chính

- Xác minh kế hoạch và quy trình có thể thực hiện trong thực tế.
- Kiểm tra năng lực của nhân sự, nhóm điều phối và lãnh đạo.
- Đo khả năng khôi phục hệ thống, dữ liệu, cơ sở và dịch vụ.
- Xác minh phụ thuộc vào nhà cung cấp và đối tác.
- Kiểm tra khả năng duy trì các hoạt động ưu tiên.
- Đánh giá tính phù hợp của RTO, RPO, MTPD và giả định trong BIA.
- Phát hiện lỗ hổng về nguồn lực, liên lạc, quyền quyết định và phối hợp.
- Cải thiện nhận thức, kỹ năng và sự sẵn sàng của tổ chức.
- Cung cấp bằng chứng cho quản trị, kiểm toán và cải tiến liên tục.

### Exercise/test không chỉ là kiểm tra tài liệu

Đọc lại BCP có thể phát hiện thông tin lỗi thời, nhưng không chứng minh người được phân công có thể thực hiện nhiệm vụ. Tương tự, xác nhận một bản sao lưu tồn tại không chứng minh dữ liệu có thể khôi phục và sử dụng được. Cần chọn phương pháp kiểm tra phù hợp với điều cần xác minh.

## 2. Phân biệt exercise, test và các hoạt động liên quan

Các thuật ngữ có thể được sử dụng khác nhau theo tiêu chuẩn hoặc quy trình nội bộ. Bảng sau mô tả cách phân biệt thực dụng để thiết kế chương trình.

| Hoạt động | Trọng tâm | Ví dụ |
|---|---|---|
| Exercise | Thực hành phối hợp và năng lực ứng phó trước tình huống | Ban chỉ huy thảo luận cách xử lý khi trung tâm dữ liệu ngừng hoạt động |
| Test | Xác minh một năng lực hoặc thành phần cụ thể | Khôi phục cơ sở dữ liệu từ bản sao lưu và đo thời gian |
| Drill | Thực hành một thao tác hoặc quy trình có phạm vi hẹp | Nhân viên trực thực hiện quy trình thông báo khẩn cấp |
| Rehearsal | Diễn tập lại vai trò, kịch bản hoặc chuỗi hành động trước khi vận hành | Nhóm quản lý khủng hoảng tập trình tự ra quyết định |
| Walkthrough | Đi qua từng bước của kế hoạch để xác định tính đầy đủ và khả thi | Chủ quy trình cùng nhóm CNTT rà soát các bước chuyển sang phương án thủ công |
| Tabletop | Thảo luận một tình huống giả định, thường không tác động đến hệ thống thật | Nhóm lãnh đạo xử lý tình huống nhà cung cấp thanh toán ngừng dịch vụ |
| Simulation | Mô phỏng một số điều kiện hoặc diễn biến để thực hành phản ứng | Mô phỏng lượng yêu cầu hỗ trợ tăng mạnh khi kênh chính gián đoạn |
| Full-scale exercise | Thực hành phối hợp nhiều nhóm và năng lực trong phạm vi lớn | Diễn tập chuyển hoạt động sang địa điểm dự phòng |
| Inspection/review | Kiểm tra trạng thái hoặc bằng chứng tại một thời điểm | Kiểm tra danh sách liên lạc, cấu hình sao lưu và trạng thái hợp đồng |

### Chọn đúng hoạt động

Nếu câu hỏi là “mọi người có biết ai quyết định và cần làm gì không?”, tabletop hoặc walkthrough có thể phù hợp. Nếu câu hỏi là “bản sao lưu có khôi phục được trong thời gian mục tiêu không?”, cần test phục hồi. Nếu cần kiểm tra khả năng phối hợp nhiều nhóm và nhà cung cấp, có thể tổ chức functional hoặc full-scale exercise.

### Không đồng nhất hoàn thành với hiệu quả

Một buổi diễn tập hoàn thành đúng lịch nhưng không có mục tiêu đo được, không ghi nhận phát hiện hoặc không theo dõi hành động sẽ tạo ít giá trị. Một test thất bại có kiểm soát vẫn có thể rất hữu ích nếu phát hiện đúng khoảng trống và dẫn đến khắc phục.

## 3. Vị trí của exercise/test trong hệ thống quản lý liên tục kinh doanh

Exercise/test là một phần của chu trình quản trị liên tục kinh doanh. Chúng cần dựa trên thông tin và quyết định từ các hoạt động khác.

### Kết nối với Business Impact Analysis

BIA xác định hoạt động ưu tiên, tác động theo thời gian, phụ thuộc và mục tiêu phục hồi. Kết quả BIA giúp chọn quy trình cần diễn tập, hệ thống cần kiểm thử, mức gián đoạn cần mô phỏng và tiêu chí đánh giá.

### Kết nối với đánh giá rủi ro

Đánh giá rủi ro chỉ ra mối đe dọa, điểm yếu và kịch bản có thể làm gián đoạn hoạt động. Chương trình exercise/test cần ưu tiên những kịch bản có tác động lớn, khả năng xảy ra đáng kể hoặc kiểm soát chưa được xác minh.

### Kết nối với chiến lược liên tục

Chiến lược có thể gồm làm việc từ xa, địa điểm thay thế, nhà cung cấp dự phòng, quy trình thủ công, sao lưu, phục hồi hệ thống hoặc chuyển tải sang nền tảng khác. Exercise/test cần xác minh các lựa chọn đó có thể kích hoạt và vận hành như dự kiến.

### Kết nối với BCP và DRP

BCP mô tả cách duy trì hoạt động ưu tiên; DRP mô tả cách phục hồi công nghệ và dữ liệu. Exercise/test cần kiểm tra cả phần nghiệp vụ lẫn công nghệ, đồng thời xác minh điểm bàn giao giữa hai kế hoạch.

### Kết nối với quản lý sự cố và khủng hoảng

Sự cố an toàn thông tin, mất điện, lỗi nhà cung cấp hoặc thiên tai có thể kích hoạt cả incident response, crisis management, BCP và DRP. Diễn tập cần kiểm tra cách phân loại sự kiện, chuyển cấp, trao đổi thông tin và quyết định chuyển từ xử lý sự cố sang duy trì hoạt động.

### Chu trình cải tiến

<pre>
BIA và đánh giá rủi ro
          |
          v
Chiến lược và kế hoạch liên tục
          |
          v
Chương trình exercise/test
          |
          v
Thực hiện và thu thập bằng chứng
          |
          v
Đánh giá, phát hiện và hành động khắc phục
          |
          v
Cập nhật kế hoạch, kiểm soát và hồ sơ rủi ro
          |
          +------> Chu kỳ exercise/test tiếp theo
</pre>

## 4. Nguyên tắc thiết kế chương trình

### Dựa trên rủi ro và mức độ trọng yếu

Ưu tiên hoạt động trọng yếu, phụ thuộc khó thay thế, dữ liệu quan trọng, hệ thống có thời gian phục hồi ngắn và phương án chưa từng được kiểm chứng.

### Mục tiêu rõ và đo được

Mỗi hoạt động cần trả lời điều gì phải được xác minh, bằng chứng nào chứng minh kết quả và ngưỡng nào được xem là đạt.

### Tăng dần độ phức tạp

Bắt đầu từ walkthrough hoặc tabletop, tiếp theo là test từng thành phần, rồi mới tổ chức functional hoặc full-scale exercise khi tổ chức đã sẵn sàng.

### Bao phủ người, quy trình, công nghệ và đối tác

Không tập trung riêng vào CNTT. Liên tục kinh doanh còn phụ thuộc nhân sự, cơ sở, thông tin, phương tiện liên lạc, tài chính, logistics và nhà cung cấp.

### Thực tế nhưng an toàn

Kịch bản cần đủ thực tế để kiểm tra giả định, nhưng phải có giới hạn rõ để không gây gián đoạn thật ngoài dự kiến, làm mất dữ liệu hoặc ảnh hưởng khách hàng.

### Có người đánh giá độc lập phù hợp

Người điều phối và người đánh giá cần biết mục tiêu và tiêu chí. Với hoạt động trọng yếu, nên có người đánh giá không trực tiếp sở hữu quy trình được kiểm tra.

### Ghi nhận cả điểm mạnh và điểm yếu

Báo cáo cần chỉ ra điều gì hoạt động tốt, điều gì chưa đạt, vì sao và cần thay đổi gì. Mục tiêu là cải thiện năng lực, không phải tìm người để quy trách nhiệm.

### Theo dõi đến khi xác minh

Phát hiện chỉ được đóng khi hành động hoàn tất và có bằng chứng hiệu lực. Với vấn đề quan trọng, cần retest hoặc kiểm tra lại trong một hoạt động tiếp theo.

## 5. Xây dựng chương trình exercise/test

Chương trình là danh mục hoạt động được lập kế hoạch theo chu kỳ, có chủ sở hữu, phạm vi, nguồn lực và phương pháp đánh giá.

### Đầu vào chương trình

- Kết quả BIA và danh sách hoạt động ưu tiên.
- Đánh giá rủi ro và kịch bản gián đoạn.
- BCP, DRP, crisis management plan và incident response plan.
- Mục tiêu RTO, RPO, MTPD và mức dịch vụ tối thiểu.
- Danh mục hệ thống, dữ liệu, cơ sở và nhà cung cấp trọng yếu.
- Kết quả exercise/test trước đây.
- Sự cố thực tế, thay đổi tổ chức và thay đổi công nghệ.
- Nghĩa vụ hợp đồng, yêu cầu pháp lý và tiêu chuẩn áp dụng.
- Khả năng nguồn lực, ngân sách và lịch hoạt động.

### Xác định phạm vi

Chương trình có thể bao phủ toàn tổ chức hoặc tập trung vào một đơn vị, quy trình, hệ thống, địa điểm hay nhà cung cấp. Cần ghi rõ phần nào nằm ngoài phạm vi và lý do.

### Xác định tần suất

Không có một lịch duy nhất phù hợp cho mọi tổ chức. Tần suất cần dựa trên mức trọng yếu, thay đổi, rủi ro, yêu cầu áp dụng và kết quả trước đây. Hoạt động có rủi ro cao, thay đổi thường xuyên hoặc thời gian phục hồi ngắn thường cần được kiểm tra thường xuyên hơn.

### Danh mục chương trình

| Trường | Nội dung |
|---|---|
| Mã hoạt động | Định danh exercise/test |
| Mục tiêu | Năng lực hoặc giả định cần xác minh |
| Kịch bản | Loại gián đoạn được xem xét |
| Phạm vi | Quy trình, hệ thống, địa điểm, đơn vị và đối tác |
| Phương pháp | Tabletop, walkthrough, test kỹ thuật, functional hoặc full-scale |
| Mức ưu tiên | Dựa trên rủi ro và mức trọng yếu |
| Chủ sở hữu | Người chịu trách nhiệm tổ chức |
| Người tham gia | Các vai trò cần có |
| Thời gian | Ngày dự kiến và thời lượng |
| Tiêu chí thành công | Ngưỡng và bằng chứng |
| Người đánh giá | Người thu thập và đánh giá kết quả |
| Hành động tiếp theo | Báo cáo, remediation và retest |

### Cân bằng phạm vi

Một chương trình tốt kết hợp nhiều hình thức. Tabletop có thể kiểm tra quyết định và liên lạc; test kỹ thuật xác minh khôi phục; exercise liên chức năng kiểm tra bàn giao giữa các nhóm; test nhà cung cấp xác minh cam kết và đầu mối hỗ trợ.

## 6. Xác định mục tiêu và tiêu chí thành công

Mục tiêu phải mô tả năng lực cần chứng minh, không chỉ mô tả hoạt động sẽ tổ chức.

### Ví dụ mục tiêu chưa đủ rõ

“Diễn tập BCP cho hệ thống thanh toán.”

Mục tiêu này chưa nêu năng lực nào cần kiểm tra, ai tham gia, tiêu chí nào được dùng hoặc bằng chứng nào phải thu thập.

### Ví dụ mục tiêu tốt hơn

“Xác minh nhóm điều phối có thể kích hoạt BCP cho dịch vụ thanh toán, thông báo đúng các bên liên quan, chuyển sang phương án xử lý thay thế và duy trì mức giao dịch tối thiểu đã được phê duyệt trong thời gian mục tiêu.”

### Tiêu chí thành công

Tiêu chí có thể gồm:

- Thời gian phát hiện và chuyển cấp.
- Thời gian triệu tập nhóm ứng phó.
- Tỷ lệ đầu mối liên lạc nhận được thông báo.
- Thời gian đưa ra quyết định kích hoạt BCP/DRP.
- Thời gian khôi phục chức năng ưu tiên.
- Mức dữ liệu mất hoặc sai lệch so với RPO.
- Khối lượng công việc xử lý được trong phương án thay thế.
- Mức độ hoàn chỉnh của hồ sơ và bằng chứng.
- Khả năng phối hợp với nhà cung cấp.
- Mức độ tuân thủ giới hạn an toàn và phê duyệt.

### Đặt ngưỡng trước khi thực hiện

Không nên đợi đến sau diễn tập mới quyết định thế nào là đạt. Ngưỡng phải được xác định trước dựa trên BIA, yêu cầu dịch vụ, khả năng nguồn lực và quyết định quản trị. Nếu không đạt, cần phân tích nguyên nhân thay vì điều chỉnh tiêu chí sau sự kiện để làm kết quả trông tốt hơn.

## 7. Thiết kế kịch bản

Kịch bản là tình huống giả định hoặc điều kiện kiểm thử dùng để kích hoạt các bước ứng phó và phục hồi.

### Nguồn xây dựng kịch bản

- Các mối đe dọa trong đánh giá rủi ro.
- Phụ thuộc trọng yếu trong BIA.
- Sự cố đã xảy ra tại tổ chức hoặc ngành.
- Thay đổi nhà cung cấp, công nghệ hoặc địa điểm.
- Tình huống gián đoạn có khả năng ảnh hưởng nhiều đơn vị.
- Điểm yếu hoặc giả định chưa được xác minh.

### Thành phần kịch bản

- Bối cảnh và mục đích.
- Sự kiện khởi phát.
- Diễn biến theo thời gian.
- Tác động đến người, quy trình, dữ liệu và công nghệ.
- Phụ thuộc bị ảnh hưởng.
- Thông tin ban đầu và thông tin bổ sung.
- Quyết định cần đưa ra.
- Điều kiện kết thúc.
- Giới hạn an toàn.

### Kịch bản cần thực tế và có tính thử thách

Kịch bản quá đơn giản có thể không kiểm tra được khả năng phối hợp. Kịch bản quá phức tạp hoặc chứa quá nhiều sự kiện không liên quan có thể làm người tham gia mất tập trung. Nên chọn một số giả định quan trọng và tăng độ phức tạp có chủ đích.

### Inject

Inject là thông tin hoặc sự kiện được đưa vào trong quá trình exercise để kiểm tra cách người tham gia phản ứng. Ví dụ, sau khi nhóm kích hoạt phương án dự phòng, điều phối viên đưa thêm thông tin rằng nhà cung cấp liên lạc chưa phản hồi hoặc dữ liệu khôi phục có sai lệch.

Inject cần:

- Phù hợp với mục tiêu.
- Có thời điểm và người đưa vào rõ ràng.
- Không làm lộ trước toàn bộ diễn biến nếu mục tiêu cần đánh giá phản ứng.
- Không tạo hiểu nhầm rằng đang xảy ra sự cố thật.
- Có phương án dừng nếu hoạt động vượt giới hạn.

### Giả định và giới hạn

Ghi rõ điều kiện nào được giả định, chẳng hạn nhân sự chủ chốt có mặt, hệ thống kiểm thử sẵn sàng hoặc nhà cung cấp tham gia. Kết quả chỉ chứng minh những gì đã được kiểm tra trong phạm vi đó; không nên khái quát quá mức.

## 8. Các hình thức exercise

### Tabletop exercise

Người tham gia thảo luận cách xử lý một tình huống theo vai trò và kế hoạch. Điều phối viên đưa thông tin theo từng giai đoạn, người tham gia nêu quyết định, hành động và thông tin cần trao đổi.

Phù hợp để kiểm tra:

- Vai trò và quyền ra quyết định.
- Kích hoạt BCP/DRP.
- Luồng thông tin và chuyển cấp.
- Phối hợp giữa nghiệp vụ, CNTT, pháp chế, truyền thông và lãnh đạo.
- Tính đầy đủ của kế hoạch.

Tabletop ít gây tác động đến vận hành thật, nhưng không chứng minh công nghệ có thể khôi phục.

### Walkthrough

Người tham gia đi qua từng bước trong kế hoạch và kiểm tra thông tin, đầu mối, tài nguyên, biểu mẫu, điều kiện kích hoạt và thứ tự hành động.

Phù hợp khi:

- Kế hoạch mới được xây dựng.
- Có thay đổi vai trò hoặc quy trình.
- Cần kiểm tra danh sách liên hệ và phụ thuộc.
- Muốn phát hiện mâu thuẫn hoặc bước còn thiếu trước test lớn.

### Functional exercise

Nhóm thực hiện các chức năng ứng phó trong môi trường hoặc bối cảnh được kiểm soát. Hoạt động có thể kiểm tra trung tâm điều phối, nhóm phục hồi, bộ phận nghiệp vụ và nhà cung cấp.

Phù hợp để kiểm tra:

- Phối hợp và luồng quyết định.
- Kích hoạt nhóm và quy trình.
- Thực hiện nhiệm vụ theo vai trò.
- Trao đổi thông tin giữa các bộ phận.

### Full-scale exercise

Đây là hoạt động có phạm vi rộng, nhiều nhóm và có thể sử dụng địa điểm, thiết bị hoặc hệ thống dự phòng. Cần chuẩn bị kỹ về an toàn, điều phối, truyền thông và khả năng quay lại trạng thái bình thường.

Phù hợp khi tổ chức đã có kinh nghiệm và cần xác minh khả năng phối hợp toàn diện.

### Drill

Drill tập trung vào một thao tác hoặc chuỗi thao tác hẹp, ví dụ kích hoạt cây liên lạc, sơ tán, chuyển sang phương thức làm việc từ xa hoặc gọi đầu mối trực.

### Diễn tập phối hợp với bên ngoài

Có thể mời nhà cung cấp, đối tác, đơn vị quản lý tòa nhà, dịch vụ khẩn cấp hoặc bên liên quan tham gia. Cần thống nhất phạm vi, thông tin được chia sẻ, vai trò và điều kiện dừng trước khi thực hiện.

## 9. Các loại test thường gặp

### Test sao lưu và phục hồi dữ liệu

Xác minh dữ liệu sao lưu có thể đọc, giải mã, khôi phục và sử dụng. Cần kiểm tra tính toàn vẹn, phạm vi, thời gian phục hồi, quyền truy cập và sự phụ thuộc vào khóa hoặc nền tảng.

### Test khôi phục hệ thống

Khôi phục ứng dụng, máy chủ, cơ sở dữ liệu hoặc dịch vụ vào môi trường dự phòng. Kiểm tra thứ tự phụ thuộc, cấu hình, tích hợp, xác thực và khả năng phục vụ nghiệp vụ.

### Test failover

Chuyển dịch vụ sang thành phần, vùng hoặc địa điểm dự phòng. Xác minh quá trình chuyển, dữ liệu đồng bộ, định tuyến, cân bằng tải và điều kiện quay lại.

### Test failback

Kiểm tra khả năng chuyển dịch vụ từ môi trường dự phòng về môi trường chính sau khi điều kiện ổn định. Cần kiểm soát đồng bộ dữ liệu và tránh mất giao dịch phát sinh trong thời gian chạy dự phòng.

### Test liên lạc và thông báo

Xác minh cây liên lạc, danh sách đầu mối, kênh thay thế, mẫu thông báo và khả năng tiếp cận các nhóm. Có thể đo thời gian gửi, tỷ lệ xác nhận và số liên hệ không còn hợp lệ.

### Test địa điểm và phương án làm việc thay thế

Kiểm tra khả năng truy cập cơ sở thay thế, thiết bị, mạng, nguồn điện, chỗ ngồi, quyền vào tòa nhà và khả năng phục vụ số lượng nhân sự cần thiết.

### Test phương án thủ công

Kiểm tra biểu mẫu, quyền phê duyệt, đối soát, lưu hồ sơ và khả năng xử lý khối lượng tối thiểu khi hệ thống tự động không khả dụng.

### Test nhà cung cấp

Xác minh đầu mối, thời gian phản hồi, phương án dự phòng, khả năng cung cấp dịch vụ và việc phối hợp với kế hoạch của tổ chức.

### Test năng lực nhân sự

Kiểm tra khả năng thay thế người chủ chốt, phân quyền tạm thời, hướng dẫn công việc và duy trì nhiệm vụ khi nhân sự vắng mặt.

## 10. Lập kế hoạch exercise/test

Kế hoạch cần mô tả cách tổ chức hoạt động và cách bảo đảm kết quả có thể đánh giá.

### Thông tin chung

- Tên và mã hoạt động.
- Mục tiêu và lý do thực hiện.
- Chủ sở hữu và người phê duyệt.
- Phạm vi, hệ thống và đơn vị tham gia.
- Hình thức và phương pháp.
- Thời gian, địa điểm và thời lượng.
- Người điều phối, người đánh giá và người ghi nhận.

### Nội dung chuyên môn

- Kịch bản và dòng thời gian.
- Giả định và inject.
- Kế hoạch liên lạc.
- Tài liệu và công cụ cần sử dụng.
- Tiêu chí thành công.
- Bằng chứng cần thu thập.
- Điều kiện dừng và xử lý tình huống thật.
- Phương án quay lại trạng thái bình thường.

### Quản lý rủi ro hoạt động

Đánh giá nguy cơ từ chính việc exercise/test, chẳng hạn vô tình ngắt kết nối thật, gửi thông báo gây hoang mang, tạo dữ liệu thử lẫn vào dữ liệu sản xuất hoặc làm quá tải nhà cung cấp. Xác định người phê duyệt, giới hạn, cửa sổ thực hiện và cách dừng.

### Phê duyệt

Hoạt động có thể ảnh hưởng môi trường sản xuất, khách hàng hoặc nhà cung cấp cần được phê duyệt theo quy trình quản lý thay đổi và quản lý rủi ro. Không tự ý thực hiện test gây gián đoạn trên hệ thống thật chỉ vì mục tiêu kiểm tra.

## 11. Vai trò và trách nhiệm

Một hoạt động có thể có nhiều vai trò. Tổ chức cần phân định rõ ai quyết định, ai thực hiện và ai đánh giá.

| Vai trò | Trách nhiệm |
|---|---|
| Sponsor/ban lãnh đạo | Bảo trợ chương trình, cung cấp nguồn lực và xem xét kết quả trọng yếu |
| Business Continuity Manager | Quản lý chương trình, phương pháp và lịch exercise/test |
| Chủ sở hữu quy trình | Xác định mục tiêu nghiệp vụ, phạm vi và tiêu chí phục hồi |
| Chủ sở hữu hệ thống/DR lead | Thiết kế và thực hiện test công nghệ, phục hồi và failover |
| Incident/Crisis lead | Điều phối tình huống, quyết định và chuyển cấp |
| Exercise controller | Điều phối diễn biến, inject, thời gian và giới hạn |
| Facilitator | Hướng dẫn thảo luận, bảo đảm mục tiêu được xem xét |
| Evaluator/observer | Quan sát, thu thập bằng chứng và đánh giá theo tiêu chí |
| Scribe | Ghi quyết định, thời điểm, hành động và vấn đề |
| Người tham gia | Thực hiện vai trò, nêu quyết định và phản hồi |
| Nhà cung cấp/đối tác | Tham gia trong phạm vi đã thống nhất và cung cấp bằng chứng |
| Risk/Compliance/Internal Audit | Tư vấn hoặc đánh giá độc lập theo thẩm quyền |

### Tách vai trò điều phối và đánh giá

Controller tập trung điều phối hoạt động; evaluator quan sát kết quả. Nếu một người vừa đưa inject vừa tự đánh giá mọi phản ứng, cần có biện pháp bảo đảm tính khách quan và ghi nhận giới hạn.

### RACI minh họa

| Hoạt động | BC Manager | Chủ quy trình | CNTT/DR | Controller | Evaluator |
|---|---|---|---|---|---|
| Lập chương trình | A/R | C | C | I | C |
| Xác định mục tiêu | R | A/R | C | C | C |
| Thiết kế kịch bản | A | R | R | R | C |
| Phê duyệt kế hoạch | R | C | C | I | I |
| Điều phối thực hiện | A | R | R | R | I |
| Thu thập bằng chứng | C | R | R | C | A/R |
| Báo cáo và hành động | A/R | R | R | C | C |

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông tin. Ma trận thực tế cần điều chỉnh theo cơ cấu tổ chức.

## 12. Chuẩn bị trước khi thực hiện

### Xác nhận sẵn sàng

- Mục tiêu và phạm vi đã được phê duyệt.
- Người tham gia hiểu vai trò và thời gian.
- Tài liệu, danh sách liên hệ và công cụ đã sẵn sàng.
- Môi trường test được cô lập hoặc kiểm soát phù hợp.
- Dữ liệu test được bảo vệ và không gây nhầm với dữ liệu thật.
- Nhà cung cấp và đối tác đã xác nhận tham gia nếu cần.
- Người đánh giá biết tiêu chí và cách ghi bằng chứng.
- Có kênh liên lạc riêng cho điều phối và dừng hoạt động.

### Briefing

Trước khi bắt đầu, thông báo mục tiêu, phạm vi, quy tắc, vai trò, cách xử lý thông tin, điều kiện dừng và cách phân biệt exercise với sự cố thật. Không tiết lộ những inject cần giữ bí mật để đánh giá phản ứng, nhưng phải cung cấp đủ thông tin an toàn.

### Quy tắc an toàn

- Không thực hiện thao tác phá hủy dữ liệu thật nếu chưa có phê duyệt và phương án phục hồi.
- Không gửi cảnh báo công khai có thể bị hiểu là sự cố thật.
- Không dùng thông tin cá nhân hoặc dữ liệu nhạy cảm thật nếu dữ liệu giả lập đáp ứng mục tiêu.
- Không thay đổi cấu hình sản xuất ngoài phạm vi đã duyệt.
- Có người được quyền dừng hoạt động khi xuất hiện tác động ngoài dự kiến.
- Có kế hoạch khôi phục trạng thái trước test.

### Kiểm tra điểm xuất phát

Ghi nhận trạng thái ban đầu của hệ thống, bản sao lưu, quyền, cấu hình, dữ liệu và chỉ số cần so sánh. Nếu không có baseline, khó xác định thay đổi do test hay do hoạt động khác.

## 13. Điều phối và thực hiện exercise

### Khai mạc

Controller nhắc lại mục tiêu, phạm vi, vai trò, thời gian, quy tắc an toàn và cách liên lạc. Scribe bắt đầu ghi thời điểm và quyết định.

### Đưa tình huống

Controller cung cấp bối cảnh khởi đầu và các inject theo kế hoạch. Người tham gia xử lý theo vai trò, tham khảo kế hoạch và đưa ra quyết định.

### Quan sát hành vi

Evaluator ghi nhận:

- Ai nhận thông tin và khi nào.
- Ai kích hoạt hoặc đề xuất kích hoạt kế hoạch.
- Quyết định dựa trên dữ liệu nào.
- Thông tin nào còn thiếu.
- Có sử dụng đúng kênh và mẫu thông báo không.
- Có thực hiện đúng trình tự và quyền phê duyệt không.
- Có nhận diện phụ thuộc và tác động dây chuyền không.
- Có đạt thời gian hoặc mức dịch vụ mục tiêu không.

### Quản lý thời gian

Có thể dùng thời gian thực hoặc thời gian mô phỏng. Nếu rút ngắn thời gian, phải ghi rõ để tránh so sánh sai với RTO hoặc thời gian vận hành thực tế.

### Kết thúc

Controller kết thúc khi đạt mục tiêu, hết thời gian hoặc cần dừng vì lý do an toàn. Tổng kết nhanh các điểm quan sát được, ghi nhận dữ liệu còn thiếu và thống nhất bước tiếp theo.

### Xử lý sự cố thật trong lúc diễn tập

Nếu xuất hiện sự cố thật, controller hoặc người được chỉ định phải dừng exercise, thông báo rõ chuyển sang trạng thái vận hành thật và kích hoạt quy trình incident phù hợp. Không để người tham gia tiếp tục xử lý như tình huống giả định.

## 14. Thực hiện test kỹ thuật

Test kỹ thuật cần được thiết kế như một thay đổi có kiểm soát, đặc biệt khi liên quan hệ thống sản xuất.

### Trước test

- Xác định hệ thống, dữ liệu, vùng và người dùng bị ảnh hưởng.
- Xác định mục tiêu, điều kiện thành công và ngưỡng dừng.
- Kiểm tra bản sao lưu, phương án quay lui và người trực.
- Phê duyệt thay đổi và cửa sổ thực hiện.
- Thông báo cho nhóm vận hành và các bên liên quan.
- Chuẩn bị môi trường thay thế hoặc cô lập nếu phù hợp.

### Trong test

- Ghi thời điểm bắt đầu và từng mốc quan trọng.
- Theo dõi sức khỏe hệ thống, dữ liệu và dịch vụ phụ thuộc.
- Ghi lại lỗi, cảnh báo và thao tác cần can thiệp.
- Dừng nếu vượt ngưỡng ảnh hưởng hoặc xuất hiện rủi ro ngoài phạm vi.

### Sau test

- Xác minh chức năng và dữ liệu.
- Kiểm tra quyền, log, kết nối và cấu hình.
- Khôi phục trạng thái hoặc hoàn tất failback.
- Xác nhận dịch vụ ổn định.
- Ghi thời gian thực tế và các sai lệch.
- Lưu bằng chứng và phê duyệt kết thúc thay đổi.

### Test khôi phục sao lưu

Một quy trình test có thể gồm:

1. Chọn tập dữ liệu và điểm khôi phục theo mục tiêu.
2. Xác minh bản sao lưu, khóa mã hóa và quyền truy cập.
3. Khôi phục vào môi trường được kiểm soát.
4. Đo thời gian từ khi bắt đầu đến khi dữ liệu sẵn sàng.
5. Kiểm tra tính toàn vẹn, quan hệ và khả năng sử dụng.
6. Kiểm thử ứng dụng hoặc quy trình nghiệp vụ sử dụng dữ liệu.
7. Ghi nhận dữ liệu thiếu, lỗi và công việc thủ công.
8. Xóa hoặc bảo vệ môi trường test theo quy định.
9. Đánh giá kết quả so với RTO/RPO và yêu cầu nghiệp vụ.

### Test failover/failback

Test cần xác định điểm kích hoạt, hệ thống đích, cách đồng bộ, định tuyến, xác thực, giám sát và điều kiện quay lại. Cần kiểm tra dữ liệu phát sinh trong thời gian dự phòng để bảo đảm không mất hoặc ghi đè giao dịch.

## 15. Đánh giá RTO, RPO và các mục tiêu phục hồi

Exercise/test cần kiểm tra mục tiêu phục hồi có khả thi với năng lực thực tế.

### Recovery Time Objective (RTO)

RTO là khoảng thời gian mục tiêu để khôi phục một hoạt động hoặc hệ thống sau gián đoạn. Khi test, cần xác định mốc bắt đầu đo, mốc kết thúc và chức năng nào được coi là đã phục hồi.

Không nên chỉ đo thời điểm máy chủ bật lên. Dịch vụ chỉ thực sự phục hồi khi chức năng cần thiết hoạt động, dữ liệu sẵn sàng và người dùng hoặc quy trình nghiệp vụ có thể tiếp tục.

### Recovery Point Objective (RPO)

RPO xác định mức mất dữ liệu tối đa mà tổ chức đặt mục tiêu chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu. Test cần đo điểm dữ liệu mới nhất có thể khôi phục và đối chiếu với yêu cầu.

### Maximum Tolerable Period of Disruption (MTPD)

MTPD là khoảng thời gian gián đoạn tối đa mà tổ chức có thể chịu trước khi tác động trở nên không thể chấp nhận. RTO cần được thiết kế để phục hồi trước khi vượt ngưỡng này, có tính đến thời gian kích hoạt và các bước nghiệp vụ.

### Minimum Business Continuity Objective (MBCO)

MBCO mô tả mức hoạt động tối thiểu cần duy trì trong giai đoạn gián đoạn. Test phương án thủ công hoặc dịch vụ suy giảm cần xác minh mức xử lý thực tế so với MBCO.

### Bảng đánh giá minh họa

| Chỉ tiêu | Mục tiêu | Kết quả test | Đánh giá |
|---|---:|---:|---|
| RTO dịch vụ | 4 giờ | 5 giờ 20 phút | Không đạt |
| RPO dữ liệu | 30 phút | 12 phút | Đạt |
| MBCO giao dịch | 60% công suất | 45% công suất | Không đạt |
| Thời gian thông báo nhóm ứng phó | 20 phút | 14 phút | Đạt |

Các giá trị trên chỉ là ví dụ. Tổ chức cần lấy mục tiêu từ BIA và phê duyệt nội bộ.

### Phân tích nguyên nhân sai lệch

Nếu RTO không đạt, cần xác định thời gian mất ở bước nào: phê duyệt, phát hiện, liên lạc, cấp quyền, khôi phục, kiểm tra dữ liệu hay xác nhận nghiệp vụ. Nếu RPO không đạt, cần xem tần suất sao lưu, replication, điểm khôi phục, lỗi đồng bộ và quy trình xác minh.

## 16. Đánh giá kết quả và thu thập bằng chứng

Đánh giá cần dựa trên tiêu chí đã xác định, quan sát thực tế và bằng chứng có thể truy vết.

### Phương pháp đánh giá

- Đối chiếu hành động với kế hoạch.
- So sánh thời gian thực tế với mục tiêu.
- Kiểm tra quyết định và quyền phê duyệt.
- Phân tích chất lượng thông tin được sử dụng.
- Đánh giá mức phối hợp và bàn giao.
- Xác minh dữ liệu, cấu hình và trạng thái dịch vụ.
- Ghi nhận điểm mạnh, khoảng trống và giả định chưa được kiểm chứng.

### Nguồn bằng chứng

- Nhật ký hệ thống và ứng dụng.
- Ticket, email và thông báo.
- Biên bản họp và quyết định.
- Ảnh chụp trạng thái hoặc cấu hình phù hợp.
- Kết quả kiểm thử và báo cáo khôi phục.
- Thời điểm gửi/nhận thông tin.
- Kết quả xác nhận của người dùng hoặc chủ quy trình.
- Xác nhận của nhà cung cấp.
- Bản ghi điều phối và quan sát của evaluator.

### Chất lượng bằng chứng

Bằng chứng cần xác định nguồn, thời điểm, người thu thập và phạm vi. Cần bảo vệ dữ liệu nhạy cảm, tránh ghi mật khẩu hoặc token vào báo cáo và tuân thủ chính sách lưu giữ.

### Giới hạn kết luận

Nếu một phần hoạt động chỉ được thảo luận trên bàn, báo cáo không nên kết luận rằng công nghệ đã được khôi phục thành công. Nếu test chỉ kiểm tra một tập dữ liệu, không nên suy ra mọi loại dữ liệu đều có thể khôi phục. Phải ghi rõ phạm vi và giới hạn.

## 17. Báo cáo sau exercise/test

Báo cáo là đầu ra chính thức giúp lãnh đạo hiểu năng lực, rủi ro và hành động cần thực hiện.

### Nội dung báo cáo

1. Thông tin chung: mã, ngày, phạm vi, chủ sở hữu.
2. Mục tiêu và tiêu chí thành công.
3. Phương pháp, kịch bản và giả định.
4. Người tham gia và vai trò.
5. Tóm tắt diễn biến.
6. Kết quả theo từng mục tiêu.
7. Thời gian và số liệu đo được.
8. Bằng chứng và giới hạn.
9. Điểm mạnh và thực hành tốt.
10. Phát hiện, nguyên nhân và mức độ ảnh hưởng.
11. Rủi ro còn lại.
12. Hành động khắc phục, chủ sở hữu và thời hạn.
13. Nhu cầu cập nhật kế hoạch hoặc chiến lược.
14. Quyết định và phê duyệt.

### Hotwash

Hotwash là buổi trao đổi ngắn ngay sau hoạt động để người tham gia chia sẻ điều gì diễn ra tốt, điều gì khó khăn và thông tin nào còn thiếu. Cần ghi nhận ý kiến trước khi người tham gia quên chi tiết.

### After Action Review (AAR)

AAR phân tích sâu hơn mục tiêu, kết quả, nguyên nhân và bài học. Câu hỏi hữu ích:

- Điều gì được kỳ vọng xảy ra?
- Thực tế đã xảy ra điều gì?
- Vì sao có chênh lệch?
- Điều gì hoạt động tốt?
- Cần thay đổi gì, ai chịu trách nhiệm và khi nào?
- Làm thế nào xác minh thay đổi có hiệu lực?

### Phân loại phát hiện

| Mức | Ý nghĩa | Xử lý |
|---|---|---|
| Nghiêm trọng | Có thể làm mất khả năng duy trì hoặc phục hồi hoạt động trọng yếu | Chuyển cấp ngay, có hành động ưu tiên và phê duyệt rủi ro nếu chưa thể khắc phục |
| Cao | Làm giảm đáng kể khả năng đạt mục tiêu hoặc tạo phụ thuộc chưa kiểm soát | Lập kế hoạch khắc phục với thời hạn ưu tiên |
| Trung bình | Gây chậm trễ hoặc thiếu nhất quán nhưng có phương án thay thế | Khắc phục theo kế hoạch và theo dõi |
| Thấp | Cải thiện tài liệu, phối hợp hoặc hiệu quả | Đưa vào kế hoạch cải tiến |

Tổ chức cần dùng taxonomy và ngưỡng đã phê duyệt. Không nên chỉ dựa vào cảm nhận của người điều phối.

## 18. Quản lý hành động khắc phục và retest

Một phát hiện cần được chuyển thành hành động có thể quản lý.

### Trường dữ liệu hành động

- Mã phát hiện và mã exercise/test.
- Mô tả khoảng trống.
- Nguyên nhân gốc hoặc giả thuyết nguyên nhân.
- Tác động và mức ưu tiên.
- Hành động khắc phục hoặc kiểm soát bù đắp.
- Người chịu trách nhiệm.
- Đơn vị phối hợp.
- Thời hạn và mốc trung gian.
- Bằng chứng hoàn thành.
- Người xác minh.
- Kết quả retest.
- Rủi ro còn lại và quyết định chấp nhận.

### Nguyên nhân gốc

Không dừng ở mô tả “nhân viên chưa biết quy trình”. Cần tìm nguyên nhân: đào tạo không phù hợp, tài liệu khó tìm, quyền không được cấp, đầu mối không cập nhật, quy trình phê duyệt phức tạp hay nguồn lực không đủ.

### Retest

Retest xác minh hành động đã giải quyết vấn đề. Nếu phát hiện liên quan phục hồi dữ liệu, cần thực hiện test khôi phục lại. Nếu liên quan cây liên lạc, cần kiểm tra lại khả năng tiếp cận. Nếu liên quan quyền quyết định, có thể tổ chức tabletop ngắn để xác minh quy trình mới.

### Đóng hành động

Chỉ đóng khi có bằng chứng đạt tiêu chí và người có trách nhiệm xác nhận. Nếu hành động không thể hoàn thành đúng hạn, cần đánh giá rủi ro, biện pháp tạm thời, chủ sở hữu và cấp phê duyệt.

## 19. Kiểm tra năng lực con người và tổ chức

Con người là một phần trọng yếu của liên tục kinh doanh. Kế hoạch có thể phụ thuộc vào một số cá nhân hoặc nhóm có kiến thức đặc thù.

### Cây liên lạc

Test khả năng liên lạc với nhóm ứng phó, lãnh đạo, nhân sự trực và các đầu mối bên ngoài. Đo thời gian phản hồi, tỷ lệ liên lạc thành công và chất lượng thông tin.

### Vai trò thay thế

Kiểm tra khi người chủ chốt vắng mặt, người thay thế có biết nhiệm vụ, có quyền và có tài liệu cần thiết không.

### Nhận thức và đào tạo

Exercise giúp xác định nhân viên có biết cách báo cáo gián đoạn, truy cập kênh dự phòng và tuân thủ hướng dẫn không.

### Năng lực ra quyết định

Đánh giá liệu người có thẩm quyền nhận đủ thông tin, hiểu tác động, cân nhắc rủi ro và đưa ra quyết định trong thời gian yêu cầu hay không.

### Khả năng duy trì làm việc

Kiểm tra thiết bị, mạng, xác thực, công cụ cộng tác, hỗ trợ nhân sự và khả năng làm việc từ xa hoặc tại địa điểm thay thế.

## 20. Kiểm tra nhà cung cấp và phụ thuộc bên ngoài

Hoạt động trọng yếu thường phụ thuộc vào cloud provider, viễn thông, thanh toán, logistics, nhân sự thuê ngoài hoặc dịch vụ chuyên môn.

### Mục tiêu kiểm tra

- Đầu mối khẩn cấp có hoạt động không?
- Nhà cung cấp có hiểu nghĩa vụ liên tục và mức dịch vụ không?
- Thời gian phản hồi có phù hợp hợp đồng và nhu cầu không?
- Có phương án dự phòng khi dịch vụ của họ gián đoạn không?
- Dữ liệu có thể truy xuất hoặc di chuyển không?
- Nhà cung cấp phụ có tham gia phương án phục hồi không?
- Thông tin về sự cố và trạng thái dịch vụ có được cập nhật kịp thời không?

### Cách tổ chức

Có thể yêu cầu nhà cung cấp tham gia tabletop, cung cấp kết quả test độc lập, chứng minh khôi phục, hoặc thực hiện bài kiểm tra phối hợp. Cần kiểm tra phạm vi và tính cập nhật của bằng chứng do nhà cung cấp cung cấp.

### Hạn chế phụ thuộc

Nếu test cho thấy tổ chức không thể duy trì hoạt động khi một nhà cung cấp duy nhất ngừng dịch vụ, cần xem xét phương án thay thế, dữ liệu dự phòng, điều khoản hợp đồng hoặc giảm mức phụ thuộc.

## 21. Kết hợp continuity exercise với cyber incident exercise

Sự cố an toàn thông tin có thể làm gián đoạn hoạt động, khiến tổ chức phải đồng thời điều tra, cô lập hệ thống, bảo vệ dữ liệu và duy trì dịch vụ.

### Những năng lực cần kiểm tra

- Phân loại sự kiện và xác định phạm vi ảnh hưởng.
- Chuyển cấp giữa SOC, incident response, IT, nghiệp vụ và lãnh đạo.
- Quyết định cô lập hệ thống có ảnh hưởng đến hoạt động không.
- Kích hoạt BCP/DRP khi thời gian gián đoạn vượt ngưỡng.
- Sử dụng dữ liệu hoặc hệ thống dự phòng đã được xác minh.
- Truyền thông với khách hàng, nhân viên, đối tác và cơ quan liên quan theo yêu cầu.
- Bảo toàn bằng chứng trong khi phục hồi.
- Xác minh hệ thống sạch và đủ tin cậy trước khi đưa lại vào vận hành.

### Ví dụ tình huống

Một hệ thống xử lý đơn hàng bị nghi ngờ xâm nhập. Nhóm an toàn thông tin đề xuất cô lập một thành phần để điều tra, trong khi nhóm nghiệp vụ cần duy trì xử lý đơn hàng. Exercise cần kiểm tra cách cân bằng giữa cô lập rủi ro và duy trì dịch vụ, ai có thẩm quyền quyết định, dữ liệu nào có thể dùng và khi nào kích hoạt phương án thủ công.

### Phân biệt phục hồi với đưa hệ thống trở lại

Khôi phục kỹ thuật không đồng nghĩa hệ thống đã đủ an toàn để phục vụ nghiệp vụ. Cần có tiêu chí xác minh tính toàn vẹn, loại bỏ nguyên nhân xâm nhập, kiểm tra dữ liệu và phê duyệt trước khi tái kết nối.

## 22. Lịch chương trình và quản lý thay đổi

Chương trình cần được cập nhật khi tổ chức thay đổi.

### Sự kiện kích hoạt hoạt động mới

- Thay đổi hệ thống trọng yếu hoặc kiến trúc.
- Chuyển nhà cung cấp hoặc thay đổi nhà cung cấp phụ.
- Thay đổi địa điểm, cơ sở hoặc mô hình làm việc.
- Thay đổi nhân sự chủ chốt hoặc cơ cấu chỉ huy.
- Thay đổi quy trình, sản phẩm hoặc dịch vụ.
- BIA hoặc đánh giá rủi ro được cập nhật.
- Xảy ra sự cố thực tế hoặc test trước không đạt.
- Thay đổi yêu cầu pháp lý, hợp đồng hoặc tiêu chuẩn.

### Lập lịch

Lịch cần cân bằng hoạt động theo năm hoặc chu kỳ, tránh dồn nhiều bài test vào cùng thời điểm. Cần phối hợp với lịch phát hành, bảo trì, mùa cao điểm và khả năng tham gia của nhà cung cấp.

### Theo dõi bao phủ

Có thể lập ma trận bao phủ theo quy trình trọng yếu, kịch bản, địa điểm, hệ thống, nhà cung cấp và hình thức exercise/test. Ma trận giúp phát hiện năng lực chưa từng được kiểm tra.

### Quản lý thay đổi kế hoạch

Khi BCP hoặc DRP thay đổi đáng kể, cần xác định phần nào phải test lại. Không nhất thiết lặp lại toàn bộ exercise, nhưng phải xác minh các giả định và kiểm soát bị ảnh hưởng.

## 23. Chỉ số đo lường hiệu quả chương trình

Chỉ số nên phản ánh cả mức độ bao phủ, chất lượng thực hiện và kết quả cải thiện.

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ hoạt động trọng yếu có exercise/test trong chu kỳ | Đo mức độ bao phủ |
| Tỷ lệ exercise/test hoàn thành theo kế hoạch | Đo khả năng thực thi chương trình |
| Tỷ lệ mục tiêu đạt | Đo kết quả so với tiêu chí |
| RTO thực tế so với mục tiêu | Đo khả năng phục hồi thời gian |
| RPO thực tế so với mục tiêu | Đo khả năng phục hồi dữ liệu |
| Tỷ lệ liên lạc thành công | Đo hiệu quả cây liên lạc |
| Số phát hiện theo mức độ | Nhận diện khoảng trống năng lực |
| Tỷ lệ hành động khắc phục đúng hạn | Đo tiến độ cải thiện |
| Tỷ lệ hành động được retest và xác minh | Đo hiệu lực khắc phục |
| Số phát hiện lặp lại | Tín hiệu nguyên nhân gốc chưa được xử lý |
| Tỷ lệ nhà cung cấp trọng yếu tham gia hoặc cung cấp bằng chứng phù hợp | Đo mức độ bao phủ phụ thuộc bên ngoài |
| Số kế hoạch được cập nhật sau exercise/test | Đo việc chuyển kết quả thành cải tiến |

### Diễn giải chỉ số

Tỷ lệ mục tiêu đạt cao không tự động chứng minh năng lực tốt nếu mục tiêu quá dễ hoặc phạm vi quá hẹp. Số phát hiện tăng có thể phản ánh chương trình kiểm tra sâu hơn. Cần phân tích xu hướng, phạm vi và mức độ thay đổi thay vì chỉ xem một con số.

## 24. Ví dụ thực hành: tabletop khi nền tảng cloud ngừng hoạt động

Một tổ chức sử dụng nền tảng cloud để vận hành cổng khách hàng, xử lý đơn hàng và đồng bộ dữ liệu với nhà cung cấp thanh toán. BIA xác định cổng khách hàng và xử lý đơn hàng là hoạt động ưu tiên. Tổ chức có phương án chuyển sang giao diện dự phòng và xử lý thủ công giới hạn.

### Mục tiêu

- Xác minh ai có quyền kích hoạt BCP.
- Kiểm tra khả năng liên lạc với cloud provider và nhà cung cấp thanh toán.
- Đánh giá khả năng duy trì mức giao dịch tối thiểu.
- Xác định dữ liệu nào cần đối soát sau khi dịch vụ phục hồi.
- Kiểm tra truyền thông nội bộ và khách hàng.

### Kịch bản

Điều phối viên thông báo nền tảng cloud chính không khả dụng. Sau đó, đưa thêm inject: nhà cung cấp chưa xác định thời gian khôi phục; kênh thanh toán phụ hoạt động nhưng giới hạn công suất; nhóm chăm sóc khách hàng nhận nhiều yêu cầu; dữ liệu giao dịch ở hệ thống dự phòng chậm đồng bộ.

### Người tham gia

Lãnh đạo trực, chủ sở hữu nghiệp vụ, CNTT, an toàn thông tin, chăm sóc khách hàng, truyền thông, pháp chế, tài chính và đầu mối nhà cung cấp.

### Tiêu chí

- Quyết định kích hoạt được đưa ra trong thời gian mục tiêu.
- Đầu mối trọng yếu nhận thông tin và xác nhận.
- Phương án duy trì giao dịch tối thiểu được xác định.
- Rủi ro dữ liệu trùng hoặc thiếu được nhận diện.
- Thông điệp khách hàng được thống nhất và phê duyệt.

### Phát hiện có thể xuất hiện

- Không rõ ai quyết định chuyển sang phương án thủ công.
- Danh sách liên hệ nhà cung cấp đã lỗi thời.
- Chưa có quy trình đối soát giao dịch sau đồng bộ.
- Nhân sự chăm sóc khách hàng không có hướng dẫn khi hệ thống CRM không truy cập được.

### Hành động

Gán owner và thời hạn cho từng vấn đề; cập nhật BCP, danh sách liên hệ, quy trình đối soát và hướng dẫn chăm sóc khách hàng; tổ chức test lại một số năng lực đã được cải thiện.

## 25. Ví dụ thực hành: test khôi phục dữ liệu và dịch vụ

Một hệ thống quản lý hồ sơ có RTO mục tiêu 4 giờ và RPO mục tiêu 30 phút. Tổ chức muốn xác minh bản sao lưu có thể khôi phục vào môi trường dự phòng.

### Chuẩn bị

Chủ hệ thống chọn dữ liệu đại diện, xác định thời điểm khôi phục, phê duyệt cửa sổ test và chuẩn bị môi trường cô lập. Nhóm vận hành xác nhận khóa mã hóa, quyền truy cập, dung lượng và các phụ thuộc.

### Thực hiện

Nhóm bắt đầu khôi phục, ghi lại thời điểm, lỗi và thao tác can thiệp. Sau khi dữ liệu sẵn sàng, nhóm kiểm tra tính toàn vẹn, số lượng bản ghi, quan hệ dữ liệu và khả năng ứng dụng đọc được.

### Kết quả minh họa

- Thời gian khôi phục dữ liệu: 2 giờ 40 phút.
- Thời gian xác minh và đưa ứng dụng vào trạng thái dùng được: 1 giờ 50 phút.
- Tổng thời gian đến khi nghiệp vụ có thể sử dụng: 4 giờ 30 phút.
- Điểm dữ liệu mới nhất khôi phục được: cách thời điểm gián đoạn 18 phút.

RPO đạt nhưng RTO không đạt vì thời gian xác minh và cấu hình ứng dụng dài hơn dự kiến. Báo cáo cần ghi rõ mốc đo; không chỉ kết luận “backup thành công”.

### Hành động khắc phục

Chuẩn hóa script cấu hình, tự động hóa kiểm tra dữ liệu, bổ sung hướng dẫn xác minh và tổ chức retest. Nếu RTO vẫn không đạt, cần đánh giá lại chiến lược hoặc trình phê duyệt thay đổi mục tiêu dựa trên BIA.

## 26. Những sai lầm thường gặp

**Chỉ tổ chức tabletop mà không test công nghệ.** Thảo luận không chứng minh dữ liệu hoặc hệ thống có thể phục hồi.

**Chỉ test sao lưu mà không kiểm tra dữ liệu sử dụng được.** Bản sao có thể tồn tại nhưng thiếu khóa, sai schema hoặc không thể tích hợp.

**Không có mục tiêu đo được.** Kết quả khó đánh giá và không thể so sánh giữa các chu kỳ.

**Chọn kịch bản quá dễ.** Tình huống không kiểm tra được giả định và phụ thuộc quan trọng.

**Không có người đánh giá độc lập.** Người thực hiện có thể bỏ sót vấn đề hoặc đánh giá quá tích cực.

**Không chuẩn bị điều kiện an toàn.** Test có thể gây gián đoạn thật hoặc ảnh hưởng dữ liệu.

**Không phân biệt thời gian mô phỏng và thời gian thực.** Kết quả RTO/RPO có thể bị diễn giải sai.

**Không kiểm tra nhà cung cấp.** Tổ chức có thể giả định nhà cung cấp sẽ hỗ trợ nhưng chưa xác minh đầu mối hoặc năng lực.

**Không ghi nhận giới hạn.** Kết quả của một phần test bị khái quát thành năng lực toàn hệ thống.

**Không chuyển phát hiện thành hành động.** Cùng một điểm yếu có thể xuất hiện trong nhiều chu kỳ.

**Đóng hành động chỉ dựa trên cam kết.** Cần bằng chứng và retest khi phù hợp.

**Không cập nhật kế hoạch.** BCP/DRP tiếp tục chứa thông tin hoặc giả định đã lỗi thời.

## 27. Checklist tổ chức exercise/test

### Trước khi thực hiện

1. Mục tiêu có liên kết với BIA, đánh giá rủi ro hoặc thay đổi quan trọng không?
2. Phạm vi và giới hạn đã rõ chưa?
3. Phương pháp có phù hợp với năng lực cần xác minh không?
4. Kịch bản, giả định và inject đã được thiết kế chưa?
5. Tiêu chí thành công và mốc đo đã được xác định trước chưa?
6. Vai trò controller, evaluator, scribe và người tham gia đã rõ chưa?
7. Nhà cung cấp và đối tác cần thiết đã xác nhận chưa?
8. Môi trường, dữ liệu và công cụ test đã sẵn sàng chưa?
9. Rủi ro của chính hoạt động đã được đánh giá và phê duyệt chưa?
10. Có điều kiện dừng, phương án quay lui và kênh liên lạc không?

### Trong khi thực hiện

11. Các mốc thời gian và quyết định có được ghi lại không?
12. Người tham gia có thực hiện đúng vai trò và quyền hạn không?
13. Bằng chứng có được thu thập theo tiêu chí không?
14. Có theo dõi tác động ngoài dự kiến và điều kiện dừng không?
15. Có phân biệt rõ tình huống giả định với sự cố thật không?

### Sau khi thực hiện

16. Kết quả đã được đối chiếu với từng mục tiêu chưa?
17. RTO, RPO, MBCO và các ngưỡng liên quan đã được đánh giá chưa?
18. Phát hiện đã có nguyên nhân, mức độ và chủ sở hữu chưa?
19. Hành động có thời hạn và bằng chứng hoàn thành không?
20. Có retest hoặc xác minh độc lập khi cần không?
21. BCP, DRP, BIA, hợp đồng hoặc hồ sơ rủi ro cần cập nhật đã được xác định chưa?
22. Báo cáo đã được xem xét bởi người có thẩm quyền chưa?

## Tự kiểm tra

**Tình huống:** Một doanh nghiệp tổ chức test khôi phục hệ thống bán hàng. Nhóm CNTT khởi động được máy chủ dự phòng trong 90 phút, thấp hơn RTO 3 giờ. Tuy nhiên, nhóm bán hàng không thể đăng nhập vì tài khoản xác thực chỉ được cấu hình ở môi trường chính; một số giao dịch gần nhất bị thiếu do bản sao dữ liệu đồng bộ chậm. Báo cáo ban đầu ghi “test đạt vì máy chủ đã khởi động”.

Hãy xác định:

- Kết luận ban đầu có phản ánh đúng năng lực phục hồi nghiệp vụ không?
- Những tiêu chí nào cần được kiểm tra bổ sung?
- Phát hiện nào liên quan đến phụ thuộc hệ thống và dữ liệu?
- Cần phân biệt RTO kỹ thuật với thời điểm nghiệp vụ thực sự tiếp tục như thế nào?
- Hành động khắc phục và retest cần gồm những gì?

**Gợi ý trả lời:** Máy chủ khởi động không đồng nghĩa dịch vụ bán hàng đã phục hồi. Cần xác minh xác thực, kết nối, dữ liệu, chức năng nghiệp vụ và khả năng người dùng thực hiện giao dịch. RTO phải đo đến thời điểm hoạt động được khôi phục theo định nghĩa trong BIA, không chỉ đến lúc máy chủ bật. Thiếu giao dịch cần được đánh giá so với RPO; cần kiểm tra độ trễ đồng bộ, điểm khôi phục và quy trình đối soát. Hành động có thể gồm cấu hình xác thực dự phòng, kiểm tra phụ thuộc, đồng bộ dữ liệu, hướng dẫn chuyển đổi và kiểm thử người dùng đầu cuối. Retest phải chứng minh người dùng đăng nhập được, dữ liệu đáp ứng RPO, giao dịch hoạt động và tổng thời gian phục hồi đáp ứng mục tiêu.

## Tài liệu tham khảo định hướng

- ISO 22301 — Security and resilience — Business continuity management systems — Requirements.
- ISO 22398 — Societal security — Guidelines for exercises.
- NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems.

Khi áp dụng, cần kiểm tra phiên bản tiêu chuẩn, yêu cầu pháp lý, hợp đồng và quy định nội bộ đang có hiệu lực.

## Kết luận

Exercise và test giúp tổ chức xác minh khả năng duy trì và khôi phục hoạt động bằng cách thực hành con người, quy trình, công nghệ và phụ thuộc bên ngoài trong điều kiện có kiểm soát. Chương trình cần dựa trên BIA và đánh giá rủi ro, đặt mục tiêu đo được, lựa chọn phương pháp phù hợp, xác định vai trò và tiêu chí an toàn, đồng thời thu thập bằng chứng trong quá trình thực hiện. Kết quả cần được phân tích theo năng lực thực tế, bao gồm RTO, RPO, MBCO và khả năng phối hợp; phát hiện phải chuyển thành hành động có chủ sở hữu, thời hạn và bước xác minh. Khi bài test làm lộ khoảng trống, đó là cơ hội để cải thiện kế hoạch và kiểm soát trước khi gián đoạn thật xảy ra. Giá trị của chương trình nằm ở năng lực được chứng minh và cải thiện qua từng chu kỳ, không nằm ở số buổi diễn tập đã tổ chức.
