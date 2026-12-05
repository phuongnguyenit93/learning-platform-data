# Phân biệt chi phí của một thuật toán với độ khó của bài toán

Khi một chương trình chạy chậm, ta thường nói rằng bài toán đó khó. Nhưng kết luận này có thể sai: chương trình đang dùng một thuật toán chưa tốt, dữ liệu được biểu diễn chưa phù hợp, hoặc môi trường chạy đang tạo ra nút thắt. Ngược lại, một thuật toán có vẻ tinh vi và được cài đặt cẩn thận vẫn có thể không giải quyết được một bài toán nếu chính bài toán đòi hỏi lượng tài nguyên rất lớn trong mô hình đang xét.

Phân tích thuật toán phân biệt hai đối tượng:

- **Chi phí của một thuật toán** mô tả lượng tài nguyên mà một cách giải cụ thể sử dụng khi xử lý đầu vào.
- **Độ khó của một bài toán** mô tả lượng tài nguyên tối thiểu cần thiết để giải bài toán, xét trên tất cả thuật toán hợp lệ trong một mô hình tính toán đã xác định.

Sự phân biệt này là trung tâm của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời dùng cận dưới, lý thuyết độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Muốn biết một thuật toán đã tốt chưa, ta phải so sánh cận trên của nó với những gì bài toán buộc mọi thuật toán phải trả giá.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bài toán, một trường hợp đầu vào và thuật toán giải bài toán.
- Diễn giải chi phí thời gian, bộ nhớ và các tài nguyên khác của một thuật toán cụ thể.
- Giải thích vì sao cận trên của một thuật toán chưa cho biết độ khó tối thiểu của bài toán.
- Sử dụng cận dưới và phép quy giảm để lập luận về độ khó của bài toán trong một mô hình.
- Nhận biết khi một thuật toán đạt tối ưu tiệm cận và khi chưa đủ bằng chứng để kết luận.
- Phân biệt ảnh hưởng của mô hình tính toán, giả định đầu vào, xác suất, khấu hao, song song và I/O đối với kết quả phân tích.

## 1. Ba khái niệm cần tách biệt

### Bài toán

Bài toán là đặc tả về quan hệ giữa đầu vào hợp lệ và kết quả cần tìm. Đặc tả không phụ thuộc vào một chương trình cụ thể. Ví dụ:

- **Sắp xếp:** nhận một dãy phần tử và trả về một dãy chứa cùng các phần tử theo thứ tự không giảm.
- **Tìm kiếm:** nhận một tập hoặc dãy dữ liệu và một giá trị cần tìm, rồi xác định giá trị đó có xuất hiện hay không hoặc trả về vị trí phù hợp.
- **Đường đi ngắn nhất:** nhận một đồ thị có trọng số và hai đỉnh, rồi tìm đường đi có tổng trọng số nhỏ nhất hoặc xác định không có đường đi.

Một bài toán thường có nhiều trường hợp đầu vào. Với bài toán sắp xếp, mỗi dãy có độ dài và thứ tự ban đầu khác nhau. Với đường đi ngắn nhất, số đỉnh, số cạnh, cách biểu diễn và miền trọng số có thể khác nhau.

### Trường hợp đầu vào

Một trường hợp đầu vào, thường ký hiệu là \(x\), là dữ liệu cụ thể thỏa đặc tả của bài toán. Kích thước đầu vào được ký hiệu là \(|x|\) hoặc biểu diễn bằng một hay nhiều tham số như \(n\), \(V\), \(E\), \(q\).

Kích thước phải phản ánh lượng thông tin mà thuật toán cần xử lý. Với mảng, kích thước thường là số phần tử. Với đồ thị, có thể cần cả số đỉnh \(V\) và số cạnh \(E\). Với số nguyên lớn, số bit biểu diễn có thể quan trọng hơn giá trị số học của nó. Nếu thuật toán lặp \(x\) lần trong khi đầu vào chỉ cần \(\Theta(\log x)\) bit để biểu diễn, chi phí theo giá trị \(x\) và chi phí theo độ dài biểu diễn là hai cách nhìn rất khác nhau.

### Thuật toán

Thuật toán \(A\) là một quy trình hữu hạn, xác định cách biến đầu vào hợp lệ thành kết quả theo đặc tả. Một bài toán có thể có nhiều thuật toán:

