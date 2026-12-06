# Khi thuật toán đạt cận dưới và ý nghĩa của tối ưu tiệm cận

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Cận dưới**. Một cận dưới cho biết mọi thuật toán đúng trong một mô hình tính toán phải trả ít nhất một lượng chi phí nhất định. Một thuật toán đạt cận dưới khi có cận trên khớp với giới hạn đó, theo cùng đại lượng chi phí, cùng mô hình và cùng kiểu phân tích.

Nếu mọi thuật toán đều cần ít nhất \(\Omega(f(n))\) chi phí, đồng thời thuật toán A giải bài toán với \(O(f(n))\) chi phí, ta có:

\[
T_A(n)=\Theta(f(n))
\]

Khi đó A là tối ưu tiệm cận trong mô hình đang xét. Kết luận này có ý nghĩa mạnh: không thuật toán nào trong phạm vi mô hình có thể cải thiện bậc tăng trưởng tiệm cận. Tuy nhiên, nó không khẳng định A nhanh nhất trên mọi kích thước đầu vào, có hằng số nhỏ nhất, dùng ít bộ nhớ nhất hoặc phù hợp nhất với mọi hệ thống thực tế.

Bài học sẽ xây dựng điều kiện để kết luận tối ưu, minh họa bằng sắp xếp bằng so sánh, tìm cực đại và tìm kiếm, đồng thời phân biệt tối ưu tiệm cận với tối ưu tuyệt đối, tối ưu thực nghiệm và tối ưu trong một mô hình khác.

## 1. Cận dưới, cận trên và cận chặt

Giả sử n là kích thước đầu vào và \(T_A(n)\) là chi phí của thuật toán A theo một mô hình đã xác định.

### 1.1. Cận trên O

\[
T_A(n)=O(f(n))
\]

có nghĩa là tồn tại hằng số c > 0 và n₀ sao cho:

\[
T_A(n)\leq c f(n),\qquad n\geq n_0
\]

Cận trên giới hạn tốc độ tăng của chi phí. Nó cho biết thuật toán không tăng nhanh hơn một bội hằng số của f(n), khi n đủ lớn.

### 1.2. Cận dưới Ω

\[
T_A(n)=\Omega(f(n))
\]

có nghĩa là tồn tại c > 0 và n₀ sao cho:

\[
T_A(n)\geq c f(n),\qquad n\geq n_0
\]

Nếu cận này áp dụng cho một thuật toán A, nó mô tả giới hạn của A. Nếu cận này áp dụng cho mọi thuật toán đúng giải bài toán P trong mô hình M, nó là cận dưới của bài toán trong mô hình M.

### 1.3. Cận chặt Θ

\[
T_A(n)=\Theta(f(n))
\]

khi đồng thời:

\[
T_A(n)=O(f(n))
\quad\text{và}\quad
T_A(n)=\Omega(f(n))
\]

Cận Θ mô tả đúng bậc tăng trưởng tiệm cận của chi phí.

Điều quan trọng là hai phía phải nói về cùng một thứ. Không thể lấy cận dưới worst-case của bài toán rồi ghép với cận trên expected-case của thuật toán để kết luận Θ mà không có một lập luận nối hai mô hình phân tích đó.

## 2. Điều kiện để một thuật toán đạt cận dưới của bài toán

Gọi P là bài toán và M là mô hình tính toán. Giả sử ta đã chứng minh:

1. Mọi thuật toán đúng giải P trong M có chi phí worst-case ít nhất \(\Omega(f(n))\).
2. Thuật toán A giải P trong M với chi phí worst-case \(O(f(n))\).

Khi đó:

\[
\Omega(f(n))\leq T_A(n)\leq O(f(n))
\]

và:

\[
\boxed{T_A(n)=\Theta(f(n))}
\]

A đạt cận dưới của bài toán theo bậc tiệm cận.

### 2.1. Phải khớp mô hình

Cận dưới và cận trên phải dùng cùng mô hình thao tác. Ví dụ:

- Cận dưới comparison sorting đếm phép so sánh.
- Cận trên Merge Sort trong mô hình so sánh cũng đếm phép so sánh hoặc thao tác có cùng mức chi phí.
- Không được lấy cận dưới so sánh rồi so với thuật toán khai thác phép toán số nguyên mà không điều chỉnh mô hình.

### 2.2. Phải khớp kiểu phân tích

