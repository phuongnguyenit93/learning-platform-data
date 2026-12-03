# Security requirement trong hợp đồng

Yêu cầu an toàn thông tin trong hợp đồng là các điều khoản, tiêu chí và nghĩa vụ mà tổ chức và nhà cung cấp thống nhất để bảo vệ hệ thống, dữ liệu, dịch vụ và hoạt động có liên quan. Các yêu cầu này chuyển kết quả đánh giá rủi ro bên thứ ba thành cam kết có thể thực hiện, giám sát và kiểm chứng trong suốt thời hạn hợp đồng.

Khi thuê dịch vụ cloud, SaaS, trung tâm dữ liệu, phát triển phần mềm, hỗ trợ kỹ thuật hoặc vận hành an ninh, tổ chức có thể chia sẻ dữ liệu, cấp quyền truy cập hoặc phụ thuộc vào năng lực của nhà cung cấp. Chính sách nội bộ của tổ chức không tự động ràng buộc nhà cung cấp. Các yêu cầu quan trọng cần được phản ánh trong hợp đồng, phụ lục bảo mật, thỏa thuận xử lý dữ liệu, mô tả dịch vụ và cơ chế nghiệm thu phù hợp.

Một điều khoản hữu ích phải nói rõ bên nào làm gì, áp dụng cho hệ thống và dữ liệu nào, thực hiện khi nào, bằng chứng nào cần cung cấp và điều gì xảy ra nếu không đáp ứng. Những câu như “nhà cung cấp phải bảo đảm an toàn ở mức phù hợp” quá chung nếu không có tiêu chí, phạm vi hoặc cách xác minh. Mức yêu cầu cần tương xứng với loại dữ liệu, mức truy cập, mức độ trọng yếu của dịch vụ, nghĩa vụ áp dụng và khả năng chấp nhận rủi ro của tổ chức.

## Vai trò của yêu cầu an toàn thông tin trong hợp đồng

Yêu cầu an toàn thông tin trong hợp đồng tạo cơ sở để:

- xác định trách nhiệm của khách hàng và nhà cung cấp;
- bảo vệ dữ liệu và hệ thống trong phạm vi dịch vụ;
- đặt ra mức kiểm soát tối thiểu và cách xử lý ngoại lệ;
- quy định cách thông báo, phối hợp và ứng phó sự cố;
- xác định tiêu chí về tính sẵn sàng, khôi phục và chất lượng dịch vụ;
- yêu cầu nhà cung cấp quản lý nhân sự, nhà thầu phụ và chuỗi cung ứng;
- cho phép tổ chức nhận bằng chứng và giám sát hiệu lực kiểm soát;
- quy định cách xử lý dữ liệu, tài khoản và tài sản khi kết thúc dịch vụ;
- tạo căn cứ xử lý vi phạm, yêu cầu khắc phục hoặc thực hiện quyền theo hợp đồng.

Hợp đồng không thay thế hoạt động quản lý nhà cung cấp. Tổ chức vẫn cần đánh giá trước khi ký, xác định chủ sở hữu dịch vụ, theo dõi chỉ số, rà soát bằng chứng và đánh giá lại khi nhà cung cấp hoặc dịch vụ thay đổi. Một điều khoản được ký nhưng không có người theo dõi hoặc không có bằng chứng vận hành sẽ khó tạo ra mức bảo đảm cần thiết.

## Nguyên tắc xây dựng điều khoản

### Tương xứng với rủi ro

Không phải mọi nhà cung cấp đều cần cùng một bộ yêu cầu. Dịch vụ xử lý dữ liệu công khai và không có quyền truy cập vào môi trường nội bộ có thể cần mức kiểm soát khác với nhà cung cấp vận hành hệ thống định danh, lưu trữ dữ liệu nhạy cảm hoặc hỗ trợ từ xa vào môi trường sản xuất.

Việc xác định mức yêu cầu nên xem xét:

- mức độ nhạy cảm và khối lượng dữ liệu;
- mức độ trọng yếu của dịch vụ đối với hoạt động;
- quyền truy cập của nhà cung cấp vào hệ thống, mạng và tài khoản;
- khả năng nhà cung cấp thay đổi, sao chép hoặc chuyển dữ liệu;
- vị trí xử lý, địa điểm lưu trữ và luồng dữ liệu;
- mức phụ thuộc vào nhà cung cấp và khả năng thay thế;
- nhà cung cấp phụ và các thành phần dùng chung;
- nghĩa vụ pháp lý, quy định và cam kết hợp đồng của tổ chức;
- lịch sử sự cố, kết quả thẩm định và độ trưởng thành kiểm soát.

### Cụ thể và có thể kiểm chứng

Điều khoản nên xác định hành động hoặc kết quả có thể kiểm tra. Ví dụ, thay vì chỉ yêu cầu “bảo vệ tài khoản”, có thể quy định MFA cho tài khoản quản trị và truy cập từ xa, quyền tối thiểu, tài khoản cá nhân, rà soát định kỳ, thu hồi khi nhân sự rời dịch vụ và lưu log theo thời hạn đã thống nhất.

Một yêu cầu có thể kiểm chứng cần có phạm vi, tần suất hoặc thời hạn, chủ thể chịu trách nhiệm, tiêu chí đạt và bằng chứng. Nếu một tiêu chí phụ thuộc vào kiến trúc của nhà cung cấp, hai bên cần thống nhất cách chứng minh tương đương.

