# Đánh giá tổng bằng chặn trên, chặn dưới và tích phân

Khi phân tích thời gian chạy của một thuật toán, ta thường phải đếm một thao tác được thực hiện nhiều lần. Nếu vòng lặp thứ \(i\) thực hiện \(f(i)\) thao tác, tổng chi phí có dạng:

\[
S(n)=\sum_{i=1}^{n} f(i).
\]

Vấn đề là làm sao đánh giá tổng này khi \(n\) lớn mà không cần tính chính xác mọi số hạng. Ta có thể dùng bất đẳng thức để xây dựng **chặn trên** và **chặn dưới**, sau đó dùng tích phân để so sánh tổng rời rạc với diện tích dưới đồ thị của một hàm liên tục.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nơi ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Kỹ thuật đánh giá tổng xuất hiện trong phân tích vòng lặp lồng nhau, thuật toán đệ quy, số lần truy cập dữ liệu và nhiều mô hình chi phí khác.

Sau bài học, bạn có thể:
- Biến một đoạn mã có vòng lặp thành tổng theo chỉ số.
- Dùng bất đẳng thức để chặn tổng từ trên và dưới.
- Áp dụng so sánh tích phân cho hàm không âm đơn điệu.
- Đánh giá các tổng thường gặp như tổng số mũ, tổng điều hòa và tổng \(p\)-series.
- Sử dụng các cận để suy ra \(O\), \(\Omega\) và \(\Theta\) cho thuật toán.

## 1. Từ số lần lặp đến tổng

Một vòng lặp đơn có thể thực hiện một thao tác hằng số \(c\) lần trong mỗi lượt:

~~~text
for i = 1 to n:
    perform one constant-cost operation
~~~

Tổng số thao tác là:

\[
S(n)=\sum_{i=1}^{n}c=cn=\Theta(n).
\]

Với vòng lặp lồng nhau, số thao tác bên trong có thể phụ thuộc vào chỉ số của vòng ngoài:

~~~text
for i = 1 to n:
    for j = 1 to i:
        perform one constant-cost operation
~~~

Khi \(i=1\), vòng trong chạy một lần; khi \(i=2\), vòng trong chạy hai lần; cứ thế đến \(n\). Tổng số thao tác là:

\[
S(n)=\sum_{i=1}^{n}i.
\]

Ta có thể tính chính xác tổng này bằng công thức cấp số cộng, nhưng trong nhiều bài toán, điều quan trọng là xác định tốc độ tăng trưởng:

\[
S(n)=\frac{n(n+1)}{2}=\Theta(n^2).
\]

Với một thuật toán phức tạp hơn, hàm \(f(i)\) có thể là \(i^2\), \(\log i\), \(1/i\), hoặc một biểu thức khác. Kỹ thuật chung là:

1. Xác định số thao tác ở lượt thứ \(i\).
2. Viết tổng theo đúng miền chỉ số.
3. Tìm một biểu thức đơn giản chặn tổng từ trên.
4. Tìm một biểu thức đơn giản chặn tổng từ dưới nếu cần cận chặt.
5. Kết hợp hai phía để kết luận bậc tiệm cận.

## 2. Chặn trên và chặn dưới bằng bất đẳng thức

Giả sử các số hạng không âm:

\[
S(n)=\sum_{i=1}^{n}a_i,\qquad a_i\geq 0.
\]

Nếu với mọi \(i\) trong miền đang xét, ta có:

\[
a_i\leq b_i,
\]

thì cộng từng bất đẳng thức cho ta:

\[
\sum_{i=1}^{n}a_i\leq \sum_{i=1}^{n}b_i.
\]

Đây là cách tạo chặn trên. Tương tự, nếu \(a_i\geq c_i\), ta có:

\[
\sum_{i=1}^{n}a_i\geq \sum_{i=1}^{n}c_i,
\]

đó là chặn dưới.

### 2.1. Chặn từng số hạng

Xét tổng:

\[
S(n)=\sum_{i=1}^{n}(3i+2).
\]

Với \(i\geq 1\):

\[
3i\leq 3i+2\leq 5i.
\]

Cộng từ \(i=1\) đến \(n\):

\[
3\sum_{i=1}^{n}i
\leq S(n)\leq
5\sum_{i=1}^{n}i.
\]

Vì:

