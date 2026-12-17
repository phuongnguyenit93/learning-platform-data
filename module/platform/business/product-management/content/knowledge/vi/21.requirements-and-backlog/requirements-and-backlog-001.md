# Chuyển vấn đề và bằng chứng thành product brief hoặc PRD

> **Trọng tâm bài học:** Chuyển bằng chứng về công việc của người dùng thành product brief để chọn hướng đầu tư, rồi thành PRD có hành vi và điều kiện nghiệm thu rõ ràng. **Nguyên tắc cốt lõi:** Mọi yêu cầu phải truy vết được về vấn đề và giả thuyết giá trị; xây đúng yêu cầu chưa đủ để kết luận sản phẩm đã tạo ra kết quả mong muốn.

## Mục tiêu học tập

- Phân biệt dữ kiện, diễn giải, giả thuyết, quyết định và yêu cầu sản phẩm.
- Tổng hợp bằng chứng thành một phát biểu vấn đề có ranh giới.
- Chọn product brief hoặc PRD theo quyết định cần hỗ trợ.
- Viết yêu cầu truy vết được về vấn đề và có điều kiện nghiệm thu quan sát được.
- Xác định phạm vi, thước đo, rủi ro và điều kiện xem lại quyết định.

Một nhóm có thể nhận cùng lúc yêu cầu “thêm thông báo”, phản ánh “thường xuyên bỏ sót lịch” và mục tiêu “giảm tải cho bộ phận vận hành”. Ba câu này không ở cùng một tầng: câu đầu là giải pháp được đề xuất, câu thứ hai là biểu hiện của vấn đề, câu cuối là kết quả tổ chức mong muốn. Nếu đưa thẳng cả ba vào backlog, nhóm dễ xây đúng lời yêu cầu nhưng không giải quyết đúng nhu cầu.

Product brief và PRD giúp nối các tầng đó thành một lập luận có thể kiểm tra: **ai gặp vấn đề gì, bằng chứng nào đáng tin, kết quả nào cần thay đổi, phạm vi nào đáng đầu tư và sản phẩm phải đáp ứng điều gì**. Trong quản lý sản phẩm, tài liệu này hỗ trợ xác định vấn đề, kiểm chứng giả thuyết, ưu tiên giá trị, thống nhất phạm vi ra mắt và học từ số liệu sau triển khai. Nó không thay thế nghiên cứu hay quyết định sản phẩm.

## 1. Product brief và PRD phục vụ những quyết định khác nhau

Không có một mẫu tài liệu duy nhất áp dụng cho mọi tổ chức. Trong bài này, hai thuật ngữ được dùng theo chức năng sau:

| Tài liệu | Câu hỏi chính | Nội dung trọng tâm | Chưa cần cố định |
|---|---|---|---|
| Product brief | Có nên đầu tư vào cơ hội này, và nên khám phá hướng nào? | Bối cảnh, người dùng, vấn đề, bằng chứng, giá trị kỳ vọng, giả thuyết, hướng giải quyết, giới hạn | Chi tiết mọi màn hình, mọi trạng thái, cách triển khai |
| PRD, tài liệu yêu cầu sản phẩm | Với hướng đã chọn, nhóm cần xây hành vi và giới hạn nào để tạo ra kết quả mong muốn? | Mục tiêu, hành trình, phạm vi, yêu cầu, tình huống biên, tiêu chí nghiệm thu, đo lường, phụ thuộc | Mọi quyết định kỹ thuật nội bộ hoặc mọi chi tiết thị giác |

Brief thường ngắn hơn PRD, nhưng độ dài không phải tiêu chí phân biệt tốt nhất. Một thay đổi nhỏ có thể chỉ cần một tài liệu ngắn bao gồm cả hai chức năng. Một thay đổi ảnh hưởng nhiều vai trò, trạng thái hoặc hệ thống tích hợp thường cần PRD rõ hơn. Tránh viết dài chỉ để trông có vẻ hoàn chỉnh.

Có thể bắt đầu từ brief khi nhóm còn tranh luận về vấn đề, phân khúc hoặc lợi ích. Chuyển sang PRD khi đã có hướng giải pháp đủ đáng tin và cần phối hợp xây dựng. Nếu chưa biết giải pháp có giá trị hay không, PRD có thể ghi một phạm vi thử nghiệm nhỏ; không nên biến điều chưa biết thành một cam kết phát triển lớn.

PRD cũng không phải:

- Bản sao nguyên văn mọi yêu cầu của bên liên quan.
- Danh sách tính năng không có mục tiêu hay giới hạn.
- Thiết kế kỹ thuật quyết định sẵn cơ sở dữ liệu, hàng đợi hoặc framework khi những lựa chọn đó chưa phải ràng buộc thật.
- Hợp đồng bất biến khiến nhóm không được điều chỉnh sau khi học được điều mới.

## 2. Giữ riêng năm tầng thông tin

Một tài liệu tốt cho phép người đọc biết chỗ nào đã quan sát được và chỗ nào nhóm mới đang tin là đúng.

| Tầng | Ví dụ | Cách xử lý trong tài liệu |
|---|---|---|
| Dữ kiện | Trong 120 lần thay đổi lịch đủ điều kiện, 26 lần không có xác nhận được ghi nhận trước hạn | Ghi nguồn, thời gian, cách đếm và giới hạn |
| Diễn giải | Điều phối viên thiếu khả năng biết ai chưa xác nhận | Nêu đây là cách giải thích, đối chiếu với nguồn khác |
| Giả thuyết | Nếu giáo viên xác nhận ngay trong lịch, điều phối viên sẽ bớt phải nhắn hỏi | Ghi cách kiểm chứng và tín hiệu bác bỏ |
| Quyết định | Thử trạng thái xác nhận trong ứng dụng trước, chưa tích hợp kênh nhắn tin bên ngoài | Ghi lý do chọn, phương án chưa chọn và điều kiện xem lại |
| Yêu cầu | Khi giáo viên xác nhận phiên bản lịch hiện tại, điều phối viên thấy người và thời điểm xác nhận | Viết hành vi rõ ràng, có điều kiện nghiệm thu |

Hai lỗi suy luận thường gặp:

**Biến lời đề nghị thành bằng chứng về giải pháp.** Một người nói “tôi cần SMS” là bằng chứng rằng họ đề nghị SMS, không tự chứng minh SMS là cách tốt nhất. Hãy hỏi tình huống nào khiến họ cần nó, họ đang làm gì thay thế và hệ quả khi không có nó.

**Biến tương quan thành nguyên nhân.** Các lớp bị đổi lịch có thể bắt đầu muộn nhiều hơn, nhưng chưa đủ để kết luận “không có tính năng xác nhận gây trễ lớp”. Còn có thể có thay đổi giáo viên, điều kiện đi lại hoặc thời gian báo trước quá ngắn. Tài liệu cần giữ khoảng cách giữa quan sát và kết luận.

## 3. Chuẩn bị đầu vào: sổ bằng chứng và bản đồ điều chưa biết

Trước khi viết văn bản liền mạch, lập một bảng bằng chứng nhỏ. Mục đích không phải thu gom càng nhiều nguồn càng tốt, mà là biết mỗi nguồn giúp trả lời câu hỏi nào.

Một bản ghi hữu ích gồm:

- Mã tham chiếu để truy vết, chẳng hạn E1 hoặc E2.
- Nguồn và thời điểm thu thập.
- Người dùng hoặc đơn vị được quan sát, cùng tiêu chí chọn mẫu.
- Phát hiện, mẫu số nếu có và định nghĩa phép đo.
- Giới hạn: thiên lệch tuyển mẫu, thiếu sự kiện, chỉ bao phủ khách hàng hiện hữu, hoặc dữ liệu tự khai.
- Hàm ý cho quyết định, tách khỏi dữ kiện gốc.

Không nên cộng số người phỏng vấn vào số bản ghi sử dụng để tạo ra một “tổng mẫu”. Đó là các đơn vị phân tích khác nhau. Cũng không suy ra tỷ lệ của toàn bộ thị trường từ một nhóm nhỏ được tuyển có chủ đích.

### Tình huống xuyên suốt: sản phẩm Lớp Gọn

