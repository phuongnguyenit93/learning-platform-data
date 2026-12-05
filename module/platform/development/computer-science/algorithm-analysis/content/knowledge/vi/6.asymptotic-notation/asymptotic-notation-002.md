# Định nghĩa Ω và ý nghĩa của một cận dưới cho hàm chi phí

Khi phân tích thuật toán, ta thường muốn biết thời gian chạy tăng nhanh đến đâu khi kích thước đầu vào tăng. Ký pháp \(O\) mô tả một cận trên tiệm cận; ký pháp \(\Omega\) mô tả một cận dưới tiệm cận. Một cận dưới có ý nghĩa vì nó cho biết lượng công việc tối thiểu mà một hàm chi phí phải thực hiện theo quy mô đầu vào. Trong một số bài toán, cận dưới còn cho biết không thuật toán nào trong một mô hình tính toán đã xác định có thể giải nhanh hơn một mức nhất định.

Bài học này thuộc chương **Ký hiệu tiệm cận** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào định nghĩa toán học của \(\Omega\), cách chứng minh một cận dưới và cách diễn giải cận dưới đối với thuật toán cũng như đối với chính bài toán.

## 1. Cận dưới trong phân tích thuật toán

Gọi \(n\) là kích thước đầu vào và \(T(n)\) là một hàm chi phí không âm, chẳng hạn số phép so sánh hoặc thời gian chạy theo mô hình đã chọn. Một cận dưới cho biết \(T(n)\) không thể nhỏ hơn một hàm tham chiếu \(g(n)\), ngoại trừ một hệ số hằng số, khi \(n\) đủ lớn.

Ví dụ, nếu một thuật toán phải kiểm tra từng phần tử của một mảng có \(n\) phần tử, ta có thể chứng minh số phép kiểm tra ít nhất tỉ lệ với \(n\). Khi đó, cận dưới là tuyến tính. Nếu một thuật toán cần ít nhất số phép so sánh tỉ lệ với \(n\log n\), ta có cận dưới \(n\log n\).

Cận dưới trả lời những câu hỏi khác nhau tùy hàm đang xét:

- Với một thuật toán cụ thể, cận dưới của hàm thời gian cho biết thuật toán đó tốn ít nhất bao nhiêu công việc theo kích thước đầu vào.
- Với một bài toán, cận dưới cho biết mọi thuật toán trong một mô hình tính toán cụ thể đều phải tốn ít nhất bao nhiêu công việc ở trường hợp được xét.
- Với một thao tác hoặc cấu trúc dữ liệu, cận dưới có thể mô tả lượng công việc không thể tránh khỏi, chẳng hạn phải đọc ít nhất \(n\) phần tử nếu đầu ra phụ thuộc vào tất cả chúng.

Phải nêu rõ đang nói về hàm chi phí nào, trường hợp đầu vào nào và mô hình tính toán nào. Nếu không, câu “bài toán có cận dưới tuyến tính” có thể quá mơ hồ để đánh giá.

## 2. Định nghĩa ký pháp Ω

Cho hai hàm \(f(n)\) và \(g(n)\) không âm từ một ngưỡng đủ lớn trở đi. Ta nói:

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại hai hằng số dương \(c\) và \(n_0\) sao cho:

\[
\boxed{f(n)\geq c\,g(n)\quad\text{với mọi }n\geq n_0.}
\]

Nói bằng lời: từ một kích thước đầu vào đủ lớn trở đi, \(f(n)\) luôn ít nhất bằng một hằng số dương nhân với \(g(n)\).

Trong định nghĩa này:

- \(f(n)\) là hàm cần mô tả, thường là số phép toán hoặc thời gian chạy.
- \(g(n)\) là hàm được dùng làm mốc cận dưới.
- \(c>0\) là hệ số hằng số, không phụ thuộc \(n\).
- \(n_0\) là ngưỡng từ đó bất đẳng thức phải đúng.

Điều kiện quan trọng là \(c\) và \(n_0\) phải cố định khi \(n\) thay đổi. Ta không được chọn một hệ số \(c\) khác nhau cho từng kích thước đầu vào để làm cho bất đẳng thức đúng.

### 2.1. Hình dung bằng đồ thị

