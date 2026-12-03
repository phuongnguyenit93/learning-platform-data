# Tổng cấp số cộng và tổng cấp số nhân

Trong phân tích thuật toán, nhiều vòng lặp tạo ra số phép toán tăng đều theo từng lượt hoặc tăng, giảm theo một tỉ lệ cố định. Hai kiểu tăng trưởng này dẫn đến **cấp số cộng** và **cấp số nhân**. Biết cách tính tổng của chúng giúp ta đếm chính xác số lần thực hiện lệnh, sau đó xác định bậc tăng trưởng bằng ký pháp tiệm cận.

Ví dụ, một vòng lặp lồng nhau có thể thực hiện lần lượt 1, 2, 3, ..., \(n\) phép toán ở các lượt ngoài. Tổng số phép toán là tổng cấp số cộng. Một thuật toán khác có thể xử lý các nhóm kích thước 1, 2, 4, 8, ...; tổng khối lượng công việc là tổng cấp số nhân. Các công thức dưới đây là công cụ cơ bản để phân tích hai dạng hành vi đó.

## 1. Ký hiệu tổng

Ký hiệu sigma \(\sum\) dùng để viết gọn phép cộng nhiều số hạng:

\[
\sum_{i=1}^{n} a_i=a_1+a_2+\cdots+a_n
\]

Trong đó:

- \(i\) là chỉ số chạy qua các giá trị nguyên từ cận dưới đến cận trên.
- \(a_i\) là số hạng phụ thuộc vào chỉ số \(i\).
- \(n\) là số lượng số hạng nếu chỉ số chạy từ 1 đến \(n\).

Ví dụ:

\[
\sum_{i=1}^{4} i=1+2+3+4=10
\]

Nếu chỉ số bắt đầu từ 0, cần đếm lại số số hạng. Chẳng hạn, \(\sum_{i=0}^{n} i\) có \(n+1\) số hạng, còn \(\sum_{i=1}^{n} i\) có \(n\) số hạng. Việc xác định đúng cận và số số hạng là bước đầu tiên để tránh sai lệch khi đếm vòng lặp.

## 2. Cấp số cộng

### Định nghĩa và số hạng tổng quát

Một dãy là **cấp số cộng** nếu hiệu giữa hai số hạng liên tiếp luôn bằng một hằng số \(d\), gọi là công sai:

\[
a_{k+1}-a_k=d
\]

Nếu số hạng đầu là \(a_1\), các số hạng tiếp theo có dạng:

\[
a_1,\quad a_1+d,\quad a_1+2d,\quad \ldots
\]

Số hạng thứ \(k\) là:

\[
a_k=a_1+(k-1)d
\]

Nếu \(d>0\), dãy tăng đều; nếu \(d<0\), dãy giảm đều; nếu \(d=0\), mọi số hạng bằng nhau.

Ví dụ, dãy \(3,7,11,15,19\) có \(a_1=3\), \(d=4\). Số hạng thứ năm là:

\[
a_5=3+(5-1)\cdot4=19
\]

### Công thức tổng \(n\) số hạng đầu

Tổng \(n\) số hạng đầu của cấp số cộng được ký hiệu là \(S_n\):

\[
S_n=a_1+a_2+\cdots+a_n
\]

Viết tổng theo thứ tự xuôi và ngược:

\[
\begin{aligned}
S_n&=a_1+a_2+\cdots+a_{n-1}+a_n\\
S_n&=a_n+a_{n-1}+\cdots+a_2+a_1
\end{aligned}
\]

Cộng từng cột, mỗi cặp đều có tổng \(a_1+a_n\). Có \(n\) cặp như vậy, nên:

\[
2S_n=n(a_1+a_n)
\]

Suy ra công thức:

\[
\boxed{S_n=\frac{n(a_1+a_n)}{2}}
\]

Thay \(a_n=a_1+(n-1)d\), ta cũng có:

\[
\boxed{S_n=\frac{n\left(2a_1+(n-1)d\right)}{2}}
\]

Hai công thức tương đương. Công thức thứ nhất thuận tiện khi biết số hạng đầu và cuối; công thức thứ hai thuận tiện khi biết số hạng đầu, công sai và số lượng số hạng.

### Ví dụ tính tổng

Tính tổng dãy \(3,7,11,15,19\):

