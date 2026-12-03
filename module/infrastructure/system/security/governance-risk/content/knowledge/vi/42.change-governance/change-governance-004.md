# Emergency change

Một sự cố an ninh, lỗi nghiêm trọng hoặc nguy cơ gián đoạn dịch vụ có thể buộc tổ chức phải thay đổi hệ thống trong thời gian rất ngắn. Ví dụ, cần vô hiệu hóa một tài khoản bị xâm nhập, chặn một luồng kết nối gây rủi ro, áp dụng bản vá khẩn cấp, khôi phục cấu hình hoặc chuyển dịch vụ sang môi trường dự phòng. Nếu chờ toàn bộ quy trình thay đổi thông thường, tổ chức có thể phải chịu thêm thiệt hại. Tuy nhiên, thay đổi vội vàng mà không đánh giá tác động, kiểm soát quyền, kiểm thử và lưu bằng chứng cũng có thể gây mất dữ liệu, gián đoạn diện rộng hoặc tạo ra lỗ hổng mới.

**Emergency change (thay đổi khẩn cấp)** là thay đổi đối với hệ thống, ứng dụng, hạ tầng, cấu hình, dữ liệu hoặc quy trình cần được thực hiện nhanh để xử lý một tình huống có mức độ khẩn cấp đã được xác định. Thay đổi có thể nhằm khôi phục dịch vụ, hạn chế sự cố, giảm nguy cơ bị khai thác, bảo vệ dữ liệu hoặc đáp ứng yêu cầu có thời hạn rất ngắn. Quy trình khẩn cấp rút ngắn một số bước và thời gian chờ, nhưng vẫn phải duy trì các biện pháp kiểm soát phù hợp với rủi ro và thẩm quyền.

Trong module SECURITY_GOVERNANCE_RISK, quản trị thay đổi khẩn cấp kết nối việc nhận diện tài sản, đánh giá tác động, lựa chọn biện pháp ứng phó, kiểm soát vận hành và theo dõi rủi ro còn lại. Bài học tập trung vào cách xác định đúng trường hợp khẩn cấp, phê duyệt nhanh, triển khai an toàn, quay lui khi cần, rà soát sau thay đổi và lưu bằng chứng phục vụ quyết định, kiểm toán.

## 1. Emergency change là gì?

Emergency change là thay đổi không thể chờ lịch phê duyệt và triển khai thông thường vì sự chậm trễ có thể làm tăng đáng kể tác động đến an ninh, dữ liệu, hoạt động hoặc nghĩa vụ của tổ chức.

Các ví dụ thường gặp:

- Vô hiệu hóa tài khoản hoặc thông tin xác thực bị nghi ngờ đã bị xâm phạm.
- Chặn một kết nối hoặc luồng truy cập đang tạo nguy cơ tức thời.
- Áp dụng bản vá hoặc biện pháp giảm thiểu cho lỗ hổng đang bị khai thác hoặc có nguy cơ ảnh hưởng nghiêm trọng.
- Khôi phục cấu hình sau thay đổi gây gián đoạn dịch vụ trọng yếu.
- Chuyển tải sang môi trường dự phòng khi hệ thống chính không còn an toàn hoặc sẵn sàng.
- Thay đổi quy tắc bảo vệ để ngăn dữ liệu tiếp tục bị truy cập trái phép.
- Điều chỉnh cấu hình nhằm đáp ứng chỉ đạo khẩn cấp hoặc thời hạn bắt buộc đã được xác minh.
- Thu hồi quyền hoặc chứng thư bị lộ để hạn chế nguy cơ tiếp tục sử dụng.

Không phải mọi yêu cầu có nhãn gấp đều là emergency change. Một dự án chậm tiến độ, yêu cầu kinh doanh đến muộn hoặc mong muốn phát hành sớm không tự tạo ra tình trạng khẩn cấp. Cần có căn cứ cho thấy việc chờ quy trình thông thường làm tăng rủi ro hoặc gây hậu quả không thể chấp nhận.

Một emergency change cần xác định rõ:

1. Tình huống nào khiến thay đổi trở nên khẩn cấp?
2. Tài sản, dịch vụ, dữ liệu hoặc nghĩa vụ nào bị ảnh hưởng?
3. Nếu không thay đổi ngay, hậu quả có thể là gì?
4. Thay đổi dự kiến làm gì và có thể gây tác động phụ nào?
5. Ai có quyền phê duyệt và ai thực hiện?
6. Kiểm thử, giám sát và quay lui sẽ được thực hiện ra sao?
7. Bằng chứng nào cần lưu trước, trong và sau thay đổi?
8. Khi nào phải rà soát lại và xác nhận kết quả?

## 2. Phân biệt emergency change, urgent change và standard change

Phân loại đúng giúp tránh lạm dụng quy trình khẩn cấp và bảo đảm các thay đổi có đủ thời gian được chuẩn bị theo quy trình thông thường.

| Loại thay đổi | Đặc điểm | Cách quản lý |
|---|---|---|
| Standard change | Thay đổi lặp lại, rủi ro thấp, đã được đánh giá và phê duyệt trước theo mô hình chuẩn | Thực hiện theo quy trình, mẫu và giới hạn đã phê duyệt |
| Normal change | Thay đổi cần đánh giá, lập kế hoạch và phê duyệt theo chu kỳ thông thường | Đánh giá tác động, kiểm thử, phê duyệt và triển khai theo lịch |
| Urgent change | Cần ưu tiên xử lý sớm nhưng vẫn có đủ thời gian thực hiện phần lớn quy trình bình thường | Rút ngắn lịch xử lý, giữ các bước kiểm soát phù hợp |
| Emergency change | Không thể chờ quy trình bình thường vì chậm trễ có thể làm tăng đáng kể tác động hoặc rủi ro | Dùng luồng khẩn cấp, phê duyệt nhanh theo thẩm quyền và rà soát sau triển khai |

Tên gọi và định nghĩa có thể khác nhau giữa các tổ chức. Điều quan trọng là có tiêu chí phân loại nhất quán, không để người yêu cầu tự chọn nhãn mà không có xác minh.

### Ví dụ phân biệt

Một bản nâng cấp phần mềm được lên kế hoạch trong tháng tới là normal change. Nếu nhà cung cấp thông báo cần hoàn tất sớm hơn vì phiên bản cũ sắp hết hỗ trợ, đây có thể là urgent change nếu vẫn còn thời gian để đánh giá và kiểm thử bình thường. Nếu có bằng chứng lỗ hổng đang bị khai thác trên hệ thống trọng yếu và cần áp dụng biện pháp giảm thiểu ngay, tình huống có thể đáp ứng tiêu chí emergency change.

## 3. Emergency change khác với incident response như thế nào?

Ứng phó sự cố và thay đổi khẩn cấp thường liên quan chặt chẽ nhưng không phải cùng một hoạt động.

