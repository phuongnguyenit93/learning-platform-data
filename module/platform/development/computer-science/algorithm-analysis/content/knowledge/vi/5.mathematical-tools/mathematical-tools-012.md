# Bất đẳng thức cơ bản và điều kiện áp dụng

Phân tích thuật toán thường quy về việc chứng minh một đại lượng không vượt quá hoặc không nhỏ hơn một biểu thức khác. Ta cần chặn tổng số lần lặp, tổng chi phí của các mức đệ quy, xác suất xảy ra sự kiện hoặc kích thước của một kết quả trung gian. Những phép biến đổi này dựa nhiều vào bất đẳng thức.

Biết tên một bất đẳng thức chưa đủ để sử dụng đúng. Mỗi bất đẳng thức đều có điều kiện về miền giá trị, dấu của biến, tính không âm, tính khả vi hoặc tính độc lập. Nếu bỏ qua điều kiện, một bước biến đổi có thể đảo chiều hoặc không còn đúng. Bài học này hệ thống các bất đẳng thức thường dùng trong phân tích thuật toán và chỉ ra cách kiểm tra giả thiết trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận biết và sử dụng đúng các quy tắc so sánh, bất đẳng thức tam giác và bất đẳng thức giá trị tuyệt đối.
- Áp dụng bất đẳng thức trung bình cộng – trung bình nhân, Cauchy–Schwarz và Bernoulli.
- Dùng các bất đẳng thức logarit và hàm mũ để biến đổi biểu thức tăng trưởng.
- Chặn tổng bằng tổng tích phân, tổng hình học và tổng điều hòa.
- Chọn bất đẳng thức phù hợp để phân tích vòng lặp, thuật toán đệ quy và xác suất.
- Kiểm tra dấu, miền xác định và các điều kiện khác trước khi biến đổi.
- Phân biệt một cận đúng nhưng lỏng với một cận đủ chặt để suy ra bậc tiệm cận.

## 2. Quy tắc cơ bản khi biến đổi bất đẳng thức

Với hai số thực \(a,b\), ký hiệu \(a\le b\) nghĩa là \(b-a\ge0\). Các phép biến đổi cần giữ đúng chiều so sánh.

### 2.1. Cộng và trừ cùng một lượng

Với mọi số thực \(c\):

\[
a\le b\iff a+c\le b+c.
\]

Ví dụ, từ \(n\le 2n+3\), trừ \(n\) ở hai vế được \(0\le n+3\).

### 2.2. Nhân hoặc chia với số dương, số âm

Nếu \(c>0\), nhân hoặc chia hai vế cho \(c\) giữ nguyên chiều:

\[
a\le b\implies ca\le cb.
\]

Nếu \(c<0\), chiều bất đẳng thức phải đảo:

\[
a\le b\implies ca\ge cb.
\]

Ví dụ:

\[
2\le5
\quad\text{nhưng}\quad
-2\ge-5.
\]

Đây là lỗi phổ biến khi giải bất đẳng thức chứa tham số có thể âm. Trước khi chia cho một biểu thức như \(n-3\), cần xác định dấu của nó trên miền đang xét.

### 2.3. Bình phương hai vế

Bình phương không luôn bảo toàn thứ tự. Nếu \(0\le a\le b\), thì:

\[
a^2\le b^2.
\]

Nếu hai vế có thể âm, việc bình phương có thể làm mất thông tin về thứ tự. Chẳng hạn \(-5<-2\), nhưng \(25>4\).

Với hai số thực bất kỳ, nếu đã biết \(|a|\le|b|\), ta có thể bình phương để được \(a^2\le b^2\). Cần chứng minh điều kiện này trước khi bình phương.

### 2.4. Hàm đơn điệu

Nếu hàm \(f\) tăng trên một khoảng và \(a\le b\) thuộc khoảng đó, thì:

\[
f(a)\le f(b).
\]

Nếu \(f\) giảm, chiều so sánh đảo lại. Ví dụ:

- Hàm \(x\mapsto x^2\) tăng trên \([0,+\infty)\).
- Hàm \(x\mapsto\ln x\) tăng trên \((0,+\infty)\).
- Hàm \(x\mapsto 1/x\) giảm trên \((0,+\infty)\).

