# Khả năng phát hiện

Khi đánh giá rủi ro an toàn thông tin, tổ chức thường xem xét sự kiện có thể xảy ra, hậu quả nếu sự kiện xảy ra và mức độ kiểm soát hiện có. Tuy nhiên, hai tình huống có cùng khả năng xảy ra và tác động vẫn có thể dẫn đến mức rủi ro khác nhau: một tình huống được phát hiện gần như ngay lập tức có thể được khoanh vùng trước khi gây thiệt hại lớn, trong khi tình huống khác tồn tại âm thầm nhiều tuần khiến dữ liệu bị truy cập hoặc dịch vụ bị thao túng trong thời gian dài.

**Khả năng phát hiện (detectability)** mô tả mức độ tổ chức có thể nhận biết một mối đe dọa, điểm yếu, hành vi bất thường hoặc sự kiện rủi ro trong khoảng thời gian đủ hữu ích để xác minh, ngăn chặn và hạn chế hậu quả. Việc đánh giá cần xem xét tín hiệu có tồn tại hay không, hệ thống có quan sát được tín hiệu, cảnh báo có đủ chính xác và người chịu trách nhiệm có thể hành động kịp thời hay không.

Trong SECURITY_GOVERNANCE_RISK, khả năng phát hiện hỗ trợ đánh giá rủi ro định tính, xem xét hiệu quả kiểm soát, xác định nhu cầu giám sát và lựa chọn biện pháp ứng phó. Kết quả cần được liên kết với tài sản, kịch bản rủi ro, khẩu vị rủi ro, trách nhiệm và bằng chứng vận hành.

## 1. Khả năng phát hiện là gì?

Khả năng phát hiện trả lời câu hỏi: **Nếu một sự kiện hoặc dấu hiệu rủi ro xuất hiện, tổ chức có thể nhận biết nó đủ sớm và đủ tin cậy để hành động hay không?**

Đánh giá không chỉ hỏi có công cụ giám sát hay không. Một hệ thống có thể ghi log rất nhiều nhưng không có quy tắc phát hiện phù hợp; một cảnh báo có thể được tạo ra nhưng bị chìm trong hàng nghìn cảnh báo nhiễu; hoặc đội vận hành có thể nhìn thấy tín hiệu nhưng không có người trực, quy trình phân loại và quyền xử lý.

Khả năng phát hiện thường phụ thuộc vào:

- **Khả năng quan sát:** sự kiện có tạo ra dấu vết hoặc tín hiệu mà tổ chức có thể thu thập không?
- **Độ bao phủ:** nguồn log, cảm biến và quy tắc có bao phủ đúng tài sản, tài khoản, luồng dữ liệu và môi trường không?
- **Chất lượng tín hiệu:** dữ liệu có đầy đủ, chính xác, đồng bộ thời gian và đủ ngữ cảnh không?
- **Năng lực phân tích:** hệ thống hoặc con người có nhận ra dấu hiệu bất thường và phân biệt với hoạt động hợp lệ không?
- **Thời gian phát hiện:** cảnh báo có xuất hiện trước khi tác động vượt giới hạn có thể chấp nhận không?
- **Khả năng phản hồi:** cảnh báo có đến đúng người và có quy trình để xác minh, chuyển cấp, ngăn chặn không?
- **Khả năng né tránh:** đối tượng gây rủi ro có thể xóa log, làm nhiễu tín hiệu, dùng tài khoản hợp lệ hoặc hoạt động dưới ngưỡng phát hiện không?

Một biện pháp phát hiện chỉ có giá trị khi nó vận hành trong bối cảnh thực tế và tạo cơ hội hành động. Tài liệu thiết kế, giấy phép công cụ hoặc cấu hình được khai báo chưa đủ chứng minh khả năng phát hiện hiệu quả.

## 2. Phân biệt khả năng phát hiện với khả năng xảy ra

Hai khái niệm này thường bị nhầm lẫn vì cùng được xem xét trong đánh giá rủi ro, nhưng chúng mô tả hai vấn đề khác nhau.

| Khía cạnh | Khả năng xảy ra (likelihood) | Khả năng phát hiện (detectability) |
|---|---|---|
| Câu hỏi | Sự kiện có thể xảy ra thường xuyên hoặc dễ đến mức nào? | Nếu dấu hiệu hoặc sự kiện xuất hiện, tổ chức có nhận biết kịp thời không? |
| Trọng tâm | Mối đe dọa, điểm yếu, mức phơi lộ, động cơ, điều kiện và lịch sử | Khả năng quan sát, độ bao phủ, phân tích, cảnh báo và phản hồi |
| Ví dụ | Tài khoản đặc quyền có thể bị chiếm đoạt do xác thực yếu | Hành vi sử dụng tài khoản sau khi bị chiếm đoạt có được nhận ra không? |
| Kết quả thấp | Sự kiện khó xảy ra theo khoảng thời gian tham chiếu | Có thể dễ phát hiện nếu sự kiện xuất hiện |
| Kết quả cao | Sự kiện có khả năng xảy ra cao | Có thể khó phát hiện nếu thang đo đang chấm mức khó phát hiện |

Một kịch bản có thể có khả năng xảy ra thấp nhưng rất khó phát hiện, chẳng hạn một hành vi lạm dụng quyền hiếm gặp nhưng không tạo log. Một kịch bản khác có thể xảy ra thường xuyên nhưng dễ phát hiện, chẳng hạn nhiều lần đăng nhập sai bị hệ thống định danh ghi nhận và cảnh báo.

Không nên dùng việc chưa phát hiện sự cố để kết luận khả năng xảy ra thấp. Không có cảnh báo có thể có nghĩa là sự kiện chưa xảy ra, nhưng cũng có thể là hệ thống không quan sát được, quy tắc chưa được cấu hình hoặc cảnh báo bị bỏ sót.

## 3. Phân biệt phát hiện, phòng ngừa và ứng phó

Các nhóm kiểm soát có quan hệ với nhau nhưng thực hiện chức năng khác nhau.

