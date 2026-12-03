# Quy trình chuyển cấp (Escalation Process)

Trong quản trị rủi ro an toàn thông tin, không phải vấn đề nào cũng có thể được giải quyết ở cấp đang trực tiếp xử lý. Một lỗ hổng nghiêm trọng, rủi ro vượt khẩu vị, sự cố ảnh hưởng nhiều dịch vụ, hành động khắc phục quá hạn hoặc bất đồng về việc chấp nhận rủi ro có thể cần quyết định từ cấp quản lý cao hơn hoặc một chức năng chuyên môn khác. **Quy trình chuyển cấp (escalation process)** xác định khi nào cần đưa vấn đề lên cấp có thẩm quyền, thông tin nào phải được chuyển giao, ai tiếp nhận và quyết định cần được đưa ra trong thời gian nào.

Chuyển cấp giúp tổ chức xử lý vấn đề đúng mức độ và đúng thẩm quyền. Nó hỗ trợ đưa ra quyết định kịp thời, huy động nguồn lực, giải quyết xung đột ưu tiên, kiểm soát tác động và bảo đảm rủi ro không bị giữ lại ở một cấp không đủ quyền quyết định. Chuyển cấp cũng tạo ra dấu vết quản trị để chứng minh vấn đề đã được nhận diện, báo cáo, xem xét và xử lý.

Trong module **SECURITY_GOVERNANCE_RISK**, quy trình này liên kết với đánh giá rủi ro, khẩu vị rủi ro, quyết định ứng phó, theo dõi rủi ro còn lại, trách nhiệm quản lý và bằng chứng kiểm toán. Một quy trình hiệu quả phải nêu rõ tiêu chí kích hoạt, tuyến báo cáo, thời hạn phản hồi, quyền quyết định, cơ chế khẩn cấp và cách theo dõi đến khi vấn đề được giải quyết hoặc chấp nhận đúng thẩm quyền.

## 1. Chuyển cấp là gì và vì sao cần thiết?

**Chuyển cấp (escalation)** là việc đưa một vấn đề, rủi ro, sự cố hoặc quyết định chưa được giải quyết đến cấp quản lý hoặc chức năng có thẩm quyền, chuyên môn hay nguồn lực phù hợp hơn. Việc chuyển cấp có thể theo chiều quản lý từ nhóm vận hành lên quản lý bộ phận và lãnh đạo; theo chiều chức năng đến an toàn thông tin, pháp lý, quyền riêng tư, nhân sự hoặc quản trị rủi ro; hoặc đến cơ quan quản trị khi vấn đề vượt thẩm quyền điều hành.

Chuyển cấp không đồng nghĩa với việc chuyển toàn bộ trách nhiệm sang người nhận. Đơn vị phát hiện hoặc sở hữu vấn đề vẫn phải cung cấp thông tin, thực hiện các biện pháp trong phạm vi quyền hạn và theo dõi phần việc được giao. Cấp nhận chuyển cấp chịu trách nhiệm xem xét, ra quyết định hoặc điều phối đúng thẩm quyền. Chủ sở hữu rủi ro vẫn là người chịu trách nhiệm quản lý rủi ro trong phạm vi được giao, trừ khi trách nhiệm được chuyển giao chính thức.

Tổ chức cần chuyển cấp khi một hoặc nhiều điều kiện sau xuất hiện:

- Mức rủi ro vượt khẩu vị hoặc ngưỡng chấp nhận đã phê duyệt.
- Tác động tiềm tàng vượt quyền hạn hoặc nguồn lực của nhóm đang xử lý.
- Sự cố có phạm vi ảnh hưởng rộng, lan sang nhiều đơn vị hoặc đe dọa dịch vụ thiết yếu.
- Cần quyết định về pháp lý, hợp đồng, thông báo, quyền riêng tư hoặc truyền thông.
- Không thể xử lý đúng hạn, hành động khắc phục bị đình trệ hoặc vấn đề tái diễn.
- Có bất đồng về mức độ rủi ro, trách nhiệm, biện pháp hoặc thẩm quyền chấp nhận.
- Xuất hiện xung đột lợi ích, dấu hiệu gian lận, vi phạm nghiêm trọng hoặc hành vi cần điều tra độc lập.
- Cần nguồn lực, ngân sách, quyền truy cập hoặc quyết định nằm ngoài phạm vi của người đang phụ trách.

Nếu không có quy trình chuyển cấp rõ ràng, vấn đề có thể bị trì hoãn, giảm nhẹ mức độ, chuyển qua nhiều nhóm mà không có người chịu trách nhiệm hoặc được chấp nhận bởi người không đủ thẩm quyền.

## 2. Phân biệt chuyển cấp với thông báo và ứng phó sự cố

Các hoạt động này có liên quan nhưng phục vụ mục đích khác nhau:

| Hoạt động | Mục đích | Ví dụ |
|---|---|---|
| Thông báo (notification) | Chia sẻ thông tin để bên liên quan biết và phối hợp | Báo cho chủ sở hữu hệ thống rằng một lỗ hổng đã được phát hiện |
| Chuyển cấp (escalation) | Đưa vấn đề đến người có thẩm quyền hoặc năng lực cao hơn để quyết định hoặc điều phối | Báo cáo lỗ hổng vượt ngưỡng xử lý của nhóm vận hành đến lãnh đạo an toàn thông tin và chủ sở hữu rủi ro |
| Ứng phó sự cố (incident response) | Phát hiện, phân loại, ngăn chặn, điều tra, loại bỏ nguyên nhân và khôi phục sự cố | Cô lập máy chủ bị mã độc, bảo toàn bằng chứng và khôi phục dịch vụ |
| Quản lý rủi ro (risk management) | Nhận diện, đánh giá, xử lý, theo dõi và xem xét rủi ro | Đánh giá rủi ro còn lại sau khi áp dụng biện pháp kiểm soát |

