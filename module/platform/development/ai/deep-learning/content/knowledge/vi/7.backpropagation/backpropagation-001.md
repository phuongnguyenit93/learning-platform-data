# Suy diễn gradient cho một neuron và mạng nhiều lớp

**Lan truyền ngược (backpropagation)** là cách tính gradient của hàm mất mát theo các tham số mạng nơ-ron bằng cách áp dụng **quy tắc dây chuyền** từ đầu ra về đầu vào. Thay vì tính lại toàn bộ đạo hàm theo từng tham số, phương pháp tái sử dụng các đạo hàm trung gian, nhờ đó có thể huấn luyện mạng với hàng nghìn đến hàng tỷ tham số.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, rồi so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Hiểu cách suy diễn gradient cho **một neuron** và **mạng nhiều lớp** là nền tảng để đọc công thức, kiểm tra triển khai autograd, chọn loss và phân tích vấn đề gradient không ổn định trong mọi nhóm mô hình đó.

Bài này tập trung vào đạo hàm và dòng gradient. Gradient descent, Adam, lịch learning rate và regularization là những quyết định tối ưu sử dụng gradient sau khi nó được tính.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Dùng quy tắc dây chuyền để suy ra gradient của một neuron với hàm kích hoạt và loss cụ thể.
2. Phân biệt **đạo hàm theo đầu ra**, **đạo hàm theo pre-activation** và **đạo hàm theo tham số**.
3. Tính gradient của sigmoid kết hợp binary cross-entropy và softmax kết hợp cross-entropy.
4. Suy ra phương trình backprop dạng vector–ma trận cho một mạng truyền thẳng nhiều lớp.
5. Tự tính forward và backward trên một ví dụ mạng hai lớp với giá trị số cụ thể.
6. Kiểm tra gradient thủ công bằng autograd và gradient số, hiểu giới hạn của phép kiểm tra.
7. Giải thích tích lũy gradient theo batch, theo bước thời gian và khi trọng số được dùng chung.
8. Chẩn đoán các vấn đề gradient biến mất, gradient bùng nổ, nhánh bị ngắt và chuẩn hóa loss sai.

## 2. Ký hiệu và quy tắc đạo hàm

### 2.1. Quy tắc dây chuyền vô hướng

Nếu \(u=g(x)\) và \(L=f(u)\), thì:

\[
\boxed{\frac{dL}{dx}=\frac{dL}{du}\frac{du}{dx}}.
\]

Với nhiều tầng phụ thuộc \(x\rightarrow u\rightarrow v\rightarrow L\):

\[
\frac{dL}{dx}
=\frac{dL}{dv}\frac{dv}{du}\frac{du}{dx}.
\]

Ví dụ \(u=2x+1\), \(L=u^2\):

\[
\frac{dL}{dx}=2u\cdot2=4(2x+1).
\]

Tại \(x=3\), \(u=7\) và \(dL/dx=28\). Điều quan trọng là **đạo hàm tại mỗi phép toán** rồi nhân theo đường đi từ loss ngược về biến cần tìm.

Khi một biến ảnh hưởng đến loss qua nhiều đường, đạo hàm nhận đóng góp của **mọi đường đi**. Ví dụ \(L=x^2+3x\):

\[
\frac{dL}{dx}=2x+3.
\]

Đây là cơ chế dẫn đến **cộng dồn gradient** ở các nhánh, skip connection và tham số được chia sẻ.

### 2.2. Ký hiệu cho một neuron

Xét neuron nhận vector đặc trưng \(x\in\mathbb R^d\), vector trọng số \(w\in\mathbb R^d\), bias \(b\in\mathbb R\) và nhãn đích \(y\):

\[
z=w^\top x+b=\sum_{j=1}^{d}w_jx_j+b,\qquad
a=\phi(z),\qquad
L=\ell(a,y).
\]

| Ký hiệu | Vai trò | Kích thước |
|---|---|---|
| \(x\) | Đầu vào | \(d\times1\) |
| \(w\) | Trọng số | \(d\times1\) |
| \(b\) | Bias | Vô hướng |
| \(z\) | Pre-activation, trước hàm kích hoạt | Vô hướng |
| \(a\) | Activation, giá trị neuron trả về | Vô hướng |
| \(y\) | Mục tiêu của bài toán | Vô hướng |
| \(L\) | Loss của mẫu | Vô hướng |

Ta dùng quy ước **gradient là vector cột** trong phần suy diễn nhiều lớp. Khi chuyển sang mã, cần kiểm tra quy ước chiều của tensor và cách thư viện lưu ma trận trọng số; một lớp Dense có thể lưu kernel theo thứ tự trục khác so với công thức.

### 2.3. Đồ thị tính toán

~~~mermaid
flowchart LR
    X["Đầu vào x"] --> Z["z = wᵀx + b"]
    W["Trọng số w"] --> Z
    B["Bias b"] --> Z
    Z --> A["a = φ(z)"]
    A --> L["L = ℓ(a, y)"]
    Y["Nhãn y"] --> L
    L -. "gradient ngược" .-> A
    A -. "gradient ngược" .-> Z
    Z -. "gradient theo w, b, x" .-> W
~~~

Chiều mũi tên thuận biểu diễn **forward pass**. Chiều nét đứt là logic tính gradient trong **backward pass**. Trọng số \(w,b\) cần gradient để tối ưu; đầu vào \(x\) cũng có thể cần gradient khi tính saliency, tối ưu embedding đầu vào hoặc huấn luyện đối kháng.

## 3. Suy diễn gradient tổng quát cho một neuron

Định nghĩa **tín hiệu lỗi tại pre-activation**:

\[
\delta=\frac{\partial L}{\partial z}.
\]

Áp dụng quy tắc dây chuyền:

\[
\boxed{\delta=
\frac{\partial L}{\partial a}\,\phi'(z)}.
\]

Vì \(z=\sum_jw_jx_j+b\):

\[
\frac{\partial z}{\partial w_j}=x_j,\qquad
\frac{\partial z}{\partial b}=1,\qquad
\frac{\partial z}{\partial x_j}=w_j.
\]

Suy ra:

\[
\boxed{\frac{\partial L}{\partial w_j}=\delta x_j},
\qquad
\boxed{\frac{\partial L}{\partial b}=\delta},
\qquad
\boxed{\frac{\partial L}{\partial x_j}=\delta w_j}.
\]

Dạng vector:

\[
\boxed{\nabla_wL=\delta x,\quad
\frac{\partial L}{\partial b}=\delta,\quad
\nabla_xL=\delta w}.
\]

Ba công thức mô tả đầy đủ backward của một neuron. Chúng tách bài toán thành hai bước:

1. Tính \(\delta\) theo **loss và activation**.
2. Nhân \(\delta\) với đầu vào hoặc trọng số để tạo gradient tương ứng.

Lưu ý rằng \(x_j\) xuất hiện trực tiếp trong gradient theo \(w_j\): đặc trưng có độ lớn lớn hơn có thể tạo thành phần gradient lớn hơn nếu các yếu tố khác giống nhau. Đó là một lý do nên cân nhắc chuẩn hóa đặc trưng trong huấn luyện.

### 3.1. Ví dụ đơn giản với activation tuyến tính và bình phương sai số

Giả sử:

\[
x=3,\qquad w=2,\qquad b=-1,\qquad y=1,
\]

neuron tuyến tính có \(a=z=wx+b=5\), và loss:

\[
L=\frac12(a-y)^2.
\]

Forward:

\[
L=\frac12(5-1)^2=8.
\]

Backward:

\[
\frac{\partial L}{\partial a}=a-y=4,\qquad
\frac{\partial a}{\partial z}=1,\qquad
\delta=4.
\]

Do đó:

\[
\frac{\partial L}{\partial w}=4\cdot3=12,\quad
\frac{\partial L}{\partial b}=4,\quad
\frac{\partial L}{\partial x}=4\cdot2=8.
\]

Nếu dùng gradient descent với learning rate \(\eta=0{,}1\):

\[
w_{\text{new}}=w-\eta\,\frac{\partial L}{\partial w}
=2-0{,}1\cdot12=0{,}8,
\]

\[
b_{\text{new}}=b-\eta\,\frac{\partial L}{\partial b}
=-1-0{,}1\cdot4=-1{,}4.
\]

Với đúng ví dụ này, \(a_{\text{new}}=0{,}8\cdot3-1{,}4=1\) và loss mới bằng 0. **Đây là trường hợp số học được chọn minh họa**, không phải cam kết rằng một bước gradient descent luôn đạt loss bằng 0.

## 4. Đạo hàm của các hàm kích hoạt thường gặp

Tín hiệu \(\delta=(\partial L/\partial a)\phi'(z)\) chịu ảnh hưởng trực tiếp của \(\phi'(z)\).

| Activation | Công thức | Đạo hàm theo \(z\) | Điều cần chú ý |
|---|---|---|---|
| Tuyến tính | \(\phi(z)=z\) | \(1\) | Không tạo phi tuyến. |
| Sigmoid | \(\sigma(z)=1/(1+e^{-z})\) | \(\sigma(z)(1-\sigma(z))\) | Đạo hàm rất nhỏ khi \(|z|\) lớn. |
| Tanh | \(\tanh(z)\) | \(1-\tanh^2(z)\) | Có thể bão hòa ở hai đầu. |
| ReLU | \(\max(0,z)\) | \(1\) nếu \(z>0\), \(0\) nếu \(z<0\) | Không khả vi theo nghĩa thông thường tại \(z=0\); framework chọn quy ước đạo hàm phụ. |
| Leaky ReLU | \(\max(\alpha z,z)\), \(0<\alpha<1\) | \(1\) nếu \(z>0\), \(\alpha\) nếu \(z<0\) | Cho gradient khác 0 ở nhánh âm, trừ một số điểm biên. |

Tại \(z=0\), ReLU có góc gãy. Các framework autodiff chọn một giá trị cho **subgradient**; trong PyTorch, giá trị được dùng tại đó là 0. Với ví dụ tính tay tránh điểm biên để không phải chọn quy ước.

### 4.1. Vì sao sigmoid có thể làm gradient nhỏ?

Ta có:

\[
\sigma'(z)=\sigma(z)(1-\sigma(z))\le\frac14.
\]

Khi \(z\) rất dương, \(\sigma(z)\) gần 1; khi rất âm, \(\sigma(z)\) gần 0. Trong cả hai trường hợp, \(\sigma'(z)\) gần 0. Nếu nhiều lớp nối tiếp, các đạo hàm nhỏ có thể được nhân liên tiếp, làm giảm tín hiệu gradient gửi về lớp đầu.

Đây là một nguyên nhân của **vanishing gradient**, nhưng không phải nguyên nhân duy nhất. Chuẩn của ma trận trọng số, chuẩn hóa, hàm mất mát, chiều sâu và cấu trúc mạng cũng ảnh hưởng.

### 4.2. ReLU không phải phương thuốc tuyệt đối

Ở phần dương, đạo hàm ReLU bằng 1 nên tránh nhân lặp một đạo hàm activation nhỏ hơn 1. Tuy nhiên:

- Với \(z<0\), ReLU có đạo hàm bằng 0, neuron có thể không nhận được gradient trên các mẫu đó.
- Gradient vẫn đi qua các ma trận trọng số; chúng có thể làm chuẩn gradient tăng hoặc giảm.
- Mạng sâu vẫn cần khởi tạo và thiết kế tối ưu phù hợp.

Các kiến trúc hiện đại dùng kết hợp activation, chuẩn hóa, residual connection, initialization và lựa chọn optimizer để quản lý dòng gradient.

## 5. Một neuron sigmoid với binary cross-entropy

Bài toán phân loại nhị phân thường dùng sigmoid để đổi logit \(z\) thành xác suất \(p\):

\[
p=\sigma(z)=\frac{1}{1+e^{-z}},\qquad y\in\{0,1\}.
\]

Với một mẫu, **binary cross-entropy** (BCE) là:

\[
L=-y\log p-(1-y)\log(1-p).
\]

Đầu tiên tính đạo hàm theo \(p\):

\[
\frac{\partial L}{\partial p}
=-\frac{y}{p}+\frac{1-y}{1-p}.
\]

Sigmoid có:

\[
\frac{\partial p}{\partial z}=p(1-p).
\]

Theo quy tắc dây chuyền:

\[
\begin{aligned}
\frac{\partial L}{\partial z}
&=\left(-\frac{y}{p}+\frac{1-y}{1-p}\right)p(1-p)\\
&=-y(1-p)+(1-y)p\\
&=p-y.
\end{aligned}
\]

Do đó:

\[
\boxed{\delta=p-y},
\quad
\boxed{\nabla_wL=(p-y)x},
\quad
\boxed{\frac{\partial L}{\partial b}=p-y}.
\]

Đây là kết quả đặc biệt quan trọng: khi **sigmoid đi cùng BCE**, đạo hàm theo logit rút gọn thành **dự đoán trừ nhãn**. Không cần nhân thêm \(p(1-p)\) một lần nữa; nhân thêm sẽ cho gradient sai.

Nếu \(p=0{,}8\) và \(y=1\), \(\delta=-0{,}2\): hướng gradient âm theo logit, nên gradient descent có xu hướng **tăng** logit dự đoán lớp 1. Nếu \(p=0{,}8\) nhưng \(y=0\), \(\delta=0{,}8\), bước tối ưu có xu hướng giảm logit.

### 5.1. Khác với sigmoid dùng MSE

Nếu thay loss bằng:

\[
L_{\mathrm{MSE}}=\frac12(p-y)^2,
\]

thì:

\[
\frac{\partial L_{\mathrm{MSE}}}{\partial z}
=(p-y)p(1-p).
\]

Hệ số \(p(1-p)\) có thể làm gradient rất nhỏ khi sigmoid bão hòa. Vì vậy phải suy diễn đồng thời từ **activation và loss**, không thể lấy công thức gradient của BCE rồi sử dụng cho MSE.

### 5.2. Tính BCE ổn định số

Tính sigmoid rồi lấy log theo cách ngây thơ có thể mất ổn định khi logit rất lớn về trị tuyệt đối. Công thức theo **logit trực tiếp** là:

\[
\boxed{L(z,y)=\max(z,0)-zy+\log(1+e^{-|z|})}.
\]

Biểu thức này tương đương BCE khi \(p=\sigma(z)\), nhưng được tổ chức để tính ổn định hơn. Trong PyTorch, dùng BinaryCrossEntropyWithLogitsLoss hoặc BCEWithLogitsLoss; với TensorFlow/Keras, cấu hình binary cross-entropy **from_logits=True** nếu output là logit.

## 6. Backpropagation cho mạng nhiều lớp

### 6.1. Forward dạng vector–ma trận

Xét mạng truyền thẳng có \(L\) lớp chứa tham số. Đặt:

\[
a^{(0)}=x,
\]

\[
\boxed{
z^{(\ell)}=W^{(\ell)}a^{(\ell-1)}+b^{(\ell)},
\qquad
a^{(\ell)}=\phi^{(\ell)}(z^{(\ell)})
}
\]

với \(\ell=1,\ldots,L\). Giả sử:

- Lớp \(\ell-1\) có \(n_{\ell-1}\) neuron.
- Lớp \(\ell\) có \(n_\ell\) neuron.
- \(W^{(\ell)}\in\mathbb R^{n_\ell\times n_{\ell-1}}\).
- \(b^{(\ell)},z^{(\ell)},a^{(\ell)}\in\mathbb R^{n_\ell}\).

Ví dụ mạng đầu vào 4 chiều, hidden 3 neuron, đầu ra 2 neuron:

\[
W^{(1)}\in\mathbb R^{3\times4},\quad
W^{(2)}\in\mathbb R^{2\times3}.
\]

Kiểm tra shape là bước quan trọng: phép tính gradient theo ma trận phải có cùng shape với ma trận tham số cần cập nhật.

~~~mermaid
flowchart LR
    X["a⁽⁰⁾ = x"] --> Z1["z⁽¹⁾ = W⁽¹⁾x + b⁽¹⁾"]
    Z1 --> A1["a⁽¹⁾ = φ⁽¹⁾(z⁽¹⁾)"]
    A1 --> Z2["z⁽²⁾ = W⁽²⁾a⁽¹⁾ + b⁽²⁾"]
    Z2 --> A2["a⁽²⁾ = φ⁽²⁾(z⁽²⁾)"]
    A2 --> LOSS["Loss L"]
    LOSS -. "δ⁽²⁾" .-> Z2
    Z2 -. "(W⁽²⁾)ᵀδ⁽²⁾" .-> Z1
~~~

### 6.2. Tại lớp đầu ra

Định nghĩa vector **delta**:

\[
\delta^{(\ell)}=\frac{\partial L}{\partial z^{(\ell)}}.
\]

Ở lớp đầu ra, theo quy tắc dây chuyền:

\[
\boxed{
\delta^{(L)}
=\nabla_{a^{(L)}}L\odot
{\phi^{(L)}}'(z^{(L)})
}.
\]

Ở đây \(\odot\) là nhân từng phần tử. Công thức này giả sử activation của lớp đầu ra tác động từng phần tử. Với **softmax**, các đầu ra liên kết với nhau; phải dùng Jacobian hoặc công thức rút gọn của softmax với cross-entropy ở phần 8.

Nếu bài toán là một logit sigmoid kết hợp BCE, có ngay:

\[
\delta^{(L)}=p-y.
\]

### 6.3. Tại một lớp ẩn

Một neuron trong lớp \(\ell\) ảnh hưởng đến **tất cả neuron nhận đầu vào từ nó** ở lớp \(\ell+1\). Vì vậy phải cộng các nhánh đạo hàm đi tới lớp sau.

Xét phần tử thứ \(i\) của lớp \(\ell\):

\[
\frac{\partial L}{\partial a_i^{(\ell)}}
=\sum_{k=1}^{n_{\ell+1}}
\frac{\partial L}{\partial z_k^{(\ell+1)}}
\frac{\partial z_k^{(\ell+1)}}{\partial a_i^{(\ell)}}.
\]

Vì:

\[
\frac{\partial z_k^{(\ell+1)}}{\partial a_i^{(\ell)}}
=W_{ki}^{(\ell+1)},
\]

nên:

\[
\frac{\partial L}{\partial a_i^{(\ell)}}
=\sum_k W_{ki}^{(\ell+1)}\delta_k^{(\ell+1)}.
\]

Nhân thêm đạo hàm activation ở lớp đang xét:

\[
\boxed{
\delta^{(\ell)}
=\big((W^{(\ell+1)})^\top
\delta^{(\ell+1)}\big)
\odot{\phi^{(\ell)}}'(z^{(\ell)})
}.
\]

Đây là **phương trình truy hồi của backpropagation**. Delta của lớp trước được suy ra từ delta của lớp sau, ma trận trọng số và đạo hàm kích hoạt của lớp trước.

### 6.4. Gradient theo tham số của mỗi lớp

Vì:

\[
z_i^{(\ell)}
=\sum_jW_{ij}^{(\ell)}a_j^{(\ell-1)}+b_i^{(\ell)},
\]

ta có:

\[
\frac{\partial L}{\partial W_{ij}^{(\ell)}}
=\delta_i^{(\ell)}a_j^{(\ell-1)},
\qquad
\frac{\partial L}{\partial b_i^{(\ell)}}
=\delta_i^{(\ell)}.
\]

Viết dạng ma trận:

\[
\boxed{
\nabla_{W^{(\ell)}}L
=\delta^{(\ell)}(a^{(\ell-1)})^\top
}
\]

và:

\[
\boxed{\nabla_{b^{(\ell)}}L=\delta^{(\ell)}}.
\]

Kiểm tra chiều:

\[
(n_\ell\times1)(1\times n_{\ell-1})
=n_\ell\times n_{\ell-1}.
\]

Để tính gradient theo đầu vào của mạng:

\[
\boxed{\nabla_xL=(W^{(1)})^\top\delta^{(1)}}.
\]

### 6.5. Thuật toán forward và backward tổng quát

~~~text
Đầu vào: x, y, các bộ trọng số W[l], bias b[l]

Forward:
    a[0] = x
    for l = 1..L:
        z[l] = W[l] @ a[l-1] + b[l]
        a[l] = activation[l](z[l])
    loss = loss_fn(a[L], y)

Backward:
    delta[L] = đạo hàm loss theo z[L]
    for l = L..1:
        dW[l] = outer(delta[l], a[l-1])
        db[l] = delta[l]
        if l > 1:
            delta[l-1] = (W[l].T @ delta[l])
                         * activation_prime[l-1](z[l-1])

Sau backward:
    optimizer dùng dW, db để cập nhật tham số.
~~~

Trong một framework, autograd thực hiện cùng ý tưởng bằng các quy tắc đạo hàm cho **mỗi phép toán** trong đồ thị, nên không yêu cầu người dùng viết tay vòng delta cho mọi kiểu kiến trúc.

## 7. Ví dụ số đầy đủ: mạng hai lớp với ReLU và BCE

Xét mạng gồm hai đầu vào, hai neuron ẩn ReLU và một neuron đầu ra sigmoid. Chúng ta tính **một mẫu** và dùng binary cross-entropy; nhãn thật \(y=1\).

### 7.1. Dữ kiện

\[
x=\begin{bmatrix}1\\2\end{bmatrix},\quad
W^{(1)}=
\begin{bmatrix}
0{,}5&-0{,}4\\
0{,}3&0{,}2
\end{bmatrix},\quad
b^{(1)}=
\begin{bmatrix}
0{,}1\\-0{,}1
\end{bmatrix}.
\]

Activation lớp ẩn: \(\phi(z)=\operatorname{ReLU}(z)\).

\[
W^{(2)}=\begin{bmatrix}0{,}7&-0{,}5\end{bmatrix},
\qquad b^{(2)}=0{,}2.
\]

Đầu ra:

\[
z^{(2)}=W^{(2)}a^{(1)}+b^{(2)},\qquad
p=\sigma(z^{(2)}),\qquad
L=-\log p
\]

vì \(y=1\).

### 7.2. Forward qua lớp ẩn

\[
z^{(1)}=W^{(1)}x+b^{(1)}
=
\begin{bmatrix}
0{,}5(1)-0{,}4(2)+0{,}1\\
0{,}3(1)+0{,}2(2)-0{,}1
\end{bmatrix}
=
\begin{bmatrix}
-0{,}2\\0{,}6
\end{bmatrix}.
\]

Do dùng ReLU:

\[
a^{(1)}=
\begin{bmatrix}
\max(0,-0{,}2)\\
\max(0,0{,}6)
\end{bmatrix}
=
\begin{bmatrix}
0\\0{,}6
\end{bmatrix}.
\]

### 7.3. Forward qua lớp đầu ra

\[
z^{(2)}
=0{,}7(0)-0{,}5(0{,}6)+0{,}2
=-0{,}1.
\]

\[
p=\sigma(-0{,}1)\approx0{,}4750208.
\]

\[
L=-\ln(0{,}4750208)\approx0{,}7443967.
\]

Kết quả xác suất dưới 0,5 khiến mô hình chưa dự đoán đúng nhãn nếu dùng ngưỡng 0,5, nhưng mục đích ở đây là **kiểm tra gradient của loss**, không đánh giá khả năng tổng quát.

### 7.4. Backward ở lớp đầu ra

Với BCE trên sigmoid:

\[
\delta^{(2)}=p-y
=0{,}4750208-1
\approx-0{,}5249792.
\]

Gradient theo ma trận trọng số đầu ra:

\[
\nabla_{W^{(2)}}L
=\delta^{(2)}(a^{(1)})^\top
=
-0{,}5249792
\begin{bmatrix}
0&0{,}6
\end{bmatrix}
\approx
\begin{bmatrix}
0&-0{,}3149875
\end{bmatrix}.
\]

Gradient bias:

\[
\nabla_{b^{(2)}}L
=\delta^{(2)}
\approx-0{,}5249792.
\]

Trọng số nối từ neuron ẩn thứ nhất nhận gradient bằng 0 **ở mẫu này** vì activation của neuron đó bằng 0.

### 7.5. Backward về lớp ẩn

Trước tiên truyền tín hiệu từ lớp đầu ra về activation ẩn:

\[
(W^{(2)})^\top\delta^{(2)}
=
\begin{bmatrix}0{,}7\\-0{,}5\end{bmatrix}
(-0{,}5249792)
\approx
\begin{bmatrix}
-0{,}3674854\\
0{,}2624896
\end{bmatrix}.
\]

Vì \(z^{(1)}=(-0{,}2,\;0{,}6)\), đạo hàm ReLU theo từng phần tử là:

\[
{\phi^{(1)}}'(z^{(1)})=
\begin{bmatrix}0\\1\end{bmatrix}.
\]

Do đó:

\[
\delta^{(1)}
=
\begin{bmatrix}
-0{,}3674854\\0{,}2624896
\end{bmatrix}
\odot
\begin{bmatrix}0\\1\end{bmatrix}
=
\begin{bmatrix}
0\\0{,}2624896
\end{bmatrix}.
\]

Gradient ma trận trọng số lớp ẩn:

\[
\begin{aligned}
\nabla_{W^{(1)}}L
&=\delta^{(1)}x^\top\\
&=
\begin{bmatrix}0\\0{,}2624896\end{bmatrix}
\begin{bmatrix}1&2\end{bmatrix}\\
&\approx
\begin{bmatrix}
0&0\\
0{,}2624896&0{,}5249792
\end{bmatrix}.
\end{aligned}
\]

Gradient bias lớp ẩn:

\[
\nabla_{b^{(1)}}L=
\begin{bmatrix}0\\0{,}2624896\end{bmatrix}.
\]

Nếu muốn đạo hàm theo đầu vào:

\[
\nabla_xL=(W^{(1)})^\top\delta^{(1)}
\approx
\begin{bmatrix}
0{,}0787469\\0{,}0524979
\end{bmatrix}.
\]

### 7.6. Bảng kết quả đối chiếu

| Đại lượng | Giá trị xấp xỉ |
|---|---|
| Pre-activation lớp ẩn \(z^{(1)}\) | \([-0{,}2;\ 0{,}6]\) |
| Activation lớp ẩn \(a^{(1)}\) | \([0;\ 0{,}6]\) |
| Logit đầu ra \(z^{(2)}\) | \(-0{,}1\) |
| Xác suất \(p\) | \(0{,}4750208\) |
| BCE loss \(L\) | \(0{,}7443967\) |
| Delta lớp đầu ra \(\delta^{(2)}\) | \(-0{,}5249792\) |
| \(\nabla_{W^{(2)}}L\) | \([0;\ -0{,}3149875]\) |
| \(\nabla_{b^{(2)}}L\) | \(-0{,}5249792\) |
| Delta lớp ẩn \(\delta^{(1)}\) | \([0;\ 0{,}2624896]\) |
| \(\nabla_{W^{(1)}}L\) | \([[0,0];\ [0{,}2624896,0{,}5249792]]\) |
| \(\nabla_{b^{(1)}}L\) | \([0;\ 0{,}2624896]\) |

Đối với mẫu này, neuron ẩn thứ nhất bị ReLU tắt nên hàng đầu của gradient \(W^{(1)}\) bằng 0. Điều này không có nghĩa neuron đó **không bao giờ học**: với mẫu khác có pre-activation dương, nó có thể nhận gradient.

## 8. Softmax kết hợp cross-entropy cho nhiều lớp

Nhiều mạng nhận dạng ảnh, phân loại văn bản, phân loại nút đồ thị hoặc dự đoán token dùng \(K\) logit \(z_1,\ldots,z_K\). Softmax chuyển chúng thành xác suất:

\[
p_i=\frac{e^{z_i}}{\sum_{j=1}^{K}e^{z_j}}.
\]

Giả sử nhãn đúng được mã hóa one-hot, ký hiệu \(y_i\in\{0,1\}\), \(\sum_i y_i=1\). Cross-entropy của một mẫu:

\[
L=-\sum_{i=1}^{K}y_i\log p_i.
\]

### 8.1. Suy diễn đạo hàm softmax

Vì softmax chuẩn hóa trên mọi lớp, thay đổi một logit có thể ảnh hưởng đến **tất cả** xác suất. Jacobian của nó là:

\[
\boxed{
\frac{\partial p_i}{\partial z_j}
=p_i(\mathbf{1}[i=j]-p_j)
}.
\]

Để đạo hàm loss theo \(z_j\):

\[
\begin{aligned}
\frac{\partial L}{\partial z_j}
&=-\sum_i\frac{y_i}{p_i}
\frac{\partial p_i}{\partial z_j}\\
&=-\sum_i y_i(\mathbf{1}[i=j]-p_j)\\
&=-y_j+p_j\sum_i y_i\\
&=p_j-y_j.
\end{aligned}
\]

Do đó:

\[
\boxed{\delta^{(L)}=p-y}.
\]

Nếu đầu ra lớp cuối là một affine transform \(z=Wa+b\), gradient nhận được:

\[
\boxed{\nabla_WL=(p-y)a^\top},
\qquad
\boxed{\nabla_bL=p-y}.
\]

Kết quả có hình thức tương tự BCE-sigmoid, nhưng các xác suất softmax **phụ thuộc nhau**. Không nên coi \(K\) logit softmax là \(K\) bài toán sigmoid nhị phân độc lập.

### 8.2. Ví dụ ba lớp

Giả sử logits là \(z=[2,1,0]\), nhãn đúng thuộc lớp đầu, \(y=[1,0,0]\). Ta có:

\[
p\approx[0{,}66524,\;0{,}24473,\;0{,}09003].
\]

\[
L=-\log(0{,}66524)\approx0{,}40761.
\]

Và:

\[
\frac{\partial L}{\partial z}
=p-y
\approx[-0{,}33476,\;0{,}24473,\;0{,}09003].
\]

Tổng các thành phần gradient theo logit bằng 0. Điều này phù hợp với tính chất: cộng cùng một hằng số vào tất cả logit không đổi xác suất softmax.

### 8.3. Chọn loss theo đầu ra

| Loại nhiệm vụ | Đầu ra thường dùng | Gradient tại logit trong trường hợp chuẩn |
|---|---|---|
| Nhị phân, một nhãn 0/1 | Một logit + BCE with logits | \(p-y\) |
| Một trong \(K\) lớp | \(K\) logits + softmax cross-entropy | \(p-y\) |
| Đa nhãn độc lập tương đối | \(K\) logits + BCE từng lớp | \(p_i-y_i\) cho mỗi lớp, nhân hệ số reduction phù hợp |
| Hồi quy tuyến tính, \(L=\frac12(a-y)^2\) | Đầu ra tuyến tính | \(a-y\) |
| Hồi quy MSE chuẩn \(L=(a-y)^2\) | Đầu ra tuyến tính | \(2(a-y)\) |

**Cảnh báo về hệ số:** Nhiều thư viện định nghĩa MSE theo trung bình các phần tử và BCE theo trung bình batch. Tín hiệu \(\delta\) có thể cần nhân \(1/N\), \(1/K\) hoặc các trọng số khác tùy **reduction**, **sample_weight**, mask và nhãn. Công thức \(p-y\) ở trên giả định **loss của một mẫu**, chưa nhân hệ số giảm trung bình.

## 9. Backpropagation trên mini-batch

Khi huấn luyện, gradient thường được tính cho một batch \(B\) gồm \(m\) mẫu. Với loss trung bình:

\[
L_B(\theta)=\frac1m\sum_{s=1}^{m}\ell_s(\theta).
\]

Từ tính tuyến tính của đạo hàm:

\[
\boxed{\nabla_\theta L_B=
\frac1m\sum_{s=1}^{m}\nabla_\theta\ell_s}.
\]

Mỗi ví dụ tạo gradient riêng; hệ thống cộng rồi chia cho \(m\) khi loss có reduction mean. Không cần thực hiện backward riêng cho từng mẫu vì các phép nhân ma trận được vector hóa.

### 9.1. Công thức ma trận batch

Chọn quy ước **các mẫu nằm trên các cột**:

\[
A^{(\ell-1)}\in\mathbb R^{n_{\ell-1}\times m},
\qquad
Z^{(\ell)}=W^{(\ell)}A^{(\ell-1)}
+b^{(\ell)}\mathbf 1_m^\top.
\]

Nếu \(\Delta^{(\ell)}\in\mathbb R^{n_\ell\times m}\) gồm **delta của từng mẫu, chưa chia trung bình**, thì:

\[
\boxed{
\nabla_{W^{(\ell)}}L_B
=\frac1m\Delta^{(\ell)}(A^{(\ell-1)})^\top
}
\]

và:

\[
\boxed{
\nabla_{b^{(\ell)}}L_B
=\frac1m\Delta^{(\ell)}\mathbf1_m
}.
\]

Đối với lớp ẩn:

\[
\Delta^{(\ell)}
=\left((W^{(\ell+1)})^\top\Delta^{(\ell+1)}\right)
\odot{\phi^{(\ell)}}'(Z^{(\ell)}).
\]

Một số tài liệu định nghĩa \(\Delta\) đã chứa hệ số \(1/m\). Khi đó **không chia thêm** trong công thức gradient. Để tránh nhầm, luôn ghi rõ đang dùng delta của từng mẫu hay delta của **loss đã reduction**.

### 9.2. Khi dùng quy ước batch theo hàng

Các framework thường biểu diễn feature như tensor \((m,n)\). Với lớp Dense, forward có thể được viết:

\[
Z=AW^\top+\mathbf1_mb^\top
\]

nếu ma trận tham số \(W\) giữ quy ước hàng là neuron đích. Khi đó:

\[
\nabla_WL_B=\frac1m\Delta^\top A.
\]

Đó **không phải công thức khác về toán học**; nó chỉ là cùng phép tính viết theo hướng batch khác. Khi debug lỗi shape, trước tiên xác định trục nào là batch, trục nào là feature và quy ước lưu weight của framework.

### 9.3. Gradient accumulation và batch có kích thước khác nhau

Nếu chia batch lớn thành các micro-batch, ta có thể cộng gradient từ nhiều backward rồi mới cập nhật tham số. Khi loss từng micro-batch là **trung bình**, phải nhân trọng số theo số mẫu:

\[
\nabla_\theta L
=\sum_{r=1}^{R}\frac{m_r}{\sum_{q=1}^{R}m_q}
\nabla_\theta L_r.
\]

Chia mỗi loss cho \(R\) chỉ đúng cho trung bình toàn bộ khi các \(m_r\) bằng nhau và loss đã được chuẩn hóa tương ứng. Đối với chuỗi có padding, số token hợp lệ có thể khác nhiều giữa micro-batch; mẫu số nên phản ánh **đơn vị mà loss định nghĩa**.

Khi dùng gradient accumulation với BatchNorm hoặc loss phụ thuộc các mẫu trong batch, kết quả không nhất thiết giống một forward với batch lớn, dù tổng gradient theo từng mẫu được tính đúng.

## 10. Vì sao backprop có thể áp dụng cho CNN, RNN, Transformer và GNN?

Mạng nhiều lớp cơ bản dùng ma trận Dense, nhưng các kiến trúc khác vẫn là đồ thị các phép toán khả vi.

### 10.1. CNN: một kernel được dùng nhiều lần

Trong convolution, cùng một hệ số kernel ảnh hưởng đến nhiều vị trí không gian. Gradient theo kernel là **tổng đóng góp từ tất cả vị trí sử dụng hệ số đó**. Vì vậy, backprop vẫn dựa trên quy tắc dây chuyền và cộng các đường ảnh hưởng, nhưng đạo hàm cụ thể được tính bằng phép toán convolution tương ứng.

Khi áp dụng cho ảnh, phải kiểm tra chiều batch, kênh màu, stride, padding và số vị trí đầu ra. Thay đổi kích thước ảnh có thể thay đổi quy mô loss và gradient nếu reduction thực hiện theo pixel thay vì theo ảnh.

### 10.2. RNN: trọng số chia sẻ qua thời gian

Với trạng thái ẩn:

\[
h_t=\phi(W_hh_{t-1}+W_xx_t+b),
\]

một tham số \(W_h\) được dùng ở mọi thời điểm. Backpropagation through time (BPTT) mở mạng theo thời gian, rồi cộng gradient qua các bước:

\[
\nabla_{W_h}L=\sum_t
\left.\nabla_{W_h}L\right|_{\text{đóng góp tại }t}.
\]

Chuỗi dài lặp các tích Jacobian và có thể gây gradient biến mất hoặc bùng nổ. Truncated BPTT chủ động cắt đường truyền gradient ở ranh giới đã chọn, đổi bộ nhớ và chi phí tính toán lấy khả năng học phụ thuộc dài hạn.

### 10.3. Transformer: attention và residual path

Attention gồm các phép chiếu tuyến tính, tích ma trận, softmax và tổng có trọng số; mỗi thành phần có quy tắc đạo hàm riêng. **Residual connection** dạng:

\[
y=x+F(x)
\]

cho gradient:

\[
\frac{\partial L}{\partial x}
=\frac{\partial L}{\partial y}
+\left(\frac{\partial F}{\partial x}\right)^\top
\frac{\partial L}{\partial y}
\]

nếu dùng gradient vector cột. Đường cộng trực tiếp tạo một lối truyền gradient từ \(y\) về \(x\), hỗ trợ tối ưu mạng sâu. Không có nghĩa mọi residual network đều miễn nhiễm gradient không ổn định.

### 10.4. GNN: tổng gradient theo cạnh và nút

Một layer truyền thông điệp có thể viết khái quát:

\[
h_v^{(\ell+1)}
=U_\theta\left(h_v^{(\ell)},
\operatorname{AGG}_{u\in\mathcal N(v)}
M_\theta(h_u^{(\ell)},h_v^{(\ell)},e_{uv})\right).
\]

Trọng số trong \(M_\theta,U_\theta\) được dùng lại ở nhiều nút/cạnh. Gradient theo các trọng số này được cộng từ tất cả đường đi phụ thuộc vào loss. Với đồ thị lớn, neighbor sampling hoặc subgraph batching thay đổi những cạnh/nút được quan sát trong bước học; phải xem đó là một phần của thiết kế thực nghiệm khi so sánh mô hình.

### 10.5. Các loại dữ liệu có loss khác nhau

| Loại dữ liệu | Mô hình/đầu ra ví dụ | Loss và đường gradient cần kiểm tra |
|---|---|---|
| Ảnh | CNN/ViT, logits lớp | Cross-entropy hoặc loss detection/segmentation; aggregation theo ảnh/pixel |
| Âm thanh | Encoder + CTC head, classifier | Loss theo khung thời gian/chuỗi; độ dài và mask |
| Văn bản | Transformer, logits token | Cross-entropy token; causal mask, padding mask và reduction |
| Chuỗi thời gian | RNN/Transformer dự báo | MSE/MAE hoặc loss phân phối; horizon và chuỗi quá khứ |
| Đồ thị | GNN, logits nút/đồ thị | Loss trên nút/cạnh/đồ thị được gán nhãn; sampling và chia đồ thị |

Dù dữ liệu khác nhau, mục tiêu cốt lõi vẫn là tính \(\nabla_\theta L\) đúng theo **hàm loss thực sự được định nghĩa**, sau đó đánh giá trên thiết kế dữ liệu và metric phù hợp.

## 11. Kiểm chứng bằng PyTorch autograd

Đoạn code dưới đây tái tạo **đúng các tham số của ví dụ số ở phần 7** bằng tensor double precision để so sánh gradient thủ công và gradient autograd.

~~~python
import torch
import torch.nn.functional as F

dtype = torch.float64

x = torch.tensor([1.0, 2.0], dtype=dtype)
y = torch.tensor(1.0, dtype=dtype)

W1 = torch.tensor(
    [[0.5, -0.4], [0.3, 0.2]],
    dtype=dtype,
    requires_grad=True,
)
b1 = torch.tensor(
    [0.1, -0.1], dtype=dtype, requires_grad=True
)
W2 = torch.tensor(
    [[0.7, -0.5]], dtype=dtype, requires_grad=True
)
b2 = torch.tensor(
    [0.2], dtype=dtype, requires_grad=True
)

# Forward:
z1 = W1 @ x + b1              # shape (2,)
a1 = torch.relu(z1)           # shape (2,)
z2 = (W2 @ a1 + b2).squeeze() # scalar logit
loss = F.binary_cross_entropy_with_logits(z2, y)

# Autograd:
loss.backward()

print("Loss =", float(loss.detach()))
print("dW2 =", W2.grad)
print("db2 =", b2.grad)
print("dW1 =", W1.grad)
print("db1 =", b1.grad)

# Backward thủ công; detach các giá trị trung gian để chỉ
# so sánh phép toán số học mà không tạo thêm nhánh autograd.
p = torch.sigmoid(z2.detach())
delta2 = p - y                    # scalar

manual_dW2 = delta2 * a1.detach().unsqueeze(0)
manual_db2 = delta2.reshape(1)

relu_prime = (z1.detach() > 0).to(dtype)
delta1 = (W2.detach().T.squeeze() * delta2) * relu_prime
manual_dW1 = delta1.unsqueeze(1) * x.unsqueeze(0)
manual_db1 = delta1

torch.testing.assert_close(W2.grad, manual_dW2)
torch.testing.assert_close(b2.grad, manual_db2)
torch.testing.assert_close(W1.grad, manual_dW1)
torch.testing.assert_close(b1.grad, manual_db1)

print("Manual gradients match autograd.")
~~~

Các giá trị gradient mong đợi xấp xỉ:

~~~text
Loss = 0.74439666
dW2 = [[ 0.00000000, -0.31498751]]
db2 = [-0.52497919]
dW1 = [[0.00000000, 0.00000000],
       [0.26248959, 0.52497919]]
db1 = [0.00000000, 0.26248959]
~~~

Trong code, \((z_1>0)\) tạo mask đạo hàm ReLU vì cả hai giá trị pre-activation đều khác 0. Nếu đặt một neuron đúng bằng 0, cần tôn trọng quy ước subgradient của framework khi so sánh.

### 11.1. Autograd tính gì, optimizer làm gì?

Trong PyTorch, sau khi xây đồ thị ở forward, loss.backward() tính gradient và **cộng dồn** vào thuộc tính .grad của tensor lá có requires_grad=True. Optimizer dùng các .grad này để cập nhật tham số.

Ví dụ một bước gradient descent đơn giản:

~~~python
learning_rate = 0.01

with torch.no_grad():
    W1 -= learning_rate * W1.grad
    b1 -= learning_rate * b1.grad
    W2 -= learning_rate * W2.grad
    b2 -= learning_rate * b2.grad

for param in (W1, b1, W2, b2):
    param.grad = None
~~~

Việc cập nhật trong no_grad tránh xây một đồ thị mới xuyên qua chính thao tác cập nhật tham số. Với huấn luyện thực tế, nên dùng optimizer có sẵn (SGD/AdamW), gọi zero_grad đúng lúc và chỉ cập nhật sau khi gradient của toàn bộ loss/batch cần thiết đã được tính.

Lưu ý: Không gọi backward hai lần trên **cùng một đồ thị** đã được giải phóng rồi kỳ vọng phép tính luôn chạy tiếp; nếu cần loss mới, thường chạy forward mới. Dùng retain_graph=True chỉ khi thuật toán thực sự cần giữ đồ thị và chấp nhận chi phí bộ nhớ.

## 12. Gradient checking bằng sai phân hữu hạn

Autograd có thể hoạt động đúng theo **mã đã viết** nhưng mã vẫn biểu diễn sai công thức hoặc nhầm nhãn. Vì vậy, với layer/loss tự xây, có thể so sánh đạo hàm giải tích với đạo hàm số trên một mô hình nhỏ.

### 12.1. Công thức central difference

Với một tham số vô hướng \(\theta_j\):

\[
g_j^{\text{num}}
\approx\frac{
L(\theta_j+h)-L(\theta_j-h)
}{2h}.
\]

Trong khi đó, backprop cho:

\[
g_j^{\text{backprop}}=
\frac{\partial L}{\partial\theta_j}.
\]

Một thước đo sai khác tương đối thường dùng:

\[
\text{relative error}
=\frac{|g_j^{\text{num}}-g_j^{\text{backprop}}|}
{\max(\varepsilon,\,
|g_j^{\text{num}}|+|g_j^{\text{backprop}}|)}.
\]

Trong đó \(\varepsilon>0\) chống chia cho 0. Giá trị sai khác nhỏ **hỗ trợ** tính đúng đắn; nó không chứng minh mọi trường hợp đều đúng.

### 12.2. Mã kiểm tra một phần tử trọng số

Chúng ta dùng lại các biến từ phần 11, sau khi đã thực hiện một bước cập nhật nếu đang chạy liên tục; giá trị gradient số sẽ được tính ở **trạng thái hiện tại**. Để so sánh, phải tính gradient autograd mới tại cùng trạng thái.

~~~python
def compute_loss():
    h = torch.relu(W1 @ x + b1)
    logit = (W2 @ h + b2).squeeze()
    return F.binary_cross_entropy_with_logits(logit, y)

# Tính gradient giải tích tại trạng thái hiện tại.
for param in (W1, b1, W2, b2):
    param.grad = None

current_loss = compute_loss()
current_loss.backward()
analytic = W1.grad[1, 0].item()

# Dùng một phần tử ở lớp ẩn có z1 > 0 để tránh điểm gãy ReLU.
h = 1e-5
with torch.no_grad():
    original = W1[1, 0].item()
    W1[1, 0] = original + h
    loss_plus = compute_loss().item()
    W1[1, 0] = original - h
    loss_minus = compute_loss().item()
    W1[1, 0] = original

numeric = (loss_plus - loss_minus) / (2 * h)
print("analytic =", analytic)
print("numeric  =", numeric)
print("abs_diff =", abs(analytic - numeric))
~~~

Khi kiểm chứng gradient số:

- Dùng loss xác định, tắt Dropout và augmentation ngẫu nhiên hoặc cố định randomness một cách đúng đắn.
- Dùng độ chính xác số phù hợp (ví dụ float64) để hạn chế sai số làm tròn.
- Không lấy \(h\) quá lớn (xấp xỉ kém) hoặc quá nhỏ (mất chính xác do làm tròn).
- Tránh điểm không khả vi, ví dụ ReLU ở 0 hoặc phép lấy max có tie.
- Kiểm tra nhiều tham số, nhiều mẫu và cả trường hợp biên; một phần tử khớp không đảm bảo toàn bộ layer đúng.
- Gradient số có chi phí lớn vì cần nhiều forward; chỉ áp dụng trên mô hình nhỏ để debug.

## 13. Những nguyên nhân khiến gradient không ổn định

### 13.1. Gradient biến mất (vanishing gradient)

Trong một chuỗi nhiều lớp, gradient lớp đầu chứa tích nhiều Jacobian:

\[
\nabla_{a^{(0)}}L
=J_1^\top J_2^\top\cdots J_L^\top
\nabla_{a^{(L)}}L,
\]

với \(J_\ell=\partial a^{(\ell)}/\partial a^{(\ell-1)}\), theo quy ước phép nhân phù hợp. Nếu các tích có xu hướng co nhỏ vector, gradient về lớp đầu có thể tiến gần 0.

**Dấu hiệu:** lớp gần đầu có gradient rất nhỏ; loss khó giảm; mô hình học chậm dù các lớp cuối có gradient. **Biện pháp có thể thử:** khởi tạo trọng số phù hợp, activation thích hợp, residual connections, normalization, điều chỉnh kiến trúc và learning rate. Cần đo trước–sau trên cùng tập dữ liệu.

### 13.2. Gradient bùng nổ (exploding gradient)

Nếu các tích Jacobian làm tăng nhanh chuẩn vector, gradient có thể rất lớn, gây cập nhật không ổn định, loss đột biến hoặc NaN/Inf.

**Biện pháp có thể thử:** gradient clipping, learning rate thấp hơn, khởi tạo/chuẩn hóa hợp lý, kiểm soát độ dài chuỗi khi dùng RNN. Clipping giúp giới hạn độ lớn gradient trước bước optimizer; nó không sửa được một công thức loss sai hoặc dữ liệu chứa NaN.

### 13.3. Khởi tạo, normalization và residual

- **Xavier/Glorot initialization** thường được cân nhắc cho activation có đặc tính phù hợp với giả định của nó.
- **He/Kaiming initialization** được phát triển cho các activation dạng ReLU.
- **Normalization** có thể thay đổi phân phối activation và độ ổn định của việc tối ưu.
- **Residual connection** tạo thêm đường truyền gradient.
- **Learning rate và optimizer** ảnh hưởng đến cập nhật sau khi gradient được tính.

Không có một cấu hình đúng cho mọi mô hình. Phải kiểm chứng bằng loss, gradient norm và metric trên tập đánh giá, đồng thời ghi rõ điều kiện thực nghiệm.

### 13.4. Log loss, reduction và scale dữ liệu

Một lỗi thường gặp là loss của batch/lớp/token được **cộng** ở một thí nghiệm nhưng được **lấy trung bình** ở thí nghiệm khác. Hai phép giảm tạo gradient khác nhau về độ lớn; sử dụng cùng learning rate khi đó không còn là so sánh công bằng.

Dữ liệu có thang đo rất khác nhau cũng có thể làm gradient chênh lệch giữa các tham số. Ví dụ đầu vào có một đặc trưng ở thang 0–1 và một đặc trưng ở thang hàng triệu; việc chuẩn hóa đầu vào có thể hỗ trợ tối ưu nhưng phải học tham số chuẩn hóa trên **train** để tránh rò rỉ từ validation/test.

## 14. Kiểm tra gradient khi lập trình

### 14.1. Không có đường nối từ loss tới tham số

Nếu tách tensor khỏi đồ thị bằng detach(), sử dụng torch.no_grad() trong vùng forward cần gradient hoặc chuyển tensor ra NumPy rồi đưa vào lại, gradient có thể không truyền về lớp trước. Cần kiểm tra xem **loss hiện tại thực sự phụ thuộc khả vi vào tham số đó hay không**.

~~~python
# Sai nếu muốn cập nhật encoder:
features = encoder(images).detach()
logits = head(features)
loss = criterion(logits, labels)
loss.backward()  # gradient vào head nhưng không về encoder
~~~

Nếu chủ đích là **đóng băng encoder và chỉ học head**, detach có thể là quyết định đúng. Tính đúng/sai phụ thuộc vào mục tiêu tối ưu chứ không phụ thuộc bản thân lời gọi detach.

### 14.2. Gradient chưa được xóa giữa các batch

Trong PyTorch, gradient được cộng dồn vào .grad sau backward. Một vòng huấn luyện chuẩn thường dùng:

~~~python
optimizer.zero_grad(set_to_none=True)
predictions = model(inputs)
loss = criterion(predictions, targets)
loss.backward()
optimizer.step()
~~~

Nếu quên zero_grad ở đầu cập nhật, gradient có thể chứa đóng góp từ batch trước. Nếu cố ý gradient accumulation, phải chuẩn hóa loss và chỉ gọi optimizer.step tại ranh giới accumulation.

### 14.3. Loss được cộng không đúng hoặc trộn nhiệm vụ

Với hai mục tiêu:

\[
L_{\text{total}}=\lambda_1 L_1+\lambda_2 L_2,
\]

ta có:

\[
\nabla_\theta L_{\text{total}}
=\lambda_1\nabla_\theta L_1+
\lambda_2\nabla_\theta L_2.
\]

Một hệ số \(\lambda\) lớn làm tăng trực tiếp đóng góp của nhiệm vụ đó. Khi huấn luyện đa nhiệm trên ảnh/văn bản/âm thanh hoặc nhiều đầu ra, ghi rõ \(\lambda\), đơn vị loss, cách reduction và các gradient norm. Không thể kết luận nhiệm vụ nào quan trọng hơn chỉ bằng số loss trước khi biết scale.

### 14.4. train/eval mode và các phép toán ngẫu nhiên

Dropout làm đường tính toán thay đổi theo mask trong training; BatchNorm dùng thống kê phụ thuộc chế độ chạy. Một phép kiểm tra gradient số có thể sai lệch nếu hai lần forward dùng mask khác nhau hoặc mô hình đang cập nhật trạng thái running statistics.

Khi kiểm chứng gradient, dùng điều kiện xác định và giữ nguyên trạng thái model giữa các lần tính. **model.eval() không tự tắt autograd**; có thể tính gradient trong eval khi cần saliency, miễn không bọc forward cần gradient bằng no_grad.

### 14.5. Nhầm đạo hàm và hướng cập nhật

Gradient \(\nabla_\theta L\) chỉ hướng **tăng nhanh nhất cục bộ** theo metric Euclid. Gradient descent dùng:

\[
\boxed{\theta_{\text{new}}=\theta-\eta\nabla_\theta L}.
\]

Dấu trừ thuộc **bước tối ưu**, không được tự đưa vào công thức gradient. Nếu \(\partial L/\partial w\) âm, bước gradient descent tăng \(w\), điều này hoàn toàn bình thường.

### 14.6. Dùng grad norm để chẩn đoán

Một số quan sát hữu ích:

| Hiện tượng | Khả năng cần kiểm tra |
|---|---|
| .grad bằng None | Tham số không tham gia loss, bị freeze, hoặc ngắt graph |
| .grad toàn 0 | Activation không hoạt động, nhánh không có đóng góp, loss cục bộ phẳng |
| Gradient rất lớn | Scale loss, dữ liệu ngoại lai, tích Jacobian, learning rate/kiến trúc |
| Gradient chứa NaN/Inf | Phép chia/log không ổn định, tràn số, dữ liệu NaN, mixed precision |
| Loss không giảm dù gradient khác 0 | Learning rate, hướng cập nhật, optimizer, dữ liệu/nhãn, underfitting |
| Train tốt nhưng test kém | Rò rỉ validation, overfitting, domain shift, dữ liệu không đại diện |

Không nên suy ra nguyên nhân duy nhất từ một dấu hiệu. Cần xem gradient ở nhiều layer/batch và đối chiếu với cấu hình optimizer, dữ liệu đầu vào, cách ghi log và kết quả đánh giá.

## 15. Tự luyện tập

### Bài 1 — Một neuron tuyến tính

Cho \(x=[2,-1]^\top\), \(w=[1,3]^\top\), \(b=1\), \(y=2\). Neuron dùng activation tuyến tính và:

\[
L=\frac12(a-y)^2.
\]

Hãy tính \(z,a,L,\delta,\nabla_wL,\partial L/\partial b,\nabla_xL\).

### Bài 2 — BCE và sigmoid

Cho logit \(z=0\), nhãn \(y=1\), đầu ra sigmoid và binary cross-entropy của một mẫu.

1. Tính \(p\) và loss.
2. Tính \(\partial L/\partial z\).
3. Giải thích vì sao không nhân thêm \(\sigma'(z)\) sau khi đã lấy \(p-y\).

### Bài 3 — Gradient lớp ẩn

Cho mạng hai lớp có:

\[
a^{(0)}=\begin{bmatrix}1\\2\end{bmatrix},
\qquad
z^{(1)}=\begin{bmatrix}-1\\2\end{bmatrix},
\qquad
a^{(1)}=\operatorname{ReLU}(z^{(1)}),
\]

\[
W^{(2)}=\begin{bmatrix}2&-1\end{bmatrix},
\qquad
\delta^{(2)}=0{,}4.
\]

Tính \(\delta^{(1)}\) và \(\nabla_{W^{(1)}}L\). Không cần biết chính xác \(W^{(1)}\), vì \(a^{(0)}\) và \(z^{(1)}\) đã cho.

### Bài 4 — Softmax cross-entropy

Một mạng cho \(p=[0{,}2,0{,}5,0{,}3]\), nhãn đúng là lớp thứ ba.

1. Viết vector \(y\) one-hot.
2. Tính gradient \(\partial L/\partial z\).
3. Kiểm tra tổng ba thành phần gradient.

### Bài 5 — Reduction theo batch

Hai micro-batch có lần lượt 2 và 6 mẫu, và các gradient của loss trung bình từng micro-batch là \(g_1=3\) và \(g_2=1\) theo một tham số vô hướng. Tính gradient của loss **trung bình trên cả 8 mẫu**. Vì sao lấy \((g_1+g_2)/2\) không đúng trong tình huống này?

### Bài 6 — Phân tích ngắt gradient

Một hệ thống dùng encoder ảnh \(f_\theta\) và head \(g_\psi\), dự đoán \(\hat y=g_\psi(f_\theta(x))\). Người viết mã gọi detach() trên \(f_\theta(x)\) trước khi đưa vào head.

Hãy chỉ ra tham số nào vẫn có gradient và giải thích hai trường hợp: (a) chỉ huấn luyện head; (b) fine-tune cả encoder.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** \(z=1\cdot2+3(-1)+1=0\); \(a=0\); \(L=\frac12(0-2)^2=2\). \(\delta=a-y=-2\). Vì vậy \(\nabla_wL=\delta x=[-4,2]^\top\), \(\partial L/\partial b=-2\), \(\nabla_xL=\delta w=[-2,-6]^\top\).

**Bài 2.** \(p=\sigma(0)=0{,}5\), \(L=-\log(0{,}5)=\ln2\approx0{,}69315\), \(\partial L/\partial z=p-y=-0{,}5\). Công thức \(p-y\) đã bao gồm bước nhân đạo hàm sigmoid khi rút gọn BCE; nhân thêm sẽ đếm hai lần một hệ số.

**Bài 3.** \((W^{(2)})^\top\delta^{(2)}=[0{,}8,-0{,}4]^\top\). Đạo hàm ReLU tại \([-1,2]\) là \([0,1]^\top\), nên \(\delta^{(1)}=[0,-0{,}4]^\top\). Gradient trọng số là \(\delta^{(1)}(a^{(0)})^\top=[[0,0],[-0{,}4,-0{,}8]]\).

**Bài 4.** \(y=[0,0,1]\); gradient \(p-y=[0{,}2,0{,}5,-0{,}7]\). Tổng là \(0{,}2+0{,}5-0{,}7=0\), phù hợp với tính bất biến softmax khi cộng cùng hằng số vào các logits.

**Bài 5.** \(g=(2/8)\cdot3+(6/8)\cdot1=1{,}5\). Trung bình không trọng số \((3+1)/2=2\) coi hai micro-batch có cùng số mẫu, trái với tỷ lệ 2:6.

**Bài 6.** Head \(g_\psi\) vẫn nhận gradient vì output head phụ thuộc tham số \(\psi\). Gradient về encoder \(f_\theta\) bị ngắt tại detach. Với (a), đây có thể là cách huấn luyện hợp lệ nếu encoder được cố định. Với (b), detach phải được bỏ đi để loss truyền gradient về \(\theta\), đồng thời phải bảo đảm \(\theta\) được phép học và có trong optimizer.

</details>

## 16. Bảng công thức và quy trình kiểm tra

| Đối tượng | Công thức gradient | Chú ý |
|---|---|---|
| Một neuron | \(\delta=\frac{\partial L}{\partial a}\phi'(z)\) | Phải suy diễn từ loss/activation |
| Trọng số neuron | \(\nabla_wL=\delta x\) | Shape khớp vector đầu vào |
| Bias neuron | \(\partial L/\partial b=\delta\) | Một neuron một bias |
| Input neuron | \(\nabla_xL=\delta w\) | Dùng khi cần truyền về lớp trước |
| Lớp ẩn | \(\delta^{(\ell)}=((W^{(\ell+1)})^\top\delta^{(\ell+1)})\odot\phi'(z^{(\ell)})\) | Cộng ảnh hưởng từ mọi neuron lớp sau |
| Trọng số layer | \(\nabla_{W^{(\ell)}}L=\delta^{(\ell)}(a^{(\ell-1)})^\top\) | Outer product, đúng kích thước \(W^{(\ell)}\) |
| Bias layer | \(\nabla_{b^{(\ell)}}L=\delta^{(\ell)}\) | Delta của layer |
| Sigmoid + BCE | \(\delta=p-y\) | Không nhân sigmoid derivative lần nữa |
| Softmax + CE | \(\delta=p-y\) | Với one-hot hoặc phân phối nhãn tổng bằng 1 |
| Batch mean | \(\nabla_\theta L_B=\frac1m\sum_s\nabla_\theta\ell_s\) | Mẫu số phụ thuộc loss reduction |
| Gradient descent | \(\theta\leftarrow\theta-\eta\nabla_\theta L\) | Bước cập nhật tách khỏi phép tính gradient |

Khi tự suy diễn gradient cho một kiến trúc mới, thực hiện theo thứ tự:

1. **Viết forward có ký hiệu và shape cụ thể**, xác định từng tham số được dùng ở đâu.
2. **Chọn loss đúng với nhiệm vụ**, ghi rõ phép cộng/trung bình, mask và trọng số mẫu.
3. **Tính đạo hàm từ loss về đầu ra**, ưu tiên công thức ổn định số cho sigmoid/BCE và softmax/CE.
4. **Truyền delta ngược từng lớp**, cộng gradient trên mọi nhánh và vị trí chia sẻ tham số.
5. **Tính gradient trọng số, bias và đầu vào**; kiểm tra shape, dấu và scale.
6. **Đối chiếu với autograd và sai phân hữu hạn** trên dữ liệu nhỏ trước khi mở rộng.
7. **Theo dõi gradient norm, loss và metric** khi thử nghiệm nhiều kiến trúc hoặc phương pháp tối ưu.

Backpropagation cung cấp phép tính gradient nhất quán cho các khối khả vi; chất lượng hệ thống **AI_DEEP_LEARNING** vẫn phụ thuộc cách định nghĩa dữ liệu, loss, kiến trúc và quy trình đánh giá. Khi hiểu rõ đạo hàm được tạo và truyền qua từng lớp như thế nào, người học có thể kiểm tra hiện tượng một nhánh không được huấn luyện, so sánh chiến lược tối ưu và giải thích kết quả thực nghiệm có cơ sở.