### Phân định trách nhiệm

Hợp đồng cần phân biệt trách nhiệm của khách hàng, nhà cung cấp và nhà cung cấp phụ. Ví dụ, nhà cung cấp có thể chịu trách nhiệm bảo vệ hạ tầng cloud nền tảng, trong khi khách hàng chịu trách nhiệm cấu hình quyền truy cập, phân loại dữ liệu và quản lý danh tính người dùng. Ranh giới trách nhiệm cần được mô tả rõ để tránh khoảng trống hoặc giả định sai.

### Có khả năng thực hiện và giám sát

Điều khoản phải phù hợp với dịch vụ thực tế, kiến trúc và năng lực của các bên. Một yêu cầu không thể thực hiện hoặc không thể cung cấp bằng chứng dễ dẫn đến ngoại lệ kéo dài. Nếu nhà cung cấp không thể đáp ứng chính xác, cần đánh giá biện pháp tương đương, tác động còn lại, người có thẩm quyền chấp nhận và điều kiện rà soát.

### Có hiệu lực trong toàn bộ vòng đời

Yêu cầu phải bao phủ giai đoạn chuẩn bị, triển khai, vận hành, thay đổi, gia hạn và kết thúc dịch vụ. Các điều khoản về xóa dữ liệu, thu hồi quyền, hỗ trợ điều tra và bàn giao thường quan trọng không kém điều khoản bảo vệ khi dịch vụ đang hoạt động.

## Xác định mức yêu cầu theo phân loại nhà cung cấp

Trước khi soạn phụ lục bảo mật, tổ chức cần phân loại nhà cung cấp theo rủi ro. Có thể sử dụng mô hình nhiều mức, miễn là tiêu chí và cách quyết định được phê duyệt.

| Mức nhà cung cấp | Đặc điểm tham khảo | Cách tiếp cận điều khoản |
|---|---|---|
| Thấp | Không xử lý dữ liệu nhạy cảm, không có quyền vào hệ thống nội bộ, dịch vụ dễ thay thế và ít ảnh hưởng hoạt động | Điều khoản bảo mật cơ bản, kiểm soát truy cập phù hợp, thông báo sự cố và nghĩa vụ bảo mật |
| Trung bình | Xử lý dữ liệu nội bộ hoặc dữ liệu khách hàng có giới hạn, có tích hợp hoặc hỗ trợ nhưng phạm vi truy cập được kiểm soát | Yêu cầu về phân quyền, mã hóa phù hợp, quản lý lỗ hổng, thông báo sự cố, nhà cung cấp phụ và bằng chứng định kỳ |
| Cao | Xử lý dữ liệu nhạy cảm, có quyền truy cập môi trường quan trọng hoặc hỗ trợ dịch vụ trọng yếu | Phụ lục bảo mật chi tiết, kiểm soát truy cập mạnh, giám sát, kiểm thử, BCP/DR, quyền đánh giá và kế hoạch khắc phục |
| Trọng yếu | Dịch vụ thiết yếu, phụ thuộc tập trung, quyền quản trị rộng hoặc việc gián đoạn gây hậu quả nghiêm trọng | Yêu cầu tăng cường, báo cáo thường xuyên, kiểm thử phục hồi, quyền audit phù hợp, quản lý phụ thuộc và kế hoạch thoát dịch vụ đã thử nghiệm |

Đây là mô hình tham khảo. Tổ chức cần hiệu chỉnh tiêu chí theo ngành, loại dữ liệu, khẩu vị rủi ro và nghĩa vụ áp dụng. Một nhà cung cấp nhỏ vẫn có thể thuộc mức cao nếu họ giữ khóa mã hóa, tài khoản quản trị hoặc quyền truy cập vào dữ liệu nhạy cảm.

## Chuyển rủi ro thành điều khoản hợp đồng

Kết quả đánh giá rủi ro bên thứ ba cần được chuyển thành yêu cầu cụ thể. Có thể dùng bảng liên kết như sau:

| Rủi ro hoặc mối quan ngại | Yêu cầu hợp đồng có thể đặt ra | Bằng chứng hoặc cách xác minh |
|---|---|---|
| Tài khoản nhà cung cấp bị chiếm quyền | MFA, tài khoản cá nhân, quyền tối thiểu, truy cập có thời hạn và thu hồi quyền | Danh sách tài khoản, cấu hình MFA, log phiên và hồ sơ rà soát |
| Dữ liệu bị tiết lộ | Phân loại, giới hạn mục đích, mã hóa, kiểm soát xuất dữ liệu và quản lý khóa | Cấu hình, quy trình quản lý khóa, log và báo cáo kiểm tra |
| Lỗ hổng không được xử lý | Quét định kỳ, thời hạn khắc phục theo mức nghiêm trọng, thông báo ngoại lệ | Báo cáo quét, ticket, ngày khắc phục và danh sách ngoại lệ |
| Sự cố được thông báo chậm | Nghĩa vụ thông báo ban đầu trong thời hạn hợp đồng, cập nhật và phối hợp điều tra | Quy trình sự cố, đầu mối liên hệ, hồ sơ diễn tập và báo cáo sự cố |
| Dịch vụ gián đoạn kéo dài | Mục tiêu sẵn sàng, RTO/RPO, sao lưu và kiểm thử khôi phục | Báo cáo SLA, kết quả thử khôi phục và biên bản diễn tập |
| Nhà cung cấp phụ không được kiểm soát | Thông báo hoặc phê duyệt thay đổi, nghĩa vụ flow-down và trách nhiệm của nhà cung cấp chính | Danh sách nhà cung cấp phụ, hợp đồng phụ và hồ sơ thẩm định |
| Không thể xác minh kiểm soát | Quyền nhận báo cáo, yêu cầu bằng chứng và quyền đánh giá theo phạm vi hợp lý | Báo cáo assurance, chứng nhận, kế hoạch khắc phục hoặc kết quả audit |
| Dữ liệu còn tồn tại sau chấm dứt | Trả lại/xóa dữ liệu, xử lý bản sao và xác nhận hoàn tất | Biên bản bàn giao, xác nhận xóa và hồ sơ ngoại lệ lưu giữ |

