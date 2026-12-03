# Kiểm tra rủi ro bị bỏ sót

Một tổ chức có thể hoàn thành nhiều cuộc họp nhận diện rủi ro, cập nhật sổ đăng ký và phân loại các rủi ro đã biết nhưng vẫn bỏ qua những kịch bản quan trọng. Chẳng hạn, nhóm dự án chuyển một ứng dụng lên đám mây có thể đánh giá cấu hình máy chủ và bảo vệ dữ liệu nhưng quên xem xét nhà cung cấp định danh, quyền truy cập của nhân sự hỗ trợ, khả năng xuất dữ liệu hoặc phụ thuộc vào một vùng dịch vụ. Những khoảng trống như vậy thường chỉ lộ ra khi có thay đổi, sự cố hoặc một người có góc nhìn khác đặt câu hỏi.

**Kiểm tra rủi ro bị bỏ sót** là hoạt động rà soát có cấu trúc nhằm tìm những rủi ro, nguyên nhân, sự kiện, tài sản, bên liên quan hoặc tác động chưa được nhận diện đầy đủ trong phạm vi đánh giá. Hoạt động này giúp kiểm tra tính bao phủ của quy trình nhận diện, phát hiện các giả định chưa được thử thách và bổ sung kịch bản cần thiết vào hồ sơ rủi ro.

Trong quản trị rủi ro an toàn thông tin, việc kiểm tra không nhằm chứng minh rằng tổ chức đã tìm thấy mọi rủi ro có thể tồn tại. Không có danh sách hay cuộc hội thảo nào bảo đảm tính đầy đủ tuyệt đối. Mục tiêu là sử dụng nhiều nguồn bằng chứng và góc nhìn độc lập để giảm khả năng bỏ sót những rủi ro có ý nghĩa đối với mục tiêu, tài sản, dữ liệu, dịch vụ và nghĩa vụ của tổ chức.

## 1. Rủi ro bị bỏ sót là gì?

Rủi ro bị bỏ sót (overlooked or unidentified risk) là kịch bản có thể ảnh hưởng đến mục tiêu nhưng chưa được nhận diện, ghi nhận hoặc xem xét đủ trong hoạt động quản trị rủi ro. Một rủi ro có thể bị bỏ sót hoàn toàn, hoặc tổ chức đã biết một phần nhưng mô tả chưa đầy đủ, gắn sai chủ sở hữu, đánh giá thiếu tác động hay chưa xem xét mối phụ thuộc liên quan.

Các dạng thiếu sót thường gặp:

- **Bỏ sót tài sản:** hệ thống, dữ liệu, tài khoản dịch vụ, API, thiết bị hoặc quy trình chưa có trong phạm vi.
- **Bỏ sót mối đe dọa:** chưa xem xét tác nhân, nguồn gây lỗi hoặc tình huống mới có thể khởi phát sự kiện.
- **Bỏ sót điểm yếu/điều kiện:** chưa xem xét cấu hình, quy trình, năng lực, quyền truy cập hoặc phụ thuộc làm tăng khả năng xảy ra.
- **Bỏ sót kịch bản:** biết một điểm yếu nhưng chưa liên kết nó với sự kiện và hậu quả cụ thể.
- **Bỏ sót tác động:** chỉ xem xét gián đoạn kỹ thuật mà chưa tính ảnh hưởng đến khách hàng, dữ liệu, tài chính, nghĩa vụ hoặc uy tín.
- **Bỏ sót bên liên quan và phụ thuộc:** không xem xét nhà cung cấp, đối tác, đơn vị nội bộ hoặc dịch vụ dùng chung.
- **Bỏ sót thay đổi:** hồ sơ rủi ro chưa phản ánh thay đổi về công nghệ, quy mô, dữ liệu, thị trường hoặc quy định.
- **Bỏ sót rủi ro tích lũy:** nhiều sự kiện nhỏ hoặc phụ thuộc riêng lẻ tạo thành tác động lớn khi xảy ra đồng thời.

Một rủi ro đã được ghi nhận nhưng không có căn cứ, chủ sở hữu hoặc phạm vi rõ ràng vẫn có thể là một khoảng trống nhận diện. Vì vậy, kiểm tra cần xem cả sự hiện diện của rủi ro lẫn chất lượng mô tả và mối liên hệ của nó.

## 2. Vì sao tổ chức bỏ sót rủi ro?

### Phạm vi và danh mục tài sản không đầy đủ

Nếu tổ chức không biết chính xác mình có những ứng dụng, luồng dữ liệu, tài khoản, môi trường đám mây, nhà cung cấp và quy trình nào, hoạt động nhận diện sẽ dựa trên bức tranh thiếu hụt. Tài sản dùng chung, tài sản thử nghiệm, tài khoản dịch vụ và hệ thống do bên thứ ba vận hành thường dễ bị bỏ qua.

### Góc nhìn bị giới hạn trong một nhóm

Nhóm kỹ thuật có thể tập trung vào lỗ hổng và cấu hình; nhóm nghiệp vụ quan tâm đến khách hàng và tiến độ; pháp chế chú ý nghĩa vụ; nhóm vận hành nhìn thấy điểm nghẽn và quy trình thủ công. Nếu chỉ một nhóm thực hiện nhận diện, các tác động ngoài chuyên môn của nhóm đó có thể không được nêu ra.

### Quá phụ thuộc vào sự cố trong quá khứ

