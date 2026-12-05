# Đạo hàm theo hướng và vai trò của chuẩn

Với hàm một biến, đạo hàm mô tả tốc độ thay đổi khi biến đầu vào dịch chuyển theo trục số. Với hàm nhiều biến, một điểm có thể được dịch chuyển theo vô số hướng khác nhau. Vì vậy, ngoài các đạo hàm riêng theo từng trục, ta cần một khái niệm mô tả tốc độ thay đổi theo một hướng được chọn: **đạo hàm theo hướng**.

Vectơ hướng cho biết ta đang di chuyển về phía nào. Chuẩn của vectơ giúp xác định độ dài bước đi và chuẩn hóa vectơ thành hướng có độ dài đơn vị. Khi hàm khả vi, gradient kết hợp với vectơ hướng để tính đạo hàm theo hướng. Quan hệ này còn cho biết hướng tăng nhanh nhất, hướng giảm nhanh nhất và mức nhạy của hàm đối với những nhiễu đầu vào có giới hạn theo một chuẩn.

## 1. Hàm nhiều biến và hướng dịch chuyển

Xét hàm hai biến:

\[
f:\mathbb{R}^2\to\mathbb{R},\qquad f(x,y).
\]

Tại điểm \(\mathbf{a}=(a_1,a_2)\), ta có thể thay đổi đầu vào theo nhiều hướng. Một vectơ:

\[
\mathbf{u}=(u_1,u_2)
\]

biểu diễn hướng dịch chuyển. Đường thẳng đi qua \(\mathbf{a}\) theo hướng \(\mathbf{u}\) có tham số:

\[
\mathbf{x}(t)=\mathbf{a}+t\mathbf{u}.
\]

Khi \(t\) tăng từ 0, điểm di chuyển từ \(\mathbf{a}\) theo hướng của \(\mathbf{u}\). Nếu \(t\) giảm, nó di chuyển theo hướng ngược lại.

Trong không gian \(n\) chiều, cách viết tương tự:

\[
\mathbf{x}(t)=\mathbf{a}+t\mathbf{u},
\qquad
\mathbf{a},\mathbf{u}\in\mathbb{R}^n.
\]

Ta muốn biết \(f\) thay đổi nhanh thế nào khi đi từ \(\mathbf{a}\) theo hướng đã chọn.

## 2. Định nghĩa đạo hàm theo hướng

Với hàm \(f:\mathbb{R}^n\to\mathbb{R}\), đạo hàm theo hướng \(\mathbf{u}\) tại điểm \(\mathbf{a}\), theo quy ước dùng vectơ hướng đơn vị, được định nghĩa:

\[
\boxed{
D_{\mathbf{u}}f(\mathbf{a})
=\lim_{t\to0}
\frac{f(\mathbf{a}+t\mathbf{u})-f(\mathbf{a})}{t}
}
\]

miễn là giới hạn tồn tại và \(\|\mathbf{u}\|_2=1\). Ở đây \(\|\cdot\|_2\) là chuẩn Euclid.

Ý nghĩa của công thức:

- \(f(\mathbf{a})\) là giá trị ban đầu.
- \(f(\mathbf{a}+t\mathbf{u})\) là giá trị sau khi dịch chuyển.
- Hiệu hai giá trị là mức thay đổi của hàm.
- Chia cho \(t\) cho tốc độ thay đổi theo tham số dịch chuyển.
- Lấy giới hạn khi \(t\) tiến về 0 cho tốc độ thay đổi tức thời.

Nếu đạo hàm theo hướng dương, hàm tăng khi đi theo hướng đó. Nếu âm, hàm giảm. Nếu bằng 0, biến thiên bậc nhất theo hướng đó bằng 0; điều này chưa đủ để kết luận hàm không thay đổi trong một lân cận.

### Quy ước khi vectơ hướng không phải vectơ đơn vị

Một số tài liệu định nghĩa đạo hàm theo hướng cho vectơ bất kỳ \(\mathbf{v}\) bằng:

\[
\lim_{t\to0}
\frac{f(\mathbf{a}+t\mathbf{v})-f(\mathbf{a})}{t}.
\]

Đây là tốc độ thay đổi theo tham số \(t\), không nhất thiết là tốc độ trên một đơn vị khoảng cách. Nếu thay \(\mathbf{v}\) bằng \(c\mathbf{v}\), giá trị đạo hàm theo tham số sẽ được nhân với \(c\).

