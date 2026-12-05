# Biểu diễn phép biến đổi bằng vectơ và ma trận

Trong đồ họa máy tính, một điểm ảnh có thể được dịch chuyển, xoay hoặc phóng to. Trong robot học, vị trí và hướng của một bộ phận được mô tả trong nhiều hệ tọa độ. Trong học máy, dữ liệu được biến đổi bằng các phép chiếu, phép quay hoặc phép đổi cơ sở. Những thao tác tưởng như khác nhau này có thể được mô tả thống nhất bằng **vectơ** và **ma trận**.

Vectơ biểu diễn một đại lượng có nhiều thành phần, chẳng hạn vị trí, vận tốc hoặc đặc trưng dữ liệu. Ma trận biểu diễn cách một phép biến đổi tác động lên các thành phần đó. Khi phép biến đổi tuyến tính, ảnh của một vectơ được tính bằng phép nhân ma trận với vectơ. Khi cần thêm tịnh tiến, ta dùng phép biến đổi affine hoặc tọa độ thuần nhất.

Bài học xây dựng cách biểu diễn vectơ, cơ sở và ánh xạ tuyến tính; cách tạo ma trận từ ảnh của các vectơ cơ sở; các phép biến đổi hình học trong hai và ba chiều; cách kết hợp, đảo ngược và đổi hệ tọa độ; rồi áp dụng vào đồ họa, robot, dữ liệu và mô hình tính toán.

## 1. Vectơ biểu diễn đại lượng nhiều thành phần

Một vectơ trong không gian \(n\) chiều là một bộ có thứ tự gồm \(n\) thành phần:

\[
v=
\begin{bmatrix}
v_1\\
v_2\\
\vdots\\
v_n
\end{bmatrix}
\in\mathbb{R}^n
\]

Ví dụ, vectơ:

\[
v=
\begin{bmatrix}
3\\
-2
\end{bmatrix}
\]

có thể biểu diễn độ dời 3 đơn vị theo trục ngang và -2 đơn vị theo trục đứng.

Trong không gian ba chiều:

\[
p=
\begin{bmatrix}
2\\
1\\
4
\end{bmatrix}
\]

có thể mô tả vị trí, còn:

\[
u=
\begin{bmatrix}
0\\
5\\
-1
\end{bmatrix}
\]

có thể mô tả vận tốc hoặc một hướng.

Vectơ có thể đại diện cho nhiều loại dữ liệu, miễn là các thành phần có ý nghĩa và phép toán trên chúng phù hợp với mô hình:

- Vị trí hoặc độ dời trong không gian.
- Vận tốc, gia tốc và lực.
- Màu sắc trong không gian RGB.
- Đặc trưng của một mẫu dữ liệu.
- Trạng thái của hệ thống gồm nhiều biến.

### Vectơ cột và quy ước

Trong bài học này, vectơ được viết dưới dạng cột. Vì vậy phép biến đổi tuyến tính được biểu diễn theo quy ước:

\[
\boxed{v'=Av}
\]

trong đó \(A\) là ma trận biến đổi và \(v'\) là vectơ sau biến đổi.

Nếu dùng quy ước vectơ hàng, công thức và thứ tự nhân sẽ khác. Điều quan trọng là chọn một quy ước nhất quán trong toàn bộ phép tính.

## 2. Phép toán cơ bản trên vectơ

Cho hai vectơ cùng chiều:

\[
u=
\begin{bmatrix}u_1\\u_2\end{bmatrix},
\qquad
v=
\begin{bmatrix}v_1\\v_2\end{bmatrix}
\]

### Cộng vectơ

\[
u+v=
\begin{bmatrix}
u_1+v_1\\
u_2+v_2
\end{bmatrix}
\]

Ví dụ:

\[
\begin{bmatrix}2\\1\end{bmatrix}
+
\begin{bmatrix}3\\-4\end{bmatrix}
=
\begin{bmatrix}5\\-3\end{bmatrix}
\]

Cộng vectơ có thể mô tả việc ghép hai độ dời liên tiếp.

### Nhân vectơ với vô hướng

Với số thực \(\alpha\):

\[
\alpha v=
\begin{bmatrix}
\alpha v_1\\
\alpha v_2
\end{bmatrix}
\]

Nếu \(\alpha>1\), độ lớn vectơ tăng; nếu \(0<\alpha<1\), vectơ co lại; nếu \(\alpha<0\), hướng bị đảo và độ lớn thay đổi theo \(|\alpha|\).

### Độ dài và chuẩn Euclid

Độ dài Euclid của vectơ:

\[
v=
\begin{bmatrix}v_1\\v_2\end{bmatrix}
\]

là:

\[
\boxed{\|v\|_2=\sqrt{v_1^2+v_2^2}}
\]

Trong không gian \(n\) chiều:

\[
\|v\|_2=\sqrt{\sum_{i=1}^{n}v_i^2}
\]

Chuẩn cho biết độ lớn của vectơ. Nếu \(\|v\|_2=1\), vectơ được gọi là vectơ đơn vị.

### Tích vô hướng

Với hai vectơ thực cùng chiều:

\[
u^Tv=\sum_{i=1}^{n}u_iv_i
\]

Trong hai chiều:

\[
u^Tv=u_1v_1+u_2v_2
\]

Tích vô hướng liên hệ với góc giữa hai vectơ:

\[
u^Tv=\|u\|_2\|v\|_2\cos\theta
\]

nếu cả hai vectơ khác không. Vì vậy, \(u^Tv=0\) nghĩa là hai vectơ vuông góc.

## 3. Cơ sở và tọa độ của vectơ

Một **cơ sở** của không gian \(\mathbb{R}^n\) là một tập gồm \(n\) vectơ độc lập tuyến tính và sinh ra toàn bộ không gian.

Cơ sở chuẩn trong \(\mathbb{R}^2\) là:

\[
e_1=
\begin{bmatrix}1\\0\end{bmatrix},
\qquad
e_2=
\begin{bmatrix}0\\1\end{bmatrix}
\]

Mọi vectơ \(v\in\mathbb{R}^2\) đều viết được duy nhất:

\[
v=v_1e_1+v_2e_2
\]

Các hệ số \(v_1,v_2\) là tọa độ của vectơ theo cơ sở chuẩn.

Một cơ sở khác có thể là:

\[
b_1=
\begin{bmatrix}1\\1\end{bmatrix},
\qquad
b_2=
\begin{bmatrix}1\\-1\end{bmatrix}
\]

Hai vectơ này độc lập tuyến tính vì ma trận tạo bởi chúng có định thức khác 0. Vectơ có thể được mô tả bằng tọa độ theo cơ sở này, và các tọa độ sẽ khác với tọa độ theo cơ sở chuẩn.

### Ma trận cơ sở

Đặt các vectơ cơ sở làm cột:

\[
P=
\begin{bmatrix}
|&|\\
b_1&b_2\\
|&|
\end{bmatrix}
\]

Nếu \(c\) là vectơ tọa độ theo cơ sở \(b_1,b_2\), thì vectơ trong tọa độ chuẩn là:

\[
\boxed{v=Pc}
\]

Nếu \(P\) khả nghịch, ta có thể đổi ngược:

\[
\boxed{c=P^{-1}v}
\]

Đổi cơ sở giúp biểu diễn cùng một đại lượng trong hệ tọa độ thuận tiện hơn cho bài toán.

## 4. Ma trận biểu diễn phép biến đổi tuyến tính

Một ánh xạ \(T:\mathbb{R}^n\to\mathbb{R}^m\) được gọi là **tuyến tính** nếu với mọi vectơ \(u,v\) và mọi vô hướng \(\alpha,\beta\):

\[
\boxed{T(\alpha u+\beta v)
=\alpha T(u)+\beta T(v)}
\]

Tính chất này bao gồm hai quy tắc:

\[
T(u+v)=T(u)+T(v)
\]

và:

\[
T(\alpha v)=\alpha T(v)
\]

Mọi ánh xạ tuyến tính giữa các không gian hữu hạn chiều đều có thể biểu diễn bằng một ma trận.

Nếu \(T:\mathbb{R}^n\to\mathbb{R}^m\), tồn tại ma trận:

\[
A\in\mathbb{R}^{m\times n}
\]

sao cho:

\[
\boxed{T(v)=Av}
\]

Kích thước ma trận có \(m\) hàng và \(n\) cột: số hàng là số thành phần đầu ra, số cột là số thành phần đầu vào.

### Cách xây dựng ma trận từ ảnh của cơ sở chuẩn

Với cơ sở chuẩn \(e_1,\ldots,e_n\), ma trận của \(T\) được tạo bằng cách đặt ảnh của từng vectơ cơ sở làm một cột:

\[
\boxed{
A=
\begin{bmatrix}
|&|&&|\\
T(e_1)&T(e_2)&\cdots&T(e_n)\\
|&|&&|
\end{bmatrix}
}
\]

Lý do: mọi vectơ có dạng:

\[
v=\sum_{i=1}^{n}v_ie_i
\]

Do tính tuyến tính:

\[
T(v)=\sum_{i=1}^{n}v_iT(e_i)
\]

Đó chính là phép nhân ma trận \(Av\).

### Ví dụ xây dựng ma trận

Giả sử phép biến đổi \(T:\mathbb{R}^2\to\mathbb{R}^2\) được xác định bởi:

\[
T(x,y)=(2x+y,\ x-3y)
\]

Ta có:

\[
T(e_1)=T(1,0)=
\begin{bmatrix}2\\1\end{bmatrix}
\]

và:

\[
T(e_2)=T(0,1)=
\begin{bmatrix}1\\-3\end{bmatrix}
\]

Vì vậy:

\[
A=
\begin{bmatrix}
2&1\\
1&-3
\end{bmatrix}
\]

Với:

\[
v=\begin{bmatrix}4\\2\end{bmatrix}
\]

ta tính:

\[
Av=
\begin{bmatrix}
2&1\\
1&-3
\end{bmatrix}
\begin{bmatrix}4\\2\end{bmatrix}
=
\begin{bmatrix}10\\-2\end{bmatrix}
\]

Kiểm tra theo công thức ban đầu:

\[
T(4,2)=(2\cdot4+2,\ 4-3\cdot2)=(10,-2)
\]

Hai cách cho cùng kết quả.

## 5. Phép biến đổi tuyến tính và phép biến đổi affine

Một phép biến đổi tuyến tính luôn đưa vectơ không về vectơ không:

\[
T(0)=0
\]

Do đó phép tuyến tính không thể dịch chuyển toàn bộ không gian đi một lượng cố định khác không.

Một phép biến đổi có thêm tịnh tiến thường có dạng:

\[
\boxed{T(x)=Ax+b}
\]

trong đó \(b\) là vectơ tịnh tiến. Phép biến đổi này được gọi là **affine**.

Ví dụ:

\[
T\left(
\begin{bmatrix}x\\y\end{bmatrix}
\right)
=
\begin{bmatrix}
2&0\\
0&3
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}
+
\begin{bmatrix}5\\-1\end{bmatrix}
\]

Nó phóng đại theo trục ngang hệ số 2, theo trục đứng hệ số 3, rồi tịnh tiến 5 đơn vị sang phải và 1 đơn vị xuống dưới.

Phép affine bảo toàn đường thẳng, tính thẳng hàng và tỷ lệ chia trên cùng một đường thẳng, nhưng không nhất thiết bảo toàn độ dài hoặc góc.

## 6. Các phép biến đổi cơ bản trong mặt phẳng

Trong mặt phẳng, một điểm hoặc vectơ có tọa độ:

\[
v=
\begin{bmatrix}x\\y\end{bmatrix}
\]

Ma trận \(2\times2\) có thể biến đổi điểm đó theo nhiều cách.

### Co giãn

Co giãn theo hai trục với hệ số \(s_x,s_y\):

\[
\boxed{
S=
\begin{bmatrix}
s_x&0\\
0&s_y
\end{bmatrix}
}
\]

Khi đó:

\[
Sv=
\begin{bmatrix}
s_xx\\
s_yy
\end{bmatrix}
\]

Nếu \(s_x=s_y=s\), đây là co giãn đồng nhất. Nếu hai hệ số khác nhau, hình bị kéo dài không đều.

Ví dụ:

\[
S=
\begin{bmatrix}
2&0\\
0&3
\end{bmatrix},
\quad
v=\begin{bmatrix}1\\2\end{bmatrix}
\]

thì:

\[
Sv=\begin{bmatrix}2\\6\end{bmatrix}
\]

### Quay quanh gốc tọa độ

Phép quay ngược chiều kim đồng hồ góc \(\theta\) được biểu diễn:

\[
\boxed{
R(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}
}
\]

Ví dụ quay 90 độ:

\[
R\left(\frac{\pi}{2}\right)=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}
\]

