# Quy tắc dây chuyền và tối ưu hàm nhiều biến

Khi huấn luyện một mạng nơ-ron, ta điều chỉnh hàng nghìn đến hàng tỷ tham số để giảm sai số dự đoán. Dù mô hình xử lý **ảnh, âm thanh, văn bản, chuỗi thời gian hay đồ thị**, công việc cốt lõi vẫn là tính đạo hàm của một hàm mất mát theo nhiều tham số, rồi dùng các đạo hàm ấy để cập nhật mô hình. **Quy tắc dây chuyền** giải thích cách đạo hàm đi qua nhiều phép biến đổi liên tiếp; **tối ưu hàm nhiều biến** giải thích cách sử dụng gradient để tìm bộ tham số phù hợp.

Sau bài này, người học có thể:

- Tính đạo hàm riêng, gradient, Jacobian và nhận biết ý nghĩa hình học của chúng.
- Áp dụng quy tắc dây chuyền từ hàm hợp một biến đến phép biến đổi ma trận và đồ thị tính toán.
- Tự suy ra các bước lan truyền ngược (*backpropagation*) trong mạng truyền thẳng.
- Phân biệt điểm cực tiểu, cực đại, điểm yên ngựa qua gradient và Hessian.
- Thực hiện, kiểm tra một bước cập nhật gradient descent; giải thích vai trò của tốc độ học, mini-batch, momentum và Adam.

## 1. Từ đạo hàm một biến đến gradient nhiều biến

### 1.1. Đạo hàm riêng và gradient

Xét hàm khả vi \(f:\mathbb{R}^n\to\mathbb{R}\) với đầu vào \(\boldsymbol{x}=(x_1,\ldots,x_n)^\top\). **Đạo hàm riêng** theo \(x_i\) đo tốc độ thay đổi của \(f\) khi chỉ thay đổi \(x_i\), giữ các thành phần khác cố định:

\[
\frac{\partial f}{\partial x_i}(\boldsymbol{x})
=\lim_{h\to 0}\frac{f(x_1,\ldots,x_i+h,\ldots,x_n)-f(\boldsymbol{x})}{h}.
\]

Tập hợp các đạo hàm riêng thành **gradient** (quy ước vector cột):

\[
\nabla f(\boldsymbol{x})=
\begin{bmatrix}
\partial f/\partial x_1\\
\vdots\\
\partial f/\partial x_n
\end{bmatrix}\in\mathbb{R}^n.
\]

Nếu \(f\) khả vi tại \(\boldsymbol{x}\), thay đổi nhỏ \(\Delta\boldsymbol{x}\) cho xấp xỉ tuyến tính bậc nhất:

\[
f(\boldsymbol{x}+\Delta\boldsymbol{x})
\approx f(\boldsymbol{x})+\nabla f(\boldsymbol{x})^\top\Delta\boldsymbol{x}.
\]

Đạo hàm theo hướng đơn vị \(\boldsymbol{d}\) bằng \(D_{\boldsymbol{d}}f=\nabla f^\top\boldsymbol{d}\). Theo bất đẳng thức Cauchy–Schwarz, trong chuẩn Euclid, gradient hướng về phía tăng nhanh nhất; **đối gradient** \( -\nabla f\) là hướng giảm nhanh nhất tại chỗ khi gradient khác không. Gradient lớn chưa đồng nghĩa với việc một bước cập nhật lớn luôn tốt: xấp xỉ tuyến tính chỉ đúng khi bước đi đủ nhỏ.

**Ví dụ.** Với

\[
f(w_1,w_2)=(w_1-2)^2+2(w_2+1)^2,
\]

ta có

\[
\frac{\partial f}{\partial w_1}=2(w_1-2),\qquad
\frac{\partial f}{\partial w_2}=4(w_2+1).
\]

Tại \((w_1,w_2)=(0,0)\), gradient bằng \((-4,4)^\top\). Đi một bước nhỏ theo \((4,-4)^\top\) sẽ làm \(f\) giảm. Nghiệm cực tiểu toàn cục của hàm này là \((2,-1)\), tại đó gradient bằng \(\boldsymbol{0}\) và \(f=0\).

### 1.2. Quy ước vector và ma trận

Trong các công thức dưới đây:

| Ký hiệu | Ý nghĩa | Kích thước thường gặp |
| --- | --- | --- |
| \(\boldsymbol{x}\) | Vector đầu vào | \(n\times 1\) |
| \(W\) | Ma trận trọng số | \(m\times n\) |
| \(\boldsymbol{b}\) | Vector độ lệch (*bias*) | \(m\times 1\) |
| \(\boldsymbol{z}=W\boldsymbol{x}+\boldsymbol{b}\) | Biến đổi affine | \(m\times 1\) |
| \(L\) | Hàm mất mát vô hướng | \(1\times 1\) |
| \(\nabla_W L\) | Ma trận đạo hàm theo từng phần tử của \(W\) | \(m\times n\) |

Việc ghi rõ kích thước giúp phát hiện sai lầm khi chuyển từ công thức vô hướng sang triển khai với tensor. Gradient theo ma trận \(W\) có cùng kích thước với \(W\).

## 2. Quy tắc dây chuyền: đạo hàm đi qua hàm hợp

### 2.1. Trường hợp một biến

Nếu \(y=g(x)\) và \(L=h(y)\), ta có:

\[
\boxed{\frac{dL}{dx}=\frac{dL}{dy}\frac{dy}{dx}.}
\]

Với ba phép biến đổi liên tiếp \(x\to z\to a\to L\):

