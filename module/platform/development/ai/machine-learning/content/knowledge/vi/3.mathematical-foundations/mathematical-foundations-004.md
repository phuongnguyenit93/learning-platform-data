# Đạo hàm, gradient và quy tắc tối ưu hàm nhiều biến

## 1. Từ bài toán thực tế đến hàm cần tối ưu

Trong chương **Toán học nền tảng** của mô-đun **AI_MACHINE_LEARNING**, đạo hàm và gradient là công cụ để biến câu hỏi “mô hình nên thay đổi tham số như thế nào?” thành một phép tính cụ thể. Chúng kết nối trực tiếp với mục tiêu của mô-đun: chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa.

Ví dụ, một mô hình dự đoán thời gian giao hàng bằng công thức tuyến tính:

\[
\hat y=\theta_0+\theta_1 x_1+\theta_2 x_2,
\]

trong đó \(x_1\) là quãng đường, \(x_2\) là số điểm dừng và \(\boldsymbol\theta=(\theta_0,\theta_1,\theta_2)^T\) là các tham số cần học. Nếu có \(n\) mẫu với thời gian giao hàng thực tế \(y_i\), ta có thể đo sai số bằng:

\[
J(\boldsymbol\theta)=\frac{1}{2n}\sum_{i=1}^{n}
  (\hat y_i-y_i)^2.
\]

**Huấn luyện mô hình** lúc này là tìm bộ tham số làm \(J\) nhỏ. Bài toán thực tế đã trở thành bài toán **tối ưu hàm nhiều biến**.

Cần phân biệt ba đối tượng:

| Đối tượng | Vai trò | Ví dụ |
| --- | --- | --- |
| **Đặc trưng** \(x_i\) | Thông tin đầu vào của từng mẫu | Quãng đường, số điểm dừng |
| **Tham số** \(\boldsymbol\theta\) | Đại lượng được thay đổi trong quá trình học | Hệ số hồi quy |
| **Hàm mục tiêu** \(J(\boldsymbol\theta)\) | Đo mức tốt/xấu để hướng dẫn tối ưu | Sai số bình phương trung bình |

Bài này sẽ đi từ đạo hàm của một biến đến gradient của nhiều biến, sau đó sử dụng chúng để tìm điểm cực tiểu và huấn luyện mô hình.

Sau bài học, bạn có thể:

- Tính và diễn giải đạo hàm, đạo hàm riêng, gradient và đạo hàm theo hướng.
- Dùng quy tắc dây chuyền để tính gradient của hàm hợp, kể cả hàm mất mát trong học máy.
- Kiểm tra điểm dừng bằng Hessian, hiểu vai trò của tính lồi và ràng buộc.
- Thực hiện một vài bước **gradient descent** bằng tay và mô tả ảnh hưởng của tốc độ học.
- Liên hệ quy tắc cập nhật tham số với hồi quy tuyến tính, hồi quy logistic và đánh giá khả năng khái quát hóa.

## 2. Đạo hàm của hàm một biến

### 2.1. Định nghĩa và ý nghĩa hình học

Với hàm \(f:\mathbb R\to\mathbb R\), đạo hàm tại \(x\), nếu giới hạn tồn tại, được định nghĩa:

\[
f'(x)=\lim_{h\to 0}\frac{f(x+h)-f(x)}{h}.
\]

Đạo hàm đo **tốc độ thay đổi tức thời** của \(f\) theo \(x\). Trên đồ thị, nó là độ dốc của tiếp tuyến. Nếu \(f'(x)>0\), giá trị hàm tăng theo hướng \(x\) tăng đủ gần điểm đang xét; nếu \(f'(x)<0\), giá trị hàm giảm theo hướng đó.

Ví dụ:

\[
f(x)=x^2
\quad\Rightarrow\quad
f'(x)=\lim_{h\to0}\frac{(x+h)^2-x^2}{h}
=\lim_{h\to0}(2x+h)=2x.
\]