Sự cố lịch sử là nguồn thông tin quan trọng nhưng không bao quát được các kịch bản mới. Một tổ chức chưa từng bị tấn công qua API, chưa gặp gián đoạn nhà cung cấp hoặc chưa mất dữ liệu do lỗi tự động hóa không có nghĩa là những sự kiện đó không thể xảy ra.

### Giả định không được kiểm chứng

Các giả định như “nhà cung cấp chịu trách nhiệm bảo mật”, “bản sao lưu luôn khôi phục được”, “chỉ nhân viên nội bộ có quyền truy cập” hoặc “hệ thống phụ không trọng yếu” có thể khiến người đánh giá bỏ qua kịch bản. Giả định cần được ghi lại và kiểm tra bằng hợp đồng, kiến trúc, cấu hình hoặc kết quả thử nghiệm.

### Dùng taxonomy quá rộng hoặc không nhất quán

Nếu mọi vấn đề đều được ghi dưới nhóm “rủi ro CNTT”, tổ chức khó phát hiện những miền chưa được xem xét. Ngược lại, taxonomy quá chi tiết hoặc khó hiểu khiến người dùng chọn sai nhóm, tạo bản ghi trùng và làm giảm khả năng tổng hợp.

### Áp lực tiến độ và thiên kiến nhận thức

Người tham gia có thể ưu tiên hoàn thành hội thảo, bảo vệ dự án hoặc tránh nêu vấn đề khiến tiến độ bị ảnh hưởng. Thiên kiến xác nhận khiến nhóm chỉ tìm thông tin ủng hộ nhận định ban đầu; tư duy nhóm khiến ý kiến khác biệt ít được nêu ra.

### Thiếu cơ chế cập nhật

Nhận diện chỉ thực hiện một lần khi khởi động dự án hoặc lập sổ rủi ro ban đầu sẽ nhanh chóng lỗi thời. Công nghệ, dữ liệu, nhà cung cấp, mối đe dọa và yêu cầu tuân thủ thay đổi trong suốt vòng đời.

## 3. Phân biệt kiểm tra tính đầy đủ với đánh giá lại mức rủi ro

Kiểm tra rủi ro bị bỏ sót tập trung vào câu hỏi: **Có kịch bản quan trọng nào chưa được đưa vào bức tranh rủi ro không?** Hoạt động này có thể phát hiện một rủi ro mới, bổ sung nguyên nhân hoặc tác động, hay mở rộng phạm vi của một rủi ro hiện có.

Đánh giá rủi ro tập trung vào việc phân tích khả năng xảy ra, tác động và mức độ ưu tiên của một kịch bản đã được xác định. Hai hoạt động có liên hệ nhưng không thay thế nhau.

| Hoạt động | Trọng tâm | Ví dụ đầu ra |
|---|---|---|
| Kiểm tra tính đầy đủ | Tìm tài sản, nguồn rủi ro, kịch bản, tác động hoặc phụ thuộc chưa được xem xét | Kịch bản mới về việc nhà cung cấp định danh gián đoạn chưa có trong sổ rủi ro |
| Hoàn thiện mô tả | Làm rõ nguyên nhân, sự kiện, tác động, phạm vi và chủ sở hữu | Bản ghi hiện có được bổ sung luồng dữ liệu và tác động khách hàng |
| Đánh giá rủi ro | Ước tính khả năng xảy ra và tác động theo tiêu chí | Mức rủi ro vốn có và rủi ro còn lại được xác định |
| Xử lý rủi ro | Chọn tránh, giảm thiểu, chia sẻ hoặc chấp nhận rủi ro | Kế hoạch kiểm soát, người phụ trách và thời hạn |

Một rủi ro mới được phát hiện trong buổi rà soát không nên bị loại chỉ vì chưa đủ dữ liệu để chấm điểm ngay. Có thể ghi nhận ở trạng thái cần phân tích, chỉ định người thu thập thông tin và đặt thời hạn đánh giá.

## 4. Chuẩn bị phạm vi và tiêu chí kiểm tra

Trước khi rà soát, cần xác định phạm vi đủ rõ để biết những gì phải được xem xét và giới hạn nào còn tồn tại.

### Xác định phạm vi

- Mục tiêu kinh doanh, dịch vụ hoặc quyết định cần hỗ trợ.
- Đơn vị, địa điểm, hệ thống, dữ liệu và quy trình thuộc phạm vi.
- Các nhà cung cấp, đối tác, nền tảng và phụ thuộc liên quan.
- Khoảng thời gian và bối cảnh thay đổi được xem xét.
- Nhóm rủi ro và taxonomy đang áp dụng.
- Các nguồn dữ liệu có sẵn và giới hạn của chúng.

### Xác định tiêu chí bao phủ

Tiêu chí giúp nhóm đánh giá biết đã xem xét những miền quan trọng nào. Có thể sử dụng các câu hỏi:

1. Tài sản, dữ liệu và dịch vụ trọng yếu đã được xác định và có chủ sở hữu chưa?
2. Các mối đe dọa, điểm yếu và kịch bản có liên quan đã được xem xét chưa?
3. Tác động đến hoạt động, khách hàng, dữ liệu, tài chính, pháp lý và uy tín đã được cân nhắc chưa?
4. Các bên thứ ba, phụ thuộc chung và chuỗi cung ứng đã được đưa vào chưa?
5. Thay đổi gần đây và công nghệ mới có tạo ra kịch bản mới không?
6. Sự cố, near miss, phát hiện kiểm toán và cảnh báo có được chuyển thành đầu vào nhận diện không?
7. Giả định quan trọng có bằng chứng hỗ trợ và người xác nhận không?
8. Có rủi ro tập trung, tương quan hoặc sự kiện kết hợp nào chưa được xem xét không?

