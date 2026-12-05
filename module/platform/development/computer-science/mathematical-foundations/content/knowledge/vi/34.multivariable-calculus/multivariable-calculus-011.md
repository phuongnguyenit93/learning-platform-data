# Tích phân nhiều chiều và đổi biến

Trong chương **Giải tích nhiều biến**, bài học này trình bày cách tích phân trên miền hai chiều và ba chiều, cách viết tích phân nhiều chiều thành tích phân lặp, và cách đổi hệ tọa độ để phép tính trở nên đơn giản hơn. Khi đổi biến, ta phải biến đổi đồng thời hàm dưới dấu tích phân, miền tích phân và phần tử diện tích hoặc thể tích. Hệ số Jacobian cho biết phép biến đổi làm co giãn diện tích hoặc thể tích cục bộ bao nhiêu lần. Các hệ tọa độ cực, trụ và cầu là những trường hợp đặc biệt hữu ích khi miền có đối xứng tròn hoặc cầu.

Bài học thuộc mô-đun **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Tích phân nhiều chiều hỗ trợ tính xác suất trên không gian nhiều biến, khối lượng và mật độ, năng lượng, thể tích trong đồ họa, cũng như các mô hình liên tục trong học máy và khoa học dữ liệu.

Sau bài học, người học có thể:

- Diễn giải tích phân kép và tích phân ba lớp qua tổng Riemann.
- Mô tả miền tích phân bằng bất đẳng thức và cận tích phân.
- Viết tích phân nhiều chiều dưới dạng tích phân lặp.
- Áp dụng định lý Fubini khi các điều kiện phù hợp được thỏa mãn.
- Đổi thứ tự tích phân bằng cách mô tả lại cùng một miền.
- Thiết lập phép đổi biến tổng quát và tính định thức Jacobian.
- Giải thích vì sao phần tử diện tích hoặc thể tích phải nhân với trị tuyệt đối Jacobian.
- Dùng tọa độ cực, trụ và cầu để đơn giản hóa miền và hàm tích phân.
- Tính diện tích, thể tích, khối lượng và tích phân trên miền đối xứng.
- Nhận diện điều kiện và lỗi thường gặp khi đổi biến.

## 1. Từ tích phân một biến đến tích phân nhiều chiều

Với hàm một biến, tích phân xác định cộng dồn các giá trị của hàm trên một đoạn. Với hàm hai biến `f(x,y)`, tích phân kép cộng dồn giá trị trên một miền phẳng `D`:

\[
\boxed{\iint_D f(x,y)\,dA.}
\]

Ở đây `dA` là phần tử diện tích. Trong tọa độ Descartes, ta thường viết `dA=dx\,dy` hoặc `dy\,dx` tùy thứ tự tích phân.

Nếu `f(x,y)\ge0`, tích phân kép có thể được hiểu là thể tích của khối nằm phía trên miền `D` và phía dưới mặt `z=f(x,y)`. Nếu hàm có cả giá trị dương và âm, tích phân là thể tích có dấu: phần nằm phía trên mặt phẳng `z=0` đóng góp dương, phần nằm dưới đóng góp âm.

Tương tự, với hàm ba biến `f(x,y,z)` trên miền không gian `E`:

\[
\boxed{\iiint_E f(x,y,z)\,dV,}
\]

trong đó `dV` là phần tử thể tích, thường là `dx\,dy\,dz` trong tọa độ Descartes.

## 2. Tổng Riemann và ý nghĩa của tích phân kép

Chia miền `D` thành các mảnh nhỏ `D_1,D_2,\ldots,D_n`. Chọn một điểm `(x_i^*,y_i^*)` trong mỗi mảnh và gọi diện tích mảnh là `\Delta A_i`. Tổng:

\[
\sum_{i=1}^{n} f(x_i^*,y_i^*)\,\Delta A_i
\]

ước lượng tổng giá trị của hàm trên toàn miền. Khi kích thước lớn nhất của các mảnh tiến về 0 và giới hạn tồn tại, ta thu được:

\[
\iint_D f(x,y)\,dA
=\lim_{\max \operatorname{diam}(D_i)\to0}
\sum_{i=1}^{n} f(x_i^*,y_i^*)\,\Delta A_i.
\]

Nếu `f` liên tục trên miền đóng và bị chặn `D` có biên đủ tốt, tích phân kép tồn tại.

### Các trường hợp thường gặp

- Nếu `f(x,y)=1`, tích phân bằng diện tích miền:

  \[
  \iint_D 1\,dA=\operatorname{Area}(D).
  \]

- Nếu `f(x,y)=\rho(x,y)` là mật độ khối lượng trên một tấm mỏng, tích phân cho tổng khối lượng:

  \[
  M=\iint_D \rho(x,y)\,dA.
  \]