Để đo tốc độ trên một đơn vị độ dài Euclid, ta chuẩn hóa:

\[
\boxed{
\mathbf{u}=\frac{\mathbf{v}}{\|\mathbf{v}\|_2}
},\qquad \mathbf{v}\neq\mathbf{0}.
\]

Khi đó \(\|\mathbf{u}\|_2=1\). Trong bài học này, ký hiệu \(D_{\mathbf{u}}f\) mặc định dùng hướng đơn vị Euclid, trừ khi nói rõ đang xét đạo hàm theo tham số của một vectơ bất kỳ.

## 3. Đạo hàm riêng và gradient

Với hàm hai biến \(f(x,y)\), đạo hàm riêng theo x được tính bằng cách xem y là hằng số:

\[
\frac{\partial f}{\partial x}.
\]

Tương tự, đạo hàm riêng theo y:

\[
\frac{\partial f}{\partial y}.
\]

**Gradient** của hàm là vectơ gồm các đạo hàm riêng:

\[
\boxed{
\nabla f(\mathbf{x})
=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}
}.
\]

Với hàm hai biến:

\[
\nabla f(x,y)=
\begin{bmatrix}
f_x(x,y)\\
f_y(x,y)
\end{bmatrix}.
\]

Gradient chứa thông tin về tốc độ thay đổi theo các trục tọa độ. Đạo hàm theo hướng kết hợp các thành phần này theo hướng dịch chuyển đã chọn.

Nếu \(f\) khả vi tại \(\mathbf{a}\), đạo hàm theo hướng đơn vị \(\mathbf{u}\) là:

\[
\boxed{
D_{\mathbf{u}}f(\mathbf{a})
=\nabla f(\mathbf{a})\cdot\mathbf{u}
}.
\]

Tích vô hướng ở vế phải cho biết thành phần của gradient theo hướng \(\mathbf{u}\).

## 4. Vì sao công thức gradient đúng?

Nếu \(f\) khả vi tại \(\mathbf{a}\), xấp xỉ tuyến tính của hàm khi \(\mathbf{h}\) nhỏ là:

\[
f(\mathbf{a}+\mathbf{h})
=f(\mathbf{a})+\nabla f(\mathbf{a})\cdot\mathbf{h}
+o(\|\mathbf{h}\|_2).
\]

Chọn \(\mathbf{h}=t\mathbf{u}\), ta được:

\[
\begin{aligned}
f(\mathbf{a}+t\mathbf{u})-f(\mathbf{a})
={}&t\nabla f(\mathbf{a})\cdot\mathbf{u}\\
&+o(|t|\|\mathbf{u}\|_2).
\end{aligned}
\]

Vì \(\|\mathbf{u}\|_2=1\), chia hai vế cho \(t\) và lấy giới hạn \(t\to0\):

\[
D_{\mathbf{u}}f(\mathbf{a})
=\nabla f(\mathbf{a})\cdot\mathbf{u}.
\]

Điều kiện khả vi quan trọng ở đây. Một hàm có thể có các đạo hàm theo mọi hướng nhưng vẫn không khả vi; khi đó không thể mặc nhiên dùng công thức gradient để suy ra mọi tính chất của xấp xỉ tuyến tính.

## 5. Ví dụ tính đạo hàm theo hướng

Cho:

\[
f(x,y)=x^2+3xy+y^2.
\]

Tính đạo hàm theo hướng từ điểm \(\mathbf{a}=(1,2)\) theo vectơ \(\mathbf{v}=(3,4)\), với tốc độ được đo trên một đơn vị độ dài Euclid.

**Bước 1: Tính gradient.**

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+3y\\
3x+2y
\end{bmatrix}.
\]

Tại \((1,2)\):

\[
\nabla f(1,2)=
\begin{bmatrix}
8\\7
\end{bmatrix}.
\]

**Bước 2: Chuẩn hóa vectơ hướng.**

\[
\|\mathbf{v}\|_2=\sqrt{3^2+4^2}=5.
\]

Do đó:

\[
\mathbf{u}=\frac{\mathbf{v}}{\|\mathbf{v}\|_2}
=\begin{bmatrix}3/5\\4/5\end{bmatrix}.
\]

**Bước 3: Tính tích vô hướng.**

\[
\begin{aligned}
D_{\mathbf{u}}f(1,2)
&=\nabla f(1,2)\cdot\mathbf{u}\\
&=8\cdot\frac35+7\cdot\frac45\\
&=\boxed{\frac{52}{5}=10.4}.
\end{aligned}
\]

