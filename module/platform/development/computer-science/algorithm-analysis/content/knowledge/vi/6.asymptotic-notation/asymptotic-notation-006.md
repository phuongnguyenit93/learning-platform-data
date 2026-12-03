# Tính bắc cầu, tính đối xứng của Θ và quan hệ giữa các ký hiệu

Ký pháp tiệm cận giúp mô tả tốc độ tăng trưởng của thời gian, bộ nhớ và các tài nguyên khác khi kích thước đầu vào tăng. Những ký hiệu \(O\), \(\Omega\), \(\Theta\), \(o\) và \(\omega\) có quan hệ toán học rõ ràng. Hiểu các quan hệ này giúp ta ghép các cận, so sánh thuật toán và kiểm tra xem một kết luận có thực sự được suy ra từ giả thiết hay không.

Hai tính chất đặc biệt quan trọng là **tính bắc cầu** và **tính đối xứng**. \(O\) và \(\Omega\) có tính bắc cầu nhưng không có tính đối xứng nói chung. \(\Theta\) vừa có tính bắc cầu vừa có tính đối xứng; nó mô tả hai hàm có cùng bậc tăng trưởng đến các hệ số hằng số.

## 1. Điều kiện và cách đọc ký pháp tiệm cận

Trong bài học này, giả sử \(f(n)\) và \(g(n)\) là các hàm không âm từ một ngưỡng đủ lớn trở đi, và \(g(n)>0\) khi \(n\) đủ lớn. Miền thường gặp là các số nguyên \(n\geq1\). Những giá trị nhỏ nằm trước ngưỡng \(n_0\) không ảnh hưởng đến quan hệ tiệm cận.

Các định nghĩa sử dụng những hằng số dương không phụ thuộc vào \(n\):

- \(c,c_1,c_2>0\): các hệ số chặn.
- \(n_0\): ngưỡng từ đó bất đẳng thức phải đúng với mọi \(n\geq n_0\).

Khi nói \(f(n)=O(g(n))\), ta đang nói tốc độ tăng trưởng của \(f\) không vượt quá một bội hằng số của \(g\), kể từ một ngưỡng nào đó. Tương tự, \(\Omega\) biểu diễn cận dưới và \(\Theta\) biểu diễn cận chặt.

Về mặt tập hợp, \(O(g)\), \(\Omega(g)\) và \(\Theta(g)\) là các tập hàm thỏa những định nghĩa tương ứng. Cách viết \(f=O(g)\) là lối viết quen dùng để nói \(f\in O(g)\).

## 2. Định nghĩa của O, Ω và Θ

### Cận trên O

Ta nói:

\[
f(n)=O(g(n))
\]

nếu tồn tại \(c>0\) và \(n_0\) sao cho:

\[
0\leq f(n)\leq c\,g(n)
\quad\text{với mọi }n\geq n_0
\]

Điều này có nghĩa \(g\) là một cận trên tiệm cận của \(f\), bỏ qua hệ số hằng số.

Ví dụ:

\[
3n+7=O(n)
\]

Với \(n\geq1\), ta có \(3n+7\leq10n\), nên có thể chọn \(c=10\), \(n_0=1\).

### Cận dưới Ω

Ta nói:

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại \(c>0\) và \(n_0\) sao cho:

\[
0\leq c\,g(n)\leq f(n)
\quad\text{với mọi }n\geq n_0
\]

Điều này có nghĩa \(f\) tăng ít nhất cùng bậc với \(g\), theo nghĩa có một cận dưới là bội dương của \(g\).

Ví dụ:

\[
3n^2+7n+2=\Omega(n^2)
\]

vì \(3n^2+7n+2\geq3n^2\) với mọi \(n\geq1\).

### Cận chặt Θ

Ta nói:

\[
f(n)=\Theta(g(n))
\]

nếu tồn tại \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
0\leq c_1g(n)\leq f(n)\leq c_2g(n)
\]

với mọi \(n\geq n_0\).

Như vậy, \(\Theta\) yêu cầu cả cận dưới lẫn cận trên cùng bậc. Ví dụ:

\[
3n^2+7n+2=\Theta(n^2)
\]

vì với \(n\geq1\):

\[
3n^2\leq3n^2+7n+2\leq12n^2
\]

Có thể chọn \(c_1=3\), \(c_2=12\), \(n_0=1\).

## 3. Tính bắc cầu của O