- **Incident response** tập trung phát hiện, phân loại, điều phối, ngăn chặn, loại bỏ nguyên nhân, khôi phục và rút kinh nghiệm từ sự cố.
- **Emergency change** quản lý một thay đổi cụ thể được thực hiện nhanh để hỗ trợ ứng phó, giảm thiểu rủi ro hoặc khôi phục dịch vụ.

Ví dụ, khi phát hiện tài khoản quản trị bị xâm nhập, nhóm ứng phó sự cố điều phối điều tra và đánh giá phạm vi. Một emergency change có thể được tạo để vô hiệu hóa tài khoản, thu hồi phiên hoặc xoay vòng thông tin xác thực. Quy trình ứng phó sự cố vẫn tiếp tục theo dõi phạm vi xâm nhập và ảnh hưởng; hồ sơ thay đổi ghi nhận hành động kỹ thuật, người phê duyệt, kết quả và tác động.

Một sự cố có thể cần nhiều emergency change. Ngược lại, emergency change cũng có thể xuất phát từ nguy cơ chưa trở thành sự cố, chẳng hạn cần giảm thiểu trước một thời điểm rủi ro đã được xác minh.

Không nên dùng hồ sơ thay đổi để thay thế hồ sơ sự cố. Hai hồ sơ cần liên kết bằng mã tham chiếu để có thể truy vết từ sự kiện đến quyết định, thay đổi và kết quả ứng phó.

## 4. Khi nào được kích hoạt quy trình khẩn cấp?

Tổ chức cần định nghĩa các điều kiện kích hoạt để người vận hành biết khi nào có thể dùng luồng khẩn cấp.

Các tình huống thường đủ căn cứ xem xét:

- Sự cố đang diễn ra hoặc có dấu hiệu đáng tin cậy về xâm phạm tài sản.
- Lỗ hổng nghiêm trọng có nguy cơ bị khai thác trong môi trường đang vận hành.
- Hệ thống trọng yếu ngừng hoạt động hoặc suy giảm vượt ngưỡng chịu đựng.
- Một cấu hình hoặc thay đổi hiện tại gây nguy cơ mất dữ liệu, truy cập trái phép hoặc lan rộng sự cố.
- Cần cô lập thành phần để bảo vệ hệ thống hoặc dữ liệu khác.
- Có yêu cầu khẩn cấp từ cơ quan có thẩm quyền hoặc nghĩa vụ đã được xác minh với thời hạn gần.
- Hạ tầng hoặc nhà cung cấp gặp sự cố đòi hỏi chuyển đổi để duy trì dịch vụ.
- Khóa, chứng thư hoặc thông tin xác thực có nguy cơ bị lộ và cần thu hồi nhanh.

Những lý do thường không đủ nếu đứng riêng:

- Muốn hoàn thành KPI dự án.
- Người yêu cầu gửi muộn.
- Đã đặt lịch phát hành nhưng chưa chuẩn bị đủ.
- Nhà cung cấp muốn thay đổi nhanh vì thuận tiện cho họ.
- Không muốn chờ cuộc họp phê duyệt định kỳ.
- Thay đổi đã bị trì hoãn do lập kế hoạch kém.

Nếu lý do chưa rõ, người tiếp nhận cần yêu cầu mô tả hậu quả của việc chờ đợi, căn cứ về mức độ khẩn cấp và phạm vi cần thay đổi. Không nên mặc định từ chối hoặc chấp thuận chỉ dựa trên nhãn do người yêu cầu chọn.

## 5. Nguyên tắc kiểm soát thay đổi khẩn cấp

Quy trình khẩn cấp cần nhanh nhưng có kiểm soát. Có thể áp dụng các nguyên tắc sau:

### 5.1. Tương xứng với rủi ro

Phạm vi đánh giá và phê duyệt cần tương xứng với mức độ tác động, độ phức tạp và khả năng đảo ngược. Thay đổi vô hiệu hóa một tài khoản có thể cần ít thủ tục hơn thay đổi định tuyến mạng diện rộng hoặc cấu trúc cơ sở dữ liệu.

### 5.2. Tối thiểu hóa phạm vi

Chỉ thay đổi thành phần cần thiết để xử lý tình huống. Tránh kết hợp nhiều cải tiến không liên quan vào cùng một emergency change vì làm tăng phạm vi và khó xác định nguyên nhân nếu có lỗi.

### 5.3. Có thẩm quyền rõ ràng

Người phê duyệt cần nằm trong ma trận thẩm quyền. Trong tình huống ngoài giờ, cần có người trực hoặc cơ chế phê duyệt dự phòng. Người thực hiện không được tự phê duyệt mọi thay đổi của chính mình nếu chính sách yêu cầu tách biệt.

### 5.4. Kiểm tra trước ở mức khả thi

Dù thời gian hạn chế, cần thực hiện các kiểm tra có thể làm mà không làm tăng nguy cơ. Có thể dùng môi trường tương đương, kiểm tra cú pháp, xem xét đồng cấp, xác minh cấu hình và thử nghiệm phạm vi nhỏ.

### 5.5. Có phương án quay lui hoặc giảm thiểu tác động

Trước khi triển khai, xác định cách khôi phục trạng thái trước, chuyển sang phương án thay thế hoặc giới hạn ảnh hưởng. Nếu không thể quay lui an toàn, cần ghi rõ và có phương án giảm thiểu khác.

### 5.6. Giám sát sau thay đổi

Theo dõi tình trạng dịch vụ, lỗi, cảnh báo, hiệu năng và các chỉ số rủi ro sau khi triển khai. Xác định ai trực tiếp nhận cảnh báo và điều kiện dừng hoặc quay lui.

### 5.7. Rà soát sau triển khai

Hoàn thiện hồ sơ, đánh giá kết quả, xác định tác động phụ và kiểm tra các kiểm soát tạm thời. Nếu thay đổi được phê duyệt theo cơ chế khẩn cấp cho phép ghi nhận sau hành động, phải thực hiện rà soát theo thời hạn đã quy định.

### 5.8. Không miễn trừ nghĩa vụ bắt buộc

Tính khẩn cấp không tự động miễn trừ nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bắt buộc. Nếu cần xử lý tình huống đặc biệt, phải xác minh cơ chế hợp lệ và chuyển đúng cấp có thẩm quyền.

## 6. Đánh giá rủi ro nhanh trước khi thay đổi

Đánh giá nhanh không có nghĩa là bỏ qua đánh giá. Mục tiêu là xác định những thông tin tối thiểu cần thiết để chọn hành động an toàn trong thời gian hạn chế.

Các câu hỏi trọng tâm:

- Tài sản và dịch vụ nào bị ảnh hưởng?
- Sự kiện hoặc nguy cơ nào đang diễn ra?
- Hậu quả nếu không thực hiện thay đổi là gì?
- Phạm vi thay đổi nhỏ nhất có thể đạt mục tiêu?
- Thay đổi có ảnh hưởng đến tính sẵn sàng, toàn vẹn hoặc bí mật không?
- Có dữ liệu nhạy cảm hoặc hệ thống trọng yếu liên quan không?
- Có phụ thuộc vào nhà cung cấp, hệ thống dùng chung hoặc dịch vụ khác không?
- Thay đổi có thể làm mất bằng chứng hoặc ảnh hưởng điều tra không?
- Có thể kiểm thử trước hoặc triển khai theo từng phần không?
- Có thể quay lui hoặc chuyển sang phương án khác không?
- Ai có thẩm quyền quyết định và ai cần được thông báo?

