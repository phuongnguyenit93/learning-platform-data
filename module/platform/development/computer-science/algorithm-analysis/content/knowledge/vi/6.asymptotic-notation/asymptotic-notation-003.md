# Định nghĩa Θ và điều kiện có cận chặt

Khi phân tích một thuật toán, ta thường muốn biết chi phí tăng trưởng ở bậc nào khi kích thước đầu vào tăng. Một cận trên cho biết chi phí không tăng nhanh hơn một mức nhất định; một cận dưới cho biết chi phí không thể nhỏ hơn một mức nhất định. Khi hai cận có cùng bậc, ta có **cận chặt tiệm cận**, ký hiệu \(\Theta\).

Ký hiệu \(\Theta\) giúp trả lời câu hỏi: từ một kích thước đầu vào đủ lớn trở đi, hàm chi phí có bị chặn cả phía trên lẫn phía dưới bởi các hằng số nhân với cùng một hàm mốc hay không?

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ xây dựng định nghĩa hình thức, liên hệ \(\Theta\) với \(O\) và \(\Omega\), học cách chứng minh bằng hai hằng số và một ngưỡng, rồi áp dụng vào các vòng lặp, tổng và thuật toán cụ thể.

Sau bài học, bạn có thể:

- Phát biểu định nghĩa \(\Theta(g(n))\) bằng hằng số \(c_1,c_2\) và ngưỡng \(n_0\).
- Giải thích vì sao cần đồng thời cận trên và cận dưới.
- Chứng minh một hàm thuộc \(\Theta(g(n))\) bằng bất đẳng thức.
- Bác bỏ một khẳng định \(\Theta\) khi một trong hai phía không thể thỏa mãn.
- Phân biệt cận chặt tiệm cận với đẳng thức chính xác hoặc tương đương tiệm cận.
- Dùng \(\Theta\) để mô tả thời gian và bộ nhớ của thuật toán với giả thiết rõ ràng.

## 1. Ý nghĩa của cận chặt tiệm cận

Giả sử thời gian chạy của một thuật toán được mô hình hóa bởi:

\[
T(n)=5n^2+8n+12,
\]

trong đó \(n\) là kích thước đầu vào. Khi \(n\) lớn, số hạng \(5n^2\) chi phối tốc độ tăng trưởng; hai số hạng còn lại có bậc thấp hơn.

Ta có thể chứng minh tồn tại các hằng số dương \(c_1,c_2\) và một ngưỡng \(n_0\) sao cho:

\[
c_1n^2\leq T(n)\leq c_2n^2
\quad\text{với mọi }n\geq n_0.
\]

Khi điều này đúng, ta viết:

\[
T(n)=\Theta(n^2).
\]

Kết luận này nói rằng chi phí tăng cùng bậc với \(n^2\), xét theo các hệ số nhân cố định. Nó cung cấp nhiều thông tin hơn một cận trên đơn lẻ như \(T(n)=O(n^3)\).

Cận chặt không cho biết chính xác thời gian chạy bằng bao nhiêu giây, cũng không xác định hằng số thực thi trên máy thật. Nó mô tả bậc tăng trưởng của hàm chi phí trong mô hình đã chọn.

## 2. Định nghĩa hình thức

Cho hai hàm \(f(n)\) và \(g(n)\), trong đó \(g(n)\) dương từ một ngưỡng nào đó trở đi. Với các hàm chi phí không âm, ta nói:

\[
f(n)=\Theta(g(n))
\]

nếu tồn tại các hằng số \(c_1>0\), \(c_2>0\) và \(n_0\) sao cho:

\[
\boxed{
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\quad\text{với mọi }n\geq n_0
}
\]

Nếu miền của \(n\) là số nguyên dương, \(n_0\) thường được chọn là một số nguyên dương. Điều quan trọng là \(c_1,c_2,n_0\) phải cố định sau khi chọn; chúng không được thay đổi theo từng giá trị \(n\).

Với hàm có thể nhận giá trị âm, một dạng tổng quát dùng trị tuyệt đối:

\[
f(n)=\Theta(g(n))
\iff
\exists c_1,c_2>0,\ n_0:
\quad
c_1|g(n)|\leq |f(n)|\leq c_2|g(n)|
\]

với mọi \(n\geq n_0\), đồng thời \(g(n)\) không bằng \(0\) từ một ngưỡng nào đó trở đi. Trong phân tích thuật toán, hàm chi phí thường không âm, nên ta chủ yếu dùng định nghĩa không có trị tuyệt đối.

