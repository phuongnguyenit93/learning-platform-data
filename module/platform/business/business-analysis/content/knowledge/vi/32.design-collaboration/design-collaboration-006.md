# Đối chiếu thiết kế với yêu cầu và mục tiêu sử dụng

Một thiết kế có thể có đủ màn hình, đủ trường dữ liệu và những nút đã được yêu cầu nhưng vẫn khiến người dùng đi sai bước hoặc đưa ra quyết định từ thông tin không đầy đủ. Ngược lại, một nguyên mẫu trông khác hình dung ban đầu vẫn có thể đáp ứng nhu cầu nếu giữ đúng kết quả, quy tắc và điều kiện sử dụng đã được xác nhận.

Đối chiếu thiết kế là hoạt động kiểm tra có hệ thống: **thiết kế đang đề xuất có bao phủ yêu cầu, có mâu thuẫn với điều bắt buộc và có hỗ trợ người dùng hoàn thành công việc trong bối cảnh thực tế hay không**. BA thực hiện cùng người dùng đại diện, người thiết kế, kỹ thuật, kiểm thử và các vai trò liên quan. Đầu ra là những nhận định có căn cứ, các điểm cần xử lý và quyết định có phạm vi, không chỉ một danh sách “đã xem”.

Bài học thuộc chương **Phối hợp thiết kế** của BUSINESS_ANALYSIS. Nội dung kết nối mô hình quy trình, bảng quy tắc, đặc tả, dữ liệu và tiêu chí nghiệm thu. Những mã, mẫu thiết kế, người tham gia và bộ số liệu bổ sung dưới đây đều là **giả lập phục vụ học tập**; không đại diện cho hoạt động đánh giá, thử nghiệm hay phê duyệt đã diễn ra trong thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Chọn đúng yêu cầu, mục tiêu sử dụng và phiên bản làm cơ sở đối chiếu.
- Kiểm tra thiết kế theo hành trình, quy tắc, trạng thái, dữ liệu và trách nhiệm thay vì chỉ xem từng màn hình riêng lẻ.
- Dùng bảng truy vết để phát hiện thiếu, sai, mâu thuẫn và phần thêm chưa có căn cứ.
- Phân biệt bằng chứng từ tài liệu, nguyên mẫu, thử nghiệm người dùng và bản triển khai.
- Ghi phát hiện với tiêu chí, tác động, người xử lý và điều kiện kiểm chứng lại.
- Đọc chỉ số mà vẫn nhìn thấy nhóm chưa hoàn tất, lỗi đã sửa và dữ liệu thiếu.

## 2. Hai câu hỏi cần trả lời song song

### 2.1. Thiết kế có đáp ứng điều đã được yêu cầu không?

Đây là đối chiếu với cơ sở đã xác nhận: chức năng, quy tắc, dữ liệu, chất lượng và ràng buộc. Ví dụ, phiếu đúng 20.000.000 đồng phải chọn cấp giám đốc. Nếu thiết kế chọn trưởng bộ phận tại đúng ngưỡng, có thể chỉ ra sự không tương thích mà không cần chờ thử nghiệm hài lòng người dùng.

### 2.2. Người dùng có hoàn thành đúng công việc cần thiết không?

Một thiết kế có thể biểu diễn đúng quy tắc nhưng chưa hỗ trợ sử dụng. Thông báo chỉ ghi “không hợp lệ” khiến người lập không biết sửa số tiền hay bổ sung chứng từ. Người duyệt có thể nhìn thấy danh sách nhưng không tìm được phiếu thuộc trách nhiệm hoặc không biết đâu là phiếu chờ lâu.

Câu hỏi thứ hai cần tác vụ, người dùng và bối cảnh rõ ràng. “Dễ dùng” không phải một mục tiêu đủ cụ thể. Có thể mô tả người lập cần nhận biết nguyên nhân phiếu chưa đi tiếp, đến đúng bước bổ sung và gửi lại mà không tự chọn sai cấp. Cách kiểm chứng sẽ khác với chỉ đếm số trường hoặc số nút.

Hai câu hỏi không bù trừ cho nhau. Một giao diện được người thử thích vẫn không được chọn sai cấp bắt buộc. Một bảng quy tắc đúng cũng chưa chứng minh mọi người dùng thuộc phạm vi đều hoàn thành được tác vụ.

## 3. Chốt cơ sở đối chiếu trước khi xem thiết kế

Một phiên đánh giá khó có kết luận ổn định nếu mỗi người dùng một bản yêu cầu hoặc một định nghĩa khác nhau. BA cần nhận diện:

| Cơ sở | Thông tin cần có | Nguy cơ nếu thiếu |
|---|---|---|
| Yêu cầu và quy tắc | Mã, phiên bản, trạng thái xác nhận, phạm vi | Đánh giá thiết kế theo một ý kiến chưa được thống nhất |
| Mục tiêu sử dụng | Ai làm tác vụ gì, khi nào, kết quả nào được coi là hoàn thành | Kiểm tra có tính năng nhưng không biết có giải quyết công việc không |
| Thiết kế | Phiên bản màn hình, luồng, mô hình dữ liệu, đặc tả giao tiếp liên quan | Người góp ý và người sửa nói về hai bản khác nhau |
| Ràng buộc | Nguồn, phạm vi, thẩm quyền và thời điểm hiệu lực | Loại hoặc chọn phương án vì một giới hạn chưa có căn cứ |
| Điều kiện chất lượng | Tải, dữ liệu, thiết bị, quyền truy cập, chỉ số và ngưỡng đã chốt | Nhận xét “nhanh”, “an toàn”, “ổn định” không thể kiểm chứng |
| Điểm còn mở | Giả định, thông tin thiếu, người cung cấp và ảnh hưởng | Coi một giả định là điều thiết kế đã chứng minh |

Một ngưỡng đề xuất cần được ghi là đề xuất. Nếu chưa có mục tiêu thời gian chờ hoặc mức phản hồi được chấp nhận, không tự lấy con số đang quan sát làm tiêu chí đạt. Có thể tiếp tục phát hiện lỗi quy tắc đã rõ, đồng thời giữ phần chất lượng chưa đủ cơ sở ở trạng thái cần làm rõ.

Cơ sở đối chiếu có thể gồm mô hình BPMN, bảng quy tắc theo cách biểu diễn DMN, nguyên mẫu và đặc tả API. Cần biết mỗi tài liệu đang ràng buộc phần nào. Khi chúng mâu thuẫn, ghi vấn đề để làm rõ; không chọn tài liệu thuận lợi cho phương án rồi bỏ qua tài liệu khác.

## 4. Xác định mục tiêu sử dụng bằng tác vụ và kết quả

Một mục tiêu sử dụng nên nêu **vai trò, bối cảnh, tác vụ và kết quả quan sát được**. Có thể bổ sung giới hạn trợ giúp, điều kiện đầu vào và dữ liệu nhạy cảm khi cần.

| Mục tiêu giả lập | Kết quả cần quan sát | Điều chưa đủ làm bằng chứng |
|---|---|---|
| Người lập biết vì sao phiếu chưa đủ điều kiện đi tiếp | Phân biệt lỗi số tiền với thiếu chứng từ, biết bước cần thực hiện | Có một hộp thông báo bất kỳ |
| Người lập bổ sung chứng từ cho phiếu hợp lệ | Đi đến đúng phiếu/bước, giữ đúng dữ liệu và gửi lại theo quy tắc | Có nút “bổ sung” nhưng chưa biết hành vi |
| Người duyệt tiếp cận phiếu thuộc trách nhiệm | Tìm và mở đúng phiếu trong phạm vi quyền đã chốt | Có danh sách toàn bộ phiếu |
| Người quản lý nhận biết nhóm đang chờ lâu | Xem được số lượng, tuổi chờ và tình trạng thiếu dữ liệu theo định nghĩa | Có một số trung bình chung |
| Người kiểm soát giải thích một lần sửa cấp | Truy lại phân công đầu, thay đổi, tác nhân và thời điểm cần thiết | Chỉ nhìn thấy cấp hiện tại |

