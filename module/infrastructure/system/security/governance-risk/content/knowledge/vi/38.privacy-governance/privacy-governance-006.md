# Privacy impact assessment — Đánh giá tác động quyền riêng tư

Mỗi hoạt động thu thập, sử dụng, lưu trữ, chia sẻ hoặc phân tích dữ liệu cá nhân đều có thể ảnh hưởng đến quyền và lợi ích của con người. Một ứng dụng mới có thể thu thập nhiều thông tin hơn nhu cầu; một hệ thống phân tích có thể suy luận thuộc tính nhạy cảm; một nhà cung cấp có thể truy cập dữ liệu ngoài phạm vi dự kiến; hoặc một mô hình tự động có thể đưa ra quyết định gây bất lợi cho cá nhân mà họ khó hiểu hoặc phản đối. Những tác động này có thể xuất hiện ngay cả khi tổ chức đã triển khai các biện pháp an toàn thông tin.

**Privacy impact assessment (PIA)** là quá trình có hệ thống nhằm mô tả hoạt động xử lý dữ liệu cá nhân, xác định tác động đến quyền riêng tư, đánh giá rủi ro và lựa chọn biện pháp để tránh hoặc giảm tác động bất lợi. Đánh giá được thực hiện đủ sớm để kết quả có thể ảnh hưởng đến thiết kế, lựa chọn công nghệ, hợp đồng, quy trình và quyết định triển khai.

Trong một số khuôn khổ pháp lý, một dạng đánh giá tác động bảo vệ dữ liệu (data protection impact assessment — DPIA) có thể là nghĩa vụ bắt buộc khi hoạt động xử lý có khả năng tạo rủi ro cao đối với quyền và tự do của cá nhân. Phạm vi, tiêu chí kích hoạt, nội dung và thủ tục cụ thể phụ thuộc luật áp dụng. PIA thường được dùng như phương pháp quản trị rộng hơn để đánh giá tác động quyền riêng tư trong vòng đời sản phẩm, dịch vụ và quy trình. Tổ chức cần xác định yêu cầu pháp lý hiện hành với sự tham gia của pháp chế hoặc chuyên gia có thẩm quyền, thay vì mặc định mọi PIA đều thay thế được DPIA theo luật.

PIA là một phần của privacy governance và privacy by design. Kết quả giúp tổ chức quyết định nên tiếp tục, điều chỉnh, trì hoãn hay dừng hoạt động xử lý; ai chịu trách nhiệm; rủi ro nào còn lại; và cần giám sát điều gì sau khi triển khai.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích PIA, DPIA và vai trò của đánh giá tác động trong privacy governance.
- Phân biệt tác động quyền riêng tư với rủi ro an toàn thông tin và rủi ro kinh doanh.
- Xác định khi nào cần sàng lọc và khi nào cần đánh giá chuyên sâu.
- Mô tả mục đích, dữ liệu, chủ thể dữ liệu, luồng xử lý, bên nhận và thời hạn lưu trữ.
- Đánh giá tính cần thiết, tương xứng, giới hạn mục đích và tối thiểu hóa dữ liệu.
- Nhận diện kịch bản gây hại và đánh giá mức độ tác động đến cá nhân.
- Lựa chọn biện pháp giảm thiểu phù hợp với thiết kế và vòng đời xử lý.
- Tham vấn các bên liên quan, ghi nhận ý kiến và xử lý rủi ro còn lại.
- Lập hồ sơ PIA, theo dõi hành động và cập nhật đánh giá khi có thay đổi.

## 1. PIA là gì và vì sao cần thực hiện?

PIA là một hoạt động đánh giá có cấu trúc, xem xét một hoạt động xử lý dữ liệu cá nhân từ góc độ quyền riêng tư. Đánh giá tìm hiểu dữ liệu nào được xử lý, vì sao cần xử lý, ai có thể truy cập, dữ liệu đi đâu, được lưu bao lâu, cá nhân có thể thực hiện quyền của mình ra sao và điều gì có thể gây hại nếu quy trình hoặc kiểm soát thất bại.

PIA không chỉ xem xét việc dữ liệu có thể bị đánh cắp hay rò rỉ. Nó còn xem xét các cách sử dụng dữ liệu không phù hợp, thiếu minh bạch, vượt quá mục đích, suy luận nhạy cảm, giám sát quá mức, phân biệt đối xử, quyết định tự động không công bằng hoặc khiến cá nhân mất khả năng kiểm soát thông tin của mình.

### Lợi ích đối với cá nhân

- Giảm thu thập và sử dụng dữ liệu vượt quá nhu cầu.
- Phát hiện sớm khả năng gây tổn hại, phân biệt đối xử hoặc mất quyền kiểm soát.
- Cải thiện tính minh bạch và khả năng thực hiện quyền.
- Giảm nguy cơ dữ liệu bị dùng sai mục đích hoặc lưu giữ quá lâu.
- Tạo cơ hội để thiết kế biện pháp bảo vệ ngay từ đầu.

### Lợi ích đối với tổ chức

- Nhận diện rủi ro trước khi đầu tư hoặc triển khai.
- Hạn chế việc phải thiết kế lại hệ thống sau khi đã vận hành.
- Làm rõ trách nhiệm giữa đơn vị nghiệp vụ, công nghệ, pháp chế và nhà cung cấp.
- Hỗ trợ chứng minh trách nhiệm giải trình và quản trị quyền riêng tư.
- Cải thiện lòng tin của khách hàng, nhân viên, đối tác và các bên liên quan.

### PIA là hoạt động ra quyết định

Một báo cáo PIA chỉ có giá trị khi các phát hiện được chuyển thành quyết định thiết kế hoặc hành động có chủ sở hữu. Nếu đánh giá được hoàn thành sau khi hệ thống đã khóa thiết kế, hợp đồng đã ký và dữ liệu đã thu thập, khả năng thay đổi có thể bị hạn chế. Vì vậy, PIA nên bắt đầu trong giai đoạn ý tưởng hoặc thiết kế và được cập nhật khi phạm vi thay đổi.

## 2. Phân biệt PIA, DPIA và các đánh giá khác

Các hoạt động đánh giá có thể dùng chung dữ liệu đầu vào nhưng có trọng tâm khác nhau.

| Hoạt động | Trọng tâm | Câu hỏi chính |
|---|---|---|
| PIA | Tác động quyền riêng tư của hoạt động xử lý | Hoạt động này có thể ảnh hưởng đến cá nhân như thế nào và giảm thiểu ra sao? |
| DPIA | Đánh giá tác động bảo vệ dữ liệu theo khuôn khổ pháp lý áp dụng | Có đáp ứng yêu cầu pháp lý về đánh giá tác động và thủ tục liên quan không? |
| Đánh giá rủi ro an toàn thông tin | Tính bí mật, toàn vẹn, sẵn sàng và các rủi ro an ninh | Tài sản hoặc hệ thống có thể bị xâm phạm như thế nào? |
| Đánh giá rủi ro doanh nghiệp | Tác động đến mục tiêu, tài chính, vận hành và chiến lược | Sự kiện có thể ảnh hưởng đến mục tiêu tổ chức ra sao? |
| Đánh giá tác động dữ liệu | Tác động đến chất lượng, sử dụng và quản trị dữ liệu | Dữ liệu có chính xác, phù hợp và được quản lý đúng không? |
| Đánh giá đạo đức AI | Công bằng, minh bạch, trách nhiệm và tác động xã hội của AI | Hệ thống AI có thể tạo ra kết quả bất công hoặc khó giải thích không? |

### PIA và đánh giá an toàn thông tin

Hai hoạt động bổ trợ cho nhau. Đánh giá an toàn thông tin có thể nhận diện nguy cơ truy cập trái phép, mất dữ liệu hoặc gián đoạn. PIA cần xem xét thêm liệu việc thu thập, kết hợp, suy luận, chia sẻ hoặc sử dụng dữ liệu có phù hợp và có thể gây hại cho cá nhân hay không.

Ví dụ, mã hóa dữ liệu có thể giảm nguy cơ đọc trộm khi dữ liệu bị đánh cắp. Tuy nhiên, mã hóa không giải quyết việc tổ chức thu thập vị trí liên tục dù chỉ cần vị trí tại thời điểm giao dịch, hoặc sử dụng dữ liệu vị trí cho mục đích quảng cáo chưa được giải thích phù hợp.

### PIA và DPIA

PIA có thể là phương pháp nội bộ hoặc một phần của chương trình privacy management. DPIA thường gắn với yêu cầu của một khuôn khổ pháp lý cụ thể. Khi pháp luật yêu cầu DPIA, tổ chức cần kiểm tra điều kiện kích hoạt, nội dung, tham vấn, phê duyệt và nghĩa vụ tiếp theo theo đúng quy định áp dụng. Một PIA nội bộ chỉ có thể đáp ứng yêu cầu đó nếu nội dung và quy trình thực sự đáp ứng các điều kiện tương ứng.