Nếu vẽ \(f(n)\) và \(c g(n)\) theo \(n\), định nghĩa yêu cầu đường \(f(n)\) nằm trên hoặc trùng đường \(c g(n)\) kể từ \(n_0\). Trước ngưỡng đó, hai đường có thể giao nhau hoặc \(f(n)\) có thể thấp hơn \(c g(n)\); định nghĩa không đặt điều kiện cho miền hữu hạn này.

<text>Điều cần kiểm tra là quan hệ từ một ngưỡng trở đi, không phải mọi giá trị đầu vào nhỏ.</text>

### 2.2. Ví dụ trực tiếp

Xét:

\[
f(n)=5n+12.
\]

Ta muốn chứng minh \(f(n)=\Omega(n)\). Với mọi \(n\geq1\):

\[
5n+12\geq5n.
\]

Chọn \(c=5\) và \(n_0=1\). Bất đẳng thức trong định nghĩa được thỏa mãn, do đó:

\[
5n+12=\Omega(n).
\]

Ta cũng có thể chọn một hệ số nhỏ hơn, chẳng hạn \(c=1\), miễn bất đẳng thức vẫn đúng từ một ngưỡng cố định trở đi. Hệ số trong định nghĩa không nhất thiết phải là lớn nhất có thể.

### 2.3. Một cận dưới có thể yếu

Với cùng hàm \(f(n)=5n+12\), ta cũng có:

\[
f(n)=\Omega(1).
\]

Đây là phát biểu đúng nhưng yếu, vì nó chỉ nói chi phí bị chặn dưới bởi một hằng số dương. Cận \(\Omega(n)\) cung cấp nhiều thông tin hơn về tốc độ tăng trưởng.

Mục tiêu khi chứng minh cận dưới thường là tìm một hàm \(g(n)\) đủ mạnh để loại trừ những khả năng quá lạc quan. Một cận thấp hơn vẫn đúng về mặt toán học, nhưng có thể ít hữu ích khi đánh giá khả năng cải thiện thuật toán.

## 3. Phân biệt Ω, O và Θ

Ba ký pháp mô tả ba loại quan hệ tiệm cận:

| Ký pháp | Ý nghĩa | Bất đẳng thức từ một ngưỡng đủ lớn |
|---|---|---|
| \(O(g(n))\) | Cận trên | \(f(n)\leq c\,g(n)\) |
| \(\Omega(g(n))\) | Cận dưới | \(f(n)\geq c\,g(n)\) |
| \(\Theta(g(n))\) | Cận chặt | \(c_1g(n)\leq f(n)\leq c_2g(n)\) |

Trong mỗi trường hợp, các hệ số đều là hằng số dương và bất đẳng thức đúng với mọi \(n\) đủ lớn. Với \(\Theta\), hai hệ số \(c_1,c_2\) có thể khác nhau.

Ví dụ:

\[
7n^2+3n+8=\Omega(n^2),
\]

và đồng thời:

\[
7n^2+3n+8=O(n^2).
\]

Vì có cả cận trên và cận dưới cùng bậc:

\[
7n^2+3n+8=\Theta(n^2).
\]

Một phát biểu \(f(n)=\Omega(g(n))\) không tự động cho biết \(f(n)=\Theta(g(n))\). Hàm \(n^2\) là \(\Omega(n)\), nhưng không phải \(\Theta(n)\), vì nó tăng nhanh hơn tuyến tính.

Tương tự, \(O(g(n))\) không phải cận dưới. Nếu \(f(n)=n\), phát biểu \(f(n)=O(n^2)\) đúng nhưng không cho biết hàm ít nhất tuyến tính hay không; thông tin cận dưới cần được chứng minh riêng.

## 4. Những điều Ω không khẳng định

### 4.1. Không có nghĩa là bằng

Viết \(f(n)=\Omega(g(n))\) không có nghĩa \(f(n)=g(n)\), cũng không có nghĩa hai hàm có cùng tốc độ tăng trưởng.

Ví dụ:

\[
n^3=\Omega(n^2)
\]

vì \(n^3\geq n^2\) với \(n\geq1\). Nhưng \(n^3\) không thuộc \(\Theta(n^2)\). Cận dưới \(n^2\) đúng, song chưa chặt.

### 4.2. Không nhất thiết là cận tốt nhất

Nếu \(f(n)=\Theta(n^2)\), thì các phát biểu \(f(n)=\Omega(n)\), \(f(n)=\Omega(n\log n)\) và \(f(n)=\Omega(n^2)\) đều đúng với \(n\) đủ lớn. Trong số đó, \(\Omega(n^2)\) là cận có cùng bậc với hàm và mạnh nhất trong ba cận đã nêu.

