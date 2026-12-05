# Đối chiếu dự đoán lý thuyết với kết quả đo có thể tái hiện

Phân tích tiệm cận và đo thực nghiệm trả lời hai câu hỏi khác nhau nhưng bổ trợ cho nhau. Phân tích lý thuyết dự đoán cách lượng tài nguyên tăng khi kích thước đầu vào tăng theo một mô hình đã nêu. Đo thực nghiệm cho biết một chương trình cụ thể chạy như thế nào trên dữ liệu, phần cứng, trình biên dịch và môi trường cụ thể. Để đối chiếu hai phía, ta phải biến kết quả lý thuyết thành một giả thuyết có thể kiểm tra, thiết kế phép đo tái lập được, rồi giải thích cả phần phù hợp lẫn phần sai khác.

Một đồ thị thời gian có vẻ giống đường n log n chưa chứng minh thuật toán có độ phức tạp n log n. Ngược lại, một vài điểm đo chưa khớp đường lý thuyết cũng không tự động bác bỏ phân tích. Ở kích thước nhỏ, hằng số, chi phí khởi tạo và độ phân giải đồng hồ có thể chi phối. Ở kích thước lớn, cache, bộ nhớ, I/O, phân bổ, song song và giới hạn tài nguyên có thể làm thay đổi đường tăng trưởng quan sát được.

Mục tiêu của bài học là xây dựng một quy trình có thể tái hiện: phát biểu dự đoán, chọn các kích thước đầu vào và workload, đo nhiều lần trong điều kiện kiểm soát, tổng hợp dữ liệu, so sánh với các mô hình tăng trưởng, phân tích sai khác và công bố đủ thông tin để người khác chạy lại. Kết quả thực nghiệm cần có thể kiểm tra, không chỉ là một ảnh chụp biểu đồ hoặc một con số trung bình.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Thực hành tổng hợp** và tập trung vào việc đối chiếu dự đoán lý thuyết với kết quả đo có thể tái hiện.

Sau bài học, bạn có thể:

- Chuyển một kết quả tiệm cận thành giả thuyết đo có thể kiểm tra.
- Phân biệt mô hình lý thuyết, mô hình chi phí và thời gian chạy thực tế.
- Thiết kế dãy kích thước và workload để quan sát xu hướng tăng trưởng.
- Kiểm soát dữ liệu, seed, trạng thái ban đầu và phạm vi đo.
- Thu thập nhiều mẫu và mô tả độ biến động bằng thống kê phù hợp.
- Dùng tỷ lệ tăng trưởng, chuẩn hóa và mô hình hồi quy để so sánh các giả thuyết.
- Phân tích residual và nhận biết điểm chuyển chế độ do cache, RAM hoặc I/O.
- Phân biệt sai khác do hằng số, overhead, nhiễu và sai mô hình.
- Kiểm tra tính đúng đắn và tránh tối ưu hóa làm phép đo vô nghĩa.
- Tạo báo cáo cùng mã, dữ liệu và cấu hình đủ để người khác tái hiện.

## 1. Hai loại bằng chứng và câu hỏi chúng trả lời

### 1.1. Phân tích lý thuyết

Phân tích lý thuyết bắt đầu từ mô tả thuật toán, giả định về đầu vào và mô hình tính toán. Kết quả có thể là:

\[
T(n)=\Theta(n\log n)
\]

Phát biểu này nói rằng trong miền đủ lớn và theo mô hình đã chọn, thời gian tăng cùng bậc với n log n. Nó không cho biết số mili giây trên một máy cụ thể. Nó cũng không nói rằng đường thời gian phải có hình dạng hoàn hảo như n log n ở mọi kích thước.

### 1.2. Đo thực nghiệm

Đo thực nghiệm ghi lại thời gian, bộ nhớ, số lần đọc/ghi hoặc thông lượng của một chương trình cụ thể. Một kết quả như “median 42 ms tại n=100.000” chỉ có ý nghĩa khi kèm:
- Phiên bản chương trình.
- Cấu hình máy và môi trường.
- Dữ liệu và cách sinh dữ liệu.
- Phạm vi bắt đầu/kết thúc đồng hồ.
- Số lượt warm-up và số mẫu.
- Thống kê được báo cáo.

Một số đo không tự chứng minh độ phức tạp tiệm cận.

### 1.3. Đối chiếu không phải ép hai kết quả giống nhau

Mục tiêu là kiểm tra xem xu hướng đo có tương thích với dự đoán trong miền và điều kiện đã nêu hay không. Nếu khác nhau, cần tìm nguyên nhân:
- Miền n chưa đủ lớn để số hạng trội chi phối.
- Hằng số ẩn lớn.
- Chi phí đo hoặc khởi tạo chưa được tách.
- Workload không đại diện cho trường hợp phân tích.
- Mô hình RAM bỏ qua cache, cấp phát hoặc I/O.
- Triển khai có lỗi hoặc thực hiện thuật toán khác với mô tả.
- Dữ liệu đo có nhiễu hoặc sai lệch.

### 1.4. Ba câu hỏi phải giữ riêng

1. Thuật toán có đúng không?
2. Mô hình lý thuyết dự đoán tài nguyên tăng thế nào?
3. Chương trình triển khai chạy thế nào trong một môi trường cụ thể?

Không thể dùng kết quả nhanh để thay thế chứng minh đúng đắn, hoặc dùng benchmark để thay thế cận worst-case.

## 2. Chuyển kết quả tiệm cận thành giả thuyết thực nghiệm

Một ký hiệu O, Omega hoặc Theta thường chưa đủ để thiết kế thí nghiệm. Cần xác định đại lượng quan sát và phạm vi kiểm tra.

### 2.1. Từ Theta đến hình dạng tăng trưởng

Nếu phân tích cho:

\[
T(n)=\Theta(n)
\]

ta kỳ vọng thời gian tăng tuyến tính trong miền mà mô hình và workload áp dụng. Khi n tăng gấp đôi, tỷ lệ T(2n)/T(n) có xu hướng tiến gần 2, nếu hằng số và chi phí phụ không làm méo miền đo.

Nếu:

\[
T(n)=\Theta(n^2)
\]

tỷ lệ tương ứng có xu hướng tiến gần 4.

Nếu:

\[
T(n)=\Theta(n\log n)
\]

tỷ lệ là:

\[
\frac{T(2n)}{T(n)}
\approx
\frac{2n\log(2n)}{n\log n}
=
2\left(1+\frac{\log 2}{\log n}\right)
\]

Tỷ lệ lớn hơn 2 và tiến dần về 2 khi n tăng.

### 2.2. Từ O đến giả thuyết cận trên

Nếu chỉ chứng minh:

\[
T(n)=O(n^2)
\]

không có nghĩa thời gian phải tăng gần n². Thuật toán có thể thực tế là tuyến tính trên workload đo được hoặc có cận chặt nhỏ hơn. Vì vậy giả thuyết nên phản ánh đúng kết quả đã chứng minh: không bác bỏ O(n²) chỉ vì dữ liệu tăng chậm hơn.

### 2.3. Nêu miền áp dụng

Một dự đoán nên có dạng:

> Với đầu vào ngẫu nhiên có n phần tử, biểu diễn mảng trong RAM và đo riêng phần xử lý lõi, số phép so sánh của thuật toán dự kiến tăng theo Theta(n log n). Thí nghiệm sẽ kiểm tra xu hướng thời gian trên các kích thước nằm trong RAM.

Câu này xác định:
- Workload.
- Tham số.
- Đại lượng lý thuyết.
- Phạm vi đo.
- Miền phần cứng.

### 2.4. Phân biệt số thao tác với thời gian

Nếu chứng minh số phép so sánh là Theta(n log n), thời gian thực nghiệm có thể chịu chi phí truy cập bộ nhớ và nhánh. Muốn đối chiếu trực tiếp, có thể đo cả:
- Số phép so sánh hoặc phép toán được đếm.
- Thời gian thực tế.

Số thao tác gần với mô hình lý thuyết hơn; thời gian phản ánh toàn bộ hệ thống.

### 2.5. Giả thuyết có thể bị bác bỏ

Một giả thuyết hữu ích phải nói điều gì sẽ được xem là phù hợp hoặc không phù hợp. Ví dụ:
- Tỷ lệ T(2n)/T(n) tăng dần về gần 2.
- Số phép so sánh chia cho n log n ổn định trong miền đủ lớn.
- Khi dữ liệu vượt RAM, thời gian xuất hiện điểm gãy rõ rệt.
- Bộ nhớ phụ tăng tuyến tính theo n.

Không cần đặt một ngưỡng phần trăm tùy tiện. Nhưng cần xác định trước biểu đồ, thống kê và tiêu chí sẽ dùng để diễn giải.

## 3. Chọn biến đầu vào và miền kích thước

### 3.1. Thay đổi đúng tham số

Nếu lý thuyết phụ thuộc n và m, không nên chỉ thay n rồi kết luận về cả hai. Thiết kế có thể gồm:
- Giữ m cố định và tăng n.
- Giữ n cố định và tăng m.
- Tăng cả hai theo cùng tỷ lệ.
- Thử các miền lệch như m rất nhỏ so với n.

Với đồ thị, cần thay đổi cả V và E để phân biệt đồ thị thưa và dày.

### 3.2. Dãy kích thước

Một dãy tăng theo cấp số nhân giúp quan sát tỷ lệ tăng trưởng:

\[
n\in\{n_0,2n_0,4n_0,8n_0,\ldots\}
\]

Ưu điểm là mỗi bước có cùng tỷ lệ tăng kích thước. Nhược điểm là có ít điểm ở vùng chuyển tiếp. Có thể dùng dãy hỗn hợp: dày hơn quanh ngưỡng cache hoặc RAM.

### 3.3. Kích thước nhỏ, vừa và lớn

Chọn ba vùng:
- Nhỏ: overhead cố định, lời gọi hàm và đồng hồ có thể chi phối.
- Vừa: dữ liệu nằm trong cache hoặc RAM, thuận tiện quan sát kernel.
- Lớn: có thể vượt cache, RAM hoặc giới hạn I/O.

Không phải thí nghiệm nào cũng cần chạm tới mọi vùng. Giới hạn tài nguyên cần được nêu trước.

### 3.4. Tránh chỉ chọn kích thước thuận tiện

Một số kích thước có thể trùng với:
- Kích thước block hoặc cache line.
- Công suất của hai.
- Ngưỡng mở rộng mảng động.
- Ngưỡng đổi thuật toán trong thư viện.
- Kích thước vừa khít bộ nhớ.

Các ngưỡng này có thể tạo điểm gãy thật. Không nên chỉ chọn kích thước làm đường biểu đồ trông mượt.

### 3.5. Số lần lặp theo kích thước

Với n nhỏ, mỗi lần chạy quá nhanh nên có thể đo một lô thao tác hoặc lặp nhiều lần. Với n lớn, một lần chạy có thể đã đủ lâu nhưng vẫn cần nhiều mẫu để mô tả biến động.

Cần giữ cách đo nhất quán hoặc ghi rõ cách thay đổi số thao tác trong mỗi mẫu.

## 4. Thiết kế workload đại diện

### 4.1. Cấu trúc đầu vào ảnh hưởng đường chạy

Cùng n nhưng dữ liệu khác nhau có thể tạo số thao tác khác nhau:
- Mảng đã sắp xếp.
- Mảng ngẫu nhiên.
- Mảng đảo ngược.
- Nhiều phần tử trùng.
- Dữ liệu có phân bố lệch.
- Đồ thị thưa hoặc dày.
- Chuỗi có tiền tố chung dài hoặc ngắn.

Nếu thuật toán có best-case, average-case và worst-case khác nhau, phải thiết kế dữ liệu cho từng trường hợp.

### 4.2. Gắn workload với mô hình phân tích

Nếu phân tích worst-case, hãy tạo hoặc mô tả đầu vào gây ra trường hợp xấu nhất. Một tập dữ liệu ngẫu nhiên thông thường không đủ để kiểm tra worst-case.

Nếu phân tích kỳ vọng theo phân phối đều, bộ sinh dữ liệu phải thực sự tạo phân phối đó hoặc có sai lệch đã được đánh giá.

### 4.3. Seed và tái tạo dữ liệu

Ghi seed của bộ sinh ngẫu nhiên. Cùng seed, cùng thuật toán sinh và cùng phiên bản thường cho phép tái tạo input.

Nếu dữ liệu được lấy từ một tập thực tế, ghi mã định danh phiên bản, nguồn, quy tắc làm sạch và checksum nếu có thể chia sẻ.

### 4.4. Cùng input khi so sánh

Khi so sánh hai thuật toán, dùng cùng bộ input hoặc các bản sao tương đương. Nếu thuật toán sửa đổi input, tạo trạng thái mới ngoài vùng đo cho mỗi mẫu.

Không để thuật toán A nhận mảng ngẫu nhiên còn B nhận mảng đã sắp xếp.

### 4.5. Workload tổng hợp và workload thực tế

Dữ liệu tổng hợp giúp kiểm soát tham số và tái lập. Dữ liệu thực tế giúp đánh giá tính đại diện. Một nghiên cứu tốt có thể dùng cả hai:
- Synthetic để kiểm tra xu hướng có kiểm soát.
- Real workload để đánh giá giá trị vận hành.

Phải nêu rõ kết luận nào áp dụng cho loại dữ liệu nào.

## 5. Kiểm soát phạm vi và điều kiện đo

### 5.1. Định nghĩa vùng đo

Trước khi chạy, viết rõ:
- Đồng hồ bắt đầu ngay trước thao tác nào.
- Đồng hồ dừng sau thao tác nào.
- Tạo dữ liệu có nằm trong không.
- Tiền xử lý có nằm trong không.
- Cấp phát hoặc sao chép có nằm trong không.
- Kiểm tra và xuất kết quả có nằm trong không.

### 5.2. Đo riêng các giai đoạn

Nếu ứng dụng có pipeline, đo từng giai đoạn:
- Nạp dữ liệu.
- Chuẩn hóa.
- Tiền xử lý.
- Thuật toán lõi.
- Kiểm tra.
- Xuất hoặc truyền kết quả.

Tổng các giai đoạn độc lập có thể không bằng end-to-end nếu có chồng lấp, cache hoặc đồng bộ. Vì vậy cần đo trực tiếp end-to-end nếu đó là đại lượng cần báo cáo.

