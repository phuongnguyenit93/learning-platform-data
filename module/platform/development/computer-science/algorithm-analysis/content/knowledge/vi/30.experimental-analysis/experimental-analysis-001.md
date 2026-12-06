# Chuyển câu hỏi phân tích thành giả thuyết có thể kiểm tra

Phân tích lý thuyết cho ta dự đoán về cách thời gian, bộ nhớ hoặc số lần I/O tăng khi kích thước đầu vào thay đổi. Đo thực nghiệm giúp kiểm tra dự đoán đó trên một cài đặt, tập dữ liệu và môi trường cụ thể. Để thí nghiệm có ý nghĩa, câu hỏi ban đầu phải được chuyển thành một giả thuyết có thể kiểm tra: nêu rõ thuật toán nào, đầu vào nào, đại lượng nào được đo, dự đoán định lượng ra sao và kết quả nào sẽ khiến ta bác bỏ dự đoán.

Một câu như “thuật toán A nhanh hơn B” còn quá mơ hồ. Cần xác định nhanh hơn theo thời gian tường, CPU time hay độ trễ phân vị; trên kích thước và phân bố đầu vào nào; với phiên bản trình biên dịch và phần cứng nào; và mức chênh lệch tối thiểu nào có ý nghĩa thực tế. Một giả thuyết tốt nối được mô hình độ phức tạp với phép đo có thể lặp lại, đồng thời không khẳng định nhiều hơn những gì dữ liệu hỗ trợ.

Bài học thuộc chương **Phân tích thực nghiệm** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Chuyển câu hỏi hiệu năng thành câu hỏi đo lường cụ thể.
- Xác định biến độc lập, biến phụ thuộc, biến kiểm soát và đơn vị thí nghiệm.
- Viết giả thuyết không, giả thuyết đối và dự đoán định lượng.
- Liên hệ giả thuyết với mô hình \(O\), \(\Theta\), \(\Omega\), hệ thức truy hồi hoặc mô hình chi phí.
- Chọn kích thước, phân bố và cấu trúc đầu vào phù hợp.
- Thiết kế benchmark có lặp, ngẫu nhiên hóa và kiểm soát nhiễu.
- Diễn giải khoảng tin cậy, kích thước hiệu ứng và giới hạn suy luận.
- Phân biệt bằng chứng thực nghiệm trên miền đo với chứng minh tiệm cận.

## 1. Vì sao cần giả thuyết có thể kiểm tra?

Phân tích thuật toán thường đưa ra các kết luận dạng:

\[
T_A(n)=O(n\log n),\qquad
T_B(n)=O(n^2)
\]

Đây là phát biểu về tốc độ tăng tiệm cận trong một mô hình chi phí. Nó không tự động cho biết thuật toán nào chạy nhanh hơn ở mọi kích thước thực tế. Hằng số ẩn, chi phí khởi tạo, cấp phát bộ nhớ, cache, I/O và chất lượng cài đặt có thể làm thuật toán có bậc tăng thấp hơn vẫn chậm hơn trên đầu vào nhỏ.

Thí nghiệm tốt không chỉ hỏi “có nhanh hơn không?” mà cần xác định:

1. Điều gì được dự đoán từ phân tích?
2. Đại lượng quan sát nào phản ánh dự đoán đó?
3. Đầu vào và môi trường nào được giữ cố định hoặc thay đổi?
4. Kết quả nào sẽ phù hợp với giả thuyết?
5. Kết quả nào sẽ mâu thuẫn với giả thuyết?
6. Mức bất định của phép đo lớn đến đâu?

Một giả thuyết phải có khả năng bị bác bỏ bởi một kết quả quan sát được. Nếu mọi kết quả đều có thể được giải thích là “đúng với giả thuyết”, phát biểu chưa đủ cụ thể để kiểm tra.

## 2. Bắt đầu từ câu hỏi phân tích

Một câu hỏi phân tích tốt xác định một hiện tượng cần giải thích hoặc một lựa chọn cần đánh giá.

Ví dụ:

- Thời gian của thuật toán sắp xếp A tăng gần \(n\log n\) hay gần \(n^2\)?
- Khi tăng kích thước đầu vào gấp đôi, bộ nhớ đỉnh tăng bao nhiêu?
- Gom các yêu cầu đọc thành lô có giảm số lần I/O không?
- Tăng số luồng từ 4 lên 8 có cải thiện thời gian tường không?
- Cấu trúc dữ liệu mới có giảm độ trễ p95 của truy vấn không?
- Chi phí tạo tác vụ có chiếm phần đáng kể thời gian thực thi không?

Một câu hỏi nên tránh gộp nhiều vấn đề. Nếu vừa thay thuật toán, vừa thay cấu trúc dữ liệu, vừa thay compiler, kết quả không cho biết thay đổi nào tạo ra khác biệt.

### 2.1. Mẫu chuyển đổi

Có thể chuyển câu hỏi theo chuỗi:

\[
\text{Câu hỏi}
\rightarrow
\text{Đại lượng}
\rightarrow
\text{Mô hình}
\rightarrow
\text{Dự đoán}
\rightarrow
\text{Tiêu chí kiểm tra}
\]

Ví dụ:

| Thành phần | Nội dung |
|---|---|
| Câu hỏi | Thuật toán A có mở rộng tốt hơn B khi \(n\) tăng không? |
| Đại lượng | Thời gian tường trung vị \(T(n)\) |
| Mô hình | A có chi phí gần \(n\log n\), B gần \(n^2\) |
| Dự đoán | Tỷ số thời gian B/A tăng khi \(n\) tăng đủ lớn |
| Tiêu chí | Đo trên các kích thước đã định trước và kiểm tra xu hướng của tỷ số cùng khoảng tin cậy |