Với \(v=(2,1)^T\):

\[
R\left(\frac{\pi}{2}\right)v
=
\begin{bmatrix}-1\\2\end{bmatrix}
\]

Vectơ được quay 90 độ ngược chiều kim đồng hồ mà không đổi độ dài.

### Phản xạ

Phản xạ qua trục hoành:

\[
F_x=
\begin{bmatrix}
1&0\\
0&-1
\end{bmatrix}
\]

Phản xạ qua trục tung:

\[
F_y=
\begin{bmatrix}
-1&0\\
0&1
\end{bmatrix}
\]

Phản xạ qua đường \(y=x\):

\[
F_{y=x}=
\begin{bmatrix}
0&1\\
1&0
\end{bmatrix}
\]

Mỗi ma trận phản xạ giữ lại một thành phần theo hướng song song với trục phản xạ và đổi dấu thành phần vuông góc.

### Biến dạng xiên

Phép shear theo phương ngang có hệ số \(k\):

\[
\boxed{
H_x=
\begin{bmatrix}
1&k\\
0&1
\end{bmatrix}
}
\]

Nó biến:

\[
(x,y)\mapsto(x+ky,y)
\]

Các đường ngang vẫn nằm ngang, còn các điểm có \(y\) khác nhau bị dịch ngang một lượng khác nhau.

Phép shear theo phương đứng:

\[
H_y=
\begin{bmatrix}
1&0\\
k&1
\end{bmatrix}
\]

biến:

\[
(x,y)\mapsto(x,y+kx)
\]

## 7. Phép chiếu bằng ma trận

Phép chiếu đưa một vectơ về một không gian con, chẳng hạn một đường thẳng hoặc mặt phẳng.

Cho vectơ đơn vị \(u\). Ma trận chiếu trực giao lên đường thẳng sinh bởi \(u\) là:

\[
\boxed{P=uu^T}
\]

Với vectơ bất kỳ \(x\), hình chiếu là:

\[
Px=uu^Tx
\]

Nếu \(u\) không phải vectơ đơn vị nhưng khác không, công thức là:

\[
\boxed{P=\frac{uu^T}{u^Tu}}
\]

Ma trận chiếu trực giao có hai tính chất quan trọng:

\[
P^T=P,\qquad P^2=P
\]

Tính chất \(P^2=P\) nói rằng chiếu hai lần liên tiếp lên cùng một không gian không thay đổi kết quả sau lần đầu.

### Ví dụ chiếu lên trục hoành

Chọn:

\[
u=\begin{bmatrix}1\\0\end{bmatrix}
\]

Khi đó:

\[
P=uu^T=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix}
\]

Với \(v=(3,4)^T\):

\[
Pv=
\begin{bmatrix}3\\0\end{bmatrix}
\]

Thành phần theo trục tung bị loại bỏ, còn thành phần theo trục hoành được giữ nguyên.

## 8. Tích ma trận và thứ tự phép biến đổi

Nếu \(A\) và \(B\) là hai ma trận biến đổi, ta có thể áp dụng liên tiếp:

\[
v'=Av
\]

rồi:

\[
v''=Bv'=BAv
\]

Do đó phép biến đổi tổng hợp được biểu diễn bởi:

\[
\boxed{v''=(BA)v}
\]

Ma trận ở gần vectơ được áp dụng trước. Vì vậy, nếu muốn áp dụng \(A\) trước rồi \(B\), thứ tự tích là \(BA\).

### Phép biến đổi không giao hoán

Thông thường:

\[
AB\ne BA
\]

Ví dụ, lấy:

\[
S=
\begin{bmatrix}
2&0\\
0&1
\end{bmatrix},
\qquad
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}
\]

Với \(v=(1,1)^T\):

- Quay trước rồi co giãn: \(SRv=(-2,1)^T\).
- Co giãn trước rồi quay: \(RSv=(-1,2)^T\).

Hai kết quả khác nhau. Vì vậy, thứ tự thao tác trong đồ họa và mô phỏng phải được xác định rõ.

### Kết hợp nhiều phép biến đổi

Nếu áp dụng lần lượt \(A_1,A_2,\ldots,A_k\), kết quả là:

\[
\boxed{
v'=A_kA_{k-1}\cdots A_2A_1v
}
\]

Ta có thể nhân các ma trận trước để tạo một ma trận tổng hợp, sau đó áp dụng ma trận này cho nhiều vectơ hoặc nhiều điểm.

## 9. Ma trận đơn vị và phép biến đổi ngược

Ma trận đơn vị cấp \(n\):

\[
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}
\]

thỏa:

\[
I_nv=v
\]

Nó biểu diễn phép biến đổi không làm thay đổi vectơ.

Nếu ma trận vuông \(A\) khả nghịch, tồn tại \(A^{-1}\) sao cho:

\[
A^{-1}A=AA^{-1}=I
\]