Các mục tiêu trên là giả lập để làm bài; ngưỡng tác vụ cụ thể cần xác nhận theo bối cảnh. Không tự đặt một yêu cầu “mọi người đều phải làm được trong một phút” khi chưa có căn cứ.

Nếu người dùng cần bàn phím hoặc công nghệ hỗ trợ, thiết bị và hành trình đó phải được đưa vào phạm vi kiểm chứng phù hợp. Không gọi một lần xem màu sắc hoặc một ca bàn phím là chứng nhận bao phủ toàn bộ khả năng tiếp cận.

## 5. Tình huống xuyên suốt: thiết kế quy trình duyệt phiếu

### 5.1. Dữ kiện nghiệp vụ bắt buộc

Thứ tự xử lý:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để cho qua kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu có số tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.

Chọn cấp không đồng nghĩa quyết định duyệt đã xảy ra. Chọn đúng cấp cũng chưa chứng minh một cá nhân cụ thể có quyền duyệt. Danh tính, phạm vi đơn vị và ủy quyền cần có quy tắc riêng được người có thẩm quyền xác nhận nếu nằm trong phạm vi dự án; bài không tự bổ sung một chính sách quyền.

| Mã yêu cầu dùng trong bài | Nội dung cần bảo vệ |
|---|---|
| R1 | Số tiền không hợp lệ không đi tiếp sang chọn cấp |
| R2 | Số tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung trước chọn cấp |
| R3 | Phiếu đủ điều kiện chọn đúng cấp tại dưới, đúng và trên ngưỡng 20.000.000 đồng |
| R4 | Giữ phân công ban đầu và lịch sử sửa để đo/giải thích đúng |
| R5 | Người lập nhận biết vấn đề và bước tiếp theo; người duyệt tiếp cận phiếu đúng phạm vi đã chốt |
| R6 | Báo thời gian chờ và tỷ lệ sai cấp bằng định nghĩa thống nhất, kèm nhóm chưa bắt đầu và thiếu dữ liệu |

R1–R3 biểu diễn dữ kiện tình huống; R4–R6 là các yêu cầu làm rõ trong **mô hình học tập giả lập** để đáp ứng nhu cầu đo lường và sử dụng. Chúng cần được xác nhận trong hồ sơ một dự án thực tế, không được coi là một đặc tả dự án đã có.

### 5.2. Một tập giá trị để đi qua thiết kế

| Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---:|---|---|
| 0 | Đủ | Dừng do số tiền không hợp lệ; không chọn cấp |
| -10 | Thiếu | Dừng do số tiền không hợp lệ, không bỏ qua để chọn cấp |
| 1,5 | Đủ | Dừng vì không phải số nguyên |
| 19.999.999 | Thiếu | Trả bổ sung; chưa chọn cấp |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |

Dấu chấm tách hàng nghìn, 1,5 biểu diễn số thập phân. Cần phân biệt giá trị tiền sau chuẩn hóa với chuỗi người dùng nhập. Nếu thiết kế hỗ trợ nhiều cách nhập, quy tắc định dạng phải được làm rõ và kiểm tra riêng; không tự hiểu 1,5 thành một giá trị nguyên khác.

Những ca hoàn tiền, Fit-Gap CRM, lựa chọn nhà cung cấp và sự kiện giao hàng là những tình huống độc lập. Bài chỉ dùng ca hoàn tiền ở một mục riêng để minh họa đối chiếu xuyên hệ thống; không lấy số liệu của chúng bổ sung vào phiếu hoặc ngưỡng cấp duyệt.

## 6. Đối chiếu từ đầu đến cuối thay vì xem từng ảnh màn hình

Một màn hình có thể đúng khi đứng riêng nhưng sai khi nối vào hành trình. Với mỗi kịch bản, đi qua bảy điểm sau:

1. **Điều kiện bắt đầu:** vai trò, quyền, trạng thái phiếu và dữ liệu đã có.
2. **Thao tác:** người dùng hoặc hệ thống làm gì; có đường gọi khác ngoài giao diện không?
3. **Quy tắc:** điều kiện nào được đánh giá và theo thứ tự nào?
4. **Chuyển trạng thái/tác động:** có tạo phân công, lưu dữ liệu, gửi thông báo hoặc gọi hệ thống khác không?
5. **Phản hồi:** người dùng biết điều gì vừa xảy ra và phải làm gì tiếp?
6. **Dữ liệu kiểm chứng:** mốc nào, phiên bản nào và dấu vết nào được giữ?
7. **Kết thúc/ngoại lệ:** tác vụ hoàn tất khi nào; nếu lỗi hoặc kết quả chưa biết thì ai xử lý?

Ví dụ, nguyên mẫu hiển thị “cần bổ sung chứng từ” có vẻ đáp ứng R2. Nhưng đặc tả phía xử lý lại chọn cấp trước khi trả kết quả. Đối chiếu toàn luồng phát hiện rằng trạng thái cuối đúng không chứng minh trình tự đúng.

Ở chiều ngược lại, một đường xử lý đúng nhưng phản hồi “lỗi 400” không giải thích được dữ liệu cần sửa có thể chưa đáp ứng mục tiêu người lập nhận biết và hoàn tất tác vụ. Cần ghi hai phát hiện riêng thay vì gộp thành một điểm đánh giá giao diện.

Một phiên đi qua thiết kế không phải phép thử bản triển khai. Nó cho phép phát hiện sai lệch trong mô tả và xác định điều cần kiểm tra tiếp; không chứng minh cơ chế đã chạy như hình vẽ.

## 7. Kiểm tra năm lớp của thiết kế

### 7.1. Lớp tác vụ và tương tác

Kiểm tra người dùng có đủ thông tin để bắt đầu, hiểu trạng thái hiện tại và hành động tiếp theo không. Nhãn, nội dung lỗi, khả năng quay lại, dữ liệu được giữ khi lỗi và khả năng tiếp cận có thể ảnh hưởng kết quả tác vụ.

Không đánh giá chỉ theo sở thích màu hoặc số lần bấm. Ít bước hơn có thể tốt trong một bối cảnh nhưng cũng có thể bỏ mất xác nhận quan trọng. Căn cứ là kết quả sử dụng và kiểm soát cần giữ.

### 7.2. Lớp quy trình và trạng thái

Đối chiếu các nhánh hợp lệ, không hợp lệ, trả bổ sung, phân công, sửa phân công và bắt đầu xử lý. Kiểm tra điều kiện chuyển bước và những trạng thái không được phép xuất hiện.

Với R2, trạng thái hoặc sự kiện chọn cấp trước khi đủ chứng từ là vấn đề ngay cả khi sau đó phiếu quay lại bổ sung. Với một quy trình có nhiều người tham gia, xác định ai đang chịu trách nhiệm ở mỗi bước; không để một phiếu mất đầu mối khi chuyển hệ thống hoặc đổi người xử lý.

### 7.3. Lớp quy tắc và dữ liệu

Đối chiếu chính xác điều kiện dưới/từ ngưỡng, số nguyên dương và chứng từ. Xem dữ liệu nào dùng làm đầu vào, ai có quyền thay đổi, phiên bản nào áp dụng và lịch sử còn đủ để giải thích quyết định không.

Không chỉ nhìn nhãn “giám đốc” trên màn hình. Cần biết bản ghi phân công và sự kiện thực tế có nhất quán không. Không suy ra đúng quyền cá nhân chỉ từ đúng cấp.

### 7.4. Lớp giao tiếp và trách nhiệm hệ thống

Kiểm tra một hành động có đi qua nhiều thành phần hoặc hệ thống không; bên nào nhận, bên nào xác nhận kết quả và bên nào giữ thông tin cần đối soát. Xem các tình huống chậm, trùng, không có phản hồi hoặc cập nhật đến sau.

BA làm rõ kết quả nghiệp vụ và trách nhiệm; kỹ thuật giải thích cơ chế và giới hạn. Không tự coi mọi thông điệp đều đến đúng một lần và đúng thứ tự nếu chưa có căn cứ. Cách ngăn trùng và phục hồi cần được thiết kế, không chỉ viết “xử lý lỗi” vào một ô.