Vậy tại điểm \((1,2)\), hàm tăng với tốc độ tức thời 10,4 đơn vị giá trị hàm trên mỗi đơn vị độ dài khi đi theo hướng \((3,4)\).

Nếu dùng trực tiếp \(\mathbf{v}=(3,4)\) trong đường đi \(\mathbf{a}+t\mathbf{v}\), đạo hàm theo tham số \(t\) là \(52\). Vì mỗi đơn vị \(t\) làm điểm đi được 5 đơn vị độ dài Euclid, tốc độ trên một đơn vị độ dài là \(52/5\).

## 6. Vai trò của chuẩn trong việc chuẩn hóa hướng

Một vectơ chỉ phương có thể được nhân với bất kỳ số dương nào mà vẫn chỉ cùng một hướng. Nhưng độ dài của nó thay đổi. Chuẩn cho phép tách hai thông tin:

- Hướng được xác định bởi phương của vectơ.
- Độ lớn được đo bằng chuẩn đã chọn.

Với một chuẩn \(\|\cdot\|\), vectơ hướng \(\mathbf{v}\neq0\) được chuẩn hóa thành:

\[
\boxed{
\mathbf{u}=\frac{\mathbf{v}}{\|\mathbf{v}\|}
}.
\]

Khi đó \(\|\mathbf{u}\|=1\). Tập các vectơ có chuẩn bằng 1 được gọi là mặt cầu đơn vị của chuẩn đó.

Chuẩn Euclid tạo mặt cầu tròn trong hai chiều. Chuẩn \(L_1\) tạo hình thoi đơn vị, còn chuẩn \(L_\infty\) tạo hình vuông đơn vị. Vì vậy, khái niệm “một đơn vị dịch chuyển” phụ thuộc vào chuẩn được dùng.

Nếu mục tiêu là tốc độ thay đổi trên một đơn vị khoảng cách Euclid, cần chuẩn hóa bằng \(L_2\). Nếu bài toán đo chi phí dịch chuyển theo Manhattan hoặc sai lệch lớn nhất, chuẩn hóa theo \(L_1\) hoặc \(L_\infty\) có thể có ý nghĩa hơn.

## 7. Gradient cho biết hướng tăng nhanh nhất trong hình học Euclid

Giả sử \(\nabla f(\mathbf{a})\neq\mathbf{0}\) và \(\mathbf{u}\) là vectơ có chuẩn Euclid bằng 1. Theo công thức đạo hàm theo hướng:

\[
D_{\mathbf{u}}f(\mathbf{a})
=\nabla f(\mathbf{a})\cdot\mathbf{u}.
\]

Theo bất đẳng thức Cauchy–Schwarz:

\[
\nabla f(\mathbf{a})\cdot\mathbf{u}
\leq
\|\nabla f(\mathbf{a})\|_2\|\mathbf{u}\|_2
=\|\nabla f(\mathbf{a})\|_2.
\]

Dấu bằng xảy ra khi \(\mathbf{u}\) cùng hướng với gradient. Do đó hướng tăng nhanh nhất theo khoảng cách Euclid là:

\[
\boxed{
\mathbf{u}_{\max}
=\frac{\nabla f(\mathbf{a})}
{\|\nabla f(\mathbf{a})\|_2}
}
\]

và tốc độ tăng lớn nhất là:

\[
\boxed{
\max_{\|\mathbf{u}\|_2=1}
D_{\mathbf{u}}f(\mathbf{a})
=\|\nabla f(\mathbf{a})\|_2
}.
\]

Hướng giảm nhanh nhất là hướng ngược gradient:

\[
\boxed{
\mathbf{u}_{\min}
=-\frac{\nabla f(\mathbf{a})}
{\|\nabla f(\mathbf{a})\|_2}
}
\]

với đạo hàm theo hướng bằng \(-\|\nabla f(\mathbf{a})\|_2\).

Nếu gradient bằng vectơ không, mọi đạo hàm theo hướng tại điểm đó đều bằng 0 khi hàm khả vi. Điểm này là điểm tới hạn, nhưng chưa chắc là cực đại hay cực tiểu; nó có thể là điểm yên ngựa hoặc một dạng điểm dừng khác.

## 8. Ví dụ về hướng tăng nhanh nhất và giảm nhanh nhất