## 3. Khi nào cần sàng lọc hoặc thực hiện PIA?

Tổ chức nên thiết lập bước sàng lọc để nhận diện hoạt động cần đánh giá. Không phải mọi thay đổi nhỏ đều cần một PIA chuyên sâu, nhưng mọi hoạt động xử lý dữ liệu cá nhân cần được xem xét để quyết định mức đánh giá phù hợp.

### Các tình huống nên sàng lọc

- Phát triển sản phẩm, ứng dụng hoặc dịch vụ mới có xử lý dữ liệu cá nhân.
- Thu thập thêm loại dữ liệu hoặc tăng mức độ chi tiết của dữ liệu.
- Thay đổi mục đích sử dụng hoặc kết hợp dữ liệu từ nhiều nguồn.
- Chuyển dữ liệu cho nhà cung cấp, đối tác hoặc bên nhận mới.
- Chuyển dữ liệu qua biên giới hoặc thay đổi nơi lưu trữ.
- Triển khai công nghệ mới, sinh trắc học, nhận diện, theo dõi hoặc phân tích hành vi.
- Sử dụng AI, profiling hoặc quyết định tự động ảnh hưởng đến cá nhân.
- Xử lý dữ liệu nhạy cảm, dữ liệu của trẻ em hoặc nhóm dễ bị tổn thương.
- Giám sát có hệ thống nơi làm việc, không gian công cộng hoặc hoạt động trực tuyến.
- Thay đổi đáng kể quy mô, tần suất, thời gian lưu trữ hoặc số lượng chủ thể dữ liệu.
- Tích hợp dữ liệu cũ vào hệ thống hoặc mục đích mới.
- Thay đổi điều khoản hợp đồng hoặc vai trò của tổ chức và nhà cung cấp.

### Dấu hiệu rủi ro cao cần xem xét kỹ

Một hoặc nhiều yếu tố sau có thể cho thấy cần đánh giá chuyên sâu, tùy tiêu chí của tổ chức và pháp luật áp dụng:

- Đánh giá hoặc chấm điểm có hệ quả đáng kể đối với cá nhân.
- Xử lý dữ liệu nhạy cảm hoặc dữ liệu có thể tiết lộ đặc điểm riêng tư.
- Giám sát có hệ thống hoặc quy mô lớn.
- Kết hợp nhiều tập dữ liệu, tái nhận diện hoặc suy luận thuộc tính mới.
- Quyết định tự động có thể ảnh hưởng đến quyền, cơ hội hoặc khả năng tiếp cận dịch vụ.
- Xử lý dữ liệu của trẻ em hoặc nhóm có khả năng khó tự bảo vệ quyền lợi.
- Dữ liệu được chia sẻ với nhiều bên hoặc đi qua chuỗi nhà cung cấp phức tạp.
- Cá nhân khó biết dữ liệu được thu thập hoặc khó phản đối việc xử lý.
- Tác động có thể khó đảo ngược hoặc khó khắc phục sau khi xảy ra.

### Sàng lọc không phải kết luận cuối cùng

Nếu kết quả sàng lọc cho thấy không cần PIA chuyên sâu, cần lưu câu trả lời, phạm vi, lý do và người phê duyệt. Khi xuất hiện thông tin mới hoặc thay đổi xử lý, quyết định sàng lọc phải được xem xét lại.

## 4. Các vai trò trong PIA

PIA cần sự tham gia của những người hiểu mục đích nghiệp vụ, dữ liệu, công nghệ, nghĩa vụ và tác động đến cá nhân.

| Vai trò | Trách nhiệm |
|---|---|
| Sponsor/ban điều hành | Bảo đảm nguồn lực và đưa ra quyết định trong thẩm quyền |
| Chủ sở hữu nghiệp vụ | Giải thích mục đích, lợi ích, quy trình và nhu cầu xử lý |
| Chủ sở hữu hoạt động xử lý | Chịu trách nhiệm về cách tổ chức xác định và vận hành hoạt động xử lý |
| Privacy/DPO hoặc đầu mối bảo vệ dữ liệu | Tư vấn phương pháp, yêu cầu bảo vệ dữ liệu và mức độ rủi ro |
| Pháp chế | Xem xét căn cứ pháp lý, nghĩa vụ, hợp đồng và yêu cầu tham vấn |
| An toàn thông tin | Đánh giá nguy cơ an ninh, kiến trúc và biện pháp kỹ thuật |
| Kiến trúc sư/dữ liệu | Mô tả luồng dữ liệu, hệ thống, tích hợp và vòng đời dữ liệu |
| Nhân sự/vận hành | Làm rõ tác động đến người lao động và quy trình thực tế |
| Mua sắm/quản lý nhà cung cấp | Xác định bên xử lý, nhà cung cấp phụ và điều khoản hợp đồng |
| Người đánh giá độc lập | Thách thức giả định và xem xét chất lượng đánh giá |
| Đại diện người dùng/cá nhân bị ảnh hưởng | Cung cấp góc nhìn về kỳ vọng, khả năng hiểu và tác động thực tế |

### Trách nhiệm giải trình

Người điều phối PIA không nhất thiết là người chịu trách nhiệm cuối cùng về hoạt động xử lý. Chủ sở hữu nghiệp vụ hoặc vai trò được tổ chức chỉ định cần chịu trách nhiệm về quyết định và hành động. Đầu mối privacy có thể tư vấn và giám sát nhưng không nên bị xem là người thay thế trách nhiệm của đơn vị vận hành.

### Vai trò của nhà cung cấp

Nhà cung cấp cần cung cấp thông tin về dữ liệu, vị trí xử lý, quyền truy cập, nhà cung cấp phụ, thời gian lưu, cơ chế xóa, sự cố và biện pháp bảo vệ. Hợp đồng và tài liệu bảo đảm cần được kiểm tra để xác định nội dung nào đã được xác minh và nội dung nào chỉ là cam kết.

## 5. Mô tả hoạt động xử lý

Trước khi đánh giá rủi ro, nhóm PIA cần mô tả chính xác hoạt động. Nếu không biết dữ liệu nào được xử lý và đi qua đâu, việc nhận diện tác động sẽ thiếu cơ sở.

### Mục đích xử lý

Mô tả mục đích cụ thể, lý do cần dữ liệu và kết quả nghiệp vụ mong muốn. Tránh dùng mục đích rộng như “cải thiện dịch vụ” mà không giải thích dữ liệu nào được dùng, để làm gì và trong hoàn cảnh nào.

### Chủ thể dữ liệu

Xác định nhóm cá nhân liên quan, chẳng hạn khách hàng, người dùng, nhân viên, ứng viên, trẻ em, người đại diện hoặc người liên hệ của nhà cung cấp. Xem xét mức độ dễ bị tổn thương và khả năng cá nhân hiểu hoặc phản đối việc xử lý.

### Danh mục dữ liệu

Liệt kê loại dữ liệu, mức độ nhạy cảm, nguồn thu thập, định danh trực tiếp và dữ liệu có thể kết hợp để nhận diện cá nhân. Không chỉ liệt kê trường dữ liệu mà còn cần xem xét dữ liệu suy luận hoặc dữ liệu dẫn xuất.

### Quy mô và tần suất

Ghi số lượng cá nhân ước tính, tần suất thu thập, thời gian xử lý, số giao dịch, địa bàn và phạm vi hệ thống. Quy mô lớn có thể làm tăng số người bị ảnh hưởng và độ khó kiểm soát.

### Bên tham gia

Xác định các đơn vị nội bộ, bên kiểm soát, bên xử lý, bên nhận, nhà cung cấp phụ và cơ quan có thể tiếp cận dữ liệu. Làm rõ vai trò thực tế theo hoạt động và hợp đồng; không chỉ dựa vào tên gọi trong tài liệu.

### Công nghệ và phương thức xử lý

Mô tả ứng dụng, nền tảng, API, lưu trữ, phân tích, AI, thiết bị đầu cuối, công cụ theo dõi, vị trí xử lý và cơ chế tích hợp. Ghi nhận việc có con người xem xét hay hệ thống tự động thực hiện.

## 6. Lập bản đồ luồng dữ liệu

Bản đồ luồng dữ liệu cho thấy dữ liệu được thu thập, truyền, sử dụng, lưu trữ, chia sẻ và xóa như thế nào. Đây là đầu vào quan trọng để nhận diện điểm phát sinh rủi ro.

### Các giai đoạn cần mô tả