Không nên hiểu tiêu chí bao phủ là danh sách bắt buộc phải có một rủi ro ở mọi nhóm. Một nhóm có thể không phù hợp với phạm vi. Khi đó, cần ghi căn cứ loại trừ để người rà soát hiểu vì sao nhóm đó không áp dụng.

## 5. Các nguồn thông tin để tìm rủi ro bị bỏ sót

Không nguồn nào đủ để bảo đảm tính đầy đủ. Kết hợp nhiều nguồn giúp giảm điểm mù và kiểm tra chéo thông tin.

| Nguồn | Cách sử dụng | Dấu hiệu có thể phát hiện |
|---|---|---|
| Danh mục tài sản và CMDB | Đối chiếu hệ thống, thiết bị, ứng dụng, chủ sở hữu và môi trường | Tài sản không có owner, tài sản chưa phân loại hoặc không có trong phạm vi đánh giá |
| Sơ đồ kiến trúc và luồng dữ liệu | Lần theo thành phần, giao tiếp, API, nơi lưu trữ và luồng truyền | Phụ thuộc, điểm lỗi đơn hoặc nơi dữ liệu đi qua chưa được xem xét |
| Hồ sơ nhà cung cấp | Xem hợp đồng, SLA, dịch vụ phụ thuộc, đánh giá và sự cố | Rủi ro tập trung, quyền truy cập bên ngoài hoặc trách nhiệm chưa rõ |
| Sự cố và near miss | Phân tích sự kiện, nguyên nhân, dấu hiệu cảnh báo và hậu quả suýt xảy ra | Kịch bản chưa có trong sổ rủi ro hoặc tác động bị đánh giá thấp |
| Kiểm toán và đánh giá kiểm soát | Xem phát hiện lặp lại, ngoại lệ, điểm yếu và khuyến nghị | Rủi ro hệ thống, kiểm soát thiếu hiệu lực hoặc trách nhiệm chưa rõ |
| Threat intelligence | Xem xu hướng tấn công, chiến thuật, lỗ hổng và mối đe dọa ngành | Kịch bản mới hoặc điều kiện đe dọa đã thay đổi |
| Quản lý thay đổi và dự án | Xem thay đổi công nghệ, sản phẩm, quy trình, nhà cung cấp và nhân sự | Rủi ro phát sinh từ thay đổi chưa được đánh giá |
| Hồ sơ tuân thủ và hợp đồng | Xem nghĩa vụ mới, điều khoản, cam kết và thời hạn | Tác động pháp lý hoặc nghĩa vụ chưa được đưa vào kịch bản |
| Chỉ số vận hành và giám sát | Xem cảnh báo, lỗi, xu hướng hiệu năng và sai lệch cấu hình | Tín hiệu yếu cho thấy một kịch bản có thể đang hình thành |
| Phản hồi người dùng và khách hàng | Xem khiếu nại, khó khăn, hành vi đi vòng và quy trình thủ công | Rủi ro do thiết kế quy trình hoặc khả năng sử dụng không phù hợp |
| Diễn tập và kiểm thử | Xem kết quả phục hồi, tabletop, kiểm thử xâm nhập và thử tải | Giả định không đúng hoặc năng lực chưa đạt mục tiêu |
| Thay đổi môi trường bên ngoài | Xem thay đổi thị trường, thiên tai, địa chính trị, quy định và hạ tầng | Rủi ro bên ngoài hoặc phụ thuộc mới |

Khi sử dụng nguồn thông tin, cần ghi thời điểm, phạm vi và giới hạn. Ví dụ, một báo cáo kiểm thử chỉ bao phủ môi trường thử nghiệm có thể không phản ánh cấu hình sản xuất.

## 6. Kỹ thuật kiểm tra rủi ro bị bỏ sót

### Rà soát theo taxonomy

Đối chiếu hồ sơ rủi ro với các miền đã thống nhất, chẳng hạn con người, quy trình, công nghệ, dữ liệu, nhà cung cấp, vật lý, tuân thủ, liên tục hoạt động và công nghệ mới. Với mỗi miền, hỏi liệu có tài sản, kịch bản hoặc tác động phù hợp chưa được ghi nhận.

Taxonomy là công cụ gợi mở, không phải bằng chứng rằng rủi ro đã được nhận diện đầy đủ. Một ô trống có thể là không áp dụng, chưa có dữ liệu hoặc đã bỏ sót; cần xác định lý do.

### Phỏng vấn và hội thảo đa chức năng

Thu thập góc nhìn từ nghiệp vụ, công nghệ, vận hành, an toàn thông tin, pháp chế, tuân thủ, nhân sự, quản lý nhà cung cấp và các đơn vị phụ thuộc. Có thể tổ chức phiên riêng cho nhóm có chuyên môn khác nhau rồi tổng hợp, giúp giảm ảnh hưởng của cấp bậc hoặc tư duy nhóm.

Người điều phối nên hỏi về những gì có thể thất bại, thay đổi gần đây, quy trình thủ công, phụ thuộc chưa rõ, ngoại lệ và những tình huống nhân viên thường phải tìm cách đi vòng.