Vì thế, từ \(0<a\le b\) suy ra \(1/a\ge1/b\), không phải chiều ngược lại.

### 2.5. Cộng các bất đẳng thức

Nếu \(a_i\le b_i\) với mọi \(i\), thì:

\[
\sum_{i=1}^{n}a_i\le\sum_{i=1}^{n}b_i.
\]

Đây là phép biến đổi cốt lõi khi chặn tổng chi phí. Nếu mỗi vòng lặp có chi phí \(c_i\le u_i\), tổng chi phí không vượt quá \(\sum_i u_i\).

## 3. Bất đẳng thức tam giác và giá trị tuyệt đối

Với mọi số thực \(x,y\):

\[
|x+y|\le |x|+|y|.
\]

Tổng quát hơn:

\[
\left|\sum_{i=1}^{n}x_i\right|
\le
\sum_{i=1}^{n}|x_i|.
\]

Bất đẳng thức này cho phép chặn độ lớn của tổng bằng tổng độ lớn từng thành phần, kể cả khi các thành phần có dấu khác nhau.

Một dạng thường dùng để chặn sai số là:

\[
|x-y|\le |x-z|+|z-y|.
\]

Nó nói rằng khoảng cách từ \(x\) đến \(y\) không lớn hơn tổng khoảng cách đi qua một điểm trung gian \(z\).

### Ví dụ: sai số tích lũy

Giả sử một phép tính lặp tạo ra các sai số \(e_1,e_2,\ldots,e_n\). Sai số tổng \(E=\sum_i e_i\) thỏa:

\[
|E|
\le
\sum_{i=1}^{n}|e_i|.
\]

Nếu mỗi bước có \(|e_i|\le\varepsilon\), thì:

\[
|E|\le n\varepsilon.
\]

Đây là một cận đơn giản cho sai số tích lũy. Nó có thể lỏng nếu các sai số triệt tiêu nhau, nhưng luôn đúng mà không cần giả định dấu hoặc tính độc lập.

## 4. Bất đẳng thức trung bình cộng – trung bình nhân (AM–GM)

Với \(n\) số thực không âm \(x_1,\ldots,x_n\), ta có:

\[
\boxed{
\frac{x_1+x_2+\cdots+x_n}{n}
\ge
\sqrt[n]{x_1x_2\cdots x_n}
}
\]

Hay tương đương:

\[
x_1+x_2+\cdots+x_n
\ge n(x_1x_2\cdots x_n)^{1/n}.
\]

Điều kiện quan trọng: tất cả \(x_i\) phải không âm. Dấu bằng xảy ra khi và chỉ khi tất cả các số bằng nhau.

### 4.1. Dạng hai số

Với \(a,b\ge0\):

\[
a+b\ge2\sqrt{ab}.
\]

Ví dụ, nếu \(x>0\), thì:

\[
x+\frac{1}{x}\ge2.
\]

Vì \(x\) và \(1/x\) đều dương và tích bằng 1.

### 4.2. Dùng AM–GM để chặn tích

Nếu tổng \(x_1+\cdots+x_n=S\) cố định và các biến không âm, AM–GM cho:

\[
x_1x_2\cdots x_n\le\left(\frac{S}{n}\right)^n.
\]

Nghĩa là với tổng cố định, tích đạt giá trị lớn nhất khi các biến bằng nhau.

### 4.3. Ví dụ trong phân tích thuật toán

Giả sử một thuật toán chia đầu vào thành \(a\) phần có kích thước \(n_1,\ldots,n_a\), với tổng kích thước:

\[
n_1+\cdots+n_a=n.
\]

Nếu cần chặn tích kích thước các phần, AM–GM cho:

\[
n_1n_2\cdots n_a\le\left(\frac{n}{a}\right)^a.
\]

Cận này hữu ích khi phân tích số cách chọn hoặc số cấu hình tạo bởi nhiều nhóm có tổng kích thước cố định.

Không được dùng AM–GM trực tiếp nếu có biến âm. Khi có số hạng bằng 0, bất đẳng thức vẫn đúng, nhưng biểu thức căn và điều kiện dấu cần được xử lý đúng.

## 5. Bất đẳng thức Cauchy–Schwarz

