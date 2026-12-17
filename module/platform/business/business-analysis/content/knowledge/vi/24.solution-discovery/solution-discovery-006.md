# Khảo sát thị trường, nhà cung cấp và kinh nghiệm triển khai tương tự

## 1. Mục tiêu của việc khảo sát trong khám phá giải pháp

Một doanh nghiệp muốn giảm thời gian chờ duyệt chi phí. Khi xem trình diễn sản phẩm, nhóm dễ bị thu hút bởi màn hình đẹp, nhiều chức năng hoặc lời hứa triển khai nhanh. Nhưng những thông tin đó chưa trả lời được các câu hỏi quan trọng: giải pháp có xử lý đúng quy tắc của doanh nghiệp không, có vận hành được với dữ liệu hiện có không, ai chịu trách nhiệm khi có sự cố, và chi phí nào phát sinh sau khi ký hợp đồng?

Trong Business Analysis, khảo sát thị trường giúp mở rộng tập phương án có thể đáp ứng nhu cầu. Khảo sát nhà cung cấp giúp xác minh năng lực cung cấp một phương án trong điều kiện cụ thể. Tìm hiểu kinh nghiệm triển khai tương tự giúp nhận ra điều kiện thành công, trở ngại và những việc tổ chức phải tự chuẩn bị.

BA kết nối ba dòng thông tin này với vấn đề nghiệp vụ, quy trình, quy tắc quyết định, yêu cầu dữ liệu và tiêu chí nghiệm thu. Đầu ra có ích là một hồ sơ quyết định có thể kiểm tra lại, thay vì một danh sách sản phẩm được yêu thích.

Sau bài học, người học có thể:

- Lập câu hỏi và phạm vi khảo sát xuất phát từ kết quả nghiệp vụ cần đạt.
- Thu thập, phân loại và theo dõi bằng chứng về thị trường, nhà cung cấp và dự án tham chiếu.
- Tổ chức cùng một kịch bản kiểm chứng cho các ứng viên.
- Loại hồ sơ chưa chứng minh đủ điều kiện bắt buộc trước khi tính điểm ưu tiên.
- So sánh chi phí trên cùng phạm vi và giải thích giới hạn của điểm số.
- Chuyển phát hiện khảo sát thành yêu cầu, rủi ro, giả thuyết cần thử và kiến nghị có điều kiện.

**Phạm vi tình huống:** bài dùng bài toán duyệt phiếu chi phí và ba hồ sơ nhà cung cấp giả lập. Đây là tình huống lựa chọn nhà cung cấp độc lập với bài Fit-Gap so sánh hai phương án CRM. Không dùng kết quả, giá hoặc điểm của ca CRM để bổ sung cho ba hồ sơ này. Các hồ sơ, giá, lịch triển khai, phép thử và dự án tham chiếu bên dưới đều là dữ liệu học tập, không phải thông tin về thị trường hoặc doanh nghiệp có thật.

## 2. Ba dòng khảo sát trả lời ba loại câu hỏi

| Dòng khảo sát | Câu hỏi chính | Ví dụ thông tin cần có | Giới hạn cần nhận biết |
|---|---|---|---|
| Thị trường giải pháp | Có những cách nào để đáp ứng nhu cầu? | Nhóm giải pháp, mô hình cung cấp, khả năng cấu hình, cách tính phí | Danh mục chức năng chưa chứng minh giải pháp phù hợp với bối cảnh cụ thể |
| Nhà cung cấp | Đơn vị này có thể thực hiện cam kết nào, với điều kiện nào? | Bằng chứng thử nghiệm, phạm vi công việc, đội triển khai, hỗ trợ, chi phí | Một bài trình diễn được chuẩn bị sẵn có thể che khuất ngoại lệ và công việc ngoài phạm vi |
| Kinh nghiệm tương tự | Điều gì đã xảy ra trong bối cảnh gần với tổ chức của ta? | Quy mô, dữ liệu, quy trình cũ, cách chuyển đổi, kết quả đo, bài học | Kết quả ở nơi khác không tự động trở thành dự báo cho nơi đang khảo sát |

Ví dụ, một nhóm giải pháp có chức năng luồng duyệt là thông tin thị trường. Nhà cung cấp chạy được tình huống thiếu chứng từ và không tạo cấp duyệt là bằng chứng về một năng lực cụ thể. Đơn vị từng sử dụng giải pháp kể rằng họ phải chuẩn hóa danh mục phòng ban trước khi vận hành là một bài học triển khai.

Ba thông tin đó có liên quan nhưng không thay thế nhau. Không thể lấy số lượng khách hàng của nhà cung cấp để chứng minh rằng quy tắc duyệt đã được thực hiện đúng. Cũng không thể lấy một dự án tham chiếu thuận lợi để bỏ qua thử nghiệm trên dữ liệu của mình.

## 3. Xuất phát từ quyết định cần đưa ra

Trước khi gửi câu hỏi cho thị trường, BA cần xác định quyết định nào đang chờ bằng chứng. Ví dụ: có nên tiếp tục cải tiến công cụ hiện có, cấu hình một nền tảng luồng công việc, hay mua một ứng dụng chuyên dụng?

Một bản định hướng khảo sát ngắn nên trả lời được các nội dung sau:

| Nội dung | Ví dụ trong tình huống học tập |
|---|---|
| Vấn đề cần giải quyết | Chờ duyệt lâu, có phiếu phân sai cấp và thiếu dữ liệu để giải thích nguyên nhân |
| Kết quả mong muốn | Duyệt đúng quy tắc, quan sát được hàng chờ và trách nhiệm xử lý |
| Phạm vi | Nhận phiếu, kiểm tra đầu vào, yêu cầu bổ sung, chọn cấp, chuyển hàng chờ và ghi nhận xử lý |
| Ngoài phạm vi khảo sát | Thay đổi chính sách chi tiêu hoặc tự động thực hiện thanh toán |
| Các bên tham gia | Người gửi, kế toán kiểm tra, người duyệt, chủ quy trình, vận hành hệ thống và đầu mối mua sắm |
| Quyết định sau khảo sát | Chọn ứng viên để thử sâu hơn và xác định điều kiện phải hoàn thành trước khi ký kết hoặc triển khai |

Những ranh giới phạm vi ở bảng trên là giả định phục vụ bài học. Khi làm việc thực tế, chủ quy trình và người có thẩm quyền phải xác nhận chúng.

Câu hỏi nên viết theo kết quả cần đạt. Chẳng hạn, thay vì hỏi “có màn hình duyệt nâng cao không?”, hãy hỏi “hãy chứng minh một phiếu thiếu chứng từ không được chọn cấp duyệt và cho biết bằng chứng nào thể hiện điều đó”. Cách hỏi sau giúp BA kiểm tra hành vi và dữ liệu, đồng thời vẫn để mở nhiều cách thực hiện.

## 4. Lập kế hoạch khảo sát có thể kiểm tra lại

Một kế hoạch khảo sát cần có câu hỏi, nguồn dự kiến, phương pháp, người phụ trách, thời hạn và tiêu chí dừng. Không cần thu thập mọi thông tin có thể tìm thấy.