Một sự cố có thể đồng thời kích hoạt ứng phó sự cố và chuyển cấp. Đội ứng phó thực hiện các bước kỹ thuật theo kế hoạch; người chỉ huy hoặc cấp quản lý nhận thông tin để quyết định huy động nguồn lực, phạm vi cô lập, ưu tiên dịch vụ, thông báo và quản lý khủng hoảng. Chuyển cấp không thay thế các hành động khẩn cấp đã được quy định trong kế hoạch ứng phó.

Không phải mọi thông báo đều cần chuyển cấp. Một vấn đề có thể được xử lý ở cấp hiện tại nếu nằm trong thẩm quyền, trong ngưỡng rủi ro và có thể hoàn thành đúng hạn. Tuy nhiên, nếu có điều kiện kích hoạt đã định nghĩa, người phát hiện phải chuyển cấp ngay cả khi họ cho rằng có thể tự xử lý; việc đánh giá thẩm quyền và mức độ ảnh hưởng cần được thực hiện theo quy trình.

## 3. Nguyên tắc thiết kế quy trình chuyển cấp

Quy trình cần dễ hiểu, dễ kích hoạt và có thể vận hành cả khi áp lực cao. Các nguyên tắc sau giúp tránh tình trạng chuyển cấp quá muộn hoặc chuyển cấp không đúng nơi:

- **Rõ điều kiện kích hoạt:** mô tả các ngưỡng, sự kiện và tình huống cần chuyển cấp bằng tiêu chí có thể nhận biết.
- **Đúng người, đúng thẩm quyền:** xác định người nhận theo loại vấn đề, mức độ nghiêm trọng và quyền quyết định.
- **Kịp thời:** quy định thời gian thông báo, xác nhận tiếp nhận, quyết định và cập nhật tiến độ theo mức độ.
- **Thông tin đủ dùng:** cung cấp sự kiện, tác động, phạm vi, hành động đã thực hiện, điểm chưa rõ và quyết định cần có.
- **Liên tục trách nhiệm:** giữ rõ chủ sở hữu vấn đề, người điều phối và người thực hiện hành động sau chuyển cấp.
- **Có thể leo thang tiếp:** nếu cấp nhận không phản hồi hoặc không đủ thẩm quyền, phải có tuyến tiếp theo và người dự phòng.
- **Có bằng chứng:** ghi nhận thời điểm, người gửi, người nhận, quyết định, căn cứ và hành động.
- **Tương xứng với rủi ro:** vấn đề khẩn cấp cần kênh nhanh và người có thể quyết định ngay; vấn đề ít nghiêm trọng có thể theo quy trình thông thường.
- **Không tạo động cơ che giấu:** khuyến khích báo cáo sớm, xử lý công bằng và phân biệt sai sót thiện chí với hành vi cố ý vi phạm.

Chuyển cấp không nên phụ thuộc hoàn toàn vào cảm nhận của một cá nhân. Cần kết hợp tiêu chí định lượng, tiêu chí định tính và phán đoán chuyên môn, đồng thời cho phép chuyển cấp thận trọng khi chưa đủ thông tin nhưng hậu quả tiềm tàng lớn.

## 4. Các loại chuyển cấp

Một vấn đề có thể cần nhiều hình thức chuyển cấp cùng lúc.

### Chuyển cấp theo cấp quản lý

Vấn đề được đưa từ người thực hiện lên trưởng nhóm, quản lý bộ phận, lãnh đạo điều hành và cơ quan quản trị theo ngưỡng thẩm quyền. Hình thức này phù hợp khi cần quyết định ưu tiên, ngân sách, chấp nhận rủi ro hoặc xử lý xung đột giữa các đơn vị.

Ví dụ, nhóm vận hành không thể vá một hệ thống trọng yếu trong thời hạn yêu cầu vì việc vá có thể làm gián đoạn dịch vụ. Chủ sở hữu hệ thống cần chuyển cấp cho quản lý dịch vụ và chủ sở hữu rủi ro để quyết định phương án giảm thiểu tạm thời, thời điểm bảo trì và mức rủi ro còn lại. Nếu rủi ro vượt ngưỡng, quyết định cần được đưa lên cấp có thẩm quyền cao hơn.

### Chuyển cấp theo chức năng

Vấn đề được chuyển đến đơn vị có chuyên môn hoặc trách nhiệm chuyên biệt, chẳng hạn an toàn thông tin, quản trị rủi ro, pháp lý, quyền riêng tư, tuân thủ, nhân sự, mua sắm hoặc truyền thông.

Ví dụ, nghi ngờ dữ liệu cá nhân bị truy cập trái phép cần được chuyển đến nhóm ứng phó sự cố, chức năng quyền riêng tư và pháp lý để đánh giá phạm vi, nghĩa vụ thông báo và cách bảo toàn bằng chứng. Chuyển cấp theo chức năng có thể diễn ra song song với tuyến quản lý.

### Chuyển cấp theo mức độ nghiêm trọng

Mức độ càng cao thì phạm vi người nhận, tốc độ phản hồi và cấp quyết định càng rộng. Vấn đề nghiêm trọng có thể cần báo cáo trực tiếp cho người chỉ huy sự cố, lãnh đạo điều hành hoặc cơ quan quản trị mà không chờ đi qua đầy đủ các cấp trung gian.

### Chuyển cấp theo thời gian

Nếu người nhận không xác nhận, không đưa ra quyết định hoặc hành động không hoàn thành trong thời hạn, vấn đề tự động được đưa lên cấp tiếp theo. Cơ chế này giúp tránh tình trạng một yêu cầu bị treo trong hộp thư hoặc danh sách công việc mà không ai xử lý.

### Chuyển cấp theo sự kiện

Một số sự kiện cần kích hoạt chuyển cấp ngay, bất kể điểm số đánh giá ban đầu. Ví dụ: dấu hiệu xâm nhập vào hệ thống trọng yếu, nghi ngờ rò rỉ dữ liệu nhạy cảm, mất kiểm soát tài khoản quản trị, hành vi phá hoại, nguy cơ đối với an toàn con người hoặc yêu cầu khẩn cấp từ cơ quan có thẩm quyền.

## 5. Xác định điều kiện kích hoạt và ngưỡng chuyển cấp