Do đó, khi báo cáo một cận dưới, cần nói rõ đó là cận nào và liệu có cận trên tương ứng để kết luận \(\Theta\) hay không.

### 4.3. Không nhất thiết nói về mọi đầu vào riêng lẻ

Giả sử \(T_{\mathrm{worst}}(n)\) là chi phí xấu nhất của một thuật toán trên mọi đầu vào hợp lệ có kích thước \(n\). Nếu:

\[
T_{\mathrm{worst}}(n)=\Omega(n),
\]

thì từ một ngưỡng đủ lớn, với mỗi kích thước \(n\), tồn tại ít nhất một đầu vào có chi phí đạt ít nhất một hằng số nhân \(n\). Điều đó không có nghĩa mọi đầu vào kích thước \(n\) đều buộc thuật toán thực hiện tuyến tính thao tác.

Ví dụ, tìm kiếm tuyến tính có thể tìm thấy mục tiêu ở phần tử đầu tiên chỉ sau một phép so sánh. Nhưng trường hợp xấu nhất cần kiểm tra toàn bộ mảng nếu mục tiêu ở cuối hoặc không xuất hiện.

Nếu ta xét hàm chi phí tốt nhất, trung bình hoặc kỳ vọng, phải định nghĩa hàm đó riêng. Một cận dưới cho hàm trường hợp xấu nhất không tự động trở thành cận dưới cho hàm trường hợp tốt nhất.

### 4.4. Không tự động là cận dưới của mọi thuật toán cho bài toán

Chứng minh một thuật toán cụ thể có thời gian \(\Omega(n)\) chỉ nói về thuật toán đó và hàm chi phí được xét. Muốn nói bài toán cần ít nhất \(\Omega(n)\) thời gian, phải chứng minh điều này cho mọi thuật toán trong mô hình tính toán đã xác định.

Sự khác biệt này rất quan trọng khi đánh giá một thuật toán có tối ưu hay không. Nếu chỉ biết thuật toán A có cận dưới \(\Omega(n)\), chưa thể kết luận không có thuật toán B nhanh hơn.

## 5. Chứng minh Ω bằng bất đẳng thức

Phương pháp trực tiếp là tìm một hằng số \(c>0\), một ngưỡng \(n_0\) và chứng minh:

\[
f(n)\geq c\,g(n)
\]

với mọi \(n\geq n_0\).

### 5.1. Ví dụ đa thức

Cho:

\[
f(n)=3n^2+8n+4.
\]

Với \(n\geq1\), các số hạng \(8n\) và 4 đều không âm, nên:

\[
f(n)=3n^2+8n+4\geq3n^2.
\]

Chọn \(c=3\), \(n_0=1\), ta được:

\[
f(n)=\Omega(n^2).
\]

Đồng thời, với \(n\geq1\), ta có \(8n\leq8n^2\) và \(4\leq4n^2\), do đó:

\[
f(n)\leq15n^2.
\]

Hai bất đẳng thức cho thấy:

\[
f(n)=\Theta(n^2).
\]

### 5.2. Ví dụ có logarit

Xét:

\[
f(n)=4n\log_2 n+9n.
\]

Với \(n\geq2\), \(\log_2 n\geq1\), nên:

\[
f(n)\geq4n\log_2 n.
\]

Chọn \(c=4\) và \(n_0=2\), ta có:

\[
f(n)=\Omega(n\log n).
\]

Ta có thể đổi \(\log_2 n\) thành logarit cơ số cố định khác mà không thay đổi lớp tăng trưởng.

### 5.3. Ví dụ đếm phép toán

Giả sử thuật toán thực hiện một vòng lặp đúng \(n\) lần và mỗi lần có ít nhất một phép so sánh. Số phép so sánh \(C(n)\) thỏa:

\[
C(n)\geq n.
\]

Chọn \(c=1\), \(n_0=1\), suy ra:

\[
C(n)=\Omega(n).
\]

Nếu mỗi vòng lặp thực hiện nhiều thao tác, cận dưới vẫn đúng; số thao tác bổ sung có thể làm cận thực tế mạnh hơn.

## 6. Chứng minh bằng giới hạn tỉ số

Với các hàm dương từ một ngưỡng đủ lớn, xét:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}.
\]

Nếu giới hạn là một hằng số dương hoặc \(+\infty\), thì:

\[
f(n)=\Omega(g(n)).
\]

Lý do: nếu tỉ số tiến đến một số dương \(L\), ta có thể chọn một hằng số \(c\) nhỏ hơn \(L\), chẳng hạn \(L/2\), và từ một ngưỡng đủ lớn tỉ số sẽ không nhỏ hơn \(c\). Nếu tỉ số tiến đến vô hạn, ta có thể chọn \(c=1\) sau một ngưỡng đủ lớn.

Ví dụ:

\[
\lim_{n\to\infty}\frac{n^2+5n}{n\log n}
=\lim_{n\to\infty}\frac{n+5}{\log n}
=+\infty.
\]

Do đó:

\[
n^2+5n=\Omega(n\log n).
\]

Ngược lại, nếu giới hạn bằng 0, thì \(f(n)=o(g(n))\) và \(f(n)\) không thể là \(\Omega(g(n))\) với các hàm dương từ một ngưỡng đủ lớn.

Ví dụ:

\[
\lim_{n\to\infty}\frac{n}{n^2}=0,
\]

nên \(n\) không phải \(\Omega(n^2)\).

Phương pháp giới hạn thuận tiện khi hai hàm phức tạp, nhưng không phải lúc nào cũng cần tính giới hạn. Một bất đẳng thức đơn giản có thể chứng minh cận dưới nhanh và rõ hơn.

## 7. Cận dưới từ việc phải đọc hoặc xuất dữ liệu

Một số cận dưới xuất phát trực tiếp từ yêu cầu của bài toán, không cần phân tích một thuật toán cụ thể.

### 7.1. Phải đọc mọi phần tử

Xét bài toán tìm giá trị lớn nhất trong một mảng chưa sắp xếp gồm \(n\) số. Trong mô hình so sánh, thuật toán phải xem xét đủ thông tin để loại trừ khả năng một phần tử chưa đọc là lớn nhất.

Nếu thuật toán không kiểm tra một phần tử \(x\), ta có thể thay giá trị của \(x\) bằng một số lớn hơn mọi phần tử đã được kiểm tra mà không làm thay đổi những quan sát trước đó. Thuật toán sẽ không nhận ra thay đổi này, nhưng đáp án đúng có thể thay đổi. Vì vậy, trong trường hợp xấu nhất, mọi phần tử đều phải được kiểm tra.

Điều đó tạo ra cận dưới \(\Omega(n)\) cho số lần kiểm tra. Thuật toán duyệt mảng một lần dùng \(n-1\) phép so sánh và có thời gian \(\Theta(n)\), nên đạt cận dưới về bậc tăng trưởng.

### 7.2. Phải xuất kết quả

Nếu bài toán yêu cầu xuất \(k\) phần tử hoặc \(k\) bản ghi, chỉ riêng việc ghi từng phần tử đã cần ít nhất \(\Omega(k)\) thao tác trong mô hình mỗi lần ghi một phần tử có chi phí hằng số.

Ví dụ, nếu cần liệt kê tất cả các cặp vị trí thỏa một điều kiện, số cặp đầu ra có thể là \(\Theta(n^2)\). Khi đó, không thuật toán nào có thể xuất toàn bộ kết quả trong \(o(n^2)\) thời gian theo mô hình ghi từng kết quả một, vì bản thân đầu ra đã có kích thước bậc hai.

Đây là cận dưới do kích thước đầu ra. Một thuật toán có thể tìm cách tạo kết quả hiệu quả, nhưng không thể tránh chi phí biểu diễn toàn bộ kết quả nếu đặc tả yêu cầu xuất tất cả.

## 8. Cận dưới cho sắp xếp bằng phép so sánh

Một kết quả quan trọng là mọi thuật toán sắp xếp dựa trên phép so sánh đều cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất khi các khóa phân biệt.

### 8.1. Mô hình cây quyết định

Giả sử thuật toán chỉ được học thứ tự của các phần tử thông qua kết quả so sánh. Mỗi phép so sánh giữa hai khóa có thể có hai kết quả: khóa thứ nhất nhỏ hơn hoặc lớn hơn khóa thứ hai, khi các khóa phân biệt.

Ta mô hình hóa thuật toán bằng một cây quyết định:

- Mỗi nút trong là một phép so sánh.
- Mỗi nhánh ứng với một kết quả của phép so sánh.
- Mỗi lá biểu diễn kết quả sắp xếp mà thuật toán chọn.

