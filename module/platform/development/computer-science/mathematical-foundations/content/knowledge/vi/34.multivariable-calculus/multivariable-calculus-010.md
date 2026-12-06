# Điểm dừng, cực trị và điểm yên ngựa

Một hàm nhiều biến có thể tăng theo một hướng nhưng giảm theo hướng khác. Vì vậy, việc tìm giá trị lớn nhất hoặc nhỏ nhất không thể chỉ dựa vào một đạo hàm như trong giải tích một biến. Ta cần khảo sát gradient để tìm những điểm mà biến thiên bậc nhất triệt tiêu, rồi dùng ma trận Hessian và các đạo hàm bậc cao hơn để phân loại hành vi của hàm quanh những điểm đó.

Các khái niệm **điểm dừng**, **cực tiểu**, **cực đại** và **điểm yên ngựa** là nền tảng của tối ưu hóa nhiều biến. Chúng xuất hiện khi huấn luyện mô hình học máy, tối ưu hàm mất mát, thiết kế hệ thống và phân tích các mô hình toán học. Bài học thuộc chương **Giải tích nhiều biến** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi các công cụ giải tích giúp lập luận về cấu trúc và hành vi của hàm số. Ta sẽ tìm điểm tới hạn, xây dựng kiểm tra đạo hàm bậc hai, nhận biết trường hợp phép kiểm tra chưa đủ kết luận và xử lý bài toán có biên hoặc ràng buộc.

## 1. Cực trị địa phương và cực trị toàn cục

Cho hàm số \(f:D\to\mathbb R\), trong đó \(D\subseteq\mathbb R^n\). Một điểm \(a\in D\) là **điểm cực tiểu địa phương** nếu tồn tại một lân cận của \(a\) sao cho:

\[
f(a)\le f(x)
\]

với mọi \(x\in D\) đủ gần \(a\). Nếu bất đẳng thức nghiêm với mọi \(x\ne a\) trong lân cận đó, ta có **cực tiểu địa phương nghiêm ngặt**.

Tương tự, \(a\) là **điểm cực đại địa phương** nếu:

\[
f(a)\ge f(x)
\]

trong một lân cận của \(a\); cực đại nghiêm ngặt yêu cầu bất đẳng thức nghiêm khi \(x\ne a\).

Một điểm là cực tiểu toàn cục nếu:

\[
f(a)\le f(x)\qquad\text{với mọi }x\in D.
\]

Cực đại toàn cục được định nghĩa tương tự với dấu bất đẳng thức ngược lại.

Điểm cực trị địa phương chỉ so sánh với các điểm lân cận. Nó có thể không phải giá trị tốt nhất trên toàn miền. Ví dụ một hàm có nhiều đáy và đỉnh cục bộ, nhưng chỉ một trong các đáy đạt giá trị nhỏ nhất toàn cục.

## 2. Điểm dừng và điểm tới hạn

Với hàm khả vi \(f:\mathbb R^n\to\mathbb R\), **gradient** là vectơ gồm các đạo hàm riêng bậc nhất:

\[
\nabla f(x)=
\begin{pmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{pmatrix}.
\]

Một điểm \(a\) được gọi là **điểm dừng** (*stationary point*) nếu:

\[
\boxed{\nabla f(a)=0.}
\]

Một số tài liệu dùng thuật ngữ **điểm tới hạn** (*critical point*) cho điểm mà gradient bằng 0 hoặc đạo hàm không tồn tại. Trong bài này, ta dùng:

- Điểm dừng: hàm khả vi tại điểm và gradient bằng 0.
- Điểm tới hạn: điểm trong miền xác định mà gradient bằng 0 hoặc không tồn tại.

Các quy ước thuật ngữ có thể khác nhau giữa giáo trình; điều quan trọng là ghi rõ điều kiện đang xét.

### Ví dụ

Cho:

\[
f(x,y)=x^2+y^2.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{pmatrix}2x\\2y\end{pmatrix}.
\]

Giải hệ \(\nabla f=0\):

\[
2x=0,\qquad 2y=0,
\]

ta được điểm dừng duy nhất \((0,0)\).

## 3. Điều kiện cần: gradient bằng không tại cực trị trong miền trong

**Định lý Fermat cho hàm nhiều biến:** nếu \(f\) khả vi tại một điểm \(a\) nằm trong miền mở và \(a\) là cực đại hoặc cực tiểu địa phương, thì:

\[
\boxed{\nabla f(a)=0.}
\]

Điều kiện này là điều kiện cần, không phải điều kiện đủ. Mọi cực trị địa phương khả vi trong miền trong đều là điểm dừng, nhưng không phải mọi điểm dừng đều là cực trị.

### Ý tưởng chứng minh

Nếu \(a\) là cực tiểu địa phương, xét hàm một biến theo từng hướng tọa độ:

\[
g_i(t)=f(a+te_i),
\]

trong đó \(e_i\) là vectơ đơn vị theo tọa độ thứ \(i\). Vì \(a\) là cực tiểu địa phương, \(t=0\) là cực tiểu của \(g_i\). Theo định lý Fermat một biến:

\[
g_i'(0)=0.
\]

Mà:

\[
g_i'(0)=\frac{\partial f}{\partial x_i}(a).
\]

Điều này đúng với mọi \(i\), nên mọi đạo hàm riêng bậc nhất bằng 0 và gradient bằng vectơ không. Trường hợp cực đại được chứng minh tương tự.

**Lưu ý về biên:** định lý này áp dụng cho điểm nằm trong miền mở. Cực trị tại biên có thể xảy ra khi gradient khác 0, vì những hướng đi ra ngoài miền không được phép xét.

## 4. Đạo hàm theo hướng và ý nghĩa của gradient

Với vectơ đơn vị \(u\), đạo hàm theo hướng của \(f\) tại \(a\) là:

\[
D_uf(a)=\nabla f(a)\cdot u.
\]

Nếu gradient khác 0, chọn hướng \(u=\nabla f(a)/\|\nabla f(a)\|\), ta được đạo hàm theo hướng dương:

\[
D_uf(a)=\|\nabla f(a)\|>0.
\]

Chọn hướng ngược lại thì đạo hàm theo hướng âm. Do đó, một điểm trong miền mà gradient khác 0 không thể là cực trị địa phương của hàm khả vi: luôn có hướng làm hàm tăng và hướng làm hàm giảm ngay tại bậc nhất.

Tại điểm dừng, mọi đạo hàm theo hướng đều bằng 0. Tuy nhiên, hàm vẫn có thể tăng theo một số hướng ở bậc hai và giảm theo hướng khác. Đây là lý do cần xét Hessian.

## 5. Ma trận Hessian

Với hàm hai lần khả vi \(f:\mathbb R^n\to\mathbb R\), **ma trận Hessian** là ma trận các đạo hàm riêng bậc hai:

\[
\boxed{
H_f(x)=\nabla^2 f(x)=
\begin{pmatrix}
\frac{\partial^2f}{\partial x_1^2}&\cdots&
\frac{\partial^2f}{\partial x_1\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial^2f}{\partial x_n\partial x_1}&\cdots&
\frac{\partial^2f}{\partial x_n^2}
\end{pmatrix}.}
\]

Nếu các đạo hàm riêng bậc hai liên tục trong một lân cận, định lý Clairaut bảo đảm:

\[
\frac{\partial^2f}{\partial x_i\partial x_j}
=\frac{\partial^2f}{\partial x_j\partial x_i}.
\]

Vì vậy Hessian là ma trận đối xứng. Các trị riêng của ma trận đối xứng là số thực, và dấu của chúng giúp phân loại độ cong quanh điểm dừng.

### Hessian của một ví dụ

Với:

\[
f(x,y)=x^2+3xy+2y^2,
\]

ta có:

\[
f_x=2x+3y,\qquad f_y=3x+4y.
\]

Do đó:

\[
H_f(x,y)=
\begin{pmatrix}
2&3\\
3&4
\end{pmatrix}.
\]

Hessian không phụ thuộc vào \((x,y)\) trong ví dụ này.

## 6. Khai triển Taylor bậc hai quanh điểm dừng

Nếu \(f\) đủ trơn quanh điểm \(a\), với một độ lệch nhỏ \(h\in\mathbb R^n\), khai triển Taylor bậc hai có dạng:

\[
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h+o(\|h\|^2).
\]

Tại điểm dừng, \(\nabla f(a)=0\), nên:

\[
\boxed{
f(a+h)-f(a)=
\frac12h^TH_f(a)h+o(\|h\|^2).}
\]

Vì số hạng bậc nhất đã triệt tiêu, dấu của dạng toàn phương \(h^TH_f(a)h\) quyết định hành vi gần điểm đó nếu Hessian xác định dương, xác định âm hoặc bất định.

- Nếu dạng toàn phương dương với mọi \(h\ne0\), hàm tăng khi rời khỏi \(a\) theo mọi hướng đủ gần: cực tiểu nghiêm ngặt.
- Nếu dạng toàn phương âm với mọi \(h\ne0\), hàm giảm khi rời khỏi \(a\): cực đại nghiêm ngặt.
- Nếu dạng toàn phương nhận cả giá trị dương lẫn âm, có hướng tăng và hướng giảm: điểm yên ngựa.

Nếu dạng toàn phương chỉ bán xác định hoặc có hướng bằng 0, số hạng bậc hai chưa đủ kết luận; các số hạng bậc cao hơn có thể quyết định.

## 7. Ma trận xác định dương, xác định âm và bất định

Với ma trận đối xứng \(H\):

- **Xác định dương** nếu \(h^THh>0\) với mọi \(h\ne0\). Tương đương mọi trị riêng của \(H\) đều dương.
- **Xác định âm** nếu \(h^THh<0\) với mọi \(h\ne0\). Tương đương mọi trị riêng đều âm.
- **Bất định** nếu có vectơ \(u,v\) sao cho \(u^THu>0\) và \(v^THv<0\). Với ma trận đối xứng, điều này tương đương có cả trị riêng dương và âm.
- **Bán xác định dương** nếu \(h^THh\ge0\) với mọi \(h\).
- **Bán xác định âm** nếu \(h^THh\le0\) với mọi \(h\).

Ma trận bán xác định có ít nhất một hướng mà dạng toàn phương bằng 0. Vì thế kiểm tra Hessian có thể chưa xác định được cực trị.

## 8. Kiểm tra đạo hàm bậc hai trong nhiều biến

Giả sử \(a\) là điểm dừng của hàm \(f\) có Hessian liên tục gần \(a\).

**Kiểm tra Hessian:**

- Nếu \(H_f(a)\) xác định dương, \(a\) là cực tiểu địa phương nghiêm ngặt.
- Nếu \(H_f(a)\) xác định âm, \(a\) là cực đại địa phương nghiêm ngặt.
- Nếu \(H_f(a)\) bất định, \(a\) là điểm yên ngựa.
- Nếu \(H_f(a)\) bán xác định hoặc suy biến, phép kiểm tra bậc hai không kết luận được; cần xét thêm số hạng bậc cao hơn hoặc phân tích trực tiếp.

Điều kiện xác định dương/âm là đủ để có cực trị nghiêm ngặt, nhưng không phải điều kiện cần. Một hàm vẫn có thể đạt cực tiểu nghiêm ngặt tại điểm mà Hessian bằng ma trận không, chẳng hạn \(x^4+y^4\) tại gốc.

## 9. Kiểm tra Hessian cho hàm hai biến

Với hàm \(f(x,y)\) có các đạo hàm riêng bậc hai liên tục, Hessian là:

\[
H_f(x,y)=
\begin{pmatrix}
f_{xx}&f_{xy}\\
f_{xy}&f_{yy}
\end{pmatrix}.
\]

Định thức Hessian:

\[
\boxed{D=f_{xx}f_{yy}-(f_{xy})^2.}
\]

Tại một điểm dừng \((a,b)\):

| Điều kiện tại \((a,b)\) | Kết luận |
|---|---|
| \(D>0\) và \(f_{xx}>0\) | Cực tiểu địa phương nghiêm ngặt |
| \(D>0\) và \(f_{xx}<0\) | Cực đại địa phương nghiêm ngặt |
| \(D<0\) | Điểm yên ngựa |
| \(D=0\) | Chưa kết luận được bằng kiểm tra bậc hai |

Vì \(D>0\), hai trị riêng có cùng dấu; dấu của \(f_{xx}\) xác định chúng dương hay âm. Nếu \(D<0\), hai trị riêng trái dấu nên Hessian bất định.

Nếu \(D=0\), không được tự động gọi điểm đó là yên ngựa hoặc cực trị. Cần phân tích thêm.

## 10. Ví dụ cực tiểu địa phương

Xét:

\[
f(x,y)=x^2+y^2.
\]

Gradient:

\[
\nabla f=(2x,2y).
\]

Điểm dừng là \((0,0)\). Hessian:

\[
H_f=
\begin{pmatrix}
2&0\\
0&2
\end{pmatrix}.
\]

Các trị riêng đều bằng 2, nên Hessian xác định dương. Theo kiểm tra bậc hai, \((0,0)\) là cực tiểu địa phương nghiêm ngặt.

Ta còn có thể thấy trực tiếp:

\[
f(x,y)=x^2+y^2\ge0=f(0,0),
\]

với dấu bằng chỉ khi \(x=y=0\). Vì vậy đây cũng là cực tiểu toàn cục nghiêm ngặt.

## 11. Ví dụ cực đại địa phương

Xét:

\[
f(x,y)=-x^2-y^2.
\]

Gradient:

\[
\nabla f=(-2x,-2y),
\]

nên điểm dừng duy nhất là \((0,0)\). Hessian:

\[
H_f=
\begin{pmatrix}
-2&0\\
0&-2
\end{pmatrix}.
\]

Hai trị riêng đều âm; Hessian xác định âm. Do đó gốc tọa độ là cực đại địa phương nghiêm ngặt.

Vì:

\[
f(x,y)=-x^2-y^2\le0=f(0,0),
\]

đây cũng là cực đại toàn cục nghiêm ngặt.

## 12. Ví dụ điểm yên ngựa

Xét:

\[
f(x,y)=x^2-y^2.
\]

Gradient:

\[
\nabla f=(2x,-2y),
\]

nên gốc tọa độ là điểm dừng. Hessian:

\[
H_f=
\begin{pmatrix}
2&0\\
0&-2
\end{pmatrix}.
\]

Định thức Hessian:

\[
D=2(-2)-0=-4<0.
\]

Vậy gốc tọa độ là điểm yên ngựa.

Ta kiểm tra trực tiếp trên hai đường:

- Trên trục \(x\), \(f(x,0)=x^2>0\) khi \(x\ne0\).
- Trên trục \(y\), \(f(0,y)=-y^2<0\) khi \(y\ne0\).

Trong mọi lân cận của gốc có cả giá trị lớn hơn và nhỏ hơn \(f(0,0)=0\). Vì vậy điểm này không phải cực đại hay cực tiểu.

## 13. Trường hợp suy biến: Hessian chưa đủ kết luận

Xét:

\[
f(x,y)=x^4+y^4.
\]

Gradient:

\[
\nabla f=(4x^3,4y^3),
\]

nên gốc tọa độ là điểm dừng. Hessian:

\[
H_f(x,y)=
\begin{pmatrix}
12x^2&0\\
0&12y^2
\end{pmatrix}.
\]

Tại gốc:

\[
H_f(0,0)=
\begin{pmatrix}0&0\\0&0\end{pmatrix}.
\]

Hessian bán xác định dương nhưng suy biến, nên kiểm tra bậc hai không kết luận được. Tuy nhiên:

\[
f(x,y)=x^4+y^4\ge0,
\]

và dấu bằng chỉ xảy ra tại gốc. Do đó gốc là cực tiểu toàn cục nghiêm ngặt.

Một ví dụ khác:

\[
g(x,y)=x^4-y^4.
\]

Hessian tại gốc cũng bằng ma trận không, nhưng trên trục \(x\), \(g(x,0)=x^4>0\); trên trục \(y\), \(g(0,y)=-y^4<0\). Vì thế gốc là điểm yên ngựa.

Hai ví dụ có cùng Hessian tại gốc nhưng kết luận khác nhau. Điều đó cho thấy khi Hessian suy biến, phải xét hành vi bậc cao hơn hoặc dùng bất đẳng thức trực tiếp.

## 14. Điểm dừng không phải cực trị

Xét:

\[
f(x,y)=x^3+y^2.
\]

Gradient:

\[
\nabla f=(3x^2,2y),
\]

nên gốc là điểm dừng. Hessian:

\[
H_f(x,y)=
\begin{pmatrix}
6x&0\\
0&2
\end{pmatrix},
\qquad
H_f(0,0)=
\begin{pmatrix}
0&0\\
0&2
\end{pmatrix}.
\]

Hessian bán xác định dương và phép kiểm tra bậc hai không kết luận được. Xét trục \(y=0\):

\[
f(x,0)=x^3.
\]

Giá trị dương khi \(x>0\) và âm khi \(x<0\). Vì vậy gốc là điểm yên ngựa theo nghĩa mọi lân cận đều chứa giá trị cao hơn và thấp hơn giá trị tại điểm.

Ví dụ này nhắc rằng gradient bằng 0 chỉ xác định điểm dừng, không tự động xác định cực trị.

## 15. Phân loại bằng trị riêng Hessian

Với Hessian đối xứng \(H_f(a)\), các trị riêng cho biết độ cong theo những hướng chính:

- Mọi trị riêng dương: hàm cong lên theo mọi hướng, cực tiểu nghiêm ngặt.
- Mọi trị riêng âm: hàm cong xuống theo mọi hướng, cực đại nghiêm ngặt.
- Có cả trị riêng dương và âm: có hướng cong lên và cong xuống, điểm yên ngựa.
- Có trị riêng bằng 0 và không có dấu trái ngược: kiểm tra bậc hai chưa đủ.

Nếu Hessian có một trị riêng bằng 0, các số hạng bậc ba hoặc bậc cao hơn có thể quyết định. Nếu Hessian bán xác định dương nhưng không xác định dương, không thể kết luận cực tiểu chỉ từ dấu không âm của dạng toàn phương.

Trong không gian nhiều chiều, kiểm tra trị riêng là một cách phân loại trực quan. Trong tính toán số, trị riêng rất nhỏ có thể khó phân biệt với 0 do sai số làm tròn; cần xét dung sai và điều kiện số.

## 16. Phương pháp Sylvester cho ma trận xác định

Đối với ma trận đối xứng thực \(H\), tiêu chuẩn Sylvester cho biết:

- \(H\) xác định dương khi và chỉ khi mọi định thức con chính đầu tiên đều dương.
- \(H\) xác định âm khi và chỉ khi các định thức con chính đầu tiên luân phiên dấu: định thức cấp \(k\) có dấu \((-1)^k\).

Với ma trận \(2\times2\):

\[
H=\begin{pmatrix}a&b\\b&c\end{pmatrix},
\]

điều kiện xác định dương là:

\[
a>0,\qquad ac-b^2>0.
\]

Điều kiện xác định âm là:

\[
a<0,\qquad ac-b^2>0.
\]

Tiêu chuẩn này cho phép phân loại Hessian mà không cần tính trực tiếp toàn bộ trị riêng. Với ma trận lớn, có thể dùng phân rã Cholesky để kiểm tra xác định dương khi các giả thiết số học phù hợp.

## 17. Tìm tất cả điểm dừng trong bài toán hai biến

Với hàm \(f(x,y)\), quy trình cơ bản là giải hệ:

\[
\boxed{
\begin{cases}
f_x(x,y)=0,\\
f_y(x,y)=0.
\end{cases}}
\]

Sau khi tìm các nghiệm, tính:

\[
f_{xx},\quad f_{yy},\quad f_{xy}
\]

và:

\[
D=f_{xx}f_{yy}-f_{xy}^2.
\]

Thay từng điểm dừng vào các đạo hàm bậc hai rồi dùng bảng phân loại ở phần 9.

Nếu hệ phương trình gradient có vô số nghiệm hoặc nghiệm tạo thành một đường cong, cần phân tích cả tập điểm dừng; không thể chỉ chọn một nghiệm đại diện.

### Ví dụ

Cho:

\[
f(x,y)=x^2+xy+y^2-4x-2y.
\]

Gradient:

\[
f_x=2x+y-4,\qquad f_y=x+2y-2.
\]

Giải:

\[
\begin{cases}
2x+y=4,\\
x+2y=2
\end{cases}
\]

ta được \((x,y)=(2,0)\). Hessian:

\[
H_f=
\begin{pmatrix}
2&1\\
1&2
\end{pmatrix}.
\]

Định thức \(D=4-1=3>0\), đồng thời \(f_{xx}=2>0\). Vì vậy \((2,0)\) là cực tiểu địa phương nghiêm ngặt. Hessian xác định dương và hàm là bậc hai lồi trên toàn \(\mathbb R^2\), nên đây cũng là cực tiểu toàn cục duy nhất.

## 18. Cực trị trên miền đóng và bị chặn

Điều kiện gradient bằng 0 chỉ tìm các ứng viên cực trị trong phần trong của miền. Nếu miền có biên, cực trị toàn cục có thể nằm trên biên.

**Định lý giá trị lớn nhất và nhỏ nhất:** nếu \(f\) liên tục trên một tập compact \(D\subset\mathbb R^n\) (đặc biệt, tập đóng và bị chặn trong \(\mathbb R^n\)), thì \(f\) đạt giá trị lớn nhất và nhỏ nhất trên \(D\).

Để tìm cực trị toàn cục trên miền đóng và bị chặn, cần:

1. Tìm các điểm dừng trong phần trong của miền.
2. Tìm các điểm tới hạn khác trong miền trong nếu hàm không khả vi.
3. Phân tích hàm trên biên, thường bằng cách tham số hóa biên hoặc giảm số biến.
4. Tính giá trị hàm tại mọi ứng viên rồi so sánh.

### Ví dụ: cực trị trên hình tròn đơn vị

Xét:

\[
f(x,y)=x+y
\]

trên miền:

\[
D=\{(x,y):x^2+y^2\le1\}.
\]

Gradient \((1,1)\) không bao giờ bằng 0, nên không có điểm dừng trong miền trong. Cực trị phải nằm trên đường tròn \(x^2+y^2=1\).

Trên biên, theo bất đẳng thức Cauchy–Schwarz:

\[
x+y=(1,1)\cdot(x,y)
\le\sqrt2\sqrt{x^2+y^2}=\sqrt2.
\]

Dấu bằng khi \((x,y)=(1/\sqrt2,1/\sqrt2)\). Tương tự, giá trị nhỏ nhất là \(-\sqrt2\), đạt tại \((-1/\sqrt2,-1/\sqrt2)\).

## 19. Tối ưu có ràng buộc và nhân tử Lagrange

Khi cần tìm cực trị của \(f(x,y)\) với điều kiện:

\[
g(x,y)=c,
\]

ứng viên cực trị trơn thường thỏa:

\[
\boxed{\nabla f=\lambda\nabla g}
\]

với một số thực \(\lambda\), nếu gradient của ràng buộc không bằng 0 tại điểm đang xét và các điều kiện chính quy thích hợp được thỏa mãn.

Đây là phương pháp nhân tử Lagrange. Ta giải hệ:

\[
\begin{cases}
f_x=\lambda g_x,\\
f_y=\lambda g_y,\\
g(x,y)=c.
\end{cases}
\]

Sau đó đánh giá các nghiệm ứng viên và kiểm tra các điểm mà điều kiện chính quy thất bại.

### Ví dụ

Tìm cực trị của \(f(x,y)=x+y\) trên đường tròn \(x^2+y^2=1\). Đặt:

\[
g(x,y)=x^2+y^2.
\]

Điều kiện Lagrange:

\[
\begin{cases}
1=2\lambda x,\\
1=2\lambda y,\\
x^2+y^2=1.
\end{cases}
\]

Suy ra \(x=y\), nên:

\[
2x^2=1\Rightarrow x=y=\pm\frac1{\sqrt2}.
\]

Tại điểm dương, \(f=\sqrt2\); tại điểm âm, \(f=-\sqrt2\). Đây lần lượt là cực đại và cực tiểu toàn cục trên đường tròn.

## 20. Liên hệ với tính lồi

Một hàm \(f\) trên tập lồi \(D\) là **lồi** nếu với mọi \(x,y\in D\) và \(t\in[0,1]\):

\[
f(tx+(1-t)y)\le tf(x)+(1-t)f(y).
\]

Nếu \(f\) hai lần khả vi trên miền mở lồi, Hessian xác định dương bán phần (bán xác định dương) tại mọi điểm là điều kiện đủ để \(f\) lồi. Nếu Hessian xác định dương tại mọi điểm, hàm lồi nghiêm ngặt trong các điều kiện thông dụng.

Với hàm lồi khả vi, mọi điểm dừng là cực tiểu toàn cục. Nếu hàm lồi nghiêm ngặt, cực tiểu toàn cục nếu tồn tại là duy nhất.

Ngược lại, hàm không lồi có thể có nhiều cực tiểu địa phương và điểm yên ngựa. Vì thế, trong bài toán tối ưu, phân loại một điểm dừng chưa đủ để khẳng định nó là nghiệm tối ưu toàn cục nếu không có thêm cấu trúc như tính lồi.

## 21. Điểm yên ngựa trong tối ưu hóa và học máy

Trong tối ưu hóa nhiều chiều, điểm yên ngựa là điểm dừng mà hàm tăng theo một số hướng và giảm theo hướng khác. Nó không phải cực đại hay cực tiểu địa phương.

Các hàm mất mát trong học máy thường có bề mặt không lồi, nhiều chiều và có thể chứa rất nhiều điểm dừng. Một thuật toán dựa trên gradient có thể tiến chậm gần điểm yên ngựa vì gradient nhỏ, dù điểm đó không phải cực tiểu.

Hessian cung cấp thông tin về độ cong cục bộ:

- Trị riêng dương: hướng có độ cong lên.
- Trị riêng âm: hướng có độ cong xuống.
- Trị riêng gần 0: hướng phẳng hoặc độ cong rất yếu.

Trong thực tế, việc tính toàn bộ Hessian có thể tốn kém khi số tham số lớn. Các thuật toán thường dùng gradient, tích Hessian–vectơ hoặc phương pháp xấp xỉ để khai thác thông tin bậc hai.

Không nên suy ra chất lượng mô hình chỉ từ việc gradient gần 0. Cần xét giá trị hàm mục tiêu, độ ổn định, ràng buộc, khả năng tổng quát hóa và tiêu chí của bài toán.

## 22. Mã Python tìm điểm dừng và phân loại Hessian

Với biểu thức giải tích, SymPy có thể tính gradient và Hessian chính xác. Ví dụ sau phân loại điểm dừng của hàm \(f(x,y)=x^2-y^2\):

~~~python
import sympy as sp

x, y = sp.symbols("x y", real=True)
f = x**2 - y**2

gradient = [sp.diff(f, variable) for variable in (x, y)]
hessian = sp.hessian(f, (x, y))

stationary_points = sp.solve(gradient, (x, y), dict=True)

for point in stationary_points:
    h_at_point = hessian.subs(point)
    eigenvalues = h_at_point.eigenvals()
    print("point:", point)
    print("Hessian:", h_at_point)
    print("eigenvalues:", eigenvalues)
~~~

Tại gốc, Hessian có các trị riêng 2 và -2, nên là ma trận bất định và điểm dừng là điểm yên ngựa.

### Kiểm tra số với NumPy

~~~python
import numpy as np

H = np.array([
    [2.0, 0.0],
    [0.0, -2.0],
])

eigenvalues = np.linalg.eigvalsh(H)
tol = 1e-10

if np.all(eigenvalues > tol):
    classification = "strict local minimum"
elif np.all(eigenvalues < -tol):
    classification = "strict local maximum"
elif np.any(eigenvalues > tol) and np.any(eigenvalues < -tol):
    classification = "saddle point"
else:
    classification = "inconclusive from the Hessian test"

print(eigenvalues)
print(classification)
~~~

Đoạn mã dùng dung sai để xử lý sai số dấu phẩy động. Kết luận “inconclusive” có nghĩa là cần phân tích thêm, không có nghĩa điểm đó chắc chắn không phải cực trị.

## 23. Những lỗi thường gặp

**Cho rằng mọi điểm dừng đều là cực trị.** Gradient bằng 0 chỉ là điều kiện cần cho cực trị khả vi trong miền trong; điểm dừng có thể là yên ngựa hoặc trường hợp suy biến.

**Dùng điều kiện gradient bằng 0 tại biên.** Cực trị trên biên có thể có gradient khác 0. Cần phân tích biên hoặc dùng nhân tử Lagrange khi có ràng buộc.

**Nhầm dấu định thức Hessian với dấu của toàn bộ Hessian.** Trong hai biến, \(D<0\) cho điểm yên ngựa; \(D>0\) cần xem thêm dấu \(f_{xx}\); \(D=0\) chưa kết luận.

**Kết luận cực tiểu khi Hessian chỉ bán xác định dương.** Hessian bán xác định dương có thể đi cùng cực tiểu, điểm yên ngựa hoặc trường hợp khác. Ví dụ \(x^4-y^4\) có Hessian bằng 0 tại gốc nhưng là điểm yên ngựa.

**Bỏ qua điều kiện Hessian đối xứng.** Các tiêu chuẩn trị riêng và Sylvester trong bài áp dụng cho Hessian đối xứng; điều này được bảo đảm khi các đạo hàm riêng bậc hai liên tục.

**Nhầm cực trị địa phương với cực trị toàn cục.** Kiểm tra Hessian chỉ phân loại cục bộ. Muốn khẳng định toàn cục cần xét toàn miền hoặc dùng cấu trúc như tính lồi.

**Quên kiểm tra các điểm không khả vi.** Một cực trị có thể nằm tại điểm mà gradient không tồn tại, ví dụ hàm có góc nhọn.

**Dùng xấp xỉ số như chứng minh.** Lưới điểm hoặc thuật toán số có thể bỏ sót nghiệm hay nhầm dấu trị riêng rất nhỏ; cần kết hợp lập luận toán học và kiểm tra độ ổn định.

## 24. Quy trình phân tích cực trị của hàm nhiều biến

1. **Xác định miền:** ghi rõ miền xác định, phần trong và biên.
2. **Tính gradient:** tìm các đạo hàm riêng bậc nhất.
3. **Tìm điểm dừng:** giải hệ \(\nabla f=0\) trong phần trong của miền.
4. **Tìm điểm tới hạn khác:** kiểm tra nơi hàm không khả vi.
5. **Tính Hessian:** tìm các đạo hàm riêng bậc hai và lập ma trận.
6. **Phân loại cục bộ:** dùng dấu trị riêng, tính xác định hoặc tiêu chuẩn hai biến.
7. **Xử lý trường hợp suy biến:** xét các hướng, khai triển Taylor bậc cao hơn hoặc bất đẳng thức trực tiếp.
8. **Phân tích biên và ràng buộc:** tham số hóa biên, giảm số biến hoặc dùng nhân tử Lagrange.
9. **So sánh ứng viên:** với miền compact và hàm liên tục, so sánh giá trị tại mọi ứng viên để tìm cực trị toàn cục.
10. **Diễn giải:** phân biệt cực tiểu, cực đại, điểm yên ngựa và trường hợp chưa đủ dữ kiện.

## 25. Tự kiểm tra

1. Định nghĩa điểm dừng của hàm \(f:\mathbb R^n\to\mathbb R\).
2. Phát biểu điều kiện cần của cực trị địa phương khả vi trong miền trong.
3. Vì sao gradient khác 0 loại trừ cực trị địa phương tại một điểm trong miền?
4. Viết ma trận Hessian của hàm hai biến.
5. Phát biểu kiểm tra đạo hàm bậc hai cho hàm hai biến bằng \(D=f_{xx}f_{yy}-f_{xy}^2\).
6. Phân loại gốc tọa độ của \(f(x,y)=x^2+y^2\).
7. Phân loại gốc tọa độ của \(f(x,y)=-x^2-y^2\).
8. Phân loại gốc tọa độ của \(f(x,y)=x^2-y^2\).
9. Vì sao Hessian bằng ma trận không tại một điểm chưa đủ để kết luận điểm đó là cực tiểu?
10. Tìm điểm dừng của \(f(x,y)=x^2+xy+y^2-4x-2y\).
11. Điều kiện nào để Hessian đối xứng?
12. Phát biểu định lý giá trị lớn nhất và nhỏ nhất trên tập compact.
13. Khi nào nên dùng nhân tử Lagrange?
14. Nếu Hessian có cả trị riêng dương và âm tại điểm dừng, ta kết luận gì?
15. Phân biệt cực trị địa phương và cực trị toàn cục.

**Gợi ý trả lời:**

1. Điểm \(a\) mà \(\nabla f(a)=0\).
2. Nếu \(a\) là cực trị địa phương và \(f\) khả vi tại điểm trong miền mở, thì \(\nabla f(a)=0\).
3. Có hướng gradient làm hàm tăng và hướng ngược lại làm hàm giảm ở bậc nhất.
4. \(H_f=\begin{pmatrix}f_{xx}&f_{xy}\\f_{yx}&f_{yy}\end{pmatrix}\).
5. \(D>0,f_{xx}>0\): cực tiểu; \(D>0,f_{xx}<0\): cực đại; \(D<0\): yên ngựa; \(D=0\): chưa kết luận.
6. Cực tiểu toàn cục nghiêm ngặt.
7. Cực đại toàn cục nghiêm ngặt.
8. Điểm yên ngựa vì hàm dương trên trục \(x\), âm trên trục \(y\).
9. Số hạng bậc cao hơn có thể tạo cực tiểu, cực đại hoặc yên ngựa; ví dụ \(x^4+y^4\) và \(x^4-y^4\).
10. Giải \(2x+y-4=0\), \(x+2y-2=0\), được \((2,0)\).
11. Các đạo hàm riêng bậc hai hỗn hợp liên tục trong lân cận.
12. Hàm liên tục trên tập compact đạt giá trị lớn nhất và nhỏ nhất.
13. Khi tìm cực trị với ràng buộc đẳng thức trơn và điều kiện chính quy phù hợp.
14. Điểm yên ngựa.
15. Cực trị địa phương chỉ so sánh với các điểm đủ gần; cực trị toàn cục so sánh với mọi điểm trong miền.

## Kết luận

Điểm dừng của hàm nhiều biến là nơi gradient bằng vectơ không. Với một cực trị khả vi nằm trong phần trong của miền, đây là điều kiện cần; nhưng điểm dừng cũng có thể là điểm yên ngựa hoặc điểm suy biến. Ma trận Hessian mô tả độ cong bậc hai và cho phép phân loại điểm dừng: xác định dương cho cực tiểu nghiêm ngặt, xác định âm cho cực đại nghiêm ngặt, bất định cho điểm yên ngựa. Trong hai biến, định thức Hessian \(D\) cùng dấu của \(f_{xx}\) tạo thành phép kiểm tra ngắn gọn; trường hợp \(D=0\) cần phân tích sâu hơn. Khi miền có biên hoặc ràng buộc, phải xét thêm các điểm biên và có thể dùng nhân tử Lagrange. Phân biệt đúng điểm dừng, cực trị địa phương, cực trị toàn cục và điểm yên ngựa là bước quan trọng trong giải tích và tối ưu hóa nhiều biến.
