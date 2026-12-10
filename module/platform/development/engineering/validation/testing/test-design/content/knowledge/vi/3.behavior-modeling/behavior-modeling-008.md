# Xác định giả định, giới hạn và phần hành vi chưa được mô hình hóa

## Mục tiêu và phạm vi

Mô hình hành vi mô tả cách một hệ thống phản ứng với đầu vào, sự kiện và thay đổi trạng thái trong những điều kiện nhất định. Mô hình luôn là một cách biểu diễn có chọn lọc: nó tập trung vào những hành vi cần thiết để hiểu yêu cầu và thiết kế kiểm thử, đồng thời có thể bỏ qua chi tiết không ảnh hưởng đến mục tiêu đang xét. Vì vậy, một mô hình chỉ hữu ích khi người đọc hiểu rõ những gì mô hình giả định, giới hạn áp dụng của nó và những hành vi chưa được mô tả.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, việc xác định giả định, giới hạn và phần hành vi chưa được mô hình hóa giúp chuyển mô hình thành test condition và test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng. Nếu các điểm này bị ẩn, nhóm có thể thiết kế test dựa trên điều chưa được xác nhận, bỏ sót nhánh quan trọng hoặc hiểu nhầm rằng mô hình đã bao phủ toàn bộ sản phẩm.

Sau bài học, người học có thể:

- Phân biệt giả định, giới hạn, phụ thuộc và hành vi chưa được mô hình hóa.
- Xác định ranh giới của mô hình theo tác nhân, sự kiện, trạng thái, dữ liệu, thời gian và hệ thống bên ngoài.
- Ghi nhận giả định cùng căn cứ, mức tin cậy, người xác nhận và cách kiểm chứng.
- Phát hiện hành vi chưa được mô tả qua các tình huống lỗi, chuyển trạng thái, đồng thời và tương tác bên ngoài.
- Đánh giá tác động của điểm chưa rõ đối với rủi ro và độ bao phủ kiểm thử.
- Chuyển các giả định, giới hạn và khoảng trống thành câu hỏi, điều kiện kiểm thử và liên kết truy vết.

## 1. Vì sao cần làm rõ những gì mô hình chưa nói đến?

Một mô hình hành vi là một bản trừu tượng hóa của hệ thống. Nó thường mô tả các tác nhân, sự kiện, điều kiện, trạng thái và kết quả quan trọng đối với một mục tiêu. Không mô hình nào có thể thể hiện mọi chi tiết triển khai, mọi dữ liệu có thể xuất hiện và mọi cách người dùng tương tác.

Ví dụ, mô hình đơn hàng có thể mô tả luồng cơ bản:

1. Khách hàng tạo đơn hàng.
2. Hệ thống chuyển đơn sang trạng thái chờ thanh toán.
3. Cổng thanh toán xác nhận giao dịch.
4. Hệ thống chuyển đơn sang trạng thái đã thanh toán.
5. Đơn hàng được chuyển sang xử lý giao hàng.

Luồng này giúp hiểu đường đi thành công, nhưng chưa trả lời những câu hỏi như:

- Nếu cổng thanh toán không phản hồi thì đơn hàng ở trạng thái nào?
- Nếu thông báo thanh toán được gửi hai lần thì hệ thống xử lý ra sao?
- Nếu khách hàng hủy đơn cùng lúc với lúc cổng thanh toán xác nhận thành công thì kết quả nào được ưu tiên?
- Nếu số tiền trong thông báo khác số tiền của đơn hàng thì hệ thống có chấp nhận không?
- Nếu một mã trạng thái mới xuất hiện từ nhà cung cấp thì hệ thống xử lý thế nào?

Nếu nhóm mặc nhiên giả định các tình huống này không xảy ra, test suite có thể bỏ qua rủi ro đáng kể. Nếu nhóm coi mọi tình huống chưa mô tả là lỗi đã được xác định, họ có thể tạo ra kỳ vọng không có căn cứ. Cách làm phù hợp là ghi nhận rõ điểm đã biết, điểm đang giả định, giới hạn được xác nhận và phần còn cần quyết định.

Việc làm rõ này phục vụ ba mục tiêu:

- **Tính đúng đắn:** test case phản ánh yêu cầu và quy tắc đã được xác nhận.
- **Tính đầy đủ có chủ đích:** nhóm biết những nhánh nào đã được xem xét, nhánh nào bị loại khỏi phạm vi và lý do.
- **Khả năng truy vết:** khi giả định hoặc giới hạn thay đổi, nhóm xác định được mô hình và test case chịu ảnh hưởng.

## 2. Phân biệt giả định, giới hạn, phụ thuộc và hành vi chưa được mô hình hóa

Các khái niệm này thường xuất hiện cùng nhau nhưng không có cùng ý nghĩa.

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|---|
| Giả định (assumption) | Điều tạm được xem là đúng để xây dựng mô hình hoặc tiếp tục phân tích, nhưng cần căn cứ hoặc xác nhận. | Ta đang coi điều gì là đúng dù chưa có bằng chứng đầy đủ? | Giả định cổng thanh toán sẽ gửi thông báo cuối cùng cho mọi giao dịch. |
| Giới hạn (limitation / boundary) | Ranh giới về phạm vi, điều kiện vận hành, dữ liệu, thời gian hoặc khả năng mà mô hình hoặc hệ thống được xét áp dụng. | Mô hình đúng trong phạm vi nào và dừng ở đâu? | Mô hình chỉ xét thanh toán bằng một nhà cung cấp trong phiên bản hiện tại. |
| Phụ thuộc (dependency) | Thành phần, dịch vụ, dữ liệu hoặc bên liên quan mà hành vi đang xét cần tương tác. | Hành vi phụ thuộc vào ai hoặc điều gì? | Trạng thái thanh toán phụ thuộc vào phản hồi từ cổng thanh toán. |
| Hành vi chưa được mô hình hóa (unmodeled behavior) | Một sự kiện, điều kiện, trạng thái, chuyển tiếp hoặc kết quả chưa được mô tả đủ trong mô hình hiện tại. | Còn điều gì có thể xảy ra mà mô hình chưa giải thích? | Chưa mô tả việc nhận thông báo thanh toán trùng sau khi đơn đã hủy. |
| Quyết định nghiệp vụ (business decision) | Quy tắc đã được người có thẩm quyền chọn và cần được phản ánh vào mô hình. | Tổ chức đã quyết định hệ thống phải hành xử thế nào? | Khi đơn đã hủy, thông báo thanh toán đến muộn phải được đưa vào quy trình đối soát. |