Các kiểu phân tích thường gặp:

- Worst-case: chi phí lớn nhất trên mọi đầu vào kích thước n.
- Best-case: chi phí nhỏ nhất trên đầu vào kích thước n.
- Average-case: kỳ vọng theo một phân bố đầu vào được chỉ rõ.
- Expected cost of a randomized algorithm: kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán, có thể lấy worst-case trên đầu vào.
- High-probability: một cận đúng với xác suất ít nhất \(1-\delta\).

Muốn chứng minh thuật toán tối ưu worst-case, cần ghép cận dưới worst-case của bài toán với cận trên worst-case của thuật toán. Một cận dưới average-case theo phân bố D không tự động chứng minh tối ưu worst-case.

### 2.3. Phải khớp đại lượng chi phí

Một thuật toán có thể tối ưu về số phép so sánh nhưng không tối ưu về bộ nhớ hoặc I/O. Hãy nêu rõ đang tối ưu:

- Thời gian hoặc số bước.
- Số phép so sánh.
- Số lần truy cập bộ nhớ.
- Bộ nhớ phụ.
- Số block I/O.
- Số vòng giao tiếp.
- Một tổ hợp có trọng số của nhiều loại chi phí.

Tối ưu theo một đại lượng không có nghĩa tối ưu theo mọi đại lượng.

## 3. Ví dụ: sắp xếp bằng so sánh

Bài toán sắp xếp nhận n khóa và phải xuất chúng theo thứ tự không giảm. Trong mô hình comparison-based, thuật toán chỉ được suy ra quan hệ giữa các khóa thông qua phép so sánh.

### 3.1. Cận dưới của bài toán

Với n khóa phân biệt, có n! hoán vị đầu vào cần được phân biệt. Cây quyết định của một thuật toán sắp xếp bằng so sánh là cây nhị phân: mỗi nút thực hiện một phép so sánh và có tối đa hai nhánh kết quả.

Nếu cây có chiều cao h thì có nhiều nhất \(2^h\) lá. Vì cần ít nhất n! lá:

\[
2^h\geq n!
\]

Do đó:

\[
h\geq\log_2(n!)
\]

Theo công thức Stirling:

\[
\log_2(n!)=\Omega(n\log n)
\]

Vì vậy mọi thuật toán sắp xếp bằng so sánh đều cần:

\[
\boxed{\Omega(n\log n)}
\]

phép so sánh trong worst-case.

### 3.2. Thuật toán đạt cận: Merge Sort

Merge Sort chia mảng thành hai nửa, sắp xếp đệ quy mỗi nửa rồi trộn hai dãy đã sắp xếp. Truy hồi thời gian:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Theo định lý Master:

\[
T(n)=\Theta(n\log n)
\]

Số phép so sánh cũng có cận trên O(n log n). Ghép với cận dưới Ω(n log n) của mọi comparison sort:

\[
\boxed{T^*_{\mathrm{comparison-sort}}(n)
=\Theta(n\log n)}
\]

Merge Sort đạt tối ưu tiệm cận trong mô hình sắp xếp bằng so sánh.

### 3.3. Điều gì đã được chứng minh?

Kết luận không nói Merge Sort là thuật toán duy nhất tối ưu. Heap Sort và nhiều thuật toán khác cũng có worst-case O(n log n) phép so sánh.

Kết luận cũng không nói Merge Sort luôn nhanh nhất trong thực tế. Một thuật toán khác có thể có hằng số nhỏ hơn, tận dụng cache tốt hơn, ít cấp phát hơn hoặc nhanh hơn trên các mảng nhỏ.

Điều được chứng minh là không có comparison sort nào có worst-case tăng chậm hơn bậc n log n trên đầu vào tổng quát gồm các khóa phân biệt.

### 3.4. Vì sao Counting Sort không mâu thuẫn?

Counting Sort có thể chạy O(n+k) khi khóa là số nguyên trong miền giá trị đủ nhỏ từ 0 đến k. Nó dùng chỉ số mảng để đếm tần suất, không chỉ dùng so sánh giữa các khóa.

Do đó, Counting Sort nằm ngoài mô hình comparison-based mà cận dưới Ω(n log n) áp dụng. Khi k = O(n), Counting Sort có thể chạy O(n) trong mô hình RAM phù hợp.

