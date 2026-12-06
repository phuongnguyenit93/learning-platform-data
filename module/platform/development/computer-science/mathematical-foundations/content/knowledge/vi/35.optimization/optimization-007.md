# Nhân tử Lagrange cho ràng buộc đẳng thức

Trong một bài toán tối ưu, ta thường muốn tìm giá trị lớn nhất hoặc nhỏ nhất của một hàm mục tiêu, nhưng các biến phải thỏa một hay nhiều điều kiện. Ví dụ, ta muốn tối đa hóa diện tích với chu vi cố định, giảm chi phí khi tổng tài nguyên bị giới hạn, hoặc tìm cấu hình có năng lượng thấp nhất trong một tập trạng thái hợp lệ.

**Phương pháp nhân tử Lagrange** chuyển bài toán tối ưu có ràng buộc đẳng thức thành một hệ phương trình giữa gradient của hàm mục tiêu và gradient của các ràng buộc. Tại một cực trị địa phương chính quy, gradient mục tiêu nằm trong không gian sinh bởi các gradient ràng buộc. Với một ràng buộc, hai gradient song song; với nhiều ràng buộc, gradient mục tiêu là tổ hợp tuyến tính của chúng.

Phương pháp này giúp tìm các điểm ứng viên. Muốn kết luận điểm nào là cực đại hay cực tiểu, ta còn phải kiểm tra điều kiện bậc hai, biên của miền khả thi và so sánh giá trị tại các ứng viên thích hợp.

Chủ đề thuộc chương Tối ưu hóa của COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. Nó kết nối đạo hàm nhiều biến, đại số tuyến tính và hình học của tập nghiệm để mô hình hóa những quyết định tối ưu dưới các giới hạn tài nguyên hoặc điều kiện cân bằng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô hình hóa bài toán tối ưu với một hoặc nhiều ràng buộc đẳng thức.
- Giải thích trực giác hình học của điều kiện gradient song song.
- Thiết lập hàm Lagrange và viết hệ phương trình dừng.
- Áp dụng phương pháp cho một ràng buộc và nhiều ràng buộc.
- Kiểm tra điều kiện chính quy của ràng buộc.
- Tìm và diễn giải các điểm ứng viên.
- Phân loại ứng viên bằng đạo hàm bậc hai trên không gian tiếp tuyến.
- Phân biệt cực trị địa phương với cực trị toàn cục.
- Nhận biết trường hợp phương pháp Lagrange không áp dụng trực tiếp.

## 1. Bài toán tối ưu có ràng buộc đẳng thức

### 1.1. Dạng tổng quát

Cho hàm mục tiêu \(f:\mathbb R^n\to\mathbb R\). Ta muốn tìm cực đại hoặc cực tiểu của f trong khi vector biến:

\[
\mathbf x=(x_1,x_2,\ldots,x_n)
\]

phải thỏa một ràng buộc:

\[
g(\mathbf x)=c
\]

Ta có thể chuyển về dạng:

\[
\boxed{
\text{Tối ưu }f(\mathbf x)
\quad\text{với điều kiện}\quad
g(\mathbf x)-c=0
}
\]

Tập các điểm thỏa điều kiện được gọi là **tập khả thi**:

\[
\mathcal F=\{\mathbf x\in\mathbb R^n:g(\mathbf x)=c\}
\]

Một điểm trong \(\mathcal F\) là một phương án hợp lệ. Điểm tối ưu là điểm khả thi có giá trị hàm mục tiêu lớn nhất hoặc nhỏ nhất theo yêu cầu.

### 1.2. Ví dụ mô hình hóa

Một hình chữ nhật có chiều dài x, chiều rộng y và chu vi cố định P. Điều kiện:

\[
2x+2y=P
\]

Diện tích cần tối đa hóa:

\[
f(x,y)=xy
\]

Ta có bài toán:

\[
\max xy
\quad\text{với}\quad
2x+2y=P
\]

Nếu bài toán còn yêu cầu \(x>0,y>0\), đây là các điều kiện miền bổ sung cần được xét khi kết luận. Nhân tử Lagrange xử lý ràng buộc đẳng thức; các giới hạn miền hoặc bất đẳng thức cần phân tích riêng.

## 2. Trực giác hình học

### 2.1. Đường đồng mức và đường ràng buộc

Với hai biến, phương trình:

\[
g(x,y)=c
\]

thường mô tả một đường cong trong mặt phẳng. Các đường:

\[
f(x,y)=k
\]

là các đường đồng mức của hàm mục tiêu.