\[
\sum_{i=1}^{n}i=\Theta(n^2),
\]

nên:

\[
S(n)=\Theta(n^2).
\]

Ta không cần tính chính xác tổng ban đầu để xác định bậc tăng trưởng.

### 2.2. Chặn bằng số hạng lớn nhất

Nếu có \(n\) số hạng không âm và mỗi số hạng không vượt quá \(M(n)\), thì:

\[
S(n)\leq nM(n).
\]

Ví dụ:

\[
S(n)=\sum_{i=1}^{n}i^2.
\]

Vì \(i^2\leq n^2\), ta có:

\[
S(n)\leq n\cdot n^2=n^3.
\]

Đây là chặn trên \(O(n^3)\). Tuy nhiên, chỉ dùng số hạng lớn nhất chưa cho ta biết tổng có thật sự là \(\Theta(n^3)\) hay không. Ta cần thêm chặn dưới.

### 2.3. Chặn dưới bằng một đoạn chỉ số

Để chứng minh tổng có bậc ít nhất \(n^3\), xét các chỉ số từ khoảng \(n/2\) đến \(n\). Có ít nhất một hằng số nhân với \(n\) số hạng trong đoạn này, và mỗi số hạng thỏa:

\[
i^2\geq (n/2)^2.
\]

Do đó, với \(n\) đủ lớn:

\[
S(n)\geq
\left(\frac{n}{2}\right)
\left(\frac{n}{2}\right)^2
=\frac{n^3}{8}
\]

(bỏ qua sai khác làm tròn ở số lượng chỉ số). Kết hợp với chặn trên:

\[
\frac{n^3}{8}\leq S(n)\leq n^3
\]

theo một cách chọn cận thích hợp cho \(n\) đủ lớn. Suy ra:

\[
\boxed{\sum_{i=1}^{n}i^2=\Theta(n^3).}
\]

Kỹ thuật lấy một đoạn gồm tỷ lệ cố định các chỉ số cuối rất hữu ích: nếu các số hạng ở đoạn đó đều lớn, riêng đoạn đó đã đủ tạo ra chặn dưới cho toàn bộ tổng.

## 3. So sánh tổng với tích phân

Tích phân cho phép đánh giá tổng của các giá trị rời rạc bằng diện tích dưới đồ thị. Ý tưởng dựa trên việc so sánh từng hình chữ nhật với phần diện tích tương ứng.

Xét một hàm \(f(x)\) không âm và đơn điệu. Nếu \(f\) tăng, giá trị ở đầu phải của mỗi khoảng là lớn nhất. Nếu \(f\) giảm, giá trị ở đầu trái là lớn nhất. Từ đó ta có các bất đẳng thức dưới đây.

### 3.1. Hàm không âm và tăng

Nếu \(f(x)\) không âm và tăng trên đoạn thích hợp, thì với mọi \(n\geq 1\):

\[
\boxed{
\int_{0}^{n}f(x)\,dx
\leq
\sum_{i=1}^{n}f(i)
\leq
\int_{1}^{n+1}f(x)\,dx
}
\]

với điều kiện các tích phân tồn tại.

Giải thích:

- Trên đoạn \([i-1,i]\), vì \(f\) tăng nên \(f(x)\leq f(i)\). Diện tích dưới đường cong không vượt quá hình chữ nhật cao \(f(i)\). Cộng các đoạn cho bất đẳng thức bên trái.
- Trên đoạn \([i,i+1]\), vì \(f\) tăng nên \(f(x)\geq f(i)\). Hình chữ nhật cao \(f(i)\) không vượt quá diện tích dưới đường cong. Cộng các đoạn cho bất đẳng thức bên phải.

### 3.2. Hàm không âm và giảm

Nếu \(f(x)\) không âm và giảm trên \([1,n+1]\), thì:

\[
\boxed{
\int_{1}^{n+1}f(x)\,dx
\leq
\sum_{i=1}^{n}f(i)
\leq
f(1)+\int_{1}^{n}f(x)\,dx
}
\]

Giải thích:

- Trên đoạn \([i,i+1]\), \(f(x)\leq f(i)\), nên diện tích dưới đường cong không vượt quá hình chữ nhật cao \(f(i)\). Cộng từ \(i=1\) đến \(n\) cho cận dưới.
- Với \(i\geq 2\), trên đoạn \([i-1,i]\), \(f(x)\geq f(i)\). Vì vậy, \(f(i)\leq\int_{i-1}^{i}f(x)\,dx\). Cộng các số hạng từ \(2\) đến \(n\), rồi giữ riêng \(f(1)\), ta được cận trên.