Với hai dãy số thực \(a_1,\ldots,a_n\) và \(b_1,\ldots,b_n\):

\[
\boxed{
\left(\sum_{i=1}^{n}a_ib_i\right)^2
\le
\left(\sum_{i=1}^{n}a_i^2\right)
\left(\sum_{i=1}^{n}b_i^2\right)
}
\]

Bất đẳng thức đúng với mọi số thực. Dấu bằng xảy ra khi hai vectơ phụ thuộc tuyến tính, tức tồn tại hằng số \(\lambda\) sao cho \(a_i=\lambda b_i\) với mọi \(i\), hoặc một trong hai vectơ là vectơ không.

Một dạng quen thuộc khi chọn \(b_i=1\):

\[
\left(\sum_{i=1}^{n}a_i\right)^2
\le
n\sum_{i=1}^{n}a_i^2.
\]

Suy ra dạng luôn an toàn:

\[
\left|\sum_{i=1}^{n}a_i\right|
\le
\sqrt{n\sum_{i=1}^{n}a_i^2}.
\]

### 5.1. Chặn tổng các giá trị không đồng đều

Với \(n\) giá trị \(a_i\), nếu biết tổng bình phương \(\sum_i a_i^2\), Cauchy–Schwarz cho phép chặn tổng tuyệt đối mà không cần biết từng giá trị:

\[
\sum_{i=1}^{n}|a_i|
\le
\sqrt{n\sum_{i=1}^{n}a_i^2}.
\]

Ở đây ta áp dụng bất đẳng thức cho dãy \(|a_i|\) và dãy toàn số 1.

### 5.2. Ví dụ: chặn tổng tích

Nếu \(a_i,b_i\) là các số thực, ta có:

\[
\sum_i a_ib_i
\le
\sqrt{\sum_i a_i^2}\sqrt{\sum_i b_i^2}.
\]

Trong phân tích thuật toán, dạng này hữu ích khi tổng chi phí có dạng tích của hai đại lượng theo từng phần tử, nhưng ta chỉ biết tổng bình phương của mỗi dãy.

Ví dụ, nếu \(a_i\) là số thao tác của thành phần thứ \(i\) và \(b_i\) là trọng số, Cauchy–Schwarz chặn tổng chi phí có trọng số. Cần kiểm tra các tổng bình phương có hữu hạn và đã được chặn theo kích thước đầu vào hay chưa.

## 6. Bất đẳng thức Bernoulli

Với số nguyên \(r\ge1\) và \(x\ge-1\), bất đẳng thức Bernoulli có dạng:

\[
\boxed{(1+x)^r\ge1+rx}
\]

Đối với \(x\ge0\), dạng này cũng đúng với số thực \(r\ge1\). Trong phân tích thuật toán, thường gặp trường hợp \(x\ge0\) và \(r\) là số nguyên.

### 6.1. Ví dụ: chứng minh tăng trưởng mũ

Với \(x\ge0\), ta có:

\[
(1+x)^r\ge1+rx.
\]

Nếu chọn \(x=1\), thu được \(2^r\ge1+r\). Cận này cho thấy hàm mũ tăng ít nhất nhanh hơn tuyến tính, dù để chứng minh một quan hệ tiệm cận chặt hơn ta có thể cần lập luận bổ sung.

### 6.2. Một bất đẳng thức nghịch đảo đơn giản

Với \(x\ge0\):

\[
\frac{1}{1+x}\le1.
\]

Với \(0\le x\le1\), ta cũng có:

\[
1-x\le\frac{1}{1+x}.
\]

Thật vậy, nhân hai vế với \(1+x>0\) dẫn đến \(1-x^2\le1\), tương đương \(-x^2\le0\).

Không nên áp dụng một dạng Bernoulli cho số mũ âm hoặc cơ số âm nếu chưa chứng minh miền xác định và chiều bất đẳng thức tương ứng.

## 7. Bất đẳng thức logarit và hàm mũ

Logarit và hàm mũ xuất hiện thường xuyên khi phân tích số mức đệ quy, tăng trưởng theo cấp số nhân và các tổng có dạng nghịch đảo.

### 7.1. Logarit bị chặn bởi đường thẳng

Với \(x>-1\):