Cận dưới chỉ giới hạn thuật toán thuộc mô hình đã nêu; thay đổi mô hình hoặc bổ sung giả định về miền dữ liệu có thể thay đổi giới hạn.

## 4. Ví dụ: tìm phần tử lớn nhất

Cho mảng n phần tử, yêu cầu trả về một phần tử có giá trị lớn nhất. Ta xét mô hình so sánh, trong đó thuật toán chỉ có thể xác định thứ tự các phần tử bằng cách so sánh.

### 4.1. Cận dưới n−1 phép so sánh

Ban đầu, mọi phần tử đều có thể là cực đại. Một phép so sánh giữa hai phần tử cho phép loại khỏi khả năng cực đại phần tử thua cuộc. Mỗi phép so sánh loại được nhiều nhất một ứng viên.

Để xác định duy nhất một ứng viên còn có thể là cực đại, cần loại ít nhất n−1 phần tử. Vì thế mọi thuật toán đúng cần ít nhất:

\[
n-1
\]

phép so sánh trong worst-case.

### 4.2. Thuật toán đạt cận

~~~text
FIND-MAX(A):
    best = A[0]

    for i = 1 to n - 1:
        if A[i] > best:
            best = A[i]

    return best
~~~

Thuật toán so sánh mỗi phần tử còn lại với phần tử lớn nhất hiện tại, tổng cộng đúng n−1 phép so sánh.

Do đó:

\[
T^*_{\max}(n)=n-1=\Theta(n)
\]

Thuật toán quét tuyến tính đạt cận dưới chính xác, không chỉ đạt cùng bậc tiệm cận.

### 4.3. Tối ưu tiệm cận và tối ưu chính xác

Trong ví dụ này, cận dưới và thuật toán đều là n−1 phép so sánh. Ta có một kết quả mạnh hơn việc chỉ khớp bậc Θ(n): số phép so sánh tối ưu trong worst-case được xác định chính xác.

Không phải bài toán nào cũng có thể tìm được công thức chính xác như vậy. Thường ta chỉ chứng minh được các cận có hằng số khác nhau nhưng cùng bậc tiệm cận.

## 5. Ví dụ: tìm kiếm trong mảng chưa sắp xếp

Bài toán nhận mảng chưa sắp xếp và khóa x, cần trả về vị trí nếu x xuất hiện hoặc báo không tồn tại.

### 5.1. Cận dưới worst-case

Giả sử thuật toán chưa kiểm tra một vị trí. Nếu mọi vị trí đã kiểm tra đều không chứa x, phần tử chưa kiểm tra vẫn có thể là x. Thuật toán không thể phân biệt đầu vào đó với đầu vào mà x không xuất hiện, vì các quan sát đã thực hiện giống nhau.

Vì vậy, trong trường hợp x không có mặt, một thuật toán đúng phải kiểm tra cả n vị trí:

\[
T^*_{\mathrm{unsorted-search}}(n)=\Omega(n)
\]

### 5.2. Thuật toán đạt cận

Linear Search kiểm tra lần lượt các phần tử. Nó dùng tối đa n phép kiểm tra, nên có cận trên O(n).

Kết hợp hai phía:

\[
T^*_{\mathrm{unsorted-search}}(n)=\Theta(n)
\]

Linear Search là tối ưu tiệm cận cho bài toán này trong mô hình truy cập không có tiền xử lý.

### 5.3. Nếu mảng đã sắp xếp thì sao?

Với mảng đã sắp xếp, Binary Search có thể tìm khóa trong O(log n) phép so sánh. Điều này không mâu thuẫn với cận dưới Ω(n) vừa nêu, vì giả định đầu vào khác nhau.

Nếu cần sắp xếp mảng trước khi tìm kiếm, phải tính chi phí tiền xử lý. Nếu mảng được dùng cho nhiều truy vấn, chi phí sắp xếp có thể được phân bổ qua nhiều lần truy vấn; bài toán tối ưu khi đó phụ thuộc số truy vấn và cách tính chi phí.

## 6. Tối ưu tiệm cận không có nghĩa tối ưu tuyệt đối

Nếu A có thời gian Θ(n log n) và cận dưới bài toán là Ω(n log n), A tối ưu về bậc tiệm cận. Tuy nhiên, có nhiều khía cạnh không được kết luận từ hai ký hiệu đó.

### 6.1. Hằng số ẩn