### Mẫu đánh giá nhanh

| Trường | Nội dung cần ghi |
|---|---|
| Change ID | Mã thay đổi duy nhất |
| Incident/Risk ID | Mã sự cố hoặc rủi ro liên quan |
| Lý do khẩn cấp | Sự kiện, nguy cơ và hậu quả nếu chờ |
| Tài sản/phạm vi | Hệ thống, môi trường, dữ liệu và đơn vị ảnh hưởng |
| Mục tiêu | Kết quả cần đạt |
| Mô tả thay đổi | Thành phần, cấu hình hoặc quy trình sẽ thay đổi |
| Tác động dự kiến | Ảnh hưởng đến dịch vụ, dữ liệu, bảo mật và phụ thuộc |
| Rủi ro triển khai | Lỗi, gián đoạn, mất dữ liệu hoặc tác động phụ |
| Kiểm thử | Kiểm tra trước và sau triển khai |
| Quay lui | Điều kiện, người thực hiện và phương án |
| Giám sát | Chỉ số, cảnh báo và thời gian theo dõi |
| Thẩm quyền | Người đề xuất, đánh giá và phê duyệt |
| Bằng chứng | Hồ sơ cần lưu và nơi lưu |

Nếu chưa thể thu thập đầy đủ dữ liệu, cần ghi rõ giả định và giới hạn. Với thay đổi có thể gây hậu quả nghiêm trọng hoặc khó đảo ngược, thiếu thông tin quan trọng có thể là lý do để chọn biện pháp tạm thời ít tác động hơn thay vì triển khai thay đổi rộng.

## 7. Phân loại mức độ khẩn cấp và mức độ rủi ro

Mức độ khẩn cấp và mức độ rủi ro của chính thay đổi là hai khái niệm khác nhau.

- **Mức độ khẩn cấp** cho biết việc trì hoãn có thể gây hậu quả nhanh đến đâu.
- **Mức rủi ro thay đổi** cho biết thay đổi có thể gây tác động gì khi triển khai.
- **Mức rủi ro hiện tại** cho biết nguy cơ mà tổ chức đang muốn xử lý.
- **Rủi ro còn lại** cho biết phần rủi ro còn tồn tại sau thay đổi và các kiểm soát liên quan.

Một tình huống có thể rất khẩn cấp nhưng thay đổi dự kiến có rủi ro triển khai thấp, ví dụ vô hiệu hóa một tài khoản đã xác định. Một tình huống khác cũng khẩn cấp nhưng thay đổi có rủi ro triển khai cao, ví dụ thay đổi cấu hình dùng chung cho nhiều dịch vụ. Khi đó cần chọn cách triển khai từng phần, tăng kiểm tra và chuẩn bị quay lui.

Có thể sử dụng ma trận định hướng:

| Khẩn cấp | Rủi ro triển khai | Cách xử lý gợi ý |
|---|---|---|
| Cao | Thấp | Phê duyệt nhanh, triển khai phạm vi hẹp, xác minh kết quả |
| Cao | Cao | Chọn biện pháp tạm thời ít tác động nếu có; cần người có thẩm quyền cao hơn, kiểm tra bổ sung và giám sát sát |
| Trung bình | Thấp | Xem xét luồng urgent hoặc normal rút gọn theo chính sách |
| Trung bình | Cao | Đánh giá kỹ phương án; không dùng nhãn khẩn cấp để bỏ qua kiểm thử |
| Thấp | Bất kỳ | Dùng quy trình thông thường hoặc quy trình chuẩn phù hợp |

Ma trận chỉ là công cụ định hướng. Chính sách của tổ chức phải quy định ngưỡng, thẩm quyền và điều kiện cụ thể.

## 8. Vai trò và trách nhiệm

Một emergency change thường cần phối hợp giữa nhóm vận hành, an ninh, chủ sở hữu dịch vụ và quản lý. Trách nhiệm cần rõ ngay cả khi thời gian xử lý rất ngắn.

| Vai trò | Trách nhiệm |
|---|---|
| Người yêu cầu | Mô tả sự kiện, mục tiêu, phạm vi và lý do khẩn cấp |
| Change owner | Chịu trách nhiệm điều phối hồ sơ, kế hoạch và kết quả thay đổi |
| Người thực hiện | Thực hiện thay đổi theo phạm vi và phương án đã được phê duyệt |
| Change approver | Xem xét và phê duyệt theo thẩm quyền khẩn cấp |
| Chủ sở hữu dịch vụ | Đánh giá tác động nghiệp vụ và xác nhận khả năng vận hành |
| Chủ sở hữu rủi ro | Đánh giá rủi ro hiện tại và rủi ro còn lại trong phạm vi được giao |
| An ninh thông tin | Tư vấn tác động bảo mật, biện pháp giảm thiểu và yêu cầu giám sát |
| Incident commander | Điều phối ứng phó sự cố khi thay đổi là một phần của incident response |
| CAB khẩn cấp hoặc nhóm trực | Hỗ trợ đánh giá liên chức năng khi cơ chế tổ chức yêu cầu |
| Người xác minh sau triển khai | Kiểm tra kết quả, bằng chứng và tác động |
| GRC/tuân thủ | Theo dõi nghĩa vụ, ngoại lệ, bằng chứng và báo cáo |
| Lãnh đạo có thẩm quyền | Quyết định vấn đề trọng yếu, nguồn lực hoặc rủi ro vượt giới hạn |

Trong tổ chức nhỏ, một người có thể đảm nhiệm nhiều vai trò. Tuy nhiên, cần giữ sự phân tách hợp lý cho thay đổi có tác động cao. Nếu người thực hiện cũng là người phê duyệt do tình huống khẩn cấp, lý do và cơ chế rà soát độc lập sau đó cần được ghi nhận theo chính sách.

### RACI minh họa

| Hoạt động | Change owner | Operator | Security | Service owner | Approver | Incident commander |
|---|---|---|---|---|---|---|
| Xác định lý do và phạm vi | A/R | C | C | C | I | C |
| Đánh giá tác động nhanh | R | C | R | A/R | I | C |
| Phê duyệt thay đổi | C | I | C | C | A/R | C |
| Thực hiện thay đổi | A | R | C | C | I | C |
| Giám sát sau thay đổi | A | R | R | R | I | C |
| Quyết định quay lui | R | C | C | A/R | C | C |
| Rà soát sau triển khai | R | C | C | C | I | C |

RACI phải được điều chỉnh theo quy trình nội bộ. Mỗi hoạt động cần có người chịu trách nhiệm giải trình rõ ràng; ma trận không thay thế ma trận thẩm quyền hoặc quy trình chỉ huy sự cố.