### Vai trò của từng thành phần

| Thành phần | Ý nghĩa | Yêu cầu |
|---|---|---|
| \(f(n)\) | Hàm chi phí cần phân tích | Thường là số phép toán, thời gian mô hình hóa hoặc bộ nhớ |
| \(g(n)\) | Hàm mốc để so sánh | Dương từ một ngưỡng trở đi trong định nghĩa thông dụng |
| \(c_1\) | Hệ số tạo cận dưới | Hằng số dương, không phụ thuộc vào \(n\) |
| \(c_2\) | Hệ số tạo cận trên | Hằng số dương, không phụ thuộc vào \(n\) |
| \(n_0\) | Ngưỡng bắt đầu áp dụng hai cận | Cả hai bất đẳng thức phải đúng với mọi \(n\geq n_0\) |

Ta có thể hình dung:

\[
\underbrace{c_1g(n)}_{\text{cận dưới}}
\ \leq\
\underbrace{f(n)}_{\text{hàm cần chặn}}
\ \leq\
\underbrace{c_2g(n)}_{\text{cận trên}}.
\]

Cận dưới bảo đảm hàm không nhỏ hơn một bội dương của \(g(n)\); cận trên bảo đảm hàm không lớn hơn một bội cố định của \(g(n)\). Cả hai cùng đúng thì \(f\) và \(g\) có cùng bậc tăng trưởng.

### Thứ tự lượng từ rất quan trọng

Định nghĩa có cấu trúc:

\[
\exists c_1>0,\ \exists c_2>0,\ \exists n_0:
\quad
\forall n\geq n_0,\ 
c_1g(n)\leq f(n)\leq c_2g(n).
\]

Nghĩa là ta chọn ba hằng số trước, rồi bất đẳng thức phải đúng cho tất cả đầu vào nằm sau ngưỡng. Không được chọn một \(c_1\), \(c_2\) khác nhau cho mỗi \(n\).

Không cần tìm các hằng số tối ưu hoặc ngưỡng nhỏ nhất. Một bộ giá trị hợp lệ là đủ để chứng minh.

## 3. Quan hệ giữa Θ, O và Ω

Ba ký hiệu mô tả các loại cận khác nhau:

| Ký hiệu | Điều kiện điển hình | Ý nghĩa |
|---|---|---|
| \(O(g(n))\) | \(f(n)\leq c_2g(n)\) từ một ngưỡng trở đi | Cận trên tiệm cận |
| \(\Omega(g(n))\) | \(f(n)\geq c_1g(n)\) từ một ngưỡng trở đi | Cận dưới tiệm cận |
| \(\Theta(g(n))\) | \(c_1g(n)\leq f(n)\leq c_2g(n)\) từ một ngưỡng trở đi | Cận trên và dưới cùng bậc |

Với các hàm không âm và \(g(n)\) dương từ một ngưỡng trở đi:

\[
\boxed{
f(n)=\Theta(g(n))
\iff
f(n)=O(g(n))
\ \text{và}\
f(n)=\Omega(g(n)).
}
\]

Đây là cách hiểu quan trọng nhất: muốn chứng minh \(\Theta\), ta phải chứng minh cả hai phía.

Nếu chỉ có cận trên, ta chưa biết hàm có thực sự đạt bậc đó hay không. Nếu chỉ có cận dưới, ta chưa biết hàm có tăng nhanh hơn nhiều hay không.

### Ví dụ về cận trên rộng hơn cận chặt

Với \(n\geq 1\):

\[
n^2\leq n^3.
\]

Vì vậy:

\[
n^2=O(n^3).
\]

Nhưng \(n^2\) không thuộc \(\Theta(n^3)\), vì không tồn tại \(c_1>0\) sao cho:

\[
c_1n^3\leq n^2
\]

với mọi \(n\) đủ lớn. Chia hai vế cho \(n^2\) cho \(c_1n\leq 1\), điều không thể đúng khi \(n\) tăng không giới hạn.

Ta có kết luận chính xác hơn:

\[
n^2=\Theta(n^2),
\]

và đồng thời \(n^2=O(n^3)\). Cận \(O(n^3)\) đúng nhưng rộng hơn mức cần thiết.

## 4. Cách chứng minh một hàm thuộc Θ

Một chứng minh trực tiếp thường có năm bước:

1. Xác định \(f(n)\), \(g(n)\) và miền giá trị của \(n\).
2. Tìm một ngưỡng \(n_0\) để các bất đẳng thức đơn giản trở nên đúng.
3. Chứng minh cận dưới \(c_1g(n)\leq f(n)\).
4. Chứng minh cận trên \(f(n)\leq c_2g(n)\).
5. Ghi rõ các hằng số và kết luận theo định nghĩa.

Có thể chứng minh hai phía theo bất kỳ thứ tự nào. Điều quan trọng là không bỏ sót một phía.

### Ví dụ 1: Đa thức bậc hai

Xét:

\[
f(n)=5n^2+3n+8.
\]

Ta muốn chứng minh \(f(n)=\Theta(n^2)\).

Với \(n\geq 1\), các số hạng đều không âm, nên:

\[
5n^2\leq 5n^2+3n+8.
\]

Đây là cận dưới với \(c_1=5\).

Mặt khác, với \(n\geq 1\):

\[
3n\leq 3n^2,\qquad 8\leq 8n^2.
\]

Do đó:

\[
\begin{aligned}
5n^2+3n+8
&\leq 5n^2+3n^2+8n^2\\
&=16n^2.
\end{aligned}
\]

Đây là cận trên với \(c_2=16\).

Chọn \(n_0=1\), ta có:

\[
5n^2\leq f(n)\leq 16n^2
\quad\text{với mọi }n\geq 1.
\]

Vì vậy:

\[
\boxed{5n^2+3n+8=\Theta(n^2).}
\]

### Ví dụ 2: Hàm tuyến tính cộng hằng số

Xét:

\[
f(n)=7n+12.
\]

Với \(n\geq 1\):

\[
7n\leq 7n+12\leq 19n.
\]

Chọn \(c_1=7\), \(c_2=19\), \(n_0=1\). Suy ra:

\[
\boxed{7n+12=\Theta(n).}
\]

### Ví dụ 3: Hàm có logarit

Xét:

\[
f(n)=4n\log_2n+6n,\qquad n\geq 2.
\]

Ta muốn chứng minh \(f(n)=\Theta(n\log n)\).

Vì \(\log_2n\geq 1\) khi \(n\geq 2\), ta có:

\[
4n\log_2n
\leq f(n).
\]

Đó là cận dưới với \(c_1=4\).

Đồng thời:

\[
6n\leq 6n\log_2n,
\]

nên:

\[
f(n)\leq 10n\log_2n.
\]

Chọn \(c_2=10,n_0=2\). Kết luận:

\[
\boxed{4n\log_2n+6n=\Theta(n\log n).}
\]

### Ví dụ 4: Hàm có phần nguyên

Xét:

\[
f(n)=\left\lfloor\frac{n}{2}\right\rfloor.
\]

Với \(n\geq 2\):

\[
\frac{n}{4}\leq
\left\lfloor\frac{n}{2}\right\rfloor
\leq \frac{n}{2}.
\]

Chọn \(c_1=1/4,c_2=1/2,n_0=2\). Do đó:

\[
\boxed{\left\lfloor\frac{n}{2}\right\rfloor=\Theta(n).}
\]

Ví dụ này nhắc rằng phép làm tròn thường không làm đổi bậc tăng trưởng nếu ta tìm được hai cận tuyến tính hợp lệ.

## 5. Dùng tỷ số để kiểm tra điều kiện Θ

Nếu \(g(n)>0\) từ một ngưỡng trở đi, định nghĩa có thể được viết lại bằng cách chia cho \(g(n)\):

\[
f(n)=\Theta(g(n))
\]

khi và chỉ khi tồn tại \(c_1,c_2>0,n_0\) sao cho:

\[
c_1\leq \frac{f(n)}{g(n)}\leq c_2
\quad\text{với mọi }n\geq n_0.
\]

Nói cách khác, tỷ số \(f(n)/g(n)\) phải bị chặn trên và đồng thời bị chặn dưới bởi một số dương.

Cách nhìn này hữu ích khi biểu thức có nhiều số hạng hoặc khi ta biết hành vi giới hạn của tỷ số.

### Trường hợp có giới hạn dương hữu hạn

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=L
\]

với \(0<L<\infty\), thì \(f(n)=\Theta(g(n))\).

Lý do: từ định nghĩa giới hạn, khi \(n\) đủ lớn, tỷ số nằm trong một khoảng dương hữu hạn quanh \(L\). Ví dụ, có thể chọn:

\[
\frac{L}{2}\leq\frac{f(n)}{g(n)}\leq\frac{3L}{2}.
\]