Không nên sao chép toàn bộ checklist kỹ thuật vào mọi hợp đồng. Cần chọn yêu cầu có liên quan đến rủi ro và xác định rõ đâu là điều khoản bắt buộc, đâu là tiêu chí vận hành, đâu là bằng chứng và đâu là hướng dẫn triển khai.

## Cấu trúc tài liệu hợp đồng

Yêu cầu an toàn thông tin có thể nằm trong nhiều tài liệu. Cần xác định rõ tài liệu nào tạo nghĩa vụ, thứ tự ưu tiên khi có xung đột và cách sửa đổi.

- **Hợp đồng khung (MSA):** quy định quan hệ tổng thể, trách nhiệm, bảo mật, quyền audit, vi phạm, bồi thường và chấm dứt.
- **Mô tả dịch vụ/SOW:** xác định dịch vụ, hệ thống, địa điểm, phạm vi công việc, bàn giao và trách nhiệm vận hành.
- **Phụ lục an toàn thông tin (Security Schedule):** mô tả các kiểm soát, tiêu chí kỹ thuật, báo cáo, sự cố và quyền đánh giá.
- **Thỏa thuận xử lý dữ liệu (DPA):** quy định vai trò, chỉ dẫn xử lý, loại dữ liệu, mục đích, nhà cung cấp phụ, quyền cá nhân và nghĩa vụ liên quan khi áp dụng.
- **Thỏa thuận mức dịch vụ (SLA):** quy định mức sẵn sàng, thời gian phản hồi, khôi phục, hỗ trợ và cách đo.
- **Kế hoạch liên tục/khôi phục:** mô tả phối hợp, phụ thuộc, mục tiêu phục hồi và thử nghiệm.
- **Quy tắc sử dụng và truy cập:** quy định cách sử dụng tài khoản, thiết bị, mạng và môi trường của khách hàng.

Các tài liệu cần thống nhất thuật ngữ, phạm vi và thời hạn. Nếu SLA yêu cầu khôi phục trong một khoảng thời gian nhưng phụ lục bảo mật không yêu cầu kiểm thử khôi phục, tổ chức có thể thiếu bằng chứng để xác nhận khả năng đáp ứng. Nếu DPA và Security Schedule có quy định khác nhau về thông báo sự cố, hợp đồng cần quy định rõ điều khoản nào áp dụng và cách giải quyết xung đột.

## Nhóm điều khoản an toàn thông tin cốt lõi

### 1. Chính sách, governance và đầu mối trách nhiệm

Nhà cung cấp cần duy trì chương trình an toàn thông tin phù hợp với dịch vụ, chỉ định đầu mối chịu trách nhiệm và thông báo thay đổi trọng yếu. Có thể yêu cầu:

- duy trì chính sách và tiêu chuẩn bảo mật được phê duyệt;
- phân công người chịu trách nhiệm an toàn thông tin và quyền riêng tư;
- đào tạo nhân sự có quyền truy cập;
- quản lý rủi ro và ngoại lệ;
- thông báo thay đổi ảnh hưởng đáng kể đến kiểm soát hoặc dịch vụ;
- cung cấp thông tin về trạng thái kiểm soát theo chu kỳ đã thống nhất.

Không nên chỉ yêu cầu nhà cung cấp “tuân thủ mọi chính sách của khách hàng” nếu chưa xác định chính sách nào được cung cấp, áp dụng cho phạm vi nào và cách xử lý thay đổi. Các chính sách liên quan nên được đính kèm hoặc tham chiếu đến phiên bản cụ thể.

### 2. Quản lý danh tính và quyền truy cập

Điều khoản có thể yêu cầu:

- cấp tài khoản riêng cho từng người và cấm chia sẻ thông tin xác thực;
- áp dụng MFA cho tài khoản quản trị, truy cập từ xa và các trường hợp rủi ro cao;
- cấp quyền theo nguyên tắc tối thiểu và đúng mục đích;
- giới hạn truy cập theo hệ thống, môi trường và thời hạn;
- rà soát quyền định kỳ và thu hồi ngay khi không còn nhu cầu;
- quản lý tài khoản dịch vụ, khóa, token và bí mật;
- ghi log hoạt động quản trị và truy cập dữ liệu trọng yếu;
- thông báo trước khi sử dụng quyền hỗ trợ đặc biệt nếu dịch vụ cho phép.