Ta tìm đường đồng mức có giá trị k lớn nhất hoặc nhỏ nhất mà vẫn chạm tập khả thi. Tại một điểm cực trị trơn, đường đồng mức thường tiếp xúc với đường ràng buộc thay vì cắt ngang nó.

Gradient \(\nabla f\) vuông góc với đường đồng mức của f; gradient \(\nabla g\) vuông góc với đường ràng buộc. Khi hai đường tiếp xúc, hai vector pháp tuyến song song:

\[
\boxed{\nabla f(\mathbf x^*)=\lambda\nabla g(\mathbf x^*)}
\]

Số \(\lambda\) được gọi là **nhân tử Lagrange**.

### 2.2. Hình dung trong không gian nhiều chiều

Với n biến và một ràng buộc chính quy, tập khả thi thường là một mặt có số chiều n−1. Tại điểm cực trị, mọi hướng dịch chuyển tiếp tuyến với mặt đều có đạo hàm theo hướng bằng 0. Vì gradient f vuông góc với mọi hướng tiếp tuyến, nó phải nằm theo hướng pháp tuyến do gradient g xác định.

### 2.3. Khi có nhiều ràng buộc

Nếu có m ràng buộc:

\[
g_1(\mathbf x)=c_1,\ldots,g_m(\mathbf x)=c_m
\]

thì các gradient ràng buộc tạo ra không gian pháp tuyến. Điều kiện dừng trở thành:

\[
\boxed{
\nabla f(\mathbf x^*)
=\lambda_1\nabla g_1(\mathbf x^*)
+\cdots+
\lambda_m\nabla g_m(\mathbf x^*)
}
\]

Gradient mục tiêu nằm trong không gian sinh bởi các gradient ràng buộc.

## 3. Điều kiện chính quy

Phương pháp Lagrange cần giả thiết chính quy để suy ra điều kiện gradient. Với một ràng buộc \(g(\mathbf x)=c\), điều kiện thường dùng là:

\[
\boxed{\nabla g(\mathbf x^*)\ne\mathbf0}
\]

Điều này bảo đảm tập ràng buộc là một mặt trơn cục bộ quanh điểm đang xét theo định lý hàm ẩn.

Với m ràng buộc, các gradient:

\[
\nabla g_1(\mathbf x^*),\ldots,\nabla g_m(\mathbf x^*)
\]

phải độc lập tuyến tính. Tương đương, ma trận Jacobian của các ràng buộc có hạng m tại điểm đó.

Đây là điều kiện chính quy kiểu LICQ (Linear Independence Constraint Qualification).

### 3.1. Vì sao cần điều kiện chính quy?

Nếu gradient ràng buộc bằng 0 hoặc các gradient ràng buộc phụ thuộc tuyến tính, không gian tiếp tuyến có thể không được mô tả đúng bởi các phương trình tuyến tính hóa. Khi đó điều kiện Lagrange có thể không tìm ra mọi cực trị.

Ví dụ, tập khả thi chỉ gồm một điểm:

\[
g(x,y)=x^2+y^2=0
\]

Tập này là \(\{(0,0)\}\). Hàm \(f(x,y)=x\) vừa đạt cực đại vừa đạt cực tiểu trên tập một điểm đó. Tuy nhiên:

\[
\nabla f(0,0)=(1,0),\qquad
\nabla g(0,0)=(0,0)
\]

Không có \(\lambda\) nào thỏa:

\[
(1,0)=\lambda(0,0)
\]

Điều kiện chính quy bị vi phạm, nên định lý nhân tử Lagrange không bảo đảm phát hiện điểm này.

## 4. Hàm Lagrange với một ràng buộc

### 4.1. Thiết lập

Với bài toán tối ưu f dưới điều kiện:

\[
g(\mathbf x)=c
\]

định nghĩa hàm Lagrange:

\[
\boxed{
\mathcal L(\mathbf x,\lambda)
=f(\mathbf x)-\lambda(g(\mathbf x)-c)
}
\]

Điều kiện dừng:

\[
\frac{\partial\mathcal L}{\partial x_i}=0
\quad(i=1,\ldots,n)
\]

và:

\[
\frac{\partial\mathcal L}{\partial\lambda}=0
\]

Tương đương hệ:

\[
\boxed{
\begin{cases}
\nabla f(\mathbf x)=\lambda\nabla g(\mathbf x)\\
g(\mathbf x)=c
\end{cases}
}
\]

Ta giải đồng thời n phương trình đạo hàm và một phương trình ràng buộc để tìm các cặp \((\mathbf x,\lambda)\).