| Câu hỏi cần giải đáp | Phương pháp phù hợp | Đầu ra cần giữ |
|---|---|---|
| Có những nhóm phương án nào? | Tìm hiểu mô hình giải pháp, trao đổi với bộ phận đang vận hành và khảo sát tài liệu giới thiệu | Bản đồ nhóm phương án, giả thuyết về phạm vi đáp ứng |
| Quy tắc bắt buộc có được hỗ trợ? | Gửi bộ tình huống thống nhất và quan sát thực hiện | Kết quả từng tình huống, cấu hình liên quan, nhật ký hoặc dữ liệu xuất |
| Tích hợp cần tổ chức chuẩn bị gì? | Trao đổi kỹ thuật và thử trên môi trường phù hợp | Ánh xạ dữ liệu, quyền truy cập, xử lý lỗi, giới hạn đã quan sát |
| Chi phí được tính như thế nào? | Yêu cầu cấu phần giá cùng một phạm vi | Bảng giả định, đơn vị tính, khoản gồm và không gồm |
| Triển khai tương tự đã gặp gì? | Phỏng vấn đơn vị tham chiếu và đối chiếu tài liệu có thể cung cấp | Bối cảnh, mốc triển khai, trở ngại, cách xử lý, mức độ xác minh |

Giới hạn thời gian khảo sát nên gắn với quyết định, không chỉ với số lượng tài liệu. Có thể dừng khi đã bao phủ các nhóm phương án cần xem xét, giải quyết đủ câu hỏi ảnh hưởng đến việc chọn ứng viên và ghi rõ các câu hỏi còn mở. Nếu một điều kiện bắt buộc chưa được chứng minh, việc hết thời gian không làm điều kiện đó tự chuyển thành đạt.

Nhóm cần thống nhất trước cách tiếp nhận thông tin bổ sung. Nếu cho phép thử lại, phải nêu thời hạn và cơ hội tương đương cho các ứng viên; không âm thầm nới điều kiện riêng cho một bên được yêu thích.

## 5. Khảo sát thị trường theo khả năng đáp ứng nhu cầu

Có thể bắt đầu từ các nhóm phương án, chưa cần gắn ngay với thương hiệu:

- **Cải tiến công cụ hiện có:** thay đổi bước kiểm tra, danh mục dữ liệu, trách nhiệm và cách ghi nhận hàng chờ.
- **Cấu hình nền tảng luồng công việc:** mô hình hóa các trạng thái, điều kiện chuyển và phân công trên một nền tảng có sẵn.
- **Dùng ứng dụng nghiệp vụ chuyên dụng:** khai thác luồng xử lý được thiết kế sẵn, sau đó kiểm tra mức phù hợp và giới hạn cấu hình.
- **Phát triển bổ sung:** xây dựng phần còn thiếu hoặc kết nối các hệ thống, đi kèm trách nhiệm bảo trì và vận hành.

Đây là các nhóm để khám phá, không phải khẳng định rằng một nhóm luôn tốt hơn nhóm khác. Tổ chức có thể kết hợp thay đổi quy trình, phân định trách nhiệm, chuẩn hóa dữ liệu và công nghệ.

Với mỗi nhóm, BA ghi nhận:

1. Nhu cầu nào được đáp ứng trực tiếp và nhu cầu nào phải thay đổi cách làm.
2. Phần nào có sẵn, cần cấu hình, cần lập trình hoặc phụ thuộc một bên khác.
3. Điều kiện dữ liệu, quyền truy cập và nguồn lực nội bộ.
4. Cách tính chi phí và các yếu tố có thể làm chi phí thay đổi.
5. Khả năng quan sát hoạt động, trích xuất dữ liệu và chuyển giao khi kết thúc sử dụng.
6. Bằng chứng còn thiếu để quyết định có nên đưa phương án vào vòng thử tiếp theo.

Không trình bày một danh sách chức năng như kết luận về khả năng đáp ứng. Nếu tài liệu nói “có tích hợp API”, cần hỏi API nào, hướng truyền nào, trường dữ liệu nào, cơ chế phân quyền, xử lý lỗi và công việc do bên nào chịu trách nhiệm. Một cụm từ trong tài liệu chưa xác định được ranh giới hệ thống.

## 6. Quản lý bằng chứng và độ tin cậy

Mỗi thông tin quan trọng nên có một bản ghi bằng chứng. Bản ghi này giúp người ra quyết định phân biệt điều đã quan sát với điều mới được hứa hẹn.

| Trường | Ý nghĩa |
|---|---|
| Mã bằng chứng | Mã duy nhất để dẫn lại trong bảng đánh giá |
| Câu hỏi hoặc yêu cầu liên quan | Thông tin đang dùng để trả lời điều gì |
| Nguồn và người cung cấp | Tài liệu, buổi thử, người được phỏng vấn hoặc dữ liệu xuất |
| Ngày thu thập và phiên bản | Điều kiện thời điểm và phiên bản sản phẩm, cấu hình, báo giá |
| Phạm vi quan sát | Dữ liệu thử, người thực hiện, môi trường và bước đã chạy |
| Kết quả | Điều quan sát được, bao gồm ngoại lệ hoặc thất bại |
| Mức bằng chứng | Tuyên bố, tài liệu, trình diễn, thử có quan sát, đối chiếu tham chiếu |
| Giới hạn | Phần chưa thử, phụ thuộc hoặc điều kiện chưa xác nhận |
| Việc tiếp theo | Cần kiểm chứng gì, ai xử lý và trước quyết định nào |

Ví dụ một bản ghi giả lập:

> E-A-01: Nhà cung cấp A thực hiện bộ kiểm tra quy tắc Q01–Q08 trên môi trường thử nghiệm, theo cấu hình lưu kèm biên bản. BA quan sát đầu vào, trạng thái trả lại và bản ghi phân cấp. Tất cả tám tình huống cho kết quả kỳ vọng. Chưa kiểm tra khối lượng đồng thời lớn và chưa triển khai thật.

Một phép thử có quan sát là bằng chứng mạnh hơn lời khẳng định cho đúng hành vi đã thử. Tuy nhiên, không nên suy rộng E-A-01 thành “A đã được chứng minh đáp ứng mọi yêu cầu” hoặc “A chắc chắn thành công khi triển khai”.

Phân biệt các trạng thái sau:

- **Đã chứng minh trong phạm vi:** có kết quả quan sát và điều kiện thử rõ ràng.
- **Chưa chứng minh:** thiếu bằng chứng cần thiết hoặc chưa thực hiện được phép thử.
- **Đã quan sát không đáp ứng:** đã thử và kết quả không đạt điều kiện được xác định.
- **Không áp dụng:** được xác nhận là ngoài phạm vi yêu cầu, kèm người chấp thuận và lý do.

Không dùng “không áp dụng” để tránh một điều kiện khó. Không đổi “chưa chứng minh” thành “đáp ứng” chỉ vì chức năng có trong lộ trình sản phẩm. Mọi thay đổi giá, phiên bản hoặc phạm vi cần được xem xét xem có làm bằng chứng cũ mất hiệu lực hay không.

## 7. Thiết kế yêu cầu thông tin và buổi trình diễn

Nhóm có thể dùng bản yêu cầu thông tin để hiểu khả năng và mô hình cung cấp; dùng bản yêu cầu đề xuất khi đã có đủ phạm vi để đề nghị phương án, kế hoạch và giá; dùng thử nghiệm giới hạn để kiểm chứng một giả thuyết còn rủi ro. Tên biểu mẫu không thay thế nội dung cần xác minh.

Bộ câu hỏi cho nhà cung cấp nên bao phủ các nhóm sau:

| Nhóm | Câu hỏi cụ thể |
|---|---|
| Nghiệp vụ | Quy tắc nào cấu hình được? Thay đổi ngưỡng duyệt do ai thực hiện? Có lịch sử thay đổi không? |
| Quy trình và tổ chức | Ai nhận lỗi, ai yêu cầu bổ sung, ai phân công lại? Người vắng mặt được xử lý thế nào? |
| Dữ liệu | Trường nào bắt buộc? Danh mục nào phải chuẩn hóa? Có xuất được các mốc để tính thời gian chờ không? |
| Tích hợp | Hệ thống nào là nguồn của mỗi dữ liệu? Thất bại truyền nhận được phát hiện và xử lý ra sao? |
| Triển khai | Công việc nào do nhà cung cấp làm, công việc nào do khách hàng làm? Điều kiện bắt đầu và nghiệm thu là gì? |
| Vận hành | Kênh hỗ trợ, thời gian hỗ trợ, đầu mối tiếp nhận, cách phân loại sự cố và trách nhiệm khắc phục là gì? |
| Thương mại | Phí dựa trên số người dùng, giao dịch, dung lượng hay mô-đun? Khoản nào nằm ngoài báo giá? |
| Chuyển giao | Tài liệu, cấu hình, dữ liệu và quyền quản trị nào được bàn giao? Cách kết thúc hoặc thay nhà cung cấp ra sao? |
| Kinh nghiệm | Có trường hợp tương đồng nào mà tổ chức tham chiếu cho phép trao đổi? Có thể xác minh điều gì? |

Trước buổi trình diễn, gửi cùng một bộ tình huống và điều kiện cho các bên. Khi quan sát, ghi rõ ai nhập dữ liệu, ai thay đổi cấu hình và có bước thủ công nào được thực hiện bên ngoài màn hình chính. Những thao tác ngoài hệ thống có thể là một phần của phương án, nhưng phải được nhìn thấy và tính vào phạm vi công việc.

Một bản mẫu có thể giúp khám phá cách người dùng thao tác. Nó chưa chứng minh được việc ghi nhật ký, phân quyền hay tích hợp nếu các phần đó chưa được thực hiện. Cần ghi đúng loại bằng chứng thay vì gọi mọi hoạt động là thử nghiệm thành công.

## 8. Bộ tình huống kiểm chứng quy tắc duyệt

Dữ kiện nghiệp vụ của bài:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**. Không làm tròn số thập phân để biến một đầu vào không hợp lệ thành hợp lệ.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.

Chọn cấp hoặc giao phiếu vào hàng chờ chưa có nghĩa là người có thẩm quyền đã duyệt. Hai sự kiện cần được ghi riêng.

Bộ dữ liệu thử giả lập dùng chung cho ba nhà cung cấp:

| Mã | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| Q01 | 0 | Thiếu | Từ chối vì số tiền không hợp lệ; không chọn cấp duyệt |
| Q02 | -100.000 | Đủ | Từ chối vì số tiền không hợp lệ; không chọn cấp duyệt |
| Q03 | 19.999.999,5 | Đủ | Từ chối vì số tiền không phải số nguyên; không làm tròn |
| Q04 | 12.000.000 | Thiếu | Trả lại bổ sung chứng từ; chưa chọn cấp duyệt |
| Q05 | 20.000.000 | Thiếu | Trả lại bổ sung chứng từ; chưa chọn cấp duyệt |
| Q06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| Q07 | 20.000.000 | Đủ | Chọn giám đốc |
| Q08 | 20.000.001 | Đủ | Chọn giám đốc |

Với Q04 và Q05, chỉ nhìn màn hình trả về thông báo thiếu chứng từ là chưa đủ. BA cần quan sát dữ liệu hoặc nhật ký để biết phiếu có bị tạo bản ghi chọn cấp rồi mới bị trả lại hay không. Nếu có, hành vi đó không đáp ứng thứ tự kiểm soát đã yêu cầu.

Với Q03, không nhập một số đã được làm tròn ở bước chuẩn bị dữ liệu. Phải kiểm tra đúng đầu vào thập phân để biết phương án có từ chối hay không.

Kết quả mỗi tình huống cần có mã phiếu, đầu vào, trạng thái quan sát, cấp được tạo nếu có, người quan sát và mã bằng chứng. Nếu môi trường cho phép sửa dữ liệu trực tiếp, cần ghi rõ thao tác nào đã diễn ra; một kết quả được sửa bằng tay không chứng minh được luồng tự động đúng.

## 9. Điều kiện bắt buộc phải được xét trước điểm ưu tiên

Điều kiện bắt buộc trả lời: “Ứng viên đã chứng minh đủ điều kiện để tiếp tục so sánh chưa?”. Tiêu chí ưu tiên trả lời: “Trong các ứng viên đã đủ điều kiện, bên nào phù hợp hơn với ưu tiên đã thống nhất?”.

Hai bước phải tách biệt. Giá thấp, giao diện đẹp hoặc nhiều dự án tham chiếu không bù được điều kiện bắt buộc chưa chứng minh.

Ngoài quy tắc nghiệp vụ đã cho, bài học đặt thêm các giả định sau để có một bộ đánh giá hoàn chỉnh. Đây là điều kiện mua sắm và vận hành giả lập của tổ chức, không phải yêu cầu pháp luật hay chuẩn chung:

| Mã | Điều kiện bắt buộc trong tình huống giả lập | Bằng chứng tối thiểu |
|---|---|---|
| G1 | Thực hiện đúng thứ tự kiểm tra và phân cấp trong Q01–Q08 | Chạy đủ tám tình huống, giữ kết quả và dấu vết cho thấy trường hợp không hợp lệ hoặc thiếu chứng từ chưa được chọn cấp |
| G2 | Quan sát được việc giao hàng chờ và bắt đầu xử lý; xuất được dữ liệu đối chiếu | Xuất mã phiếu, điều kiện hợp lệ, cấp giao lần đầu, lịch sử sửa cấp, thời điểm giao, thời điểm bắt đầu nếu có, trạng thái và mốc chốt dữ liệu |
| G3 | Phân quyền và bàn giao dữ liệu trong phạm vi đã định | Thử quyền của vai trò được phép và không được phép; xuất và đọc lại bộ dữ liệu bàn giao mẫu, có mô tả trường và đầu mối chịu trách nhiệm |

G2 không yêu cầu mọi phiếu phải có thời điểm bắt đầu xử lý. Phiếu chưa bắt đầu là một trạng thái hợp lệ. Phương án phải giúp phân biệt phiếu chưa bắt đầu với phiếu đã bắt đầu nhưng thiếu mốc thời gian.

G3 chỉ chứng minh các vai trò, thao tác và dữ liệu đã thử. Nó không phải kết luận đánh giá toàn bộ an toàn thông tin của sản phẩm.

### Ba hồ sơ độc lập với bài Fit-Gap CRM

| Hồ sơ giả lập | G1 | G2 | G3 | Kết luận sàng lọc |
|---|---|---|---|---|
| Nhà cung cấp A | Đã chứng minh | Đã chứng minh | Đã chứng minh | Đưa vào chấm điểm ưu tiên |
| Nhà cung cấp B | Chưa chứng minh | Đã chứng minh | Đã chứng minh | Loại khỏi vòng chấm điểm hiện tại |
| Nhà cung cấp C | Đã chứng minh | Đã chứng minh | Đã chứng minh | Đưa vào chấm điểm ưu tiên |