- Sắp xếp có thể dùng insertion sort, merge sort, heapsort hoặc một thuật toán khai thác miền giá trị.
- Tìm kiếm có thể dùng tìm kiếm tuyến tính, tìm kiếm nhị phân hoặc cấu trúc chỉ mục.
- Đường đi ngắn nhất có thể dùng Dijkstra khi trọng số đáp ứng điều kiện thích hợp, Bellman–Ford trong trường hợp cho phép cạnh âm và cần phát hiện chu trình âm có thể tiếp cận, hoặc thuật toán khác theo cấu trúc đồ thị.

Các thuật toán cùng giải một bài toán có thể khác nhau về cách chứng minh đúng, thời gian, bộ nhớ và điều kiện áp dụng.

## 2. Chi phí của một thuật toán cụ thể

Với thuật toán \(A\), ta có thể mô tả chi phí trên một đầu vào \(x\) bằng các hàm:

- \(T_A(x)\): thời gian hoặc số thao tác mà \(A\) thực hiện trên \(x\).
- \(S_A(x)\): lượng bộ nhớ mà \(A\) sử dụng trên \(x\).
- \(I_A(x)\): số thao tác vào/ra hoặc số khối dữ liệu truyền, nếu mô hình cần quan tâm đến I/O.

Khi chỉ xét kích thước \(n\), ta tổng hợp chi phí trên các đầu vào có kích thước đó. Chẳng hạn, thời gian xấu nhất của \(A\) là:

\[
T_A^{\mathrm{worst}}(n)
= \max_{|x|=n} T_A(x)
\]

Đây là hàm chi phí của một thuật toán cụ thể trong một cách đo cụ thể. Nó có thể được ước lượng bằng phân tích vòng lặp, hệ thức truy hồi, đếm thao tác, phân tích khấu hao hoặc phân tích xác suất.

### Cận trên và cận chặt của thuật toán

Nếu chứng minh được:

\[
T_A^{\mathrm{worst}}(n) \in O(f(n))
\]

thì \(f(n)\) là một cận trên tiệm cận cho thời gian xấu nhất của thuật toán \(A\). Điều này cho biết chi phí không tăng nhanh hơn \(f(n)\), sai khác tối đa bởi một hệ số hằng khi \(n\) đủ lớn.

Nếu đồng thời có cận dưới:

\[
T_A^{\mathrm{worst}}(n) \in \Omega(f(n))
\]

thì:

\[
T_A^{\mathrm{worst}}(n) \in \Theta(f(n))
\]

Ta đã xác định được tốc độ tăng tiệm cận chặt của thuật toán đó. Kết luận vẫn chỉ nói về \(A\). Nó chưa chứng minh rằng mọi thuật toán giải bài toán đều cần lượng thời gian tương tự.

Ví dụ, insertion sort có thời gian xấu nhất \(\Theta(n^2)\). Kết luận này mô tả insertion sort; nó không chứng minh bài toán sắp xếp nói chung cần \(\Theta(n^2)\), vì có những thuật toán sắp xếp khác nhanh hơn.

### Đúng đắn là điều kiện để chi phí có ý nghĩa

Một chương trình trả kết quả sai có thể chạy rất nhanh, nhưng không phải là thuật toán hợp lệ cho bài toán đang xét. Trước khi so sánh chi phí, cần xác định thuật toán đáp ứng đặc tả:

- Tiền điều kiện mô tả đầu vào được phép giả định.
- Hậu điều kiện mô tả kết quả phải thỏa mãn điều gì.
- Chứng minh kết thúc cho biết thuật toán dừng sau hữu hạn bước.
- Chứng minh đúng từng phần cho biết nếu thuật toán dừng thì kết quả thỏa hậu điều kiện.

Chẳng hạn, tìm kiếm nhị phân có thời gian \(O(\log n)\) trên mảng có thứ tự phù hợp. Nếu bỏ qua điều kiện mảng đã được sắp xếp, ta không thể dùng chi phí thấp đó để khẳng định đã giải đúng bài toán tìm kiếm tổng quát trên một mảng bất kỳ.

## 3. Độ khó của bài toán là giới hạn của mọi cách giải

Để nói về độ khó, ta cần xét cả một tập thuật toán có thể giải đúng bài toán. Gọi \(\mathcal{A}(P,M)\) là tập các thuật toán giải bài toán \(P\) trong mô hình tính toán \(M\). Một cách hình dung về độ phức tạp thời gian xấu nhất của bài toán là:

\[
C_{P,M}(n)
= \inf_{A \in \mathcal{A}(P,M)}
  \max_{|x|=n} T_A(x)
\]

Biểu thức này diễn tả chi phí tốt nhất có thể đạt được khi chọn thuật toán, xét theo trường hợp xấu nhất ở kích thước \(n\), trong mô hình \(M\). Trong các mô hình rời rạc thông dụng, ta thường nói đến cận dưới và cận trên tiệm cận của hàm độ phức tạp này thay vì cần tính chính xác giá trị tối ưu cho mọi \(n\).

