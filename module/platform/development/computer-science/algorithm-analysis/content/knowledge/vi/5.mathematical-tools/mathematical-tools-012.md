# Bất đẳng thức cơ bản và điều kiện áp dụng

Bất đẳng thức là công cụ thường xuyên xuất hiện khi phân tích thuật toán. Ta dùng chúng để chặn số phép toán, so sánh tốc độ tăng trưởng, ước lượng tổng chi phí của vòng lặp, biến đổi hệ thức truy hồi và chứng minh cận trên hoặc cận dưới. Tuy nhiên, một phép biến đổi chỉ hợp lệ khi các điều kiện của nó được thỏa mãn. Quên điều kiện về dấu, miền xác định hoặc tính đơn điệu có thể làm đảo chiều kết luận.

Bài học này trình bày các bất đẳng thức thường dùng, điều kiện áp dụng và cách đưa chúng vào phân tích thời gian, bộ nhớ và số lần lặp. Mục tiêu không phải ghi nhớ một danh sách công thức rời rạc, mà là biết chọn công cụ phù hợp và nêu đủ giả định để lập luận có giá trị.

## 1. Bất đẳng thức và thứ tự trên số thực

Với hai số thực \(a\) và \(b\):

- \(a < b\): \(a\) nhỏ hơn \(b\).
- \(a \leq b\): \(a\) nhỏ hơn hoặc bằng \(b\).
- \(a > b\): \(a\) lớn hơn \(b\).
- \(a \geq b\): \(a\) lớn hơn hoặc bằng \(b\).

Khi viết một bất đẳng thức trong chứng minh, cần xác định các đại lượng thuộc miền nào. Phần lớn công thức cơ bản dưới đây áp dụng cho số thực; một số kết quả yêu cầu số không âm, số nguyên hoặc tham số dương.

### Các phép biến đổi bảo toàn hoặc đổi chiều

Nếu \(a \leq b\), thì:

- Cộng cùng một số thực \(c\) vào hai vế: \(a+c \leq b+c\).
- Trừ cùng một số thực \(c\) ở hai vế: \(a-c \leq b-c\).
- Nhân hai vế với \(c>0\): \(ac \leq bc\).
- Chia hai vế cho \(c>0\): \(a/c \leq b/c\).
- Nhân hoặc chia hai vế với \(c<0\): phải đổi chiều bất đẳng thức.

Ví dụ, từ \(2 \leq 5\), nhân với 3 được \(6 \leq 15\). Nhưng nhân với \(-2\) phải đổi chiều: \(-4 \geq -10\).

Không thể bình phương hai vế một cách tùy ý. Nếu \(0\leq a\leq b\), ta có \(a^2\leq b^2\). Nhưng nếu hai vế có thể âm, quan hệ có thể không còn đúng. Chẳng hạn \(-3 < -2\), nhưng \(9 > 4\).

### Hàm đơn điệu

Một hàm tăng trên miền đang xét bảo toàn thứ tự: nếu \(a\leq b\), thì \(f(a)\leq f(b)\). Hàm giảm đảo chiều: nếu \(a\leq b\), thì \(f(a)\geq f(b)\).

Các ví dụ thường gặp:

- Hàm \(f(x)=x^2\) tăng trên miền \(x\geq0\), nhưng không tăng trên toàn bộ số thực.
- Hàm \(f(x)=\log x\) tăng trên miền \(x>0\).
- Hàm \(f(x)=1/x\) giảm trên miền \(x>0\).
- Hàm \(f(x)=2^x\) tăng trên toàn bộ số thực.

Khi áp dụng một hàm vào hai vế, hãy kiểm tra miền và tính đơn điệu trước. Đây là bước đặc biệt quan trọng khi lấy logarit, nghịch đảo hoặc bình phương trong chứng minh độ phức tạp.

## 2. Giá trị tuyệt đối và bất đẳng thức tam giác

Với số thực \(x\), giá trị tuyệt đối được định nghĩa:

\[
|x| =
\begin{cases}
x & \text{khi } x\geq0\\
-x & \text{khi } x<0
\end{cases}
\]