1. Thu thập: dữ liệu đến từ cá nhân, thiết bị, đối tác, hồ sơ hoặc nguồn công khai nào?
2. Ghi nhận: dữ liệu được nhập vào ứng dụng hoặc thiết bị nào?
3. Truyền: dữ liệu đi qua mạng, API, nền tảng hoặc nhà cung cấp nào?
4. Sử dụng: đơn vị và hệ thống nào truy cập, phân tích hoặc ra quyết định?
5. Chia sẻ: dữ liệu được cung cấp cho ai, với mục đích và điều kiện nào?
6. Lưu trữ: dữ liệu nằm ở đâu, trong môi trường nào và bao lâu?
7. Lưu trữ phụ: có bản sao, bản sao lưu, log, cache hoặc dữ liệu dẫn xuất không?
8. Lưu giữ: điều kiện nào khiến dữ liệu tiếp tục được giữ?
9. Xóa hoặc ẩn danh: dữ liệu được xóa, hủy khóa, ẩn danh hoặc xử lý hết vòng đời ra sao?

### Ví dụ luồng dữ liệu đơn giản

Một ứng dụng đặt lịch có thể nhận tên, số điện thoại và thời gian hẹn từ khách hàng; gửi dữ liệu đến hệ thống quản lý lịch; đồng bộ một phần sang nhà cung cấp nhắn tin; lưu lịch sử giao dịch; và chuyển dữ liệu vào kho lưu trữ theo chính sách. Bản đồ cần thể hiện cả log gửi tin, bản sao lưu, quyền hỗ trợ của nhà cung cấp và cách xử lý yêu cầu xóa.

### Xác minh bản đồ

- Đối chiếu tài liệu kiến trúc với cấu hình và hệ thống thực tế.
- Phỏng vấn người vận hành và chủ sở hữu dữ liệu.
- Kiểm tra tích hợp, API, tài khoản dịch vụ và luồng xuất dữ liệu.
- Xác định môi trường thử nghiệm, phân tích và sao lưu.
- Làm rõ nhà cung cấp phụ và vị trí xử lý.
- Ghi giả định, điểm chưa rõ và người chịu trách nhiệm xác minh.

### Luồng dữ liệu thay đổi theo thời gian

Một bản đồ được lập tại thời điểm thiết kế có thể không còn đúng sau khi thêm tính năng, tích hợp hoặc nhà cung cấp. PIA cần có phiên bản và ngày rà soát; quy trình quản lý thay đổi phải kích hoạt cập nhật khi luồng dữ liệu thay đổi.

## 7. Đánh giá mục đích, tính cần thiết và tương xứng

Trước khi lựa chọn biện pháp bảo vệ, tổ chức cần kiểm tra liệu hoạt động xử lý có thực sự cần thiết và phù hợp hay không. Giảm dữ liệu ngay từ thiết kế thường hiệu quả hơn việc thu thập quá nhiều rồi tìm cách bảo vệ.

### Giới hạn mục đích

Mục đích cần cụ thể, rõ ràng và được xác định trước khi xử lý. Nếu muốn sử dụng dữ liệu cho mục đích mới, cần đánh giá tính tương thích, căn cứ áp dụng, tính minh bạch và quyền của cá nhân theo yêu cầu liên quan.

### Tính cần thiết

Đặt câu hỏi:

- Mục tiêu nghiệp vụ có thể đạt được mà không xử lý dữ liệu cá nhân không?
- Có thể dùng dữ liệu tổng hợp hoặc dữ liệu ít định danh hơn không?
- Có thể thu thập ít trường hơn hoặc giảm độ chính xác không?
- Có thể xử lý tại thiết bị hoặc tại nguồn thay vì tập trung dữ liệu không?
- Có phương án ít xâm phạm quyền riêng tư hơn mà vẫn đạt mục tiêu không?

### Tính tương xứng

Lợi ích và nhu cầu xử lý cần được cân nhắc với mức độ can thiệp vào đời sống cá nhân, phạm vi dữ liệu, thời gian lưu giữ, nhóm người bị ảnh hưởng và hậu quả có thể xảy ra. Một tính năng tiện lợi không tự động biện minh cho việc theo dõi liên tục hoặc thu thập dữ liệu nhạy cảm.

### Tối thiểu hóa dữ liệu

Chỉ thu thập dữ liệu phù hợp và cần thiết cho mục đích đã xác định. Có thể giảm trường dữ liệu, tần suất, độ chính xác, số người có quyền truy cập hoặc thời gian lưu.

### Chính xác và cập nhật

Dữ liệu sai có thể dẫn đến quyết định bất lợi. Cần xác định nguồn dữ liệu, cách sửa, cơ chế cập nhật và quy trình xử lý khi cá nhân phản ánh dữ liệu không chính xác.

### Giới hạn lưu giữ

Xác định thời gian lưu theo mục đích và yêu cầu áp dụng. Khi hết nhu cầu, cần xóa, ẩn danh hoặc xử lý theo quy trình được phê duyệt. Cần tính cả bản sao lưu, log, bản sao nhà cung cấp và dữ liệu dẫn xuất; việc xóa có thể có lịch trình riêng nhưng phải được giải thích và kiểm soát.

### Minh bạch và khả năng thực hiện quyền

Thông tin cung cấp cho cá nhân cần dễ tìm, dễ hiểu và phản ánh đúng hoạt động thực tế. Quy trình cần hỗ trợ các quyền áp dụng như truy cập, sửa, xóa, phản đối hoặc các quyền khác tùy khuôn khổ pháp lý.

## 8. Nhận diện tác động quyền riêng tư

PIA cần tập trung vào cách hoạt động xử lý có thể ảnh hưởng đến cá nhân. Tổn thất đối với tổ chức và tổn hại đối với cá nhân có thể liên quan nhưng không phải lúc nào cũng giống nhau.

### Tác động vật chất

- Thiệt hại tài chính hoặc mất cơ hội kinh tế.
- Mất quyền tiếp cận dịch vụ hoặc quyền lợi.
- Bị đánh cắp danh tính hoặc sử dụng thông tin để lừa đảo.
- Ảnh hưởng đến an toàn thể chất hoặc vị trí cá nhân.
- Bị theo dõi hoặc tiếp cận ngoài mong muốn.

### Tác động phi vật chất

- Mất riêng tư hoặc mất quyền tự chủ.
- Căng thẳng, lo lắng, xấu hổ hoặc tổn hại danh dự.
- Bị kỳ thị, phân biệt đối xử hoặc gắn nhãn sai.
- Mất niềm tin vào tổ chức hoặc dịch vụ.
- Hiệu ứng làm cá nhân tự kiểm duyệt hành vi vì cảm thấy bị giám sát.

### Tác động đến quyền và cơ hội

- Quyết định tự động không chính xác hoặc không công bằng.
- Khó khiếu nại hoặc yêu cầu con người xem xét.
- Bị từ chối dịch vụ, tuyển dụng, tín dụng hoặc cơ hội.
- Không thể kiểm soát việc dữ liệu được chia sẻ tiếp.
- Không hiểu vì sao mình bị phân loại hoặc đánh giá.

### Tác động khác nhau giữa các nhóm

Cùng một hoạt động có thể gây tác động khác nhau tùy độ tuổi, hoàn cảnh, khả năng tiếp cận, vị thế kinh tế, tình trạng sức khỏe hoặc mức độ phụ thuộc vào dịch vụ. Cần xem xét nhóm dễ bị tổn thương và khả năng họ khó phản đối hoặc khắc phục hậu quả.

### Tác động dây chuyền

Một dữ liệu ban đầu có thể được kết hợp với nguồn khác, tạo suy luận mới hoặc ảnh hưởng đến quyết định ở lĩnh vực khác. Ví dụ, dữ liệu vị trí được thu thập cho giao hàng có thể tiết lộ nơi ở, thói quen hoặc mối quan hệ nếu được kết hợp với dữ liệu khác.

## 9. Xây dựng kịch bản rủi ro quyền riêng tư

Kịch bản rủi ro mô tả cách một hoạt động xử lý có thể dẫn đến tác động bất lợi. Kịch bản cần đủ cụ thể để đánh giá nguyên nhân, điều kiện, cá nhân bị ảnh hưởng và biện pháp kiểm soát.

### Thành phần kịch bản

- Tài sản hoặc dữ liệu liên quan.
- Hoạt động xử lý và mục đích.
- Tác nhân hoặc điều kiện gây ra sự kiện.
- Điểm yếu hoặc điều kiện thuận lợi.
- Sự kiện không mong muốn.
- Nhóm cá nhân bị ảnh hưởng.
- Hậu quả hoặc tổn hại có thể xảy ra.
- Kiểm soát hiện có và khoảng trống.

### Nhóm kịch bản thường gặp