Độ khó của bài toán không phải là thời gian của một chương trình đang có. Một thuật toán chậm chỉ cho biết ta đã tìm được một cách giải có chi phí cao. Để kết luận bài toán khó, cần lập luận rằng mọi thuật toán hợp lệ trong mô hình đang xét đều phải chịu một mức chi phí nào đó.

### Cận trên của bài toán

Nếu ta đưa ra một thuật toán đúng \(A\) và chứng minh nó chạy trong \(O(f(n))\), ta đã chứng minh:

\[
C_{P,M}(n) \in O(f(n))
\]

Nói cách khác, bài toán có một cách giải với cận chi phí đó. Đây là cận trên cho độ phức tạp của bài toán.

### Cận dưới của bài toán

Nếu chứng minh rằng mọi thuật toán đúng trong mô hình \(M\) đều cần ít nhất \(\Omega(g(n))\) tài nguyên trên một số đầu vào xấu nhất, ta có cận dưới:

\[
C_{P,M}(n) \in \Omega(g(n))
\]

Cận dưới là phát biểu mạnh hơn về toàn bộ bài toán. Nó loại trừ khả năng tìm được thuật toán có chi phí thấp hơn bậc tiệm cận đó trong mô hình và các giả định đã nêu.

### Khi nào có thể gọi một thuật toán là tối ưu tiệm cận?

Giả sử:

- Có một thuật toán \(A\) giải đúng \(P\) với thời gian xấu nhất \(O(f(n))\).
- Mọi thuật toán giải đúng \(P\) trong mô hình đang xét đều cần thời gian \(\Omega(f(n))\).

Khi đó:

\[
C_{P,M}(n) \in \Theta(f(n))
\]

và thuật toán \(A\) đạt tối ưu tiệm cận về thời gian trong mô hình đó. Điều này không nhất thiết có nghĩa \(A\) nhanh nhất trên mọi máy hoặc mọi kích thước dữ liệu: hằng số, bộ nhớ, khả năng song song và đặc điểm cài đặt vẫn có thể khiến một thuật toán khác chạy nhanh hơn trong thực tế.

## 4. Ví dụ: vì sao sắp xếp bằng so sánh cần ít nhất \(n\log n\)?

Xét bài toán sắp xếp \(n\) phần tử có thể so sánh. Ta giới hạn mô hình ở các thuật toán chỉ thu thập thông tin về thứ tự thông qua phép so sánh giữa các phần tử.

Một phép so sánh có thể trả lời một trong các quan hệ như phần tử thứ nhất nhỏ hơn, bằng hoặc lớn hơn phần tử thứ hai. Với các phần tử phân biệt, thuật toán phải phân biệt được \(n!\) thứ tự đầu vào có thể có để đưa ra kết quả sắp xếp đúng.

Ta mô hình hóa các phép so sánh thành một cây quyết định:

- Mỗi nút trong là một phép so sánh.
- Mỗi nhánh tương ứng với kết quả của phép so sánh.
- Mỗi lá biểu diễn một kết luận về thứ tự đầu vào.

Để phân biệt \(n!\) thứ tự, cây phải có ít nhất \(n!\) lá. Một cây nhị phân có chiều cao \(h\) nhiều nhất \(2^h\) lá, do đó:

\[
2^h \geq n!
\quad\Longrightarrow\quad
h \geq \log_2(n!)
\]

Theo xấp xỉ Stirling, \(\log_2(n!) = \Theta(n\log n)\). Vì thế, trong mô hình sắp xếp bằng so sánh, mọi thuật toán đều cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất.

Merge sort có thời gian xấu nhất \(O(n\log n)\). Kết hợp cận trên của merge sort với cận dưới của mô hình so sánh, ta có:

\[
T_{\mathrm{merge\ sort}}(n)=\Theta(n\log n)
\]

và bài toán sắp xếp bằng so sánh có độ phức tạp thời gian xấu nhất \(\Theta(n\log n)\). Merge sort là tối ưu tiệm cận theo số phép so sánh trong mô hình này.

### Cận dưới phụ thuộc vào mô hình

Kết luận trên không nói rằng mọi thuật toán sắp xếp trong mọi mô hình đều cần \(\Omega(n\log n)\) thao tác. Counting sort có thể chạy trong \(O(n+k)\), với \(k\) là kích thước miền khóa nguyên được giới hạn. Thuật toán này khai thác giá trị khóa và thao tác truy cập mảng đếm, chứ không chỉ dựa vào so sánh cặp phần tử.