Dữ kiện hồ sơ B: tài liệu mô tả có kiểm tra số tiền, nhưng buổi thử chưa thực hiện được Q03 và chưa có dấu vết chứng minh Q05 không tạo cấp duyệt trước khi trả lại. Nhà cung cấp hẹn bổ sung sau. Vì vậy, kết luận phù hợp là **chưa chứng minh G1**, không khẳng định rằng sản phẩm chắc chắn không thể thực hiện.

Tại thời điểm chốt vòng này, B bị loại trước khi chấm điểm. Không gán điểm 0 cho G1 rồi cho các điểm mạnh khác bù lại. Cũng không tính một tổng điểm giả định cho B dựa trên lời hứa.

Nếu nhóm mở vòng bổ sung bằng chứng theo quy tắc đã thống nhất, B có thể được xét lại điều kiện bắt buộc. Chỉ sau khi đủ bằng chứng mới được đưa vào vòng chấm điểm tương ứng. Mọi thay đổi phải có dấu vết và áp dụng nhất quán.

## 10. So sánh chi phí trên cùng phạm vi

Báo giá ban đầu thường khó so sánh vì phạm vi có thể khác nhau. Một bên có thể gộp hỗ trợ vào phí thuê bao, bên khác tách riêng; một bên tính đủ tích hợp, bên khác mới tính giấy phép.

Để so sánh, BA phối hợp với bộ phận mua sắm, tài chính và kỹ thuật làm rõ:

- Cùng số lượng người dùng, phạm vi chức năng và môi trường.
- Cùng thời gian xem xét và cách xử lý các khoản trả một lần, trả hằng năm.
- Cùng giả định về dữ liệu, số tích hợp và trách nhiệm chuẩn bị của khách hàng.
- Các khoản trùng lặp, khoản chưa tính và điều kiện làm tăng phí.
- Chi phí nội bộ, chuyển đổi dữ liệu, đào tạo, vận hành và kết thúc sử dụng nếu nằm trong phạm vi quyết định.

### Bảng chi phí ba năm của A và C

**Giả định học tập:** cùng 150 người dùng, cùng phạm vi chức năng và môi trường; đơn vị triệu đồng; các mức phí cố định suốt ba năm; chưa tính thuế, lạm phát hoặc chiết khấu. Phí hỗ trợ ở đây được xác nhận là khoản riêng, chưa nằm trong phí thuê bao. Các khoản trả một lần không bao gồm nhau.

| Khoản mục | Cách tính | A | C |
|---|---|---:|---:|
| Thiết lập và cấu hình ban đầu | Một lần | 180 | 240 |
| Tích hợp theo phạm vi chung | Một lần | 60 | 70 |
| Thuê bao | Mỗi năm × 3 | 120 × 3 = 360 | 130 × 3 = 390 |
| Hỗ trợ bên ngoài | Mỗi năm × 3 | 30 × 3 = 90 | 40 × 3 = 120 |
| Thời gian nhân sự nội bộ quy đổi | Tổng cho cả ba năm | 60 | 60 |
| Kết thúc sử dụng, xuất và bàn giao dữ liệu | Một lần cuối kỳ | 40 | 50 |
| **Tổng chi phí trong phạm vi so sánh** | Cộng các khoản trên | **790** | **930** |

C cao hơn A 140 triệu đồng trong mô hình này. Bảng không phải toàn bộ chi phí kinh tế có thể phát sinh trong mọi hoàn cảnh. Nếu mức sử dụng tăng, yêu cầu tích hợp đổi hoặc có khoản chưa xác định, cần cập nhật mô hình và chỉ rõ tác động.

Không lấy một báo giá thiếu phạm vi để kết luận bên đó rẻ hơn. Nếu khoản chi bắt buộc còn chưa xác định, đánh dấu câu hỏi mở và yêu cầu làm rõ; không tự coi khoản đó bằng 0.

Các số tiền trong bảng là chi phí phương án, độc lập với số tiền của từng phiếu trong quy tắc duyệt. Không đem ngưỡng duyệt 20 triệu đồng áp vào tổng chi phí ba năm của nhà cung cấp.

## 11. Chấm điểm ưu tiên sau sàng lọc

Giả định nhóm đã thống nhất sáu tiêu chí, trọng số và cách chấm trước khi xem kết quả tổng. Tổng trọng số bằng 100. Mỗi tiêu chí nhận điểm nguyên từ 0 đến 5; chỉ chấm khi có đủ thông tin theo thang đã định.

**Điểm quy đổi của tiêu chí = trọng số × điểm đánh giá / 5.**

### Thang chấm dùng trong tình huống

| Tiêu chí | Trọng số | Thang chấm giả lập |
|---|---:|---|
| K1. Khả thi của lịch triển khai | 20 | Với kế hoạch đã nêu đủ công việc và phụ thuộc: 5 nếu không quá 6 tuần; 4 nếu 7–8; 3 nếu 9–10; 2 nếu 11–12; 1 nếu trên 12. Không có kế hoạch làm căn cứ: chưa chấm, không tự cho điểm theo lời hứa |
| K2. Khả dụng của giao diện | 15 | Trong cùng bộ 10 nhiệm vụ không có người hướng dẫn: 5 nếu hoàn thành 10; 4 nếu 8–9; 3 nếu 6–7; 2 nếu 4–5; 1 nếu 1–3; 0 nếu không hoàn thành nhiệm vụ nào |
| K3. Năng lực tích hợp mở rộng | 20 | Bốn phép thử mở rộng được định nghĩa bên dưới: đạt 4 phép thử được 5 điểm; đạt 3 được 4; đạt 2 được 3; đạt 1 được 2; chỉ có tài liệu phù hợp nhưng chưa quan sát được phép thử nào được 1; không có bằng chứng phù hợp được 0 |
| K4. Chuẩn bị vận hành và hỗ trợ | 15 | Một điểm cho mỗi hạng mục có bằng chứng trong danh sách năm hạng mục bên dưới, tối đa 5 |
| K5. Chi phí ba năm trong phạm vi chung | 20 | 5 nếu không quá 800; 4 nếu trên 800 đến 1.000; 3 nếu trên 1.000 đến 1.200; 2 nếu trên 1.200 đến 1.400; 1 nếu trên 1.400. Đơn vị triệu đồng; thiếu chi phí quan trọng thì chưa chấm |
| K6. Kinh nghiệm tương tự có thể đối chiếu | 10 | Một điểm cho mỗi điều kiện có bằng chứng trong danh sách năm điều kiện bên dưới, tối đa 5 |

Đây là các thang chấm do bài học giả định, không phải chuẩn lựa chọn nhà cung cấp. Tốc độ triển khai trong K1 chỉ có ý nghĩa khi phạm vi và nguồn lực tương đương. Điểm lịch triển khai phản ánh kế hoạch được cung cấp, chưa chứng minh dự án thực tế sẽ hoàn thành đúng hạn.

Bốn phép thử mở rộng của K3 là: nhập bổ sung danh mục không tạo bản ghi lặp; ánh xạ mã trung tâm chi phí; gửi lại một thông điệp tích hợp mẫu không tạo tác vụ trùng; xuất bộ 10.000 bản ghi mẫu có thể kiểm tra đủ số lượng và khóa. Chúng là phạm vi nâng cao dùng để phân biệt ứng viên; không thay thế các điều kiện bắt buộc G1–G3. Dữ liệu này không phải ca đối soát sự kiện API giao hàng.

