# Post-incident review

Khi một sự cố an toàn thông tin kết thúc, dịch vụ có thể đã được khôi phục và các biện pháp khẩn cấp đã được thu hồi, nhưng tổ chức vẫn cần trả lời những câu hỏi quan trọng: điều gì đã xảy ra, vì sao sự cố có thể xảy ra, tổ chức đã phát hiện và phản ứng như thế nào, tác động thực tế là gì và cần thay đổi điều gì để giảm khả năng tái diễn. Nếu chỉ đóng phiếu sự cố sau khi hệ thống hoạt động trở lại, tổ chức có thể bỏ lỡ cơ hội sửa những điểm yếu trong công nghệ, quy trình, con người và cơ chế quản trị.

**Post-incident review (đánh giá sau sự cố)** là hoạt động xem xét có cấu trúc sau khi xử lý một sự cố để tái dựng diễn biến, đánh giá tác động và hiệu quả ứng phó, xác định nguyên nhân cùng các yếu tố góp phần, rút ra bài học và theo dõi hành động cải tiến. Kết quả giúp tổ chức cập nhật kiểm soát, quy trình, kiến trúc, năng lực phát hiện, kế hoạch phục hồi và hồ sơ rủi ro.

Một cuộc đánh giá tốt tập trung vào bằng chứng và cách hệ thống vận hành trong bối cảnh thực tế. Mục tiêu là hiểu điều kiện khiến sự cố xảy ra và vì sao các lớp phòng vệ không ngăn chặn hoặc phát hiện sớm hơn, đồng thời ghi nhận những gì đã hoạt động hiệu quả. Việc tìm hiểu cần công bằng, tôn trọng người tham gia và hướng đến cải tiến. Nếu có dấu hiệu cố ý vi phạm, gian lận hoặc hành vi cần điều tra riêng, tổ chức phải xử lý theo quy trình có thẩm quyền, bảo đảm tính độc lập và bảo toàn bằng chứng.

Trong quản trị rủi ro an toàn thông tin, post-incident review tạo vòng phản hồi từ sự cố thực tế trở lại sổ đăng ký rủi ro, khẩu vị rủi ro, kiểm soát, chính sách, đánh giá nhà cung cấp và kế hoạch liên tục kinh doanh. Bài học chỉ tạo ra giá trị khi được chuyển thành hành động có chủ sở hữu, thời hạn, tiêu chí hoàn thành và bằng chứng xác minh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích, phạm vi và nguyên tắc của post-incident review.
- Xác định thời điểm, điều kiện và thành phần tham gia đánh giá sau sự cố.
- Thu thập và bảo toàn thông tin để tái dựng dòng thời gian đáng tin cậy.
- Phân biệt nguyên nhân trực tiếp, nguyên nhân gốc và yếu tố góp phần.
- Đánh giá hiệu quả phát hiện, phân loại, thông báo, ứng phó, phục hồi và phối hợp.
- Xác định tác động đến dữ liệu, dịch vụ, khách hàng, nghĩa vụ và bên thứ ba.
- Chuyển bài học thành hành động cải tiến có thể đo lường và xác minh.
- Cập nhật rủi ro, kiểm soát, quy trình và bằng chứng quản trị sau sự cố.
- Theo dõi hiệu quả hành động và kiểm tra nguy cơ tái diễn.

## 1. Khái niệm và mục đích của post-incident review

Post-incident review là một hoạt động học hỏi và quản trị được thực hiện sau một sự cố đã được kiểm soát ở mức đủ an toàn để nhóm có thể phân tích. Hoạt động xem xét cả sự kiện kỹ thuật lẫn bối cảnh tổ chức: quy trình, quyết định, vai trò, thông tin sẵn có, phụ thuộc, nhà cung cấp và các kiểm soát.

Đánh giá sau sự cố không chỉ dành cho sự cố nghiêm trọng. Những sự cố nhỏ, sự cố suýt xảy ra (near miss), cảnh báo được xử lý trước khi gây thiệt hại và sự kiện lặp lại cũng có thể cung cấp thông tin quan trọng. Phạm vi và độ sâu đánh giá nên tương xứng với tác động, mức rủi ro và khả năng học hỏi.

### 1.1. Mục đích

- **Hiểu điều đã xảy ra:** xây dựng diễn biến dựa trên dữ liệu, mốc thời gian và bằng chứng.
- **Xác định nguyên nhân:** tìm điều kiện kỹ thuật và tổ chức tạo ra hoặc làm tăng khả năng sự cố.
- **Đánh giá phản ứng:** xem xét phát hiện, phân loại, quyết định, cô lập, khôi phục và truyền thông.
- **Định lượng tác động:** xác định dữ liệu, hệ thống, hoạt động, khách hàng và nghĩa vụ bị ảnh hưởng.
- **Ghi nhận điều đã làm tốt:** xác định kiểm soát và hành động giúp giới hạn thiệt hại.
- **Ngăn tái diễn:** xây dựng hành động cải tiến và kiểm tra hiệu quả.
- **Cập nhật quản trị:** điều chỉnh rủi ro, kiểm soát, chính sách, kế hoạch và bằng chứng.

### 1.2. Phân biệt các hoạt động liên quan

| Hoạt động | Trọng tâm | Đầu ra |
|---|---|---|
| Incident response | Phát hiện, phân loại, cô lập, xử lý và khôi phục sự cố | Dịch vụ được kiểm soát, bằng chứng được bảo toàn, báo cáo tình huống |
| Post-incident review | Học từ sự cố và cải tiến hệ thống quản trị | Dòng thời gian, phân tích nguyên nhân, bài học và hành động |
| Digital forensics | Thu thập, bảo toàn và phân tích chứng cứ số theo phương pháp phù hợp | Bản ghi kỹ thuật và kết luận điều tra |
| Root cause analysis | Phân tích nguyên nhân và điều kiện góp phần | Mô hình nguyên nhân, giả thuyết được kiểm chứng |
| Compliance investigation | Xác định việc đáp ứng nghĩa vụ, quy định hoặc hợp đồng | Kết luận tuân thủ và hành động xử lý |
| Disciplinary investigation | Xem xét hành vi cá nhân theo quy trình nhân sự hoặc pháp lý | Kết quả điều tra theo thẩm quyền |

Các hoạt động có thể dùng chung một số thông tin nhưng có mục tiêu, quyền truy cập và yêu cầu bảo toàn hồ sơ khác nhau. Post-incident review không thay thế điều tra pháp chứng hoặc quy trình xử lý hành vi vi phạm khi những hoạt động đó cần được thực hiện.

### 1.3. Nguyên tắc học hỏi không đổ lỗi

Đánh giá sau sự cố nên tập trung vào cách hệ thống, quy trình và bối cảnh ảnh hưởng đến quyết định. Khi sự cố xảy ra, người tham gia thường hành động với thông tin chưa đầy đủ, áp lực thời gian và các giới hạn của công cụ hoặc quy trình hiện có. Chỉ hỏi “ai đã làm sai?” thường không giải thích được vì sao một thao tác có thể gây tác động lớn hoặc vì sao kiểm soát không phát hiện.

Nguyên tắc học hỏi không đổ lỗi (blameless learning) không có nghĩa bỏ qua trách nhiệm hoặc dung thứ hành vi cố ý. Nó yêu cầu phân tích công bằng, dựa trên bằng chứng, phân biệt sai sót hợp lý trong bối cảnh với hành vi cố ý hoặc vi phạm chính sách. Khi phát hiện dấu hiệu cần điều tra riêng, phải chuyển sang quy trình phù hợp, không kết luận dựa trên suy đoán trong buổi review.

### 1.4. Phạm vi đánh giá

Một cuộc review có thể xem xét:

- Sự kiện, cảnh báo và quyết định trong toàn bộ vòng đời sự cố.
- Tài sản, dữ liệu, hệ thống và môi trường liên quan.
- Nguyên nhân kỹ thuật, cấu hình và lỗ hổng.
- Quy trình phát hiện, phân loại, chuyển cấp và xử lý.
- Vai trò, thẩm quyền, nguồn lực và kênh liên lạc.
- Nhà cung cấp, bên phụ và hệ thống tích hợp.
- Tác động nghiệp vụ, khách hàng và nghĩa vụ.
- Khả năng phục hồi, sao lưu và tính toàn vẹn dữ liệu.
- Bài học, hành động và cách xác minh hiệu quả.

Phạm vi cần ghi rõ thời gian, hệ thống, giả định và giới hạn dữ liệu. Nếu chưa thể xác định một tác động hoặc nguyên nhân, hãy ghi là chưa xác minh thay vì đưa ra kết luận chắc chắn.

## 2. Khi nào cần tổ chức post-incident review?

Tổ chức cần có tiêu chí xác định sự cố nào phải review đầy đủ, sự cố nào dùng hình thức rút gọn và ai có quyền quyết định. Nếu tiêu chí không rõ, sự cố có tác động lớn có thể bị đóng mà không có bài học hoặc các nhóm có thể tốn nguồn lực review mọi cảnh báo nhỏ theo cùng một cách.