Khi \(v'=Av\), ta khôi phục được vectơ ban đầu:

\[
\boxed{v=A^{-1}v'}
\]

Phép biến đổi khả nghịch không làm mất thông tin về vectơ đầu vào.

### Ví dụ

Với:

\[
S=
\begin{bmatrix}
2&0\\
0&3
\end{bmatrix}
\]

ta có:

\[
S^{-1}=
\begin{bmatrix}
1/2&0\\
0&1/3
\end{bmatrix}
\]

Nếu \(v=(1,2)^T\), sau co giãn:

\[
v'=(2,6)^T
\]

Áp dụng \(S^{-1}\):

\[
S^{-1}v'=(1,2)^T
\]

ta thu lại vectơ ban đầu.

## 10. Định thức và ý nghĩa hình học

Với ma trận vuông \(A\), định thức \(\det(A)\) mô tả hệ số thay đổi diện tích hoặc thể tích có hướng do phép biến đổi tuyến tính.

Trong hai chiều:

- \(|\det(A)|\) là hệ số thay đổi diện tích.
- \(\det(A)>0\): phép biến đổi giữ định hướng.
- \(\det(A)<0\): phép biến đổi đảo định hướng.
- \(\det(A)=0\): diện tích bị ép về 0 theo ít nhất một hướng và ma trận không khả nghịch.

Ví dụ:

\[
S=
\begin{bmatrix}
2&0\\
0&3
\end{bmatrix}
\]

có:

\[
\det(S)=6
\]

Một hình có diện tích 4 sau phép co giãn này có diện tích mới bằng 24.

Ma trận quay:

\[
R(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}
\]

có:

\[
\det(R(\theta))=1
\]

nên phép quay bảo toàn diện tích và định hướng.

Ma trận phản xạ có định thức \(-1\), nên giữ diện tích nhưng đảo định hướng.

## 11. Ma trận trực giao và phép biến đổi bảo toàn độ dài

Ma trận vuông \(Q\) được gọi là **trực giao** nếu:

\[
\boxed{Q^TQ=QQ^T=I}
\]

Khi đó:

\[
Q^{-1}=Q^T
\]

Với mọi vectơ \(x\):

\[
\|Qx\|_2^2
=(Qx)^T(Qx)
=x^TQ^TQx
=x^Tx
\]

Do đó:

\[
\boxed{\|Qx\|_2=\|x\|_2}
\]

Ma trận trực giao bảo toàn độ dài và tích vô hướng, nên cũng bảo toàn góc.

Các phép quay và phản xạ trong không gian Euclid được biểu diễn bằng ma trận trực giao. Trong đồ họa, các phép này thay đổi hướng nhưng không làm co giãn hình.

## 12. Phép biến đổi affine bằng tọa độ thuần nhất

Ma trận tuyến tính không thể biểu diễn phép tịnh tiến độc lập với vị trí vì \(A0=0\). Để kết hợp co giãn, quay và tịnh tiến trong cùng một phép nhân ma trận, ta dùng **tọa độ thuần nhất**.

Một điểm hai chiều:

\[
p=
\begin{bmatrix}x\\y\end{bmatrix}
\]

được mở rộng thành:

\[
\widetilde{p}=
\begin{bmatrix}x\\y\\1\end{bmatrix}
\]

Trong tọa độ thuần nhất, điểm và vectơ hướng được phân biệt bằng thành phần cuối:

- Điểm có dạng \((x,y,1)^T\), nên phép tịnh tiến có thể làm thay đổi vị trí của nó.
- Vectơ hướng hoặc độ dời có dạng \((d_x,d_y,0)^T\), nên thành phần tịnh tiến không tác động lên nó.

Phân biệt này hữu ích khi biến đổi đồng thời vị trí các đỉnh và hướng của cạnh, pháp tuyến hoặc vận tốc trong đồ họa và mô phỏng.

Phép affine:

\[
p'=Ap+b
\]

được biểu diễn bằng ma trận \(3\times3\):

\[
\boxed{
\widetilde{p}'=
\begin{bmatrix}
A&b\\
0&1
\end{bmatrix}
\widetilde{p}
}
\]

Nếu viết tường minh:

\[
\begin{bmatrix}
a_{11}&a_{12}&b_1\\
a_{21}&a_{22}&b_2\\
0&0&1
\end{bmatrix}
\begin{bmatrix}x\\y\\1\end{bmatrix}
=
\begin{bmatrix}
a_{11}x+a_{12}y+b_1\\
a_{21}x+a_{22}y+b_2\\
1
\end{bmatrix}
\]

Tọa độ thuần nhất cho phép kết hợp các phép biến đổi affine bằng phép nhân ma trận thông thường.

### Ma trận tịnh tiến

Tịnh tiến một lượng \((t_x,t_y)\):

\[
\boxed{
T=
\begin{bmatrix}
1&0&t_x\\
0&1&t_y\\
0&0&1
\end{bmatrix}
}
\]

Khi nhân với \((x,y,1)^T\), ta nhận:

\[
(x+t_x,\ y+t_y,\ 1)^T
\]

### Ma trận quay thuần nhất

Quay quanh gốc tọa độ:

\[
R_h(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta&0\\
\sin\theta&\cos\theta&0\\
0&0&1
\end{bmatrix}
\]

### Ma trận co giãn thuần nhất

\[
S_h=
\begin{bmatrix}
s_x&0&0\\
0&s_y&0\\
0&0&1
\end{bmatrix}
\]

Các ma trận này có thể nhân với nhau để tạo một phép biến đổi affine tổng hợp.

## 13. Quay quanh một tâm bất kỳ

Ma trận quay chuẩn quay quanh gốc tọa độ. Nếu cần quay một điểm quanh tâm \(c=(c_x,c_y)\), ta thực hiện ba bước:

1. Tịnh tiến tâm \(c\) về gốc.
2. Quay quanh gốc.
3. Tịnh tiến ngược lại vị trí ban đầu.

Trong tọa độ thuần nhất:

\[
\boxed{
M=T(c_x,c_y)\,R_h(\theta)\,T(-c_x,-c_y)
}
\]

Do ma trận gần vectơ nhất được áp dụng trước, điểm được tịnh tiến về gốc trước, rồi mới quay và tịnh tiến trở lại.

### Ví dụ

Quay điểm \(p=(3,2)\) quanh tâm \(c=(1,1)\) góc 90 độ ngược chiều kim đồng hồ:

- Tịnh tiến về gốc tương đối với tâm: \((3,2)-(1,1)=(2,1)\).
- Quay 90 độ: \((2,1)\mapsto(-1,2)\).
- Tịnh tiến trở lại: \((-1,2)+(1,1)=(0,3)\).

Vậy điểm sau biến đổi là:

\[
\boxed{p'=(0,3)}
\]

## 14. Phép biến đổi trong không gian ba chiều

Một vectơ ba chiều có dạng:

\[
v=
\begin{bmatrix}x\\y\\z\end{bmatrix}
\]

Ma trận biến đổi tuyến tính là ma trận \(3\times3\).

### Co giãn ba chiều

\[
S=
\begin{bmatrix}
s_x&0&0\\
0&s_y&0\\
0&0&s_z
\end{bmatrix}
\]

### Quay quanh trục \(z\)

\[
R_z(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta&0\\
\sin\theta&\cos\theta&0\\
0&0&1
\end{bmatrix}
\]

### Quay quanh trục \(x\)

\[
R_x(\theta)=
\begin{bmatrix}
1&0&0\\
0&\cos\theta&-\sin\theta\\
0&\sin\theta&\cos\theta
\end{bmatrix}
\]

### Quay quanh trục \(y\)

\[
R_y(\theta)=
\begin{bmatrix}
\cos\theta&0&\sin\theta\\
0&1&0\\
-\sin\theta&0&\cos\theta
\end{bmatrix}
\]

Các ma trận quay này trực giao và có định thức bằng 1. Khi kết hợp nhiều phép quay, thứ tự vẫn quan trọng vì phép nhân ma trận không giao hoán.

### Tọa độ thuần nhất ba chiều

Một điểm ba chiều được mở rộng:

\[
\widetilde{p}=
\begin{bmatrix}x\\y\\z\\1\end{bmatrix}
\]

Phép affine ba chiều dùng ma trận \(4\times4\):

\[
\boxed{
\begin{bmatrix}
A&b\\
0&1
\end{bmatrix}
}
\]

trong đó \(A\) là ma trận \(3\times3\), \(b\) là vectơ tịnh tiến ba thành phần.

## 15. Đổi hệ tọa độ và thay đổi cơ sở

Cần phân biệt hai thao tác:

- **Biến đổi hình học chủ động:** thay đổi vectơ hoặc điểm thực sự, chẳng hạn quay một vật.
- **Đổi tọa độ thụ động:** giữ nguyên vectơ hình học nhưng mô tả nó bằng một cơ sở khác.

Giả sử ma trận \(P\) có các cột là các vectơ của cơ sở mới viết theo cơ sở cũ. Nếu \(v_{\mathrm{new}}\) là tọa độ theo cơ sở mới và \(v_{\mathrm{old}}\) là tọa độ theo cơ sở cũ:

\[
v_{\mathrm{old}}=Pv_{\mathrm{new}}
\]

Suy ra:

\[
v_{\mathrm{new}}=P^{-1}v_{\mathrm{old}}
\]

Nếu phép biến đổi có ma trận \(A_{\mathrm{old}}\) trong cơ sở cũ, ma trận của cùng phép biến đổi trong cơ sở mới là:

\[
\boxed{
A_{\mathrm{new}}=P^{-1}A_{\mathrm{old}}P
}
\]

Đây là phép biến đổi đồng dạng (similarity transformation).

Công thức này thường xuất hiện khi chọn cơ sở riêng để đơn giản hóa một phép biến đổi, hoặc khi mô tả vị trí trong hệ tọa độ của robot, camera và thế giới.

## 16. Ví dụ tổng hợp: quay rồi tịnh tiến

Cho điểm:

\[
p=
\begin{bmatrix}2\\1\\1\end{bmatrix}
\]

trong tọa độ thuần nhất. Ta muốn quay 90 độ ngược chiều kim đồng hồ quanh gốc, sau đó tịnh tiến theo vectơ \((3,-2)\).

Ma trận quay:

\[
R_h=
\begin{bmatrix}
0&-1&0\\
1&0&0\\
0&0&1
\end{bmatrix}
\]

Ma trận tịnh tiến:

\[
T=
\begin{bmatrix}
1&0&3\\
0&1&-2\\
0&0&1
\end{bmatrix}
\]

Vì quay trước rồi tịnh tiến, ma trận tổng hợp là:

\[
M=TR_h
\]

Ta tính:

\[
M=
\begin{bmatrix}
0&-1&3\\
1&0&-2\\
0&0&1
\end{bmatrix}
\]

Áp dụng:

\[
p'=Mp
=
\begin{bmatrix}
0&-1&3\\
1&0&-2\\
0&0&1
\end{bmatrix}
\begin{bmatrix}2\\1\\1\end{bmatrix}
=
\begin{bmatrix}2\\0\\1\end{bmatrix}
\]

Kiểm tra theo từng bước:

- Quay \((2,1)\) thành \((-1,2)\).
- Tịnh tiến thêm \((3,-2)\) thành \((2,0)\).

Hai cách cho cùng kết quả.

## 17. Ứng dụng trong đồ họa máy tính

Một đối tượng đồ họa thường được mô tả bằng tập các đỉnh. Mỗi đỉnh là một vectơ tọa độ. Ma trận biến đổi được áp dụng cho tất cả các đỉnh để dịch chuyển, xoay, co giãn hoặc biến dạng đối tượng.

Nếu một mô hình có \(N\) đỉnh:

\[
V=
\begin{bmatrix}
|&|&&|\\
v_1&v_2&\cdots&v_N\\
|&|&&|
\end{bmatrix}
\]

và phép biến đổi tuyến tính là \(A\), ta tính:

\[
V'=AV
\]

Mỗi cột được biến đổi độc lập, và một phép nhân ma trận có thể xử lý toàn bộ các đỉnh.

Trong đồ họa 3D, các ma trận mô hình, camera và phép chiếu thường được kết hợp để đưa tọa độ vật thể sang tọa độ camera rồi sang không gian hiển thị. Cần thống nhất quy ước vectơ cột/hàng và thứ tự nhân ma trận trong toàn bộ pipeline.

## 18. Ứng dụng trong robot học và hệ tọa độ

Một robot có nhiều khớp và bộ phận. Vị trí của đầu công cụ có thể được mô tả theo hệ tọa độ của khớp, cánh tay, thân robot hoặc môi trường.

Ma trận biến đổi thuần nhất kết hợp quay và tịnh tiến:

\[
T=
\begin{bmatrix}
R&t\\
0&1
\end{bmatrix}
\]

Trong đó:

- \(R\) mô tả hướng của hệ tọa độ.
- \(t\) mô tả vị trí gốc hệ tọa độ.
- Hàng cuối giúp phép quay và tịnh tiến được kết hợp trong một phép nhân.

Nếu hệ tọa độ A được biến đổi sang B bằng \(T_{BA}\), còn B sang C bằng \(T_{CB}\), thì:

\[
\boxed{T_{CA}=T_{CB}T_{BA}}
\]

Công thức này giúp nối chuỗi các hệ tọa độ của robot.

Ma trận nghịch đảo cho phép đi theo chiều ngược:

\[
T_{AB}=T_{BA}^{-1}
\]

Với \(R\) trực giao, phép nghịch đảo có dạng:

\[
T^{-1}=
\begin{bmatrix}
R^T&-R^Tt\\
0&1
\end{bmatrix}
\]

## 19. Ứng dụng trong xử lý dữ liệu và học máy

Một tập dữ liệu có \(N\) mẫu và \(d\) đặc trưng có thể được biểu diễn bằng ma trận:

\[
X\in\mathbb{R}^{N\times d}
\]

Mỗi hàng là một mẫu, mỗi cột là một đặc trưng.

Một phép biến đổi tuyến tính trên không gian đặc trưng có thể được thực hiện:

\[
Z=XW
\]

với:

\[
W\in\mathbb{R}^{d\times k}
\]

Kết quả:

\[
Z\in\mathbb{R}^{N\times k}
\]

mỗi mẫu được chuyển từ \(d\) đặc trưng sang \(k\) đặc trưng mới.

Các ví dụ gồm:

- Chiếu dữ liệu xuống không gian ít chiều hơn.
- Đổi cơ sở để biểu diễn dữ liệu theo các hướng chính.
- Kết hợp hoặc biến đổi các đặc trưng.
- Chuẩn hóa và xoay hệ tọa độ của dữ liệu.

Phép biến đổi tuyến tính không tự động bảo đảm dữ liệu có ý nghĩa hơn; ma trận \(W\) cần được xác định theo mục tiêu, tiêu chí tối ưu hoặc cấu trúc của dữ liệu.

## 20. Các lỗi thường gặp khi biểu diễn phép biến đổi

- **Nhầm vectơ với điểm:** vectơ độ dời và điểm vị trí có cách diễn giải hình học khác nhau. Tọa độ thuần nhất giúp biểu diễn tịnh tiến của điểm.
- **Không thống nhất vectơ hàng và vectơ cột:** công thức \(Av\) giả định vectơ cột.
- **Đảo thứ tự nhân ma trận:** áp dụng \(A\) trước rồi \(B\) phải viết \(BA\).
- **Cho rằng phép biến đổi tuyến tính có thể tịnh tiến:** mọi phép tuyến tính đều đưa vectơ không về chính nó.
- **Dùng ma trận sai kích thước:** nếu đầu vào có \(n\) thành phần và đầu ra có \(m\) thành phần, ma trận phải có kích thước \(m\times n\).
- **Cho rằng mọi phép biến đổi đều khả nghịch:** phép chiếu hoặc phép co về một chiều có thể làm mất thông tin.
- **Nhầm ma trận trực giao với ma trận đối xứng:** ma trận trực giao thỏa \(Q^TQ=I\), còn ma trận đối xứng thỏa \(A^T=A\).
- **Cho rằng phép quay làm thay đổi độ dài:** phép quay Euclid bảo toàn chuẩn và góc.
- **Bỏ qua tâm quay:** ma trận quay chuẩn quay quanh gốc; quay quanh tâm khác cần tịnh tiến về gốc rồi tịnh tiến trở lại.
- **Nhầm biến đổi chủ động với đổi tọa độ:** một thao tác thay đổi vật thể, thao tác kia chỉ thay cách biểu diễn.
- **Bỏ qua thứ tự trong chuỗi hệ tọa độ:** cần ghi rõ ma trận biến đổi từ hệ nào sang hệ nào.

## 21. Quy trình xây dựng và áp dụng ma trận biến đổi

Khi mô hình hóa một phép biến đổi, có thể thực hiện theo trình tự:

1. **Xác định đối tượng:** điểm, vectơ độ dời, vận tốc, tập điểm hay ma trận dữ liệu.
2. **Xác định không gian:** hai chiều, ba chiều hoặc không gian \(n\) chiều.
3. **Chọn hệ tọa độ và quy ước:** vectơ cột hay hàng; đơn vị đo; chiều dương của góc quay.
4. **Xác định loại biến đổi:** tuyến tính hay affine; co giãn, quay, phản xạ, shear, chiếu hoặc tịnh tiến.
5. **Lập ma trận:** dùng ảnh của các vectơ cơ sở để xây dựng ma trận tuyến tính; thêm cột tịnh tiến nếu dùng tọa độ thuần nhất.
6. **Kiểm tra kích thước:** bảo đảm tích ma trận có nghĩa và đầu ra có đúng số thành phần.
7. **Xác định thứ tự:** viết tích ma trận theo thứ tự áp dụng, nhớ phép gần vectơ được thực hiện trước.
8. **Kiểm tra tính chất:** định thức, khả nghịch, trực giao, bảo toàn độ dài hoặc diện tích tùy mục tiêu.
9. **Tính và kiểm tra ví dụ:** áp dụng lên một vectơ đơn giản để kiểm tra hướng, dấu và quy ước.
10. **Diễn giải kết quả:** xác định đại lượng nào được bảo toàn, đại lượng nào thay đổi và liệu có thông tin bị mất hay không.

## 22. Tự kiểm tra

**Bài 1.** Vectơ cột \(v=(2,-1)^T\) được nhân với ma trận \(A\) kích thước \(3\times2\). Kết quả có kích thước nào?

Kết quả \(Av\) là vectơ cột có 3 thành phần, vì \(A\) có 3 hàng.

**Bài 2.** Một ánh xạ tuyến tính \(T:\mathbb{R}^2\to\mathbb{R}^2\) thỏa:

\[
T(e_1)=
\begin{bmatrix}2\\1\end{bmatrix},
\qquad
T(e_2)=
\begin{bmatrix}0\\3\end{bmatrix}
\]

Ma trận của \(T\) là gì?

\[
A=
\begin{bmatrix}
2&0\\
1&3
\end{bmatrix}
\]

**Bài 3.** Ma trận quay 90 độ ngược chiều kim đồng hồ trong mặt phẳng là gì?

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}
\]

**Bài 4.** Vì sao ma trận \(2\times2\) không biểu diễn trực tiếp phép tịnh tiến cố định trên mọi điểm?

Vì mọi ánh xạ tuyến tính \(T(v)=Av\) đều có \(T(0)=0\). Tịnh tiến cần thêm vectơ \(b\), hoặc dùng tọa độ thuần nhất.

**Bài 5.** Nếu áp dụng \(A\) trước rồi \(B\), ma trận tổng hợp là gì?

\[
BA
\]

**Bài 6.** Điều kiện để ma trận \(Q\) trực giao là gì?

\[
Q^TQ=QQ^T=I
\]

**Bài 7.** Ma trận chiếu trực giao \(P\) có tính chất nào?

\[
P^T=P,\qquad P^2=P
\]

**Bài 8.** Nếu \(P\) có các cột là vectơ cơ sở mới viết theo cơ sở cũ, ma trận của phép biến đổi trong cơ sở mới là gì?

\[
A_{\mathrm{new}}=P^{-1}A_{\mathrm{old}}P
\]

với \(P\) khả nghịch.

**Bài 9.** Phép biến đổi tuyến tính trong mặt phẳng có định thức bằng 0 cho biết điều gì?

Ma trận không khả nghịch; không gian bị ép giảm chiều theo ít nhất một hướng, và diện tích có hướng của hình bị biến đổi thành 0.

**Bài 10.** Trong robot học, vì sao dùng ma trận thuần nhất \(4\times4\)?

Vì nó kết hợp quay \(3\times3\) và tịnh tiến ba thành phần trong một phép nhân ma trận, giúp ghép các phép biến đổi giữa nhiều hệ tọa độ.

Vectơ cung cấp cách biểu diễn gọn cho vị trí, hướng và dữ liệu nhiều thành phần; ma trận mô tả quy tắc biến đổi các vectơ đó. Ma trận tuyến tính được xây dựng từ ảnh của các vectơ cơ sở, còn phép tịnh tiến được đưa vào bằng mô hình affine hoặc tọa độ thuần nhất. Khi ghép nhiều phép biến đổi, thứ tự nhân ma trận quyết định kết quả. Hiểu rõ cơ sở, tính khả nghịch, định thức, trực giao và quy ước hệ tọa độ giúp xây dựng mô hình chính xác trong đồ họa, robot học, xử lý dữ liệu và các ứng dụng tính toán khác.