Điều kiện kích hoạt cần phản ánh khẩu vị rủi ro, tác động và phân cấp quyền quyết định của tổ chức. Không có một ngưỡng số điểm hay thời gian chung phù hợp với mọi tổ chức. Mỗi đơn vị cần định nghĩa tiêu chí theo loại tài sản, dịch vụ, nghĩa vụ và khả năng ứng phó.

### Các nhóm tiêu chí

Có thể tổ chức tiêu chí theo những nhóm sau:

| Nhóm tiêu chí | Dấu hiệu kích hoạt có thể áp dụng |
|---|---|
| Mức rủi ro | Rủi ro còn lại vượt ngưỡng; điểm rủi ro tăng nhanh; nhiều rủi ro trung bình kết hợp tạo tác động lớn |
| Tác động kinh doanh | Dịch vụ thiết yếu bị gián đoạn; thời gian phục hồi dự kiến vượt mục tiêu; nhiều đơn vị hoặc khách hàng bị ảnh hưởng |
| Dữ liệu và quyền riêng tư | Dữ liệu nhạy cảm có thể bị lộ, sửa, mất hoặc truy cập trái phép; chưa xác định được phạm vi ảnh hưởng |
| An toàn thông tin | Dấu hiệu xâm nhập, mã độc lan rộng, tài khoản đặc quyền bị chiếm hoặc kiểm soát trọng yếu bị vô hiệu hóa |
| Pháp lý và hợp đồng | Có khả năng phát sinh nghĩa vụ thông báo, vi phạm hợp đồng, yêu cầu bảo toàn bằng chứng hoặc báo cáo cơ quan có thẩm quyền |
| Kiểm soát và tuân thủ | Kiểm soát trọng yếu thất bại; phát hiện nghiêm trọng lặp lại; ngoại lệ hết hạn hoặc hành động khắc phục quá hạn |
| Nguồn lực và thẩm quyền | Cần ngân sách, quyền truy cập, nhân sự hoặc quyết định vượt phạm vi người phụ trách |
| Đạo đức và xung đột | Nghi ngờ gian lận, hành vi cố ý vi phạm, xung đột lợi ích hoặc nguy cơ can thiệp vào điều tra |

### Ví dụ thang mức độ

Tổ chức có thể xây dựng thang bốn mức để xác định tốc độ và cấp báo cáo. Bảng dưới đây chỉ là ví dụ; cần điều chỉnh theo khẩu vị rủi ro và mô hình vận hành thực tế.

| Mức | Mô tả tham khảo | Hướng chuyển cấp |
|---|---|---|
| Mức 1 – Thấp | Phạm vi hẹp, tác động nhỏ, có thể xử lý theo quy trình thường lệ và trong thẩm quyền nhóm | Trưởng nhóm hoặc chủ sở hữu kiểm soát theo dõi |
| Mức 2 – Trung bình | Ảnh hưởng một đơn vị hoặc tài sản quan trọng ở mức giới hạn; cần phối hợp hoặc có nguy cơ trễ hạn | Quản lý bộ phận và chức năng chuyên môn liên quan |
| Mức 3 – Cao | Có thể ảnh hưởng dịch vụ trọng yếu, dữ liệu nhạy cảm, nghĩa vụ hoặc vượt ngưỡng rủi ro; cần quyết định liên đơn vị | Lãnh đạo phụ trách, chủ sở hữu rủi ro, an toàn thông tin và các chức năng cần thiết |
| Mức 4 – Nghiêm trọng/Khẩn cấp | Sự cố đang diễn ra hoặc có khả năng gây tác động lớn, lan rộng, pháp lý hoặc an toàn con người | Người chỉ huy sự cố, lãnh đạo điều hành và cơ quan quản trị theo kế hoạch khẩn cấp |

Không nên chỉ dựa vào một điểm tổng. Một sự cố có tác động rất nghiêm trọng đến dữ liệu nhạy cảm hoặc an toàn con người có thể cần chuyển cấp mức cao ngay cả khi xác suất chưa rõ. Khi chưa đủ dữ liệu, cần ghi rõ mức độ bất định và áp dụng nguyên tắc thận trọng tương xứng với hậu quả tiềm tàng.

## 6. Thời hạn phản hồi và cơ chế leo thang tiếp

Mỗi mức độ cần có thời hạn rõ cho các bước: gửi thông báo, xác nhận tiếp nhận, đánh giá ban đầu, quyết định, cập nhật và hoàn thành hành động. Thời hạn phải phản ánh tốc độ diễn biến của rủi ro. Sự cố đang diễn ra có thể cần liên lạc ngay qua kênh khẩn cấp; một ngoại lệ chính sách ít cấp bách có thể được xử lý theo thời hạn làm việc đã quy định.

Một bảng thời hạn mẫu có thể được xây dựng như sau:

| Mức độ | Xác nhận tiếp nhận | Đánh giá/điều phối ban đầu | Cập nhật |
|---|---|---|---|
| Thấp | Theo thời hạn xử lý công việc thông thường | Trong chu kỳ quản lý đã thống nhất | Theo lịch hoặc khi có thay đổi |
| Trung bình | Trong thời hạn phản hồi nội bộ đã quy định | Trong ngày làm việc hoặc theo SLA của quy trình | Khi có thay đổi đáng kể và theo mốc đã hẹn |
| Cao | Ưu tiên ngay trong ca làm việc hoặc theo SLA nghiêm ngặt hơn | Sớm nhất có thể, có thể cần họp điều phối khẩn | Theo chu kỳ ngắn do người điều phối ấn định |
| Nghiêm trọng/Khẩn cấp | Ngay lập tức qua kênh khẩn cấp | Kích hoạt cơ chế chỉ huy và xử lý khẩn cấp | Liên tục hoặc theo nhịp cập nhật của chỉ huy sự cố |

Các mô tả trên không phải cam kết thời gian chung. Tổ chức cần điền số phút, giờ hoặc ngày cụ thể, xác định múi giờ và ngày làm việc, người trực ngoài giờ, kênh liên lạc dự phòng và trường hợp phải báo cáo ngay mà không chờ xác nhận bằng văn bản.