### 7.5. Lớp chất lượng và vận hành

Thiết kế cần có căn cứ cho các yêu cầu về hiệu năng, sẵn sàng, bảo mật, giám sát, phục hồi và khả năng thay đổi thuộc phạm vi. Tài liệu có thể cho thấy một hướng hỗ trợ yêu cầu, nhưng phần lớn kết luận chất lượng còn cần thử nghiệm hoặc quan sát bản thực thi.

Một sơ đồ nhiều máy chủ không tự chứng minh sẵn sàng; một biểu tượng khóa không chứng minh phân quyền; một bộ nhớ đệm không tự chứng minh phản hồi đạt và dữ liệu không quá cũ. Ghi phép kiểm chứng cần có thay vì biến mô tả cơ chế thành kết quả đo.

## 8. Lập bảng truy vết để tìm phần thiếu và mâu thuẫn

Bảng truy vết nên nối được yêu cầu với thiết kế, kịch bản và bằng chứng. Một ô có liên kết chưa đủ chứng minh nội dung liên kết đáp ứng yêu cầu; cần ghi nhận định và phần còn thiếu.

| Yêu cầu/mục tiêu | Thành phần thiết kế cần xem | Kịch bản kiểm tra | Bằng chứng cần có | Trạng thái đối chiếu có thể ghi |
|---|---|---|---|---|
| R1 — số nguyên dương | Kiểm tra giao diện và đường xử lý có thẩm quyền | 0, âm, thập phân; đường gửi ngoài giao diện | Quy tắc xử lý và tác động; sau triển khai có kết quả từng ca | Phù hợp trong mô tả/chưa rõ/không phù hợp |
| R2 — bổ sung trước chọn cấp | Luồng, trạng thái, bản ghi phân công | Tiền hợp lệ, chứng từ thiếu | Thứ tự sự kiện và việc chưa tạo cấp | Chỉ rõ bước đang hoặc chưa đáp ứng |
| R3 — ngưỡng cấp | Bảng quy tắc và thành phần thực thi | Dưới, đúng, trên 20.000.000 đồng | Giá trị đầu vào, cấp kỳ vọng, phiên bản quy tắc | Đủ bao phủ biên hay còn thiếu |
| R4 — lịch sử ban đầu | Mô hình dữ liệu và thao tác sửa | Chọn sai rồi sửa | Giá trị cũ/mới, mốc ban đầu và tác nhân theo phạm vi | Có thể truy lại/không đủ thông tin |
| R5 — hoàn thành tác vụ | Nguyên mẫu, phản hồi, quyền | Nhận lỗi, bổ sung, tìm phiếu đúng phạm vi | Quan sát tác vụ và kiểm tra quyền trên bản thực thi khi có | Cần kiểm chứng sử dụng hoặc phần nào đã quan sát |
| R6 — chỉ số đúng nghĩa | Nguồn sự kiện, trích xuất, báo cáo | Đã bắt đầu, chưa bắt đầu, thiếu mốc, sửa cấp | Dữ liệu gốc và phép tính có thể tái lập | Công thức đúng nhưng nguồn thiếu, hoặc ngược lại |

Các trạng thái cần tách:

- **Có trong thiết kế:** đã có phần mô tả liên quan.
- **Phù hợp qua đối chiếu:** mô tả hiện tại không mâu thuẫn với yêu cầu trong phạm vi xem xét.
- **Đã có bằng chứng thực thi/sử dụng:** một phép thử hoặc quan sát có phiên bản và điều kiện đã tạo ra kết quả.
- **Được chấp thuận:** người có quyền đã ra quyết định trong phạm vi được giao.

Không chuyển tự động từ trạng thái đầu sang trạng thái cuối. Một thiết kế có trong bảng chưa nghĩa là đã kiểm tra; một phép thử đạt chưa nghĩa là mọi phạm vi đều được phê duyệt.

### Đọc bảng theo cả hai chiều

Đọc từ yêu cầu sang thiết kế để tìm phần bỏ sót hoặc chỉ được đáp ứng một phần. Đọc từ thiết kế về yêu cầu/mục tiêu/ràng buộc để tìm phần thêm chưa có căn cứ.

Một thành phần không có mã yêu cầu có thể là hỗ trợ vận hành hợp lệ chưa được ghi nhận, không nhất thiết phải xóa. Hãy hỏi nó phục vụ việc gì, tạo tác động hoặc chi phí nào và ai xác nhận. Ngược lại, không thêm mã yêu cầu bất kỳ vào một thành phần chỉ để tạo cảm giác truy vết đầy đủ.

Không lấy tỷ lệ “có liên kết” làm tỷ lệ “đáp ứng”. Sáu yêu cầu đều có đường dẫn thiết kế nhưng một yêu cầu bắt buộc đang bị vi phạm vẫn là vấn đề. Tỷ lệ tổng có thể hỗ trợ theo dõi nhưng không thay đánh giá từng nghĩa vụ và hậu quả.

## 9. Ví dụ phát hiện bằng cách đi qua hai bản thiết kế

### 9.1. Bản thiết kế D-A, phiên bản 0.1 — dữ liệu giả lập

D-A mô tả:

- Giao diện kiểm tra số tiền dương, nhưng không nêu kiểm tra tính nguyên; đặc tả đường nhận dữ liệu ngoài giao diện chưa có.
- Với số tiền qua kiểm tra, hệ thống chọn cấp và tạo phân công trước; nếu thiếu chứng từ thì hiển thị “cần bổ sung”.
- Bảng quy tắc dùng điều kiện “không quá 20.000.000 đồng chọn trưởng bộ phận; lớn hơn chọn giám đốc”.
- Khi sửa người/cấp duyệt, chỉ giữ giá trị hiện tại và ghi đè thời điểm phân công.
- Màn hình lỗi chỉ ghi “phiếu không hợp lệ”.
- Báo cáo tính thời gian từ lần cập nhật gần nhất đến hoàn tất, chỉ lấy phiếu đã hoàn tất; trường thiếu được điền bằng không.

Các điểm này là mô tả của một phương án giả lập, không phải phát hiện về một hệ thống thật.

### 9.2. Kết quả đối chiếu D-A

| Phát hiện | Căn cứ | Kết luận trong phạm vi tài liệu | Hướng cần xử lý |
|---|---|---|---|
| F1 | R1 và mô tả chỉ kiểm tra dương | Chưa đủ đặc tả để bảo đảm số nguyên dương trên các đường nhận | Làm rõ kiểm soát có thẩm quyền và bổ sung điều kiện tính nguyên |
| F2 | R2 và bước tạo phân công trước chứng từ | Không phù hợp thứ tự bắt buộc | Sửa luồng để không chọn/tạo cấp trước khi đủ điều kiện |
| F3 | R3 và dấu “không quá” | Không phù hợp tại đúng 20.000.000 đồng | Sửa điều kiện biên và đồng bộ các tài liệu |
| F4 | R4 và việc ghi đè | Không đủ thông tin giữ phân công ban đầu | Bổ sung cách bảo tồn lịch sử/mốc trước khi chọn cấu trúc cụ thể |
| F5 | Mục tiêu người lập nhận biết bước sửa | Thông báo chưa chỉ ra lỗi tiền hay thiếu chứng từ; khả năng hoàn thành tác vụ chưa có bằng chứng | Làm rõ thông điệp/hành vi và kiểm chứng với người dùng đại diện |
| F6 | R6 và công thức báo cáo | Đang đo đại lượng khác và che nhóm chưa hoàn tất/thiếu mốc | Giữ đúng định nghĩa, thiết kế nguồn và báo các nhóm riêng |

F1 là phần chưa đủ mô tả, không nên ghi “mọi đường đều cho qua số thập phân” khi chưa có bằng chứng. F2 và F3 là mâu thuẫn đã nhìn thấy trong mô tả. F5 chỉ ra thiếu cơ sở cho mục tiêu sử dụng, chưa phải kết quả một phiên thử người dùng. Cách ghi đúng loại nhận định giúp nhóm biết phải cung cấp thông tin, sửa phương án hay thực hiện kiểm chứng.