### 2.1. Các trường hợp nên review

- Sự cố có tác động lớn đến tính bảo mật, toàn vẹn hoặc sẵn sàng của dữ liệu và dịch vụ.
- Sự cố ảnh hưởng khách hàng, đối tác hoặc hoạt động trọng yếu.
- Có khả năng phát sinh nghĩa vụ thông báo hoặc báo cáo.
- Sự cố kéo dài, lan rộng hoặc cần nhiều nhóm phối hợp.
- Phương án cô lập, rollback hoặc recovery không đạt mục tiêu.
- Kiểm soát không phát hiện hoặc phát hiện chậm so với kỳ vọng.
- Sự cố tái diễn hoặc có cùng nguyên nhân ở nhiều hệ thống.
- Có sự tham gia của nhà cung cấp hoặc chuỗi cung ứng.
- Có near miss cho thấy một kiểm soát quan trọng có thể thất bại.
- Có yêu cầu từ lãnh đạo, khách hàng, cơ quan quản lý hoặc kiểm toán.

### 2.2. Phân loại độ sâu review

| Hình thức | Trường hợp tham khảo | Đầu ra |
|---|---|---|
| Review rút gọn | Sự cố tác động thấp, phạm vi rõ, xử lý đơn giản | Tóm tắt sự kiện, nguyên nhân đã biết và một số hành động |
| Review tiêu chuẩn | Sự cố có ảnh hưởng đáng kể hoặc nhiều nhóm tham gia | Dòng thời gian, phân tích nguyên nhân, đánh giá ứng phó và kế hoạch cải tiến |
| Review chuyên sâu | Sự cố nghiêm trọng, phức tạp, liên quan dữ liệu nhạy cảm hoặc nghĩa vụ lớn | Phân tích đa nhóm, bằng chứng mở rộng, chuyên gia độc lập và giám sát cấp cao |

Đây là mô hình tham khảo. Tổ chức cần gắn tiêu chí với phân loại mức độ sự cố, tác động, khẩu vị rủi ro và nghĩa vụ áp dụng.

### 2.3. Near miss cũng cần được xem xét

Near miss là sự kiện có khả năng gây tác động nhưng được ngăn chặn hoặc không gây hậu quả đáng kể. Ví dụ, một cấu hình lưu trữ được phát hiện công khai trước khi dữ liệu bị truy cập, hoặc một tài khoản đặc quyền bị sử dụng bất thường nhưng cảnh báo đã kích hoạt kịp thời.

Review near miss giúp phát hiện điểm yếu trước khi xảy ra thiệt hại. Không nên chỉ dựa vào mức thiệt hại thực tế để quyết định có học hỏi hay không; cần xem cả mức tác động tiềm tàng và mức độ phụ thuộc vào may mắn hoặc một lớp kiểm soát duy nhất.

### 2.4. Thời điểm bắt đầu

Review nên được tổ chức khi:

- Sự cố đã được kiểm soát đủ để nhóm có thể phân tích.
- Dịch vụ và dữ liệu đã ở trạng thái đủ ổn định để xác định tác động ban đầu.
- Các bằng chứng quan trọng đã được bảo toàn.
- Có người điều phối và các vai trò chủ chốt có thể tham gia.

Không cần chờ mọi câu hỏi được trả lời mới bắt đầu. Có thể tổ chức buổi review ban đầu với dữ liệu đã biết, ghi rõ nội dung còn thiếu và bổ sung phân tích sau. Nếu điều tra pháp chứng hoặc yêu cầu pháp lý đang tiếp diễn, cần phối hợp để không ảnh hưởng việc bảo toàn chứng cứ.

## 3. Chuẩn bị cho cuộc review

Chuẩn bị tốt giúp buổi review tập trung vào việc hiểu sự kiện thay vì dành phần lớn thời gian tìm tài liệu hoặc tranh luận về phạm vi.

### 3.1. Chỉ định người điều phối

Người điều phối (facilitator) tổ chức cuộc review, xác định mục tiêu, quản lý thảo luận, bảo đảm các ý kiến được ghi nhận và tránh quy kết khi chưa có bằng chứng. Người điều phối nên có khả năng đặt câu hỏi trung lập và hiểu quy trình sự cố. Với sự cố nghiêm trọng, nên cân nhắc người điều phối không trực tiếp ra các quyết định gây tranh cãi trong sự cố.

### 3.2. Xác định người tham gia

Tùy phạm vi, có thể mời:

- Incident commander hoặc người chỉ huy sự cố.
- Nhóm SOC, an toàn thông tin và điều tra.
- Nhóm hạ tầng, ứng dụng, mạng, dữ liệu và vận hành.
- Chủ sở hữu dịch vụ và đại diện nghiệp vụ.
- Quản lý nhà cung cấp và nhóm hỗ trợ bên ngoài.
- Pháp chế, tuân thủ, quyền riêng tư hoặc quan hệ khách hàng.
- Truyền thông và quản lý khủng hoảng khi cần.
- Người ghi biên bản và theo dõi hành động.
- Chuyên gia độc lập nếu cần đánh giá khách quan.

Không phải ai cũng cần tham gia toàn bộ buổi họp. Có thể tổ chức các phiên chuyên đề và một phiên tổng hợp, đồng thời giới hạn thông tin nhạy cảm theo nhu cầu công việc.

### 3.3. Thu thập tài liệu

Tài liệu có thể gồm:

- Hồ sơ sự cố và phân loại mức độ.
- Cảnh báo, ticket, nhật ký và báo cáo giám sát.
- Dòng thời gian do các nhóm ghi nhận.
- Biên bản quyết định và phê duyệt.
- Sơ đồ kiến trúc, luồng dữ liệu và danh mục tài sản.
- Kết quả điều tra kỹ thuật và pháp chứng.
- Thông tin từ nhà cung cấp và bên phụ.
- Hồ sơ thay đổi, triển khai và cấu hình.
- Kết quả cô lập, rollback, restore và recovery.
- Thông tin liên lạc với khách hàng hoặc cơ quan có thẩm quyền trong phạm vi được phép.
- Tài liệu chính sách, quy trình và kế hoạch ứng phó có hiệu lực tại thời điểm sự cố.

### 3.4. Xác định quy tắc xử lý thông tin

Hồ sơ sự cố có thể chứa dữ liệu cá nhân, thông tin xác thực, địa chỉ hệ thống, lỗ hổng, bí mật kinh doanh hoặc nội dung điều tra. Trước khi chia sẻ:

- Xác định phân loại và người được phép truy cập.
- Dùng kho lưu trữ và kênh trao đổi được phê duyệt.
- Che hoặc loại bỏ thông tin không cần thiết.
- Không đưa mật khẩu, token, khóa riêng hoặc bí mật vào biên bản.
- Giữ nguyên bản gốc của chứng cứ theo quy trình bảo toàn.
- Ghi nhận nguồn, thời điểm và người cung cấp.

### 3.5. Gửi câu hỏi trước

Người tham gia có thể chuẩn bị câu trả lời cho các câu hỏi:

- Bạn nhận được thông tin gì và vào thời điểm nào?
- Bạn đã thực hiện quyết định hoặc thao tác nào?
- Điều gì giúp bạn nhận biết vấn đề?
- Điều gì làm chậm hoặc gây khó khăn?
- Công cụ, quy trình hoặc thông tin nào còn thiếu?
- Có giả định nào hóa ra không đúng?
- Điều gì đã hoạt động tốt và nên được duy trì?

Mục tiêu là thu thập góc nhìn theo vai trò, không yêu cầu người tham gia tự kết luận nguyên nhân trước khi xem xét bằng chứng chung.

## 4. Tái dựng dòng thời gian sự cố

Dòng thời gian (incident timeline) là cơ sở để hiểu sự kiện đã phát triển như thế nào, thông tin đến với từng nhóm ra sao và quyết định được đưa ra trong bối cảnh nào. Dòng thời gian cần phân biệt thời điểm sự kiện thực tế, thời điểm hệ thống ghi nhận, thời điểm con người nhận biết và thời điểm hành động bắt đầu.

### 4.1. Các mốc cần thu thập

- Sự kiện hoặc điều kiện ban đầu xuất hiện.
- Dấu hiệu đầu tiên được ghi nhận.
- Cảnh báo được tạo và chuyển đến người nhận.
- Sự cố được xác nhận và phân loại.
- Người chỉ huy và nhóm xử lý được kích hoạt.
- Phạm vi ảnh hưởng được xác định và cập nhật.
- Các quyết định cô lập hoặc giảm thiểu được thực hiện.
- Khách hàng, đối tác hoặc cơ quan có thẩm quyền được thông báo khi cần.
- Dịch vụ hoặc dữ liệu được phục hồi.
- Các kiểm tra xác minh được hoàn thành.
- Sự cố được chuyển sang theo dõi và đóng.

