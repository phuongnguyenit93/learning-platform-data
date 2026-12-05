# Tính bắc cầu, tính đối xứng của Θ và quan hệ giữa các ký hiệu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phát biểu chính xác định nghĩa tiệm cận của \(O\), \(\Omega\), \(\Theta\), \(o\) và \(\omega\).
- Chứng minh tính bắc cầu của các quan hệ tiệm cận bằng cách kết hợp hằng số.
- Giải thích vì sao quan hệ \(\Theta\) có tính đối xứng, còn \(O\) và \(\Omega\) nói chung không có.
- Chuyển đổi giữa cận trên, cận dưới và cận chặt.
- Phân biệt quan hệ bao hàm giữa các ký hiệu với quan hệ bằng nhau giữa các hàm.
- Nhận biết hai hàm không so sánh được theo \(O\), \(\Omega\) hoặc \(\Theta\).
- Vận dụng các tính chất này khi rút gọn tổng, tích và biểu thức chi phí thuật toán.

## 1. Vì sao cần nghiên cứu quan hệ giữa các ký hiệu?

Khi phân tích thuật toán, ta thường không cần biết chính xác số phép toán cho mọi kích thước đầu vào. Điều quan trọng là tốc độ tăng của chi phí khi kích thước \(n\) lớn dần. Các ký hiệu tiệm cận giúp mô tả tốc độ tăng bằng cách bỏ qua hằng số nhân và các ảnh hưởng bậc thấp.

Năm ký hiệu thường gặp là:

- \(O(g(n))\): cận trên tiệm cận.
- \(\Omega(g(n))\): cận dưới tiệm cận.
- \(\Theta(g(n))\): cận chặt tiệm cận.
- \(o(g(n))\): cận trên nghiêm ngặt hơn.
- \(\omega(g(n))\): cận dưới nghiêm ngặt hơn.

Các ký hiệu này không phải những công thức độc lập. Chúng có quan hệ logic với nhau. Ví dụ:

- Nếu \(f(n)\) vừa là \(O(g(n))\), vừa là \(\Omega(g(n))\), thì \(f(n)\) là \(\Theta(g(n))\).
- Nếu \(f(n)=\Theta(g(n))\), ta cũng có \(g(n)=\Theta(f(n))\).
- Nếu \(f(n)=O(g(n))\) và \(g(n)=O(h(n))\), thì \(f(n)=O(h(n))\).

Những tính chất này cho phép ta nối các cận đã biết, thay thế hàm bằng hàm cùng bậc và rút gọn biểu thức mà không phải chứng minh lại từ đầu.

Trong bài học này, giả sử các hàm được xét là không âm từ một ngưỡng đủ lớn trở đi, và các hàm dùng làm cận là dương từ một ngưỡng đủ lớn trở đi. Đây là giả định thông dụng khi phân tích thời gian và bộ nhớ thuật toán. Nếu hàm có thể âm hoặc bằng 0 vô hạn lần, cần phát biểu miền và định nghĩa phù hợp trước khi dùng các tính chất dưới đây.

## 2. Nhắc lại định nghĩa các ký hiệu tiệm cận

### Big O: cận trên

Ta nói \(f(n)=O(g(n))\) nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\leq f(n)\leq c\,g(n)
\qquad\text{với mọi }n\geq n_0.
\]

Nghĩa là từ một kích thước đủ lớn trở đi, \(f\) không tăng nhanh hơn \(g\), ngoài một hệ số nhân cố định.

Ví dụ:

\[
3n+7=O(n).
\]

Với \(n\geq1\), ta có \(3n+7\leq10n\), nên có thể chọn \(c=10\) và \(n_0=1\).

### Big Omega: cận dưới

Ta nói \(f(n)=\Omega(g(n))\) nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\leq c\,g(n)\leq f(n)
\qquad\text{với mọi }n\geq n_0.
\]

Nghĩa là từ một kích thước đủ lớn trở đi, \(f\) ít nhất cũng tăng theo tốc độ của \(g\), ngoài một hệ số nhân cố định.

Ví dụ:

\[
3n+7=\Omega(n).
\]

Với \(n\geq1\), ta có \(3n\leq3n+7\), nên có thể chọn \(c=3\).

### Big Theta: cận chặt

Ta nói \(f(n)=\Theta(g(n))\) nếu tồn tại các hằng số \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\qquad\text{với mọi }n\geq n_0.
\]

