# Cận trên tiệm cận với ký hiệu O

Khi phân tích một thuật toán, ta thường muốn biết lượng công việc tăng như thế nào khi kích thước đầu vào lớn dần. Thời gian chạy có thể gồm nhiều phép toán, hằng số và chi tiết phụ thuộc máy tính. Thay vì đo từng mili giây, ta mô tả tốc độ tăng bằng một hàm theo kích thước đầu vào và tập trung vào hành vi khi kích thước đủ lớn.

**Ký hiệu O lớn** (Big-O) diễn tả một cận trên tiệm cận: từ một kích thước đầu vào đủ lớn trở đi, hàm đang xét không tăng nhanh hơn một bội hằng số của hàm cận. Ví dụ, \(3n+7\) thuộc \(O(n)\), còn \(5n^2+3n+8\) thuộc \(O(n^2)\). Ký hiệu này giúp bỏ qua hằng số và các số hạng bậc thấp khi so sánh xu hướng tăng trưởng.

Big-O là công cụ mô tả toán học. Nó không tự cho biết thuật toán chạy nhanh bao nhiêu giây, cũng không tự xác định trường hợp đang được phân tích là tốt nhất, trung bình hay xấu nhất. Muốn kết luận đúng, ta phải xác định hàm chi phí, kích thước đầu vào và giả thiết mô hình tính toán trước khi áp dụng ký hiệu.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, nơi người học xây nền tảng toán học để phân tích tăng trưởng thuật toán và lập luận về tính đúng đắn bằng hàm, bất đẳng thức và ký hiệu tiệm cận.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phát biểu định nghĩa hình thức của \(O(g(n))\).
- Giải thích vai trò của hằng số c và ngưỡng \(n_0\).
- Chứng minh một hàm thuộc một lớp Big-O bằng bất đẳng thức.
- Nhận biết cận trên chặt hay lỏng và hiểu Big-O không nhất thiết là cận tốt nhất.
- Rút gọn đa thức và biểu thức thường gặp về lớp tăng trưởng phù hợp.
- Dùng các quy tắc tổng, tích và so sánh hàm để suy ra cận Big-O.
- Phân tích vòng lặp đơn, lồng nhau, tăng/giảm theo hệ số và các đoạn lệnh nối tiếp.
- Phân biệt Big-O với \(\Omega\), \(\Theta\) và các trường hợp tốt nhất, trung bình, xấu nhất.
- Tránh các kết luận sai khi dùng Big-O để mô tả hiệu năng chương trình.

## 1. Vì sao cần ký hiệu tăng trưởng?

Giả sử hai thuật toán giải cùng một bài toán. Với đầu vào nhỏ, thuật toán A thực hiện khoảng \(100n\) phép toán, còn thuật toán B thực hiện khoảng \(n^2\) phép toán. Khi n nhỏ, hằng số 100 có thể khiến A tốn nhiều thao tác hơn B. Nhưng khi n tăng đủ lớn, số hạng bậc hai sẽ vượt xa số hạng tuyến tính.

Phân tích tiệm cận tập trung vào xu hướng khi n tiến đến vô hạn. Ta thường bỏ qua:

- Hệ số hằng số nhân trước hàm.
- Các số hạng có tốc độ tăng thấp hơn trong tổng.
- Một số giá trị đầu vào nhỏ, miễn là có thể chọn một ngưỡng \(n_0\) đủ lớn.

Ta giữ lại đặc điểm chi phối tốc độ tăng dài hạn. Chẳng hạn:

\[
7n^2+4n+20
\]

có số hạng bậc hai chi phối khi n lớn, nên thuộc \(O(n^2)\).

### 1.1. Hàm chi phí theo kích thước đầu vào

Ký hiệu n thường biểu diễn kích thước đầu vào, ví dụ:

- Số phần tử trong một mảng.
- Số đỉnh hoặc số cạnh của đồ thị.
- Số ký tự của chuỗi.
- Số bit dùng để biểu diễn một số nguyên.
- Số bản ghi cần xử lý.

Hàm \(T(n)\) có thể biểu diễn số phép toán cơ bản, số bước thực thi hoặc một đại lượng chi phí khác. Khi dùng Big-O, cần nói rõ T(n) đang đo đại lượng nào và n biểu diễn điều gì.

Ví dụ, nếu thuật toán duyệt mảng n phần tử một lần và mỗi phần tử cần số phép toán hằng số, ta có thể mô hình hóa:

\[
T(n)=an+b
\]

với a, b là các hằng số không âm. Khi n lớn, phần tuyến tính chi phối.

### 1.2. Cận trên tiệm cận

Nói \(T(n)\) thuộc \(O(g(n))\) có nghĩa là tồn tại một hằng số c để:

\[
T(n)\leq c\,g(n)
\]

với mọi n đủ lớn. Hàm g là một cận trên theo tốc độ tăng, sau khi cho phép nhân với hằng số.