Hai thuật toán có thể cùng Θ(n log n):

\[
T_A(n)=2n\log n+10n
\]

\[
T_B(n)=20n\log n+n
\]

Với n đủ lớn, cả hai có cùng bậc tiệm cận, nhưng A có thể nhanh hơn đáng kể. Ngược lại, với kích thước nhỏ, hạng tuyến tính và chi phí cố định có thể làm thứ tự thay đổi.

Ký hiệu Θ bỏ qua hằng số nhân và các hạng thấp hơn. Nó không đủ để xếp hạng mọi triển khai.

### 6.2. Kích thước đầu vào hữu hạn

Cận tiệm cận nói về n đủ lớn. Trong ứng dụng, n có thể chỉ nằm trong một khoảng nhỏ. Thuật toán có bậc tăng trưởng tốt hơn nhưng chi phí khởi tạo lớn có thể chậm hơn trên miền đầu vào thực tế.

Ví dụ, Insertion Sort có worst-case Θ(n²), nhưng thường hiệu quả trên mảng rất nhỏ hoặc gần sắp xếp. Một thư viện sắp xếp có thể dùng Insertion Sort cho các đoạn ngắn bên trong một thuật toán lai.

### 6.3. Bộ nhớ và thời gian là các mục tiêu khác nhau

Merge Sort cần bộ nhớ phụ tuyến tính trong cách cài đặt mảng phổ biến. Heap Sort có thể sắp xếp tại chỗ với bộ nhớ phụ O(1), nhưng đặc tính cache và hằng số thao tác khác.

Cả hai có thể tối ưu tiệm cận về số phép so sánh trong mô hình tương ứng, nhưng không cùng tối ưu mọi tài nguyên.

### 6.4. Phần cứng và hệ thống

Hiệu năng thực tế còn phụ thuộc:

- Cache và locality truy cập.
- Chi phí cấp phát bộ nhớ.
- Khả năng vector hóa.
- Số luồng và chi phí đồng bộ.
- I/O và định dạng dữ liệu.
- Bộ phân bổ bộ nhớ và runtime.
- Đặc điểm phân bố dữ liệu đầu vào.

Cận dưới lý thuyết vẫn đúng trong mô hình của nó, nhưng không thay thế đo đạc trên hệ thống đích.

## 7. Phải khớp cận dưới với cận trên theo cùng tiêu chí

Một lỗi thường gặp là ghép hai kết quả có vẻ tương tự nhưng thực ra nói về các đại lượng khác nhau.

### 7.1. Ví dụ không khớp kiểu phân tích

Giả sử ta có:

- Cận dưới Ω(n log n) cho worst-case.
- Cận trên O(n log n) cho expected cost của một thuật toán ngẫu nhiên.

Hai kết quả này chưa đủ để kết luận expected cost là Θ(n log n), cũng không chứng minh thuật toán đạt cận dưới worst-case. Cận dưới worst-case có thể do một số đầu vào hoặc đường chạy hiếm gây ra, trong khi kỳ vọng vẫn thấp hơn.

### 7.2. Ví dụ không khớp mô hình

Giả sử cận dưới Ω(n log n) được chứng minh trong mô hình comparison-based, nhưng thuật toán dùng phép toán số nguyên và bảng đếm. Không thể kết luận thuật toán vi phạm cận dưới; thuật toán đang dùng mô hình mạnh hơn.

### 7.3. Ví dụ không khớp đại lượng

Một cận dưới Ω(n log n) về số phép so sánh không thể trực tiếp chứng minh cận dưới Ω(n log n) về byte I/O hoặc bộ nhớ. Mỗi đại lượng cần lập luận riêng hoặc một phép biến đổi có chứng minh.

### 7.4. Checklist trước khi ghép hai cận

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Bài toán | Hai kết quả nói về cùng một bài toán và cùng ràng buộc đầu vào? |
| Mô hình | Các thao tác được phép có giống nhau? |
| Đại lượng | Cùng đếm thời gian, phép so sánh, bộ nhớ hay I/O? |
| Kiểu phân tích | Cùng worst-case, expected, average-case hay high-probability? |
| Kích thước | n được định nghĩa giống nhau? Có tính độ dài bit hoặc miền giá trị không? |
| Tiền xử lý | Cả hai có tính hoặc loại trừ chi phí tiền xử lý như nhau? |
| Đúng đắn | Cận dưới áp dụng cho mọi thuật toán đúng theo cùng tiêu chí đầu ra? |