Một giới hạn có thể là quyết định phạm vi có chủ ý. Ví dụ, nhóm chỉ mô hình hóa luồng đặt hàng trên web, chưa xét luồng đặt hàng qua ứng dụng di động. Đây là giới hạn của mô hình hiện tại, không nhất thiết là thiếu sót.

Ngược lại, nếu yêu cầu nói hệ thống hỗ trợ cả web và di động nhưng mô hình chỉ mô tả web, đây là khoảng trống cần xử lý. Nếu chưa biết sản phẩm có hỗ trợ di động hay không, đó là điểm chưa rõ cần xác nhận.

Giả định cũng không đồng nghĩa với sự thật. Một giả định có thể hợp lý nhưng vẫn sai. Do đó, cần ghi nguồn, mức tin cậy và cách kiểm chứng. Khi một giả định được xác nhận, nên chuyển nó thành quy tắc, yêu cầu hoặc phụ thuộc đã được thống nhất; không để nó mãi ở trạng thái giả định trong tài liệu.

## 3. Xác định ranh giới của mô hình hành vi

Trước khi tìm các khoảng trống, cần xác định mô hình đang mô tả hệ thống nào, cho mục tiêu nào và trong điều kiện nào. Ranh giới càng rõ thì việc đánh giá phần nằm ngoài mô hình càng chính xác.

### 3.1. Ranh giới hệ thống và tác nhân

Xác định:

- Thành phần nào thuộc hệ thống đang kiểm thử?
- Thành phần nào là hệ thống bên ngoài?
- Ai khởi tạo hành động?
- Ai hoặc thành phần nào có thể phát sự kiện đến hệ thống?
- Thành phần nào chịu trách nhiệm quyết định kết quả?

Ví dụ, khi mô hình hóa thanh toán, ứng dụng bán hàng có thể là hệ thống đang xét; cổng thanh toán là hệ thống bên ngoài; khách hàng và nhân viên vận hành là tác nhân. Cần chỉ rõ ranh giới để biết phản hồi nào là đầu vào từ bên ngoài và hành vi nào do hệ thống đang kiểm thử kiểm soát.

### 3.2. Ranh giới chức năng

Liệt kê các chức năng được mô hình hóa và những chức năng không thuộc mục tiêu hiện tại. Cần xác định rõ các luồng chính, luồng thay thế và luồng ngoại lệ có nằm trong phạm vi hay không.

Ví dụ, mô hình “thanh toán đơn hàng” có thể bao gồm tạo yêu cầu, nhận kết quả, cập nhật trạng thái và xử lý thông báo lặp. Quy trình hoàn tiền có thể là một mô hình riêng. Nếu hoàn tiền có ảnh hưởng đến trạng thái đơn hàng đang xét, cần ít nhất mô tả điểm giao tiếp hoặc ghi rõ phụ thuộc đó nằm ngoài phạm vi.

### 3.3. Ranh giới dữ liệu và đầu vào

Xác định miền dữ liệu được hỗ trợ:

- Kiểu và định dạng dữ liệu.
- Giá trị nhỏ nhất, lớn nhất và giá trị đặc biệt.
- Trường bắt buộc, tùy chọn và trường được tính tự động.
- Mức độ chính xác, quy tắc làm tròn và đơn vị đo.
- Dữ liệu thiếu, sai kiểu, không nhất quán hoặc đã lỗi thời.
- Quy tắc về dữ liệu trùng và định danh.

Ví dụ, nếu mô hình chỉ xét số tiền nguyên theo đơn vị đồng, cần ghi rõ cách xử lý số thập phân, số âm, giá trị vượt giới hạn và đơn vị tiền tệ khác. Nếu chưa có quy định, không tự chọn một hành vi rồi coi đó là yêu cầu.

### 3.4. Ranh giới thời gian

Mô hình có thể bỏ qua hoặc đơn giản hóa thời gian, nhưng cần nói rõ khi thời gian ảnh hưởng đến kết quả.

Các yếu tố thường cần xem xét:

- Hạn dùng của mã, phiên hoặc yêu cầu.
- Thời gian chờ phản hồi.
- Sự kiện đến trễ hoặc sai thứ tự.
- Thời hạn giữ chỗ tài nguyên.
- Thời gian thử lại và khoảng cách giữa các lần thử.
- Múi giờ, thời điểm chuyển ngày và thay đổi giờ theo lịch.
- Trạng thái cuối cùng của xử lý bất đồng bộ.

Ví dụ, nếu một đơn chờ thanh toán trong một khoảng thời gian nhất định rồi tự hủy, mô hình phải thể hiện sự kiện hết hạn và kết quả giải phóng tài nguyên. Chỉ mô tả hành động hủy do người dùng sẽ bỏ sót một tác nhân thời gian quan trọng.

### 3.5. Ranh giới về tải và đồng thời

Một mô hình đơn giản có thể giả định mỗi thao tác diễn ra tuần tự. Giả định này không phù hợp với những chức năng có cập nhật tài nguyên dùng chung, như tồn kho, số dư, hạn mức hoặc đặt chỗ.

Cần làm rõ:

- Có thể có bao nhiêu yêu cầu đồng thời?
- Hai thao tác có thể cùng thay đổi một đối tượng không?
- Hệ thống khóa, từ chối, xếp hàng hay xử lý xung đột theo cách nào?
- Kết quả có phụ thuộc thứ tự sự kiện không?
- Có bảo đảm chống xử lý lặp không?

Nếu các câu hỏi này chưa được trả lời, ghi nhận đó là khoảng trống hoặc giả định cần xác nhận. Không nên dùng mô hình tuần tự để kết luận rằng hành vi đồng thời đã được kiểm tra.

