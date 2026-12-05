# Vai trò của giả định, chứng minh và đo lường thực nghiệm

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta đánh giá thuật toán qua tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta còn xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để hiểu một giải pháp thay đổi thế nào khi quy mô đầu vào tăng.

Bài học này thuộc chương **Tổng quan** và tập trung vào ba hoạt động bổ sung cho nhau: nêu rõ giả định, chứng minh điều thuật toán bảo đảm, và đo cách chương trình thực sự chạy. Mỗi hoạt động trả lời một loại câu hỏi. Giả định xác định phạm vi mà kết luận có hiệu lực. Chứng minh xác lập tính đúng đắn hoặc một cận phân tích trong phạm vi đó. Đo thực nghiệm cung cấp bằng chứng về hành vi của một bản cài đặt trên máy và dữ liệu cụ thể.

Một kết luận phân tích đáng tin cậy cần nói rõ mình đang xét bài toán nào, dựa trên mô hình nào, chứng minh điều gì và được kiểm tra thực nghiệm ra sao.

## 1. Vì sao phải nêu giả định?

Không có kết quả phân tích thuật toán nào hoàn toàn tách rời mô hình. Cùng một đoạn mã có thể có chi phí rất khác nhau tùy cách biểu diễn dữ liệu, thao tác được xem là cơ bản, loại đầu vào và môi trường chạy.

Giả định giúp chuyển một câu hỏi rộng như “thuật toán này nhanh không?” thành một phát biểu có thể kiểm tra:

- Đầu vào hợp lệ có dạng nào?
- Kích thước đầu vào được đo bằng đại lượng nào?
- Ta đang phân tích trường hợp tốt nhất, xấu nhất, trung bình hay kỳ vọng?
- Phép toán nào được xem là có chi phí hằng số?
- Ta quan tâm đến thời gian, bộ nhớ, số lần truy cập dữ liệu, số phép toán hay thời gian hoàn thành song song?
- Kết luận áp dụng cho mọi đầu vào hợp lệ hay chỉ cho một phân phối đầu vào nhất định?

Nếu không nêu những điều này, hai người có thể đưa ra hai kết quả khác nhau mà mỗi người đều đang trả lời một câu hỏi khác nhau.

### 1.1. Giả định về miền đầu vào

Trước tiên, phải mô tả dữ liệu mà thuật toán được phép nhận. Ví dụ:

- Mảng có thể rỗng hay luôn có ít nhất một phần tử?
- Các phần tử có thể trùng nhau không?
- Mảng đã được sắp xếp hay chưa?
- Đồ thị có hướng hay vô hướng, có trọng số âm hay không?
- Số nguyên có bị giới hạn trong một kiểu máy hay có thể dài tùy ý?
- Dữ liệu có nằm trọn trong bộ nhớ chính hay phải đọc từ đĩa?

Một thuật toán tìm kiếm nhị phân chỉ bảo đảm kết quả đúng khi dãy đầu vào được sắp xếp theo cùng thứ tự mà thuật toán sử dụng. Nếu bỏ qua điều kiện này, kết luận về tính đúng đắn không còn được bảo đảm.

Giả định đầu vào cũng ảnh hưởng đến thời gian. Với tìm kiếm tuyến tính, phần tử cần tìm ở vị trí đầu tiên tạo trường hợp tốt nhất; phần tử ở cuối hoặc không tồn tại tạo trường hợp xấu nhất. Nếu chỉ đo các mảng mà phần tử luôn nằm đầu, kết quả không đại diện cho chi phí của các trường hợp còn lại.

### 1.2. Giả định về đại lượng kích thước

Ta thường ký hiệu kích thước đầu vào là n, nhưng n phải có ý nghĩa cụ thể.

- Với mảng, n có thể là số phần tử.
- Với chuỗi, n có thể là số ký tự hoặc số byte.
- Với đồ thị, cần có thể giữ cả số đỉnh V và số cạnh E.
- Với số nguyên lớn, số bit biểu diễn có thể phù hợp hơn giá trị số.
- Với dữ liệu lưu ngoài, số khối I/O có thể quan trọng hơn số bản ghi.

Một thuật toán đồ thị có thời gian O(V + E) không thể được so sánh công bằng với thuật toán khác chỉ qua một biến n nếu không giải thích n đại diện cho V, E hay một quan hệ cụ thể giữa chúng.

Kích thước đầu vào cũng không nhất thiết phản ánh độ khó của mọi trường hợp. Hai mảng có cùng n có thể khác nhau về thứ tự, số lượng phần tử trùng hoặc mức độ gần với thứ tự đã sắp xếp. Vì vậy, khi đặc trưng dữ liệu ảnh hưởng đến đường chạy, hãy ghi nhận đặc trưng đó bên cạnh n.