\[
\frac{dL}{dx}=\frac{dL}{da}\frac{da}{dz}\frac{dz}{dx}.
\]

Mỗi thừa số là một **đạo hàm cục bộ**. Ta có thể tính kết quả từng phép ở lượt đi tới (*forward pass*), sau đó nhân các đạo hàm theo chiều ngược lại để biết đầu vào ảnh hưởng thế nào đến mất mát.

**Ví dụ một nơ-ron ReLU.** Đặt \(x=2\), \(w=0{,}5\), \(b=0\), giá trị đích \(t=3\):

\[
z=wx+b,\qquad a=\operatorname{ReLU}(z)=\max(0,z),
\qquad L=\tfrac12(a-t)^2.
\]

Lượt đi tới cho \(z=1\), \(a=1\), \(L=2\). Vì \(z>0\), đạo hàm của ReLU tại đây bằng \(1\). Lượt đi ngược:

\[
\frac{\partial L}{\partial a}=a-t=-2,\qquad
\frac{\partial a}{\partial z}=1,
\]

\[
\frac{\partial L}{\partial w}
=\underbrace{\frac{\partial L}{\partial a}}_{-2}
\underbrace{\frac{\partial a}{\partial z}}_{1}
\underbrace{\frac{\partial z}{\partial w}}_{x=2}=-4,
\qquad
\frac{\partial L}{\partial b}=(-2)(1)(1)=-2.
\]

