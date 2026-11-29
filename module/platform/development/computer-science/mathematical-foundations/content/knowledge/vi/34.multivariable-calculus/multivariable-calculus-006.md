# Khả vi toàn phần và xấp xỉ tuyến tính

Đạo hàm riêng kiểm tra sự thay đổi theo từng trục tọa độ. Khả vi toàn phần đặt một yêu cầu mạnh hơn: có một ánh xạ tuyến tính duy nhất mô tả đúng sự thay đổi bậc nhất khi các tọa độ có thể cùng dịch chuyển theo bất kỳ cách nào.

Yêu cầu này là nền tảng cho tuyến tính hóa mô hình, lan truyền sai số, quy tắc chuỗi nhiều biến và việc dùng Jacobian trong các thuật toán. Phần quan trọng không chỉ là viết một biểu thức tuyến tính, mà còn là chứng minh phần dư nhỏ hơn bậc của độ dịch chuyển đầu vào.

## 1. Từ đạo hàm một biến đến một ánh xạ tuyến tính

Với hàm một biến khả vi tại \(a\), ta có

\[
f(a+h)=f(a)+f'(a)h+r(h),
\qquad
\frac{r(h)}{|h|}\to0.
\]

Phần \(f'(a)h\) là một ánh xạ tuyến tính từ thay đổi đầu vào \(h\) sang thay đổi đầu ra. Số \(f'(a)\) chính là hệ số của ánh xạ đó.

Trong nhiều biến, đầu vào thay đổi bằng một vectơ

\[
h=(h_1,\ldots,h_n)^T.
\]

Một số duy nhất thường không đủ mô tả mọi ảnh hưởng. Ta thay hệ số đạo hàm bằng một ánh xạ tuyến tính, có thể biểu diễn bằng ma trận.

Từ đây, chuẩn \(\|\cdot\|_2\) được dùng để đo độ lớn vectơ. Các chuẩn khác trong không gian hữu hạn chiều cho cùng khái niệm tồn tại đạo hàm toàn phần, dù các hằng số trong chặn sai số có thể thay đổi.

## 2. Định nghĩa khả vi toàn phần

Xét

\[
F:D\subseteq\mathbb R^n\to\mathbb R^m,
\]

và điểm \(a\) nằm trong phần trong của miền. Hàm \(F\) **khả vi toàn phần tại \(a\)** nếu tồn tại ánh xạ tuyến tính \(L:\mathbb R^n\to\mathbb R^m\) sao cho

\[
\boxed{
\lim_{h\to0,\ h\ne0}
\frac{\|F(a+h)-F(a)-Lh\|_2}{\|h\|_2}=0.}
\]

Ánh xạ \(L\) được gọi là đạo hàm toàn phần, ký hiệu \(DF(a)\). Viết

\[
F(a+h)=F(a)+DF(a)h+r(h),
\]

định nghĩa yêu cầu

\[
\boxed{r(h)=o(\|h\|_2).}
\]

Ký hiệu \(o(\|h\|_2)\) có nghĩa tỷ số chuẩn phần dư trên chuẩn đầu vào tiến về không.

Đây là giới hạn theo mọi vectơ \(h\to0\), không chỉ theo các trục, một số đường thẳng đã chọn hoặc một đường cong cụ thể.

### Đọc theo ε và δ

Với mọi \(\varepsilon>0\), phải có \(\delta>0\) sao cho

\[
0<\|h\|_2<\delta
\implies
\|F(a+h)-F(a)-DF(a)h\|_2
\le\varepsilon\|h\|_2.
\]

Cùng một \(\delta\) phải dùng được cho mọi hướng của \(h\). Chính sự kiểm soát đồng thời này phân biệt khả vi toàn phần với việc kiểm tra riêng từng đường đi cố định.

## 3. Ánh xạ đạo hàm là duy nhất

Giả sử hai ánh xạ tuyến tính \(L_1,L_2\) đều thỏa định nghĩa. Khi đó,

\[
(L_1-L_2)h=o(\|h\|_2).
\]

Với vectơ cố định \(v\ne0\), đặt \(h=tv\). Do tuyến tính,