### 1.3. Giả định về mô hình chi phí

Phân tích tiệm cận thường dùng một mô hình trừu tượng để đếm thao tác. Trong mô hình RAM phổ biến, ta giả định một số thao tác cơ bản trên từ máy có chi phí hằng số, chẳng hạn đọc một ô mảng, so sánh hai số có kích thước từ máy hoặc thực hiện phép cộng trên kiểu số cố định.

Giả định này hữu ích để so sánh cấu trúc thuật toán, nhưng không phải mô tả đầy đủ mọi phần cứng:

- Phép nhân, chia, truy cập bộ nhớ và nhánh điều khiển có thể có độ trễ khác nhau.
- Truy cập bộ nhớ tuần tự thường tận dụng bộ nhớ đệm tốt hơn truy cập ngẫu nhiên.
- Một phép toán trên số nguyên tùy ý có thể tốn nhiều thời gian khi số bit tăng.
- Đọc dữ liệu từ SSD, mạng hoặc đĩa có chi phí khác hẳn đọc từ RAM.
- Phân bổ bộ nhớ, sao chép đối tượng và thu gom rác có thể ảnh hưởng thời gian thực tế.

Do đó, khi phân tích phép toán số học trên số nguyên lớn, không nên mặc định mọi phép toán đều là O(1). Khi phân tích thuật toán ngoài bộ nhớ, cần mô hình hóa số lần đọc/ghi khối. Khi phân tích thuật toán song song, cần xét số bộ xử lý, chi phí giao tiếp và phần công việc không thể song song hóa.

### 1.4. Giả định về loại kết quả

Một phát biểu thời gian phải nói rõ loại phân tích:

| Loại phân tích | Câu hỏi |
|---|---|
| Tốt nhất | Trong các đầu vào kích thước n, trường hợp thuận lợi nhất tốn bao nhiêu? |
| Xấu nhất | Có đầu vào nào khiến chi phí đạt mức lớn nhất, và cận trên là bao nhiêu? |
| Trung bình | Trung bình chi phí trên một tập hoặc phân phối đầu vào đã xác định là bao nhiêu? |
| Kỳ vọng | Với các lựa chọn ngẫu nhiên của thuật toán hoặc dữ liệu, chi phí kỳ vọng là bao nhiêu? |
| Khấu hao | Tổng chi phí của một chuỗi thao tác được giới hạn thế nào, dù một thao tác riêng lẻ có thể đắt? |

“Trung bình” không có nghĩa là lấy vài lần chạy rồi chia cho số lần đo. Phân tích trung bình cần một mô hình phân phối xác định trên các đầu vào hoặc trạng thái. “Kỳ vọng” cũng phải chỉ rõ yếu tố ngẫu nhiên nằm trong dữ liệu hay trong thuật toán.

## 2. Chứng minh trả lời câu hỏi nào?

Chứng minh tính đúng đắn xác lập rằng thuật toán đáp ứng đặc tả đã nêu đối với mọi đầu vào thuộc miền giả định. Chứng minh độ phức tạp xác lập một cận về tài nguyên cần dùng trong mô hình đã chọn. Hai việc này liên quan nhưng không thay thế nhau.

Một chương trình có thể rất nhanh nhưng trả về kết quả sai. Một thuật toán được chứng minh đúng vẫn có thể quá chậm hoặc vượt giới hạn bộ nhớ cho kích thước đầu vào cần xử lý.

### 2.1. Đặc tả trước khi chứng minh

Một đặc tả thường nêu:

- **Tiền điều kiện (precondition):** điều gì phải đúng trước khi thuật toán chạy.
- **Hậu điều kiện (postcondition):** điều gì phải đúng khi thuật toán kết thúc.
- **Điều kiện kết thúc:** vì sao thuật toán không chạy mãi.

Ví dụ, đặc tả tìm kiếm nhị phân có thể là:

- Tiền điều kiện: mảng A được sắp xếp không giảm.
- Đầu vào: mảng A và giá trị x.
- Hậu điều kiện: nếu x xuất hiện, trả về một chỉ số i sao cho A[i] = x; nếu không xuất hiện, trả về thông báo không tìm thấy.

Hậu điều kiện không nhất thiết yêu cầu trả về vị trí xuất hiện đầu tiên nếu đặc tả không nói như vậy. Chứng minh phải khớp chính xác điều được yêu cầu, không tự thêm hoặc bỏ điều kiện.

### 2.2. Chứng minh một vòng lặp bằng bất biến