### Phân tích kịch bản (scenario analysis)

Xây dựng một tình huống cụ thể và lần theo chuỗi nguyên nhân, sự kiện, lan truyền và hậu quả. Kịch bản có thể bắt đầu từ một tài khoản bị chiếm đoạt, một nhà cung cấp ngừng dịch vụ, một bản phát hành lỗi hoặc một vùng đám mây mất khả dụng.

Phân tích kịch bản giúp tìm tác động thứ cấp và các phụ thuộc mà danh sách điểm yếu đơn lẻ có thể không thể hiện.

### Lần theo tài sản và phụ thuộc (dependency walkthrough)

Chọn một dịch vụ trọng yếu và lần theo toàn bộ thành phần cần để dịch vụ hoạt động: danh tính, mạng, DNS, chứng thư, khóa mã hóa, API, dữ liệu, nhà cung cấp, nhân sự và quy trình thủ công. Với từng thành phần, hỏi điều gì xảy ra nếu thành phần đó không sẵn sàng, bị xâm phạm hoặc cung cấp dữ liệu sai.

### Xem xét sự cố và near miss

Phân tích sự cố đã xảy ra và những trường hợp suýt gây thiệt hại. Near miss thường tiết lộ điểm yếu trước khi hậu quả nghiêm trọng xuất hiện. Cần xem cả sự cố không gây tổn thất vì được phát hiện hoặc ngăn chặn kịp thời.

### Thử thách giả định (assumption challenge)

Liệt kê các giả định quan trọng rồi yêu cầu bằng chứng xác nhận. Ví dụ: “nhà cung cấp sẽ thông báo sự cố trong thời hạn phù hợp”, “bản sao lưu độc lập với môi trường sản xuất”, “quyền truy cập của nhân sự nghỉ việc được thu hồi ngay”. Nếu không có bằng chứng, ghi nhận giả định là chưa xác minh và xem xét kịch bản nếu giả định sai.

### Góc nhìn đối kháng và tư duy ngược

Đặt câu hỏi: “Nếu muốn làm gián đoạn dịch vụ hoặc lấy dữ liệu, một tác nhân sẽ tìm đường nào?”, “Điều gì có thể khiến kiểm soát hiện tại thất bại?” hoặc “Một sự kiện nhỏ nào có thể tạo hiệu ứng dây chuyền?”. Hoạt động này có thể sử dụng threat modeling, attack tree hoặc tabletop trong phạm vi được ủy quyền.

### Rà soát độc lập

Mời người không trực tiếp sở hữu quy trình hoặc chuyên gia khác lĩnh vực xem xét hồ sơ. Góc nhìn độc lập có thể phát hiện thiên kiến xác nhận, giả định không được nêu hoặc phụ thuộc bị xem là hiển nhiên bởi nhóm vận hành.

## 7. Kiểm tra theo các chiều dễ bị bỏ sót

Một checklist theo chiều giúp nhóm không chỉ tập trung vào công nghệ hoặc mối đe dọa phổ biến.

| Chiều rà soát | Câu hỏi gợi ý |
|---|---|
| Tài sản và dữ liệu | Có tài sản không chính thức, môi trường thử nghiệm, dữ liệu sao chép, bản xuất hoặc bản lưu nào chưa được đưa vào danh mục không? |
| Danh tính và quyền | Có tài khoản dịch vụ, tài khoản khẩn cấp, tài khoản nhà thầu, khóa API hoặc quyền tồn tại sau khi đổi vai trò không? |
| Kiến trúc và tích hợp | Có điểm lỗi đơn, API cũ, luồng dữ liệu ẩn, kết nối tạm thời hoặc phụ thuộc DNS/chứng thư/định danh không? |
| Cấu hình và thay đổi | Có thay đổi khẩn cấp, cấu hình thủ công, ngoại lệ lâu ngày hoặc sai lệch giữa môi trường không? |
| Con người | Có phụ thuộc vào một cá nhân, thiếu kỹ năng, sai sót do giao diện hoặc xung đột nhiệm vụ không? |
| Quy trình | Có bước thủ công, phê duyệt không rõ, kiểm tra bị bỏ qua hoặc quy trình thay thế chưa được thử nghiệm không? |
| Nhà cung cấp | Có nhà cung cấp phụ, dịch vụ dùng chung, nhà thầu phụ hoặc rủi ro tập trung chưa được đánh giá không? |
| Vật lý và môi trường | Có rủi ro mất điện, cháy, nước, kiểm soát ra vào, thiết bị thất lạc hoặc kết nối viễn thông không? |
| Khả dụng và phục hồi | Bản sao lưu có độc lập, có thể khôi phục và được kiểm thử không? RTO/RPO có khả thi không? |
| Bí mật và toàn vẹn | Có nguy cơ lộ dữ liệu, sửa dữ liệu, sai lệch giao dịch, mất khóa hoặc nguồn dữ liệu không đáng tin không? |
| Tuân thủ và hợp đồng | Có nghĩa vụ thông báo, lưu trữ, vị trí dữ liệu, quyền kiểm tra hoặc điều khoản chấm dứt chưa được phản ánh không? |
| Công nghệ mới | Có sử dụng AI, tự động hóa, mã nguồn mở, dịch vụ mới hoặc công nghệ chưa có quy trình quản trị không? |
| Tập trung và tương quan | Nhiều dịch vụ có cùng phụ thuộc một nhà cung cấp, vùng địa lý, danh tính hoặc nền tảng không? |
| Tác động thứ cấp | Sự cố có thể lan sang khách hàng, đối tác, hệ sinh thái hoặc gây mất niềm tin và nghĩa vụ phát sinh không? |