Ví dụ, \(n\) thuộc \(O(n^2)\) với n đủ lớn, dù \(O(n)\) là một cận chặt hơn. Vì vậy, một phát biểu Big-O có thể đúng nhưng chưa hữu ích nếu chọn cận quá lỏng.

## 2. Định nghĩa hình thức của Big-O

Cho hai hàm \(f(n)\) và \(g(n)\) không âm từ một ngưỡng nào đó trở đi, trong đó \(g(n)>0\) khi n đủ lớn. Ta nói:

\[
\boxed{f(n)\in O(g(n))}
\]

nếu tồn tại các hằng số thực \(c>0\) và số nguyên \(n_0\) sao cho:

\[
\boxed{0\leq f(n)\leq c\,g(n)
\quad\text{với mọi }n\geq n_0}
\]

Đây là định nghĩa chính xác của cận trên tiệm cận.

### 2.1. Vai trò của c

Hằng số c cho phép hàm f lớn hơn g một hệ số cố định. Big-O không yêu cầu \(f(n)\leq g(n)\), mà chỉ yêu cầu f bị chặn bởi \(c g(n)\) sau một ngưỡng.

Ví dụ:

\[
f(n)=8n+12,\qquad g(n)=n
\]

Với \(n\geq1\):

\[
8n+12\leq8n+12n=20n
\]

Do đó có thể chọn c = 20.

### 2.2. Vai trò của \(n_0\)

Ngưỡng \(n_0\) cho phép bỏ qua một số hữu hạn kích thước đầu vào nhỏ. Bất đẳng thức chỉ cần đúng với mọi \(n\geq n_0\).

Ví dụ:

\[
f(n)=n^2-10n+20
\]

Ở một số giá trị n nhỏ, biểu thức có thể âm hoặc chưa được chặn theo cách ta muốn. Nhưng khi n đủ lớn, ta có thể tìm c và \(n_0\) để thiết lập cận trên. Trong phân tích thuật toán, hàm chi phí thường không âm; định nghĩa tổng quát vẫn nhấn mạnh rằng hành vi hữu hạn ban đầu không quyết định lớp tiệm cận.

### 2.3. Big-O là một tập hàm

Ký hiệu \(O(g(n))\) thực chất biểu diễn tập tất cả các hàm không âm cuối cùng bị chặn bởi một bội hằng số của g:

\[
O(g(n))=
\{f(n)\mid \exists c>0,n_0:
0\leq f(n)\leq c g(n),\ n\geq n_0\}
\]

Vì vậy, cách viết hình thức là:

\[
f(n)\in O(g(n))
\]

Trong tài liệu thuật toán, người ta thường viết ngắn \(f(n)=O(g(n))\). Dấu bằng ở đây là quy ước ký hiệu cho quan hệ thuộc lớp tăng trưởng, không phải đẳng thức hai hàm theo từng giá trị n.

### 2.4. Một cận trên không nhất thiết là cận tốt nhất

Với \(f(n)=n\), các phát biểu sau đều đúng:

\[
n\in O(n),\quad n\in O(n^2),\quad n\in O(n^3)
\]

Nhưng \(O(n)\) mô tả sát tốc độ tăng của f hơn. Khi trình bày độ phức tạp, ta thường chọn cận trên đơn giản và chặt nhất mà mình có thể chứng minh.

Big-O không có nghĩa là “tăng đúng bằng”. Nếu muốn mô tả cận trên và cận dưới cùng bậc, ta dùng ký hiệu \(\Theta\), sẽ được phân biệt ở phần sau.

## 3. Cách chứng minh một hàm thuộc Big-O

Để chứng minh \(f(n)\in O(g(n))\), ta cần đưa ra hai hằng số cụ thể:

- \(c>0\).
- \(n_0\) sao cho bất đẳng thức đúng với mọi \(n\geq n_0\).

Sau đó chứng minh:

\[
0\leq f(n)\leq c\,g(n)
\]

Không cần tìm c nhỏ nhất hoặc \(n_0\) nhỏ nhất. Chỉ cần một cặp giá trị thỏa định nghĩa.

### 3.1. Ví dụ: chứng minh \(3n+7\in O(n)\)

Với mọi \(n\geq1\), ta có \(7\leq7n\). Vì vậy:

\[
3n+7\leq3n+7n=10n
\]

Chọn \(c=10\), \(n_0=1\). Khi đó:

\[
0\leq3n+7\leq10n
\quad\text{với mọi }n\geq1
\]

Do đó:

\[
\boxed{3n+7\in O(n)}
\]

### 3.2. Ví dụ: chứng minh \(5n^2+3n+8\in O(n^2)\)

Với \(n\geq1\):

\[
n\leq n^2,\qquad1\leq n^2
\]

Nhân với các hệ số tương ứng:

\[
3n\leq3n^2,\qquad8\leq8n^2
\]

Cộng các bất đẳng thức:

\[
5n^2+3n+8
\leq5n^2+3n^2+8n^2
=16n^2
\]

Chọn \(c=16\), \(n_0=1\). Vậy:

\[
\boxed{5n^2+3n+8\in O(n^2)}
\]

### 3.3. Ví dụ: chứng minh \(n\log n\in O(n^2)\)

Với \(n\geq2\), ta có \(\log_2 n\leq n\). Nhân hai vế với n không âm:

\[
n\log_2 n\leq n^2
\]

Chọn \(c=1\), \(n_0=2\). Do đó:

\[
n\log n\in O(n^2)
\]

Cơ số logarit cố định không ảnh hưởng đến lớp Big-O vì:

\[
\log_b n=\frac{\log_a n}{\log_a b}
\]

với a, b là các cơ số hợp lệ; hai logarit chỉ khác nhau một hệ số hằng số.

### 3.4. Chứng minh bằng cách chặn từng số hạng

Với đa thức:

\[
f(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_1n+a_0
\]

trong đó các hệ số cố định và k là bậc cao nhất có hệ số khác 0, ta có thể chặn các lũy thừa thấp hơn bởi \(n^k\) khi \(n\geq1\):

\[
n^i\leq n^k\quad\text{nếu }0\leq i\leq k
\]

Với các hệ số không âm, suy ra:

\[
f(n)\leq(a_k+a_{k-1}+\cdots+a_0)n^k
\]

Do đó đa thức thuộc \(O(n^k)\). Nếu hệ số có dấu âm, có thể chặn giá trị tuyệt đối của từng số hạng hoặc chọn ngưỡng đủ lớn để xử lý dấu và tính không âm của hàm chi phí.

### 3.5. Cách trình bày một chứng minh hoàn chỉnh

Một lời giải rõ ràng thường có cấu trúc:

1. Nêu hàm f và hàm cận g.
2. Chọn ngưỡng \(n_0\) thuận tiện.
3. Dùng các bất đẳng thức đúng với \(n\geq n_0\).
4. Chọn một hằng số c đủ lớn.
5. Kết luận theo định nghĩa Big-O.

Ví dụ, chỉ viết “bỏ hằng số và lấy bậc cao nhất” là trực giác rút gọn, chưa phải chứng minh hình thức. Khi đề bài yêu cầu chứng minh, hãy nêu bất đẳng thức và các hằng số.

## 4. Các quy tắc đại số của Big-O

Các quy tắc dưới đây giúp suy ra cận của biểu thức phức hợp từ cận của từng thành phần. Giả sử các hàm không âm khi n đủ lớn.

### 4.1. Bỏ hệ số hằng số

Với hằng số \(a>0\):

\[
O(a\,g(n))=O(g(n))
\]

Vì a có thể được gộp vào hằng số c trong định nghĩa. Ví dụ:

\[
O(7n)=O(n)
\]

### 4.2. Quy tắc tổng

Nếu:

\[
f(n)\in O(g(n)),\qquad
h(n)\in O(k(n))
\]

thì:

\[
f(n)+h(n)\in O(g(n)+k(n))
\]

Trong trường hợp thường gặp, nếu g và k không âm thì có thể dùng:

\[
O(g(n))+O(k(n))
\subseteq O(\max(g(n),k(n)))
\]

với cách hiểu \(\max\) theo từng n và các hàm dương đủ lớn.

Đặc biệt:

\[
O(n)+O(n^2)=O(n^2)
\]

vì \(n\leq n^2\) khi \(n\geq1\).

### 4.3. Quy tắc tích

Nếu:

\[
f(n)\in O(g(n)),\qquad
h(n)\in O(k(n))
\]

thì:

\[
f(n)h(n)\in O(g(n)k(n))
\]

Ví dụ:

\[
O(n)\cdot O(\log n)=O(n\log n)
\]

Quy tắc giả định các hàm liên quan không âm hoặc được xét theo trị tuyệt đối khi cần.

### 4.4. Lũy thừa với số mũ cố định

Nếu \(f(n)\in O(g(n))\), với các hàm không âm và số mũ nguyên dương k cố định, thì:

\[
f(n)^k\in O(g(n)^k)
\]

Ví dụ:

\[
(O(n))^3=O(n^3)
\]

### 4.5. Cộng một hằng số

Với hằng số dương b:

\[
O(g(n))+b=O(g(n))
\]

miễn là g không tiến về 0 theo cách khiến hằng số chi phối; trong phân tích độ phức tạp thường xét \(g(n)\geq1\) từ một ngưỡng. Ví dụ:

\[
O(n)+12=O(n)
\]

### 4.6. Quy tắc giá trị lớn nhất

Với các hàm không âm:

\[
f(n)+g(n)\leq2\max(f(n),g(n))
\]

Do đó, tổng của một số hữu hạn hàm có thể được chặn bởi hàm lớn nhất nhân với số hạng cố định. Đây là cơ sở để khi cộng các chi phí, ta thường giữ lại tốc độ tăng lớn nhất.

## 5. Các lớp tăng trưởng thường gặp

Khi phân tích thuật toán, một số lớp hàm xuất hiện thường xuyên. Bảng sau sắp xếp các tốc độ tăng phổ biến từ chậm đến nhanh, với n đủ lớn:

| Lớp | Ví dụ hàm | Diễn giải |
|---|---|---|
| Hằng số | \(1\) | Không phụ thuộc n |
| Logarit | \(\log n\) | Tăng rất chậm |
| Tuyến tính | \(n\) | Tăng tỷ lệ với kích thước |
| Tuyến tính nhân log | \(n\log n\) | Thường gặp trong sắp xếp hiệu quả |
| Bậc hai | \(n^2\) | Thường gặp ở hai vòng lặp lồng nhau |
| Bậc ba | \(n^3\) | Có thể gặp ở ba vòng lặp lồng nhau |
| Hàm mũ | \(2^n\) | Tăng rất nhanh |
| Giai thừa | \(n!\) | Tăng nhanh hơn hàm mũ cơ số cố định |

Quan hệ tăng trưởng tiệm cận thường dùng:

\[
1\prec\log n\prec n\prec n\log n
\prec n^2\prec n^3\prec2^n\prec n!
\]

Ký hiệu \(\prec\) ở đây biểu thị hàm bên trái tăng chậm hơn hàm bên phải theo nghĩa tiệm cận, không phải một phép so sánh tại mọi n nhỏ.

### 5.1. Hằng số: \(O(1)\)

Một thuật toán có số phép toán không đổi khi n tăng được gọi là có thời gian hằng số:

\[
T(n)=7
\]

Do đó \(T(n)\in O(1)\).

Ví dụ: truy cập một phần tử mảng bằng chỉ số trong mô hình mảng truy cập ngẫu nhiên, nếu giả định thao tác đọc một ô có chi phí hằng số.

### 5.2. Logarit: \(O(\log n)\)

Nếu mỗi bước làm giảm kích thước bài toán theo một tỷ lệ cố định, số bước thường tỷ lệ với logarit của n.

Ví dụ, tìm kiếm nhị phân trên mảng đã sắp xếp loại bỏ một nửa vùng tìm kiếm sau mỗi lần so sánh. Sau k bước, vùng còn lại có kích thước xấp xỉ:

\[
\frac{n}{2^k}
\]

Khi vùng còn tối đa một phần tử:

\[
\frac{n}{2^k}\leq1
\quad\Longrightarrow\quad
k\geq\log_2 n
\]

Vì vậy số bước là \(O(\log n)\).

### 5.3. Tuyến tính: \(O(n)\)

Nếu thuật toán xử lý mỗi phần tử một số lần cố định, tổng số thao tác tỷ lệ với n:

\[
T(n)=an+b
\]

với a, b cố định. Bỏ các hằng số và số hạng bậc thấp, ta có \(T(n)\in O(n)\).

Ví dụ: tính tổng các phần tử trong một mảng bằng một lượt duyệt.

### 5.4. Tuyến tính nhân log: \(O(n\log n)\)

Một số thuật toán chia dữ liệu thành nhiều phần và thực hiện tổng công việc tuyến tính ở mỗi tầng, trong khi số tầng là logarit. Tổng chi phí có dạng:

\[
T(n)\approx n\cdot\log n
\]

Đây là lớp tăng trưởng thường gặp ở các thuật toán sắp xếp như merge sort và heap sort trong mô hình chuẩn.

### 5.5. Đa thức: \(O(n^k)\)

Với k là hằng số không âm, hàm \(n^k\) là đa thức theo n. Một thuật toán có chi phí \(O(n^k)\) được gọi là có thời gian đa thức theo kích thước đầu vào.

Ví dụ, ba vòng lặp lồng nhau, mỗi vòng chạy n lần, có thể tạo ra \(n^3\) tổ hợp thao tác. Tuy nhiên, cần đọc đúng phạm vi vòng lặp: ba vòng nối tiếp thường tạo tổng tuyến tính, còn ba vòng lồng nhau mới có thể tạo tích \(n^3\).

### 5.6. Hàm mũ: \(O(c^n)\)

Với hằng số \(c>1\), hàm \(c^n\) tăng theo cấp số nhân. Một thuật toán thử mọi chuỗi bit độ dài n có \(2^n\) ứng viên, nên riêng số ứng viên đã là hàm mũ.

Hàm mũ cơ số lớn hơn 1 tăng nhanh hơn mọi đa thức có bậc cố định khi n đủ lớn. Vì vậy, thuật toán vét cạn trên không gian \(2^n\) thường chỉ phù hợp với n nhỏ hoặc khi có thêm kỹ thuật cắt tỉa.

### 5.7. Giai thừa: \(O(n!)\)

Nếu thuật toán xét mọi hoán vị của n phần tử, số trường hợp là:

\[
n!=n(n-1)\cdots2\cdot1
\]

Do đó, thuật toán duyệt toàn bộ hoán vị có ít nhất \(n!\) ứng viên. Giai thừa tăng nhanh hơn \(c^n\) với mọi cơ số c cố định khi n đủ lớn.

## 6. Bỏ số hạng bậc thấp và hệ số hằng

Một nguyên tắc thực hành là giữ lại số hạng tăng nhanh nhất trong tổng hữu hạn các số hạng có tốc độ tăng khác nhau.

Ví dụ:

\[
T(n)=4n^3+12n^2+9n+100
\]

Khi \(n\geq1\):

\[
n^2\leq n^3,\quad n\leq n^3,\quad1\leq n^3
\]

Do đó:

\[
T(n)\leq(4+12+9+100)n^3=125n^3
\]

Suy ra:

\[
T(n)\in O(n^3)
\]

Hệ số 4, 12, 9, 100 không làm thay đổi lớp tăng trưởng. Số hạng \(n^2\), n và hằng số cũng bị chặn bởi một bội của \(n^3\).

### 6.1. Không được bỏ số hạng lớn nhất theo hệ số

Xét:

\[
T(n)=1000n+2n^2
\]

Mặc dù hệ số của n lớn hơn nhiều hệ số của \(n^2\), khi n đủ lớn thì \(2n^2\) chi phối \(1000n\). Ta có:

\[
T(n)\in O(n^2)
\]

Thứ tự bậc của hàm quan trọng hơn hệ số cố định khi phân tích tiệm cận.

### 6.2. Một hàm có thể thuộc nhiều lớp Big-O

Vì \(n\leq n^2\leq2^n\) khi n đủ lớn, ta có:

\[
O(n)\subseteq O(n^2)\subseteq O(2^n)
\]

Theo nghĩa tập hàm, mọi hàm bị chặn bởi một bội của n cũng bị chặn bởi một bội của \(n^2\) sau một ngưỡng. Khi báo cáo thuật toán, chọn lớp quá rộng có thể làm mất thông tin so sánh.

## 7. Phân tích Big-O của vòng lặp

Để phân tích một đoạn mã, hãy đếm số lần thao tác cơ bản được thực hiện theo n. Sau đó rút gọn hàm đếm về lớp tăng trưởng.

### 7.1. Một vòng lặp tuyến tính

~~~text
for i = 0 to n - 1:
    process(A[i])
~~~

Thân vòng lặp chạy n lần. Nếu thao tác process có chi phí hằng số, ta có:

\[
T(n)=an+b
\]

với a, b cố định. Do đó:

\[
T(n)\in O(n)
\]

### 7.2. Hai vòng lặp lồng nhau

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        process(i, j)
~~~

Với mỗi giá trị i, vòng j chạy n lần. Vòng i có n giá trị, nên thân trong chạy:

\[
n\cdot n=n^2
\]

lần. Nếu mỗi lần xử lý tốn hằng số:

\[
T(n)\in O(n^2)
\]

### 7.3. Hai vòng lặp nối tiếp

~~~text
for i = 0 to n - 1:
    process(i)

for j = 0 to n - 1:
    process(j)
~~~

Vòng thứ nhất chạy n lần, vòng thứ hai cũng chạy n lần. Tổng là:

\[
T(n)=an+bn+c
\]

với a, b, c cố định. Vì vậy:

\[
T(n)\in O(n)
\]

Hai vòng lặp nối tiếp không tự động tạo \(O(n^2)\). Chỉ khi số lần thực thi của một vòng phụ thuộc vào số lần của vòng kia theo dạng lồng nhau thì số phép toán mới có thể là tích.

### 7.4. Vòng lặp nhân đôi chỉ số

~~~text
i = 1
while i < n:
    process(i)
    i = i * 2
~~~

Sau k vòng, i có giá trị \(2^k\). Vòng dừng khi \(2^k\geq n\), nên:

\[
k\geq\log_2 n
\]

Số vòng là \(O(\log n)\).

### 7.5. Vòng lặp chia đôi chỉ số

~~~text
i = n
while i > 1:
    process(i)
    i = floor(i / 2)
~~~

Mỗi vòng làm i giảm xấp xỉ một nửa. Số lần chia đôi để đi từ n xuống 1 là \(O(\log n)\).

### 7.6. Vòng lặp lồng nhau với giới hạn phụ thuộc

~~~text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
~~~

Số lần thân trong chạy là:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

Suy ra:

\[
T(n)\in O(n^2)
\]

Đếm theo tổng giúp xử lý các vòng lặp mà giới hạn vòng trong phụ thuộc vào chỉ số vòng ngoài.

## 8. Big-O, Omega và Theta

Big-O mô tả cận trên tiệm cận. Hai ký hiệu thường đi cùng là Omega và Theta.

### 8.1. Ký hiệu Omega: cận dưới

Ta nói:

\[
f(n)\in\Omega(g(n))
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\leq c\,g(n)\leq f(n)
\quad\text{với mọi }n\geq n_0
\]

Omega cho biết f tăng ít nhất nhanh bằng một bội hằng số của g từ một ngưỡng trở đi.

### 8.2. Ký hiệu Theta: cận chặt

Ta nói:

\[
f(n)\in\Theta(g(n))
\]

nếu tồn tại các hằng số \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\]