### 4.2. Nguồn thời gian

Nguồn có thể gồm:

- Nhật ký ứng dụng, hệ điều hành, mạng và nền tảng cloud.
- SIEM, EDR, hệ thống cảnh báo và ticket.
- Lịch trực, kênh điều phối và biên bản cuộc gọi.
- Nhật ký triển khai, thay đổi cấu hình và truy cập quản trị.
- Dữ liệu từ nhà cung cấp và dịch vụ tích hợp.
- Hồ sơ khách hàng, giao dịch hoặc quy trình nghiệp vụ.

Các hệ thống có thể dùng múi giờ khác nhau hoặc đồng hồ chưa đồng bộ. Khi tổng hợp, cần chuẩn hóa múi giờ và ghi rõ nguồn. Nếu thời điểm chỉ là ước lượng, đánh dấu mức độ tin cậy thay vì trình bày như một sự kiện chính xác.

### 4.3. Mẫu timeline

| Thời điểm | Sự kiện | Nguồn | Nhóm liên quan | Độ tin cậy |
|---|---|---|---|---|
| T0 | Điều kiện bất thường đầu tiên xuất hiện | Log dịch vụ | Vận hành | Cao |
| T1 | Hệ thống tạo cảnh báo | SIEM | SOC | Cao |
| T2 | Người trực xác nhận cảnh báo | Ticket | SOC | Trung bình |
| T3 | Phạm vi ảnh hưởng được xác định | Báo cáo kỹ thuật | Ứng dụng | Trung bình |
| T4 | Biện pháp cô lập được phê duyệt | Biên bản điều phối | Incident command | Cao |
| T5 | Dịch vụ được phục hồi | Health check và xác nhận nghiệp vụ | Vận hành | Cao |

Các mốc T0-T5 chỉ minh họa cấu trúc, không đại diện cho một sự cố cụ thể.

### 4.4. Phân biệt sự kiện và diễn giải

Ví dụ:

- **Sự kiện:** hệ thống ghi nhận một tài khoản truy cập kho dữ liệu từ một vị trí chưa từng thấy.
- **Diễn giải:** có thể tài khoản bị chiếm đoạt.
- **Giả thuyết cần kiểm tra:** người dùng đang đi công tác, kết nối qua VPN hoặc thông tin xác thực bị lộ.

Ghi rõ sự kiện, diễn giải và giả thuyết giúp tránh việc giả thuyết ban đầu trở thành “sự thật” trong báo cáo. Kết luận cần dựa trên bằng chứng và ghi nhận những điều chưa thể xác định.

### 4.5. Khoảng trống trong dòng thời gian

Nếu thiếu log hoặc dữ liệu không đầy đủ, ghi rõ:

- Khoảng thời gian không có dữ liệu.
- Nguồn log không được bật hoặc đã hết thời hạn lưu.
- Đồng hồ không đồng bộ.
- Hệ thống bên thứ ba chưa cung cấp thông tin.
- Sự kiện chỉ được xác nhận qua phỏng vấn.

Khoảng trống có thể là một phát hiện quản trị riêng. Tổ chức cần đánh giá liệu thiếu bằng chứng có làm giảm khả năng phát hiện, điều tra hoặc đáp ứng nghĩa vụ hay không.

## 5. Xác định tác động và phạm vi ảnh hưởng

Đánh giá tác động cần vượt ra ngoài trạng thái kỹ thuật của máy chủ. Một hệ thống có thể được khôi phục nhưng dữ liệu đã bị truy cập, khách hàng đã bị ảnh hưởng hoặc tổ chức vẫn còn nghĩa vụ xử lý.

### 5.1. Các chiều tác động

| Chiều tác động | Nội dung cần xác định |
|---|---|
| Bảo mật | Dữ liệu hoặc thông tin có bị xem, sao chép hoặc tiết lộ trái phép không? |
| Toàn vẹn | Dữ liệu, cấu hình hoặc giao dịch có bị sửa đổi hoặc xóa không? |
| Sẵn sàng | Dịch vụ hoặc dữ liệu bị gián đoạn trong phạm vi nào? |
| Quyền riêng tư | Có dữ liệu cá nhân hoặc quyền của chủ thể dữ liệu bị ảnh hưởng không? |
| Nghiệp vụ | Quy trình, doanh thu, dịch vụ và năng lực vận hành bị ảnh hưởng ra sao? |
| Khách hàng và đối tác | Ai bị ảnh hưởng, mức độ và thời gian? |
| Pháp lý và tuân thủ | Có nghĩa vụ thông báo, lưu hồ sơ, báo cáo hoặc khắc phục không? |
| Tài chính | Có chi phí ứng phó, khôi phục, bồi thường hoặc gián đoạn không? |
| Danh tiếng | Niềm tin và quan hệ với các bên liên quan bị ảnh hưởng thế nào? |
| An toàn con người | Có hệ thống hoặc dữ liệu ảnh hưởng đến an toàn vật lý hay không? |

### 5.2. Xác định dữ liệu và tài sản bị ảnh hưởng

Đối chiếu danh mục tài sản, sơ đồ luồng dữ liệu, log và thông tin từ chủ sở hữu. Cần ghi:

- Hệ thống, tài khoản, thiết bị, dịch vụ và nhà cung cấp liên quan.
- Loại dữ liệu và mức phân loại.
- Số lượng hoặc phạm vi bản ghi nếu có thể xác định.
- Khoảng thời gian dữ liệu bị phơi nhiễm hoặc gián đoạn.
- Người dùng, khách hàng và đơn vị chịu ảnh hưởng.
- Bản sao, bản xuất hoặc hệ thống tích hợp có thể bị tác động.

Nếu chưa xác định được số lượng chính xác, nêu phương pháp ước lượng và khoảng bất định. Không đưa ra con số chắc chắn khi dữ liệu chưa đủ.

### 5.3. Phân biệt tác động đã xác nhận và tác động tiềm tàng

- **Đã xác nhận:** có bằng chứng trực tiếp hỗ trợ.
- **Có khả năng:** có dấu hiệu đáng tin cậy nhưng chưa đủ chứng cứ kết luận.
- **Chưa xác định:** dữ liệu hiện có chưa cho phép đánh giá.
- **Không bị ảnh hưởng trong phạm vi kiểm tra:** đã có kiểm tra đủ để loại trừ trong phạm vi cụ thể.

Không nên dùng “không bị ảnh hưởng” nếu chỉ đơn giản là không tìm thấy log. Phải ghi phạm vi kiểm tra, nguồn và giới hạn.

### 5.4. Nghĩa vụ và thông báo

Khi sự cố liên quan dữ liệu cá nhân, dịch vụ được quản lý hoặc cam kết hợp đồng, cần xác định nghĩa vụ thông báo và thời hạn theo nguồn áp dụng. Pháp chế, quyền riêng tư và tuân thủ cần tham gia khi phù hợp. Post-incident review có thể đánh giá tổ chức đã nhận diện và đáp ứng nghĩa vụ thế nào, nhưng không thay thế quyết định pháp lý trong thời điểm ứng phó.

Hồ sơ cần ghi loại nghĩa vụ, căn cứ, người đánh giá, quyết định, thời điểm và bằng chứng thông báo. Nếu một nghĩa vụ chưa rõ, cần ghi trạng thái cần xác minh và người chịu trách nhiệm.

## 6. Phân tích nguyên nhân và yếu tố góp phần

Mục tiêu của phân tích nguyên nhân là hiểu điều kiện nào cho phép sự cố xảy ra và điều gì làm tăng tác động hoặc kéo dài thời gian xử lý. Không nên dừng ở triệu chứng gần nhất hoặc một thao tác cuối cùng của cá nhân.

### 6.1. Phân biệt các khái niệm

- **Sự kiện khởi phát:** điều kiện hoặc hành động làm sự cố bắt đầu.
- **Nguyên nhân trực tiếp:** yếu tố gần nhất tạo ra hành vi hoặc lỗi quan sát được.
- **Nguyên nhân gốc:** điều kiện nền tảng mà nếu được xử lý phù hợp, khả năng hoặc tác động của sự cố sẽ giảm đáng kể.
- **Yếu tố góp phần:** điều kiện làm sự cố dễ xảy ra hơn, khó phát hiện hơn hoặc nghiêm trọng hơn.
- **Điểm thất bại kiểm soát:** kiểm soát được thiết kế để ngăn, phát hiện hoặc giảm tác động nhưng không hoạt động như kỳ vọng.

Một sự cố thường có nhiều nguyên nhân và yếu tố góp phần. Không phải lúc nào cũng có một “nguyên nhân gốc” duy nhất.

### 6.2. Ví dụ phân tích

Giả sử một tài khoản dịch vụ có quyền đọc rộng trên kho dữ liệu và thông tin xác thực bị lộ. Hệ thống không cảnh báo khi tài khoản truy cập lượng dữ liệu bất thường.