## 8. Kiểm tra tính đầy đủ của kịch bản rủi ro

Sau khi tìm thấy một rủi ro tiềm ẩn, cần kiểm tra cách mô tả để tránh bỏ sót phần quan trọng của kịch bản. Một mô tả hữu ích thường có cấu trúc:

**Do [nguyên nhân/điều kiện], [sự kiện] có thể xảy ra đối với [tài sản/dịch vụ], dẫn đến [tác động đến mục tiêu].**

Có thể dùng các câu hỏi sau:

- Tài sản, dịch vụ và mục tiêu bị ảnh hưởng đã rõ chưa?
- Nguyên nhân và điều kiện làm sự kiện có thể xảy ra đã được nêu chưa?
- Sự kiện được mô tả cụ thể hay chỉ là một nhãn như “mất an toàn thông tin”?
- Tác động trực tiếp và tác động dây chuyền đã được xem xét chưa?
- Phạm vi, thời gian và bên liên quan đã rõ chưa?
- Các giả định và giới hạn dữ liệu có được ghi nhận không?
- Rủi ro có trùng với bản ghi khác hay là một kịch bản độc lập?
- Chủ sở hữu có đủ hiểu biết và thẩm quyền để quản lý rủi ro không?

Ví dụ, “rủi ro nhà cung cấp” chưa đủ cụ thể. Có thể viết: “Do dịch vụ định danh của nhà cung cấp là điểm phụ thuộc duy nhất và chưa có phương án thay thế đã kiểm thử, sự cố tại nhà cung cấp có thể khiến nhân viên và khách hàng không đăng nhập được, làm gián đoạn các dịch vụ trực tuyến và ảnh hưởng cam kết cung cấp dịch vụ”.

## 9. Quy trình kiểm tra rủi ro bị bỏ sót

Một quy trình có thể triển khai theo tám bước:

### Bước 1: Xác định mục tiêu và phạm vi rà soát

Làm rõ lý do rà soát, quyết định cần hỗ trợ, dịch vụ và tài sản thuộc phạm vi, thời điểm dữ liệu và người chịu trách nhiệm. Xác định có cần rà soát toàn tổ chức hay chỉ một thay đổi, dịch vụ hoặc miền rủi ro.

### Bước 2: Thu thập bức tranh hiện tại

Tập hợp hồ sơ rủi ro, danh mục tài sản, sơ đồ kiến trúc, luồng dữ liệu, danh mục nhà cung cấp, thay đổi, sự cố, kiểm toán và chỉ số vận hành. Ghi nhận nguồn nào thiếu, cũ hoặc không bao phủ đầy đủ.

### Bước 3: Đối chiếu taxonomy và checklist

Rà soát từng miền rủi ro và chiều ảnh hưởng. Với mỗi mục, xác định đã được xem xét, không áp dụng, chưa có dữ liệu hay cần điều tra thêm. Không để ô trống mà không có giải thích.

### Bước 4: Thực hiện các kỹ thuật khám phá

Kết hợp phỏng vấn, hội thảo, phân tích kịch bản, walkthrough phụ thuộc, xem xét sự cố, thử thách giả định và góc nhìn độc lập. Chọn kỹ thuật theo phạm vi và mức độ trọng yếu.

### Bước 5: Ghi nhận khoảng trống và kịch bản mới

Mô tả tài sản, nguyên nhân, sự kiện, tác động, nguồn phát hiện và giả định. Liên kết với rủi ro hiện có nếu là phần mở rộng; tạo bản ghi mới khi kịch bản độc lập.

### Bước 6: Xác minh và loại bỏ trùng lặp

Trao đổi với chủ sở hữu tài sản và chuyên gia để xác nhận tính hợp lý. Kiểm tra xem rủi ro đã tồn tại dưới tên khác chưa. Nếu trùng, bổ sung thông tin hoặc liên kết bản ghi; không xóa mất dấu vết nguồn.

### Bước 7: Chuyển sang đánh giá và giao trách nhiệm

Giao chủ sở hữu, xác định thông tin cần bổ sung và đánh giá khả năng xảy ra, tác động theo phương pháp của tổ chức. Rủi ro chưa đủ dữ liệu vẫn cần trạng thái theo dõi và thời hạn làm rõ.

### Bước 8: Báo cáo kết quả và cập nhật theo dõi

Tóm tắt phạm vi đã rà soát, nguồn đã dùng, miền chưa bao phủ, rủi ro mới, thay đổi trong hồ sơ và hành động tiếp theo. Chỉ rõ các giới hạn để người ra quyết định hiểu mức độ tin cậy của kết quả.

```mermaid
flowchart TD
    A[Chọn phạm vi và mục tiêu] --> B[Thu thập hồ sơ và bằng chứng]
    B --> C[Đối chiếu taxonomy và checklist]
    C --> D[Phỏng vấn, kịch bản, walkthrough và challenge giả định]
    D --> E[Ghi nhận khoảng trống và rủi ro mới]
    E --> F[Xác minh, liên kết hoặc loại trùng]
    F --> G[Đánh giá và giao chủ sở hữu]
    G --> H[Báo cáo giới hạn và kế hoạch theo dõi]
```