| Nhóm kiểm soát | Mục tiêu | Ví dụ |
|---|---|---|
| Phòng ngừa | Giảm khả năng sự kiện xảy ra hoặc làm khó hành vi gây hại | MFA, quyền tối thiểu, vá lỗi, phân tách mạng |
| Phát hiện | Nhận biết dấu hiệu hoặc sự kiện khi chúng xuất hiện | SIEM, EDR, giám sát truy cập, cảnh báo DLP |
| Ứng phó | Xác minh, khoanh vùng, loại bỏ nguyên nhân và khôi phục | Khóa tài khoản, cô lập thiết bị, thu hồi khóa, khôi phục dữ liệu |
| Phục hồi | Đưa dịch vụ về mức hoạt động chấp nhận được và giảm tác động kéo dài | Khôi phục từ bản sao lưu, chuyển vùng dự phòng, kiểm tra tính toàn vẹn |

Phòng ngừa tốt có thể làm giảm khả năng xảy ra, còn phát hiện và ứng phó tốt thường giúp rút ngắn thời gian tồn tại của sự kiện và hạn chế tác động. Không nên coi một công cụ phát hiện là biện pháp ngăn sự kiện xảy ra.

### Phát hiện trước và sau khi sự kiện xảy ra

Tín hiệu có thể được phát hiện ở nhiều thời điểm:

- **Dấu hiệu cảnh báo sớm:** cấu hình sai, lỗ hổng, hành vi dò quét hoặc thay đổi quyền bất thường được nhận ra trước khi có tác động rõ rệt.
- **Phát hiện trong khi sự kiện diễn ra:** hành vi truy cập trái phép, mã độc, truyền dữ liệu bất thường hoặc thao tác phá hoại được nhận ra khi đang xảy ra.
- **Phát hiện sau sự kiện:** tổ chức phát hiện qua kiểm toán, đối soát, khiếu nại khách hàng hoặc phân tích pháp chứng sau khi tác động đã xảy ra.

Phát hiện sau sự kiện vẫn có giá trị để điều tra và ngăn tái diễn, nhưng thường ít khả năng hạn chế thiệt hại của sự kiện đã hoàn tất. Khi đánh giá, cần xác định rõ mục tiêu là phát hiện dấu hiệu sớm, phát hiện trong thời gian xảy ra hay chỉ nhận biết sau khi có hậu quả.

## 4. Vì sao khả năng phát hiện quan trọng?

Thời gian một sự kiện không được nhận biết có thể quyết định phạm vi thiệt hại. Kẻ tấn công có thể duy trì quyền truy cập, mở rộng đặc quyền, thu thập dữ liệu hoặc phá hủy bản sao lưu nếu tổ chức không phát hiện kịp thời.

Đánh giá khả năng phát hiện giúp tổ chức:

- Xác định các kịch bản có thể tồn tại âm thầm hoặc bị bỏ sót.
- Ưu tiên đầu tư vào log, giám sát, phân tích và năng lực ứng phó.
- Đánh giá liệu kiểm soát phát hiện có hoạt động trên tài sản trọng yếu.
- Xác định thời gian phát hiện có phù hợp với mục tiêu phục hồi và nghĩa vụ không.
- Nhận diện điểm mù giữa các hệ thống, nhà cung cấp và môi trường.
- Đánh giá chất lượng cảnh báo, tỷ lệ cảnh báo nhiễu và nguy cơ bỏ sót.
- Xác định nhu cầu kiểm thử và diễn tập phát hiện.
- Hỗ trợ quyết định về rủi ro còn lại và chuyển cấp khi vượt khẩu vị.

Một tổ chức có thể có nhiều công cụ giám sát nhưng vẫn có khả năng phát hiện yếu nếu dữ liệu không được kết nối, cảnh báo không có chủ sở hữu hoặc phản hồi quá chậm. Do đó, đánh giá phải xem xét toàn bộ chuỗi từ tạo tín hiệu đến hành động.

## 5. Các yếu tố cấu thành khả năng phát hiện

### 5.1. Khả năng tạo và thu thập tín hiệu

Sự kiện phải tạo ra dấu vết có thể quan sát. Ví dụ, đăng nhập, thay đổi quyền, truy vấn dữ liệu, tải tệp, sửa cấu hình và kết nối mạng có thể tạo log. Nếu ứng dụng không ghi nhận thao tác quan trọng hoặc thiết bị không gửi telemetry, tổ chức có thể không có dữ liệu để phát hiện.

Các câu hỏi cần xem xét:

- Sự kiện quan trọng có được ghi nhận không?
- Log có bao gồm tài khoản, thời gian, nguồn, đích và hành động không?
- Nguồn log có bị tắt, sửa hoặc xóa bởi chính đối tượng cần giám sát không?
- Có thu thập được dữ liệu từ môi trường cloud, thiết bị đầu cuối, API và nhà cung cấp không?
- Dữ liệu có được đồng bộ thời gian để tái dựng chuỗi sự kiện không?

### 5.2. Độ bao phủ của giám sát

Một quy tắc phát hiện tốt vẫn không có tác dụng nếu tài sản hoặc luồng hoạt động nằm ngoài phạm vi thu thập. Cần xác định rõ tỷ lệ bao phủ theo tài sản, hệ thống, tài khoản, môi trường, loại sự kiện và nhóm dữ liệu.

Ví dụ, EDR có thể được cài trên máy trạm nhưng thiếu máy chủ cũ; SIEM có thể nhận log từ hệ thống định danh nhưng không nhận log từ ứng dụng; DLP có thể giám sát email nhưng không giám sát kênh tải dữ liệu lên dịch vụ đám mây.

### 5.3. Chất lượng và tính toàn vẹn của dữ liệu

Dữ liệu thiếu trường, sai định dạng, trễ, trùng lặp hoặc bị sửa đổi có thể làm giảm chất lượng phát hiện. Cần xem xét:

- Tính đầy đủ của trường dữ liệu.
- Tính chính xác của thời gian và định danh.
- Khả năng chuẩn hóa dữ liệu giữa các nguồn.
- Thời gian lưu giữ đủ cho điều tra.
- Quyền truy cập và bảo vệ log.
- Cơ chế phát hiện việc ngừng gửi hoặc thay đổi nguồn log.

### 5.4. Quy tắc và phân tích phát hiện

Tín hiệu thô cần được chuyển thành cảnh báo có ý nghĩa. Quy tắc có thể dựa trên ngưỡng, hành vi bất thường, tương quan nhiều nguồn, chỉ báo xâm nhập hoặc mô hình phân tích. Cần đánh giá quy tắc có bao phủ kịch bản thực tế và được cập nhật khi hành vi đe dọa thay đổi hay không.