| Lớp | Nhận định cần kiểm tra |
|---|---|
| Sự kiện khởi phát | Thông tin xác thực của tài khoản dịch vụ bị sử dụng bởi một chủ thể không được phép |
| Nguyên nhân trực tiếp | Tài khoản có thể truy cập dữ liệu ngoài phạm vi ứng dụng cần |
| Yếu tố góp phần | Secret có thời hạn dài, quyền rộng và thiếu xoay vòng |
| Điểm thất bại phát hiện | Không có cảnh báo phù hợp cho hành vi đọc dữ liệu bất thường |
| Điều kiện tổ chức | Không có chủ sở hữu rõ ràng hoặc quy trình rà soát định kỳ cho tài khoản |

Các nhận định trong bảng chỉ là giả thuyết minh họa. Review thực tế cần kiểm tra log, cấu hình, lịch sử cấp quyền, quy trình quản lý secret và phạm vi truy cập.

### 6.3. Phương pháp Five Whys

Five Whys là kỹ thuật đặt câu hỏi “vì sao?” nhiều lần để đi từ sự kiện quan sát được đến các điều kiện nền. Không nhất thiết phải dừng đúng ở năm câu hỏi; mục tiêu là tìm lời giải thích có bằng chứng.

Ví dụ:

1. Vì sao dữ liệu bị truy cập ngoài dự kiến? Vì tài khoản dịch vụ có quyền đọc phạm vi rộng.
2. Vì sao tài khoản có quyền rộng? Vì vai trò được tạo từ một mẫu quản trị chung.
3. Vì sao mẫu chung không được giới hạn? Vì chưa có yêu cầu phân quyền theo workload.
4. Vì sao yêu cầu chưa được đưa vào thiết kế? Vì quy trình phê duyệt tài khoản dịch vụ không có chủ sở hữu dữ liệu tham gia.
5. Vì sao thiếu vai trò đó? Vì RACI và tiêu chí rà soát quyền chưa bao phủ danh tính phi con người.

Kết luận có thể là cần thay đổi mẫu IAM, quy trình cấp quyền, trách nhiệm Data Owner và chiến dịch rà soát service account. Không nên chấp nhận chuỗi “vì con người bất cẩn” làm kết luận nếu chưa phân tích điều kiện hệ thống.

### 6.4. Phân tích cây nguyên nhân

Với sự cố phức tạp, có thể phân nhánh các điều kiện:

- Con người và vai trò.
- Quy trình và phê duyệt.
- Công nghệ và cấu hình.
- Dữ liệu và tài sản.
- Nhà cung cấp và phụ thuộc.
- Giám sát và phát hiện.
- Năng lực, đào tạo và nguồn lực.
- Văn hóa báo cáo và cơ chế quản trị.

Một sơ đồ nguyên nhân có thể biểu diễn quan hệ giả thuyết, nhưng cần phân biệt quan hệ đã xác minh với quan hệ còn đang điều tra.

### 6.5. Phân tích điểm thất bại kiểm soát

Với mỗi kiểm soát liên quan, hỏi:

- Mục tiêu kiểm soát là gì?
- Kiểm soát có được thiết kế phù hợp không?
- Có được triển khai trên toàn phạm vi không?
- Có hoạt động đúng tại thời điểm sự cố không?
- Có tạo log hoặc bằng chứng đủ để đánh giá không?
- Ai chịu trách nhiệm giám sát và xử lý ngoại lệ?
- Có phụ thuộc vào một người hoặc một hệ thống duy nhất không?
- Kiểm soát có bị vô hiệu hóa bởi thay đổi hoặc cấu hình khác không?

Điều này giúp phân biệt kiểm soát không tồn tại, kiểm soát được thiết kế sai, kiểm soát triển khai thiếu, kiểm soát không hoạt động và kiểm soát hoạt động nhưng không đủ để ngăn sự cố.

### 6.6. Kiểm tra giả thuyết và mức độ tin cậy

Với mỗi giả thuyết, ghi:

- Bằng chứng ủng hộ.
- Bằng chứng phản bác.
- Nguồn dữ liệu và giới hạn.
- Giả định.
- Mức độ tin cậy.
- Thông tin cần thu thập tiếp.

Nếu chưa đủ bằng chứng, hãy giữ kết luận ở trạng thái giả thuyết. Một báo cáo trung thực về điều chưa biết có giá trị hơn kết luận chắc chắn nhưng không có căn cứ.

## 7. Đánh giá hiệu quả phát hiện và phản ứng

Post-incident review cần xem xét không chỉ sự cố xảy ra như thế nào mà còn cách tổ chức nhận biết, điều phối và giảm thiểu.

### 7.1. Phát hiện

- Sự kiện đầu tiên có thể được phát hiện từ nguồn nào?
- Log và telemetry có bao phủ tài sản liên quan không?
- Cảnh báo có đủ ngữ cảnh để phân loại không?
- Ngưỡng có quá nhạy hoặc quá lỏng không?
- Cảnh báo được gửi đến đúng người và đúng kênh không?
- Có khoảng trống giám sát hoặc thời gian lưu log không?
- Có dấu hiệu trước đó nhưng chưa được xử lý không?

### 7.2. Phân loại và chuyển cấp

- Mức độ ban đầu có phản ánh đúng tác động không?
- Tiêu chí phân loại có rõ và dễ áp dụng không?
- Có chậm trễ trong việc xác nhận sự cố không?
- Ai có quyền kích hoạt incident response?
- Có cơ chế chuyển cấp ngoài giờ không?
- Các nhóm có cùng hiểu một trạng thái sự cố không?

### 7.3. Cô lập và giảm thiểu

- Biện pháp có giảm được phạm vi ảnh hưởng không?
- Có gây gián đoạn ngoài dự kiến không?
- Có bảo toàn dữ liệu và bằng chứng không?
- Quyền khẩn cấp có được cấp và thu hồi phù hợp không?
- Có phụ thuộc vào nhà cung cấp hoặc nhóm khác không?
- Quyết định có được ghi nhận và phê duyệt đúng thẩm quyền không?

### 7.4. Khôi phục

- Dịch vụ có được khôi phục theo RTO và RPO không?
- Bản sao hoặc môi trường phục hồi có đáng tin cậy không?
- Dữ liệu có toàn vẹn và nhất quán không?
- Kiểm soát bảo mật có được duy trì sau phục hồi không?
- Có đối soát giao dịch hoặc dữ liệu tồn đọng không?
- Chủ sở hữu nghiệp vụ đã xác nhận hoạt động trở lại chưa?

### 7.5. Phối hợp và truyền thông

- Vai trò và người chỉ huy có rõ không?
- Kênh liên lạc có sẵn và bảo mật không?
- Thông tin có được cập nhật nhất quán không?
- Nhà cung cấp có đáp ứng cam kết không?
- Khách hàng và bên liên quan có nhận thông tin phù hợp không?
- Có nội dung nào bị chậm do chưa rõ thẩm quyền không?

### 7.6. Điều gì đã hoạt động tốt?

Review cần ghi nhận cả kiểm soát và hành động hiệu quả:

- Cảnh báo phát hiện sớm.
- Người trực nhận diện và chuyển cấp đúng.
- Kịch bản ứng phó rõ ràng.
- Cơ chế cô lập hạn chế lan rộng.
- Bản sao lưu hoặc môi trường dự phòng hoạt động.
- Nhóm phối hợp nhanh và chia sẻ thông tin tốt.
- Nhà cung cấp hỗ trợ đúng cam kết.
- Quy trình thông báo được kích hoạt kịp thời.

Những điểm tốt cần được duy trì, chuẩn hóa hoặc mở rộng, không nên chỉ tập trung vào sai lệch.

## 8. Đánh giá quyết định và quản trị trong sự cố

Một quyết định trong sự cố cần được xem xét theo thông tin có sẵn tại thời điểm đó, thẩm quyền, mục tiêu và áp lực thực tế. Không nên đánh giá một quyết định cũ chỉ dựa trên thông tin mà nhóm biết được sau sự kiện.

### 8.1. Câu hỏi về quyết định

- Người ra quyết định có nhận được thông tin cần thiết không?
- Có hiểu rõ phạm vi và mức độ không chắc chắn không?
- Có lựa chọn thay thế nào đã được cân nhắc?
- Quyết định có phù hợp với chính sách và thẩm quyền không?
- Có cân nhắc tác động đến dữ liệu, khách hàng và dịch vụ không?
- Có điều kiện dừng hoặc đánh giá lại không?
- Lý do và thời điểm có được ghi lại không?

### 8.2. Cơ chế khẩn cấp

Trong sự cố, có thể cần quyền khẩn cấp để cô lập tài khoản, chặn kết nối hoặc chuyển dịch vụ. Review cần xác định cơ chế có sẵn, người có quyền kích hoạt, cách ghi nhận, giới hạn thời gian và việc rà soát sau thao tác.

Nếu tổ chức phải dựa vào một cá nhân duy nhất hoặc quyền không được quản lý, đó có thể là vấn đề về khả năng phục hồi và quản trị quyền.