### 5.3. Đồng hồ và đồng bộ

Dùng đồng hồ đơn điệu cho khoảng thời gian. Với tác vụ bất đồng bộ, dừng đồng hồ sau khi công việc thực sự hoàn tất nếu mục tiêu là completion time.

Với chương trình song song, phải bao gồm thời gian chờ worker hoàn tất. Với GPU, dùng event hoặc đồng bộ phù hợp runtime.

### 5.4. Warm-up và cold-start

Đo cold-start nếu người dùng thực sự chịu chi phí khởi tạo. Đo steady-state nếu mục tiêu là xử lý liên tục sau warm-up. Không trộn hai loại mẫu trong một thống kê mà không phân loại.

### 5.5. Trạng thái cache

Ghi rõ dữ liệu được tái sử dụng hay làm mới. Cache nóng và cache lạnh là hai kịch bản khác nhau. Nếu không thể kiểm soát trạng thái cache, hãy ghi đó là một nguồn biến động.

### 5.6. Cô lập tài nguyên

Hạn chế tiến trình nền, tránh benchmark khác chạy đồng thời, và ghi chính sách CPU/worker nếu có. Không phải lúc nào cũng cần máy hoàn toàn nhàn rỗi; điều quan trọng là môi trường được mô tả và điều kiện so sánh nhất quán.

## 6. Thu thập nhiều mẫu và mô tả biến động

### 6.1. Một điểm đo không đủ

Thời gian chạy chịu ảnh hưởng của scheduler, cache, GC, page fault, nhiệt độ và tiến trình khác. Một mẫu đơn lẻ không thể mô tả phân bố.

### 6.2. Warm-up và mẫu chính thức

Tách số lượt warm-up khỏi số mẫu được phân tích. Ghi rõ số lượt mỗi loại. Nếu mỗi lần đo gồm một lô K thao tác, cũng phải ghi K.

### 6.3. Trung vị và trung bình

Trung bình:

\[
\bar t=\frac{1}{r}\sum_{i=1}^{r}t_i
\]

Trung vị ít nhạy với một số mẫu cực lớn. Có thể báo cáo cả hai khi cần. Đối với dịch vụ, phân vị cao như P90 hoặc P99 có thể quan trọng hơn trung bình.

### 6.4. Độ phân tán

Báo cáo độ lệch chuẩn, IQR hoặc khoảng tin cậy phù hợp. Nếu các mẫu có phân bố lệch, trung bình và độ lệch chuẩn có thể không mô tả tốt hình dạng phân bố.

### 6.5. Không xóa outlier tùy tiện

Nếu một mẫu chậm bất thường:
1. Kiểm tra log và trạng thái hệ thống.
2. Xác định có lỗi harness hoặc tiến trình can thiệp không.
3. Áp dụng quy tắc loại đã xác định trước nếu có.
4. Ghi số mẫu bị loại và lý do.

Nếu đang nghiên cứu latency thực tế, outlier có thể là phần quan trọng của kết quả.

### 6.6. Cỡ mẫu và độ ổn định

Không có số lần lặp cố định phù hợp mọi benchmark. Có thể tăng số mẫu cho đến khi ước lượng trung vị hoặc khoảng tin cậy đủ ổn định theo mục tiêu. Cần nêu cách chọn cỡ mẫu thay vì chỉ nói “đã chạy nhiều lần”.

## 7. Chuẩn hóa dữ liệu để so sánh mô hình

Thời gian tuyệt đối thường chứa hệ số máy và triển khai. Chuẩn hóa giúp quan sát hình dạng tăng trưởng.

### 7.1. Chuẩn hóa theo hàm dự đoán

Nếu dự đoán g(n), tính:

\[
Q(n)=\frac{T(n)}{g(n)}
\]

Nếu T(n)=Theta(g(n)) và các điều kiện phù hợp, Q(n) có thể nằm trong một khoảng hằng số khi n đủ lớn.

Ví dụ:
- Với dự đoán tuyến tính, xem T(n)/n.
- Với n log n, xem T(n)/(n log n).
- Với bậc hai, xem T(n)/n².

Không kỳ vọng Q(n) phẳng ở mọi n vì số hạng bậc thấp và overhead có thể chi phối.

### 7.2. Chuẩn hóa theo phép toán được đếm

Nếu lý thuyết dự đoán số phép so sánh C(n), đo trực tiếp C(n) và tính:

\[
R(n)=\frac{C_{\text{measured}}(n)}{g(n)}
\]

Đây thường là cách kiểm tra mô hình thuật toán sát hơn thời gian thực tế. Cần bảo đảm bộ đếm không làm thay đổi đáng kể chương trình; có thể dùng bản build instrumented riêng.

### 7.3. Tỷ lệ khi nhân đôi n

Tính:

\[
\rho(n)=\frac{T(2n)}{T(n)}
\]

Các xu hướng tham khảo trong miền tiệm cận:
| Mô hình | Tỷ lệ lý tưởng khi n lớn |
|---|---:|
| Theta(1) | 1 |
| Theta(log n) | tiến về 1 |
| Theta(n) | 2 |
| Theta(n log n) | tiến về 2 từ phía trên |
| Theta(n²) | 4 |
| Theta(n³) | 8 |

Với logarit, tỷ lệ chính xác phụ thuộc cơ số nhưng tỷ số giữa các biểu thức cùng cơ số không đổi.

### 7.4. Tỷ lệ có thể gây hiểu nhầm ở n nhỏ

Nếu:

\[
T(n)=a+bn
\]

thì:

\[
\frac{T(2n)}{T(n)}
=
\frac{a+2bn}{a+bn}
\]

Khi a lớn so với bn, tỷ lệ gần 1 dù phần phụ thuộc n là tuyến tính. Khi n lớn, tỷ lệ tiến về 2.

Do đó, không thể nhận dạng độ phức tạp chỉ bằng một tỷ lệ ở kích thước nhỏ.

### 7.5. Chuẩn hóa theo baseline

Có thể chia thời gian của thuật toán A cho baseline B trên cùng input:

\[
S(n)=\frac{T_A(n)}{T_B(n)}
\]

Tỷ lệ này cho biết tương quan trên môi trường và workload đã đo. Nó không tự cho biết bậc tiệm cận của A hoặc B.

## 8. So sánh bằng mô hình tăng trưởng và hồi quy

### 8.1. Mô hình có hệ số và overhead

Một mô hình thực nghiệm đơn giản có thể là:

\[
T(n)=a+b\,g(n)+\varepsilon
\]

Trong đó:
- a biểu diễn overhead gần cố định.
- b là hệ số phụ thuộc triển khai và máy.
- g(n) là hàm tăng trưởng giả thuyết.
- \(\varepsilon\) là nhiễu hoặc sai số mô hình.

Đây là mô hình gần đúng cho miền đo, không phải định nghĩa của Big-O.

### 8.2. So sánh các giả thuyết

Có thể thử một số hàm:
- 1.
- log n.
- n.
- n log n.
- n².
- n³.

Với mỗi hàm, khớp hệ số trên cùng tập dữ liệu và so sánh residual hoặc tiêu chí phù hợp. Không chọn mô hình chỉ vì nó có R² cao nhất; hàm nhiều tham số có thể khớp quá mức.