**Toàn bộ tên, nguồn và số liệu dưới đây là tình huống học tập giả định**, không phải nghiên cứu đã thực hiện. Lớp Gọn là sản phẩm quản lý lịch cho các trung tâm dạy học. Điều phối viên cập nhật lịch trên hệ thống rồi thường nhắn riêng để kiểm tra giáo viên đã biết thay đổi hay chưa.

| Mã | Bằng chứng giả định | Giới hạn cần giữ lại |
|---|---|---|
| E1 | Trong một đợt phỏng vấn, 9/12 điều phối viên ở 6 trung tâm mô tả việc nhắn riêng để hỏi giáo viên đã biết lịch mới chưa | Mẫu tuyển từ khách hàng hiện hữu; tự thuật không phải phép đo thời gian thao tác |
| E2 | 4/6 giáo viên được phỏng vấn nói thông tin đổi lịch có thể bị lẫn trong nhiều cuộc trò chuyện | Mẫu nhỏ; không chứng minh mọi giáo viên đều gặp vấn đề hoặc thích một kênh cụ thể |
| E3 | Bảng theo dõi vận hành của cùng 6 trung tâm trong 14 ngày có 120 lần thay đổi lịch đủ điều kiện; 26 lần chưa có xác nhận được ghi nhận trước hạn | Chưa có xác nhận được ghi nhận không đồng nghĩa giáo viên chưa đọc hoặc chưa biết |
| E4 | Quan sát 4 ca làm việc cho thấy điều phối viên chuyển giữa lịch và công cụ nhắn tin để đối chiếu trạng thái | Chưa đủ để suy ra số phút tiết kiệm mỗi ngày cho toàn bộ nhóm |

Để E3 có thể dùng làm mốc so sánh, giả định bảng theo dõi đã lưu phiên bản thay đổi, thời điểm cập nhật, giáo viên chính và thời điểm xác nhận theo cùng quy tắc:

- Mỗi lần thay đổi thuộc một buổi học, một phiên bản lịch và một giáo viên chính.
- Lần thay đổi đủ điều kiện được tạo ít nhất 4 giờ trước giờ bắt đầu mới, không bị hủy hoặc bị phiên bản khác thay thế trước hạn xác nhận.
- Hạn xác nhận là 2 giờ trước giờ bắt đầu mới, tính theo thời gian của trung tâm.
- Xác nhận phải gắn với chính phiên bản đó và được ghi nhận không muộn hơn hạn.

Đây là định nghĩa phục vụ thử nghiệm, không phải quy tắc mặc định cho mọi sản phẩm giáo dục. Những lần đổi sát giờ nằm ngoài phép đo chính nhưng vẫn cần theo dõi riêng, không được âm thầm loại khỏi toàn bộ báo cáo vận hành.

### Độ tin cậy không đến từ số lượng nguồn đơn thuần

E1 và E4 cùng gợi ý có thao tác đối chiếu thủ công. E2 đưa thêm góc nhìn giáo viên. E3 cho biết quy mô của một biểu hiện có thể đo. Sự kết hợp này làm vấn đề đáng khám phá hơn, nhưng chưa chứng minh tính năng mới sẽ cải thiện nó.

Các câu hỏi vẫn còn mở:

- Giáo viên không xác nhận vì không thấy cập nhật, không thấy cần xác nhận, hay không thể cam kết lịch mới?
- Điều phối viên cần “đã biết”, “đồng ý dạy” hay cả hai? Đây là hai ý nghĩa khác nhau.
- Có bao nhiêu trường hợp thông tin trên hệ thống không khớp trao đổi ngoài hệ thống?
- Trung tâm có chấp nhận thay đổi quy trình hay vẫn bắt buộc nhắn riêng?

Ghi rõ điều chưa biết giúp chọn hoạt động tiếp theo. Ví dụ, kiểm thử nguyên mẫu để xem giáo viên hiểu ý nghĩa nút xác nhận khác với thử nghiệm thực địa để đo số lượt nhắn hỏi giảm hay không.

## 4. Từ bằng chứng đến phát biểu vấn đề và kết quả mong muốn

Một phát biểu vấn đề có thể theo cấu trúc:

> Khi [bối cảnh], [nhóm người dùng] khó [công việc cần hoàn thành], dẫn đến [hệ quả]. Hiện họ dùng [cách thay thế]. Bằng chứng hiện có là [tham chiếu], còn chưa rõ [giới hạn quan trọng].

Áp dụng cho Lớp Gọn:

> Khi thay đổi lịch dạy, điều phối viên tại các trung tâm trong nhóm nghiên cứu khó biết giáo viên đã xác nhận phiên bản lịch nào. Họ phải đối chiếu lịch với trao đổi riêng để quyết định có cần nhắc tiếp. E1 và E4 cho thấy công việc đối chiếu thủ công; E3 cho thấy 26/120 lần thay đổi đủ điều kiện chưa có xác nhận được ghi nhận trước hạn. Chưa rõ phần nào đến từ thiếu thông tin, thiếu động lực xác nhận hoặc quy trình tại trung tâm.

Phát biểu này không viết “người dùng cần nút xác nhận” vì đó đã là giải pháp. Nó cũng không khẳng định vấn đề tồn tại ở mọi trung tâm.

### Tách kết quả khỏi đầu ra

- **Đầu ra:** có màn hình trạng thái xác nhận và nút xác nhận lịch.
- **Hành vi kỳ vọng:** giáo viên ghi nhận đã biết lịch mới; điều phối viên kiểm tra trạng thái trong hệ thống thay vì hỏi riêng.
- **Kết quả:** giảm nhu cầu nhắn hỏi lặp lại và giảm tỷ lệ thiếu xác nhận được ghi nhận trước hạn.
- **Giá trị kinh doanh kỳ vọng:** sản phẩm hỗ trợ vận hành lịch đáng tin cậy hơn. Tác động lên giữ chân hoặc doanh thu là giả thuyết xa hơn, không tự động suy ra từ một chỉ số xác nhận.

Viết rõ chuỗi này giúp tránh báo cáo “đã phát hành” như thể đồng nghĩa “đã tạo giá trị”.

### Chọn phạm vi theo cơ hội học được

Giả sử nhóm cân nhắc ba hướng:

| Hướng | Giá trị có thể mang lại | Điều cần kiểm tra |
|---|---|---|
| Chuẩn hóa thao tác nhắn riêng bằng một mẫu chung | Ít chi phí phát triển, có thể giảm thiếu thông tin | Có giải quyết việc biết ai đã xác nhận hay vẫn cần đối chiếu? |
| Hiển thị thay đổi và xác nhận ngay trong lịch | Gắn xác nhận với phiên bản và làm rõ trạng thái | Giáo viên có sử dụng, điều phối viên có tin trạng thái không? |
| Tích hợp nhiều kênh nhắn tin bên ngoài | Có thể tiếp cận nơi giáo viên đang làm việc | Chi phí tích hợp, quyền truy cập và việc gửi tin có thực sự tạo xác nhận không? |

Brief cần thể hiện vì sao chọn một hướng để thử, không phải chỉ liệt kê phương án rồi bỏ đó. Trong ví dụ, nhóm chọn hướng thứ hai vì nó kiểm tra trực tiếp giả thuyết về trạng thái dùng chung và phiên bản lịch. Quyết định này không hàm ý các kênh bên ngoài không bao giờ cần thiết.

## 5. Sản phẩm mẫu: từ bằng chứng đến product brief và PRD

Sản phẩm mẫu dùng đầu vào E1–E4 và quy tắc đủ điều kiện ở mục 3. Đầu ra gồm brief dưới đây để thống nhất bài toán đầu tư, PRD tối thiểu với R1–R6 và tiêu chí nghiệm thu ở mục 6, cùng kế hoạch đánh giá ở mục 7. Đây là một kịch bản đầu-cuối từ phát hiện vấn đề đến xây thử và quyết định tiếp theo, không phải kết quả triển khai đã xảy ra.

Dưới đây là một brief minh họa, đủ ngắn để phục vụ thảo luận quyết định nhưng không bỏ mất giới hạn của bằng chứng.

### Product brief: xác nhận đã biết thay đổi lịch

**Trạng thái:** Đề xuất thử nghiệm, chưa cam kết phát hành rộng.