**Tính bắc cầu** nghĩa là nếu một hàm được chặn bởi hàm thứ hai, và hàm thứ hai được chặn bởi hàm thứ ba, thì hàm đầu tiên cũng được chặn bởi hàm thứ ba.

Giả sử:

\[
f(n)=O(g(n))
\]

và:

\[
g(n)=O(h(n))
\]

Theo định nghĩa, tồn tại \(c_1>0,n_1\) sao cho:

\[
f(n)\leq c_1g(n),\qquad n\geq n_1
\]

Đồng thời tồn tại \(c_2>0,n_2\) sao cho:

\[
g(n)\leq c_2h(n),\qquad n\geq n_2
\]

Với mọi \(n\geq\max(n_1,n_2)\), ghép hai bất đẳng thức:

\[
f(n)\leq c_1g(n)\leq c_1c_2h(n)
\]

Vì \(c_1c_2\) vẫn là một hằng số dương, suy ra:

\[
\boxed{f(n)=O(h(n))}
\]

Do đó, \(O\) có tính bắc cầu.

**Ví dụ:** nếu \(f(n)=3n+1\), \(g(n)=n^2\) và \(h(n)=n^3\), ta có:

\[
3n+1=O(n^2),\qquad n^2=O(n^3)
\]

nên:

\[
3n+1=O(n^3)
\]

Kết luận này đúng, dù cận \(O(n^3)\) không chặt. Cận \(O(n)\) hoặc \(O(n^2)\) có thể mô tả chính xác hơn.

## 4. Tính bắc cầu của Ω

Lập luận tương tự áp dụng cho cận dưới.

Giả sử:

\[
f(n)=\Omega(g(n))
\]

và:

\[
g(n)=\Omega(h(n))
\]

Khi đó tồn tại \(c_1,c_2>0\) và các ngưỡng tương ứng sao cho:

\[
f(n)\geq c_1g(n)
\]

và:

\[
g(n)\geq c_2h(n)
\]

Với \(n\) đủ lớn:

\[
f(n)\geq c_1g(n)\geq c_1c_2h(n)
\]

Vì vậy:

\[
\boxed{f(n)=\Omega(h(n))}
\]

**Ví dụ:** nếu \(f(n)=n^3+2n\), \(g(n)=n^2\) và \(h(n)=n\), thì:

\[
f(n)=\Omega(n^2),\qquad n^2=\Omega(n)
\]

suy ra \(f(n)=\Omega(n)\).

Một lần nữa, kết luận cuối là đúng nhưng yếu hơn cận dưới \(f(n)=\Omega(n^3)\) mà ta có thể chứng minh trực tiếp.

## 5. Tính bắc cầu và đối xứng của Θ

### Tính bắc cầu

Giả sử:

\[
f(n)=\Theta(g(n))
\quad\text{và}\quad
g(n)=\Theta(h(n))
\]

Từ định nghĩa thứ nhất, tồn tại các hằng số dương sao cho:

\[
c_1g(n)\leq f(n)\leq c_2g(n)
\]

Từ định nghĩa thứ hai:

\[
d_1h(n)\leq g(n)\leq d_2h(n)
\]

với \(n\) đủ lớn. Thay các cận của \(g\) vào:

\[
c_1d_1h(n)\leq f(n)\leq c_2d_2h(n)
\]

Tích các hằng số vẫn là hằng số dương, nên:

\[
\boxed{f(n)=\Theta(h(n))}
\]

Vì thế, \(\Theta\) có tính bắc cầu.

### Tính đối xứng

Tính đối xứng có nghĩa:

\[
f(n)=\Theta(g(n))
\quad\Longrightarrow\quad
g(n)=\Theta(f(n))
\]

Giả sử:

\[
c_1g(n)\leq f(n)\leq c_2g(n)
\]

với \(c_1,c_2>0\). Chia bất đẳng thức cho các hằng số dương và sắp xếp lại:

\[
\frac{1}{c_2}f(n)\leq g(n)\leq\frac{1}{c_1}f(n)
\]

Đây chính là hai cận cần thiết để kết luận:

\[
\boxed{g(n)=\Theta(f(n))}
\]

Do đó, \(\Theta\) có tính đối xứng. Tính chất này phù hợp với ý nghĩa của ký hiệu: hai hàm có cùng bậc tăng trưởng, nên thứ tự viết hai hàm không làm thay đổi quan hệ.

### Tính phản xạ và quan hệ tương đương