Tại \(x=3\), độ dốc là \(f'(3)=6\). Với thay đổi nhỏ \(\Delta x\), ta xấp xỉ:

\[
f(x+\Delta x)\approx f(x)+f'(x)\Delta x.
\]

Ở \(x=3\) và \(\Delta x=0{,}01\), giá trị xấp xỉ là \(9+6(0{,}01)=9{,}06\), trong khi giá trị chính xác \(3{,}01^2=9{,}0601\). Xấp xỉ tuyến tính phù hợp khi thay đổi đủ nhỏ và hàm trơn gần điểm đang xét.

### 2.2. Các quy tắc tính đạo hàm cần nhớ

Giả sử \(u(x),v(x)\) có đạo hàm, \(c\) là hằng số:

| Quy tắc | Công thức |
| --- | --- |
| Hằng số | \(\frac{d}{dx}c=0\) |
| Lũy thừa | \(\frac{d}{dx}x^p=px^{p-1}\) tại nơi biểu thức có nghĩa |
| Tuyến tính | \((cu+v)'=cu'+v'\) |
| Tích | \((uv)'=u'v+uv'\) |
| Thương | \((u/v)'=(u'v-uv')/v^2,\ v\ne0\) |
| Hàm mũ | \((e^u)'=e^u u'\) |
| Logarithm | \((\ln u)'=u'/u,\ u>0\) |
| Quy tắc dây chuyền | \((g(u(x)))'=g'(u(x))u'(x)\) |

Quy tắc dây chuyền đặc biệt quan trọng khi hàm mất mát là kết quả của nhiều phép biến đổi nối tiếp. Chẳng hạn:

\[
f(x)=(3x-2)^2
\quad\Rightarrow\quad
f'(x)=2(3x-2)\cdot3=6(3x-2).
\]

Ta lấy đạo hàm **hàm bên ngoài** trước, rồi nhân với đạo hàm **hàm bên trong**.

### 2.3. Điểm dừng chưa chắc là cực tiểu

Điểm \(x^\ast\) có \(f'(x^\ast)=0\) gọi là điểm dừng (*stationary point*). Với cực trị bên trong miền xác định và hàm khả vi, điều kiện \(f'(x^\ast)=0\) là **cần**, nhưng không đủ:

- \(f(x)=x^2\): tại \(x=0\), đạo hàm bằng 0 và là cực tiểu.
- \(f(x)=-x^2\): tại \(x=0\), đạo hàm bằng 0 và là cực đại.
- \(f(x)=x^3\): tại \(x=0\), đạo hàm bằng 0 nhưng không phải cực trị.

Đạo hàm bậc hai \(f''(x)\) giúp phân loại trong những trường hợp thích hợp: tại điểm dừng, \(f''(x^\ast)>0\) cho cực tiểu địa phương, \(f''(x^\ast)<0\) cho cực đại địa phương; nếu bằng 0 thì chưa kết luận được.

## 3. Hàm nhiều biến, đạo hàm riêng và gradient

### 3.1. Đạo hàm riêng: thay đổi một biến, giữ các biến khác cố định

Với \(f(x,y)\), đạo hàm riêng theo \(x\) được định nghĩa:

\[
\frac{\partial f}{\partial x}(x,y)=
\lim_{h\to0}\frac{f(x+h,y)-f(x,y)}{h}.
\]

Tương tự, \(\partial f/\partial y\) chỉ thay đổi \(y\). Ví dụ:

\[
f(x,y)=x^2+3xy+2y^2.
\]

Giữ \(y\) cố định khi lấy đạo hàm theo \(x\), rồi giữ \(x\) cố định khi lấy đạo hàm theo \(y\):

\[
\frac{\partial f}{\partial x}=2x+3y,
\qquad
\frac{\partial f}{\partial y}=3x+4y.
\]

Đạo hàm riêng là con số, trong khi **gradient** gom các đạo hàm riêng thành một vector:

\[
\nabla f(x,y)=
\begin{bmatrix}
\partial f/\partial x\\
\partial f/\partial y
\end{bmatrix}
=
\begin{bmatrix}
2x+3y\\
3x+4y
\end{bmatrix}.
\]

Tại \((x,y)=(1,2)\):

\[
\nabla f(1,2)=
\begin{bmatrix}8\\11\end{bmatrix}.
\]

Với hàm \(f:\mathbb R^d\to\mathbb R\), gradient có \(d\) thành phần:

\[
\nabla f(\boldsymbol\theta)=
\begin{bmatrix}
\partial f/\partial\theta_1\\
\vdots\\
\partial f/\partial\theta_d
\end{bmatrix}.
\]

Tùy tài liệu, gradient có thể viết ở dạng hàng hoặc cột. Trong bài này, gradient và vector tham số đều là **vector cột** để công thức cập nhật \(\boldsymbol\theta-\eta\nabla J\) nhất quán về kích thước.

### 3.2. Gradient chỉ hướng tăng nhanh nhất tại chỗ

Với một vector đơn vị \(\mathbf u\) (\(\|\mathbf u\|_2=1\)), đạo hàm theo hướng là:

\[
D_{\mathbf u} f(\boldsymbol\theta)
=\nabla f(\boldsymbol\theta)^T\mathbf u,
\]

khi \(f\) khả vi tại điểm đó. Theo bất đẳng thức Cauchy–Schwarz:

\[
-\|\nabla f\|_2\le D_{\mathbf u}f\le\|\nabla f\|_2.
\]

Do đó, nếu gradient khác 0:

- Hướng **tăng nhanh nhất cục bộ**, xét các hướng đơn vị theo chuẩn Euclid, là \(\nabla f/\|\nabla f\|_2\).
- Hướng **giảm nhanh nhất cục bộ** là \(-\nabla f/\|\nabla f\|_2\).

Với ví dụ trên, tại \((1,2)\), chọn \(\mathbf u=(3/5,4/5)^T\):

\[
D_{\mathbf u}f(1,2)
=8\cdot\frac35+11\cdot\frac45
=\frac{68}{5}=13{,}6.
\]

Khi tối ưu hàm cần **giảm**, ta đi theo hướng ngược gradient. Đây là cơ sở của thuật toán gradient descent; tuy nhiên **độ dài bước đi** vẫn quyết định giá trị hàm có thật sự giảm hay không.

### 3.3. Vi phân và xấp xỉ tuyến tính nhiều biến

Với \(\Delta\boldsymbol\theta\) đủ nhỏ:

\[
f(\boldsymbol\theta+\Delta\boldsymbol\theta)
\approx f(\boldsymbol\theta)
+\nabla f(\boldsymbol\theta)^T\Delta\boldsymbol\theta.
\]

Nếu lấy \(\Delta\boldsymbol\theta=-\eta\nabla f(\boldsymbol\theta)\), \(\eta>0\), thì:

\[
f(\boldsymbol\theta+\Delta\boldsymbol\theta)-f(\boldsymbol\theta)
\approx-\eta\|\nabla f(\boldsymbol\theta)\|_2^2.
\]

Vế phải âm nếu gradient khác 0. Lập luận này giải thích **tại sao bước âm gradient nhỏ thường làm giảm hàm**, nhưng không bảo đảm với bước quá lớn vì xấp xỉ tuyến tính có sai số.

## 4. Quy tắc dây chuyền cho nhiều biến

Hầu hết hàm mục tiêu học máy là **hàm hợp**: đặc trưng đi vào công thức dự đoán, kết quả dự đoán đi vào hàm mất mát, sau đó cộng sai số trên các mẫu.

### 4.1. Ví dụ từng bước

Xét:

\[
z=2x+y-3,\qquad f(x,y)=z^2.
\]

Áp dụng dây chuyền:

\[
\frac{\partial f}{\partial x}
=\frac{df}{dz}\frac{\partial z}{\partial x}
=2z\cdot2=4(2x+y-3),
\]

\[
\frac{\partial f}{\partial y}
=\frac{df}{dz}\frac{\partial z}{\partial y}
=2z\cdot1=2(2x+y-3).
\]

Vậy:

\[
\nabla f(x,y)=
\begin{bmatrix}4(2x+y-3)\\2(2x+y-3)\end{bmatrix}.
\]

Tại \((1,0)\), \(z=-1\), do đó \(\nabla f(1,0)=(-4,-2)^T\). Nếu tối ưu bằng bước \(\eta=0{,}1\) thì điểm mới là \((1{,}4;0{,}2)\); khi ấy \(z=0\), nên \(f=0\). Đó là kết quả **riêng của ví dụ**, không phải mọi hàm đều đạt cực tiểu chỉ sau một bước.

### 4.2. Dạng vector của quy tắc dây chuyền

Cho \(h:\mathbb R^d\to\mathbb R^m\) và \(g:\mathbb R^m\to\mathbb R\). Đặt \(f(\boldsymbol\theta)=g(h(\boldsymbol\theta))\). Khi các hàm khả vi:

\[
\nabla_{\boldsymbol\theta}f
=J_h(\boldsymbol\theta)^T\nabla_{\mathbf z}g,
\qquad\mathbf z=h(\boldsymbol\theta),
\]

với \(J_h\in\mathbb R^{m\times d}\) là **ma trận Jacobian** của \(h\). Kết quả cuối là vector có \(d\) thành phần, đúng số tham số cần cập nhật.

Một trường hợp thường gặp:

\[
z=\mathbf a^T\boldsymbol\theta+b,\qquad
\ell(\boldsymbol\theta)=\tfrac12(z-y)^2
\]

cho:

\[
\nabla_{\boldsymbol\theta}\ell=(z-y)\mathbf a.
\]

Nhân tố \(z-y\) phản ánh **hướng và độ lớn sai số**, còn \(\mathbf a\) phản ánh **mức tác động của từng đặc trưng** lên dự đoán. Phép áp dụng dây chuyền nối tiếp qua nhiều lớp cũng là ý tưởng toán học của lan truyền ngược (*backpropagation*).

## 5. Điểm tối ưu, Hessian và tính lồi

### 5.1. Điều kiện bậc nhất

Với hàm khả vi và bài toán **không ràng buộc**, một cực tiểu địa phương nằm bên trong miền xác định phải thỏa:

\[
\nabla f(\boldsymbol\theta^\ast)=\mathbf 0.
\]

Đó chỉ là điều kiện cần. Ví dụ:

\[
f(x,y)=x^2-y^2,\quad
\nabla f=(2x,-2y)^T.
\]

Tại \((0,0)\), gradient bằng 0, nhưng đi theo trục \(x\) thì hàm tăng còn đi theo trục \(y\) thì hàm giảm. Điểm đó là **điểm yên ngựa**, không phải cực tiểu.

### 5.2. Hessian: độ cong của hàm mục tiêu

Khi các đạo hàm riêng bậc hai tồn tại, ma trận Hessian là:

\[
H_f(\boldsymbol\theta)=
\begin{bmatrix}
\frac{\partial^2 f}{\partial\theta_1^2} &
\cdots &
\frac{\partial^2 f}{\partial\theta_1\partial\theta_d}\\
\vdots&\ddots&\vdots\\
\frac{\partial^2 f}{\partial\theta_d\partial\theta_1}&
\cdots&
\frac{\partial^2 f}{\partial\theta_d^2}
\end{bmatrix}.
\]

Nếu các đạo hàm riêng bậc hai liên tục trong lân cận thì Hessian đối xứng. Gần điểm \(\boldsymbol\theta\):

\[
f(\boldsymbol\theta+\Delta)
\approx f(\boldsymbol\theta)
+\nabla f(\boldsymbol\theta)^T\Delta
+\frac12\Delta^TH_f(\boldsymbol\theta)\Delta.
\]

Tại một điểm dừng, dấu của độ cong giúp phân loại:

| Hessian tại điểm dừng | Kết luận khi Hessian đối xứng và khả vi đủ điều kiện |
| --- | --- |
| **Xác định dương** (mọi trị riêng \(>0\)) | Cực tiểu địa phương nghiêm ngặt |
| **Xác định âm** (mọi trị riêng \(<0\)) | Cực đại địa phương nghiêm ngặt |
| **Không xác định** (có trị riêng dương và âm) | Điểm yên ngựa |
| **Nửa xác định** hoặc có trị riêng bằng 0 | Phép thử bậc hai có thể chưa đủ để kết luận |

Với hàm hai biến có Hessian \(H=\begin{bmatrix}a&b\\b&c\end{bmatrix}\), tại điểm dừng có thể dùng \(\det H=ac-b^2\):

- \(\det H>0\) và \(a>0\): cực tiểu địa phương nghiêm ngặt.
- \(\det H>0\) và \(a<0\): cực đại địa phương nghiêm ngặt.
- \(\det H<0\): điểm yên ngựa.
- \(\det H=0\): chưa kết luận được.

Ví dụ \(f(x,y)=(x-2)^2+4(y+1)^2\) có:

\[
\nabla f=
\begin{bmatrix}2(x-2)\\8(y+1)\end{bmatrix},
\quad
H_f=\begin{bmatrix}2&0\\0&8\end{bmatrix}.
\]

Giải \(\nabla f=0\) được \((x^\ast,y^\ast)=(2,-1)\). Vì Hessian xác định dương, đây là cực tiểu địa phương nghiêm ngặt; đồng thời từ dạng tổng bình phương suy ra đó là **cực tiểu toàn cục** với \(f_{\min}=0\).

### 5.3. Tính lồi và ý nghĩa với học máy

Một hàm \(f\) trên miền lồi được gọi là **lồi** nếu với mọi \(\mathbf x,\mathbf y\) trong miền và \(t\in[0,1]\):

\[
f(t\mathbf x+(1-t)\mathbf y)
\le t f(\mathbf x)+(1-t)f(\mathbf y).
\]

Nếu \(f\) khả vi và lồi, mọi điểm có \(\nabla f=0\) là **cực tiểu toàn cục**. Nếu Hessian tồn tại trên miền lồi và nửa xác định dương khắp miền, đó là một tiêu chí đủ để hàm lồi. Hàm lồi không nhất thiết chỉ có một nghiệm; tính **lồi nghiêm ngặt** bảo đảm cực tiểu toàn cục, nếu tồn tại, là duy nhất.

Trong học máy cổ điển, hàm mất mát bình phương của hồi quy tuyến tính là một ví dụ lồi theo tham số. Với mô hình nhiều thành phần phi tuyến hoặc mạng nơ-ron, hàm mục tiêu có thể không lồi; gradient descent có thể đi tới một điểm dừng khác nhau tùy khởi tạo và cách tối ưu.

### 5.4. Có ràng buộc thì điều kiện đổi khác

Nếu tham số phải thỏa ràng buộc, nghiệm tối ưu ở **biên** không nhất thiết có gradient bằng 0. Ví dụ:

\[
\min_{w\ge0}(w+1)^2.
\]

Nghiệm không ràng buộc là \(w=-1\), nhưng miền cho phép yêu cầu \(w\ge0\), vì vậy nghiệm là \(w^\ast=0\). Tại đó \(f'(0)=2\ne0\).

Một cách giải là **projected gradient descent**: cập nhật theo gradient rồi chiếu trở lại miền khả thi. Với ví dụ trên:

\[
w_{k+1}=\max\{0,\ w_k-2\eta(w_k+1)\}.
\]

Đối với ràng buộc tổng quát hơn, điều kiện tối ưu còn phụ thuộc hình học miền khả thi và có thể cần điều kiện KKT.

## 6. Gradient descent: từ công thức đến các bước tính

### 6.1. Quy tắc cập nhật

Với tham số \(\boldsymbol\theta_k\), gradient tại bước \(k\) và tốc độ học \(\eta_k>0\):

\[
\boxed{\boldsymbol\theta_{k+1}
=\boldsymbol\theta_k-\eta_k\nabla J(\boldsymbol\theta_k)}
\]

Đây là **gradient descent** (hạ gradient). Quy trình:

1. Chọn bộ tham số ban đầu \(\boldsymbol\theta_0\).
2. Tính \(J(\boldsymbol\theta_k)\) và \(\nabla J(\boldsymbol\theta_k)\).
3. Cập nhật theo hướng âm gradient với tốc độ học \(\eta_k\).
4. Lặp đến khi thỏa tiêu chí dừng: cải thiện mục tiêu rất nhỏ, chuẩn gradient đủ nhỏ, đạt giới hạn số bước hoặc ngân sách tính toán.

Để tránh kết luận sai vì một bước ngẫu nhiên, khi huấn luyện thực tế cần quan sát **đường đi của loss** và so kết quả trên dữ liệu validation.

### 6.2. Ví dụ hai tham số tính bằng tay

Dùng lại hàm:

\[
J(x,y)=(x-2)^2+4(y+1)^2.
\]

Điểm đầu \((x_0,y_0)=(0,0)\), tốc độ học \(\eta=0{,}1\).

**Bước 0:**

\[
J(0,0)=4+4=8,\qquad
\nabla J(0,0)=(-4,8)^T.
\]

**Cập nhật lần 1:**

\[
(x_1,y_1)=(0,0)-0{,}1(-4,8)=(0{,}4,-0{,}8).
\]

\[
J(0{,}4,-0{,}8)=(-1{,}6)^2+4(0{,}2)^2=2{,}72.
\]

**Cập nhật lần 2:**

\[
\nabla J(0{,}4,-0{,}8)=(-3{,}2,1{,}6)^T,
\]

\[
(x_2,y_2)=(0{,}4,-0{,}8)-0{,}1(-3{,}2,1{,}6)
=(0{,}72,-0{,}96).
\]

\[
J(0{,}72,-0{,}96)=(-1{,}28)^2+4(0{,}04)^2
=1{,}6448.
\]

| Bước \(k\) | \(x_k\) | \(y_k\) | \(J(x_k,y_k)\) |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 8 |
| 1 | 0,4 | −0,8 | 2,72 |
| 2 | 0,72 | −0,96 | 1,6448 |
| Đích tối ưu | 2 | −1 | 0 |

Hai tọa độ hội tụ với tốc độ khác nhau vì độ cong theo trục \(x\) là 2 còn theo trục \(y\) là 8. Đây là lý do **độ lớn khác nhau giữa các đặc trưng hoặc tham số** có thể khiến tối ưu kém hiệu quả.

### 6.3. Chọn tốc độ học và nhận biết vấn đề

- **\(\eta\) quá nhỏ:** loss giảm chậm; cần nhiều vòng lặp.
- **\(\eta\) quá lớn:** cập nhật có thể vượt qua vùng tối ưu, làm loss dao động hoặc tăng.
- **\(\eta\) thích hợp:** loss thường giảm ổn định với bài toán trơn và hàm mục tiêu được triển khai đúng.
- **Gradient rất nhỏ:** có thể gần cực tiểu, nhưng cũng có thể đang ở điểm yên ngựa hoặc vùng có độ dốc rất nhỏ.

Với hàm bậc hai xác định dương có Hessian \(H\) không đổi, gradient descent với tốc độ học cố định hội tụ khi:

\[
0<\eta<\frac{2}{\lambda_{\max}(H)},
\]

trong đó \(\lambda_{\max}\) là trị riêng lớn nhất của Hessian. Ở ví dụ, \(\lambda_{\max}=8\), nên miền hội tụ là \(0<\eta<0{,}25\). Chọn \(\eta=0{,}1\) là hợp lệ. Đây là kết quả **cho hàm bậc hai xác định dương**, không phải ngưỡng chung cho mọi mô hình.

Với hàm lồi có gradient \(L\)-Lipschitz, lựa chọn bảo thủ \(\eta\le1/L\) thường bảo đảm một bước giảm hàm và hỗ trợ các kết quả hội tụ trong điều kiện phù hợp. Trong thực hành, chọn tốc độ học qua thí nghiệm có kiểm soát; có thể dùng lịch giảm tốc độ hoặc tìm bước theo đường thẳng (*line search*).

## 7. Ứng dụng trực tiếp vào mô hình học máy cổ điển

### 7.1. Hồi quy tuyến tính và đạo hàm của MSE

Giả sử mỗi mẫu có \(d\) đặc trưng. Ghép dữ liệu thành ma trận \(X\in\mathbb R^{n\times d}\), nhãn thành vector \(\mathbf y\in\mathbb R^n\), tham số thành \(\boldsymbol\theta\in\mathbb R^d\). Nếu dùng hệ số chặn, có thể thêm một cột toàn số 1 vào \(X\).

Mô hình và hàm mất mát:

\[
\hat{\mathbf y}=X\boldsymbol\theta,\qquad
J(\boldsymbol\theta)=\frac{1}{2n}
\|X\boldsymbol\theta-\mathbf y\|_2^2.
\]

Đặt \(\mathbf r=X\boldsymbol\theta-\mathbf y\), gọi là vector **phần dư**. Áp dụng quy tắc dây chuyền:

\[
\boxed{\nabla J(\boldsymbol\theta)
=\frac1n X^T(X\boldsymbol\theta-\mathbf y)}
\]

và Hessian:

\[
H_J=\frac1nX^TX.
\]

Với mọi vector \(\mathbf v\), \(\mathbf v^TH_J\mathbf v=\|X\mathbf v\|_2^2/n\ge0\); do đó hàm mục tiêu lồi. Nếu các cột của \(X\) độc lập tuyến tính thì Hessian xác định dương, nghiệm tối ưu là duy nhất.

Nếu thêm điều chuẩn **L2** dạng \(\frac{\lambda}{2}\|\boldsymbol\theta\|_2^2\), thì:

\[
J_\lambda(\boldsymbol\theta)=
\frac1{2n}\|X\boldsymbol\theta-\mathbf y\|_2^2
+\frac\lambda2\|\boldsymbol\theta\|_2^2,
\]

\[
\nabla J_\lambda=
\frac1nX^T(X\boldsymbol\theta-\mathbf y)
+\lambda\boldsymbol\theta.
\]

Thông thường, **hệ số chặn không bị điều chuẩn**; khi đó chỉ điều chuẩn những hệ số tương ứng với đặc trưng. Khi \(\lambda>0\) và tất cả các tham số trong biểu thức trên đều được điều chuẩn, Hessian trở thành \(X^TX/n+\lambda I\) xác định dương, ngay cả khi \(X\) thiếu hạng.

**Ví dụ một mẫu, không điều chuẩn:** \(X=[\,1\quad 2\,]\), \(y=5\), \(\boldsymbol\theta_0=(0,0)^T\). Khi đó \(\hat y=0\), \(J_0=\tfrac12(0-5)^2=12{,}5\), gradient là \((-5,-10)^T\). Với \(\eta=0{,}1\), ta được \(\boldsymbol\theta_1=(0{,}5;1)^T\), dự đoán mới \(2{,}5\) và \(J_1=\tfrac12(2{,}5-5)^2=3{,}125\).

Bài toán chỉ có một mẫu và hai tham số có thể có **nhiều nghiệm cùng đạt sai số 0**. Gradient descent tìm một nghiệm phụ thuộc vào khởi tạo và quy trình cập nhật; không thể suy ra tính duy nhất từ ví dụ một mẫu.

### 7.2. Hồi quy logistic và quy tắc dây chuyền

Với bài toán phân loại nhị phân \(y_i\in\{0,1\}\), đặt:

\[
z_i=\mathbf x_i^T\boldsymbol\theta,\qquad
p_i=\sigma(z_i)=\frac{1}{1+e^{-z_i}}.
\]

Hàm sigmoid có đạo hàm \(\sigma'(z)=\sigma(z)(1-\sigma(z))\). Hàm mất mát **binary cross-entropy** trung bình:

\[
J(\boldsymbol\theta)=
-\frac1n\sum_{i=1}^n
\left[y_i\ln p_i+(1-y_i)\ln(1-p_i)\right].
\]

Sau khi áp dụng dây chuyền và rút gọn, với \(\mathbf p=(p_1,\ldots,p_n)^T\):

\[
\boxed{\nabla J(\boldsymbol\theta)=
\frac1nX^T(\mathbf p-\mathbf y)}.
\]

Công thức trông giống hồi quy tuyến tính nhưng **phần dư là \(\mathbf p-\mathbf y\)** thay cho \(X\boldsymbol\theta-\mathbf y\). Logistic regression với cross-entropy là một bài toán tối ưu lồi theo tham số. Trong triển khai, cần dùng phép tính số ổn định để tránh tràn số ở hàm mũ và \(\ln0\); thư viện tối ưu chuyên dụng thường đã xử lý vấn đề này.

Gradient giúp **huấn luyện** tham số; tuy nhiên, khi **đánh giá mô hình**, hàm tối ưu và metric quyết định có thể khác nhau. Ví dụ, logistic regression tối ưu log-loss nhưng người dùng có thể quan tâm precision, recall hay chi phí bỏ sót trường hợp quan trọng.

## 8. Từ batch gradient đến SGD và mini-batch

Ở công thức hồi quy tuyến tính, gradient dùng toàn bộ \(n\) mẫu. Đó là **batch gradient descent**. Với bộ dữ liệu lớn, mỗi bước như vậy có thể tốn thời gian.

| Cách tính gradient | Số mẫu dùng cho một bước | Đặc điểm |
| --- | --- | --- |
| **Batch** | Toàn bộ tập train | Gradient chính xác của mục tiêu train tại thời điểm đó, nhưng mỗi bước tốn chi phí. |
| **SGD** | Một mẫu được chọn ngẫu nhiên | Bước nhẹ, gradient nhiễu; dễ dao động gần nghiệm. |
| **Mini-batch** | Một nhóm mẫu, chẳng hạn 32–256 | Cân bằng chi phí và độ nhiễu; thường tận dụng tính toán vector hóa. |

Ví dụ với hồi quy tuyến tính và mini-batch \(B\), \(m=|B|\):

\[
\mathbf g_B=
\frac1m\sum_{i\in B}
(\mathbf x_i^T\boldsymbol\theta-y_i)\mathbf x_i,
\qquad
\boldsymbol\theta\gets\boldsymbol\theta-\eta\mathbf g_B.
\]

Nếu các mẫu được lấy ngẫu nhiên đồng đều, gradient mini-batch là một ước lượng không chệch của gradient trung bình tập train (theo cách lấy mẫu tương ứng). Tuy vậy, từng bước riêng lẻ **không nhất thiết làm giảm loss toàn bộ tập train**.

Các biến thể như **momentum**, **AdaGrad** và **Adam** điều chỉnh hướng hoặc độ lớn bước từ lịch sử gradient. Chúng hữu ích trong một số bài toán, nhưng không thay thế yêu cầu kiểm tra dữ liệu, hàm mất mát và đánh giá độc lập.

## 9. Ví dụ NumPy thực hành

Đoạn mã sau minh họa gradient descent cho hồi quy tuyến tính có hệ số chặn. Ba dòng dữ liệu giả định có quan hệ \(y=1+x\). Mã tự chứa, có thể chạy trong môi trường đã cài **NumPy**; không cần tệp dữ liệu ngoài.

~~~python
import numpy as np

# Cột đầu tiên là 1 để học hệ số chặn.
X = np.array([
    [1.0, 1.0],
    [1.0, 2.0],
    [1.0, 3.0],
])
y = np.array([2.0, 3.0, 4.0])

theta = np.zeros(X.shape[1])
learning_rate = 0.1
epochs = 500
n = X.shape[0]

def loss_and_gradient(weights):
    residual = X @ weights - y
    loss = (residual @ residual) / (2 * n)
    gradient = X.T @ residual / n
    return loss, gradient

for epoch in range(epochs):
    loss, gradient = loss_and_gradient(theta)
    theta = theta - learning_rate * gradient
    if epoch in (0, 1, 9, 99, 499):
        new_loss, _ = loss_and_gradient(theta)
        print(f"epoch={epoch + 1}, loss={new_loss:.8f}")

print("theta:", theta)
print("predictions:", X @ theta)
~~~

Vì \(X\) có hai cột độc lập tuyến tính, mô hình có nghiệm bình phương tối thiểu duy nhất \(\boldsymbol\theta^\ast=(1,1)^T\); với cấu hình trong mã, các giá trị sau huấn luyện sẽ tiến gần nghiệm đó. Cần lưu ý:

- **X.shape = (3, 2)**, **theta.shape = (2,)** và gradient cũng có hai thành phần; kích thước đúng là kiểm tra đầu tiên khi làm toán trên vector.
- Hệ số \(1/2\) trong loss làm đạo hàm mất hệ số \(2\), giúp công thức gọn. Nếu bỏ \(1/2\), gradient phải nhân đôi tương ứng.
- Mỗi vòng lặp chỉ dùng dữ liệu train. Với dữ liệu thực tế, hãy tách train/validation/test và tính các tham số chuẩn hóa **chỉ từ train** trước khi dùng gradient descent.
- Không nên đọc loss nhỏ trên train là bằng chứng mô hình dự báo tốt trên dữ liệu chưa từng gặp.

### 9.1. Kiểm tra gradient bằng sai phân hữu hạn

Khi tự viết công thức gradient phức tạp, có thể đối chiếu với xấp xỉ sai phân trung tâm:

\[
\frac{\partial J}{\partial\theta_j}
\approx\frac{J(\boldsymbol\theta+h\mathbf e_j)
-J(\boldsymbol\theta-h\mathbf e_j)}{2h},
\]

với \(\mathbf e_j\) là vector đơn vị theo chiều \(j\). Ví dụ, thử \(h=10^{-5}\) cho một vài tham số rồi so giá trị xấp xỉ với đạo hàm giải tích. Chênh lệch lớn thường gợi ý sai dấu, thiếu hệ số \(1/n\), sai kích thước hoặc sai quy tắc dây chuyền.

Đây là phép kiểm tra **xấp xỉ**: chọn \(h\) quá lớn làm sai số xấp xỉ tăng; chọn quá nhỏ có thể gặp sai số làm tròn số chấm động. Sai phân hữu hạn cũng không cho kết luận đáng tin tại điểm hàm không khả vi.

## 10. Những tình huống cần lưu ý khi tối ưu

### 10.1. Chênh lệch thang đo đặc trưng

Nếu một đặc trưng đo bằng mét có giá trị hàng nghìn còn đặc trưng khác là tỷ lệ trong \([0,1]\), độ cong của hàm mục tiêu theo các hướng tham số có thể rất khác nhau. Gradient descent khi đó có thể di chuyển ngoằn ngoèo và hội tụ chậm. Chuẩn hóa/đưa đặc trưng về thang đo tương đồng thường giúp việc chọn tốc độ học dễ hơn, nhưng **mọi tham số chuẩn hóa phải được fit trên tập train** để tránh rò rỉ dữ liệu.

### 10.2. Không phải hàm nào cũng có gradient tại mọi điểm

Ví dụ \(f(w)=|w|\) không khả vi tại \(w=0\). Điều chuẩn **L1** chứa \(|w_j|\) nên cần phương pháp phù hợp, chẳng hạn **subgradient**, **proximal gradient** hoặc bộ tối ưu chuyên dụng. Với \(|w|\), tập subgradient tại \(w=0\) là \([-1,1]\).

Nếu dữ liệu hoặc mô hình chứa hàm có góc gãy, việc không có đạo hàm tại một số điểm không đồng nghĩa bài toán vô nghiệm; chỉ có nghĩa phải chọn đúng khái niệm đạo hàm và thuật toán tối ưu.

### 10.3. Loss giảm nhưng khả năng khái quát hóa không tăng

Mục tiêu gradient descent thường là giảm \(J_{\text{train}}\). Trong khi đó, mục tiêu thực tế là dự đoán tốt trên mẫu tương lai:

\[
J_{\text{train}}(\boldsymbol\theta)\downarrow
\quad\not\Rightarrow\quad
J_{\text{test}}(\boldsymbol\theta)\downarrow.
\]

Mô hình có thể **overfit** nếu quá phức tạp, huấn luyện quá lâu hoặc chọn siêu tham số sau nhiều lần nhìn vào tập test. Hãy dùng tập validation để chọn mô hình, tốc độ học, số vòng lặp và điều chuẩn; giữ tập test độc lập cho đánh giá cuối. Đây là cầu nối giữa toán tối ưu và **khả năng khái quát hóa**, một mục tiêu cốt lõi của học máy.

### 10.4. Phân biệt dấu hiệu và nguyên nhân

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Loss tăng mạnh hoặc xuất hiện NaN | Tốc độ học quá lớn, tràn số, sai công thức | Giảm bước, kiểm tra thang đo, giá trị hữu hạn và gradient. |
| Loss giảm rất chậm | Bước nhỏ, đặc trưng khác thang đo, bài toán điều kiện kém | Quan sát chuẩn gradient, chuẩn hóa train, thử tốc độ học hợp lý. |
| Loss không đổi | Gradient gần 0, lỗi truyền gradient, hàm bị chặn hay điểm dừng | So gradient giải tích với sai phân, kiểm tra shape và điều kiện dừng. |
| Train tốt nhưng validation kém | Overfitting, phân phối thay đổi, rò rỉ dữ liệu | Phân tích sai số theo nhóm và thời gian, xem lại đặc trưng và cách chia tập. |
| Nghiệm nằm ở biên, gradient không bằng 0 | Có ràng buộc tham số | Kiểm tra miền khả thi, dùng phép chiếu hoặc thuật toán có ràng buộc. |

Không có một tốc độ học, mô hình hay thuật toán tối ưu nào luôn tốt nhất cho mọi bài toán. Đặc điểm hàm mục tiêu, quy mô dữ liệu, độ nhiễu, số chiều và yêu cầu nghiệp vụ đều ảnh hưởng lựa chọn.

## 11. Bài tập tự luyện

### Bài 1 — Từ đạo hàm đến gradient descent

Cho:

\[
f(u,v)=(u-1)^2+2(v+2)^2.
\]

Tại \((u_0,v_0)=(0,0)\), hãy tính gradient, cập nhật **một bước** gradient descent với \(\eta=0{,}1\), và so giá trị hàm trước/sau. Xác định điểm cực tiểu toàn cục và giải thích vì sao chắc chắn là cực tiểu.

### Bài 2 — Nhận diện điểm yên ngựa

Cho \(g(x,y)=x^2-y^2\). Tìm tất cả điểm dừng, tính Hessian và kết luận loại điểm. Vì sao điều kiện \(\nabla g=0\) không đủ bảo đảm cực tiểu?

### Bài 3 — Gradient của mô hình tuyến tính

Một mẫu có vector đặc trưng \(\mathbf x=(1,2)^T\), nhãn \(y=3\), mô hình \(\hat y=\boldsymbol\theta^T\mathbf x\), và loss \(J(\boldsymbol\theta)=\tfrac12(\hat y-y)^2\). Xuất phát từ \(\boldsymbol\theta_0=(0,0)^T\), hãy tính gradient, cập nhật một bước với \(\eta=0{,}1\) và xác định loss mới.

### Bài 4 — Chọn hướng xử lý tối ưu

Bạn huấn luyện mô hình dự báo nhu cầu trên dữ liệu lịch sử. Loss train giảm đều nhưng loss validation tăng sau vòng lặp 50. Hãy nêu: (a) vì sao chỉ giảm gradient train chưa đủ, (b) hai cách thay đổi quy trình huấn luyện có thể thử, và (c) dữ liệu nào được dùng để quyết định số vòng lặp trước khi đánh giá cuối cùng.

### Tự đối chiếu kết quả

**Bài 1:** \(\nabla f=(2(u-1),4(v+2))^T\), nên tại \((0,0)\) gradient là \((-2,8)^T\). Sau một bước: \((u_1,v_1)=(0{,}2,-0{,}8)\). \(f_0=9\), \(f_1=( -0{,}8)^2+2(1{,}2)^2=3{,}52\). Điểm tối ưu \((1,-2)\), giá trị 0; Hessian \(\operatorname{diag}(2,4)\) xác định dương.

**Bài 2:** \(\nabla g=(2x,-2y)^T\), chỉ có điểm dừng \((0,0)\). Hessian \(\operatorname{diag}(2,-2)\) không xác định, nên là điểm yên ngựa. Đi theo trục \(x\) hoặc \(y\) cho hai hướng thay đổi giá trị trái ngược.

**Bài 3:** \(\hat y_0=0\), gradient \(=(0-3)(1,2)^T=(-3,-6)^T\). Sau một bước, \(\boldsymbol\theta_1=(0{,}3;0{,}6)^T\); \(\hat y_1=1{,}5\), \(J_1=\tfrac12(1{,}5-3)^2=1{,}125\), thấp hơn \(J_0=4{,}5\).

**Bài 4:** Gradient được tính để giảm **train loss**, không trực tiếp tối ưu chất lượng trên dữ liệu chưa gặp. Có thể thử **early stopping** tại vùng validation loss thấp nhất, thêm điều chuẩn, giảm độ phức tạp hoặc xem lại đặc trưng; số vòng lặp cần được chọn bằng **validation**, không bằng test.

## 12. Bảng ghi nhớ

| Khái niệm | Công thức/ý chính | Cách sử dụng |
| --- | --- | --- |
| Đạo hàm một biến | \(f'(x)=\lim_{h\to0}[f(x+h)-f(x)]/h\) | Tốc độ thay đổi, độ dốc |
| Gradient | \(\nabla f=(\partial_1 f,\ldots,\partial_d f)^T\) | Hướng tăng nhanh nhất cục bộ theo chuẩn Euclid |
| Đạo hàm theo hướng | \(D_{\mathbf u}f=\nabla f^T\mathbf u\) | Đánh giá thay đổi khi di chuyển theo \(\mathbf u\) |
| Quy tắc dây chuyền | \(\nabla(g\circ h)=J_h^T\nabla g\) | Tính đạo hàm hàm hợp và loss |
| Hessian | \(H_f=[\partial^2 f/\partial\theta_i\partial\theta_j]\) | Phân tích độ cong và điểm dừng |
| Điều kiện cần cực tiểu không ràng buộc | \(\nabla f(\boldsymbol\theta^\ast)=0\) | Tìm ứng viên trong miền trong |
| Gradient descent | \(\boldsymbol\theta\gets\boldsymbol\theta-\eta\nabla J\) | Cập nhật tham số để giảm loss |
| Gradient của hồi quy tuyến tính | \(X^T(X\boldsymbol\theta-\mathbf y)/n\) | Huấn luyện bình phương tối thiểu |
| Gradient của hồi quy logistic | \(X^T(\mathbf p-\mathbf y)/n\) | Huấn luyện phân loại nhị phân bằng cross-entropy |

**Kết luận:** Đạo hàm trả lời “thay đổi một biến làm hàm đổi ra sao?”, gradient trả lời “thay đổi đồng thời các tham số theo hướng nào?”, còn tối ưu đưa ra **quy tắc cập nhật và tiêu chí dừng**. Trong hệ thống AI/ML thực tế, một phép tối ưu đúng về toán cần đi kèm đặc trưng phù hợp, dữ liệu không rò rỉ, thước đo hợp lý và đánh giá trên dữ liệu độc lập mới tạo ra mô hình đáng tin cậy.