Nếu nhà cung cấp cần truy cập khẩn cấp, hợp đồng hoặc quy trình vận hành cần quy định điều kiện kích hoạt, người phê duyệt, thời hạn, giám sát và rà soát sau truy cập.

### 3. Bảo vệ dữ liệu và quyền riêng tư

Điều khoản nên xác định loại dữ liệu, mục đích, vai trò của các bên, địa điểm xử lý, bên nhận và giới hạn sử dụng. Các yêu cầu thường gồm:

- chỉ xử lý dữ liệu theo chỉ dẫn và mục đích đã thỏa thuận;
- không sử dụng dữ liệu khách hàng cho mục đích riêng nếu chưa có căn cứ và thỏa thuận phù hợp;
- phân loại và giới hạn truy cập dữ liệu;
- mã hóa khi truyền và lưu trữ theo mức rủi ro;
- bảo vệ khóa mã hóa và bí mật;
- kiểm soát xuất, chia sẻ, sao chép và sử dụng dữ liệu trong môi trường thử nghiệm;
- hỗ trợ yêu cầu của cá nhân và nghĩa vụ liên quan theo phân công;
- lưu giữ, trả lại và xóa dữ liệu theo thời hạn và điều kiện đã thỏa thuận.

Điều khoản cần làm rõ dữ liệu nào được coi là dữ liệu khách hàng, dữ liệu dịch vụ, log vận hành, dữ liệu telemetry và dữ liệu do nhà cung cấp tạo ra. Không nên giả định mọi loại log hoặc bản sao đều nằm ngoài phạm vi bảo vệ.

### 4. Quản lý lỗ hổng và bản vá

Hợp đồng có thể yêu cầu nhà cung cấp duy trì quy trình nhận diện, phân loại, ưu tiên và xử lý lỗ hổng; thông báo khi phát hiện lỗ hổng ảnh hưởng dịch vụ; cung cấp kế hoạch xử lý và báo cáo tiến độ.

Thời hạn khắc phục cần được xác định theo mức nghiêm trọng, mức phơi bày và khả năng khai thác, đồng thời tính đến quy trình thay đổi an toàn. Nếu không thể khắc phục trong thời hạn, nhà cung cấp cần thông báo, nêu lý do, biện pháp bù trừ, ngày xử lý dự kiến và người phê duyệt ngoại lệ. Tổ chức cần có quyền xem xét rủi ro còn lại và yêu cầu chuyển cấp.

### 5. Phát triển phần mềm và quản lý thay đổi

Với nhà cung cấp phát triển hoặc tùy chỉnh phần mềm, có thể yêu cầu:

- quy trình phát triển an toàn và rà soát mã;
- kiểm tra thành phần phụ thuộc và quản lý lỗ hổng;
- tách biệt môi trường phát triển, thử nghiệm và sản xuất;
- kiểm soát bí mật, khóa và thông tin xác thực;
- kiểm thử bảo mật trước phát hành theo mức rủi ro;
- quản lý thay đổi, phê duyệt và khả năng quay lui;
- thông báo thay đổi có ảnh hưởng đến dữ liệu, kiến trúc hoặc kiểm soát;
- xử lý lỗi bảo mật và cung cấp bản vá.

Phạm vi kiểm thử, quyền nhận báo cáo và điều kiện kiểm thử trên môi trường thật cần được thỏa thuận để không làm gián đoạn dịch vụ hoặc ảnh hưởng đến dữ liệu của khách hàng khác.

### 6. Ghi log, giám sát và bảo toàn bằng chứng

Hợp đồng nên quy định loại sự kiện cần ghi nhận, phạm vi nguồn log, thời hạn lưu, khả năng truy xuất và trách nhiệm cung cấp khi điều tra. Có thể bao gồm truy cập quản trị, thay đổi cấu hình, truy cập dữ liệu trọng yếu, sự kiện xác thực và thao tác hỗ trợ từ xa.

Không nhất thiết chia sẻ toàn bộ log thô nếu có thể lộ dữ liệu của khách hàng khác hoặc thông tin nhạy cảm của nhà cung cấp. Hai bên có thể thống nhất báo cáo, trích xuất có kiểm soát, quyền kiểm tra hoặc cơ chế cung cấp dữ liệu khi có sự cố. Cần xác định thời hạn phản hồi và cách bảo toàn bằng chứng.

### 7. Thông báo và phối hợp ứng phó sự cố

Điều khoản sự cố cần nêu rõ:

- sự kiện nào được coi là sự cố an toàn thông tin hoặc sự cố dữ liệu liên quan đến dịch vụ;
- đầu mối và kênh thông báo hoạt động liên tục;
- thời hạn thông báo ban đầu và mốc cập nhật tiếp theo;
- nội dung tối thiểu của thông báo;
- trách nhiệm ngăn chặn, điều tra, bảo toàn bằng chứng và khắc phục;
- cơ chế phối hợp truyền thông và thông báo cho bên liên quan;
- hỗ trợ điều tra độc lập hoặc cơ quan có thẩm quyền khi phù hợp;
- báo cáo nguyên nhân gốc và hành động ngăn tái diễn.