### 8.3. Biến đổi log-log

Nếu:

\[
T(n)\approx c n^p
\]

lấy log:

\[
\log T(n)\approx\log c+p\log n
\]

Độ dốc của đường log T theo log n có thể ước lượng p. Nhưng nếu có overhead a hoặc dữ liệu đi qua nhiều chế độ cache, đường log-log có thể cong và độ dốc thay đổi.

### 8.4. n log n không phải lũy thừa cố định

Trên một miền n hẹp, n log n có thể trông gần n^p với p hơi lớn hơn 1. Vì vậy hồi quy log-log trên ít điểm không đủ để kết luận phân biệt tuyến tính, n log n và n^1.1.

Cần kết hợp tỷ lệ, chuẩn hóa, nhiều kích thước và lý do thuật toán.

### 8.5. Chia dữ liệu khi chọn mô hình

Nếu thử nhiều hàm trên cùng dữ liệu rồi chọn hàm đẹp nhất, có nguy cơ overfitting. Có thể:
- Dùng một phần kích thước để chọn mô hình.
- Dùng kích thước khác để kiểm tra dự đoán.
- So sánh khả năng dự đoán trên điểm chưa dùng khi khớp.

Mục tiêu là kiểm tra khả năng giải thích và dự đoán, không phải làm biểu đồ trông đẹp.

## 9. Phân tích residual và điểm gãy

### 9.1. Residual là gì?

Với mô hình dự đoán \(\hat T(n)\), residual:

\[
e(n)=T_{\text{observed}}(n)-\hat T(n)
\]

Residual cho biết mô hình lệch ở đâu. Cần xem residual theo n, không chỉ một con số tổng hợp.

### 9.2. Sai số tương đối

Có thể tính:

\[
e_{\text{rel}}(n)=
\frac{T_{\text{observed}}(n)-\hat T(n)}
{\hat T(n)}
\]

Sai số tương đối hữu ích khi thời gian tăng nhiều bậc độ lớn. Tuy nhiên, nếu \(\hat T(n)\) rất nhỏ hoặc gần 0, tỷ số không ổn định.

### 9.3. Residual có cấu trúc

Nếu residual dương ở mọi kích thước nhỏ rồi giảm dần, mô hình có thể thiếu overhead cố định. Nếu residual tăng mạnh sau một ngưỡng, có thể xuất hiện chuyển chế độ như cache miss, paging hoặc I/O.

Residual ngẫu nhiên quanh 0 thường phù hợp hơn với một mô hình đã nắm bắt xu hướng chính, nhưng không chứng minh mô hình đúng.

### 9.4. Điểm gãy

Một đường thời gian có thể có nhiều miền:
- L1/L2 cache.
- Last-level cache.
- RAM.
- Bộ nhớ ngoài.

Khi dữ liệu vượt một tầng, độ trễ hoặc thông lượng thay đổi. Mô hình một hàm đơn giản có thể không mô tả toàn miền.

### 9.5. Đừng ép một đường duy nhất

Nếu có điểm gãy, có thể báo cáo mô hình từng miền hoặc giải thích nguyên nhân hệ thống. Việc chia miền phải có cơ sở như kích thước working set, giới hạn bộ nhớ hoặc thay đổi workload, không chỉ vì nó làm khớp dữ liệu hơn.

## 10. Hằng số ẩn và overhead

### 10.1. Ký hiệu tiệm cận bỏ qua hằng số

Hai thuật toán đều Theta(n log n) có thể có thời gian:

\[
T_A(n)=5n\log n+20n
\]

\[
T_B(n)=40n\log n+2n
\]

Trên một miền n hữu hạn, A có thể nhanh hơn đáng kể. Tiệm cận không dự đoán hằng số cụ thể.

### 10.2. Overhead cố định

Một chương trình có thể mất thời gian khởi tạo runtime, tạo worker, cấp phát bộ đệm hoặc gọi API. Với n nhỏ, phần này chi phối.

Một mô hình thực nghiệm có thể thêm hằng số a để biểu diễn overhead, nhưng không nên nhầm a với một bảo đảm lý thuyết chung.

### 10.3. Chi phí cache và bộ nhớ

Số thao tác giống nhau nhưng thứ tự truy cập khác nhau có thể tạo thời gian khác:
- Truy cập tuần tự tận dụng locality.
- Truy cập ngẫu nhiên gây cache miss.
- Cấu trúc pointer-heavy có thể tốn nhiều lần dereference.
- Working set vượt cache làm thay đổi thông lượng.

### 10.4. Vectorization và compiler

Compiler có thể:
- Vector hóa vòng lặp.
- Inline hàm.
- Loại bỏ phép tính dư.
- Thay đổi thứ tự lệnh.
- Chọn thư viện hoặc thuật toán khác theo kích thước.

Ghi compiler, cờ tối ưu và phiên bản. Khi so sánh, không thay đổi nhiều yếu tố cùng lúc.

### 10.5. Branch prediction

Một nhánh dễ dự đoán có thể chạy nhanh hơn nhánh phụ thuộc dữ liệu ngẫu nhiên dù số phép so sánh tương tự. Nếu benchmark cho thấy sai khác, có thể đo thêm branch misses hoặc tạo workload kiểm soát phân bố nhánh.

## 11. Đối chiếu thời gian, bộ nhớ và số thao tác riêng biệt

### 11.1. Thời gian

Đo wall-clock time khi quan tâm thời gian hoàn thành; CPU time khi quan tâm lượng CPU. Với thuật toán song song, tổng CPU time có thể lớn hơn wall time.

### 11.2. Bộ nhớ

Đo peak resident memory, heap allocation, số byte cấp phát hoặc auxiliary space tùy câu hỏi. Không đánh đồng:
- Tổng số byte đã cấp phát.
- Bộ nhớ còn sống.
- Bộ nhớ đỉnh.
- Dung lượng cấu trúc logic.

### 11.3. Số phép toán

Có thể instrument bộ đếm:
- So sánh.
- Phép gán.
- Truy cập phần tử.
- Lời gọi đệ quy.
- Số lần đọc/ghi logic.

Bộ đếm instrumented làm tăng overhead; dùng build riêng và không so thời gian trực tiếp với build tối ưu nếu instrumentation thay đổi hành vi.

### 11.4. I/O

Ghi số block hoặc byte đọc/ghi, số request, throughput và latency. Một lần read logic không nhất thiết tương ứng một lần truy cập thiết bị vật lý.

### 11.5. Song song

Đo work, span nếu có công cụ, wall time, CPU time, speedup, efficiency và giao tiếp. Không suy ra hiệu quả song song chỉ từ số worker.

## 12. Ví dụ 1: đối chiếu thuật toán tuyến tính

Giả sử thuật toán duyệt một mảng và đếm số phần tử dương.

### 12.1. Dự đoán

Mã giả:

    count = 0
    for x in A:
        if x > 0:
            count = count + 1

Có n phần tử, mỗi phần tử được kiểm tra một lần. Số phép kiểm tra là n và thời gian RAM là Theta(n). Bộ nhớ phụ O(1).

### 12.2. Thiết kế phép đo