Năm hạng mục của K4 là: có người chịu trách nhiệm và tuyến chuyển xử lý; có mô tả khung giờ và mục tiêu hỗ trợ được thống nhất; có hướng dẫn vận hành; có diễn tập sự cố kèm kết quả; có nhân sự dự phòng được xác nhận. Một hạng mục chỉ nhận điểm khi có bằng chứng phù hợp. Mục tiêu hỗ trợ là điều kiện giả lập của hồ sơ, không phải một cam kết thực tế của nhà cung cấp có thật.

Năm điều kiện của K6 là: quy trình tương tự; quy mô người dùng trong khoảng tham chiếu 100–300; độ phức tạp dữ liệu và tích hợp tương tự; có thể trao đổi với đầu mối tham chiếu được phép; có số đo kết quả kèm định nghĩa và phạm vi đủ để đối chiếu. Khoảng 100–300 là giả định so sánh cho tình huống 150 người dùng, không phải một ngưỡng chung.

### Bằng chứng và điểm của hai ứng viên đủ điều kiện

| Tiêu chí | Hồ sơ A | Điểm A | Hồ sơ C | Điểm C |
|---|---|---:|---|---:|
| K1 | Kế hoạch 8 tuần, phạm vi và phụ thuộc đã liệt kê | 4 | Kế hoạch 10 tuần, phạm vi và phụ thuộc đã liệt kê | 3 |
| K2 | Hoàn thành 8/10 nhiệm vụ | 4 | Hoàn thành 9/10 nhiệm vụ | 4 |
| K3 | Đạt 2/4 phép thử mở rộng | 3 | Đạt 4/4 phép thử mở rộng | 5 |
| K4 | Có bằng chứng cho 4/5 hạng mục; chưa xác nhận người dự phòng | 4 | Có bằng chứng cho 4/5 hạng mục; chưa xác nhận người dự phòng | 4 |
| K5 | 790 triệu đồng | 5 | 930 triệu đồng | 4 |
| K6 | Chứng minh 3/5 điều kiện: quy trình, quy mô và đầu mối tham chiếu | 3 | Chứng minh đủ 5/5 điều kiện | 5 |

Các kết quả khả dụng chỉ mô tả nhóm người tham gia và bộ nhiệm vụ được quan sát. Không suy rộng tỷ lệ 8/10 hoặc 9/10 thành tỷ lệ thành công của mọi người dùng tương lai. Trước thử cần dùng cùng điều kiện, ghi nhận mức quen thuộc của người tham gia và cách tổ chức để hạn chế thiên lệch.

### Điểm quy đổi

| Tiêu chí | Trọng số | A | C |
|---|---:|---:|---:|
| K1 | 20 | 16 | 12 |
| K2 | 15 | 12 | 12 |
| K3 | 20 | 12 | 20 |
| K4 | 15 | 12 | 12 |
| K5 | 20 | 20 | 16 |
| K6 | 10 | 6 | 10 |
| **Tổng** | **100** | **78** | **82** |

Theo ưu tiên và bằng chứng giả lập này, C đứng trước A 4 điểm, trong khi chi phí cao hơn 140 triệu đồng và kế hoạch dài hơn 2 tuần. Kết luận phù hợp là C đáng được ưu tiên cho bước xác minh tiếp theo nếu tổ chức giữ nguyên mức coi trọng tích hợp và kinh nghiệm tương tự.

Chưa thể nói C chắc chắn tạo giá trị cao hơn A. Điểm tổng là cách biểu diễn ưu tiên đã chọn; nó không phải xác suất thành công, mức sinh lời hoặc bằng chứng nhân quả. Nếu các giả định trọng yếu thay đổi, phải đánh giá lại.

## 12. Khai thác kinh nghiệm triển khai tương tự

Một câu chuyện triển khai hữu ích cần mô tả cả điều kiện và quá trình, không chỉ tên khách hàng hoặc số phần trăm cải thiện.

BA nên hỏi đơn vị tham chiếu:

1. Trước thay đổi, quy trình và vấn đề cụ thể là gì?
2. Có bao nhiêu người dùng, loại giao dịch và đơn vị tham gia? Quy mô đó thay đổi thế nào theo thời gian?
3. Dữ liệu đầu vào và danh mục có được chuẩn hóa trước không?
4. Phần nào có sẵn, phải cấu hình, phải phát triển hoặc làm thủ công?
5. Nhà cung cấp thực hiện phần nào; tổ chức phải bố trí những vai trò nào?
6. Điều gì làm trễ tiến độ hoặc tăng chi phí? Các khoản đó có trong dự toán ban đầu không?
7. Chỉ số trước và sau được định nghĩa, lấy dữ liệu và chốt thời điểm như thế nào?
8. Những phiếu chưa xử lý hoặc thiếu dữ liệu có bị bỏ khỏi báo cáo không?
9. Sau bàn giao, ai bảo trì quy tắc, danh mục, tích hợp và tài khoản?
10. Nếu làm lại, họ sẽ chuẩn bị hoặc quyết định khác điều gì?

Trong hồ sơ giả lập, trường hợp tham chiếu của A có quy trình duyệt tương tự, 220 người dùng và đầu mối cho phép trao đổi. Tuy nhiên, chưa có bằng chứng đủ về độ tương đồng của tích hợp và số đo kết quả. Vì vậy A có 3/5 điều kiện của K6.

Trường hợp tham chiếu của C có 180 người dùng; ngoài quy trình và đầu mối phù hợp còn có mô tả luồng dữ liệu tương tự và bộ số đo được giải thích đủ để đối chiếu. Vì vậy C có 5/5 điều kiện trong dữ liệu bài học. Điều này vẫn không bảo đảm kết quả sẽ lặp lại ở tổ chức đang khảo sát.

Một bài học có thể chuyển giao là “cần thống nhất mã phòng ban và người sở hữu danh mục trước khi cấu hình phân công”. Nhưng cách thực hiện phải được điều chỉnh theo dữ liệu, trách nhiệm và hệ thống hiện có của tổ chức mình.

Khi ghi nhận kinh nghiệm, tách ba cột:

| Điều đã xảy ra ở dự án tham chiếu | Điều kiện tạo ra kết quả | Việc cần kiểm tra ở tổ chức mình |
|---|---|---|
| Phải làm lại bảng phân công do danh mục phòng ban không thống nhất | Nhiều nguồn danh mục, chưa có người chịu trách nhiệm chung | Hệ thống nào sở hữu mã phòng ban và ai phê duyệt thay đổi? |
| Đưa vào sử dụng chậm vì người duyệt không tham gia thử | Lịch kiểm thử không có đại diện đủ thẩm quyền | Ai tham gia nghiệm thu và có thời gian được phân bổ chưa? |
| Báo cáo chờ duyệt thiếu dữ liệu | Chỉ lưu thời điểm hoàn tất, không lưu thời điểm bắt đầu | Có quan sát được sự kiện bắt đầu xử lý và trạng thái chưa bắt đầu không? |

Các dòng trên là minh họa giả lập. Không ghi chúng thành sự cố đã xảy ra tại A hoặc C nếu hồ sơ chưa cung cấp bằng chứng tương ứng.

## 13. Kiểm tra các tuyên bố về thời gian chờ và tỷ lệ sai cấp

Thông tin “giảm thời gian duyệt” có thể nói về thời gian toàn trình, thời gian nằm trong hàng chờ, thời gian thao tác hoặc chỉ các phiếu đã hoàn tất. BA phải xác định chính xác chỉ số trước khi so sánh.