| Nhóm | Ví dụ |
|---|---|
| Thu thập quá mức | Ứng dụng thu thập vị trí liên tục dù chỉ cần vị trí khi đặt dịch vụ |
| Sử dụng sai mục đích | Dữ liệu hỗ trợ khách hàng được dùng để lập hồ sơ quảng cáo ngoài mục đích đã giải thích |
| Truy cập trái phép | Nhân viên hoặc nhà cung cấp xem dữ liệu không thuộc nhiệm vụ |
| Chia sẻ không phù hợp | Dữ liệu được gửi cho bên nhận không có mục đích hoặc điều kiện rõ ràng |
| Lưu giữ quá lâu | Dữ liệu vẫn tồn tại sau khi hết nhu cầu và thời hạn |
| Tái nhận diện | Dữ liệu tưởng đã ẩn danh có thể liên kết với nguồn khác để nhận diện cá nhân |
| Suy luận nhạy cảm | Mô hình suy ra sức khỏe, thói quen hoặc thuộc tính riêng tư từ dữ liệu khác |
| Quyết định bất lợi | Hồ sơ sai hoặc mô hình thiên lệch dẫn đến từ chối cơ hội |
| Thiếu minh bạch | Cá nhân không biết dữ liệu được thu thập hoặc dùng cho quyết định nào |
| Không thực hiện được quyền | Quy trình không tìm được dữ liệu hoặc không xử lý yêu cầu đúng hạn |
| Mất dữ liệu | Dữ liệu bị rò rỉ, phá hủy hoặc không thể khôi phục |
| Nhà cung cấp thất bại | Bên xử lý dùng nhà cung cấp phụ ngoài phạm vi đã đánh giá |

### Phân biệt sự kiện an ninh và tác động quyền riêng tư

Một sự cố an ninh có thể là nguyên nhân dẫn đến tác động quyền riêng tư, nhưng không phải mọi tác động quyền riêng tư đều cần có sự cố an ninh. Thu thập quá mức, dùng sai mục đích hoặc quyết định thiếu công bằng có thể xảy ra trong một hệ thống hoạt động đúng kỹ thuật.

## 10. Đánh giá khả năng xảy ra và mức độ tác động

Đánh giá rủi ro cần xem xét cả khả năng kịch bản xảy ra và mức độ tổn hại nếu xảy ra. Phương pháp phải phản ánh tác động đến cá nhân, không chỉ chi phí hoặc uy tín của tổ chức.

### Khả năng xảy ra

Xem xét:

- Mức độ dễ xảy ra của sự kiện.
- Số điểm truy cập và bên tham gia.
- Tần suất và quy mô xử lý.
- Mức độ phức tạp của luồng dữ liệu.
- Lịch sử sự cố, sai lệch hoặc khiếu nại.
- Hiệu lực của kiểm soát hiện có.
- Khả năng phát hiện trước khi gây hại.

### Mức độ tác động

Xem xét:

- Loại dữ liệu và mức độ nhạy cảm.
- Số lượng và đặc điểm cá nhân bị ảnh hưởng.
- Khả năng gây thiệt hại vật chất hoặc phi vật chất.
- Mức độ khó đảo ngược hoặc khắc phục.
- Thời gian tác động và khả năng lan rộng.
- Hệ quả với nhóm dễ bị tổn thương.
- Khả năng cá nhân thực hiện quyền và nhận hỗ trợ.

### Thang đánh giá minh họa

| Mức | Khả năng xảy ra | Mức độ tác động đến cá nhân |
|---|---|---|
| Thấp | Ít có điều kiện xảy ra, kiểm soát được kiểm chứng | Tác động hạn chế, dễ khắc phục và ít kéo dài |
| Trung bình | Có thể xảy ra trong điều kiện nhất định | Có thể gây bất tiện, mất kiểm soát hoặc thiệt hại có thể khắc phục |
| Cao | Có nhiều điều kiện thuận lợi hoặc kiểm soát yếu | Có thể gây tổn hại đáng kể, ảnh hưởng cơ hội hoặc dữ liệu nhạy cảm |
| Rất cao | Kịch bản có khả năng cao hoặc đã có dấu hiệu xảy ra | Tổn hại nghiêm trọng, kéo dài, khó đảo ngược hoặc ảnh hưởng nhiều cá nhân |

### Chấm điểm không thay thế lập luận

Tổ chức có thể dùng ma trận khả năng và tác động để phân loại mức rủi ro. Tuy nhiên, điểm số thứ bậc chỉ là công cụ ưu tiên. Cần ghi lại kịch bản, bằng chứng, giả định và lý do xếp mức. Một tác động rất nghiêm trọng đến một nhóm nhỏ vẫn có thể cần ưu tiên cao dù số người bị ảnh hưởng thấp.

### Rủi ro vốn có và rủi ro còn lại

Rủi ro vốn có mô tả mức rủi ro trước khi tính đến kiểm soát. Rủi ro còn lại là mức rủi ro sau khi xem xét các biện pháp hiện có hoặc đã dự kiến, tùy phương pháp tổ chức. Cần phân biệt kiểm soát đang hoạt động với biện pháp mới chỉ nằm trong kế hoạch. Không nên giảm mức rủi ro chỉ dựa trên cam kết chưa được triển khai hoặc kiểm chứng.

## 11. Đánh giá tính cần thiết và tương xứng theo từng kịch bản

Việc đánh giá tính cần thiết không nên chỉ nằm ở một phần mở đầu của báo cáo. Cần xem xét lại khi một kịch bản cho thấy dữ liệu hoặc cách sử dụng có thể vượt quá mục đích.

### Câu hỏi kiểm tra

- Có thể đạt cùng mục tiêu bằng dữ liệu ít nhạy cảm hơn không?
- Có thể xử lý dữ liệu cục bộ hoặc giảm khả năng liên kết không?
- Có thể giảm số người truy cập hoặc thời gian lưu không?
- Có thể loại bỏ tính năng theo dõi liên tục hoặc profiling không?
- Có thể thay quyết định tự động bằng quy trình có người xem xét không?
- Cá nhân có thể sử dụng dịch vụ mà không cung cấp dữ liệu không thật sự cần thiết không?
- Có thể cung cấp lựa chọn rõ ràng mà không gây bất lợi không công bằng không?

### Cân nhắc lợi ích và tác động

Ghi nhận lợi ích cụ thể cho cá nhân, tổ chức hoặc xã hội; mức độ cần thiết của dữ liệu; các phương án thay thế; tác động nếu không xử lý; và mức can thiệp vào quyền riêng tư. Không nên coi sự thuận tiện nội bộ là lý do duy nhất cho việc xử lý dữ liệu rộng hơn.

### Quyết định thiết kế

Nếu mục đích không thể đạt bằng phương án ít xâm phạm hơn, cần giải thích căn cứ và biện pháp bảo vệ. Nếu mục đích không rõ hoặc tác động không tương xứng, tổ chức cần xem xét thay đổi thiết kế hoặc không triển khai hoạt động.

## 12. Lựa chọn biện pháp giảm thiểu

Biện pháp nên được lựa chọn theo kịch bản và nguyên nhân, kết hợp thay đổi thiết kế, quy trình, hợp đồng và công nghệ.

### Tránh hoặc loại bỏ xử lý không cần thiết

Đây thường là biện pháp mạnh nhất. Có thể loại bỏ trường dữ liệu, tính năng theo dõi, mục đích phụ hoặc bước chia sẻ không cần thiết.

### Giảm lượng dữ liệu và khả năng định danh

- Thu thập ít trường hơn.
- Giảm độ chính xác hoặc tần suất khi mục tiêu cho phép.
- Dùng dữ liệu tổng hợp.
- Ẩn danh khi có thể đạt mục tiêu và rủi ro tái nhận diện được đánh giá.
- Giả danh hóa để tách định danh trực tiếp khỏi dữ liệu nghiệp vụ.
- Giới hạn liên kết giữa các tập dữ liệu.

Ẩn danh và giả danh hóa không giống nhau. Dữ liệu giả danh hóa vẫn có thể liên kết lại với cá nhân nếu còn thông tin bổ sung. Dữ liệu được gọi là ẩn danh cần được đánh giá khả năng tái nhận diện trong bối cảnh dữ liệu và nguồn có thể kết hợp.

### Kiểm soát truy cập và sử dụng

- Áp dụng quyền tối thiểu và phân tách nhiệm vụ.
- Giới hạn truy cập theo mục đích, vai trò và thời hạn.
- Ghi nhật ký truy cập và rà soát định kỳ.
- Tách môi trường phát triển, thử nghiệm và sản xuất.
- Kiểm soát việc xuất dữ liệu và sử dụng bản sao.

### Bảo vệ kỹ thuật

- Mã hóa khi truyền và lưu trữ.
- Quản lý khóa và phân tách quyền quản trị.
- Bảo vệ thiết bị, API và kho dữ liệu.
- Giám sát truy cập bất thường.
- Sao lưu, phục hồi và bảo vệ tính toàn vẹn.
- Kiểm tra bảo mật và xử lý lỗ hổng.

Các biện pháp an ninh giảm nguy cơ truy cập hoặc mất dữ liệu nhưng không thay thế kiểm soát mục đích, tính minh bạch, quyền cá nhân và tính tương xứng.

### Minh bạch và quyền cá nhân