Các bất đẳng thức này không yêu cầu tổng phải bằng tích phân. Chúng chỉ cho phép dùng tích phân để chặn tổng. Đây là điểm quan trọng khi áp dụng vào phân tích thuật toán.

### 3.3. Hình dung bằng các hình chữ nhật

~~~text
Hàm tăng:                 Hàm giảm:

       /                       \
      /                         \
  ___/|                      |---\
 |   ||                      |    \
 |___||___                  _|_____\__
  1  2  3                    1  2  3
  hình chữ nhật              hình chữ nhật
  đầu trái thấp              đầu trái cao
~~~

Sơ đồ chỉ mang tính trực quan. Khi chứng minh, hãy dùng đúng bất đẳng thức cho hàm tăng hoặc giảm và kiểm tra miền tích phân.

## 4. Tổng lũy thừa: \(\sum i^k\)

Xét:

\[
S_k(n)=\sum_{i=1}^{n}i^k,\qquad k\geq 0
\]

với \(k\) là hằng số.

Hàm \(f(x)=x^k\) không giảm trên \([0,\infty)\) khi \(k\geq 0\). Dùng so sánh tích phân:

\[
\int_0^n x^k\,dx
\leq
S_k(n)
\leq
\int_1^{n+1}x^k\,dx.
\]

Ta biết:

\[
\int x^k\,dx=\frac{x^{k+1}}{k+1}
\quad (k\neq -1).
\]

Do đó:

\[
\frac{n^{k+1}}{k+1}
\leq
S_k(n)
\leq
\frac{(n+1)^{k+1}-1}{k+1}.
\]

Hai vế đều có bậc \(n^{k+1}\), vì vậy:

\[
\boxed{
\sum_{i=1}^{n}i^k=\Theta(n^{k+1})
}
\]

với \(k\) cố định và không âm.

Một vài trường hợp thường gặp:

| Tổng | Bậc tiệm cận |
|---|---|
| \(\sum_{i=1}^{n}1\) | \(\Theta(n)\) |
| \(\sum_{i=1}^{n}i\) | \(\Theta(n^2)\) |
| \(\sum_{i=1}^{n}i^2\) | \(\Theta(n^3)\) |
| \(\sum_{i=1}^{n}i^3\) | \(\Theta(n^4)\) |

### Ví dụ: vòng lặp lồng nhau

~~~text
for i = 1 to n:
    for j = 1 to i:
        for k = 1 to j:
            perform one constant-cost operation
~~~

Với mỗi \(i\), tổng số lần thực hiện thao tác bên trong là:

\[
\sum_{j=1}^{i}j=\Theta(i^2).
\]

Tổng trên tất cả các giá trị \(i\) là:

\[
T(n)=\sum_{i=1}^{n}\Theta(i^2)
=\Theta\left(\sum_{i=1}^{n}i^2\right)
=\Theta(n^3).
\]

Đây là ví dụ cho thấy số vòng lặp lồng nhau không phải lúc nào cũng được xử lý bằng cách nhân ngay các giới hạn vòng lặp. Khi giới hạn trong phụ thuộc vào chỉ số ngoài, hãy viết tổng lồng nhau rồi rút gọn từng lớp.

## 5. Tổng điều hòa: \(\sum 1/i\)

Tổng điều hòa là:

\[
H_n=\sum_{i=1}^{n}\frac{1}{i}
=1+\frac12+\frac13+\cdots+\frac1n.
\]

Hàm \(f(x)=1/x\) không âm và giảm trên \([1,\infty)\). Theo bất đẳng thức tích phân cho hàm giảm:

\[
\int_1^{n+1}\frac{1}{x}\,dx
\leq H_n
\leq
1+\int_1^n\frac{1}{x}\,dx.
\]

Vì:

\[
\int\frac{1}{x}\,dx=\ln x,
\]

ta được:

\[
\ln(n+1)\leq H_n\leq 1+\ln n.
\]

Cả hai vế đều có bậc \(\log n\), nên:

\[
\boxed{H_n=\Theta(\log n).}
\]

Cơ số của logarit không ảnh hưởng đến bậc tiệm cận vì:

\[
\log_a n=\frac{\ln n}{\ln a}
\]

với \(a>1\) cố định.

### Ví dụ: vòng lặp có bước nhảy phụ thuộc \(i\)

~~~text
count = 0
for i = 1 to n:
    for j = i to n step i:
        count = count + 1
~~~

Với một giá trị \(i\), vòng trong chạy:

\[
\left\lfloor\frac{n}{i}\right\rfloor
\]

lần. Tổng số thao tác là:

\[
S(n)=\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor.
\]

Với mọi \(x\geq 1\), ta có:

\[
\frac{x}{2}\leq\lfloor x\rfloor\leq x.
\]

Thay \(x=n/i\), vì \(1\leq i\leq n\), suy ra:

\[
\frac{n}{2i}
\leq
\left\lfloor\frac{n}{i}\right\rfloor
\leq
\frac{n}{i}.
\]

Cộng theo \(i\):

\[
\frac{n}{2}H_n
\leq S(n)\leq nH_n.
\]

Vì \(H_n=\Theta(\log n)\), ta có:

\[
\boxed{S(n)=\Theta(n\log n).}
\]

Ví dụ này minh họa cách kết hợp hai kỹ thuật: chặn phần nguyên bằng một biểu thức đơn giản, rồi dùng tổng điều hòa để đánh giá tổng còn lại.

## 6. Tổng \(p\)-series: \(\sum 1/i^p\)

Xét:

\[
P_p(n)=\sum_{i=1}^{n}\frac{1}{i^p},
\qquad p>0.
\]

Hàm \(f(x)=x^{-p}\) không âm và giảm trên \([1,\infty)\). Dùng so sánh tích phân:

\[
\int_1^{n+1}x^{-p}\,dx
\leq P_p(n)
\leq 1+\int_1^n x^{-p}\,dx.
\]

Có hai trường hợp chính.

### Trường hợp \(p=1\)

Ta thu được tổng điều hòa:

\[
P_1(n)=H_n=\Theta(\log n).
\]

### Trường hợp \(p\neq 1\)

Tích phân là:

\[
\int x^{-p}\,dx
=\frac{x^{1-p}}{1-p}.
\]

Vì thế:

\[
\int_1^n x^{-p}\,dx
=\frac{n^{1-p}-1}{1-p}.
\]

Từ các cận tích phân, suy ra:

\[
P_p(n)=
\begin{cases}
\Theta(n^{1-p}), & 0<p<1,\\
\Theta(1), & p>1.
\end{cases}
\]

Khi \(p>1\), tổng riêng phần bị chặn trên bởi một hằng số độc lập với \(n\), nên nó không tăng vô hạn. Vì tổng luôn ít nhất bằng số hạng đầu tiên \(1\), bậc của nó là \(\Theta(1)\).

Bảng tổng hợp:

| Giá trị \(p\) | Bậc của \(\sum_{i=1}^{n}1/i^p\) |
|---|---|
| \(0<p<1\) | \(\Theta(n^{1-p})\) |
| \(p=1\) | \(\Theta(\log n)\) |
| \(p>1\) | \(\Theta(1)\) |

### Ý nghĩa khi phân tích thuật toán

Nếu một thuật toán thực hiện \(1/i^p\) đơn vị công việc theo một mô hình chi phí liên tục hoặc tổng có trọng số tương ứng, các miền \(p\) cho tốc độ tăng rất khác nhau. Trong các thuật toán rời rạc, tổng \(p\)-series thường xuất hiện khi số thao tác ở mức \(i\) giảm theo \(1/i^p\), hoặc trong các chứng minh xác suất và phân tích khấu hao.

## 7. Tổng hình học

Một dạng tổng khác thường gặp là:

\[
G(n)=1+q+q^2+\cdots+q^n.
\]

Nếu \(q\neq 1\), công thức cấp số nhân cho:

\[
G(n)=\frac{q^{n+1}-1}{q-1}.
\]

Các trường hợp:

- Nếu \(q>1\) là hằng số, \(G(n)=\Theta(q^n)\).
- Nếu \(0<q<1\) là hằng số, \(G(n)=\Theta(1)\).
- Nếu \(q=1\), \(G(n)=n+1=\Theta(n)\).