Nó biểu diễn khoảng cách từ \(x\) đến 0, nên luôn không âm:

\[
|x|\geq0
\]

Một số tính chất hữu ích:

\[
|ab|=|a||b|
\]

\[
|a+b|\leq |a|+|b|
\]

\[
\big||a|-|b|\big|\leq |a-b|
\]

Bất đẳng thức thứ hai được gọi là **bất đẳng thức tam giác**. Nó mở rộng cho tổng hữu hạn:

\[
\left|\sum_{i=1}^{n}a_i\right|
\leq
\sum_{i=1}^{n}|a_i|
\]

Nếu \(a_i\geq0\) với mọi \(i\), thì dấu giá trị tuyệt đối không cần thiết:

\[
\sum_{i=1}^{n}a_i
=
\left|\sum_{i=1}^{n}a_i\right|
\leq
\sum_{i=1}^{n}|a_i|
\]

Trong phân tích thuật toán, bất đẳng thức tam giác thường được dùng để chặn sai số, tổng độ dài, khoảng cách hoặc tổng các đóng góp của nhiều bước. Chẳng hạn, nếu mỗi bước cập nhật một đại lượng với độ biến thiên có độ lớn không quá \(c_i\), thì độ biến thiên tổng cộng không vượt quá \(\sum_i c_i\).

Với hai dãy số, nếu \(|a_i|\leq c_i\) cho mọi \(i\), ta có:

\[
\left|\sum_{i=1}^{n}a_i\right|
\leq
\sum_{i=1}^{n}|a_i|
\leq
\sum_{i=1}^{n}c_i
\]

Điều kiện \(|a_i|\leq c_i\) phải đúng cho từng chỉ số. Chỉ biết tổng thể một vài phần tử nhỏ không đủ để suy ra cận cho toàn bộ tổng.

## 3. Bất đẳng thức giữa tổng, trung bình và tích

### Chặn tổng bằng số hạng lớn nhất

Nếu \(0\leq a_i\leq M\) với mọi \(i\), thì:

\[
0\leq\sum_{i=1}^{n}a_i\leq nM
\]

Nếu mỗi vòng lặp thực hiện không quá \(M\) thao tác và có \(n\) vòng lặp, tổng số thao tác không vượt quá \(nM\). Đây là một cách đơn giản để chứng minh cận trên.

Tương tự, nếu mỗi trong \(n\) thành phần dùng không quá \(c\) byte, tổng bộ nhớ của chúng không vượt quá \(cn\) byte, chưa kể metadata hoặc vùng phụ khác.

### Trung bình cộng và trung bình nhân

Với \(n\) số thực không âm \(a_1,\ldots,a_n\), bất đẳng thức trung bình cộng – trung bình nhân (AM–GM) cho biết:

\[
\frac{a_1+a_2+\cdots+a_n}{n}
\geq
\sqrt[n]{a_1a_2\cdots a_n}
\]

Dấu bằng xảy ra khi tất cả các số bằng nhau.

Với hai số không âm:

\[
a+b\geq 2\sqrt{ab}
\]

Tương đương, với \(a,b\geq0\):

\[
ab\leq \left(\frac{a+b}{2}\right)^2
\]

AM–GM hữu ích khi cần chặn tích bằng tổng hoặc chứng minh một biểu thức đạt giá trị nhỏ nhất khi các thành phần cân bằng. Điều kiện không âm là thiết yếu. Không thể áp dụng công thức trên cho các số âm tùy ý.

Ví dụ, nếu \(x,y>0\) và \(x+y=n\), thì:

\[
xy\leq \frac{n^2}{4}
\]

Do đó, tích của hai kích thước không vượt quá bình phương một nửa tổng của chúng. Kiểu lập luận này xuất hiện khi phân tích hai vòng lặp có giới hạn tổng, kích thước hai phần của một bài toán hoặc số cặp phần tử giữa hai nhóm.

### Bất đẳng thức Cauchy–Schwarz

Với hai dãy số thực \(a_1,\ldots,a_n\) và \(b_1,\ldots,b_n\):

\[
\left(\sum_{i=1}^{n}a_ib_i\right)^2
\leq
\left(\sum_{i=1}^{n}a_i^2\right)
\left(\sum_{i=1}^{n}b_i^2\right)
\]