**Người chịu trách nhiệm:** Vai trò PM phụ trách vận hành lịch; cần phối hợp với thiết kế, kỹ thuật, vận hành hỗ trợ và đại diện trung tâm. Tên người cụ thể sẽ được điền khi giao việc, không giả định đã có phê duyệt.

**Người dùng và bối cảnh:** Điều phối viên cần theo dõi việc giáo viên đã biết lịch thay đổi. Giáo viên chính của buổi học cần nhận biết nội dung mới mà không phải đoán phiên bản nào có hiệu lực.

**Vấn đề:** Trạng thái xác nhận đang nằm rải rác trong trao đổi riêng. Điều phối viên phải đối chiếu thủ công và chưa có điểm chung đáng tin để biết ai cần được liên hệ tiếp. E1–E4 hỗ trợ việc khám phá vấn đề này, chưa chứng minh giải pháp cụ thể.

**Kết quả mong muốn:** Giảm việc nhắn hỏi chỉ để kiểm tra “đã biết lịch chưa”, đồng thời giảm tỷ lệ chưa có xác nhận được ghi nhận trước hạn. Không dùng số tin nhắn được gửi hoặc số lần mở màn hình làm bằng chứng duy nhất về thành công.

**Giả thuyết giá trị:** Nếu giáo viên có thể xem rõ thay đổi và xác nhận ngay trong lịch, điều phối viên sẽ biết trạng thái của phiên bản hiện tại và ít phải hỏi lại.

**Giả thuyết cần kiểm chứng sớm:** Giáo viên hiểu “xác nhận đã biết” không phải “chắc chắn nhận dạy”; họ có thể tìm thấy thao tác; điều phối viên tin trạng thái đủ để thay đổi cách làm.

**Hướng thử nghiệm:** Hiển thị tóm tắt thay đổi, trạng thái xác nhận của phiên bản hiện tại và thao tác xác nhận cho giáo viên chính trong ứng dụng. Cho điều phối viên thấy trạng thái và thời điểm xác nhận. Duy trì quy trình liên hệ trực tiếp cho ngoại lệ.

**Trong phạm vi:** Một giáo viên chính trên mỗi buổi; thay đổi thời gian hoặc phòng của buổi học hiện hữu; xác nhận đã biết; phân biệt xác nhận cũ với phiên bản hiện tại.

**Ngoài phạm vi:** Tự tìm giáo viên thay thế; thương lượng nhận hoặc từ chối ca dạy; tích hợp SMS hay công cụ nhắn tin bên ngoài; thay đổi lịch lặp hàng loạt; bỏ quy trình xử lý đổi sát giờ. Các mục này không bị phủ nhận giá trị, chỉ chưa cần cho thử nghiệm đầu.

**Mốc đánh giá đề xuất:** Trong thử nghiệm 4 tuần với 6 trung tâm tự nguyện, hướng tới tỷ lệ chưa có xác nhận được ghi nhận trước hạn không quá 12%, so với mốc giả định 26/120 ≈ 21,7%. Mục tiêu là tiêu chí học và ra quyết định, không phải kết quả đã được bảo đảm. Thu thập thêm số lượt liên hệ thủ công để kiểm tra trạng thái mới có thực sự giảm việc hay không.

**Ràng buộc và rủi ro:** Không để giáo viên của trung tâm khác xem lịch; không dùng xác nhận cũ cho lịch mới; không làm người dùng hiểu xác nhận đã biết là chấp nhận ca; không khiến nhóm vận hành bỏ sót các ca đổi sát giờ.

**Quyết định cần có:** Có đầu tư nguyên mẫu và thử nghiệm giới hạn hay không? Trước khi xây bản thử nghiệm, cần chốt nghĩa của xác nhận với hai vai trò và xác nhận khả năng đo cùng một định nghĩa với mốc ban đầu.

### Vì sao brief này chưa phải PRD hoàn chỉnh?

Brief xác lập vấn đề, hướng đi và ranh giới đầu tư. Nó chưa trả lời đủ các câu hỏi triển khai như: giáo viên nhấn xác nhận hai lần thì sao, yêu cầu gửi lên khi lịch đã thay đổi nữa thì sao, mất mạng hiển thị thế nào, quyền xem chi tiết được kiểm soát ra sao. Nếu bỏ qua các câu hỏi đó, mỗi người có thể xây một cách hiểu khác nhau dù đều đồng ý với brief.

## 6. Mở rộng brief thành PRD có thể triển khai

PRD không cần chép lại mọi nội dung của brief. Có thể giữ một nguồn chung cho vấn đề, bằng chứng và mục tiêu, rồi bổ sung các quyết định cần cho việc xây dựng, kiểm thử và vận hành. Nếu tài liệu được tách riêng, phải dẫn đến đúng phiên bản brief được dùng.

### 6.1. Xác định thuật ngữ và hành trình trước danh sách yêu cầu

Trong ví dụ:

- **Phiên bản lịch:** bản ghi thay đổi có thể phân biệt với các lần thay đổi trước của cùng buổi học.
- **Xác nhận đã biết:** giáo viên chính cho biết đã thấy thông tin của phiên bản đó; không phải cam kết có thể đứng lớp.
- **Chưa xác nhận:** chưa có xác nhận hợp lệ cho phiên bản hiện tại.
- **Xác nhận cũ:** xác nhận thuộc một phiên bản đã được thay thế; chỉ có giá trị lịch sử.

Hành trình chính:

1. Điều phối viên được cấp quyền sửa thời gian hoặc phòng của một buổi học hiện hữu.
2. Hệ thống lưu phiên bản mới và đưa trạng thái của phiên bản đó về chưa xác nhận.
3. Giáo viên chính xem tóm tắt khác biệt và thông tin hiện tại.
4. Giáo viên xác nhận đã biết phiên bản đang xem.
5. Hệ thống ghi nhận người, phiên bản và thời điểm xác nhận; điều phối viên thấy trạng thái tương ứng.
6. Nếu có thay đổi tiếp theo, trạng thái hiện tại không được kế thừa xác nhận cũ.

Mô tả hành trình này không quy định phải dùng công nghệ lưu trữ nào. Nó xác định ý nghĩa nghiệp vụ mà mọi cách triển khai đều phải giữ.

### 6.2. Viết yêu cầu theo hành vi và lý do tồn tại

Mỗi yêu cầu nên có mã, hành vi mong muốn, lý do, phạm vi và cách kiểm tra. Tách những yêu cầu có thể được quyết định hoặc nghiệm thu riêng.

| Mã | Yêu cầu sản phẩm | Lý do và nguồn |
|---|---|---|
| R1 | Khi giáo viên chính xem một buổi đã đổi lịch, hiển thị thời gian/phòng hiện tại, phần đã thay đổi và trạng thái xác nhận của phiên bản hiện tại | Tránh phải đối chiếu nhiều nơi; E2, E4 |
| R2 | Giáo viên chính được phép xác nhận đã biết phiên bản hiện tại; người không được phân quyền không được thực hiện xác nhận thay | Bảo toàn ý nghĩa của trạng thái và người xác nhận |
| R3 | Mọi thay đổi thời gian hoặc phòng tiếp theo tạo trạng thái chưa xác nhận cho phiên bản mới; giữ thông tin xác nhận cũ trong lịch sử được cấp quyền | Tránh hiểu nhầm xác nhận cũ áp dụng cho thông tin mới |
| R4 | Điều phối viên được cấp quyền thấy trạng thái hiện tại, người xác nhận và thời điểm xác nhận của các buổi thuộc trung tâm mình | Hỗ trợ quyết định có cần liên hệ tiếp; E1, E4 |
| R5 | Nếu thao tác chưa được hệ thống ghi nhận thành công, giao diện không hiển thị trạng thái đã xác nhận như một kết quả hoàn tất | Không tạo sự yên tâm giả khi mất kết nối hoặc có lỗi |
| R6 | Đo được phiên bản lịch, thời điểm thay đổi, xác nhận hợp lệ và tình trạng thay thế/hủy để tính chỉ số đã thống nhất | Có khả năng đánh giá giả thuyết, không chỉ đếm lượt nhấn |