Mẫu này giúp người thực hiện biết trước cần thu thập dữ liệu nào và tránh chọn cách diễn giải sau khi đã thấy kết quả.

## 3. Xác định đại lượng cần đo

Không có một đại lượng duy nhất đại diện cho “hiệu năng”. Chọn sai đại lượng có thể khiến thí nghiệm trả lời một câu hỏi khác với câu hỏi ban đầu.

### 3.1. Thời gian

Các đại lượng thường dùng:

- **Wall-clock time:** thời gian thực trôi qua từ lúc bắt đầu đến khi hoàn tất.
- **CPU time:** tổng thời gian CPU đã dùng; trong chương trình đa luồng có thể lớn hơn wall-clock time.
- **Latency:** thời gian hoàn thành một yêu cầu riêng lẻ.
- **Throughput:** số yêu cầu hoặc phần tử xử lý được trong một đơn vị thời gian.
- **Phân vị độ trễ:** p50, p90, p95 hoặc p99 để mô tả đuôi phân bố.

Nếu người dùng chờ một truy vấn, latency thường phù hợp hơn throughput. Nếu hệ thống xử lý một luồng công việc liên tục, throughput có thể quan trọng hơn.

### 3.2. Bộ nhớ

Có thể đo:

- Bộ nhớ đỉnh (peak memory).
- Số byte cấp phát tổng cộng.
- Số lần cấp phát.
- Kích thước heap sau khi hoàn tất.
- Bộ nhớ phụ của thuật toán so với kích thước đầu vào.

Không nên đồng nhất bộ nhớ đỉnh với tổng byte đã cấp phát. Một chương trình có thể cấp phát và giải phóng nhiều vùng nhỏ, khiến tổng lượng cấp phát lớn nhưng bộ nhớ đỉnh thấp.

### 3.3. I/O và tính cục bộ

Đại lượng phù hợp có thể là:

- Số khối đọc/ghi.
- Tổng byte đọc/ghi.
- Số cache miss hoặc page fault.
- Số yêu cầu I/O ngẫu nhiên.
- Thời gian chờ thiết bị.

Để kiểm tra giả thuyết về locality, chỉ đo wall-clock time có thể chưa đủ. Cần thêm bộ đếm I/O hoặc phần cứng nếu công cụ hỗ trợ.

### 3.4. Song song

Đối với thuật toán song song, có thể đo:

- Thời gian với \(P\) bộ xử lý hoặc luồng.
- Speedup \(S_P=T_1/T_P\).
- Efficiency \(E_P=S_P/P\).
- Throughput theo số luồng.
- Thời gian chờ đồng bộ và giao tiếp.
- Mức mất cân bằng tải giữa các luồng.

Một giả thuyết “tăng số luồng sẽ tăng tốc” cần nói rõ tốc độ tăng mong đợi, miền số luồng và kích thước đầu vào.

## 4. Xác định biến độc lập, phụ thuộc và kiểm soát

Một thí nghiệm có thể được mô tả bằng các loại biến sau:

- **Biến độc lập:** yếu tố người thực hiện chủ động thay đổi, ví dụ kích thước \(n\), số luồng \(P\), kích thước khối \(B\), thuật toán hoặc cấu hình.
- **Biến phụ thuộc:** kết quả được đo, ví dụ thời gian, bộ nhớ đỉnh, số I/O hoặc throughput.
- **Biến kiểm soát:** yếu tố cần giữ ổn định, ví dụ phiên bản compiler, phần cứng, hệ điều hành, cấu hình runtime và cách tạo đầu vào.
- **Biến gây nhiễu:** yếu tố không được kiểm soát nhưng có thể ảnh hưởng kết quả, ví dụ tác vụ nền, nhiệt độ CPU, tần số thay đổi hoặc cache nóng/lạnh.

Ví dụ kiểm tra ảnh hưởng của kích thước đầu vào:

| Vai trò | Biến |
|---|---|
| Độc lập | \(n\in\{10^3,2\cdot10^3,4\cdot10^3,\ldots\}\) |
| Phụ thuộc | Wall-clock time của một lần chạy |
| Kiểm soát | Cùng CPU, compiler, flags, seed và phân bố đầu vào |
| Gây nhiễu cần theo dõi | Nhiệt độ, tiến trình nền, tần số CPU, trạng thái cache |

Nếu thay đổi nhiều biến độc lập cùng lúc, cần thiết kế thí nghiệm nhân tố (factorial design) hoặc một kế hoạch khác để tách ảnh hưởng của chúng.

## 5. Đơn vị thí nghiệm và đối tượng lấy mẫu

Đơn vị thí nghiệm là đối tượng mà một lần quan sát độc lập được gắn vào. Trong benchmark thuật toán, đơn vị có thể là:

- Một lần chạy với một đầu vào được tạo độc lập.
- Một bộ dữ liệu hoàn chỉnh.
- Một truy vấn được lấy từ một tập truy vấn.
- Một tiến trình mới được khởi chạy.

Không nên xem mọi vòng lặp con trong cùng một lần chạy là các mẫu độc lập nếu chúng cùng chịu trạng thái cache, nhiệt độ hoặc tải hệ thống. Đo một triệu phép toán trong một tiến trình không đồng nghĩa có một triệu mẫu độc lập.