Một quy tắc quá rộng có thể tạo nhiều cảnh báo giả; quy tắc quá hẹp có thể bỏ sót hành vi mới. Cả hai đều làm giảm khả năng phát hiện hữu ích.

### 5.5. Tốc độ phát hiện và thời gian phản hồi

Phát hiện sau vài phút có thể đủ cho một số sự kiện, nhưng quá chậm với hành vi đánh cắp phiên truy cập hoặc xóa dữ liệu. Cần so sánh thời gian phát hiện với tốc độ gây tác động và thời gian còn lại để ngăn chặn.

Thời gian phát hiện cần được phân biệt với thời gian xác minh, thời gian phản hồi và thời gian khôi phục. Một cảnh báo tạo ra nhanh nhưng được xem xét sau nhiều giờ vẫn có thể không giúp giảm thiệt hại.

### 5.6. Năng lực con người và quy trình

Khả năng phát hiện còn phụ thuộc vào người trực, kỹ năng phân tích, quyền truy cập, hướng dẫn xử lý và khả năng phối hợp. Nếu cảnh báo không được giao cho nhóm chịu trách nhiệm, không có quy tắc chuyển cấp hoặc không có người thay thế khi vắng mặt, khả năng phát hiện thực tế thấp hơn cấu hình kỹ thuật.

### 5.7. Khả năng chống né tránh và bảo vệ cơ chế phát hiện

Đối tượng gây rủi ro có thể sử dụng tài khoản hợp lệ, hoạt động ngoài giờ, chia nhỏ dữ liệu, dùng công cụ quản trị hợp pháp hoặc xóa dấu vết. Cơ chế phát hiện cần được bảo vệ bằng phân tách quyền, lưu log tập trung, kiểm soát thay đổi, cảnh báo khi telemetry ngừng hoạt động và kiểm tra độc lập.

## 6. Thang đánh giá khả năng phát hiện

Thuật ngữ “khả năng phát hiện” có thể được hiểu theo hai chiều. Một số phương pháp chấm điểm mức dễ phát hiện, trong khi phương pháp khác chấm xác suất hoặc năng lực phát hiện. Hai cách dùng có hướng điểm ngược nhau.

Để tránh nhầm lẫn, bài học này sử dụng thang **mức khó phát hiện**: điểm càng cao thì càng khó nhận biết kịp thời và rủi ro càng đáng quan tâm. Khi tổ chức dùng thang “khả năng phát hiện” theo nghĩa xác suất phát hiện, cần đảo chiều điểm và ghi rõ trong phương pháp.

### Thang mức khó phát hiện minh họa

| Điểm | Mức | Mô tả |
|---|---|---|
| 1 | Rất dễ phát hiện | Tín hiệu rõ, được thu thập liên tục, cảnh báo gần thời gian thực, có người chịu trách nhiệm và quy trình phản hồi đã kiểm thử |
| 2 | Dễ phát hiện | Phần lớn tài sản và hành vi liên quan được giám sát; cảnh báo thường đến kịp thời, còn một số giới hạn nhỏ về độ bao phủ hoặc ngữ cảnh |
| 3 | Trung bình | Có nguồn log và quy tắc phát hiện nhưng còn khoảng trống, cần phân tích thủ công hoặc có độ trễ đáng kể |
| 4 | Khó phát hiện | Nguồn dữ liệu không đầy đủ, cảnh báo không ổn định, nhiều hành vi không được bao phủ hoặc chỉ được nhận biết sau khi có tác động |
| 5 | Rất khó phát hiện | Thiếu telemetry quan trọng, đối tượng có thể xóa hoặc né dấu vết, không có cảnh báo hữu ích hoặc chỉ phát hiện qua điều tra hậu sự kiện |

Các mô tả trên là ví dụ. Tổ chức cần điều chỉnh theo mức rủi ro, loại tài sản, thời gian tham chiếu và năng lực giám sát. Không nên dùng điểm mà thiếu bằng chứng hoặc giả định.

### Nếu dùng thang xác suất phát hiện

Nếu phương pháp đặt điểm cao cho khả năng phát hiện cao, cần ghi rõ điểm đó là năng lực phát hiện tốt. Khi chuyển sang ma trận rủi ro, phải xác định cách diễn giải: phát hiện tốt thường giúp giảm thời gian tồn tại và tác động, còn phát hiện kém làm tăng nguy cơ hậu quả kéo dài. Không được cộng điểm phát hiện tốt vào điểm rủi ro như thể đó là yếu tố bất lợi.

### Không trộn hướng thang đo

Trong cùng một bộ đánh giá, không nên dùng điểm 5 là “rất dễ phát hiện” ở một biểu mẫu và “rất khó phát hiện” ở biểu mẫu khác. Tên trường, hướng điểm, mô tả và công thức tổng hợp phải nhất quán. Nếu thay đổi phương pháp, cần quản lý phiên bản và hướng dẫn chuyển đổi.

## 7. Cách đánh giá khả năng phát hiện cho một kịch bản

Đánh giá nên bắt đầu từ kịch bản cụ thể thay vì chấm điểm chung cho toàn bộ hệ thống.

### Bước 1: Mô tả sự kiện và tác động

Nêu rõ tài sản, mối đe dọa, điểm yếu, hành động có thể xảy ra và hậu quả. Ví dụ: kẻ tấn công chiếm đoạt tài khoản quản trị và truy cập dữ liệu khách hàng. Xác định sự kiện nào cần phát hiện: đăng nhập bất thường, thay đổi quyền, truy vấn dữ liệu lớn hoặc tải dữ liệu ra ngoài.

### Bước 2: Xác định thời điểm cần phát hiện

Làm rõ tổ chức cần nhận biết dấu hiệu trước sự kiện, trong khi sự kiện diễn ra hay sau khi sự kiện hoàn tất. Xác định khoảng thời gian tối đa để phát hiện mà vẫn có thể hạn chế hậu quả.

### Bước 3: Liệt kê tín hiệu và nguồn dữ liệu

Ghi nhận các nguồn có thể quan sát: log định danh, EDR, firewall, proxy, API gateway, ứng dụng, cơ sở dữ liệu, DLP, cloud audit log và báo cáo từ nhà cung cấp. Nêu rõ nguồn nào chưa có hoặc chưa được kết nối.