Thời hạn hợp đồng cần được xác định theo mức rủi ro và đủ sớm để khách hàng thực hiện nghĩa vụ của mình. Không nên mặc định một con số áp dụng cho mọi hợp đồng; cần đối chiếu nghĩa vụ pháp lý, vai trò của các bên và thời gian mà tổ chức cần để đánh giá, quyết định và thông báo.

### 8. Tính liên tục kinh doanh và khôi phục thảm họa

Với dịch vụ quan trọng, hợp đồng cần xác định mục tiêu thời gian khôi phục (RTO), mục tiêu điểm khôi phục (RPO), mức sẵn sàng, quy trình thông báo gián đoạn, phương án dự phòng và trách nhiệm phối hợp.

Yêu cầu có thể gồm:

- duy trì kế hoạch BCP/DR được phê duyệt;
- sao lưu và bảo vệ bản sao khỏi sửa đổi hoặc xóa trái phép;
- kiểm thử khôi phục theo chu kỳ và sau thay đổi lớn;
- cung cấp kết quả thử nghiệm và kế hoạch khắc phục;
- thông báo khi phụ thuộc trọng yếu không đáp ứng;
- tham gia diễn tập chung khi dịch vụ có vai trò thiết yếu;
- duy trì phương án bàn giao hoặc chuyển đổi khi dịch vụ ngừng.

RTO/RPO cần phù hợp với tác động kinh doanh và kiến trúc thực tế. Cam kết trên giấy không chứng minh khả năng khôi phục; tổ chức cần xem kết quả kiểm thử và thời gian phục hồi đã đạt trong thực tế.

### 9. Nhân sự và an ninh vật lý

Nhà cung cấp cần quản lý nhân sự có quyền truy cập vào dữ liệu hoặc hệ thống, bao gồm kiểm tra phù hợp với pháp luật, cam kết bảo mật, đào tạo, thay đổi vai trò và thu hồi quyền khi nghỉ việc. Điều khoản có thể yêu cầu kiểm soát ra vào cơ sở, bảo vệ thiết bị, quản lý khách và xử lý phương tiện lưu trữ.

Yêu cầu kiểm tra lý lịch cần phù hợp với luật lao động, quyền riêng tư, địa điểm và vai trò công việc. Hợp đồng nên mô tả kết quả hoặc tiêu chí cần đáp ứng thay vì yêu cầu thu thập thông tin cá nhân vượt mức cần thiết.

### 10. Nhà cung cấp phụ và chuỗi cung ứng

Nhà cung cấp chính cần chịu trách nhiệm về dịch vụ phụ trợ trong phạm vi hợp đồng và bảo đảm nghĩa vụ an toàn thông tin được chuyển tiếp đến nhà cung cấp phụ phù hợp. Điều khoản có thể yêu cầu:

- công khai danh sách nhà cung cấp phụ và dịch vụ họ thực hiện;
- thông báo trước khi thêm hoặc thay đổi nhà cung cấp phụ;
- cơ chế phản đối hoặc yêu cầu đánh giá khi thay đổi làm tăng rủi ro;
- áp dụng nghĩa vụ bảo mật, bảo vệ dữ liệu, sự cố và xóa dữ liệu tương đương;
- duy trì danh sách vị trí xử lý và luồng dữ liệu;
- cung cấp bằng chứng thẩm định và giám sát nhà cung cấp phụ.

Việc chuyển nghĩa vụ xuống chuỗi cung ứng không làm nhà cung cấp chính tự động hết trách nhiệm với khách hàng. Hợp đồng cần nêu rõ trách nhiệm phối hợp và xử lý khi nhà cung cấp phụ không đáp ứng.

## SLA, chỉ số và cơ chế khắc phục

Yêu cầu an toàn thông tin cần được gắn với chỉ số hoặc tiêu chí theo dõi khi phù hợp. Chỉ số phải có định nghĩa, nguồn dữ liệu, cách tính, tần suất báo cáo và ngưỡng chuyển cấp.

| Chỉ số hoặc cam kết | Cách theo dõi | Lưu ý |
|---|---|---|
| Mức sẵn sàng dịch vụ | Báo cáo uptime theo kỳ và phương pháp đo đã thống nhất | Quy định bảo trì loại trừ, sự kiện ngoài kiểm soát và nguồn đo |
| Thời gian xử lý lỗ hổng | Thời gian từ xác nhận đến khắc phục theo mức nghiêm trọng | Định nghĩa mức độ, điểm bắt đầu và ngoại lệ |
| Thời gian thông báo sự cố | Thời gian từ khi nhà cung cấp biết hoặc có căn cứ hợp lý về sự cố đến thông báo | Không để cách định nghĩa thời điểm nhận biết làm trì hoãn thông báo |
| Bao phủ MFA/quyền truy cập | Tỷ lệ tài khoản thuộc phạm vi đáp ứng tiêu chí | Phải xác định mẫu số và tài khoản ngoại lệ |
| Kết quả khôi phục | RTO/RPO thực tế trong thử nghiệm | Báo cáo lỗi, phạm vi thử nghiệm và kế hoạch khắc phục |
| Hoàn thành hành động audit | Tỷ lệ hành động hoàn tất và được xác minh | Không chỉ dùng trạng thái do nhà cung cấp tự khai báo |