Khi so sánh hai thuật toán, có thể dùng thiết kế ghép cặp: chạy cả A và B trên cùng đầu vào hoặc cùng seed, trong điều kiện tương đương. Sau đó phân tích chênh lệch hoặc tỷ số theo từng cặp. Cách này giảm ảnh hưởng do độ khó khác nhau giữa các đầu vào.

## 6. Viết giả thuyết không và giả thuyết đối

Trong kiểm định thống kê, thường xác định:

- \(H_0\): giả thuyết không, mô tả trạng thái chuẩn hoặc không có hiệu ứng theo định nghĩa đã chọn.
- \(H_1\): giả thuyết đối, mô tả hiệu ứng mà thí nghiệm muốn tìm bằng chứng.

Ví dụ so sánh thời gian của hai thuật toán trên phân bố đầu vào đã xác định:

\[
H_0:\operatorname{median}(T_A-T_B)=0
\]

\[
H_1:\operatorname{median}(T_A-T_B)<0
\]

Giả thuyết đối có hướng vì câu hỏi là A nhanh hơn B. Nếu câu hỏi chỉ là “có khác nhau không?”, có thể dùng:

\[
H_1:\operatorname{median}(T_A-T_B)\ne0
\]

Phải chọn giả thuyết một phía hay hai phía trước khi xem kết quả. Không nên đổi hướng kiểm định sau khi đã quan sát dữ liệu.

### 6.1. Giả thuyết thống kê không thay thế giả thuyết thuật toán

Phát biểu “A có thời gian \(O(n\log n)\)” là giả thuyết về mô hình tăng trưởng. Phát biểu “thời gian trung vị của A thấp hơn B ở \(n=10^6\)” là giả thuyết thực nghiệm về một đại lượng trong một điều kiện cụ thể.

Hai phát biểu liên quan nhưng không tương đương. Một thí nghiệm hữu hạn không chứng minh được cận tiệm cận cho mọi \(n\), và một cận tiệm cận cũng không bảo đảm thuật toán có hằng số nhỏ ở mọi kích thước hữu hạn.

## 7. Giả thuyết phải có dự đoán định lượng

Một giả thuyết hữu ích nêu được điều gì sẽ xảy ra khi biến độc lập thay đổi.

Ví dụ:

> Khi tăng \(n\) gấp đôi trong miền \(n\geq n_0\), thời gian của A tăng xấp xỉ theo hệ số 2, còn thời gian của B tăng gần hệ số 4.

Phát biểu này có thể được kiểm tra bằng các tỷ số:

\[
R_A(n)=\frac{T_A(2n)}{T_A(n)},\qquad
R_B(n)=\frac{T_B(2n)}{T_B(n)}
\]

Nếu A có dạng \(T_A(n)\approx c n\log n\), thì:

\[
R_A(n)\approx
\frac{2n\log(2n)}{n\log n}
=2\left(1+\frac{\log2}{\log n}\right)
\]

Tỷ số tiến gần 2 khi \(n\) tăng.

Nếu B có dạng \(T_B(n)\approx d n^2\), thì:

\[
R_B(n)\approx\frac{d(2n)^2}{dn^2}=4
\]

Ở kích thước hữu hạn, A chưa nhất thiết có tỷ số đúng bằng 2 vì thừa số logarit và các thành phần chi phí thấp hơn vẫn còn ảnh hưởng.

## 8. Chọn mô hình tăng trưởng cần kiểm tra

Một số mô hình thường gặp:

| Mô hình | Dạng dự đoán |
|---|---|
| Hằng số | \(T(n)=c\) |
| Logarit | \(T(n)=c\log n+d\) |
| Tuyến tính | \(T(n)=cn+d\) |
| Tuyến tính nhân logarit | \(T(n)=cn\log n+d\) |
| Đa thức bậc \(p\) | \(T(n)=cn^p+d\) |
| Mũ | \(T(n)=c\alpha^n+d\), \(\alpha>1\) |

Đây là các mô hình gần đúng trên miền đo, không phải công thức chính xác cho mọi lần chạy. \(c,d\) là tham số cần ước lượng; có thể cần thêm số hạng khi dữ liệu cho thấy mô hình đơn giản chưa phù hợp.

### 8.1. Không chọn mô hình chỉ vì đường cong trông đẹp

Nhiều mô hình có thể khớp tốt một miền \(n\) hẹp. Ví dụ, trên một khoảng kích thước nhỏ, \(n\log n\) và \(n^{1.2}\) có thể có đường cong gần nhau.

Nên:

- Chọn các mô hình dựa trên phân tích thuật toán trước khi xem kết quả.
- Đo trên miền kích thước đủ rộng nếu tài nguyên cho phép.
- So sánh sai số dự đoán và phần dư, không chỉ \(R^2\).
- Kiểm tra mô hình trên kích thước chưa dùng để khớp.
- Báo cáo rằng kết luận chỉ áp dụng trong miền đã đo.

## 9. Chuẩn hóa thời gian theo mô hình

Nếu mô hình dự đoán \(T(n)\) tỷ lệ với \(g(n)\), có thể xem:

\[
Q(n)=\frac{T(n)}{g(n)}
\]

Nếu \(Q(n)\) ổn định quanh một mức khi \(n\) tăng, dữ liệu phù hợp với mô hình trong miền quan sát.

Ví dụ:

- Với giả thuyết tuyến tính, xem \(T(n)/n\).
- Với giả thuyết \(n\log n\), xem \(T(n)/(n\log n)\).
- Với giả thuyết bậc hai, xem \(T(n)/n^2\).