Chỉ khi các mục này tương thích, việc ghép Ω và O mới tạo ra kết luận Θ có ý nghĩa.

## 8. Các mức độ của kết luận tối ưu

Từ yếu đến mạnh, có thể phân biệt một số kết luận.

### 8.1. Thuật toán có cận chặt cho chính nó

Nếu chứng minh:

\[
T_A(n)=\Theta(f(n))
\]

ta biết bậc tăng trưởng của A. Chưa chắc A tối ưu cho bài toán, vì có thể tồn tại B nhanh hơn.

### 8.2. Thuật toán đạt cận dưới của bài toán

Nếu mọi thuật toán trong M có cận dưới Ω(f(n)) và A có cận trên O(f(n)), thì A tối ưu tiệm cận trong M theo đại lượng chi phí đó.

### 8.3. Tối ưu chính xác theo số thao tác

Nếu cận dưới là g(n) thao tác và thuật toán thực hiện đúng g(n) thao tác trong worst-case, ta có thể nói thuật toán đạt cận chính xác theo mô hình đếm đó.

Ví dụ tìm cực đại bằng so sánh cần và đủ n−1 phép so sánh.

### 8.4. Tối ưu theo hằng số

Tối ưu hằng số đòi hỏi so sánh các hệ số cụ thể, không chỉ bậc tiệm cận. Cận Ω(f(n)) với hằng số c và thuật toán O(f(n)) với hằng số C chưa cho biết thuật toán đạt hằng số tối ưu.

Trong nhiều bài toán, tìm hằng số tối ưu khó hơn nhiều so với xác định bậc tiệm cận.

### 8.5. Tối ưu thực nghiệm

Một triển khai được gọi là nhanh nhất trong benchmark chỉ đúng đối với tập dữ liệu, phần cứng, cấu hình và cách đo đã chọn. Kết quả thực nghiệm không chứng minh nó tối ưu cho mọi đầu vào hoặc mọi mô hình.

Có thể một thuật toán không tối ưu tiệm cận vẫn nhanh hơn ở kích thước thực tế vì hằng số thấp, locality tốt hoặc dữ liệu có cấu trúc.

## 9. Tối ưu phụ thuộc vào mô hình tính toán

Cận dưới luôn gắn với các thao tác mà mô hình cho phép.

### 9.1. Comparison model

Trong mô hình so sánh, thứ tự khóa chỉ được khám phá bằng phép so sánh. Cận Ω(n log n) của sắp xếp áp dụng cho mọi thuật toán trong mô hình này.

### 9.2. Word-RAM

Word-RAM cho phép thao tác trên từ w bit với chi phí O(1) theo mô hình. Nếu khóa là số nguyên nằm trong miền phù hợp, thuật toán có thể dùng phép toán bit hoặc truy cập trực tiếp theo giá trị.

Một cận dưới chỉ dựa trên cây so sánh không nhất thiết áp dụng cho các thuật toán word-RAM.

### 9.3. Mô hình bit

Mô hình bit tính chi phí theo số bit đầu vào và số bit cần xử lý. Nếu các khóa có độ dài B bit, việc đọc và so sánh chúng có thể tốn chi phí phụ thuộc B.

Một phát biểu Θ(n log n) theo số phần tử có thể bỏ qua chi phí độ dài khóa. Để phân tích chính xác hơn, cần xét cả n và B.

### 9.4. Mô hình I/O

Khi dữ liệu lớn hơn RAM, chi phí đọc và ghi block có thể chi phối. Một thuật toán tối ưu theo phép toán CPU chưa chắc tối ưu theo số lần chuyển block.

Trong mô hình I/O, cần nêu kích thước block B và dung lượng bộ nhớ trong M. Cận dưới I/O và thuật toán đạt cận phải được so sánh trong cùng mô hình.

### 9.5. Thuật toán song song

Trong mô hình song song, có thể đo:

- Work: tổng số thao tác trên mọi bộ xử lý.
- Span: độ dài đường găng tuần tự.
- Thời gian chạy với p bộ xử lý.
- Chi phí giao tiếp và đồng bộ.

Một thuật toán có thể tối ưu work nhưng không tối ưu span, hoặc ngược lại. Cận dưới theo work không tự động là cận dưới theo thời gian song song.