Không có mâu thuẫn: hai kết quả sử dụng những giả định và mô hình khác nhau. Khi nêu cận dưới, phải nói rõ mô hình tính toán, dạng đầu vào, loại phép toán được phép và trường hợp đang xét.

## 5. Ví dụ: tìm kiếm tuyến tính chậm không có nghĩa mọi tìm kiếm đều chậm

Giả sử ta cần xác định một giá trị \(x\) có nằm trong một mảng chưa sắp xếp gồm \(n\) phần tử hay không.

### Chi phí của tìm kiếm tuyến tính

Thuật toán kiểm tra lần lượt từng phần tử. Trong trường hợp xấu nhất, \(x\) không xuất hiện hoặc chỉ xuất hiện ở cuối mảng, nên thuật toán phải kiểm tra \(n\) phần tử:

\[
T_{\mathrm{linear}}^{\mathrm{worst}}(n)=\Theta(n)
\]

Đây là chi phí của tìm kiếm tuyến tính.

### Cận dưới cho mảng chưa sắp xếp

Trong mô hình truy cập phần tử, một thuật toán đúng phải có khả năng phát hiện phần tử mục tiêu ở bất kỳ vị trí nào. Nếu thuật toán bỏ qua một vị trí chưa kiểm tra, ta có thể tạo hai đầu vào giống nhau tại mọi vị trí mà thuật toán đã quan sát, nhưng khác nhau ở vị trí bị bỏ qua: một đầu vào không chứa \(x\), đầu vào còn lại chứa \(x\) ở vị trí đó. Thuật toán không thể phân biệt hai trường hợp và có thể trả lời sai.

Vì vậy, trong trường hợp xấu nhất, thuật toán phải kiểm tra \(\Omega(n)\) vị trí. Tìm kiếm tuyến tính đạt cận trên \(O(n)\), nên nó là tối ưu tiệm cận cho bài toán tìm kiếm tổng quát trên mảng chưa sắp xếp trong mô hình này.

### Thay đổi giả định có thể thay đổi độ khó

Nếu mảng đã được sắp xếp và cho phép truy cập ngẫu nhiên theo chỉ số, tìm kiếm nhị phân có thể loại bỏ một nửa miền ứng viên sau mỗi lần so sánh. Chi phí là \(O(\log n)\). Đây là một bài toán có tiền điều kiện mạnh hơn: dữ liệu phải có thứ tự.

Nếu ta cần tìm kiếm nhiều lần trên dữ liệu ổn định, có thể xây dựng cấu trúc chỉ mục hoặc bảng băm. Chi phí chuẩn bị cấu trúc và bộ nhớ bổ sung cần được tính vào tổng vòng đời sử dụng. Một truy vấn riêng lẻ có thể nhanh, nhưng tổng chi phí xây dựng, cập nhật và truy vấn mới là đại lượng phù hợp để so sánh.

Ví dụ này cho thấy độ khó gắn với đặc tả đầy đủ, bao gồm cả giả định về dữ liệu và loại truy vấn. Không thể so sánh hai thuật toán chỉ bằng tên gọi nếu chúng giải những phiên bản bài toán khác nhau.

## 6. Các loại cận và phạm vi của phát biểu

Khi đọc một kết quả phân tích, hãy xác định cận đang nói về thuật toán hay bài toán, tài nguyên nào và loại trường hợp nào.

| Phát biểu | Đối tượng được mô tả | Ý nghĩa |
| --- | --- | --- |
| Thuật toán \(A\) có thời gian xấu nhất \(O(n^2)\) | Một thuật toán | Có cận trên cho chi phí của \(A\) |
| Thuật toán \(A\) có thời gian xấu nhất \(\Theta(n^2)\) | Một thuật toán | Tốc độ tăng xấu nhất của \(A\) được chặn chặt |
| Mọi thuật toán trong mô hình \(M\) cần \(\Omega(n\log n)\) | Một bài toán trong mô hình | Có cận dưới cho mọi cách giải hợp lệ |
| Bài toán có thuật toán \(O(n\log n)\) và cận dưới \(\Omega(n\log n)\) | Một bài toán trong mô hình | Độ phức tạp thời gian xấu nhất là \(\Theta(n\log n)\) |

Big-O không đồng nghĩa với trường hợp xấu nhất. Ta có thể nói cận trên \(O(n)\) cho thời gian trung bình hoặc \(O(n^2)\) cho thời gian xấu nhất, miễn là đã xác định rõ hàm chi phí được chặn. Tương tự, \(\Omega\) có thể là cận dưới cho một thuật toán hoặc cận dưới cho mọi thuật toán giải bài toán; ngữ cảnh phải được nêu rõ.