Nếu tỷ số chuẩn hóa tăng hoặc giảm có hệ thống, có thể mô hình còn thiếu thành phần, miền \(n\) chưa đủ lớn, hoặc giả định đầu vào không phù hợp.

Chuẩn hóa không tự chứng minh một bậc tiệm cận. Hằng số, cache, bộ cấp phát và các hiệu ứng chuyển pha có thể khiến tỷ số biến động trên miền hữu hạn.

## 10. Thiết kế đầu vào có ý nghĩa

Kích thước \(n\) không mô tả đầy đủ độ khó của mọi đầu vào. Hai đầu vào cùng \(n\) có thể tạo ra số nhánh, số phép so sánh, mức trùng lặp hoặc locality rất khác nhau.

Ví dụ với thuật toán sắp xếp, nên phân biệt:

- Dữ liệu ngẫu nhiên.
- Dữ liệu đã tăng dần.
- Dữ liệu giảm dần.
- Nhiều phần tử trùng nhau.
- Dữ liệu gần được sắp xếp.

Với thuật toán đồ thị, ngoài số đỉnh \(V\), số cạnh \(E\), cần xét:

- Đồ thị thưa và đồ thị dày.
- Phân bố bậc đỉnh.
- Thành phần liên thông.
- Đường kính hoặc cấu trúc cộng đồng.

Với thuật toán hash, cần thay đổi hệ số tải và phân bố khóa. Với thuật toán trực tuyến, cần tạo các chuỗi yêu cầu đại diện và chuỗi bất lợi theo mô hình đã nêu.

Một giả thuyết phải nói rõ miền đầu vào mà nó áp dụng. Nếu chỉ thử dữ liệu ngẫu nhiên, không thể kết luận tương tự cho đầu vào có cấu trúc đặc biệt.

## 11. Chọn kích thước đầu vào

Một dãy kích thước có thể được chọn theo cấp số nhân:

\[
n_i=n_0r^i,\qquad r>1
\]

Ví dụ \(r=2\) giúp quan sát tỷ số khi tăng gấp đôi đầu vào. Nếu thời gian chạy tăng rất nhanh, có thể dùng tỷ lệ nhỏ hơn để tránh các điểm quá đắt.

Nên chọn:

- Kích thước nhỏ để quan sát overhead cố định.
- Kích thước trung bình để thấy vùng chuyển tiếp.
- Kích thước lớn để quan sát xu hướng tăng trưởng.
- Một số kích thước bổ sung quanh điểm thuật toán A và B đổi thứ tự hiệu năng.

Không nên chỉ chọn các kích thước mà một thuật toán đã chạy tốt. Nếu một thuật toán không thể hoàn tất ở kích thước lớn, ghi nhận timeout hoặc giới hạn tài nguyên theo quy tắc đã định, không tự bỏ mẫu mà không giải thích.

## 12. Biến kiểm soát và điều kiện chạy

Các yếu tố sau có thể làm thay đổi kết quả:

- CPU, số lõi, cache và bộ nhớ.
- Hệ điều hành, kernel và phiên bản runtime.
- Compiler, phiên bản compiler và cờ tối ưu.
- Thư viện số học, cấu trúc dữ liệu và allocator.
- Tần số CPU, trạng thái turbo và giới hạn nhiệt.
- Tác vụ nền và tải hệ thống.
- Trạng thái cache nóng hoặc lạnh.
- Vị trí dữ liệu, filesystem và thiết bị lưu trữ.
- Số luồng, affinity và chính sách NUMA.

Một báo cáo benchmark nên lưu lại cấu hình đủ để người khác hiểu điều kiện của kết quả. Nếu thay compiler hoặc phần cứng giữa hai thuật toán, không thể quy toàn bộ khác biệt cho thuật toán.

## 13. Warm-up, cache và thứ tự chạy

Một số môi trường có thời gian khởi động:

- JIT compilation hoặc tối ưu động.
- Nạp thư viện và khởi tạo bộ nhớ.
- Làm nóng cache và bảng trang.
- Tạo pool luồng hoặc kết nối.

Nếu mục tiêu là đo trạng thái ổn định, cần warm-up theo quy tắc xác định trước rồi mới lấy mẫu. Nếu mục tiêu là đo thời gian khởi động lạnh, phải giữ phần khởi động trong phép đo.

Thứ tự chạy A rồi B cố định có thể gây thiên lệch nếu máy nóng dần hoặc tải nền thay đổi. Có thể ngẫu nhiên hóa thứ tự hoặc luân phiên theo các khối ghép cặp:

~~~text
round 1: B, A
round 2: A, B
round 3: B, A
...
~~~

Với thiết kế ghép cặp, A và B nên dùng cùng dữ liệu đầu vào hoặc các dữ liệu được ghép theo đặc tính độ khó.

## 14. Số lần lặp và chất lượng mẫu

Một lần đo đơn lẻ không cho biết độ biến động. Cần lặp lại để ước lượng phân bố kết quả.

Số lần lặp phụ thuộc:

- Độ nhiễu của hệ thống.
- Mức chênh lệch muốn phát hiện.
- Chi phí của một lần chạy.
- Độ biến động giữa các đầu vào.
- Phương pháp phân tích thống kê.

Không có một số lần lặp cố định phù hợp mọi thí nghiệm. Có thể chạy thử một nghiên cứu thăm dò để ước lượng độ biến động, sau đó chọn số mẫu cho thí nghiệm chính. Quy tắc dừng cần được xác định trước; không nên lặp thêm tùy ý cho đến khi đạt kết quả mong muốn.