Do đó, chọn \(c_1=L/2,c_2=3L/2\) là đủ.

Ví dụ:

\[
f(n)=3n^2+4n+1,\qquad g(n)=n^2.
\]

Ta có:

\[
\lim_{n\to\infty}\frac{3n^2+4n+1}{n^2}=3.
\]

Vì giới hạn bằng một hằng số dương hữu hạn:

\[
f(n)=\Theta(n^2).
\]

### Giới hạn bằng 0 hoặc vô hạn

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0,
\]

thì \(f(n)\) nhỏ hơn \(g(n)\) theo nghĩa tiệm cận nghiêm ngặt, nên không thể có cận dưới \(c_1g(n)\) với \(c_1>0\). Vì thế \(f(n)\) không thuộc \(\Theta(g(n))\).

Nếu tỷ số tăng tới vô hạn, không thể có cận trên \(c_2g(n)\), nên cũng không thuộc \(\Theta(g(n))\).

Tuy nhiên, giới hạn của tỷ số không tồn tại cũng chưa đủ để kết luận không có \(\Theta\). Tỷ số có thể dao động nhưng vẫn nằm trong một khoảng dương hữu hạn.

### Tỷ số không hội tụ vẫn có thể là Θ

Xét:

\[
f(n)=n\left(2+\frac{(-1)^n}{2}\right),
\qquad g(n)=n.
\]

Tỷ số là:

\[
\frac{f(n)}{g(n)}
=2+\frac{(-1)^n}{2}.
\]

Tỷ số luân phiên giữa \(3/2\) và \(5/2\), nên không có giới hạn. Nhưng:

\[
\frac32n\leq f(n)\leq\frac52n.
\]

Vì vậy:

\[
f(n)=\Theta(n).
\]

Kết luận: điều kiện cần là tỷ số bị chặn trên và bị chặn dưới bởi một hằng số dương, không nhất thiết phải hội tụ.

## 6. Θ không phải là đẳng thức chính xác hay tương đương tiệm cận

Ba cách diễn đạt dưới đây có ý nghĩa khác nhau.

**Đẳng thức chính xác:**

\[
f(n)=g(n)
\]

nghĩa là hai hàm có cùng giá trị tại mọi \(n\) trong miền đang xét.

**Cận chặt tiệm cận:**

\[
f(n)=\Theta(g(n))
\]

nghĩa là hai hàm chặn nhau trong phạm vi các hệ số nhân dương cố định từ một ngưỡng trở đi.

**Tương đương tiệm cận:**

\[
f(n)\sim g(n)
\]

nghĩa là:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=1.
\]

Tương đương tiệm cận mạnh hơn \(\Theta\). Nếu \(f(n)\sim g(n)\) và \(g(n)\) dương từ một ngưỡng trở đi, thì chắc chắn \(f(n)=\Theta(g(n))\). Chiều ngược lại không nhất thiết đúng.

Ví dụ:

\[
3n^2+4n+1=\Theta(n^2),
\]

nhưng:

\[
\frac{3n^2+4n+1}{n^2}\to 3,
\]

chứ không tiến tới \(1\). Do đó, hàm này không tương đương tiệm cận với \(n^2\), dù nó có cùng bậc \(\Theta(n^2)\).

Trong phân tích thuật toán, \(\Theta\) thường đủ để mô tả tốc độ tăng trưởng mà không cần xác định hệ số chính xác.

## 7. Những tính chất hữu ích của Θ

### 7.1. Tính đối xứng

Nếu \(f(n)=\Theta(g(n))\), thì \(g(n)=\Theta(f(n))\), với điều kiện hai hàm dương từ một ngưỡng trở đi.

Thật vậy, từ:

\[
c_1g(n)\leq f(n)\leq c_2g(n),
\]

ta suy ra:

\[
\frac{1}{c_2}f(n)\leq g(n)\leq\frac{1}{c_1}f(n).
\]

Hai hàm có thể chặn nhau theo hai chiều.

### 7.2. Tính bắc cầu

Nếu:

\[
f(n)=\Theta(g(n))
\quad\text{và}\quad
g(n)=\Theta(h(n)),
\]

thì:

\[
f(n)=\Theta(h(n)).
\]

Giả sử:

\[
a_1g(n)\leq f(n)\leq a_2g(n)
\]

và:

\[
b_1h(n)\leq g(n)\leq b_2h(n).
\]