### Khi người nhận không phản hồi

Quy trình cần nêu rõ:

1. Người gửi xác nhận đã dùng đúng kênh và đúng thông tin liên hệ.
2. Nếu quá thời hạn xác nhận, gửi nhắc qua kênh thứ hai và liên hệ người dự phòng.
3. Nếu vẫn không có phản hồi, chuyển đến cấp tiếp theo theo danh bạ leo thang.
4. Ghi lại các lần liên hệ, thời điểm, người nhận và tác động của việc chậm phản hồi.
5. Với tình huống khẩn cấp, tiếp tục hành động bảo vệ trong phạm vi quyền hạn và kích hoạt tuyến trực hoặc chỉ huy sự cố, không chờ hết các bước nhắc thông thường.

Nếu người nhận không có thẩm quyền quyết định, họ phải chuyển tiếp đến đúng cấp và thông báo cho người gửi. Việc chuyển tiếp không làm mất dấu vết trách nhiệm hoặc làm khởi động lại thời hạn nếu quy trình quy định thời hạn tổng thể.

## 7. Tuyến báo cáo và quyền quyết định

Danh bạ chuyển cấp cần xác định vai trò, trách nhiệm, người thay thế và quyền quyết định. Cơ cấu cụ thể khác nhau giữa các tổ chức, nhưng có thể tham khảo cách phân công sau:

| Vai trò | Trách nhiệm khi nhận chuyển cấp |
|---|---|
| Trưởng nhóm/người vận hành | Xác nhận vấn đề, thực hiện kiểm soát ban đầu, thu thập thông tin và chuyển cấp khi vượt thẩm quyền |
| Chủ sở hữu tài sản/dịch vụ | Đánh giá ảnh hưởng đến tài sản và hoạt động, quyết định trong phạm vi được giao, phối hợp xử lý |
| Chủ sở hữu rủi ro | Xác nhận kịch bản, đánh giá rủi ro, đề xuất ứng phó và theo dõi rủi ro còn lại |
| Bộ phận an toàn thông tin | Đánh giá tác động kỹ thuật, hướng dẫn kiểm soát, điều phối hoặc hỗ trợ ứng phó theo phân công |
| Chức năng quản trị rủi ro | Kiểm tra tiêu chí, theo dõi ngưỡng, tổng hợp và báo cáo vấn đề vượt khẩu vị |
| Pháp lý/tuân thủ/quyền riêng tư | Đánh giá nghĩa vụ, hợp đồng, quyền riêng tư và yêu cầu thông báo |
| Lãnh đạo điều hành | Quyết định ưu tiên liên đơn vị, huy động nguồn lực và chấp nhận rủi ro trong thẩm quyền |
| Cơ quan quản trị/ủy ban rủi ro hoặc kiểm toán | Giám sát rủi ro trọng yếu, xem xét vấn đề vượt thẩm quyền điều hành và yêu cầu giải trình |
| Người chỉ huy sự cố/nhóm quản lý khủng hoảng | Điều phối ứng phó khẩn cấp, xác định nhịp cập nhật và đưa ra quyết định theo kế hoạch đã phê duyệt |

Quyền quyết định cần được phân biệt rõ:

- Ai có quyền kích hoạt quy trình ứng phó hoặc tuyên bố tình trạng khẩn cấp?
- Ai có quyền cô lập hệ thống, khóa tài khoản hoặc dừng dịch vụ?
- Ai phê duyệt ngân sách khẩn cấp và huy động nhân sự?
- Ai có quyền chấp nhận rủi ro còn lại theo từng mức?
- Ai quyết định thông báo khách hàng, đối tác, cơ quan quản lý hoặc công chúng sau khi tham vấn pháp lý?
- Ai có quyền yêu cầu đánh giá độc lập hoặc điều tra khi có xung đột lợi ích?

Kiểm toán nội bộ có thể đánh giá độc lập tính phù hợp của quy trình và bằng chứng, nhưng không thay ban điều hành xử lý sự cố hoặc chấp nhận rủi ro. Cơ quan quản trị thực hiện giám sát theo thẩm quyền; không nên đưa mọi quyết định vận hành thường ngày lên hội đồng nếu cấp điều hành đã có quyền rõ ràng.

## 8. Thông tin cần có trong một yêu cầu chuyển cấp

Thông tin chuyển cấp cần đủ ngắn để người nhận nhanh chóng hiểu vấn đề, nhưng đủ rõ để đưa ra quyết định. Không nên đợi hoàn tất điều tra mới báo cáo khi có dấu hiệu nghiêm trọng; có thể gửi đánh giá ban đầu và cập nhật khi có thông tin mới.

Một yêu cầu chuyển cấp nên bao gồm:

1. **Mã và thời điểm:** mã vấn đề/sự cố/rủi ro, thời điểm phát hiện và thời điểm gửi.
2. **Người báo cáo và đầu mối:** tên vai trò, đơn vị, cách liên hệ và người điều phối hiện tại.
3. **Tóm tắt:** điều gì đã xảy ra hoặc có thể xảy ra, trạng thái hiện tại và mức độ sơ bộ.
4. **Phạm vi:** tài sản, hệ thống, dữ liệu, dịch vụ, địa điểm và bên liên quan bị ảnh hưởng hoặc có nguy cơ.
5. **Tác động:** ảnh hưởng đã xác nhận, tác động tiềm tàng và nghĩa vụ có thể phát sinh.
6. **Bằng chứng:** nguồn log, cảnh báo, hồ sơ, quan sát, giả định và giới hạn thông tin.
7. **Hành động đã thực hiện:** biện pháp bảo vệ, cô lập, khắc phục tạm thời và kết quả.
8. **Điểm chưa rõ:** dữ liệu cần xác minh, mức độ bất định và rủi ro nếu chờ thêm.
9. **Quyết định cần có:** yêu cầu cụ thể như phê duyệt dừng dịch vụ, huy động nguồn lực, chấp nhận rủi ro hoặc chỉ định người chỉ huy.
10. **Thời hạn:** thời điểm cần quyết định và lý do cấp bách.