### 3.6. Ranh giới môi trường và vận hành

Hành vi có thể khác nhau theo cấu hình, môi trường triển khai, quyền truy cập, phiên bản dịch vụ hoặc điều kiện mạng. Cần ghi rõ mô hình áp dụng cho môi trường nào và phụ thuộc nào được mô phỏng.

Ví dụ, test tích hợp có thể dùng môi trường giả lập cổng thanh toán. Kết quả trong môi trường giả lập không tự động chứng minh hành vi tương thích với nhà cung cấp thật. Cần xác định hợp đồng nào đã được xác minh và phần nào vẫn cần kiểm tra ở môi trường thực.

## 4. Nhận diện và quản lý giả định

Giả định thường xuất hiện khi yêu cầu thiếu chi tiết, phụ thuộc chưa sẵn sàng hoặc nhóm cần đơn giản hóa mô hình để tiếp tục. Ghi nhận giả định là cách làm rõ mức độ chắc chắn của mô hình.

### 4.1. Nguồn phát hiện giả định

Có thể tìm giả định từ các nguồn sau:

- **Yêu cầu và tiêu chí chấp nhận:** từ ngữ như “nhanh”, “hợp lệ”, “thông thường”, “tự động” có thể che giấu điều kiện chưa được định nghĩa.
- **Quy tắc nghiệp vụ:** chính sách có ngoại lệ, thời hạn, vai trò hoặc thứ tự ưu tiên chưa được nêu.
- **Trao đổi với bên liên quan:** người dùng, chủ sản phẩm, vận hành, hỗ trợ và nhóm phát triển có thể hiểu khác nhau về cùng một quy trình.
- **Dữ liệu thực tế:** dữ liệu lịch sử có thể cho thấy giá trị bất thường hoặc trường hợp ít gặp chưa có trong mô tả.
- **Hợp đồng tích hợp:** tài liệu API có thể chưa nói rõ timeout, retry, sự kiện trùng hoặc mã trạng thái không nhận diện.
- **Mô hình hiện tại:** một nhánh không có điều kiện, một trạng thái không có lối thoát hoặc một sự kiện chưa có kết quả có thể cho thấy nhóm đang dựa trên giả định ngầm.

### 4.2. Cách đặt câu hỏi để lộ giả định

Với mỗi bước trong mô hình, hãy hỏi:

- Điều kiện nào khiến bước này được thực hiện?
- Có trường hợp nào bước này không thể hoàn tất không?
- Ai có quyền thực hiện hoặc hủy hành động?
- Nếu dữ liệu thiếu, sai hoặc thay đổi giữa chừng thì sao?
- Nếu cùng sự kiện xảy ra hai lần thì kết quả thế nào?
- Nếu sự kiện đến muộn hoặc sai thứ tự thì sao?
- Có giới hạn số lần thử, số lượng, thời gian hoặc dung lượng không?
- Có khác biệt theo vai trò, khu vực, cấu hình hoặc loại tài khoản không?
- Kết quả nào được xem là thành công và nguồn nào xác nhận kết quả đó?

Không nhất thiết mọi câu hỏi đều cần được giải quyết ngay. Cần ghi nhận câu trả lời hiện có, người chịu trách nhiệm xác nhận và tác động nếu câu trả lời thay đổi.

### 4.3. Sổ đăng ký giả định

Dùng một bảng tập trung để tránh giả định nằm rải rác trong ghi chú hoặc trao đổi miệng.

| Trường | Nội dung |
|---|---|
| Assumption ID | Mã duy nhất, ví dụ ASM-PAY-01. |
| Phát biểu | Điều đang được tạm xem là đúng, viết thành câu có thể xác nhận. |
| Phạm vi | Chức năng, mô hình, tác nhân hoặc môi trường bị ảnh hưởng. |
| Căn cứ | Tài liệu, quan sát, dữ liệu hoặc trao đổi làm cơ sở. |
| Mức tin cậy | Cao, trung bình hoặc thấp, kèm lý do. |
| Người xác nhận | Vai trò hoặc nhóm có thẩm quyền xác nhận. |
| Cách kiểm chứng | Câu hỏi, thử nghiệm, đối chiếu tài liệu hoặc quan sát cần thực hiện. |
| Hạn xác nhận | Thời điểm cần có quyết định nếu ảnh hưởng đến tiến độ. |
| Tác động nếu sai | Mô hình, test case, dữ liệu hoặc rủi ro sẽ thay đổi ra sao. |
| Trạng thái | Chưa xác nhận, đã xác nhận, bị bác bỏ, thay thế hoặc hết hiệu lực. |

Một giả định nên có một phát biểu rõ ràng. Tránh ghi “cổng thanh toán hoạt động bình thường” vì không thể biết điều gì được coi là bình thường. Có thể viết cụ thể hơn: “Trong mô hình luồng thành công, cổng thanh toán phản hồi một kết quả cuối cùng cho mỗi yêu cầu trong thời hạn được cấu hình.” Sau đó xác nhận thời hạn, các ngoại lệ và cơ chế xử lý khi không có phản hồi.

### 4.4. Đánh giá mức độ ưu tiên của giả định

Không phải giả định nào cũng cần xác nhận ngay. Ưu tiên dựa trên:

- Mức độ ảnh hưởng đến hành vi chính.
- Khả năng giả định sai.
- Mức độ khó phát hiện hậu quả khi lỗi xuất hiện.
- Số lượng mô hình và test case phụ thuộc.
- Chi phí sửa đổi nếu phát hiện muộn.

Có thể dùng thang điểm đơn giản:

\[
Risk = Likelihood \times Impact
\]

Thang điểm phải được nhóm thống nhất và dùng nhất quán. Điểm số hỗ trợ sắp xếp ưu tiên; nó không thay thế đánh giá chuyên môn. Một giả định có khả năng sai thấp nhưng tác động rất lớn, chẳng hạn giả định về tính duy nhất của giao dịch thanh toán, vẫn có thể cần xác nhận sớm.

### 4.5. Xử lý khi giả định bị bác bỏ