- Nếu `f(x,y)` là mật độ xác suất chung, tích phân trên một miền cho xác suất biến ngẫu nhiên rơi vào miền đó.

## 3. Miền hình chữ nhật và tích phân lặp

Với miền hình chữ nhật:

\[
D=[a,b]\times[c,d],
\]

tích phân kép của hàm liên tục có thể tính bằng tích phân lặp:

\[
\boxed{
\iint_D f(x,y)\,dA
=\int_a^b\left(\int_c^d f(x,y)\,dy\right)dx.
}
\]

Ta cũng có thể tích phân theo thứ tự ngược:

\[
\iint_D f(x,y)\,dA
=\int_c^d\left(\int_a^b f(x,y)\,dx\right)dy.
\]

Trong tích phân trong, biến đang tích phân được xem là biến lấy tích phân; các biến còn lại được giữ cố định.

### Ví dụ

Tính:

\[
I=\int_0^2\int_0^1 (x+2y)\,dy\,dx.
\]

Tích phân trong theo `y`:

\[
\begin{aligned}
\int_0^1(x+2y)\,dy
&=[xy+y^2]_0^1\\
&=x+1.
\end{aligned}
\]

Tiếp theo:

\[
I=\int_0^2(x+1)\,dx
=\left[\frac{x^2}{2}+x\right]_0^2=4.
\]

## 4. Miền loại I và loại II

Không phải miền nào cũng là hình chữ nhật. Ta thường mô tả miền bằng các cận phụ thuộc.

### Miền loại I: cận của y phụ thuộc x

Miền có dạng:

\[
D=\{(x,y):a\le x\le b,\ g_1(x)\le y\le g_2(x)\}.
\]

Tích phân:

\[
\boxed{
\iint_D f(x,y)\,dA
=\int_a^b\int_{g_1(x)}^{g_2(x)}
f(x,y)\,dy\,dx.
}
\]

Ta quét miền theo các lát thẳng đứng: cố định `x` rồi cho `y` chạy từ biên dưới đến biên trên.

### Miền loại II: cận của x phụ thuộc y

Miền có dạng:

\[
D=\{(x,y):c\le y\le d,\ h_1(y)\le x\le h_2(y)\}.
\]

Tích phân:

\[
\boxed{
\iint_D f(x,y)\,dA
=\int_c^d\int_{h_1(y)}^{h_2(y)}
f(x,y)\,dx\,dy.
}
\]

Ta quét miền theo các lát nằm ngang: cố định `y` rồi cho `x` chạy từ biên trái đến biên phải.

Một miền có thể mô tả được theo cả hai kiểu. Việc chọn kiểu nào phụ thuộc vào hình dạng miền và biểu thức tích phân.

## 5. Đổi thứ tự tích phân

Đổi thứ tự tích phân nghĩa là mô tả cùng một miền `D` bằng các lát theo hướng khác. Không được chỉ hoán đổi ký hiệu `dx` và `dy` mà giữ nguyên các cận; phải xác định lại biên của miền.

### Ví dụ miền tam giác

Cho:

\[
D=\{(x,y):0\le x\le1,\ 0\le y\le x\}.
\]

Theo lát thẳng đứng:

\[
\iint_D f(x,y)\,dA
=\int_0^1\int_0^x f(x,y)\,dy\,dx.
\]

Để đổi thứ tự, từ các bất đẳng thức ta có `0\le y\le x\le1`. Với `y` cố định, `x` chạy từ `y` đến 1. Vì vậy:

\[
\boxed{
\iint_D f(x,y)\,dA
=\int_0^1\int_y^1 f(x,y)\,dx\,dy.
}
\]

Nếu chọn `f(x,y)=1`, hai cách đều cho diện tích:

\[
\int_0^1\int_0^x1\,dy\,dx
=\int_0^1x\,dx=\frac12,
\]

\[
\int_0^1\int_y^1 1\,dx\,dy
=\int_0^1(1-y)\,dy=\frac12.
\]

Kết quả trùng nhau vì cả hai tích phân mô tả cùng một tam giác.

## 6. Định lý Fubini và Tonelli

**Định lý Fubini** cho phép chuyển tích phân nhiều chiều thành tích phân lặp và đổi thứ tự tích phân khi hàm khả tích tuyệt đối. Với hàm liên tục trên miền chữ nhật đóng, điều kiện này được thỏa mãn.

Trong trường hợp tổng quát, nếu:

\[
\iint_D |f(x,y)|\,dA<\infty,
\]

thì các tích phân lặp tương ứng tồn tại theo nghĩa thích hợp và:

\[
\iint_D f(x,y)\,dA
=\int\left(\int f(x,y)\,dy\right)dx
=\int\left(\int f(x,y)\,dx\right)dy.
\]