“Giao diện thân thiện”, “phản hồi nhanh” hoặc “xử lý đầy đủ lỗi” chưa phải yêu cầu đủ rõ. Cần chuyển thành tình huống và hành vi quan sát được. Nếu ngưỡng tốc độ, tải đồng thời hoặc thời gian lưu lịch sử chưa được thống nhất, ghi là quyết định mở có người phụ trách; không tự đặt một con số chính xác chỉ để tài liệu có vẻ đầy đủ.

### 6.3. Tiêu chí nghiệm thu phải kiểm tra được

Tiêu chí nghiệm thu trả lời “hành vi này đã hoạt động đúng chưa?”, không trả lời thay cho câu hỏi “nó có tạo giá trị không?”. Có thể dùng dạng Cho trước/Khi/Thì.

**R2: xác nhận phiên bản hiện tại**

```text
Cho trước giáo viên A là giáo viên chính được cấp quyền của buổi B,
và B đang ở phiên bản v3 chưa xác nhận,
khi A xác nhận v3 và hệ thống ghi nhận thành công,
thì trạng thái hiện tại là đã xác nhận v3,
kèm danh tính A và thời điểm hệ thống ghi nhận.
```

**R3: lịch thay đổi sau khi đã xác nhận**

```text
Cho trước v3 đã được A xác nhận,
khi điều phối viên thay đổi phòng tạo ra v4,
thì trạng thái hiện tại của v4 là chưa xác nhận;
xác nhận v3 chỉ xuất hiện như thông tin lịch sử,
không được trình bày như xác nhận cho v4.
```

**R2 và R3: thông tin thay đổi trong lúc giáo viên đang xem**

```text
Cho trước A đang xem v3 nhưng hệ thống đã có v4,
khi A gửi xác nhận cho v3,
thì thao tác đó không được xác nhận thay cho v4;
giao diện thông báo lịch đã thay đổi và yêu cầu xem thông tin mới.
```

**R5: chưa nhận được kết quả sau thao tác**

```text
Cho trước giáo viên gửi xác nhận nhưng kết nối bị gián đoạn,
khi chưa thể biết kết quả cuối cùng,
thì giao diện hiển thị trạng thái đang kiểm tra hoặc chưa xác định,
không tự khẳng định đã xác nhận;
sau khi đọc lại trạng thái, giao diện phản ánh kết quả thực tế.
Gửi lại cùng thao tác không tạo nhiều bản xác nhận độc lập.
```

Tiêu chí cuối mô tả kết quả cần bảo đảm, không tự áp đặt kỹ thuật chống lặp nào. Kỹ sư cần quyết định và kiểm chứng cách thực hiện.

### 6.4. Bao phủ trạng thái và ngoại lệ có ảnh hưởng

Một PRD chỉ có luồng thành công thường để lại nhiều quyết định nghiệp vụ cho lúc triển khai. Bảng sau giúp phát hiện khoảng trống mà chưa cần vẽ mọi màn hình.

| Tình huống | Hành vi mong muốn trong phạm vi ví dụ |
|---|---|
| Giáo viên nhấn xác nhận nhiều lần cho cùng phiên bản | Một kết quả xác nhận hợp lệ; không làm tăng số lần thay đổi hoặc số xác nhận độc lập trong đo lường |
| Hai thiết bị hiển thị phiên bản khác nhau | Chỉ xác nhận đúng phiên bản được yêu cầu; không tự nâng xác nhận cũ sang bản mới |
| Buổi học bị hủy | Hiển thị đã hủy, không tiếp tục yêu cầu xác nhận như một buổi đang diễn ra; cập nhật điều kiện đo |
| Buổi học đổi sát giờ | Vẫn hiển thị thay đổi và trạng thái; tiếp tục quy trình liên hệ trực tiếp, theo dõi riêng ngoài chỉ số chính |
| Giáo viên không có quyền với buổi học | Không xem hoặc xác nhận trái quyền, kể cả khi có đường dẫn trực tiếp |
| Có yêu cầu thay giáo viên chính hoặc đổi lịch hàng loạt | Không tự mở rộng phạm vi; xác định rõ chỗ chuyển sang quy trình hiện hữu và xem lại ở phiên bản sau |

Với tình huống thay giáo viên chưa hỗ trợ trong thử nghiệm, cần giới hạn nhóm buổi được bật tính năng để tránh đưa ca không được thiết kế vào luồng mới. “Ngoài phạm vi” không có nghĩa được phép để hệ thống rơi vào trạng thái khó hiểu.

### 6.5. Ràng buộc phi chức năng cần gắn với rủi ro thực tế

Trong ví dụ này, các yêu cầu về quyền riêng tư, tính nhất quán và khả năng sử dụng quan trọng không kém nút xác nhận:

- Quyền truy cập phải được kiểm tra ở phía phục vụ dữ liệu, không chỉ ẩn nút trên giao diện.
- Giáo viên chỉ thấy thông tin cần cho buổi được phân công; không đưa nội dung trao đổi riêng vào dữ liệu phân tích hành vi.
- Trạng thái không được chỉ phân biệt bằng màu. Nhãn và thao tác cần có ý nghĩa rõ cho người dùng công nghệ hỗ trợ.
- Thời gian hiển thị phải ghi rõ theo múi giờ nào; phép so sánh trước hạn phải dùng cùng quy tắc ở dữ liệu và báo cáo.
- Cần thống nhất thời gian lưu lịch sử, người được xem và giới hạn hiệu năng trước khi mở rộng. Nếu chưa chốt, đó là điểm mở có thể chặn phát hành, không phải giả định đã được duyệt.

Tài liệu sản phẩm mô tả tác động cần bảo vệ; thiết kế kỹ thuật và chính sách dữ liệu giải thích cách thực hiện phù hợp. Không bỏ qua ràng buộc bắt buộc chỉ vì thử nghiệm có ít người.

### 6.6. Phân tích ba quyết định thiết kế của sản phẩm mẫu

1. **Chọn “đã biết” thay vì “nhận dạy”:** Vấn đề đang kiểm chứng là thiếu trạng thái chung, chưa phải quy trình thương lượng ca dạy. Tách hai ý nghĩa giúp nhóm không diễn giải sai một lần nhấn thành cam kết đứng lớp; nguyên mẫu phải kiểm tra cách hiểu của cả giáo viên và điều phối viên.
2. **Gắn xác nhận với phiên bản thay vì một cờ cho cả buổi:** Nếu A xác nhận v3 rồi phòng đổi thành v4, một cờ chung có thể khiến điều phối viên tưởng A đã biết phòng mới. R2–R3 cùng tiêu chí cho phiên bản cũ bảo đảm nhánh ngoại lệ không âm thầm tạo xác nhận cho thông tin chưa được xem.
3. **Đo trạng thái và công việc vận hành thay vì chỉ đếm lượt nhấn:** R6 phục vụ tính tỷ lệ theo phiên bản, còn nhật ký liên hệ kiểm tra lợi ích giảm việc. Hai lớp đo giúp phân biệt “tính năng được dùng” với “giả thuyết có giá trị”; chỉ số bảo vệ ngăn đổi lấy kết quả đẹp bằng trạng thái sai hoặc truy cập trái quyền.

Một lượt đi qua đầu-cuối là: điều phối viên đổi phòng tạo v3 chưa xác nhận → A xem thay đổi, xác nhận thành công → điều phối viên thấy đúng người và thời điểm → dữ liệu ghi một xác nhận hợp lệ cho v3 → báo cáo áp dụng hạn và điều kiện của v3. Nếu trong lúc A đang xem đã có v4, lượt gửi v3 phải đi vào nhánh xem lại thông tin mới, không trở thành thành công của v4; nếu v3 bị thay thế trước hạn thì báo cáo loại v3 khỏi mẫu số chính và ghi riêng lý do loại. Nhờ đó, hành vi, tiêu chí nghiệm thu và cách đo giữ cùng một nghĩa.

## 7. Thiết kế đo lường ngay trong tài liệu

### Chỉ số chính của ví dụ

```text
Tỷ lệ chưa có xác nhận được ghi nhận trước hạn
= số lần thay đổi đủ điều kiện không có xác nhận hợp lệ trước hạn
  / tổng số lần thay đổi đủ điều kiện
```

Theo dữ kiện giả định: `26 / 120 × 100 ≈ 21,7%`. Mục tiêu đề xuất là không quá 12%, tức giảm khoảng 9,7 điểm phần trăm so với mốc này, không phải giảm 9,7% tương đối.