## 9. Phê duyệt khẩn cấp

Phê duyệt khẩn cấp cần được thực hiện nhanh qua kênh được tổ chức cho phép, có thể là hệ thống quản lý thay đổi, công cụ trực, điện thoại ghi nhận theo quy trình hoặc cơ chế phê duyệt dự phòng.

Một yêu cầu phê duyệt tối thiểu nên có:

- Lý do và căn cứ khẩn cấp.
- Tài sản, hệ thống và phạm vi bị ảnh hưởng.
- Mục tiêu và mô tả thay đổi.
- Rủi ro nếu không thực hiện.
- Rủi ro do triển khai.
- Kiểm tra trước và sau thay đổi.
- Kế hoạch quay lui hoặc biện pháp thay thế.
- Người thực hiện và thời điểm dự kiến.
- Người phê duyệt và thời điểm phê duyệt.
- Kênh thông báo và người cần được biết.

Không nhất thiết phải có tài liệu dài trước một hành động ngăn chặn tức thời, nhưng quyết định cần được ghi lại bằng cách thức có thể truy vết. Nếu chính sách cho phép hành động bảo vệ tức thời trước khi hoàn tất phê duyệt chính thức, điều kiện áp dụng, người có quyền kích hoạt và thời hạn ghi nhận/phê duyệt bổ sung phải được quy định từ trước.

### Phê duyệt trước và ghi nhận sau

Tổ chức nên phân biệt:

**Phê duyệt trước:** người có thẩm quyền xem xét và chấp thuận trước khi thay đổi được thực hiện. Đây là cách ưu tiên khi thời gian và điều kiện cho phép.

**Cơ chế hành động tức thời có kiểm soát:** trong tình huống được quy định, người trực hoặc người chỉ huy có thể thực hiện hành động bảo vệ ngay để ngăn thiệt hại, sau đó phải ghi nhận, thông báo và xin rà soát/phê duyệt theo thời hạn nội bộ.

Không nên biến cơ chế thứ hai thành cách làm mặc định cho mọi thay đổi. Cần ghi lý do không thể chờ, người quyết định, phạm vi tối thiểu, thời điểm, kết quả và việc rà soát sau đó.

## 10. Kiểm thử trước khi triển khai

Thay đổi khẩn cấp có thể không đủ thời gian cho một bộ kiểm thử đầy đủ như thay đổi thông thường, nhưng cần chọn các kiểm tra có giá trị cao nhất trong thời gian có sẵn.

Các loại kiểm tra có thể gồm:

- Kiểm tra cú pháp hoặc tính hợp lệ của cấu hình.
- Rà soát đồng cấp đối với thay đổi có thể kiểm tra nhanh.
- Kiểm tra trong môi trường tương đương nếu có.
- Xác minh phạm vi và đối tượng bị ảnh hưởng.
- Kiểm tra phụ thuộc và khả năng tương thích.
- Xác nhận bản sao hoặc trạng thái có thể khôi phục.
- Thử nghiệm trên một nút hoặc một phần phạm vi trước khi mở rộng.
- Xác minh thay đổi không làm mất nhật ký hoặc bằng chứng cần thiết.

### Khi không thể kiểm thử đầy đủ

Cần ghi rõ:

1. Kiểm tra nào đã thực hiện.
2. Kiểm tra nào chưa thực hiện và vì sao.
3. Rủi ro do thiếu kiểm thử.
4. Biện pháp giảm thiểu trong khi triển khai.
5. Người chấp nhận giới hạn và thẩm quyền.
6. Kiểm tra bổ sung cần hoàn thành sau thay đổi.

Không nên mô tả một thay đổi là đã kiểm thử đầy đủ nếu chỉ thực hiện một bước xác minh cơ bản. Cần dùng ngôn ngữ chính xác để người ra quyết định hiểu mức độ bảo đảm thực tế.

## 11. Kế hoạch triển khai và quay lui

Kế hoạch triển khai cần xác định thứ tự, phạm vi, người thực hiện và điều kiện dừng. Với thay đổi khẩn cấp, kế hoạch nên ngắn gọn nhưng đủ để tránh thao tác tùy tiện.

Một kế hoạch có thể gồm:

- Trạng thái hiện tại và phiên bản/cấu hình đang chạy.
- Phạm vi chính xác cần thay đổi.
- Người thực hiện và người quan sát.
- Trình tự triển khai.
- Các điểm kiểm tra giữa chừng.
- Thời gian dự kiến và cửa sổ ảnh hưởng.
- Điều kiện xác nhận thành công.
- Điều kiện dừng hoặc quay lui.
- Phương án liên lạc khi có lỗi.
- Cách bảo toàn dữ liệu và nhật ký.

### Khi nào cần quay lui?

Có thể cân nhắc quay lui khi:

- Dịch vụ suy giảm vượt ngưỡng đã xác định.
- Thay đổi tạo ra lỗi nghiêm trọng hoặc ảnh hưởng lan rộng.
- Kết quả kiểm tra sau triển khai không đạt.
- Phát sinh rủi ro mới lớn hơn lợi ích của thay đổi.
- Không thể xác minh trạng thái hoặc tính toàn vẹn.
- Điều kiện an toàn để tiếp tục không còn được đáp ứng.

Không phải thay đổi nào cũng có thể đảo ngược. Ví dụ, một số thao tác thu hồi khóa, thay đổi dữ liệu hoặc cô lập thành phần có thể cần phương án khôi phục riêng thay vì hoàn tác trực tiếp. Nếu không thể quay lui, cần xác định phương án giảm thiểu, khôi phục từ bản sao, chuyển dịch vụ hoặc duy trì trạng thái an toàn.

### Kiểm tra khả năng quay lui

Trước khi triển khai, cần hỏi:

- Có bản sao hoặc trạng thái cấu hình trước thay đổi không?
- Bản sao có đáng tin cậy và có thể sử dụng không?
- Việc quay lui có làm tái tạo nguy cơ đang được xử lý không?
- Có thể khôi phục dữ liệu mà không ghi đè thay đổi hợp lệ không?
- Ai có quyền quyết định và thực hiện quay lui?
- Thời gian khôi phục có phù hợp với mục tiêu dịch vụ không?

## 12. Thực hiện thay đổi an toàn

Trong khi triển khai, người thực hiện cần tuân thủ phạm vi đã phê duyệt và ghi nhận các bước quan trọng.

Các nguyên tắc vận hành:

- Sử dụng tài khoản được cấp quyền và có thể truy vết.
- Không chia sẻ thông tin xác thực qua kênh không được phép.
- Giới hạn thay đổi vào phạm vi đã xác định.
- Ghi thời điểm bắt đầu, kết thúc và người thực hiện.
- Lưu trạng thái trước và sau thay đổi khi phù hợp.
- Kiểm tra kết quả tại các điểm đã định.
- Dừng nếu phát sinh tác động ngoài dự kiến.
- Thông báo ngay khi kế hoạch không còn phù hợp.
- Bảo toàn nhật ký, cảnh báo và bằng chứng liên quan.
- Không đưa thêm cải tiến không liên quan vào cùng thay đổi.