Không cần chạy thử trên sản phẩm để phát hiện dấu so sánh sai trong D-A. Tuy nhiên, sau khi sửa tài liệu vẫn cần kiểm chứng bản triển khai; không coi tài liệu đúng là bằng chứng mã thực thi đã đúng.

### 9.3. Bản thiết kế D-B, phiên bản 0.2 — đề xuất chỉnh sửa giả lập

Giả định D-B được đề xuất như sau:

- Đường xử lý có thẩm quyền kiểm tra số nguyên dương, rồi chứng từ, sau đó mới chọn cấp đúng ngưỡng. Giao diện phản hồi sớm nhưng không thay kiểm soát thực thi.
- Phiếu thiếu chứng từ không tạo cấp/phân công; phản hồi chỉ rõ bước bổ sung.
- Lưu được phân công ban đầu, các lần sửa và mốc thực sự bắt đầu xem xét; không đặt lại mốc ban đầu khi sửa.
- Báo cáo tách phiếu đã bắt đầu có đủ mốc, phiếu chưa bắt đầu và phiếu đã bắt đầu nhưng thiếu mốc.
- Có danh sách phiếu theo quyền đã được xác nhận trong một ma trận riêng; cách thực thi quyền và kiểm tra đường gọi trực tiếp còn chờ làm rõ.
- Tải, thiết bị, điều kiện lỗi và ngưỡng chất lượng chưa được chốt trong bản thiết kế này.

Kết luận phù hợp là D-B đã xử lý các mâu thuẫn cụ thể trong mô tả về R1–R4 và định nghĩa báo cáo, với những điểm còn mở được nêu. Chưa đủ căn cứ kết luận “thiết kế đã đạt mọi yêu cầu”, “phân quyền an toàn” hoặc “người dùng hoàn thành tác vụ”.

Cần giữ mã phát hiện và liên kết phần sửa, yêu cầu người có chuyên môn xác nhận tính khả thi, rồi lập kế hoạch kiểm chứng đúng phần còn thiếu. Một nhãn “D-B tốt hơn D-A” có thể mô tả hướng cải thiện nhưng không thay kết luận chi tiết và thẩm quyền chấp thuận.

## 10. Đối chiếu thiết kế báo cáo bằng dữ liệu có thể tính lại

Báo cáo là một phần thiết kế ảnh hưởng quyết định quản lý. Trước khi xem biểu đồ, cần thống nhất công thức, đối tượng đếm, cửa sổ, mốc và cách xử lý dữ liệu thiếu.

### 10.1. Định nghĩa trong tình huống

Với phiếu đủ điều kiện đã vào hàng đợi:

    Thời gian chờ = thời điểm người duyệt thực sự bắt đầu xem xét
                     − thời điểm phân công ban đầu vào hàng đợi

Sự kiện bắt đầu phải được định nghĩa theo hành vi nghiệp vụ đáng tin cậy; tải nền danh sách không tự chứng minh người đã bắt đầu xử lý. Sửa phân công không xóa mốc đầu. Không thay mốc bắt đầu bằng thời điểm hoàn tất.

Nếu chưa bắt đầu ở thời điểm chốt, báo số lượng và tuổi chờ tại thời điểm đó. Nếu đã bắt đầu nhưng thiếu dấu thời gian, báo thiếu dữ liệu. Thời gian bổ sung trước khi đủ điều kiện vào hàng đợi được đo riêng nếu cần đánh giá hành trình đầy đủ.

    Tỷ lệ sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp lần đầu
                            / số phiếu đủ điều kiện đã được phân công lần đầu

Đếm mã phiếu duy nhất trong cùng nhóm/cửa sổ. Phiếu số tiền không hợp lệ hoặc thiếu chứng từ mà vẫn được phân công là lỗi đầu vào, báo riêng. Sửa cấp không xóa lỗi ban đầu. Mẫu số bằng không làm chỉ số chưa xác định.

### 10.2. Bộ dữ liệu REPORT-01 giả lập

Tất cả thời điểm cùng ngày, cùng múi giờ; chốt lúc **10:00**, tính phút lịch. Bốn phiếu A1–A4 đều có số tiền nguyên dương, đủ chứng từ và đã phân công lần đầu. Không có trùng mã hoặc thay đổi điều kiện đầu vào. Phiếu A5 thiếu chứng từ trong toàn bộ cửa sổ quan sát.

| Mã | Số tiền, đồng | Phân công ban đầu | Thay đổi | Tình trạng lúc chốt |
|---|---:|---|---|---|
| A1 | 10.000.000 | Trưởng bộ phận, 09:00 | Không | Bắt đầu 09:10 |
| A2 | 20.000.000 | Trưởng bộ phận, 09:05 | Sửa sang giám đốc 09:15 | Bắt đầu 09:25 |
| A3 | 25.000.000 | Giám đốc, 09:20 | Không | Chưa bắt đầu |
| A4 | 5.000.000 | Trưởng bộ phận, 09:30 | Không | Đã bắt đầu, thiếu dấu thời gian; trạng thái được xác nhận riêng |
| A5 | 7.000.000, thiếu chứng từ | Trưởng bộ phận, 09:40 | Không | Chưa bắt đầu |

Từ dữ liệu:

- Nhóm đủ điều kiện đã phân công: A1–A4, tổng **bốn** phiếu.
- Sai cấp ban đầu: A2 tại đúng 20.000.000 đồng; tỷ lệ **1/4 = 25%**.
- Chờ tính được: A1 là 10 phút; A2 là 20 phút tính từ 09:05, không phải từ 09:15. Trung bình của **hai phiếu đủ điều kiện đã bắt đầu và có đủ mốc** là **15 phút**.
- A3 chưa bắt đầu, tuổi chờ lúc 10:00 là **40 phút**.
- A4 là một trường hợp thiếu dữ liệu, không phải chưa bắt đầu hoặc không phút.
- A5 là lỗi kiểm soát đầu vào: thiếu chứng từ vẫn được phân công. Báo riêng, không đưa vào mẫu số bốn phiếu đủ điều kiện để làm loãng tỷ lệ sai cấp.

Nếu báo cáo chỉ lưu cấp hiện tại, nó có thể báo sai rằng không có sai cấp. Nếu ghi đè mốc đầu bằng lần sửa, nó làm giảm chờ của A2 từ 20 xuống 10 phút. Nếu gán A3/A4 bằng không hoặc bỏ nhóm này mà không nêu phạm vi, người đọc có thể đánh giá tình trạng hàng đợi sai.

Số 15 phút không mô tả đầy đủ cả nhóm; không có ngưỡng chờ hay nhóm trước thay đổi trong bộ dữ liệu nên chưa thể kết luận đã đạt mục tiêu hoặc đã giảm chờ. Báo cáo đúng phép tính là điều kiện cần cho đánh giá, chưa tự chứng minh thay đổi tạo giá trị.

### 10.3. Thiết kế nguồn dữ liệu phải đáp ứng câu hỏi

BA và người phụ trách dữ liệu cần nối được mỗi chỉ số về sự kiện/trường nguồn, kiểm tra khóa mã phiếu, thời gian, phân công đầu và lịch sử sửa. Nguồn cần phân biệt sự kiện chưa xảy ra với sự kiện đã xảy ra nhưng mất mốc.

Nếu chỉ có trạng thái hiện tại và ngày cập nhật, không tự suy ra đầy đủ lịch sử. Ghi phần không thể xác định, ảnh hưởng và yêu cầu bổ sung nguồn hoặc đối soát. Không đổi công thức để hợp dữ liệu thiếu rồi vẫn giữ tên chỉ số cũ.

## 11. Đối chiếu khả năng sử dụng bằng một tác vụ cụ thể

Xem tài liệu giúp phát hiện mâu thuẫn, nhưng nhiều vấn đề sử dụng cần người đại diện thực hiện tác vụ. Một phiên kiểm chứng nên có mục tiêu, tiêu chí tuyển người, dữ liệu, điều kiện trợ giúp và cách ghi kết quả trước khi bắt đầu.