Khi không đạt chỉ số, hợp đồng cần quy định quy trình thông báo, phân tích nguyên nhân, kế hoạch khắc phục, thời hạn, quyền xác minh và cơ chế chuyển cấp. Service credit hoặc biện pháp thương mại có thể được dùng cho vi phạm SLA, nhưng không nên coi khoản tín dụng dịch vụ là biện pháp thay thế cho xử lý rủi ro an toàn thông tin. Các chế tài, giới hạn trách nhiệm và quyền chấm dứt cần được pháp chế xem xét trong bối cảnh hợp đồng tổng thể.

## Quyền audit và nhận bằng chứng assurance

Tổ chức cần có khả năng xác minh nhà cung cấp đáp ứng yêu cầu. Quyền audit có thể gồm:

- nhận báo cáo kiểm toán hoặc chứng nhận độc lập;
- nhận bản tóm tắt kết quả kiểm thử bảo mật và kiểm thử khôi phục;
- yêu cầu kế hoạch khắc phục đối với phát hiện trọng yếu;
- yêu cầu trả lời bảng câu hỏi và cung cấp bằng chứng theo phạm vi;
- thực hiện đánh giá tại chỗ hoặc từ xa trong điều kiện đã thỏa thuận;
- kiểm tra các kiểm soát có liên quan đến dịch vụ và dữ liệu của tổ chức;
- đánh giá lại sau sự cố hoặc thay đổi trọng yếu.

Quyền audit cần cân bằng với bảo mật của nhà cung cấp, dữ liệu của khách hàng khác, an toàn vận hành và tính bảo mật của thông tin kiểm toán. Hai bên có thể dùng báo cáo độc lập thay cho kiểm tra trực tiếp khi báo cáo bao phủ đúng pháp nhân, dịch vụ, địa điểm, thời kỳ và tiêu chí. Cần xem xét ngoại lệ, ý kiến của bên đánh giá, kiểm soát bổ sung phía khách hàng và các hệ thống ngoài phạm vi.

Không nên chấp nhận một chứng nhận chung như bằng chứng duy nhất cho mọi yêu cầu. Chứng nhận có thể chỉ bao phủ một hệ thống hoặc một địa điểm; một số yêu cầu hợp đồng như thời hạn thông báo sự cố, xóa dữ liệu hoặc hỗ trợ quyền cá nhân có thể cần bằng chứng riêng.

## Quản lý ngoại lệ và thay đổi hợp đồng

Nhà cung cấp có thể không đáp ứng một yêu cầu do giới hạn kỹ thuật, kiến trúc đa thuê bao, phụ thuộc bên thứ ba hoặc chi phí. Ngoại lệ cần được xử lý có cấu trúc:

1. nhà cung cấp mô tả yêu cầu không đáp ứng và lý do;
2. cung cấp phạm vi, thời gian và hệ thống bị ảnh hưởng;
3. đề xuất biện pháp thay thế hoặc bù trừ;
4. đánh giá rủi ro còn lại và tác động đến nghĩa vụ;
5. chủ sở hữu rủi ro và người có thẩm quyền xem xét/chấp nhận;
6. ghi thời hạn, điều kiện, chỉ báo và ngày rà soát;
7. đưa ngoại lệ vào kế hoạch khắc phục hoặc quyết định gia hạn.

Không nên để ngoại lệ tồn tại vô thời hạn hoặc được chấp thuận bằng trao đổi miệng. Nếu rủi ro vượt khẩu vị hoặc ảnh hưởng nghĩa vụ bắt buộc, cần chuyển cấp và xem xét thay đổi phạm vi, biện pháp hoặc lựa chọn nhà cung cấp.

Thay đổi hợp đồng cần được kích hoạt khi dịch vụ mở rộng, thêm dữ liệu, thêm vị trí xử lý, thay đổi nhà cung cấp phụ, thay đổi quyền truy cập hoặc có nghĩa vụ mới. Mỗi thay đổi cần đánh giá ảnh hưởng đến điều khoản, phụ lục, SLA, DPA, RTO/RPO và bằng chứng.

## Quản trị vòng đời hợp đồng bên thứ ba

Yêu cầu an toàn thông tin cần được quản lý từ khâu đề xuất mua sắm đến khi kết thúc dịch vụ.

1. **Trước khi lựa chọn:** phân loại nhà cung cấp, xác định dữ liệu và quyền truy cập, đánh giá rủi ro và yêu cầu tối thiểu.
2. **Thẩm định:** kiểm tra năng lực, kiểm soát, lịch sử sự cố, báo cáo assurance, nhà cung cấp phụ và phụ thuộc.
3. **Đàm phán:** chuyển rủi ro thành điều khoản cụ thể; thống nhất phạm vi, bằng chứng, thời hạn và cơ chế xử lý vi phạm.
4. **Phê duyệt:** pháp chế, an toàn thông tin, quyền riêng tư, chủ sở hữu nghiệp vụ và mua sắm rà soát theo vai trò.
5. **Onboarding:** xác nhận tài khoản, kết nối, dữ liệu, cấu hình, đầu mối sự cố và bằng chứng ban đầu.
6. **Vận hành:** theo dõi SLA, sự cố, lỗ hổng, quyền truy cập, báo cáo assurance và thay đổi.
7. **Rà soát/gia hạn:** đánh giá lại rủi ro, hiệu lực điều khoản, ngoại lệ và mức độ cần thiết của dịch vụ.
8. **Kết thúc:** thu hồi quyền, trả/xóa dữ liệu, bàn giao tài sản, xử lý bản sao, xác nhận hoàn tất và lưu hồ sơ.