với mọi \(n\geq n_0\).

Tương đương, f vừa thuộc \(O(g(n))\), vừa thuộc \(\Omega(g(n))\). Theta mô tả cùng bậc tăng trưởng ở cả cận trên và cận dưới.

### 8.3. Ví dụ phân biệt

Với:

\[
f(n)=4n^2+3n+1
\]

ta có:

\[
f(n)\in O(n^2),\qquad
f(n)\in\Omega(n^2)
\]

Do đó:

\[
f(n)\in\Theta(n^2)
\]

Nhưng \(f(n)\in O(n^3)\) cũng đúng. Phát biểu \(O(n^3)\) chỉ là cận trên lỏng; nó không cho biết bậc tăng trưởng sát của f.

### 8.4. Bảng so sánh

| Ký hiệu | Loại cận | Điều kiện trực giác |
|---|---|---|
| \(O(g(n))\) | Cận trên | f không vượt quá một bội của g |
| \(\Omega(g(n))\) | Cận dưới | f không nhỏ hơn một bội của g |
| \(\Theta(g(n))\) | Cận chặt | f nằm giữa hai bội dương của g |

Không nên dùng ba ký hiệu thay thế nhau. Một bài toán có thể yêu cầu chứng minh cận trên O, cận dưới Omega hoặc cận chặt Theta.

