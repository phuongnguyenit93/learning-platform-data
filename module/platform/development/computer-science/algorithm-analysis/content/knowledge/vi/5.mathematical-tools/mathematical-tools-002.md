# Đổi cơ số logarit và điều kiện để bỏ hằng số

Trong phân tích thuật toán, logarit xuất hiện khi kích thước bài toán giảm theo một tỉ lệ cố định, khi ta chia dữ liệu thành nhiều nhóm hoặc khi đếm số mức của một cây phân nhánh. Các biểu thức có thể dùng cơ số 2, 10 hoặc \(e\), nhưng trong phân tích tiệm cận, đổi giữa những cơ số cố định lớn hơn 1 chỉ làm thay đổi một hệ số nhân. Tương tự, ta thường bỏ hệ số hằng và các số hạng bậc thấp hơn khi xác định lớp tăng trưởng. Những phép rút gọn này có cơ sở toán học và có điều kiện cụ thể; nếu bỏ qua điều kiện, ta có thể kết luận sai về độ phức tạp.

Bài học này thuộc chương **Công cụ toán** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào hai thao tác toán học được dùng thường xuyên trong các phân tích đó: đổi cơ số logarit và loại bỏ những thành phần không quyết định tốc độ tăng trưởng.

## 1. Logarit trong phân tích thuật toán

Với cơ số \(b>0\), \(b\ne 1\), logarit \(\log_b x\) là số mũ cần đặt cho \(b\) để thu được \(x\):

\[
\log_b x=y \quad\Longleftrightarrow\quad b^y=x.
\]

Trong phân tích thuật toán, ta thường dùng cơ số \(b>1\), bởi logarit khi đó tăng theo \(x\) trên miền \(x>0\). Cơ số thường gặp là:

- \(\log_2 n\): logarit cơ số 2, tự nhiên khi chia đôi dữ liệu hoặc xét cây nhị phân.
- \(\log_{10} n\): logarit cơ số 10, đôi khi thuận tiện khi diễn giải số chữ số thập phân.
- \(\ln n=\log_e n\): logarit tự nhiên, thường xuất hiện trong giải tích và các giới hạn.

Trong ký pháp tiệm cận, nếu cơ số là một hằng số cố định lớn hơn 1, ta thường viết \(\log n\) mà không ghi cơ số. Điều này không có nghĩa mọi logarit đều bằng nhau; chúng chỉ khác nhau bởi một hệ số hằng số, và hệ số đó không làm thay đổi lớp \(\Theta\).

Logarit thường xuất hiện trong các thuật toán như tìm kiếm nhị phân, duyệt theo chiều cao của cây cân bằng, chia đôi bài toán đệ quy và các vòng lặp nhân hoặc chia biến đếm theo một tỉ lệ cố định.

## 2. Công thức đổi cơ số logarit

Với các cơ số \(a,b>0\), \(a\ne1\), \(b\ne1\), và \(x>0\), công thức đổi cơ số là:

\[
\boxed{\log_a x=\frac{\log_b x}{\log_b a}}.
\]

Đặc biệt, ta có:

\[
\log_a x=\frac{\ln x}{\ln a}
=\frac{\log_2 x}{\log_2 a}.
\]

### 2.1. Chứng minh công thức

Đặt \(y=\log_a x\). Theo định nghĩa:

\[
a^y=x.
\]

Lấy logarit cơ số \(b\) ở hai vế:

\[
\log_b(a^y)=\log_b x.
\]

Dùng quy tắc logarit của lũy thừa:

\[
y\log_b a=\log_b x.
\]

Vì \(a\ne1\) và \(b>0,b\ne1\), ta có \(\log_b a\ne0\). Chia hai vế cho \(\log_b a\):

\[
y=\frac{\log_b x}{\log_b a}.
\]

Thay \(y=\log_a x\), ta được công thức đổi cơ số.

### 2.2. Ví dụ tính toán

Ta có:

\[
\log_4 64=\frac{\log_2 64}{\log_2 4}
=\frac{6}{2}=3,
\]

vì \(4^3=64\).

Tương tự:

\[
\log_{10} 1000
=\frac{\ln 1000}{\ln 10}=3.
\]