**Ví dụ giả lập USE-01:** sáu người đại diện vai trò lập phiếu được giao một phiếu có số tiền hợp lệ nhưng thiếu chứng từ. Tác vụ là nhận biết nguyên nhân, đến đúng bước bổ sung và gửi lại. Người điều phối không hướng dẫn trong lượt tự thực hiện; lượt được trợ giúp phải ghi riêng. Không có ngưỡng thời gian hoặc tỷ lệ nghiệm thu được chốt cho ví dụ này.

Kết quả giả lập:

| Nhóm | Số người | Quan sát |
|---|---:|---|
| Tự hoàn thành đúng tác vụ | 3 | Nhận biết thiếu chứng từ và đến đúng bước bổ sung |
| Hoàn thành sau khi được trợ giúp | 2 | Ban đầu không hiểu thông điệp; chỉ đi tiếp sau gợi ý |
| Không hoàn thành đúng | 1 | Không tìm được đường bổ sung trong phiên; không xác định được thời gian tự hoàn thành |

Từ đó, có thể nói ba trong sáu người tự hoàn thành trong điều kiện phiên thử; hai người cần trợ giúp; một người không hoàn thành đúng. Không báo “năm trong sáu thành công” mà bỏ điều kiện trợ giúp, cũng không kết luận chính xác một nửa toàn bộ người dùng tương lai sẽ tự làm được.

Bộ quan sát chỉ ra một vấn đề cần thiết kế/kiểm chứng tiếp về thông điệp và đường bổ sung. Nó chưa đủ để xác định nguyên nhân duy nhất hoặc chấp thuận toàn bộ sản phẩm. Không có tiêu chí nghiệm thu đã chốt thì không tự thêm một ngưỡng sau phiên để gắn nhãn đạt.

Một lượt thử nhỏ có thể giúp phát hiện vấn đề, nhưng phạm vi người tham gia, mức quen thuộc, thiết bị và dữ liệu giới hạn kết luận. Nếu nhiệm vụ bao gồm người cần công nghệ hỗ trợ hoặc nhiều nhóm công việc khác nhau, cần kế hoạch phù hợp cho các nhóm đó; không suy rộng từ sáu người của một vai trò.

## 12. Ca độc lập: đối chiếu thiết kế hoàn tiền gửi trùng

### 12.1. Dữ kiện và giả định học tập

Đơn hàng **900.000 đồng** có hai lần hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai được gửi trùng. Ca này độc lập với REPORT-01, USE-01 và quy trình duyệt phiếu.

Để đối chiếu được, bổ sung các **giả định**:

- RF-01 là ý định hoàn 300.000 đồng; RF-02 là ý định hoàn 200.000 đồng; bản gửi lại mang cùng RF-02 và cùng nội dung.
- Cả hai ý định hợp lệ và đều hoàn thành thành công đúng một lần. Không có phí, hoàn khác hoặc điều chỉnh khác trong phép tính.
- RF-01 và RF-02 là mã giả lập dùng trong bài, không phải quy định sẵn của một nhà cung cấp thanh toán thực tế.

Kết quả tài chính cần giữ trong phạm vi này:

    Tổng hoàn = 300.000 + 200.000 = 500.000 đồng
    Giá trị còn lại = 900.000 − 500.000 = 400.000 đồng

Bản gửi lại RF-02 không tạo thêm một lần hoàn. Nếu nó bị tính thêm, tổng hoàn bị ghi thành 700.000 đồng, giá trị còn lại 200.000 đồng. Tổng sai vẫn chưa vượt 900.000 đồng, nên chỉ kiểm tra “không vượt giá trị đơn hàng” không đủ để ngăn trùng.

### 12.2. Đối chiếu ba lớp bằng chứng

| Lớp | Cần kiểm tra | Kết luận có giới hạn |
|---|---|---|
| Thiết kế tương tác | Người dùng biết trạng thái; bấm lại/phiên khác xử lý ra sao | Khóa nút có thể giảm một kiểu thao tác, chưa bảo vệ mọi đường gửi |
| Thiết kế xử lý và dữ liệu | Nhận dạng cùng ý định, đồng thời, trạng thái đang xử lý và kết quả chưa biết | Một dòng nội bộ chưa chứng minh tác động bên ngoài chỉ xảy ra một lần |
| Giao tiếp và đối soát | Liên kết ý định với lần gửi và giao dịch cuối; timeout, thông báo chậm và truy vấn | Phải xác nhận năng lực của bên ngoài; không giả định mọi API có cùng cơ chế |

Một yêu cầu kết quả có thể nêu: các lần nhận lại cùng ý định hoàn hợp lệ không tạo thêm tác động hoàn tiền; các ý định hợp lệ khác nhau vẫn được xử lý riêng. Để thành tiêu chí hoàn chỉnh, cần làm rõ nhận dạng, quyền, trạng thái, thời hạn lưu và cách xử lý xung đột nội dung.

Cùng số tiền và cùng đơn hàng không tự chứng minh cùng ý định. Có thể tồn tại hai lần hoàn hợp lệ bằng nhau nếu nghiệp vụ cho phép. Trong dữ kiện RF-02 của bài đã biết lần sau là bản gửi trùng; với hệ thống thực phải có cách nhận diện được các bên thống nhất.

### 12.3. Những câu hỏi cần đi qua thiết kế

- Bên nào tạo mã ý định và bảo đảm nó ổn định qua các lần gửi lại?
- Cùng mã nhưng khác số tiền/nội dung có bị phát hiện và xử lý rõ ràng không?
- Hai bản RF-02 đến đồng thời có thể tạo hai tác động không?
- Nếu đã gửi lệnh rồi bên gọi timeout, trạng thái nào được hiển thị và ai đối soát trước khi gửi tiếp?
- Bên ngoài hỗ trợ nhận dạng, truy vấn hoặc thông báo kết quả ra sao theo hợp đồng giao tiếp thực tế?
- Nếu ứng dụng khởi động lại giữa các bước, có đủ thông tin nối ý định với tác động cuối không?
- Ai điều tra khi số tiền hoặc trạng thái hai bên khác nhau; bằng chứng nào phải giữ?

Timeout không chứng minh giao dịch chưa xảy ra. Một thiết kế tự tạo mã ý định mới để gửi lại mà không xác định kết quả cũ cần được xem xét vì có thể tạo tác động thứ hai cho cùng nhu cầu. Không tự tuyên bố “thực hiện đúng một lần” chỉ vì có một tên cơ chế như khóa, hàng đợi hoặc ràng buộc duy nhất; phải xét toàn luồng và phụ thuộc.

Đối chiếu tài liệu có thể phát hiện đường lỗi chưa được mô tả và cơ chế chưa đủ căn cứ. Kết luận về tác động cuối còn cần kiểm tra với dữ liệu giao dịch thực thi trong môi trường có kiểm soát và năng lực bên tích hợp đã được xác nhận. Không coi dữ kiện tính 500.000 đồng là bằng chứng phần mềm đã hoạt động đúng.

## 13. Ghi phát hiện để người khác có thể xử lý

Một phát hiện nên có đủ thông tin để người không dự phiên đánh giá hiểu vấn đề và cách xác nhận đã xử lý.

| Trường | Nội dung cần ghi |
|---|---|
| Mã và phiên bản | Định danh phát hiện, thiết kế/yêu cầu liên quan |
| Kịch bản | Vai trò, đầu vào, trạng thái, điều kiện và bước đang xét |
| Căn cứ | Quy tắc, tiêu chí hoặc mục tiêu sử dụng có nguồn |
| Quan sát | Điều nhìn thấy trong tài liệu hoặc phép thử, tách khỏi suy đoán |
| Sai lệch/thiếu | Phần nào mâu thuẫn, bỏ sót hoặc chưa đủ bằng chứng |
| Ảnh hưởng | Tác vụ, quyết định, kiểm soát hoặc dữ liệu có thể bị ảnh hưởng |
| Hướng xử lý | Sửa thiết kế, làm rõ yêu cầu, bổ sung thông tin hoặc kiểm chứng tiếp |
| Trách nhiệm | Chủ xử lý, người kiểm chứng, người có quyền chấp thuận theo phạm vi |
| Điều kiện hoàn tất | Đầu ra và bằng chứng cụ thể, phiên bản, thời hạn |
| Giới hạn | Điều chưa biết và phạm vi không được suy rộng |

