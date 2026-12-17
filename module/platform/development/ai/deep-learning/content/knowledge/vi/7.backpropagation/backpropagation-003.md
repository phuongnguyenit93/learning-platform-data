# Gradient của linear layer, hàm kích hoạt và hàm mất mát

Trong **AI_DEEP_LEARNING**, để thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, ta cần biết vì sao mỗi trọng số được cập nhật theo một hướng nhất định. Câu trả lời nằm ở **lan truyền ngược (backpropagation)**: áp dụng quy tắc dây chuyền để tính gradient của hàm mất mát đối với từng tham số trong đồ thị tính toán.

Bài này tập trung vào ba nhóm phép toán có mặt trong hầu hết kiến trúc: **linear layer**, **hàm kích hoạt** và **hàm mất mát**. Ta bắt đầu bằng đạo hàm từng biến, mở rộng sang tensor mini-batch, ghép thành mạng nhiều tầng và kiểm tra công thức bằng PyTorch. Những phép tính này cũng là nền tảng để giải thích hiện tượng gradient biến mất, gradient bùng nổ và so sánh phương pháp tối ưu từ kết quả thực nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **forward pass**, **backward pass**, **gradient** và **cập nhật tham số**; diễn giải gradient như độ nhạy cục bộ của loss.
2. Áp dụng quy tắc dây chuyền và nguyên lý **vector–Jacobian product (VJP)** để truyền gradient qua một chuỗi phép toán.
3. Tự suy ra gradient của `y=Wx+b` hoặc `Y=XW^\mathsf T+b` theo đầu vào, trọng số và bias, đồng thời kiểm tra shape.
4. Tính đạo hàm của ReLU, Leaky ReLU, sigmoid, tanh và hiểu cách các hàm kích hoạt tác động đến dòng gradient.
5. Tính gradient của MSE, softmax–cross-entropy và sigmoid–binary-cross-entropy theo cách định nghĩa loss và reduction.
6. Kết hợp các công thức để lan truyền ngược qua MLP hai tầng.
7. Đối chiếu gradient tính tay với `torch.autograd`, kiểm tra bằng sai phân hữu hạn và xác định các lỗi gradient phổ biến.
8. Vận dụng các nguyên tắc này khi xây dựng thí nghiệm học biểu diễn và tối ưu cho nhiều loại dữ liệu.

## 2. Gradient là gì và vì sao cần lan truyền ngược?

### 2.1. Đồ thị tính toán của một mạng

Một mô hình có thể được biểu diễn như chuỗi:

\[
X \longrightarrow Z_1 \longrightarrow A_1
\longrightarrow Z_2 \longrightarrow \hat{Y}
\longrightarrow L.
\]

Ví dụ một mạng hai tầng:

\[
Z_1=XW_1^\mathsf T+b_1,\qquad
A_1=\operatorname{ReLU}(Z_1),
\]

\[
Z_2=A_1W_2^\mathsf T+b_2,\qquad
L=\operatorname{CrossEntropy}(Z_2,y).
\]

**Forward pass** đi từ dữ liệu tới loss. **Backward pass** bắt đầu từ loss rồi truyền đạo hàm ngược qua các phép toán. **Optimizer step** dùng các đạo hàm đã tính để thay đổi tham số. Đây là ba giai đoạn có vai trò riêng; việc gọi backward tự nó chưa cập nhật trọng số.

```mermaid
flowchart LR
    X["Input X"] --> L1["Linear: Z₁ = XW₁ᵀ + b₁"]
    L1 --> A1["Activation: A₁ = ReLU(Z₁)"]
    A1 --> L2["Linear: Z₂ = A₁W₂ᵀ + b₂"]
    L2 --> Loss["Loss L(Z₂, y)"]
    Loss -. "Gradient G₂" .-> L2
    L2 -. "Chain rule" .-> A1
    A1 -. "Gradient G₁" .-> L1
```

### 2.2. Gradient của scalar và vector

Với một scalar `L(\theta_1,\ldots,\theta_p)`, gradient theo vector tham số:

\[
\nabla_{\theta}L=
\begin{bmatrix}
\partial L/\partial\theta_1\\
\vdots\\
\partial L/\partial\theta_p
\end{bmatrix}.
\]

Về mặt cục bộ, nếu thay tham số một lượng nhỏ `\Delta\theta`:

\[
L(\theta+\Delta\theta)
\approx L(\theta)+\nabla_\theta L^\mathsf T\Delta\theta.
\]

Gradient hướng tới chiều tăng nhanh nhất theo chuẩn Euclid trong xấp xỉ bậc nhất; vì thế gradient descent dùng bước `\theta_{\mathrm{new}}=\theta-\eta\nabla_\theta L` với `\eta>0`. Bước quá lớn không được bảo đảm làm loss giảm; xấp xỉ tuyến tính chỉ đáng tin trong lân cận đủ nhỏ.

### 2.3. Quy tắc dây chuyền

Nếu `z=wx+b`, `a=\phi(z)` và `L=\ell(a,t)`, thì:

\[
\frac{\partial L}{\partial w}
=\frac{\partial L}{\partial a}
\cdot\frac{\partial a}{\partial z}
\cdot\frac{\partial z}{\partial w}
=\frac{\partial L}{\partial a}\phi'(z)x.
\]

Tương tự:

\[
\frac{\partial L}{\partial b}
=\frac{\partial L}{\partial a}\phi'(z),
\qquad
\frac{\partial L}{\partial x}
=\frac{\partial L}{\partial a}\phi'(z)w.
\]

Đặt `\delta=\partial L/\partial z`, một đại lượng thường gọi là **tín hiệu lỗi** tại pre-activation, ta được:

\[
\delta=\frac{\partial L}{\partial a}\phi'(z),\qquad
\frac{\partial L}{\partial w}=\delta x,\quad
\frac{\partial L}{\partial b}=\delta,\quad
\frac{\partial L}{\partial x}=\delta w.
\]

Đây là khuôn mẫu của backpropagation: **gradient đi từ loss qua activation, sau đó qua linear layer**.

### 2.4. Vì sao backward thường tính VJP?

Với ánh xạ vector `u=f(v)`, Jacobian là ma trận `J_f(v)` có phần tử `\partial u_i/\partial v_j`. Nếu biết gradient từ phía sau `g_u=\nabla_u L`, đạo hàm ngược là:

\[
g_v=J_f(v)^\mathsf T g_u.
\]

Tích này được gọi là **vector–Jacobian product** theo một quy ước đặt vector bên trái/phải; bản chất là áp dụng chuyển vị Jacobian lên gradient đầu ra. Trong mạng lớn, framework thường không tạo toàn bộ Jacobian tường minh, vì số chiều có thể rất lớn. Thay vào đó, mỗi phép toán biết cách truyền gradient của nó, rồi ghép các bước ngược theo **chain rule**.

Khi một tensor được dùng bởi nhiều nhánh, gradient đi về tensor đó là **tổng các đóng góp** từ các nhánh. Ví dụ, nếu `L=L_1(h)+L_2(h)` thì `\partial L/\partial h=\partial L_1/\partial h+\partial L_2/\partial h`. Quy tắc cộng này rất quan trọng trong residual connections và mô hình đa nhiệm.

## 3. Gradient của linear layer

### 3.1. Trường hợp một mẫu