~~~mermaid
flowchart TD
    A[Đề xuất sử dụng nhà cung cấp] --> B[Phân loại và đánh giá rủi ro]
    B --> C[Thẩm định kiểm soát và chuỗi cung ứng]
    C --> D[Soạn/đàm phán điều khoản bảo mật]
    D --> E[Phê duyệt và ký kết]
    E --> F[Onboarding và xác minh kiểm soát]
    F --> G[Giám sát SLA, sự cố và bằng chứng]
    G --> H{Gia hạn hoặc thay đổi?}
    H -->|Có| I[Đánh giá lại rủi ro và cập nhật hợp đồng]
    I --> G
    H -->|Không| J[Thoát dịch vụ, thu hồi quyền và xử lý dữ liệu]
    J --> K[Xác minh và lưu hồ sơ]
~~~

Mỗi giai đoạn cần có cổng phê duyệt phù hợp. Không nên cấp quyền truy cập dữ liệu hoặc môi trường sản xuất trước khi các điều kiện bảo mật quan trọng, đầu mối vận hành và quy trình sự cố được xác nhận.

## Vai trò và phê duyệt nội bộ

| Vai trò | Trách nhiệm trong yêu cầu hợp đồng |
|---|---|
| Chủ sở hữu nghiệp vụ/dịch vụ | Xác định nhu cầu, mức độ trọng yếu, phạm vi dịch vụ và rủi ro chấp nhận được |
| Quản lý nhà cung cấp/mua sắm | Điều phối quy trình lựa chọn, thương mại, theo dõi hợp đồng và thay đổi |
| An toàn thông tin | Xác định baseline kiểm soát, đánh giá bằng chứng và yêu cầu xử lý rủi ro kỹ thuật |
| Pháp chế | Rà soát tính ràng buộc, thứ tự ưu tiên, vi phạm, trách nhiệm và quyền theo hợp đồng |
| Quyền riêng tư/tuân thủ | Xác định yêu cầu dữ liệu, vai trò, thông báo, chuyển dữ liệu và nghĩa vụ áp dụng |
| Vận hành/kiến trúc | Xác nhận khả năng tích hợp, giám sát, khôi phục và bàn giao |
| Chủ sở hữu rủi ro/người phê duyệt | Quyết định ngoại lệ và chấp nhận rủi ro trong đúng thẩm quyền |
| Kiểm toán nội bộ/assurance | Đánh giá độc lập governance và bằng chứng; không thay thế người đàm phán hoặc chủ sở hữu hợp đồng |

Không nên để một bộ phận tự đặt yêu cầu, tự chấp nhận mọi ngoại lệ và tự xác nhận hiệu lực mà không có rà soát phù hợp. Các yêu cầu quan trọng cần có sự tham gia của nghiệp vụ, kỹ thuật, an toàn thông tin, pháp chế và quyền riêng tư theo phạm vi.

## Điều khoản khi kết thúc hoặc chuyển đổi dịch vụ

Thoát dịch vụ (exit) cần được thiết kế từ khi ký hợp đồng. Các yêu cầu có thể gồm:

- hỗ trợ chuyển dữ liệu ở định dạng và thời hạn đã thống nhất;
- trả lại tài sản, thiết bị, tài liệu và thông tin xác thực;
- thu hồi tài khoản, khóa, token, VPN và quyền hỗ trợ;
- xóa dữ liệu khỏi hệ thống chính, bản sao và môi trường liên quan theo thỏa thuận;
- xử lý dữ liệu phải lưu lại do nghĩa vụ hợp lệ và giới hạn truy cập;
- cung cấp xác nhận xóa hoặc báo cáo ngoại lệ;
- duy trì hỗ trợ chuyển tiếp trong thời gian xác định;
- bảo toàn bằng chứng và phối hợp điều tra các sự cố còn mở;
- chuyển giao cấu hình, tài liệu vận hành và kiến thức cần thiết;
- xác định chi phí, thời gian và trách nhiệm trong giai đoạn chuyển đổi.

Nếu dịch vụ không có phương án thay thế hoặc dữ liệu không thể chuyển dễ dàng, rủi ro phụ thuộc nhà cung cấp có thể rất cao. Tổ chức cần kiểm tra khả năng xuất dữ liệu, tính tương thích, thời gian chuyển đổi và kế hoạch vận hành trong giai đoạn chuyển tiếp.

## Ví dụ: hợp đồng dịch vụ SaaS xử lý dữ liệu khách hàng

Một doanh nghiệp thuê nhà cung cấp SaaS quản lý yêu cầu hỗ trợ và thông tin khách hàng. Dịch vụ lưu dữ liệu liên hệ, lịch sử giao dịch, nội dung trao đổi và tệp đính kèm. Nhân viên nhà cung cấp có thể truy cập môi trường để hỗ trợ khi có yêu cầu.