- Sinh mảng trước vùng đo.
- Dùng cùng mảng cho các bản build.
- Đo riêng vòng duyệt.
- Xác minh count sau khi dừng đồng hồ.
- Dùng nhiều n và nhiều seed.
- Báo median và phân vị.

### 12.3. Dự đoán tỷ lệ

Khi n tăng gấp đôi, số phép kiểm tra tăng chính xác gấp đôi. Thời gian không nhất thiết tăng chính xác gấp đôi vì overhead và cache.

### 12.4. Chuẩn hóa

Tính T(n)/n. Nếu vùng đo đủ lớn và workload ổn định, tỷ số có thể dao động quanh một mức tương đối ổn định.

Nếu T(n)/n giảm mạnh ở kích thước nhỏ, overhead cố định có thể đang được phân bổ cho nhiều phần tử hơn.

### 12.5. Diễn giải

Nếu thời gian tăng gần tuyến tính nhưng bộ nhớ đỉnh tăng bất thường, có thể benchmark hoặc runtime đang tạo bản sao dữ liệu. Kết quả bộ nhớ cần được giải thích riêng.

## 13. Ví dụ 2: đối chiếu n log n và n²

Giả sử so sánh hai cách sắp xếp trên cùng input.

### 13.1. Dự đoán

Thuật toán A có mô hình so sánh Theta(n log n). Thuật toán B có mô hình Theta(n²) trong worst-case và workload đã chọn kích hoạt hành vi gần worst-case.

### 13.2. Chọn dãy n

Dùng nhiều kích thước tăng dần, ví dụ n, 2n, 4n, 8n, nhưng dừng trước khi vượt giới hạn tài nguyên. Thêm điểm dày hơn quanh nơi hai thuật toán đổi thứ tự thời gian.

### 13.3. Chuẩn hóa

Với A, xem:

\[
Q_A(n)=T_A(n)/(n\log_2 n)
\]

Với B, xem:

\[
Q_B(n)=T_B(n)/n^2
\]

Nếu mô hình và miền đủ lớn, các tỷ số có thể ổn định tương đối. Không yêu cầu chúng bằng nhau hoặc bằng một hằng số lý thuyết cụ thể.

### 13.4. Điểm giao

Dù A có bậc tốt hơn, B có thể nhanh hơn ở n nhỏ do hằng số thấp và mã đơn giản. Điểm giao phụ thuộc triển khai và máy.

### 13.5. Tránh kết luận quá mức

Nếu B không thể chạy ở n rất lớn, dữ liệu không đủ để đo trực tiếp miền tiệm cận. Có thể dùng phân tích lý thuyết và dữ liệu ở miền khả thi, nhưng phải nói rõ giới hạn.

## 14. Ví dụ 3: đồ thị thưa và đồ thị dày

Giả sử BFS dùng danh sách kề.

### 14.1. Dự đoán

Thời gian:

\[
T(V,E)=\Theta(V+E)
\]

Bộ nhớ phụ cho visited và queue là O(V), không tính danh sách kề đầu vào.

### 14.2. Hai họ dữ liệu

- Đồ thị thưa: E=Theta(V).
- Đồ thị dày: E=Theta(V²).

Nếu chỉ dùng đồ thị thưa, ta quan sát gần tuyến tính theo V. Điều đó không có nghĩa BFS có worst-case O(V).

### 14.3. Thiết kế

Tăng V trong mỗi họ, giữ quy tắc tạo cạnh và seed. Ghi E thực tế cho từng graph. Đo thời gian duyệt và peak memory riêng.

### 14.4. Chuẩn hóa theo V+E

Tính:

\[
Q(V,E)=T(V,E)/(V+E)
\]

Nếu biểu diễn và workload ổn định, tỷ số có thể tương đối ổn định. Nếu không, xem cache locality, phân bố bậc, cấp phát danh sách và chi phí hàng đợi.

### 14.5. Kết luận đúng phạm vi

Báo cáo hai họ dữ liệu riêng. Không dùng đồ thị thưa để tuyên bố hiệu năng trên đồ thị dày.

## 15. Ví dụ 4: điểm gãy do bộ nhớ

Một thuật toán quét mảng có thời gian RAM Theta(n), nhưng working set lớn dần.

### 15.1. Dự đoán đơn giản

Nếu mỗi phần tử được đọc một lần, số thao tác là n. Mô hình RAM cho cận tuyến tính.

### 15.2. Quan sát có thể xảy ra

Ở n nhỏ, mảng nằm trong cache. Ở n lớn, dữ liệu nằm trong RAM và có thể chịu độ trễ truy cập cao hơn. Khi vượt RAM, paging hoặc I/O có thể khiến thời gian tăng đột biến.

### 15.3. Phân tích

Đường thời gian có thể gồm nhiều miền tuyến tính với hệ số khác nhau, hoặc một điểm gãy. Cận số thao tác vẫn tuyến tính, nhưng thời gian thực không còn được mô tả bởi một hằng số chi phí cho mỗi truy cập.

### 15.4. Thí nghiệm bổ sung

Đo:
- Cache miss nếu công cụ hỗ trợ.
- Bytes đọc từ RAM hoặc storage.
- Page faults.
- Peak working set.
- Thời gian theo kích thước qua ngưỡng cache và RAM.

Không cần thu thập mọi counter; chọn chỉ số liên quan đến giả thuyết.

## 16. Ví dụ 5: khấu hao so với thời gian từng thao tác

Một mảng động append phần tử và tăng dung lượng hình học.

### 16.1. Dự đoán lý thuyết

Một append bình thường tốn O(1). Một append mở rộng có thể tốn O(n). Trên m thao tác, tổng chi phí là O(m), nên chi phí khấu hao mỗi thao tác O(1).

### 16.2. Phép đo

Ghi thời gian từng append hoặc theo lô. Có thể thấy các đỉnh lớn tại lần mở rộng dung lượng. Trung bình tích lũy:

\[
A(m)=\frac{\sum_{i=1}^{m}t_i}{m}
\]

có thể ổn định hơn thời gian của từng thao tác.

### 16.3. Không diễn giải sai

Một vài lần append chậm không bác bỏ O(1) khấu hao. Nhưng nếu tổng thời gian qua m thao tác tăng nhanh hơn tuyến tính trong điều kiện đã kiểm soát, cần kiểm tra chiến lược cấp phát hoặc giả định tăng dung lượng.

### 16.4. Đo cả latency và tổng chi phí

Báo cáo:
- Phân bố thời gian từng append.
- Số lần mở rộng.
- Tổng thời gian m thao tác.
- Chi phí trung bình.
- Dung lượng và số byte sao chép.

Như vậy có thể thấy cả spike và bảo đảm trên chuỗi.

## 17. Đối chiếu xác suất và kỳ vọng

### 17.1. Xác định nguồn ngẫu nhiên

Có thể có hai nguồn:
- Dữ liệu đầu vào được lấy từ phân phối.
- Thuật toán tự sinh số ngẫu nhiên.

Ghi rõ nguồn nào được thay đổi và nguồn nào được cố định.

### 17.2. Ước lượng kỳ vọng

Với r lần chạy độc lập có thời gian t_i:

\[
\hat{\mu}=\frac{1}{r}\sum_{i=1}^{r}t_i
\]

Đây là ước lượng mẫu của kỳ vọng trong phân phối được lấy mẫu. Cần đủ mẫu và mô tả phân phối.