Với các hàm dương đủ lớn, ta cũng có:

\[
f(n)=\Theta(f(n))
\]

nên \(\Theta\) có tính phản xạ. Kết hợp phản xạ, đối xứng và bắc cầu, \(\Theta\) là một **quan hệ tương đương** trên miền hàm đang xét.

Điều này cho phép gom các hàm có cùng bậc tăng trưởng thành một lớp. Ví dụ, \(2n^2+5n\), \(100n^2\) và \(n^2+10\) đều thuộc lớp \(\Theta(n^2)\).

## 6. Vì sao O và Ω không có tính đối xứng?

\(O\) chỉ biểu diễn cận trên. Từ:

\[
f(n)=O(g(n))
\]

không thể tự động suy ra:

\[
g(n)=O(f(n))
\]

Ví dụ:

\[
n=O(n^2)
\]

vì \(n\leq n^2\) với \(n\geq1\). Nhưng:

\[
n^2\notin O(n)
\]

vì không tồn tại hằng số \(c\) sao cho \(n^2\leq cn\) với mọi \(n\) đủ lớn.

Tương tự, \(\Omega\) không có tính đối xứng. Ta có:

\[
n^2=\Omega(n)
\]

nhưng \(n\notin\Omega(n^2)\).

Điều này không phải lỗi của ký pháp. Cận trên và cận dưới trả lời hai câu hỏi khác nhau, nên không có lý do để quan hệ của chúng phải đối xứng.

Tuy vậy, nếu hai chiều \(O\) cùng đúng:

\[
f(n)=O(g(n))
\quad\text{và}\quad
g(n)=O(f(n))
\]

thì ta có:

\[
f(n)=\Theta(g(n))
\]

Đây là một cách nhận biết \(\Theta\) từ hai cận trên đối ứng.

## 7. Quan hệ trực tiếp giữa O, Ω và Θ

Ba ký hiệu này liên hệ với nhau qua định nghĩa:

\[
\boxed{f(n)=\Theta(g(n))
\iff
f(n)=O(g(n))\ \text{và}\ f(n)=\Omega(g(n))}
\]

Nghĩa là \(\Theta\) là phần giao của cận trên và cận dưới cùng hướng.

Với các hàm không âm đủ lớn, còn có quan hệ đổi vai:

\[
\boxed{f(n)=O(g(n))
\iff
g(n)=\Omega(f(n))}
\]

Hai phát biểu diễn đạt cùng một bất đẳng thức: tồn tại \(c>0\) sao cho \(f(n)\leq cg(n)\) tương đương với \((1/c)f(n)\leq g(n)\).

Tương tự:

\[
f(n)=\Omega(g(n))
\iff
g(n)=O(f(n))
\]

Bảng sau tóm tắt các quan hệ quan trọng:

| Giả thiết | Kết luận có thể suy ra |
|---|---|
| \(f=O(g)\) và \(g=O(h)\) | \(f=O(h)\) |
| \(f=\Omega(g)\) và \(g=\Omega(h)\) | \(f=\Omega(h)\) |
| \(f=\Theta(g)\) và \(g=\Theta(h)\) | \(f=\Theta(h)\) |
| \(f=\Theta(g)\) | \(g=\Theta(f)\) |
| \(f=O(g)\) và \(f=\Omega(g)\) | \(f=\Theta(g)\) |
| \(f=O(g)\) | \(g=\Omega(f)\) |
| \(f=O(g)\) | Không thể kết luận \(g=O(f)\) |

Hãy chú ý chiều của ký hiệu. \(f=O(g)\) tương đương \(g=\Omega(f)\), chứ không tương đương \(g=O(f)\).

## 8. Ký hiệu chặt o và ω

Ngoài ba ký hiệu chính, phân tích thuật toán còn dùng \(o\) và \(\omega\) để mô tả quan hệ tăng trưởng nghiêm ngặt hơn.

### Little-o

Ta nói:

\[
f(n)=o(g(n))
\]

nếu với mọi \(c>0\), tồn tại \(n_0\) sao cho:

\[
0\leq f(n)<c\,g(n)
\quad\text{với mọi }n\geq n_0
\]

Nói cách khác, \(f\) nhỏ hơn \(g\) theo nghĩa tỷ lệ \(f/g\) tiến về 0, nếu giới hạn này tồn tại.

Ví dụ:

\[
n=o(n^2)
\]

vì:

\[
\lim_{n\to\infty}\frac{n}{n^2}
=\lim_{n\to\infty}\frac1n=0
\]

Little-o là cận trên chặt hơn \(O\):

\[
f=o(g)\Longrightarrow f=O(g)
\]

Nhưng chiều ngược lại không đúng. Chẳng hạn \(3n=O(n)\), nhưng \(3n\) không phải \(o(n)\).

### Little-omega

Ta nói:

\[
f(n)=\omega(g(n))
\]

nếu với mọi \(c>0\), tồn tại \(n_0\) sao cho:

\[
0\leq c\,g(n)<f(n)
\quad\text{với mọi }n\geq n_0
\]

Khi tỷ số có giới hạn, điều này tương ứng với \(f(n)/g(n)\to\infty\).

Ví dụ:

\[
n^2=\omega(n)
\]

và:

\[
f=\omega(g)\Longrightarrow f=\Omega(g)
\]

Nhưng \(\Omega\) không đủ để kết luận \(\omega\). Ví dụ \(3n=\Omega(n)\), nhưng \(3n\) không phải \(\omega(n)\).

Với các hàm dương đủ lớn, có thể ghi nhớ:

\[
o(g)\subset O(g),\qquad
\omega(g)\subset\Omega(g)
\]

và các quan hệ nghiêm ngặt không thể đồng thời xảy ra theo hai chiều: nếu \(f=o(g)\), thì \(g=\omega(f)\).

## 9. Quan hệ với tương đương tiệm cận ∼

Một ký hiệu khác là:

\[
f(n)\sim g(n)
\]

nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=1
\]

Khi đó hai hàm không chỉ cùng bậc tăng trưởng mà tỷ số của chúng tiến đến 1.

Nếu \(f\sim g\), chắc chắn:

\[
f=\Theta(g)
\]

Nhưng chiều ngược lại không đúng. Ví dụ:

\[
f(n)=3n,\qquad g(n)=n
\]

Hai hàm thỏa \(f=\Theta(g)\), vì chúng chỉ khác nhau một hệ số hằng số. Tuy nhiên:

\[
\lim_{n\to\infty}\frac{3n}{n}=3\neq1
\]

nên \(f\not\sim g\).

Vì vậy:

- \(\Theta\) so sánh bậc tăng trưởng trong phạm vi hệ số hằng số.
- \(\sim\) yêu cầu tỷ số tiến đến đúng 1.
- \(o\) và \(\omega\) biểu diễn sự chênh lệch tăng trưởng theo tỷ lệ tiến về 0 hoặc vô hạn.

## 10. Dùng giới hạn để nhận biết quan hệ tiệm cận

Nếu \(f(n)\) và \(g(n)\) dương đủ lớn, ta có thể xét:

\[
L=\lim_{n\to\infty}\frac{f(n)}{g(n)}
\]

khi giới hạn tồn tại:

| Giá trị giới hạn | Kết luận |
|---|---|
| \(L=0\) | \(f=o(g)\), do đó \(f=O(g)\) |
| \(0<L<\infty\) | \(f=\Theta(g)\) |
| \(L=\infty\) | \(f=\omega(g)\), do đó \(f=\Omega(g)\) |

Ví dụ 1:

\[
f(n)=5n^2+2n,\qquad g(n)=n^2
\]

Ta có:

\[
\lim_{n\to\infty}\frac{5n^2+2n}{n^2}
=\lim_{n\to\infty}\left(5+\frac2n\right)=5
\]

Vì giới hạn là hằng số dương hữu hạn, \(f=\Theta(g)\).

Ví dụ 2:

\[
f(n)=n\log n,\qquad g(n)=n^2
\]

Ta có:

\[
\lim_{n\to\infty}\frac{n\log n}{n^2}
=\lim_{n\to\infty}\frac{\log n}{n}=0
\]

nên \(n\log n=o(n^2)\).

Ví dụ 3:

\[
f(n)=n^3,\qquad g(n)=n^2
\]

Ta có \(f(n)/g(n)=n\to\infty\), nên \(n^3=\omega(n^2)\).

Nếu giới hạn không tồn tại, không được tự chọn một kết luận từ bảng. Ta có thể cần dùng định nghĩa bằng hằng số, chia miền thành các trường hợp hoặc tìm một cận khác.

## 11. Quan hệ tăng trưởng thường gặp

Với \(0<a<b\) và \(c>1\) là các hằng số, thứ tự tăng trưởng điển hình là:

\[
1
\prec \log n
\prec n^a
\prec n^b
\prec c^n
\prec n!
\prec n^n
\]

Ký hiệu \(\prec\) trong dòng này chỉ quan hệ tăng trưởng nghiêm ngặt: hàm bên trái là little-o của hàm bên phải.

Một số quan hệ có thể dùng ngay:

\[
\log n=o(n^a),\qquad a>0
\]

\[
n^a=o(n^b),\qquad 0<a<b
\]

\[
n^b=o(c^n),\qquad c>1
\]

\[
c^n=o(n!)
\]

với \(c>1\) cố định.

Các quan hệ này giúp so sánh thuật toán có thời gian \(O(\log n)\), \(O(n)\), \(O(n\log n)\), \(O(n^2)\) hoặc \(O(c^n)\). Khi kích thước đầu vào đủ lớn, khác biệt về bậc tăng trưởng thường quan trọng hơn khác biệt hệ số hằng số.

## 12. Quy tắc kết hợp cận trong phân tích thuật toán

Tính bắc cầu cho phép kết hợp nhiều bước phân tích mà không cần chứng minh lại từ đầu. Ngoài ra, một số quy tắc đại số thường dùng với các hàm không âm:

**Tổng:** nếu \(f_1=O(g_1)\) và \(f_2=O(g_2)\), thì:

\[
f_1+f_2=O(g_1+g_2)
\]

**Tích:** nếu \(f_1=O(g_1)\) và \(f_2=O(g_2)\), thì:

\[
f_1f_2=O(g_1g_2)
\]

**Nhân hằng số:** với \(a>0\), \(f=O(g)\) thì \(af=O(g)\). Hệ số hằng số không đổi bậc tăng trưởng.

**So sánh tổng với số hạng lớn nhất:** với các hàm không âm và số lượng hàm cố định:

\[
f_1+\cdots+f_k
=\Theta(\max(f_1,\ldots,f_k))
\]

nếu các hàm được xét trên cùng miền và \(\max(f_1,\ldots,f_k)>0\) khi \(n\) đủ lớn. Quy tắc này giải thích vì sao \(n^2+3n+\log n=\Theta(n^2)\).

Các quy tắc phải được dùng đúng giả định. Nếu hàm có thể âm, phép cộng hoặc nhân cần xét dấu và giá trị tuyệt đối theo định nghĩa phù hợp.

## 13. Ví dụ tổng hợp: so sánh hai thuật toán

Giả sử hai thuật toán giải cùng một bài toán có thời gian:

\[
T_A(n)=4n\log n+7n
\]

và:

\[
T_B(n)=2n^2+3n
\]

Với thuật toán A:

\[
T_A(n)=\Theta(n\log n)
\]

vì \(n\log n\) chi phối số hạng tuyến tính khi \(n\) đủ lớn.

Với thuật toán B:

\[
T_B(n)=\Theta(n^2)
\]

Ta biết:

\[
n\log n=o(n^2)
\]

nên:

\[
T_A(n)=o(T_B(n))
\]

theo các hàm chi phí mô hình hóa này. Khi \(n\) tăng đủ lớn, thuật toán A có tốc độ tăng trưởng tốt hơn.

Kết luận tiệm cận không nói rằng A luôn chạy nhanh hơn với mọi kích thước. Hằng số, chi phí khởi tạo, cấu trúc dữ liệu, cache và môi trường thực thi có thể làm B nhanh hơn trên đầu vào nhỏ. Ký pháp tiệm cận trả lời câu hỏi về tốc độ tăng trưởng, còn benchmark giúp xác định hiệu năng thực tế trong phạm vi sử dụng.

## 14. Các lỗi suy luận thường gặp

**Đảo chiều cận trên.** Từ \(f=O(g)\) không thể suy ra \(g=O(f)\). Cần thêm một cận theo chiều ngược lại mới kết luận được \(\Theta\).

**Nhầm cận trên với cận chặt.** \(f=O(n^3)\) không có nghĩa \(f=\Theta(n^3)\). Một cận trên có thể rất lỏng.

**Cho rằng Θ chỉ có tính bắc cầu.** \(\Theta\) còn có tính đối xứng và phản xạ; ba tính chất này tạo thành quan hệ tương đương.