- Cung cấp thông báo rõ ràng, đúng thời điểm.
- Giải thích mục đích, loại dữ liệu, bên nhận và thời hạn.
- Thiết kế quy trình tiếp nhận và xử lý yêu cầu của cá nhân.
- Cung cấp cơ chế sửa dữ liệu sai và xử lý khiếu nại.
- Đánh giá cách thông báo khi có thay đổi mục đích.

### Kiểm soát quyết định tự động

Khi xử lý có profiling hoặc quyết định tự động, cần xem xét độ chính xác, thiên lệch, khả năng giải thích, sự tham gia của con người và cách cá nhân yêu cầu xem xét lại. Cần xác định rõ quyết định nào có ảnh hưởng đáng kể và nghĩa vụ áp dụng trong từng khuôn khổ.

### Quản lý nhà cung cấp

- Đánh giá trước khi chia sẻ dữ liệu.
- Quy định mục đích, phạm vi, bảo mật và thời hạn trong hợp đồng.
- Kiểm soát nhà cung cấp phụ và thay đổi chuỗi xử lý.
- Yêu cầu thông báo sự cố và hỗ trợ quyền cá nhân.
- Xác minh xóa hoặc trả lại dữ liệu khi kết thúc dịch vụ.
- Kiểm tra bằng chứng và quyền đánh giá phù hợp.

### Giới hạn lưu giữ và xóa

Thiết lập lịch lưu theo mục đích, nghĩa vụ và nhu cầu thực tế. Cần xử lý dữ liệu trong hệ thống chính, kho phân tích, bản sao, log và môi trường nhà cung cấp. Nếu không thể xóa ngay một số bản sao lưu, cần có lịch hết hạn, hạn chế sử dụng và quy trình không khôi phục dữ liệu đã được yêu cầu xóa vào môi trường hoạt động.

## 13. Đánh giá biện pháp và rủi ro còn lại

Một biện pháp chỉ được tính là giảm rủi ro khi có cơ sở cho thấy nó được thiết kế phù hợp và có thể vận hành.

### Đánh giá chất lượng biện pháp

- Có xử lý đúng kịch bản hoặc nguyên nhân không?
- Có bao phủ toàn bộ hệ thống, bên nhận và dữ liệu liên quan không?
- Có chủ sở hữu, nguồn lực và thời hạn không?
- Có thể kiểm tra hiệu lực bằng bằng chứng nào?
- Có tạo ra rủi ro mới hoặc ảnh hưởng đến quyền khác không?
- Có phụ thuộc vào nhà cung cấp hoặc công nghệ chưa được xác minh không?

### Rủi ro còn lại

Sau khi xác định biện pháp, đánh giá lại khả năng và mức độ tác động. Cần ghi rõ biện pháp nào đã hoạt động, biện pháp nào chưa hoàn thành và giả định nào còn tồn tại.

### Quyết định với rủi ro còn lại

Tùy mức độ và thẩm quyền, tổ chức có thể:

- Chấp nhận rủi ro còn lại trong giới hạn cho phép.
- Bổ sung biện pháp giảm thiểu.
- Thay đổi mục đích hoặc phạm vi.
- Chuyển sang phương án xử lý ít xâm phạm hơn.
- Trì hoãn đến khi điều kiện bảo vệ được đáp ứng.
- Dừng hoạt động xử lý nếu rủi ro không thể giảm đến mức phù hợp.

Chấp nhận rủi ro nội bộ không thể tự loại bỏ nghĩa vụ pháp lý hoặc quyền của cá nhân. Nếu khuôn khổ áp dụng yêu cầu tham vấn hoặc thủ tục khác trước khi xử lý rủi ro cao, tổ chức cần thực hiện đúng thủ tục đó.

## 14. Tham vấn và tham gia của các bên liên quan

Tham vấn giúp phát hiện tác động mà nhóm dự án có thể không nhìn thấy. Cần lựa chọn bên tham gia phù hợp và bảo vệ thông tin nhạy cảm.

### Tham vấn nội bộ

Có thể gồm pháp chế, privacy/DPO, an toàn thông tin, quản lý rủi ro, nhân sự, kiến trúc, dữ liệu, vận hành, mua sắm và chăm sóc khách hàng. Mỗi nhóm đóng góp góc nhìn khác nhau về nghĩa vụ, kỹ thuật, quy trình và trải nghiệm cá nhân.

### Tham vấn cá nhân hoặc đại diện

Khi phù hợp, tổ chức có thể lấy ý kiến người dùng, nhân viên, nhóm đại diện hoặc chuyên gia độc lập để hiểu kỳ vọng, tác động và cách thông tin được tiếp nhận. Cần chọn phương thức tham vấn phù hợp, không thu thập thêm dữ liệu nhạy cảm không cần thiết.

### Tham vấn cơ quan có thẩm quyền

Một số khuôn khổ pháp lý có thể yêu cầu tham vấn trước khi triển khai nếu rủi ro còn lại ở mức nhất định. Điều kiện, hồ sơ và thời điểm tham vấn phải được pháp chế xác minh theo luật áp dụng.

### Ghi nhận ý kiến

Hồ sơ nên ghi ai được tham vấn, câu hỏi, ý kiến, quyết định tiếp thu hoặc không tiếp thu và lý do. Tham vấn không phải thủ tục hình thức; ý kiến cần được xem xét trước khi quyết định triển khai.

## 15. Quy trình thực hiện PIA

Một quy trình PIA có thể triển khai qua mười hai bước.

### Bước 1: Khởi tạo và xác định chủ sở hữu

Xác định sponsor, chủ sở hữu hoạt động xử lý, người điều phối và nhóm tham gia. Làm rõ quyết định mà PIA cần hỗ trợ.

### Bước 2: Sàng lọc

Thu thập thông tin ban đầu, đánh giá tiêu chí kích hoạt và xác định phạm vi đánh giá. Lưu lý do nếu quyết định không cần PIA chuyên sâu.

### Bước 3: Mô tả xử lý

Ghi mục đích, chủ thể dữ liệu, loại dữ liệu, quy mô, nguồn, bên nhận, công nghệ, thời gian và vai trò của các bên.

### Bước 4: Lập bản đồ dữ liệu

Vẽ luồng dữ liệu từ thu thập đến xóa, bao gồm hệ thống, API, nhà cung cấp, bản sao lưu và dữ liệu dẫn xuất.

### Bước 5: Xem xét yêu cầu và tính cần thiết

Xác định nghĩa vụ áp dụng, mục đích, tính cần thiết, tương xứng, giới hạn mục đích, tối thiểu hóa và thời hạn lưu.

### Bước 6: Nhận diện tác động

Xây dựng kịch bản gây hại đối với cá nhân, xem xét nhóm dễ bị tổn thương và hậu quả trực tiếp hoặc dây chuyền.

### Bước 7: Đánh giá rủi ro

Đánh giá khả năng xảy ra, mức độ tác động, phạm vi, khả năng đảo ngược và hiệu lực kiểm soát hiện có.

### Bước 8: Xác định biện pháp

Lựa chọn thay đổi thiết kế, giảm dữ liệu, kiểm soát truy cập, minh bạch, quản lý nhà cung cấp, lưu giữ và xử lý quyền cá nhân.

### Bước 9: Đánh giá rủi ro còn lại

Kiểm tra mức rủi ro sau biện pháp, giả định, phụ thuộc và các biện pháp chưa hoàn thành.

### Bước 10: Tham vấn và rà soát

Thu thập ý kiến từ các bên liên quan và người có chuyên môn; thực hiện thủ tục tham vấn bên ngoài nếu được yêu cầu.

### Bước 11: Quyết định

Người có thẩm quyền quyết định tiếp tục, điều chỉnh, trì hoãn hoặc dừng hoạt động; ghi rõ điều kiện, hành động và trách nhiệm.

### Bước 12: Theo dõi và cập nhật

Theo dõi hành động, chỉ số và thay đổi. Rà soát lại PIA khi mục đích, dữ liệu, quy mô, công nghệ, bên nhận hoặc bối cảnh rủi ro thay đổi.

## 16. Nội dung báo cáo PIA

Một báo cáo PIA cần đủ thông tin để người ra quyết định hiểu hoạt động, tác động, rủi ro và lựa chọn.

| Phần | Nội dung |
|---|---|
| Thông tin chung | Tên hoạt động, phiên bản, ngày, chủ sở hữu và người tham gia |
| Mục tiêu | Lý do thực hiện và quyết định cần hỗ trợ |
| Sàng lọc | Kết quả và lý do cần đánh giá chuyên sâu |
| Mô tả xử lý | Mục đích, chủ thể, dữ liệu, quy mô, công nghệ và bên nhận |
| Luồng dữ liệu | Sơ đồ thu thập, sử dụng, lưu, chia sẻ và xóa |
| Nghĩa vụ áp dụng | Yêu cầu pháp lý, hợp đồng và chính sách liên quan |
| Tính cần thiết | Phương án thay thế, tối thiểu hóa và tính tương xứng |
| Tác động | Kịch bản gây hại, nhóm cá nhân và hậu quả |
| Đánh giá rủi ro | Khả năng, tác động, kiểm soát và rủi ro còn lại |
| Biện pháp | Hành động, chủ sở hữu, thời hạn và bằng chứng |
| Tham vấn | Bên được hỏi, ý kiến và cách xử lý |
| Quyết định | Tiếp tục, điều chỉnh, trì hoãn hoặc dừng; điều kiện kèm theo |
| Theo dõi | Chỉ số, mốc rà soát và điều kiện đánh giá lại |
| Phê duyệt | Người quyết định và ngày phê duyệt |