Khi đổi cơ số trong biểu thức thuật toán, điều quan trọng là nhận ra mẫu số \(\log_b a\) chỉ là một số cố định nếu \(a\) và \(b\) là các cơ số cố định.

## 3. Vì sao cơ số cố định không ảnh hưởng đến lớp tăng trưởng?

Chọn một cơ số \(b>1\) cố định. Theo công thức đổi cơ số:

\[
\log_a n=\frac{1}{\log_b a}\log_b n.
\]

Đặt:

\[
c=\frac{1}{\log_b a}.
\]

Vì \(a,b\) là các hằng số dương khác 1 và đều lớn hơn 1, \(c\) là một hằng số dương. Do đó:

\[
\log_a n=c\log_b n.
\]

Theo định nghĩa ký pháp \(\Theta\), hai hàm dương có thể bị chặn trên và dưới bởi các bội hằng số của nhau thì thuộc cùng lớp tăng trưởng. Vì thế:

\[
\boxed{\log_a n=\Theta(\log_b n)}
\]

với mọi cơ số cố định \(a,b>1\).

Ta cũng có thể viết đơn giản:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

Ví dụ, tìm kiếm nhị phân có khoảng \(\log_2 n\) bước chia đôi. Nếu chuyển sang logarit tự nhiên, số bước được biểu diễn bằng \(\ln n/\ln2\). Hệ số \(1/\ln2\) không phụ thuộc \(n\), nên độ phức tạp vẫn là \(\Theta(\log n)\).

### 3.1. Cơ số phải là hằng số độc lập với đầu vào

Điều kiện “cơ số cố định” rất quan trọng. Nếu cơ số thay đổi theo \(n\), hệ số đổi cơ số cũng có thể thay đổi theo \(n\), nên không thể tự động bỏ nó.

Ví dụ:

\[
\log_n n=1,
\qquad
\log_2 n=\Theta(\log n).
\]

Hai biểu thức này không cùng lớp tăng trưởng. Cơ số thứ nhất là \(n\), không phải một hằng số cố định.

Một ví dụ khác:

\[
\log_{n^2}n=\frac{1}{2},
\]

với \(n>1\). Trong khi đó \(\log_2 n\) tăng không giới hạn. Vì vậy, không được nói “logarit luôn có thể bỏ cơ số” nếu cơ số phụ thuộc kích thước đầu vào.

## 4. Các quy tắc logarit thường dùng

Với \(x,y>0\), cơ số \(a>0\), \(a\ne1\), ta có:

**Logarit của tích**

\[
\log_a(xy)=\log_a x+\log_a y.
\]

**Logarit của thương**

\[
\log_a\left(\frac{x}{y}\right)=\log_a x-\log_a y.
\]

**Logarit của lũy thừa**

\[
\log_a(x^r)=r\log_a x.
\]

**Logarit của 1**

\[
\log_a 1=0.
\]

**Logarit của chính cơ số**

\[
\log_a a=1.
\]

Các quy tắc này giúp rút gọn biểu thức xuất hiện khi đếm vòng lặp, giải hệ thức truy hồi và so sánh tốc độ tăng trưởng.

### 4.1. Ví dụ rút gọn

Với \(n>0\):

\[
\log_2(8n^3)
=\log_2 8+\log_2(n^3)
=3+3\log_2 n.
\]

Vì số hạng 3 là hằng số và hệ số 3 là hằng số dương:

\[
3+3\log_2 n=\Theta(\log n).
\]

Tương tự:

\[
\log_2(n^4)=4\log_2 n=\Theta(\log n).
\]

Một lũy thừa cố định của \(n\) bên trong logarit chỉ tạo ra hệ số hằng số bên ngoài logarit.

### 4.2. Không nhầm logarit của tích với tích các logarit

Quy tắc đúng là:

\[
\log(xy)=\log x+\log y,
\]

không phải \(\log x\cdot\log y\).

Chẳng hạn:

\[
\log_2(n^2)=2\log_2 n,
\]

chứ không phải \((\log_2 n)^2\). Hai biểu thức này có tốc độ tăng trưởng khác nhau: \(\log n\) và \((\log n)^2\).

## 5. Khi nào có thể bỏ hệ số hằng?

Ký pháp tiệm cận mô tả tốc độ tăng trưởng khi \(n\) đủ lớn. Hệ số hằng không làm thay đổi lớp \(\Theta\), miễn là hệ số đó là một hằng số hữu hạn và dương.