Thay cận của \(g(n)\) vào, ta được:

\[
a_1b_1h(n)\leq f(n)\leq a_2b_2h(n).
\]

Tích các hằng số vẫn là hằng số dương, nên điều kiện \(\Theta\) được thỏa mãn.

### 7.3. Nhân với hằng số dương

Nếu \(f(n)=\Theta(g(n))\) và \(a>0\) là hằng số, thì:

\[
af(n)=\Theta(g(n)).
\]

Hệ số \(a\) chỉ làm thay đổi các hằng số cận, không làm đổi bậc tăng trưởng.

### 7.4. Cộng hai hàm không âm

Nếu \(f(n)=\Theta(g(n))\), \(h(n)=\Theta(k(n))\), và các hàm đều không âm từ một ngưỡng trở đi, với \(g(n)+k(n)\) dương từ một ngưỡng trở đi, thì:

\[
f(n)+h(n)=\Theta(g(n)+k(n)).
\]

Một hệ quả thường dùng là nếu \(f,g\) không âm và \(\max\{f(n),g(n)\}\) dương từ một ngưỡng trở đi thì:

\[
f(n)+g(n)=\Theta(\max\{f(n),g(n)\}).
\]

Vì tổng không nhỏ hơn số hạng lớn nhất và không lớn hơn hai lần số hạng lớn nhất:

\[
\max\{f(n),g(n)\}
\leq f(n)+g(n)
\leq 2\max\{f(n),g(n)\}.
\]

Đây là cơ sở để rút gọn tổng chi phí của các đoạn chương trình chạy nối tiếp.

### 7.5. Thay đổi logarit theo cơ số cố định

Với \(a,b>1\) cố định:

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Hệ số \(1/\log_b a\) là hằng số dương, nên:

\[
\log_a n=\Theta(\log_b n).
\]

Vì thế, trong ký hiệu tiệm cận, ta thường viết \(\Theta(\log n)\) mà không cần nhấn mạnh cơ số, miễn là cơ số cố định lớn hơn \(1\).

## 8. Các ví dụ tổng hợp

### Ví dụ 1: Tổng chi phí của các đoạn tuần tự

Một chương trình có ba phần chạy lần lượt với chi phí:

\[
T_1(n)=4n,\qquad
T_2(n)=3n^2+2n,\qquad
T_3(n)=10.
\]

Tổng chi phí:

\[
T(n)=T_1(n)+T_2(n)+T_3(n)
=3n^2+6n+10.
\]

Với \(n\geq 1\):

\[
3n^2\leq T(n)\leq 19n^2.
\]

Do đó:

\[
T(n)=\Theta(n^2).
\]

Phần bậc hai chi phối tổng khi \(n\) đủ lớn.

### Ví dụ 2: Hai vòng lặp lồng nhau

~~~text
for i = 1 to n:
    for j = 1 to n:
        perform one constant-cost operation
~~~

Thân vòng lặp chạy đúng \(n^2\) lần. Nếu mỗi lần có chi phí dương và cố định \(c\), tổng chi phí chính là:

\[
T(n)=cn^2.
\]

Chọn \(c_1=c_2=c\) và \(n_0=1\), ta có:

\[
T(n)=\Theta(n^2).
\]

Trong thực tế, tổng thời gian còn có thể gồm chi phí khởi tạo và điều khiển vòng lặp; những chi phí đó không làm thay đổi bậc nếu vẫn bị chặn bởi các hằng số phù hợp.

### Ví dụ 3: Vòng lặp tam giác

~~~text
for i = 1 to n:
    for j = 1 to i:
        perform one constant-cost operation
~~~

Số lần thực hiện thao tác là:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}.
\]

Với \(n\geq 1\):

\[
\frac12n^2
\leq
\frac{n(n+1)}{2}
\leq n^2.
\]

Suy ra:

\[
T(n)=\Theta(n^2).
\]

### Ví dụ 4: Tìm kiếm tuyến tính

Tìm kiếm tuyến tính kiểm tra lần lượt các phần tử cho đến khi tìm thấy giá trị hoặc hết mảng.

- Trường hợp tốt nhất: phần tử ở vị trí đầu, chi phí \(\Theta(1)\).
- Trường hợp xấu nhất: phần tử ở cuối hoặc không tồn tại, chi phí \(\Theta(n)\).
- Trường hợp trung bình: nếu vị trí xuất hiện phân bố đều và có mặt, số phép so sánh trung bình là \((n+1)/2=\Theta(n)\). Nếu mô hình đầu vào còn cho phép trường hợp không tồn tại, cần nêu xác suất của trường hợp đó.