Một kỹ thuật phổ biến là bất biến vòng lặp. Bất biến là một mệnh đề phải đúng ở những thời điểm xác định trong vòng lặp. Để chứng minh, thường cần ba bước:

1. **Khởi tạo:** chứng minh bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì:** giả sử bất biến đúng ở đầu một lần lặp; chứng minh nó vẫn đúng ở đầu lần lặp tiếp theo nếu vòng lặp tiếp tục.
3. **Kết thúc:** kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện.

Ví dụ, tìm kiếm tuyến tính trong mảng:

~~~text
LINEAR-SEARCH(A, n, x):
    i = 0
    while i < n:
        if A[i] == x:
            return i
        i = i + 1
    return NOT_FOUND
~~~

Ta chọn bất biến: ở đầu mỗi lần lặp, mọi phần tử trong đoạn từ 0 đến i - 1 đều khác x.

- Ban đầu i = 0, đoạn đã xét rỗng nên bất biến đúng.
- Nếu A[i] khác x, sau khi tăng i lên 1, mọi phần tử từ 0 đến i mới - 1 đều khác x; bất biến được duy trì.
- Nếu thuật toán trả về i, phép so sánh ngay trước đó xác nhận A[i] = x.
- Nếu vòng lặp kết thúc vì i = n, bất biến cho biết mọi phần tử trong mảng đều khác x, nên NOT_FOUND là kết quả đúng.

Lập luận này chứng minh tính đúng đắn cho mảng có n phần tử, kể cả khi n = 0.

### 2.3. Chứng minh đệ quy và điều kiện dừng

Với thuật toán đệ quy, thường cần chứng minh hai điều:

- Trường hợp cơ sở trả về kết quả đúng.
- Nếu các lời gọi con trả về kết quả đúng theo đặc tả của chúng, bước kết hợp tạo ra kết quả đúng cho bài toán hiện tại.

Ngoài ra, phải chứng minh các lời gọi cuối cùng đạt trường hợp cơ sở. Ta có thể dùng một đại lượng giảm không âm, chẳng hạn số phần tử còn lại. Nếu đại lượng này giảm nghiêm ngặt ở mọi nhánh và không thể giảm vô hạn, đệ quy sẽ kết thúc.

Một chứng minh đúng từng bước nhưng không chứng minh kết thúc vẫn chưa đủ cho tính đúng đắn toàn phần. Chương trình có thể không trả về kết quả trên một đầu vào nào đó.

### 2.4. Chứng minh cận thời gian và bộ nhớ

Sau khi có mô hình chi phí, ta chứng minh cận bằng cách đếm số thao tác hoặc giải hệ thức truy hồi.

Ví dụ, tìm kiếm tuyến tính thực hiện nhiều nhất n phép so sánh giữa A[i] và x. Vì vậy số phép so sánh thuộc O(n). Với một đầu vào mà x không xuất hiện, thuật toán thực hiện đủ n phép so sánh; do đó cận dưới theo trường hợp xấu nhất là Ω(n). Kết hợp hai phía, thời gian xấu nhất là Θ(n).

Một cận phải gắn với đại lượng và loại trường hợp. Câu “thuật toán chạy O(n)” chỉ có ý nghĩa khi ta biết n đo gì, đang đếm tài nguyên nào và cận áp dụng cho tập đầu vào nào.

Tương tự, bộ nhớ cần được phân tích riêng. Tìm kiếm tuyến tính dạng trên chỉ dùng một số biến phụ nên có bộ nhớ phụ O(1), không tính mảng đầu vào. Nếu tính cả đầu vào, tổng bộ nhớ phải được diễn đạt theo quy ước rõ ràng.

## 3. Vì sao vẫn cần đo thực nghiệm?

Phân tích toán học mô tả hành vi theo mô hình. Đo thực nghiệm cho biết một bản cài đặt cụ thể chạy như thế nào trên hệ thống cụ thể.

Đo thực nghiệm giúp trả lời các câu hỏi mà ký hiệu tiệm cận không tự trả lời:

- Hai thuật toán cùng O(n log n) có thời gian thực tế chênh lệch bao nhiêu?
- Hằng số ẩn và chi phí cấp phát có lớn không?
- Khi dữ liệu vượt kích thước bộ nhớ đệm, hiệu năng thay đổi thế nào?
- Một triển khai có tận dụng được nhiều lõi CPU không?
- Chi phí đọc dữ liệu từ đĩa có lấn át thời gian tính toán không?
- Một tối ưu hóa có cải thiện workload thật hay chỉ một bộ dữ liệu thử nghiệm?