### Bước 4: Đánh giá độ bao phủ

Đối chiếu nguồn dữ liệu với toàn bộ tài sản, tài khoản, đường truy cập và hành động trong kịch bản. Xác định phần nào được giám sát, phần nào chỉ lấy mẫu và phần nào không có dữ liệu.

### Bước 5: Kiểm tra quy tắc và cảnh báo

Xem quy tắc có phát hiện đúng hành vi, có ngữ cảnh và có khả năng phân biệt hoạt động hợp lệ không. Kiểm tra lịch sử cảnh báo, cảnh báo giả, sự kiện bị bỏ sót và các thay đổi gần đây.

### Bước 6: Đánh giá thời gian và quy trình phản hồi

Đo thời gian từ khi sự kiện xảy ra đến khi được phát hiện, xác minh, giao việc và bắt đầu hành động. Xem xét trực ca, ngày nghỉ, năng lực xử lý, quyền hạn và tuyến chuyển cấp.

### Bước 7: Chấm mức khó phát hiện và ghi căn cứ

Áp dụng thang đo thống nhất. Ghi điểm, bằng chứng, giả định, độ tin cậy và những giới hạn chưa được xác minh. Nếu thiếu dữ liệu quan trọng, cần thể hiện mức độ không chắc chắn thay vì mặc định khả năng phát hiện tốt.

### Bước 8: Đề xuất cải thiện và đánh giá lại

Xác định khoảng trống cần khắc phục, người chịu trách nhiệm, thời hạn và cách kiểm thử. Sau khi triển khai, đánh giá lại bằng bằng chứng vận hành để xác định mức khó phát hiện đã giảm hay chưa.

### Luồng đánh giá

1. Xác định kịch bản và hậu quả.
2. Xác định dấu hiệu cần phát hiện và thời hạn hữu ích.
3. Lập danh sách nguồn dữ liệu.
4. Kiểm tra độ bao phủ và chất lượng telemetry.
5. Kiểm tra quy tắc, cảnh báo và khả năng né tránh.
6. Đo thời gian phát hiện và phản hồi.
7. Chấm mức khó phát hiện, ghi bằng chứng và độ tin cậy.
8. Giao hành động cải thiện và kiểm thử lại.

## 8. Bằng chứng dùng để đánh giá

Điểm đánh giá cần dựa trên bằng chứng kỹ thuật và vận hành. Những bằng chứng hữu ích gồm:

| Nhóm bằng chứng | Ví dụ | Câu hỏi xác minh |
|---|---|---|
| Kiến trúc giám sát | Sơ đồ nguồn log, luồng dữ liệu và nền tảng SIEM | Các nguồn quan trọng có thực sự kết nối không? |
| Cấu hình thu thập | Danh sách log, EDR, DLP, cloud audit và thời gian lưu | Có sự kiện nào không được ghi nhận hoặc lưu quá ngắn không? |
| Quy tắc phát hiện | Use case, ngưỡng, truy vấn, logic tương quan | Quy tắc có bao phủ hành vi trong kịch bản không? |
| Lịch sử cảnh báo | Cảnh báo, mức ưu tiên, thời điểm và kết quả xử lý | Cảnh báo có được xem xét và phân loại đúng hạn không? |
| Hồ sơ sự cố | Timeline, thời gian phát hiện, thời gian xác minh và khoanh vùng | Tổ chức đã phát hiện trước hay sau khi tác động xảy ra? |
| Kết quả kiểm thử | Purple team, diễn tập, mô phỏng tấn công và kiểm thử cảnh báo | Cơ chế có phát hiện được hành vi thử nghiệm không? |
| Quản lý nguồn log | Giám sát tình trạng gửi log và thay đổi cấu hình | Tổ chức có biết khi nguồn dữ liệu bị ngừng hoặc bị sửa không? |
| Năng lực vận hành | Lịch trực, playbook, phân công và đào tạo | Ai nhận cảnh báo và có quyền hành động không? |
| Bằng chứng nhà cung cấp | Báo cáo giám sát, SLA, thông báo sự cố và quyền truy cập | Tổ chức có nhận được tín hiệu cần thiết từ bên thứ ba không? |

Một chính sách ghi “giám sát liên tục” không chứng minh sự kiện được phát hiện liên tục. Cần xem cấu hình thực tế, dữ liệu vận hành, kết quả kiểm thử và hồ sơ xử lý.

## 9. Chỉ số đo lường khả năng phát hiện

Các chỉ số hỗ trợ đánh giá độ bao phủ, tốc độ và chất lượng phát hiện. Mỗi chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, người chịu trách nhiệm và tần suất đo.

### Mean Time to Detect (MTTD)

MTTD là thời gian trung bình từ khi sự kiện bắt đầu đến khi tổ chức phát hiện hoặc ghi nhận sự kiện theo định nghĩa đã chọn. Tổ chức cần nêu rõ mốc bắt đầu và kết thúc. Nếu thời điểm bắt đầu không biết chính xác, cần ghi cách ước lượng và mức độ tin cậy.

MTTD thấp thường cho thấy phát hiện nhanh hơn, nhưng không đủ để kết luận toàn bộ năng lực phát hiện tốt. Cần xem loại sự kiện, độ nghiêm trọng và tỷ lệ sự kiện không được phát hiện.

### Thời gian xác minh và phản hồi

Nên tách:

- Thời gian từ khi cảnh báo được tạo đến khi có người tiếp nhận.
- Thời gian từ khi tiếp nhận đến khi xác minh là sự kiện thật.
- Thời gian từ khi xác minh đến khi bắt đầu khoanh vùng hoặc ngăn chặn.

Việc tách các khoảng thời gian giúp xác định điểm nghẽn nằm ở công cụ, quy trình hay nguồn lực.

### Độ bao phủ phát hiện

Có thể đo tỷ lệ tài sản, tài khoản hoặc loại sự kiện quan trọng đã được bao phủ bởi nguồn telemetry và use case tương ứng. Cần xác định mẫu số rõ ràng. Tỷ lệ bao phủ thiết bị không đồng nghĩa tỷ lệ bao phủ hành vi; một máy chủ có EDR vẫn có thể thiếu log ứng dụng hoặc cơ sở dữ liệu.

### Tỷ lệ cảnh báo đúng và cảnh báo nhiễu