Với \(n\) phần tử phân biệt, có \(n!\) thứ tự đầu vào khác nhau. Một thuật toán sắp xếp đúng phải phân biệt đủ các thứ tự đó; mỗi thứ tự cần dẫn đến một lá tương ứng để thuật toán xác định thứ tự đầu ra chính xác.

Một cây nhị phân có chiều cao \(h\) có nhiều nhất \(2^h\) lá. Vì cây cần ít nhất \(n!\) lá:

\[
2^h\geq n!.
\]

Lấy logarit cơ số 2:

\[
h\geq\log_2(n!).
\]

Theo xấp xỉ Stirling:

\[
\log_2(n!)=\Theta(n\log n).
\]

Vì vậy chiều cao cây, tương ứng số phép so sánh xấu nhất, phải là:

\[
\boxed{\Omega(n\log n).}
\]

### 8.2. Phạm vi của kết quả

Cận dưới này áp dụng cho mô hình sắp xếp chỉ dựa trên so sánh và các khóa phân biệt. Nó không khẳng định mọi thuật toán sắp xếp đều cần \(\Omega(n\log n)\) trong mọi mô hình.

Nếu khóa là số nguyên thuộc một miền giá trị phù hợp và bị giới hạn, thuật toán có thể khai thác biểu diễn khóa thay vì chỉ so sánh từng cặp. Counting sort hoặc radix sort có thể đạt chi phí khác, phụ thuộc vào \(n\), miền giá trị hoặc số chữ số.

Do đó, một cận dưới luôn phải gắn với mô hình tính toán và giả định đầu vào. Bỏ qua mô hình có thể khiến ta áp dụng một định lý ngoài phạm vi của nó.

## 9. Cận dưới của thuật toán và cận dưới của bài toán

Hãy phân biệt ba phát biểu:

1. **Cận dưới của một hàm chi phí:** \(T(n)=\Omega(g(n))\). Đây là quan hệ giữa hai hàm.
2. **Cận dưới của một thuật toán:** hàm thời gian của thuật toán, chẳng hạn thời gian xấu nhất, thuộc \(\Omega(g(n))\).
3. **Cận dưới của một bài toán:** mọi thuật toán giải bài toán trong mô hình đã chọn đều có chi phí ít nhất \(\Omega(g(n))\) ở trường hợp được xét.

Cận dưới của bài toán mạnh hơn cận dưới của một thuật toán riêng lẻ. Để chứng minh cận dưới của bài toán, lập luận phải áp dụng cho bất kỳ thuật toán nào đáp ứng đặc tả, chứ không chỉ cho một cách cài đặt cụ thể.

### 9.1. Thuật toán đạt cận dưới

Nếu một bài toán có cận dưới \(\Omega(g(n))\) và ta tìm được thuật toán có cận trên \(O(g(n))\), thuật toán đó đạt tối ưu về bậc tăng trưởng trong mô hình và trường hợp đang xét:

\[
T(n)=O(g(n))\quad\text{và}\quad T(n)=\Omega(g(n))
\]

cho nên:

\[
T(n)=\Theta(g(n)).
\]

Ví dụ, trong mô hình so sánh, sắp xếp trộn có thời gian \(O(n\log n)\), còn mọi thuật toán sắp xếp dựa trên so sánh có cận dưới \(\Omega(n\log n)\) ở trường hợp xấu nhất. Vì vậy sắp xếp trộn là tối ưu về bậc tiệm cận trong mô hình đó.

Kết luận này không có nghĩa sắp xếp trộn luôn nhanh nhất trong mọi trường hợp thực tế. Hệ số hằng, bộ nhớ phụ, mẫu truy cập dữ liệu và đặc điểm đầu vào vẫn có thể ảnh hưởng đến lựa chọn triển khai.

### 9.2. Khi cận dưới còn yếu

Giả sử ta chứng minh một bài toán cần \(\Omega(n)\), nhưng thuật toán tốt nhất hiện biết có thời gian \(O(n^2)\). Khoảng cách giữa cận dưới và cận trên còn lớn. Có thể:

- Tồn tại thuật toán tốt hơn mà ta chưa tìm ra.
- Cận dưới hiện tại chưa đủ mạnh.
- Hoặc bài toán thực sự khó hơn, nhưng cần một chứng minh mạnh hơn để xác nhận.