Cho:

\[
f(x,y)=x^2+2y^2.
\]

Tại điểm \(\mathbf{a}=(1,1)\):

\[
\nabla f(1,1)=
\begin{bmatrix}2\\4\end{bmatrix}.
\]

Độ lớn gradient:

\[
\|\nabla f(1,1)\|_2
=\sqrt{2^2+4^2}=\sqrt{20}=2\sqrt5.
\]

Vectơ đơn vị theo hướng tăng nhanh nhất:

\[
\mathbf{u}_{\max}
=\frac{1}{\sqrt{20}}
\begin{bmatrix}2\\4\end{bmatrix}
=\begin{bmatrix}1/\sqrt5\\2/\sqrt5\end{bmatrix}.
\]

Đạo hàm theo hướng này bằng:

\[
D_{\mathbf{u}_{\max}}f(1,1)=2\sqrt5.
\]

Hướng giảm nhanh nhất là:

\[
\mathbf{u}_{\min}
=\begin{bmatrix}-1/\sqrt5\\-2/\sqrt5\end{bmatrix},
\]

và đạo hàm theo hướng bằng \(-2\sqrt5\).

## 9. Đạo hàm theo hướng và đường cong tham số

Đường đi không nhất thiết là đường thẳng. Giả sử một đường cong khả vi được mô tả bởi:

\[
\mathbf{x}(t)=
\begin{bmatrix}
x_1(t)\\
\vdots\\
x_n(t)
\end{bmatrix}.
\]

Đặt \(g(t)=f(\mathbf{x}(t))\). Quy tắc dây chuyền nhiều biến cho:

\[
\boxed{
\frac{dg}{dt}
=\nabla f(\mathbf{x}(t))\cdot\mathbf{x}'(t)
}.
\]

Vectơ \(\mathbf{x}'(t)\) là vận tốc của đường đi theo tham số t. Nếu \(\mathbf{x}'(t)\neq0\), tốc độ thay đổi của hàm trên mỗi đơn vị độ dài Euclid dọc theo đường cong là:

\[
\boxed{
\frac{dg}{ds}
=\nabla f(\mathbf{x}(t))\cdot
\frac{\mathbf{x}'(t)}{\|\mathbf{x}'(t)\|_2}
}.
\]

Ở đây \(s\) là độ dài cung. Công thức cho thấy ta lấy gradient chiếu lên hướng tiếp tuyến đơn vị của đường cong.

### Ví dụ: Di chuyển trên đường tròn

Cho:

\[
f(x,y)=x+y,\qquad
\mathbf{x}(t)=(\cos t,\sin t).
\]

Ta có:

\[
g(t)=f(\mathbf{x}(t))=\cos t+\sin t.
\]

Do đó:

\[
g'(t)=-\sin t+\cos t.
\]

Mặt khác, gradient của f là \((1,1)^T\), còn vận tốc đường đi là:

\[
\mathbf{x}'(t)=(-\sin t,\cos t)^T.
\]

Tích vô hướng:

\[
\nabla f\cdot\mathbf{x}'(t)
=-\sin t+\cos t,
\]