Nếu thời gian chạy quá ngắn so với độ phân giải của bộ định thời, hãy đo nhiều lần thực thi trong một batch hoặc tăng kích thước công việc, nhưng phải bảo đảm cách batch không làm thay đổi trạng thái cần đo.

## 15. Ngẫu nhiên hóa và ghép cặp

Ngẫu nhiên hóa thứ tự chạy giúp phân tán ảnh hưởng của biến động theo thời gian. Ghép cặp giúp giảm nhiễu do khác biệt đầu vào.

Ví dụ, với mỗi seed \(s_i\):

1. Sinh một đầu vào \(x_i\).
2. Chạy A trên \(x_i\), ghi \(T_{A,i}\).
3. Chạy B trên cùng \(x_i\), ghi \(T_{B,i}\).
4. Ngẫu nhiên hóa thứ tự A/B giữa các seed.
5. Tính chênh lệch hoặc tỷ số theo từng cặp.

Chênh lệch:

\[
D_i=T_{A,i}-T_{B,i}
\]

Tỷ số:

\[
R_i=\frac{T_{A,i}}{T_{B,i}}
\]

Nếu thời gian có phân bố lệch phải, phân tích log tỷ số có thể phù hợp hơn:

\[
Z_i=\log T_{A,i}-\log T_{B,i}
=\log R_i
\]

Việc ghép cặp chỉ hợp lệ khi các cặp thực sự tương đương theo thiết kế; không được ghép hai đầu vào khác hẳn nhau chỉ để tạo bảng đẹp.

## 16. Phân tích dữ liệu đo

Sau khi thu thập dữ liệu, cần tóm tắt cả vị trí trung tâm và độ phân tán.

Các thống kê thường dùng:

- Trung bình (mean).
- Trung vị (median).
- Độ lệch chuẩn.
- Khoảng tứ phân vị (IQR).
- Phân vị p90, p95 hoặc p99.
- Khoảng tin cậy cho chênh lệch, tỷ số hoặc tham số mô hình.

Trung bình nhạy với giá trị cực đoan. Trung vị bền hơn khi có một số lần chạy bị gián đoạn. Với hệ thống phục vụ người dùng, phân vị đuôi có thể quan trọng hơn trung bình.

Không nên xóa một mẫu chậm chỉ vì nó “trông bất thường”. Chỉ loại mẫu nếu có quy tắc loại trừ được định nghĩa trước và có bằng chứng về lỗi đo, chẳng hạn tiến trình khác chiếm CPU hoặc lần chạy bị lỗi.

## 17. Khoảng tin cậy và mức bất định

Một ước lượng điểm không thể hiện độ chắc chắn. Khoảng tin cậy cho biết mức độ tương thích của dữ liệu với một miền giá trị tham số theo phương pháp thống kê đã chọn.

Ví dụ, nếu tỷ số trung vị thời gian:

\[
R=\frac{T_A}{T_B}
\]

có khoảng tin cậy 95% là \([0,82;0,91]\), dữ liệu hỗ trợ rằng A dùng ít thời gian hơn B trong điều kiện đã đo, vì toàn bộ khoảng nằm dưới 1.

Nếu khoảng là \([0,92;1,08]\), dữ liệu chưa phân biệt rõ A nhanh hơn hay chậm hơn. Điều đó không chứng minh hai thuật toán tương đương; có thể thí nghiệm chưa đủ chính xác để phát hiện khác biệt.

Khoảng tin cậy phải được tính theo thiết kế dữ liệu. Với mẫu ghép cặp, nên tính khoảng cho chênh lệch hoặc log tỷ số theo cặp, thay vì giả định hai nhóm hoàn toàn độc lập.

## 18. Ý nghĩa thống kê và ý nghĩa thực tế

Một khác biệt có thể có ý nghĩa thống kê nhưng quá nhỏ để quan trọng trong thực tế. Ngược lại, một khác biệt lớn về mặt thực tế có thể chưa đạt ý nghĩa thống kê vì số mẫu ít hoặc dữ liệu biến động mạnh.

Trước thí nghiệm, nên xác định ngưỡng hiệu ứng tối thiểu đáng quan tâm:

\[
\delta_{\min}
\]

Ví dụ, nhóm phát triển chỉ xem mức giảm thời gian từ 5% trở lên là có ý nghĩa vận hành. Khi đó, câu hỏi không chỉ là khác biệt có khác 0 hay không, mà còn là hiệu ứng có đủ lớn để vượt ngưỡng 5% không.

Nên báo cáo:

- Ước lượng hiệu ứng.
- Khoảng tin cậy.
- Ngưỡng thực tế đã chọn trước.
- Kích thước mẫu và cách lấy mẫu.
- Các điều kiện thí nghiệm.

Không nên dùng riêng một giá trị p để quyết định thuật toán nào tốt hơn.

## 19. Kiểm tra mô hình tăng trưởng

Giả sử đo được các cặp \((n,T(n))\). Có thể kiểm tra mô hình bằng nhiều cách:

### 19.1. Tỷ số khi tăng gấp đôi

\[
R(n)=\frac{T(2n)}{T(n)}
\]

Một số xu hướng lý tưởng:

| Mô hình | Tỷ số gần đúng khi n lớn |
|---|---:|
| \(T(n)=\Theta(1)\) | 1 |
| \(T(n)=\Theta(\log n)\) | Tiến gần 1 |
| \(T(n)=\Theta(n)\) | 2 |
| \(T(n)=\Theta(n\log n)\) | Tiến gần 2 từ phía trên |
| \(T(n)=\Theta(n^2)\) | 4 |
| \(T(n)=\Theta(n^p)\) | \(2^p\) |