Vì vậy, không nên nói đơn giản “tìm kiếm tuyến tính là \(\Theta(n)\)” mà không nói rõ hàm chi phí đang xét. Cận chặt luôn gắn với một hàm cụ thể, chẳng hạn chi phí trường hợp xấu nhất hoặc kỳ vọng theo phân phối đầu vào.

### Ví dụ 5: Bộ nhớ phụ

Một thuật toán tạo mảng phụ có \(n\) phần tử, mỗi phần tử dùng một lượng bộ nhớ cố định. Nếu nó luôn cấp phát đủ \(n\) ô, bộ nhớ phụ là:

\[
S(n)=cn+d
\]

với các hằng số dương phù hợp. Do đó:

\[
S(n)=\Theta(n).
\]

Nếu thuật toán chỉ dùng một số biến vô hướng cố định, bộ nhớ phụ có thể là \(\Theta(1)\). Phải phân biệt bộ nhớ phụ với bộ nhớ lưu đầu vào và đầu ra theo quy ước của bài toán.

## 9. Điều kiện để một kết luận Θ có ý nghĩa

Một phát biểu \(\Theta\) chỉ chính xác khi ta nêu đúng hàm, miền và mô hình.

### 9.1. Phải xác định hàm đang được chặn

Cùng một thuật toán có thể có nhiều hàm chi phí:

- \(T_{\text{best}}(n)\): thời gian trường hợp tốt nhất.
- \(T_{\text{worst}}(n)\): thời gian trường hợp xấu nhất.
- \(T_{\text{avg}}(n)\): thời gian trung bình theo phân phối đã chọn.
- \(S(n)\): bộ nhớ sử dụng.

Một kết luận như \(T(n)=\Theta(n\log n)\) chưa đầy đủ nếu không biết \(T\) biểu diễn trường hợp nào khi điều đó có ảnh hưởng đến kết luận.

Ví dụ, quicksort với cách chọn chốt không bảo đảm cân bằng có trường hợp xấu nhất \(\Theta(n^2)\), trong khi dưới các giả thiết thích hợp về đầu vào hoặc chọn chốt ngẫu nhiên, thời gian kỳ vọng có thể là \(\Theta(n\log n)\).

### 9.2. Phải xác định kích thước đầu vào

Với thuật toán trên đồ thị, kích thước có thể phụ thuộc vào cả số đỉnh \(V\) và số cạnh \(E\). Với thuật toán số học, độ dài mã hóa của số nguyên có thể quan trọng hơn giá trị số của nó.

Nếu đầu vào có nhiều tham số, có thể viết:

\[
T(n,m)=\Theta(g(n,m)).
\]

Không nên tự thay \(m\) bằng \(n\) hoặc \(n^2\) nếu đề bài chưa đưa ra quan hệ giữa hai tham số.

### 9.3. Các hằng số phải độc lập với biến đang tăng

Nếu \(n\) là kích thước đầu vào, \(c_1,c_2,n_0\) không được phụ thuộc vào \(n\). Chúng có thể phụ thuộc vào một tham số khác nếu tham số đó được giữ cố định trong phân tích, nhưng phải nói rõ giả thiết.

Ví dụ, nếu số bộ xử lý \(p\) được xem là cố định, các hằng số có thể phụ thuộc vào \(p\). Nếu \(p\) cũng tăng theo kích thước đầu vào, cần giữ \(p\) trong biểu thức.

### 9.4. Hàm mốc phải phù hợp với miền xét

Trong định nghĩa thông dụng cho hàm chi phí, \(g(n)\) phải dương từ một ngưỡng trở đi. Nếu \(g(n)\) bằng \(0\) vô hạn lần hoặc đổi dấu, dạng bất đẳng thức không âm thông thường không thể áp dụng trực tiếp. Hãy chọn miền và cách định nghĩa phù hợp, hoặc dùng trị tuyệt đối trong trường hợp tổng quát.

Nếu \(f(n)\) bằng \(0\) tại vô hạn giá trị \(n\), trong khi \(g(n)>0\), không thể có cận dưới \(c_1g(n)\leq f(n)\) với \(c_1>0\) trên toàn bộ phần đuôi. Khi đó, \(f(n)\) không thuộc \(\Theta(g(n))\).

## 10. Những khẳng định sai thường gặp

