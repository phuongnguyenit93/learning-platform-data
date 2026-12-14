# Phân biệt không biết kết quả đúng với sản phẩm đã có lỗi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **test oracle** là gì và vì sao một ca kiểm thử cần căn cứ để xác định kết quả đúng.
2. Phân biệt tình huống chưa biết kết quả mong đợi với tình huống đã có bằng chứng sản phẩm hoạt động sai.
3. Đánh giá độ tin cậy, tính độc lập và phạm vi áp dụng của nguồn xác định kết quả.
4. Xử lý yêu cầu mơ hồ, thiếu dữ liệu tham chiếu hoặc hệ thống có kết quả không xác định duy nhất.
5. Sử dụng bất biến, quan hệ biến đổi, so sánh độc lập và đánh giá chuyên gia khi không thể xác định một kết quả đơn giản.
6. Ghi nhận đúng PASS, FAIL, INCONCLUSIVE hoặc BLOCKED và báo cáo rõ phần đã biết, chưa biết cùng bằng chứng hiện có.

## 1. Một kết quả khác dự đoán có luôn là lỗi không?

Giả sử một ứng dụng tính phí giao hàng. Người kiểm thử nhập khoảng cách 10 km, hệ thống hiển thị 25.000 đồng. Người kiểm thử nghĩ rằng phí phải là 20.000 đồng và đánh dấu FAIL.

Nhưng căn cứ nào cho thấy 20.000 đồng là đúng?

- Yêu cầu có quy định công thức tính phí không?
- Có bảng giá được chủ sản phẩm phê duyệt không?
- Phí có phụ thuộc khu vực, trọng lượng, thời điểm hoặc loại dịch vụ không?
- Người kiểm thử có đang dùng bảng giá cũ không?

Nếu không có căn cứ đáng tin cậy, chênh lệch giữa con số dự đoán và kết quả thực tế chưa đủ chứng minh sản phẩm có lỗi. Có thể người kiểm thử hiểu sai chính sách, có thể yêu cầu thiếu thông tin, hoặc có thể phần mềm thật sự tính sai. Cần làm rõ trước khi kết luận.

Ngược lại, nếu quy tắc đã được phê duyệt là “10 km có phí 20.000 đồng” và hệ thống trả 25.000 đồng trong đúng điều kiện áp dụng, ta có cơ sở xác định sai lệch.

Đây là hai tình huống khác nhau:

- **Chưa biết kết quả đúng:** chưa có nguồn đủ tin cậy để xác định kết quả mong đợi cho tình huống đang xét.
- **Sản phẩm có biểu hiện sai:** đã có kỳ vọng đáng tin cậy, đã quan sát kết quả thực tế và hai bên không khớp.

Trong kiểm thử, không chỉ cần biết cách tạo đầu vào và chạy thao tác. Người kiểm thử còn phải biết dựa vào đâu để kết luận kết quả là đúng hay sai.

## 2. Test oracle là gì?

**Test oracle** là nguồn, phương pháp hoặc cơ chế giúp xác định kết quả thực tế có đúng với kết quả mong đợi hay không. Oracle có thể là một tài liệu được phê duyệt, phép tính độc lập, mô hình tham chiếu, tập dữ liệu chuẩn, quy tắc bất biến, quan hệ giữa nhiều lần chạy hoặc đánh giá của chuyên gia.

Một oracle trả lời câu hỏi: **Với đầu vào, trạng thái và điều kiện này, kết quả nào được chấp nhận?**

Ví dụ:

- Với phép cộng, oracle có thể là phép tính độc lập: 2 + 3 phải bằng 5.
- Với quy tắc giảm giá, oracle có thể là chính sách giá đã được phê duyệt.
- Với API, oracle có thể là hợp đồng quy định mã phản hồi và cấu trúc dữ liệu.
- Với luồng đặt hàng, oracle có thể gồm trạng thái đơn, tồn kho và quy tắc không tạo đơn trùng.
- Với hệ thống gợi ý, oracle có thể là tiêu chí đánh giá chất lượng theo tập dữ liệu và ngưỡng đã thống nhất, thay vì một kết quả duy nhất cho từng người dùng.

### 2.1. Oracle khác gì expected result?

**Expected result** là kết quả mong đợi được ghi trong ca kiểm thử. **Test oracle** là căn cứ hoặc cách thức dùng để xác định expected result đó.

Ví dụ:

| Thành phần | Nội dung |
| --- | --- |
| Cơ sở | Chính sách giảm 10% khi giỏ hàng đạt ít nhất 200.000 đồng. |
| Oracle | Áp dụng công thức độc lập theo chính sách đã phê duyệt. |
| Input | Giỏ hàng có giá trị trước giảm là 200.000 đồng. |
| Expected result | Số tiền giảm là 20.000 đồng. |
| Actual result | Hệ thống hiển thị số tiền giảm là 18.000 đồng. |
| Kết luận | FAIL nếu tiền điều kiện và cách tính đã được xác minh. |

Một expected result được viết trong test case không tự động trở thành oracle đáng tin cậy. Nếu người viết tự đoán con số, sao chép kết quả từ chính ứng dụng hoặc dùng tài liệu lỗi thời, ca kiểm thử có thể so sánh rất chính xác nhưng vẫn đưa ra kết luận sai.

### 2.2. Oracle có thể là nguồn hay phương pháp

Oracle không nhất thiết là một người hoặc một file. Có thể là:

- **Nguồn có thẩm quyền:** yêu cầu, quy tắc nghiệp vụ, hợp đồng hoặc quyết định đã phê duyệt.
- **Phép tính độc lập:** tính lại kết quả bằng cách khác với cách triển khai của sản phẩm.
- **Mô hình tham chiếu:** mô hình đơn giản, được kiểm chứng để dự đoán hành vi.
- **Dữ liệu chuẩn (golden data):** tập đầu vào và kết quả đã được xác nhận.
- **Thuộc tính bất biến:** điều kiện phải luôn đúng dù chưa biết toàn bộ kết quả cụ thể.
- **Quan hệ biến đổi (metamorphic relation):** quan hệ giữa kết quả của nhiều lần chạy với các đầu vào có liên hệ.
- **So sánh vi sai (differential testing):** đối chiếu nhiều triển khai độc lập hoặc phiên bản được tin cậy.
- **Đánh giá của chuyên gia/người dùng:** nhận định có tiêu chí và bối cảnh rõ cho những kết quả khó mô tả bằng một giá trị chính xác.

Một ca có thể sử dụng nhiều oracle bổ sung cho nhau. Ví dụ, kết quả tiền hàng có thể được tính độc lập, trong khi trạng thái thanh toán được xác minh theo hợp đồng API và quy tắc giao dịch.

## 3. Phân biệt thiếu oracle với defect và failure

Các thuật ngữ cần được dùng đúng để báo cáo không nhầm lẫn giữa điều chưa biết và hành vi sai.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Oracle gap / thiếu căn cứ đánh giá** | Chưa có nguồn hoặc phương pháp đủ tin cậy để xác định kết quả mong đợi. | Yêu cầu nói “phí giao hợp lý” nhưng không định nghĩa công thức hoặc ngưỡng. |
| **Failure / biểu hiện sai khi thực thi** | Hành vi quan sát được không đáp ứng kỳ vọng đã xác định. | Phí được quy định là 20.000 đồng nhưng hệ thống trả 25.000 đồng. |
| **Defect / lỗi trong sản phẩm** | Khiếm khuyết trong yêu cầu, thiết kế, mã, dữ liệu hoặc cấu hình có thể gây ra failure. | Công thức trong mã dùng sai ngưỡng so với chính sách. |
| **Error / sai sót của con người** | Hành động hoặc quyết định sai của con người có thể tạo defect. | Developer nhập nhầm ngưỡng 250.000 thay vì 200.000. |

Không phải mọi defect đều tạo failure trong mọi lần chạy. Một lỗi có thể chỉ xuất hiện với dữ liệu, trạng thái hoặc môi trường nhất định. Ngược lại, một failure có thể do cấu hình, môi trường hoặc dữ liệu thay vì mã nguồn. Cần điều tra nguyên nhân trước khi khẳng định vị trí defect.

### 3.1. Không biết expected result không có nghĩa hệ thống PASS

Nếu không có oracle, nhóm cũng không thể kết luận sản phẩm đúng. Trạng thái phù hợp có thể là **INCONCLUSIVE** (chưa đủ căn cứ kết luận) hoặc **BLOCKED** (không thể thực hiện/đánh giá vì thiếu điều kiện thiết yếu), theo quy ước của nhóm.

Ví dụ, yêu cầu nói hệ thống phải “tối ưu tuyến giao hàng”. Một lần chạy trả về tuyến A dài 12 km. Người kiểm thử chưa có tiêu chí tối ưu, bản đồ tham chiếu, giới hạn giao thông hoặc cách tính chi phí. Không thể kết luận PASS chỉ vì ứng dụng trả về một tuyến; cũng không thể kết luận FAIL chỉ vì người kiểm thử nghĩ tuyến B ngắn hơn.

Việc cần làm là xác định chủ sở hữu yêu cầu, tiêu chí tối ưu, dữ liệu bản đồ và điều kiện so sánh. Trong lúc chờ làm rõ, ghi nhận kết quả quan sát và khoảng trống oracle.

### 3.2. Có oracle không có nghĩa mọi kết quả bất thường đều là defect sản phẩm

Ngay cả khi expected result rõ, cần xác minh:

- Dữ liệu đầu vào có đúng không?
- Tiền điều kiện có được đáp ứng không?
- Có dùng đúng phiên bản, cấu hình và môi trường không?
- Thời điểm hoặc trạng thái bên ngoài có làm thay đổi kết quả không?
- Phép đo có chính xác và đủ tin cậy không?

Nếu ca được chạy sai dữ liệu, kết quả không đại diện cho hành vi cần kiểm tra. Nếu môi trường ngừng hoạt động, ca có thể BLOCKED. Nếu phần mềm trả kết quả sai trong điều kiện hợp lệ, đó mới là bằng chứng cho failure.

## 4. Những nguồn oracle thường dùng

### 4.1. Yêu cầu và quy tắc đã được phê duyệt

Đây thường là nguồn chính cho hành vi nghiệp vụ:

- User story và acceptance criteria.
- Quy tắc nghiệp vụ có mã, chủ sở hữu và phiên bản.
- Hợp đồng API hoặc giao thức.
- Chính sách giá, quyền, giới hạn và quy trình.
- Tiêu chuẩn hoặc quy định áp dụng cho sản phẩm.

Khi sử dụng, phải kiểm tra phiên bản, phạm vi và thẩm quyền. Một email trao đổi cũ hoặc mockup chưa được duyệt có thể hữu ích để đặt câu hỏi, nhưng chưa chắc là nguồn quyết định.

### 4.2. Phép tính hoặc mô hình độc lập

Với công thức có thể xác định, người kiểm thử có thể tính kết quả bằng bảng tính, công thức tham chiếu hoặc một triển khai độc lập.

Ví dụ, chính sách minh họa quy định:

- Tạm tính từ 200.000 đồng trở lên được giảm 10%.
- Mức giảm không vượt 50.000 đồng.
- Phí giao được tính sau giảm và không thuộc cơ sở tính phần trăm.

Giỏ hàng có tạm tính 300.000 đồng:

1. Mức giảm theo tỷ lệ: 300.000 × 10% = 30.000 đồng.
2. Giới hạn giảm: min(30.000, 50.000) = 30.000 đồng.
3. Tiền hàng sau giảm: 270.000 đồng.
4. Nếu phí giao là 20.000 đồng, tổng thanh toán là 290.000 đồng.

Phép tính độc lập giúp tránh dùng chính kết quả của hàm đang kiểm tra làm expected result. Tuy nhiên, công thức tham chiếu cũng có thể sai; cần xác nhận nó phản ánh đúng chính sách và dùng cách tính đủ độc lập.

### 4.3. Golden data và kết quả chuẩn

Golden data là tập dữ liệu có kết quả đã được chuyên gia hoặc nguồn đáng tin cậy xác nhận. Ví dụ:

| Input | Expected result | Nguồn xác nhận |
| --- | --- | --- |
| Giỏ 100.000 đồng, không mã giảm | Không giảm giá | Chính sách giá phiên bản 3 |
| Giỏ 200.000 đồng, mã SAVE10 hợp lệ | Giảm 20.000 đồng | Chủ sản phẩm phê duyệt |
| Giỏ 300.000 đồng, mã SAVE10 hợp lệ | Giảm 30.000 đồng | Bảng tính đối chiếu đã xác nhận |

Golden data hữu ích cho hồi quy và kiểm tra kết quả ổn định. Nhưng tập dữ liệu cần được quản lý phiên bản. Khi chính sách thay đổi, nhóm phải đánh giá lại các expected result thay vì cập nhật hàng loạt chỉ để làm test xanh.

### 4.4. Hợp đồng và mô hình trạng thái

Hợp đồng API có thể xác định status code, trường bắt buộc, kiểu dữ liệu và error code. Mô hình trạng thái có thể xác định những chuyển trạng thái được phép.

Ví dụ, đơn hàng PENDING_PAYMENT được chuyển sang PAID khi thanh toán thành công đã được xác minh. Nếu đơn CANCELLED lại chuyển thành PAID mà không có quy tắc cho phép, bất biến trạng thái có thể bị vi phạm dù không có expected response cụ thể cho từng trường.

### 4.5. Đánh giá của chuyên gia và người dùng

Một số kết quả không có đáp án số duy nhất, như:

- Nội dung thông báo có dễ hiểu không?
- Một kết quả tìm kiếm có hữu ích không?
- Gợi ý có phù hợp nhu cầu không?
- Quy trình có hỗ trợ công việc thực tế không?

Trong trường hợp này, oracle có thể là bộ tiêu chí đánh giá, rubric, nhóm chuyên gia hoặc đại diện người dùng. Cần ghi rõ ai đánh giá, dựa trên tiêu chí nào, có bao nhiêu người đánh giá và cách xử lý bất đồng.

Không nên dùng câu “chuyên gia thấy ổn” làm căn cứ không có cấu trúc. Hãy xác định tiêu chí và bằng chứng để người khác hiểu cách đưa ra kết luận.

## 5. Đánh giá chất lượng của một oracle

Không phải nguồn nào cũng có độ tin cậy như nhau. Trước khi dùng oracle, hãy đánh giá các khía cạnh:

| Tiêu chí | Câu hỏi cần kiểm tra |
| --- | --- |
| **Thẩm quyền** | Nguồn có được người hoặc tổ chức có trách nhiệm phê duyệt không? |
| **Độ rõ ràng** | Có xác định điều kiện, đơn vị, thời điểm, phạm vi và ngoại lệ không? |
| **Tính độc lập** | Oracle có độc lập với cách triển khai đang kiểm tra không? |
| **Tính đầy đủ** | Oracle có bao phủ tình huống, trạng thái và nhánh cần đánh giá không? |
| **Tính nhất quán** | Các nguồn khác có mâu thuẫn với nhau không? |
| **Tính cập nhật** | Nguồn có đúng phiên bản và chính sách hiện hành không? |
| **Khả năng lặp lại** | Người khác có thể áp dụng oracle với cùng dữ liệu và điều kiện không? |
| **Khả năng quan sát** | Có thể thu thập bằng chứng cần thiết để đối chiếu không? |

### 5.1. Oracle yếu vì phụ thuộc chính implementation

Giả sử hàm tính tổng trong ứng dụng trả 290.000 đồng. Test gọi chính hàm đó để tính expected result rồi so sánh với actual result. Hai giá trị luôn giống nhau vì cùng đi qua một logic. Nếu hàm có defect, oracle cũng lặp lại defect đó.

Đây là một dạng **oracle không độc lập**. Cách cải thiện:

- Tính expected result từ công thức đã phê duyệt.
- Dùng dữ liệu chuẩn được xác nhận độc lập.
- So sánh với mô hình tham chiếu khác cách triển khai.
- Kiểm tra các bất biến và quan hệ giữa dữ liệu.

### 5.2. Oracle lỗi thời hoặc mâu thuẫn

Nếu tài liệu A nói ngưỡng giảm giá là 200.000 đồng, tài liệu B nói 250.000 đồng và chưa rõ tài liệu nào mới hơn, không nên chọn một con số theo cảm tính. Ghi nhận mâu thuẫn, xác định chủ sở hữu và nguồn có thẩm quyền, sau đó cập nhật test basis.

Một ca kiểm thử dùng oracle lỗi thời có thể báo FAIL giả hoặc bỏ qua defect thật. Vì vậy, expected result cần gắn với nguồn và phiên bản.

### 5.3. Oracle quá chặt hoặc quá lỏng

- **Quá chặt:** yêu cầu một mã giao dịch phải đúng một chuỗi cố định dù mã được sinh duy nhất ở mỗi lần chạy. Test sẽ FAIL dù hành vi đúng.
- **Quá lỏng:** chỉ kiểm tra response là JSON hợp lệ dù consumer cần trường trạng thái và mã giao dịch cụ thể. Test có thể PASS dù hợp đồng bị vi phạm.