### Ghi nhận giả định và giới hạn

Nếu chưa xác minh được một nhà cung cấp phụ, vị trí lưu trữ hoặc cách xóa dữ liệu, báo cáo cần ghi rõ giới hạn, người chịu trách nhiệm và thời hạn xác minh. Không nên trình bày giả định như sự thật đã được kiểm chứng.

### Quản lý phiên bản

Mỗi lần thay đổi phạm vi hoặc biện pháp cần được ghi nhận. Lưu phiên bản trước và sau để truy vết quyết định, thay đổi rủi ro và lý do điều chỉnh.

## 17. Tích hợp PIA vào vòng đời sản phẩm và thay đổi

PIA hiệu quả khi được tích hợp vào các quy trình đang vận hành, thay vì là biểu mẫu riêng được hoàn thành một lần.

### Giai đoạn ý tưởng

Sàng lọc sớm để phát hiện mục đích xử lý không rõ, dữ liệu nhạy cảm hoặc công nghệ có khả năng tạo tác động lớn. Kết quả có thể ảnh hưởng đến lựa chọn tính năng và phương án sản phẩm.

### Giai đoạn thiết kế

Lập bản đồ dữ liệu, đánh giá phương án, xác định biện pháp privacy by design/default và yêu cầu đối với nhà cung cấp.

### Giai đoạn phát triển

Kiểm tra dữ liệu thử nghiệm, phân quyền, log, cấu hình, giao diện thông báo và khả năng thực hiện quyền. Tránh sử dụng dữ liệu thật trong môi trường thử nghiệm nếu không cần thiết.

### Trước khi triển khai

Xác minh hành động PIA đã hoàn thành, biện pháp quan trọng đã hoạt động, tài liệu đã được phê duyệt và người vận hành đã được hướng dẫn.

### Trong vận hành

Theo dõi khiếu nại, yêu cầu quyền, sự cố, thay đổi nhà cung cấp, thay đổi mục đích và chỉ số. Kiểm tra xem hoạt động thực tế có còn khớp với PIA.

### Khi thay đổi hoặc kết thúc

Đánh giá lại khi thay đổi dữ liệu, mục đích, quy mô, công nghệ, bên nhận hoặc thời gian lưu. Khi kết thúc hoạt động, xác nhận dữ liệu được trả lại, xóa hoặc lưu tiếp theo căn cứ phù hợp.

## 18. Theo dõi hành động và chỉ số

PIA thường tạo ra nhiều hành động ở các đơn vị khác nhau. Cần có cơ chế quản lý để hành động không bị bỏ quên sau khi báo cáo được phê duyệt.

### Trường dữ liệu hành động

- Mã hành động và PIA liên quan.
- Kịch bản rủi ro hoặc phát hiện được xử lý.
- Mô tả kết quả cần đạt.
- Chủ sở hữu và đơn vị phối hợp.
- Mức ưu tiên và thời hạn.
- Phụ thuộc và nguồn lực.
- Bằng chứng hoàn thành.
- Người xác minh và kết quả xác minh.
- Rủi ro còn lại và quyết định liên quan.

### Chỉ số tham khảo

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ dự án được sàng lọc privacy trước triển khai | Đo mức độ tích hợp PIA vào vòng đời |
| Tỷ lệ PIA hoàn thành trước quyết định triển khai | Đo tính kịp thời của đánh giá |
| Số hành động PIA quá hạn theo mức độ | Theo dõi khoảng trống giảm thiểu |
| Tỷ lệ hành động được xác minh hiệu lực | Đo kết quả thực tế |
| Số thay đổi xử lý kích hoạt đánh giá lại | Theo dõi quản lý thay đổi |
| Số luồng dữ liệu chưa xác minh đầy đủ | Nhận diện điểm mù trong bản đồ |
| Tỷ lệ nhà cung cấp có đánh giá privacy phù hợp | Theo dõi chuỗi xử lý |
| Số yêu cầu quyền hoặc khiếu nại liên quan đến hoạt động | Tín hiệu về tác động và trải nghiệm cá nhân |
| Số sự cố hoặc sai lệch có nguyên nhân từ xử lý dữ liệu | Theo dõi hiệu lực kiểm soát |

Chỉ số cần được diễn giải cùng phạm vi, quy mô, mức độ rủi ro và chất lượng dữ liệu. Số PIA ít không nhất thiết là tốt; có thể tổ chức chưa sàng lọc đủ. Số PIA nhiều cũng không chứng minh quản trị tốt nếu đánh giá chỉ mang tính hình thức.

## 19. Ví dụ: PIA cho ứng dụng đặt lịch và thông báo

Một doanh nghiệp phát triển ứng dụng cho phép khách hàng đặt lịch dịch vụ. Ứng dụng dự kiến thu thập tên, số điện thoại, thời gian hẹn, địa chỉ, vị trí thiết bị và lịch sử sử dụng. Dữ liệu được gửi đến nền tảng vận hành và nhà cung cấp nhắn tin để gửi nhắc lịch.

### Mô tả xử lý

Mục đích chính là tạo và quản lý lịch hẹn, gửi thông báo liên quan và hỗ trợ khách hàng. Chủ thể dữ liệu là khách hàng và người liên hệ. Dữ liệu vị trí có thể được thu thập khi người dùng sử dụng chức năng tìm địa điểm.

### Sàng lọc

PIA chuyên sâu được xem xét vì ứng dụng có dữ liệu định danh, địa chỉ, vị trí, chia sẻ với nhà cung cấp và khả năng thay đổi mục đích sử dụng trong tương lai. Việc có phải thực hiện DPIA theo luật hay không cần được xác định riêng theo phạm vi và tiêu chí pháp lý áp dụng.

### Kịch bản tác động

- Vị trí được thu thập liên tục dù chức năng chỉ cần vị trí tại thời điểm tìm địa điểm.
- Nhà cung cấp nhắn tin nhận nhiều dữ liệu hơn mức cần để gửi thông báo.
- Nhân viên hỗ trợ xem lịch sử và địa chỉ của khách hàng ngoài nhiệm vụ.
- Dữ liệu được dùng cho quảng cáo mà cá nhân không được thông tin phù hợp.
- Dữ liệu vẫn tồn tại trong bản sao sau khi hết mục đích.

### Đánh giá tính cần thiết

Tên, số điện thoại và thời gian hẹn có thể cần cho việc đặt lịch. Vị trí liên tục có thể không cần thiết; ứng dụng có thể yêu cầu vị trí một lần khi người dùng chọn chức năng tìm địa điểm. Nhà cung cấp nhắn tin có thể chỉ cần số điện thoại, nội dung nhắc lịch tối thiểu và mã giao dịch.

### Biện pháp giảm thiểu

- Chỉ lấy vị trí khi người dùng chủ động sử dụng chức năng liên quan.
- Không lưu lịch sử vị trí nếu không có mục đích được xác định và căn cứ phù hợp.
- Giới hạn dữ liệu gửi cho nhà cung cấp nhắn tin.
- Dùng quyền theo vai trò cho nhân viên hỗ trợ.
- Ghi nhật ký truy cập và rà soát quyền.
- Thiết lập lịch lưu giữ và xóa dữ liệu theo mục đích.
- Cung cấp thông báo dễ hiểu và quy trình thực hiện quyền.
- Kiểm tra hợp đồng, nhà cung cấp phụ và cơ chế xóa dữ liệu.

### Quyết định

Hoạt động có thể được xem xét triển khai sau khi các biện pháp trọng yếu được thực hiện và xác minh. Nếu chưa thể xác định nơi lưu dữ liệu hoặc cơ chế xóa của nhà cung cấp, cần có hành động và điều kiện rõ trước khi chuyển dữ liệu thực tế.

## 20. Ví dụ: PIA cho hệ thống phân tích hiệu suất nhân viên

Một tổ chức dự kiến dùng dữ liệu đăng nhập, thời gian sử dụng ứng dụng, lịch họp và kết quả công việc để tạo bảng phân tích hiệu suất nhân viên. Hệ thống có thể tạo điểm số và cảnh báo người quản lý khi một nhân viên bị đánh giá thấp.

### Tác động có thể xảy ra