## 10. Cận dưới và tối ưu cho thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên, cần xác định nguồn ngẫu nhiên và kiểu bảo đảm.

### 10.1. Worst-case expected cost

Với đầu vào x cố định, gọi R là lựa chọn ngẫu nhiên của thuật toán. Chi phí kỳ vọng trên x:

\[
T_A(x)=\mathbb E_R[cost(A,x;R)]
\]

Worst-case expected cost trên đầu vào kích thước n:

\[
T_A^{\mathrm{exp-worst}}(n)
=\max_{|x|=n}\mathbb E_R[cost(A,x;R)]
\]

Nếu cận dưới bài toán áp dụng cho worst-case expected cost và A có cận trên cùng loại, ta có thể kết luận A tối ưu theo tiêu chí đó.

### 10.2. Expected cost không đồng nghĩa worst-case theo bit ngẫu nhiên

Một thuật toán ngẫu nhiên có thể có kỳ vọng Θ(f(n)) nhưng tồn tại chuỗi bit ngẫu nhiên tạo chi phí lớn hơn nhiều. Nếu mục tiêu là bảo đảm cho mọi chuỗi ngẫu nhiên, phải xét worst-case trên cả đầu vào và lựa chọn ngẫu nhiên.

Không được dùng cận expected để tuyên bố worst-case.

### 10.3. High-probability

Một thuật toán có thể đạt:

\[
P(T_A(n)\leq C f(n))\geq1-\delta(n)
\]

Đây là bảo đảm xác suất cao. Muốn so sánh tối ưu, cận dưới cũng phải được phát biểu theo một dạng xác suất tương thích hoặc có lập luận đủ mạnh để so sánh.

### 10.4. Cận dưới cho thuật toán ngẫu nhiên

Một cận dưới có thể áp dụng cho mọi thuật toán ngẫu nhiên, nhưng chứng minh thường cần kỹ thuật như nguyên lý Yao hoặc lập luận minimax. Phải nêu rõ phân bố đầu vào, cách lấy kỳ vọng và đại lượng chi phí.

Một cận dưới chỉ dành cho thuật toán xác định không tự động giới hạn thuật toán ngẫu nhiên.

## 11. Khi nào một thuật toán chưa đạt cận dưới?

Nếu cận dưới bài toán là Ω(f(n)) nhưng thuật toán A có cận trên O(g(n)) với g(n) tăng nhanh hơn f(n), ta chưa chứng minh A tối ưu.

Ví dụ:

\[
\text{Cận dưới bài toán }=\Omega(n\log n)
\]

nhưng:

\[
T_A(n)=O(n\log^2n)
\]

Thuật toán A còn một khoảng cách tiệm cận so với cận dưới. Có thể tồn tại thuật toán tốt hơn; hoặc cận dưới đã biết chưa đủ mạnh để xác định độ phức tạp tối ưu.

### 11.1. Khoảng cách giữa cận trên và cận dưới

Nếu ta biết:

\[
\Omega(f(n))\leq T^*(n)\leq O(g(n))
\]

và f(n) khác bậc g(n), khoảng cách giữa hai phía là một vấn đề mở hoặc một mục tiêu nghiên cứu.

Không nên gọi g(n) là tối ưu chỉ vì chưa biết thuật toán tốt hơn. Cũng không nên kết luận cận dưới yếu là giới hạn thực sự của bài toán.

### 11.2. Cải thiện thuật toán hay cải thiện cận dưới?

Có hai hướng:

- Thiết kế thuật toán tốt hơn để giảm cận trên.
- Tìm chứng minh cận dưới mạnh hơn để thu hẹp khoảng cách.

Một kết quả mới ở một phía có thể làm thay đổi hiểu biết về độ khó của bài toán mà không cần thay đổi phía còn lại.

## 12. Quy trình chứng minh một thuật toán đạt cận dưới

Khi muốn tuyên bố thuật toán A tối ưu tiệm cận, hãy làm theo các bước:

1. **Định nghĩa bài toán P:** nêu đầu vào, đầu ra và điều kiện đúng đắn.
2. **Chọn mô hình M:** comparison, word-RAM, bit, I/O, song song hoặc mô hình khác.
3. **Chọn đại lượng chi phí:** thời gian, phép so sánh, bộ nhớ, I/O, work hoặc span.
4. **Chọn kiểu phân tích:** worst-case, expected, average-case hoặc high-probability.
5. **Chứng minh cận dưới bài toán:** áp dụng cho mọi thuật toán đúng trong M.
6. **Mô tả thuật toán A:** xác định rõ phiên bản và cấu trúc dữ liệu.
7. **Chứng minh tính đúng đắn:** bảo đảm A thật sự giải P.
8. **Chứng minh cận trên:** phân tích A có chi phí O(f(n)) theo cùng mô hình và tiêu chí.
9. **Ghép hai phía:** suy ra chi phí của A là Θ(f(n)).
10. **Kiểm tra giả định:** miền giá trị, tiền xử lý, độ dài bit, nguồn ngẫu nhiên và định dạng đầu vào.
11. **Nêu phạm vi tối ưu:** nói rõ tối ưu theo mô hình, đại lượng và kiểu phân tích nào.
12. **Đánh giá thực tế riêng:** benchmark hằng số, bộ nhớ, cache và I/O nếu mục tiêu là chọn triển khai.

### 12.1. Mẫu phát biểu chặt chẽ

“Mọi thuật toán đúng giải P trong mô hình M cần ít nhất Ω(f(n)) phép toán trong trường hợp xấu nhất. Thuật toán A giải P và thực hiện O(f(n)) phép toán trong cùng mô hình và trường hợp xấu nhất. Vì vậy A có độ phức tạp Θ(f(n)) và đạt tối ưu tiệm cận cho P trong M theo số phép toán.”

Nếu chỉ có cận dưới cho A, hãy thay cụm “mọi thuật toán đúng giải P” bằng “thuật toán A”; khi đó không được kết luận A tối ưu cho bài toán.

## 13. Những lỗi thường gặp

**Cho rằng A có Θ(f(n)) là đủ để gọi A tối ưu.** Cần cận dưới của bài toán áp dụng cho mọi thuật toán trong mô hình.

**Ghép cận dưới và cận trên khác mô hình.** Ω(n log n) trong comparison model không thể ghép tùy tiện với thuật toán dùng phép toán số nguyên.

**Ghép worst-case với expected-case.** Hai kiểu phân tích khác nhau không tạo thành một cận Θ trực tiếp.

**Không xác định đại lượng chi phí.** Tối ưu số phép so sánh không tự động tối ưu bộ nhớ, I/O hoặc thời gian thực tế.

**Bỏ qua hằng số và kích thước nhỏ.** Tối ưu tiệm cận không bảo đảm nhanh nhất ở mọi n hữu hạn.

**Nói tối ưu tuyệt đối khi chỉ có tối ưu tiệm cận.** Ký hiệu O, Ω, Θ bỏ qua hằng số và các hạng thấp hơn.

**Dùng cận dưới cho thuật toán thay cho cận dưới bài toán.** Một thuật toán chậm không chứng minh bài toán khó.

**Bỏ qua tiền xử lý.** Nếu đầu vào được sắp xếp hoặc lập chỉ mục trước, phải tính hoặc công bố chi phí đó.

**Không tính độ dài bit.** Với số nguyên lớn, số phần tử n chưa mô tả toàn bộ kích thước đầu vào.

**Dùng cận dưới tuần tự để kết luận tối ưu song song.** Work, span và thời gian với p bộ xử lý là các đại lượng khác nhau.

**Dùng kết quả worst-case cho ứng dụng có workload đặc biệt.** Đầu vào thực tế có thể có cấu trúc giúp thuật toán khác chạy nhanh hơn.

**Gọi kết quả benchmark là chứng minh tối ưu.** Thực nghiệm chỉ kiểm tra một tập điều kiện cụ thể; nó không chứng minh giới hạn cho mọi thuật toán.

## 14. Bài tập tự kiểm tra

**Bài 1.** Nêu hai điều kiện cần để chứng minh thuật toán A đạt cận dưới Ω(f(n)) của bài toán.

**Bài 2.** Vì sao cận dưới comparison sorting Ω(n log n) và cận trên Merge Sort O(n log n) chứng minh Merge Sort tối ưu tiệm cận?

**Bài 3.** Tìm cực đại bằng so sánh cần ít nhất bao nhiêu phép so sánh? Thuật toán quét đạt cận đó thế nào?