Không thể kết luận thuật toán \(O(n^2)\) là tối ưu chỉ vì đã có một cận dưới \(\Omega(n)\).

## 10. Cận dưới theo trường hợp tốt nhất, xấu nhất và trung bình

Một hàm chi phí phải xác định cách tổng hợp các đầu vào cùng kích thước. Gọi \(C(A,I)\) là chi phí của thuật toán \(A\) trên đầu vào \(I\) có kích thước \(n\). Ta có thể định nghĩa:

\[
T_{\mathrm{best}}(n)=\min_{|I|=n}C(A,I),
\]

\[
T_{\mathrm{worst}}(n)=\max_{|I|=n}C(A,I).
\]

Thời gian trung bình cần một phân phối xác suất \(P_n\) trên các đầu vào:

\[
T_{\mathrm{avg}}(n)=
\mathbb{E}_{I\sim P_n}[C(A,I)].
\]

Khi viết \(T_{\mathrm{worst}}(n)=\Omega(n)\), ta nói về cận dưới của chi phí xấu nhất. Khi viết \(T_{\mathrm{best}}(n)=\Omega(n)\), ta nói ngay cả đầu vào thuận lợi nhất trong phạm vi đó cũng cần ít nhất tuyến tính công việc. Đây là hai khẳng định rất khác nhau.

Với tìm kiếm tuyến tính:

- Trường hợp tốt nhất là \(\Theta(1)\) nếu phần tử ở vị trí đầu tiên.
- Trường hợp xấu nhất là \(\Theta(n)\) nếu phần tử ở cuối hoặc không có mặt.
- Thời gian trung bình phụ thuộc phân phối vị trí và xác suất phần tử không xuất hiện.

Không được lấy cận dưới của trường hợp xấu nhất rồi gán cho mọi đầu vào hoặc cho trường hợp tốt nhất.

## 11. Cận dưới trong mô hình song song và I/O

Cận dưới không chỉ áp dụng cho số phép toán tuần tự.

### 11.1. Mô hình song song

Gọi \(W(n)\) là tổng công việc, \(D(n)\) là độ dài đường găng và \(p\) là số bộ xử lý. Thời gian chạy song song \(T_p(n)\) trong mô hình lý tưởng bị chặn dưới bởi:

\[
T_p(n)\geq\max\left(\frac{W(n)}{p},D(n)\right).
\]

Thành phần \(W(n)/p\) cho biết không thể hoàn thành tổng công việc nhanh hơn mức phân chia đều lý tưởng; thành phần \(D(n)\) cho biết chuỗi phụ thuộc dài nhất không thể được thực hiện song song hoàn toàn. Tăng số bộ xử lý không thể làm thời gian nhỏ hơn đường găng.

Trong hệ thống thực, giao tiếp, đồng bộ và mất cân bằng tải có thể làm thời gian lớn hơn cận lý tưởng này.

### 11.2. Mô hình vào/ra theo khối

Nếu dữ liệu gồm \(N\) phần tử được lưu trên thiết bị ngoài và mỗi lần chuyển có thể đọc tối đa \(B\) phần tử, một lần quét toàn bộ dữ liệu cần ít nhất:

\[
\Omega(N/B)
\]

lần chuyển khối, với giả định phải đọc toàn bộ dữ liệu và mỗi khối chứa tối đa \(B\) phần tử.

Đây là cận dưới theo số lần chuyển dữ liệu, khác với cận dưới số phép toán CPU. Một thuật toán có ít phép tính vẫn có thể chậm nếu cần quá nhiều lần truy cập đĩa ngẫu nhiên.

### 11.3. Cận dưới do đầu ra

Nếu phải ghi \(k\) kết quả và mỗi lần ghi xử lý một lượng dữ liệu cố định, thời gian xuất có cận dưới \(\Omega(k)\). Nếu mỗi kết quả có kích thước biến đổi, cần tính tổng kích thước đầu ra, chẳng hạn \(L_{\mathrm{out}}\) byte, để có cận dưới theo lượng dữ liệu phải ghi.

## 12. Những cách chứng minh cận dưới thường dùng

Tùy bài toán, ta có thể dùng một hoặc nhiều phương pháp:

1. **Đếm thao tác bắt buộc:** chỉ ra thuật toán phải đọc, ghi, so sánh hoặc xử lý ít nhất một số lượng phần tử nhất định.
2. **Lập luận đối kháng:** giả sử thuật toán chưa kiểm tra một phần dữ liệu, rồi xây dựng hai đầu vào không thể phân biệt qua các quan sát đã có nhưng có đáp án khác nhau.
3. **Cây quyết định:** đếm số kết quả hoặc trường hợp mà thuật toán phải phân biệt; từ số lá tối thiểu suy ra chiều cao tối thiểu.
4. **Cận kích thước đầu ra:** mọi byte, phần tử hoặc bản ghi phải được tạo và xuất đều tạo ra công việc không thể tránh.
5. **Cận đường găng:** trong thuật toán song song, chuỗi phụ thuộc tuần tự đặt ra cận dưới thời gian.
6. **Cận chuyển khối:** trong mô hình I/O, giới hạn lượng dữ liệu mỗi lần chuyển dẫn đến số lần đọc/ghi tối thiểu.
7. **Bất đẳng thức hoặc giới hạn:** chứng minh trực tiếp \(f(n)\geq c g(n)\), hoặc dùng giới hạn tỉ số để xác nhận quan hệ tiệm cận.

Một chứng minh cận dưới tốt phải chỉ ra giả định và lý do công việc đó không thể tránh. Chỉ quan sát rằng một thuật toán hiện tại thực hiện nhiều thao tác không đủ để kết luận mọi thuật toán đều phải làm như vậy.

## 13. Quy trình phát biểu và kiểm tra một cận dưới

Khi muốn chứng minh một cận dưới, hãy thực hiện theo trình tự:

1. **Xác định hàm chi phí:** số phép so sánh, thời gian, bộ nhớ, số lần chuyển khối hay thời gian song song.
2. **Xác định trường hợp:** tốt nhất, xấu nhất, trung bình, kỳ vọng hoặc một chuỗi thao tác.
3. **Nêu mô hình tính toán:** RAM, so sánh, bit, I/O hay song song; ghi các giả định về phép toán và dữ liệu.
4. **Chọn hàm mốc \(g(n)\):** hàm cần chứng minh là cận dưới, chẳng hạn \(n\), \(n\log n\) hoặc \(N/B\).
5. **Tìm \(c>0\) và \(n_0\):** nếu dùng định nghĩa trực tiếp, xác định các hằng số cố định.
6. **Chứng minh bất đẳng thức:** chỉ ra \(f(n)\geq c g(n)\) với mọi \(n\geq n_0\).
7. **Kiểm tra phạm vi:** bảo đảm lập luận đúng cho mọi đầu vào hoặc mọi thuật toán cần xét theo phát biểu đã nêu.
8. **So sánh với cận trên:** nếu có thuật toán đạt \(O(g(n))\), kết hợp hai cận để kết luận \(\Theta(g(n))\).

Nếu chứng minh bằng đối kháng hoặc cây quyết định, thay bước tìm bất đẳng thức bằng việc chứng minh số trường hợp bắt buộc phải phân biệt hoặc số thao tác không thể tránh. Dù dùng phương pháp nào, phát biểu cuối cùng vẫn cần rõ đối tượng, mô hình và trường hợp.

## 14. Những lỗi thường gặp khi dùng Ω

- **Dùng Ω như ký hiệu “chính xác bằng”:** \(\Omega(g(n))\) chỉ là cận dưới; cần cả \(O(g(n))\) mới kết luận \(\Theta(g(n))\).
- **Nhầm cận dưới của thuật toán với cận dưới của bài toán:** một thuật toán chậm không chứng minh mọi thuật toán đều chậm.
- **Bỏ qua trường hợp đang xét:** cận dưới của thời gian xấu nhất không tự động áp dụng cho thời gian tốt nhất.
- **Cho phép hằng số phụ thuộc \(n\):** \(c\) và \(n_0\) trong định nghĩa phải cố định.
- **Chỉ kiểm tra vài giá trị nhỏ:** định nghĩa yêu cầu bất đẳng thức đúng với mọi \(n\) từ một ngưỡng trở đi.
- **Quên mô hình tính toán:** cận \(\Omega(n\log n)\) cho sắp xếp bằng so sánh không áp dụng nguyên trạng cho mọi cách biểu diễn khóa.
- **Đưa ra cận quá yếu rồi kết luận tối ưu:** cận \(\Omega(n)\) không đủ chứng minh thuật toán \(O(n^2)\) là tối ưu.
- **Cho rằng cận xấu nhất áp dụng cho mọi đầu vào:** hàm xấu nhất lấy đầu vào đắt nhất ở mỗi kích thước; có thể tồn tại nhiều đầu vào rẻ hơn.
- **Bỏ qua đầu ra:** nếu yêu cầu liệt kê nhiều kết quả, chi phí ghi chúng tạo ra cận dưới riêng.
- **Nhầm giới hạn bằng 0 với cận dưới:** nếu \(f(n)/g(n)\to0\), kết quả chỉ ra \(f\) nhỏ hơn \(g\) theo nghĩa tiệm cận, không chứng minh \(f=\Omega(g)\).