### Thời gian chờ trong hàng duyệt

Trong bài này:

**Thời gian chờ của một phiếu đã bắt đầu xử lý = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt.**

Nếu phiếu bị giao nhầm cấp rồi được sửa, vẫn giữ mốc giao hàng chờ lần đầu cho chỉ số này để không xóa phần chờ do sai phân công. Nếu cần đo riêng từng chặng, phải công bố đó là một chỉ số khác và giữ được liên kết giữa các chặng.

Không lấy thời điểm hoàn tất thay cho thời điểm bắt đầu. Một phiếu có thể đã được mở xử lý nhưng còn mất thời gian trao đổi, bổ sung hoặc chờ quyết định.

Phải báo riêng:

- Phiếu đã bắt đầu và có đủ mốc để tính thời gian chờ.
- Phiếu chưa bắt đầu, cùng tuổi hàng chờ tại thời điểm chốt.
- Phiếu được xác nhận đã bắt đầu nhưng thiếu mốc thời gian.
- Phiếu chưa đủ điều kiện mà vẫn bị giao vào hàng duyệt.

Tuổi hàng chờ của một phiếu chưa bắt đầu bằng thời điểm chốt trừ thời điểm giao hàng chờ. Không gán cho nó thời gian chờ bằng 0 và không tự tính nó như một phiếu đã bắt đầu.

Thời gian chuẩn bị phiếu hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt nằm ngoài chỉ số chờ này. Nếu cần đánh giá toàn bộ trải nghiệm, phải đo thêm các khoảng đó bằng định nghĩa riêng.

### Tỷ lệ sai cấp

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần giao đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Phiếu đủ điều kiện phải có số tiền là số nguyên dương và đủ chứng từ. Mỗi mã phiếu chỉ được tính một lần trong mẫu số. Sửa cấp về đúng sau đó không xóa sai sót ở lần giao đầu.

Phiếu không hợp lệ hoặc thiếu chứng từ mà vẫn bị giao là lỗi kiểm soát đầu vào; báo riêng, không đưa vào mẫu số của tỷ lệ sai cấp nêu trên. Nếu mẫu số bằng 0, tỷ lệ chưa xác định, không báo là 0%.

Một báo cáo so sánh trước và sau cần công bố cùng định nghĩa tập phiếu, khoảng nhận phiếu, mốc chốt, đơn vị thời gian, khối lượng, độ phức tạp, cách xử lý phiếu đang chờ và dữ liệu thiếu. Giảm trung bình của các phiếu đã bắt đầu có thể đi cùng việc một số phiếu chờ lâu hơn. Vì vậy cần xem đồng thời tuổi hàng chờ và tỷ lệ được xử lý, không chỉ một giá trị trung bình.

Các yếu tố như tăng nhân sự, giảm số phiếu hoặc đổi chính sách có thể góp phần tạo kết quả. Kinh nghiệm tham chiếu giúp đặt câu hỏi và hình thành giả thuyết; nó chưa chứng minh riêng sản phẩm tạo ra toàn bộ thay đổi.

## 14. Chuyển phát hiện thành hồ sơ quyết định và yêu cầu

Sau khảo sát, BA cần đưa thông tin về lại bài toán nghiệp vụ. Một hồ sơ quyết định có thể gồm:

- Vấn đề, kết quả mong muốn và phạm vi đã xác nhận.
- Những nhóm phương án đã xem xét và lý do thu hẹp phạm vi.
- Điều kiện bắt buộc, bằng chứng của từng bên và kết quả sàng lọc.
- Tiêu chí ưu tiên, trọng số, thang chấm, điểm và mã bằng chứng.
- Chi phí cùng phạm vi, giả định còn mở và khoản chưa xác định.
- Kinh nghiệm tham chiếu, mức tương đồng và bài học cần kiểm tra lại.
- Rủi ro, phụ thuộc, trách nhiệm và việc phải hoàn thành trước quyết định tiếp theo.
- Kiến nghị, điều kiện áp dụng, lựa chọn thay thế và người có thẩm quyền quyết định.

Ví dụ chuyển phát hiện thành đầu việc:

| Phát hiện | Ý nghĩa nghiệp vụ | Đầu việc tiếp theo |
|---|---|---|
| Chỉ có thông báo thiếu chứng từ, chưa thấy dữ liệu phân cấp | Chưa đủ bằng chứng về thứ tự kiểm soát | Thử Q05 và kiểm tra dấu vết chọn cấp |
| Dữ liệu có thời điểm hoàn tất nhưng thiếu thời điểm bắt đầu | Chưa tính đúng thời gian chờ đã định nghĩa | Bổ sung yêu cầu sự kiện bắt đầu, tiêu chí nghiệm thu và phép xuất dữ liệu |
| Không rõ ai cập nhật danh mục người duyệt | Dễ có lỗi phân công sau khi cơ cấu tổ chức thay đổi | Chốt chủ dữ liệu, trách nhiệm phê duyệt và quy trình cập nhật |
| Giá chưa bao gồm tích hợp | Chưa thể so sánh tổng chi phí cùng phạm vi | Yêu cầu báo giá phần tích hợp và xác nhận công việc mỗi bên |
| Kinh nghiệm tham chiếu chỉ kể các phiếu hoàn tất | Có nguy cơ bỏ qua hàng chờ dài và dữ liệu thiếu | Yêu cầu cách chọn mẫu và thống kê phiếu chưa bắt đầu |

Trong mô hình quy trình, BA thể hiện rõ bước kiểm tra đầu vào, trả lại bổ sung và giao đúng vai trò. Trong bảng quyết định, BA diễn đạt thứ tự và điều kiện của quy tắc duyệt. Trong yêu cầu dữ liệu, BA chỉ rõ mã phiếu, trạng thái, cấp đầu tiên, lịch sử sửa và mốc thời gian. Trong tiêu chí nghiệm thu, BA dùng tình huống quan sát được thay cho các từ như “linh hoạt” hoặc “đầy đủ”.

Phân tích này không có nghĩa phải chọn công nghệ trước rồi buộc quy trình đi theo. Có thể phát hiện rằng thay đổi trách nhiệm hoặc chuẩn hóa dữ liệu cần làm trước khi cấu hình sản phẩm.

### Ví dụ kiến nghị dựa trên hồ sơ giả lập

> Với các điều kiện và trọng số đã thống nhất, ưu tiên C vào bước xác minh tiếp theo vì đạt 82/100 điểm, cao hơn A ở tích hợp mở rộng và kinh nghiệm có thể đối chiếu. C có tổng chi phí ba năm 930 triệu đồng, cao hơn A 140 triệu đồng, và kế hoạch dài hơn 2 tuần. Cần xác nhận các giả định chi phí, nguồn lực nội bộ, nhân sự hỗ trợ dự phòng và phạm vi thử trước khi quyết định mua sắm. A là phương án tiếp tục xem xét nếu tổ chức thay đổi ưu tiên theo chi phí hoặc tiến độ. B chưa được chấm vì chưa chứng minh đủ G1 ở thời điểm chốt vòng.