## 10. Ví dụ: rà soát rủi ro bị bỏ sót khi chuyển hệ thống lên đám mây

Một tổ chức chuyển ứng dụng quản lý khách hàng từ trung tâm dữ liệu nội bộ lên nền tảng đám mây. Nhóm dự án đã ghi nhận rủi ro cấu hình lưu trữ, lộ dữ liệu, lỗ hổng ứng dụng và gián đoạn khi chuyển đổi. Trước khi đưa hệ thống vào vận hành, chức năng GRC tổ chức rà soát tính đầy đủ.

### Những điểm được phát hiện

| Góc rà soát | Phát hiện ban đầu | Kịch bản có thể đã bị bỏ sót |
|---|---|---|
| Danh tính | Ứng dụng dùng dịch vụ định danh bên ngoài | Sự cố hoặc cấu hình sai tại nhà cung cấp định danh có thể làm người dùng không đăng nhập được hoặc cấp quyền sai |
| Tài khoản dịch vụ | Một số khóa API được tạo cho tích hợp cũ | Khóa không được luân chuyển hoặc thu hồi có thể bị lạm dụng để truy cập dữ liệu |
| Nhật ký | Nhật ký ứng dụng được lưu nhưng chưa xác nhận phạm vi và thời gian lưu | Thiếu log cần thiết có thể cản trở điều tra và đáp ứng nghĩa vụ |
| Nhà cung cấp phụ | Dịch vụ giám sát sử dụng nhà thầu phụ | Sự cố tại nhà thầu phụ có thể ảnh hưởng dữ liệu hoặc khả năng giám sát |
| Phục hồi | Có bản sao lưu nhưng chưa thử xuất dữ liệu độc lập khỏi nền tảng | Tổ chức có thể không khôi phục hoặc di chuyển được dữ liệu khi nhà cung cấp gián đoạn kéo dài |
| Tập trung | Ứng dụng và bản sao lưu cùng phụ thuộc một vùng dịch vụ | Sự cố diện rộng tại vùng có thể đồng thời làm mất dịch vụ và khả năng phục hồi |
| Vận hành | Một số thao tác hỗ trợ cần nhà cung cấp thực hiện | Quyền truy cập hỗ trợ có thể quá rộng hoặc không được giám sát đầy đủ |

### Cách xử lý kết quả rà soát

Nhóm không mặc nhiên tạo bảy bản ghi rủi ro độc lập. Họ kiểm tra từng kịch bản với hồ sơ hiện tại, bổ sung nguyên nhân hoặc phụ thuộc vào bản ghi phù hợp, và tạo bản ghi mới nếu kịch bản có sự kiện hoặc tác động riêng. Mỗi mục được gắn với dịch vụ, chủ sở hữu, nguồn bằng chứng và hành động cần làm rõ.

Ví dụ, rủi ro phụ thuộc vùng đám mây có thể được mô tả:

> Do ứng dụng và bản sao lưu cùng phụ thuộc vào một vùng dịch vụ, sự cố diện rộng tại vùng đó có thể đồng thời làm dịch vụ không khả dụng và cản trở khôi phục, dẫn đến gián đoạn kéo dài và không đáp ứng mục tiêu phục hồi.

Nhóm tiếp tục kiểm tra phương án xuất dữ liệu, khả năng khôi phục độc lập, điều khoản nhà cung cấp và kết quả diễn tập. Các rủi ro được đánh giá theo phương pháp của tổ chức và giao owner xử lý. Báo cáo cuối nêu rõ những điểm đã xác minh, điểm còn giả định và các khoảng trống chưa thể kết luận.

## 11. Xử lý kết quả: mới, trùng, chưa rõ hoặc không áp dụng

Không phải mọi phát hiện trong quá trình rà soát đều trở thành một rủi ro mới. Cần có quy tắc xử lý nhất quán:

| Kết quả rà soát | Cách xử lý | Hồ sơ cần giữ |
|---|---|---|
| Rủi ro mới | Tạo bản ghi, mô tả kịch bản, giao chủ sở hữu và đánh giá | Nguồn phát hiện, căn cứ, ngày ghi nhận và trạng thái |
| Rủi ro đã có nhưng thiếu chi tiết | Bổ sung nguyên nhân, tác động, tài sản, phụ thuộc hoặc giả định | Lịch sử cập nhật và lý do bổ sung |
| Trùng với rủi ro hiện có | Liên kết hoặc hợp nhất theo quy tắc quản lý hồ sơ, giữ tham chiếu nguồn | Bản ghi chính, liên kết và quyết định hợp nhất |
| Chưa đủ dữ liệu | Ghi nhận như vấn đề cần xác minh, chỉ định người thu thập dữ liệu và hạn xem xét | Dữ liệu còn thiếu, người phụ trách và thời hạn |
| Không áp dụng | Ghi lý do loại trừ dựa trên phạm vi hoặc bằng chứng | Căn cứ và người xác nhận |
| Không phải rủi ro | Chuyển thành issue, control gap, hành động hoặc thông tin vận hành phù hợp | Phân loại và liên kết đến hồ sơ liên quan |

Việc loại trùng không nên xóa lịch sử hoặc nguồn gốc phát hiện. Một kịch bản có thể được nhìn từ nhiều miền; giữ liên kết giúp báo cáo tổng hợp mà không đếm nhiều lần.