**Định lý Tonelli** áp dụng cho hàm đo được không âm: có thể đổi thứ tự tích phân ngay cả khi giá trị tích phân là vô hạn.

Không nên dùng Fubini một cách máy móc cho tích phân suy rộng có phần dương và phần âm đều phân kỳ. Trong trường hợp đó, đổi thứ tự có thể làm thay đổi kết quả hoặc khiến biểu thức không được xác định.

## 7. Tích phân ba lớp

Với miền không gian `E`, tích phân ba lớp:

\[
\iiint_E f(x,y,z)\,dV
\]

cộng dồn giá trị hàm trên các phần tử thể tích nhỏ.

Nếu miền là hộp:

\[
E=[a,b]\times[c,d]\times[e,g],
\]

ta có thể viết:

\[
\iiint_E f\,dV
=\int_a^b\int_c^d\int_e^g
f(x,y,z)\,dz\,dy\,dx
\]

với điều kiện tích phân phù hợp. Có thể chọn các thứ tự tích phân khác.

### Miền có cận phụ thuộc

Ví dụ miền nằm dưới mặt `z=u(x,y)`, phía trên mặt `z=l(x,y)` và có hình chiếu `D` trên mặt phẳng `xy`:

\[
E=\{(x,y,z):(x,y)\in D,\ l(x,y)\le z\le u(x,y)\}.
\]

Khi đó:

\[
\boxed{
\iiint_E f(x,y,z)\,dV
=\iint_D\int_{l(x,y)}^{u(x,y)}
f(x,y,z)\,dz\,dA.
}
\]

## 8. Tích phân nhiều chiều trong bài toán vật lý và xác suất

### Khối lượng của vật thể

Nếu vật thể ba chiều có mật độ khối lượng `\rho(x,y,z)`:

\[
M=\iiint_E \rho(x,y,z)\,dV.
\]

Nếu mật độ không đổi `\rho_0`:

\[
M=\rho_0\operatorname{Volume}(E).
\]

### Tâm khối lượng của tấm mỏng

Với mật độ `\rho(x,y)` trên miền `D`:

\[
M=\iint_D\rho(x,y)\,dA,
\]

\[
\bar x=\frac1M\iint_Dx\rho(x,y)\,dA,\qquad
\bar y=\frac1M\iint_Dy\rho(x,y)\,dA.
\]

### Xác suất chung

Nếu `f_{X,Y}(x,y)` là mật độ xác suất chung:

\[
P((X,Y)\in D)=\iint_D f_{X,Y}(x,y)\,dA.
\]

Điều kiện chuẩn hóa:

\[
\iint_{\mathbb R^2}f_{X,Y}(x,y)\,dA=1.
\]

Kỳ vọng của hàm hai biến `g(X,Y)`:

\[
E[g(X,Y)]
=\iint_{\mathbb R^2}g(x,y)f_{X,Y}(x,y)\,dA,
\]

khi kỳ vọng tồn tại.

## 9. Vì sao cần đổi biến?

Trong tọa độ Descartes, miền tích phân có thể có biên cong hoặc biểu thức hàm phức tạp. Đổi biến giúp:

- Đưa miền cong thành hình chữ nhật, hình tròn hoặc hình cầu đơn giản hơn.
- Biến một biểu thức chứa `x^2+y^2` thành biểu thức chỉ phụ thuộc bán kính.
- Tách các biến trong hàm dưới dấu tích phân.
- Khai thác đối xứng của miền.
- Đưa bài toán về các hệ tọa độ phù hợp với hình học của nó.

Tuy nhiên, đổi biến phải giữ đúng giá trị tích phân. Khi thay đổi tọa độ, phần tử diện tích hoặc thể tích cũng thay đổi. Hệ số điều chỉnh chính là trị tuyệt đối định thức Jacobian.

## 10. Định lý đổi biến trong hai chiều

Giả sử phép biến đổi:

\[
T(u,v)=(x(u,v),y(u,v))
\]

ánh xạ miền `U` trong mặt phẳng `uv` đến miền `D` trong mặt phẳng `xy`. Nếu phép biến đổi khả vi, một-một trên miền đang xét và có Jacobian khác 0 (ngoại trừ các biên hoặc tập có diện tích bằng 0 phù hợp), thì:

\[
\boxed{
\iint_D f(x,y)\,dx\,dy
=\iint_U f(x(u,v),y(u,v))
\,|J_T(u,v)|\,du\,dv.
}
\]

Trong đó:

\[
\boxed{
J_T(u,v)=
\frac{\partial(x,y)}{\partial(u,v)}
=
\begin{vmatrix}
\dfrac{\partial x}{\partial u}
&
\dfrac{\partial x}{\partial v}\\[6pt]
\dfrac{\partial y}{\partial u}
&
\dfrac{\partial y}{\partial v}
\end{vmatrix}.
}
\]

Khai triển:

\[
J_T=
\frac{\partial x}{\partial u}
\frac{\partial y}{\partial v}
-
\frac{\partial x}{\partial v}
\frac{\partial y}{\partial u}.
\]

Ta lấy trị tuyệt đối vì diện tích luôn không âm, còn định thức có thể âm khi phép biến đổi đảo hướng.

### Ý nghĩa hình học của Jacobian

Xét một hình chữ nhật nhỏ có cạnh `du` và `dv` trong mặt phẳng tham số. Sau phép biến đổi, nó gần đúng thành một hình bình hành trong mặt phẳng `xy`. Diện tích hình bình hành xấp xỉ:

\[
dA=|J_T(u,v)|\,du\,dv.
\]

Vì vậy, Jacobian là hệ số co giãn diện tích cục bộ.

## 11. Ma trận đạo hàm và định thức Jacobian

Ma trận:

\[
DT(u,v)=
\begin{bmatrix}
\partial x/\partial u&\partial x/\partial v\\
\partial y/\partial u&\partial y/\partial v
\end{bmatrix}
\]

được gọi là ma trận đạo hàm (hoặc ma trận Jacobi) của phép biến đổi. Định thức của nó là Jacobian.

Nếu `J_T(u,v)=0` tại một điểm, ma trận đạo hàm suy biến và định lý hàm ngược không bảo đảm tồn tại phép nghịch đảo khả vi trong lân cận điểm đó. Phép biến đổi có thể làm co một hướng xuống bậc thấp hơn, nên cần xem xét riêng điểm suy biến.

Một phép đổi biến toàn cục cần kiểm tra tính một-một trên miền hoặc chia miền thành các phần mà phép biến đổi là một-một. Nếu một vùng trong miền tham số bị ánh xạ nhiều lần lên cùng một điểm, tích phân có thể bị đếm lặp.

## 12. Đổi biến tuyến tính

Một phép biến đổi tuyến tính trong hai chiều có dạng:

\[
\begin{bmatrix}x\\y\end{bmatrix}
=A\begin{bmatrix}u\\v\end{bmatrix},
\qquad
A=\begin{bmatrix}a&b\\c&d\end{bmatrix}.
\]

Jacobian là:

\[
J_T=\det(A)=ad-bc.
\]

Do đó:

\[
dA=|\det(A)|\,du\,dv.
\]

Nếu `A` khả nghịch, hình vuông đơn vị trong mặt phẳng `uv` được biến thành hình bình hành trong mặt phẳng `xy` có diện tích `|\det(A)|`.

### Ví dụ: diện tích hình elip

Xét elip:

\[
\frac{x^2}{a^2}+\frac{y^2}{b^2}\le1,
\qquad a,b>0.
\]

Đặt:

\[
x=au,\qquad y=bv.
\]

Miền elip được đưa về đĩa đơn vị:

\[
u^2+v^2\le1.
\]

Jacobian:

\[
J_T=
\begin{vmatrix}
a&0\\
0&b
\end{vmatrix}
=ab.
\]

Diện tích elip:

\[
\begin{aligned}
\operatorname{Area}(D)
&=\iint_{u^2+v^2\le1}ab\,du\,dv\\
&=ab\pi.
\end{aligned}
\]

Vậy:

\[
\boxed{\operatorname{Area}(D)=\pi ab.}
\]

## 13. Tọa độ cực

Khi miền có dạng hình tròn, vành khăn hoặc hàm phụ thuộc vào `x^2+y^2`, tọa độ cực thường đơn giản hơn tọa độ Descartes.

Phép đổi tọa độ:

\[
\boxed{x=r\cos\theta,\qquad y=r\sin\theta.}
\]

Trong đó:

- `r\ge0` là khoảng cách từ điểm đến gốc tọa độ.
- `\theta` là góc tạo bởi vectơ vị trí với trục `x` dương.

Ta có:

\[
r=\sqrt{x^2+y^2},\qquad
\theta=\operatorname{atan2}(y,x).
\]

### Jacobian của tọa độ cực

Ma trận đạo hàm:

\[
\begin{bmatrix}
\partial x/\partial r&\partial x/\partial\theta\\
\partial y/\partial r&\partial y/\partial\theta
\end{bmatrix}
=
\begin{bmatrix}
\cos\theta&-r\sin\theta\\
\sin\theta&r\cos\theta
\end{bmatrix}.
\]

Định thức:

\[
\begin{aligned}
J
&=r\cos^2\theta+r\sin^2\theta\\
&=r.
\end{aligned}
\]

Vì `r\ge0`:

\[
\boxed{dA=r\,dr\,d\theta.}
\]

Hệ số `r` là phần không được bỏ qua khi đổi từ `dx\,dy` sang `dr\,d\theta`.

### Miền hình tròn