- \(a_1=3\), \(d=4\), \(n=5\), \(a_5=19\).
- Áp dụng công thức:

\[
S_5=\frac{5(3+19)}{2}=55
\]

Có thể kiểm tra trực tiếp: \(3+7+11+15+19=55\).

### Tổng các số nguyên liên tiếp

Một trường hợp đặc biệt quan trọng là:

\[
1+2+\cdots+n=\sum_{i=1}^{n}i
=\boxed{\frac{n(n+1)}{2}}
\]

Nếu bắt đầu từ 0:

\[
\sum_{i=0}^{n}i=\frac{n(n+1)}{2}
\]

vì số hạng đầu tiên bằng 0 và không làm thay đổi tổng. Tuy nhiên, tổng số số hạng vẫn là \(n+1\). Nếu cộng các số từ 1 đến \(n+1\), tổng sẽ là \((n+1)(n+2)/2\).

## 3. Cấp số nhân

### Định nghĩa và số hạng tổng quát

Một dãy là **cấp số nhân** nếu tỉ số giữa hai số hạng liên tiếp luôn bằng một hằng số \(r\), gọi là công bội:

\[
\frac{a_{k+1}}{a_k}=r
\]

Khi biểu thức tỉ số không xác định, có thể dùng quan hệ \(a_{k+1}=r a_k\) để định nghĩa dãy, kể cả trường hợp có số hạng bằng 0.

Nếu số hạng đầu là \(a_1\), dãy có dạng:

\[
a_1,\quad a_1r,\quad a_1r^2,\quad \ldots
\]

Số hạng thứ \(k\) là:

\[
a_k=a_1r^{k-1}
\]

Ví dụ, dãy \(2,6,18,54,162\) có \(a_1=2\), \(r=3\). Số hạng thứ năm là \(2\cdot3^4=162\).

### Công thức tổng hữu hạn

Tổng \(n\) số hạng đầu của cấp số nhân là:

\[
S_n=a_1+a_1r+a_1r^2+\cdots+a_1r^{n-1}
\]

Nhân hai vế với \(r\):

\[
rS_n=a_1r+a_1r^2+\cdots+a_1r^n
\]

Lấy \(S_n-rS_n\), các số hạng ở giữa triệt tiêu:

\[
(1-r)S_n=a_1(1-r^n)
\]

Với \(r\ne1\), ta được:

\[
\boxed{S_n=a_1\frac{1-r^n}{1-r}}
\]

Có thể viết tương đương:

\[
S_n=a_1\frac{r^n-1}{r-1}
\]

Nếu \(r=1\), mọi số hạng đều bằng \(a_1\), nên phải dùng trường hợp riêng:

\[
\boxed{S_n=na_1}
\]

Công thức tổng hữu hạn vẫn áp dụng với công bội âm hoặc bằng 0 khi \(r\ne1\); dấu của các số hạng có thể luân phiên nếu \(r<0\).

### Ví dụ tính tổng

Tính tổng dãy \(2,6,18,54,162\):

- \(a_1=2\), \(r=3\), \(n=5\).
- Áp dụng công thức:

\[
S_5=2\cdot\frac{1-3^5}{1-3}
=2\cdot\frac{-242}{-2}=242
\]

Kiểm tra trực tiếp: \(2+6+18+54+162=242\).

### Tổng cấp số nhân vô hạn

Trong một số bài toán, ta xét tổng vô hạn:

\[
a_1+a_1r+a_1r^2+\cdots
\]

Tổng riêng \(S_n\) hội tụ đến một giới hạn hữu hạn khi \(|r|<1\). Vì \(r^n\) tiến về 0 trong trường hợp này:

\[
S_\infty=\lim_{n\to\infty}S_n
=\boxed{\frac{a_1}{1-r}}
\]

Nếu \(|r|\ge1\), tổng vô hạn nói chung không hội tụ đến một giá trị hữu hạn (ngoại lệ tầm thường là \(a_1=0\)). Trong phân tích thuật toán, ta thường dùng tổng hữu hạn; tổng vô hạn giúp hiểu giới hạn của các chuỗi chi phí giảm theo tỉ lệ.

Ví dụ:

\[
1+\frac12+\frac14+\frac18+\cdots=2
\]