### 17.3. Xác suất thất bại

Với thuật toán Monte Carlo, ngoài thời gian còn cần đo tỷ lệ trả lời sai hoặc xác suất lỗi theo cấu hình. Tăng số lần lặp có thể giúp ước lượng xác suất nhỏ nhưng không thể xác nhận xác suất cực nhỏ từ ít mẫu.

### 17.4. High-probability và expected

Expected time thấp không bảo đảm mọi lần chạy đều nhanh. Có thể cần báo cáo phân vị cao hoặc cận xác suất cho tail.

### 17.5. Seed và độc lập

Nếu dùng cùng seed trong mọi lần chạy, mẫu không độc lập theo cách mong muốn. Nếu dùng seed khác nhau, ghi danh sách hoặc quy tắc sinh seed. Tái lập và tính đa dạng cần được cân bằng.

## 18. Đối chiếu thuật toán song song

### 18.1. Dự đoán work và span

Với work W và span S, thời gian trên P bộ xử lý lý tưởng bị chặn dưới bởi:

\[
T_P\geq\max(W/P,S)
\]

Thời gian thực tế còn overhead lập lịch, đồng bộ, giao tiếp và tranh chấp.

### 18.2. Đo các mức P

Giữ workload cố định, thay số worker P theo một dãy có ý nghĩa. Ghi wall time và CPU time.

### 18.3. Speedup và efficiency

\[
Speedup(P)=T_1/T_P
\]

\[
Efficiency(P)=Speedup(P)/P
\]

Nếu speedup giảm khi P tăng, có thể span, giao tiếp hoặc băng thông đã chi phối.

### 18.4. Cẩn thận với benchmark không đồng nhất

T1 và TP phải đo cùng công việc, cùng input, cùng phạm vi. Nếu T1 không tính khởi tạo còn TP tính tạo pool, speedup bị méo.

### 18.5. Scaling mạnh và scaling yếu

- Strong scaling: giữ tổng kích thước bài toán cố định, tăng P.
- Weak scaling: tăng kích thước theo P để giữ workload mỗi worker gần cố định.

Hai thí nghiệm trả lời câu hỏi khác nhau. Báo cáo phải ghi rõ loại scaling.

## 19. Phân tích bộ nhớ và các tài nguyên khác

### 19.1. Đối chiếu auxiliary space

Nếu lý thuyết dự đoán O(n), đo peak memory theo n. Tỷ lệ peak/n có thể ổn định khi n đủ lớn, nhưng allocator và runtime có overhead.

### 19.2. Tổng allocation không phải peak

Tổng số byte được cấp phát qua thời gian có thể lớn hơn nhiều bộ nhớ sống đồng thời. Ghi rõ metric:
- Allocation volume.
- Live heap.
- Peak resident set.
- Stack usage.
- GPU memory.

### 19.3. Tài nguyên ngoài thời gian

Một thuật toán có thể có thời gian gần nhau nhưng khác:
- Số phép so sánh.
- Số lần cấp phát.
- Bytes truyền.
- Số block I/O.
- Số khóa hoặc lần đồng bộ.

Chọn metric theo nút thắt đang nghiên cứu.

### 19.4. Đơn vị và cách đo

Ghi đơn vị bytes, KiB, MiB hoặc GiB; phân biệt đơn vị thập phân và nhị phân nếu cần. Ghi công cụ và thời điểm lấy mẫu.

## 20. Quy trình điều tra khi lý thuyết và thực nghiệm khác nhau

Khi dữ liệu không khớp dự đoán, không vội sửa kết luận. Dùng một chuỗi kiểm tra có hệ thống.

### 20.1. Xác nhận chương trình đúng

- Kiểm tra đầu ra trên test nhỏ.
- So sánh với lời giải tham chiếu.
- Kiểm tra trường hợp biên.
- Xác nhận không có lỗi hoặc bỏ sót nhánh.

### 20.2. Xác nhận benchmark đo đúng

- Kiểm tra mốc bắt đầu/kết thúc.
- Loại bỏ việc tạo dữ liệu hoặc xuất kết quả ngoài phạm vi nếu cần.
- Chờ tác vụ bất đồng bộ hoàn tất.
- Bảo đảm compiler không loại bỏ phép tính.
- Xác minh trạng thái input giữa các lần chạy.

### 20.3. Xác nhận tham số

- n có đúng là kích thước dữ liệu?
- Có tham số m hoặc q bị bỏ sót?
- Số bit có tăng theo n?
- Dữ liệu có cấu trúc khác dự kiến?
- Số cạnh E có thực sự theo quan hệ đã giả định?

### 20.4. Kiểm tra miền kích thước

Miền đo có thể quá nhỏ để quan sát số hạng trội. Hoặc quá lớn khiến cache, RAM và I/O đổi chế độ. Hãy ghi rõ miền và tìm điểm gãy.

### 20.5. Kiểm tra hằng số và overhead

Nếu đường có dạng a+b g(n), a có thể chi phối n nhỏ. Đo một baseline phù hợp để ước lượng overhead, nhưng tránh trừ máy móc các phép đo không cùng điều kiện.

### 20.6. Kiểm tra cấu trúc truy cập

Hai triển khai có cùng số phép toán nhưng locality khác nhau. Xem cache miss, branch miss, allocation hoặc bytes truyền nếu có bằng chứng cần thiết.

### 20.7. Kiểm tra mô hình

Có thể mô hình RAM quá đơn giản. Với dữ liệu ngoài bộ nhớ, dùng mô hình I/O; với số lớn, dùng bit complexity; với chuỗi thao tác, dùng khấu hao; với thuật toán ngẫu nhiên, dùng xác suất; với chương trình song song, dùng work/span.

### 20.8. Ghi nhận kết quả âm

Nếu một giả thuyết không được hỗ trợ, ghi điều đó. Kết quả âm có giá trị khi thiết kế thí nghiệm, dữ liệu và giới hạn đều minh bạch.

## 21. Tránh sai lệch trong thiết kế và diễn giải

### 21.1. Chọn lọc kích thước

Chỉ báo cáo các n làm đường cong đẹp có thể tạo ấn tượng sai. Định nghĩa dãy kích thước trước hoặc giải thích mọi điểm bị loại.

### 21.2. Chạy nhiều lần rồi chỉ chọn lần nhanh nhất

Best observed time thường bỏ qua nhiễu và không đại diện latency điển hình. Chọn thống kê trước và báo cáo phân bố.

### 21.3. Thay đổi nhiều yếu tố cùng lúc

Nếu đổi thuật toán, compiler, cờ tối ưu, số luồng và input đồng thời, không thể biết yếu tố nào tạo ra khác biệt. Thay từng yếu tố hoặc dùng thiết kế thí nghiệm có kiểm soát.

### 21.4. Tái sử dụng dữ liệu đã biến đổi

Input bị sắp xếp, cache nóng hoặc trạng thái đã được cập nhật có thể khiến lần sau khác lần đầu. Làm mới trạng thái theo mục tiêu và ghi quy trình.

### 21.5. Overfitting mô hình

Một hàm nhiều tham số có thể khớp hoàn hảo vài điểm. Cần ưu tiên mô hình đơn giản phù hợp lý thuyết, kiểm tra trên kích thước chưa dùng và giải thích tham số.