Những quy tắc cần ghi kèm:

- Giữ nguyên định nghĩa đủ điều kiện, hạn và xác nhận hợp lệ như ở E3.
- Gộp theo lần thay đổi, không gộp theo số thông báo được phát ra hay lượt nhấn.
- Báo cáo riêng số trường hợp hủy, thay thế và đổi sát giờ; theo dõi tỷ trọng của chúng để tránh làm chỉ số đẹp hơn do thay đổi mẫu số.
- Tách theo trung tâm và thời gian báo trước để không che mất một nhóm đang xấu đi.
- So sánh các khoảng quan sát có quy trình ghi nhận tương đương. Việc chuyển từ ghi nhận thủ công sang tự động có thể thay đổi độ đầy đủ dữ liệu, chưa chắc phản ánh hành vi đã đổi.

### Đừng chỉ đo việc xác nhận

Nếu thao tác xác nhận tăng nhưng điều phối viên vẫn nhắn hỏi như cũ, giả thuyết giảm việc chưa được hỗ trợ. Vì vậy cần kết hợp:

| Nhóm đo | Ví dụ và cách dùng |
|---|---|
| Kết quả gần | Tỷ lệ thiếu xác nhận trước hạn theo định nghĩa chung |
| Hành vi | Tỷ lệ giáo viên đủ điều kiện thực sự dùng luồng xác nhận; giúp phân biệt không dùng với dùng mà không có tác dụng |
| Hiệu quả công việc | Số lượt liên hệ thủ công chỉ để kiểm tra đã biết lịch, ghi theo cùng quy tắc trên mỗi lần thay đổi đủ điều kiện |
| Chỉ số bảo vệ | Sự cố trạng thái sai, xác nhận nhầm phiên bản, truy cập trái quyền, phản ánh hiểu nhầm ý nghĩa xác nhận |
| Tín hiệu định tính | Điều phối viên có tin trạng thái không, giáo viên có hiểu rõ họ đang xác nhận điều gì không |

Ví dụ dữ liệu sự kiện tối thiểu là mã buổi và phiên bản, mã trung tâm trong quyền truy cập phù hợp, loại thay đổi, thời điểm tạo, trạng thái hủy/thay thế và thời điểm xác nhận hợp lệ. Không cần ghi nguyên văn tin nhắn riêng để tính tỷ lệ trên.

Nếu chưa có mốc cho số lượt liên hệ thủ công, cần đo trước thử nghiệm bằng nhật ký có quy tắc thống nhất. Không bịa mốc tiết kiệm 30 phút/ngày từ vài cuộc phỏng vấn. Kế hoạch đo phải nêu ai thu thập, lúc nào kiểm tra chất lượng dữ liệu và xử lý bản ghi thiếu thế nào; không mặc định bản ghi thiếu là thành công hoặc thất bại.

### Quy tắc quyết định sau thử nghiệm

Mốc 4 tuần là thời gian xem xét đề xuất, không bảo đảm sẽ có đủ dữ liệu để kết luận. Trước khi bắt đầu, nhóm cần xác định lượng quan sát cần thiết phù hợp với quyết định. Nếu thiếu dữ liệu, kết luận là chưa đủ bằng chứng, không kéo dài vô hạn để chờ kết quả đẹp.

Có thể thống nhất trước:

- Cân nhắc mở rộng khi chỉ số chính đi đúng hướng, việc liên hệ thủ công thực sự giảm, và không có rủi ro nghiêm trọng chưa xử lý.
- Điều chỉnh luồng nếu người dùng không tìm thấy thao tác hoặc hiểu nhầm nghĩa của xác nhận.
- Xem lại giả thuyết nếu tỷ lệ sử dụng tốt nhưng điều phối viên vẫn phải hỏi lại và chỉ số kết quả không cải thiện.
- Tạm dừng thử nghiệm nếu có truy cập trái quyền hoặc trạng thái sai có thể làm vận hành hiểu nhầm; dùng lại quy trình liên hệ trực tiếp.

Thử nghiệm trước/sau trên 6 trung tâm có thể cung cấp tín hiệu hữu ích nhưng không tự chứng minh quan hệ nhân quả. Cần xem thay đổi mùa vụ, lịch hoạt động và cách ghi nhận; không tuyên bố tác động cho toàn bộ khách hàng chỉ từ kết quả này.

## 8. Nối PRD với backlog mà không làm mất lý do

PRD giữ mạch quyết định; backlog giúp tổ chức công việc thực hiện. Một tài liệu có thể dẫn tới nhiều hạng mục thiết kế, đo lường, phát triển, kiểm thử và vận hành. Không nhất thiết mỗi dòng yêu cầu bằng đúng một ticket.

Sơ đồ truy vết cho Lớp Gọn; nhánh quay lại cho thấy kết quả thử nghiệm có thể thay đổi cả vấn đề lẫn yêu cầu, không chỉ thêm ticket:

```mermaid
flowchart TD
    E["E1 và E4: đối chiếu lịch với trao đổi riêng"] --> P["Vấn đề: thiếu trạng thái chung theo phiên bản"]
    P --> H["Giả thuyết: xác nhận trong lịch giảm nhắn hỏi"]
    H --> R["R3 và R4: trạng thái đúng phiên bản cho đúng vai trò"]
    R --> A["Nghiệm thu: bản mới không kế thừa xác nhận cũ"]
    A --> W["Backlog: thiết kế, xây dựng, kiểm thử và đo lường"]
    W --> M["Đánh giá: thiếu xác nhận trước hạn và liên hệ thủ công"]
    M --> D{"Bằng chứng hỗ trợ giả thuyết và bảo đảm an toàn?"}
    D -->|Có| S["Cân nhắc mở rộng trong giới hạn dữ liệu"]
    D -->|Chưa đủ hoặc không| P
```

Một lát cắt thử nghiệm đầu tiên nên đi được từ thay đổi lịch đến xem, xác nhận, hiển thị kết quả và đo lường. Nếu backlog chỉ hoàn thành giao diện mà chưa có trạng thái hợp lệ hoặc dữ liệu đánh giá, nhóm chưa có một thử nghiệm trọn vẹn.

Không đưa mọi điều được nhắc trong PRD vào mức ưu tiên cao nhất. Phân biệt:

- **Bắt buộc để kiểm chứng giá trị:** giáo viên thấy thay đổi và xác nhận; điều phối viên thấy trạng thái có nghĩa; có dữ liệu đủ để đánh giá.
- **Bắt buộc để an toàn và đúng nghiệp vụ:** kiểm soát quyền, không xác nhận nhầm phiên bản, xử lý kết quả chưa xác định.
- **Có thể để sau:** tùy biến giao diện nâng cao hoặc tích hợp nhiều kênh chưa cần cho thử nghiệm.

Nếu nguồn lực không đủ cho cả lát cắt tối thiểu cùng các bảo vệ bắt buộc, hãy giảm nhóm thử nghiệm hoặc xem lại giải pháp, không cắt bỏ tính đúng đắn để giữ nguyên danh sách tính năng.

## 9. Rà soát để thống nhất quyết định, không chỉ xin chữ ký

Đưa bản nháp cho từng vai trò với câu hỏi cụ thể:

- **Thiết kế:** Người dùng có hiểu ý nghĩa trạng thái và biết bước tiếp theo không? Những điểm nào cần thử bằng nguyên mẫu?
- **Kỹ thuật:** Có mâu thuẫn trạng thái, phụ thuộc hoặc tình huống cạnh tranh nào chưa được quyết định? Yêu cầu nào đang áp đặt cách làm không cần thiết?
- **Phân tích dữ liệu:** Có tính được tử số, mẫu số và các trường hợp loại trừ không? Mốc trước và sau có so sánh được không?
- **Vận hành/hỗ trợ:** Khi đổi sát giờ hoặc có lỗi, ai làm gì? Người dùng được giải thích giới hạn thử nghiệm thế nào?
- **Người có quyền quyết định:** Giá trị kỳ vọng có xứng với phạm vi đầu tư và cơ hội bị bỏ lỡ không?

“Đã đọc tài liệu” không đồng nghĩa đã đồng ý mọi quyết định. Ghi lại bất đồng quan trọng, người chốt và hạn cần chốt. Có thể dùng một bảng đơn giản:

| Điểm mở | Người cần tham gia | Điều kiện đóng |
|---|---|---|
| Xác nhận mang nghĩa đã biết hay nhận dạy? | PM, thiết kế, điều phối viên, giáo viên | Định nghĩa thống nhất và kiểm tra cách hiểu bằng nguyên mẫu |
| Cách ghi số lượt liên hệ thủ công | PM, phân tích dữ liệu, trung tâm | Có quy tắc đếm và mốc quan sát trước khi thử |
| Giới hạn lưu và xem lịch sử | PM, kỹ thuật, vai trò phụ trách dữ liệu | Có quyết định phù hợp quyền truy cập và quy định áp dụng |

Những điểm có thể làm đổi bản chất giải pháp hoặc gây rủi ro không được để thành câu “sẽ xử lý sau” rồi vẫn coi PRD đã sẵn sàng phát hành.

Khi thay đổi quyết định, cập nhật nơi chứa nguồn chính, ngày thay đổi và phần bị ảnh hưởng. Ví dụ, đổi nghĩa nút từ “đã biết” sang “nhận dạy” phải xem lại hành trình, trạng thái, tiêu chí nghiệm thu, nội dung hướng dẫn và chỉ số; không chỉ sửa nhãn trên một màn hình.

## 10. Khung viết gọn có thể tái sử dụng

Dùng khung dưới đây như câu hỏi để suy nghĩ, không phải thủ tục phải điền cho đủ. Với brief, ưu tiên phần từ bối cảnh đến quyết định đầu tư. Với PRD, mở rộng hành vi, ngoại lệ và kế hoạch triển khai/đo lường.

```text
Tên sáng kiến / phiên bản / ngày / trạng thái / người chịu trách nhiệm

Bối cảnh và người dùng
- Ai đang cố làm việc gì, trong hoàn cảnh nào?
- Vì sao vấn đề đáng xem xét ở thời điểm này?

Vấn đề và bằng chứng
- Dữ kiện nào hỗ trợ vấn đề? Nguồn và giới hạn?
- Điều gì mới là diễn giải hoặc chưa biết?

Kết quả và giả thuyết
- Hành vi nào cần thay đổi, để tạo giá trị gì?
- Đo bằng gì? Có mốc không? Kết quả nào khiến ta đổi hướng?

Lựa chọn và phạm vi
- Đã cân nhắc những hướng nào, vì sao chọn hướng này?
- Trong phạm vi / ngoài phạm vi / giả định / ràng buộc?

Hành trình và yêu cầu [mở rộng khi cần PRD]
- Thuật ngữ, vai trò, trạng thái và luồng chính?
- Yêu cầu có mã, lý do và điều kiện nghiệm thu?
- Ngoại lệ, quyền truy cập, khả năng sử dụng, tính nhất quán?

Thực hiện và học
- Phụ thuộc, cách thử giới hạn và quy trình dự phòng?
- Dữ liệu cần ghi, cách kiểm tra, thời điểm ra quyết định?
- Điểm mở, người chốt và nhật ký thay đổi?
```

Tránh điền “không có rủi ro” hoặc “mọi khách hàng” cho nhanh. Nếu chưa có bằng chứng về một phân khúc, hãy thu hẹp phát biểu hoặc ghi rõ đó là giả thuyết cần khám phá.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chép “cần SMS” thành phát biểu vấn đề | Nhảy thẳng từ đề nghị sang giải pháp, loại sớm những hướng có thể ít tốn kém hơn | Sai: “Thiếu SMS”. Đúng: mô tả ai cần biết điều gì, trong hoàn cảnh nào, đang làm gì thay thế; giữ SMS trong danh sách phương án cần kiểm chứng |
| Ghi 9/12 điều phối viên thành “75% toàn bộ khách hàng cần tính năng” | Mẫu phỏng vấn có chủ đích không đại diện cho toàn bộ thị trường; phạm vi đầu tư bị thổi phồng | Giữ nguyên đơn vị và giới hạn: “9/12 người được phỏng vấn tại 6 trung tâm”; nêu câu hỏi cần khảo sát hoặc quan sát thêm trước khi khái quát |
| Dùng số thông báo gửi thành công làm tiêu chí sản phẩm thành công | Đầu ra hệ thống không chứng minh giáo viên đã biết hoặc điều phối viên bớt việc | Tách đầu ra, hành vi, kết quả; đo xác nhận hợp lệ theo phiên bản và lượt liên hệ thủ công, kèm chỉ số trạng thái sai |
| Viết “xác nhận nhanh, an toàn, đầy đủ lỗi” | Các vai trò tự chọn nghĩa khác nhau, kiểm thử không có kết quả mong đợi để đối chiếu | Viết Cho trước/Khi/Thì cho bản hiện tại, bản cũ và kết quả chưa xác định; chốt các ngưỡng còn mở với người phụ trách trước phát hành |
| Cho lịch mới kế thừa xác nhận cũ hoặc coi hết thời gian chờ là đã xác nhận | Nhầm trạng thái giao diện với trạng thái nghiệp vụ có thể khiến vận hành ngừng liên hệ dù thông tin chưa được biết | Ràng buộc người xác nhận với đúng phiên bản; bản mới trở về chưa xác nhận; khi kết quả chưa rõ phải đọc lại thay vì suy đoán thành công |
| Loại ca hủy, thay thế hoặc đổi sát giờ sau khi thấy số liệu không đẹp | Đổi mẫu số sau thử nghiệm làm mất khả năng so sánh và che rủi ro vận hành | Chốt điều kiện đủ trước khi thử, áp dụng đồng nhất cho mốc cũ và mới, báo riêng từng nhóm loại trừ cùng tỷ trọng |
| Đánh dấu PRD sẵn sàng chỉ vì mọi người đã đọc | Bất đồng về nghĩa của xác nhận hoặc quyền xem vẫn chưa có người chốt, dễ bộc lộ muộn lúc phát hành | Lập bảng điểm mở, người quyết định và điều kiện đóng; chặn phát hành nếu điểm mở ảnh hưởng ý nghĩa nghiệp vụ hoặc an toàn chưa được giải quyết |

## Bài thực hành

Các bài là tình huống học tập giả định và độc lập về dữ liệu. Không cộng mẫu giữa các bài hoặc xem những lựa chọn đề xuất là quyết định đã được phê duyệt.

### Bài 1. Phân tầng thông tin trước khi viết vấn đề

Sản phẩm Giao Gọn có năm ghi chép:

1. Trong 8 nhân viên ở 2 cửa hàng được phỏng vấn, 5 người nói phải mở cuộc trò chuyện riêng để hỏi yêu cầu đổi giờ giao đã được xử lý chưa.
2. Nhóm cho rằng nhân viên thiếu một trạng thái xử lý dùng chung đáng tin cậy.
3. Nếu có trạng thái chung, số lượt hỏi lại sẽ giảm.
4. Nhóm chọn thử nguyên mẫu trạng thái trước, chưa đầu tư hệ thống thông báo nhiều kênh.
5. Khi người có quyền cập nhật trạng thái yêu cầu, nhân viên được phân quyền thấy trạng thái mới và thời điểm cập nhật.

**Đầu ra:** Phân loại từng ghi chép vào năm tầng thông tin; viết một phát biểu vấn đề tối đa ba câu, nêu giới hạn của nguồn; thêm một câu hỏi cần nghiên cứu để tránh coi diễn giải là sự thật. Chưa có dữ liệu về thời gian tiết kiệm hoặc tỷ lệ của toàn bộ cửa hàng.

### Bài 2. Kiểm tra định nghĩa phép đo trong PRD

Một thử nghiệm độc lập dùng đúng định nghĩa đủ điều kiện và hạn như sau: thay đổi lịch được tạo ít nhất 4 giờ trước giờ bắt đầu mới, không bị hủy hoặc thay thế trước hạn; hạn là 2 giờ trước giờ bắt đầu mới. Báo cáo có 140 lần thay đổi đều được tạo ít nhất 4 giờ trước giờ bắt đầu mới, trong đó 10 bị hủy và 10 khác bị thay thế trước hạn. Trong 120 lần còn lại, 96 có xác nhận hợp lệ trước hoặc đúng hạn, 4 khác xác nhận sau hạn và 20 không có xác nhận. Các nhóm không trùng nhau, dữ liệu đã được đối soát đầy đủ. Mốc so sánh cùng định nghĩa là 26/120 chưa xác nhận trước hạn, mục tiêu đề xuất không quá 12%. Chưa đo lượt liên hệ thủ công.