Nếu phát hiện cần mở rộng phạm vi, change owner phải đánh giá lại và xin phê duyệt bổ sung theo cơ chế khẩn cấp. Không nên tự ý thay đổi mục tiêu hoặc phạm vi chỉ vì đã bắt đầu triển khai.

## 13. Giám sát sau triển khai

Sau khi thay đổi được thực hiện, cần xác minh cả mục tiêu ban đầu và tác động phụ.

Các nội dung giám sát:

- Dịch vụ có hoạt động trong giới hạn chấp nhận không?
- Mục tiêu bảo vệ hoặc khôi phục có đạt không?
- Có lỗi, cảnh báo hoặc hành vi bất thường mới không?
- Các hệ thống phụ thuộc có hoạt động đúng không?
- Nhật ký và khả năng giám sát có còn đầy đủ không?
- Có ảnh hưởng đến dữ liệu, tính toàn vẹn hoặc quyền truy cập không?
- Kiểm soát tạm thời có còn hiệu lực không?
- Có cần thay đổi bổ sung hoặc quay lui không?

### Kế hoạch giám sát

| Thành phần | Nội dung |
|---|---|
| Chỉ số dịch vụ | Tính sẵn sàng, lỗi, độ trễ hoặc trạng thái thành phần |
| Chỉ số an ninh | Cảnh báo, truy cập bất thường, lỗi xác thực hoặc thay đổi ngoài dự kiến |
| Phạm vi | Hệ thống, người dùng, dữ liệu và phụ thuộc bị ảnh hưởng |
| Tần suất | Liên tục, theo sự kiện hoặc theo khoảng thời gian đã xác định |
| Người theo dõi | Nhóm vận hành, SOC hoặc chủ sở hữu dịch vụ |
| Ngưỡng hành động | Điều kiện tiếp tục, dừng, quay lui hoặc chuyển cấp |
| Thời gian theo dõi | Khoảng thời gian phù hợp với loại thay đổi |
| Bằng chứng | Dashboard, log, ticket, kết quả kiểm tra và xác nhận |

Thời gian theo dõi cần tương xứng với tác động. Một thay đổi cấu hình đơn giản có thể cần kiểm tra ngắn; thay đổi nền tảng hoặc cơ sở dữ liệu trọng yếu có thể cần theo dõi qua nhiều chu kỳ hoạt động.

## 14. Rà soát sau triển khai (Post-Implementation Review)

Rà soát sau triển khai là bước đánh giá xem thay đổi đã đạt mục tiêu, được thực hiện theo kiểm soát phù hợp và có tạo ra tác động ngoài dự kiến hay không.

Các câu hỏi cần trả lời:

1. Thay đổi có giải quyết đúng tình huống khẩn cấp không?
2. Phạm vi thực tế có đúng với phạm vi được phê duyệt không?
3. Ai đã thực hiện và thời điểm nào?
4. Kiểm thử nào đã hoàn thành, kiểm thử nào còn thiếu?
5. Có lỗi, gián đoạn hoặc tác động phụ nào xảy ra không?
6. Kế hoạch quay lui có cần sử dụng không và có hiệu quả không?
7. Rủi ro hiện tại và rủi ro còn lại đã thay đổi ra sao?
8. Có kiểm soát tạm thời nào cần chuyển thành kiểm soát lâu dài?
9. Có tài liệu, cấu hình hoặc quy trình nào cần cập nhật?
10. Có bài học nào cần áp dụng cho các thay đổi sau?

Rà soát cần được thực hiện trong thời hạn quy định và bởi vai trò phù hợp. Với thay đổi có tác động cao, nên có người không trực tiếp thực hiện xem xét bằng chứng. Kết quả rà soát có thể xác nhận hoàn tất, yêu cầu khắc phục bổ sung hoặc mở vấn đề mới.

## 15. Quản lý thay đổi khẩn cấp trong thời gian xảy ra sự cố

Khi emergency change là một phần của ứng phó sự cố, cần phối hợp giữa change management và incident management để tránh hai nhóm đưa ra chỉ đạo không nhất quán.

Cần xác định:

- Ai là incident commander hoặc người điều phối sự cố?
- Ai chịu trách nhiệm phê duyệt thay đổi?
- Hành động nào nhằm ngăn chặn, hành động nào nhằm khôi phục?
- Thay đổi nào có thể ảnh hưởng đến bằng chứng điều tra?
- Khi nào cần cô lập thay vì sửa trực tiếp?
- Ai theo dõi tác động đến dịch vụ?
- Thông tin nào cần chuyển cho pháp chế, tuân thủ hoặc lãnh đạo?
- Thay đổi nào cần được liên kết với cùng hồ sơ sự cố?

Trong một số tình huống, bảo toàn bằng chứng có thể quan trọng cùng với việc khôi phục. Ví dụ, trước khi thay đổi trạng thái hệ thống, nhóm có thể cần ghi nhận thông tin cần thiết theo kế hoạch ứng phó. Tuy nhiên, việc thu thập bằng chứng không được làm trì hoãn hành động bảo vệ cần thiết nếu nguy cơ đang tiếp diễn; quyết định cân bằng cần do người có thẩm quyền trong quy trình sự cố đưa ra.

Mỗi thay đổi cần có mã riêng và liên kết với Incident ID. Hồ sơ sự cố thể hiện bức tranh tổng thể; hồ sơ thay đổi thể hiện nội dung, phê duyệt, thực hiện và xác minh của từng thay đổi.

## 16. Xử lý thay đổi khẩn cấp ngoài giờ và cơ chế trực

Rủi ro không chỉ phát sinh trong giờ hành chính. Tổ chức có dịch vụ trọng yếu cần xác định cơ chế tiếp nhận, phê duyệt và hỗ trợ ngoài giờ.

Một mô hình trực cần làm rõ:

- Kênh tiếp nhận yêu cầu khẩn cấp.
- Vai trò trực vận hành và an ninh.
- Người có thẩm quyền phê duyệt dự phòng.
- Cách xác minh danh tính người yêu cầu.
- Cách liên lạc khi công cụ quản lý thay đổi không khả dụng.
- Cách ghi nhận quyết định và thời điểm.
- Cơ chế chuyển cấp nếu không liên lạc được người phê duyệt.
- Thời hạn nhập hồ sơ chính thức sau khi dùng kênh dự phòng.
- Cách bàn giao giữa các ca trực.

Không nên dùng tài khoản chung không truy vết để giải quyết thay đổi ngoài giờ. Nếu phải dùng cơ chế dự phòng, cần giữ dấu vết người quyết định và người thực hiện, sau đó chuyển thông tin vào hệ thống lưu hồ sơ chính thức.

## 17. Kiểm soát truy cập và phân tách nhiệm vụ

Emergency change thường cần quyền cao và thao tác nhanh, vì vậy nguy cơ lạm dụng hoặc sai sót tăng lên.