Một trường hợp đặc biệt, lấy \(b_i=1\), cho:

\[
\left(\sum_{i=1}^{n}a_i\right)^2
\leq
n\sum_{i=1}^{n}a_i^2
\]

hay:

\[
\sum_{i=1}^{n}a_i
\leq
\sqrt{n\sum_{i=1}^{n}a_i^2}
\]

nếu các \(a_i\) không âm.

Bất đẳng thức này có thể dùng để chặn tổng bằng tổng bình phương, phân tích sai số, độ dài vector và một số thuật toán số. Chẳng hạn, nếu tổng bình phương các giá trị được chặn bởi \(C\), tổng của \(n\) giá trị không âm không vượt quá \(\sqrt{nC}\).

## 4. Bất đẳng thức Bernoulli và lũy thừa

Với số nguyên \(n\geq0\) và số thực \(x\geq-1\), bất đẳng thức Bernoulli phát biểu:

\[
(1+x)^n\geq 1+nx
\]

Với \(x\geq0\), bất đẳng thức này có thể được chứng minh bằng quy nạp. Trường hợp \(n=0\) là đẳng thức. Nếu đúng ở \(n\), nhân với \(1+x\geq0\) rồi khai triển sẽ suy ra trường hợp \(n+1\).

Bernoulli hữu ích khi so sánh tăng trưởng lũy thừa, ước lượng hệ số nhân qua nhiều bước hoặc chứng minh một đại lượng tăng ít nhất tuyến tính theo số bước trong một miền phù hợp.

Ví dụ, với \(x\geq0\):

\[
(1+x)^n\geq 1+nx
\]

Nếu một đại lượng tăng theo hệ số \(1+x\) qua \(n\) bước, công thức cho một cận dưới đơn giản. Tuy nhiên, nó không thay thế phép tính chính xác khi cần cận chặt.

Một bất đẳng thức quen thuộc khác, với \(x>-1\), là:

\[
1+x\leq e^x
\]

Nâng hai vế lên lũy thừa nguyên không âm \(n\), ta được:

\[
(1+x)^n\leq e^{nx}
\]

Điều kiện \(1+x\geq0\) được thỏa khi \(x\geq-1\); dạng sử dụng phổ biến nhất trong ước lượng tăng trưởng là \(x\geq0\). Công thức giúp chuyển một biểu thức lũy thừa thành hàm mũ thuận tiện để chặn.

## 5. Bất đẳng thức logarit

Logarit chỉ xác định với đối số dương. Với cơ số \(a>0\), \(a\neq1\):

\[
\log_a x = \frac{\ln x}{\ln a},\qquad x>0
\]

Nếu \(a>1\), hàm \(\log_a x\) tăng. Nếu \(0<a<1\), hàm giảm. Trong phân tích thuật toán, cơ số logarit thường được chọn lớn hơn 1.

Một số bất đẳng thức cơ bản với logarit tự nhiên:

\[
\ln x\leq x-1,\qquad x>0
\]

\[
\ln(1+x)\leq x,\qquad x>-1
\]

Và:

\[
\frac{x}{1+x}\leq \ln(1+x)\leq x,\qquad x>-1
\]

Các công thức này hữu ích khi chặn logarit của một biểu thức hoặc biến đổi tích thành tổng logarit:

\[
\ln(ab)=\ln a+\ln b,\qquad a,b>0
\]

\[
\ln(a^n)=n\ln a,\qquad a>0
\]

Ví dụ, để giải bất đẳng thức \(2^k\geq n\) với \(n>0\), ta lấy logarit cơ số 2 vì hàm mũ cơ số 2 tăng:

\[
k\geq\log_2 n
\]

Do \(k\) là số nguyên, số bước nhỏ nhất thỏa mãn là \(\lceil\log_2 n\rceil\). Đây là lập luận cơ bản khi phân tích số lần chia đôi miền tìm kiếm.

### So sánh các cơ số logarit

Với hai cơ số cố định \(a,b>1\):

\[
\log_a n = \frac{\ln n}{\ln a}
= \frac{\ln b}{\ln a}\log_b n
\]