Thông tin nhạy cảm phải được gửi qua kênh được phê duyệt, giới hạn người nhận và bảo vệ theo phân loại dữ liệu. Không gửi mật khẩu, khóa bí mật hoặc dữ liệu cá nhân vượt quá nhu cầu qua kênh không an toàn.

## 9. Quy trình chuyển cấp từ phát hiện đến đóng vấn đề

Quy trình có thể được tổ chức thành các bước sau:

### Bước 1: Phát hiện và ghi nhận

Người dùng, hệ thống giám sát, kiểm toán, nhà cung cấp hoặc đơn vị vận hành phát hiện dấu hiệu rủi ro, sự cố, vi phạm hoặc hành động quá hạn. Người phát hiện ghi nhận thời điểm, nguồn thông tin, tài sản liên quan và trạng thái ban đầu.

### Bước 2: Đánh giá sơ bộ và áp dụng biện pháp tức thời

Đánh giá phạm vi, tác động tiềm tàng, mức độ khẩn cấp và điều kiện kích hoạt. Thực hiện các hành động bảo vệ trong phạm vi quyền hạn, chẳng hạn cô lập thiết bị, khóa tài khoản, bảo toàn nhật ký hoặc tạm dừng thay đổi. Không trì hoãn biện pháp khẩn cấp chỉ để hoàn thiện biểu mẫu.

### Bước 3: Xác định tuyến và cấp nhận

Đối chiếu tiêu chí chuyển cấp, xác định người nhận chính, người dự phòng, chức năng cần tham gia và kênh liên lạc. Nếu vấn đề liên quan nhiều lĩnh vực, có thể chuyển cấp đồng thời đến các chức năng phù hợp.

### Bước 4: Gửi và xác nhận tiếp nhận

Gửi thông tin theo mẫu, xác nhận người nhận đã tiếp nhận và chỉ định người điều phối. Nếu không có phản hồi đúng hạn, kích hoạt cơ chế leo thang tiếp.

### Bước 5: Đánh giá và quyết định

Cấp nhận chuyển cấp xác minh thông tin, đánh giá rủi ro và xem xét các lựa chọn. Quyết định phải nêu người phê duyệt, căn cứ, điều kiện, phạm vi, thời hạn và hành động cần thực hiện. Nếu chưa đủ dữ liệu, cần xác định hành động tạm thời và thời điểm đánh giá lại.

### Bước 6: Thực hiện và cập nhật

Chủ sở hữu hành động triển khai biện pháp, cập nhật tiến độ và cung cấp bằng chứng. Người điều phối theo dõi phụ thuộc, vấn đề mới và thay đổi mức độ. Nếu tác động tăng hoặc thời hạn không đáp ứng, vấn đề được chuyển cấp tiếp.

### Bước 7: Xác minh và đóng

Xác minh hành động đã hoàn thành, rủi ro còn lại đã được đánh giá và quyết định chấp nhận hoặc xử lý đã được thực hiện đúng thẩm quyền. Chỉ đóng khi có tiêu chí đóng rõ ràng và bằng chứng. Nếu vấn đề vẫn tồn tại nhưng được chấp nhận, hồ sơ phải thể hiện trạng thái chấp nhận, thời hạn và điều kiện giám sát thay vì ghi như đã loại bỏ rủi ro.

```mermaid
flowchart TD
    A[Phát hiện vấn đề hoặc rủi ro] --> B[Ghi nhận và đánh giá sơ bộ]
    B --> C[Áp dụng biện pháp bảo vệ tức thời nếu cần]
    C --> D{Có điều kiện chuyển cấp?}
    D -->|Không| E[Xử lý trong thẩm quyền và theo dõi]
    E --> F{Đã giải quyết đúng tiêu chí?}
    F -->|Có| G[Đóng và lưu bằng chứng]
    F -->|Không| H[Đánh giá lại ngưỡng và chuyển cấp]
    D -->|Có| I[Xác định người nhận và tuyến báo cáo]
    I --> J[Gửi thông tin và xác nhận tiếp nhận]
    J --> K{Có phản hồi đúng hạn?}
    K -->|Không| L[Chuyển cấp tiếp theo hoặc người dự phòng]
    L --> J
    K -->|Có| M[Đánh giá và ra quyết định]
    M --> N[Phân công hành động và thời hạn]
    N --> O[Thực hiện, cập nhật và xác minh]
    O --> P{Rủi ro đã được xử lý hoặc chấp nhận đúng thẩm quyền?}
    P -->|Không| H
    P -->|Có| G
```

## 10. Chuyển cấp rủi ro, sự cố và phát hiện kiểm toán

Các loại vấn đề cần chuyển cấp có điểm khác nhau về mục tiêu và cách xử lý.

### Rủi ro vượt khẩu vị

Khi đánh giá cho thấy rủi ro còn lại vượt ngưỡng, chủ sở hữu rủi ro phải báo cáo đến cấp có quyền quyết định. Hồ sơ cần nêu kịch bản, mức rủi ro, kiểm soát hiện tại, phương án xử lý, thời hạn và quyết định cần có. Không được xem việc gửi báo cáo là đã được chấp nhận rủi ro; cần có quyết định rõ ràng từ đúng cấp.

### Sự cố an toàn thông tin

Sự cố cần được chuyển theo mức độ, phạm vi và tác động. Đối với sự cố nghiêm trọng, phải kích hoạt kênh khẩn cấp, chỉ huy sự cố và các chức năng liên quan. Cần phân biệt thông tin đã xác nhận với giả thuyết; cập nhật khi phạm vi hoặc hậu quả thay đổi. Nghĩa vụ thông báo bên ngoài phải được xác định bởi người có thẩm quyền sau khi tham vấn pháp lý và chức năng liên quan.

### Phát hiện kiểm toán hoặc vi phạm kiểm soát