### Ví dụ ghi F2 rõ ràng

> **Đối tượng:** D-A 0.1, luồng nhận phiếu. **Căn cứ:** R2 yêu cầu số tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung trước chọn cấp. **Kịch bản:** 19.999.999 đồng, chứng từ thiếu. **Quan sát trong thiết kế:** bước chọn cấp và tạo phân công nằm trước kiểm tra chứng từ. **Kết luận:** mô tả không phù hợp R2, dù trạng thái hiển thị cuối là bổ sung. **Xử lý cần có:** sửa luồng và các đặc tả liên quan, chỉ rõ không tạo cấp/phân công trước khi đủ điều kiện; lập ca kiểm chứng thứ tự và tác động. **Trạng thái:** chờ phân công đầu mối và mốc xác nhận trong hồ sơ giả lập, chưa phải đã sửa.

Không gán “đội kỹ thuật không hiểu nghiệp vụ” làm nguyên nhân khi bằng chứng chỉ nói về thứ tự mô tả. Nguyên nhân cần được người xử lý điều tra; phát hiện nên giữ dữ kiện đủ để tái lập.

Không ghi mọi vấn đề cùng một mức độ. Một lỗi trình tự bắt buộc, một liên kết tài liệu sai và một đề xuất bố cục cần được đánh giá theo hậu quả và phạm vi. Mức ưu tiên không đơn thuần dựa vào số lượng ca gặp hoặc ý kiến người nói mạnh nhất.

## 14. Chọn kết luận đúng loại và đúng phạm vi

| Kết luận | Khi có thể dùng | Bước tiếp theo cần ghi |
|---|---|---|
| Phù hợp trong phạm vi đối chiếu tài liệu | Mô tả đã đáp ứng tiêu chí đang xét, không có mâu thuẫn được nhận diện ở phạm vi đó | Bằng chứng thực thi/sử dụng còn cần và người xác nhận |
| Không phù hợp | Có mâu thuẫn rõ với yêu cầu/tiêu chí có hiệu lực | Phần phải sửa, ảnh hưởng và cách kiểm chứng lại |
| Chưa đủ bằng chứng | Thiếu mô tả, dữ liệu, kết quả thử hoặc quyền quyết định cần thiết | Thông tin phải bổ sung, người cung cấp và điều kiện xem xét lại |
| Cần làm rõ cơ sở | Yêu cầu, mục tiêu hoặc ngưỡng chưa được xác nhận/mâu thuẫn | Người có thẩm quyền làm rõ; hoạt động bị ảnh hưởng |
| Phần thêm cần xác nhận | Thành phần thiết kế chưa có căn cứ rõ | Nhu cầu/ràng buộc phục vụ, tác động và quyết định giữ/bỏ |

Một kết luận có thể ghi khác nhau theo từng yêu cầu. D-B có thể phù hợp mô tả R2/R3 nhưng chưa đủ bằng chứng về R5, phân quyền hoặc hiệu năng. Không bắt cả thiết kế vào một từ “đạt” nếu điều đó làm mất thông tin cần quyết định.

“Chưa phát hiện vấn đề” không tương đương “không có vấn đề”. Cần nêu đã xem những kịch bản, tài liệu và điều kiện nào. Khi thiết kế đã thay phiên bản, liên kết kết luận về đúng phiên bản; không dùng báo cáo cũ để chứng minh bản mới mà chưa đánh giá ảnh hưởng.

Nếu cơ chế quản trị cho phép chấp thuận có điều kiện, điều kiện cần có tiêu chí đóng, chủ xử lý, bằng chứng và người xác nhận. Phải nói rõ được làm hoạt động nào và bước nào còn bị chặn. Không dùng nhãn đó để bỏ qua một quy tắc bắt buộc của tình huống.

Người kiểm chứng nhận định theo bằng chứng; người có thẩm quyền quyết định trong phạm vi được giao. BA ghi nhận và điều phối, không tự biến việc đã gửi biên bản hoặc chưa ai phản hồi thành phê duyệt.

## 15. Kiểm chứng lại sau khi sửa thiết kế

Một phát hiện chưa được đóng chỉ vì có ảnh mới hoặc người xử lý nói “đã cập nhật”. Cần đối chiếu lại tiêu chí và những phần bị ảnh hưởng.

Trình tự có thể dùng:

1. Nhận đúng phiên bản sửa và bản so sánh hoặc mô tả thay đổi.
2. Kiểm tra vấn đề gốc đã được xử lý bằng cách nào, có đổi yêu cầu hay chỉ đổi cách thực hiện.
3. Xem ảnh hưởng đến luồng khác, dữ liệu, quyền, báo cáo và hợp đồng giao tiếp.
4. Thực hiện lại phần đối chiếu hoặc phép thử phù hợp với phát hiện; bổ sung hồi quy cần thiết theo ảnh hưởng.
5. Ghi kết quả, giới hạn và bằng chứng của lần mới; giữ lịch sử lần trước.
6. Lấy xác nhận đóng theo vai trò đã chốt và cập nhật quyết định liên quan nếu cần.

Với F3, không chỉ sửa dòng bảng quy tắc rồi quên màn hình, API hoặc ca nghiệm thu đang dùng điều kiện cũ. Với F4/F6, không xóa dữ liệu lịch sử để báo cáo trông “sạch”. Nếu dữ liệu cũ không đủ khôi phục, trình bày giới hạn trung thực và xác định phạm vi dữ liệu mới đã được bảo vệ.

Một lần kiểm chứng trên bản triển khai không thay thế mọi theo dõi sau đưa vào sử dụng. Tải thực tế, hành vi người dùng và ngoại lệ có thể làm lộ vấn đề chưa thấy. Khi có thông tin mới, đối chiếu lại giả định và tiêu chí, không mặc định quyết định trước đó đúng cho mọi hoàn cảnh.

## 16. Bài tập thực hành

Phần này chỉ chứa đề bài. Phần tự đối chiếu ở mục 17. Các bộ REPORT-01, USE-01 và ca hoàn tiền độc lập về đối tượng và phép tính; không gộp người, phiếu và ý định hoàn vào cùng một mẫu số.

### A. Lập kế hoạch đối chiếu trước khi nhận xét

Bạn nhận một nguyên mẫu có trang nhập tiền, nút gửi, danh sách người duyệt và màn hình báo cáo. Người thiết kế đề nghị “xác nhận đủ yêu cầu để chuyển sang làm”. Chưa có thông tin nào khác ngoài dữ kiện nghiệp vụ tại mục 5.

Hãy liệt kê:

1. Phiên bản và cơ sở cần xác nhận trước khi kết luận.
2. Ít nhất ba mục tiêu sử dụng cụ thể cần làm rõ.
3. Các loại tài liệu/bằng chứng ngoài ảnh màn hình cần xem.
4. Những nội dung có thể đối chiếu ngay theo dữ kiện và những nội dung chưa đủ cơ sở.
5. Cách ghi phản hồi để không biến đề nghị “chuyển sang làm” thành một phê duyệt vượt phạm vi.

### B. Phân loại phát hiện trên thiết kế D-C

D-C là bản giả lập mới, không phải một kết quả đã sửa thành công của D-A/D-B. Nó mô tả:

- Giao diện cho nhập số tiền; đường xử lý kiểm tra số nguyên dương trước mọi bước khác.
- Với số tiền hợp lệ, màn hình trả “thiếu chứng từ” nếu thiếu. Nhưng sơ đồ xử lý vẫn tạo một cấp tạm trước khi kiểm tra chứng từ; cấp tạm không hiện trên màn hình.
- Với phiếu đủ điều kiện, bảng quy tắc ghi dưới 20.000.000 đồng chọn trưởng bộ phận và từ 20.000.000 đồng chọn giám đốc.
- Một bảng dữ liệu có phân công ban đầu và các lần sửa. Không có mô tả sự kiện “bắt đầu xem xét”.
- Danh sách hiển thị mọi phiếu cho mọi tài khoản có đăng nhập; chưa có ma trận quyền được xác nhận hoặc kết quả kiểm tra quyền.
- Màn hình dùng màu đỏ để chỉ một số phiếu và không có nhãn giải thích. Chưa xác nhận nghĩa của màu hoặc mục tiêu của người dùng.

Với mỗi phần, ghi một trong các nhận định có căn cứ: phù hợp trong mô tả đang xem, không phù hợp, chưa đủ bằng chứng hoặc cần làm rõ cơ sở. Nêu yêu cầu/mục tiêu liên quan và phần phải kiểm tra tiếp.

Yêu cầu thêm:

1. Viết một phát hiện hoàn chỉnh về “cấp tạm”.
2. Có thể kết luận hệ thống chắc chắn vi phạm một chính sách quyền cụ thể chưa được cung cấp không? Có thể coi việc hiện mọi phiếu là đã đáp ứng mục tiêu đúng phạm vi không?
3. Đề xuất tập kiểm tra với bảy giá trị tiền 0; -10; 1,5; 1; 19.999.999; 20.000.000; 20.000.001 và hai trạng thái chứng từ đủ/thiếu. Tính tổng số ca và các nhóm kết quả kỳ vọng. Đây là tập ca dự kiến, chưa phải kết quả thử.

### C. Đọc lại REPORT-01 và USE-01

Dùng đúng bộ dữ liệu ở mục 10 và kết quả giả lập ở mục 11.

1. Tính tỷ lệ sai cấp ban đầu của nhóm đủ điều kiện. A5 được xử lý như thế nào?
2. Tính chờ của A1/A2 và số trung bình của nhóm có đủ mốc. A2 có được tính từ 09:15 không?
3. Báo đúng trạng thái A3 và A4. Vì sao không được nói số trung bình đó là chờ chung của mọi phiếu?
4. Một báo cáo ghi “100% phiếu hiện chọn đúng cấp nên hệ thống không có lỗi cấp duyệt” sai ở đâu?
5. Với USE-01, nếu ghi “năm trong sáu người hoàn thành, giao diện đạt”, cần sửa những phần nào? Có thể coi kết quả là ước lượng chính xác cho toàn bộ người dùng không?
6. Những kết luận nào cần ngưỡng hoặc bằng chứng chưa được cung cấp?

### D. Đối chiếu thiết kế hoàn tiền

Áp dụng dữ kiện và giả định ở mục 12. Nhóm thiết kế nói:

> Chỉ cần khóa nút hoàn và kiểm tra tổng hoàn không vượt 900.000 đồng. RF-02 gửi trùng vẫn có thể tính thêm vì tổng 700.000 đồng chưa vượt đơn hàng. Nếu timeout thì tạo mã mới và gửi lại để chắc chắn khách được hoàn.

Hãy:

1. Chỉ ra kết quả tài chính đúng và sai nếu tính bản trùng.
2. Nêu những yêu cầu kết quả bị bỏ sót trong lập luận.
3. Chọn các tình huống cần đi qua ở mức thiết kế và kiểm chứng trên bản thực thi.
4. Ghi rõ thông tin phải xác nhận từ bên tích hợp trước khi chốt phương án; không tự thêm một năng lực API có sẵn.
5. Viết kết luận có phạm vi, tránh vừa coi thiết kế đã đạt vừa bảo đảm tác động tài chính thực tế khi chưa có bằng chứng.

## 17. Gợi ý tự đối chiếu

### A. Chuẩn bị cơ sở và phạm vi

Cần nhận diện bản yêu cầu/quy tắc có hiệu lực, nguyên mẫu, sơ đồ xử lý, dữ liệu và đặc tả liên quan; biết người nào có quyền xác nhận từng phần. Cần làm rõ “chuyển sang làm” là cho phép phát triển một phần, chốt thiết kế, lập đường cơ sở hay một quyết định khác.

Mục tiêu sử dụng có thể gồm người lập nhận biết lỗi và bước sửa, bổ sung đúng chứng từ, người duyệt tìm được phiếu thuộc trách nhiệm, người quản lý hiểu được tình trạng chờ. Với mỗi mục tiêu, xác định vai trò, bối cảnh, tác vụ và kết quả; ngưỡng chưa có thì ghi cần xác nhận.

Ngoài ảnh cần xem luồng trạng thái, bảng quy tắc, đường xử lý có thẩm quyền, mô hình dữ liệu/lịch sử, hợp đồng giao tiếp nếu có, quy tắc quyền, công thức báo cáo và kế hoạch kiểm chứng chất lượng. Không cần tất cả ở độ sâu như nhau cho mọi phiên; cần đủ cho phạm vi quyết định đang yêu cầu.

Có thể đối chiếu ngay thứ tự số tiền → chứng từ → cấp, tính nguyên dương và dấu biên 20.000.000 đồng nếu nguyên mẫu/luồng cung cấp phần mô tả đó. Chưa thể xác nhận bản triển khai, mọi quyền, tải hoặc khả năng hoàn thành tác vụ chỉ từ sự tồn tại của các trang.

Một phản hồi phù hợp có thể ghi: “Đã nhận nguyên mẫu phiên bản X để đối chiếu các phần R1–R3; cần bổ sung luồng xử lý và cơ sở R4–R6 trước khi kết luận toàn bộ phạm vi. Kết luận theo từng phần và thẩm quyền chấp thuận sẽ được ghi riêng.” Không tự ghi X là một phiên bản có thật; đó là dấu giữ chỗ cần điền trong hồ sơ.

### B. Đối chiếu D-C

| Phần D-C | Nhận định có căn cứ |
|---|---|
| Kiểm tra số nguyên dương trước bước khác | Phù hợp R1 trong mô tả; còn phải kiểm chứng bản thực thi và các đường nhận thuộc phạm vi |
| Tạo cấp tạm trước kiểm tra chứng từ | Không phù hợp R2. Tên “tạm” và việc ẩn trên màn hình không thay thứ tự bắt buộc |
| Dưới/từ 20.000.000 đồng | Phù hợp R3 trong bảng quy tắc đang xem; cần đồng bộ nơi thực thi và ca biên |
| Giữ phân công đầu/các lần sửa, thiếu sự kiện bắt đầu | Đã có phần hỗ trợ lịch sử R4; chưa đủ nguồn cho chờ R6, cần làm rõ định nghĩa/ghi nhận sự kiện bắt đầu |
| Mọi tài khoản thấy mọi phiếu | Chưa đủ cơ sở đánh giá quyền vì chính sách chưa được xác nhận; cần làm rõ phạm vi và kiểm chứng. Không thể coi đã đáp ứng đúng phạm vi |
| Màu đỏ không giải thích và mục tiêu chưa rõ | Cần làm rõ nghĩa, người dùng và tác vụ; không tự chấp thuận hoặc loại chỉ từ sở thích màu; đánh giá khả năng tiếp cận trong phạm vi |

Một phát hiện hoàn chỉnh có thể theo mẫu F2: nêu D-C, R2, phiếu nguyên dương nhưng thiếu chứng từ, bước tạo cấp tạm và tác động, kết luận không phù hợp trình tự, yêu cầu sửa và bằng chứng chưa tạo cấp/phân công trước khi đủ điều kiện. Phần chủ xử lý/thời hạn cần được phân công, không tự bịa rằng đã có người nhận.

Không có ma trận quyền thì chưa thể kết luận một chính sách cụ thể bị vi phạm theo điều khoản tưởng tượng. Tuy nhiên, việc chưa rõ quyền là điểm cần xử lý trước khi chấp thuận phần liên quan; không xem đăng nhập là đủ quyền với mọi phiếu. Nếu có dữ liệu nhạy cảm hoặc kiểm soát khác trong phạm vi, phải làm rõ từ nguồn có thẩm quyền thay vì tự đặt chính sách.