Đĩa bán kính `R` tâm gốc có mô tả:

\[
0\le r\le R,\qquad0\le\theta\le2\pi.
\]

Với hình quạt góc `\alpha\le\theta\le\beta`:

\[
0\le r\le R,\qquad \alpha\le\theta\le\beta.
\]

Với vành khăn có bán kính trong `R_1` và bán kính ngoài `R_2`:

\[
R_1\le r\le R_2,\qquad0\le\theta\le2\pi.
\]

## 14. Ví dụ tích phân trong tọa độ cực

Tính tích phân:

\[
I=\iint_D(x^2+y^2)\,dA,
\]

trong đó `D` là đĩa bán kính `R` tâm gốc.

Trong tọa độ cực:

\[
x^2+y^2=r^2,\qquad dA=r\,dr\,d\theta.
\]

Do đó:

\[
\begin{aligned}
I
&=\int_0^{2\pi}\int_0^R r^2\cdot r\,dr\,d\theta\\
&=\int_0^{2\pi}\left[\frac{r^4}{4}\right]_0^R d\theta\\
&=\int_0^{2\pi}\frac{R^4}{4}\,d\theta\\
&=\boxed{\frac{\pi R^4}{2}.}
\end{aligned}
\]

Nếu quên hệ số Jacobian `r`, kết quả sẽ sai cả về giá trị lẫn thứ nguyên.

### Ví dụ: diện tích đĩa

Đặt `f(x,y)=1`:

\[
\begin{aligned}
\operatorname{Area}(D)
&=\int_0^{2\pi}\int_0^R r\,dr\,d\theta\\
&=2\pi\cdot\frac{R^2}{2}\\
&=\boxed{\pi R^2.}
\end{aligned}
\]

## 15. Tích phân ba chiều và định lý đổi biến

Với phép biến đổi:

\[
T(u,v,w)=(x(u,v,w),y(u,v,w),z(u,v,w)),
\]

Jacobian là định thức:

\[
\boxed{
J_T=
\frac{\partial(x,y,z)}{\partial(u,v,w)}
=
\begin{vmatrix}
x_u&x_v&x_w\\
y_u&y_v&y_w\\
z_u&z_v&z_w
\end{vmatrix}.
}
\]

Phần tử thể tích biến đổi theo:

\[
\boxed{dV=|J_T|\,du\,dv\,dw.}
\]

Vì vậy:

\[
\boxed{
\iiint_E f(x,y,z)\,dV
=\iiint_U f(T(u,v,w))|J_T|\,du\,dv\,dw.
}
\]

Điều kiện khả vi, tính một-một và không suy biến được áp dụng tương tự như trường hợp hai chiều.

## 16. Tọa độ trụ

Tọa độ trụ là mở rộng của tọa độ cực cho không gian ba chiều:

\[
\boxed{x=r\cos\theta,\quad
y=r\sin\theta,\quad
z=z.}
\]

Hai tọa độ đầu mô tả vị trí trên mặt phẳng `xy`; tọa độ `z` giữ nguyên chiều cao.

Jacobian:

\[
J=
\begin{vmatrix}
\cos\theta&-r\sin\theta&0\\
\sin\theta&r\cos\theta&0\\
0&0&1
\end{vmatrix}
=r.
\]

Do đó:

\[
\boxed{dV=r\,dr\,d\theta\,dz.}
\]

Tọa độ trụ phù hợp với miền có đối xứng quanh một trục, ví dụ hình trụ, ống, đĩa dày hoặc vật thể có mặt cắt tròn.

### Ví dụ: thể tích hình trụ

Hình trụ bán kính `R`, chiều cao `H` có miền:

\[
0\le r\le R,\quad
0\le\theta\le2\pi,\quad
0\le z\le H.
\]

Thể tích:

\[
\begin{aligned}
V
&=\int_0^H\int_0^{2\pi}\int_0^R
r\,dr\,d\theta\,dz\\
&=H\cdot2\pi\cdot\frac{R^2}{2}\\
&=\boxed{\pi R^2H.}
\end{aligned}
\]

## 17. Tọa độ cầu

Tọa độ cầu phù hợp với miền có đối xứng quanh một điểm, chẳng hạn hình cầu hoặc vỏ cầu.

Ta dùng quy ước:

- `\rho\ge0`: khoảng cách đến gốc tọa độ.
- `\theta`: góc phương vị trong mặt phẳng `xy`, từ trục `x` dương.
- `\phi`: góc cực đo từ trục `z` dương, với `0\le\phi\le\pi`.

Phép đổi tọa độ:

\[
\boxed{
\begin{aligned}
x&=\rho\sin\phi\cos\theta,\\
y&=\rho\sin\phi\sin\theta,\\
z&=\rho\cos\phi.
\end{aligned}
}
\]

Miền góc đầy đủ:

\[
0\le\theta<2\pi,\qquad0\le\phi\le\pi.
\]

Jacobian của phép đổi tọa độ cầu có trị tuyệt đối:

\[
\boxed{|J|=\rho^2\sin\phi.}
\]

Vì vậy:

\[
\boxed{dV=\rho^2\sin\phi\,d\rho\,d\phi\,d\theta.}
\]

Hệ số `\rho^2\sin\phi` phản ánh diện tích mặt cầu tăng theo bình phương bán kính và độ dài cung theo góc cực.

Một số tài liệu đổi vai trò ký hiệu `\theta` và `\phi`. Khi dùng công thức tọa độ cầu, cần kiểm tra quy ước góc trước khi áp dụng Jacobian.

## 18. Ví dụ: thể tích hình cầu bằng tọa độ cầu

Xét khối cầu bán kính `R` tâm gốc:

\[
x^2+y^2+z^2\le R^2.
\]

Trong tọa độ cầu, miền trở thành:

\[
0\le\rho\le R,\quad
0\le\phi\le\pi,\quad
0\le\theta\le2\pi.
\]

Thể tích:

\[
\begin{aligned}
V
&=\int_0^{2\pi}\int_0^\pi\int_0^R
\rho^2\sin\phi\,d\rho\,d\phi\,d\theta\\
&=\left[\frac{\rho^3}{3}\right]_0^R
\left[-\cos\phi\right]_0^\pi
[\,\theta\,]_0^{2\pi}\\
&=\frac{R^3}{3}\cdot2\cdot2\pi\\
&=\boxed{\frac{4\pi R^3}{3}.}
\end{aligned}
\]

Tọa độ cầu biến miền cầu thành một hộp trong các biến `\rho`, `\phi`, `\theta`, giúp cận tích phân đơn giản.

## 19. So sánh tọa độ Descartes, cực, trụ và cầu

| Hệ tọa độ | Phép đổi | Phần tử diện tích/thể tích | Miền phù hợp |
|---|---|---|---|
| Descartes 2D | `x,y` | `dx\,dy` | Hình chữ nhật, miền có cận hàm đơn giản |
| Cực 2D | `x=r\cos\theta`, `y=r\sin\theta` | `r\,dr\,d\theta` | Đĩa, vành khăn, hình quạt |
| Descartes 3D | `x,y,z` | `dx\,dy\,dz` | Hộp, miền có cận Descartes đơn giản |
| Trụ | `x=r\cos\theta`, `y=r\sin\theta`, `z=z` | `r\,dr\,d\theta\,dz` | Hình trụ, đối xứng quanh trục |
| Cầu | `\rho,\phi,\theta` | `\rho^2\sin\phi\,d\rho\,d\phi\,d\theta` | Hình cầu, vỏ cầu, đối xứng tâm |

Chọn hệ tọa độ dựa trên hình dạng miền và biểu thức của hàm. Không phải miền tròn nào cũng bắt buộc dùng tọa độ cực; đôi khi tọa độ Descartes vẫn cho phép tính đơn giản hơn.

## 20. Ví dụ: tích phân trên miền vành khăn

Cho miền:

\[
D=\{(x,y):R_1^2\le x^2+y^2\le R_2^2\},
\qquad0\le R_1<R_2.
\]

Tính:

\[
I=\iint_D (x^2+y^2)\,dA.
\]

Miền và hàm đều có đối xứng tròn, nên dùng tọa độ cực:

\[
R_1\le r\le R_2,\qquad0\le\theta\le2\pi.
\]

Ta có:

\[
\begin{aligned}
I
&=\int_0^{2\pi}\int_{R_1}^{R_2}r^2\cdot r\,dr\,d\theta\\
&=2\pi\left[\frac{r^4}{4}\right]_{R_1}^{R_2}\\
&=\boxed{\frac{\pi}{2}(R_2^4-R_1^4).}
\end{aligned}
\]

## 21. Đổi biến để tách tích phân

Một phép đổi biến phù hợp có thể biến biểu thức phức tạp thành tích của các hàm theo từng biến.

Ví dụ, nếu sau đổi biến ta có:

\[
f(x(u,v),y(u,v))|J_T(u,v)|
=g(u)h(v)
\]

và miền mới là hình chữ nhật `U=[a,b]\times[c,d]`, thì:

\[
\begin{aligned}
\iint_Ug(u)h(v)\,du\,dv
&=\left(\int_a^b g(u)\,du\right)
\left(\int_c^d h(v)\,dv\right),
\end{aligned}
\]

khi các tích phân tồn tại. Việc tách biến giúp giảm một tích phân nhiều chiều thành các tích phân một chiều độc lập.

Tuy nhiên, chỉ được tách khi cả miền và hàm dưới dấu tích phân thực sự phân tích được theo các biến. Không thể tách tích phân trên miền tam giác thành tích hai tích phân độc lập nếu cận của một biến phụ thuộc biến còn lại.