Phát hiện nghiêm trọng, tái diễn, không được khắc phục hoặc có dấu hiệu quản lý không phù hợp cần được chuyển đến cấp giám sát. Đơn vị được kiểm toán vẫn chịu trách nhiệm thực hiện hành động. Kiểm toán nội bộ theo dõi, xác minh và báo cáo tình trạng, không tiếp quản việc khắc phục.

### Ngoại lệ và quyết định chấp nhận rủi ro

Ngoại lệ cần được chuyển đến người có thẩm quyền theo mức rủi ro, thời hạn và phạm vi. Nếu ngoại lệ hết hạn, điều kiện không còn đúng hoặc biện pháp bù trừ thất bại, phải chuyển cấp lại. Người tư vấn hoặc người vận hành kiểm soát không mặc nhiên có quyền chấp nhận rủi ro thay chủ sở hữu và cấp phê duyệt.

## 11. Chuyển cấp trong tình huống khẩn cấp và ngoài giờ

Quy trình khẩn cấp cần hoạt động khi nhân sự chủ chốt không có mặt, hệ thống liên lạc chính bị gián đoạn hoặc sự cố xảy ra ngoài giờ. Tổ chức cần duy trì danh bạ trực, người thay thế, kênh liên lạc dự phòng và quyền kích hoạt đã được phê duyệt.

Những nội dung cần chuẩn bị:

- Số liên hệ và kênh khẩn cấp của người chỉ huy, an toàn thông tin, công nghệ, pháp lý, quyền riêng tư và lãnh đạo.
- Người thay thế khi người nhận chính không thể liên lạc.
- Điều kiện kích hoạt trực ngoài giờ và cơ chế xác nhận danh tính người gọi.
- Quyền thực hiện biện pháp khẩn cấp như cô lập hệ thống, khóa tài khoản hoặc tạm dừng dịch vụ.
- Kênh liên lạc thay thế khi email, chat hoặc mạng nội bộ không hoạt động.
- Quy trình ghi nhận quyết định bằng lời nói và hoàn thiện hồ sơ sau khi tình huống ổn định.
- Cơ chế bàn giao giữa các ca trực và lưu giữ dòng thời gian sự kiện.

Trong tình huống có nguy cơ tức thời, người được phân quyền có thể thực hiện hành động bảo vệ đã được cho phép trước, sau đó thông báo và hoàn thiện phê duyệt theo cơ chế hậu kiểm nếu quy định cho phép. Các quyền khẩn cấp cần được giới hạn phạm vi và rà soát sau sử dụng để tránh biến thành quyền thường trực.

Nếu có nguy cơ đối với an toàn con người, cần ưu tiên bảo vệ con người và tuân theo kế hoạch khẩn cấp tương ứng. Không nên trì hoãn hành động cần thiết để chờ một quy trình hành chính thông thường.

## 12. Truyền thông và phối hợp các bên liên quan

Chuyển cấp thường liên quan nhiều đơn vị, vì vậy cần có một đầu mối điều phối để thống nhất thông tin và tránh yêu cầu mâu thuẫn. Người điều phối có thể là người chỉ huy sự cố, chủ sở hữu vấn đề hoặc vai trò được chỉ định theo mức độ.

Kế hoạch truyền thông cần xác định:

- Nhóm nội bộ cần biết theo vai trò và mức độ ảnh hưởng.
- Người có quyền phát ngôn và phê duyệt nội dung.
- Thông tin nào có thể chia sẻ, thông tin nào cần hạn chế.
- Tần suất cập nhật và kênh liên lạc.
- Cách xử lý câu hỏi từ khách hàng, đối tác, truyền thông và cơ quan có thẩm quyền.
- Cách lưu bản thông báo, người phê duyệt, thời điểm gửi và danh sách người nhận.

Không nên gửi thông tin chưa xác minh như kết luận cuối cùng. Cập nhật ban đầu có thể nêu những gì đã biết, những gì đang được điều tra, biện pháp đã thực hiện và thời điểm cập nhật tiếp theo. Nếu phát sinh nghĩa vụ thông báo theo pháp luật hoặc hợp đồng, chức năng pháp lý và quyền riêng tư cần xác định yêu cầu, thời hạn và nội dung theo quy định áp dụng.

## 13. Ví dụ thực hành: lỗ hổng nghiêm trọng trên hệ thống xử lý thanh toán

Giả sử nhóm vận hành phát hiện một lỗ hổng nghiêm trọng trên máy chủ xử lý thanh toán. Máy chủ có kết nối với hệ thống giao dịch và lưu một phần dữ liệu nhạy cảm. Bản vá đã có nhưng áp dụng ngay có thể làm gián đoạn dịch vụ trong giờ cao điểm.

### Phát hiện và đánh giá ban đầu

Nhóm vận hành ghi nhận tài sản, phiên bản, nguồn cảnh báo, khả năng bị khai thác, kết nối mạng, dữ liệu liên quan và biện pháp hiện tại. Nhóm xác minh lỗ hổng có ảnh hưởng đến cấu hình đang sử dụng hay không, đồng thời kiểm tra dấu hiệu khai thác. Do hệ thống trọng yếu và tác động tiềm tàng cao, vấn đề được xếp mức cần chuyển cấp.

### Chuyển cấp theo chức năng và cấp quản lý

Nhóm báo cáo đồng thời cho chủ sở hữu dịch vụ, chủ sở hữu rủi ro, an toàn thông tin và quản lý vận hành. Nếu có dấu hiệu khai thác, nhóm kích hoạt quy trình ứng phó sự cố và thông báo người chỉ huy. Pháp lý hoặc tuân thủ được tham vấn nếu có khả năng ảnh hưởng nghĩa vụ hoặc dữ liệu khách hàng.

### Quyết định và hành động

Các bên xem xét phương án vá ngay, cô lập một phần, giới hạn truy cập, áp dụng biện pháp giảm thiểu tạm thời hoặc chuyển lưu lượng sang môi trường dự phòng. Quyết định cần đánh giá rủi ro của cả hai lựa chọn: tiếp tục vận hành khi chưa vá và triển khai thay đổi có thể gây gián đoạn. Người có thẩm quyền phê duyệt phương án, thời gian, điều kiện dừng và phương án quay lui.