Các biện pháp phù hợp có thể gồm:

- Dùng tài khoản cá nhân có quyền phù hợp thay vì tài khoản dùng chung.
- Áp dụng xác thực mạnh cho truy cập quản trị.
- Cấp quyền tạm thời theo thời hạn.
- Ghi nhật ký phiên và thao tác quan trọng.
- Yêu cầu người thứ hai xem xét thay đổi có tác động cao khi khả thi.
- Giới hạn quyền theo hệ thống và phạm vi.
- Thu hồi quyền tạm thời ngay sau khi hoàn tất.
- Đối chiếu tài khoản và phiên truy cập sau thay đổi.
- Rà soát độc lập khi người thực hiện đồng thời đảm nhiệm vai trò phê duyệt theo cơ chế ngoại lệ.

Nếu cần hành động tức thời để ngăn thiệt hại, chính sách có thể cho phép một người trực thực hiện một số thao tác được xác định trước. Tuy nhiên, quyền này cần giới hạn, được giám sát và có rà soát sau đó. Không nên để quyền khẩn cấp trở thành quyền quản trị thường trực không được kiểm soát.

## 18. Thay đổi khẩn cấp do nhà cung cấp thực hiện

Nhà cung cấp có thể cần thay đổi nền tảng, cấu hình hoặc dịch vụ để xử lý sự cố. Tổ chức vẫn cần hiểu phạm vi và tác động đối với tài sản, dữ liệu và dịch vụ của mình.

Cần xác định:

- Nhà cung cấp thay đổi thành phần nào và vì lý do gì?
- Dịch vụ hoặc dữ liệu của tổ chức có bị ảnh hưởng không?
- Có thay đổi vị trí xử lý, quyền truy cập hoặc nhà thầu phụ không?
- Nhà cung cấp đã thực hiện kiểm tra nào?
- Có thể nhận thông báo trước hay chỉ thông báo sau?
- Có phương án quay lui hoặc giảm thiểu không?
- Tổ chức cần kiểm tra hoặc xác nhận điều gì sau thay đổi?
- Nghĩa vụ thông báo, hợp đồng và bằng chứng có được đáp ứng không?

Với dịch vụ dùng chung, thay đổi của nhà cung cấp có thể ảnh hưởng nhiều khách hàng nhưng tổ chức không có quyền điều khiển trực tiếp. Cần dựa vào điều khoản, báo cáo dịch vụ, kênh thông báo và cơ chế giám sát đã thỏa thuận. Không nên mặc định rằng thông báo của nhà cung cấp đồng nghĩa với việc tổ chức đã đánh giá tác động nội bộ.

## 19. Quản lý hồ sơ và bằng chứng

Hồ sơ emergency change cần cho phép người khác tái dựng lý do, quyết định, phạm vi, thao tác và kết quả.

Một hồ sơ tối thiểu nên có:

| Trường | Nội dung |
|---|---|
| Change ID | Mã thay đổi duy nhất |
| Incident/Risk ID | Mã sự cố hoặc rủi ro liên quan |
| Requester | Người yêu cầu |
| Change owner | Người điều phối và chịu trách nhiệm |
| Lý do khẩn cấp | Sự kiện và hậu quả nếu trì hoãn |
| Tài sản/phạm vi | Hệ thống, môi trường, dữ liệu và phụ thuộc |
| Mô tả thay đổi | Trạng thái trước, thay đổi dự kiến và trạng thái sau |
| Đánh giá tác động | Rủi ro hiện tại, rủi ro triển khai và tác động phụ |
| Phê duyệt | Người phê duyệt, thẩm quyền, ngày và giờ |
| Kế hoạch triển khai | Các bước, người thực hiện và mốc thời gian |
| Kiểm thử | Kiểm tra trước/sau và giới hạn |
| Quay lui | Điều kiện và phương án |
| Giám sát | Chỉ số, ngưỡng và người theo dõi |
| Kết quả | Thành công, thất bại, một phần hoặc quay lui |
| Rà soát sau triển khai | Phát hiện, bài học và hành động bổ sung |
| Bằng chứng | Log, ticket, ảnh chụp, cấu hình, phê duyệt và liên kết hồ sơ |
| Trạng thái | Requested, Approved, Implemented, Validated, Closed hoặc trạng thái nội bộ |

Bằng chứng cần có nguồn, thời điểm, người tạo, phạm vi và khả năng truy xuất. Nếu dùng kênh dự phòng, cần lưu lại thông tin đã trao đổi theo quy định. Không nên sửa hoặc xóa lịch sử chỉ để làm hồ sơ trông hoàn chỉnh hơn; cần ghi nhận bổ sung và giữ dấu vết.

## 20. Đóng emergency change

Một thay đổi không nên được đóng chỉ vì thao tác kỹ thuật đã kết thúc. Cần xác minh mục tiêu và các nghĩa vụ hồ sơ đã hoàn tất.

Tiêu chí đóng có thể gồm:

- Thay đổi đã được thực hiện trong phạm vi được phê duyệt hoặc sai khác đã được ghi nhận.
- Mục tiêu khẩn cấp đã đạt hoặc có quyết định về phương án thay thế.
- Dịch vụ và các hệ thống phụ thuộc đã được xác minh.
- Kiểm thử sau triển khai đã hoàn thành ở mức phù hợp.
- Không còn lỗi hoặc tác động phụ chưa được giao xử lý.
- Quyền tạm thời và bí mật liên quan đã được xử lý.
- Giám sát và cảnh báo đã được khôi phục hoặc cập nhật.
- Kế hoạch quay lui đã được đóng hoặc ghi nhận trạng thái.
- Hồ sơ và bằng chứng đã được lưu.
- Rủi ro còn lại đã được đánh giá và chuyển đúng chủ sở hữu.
- Rà soát sau triển khai đã hoàn thành hoặc có lịch và người chịu trách nhiệm.

Nếu thay đổi kỹ thuật đã hoàn tất nhưng còn vấn đề như thiếu bằng chứng, kiểm thử chưa đủ hoặc kiểm soát tạm thời chưa được thay thế, hồ sơ có thể ở trạng thái chờ xác minh thay vì đóng hoàn toàn.

## 21. Chỉ số đánh giá quy trình emergency change

Chỉ số cần phản ánh tốc độ xử lý và chất lượng kiểm soát. Không nên tối ưu tốc độ đơn thuần mà bỏ qua lỗi, thay đổi thất bại hoặc thiếu bằng chứng.