Khi giả định không đúng, thực hiện các bước:

1. Xác định giả định và bằng chứng mới.
2. Xác định phần mô hình dựa trên giả định đó.
3. Cập nhật trạng thái, sự kiện, điều kiện hoặc kết quả bị ảnh hưởng.
4. Tìm các test condition và test case liên quan qua mã truy vết.
5. Bổ sung trường hợp mới cho hành vi vừa được làm rõ.
6. Rà soát các kết luận về độ bao phủ và rủi ro.
7. Ghi nhận quyết định và phiên bản mô hình mới.

Không chỉ sửa một câu trong tài liệu. Một giả định về sự kiện thanh toán chỉ xuất hiện một lần có thể ảnh hưởng đến xử lý lặp, trạng thái đơn hàng, đối soát và hoàn tiền.

## 5. Nhận diện giới hạn của mô hình

Giới hạn cho biết mô hình được dùng trong điều kiện nào. Cần phân biệt giới hạn có chủ ý với hạn chế do thiếu thông tin hoặc năng lực mô hình.

### 5.1. Giới hạn phạm vi

Ví dụ:

- Chỉ xét luồng khách hàng cá nhân.
- Chỉ mô hình hóa thanh toán trực tuyến.
- Chưa bao gồm quy trình hoàn tiền.
- Chỉ xét một nhà cung cấp tích hợp.
- Chỉ xét vai trò khách hàng, chưa xét thao tác của nhân viên hỗ trợ.

Mỗi giới hạn cần nêu lý do, người chấp thuận và cách xử lý nếu phạm vi thay đổi. Nếu chức năng bị loại khỏi phạm vi vẫn có thể ảnh hưởng đến kết quả đang kiểm thử, cần mô hình hóa điểm giao tiếp hoặc ghi rõ rủi ro phụ thuộc.

### 5.2. Giới hạn dữ liệu

Ví dụ:

- Chỉ xét số tiền trong một miền giá trị được đặc tả.
- Chỉ hỗ trợ một số định dạng địa chỉ.
- Chưa xét dữ liệu lịch sử được nhập từ hệ thống cũ.
- Mô hình giả định mã định danh không bị tái sử dụng.

Cần ghi rõ giá trị biên, kiểu dữ liệu và nguồn xác nhận. Nếu giới hạn chưa có trong yêu cầu, không tự đặt giới hạn rồi biến nó thành tiêu chí từ chối.

### 5.3. Giới hạn thời gian và tải

Ví dụ:

- Mô hình chỉ thể hiện luồng xử lý trong thời hạn phản hồi đã thống nhất.
- Chưa xét thay đổi múi giờ hoặc sự kiện đúng vào thời điểm hết hạn.
- Mô hình tuần tự chưa thể hiện tranh chấp giữa nhiều yêu cầu.
- Chưa mô tả hành vi khi hàng đợi xử lý bị tồn đọng.

Những giới hạn này thường có ảnh hưởng đến tính đúng đắn, không chỉ hiệu năng. Một sự kiện đến sau thời điểm hết hạn có thể làm thay đổi trạng thái nghiệp vụ; hai yêu cầu đồng thời có thể khiến tài nguyên bị cấp phát vượt mức.

### 5.4. Giới hạn do trừu tượng hóa

Mô hình có thể bỏ qua chi tiết không cần thiết cho câu hỏi đang xét. Ví dụ, mô hình trạng thái đơn hàng chỉ thể hiện trạng thái nghiệp vụ, không mô tả từng câu lệnh trong cơ sở dữ liệu hoặc từng lần gọi nội bộ.

Đây là giới hạn hợp lý nếu chi tiết bị bỏ qua không ảnh hưởng đến hành vi quan sát được cần kiểm tra. Nếu một chi tiết có thể làm thay đổi kết quả, thời gian, bảo mật hoặc khả năng phục hồi, nó cần được đưa vào mô hình ở mức phù hợp hoặc được kiểm tra bằng mô hình khác.

### 5.5. Ghi nhận giới hạn và quyết định loại trừ

Có thể dùng bảng:

| Trường | Nội dung |
|---|---|
| Limitation ID | Mã duy nhất, ví dụ LIM-ORD-01. |
| Phát biểu | Mô hình không bao gồm hoặc chỉ áp dụng trong điều kiện nào. |
| Lý do | Vì sao giới hạn này được chấp nhận. |
| Phạm vi bị ảnh hưởng | Tính năng, tác nhân, dữ liệu, môi trường hoặc loại kiểm thử. |
| Người chấp thuận | Vai trò có thẩm quyền chấp thuận giới hạn. |
| Rủi ro còn lại | Điều gì vẫn có thể xảy ra ngoài phạm vi. |
| Điều kiện xem xét lại | Sự kiện hoặc thay đổi khiến cần mở rộng mô hình. |

Không ghi một chức năng là “ngoài phạm vi” nếu chưa có người có thẩm quyền chấp thuận và chưa đánh giá tác động. Một chức năng bị loại khỏi mô hình hiện tại vẫn có thể là yêu cầu phải kiểm tra ở cấp độ khác.

## 6. Tìm phần hành vi chưa được mô hình hóa

Khoảng trống hành vi thường xuất hiện ở những nơi mô hình chỉ mô tả luồng chính hoặc giả định mọi thành phần đều hoạt động đúng. Có thể rà soát theo các nhóm dưới đây.

### 6.1. Đầu vào không hợp lệ và dữ liệu bất thường

Kiểm tra xem mô hình có mô tả:

- Trường bắt buộc bị thiếu.
- Giá trị sai kiểu, sai định dạng hoặc ngoài miền.
- Giá trị ở đúng biên và ngay ngoài biên.
- Ký tự đặc biệt, khoảng trắng, Unicode hoặc dữ liệu rất dài.
- Dữ liệu trùng, lỗi thời hoặc không nhất quán.
- Dữ liệu được sửa giữa lúc đọc và lúc ghi.

### 6.2. Nhánh nghiệp vụ và quyền

Rà soát:

- Vai trò không có quyền thực hiện hành động.
- Tài khoản bị khóa hoặc hết hạn.
- Điều kiện nghiệp vụ cùng đúng hoặc cùng sai.
- Nhiều quy tắc xung đột và thứ tự ưu tiên.
- Đối tượng thuộc về người dùng khác.
- Thao tác được yêu cầu khi trạng thái không còn cho phép.

### 6.3. Chuyển trạng thái

Với từng trạng thái, hỏi:

- Có sự kiện nào chưa được liệt kê?
- Có trạng thái nào không có đường thoát?
- Có chuyển tiếp nào được cho phép nhưng chưa mô tả điều kiện?
- Có chuyển tiếp nào phải bị từ chối?
- Có thể quay lại trạng thái trước không?
- Khi một trạng thái kết thúc, sự kiện đến muộn được xử lý ra sao?

Một bảng trạng thái chỉ có các mũi tên thành công thường chưa đủ. Cần xác định cả hành vi khi nhận sự kiện không hợp lệ hoặc lặp.

### 6.4. Thời gian và xử lý bất đồng bộ

Tìm khoảng trống liên quan đến:

- Timeout và hết hạn.
- Thử lại tự động hoặc thủ công.
- Sự kiện đến trễ, sai thứ tự hoặc trùng.
- Tiến trình bị dừng giữa chừng.
- Hàng đợi bị chậm hoặc mất thông điệp.
- Hệ thống phục hồi sau gián đoạn.
- Trạng thái tạm thời và thời hạn hội tụ.

### 6.5. Đồng thời và tranh chấp tài nguyên

Xem xét hai hoặc nhiều tác nhân cùng thực hiện hành động trên một đối tượng:

- Hai người cùng đặt tài nguyên cuối cùng.
- Người dùng gửi hai yêu cầu cập nhật cùng lúc.
- Nhân viên hủy đơn trong khi hệ thống nhận xác nhận thanh toán.
- Một tiến trình thử lại trong khi yêu cầu đầu vẫn đang xử lý.

Mô hình cần thể hiện kết quả hợp lệ khi các sự kiện xảy ra gần nhau, hoặc ít nhất chỉ rõ rằng hành vi đó chưa được xác định.

### 6.6. Tích hợp và lỗi từ hệ thống bên ngoài

Kiểm tra:

- Phản hồi không hợp lệ hoặc không nhận diện.
- Mã lỗi mới từ nhà cung cấp.
- Dịch vụ không sẵn sàng hoặc phản hồi chậm.
- Dữ liệu gửi đi hoặc nhận về không đầy đủ.
- Chữ ký, xác thực hoặc định danh thông điệp không hợp lệ.
- Gửi thành công nhưng phản hồi bị mất.
- Một bên ghi nhận thành công trong khi bên kia chưa cập nhật.

### 6.7. Bảo mật, quyền riêng tư và khả năng sử dụng

Tìm các hành vi chưa được mô tả về:

- Truy cập trái quyền và thay đổi định danh đối tượng.
- Dữ liệu nhạy cảm trong thông báo lỗi, log hoặc phản hồi.
- Phiên hết hạn giữa quy trình.
- Người dùng cần công nghệ hỗ trợ.
- Khác biệt về ngôn ngữ, định dạng ngày giờ và đơn vị.
- Hành vi khôi phục khi người dùng nhập sai hoặc thao tác nhầm.

Không phải mô hình nào cũng cần mô tả chi tiết tất cả nhóm trên. Mức độ cần thiết phụ thuộc mục tiêu, rủi ro và phạm vi. Tuy nhiên, cần có căn cứ để quyết định nhóm nào được đưa vào, nhóm nào được loại trừ.

## 7. Kỹ thuật rà soát khoảng trống mô hình

Có thể kết hợp nhiều cách rà soát để phát hiện những hành vi bị bỏ sót.

### 7.1. Rà soát theo sự kiện

Liệt kê mọi sự kiện có thể tác động đến đối tượng, bao gồm sự kiện từ người dùng, hệ thống, thời gian và bên ngoài. Với mỗi sự kiện, xác định:

- Trạng thái nào có thể nhận sự kiện?
- Điều kiện nào phải đúng?
- Trạng thái nào được tạo ra?
- Có tác động dữ liệu hoặc thông báo nào?
- Nếu sự kiện không hợp lệ hoặc lặp thì sao?

### 7.2. Rà soát theo trạng thái

Với mỗi trạng thái trong mô hình, lập danh sách sự kiện được chấp nhận, bị từ chối và chưa rõ. Một trạng thái không có lối ra có thể là trạng thái kết thúc hợp lệ, nhưng cũng có thể là phần mô hình chưa hoàn chỉnh. Cần xác định rõ trường hợp nào đang áp dụng.

### 7.3. Rà soát theo điều kiện

Tách các điều kiện thành các câu hỏi có thể trả lời đúng hoặc sai. Nếu một điều kiện có nhiều ý như “người dùng hợp lệ và dữ liệu đúng và dịch vụ sẵn sàng”, hãy tách thành từng điều kiện độc lập. Điều này giúp phát hiện tổ hợp bị bỏ sót và hỗ trợ bảng quyết định.

### 7.4. Rà soát theo tác nhân và quyền

Liệt kê tác nhân, vai trò và quyền trên từng thao tác. Xác minh hành vi khi tác nhân không có quyền, quyền bị thu hồi trong phiên hoặc đối tượng không thuộc phạm vi được phép truy cập.

### 7.5. Rà soát theo luồng lỗi và phục hồi

Bắt đầu từ mỗi điểm có thể thất bại: trước khi ghi dữ liệu, sau khi ghi một phần, khi gọi dịch vụ ngoài, khi nhận phản hồi và khi phát sự kiện. Xác định trạng thái cuối cùng và cách hệ thống tiếp tục hoặc bù trừ.

### 7.6. Rà soát đối kháng và thăm dò

Dùng kinh nghiệm để đặt câu hỏi “điều gì xảy ra nếu…?”. Thử các thao tác lặp, dữ liệu bất thường, thay đổi thứ tự sự kiện, mất kết nối, thao tác đồng thời và giá trị sát giới hạn. Các phát hiện cần được ghi lại để có thể tái hiện và chuyển thành test case.