### Theo dõi và đóng vấn đề

Đội kỹ thuật triển khai biện pháp, kiểm tra khả năng khai thác, giám sát dấu hiệu bất thường và xác minh dịch vụ hoạt động ổn định. Chủ sở hữu rủi ro cập nhật mức rủi ro còn lại. Nếu không thể vá ngay, ngoại lệ phải có thời hạn, biện pháp bù trừ, người phê duyệt và ngày xem xét lại. Vấn đề chỉ được đóng khi có bằng chứng về xử lý hoặc quyết định chấp nhận hợp lệ cùng cơ chế giám sát.

Ví dụ cho thấy chuyển cấp giúp cân bằng giữa an toàn thông tin và tính liên tục của dịch vụ. Quyết định không chỉ thuộc nhóm kỹ thuật vì có thể liên quan đến khách hàng, doanh thu, nghĩa vụ và khẩu vị rủi ro của tổ chức.

## 14. Ví dụ thực hành: hành động khắc phục kiểm toán bị quá hạn

Giả sử kiểm toán nội bộ phát hiện nhiều tài khoản đặc quyền không được rà soát đúng kỳ. Ban điều hành đã thống nhất hành động khắc phục trong 60 ngày, nhưng đến hạn đơn vị phụ trách chưa hoàn thành do thiếu danh mục tài khoản và nhân sự.

Chủ sở hữu hành động cần cập nhật nguyên nhân, phạm vi còn tồn tại, rủi ro trong thời gian chờ và thời hạn mới đề xuất. Nếu vấn đề ảnh hưởng hệ thống trọng yếu hoặc đã quá hạn theo tiêu chí, người điều phối chuyển cấp đến quản lý đơn vị, chủ sở hữu rủi ro và chức năng quản trị rủi ro. Cấp quản lý quyết định bổ sung nguồn lực, thu hẹp phạm vi triển khai theo thứ tự ưu tiên hoặc áp dụng biện pháp bù trừ.

Nếu hành động tiếp tục quá hạn hoặc rủi ro vượt ngưỡng, vấn đề được báo cáo đến lãnh đạo điều hành hoặc ủy ban có thẩm quyền. Kiểm toán nội bộ theo dõi và báo cáo tình trạng, đồng thời xác minh bằng chứng khi đơn vị thông báo hoàn thành. Việc gia hạn cần có lý do, người phê duyệt, biện pháp tạm thời và ngày đánh giá lại; không nên tự động đóng phát hiện chỉ vì đã có lịch mới.

## 15. Bằng chứng và hồ sơ chuyển cấp

Hồ sơ chuyển cấp cần cho phép tái dựng diễn biến và xác định ai đã biết, ai quyết định, quyết định dựa trên thông tin nào và hành động nào đã được thực hiện. Tùy loại vấn đề, hồ sơ có thể gồm:

- Chính sách, tiêu chí, ma trận mức độ và danh bạ chuyển cấp đã được phê duyệt.
- Bản ghi phát hiện, mã rủi ro hoặc mã sự cố và thời điểm nhận biết.
- Thông báo, xác nhận tiếp nhận, nhật ký cuộc gọi và bàn giao giữa các ca.
- Đánh giá sơ bộ, phạm vi ảnh hưởng, bằng chứng kỹ thuật và giả định.
- Quyết định, người phê duyệt, căn cứ, điều kiện và thời hạn.
- Danh sách hành động, người phụ trách, trạng thái và lịch sử cập nhật.
- Hồ sơ tham vấn pháp lý, quyền riêng tư, tuân thủ hoặc nhà cung cấp khi phù hợp.
- Bằng chứng xử lý, xác minh hiệu lực, đánh giá rủi ro còn lại và quyết định đóng.
- Hồ sơ ngoại lệ, gia hạn, chấp nhận rủi ro và lịch đánh giá lại.

Thông tin cần được lưu trong hệ thống quản lý sự cố, rủi ro hoặc công việc được phê duyệt. Bản ghi phải có dấu thời gian, người tạo, lịch sử thay đổi và quyền truy cập phù hợp. Với sự cố cần điều tra, bằng chứng gốc phải được bảo toàn theo quy trình xử lý và chuỗi quản lý chứng cứ; không chỉnh sửa bản ghi gốc để làm đẹp báo cáo.

## 16. Chỉ số đánh giá hiệu quả quy trình chuyển cấp

Chỉ số giúp xác định quy trình có đưa vấn đề đến đúng người và đúng thời điểm hay không. Có thể theo dõi:

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Thời gian từ phát hiện đến chuyển cấp | Tốc độ báo cáo vấn đề sau khi nhận biết | Cần phân tích theo mức độ và loại vấn đề |
| Thời gian xác nhận tiếp nhận | Khả năng phản hồi của người nhận | Phân biệt giờ làm việc, ngoài giờ và kênh khẩn cấp |
| Tỷ lệ chuyển cấp đúng tuyến ngay lần đầu | Mức độ rõ ràng của tiêu chí và danh bạ | Tỷ lệ thấp có thể cho thấy định tuyến chưa rõ hoặc thông tin thiếu |
| Số vấn đề quá hạn chưa được chuyển cấp tiếp | Khoảng trống trong cơ chế leo thang theo thời gian | Cần xác định nguyên nhân và người chịu trách nhiệm |
| Tỷ lệ quyết định có đủ người phê duyệt theo thẩm quyền | Chất lượng governance và trách nhiệm giải trình | Kiểm tra hồ sơ, không chỉ dựa trên trạng thái hệ thống |
| Tỷ lệ hành động sau chuyển cấp hoàn thành đúng hạn | Hiệu quả triển khai quyết định | Phân tích theo chủ sở hữu và mức độ rủi ro |
| Số vấn đề tái diễn hoặc được chuyển cấp nhiều lần | Dấu hiệu nguyên nhân gốc chưa được xử lý | Cần xem xét thiết kế kiểm soát và nguồn lực |
| Tỷ lệ hồ sơ có đủ bằng chứng và dòng thời gian | Khả năng truy vết và kiểm toán | Kiểm tra mẫu về tính đầy đủ và độ tin cậy |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, phạm vi, tần suất, chủ sở hữu và ngưỡng hành động. Không nên dùng số lượng chuyển cấp thấp như một mục tiêu độc lập vì có thể tạo động cơ không báo cáo. Số lượng tăng trong một giai đoạn có thể phản ánh văn hóa báo cáo tốt hơn hoặc môi trường rủi ro xấu đi; cần xem xét cùng mức độ, thời gian xử lý và kết quả.