## 22. Đổi biến tổng quát trong ba chiều và thể tích cục bộ

Một phép biến đổi ba chiều có ma trận đạo hàm:

\[
DT=
\begin{bmatrix}
x_u&x_v&x_w\\
y_u&y_v&y_w\\
z_u&z_v&z_w
\end{bmatrix}.
\]

Các cột của ma trận biểu diễn ba vectơ tiếp tuyến của ảnh khi thay đổi lần lượt `u`, `v`, `w`. Thể tích hình hộp song song tạo bởi ba vectơ đó bằng trị tuyệt đối định thức:

\[
dV=|\det(DT)|\,du\,dv\,dw.
\]

Đây là phiên bản ba chiều của hệ số co giãn diện tích. Trong `n` chiều, trị tuyệt đối định thức Jacobian tiếp tục mô tả hệ số co giãn thể tích `n` chiều.

## 23. Điều kiện và giới hạn của phép đổi biến

Khi dùng định lý đổi biến, cần chú ý:

1. Phép biến đổi phải đủ trơn trên miền đang xét (thường là khả vi liên tục).
2. Phép biến đổi phải một-một trên miền, hoặc miền phải được chia thành các phần một-một.
3. Jacobian không được bằng 0 trong phần nội miền quan trọng đối với phép đổi biến; các điểm suy biến trên biên có thể được xử lý riêng nếu có độ đo bằng 0 và tích phân phù hợp.
4. Miền mới phải được mô tả chính xác, không bỏ sót hoặc đếm lặp.
5. Phải dùng trị tuyệt đối của Jacobian trong tích phân diện tích hoặc thể tích.
6. Hàm sau đổi biến phải được thay đúng `x=x(u,v)` và `y=y(u,v)` (hoặc ba biến tương ứng).

Với tọa độ cực, góc tại gốc tọa độ không xác định duy nhất và Jacobian bằng 0 tại `r=0`. Điều này không làm hỏng tích phân trên đĩa vì gốc là một điểm có diện tích bằng 0; miền có thể được xử lý bằng giới hạn hoặc bỏ điểm đó khỏi phần nội miền.

Với tọa độ cầu, góc phương vị không xác định tại hai cực và các góc không có ý nghĩa tại gốc. Các tập suy biến này có thể tích bằng 0; công thức Jacobian vẫn cho phép tính tích phân trên khối cầu thông thường.

## 24. Quy trình giải tích phân nhiều chiều

Khi nhận một bài toán tích phân kép hoặc ba lớp, hãy làm theo:

1. **Xác định đại lượng:** diện tích, thể tích, khối lượng, xác suất hay kỳ vọng.
2. **Mô tả miền:** viết miền bằng hình vẽ, bất đẳng thức hoặc các cận.
3. **Chọn hệ tọa độ:** dùng Descartes, cực, trụ hoặc cầu dựa trên đối xứng và hình dạng miền.
4. **Nếu tích phân lặp:** chọn thứ tự tích phân giúp cận đơn giản và biểu thức dễ tính.
5. **Nếu đổi biến:** viết rõ phép biến đổi và miền tham số tương ứng.
6. **Tính Jacobian:** lập ma trận đạo hàm và tính định thức.
7. **Đổi phần tử đo:** thay `dA` bằng `|J|du\,dv`, hoặc `dV` bằng `|J|du\,dv\,dw`.
8. **Thay hàm:** biểu diễn toàn bộ hàm dưới dấu tích phân theo biến mới.
9. **Tính tích phân:** thực hiện tích phân lặp theo thứ tự đã chọn.
10. **Kiểm tra kết quả:** xem dấu, đơn vị, miền và trường hợp đối xứng có hợp lý không.

Trước khi kết luận, hãy tự hỏi:

- Cận tích phân có mô tả đúng toàn bộ miền và chỉ một lần không?
- Thứ tự tích phân có phù hợp với cách mô tả miền không?
- Điều kiện dùng Fubini hoặc Tonelli có được thỏa mãn không?
- Phép đổi biến có một-một trên miền đang xét không?
- Jacobian được tính theo đúng thứ tự biến và lấy trị tuyệt đối chưa?
- Đã thay đổi cả hàm, miền và phần tử diện tích/thể tích chưa?
- Kết quả có khớp với một trường hợp hình học đơn giản để kiểm tra không?