## 9. Trường hợp tốt nhất, trung bình và xấu nhất

Big-O mô tả một hàm chi phí đã được xác định. Nó không tự quyết định hàm đó là trường hợp tốt nhất, trung bình hay xấu nhất.

Với một thuật toán, thời gian chạy có thể phụ thuộc cả kích thước n lẫn nội dung cụ thể của đầu vào. Ta có thể định nghĩa:

- \(T_{\mathrm{best}}(n)\): chi phí nhỏ nhất trong các đầu vào kích thước n.
- \(T_{\mathrm{worst}}(n)\): chi phí lớn nhất trong các đầu vào kích thước n.
- \(T_{\mathrm{avg}}(n)\): chi phí kỳ vọng theo một phân phối đầu vào được nêu rõ.

Sau đó mới dùng Big-O để mô tả từng hàm.

### 9.1. Ví dụ tìm kiếm tuyến tính

Tìm một giá trị x trong mảng n phần tử bằng cách duyệt từ đầu:

~~~text
linearSearch(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Nếu x nằm ở vị trí đầu, thuật toán chỉ cần một lần so sánh. Nếu x ở cuối hoặc không xuất hiện, thuật toán có thể cần n lần so sánh.

Vì vậy:

\[
T_{\mathrm{best}}(n)\in O(1)
\]

và:

\[
T_{\mathrm{worst}}(n)\in O(n)
\]

Để phân tích trung bình, cần giả định phân phối vị trí của x và xác suất x không xuất hiện. Không thể suy ra một kết quả trung bình duy nhất nếu chưa nêu giả định.

### 9.2. Cận xấu nhất thường dùng để bảo đảm

Khi cần bảo đảm thuật toán không vượt quá một mức chi phí cho mọi đầu vào kích thước n, người ta thường phân tích trường hợp xấu nhất. Nhưng một số bài toán cần kỳ vọng trung bình, hoặc cần cận tốt nhất để nghiên cứu hành vi đặc biệt.

Khi viết kết quả, nên nêu rõ: “thời gian xấu nhất là \(O(n)\)” hoặc “thời gian trung bình là \(O(n)\)” nếu đó là hàm đang được phân tích.

## 10. Phân tích một số đoạn mã hoàn chỉnh

### 10.1. Một lượt duyệt và một vòng lồng nhau

~~~text
countPairs(A):
    count = 0
    for i = 0 to n - 1:
        for j = i + 1 to n - 1:
            if A[i] != A[j]:
                count = count + 1
    return count
~~~

Số cặp chỉ số được xét là:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2
\]