Oracle nên kiểm tra đúng các cam kết cần thiết, cho phép những phần được phép thay đổi và vẫn phát hiện vi phạm có ý nghĩa.

## 6. Xử lý yêu cầu mơ hồ hoặc thiếu căn cứ

Khi chưa biết kết quả đúng, việc đầu tiên là mô tả chính xác khoảng trống. Tránh ghi chung chung “không rõ expected result”.

### 6.1. Phân loại khoảng trống

- **Thiếu quy tắc:** yêu cầu chưa nói điều kiện nào cho phép hoặc từ chối.
- **Thiếu giá trị:** có công thức nhưng thiếu ngưỡng, đơn vị hoặc giới hạn.
- **Thiếu thời điểm:** chưa xác định lúc nào trạng thái hoặc thời hạn có hiệu lực.
- **Thiếu nguồn dữ liệu:** không biết dữ liệu nào là nguồn có thẩm quyền.
- **Mâu thuẫn:** hai tài liệu hoặc hai người sở hữu đưa ra kỳ vọng khác nhau.
- **Không có kết quả đơn nhất:** nhiều đầu ra đều hợp lệ, hoặc kết quả phụ thuộc yếu tố không cố định.
- **Không thể quan sát:** hành vi cần xác minh nhưng hệ thống không cung cấp điểm quan sát đủ tin cậy.

### 6.2. Cách làm rõ

1. Ghi lại input, tiền điều kiện, actual result và môi trường đã dùng.
2. Chỉ ra chính xác thông tin nào đang thiếu hoặc mâu thuẫn.
3. Đưa ví dụ cụ thể để chủ sở hữu thấy các cách hiểu tạo ra kết quả khác nhau.
4. Hỏi đúng người có quyền quyết định quy tắc hoặc nguồn dữ liệu.
5. Ghi quyết định, người xác nhận, phiên bản và ngày hiệu lực.
6. Cập nhật expected result, test case và các ca bị ảnh hưởng.

Ví dụ yêu cầu “phí giao hợp lý theo khoảng cách”:

| Cách hiểu | Input 10 km | Expected result |
| --- | --- | --- |
| 2.000 đồng/km | 10 km | 20.000 đồng |
| 2.500 đồng/km | 10 km | 25.000 đồng |
| Phí cố định theo vùng | 10 km | Có thể là 18.000 đồng |

Ba kết quả có thể đều hợp lý theo một chính sách khác nhau. Người kiểm thử không có quyền tự chọn một chính sách. Cần người sở hữu sản phẩm phê duyệt công thức hoặc bảng phí.

### 6.3. Khi nào ghi INCONCLUSIVE và khi nào ghi BLOCKED?

| Trạng thái | Dùng khi | Ví dụ |
| --- | --- | --- |
| **INCONCLUSIVE** | Đã thực hiện hoặc quan sát được một phần nhưng chưa đủ căn cứ để kết luận đúng/sai. | Hệ thống trả phí 25.000 đồng nhưng yêu cầu chưa quy định công thức. |
| **BLOCKED** | Không thể thực hiện hoặc thu thập bằng chứng thiết yếu do điều kiện vào, môi trường hoặc phụ thuộc chưa sẵn sàng. | Không truy cập được nguồn dữ liệu có thẩm quyền để xác minh giao dịch. |
| **FAIL** | Có expected result đáng tin cậy và actual result đã xác minh khác với kỳ vọng. | Chính sách quy định 20.000 đồng, hệ thống trả 25.000 đồng trong cùng điều kiện. |
| **PASS** | Các điều kiện cần kiểm tra đều được thực thi và actual result đáp ứng oracle. | Phí 20.000 đồng, dữ liệu và điều kiện đúng với chính sách đã duyệt. |

Tên trạng thái có thể khác giữa công cụ. Điều quan trọng là nhóm định nghĩa thống nhất và không biến sự thiếu căn cứ thành PASS hoặc FAIL.

## 7. Khi không có đáp án chính xác: dùng thuộc tính và quan hệ

Nhiều hệ thống không có một expected result duy nhất cho mọi đầu vào. Ta vẫn có thể kiểm tra các thuộc tính phải đúng hoặc quan hệ giữa nhiều lần chạy.

### 7.1. Bất biến (invariant)

Bất biến là điều kiện phải luôn đúng trong phạm vi trạng thái hợp lệ. Ví dụ:

- Tổng tiền không âm.
- Số lượng tồn kho không âm.
- Một request ID không tạo nhiều đơn.
- Số lượng đã giữ không vượt số lượng có thể bán.
- Tổng các khoản phân bổ phải bằng tổng nguồn tiền theo quy tắc.

Giả sử chưa biết chính xác phí giao cho một tuyến đường, nhưng quy tắc đã xác định rằng phí không âm. Nếu hệ thống trả -5.000 đồng, có thể kết luận FAIL dựa trên bất biến, dù chưa biết phí đúng phải là bao nhiêu.

Bất biến không thay thế expected result khi cần kiểm tra giá trị chính xác. Nó cung cấp một oracle một phần: có thể chứng minh một kết quả sai mà chưa đủ thông tin để chứng minh kết quả duy nhất đúng.

### 7.2. Metamorphic testing

**Metamorphic testing** kiểm tra quan hệ giữa đầu ra của nhiều lần chạy khi đầu vào thay đổi theo một cách đã biết. Kỹ thuật này hữu ích khi khó tính expected result chính xác cho từng đầu vào.

Ví dụ với một hàm tính tổng tiền hàng không có giảm giá, thuế hoặc phí:

- Nếu số lượng một sản phẩm tăng từ 2 lên 4 và đơn giá không đổi, tổng tiền dòng hàng phải tăng gấp đôi.
- Nếu thứ tự các dòng hàng thay đổi nhưng nội dung giỏ không đổi, tổng tiền phải giữ nguyên.
- Nếu thêm một dòng hàng có giá bằng 0 và không có phí phụ, tổng tiền không đổi.

Các quan hệ này chỉ hợp lệ khi giả định đi kèm được thỏa mãn. Nếu có giảm giá theo bậc số lượng, tăng gấp đôi số lượng không nhất thiết làm tổng tiền tăng gấp đôi. Vì vậy, phải ghi rõ điều kiện áp dụng và ngoại lệ.

Ví dụ:

~~~python
def test_cart_total_is_independent_of_line_order():
    cart_a = [
        {"sku": "A", "unit_price": 10000, "quantity": 2},
        {"sku": "B", "unit_price": 5000, "quantity": 1},
    ]
    cart_b = list(reversed(cart_a))

    assert calculate_total(cart_a) == calculate_total(cart_b)
~~~

Đây là mã minh họa. Quan hệ cần kiểm tra là tổng không phụ thuộc thứ tự dòng hàng; không cần biết trước con số tổng nếu mục tiêu chỉ là xác minh tính bất biến theo thứ tự.

### 7.3. Property-based testing

**Property-based testing** tạo nhiều đầu vào theo chiến lược hoặc miền dữ liệu rồi kiểm tra một tập thuộc tính tổng quát. Ví dụ:

- Với mọi số lượng hợp lệ, tổng dòng hàng không âm.
- Với mọi giỏ hàng không có phí hoặc giảm giá, hoán vị dòng hàng không làm đổi tổng.
- Với mọi request ID đã xử lý, retry không tạo thêm đơn.
- Với mọi trạng thái tồn kho hợp lệ, số lượng sau khi giữ thành công không âm.

Kỹ thuật này có thể tìm được đầu vào mà người viết test chưa nghĩ tới. Tuy nhiên, property phải xuất phát từ quy tắc có căn cứ. Một thuộc tính sai hoặc quá rộng sẽ tạo nhiều kết luận sai.

Khi công cụ tìm thấy đầu vào gây vi phạm, lưu lại seed và dữ liệu đã thu nhỏ (shrunk input) để có thể tái hiện.

## 8. So sánh vi sai và mô hình tham chiếu

### 8.1. Differential testing

**Differential testing** đưa cùng đầu vào vào hai hoặc nhiều implementation được kỳ vọng có hành vi tương đương rồi so sánh kết quả. Ví dụ:

- So sánh phiên bản mới với phiên bản cũ đã được xác nhận.
- So sánh hai thư viện tính toán độc lập.
- So sánh kết quả trên hai nền tảng có cùng đặc tả.

Nếu các kết quả khác nhau, nhóm có tín hiệu cần điều tra. Nhưng khác biệt chưa tự động chứng minh implementation mới sai: phiên bản cũ có thể đã có defect, hoặc chính sách đã thay đổi.

Trước khi dùng differential testing, cần xác định:

- Các implementation có thực sự phải tương đương không?
- Đầu vào có được chuyển đổi giống nhau không?
- Khác biệt về phiên bản, cấu hình, locale và thời gian đã được kiểm soát chưa?
- Nguồn nào có thẩm quyền nếu hai kết quả khác nhau?

### 8.2. Mô hình tham chiếu

Mô hình tham chiếu (reference model) là một cách biểu diễn độc lập và thường đơn giản hơn của quy tắc cần kiểm tra. Ví dụ, một dịch vụ tính phí phức tạp có thể được đối chiếu với bảng tính tham chiếu do chủ nghiệp vụ xác nhận.

Mô hình tham chiếu hữu ích khi:

- Công thức có thể diễn đạt rõ ràng.
- Có thể triển khai độc lập với hệ thống đang kiểm tra.
- Phạm vi và giả định được tài liệu hóa.
- Có bộ dữ liệu đã được xác nhận để kiểm tra chính mô hình.

Nếu mô hình tham chiếu dùng cùng code hoặc cùng thuật toán có lỗi với sản phẩm, hai bên có thể cùng sai. Tính độc lập cần được đánh giá chứ không chỉ dựa trên việc chạy ở một file khác.

## 9. Oracle cho hệ thống có tính ngẫu nhiên hoặc xác suất

Một số hệ thống không trả về cùng một kết quả cho mọi lần chạy:

- Hệ thống gợi ý có thể xếp hạng khác nhau theo dữ liệu và ngữ cảnh.
- Mô hình học máy có thể tạo văn bản hoặc dự đoán có độ biến thiên.
- Hệ thống phân tán có thể hoàn tất các tác vụ theo thứ tự khác nhau.
- Tìm kiếm có thể trả nhiều kết quả hợp lệ có thứ hạng gần nhau.

Trong các trường hợp này, expected result có thể là một **miền chấp nhận**, một tập thuộc tính hoặc một ngưỡng thống kê, thay vì một chuỗi hoặc con số duy nhất.

### 9.1. Định nghĩa tiêu chí đánh giá trước khi chạy

Ví dụ, với chức năng tìm kiếm sản phẩm:

- Kết quả phải chỉ chứa sản phẩm đang được phép bán.
- Sản phẩm khớp chính xác mã tìm kiếm phải xuất hiện trong nhóm kết quả đầu.
- Thời gian phản hồi phân vị 95 phải dưới ngưỡng đã thống nhất trong môi trường và tải xác định.
- Nếu có nhiều sản phẩm cùng mức liên quan, thứ tự giữa chúng có thể thay đổi trong phạm vi cho phép.

Các tiêu chí này tạo oracle có thể đánh giá mà không cần cố định toàn bộ danh sách và thứ tự kết quả.