### 21.6. Nhầm tương quan với nguyên nhân

Thời gian tăng đột ngột cùng lúc kích thước tăng không chứng minh cache là nguyên nhân. Cần counter, thí nghiệm can thiệp hoặc bằng chứng độc lập để hỗ trợ giải thích.

### 21.7. Khái quát vượt workload

Kết quả trên dữ liệu ngẫu nhiên không tự đại diện cho worst-case hoặc dữ liệu sản xuất. Ghi phạm vi kết luận.

## 22. Báo cáo có thể tái hiện

Một báo cáo tái hiện được phải giúp người khác biết chính xác cần chạy gì và diễn giải ra sao.

### 22.1. Mô tả thuật toán

Ghi:
- Mô tả hoặc mã nguồn.
- Phiên bản commit hoặc mã băm.
- Cấu trúc dữ liệu.
- Compiler/runtime.
- Cờ tối ưu.
- Thư viện phụ thuộc.

### 22.2. Mô tả môi trường

Ghi:
- CPU, số lõi và luồng.
- RAM và thiết bị lưu trữ.
- GPU nếu có.
- Hệ điều hành và kernel.
- Runtime, compiler và phiên bản.
- Chính sách nguồn, affinity và số worker nếu liên quan.

### 22.3. Mô tả dữ liệu

Ghi:
- Kích thước từng tham số.
- Phân phối và cấu trúc.
- Seed.
- Nguồn dữ liệu.
- Quy tắc tạo, làm sạch và lưu.
- Checksum hoặc định danh phiên bản khi có thể.

### 22.4. Mô tả phép đo

Ghi:
- Phạm vi đo.
- Đồng hồ hoặc công cụ.
- Warm-up.
- Số lần lặp.
- Số thao tác mỗi mẫu.
- Thứ tự chạy.
- Thống kê.
- Quy tắc xử lý outlier.
- Các metric phụ.

### 22.5. Công bố dữ liệu thô

Nếu có thể, lưu:
- Mỗi mẫu thời gian.
- Kích thước và seed tương ứng.
- Metadata môi trường.
- Log lỗi và mẫu bị loại.
- Script tổng hợp.
- Biểu đồ và bảng được sinh từ dữ liệu.

Không chỉ lưu ảnh biểu đồ; dữ liệu thô cho phép người khác kiểm tra thống kê.

### 22.6. Lưu lệnh chạy

Ghi chính xác câu lệnh hoặc cấu hình benchmark. Nếu có tham số dòng lệnh, ghi giá trị mặc định và giá trị thực tế.

### 22.7. Tách kết quả và diễn giải

Báo cáo kết quả quan sát trước, sau đó mới diễn giải. Không viết một giả thuyết như thể đó là dữ liệu đo.

## 23. Mẫu bảng và biểu đồ

### 23.1. Bảng mẫu thời gian

| n | Số mẫu | Median | P90 | Min | Max | Đơn vị |
|---:|---:|---:|---:|---:|---:|---|
| 1.000 | r | đo | đo | đo | đo | ms |
| 2.000 | r | đo | đo | đo | đo | ms |
| 4.000 | r | đo | đo | đo | đo | ms |
| 8.000 | r | đo | đo | đo | đo | ms |

Các ô “đo” cần được thay bằng số thực nghiệm. Bảng không phải dữ liệu giả lập.

### 23.2. Đồ thị log-log

Đồ thị log-log có thể giúp nhận biết dạng lũy thừa. Trục x là log n, trục y là log T(n). Độ dốc gần p gợi ý mô hình n^p trong miền quan sát.

Không dùng độ dốc này như chứng minh; overhead, điểm gãy và n log n có thể làm đường cong.

### 23.3. Đồ thị chuẩn hóa

Vẽ T(n)/g(n) theo n cho từng giả thuyết. Nếu một mô hình phù hợp, tỷ số có thể ổn định trong miền đủ lớn. So sánh nhiều hàm trên cùng trục hoặc dùng panel riêng để tránh đánh lừa tỷ lệ.

### 23.4. Đồ thị residual

Vẽ residual tuyệt đối hoặc tương đối theo n. Một xu hướng có cấu trúc báo hiệu mô hình thiếu thành phần hoặc có điểm gãy.

### 23.5. Thanh sai số

Dùng khoảng tin cậy, IQR hoặc phân vị để thể hiện độ biến động. Chú giải rõ thanh sai số biểu diễn đại lượng nào; không gắn nhãn chung chung “error”.

## 24. Quy trình thực hành từ đầu đến cuối

1. **Phát biểu câu hỏi.** Muốn kiểm tra cận lý thuyết, so sánh hai triển khai hay đo hiệu năng đầu cuối?
2. **Ghi giả định.** Mô hình tính toán, loại đầu vào, phân phối, trạng thái và miền kích thước.
3. **Chọn tham số.** Xác định n, m, V, E, q, số bit, B hoặc P cần thay đổi.
4. **Đưa ra dự đoán.** Viết hàm g(n,...) và nói rõ đại lượng dự đoán.
5. **Chọn workload.** Có trường hợp đại diện, biên và xấu nhất phù hợp.
6. **Tạo dữ liệu tái lập.** Ghi seed hoặc định danh tập dữ liệu.
7. **Xác định ranh giới.** Tách generate, setup, core, verify và output.
8. **Kiểm tra đúng đắn.** Chạy test trước khi thu thập hiệu năng.
9. **Warm-up và thu mẫu.** Ghi số lượt và số mẫu chính thức.
10. **Đo metric liên quan.** Thời gian, bộ nhớ, số thao tác, I/O hoặc work/span.
11. **Tổng hợp thống kê.** Median, phân vị, độ phân tán và khoảng tin cậy phù hợp.
12. **Chuẩn hóa.** Tính T/g(n), tỷ lệ nhân đôi hoặc số thao tác trên hàm dự đoán.
13. **So sánh mô hình.** Xem residual và kiểm tra khả năng dự đoán ở kích thước chưa dùng.
14. **Điều tra sai khác.** Kiểm tra benchmark, tham số, hằng số, cache, I/O và mô hình.
15. **Báo cáo.** Lưu mã, dữ liệu, lệnh chạy, môi trường, dữ liệu thô và giới hạn kết luận.

## 25. Bài tập tự kiểm tra

### Bài 1: Ý nghĩa của Theta

Một phân tích chứng minh T(n)=Theta(n log n). Điều đó dự đoán điều gì khi n tăng gấp đôi ở miền đủ lớn?

**Đáp án tham khảo:** Tỷ lệ gần \(2(1+\log 2/\log n)\), lớn hơn 2 và tiến dần về 2 khi n tăng. Hệ số và overhead thực tế có thể làm sai khác ở miền hữu hạn.

### Bài 2: Cận trên

Một thuật toán chỉ được chứng minh O(n²), nhưng benchmark cho thấy thời gian gần tuyến tính. Có mâu thuẫn không?

**Đáp án tham khảo:** Không. O(n²) chỉ là cận trên; thuật toán có thể chạy tốt hơn trên workload đo hoặc có cận chặt nhỏ hơn.

### Bài 3: Dãy kích thước

Vì sao dãy n, 2n, 4n, 8n hữu ích?