**Dùng quan hệ bắc cầu sai chiều.** Từ \(f=O(g)\) và \(h=O(g)\) không suy ra \(f=O(h)\). Cần một chuỗi cận có đầu ra của quan hệ trước khớp với đầu vào của quan hệ sau.

**Nhầm o với O.** \(f=O(g)\) cho phép hai hàm cùng bậc, còn \(f=o(g)\) yêu cầu tỷ số \(f/g\) tiến về 0.

**Nhầm ω với Ω.** \(f=\Omega(g)\) cho phép cùng bậc, còn \(f=\omega(g)\) yêu cầu \(f\) tăng nhanh hơn theo tỷ lệ không bị chặn.

**Nhầm Θ với tương đương ∼.** Cùng bậc không có nghĩa tỷ số tiến về 1. \(3n=\Theta(n)\), nhưng \(3n\not\sim n\).

**Bỏ qua điều kiện dương.** Các định nghĩa bất đẳng thức cần xét dấu và miền xác định. Khi hàm có thể âm, cần dùng phiên bản định nghĩa dựa trên giá trị tuyệt đối hoặc nêu giả định không âm.

**Chỉ dựa vào giới hạn khi giới hạn không tồn tại.** Nếu tỷ số dao động, phải quay lại định nghĩa hoặc chia miền thành các trường hợp; không được áp dụng bảng kết luận một cách máy móc.

## 15. Quy trình kiểm tra một suy luận tiệm cận

Khi gặp một chuỗi kết luận, hãy kiểm tra theo thứ tự:

1. Xác định miền \(n\) và bảo đảm các hàm có dấu phù hợp từ một ngưỡng đủ lớn.
2. Viết rõ từng giả thiết: quan hệ nào là \(O\), \(\Omega\), \(\Theta\), \(o\) hay \(\omega\).
3. Kiểm tra ký hiệu ở vế phải của quan hệ trước có khớp với vế trái của quan hệ tiếp theo không.
4. Dùng tính bắc cầu chỉ khi có chuỗi quan hệ đúng chiều.
5. Dùng tính đối xứng chỉ với \(\Theta\), hoặc chứng minh cận đối ứng nếu muốn đổi chiều của \(O\) hay \(\Omega\).
6. Nếu cần \(\Theta\), xác nhận cả cận trên và cận dưới cùng bậc.
7. Nếu dùng giới hạn tỷ số, kiểm tra giới hạn có tồn tại và mẫu số dương từ một ngưỡng đủ lớn.
8. Phân biệt kết luận về tốc độ tăng trưởng với kết luận về thời gian chạy thực tế.

## 16. Tự kiểm tra

**Câu 1.** Nếu \(f=O(g)\) và \(g=O(h)\), có thể kết luận điều gì? Vì sao?

**Gợi ý:** \(f=O(h)\). Ghép hai cận trên và nhân hai hằng số dương để tạo một cận trên mới.

**Câu 2.** Nếu \(f=\Theta(g)\), có thể đổi vị trí hai hàm không?

**Gợi ý:** Có. Từ \(c_1g\leq f\leq c_2g\), chia và sắp xếp lại để được \((1/c_2)f\leq g\leq(1/c_1)f\).

**Câu 3.** Vì sao \(n=O(n^2)\) không kéo theo \(n^2=O(n)\)?

**Gợi ý:** Cận \(O\) không đối xứng. Tỷ số \(n^2/n=n\) không bị chặn bởi một hằng số khi \(n\) tăng.

**Câu 4.** Nếu \(f=O(g)\) và \(f=\Omega(g)\), kết luận mạnh nhất là gì?

**Gợi ý:** \(f=\Theta(g)\), vì đã có cả cận trên và cận dưới cùng bậc.

**Câu 5.** Nếu \(f=o(g)\), quan hệ nào chắc chắn đúng?

**Gợi ý:** \(f=O(g)\) và \(g=\omega(f)\), với các hàm dương đủ lớn.

**Câu 6.** Hai hàm \(f(n)=3n\) và \(g(n)=n\) có quan hệ gì? Chúng có tương đương tiệm cận không?

**Gợi ý:** \(f=\Theta(g)\), nhưng không phải \(f\sim g\), vì tỷ số bằng 3 chứ không tiến về 1.

**Câu 7.** Nếu \(\lim_{n\to\infty}f(n)/g(n)=0\), với \(g(n)>0\) đủ lớn, ta suy ra ký hiệu nào?

**Gợi ý:** \(f=o(g)\), và do đó \(f=O(g)\).