**Đầu ra:** Tính tử số, mẫu số, tỷ lệ mới và chênh lệch điểm phần trăm so với mốc; nêu đạt mục tiêu hay chưa. Viết hai câu giới hạn kết luận: một về điều chưa thể khẳng định đối với giá trị, một về lý do không đưa ca hủy/thay thế vào mẫu số chính nhưng vẫn phải báo cáo riêng.

### Bài 3. Đặc tả luồng xác nhận có ngoại lệ

Sản phẩm Thuê Phòng cho phép người thuê xác nhận đã biết địa điểm của lịch đặt. Tại cơ sở X, người thuê A được quyền với lịch B đang xem v7; nhân viên được cấp quyền đổi địa điểm tạo v8 trước khi A gửi xác nhận v7. A xem lại v8 rồi gửi xác nhận nhưng mất kết nối trước khi nhận phản hồi. Tài khoản C ở cơ sở Y không có quyền với B, dù có đường dẫn trực tiếp. Xác nhận chỉ có nghĩa đã biết thông tin, không phải thanh toán hoặc chấp nhận khoản phí.

**Đầu ra:** Viết ba tiêu chí Cho trước/Khi/Thì, lần lượt cho gửi bản cũ, mất phản hồi sau gửi bản hiện tại và truy cập trái quyền. Mỗi tiêu chí phải nêu trạng thái không được phép suy diễn; thêm một quyết định sản phẩm cần chốt trước ra mắt mà không áp đặt công nghệ lưu trữ. Không giả định yêu cầu bị mất chỉ vì phía người dùng không nhận phản hồi.

### Bài 4. Chỉnh lại một brief đang nhảy cóc

Vẫn dùng dữ kiện giả định E1–E4 của Lớp Gọn. Một bản nháp ghi:

> Tất cả giáo viên đều bỏ lỡ thay đổi vì ứng dụng chưa có SMS. Chúng ta sẽ ra mắt SMS cho mọi trung tâm trong tháng tới để giảm 50% lớp bắt đầu muộn. Thành công là gửi được 10.000 SMS. Mọi tin gửi thành công được coi là giáo viên đã xác nhận.

Hãy viết lại thành một brief ngắn và hai yêu cầu có thể kiểm tra. Trong câu trả lời:

1. Chỉ ra ít nhất bốn khẳng định chưa được bằng chứng hỗ trợ.
2. Viết một phát biểu vấn đề không chứa sẵn giải pháp.
3. Nêu một giả thuyết giá trị, một điều cần kiểm chứng và một giới hạn thử nghiệm.
4. Chọn một chỉ số kết quả gần, ghi công thức cùng mẫu số; thêm một chỉ số bảo vệ.
5. Viết một yêu cầu về phiên bản và một tiêu chí nghiệm thu cho ngoại lệ.

Không có dữ kiện về ngân sách, ngày cam kết phát hành, tỷ lệ bắt đầu lớp muộn hay hiệu quả SMS. Không tự bổ sung chúng như sự thật.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

Các ghi chép 1–5 lần lượt là **dữ kiện, diễn giải, giả thuyết, quyết định, yêu cầu**. Ghi chép 1 là lời tự thuật trong một mẫu cụ thể, chưa phải phép đo độc lập về số lượt hỏi hay thời gian.

Phát biểu có thể viết: “Khi kiểm tra yêu cầu đổi giờ giao, nhân viên trong nhóm được nghiên cứu phải tra trao đổi riêng để biết trạng thái xử lý. Có 5/8 người tại 2 cửa hàng tự thuật cách làm này; chưa biết tần suất thực tế hoặc mức độ phổ biến ngoài nhóm. Cần kiểm tra liệu trạng thái có bị thiếu, không đáng tin hay chỉ khó tìm.” Câu hỏi nghiên cứu: “Ở lần gần nhất phải hỏi lại, trên hệ thống đã có trạng thái gì và vì sao anh/chị không dùng nó?” Cách hỏi theo sự kiện giúp kiểm tra diễn giải thiếu trạng thái thay vì mặc định phải xây mới.

### Đáp án Bài 2

- Mẫu số: `140 − 10 − 10 = 120` lần đủ điều kiện. Tử số: `4 + 20 = 24` lần thiếu xác nhận hợp lệ trước hạn; xác nhận muộn không đổi thành đúng hạn.
- Tỷ lệ mới: `24/120 × 100 = 20%`. Mốc cũ `26/120 × 100 ≈ 21,7%`, giảm khoảng **1,7 điểm phần trăm**, còn cao hơn mục tiêu 12% là 8 điểm phần trăm; chưa đạt mục tiêu.
- Chưa thể khẳng định thử nghiệm giảm việc của điều phối viên vì thiếu số lượt liên hệ thủ công, và một so sánh trước/sau tự nó chưa chứng minh quan hệ nhân quả.
- Ca hủy/thay thế trước hạn không thuộc định nghĩa đủ điều kiện đã chốt nên không vào mẫu số chính; vẫn báo riêng 10 ca mỗi loại để nhận ra thay đổi cơ cấu có thể làm tỷ lệ chính trông tốt hơn. Không bỏ chúng khỏi toàn bộ báo cáo vận hành.

### Đáp án Bài 3

1. **Bản cũ:** Cho trước A đang xem v7 nhưng B đã ở v8, khi A gửi xác nhận v7, thì không ghi nhận đã biết v8 và yêu cầu xem địa điểm hiện tại. Không tự chuyển xác nhận sang v8 vì A chưa xem thông tin đó.
2. **Mất phản hồi:** Cho trước A đã xem và gửi xác nhận v8 nhưng chưa nhận kết quả, khi kết nối gián đoạn, thì hiển thị đang kiểm tra hoặc chưa xác định và đọc lại trạng thái khi có thể; không suy diễn đã thành công hoặc chắc chắn thất bại. Nếu kết quả thực tế là đã xác nhận v8 thì hiển thị kết quả ấy; gửi lại cùng thao tác không tạo nhiều xác nhận độc lập.
3. **Trái quyền:** Cho trước C không có quyền với B, khi C mở đường dẫn hoặc gửi thao tác xác nhận, thì không cung cấp thông tin lịch và không ghi xác nhận thay; trạng thái của B không đổi do thao tác đó. Chỉ ẩn nút không đủ bảo vệ truy cập dữ liệu.

Một quyết định cần chốt là ai được xem lịch sử địa điểm và trong thời gian bao lâu, có người chịu trách nhiệm và điều kiện đóng trước ra mắt. Đây là giới hạn nghiệp vụ/quyền truy cập, không phải yêu cầu chọn một loại cơ sở dữ liệu.

### Đáp án Bài 4

Các điểm không được hỗ trợ gồm “tất cả giáo viên”, nguyên nhân chắc chắn là thiếu SMS, lịch phát hành đã cam kết, mức giảm 50% lớp muộn và việc gửi thành công đồng nghĩa đã xác nhận. Số lượng SMS là đầu ra, không phải bằng chứng người dùng đã biết lịch hay công việc đối chiếu đã giảm.

Một phát biểu vấn đề phù hợp có thể là:

> Điều phối viên ở các trung tâm được nghiên cứu khó biết giáo viên đã xác nhận phiên bản lịch mới chưa, nên phải đối chiếu với trao đổi riêng. Nghiên cứu hiện tại gợi ý có thiếu hụt trạng thái chung, nhưng chưa xác định kênh nào giải quyết tốt nhất.

Một giả thuyết hợp lệ là: nếu giáo viên nhìn rõ thay đổi và xác nhận theo phiên bản ngay trong lịch, điều phối viên sẽ ít phải hỏi lại. Cần kiểm tra giáo viên hiểu “đã biết” và có dùng thao tác hay không. Giới hạn có thể là thử với các buổi hiện hữu có một giáo viên chính tại nhóm trung tâm tự nguyện; chưa hỗ trợ đổi hàng loạt hay tích hợp kênh ngoài.