Giả sử:

\[
T(n)=7n+12.
\]

Với \(n\geq1\):

\[
7n\leq 7n+12\leq 19n.
\]

Do đó tồn tại các hằng số dương \(c_1=7\), \(c_2=19\) và ngưỡng \(n_0=1\) sao cho:

\[
c_1n\leq T(n)\leq c_2n
\]

với mọi \(n\geq n_0\). Theo định nghĩa:

\[
T(n)=\Theta(n).
\]

Ta bỏ hệ số 7 và số hạng 12 khi chỉ cần lớp tăng trưởng. Nhưng nếu đang dự đoán thời gian thực tế hoặc so sánh hai cách cài đặt ở một quy mô cụ thể, các hệ số này vẫn có thể quan trọng.

### 5.1. Hệ số hằng trong \(O\), \(\Omega\) và \(\Theta\)

Ba ký pháp tiệm cận dùng hằng số theo những cách khác nhau:

- \(T(n)=O(g(n))\): tồn tại \(c>0\) và \(n_0\) sao cho \(T(n)\leq c g(n)\) với mọi \(n\geq n_0\).
- \(T(n)=\Omega(g(n))\): tồn tại \(c>0\) và \(n_0\) sao cho \(T(n)\geq c g(n)\) với mọi \(n\geq n_0\).
- \(T(n)=\Theta(g(n))\): tồn tại \(c_1,c_2>0\) và \(n_0\) sao cho \(c_1g(n)\leq T(n)\leq c_2g(n)\) với mọi \(n\geq n_0\).

Các hằng số có thể khác nhau giữa cận trên và cận dưới. Ta không cần tìm chính xác chúng nếu mục tiêu chỉ là xác định lớp tăng trưởng, nhưng phải bảo đảm chúng tồn tại và không phụ thuộc \(n\).

### 5.2. Hệ số có phụ thuộc đầu vào không?

Một biểu thức như \(100n\) có hệ số 100 cố định, nên thuộc \(\Theta(n)\). Nhưng \(n\cdot n\) không phải “hệ số \(n\) nhân với \(n\)” có thể bỏ; hệ số ở đây thay đổi theo đầu vào và tạo thành \(n^2\).

Tương tự, không được bỏ \(\log n\) trong \(n\log n\) với lý do “logarit chỉ là hệ số”. Nó không phải hằng số, vì giá trị của nó tăng theo \(n\).

## 6. Khi nào có thể bỏ số hạng bậc thấp hơn?

Giả sử thời gian chạy là đa thức:

\[
T(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_1n+a_0,
\]

trong đó \(a_k>0\) và các hệ số đều là hằng số. Khi \(n\) tăng lớn, số hạng bậc cao nhất chi phối các số hạng bậc thấp hơn. Ta có:

\[
T(n)=\Theta(n^k).
\]

Ví dụ:

\[
T(n)=4n^3+7n^2+20n+9=\Theta(n^3).
\]

Ta có thể bỏ các số hạng \(7n^2\), \(20n\), \(9\) và hệ số 4 khi chỉ mô tả lớp \(\Theta\).

### 6.1. Chứng minh bằng cách chia cho số hạng lớn nhất

Chia biểu thức cho \(n^k\):

\[
\frac{T(n)}{n^k}
=a_k+\frac{a_{k-1}}{n}+\cdots+\frac{a_1}{n^{k-1}}+\frac{a_0}{n^k}.
\]

Khi \(n\to\infty\), mọi số hạng có mẫu chứa lũy thừa dương của \(n\) đều tiến về 0. Vì vậy:

\[
\lim_{n\to\infty}\frac{T(n)}{n^k}=a_k>0.
\]

Tỉ số tiến đến một hằng số dương, nên \(T(n)\) và \(n^k\) cùng lớp \(\Theta\).

### 6.2. Ví dụ có logarit và hằng số

Xét:

\[
T(n)=5n\log_2 n+20n+100.
\]

Đổi cơ số không làm thay đổi lớp logarit. Với \(n\) đủ lớn, \(n\log n\) tăng nhanh hơn \(n\), còn \(n\) tăng nhanh hơn hằng số. Vì vậy:

\[
T(n)=\Theta(n\log n).
\]

Điều này có thể thấy bằng cách chia cho \(n\log n\):

\[
\frac{T(n)}{n\log_2 n}
=5+\frac{20}{\log_2 n}+\frac{100}{n\log_2 n}
\longrightarrow 5.
\]

Giới hạn là hằng số dương, nên kết luận \(\Theta(n\log n)\) được xác nhận.

### 6.3. Cẩn thận khi số hạng có dấu âm

Quy tắc giữ số hạng bậc cao nhất cần xem xét dấu và miền xác định. Chẳng hạn:

\[
T(n)=n^2-100n.
\]

Với \(n\) đủ lớn, biểu thức dương và có lớp \(\Theta(n^2)\). Tuy nhiên, với kích thước nhỏ, biểu thức có thể âm và không thể trực tiếp xem nó là số thao tác. Trong phân tích thuật toán, hàm chi phí cuối cùng phải không âm; biểu thức đa thức thường là công thức đếm hoặc xấp xỉ hợp lệ trong miền kích thước thích hợp.

Nếu các số hạng bậc cao nhất triệt tiêu do hệ số cộng lại bằng 0, phải tìm số hạng bậc cao nhất còn lại có hệ số khác 0. Không được giữ một số hạng đã triệt tiêu.

## 7. Các quy tắc rút gọn thường gặp

Với \(n\to\infty\), các quy tắc sau rất hữu ích:

| Biểu thức | Lớp tăng trưởng |
|---|---|
| \(c\), với \(c>0\) cố định | \(\Theta(1)\) |
| \(cn+d\), với \(c>0\) cố định | \(\Theta(n)\) |
| \(an^2+bn+c\), với \(a>0\) cố định | \(\Theta(n^2)\) |
| \(c\log_a n\), với \(a>1,c>0\) cố định | \(\Theta(\log n)\) |
| \(\log_a(n^k)\), với \(a>1,k>0\) cố định | \(\Theta(\log n)\) |
| \(n\log_a n\), với \(a>1\) cố định | \(\Theta(n\log n)\) |
| \(n^k+n^{k-1}+\cdots+1\), với \(k\) cố định | \(\Theta(n^k)\) |

Một số quy tắc tổng quát:

1. Nhân một hàm với hằng số dương không đổi lớp \(\Theta\).
2. Cộng một hằng số vào một hàm tăng không bị chặn không đổi lớp \(\Theta\).
3. Với tổng các hàm không âm, số hạng tăng nhanh nhất thường quyết định lớp \(\Theta\).
4. Đổi giữa các cơ số logarit cố định lớn hơn 1 không đổi lớp \(\Theta\).
5. Số mũ cố định bên trong logarit trở thành hệ số nhân bên ngoài logarit.

Những quy tắc này giả định các biểu thức đang xét có miền xác định phù hợp và các hệ số được coi là hằng số độc lập với \(n\).

## 8. So sánh tốc độ tăng trưởng bằng giới hạn

Một cách có hệ thống để xác định hàm nào tăng nhanh hơn là xét tỉ số:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}.
\]

Nếu giới hạn bằng một hằng số dương hữu hạn, hai hàm có cùng lớp \(\Theta\). Nếu giới hạn bằng 0 và các hàm dương từ một ngưỡng trở đi, \(f\) tăng chậm hơn \(g\) theo nghĩa \(f(n)=o(g(n))\). Nếu giới hạn là vô hạn, \(f\) tăng nhanh hơn \(g\).

Ví dụ:

\[
\lim_{n\to\infty}\frac{\log n}{n}=0,
\]

nên \(\log n=o(n)\).

Và:

\[
\lim_{n\to\infty}\frac{n}{n\log n}
=\lim_{n\to\infty}\frac{1}{\log n}=0,
\]

nên \(n=o(n\log n)\).

Trong khi đó:

\[
\lim_{n\to\infty}\frac{\log_a n}{\log_b n}
=\frac{\ln b}{\ln a},
\]

là một hằng số dương hữu hạn khi \(a,b>1\) cố định. Điều này một lần nữa chứng minh các cơ số logarit cố định cho cùng lớp \(\Theta\).