Tổng hình học cũng có thể được chặn mà không cần dùng công thức chính xác. Với \(q>1\), số hạng cuối có bậc \(q^n\), và tổng không vượt quá một hằng số nhân với số hạng cuối:

\[
q^n\leq G(n)
\leq q^n\left(1+\frac1q+\frac1{q^2}+\cdots\right)
=O(q^n).
\]

### Ví dụ: thuật toán nhân đôi phạm vi

~~~text
i = 1
while i <= n:
    process one item
    i = 2 * i
~~~

Các giá trị của \(i\) là \(1,2,4,8,\ldots\). Sau \(k\) lần lặp, \(i=2^k\). Vòng lặp dừng khi \(2^k>n\), nên:

\[
k>\log_2 n.
\]

Số vòng lặp là \(\Theta(\log n)\). Nếu mỗi lượt còn xử lý một khối có kích thước tỷ lệ với \(i\), tổng công việc có thể là:

\[
1+2+4+\cdots+2^k=\Theta(2^k),
\]

và cần xác định \(k\) theo điều kiện dừng trước khi kết luận độ phức tạp.

## 8. Tổng có logarit

Các biểu thức chứa logarit xuất hiện trong thuật toán chia để trị và trong các vòng lặp có số thao tác thay đổi chậm.

Xét:

\[
S(n)=\sum_{i=1}^{n}\log i.
\]

Hàm \(f(x)=\log x\) tăng trên \([1,\infty)\), nên có thể dùng cận tích phân:

\[
\int_1^n\log x\,dx
\leq S(n)
\leq \int_1^{n+1}\log x\,dx.
\]

Ta có:

\[
\int\ln x\,dx=x\ln x-x.
\]

Do đó:

\[
\int_1^n\ln x\,dx=n\ln n-n+1.
\]

Cận dưới và cận trên đều có bậc \(n\log n\), nên:

\[
\boxed{\sum_{i=1}^{n}\log i=\Theta(n\log n).}
\]

Nếu dùng logarit cơ số khác, kết quả chỉ thay đổi một hệ số hằng số.

### Ví dụ: mỗi lượt xử lý một số bước giảm dần

Giả sử ở lượt \(i\), một thủ tục thực hiện \(\lfloor\log_2 i\rfloor\) thao tác. Tổng số thao tác là:

\[
S(n)=\sum_{i=1}^{n}\lfloor\log_2 i\rfloor.
\]

Vì với \(i\geq 2\):

\[
\log_2 i-1
\leq \lfloor\log_2 i\rfloor
\leq \log_2 i,
\]

nên tổng được chặn bởi tổng logarit cộng/trừ một lượng tuyến tính. Vì \(n\log n\) tăng nhanh hơn \(n\), ta suy ra:

\[
S(n)=\Theta(n\log n).
\]

## 9. Kỹ thuật chia miền chỉ số

Không phải tổng nào cũng cần tích phân. Một cách hữu ích là chia miền chỉ số thành các đoạn để mỗi đoạn có một cận đơn giản.

Ví dụ:

\[
S(n)=\sum_{i=1}^{n}\frac{i}{n+i}.
\]

Với \(1\leq i\leq n\), ta có \(n+i\leq 2n\), nên:

\[
\frac{i}{n+i}\geq \frac{i}{2n}.
\]

Mặt khác, \(n+i\geq n\), nên:

\[
\frac{i}{n+i}\leq \frac{i}{n}.
\]

Cộng các bất đẳng thức:

\[
\frac{1}{2n}\sum_{i=1}^{n}i
\leq S(n)\leq
\frac{1}{n}\sum_{i=1}^{n}i.
\]

Vì \(\sum i=\Theta(n^2)\), ta được:

\[
S(n)=\Theta(n).
\]

Kỹ thuật này thường đơn giản hơn tìm nguyên hàm. Hãy thử so sánh mẫu số hoặc tử số với các biểu thức dễ cộng trước khi chuyển sang tích phân.

### Chia miền thành hai nửa

Với tổng có hành vi khác nhau ở đầu và cuối miền, ta có thể viết:

\[
S(n)=\sum_{i=1}^{\lfloor n/2\rfloor}a_i
+\sum_{i=\lfloor n/2\rfloor+1}^{n}a_i.
\]