### 9.2. Đánh giá mô hình học máy

Với một mô hình phân loại, có thể dùng:

- Tập dữ liệu đánh giá đã gán nhãn và có nguồn rõ.
- Các chỉ số như precision, recall, F1 hoặc tỷ lệ lỗi theo lớp.
- Ngưỡng chấp nhận được phê duyệt theo mục tiêu và rủi ro.
- Kiểm tra sai lệch giữa nhóm dữ liệu và các trường hợp quan trọng.
- Đánh giá của chuyên gia đối với mẫu mà nhãn không hoàn toàn khách quan.

Không nên kết luận một dự đoán riêng lẻ là defect chỉ vì khác với một nhãn có thể chưa chắc chắn. Cần xem chất lượng tập nhãn, độ tin cậy, ngưỡng và tác động. Với lĩnh vực rủi ro cao, yêu cầu về oracle, dữ liệu và người phê duyệt phải chặt chẽ hơn.

### 9.3. Tính không xác định trong hệ thống phân tán

Trong hệ thống phân tán, hai sự kiện có thể đến theo thứ tự khác nhau. Thay vì đòi hỏi một thứ tự tuyệt đối khi thiết kế không cam kết, có thể kiểm tra:

- Cuối cùng hệ thống hội tụ về trạng thái hợp lệ.
- Không tạo tác động nghiệp vụ trùng.
- Mọi sự kiện hợp lệ đều được xử lý trong thời hạn quy định.
- Không có trạng thái trung gian trái bất biến vượt quá giới hạn cho phép.

Oracle cần phản ánh hợp đồng thực tế. Không nên coi sự khác biệt về thứ tự là lỗi nếu hệ thống không cam kết thứ tự đó; ngược lại, nếu hợp đồng yêu cầu thứ tự, phải kiểm tra đúng cam kết.

## 10. Ví dụ hoàn chỉnh: đánh giá phí giao hàng

### 10.1. Yêu cầu ban đầu

Tài liệu chỉ ghi:

> Phí giao hàng được tính dựa trên khoảng cách và loại dịch vụ.

Người kiểm thử chọn:

- Khoảng cách: 10 km.
- Loại dịch vụ: tiêu chuẩn.
- Actual result: 25.000 đồng.

Người kiểm thử chưa có bảng giá hoặc công thức. Đây là **oracle gap**, không phải bằng chứng đủ để tạo defect.

### 10.2. Làm rõ nguồn đánh giá

Chủ sản phẩm xác nhận quy tắc minh họa:

- Dịch vụ tiêu chuẩn có phí cơ bản 5.000 đồng.
- Mỗi km trọn vẹn tính thêm 2.000 đồng.
- Khoảng cách được làm tròn lên đến km tiếp theo.
- Khu vực phụ thu 3.000 đồng nếu địa chỉ thuộc vùng ngoại lệ.
- Tổng phí không âm.

Với 10 km trong khu vực thông thường:

Phí = 5.000 + (10 × 2.000) = 25.000 đồng.

Actual result 25.000 đồng khớp oracle; ca PASS nếu điều kiện địa chỉ, dịch vụ và phiên bản chính sách đúng.

### 10.3. Chọn dữ liệu biên

| Dữ liệu | Expected result |
| --- | --- |
| 0 km | Cần làm rõ có cho phép giao cùng địa điểm hay không; không tự suy đoán. |
| 1 km, vùng thường | 7.000 đồng |
| 1,1 km, vùng thường | 9.000 đồng do làm tròn lên 2 km |
| 10 km, vùng thường | 25.000 đồng |
| 10 km, vùng phụ thu | 28.000 đồng |
| Dịch vụ không tồn tại | Từ chối theo hợp đồng, không tính phí mặc định |

Giá trị 0 km là một câu hỏi mở nếu quy tắc chưa định nghĩa. Các giá trị khác có thể tính được từ chính sách đã xác nhận.

### 10.4. Kết luận theo từng tình huống

| Tình huống | Kết quả | Lý do |
| --- | --- | --- |
| 10 km, vùng thường, hệ thống trả 25.000 đồng | PASS | Khớp công thức đã duyệt. |
| 10 km, vùng thường, hệ thống trả 28.000 đồng | FAIL | Actual khác expected; nếu địa chỉ không thuộc vùng phụ thu và dữ liệu đúng. |
| 0 km, hệ thống trả 5.000 đồng | INCONCLUSIVE | Chưa có quy tắc cho khoảng cách 0 km. |
| Không tải được bảng phí tham chiếu trong lúc chạy | BLOCKED hoặc INCONCLUSIVE theo ảnh hưởng | Không thể xác minh oracle thiết yếu; ghi rõ điều gì đã và chưa thực hiện. |

Ví dụ này cho thấy cùng một actual result có thể được đánh giá khác nhau tùy oracle. Điều quan trọng là không gắn nhãn lỗi trước khi kiểm tra căn cứ và điều kiện.

## 11. Quy trình đánh giá một kết quả kiểm thử

~~~mermaid
flowchart TD
    A["Ghi nhận input, precondition và actual result"] --> B{"Có oracle áp dụng cho tình huống?"}
    B -->|"Không"| C["Ghi oracle gap, hỏi nguồn có thẩm quyền"]
    C --> D["INCONCLUSIVE hoặc BLOCKED"]
    B -->|"Có"| E["Xác minh phiên bản, phạm vi và điều kiện"]
    E --> F{"Dữ liệu và môi trường hợp lệ?"}
    F -->|"Không"| G["Sửa setup hoặc ghi BLOCKED"]
    F -->|"Có"| H["Đối chiếu actual với oracle"]
    H --> I{"Có vi phạm kỳ vọng/bất biến?"}
    I -->|"Không"| J["PASS trong phạm vi đã kiểm tra"]
    I -->|"Có"| K["FAIL, lưu bằng chứng và điều tra defect"]