Tỷ số hữu ích để phát hiện xu hướng, nhưng các giá trị hữu hạn có thể bị ảnh hưởng bởi overhead cố định và cache.

### 19.2. Độ dốc log-log

Nếu:

\[
T(n)\approx cn^p
\]

thì:

\[
\log T(n)\approx\log c+p\log n
\]

Độ dốc của đường hồi quy trên hệ trục log-log ước lượng số mũ \(p\). Với mô hình có logarit hoặc nhiều số hạng, độ dốc có thể thay đổi theo \(n\); không nên diễn giải một đường thẳng khớp trên miền nhỏ như bằng chứng chắc chắn cho bậc đa thức.

### 19.3. Phần dư và dự đoán ngoài mẫu

Sau khi khớp mô hình, tính phần dư:

\[
e_i=T_i-\widehat T(n_i)
\]

Phần dư có cấu trúc theo \(n\) cho thấy mô hình có thể bỏ sót một thành phần. Nên giữ một số kích thước làm tập kiểm tra, không dùng để ước lượng tham số ban đầu, rồi xem mô hình dự đoán tốt đến đâu.

## 20. Ví dụ hoàn chỉnh: kiểm tra dự đoán A tăng như n log n

Giả sử phân tích mã nguồn dự đoán:

- A chia dữ liệu thành hai nửa, giải đệ quy rồi trộn tuyến tính, nên \(T_A(n)=\Theta(n\log n)\).
- B dùng hai vòng lặp lồng nhau, nên \(T_B(n)=\Theta(n^2)\).

### 20.1. Câu hỏi

Khi kích thước đầu vào tăng từ \(n\) lên \(2n\), thời gian của A có tăng gần hệ số 2 và của B gần hệ số 4 trong miền kích thước đủ lớn không?

### 20.2. Giả thuyết

Giả thuyết về xu hướng:

\[
H_A: \frac{T_A(2n)}{T_A(n)}
\text{ tiến gần }2
\]

\[
H_B: \frac{T_B(2n)}{T_B(n)}
\text{ tiến gần }4
\]

Giả thuyết so sánh:

\[
H_0:\text{ tỷ số }T_B(n)/T_A(n)
\text{ không tăng theo }n
\]

\[
H_1:\text{ tỷ số }T_B(n)/T_A(n)
\text{ tăng theo }n
\]

Đây là phát biểu xu hướng trên miền đo; cần định nghĩa trước cách ước lượng tỷ số và khoảng tin cậy.

### 20.3. Thiết kế

- Chọn các kích thước tăng gấp đôi từ \(2^{10}\) đến mức cả hai thuật toán còn chạy được.
- Tạo nhiều đầu vào độc lập theo cùng một phân bố.
- Dùng cùng đầu vào cho A và B trong mỗi cặp.
- Cố định compiler, cờ tối ưu, máy và kiểu dữ liệu.
- Warm-up theo một quy tắc thống nhất.
- Ngẫu nhiên hóa thứ tự chạy A/B.
- Lặp đủ số lần đã xác định từ độ biến động thăm dò.
- Ghi wall-clock time, CPU time và bộ nhớ đỉnh.

### 20.4. Phân tích

Với mỗi kích thước, tính trung vị và khoảng tin cậy của:

\[
R_A(n)=T_A(2n)/T_A(n)
\]

\[
R_B(n)=T_B(2n)/T_B(n)
\]

Đồng thời tính:

\[
Q(n)=T_B(n)/T_A(n)
\]

Nếu \(R_A(n)\) tiến gần 2, \(R_B(n)\) gần 4 và \(Q(n)\) tăng có hệ thống, kết quả phù hợp với dự đoán trong miền đã đo. Nếu không, cần xem xét overhead, dữ liệu đầu vào, bộ nhớ, compiler hoặc giả định phân tích ban đầu.

### 20.5. Kết luận được phép

Một kết luận hợp lý:

> Trên cấu hình và phân bố đầu vào đã mô tả, các tỷ số tăng gấp đôi và tỷ số \(T_B/T_A\) phù hợp với dự đoán \(n\log n\) cho A và \(n^2\) cho B trong miền kích thước đã đo.

Không nên kết luận:

> Thí nghiệm chứng minh A luôn là \(O(n\log n)\) và B luôn là \(O(n^2)\) với mọi đầu vào.

Độ phức tạp tiệm cận cần được chứng minh từ thuật toán và giả định; benchmark chỉ cung cấp bằng chứng thực nghiệm cho các cài đặt và miền đầu vào cụ thể.

## 21. Kiểm tra giả thuyết về bộ nhớ

Giả sử phân tích không gian dự đoán bộ nhớ phụ của thuật toán A là \(O(n)\). Có thể chuyển thành giả thuyết:

> Khi tăng \(n\) gấp đôi, bộ nhớ phụ đỉnh tăng xấp xỉ gấp đôi sau khi loại phần bộ nhớ cố định của runtime.

Đại lượng đo cần được định nghĩa:

- Tổng bộ nhớ tiến trình hay bộ nhớ phụ riêng của thuật toán?
- Có tính bộ đệm đầu vào và đầu ra không?
- Có tính bộ nhớ tạm của thư viện không?
- Đo bộ nhớ đỉnh hay số byte được cấp phát tích lũy?