| Chỉ số | Ý nghĩa |
|---|---|
| Số emergency change theo kỳ | Theo dõi tần suất và xu hướng |
| Tỷ lệ emergency change được phân loại đúng | Đánh giá việc áp dụng tiêu chí khẩn cấp |
| Thời gian từ yêu cầu đến quyết định | Đo tốc độ phê duyệt |
| Thời gian từ phê duyệt đến triển khai | Đo khả năng thực hiện |
| Tỷ lệ thay đổi thành công | Đo kết quả triển khai |
| Tỷ lệ phải quay lui | Phát hiện vấn đề về thiết kế hoặc kiểm thử |
| Tỷ lệ có rà soát sau triển khai đúng hạn | Đo việc hoàn thiện kiểm soát |
| Tỷ lệ hồ sơ đủ bằng chứng | Đo khả năng truy vết |
| Số thay đổi gây sự cố hoặc tác động phụ | Theo dõi rủi ro triển khai |
| Tỷ lệ thay đổi khẩn cấp lặp lại cho cùng nguyên nhân | Phát hiện vấn đề gốc chưa được xử lý |
| Số hành động sau rà soát còn quá hạn | Theo dõi cải tiến chưa hoàn tất |

Cần phân tích chỉ số theo mức độ trọng yếu, loại thay đổi, hệ thống và đơn vị. Số emergency change tăng có thể do môi trường có nhiều sự cố, nhưng cũng có thể do quy trình bình thường kém hiệu quả hoặc tiêu chí khẩn cấp bị lạm dụng.

### Tỷ lệ hồ sơ đầy đủ

Có thể tính theo công thức:

~~~text
Tỷ lệ hồ sơ đầy đủ =
(Số emergency change có đủ trường và bằng chứng bắt buộc
 / Tổng số emergency change đã đóng trong kỳ) x 100%
~~~

Tổ chức cần định nghĩa rõ “đủ” theo chính sách và loại thay đổi. Không nên dùng tỷ lệ này để khuyến khích điền biểu mẫu hình thức; bằng chứng cần có chất lượng và hỗ trợ được kết luận.

## 22. Những sai lầm thường gặp

**Gắn nhãn khẩn cấp để né quy trình.** Cần tiêu chí kích hoạt và người có thẩm quyền xác nhận.

**Chỉ ghi nhận sau khi đã làm mà không có cơ chế cho phép.** Hành động trước phê duyệt chỉ được dùng khi chính sách quy định rõ điều kiện, người có quyền và thời hạn rà soát.

**Bỏ qua đánh giá tác động.** Thay đổi để xử lý một rủi ro có thể tạo rủi ro khác như mất dữ liệu hoặc gián đoạn.

**Không giới hạn phạm vi.** Thêm nhiều cải tiến không liên quan làm tăng độ phức tạp và khó xác định nguyên nhân.

**Không có phương án quay lui.** Cần xác định cách khôi phục hoặc giảm thiểu trước khi triển khai, đặc biệt với thay đổi khó đảo ngược.

**Bỏ qua kiểm thử vì thiếu thời gian.** Cần chọn kiểm tra tối thiểu có giá trị cao và ghi rõ phần chưa thể kiểm tra.

**Không phối hợp với incident response.** Có thể làm mất dấu vết điều tra hoặc tạo chỉ đạo mâu thuẫn.

**Không thu hồi quyền tạm thời.** Quyền khẩn cấp có thể trở thành điểm yếu lâu dài nếu không được rà soát.

**Đóng hồ sơ ngay sau thao tác.** Cần xác minh dịch vụ, kiểm soát, bằng chứng và rủi ro còn lại.

**Không xử lý nguyên nhân gốc.** Nếu cùng một loại emergency change lặp lại, tổ chức cần cải thiện thiết kế, bảo trì, lập kế hoạch hoặc năng lực vận hành.

## 23. Ví dụ thực hành: Vô hiệu hóa tài khoản quản trị bị xâm phạm

Một hệ thống quản lý khách hàng phát hiện hoạt động bất thường từ tài khoản quản trị. Nhóm an ninh có căn cứ nghi ngờ thông tin xác thực đã bị lộ và tài khoản có thể tiếp tục truy cập dữ liệu.

### 23.1. Tình huống và mục tiêu

Mục tiêu là ngăn tài khoản tiếp tục truy cập trái phép, bảo vệ dữ liệu và duy trì khả năng điều tra. Đây là tình huống có thể cần hành động khẩn cấp vì việc chờ phê duyệt theo lịch thông thường có thể làm tăng thiệt hại.

### 23.2. Đánh giá nhanh

| Nội dung | Nhận định minh họa |
|---|---|
| Tài sản | Tài khoản quản trị, hệ thống khách hàng và dữ liệu liên quan |
| Rủi ro hiện tại | Truy cập trái phép hoặc thay đổi dữ liệu |
| Thay đổi | Vô hiệu hóa tài khoản và thu hồi phiên theo quy trình |
| Tác động triển khai | Có thể làm gián đoạn công việc quản trị hợp lệ |
| Kiểm tra | Xác minh tài khoản, chủ sở hữu và tài khoản quản trị dự phòng |
| Giám sát | Theo dõi đăng nhập, truy cập và cảnh báo liên quan |
| Quay lui/thay thế | Cấp quyền tạm thời cho người quản trị hợp lệ sau khi xác minh |
| Bằng chứng | Sự kiện phát hiện, phê duyệt, thời điểm vô hiệu hóa và log |

### 23.3. Thực hiện và xác minh

Người có thẩm quyền theo quy trình ứng phó xác nhận hành động. Nhóm vận hành thực hiện thay đổi trong phạm vi cần thiết. Nhóm an ninh kiểm tra trạng thái tài khoản, phiên truy cập và cảnh báo sau hành động. Chủ sở hữu dịch vụ xác nhận khả năng tiếp tục vận hành bằng tài khoản hợp lệ khác.

Hồ sơ thay đổi liên kết với hồ sơ sự cố. Sau khi ngăn chặn, nhóm tiếp tục điều tra, xác định phạm vi ảnh hưởng, xoay vòng bí mật liên quan nếu cần và rà soát các tài khoản hoặc tích hợp có liên quan.

### 23.4. Rà soát sau triển khai

Cần xác minh tài khoản đã bị vô hiệu hóa, quyền truy cập liên quan đã được xử lý, không có tác động phụ ngoài dự kiến và người quản trị hợp lệ vẫn có khả năng vận hành. Nếu phát hiện tài khoản dịch vụ dùng chung hoặc tích hợp phụ thuộc vào tài khoản bị vô hiệu hóa, cần xử lý thành đầu việc riêng có chủ sở hữu.

## 24. Ví dụ thực hành: Khắc phục khẩn cấp lỗ hổng trên dịch vụ trọng yếu

Một dịch vụ công khai có thành phần phần mềm đang được nhà cung cấp cảnh báo có lỗ hổng nghiêm trọng. Nhóm an ninh xác định phiên bản đang dùng thuộc phạm vi ảnh hưởng. Nhà cung cấp phát hành bản sửa lỗi, nhưng việc cập nhật có thể ảnh hưởng tương thích.

### Các quyết định cần thực hiện

- Xác minh phiên bản, phạm vi và mức độ ảnh hưởng.
- Đánh giá khả năng bị khai thác và mức rủi ro hiện tại.
- Xem xét bản sửa lỗi và biện pháp giảm thiểu tạm thời.
- Xác định môi trường kiểm thử tương đương.
- Đánh giá tác động đến dịch vụ và phụ thuộc.
- Phê duyệt theo thẩm quyền khẩn cấp.
- Chuẩn bị phương án quay lui hoặc chuyển sang biện pháp tạm thời.
- Triển khai theo phạm vi ưu tiên và giám sát.