\[
\boxed{\ln(1+x)\le x}
\]

Dấu bằng xảy ra tại \(x=0\). Có thể chứng minh bằng cách xét hàm:

\[
g(x)=x-\ln(1+x).
\]

Ta có \(g(0)=0\) và:

\[
g'(x)=1-\frac{1}{1+x}=\frac{x}{1+x}.
\]

Hàm giảm trên \((-1,0)\) và tăng trên \((0,+\infty)\), nên đạt giá trị nhỏ nhất bằng 0 tại \(x=0\).

Với \(x\ge0\), một cận dưới hữu ích là:

\[
\frac{x}{1+x}\le\ln(1+x).
\]

Có thể chứng minh bằng cách xét \(h(x)=\ln(1+x)-x/(1+x)\), có \(h(0)=0\) và \(h'(x)=x/(1+x)^2\ge0\).

Kết hợp hai cận:

\[
\frac{x}{1+x}\le\ln(1+x)\le x
\qquad(x\ge0).
\]

### 7.2. Hàm mũ luôn nằm trên tiếp tuyến

Với mọi số thực \(x\):

\[
\boxed{1+x\le e^x}
\]

Đây là một dạng của bất đẳng thức tiếp tuyến cho hàm mũ. Khi \(x\) nhỏ, hai vế gần nhau; khi \(x\) tăng, hàm mũ tăng nhanh hơn đường thẳng.

Nếu \(x\ge0\), có thể suy ra:

\[
(1+x)^n\le e^{nx}
\]

bằng cách áp dụng \(1+x\le e^x\) rồi nâng hai vế không âm lên lũy thừa nguyên \(n\).

Dạng này hữu ích khi một tích nhiều thừa số có thể được chuyển thành hàm mũ của tổng.

### 7.3. So sánh cơ số logarit

Với \(a>0\), \(a\ne1\), \(x>0\):

\[
\log_a x=\frac{\ln x}{\ln a}.
\]

Nếu \(a>1\), \(\ln a>0\); nếu \(0<a<1\), \(\ln a<0\). Do đó, khi đổi cơ số và nhân hoặc chia bất đẳng thức, phải xét dấu của \(\ln a\).

Trong phân tích tiệm cận, với các cơ số cố định lớn hơn 1:

\[
\log_a n=\Theta(\log_b n)
\]

với mọi \(a,b>1\). Sự khác biệt chỉ là hệ số hằng.

## 8. Tổng hình học

Với \(r\ne1\):

\[
1+r+r^2+\cdots+r^k=\frac{r^{k+1}-1}{r-1}.
\]

Các trường hợp cần nhớ:

- Nếu \(r>1\), tổng có bậc \(\Theta(r^k)\).
- Nếu \(0\le r<1\), tổng bị chặn trên bởi \(1/(1-r)\), độc lập với \(k\).
- Nếu \(r=1\), tổng bằng \(k+1\).

Với \(0\le r<1\), tổng vô hạn hội tụ:

\[
\sum_{i=0}^{\infty}r^i=\frac{1}{1-r}.
\]

### 8.1. Ví dụ: vòng lặp tăng gấp đôi

Xét đoạn mã:

~~~text
i = 1
while i <= n:
    do_constant_work()
    i = 2 * i
~~~

Các giá trị của biến đếm là \(1,2,4,\ldots,2^k\). Vòng lặp dừng khi \(2^k>n\), do đó số lần lặp là \(\lfloor\log_2 n\rfloor+1\) với \(n\ge1\). Thời gian là \(\Theta(\log n)\).

### 8.2. Ví dụ: tổng chi phí tăng theo cấp số nhân

Nếu chi phí mức \(i\) là \(3^i\) với \(i=0,\ldots,k\), tổng là:

\[
1+3+\cdots+3^k=\frac{3^{k+1}-1}{2}
=\Theta(3^k).
\]

Tổng bị chi phối bởi số hạng cuối. Ngược lại, nếu chi phí mức \(i\) là \(1/2^i\), tổng từ mức 0 đến \(k\) nhỏ hơn 2 và bị chặn bởi hằng số.

Không được nói mọi tổng hình học đều có bậc bằng số hạng cuối. Kết quả phụ thuộc vào việc công bội lớn hơn, bằng hay nhỏ hơn 1.

## 9. Tổng điều hòa và so sánh tích phân

Tổng điều hòa là:

\[
H_n=\sum_{i=1}^{n}\frac1i.
\]

Nó tăng theo logarit. Với mọi \(n\ge1\):

\[
\boxed{
\ln(n+1)\le H_n\le1+\ln n
}
\]

Do đó:

\[
H_n=\Theta(\log n).
\]

### 9.1. Ý tưởng so sánh tích phân

Hàm \(f(x)=1/x\) dương và giảm trên \((0,+\infty)\). Với \(i\ge1\), ta có:

\[
\int_i^{i+1}\frac{1}{x}\,dx
\le
\frac1i.
\]

Cộng từ \(i=1\) đến \(n\):

\[
\int_1^{n+1}\frac{1}{x}\,dx
\le H_n.
\]

Suy ra:

\[
\ln(n+1)\le H_n.
\]

Để có cận trên, với \(i\ge2\):

\[
\frac1i\le\int_{i-1}^{i}\frac1x\,dx.
\]

Cộng các số hạng:

\[
H_n
=1+\sum_{i=2}^{n}\frac1i
\le1+\int_1^n\frac1x\,dx
=1+\ln n.
\]

### 9.2. Ứng dụng: vòng lặp lồng nhau không đều

Xét đoạn mã:

~~~text
for i = 1 to n:
    for j = 1 to floor(n / i):
        do_constant_work()
~~~

Số lần thực hiện thân trong là:

\[
\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor.
\]

Vì \(\lfloor x\rfloor\le x\):

\[
\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor
\le
n\sum_{i=1}^{n}\frac1i
=nH_n
=O(n\log n).
\]

Mặt khác, với \(1\le i\le n\), ta có \(\lfloor n/i\rfloor\ge n/(2i)\). Vì thế tổng cũng ít nhất là:

\[
\frac n2 H_n=\Omega(n\log n).
\]

Do đó tổng có bậc \(\Theta(n\log n)\).

## 10. Chặn tổng bằng tích phân

Nếu \(f(x)\) không âm và giảm trên \([1,\infty)\), tổng và tích phân có quan hệ:

\[
\int_1^{n+1}f(x)\,dx
\le
\sum_{i=1}^{n}f(i)
\le
f(1)+\int_1^n f(x)\,dx.
\]

Công thức này hữu ích khi tổng khó tính trực tiếp nhưng nguyên hàm dễ tìm.

### 10.1. Tổng lũy thừa nghịch đảo

Với \(p>0\), xét:

\[
S_p(n)=\sum_{i=1}^{n}\frac{1}{i^p}.
\]

- Nếu \(p>1\), tổng bị chặn bởi một hằng số khi \(n\to\infty\).
- Nếu \(p=1\), tổng có bậc \(\Theta(\log n)\).
- Nếu \(0<p<1\), tổng có bậc \(\Theta(n^{1-p})\).

Các kết luận này có thể suy ra bằng so sánh tích phân với hàm \(x^{-p}\).

### 10.2. Tổng lũy thừa dương

Với \(p\ge0\):

\[
\sum_{i=1}^{n}i^p=\Theta(n^{p+1}).
\]

Một cận trên đơn giản là \(n\cdot n^p=n^{p+1}\). Để có cận dưới, chỉ cần xét các chỉ số \(i\) từ \(\lceil n/2\rceil\) đến \(n\). Có \(\Theta(n)\) số hạng và mỗi số hạng ít nhất \((n/2)^p\), nên tổng ít nhất là \(\Omega(n^{p+1})\).

## 11. Bất đẳng thức trong phân tích vòng lặp và truy hồi

Các bất đẳng thức thường xuất hiện khi chuyển cấu trúc chương trình thành một tổng.

### 11.1. Vòng lặp với số lần giảm một lượng cố định

Nếu biến đếm bắt đầu ở \(n\) và giảm mỗi lần một lượng \(d>0\), số lần lặp không vượt quá:

\[
\left\lceil\frac{n}{d}\right\rceil.
\]

Nếu \(d\) là hằng số, số lần lặp là \(O(n)\). Nếu \(d\) phụ thuộc \(n\), phải giữ biểu thức \(n/d\) và xem xét điều kiện dừng chính xác.

### 11.2. Vòng lặp giảm theo tỉ lệ

Nếu mỗi vòng thay \(x\) bằng \(x/c\), với \(c>1\), sau \(k\) vòng:

\[
x_k=\frac{n}{c^k}.
\]

Dừng khi \(x_k<1\), nên \(c^k>n\) và \(k=\Theta(\log n)\).

Nếu thay \(x\) bằng \(\alpha x\), \(0<\alpha<1\), thì:

\[
x_k=\alpha^k n.
\]

Điều kiện dừng tương đương \(\alpha^k n<1\), dẫn đến \(k=\Theta(\log n)\) khi \(\alpha\) là hằng số cố định.

### 11.3. Chặn tổng chi phí trong cây đệ quy

Giả sử chi phí mức \(i\) là:

\[
C_i=a^i f(n/b^i).
\]

Tổng chi phí là:

\[
T(n)=\sum_{i=0}^{L-1}C_i+C_{\mathrm{leaf}}.
\]

Nếu có thể chứng minh \(C_{i+1}\le qC_i\) với \(0\le q<1\), tổng các mức bị chặn bởi:

\[
\sum_{i=0}^{L-1}C_i
\le
C_0\sum_{i=0}^{\infty}q^i
=\frac{C_0}{1-q}.
\]

Nếu ngược lại \(C_{i+1}\ge qC_i\) với \(q>1\), các mức cuối có thể chi phối tổng. Cần kiểm tra tỉ số giữa hai mức và chi phí lá trước khi kết luận.

## 12. Bất đẳng thức xác suất cơ bản

Một số bất đẳng thức cũng giúp phân tích thuật toán ngẫu nhiên. Với biến ngẫu nhiên không âm \(X\), Markov cho:

\[
\boxed{
\Pr(X\ge t)\le\frac{\mathbb{E}[X]}{t}
}
\qquad(t>0).
\]

Điều kiện \(X\ge0\) là thiết yếu. Nếu biến có thể âm, không thể áp dụng trực tiếp bất đẳng thức này.

Nếu \(X\) có phương sai hữu hạn, Chebyshev cho:

\[
\Pr(|X-\mathbb{E}[X]|\ge t)
\le
\frac{\operatorname{Var}(X)}{t^2}.
\]

Chebyshev không yêu cầu phân phối chuẩn hoặc tính độc lập, nhưng cần phương sai hữu hạn. Nếu các biến ngẫu nhiên độc lập và có điều kiện phù hợp, có thể dùng các cận mạnh hơn như Chernoff; không được áp dụng Chernoff chỉ vì biến là biến ngẫu nhiên mà chưa kiểm tra giả định độc lập hoặc dạng phụ thuộc được cho phép.

### Ví dụ: dùng Markov để chặn xác suất vượt ngưỡng

Giả sử số lần thử \(X\) là biến ngẫu nhiên không âm và \(\mathbb{E}[X]\le 20\). Khi đó:

\[
\Pr(X\ge100)\le\frac{20}{100}=0.2.
\]

Đây là một cận trên xác suất, không phải khẳng định xác suất đúng bằng 0.2. Cận có thể lỏng, nhưng vẫn đúng theo giả định đã nêu.

## 13. Cách chọn bất đẳng thức phù hợp

Khi cần chứng minh một cận, hãy xem cấu trúc biểu thức trước:

| Dạng biểu thức | Công cụ thường phù hợp | Điều kiện cần kiểm tra |
|---|---|---|
| Tổng các giá trị tuyệt đối | Bất đẳng thức tam giác | Có cần lấy trị tuyệt đối toàn tổng không? |
| Tổng và tích các số không âm | AM–GM | Tất cả biến có không âm không? |
| Tổng tích của hai dãy | Cauchy–Schwarz | Có các tổng bình phương hữu hạn và bị chặn không? |
| Lũy thừa của \(1+x\) | Bernoulli | Miền của \(x\), số mũ và cơ số có hợp lệ không? |
| Logarit của \(1+x\) | \(\ln(1+x)\le x\) | \(x>-1\) và logarit có xác định không? |
| Tích nhiều thừa số gần 1 | \(1+x\le e^x\) | Các thừa số có không âm và phép nâng lũy thừa hợp lệ không? |
| Tổng theo cấp số nhân | Công thức tổng hình học | Công bội nhỏ hơn, bằng hay lớn hơn 1? |
| Tổng của hàm giảm | So sánh tích phân | Hàm có không âm, liên tục và giảm trên khoảng xét không? |
| Xác suất vượt ngưỡng | Markov hoặc Chebyshev | Biến có không âm hoặc phương sai hữu hạn không? |

Không cần chọn bất đẳng thức phức tạp nhất. Một cận đơn giản nhưng đúng, dễ kiểm tra và đủ chặt thường tốt hơn một phép biến đổi tinh vi có giả thiết không rõ.

## 14. Quy trình chứng minh một cận

Khi viết một chứng minh dùng bất đẳng thức, có thể theo trình tự:

1. **Định nghĩa đại lượng cần chặn.** Viết rõ tổng, tích, xác suất hoặc số lần lặp.
2. **Nêu miền giá trị.** Các biến là số nguyên hay số thực? Không âm hay có thể âm? Có bằng 0 được không?
3. **Chọn bất đẳng thức.** Xác định dạng biểu thức phù hợp với giả thiết đang có.
4. **Kiểm tra chiều.** Nếu nhân hoặc chia, xác định dấu của thừa số; nếu áp dụng hàm, kiểm tra tính đơn điệu.
5. **Thay các cận đã biết.** Ghi rõ mỗi bất đẳng thức được dùng cho số hạng nào.
6. **Cộng hoặc nhân các cận.** Chỉ cộng các bất đẳng thức cùng chiều; khi nhân, cần kiểm tra các thừa số không âm.
7. **Rút gọn theo kích thước đầu vào.** Dùng tổng hình học, tổng điều hòa hoặc tích phân nếu cần.
8. **Kiểm tra độ chặt.** Nếu cần kết luận \(\Theta\), phải chứng minh cả cận trên và cận dưới.
9. **Xem xét trường hợp biên.** Kiểm tra \(n=0\), \(n=1\), biến bằng 0 hoặc dấu bằng nếu chúng thuộc miền bài toán.

Một phép chứng minh có thể đúng nhưng cho cận lỏng. Chẳng hạn, từ \(n\le n^2\) với \(n\ge1\), ta suy ra \(O(n^2)\), nhưng nếu đại lượng thực sự là \(n\), cận \(O(n)\) hữu ích hơn. Muốn tìm bậc tiệm cận, cần cố gắng giữ cận sát nhất có thể.

## 15. Những lỗi thường gặp

- **Nhân hoặc chia mà không xét dấu.** Chia cho biểu thức có thể âm làm đảo chiều bất đẳng thức.
- **Bình phương hai vế tùy tiện.** Bình phương chỉ bảo toàn thứ tự khi đã kiểm soát dấu hoặc trị tuyệt đối.
- **Dùng AM–GM với biến âm.** AM–GM yêu cầu các số không âm.
- **Quên điều kiện của Cauchy–Schwarz.** Bất đẳng thức đúng với các dãy thực hữu hạn, nhưng cần biết các tổng bình phương để rút ra cận hữu ích.
- **Áp dụng Bernoulli sai miền.** Cần kiểm tra cơ số \(1+x\), dấu của \(x\) và số mũ.
- **Dùng \(\ln(1+x)\le x\) khi logarit không xác định.** Điều kiện là \(x>-1\).
- **Coi mọi tổng hình học đều bị chi phối bởi số hạng cuối.** Điều này chỉ đúng theo dạng tăng khi công bội lớn hơn 1.
- **Dùng so sánh tích phân cho hàm không đơn điệu mà không chia khoảng.** Công thức tổng–tích phân cần giả thiết về tính đơn điệu và dấu.
- **Kết luận cận chặt từ một phía.** Chứng minh \(O(g(n))\) chưa đủ để kết luận \(\Theta(g(n))\).
- **Bỏ qua hằng số và ngưỡng bắt đầu.** Ký pháp tiệm cận chỉ yêu cầu bất đẳng thức đúng từ một \(n_0\) đủ lớn, nhưng hằng số và ngưỡng phải tồn tại.
- **Áp dụng cận xác suất thiếu giả thiết.** Markov cần biến không âm; Chebyshev cần phương sai hữu hạn; các cận mạnh hơn có điều kiện riêng.
- **Rút gọn quá sớm.** Giữ biểu thức tổng rõ ràng trước khi dùng ký pháp \(O\), \(\Omega\), \(\Theta\).

## 16. Bài tập tự kiểm tra

### Bài 1: Quy tắc đảo chiều

Biết \(a\le b\) và \(c<0\). Bất đẳng thức nào đúng sau khi nhân hai vế với \(c\)?

**Lời giải.**

\[
ca\ge cb.
\]

Chiều phải đảo vì \(c\) âm.

### Bài 2: AM–GM

Với \(x>0\), chứng minh:

\[
x+\frac{4}{x}\ge4.
\]

**Lời giải.** Áp dụng AM–GM cho hai số không âm \(x\) và \(4/x\):

\[
x+\frac4x
\ge2\sqrt{x\cdot\frac4x}
=4.
\]

Dấu bằng khi \(x=2\).

### Bài 3: Cauchy–Schwarz

Chứng minh với các số thực \(a_1,\ldots,a_n\):

\[
\left(\sum_{i=1}^{n}a_i\right)^2
\le n\sum_{i=1}^{n}a_i^2.
\]

**Lời giải.** Áp dụng Cauchy–Schwarz với \(b_i=1\):

\[
\left(\sum_i a_i\cdot1\right)^2
\le
\left(\sum_i a_i^2\right)
\left(\sum_i1^2\right)
=n\sum_i a_i^2.
\]

### Bài 4: Tổng điều hòa

Dùng so sánh tích phân để giải thích vì sao:

\[
\sum_{i=1}^{n}\frac1i=O(\log n).
\]

**Lời giải.** Hàm \(1/x\) dương và giảm trên \([1,\infty)\), do đó:

\[
H_n\le1+\int_1^n\frac1x\,dx
=1+\ln n.
\]

Suy ra \(H_n=O(\log n)\).

### Bài 5: Vòng lặp nhân đôi

Một vòng lặp bắt đầu với \(i=1\), mỗi lần nhân \(i\) với 3 và dừng khi \(i>n\). Hãy xác định số lần lặp theo \(n\).

**Lời giải.** Sau \(k\) lần, \(i=3^k\). Điều kiện dừng là \(3^k>n\), nên \(k>\log_3 n\). Số lần lặp là \(\lfloor\log_3 n\rfloor+1\) với \(n\ge1\), do đó thời gian là \(\Theta(\log n)\).

### Bài 6: Markov

Biến ngẫu nhiên không âm \(X\) có kỳ vọng bằng 12. Hãy tìm cận trên cho \(\Pr(X\ge60)\).

**Lời giải.** Theo Markov:

\[
\Pr(X\ge60)\le\frac{\mathbb{E}[X]}{60}
=\frac{12}{60}=0.2.
\]

Đây là cận trên, không nhất thiết là xác suất chính xác.

## 17. Kết luận

Bất đẳng thức là công cụ để biến một biểu thức khó phân tích thành cận có thể kiểm soát. Bất đẳng thức tam giác xử lý tổng có dấu; AM–GM liên hệ tổng và tích của các số không âm; Cauchy–Schwarz chặn tổng tích; Bernoulli và các bất đẳng thức logarit – hàm mũ hỗ trợ so sánh tăng trưởng; tổng hình học, tổng điều hòa và so sánh tích phân giúp đánh giá chi phí qua nhiều vòng lặp hoặc mức đệ quy. Markov và Chebyshev hỗ trợ chặn xác suất khi các giả thiết tương ứng được thỏa mãn.

Trước mỗi phép biến đổi, hãy kiểm tra miền giá trị, dấu, tính đơn điệu và điều kiện của bất đẳng thức. Sau khi có cận trên, hãy tự hỏi liệu cần thêm cận dưới để kết luận \(\Theta\) hay không. Việc công bố rõ giả thiết và giữ đúng chiều bất đẳng thức giúp kết quả phân tích thuật toán vừa chặt chẽ vừa có thể kiểm chứng.