### 8.3. Rủi ro chấp nhận trong ứng phó

Đôi khi tổ chức phải chọn giữa các phương án đều có rủi ro, ví dụ tạm dừng dịch vụ để bảo vệ dữ liệu hoặc duy trì dịch vụ với phạm vi hạn chế. Review cần ghi bối cảnh, mục tiêu, người quyết định và biện pháp giảm thiểu. Không nên đánh giá lại lựa chọn bằng cách bỏ qua những ràng buộc thực tế tại thời điểm xảy ra.

## 9. Xây dựng bài học và hành động cải tiến

Bài học chỉ hữu ích khi chuyển thành thay đổi cụ thể. Những kết luận chung như “cần tăng cường bảo mật” hoặc “cần nâng cao nhận thức” khó kiểm chứng và thường không tạo ra cải thiện bền vững.

### 9.1. Chuyển phát hiện thành hành động

Mỗi hành động cần mô tả:

- Vấn đề hoặc nguyên nhân được xử lý.
- Thay đổi cụ thể cần thực hiện.
- Kết quả mong đợi.
- Chủ sở hữu chịu trách nhiệm.
- Nhóm phối hợp và nguồn lực.
- Thời hạn và mốc trung gian.
- Mức ưu tiên dựa trên rủi ro.
- Bằng chứng hoàn thành.
- Cách xác minh hiệu lực.
- Rủi ro còn lại nếu hành động chưa hoàn tất.

### 9.2. Phân loại hành động

| Loại hành động | Ví dụ |
|---|---|
| Ngăn ngừa | Giới hạn quyền mặc định, loại bỏ secret khỏi pipeline |
| Phát hiện | Bổ sung log, cảnh báo và quy tắc phát hiện |
| Ứng phó | Cập nhật playbook, danh sách liên lạc và cơ chế chuyển cấp |
| Phục hồi | Cải thiện backup, kiểm thử restore và đối soát dữ liệu |
| Quản trị | Làm rõ RACI, thẩm quyền và quy trình ngoại lệ |
| Nhà cung cấp | Bổ sung điều khoản thông báo, bằng chứng và quyền kiểm tra |
| Con người | Đào tạo theo vai trò và diễn tập tình huống |
| Bằng chứng | Cải thiện lưu giữ, phiên bản và khả năng truy vết |

### 9.3. Ưu tiên hành động

Có thể ưu tiên theo:

- Mức độ nghiêm trọng của rủi ro được giảm.
- Khả năng tái diễn và phạm vi ảnh hưởng.
- Mức độ quan trọng của tài sản và dữ liệu.
- Nghĩa vụ hoặc thời hạn phải đáp ứng.
- Khả năng giảm thiểu nhanh bằng biện pháp tạm thời.
- Phụ thuộc và thời gian triển khai.
- Khả năng một hành động xử lý được nhiều nguyên nhân.

Hành động có tác động lớn nhưng triển khai dài có thể cần biện pháp tạm thời trong thời gian chờ. Biện pháp tạm thời cần có chủ sở hữu, thời hạn và điều kiện kết thúc.

### 9.4. Tránh hành động quá chung

Ví dụ chưa đủ cụ thể:

> Nâng cao nhận thức của nhân viên về bảo mật.

Ví dụ có thể kiểm chứng:

> Trong kỳ tiếp theo, nhóm IAM và chủ sở hữu dữ liệu cập nhật quy trình cấp quyền cho tài khoản dịch vụ, yêu cầu gán owner, mục đích và thời hạn; triển khai báo cáo tài khoản không có owner; xác minh bằng cách rà soát toàn bộ tài khoản thuộc phạm vi đã xác định.

Hành động thứ hai xác định thay đổi, người phụ trách, đầu ra và cách xác minh.

### 9.5. Kiểm tra hiệu lực

Hoàn thành đầu việc không đồng nghĩa nguyên nhân đã được xử lý. Cần xác minh:

- Thay đổi đã triển khai trên đúng phạm vi.
- Kiểm soát hoạt động như thiết kế.
- Có bằng chứng vận hành trong kỳ phù hợp.
- Rủi ro được giảm theo mục tiêu.
- Không phát sinh tác động phụ hoặc khoảng trống mới.
- Hành động không bị vô hiệu hóa bởi cấu hình hoặc quy trình khác.

Với hành động quan trọng, người xác minh nên độc lập với người thực hiện khi phù hợp.

## 10. Cập nhật hồ sơ quản trị rủi ro và kiểm soát

Kết quả review cần quay lại các thành phần quản trị để tránh việc bài học chỉ nằm trong một báo cáo.

### 10.1. Cập nhật risk register

Xem xét:

- Rủi ro hiện hữu có cần cập nhật nguyên nhân, kịch bản hoặc tác động không?
- Có rủi ro mới cần tạo không?
- Khả năng hoặc tác động có thay đổi sau sự cố không?
- Kiểm soát hiện tại có hiệu lực như đánh giá trước không?
- Rủi ro còn lại có vượt khẩu vị hoặc ngưỡng không?
- Có cần thay đổi chủ sở hữu, kế hoạch xử lý hoặc thời hạn không?

Không nên tự động tăng điểm rủi ro chỉ vì đã xảy ra sự cố. Cần xem sự cố cung cấp bằng chứng gì về khả năng, tác động và hiệu lực kiểm soát.

### 10.2. Cập nhật kiểm soát

Một sự cố có thể cho thấy:

- Kiểm soát chưa được thiết kế đúng.
- Phạm vi triển khai chưa đầy đủ.
- Kiểm soát phụ thuộc vào cấu hình thủ công.
- Không có bằng chứng về hoạt động.
- Không có người chịu trách nhiệm.
- Kiểm soát bị vô hiệu hóa bởi thay đổi khác.
- Kiểm soát chỉ phát hiện nhưng không kích hoạt hành động.

Tổ chức cần cập nhật mục tiêu, hoạt động, tần suất, chủ sở hữu và bằng chứng kiểm soát khi cần.

### 10.3. Cập nhật chính sách và quy trình

Chỉ sửa chính sách khi có lý do và xác định được phần cần thay đổi. Quy trình mới cần được phê duyệt, truyền đạt, triển khai và kiểm tra. Nếu chỉ phát hành tài liệu mà không thay đổi công cụ hoặc hành vi vận hành, vấn đề có thể tiếp tục.

### 10.4. Cập nhật kế hoạch và kịch bản

Kết quả có thể dẫn đến cập nhật:

- Incident response plan và playbook.
- Business continuity và disaster recovery.
- Backup, rollback và recovery.
- Kế hoạch truyền thông và thông báo.
- Danh sách liên lạc và cơ chế trực.
- Kế hoạch kiểm thử, diễn tập và đào tạo.
- Yêu cầu đối với nhà cung cấp.

### 10.5. Chuyển bài học sang các hệ thống tương tự

Nếu nguyên nhân liên quan đến một mẫu cấu hình, thư viện hoặc quy trình dùng chung, cần tìm các hệ thống khác có cùng điều kiện. Không nên chỉ sửa hệ thống xảy ra sự cố nếu nguyên nhân có thể tồn tại trên diện rộng.

## 11. Quản lý hành động và theo dõi sau review

Một cuộc review chưa kết thúc khi báo cáo được phát hành. Cần có cơ chế theo dõi hành động và chuyển cấp nếu việc cải tiến chậm hoặc không đạt.

### 11.1. Action register

| Trường | Nội dung |
|---|---|
| Action ID | Mã định danh duy nhất |
| Incident ID | Sự cố liên quan |
| Finding/Lesson | Phát hiện hoặc bài học nguồn |
| Action description | Thay đổi cụ thể |
| Risk addressed | Rủi ro được giảm |
| Owner | Người chịu trách nhiệm |
| Contributors | Nhóm phối hợp |
| Priority | Mức ưu tiên và căn cứ |
| Due date | Hạn hoàn thành |
| Interim control | Biện pháp tạm thời nếu có |
| Evidence | Tài liệu, cấu hình hoặc kết quả kiểm tra |
| Verification owner | Người xác minh |
| Status | Trạng thái thực hiện |
| Residual risk | Rủi ro còn lại |

### 11.2. Trạng thái hành động

Có thể dùng các trạng thái:

- **Open:** đã ghi nhận, chưa bắt đầu.
- **In progress:** đang thực hiện.
- **Blocked:** bị chặn bởi phụ thuộc hoặc quyết định.
- **Implemented:** đã triển khai, chờ xác minh.
- **Verified:** kết quả đã được xác minh.
- **Accepted/deferred:** được xử lý theo quyết định có thẩm quyền, có lý do và thời hạn xem xét.
- **Closed:** hoàn tất theo tiêu chí đóng.

Tên trạng thái có thể điều chỉnh theo hệ thống nội bộ. Cần định nghĩa rõ trạng thái “implemented” khác “verified” để tránh đóng hành động chỉ dựa trên lời xác nhận.