### Bảng kế hoạch minh họa

| Giai đoạn | Hoạt động | Bằng chứng |
|---|---|---|
| Xác minh | Đối chiếu phiên bản và phạm vi ảnh hưởng | Danh mục tài sản, thông báo nhà cung cấp |
| Đánh giá | Xác định rủi ro và phương án | Đánh giá nhanh, ý kiến an ninh |
| Chuẩn bị | Kiểm tra tương thích và phương án quay lui | Kết quả kiểm thử, kế hoạch triển khai |
| Phê duyệt | Xác nhận lý do và thẩm quyền | Hồ sơ phê duyệt |
| Triển khai | Áp dụng bản sửa lỗi hoặc biện pháp được chọn | Nhật ký thay đổi |
| Xác minh | Kiểm tra phiên bản, dịch vụ và trạng thái bảo vệ | Kết quả kiểm tra sau triển khai |
| Theo dõi | Theo dõi lỗi, cảnh báo và hiệu năng | Báo cáo giám sát |
| Rà soát | Đánh giá kết quả và việc hoàn thiện hồ sơ | Biên bản post-implementation review |

Nếu không thể cập nhật ngay, tổ chức cần đánh giá và phê duyệt biện pháp giảm thiểu tạm thời, thời hạn và điều kiện kết thúc. Không nên coi việc áp dụng một biện pháp tạm thời là đã loại bỏ hoàn toàn rủi ro.

## 25. Bài tập tình huống

Một hệ thống giao dịch trực tuyến bắt đầu ghi nhận lỗi xác thực tăng mạnh sau khi một thay đổi cấu hình được triển khai. Đồng thời, nhóm SOC nhận cảnh báo về truy cập bất thường. Nhóm vận hành đề xuất khôi phục cấu hình trước đó, trong khi nhóm an ninh muốn tạm thời giới hạn một luồng truy cập để giảm nguy cơ.

### Nhiệm vụ

1. Xác định đây là sự cố, emergency change hay cả hai.
2. Xác định tài sản, dữ liệu, dịch vụ và phụ thuộc cần xem xét.
3. Phân biệt rủi ro nếu không hành động với rủi ro do từng phương án thay đổi.
4. Đề xuất thông tin tối thiểu cần có trước quyết định.
5. Xác định người phê duyệt, người thực hiện và người điều phối sự cố.
6. Đề xuất kiểm tra trước, giám sát sau và điều kiện quay lui.
7. Nêu hồ sơ cần liên kết và bằng chứng cần lưu.
8. Xác định nội dung cần rà soát sau triển khai.

### Gợi ý phân tích

Tình huống có thể vừa là incident vừa cần một hoặc nhiều emergency change. Hồ sơ sự cố ghi nhận diễn biến và điều phối ứng phó; hồ sơ thay đổi ghi nhận việc khôi phục cấu hình hoặc giới hạn luồng truy cập.

Cần xác định thay đổi cấu hình trước đó có liên quan đến lỗi xác thực không, cảnh báo bất thường có thể là dấu hiệu tấn công hay không, và việc khôi phục có làm tái xuất hiện nguy cơ đã được xử lý trước đó không. Người có thẩm quyền cần cân nhắc biện pháp ít tác động nhất để ngăn thiệt hại và duy trì dịch vụ.

Kiểm tra có thể gồm xác minh trạng thái cấu hình, thử nghiệm chức năng xác thực trong phạm vi phù hợp, kiểm tra quyền truy cập và theo dõi cảnh báo. Điều kiện quay lui hoặc dừng cần được xác định trước. Sau triển khai, cần xác minh lỗi, đánh giá phạm vi sự cố, kiểm tra tính toàn vẹn và cập nhật rủi ro còn lại.

## 26. Tự kiểm tra kiến thức

**Câu 1.** Khi nào nên sử dụng quy trình emergency change?

- A. Khi người yêu cầu muốn hoàn tất công việc nhanh hơn.
- B. Khi có căn cứ cho thấy chờ quy trình thông thường có thể làm tăng đáng kể tác động hoặc rủi ro.
- C. Khi dự án đã trễ tiến độ.
- D. Khi không muốn lưu hồ sơ thay đổi.

Đáp án: **B**. Tính khẩn cấp phải có căn cứ và được phân loại theo tiêu chí của tổ chức.

**Câu 2.** Emergency change có loại bỏ yêu cầu đánh giá tác động và thẩm quyền phê duyệt không?

Đáp án: **Không**. Quy trình có thể rút ngắn nhưng vẫn cần đánh giá phù hợp, người có thẩm quyền, kiểm tra, giám sát và bằng chứng.

**Câu 3.** Incident response khác emergency change như thế nào?

Đáp án gợi ý: Incident response điều phối xử lý sự cố tổng thể; emergency change quản lý một thay đổi cụ thể được thực hiện để ngăn chặn, giảm thiểu hoặc khôi phục.

**Câu 4.** Vì sao cần phân biệt mức khẩn cấp với rủi ro triển khai?

Đáp án gợi ý: Một tình huống rất khẩn cấp vẫn có thể cần thay đổi có rủi ro cao. Nhóm phải cân bằng nguy cơ nếu chờ với nguy cơ do thay đổi và chọn biện pháp phù hợp.

**Câu 5.** Khi nào có thể ghi nhận phê duyệt sau hành động?

Đáp án gợi ý: Chỉ khi chính sách đã quy định cơ chế hành động tức thời có kiểm soát, điều kiện kích hoạt, người có quyền, phạm vi và thời hạn rà soát/phê duyệt bổ sung.

**Câu 6.** Một emergency change có cần phương án quay lui không?

Đáp án gợi ý: Cần xác định khả năng quay lui hoặc phương án giảm thiểu thay thế. Với thay đổi không thể đảo ngược, phải ghi rõ và chuẩn bị cách khôi phục hoặc hạn chế tác động.

**Câu 7.** Điều kiện nào cần đáp ứng trước khi đóng hồ sơ?

Đáp án gợi ý: Mục tiêu được xác minh, dịch vụ ổn định, kiểm thử sau triển khai hoàn tất, quyền tạm thời được xử lý, bằng chứng được lưu, rủi ro còn lại có chủ sở hữu và rà soát sau triển khai đã hoàn thành hoặc có kế hoạch được phê duyệt.

---

Quản trị emergency change giúp tổ chức hành động nhanh trước nguy cơ nhưng vẫn giữ trách nhiệm và khả năng truy vết. Khi tính khẩn cấp được xác minh, phạm vi được giới hạn, thẩm quyền rõ ràng, kiểm tra và quay lui được chuẩn bị, kết quả được giám sát và hồ sơ được rà soát sau triển khai, tổ chức có thể giảm tác động của sự cố mà không tạo ra khoảng trống quản trị mới.