Không phải lúc nào cũng cần dùng giới hạn để phân tích thuật toán. Các quy tắc về hệ số và số hạng bậc thấp thường đủ. Tuy nhiên, tỉ số là công cụ tốt khi so sánh những hàm không dễ rút gọn trực tiếp.

## 9. Làm tròn số lần lặp: floor và ceiling

Trong thuật toán, số vòng lặp phải là số nguyên. Phân tích toán học có thể cho biểu thức logarit không nguyên, nên thường xuất hiện phép lấy sàn \(\lfloor x\rfloor\) hoặc lấy trần \(\lceil x\rceil\).

Với \(n\geq1\), số lần nhân đôi tối thiểu để một biến từ 1 đạt ít nhất \(n\) là:

\[
k=\lceil\log_2 n\rceil.
\]

Vì:

\[
2^k\geq n
\quad\Longleftrightarrow\quad
k\geq\log_2 n.
\]

Số lần chia đôi một phạm vi có \(n\) phần tử cho đến khi còn tối đa một phần tử cũng có cấp tăng trưởng \(\Theta(\log n)\), dù cách cài đặt cụ thể có thể dùng floor hoặc ceiling ở mỗi bước.

Với mọi số thực \(x\):

\[
x-1<\lfloor x\rfloor\leq x
\]

và:

\[
x\leq\lceil x\rceil<x+1.
\]

Do đó, floor và ceiling chỉ làm thay đổi giá trị tối đa một lượng nhỏ hơn 1. Khi \(x\) tăng không bị chặn, chúng không làm thay đổi lớp \(\Theta(x)\). Ví dụ:

\[
\lceil\log_2 n\rceil=\Theta(\log n).
\]

Tuy nhiên, khi cần số vòng lặp chính xác hoặc chứng minh điều kiện dừng, không được xóa floor/ceiling quá sớm. Chúng không ảnh hưởng lớp tiệm cận nhưng vẫn quan trọng với tính đúng đắn của cài đặt.

## 10. Áp dụng trong phân tích vòng lặp

### 10.1. Biến tăng theo cấp số nhân

~~~text
k = 1
while k < n:
    xu_ly()
    k = 2 * k
~~~

Sau \(i\) vòng, \(k=2^i\). Vòng lặp dừng khi \(2^i\geq n\), nên số vòng là \(\lceil\log_2 n\rceil\). Đổi cơ số hoặc bỏ phần làm tròn không đổi lớp:

\[
T(n)=\Theta(\log_2 n)=\Theta(\ln n)=\Theta(\log n).
\]

### 10.2. Biến tăng theo cấp số cộng

~~~text
i = 1
while i < n:
    xu_ly()
    i = i + 1
~~~

Vòng lặp chạy khoảng \(n\) lần, nên \(T(n)=\Theta(n)\). Không thể thay \(n\) bằng \(\log n\) chỉ vì biến có tên hoặc biểu thức liên quan đến một phép toán nào đó; phải giải điều kiện lặp để tìm số lần thực hiện.

### 10.3. Vòng ngoài tuyến tính, vòng trong logarit

~~~text
for i = 1 to n:
    k = 1
    while k < n:
        xu_ly()
        k = 2 * k
~~~

Vòng trong chạy \(\Theta(\log n)\) lần cho mỗi lượt vòng ngoài. Vòng ngoài chạy \(n\) lần. Tổng số lần gọi thân trong là:

\[
T(n)=\Theta(n\log n).
\]

Ở đây, cơ số 2 của logarit có thể đổi thành cơ số cố định khác trong ký pháp \(\Theta\), nhưng không thể bỏ toàn bộ thừa số \(\log n\), vì nó không phải hằng số.

## 11. Áp dụng trong hệ thức truy hồi

Đổi cơ số thường giúp đơn giản hóa số mức của cây đệ quy. Xét:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d.
\]

Ở mỗi mức của cây đệ quy, tổng công việc ngoài các lời gọi con là \(\Theta(n)\). Vì kích thước bài toán giảm một nửa sau mỗi mức, số mức là khoảng \(\log_2 n\). Tổng công việc theo các mức là:

\[
\Theta(n)\cdot\Theta(\log_2 n)
=\Theta(n\log n).
\]

Theo công thức đổi cơ số, \(\log_2 n\) có thể thay bằng \(\ln n\) hoặc \(\log_{10}n\) nếu chỉ mô tả lớp tăng trưởng:

\[
T(n)=\Theta(n\log n).
\]

Trong phép phân tích chi tiết, cơ số 2 vẫn có ý nghĩa vì mỗi bước chia đôi. Khi rút gọn kết quả tiệm cận, cơ số cố định không còn quan trọng.

## 12. Những điều không được bỏ qua

### 12.1. Không bỏ hệ số phụ thuộc \(n\)

Trong:

\[
T(n)=n\cdot\log n,
\]

thừa số \(\log n\) tăng theo \(n\), nên không phải hệ số hằng. Kết quả là \(\Theta(n\log n)\), không phải \(\Theta(n)\).

### 12.2. Không đổi cơ số khi cơ số thay đổi theo \(n\) mà không tính lại

Biểu thức \(\log_n n=1\) khác hoàn toàn \(\log_2 n\). Công thức đổi cơ số vẫn đúng, nhưng hệ số \(1/\log_b n\) lúc này phụ thuộc \(n\), nên không thể bỏ như hằng số.

### 12.3. Không bỏ số hạng lớn nhất nếu hệ số của nó bằng 0

Nếu biểu thức sau rút gọn có hệ số của \(n^k\) bằng 0, phải xét số hạng bậc tiếp theo. Lớp tăng trưởng được quyết định bởi số hạng bậc cao nhất thực sự còn lại với hệ số khác 0.

### 12.4. Không dùng phép rút gọn để thay đổi đặc tả

Ký pháp tiệm cận bỏ qua hệ số và các số hạng thấp hơn, nhưng không bỏ qua yêu cầu của bài toán, chi phí xuất kết quả hay ràng buộc đầu vào. Nếu thuật toán phải xuất \(k\) kết quả, chi phí ít nhất \(\Omega(k)\) vẫn tồn tại, dù một phần chi phí khác có lớp tăng trưởng thấp hơn.

### 12.5. Không suy ra thời gian thực tế chỉ từ lớp \(\Theta\)

Hai thuật toán cùng thuộc \(\Theta(n)\) có thể có hệ số hằng khác nhau rất lớn. Một thuật toán \(100n\) có thể chậm hơn thuật toán \(2n\) trong mọi kích thước thực tế, dù cả hai đều tuyến tính. Phân tích tiệm cận mô tả xu hướng, còn phép đo thực nghiệm giúp đánh giá hằng số, bộ nhớ, I/O và phần cứng.

## 13. Ví dụ tổng hợp: rút gọn biểu thức chi phí

Giả sử phép đếm thao tác của một thuật toán cho kết quả:

\[
T(n)=6n\log_2 n+4n+3\log_{10}n+25.
\]

Ta thực hiện từng bước:

1. Đổi cơ số để thống nhất logarit nếu cần. Vì \(\log_2 n=\Theta(\log_{10}n)\), hai cơ số có cùng lớp tăng trưởng.
2. Hạng \(6n\log_2 n\) có tốc độ tăng nhanh hơn \(4n\), vì tỉ số giữa chúng có thừa số \(\log n\) tăng không giới hạn.
3. Hạng \(n\) tăng nhanh hơn \(\log n\), nên \(3\log_{10}n\) cũng là hạng bậc thấp hơn.
4. Hằng số 25 không quyết định tốc độ tăng khi \(n\) lớn.

Kết luận:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

Một cách kiểm tra là chia toàn bộ biểu thức cho \(n\log_2 n\). Hạng đầu tiến đến 6; các hạng còn lại tiến về 0. Tỉ số tiến đến hằng số dương, xác nhận lớp \(\Theta(n\log n)\).

## 14. Quy trình rút gọn biểu thức trong bài phân tích

Khi có một biểu thức chi phí, hãy thực hiện theo trình tự:

1. **Xác định biến đầu vào:** ghi rõ \(n\) hoặc các tham số độc lập và miền giá trị đang xét.
2. **Kiểm tra cơ số logarit:** bảo đảm cơ số hợp lệ; nếu đổi cơ số, xác định hệ số đổi có thật sự là hằng số hay phụ thuộc đầu vào.
3. **Rút gọn logarit:** dùng các quy tắc tích, thương và lũy thừa để đưa biểu thức về dạng dễ so sánh.
4. **Gom các số hạng:** xác định số hạng tăng nhanh nhất, nhưng kiểm tra hệ số của nó khác 0 và các hàm có dấu phù hợp.
5. **Loại hệ số hằng:** chỉ bỏ những hệ số không phụ thuộc kích thước đầu vào.
6. **Loại số hạng bậc thấp:** chứng minh chúng bị chặn bởi số hạng chi phối từ một ngưỡng đủ lớn.
7. **Chọn ký pháp:** dùng \(O\) cho cận trên, \(\Omega\) cho cận dưới và \(\Theta\) khi có cả hai cận cùng bậc.
8. **Giữ lại thông tin cần cho quyết định thực tế:** nếu so sánh thời gian chạy trên quy mô cụ thể, không loại bỏ hệ số hằng khỏi mô hình đo.

## 15. Tự kiểm tra

**Câu 1.** Viết \(\log_a n\) theo logarit cơ số \(b\).

**Đáp án:** \(\log_a n=\log_b n/\log_b a\), với \(a,b>0\), \(a,b\ne1\) và \(n>0\).

**Câu 2.** Vì sao \(\log_2 n\) và \(\ln n\) có cùng lớp \(\Theta\)?

**Đáp án:** Vì \(\log_2 n=\ln n/\ln2\), trong đó \(1/\ln2\) là hằng số dương không phụ thuộc \(n\).

**Câu 3.** Có thể xem \(\log_n n\) là cùng lớp tăng trưởng với \(\log_2 n\) không?

**Đáp án:** Không. \(\log_n n=1\), còn \(\log_2 n\) tăng không giới hạn. Cơ số \(n\) phụ thuộc kích thước đầu vào nên hệ số đổi cơ số không phải hằng số.

**Câu 4.** Rút gọn \(8n^3+5n^2+20\) theo ký pháp \(\Theta\).

**Đáp án:** \(\Theta(n^3)\), vì số hạng bậc cao nhất có hệ số dương cố định và chi phối các số hạng bậc thấp khi \(n\) đủ lớn.

**Câu 5.** Rút gọn \(\log_2(n^5)+7\log_{10}n+4\).

**Đáp án:** \(\Theta(\log n)\), vì \(\log_2(n^5)=5\log_2 n\), các logarit cơ số cố định có cùng lớp \(\Theta\), và số 4 là hằng số.

**Câu 6.** Vì sao không thể bỏ thừa số \(\log n\) trong \(n\log n\)?

**Đáp án:** Vì \(\log n\) tăng theo \(n\), không phải hằng số. Do đó \(n\log n\) tăng nhanh hơn \(n\) và không thuộc \(\Theta(n)\).

**Câu 7.** Số lần nhân đôi tối thiểu để biến \(k=1\) đạt ít nhất \(n\) là bao nhiêu?

**Đáp án:** \(\lceil\log_2 n\rceil\) với \(n\geq1\). Trong phân tích tiệm cận, số lần này thuộc \(\Theta(\log n)\).

**Câu 8.** Khi nào có thể bỏ hệ số hằng trong một biểu thức thời gian, và khi nào không nên bỏ?

**Đáp án:** Có thể bỏ khi xác định lớp tăng trưởng tiệm cận và hệ số không phụ thuộc đầu vào. Khi dự đoán thời gian thực tế hoặc so sánh hai cách cài đặt ở kích thước hữu hạn, hệ số hằng vẫn có thể quyết định kết quả.

## Kết luận

Đổi cơ số logarit là phép biến đổi chính xác; khi các cơ số đều cố định và lớn hơn 1, nó chỉ tạo ra một hệ số dương không phụ thuộc kích thước đầu vào. Vì thế mọi logarit với cơ số cố định đều thuộc cùng lớp \(\Theta(\log n)\). Tương tự, trong biểu thức chi phí, hệ số hằng và các số hạng bậc thấp có thể được bỏ khi tìm tốc độ tăng trưởng, với điều kiện hệ số thật sự không phụ thuộc \(n\), số hạng chi phối không triệt tiêu và biểu thức được xét trên miền đủ lớn. Những phép rút gọn này giúp so sánh thuật toán theo quy mô, nhưng không thay thế việc phân tích giả định, chứng minh cận và đo hiệu năng trong môi trường thực tế.