Đặt vector đầu vào dạng cột `x\in\mathbb R^D`, trọng số `W\in\mathbb R^{O\times D}`, bias `b\in\mathbb R^O`:

\[
z=Wx+b,\qquad z\in\mathbb R^O.
\]

Giả sử backward từ phép toán sau cung cấp `g=\nabla_z L\in\mathbb R^O`. Với từng phần tử:

\[
z_j=\sum_{i=1}^{D}W_{ji}x_i+b_j.
\]

Do đó:

\[
\frac{\partial L}{\partial W_{ji}}
=\frac{\partial L}{\partial z_j}
\frac{\partial z_j}{\partial W_{ji}}
=g_jx_i,
\]

\[
\frac{\partial L}{\partial b_j}=g_j,
\qquad
\frac{\partial L}{\partial x_i}
=\sum_{j=1}^{O}W_{ji}g_j.
\]

Viết gọn:

\[
\boxed{\nabla_WL=gx^\mathsf T},\qquad
\boxed{\nabla_bL=g},\qquad
\boxed{\nabla_xL=W^\mathsf Tg}.
\]

Hình dạng gradient khớp chính xác với đối tượng được lấy đạo hàm:

| Đại lượng | Shape |
|---|---|
| `x` | `(D,)` |
| `W` | `(O,D)` |
| `b` | `(O,)` |
| `z` và `g` | `(O,)` |
| `\nabla_WL=gx^\mathsf T` | `(O,D)` |
| `\nabla_bL` | `(O,)` |
| `\nabla_xL=W^\mathsf Tg` | `(D,)` |

Tích `gx^\mathsf T` là **outer product**. Không cần tính từng đạo hàm trọng số riêng lẻ; một phép nhân tensor cho kết quả toàn bộ.

### 3.2. Trường hợp mini-batch theo quy ước PyTorch

Với `B` mẫu, mỗi mẫu là một hàng của `X\in\mathbb R^{B\times D}`. `nn.Linear(D,O)` trong PyTorch lưu `weight` có shape `(O,D)` và `bias` có shape `(O,)`; forward:

\[
Z=XW^\mathsf T+\mathbf1_B b^\mathsf T,
\qquad Z\in\mathbb R^{B\times O}.
\]

Đặt `G=\nabla_ZL\in\mathbb R^{B\times O}`, nghĩa là gradient từ các phép toán phía sau đã được tính theo **định nghĩa scalar loss cuối cùng**. Ta có:

\[
\boxed{\nabla_WL=G^\mathsf TX}
\quad (O\times D),
\]

\[
\boxed{\nabla_bL=\sum_{k=1}^{B}G_{k,:}}
\quad (O),
\qquad
\boxed{\nabla_XL=GW}
\quad (B\times D).
\]

Giải thích: mỗi mẫu đóng góp một tích ngoài `g_kx_k^\mathsf T` vào gradient của `W`; các tích ngoài này được **cộng lại** vì các mẫu dùng chung tham số. Bias được cộng vào từng hàng nên gradient của bias cũng là **tổng theo trục batch**. Gradient theo input nhận tích `GW` để truyền về tầng trước.

**Quan trọng về hệ số `1/B`:** Ba công thức trên đã đúng nếu `G=\partial L/\partial Z` được tính từ loss cuối cùng. Nếu `L` là loss **trung bình** theo batch thì hệ số `1/B` đã nằm trong `G`. Không tự ý chia thêm cho `B` ở bước tính `\nabla_WL` và `\nabla_bL`, vì như vậy sẽ chuẩn hóa hai lần.

### 3.3. Ví dụ ma trận có thể đối chiếu bằng tay

Cho:

\[
X=\begin{bmatrix}1&2\\3&4\end{bmatrix},
\quad
W=\begin{bmatrix}2&-1\\0.5&1\end{bmatrix},
\quad
b=\begin{bmatrix}0\\1\end{bmatrix}.
\]

Khi đó:

\[
Z=XW^\mathsf T+b
=\begin{bmatrix}0&3.5\\2&6.5\end{bmatrix}.
\]

Giả sử gradient đầu ra được nhận từ phía sau là:

\[
G=\begin{bmatrix}1&-1\\2&0\end{bmatrix}.
\]

Ta suy ra:

\[
\nabla_WL=G^\mathsf TX
=\begin{bmatrix}7&10\\-1&-2\end{bmatrix},
\]

\[
\nabla_bL=\begin{bmatrix}3\\-1\end{bmatrix},\qquad
\nabla_XL=GW
=\begin{bmatrix}1.5&-2\\4&-2\end{bmatrix}.
\]

Để hiểu `G` có thể xuất hiện từ một loss thật, đặt `L=\sum_{i,j}G_{ij}Z_{ij}` với `G` được coi là hằng số. Khi đó `\nabla_ZL=G`. Ví dụ này kiểm tra công thức của linear layer một cách độc lập với việc lựa chọn MSE hay cross-entropy.

## 4. Gradient của hàm kích hoạt

Hàm kích hoạt thường nhận `Z` và xuất `A=\phi(Z)`. Với **hàm áp dụng theo từng phần tử**, nếu gradient đầu ra là `G_A=\nabla_AL`, ta có:

\[
\boxed{G_Z=G_A\odot\phi'(Z)},
\]

trong đó `\odot` là phép nhân theo phần tử, và `G_Z`, `G_A` có cùng shape với `Z`, `A`. Cần sử dụng **đạo hàm tại đúng giá trị forward đã tính**, không phải tại một tensor thay thế tùy ý.

### 4.1. ReLU

\[
\operatorname{ReLU}(z)=\max(0,z),\qquad
\operatorname{ReLU}'(z)=
\begin{cases}
1,&z>0,\\
0,&z<0.
\end{cases}
\]

Tại `z=0`, đạo hàm cổ điển không tồn tại. PyTorch chọn gradient bằng **0** tại điểm này cho ReLU. Với quy ước đó:

\[
G_Z=G_A\odot\mathbf1[Z>0].
\]

Ví dụ `Z=[-2,0,3]`, `G_A=[4,5,-2]` thì gradient đưa về đầu vào ReLU là `G_Z=[0,0,-2]`.

ReLU có vùng đầu vào âm mà gradient bằng 0. Nếu một neuron nằm hẳn trong vùng này đối với toàn bộ dữ liệu và không nhận được tín hiệu cập nhật hữu ích, nó có thể trở thành **dead ReLU**. Tuy nhiên không phải mọi giá trị activation bằng 0 đều chứng minh neuron đã “chết” vĩnh viễn.

### 4.2. Leaky ReLU

\[
\operatorname{LeakyReLU}(z)=
\begin{cases}
z,&z\ge0,\\
\alpha z,&z<0,
\end{cases}
\quad\text{với }0<\alpha<1.
\]

Với `z>0`, đạo hàm bằng 1; `z<0`, bằng `\alpha`. Tại `z=0` khi `\alpha\ne1`, hàm không khả vi cổ điển; framework chọn một quy ước đạo hàm tại điểm gãy. Khi `\alpha=0.01`, tín hiệu qua vùng âm nhỏ hơn 100 lần so với vùng dương nếu upstream gradient cùng độ lớn, nhưng **không bằng 0** như ReLU.

### 4.3. Sigmoid và tanh

Sigmoid:

\[
\sigma(z)=\frac1{1+e^{-z}},
\qquad
\sigma'(z)=\sigma(z)(1-\sigma(z)).
\]

Nếu `a=\sigma(z)` đã được lưu từ forward, backward có thể viết:

\[
G_Z=G_A\odot A\odot(1-A).
\]

Đạo hàm sigmoid đạt tối đa `1/4` tại `z=0` và tiến về 0 khi `|z|` lớn. Nhiều tầng sigmoid liên tiếp có thể làm gradient nhỏ dần qua chuỗi nhân Jacobian, đặc biệt ở vùng bão hòa.

Tanh:

\[
\tanh'(z)=1-\tanh^2(z),
\qquad
G_Z=G_A\odot(1-A^2).
\]

Tanh có đầu ra trong `(-1,1)` và cũng bão hòa khi `|z|` lớn. So với sigmoid, đầu ra tanh có tâm gần 0, nhưng không tự loại bỏ mọi vấn đề về gradient.

| Kích hoạt | Đạo hàm tại vùng khả vi | Đặc trưng gradient |
|---|---|---|
| ReLU | `\mathbf1[z>0]` | Không suy giảm do đạo hàm ở vùng dương; bằng 0 ở vùng âm |
| Leaky ReLU | `1` nếu `z>0`, `\alpha` nếu `z<0` | Vẫn truyền một phần gradient ở vùng âm |
| Sigmoid | `\sigma(z)(1-\sigma(z))` | Tối đa `0.25`, nhỏ ở hai đầu |
| Tanh | `1-\tanh^2(z)` | Tối đa 1, nhỏ ở vùng bão hòa |
| GELU chính xác `z\Phi(z)` | `\Phi(z)+z\varphi(z)` | Đạo hàm trơn; với cách xấp xỉ GELU khác, công thức đạo hàm cũng thay đổi |

Ở hàng GELU, `\Phi` là hàm phân phối tích lũy chuẩn tắc và `\varphi` là hàm mật độ chuẩn tắc. Trong mô hình thực tế, `torch.autograd` tính gradient của cách cài đặt GELU đã chọn; không cần tự viết đạo hàm nếu không thực sự cài phép toán tùy biến.

### 4.4. Softmax không phải kích hoạt độc lập theo phần tử

Với vector logits `z\in\mathbb R^C`:

\[
p_i=\operatorname{softmax}(z)_i
=\frac{e^{z_i}}{\sum_{j=1}^{C}e^{z_j}}.
\]

Đạo hàm của một xác suất theo một logit khác là:

\[
\frac{\partial p_i}{\partial z_j}
=p_i(\delta_{ij}-p_j).
\]

Ma trận Jacobian của softmax là:

\[
J_{\mathrm{softmax}}
=\operatorname{diag}(p)-pp^\mathsf T.
\]

Vì vậy gradient về logits từ upstream gradient `g_p` là:

\[
g_z=J_{\mathrm{softmax}}^\mathsf T g_p
=p\odot\bigl(g_p-(p^\mathsf Tg_p)\mathbf1\bigr).
\]

Các lớp xác suất **liên hệ với nhau** qua mẫu số softmax; không được lấy `p_i(1-p_i)` cho mọi logit rồi bỏ qua các phần tử ngoài đường chéo. Trong thực hành phân loại, ta thường dùng **cross-entropy trên logits**, khi đó gradient tổng hợp đơn giản hơn nhiều, như mục sau.

## 5. Gradient của hàm mất mát

Hàm mất mát biến dự đoán và mục tiêu thành **scalar** để optimizer tối ưu. Sự lựa chọn `sum` hay `mean` ảnh hưởng hệ số gradient; shape của target và kiểu logits ảnh hưởng trực tiếp công thức.

### 5.1. Mean Squared Error (MSE)

Với một đầu ra scalar `\hat y` và target `t`, định nghĩa:

\[
L=\frac12(\hat y-t)^2
\quad\Longrightarrow\quad
\frac{\partial L}{\partial\hat y}=\hat y-t.
\]

Hệ số `1/2` được đưa vào nhằm triệt tiêu hệ số 2 khi lấy đạo hàm; nó không bắt buộc và khác cách giảm loss của `nn.MSELoss` mặc định.

Với tensor `\hat Y,T\in\mathbb R^{B\times O}` và **mặc định `nn.MSELoss(reduction="mean")`**:

\[
L=\frac1{BO}\sum_{b=1}^{B}\sum_{o=1}^{O}
(\hat Y_{bo}-T_{bo})^2,
\]

\[
\boxed{\nabla_{\hat Y}L=
\frac{2}{BO}(\hat Y-T)}.
\]

Nếu tự định nghĩa `L=\frac{1}{2B}\|\hat Y-T\|_F^2`, gradient là `(\hat Y-T)/B`. Hai hàm khác nhau ở hệ số phụ thuộc `O`. Để tái lập thí nghiệm, phải ghi rõ **loss formula** và `reduction`.

### 5.2. Softmax kết hợp cross-entropy

Với một mẫu, logits `z\in\mathbb R^C`, nhãn đúng `t` là chỉ số lớp `0,\ldots,C-1`, và `p=\operatorname{softmax}(z)`:

\[
L=-\log p_t.
\]

Một cách viết tương đương, thuận tiện cho tính toán ổn định:

\[
L=-z_t+\log\sum_{j=1}^{C}e^{z_j}.
\]

Lấy đạo hàm theo mỗi logit `z_j`:

\[
\frac{\partial L}{\partial z_j}
=\frac{e^{z_j}}{\sum_k e^{z_k}}-\mathbf1[j=t]
=p_j-\mathbf1[j=t].
\]

Nếu `e_t` là vector one-hot của lớp thật:

\[
\boxed{\nabla_zL=p-e_t}.
\]

Với `B` mẫu và loss **mean theo batch**, các logits `Z\in\mathbb R^{B\times C}`, xác suất `P=\operatorname{softmax}(Z,\mathrm{dim}=1)`, nhãn one-hot `Y`:

\[
\boxed{\nabla_ZL=\frac{P-Y}{B}}.
\]

Đây là kết quả của **softmax và cross-entropy kết hợp**. Không nhân thêm một lần Jacobian softmax vào `(P-Y)/B`; làm vậy sẽ nhân đạo hàm hai lần.

Trong PyTorch, `nn.CrossEntropyLoss` nhận **logits chưa softmax**. Với target dạng chỉ số lớp, `targets` có shape `(B,)` và kiểu `torch.long`. Nếu có `class weights`, `ignore_index`, label smoothing hoặc target dạng phân phối xác suất, công thức tính trọng số/chuẩn hóa phải điều chỉnh cho phù hợp; `(P-Y)/B` là trường hợp chuẩn **không trọng số, class index, mean và không bỏ qua mẫu**.

Ví dụ một mẫu nhị phân hai logits `z=(\log 3,0)` có `p=(0.75,0.25)`. Nếu lớp thật là lớp thứ nhất (`t=0`), gradient là `(-0.25,0.25)`. Optimizer sẽ tăng logit của lớp thật và giảm logit của lớp còn lại trong bước giảm loss cục bộ.

### 5.3. Binary cross-entropy kết hợp sigmoid

Với **một logit** `z`, `p=\sigma(z)` và nhãn `y\in\{0,1\}`:

\[
L=-y\log p-(1-y)\log(1-p).
\]

Áp dụng quy tắc dây chuyền:

\[
\frac{\partial L}{\partial z}
=\frac{\partial L}{\partial p}
\frac{\partial p}{\partial z}
=\left(-\frac y p+\frac{1-y}{1-p}\right)p(1-p)
=\boxed{p-y}.
\]

Với `B` mẫu và `nn.BCEWithLogitsLoss(reduction="mean")` cho logits shape `(B,)`:

\[
\nabla_ZL=\frac{\sigma(Z)-Y}{B}.
\]

Khi dùng logits shape `(B,1)`, kết quả vẫn chia cho `B` vì tổng số phần tử là `B`. Với bài toán đa nhãn logits `(B,C)` và BCE reduction `mean`, tổng số phần tử là `BC`; gradient chuẩn không trọng số là `(\sigma(Z)-Y)/(BC)`.

**Không dùng sigmoid trước `BCEWithLogitsLoss`.** Hàm này đã tích hợp phép biến đổi sigmoid trong một cách tính ổn định số. Tương tự, không dùng softmax trước `CrossEntropyLoss` trong cách dùng chuẩn.

Nếu đặt `pos_weight=q` trong BCE cho nhãn cứng:

\[
\frac{\partial\ell_q}{\partial z}=
\begin{cases}
q\bigl(\sigma(z)-1\bigr),&y=1,\\
\sigma(z),&y=0.
\end{cases}
\]

`pos_weight` làm thay đổi đóng góp của lớp positive và độ lớn gradient. Với `reduction="mean"`, `BCEWithLogitsLoss` chia cho **số phần tử**, không phải tổng `pos_weight`.

### 5.4. Bảng chọn loss và đạo hàm đầu ra

| Bài toán | Đầu ra mô hình | Nhãn | Loss thường dùng | Gradient đầu ra trong thiết lập chuẩn |
|---|---|---|---|---|
| Hồi quy một đầu ra | `\hat y:(B,1)` float | `t:(B,1)` float | `MSELoss(mean)` | `2(\hat y-t)/B` |
| Hồi quy `O` đầu ra | `\hat Y:(B,O)` | `T:(B,O)` | `MSELoss(mean)` | `2(\hat Y-T)/(BO)` |
| Phân loại `C` lớp | Logits `(B,C)` | Class index `(B,)` long | `CrossEntropyLoss(mean)` | `(P-Y_{\mathrm{onehot}})/B` |
| Nhị phân một logit | Logits `(B,)` | Float 0/1 `(B,)` | `BCEWithLogitsLoss(mean)` | `(\sigma(Z)-Y)/B` |
| Đa nhãn độc lập | Logits `(B,C)` | Float 0/1 `(B,C)` | `BCEWithLogitsLoss(mean)` | `(\sigma(Z)-Y)/(BC)` |

Bảng giả định không có trọng số theo lớp/mẫu, mask, `ignore_index` hay reduction tùy chỉnh. **Accuracy, F1, BLEU, IoU** và các metric đánh giá khác thường không khả vi theo cách trực tiếp hoặc không được dùng làm loss để backward; cần xác định rõ phép tính nào thực sự sinh gradient cho optimizer.

## 6. Ghép các gradient để lan truyền ngược qua MLP hai tầng

Xét một MLP phân loại `C` lớp với `B` mẫu, đầu vào `D` chiều, tầng ẩn `H` neuron:

\[
X:(B,D),\quad W_1:(H,D),\quad b_1:(H),
\]
\[
Z_1=XW_1^\mathsf T+b_1:(B,H),
\quad A_1=\operatorname{ReLU}(Z_1):(B,H),
\]
\[
W_2:(C,H),\quad b_2:(C),
\quad Z_2=A_1W_2^\mathsf T+b_2:(B,C).
\]

Dùng `CrossEntropyLoss` không trọng số, trung bình `B` mẫu và nhãn class index.

**Bước 1 — Backward từ loss tới logits:**

\[
G_2=\nabla_{Z_2}L
=\frac{\operatorname{softmax}(Z_2,\mathrm{dim}=1)-Y_{\mathrm{onehot}}}{B}.
\]

**Bước 2 — Backward qua linear layer thứ hai:**

\[
\nabla_{W_2}L=G_2^\mathsf TA_1:(C,H),
\qquad
\nabla_{b_2}L=\sum_b(G_2)_{b,:}:(C).
\]

\[
G_{A_1}=\nabla_{A_1}L=G_2W_2:(B,H).
\]

**Bước 3 — Backward qua ReLU:**

\[
G_1=\nabla_{Z_1}L
=G_{A_1}\odot\mathbf1[Z_1>0]:(B,H).
\]

**Bước 4 — Backward qua linear layer thứ nhất:**

\[
\nabla_{W_1}L=G_1^\mathsf TX:(H,D),
\qquad
\nabla_{b_1}L=\sum_b(G_1)_{b,:}:(H).
\]

Nếu cần gradient để truyền sang một tầng trước đó:

\[
\nabla_XL=G_1W_1:(B,D).
\]

Tất cả công thức chỉ dùng một phép nhân ma trận, một phép giảm trục hoặc nhân theo phần tử. Chúng là phần lõi của nhiều mạng nơ-ron lớn hơn; framework tự động tổ chức thứ tự backward trên đồ thị tính toán.

### 6.1. Kiểm tra độ nhất quán shape

| Tín hiệu | Shape | Ý nghĩa |
|---|---|---|
| `G_2` | `(B,C)` | Gradient của loss theo logits |
| `G_2^\mathsf TA_1` | `(C,H)` | Gradient của trọng số tầng 2 |
| `G_2W_2` | `(B,H)` | Gradient tới activation tầng 1 |
| `G_1` | `(B,H)` | Gradient sau khi qua ReLU |
| `G_1^\mathsf TX` | `(H,D)` | Gradient trọng số tầng 1 |
| `G_1W_1` | `(B,D)` | Gradient trở về đầu vào |

Nếu một phép nhân không tương thích shape, cần xem lại **thứ tự nhân và chuyển vị** trước khi sửa `reshape`. `reshape` chỉ đổi cách nhóm phần tử, không có nghĩa tự động sửa được lỗi quy ước đạo hàm.

### 6.2. Hàm kích hoạt trong mạng nhiều tầng và độ lớn gradient

Trong mạng sâu, gradient theo đầu vào là tích liên tiếp của các **Jacobian chuyển vị**. Khi nhiều Jacobian có chuẩn nhỏ, gradient có thể **biến mất**; khi có những hướng bị khuếch đại qua nhiều tầng, gradient có thể **bùng nổ**. Sigmoid/tanh bão hòa làm đạo hàm nhỏ; trọng số có trị riêng/giá trị kỳ dị lớn, khởi tạo không thích hợp hoặc chuỗi thời gian dài cũng ảnh hưởng độ lớn gradient.

ReLU, residual connection, normalization, khởi tạo phù hợp và gradient clipping là những công cụ có thể giúp dòng gradient ổn định trong một số kiến trúc. Chúng không bảo đảm gradient luôn tốt cho mọi mô hình. Phải kiểm tra thống kê gradient thực tế theo tầng và theo thời gian, không suy luận chỉ từ tên activation.

## 7. Ví dụ tính tay từ forward đến cập nhật trọng số

Xét **một neuron** với ReLU và hàm mất mát bình phương có hệ số `1/2`:

\[
x=\begin{bmatrix}1\\2\end{bmatrix},
\quad
w=\begin{bmatrix}2\\-1\end{bmatrix},
\quad b=0.5,\quad t=1.5.
\]

Forward:

\[
z=w^\mathsf Tx+b=2\cdot1+(-1)\cdot2+0.5=0.5,
\]

\[
a=\operatorname{ReLU}(z)=0.5,\qquad
L=\frac12(a-t)^2
=\frac12(0.5-1.5)^2=0.5.
\]

Backward từ loss:

\[
\frac{\partial L}{\partial a}=a-t=-1.
\]

Vì `z=0.5>0`, đạo hàm ReLU là 1:

\[
\delta=\frac{\partial L}{\partial z}
=\frac{\partial L}{\partial a}\operatorname{ReLU}'(z)
=-1.
\]

Gradient theo tham số và đầu vào:

\[
\frac{\partial L}{\partial w}=\delta x
=\begin{bmatrix}-1\\-2\end{bmatrix},
\quad
\frac{\partial L}{\partial b}=-1,
\quad
\frac{\partial L}{\partial x}=\delta w
=\begin{bmatrix}-2\\1\end{bmatrix}.
\]

Giả sử dùng gradient descent với learning rate `\eta=0.1`:

\[
w_{\mathrm{new}}
=w-0.1\nabla_w L
=\begin{bmatrix}2.1\\-0.8\end{bmatrix},
\qquad
b_{\mathrm{new}}=0.6.
\]

Forward lại trên **cùng mẫu**:

\[
z_{\mathrm{new}}=2.1\cdot1-0.8\cdot2+0.6=1.1,
\qquad
L_{\mathrm{new}}=\tfrac12(1.1-1.5)^2=0.08.
\]

Loss giảm từ `0.5` xuống `0.08` sau một bước. Đây là ví dụ địa phương với bước học hợp lý, **không phải chứng minh** rằng gradient descent sẽ làm loss giảm ở mọi bước hoặc với mọi learning rate.

**Tự kiểm tra:** nếu thay dữ liệu để `z<0`, ReLU tạo `a=0` và `\operatorname{ReLU}'(z)=0`, nên gradient theo `w,b,x` đi qua neuron này bằng 0 tại mẫu đó dù `a-t` có thể khác 0.

## 8. Thực hành PyTorch: kiểm tra gradient của linear layer

`torch.autograd` theo dõi các phép toán được thực hiện trên tensor với `requires_grad=True` và xây dựng backward từ các quy tắc đạo hàm. Ví dụ sau khớp hoàn toàn với ma trận ở mục 3.3.

```python
import torch

X = torch.tensor(
    [[1.0, 2.0],
     [3.0, 4.0]],
    requires_grad=True
)
W = torch.tensor(
    [[2.0, -1.0],
     [0.5, 1.0]],
    requires_grad=True
)
b = torch.tensor([0.0, 1.0], requires_grad=True)

G = torch.tensor([
    [1.0, -1.0],
    [2.0, 0.0],
])

Z = X @ W.T + b                   # (2, 2)
loss = (Z * G).sum()              # scalar; dloss/dZ = G
loss.backward()

with torch.no_grad():
    manual_dW = G.T @ X
    manual_db = G.sum(dim=0)
    manual_dX = G @ W

    assert torch.allclose(W.grad, manual_dW)
    assert torch.allclose(b.grad, manual_db)
    assert torch.allclose(X.grad, manual_dX)

    assert torch.allclose(
        W.grad, torch.tensor([[7.0, 10.0], [-1.0, -2.0]])
    )
    assert torch.allclose(
        X.grad, torch.tensor([[1.5, -2.0], [4.0, -2.0]])
    )

print("Z:", Z.detach())
print("dL/dW:", W.grad)
print("dL/db:", b.grad)
print("dL/dX:", X.grad)
```

Chương trình minh họa ba điểm:

- `W.grad` có cùng shape `(O,D)` với `W`; `b.grad` có cùng shape với `b`.
- `X.grad` chỉ được lưu ở đây vì `X` được khai báo `requires_grad=True`. Trong huấn luyện thông thường, dữ liệu đầu vào không nhất thiết cần lưu gradient.
- `G` có thể đến từ bất kỳ thành phần nào phía sau linear layer. Nhờ vậy công thức gradient linear layer không phụ thuộc chi tiết của loss cuối cùng.

**Lưu ý:** `loss.backward()` tích lũy vào thuộc tính `.grad` của các **leaf tensor** đang theo dõi gradient. Nếu gọi backward nhiều lần cho các bước train mà không xóa gradient có chủ đích, `.grad` sẽ chứa tổng gradient tích lũy.

## 9. Thực hành PyTorch: tính tay backward của MLP và đối chiếu autograd

Ví dụ sau dùng ReLU, hai linear layer và cross-entropy. Ta tự tính `G_2`, `G_1`, gradient của các trọng số/bias theo công thức rồi so sánh với `torch.autograd`. Dùng seed cố định để người học chạy lại cùng các tensor ban đầu trên cùng môi trường.

```python
import torch
import torch.nn.functional as F

torch.manual_seed(17)

B, D, H, C = 4, 3, 5, 2
X = torch.randn(B, D)
targets = torch.tensor([0, 1, 0, 1], dtype=torch.long)

W1 = torch.randn(H, D, requires_grad=True)
b1 = torch.randn(H, requires_grad=True)
W2 = torch.randn(C, H, requires_grad=True)
b2 = torch.randn(C, requires_grad=True)

# Forward
Z1 = X @ W1.T + b1                      # (B, H)
A1 = F.relu(Z1)                         # (B, H)
Z2 = A1 @ W2.T + b2                     # (B, C)
loss = F.cross_entropy(Z2, targets)     # mean trên B mẫu

# Gradient do autograd tính
loss.backward()

# Tự suy ra gradient từ cùng trạng thái forward.
with torch.no_grad():
    P = torch.softmax(Z2.detach(), dim=1)
    Y_onehot = F.one_hot(targets, num_classes=C).to(P.dtype)

    G2 = (P - Y_onehot) / B
    grad_W2 = G2.T @ A1.detach()
    grad_b2 = G2.sum(dim=0)

    G_A1 = G2 @ W2.detach()
    G1 = G_A1 * (Z1.detach() > 0).to(G_A1.dtype)
    grad_W1 = G1.T @ X
    grad_b1 = G1.sum(dim=0)

    assert grad_W2.shape == W2.shape
    assert grad_b2.shape == b2.shape
    assert grad_W1.shape == W1.shape
    assert grad_b1.shape == b1.shape

    assert torch.allclose(grad_W2, W2.grad, atol=1e-5, rtol=1e-5)
    assert torch.allclose(grad_b2, b2.grad, atol=1e-5, rtol=1e-5)
    assert torch.allclose(grad_W1, W1.grad, atol=1e-5, rtol=1e-5)
    assert torch.allclose(grad_b1, b1.grad, atol=1e-5, rtol=1e-5)

print("Loss:", float(loss.detach()))
print("Các gradient tính tay khớp với autograd.")
```

**Vì sao dùng `detach()` trong khối tính tay?** Để so sánh với giá trị forward đã có mà không tạo thêm đồ thị đạo hàm; khối `torch.no_grad()` cũng đảm bảo các phép tính đối chiếu không được autograd ghi lại.

Nếu thay `F.relu` bằng `torch.tanh`, cần đổi:

\[
G_1=G_{A_1}\odot(1-A_1^2).
\]

Nếu thay `F.cross_entropy` bằng một loại loss khác, phải đổi **gradient khởi đầu `G_2`** theo đúng loss đó. Phần còn lại của chain rule vẫn giữ cấu trúc.

## 10. Autograd, optimizer và các tình huống dễ nhầm

### 10.1. `backward()` khác `optimizer.step()`

Một bước huấn luyện chuẩn:

```python
model.train()

for features, targets in train_loader:
    features = features.to(device)
    targets = targets.to(device)

    optimizer.zero_grad(set_to_none=True)
    logits = model(features)
    loss = criterion(logits, targets)
    loss.backward()
    optimizer.step()
```

Lệnh `zero_grad` loại bỏ gradient cũ; `backward` tính gradient của loss hiện tại theo tham số; `step` mới áp dụng quy tắc cập nhật của optimizer. `model.train()` chuyển các lớp như Dropout, BatchNorm sang chế độ huấn luyện, **không** có nghĩa tự chạy backward.

Khi đánh giá:

```python
model.eval()
with torch.inference_mode():
    logits = model(features.to(device))
    predictions = logits.argmax(dim=1)
```

`model.eval()` thay đổi hành vi của một số lớp; `inference_mode()` không ghi đồ thị tự động đạo hàm. Hai thao tác phục vụ hai mục tiêu khác nhau.

### 10.2. Gradient accumulation

Nếu muốn mô phỏng batch lớn bằng nhiều micro-batch, có thể tích lũy gradient qua nhiều lần `backward` rồi mới gọi `optimizer.step`. Với `K` micro-batch **bằng nhau về kích thước và loss tính trung bình theo cùng quy ước**, một cách đơn giản là backward cho `loss/K` ở từng micro-batch.

Với micro-batch **không đều kích thước**, chia mỗi loss cho cùng `K` không tương đương với trung bình loss trên tất cả mẫu. Cần cân trọng số theo số mẫu (hoặc số token/pixel hợp lệ), đồng thời để ý loss reduction. Ví dụ với `N=\sum_k B_k` và loss từng micro-batch là trung bình trên `B_k` mẫu, gradient trung bình toàn nhóm được tạo bằng cách backward cho `L_k(B_k/N)`.

Không nên gọi `optimizer.zero_grad()` giữa các micro-batch nếu mục tiêu là tích lũy. Ngược lại, nếu vô tình bỏ `zero_grad()` trong vòng train thường, trọng số sẽ được cập nhật bằng gradient của nhiều batch mà không có hệ số chuẩn hóa mong muốn.

### 10.3. Leaf tensor, detach và ngắt đồ thị

- Tham số `nn.Parameter` thường là leaf tensor có `requires_grad=True`, và `.grad` được lưu sau backward.
- Tensor trung gian như `Z1` hoặc `A1` không mặc định lưu `.grad`; có thể gọi `retain_grad()` khi cần debug, nhưng phải chú ý bộ nhớ.
- `tensor.detach()` trả về tensor tách khỏi đồ thị hiện tại; `tensor.item()` chuyển scalar sang số Python. Nếu dùng những phép này trên đường tính loss cần gradient, sẽ **cắt đường truyền đạo hàm**.
- `torch.no_grad()` và `torch.inference_mode()` phù hợp với suy luận, cập nhật tham số thủ công trong phạm vi kiểm soát hoặc mã kiểm tra; không dùng bừa trong forward huấn luyện cần backward.
- Một số phép sửa tensor tại chỗ (in-place) có thể làm thay đổi giá trị mà autograd cần lưu cho backward, dẫn tới lỗi version counter hoặc gradient không như kỳ vọng. Nên ưu tiên phép toán rõ ràng khi debug.

### 10.4. Gradient clipping

Nếu norm gradient rất lớn, có thể giới hạn chuẩn gradient trước bước optimizer:

```python
optimizer.zero_grad(set_to_none=True)
loss = criterion(model(features), targets)
loss.backward()

total_norm = torch.nn.utils.clip_grad_norm_(
    model.parameters(), max_norm=1.0
)
optimizer.step()
```

`clip_grad_norm_` thay đổi độ lớn gradient khi cần để hạn chế bước cập nhật quá lớn. Nó **không** sửa một công thức gradient sai và không bảo đảm đạt nghiệm tối ưu. Nếu dùng mixed precision kèm gradient scaling, cần unscale gradient đúng cách trước khi clipping.

## 11. Kiểm tra gradient bằng sai phân hữu hạn

Ngoài so sánh với autograd, có thể ước lượng đạo hàm của hàm scalar trơn bằng **sai phân trung tâm**:

\[
\frac{\partial L}{\partial \theta_i}
\approx \frac{L(\theta+\epsilon e_i)-L(\theta-\epsilon e_i)}
{2\epsilon}.
\]

Sai phân chỉ thay đổi một thành phần tham số mỗi lần, giữ các thành phần khác cố định. Với `\epsilon` quá lớn, sai số xấp xỉ cao; quá nhỏ, sai số làm tròn có thể lấn át. Vì thế gradient checking thường dùng **float64**, một `\epsilon` phù hợp và mô hình thật nhỏ.

Ví dụ kiểm tra trọng số `w_1=2` của neuron ở mục 7, giữ `w_2=-1`, `b=0.5`, `x=(1,2)` và `t=1.5`:

```python
def loss_for_w1(w1):
    z = w1 * 1.0 + (-1.0) * 2.0 + 0.5
    a = max(0.0, z)
    return 0.5 * (a - 1.5) ** 2

epsilon = 1e-5
numerical = (
    loss_for_w1(2.0 + epsilon)
    - loss_for_w1(2.0 - epsilon)
) / (2.0 * epsilon)

analytical = -1.0
print("Sai phân trung tâm:", numerical)
print("Gradient giải tích:", analytical)
assert abs(numerical - analytical) < 1e-7
```

Gradient giải tích là `-1`; sai phân trung tâm phải xấp xỉ giá trị này.

**Giới hạn:** Không kỳ vọng kiểm tra sai phân khớp tại điểm không khả vi như `z=0` của ReLU; ở đó đạo hàm cổ điển không tồn tại và autograd dùng quy ước riêng. Trước khi so sánh, cần đưa mô hình về chế độ có phép tính xác định, không có dropout ngẫu nhiên hoặc augmentation thay đổi giữa hai lần đo.

Đối với phép toán tùy biến khả vi trong PyTorch, có thể dùng `torch.autograd.gradcheck` khi đầu vào kiểu `double` và các điều kiện của phép kiểm tra được đáp ứng. Kiểm tra này có thể tốn chi phí lớn trên mạng thực, nên chỉ dùng ở mức phép toán hoặc mô hình nhỏ.

## 12. Ứng dụng trong các loại mạng nơ-ron

Dù cấu trúc dữ liệu khác nhau, nguyên tắc nhận gradient từ phía sau rồi nhân với Jacobian của phép toán vẫn giữ nguyên.

| Loại dữ liệu/mô hình | Phép toán đầu vào/giữa mạng | Điểm cần để ý khi lan truyền gradient |
|---|---|---|
| Ảnh: CNN | Convolution, activation, pooling | Gradient đi qua kernel dùng chung trên các vị trí; gradient kernel cộng từ các vị trí đóng góp |
| Âm thanh | Spectrogram → linear/convolution/attention | Mask vùng padding; loss/gradient có thể cần chuẩn hóa theo số khung hợp lệ |
| Văn bản: Transformer | Embedding, linear projection, attention, FFN | Softmax attention có Jacobian ghép các vị trí; gradient qua residual được cộng theo nhánh |
| Chuỗi thời gian: RNN/LSTM | Phép biến đổi lặp theo thời gian | Backpropagation through time nhân nhiều Jacobian; dễ vanishing/exploding gradients |
| Đồ thị: GNN | Tổng hợp thông tin nút lân cận rồi linear/activation | Gradient phân phối qua cạnh và tổng hợp nút; cần xét mask và cách giảm loss theo nút/đồ thị |
| Phân đoạn ảnh | Logits theo pixel `(B,C,H,W)` | Gradient loss bị ảnh hưởng bởi reduction, `ignore_index` và tỷ lệ pixel mỗi lớp |

**Ví dụ về chia sẻ trọng số:** Trong CNN, cùng một kernel được dùng trên nhiều vị trí ảnh. Gradient của kernel phải **cộng** các đóng góp từ mọi vị trí nó tham gia. Trong embedding văn bản, khi cùng một token ID xuất hiện nhiều lần, gradient của hàng embedding tương ứng cũng tích lũy đóng góp từ những lần xuất hiện đó.

**Ví dụ về mask:** Khi học chuỗi có padding, nếu loss của token padding không được bỏ qua đúng cách, backward có thể đưa gradient từ dữ liệu không có ý nghĩa. Với `CrossEntropyLoss(ignore_index=...)`, số phần tử dùng để giảm loss và các trọng số phải theo đúng quy tắc loss đang sử dụng. Điều này ảnh hưởng trực tiếp hệ số gradient.

## 13. Những lỗi gradient thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `weight.grad is None` | Tensor không có `requires_grad`, không phải leaf, bị detach, tham số không tham gia loss | Xem `requires_grad`, `grad_fn` và đường tính toán từ loss |
| Gradient luôn bằng 0 ở một lớp | ReLU bị chặn ở vùng âm, mask không hợp lệ, đường gradient bị ngắt | In pre-activation và tỷ lệ giá trị dương/âm, kiểm tra detach |
| Loss không giảm dù gradient tồn tại | Learning rate, chuẩn hóa, dữ liệu, nhãn hoặc optimizer cấu hình sai | Xem norm gradient, giá trị loss và kiểm tra một batch |
| Loss hoặc gradient là NaN/Inf | Log/exp không ổn định, số quá lớn, chia 0, precision thấp | Dùng loss tích hợp logits ổn định, kiểm tra `torch.isfinite` |
| Gradient bị chia quá nhỏ | Dùng mean loss rồi tự chia thêm batch size | Viết rõ loss formula và hệ số `1/B` tại từng bước |
| Gradient quá lớn qua nhiều tầng | Tích Jacobian khuếch đại, bước học/khởi tạo không phù hợp | Kiểm tra norm từng tầng, cân nhắc clipping |
| Backward lặp gây lỗi đồ thị bị giải phóng | Gọi backward nhiều lần trên cùng graph mà không tái tạo hoặc giữ graph đúng cách | Tạo forward mới mỗi bước; chỉ dùng `retain_graph=True` khi thực sự cần |
| Gradient sai do sửa in-place | Tensor trung gian bị sửa sau khi autograd lưu cho backward | Bỏ thao tác in-place, xác định phép toán gây lỗi |
| Gradient tích lũy không chủ ý | Quên `zero_grad` | Xóa gradient vào thời điểm phù hợp hoặc chuẩn hóa khi accumulation |
| CrossEntropy không đúng kết quả mong đợi | Đã softmax trước loss hoặc target sai format | Dùng logits `(B,C)` và target chỉ số `(B,)` trong thiết lập chuẩn |
| BCE một logit không khớp shape | Logits `(B,1)`, labels `(B,)` hoặc ngược lại | Đồng bộ hai shape và dtype float |
| Gradient kiểm tra số lệch gần ReLU 0 | Hàm không khả vi tại điểm gãy | Chọn điểm tránh chỗ gãy; dùng float64 cho finite difference |

Khi debug mô hình trong AI_DEEP_LEARNING, nên kiểm tra một chuỗi ngắn: **một batch → forward và shape → loss scalar hữu hạn → backward → gradient của từng tầng hữu hạn → optimizer step → kiểm tra lại loss**. Nếu batch rất nhỏ mà mô hình không thể giảm loss sau nhiều bước hợp lý, hãy kiểm tra đường gradient và nhãn trước khi thay kiến trúc lớn.

## 14. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Gradient một linear layer

Cho `x=(1,2)^\mathsf T`, `W=\begin{bmatrix}2&-1\\0.5&1\end{bmatrix}`, `b=(0,1)^\mathsf T` và gradient đầu ra `g=(1,-1)^\mathsf T`.

a. Tính `z=Wx+b`.  
b. Tính `\nabla_WL`, `\nabla_bL` và `\nabla_xL`.  
c. Kiểm tra shape của các gradient.

<details>
<summary>Đáp án đối chiếu bài 1</summary>

a. `z=(0,3.5)^\mathsf T`.  
b. `\nabla_WL=gx^\mathsf T=\begin{bmatrix}1&2\\-1&-2\end{bmatrix}`; `\nabla_bL=(1,-1)^\mathsf T`; `\nabla_xL=W^\mathsf Tg=(1.5,-2)^\mathsf T`.  
c. Lần lượt `(2,2)`, `(2,)` và `(2,)`, khớp `W,b,x`.

</details>

### Bài 2 — Qua ReLU và sigmoid

Cho `z=(-2,0,2)`, gradient upstream `g_a=(3,-4,5)`.

a. Tính gradient `g_z` qua ReLU theo quy ước PyTorch tại 0.  
b. Viết công thức gradient qua sigmoid.  
c. Giải thích vì sao hai kết quả khác nhau ở `z=-2`.

<details>
<summary>Đáp án đối chiếu bài 2</summary>

a. `g_z=(0,0,5)` vì ReLU' bằng 0 ở âm và tại 0 theo quy ước PyTorch, bằng 1 ở dương.  
b. `g_z=g_a\odot\sigma(z)(1-\sigma(z))`; có thể tính giá trị gần đúng nếu cần.  
c. ReLU cắt gradient hoàn toàn ở vùng âm; sigmoid vẫn có đạo hàm dương tại `z=-2`, dù nhỏ hơn đạo hàm gần 0.

</details>

### Bài 3 — MSE và hệ số chuẩn hóa

Cho `\hat Y=\begin{bmatrix}2&0\\1&3\end{bmatrix}`, `T=\begin{bmatrix}1&1\\0&1\end{bmatrix}` với `B=2` và `O=2`.

a. Tính loss và `\nabla_{\hat Y}L` của `nn.MSELoss(reduction="mean")`.  
b. Kết quả gradient thay đổi thế nào nếu định nghĩa `L=\frac{1}{2B}\|\hat Y-T\|_F^2`?

<details>
<summary>Đáp án đối chiếu bài 3</summary>

Hiệu `E=\hat Y-T=\begin{bmatrix}1&-1\\1&2\end{bmatrix}`, tổng bình phương `1+1+1+4=7`.  
a. MSE mean `=7/4=1.75`; gradient `2E/(BO)=E/2=\begin{bmatrix}0.5&-0.5\\0.5&1\end{bmatrix}`.  
b. Loss `=7/(2\cdot2)=1.75`, gradient `E/B=E/2`, trùng ví dụ này vì `O=2`. Với `O` khác 2, hai định nghĩa nói chung có hệ số gradient khác nhau.

</details>

### Bài 4 — Softmax–cross-entropy

Một mẫu có logits `z=(\log 3,0)`, target lớp `t=0`.

a. Tính xác suất softmax.  
b. Tính `\nabla_zL` của cross-entropy.  
c. Nếu batch gồm 4 mẫu và loss là trung bình, gradient đóng góp từ mẫu này có hệ số thế nào?

<details>
<summary>Đáp án đối chiếu bài 4</summary>

a. `p=(3/4,1/4)=(0.75,0.25)`.  
b. `\nabla_zL=p-e_0=(-0.25,0.25)`.  
c. Với loss trung bình không trọng số, đóng góp gradient theo logits của mẫu này `=(-0.0625,0.0625)` vì chia `B=4`.

</details>

### Bài 5 — BCEWithLogits và class weighting

Có 100 negative và 20 positive trong tập train. Một mẫu positive có sigmoid của logit là `p=0.2`.

a. Nếu dùng BCE không trọng số, gradient loss **của riêng mẫu** theo logit là bao nhiêu?  
b. Nếu đặt `pos_weight=100/20=5`, gradient của riêng mẫu trước reduction là bao nhiêu?  
c. Điều gì xảy ra với giá trị gradient khi `BCEWithLogitsLoss(reduction="mean")` áp dụng cho batch `B` mẫu cùng một logit mỗi mẫu?

<details>
<summary>Đáp án đối chiếu bài 5</summary>

a. `p-y=0.2-1=-0.8`.  
b. `q(p-1)=5(-0.8)=-4`.  
c. Với loss mean trên `B` phần tử, đóng góp của mẫu này được chia cho `B`. Thay `pos_weight` có thể làm tăng biên độ gradient positive và ảnh hưởng learning rate phù hợp.

</details>

### Bài 6 — Truy vết shape của MLP

Một mini-batch `X` có shape `(32,10)`, tầng ẩn 16 neuron ReLU, tầng cuối 3 logits và `CrossEntropyLoss` mean.

a. Xác định shape `W_1,W_2,Z_1,A_1,Z_2`.  
b. Xác định shape `G_2,G_1,\nabla_{W_2}L,\nabla_{W_1}L`.  
c. Nêu một lỗi sai thường gặp khi tính `\nabla_{W_2}L`.

<details>
<summary>Đáp án đối chiếu bài 6</summary>

a. `W_1:(16,10)`, `W_2:(3,16)`, `Z_1,A_1:(32,16)`, `Z_2:(32,3)`.  
b. `G_2:(32,3)`, `G_1:(32,16)`, `\nabla_{W_2}L=G_2^\mathsf TA_1:(3,16)` và `\nabla_{W_1}L=G_1^\mathsf TX:(16,10)`.  
c. Dùng `A_1^\mathsf TG_2` sẽ có shape `(16,3)`, tức không khớp shape `W_2:(3,16)` theo quy ước lưu trọng số của PyTorch.

</details>

### Bài 7 — Tìm bug trong vòng train

Đoạn mã:

```python
for x, y in train_loader:
    logits = model(x)
    loss = criterion(logits.detach(), y)
    loss.backward()
    optimizer.step()
```

Hãy chỉ ra ít nhất ba vấn đề và viết lại thứ tự các thao tác đúng.

<details>
<summary>Đáp án đối chiếu bài 7</summary>

`logits.detach()` ngắt đường gradient từ loss về mô hình; nếu không còn tensor nào có `requires_grad` tham gia loss, `loss.backward()` sẽ lỗi. Mã thiếu `optimizer.zero_grad()` nên có nguy cơ tích lũy gradient cũ, thiếu xử lý device của `x,y` và chưa đặt chế độ `model.train()` trong phạm vi phù hợp. Bản chuẩn là: `model.train()`, chuyển batch về device, `optimizer.zero_grad(set_to_none=True)`, `logits=model(x)`, `loss=criterion(logits,y)`, `loss.backward()`, rồi `optimizer.step()`.

</details>

### Bài 8 — Thiết kế kiểm chứng gradient

Một người học cài hàm kích hoạt tùy biến và thấy gradient do autograd khác kết quả sai phân trung tâm tại `z=0`, nơi hàm có điểm gãy. Có thể kết luận cài đặt autograd sai không? Đề xuất cách kiểm chứng hợp lý.

<details>
<summary>Gợi ý đối chiếu bài 8</summary>

Không thể kết luận ngay vì đạo hàm cổ điển tại điểm gãy có thể không tồn tại. Cần nêu rõ quy ước đạo hàm tại điểm đó, thử gradient check ở các điểm trơn hai phía, dùng float64, `\epsilon` phù hợp và mô hình nhỏ có phép tính xác định. Sau đó so sánh gradient giải tích với autograd; nếu chỉ lệch tại điểm không khả vi thì điều đó có thể phù hợp với cách chọn dưới đạo hàm của framework.

</details>

## 15. Ghi nhớ khi thiết kế và đánh giá mô hình

Có ba quy tắc nền tảng cần mang sang mọi thí nghiệm AI_DEEP_LEARNING:

1. **Backward bắt đầu từ hàm mất mát cụ thể.** Gradient của MSE, cross-entropy hay BCE khác nhau, và hệ số reduction/weighting nằm ngay trong tín hiệu gradient đầu tiên.
2. **Mỗi phép toán chỉ truyền phần gradient mà nó chịu trách nhiệm.** Linear layer dùng nhân ma trận và tổng theo batch; activation theo phần tử dùng nhân Hadamard; softmax ghép các chiều lớp; nhánh đồ thị chia gradient thành các đóng góp rồi cộng lại.
3. **Kiểm tra shape, dtype, scale và giá trị gradient trước khi kết luận về thuật toán tối ưu.** Một kết quả train kém có thể do dữ liệu, nhãn, loss normalization, learning rate, đường backward bị ngắt hoặc kiến trúc không phù hợp. Không nên quy mọi hiện tượng cho SGD hay Adam chỉ từ loss curve.

Khi nắm rõ gradient của linear layer, hàm kích hoạt và hàm mất mát, người học có thể đọc hiểu quá trình học biểu diễn ở CNN, RNN, Transformer và GNN; kiểm chứng autograd; nhận diện lỗi toán học trước khi chạy thí nghiệm lớn; và so sánh kiến trúc hay phương pháp tối ưu dựa trên bằng chứng huấn luyện và đánh giá đáng tin cậy.