Nếu chỉ đo resident set size của tiến trình, bộ nhớ runtime và thư viện có thể che khuất phần tăng do thuật toán. Có thể chạy với nhiều \(n\), đo peak memory và dùng mô hình:

\[
M(n)=M_0+cn
\]

Trong đó \(M_0\) là phần cố định. Nếu \(M(n)-M_0\) tăng gần tuyến tính trong miền đo, kết quả phù hợp với dự đoán tuyến tính ở miền đó.

## 22. Kiểm tra giả thuyết về I/O

Giả sử thuật toán X quét tuần tự tệp có \(N\) phần tử và khối chứa \(B\) phần tử. Mô hình dự đoán:

\[
IO_X(N)\approx\left\lceil\frac NB\right\rceil
\]

Một thuật toán Y đọc từng phần tử theo địa chỉ ngẫu nhiên có thể cần gần một lần đọc khối cho mỗi yêu cầu nếu các yêu cầu chạm khối khác nhau và không được cache.

Giả thuyết thực nghiệm:

> Khi giữ \(N\) và số phần tử được xử lý tương đương, X có số khối đọc thấp hơn Y trên tập dữ liệu lớn hơn cache.

Để kiểm tra, cần:

- Dùng cùng tập bản ghi và cùng kết quả logic.
- Định nghĩa cache nóng hay lạnh.
- Đo số block I/O hoặc page fault nếu công cụ hỗ trợ.
- Ghi kích thước block và dung lượng cache liên quan.
- Tách số byte đọc khỏi số lần yêu cầu.

Nếu chỉ đo thời gian, kết quả có thể phản ánh cả độ trễ thiết bị và tải hệ thống chứ không chỉ số I/O.

## 23. Kiểm tra giả thuyết về song song

Giả sử work \(W\), span \(S\), và mô hình lý tưởng dự đoán:

\[
T_P\approx W/P+S
\]

Có thể đặt câu hỏi:

> Khi tăng \(P\), thời gian có giảm theo mô hình work-span cho đến khi span và overhead chi phối không?

Thiết kế nên đo:

- \(P=1,2,4,8,\ldots\) trong giới hạn phần cứng.
- Wall-clock time và CPU time.
- Speedup \(T_1/T_P\).
- Efficiency \(T_1/(P T_P)\).
- Thời gian chờ barrier/lock và giao tiếp.
- Số tác vụ sẵn sàng theo thời gian.

Nếu speedup dừng tăng, không nên lập tức kết luận thuật toán có span lớn. Nguyên nhân có thể là overhead lập lịch, tranh chấp bộ nhớ, false sharing, băng thông RAM hoặc mất cân bằng tải. Cần đo thêm để phân biệt.

## 24. Tiêu chí bác bỏ và quy tắc quyết định

Trước khi chạy, ghi rõ kết quả nào được xem là không phù hợp với giả thuyết.

Ví dụ:

- Giả thuyết: thời gian A tăng gần tuyến tính khi \(n\) tăng gấp đôi.
- Đại lượng: tỷ số \(T_A(2n)/T_A(n)\).
- Miền đo: \(n\geq n_0\).
- Vùng phù hợp thực tế: tỷ số nằm trong \([1,8;2,3]\) với độ bất định được báo cáo.
- Tiêu chí xem xét lại: tỷ số tăng có hệ thống vượt vùng dự đoán ở nhiều kích thước liên tiếp.

Khoảng chấp nhận như trên là ngưỡng thực nghiệm do người nghiên cứu chọn, không phải hằng số toán học của ký hiệu \(O(n)\). Nó cần được biện minh theo nhiễu đo và mục tiêu ứng dụng.

Nếu dữ liệu không đủ chính xác để phân biệt hai mô hình, kết luận đúng là “chưa đủ bằng chứng”, không phải tự động chấp nhận \(H_0\).

## 25. Tính tái lập và báo cáo

Một báo cáo thí nghiệm nên lưu:

- Câu hỏi và giả thuyết đã xác định trước.
- Phiên bản mã nguồn hoặc commit.
- Compiler, cờ tối ưu và thư viện.
- Phần cứng, hệ điều hành và runtime.
- Cách tạo đầu vào, seed và phân bố.
- Kích thước đầu vào và số lần lặp.
- Quy tắc warm-up, ngẫu nhiên hóa và loại mẫu.
- Định nghĩa chính xác các đại lượng đo.
- Dữ liệu thô và mã phân tích nếu có.
- Ước lượng hiệu ứng, khoảng tin cậy và giới hạn.

Seed giúp tái tạo một đầu vào ngẫu nhiên, nhưng không bảo đảm thời gian chạy giống hệt vì môi trường hệ thống có thể thay đổi. Cần lưu cả seed lẫn điều kiện thực thi.

## 26. Quy trình hoàn chỉnh từ câu hỏi đến kết luận

1. Viết câu hỏi hẹp, chỉ tập trung vào một quan hệ cần kiểm tra.
2. Nêu mô hình lý thuyết hoặc lý do dự đoán.
3. Chọn đại lượng chính và đại lượng phụ.
4. Xác định biến độc lập, phụ thuộc, kiểm soát và gây nhiễu.
5. Viết \(H_0\), \(H_1\) hoặc giả thuyết xu hướng phù hợp.
6. Đưa ra dự đoán định lượng và miền áp dụng.
7. Chọn dữ liệu đại diện và dữ liệu biên.
8. Chọn kích thước, số lần lặp và đơn vị thí nghiệm.
9. Xác định warm-up, ghép cặp, ngẫu nhiên hóa và quy tắc loại mẫu.
10. Thu thập dữ liệu thô cùng thông tin môi trường.
11. Tính thống kê mô tả, khoảng tin cậy và kích thước hiệu ứng.
12. So sánh kết quả với tiêu chí đã định trước.
13. Phân tích nguyên nhân nếu kết quả lệch dự đoán.
14. Viết kết luận giới hạn trong cài đặt, dữ liệu và miền đo.