### 4.2. Dấu của nhân tử

Ta có thể định nghĩa hàm Lagrange với dấu cộng:

\[
\mathcal L=f+\lambda(g-c)
\]

Khi đó hệ dừng là \(\nabla f=-\lambda\nabla g\). Hai quy ước tương đương vì chỉ thay \(\lambda\) bằng \(-\lambda\). Điều quan trọng là sử dụng nhất quán một quy ước trong toàn bộ phép tính.

### 4.3. Các bước giải cơ bản

1. Xác định hàm mục tiêu f.
2. Viết ràng buộc dưới dạng \(g-c=0\).
3. Lập \(\mathcal L=f-\lambda(g-c)\).
4. Tính đạo hàm riêng theo mọi biến và theo \(\lambda\).
5. Giải hệ phương trình dừng.
6. Giữ lại các nghiệm thỏa ràng buộc và điều kiện miền.
7. Phân loại các điểm ứng viên và so sánh giá trị mục tiêu nếu cần cực trị toàn cục.

## 5. Ví dụ với một ràng buộc

### 5.1. Hình chữ nhật có chu vi cố định

Một hình chữ nhật có chu vi P. Tìm kích thước để diện tích lớn nhất, với \(x,y>0\).

Hàm mục tiêu:

\[
f(x,y)=xy
\]

Ràng buộc:

\[
2x+2y=P
\]

Lập hàm Lagrange:

\[
\mathcal L(x,y,\lambda)
=xy-\lambda(2x+2y-P)
\]

Lấy đạo hàm:

\[
\begin{cases}
\frac{\partial\mathcal L}{\partial x}=y-2\lambda=0\\
\frac{\partial\mathcal L}{\partial y}=x-2\lambda=0\\
\frac{\partial\mathcal L}{\partial\lambda}=-(2x+2y-P)=0
\end{cases}
\]

Hai phương trình đầu cho \(x=y=2\lambda\). Thay vào ràng buộc:

\[
4x=P
\quad\Longrightarrow\quad
x=y=\frac P4
\]

Diện tích tương ứng:

\[
\boxed{A_{\max}=\frac{P^2}{16}}
\]

Điểm dừng cho hình vuông. Vì tập khả thi đóng và bị chặn nếu cho phép \(x,y\geq0\), diện tích liên tục đạt cực đại; hai đầu mút suy biến có diện tích 0, còn điểm dừng bên trong cho diện tích dương. Do đó đây là cực đại toàn cục.

### 5.2. Cực trị của hàm tuyến tính trên đường tròn

Tìm cực đại và cực tiểu của:

\[
f(x,y)=x+y
\]

với điều kiện:

\[
x^2+y^2=1
\]

Hàm Lagrange:

\[
\mathcal L=x+y-\lambda(x^2+y^2-1)
\]

Hệ dừng:

\[
\begin{cases}
1-2\lambda x=0\\
1-2\lambda y=0\\
x^2+y^2=1
\end{cases}
\]

Hai phương trình đầu cho \(x=y\). Thay vào ràng buộc:

\[
2x^2=1
\quad\Longrightarrow\quad
x=y=\pm\frac1{\sqrt2}
\]

Hai điểm ứng viên:

\[
\left(\frac1{\sqrt2},\frac1{\sqrt2}\right),
\qquad
\left(-\frac1{\sqrt2},-\frac1{\sqrt2}\right)
\]

Giá trị hàm:

\[
f\left(\frac1{\sqrt2},\frac1{\sqrt2}\right)=\sqrt2
\]

\[
f\left(-\frac1{\sqrt2},-\frac1{\sqrt2}\right)=-\sqrt2
\]

Đường tròn là tập compact và f liên tục, nên cực đại và cực tiểu toàn cục đều tồn tại. Hai điểm trên là các điểm dừng chính quy duy nhất, vì vậy:

\[
\boxed{f_{\max}=\sqrt2,\qquad f_{\min}=-\sqrt2}
\]

### 5.3. Tích hai số có tổng cố định

Tìm cực trị của:

\[
f(x,y)=xy
\]

với:

\[
x+y=10
\]

Lập:

\[
\mathcal L=xy-\lambda(x+y-10)
\]

Hệ dừng:

\[
\begin{cases}
y-\lambda=0\\
x-\lambda=0\\
x+y=10
\end{cases}
\]

Suy ra \(x=y=\lambda=5\). Giá trị tích:

\[
f(5,5)=25
\]

Thay \(y=10-x\), ta có:

\[
f(x,10-x)=10x-x^2
=25-(x-5)^2
\]