### 11.3. Chuyển cấp khi quá hạn

Hành động quá hạn cần được đánh giá theo mức rủi ro, không chỉ gửi nhắc việc. Cần xác định:

- Vì sao quá hạn?
- Rủi ro hiện tại và thời gian tồn tại.
- Biện pháp tạm thời còn hiệu lực không?
- Có cần thêm nguồn lực hoặc thay đổi phạm vi không?
- Ai có quyền chấp nhận trì hoãn?
- Khi nào phải đánh giá lại?

Không nên tự động gia hạn hành động quan trọng mà không xem xét rủi ro còn lại.

### 11.4. Đánh giá lại hiệu quả

Sau khi hành động được xác minh, theo dõi một khoảng thời gian phù hợp để xem vấn đề có tái diễn hoặc phát sinh tác động phụ không. Ví dụ, sau khi bổ sung cảnh báo, cần kiểm tra cảnh báo có phát hiện đúng tín hiệu và người trực có xử lý được không; sau khi giảm quyền, cần xác minh ứng dụng vẫn hoạt động với quyền tối thiểu.

## 12. Quản lý truyền thông và bên liên quan

Review cần xem xét chất lượng truyền thông trong sự cố và cách chia sẻ bài học sau đó. Một báo cáo nội bộ đầy đủ có thể chứa thông tin không nên cung cấp nguyên văn cho khách hàng hoặc bên ngoài.

### 12.1. Đối tượng và mục đích

- Lãnh đạo cần biết tác động, rủi ro còn lại, quyết định và nguồn lực.
- Nhóm kỹ thuật cần biết nguyên nhân, bằng chứng và hành động cụ thể.
- Chủ sở hữu nghiệp vụ cần biết ảnh hưởng đến dịch vụ và khách hàng.
- Pháp chế/tuân thủ cần biết nghĩa vụ, thời hạn và hồ sơ.
- Khách hàng hoặc đối tác cần thông tin phù hợp với nghĩa vụ và thỏa thuận.
- Nhà cung cấp cần biết phát hiện và hành động thuộc trách nhiệm của họ.

### 12.2. Nguyên tắc chia sẻ

- Chia sẻ đúng đối tượng và mục đích.
- Dùng thông tin đã được xác minh.
- Phân biệt tác động đã xác nhận và đang điều tra.
- Không tiết lộ dữ liệu cá nhân, bí mật hoặc chi tiết nhạy cảm không cần thiết.
- Phối hợp với pháp chế và truyền thông khi có nghĩa vụ hoặc ảnh hưởng bên ngoài.
- Lưu phiên bản, người phê duyệt và thời điểm phát hành.

### 12.3. Báo cáo lãnh đạo

Báo cáo nên tập trung vào:

- Tác động và mức độ rủi ro.
- Nguyên nhân và yếu tố góp phần đã xác minh.
- Điều gì đã hoạt động tốt và chưa tốt.
- Rủi ro còn lại.
- Hành động ưu tiên và nguồn lực cần thiết.
- Quyết định hoặc hỗ trợ cần từ lãnh đạo.
- Trạng thái thực hiện và hiệu quả cải tiến.

Không nên chỉ báo cáo số lượng sự cố hoặc số lượng hành động. Lãnh đạo cần hiểu vấn đề có được xử lý và rủi ro có giảm hay không.

## 13. Đánh giá sau sự cố có liên quan nhà cung cấp

Khi nhà cung cấp hoặc bên phụ tham gia, review cần xác định ranh giới trách nhiệm và cách phối hợp. Không nên kết luận sự cố hoàn toàn thuộc nhà cung cấp chỉ vì thành phần bị ảnh hưởng nằm trên cloud hoặc dịch vụ bên ngoài.

### 13.1. Nội dung cần xem

- Dịch vụ và phạm vi hợp đồng.
- Mô hình shared responsibility.
- Dữ liệu và quyền truy cập mà nhà cung cấp có.
- Thông báo sự cố và thời gian phản hồi.
- Log, bằng chứng và thông tin điều tra được cung cấp.
- Khả năng cô lập, khôi phục và hỗ trợ.
- Vai trò của nhà cung cấp phụ.
- Nghĩa vụ bảo mật, kiểm toán và khắc phục.
- Các giới hạn hoặc ngoại lệ trong báo cáo đảm bảo.

### 13.2. Phân tích trách nhiệm

Một sự cố có thể do lỗi ở lớp nhà cung cấp, cấu hình của khách hàng hoặc tương tác giữa hai bên. Review cần dựa trên tài liệu dịch vụ, hợp đồng, log và bằng chứng kỹ thuật để xác định:

- Phần nào thuộc trách nhiệm nhà cung cấp.
- Phần nào thuộc trách nhiệm tổ chức.
- Kiểm soát nào cần phối hợp.
- Có khoảng trống trong hợp đồng hoặc shared responsibility không.
- Có cần cập nhật thẩm định hoặc điều khoản không.

### 13.3. Hành động với nhà cung cấp

Hành động có thể gồm yêu cầu báo cáo nguyên nhân, kế hoạch khắc phục, bằng chứng xác minh, cập nhật danh sách bên phụ, thay đổi điều khoản hoặc đánh giá lại rủi ro. Với dịch vụ trọng yếu, cần xem xét phương án dự phòng hoặc kế hoạch thoát nếu nhà cung cấp không thể xử lý khoảng trống chấp nhận được.

## 14. Bằng chứng và hồ sơ post-incident review

Hồ sơ cần đủ để tái hiện cách tổ chức đã hiểu, đánh giá và xử lý sự cố, đồng thời cho phép theo dõi cải tiến.

### 14.1. Bộ hồ sơ cơ bản

| Hồ sơ | Nội dung |
|---|---|
| Incident record | Mã sự cố, phân loại, phạm vi và trạng thái |
| Review charter | Mục tiêu, phạm vi, người điều phối và người tham gia |
| Timeline | Mốc thời gian, sự kiện, nguồn và độ tin cậy |
| Impact assessment | Tài sản, dữ liệu, khách hàng, nghiệp vụ và nghĩa vụ |
| Evidence register | Danh sách chứng cứ, nguồn, thời điểm và quyền truy cập |
| Root cause analysis | Nguyên nhân, yếu tố góp phần và giả thuyết |
| Response assessment | Đánh giá phát hiện, quyết định, cô lập và phục hồi |
| Lessons learned | Bài học, điểm tốt và khoảng trống |
| Action register | Hành động, chủ sở hữu, thời hạn và trạng thái |
| Risk update | Rủi ro mới, thay đổi mức rủi ro và xử lý |
| Approval record | Người rà soát, phê duyệt và ngày phát hành |
| Verification record | Bằng chứng xác minh hiệu quả hành động |

### 14.2. Bảo toàn và khả năng truy vết

Với bằng chứng kỹ thuật quan trọng, cần tuân thủ quy trình thu thập và bảo toàn phù hợp. Ghi nguồn, thời điểm, người thu thập, phương pháp và mọi lần chuyển giao khi yêu cầu tính toàn vẹn. Không sửa trực tiếp bản gốc để phục vụ báo cáo; dùng bản làm việc hoặc bản đã được xử lý theo quy trình.

### 14.3. Phân loại và thời hạn lưu

Hồ sơ review có thể chứa thông tin nhạy cảm về hệ thống, lỗ hổng, khách hàng, nhân viên hoặc nhà cung cấp. Cần áp dụng phân loại, quyền truy cập, thời hạn lưu giữ và quy trình hủy phù hợp. Một số hồ sơ có thể phải được lưu lâu hơn do yêu cầu pháp lý, hợp đồng hoặc điều tra.

## 15. Chỉ số đánh giá chất lượng review và cải tiến

Chỉ số cần đo chất lượng học hỏi và hiệu quả giảm rủi ro, không chỉ đo tốc độ hoàn thành báo cáo.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian từ đóng sự cố đến review | Mức kịp thời của hoạt động học hỏi | Cần xác định thời điểm đủ điều kiện bắt đầu |
| Tỷ lệ sự cố thuộc diện bắt buộc được review | Mức bao phủ | Phải định nghĩa tiêu chí bắt buộc |
| Tỷ lệ hành động có owner và due date | Chất lượng kế hoạch cải tiến | Không phản ánh hiệu quả thực tế |
| Tỷ lệ hành động được xác minh đúng hạn | Khả năng hoàn tất và kiểm tra | Phân biệt implemented với verified |
| Số hành động quá hạn theo mức rủi ro | Rủi ro tồn đọng | Cần theo dõi tuổi và biện pháp tạm thời |
| Tỷ lệ tái diễn cùng nguyên nhân | Hiệu quả cải tiến | Cần chuẩn hóa cách phân loại nguyên nhân |
| Thời gian phát hiện ở các sự cố tương tự | Năng lực phát hiện | Xem phạm vi, mức độ và loại sự kiện |
| Tỷ lệ review ghi nhận cả điểm hiệu quả | Mức cân bằng trong học hỏi | Không biến thành chỉ tiêu hình thức |
| Tỷ lệ cập nhật risk register/kiểm soát khi cần | Mức tích hợp với governance | Chỉ tính trường hợp có thay đổi cần thiết |