đúng bằng kết quả từ cách tính trực tiếp. Đường tròn đơn vị có tốc độ \(\|\mathbf{x}'(t)\|_2=1\), nên tham số t cũng chính là độ dài cung tính từ điểm bắt đầu.

## 10. Chuẩn đối ngẫu và tốc độ thay đổi lớn nhất

Kết quả “độ lớn gradient bằng tốc độ tăng lớn nhất” ở phần trước sử dụng chuẩn Euclid. Với một chuẩn khác, đại lượng đo mức tăng lớn nhất không nhất thiết là chuẩn thông thường của gradient theo cùng chuẩn đó.

Với vectơ \(g\), **chuẩn đối ngẫu** (dual norm) được định nghĩa:

\[
\boxed{
\|g\|_*=
\sup_{\|\mathbf{u}\|\leq1}|g\cdot\mathbf{u}|
}.
\]

Nó đo độ lớn của phiếm hàm tuyến tính \(\mathbf{u}\mapsto g\cdot\mathbf{u}\) khi đầu vào bị giới hạn trong mặt cầu đơn vị của chuẩn đã chọn.

Bất đẳng thức Hölder cho:

\[
\boxed{
|g\cdot\mathbf{u}|
\leq\|g\|_*\|\mathbf{u}\|
}.
\]

Vì vậy, nếu \(\|\mathbf{u}\|=1\), tốc độ thay đổi tuyệt đối bị chặn bởi chuẩn đối ngẫu của gradient:

\[
|D_{\mathbf{u}}f(\mathbf{a})|
\leq\|\nabla f(\mathbf{a})\|_*.
\]

Giá trị lớn nhất của đạo hàm theo hướng trên mặt cầu đơn vị là:

\[
\boxed{
\max_{\|\mathbf{u}\|=1}
\nabla f(\mathbf{a})\cdot\mathbf{u}
=\|\nabla f(\mathbf{a})\|_*
}.
\]

Trong không gian hữu hạn chiều, mặt cầu đơn vị đóng và bị chặn nên cực đại đạt được. Hướng đạt cực đại phụ thuộc vào chuẩn; với một số chuẩn, có thể có nhiều hướng cùng đạt cực đại.

## 11. Các cặp chuẩn \(L_p\) và chuẩn đối ngẫu

Với \(1\leq p\leq\infty\), số mũ liên hợp \(q\) thỏa:

\[
\frac1p+\frac1q=1.
\]

Quy ước \(1/\infty=0\). Chuẩn đối ngẫu của \(L_p\) là \(L_q\):

\[
\boxed{
\|\mathbf{g}\|_q
=\sup_{\|\mathbf{u}\|_p\leq1}
|\mathbf{g}\cdot\mathbf{u}|
}.
\]

Các cặp quan trọng:

| Chuẩn dùng để giới hạn hướng | Chuẩn đối ngẫu đo gradient |
|---|---|
| \(L_1\) | \(L_\infty\) |
| \(L_2\) | \(L_2\) |
| \(L_\infty\) | \(L_1\) |

Ví dụ:

- Nếu hướng bị giới hạn bởi \(\|\mathbf{u}\|_2=1\), tốc độ tăng lớn nhất là \(\|\nabla f\|_2\).
- Nếu hướng bị giới hạn bởi \(\|\mathbf{u}\|_1=1\), tốc độ tăng lớn nhất là \(\|\nabla f\|_\infty\).
- Nếu hướng bị giới hạn bởi \(\|\mathbf{u}\|_\infty=1\), tốc độ tăng lớn nhất là \(\|\nabla f\|_1\).

Điều này giải thích vì sao không thể chỉ thay chuẩn \(L_2\) bằng một chuẩn tùy ý trong công thức hướng tăng nhanh nhất. Chuẩn của hướng và chuẩn đối ngẫu của gradient phải được ghép đúng cặp.

## 12. Ví dụ so sánh hướng dốc nhất dưới các chuẩn

Cho gradient tại một điểm:

\[
\mathbf{g}=(3,-2).
\]

**Nếu giới hạn hướng theo \(L_2\):**

\[
\|\mathbf{g}\|_2=\sqrt{3^2+(-2)^2}=\sqrt{13}.
\]

Hướng tăng nhanh nhất là:

\[
\mathbf{u}=\frac{1}{\sqrt{13}}(3,-2).
\]

**Nếu giới hạn hướng theo \(L_1\):**

\[
\max_{\|\mathbf{u}\|_1=1}\mathbf{g}\cdot\mathbf{u}
=\|\mathbf{g}\|_\infty=3.
\]

Một hướng đạt cực đại là \(\mathbf{u}=(1,0)\). Hướng này dùng toàn bộ ngân sách \(L_1\) cho thành phần có trị tuyệt đối gradient lớn nhất.

**Nếu giới hạn hướng theo \(L_\infty\):**

\[
\max_{\|\mathbf{u}\|_\infty=1}\mathbf{g}\cdot\mathbf{u}
=\|\mathbf{g}\|_1=5.
\]

Một hướng đạt cực đại là \(\mathbf{u}=(1,-1)\), vì:

\[
\mathbf{g}\cdot\mathbf{u}=3\cdot1+(-2)(-1)=5.
\]

Ba bài toán tối đa hóa có cùng gradient nhưng cho hướng và tốc độ tăng lớn nhất khác nhau, do ngân sách dịch chuyển được định nghĩa bằng các chuẩn khác nhau.

## 13. Độ nhạy và giới hạn biến thiên của hàm

Khi đầu vào thay đổi một lượng nhỏ \(\Delta\mathbf{x}\), xấp xỉ tuyến tính cho:

\[
\Delta f
\approx\nabla f(\mathbf{x})\cdot\Delta\mathbf{x}.
\]

Theo bất đẳng thức Hölder:

\[
\boxed{
|\Delta f|
\approx
|\nabla f(\mathbf{x})\cdot\Delta\mathbf{x}|
\leq
\|\nabla f(\mathbf{x})\|_*
\|\Delta\mathbf{x}\|
}.
\]

Vì vậy, nếu nhiễu đầu vào bị giới hạn bởi \(\|\Delta\mathbf{x}\|\leq\varepsilon\), mức thay đổi bậc nhất lớn nhất được chặn bởi:

\[
|\Delta f|
\lesssim\varepsilon\|\nabla f(\mathbf{x})\|_*.
\]

Đây là một cách diễn giải định lượng về độ nhạy. Chuẩn xác định loại nhiễu nào được xem là nhỏ; chuẩn đối ngẫu của gradient cho biết hàm có thể phản ứng mạnh đến đâu với loại nhiễu đó.

Nếu trên một miền lồi, gradient thỏa:

\[
\|\nabla f(\mathbf{x})\|_*\leq L
\]

ở mọi điểm trong miền, thì với hai điểm \(\mathbf{x},\mathbf{y}\) trong miền:

\[
|f(\mathbf{x})-f(\mathbf{y})|
\leq L\|\mathbf{x}-\mathbf{y}\|.
\]

Khi đó f là hàm Lipschitz với hằng số L theo metric do chuẩn đang xét sinh ra. Điều kiện gradient bị chặn là một cách đủ để chứng minh tính Lipschitz trong miền lồi.

## 14. Ứng dụng trong khoa học máy tính

### Tối ưu hóa và gradient descent

Để giảm một hàm mất mát \(f(\mathbf{x})\), phương pháp gradient descent cập nhật:

\[
\mathbf{x}_{k+1}
=\mathbf{x}_k-\eta\nabla f(\mathbf{x}_k),
\]

trong đó \(\eta>0\) là learning rate. Với hình học Euclid, hướng \(-\nabla f\) là hướng giảm nhanh nhất theo tốc độ thay đổi trên một đơn vị độ dài. Trong thực tế, bước cập nhật còn phụ thuộc learning rate, độ cong của hàm, ràng buộc và điều kiện hội tụ.

Nếu dùng một chuẩn hoặc hình học khác để giới hạn bước cập nhật, hướng tối ưu có thể thay đổi. Vì thế, chuẩn không chỉ là cách đo sau khi tính toán; nó có thể ảnh hưởng trực tiếp đến thuật toán.

### Độ bền trước nhiễu đầu vào

Trong mô hình học máy, đầu vào \(\mathbf{x}\) có thể bị thay đổi bởi nhiễu \(\Delta\mathbf{x}\). Nếu ngân sách nhiễu là:

\[
\|\Delta\mathbf{x}\|_p\leq\varepsilon,
\]

thì mức thay đổi tuyến tính lớn nhất của đầu ra vô hướng xấp xỉ:

\[
\varepsilon\|\nabla f(\mathbf{x})\|_q,
\qquad \frac1p+\frac1q=1.
\]

Do đó, lựa chọn \(L_1\), \(L_2\) hay \(L_\infty\) mô tả những kiểu nhiễu khác nhau. Ví dụ, \(L_\infty\) giới hạn mức thay đổi tối đa trên từng đặc trưng; \(L_2\) giới hạn độ lớn tổng thể theo Euclid.

### Đánh giá độ nhạy của hệ thống

Nếu \(f(\mathbf{x})\) là độ trễ, chi phí hoặc điểm chất lượng phụ thuộc nhiều tham số, gradient cho biết tham số nào ảnh hưởng mạnh ở trạng thái hiện tại. Chuẩn đối ngẫu giúp tổng hợp mức nhạy khi các tham số có ngân sách biến động khác nhau.

### Kiểm tra tính ổn định số

Trong một phép tính, sai số đầu vào có thể lan truyền thành sai số đầu ra. Xấp xỉ tuyến tính kết hợp với chuẩn cho phép xây dựng chặn cục bộ:

\[
|\Delta f|\lesssim
\|\nabla f(\mathbf{x})\|_*
\|\Delta\mathbf{x}\|.
\]

Chặn này không thay thế phân tích sai số đầy đủ, nhưng giúp nhận diện vùng mà đầu ra nhạy với nhiễu đầu vào.

## 15. Tính đạo hàm theo hướng bằng Python

Với hàm khả vi, ta có thể tính gradient rồi lấy tích vô hướng với vectơ hướng đơn vị. Ví dụ:

~~~python
from math import sqrt


def f(x, y):
    return x * x + 3 * x * y + y * y


def gradient_f(x, y):
    return (2 * x + 3 * y, 3 * x + 2 * y)


def directional_derivative(x, y, direction):
    norm = sqrt(sum(value * value for value in direction))
    if norm == 0:
        raise ValueError("Direction must be non-zero")

    unit = tuple(value / norm for value in direction)
    grad = gradient_f(x, y)
    return sum(g * u for g, u in zip(grad, unit))


print(directional_derivative(1, 2, (3, 4)))  # 10.4
~~~

Hàm chuẩn hóa vectơ hướng theo chuẩn Euclid trước khi tính tích vô hướng. Nếu cần dùng một chuẩn khác, cả quy tắc chuẩn hóa và bài toán tối ưu hướng phải được thay đổi tương ứng; không thể chỉ đổi tên hàm chuẩn mà vẫn giữ nguyên mọi kết luận về hướng dốc nhất.

Ta cũng có thể kiểm tra gần đúng đạo hàm theo hướng bằng sai phân trung tâm:

\[
D_{\mathbf{u}}f(\mathbf{a})
\approx
\frac{f(\mathbf{a}+h\mathbf{u})
-f(\mathbf{a}-h\mathbf{u})}{2h}.
\]

Ví dụ:

~~~python
def directional_difference(function, point, unit_direction, h=1e-5):
    plus = tuple(
        x + h * u for x, u in zip(point, unit_direction)
    )
    minus = tuple(
        x - h * u for x, u in zip(point, unit_direction)
    )
    return (function(*plus) - function(*minus)) / (2 * h)
~~~

Sai phân trung tâm là phép xấp xỉ số. Chọn h quá lớn gây sai số cắt cụt; chọn h quá nhỏ có thể làm sai số làm tròn chi phối.

## 16. Quy trình giải bài toán đạo hàm theo hướng

Khi được yêu cầu tính đạo hàm theo hướng tại một điểm:

1. **Xác định hàm và điểm:** ghi rõ \(f\) và \(\mathbf{a}\).
2. **Xác định quy ước hướng:** đề bài yêu cầu vectơ đơn vị hay vectơ chỉ phương bất kỳ?
3. **Chọn chuẩn để chuẩn hóa:** thông thường dùng chuẩn Euclid nếu đề không nêu chuẩn khác.
4. **Tính gradient:** tính tất cả đạo hàm riêng rồi thay tọa độ điểm.
5. **Chuẩn hóa vectơ hướng:** chia cho chuẩn của nó nếu cần đo tốc độ trên một đơn vị độ dài.
6. **Tính tích vô hướng:** dùng \(D_{\mathbf{u}}f=\nabla f\cdot\mathbf{u}\) khi hàm khả vi.
7. **Diễn giải dấu và độ lớn:** dấu cho biết tăng hay giảm; độ lớn cho biết tốc độ cục bộ theo hướng đã chọn.
8. **Nếu bài toán dùng chuẩn khác:** xác định chuẩn đối ngẫu trước khi tìm tốc độ tăng lớn nhất hoặc chặn độ nhạy.

## 17. Lỗi thường gặp

- **Không chuẩn hóa vectơ hướng:** đạo hàm theo tham số của vectơ dài hơn không phải tốc độ trên một đơn vị khoảng cách.
- **Chuẩn hóa sai chuẩn:** nếu đề quy định khoảng cách Manhattan, không nên tự động dùng chuẩn Euclid.
- **Nhầm gradient với đạo hàm theo hướng:** gradient là một vectơ; đạo hàm theo hướng là một số vô hướng.
- **Bỏ sót thành phần gradient:** trong \(n\) biến phải có đủ \(n\) đạo hàm riêng.
- **Dùng tích vô hướng khi hàm chưa khả vi:** công thức gradient cho mọi hướng dựa trên điều kiện khả vi tại điểm.
- **Cho rằng mọi hướng có đạo hàm đều suy ra khả vi:** sự tồn tại các đạo hàm theo hướng riêng lẻ không đủ bảo đảm xấp xỉ tuyến tính.
- **Cho rằng gradient luôn là hướng dốc nhất dưới mọi chuẩn:** kết luận này dùng chuẩn Euclid; chuẩn khác cần xét chuẩn đối ngẫu.
- **Nhầm tốc độ theo tham số với tốc độ theo độ dài cung:** phải chia cho tốc độ của đường đi khi chuyển sang đơn vị độ dài.
- **Coi gradient bằng 0 là cực tiểu:** điểm có gradient bằng 0 cần được phân tích thêm.
- **Diễn giải độ nhạy mà không nêu chuẩn:** “nhiễu nhỏ” phụ thuộc cách đo độ lớn của nhiễu.

## 18. Bài tập tự kiểm tra

**Bài 1.** Cho \(f(x,y)=x^2+y^2\). Tính gradient tại điểm \((1,2)\).

**Đáp án:**

\[
\nabla f(x,y)=
\begin{bmatrix}2x\\2y\end{bmatrix},
\qquad
\nabla f(1,2)=
\begin{bmatrix}2\\4\end{bmatrix}.
\]

**Bài 2.** Với hàm ở Bài 1, tính đạo hàm theo hướng đơn vị \(\mathbf{u}=(3/5,4/5)\) tại \((1,2)\).

**Đáp án:**

\[
D_{\mathbf{u}}f(1,2)
=2\cdot\frac35+4\cdot\frac45
=\frac{22}{5}.
\]

**Bài 3.** Vectơ chỉ phương là \(\mathbf{v}=(6,8)\). Tìm vectơ hướng đơn vị theo chuẩn Euclid.

**Đáp án:**

\[
\|\mathbf{v}\|_2=10,\qquad
\mathbf{u}=(3/5,4/5).
\]

**Bài 4.** Nếu gradient tại một điểm là \(\mathbf{g}=(2,-1)\), hướng tăng nhanh nhất theo chuẩn Euclid là gì và tốc độ tăng lớn nhất bằng bao nhiêu?

**Đáp án:**

\[
\|\mathbf{g}\|_2=\sqrt5,\qquad
\mathbf{u}_{\max}=\frac{1}{\sqrt5}(2,-1).
\]

Đạo hàm theo hướng này bằng \(\sqrt5\).

**Bài 5.** Với gradient \(\mathbf{g}=(3,-2)\), nếu hướng bị giới hạn bởi \(\|\mathbf{u}\|_1=1\), tốc độ tăng lớn nhất là bao nhiêu?

**Đáp án:** Chuẩn đối ngẫu của \(L_1\) là \(L_\infty\), nên:

\[
\max_{\|\mathbf{u}\|_1=1}\mathbf{g}\cdot\mathbf{u}
=\|\mathbf{g}\|_\infty=3.
\]

Một hướng đạt cực đại là \((1,0)\).

**Bài 6.** Cho \(f(x,y)=x+y\) và đường đi \(\mathbf{x}(t)=(\cos t,\sin t)\). Tính tốc độ thay đổi của f theo t.

**Đáp án:**

\[
g(t)=\cos t+\sin t,
\qquad
g'(t)=-\sin t+\cos t.
\]

**Bài 7.** Nếu \(\nabla f(\mathbf{a})=\mathbf{0}\) và f khả vi tại \(\mathbf{a}\), các đạo hàm theo hướng đơn vị tại điểm đó bằng bao nhiêu? Có thể kết luận đó là cực tiểu không?

**Đáp án:** Với mọi hướng đơn vị \(\mathbf{u}\):

\[
D_{\mathbf{u}}f(\mathbf{a})
=\nabla f(\mathbf{a})\cdot\mathbf{u}=0.
\]

Không thể kết luận là cực tiểu. Điểm đó có thể là cực đại, cực tiểu hoặc điểm yên ngựa; cần phân tích thêm, chẳng hạn xét đạo hàm cấp hai hoặc hành vi của hàm trong lân cận.

Đạo hàm theo hướng mô tả tốc độ thay đổi của hàm khi di chuyển theo một hướng cụ thể. Gradient cho phép tính tốc độ đó bằng tích vô hướng, còn chuẩn xác định cách đo độ dài và chuẩn hóa hướng. Khi thay đổi chuẩn, bài toán tìm hướng tăng nhanh nhất cũng thay đổi theo chuẩn đối ngẫu. Những khái niệm này kết nối giải tích nhiều biến với tối ưu hóa, độ nhạy và phân tích nhiễu trong khoa học máy tính.