Ngoài thời gian, có thể phân tích bộ nhớ:

- Thuật toán \(A\) sử dụng \(O(n)\) bộ nhớ phụ.
- Mọi thuật toán trong một mô hình cụ thể cần \(\Omega(n)\) bộ nhớ để lưu hoặc xuất một lượng thông tin nhất định.

Không được suy ra cận dưới bộ nhớ từ cận dưới thời gian hoặc ngược lại. Một bài toán có thể có thuật toán nhanh nhưng dùng nhiều bộ nhớ, hoặc tiết kiệm bộ nhớ nhưng tốn thời gian hơn. Các đánh đổi thời gian–không gian cần được mô tả riêng.

## 7. Làm thế nào để chứng minh một cận dưới?

Cận dưới thường khó hơn việc phân tích một thuật toán cụ thể, vì nó phải áp dụng cho mọi thuật toán trong phạm vi đã xác định. Một số kỹ thuật phổ biến gồm:

### Lập luận đối kháng

Ta xem thuật toán như một đối tượng cần trả lời câu hỏi về đầu vào. Đối thủ chọn hoặc tiết lộ dữ liệu theo cách khiến thuật toán phải tiếp tục thu thập thông tin. Nếu thuật toán chưa kiểm tra một vị trí có thể chứa đáp án, đối thủ có thể đặt dữ liệu tại đó để tạo ra một trường hợp chưa được phân biệt.

Kỹ thuật này hữu ích cho cận dưới tìm kiếm, tìm phần tử cực trị và nhiều bài toán truy vấn. Lập luận cần chỉ ra rằng các lựa chọn của đối thủ vẫn tạo ra đầu vào hợp lệ.

### Cây quyết định và lượng thông tin

Nếu mỗi phép toán chỉ phân biệt được một số hữu hạn khả năng, ta có thể tính số kết quả cần phân biệt. Một cây quyết định phải có đủ lá để biểu diễn tất cả kết quả có thể. Chiều cao tối thiểu của cây tạo thành cận dưới cho số phép toán.

Ví dụ sắp xếp bằng so sánh dùng \(n!\) thứ tự cần phân biệt. Kỹ thuật tương tự có thể áp dụng cho các bài toán mà lời giải cần phân loại nhiều khả năng đầu vào.

### Phép quy giảm

Giả sử ta biết bài toán \(Q\) có cận dưới hoặc đã biết mức độ khó. Nếu có thể biến mọi trường hợp của \(Q\) thành một trường hợp của \(P\) bằng phép biến đổi có chi phí nhỏ, và lời giải cho \(P\) cho phép giải \(Q\), thì một thuật toán quá nhanh cho \(P\) cũng có thể tạo ra thuật toán quá nhanh cho \(Q\).

Ta nói \(Q\) quy giảm về \(P\). Khi chứng minh cận dưới hoặc độ khó qua quy giảm, phải mô tả phép biến đổi, chứng minh nó bảo toàn câu trả lời và tính chi phí của phép biến đổi. Hướng quy giảm rất quan trọng: muốn cho thấy \(P\) ít nhất khó như \(Q\), ta thường chứng minh \(Q \leq P\) theo phép quy giảm phù hợp.

### Cận dưới theo lượng dữ liệu phải đọc hoặc xuất

Nếu thuật toán phải đọc mọi phần tử để xác định kết quả, bản thân thao tác đọc đã tạo ra cận dưới tuyến tính. Nếu đầu ra bắt buộc chứa \(n\) phần tử, việc ghi đầu ra cũng cần ít nhất \(\Omega(n)\) thao tác trong mô hình tính chi phí đầu ra.

Các lập luận này thường đơn giản nhưng phụ thuộc vào hợp đồng bài toán. Nếu đầu ra có thể là một mô tả nén, hoặc dữ liệu đã có chỉ mục được chuẩn bị từ trước, cận dưới cần được điều chỉnh theo mô hình sử dụng.

## 8. Độ khó tính toán và các lớp P, NP

Lý thuyết độ phức tạp nghiên cứu cách phân loại bài toán theo tài nguyên cần thiết. Để trình bày các lớp cơ bản, ta thường chuyển bài toán về **bài toán quyết định**, tức là câu trả lời có dạng Có/Không.