Tổ chức có thể theo dõi tỷ lệ cảnh báo được xác minh là có ý nghĩa, tỷ lệ cảnh báo giả và số cảnh báo không được xử lý. Cần phân biệt cảnh báo giả với cảnh báo hợp lệ nhưng không gây sự cố. Cảnh báo nhiễu quá nhiều có thể dẫn đến mệt mỏi cảnh báo và làm chậm việc phát hiện tín hiệu thật.

### Tỷ lệ kiểm thử phát hiện thành công

Đo số tình huống mô phỏng mà cơ chế giám sát phát hiện và chuyển đến đúng người. Kết quả cần nêu phạm vi kịch bản, điều kiện thử nghiệm, mức bao phủ và giới hạn của bài kiểm thử.

### Ví dụ bộ chỉ số

| Chỉ số | Cách diễn giải | Lưu ý |
|---|---|---|
| MTTD theo mức độ sự cố | Thời gian trung bình hoặc trung vị để phát hiện | Phân tích riêng sự cố nghiêm trọng và sự kiện thông thường |
| Tỷ lệ tài sản trọng yếu có telemetry | Mức bao phủ nguồn dữ liệu trên tài sản trọng yếu | Cần kiểm tra chất lượng và tính liên tục của log |
| Tỷ lệ use case được kiểm thử | Mức độ quy tắc phát hiện được xác minh | Kiểm thử phải đại diện cho hành vi thực tế |
| Tỷ lệ cảnh báo được xác minh đúng hạn | Năng lực tiếp nhận và phân loại | Cần tính cả cảnh báo tồn đọng |
| Tỷ lệ nguồn log ngừng gửi được phát hiện | Khả năng nhận biết điểm mù giám sát | Nguồn log im lặng có thể che giấu sự kiện |
| Tỷ lệ sự cố được phát hiện bởi giám sát chủ động | Mức đóng góp của cơ chế giám sát | Cần phân biệt với báo cáo của người dùng hoặc bên ngoài |

Không nên đặt một ngưỡng MTTD hoặc tỷ lệ bao phủ chung cho mọi tổ chức. Ngưỡng phù hợp phụ thuộc vào tốc độ gây tác động, mức trọng yếu, nghĩa vụ, nguồn lực và mục tiêu đã được phê duyệt.

## 10. Chất lượng cảnh báo và nguy cơ bỏ sót

Khả năng phát hiện không chỉ là tạo ra nhiều cảnh báo. Một hệ thống tạo hàng nghìn cảnh báo nhưng không chỉ ra điều gì cần ưu tiên có thể làm giảm khả năng nhận biết sự kiện quan trọng.

### False positive và false negative

- **False positive:** cảnh báo một hoạt động là đáng ngờ nhưng sau xác minh không đáp ứng tiêu chí sự kiện cần phát hiện.
- **False negative:** sự kiện hoặc hành vi cần phát hiện xảy ra nhưng cơ chế không tạo cảnh báo phù hợp.

False positive quá nhiều làm tăng tải công việc, gây mệt mỏi cảnh báo và có thể khiến nhân viên bỏ qua tín hiệu thật. False negative nguy hiểm vì tạo cảm giác an toàn giả và khiến sự kiện tồn tại lâu hơn.

Không thể đo chính xác mọi false negative chỉ bằng dữ liệu cảnh báo, vì những sự kiện bị bỏ sót thường không được biết đến. Có thể ước lượng bằng kiểm thử mô phỏng, threat hunting, rà soát sự cố, kiểm toán và so sánh nhiều nguồn dữ liệu.

### Cải thiện chất lượng cảnh báo

- Điều chỉnh ngưỡng dựa trên dữ liệu và bối cảnh.
- Kết hợp nhiều tín hiệu để giảm cảnh báo đơn lẻ thiếu ngữ cảnh.
- Bổ sung thông tin tài sản, chủ sở hữu, mức độ nhạy cảm và quyền hạn.
- Ưu tiên cảnh báo theo tác động và khả năng khai thác.
- Giao chủ sở hữu, thời hạn và playbook cho từng nhóm cảnh báo.
- Rà soát định kỳ cảnh báo tồn đọng, cảnh báo lặp và quy tắc lỗi thời.
- Kiểm thử cả tình huống bình thường lẫn tình huống tấn công.

## 11. Ví dụ khả năng phát hiện theo nhóm rủi ro

### Tài khoản và quyền truy cập

Sự kiện cần phát hiện có thể gồm đăng nhập từ vị trí bất thường, cấp quyền đặc quyền ngoài quy trình, sử dụng tài khoản dịch vụ sai mục đích hoặc đăng nhập sau khi tài khoản đã bị thu hồi. Nguồn dữ liệu gồm hệ thống IAM, hệ điều hành, VPN, PAM và ứng dụng.

Điểm mù thường gặp là tài khoản dùng chung, tài khoản cũ không có chủ sở hữu, log không liên kết được với người thực hiện hoặc cảnh báo không phân biệt được hoạt động quản trị hợp lệ.

### Rò rỉ dữ liệu

Sự kiện cần phát hiện có thể gồm tải lượng dữ liệu lớn, chia sẻ tệp ra ngoài, gửi dữ liệu đến dịch vụ chưa được phê duyệt hoặc truy vấn bất thường. Nguồn dữ liệu gồm DLP, proxy, email, cloud audit, API gateway và nhật ký cơ sở dữ liệu.

Khả năng phát hiện giảm nếu dữ liệu được mã hóa hoặc nén trước khi rời hệ thống, kênh chia sẻ không được giám sát hoặc tổ chức không biết đâu là dữ liệu nhạy cảm.

### Mã độc và ransomware

Sự kiện cần phát hiện gồm thực thi mã lạ, mã hóa hàng loạt tệp, tắt công cụ bảo vệ, di chuyển ngang hoặc xóa bản sao lưu. Nguồn dữ liệu gồm EDR, hệ điều hành, mạng, máy chủ sao lưu và nền tảng quản lý danh tính.

Nếu cảnh báo chỉ tập trung vào tệp độc hại đã biết, hành vi mới hoặc sử dụng công cụ hợp pháp có thể khó nhận ra. Cần kết hợp phát hiện theo hành vi và bảo vệ log.

### Thay đổi cấu hình cloud