\[
\frac{\|(L_1-L_2)tv\|_2}{\|tv\|_2}
=\frac{\|(L_1-L_2)v\|_2}{\|v\|_2}.
\]

Vế phải không phụ thuộc \(t\), nhưng phải tiến về không khi \(t\to0\). Vì vậy \((L_1-L_2)v=0\) với mọi \(v\), suy ra \(L_1=L_2\).

Nếu một đạo hàm toàn phần tồn tại, không có hai ma trận khác nhau cùng mô tả đúng phần bậc nhất theo nghĩa của định nghĩa.

## 4. Khả vi kéo theo liên tục và có các đạo hàm riêng

Từ

\[
F(a+h)-F(a)=DF(a)h+r(h),
\]

suy ra

\[
\|F(a+h)-F(a)\|_2
\le\|DF(a)\|_2\|h\|_2+\|r(h)\|_2\to0.
\]

Vì vậy, khả vi toàn phần kéo theo liên tục tại điểm.

Để tìm cột thứ \(i\) của ma trận đạo hàm, cho \(h=te_i\), với \(e_i\) là vectơ đơn vị thứ \(i\):

\[
\frac{F(a+te_i)-F(a)}t
=DF(a)e_i+\frac{r(te_i)}t.
\]

Phần dư tiến về không, nên đạo hàm riêng theo \(x_i\) tồn tại và bằng \(DF(a)e_i\).

Nếu \(F=(F_1,\ldots,F_m)^T\), ma trận của đạo hàm toàn phần là **Jacobian**:

\[
\boxed{
J_F(a)=\left[\frac{\partial F_i}{\partial x_j}(a)\right]_{i,j}.}
\]

Kích thước là \(m\times n\). Hàng theo đầu ra, cột theo đầu vào, và

\[
DF(a)h=J_F(a)h.
\]

Như vậy, nếu khả vi, các đạo hàm riêng xác định được ứng viên duy nhất cho ma trận đạo hàm. Nhưng tính được ứng viên này chưa chứng minh phần dư thỏa định nghĩa.

## 5. Hàm vô hướng: gradient, vi phân và mặt phẳng tiếp xúc

Với \(f:\mathbb R^n\to\mathbb R\), dùng gradient dạng cột:

\[
\nabla f(a)=
\begin{bmatrix}
f_{x_1}(a)\\
\vdots\\
f_{x_n}(a)
\end{bmatrix}.
\]

Ma trận đạo hàm là hàng

\[
Df(a)=\nabla f(a)^T.
\]

Khi \(f\) khả vi,

\[
\boxed{f(a+h)=f(a)+\nabla f(a)^Th+o(\|h\|_2).}
\]

Vi phân tại \(a\) là ánh xạ tuyến tính

\[
df_a(h)=\nabla f(a)^Th.
\]

Xấp xỉ giá trị hàm tại \(x\) gần \(a\) là hàm affine

\[
\boxed{\ell_a(x)=f(a)+\nabla f(a)^T(x-a).}
\]

Cần phân biệt \(df_a\), tuyến tính theo độ dịch chuyển, với \(\ell_a\), còn chứa giá trị gốc \(f(a)\). Một hàm affine không nhất thiết là ánh xạ tuyến tính theo \(x\).

Trong hai biến, đồ thị xấp xỉ là mặt phẳng

\[
z=f(a,b)+f_x(a,b)(x-a)+f_y(a,b)(y-b).
\]

Đây là mặt phẳng tiếp xúc theo mô hình bậc nhất khi khả vi toàn phần được thỏa mãn.

## 6. Ví dụ đầy đủ với phần dư tính được chính xác

Xét

\[
f(x,y)=x^2+xy+2y^2
\]

tại \(a=(1,2)^T\). Ta có

\[
f(1,2)=11,
\qquad
f_x=2x+y,
\qquad
f_y=x+4y,
\]

nên

\[
\nabla f(1,2)=(4,9)^T.
\]

Với độ dịch chuyển \((h,k)\), khai triển trực tiếp:

\[
f(1+h,2+k)
=11+4h+9k+h^2+hk+2k^2.
\]

Ứng viên đạo hàm là

\[
L(h,k)=4h+9k,
\]

và phần dư chính xác là

\[
r(h,k)=h^2+hk+2k^2.
\]