Kết quả đo luôn gắn với phần cứng, hệ điều hành, trình biên dịch, cấu hình, phiên bản chương trình và dữ liệu đã dùng. Vì vậy, số đo là bằng chứng có phạm vi, không phải định luật áp dụng cho mọi máy và mọi đầu vào.

## 4. Thiết kế một phép đo có ý nghĩa

Một phép đo tốt bắt đầu bằng câu hỏi cụ thể và một giả thuyết có thể kiểm tra. Chẳng hạn:

> Giả thuyết: khi kích thước mảng tăng gấp đôi, thời gian của thao tác duyệt toàn bộ mảng tăng xấp xỉ gấp đôi, nếu chi phí mỗi phần tử gần như ổn định và dữ liệu vẫn nằm trong cùng chế độ truy cập bộ nhớ.

Giả thuyết này nêu cả dự đoán lẫn điều kiện. Nếu dữ liệu vượt bộ nhớ đệm hoặc bắt đầu phải phân trang, tỷ lệ đo được có thể khác.

### 4.1. Chọn workload đại diện

Một workload là tập dữ liệu và thao tác dùng để đánh giá chương trình. Nó cần phản ánh các trường hợp có ý nghĩa đối với ứng dụng:

- Kích thước nhỏ, vừa và lớn.
- Dữ liệu ngẫu nhiên, đã sắp xếp, đảo ngược hoặc có nhiều phần tử trùng nếu đặc trưng đó ảnh hưởng thuật toán.
- Trường hợp thuận lợi và bất lợi.
- Dữ liệu nằm trong RAM và dữ liệu cần I/O, nếu cả hai đều thuộc phạm vi sử dụng.
- Tỉ lệ truy vấn, cập nhật và đọc/ghi giống tải thực tế, nếu đang đo hệ thống xử lý trực tuyến.

Không nên chỉ chọn dữ liệu khiến thuật toán có lợi. Nếu ứng dụng nhận dữ liệu từ nhiều nguồn, hãy mô tả các nhóm dữ liệu và tỉ trọng của chúng.

### 4.2. Cố định các yếu tố so sánh

Khi so sánh hai cách cài đặt, hãy giữ các điều kiện giống nhau ở mức có thể:

- Cùng dữ liệu đầu vào và cùng yêu cầu đầu ra.
- Cùng quy tắc kiểm tra kết quả.
- Cùng máy, hệ điều hành, cấu hình và chế độ nguồn.
- Ghi lại phiên bản trình biên dịch, cờ tối ưu hóa và thư viện.
- Tách thời gian chuẩn bị dữ liệu khỏi thời gian thuật toán nếu câu hỏi chỉ nhắm đến thuật toán.
- Nếu chuẩn bị dữ liệu là một phần của ứng dụng thực tế, đo thêm cả thời gian toàn quy trình.

Không được so sánh một bản đã biên dịch tối ưu với một bản chạy ở chế độ gỡ lỗi rồi kết luận khác biệt là do thuật toán.

### 4.3. Đo lặp và báo cáo độ biến thiên

Thời gian chạy có thể dao động do lịch CPU, tác vụ nền, bộ nhớ đệm, hệ thống tệp và các yếu tố khác. Một lần đo không đủ để mô tả ổn định.

Một quy trình thực tế thường gồm:

1. Chạy thử để kiểm tra dữ liệu và làm nóng môi trường nếu hệ thống có JIT hoặc cơ chế khởi tạo.
2. Thực hiện nhiều lần đo độc lập trên cùng workload.
3. Ghi lại từng kết quả, không chỉ lưu một con số tổng hợp.
4. Báo cáo trung vị hoặc trung bình cùng độ phân tán phù hợp; nêu rõ cách tổng hợp.
5. Nếu có ngoại lệ, điều tra nguyên nhân thay vì âm thầm xóa các lần đo bất lợi.

Trung vị ít bị kéo lệch bởi một số lần chạy đột biến. Trung bình hữu ích khi muốn ước lượng kỳ vọng, nhưng nên đi kèm độ lệch chuẩn, khoảng tin cậy hoặc phân vị khi phù hợp. Với dịch vụ, các phân vị như p95 và p99 có thể quan trọng hơn trung bình vì chúng phản ánh trải nghiệm của các yêu cầu chậm.

### 4.4. Tránh các lỗi đo phổ biến