- Giám sát quá mức làm giảm quyền riêng tư tại nơi làm việc.
- Dữ liệu hoạt động không phản ánh đầy đủ chất lượng công việc.
- Điểm số sai hoặc mô hình thiên lệch ảnh hưởng đến đánh giá, thưởng hoặc cơ hội.
- Nhân viên không hiểu dữ liệu nào được thu thập và cách sử dụng.
- Dữ liệu được dùng cho mục đích kỷ luật hoặc tuyển dụng ngoài mục đích ban đầu.
- Nhân viên khó phản đối vì phụ thuộc vào quan hệ lao động.

### Câu hỏi đánh giá

- Mục tiêu quản lý có thể đạt bằng dữ liệu ít chi tiết hơn không?
- Có cần theo dõi ngoài giờ làm việc không?
- Có cần phân tích nội dung trao đổi hay chỉ cần số liệu tổng hợp?
- Điểm số có được dùng cho quyết định ảnh hưởng đáng kể không?
- Có người xem xét bối cảnh và cho phép nhân viên phản hồi không?
- Dữ liệu được lưu bao lâu và ai được truy cập?
- Nhân viên được thông tin và tham gia góp ý như thế nào?

### Biện pháp

Tổ chức có thể loại bỏ theo dõi ngoài giờ, giới hạn dữ liệu ở mức cần thiết, ưu tiên thống kê tổng hợp, cấm sử dụng điểm tự động làm căn cứ duy nhất cho quyết định quan trọng nếu không có cơ sở phù hợp, cho phép xem xét của con người, kiểm tra thiên lệch và cung cấp cơ chế giải thích, phản hồi. Pháp chế và nhân sự cần xem xét nghĩa vụ liên quan đến quan hệ lao động và dữ liệu cá nhân.

### Quyết định

Nếu mục tiêu không thể đạt mà không giám sát quá mức hoặc gây tác động không tương xứng, tổ chức cần thay đổi thiết kế hoặc không triển khai. Sự thuận tiện trong quản lý không tự động biện minh cho việc theo dõi liên tục.

## 21. Quyền riêng tư trong AI, profiling và quyết định tự động

Các hệ thống AI có thể xử lý dữ liệu từ nhiều nguồn, tạo suy luận mới và ảnh hưởng đến cá nhân theo cách khó nhận biết. PIA cần đánh giá cả dữ liệu đầu vào, mô hình, kết quả và cách con người sử dụng kết quả.

### Dữ liệu đầu vào và dữ liệu huấn luyện

Xác định nguồn, mục đích, quyền sử dụng, tính đại diện, độ chính xác và dữ liệu nhạy cảm. Cần xem xét liệu dữ liệu có chứa thông tin không phù hợp hoặc có thể tái nhận diện cá nhân không.

### Suy luận và dữ liệu dẫn xuất

Mô hình có thể suy ra thuộc tính không được cung cấp trực tiếp. Cần đánh giá độ chính xác, mức nhạy cảm, khả năng cá nhân biết hoặc phản đối và nguy cơ dùng suy luận cho mục đích khác.

### Profiling

Việc phân tích hoặc dự đoán đặc điểm, sở thích, hành vi hoặc mức độ rủi ro có thể tạo hồ sơ cá nhân. PIA cần xem xét tiêu chí, dữ liệu, độ tin cậy, khả năng phân biệt đối xử và hệ quả của hồ sơ.

### Quyết định tự động

Xác định quyết định nào được đưa ra tự động, có người xem xét hay không, mức độ ảnh hưởng, cơ chế giải thích và cách cá nhân yêu cầu xem xét lại. Các yêu cầu pháp lý cụ thể phụ thuộc khuôn khổ áp dụng.

### Kiểm tra và giám sát

- Đánh giá chất lượng dữ liệu và sai lệch.
- Kiểm tra kết quả trên các nhóm phù hợp.
- Theo dõi drift và thay đổi mô hình.
- Ghi nhận phiên bản mô hình, dữ liệu và tham số.
- Có cơ chế can thiệp, dừng hoặc quay lại phiên bản trước.
- Kiểm soát quyền truy cập vào dữ liệu và kết quả.

## 22. Tích hợp PIA với quản lý nhà cung cấp và chia sẻ dữ liệu

Rủi ro quyền riêng tư có thể phát sinh ở bất kỳ bên nào trong chuỗi xử lý. Tổ chức cần hiểu dữ liệu được chia sẻ cho ai và các bên đó sử dụng dữ liệu ra sao.

### Thông tin cần thu thập

- Vai trò và trách nhiệm của mỗi bên.
- Mục đích, loại dữ liệu và nhóm chủ thể dữ liệu.
- Vị trí xử lý và nơi lưu trữ.
- Nhà cung cấp phụ và cơ chế phê duyệt thay đổi.
- Quyền truy cập của nhân sự nhà cung cấp.
- Biện pháp bảo vệ, giám sát và ứng phó sự cố.
- Hỗ trợ thực hiện quyền của cá nhân.
- Thời hạn lưu, trả lại và xóa dữ liệu.
- Cơ chế chuyển dữ liệu qua biên giới nếu có.
- Bằng chứng đánh giá và quyền kiểm tra phù hợp.

### Chuyển dữ liệu

Khi dữ liệu được chuyển sang quốc gia hoặc khu vực khác, cần xác định nguồn, đích, bên nhận, mục đích, cơ chế chuyển và yêu cầu pháp lý áp dụng. Không nên mặc định mã hóa hoặc điều khoản hợp đồng đơn lẻ đủ giải quyết mọi yêu cầu chuyển dữ liệu.

### Thay đổi nhà cung cấp phụ

Nhà cung cấp chính có thể sử dụng nhà cung cấp phụ mới hoặc thay đổi vị trí xử lý. Hợp đồng và quy trình quản lý thay đổi cần yêu cầu thông báo, đánh giá tác động và phê duyệt phù hợp trước khi thay đổi có hiệu lực.

## 23. Hồ sơ, bằng chứng và quản lý PIA

Hồ sơ PIA giúp chứng minh quá trình đánh giá và quyết định đã được thực hiện có trách nhiệm. Hồ sơ cũng hỗ trợ đánh giá lại khi hoạt động thay đổi.

### Hồ sơ cần lưu

- Kết quả sàng lọc và căn cứ quyết định.
- Mô tả hoạt động xử lý và mục đích.
- Bản đồ luồng dữ liệu và phiên bản.
- Danh mục dữ liệu, chủ thể, bên nhận và nhà cung cấp phụ.
- Đánh giá tính cần thiết và tương xứng.
- Kịch bản tác động và phương pháp xếp mức.
- Biện pháp hiện có và biện pháp bổ sung.
- Rủi ro còn lại và quyết định chấp nhận hoặc xử lý.
- Ý kiến tham vấn và cách phản hồi.
- Kế hoạch hành động, chủ sở hữu, thời hạn và bằng chứng.
- Quyết định phê duyệt và lịch rà soát.

### Chất lượng bằng chứng

Bằng chứng cần liên quan, đầy đủ, chính xác, cập nhật, truy vết được và được bảo vệ. Một tuyên bố của nhà cung cấp hoặc chủ dự án cần được đối chiếu với hợp đồng, cấu hình, kết quả kiểm tra hoặc tài liệu phù hợp.

### Bảo vệ hồ sơ PIA

Hồ sơ có thể chứa sơ đồ hệ thống, luồng dữ liệu, lỗ hổng, thông tin nhà cung cấp và dữ liệu cá nhân. Cần giới hạn người truy cập, lưu trữ an toàn, quản lý phiên bản và tuân thủ thời hạn lưu giữ.

## 24. Theo dõi, rà soát lại và quản lý thay đổi

PIA là tài liệu sống gắn với hoạt động xử lý. Đánh giá cần được cập nhật khi giả định ban đầu không còn đúng.

### Sự kiện kích hoạt rà soát

- Thay đổi mục đích hoặc căn cứ xử lý.
- Thu thập thêm dữ liệu hoặc tăng độ nhạy cảm.
- Tăng số lượng cá nhân hoặc phạm vi địa lý.
- Thêm bên nhận, nhà cung cấp phụ hoặc chuyển dữ liệu.
- Thay đổi thuật toán, mô hình AI hoặc quyết định tự động.
- Thay đổi thời gian lưu giữ hoặc cơ chế xóa.
- Xuất hiện khiếu nại, yêu cầu quyền hoặc sự cố.
- Kiểm soát quan trọng không còn hiệu lực.
- Có quy định, hợp đồng hoặc hướng dẫn mới.
- Phát hiện tác động thực tế khác với giả định ban đầu.

### Rà soát định kỳ

Ngay cả khi không có thay đổi lớn, tổ chức nên đặt tần suất rà soát theo mức độ rủi ro và tốc độ thay đổi. Hoạt động có rủi ro cao hoặc công nghệ thay đổi nhanh có thể cần rà soát thường xuyên hơn.

### Theo dõi hiệu lực biện pháp