Mỗi cặp cần số thao tác hằng số. Do đó:

\[
T(n)\in O(n^2)
\]

### 10.2. Vòng lặp logarit bên trong vòng tuyến tính

~~~text
for i = 1 to n:
    j = 1
    while j < n:
        process(i, j)
        j = j * 2
~~~

Vòng ngoài chạy n lần. Mỗi lần, j tăng gấp đôi nên vòng trong chạy \(O(\log n)\) lần. Tổng số lần thực hiện thân trong là:

\[
n\cdot O(\log n)=O(n\log n)
\]

### 10.3. Vòng lặp tăng theo n nhưng có bước nhảy cố định

~~~text
for i = 0 to n - 1 step 3:
    process(i)
~~~

Vòng lặp chạy xấp xỉ \(n/3\) lần. Vì 1/3 là hệ số hằng:

\[
T(n)\in O(n)
\]

### 10.4. Vòng lặp giảm theo bước cố định

~~~text
i = n
while i > 0:
    process(i)
    i = i - 3
~~~

Mỗi lần lặp giảm i đi 3. Số vòng xấp xỉ n/3, nên độ phức tạp là \(O(n)\).

### 10.5. Vòng lặp phụ thuộc điều kiện dừng

~~~text
i = 1
while i * i < n:
    process(i)
    i = i + 1