Trong thẩm định, doanh nghiệp xác định dịch vụ có mức rủi ro cao vì xử lý dữ liệu khách hàng và có quyền hỗ trợ. Nhóm an toàn thông tin yêu cầu tài khoản riêng, MFA cho truy cập quản trị, quyền có thời hạn, log phiên hỗ trợ và rà soát quyền. Nhóm quyền riêng tư yêu cầu giới hạn mục đích, danh sách nhà cung cấp phụ, vị trí xử lý, hỗ trợ yêu cầu cá nhân, thời hạn lưu giữ và xóa. Nhóm vận hành xác định SLA, RTO/RPO, quy trình thông báo gián đoạn và kiểm thử khôi phục.

Phụ lục bảo mật quy định nhà cung cấp phải thông báo sự cố trong thời hạn đã thống nhất kể từ khi phát hiện hoặc có căn cứ hợp lý về sự cố ảnh hưởng dịch vụ; thông báo ban đầu nêu thông tin đã biết, phạm vi sơ bộ và đầu mối phối hợp; các bản cập nhật tiếp theo cung cấp tiến độ điều tra và biện pháp. Điều khoản cũng yêu cầu bảo toàn log, phối hợp điều tra và cung cấp báo cáo nguyên nhân gốc.

Trước khi đưa vào vận hành, hai bên xác minh cấu hình MFA, quy trình cấp quyền hỗ trợ, danh sách nhà cung cấp phụ và đầu mối sự cố. Trong vận hành, doanh nghiệp nhận báo cáo định kỳ về SLA, lỗ hổng và hành động audit. Khi nhà cung cấp đề xuất chuyển một phần dữ liệu sang vùng xử lý mới, thay đổi được đưa qua quy trình đánh giá lại và phụ lục hợp đồng được cập nhật trước khi triển khai.

Khi chấm dứt, nhà cung cấp phải hỗ trợ xuất dữ liệu, thu hồi quyền, xóa dữ liệu theo phạm vi và cung cấp xác nhận. Doanh nghiệp kiểm tra mẫu dữ liệu đã xuất, quyền đã thu hồi và bằng chứng xóa trước khi đóng hồ sơ. Ví dụ cho thấy điều khoản chỉ có giá trị khi được kết nối với quy trình thẩm định, onboarding, giám sát và exit.

## Những sai lầm thường gặp

- **Dùng một phụ lục cho mọi nhà cung cấp:** không phản ánh mức dữ liệu, quyền truy cập và tính trọng yếu khác nhau.
- **Dùng ngôn ngữ chung chung:** không có phạm vi, thời hạn, tiêu chí đạt hoặc bằng chứng.
- **Chỉ tập trung vào bảo mật dữ liệu:** bỏ qua tính sẵn sàng, khôi phục, nhà cung cấp phụ và thoát dịch vụ.
- **Không phân định shared responsibility:** khách hàng và nhà cung cấp đều giả định bên kia chịu trách nhiệm.
- **Không thống nhất thời hạn thông báo sự cố:** thời hạn hợp đồng không đủ để tổ chức thực hiện nghĩa vụ của mình.
- **Chấp nhận chứng nhận như bằng chứng toàn diện:** không kiểm tra phạm vi, thời kỳ, ngoại lệ và kiểm soát phía khách hàng.
- **Bỏ qua nhà cung cấp phụ:** không biết dữ liệu và quyền truy cập tiếp tục được chuyển đến đâu.
- **Không đặt quyền audit hoặc bằng chứng thay thế:** không thể xác minh kiểm soát khi có nghi vấn.
- **Không quản lý ngoại lệ:** yêu cầu không đáp ứng được chấp nhận vô thời hạn hoặc không có người chịu trách nhiệm.
- **Chỉ kiểm tra khi ký hợp đồng:** không theo dõi thay đổi, sự cố và hiệu lực trong vận hành.
- **Không lập kế hoạch exit:** dữ liệu, tài khoản hoặc phụ thuộc còn tồn tại sau khi dịch vụ kết thúc.
- **Coi chế tài thương mại là biện pháp bảo mật:** nhận service credit nhưng rủi ro kỹ thuật vẫn chưa được xử lý.

## Tự kiểm tra yêu cầu an toàn thông tin trong hợp đồng

Trước khi phê duyệt hợp đồng, hãy xác nhận nhà cung cấp đã được phân loại theo rủi ro; dịch vụ, dữ liệu, quyền truy cập và vị trí xử lý được mô tả; trách nhiệm giữa khách hàng, nhà cung cấp và nhà cung cấp phụ rõ ràng; yêu cầu được viết cụ thể và kiểm chứng được; các điều khoản về danh tính, dữ liệu, lỗ hổng, thay đổi, log, sự cố và BCP/DR phù hợp; SLA và chỉ số có định nghĩa, nguồn đo và ngưỡng chuyển cấp; quyền nhận bằng chứng và audit đủ dùng; ngoại lệ có đánh giá, phê duyệt và thời hạn; tài liệu hợp đồng không mâu thuẫn; cơ chế thay đổi và gia hạn được quy định; và kế hoạch exit bao gồm thu hồi quyền, trả/xóa dữ liệu cùng xác minh. Nếu tổ chức không thể xác định ai chịu trách nhiệm, bằng chứng nào chứng minh yêu cầu được đáp ứng hoặc cách xử lý khi nhà cung cấp không tuân thủ, điều khoản chưa đủ để hỗ trợ governance rủi ro bên thứ ba.