Vì vậy 25 là giá trị lớn nhất toàn cục trên đường thẳng ràng buộc. Không có giá trị nhỏ nhất vì tích tiến đến \(-\infty\) khi \(|x|\to\infty\). Ví dụ này cho thấy tìm được điểm dừng không có nghĩa là bài toán có cả cực đại lẫn cực tiểu.

## 6. Nhiều ràng buộc đẳng thức

### 6.1. Dạng tổng quát

Xét bài toán:

\[
\text{Tối ưu }f(\mathbf x)
\]

với:

\[
\begin{cases}
g_1(\mathbf x)=c_1\\
g_2(\mathbf x)=c_2\\
\vdots\\
g_m(\mathbf x)=c_m
\end{cases}
\]

Định nghĩa:

\[
\boxed{
\mathcal L(\mathbf x,\boldsymbol\lambda)
=f(\mathbf x)
-\sum_{j=1}^{m}\lambda_j(g_j(\mathbf x)-c_j)
}
\]

Điều kiện dừng:

\[
\boxed{
\begin{cases}
\nabla f(\mathbf x)
=\displaystyle\sum_{j=1}^{m}\lambda_j\nabla g_j(\mathbf x)\\
g_j(\mathbf x)=c_j,\quad j=1,\ldots,m
\end{cases}
}
\]

Ta có n phương trình đạo hàm theo biến và m phương trình ràng buộc. Các ẩn cần tìm gồm n tọa độ của x và m nhân tử \(\lambda_j\).

### 6.2. Ví dụ với hai ràng buộc

Tìm giá trị nhỏ nhất của:

\[
f(x,y,z)=x^2+y^2+z^2
\]

với điều kiện:

\[
\begin{cases}
x+y+z=3\\
x-y=0
\end{cases}
\]

Lập hàm Lagrange:

\[
\mathcal L
=x^2+y^2+z^2
-\lambda(x+y+z-3)
-\mu(x-y)
\]

Hệ dừng:

\[
\begin{cases}
2x-\lambda-\mu=0\\
2y-\lambda+\mu=0\\
2z-\lambda=0\\
x+y+z=3\\
x-y=0
\end{cases}
\]

Từ \(x=y\), hai phương trình đầu cho \(\mu=0\) và \(2x=\lambda\). Phương trình thứ ba cho \(2z=\lambda\), nên \(x=y=z\). Dùng ràng buộc tổng:

\[
3x=3\quad\Longrightarrow\quad x=y=z=1
\]

Giá trị mục tiêu:

\[
\boxed{f_{\min}=1^2+1^2+1^2=3}
\]

Tập khả thi là đường thẳng \((t,t,3-2t)\), và:

\[
f(t,t,3-2t)
=2t^2+(3-2t)^2
=6(t-1)^2+3
\]

Do đó giá trị nhỏ nhất 3 tại \(t=1\) là cực tiểu toàn cục duy nhất.

### 6.3. Ý nghĩa của tính độc lập tuyến tính

Với m ràng buộc, điều kiện chính quy yêu cầu m gradient ràng buộc độc lập tuyến tính. Nếu một ràng buộc là tổ hợp của các ràng buộc khác tại điểm đang xét, số nhân tử không phản ánh đúng số hướng pháp tuyến độc lập.

Trước khi áp dụng công thức nhiều ràng buộc, cần kiểm tra hạng của ma trận Jacobian:

\[
J_g(\mathbf x)=
\begin{bmatrix}
(\nabla g_1(\mathbf x))^T\\
\vdots\\
(\nabla g_m(\mathbf x))^T
\end{bmatrix}
\]

Điều kiện chính quy là:

\[
\operatorname{rank}(J_g(\mathbf x^*))=m
\]

## 7. Phân loại điểm dừng bằng điều kiện bậc hai

Hệ Lagrange tạo ra các điểm ứng viên, nhưng riêng hệ đó không phân biệt cực đại, cực tiểu hay điểm yên ngựa trên tập ràng buộc.

### 7.1. Không gian tiếp tuyến

Với một ràng buộc \(g(\mathbf x)=c\), một hướng v tiếp tuyến tại điểm chính quy \(\mathbf x^*\) phải thỏa:

\[
\boxed{\nabla g(\mathbf x^*)^T\mathbf v=0}
\]

Đó là các hướng dịch chuyển bậc nhất vẫn nằm trên mặt ràng buộc.

Với nhiều ràng buộc, v phải thỏa đồng thời:

\[
\nabla g_j(\mathbf x^*)^T\mathbf v=0,
\quad j=1,\ldots,m
\]