## 25. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Đổi thứ tự `dx`, `dy` nhưng giữ nguyên cận | Cận cũ có thể mô tả lát theo hướng khác và không còn đúng | Vẽ hoặc viết lại miền trước khi đổi thứ tự |
| Quên phần tử diện tích/thể tích | Tích phân không còn cộng dồn đúng kích thước hình học | Viết `dA`, `dV` ngay khi thiết lập tích phân |
| Dùng Fubini cho tích phân suy rộng không hội tụ tuyệt đối | Đổi thứ tự có thể không hợp lệ | Kiểm tra khả tích tuyệt đối hoặc điều kiện Tonelli |
| Quên Jacobian khi đổi biến | Phép biến đổi đã làm co giãn diện tích/thể tích | Tính định thức đạo hàm trước khi tích phân |
| Dùng Jacobian có dấu trong tích phân diện tích | Đổi hướng có thể làm định thức âm dù diện tích không âm | Dùng `|J|` |
| Chỉ thay hàm mà không đổi miền | Các cận vẫn thuộc hệ tọa độ cũ | Chuyển cả miền sang biến mới |
| Dùng nhầm công thức tọa độ cầu | Quy ước góc giữa các tài liệu có thể khác nhau | Ghi rõ định nghĩa góc rồi tính Jacobian |
| Bỏ hệ số `r` trong tọa độ cực hoặc trụ | Diện tích và thể tích bị tính sai | Dùng `dA=r\,dr\,d\theta`, `dV=r\,dr\,d\theta\,dz` |
| Bỏ hệ số `\rho^2\sin\phi` trong tọa độ cầu | Phần tử thể tích không đúng | Dùng `dV=\rho^2\sin\phi\,d\rho\,d\phi\,d\theta` theo quy ước đã nêu |
| Để phép biến đổi đếm một vùng nhiều lần | Tích phân bị nhân lặp | Kiểm tra tính một-một hoặc chia miền |
| Chọn hệ tọa độ không phù hợp | Cận và biểu thức có thể phức tạp hơn | Chọn tọa độ theo đối xứng và biên miền |

## 26. Ứng dụng trong khoa học máy tính

### Mật độ xác suất nhiều biến

Một mô hình xác suất cho nhiều đặc trưng thường dùng mật độ chung `f(x_1,\ldots,x_n)`. Tích phân trên miền cho xác suất, còn tích phân trên toàn miền xác định kiểm tra chuẩn hóa. Đổi biến giúp tính xác suất sau một phép biến đổi dữ liệu hoặc chuyển sang các biến có cấu trúc thuận tiện hơn.

### Đồ họa và hình học tính toán

Tính thể tích vật thể, khối lượng, trọng tâm hoặc các đại lượng tích lũy trên vùng không gian thường dẫn đến tích phân ba lớp. Tọa độ trụ và cầu phù hợp với các đối tượng có đối xứng tròn hoặc cầu.

### Học máy

Các mô hình biến ẩn, mô hình sinh và suy luận xác suất có thể yêu cầu biến đổi biến ngẫu nhiên liên tục. Jacobian xuất hiện khi chuyển mật độ xác suất qua một phép biến đổi khả nghịch. Đây là cơ sở toán học của các mô hình chuẩn hóa dòng (*normalizing flows*).

### Xử lý tín hiệu và mô phỏng

Năng lượng, công suất tích lũy hoặc mật độ trên miền không gian có thể được tính bằng tích phân nhiều chiều. Việc chọn tọa độ phù hợp giúp giảm chi phí tính toán và khai thác đối xứng.

## 27. Ghi nhớ

- Tích phân kép cộng dồn hàm trên miền phẳng; tích phân ba lớp cộng dồn hàm trên miền không gian.
- Tích phân lặp là cách tính tích phân nhiều chiều theo từng biến khi các điều kiện thích hợp được thỏa mãn.
- Định lý Fubini cho phép đổi thứ tự khi hàm khả tích tuyệt đối; Tonelli áp dụng cho hàm không âm.
- Đổi thứ tự tích phân đòi hỏi mô tả lại miền và các cận, không chỉ hoán đổi `dx` với `dy`.
- Phép đổi biến tổng quát biến phần tử diện tích/thể tích bằng trị tuyệt đối định thức Jacobian.
- Trong hai chiều, `dA=|J|du\,dv`; trong ba chiều, `dV=|J|du\,dv\,dw`.
- Tọa độ cực: `x=r\cos\theta`, `y=r\sin\theta`, `dA=r\,dr\,d\theta`.
- Tọa độ trụ: `dV=r\,dr\,d\theta\,dz`.
- Tọa độ cầu theo quy ước góc cực `\phi`: `dV=\rho^2\sin\phi\,d\rho\,d\phi\,d\theta`.
- Khi đổi biến phải đổi đồng thời hàm, miền và phần tử đo.
- Kiểm tra tính một-một, Jacobian, cận và đơn vị giúp tránh đếm thiếu hoặc đếm lặp.
- Tích phân nhiều chiều và Jacobian có ứng dụng trong xác suất, học máy, đồ họa, mô phỏng và xử lý tín hiệu.