Không nên đặt mục tiêu “không có sự cố tái diễn” mà không xem xét bối cảnh và mức phơi nhiễm. Chỉ số cần giúp nhận diện xu hướng và quyết định cải tiến, không khuyến khích che giấu sự cố hoặc giảm mức phân loại.

## 16. Ví dụ thực hành: đánh giá sau sự cố lộ dữ liệu do cấu hình

Một tổ chức phát hiện một kho lưu trữ cloud có cấu hình chia sẻ rộng hơn dự kiến. Nhóm an toàn thông tin nhận cảnh báo từ công cụ posture, xác nhận tài nguyên chứa báo cáo khách hàng và phối hợp với nhóm nền tảng để hạn chế truy cập. Sau khi kiểm tra, nhóm khôi phục cấu hình phù hợp và đánh giá phạm vi dữ liệu có thể bị truy cập.

### 16.1. Phạm vi review

Review tập trung vào:

- Tài nguyên lưu trữ và dữ liệu bên trong.
- Cách cấu hình quyền chia sẻ được tạo và thay đổi.
- Cơ chế phát hiện cấu hình công khai.
- Quy trình triển khai IaC và thay đổi thủ công.
- Chủ sở hữu dữ liệu và chủ sở hữu tài nguyên.
- Nghĩa vụ thông báo và yêu cầu hợp đồng có liên quan.

### 16.2. Dòng thời gian minh họa

| Mốc | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Thay đổi cấu hình được triển khai | Lịch sử thay đổi |
| T1 | Công cụ posture ghi nhận cấu hình không phù hợp | Cảnh báo |
| T2 | SOC xác nhận và chuyển cấp | Ticket |
| T3 | Nhóm nền tảng hạn chế quyền chia sẻ | Nhật ký thay đổi |
| T4 | Chủ sở hữu dữ liệu đánh giá phạm vi | Báo cáo kiểm tra |
| T5 | Cấu hình chuẩn được triển khai và xác minh | Kết quả kiểm tra sau thay đổi |

Các mốc chỉ mô tả cấu trúc phân tích, không đại diện thời gian của một sự cố thực tế.

### 16.3. Phân tích nguyên nhân

Thông tin ban đầu cho thấy:

- Template triển khai chưa áp dụng guardrail ngăn chia sẻ công khai.
- Một thay đổi thủ công không được đồng bộ trở lại IaC.
- Cảnh báo đã phát hiện nhưng chưa có cơ chế tự động chuyển đến chủ sở hữu dữ liệu.
- Nhãn owner bị thiếu nên việc xác định người chịu trách nhiệm mất thêm thời gian.

Review cần kiểm tra lịch sử cấu hình, pipeline, policy và quy trình xử lý cảnh báo trước khi xác nhận đây là nguyên nhân. Có thể có thêm yếu tố như quyền quản trị quá rộng hoặc thiếu kiểm thử policy.

### 16.4. Đánh giá tác động

Nhóm kiểm tra loại dữ liệu, phạm vi tài nguyên, thời gian cấu hình tồn tại, log truy cập và các bản sao liên quan. Kết quả được phân loại thành dữ liệu đã xác nhận bị truy cập, dữ liệu có khả năng bị truy cập và dữ liệu chưa thể xác định. Pháp chế hoặc quyền riêng tư đánh giá nghĩa vụ thông báo theo nguồn áp dụng.

### 16.5. Hành động cải tiến

| Hành động | Chủ sở hữu | Bằng chứng xác minh |
|---|---|---|
| Thêm policy ngăn chia sẻ công khai cho loại dữ liệu thuộc phạm vi | Cloud platform | Kết quả kiểm thử policy và báo cáo cấu hình |
| Bắt buộc nhãn owner và data classification | Platform/workload owner | Báo cáo tài nguyên thiếu nhãn |
| Đồng bộ thay đổi thủ công vào IaC | Nhóm vận hành | Lịch sử mã và kết quả triển khai |
| Chuyển cảnh báo đến owner và SOC | Security operations | Kiểm thử cảnh báo end-to-end |
| Rà soát các kho lưu trữ tương tự | Data owner | Báo cáo phạm vi và kết quả khắc phục |
| Cập nhật quy trình ngoại lệ | Cloud governance | Chính sách được phê duyệt và hồ sơ ngoại lệ |

### 16.6. Xác minh sau cải tiến

Tổ chức kiểm tra trên phạm vi tài nguyên đã xác định, thử tạo cấu hình không phù hợp trong môi trường thử nghiệm, xác minh cảnh báo và kiểm tra quy trình chuyển cấp. Chỉ khi guardrail hoạt động, owner được gán và hành động được xác minh, các phát hiện tương ứng mới được đóng.

## 17. Những lỗi thường gặp khi thực hiện post-incident review

| Lỗi | Hệ quả | Cách hạn chế |
|---|---|---|
| Chỉ tập trung tìm người chịu lỗi | Bỏ qua nguyên nhân hệ thống và làm giảm khả năng báo cáo | Dùng cách tiếp cận học hỏi, công bằng và dựa trên bằng chứng |
| Review khi chưa bảo toàn dữ liệu | Mất khả năng tái dựng hoặc kiểm chứng | Phối hợp incident response và forensics |
| Chỉ ghi lại lời kể | Dòng thời gian thiếu chính xác | Đối chiếu log, ticket, quyết định và nguồn độc lập |
| Nhầm giả thuyết với sự kiện | Kết luận sai hoặc quá chắc chắn | Gắn nguồn, độ tin cậy và trạng thái xác minh |
| Dừng ở nguyên nhân trực tiếp | Hành động chỉ xử lý triệu chứng | Phân tích điều kiện nền và điểm thất bại kiểm soát |
| Chỉ xem lỗi kỹ thuật | Bỏ sót vai trò, quy trình, nhà cung cấp và nghĩa vụ | Đánh giá đa chiều |
| Không ghi điều đã làm tốt | Bỏ lỡ kiểm soát cần duy trì hoặc mở rộng | Ghi nhận cả điểm mạnh và điểm yếu |
| Hành động quá chung | Không thể giao việc hoặc xác minh | Mô tả đầu ra, owner, hạn và bằng chứng |
| Đóng hành động khi mới triển khai | Không biết kiểm soát có hiệu lực không | Tách implemented và verified |
| Không cập nhật risk register | Bài học không đi vào quản trị rủi ro | Liên kết review với quy trình risk management |
| Bỏ qua hệ thống tương tự | Nguyên nhân vẫn tồn tại ở nơi khác | Xác định phạm vi ảnh hưởng rộng và rà soát mẫu dùng chung |
| Không theo dõi hành động quá hạn | Rủi ro tiếp tục tồn tại | Chuyển cấp theo mức rủi ro và thời hạn |
| Chia sẻ báo cáo không kiểm soát | Lộ thông tin nhạy cảm | Phân loại, giới hạn truy cập và phê duyệt phát hành |

## 18. Quy trình thực hành post-incident review

Có thể áp dụng quy trình sau:

1. **Xác định điều kiện review:** căn cứ mức độ, tác động, near miss hoặc yêu cầu quản trị.
2. **Chỉ định người điều phối:** xác định mục tiêu, phạm vi, người tham gia và lịch.
3. **Bảo toàn bằng chứng:** thu thập log, ticket, hồ sơ quyết định và tài liệu liên quan.
4. **Tái dựng timeline:** ghi sự kiện, nguồn, thời điểm và độ tin cậy.
5. **Đánh giá tác động:** xác định tài sản, dữ liệu, khách hàng, nghiệp vụ và nghĩa vụ.
6. **Phân tích nguyên nhân:** kiểm tra nguyên nhân trực tiếp, điều kiện nền và điểm thất bại kiểm soát.
7. **Đánh giá phản ứng:** xem phát hiện, phân loại, phối hợp, cô lập, phục hồi và truyền thông.
8. **Ghi nhận bài học:** xác định điều đã hoạt động tốt, khoảng trống và giả thuyết cần xác minh.
9. **Xây dựng hành động:** gán owner, ưu tiên, thời hạn, nguồn lực và tiêu chí xác minh.
10. **Cập nhật governance:** sửa risk register, kiểm soát, chính sách, playbook và hồ sơ nhà cung cấp khi cần.
11. **Phê duyệt và truyền đạt:** phát hành báo cáo theo đúng đối tượng và quyền truy cập.
12. **Theo dõi hiệu quả:** xác minh hành động, chuyển cấp quá hạn và kiểm tra tái diễn.

## 19. Mẫu hồ sơ post-incident review

Mẫu dưới đây giúp chuẩn hóa thông tin và có thể điều chỉnh theo quy trình của tổ chức:

```text
INCIDENT_ID:
INCIDENT_TITLE:
INCIDENT_SEVERITY:
INCIDENT_STATUS:
SERVICE / SYSTEM:
BUSINESS_OWNER:
REVIEW_DATE:
FACILITATOR:
REVIEW_PARTICIPANTS:
REVIEW_SCOPE:
SCOPE_LIMITATIONS:

1. EXECUTIVE SUMMARY
   Tóm tắt sự kiện:
   Tác động đã xác nhận:
   Tác động tiềm tàng/chưa xác định:
   Trạng thái hiện tại:

2. TIMELINE
   Thời điểm:
   Sự kiện:
   Nguồn bằng chứng:
   Nhóm liên quan:
   Độ tin cậy:

3. IMPACT ASSESSMENT
   Tài sản/dữ liệu:
   Bảo mật/toàn vẹn/sẵn sàng:
   Khách hàng/đối tác:
   Nghiệp vụ/tài chính:
   Pháp lý/tuân thủ:
   Nghĩa vụ thông báo:

4. ROOT CAUSE AND CONTRIBUTING FACTORS
   Sự kiện khởi phát:
   Nguyên nhân trực tiếp:
   Nguyên nhân nền:
   Yếu tố góp phần:
   Điểm thất bại kiểm soát:
   Bằng chứng ủng hộ/phản bác:
   Giới hạn và giả thuyết:

5. RESPONSE ASSESSMENT
   Phát hiện:
   Phân loại/chuyển cấp:
   Cô lập/giảm thiểu:
   Phục hồi:
   Phối hợp/nhà cung cấp:
   Truyền thông:
   Điều đã hoạt động tốt:

6. LESSONS LEARNED
   Bài học:
   Rủi ro liên quan:
   Kiểm soát cần thay đổi:

7. ACTION REGISTER
   Action ID:
   Mô tả hành động:
   Chủ sở hữu:
   Ưu tiên:
   Hạn hoàn thành:
   Biện pháp tạm thời:
   Bằng chứng:
   Người xác minh:
   Trạng thái:

8. GOVERNANCE UPDATES
   Risk register:
   Chính sách/quy trình:
   Incident playbook:
   Nhà cung cấp:
   Đào tạo/diễn tập:
   Báo cáo/ngoại lệ:

9. APPROVAL AND FOLLOW-UP
   Người rà soát:
   Người phê duyệt:
   Ngày phát hành:
   Ngày kiểm tra hành động:
   Ngày đánh giá hiệu quả:
```

Mẫu cần được điều chỉnh theo mức độ sự cố và yêu cầu nội bộ. Không đưa bí mật, thông tin xác thực hoặc dữ liệu cá nhân không cần thiết vào báo cáo. Thông tin chưa xác minh phải được ghi rõ.

## 20. Danh sách kiểm tra

Trước review:

- Sự cố đã đủ điều kiện để review chưa?
- Bằng chứng quan trọng đã được bảo toàn chưa?
- Phạm vi, mục tiêu và người điều phối đã rõ chưa?
- Các nhóm liên quan và chủ sở hữu nghiệp vụ đã được mời chưa?
- Quy tắc phân loại và chia sẻ thông tin đã xác định chưa?

Trong review:

- Timeline có nguồn và độ tin cậy không?
- Sự kiện, diễn giải và giả thuyết có được phân biệt không?
- Tác động đã xem xét dữ liệu, dịch vụ, khách hàng và nghĩa vụ chưa?
- Nguyên nhân có bao gồm yếu tố kỹ thuật và tổ chức không?
- Hiệu quả phát hiện, phản ứng và phục hồi đã được đánh giá chưa?
- Điều gì đã hoạt động tốt có được ghi nhận không?
- Các kết luận chưa chắc chắn có được đánh dấu không?

Sau review:

- Hành động có owner, thời hạn và tiêu chí xác minh không?
- Risk register và kiểm soát đã được cập nhật khi cần chưa?
- Các hệ thống tương tự đã được xem xét chưa?
- Báo cáo được phê duyệt và chia sẻ đúng đối tượng chưa?
- Hành động quá hạn có cơ chế chuyển cấp không?
- Hiệu quả cải tiến có được kiểm tra sau triển khai không?

## 21. Tự kiểm tra

### Câu hỏi 1

Một báo cáo ban đầu cho rằng nhân viên thao tác sai làm lộ dữ liệu. Vì sao post-incident review không nên dừng ở kết luận này?

**Gợi ý:** cần xem vì sao thao tác đó có thể gây tác động, quyền có quá rộng không, quy trình có hướng dẫn và phê duyệt không, công cụ có cảnh báo không, người thực hiện có đủ thông tin và năng lực không. Phân tích điều kiện hệ thống giúp chọn hành động ngăn tái diễn.

### Câu hỏi 2

Không tìm thấy log truy cập dữ liệu trong khoảng thời gian sự cố. Có thể kết luận dữ liệu không bị truy cập không?

**Gợi ý:** không. Thiếu log không phải bằng chứng không có truy cập. Cần ghi giới hạn, tìm nguồn độc lập khác và phân loại tác động là chưa xác định nếu chưa đủ căn cứ.

### Câu hỏi 3

Một hành động cải tiến đã được triển khai theo ticket. Có thể đánh dấu verified ngay không?

**Gợi ý:** chưa. Cần kiểm tra thay đổi trên đúng phạm vi, xem kiểm soát có hoạt động, có bằng chứng vận hành và rủi ro có giảm như mục tiêu không. Implemented và verified là hai trạng thái khác nhau.

### Câu hỏi 4

Một sự cố nhỏ đã được ngăn chặn trước khi dữ liệu bị truy cập. Vì sao vẫn có thể cần review?

**Gợi ý:** đây có thể là near miss cho thấy một cấu hình hoặc quy trình có khả năng tạo tác động lớn. Review giúp xử lý điểm yếu trước khi điều kiện tương tự dẫn đến sự cố thực tế.

### Câu hỏi 5

Nhà cung cấp thông báo sự cố ở một dịch vụ cloud nhưng chưa xác định dữ liệu của tổ chức có bị ảnh hưởng. Báo cáo review nên ghi thế nào?

**Gợi ý:** phân biệt thông tin nhà cung cấp đã xác nhận, phạm vi tổ chức đã kiểm tra, tác động có khả năng và phần chưa xác định. Ghi nguồn, thời điểm, giới hạn và người chịu trách nhiệm cập nhật; không suy đoán kết luận.

### Bài tập thực hành

Chọn một tình huống giả định như tài khoản dịch vụ bị lạm dụng, dữ liệu chia sẻ sai quyền, ransomware làm gián đoạn dịch vụ hoặc nhà cung cấp gặp sự cố. Lập hồ sơ post-incident review:

| Nội dung | Yêu cầu |
|---|---|
| Phạm vi | Xác định sự cố, dịch vụ, tài sản và nhóm liên quan |
| Timeline | Tạo ít nhất sáu mốc có nguồn và độ tin cậy |
| Tác động | Đánh giá bảo mật, toàn vẹn, sẵn sàng, khách hàng và nghĩa vụ |
| Nguyên nhân | Phân biệt sự kiện khởi phát, nguyên nhân trực tiếp, yếu tố góp phần và điểm thất bại kiểm soát |
| Phản ứng | Đánh giá phát hiện, phân loại, cô lập, phục hồi và truyền thông |
| Bài học | Ghi điều đã làm tốt và khoảng trống cần cải thiện |
| Hành động | Đề xuất ít nhất năm hành động có owner, hạn và bằng chứng |
| Governance | Xác định hồ sơ rủi ro, kiểm soát hoặc playbook cần cập nhật |
| Xác minh | Nêu cách kiểm tra hành động đã giảm rủi ro |

Sau khi hoàn thành, nhờ một người khác kiểm tra xem mọi kết luận quan trọng có bằng chứng hoặc mức độ tin cậy rõ ràng không; hành động có xử lý nguyên nhân không; và có thể xác định ai chịu trách nhiệm theo dõi đến khi hiệu lực được xác minh hay không.

## Ghi nhớ

Post-incident review giúp tổ chức học từ sự cố và chuyển kinh nghiệm thành cải tiến có thể kiểm chứng. Review cần được tổ chức theo mức độ và tác động, bảo toàn bằng chứng, tái dựng timeline, đánh giá phạm vi ảnh hưởng, phân tích nguyên nhân cùng các yếu tố góp phần và xem xét hiệu quả phát hiện, ứng phó, phục hồi. Cách tiếp cận công bằng tập trung vào điều kiện hệ thống và quyết định trong bối cảnh thực tế, đồng thời ghi nhận những gì đã hoạt động tốt. Mỗi bài học cần trở thành hành động có chủ sở hữu, thời hạn, bằng chứng và người xác minh. Kết quả phải được đưa trở lại risk register, kiểm soát, chính sách, playbook và hoạt động giám sát để giảm nguy cơ tái diễn.