**Bài 4.** Một thuật toán A có Θ(n²), nhưng cận dưới bài toán chỉ là Ω(n log n). Có thể kết luận A tối ưu không?

**Bài 5.** Vì sao Counting Sort không mâu thuẫn với cận dưới Ω(n log n) của comparison sorting?

**Bài 6.** Một thuật toán có worst-case O(n log n), còn cận dưới bài toán là expected Ω(n log n). Có đủ để kết luận worst-case tối ưu không?

**Bài 7.** Nêu hai lý do một thuật toán cùng Θ(f(n)) có thể chậm hơn thuật toán khác trên đầu vào nhỏ.

**Bài 8.** Nếu cận dưới là Ω(n log n) và thuật toán A là O(n log² n), khoảng cách còn lại là gì?

**Bài 9.** Tại sao phải xác định mô hình khi tuyên bố một thuật toán tối ưu?

**Bài 10.** Phân biệt tối ưu tiệm cận và tối ưu chính xác theo số phép so sánh.

**Bài 11.** Với thuật toán ngẫu nhiên, cần phân biệt những nguồn ngẫu nhiên nào khi phân tích expected cost?

**Bài 12.** Một benchmark cho thấy A nhanh nhất trên một bộ dữ liệu. Vì sao điều đó chưa chứng minh A tối ưu cho bài toán?

### Gợi ý đáp án

1. Cần cận dưới Ω(f(n)) cho mọi thuật toán đúng trong cùng mô hình và cận trên O(f(n)) cho A theo cùng đại lượng, kiểu phân tích.
2. Mọi comparison sort cần Ω(n log n), còn Merge Sort đạt O(n log n), nên chi phí của nó là Θ(n log n) và không thể cải thiện bậc trong mô hình đó.
3. Ít nhất n−1. Thuật toán quét so sánh từng phần tử mới với cực đại hiện tại đúng n−1 lần.
4. Không. Cận dưới chỉ là giới hạn yếu; A có thể chậm hơn thuật toán khác. Cần thuật toán đạt cận dưới hoặc một cận dưới mạnh hơn.
5. Counting Sort khai thác miền giá trị nguyên và truy cập mảng đếm, không thuộc mô hình chỉ dùng so sánh.
6. Không. Worst-case và expected-case không khớp. Cần cận dưới và cận trên cùng kiểu phân tích.
7. Hằng số nhân, chi phí khởi tạo, cấp phát, cache locality và các hạng thấp hơn có thể khác nhau.
8. Cận trên đang lớn hơn cận dưới một thừa số log n; chưa chứng minh A tối ưu.
9. Mô hình xác định phép toán được phép và chi phí; thay mô hình có thể thay đổi cận dưới.
10. Tối ưu tiệm cận chỉ khớp bậc tăng trưởng; tối ưu chính xác xác định số thao tác tối thiểu cho từng n hoặc trong worst-case.
11. Đầu vào có thể ngẫu nhiên và lựa chọn nội bộ của thuật toán có thể ngẫu nhiên; phải nói rõ kỳ vọng lấy theo nguồn nào.
12. Benchmark chỉ xét dữ liệu, phần cứng và cấu hình đã đo; nó không chứng minh giới hạn cho mọi thuật toán và mọi đầu vào.

## Kết luận

Một thuật toán đạt cận dưới của bài toán khi cận dưới áp dụng cho mọi thuật toán đúng trong mô hình đã chọn và thuật toán đó có cận trên khớp theo cùng đại lượng chi phí, cùng kiểu phân tích và cùng giả định đầu vào. Khi đó, nếu hai phía cùng là f(n), thuật toán có độ phức tạp Θ(f(n)) và tối ưu tiệm cận trong phạm vi ấy.

Sắp xếp bằng so sánh là ví dụ điển hình: mọi thuật toán cần Ω(n log n) phép so sánh, Merge Sort đạt O(n log n), nên đạt tối ưu tiệm cận. Tìm cực đại cần và đủ n−1 phép so sánh trong worst-case, cho một kết quả tối ưu chính xác hơn. Dù vậy, tối ưu tiệm cận không đồng nghĩa nhanh nhất trên mọi kích thước hoặc tối ưu về mọi tài nguyên. Hãy luôn nêu mô hình, metric, kiểu phân tích và phạm vi kết luận; sau đó dùng benchmark để đánh giá hằng số và hành vi thực tế.