Nghĩa là \(f\) và \(g\) có cùng bậc tăng tiệm cận: mỗi hàm chặn hàm kia bằng một hằng số nhân.

Từ các định nghĩa, ta có:

\[
f(n)=\Theta(g(n))
\iff
\big(f(n)=O(g(n))\ \text{và}\ f(n)=\Omega(g(n))\big).
\]

Ví dụ:

\[
3n+7=\Theta(n).
\]

### Little o: cận trên nghiêm ngặt

Ta nói \(f(n)=o(g(n))\) nếu với mọi hằng số \(c>0\), tồn tại \(n_0\) sao cho:

\[
0\leq f(n)<c\,g(n)
\qquad\text{với mọi }n\geq n_0.
\]

Nếu \(g(n)>0\) từ một ngưỡng trở đi, điều này tương đương với:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0.
\]

Ví dụ:

\[
n=o(n\log n)
\]

vì \(n/(n\log n)=1/\log n\) tiến về 0.

### Little omega: cận dưới nghiêm ngặt

Ta nói \(f(n)=\omega(g(n))\) nếu với mọi hằng số \(c>0\), tồn tại \(n_0\) sao cho:

\[
0\leq c\,g(n)<f(n)
\qquad\text{với mọi }n\geq n_0.
\]

Khi các hàm dương đủ lớn, điều này tương đương với:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty.
\]

Ví dụ:

\[
n\log n=\omega(n).
\]

### Bảng so sánh nhanh

| Ký hiệu | Ý nghĩa | Dạng bất đẳng thức từ một ngưỡng |
|---|---|---|
| \(O(g)\) | Cận trên | \(f\leq c g\) |
| \(\Omega(g)\) | Cận dưới | \(f\geq c g\) |
| \(\Theta(g)\) | Cận chặt | \(c_1g\leq f\leq c_2g\) |
| \(o(g)\) | Nhỏ hơn nghiêm ngặt | Với mọi \(c>0\), \(f<c g\) |
| \(\omega(g)\) | Lớn hơn nghiêm ngặt | Với mọi \(c>0\), \(f>c g\) |

Các hằng số và ngưỡng có thể khác nhau giữa từng phát biểu. Không yêu cầu cùng một \(c\) hoặc \(n_0\) cho mọi quan hệ.

## 3. Tính bắc cầu của Big O

Tính bắc cầu nói rằng nếu một hàm bị chặn trên bởi hàm thứ hai, và hàm thứ hai bị chặn trên bởi hàm thứ ba, thì hàm thứ nhất cũng bị chặn trên bởi hàm thứ ba.

**Mệnh đề:** Nếu

\[
f(n)=O(g(n))
\quad\text{và}\quad
g(n)=O(h(n)),
\]

thì:

\[
f(n)=O(h(n)).
\]

### Chứng minh

Từ \(f(n)=O(g(n))\), tồn tại \(c_1>0\), \(n_1\) sao cho:

\[
f(n)\leq c_1g(n)
\qquad(n\geq n_1).
\]

Từ \(g(n)=O(h(n))\), tồn tại \(c_2>0\), \(n_2\) sao cho:

\[
g(n)\leq c_2h(n)
\qquad(n\geq n_2).
\]

Chọn:

\[
n_0=\max(n_1,n_2).
\]

Khi \(n\geq n_0\), cả hai bất đẳng thức đều đúng. Thay bất đẳng thức thứ hai vào bất đẳng thức thứ nhất:

\[
f(n)\leq c_1g(n)
\leq c_1c_2h(n).
\]

Vì \(c_1c_2>0\) là một hằng số, ta có:

\[
f(n)=O(h(n)).
\]

Đó chính là tính bắc cầu của \(O\).

### Ví dụ

Ta biết:

\[
n=O(n\log n)
\]

và:

\[
n\log n=O(n^2)
\]

với \(n\) đủ lớn. Do tính bắc cầu:

\[
n=O(n^2).
\]

Trong phân tích thuật toán, điều này cho phép nối các cận trung gian. Ví dụ, nếu chi phí của một hàm con bị chặn bởi \(g(n)\), còn \(g(n)\) bị chặn bởi \(h(n)\), ta có thể dùng \(h(n)\) làm cận trên trực tiếp.

## 4. Tính bắc cầu của Big Omega và Big Theta