### 7.2. Hessian của hàm Lagrange

Với một ràng buộc và quy ước:

\[
\mathcal L=f-\lambda(g-c)
\]

ma trận Hessian theo các biến là:

\[
\boxed{
\nabla_{\mathbf x}^2\mathcal L
=\nabla^2 f-\lambda\nabla^2 g
}
\]

Ta xét dạng toàn phương:

\[
Q(\mathbf v)
=\mathbf v^T
\nabla_{\mathbf x}^2\mathcal L(\mathbf x^*,\lambda^*)
\mathbf v
\]

chỉ trên các hướng tiếp tuyến khác 0.

- Nếu \(Q(\mathbf v)>0\) với mọi hướng tiếp tuyến khác 0, điểm là cực tiểu địa phương nghiêm ngặt theo ràng buộc.
- Nếu \(Q(\mathbf v)<0\) với mọi hướng tiếp tuyến khác 0, điểm là cực đại địa phương nghiêm ngặt theo ràng buộc.
- Nếu Q chỉ bán xác định hoặc đổi dấu, kiểm tra bậc hai chưa đủ để kết luận; cần xét bậc cao hơn hoặc trực tiếp phân tích hàm trên tập khả thi.

Với nhiều ràng buộc, dùng:

\[
\nabla_{\mathbf x}^2\mathcal L
=\nabla^2 f
-\sum_{j=1}^{m}\lambda_j\nabla^2 g_j
\]

và giới hạn trên không gian tiếp tuyến chung.

### 7.3. Ví dụ phân loại điểm dừng của tích

Ở ví dụ \(f(x,y)=xy\), ràng buộc \(x+y=10\), ta có điểm dừng (5,5), \(\lambda=5\).

Hessian của Lagrange:

\[
\nabla^2\mathcal L=
\begin{bmatrix}
0&1\\
1&0
\end{bmatrix}
\]

Gradient ràng buộc là (1,1), nên hướng tiếp tuyến v=(1,−1). Dạng toàn phương:

\[
Q(\mathbf v)
=
\begin{bmatrix}1&-1\end{bmatrix}
\begin{bmatrix}0&1\\1&0\end{bmatrix}
\begin{bmatrix}1\\-1\end{bmatrix}
=-2<0
\]

Vì vậy (5,5) là cực đại địa phương nghiêm ngặt trên đường ràng buộc. Phép biến đổi trực tiếp \(xy=25-(x-5)^2\) còn cho thấy đó là cực đại toàn cục.

## 8. Vì sao điều kiện Lagrange là điều kiện cần?

Giả sử \(\mathbf x^*\) là cực trị địa phương của f trên mặt ràng buộc trơn:

\[
g(\mathbf x)=c
\]

và \(\nabla g(\mathbf x^*)\ne0\).

### 8.1. Xét các đường đi khả thi

Lấy một đường cong khả vi \(\boldsymbol\gamma(t)\) nằm trên mặt ràng buộc và đi qua điểm đang xét:

\[
\boldsymbol\gamma(0)=\mathbf x^*
,\qquad
g(\boldsymbol\gamma(t))=c
\]

Vì \(\mathbf x^*\) là cực trị địa phương theo ràng buộc, hàm một biến:

\[
\phi(t)=f(\boldsymbol\gamma(t))
\]

có cực trị tại \(t=0\). Do đó:

\[
\phi'(0)=0
\]

Theo quy tắc dây chuyền:

\[
\phi'(0)
=\nabla f(\mathbf x^*)^T\boldsymbol\gamma'(0)=0
\]