Sự kiện cần phát hiện gồm mở công khai kho lưu trữ, thay đổi chính sách IAM, tắt ghi log hoặc tạo khóa truy cập bất thường. Nguồn dữ liệu gồm cloud audit log, cấu hình chuẩn, công cụ posture management và hệ thống quản lý thay đổi.

Điểm mù có thể xuất hiện khi tài khoản quản trị cloud nằm ngoài danh mục, log không được gửi về kho tập trung hoặc cảnh báo cấu hình không được chuyển đến chủ sở hữu dịch vụ.

### Nhà cung cấp và dịch vụ thuê ngoài

Sự kiện cần phát hiện gồm truy cập ngoài phạm vi, sự cố tại nhà cung cấp, thay đổi vị trí xử lý dữ liệu hoặc gián đoạn dịch vụ. Tổ chức cần xác định nhà cung cấp cung cấp những log, thông báo và bằng chứng nào, thời gian thông báo và cách chuyển cấp.

Nếu hợp đồng không quy định quyền nhận thông tin hoặc nhà cung cấp không chia sẻ telemetry cần thiết, tổ chức có thể không phát hiện được sự kiện cho đến khi khách hàng hoặc bên thứ ba phản ánh.

### Lạm dụng nội bộ

Sự kiện cần phát hiện gồm truy cập dữ liệu không thuộc nhiệm vụ, sao chép lượng lớn hồ sơ, thay đổi trái phép hoặc né tránh quy trình phê duyệt. Cần kết hợp log truy cập, phân loại dữ liệu, lịch sử quyền, phân tách nhiệm vụ và kiểm soát quyền riêng tư.

Phát hiện hành vi nội bộ phải được thực hiện theo thẩm quyền, mục đích hợp lệ và nguyên tắc giảm thiểu dữ liệu. Cần tránh giám sát quá mức hoặc kết luận dựa trên một dấu hiệu đơn lẻ.

## 12. Kiểm thử năng lực phát hiện

Kiểm thử giúp xác nhận cơ chế phát hiện hoạt động trên tình huống thực tế. Cấu hình tồn tại không chứng minh rằng cảnh báo sẽ xuất hiện khi hành vi xảy ra.

Các phương pháp có thể gồm:

- **Kiểm thử quy tắc:** tạo sự kiện thử nghiệm an toàn để xác nhận quy tắc tạo cảnh báo đúng.
- **Diễn tập tabletop:** mô phỏng sự kiện và kiểm tra luồng nhận biết, phân loại, chuyển cấp và quyết định.
- **Purple team:** phối hợp nhóm mô phỏng tấn công và nhóm phòng thủ để kiểm tra khả năng phát hiện theo kịch bản.
- **Threat hunting:** chủ động tìm dấu hiệu chưa tạo cảnh báo trong log và telemetry.
- **Kiểm tra nguồn log:** xác nhận log được gửi liên tục, đầy đủ và không bị mất.
- **Kiểm thử playbook:** xác minh cảnh báo đến đúng người, có hướng dẫn và quyền hành động.
- **Rà soát sau sự cố:** đối chiếu timeline thực tế với thời điểm tổ chức có thể phát hiện.

Kiểm thử phải được phê duyệt, giới hạn phạm vi và thực hiện an toàn. Không tạo hoạt động có thể làm gián đoạn dịch vụ hoặc ảnh hưởng dữ liệu thật ngoài phạm vi được cho phép. Kết quả cần ghi nhận kịch bản, điều kiện, tín hiệu mong đợi, tín hiệu thực tế, thời gian và điểm cần cải thiện.

## 13. Liên kết khả năng phát hiện với đánh giá rủi ro

Khả năng phát hiện có thể được dùng như một chiều đánh giá riêng hoặc như yếu tố ảnh hưởng đến tác động, tùy phương pháp của tổ chức. Điều quan trọng là quy tắc phải rõ ràng và tránh tính trùng.

### Cách dùng như một chiều riêng

Một ma trận có thể xem xét khả năng xảy ra, tác động và mức khó phát hiện. Cách này hữu ích khi tổ chức muốn nhận diện các kịch bản có thể tồn tại âm thầm. Phương pháp phải định nghĩa cách kết hợp các chiều và tránh giả định rằng mỗi chiều có trọng số bằng nhau.

### Cách dùng để điều chỉnh tác động

Một số phương pháp không chấm detectability riêng mà xem khả năng phát hiện và phản ứng trong ước lượng thời gian tồn tại, phạm vi lan rộng hoặc mức độ thiệt hại. Khi đó, cần nêu rõ phát hiện ảnh hưởng đến phần nào của kịch bản.

### Tránh tính trùng

Nếu đánh giá tác động đã giả định thời gian tồn tại dài do không có giám sát, không nên tiếp tục cộng thêm toàn bộ điểm bất lợi của detectability mà không có quy tắc. Ngược lại, nếu điểm rủi ro chưa tính đến hiệu quả phát hiện, cần nêu rõ cách sử dụng chiều này.

### Phân biệt rủi ro vốn có và rủi ro còn lại

Khi đánh giá rủi ro vốn có, phải xác định phương pháp đang giả định chưa có kiểm soát nào hoặc một tập điều kiện cơ sở cụ thể. Khi đánh giá rủi ro còn lại, cần xem các kiểm soát phát hiện thực sự đang vận hành và có bằng chứng. Không được giảm mức rủi ro chỉ vì tổ chức đã mua công cụ nhưng chưa triển khai hoặc chưa kiểm thử.

## 14. Từ kết quả đánh giá đến kế hoạch cải thiện

Nếu một kịch bản khó phát hiện, tổ chức cần xác định điểm yếu cụ thể và hành động phù hợp. Không phải mọi trường hợp đều cần mua thêm công cụ; đôi khi vấn đề nằm ở chủ sở hữu, quy trình hoặc cấu hình.

Các biện pháp cải thiện có thể gồm:

- Bổ sung log cho hành động nhạy cảm và tài khoản đặc quyền.
- Kết nối nguồn log quan trọng về nền tảng giám sát tập trung.
- Chuẩn hóa thời gian, định danh và trường dữ liệu.
- Bảo vệ log khỏi sửa đổi và giám sát tình trạng nguồn log.
- Xây dựng use case cho hành vi và kịch bản ưu tiên.
- Điều chỉnh ngưỡng và tương quan cảnh báo.
- Tăng độ bao phủ EDR, DLP, IAM, cloud audit hoặc giám sát mạng.
- Bổ sung threat hunting và kiểm thử phát hiện.
- Xác định ca trực, người nhận cảnh báo và tuyến chuyển cấp.
- Cải thiện playbook và quyền xử lý khẩn cấp.
- Quy định nghĩa vụ cung cấp thông tin và thời gian thông báo với nhà cung cấp.
- Rà soát khả năng lưu giữ dữ liệu đủ lâu để điều tra.

Mỗi hành động cần có chủ sở hữu, thời hạn, nguồn lực, kết quả mong đợi và cách xác minh. Sau triển khai, cần đánh giá lại kịch bản để xác nhận mức khó phát hiện đã thay đổi.

## 15. Vai trò và trách nhiệm

Khả năng phát hiện liên quan đến nhiều nhóm, từ chủ sở hữu tài sản đến vận hành bảo mật và quản trị rủi ro.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Chủ sở hữu tài sản/dịch vụ | Xác định sự kiện quan trọng, tác động và yêu cầu phát hiện đối với tài sản |
| Chủ sở hữu rủi ro | Đánh giá mức khó phát hiện, rủi ro còn lại và kế hoạch xử lý |
| An toàn thông tin/SOC | Thiết kế use case, giám sát, phân tích cảnh báo và điều phối ứng phó |
| Đội CNTT/vận hành | Cấu hình nguồn log, bảo đảm telemetry, duy trì hệ thống và hỗ trợ khoanh vùng |
| Đội phát triển ứng dụng | Ghi nhận sự kiện ứng dụng, bảo vệ audit trail và sửa khoảng trống quan sát |
| Chủ sở hữu dữ liệu/quyền riêng tư | Xác định hành vi truy cập dữ liệu cần giám sát và giới hạn xử lý dữ liệu giám sát |
| Quản lý nhà cung cấp | Quy định quyền nhận log, cảnh báo, bằng chứng và thời hạn thông báo |
| Quản trị rủi ro | Duy trì phương pháp, tổng hợp đánh giá và theo dõi mức vượt khẩu vị |
| Pháp chế/tuân thủ | Tư vấn nghĩa vụ lưu giữ, giám sát, thông báo và giới hạn pháp lý |
| Kiểm toán nội bộ | Đánh giá độc lập thiết kế và hiệu quả vận hành của kiểm soát phát hiện |

### RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | SOC/ATTT | CNTT/vận hành | Chủ sở hữu tài sản | Quản trị rủi ro | Cấp quản lý |
|---|---|---|---|---|---|
| Xác định kịch bản cần phát hiện | R | C | A | C | I |
| Cấu hình nguồn telemetry | C | R | A | I | I |
| Xây dựng và kiểm thử use case | R/A | C | C | I | I |
| Đánh giá mức khó phát hiện | R | C | A | C | I |
| Theo dõi KRI và khoảng trống | R | C | C | A | I |
| Phê duyệt nguồn lực cải thiện | C | C | R | C | A |
| Chấp nhận rủi ro còn lại | C | C | R | C | A theo thẩm quyền |

Ma trận cần được điều chỉnh theo cơ cấu tổ chức. Người vận hành công cụ không mặc nhiên là chủ sở hữu rủi ro hoặc người có quyền chấp nhận rủi ro.

## 16. Hồ sơ và bằng chứng đánh giá khả năng phát hiện

Hồ sơ nên cho phép người khác hiểu kịch bản nào được đánh giá, tín hiệu nào cần phát hiện, bằng chứng nào hỗ trợ điểm và hành động nào cần thực hiện.

| Trường | Nội dung cần ghi |
|---|---|
| Mã kịch bản | Định danh liên kết với sổ rủi ro |
| Tài sản/dịch vụ | Đối tượng chịu ảnh hưởng |
| Sự kiện cần phát hiện | Hành vi, dấu hiệu hoặc thay đổi cần nhận biết |
| Thời điểm cần phát hiện | Trước, trong hay sau sự kiện; thời hạn hữu ích |
| Nguồn dữ liệu | Log, telemetry, cảm biến và bên cung cấp |
| Độ bao phủ | Tài sản, tài khoản, môi trường và hành vi đã được giám sát |
| Quy tắc/cảnh báo | Use case, ngưỡng, tương quan và mức ưu tiên |
| Thời gian | MTTD, thời gian tiếp nhận, xác minh và phản hồi |
| Chất lượng | Tính đầy đủ, độ chính xác, cảnh báo giả và nguy cơ bỏ sót |
| Điểm khó phát hiện | Mức đánh giá và định nghĩa thang đo |
| Căn cứ | Bằng chứng, giả định, giới hạn và độ tin cậy |
| Khoảng trống | Nguồn log, quy tắc, quy trình hoặc năng lực còn thiếu |
| Hành động | Chủ sở hữu, thời hạn, nguồn lực và tiêu chí hoàn thành |
| Đánh giá lại | Ngày kiểm thử và kết quả sau cải thiện |

Hồ sơ phải được lưu theo phân loại thông tin và quyền truy cập phù hợp. Thông tin về quy tắc phát hiện có thể nhạy cảm vì tiết lộ chi tiết đó có thể giúp đối tượng gây rủi ro né tránh giám sát.

## 17. Ví dụ thực tế: phát hiện chiếm đoạt tài khoản đặc quyền

Một tổ chức vận hành nền tảng dịch vụ khách hàng. Quản trị viên có thể truy cập từ xa vào hệ thống định danh và cơ sở dữ liệu. Kịch bản rủi ro là kẻ tấn công chiếm đoạt thông tin xác thực của quản trị viên, đăng nhập, mở rộng quyền và truy cập dữ liệu khách hàng.

### Xác định sự kiện cần phát hiện

Tổ chức xác định các dấu hiệu quan trọng:

- Đăng nhập từ thiết bị hoặc vị trí chưa từng thấy.
- Xác thực thất bại lặp lại rồi thành công.
- Thay đổi quyền hoặc tạo tài khoản đặc quyền mới.
- Truy vấn dữ liệu vượt xa hoạt động thông thường.
- Tải dữ liệu lớn hoặc truy cập ngoài giờ.
- Tắt log, thay đổi cấu hình giám sát hoặc ngừng gửi telemetry.