## 12. Đo lường chất lượng kiểm tra tính đầy đủ

Không có chỉ số đơn lẻ chứng minh rằng không còn rủi ro bị bỏ sót. Có thể kết hợp các chỉ số về phạm vi, chất lượng, cập nhật và kết quả:

| Khía cạnh | Chỉ số hoặc bằng chứng | Cách diễn giải |
|---|---|---|
| Bao phủ tài sản | Tỷ lệ tài sản trọng yếu có owner, phân loại và đánh giá rủi ro | Cho biết nền tảng nhận diện có bao phủ tài sản quan trọng không |
| Bao phủ taxonomy | Tỷ lệ miền áp dụng đã được xem xét và có kết luận | Ô trống cần giải thích; không phải mọi miền đều phải có rủi ro |
| Cập nhật | Thời gian từ thay đổi trọng yếu đến khi đánh giá rủi ro được cập nhật | Đo khả năng nhận diện rủi ro phát sinh từ thay đổi |
| Chuyển hóa phát hiện | Số phát hiện mới được xác minh và đưa vào hồ sơ hoặc hành động | Cho thấy rà soát có phát hiện khoảng trống hữu ích không |
| Chất lượng hồ sơ | Tỷ lệ bản ghi có kịch bản, tài sản, owner, căn cứ và tác động rõ | Đo mức độ đầy đủ của mô tả |
| Lặp lại | Số rủi ro hoặc phát hiện lặp lại do nguyên nhân chưa được xử lý | Có thể cho thấy biện pháp trước đó chưa giải quyết gốc rễ |
| Sự cố ngoài hồ sơ | Sự cố hoặc near miss không có rủi ro tương ứng trong sổ trước sự kiện | Tín hiệu để xem xét lại chất lượng nhận diện, nhưng cần phân tích bối cảnh |
| Phụ thuộc | Tỷ lệ dịch vụ trọng yếu có sơ đồ phụ thuộc và nhà cung cấp được xác nhận | Cho biết mức độ hiểu về rủi ro tập trung và lan truyền |

Không nên dùng số lượng rủi ro mới làm thước đo duy nhất. Số lượng tăng có thể phản ánh việc nhận diện tốt hơn, phạm vi mở rộng hoặc cách ghi nhận bị phân mảnh. Số lượng giảm cũng có thể do chất lượng tốt lên hoặc do tổ chức ít tìm kiếm hơn. Cần đọc chỉ số cùng phạm vi, bằng chứng và xu hướng sự cố.

## 13. Bằng chứng và hồ sơ cần lưu

Một hồ sơ kiểm tra tính đầy đủ nên cho phép người khác hiểu tổ chức đã rà soát phạm vi nào, dùng nguồn nào, tìm thấy điều gì và còn giới hạn nào.

Các bằng chứng có thể gồm:

- Mục tiêu, phạm vi, tiêu chí và ngày thực hiện rà soát.
- Danh sách người tham gia, vai trò và chuyên môn được đại diện.
- Taxonomy, checklist và ma trận bao phủ đã sử dụng.
- Danh mục tài sản, sơ đồ kiến trúc, luồng dữ liệu và phụ thuộc được đối chiếu.
- Danh sách nguồn thông tin, thời điểm cập nhật và giới hạn dữ liệu.
- Biên bản phỏng vấn, hội thảo, câu hỏi thách thức và ý kiến khác biệt.
- Kịch bản mới, bản ghi được bổ sung, mục trùng và lý do loại trừ.
- Quyết định xác minh, chủ sở hữu và kế hoạch đánh giá tiếp theo.
- Báo cáo khoảng trống, hành động khắc phục và ngày hoàn thành dự kiến.
- Lịch sử cập nhật hồ sơ rủi ro và người phê duyệt khi cần.

Thông tin về lỗ hổng, kiến trúc, dữ liệu khách hàng và nhà cung cấp có thể nhạy cảm. Hồ sơ cần được phân loại, cấp quyền theo nhu cầu công việc, bảo vệ tính toàn vẹn và lưu theo yêu cầu của tổ chức.

## 14. Vai trò và trách nhiệm

Kiểm tra rủi ro bị bỏ sót là hoạt động liên chức năng. Người điều phối có thể thuộc GRC hoặc risk, nhưng mỗi đơn vị vẫn phải chịu trách nhiệm cung cấp thông tin và xác nhận rủi ro trong phạm vi của mình.

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Chủ sở hữu rủi ro | Xác nhận kịch bản, đánh giá tác động và chịu trách nhiệm theo dõi rủi ro trong phạm vi được giao |
| Chủ sở hữu tài sản/dịch vụ | Cung cấp danh mục, giá trị, phạm vi, luồng dữ liệu và phụ thuộc |
| Công nghệ và vận hành | Cung cấp kiến trúc, cấu hình, thay đổi, sự cố và thông tin kỹ thuật |
| An toàn thông tin | Đưa góc nhìn mối đe dọa, điểm yếu, kịch bản tấn công và kiểm soát |
| Risk/GRC | Điều phối phương pháp, taxonomy, rà soát chéo, kiểm tra tính nhất quán và tổng hợp khoảng trống |
| Compliance/pháp chế | Xác định nghĩa vụ, hợp đồng và tác động tuân thủ có thể bị bỏ sót |
| Quản lý nhà cung cấp | Cung cấp thông tin về nhà cung cấp, nhà thầu phụ, phụ thuộc và cam kết |
| Quản lý nghiệp vụ | Mô tả quy trình, khách hàng, tác động và cách vận hành thực tế |
| Ban điều hành | Bảo đảm nguồn lực, giải quyết vấn đề liên đơn vị và xem xét rủi ro trọng yếu |
| Kiểm toán nội bộ | Đánh giá độc lập tính phù hợp và hiệu lực của quy trình nhận diện theo phạm vi kiểm toán |