## 17. Những sai lầm thường gặp

- **Chờ điều tra xong mới chuyển cấp:** có thể làm mất thời gian phản ứng. Với vấn đề nghiêm trọng, hãy gửi đánh giá ban đầu và cập nhật sau.
- **Chuyển cấp mọi việc như nhau:** làm quá tải cấp quản lý và khiến vấn đề quan trọng khó được chú ý. Cần phân loại theo tiêu chí và mức độ.
- **Không có người nhận dự phòng:** vấn đề bị treo khi người nhận chính vắng mặt. Danh bạ cần có người thay thế và tuyến tiếp theo.
- **Không quy định thời hạn phản hồi:** người gửi không biết khi nào cần nhắc hoặc chuyển cấp tiếp.
- **Chuyển cấp nhưng không nêu quyết định cần có:** người nhận phải tự đoán yêu cầu và có thể không hành động đúng trọng tâm.
- **Cho rằng chuyển cấp đồng nghĩa chuyển trách nhiệm:** chủ sở hữu vấn đề vẫn cần thực hiện phần việc và theo dõi đến khi có quyết định, hành động rõ ràng.
- **Đóng vấn đề khi mới có cam kết:** cần bằng chứng xử lý hoặc quyết định chấp nhận rủi ro đúng thẩm quyền.
- **Không lưu dấu vết trao đổi khẩn cấp:** quyết định qua điện thoại hoặc kênh dự phòng cần được ghi nhận và hoàn thiện hồ sơ sau đó.
- **Không cập nhật tiêu chí sau sự cố:** các ngưỡng và tuyến báo cáo cần được điều chỉnh khi bài học cho thấy quy trình chưa phù hợp.

## 18. Rà soát và cải tiến quy trình chuyển cấp

Quy trình cần được rà soát định kỳ và sau các sự kiện quan trọng như sự cố nghiêm trọng, chuyển cấp sai tuyến, phản hồi chậm, thay đổi cơ cấu, thay đổi dịch vụ trọng yếu hoặc phát hiện kiểm toán. Việc rà soát nên xem xét:

- Tiêu chí kích hoạt có rõ và phản ánh khẩu vị rủi ro không?
- Danh bạ và người dự phòng có còn chính xác không?
- Người nhận có đủ quyền và nguồn lực để ra quyết định không?
- Thời hạn phản hồi có phù hợp với tốc độ diễn biến của vấn đề không?
- Kênh khẩn cấp có hoạt động khi hệ thống liên lạc chính bị gián đoạn không?
- Thông tin chuyển cấp có đủ để ra quyết định và bảo vệ bằng chứng không?
- Vấn đề có được theo dõi đến khi xử lý hoặc chấp nhận đúng thẩm quyền không?
- Có tình trạng chuyển cấp quá nhiều, quá ít hoặc lặp lại do nguyên nhân gốc chưa được xử lý không?

Tổ chức nên diễn tập các kịch bản khác nhau, chẳng hạn sự cố ngoài giờ, người nhận chính không liên lạc được, rủi ro vượt khẩu vị, nhà cung cấp gặp sự cố hoặc phát hiện kiểm toán quá hạn. Kết quả diễn tập cần ghi nhận thời gian thực tế, điểm nghẽn, quyết định bị chậm và hành động cải tiến có người phụ trách.

## 19. Cách xây dựng quy trình chuyển cấp trong tổ chức

Một quy trình có thể được xây dựng theo trình tự sau:

1. **Xác định phạm vi:** bao gồm rủi ro, sự cố, ngoại lệ, phát hiện kiểm toán và vấn đề tuân thủ nào.
2. **Xác định tiêu chí kích hoạt:** liên kết mức độ, tác động, khẩu vị rủi ro, thời hạn và sự kiện khẩn cấp.
3. **Thiết kế tuyến báo cáo:** xác định người nhận, người dự phòng, chức năng liên quan và cấp tiếp theo.
4. **Phân quyền quyết định:** quy định ai được kích hoạt ứng phó, dừng dịch vụ, huy động nguồn lực, chấp nhận rủi ro và phê duyệt truyền thông.
5. **Quy định thời hạn:** đặt thời gian gửi, xác nhận, đánh giá, quyết định, cập nhật và chuyển cấp tiếp.
6. **Chuẩn hóa thông tin:** xây dựng mẫu báo cáo ngắn, trường thông tin bắt buộc, kênh bảo mật và cách ghi nhận bằng chứng.
7. **Thiết lập cơ chế khẩn cấp:** duy trì trực, danh bạ dự phòng, kênh liên lạc thay thế và quyền hành động tức thời.
8. **Theo dõi đến khi đóng:** giao chủ sở hữu, hành động, thời hạn, tiêu chí xác minh và quyết định về rủi ro còn lại.
9. **Đo lường và diễn tập:** theo dõi thời gian, chất lượng định tuyến, quyết định và kết quả; cập nhật sau bài học.

Quy trình chuyển cấp có hiệu lực khi người phát hiện biết lúc nào phải báo cáo, người nhận biết mình cần quyết định điều gì và tổ chức có thể truy vết toàn bộ quá trình. Khi tiêu chí, tuyến báo cáo, thẩm quyền và thời hạn được xác định rõ, các vấn đề vượt khả năng xử lý tại chỗ sẽ được đưa đến đúng cấp, giảm nguy cơ trì hoãn và giúp lãnh đạo quản trị rủi ro an toàn thông tin một cách có trách nhiệm.