### Big Omega cũng có tính bắc cầu

**Mệnh đề:** Nếu:

\[
f(n)=\Omega(g(n))
\quad\text{và}\quad
g(n)=\Omega(h(n)),
\]

thì:

\[
f(n)=\Omega(h(n)).
\]

**Chứng minh:** Tồn tại \(c_1,c_2>0\) và các ngưỡng tương ứng sao cho:

\[
f(n)\geq c_1g(n),
\qquad
g(n)\geq c_2h(n).
\]

Với \(n\) lớn hơn cả hai ngưỡng:

\[
f(n)\geq c_1g(n)
\geq c_1c_2h(n).
\]

Vì \(c_1c_2>0\), suy ra \(f(n)=\Omega(h(n))\).

### Big Theta có tính bắc cầu

**Mệnh đề:** Nếu:

\[
f(n)=\Theta(g(n))
\quad\text{và}\quad
g(n)=\Theta(h(n)),
\]

thì:

\[
f(n)=\Theta(h(n)).
\]

**Chứng minh:** Từ hai quan hệ \(\Theta\), tồn tại các hằng số dương sao cho:

\[
c_1g(n)\leq f(n)\leq c_2g(n)
\]

và:

\[
d_1h(n)\leq g(n)\leq d_2h(n)
\]

khi \(n\) đủ lớn. Kết hợp hai cặp bất đẳng thức:

\[
c_1d_1h(n)\leq f(n)\leq c_2d_2h(n).
\]

Các tích \(c_1d_1\) và \(c_2d_2\) vẫn là hằng số dương. Vì vậy:

\[
f(n)=\Theta(h(n)).
\]

### Ví dụ chuỗi quan hệ

Giả sử:

\[
f(n)=5n+2,\quad
g(n)=n,\quad
h(n)=2n+10.
\]

Ta có \(f=\Theta(g)\) và \(g=\Theta(h)\). Theo tính bắc cầu:

\[
f(n)=\Theta(h(n)).
\]

Không cần tìm lại các hằng số từ đầu nếu đã có hai chứng minh quan hệ thành phần.

## 5. Vì sao Θ có tính đối xứng?

Đây là tính chất quan trọng của ký hiệu \(\Theta\).

**Mệnh đề:** Nếu:

\[
f(n)=\Theta(g(n)),
\]

thì:

\[
g(n)=\Theta(f(n)).
\]

### Chứng minh

Theo định nghĩa, tồn tại \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
c_1g(n)\leq f(n)\leq c_2g(n)
\qquad(n\geq n_0).
\]

Từ bất đẳng thức bên phải:

\[
f(n)\leq c_2g(n)
\]

suy ra:

\[
\frac{1}{c_2}f(n)\leq g(n).
\]

Từ bất đẳng thức bên trái:

\[
c_1g(n)\leq f(n)
\]

suy ra:

\[
g(n)\leq\frac{1}{c_1}f(n).
\]

Kết hợp lại:

\[
\frac{1}{c_2}f(n)
\leq g(n)
\leq\frac{1}{c_1}f(n).
\]

Hai hệ số \(1/c_2\) và \(1/c_1\) đều dương. Đây chính là định nghĩa \(g(n)=\Theta(f(n))\).

### Ví dụ

Vì:

\[
3n+5=\Theta(n),
\]

nên cũng có:

\[
n=\Theta(3n+5).
\]

Cả hai hàm đều chặn nhau bằng các hằng số nhân khi \(n\) đủ lớn. Ta đang nói chúng có cùng bậc tăng, không nói chúng có giá trị bằng nhau.

### Ý nghĩa của tính đối xứng

Tính đối xứng cho phép thay một hàm bằng một hàm cùng bậc trong phân tích tiệm cận. Nếu đã biết chi phí \(T(n)=\Theta(n\log n)\), ta có thể nói \(n\log n=\Theta(T(n))\) khi các điều kiện định nghĩa được thỏa mãn.

Điều này hữu ích khi so sánh hai cách viết biểu thức chi phí hoặc khi muốn dùng dạng đơn giản hơn để tiếp tục tính toán.

## 6. Θ là quan hệ tương đương

Một quan hệ được gọi là quan hệ tương đương nếu có đủ ba tính chất:

1. **Phản xạ:** mỗi đối tượng có quan hệ với chính nó.
2. **Đối xứng:** nếu \(a\) có quan hệ với \(b\), thì \(b\) có quan hệ với \(a\).
3. **Bắc cầu:** nếu \(a\) có quan hệ với \(b\), và \(b\) có quan hệ với \(c\), thì \(a\) có quan hệ với \(c\).

Với các hàm không âm đủ lớn:

- \(f(n)=\Theta(f(n))\), nên \(\Theta\) có tính phản xạ.
- \(f(n)=\Theta(g(n))\Rightarrow g(n)=\Theta(f(n))\), nên \(\Theta\) có tính đối xứng.
- \(f(n)=\Theta(g(n))\) và \(g(n)=\Theta(h(n))\Rightarrow f(n)=\Theta(h(n))\), nên \(\Theta\) có tính bắc cầu.

Vì vậy, \(\Theta\) tạo thành một quan hệ tương đương trên tập các hàm phù hợp. Ta có thể gom các hàm có cùng bậc tăng vào một lớp tương đương.

Ví dụ, các hàm sau cùng thuộc lớp \(\Theta(n)\):

\[
n,\quad 3n+2,\quad 100n-7,\quad \frac{n}{2}+20.
\]

Chúng không giống nhau ở mọi giá trị, nhưng có cùng tốc độ tăng tiệm cận.

## 7. Vì sao Big O không có tính đối xứng?

Big O có tính phản xạ và bắc cầu, nhưng **không có tính đối xứng nói chung**.

Xét:

\[
f(n)=n,\qquad g(n)=n^2.
\]

Ta có:

\[
n=O(n^2)
\]

vì \(n\leq n^2\) với \(n\geq1\).

Nhưng:

\[
n^2\ne O(n).
\]

Nếu giả sử tồn tại \(c>0\) sao cho \(n^2\leq cn\) với mọi \(n\) đủ lớn, chia hai vế cho \(n>0\) ta được \(n\leq c\). Điều này không thể đúng với mọi \(n\) đủ lớn.

Vì vậy:

\[
f=O(g)\not\Rightarrow g=O(f).
\]

### Big Omega cũng không đối xứng

Với cùng hai hàm:

\[
n^2=\Omega(n)
\]

nhưng:

\[
n\ne\Omega(n^2).
\]

Do đó:

\[
f=\Omega(g)\not\Rightarrow g=\Omega(f).
\]

### Quan hệ giữa O và Ω khi đổi vị trí hai hàm

Mặc dù \(O\) không đối xứng, nó có quan hệ đối ngẫu với \(\Omega\):

\[
f(n)=O(g(n))
\iff
g(n)=\Omega(f(n)).
\]

Thật vậy, bất đẳng thức:

\[
f(n)\leq c\,g(n)
\]

tương đương với:

\[
\frac{1}{c}f(n)\leq g(n).
\]

Đây là một cận dưới cho \(g\) theo \(f\). Lưu ý rằng quan hệ được đổi từ \(O\) sang \(\Omega\), không phải giữ nguyên ký hiệu.

## 8. Quan hệ giữa O, Ω và Θ

Ba ký hiệu lớn liên hệ trực tiếp qua cận trên và cận dưới:

\[
f(n)=\Theta(g(n))
\iff
\big(f(n)=O(g(n))\ \text{và}\ f(n)=\Omega(g(n))\big).
\]

Có thể hiểu:

- \(O\) cho biết hàm không vượt quá một tốc độ tăng nào đó.
- \(\Omega\) cho biết hàm không thấp hơn một tốc độ tăng nào đó.
- \(\Theta\) kết hợp cả hai, xác định bậc tăng chặt.

### Ví dụ

Cho:

\[
T(n)=4n^2+3n+10.
\]

Ta có:

\[
T(n)=O(n^2)
\]

và:

\[
T(n)=\Omega(n^2).
\]

Do đó:

\[
T(n)=\Theta(n^2).
\]

Nếu chỉ chứng minh \(T(n)=O(n^2)\), ta mới có cận trên. Về logic, hàm \(T(n)=n\) cũng là \(O(n^2)\), nhưng không phải \(\Theta(n^2)\). Muốn kết luận cận chặt, phải có cả hai phía.

### Cùng một hàm có nhiều cận O và Ω

Nếu \(f(n)=\Theta(n^2)\), thì cũng có:

\[
f(n)=O(n^3),\qquad f(n)=O(n^2),
\]

và:

\[
f(n)=\Omega(n),\qquad f(n)=\Omega(n^2).
\]

Các cận lỏng vẫn đúng, nhưng không mô tả chính xác bậc tăng bằng cận chặt \(\Theta(n^2)\).

Vì vậy, khi có thể, hãy dùng \(\Theta\) để phát biểu tốc độ tăng chặt. Dùng \(O\) hoặc \(\Omega\) khi mục tiêu thực sự là chỉ ra một phía của giới hạn.

## 9. Quan hệ giữa o, ω và các ký hiệu lớn

Hai ký hiệu chữ thường \(o\) và \(\omega\) diễn tả quan hệ nghiêm ngặt hơn.

Với các hàm không âm và mẫu số dương đủ lớn:

\[
f(n)=o(g(n))
\Rightarrow f(n)=O(g(n)).
\]

Nhưng chiều ngược lại không luôn đúng. Ví dụ:

\[
n=O(n)
\]

nhưng:

\[
n\ne o(n),
\]

vì tỷ số \(n/n=1\) không tiến về 0.

Tương tự:

\[
f(n)=\omega(g(n))
\Rightarrow f(n)=\Omega(g(n)),
\]

nhưng \(f(n)=\Omega(g(n))\) không nhất thiết kéo theo \(f(n)=\omega(g(n))\).

Ví dụ:

\[
n^2=\Omega(n)
\]

và đồng thời:

\[
n^2=\omega(n).
\]

Trong khi đó:

\[
n=\Omega(n)
\]

nhưng \(n\ne\omega(n)\).

### Quan hệ đối ngẫu

Ta có:

\[
f(n)=o(g(n))
\iff
g(n)=\omega(f(n)).
\]

Điều này tương tự quan hệ giữa \(O\) và \(\Omega\), nhưng áp dụng cho các cận nghiêm ngặt.

Hai quan hệ nghiêm ngặt cũng có tính bắc cầu. Nếu \(f=o(g)\) và \(g=o(h)\), với mỗi \(c>0\), ta có thể chọn ngưỡng đủ lớn để \(f<(c/2)g\) và \(g<2h\). Kết hợp hai bất đẳng thức cho \(f<ch\), nên \(f=o(h)\). Tương tự, nếu \(f=\omega(g)\) và \(g=\omega(h)\), ta có \(f=\omega(h)\).

### Little o không đối xứng

Ví dụ:

\[
n=o(n^2)
\]

nhưng:

\[
n^2\ne o(n).
\]

Little omega cũng không đối xứng. Nếu \(f=\omega(g)\), điều đó có nghĩa \(f\) tăng nhanh hơn \(g\), nên không thể tự động đổi vị trí hai hàm mà giữ nguyên \(\omega\).

### Bảng quan hệ bao hàm

| Quan hệ mạnh hơn | Quan hệ yếu hơn luôn suy ra |
|---|---|
| \(f=o(g)\) | \(f=O(g)\) |
| \(f=\omega(g)\) | \(f=\Omega(g)\) |
| \(f=\Theta(g)\) | \(f=O(g)\) và \(f=\Omega(g)\) |

Chiều ngược lại của từng dòng không đúng trong mọi trường hợp.

## 10. Một số quy tắc kết hợp hàm

Các tính chất bắc cầu và đối xứng giúp rút gọn biểu thức. Ngoài ra, ta có thể kết hợp các cận khi cộng hoặc nhân những hàm không âm.

### Quy tắc tổng

Với \(f,g\) không âm đủ lớn:

\[
f(n)+g(n)=\Theta(\max(f(n),g(n))).
\]

Lý do:

\[
\max(f,g)\leq f+g\leq2\max(f,g).
\]

Do đó tổng có cùng bậc với số hạng lớn hơn.

Nếu:

\[
f(n)=O(g(n)),
\]

thì:

\[
f(n)+g(n)=\Theta(g(n))
\]

khi \(g\) dương đủ lớn. Vì \(g\leq f+g\), ta có cận dưới; còn \(f\leq cg\) cho ta \(f+g\leq(c+1)g\), tạo cận trên.

Ví dụ:

\[
n^2+5n+7=\Theta(n^2).
\]

Số hạng \(n^2\) chi phối tổng khi \(n\) đủ lớn.

### Quy tắc tích

Nếu:

\[
f(n)=O(g(n)),
\qquad
h(n)=O(k(n)),
\]