### 7.7. Đối chiếu mô hình với nguồn yêu cầu

Đối chiếu từng trạng thái, sự kiện, điều kiện và kết quả với yêu cầu, tiêu chí chấp nhận, quy tắc nghiệp vụ và hợp đồng tích hợp. Nếu mô hình có hành vi không có nguồn, cần xác định đó là giả định, quyết định thiết kế hay phần cần xác nhận.

## 8. Ví dụ thực hành: mô hình thanh toán đơn hàng

Giả sử mô hình hóa một quy trình thanh toán đơn hàng có các trạng thái:

- **CREATED:** đơn đã được tạo.
- **PENDING_PAYMENT:** đang chờ thanh toán.
- **PAID:** đã xác nhận thanh toán.
- **CANCELLED:** đơn đã hủy.
- **PAYMENT_FAILED:** thanh toán thất bại theo quy tắc hiện hành.

Các trạng thái và quy tắc sau chỉ là ví dụ học tập. Dự án thực tế cần dùng trạng thái, chính sách và hợp đồng tích hợp đã được xác nhận.

### 8.1. Mô hình luồng cơ bản

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái mong đợi |
|---|---|---|---|
| CREATED | Xác nhận đơn | Đơn hợp lệ | PENDING_PAYMENT |
| PENDING_PAYMENT | Thanh toán thành công | Số tiền và giao dịch hợp lệ | PAID |
| PENDING_PAYMENT | Thanh toán thất bại | Kết quả thất bại được xác nhận | PAYMENT_FAILED |
| PENDING_PAYMENT | Khách hàng hủy | Chính sách cho phép hủy | CANCELLED |

Bảng này mô tả các chuyển tiếp chính, nhưng chưa đủ để làm căn cứ cho một bộ kiểm thử đầy đủ. Cần rà soát các giả định và hành vi chưa được mô tả.

### 8.2. Giả định cần ghi nhận

| ID | Giả định ban đầu | Cách kiểm chứng | Tác động nếu sai |
|---|---|---|---|
| ASM-PAY-01 | Mỗi yêu cầu thanh toán có một mã tham chiếu duy nhất. | Đối chiếu hợp đồng API và quy tắc định danh của nhà cung cấp. | Có thể ghép nhầm giao dịch hoặc tạo bản ghi trùng. |
| ASM-PAY-02 | Nhà cung cấp gửi thông báo kết quả cuối cùng. | Xác nhận tài liệu webhook, cơ chế truy vấn và tình huống không gửi thông báo. | Đơn có thể ở trạng thái chờ vô thời hạn. |
| ASM-PAY-03 | Thông báo được xác thực trước khi cập nhật đơn. | Xác nhận cơ chế chữ ký, token hoặc xác thực thông điệp. | Kẻ không có quyền có thể giả mạo kết quả thanh toán. |
| ASM-PAY-04 | Hệ thống có thể nhận thông báo trùng. | Xem hợp đồng retry và kiểm tra hành vi gửi lại. | Nếu giả định sai theo hướng không hỗ trợ chống lặp, có thể ghi nhận thanh toán nhiều lần. |

Các giả định trên không được tự động coi là đúng. Người phụ trách tích hợp hoặc nghiệp vụ cần xác nhận căn cứ trước khi dùng chúng làm kỳ vọng kiểm thử.

### 8.3. Giới hạn của mô hình

| ID | Giới hạn | Rủi ro còn lại / hướng xử lý |
|---|---|---|
| LIM-PAY-01 | Chỉ mô hình hóa một nhà cung cấp thanh toán. | Nhà cung cấp khác có thể có trạng thái và cơ chế retry khác; cần mô hình riêng khi mở rộng. |
| LIM-PAY-02 | Chưa mô tả chi tiết quy trình hoàn tiền. | Cần xác định điểm giao tiếp với trạng thái đơn hàng và mô hình hoàn tiền riêng. |
| LIM-PAY-03 | Mô hình luồng cơ bản chưa biểu diễn đồng thời. | Bổ sung kịch bản hủy và xác nhận thanh toán xảy ra gần như cùng lúc. |
| LIM-PAY-04 | Chưa xét mọi mã lỗi riêng của nhà cung cấp. | Cần ánh xạ mã lỗi đã biết và quy định cách xử lý mã chưa nhận diện. |

### 8.4. Khoảng trống hành vi được phát hiện

| ID | Hành vi chưa mô hình hóa | Câu hỏi cần xác nhận |
|---|---|---|
| GAP-PAY-01 | Thông báo thanh toán được gửi hai lần. | Hệ thống nhận diện trùng bằng mã nào và có tạo tác động lần hai không? |
| GAP-PAY-02 | Thông báo thành công đến sau khi đơn đã hủy. | Hệ thống từ chối, đối soát hay tạo quy trình hoàn tiền? |
| GAP-PAY-03 | Thông báo có số tiền khác đơn hàng. | Hệ thống từ chối, đánh dấu cần rà soát hay xử lý theo quy tắc khác? |
| GAP-PAY-04 | Nhà cung cấp không gửi thông báo. | Có tác vụ truy vấn trạng thái, thời hạn chờ và cơ chế cảnh báo không? |
| GAP-PAY-05 | Mã trạng thái mới chưa được nhận diện. | Hệ thống giữ trạng thái, từ chối hay ánh xạ sang trạng thái trung gian? |
| GAP-PAY-06 | Khách hàng hủy đúng lúc nhận thông báo thành công. | Quy tắc ưu tiên sự kiện và kết quả cuối cùng là gì? |

Khi các câu hỏi được trả lời, cập nhật mô hình và chuyển từng hành vi thành test condition. Nếu chưa có quyết định, giữ trạng thái chưa xác nhận và đánh giá rủi ro; không tự chọn kết quả thay cho chủ sở hữu nghiệp vụ.

### 8.5. Test case phát sinh từ khoảng trống