### Sai lầm 1: Chỉ chứng minh được cận trên

Từ:

\[
f(n)=O(g(n))
\]

không thể tự kết luận:

\[
f(n)=\Theta(g(n)).
\]

Ví dụ \(f(n)=n\), \(g(n)=n^2\). Ta có \(n=O(n^2)\), nhưng không có \(c_1>0\) sao cho \(c_1n^2\leq n\) với mọi \(n\) đủ lớn.

### Sai lầm 2: Chỉ chứng minh được cận dưới

Từ \(f(n)=\Omega(g(n))\) cũng chưa đủ để kết luận \(\Theta\). Ví dụ \(n^3=\Omega(n^2)\), nhưng \(n^3\) không thuộc \(\Theta(n^2)\) vì không có cận trên \(c_2n^2\).

### Sai lầm 3: Hệ số lớn nhất quyết định toàn bộ hàm mà không cần chứng minh

Với đa thức có hệ số và số hạng không âm, số hạng bậc cao nhất thường cho bậc \(\Theta\). Nhưng cần kiểm tra miền và dấu của hệ số. Nếu có triệt tiêu giữa các số hạng, hoặc hàm được định nghĩa từng đoạn, không thể chỉ nhìn số mũ lớn nhất rồi kết luận.

Ví dụ:

\[
f(n)=n^2-n^2+n= n
\]

có bậc tuyến tính, không phải bậc hai.

### Sai lầm 4: Nghĩ Θ yêu cầu tỷ số có giới hạn

Điều kiện \(\Theta\) chỉ yêu cầu tỷ số nằm trong một khoảng dương hữu hạn từ một ngưỡng trở đi. Tỷ số có thể dao động và không hội tụ, như ví dụ \(n(2+(-1)^n/2)\).

### Sai lầm 5: Nhầm Θ với thời gian chạy thực tế

Hai thuật toán đều có thời gian \(\Theta(n^2)\) vẫn có thể khác nhau đáng kể về thời gian đo do hằng số, truy cập bộ nhớ, I/O, khả năng song song và cách triển khai. \(\Theta\) so sánh bậc tăng trưởng trong mô hình đã chọn.

### Sai lầm 6: Quên ngưỡng \(n_0\)

Bất đẳng thức không nhất thiết đúng với mọi giá trị nhỏ. Tuy nhiên, phải có một ngưỡng cố định sao cho cả hai phía cùng đúng với mọi \(n\geq n_0\). Không được thay ngưỡng theo từng trường hợp.

## 11. Quy trình chứng minh Θ trong bài tập và khi phân tích mã

Khi cần chứng minh một hàm chi phí thuộc \(\Theta(g(n))\), hãy trình bày theo mẫu:

**Bước 1 — Phát biểu mục tiêu.**

\[
\text{Cần chứng minh } f(n)=\Theta(g(n)).
\]

Nêu miền của \(n\), giả thiết về \(f,g\) và ý nghĩa của hàm chi phí.

**Bước 2 — Chọn ngưỡng.**

Tìm \(n_0\) để các quan hệ như \(1\leq n\), \(\log n\geq 1\), hoặc \(n\leq n^2\) được áp dụng hợp lệ.

**Bước 3 — Chứng minh cận dưới.**

Tìm \(c_1>0\) sao cho:

\[
c_1g(n)\leq f(n)
\]

với mọi \(n\geq n_0\).

**Bước 4 — Chứng minh cận trên.**

Tìm \(c_2>0\) sao cho:

\[
f(n)\leq c_2g(n)
\]

với mọi \(n\geq n_0\).

**Bước 5 — Kết luận.**

Gộp hai bất đẳng thức và nhắc lại các hằng số:

\[
c_1g(n)\leq f(n)\leq c_2g(n),
\qquad n\geq n_0.
\]

Theo định nghĩa, \(f(n)=\Theta(g(n))\).

### Mẫu trình bày ngắn

~~~text
Xét f(n) = ...

Với mọi n >= n0, ta có:
    c1 * g(n) <= f(n)       (cận dưới)

Đồng thời:
    f(n) <= c2 * g(n)       (cận trên)

Chọn c1 > 0, c2 > 0 và n0 cố định.
Vậy với mọi n >= n0:
    c1 * g(n) <= f(n) <= c2 * g(n).

Suy ra f(n) = Theta(g(n)).
~~~