Đây là một ví dụ kiến nghị trong bài học, không phải quyết định mua hay kết luận triển khai thật. Điểm tổng không thay thế quyền quyết định và trách nhiệm của tổ chức.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Bắt đầu bằng tên sản phẩm yêu thích | Thu thập thông tin chỉ để củng cố lựa chọn có sẵn | Viết câu hỏi từ kết quả nghiệp vụ và khảo sát các nhóm phương án |
| Chỉ nghe trình diễn luồng thuận lợi | Không thấy trường hợp đầu vào sai và thiếu chứng từ | Dùng bộ tình huống chung, có dữ liệu biên và ngoại lệ |
| Cho điểm trước khi kiểm tra điều kiện bắt buộc | Điểm ưu tiên bù cho năng lực chưa được chứng minh | Sàng lọc trước, chỉ chấm các hồ sơ đủ điều kiện |
| Gọi lời hứa là bằng chứng đáp ứng | Quyết định dựa trên năng lực chưa tồn tại hoặc chưa xác nhận | Ghi trạng thái chưa chứng minh, phiên bản và thời hạn xác minh |
| Chỉ so giá thuê bao | Bỏ sót triển khai, tích hợp, nội lực và kết thúc sử dụng | Chuẩn hóa phạm vi và thời gian so sánh |
| Coi dự án tham chiếu là bản sao của tổ chức mình | Dự báo quá chắc chắn về chi phí và hiệu quả | Đối chiếu bối cảnh, nguồn lực và cách đo |
| Đổi trọng số sau khi thấy bên mình thích bị thấp điểm | Điểm số trở thành công cụ hợp thức hóa | Chốt trọng số trước, phân tích kịch bản thay đổi một cách công khai |
| Báo thời gian chờ bằng thời gian hoàn tất | Trộn hàng chờ với thời gian xử lý | Dùng đúng mốc bắt đầu và báo riêng dữ liệu thiếu |
| Xóa lỗi sai cấp sau khi đã sửa | Đánh giá tốt hơn thực tế ở lần phân công đầu | Giữ lịch sử và tính theo cấp giao đầu tiên |
| Gộp ba hồ sơ với hai phương án CRM của bài khác | Sai đối tượng và không còn cùng cơ sở so sánh | Giữ tình huống độc lập và ghi rõ phạm vi dữ liệu |

## 16. Bài tập thực hành

Phần này chỉ nêu yêu cầu. Hãy hoàn thành trước khi đọc phần tự đối chiếu ở mục 17.

### Bài tập 1 — Lập kế hoạch khảo sát

Tổ chức trong tình huống có 150 người dùng và muốn giảm chờ duyệt, giảm giao sai cấp. Hãy lập một bảng gồm ít nhất bốn câu hỏi cần trả lời, phương pháp thu thập, bằng chứng cần giữ và người xác nhận. Phải có ít nhất một câu về quy tắc, một câu về dữ liệu đo lường, một câu về chi phí và một câu về kinh nghiệm triển khai.

Không đặt tên sản phẩm thật và không tự đưa thông tin thị trường hiện tại vào bài.

### Bài tập 2 — Chuẩn bị kịch bản kiểm chứng

Với từng phiếu dưới đây, nêu kết quả kỳ vọng và bằng chứng cần quan sát để biết hệ thống có làm đúng hay không:

| Phiếu | Số tiền, đồng | Chứng từ |
|---|---:|---|
| T01 | 0 | Thiếu |
| T02 | 7.500.000,5 | Đủ |
| T03 | 7.500.000 | Thiếu |
| T04 | 19.000.000 | Đủ |
| T05 | 20.000.000 | Đủ |

Giải thích vì sao chỉ nhìn cấp duyệt cuối cùng chưa đủ để đánh giá T03.

### Bài tập 3 — Sàng lọc hồ sơ

Dùng đúng ba hồ sơ A, B và C ở mục 9. Nhà cung cấp B đề nghị: “Hãy cho chúng tôi vào chấm điểm vì chức năng chưa trình diễn sẽ được bổ sung trong tuần sau; giá của chúng tôi có thể thấp nhất”.

Hãy viết kết luận sàng lọc tại thời điểm chốt hiện tại, nêu cách ghi nhận tình trạng của B và điều kiện để được xem xét lại. Không tính điểm giả định cho B.

### Bài tập 4 — Xem độ nhạy của kết quả

Dùng điểm đánh giá của A và C ở mục 11. Trong một kịch bản ưu tiên khác đã được người có thẩm quyền yêu cầu xem xét, tăng trọng số chi phí K5 từ 20 lên 30 và giảm trọng số tích hợp K3 từ 20 xuống 10. Các trọng số khác giữ nguyên.

1. Kiểm tra tổng trọng số.
2. Tính lại tổng điểm A và C.
3. Giải thích điều gì thay đổi và điều gì vẫn chưa được chứng minh.
4. Nêu vì sao không nên âm thầm dùng kịch bản này để thay kết quả ban đầu.

### Bài tập 5 — Đối chiếu số đo từ nhật ký

Bảng dưới là **mẫu nhật ký nền giả lập, độc lập với kết quả thử ba nhà cung cấp**. Các mốc cùng một ngày, dùng phút lịch, chốt dữ liệu lúc 10:00. Mỗi dòng là một mã phiếu duy nhất; dấu “—” được giải thích trong cột trạng thái, không tự coi là 0.

| Mã | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao hàng chờ | Bắt đầu xử lý | Trạng thái tại 10:00 |
|---|---:|---|---|---|---|---|
| M01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:12 | Đã bắt đầu |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:20 | Đã sửa sang giám đốc lúc 09:08, rồi bắt đầu |
| M03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| M04 | 0 | Thiếu | Trưởng bộ phận | 09:15 | 09:25 | Đã bắt đầu dù đầu vào không hợp lệ |
| M05 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Được xác nhận đã bắt đầu nhưng thiếu mốc thời gian |

Hãy tính hoặc báo cáo:

- Số phiếu đủ điều kiện đã được giao lần đầu, số sai cấp và tỷ lệ sai cấp.
- Thời gian chờ của các phiếu đủ điều kiện có dữ liệu tính được và trung bình của nhóm đó.
- Số phiếu đủ điều kiện chưa bắt đầu và tuổi hàng chờ của chúng.
- Số phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc.
- Lỗi kiểm soát đầu vào cần báo riêng.

Giải thích vì sao không thể dùng riêng trung bình tính được để mô tả mọi phiếu trong bảng.

### Bài tập 6 — Đọc một câu chuyện tham chiếu

Trong một tình huống nhỏ độc lập với hồ sơ A, B, C, một đơn vị nói: “Sau triển khai, thời gian duyệt giảm 60%”. Họ chưa cung cấp định nghĩa thời gian, tập phiếu hoặc dữ liệu trước và sau.

Hãy viết năm câu hỏi kiểm chứng và một câu kết luận về mức độ có thể sử dụng tuyên bố này trong hồ sơ quyết định.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

Một phương án trả lời có thể gồm:

| Câu hỏi | Phương pháp | Bằng chứng | Người xác nhận |
|---|---|---|---|
| Phiếu thiếu chứng từ có bị tạo cấp duyệt không? | Chạy tình huống và xem dấu vết | Đầu vào, trạng thái, lịch sử chọn cấp | Chủ quy trình và BA |
| Có phân biệt chưa bắt đầu với thiếu mốc bắt đầu không? | Xuất dữ liệu mẫu và đối chiếu giao diện | Bộ trường, mã phiếu, mốc chốt, kết quả đối chiếu | Chủ dữ liệu và vận hành |
| Báo giá ba năm có gồm tích hợp và kết thúc sử dụng không? | Làm rõ cùng phạm vi | Bảng cấu phần giá và giả định | Mua sắm, tài chính và kỹ thuật |
| Dự án tham chiếu phải chuẩn bị dữ liệu và người dùng thế nào? | Phỏng vấn đầu mối được phép | Ghi chép bối cảnh, trở ngại và điều có thể kiểm tra | BA và đại diện triển khai |