## 15. Tự kiểm tra

**Câu 1.** Định nghĩa \(f(n)=\Omega(g(n))\) là gì?

**Đáp án:** Tồn tại các hằng số \(c>0\) và \(n_0\) sao cho \(f(n)\geq c g(n)\) với mọi \(n\geq n_0\), giả sử các hàm không âm từ một ngưỡng đủ lớn.

**Câu 2.** Vì sao \(n^3=\Omega(n^2)\) không có nghĩa \(n^3=\Theta(n^2)\)?

**Đáp án:** \(\Omega(n^2)\) chỉ cho cận dưới. \(n^3\) tăng nhanh hơn \(n^2\), nên không có cận trên \(O(n^2)\).

**Câu 3.** Với \(f(n)=3n^2+8n+4\), hãy nêu \(c,n_0\) để chứng minh \(f(n)=\Omega(n^2)\).

**Đáp án:** Chọn \(c=3\), \(n_0=1\). Với \(n\geq1\), \(3n^2+8n+4\geq3n^2\).

**Câu 4.** Nếu thời gian xấu nhất của thuật toán là \(\Omega(n)\), điều đó có nghĩa mọi đầu vào kích thước \(n\) đều tốn tuyến tính thời gian không?

**Đáp án:** Không. Nó nói chi phí xấu nhất theo kích thước \(n\) có cận dưới tuyến tính; có thể chỉ một số đầu vào khó đạt mức đó, trong khi đầu vào khác rẻ hơn.

**Câu 5.** Vì sao sắp xếp dựa trên so sánh có cận dưới \(\Omega(n\log n)\) ở trường hợp xấu nhất với các khóa phân biệt?

**Đáp án:** Cây quyết định cần ít nhất \(n!\) lá để phân biệt mọi thứ tự đầu vào. Cây nhị phân chiều cao \(h\) có nhiều nhất \(2^h\) lá, nên \(h\geq\log_2(n!)=\Omega(n\log n)\).

**Câu 6.** Nếu một thuật toán có cận trên \(O(n\log n)\) và bài toán có cận dưới \(\Omega(n\log n)\) trong cùng mô hình và trường hợp, ta kết luận gì?

**Đáp án:** Thuật toán đạt tối ưu về bậc tăng trưởng trong mô hình và trường hợp đó; thời gian thuộc \(\Theta(n\log n)\).

**Câu 7.** Nếu phải xuất \(k\) phần tử và mỗi phần tử được ghi bằng một thao tác cố định, cận dưới cho phần xuất là gì?

**Đáp án:** \(\Omega(k)\), vì mỗi phần tử đầu ra phải được tạo hoặc ghi ít nhất một lần.

**Câu 8.** Khi giới hạn \(f(n)/g(n)\) bằng 0, ta có thể kết luận \(f(n)=\Omega(g(n))\) không?

**Đáp án:** Không. Với các hàm dương, giới hạn bằng 0 cho thấy \(f(n)=o(g(n))\), tức \(f\) tăng chậm hơn \(g\).

## Kết luận

Ký pháp \(\Omega\) mô tả một cận dưới tiệm cận: từ một kích thước đủ lớn, hàm chi phí ít nhất bằng một hằng số dương nhân với hàm mốc. Cận dưới có thể được chứng minh bằng bất đẳng thức, giới hạn, đếm thao tác bắt buộc, lập luận đối kháng, cây quyết định, kích thước đầu ra, đường găng hoặc số lần chuyển khối. Khi sử dụng, phải phân biệt cận dưới của một hàm, của một thuật toán và của toàn bộ bài toán; đồng thời nêu rõ trường hợp và mô hình tính toán. Nếu cận dưới của bài toán khớp với cận trên của một thuật toán, ta có cơ sở kết luận thuật toán tối ưu về bậc tiệm cận trong phạm vi đã chứng minh.