Không chỉ kiểm tra hành động đã đóng mà còn cần xem biện pháp có duy trì hiệu lực, có phát sinh tác động phụ và có còn phù hợp với hoạt động thực tế không.

### Sự cố và bài học

Khi có sự cố, khiếu nại hoặc yêu cầu quyền, cần đối chiếu với PIA để xem kịch bản đã được nhận diện chưa, giả định nào sai và biện pháp nào không hoạt động. Kết quả có thể dẫn đến cập nhật PIA, quy trình hoặc thiết kế.

## 25. Những sai lầm thường gặp

**Thực hiện PIA quá muộn.** Khi thiết kế và hợp đồng đã cố định, tổ chức khó thay đổi cách xử lý và có thể chỉ ghi nhận rủi ro mà không giảm được rủi ro.

**Chỉ đánh giá an ninh dữ liệu.** Mã hóa và kiểm soát truy cập không giải quyết việc thu thập quá mức, dùng sai mục đích hoặc quyết định gây bất lợi.

**Mô tả mục đích quá chung.** Mục đích không rõ khiến tổ chức khó xác định dữ liệu cần thiết và giới hạn sử dụng.

**Không lập bản đồ luồng dữ liệu.** Bỏ sót API, log, bản sao lưu, nhà cung cấp phụ hoặc dữ liệu dẫn xuất có thể làm đánh giá thiếu phạm vi.

**Chỉ xem xét tác động đến tổ chức.** PIA cần tập trung vào quyền và lợi ích của cá nhân, kể cả khi tổ chức không chịu tổn thất tài chính trực tiếp.

**Coi dữ liệu giả danh là dữ liệu ẩn danh.** Nếu còn khả năng liên kết lại, rủi ro nhận diện vẫn tồn tại.

**Dùng điểm số mà không giải thích.** Ma trận không thay thế kịch bản, bằng chứng, giả định và lập luận.

**Chỉ ghi biện pháp dự kiến.** Kiểm soát chưa triển khai không thể được coi là đã giảm rủi ro.

**Không tham vấn đúng người.** Thiếu ý kiến pháp chế, privacy, kỹ thuật, vận hành hoặc nhóm bị ảnh hưởng có thể khiến tác động quan trọng bị bỏ sót.

**Không quản lý nhà cung cấp phụ.** Luồng dữ liệu thực tế có thể vượt khỏi những gì được mô tả trong hợp đồng chính.

**Coi chấp nhận rủi ro là miễn nghĩa vụ.** Quyết định nội bộ không tự loại bỏ quyền của cá nhân hoặc nghĩa vụ pháp lý.

**Không cập nhật PIA sau thay đổi.** Báo cáo cũ có thể không còn phản ánh mục đích, dữ liệu và biện pháp hiện tại.

**Đóng hành động mà không kiểm tra hiệu lực.** Hoàn thành tài liệu hoặc cấu hình không chứng minh tác động đã được giảm.

## 26. Checklist chất lượng PIA

Trước khi phê duyệt, nhóm đánh giá có thể sử dụng checklist:

1. Chủ sở hữu, mục tiêu và phạm vi PIA đã rõ chưa?
2. Kết quả sàng lọc và lý do cần/không cần đánh giá chuyên sâu đã được lưu chưa?
3. Mục đích xử lý có cụ thể và được xác định trước không?
4. Chủ thể dữ liệu, loại dữ liệu, quy mô và nhóm dễ bị tổn thương đã được xác định chưa?
5. Bản đồ luồng dữ liệu có bao gồm hệ thống, API, nhà cung cấp phụ, log và bản sao lưu không?
6. Vai trò của các bên và bên nhận dữ liệu đã được xác minh chưa?
7. Tính cần thiết, tương xứng và phương án ít xâm phạm hơn đã được xem xét chưa?
8. Thời hạn lưu giữ, xóa và xử lý dữ liệu dẫn xuất đã rõ chưa?
9. Tác động đến cá nhân đã được phân tích theo kịch bản cụ thể chưa?
10. Rủi ro có xét đến khả năng, mức độ, phạm vi và khả năng khắc phục không?
11. Biện pháp có chủ sở hữu, thời hạn và bằng chứng hiệu lực không?
12. Rủi ro còn lại đã được đánh giá và trình đúng thẩm quyền chưa?
13. Ý kiến tham vấn đã được ghi nhận và xử lý chưa?
14. Nghĩa vụ DPIA hoặc tham vấn theo luật áp dụng đã được xác minh chưa?
15. Quyết định triển khai có điều kiện và trách nhiệm rõ ràng không?
16. Có chỉ số và sự kiện kích hoạt đánh giá lại không?
17. Hồ sơ được bảo vệ, quản lý phiên bản và truy xuất được không?

## Tự kiểm tra

**Tình huống:** Một nền tảng thương mại điện tử muốn bổ sung tính năng dự đoán khả năng mua hàng. Nền tảng dự định kết hợp lịch sử đơn hàng, từ khóa tìm kiếm, vị trí gần đúng, thời gian truy cập và dữ liệu tương tác với bộ phận hỗ trợ. Một nhà cung cấp AI sẽ xử lý dữ liệu để tạo nhóm sở thích và điểm dự đoán. Nhóm sản phẩm muốn lưu dữ liệu vô thời hạn để cải thiện mô hình trong tương lai. Người dùng hiện chỉ được thông báo chung rằng dữ liệu được dùng để cải thiện dịch vụ.

Hãy xác định:

- Vì sao hoạt động này cần được sàng lọc và có thể cần PIA chuyên sâu?
- Những nhóm dữ liệu, chủ thể, bên nhận và luồng dữ liệu nào cần mô tả?
- Mục đích nào cần được làm rõ và dữ liệu nào có thể không cần thiết?
- Những tác động quyền riêng tư nào có thể phát sinh từ profiling và suy luận sở thích?
- Biện pháp nào có thể giảm lượng dữ liệu, giới hạn mục đích và tăng minh bạch?
- Cần đánh giá nhà cung cấp AI và dữ liệu dẫn xuất ra sao?
- Điều kiện nào cần đáp ứng trước khi triển khai và khi nào phải đánh giá lại?

**Gợi ý trả lời:** Hoạt động kết hợp nhiều nguồn dữ liệu, tạo hồ sơ và suy luận sở thích, chia sẻ với nhà cung cấp AI và dự kiến lưu giữ không giới hạn. Cần mô tả dữ liệu đầu vào, nguồn, mục đích, thời gian, hệ thống, bên nhận, nhà cung cấp phụ và việc sử dụng kết quả. Nhóm sản phẩm cần xác định mục đích dự đoán cụ thể, kiểm tra dữ liệu nào thực sự cần, xem xét loại bỏ vị trí hoặc giảm độ chi tiết, giới hạn thời gian lưu và đánh giá khả năng dùng dữ liệu tổng hợp. Tác động có thể gồm suy luận thuộc tính nhạy cảm, quảng cáo không mong muốn, phân biệt đối xử, mất quyền kiểm soát và dùng kết quả cho mục đích khác. Biện pháp gồm thông báo rõ ràng, giới hạn mục đích, quyền phản đối hoặc lựa chọn theo yêu cầu áp dụng, kiểm soát truy cập, kiểm tra thiên lệch, giới hạn sử dụng điểm dự đoán và quy trình xem xét của con người khi có quyết định ảnh hưởng đáng kể. Cần đánh giá vai trò nhà cung cấp, dữ liệu huấn luyện, vị trí xử lý, nhà cung cấp phụ, quyền xóa và điều khoản sử dụng dữ liệu. Chỉ triển khai sau khi biện pháp trọng yếu được xác minh, rủi ro còn lại được phê duyệt đúng thẩm quyền và các nghĩa vụ pháp lý liên quan đã được xác định. Đánh giá lại khi thay đổi mô hình, dữ liệu, mục đích, nhà cung cấp hoặc quy mô.

## Kết luận

Privacy impact assessment giúp tổ chức hiểu và giảm tác động của hoạt động xử lý dữ liệu cá nhân đối với quyền và lợi ích của con người. Một PIA có chất lượng mô tả đúng mục đích, dữ liệu, chủ thể, luồng xử lý và bên tham gia; kiểm tra tính cần thiết, tương xứng và tối thiểu hóa; nhận diện kịch bản gây hại; đánh giá rủi ro; và xác định biện pháp có thể kiểm chứng. Kết quả cần được tham vấn, phê duyệt bởi người có thẩm quyền, chuyển thành hành động có chủ sở hữu và theo dõi trong suốt vòng đời xử lý. Khi mục đích, dữ liệu, công nghệ hoặc bên nhận thay đổi, PIA phải được xem xét lại để tiếp tục phản ánh thực tế. Nhờ đó, quyền riêng tư được đưa vào quyết định thiết kế và vận hành, thay vì chỉ được xem xét sau khi vấn đề đã xảy ra.