### Đánh giá nguồn dữ liệu

| Nguồn | Tình trạng | Khoảng trống |
|---|---|---|
| IAM | Có log đăng nhập và thay đổi quyền | Một số tài khoản dịch vụ chưa gắn chủ sở hữu |
| PAM | Ghi nhận phiên quản trị | Chưa bao phủ một số máy chủ cũ |
| Cơ sở dữ liệu | Có log truy vấn | Chưa có cảnh báo cho truy vấn bất thường |
| SIEM | Nhận log IAM và máy chủ | Chưa tương quan đăng nhập với tải dữ liệu |
| SOC | Có trực ca | Playbook chưa nêu rõ ngưỡng khóa tài khoản khẩn cấp |

### Chấm mức khó phát hiện

Theo thang minh họa, kịch bản được đánh giá mức 4 – Khó phát hiện. Một số tín hiệu đã được ghi nhận, nhưng độ bao phủ chưa đầy đủ, thiếu tương quan và quy trình phản hồi còn khoảng trống. Việc có SIEM và PAM không đủ để xếp mức dễ phát hiện khi các thành phần chưa bao phủ toàn bộ tài khoản và hành vi.

### Hành động cải thiện

- Hoàn thiện danh mục tài khoản dịch vụ và gán chủ sở hữu.
- Mở rộng PAM đến các máy chủ thuộc phạm vi.
- Bổ sung log truy vấn và cảnh báo bất thường cho cơ sở dữ liệu.
- Tương quan đăng nhập đặc quyền với hoạt động tải dữ liệu.
- Tạo cảnh báo khi nguồn log ngừng gửi hoặc bị thay đổi.
- Cập nhật playbook và diễn tập khóa tài khoản, bảo toàn bằng chứng.
- Đo lại MTTD và tỷ lệ kiểm thử phát hiện thành công.

### Đánh giá lại

Sau khi triển khai, tổ chức kiểm thử các kịch bản đăng nhập bất thường, thay đổi quyền và truy vấn dữ liệu lớn. Nếu cảnh báo xuất hiện đúng, đến đúng nhóm và được xử lý trong thời gian phù hợp, mức khó phát hiện có thể giảm. Kết quả cần dựa trên kiểm thử và bằng chứng vận hành, không chỉ dựa vào việc hoàn thành cấu hình.

## 18. Sai lầm thường gặp

- **Đồng nhất khả năng phát hiện với khả năng xảy ra:** không đánh giá riêng việc sự kiện có được nhận biết kịp thời hay không.
- **Coi không có sự cố là dễ phát hiện:** bỏ qua khả năng hệ thống chưa quan sát được hoặc sự kiện chưa được báo cáo.
- **Chỉ kiểm tra công cụ đã cài:** không xem xét độ bao phủ, chất lượng dữ liệu và hiệu quả cảnh báo.
- **Coi có log là có phát hiện:** dữ liệu thô không tự động tạo ra cảnh báo hữu ích.
- **Không thống nhất hướng thang đo:** điểm cao có thể bị hiểu là dễ phát hiện hoặc khó phát hiện.
- **Bỏ qua thời gian phản hồi:** cảnh báo nhanh nhưng không có người xử lý vẫn không hạn chế được hậu quả.
- **Không kiểm tra nguồn log bị tắt:** đối tượng có thể làm mất dấu vết mà tổ chức không nhận ra.
- **Đếm số cảnh báo thay cho chất lượng:** số lượng cao có thể phản ánh nhiễu và quá tải.
- **Không kiểm thử false negative:** chỉ kiểm tra cảnh báo đã có mà không tìm hành vi bị bỏ sót.
- **Bỏ qua nhà cung cấp:** thiếu log hoặc thông báo từ bên thứ ba khiến tổ chức phát hiện muộn.
- **Tính trùng tác động và detectability:** làm mức rủi ro bị phóng đại hoặc giảm sai.
- **Không cập nhật đánh giá sau cải thiện:** điểm rủi ro không phản ánh năng lực phát hiện hiện tại.

## 19. Danh sách kiểm tra đánh giá khả năng phát hiện

Trước khi hoàn tất đánh giá, người phụ trách có thể xác nhận:

- Kịch bản và sự kiện cần phát hiện đã được mô tả rõ.
- Thời điểm cần phát hiện và thời hạn hữu ích đã được xác định.
- Các nguồn dữ liệu và telemetry liên quan đã được liệt kê.
- Độ bao phủ trên tài sản, tài khoản và môi trường đã được kiểm tra.
- Chất lượng, tính toàn vẹn và thời gian lưu log đã được xem xét.
- Quy tắc phát hiện và cảnh báo đã được kiểm tra bằng bằng chứng.
- Thời gian phát hiện, tiếp nhận, xác minh và phản hồi được phân biệt.
- Nguy cơ cảnh báo giả, bỏ sót và né tránh đã được xem xét.
- Hướng thang đo và cách kết hợp điểm được ghi rõ.
- Điểm đánh giá có căn cứ và mức độ tin cậy.
- Khoảng trống có chủ sở hữu, thời hạn và tiêu chí khắc phục.
- Kết quả cải thiện được kiểm thử và đánh giá lại.

## 20. Kết luận

Khả năng phát hiện phản ánh việc tổ chức có thể nhận biết dấu hiệu hoặc sự kiện rủi ro đủ sớm, đủ tin cậy và đủ ngữ cảnh để hành động hay không. Năng lực này phụ thuộc vào khả năng quan sát, độ bao phủ, chất lượng telemetry, quy tắc phân tích, thời gian phát hiện, con người và quy trình phản hồi.

Để đánh giá nhất quán, tổ chức cần phân biệt khả năng phát hiện với khả năng xảy ra, xác định rõ hướng thang đo, sử dụng bằng chứng vận hành và kiểm thử cơ chế phát hiện. Kết quả phải dẫn đến hành động cụ thể như bổ sung log, cải thiện cảnh báo, mở rộng giám sát, cập nhật playbook hoặc tăng phối hợp với nhà cung cấp. Khi được liên kết với khẩu vị rủi ro, trách nhiệm và hồ sơ quản trị, khả năng phát hiện giúp tổ chức giảm thời gian sự kiện tồn tại, hạn chế hậu quả và nâng cao khả năng giải trình.