Chỉ số gần có thể là số lần thay đổi đủ điều kiện thiếu xác nhận trước hạn chia tổng số lần thay đổi đủ điều kiện, theo đúng định nghĩa đã cho. Theo dõi riêng ca ngoài điều kiện và thêm chỉ số bảo vệ như số sự cố xác nhận nhầm phiên bản. Không tự gán mức cải thiện lớp bắt đầu đúng giờ khi chưa có dữ liệu tương ứng.

Hai yêu cầu có thể viết:

- Khi thời gian hoặc phòng thay đổi tạo phiên bản mới, trạng thái hiện tại trở về chưa xác nhận; xác nhận cũ chỉ còn giá trị lịch sử.
- Khi giáo viên gửi xác nhận cho bản đã bị thay thế, hệ thống không xác nhận hộ bản mới và yêu cầu xem lại thông tin hiện tại.

Tiêu chí nghiệm thu cho ngoại lệ thứ hai: **Cho trước** A đang xem v3 nhưng lịch hiện tại đã là v4 chưa xác nhận; **khi** A gửi xác nhận v3; **thì** v4 vẫn chưa xác nhận và giao diện yêu cầu A xem thông tin mới trước khi xác nhận v4. Điều này kiểm tra được rằng thao tác với bản cũ không làm vận hành hiểu nhầm về bản mới.

Hai yêu cầu này kiểm tra được, nhưng nghiệm thu chúng không đủ để chứng minh giả thuyết giá trị. Vẫn cần đánh giá hành vi thực tế và công việc liên hệ thủ công.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào nên dừng ở brief thay vì viết ngay PRD chi tiết, và điều gì cho thấy cần mở rộng sang PRD?
2. Vì sao đề nghị một kênh thông báo không tự chứng minh nhu cầu phải dùng chính kênh đó?
3. Tiêu chí nghiệm thu đạt khác với giả thuyết giá trị được hỗ trợ ở điểm nào?
4. Nếu người dùng hiểu “xác nhận đã biết” là “đồng ý nhận dạy”, những phần nào của tài liệu cần xem lại?
5. Vì sao không nên chọn cơ sở dữ liệu trong PRD nếu chưa có ràng buộc thực sự buộc lựa chọn đó?
6. Nếu tỷ lệ chính cải thiện nhưng tỷ trọng ca bị loại tăng mạnh, nhóm phải kiểm tra điều gì trước khi mở rộng?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Dùng brief khi quyết định chính còn là có nên đầu tư, cho ai và vào hướng nào. Khi hướng đã đủ đáng tin để xây thử, cần PRD làm rõ hành vi, trạng thái, ngoại lệ và đo lường cho các vai trò phối hợp; độ dài không phải điều kiện chuyển đổi.
2. Đề nghị chỉ xác nhận người đó đã nghĩ đến kênh ấy. Cần tìm công việc, hoàn cảnh, cách thay thế và hệ quả để so sánh các giải pháp; kênh được đề nghị có thể không giải quyết việc biết ai đã xác nhận.
3. Nghiệm thu chứng minh hành vi đã quy định hoạt động đúng trong điều kiện kiểm thử. Giả thuyết giá trị còn cần bằng chứng người dùng thay đổi cách làm và kết quả có lợi, nên sản phẩm có thể đạt toàn bộ tiêu chí mà chưa giảm nhắn hỏi.
4. Xem lại định nghĩa, lời mô tả vấn đề, giả thuyết, hành trình, quyền, trạng thái, yêu cầu, tiêu chí, nội dung hướng dẫn và phép đo. Hai ý nghĩa dẫn đến quyết định vận hành khác nhau nên không chỉ đổi nhãn nút hoặc coi hiểu nhầm là sự đồng ý.
5. PRD cần quy định kết quả như tính nhất quán và quyền truy cập, để kỹ thuật so sánh cách đáp ứng. Chọn công nghệ quá sớm có thể loại phương án tốt mà không thêm giá trị; ràng buộc kỹ thuật có thật vẫn phải ghi rõ nguồn và tác động.
6. Đối soát việc áp dụng điều kiện đủ, tỷ lệ từng nhóm bị loại, dữ liệu thiếu, từng trung tâm và quy trình ghi nhận trước/sau. Chỉ số có thể đẹp hơn vì mẫu số thay đổi trong khi ca khó và rủi ro vận hành tăng; chưa nên diễn giải là tác động tích cực của giải pháp.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ tài liệu đang hỗ trợ quyết định đầu tư hay chuẩn bị xây thử, cùng phiên bản, trạng thái và người chịu trách nhiệm.
- [ ] Mỗi phát hiện quan trọng có nguồn, phạm vi người dùng, đơn vị đếm, thời điểm và giới hạn; dữ liệu giả định được nhận diện rõ.
- [ ] Phát biểu vấn đề mô tả công việc và hoàn cảnh của người dùng, không cài sẵn một tính năng làm đáp án.
- [ ] Tách dữ kiện, diễn giải, giả thuyết và quyết định; có ít nhất một tín hiệu khiến nhóm xem lại hướng đã chọn.
- [ ] Phân biệt đầu ra, hành vi và kết quả; chỉ số chính có tử số, mẫu số, hạn, quy tắc loại trừ và nguồn đo so sánh được.
- [ ] Phạm vi trong/ngoài và quy trình dự phòng bao phủ đổi sát giờ, hủy, thay thế và thay đổi chưa hỗ trợ.
- [ ] Mỗi yêu cầu có mã, lý do và điều kiện nghiệm thu; truy vết được từ bằng chứng đến công việc backlog và đánh giá.
- [ ] Kiểm tra các ca bản cũ, gửi lặp và kết quả chưa xác định; không thể lấy xác nhận cũ hoặc lượt nhấn làm xác nhận hợp lệ cho bản mới.
- [ ] Có yêu cầu kiểm soát quyền ở nơi phục vụ dữ liệu, giới hạn dữ liệu cần thu, nhãn trạng thái không chỉ dùng màu và quy tắc múi giờ thống nhất.
- [ ] Lát cắt thử nghiệm có đủ hành vi chính, bảo vệ bắt buộc và đo lường; không đánh dấu sẵn sàng chỉ vì giao diện đã xong.
- [ ] Ghi người thu thập, cách đối soát dữ liệu thiếu, thời điểm đánh giá và điều kiện điều chỉnh, dừng hoặc xem xét mở rộng.
- [ ] Điểm mở ảnh hưởng nghĩa nghiệp vụ, quyền truy cập hoặc an toàn đã có người chốt và điều kiện đóng; cập nhật các phần bị ảnh hưởng khi đổi quyết định.

## Kết luận

Product brief hoặc PRD có giá trị khi người đọc lần ngược được từ yêu cầu về vấn đề và bằng chứng, đồng thời biết điều gì sẽ khiến nhóm thay đổi quyết định. Bắt đầu bằng người dùng và bối cảnh; giữ riêng dữ kiện với giả thuyết; chọn phạm vi đủ để kiểm chứng; viết hành vi có thể nghiệm thu; chuẩn bị đo kết quả trước khi phát hành. Một tài liệu tốt không xóa hết sự bất định, mà làm sự bất định đủ rõ để nhóm đầu tư, xây dựng và học một cách có trách nhiệm.

## Tài liệu tham khảo

- [Atlassian: How to create a product requirements document (PRD)](https://www.atlassian.com/agile/product-management/requirements): Tra cứu vai trò của PRD, cấu trúc mục tiêu, giả định, yêu cầu và cách cộng tác làm rõ phạm vi trong nhóm sản phẩm.
- [GOV.UK Service Manual: Learning about users and their needs](https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs): Tra cứu cách mô tả nhu cầu dựa trên bằng chứng, tách vấn đề khỏi giải pháp và nối nhu cầu với user story có khả năng truy vết.
- [The Scrum Guide 2020: Product Backlog](https://scrumguides.org/scrum-guide.html#product-backlog): Tra cứu Product Goal, Product Backlog và hoạt động làm rõ các hạng mục khi chuyển quyết định sản phẩm thành công việc. Scrum Guide không quy định nhóm bắt buộc phải viết PRD hoặc dùng một mẫu PRD cụ thể.