**Đáp án tham khảo:** Mỗi bước nhân đôi kích thước, thuận tiện quan sát tỷ lệ tăng trưởng và so với tỷ lệ lý tưởng của các hàm phổ biến.

### Bài 4: Hai tham số

Một thuật toán có T(n,m)=Theta(n+m). Nếu chỉ tăng n trong khi giữ m cố định, có thể kết luận ảnh hưởng của m không?

**Đáp án tham khảo:** Không. Cần thay đổi m độc lập hoặc có thiết kế nhiều miền để quan sát đóng góp của cả hai.

### Bài 5: Tỷ lệ nhân đôi

Với T(n)=a+bn, vì sao T(2n)/T(n) có thể gần 1 khi n nhỏ?

**Đáp án tham khảo:** Overhead cố định a chi phối cả hai mẫu; khi n tăng, phần bn lớn dần và tỷ lệ tiến về 2.

### Bài 6: Chuẩn hóa

Nếu dự đoán Theta(n²), nên xem tỷ số nào?

**Đáp án tham khảo:** T(n)/n². Trong miền phù hợp, tỷ số có thể tương đối ổn định nếu mô hình và workload phản ánh đúng chi phí.

### Bài 7: Workload worst-case

Một benchmark dùng mảng ngẫu nhiên cho thuật toán có worst-case O(n²). Có thể nói đã kiểm tra worst-case không?

**Đáp án tham khảo:** Không. Cần xây dựng đầu vào gây worst-case hoặc có chứng minh dữ liệu ngẫu nhiên kích hoạt hành vi đó theo mô hình cụ thể.

### Bài 8: Outlier

Một mẫu chậm hơn nhiều lần. Có nên xóa mẫu đó trước khi tính median?

**Đáp án tham khảo:** Không. Median vốn ít nhạy với outlier. Cần điều tra nguyên nhân và chỉ loại theo quy tắc định trước, có báo cáo.

### Bài 9: Điểm gãy

Thời gian tăng nhanh khi mảng vượt một kích thước cụ thể. Một nguyên nhân khả dĩ là gì?

**Đáp án tham khảo:** Working set vượt cache hoặc RAM, gây thay đổi cache miss, paging hoặc I/O. Cần counter hoặc thí nghiệm bổ sung để xác nhận.

### Bài 10: Hồi quy log-log

Độ dốc gần 1.2 trên vài điểm có chứng minh thuật toán là Theta(n^1.2) không?

**Đáp án tham khảo:** Không. Miền quan sát hẹp, overhead, n log n và điểm gãy có thể tạo độ dốc tương tự. Cần kết hợp lý thuyết và kiểm tra ngoài mẫu.

### Bài 11: Khấu hao

Một append riêng lẻ mất O(n) khi mở rộng mảng. Điều này có bác bỏ O(1) khấu hao không?

**Đáp án tham khảo:** Không. Phân tích khấu hao áp dụng cho tổng chi phí chuỗi thao tác; một số thao tác đắt được bù bởi nhiều thao tác rẻ.

### Bài 12: Tái lập

Để tái tạo workload ngẫu nhiên, cần lưu thông tin gì?

**Đáp án tham khảo:** Seed, thuật toán sinh dữ liệu, phiên bản và tham số; nếu dùng dữ liệu thực, cần định danh phiên bản hoặc checksum cùng quy tắc tiền xử lý.

### Bài 13: So sánh song song

Tại sao T1 và TP phải đo cùng phạm vi?

**Đáp án tham khảo:** Nếu một phép đo tính khởi tạo hoặc đồng bộ còn phép kia không, speedup bị méo và không phản ánh cùng công việc.

### Bài 14: Bộ nhớ

Một thuật toán cấp phát tổng cộng 2 GB nhưng peak resident memory 300 MB. Có thể báo O(2 GB) auxiliary space không?

**Đáp án tham khảo:** Không thể suy ra như vậy. Tổng allocation và peak live memory là metric khác nhau; phải nêu rõ đại lượng và mô hình.

### Bài 15: Dữ liệu âm

Một kết quả không phù hợp dự đoán có giá trị không?

**Đáp án tham khảo:** Có. Nếu thí nghiệm được thiết kế và báo cáo minh bạch, kết quả có thể chỉ ra giả định sai, điểm gãy hoặc giới hạn của mô hình.

### Bài 16: Benchmark và chứng minh

Nếu thời gian tăng gấp bốn khi n tăng gấp đôi trong năm kích thước, đã chứng minh Theta(n²) chưa?

**Đáp án tham khảo:** Chưa. Đây là bằng chứng thực nghiệm trên các mẫu đã đo; cận tiệm cận cần chứng minh lý thuyết.

### Bài 17: Residual

Residual dương và tăng nhanh ở kích thước lớn có thể gợi ý điều gì?

**Đáp án tham khảo:** Mô hình đang dự đoán thấp, có thể bỏ sót chi phí hoặc có điểm gãy như cache, RAM, I/O hay phân bổ.

### Bài 18: Chọn mô hình

Một thuật toán thao tác số nguyên có hàng triệu bit. Mô hình RAM từ máy có đủ không?

**Đáp án tham khảo:** Không nếu cần phản ánh chi phí số học theo độ dài biểu diễn. Cần phân tích bit complexity hoặc một mô hình số học lớn phù hợp.

## 26. Ghi nhớ

Đối chiếu lý thuyết và thực nghiệm bắt đầu bằng một giả thuyết rõ ràng: hàm tăng trưởng nào, tham số nào, workload nào, tài nguyên nào và miền nào. Ký hiệu tiệm cận mô tả xu hướng theo mô hình; benchmark đo một triển khai trên một môi trường. Hai phía không cần trùng từng điểm, nhưng mọi sai khác phải được giải thích bằng bằng chứng hoặc được ghi nhận là chưa rõ.

Thiết kế thí nghiệm có thể tái hiện cần kiểm soát dữ liệu, seed, trạng thái, ranh giới đo, warm-up, số mẫu và cấu hình. Dùng nhiều kích thước, nhiều workload phù hợp với trường hợp phân tích, và đo riêng thời gian, bộ nhớ, số thao tác, I/O hoặc work/span. Báo cáo trung vị, phân vị, độ biến động và dữ liệu thô; không chọn mẫu đẹp hoặc xóa outlier tùy tiện.

Để so sánh mô hình, có thể xem tỷ lệ T(2n)/T(n), chuẩn hóa T(n)/g(n), hồi quy và residual. Các công cụ này giúp nhận biết xu hướng và điểm gãy, nhưng không thay thế chứng minh. Hằng số, overhead, cache, compiler, locality và giới hạn tài nguyên có thể làm thay đổi hình dạng đo trong miền hữu hạn.

Một kết quả tốt cho phép người khác chạy lại và kiểm tra: có mã, dữ liệu hoặc cách sinh dữ liệu, cấu hình, lệnh chạy, phương pháp đo, dữ liệu thô và giới hạn kết luận. Khi lý thuyết và thực nghiệm khác nhau, hãy kiểm tra tính đúng đắn, benchmark, tham số, workload, mô hình và môi trường theo thứ tự. Ghi cả kết quả không phù hợp; đó là bằng chứng để cải thiện mô hình và hiểu rõ thuật toán hơn.