## 27. Những lỗi thường gặp

- **Đặt câu hỏi quá rộng.** “A tốt hơn B” không nói rõ tốt hơn theo đại lượng nào.
- **Không xác định miền đầu vào.** Kết luận từ dữ liệu ngẫu nhiên không tự áp dụng cho dữ liệu có cấu trúc.
- **Đổi giả thuyết sau khi xem kết quả.** Điều này làm tăng nguy cơ chọn lọc kết luận phù hợp dữ liệu.
- **Nhầm giả thuyết thống kê với cận tiệm cận.** Kiểm định trên mẫu hữu hạn không chứng minh \(O\), \(\Theta\) hay \(\Omega\).
- **Chỉ đo một lần.** Không thể ước lượng độ biến động từ một quan sát.
- **Xem các vòng lặp trong cùng lần chạy là mẫu độc lập.** Chúng thường chia sẻ trạng thái hệ thống.
- **Thay đổi nhiều yếu tố cùng lúc mà không có thiết kế nhân tố.** Không thể tách nguyên nhân của khác biệt.
- **Chỉ báo cáo trung bình.** Phân bố lệch và đuôi độ trễ có thể bị che khuất.
- **Xóa mẫu chậm không theo quy tắc.** Việc này tạo thiên lệch có lợi cho kết luận mong muốn.
- **Chỉ báo cáo giá trị p.** Cần thêm hiệu ứng, khoảng tin cậy và ý nghĩa thực tế.
- **Khớp mô hình trên miền quá hẹp.** Nhiều hàm tăng trưởng khác nhau có thể trông giống nhau ở miền nhỏ.
- **Không lưu seed và cấu hình.** Người khác không thể tái tạo điều kiện thí nghiệm.
- **Diễn giải tương quan như quan hệ nhân quả.** Một biến gây nhiễu có thể tạo ra khác biệt quan sát được.
- **Kết luận quá phạm vi dữ liệu.** Benchmark không đại diện mọi đầu vào, máy tính và phiên bản cài đặt.

## 28. Bài tập tự luyện

**Bài 1.** Câu hỏi “thuật toán A có nhanh hơn B không?” còn thiếu những thông tin nào để trở thành câu hỏi thực nghiệm có thể kiểm tra?

**Gợi ý đáp án:** Cần xác định đại lượng thời gian (wall-clock, CPU hoặc latency), kích thước và phân bố đầu vào, cấu hình phần cứng/phần mềm, cách lấy mẫu, số lần lặp và mức chênh lệch được xem là có ý nghĩa. Cần nêu rõ A và B là phiên bản cài đặt nào.

**Bài 2.** Một thuật toán được dự đoán có \(T(n)=\Theta(n^2)\). Nếu tăng \(n\) gấp đôi, tỷ số thời gian lý tưởng dự kiến gần bao nhiêu? Nêu ít nhất hai lý do tỷ số đo được có thể khác.

**Gợi ý đáp án:**

\[
\frac{T(2n)}{T(n)}\approx\frac{(2n)^2}{n^2}=4
\]

Tỷ số thực tế có thể khác do overhead cố định, cache, cấp phát bộ nhớ, compiler, nhiệt độ CPU hoặc miền \(n\) chưa đủ lớn.

**Bài 3.** Khi so sánh A và B, vì sao nên chạy cả hai trên cùng các đầu vào theo thiết kế ghép cặp?

**Gợi ý đáp án:** Độ khó đầu vào có thể ảnh hưởng thời gian. Ghép cặp trên cùng đầu vào giúp loại bớt biến động do dữ liệu, tập trung vào chênh lệch giữa hai thuật toán. Cần ngẫu nhiên hóa thứ tự chạy để giảm thiên lệch theo thời gian.

**Bài 4.** Khoảng tin cậy 95% của tỷ số thời gian \(T_A/T_B\) là \([0,94;1,06]\). Có thể kết luận A nhanh hơn B không?

**Gợi ý đáp án:** Chưa. Khoảng chứa 1 nên dữ liệu chưa phân biệt rõ A nhanh hơn hay chậm hơn. Điều này không chứng minh hai thuật toán tương đương; cần xem độ biến động, số mẫu và ngưỡng hiệu ứng thực tế cần phát hiện.

## Kết luận

Muốn kiểm tra một dự đoán về thuật toán, hãy chuyển câu hỏi thành giả thuyết định lượng với đại lượng đo, biến độc lập, miền đầu vào và tiêu chí quyết định rõ ràng. Thiết kế benchmark cần kiểm soát điều kiện chạy, dùng đầu vào phù hợp, lặp đủ số lần, ghép cặp hoặc ngẫu nhiên hóa khi cần và báo cáo độ bất định. Tỷ số tăng trưởng, chuẩn hóa theo mô hình và hồi quy có thể cho biết dữ liệu phù hợp với dự đoán nào trong miền đã đo. Kết luận thực nghiệm phải giới hạn ở cài đặt và điều kiện thí nghiệm; nó bổ sung bằng chứng cho phân tích lý thuyết chứ không thay thế chứng minh độ phức tạp tiệm cận.