Tổng của một số hữu hạn số hạng luôn nhỏ hơn 2 và tiến gần 2 khi số số hạng tăng.

## 4. Nhận biết dạng tổng trong vòng lặp

Khi đếm số phép toán, hãy viết số lần thực hiện thân vòng lặp theo chỉ số của lượt lặp. Nếu lượng công việc ở mỗi lượt tăng thêm một lượng cố định, tổng thường là cấp số cộng. Nếu lượng công việc nhân với một tỉ lệ cố định, tổng thường là cấp số nhân.

### Vòng lặp có lượng việc tăng đều

Đoạn mã sau thực hiện vòng lặp trong đúng \(i\) lần ở lượt ngoài thứ \(i\):

    count = 0
    for i in range(1, n + 1):
        for j in range(i):
            count += 1

Với mỗi giá trị \(i\), vòng lặp trong chạy đúng \(i\) lần. Tổng số lần tăng count là:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\frac12n^2+\frac12n
\]

Số phép toán tăng theo bậc hai, do đó:

\[
T(n)\in\Theta(n^2)
\]

Nếu vòng lặp trong chạy từ 0 đến \(i\) bao gồm cả hai đầu mút, số lượt ở vòng ngoài thứ \(i\) là \(i+1\), và tổng sẽ là \(\sum_{i=1}^{n}(i+1)\). Cần đọc đúng cận vòng lặp trước khi chọn công thức.

### Vòng lặp có lượng việc nhân theo tỉ lệ

Giả sử ở lượt thứ \(k\), một thuật toán xử lý \(2^k\) phần tử, với \(k=0,1,\ldots,m\). Tổng số phần tử được xử lý là:

\[
T(m)=1+2+4+\cdots+2^m
=\frac{2^{m+1}-1}{2-1}
=2^{m+1}-1
\]

Nếu \(n=2^m\), tổng này là \(2n-1\), nên:

\[
T(m)\in\Theta(n)
\]

Đây là ví dụ quan trọng: dù số phần tử ở lượt cuối là \(n\), tổng khối lượng qua tất cả các lượt vẫn chỉ cùng bậc với \(n\), không phải \(n\log n\).

## 5. Hai dạng vòng lặp thường gặp

### Chia đôi kích thước sau mỗi lượt

    # Giả sử n >= 1
    i = n
    while i > 0:
        do_constant_work()
        i //= 2

Sau mỗi lượt, \(i\) lần lượt xấp xỉ \(n,n/2,n/4,\ldots\). Vòng lặp dừng khi \(n/2^k<1\), tương đương \(2^k>n\). Số lượt là:

\[
k=\lfloor\log_2 n\rfloor+1
\]

Vì mỗi lượt làm lượng công việc hằng số, tổng thời gian là:

\[
T(n)\in\Theta(\log n)
\]

Nếu lượng công việc ở mỗi lượt tỉ lệ với giá trị hiện tại của \(i\), tổng chi phí có dạng:

\[
n+\frac n2+\frac n4+\cdots
<2n
\]

Do đó, tổng chi phí vẫn là \(\Theta(n)\). Cần phân biệt số lượt lặp với lượng công việc trong một lượt: cùng một chuỗi kích thước giảm một nửa, hai cách tính chi phí có thể cho kết quả khác nhau.

### Nhân đôi chỉ số sau mỗi lượt

    # Giả sử n >= 1
    i = 1
    while i <= n:
        do_constant_work()
        i *= 2

Các giá trị của \(i\) là \(1,2,4,\ldots,2^k\), trong đó \(2^k\le n<2^{k+1}\). Số lượt là \(k+1=\lfloor\log_2 n\rfloor+1\), nên thời gian là \(\Theta(\log n)\) nếu thân vòng lặp có chi phí hằng số.

Nếu mỗi lượt thực hiện công việc tỉ lệ với \(i\), tổng là:

\[
1+2+4+\cdots+2^k=2^{k+1}-1
\]

Vì \(2^k\le n<2^{k+1}\), tổng này nhỏ hơn \(2n\) và lớn hơn hoặc bằng \(n\). Do đó tổng thời gian là \(\Theta(n)\).

## 6. So sánh hai loại tổng