- **P:** tập các bài toán quyết định có thể giải trong thời gian đa thức bằng máy tính tất định.
- **NP:** tập các bài toán quyết định mà với câu trả lời Có, tồn tại chứng cứ có thể được kiểm tra trong thời gian đa thức; tương đương với khả năng giải trong thời gian đa thức bằng máy tính không tất định.
- **NP-hard:** bài toán mà mọi bài toán trong NP có thể quy giảm về nó theo một phép quy giảm thích hợp. Một bài toán NP-hard không nhất thiết thuộc NP.
- **NP-complete:** bài toán vừa thuộc NP vừa NP-hard.

Các khái niệm này nói về độ khó của bài toán trong mô hình và phép quy giảm đã chọn, không mô tả trực tiếp tốc độ của một chương trình cụ thể. Nếu một thuật toán hiện tại giải một bài toán NP-hard rất chậm, riêng điều đó không chứng minh bài toán cần thời gian mũ. Kết luận về cận dưới mạnh thường cần chứng minh phức tạp và các giả định rõ ràng.

NP không có nghĩa là “không thể giải trong thời gian đa thức”. Câu hỏi liệu \(P=NP\) hay không vẫn là vấn đề mở. Với bài toán thực tế có kích thước vừa phải, ta vẫn có thể tìm lời giải chính xác bằng các kỹ thuật như quy hoạch động, nhánh cận hoặc khai thác cấu trúc đặc biệt. Khi kích thước lớn, có thể cân nhắc thuật toán xấp xỉ, heuristic hoặc ràng buộc miền đầu vào.

Với bài toán tối ưu, cần phân biệt phiên bản tối ưu và phiên bản quyết định tương ứng. Chẳng hạn, bài toán tối ưu hỏi giá trị nhỏ nhất của một hàm mục tiêu; phiên bản quyết định hỏi có tồn tại lời giải đạt giá trị không vượt quá ngưỡng \(K\) hay không. Các kết quả NP-hard thường được phát biểu qua phiên bản quyết định hoặc phép quy giảm cụ thể, rồi liên hệ trở lại phiên bản tối ưu.

## 9. Mô hình tính toán quyết định cách đo độ khó

Không có phát biểu cận dưới hoàn toàn tách rời mô hình. Cùng một bài toán có thể có chi phí khác nhau nếu ta thay đổi các thao tác cơ bản được cho phép.

### Mô hình RAM và độ phức tạp theo bit

Trong mô hình RAM đơn giản, một số thao tác trên từ máy có kích thước cố định được xem là có chi phí hằng số. Mô hình này hữu ích cho phân tích cấu trúc dữ liệu và thuật toán phổ biến.

Với số nguyên lớn, phép cộng, nhân hoặc chia có thể không còn là thao tác hằng số. Nếu số có \(b\) bit, chi phí phải tính theo \(b\) và thuật toán số học được sử dụng. Vì vậy, phân tích theo số lượng phần tử và phân tích theo tổng độ dài bit có thể cho kết quả khác nhau.

### Mô hình bộ nhớ ngoài và I/O

Khi dữ liệu không vừa bộ nhớ chính, số lần truyền khối giữa bộ nhớ ngoài và bộ nhớ trong có thể quan trọng hơn số phép tính CPU. Một thuật toán quét tuần tự dữ liệu có thể hiệu quả hơn thuật toán thực hiện nhiều truy cập ngẫu nhiên, dù số phép toán trừu tượng tương đương.

Trong mô hình bộ nhớ ngoài, thường dùng \(M\) cho số phần tử có thể giữ trong bộ nhớ trong và \(B\) cho số phần tử trong một khối truyền. Một lượt đọc tuần tự \(n\) phần tử cần khoảng \(\Theta(n/B)\) lần truyền khối. Độ khó theo I/O vì vậy có thể khác cách đánh giá chỉ đếm phép toán RAM.

### Mô hình song song

Trong thuật toán song song, tổng công việc \(W\) là tổng số thao tác, còn span \(S\) là độ dài đường phụ thuộc dài nhất. Với \(p\) bộ xử lý, thời gian lý tưởng có cận dưới:

\[
T_p \geq \max\left(\frac{W}{p}, S\right)
\]

Một thuật toán có work thấp vẫn có thể khó tăng tốc nếu span dài. Ngược lại, nhiều công việc độc lập có thể được phân phối cho nhiều bộ xử lý. Khi phân tích độ khó song song, cần nêu số bộ xử lý, mô hình giao tiếp và chi phí đồng bộ.

### Bộ nhớ và các tài nguyên khác