~~~

### 11.1. Trình tự kiểm tra

1. **Xác định điều cần chứng minh:** ca kiểm tra quy tắc, trạng thái, hiệu năng hay trải nghiệm nào?
2. **Tìm oracle:** nguồn có thẩm quyền hoặc phương pháp độc lập nào quyết định kết quả?
3. **Kiểm tra phạm vi:** oracle có áp dụng cho phiên bản, vai trò, dữ liệu và thời điểm này không?
4. **Xác minh tiền điều kiện:** dữ liệu, cấu hình, quyền và môi trường đã đúng chưa?
5. **Thực thi và quan sát:** ghi actual result, thời điểm, request ID và bằng chứng.
6. **Đối chiếu:** so sánh actual với expected hoặc thuộc tính đã định nghĩa.
7. **Phân loại:** PASS, FAIL, INCONCLUSIVE hoặc BLOCKED theo căn cứ.
8. **Theo dõi:** nếu FAIL, ghi defect; nếu thiếu oracle, giao câu hỏi cho chủ sở hữu; nếu BLOCKED, xử lý điều kiện vào.

### 11.2. Ghi rõ phạm vi kết luận

Một kết quả PASS chỉ có nghĩa các điều kiện đã kiểm tra đáp ứng oracle trong phạm vi của ca và lần chạy. Nó không chứng minh mọi đầu vào, mọi môi trường hoặc mọi tình huống đều đúng.

Tương tự, một lần FAIL chứng minh có sai lệch ở điều kiện đã quan sát, nhưng chưa tự động xác định nguyên nhân gốc hoặc vị trí defect. Cần giữ bằng chứng và điều tra thêm.

## 12. Mẫu ghi nhận oracle và kết quả

Có thể dùng mẫu sau trong test case hoặc báo cáo thực thi:

| Trường | Nội dung cần ghi |
| --- | --- |
| Test case ID / Run ID | Mã ca và mã lần chạy. |
| Mục tiêu | Khẳng định hoặc quy tắc cần xác minh. |
| Test basis | Yêu cầu, quy tắc, hợp đồng hoặc tài liệu tham chiếu. |
| Oracle | Phép tính, mô hình, tập dữ liệu hoặc người đánh giá. |
| Phiên bản oracle | Phiên bản tài liệu, ngày hiệu lực hoặc commit. |
| Tiền điều kiện | Trạng thái ban đầu và điều kiện áp dụng. |
| Input | Giá trị, định dạng, đơn vị và định danh. |
| Actual result | Kết quả quan sát, không diễn giải thay cho bằng chứng. |
| Evidence | Ảnh, log, API, trace, dữ liệu hoặc phép tính độc lập. |
| Kết luận | PASS, FAIL, INCONCLUSIVE hoặc BLOCKED. |
| Khoảng trống/rủi ro | Điều chưa được xác minh hoặc giả định còn lại. |
| Người quyết định | Người phê duyệt quy tắc hoặc chấp nhận rủi ro khi cần. |

### 12.1. Ví dụ ghi nhận ngắn

**TC-SHIP-03 — Phí giao 10 km, dịch vụ tiêu chuẩn**

- Test basis: chính sách phí giao phiên bản 2, được chủ sản phẩm phê duyệt.
- Oracle: công thức độc lập 5.000 + 2.000 × số km sau làm tròn lên.
- Input: khoảng cách 10 km, khu vực thường, dịch vụ tiêu chuẩn.
- Expected: 25.000 đồng.
- Actual: 28.000 đồng.
- Điều kiện: địa chỉ đã xác minh không thuộc vùng phụ thu; build và cấu hình đúng.
- Evidence: request ID, response, bản ghi địa chỉ test và phép tính tham chiếu.
- Kết luận: FAIL; cần điều tra việc áp dụng phụ thu hoặc công thức tính.

Nếu chưa xác minh được vùng địa chỉ, kết luận phải chờ vì có thể phí phụ thu là hợp lệ. Ghi rõ phần chưa xác minh thay vì che giấu điều kiện.

## 13. Những lỗi thường gặp khi dùng oracle

| Cách làm | Rủi ro | Cách cải thiện |
| --- | --- | --- |
| Tự đoán expected result | Tạo defect giả hoặc bỏ qua defect thật. | Dẫn nguồn có thẩm quyền hoặc ghi oracle gap. |
| Dùng actual result làm expected | Test lặp lại cùng lỗi với sản phẩm. | Dùng phép tính hoặc nguồn độc lập. |
| Dùng tài liệu cũ | So sánh theo chính sách đã hết hiệu lực. | Gắn phiên bản và ngày hiệu lực của test basis. |
| Chỉ kiểm tra schema | Bỏ sót ý nghĩa nghiệp vụ và quan hệ giữa trường. | Kiểm tra semantics, bất biến và quy tắc trạng thái. |
| Đòi một kết quả duy nhất cho hệ thống ngẫu nhiên | Báo FAIL giả do biến thiên hợp lệ. | Dùng miền chấp nhận, rubric hoặc ngưỡng thống kê. |
| Cho rằng thiếu oracle là PASS | Báo cáo quá mức về chất lượng. | Dùng INCONCLUSIVE/BLOCKED và nêu khoảng trống. |
| Cho rằng mọi bất thường đều là defect sản phẩm | Không phân biệt lỗi môi trường, dữ liệu hoặc setup. | Xác minh điều kiện, phiên bản và nguồn quan sát. |
| Dùng mô hình tham chiếu cùng logic với sản phẩm | Hai bên có thể cùng sai. | Đánh giá tính độc lập và xác nhận mô hình bằng dữ liệu riêng. |
| Cập nhật golden data để làm test xanh | Có thể hợp thức hóa regression. | Chỉ cập nhật sau khi thay đổi yêu cầu được phê duyệt. |
| Không ghi phạm vi kết luận | Người đọc hiểu PASS/FAIL rộng hơn thực tế. | Nêu rõ đầu vào, môi trường, oracle và giới hạn. |