Trong bài viết toán học chính thức, thay các dấu ba chấm bằng phép biến đổi cụ thể. Không chỉ ghi “bỏ các hằng số và số hạng thấp” nếu đề bài yêu cầu chứng minh theo định nghĩa.

## 12. Bài tập tự kiểm tra

### Bài 1 — Đa thức

Chứng minh:

\[
f(n)=9n^2+2n+6=\Theta(n^2).
\]

**Gợi ý:** Với \(n\geq 1\), dùng \(n\leq n^2\) và \(1\leq n^2\). Có thể chọn \(c_1=9\), \(c_2=17\), \(n_0=1\).

### Bài 2 — Hàm tuyến tính

Chứng minh:

\[
f(n)=5n+20=\Theta(n).
\]

**Gợi ý:** Với \(n\geq 1\), \(5n\leq 5n+20\leq 25n\).

### Bài 3 — Bác bỏ cận chặt

Một bạn khẳng định \(n^2=\Theta(n^3)\). Hãy xác định phía nào không thể thỏa mãn.

**Gợi ý:** Cận trên \(n^2\leq c_2n^3\) có thể đúng. Hãy kiểm tra xem có \(c_1>0\) sao cho \(c_1n^3\leq n^2\) với mọi \(n\) đủ lớn hay không.

### Bài 4 — Tỷ số dao động

Cho:

\[
f(n)=n\left(3+\frac{(-1)^n}{3}\right).
\]

Chứng minh \(f(n)=\Theta(n)\), dù tỷ số \(f(n)/n\) không hội tụ.

**Gợi ý:** Tìm giá trị nhỏ nhất và lớn nhất của hệ số trong ngoặc.

### Bài 5 — Vòng lặp tam giác

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

Hãy lập tổng số lần tăng count và chứng minh kết quả là \(\Theta(n^2)\).

**Gợi ý:** Dùng công thức \(1+2+\cdots+n=n(n+1)/2\), sau đó chọn hai hằng số.

### Bài 6 — Phân biệt hàm chi phí

Tìm kiếm tuyến tính có chi phí trường hợp tốt nhất là \(\Theta(1)\) và trường hợp xấu nhất là \(\Theta(n)\). Hai kết luận này có mâu thuẫn không? Giải thích.

**Gợi ý:** Hai kết luận áp dụng cho hai hàm chi phí khác nhau. Nêu rõ hàm đang xét trước khi dùng ký hiệu \(\Theta\).

### Bài 7 — Điều kiện tỷ số

Giả sử \(g(n)>0\) và:

\[
2\leq \frac{f(n)}{g(n)}\leq 8
\]

với mọi \(n\geq 12\). Hãy kết luận quan hệ tiệm cận giữa \(f\) và \(g\), đồng thời chỉ ra \(c_1,c_2,n_0\).

**Đáp án:** \(f(n)=\Theta(g(n))\), với \(c_1=2,c_2=8,n_0=12\).

## 13. Tiêu chí hoàn thành bài học

Bạn đã nắm được định nghĩa \(\Theta\) và điều kiện có cận chặt khi có thể:

- Phát biểu đúng hai bất đẳng thức và ba hằng số trong định nghĩa.
- Giải thích vai trò của ngưỡng \(n_0\) và thứ tự lượng từ.
- Phân biệt cận trên \(O\), cận dưới \(\Omega\) và cận chặt \(\Theta\).
- Chứng minh một hàm thuộc \(\Theta(g(n))\) bằng cách tìm \(c_1,c_2,n_0\).
- Dùng tỷ số \(f(n)/g(n)\) để kiểm tra hai phía của cận.
- Nhận ra tỷ số không hội tụ vẫn có thể thỏa điều kiện \(\Theta\).
- Phân biệt \(\Theta\) với đẳng thức chính xác và tương đương tiệm cận.
- Nêu rõ đang phân tích thời gian tốt nhất, xấu nhất, trung bình hay bộ nhớ.
- Bác bỏ kết luận \(\Theta\) khi cận trên hoặc cận dưới không tồn tại.

Ký hiệu \(\Theta\) là công cụ để diễn đạt một cận tiệm cận chặt: hàm chi phí vừa không tăng nhanh hơn một bội cố định của hàm mốc, vừa không nhỏ hơn một bội dương cố định của hàm đó từ một ngưỡng trở đi. Khi chứng minh được cả hai phía và nêu rõ mô hình, miền đầu vào cùng hàm chi phí, ta có thể mô tả chính xác bậc tăng trưởng của thuật toán trong phạm vi phân tích đã chọn.