Độ khó có thể được xét theo thời gian, bộ nhớ, số lần truy cập I/O, số phép so sánh, năng lượng hoặc số bộ xử lý cần dùng. Một cận dưới cho một tài nguyên không tự động là cận dưới cho tài nguyên khác. Vì vậy, phát biểu “bài toán có độ phức tạp \(f(n)\)” cần nói rõ đang xét tài nguyên nào.

## 10. Xác suất và khấu hao không thay đổi đối tượng được phân tích

Một số phương pháp phân tích có cách tổng hợp chi phí khác với trường hợp xấu nhất của một lần chạy. Chúng vẫn cần phân biệt rõ thuật toán cụ thể với bài toán.

### Thuật toán ngẫu nhiên

Thuật toán ngẫu nhiên sử dụng lựa chọn ngẫu nhiên trong quá trình chạy. Với đầu vào \(x\) cố định, thời gian \(T_A(x)\) có thể là biến ngẫu nhiên. Ta có thể phân tích kỳ vọng:

\[
\mathbb{E}[T_A(x)]
\]

hoặc xác suất vượt một ngưỡng thời gian. Nếu nói đến thời gian kỳ vọng của thuật toán, phải chỉ rõ kỳ vọng lấy theo các lựa chọn ngẫu nhiên nào. Nếu nói đến trung bình theo đầu vào, phải nêu phân phối đầu vào.

Một thuật toán ngẫu nhiên có thể có thời gian kỳ vọng thấp nhưng vẫn tồn tại trường hợp chạy lâu. Vì vậy, cần phân biệt cận kỳ vọng, cận xác suất cao và cận trường hợp xấu nhất. Khi nghiên cứu độ khó của bài toán trong mô hình ngẫu nhiên, cận dưới cũng phải dùng đúng mô hình và cách lấy kỳ vọng tương ứng.

### Phân tích khấu hao

Với cấu trúc dữ liệu như mảng động, một thao tác thêm phần tử có thể tốn \(O(n)\) khi cần cấp phát và sao chép, trong khi nhiều thao tác khác chỉ tốn \(O(1)\). Phân tích khấu hao chứng minh tổng chi phí của một chuỗi \(m\) thao tác có cận, chẳng hạn \(O(m)\), từ đó suy ra chi phí khấu hao \(O(1)\) mỗi thao tác.

Đây là bảo đảm cho chuỗi thao tác trong trường hợp xấu nhất, không phải kỳ vọng xác suất. Nó mô tả chi phí của một cách triển khai cấu trúc dữ liệu cụ thể. Để đánh giá bài toán sử dụng cấu trúc đó, cần xác định chuỗi thao tác nào là bắt buộc và có thể dùng cấu trúc khác hay không.

## 11. Đo thực nghiệm cho biết điều gì và không cho biết điều gì?

Phân tích lý thuyết giúp dự đoán xu hướng và chứng minh cận. Đo thực nghiệm cho biết một cài đặt cụ thể hoạt động trên một máy, bộ dữ liệu và cấu hình cụ thể.

Một phép đo tốt nên:

1. Nêu rõ thuật toán và phiên bản cài đặt đang được đo.
2. Xác định kích thước đầu vào và các dạng dữ liệu đại diện.
3. Giữ điều kiện phần cứng, trình biên dịch, cấu hình và cách đo nhất quán khi so sánh.
4. Tách chi phí chuẩn bị dữ liệu khỏi chi phí truy vấn nếu mục tiêu đo chỉ là truy vấn; nếu đánh giá toàn bộ vòng đời, phải cộng cả chi phí chuẩn bị.
5. Chạy lặp lại và báo cáo thống kê phù hợp như trung vị hoặc phân vị.
6. Đo đúng tài nguyên cần quan tâm: thời gian, bộ nhớ đỉnh, CPU, I/O hoặc thông lượng.
7. Đối chiếu kết quả với dự đoán tiệm cận và giải thích ảnh hưởng của hằng số, cache, cấp phát, nhánh điều kiện và môi trường.

Một vài lần chạy nhanh không chứng minh bài toán dễ. Một vài lần chạy chậm cũng không chứng minh bài toán khó. Đo thực nghiệm chỉ khảo sát những thuật toán, cài đặt, đầu vào và môi trường đã thử; nó không bao quát mọi thuật toán có thể có và không thay thế chứng minh cận dưới.

## 12. Quy trình đánh giá một lời giải

Khi được giao một bài toán và một chương trình, hãy làm theo quy trình sau để tránh nhầm chi phí của chương trình với độ khó của bài toán:

1. **Viết rõ đặc tả:** đầu vào, đầu ra, tiền điều kiện, trường hợp biên và điều kiện đúng.
2. **Xác định mô hình:** thao tác nào được xem là cơ bản, dữ liệu được biểu diễn ra sao, có tính I/O hoặc song song không?
3. **Kiểm tra tính đúng đắn:** chứng minh thuật toán kết thúc và trả kết quả thỏa đặc tả.
4. **Phân tích thuật toán hiện tại:** đếm vòng lặp, lập hệ thức truy hồi, tính bộ nhớ và chọn trường hợp tốt nhất, xấu nhất hoặc kỳ vọng.
5. **Nêu cận trên:** ghi rõ cận áp dụng cho thuật toán nào, tài nguyên nào và loại trường hợp nào.
6. **Tìm cận dưới của bài toán:** dùng đối kháng, cây quyết định, lượng thông tin, phép quy giảm hoặc cận theo dữ liệu phải đọc/xuất.
7. **So sánh hai cận:** nếu khớp về bậc tiệm cận, có thể kết luận độ phức tạp tối ưu tiệm cận trong mô hình đã nêu.
8. **Kiểm tra giả định thay thế:** dữ liệu có thể đã sắp xếp, miền giá trị có bị giới hạn, có thể tiền xử lý hoặc dùng cấu trúc chỉ mục không?
9. **Đánh giá tài nguyên khác:** bộ nhớ, I/O, work, span và chi phí khấu hao có ảnh hưởng đến quyết định không?
10. **Đo thực nghiệm:** dùng kết quả để đánh giá cài đặt và hằng số, không dùng nó thay cho chứng minh cận dưới.

## 13. Những nhầm lẫn thường gặp

- **“Thuật toán của tôi chạy \(O(n^2)\), vậy bài toán cần \(O(n^2)\).”** Đây chỉ là cận trên của một cách giải. Cần tìm thuật toán khác và cận dưới của bài toán trước khi kết luận.
- **“Tôi chưa tìm được thuật toán nhanh hơn, vậy không tồn tại thuật toán nhanh hơn.”** Việc chưa tìm thấy không phải là chứng minh không tồn tại. Cần một lập luận cận dưới áp dụng cho mọi thuật toán trong mô hình.
- **“Có cận dưới \(\Omega(n)\), vậy mọi thuật toán đều chạy \(\Theta(n)\).”** Cận dưới chỉ cho biết không thể thấp hơn bậc tuyến tính; một thuật toán cụ thể vẫn có thể chậm hơn, chẳng hạn \(O(n^2)\).
- **“Một thuật toán có \(O(n\log n)\), vậy bài toán có độ phức tạp \(\Theta(n\log n)\).”** Muốn có \(\Theta\), cần cả cận dưới tương ứng cho bài toán.
- **“NP nghĩa là không thể giải nhanh.”** NP là lớp bài toán có chứng cứ kiểm tra được trong thời gian đa thức; chưa có kết luận tổng quát rằng mọi bài toán NP ngoài P.
- **“Cận dưới luôn đúng trong mọi môi trường.”** Cận dưới phụ thuộc mô hình, phép toán, cách biểu diễn và giả định đầu vào.
- **“Đo benchmark chứng minh độ khó.”** Benchmark phản ánh những lần chạy đã đo, không chứng minh giới hạn cho tất cả thuật toán.
- **“Tối ưu thời gian cũng là tối ưu toàn bộ.”** Một thuật toán tối ưu tiệm cận về thời gian có thể dùng nhiều bộ nhớ hoặc có chi phí I/O cao.

## Kết luận

Chi phí của thuật toán là lượng tài nguyên mà một cách giải cụ thể sử dụng. Độ khó của bài toán là mức tài nguyên tối thiểu mà mọi cách giải hợp lệ phải đáp ứng trong một mô hình tính toán xác định. Phân tích vòng lặp, hệ thức truy hồi, bộ nhớ, khấu hao và xác suất giúp ta lập cận cho thuật toán. Cận dưới, cây quyết định, lập luận đối kháng và phép quy giảm giúp ta hiểu giới hạn của cả bài toán.

Khi cận trên của một thuật toán khớp với cận dưới của bài toán, ta có cơ sở để gọi thuật toán đó là tối ưu tiệm cận trong mô hình đã nêu. Nếu hai cận chưa khớp, ta biết được một khoảng giữa chi phí đã đạt và chi phí tối thiểu có thể có; khoảng đó là nơi cần tiếp tục tìm thuật toán tốt hơn hoặc chứng minh cận chặt hơn. Mọi kết luận cần gắn với đặc tả, kích thước đầu vào, tài nguyên, trường hợp và mô hình tính toán cụ thể.