Điểm cần đạt là mỗi câu hỏi dẫn đến bằng chứng có thể sử dụng, không chỉ một câu trả lời có hoặc không.

### Bài tập 2

- T01: số tiền không hợp lệ; dừng ở kiểm tra số tiền, không chọn cấp. Thiếu chứng từ không làm thay đổi thứ tự kiểm tra.
- T02: số tiền không phải số nguyên; từ chối, không làm tròn và không chọn cấp.
- T03: số tiền hợp lệ nhưng thiếu chứng từ; trả lại bổ sung, chưa chọn hoặc tạo cấp duyệt.
- T04: đủ điều kiện; chọn trưởng bộ phận.
- T05: đủ điều kiện; chọn giám đốc vì đúng ngưỡng 20 triệu đồng.

Bằng chứng cần có là dữ liệu đầu vào, trạng thái và dấu vết chọn cấp. Với T03, một cấp duyệt cuối cùng đang trống có thể do hệ thống đã chọn rồi xóa khi trả lại. Phải kiểm tra thứ tự sự kiện hoặc dữ liệu đủ chứng minh việc chọn cấp chưa xảy ra trước bước bổ sung.

### Bài tập 3

A và C đủ điều kiện để chấm điểm theo hồ sơ hiện có. B bị loại khỏi vòng chấm điểm hiện tại vì G1 chưa được chứng minh. Ghi rõ các tình huống và dấu vết còn thiếu, thay vì khẳng định B chắc chắn không có năng lực.

Giá thấp hoặc lời hứa bổ sung không thay thế bằng chứng bắt buộc. Nếu có vòng bổ sung theo quy tắc chung đã thống nhất, B được kiểm tra lại G1 trong thời hạn tương ứng. Chỉ sau khi đủ điều kiện mới được chấm trong vòng đánh giá được xác định; không tự coi việc hẹn thử là đã đạt.

### Bài tập 4

Tổng trọng số mới vẫn bằng 100: 20 + 15 + 10 + 15 + 30 + 10.

| Tiêu chí | Trọng số mới | A | C |
|---|---:|---:|---:|
| K1 | 20 | 16 | 12 |
| K2 | 15 | 12 | 12 |
| K3 | 10 | 6 | 10 |
| K4 | 15 | 12 | 12 |
| K5 | 30 | 30 | 24 |
| K6 | 10 | 6 | 10 |
| **Tổng** | **100** | **82** | **80** |

A đứng trước C 2 điểm trong kịch bản tăng ưu tiên chi phí. C vẫn mạnh hơn ở các phép thử tích hợp mở rộng và kinh nghiệm đã đối chiếu; A vẫn có chi phí mô hình thấp hơn và lịch kế hoạch ngắn hơn. Không có bằng chứng mới nào về hiệu quả triển khai thực tế được tạo ra chỉ bằng việc đổi trọng số.

Kết quả cho thấy lựa chọn phụ thuộc vào ưu tiên của tổ chức. Cần trình bày cả kịch bản gốc và kịch bản thay đổi, người yêu cầu thay đổi và lý do. Không đổi trọng số một cách âm thầm để làm một ứng viên thắng.

### Bài tập 5

Phiếu đủ điều kiện đã được giao lần đầu là M01, M02, M03 và M05: tổng 4 phiếu. M02 có số tiền 20 triệu đồng nên cần giám đốc, nhưng lần đầu bị giao trưởng bộ phận. Đây là 1 phiếu sai cấp; sửa lúc 09:08 không xóa lỗi ban đầu.

**Tỷ lệ sai cấp = 1/4 = 25%.**

Thời gian chờ tính được cho phiếu đủ điều kiện:

| Phiếu | Phép tính | Thời gian chờ |
|---|---|---:|
| M01 | 09:12 − 09:00 | 12 phút |
| M02 | 09:20 − 09:05 | 15 phút |

Trung bình của **hai phiếu đủ điều kiện có đủ mốc** là (12 + 15)/2 = **13,5 phút**. Không dùng mốc sửa cấp 09:08 để làm lại điểm bắt đầu chờ của M02.

M03 là 1 phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ tại 10:00 là 50 phút. M05 là 1 phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc thời gian; không xếp M05 thành chưa bắt đầu và không gán chờ bằng 0.

M04 có số tiền 0 nên không đủ điều kiện. Việc giao vào hàng duyệt và bắt đầu xử lý là lỗi kiểm soát đầu vào cần báo riêng. M04 không thuộc mẫu số sai cấp hoặc nhóm chờ của phiếu đủ điều kiện ở trên. Có thể thấy khoảng 10 phút trong nhật ký của M04, nhưng không trộn nó vào trung bình đang công bố.

Trung bình 13,5 phút chỉ mô tả hai phiếu tính được. Nó không đại diện đầy đủ cho bốn phiếu đủ điều kiện vì còn một phiếu đang chờ 50 phút và một phiếu thiếu dữ liệu. Mẫu nhỏ này cũng không cho phép kết luận mức cải thiện hoặc tác động của bất kỳ nhà cung cấp nào.

### Bài tập 6

Năm câu hỏi phù hợp có thể là:

1. “Thời gian duyệt” bắt đầu và kết thúc ở sự kiện nào; có phải thời gian chờ không?
2. Tập phiếu trước và sau gồm những phiếu nào, trong khoảng nhận và mốc chốt nào, có bao nhiêu mã phiếu duy nhất?
3. Phiếu chưa bắt đầu, chưa hoàn tất hoặc thiếu dấu thời gian được xử lý trong thống kê ra sao?
4. Có thay đổi đồng thời về khối lượng, độ phức tạp, nhân sự, chính sách hoặc chất lượng dữ liệu không?
5. Có thể cung cấp số đo gốc hoặc phương pháp tổng hợp đủ để kiểm tra phép tính giảm 60% và phạm vi áp dụng không?

Kết luận phù hợp: đây là tuyên bố cần kiểm chứng; chưa dùng làm bằng chứng định lượng về mức cải thiện có thể đạt ở tổ chức đang khảo sát. Có thể ghi nhận như một đầu mối để hỏi tiếp, kèm giới hạn rõ ràng.

## 18. Sản phẩm thực hành cần lưu lại

Kết quả của hoạt động khảo sát nên đủ để một người không tham dự các buổi trao đổi hiểu vì sao nhóm đưa ra kiến nghị. Bộ hồ sơ tối thiểu có bản định hướng, kế hoạch khảo sát, sổ bằng chứng, kết quả sàng lọc ba hồ sơ, bảng điểm hai ứng viên đủ điều kiện, mô hình chi phí và danh sách việc cần xác minh tiếp.

Trong hồ sơ này, luôn giữ liên kết từ nhu cầu đến yêu cầu, từ yêu cầu đến phép thử, từ phép thử đến bằng chứng và từ bằng chứng đến kết luận. Điều còn chưa biết cần được ghi thành câu hỏi hoặc rủi ro có người xử lý. Chỉ khi đó kết quả khảo sát mới hỗ trợ được lựa chọn giải pháp, đặc tả, nghiệm thu và đánh giá giá trị sau thay đổi.