~~~

Điều kiện dừng xảy ra khi i đạt khoảng \(\sqrt n\). Vì vậy số lần lặp là \(O(\sqrt n)\).

Khi phân tích vòng lặp, không chỉ nhìn cách cập nhật biến. Cần giải bất đẳng thức mô tả điều kiện dừng để suy ra số vòng theo n.

## 11. Những lỗi thường gặp

**Hiểu Big-O là thời gian chạy chính xác.** \(O(n)\) không có nghĩa chương trình chạy đúng n giây hoặc đúng n phép toán. Nó chỉ mô tả một cận trên tiệm cận của hàm chi phí đã chọn.

**Cho rằng Big-O luôn là cận chặt nhất.** Nếu f thuộc \(O(n)\), f cũng có thể thuộc \(O(n^2)\). Cận \(O(n^2)\) đúng nhưng có thể quá lỏng.

**Bỏ qua c và \(n_0\) khi chứng minh.** Định nghĩa yêu cầu tồn tại một hằng số c dương và một ngưỡng \(n_0\). Khi đề bài yêu cầu chứng minh, cần chỉ ra chúng hoặc lập luận đủ rõ để xác định.

**Nhầm Big-O với trường hợp xấu nhất.** Big-O là loại cận; tốt nhất, trung bình và xấu nhất là cách chọn hàm chi phí theo đầu vào. Có thể dùng Big-O cho bất kỳ hàm nào trong ba loại đó.

**Cộng độ phức tạp của vòng lặp lồng nhau thay vì nhân số lần lặp.** Nếu vòng ngoài chạy n lần và mỗi lượt vòng trong chạy n lần, thân trong chạy \(n^2\) lần.

**Nhân độ phức tạp của các vòng lặp nối tiếp.** Hai vòng độc lập chạy nối tiếp, mỗi vòng n lần, tạo tổng \(2n\), tức \(O(n)\), không phải \(O(n^2)\).

**Bỏ qua giới hạn phụ thuộc của vòng trong.** Với vòng trong chạy i lần ở lượt i, cần tính tổng \(1+2+\cdots+n\), không thể chỉ nhìn vòng ngoài.

**Giữ hệ số lớn và bỏ bậc cao hơn.** Trong \(1000n+2n^2\), số hạng \(n^2\) chi phối khi n đủ lớn dù hệ số nhỏ hơn.

**Không xác định kích thước đầu vào.** Nếu n là số phần tử nhưng thuật toán xử lý số nguyên có độ dài bit lớn, chi phí phép toán số học có thể không còn là hằng số theo n. Phải chọn biến kích thước đúng với mô hình.

**Bỏ qua giả thiết mô hình tính toán.** Phân tích thường giả định phép toán cơ bản hoặc truy cập mảng có chi phí hằng số. Với số nguyên tùy ý lớn, chuỗi dài hoặc thao tác I/O, cần mô hình chi phí phù hợp.

**Dùng cơ số logarit khác nhau như thể làm đổi lớp tăng trưởng.** Với cơ số cố định lớn hơn 1, các logarit chỉ khác nhau một hệ số hằng số, nên cùng lớp Big-O.

**Dùng Big-O cho một hàm chưa xác định.** Trước khi viết \(O(g(n))\), hãy nói rõ đang xét số phép toán, bộ nhớ, số lần truy cập, thời gian hay đại lượng nào.

## 12. Quy trình phân tích cận trên tiệm cận

Khi phân tích một hàm hoặc đoạn mã, hãy làm theo các bước:

1. **Xác định kích thước đầu vào.** Chọn n và mô tả n đo số phần tử, số bit, số đỉnh, số cạnh hay đại lượng nào.
2. **Xác định chi phí cần đo.** Chọn số phép toán, thời gian, bộ nhớ hoặc số lần thực hiện một thao tác cơ bản.
3. **Lập hàm chi phí.** Đếm số lần thực hiện theo n; với nhánh điều kiện, xác định rõ trường hợp đầu vào.
4. **Rút gọn hàm.** Dùng bất đẳng thức để bỏ hệ số hằng và số hạng bậc thấp.
5. **Đề xuất hàm cận g.** Chọn một hàm đơn giản có thể chặn f từ phía trên.
6. **Chứng minh theo định nghĩa.** Chỉ ra c và \(n_0\) sao cho \(0\leq f(n)\leq c g(n)\) với mọi n đủ lớn.
7. **Nêu loại hàm chi phí.** Ghi rõ đang phân tích trường hợp tốt nhất, trung bình hay xấu nhất; đây là lựa chọn hàm chi phí, độc lập với việc dùng cận O, Omega hay Theta.
8. **Kiểm tra độ chặt.** Nếu cần mô tả đúng bậc tăng trưởng, chứng minh thêm cận dưới để kết luận Theta.

## 13. Bài tập tự kiểm tra

### Bài 1: Chứng minh cận tuyến tính

Chứng minh \(7n+9\in O(n)\).

**Đáp án:** Với \(n\geq1\), \(9\leq9n\), nên \(7n+9\leq16n\). Chọn \(c=16\), \(n_0=1\).

### Bài 2: Chứng minh cận bậc hai

Chứng minh \(2n^2+5n+4\in O(n^2)\).

**Đáp án:** Với \(n\geq1\), \(n\leq n^2\) và \(1\leq n^2\). Suy ra:

\[
2n^2+5n+4\leq2n^2+5n^2+4n^2=11n^2
\]

Chọn \(c=11\), \(n_0=1\).

### Bài 3: Chọn cận phù hợp

Hàm \(f(n)=6n^3+20n^2+100\) thuộc lớp Big-O nào trong các lựa chọn \(O(n)\), \(O(n^2)\), \(O(n^3)\)?

**Đáp án:** \(O(n^3)\) là cận phù hợp nhất trong các lựa chọn. Vì \(n^2\leq n^3\) và \(1\leq n^3\) với \(n\geq1\), ta có \(f(n)\leq126n^3\).

### Bài 4: Hai vòng lặp nối tiếp

Một chương trình có hai vòng lặp nối tiếp, mỗi vòng chạy n lần và thân vòng có chi phí hằng số. Độ phức tạp là gì?

**Đáp án:** Tổng số lượt là \(n+n=2n\), nên \(O(n)\).

### Bài 5: Vòng lặp lồng nhau

Một chương trình có hai vòng lặp lồng nhau, mỗi vòng chạy n lần. Thân trong có chi phí hằng số. Độ phức tạp là gì?

**Đáp án:** Thân trong chạy \(n\cdot n=n^2\) lần, nên \(O(n^2)\).

### Bài 6: Vòng lặp nhân đôi

Một biến bắt đầu từ 1 và được nhân đôi sau mỗi vòng cho đến khi đạt hoặc vượt n. Số vòng lặp thuộc lớp nào?

**Đáp án:** Sau k vòng, biến bằng \(2^k\). Điều kiện dừng cho \(k\geq\log_2 n\), nên số vòng là \(O(\log n)\).

### Bài 7: Phân biệt O và Theta

Với \(f(n)=3n+2\), hãy cho một cận O và một kết luận Theta phù hợp.

**Đáp án:** \(f(n)\in O(n)\). Đồng thời, với \(n\geq1\), \(3n\leq3n+2\leq5n\), nên \(f(n)\in\Theta(n)\).

### Bài 8: Phân tích trường hợp

Tìm kiếm tuyến tính trên mảng n phần tử có thể dừng ngay ở phần tử đầu hoặc phải duyệt hết mảng. Cận xấu nhất và tốt nhất là gì?

**Đáp án:** Tốt nhất \(O(1)\); xấu nhất \(O(n)\). Cận trung bình cần thêm giả thiết về phân phối vị trí phần tử cần tìm.

### Bài 9: Vòng lặp giới hạn theo căn bậc hai

Một biến i bắt đầu từ 1, tăng 1 sau mỗi vòng và lặp khi \(i^2<n\). Số vòng có cận Big-O nào?

**Đáp án:** Vòng lặp dừng khi i đạt khoảng \(\sqrt n\), nên số vòng là \(O(\sqrt n)\).

## Kết luận

Ký hiệu O lớn mô tả cận trên tiệm cận của một hàm chi phí: tồn tại hằng số c dương và ngưỡng \(n_0\) sao cho \(f(n)\leq c g(n)\) với mọi n đủ lớn. Để chứng minh, cần thiết lập bất đẳng thức và chỉ ra các hằng số; trong thực hành, ta thường bỏ hệ số hằng và các số hạng bậc thấp để giữ lại tốc độ tăng chi phối. Big-O khác với Omega là cận dưới và Theta là cận chặt; bản thân Big-O cũng không xác định thuật toán đang được phân tích ở trường hợp tốt nhất, trung bình hay xấu nhất. Khi áp dụng vào mã, cần xác định kích thước đầu vào, mô hình chi phí, số lần lặp và cách kết hợp các đoạn lệnh trước khi kết luận.