## 14. Checklist trước khi kết luận PASS hoặc FAIL

### Oracle và test basis

- [ ] Có nguồn hoặc phương pháp xác định expected result.
- [ ] Nguồn có thẩm quyền và đúng phiên bản.
- [ ] Điều kiện, đơn vị, thời điểm và ngoại lệ được xác định.
- [ ] Oracle đủ độc lập với implementation đang kiểm tra.
- [ ] Nếu không có kết quả duy nhất, đã xác định thuộc tính hoặc miền chấp nhận phù hợp.

### Dữ liệu và môi trường

- [ ] Input đúng định dạng, đơn vị và giá trị.
- [ ] Tiền điều kiện đã được xác minh.
- [ ] Phiên bản, cấu hình và phụ thuộc đúng phạm vi.
- [ ] Thời điểm và trạng thái có thể ảnh hưởng kết quả đã được ghi nhận.

### Bằng chứng và kết luận

- [ ] Actual result được ghi lại cụ thể.
- [ ] Điểm quan sát đủ tin cậy.
- [ ] Đã phân biệt quan sát với suy luận.
- [ ] Kết luận chỉ bao phủ phạm vi đã kiểm tra.
- [ ] Nếu thiếu căn cứ, đã ghi INCONCLUSIVE/BLOCKED và người cần làm rõ.
- [ ] Nếu FAIL, có bằng chứng so sánh với oracle và thông tin để tái hiện.

## 15. Bài tập thực hành

### Bài tập 1 — Oracle gap hay failure?

Yêu cầu ghi “phí giao hợp lý theo khoảng cách”. Người kiểm thử nhập 10 km, hệ thống trả 25.000 đồng. Người kiểm thử nghĩ đúng phải là 20.000 đồng. Hãy phân loại và nêu bước tiếp theo.

**Gợi ý tự đối chiếu:** Đây là oracle gap vì chưa có công thức hoặc bảng phí được phê duyệt. Ghi actual result và điều kiện, hỏi chủ sở hữu chính sách để xác định oracle. Chưa đủ căn cứ kết luận FAIL.

### Bài tập 2 — Đánh giá tính độc lập

Một test gọi hàm calculateTotal để tính expected, sau đó gọi lại cùng hàm qua API và so sánh hai kết quả. Test này có thể phát hiện hàm tính tổng sai không? Vì sao?

**Gợi ý tự đối chiếu:** Không đáng tin cậy vì expected và actual có thể dùng cùng implementation và cùng defect. Hãy tính expected bằng công thức độc lập đã phê duyệt hoặc dữ liệu chuẩn đã xác nhận, rồi so sánh với API.

### Bài tập 3 — Dùng bất biến khi chưa biết giá trị chính xác

Yêu cầu chưa định nghĩa chính xác phí giao cho một tuyến, nhưng đã xác định phí không được âm. Hệ thống trả -1.000 đồng. Có thể kết luận gì?

**Gợi ý tự đối chiếu:** Có thể kết luận FAIL đối với bất biến phí không âm nếu input, dữ liệu và điều kiện hợp lệ. Chưa thể xác định phí đúng phải là bao nhiêu; cần oracle bổ sung cho giá trị chính xác.

### Bài tập 4 — Metamorphic relation

Một giỏ hàng không có giảm giá, thuế hoặc phí phụ. Hãy đề xuất hai quan hệ biến đổi để kiểm tra tổng tiền mà không cần viết sẵn expected cho từng giỏ.

**Gợi ý tự đối chiếu:** Đổi thứ tự các dòng hàng không làm thay đổi tổng; nhân đôi số lượng một dòng với đơn giá cố định làm tổng tăng thêm đúng giá trị của dòng được nhân đôi. Nêu rõ giả định không có quy tắc giảm giá theo số lượng.

### Bài tập 5 — Chọn trạng thái kết quả

Ca kiểm thử đã chạy, hệ thống trả một kết quả khác với dự đoán của tester. Sau đó phát hiện tài liệu chính sách tester dùng đã hết hiệu lực; tài liệu mới chưa được cấp quyền truy cập. Nên kết luận thế nào?

**Gợi ý tự đối chiếu:** INCONCLUSIVE nếu đã quan sát actual nhưng không có oracle đúng phiên bản; có thể ghi BLOCKED nếu việc thiếu tài liệu ngăn hoạt động đánh giá tiếp theo. Không ghi FAIL theo tài liệu lỗi thời. Cần lấy nguồn hiện hành và chạy/đánh giá lại.

## Ghi nhớ để áp dụng

Trước khi nói một kết quả là đúng hay sai, hãy hỏi **“Tôi dựa vào đâu để biết?”**. Expected result cần đến từ oracle có thẩm quyền, đủ rõ, đúng phiên bản và độc lập phù hợp với phần mềm đang kiểm tra. Nếu chưa có căn cứ, đó là khoảng trống cần làm rõ; nếu có căn cứ và actual result vi phạm, đó là failure cần ghi nhận và điều tra.

Khi không thể biết một kết quả duy nhất, vẫn có thể kiểm tra bất biến, quan hệ biến đổi, mô hình tham chiếu hoặc tiêu chí đánh giá có cấu trúc. Ghi rõ điều đã biết, điều chưa biết, bằng chứng và phạm vi kết luận sẽ giúp nhóm tránh cả báo lỗi giả lẫn bỏ sót lỗi thật.