Hệ số \(\frac{\ln b}{\ln a}\) là hằng số dương. Vì vậy:

\[
\log_a n = \Theta(\log_b n)
\]

Khi dùng ký pháp tiệm cận, có thể bỏ qua cơ số cố định. Nhưng trong tính toán số bước cụ thể hoặc khi cơ số thay đổi theo đầu vào, không được bỏ qua sự khác biệt này.

## 6. Tổng cấp số nhân

Một tổng cấp số nhân có dạng:

\[
S_n = 1+r+r^2+\cdots+r^n
\]

Với \(r\neq1\):

\[
S_n=\frac{r^{n+1}-1}{r-1}
\]

Nếu \(0\leq r<1\), tổng bị chặn:

\[
1+r+\cdots+r^n
\leq \frac{1}{1-r}
\]

Nếu \(r>1\), tổng tăng theo bậc của số hạng lớn nhất:

\[
1+r+\cdots+r^n=\Theta(r^n)
\]

Nếu \(r=1\), tổng có \(n+1\) số hạng bằng 1, nên \(S_n=n+1=\Theta(n)\).

Tổng cấp số nhân xuất hiện khi vòng lặp hoặc đệ quy giảm hay tăng kích thước theo một tỷ lệ cố định.

### Ví dụ: vòng lặp nhân đôi

~~~python
i = 1
while i < n:
    do_constant_work()
    i *= 2
~~~

Sau \(k\) lần lặp, \(i=2^k\). Vòng lặp dừng khi \(2^k\geq n\), tức \(k\geq\log_2 n\). Số lần lặp là \(\lceil\log_2 n\rceil\) với \(n>1\), do đó thời gian là \(\Theta(\log n)\).

### Ví dụ: xử lý các kích thước giảm một nửa

Giả sử ở mỗi mức, thuật toán xử lý \(n/2^j\) phần tử và tiếp tục đến khi kích thước nhỏ hơn 1. Tổng công việc là:

\[
n+\frac n2+\frac n4+\cdots+1
<2n
\]

Vì tổng bị chặn bởi \(2n\), tổng công việc là \(O(n)\). Nếu mức đầu tiên đã xử lý \(\Theta(n)\) công việc, cận dưới cũng là \(\Omega(n)\), nên tổng là \(\Theta(n)\).

Cần phân biệt hai tình huống: số vòng lặp giảm một nửa theo kích thước có thể chỉ là \(O(\log n)\) nếu mỗi mức làm công việc hằng số; nhưng nếu mỗi mức làm việc tỷ lệ với kích thước hiện tại, tổng công việc có thể là \(O(n)\).

## 7. Tổng điều hòa và tổng các lũy thừa

### Tổng điều hòa

Tổng điều hòa được định nghĩa:

\[
H_n=\sum_{i=1}^{n}\frac{1}{i}
=1+\frac12+\frac13+\cdots+\frac1n
\]

Với \(n\geq1\):

\[
\ln(n+1)\leq H_n\leq 1+\ln n
\]

Do đó:

\[
H_n=\Theta(\log n)
\]

Tổng điều hòa xuất hiện trong phân tích các thuật toán mà chi phí của vòng lặp thứ \(i\) tỷ lệ với \(1/i\), hoặc trong một số phân tích xác suất và cấu trúc dữ liệu.

Không nên nhầm \(H_n\) với tổng \(1+2+\cdots+n\), vốn có bậc \(\Theta(n^2)\).

### Tổng các số nguyên liên tiếp

Công thức:

\[
1+2+\cdots+n=\frac{n(n+1)}{2}
\]

Suy ra:

\[
\frac{n^2}{2}
\leq
\frac{n(n+1)}{2}
\leq n^2
\]

với \(n\geq1\), nên tổng thuộc \(\Theta(n^2)\).

Đây là tổng thường gặp trong vòng lặp lồng nhau mà số lần lặp bên trong tăng theo chỉ số bên ngoài.

### Tổng lũy thừa

Với số nguyên cố định \(p\geq0\):

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1})
\]

Ví dụ:

\[
\sum_{i=1}^{n}i=\Theta(n^2)
\]

\[
\sum_{i=1}^{n}i^2=\Theta(n^3)
\]

Có thể hiểu kết quả bằng cách chặn từng số hạng trên bởi \(n^p\), nên tổng không vượt \(n^{p+1}\). Để có cận dưới, xét một nửa cuối của dãy: có khoảng \(n/2\) số hạng, mỗi số hạng ít nhất \((n/2)^p\). Tích hai đại lượng này có bậc \(n^{p+1}\).

## 8. Dùng bất đẳng thức để phân tích vòng lặp

Xét đoạn mã:

~~~python
count = 0
for i in range(1, n + 1):
    for j in range(1, i + 1):
        count += 1
~~~

Với mỗi \(i\), vòng lặp trong chạy \(i\) lần. Tổng số lần thực hiện câu lệnh là:

\[
C(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

Với \(n\geq1\):

\[
\frac{n^2}{2}\leq C(n)\leq n^2
\]

Do đó \(C(n)=\Theta(n^2)\).

Một ví dụ khác:

~~~python
i = n
while i > 1:
    i //= 2
~~~

Sau \(k\) lần lặp, giá trị là \(\lfloor n/2^k\rfloor\). Vòng lặp dừng khi \(\lfloor n/2^k\rfloor\leq1\), tương đương \(n/2^k<2\). Với \(n\geq2\), số lần lặp chính xác là \(\lfloor\log_2 n\rfloor\). Vì vậy, nếu mỗi lần lặp có chi phí hằng số, thời gian là \(\Theta(\log n)\) trên toàn bộ các kích thước nguyên \(n\geq2\).

Hai ví dụ cho thấy việc viết tổng hoặc quan hệ sau \(k\) bước giúp chuyển cấu trúc mã thành bất đẳng thức có thể đánh giá.

## 9. Dùng bất đẳng thức để chứng minh cận tiệm cận

Để chứng minh \(f(n)=O(g(n))\), với \(g(n)>0\) khi \(n\) đủ lớn, cần tìm các hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\leq f(n)\leq cg(n)
\]

với mọi \(n\geq n_0\).

Để chứng minh \(f(n)=\Omega(g(n))\), với \(g(n)>0\) khi \(n\) đủ lớn, cần tìm \(c>0\) và \(n_0\) sao cho:

\[
0\leq cg(n)\leq f(n)
\]

với mọi \(n\geq n_0\).

Nếu chứng minh được cả hai, ta có \(f(n)=\Theta(g(n))\).

Ví dụ, xét:

\[
f(n)=3n^2+5n+7
\]

Với \(n\geq1\), ta có \(n\leq n^2\) và \(1\leq n^2\). Do đó:

\[
3n^2+5n+7
\leq 3n^2+5n^2+7n^2
=15n^2
\]

Mặt khác:

\[
f(n)\geq3n^2
\]

Vậy:

\[
3n^2\leq f(n)\leq15n^2,\qquad n\geq1
\]

Suy ra:

\[
f(n)=\Theta(n^2)
\]

Cách chứng minh này nêu rõ hằng số và ngưỡng \(n_0\). Trong bài viết ngắn, có thể bỏ qua việc trình bày chi tiết nếu phép so sánh đã rõ, nhưng người viết vẫn phải bảo đảm tồn tại các hằng số phù hợp.

### So sánh logarit, đa thức và hàm mũ

Với các cơ số cố định \(a>1\), \(b>1\) và số mũ cố định \(c>0\), khi \(n\) đủ lớn:

\[
\log n \ll n^c \ll a^n
\]

Ký hiệu \(\ll\) ở đây chỉ tốc độ tăng trưởng nhỏ hơn theo nghĩa tiệm cận. Một cách chứng minh so sánh đa thức với hàm mũ là dùng tỷ số:

\[
\frac{(n+1)^c/a^{n+1}}{n^c/a^n}
=
\frac{(1+1/n)^c}{a}
\]

Khi \(n\) tăng, \((1+1/n)^c\) tiến đến 1, nên tỷ số tiến đến \(1/a<1\). Vì vậy \(n^c/a^n\) giảm theo cấp số nhân kể từ một ngưỡng đủ lớn và tiến về 0. Suy ra \(n^c= o(a^n)\).

Kết quả này giải thích vì sao một thuật toán đa thức thường mở rộng tốt hơn thuật toán hàm mũ khi kích thước đầu vào tăng, dù ở kích thước nhỏ các hằng số có thể làm thứ tự thời gian thực tế khác nhau.

## 10. Bất đẳng thức trong hệ thức truy hồi

Bất đẳng thức giúp chặn tổng chi phí khi khai triển hệ thức truy hồi. Xét:

\[
T(n)=2T(n/2)+n,\qquad T(1)=\Theta(1)
\]

Giả sử để đơn giản \(n\) là lũy thừa của 2. Sau mỗi mức đệ quy, có gấp đôi số bài toán con và kích thước mỗi bài toán giảm một nửa.

Ở mức \(j\):

- Số bài toán con là \(2^j\).
- Kích thước mỗi bài toán là \(n/2^j\).
- Công việc không đệ quy tại mỗi nút tỷ lệ với \(n/2^j\).

Vì vậy tổng công việc ở mức \(j\) là:

\[
2^j\cdot\frac{n}{2^j}=n
\]

Có \(\log_2 n\) mức trước khi chạm trường hợp cơ sở. Tổng công việc ở các mức là:

\[
n+n+\cdots+n=\Theta(n\log n)
\]

Chi phí ở các lá cũng có bậc \(n\), nên:

\[
T(n)=\Theta(n\log n)
\]

Trong ví dụ này, ta dùng phép nhân và đếm số mức để suy ra tổng. Với truy hồi khác, có thể cần bất đẳng thức tổng cấp số nhân, quy nạp hoặc phương pháp thế để chứng minh cận.

Khi dùng quy nạp để chứng minh \(T(n)\leq cn\log n\), cần chọn \(c\) đủ lớn và kiểm tra trường hợp cơ sở cũng như bước quy nạp. Không thể chỉ viết một biểu thức “có vẻ đúng” mà bỏ qua việc xác định hằng số và ngưỡng áp dụng.

## 11. Điều kiện áp dụng và các lỗi suy luận thường gặp

Một công thức đúng trong miền này có thể sai ngoài miền đó. Các lỗi sau thường làm hỏng chứng minh:

**Nhân với số âm mà không đổi chiều.** Nếu \(a\leq b\) và \(c<0\), phải có \(ac\geq bc\).

**Bình phương hai vế có thể âm.** Từ \(a\leq b\) không thể luôn suy ra \(a^2\leq b^2\). Cần bảo đảm hai vế không âm hoặc lập luận riêng.

**Chia cho biểu thức có thể bằng 0.** Trước khi chia, phải chứng minh mẫu khác 0. Nếu mẫu dương hoặc âm, cần xác định dấu để biết có phải đổi chiều không.

**Lấy logarit khi đối số không dương.** Logarit thực chỉ xác định với đối số dương. Khi lấy log hai vế, cũng cần xét cơ số lớn hơn 1 hay nằm giữa 0 và 1 để xác định chiều.

**Dùng AM–GM với số âm.** Bất đẳng thức AM–GM ở dạng căn bậc \(n\) yêu cầu các số không âm. Không được bỏ điều kiện này.

**Bỏ qua trường hợp bằng nhau.** Nếu cần chứng minh cận chặt hoặc xác định khi nào một biểu thức đạt cực trị, hãy xét điều kiện xảy ra dấu bằng.

**Nhầm cận trên với cận dưới.** Chứng minh \(f(n)\leq cn^2\) chỉ cho cận \(O(n^2)\), không đủ kết luận \(\Theta(n^2)\) nếu chưa có cận dưới.

**Dùng công thức tổng mà không xác định số hạng.** Tổng \(\sum_{i=1}^{n}i\) khác \(\sum_{i=1}^{n}1\). Hãy mô tả số lần lặp hoặc chỉ số chính xác trước khi áp dụng công thức.

**Bỏ qua miền số nguyên.** Trong thuật toán, số lần lặp và kích thước mảng thường là số nguyên. Khi giải điều kiện bằng logarit, cần dùng sàn hoặc trần để chuyển kết quả thực về số bước nguyên.

## 12. Quy trình chọn và áp dụng bất đẳng thức

Khi cần chứng minh một cận, có thể làm theo quy trình:

1. **Xác định đại lượng cần chặn.** Đó là số phép toán, tổng vòng lặp, bộ nhớ, sai số hay số lần truy cập?
2. **Nêu miền và dấu.** Các biến là số thực hay số nguyên? Có không âm, dương hoặc bị chặn không?
3. **Chọn công cụ phù hợp.** Tổng tuyến tính dùng công thức tổng; các mức nhân đôi/chia đôi dùng cấp số nhân và logarit; tổng tích dùng AM–GM hoặc Cauchy–Schwarz khi đủ điều kiện.
4. **Viết bất đẳng thức với chiều chính xác.** Nếu nhân, chia, bình phương hoặc lấy log, kiểm tra dấu và tính đơn điệu.
5. **Chọn cận trên hoặc cận dưới theo mục tiêu.** Muốn chứng minh \(O\) cần cận trên; muốn chứng minh \(\Omega\) cần cận dưới; muốn chứng minh \(\Theta\) cần cả hai.
6. **Xác định ngưỡng và hằng số.** Bỏ các số hạng bậc thấp chỉ sau khi đã chỉ ra chúng bị chặn bởi số hạng chính khi \(n\) đủ lớn.
7. **Kiểm tra trường hợp biên.** Xét \(n=0\), \(n=1\), miền rỗng, số hạng cuối và các trường hợp dấu bằng nếu chúng ảnh hưởng kết luận.

Một chứng minh rõ ràng thường bắt đầu bằng câu “Với \(n\geq n_0\), ta có...” rồi đưa ra chuỗi bất đẳng thức. Cách viết này giúp người đọc thấy miền áp dụng thay vì phải tự đoán.

## 13. Tự kiểm tra

**Câu 1.** Nếu \(a\leq b\), điều gì xảy ra khi nhân hai vế với số âm \(c\)?

**Gợi ý:** Bất đẳng thức đổi chiều: \(ac\geq bc\).

**Câu 2.** Với \(0\leq a\leq b\), vì sao có thể suy ra \(a^2\leq b^2\)? Vì sao điều này không đúng trong mọi miền số thực?

**Gợi ý:** Hàm bình phương tăng trên miền không âm. Trên toàn bộ số thực, nó không đơn điệu; ví dụ \(-3<-2\) nhưng \(9>4\).

**Câu 3.** Một vòng lặp thực hiện lần lượt \(1,2,\ldots,n\) thao tác ở các vòng ngoài. Tổng số thao tác thuộc bậc nào?

**Gợi ý:** Tổng là \(n(n+1)/2\), nên thuộc \(\Theta(n^2)\).

**Câu 4.** Vì sao tổng \(1+1/2+1/4+\cdots+1/2^n\) bị chặn bởi 2?

**Gợi ý:** Đây là tổng cấp số nhân với công bội \(1/2\), nên tổng hữu hạn nhỏ hơn tổng vô hạn \(1/(1-1/2)=2\).

**Câu 5.** Muốn chứng minh \(f(n)=\Theta(n^2)\), vì sao chỉ chứng minh \(f(n)\leq cn^2\) là chưa đủ?

**Gợi ý:** Điều đó chỉ chứng minh cận trên \(O(n^2)\). Cần thêm cận dưới \(f(n)\geq c'n^2\) với \(n\) đủ lớn.

**Câu 6.** Khi lấy logarit hai vế của một bất đẳng thức, cần kiểm tra những điều kiện nào?

**Gợi ý:** Hai đối số phải dương; cơ số log phải dương và khác 1. Nếu cơ số nằm giữa 0 và 1, hàm log giảm và chiều bất đẳng thức đổi ngược.

**Câu 7.** Khi dùng AM–GM để chặn tích \(xy\), cần điều kiện gì?

**Gợi ý:** Cần \(x,y\geq0\). Với \(x+y=s\), ta có \(xy\leq(s/2)^2\).