Bảy giá trị tiền × hai trạng thái chứng từ = **14 ca**:

- 0, -10, 1,5 là ba giá trị không hợp lệ, kết hợp hai trạng thái = **sáu ca** dừng do số tiền, không chọn cấp.
- 1, 19.999.999, 20.000.000, 20.000.001 là bốn giá trị hợp lệ; chứng từ thiếu = **bốn ca** trả bổ sung trước chọn cấp.
- Bốn giá trị hợp lệ, chứng từ đủ = **bốn ca** chọn cấp: hai giá trị đầu thuộc trưởng bộ phận, hai giá trị còn lại thuộc giám đốc.

Tổng 6 + 4 + 4 = 14. Đây là phạm vi tập ca cho dữ kiện được nêu, không chứng minh bao phủ mọi định dạng, vai trò, đồng thời hoặc lỗi tích hợp.

### C. Kết quả và giới hạn của hai bộ dữ liệu

Nhóm đủ điều kiện REPORT-01 gồm A1–A4; A2 sai cấp ban đầu. Tỷ lệ **1/4 = 25%**. A5 là lỗi kiểm soát đầu vào vì thiếu chứng từ mà vẫn được phân công, cần báo riêng. Không thêm A5 vào mẫu số để thành 1/5.

A1 chờ 10 phút; A2 chờ 20 phút từ 09:05 đến 09:25. Sửa lúc 09:15 không đặt lại mốc đầu. Trung bình của hai phiếu có đủ mốc = (10 + 20)/2 = **15 phút**.

A3 chưa bắt đầu, tuổi chờ tại 10:00 = **40 phút**. A4 đã bắt đầu nhưng thiếu mốc, nên chưa tính được chờ. Hai trạng thái này khác nhau; không biến thành không phút hoặc gộp thành chưa bắt đầu.

Số 15 phút chỉ mô tả hai phiếu đủ điều kiện đã bắt đầu và có đủ mốc. Nó không mô tả toàn bộ bốn phiếu hoặc nhóm có lỗi đầu vào A5. Không có ngưỡng chờ hoặc số liệu trước nên không kết luận đã đạt mục tiêu chờ hay giảm chờ.

Cấp hiện tại đúng không xóa lỗi ban đầu A2. Báo cáo “100% hiện đúng” nếu được tính đúng cho một câu hỏi khác vẫn không trả lời tỷ lệ sai cấp ban đầu; càng không chứng minh không có lỗi lịch sử hoặc kiểm soát đầu vào.

Với USE-01, phải tách **ba người tự hoàn thành, hai người hoàn thành sau trợ giúp và một người không hoàn thành đúng**. Gộp năm người thành một tỷ lệ thành công không trợ giúp làm đổi nghĩa. Không có tiêu chí nghiệm thu trước phiên thì chưa gắn nhãn đạt; mẫu sáu người và điều kiện cụ thể không cho một ước lượng chính xác về toàn bộ người dùng.

Có thể ghi vấn đề cần cải thiện/kiểm chứng về thông điệp và đường bổ sung, với giới hạn mẫu. Cần ngưỡng được xác nhận nếu muốn quyết định theo một tỷ lệ hoặc thời gian tác vụ, và bằng chứng khác nếu muốn kết luận về hiệu năng, quyền hoặc tác động kinh doanh sau thay đổi.

### D. Hoàn tiền gửi trùng

Tổng đúng **500.000 đồng**, còn lại **400.000 đồng**. Nếu tính thêm RF-02 thì tổng sai **700.000 đồng**, còn lại **200.000 đồng**. Kiểm tra tổng không vượt 900.000 đồng không phát hiện được việc cùng ý định bị tác động hai lần.

Thiết kế bỏ sót nhận dạng cùng ý định qua nhiều lần gửi, tính riêng hai ý định hợp lệ, trạng thái chưa biết và đối soát kết quả bên ngoài. Khóa nút chỉ bảo vệ một tương tác, chưa bao phủ đường gọi khác hoặc gửi lại.

Cần đi qua bản gửi trùng RF-02, gửi đồng thời, cùng mã khác nội dung, timeout sau khi gửi, kết quả đến muộn, khởi động lại giữa các bước và đối soát trạng thái/tổng tiền. Danh sách kịch bản cần được chốt theo phạm vi thực; một tên cơ chế không tự thay bằng chứng từng tình huống.

Thông tin cần xác nhận gồm mã ý định và phạm vi duy nhất, bên tạo mã, năng lực nhận dạng/truy vấn/thông báo của bên thanh toán, vòng đời trạng thái, quy tắc gửi lại, dữ liệu cần giữ và người xử lý ngoại lệ. Không tự khẳng định một API thực tế hỗ trợ mọi khả năng này.

Timeout không chứng minh chưa hoàn. Tự tạo mã mới có thể làm mất liên kết với ý định ban đầu và tạo tác động bổ sung. Cần giữ dấu vết, xác định/đối soát trạng thái theo giao tiếp đã thống nhất trước khi thực hiện bước có thể tạo thêm hoàn.

Kết luận phù hợp: phương án mô tả **chưa đủ để đáp ứng yêu cầu cùng ý định không tạo thêm tác động**, và lập luận cho phép cộng RF-02 là không phù hợp dữ kiện. Cần bổ sung thiết kế, xác nhận phụ thuộc và kế hoạch kiểm chứng. Chưa có bằng chứng thực thi để kết luận tác động tài chính thực tế đã xảy ra đúng hoặc sai trên một hệ thống thật.

## 18. Mẫu hồ sơ đối chiếu và cách sử dụng

Một hồ sơ ngắn có thể gồm phần chung và bảng phát hiện.

| Phần chung | Nội dung cần ghi |
|---|---|
| Mục đích | Quyết định cần được hỗ trợ bởi hoạt động đối chiếu |
| Phạm vi | Yêu cầu, tác vụ, vai trò, dữ liệu và hệ thống thuộc phiên xem xét |
| Phiên bản | Cơ sở yêu cầu, quy trình, quy tắc, nguyên mẫu và thiết kế liên quan |
| Bối cảnh sử dụng | Ai làm gì, điều kiện bắt đầu, kết quả hoàn thành và giới hạn |
| Cách thực hiện | Đọc tài liệu, đi qua kịch bản, thử nguyên mẫu, kiểm tra bản triển khai hoặc phân tích dữ liệu |
| Bằng chứng | Mã/liên kết, thời điểm, phiên bản, điều kiện và người cung cấp |
| Kết luận theo phần | Phù hợp, không phù hợp, chưa đủ bằng chứng hoặc cần làm rõ cơ sở |
| Giới hạn | Kịch bản chưa xem, giả định chưa xác nhận, điều không được suy rộng |
| Trách nhiệm và quyết định | Người xử lý, kiểm chứng, người có quyền xác nhận và bước tiếp theo |

Bảng phát hiện có thể dùng các cột: **mã — yêu cầu/mục tiêu — kịch bản — quan sát — sai lệch/thiếu — ảnh hưởng — đầu ra cần có — chủ xử lý — bằng chứng/tiêu chí đóng — trạng thái**.

Trước khi chốt hồ sơ, kiểm tra rằng mọi kết luận đều dẫn về đúng tiêu chí và bằng chứng, các điểm chưa rõ vẫn nhìn thấy, và không có phê duyệt nào được suy ra chỉ từ việc đã tham dự hoặc đã xem tài liệu. Sau khi có bản sửa, cập nhật kết quả theo phiên bản mới và giữ lịch sử.

Đối chiếu thiết kế có ích khi nó nối được điều bắt buộc với công việc thật của người dùng và cách kiểm chứng. Khi một phần đã rõ, nhóm biết có thể tiếp tục ở đâu; khi còn thiếu hoặc mâu thuẫn, nhóm biết phải xử lý điều gì, ai cần quyết định và bằng chứng nào sẽ làm cho kết luận đủ chắc trong đúng phạm vi.