- **Đo cả khởi tạo ngoài phạm vi:** nếu mục tiêu là đo vòng lặp xử lý, việc tạo dữ liệu bên trong vùng đo có thể làm sai câu trả lời.
- **Không kiểm tra kết quả:** trình biên dịch có thể loại bỏ công việc không tạo ra kết quả quan sát được; chương trình nhanh hơn nhưng không còn thực hiện phép tính dự định.
- **Dữ liệu quá nhỏ:** thời gian đo bị chi phối bởi chi phí gọi hàm, đồng hồ và khởi tạo.
- **Chỉ chạy một lần:** nhiễu hệ thống có thể làm kết luận đảo chiều.
- **Thay đổi nhiều yếu tố cùng lúc:** không thể biết yếu tố nào gây ra khác biệt.
- **Chỉ đo thời gian:** thuật toán có thể nhanh hơn nhưng dùng bộ nhớ hoặc I/O nhiều hơn.
- **Bỏ qua tính đúng đắn:** kết quả nhanh nhưng sai không phải là một cải tiến hợp lệ.

Công cụ đo cũng có độ phân giải và chi phí riêng. Hãy dùng đồng hồ đơn điệu có độ phân giải phù hợp, đo đủ dài để giảm ảnh hưởng của sai số thời gian, và tránh để mã đo làm thay đổi đáng kể đường chạy đang được đánh giá.

## 5. Đối chiếu lý thuyết với thực nghiệm

Phân tích và đo lường nên được xem như hai góc nhìn của cùng một câu hỏi.

| Phân tích lý thuyết | Đo thực nghiệm |
|---|---|
| Xem xét mọi đầu vào thuộc mô hình hoặc một lớp đầu vào đã định nghĩa | Chỉ xem xét các workload đã chạy |
| Tách bậc tăng trưởng khỏi hằng số trong ký hiệu tiệm cận | Thể hiện cả hằng số và chi phí của bản cài đặt |
| Có thể chứng minh cận khi lập luận đầy đủ | Cung cấp bằng chứng quan sát, không chứng minh cho mọi đầu vào |
| Dựa trên mô hình chi phí và giả định | Dựa trên phần cứng, phần mềm, cấu hình và cách đo |
| Giúp dự đoán khi n tăng | Kiểm tra dự đoán trong miền dữ liệu đã đo |

Nếu kết quả đo khác dự đoán, đừng lập tức kết luận phân tích sai. Hãy kiểm tra lần lượt:

1. **Mô hình có khớp bản cài đặt không?** Có thao tác sao chép, cấp phát, kiểm tra hoặc chuyển đổi dữ liệu chưa được tính?
2. **Workload có khớp giả định không?** Dữ liệu có phân phối khác, nhiều phần tử trùng hoặc kích thước khác dự kiến?
3. **Tài nguyên nào đang giới hạn?** CPU, bộ nhớ, bộ nhớ đệm, I/O, mạng hay đồng bộ hóa?
4. **Cỡ dữ liệu có đủ lớn không?** Ở kích thước nhỏ, hằng số có thể lấn át bậc tăng trưởng.
5. **Phép đo có đáng tin không?** Có tác vụ nền, nóng máy, sai số hoặc vùng đo không phù hợp?

Một sai khác có thể chỉ ra rằng giả định chưa mô tả đúng hệ thống, hoặc bản cài đặt đang có nút thắt chưa được mô hình hóa.

## 6. Ví dụ xuyên suốt: tìm kiếm tuyến tính và tìm kiếm nhị phân

Giả sử cần kiểm tra xem một giá trị x có xuất hiện trong mảng A gồm n phần tử hay không.

### 6.1. Hai thuật toán và điều kiện áp dụng

Tìm kiếm tuyến tính:

~~~text
LINEAR-SEARCH(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Thuật toán này không yêu cầu mảng được sắp xếp. Nó kiểm tra lần lượt từng phần tử.

Tìm kiếm nhị phân:

~~~text
BINARY-SEARCH(A, left, right, x):
    while left <= right:
        mid = floor((left + right) / 2)
        if A[mid] == x:
            return mid
        if A[mid] < x:
            left = mid + 1
        else:
            right = mid - 1
    return NOT_FOUND
~~~

Thuật toán này yêu cầu mảng đã được sắp xếp theo thứ tự không giảm. Mỗi lần lặp loại bỏ khoảng một nửa đoạn còn lại.

### 6.2. Kết quả phân tích

Với tìm kiếm tuyến tính:

- Trường hợp tốt nhất: Θ(1), nếu phần tử nằm ở vị trí đầu tiên.
- Trường hợp xấu nhất: Θ(n), nếu phần tử ở cuối hoặc không tồn tại.
- Bộ nhớ phụ: O(1).

Với tìm kiếm nhị phân:

- Trường hợp tốt nhất: Θ(1), nếu phần tử nằm ngay tại vị trí giữa ở lần đầu.
- Trường hợp xấu nhất: Θ(log n), vì mỗi lần lặp giảm kích thước đoạn còn khoảng một nửa.
- Bộ nhớ phụ: O(1) với phiên bản lặp ở trên.

Các kết quả này chỉ so sánh chi phí của thao tác tìm kiếm. Nếu mảng ban đầu chưa được sắp xếp, phải tính cả chi phí sắp xếp và số lần truy vấn dự kiến.

### 6.3. Đưa chi phí tiền xử lý vào quyết định

Giả sử cần thực hiện q truy vấn trên cùng một mảng chưa sắp xếp. Có thể so sánh hai phương án:

- Tìm kiếm tuyến tính cho từng truy vấn: tổng chi phí xấu nhất tỷ lệ với qn.
- Sắp xếp một lần rồi tìm kiếm nhị phân: chi phí sắp xếp thường là Θ(n log n), sau đó q truy vấn tốn Θ(q log n).

Mô hình đơn giản cho hai phương án:

~~~text
T_linear(n, q) = Θ(qn)

T_sort_and_search(n, q) = Θ(n log n + q log n)
~~~

Khi q nhỏ, chi phí sắp xếp có thể không đáng. Khi q lớn, tiền xử lý có thể được bù lại bởi các truy vấn nhanh hơn. Điểm chuyển đổi thực tế còn phụ thuộc hằng số, cách sắp xếp, phân phối truy vấn và chi phí truy cập bộ nhớ.

Một phép đo có ý nghĩa nên chạy cả hai phương án trên cùng các bộ dữ liệu, thay đổi n và q, đồng thời xác nhận hai phương án trả về kết quả tương đương. Không nên đo riêng vòng tìm kiếm nhị phân rồi bỏ qua thời gian sắp xếp nếu ứng dụng phải thực hiện bước đó.

### 6.4. Mẫu bảng kết quả

Khi tiến hành benchmark, có thể lưu bảng sau và điền số liệu thực đo:

| Kích thước n | Số truy vấn q | Thời gian tuyến tính | Thời gian sắp xếp + nhị phân | Bộ nhớ phụ | Ghi chú workload |
|---:|---:|---:|---:|---:|---|
| 1.000 | 1 | Chưa đo | Chưa đo | Chưa đo | Dữ liệu thử |
| 10.000 | 10 | Chưa đo | Chưa đo | Chưa đo | Dữ liệu thử |
| 100.000 | 100 | Chưa đo | Chưa đo | Chưa đo | Dữ liệu thử |
| 1.000.000 | 1.000 | Chưa đo | Chưa đo | Chưa đo | Dữ liệu thử |

Các ô “Chưa đo” nhắc rằng đây là biểu mẫu kế hoạch, không phải kết quả thực nghiệm. Không được điền số liệu ước đoán rồi trình bày như kết quả đã chạy.

## 7. Giả định và phép đo trong các mô hình nâng cao

Khi chuyển từ thuật toán tuần tự đơn giản sang hệ thống lớn hơn, cần mở rộng cả giả định lẫn cách đo.

### 7.1. Thuật toán ngẫu nhiên và phân tích xác suất

Với thuật toán ngẫu nhiên, một lần chạy có thể tạo ra đường đi khác nhau dù đầu vào giống nhau. Ta cần phân biệt:

- Thời gian kỳ vọng trên các lựa chọn ngẫu nhiên của thuật toán.
- Thời gian trung bình trên một phân phối đầu vào.
- Cận xác suất, chẳng hạn xác suất chi phí vượt một ngưỡng.

Khi đo, cần ghi seed hoặc cách sinh số ngẫu nhiên, số lần chạy và phân phối đầu vào. Một vài lần chạy may mắn không đủ chứng minh cận kỳ vọng.

### 7.2. Phân tích khấu hao

Một thao tác riêng lẻ có thể đắt, nhưng chuỗi thao tác dài có chi phí trung bình thấp. Ví dụ, thêm phần tử vào mảng động thường tốn O(1) khấu hao nếu dung lượng được tăng theo cấp số nhân, dù một lần mở rộng phải cấp phát và sao chép Θ(n) phần tử.

Đo một thao tác mở rộng đơn lẻ không thể đại diện cho chi phí khấu hao. Hãy đo một chuỗi đủ dài, tính tổng thời gian hoặc tổng số thao tác, rồi chia cho số thao tác để quan sát chi phí trung bình trên chuỗi.

### 7.3. Thuật toán song song

Thời gian tuần tự không cho biết trực tiếp thời gian chạy trên nhiều bộ xử lý. Cần phân biệt:

- Công việc W: tổng số phép toán hoặc tổng lượng công việc.
- Độ sâu D: chiều dài đường phụ thuộc dài nhất trong tính toán.
- Thời gian chạy trên P bộ xử lý, có thể chịu ảnh hưởng của đồng bộ hóa và giao tiếp.

Tốc độ tăng tốc thường được tính bằng thời gian tuần tự chia cho thời gian song song trên cùng bài toán. Hiệu suất song song còn xét tốc độ tăng tốc chia cho số bộ xử lý. Khi đo, cần báo số lõi, cấu hình luồng, kích thước dữ liệu, chi phí khởi chạy và đồng bộ hóa. Không nên suy ra khả năng mở rộng chỉ từ một phép đo ở một số lõi.

### 7.4. Chi phí I/O và dữ liệu lớn

Nếu dữ liệu không nằm trọn trong RAM, số lần đọc/ghi khối có thể chi phối tổng thời gian. Một mô hình chỉ đếm phép so sánh có thể đánh giá thấp chi phí của thuật toán truy cập dữ liệu ngẫu nhiên.

Với bài toán ngoài bộ nhớ, cần nêu kích thước khối, dung lượng RAM, số lần đọc/ghi và mẫu truy cập. Phép đo nên ghi nhận cả thời gian I/O và thời gian CPU nếu có thể. Kết quả phụ thuộc thiết bị lưu trữ và trạng thái bộ nhớ đệm, vì vậy cần mô tả cách chuẩn bị dữ liệu và trạng thái cache.

## 8. Từ kết luận phân tích đến quyết định kỹ thuật

Một báo cáo đánh giá thuật toán nên giúp người đọc đưa ra quyết định. Để làm được điều đó, hãy kết nối từng kết luận với bằng chứng và giới hạn của nó.

Một cấu trúc báo cáo gọn nhưng đủ thông tin có thể gồm:

1. **Bài toán và đặc tả:** đầu vào, đầu ra, điều kiện hợp lệ và yêu cầu đúng đắn.
2. **Giả định:** kích thước, phân phối dữ liệu, mô hình chi phí, tài nguyên và loại phân tích.
3. **Lập luận đúng đắn:** bất biến, quy nạp, cấu trúc đệ quy hoặc lập luận phù hợp.
4. **Phân tích tài nguyên:** thời gian, bộ nhớ, I/O hoặc công việc song song.
5. **Thiết kế thực nghiệm:** workload, môi trường, số lần lặp, công cụ và cách tổng hợp.
6. **Kết quả:** bảng hoặc đồ thị có đơn vị, kích thước đầu vào và độ biến thiên.
7. **Diễn giải:** kết quả có phù hợp dự đoán không, giới hạn ở đâu và điều gì cần kiểm tra tiếp.

Khi lựa chọn giữa hai thuật toán, hãy cân nhắc cả tính đúng đắn, độ phức tạp, hằng số, bộ nhớ, khả năng mở rộng và điều kiện sử dụng. Một thuật toán có bậc tăng trưởng tốt hơn chưa chắc là lựa chọn tốt nhất cho đầu vào rất nhỏ hoặc môi trường có chi phí tiền xử lý lớn. Ngược lại, một benchmark nhanh trên dữ liệu nhỏ không bảo đảm thuật toán giữ được ưu thế khi n tăng.

## 9. Những ngộ nhận cần tránh

**“Đã chạy thử và đúng trên nhiều bộ dữ liệu, vậy thuật toán đã được chứng minh đúng.”** Thử nghiệm chỉ kiểm tra các trường hợp đã chạy. Chứng minh cần lập luận bao quát mọi đầu vào thuộc phạm vi đặc tả.

**“Có chứng minh đúng thì hiệu năng thực tế chắc chắn tốt.”** Chứng minh đúng đắn không xác lập tốc độ. Cần phân tích tài nguyên và đo bản cài đặt.

**“O(n) luôn nhanh hơn O(n log n).”** Với kích thước nhỏ, hằng số và chi phí triển khai có thể chi phối. Ký hiệu tiệm cận mô tả xu hướng khi n đủ lớn.

**“Trung bình của vài lần benchmark chính là phân tích trung bình.”** Phân tích trung bình cần phân phối đầu vào được xác định. Benchmark chỉ đại diện cho dữ liệu và môi trường đã đo.

**“Một lần đo đủ để kết luận.”** Nhiễu hệ thống có thể ảnh hưởng lớn. Cần lặp lại và báo độ biến thiên.

**“Mọi phép toán đều có giá O(1).”** Đây là giả định của một số mô hình, không đúng cho mọi phép toán và mọi kiểu dữ liệu. Phép toán trên số nguyên lớn, I/O và giao tiếp có thể cần mô hình riêng.

**“Benchmark nhanh hơn nghĩa là thuật toán tốt hơn trong mọi trường hợp.”** Kết quả có thể phụ thuộc workload. Cần kiểm tra nhiều kích thước và đặc trưng đầu vào có ý nghĩa.

**“Có thể bỏ qua tiền xử lý.”** Nếu ứng dụng phải sắp xếp, lập chỉ mục hoặc nạp dữ liệu trước khi truy vấn, chi phí đó thuộc tổng chi phí của giải pháp.

## 10. Quy trình đánh giá một thuật toán

Có thể áp dụng quy trình sau cho một bài toán mới:

1. Viết đặc tả đầu vào, đầu ra và điều kiện hợp lệ.
2. Chọn đại lượng kích thước phù hợp; giữ nhiều tham số nếu một biến không mô tả đủ dữ liệu.
3. Nêu mô hình tính toán và tài nguyên cần đánh giá.
4. Chọn loại phân tích: tốt nhất, xấu nhất, trung bình, kỳ vọng hoặc khấu hao.
5. Chứng minh thuật toán thỏa đặc tả và kết thúc.
6. Lập mô hình thời gian, bộ nhớ, I/O hoặc chi phí song song.
7. Xây dựng workload đại diện cho cách sử dụng dự kiến.
8. Đo lặp trong môi trường được mô tả và lưu dữ liệu gốc.
9. So sánh dự đoán với quan sát; điều tra sai khác.
10. Viết kết luận kèm phạm vi áp dụng và giới hạn của bằng chứng.

### Bài tập tự kiểm tra

**Bài 1.** Một thuật toán tìm kiếm nhị phân nhận mảng chưa được sắp xếp. Hãy chỉ ra giả định nào bị vi phạm và vì sao một benchmark có thể vẫn cho kết quả đúng ở một vài lần chạy.

**Bài 2.** Một chương trình được thử trên 20 đầu vào và trả về kết quả đúng. Điều đó chứng minh được điều gì, và chưa chứng minh được điều gì?

**Bài 3.** Hai thuật toán có thời gian xấu nhất lần lượt là Θ(n) và Θ(n log n). Hãy nêu ít nhất ba yếu tố có thể khiến thuật toán thứ hai chạy nhanh hơn trên một workload nhỏ.

**Bài 4.** Bạn cần so sánh tìm kiếm tuyến tính với sắp xếp một lần rồi tìm kiếm nhị phân trên cùng một mảng. Hãy xác định các chi phí cần đưa vào phép so sánh khi có q truy vấn.

**Bài 5.** Một thao tác thêm vào mảng động thỉnh thoảng phải sao chép toàn bộ phần tử. Vì sao đo riêng lần thêm đắt nhất không mô tả đúng chi phí khấu hao?

### Gợi ý đáp án

1. Tìm kiếm nhị phân cần dữ liệu có thứ tự phù hợp. Một vài lần chạy vẫn có thể tìm đúng do tình cờ, nhưng không tạo ra bảo đảm cho mọi đầu vào.
2. Có thể kết luận chương trình đã cho kết quả đúng trên 20 đầu vào đã thử, trong môi trường và cấu hình đã dùng. Chưa chứng minh tính đúng đắn cho toàn bộ miền đầu vào, cũng chưa chứng minh cận thời gian hay bộ nhớ.
3. Hằng số triển khai, kích thước nhỏ, khả năng tận dụng cache, chi phí cấp phát, dữ liệu thuận lợi hoặc chi phí khởi tạo khác nhau có thể làm thay đổi kết quả.
4. Cần tính chi phí sắp xếp một lần, q lần tìm kiếm, bộ nhớ phụ, cách tạo và lưu dữ liệu, cùng điều kiện mảng có thể tái sử dụng giữa các truy vấn.
5. Phân tích khấu hao xét tổng chi phí trên một chuỗi thao tác. Một lần sao chép đắt được phân bổ trên nhiều lần thêm có chi phí thấp; đo riêng thao tác đắt nhất chỉ phản ánh trường hợp cá biệt.

## Kết luận

Giả định xác định phạm vi và mô hình mà một kết luận dựa vào. Chứng minh cho biết thuật toán có đáp ứng đặc tả và cận tài nguyên đã nêu hay không. Đo thực nghiệm cho biết bản cài đặt hoạt động ra sao trên workload và môi trường cụ thể.

Ba hoạt động này tạo thành một quy trình đánh giá có thể kiểm tra: nêu rõ điều kiện, lập luận bằng chứng, đo trong điều kiện có kiểm soát và giải thích mọi khác biệt. Khi kết luận luôn đi kèm giả định, mô hình, loại cận và phạm vi thực nghiệm, ta có cơ sở vững hơn để chọn thuật toán phù hợp với quy mô dữ liệu và yêu cầu của hệ thống.