| Test case ID | Tình huống | Kết quả mong đợi cần được đặc tả |
|---|---|---|
| TC-PAY-021 | Gửi cùng một thông báo thanh toán thành công hai lần. | Chỉ có một tác động thanh toán được ghi nhận; trạng thái và số dư liên quan nhất quán theo hợp đồng chống lặp. |
| TC-PAY-022 | Thông báo thành công có số tiền khác số tiền phải trả. | Không tự động xác nhận thanh toán hợp lệ; kết quả theo quy tắc xử lý sai lệch đã phê duyệt. |
| TC-PAY-023 | Thông báo thành công đến sau khi đơn đã hủy. | Hệ thống xử lý theo quyết định nghiệp vụ đã xác nhận; không âm thầm chuyển trạng thái trái quy tắc. |
| TC-PAY-024 | Không nhận thông báo trong thời hạn dự kiến. | Hệ thống truy vấn hoặc cảnh báo theo cơ chế được quy định; không để giao dịch bị bỏ quên. |
| TC-PAY-025 | Nhận mã trạng thái không nhận diện. | Hệ thống xử lý an toàn, ghi nhận bằng chứng và không tự gán trạng thái thành công. |
| TC-PAY-026 | Sự kiện hủy và thanh toán thành công đến gần như đồng thời. | Kết quả cuối cùng tuân theo quy tắc ưu tiên và bảo toàn các bất biến đã xác định. |

Các kết quả trong cột cuối cần được hoàn thiện sau khi chủ sở hữu yêu cầu xác nhận chính sách. Việc ghi rõ “cần được đặc tả” ngăn nhóm kiểm thử biến một lựa chọn chưa được duyệt thành tiêu chí chấp nhận.

## 9. Chuyển giả định và khoảng trống thành kế hoạch kiểm thử

Sau khi rà soát, không nên chỉ giữ danh sách vấn đề. Mỗi điểm cần có cách xử lý và đường dẫn đến hoạt động kiểm thử.

Có thể phân loại kết quả rà soát thành bốn nhóm:

| Nhóm | Cách xử lý | Kết quả cần có |
|---|---|---|
| Đã xác nhận | Đưa vào mô hình và yêu cầu kiểm thử. | Điều kiện, chuyển tiếp và test case có kết quả mong đợi rõ ràng. |
| Chưa xác nhận nhưng có thể tiếp tục | Ghi sổ giả định, đánh giá rủi ro và người chịu trách nhiệm. | Giả định có trạng thái, hạn xác nhận và test tạm thời nếu phù hợp. |
| Bị bác bỏ | Loại giả định khỏi mô hình, cập nhật hành vi theo bằng chứng. | Phiên bản mô hình mới và test case chịu ảnh hưởng. |
| Ngoài phạm vi có phê duyệt | Ghi giới hạn, lý do và rủi ro còn lại. | Quyết định phạm vi có thể truy vết và điều kiện xem xét lại. |

### 9.1. Ma trận truy vết

Một ma trận có thể liên kết yêu cầu, phần tử mô hình, giả định, khoảng trống và test case:

| Nguồn / mã | Phần tử mô hình | Trạng thái làm rõ | Test condition / test case |
|---|---|---|---|
| REQ-PAY-01: Xác nhận thanh toán | Chuyển PENDING_PAYMENT sang PAID | Đã xác nhận | TC-PAY-001: thông báo hợp lệ |
| ASM-PAY-04: Thông báo có thể lặp | Sự kiện thanh toán lặp | Cần xác nhận cơ chế chống lặp | TC-PAY-021 |
| GAP-PAY-02: Thành công đến sau hủy | Chuyển tiếp từ CANCELLED khi nhận thanh toán | Chưa có quyết định | TC-PAY-023 |
| LIM-PAY-02: Hoàn tiền ngoài mô hình | Quy trình hoàn tiền | Đã chấp thuận loại trừ ở mô hình này | Liên kết mô hình hoàn tiền khi được xây dựng |

Ma trận phải phản ánh đúng trạng thái thực tế. Không đánh dấu một test case là đạt nếu hành vi mong đợi chưa được xác nhận. Có thể ghi test case đang chờ quyết định hoặc dùng để thu thập thông tin, nhưng phải phân biệt với kiểm thử xác nhận yêu cầu.

### 9.2. Đánh giá độ bao phủ mô hình

Không chỉ đếm số trạng thái hoặc số chuyển tiếp. Cần đánh giá theo các chiều:

- **Bao phủ trạng thái:** mọi trạng thái trong phạm vi đã được xem xét.
- **Bao phủ chuyển tiếp:** mọi chuyển tiếp hợp lệ và không hợp lệ quan trọng đã được xem xét.
- **Bao phủ sự kiện:** mọi nguồn sự kiện quan trọng đã được đưa vào mô hình.
- **Bao phủ điều kiện:** các điều kiện và tổ hợp có ảnh hưởng đến kết quả đã được phân tích.
- **Bao phủ ngoại lệ:** lỗi, timeout, retry, dữ liệu không hợp lệ và phục hồi đã được xem xét theo rủi ro.
- **Bao phủ giả định:** giả định quan trọng đã có căn cứ hoặc kế hoạch xác nhận.
- **Bao phủ giới hạn:** phần bị loại khỏi phạm vi đã được ghi nhận và có người chấp thuận.

Một mô hình có đủ mọi trạng thái vẫn có thể thiếu chuyển tiếp khi nhận sự kiện trùng. Một mô hình có đủ chuyển tiếp vẫn có thể thiếu hành vi khi dữ liệu sai định dạng. Do đó, cần kết hợp nhiều tiêu chí và dùng rủi ro để xác định mức kiểm tra phù hợp.

## 10. Quy trình thực hành rà soát mô hình

Có thể áp dụng quy trình sau cho một tính năng:

1. **Xác định mục tiêu và ranh giới:** nêu hệ thống, tác nhân, chức năng, môi trường và luồng nghiệp vụ được mô hình hóa.
2. **Lập danh sách sự kiện và trạng thái:** bao gồm sự kiện từ người dùng, hệ thống, thời gian và dịch vụ bên ngoài.
3. **Ghi giả định:** tách các điều chưa được chứng minh khỏi yêu cầu đã xác nhận; thêm nguồn, mức tin cậy và người xác nhận.
4. **Ghi giới hạn:** xác định dữ liệu, thời gian, tải, phạm vi chức năng và chi tiết được trừu tượng hóa.
5. **Rà soát khoảng trống:** kiểm tra đầu vào lỗi, quyền, chuyển trạng thái, timeout, retry, đồng thời, tích hợp và phục hồi.
6. **Đánh giá rủi ro:** ưu tiên điểm chưa rõ có tác động cao hoặc làm thay đổi nhiều test case.
7. **Làm rõ với người có thẩm quyền:** chuyển điểm chưa rõ thành câu hỏi có ngữ cảnh, ví dụ cụ thể và các lựa chọn cần quyết định.
8. **Cập nhật mô hình:** bổ sung hoặc điều chỉnh trạng thái, sự kiện, điều kiện và kết quả.
9. **Tạo test condition và test case:** liên kết với yêu cầu, giả định, giới hạn và rủi ro tương ứng.
10. **Rà soát lại truy vết:** bảo đảm mọi điểm quan trọng có trạng thái xử lý và test case hoặc quyết định loại trừ.

### 10.1. Cách viết câu hỏi làm rõ hiệu quả

Một câu hỏi tốt cần mô tả tình huống, điểm chưa rõ và tác động đến kết quả. Ví dụ:

- Chưa rõ: “Thanh toán lỗi thì sao?”
- Rõ hơn: “Khi cổng thanh toán đã ghi nhận giao dịch nhưng hệ thống không nhận được phản hồi do timeout, đơn hàng cần giữ trạng thái chờ để truy vấn lại hay chuyển sang trạng thái lỗi? Quy tắc này quyết định test case về timeout và retry.”

Câu hỏi thứ hai giúp người phụ trách hiểu tình huống cụ thể và đưa ra quyết định có thể chuyển thành mô hình cùng kết quả mong đợi.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Xem giả định là yêu cầu đã xác nhận. | Test case có thể áp đặt hành vi chưa được phê duyệt. | Gắn mã, nguồn, trạng thái và người xác nhận cho từng giả định. |
| Ghi giới hạn bằng một câu “không nằm trong phạm vi”. | Không biết lý do, rủi ro còn lại hoặc người chấp thuận. | Nêu rõ phạm vi, lý do, rủi ro và điều kiện xem xét lại. |
| Chỉ mô hình hóa luồng thành công. | Bỏ sót lỗi, timeout, retry và phục hồi. | Rà soát theo sự kiện, trạng thái và điểm có thể thất bại. |
| Coi phần chưa mô hình hóa là không thể xảy ra. | Tạo cảm giác bao phủ sai lệch và bỏ qua rủi ro. | Ghi khoảng trống, đánh giá tác động và quyết định cách xử lý. |
| Tự suy diễn kết quả cho yêu cầu mơ hồ. | Test case có kỳ vọng sai nguồn. | Đặt câu hỏi làm rõ hoặc ghi giả định tạm thời. |
| Chỉ đếm số lượng trạng thái để đánh giá độ bao phủ. | Bỏ sót chuyển tiếp, điều kiện và sự kiện bất thường. | Đánh giá thêm bao phủ chuyển tiếp, sự kiện, điều kiện và ngoại lệ. |
| Không cập nhật test case khi giả định thay đổi. | Mô hình và bộ kiểm thử trở nên không nhất quán. | Dùng mã truy vết để tìm các test condition và test case chịu ảnh hưởng. |
| Không ghi người chịu trách nhiệm xác nhận. | Điểm chưa rõ bị treo và không có người ra quyết định. | Gắn chủ sở hữu, thời hạn và trạng thái cho từng vấn đề. |

## 12. Danh sách rà soát trước khi bàn giao mô hình

Trước khi dùng mô hình làm cơ sở thiết kế test, hãy xác nhận:

- [ ] Mục tiêu, phạm vi và ranh giới hệ thống được mô tả rõ.
- [ ] Tác nhân và nguồn sự kiện quan trọng đã được xác định.
- [ ] Giả định được tách khỏi yêu cầu đã xác nhận.
- [ ] Mỗi giả định quan trọng có căn cứ, mức tin cậy và người xác nhận.
- [ ] Giới hạn của mô hình có lý do và rủi ro còn lại.
- [ ] Trạng thái, sự kiện, điều kiện và kết quả chính đã được rà soát.
- [ ] Đã xem xét đầu vào không hợp lệ, lỗi tích hợp và chuyển trạng thái không hợp lệ.
- [ ] Đã xem xét thời gian, timeout, retry và xử lý bất đồng bộ khi có liên quan.
- [ ] Đã xem xét sự kiện trùng, sai thứ tự và thao tác đồng thời theo mức rủi ro.
- [ ] Hành vi chưa được mô hình hóa có mã, trạng thái xử lý và người phụ trách.
- [ ] Mọi quyết định loại trừ khỏi phạm vi đều có căn cứ và người chấp thuận.
- [ ] Test condition và test case liên kết được với yêu cầu hoặc rủi ro nguồn.
- [ ] Độ bao phủ được đánh giá theo nhiều chiều, không chỉ theo số trạng thái.

## Kết luận

Mô hình hành vi chỉ có thể được sử dụng đáng tin cậy khi người đọc biết mô hình dựa trên giả định nào, áp dụng trong giới hạn nào và còn bỏ ngỏ những hành vi nào. Giả định cần được kiểm chứng; giới hạn cần có lý do và sự chấp thuận; hành vi chưa được mô hình hóa cần được ghi nhận, đánh giá rủi ro và làm rõ trước khi trở thành kỳ vọng kiểm thử.

Khi các điểm này được quản lý cùng ma trận truy vết, nhóm có thể xác định chính xác test case nào dựa trên yêu cầu đã xác nhận, test case nào cần quyết định bổ sung và rủi ro nào còn nằm ngoài phạm vi. Điều đó giúp mô hình hành vi trở thành cơ sở kiểm thử minh bạch, có thể cập nhật và có độ bao phủ phù hợp với rủi ro.