và các hàm không âm đủ lớn, thì:

\[
f(n)h(n)=O(g(n)k(n)).
\]

Ta nhân hai bất đẳng thức cận trên để có kết quả. Nếu cả hai quan hệ đều là \(\Theta\), ta cũng có:

\[
f(n)h(n)=\Theta(g(n)k(n)).
\]

Ví dụ, nếu một vòng lặp có \(n\) lần chạy và mỗi lần gọi một thao tác tốn \(\Theta(\log n)\), tổng chi phí là:

\[
\Theta(n)\cdot\Theta(\log n)
=\Theta(n\log n).
\]

### Quy tắc nhân với hằng số

Với hằng số \(a>0\):

\[
a f(n)=\Theta(f(n))
\]

nếu \(f\) không âm đủ lớn. Hệ số nhân cố định không làm thay đổi bậc tăng.

Ví dụ:

\[
100n\log n=\Theta(n\log n).
\]

### Thêm số hạng bậc thấp

Nếu \(f(n)=\Theta(g(n))\) và \(h(n)=O(g(n))\), thì:

\[
f(n)+h(n)=\Theta(g(n))
\]

với các giả định không âm. Đây là cách hình thức hóa việc bỏ qua các số hạng không chi phối.

## 11. Khi nào hai hàm không so sánh được?

Không phải mọi cặp hàm đều có quan hệ \(O\) theo một chiều nào đó. Có những hàm mà mỗi hàm lúc thì lớn hơn, lúc thì nhỏ hơn hàm còn lại, khiến không tồn tại một cận nhân cố định theo cả hai chiều.

Xét hai hàm:

\[
f(n)=
\begin{cases}
n,&n\text{ chẵn},\\
n^2,&n\text{ lẻ},
\end{cases}
\qquad
g(n)=
\begin{cases}
n^2,&n\text{ chẵn},\\
n,&n\text{ lẻ}.
\end{cases}
\]

Khi \(n\) chẵn:

\[
\frac{f(n)}{g(n)}=\frac{1}{n}.
\]

Khi \(n\) lẻ:

\[
\frac{f(n)}{g(n)}=n.
\]

Tỷ số có lúc tiến về 0 và có lúc tăng không giới hạn. Vì vậy:

\[
f\ne O(g)
\quad\text{và}\quad
g\ne O(f).
\]

Hai hàm không có quan hệ \(\Theta\) với nhau.

Ví dụ này nhắc ta rằng quan hệ tiệm cận không phải lúc nào cũng cho phép xếp mọi hàm vào một thứ tự duy nhất. Trong phân tích thuật toán thực tế, các hàm chi phí thường có dạng đơn điệu quen thuộc, nhưng định nghĩa không yêu cầu mọi hàm phải so sánh được.

## 12. Cách dùng các quan hệ trong phân tích thuật toán

Khi phân tích một thuật toán, có thể áp dụng các tính chất theo trình tự:

1. Xây dựng biểu thức chi phí từ số lần lặp, lời gọi đệ quy và thao tác bên trong.
2. Tìm một cận trên bằng cách thay từng thành phần bởi cận \(O\).
3. Nếu cần chứng minh tốc độ tăng chặt, tìm thêm cận dưới \(\Omega\).
4. Kết hợp hai cận để kết luận \(\Theta\).
5. Dùng tính bắc cầu để nối các cận trung gian.
6. Dùng tính đối xứng của \(\Theta\) khi đổi vai trò hai hàm cùng bậc.
7. Dùng \(o\) hoặc \(\omega\) khi cần khẳng định một hàm tăng chậm hơn hoặc nhanh hơn một cách nghiêm ngặt.

### Ví dụ: tổng chi phí của một thuật toán

Giả sử một thuật toán thực hiện:

- Một vòng lặp ngoài có \(n\) lần.
- Mỗi lần chạy vòng ngoài gọi một hàm tìm kiếm nhị phân trên mảng kích thước \(n\).
- Sau vòng lặp, thuật toán duyệt thêm \(n\) phần tử.

Chi phí là:

\[
T(n)=n\cdot\Theta(\log n)+\Theta(n).
\]

Dùng quy tắc tích:

\[
n\cdot\Theta(\log n)=\Theta(n\log n).
\]

Vì \(n=O(n\log n)\), dùng quy tắc tổng:

\[
T(n)=\Theta(n\log n)+\Theta(n)
=\Theta(n\log n).
\]

Nếu đã biết một phần chi phí là \(O(n\log n)\), phần còn lại là \(O(n)\), ta có thể dùng tính bắc cầu hoặc quan hệ bao hàm để chọn cận chung phù hợp. Để kết luận \(\Theta\), vẫn cần bảo đảm có cận dưới tương ứng.

## 13. Các lỗi thường gặp

- **Cho rằng O có tính đối xứng.** Từ \(n=O(n^2)\) không thể suy ra \(n^2=O(n)\).
- **Đổi vị trí hai hàm nhưng giữ nguyên ký hiệu.** Quan hệ đối ngẫu đúng là \(f=O(g)\) tương đương \(g=\Omega(f)\).
- **Nhầm O với Θ.** Cận trên \(O(n^2)\) không khẳng định thuật toán thực sự tăng bậc hai.
- **Quên chứng minh cả hai phía của Θ.** Muốn có cận chặt phải có cận trên và cận dưới.
- **Dùng tính bắc cầu mà không đồng nhất miền đủ lớn.** Cần chọn ngưỡng mới là giá trị lớn nhất của các ngưỡng thành phần.
- **Nhân hoặc cộng cận mà bỏ qua điều kiện không âm.** Các quy tắc đơn giản trong bài dựa trên giả định hàm không âm đủ lớn.
- **Cho rằng mọi cặp hàm đều so sánh được.** Có những hàm dao động khiến cả hai quan hệ O đều không đúng.
- **Nhầm \(o\) với O.** \(n=O(n)\) nhưng \(n\ne o(n)\).
- **Nhầm \(\omega\) với Ω.** \(n=\Omega(n)\) nhưng \(n\ne\omega(n)\).
- **Coi các hàm cùng Θ là bằng nhau.** Chúng chỉ cùng bậc tăng tiệm cận, không nhất thiết có giá trị bằng nhau.

## 14. Tự kiểm tra

### Câu 1

Nếu \(f(n)=O(g(n))\) và \(g(n)=O(h(n))\), ta có thể kết luận điều gì?

**Đáp án:** \(f(n)=O(h(n))\). Đây là tính bắc cầu của Big O; hằng số cận mới là tích của hai hằng số cũ và ngưỡng mới là giá trị lớn nhất trong hai ngưỡng.

### Câu 2

Nếu \(f(n)=\Theta(g(n))\), quan hệ ngược lại có đúng không?

**Đáp án:** Có. \(\Theta\) có tính đối xứng. Từ \(c_1g\leq f\leq c_2g\), ta suy ra \((1/c_2)f\leq g\leq(1/c_1)f\).

### Câu 3

Vì sao \(n=O(n^2)\) không kéo theo \(n^2=O(n)\)?

**Đáp án:** Cận \(O\) chỉ giới hạn tốc độ tăng theo một phía. \(n^2\) không thể bị chặn bởi \(c n\) với một hằng số cố định khi \(n\) tăng tùy ý.

### Câu 4

Nếu \(f(n)=o(g(n))\), quan hệ yếu hơn nào luôn đúng?

**Đáp án:** \(f(n)=O(g(n))\). Tuy nhiên, chiều ngược lại không luôn đúng; chẳng hạn \(n=O(n)\) nhưng \(n\ne o(n)\).

### Câu 5

Cho \(T(n)=3n^2+7n+4\). Hãy nêu một cận trên, một cận dưới và kết luận cận chặt.

**Đáp án:** \(T(n)=O(n^2)\), \(T(n)=\Omega(n^2)\), do đó \(T(n)=\Theta(n^2)\).

## Kết luận

Các ký hiệu tiệm cận tạo thành một hệ quan hệ có quy tắc rõ ràng. Big O, Big Omega và Big Theta đều có tính bắc cầu; riêng Theta còn có tính đối xứng và phản xạ, nên là quan hệ tương đương trên các hàm phù hợp. Big O và Big Omega không đối xứng, nhưng đối ngẫu với nhau khi đổi vị trí hai hàm. Các ký hiệu little-o và little-omega mô tả sự khác biệt nghiêm ngặt hơn về tốc độ tăng. Nắm vững những quan hệ này giúp ta kết hợp cận, rút gọn biểu thức chi phí và đưa ra kết luận chính xác về thời gian hoặc bộ nhớ của thuật toán.