Chức năng risk/GRC có thể thách thức và hướng dẫn, nhưng không mặc nhiên sở hữu mọi rủi ro. Kiểm toán nội bộ cung cấp bảo đảm độc lập, không nên điều hành hoạt động nhận diện mà sau đó chính mình phải kiểm toán.

## 15. Những sai lệch thường gặp

- **Dùng checklist như bằng chứng hoàn chỉnh:** đánh dấu đủ ô nhưng không kiểm tra chất lượng thông tin hoặc phạm vi thực tế.
- **Chỉ hỏi chuyên gia công nghệ:** bỏ qua tác động nghiệp vụ, khách hàng, hợp đồng, nhân sự và pháp lý.
- **Chỉ dựa vào sự cố quá khứ:** không xem xét kịch bản mới, thay đổi hoặc near miss.
- **Không kiểm tra giả định:** chấp nhận nhận định về nhà cung cấp, sao lưu hoặc quyền truy cập mà không có bằng chứng.
- **Không lần theo phụ thuộc:** đánh giá từng hệ thống riêng lẻ nhưng bỏ qua nền tảng hoặc nhà cung cấp dùng chung.
- **Đồng nhất khoảng trống kiểm soát với rủi ro:** ghi “thiếu MFA” mà không mô tả sự kiện và tác động.
- **Ghi trùng thay vì liên kết:** làm số lượng rủi ro tăng giả tạo và khó tổng hợp.
- **Loại bỏ phát hiện vì chưa chấm điểm được:** mất dấu những vấn đề cần điều tra thêm.
- **Không ghi lý do không áp dụng:** người đọc không biết nhóm rủi ro đã được xem xét hay bị quên.
- **Chỉ rà soát theo lịch:** bỏ lỡ thay đổi lớn hoặc tín hiệu mới giữa hai kỳ.
- **Đóng rà soát mà không nêu giới hạn:** tạo cảm giác đã bao phủ toàn bộ dù dữ liệu còn thiếu.

## 16. Liên hệ với các khung và phương pháp

Các khung tham chiếu có thể hỗ trợ kiểm tra tính đầy đủ của hoạt động nhận diện:

- **ISO/IEC 27001** yêu cầu tổ chức xác định bối cảnh, phạm vi hệ thống quản lý, đánh giá và xử lý rủi ro an toàn thông tin. Việc kiểm tra rủi ro bị bỏ sót giúp tổ chức xem xét liệu tài sản, vấn đề nội bộ/bên ngoài và các bên liên quan đã được phản ánh đầy đủ trong phạm vi hay chưa.
- **ISO/IEC 27005** cung cấp hướng dẫn quản lý rủi ro an toàn thông tin, trong đó việc xác định bối cảnh, tài sản, mối đe dọa, điểm yếu và kịch bản hỗ trợ quá trình nhận diện có cấu trúc.
- **NIST SP 800-30** hướng dẫn đánh giá rủi ro dựa trên mối đe dọa, điểm yếu, khả năng xảy ra và tác động; các nguồn thông tin và giả định cần được xem xét để tránh bỏ sót kịch bản.
- **NIST Cybersecurity Framework 2.0** hỗ trợ quản trị và nhận diện rủi ro an ninh mạng theo bối cảnh, tài sản, phụ thuộc và hồ sơ rủi ro của tổ chức.
- **FAIR** có thể hỗ trợ phân tích rủi ro thông tin theo các yếu tố tần suất và độ lớn tổn thất sau khi kịch bản đã được nhận diện; phương pháp định lượng không thay thế việc tìm kiếm kịch bản bị bỏ sót.

Các khung này không bảo đảm phát hiện mọi rủi ro. Tổ chức cần điều chỉnh kỹ thuật rà soát theo quy mô, ngành nghề, kiến trúc, dữ liệu, mức độ phụ thuộc và tốc độ thay đổi của mình.

## Kết luận

Kiểm tra rủi ro bị bỏ sót giúp tổ chức đánh giá tính đầy đủ của hoạt động nhận diện bằng cách đối chiếu taxonomy, tài sản, phụ thuộc, thay đổi, nguồn thông tin và góc nhìn của các bên liên quan. Việc kết hợp checklist, phỏng vấn, phân tích kịch bản, walkthrough phụ thuộc, xem xét sự cố và thử thách giả định giúp phát hiện những khoảng trống mà một nguồn dữ liệu hoặc một nhóm chuyên môn có thể không nhìn thấy.

Kết quả rà soát cần được xác minh, liên kết hoặc loại trùng đúng cách, giao chủ sở hữu và chuyển sang đánh giá khi có đủ thông tin. Báo cáo cần nêu cả những gì đã phát hiện lẫn phạm vi chưa thể xác minh. Nhờ đó, tổ chức cải thiện chất lượng hồ sơ rủi ro và giảm khả năng những kịch bản quan trọng bị bỏ qua trong quyết định quản trị an toàn thông tin.