Sau đó, đánh giá riêng mỗi phần. Chẳng hạn, nếu ở nửa cuối có \(\Theta(n)\) số hạng và mỗi số hạng ít nhất là \(c n^2\), thì riêng nửa cuối đã cho cận dưới \(\Omega(n^3)\).

Chia miền đặc biệt hữu ích khi hàm không đơn điệu trên toàn bộ miền nhưng có thể chia thành một số đoạn đơn điệu.

## 10. Áp dụng cận tổng vào phân tích thuật toán

Khi đã có tổng, hãy quyết định cần loại cận nào.

- **Cận trên \(O(g(n))\):** đủ khi mục tiêu là chứng minh thuật toán không vượt quá một mức chi phí tiệm cận.
- **Cận dưới \(\Omega(g(n))\):** hữu ích khi cần chứng minh thuật toán phải tốn ít nhất một mức chi phí.
- **Cận chặt \(\Theta(g(n))\):** cần cả hai phía và mô tả chính xác bậc tăng trưởng.

Ví dụ, một vòng lặp lồng nhau có chi phí:

\[
T(n)=\sum_{i=1}^{n}(2i+5).
\]

Với \(i\geq 1\):

\[
2i\leq 2i+5\leq 7i.
\]

Vì tổng \(1+2+\cdots+n=\Theta(n^2)\), ta có:

\[
T(n)=\Theta(n^2).
\]

Nếu chỉ chứng minh được \(T(n)=O(n^2)\), kết luận vẫn đúng nhưng chưa cho biết có tồn tại cận dưới cùng bậc hay không.

### Một quy trình thực hành

Khi phân tích tổng từ mã giả, hãy làm theo các bước:

1. Viết rõ miền chạy của từng chỉ số, bao gồm điều kiện bắt đầu, kết thúc và bước nhảy.
2. Xác định chi phí trong thân vòng lặp; không mặc định mọi lượt đều có cùng số thao tác.
3. Viết tổng một lớp hoặc tổng lồng nhau.
4. Kiểm tra các số hạng có không âm hay không và hàm tương ứng tăng hay giảm.
5. Thử chặn từng số hạng hoặc chia miền trước.
6. Nếu hàm đơn điệu và nguyên hàm dễ tính, dùng bất đẳng thức tích phân.
7. Tìm cả cận trên và cận dưới nếu muốn kết luận \(\Theta\).
8. Kiểm tra các giá trị nhỏ, điều kiện biên và giả thiết về hằng số.

## 11. Những lỗi thường gặp

**Coi tổng bằng tích phân.** Tổng là đại lượng rời rạc, tích phân là diện tích liên tục. So sánh tích phân cho bất đẳng thức, không phải đẳng thức tổng quát.

**Dùng sai chiều bất đẳng thức.** Với hàm tăng, đầu phải lớn hơn đầu trái; với hàm giảm, chiều so sánh đổi lại. Hãy kiểm tra tính đơn điệu trước khi áp dụng công thức.

**Bỏ sót một số hạng ở đầu tổng.** Cận trên cho hàm giảm thường có thêm \(f(1)\). Nếu bỏ số hạng này, chứng minh có thể sai, dù bậc tiệm cận đôi khi vẫn không đổi.

**Chỉ tìm cận trên rồi kết luận \(\Theta\).** Một cận trên \(O(n^2)\) chưa đủ chứng minh cận chặt. Cần một cận dưới \(\Omega(n^2)\) nữa.

**Dùng số hạng lớn nhất để kết luận quá mạnh.** Từ \(a_i\leq n^2\) và có \(n\) số hạng, ta chỉ suy ra tổng không vượt quá \(n^3\). Muốn có \(\Theta(n^3)\), cần chứng minh tổng cũng ít nhất là một hằng số nhân với \(n^3\).

**Quên điều kiện đơn điệu.** Bất đẳng thức tích phân ở bài học này cần hàm không âm và đơn điệu trên miền xét. Nếu hàm dao động, hãy chia miền, lấy trị tuyệt đối hoặc tìm một cách chặn khác.

**Không phân biệt chỉ số nguyên với biến liên tục.** Khi dùng tích phân, phải xác định rõ các khoảng \([i-1,i]\), \([i,i+1]\) và miền tích phân. Việc đổi cận tùy tiện có thể làm mất một số hạng hoặc đổi chiều bất đẳng thức.