| Đặc điểm | Cấp số cộng | Cấp số nhân |
|---|---|---|
| Quy luật giữa hai số hạng | Cộng thêm công sai \(d\) | Nhân với công bội \(r\) |
| Số hạng thứ \(k\) | \(a_1+(k-1)d\) | \(a_1r^{k-1}\) |
| Tổng hữu hạn | \(n(a_1+a_n)/2\) | \(a_1(1-r^n)/(1-r)\), nếu \(r\ne1\) |
| Trường hợp đặc biệt | \(d=0\): \(S_n=na_1\) | \(r=1\): \(S_n=na_1\) |
| Dạng thường gặp trong thuật toán | \(1+2+\cdots+n\) | \(1+2+4+\cdots+2^k\) |
| Bậc tổng điển hình | \(\Theta(n^2)\) với \(n\) số hạng tăng đều từ 1 | \(\Theta(2^k)\) với \(k+1\) số hạng công bội 2 |

Không phải mọi cấp số cộng đều có tổng \(\Theta(n^2)\), cũng không phải mọi cấp số nhân đều có tổng mũ theo số lượng số hạng. Bậc tăng trưởng phụ thuộc vào các tham số và cách chúng liên hệ với kích thước đầu vào. Chẳng hạn, tổng cấp số nhân \(1+\frac12+\cdots+\frac{1}{2^{n-1}}\) bị chặn trên bởi 2, tức là \(\Theta(1)\).

## 7. Quy trình dùng công thức để phân tích thuật toán

Khi gặp tổng trong một đoạn chương trình, có thể làm theo các bước:

1. **Xác định số lượt:** tìm giá trị nhỏ nhất và lớn nhất của chỉ số, chú ý cận có bao gồm hay không.
2. **Viết chi phí mỗi lượt:** xác định thân vòng lặp thực hiện hằng số thao tác, \(i\) thao tác, hay một lượng phụ thuộc theo lũy thừa của chỉ số.
3. **Lập tổng:** cộng chi phí của tất cả lượt bằng ký hiệu sigma.
4. **Nhận diện quy luật:** kiểm tra hiệu giữa các số hạng có cố định hay tỉ số giữa chúng có cố định.
5. **Áp dụng công thức:** dùng tổng cấp số cộng hoặc cấp số nhân, xử lý riêng trường hợp đặc biệt như \(r=1\).
6. **Rút gọn tiệm cận:** giữ thành phần tăng nhanh nhất khi \(n\) lớn, rồi nêu kết quả bằng \(O\), \(\Omega\) hoặc \(\Theta\) tùy loại cận đang chứng minh.

Ví dụ, nếu:

\[
T(n)=5\sum_{i=1}^{n}i+3n
\]

thì:

\[
T(n)=5\frac{n(n+1)}{2}+3n
=\frac52n^2+\frac{11}{2}n
\]

Thành phần bậc hai chi phối khi \(n\) đủ lớn, do đó \(T(n)\in\Theta(n^2)\).

## 8. Những lỗi thường gặp

- **Nhầm số số hạng với cận trên:** tổng từ 0 đến \(n\) có \(n+1\) số hạng.
- **Dùng sai công thức tổng:** cấp số cộng dựa trên trung bình của số hạng đầu và cuối; cấp số nhân dựa trên công bội.
- **Quên trường hợp \(r=1\):** công thức có mẫu \(1-r\) không áp dụng khi mẫu bằng 0.
- **Nhầm số lượt với tổng lượng việc:** vòng lặp chia đôi có \(\Theta(\log n)\) lượt, nhưng nếu mỗi lượt xử lý lượng dữ liệu giảm theo \(n/2^k\), tổng lượng việc có thể là \(\Theta(n)\).
- **Kết luận bậc tiệm cận quá sớm:** cần rút gọn tổng và xác định biến nào là kích thước đầu vào trước khi kết luận.
- **Bỏ qua cận vòng lặp:** điều kiện nhỏ hơn \(n\) và nhỏ hơn hoặc bằng \(n\) có thể làm thay đổi số số hạng, dù đôi khi không làm đổi bậc tiệm cận.

Tổng cấp số cộng và cấp số nhân biến việc đếm các vòng lặp nhiều lượt thành phép tính có công thức. Khi mô hình hóa đúng số hạng, cận và chi phí từng lượt, ta có thể giải thích rõ vì sao một thuật toán tăng theo \(n\), \(n^2\), \(\log n\) hay một biểu thức khác.