Đặt \(\mathbf v=\boldsymbol\gamma'(0)\). Đạo hàm của điều kiện ràng buộc cho:

\[
\nabla g(\mathbf x^*)^T\mathbf v=0
\]

Vậy gradient f vuông góc với mọi hướng tiếp tuyến khả thi.

### 8.2. Suy ra hai gradient song song

Khi \(\nabla g(\mathbf x^*)\ne0\), không gian các vector vuông góc với mọi hướng v thỏa \(\nabla g^T\mathbf v=0\) được sinh bởi chính \(\nabla g\). Vì gradient f cũng vuông góc với mọi hướng đó, tồn tại \(\lambda\) sao cho:

\[
\nabla f(\mathbf x^*)=\lambda\nabla g(\mathbf x^*)
\]

Đó là điều kiện dừng Lagrange.

Lập luận này giải thích vì sao điều kiện gradient là điều kiện **cần** tại cực trị chính quy. Nó chưa phải điều kiện đủ: một điểm thỏa hệ Lagrange vẫn có thể là cực đại, cực tiểu hoặc điểm yên ngựa trên tập ràng buộc.

## 9. Nhân tử Lagrange và độ nhạy của ràng buộc

Nhân tử Lagrange không chỉ là một biến phụ giúp giải hệ. Trong nhiều mô hình, nó còn đo mức thay đổi của giá trị tối ưu khi nới lỏng hoặc siết chặt ràng buộc.

Giả sử giá trị tối ưu theo mức ràng buộc c được ký hiệu:

\[
V(c)=\operatorname{opt}_{g(\mathbf x)=c}f(\mathbf x)
\]

Với quy ước:

\[
\mathcal L=f-\lambda(g-c)
\]

nếu nghiệm tối ưu và nhân tử thay đổi trơn theo c, đồng thời các điều kiện chính quy phù hợp được thỏa mãn, định lý bao hàm cho:

\[
\boxed{V'(c)=\lambda^*}
\]

trong trường hợp đang xét là tối đa hóa hoặc tối thiểu hóa theo nhánh nghiệm trơn tương ứng và dùng đúng quy ước dấu trên.

Trực giác: \(\lambda^*\) biểu thị tốc độ thay đổi cận tối ưu khi mức ràng buộc tăng một đơn vị. Dấu và ý nghĩa kinh tế cụ thể phụ thuộc việc f đang được cực đại hay cực tiểu và cách viết ràng buộc.

### 9.1. Ví dụ hình chữ nhật

Với chu vi P, diện tích tối đa đã tìm được:

\[
V(P)=\frac{P^2}{16}
\]

Do đó:

\[
V'(P)=\frac P8
\]

Trong cách viết:

\[
\mathcal L=xy-\lambda(2x+2y-P)
\]

điểm tối ưu \(x=y=P/4\) cho:

\[
\lambda=\frac{x}{2}=\frac P8
\]

Hai kết quả trùng nhau. Nếu chu vi tăng thêm một lượng nhỏ \(\Delta P\), diện tích tối đa thay đổi xấp xỉ:

\[
\Delta V\approx\lambda\Delta P
\]

Đây là diễn giải cận biên, có giá trị khi các giả định trơn và nghiệm tối ưu ổn định.

## 10. Cực trị địa phương và cực trị toàn cục

### 10.1. Điều kiện Lagrange tìm ứng viên địa phương

Phương pháp Lagrange cung cấp điều kiện cần tại các cực trị địa phương chính quy. Nó không tự chứng minh:

- Một điểm dừng là cực đại hay cực tiểu.
- Cực trị đó là toàn cục.
- Bài toán có cực trị hay không.
- Điểm tối ưu là duy nhất.

### 10.2. Khi nào có thể bảo đảm cực trị toàn cục tồn tại?

Nếu tập khả thi \(\mathcal F\) không rỗng và compact, đồng thời f liên tục trên \(\mathcal F\), định lý giá trị lớn nhất–nhỏ nhất bảo đảm f đạt cả giá trị nhỏ nhất và lớn nhất trên tập khả thi.

Khi đó có thể:

1. Tìm các điểm dừng Lagrange chính quy.
2. Kiểm tra các điểm kỳ dị hoặc trường hợp điều kiện chính quy thất bại.
3. Xét mọi thành phần hoặc nhánh của tập khả thi.
4. So sánh giá trị f tại các ứng viên để chọn cực trị toàn cục.

Nếu tập khả thi không compact, cực trị có thể không tồn tại. Ví dụ \(f(x)=x\) với ràng buộc không có ràng buộc thực chất trên \(\mathbb R\) không có cực đại hay cực tiểu toàn cục.

### 10.3. Miền có biên hoặc bất đẳng thức

Nhân tử Lagrange cơ bản trong bài này xử lý các ràng buộc đẳng thức. Nếu bài toán còn có điều kiện như:

\[
h_i(\mathbf x)\leq0
\]

hoặc giới hạn biến \(x_i\geq0\), các điểm tối ưu có thể nằm trên biên. Cần xét các biên hoặc dùng điều kiện Karush–Kuhn–Tucker (KKT) phù hợp. Không được bỏ qua các điều kiện bất đẳng thức rồi kết luận từ hệ Lagrange đẳng thức rằng đã tìm đủ nghiệm.

## 11. Quy trình giải bài toán bằng nhân tử Lagrange

1. **Xác định mục tiêu.** Viết rõ hàm cần cực đại hóa hoặc cực tiểu hóa.
2. **Mô tả tập khả thi.** Viết tất cả ràng buộc đẳng thức và miền của các biến.
3. **Kiểm tra chính quy.** Với một ràng buộc, xét \(\nabla g\ne0\); với nhiều ràng buộc, kiểm tra hạng Jacobian.
4. **Lập Lagrangian.** Chọn và giữ nhất quán quy ước dấu.
5. **Lấy đạo hàm.** Đặt gradient theo biến và đạo hàm theo từng nhân tử bằng 0.
6. **Giải hệ.** Tìm tất cả các cặp gồm điểm và nhân tử.
7. **Lọc ứng viên.** Giữ các điểm thỏa ràng buộc gốc và mọi giới hạn miền.
8. **Phân loại.** Dùng Hessian của Lagrangian trên không gian tiếp tuyến hoặc phân tích trực tiếp hàm trên tập khả thi.
9. **Kiểm tra toàn cục.** Nếu cần, xét tính compact và so sánh giá trị tại mọi ứng viên, biên và điểm kỳ dị.
10. **Diễn giải.** Nêu giá trị tối ưu, điểm đạt được và ý nghĩa của nhân tử nếu có.

### 11.1. Sơ đồ quy trình

~~~text
Bài toán tối ưu có ràng buộc đẳng thức
                 |
                 v
       Viết f(x), g_j(x) = c_j
                 |
                 v
       Kiểm tra điều kiện chính quy
                 |
                 v
          Lập hàm Lagrange
                 |
                 v
       Giải hệ đạo hàm bằng 0
                 |
                 v
       Lọc điểm thỏa ràng buộc
                 |
                 v
     Kiểm tra bậc hai / so sánh f
                 |
                 v
        Kết luận cực trị phù hợp
~~~

## 12. Những lỗi thường gặp

**Quên phương trình ràng buộc.** Hệ Lagrange gồm cả các phương trình đạo hàm và các điều kiện gốc; chỉ giải \(\nabla f=\lambda\nabla g\) là chưa đủ.

**Không phân biệt điểm dừng với cực trị.** Điều kiện Lagrange là điều kiện cần dưới giả thiết chính quy. Cần kiểm tra thêm để phân loại.

**Bỏ qua điều kiện chính quy.** Nếu gradient ràng buộc bằng 0 hoặc các gradient ràng buộc phụ thuộc tuyến tính, định lý có thể không áp dụng.

**Không xét tất cả nghiệm của hệ.** Hệ Lagrange có thể có nhiều nghiệm hoặc nhiều nhánh. Cần tìm và kiểm tra mọi nghiệm khả thi.

**Dùng sai dấu nhân tử giữa các phương trình.** Hai quy ước dấu đều hợp lệ, nhưng phải nhất quán khi lập hệ và tính Hessian.

**Bỏ qua biên của miền biến.** Nếu có \(x_i\geq0\), giới hạn trên/dưới hoặc bất đẳng thức, cần phân tích biên hay dùng KKT.

**Cho rằng bài toán luôn có nghiệm tối ưu.** Tập khả thi không compact hoặc hàm không liên tục có thể khiến cực trị không đạt được.

**Nhầm cực trị địa phương với toàn cục.** Hessian tại một điểm chỉ phân loại hành vi cục bộ theo các hướng khả thi; cực trị toàn cục cần thêm lập luận.

**Dùng Hessian không ràng buộc.** Phải xét Hessian của Lagrangian trên không gian tiếp tuyến, không chỉ xét Hessian của f trong toàn bộ không gian.

**Quên kiểm tra ràng buộc có độc lập hay không.** Với nhiều ràng buộc, hạng Jacobian phải bằng số ràng buộc tại điểm chính quy.

**Diễn giải nhân tử như một đại lượng tuyệt đối.** Ý nghĩa và dấu của nhân tử phụ thuộc cách viết ràng buộc, quy ước dấu và loại tối ưu.

## 13. Bài tập tự kiểm tra

### Bài 1: Lập hàm Lagrange

Viết hàm Lagrange cho bài toán cực tiểu \(f(x,y)=x^2+y^2\) với ràng buộc \(x+y=4\), dùng quy ước \(\mathcal L=f-\lambda(g-c)\).

**Đáp án:**

\[
\mathcal L=x^2+y^2-\lambda(x+y-4)
\]

### Bài 2: Tìm điểm dừng trên đường thẳng

Tìm điểm dừng của \(f(x,y)=xy\) với ràng buộc \(x+y=8\).

**Đáp án:** Hệ Lagrange cho \(y=\lambda,\ x=\lambda,\ x+y=8\). Do đó \(x=y=4,\lambda=4\).

### Bài 3: Cực đại của tích

Với \(x+y=8\), giá trị lớn nhất của xy là bao nhiêu?

**Đáp án:** \(xy=x(8-x)=16-(x-4)^2\), nên cực đại là 16 tại (4,4). Không có cực tiểu trên toàn đường thẳng thực.

### Bài 4: Tối ưu trên đường tròn

Tìm các điểm Lagrange của \(f(x,y)=x+y\) với \(x^2+y^2=4\).

**Đáp án:** Điều kiện \(1=2\lambda x=2\lambda y\) cho \(x=y\). Từ ràng buộc, \(x=y=\pm\sqrt2\). Giá trị mục tiêu lần lượt là \(2\sqrt2\) và \(-2\sqrt2\).

### Bài 5: Kiểm tra chính quy

Với ràng buộc \(g(x,y)=x^2+y^2=1\), gradient ràng buộc có khác 0 tại mọi điểm khả thi không?

**Đáp án:** Có, \(\nabla g=(2x,2y)\). Trên đường tròn đơn vị, x và y không thể đồng thời bằng 0.

### Bài 6: Trường hợp kỳ dị

Với \(g(x,y)=x^2+y^2=0\), tại điểm khả thi (0,0), điều kiện chính quy có thỏa không?

**Đáp án:** Không. \(\nabla g(0,0)=(0,0)\), nên điều kiện gradient khác 0 bị vi phạm.

### Bài 7: Nhiều ràng buộc

Viết Lagrangian cho bài toán tối ưu f(x,y,z) với \(x+y+z=6\) và \(x-y=0\).

**Đáp án:**

\[
\mathcal L=f(x,y,z)
-\lambda(x+y+z-6)-\mu(x-y)
\]

### Bài 8: Đếm bậc tự do

Trong \(\mathbb R^5\), có ba ràng buộc đẳng thức với gradient độc lập tuyến tính. Số chiều cục bộ của tập khả thi chính quy là bao nhiêu?

**Đáp án:** \(5-3=2\).

### Bài 9: Phân loại bằng Hessian tiếp tuyến

Với \(f(x,y)=xy\), ràng buộc \(x+y=10\), tại điểm (5,5), hướng tiếp tuyến có thể chọn là \(v=(1,-1)\). Dạng toàn phương của Hessian Lagrangian có giá trị bao nhiêu?

**Đáp án:** Hessian là \(\begin{bmatrix}0&1\\1&0\end{bmatrix}\), nên \(v^THv=-2<0\). Đây là cực đại địa phương nghiêm ngặt theo ràng buộc.

### Bài 10: Tồn tại cực trị toàn cục

Nếu tập khả thi compact và f liên tục trên tập đó, có thể kết luận gì?

**Đáp án:** f đạt cả giá trị nhỏ nhất và lớn nhất toàn cục trên tập khả thi.

### Bài 11: Vai trò của nhân tử

Với \(\mathcal L=f-\lambda(g-c)\), trong điều kiện trơn và nghiệm tối ưu biến thiên trơn theo c, nhân tử \(\lambda\) biểu thị đại lượng nào?

**Đáp án:** Nó biểu thị đạo hàm của giá trị tối ưu theo c, \(V'(c)=\lambda^*\), dưới các giả thiết thích hợp và theo quy ước dấu đã chọn.

### Bài 12: Phân biệt Lagrange và KKT

Một bài toán có ràng buộc \(x\geq0\). Chỉ lập phương trình nhân tử Lagrange cho một ràng buộc đẳng thức khác đã đủ chưa?

**Đáp án:** Chưa. Cần xét biên \(x=0\) hoặc dùng điều kiện KKT để xử lý bất đẳng thức.

## Kết luận

Với bài toán tối ưu có ràng buộc đẳng thức, nhân tử Lagrange cho điều kiện cần \(\nabla f=\sum_j\lambda_j\nabla g_j\) tại cực trị địa phương chính quy. Điều kiện này xuất phát từ việc gradient mục tiêu vuông góc với mọi hướng tiếp tuyến khả thi. Quy trình thực hành là lập Lagrangian, giải hệ đạo hàm, lọc các điểm thỏa ràng buộc rồi phân loại bằng Hessian trên không gian tiếp tuyến và so sánh ứng viên. Phương pháp không tự bảo đảm điểm dừng là cực trị hoặc cực trị toàn cục; cần kiểm tra điều kiện chính quy, biên, tính compact và các ràng buộc bất đẳng thức khi chúng xuất hiện.