Dùng \(|hk|\le(h^2+k^2)/2\), ta được

\[
|r(h,k)|\le\frac52(h^2+k^2).
\]

Vì vậy,

\[
\frac{|r(h,k)|}{\sqrt{h^2+k^2}}
\le\frac52\sqrt{h^2+k^2}\to0.
\]

Đây là một chứng minh trực tiếp tính khả vi toàn phần, kiểm soát mọi cách \((h,k)\) tiến về gốc.

Mô hình affine là

\[
\ell(x,y)=11+4(x-1)+9(y-2).
\]

Với \((h,k)=(0.02,-0.01)\), thay đổi tuyến tính bằng \(-0.01\), nên dự đoán \(f\approx10.99\). Phần dư bằng \(0.0004\), và giá trị đúng là \(10.9904\).

## 7. Có đạo hàm riêng và liên tục vẫn chưa đủ

Xét

\[
g(x,y)=
\begin{cases}
\dfrac{xy}{\sqrt{x^2+y^2}},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Vì \(2|xy|\le x^2+y^2\),

\[
|g(x,y)|\le\frac12\sqrt{x^2+y^2},
\]

nên \(g\) liên tục tại gốc.

Trên mỗi trục, hàm bằng không, nên

\[
g_x(0,0)=g_y(0,0)=0.
\]

Nếu khả vi, đạo hàm toàn phần bắt buộc là ánh xạ không. Nhưng theo đường \((x,y)=(t,t)\),

\[
g(t,t)=\frac{|t|}{\sqrt2},
\]

và

\[
\frac{|g(t,t)-g(0,0)-0|}{\sqrt{t^2+t^2}}=\frac12.
\]

Tỷ số không tiến về không. Hàm không khả vi toàn phần tại gốc.

Lưu ý rằng phần dư thô vẫn tiến về không. Điều không đạt là tốc độ nhỏ hơn bậc khoảng cách. Chỉ kiểm tra \(r(h)\to0\) sẽ bỏ sót yêu cầu cốt lõi của định nghĩa.

## 8. Ngay cả kiểm tra mọi đường thẳng riêng lẻ cũng có thể chưa đủ

Xét

\[
q(x,y)=
\begin{cases}
\dfrac{x^3y}{x^6+y^2},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Theo một hướng cố định \(v=(u,v_2)\), nếu \(v_2\ne0\),

\[
\frac{q(tu,tv_2)-q(0,0)}t
=\frac{tu^3v_2}{t^4u^6+v_2^2}\to0.
\]

Nếu \(v_2=0\), thương sai phân cũng bằng không. Vậy mọi đạo hàm theo hướng cố định tại gốc đều tồn tại và bằng không.

Tuy nhiên, trên đường cong \(y=x^3\), với \(x\ne0\),

\[
q(x,x^3)=\frac12.
\]

Hàm thậm chí không liên tục tại gốc, nên không khả vi toàn phần.

Điểm khác biệt là khả vi toàn phần yêu cầu một chặn phần dư dùng đồng thời cho mọi độ dịch chuyển nhỏ, kể cả những độ dịch chuyển có hướng thay đổi theo kích thước. Hội tụ trên từng đường thẳng riêng không cung cấp sự kiểm soát chung đó.

## 9. Điều kiện đủ thực dụng: các đạo hàm riêng liên tục

Một định lý quan trọng: nếu các đạo hàm riêng của \(f\) tồn tại trong một lân cận của \(a\) và liên tục tại \(a\), thì \(f\) khả vi toàn phần tại \(a\).

Với hàm vectơ, áp dụng cho từng thành phần để có cùng kết luận về Jacobian. Đặc biệt, hàm thuộc lớp \(C^1\), tức có các đạo hàm riêng cấp một liên tục trên một miền mở, khả vi tại mọi điểm của miền đó.

### Vì sao liên tục của các đạo hàm riêng giúp ích?

Trong hai biến, tách thay đổi thành hai bước theo trục:

\[
\begin{aligned}
f(a+h,b+k)-f(a,b)
={}&f(a+h,b+k)-f(a,b+k)\\
&+f(a,b+k)-f(a,b).
\end{aligned}
\]

Dùng định lý giá trị trung bình trên các lát cắt thích hợp, khi bước tương ứng khác không:

\[
f(a+h,b+k)-f(a,b)
=f_x(\xi,b+k)h+f_y(a,\eta)k,
\]

với \(\xi\) nằm giữa \(a,a+h\), \(\eta\) nằm giữa \(b,b+k\).

Khi \((h,k)\to(0,0)\), tính liên tục của các đạo hàm riêng làm hai hệ số tiến về \(f_x(a,b)\), \(f_y(a,b)\). Hiệu với mô hình tuyến tính là

\[
\varepsilon_1(h,k)h+\varepsilon_2(h,k)k,
\]

trong đó hai \(\varepsilon_i\to0\). Bất đẳng thức Cauchy–Schwarz cho phần dư nhỏ hơn bậc \(\sqrt{h^2+k^2}\), như định nghĩa yêu cầu.

Trong nhiều biến, làm tương tự bằng cách thay từng tọa độ lần lượt. Điều kiện lân cận mở giúp những lát cắt đủ ngắn vẫn nằm trong miền.

## 10. Điều kiện C¹ là đủ, không phải cần

Khả vi tại một điểm không buộc các đạo hàm riêng liên tục tại điểm đó. Xét hàm không phụ thuộc \(y\):

\[
f(x,y)=
\begin{cases}
x^2\sin(1/x),&x\ne0,\\
0,&x=0.
\end{cases}
\]

Tại gốc,

\[
|f(x,y)|\le x^2\le x^2+y^2.
\]

Suy ra

\[
\frac{|f(x,y)-f(0,0)|}{\sqrt{x^2+y^2}}
\le\sqrt{x^2+y^2}\to0.
\]

Hàm khả vi tại gốc với đạo hàm bằng không.

Nhưng với \(x\ne0\),

\[
f_x(x,y)=2x\sin(1/x)-\cos(1/x),
\]

dao động khi \(x\to0\), trong khi \(f_x(0,0)=0\). Đạo hàm riêng không liên tục tại gốc.

Vì vậy, nếu kiểm tra điều kiện liên tục của các đạo hàm riêng thất bại, chưa thể kết luận hàm không khả vi. Có thể quay về định nghĩa và chặn trực tiếp phần dư, như ví dụ này.

## 11. Ví dụ Jacobian cho đầu ra vectơ

Xét

\[
F(x,y)=
\begin{bmatrix}
x^2+y\\
x-y^2
\end{bmatrix}.
\]

Tại \((1,2)\),

\[
F(1,2)=\begin{bmatrix}3\\-3\end{bmatrix},
\qquad
J_F(1,2)=\begin{bmatrix}2&1\\1&-4\end{bmatrix}.
\]

Với độ dịch chuyển \((h,k)^T\),

\[
F(1+h,2+k)
=
\begin{bmatrix}3\\-3\end{bmatrix}
+
\begin{bmatrix}2&1\\1&-4\end{bmatrix}
\begin{bmatrix}h\\k\end{bmatrix}
+
\begin{bmatrix}h^2\\-k^2\end{bmatrix}.
\]

Chuẩn phần dư được chặn bởi \(h^2+k^2\), nên là \(o(\sqrt{h^2+k^2})\).

Với \((h,k)=(0.01,-0.02)\), mô hình dự đoán thay đổi \((0,0.09)^T\), nên đầu ra xấp xỉ \((3,-2.91)^T\). Giá trị đúng là \((3.0001,-2.9104)^T\), khớp phần dư \((0.0001,-0.0004)^T\).

Jacobian không chỉ tập hợp độ nhạy riêng lẻ. Khi khả vi, nó cho một ánh xạ tuyến tính chung từ vectơ thay đổi đầu vào sang vectơ thay đổi đầu ra.

## 12. Quy tắc chuỗi là phép hợp thành các ánh xạ tuyến tính

Giả sử

\[
G:\mathbb R^n\to\mathbb R^p,
\qquad F:\mathbb R^p\to\mathbb R^m,
\]

với \(G\) khả vi tại \(a\), \(F\) khả vi tại \(G(a)\), và các miền phù hợp. Khi đó,

\[
\boxed{D(F\circ G)(a)=DF(G(a))\,DG(a).}
\]

Dưới dạng ma trận,

\[
J_{F\circ G}(a)=J_F(G(a))J_G(a).
\]

Kích thước xác nhận thứ tự:

\[
(m\times p)(p\times n)=m\times n.
\]

Một độ dịch chuyển \(h\) trước hết được \(DG(a)\) đưa sang thay đổi của biến trung gian, sau đó \(DF(G(a))\) đưa sang thay đổi đầu ra.

```mermaid
flowchart LR
    H["Thay đổi đầu vào h"] -->|"DG(a)"| K["Thay đổi bậc nhất của G"]
    K -->|"DF(G(a))"| O["Thay đổi bậc nhất của F sau G"]
```

Ví dụ, đặt \(G(x,y)=(x+y,x-y)^T\), \(F(u,v)=u^2+v^2\). Khi đó,

\[
J_G=\begin{bmatrix}1&1\\1&-1\end{bmatrix},
\qquad J_F(u,v)=\begin{bmatrix}2u&2v\end{bmatrix}.
\]

Tích cho

\[
J_{F\circ G}=\begin{bmatrix}4x&4y\end{bmatrix},
\]

đúng với \((F\circ G)(x,y)=2x^2+2y^2\).

Tính khả vi toàn phần giúp bảo đảm các phần dư khi hợp thành vẫn nhỏ hơn bậc đầu vào. Chỉ có một bảng các đạo hàm riêng mà thiếu giả thiết phù hợp chưa đủ để dùng quy tắc chuỗi tổng quát này.

## 13. Khi nào có chặn sai số bậc hai?

Khả vi chỉ bảo đảm \(r(h)=o(\|h\|_2)\). Nó không tự bảo đảm \(r(h)=O(\|h\|_2^2)\).

Ví dụ,

\[
f(x,y)=(x^2+y^2)^{3/4}
\]

có đạo hàm toàn phần bằng không tại gốc, vì phần dư là \(\|h\|_2^{3/2}\), và

\[
\frac{\|h\|_2^{3/2}}{\|h\|_2}=\|h\|_2^{1/2}\to0.
\]

Nhưng tỷ số với \(\|h\|_2^2\) tăng vô hạn, nên không có chặn bậc hai quanh gốc.

Một điều kiện mạnh hơn cho chặn cụ thể là \(f\) có các đạo hàm cấp hai liên tục trong một lân cận lồi, và ma trận Hessian

\[
H_f(x)=\left[\frac{\partial^2f}{\partial x_i\partial x_j}(x)\right]
\]

thỏa \(\|H_f(x)\|_2\le M\) trên đoạn nối \(a\) với \(a+h\). Khi đó,

\[
\boxed{
|f(a+h)-f(a)-\nabla f(a)^Th|
\le\frac M2\|h\|_2^2.}
\]

Có thể hiểu qua công thức phần dư dọc đoạn thẳng:

\[
r(h)=\int_0^1(1-t)\,h^TH_f(a+th)h\,dt.
\]

Chặn dạng này cung cấp một ngân sách sai số có thể tính được, thay vì chỉ khẳng định phần dư nhỏ về mặt giới hạn. Đoạn thẳng phải nằm trong vùng mà các giả thiết và chặn Hessian đúng.

## 14. Lan truyền sai số đầu vào

Với hàm vô hướng khả vi, phần tuyến tính thỏa

\[
|df_a(h)|=|\nabla f(a)^Th|
\le\|\nabla f(a)\|_2\|h\|_2.
\]

Nếu từng tọa độ có chặn \(|h_i|\le\varepsilon_i\), một chặn khác là

\[
|df_a(h)|\le\sum_{i=1}^{n}
\left|\frac{\partial f}{\partial x_i}(a)\right|\varepsilon_i.
\]

Đây là chặn cho phần bậc nhất. Nếu có thêm chặn phần dư bậc hai hợp lệ, có thể cộng phần đó vào để có bảo đảm cho độ thay đổi thực.

Với hàm ở mục 6, tại \((1,2)\), giả sử \(|h|\le0.01\), \(|k|\le0.02\). Phần tuyến tính có độ lớn không quá

\[
4\cdot0.01+9\cdot0.02=0.22.
\]

Chặn trực tiếp đã chứng minh cho phần dư là

\[
|r(h,k)|\le\frac52(h^2+k^2)
\le\frac52(0.01^2+0.02^2)=0.00125.
\]

Vì vậy, độ thay đổi thật có trị tuyệt đối không vượt quá \(0.22125\) trong hộp sai số này.

Nếu chỉ bỏ phần dư và báo \(0.22\) là một bảo đảm tuyệt đối cho hàm phi tuyến, ta đã dùng mô hình tuyến tính mạnh hơn điều được chứng minh.

Các đạo hàm theo tọa độ có đơn vị đầu ra chia đơn vị tọa độ tương ứng. Khi so sánh độ nhạy, cần xét cùng mức thay đổi đầu vào và thang đo, thay vì chỉ so các con số trong gradient.

## 15. Phạm vi cục bộ và kiểm tra bằng dữ liệu số

Tuyến tính hóa được xây dựng quanh một điểm \(a\). Khi điểm làm việc thay đổi, giá trị gốc và Jacobian thường cũng thay đổi. Một mô hình chính xác gần \(a\) có thể không còn tốt khi đi xa.

Nếu chỉ có khả vi, định nghĩa bảo đảm có một vùng đủ nhỏ cho mỗi yêu cầu sai số tương đối của phần dư, nhưng chưa tự cho bán kính vùng đó bằng số. Một chặn định lượng cần thông tin bổ sung như chặn đạo hàm cấp hai hoặc một môđun liên tục của đạo hàm.

Có thể thử trên máy đại lượng

\[
E(h)=\frac{\|F(a+h)-F(a)-J_F(a)h\|_2}{\|h\|_2}
\]

với các bước giảm dần và nhiều hướng. Với mô hình đúng và số học đủ chính xác, các kết quả có thể hỗ trợ phát hiện sai công thức hoặc sai cài đặt.

Tuy nhiên, thử hữu hạn hướng không chứng minh giới hạn theo mọi độ dịch chuyển. Ví dụ ở mục 8 cho thấy kiểm tra theo các đường thẳng có thể bỏ sót một đường cong gây thất bại. Khi bước quá nhỏ, phép trừ các giá trị gần nhau cũng có thể làm sai số làm tròn chi phối tỷ số đo được.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có các đạo hàm riêng là đã khả vi | Còn cần phần dư nhỏ hơn bậc chuẩn đầu vào |
| Liên tục và có đạo hàm riêng là đủ | Vẫn có phản ví dụ; điều kiện đủ thường dùng là liên tục của các đạo hàm riêng trong bối cảnh phù hợp |
| Chỉ cần phần dư tiến về không | Phải chia phần dư cho độ dịch chuyển rồi xét giới hạn bằng không |
| Kiểm tra các trục hoặc mọi đường thẳng riêng lẻ là đủ | Khả vi toàn phần yêu cầu kiểm soát chung cho mọi cách tiến đến điểm |
| Gradient dạng cột chính là ma trận đạo hàm vô hướng | Theo quy ước cột, ma trận đạo hàm là hàng \(\nabla f^T\) |
| Hàm affine xấp xỉ là một ánh xạ tuyến tính theo tọa độ gốc | Phần tuyến tính tác động lên độ dịch chuyển; còn có giá trị gốc |
| Đạo hàm riêng không liên tục thì chắc chắn không khả vi | Liên tục đạo hàm riêng là điều kiện đủ, không phải cần |
| Khả vi tự cho sai số bậc hai | Chỉ bảo đảm phần dư \(o(\|h\|)\) |
| Quy tắc chuỗi cho phép nhân Jacobian theo thứ tự bất kỳ | Thứ tự phải khớp đường phụ thuộc và kích thước ma trận |
| Mô hình tuyến tính dùng tốt ở mọi khoảng cách | Đây là mô hình cục bộ; phạm vi cần được kiểm soát |

## 17. Bài tập tự kiểm tra

### Bài 1: Xác định mô hình affine

Cho \(f(x,y)=xy+y^2\). Tìm xấp xỉ affine tại \((2,1)\).

**Lời giải:** \(f(2,1)=3\), \(f_x=y\), \(f_y=x+2y\), nên gradient tại điểm bằng \((1,4)^T\). Do đó,

\[
\ell(x,y)=3+(x-2)+4(y-1).
\]

### Bài 2: Kiểm tra phần dư

Với hàm ở Bài 1, viết phần dư khi dịch \((h,k)\).

**Lời giải:**

\[
f(2+h,1+k)=3+h+4k+hk+k^2.
\]

Phần dư là \(hk+k^2\), có trị tuyệt đối không quá \(\tfrac32(h^2+k^2)\). Tỷ số với \(\sqrt{h^2+k^2}\) tiến về không, nên hàm khả vi tại điểm.

### Bài 3: Tỷ số nào phải tiến về không?

Giả sử \(r(h)=\|h\|_2^{4/3}\). Phần dư này có phù hợp với khả vi không? Có tự là \(O(\|h\|_2^2)\) không?

**Lời giải:** Phù hợp vì \(\|r(h)\|/\|h\|_2=\|h\|_2^{1/3}\to0\). Nó không là \(O(\|h\|_2^2)\), vì tỷ số với \(\|h\|_2^2\) tăng vô hạn.

### Bài 4: Kích thước Jacobian

Cho \(G:\mathbb R^4\to\mathbb R^3\), \(F:\mathbb R^3\to\mathbb R^2\), đều khả vi tại các điểm thích hợp. Nêu kích thước và thứ tự tích để đạo hàm \(F\circ G\).

**Lời giải:** \(J_G\) có kích thước \(3\times4\), \(J_F\) có kích thước \(2\times3\). Tích đúng là \(J_F(G(a))J_G(a)\), kích thước \(2\times4\).

### Bài 5: Chặn sai số bậc hai

Giả sử chặn Hessian hợp lệ là \(M=6\) và \(\|h\|_2\le0.01\). Chặn sai số tuyến tính hóa bằng bao nhiêu?

**Lời giải:**

\[
|r(h)|\le\frac62(0.01)^2=0.0003.
\]

Chặn dựa vào giả thiết đạo hàm cấp hai và chặn Hessian trên đoạn dịch chuyển.

### Bài 6: Đạo hàm toàn phần bằng không

Nếu \(Df(a)=0\), có thể kết luận \(f\) hằng trong một lân cận của \(a\) không?

**Lời giải:** Không. Ví dụ \(f(x,y)=x^2+y^2\) có đạo hàm bằng không tại gốc nhưng thay đổi quanh gốc. Kết luận đúng là độ thay đổi gần điểm đó nhỏ hơn bậc \(\|h\|_2\).

### Bài 7: Một điều kiện đủ không được thỏa

Các đạo hàm riêng tồn tại gần \(a\) nhưng một đạo hàm riêng không liên tục tại \(a\). Có thể kết luận không khả vi ngay không?

**Lời giải:** Không. Điều kiện đủ \(C^1\) chưa dùng được, nhưng hàm vẫn có thể khả vi. Cần kiểm tra trực tiếp phần dư hoặc dùng một tiêu chuẩn thích hợp khác; ví dụ ở mục 10 cho một trường hợp như vậy.

## 18. Những điểm cần ghi nhớ

Khả vi toàn phần nghĩa là có một ánh xạ tuyến tính duy nhất mô tả phần bậc nhất của mọi độ dịch chuyển nhỏ, với phần dư \(o(\|h\|)\). Jacobian là ma trận của ánh xạ đó; với hàm vô hướng, nó là hàng chuyển vị của gradient theo quy ước gradient cột.

Khả vi kéo theo liên tục và các đạo hàm riêng, nhưng các chiều ngược không đúng chỉ với sự tồn tại riêng lẻ. Tính liên tục thích hợp của các đạo hàm riêng là một điều kiện đủ thuận tiện; khi điều kiện này không có, định nghĩa phần dư vẫn là công cụ quyết định.

Tuyến tính hóa là mô hình cục bộ. Muốn chuyển nó thành một bảo đảm sai số hữu hạn, cần kiểm soát phần dư trên vùng đang dùng, cùng với thang đo đầu vào và các giả thiết bổ sung cho chặn định lượng.