Nếu cập nhật đồng thời \(w,b\) bằng gradient descent với tốc độ học \(\eta=0{,}1\), ta được \(w'=0{,}9\), \(b'=0{,}2\). Khi đó \(z'=2\), \(a'=2\) và \(L'=0{,}5\): mất mát giảm từ \(2\) xuống \(0{,}5\) sau **một bước**. Kết quả này minh họa phương pháp; với bước học quá lớn, mất mát có thể tăng.

**Một hoạt hóa khác.** Sigmoid \(\sigma(z)=1/(1+e^{-z})\) có đạo hàm \(\sigma'(z)=\sigma(z)[1-\sigma(z)]\). Khi \(a=\sigma(wx+b)\) và \(L=\tfrac12(a-t)^2\), công thức trở thành:

\[
\frac{\partial L}{\partial w}
=(a-t)\,a(1-a)\,x,
\qquad
\frac{\partial L}{\partial b}=(a-t)\,a(1-a).
\]

Các thừa số cho thấy đạo hàm có thể nhỏ khi sigmoid bị bão hòa gần \(0\) hoặc \(1\), ngay cả khi sai số dự đoán vẫn còn.

### 2.2. Hàm hợp nhiều biến và Jacobian

Cho \(\boldsymbol{u}=g(\boldsymbol{x})\in\mathbb{R}^m\), với \(\boldsymbol{x}\in\mathbb{R}^n\), và \(L=h(\boldsymbol{u})\in\mathbb{R}\). **Jacobian** của \(g\) là ma trận:

\[
J_g(\boldsymbol{x})=
\begin{bmatrix}
\partial u_1/\partial x_1 & \cdots & \partial u_1/\partial x_n\\
\vdots & \ddots & \vdots\\
\partial u_m/\partial x_1 & \cdots & \partial u_m/\partial x_n
\end{bmatrix}\in\mathbb{R}^{m\times n}.
\]

Quy tắc dây chuyền cho hàm vô hướng ở đầu ra là:

\[
\boxed{\nabla_{\boldsymbol{x}} L
=J_g(\boldsymbol{x})^\top\nabla_{\boldsymbol{u}}L.}
\]

Theo từng thành phần: (\displaystyle \frac{\partial L}{\partial x_j}
=\sum_{i=1}^{m}\frac{\partial L}{\partial u_i}\frac{\partial u_i}{\partial x_j}). **Phép cộng** là cần thiết khi một biến ảnh hưởng đến mất mát theo nhiều đường trong đồ thị tính toán.

Nếu \(\boldsymbol{v}=h(\boldsymbol{u})\) với \(h:\mathbb{R}^m\to\mathbb{R}^k\), Jacobian của hàm hợp được nhân theo thứ tự:

\[
J_{h\circ g}(\boldsymbol{x})=J_h(g(\boldsymbol{x}))\,J_g(\boldsymbol{x}),
\]

trong đó \(J_h\) có kích thước \(k\times m\) còn \(J_g\) có kích thước \(m\times n\). Không hoán đổi vị trí các ma trận: phép nhân ma trận nhìn chung không giao hoán.

### 2.3. Công thức trọng tâm cho lớp tuyến tính

Với \(\boldsymbol{z}=W\boldsymbol{x}+\boldsymbol{b}\) và một mất mát vô hướng phụ thuộc vào \(\boldsymbol{z}\), đặt \(\boldsymbol{\delta}=\nabla_{\boldsymbol{z}}L\in\mathbb{R}^m\). Ta suy ra:

\[
\boxed{\nabla_{\boldsymbol{x}}L=W^\top\boldsymbol{\delta},\qquad
\nabla_W L=\boldsymbol{\delta}\boldsymbol{x}^\top,\qquad
\nabla_{\boldsymbol{b}}L=\boldsymbol{\delta}.}
\]

Ở đây \(\boldsymbol{\delta}\boldsymbol{x}^\top\) là **tích ngoài**, kích thước \(m\times n\). Để kiểm chứng, với \(z_i=\sum_j W_{ij}x_j+b_i\), ta có \(\partial L/\partial W_{ij}=\delta_i x_j\) và \(\partial L/\partial x_j=\sum_i W_{ij}\delta_i\).

Ví dụ, nếu \(L=\tfrac12\lVert W\boldsymbol{x}+\boldsymbol{b}-\boldsymbol{t}\rVert_2^2\), thì \(\boldsymbol{\delta}=W\boldsymbol{x}+\boldsymbol{b}-\boldsymbol{t}\). Nhờ đó toàn bộ đạo hàm theo \(W\), \(\boldsymbol{b}\) và \(\boldsymbol{x}\) có thể tính bằng vài phép toán ma trận.

Khi thêm hoạt hóa theo phần tử \(\boldsymbol{a}=\phi(\boldsymbol{z})\), gradient đi qua hoạt hóa là:

\[
\nabla_{\boldsymbol{z}}L
=\nabla_{\boldsymbol{a}}L\odot\phi'(\boldsymbol{z}),
\]

với \(\odot\) là phép nhân từng phần tử. Công thức dùng Jacobian chéo của hoạt hóa theo phần tử, **không** áp dụng nguyên dạng cho các phép hoạt hóa ghép nhiều tọa độ như softmax.

## 3. Từ quy tắc dây chuyền đến lan truyền ngược

### 3.1. Đồ thị tính toán

Một mô hình có thể xem như đồ thị gồm các nút phép toán. Mỗi cạnh mô tả sự phụ thuộc; lượt đi tới tính giá trị nút, lượt đi ngược truyền đạo hàm của mất mát từ nút đầu ra về các nút đầu vào.

```mermaid
flowchart LR
    X[Đầu vào x] --> Z["z = wx + b"]
    W["Tham số w, b"] --> Z
    Z --> A["a = ReLU(z)"]
    A --> L["L = (a - t)² / 2"]
    T["Nhãn t"] --> L
```

Với đồ thị trên, ta tính lần lượt \(\partial L/\partial a\), \(\partial L/\partial z\), rồi \(\partial L/\partial w\) và \(\partial L/\partial b\). Nếu một biến \(q\) tách thành hai nhánh đóng góp vào \(L=L_1(q)+L_2(q)\), thì:

\[
\frac{\partial L}{\partial q}
=\frac{\partial L_1}{\partial q}
+\frac{\partial L_2}{\partial q}.
\]

Do đó **trọng số dùng chung** ở nhiều vị trí (chẳng hạn kernel tích chập, embedding được tái sử dụng hay tham số của mạng xử lý đồ thị) nhận tổng gradient từ mọi nơi sử dụng. Tương tự, với kết nối tắt \(\boldsymbol{y}=\boldsymbol{x}+F(\boldsymbol{x})\), gradient truyền ngược là:

\[
\nabla_{\boldsymbol{x}}L
=\left(I+J_F(\boldsymbol{x})\right)^\top\nabla_{\boldsymbol{y}}L,
\]

trong đó thành phần \(I\) tạo một đường truyền gradient trực tiếp qua phép cộng.

### 3.2. Công thức backpropagation cho mạng nhiều lớp

Xét mạng truyền thẳng gồm \(K\) lớp, với \(\boldsymbol{a}^{(0)}=\boldsymbol{x}\):

\[
\boldsymbol{z}^{(\ell)}=W^{(\ell)}\boldsymbol{a}^{(\ell-1)}+\boldsymbol{b}^{(\ell)},
\qquad
\boldsymbol{a}^{(\ell)}=\phi^{(\ell)}(\boldsymbol{z}^{(\ell)}),
\quad \ell=1,\ldots,K.
\]

Cho mất mát \(L=\ell(\boldsymbol{a}^{(K)},\boldsymbol{t})\). Định nghĩa tín hiệu lỗi tại lớp \(\ell\) là \(\boldsymbol{\delta}^{(\ell)}=\nabla_{\boldsymbol{z}^{(\ell)}}L\). Khi các hoạt hóa tác động riêng từng phần tử:

\[
\begin{aligned}
\boldsymbol{\delta}^{(K)}
&=\nabla_{\boldsymbol{a}^{(K)}}L\odot
(\phi^{(K)})'(\boldsymbol{z}^{(K)}),\\[3pt]
\boldsymbol{\delta}^{(\ell)}
&=\left(W^{(\ell+1)}\right)^\top
\boldsymbol{\delta}^{(\ell+1)}\odot
(\phi^{(\ell)})'(\boldsymbol{z}^{(\ell)}),
\quad \ell=K-1,\ldots,1,\\[3pt]
\nabla_{W^{(\ell)}}L
&=\boldsymbol{\delta}^{(\ell)}\left(\boldsymbol{a}^{(\ell-1)}\right)^\top,\\
\nabla_{\boldsymbol{b}^{(\ell)}}L
&=\boldsymbol{\delta}^{(\ell)}.
\end{aligned}
\]

Với lớp cuối **tuyến tính**, lấy \(\phi^{(K)}(z)=z\) nên đạo hàm hoạt hóa bằng \(1\). Nếu kết hợp **softmax và cross-entropy**, nên dùng đạo hàm gộp ổn định theo logits (mục 6), thay vì mặc định đạo hàm của softmax là đạo hàm theo từng phần tử.

Với mini-batch gồm \(B\) mẫu, gradient theo tham số dùng chung là trung bình các gradient từng mẫu nếu hàm mất mát được định nghĩa bằng **trung bình**: \(\nabla_W L_{\mathrm{batch}}=\frac1B\sum_{i=1}^{B}\nabla_W L_i\). Hãy kiểm tra quy ước `sum` hay `mean` của hàm mất mát khi đối chiếu công thức với thư viện.

### 3.3. Vì sao thường dùng lan truyền ngược?

Đối với một mất mát vô hướng và rất nhiều tham số, tính riêng đạo hàm theo từng trọng số bằng cách lặp lại phép tính tiến sẽ tốn kém. **Vi phân tự động chế độ ngược** (*reverse-mode automatic differentiation*) tái sử dụng các giá trị trung gian, thu được gradient theo toàn bộ tham số trong một lượt lan truyền ngược qua đồ thị. Đây là nền tảng của các lệnh như `loss.backward()` trong các framework học sâu. Vi phân tự động tính đạo hàm của **phép tính được biểu diễn trên đồ thị**; nó không tự bảo đảm mô hình, dữ liệu hay hàm mất mát đã được thiết kế đúng.

## 4. Tối ưu hàm nhiều biến: từ gradient đến nghiệm

### 4.1. Bài toán huấn luyện dưới dạng tối ưu

Ký hiệu \(\boldsymbol{\theta}\in\mathbb{R}^p\) gồm tất cả tham số có thể học của mạng \(f_{\boldsymbol{\theta}}\). Với tập dữ liệu \(N\) cặp \((\boldsymbol{x}_i,\boldsymbol{y}_i)\), một mục tiêu thường gặp là:

\[
\boxed{
J(\boldsymbol{\theta})=
\frac1N\sum_{i=1}^{N}
\ell\!\left(f_{\boldsymbol{\theta}}(\boldsymbol{x}_i),\boldsymbol{y}_i\right)
+\frac{\lambda}{2}\lVert\boldsymbol{\theta}\rVert_2^2.
}
\]

Thành phần thứ nhất đo sai số trung bình trên dữ liệu, thành phần thứ hai là ví dụ về **chuẩn hóa/phạt L2** để hạn chế độ lớn tham số; \(\lambda\ge 0\). Trong triển khai thực tế có thể chỉ phạt một phần tham số, chẳng hạn bỏ qua bias hoặc các tham số chuẩn hóa. Khi áp dụng L2 đúng như công thức, gradient là:

\[
\nabla J(\boldsymbol{\theta})
=\frac1N\sum_{i=1}^{N}\nabla_{\boldsymbol{\theta}}\ell_i
+\lambda\boldsymbol{\theta}.
\]

Quy tắc dây chuyền tính các \(\nabla_{\boldsymbol{\theta}}\ell_i\); thuật toán tối ưu quyết định cách sử dụng chúng để cập nhật \(\boldsymbol{\theta}\).

### 4.2. Điểm dừng và đạo hàm bậc hai

Một điểm \(\boldsymbol{\theta}^*\) thỏa \(\nabla J(\boldsymbol{\theta}^*)=\boldsymbol{0}\) được gọi là **điểm dừng** (nếu hàm khả vi). Điểm dừng chưa chắc là cực tiểu. **Hessian** tập hợp đạo hàm riêng bậc hai:

\[
H_J(\boldsymbol{\theta})=
\left[\frac{\partial^2 J}{\partial\theta_i\partial\theta_j}\right]_{i,j=1}^{p}.
\]

Khi \(J\) khả vi hai lần, khai triển Taylor bậc hai quanh \(\boldsymbol{\theta}\) là:

\[
J(\boldsymbol{\theta}+\boldsymbol{d})
\approx J(\boldsymbol{\theta})
+\nabla J(\boldsymbol{\theta})^\top\boldsymbol{d}
+\tfrac12\boldsymbol{d}^\top H_J(\boldsymbol{\theta})\boldsymbol{d}.
\]

Tại điểm dừng, nếu Hessian **xác định dương** thì đó là cực tiểu địa phương nghiêm ngặt; nếu **xác định âm** thì là cực đại địa phương nghiêm ngặt; nếu Hessian có cả trị riêng dương và âm thì là điểm yên ngựa. Hessian bán xác định dương hoặc có trị riêng bằng không **chưa đủ** để kết luận chỉ từ phép thử bậc hai.

**Ví dụ điểm yên ngựa:** \(J(u,v)=u^2-v^2\) có \(\nabla J(0,0)=\boldsymbol{0}\), nhưng \(H_J=\operatorname{diag}(2,-2)\). Đi từ gốc theo trục \(u\) làm hàm tăng, theo trục \(v\) làm hàm giảm. Vì vậy quy tắc “gradient bằng 0 là tìm xong cực tiểu” là sai.

Nếu mục tiêu **lồi** và khả vi trên miền lồi không ràng buộc, một điểm có gradient bằng 0 là nghiệm tối ưu toàn cục. Hàm mất mát của mạng sâu nhìn chung không lồi theo toàn bộ trọng số; quá trình huấn luyện thường hướng tới nghiệm có mất mát đủ tốt thay vì bảo đảm cực tiểu toàn cục.

### 4.3. Gradient descent

Thuật toán **hạ gradient** cập nhật:

\[
\boxed{\boldsymbol{\theta}_{t+1}
=\boldsymbol{\theta}_t-\eta_t\nabla J(\boldsymbol{\theta}_t),}
\]

trong đó \(\eta_t>0\) là **tốc độ học** (*learning rate*). Theo Taylor bậc nhất:

\[
J(\boldsymbol{\theta}-\eta\nabla J)
\approx J(\boldsymbol{\theta})-\eta\lVert\nabla J\rVert_2^2.
\]

Đó là lý do đối gradient có thể làm giảm mục tiêu tại chỗ. Với một hàm có gradient \(L_g\)-Lipschitz, bước hạ gradient đầy đủ \(0<\eta<2/L_g\) cho bảo đảm không tăng giá trị hàm theo bất đẳng thức độ trơn; điều kiện này không tự bảo đảm hội tụ tới cực tiểu toàn cục của mạng sâu. Trong thực tế, chọn tốc độ học còn phụ thuộc dữ liệu, chuẩn hóa, kích thước batch và thuật toán tối ưu.

## 5. Ví dụ hoàn chỉnh: tối ưu hồi quy tuyến tính hai tham số

Xét mô hình \(\hat y=wx+b\) với hai quan sát:

| Mẫu | \(x_i\) | \(y_i\) |
| --- | ---: | ---: |
| 1 | 1 | 2 |
| 2 | 2 | 3 |

Đặt mất mát bình phương trung bình với hệ số \(\tfrac12\):

\[
J(w,b)=\frac{1}{2N}\sum_{i=1}^{N}(wx_i+b-y_i)^2,\qquad N=2.
\]

Đặt \(e_i=wx_i+b-y_i\). Dùng quy tắc dây chuyền:

\[
\frac{\partial J}{\partial w}=\frac1N\sum_{i=1}^{N}e_i x_i,
\qquad
\frac{\partial J}{\partial b}=\frac1N\sum_{i=1}^{N}e_i.
\]

Khởi tạo \(w_0=b_0=0\), ta có \(e_1=-2\), \(e_2=-3\), do đó:

\[
J(0,0)=\tfrac14(4+9)=3{,}25,
\quad
\frac{\partial J}{\partial w}=\tfrac12[-2\cdot1+(-3)\cdot2]=-4,
\quad
\frac{\partial J}{\partial b}=\tfrac12(-2-3)=-2{,}5.
\]

Với \(\eta=0{,}1\), bước cập nhật **đồng thời** cho:

\[
w_1=0-0{,}1(-4)=0{,}4,\qquad
b_1=0-0{,}1(-2{,}5)=0{,}25.
\]

Dự đoán mới lần lượt là \(0{,}65\) và \(1{,}05\), nên:

\[
J(0{,}4;0{,}25)=\frac{(-1{,}35)^2+(-1{,}95)^2}{4}
=1{,}40625.
\]

Mất mát giảm từ \(3{,}25\) xuống \(1{,}40625\). Bộ tham số \((0{,}4;0{,}25)\) vẫn chưa phải nghiệm tốt nhất; ví dụ chỉ kiểm tra **một vòng** tính gradient và cập nhật. Với dữ liệu đã cho, đường thẳng đi qua cả hai điểm có \(w=1,b=1\) và mất mát bằng \(0\).

## 6. Các kỹ thuật tối ưu thường gặp trong học sâu

### 6.1. Full-batch, SGD và mini-batch

- **Full-batch gradient descent:** tính gradient trên toàn bộ \(N\) mẫu trước mỗi lần cập nhật; gradient đúng với mục tiêu thực nghiệm tại thời điểm đó nhưng mỗi bước có thể tốn tài nguyên.
- **Stochastic gradient descent (SGD) một mẫu:** dùng một mẫu ngẫu nhiên để ước lượng gradient; bước rẻ hơn nhưng biến động lớn.
- **Mini-batch SGD:** dùng \(B\) mẫu với \(1<B<N\); cân bằng giữa hiệu quả tính toán song song và độ nhiễu của gradient. Đây là lựa chọn phổ biến trong huấn luyện mạng nơ-ron.

Nếu lấy mẫu đều theo quy trình thích hợp, gradient mini-batch là một ước lượng của gradient dữ liệu toàn phần. Độ nhiễu có thể hỗ trợ việc di chuyển trong bề mặt mất mát phức tạp, đồng thời gây dao động và khó hội tụ nếu tốc độ học không phù hợp.

### 6.2. Momentum

Một dạng momentum dùng trung bình trượt của gradient \(\boldsymbol{g}_t\):

\[
\boldsymbol{v}_t=\beta\boldsymbol{v}_{t-1}+(1-\beta)\boldsymbol{g}_t,
\qquad
\boldsymbol{\theta}_{t+1}=\boldsymbol{\theta}_t-\eta\boldsymbol{v}_t,
\quad 0\le\beta<1.
\]

Momentum giúp tích lũy hướng di chuyển khi gradient có xu hướng nhất quán và giảm một phần dao động giữa các mini-batch. Các thư viện có thể dùng dạng momentum khác hệ số tỉ lệ, nên cần đối chiếu công thức trước khi so sánh siêu tham số giữa các triển khai.

### 6.3. Adam và AdamW

Adam theo dõi cả trung bình trượt bậc nhất \(\boldsymbol{m}_t\) lẫn bình phương gradient \(\boldsymbol{v}_t\):

\[
\begin{aligned}
\boldsymbol{m}_t&=\beta_1\boldsymbol{m}_{t-1}+(1-\beta_1)\boldsymbol{g}_t,\\
\boldsymbol{v}_t&=\beta_2\boldsymbol{v}_{t-1}+(1-\beta_2)(\boldsymbol{g}_t\odot\boldsymbol{g}_t),\\
\widehat{\boldsymbol{m}}_t&=\boldsymbol{m}_t/(1-\beta_1^t),\qquad
\widehat{\boldsymbol{v}}_t=\boldsymbol{v}_t/(1-\beta_2^t),\\
\boldsymbol{\theta}_{t+1}&=\boldsymbol{\theta}_t-
\eta\frac{\widehat{\boldsymbol{m}}_t}
{\sqrt{\widehat{\boldsymbol{v}}_t}+\varepsilon}.
\end{aligned}
\]

Phép chia và căn bậc hai đều theo phần tử, \(\varepsilon>0\) dùng để ổn định số học; các moment thường khởi tạo bằng \(0\). Adam thay đổi kích thước bước theo lịch sử gradient của mỗi tham số. **AdamW** thực hiện suy giảm trọng số (*weight decay*) tách khỏi bước gradient thích nghi; điều này khác với việc cộng trực tiếp \(\lambda\boldsymbol{\theta}\) vào gradient rồi đưa qua Adam. Không có bộ tối ưu nào luôn tốt nhất cho mọi tập dữ liệu, kiến trúc và ngân sách tính toán.

### 6.4. Ràng buộc, chuẩn hóa và quy mô tham số

Một số bài toán tối ưu có ràng buộc \(\boldsymbol{\theta}\in\mathcal{C}\), chẳng hạn tham số phải không âm. **Projected gradient descent** cập nhật \(\boldsymbol{\theta}_{t+1}=\Pi_{\mathcal{C}}(\boldsymbol{\theta}_t-\eta\nabla J)\), trong đó \(\Pi_{\mathcal{C}}\) là phép chiếu về miền cho phép. Với bài toán ràng buộc đẳng thức \(g(\boldsymbol{\theta})=0\), phương pháp nhân tử Lagrange xét điểm dừng của \(J+\lambda g\) cùng điều kiện \(g=0\), nhưng cần thêm điều kiện để xác định loại nghiệm. Trong học sâu, người ta cũng thường giải quyết một số ràng buộc bằng **tái tham số hóa**, ví dụ dùng hàm softplus để biểu diễn một đại lượng dương.

Việc chuẩn hóa đầu vào giúp các hướng gradient có quy mô dễ kiểm soát hơn. Một chiều đặc trưng lớn hơn chiều khác hàng nghìn lần có thể khiến cùng một tốc độ học tạo thay đổi quá mạnh theo một hướng và quá yếu theo hướng còn lại.

## 7. Điểm đặc biệt khi đạo hàm mạng nơ-ron

### 7.1. ReLU không khả vi tại 0

Hàm \(\operatorname{ReLU}(z)=\max(0,z)\) có đạo hàm \(0\) khi \(z<0\), \(1\) khi \(z>0\), nhưng không có đạo hàm cổ điển tại \(z=0\). Khi triển khai, hệ thống vi phân tự động chọn một quy ước đạo hàm dưới tại điểm gãy (thường là \(0\)). Các phép `max`, `abs` và một số toán tử chọn nhánh cũng có điểm không trơn. Do đó câu “backpropagation luôn là phép lấy đạo hàm cổ điển ở mọi điểm” là không chính xác.

### 7.2. Softmax kết hợp cross-entropy

Giả sử logits \(\boldsymbol{z}\in\mathbb{R}^{C}\), xác suất lớp \(k\) là:

\[
p_k=\frac{e^{z_k}}{\sum_{j=1}^{C}e^{z_j}},\qquad
L=-\sum_{k=1}^{C}y_k\log p_k,
\]

với \(\boldsymbol{y}\) là phân phối nhãn có \(y_k\ge0\) và \(\sum_k y_k=1\) (nhãn one-hot là trường hợp đặc biệt). Áp dụng quy tắc dây chuyền qua Jacobian của softmax sẽ rút gọn thành:

\[
\boxed{\frac{\partial L}{\partial z_k}=p_k-y_k.}
\]

Đây là gradient **theo logits cho một mẫu**, trước khi lấy trung bình mini-batch. Để ổn định số học, nên dùng hàm loss tính trực tiếp từ logits, áp dụng kỹ thuật `log-sum-exp` hoặc trừ \(\max_k z_k\) khi tính softmax, tránh tự lấy `log` từ xác suất bị làm tròn thành \(0\).

### 7.3. Gradient biến mất và gradient bùng nổ

Trong chuỗi nhiều lớp, gradient chứa tích của nhiều Jacobian. Nếu các trị đặc trưng của chúng thường co nhỏ, chuẩn gradient có thể **biến mất** (*vanishing gradient*); nếu liên tục khuếch đại, gradient có thể **bùng nổ** (*exploding gradient*). Vấn đề thường rõ khi mạng rất sâu hoặc xử lý chuỗi dài bằng phép lặp theo thời gian.

Những biện pháp thường dùng gồm khởi tạo trọng số phù hợp với hoạt hóa, kiến trúc có kết nối tắt, chuẩn hóa, lựa chọn hoạt hóa phù hợp, điều chỉnh tốc độ học và **gradient clipping** khi cần kiểm soát gradient lớn. Với clipping theo chuẩn Euclid ở ngưỡng \(c>0\):

\[
\widetilde{\boldsymbol{g}}=\boldsymbol{g}
\min\!\left(1,\frac{c}{\lVert\boldsymbol{g}\rVert_2}\right)
\quad (\boldsymbol{g}\ne\boldsymbol{0}),
\]

và giữ \(\widetilde{\boldsymbol{g}}=\boldsymbol{0}\) nếu gradient bằng không. Clipping hạn chế độ lớn của bước do gradient; nó không xử lý được mọi nguyên nhân khiến mô hình học kém.

### 7.4. Vi phân tự động, đạo hàm số và kiểm tra gradient

**Vi phân tự động** áp dụng quy tắc dây chuyền vào các toán tử trong chương trình. **Đạo hàm số** chỉ xấp xỉ sự thay đổi giá trị hàm khi dịch chuyển đầu vào, chẳng hạn sai phân trung tâm:

\[
\frac{\partial J}{\partial\theta_i}
\approx
\frac{J(\boldsymbol{\theta}+h\boldsymbol{e}_i)
-J(\boldsymbol{\theta}-h\boldsymbol{e}_i)}{2h}.
\]

Sai phân trung tâm thường hữu ích để **gradient check** trên mô hình nhỏ, nhưng phải đánh giá mục tiêu nhiều lần (theo từng chiều tham số) và chịu sai số làm tròn, sai số xấp xỉ. Không nên thay backpropagation bằng sai phân hữu hạn để huấn luyện mạng lớn.

Ví dụ Python/NumPy dưới đây kiểm tra gradient giải tích của bài hồi quy ở mục 5:

```python
import numpy as np

x = np.array([1.0, 2.0])
y = np.array([2.0, 3.0])

def objective(theta):
    w, b = theta
    error = w * x + b - y
    return 0.5 * np.mean(error ** 2)

def analytical_gradient(theta):
    w, b = theta
    error = w * x + b - y
    return np.array([np.mean(error * x), np.mean(error)])

def numerical_gradient(theta, h=1e-5):
    result = np.zeros_like(theta, dtype=float)
    for i in range(theta.size):
        direction = np.zeros_like(theta, dtype=float)
        direction[i] = h
        result[i] = (
            objective(theta + direction)
            - objective(theta - direction)
        ) / (2.0 * h)
    return result

theta = np.array([0.0, 0.0])
print(analytical_gradient(theta))  # [-4.  -2.5]
print(numerical_gradient(theta))   # xấp xỉ [-4.  -2.5]

learning_rate = 0.1
theta_next = theta - learning_rate * analytical_gradient(theta)
print(theta_next)           # [0.4  0.25]
print(objective(theta_next))  # 1.40625
```

Khi kiểm tra gradient, hãy dùng dữ liệu nhỏ, phép tính xác định (cố định ngẫu nhiên, tắt các hành vi ngẫu nhiên khi thích hợp), và so sánh với dung sai tính đến cả độ lớn gradient. Chọn \(h\) quá nhỏ sẽ làm tăng lỗi làm tròn; chọn \(h\) quá lớn làm tăng sai số xấp xỉ. Gần điểm không khả vi, so sánh sai phân trung tâm với đạo hàm dưới mà framework chọn có thể không khớp.

## 8. Ứng dụng cùng một nguyên lý trên các loại dữ liệu

| Kiểu dữ liệu | Phép biến đổi điển hình | Cách quy tắc dây chuyền xuất hiện |
| --- | --- | --- |
| Ảnh | Tích chập, ReLU, pooling | Gradient đi qua lớp lọc, hoạt hóa; kernel dùng chung nhận tổng đóng góp từ nhiều vị trí ảnh. |
| Âm thanh | Biến đổi đặc trưng, CNN hoặc mô hình chuỗi | Gradient từ lỗi nhận dạng hoặc tái tạo đi ngược qua các khối xử lý tín hiệu khả vi. |
| Văn bản | Embedding, attention, feed-forward | Gradient từ mất mát dự đoán token được truyền về projection, attention và các embedding được học. |
| Chuỗi thời gian | Mạng hồi quy hoặc attention theo thời điểm | Gradient qua các bước thời gian có thể là tích nhiều Jacobian, dễ gặp biến mất/bùng nổ. |
| Đồ thị | Message passing, cập nhật nút, pooling | Gradient đi qua việc tổng hợp thông tin từ các láng giềng, cộng góp theo cạnh và trọng số dùng chung. |

Những kiến trúc này có phép toán và cấu trúc phụ thuộc khác nhau, nhưng cùng dựa trên mô thức: **forward để tính dự đoán và loss → backward để tính gradient → optimizer để cập nhật tham số → đánh giá lại**. Một gradient được tính chính xác chỉ cho biết cách giảm hàm mục tiêu đã viết; hiệu quả trên dữ liệu chưa thấy còn phụ thuộc cách tạo tập huấn luyện, kiểm định, lựa chọn loss và khả năng tổng quát hóa.

## 9. Lỗi thường gặp và cách tự kiểm tra

| Lỗi | Hệ quả | Cách kiểm tra |
| --- | --- | --- |
| Nhân Jacobian sai thứ tự hoặc thiếu chuyển vị | Sai chiều tensor hoặc gradient sai | Ghi kích thước từng biến trước khi biến đổi. |
| Quên cộng gradient tại nhánh hợp, trọng số dùng chung | Thiếu một phần ảnh hưởng đến loss | Kiểm tra mọi đường đi từ tham số đến đầu ra. |
| Nhầm `sum` với `mean` trong loss | Gradient lệch hệ số batch size | Đối chiếu quy ước reduction và gradient thủ công. |
| Tính lớp mới bằng tham số đã cập nhật một phần | Kết quả không còn là một bước gradient chuẩn đồng thời | Tính toàn bộ gradient ở cùng \(\boldsymbol{\theta}_t\), sau đó cập nhật. |
| Tốc độ học quá lớn | Loss tăng, dao động, hoặc tạo NaN | Thử giảm learning rate; theo dõi cả loss và chuẩn gradient. |
| Quá tin vào \(\nabla J=0\) | Ngộ nhận đã tìm được cực tiểu | Kiểm tra điều kiện bậc hai hoặc hành vi xung quanh điểm dừng. |
| Tự viết softmax + log thiếu ổn định | Tràn số hoặc \(\log 0\) | Dùng loss nhận logits và phép `log-sum-exp` ổn định. |
| Nhầm gradient nhỏ với mô hình đã học xong | Bỏ sót vùng bão hòa hoặc đường truyền gradient yếu | Theo dõi loss, metric và phân bố gradient qua các lớp. |

## 10. Bài tập thực hành và tự đối chiếu

Hãy tự tính trước khi xem phần đối chiếu. Mỗi bài sử dụng dữ liệu riêng, không cộng kết quả của các bài lại với nhau.

### Bài 1 — Gradient và điểm yên ngựa

Cho \(f(a,b)=a^2+3ab+b^2\). Tính \(\nabla f(1,2)\). Xét điểm dừng tại \((0,0)\) và phân loại bằng Hessian.

### Bài 2 — Quy tắc dây chuyền qua một phép affine

Đặt \(u=wx+b\), \(L=\tfrac12(u-y)^2\). Với \(w=1\), \(b=0\), \(x=3\), \(y=2\), hãy tính \(\partial L/\partial w\), \(\partial L/\partial b\), rồi cập nhật \(w,b\) với \(\eta=0{,}1\). Mất mát mới bằng bao nhiêu?

### Bài 3 — Gradient ma trận

Cho \(\boldsymbol{z}=W\boldsymbol{x}\), \(L=\tfrac12\lVert\boldsymbol{z}-\boldsymbol{t}\rVert_2^2\), với:

\[
W=\begin{bmatrix}1&0\\0&2\end{bmatrix},\qquad
\boldsymbol{x}=\begin{bmatrix}1\\2\end{bmatrix},\qquad
\boldsymbol{t}=\begin{bmatrix}0\\1\end{bmatrix}.
\]

Tính \(\nabla_{\boldsymbol{x}}L\) và \(\nabla_W L\). Kiểm tra kích thước mỗi kết quả.

### Bài 4 — Lý giải hiện tượng học sâu

Một mạng gồm nhiều lớp sigmoid cho gradient rất nhỏ tại các lớp đầu, dù loss còn cao. Dùng công thức backpropagation giải thích hai nguyên nhân có thể và đề xuất hai thay đổi đáng thử; nêu cách xác minh hiệu quả trên dữ liệu đánh giá.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** \(\nabla f(a,b)=(2a+3b,3a+2b)^\top\), nên \(\nabla f(1,2)=(8,7)^\top\). Hessian là \(H=\begin{bmatrix}2&3\\3&2\end{bmatrix}\), có hai trị riêng \(5\) và \(-1\), vì thế \((0,0)\) là điểm yên ngựa.

**Bài 2.** \(u=3\), \(u-y=1\), nên \(\partial L/\partial w=(u-y)x=3\), \(\partial L/\partial b=1\). Cập nhật đồng thời được \(w'=0{,}7\), \(b'=-0{,}1\); khi đó \(u'=0{,}7\cdot3-0{,}1=2\), \(L'=0\).

**Bài 3.** \(\boldsymbol{z}=(1,4)^\top\), \(\boldsymbol{\delta}=\boldsymbol{z}-\boldsymbol{t}=(1,3)^\top\). Do đó \(\nabla_{\boldsymbol{x}}L=W^\top\boldsymbol{\delta}=(1,6)^\top\in\mathbb{R}^{2\times1}\), còn \(\nabla_W L=\boldsymbol{\delta}\boldsymbol{x}^\top=\begin{bmatrix}1&2\\3&6\end{bmatrix}\in\mathbb{R}^{2\times2}\).

**Bài 4.** Đạo hàm sigmoid \(a(1-a)\) nhỏ ở vùng bão hòa, và tích nhiều Jacobian có thể co chuẩn gradient qua các lớp. Có thể thử thay hoạt hóa phù hợp (ví dụ ReLU ở lớp ẩn), khởi tạo trọng số hợp lý, bổ sung kết nối tắt hoặc chuẩn hóa. Theo dõi phân bố chuẩn gradient theo lớp, loss huấn luyện và metric trên tập kiểm định; xác nhận cải thiện qua các cấu hình được so sánh công bằng.

</details>

## 11. Ghi nhớ các công thức cốt lõi

| Tình huống | Công thức |
| --- | --- |
| Gradient hàm vô hướng | \(\nabla f=(\partial_1 f,\ldots,\partial_n f)^\top\) |
| Dây chuyền nhiều biến | \(\nabla_{\boldsymbol{x}}L=J_g(\boldsymbol{x})^\top\nabla_{g(\boldsymbol{x})}L\) |
| Lớp affine | \(\nabla_{\boldsymbol{x}}L=W^\top\boldsymbol{\delta}\), \(\nabla_W L=\boldsymbol{\delta}\boldsymbol{x}^\top\), \(\nabla_{\boldsymbol{b}}L=\boldsymbol{\delta}\) |
| Hoạt hóa theo phần tử | \(\boldsymbol{\delta}_z=\boldsymbol{\delta}_a\odot\phi'(\boldsymbol{z})\) |
| Cập nhật gradient descent | \(\boldsymbol{\theta}_{t+1}=\boldsymbol{\theta}_t-\eta_t\nabla J(\boldsymbol{\theta}_t)\) |
| Softmax + cross-entropy (một mẫu) | \(\nabla_{\boldsymbol{z}}L=\boldsymbol{p}-\boldsymbol{y}\) |

Sợi dây liên kết toàn bộ bài học là: **đạo hàm riêng mô tả độ nhạy từng biến; quy tắc dây chuyền gom các độ nhạy xuyên suốt mô hình; backpropagation tính chúng hiệu quả; thuật toán tối ưu dùng chúng để điều chỉnh tham số**. Khi đọc hoặc xây dựng một kiến trúc học sâu mới, hãy bắt đầu bằng việc xác định các phép biến đổi, kích thước tensor, hàm mất mát và đường truyền gradient tương ứng.