**Bỏ qua hằng số và miền áp dụng.** Cận tiệm cận chỉ cần đúng từ một ngưỡng đủ lớn, nhưng các bất đẳng thức dùng trong chứng minh vẫn phải có điều kiện rõ ràng.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tổng tuyến tính

Đánh giá:

\[
S(n)=\sum_{i=1}^{n}(4i+7).
\]

Hãy tìm chặn trên và chặn dưới để kết luận bậc tiệm cận.

**Gợi ý:** Với \(i\geq 1\), \(4i\leq 4i+7\leq 11i\). So sánh với tổng \(1+\cdots+n\).

### Bài 2 — Tổng bình phương

Dùng so sánh tích phân để chứng minh:

\[
\sum_{i=1}^{n}i^2=\Theta(n^3).
\]

**Gợi ý:** Dùng hàm tăng \(f(x)=x^2\), rồi so sánh với \(\int_0^n x^2dx\) và \(\int_1^{n+1}x^2dx\).

### Bài 3 — Tổng điều hòa

Chứng minh:

\[
\ln(n+1)\leq
\sum_{i=1}^{n}\frac1i
\leq 1+\ln n.
\]

Từ đó suy ra bậc tiệm cận của tổng.

**Gợi ý:** Dùng hàm giảm \(f(x)=1/x\).

### Bài 4 — Vòng lặp phụ thuộc chỉ số

~~~text
for i = 1 to n:
    for j = i to n step i:
        perform one constant-cost operation
~~~

Hãy xác định số lần thực hiện thao tác trong thân vòng lặp và chứng minh tổng là \(\Theta(n\log n)\).

**Gợi ý:** Viết \(\sum_{i=1}^{n}\lfloor n/i\rfloor\), chặn phần nguyên giữa \(n/(2i)\) và \(n/i\), rồi dùng tổng điều hòa.

### Bài 5 — Tổng \(p\)-series

Cho:

\[
P_p(n)=\sum_{i=1}^{n}\frac1{i^p},\qquad p>0.
\]

Nêu bậc tiệm cận trong ba trường hợp \(0<p<1\), \(p=1\) và \(p>1\).

**Gợi ý:** Tính \(\int_1^n x^{-p}dx\) và xét riêng \(p=1\).

### Bài 6 — Tổng logarit

Chứng minh:

\[
\sum_{i=1}^{n}\log i=\Theta(n\log n).
\]

**Gợi ý:** Hàm \(\log x\) tăng trên \([1,\infty)\). Dùng cận tích phân và nguyên hàm \(x\ln x-x\).

### Bài 7 — Đánh giá một tổng hữu tỉ

Cho:

\[
S(n)=\sum_{i=1}^{n}\frac{i}{n+i}.
\]

Tìm hai biểu thức đơn giản chặn mỗi số hạng từ trên và dưới để xác định bậc của \(S(n)\).

**Gợi ý:** Với \(1\leq i\leq n\), \(n\leq n+i\leq 2n\). So sánh với \(i/n\) và \(i/(2n)\).

## 13. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách đánh giá tổng bằng chặn trên, chặn dưới và tích phân khi có thể:

- Chuyển số lần lặp của vòng lặp thành tổng đúng miền chỉ số.
- Cộng các bất đẳng thức từng số hạng để tạo chặn tổng.
- Dùng một đoạn chỉ số để chứng minh chặn dưới.
- Phân biệt bất đẳng thức tích phân cho hàm tăng và hàm giảm.
- Suy ra bậc của tổng lũy thừa, tổng điều hòa, tổng \(p\)-series, tổng hình học và tổng logarit.
- Phân tích được vòng lặp lồng nhau có giới hạn phụ thuộc chỉ số.
- Kết hợp chặn trên và chặn dưới để kết luận \(\Theta\).
- Nêu rõ điều kiện đơn điệu, tính không âm và ngưỡng áp dụng của các bất đẳng thức.

Đánh giá tổng là một bước trung tâm khi chuyển mã giả thành mô hình chi phí. Chặn trên cho biết lượng công việc tối đa cần xét, chặn dưới xác nhận mức công việc không thể thấp hơn, còn tích phân cung cấp công cụ có hệ thống để so sánh tổng rời rạc với hàm liên tục. Khi kết hợp đúng các kỹ thuật này, ta có thể rút ra bậc tăng trưởng của nhiều thuật toán mà không cần tính chính xác từng phép toán.
