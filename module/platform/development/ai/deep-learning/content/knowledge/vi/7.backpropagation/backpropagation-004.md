# Vectorization của forward pass và backward pass theo batch

Khi huấn luyện mạng nơ-ron, ta thường xử lý hàng chục hoặc hàng nghìn mẫu trong một **minibatch**. Về mặt toán học, có thể chạy từng mẫu rồi cộng gradient. Tuy nhiên, thực hiện hàng nghìn vòng lặp Python tách rời vừa khó tận dụng CPU/GPU, vừa làm mã phức tạp. **Vectorization (vector hóa)** thay các phép tính lặp giống nhau bằng các phép toán tensor theo lô như nhân ma trận, broadcast, tổng theo chiều và các phép tính từng phần tử.

Trong chương **Lan truyền ngược** của module **AI_DEEP_LEARNING**, bài này giải thích chính xác cách vector hóa cả **forward pass** lẫn **backward pass**. Kết quả phục vụ việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; các công thức cũng giúp so sánh kiến trúc và phương pháp tối ưu qua thí nghiệm.

> Quy ước xuyên suốt: **mỗi mẫu là một hàng** của ma trận dữ liệu. Các công thức dưới đây giả sử minibatch gồm các mẫu độc lập trong phép tính forward, trừ những mục có nói rõ thành phần tương tác giữa các mẫu.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **xử lý theo batch**, **vector hóa** và **tích lũy gradient**.
2. Ghi đúng kích thước tensor khi vector hóa một lớp tuyến tính và một mạng nhiều lớp.
3. Suy ra gradient của trọng số, bias, đầu vào và logits bằng các phép toán ma trận.
4. Giải thích tại sao gradient theo bias phải **tổng qua batch** khi forward dùng broadcasting.
5. Kiểm tra gradient vector hóa bằng tính tay, autograd và cách tính theo từng mẫu.
6. Chọn đúng mẫu số của loss và xử lý padding, batch cuối, microbatch, BatchNorm hoặc các loss liên kết nhiều mẫu.
7. Vận dụng các quy tắc này với CNN, Transformer, dữ liệu âm thanh, chuỗi thời gian và GNN.

## 1. Tại sao phải vector hóa?

Với một mẫu \(\mathbf{x}\in\mathbb{R}^D\), một lớp tuyến tính tạo ra:

\[
\mathbf{z}=W\mathbf{x}+\mathbf{b},
\quad W\in\mathbb{R}^{H\times D},\quad
\mathbf{b}\in\mathbb{R}^{H}.
\]

Nếu có \(B\) mẫu, ta có thể viết:

~~~python
outputs = []
for x_i in batch:
    outputs.append(x_i @ weight.T + bias)
z = torch.stack(outputs, dim=0)
~~~

Ý tưởng trên đúng về mặt công thức cho lớp tuyến tính độc lập theo mẫu, nhưng vòng lặp ở Python phát sinh nhiều lời gọi phép toán nhỏ. Thay vào đó:

~~~python
z = batch @ weight.T + bias
~~~

Phép nhân ma trận thực hiện đồng thời \(B\) phép nhân tuyến tính, thường được thư viện tensor ánh xạ sang các kernel tối ưu cho phần cứng. Cách thứ hai cũng giúp viết backward theo ma trận, giảm sai sót khi tổng hợp gradient.

Ba khái niệm cần tách biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Batching** | Tập hợp nhiều mẫu thành một tensor có chiều batch | 32 ảnh có shape \([32,3,224,224]\). |
| **Vectorization** | Thực hiện phép tính cho nhiều phần tử/mẫu bằng phép toán tensor, tránh vòng lặp xử lý từng phần tử ở tầng Python | `X @ W.T + b` thay vòng lặp từng hàng của `X`. |
| **Gradient accumulation** | Cộng gradient của nhiều lần backward trước một lần cập nhật optimizer | Xử lý 4 microbatch, mỗi batch 8 mẫu, rồi mới `optimizer.step()`. |

Một batch lớn **không bảo đảm tự động nhanh hơn** nếu phép toán vẫn bị tách thành quá nhiều tác vụ nhỏ hoặc vượt giới hạn bộ nhớ. Ngược lại, mã đã vector hóa vẫn có thể xử lý nhiều microbatch để kiểm soát bộ nhớ.

## 2. Quy ước kích thước và chiều batch

Một bài toán phân loại với \(D\) đặc trưng đầu vào, \(H\) nơ-ron ẩn, \(C\) lớp và \(B\) mẫu dùng các ký hiệu:

| Ký hiệu | Shape | Ý nghĩa |
|---|---|---|
| \(X\) | \(B\times D\) | Mỗi hàng là một mẫu đầu vào. |
| \(W_1\) | \(H\times D\) | Trọng số từ đầu vào tới lớp ẩn. |
| \(\mathbf{b}_1\) | \(H\) | Bias lớp ẩn, dùng chung cho cả batch. |
| \(Z_1\) | \(B\times H\) | Pre-activation lớp ẩn. |
| \(A_1\) | \(B\times H\) | Activation lớp ẩn. |
| \(W_2\) | \(C\times H\) | Trọng số lớp đầu ra. |
| \(\mathbf{b}_2\) | \(C\) | Bias lớp đầu ra. |
| \(Z_2\) | \(B\times C\) | Logits của \(B\) mẫu. |
| \(y\) | \(B\) | Chỉ số lớp thật, một số nguyên cho mỗi mẫu. |
| \(P\) | \(B\times C\) | Xác suất dự đoán sau softmax theo chiều lớp. |
| \(L\) | Vô hướng | Loss đã tổng hợp theo quy ước đã chọn. |

Ở đây **batch là chiều 0**. Trong PyTorch, mô hình `nn.Linear(D, H)` có `weight` shape \([H,D]\) và `bias` shape \([H]\). Vì đầu vào chứa **vector hàng**, ta dùng `W.T` trong biểu thức `X @ W.T`.

Với các phép biến đổi giữ nguyên chiều batch, thành phần đầu tiên \(B\) không cần bằng nhau giữa các lần gọi; batch cuối cùng hoàn toàn có thể nhỏ hơn. Không nên gắn cứng kích thước \(B\) vào những phép reshape nếu không có lý do rõ ràng.

### 2.1. Sơ đồ luồng tensor

~~~mermaid
flowchart LR
    X["X: B × D"] --> M1["Matmul W1.T"]
    W1["W1: H × D"] --> M1
    M1 --> B1["Cộng bias b1"]
    b1["b1: H"] --> B1
    B1 --> R["ReLU"]
    R --> A["A1: B × H"]
    A --> M2["Matmul W2.T"]
    W2["W2: C × H"] --> M2
    M2 --> B2["Cộng bias b2"]
    b2["b2: C"] --> B2
    B2 --> Z["Z2: B × C"]
    Z --> Loss["Cross entropy trung bình theo B mẫu"]
    y["y: B"] --> Loss
~~~

Thay vì tạo một mô hình riêng cho mỗi mẫu, ta sử dụng **cùng trọng số** \(W_1,W_2\) và bias \(\mathbf{b}_1,\mathbf{b}_2\) cho toàn bộ batch. Vì trọng số được dùng lại ở mọi hàng, backward phải cộng đóng góp gradient từ mọi mẫu có liên quan.

## 3. Vector hóa forward của một lớp tuyến tính

Với \(X\in\mathbb{R}^{B\times D}\), \(W\in\mathbb{R}^{H\times D}\), \(\mathbf{b}\in\mathbb{R}^{H}\), forward theo batch là:

\[
\boxed{
Z=XW^\top+\mathbf{1}_B\mathbf{b}^\top
}
\quad\in\mathbb{R}^{B\times H}.
\]

\(\mathbf{1}_B\) là vector cột toàn số 1 có \(B\) phần tử. Phép nhân \(\mathbf{1}_B\mathbf{b}^\top\) lặp lại cùng bias cho tất cả hàng. Trong mã, ta dùng **broadcasting** thay vì tạo tường minh ma trận bias:

~~~python
# X: [B, D], weight: [H, D], bias: [H]
Z = X @ weight.T + bias     # [B, H]
~~~

Phần tử ở hàng \(i\), cột \(h\) là:

\[
Z_{ih}=\sum_{d=1}^{D}X_{id}W_{hd}+b_h.
\]

Nếu có hàm kích hoạt \(f\) áp dụng từng phần tử, forward tiếp tục là:

\[
A=f(Z),\qquad A_{ih}=f(Z_{ih}),
\]

như `A = torch.relu(Z)`. Không cần viết vòng lặp qua \(i\) hay \(h\).

### 3.1. Ví dụ số hai mẫu, hai đặc trưng

Cho:

\[
X=
\begin{bmatrix}1&2\\3&0\end{bmatrix},\quad
W=
\begin{bmatrix}1&0\\0&1\end{bmatrix},\quad
\mathbf{b}=
\begin{bmatrix}0\\0\end{bmatrix}.
\]

Ta có \(B=2,D=2,H=2\). Do \(W=I\):

\[
Z=XW^\top+\mathbf{b}
=\begin{bmatrix}1&2\\3&0\end{bmatrix}.
\]

Hàng đầu tiên là kết quả của \((1,2)\), hàng thứ hai của \((3,0)\). Đó là chính xác hai phép forward độc lập được ghép thành một phép nhân ma trận.

Nếu thay \(\mathbf{b}=(1,-1)^\top\), mọi hàng đều được cộng lần lượt \(+1\) vào chiều đầu và \(-1\) vào chiều thứ hai:

\[
Z=
\begin{bmatrix}2&1\\4&-1\end{bmatrix}.
\]

Broadcasting ở forward sẽ tạo **phép tổng theo hàng** khi tính gradient của bias ở backward.

## 4. Vector hóa backward cho lớp tuyến tính

Giả sử đã biết gradient của loss theo đầu ra lớp:

\[
G=\frac{\partial L}{\partial Z}
\in\mathbb{R}^{B\times H}.
\]

Khi \(Z=XW^\top+\mathbf{1}_B\mathbf{b}^\top\), quy tắc dây chuyền cho:

\[
\boxed{
\frac{\partial L}{\partial W}=G^\top X
}
\qquad\in\mathbb{R}^{H\times D},
\]

\[
\boxed{
\frac{\partial L}{\partial\mathbf{b}}
=\sum_{i=1}^{B}G_{i,:}
}
\qquad\in\mathbb{R}^{H},
\]

\[
\boxed{
\frac{\partial L}{\partial X}=GW
}
\qquad\in\mathbb{R}^{B\times D}.
\]

Ở đây \(G_{i,:}\) là hàng gradient của mẫu \(i\), còn phép tổng là tổng **theo chiều batch**. Các biểu thức không tự có thêm hệ số \(1/B\): hệ số trung bình batch phải đã nằm trong \(G\) nếu \(L\) là loss trung bình.

### 4.1. Suy ra gradient theo trọng số

Từng phần tử forward:

\[
Z_{ih}=\sum_d X_{id}W_{hd}+b_h.
\]

Đạo hàm loss theo \(W_{hd}\):

\[
\frac{\partial L}{\partial W_{hd}}
=\sum_{i=1}^{B}
\frac{\partial L}{\partial Z_{ih}}
\frac{\partial Z_{ih}}{\partial W_{hd}}
=\sum_{i=1}^{B}G_{ih}X_{id}.
\]

Biểu thức cuối là phần tử \((h,d)\) của \(G^\top X\). Vì vậy **nhân ma trận chính là phép cộng các đóng góp gradient của từng mẫu**.

### 4.2. Tại sao bias phải tổng gradient?

Mỗi \(b_h\) được dùng trong tất cả \(B\) phần tử \(Z_{1h},Z_{2h},\ldots,Z_{Bh}\), và:

\[
\frac{\partial Z_{ih}}{\partial b_h}=1.
\]

Do đó:

\[
\frac{\partial L}{\partial b_h}
=\sum_{i=1}^{B}
\frac{\partial L}{\partial Z_{ih}}
=\sum_{i=1}^{B}G_{ih}.
\]

Trong PyTorch:

~~~python
grad_W = G.T @ X    # [H, D]
grad_b = G.sum(0)   # [H], tổng theo batch
grad_X = G @ W      # [B, D]
~~~

Khi một tensor nhỏ được **broadcast** thành tensor lớn, gradient thường phải được **tổng qua các chiều đã broadcast** để quay lại shape gốc. Nếu còn những chiều nào được broadcast từ kích thước 1, các chiều đó cũng cần reduction tương ứng.

### 4.3. Tính tay toàn bộ forward và backward

Giữ \(X,W,\mathbf{b}\) ở ví dụ 3.1. Cho mục tiêu hồi quy:

\[
T=\begin{bmatrix}0&1\\1&0\end{bmatrix}.
\]

Định nghĩa **loss bình phương theo mẫu**, rồi lấy trung bình trên \(B\) mẫu:

\[
L=\frac{1}{2B}\sum_{i=1}^{B}
\sum_{h=1}^{H}(Z_{ih}-T_{ih})^2.
\]

Với \(B=2\):

\[
E=Z-T
=\begin{bmatrix}1&1\\2&0\end{bmatrix},
\quad
L=\frac14(1^2+1^2+2^2+0^2)=\boxed{1.5}.
\]

Lấy đạo hàm theo \(Z\):

\[
G=\frac{\partial L}{\partial Z}
=\frac{1}{B}(Z-T)
=\begin{bmatrix}0.5&0.5\\1&0\end{bmatrix}.
\]

Sau đó:

\[
\begin{aligned}
\frac{\partial L}{\partial W}
&=G^\top X
=\begin{bmatrix}0.5&1\\0.5&0\end{bmatrix}
\begin{bmatrix}1&2\\3&0\end{bmatrix}
=\boxed{\begin{bmatrix}3.5&1\\0.5&1\end{bmatrix}},\\
\frac{\partial L}{\partial\mathbf{b}}
&=G_{1,:}+G_{2,:}
=\boxed{\begin{bmatrix}1.5\\0.5\end{bmatrix}},\\
\frac{\partial L}{\partial X}
&=GW
=\boxed{\begin{bmatrix}0.5&0.5\\1&0\end{bmatrix}}.
\end{aligned}
\]

Có thể kiểm chứng riêng \(W_{11}\): mẫu 1 góp \(0.5\times1=0.5\); mẫu 2 góp \(1\times3=3\); tổng \(=3.5\). Nếu chỉ lấy trung bình hai đóng góp một lần nữa, sẽ ra \(1.75\), tức **đã chia batch hai lần**.

> Lưu ý về định nghĩa loss: công thức trên là \(\tfrac1B\sum_i\tfrac12\|Z_i-T_i\|_2^2\), không phải lúc nào cũng trùng `F.mse_loss(..., reduction="mean")`. Hàm MSE mặc định chia cho **tổng số phần tử** \(B\times H\). Khi \(H\neq2\), hai cách đặt hệ số nhìn chung khác nhau.

## 5. Truyền ngược qua hàm kích hoạt và nhiều lớp

Xét mạng hai lớp:

\[
\begin{aligned}
Z_1 &= XW_1^\top+\mathbf{1}_B\mathbf{b}_1^\top,
&& Z_1\in\mathbb{R}^{B\times H},\\
A_1 &= f(Z_1),
&& A_1\in\mathbb{R}^{B\times H},\\
Z_2 &= A_1W_2^\top+\mathbf{1}_B\mathbf{b}_2^\top,
&& Z_2\in\mathbb{R}^{B\times C}.
\end{aligned}
\]

Đầu vào: \(X\in\mathbb{R}^{B\times D}\). Tham số: \(W_1\in\mathbb{R}^{H\times D}\), \(\mathbf{b}_1\in\mathbb{R}^{H}\), \(W_2\in\mathbb{R}^{C\times H}\), \(\mathbf{b}_2\in\mathbb{R}^{C}\).

Giả sử đã có:

\[
\Delta_2=\frac{\partial L}{\partial Z_2}
\in\mathbb{R}^{B\times C}.
\]

Gradient ở lớp đầu ra:

\[
\begin{aligned}
\nabla_{W_2}L &= \Delta_2^\top A_1,\\
\nabla_{\mathbf{b}_2}L &= \sum_i \Delta_{2,i,:},\\
\frac{\partial L}{\partial A_1}&=\Delta_2W_2.
\end{aligned}
\]

Với hàm kích hoạt từng phần tử \(A_1=f(Z_1)\), gradient theo pre-activation là:

\[
\boxed{
\Delta_1=(\Delta_2W_2)\odot f'(Z_1)
}
\quad\in\mathbb{R}^{B\times H}.
\]

Ký hiệu \(\odot\) chỉ phép nhân từng phần tử. Cuối cùng:

\[
\boxed{
\nabla_{W_1}L=\Delta_1^\top X,\qquad
\nabla_{\mathbf{b}_1}L=\sum_i\Delta_{1,i,:},\qquad
\frac{\partial L}{\partial X}=\Delta_1W_1.
}
\]

Nếu \(f=\operatorname{ReLU}\), quy tắc đạo hàm sử dụng trong PyTorch là:

\[
f'(z)=
\begin{cases}
1,&z>0,\\
0,&z\le0.
\end{cases}
\]

Tại \(z=0\), ReLU không có đạo hàm cổ điển duy nhất; PyTorch sử dụng giá trị 0 theo quy ước trong backward.

### 5.1. Backward đi ngược luồng dữ liệu

~~~mermaid
flowchart RL
    L["L"] --> D2["Delta2: B × C"]
    D2 --> GW2["dW2 = Delta2.T @ A1"]
    D2 --> GB2["db2 = sum(Delta2, dim=0)"]
    D2 --> DA["dA1 = Delta2 @ W2"]
    DA --> D1["Delta1 = dA1 * f'(Z1)"]
    D1 --> GW1["dW1 = Delta1.T @ X"]
    D1 --> GB1["db1 = sum(Delta1, dim=0)"]
    D1 --> DX["dX = Delta1 @ W1"]
~~~

Các node trên mang đúng kích thước gradient của tensor tương ứng. Lưu ý **backward không cập nhật tham số**: nó tính \(\nabla_W L\) và \(\nabla_bL\), còn optimizer sử dụng chúng để tạo bước cập nhật.

### 5.2. Công thức tổng quát cho lớp thứ \(\ell\)

Đặt \(A_0=X\), và lớp \(\ell\) có \(H_\ell\) nơ-ron:

\[
Z_\ell=A_{\ell-1}W_\ell^\top+\mathbf{1}_B\mathbf{b}_\ell^\top,
\qquad A_\ell=f_\ell(Z_\ell).
\]

Đặt \(\Delta_\ell=\partial L/\partial Z_\ell\). Khi đó:

\[
\begin{aligned}
\nabla_{W_\ell}L &= \Delta_\ell^\top A_{\ell-1},\\
\nabla_{\mathbf{b}_\ell}L &= \Delta_\ell^\top \mathbf{1}_B,\\
\Delta_{\ell-1}
&=(\Delta_\ell W_\ell)\odot f'_{\ell-1}(Z_{\ell-1}).
\end{aligned}
\]

Công thức cuối áp dụng cho **lớp ẩn** trước đó có kích hoạt từng phần tử; đầu vào \(X\) không nhất thiết có hàm kích hoạt. Nếu một tensor được dùng trong nhiều nhánh (ví dụ residual connection), gradient từ mọi nhánh phải được cộng trước khi tiếp tục lùi.

## 6. Softmax và cross-entropy trong bài toán phân loại

Với logits \(Z_2\in\mathbb{R}^{B\times C}\), softmax được tính **theo chiều lớp**, không theo chiều batch:

\[
P_{ic}=\frac{\exp(Z_{2,ic})}
{\sum_{k=1}^{C}\exp(Z_{2,ik})}.
\]

Với nhãn lớp \(y_i\in\{0,\ldots,C-1\}\), loss cross entropy trung bình theo \(B\) mẫu là:

\[
\boxed{
L=-\frac1B\sum_{i=1}^{B}\log P_{i,y_i}.
}
\]

Đặt \(Y\in\mathbb{R}^{B\times C}\) là ma trận one-hot:
\(Y_{ic}=1\) nếu \(c=y_i\), ngược lại bằng 0. Khi dùng **cross entropy không trọng số, không label smoothing, không mask và reduction=mean**, đạo hàm theo logits có dạng:

\[
\boxed{
\Delta_2=\frac{\partial L}{\partial Z_2}
=\frac{P-Y}{B}.
}
\]

Hệ số \(1/B\) đã nằm trong \(\Delta_2\). **Không chia thêm \(B\)** khi tính \(\nabla W_2=\Delta_2^\top A_1\).

### 6.1. Vì sao có công thức \(P-Y\)?

Với một mẫu \(i\):

\[
\ell_i=-\log P_{i,y_i}
=-Z_{2,i,y_i}+
\log\Bigl(\sum_{k=1}^{C}e^{Z_{2,ik}}\Bigr).
\]

Lấy đạo hàm theo \(Z_{2,ic}\):

\[
\frac{\partial\ell_i}{\partial Z_{2,ic}}
=P_{ic}-\mathbb{1}[c=y_i].
\]

Vì \(L=\frac1B\sum_i\ell_i\), đạo hàm toàn batch thêm hệ số \(1/B\). Công thức vẫn đúng khi **batch có kích thước 1**.

### 6.2. Lưu ý ổn định số

Không nên tính \(\exp(z)\) rồi lấy log theo cách ngây thơ khi logits quá lớn. Trừ \(\max_c Z_{ic}\) trước khi softmax giúp ổn định; các thư viện cung cấp triển khai kết hợp theo phương pháp số ổn định.

Trong PyTorch, dùng trực tiếp logits với:

~~~python
logits = model(X)                # [B, C]
loss = torch.nn.functional.cross_entropy(logits, labels)
~~~

**Không** gọi `softmax` trước `cross_entropy`: hàm này nhận **logits thô** và tính toán phù hợp bên trong. Chỉ tạo \(P=\operatorname{softmax}(Z_2)\) khi cần suy ra đạo hàm thủ công, dự đoán xác suất hoặc phân tích kết quả.

Nếu dùng class weights, label smoothing, soft targets, `ignore_index` hoặc loss có công thức trung bình khác, \((P-Y)/B\) **không còn là công thức đầy đủ**. Cần suy lại đạo hàm theo đúng định nghĩa loss.

## 7. Bài thực hành PyTorch: đối chiếu gradient thủ công và autograd

Ví dụ này tạo một minibatch, chạy mạng hai lớp với ReLU và cross entropy, sau đó kiểm tra gradient từ công thức vector hóa có trùng gradient do autograd tính hay không.

Để giảm sai số số học khi đối chiếu, ví dụ dùng `torch.float64` trên CPU. Dữ liệu tổng hợp chỉ nhằm kiểm tra toán học, không dùng để kết luận chất lượng mô hình.

~~~python
import torch
import torch.nn.functional as F

torch.manual_seed(11)
dtype = torch.float64

B, D, H, C = 4, 3, 5, 3

X = torch.randn(B, D, dtype=dtype, requires_grad=True)
W1 = torch.randn(H, D, dtype=dtype, requires_grad=True)
b1 = torch.randn(H, dtype=dtype, requires_grad=True)
W2 = torch.randn(C, H, dtype=dtype, requires_grad=True)
b2 = torch.randn(C, dtype=dtype, requires_grad=True)
labels = torch.tensor([0, 2, 1, 2], dtype=torch.long)

# Forward đã vector hóa.
Z1 = X @ W1.T + b1
A1 = torch.relu(Z1)
Z2 = A1 @ W2.T + b2
loss = F.cross_entropy(Z2, labels, reduction="mean")

# Backward tham chiếu do PyTorch autograd tính.
loss.backward()

with torch.no_grad():
    # Với CE thông thường, gradient logits = (softmax - one_hot) / B.
    P = Z2.softmax(dim=1)
    Y = F.one_hot(labels, num_classes=C).to(dtype=dtype)
    delta2 = (P - Y) / B

    grad_W2 = delta2.T @ A1
    grad_b2 = delta2.sum(dim=0)

    grad_A1 = delta2 @ W2
    delta1 = grad_A1 * (Z1 > 0).to(dtype=dtype)

    grad_W1 = delta1.T @ X
    grad_b1 = delta1.sum(dim=0)
    grad_X = delta1 @ W1

# So sánh gradient từng tensor; shape đều phải trùng.
torch.testing.assert_close(grad_W2, W2.grad, rtol=1e-9, atol=1e-9)
torch.testing.assert_close(grad_b2, b2.grad, rtol=1e-9, atol=1e-9)
torch.testing.assert_close(grad_W1, W1.grad, rtol=1e-9, atol=1e-9)
torch.testing.assert_close(grad_b1, b1.grad, rtol=1e-9, atol=1e-9)
torch.testing.assert_close(grad_X, X.grad, rtol=1e-9, atol=1e-9)

print(f"loss={loss.item():.6f}")
print("Gradient vector hóa khớp autograd.")
print("Shapes:", W1.grad.shape, b1.grad.shape, W2.grad.shape, b2.grad.shape)
# Shapes: [5, 3], [5], [3, 5], [3]
~~~

**Điểm cần quan sát:**

- `X` có shape \([4,3]\), `Z1` có shape \([4,5]\), `Z2` có shape \([4,3]\).
- `delta2` có shape \([4,3]\), `delta1` có shape \([4,5]\).
- `grad_W2 = delta2.T @ A1` là \([3,5]\); `grad_W1 = delta1.T @ X` là \([5,3]\).
- Gradient của bias \([C]\) hoặc \([H]\) được cộng theo chiều 0.
- Tất cả gradient đã bao gồm phép **trung bình trên \(B=4\)** từ `F.cross_entropy(..., reduction="mean")`.

Nếu sử dụng dữ liệu hoặc loss khác, gradient thủ công cần được sửa cho khớp đúng phép toán mới. Chẳng hạn, khi thay ReLU bằng sigmoid, \((Z_1>0)\) phải đổi thành đạo hàm sigmoid; khi thay `reduction="mean"` thành `"sum"`, phải bỏ \(1/B\) trong \(\Delta_2\).

### 7.1. Kiểm tra riêng ví dụ MSE bằng tay

Dữ liệu ở mục 4.3 có thể kiểm tra bằng PyTorch:

~~~python
import torch

X = torch.tensor([[1.0, 2.0], [3.0, 0.0]],
                 dtype=torch.float64, requires_grad=True)
W = torch.eye(2, dtype=torch.float64, requires_grad=True)
b = torch.zeros(2, dtype=torch.float64, requires_grad=True)
target = torch.tensor([[0.0, 1.0], [1.0, 0.0]], dtype=torch.float64)

Z = X @ W.T + b
loss = 0.5 * (Z - target).square().sum(dim=1).mean()
loss.backward()

assert abs(loss.item() - 1.5) < 1e-12
torch.testing.assert_close(
    W.grad, torch.tensor([[3.5, 1.0], [0.5, 1.0]], dtype=torch.float64)
)
torch.testing.assert_close(
    b.grad, torch.tensor([1.5, 0.5], dtype=torch.float64)
)
torch.testing.assert_close(
    X.grad, torch.tensor([[0.5, 0.5], [1.0, 0.0]], dtype=torch.float64)
)
~~~

Ví dụ không sử dụng `F.mse_loss` để tránh thay đổi ngầm quy tắc lấy trung bình giữa các phần tử.

## 8. Từ gradient từng mẫu đến gradient theo batch

Giả sử loss toàn batch là trung bình của loss độc lập theo mẫu:

\[
L_B(\theta)=\frac1B\sum_{i=1}^B\ell_i(\theta).
\]

Do tính tuyến tính của đạo hàm:

\[
\boxed{\nabla_\theta L_B
=\frac1B\sum_{i=1}^B\nabla_\theta\ell_i.}
\]

Như vậy **cách vector hóa chuẩn** và **cách tính từng mẫu rồi cộng gradient với hệ số phù hợp** sẽ bằng nhau về mặt toán học khi:

1. Mỗi \(\ell_i\) chỉ phụ thuộc vào mẫu \(i\) và tham số chia sẻ \(\theta\).
2. Loss toàn batch thực sự được định nghĩa là trung bình cộng các loss đó.
3. Các phép toán giữa các mẫu không tạo thêm phụ thuộc chéo.

Về tính toán số, kết quả có thể chênh rất nhỏ do thứ tự cộng, kernel hoặc kiểu số dấu phẩy động khác nhau. Không nên yêu cầu so sánh bit tuyệt đối trên các phần cứng hoặc thiết lập khác nhau.

### 8.1. Chứng minh qua gradient lớp tuyến tính

Với \(G\) đã chứa hệ số trung bình batch, ta có:

\[
\nabla_W L=G^\top X
=\sum_{i=1}^{B}\mathbf{g}_i^\top\mathbf{x}_i
\]

trong đó \(\mathbf{g}_i\) là hàng \(i\) của \(G\). Mỗi hạng \(\mathbf{g}_i^\top\mathbf{x}_i\) là ma trận kích thước \(H\times D\), tức đóng góp của một mẫu; phép nhân ma trận cộng tất cả đóng góp này bằng một thao tác.

Một lớp được sử dụng cho nhiều bước trong một chuỗi cũng cộng đóng góp từ **các vị trí theo thời gian** hoặc token nếu cùng chia sẻ tham số. Việc chọn reduction quyết định có chia cho số token hợp lệ, số chuỗi hay số mẫu hay không.

### 8.2. Nguyên tắc chọn mẫu số đúng

| Loại loss | Mẫu số có thể phù hợp | Điều dễ sai |
|---|---|---|
| CE phân loại, mỗi ảnh một nhãn | Số ảnh hợp lệ \(B\) | Chia thêm \(B\) sau khi `mean` đã chia. |
| CE token có padding | Số token hợp lệ nếu định nghĩa loss theo token | Chia tổng loss cho \(B\times T\) gồm cả padding. |
| Loss chuỗi theo từng câu | Số câu hợp lệ nếu mỗi câu có trọng số ngang nhau | Vô tình cho câu dài trọng số lớn hơn khi muốn mỗi câu ngang nhau. |
| MSE đầu ra nhiều chiều | Số mẫu hoặc số phần tử, tùy định nghĩa | Không nhận ra `mean` mặc định có thể chia cho mọi phần tử. |
| Pixel-level segmentation | Số pixel hợp lệ hoặc cách trung bình theo ảnh, tùy mục tiêu | Để ảnh kích thước lớn áp đảo khi muốn trung bình theo ảnh. |
| Loss có class weights | Mẫu số theo quy ước của hàm loss, có thể là tổng trọng số | Giả định luôn chia số mẫu \(B\). |

**Mẫu số không phải chi tiết phụ:** nó ảnh hưởng độ lớn gradient, learning rate tương thích và cách đối chiếu giữa các cấu hình.

## 9. Gradient accumulation theo microbatch

Khi GPU không đủ bộ nhớ cho batch lớn, có thể chia batch thành các **microbatch**, thực hiện forward/backward nhiều lần và cập nhật tham số sau khi đã tổng hợp gradient.

Giả sử batch hiệu dụng có \(N=10\) mẫu, được chia thành microbatch 4 và 6 mẫu. Với loss trung bình trên mẫu:

\[
L_{\mathrm{full}}=\frac{1}{10}
\sum_{i=1}^{10}\ell_i.
\]

Nếu \(\overline L_1\) là trung bình loss của 4 mẫu và \(\overline L_2\) là trung bình của 6 mẫu:

\[
\boxed{
L_{\mathrm{full}}=\frac4{10}\overline L_1+
\frac6{10}\overline L_2.
}
\]

Tức gradient đúng là:

\[
\nabla L_{\mathrm{full}}
=\frac4{10}\nabla\overline L_1+
\frac6{10}\nabla\overline L_2.
\]

Dùng \((\overline L_1+\overline L_2)/2\) cho hai microbatch có số mẫu khác nhau **không tương đương** trung bình 10 mẫu.

### 9.1. Mã PyTorch tích lũy gradient đúng

~~~python
import torch
import torch.nn.functional as F
from torch import nn

torch.manual_seed(5)
model = nn.Linear(3, 2)
optimizer = torch.optim.SGD(model.parameters(), lr=0.01)

X = torch.randn(10, 3)
y = torch.randint(0, 2, (10,))
total_samples = len(y)

optimizer.zero_grad(set_to_none=True)

# Microbatch có 4 và 6 mẫu.
for X_micro, y_micro in [(X[:4], y[:4]), (X[4:], y[4:])]:
    logits = model(X_micro)

    # reduction="sum", sau đó chuẩn hóa theo tổng số mẫu.
    loss_sum = F.cross_entropy(logits, y_micro, reduction="sum")
    (loss_sum / total_samples).backward()

# Thực hiện đúng một lần cập nhật sau khi đã tích lũy.
optimizer.step()
~~~

Tương đương về toán học với `F.cross_entropy(model(X), y, reduction="mean")` rồi backward một lần cho lớp tuyến tính này, khi mọi phép tính và trạng thái tham số được giữ tương ứng. Sai số làm tròn vẫn có thể khác.

Với loss **trung bình theo microbatch**, cách tương đương là nhân \(\overline L_i\) với \(n_i/N\) trước backward. Nếu mỗi microbatch có đúng cùng số phần tử được tính loss, phép chia đều theo số microbatch là hợp lý; khi batch cuối khác kích thước hoặc loss có mask, phải dùng trọng số theo **mẫu số thực tế**.

### 9.2. Khi nào tích lũy gradient không giống batch lớn?

Có những phép toán liên kết các phần tử của batch:

- **BatchNorm ở chế độ train** tính mean/variance từ dữ liệu trong từng microbatch. Chia thành nhiều microbatch thay đổi các thống kê so với xử lý tất cả mẫu cùng lúc.
- **In-batch negatives** trong contrastive learning định nghĩa loss bằng quan hệ giữa các mẫu cùng batch; thay nhóm mẫu làm đổi tập negative và giá trị loss.
- **Loss theo cặp hoặc theo danh sách** cần tương tác giữa các mẫu; chia microbatch có thể bỏ mất các cặp xuyên microbatch.
- **Dropout/augmentation ngẫu nhiên** có thể tạo các giá trị khác giữa hai cách chạy nếu không kiểm soát lựa chọn ngẫu nhiên. Chênh số học còn phụ thuộc kernel.
- **Optimizer.step() giữa các microbatch** thay đổi tham số trước khi tính gradient cho phần còn lại; khi đó đây là nhiều bước cập nhật, không còn một batch hiệu dụng tương đương.

Vì vậy, đừng khẳng định mọi mô hình dùng gradient accumulation sẽ giống hoàn toàn batch lớn. Cần nêu rõ loại lớp, định nghĩa loss, cách lấy mẫu và điều kiện tái lập.

## 10. Vector hóa khi dữ liệu có chiều dài hoặc hình dạng khác nhau

Trong nhiều ứng dụng, các mẫu không có chiều dài giống nhau:

- Câu hoặc tài liệu có số token khác nhau.
- Đoạn âm thanh có số frame khác nhau.
- Chuỗi thời gian có số bước quan sát khác nhau.
- Đồ thị có số nút và cạnh khác nhau.

Để vector hóa, thường phải **padding**, **masking**, nhóm mẫu theo chiều dài tương tự (*bucketing*) hoặc dùng cấu trúc dữ liệu phân đoạn phù hợp.

### 10.1. Padding và mask

Giả sử chuỗi văn bản được padding đến chiều dài lớn nhất \(T\). Tensor đầu vào embedding có shape \([B,T,D]\), với mask \([B,T]\):

\[
M_{it}=
\begin{cases}
1,&\text{token thực},\\
0,&\text{padding}.
\end{cases}
\]

Nếu loss token ở vị trí \((i,t)\) là \(\ell_{it}\), một cách tổng hợp theo **tất cả token hợp lệ** là:

\[
\boxed{
L_{\mathrm{token}}=
\frac{\sum_{i=1}^{B}\sum_{t=1}^{T}M_{it}\ell_{it}}
{\sum_{i=1}^{B}\sum_{t=1}^{T}M_{it}},
}
\]

với mẫu số lớn hơn 0. Đây là **trung bình trên token hợp lệ**, có thể cho chuỗi dài đóng góp nhiều hơn chuỗi ngắn. Nếu yêu cầu mỗi chuỗi có trọng số bằng nhau, cần lấy trung bình loss trong từng chuỗi rồi trung bình qua các chuỗi có token hợp lệ.

Ví dụ dùng `ignore_index` cho padding trong bài toán dự đoán token:

~~~python
import torch
import torch.nn.functional as F

# logits: [B, T, V] với V là kích thước từ vựng
# targets: [B, T], padding có nhãn -100
B, T, V = 2, 4, 5
logits = torch.randn(B, T, V, requires_grad=True)
targets = torch.tensor([[1, 2, 3, -100],
                        [0, 4, -100, -100]])

valid_count = (targets != -100).sum()
if valid_count.item() == 0:
    raise ValueError("Không có token hợp lệ để tính loss")

loss_sum = F.cross_entropy(
    logits.reshape(-1, V),
    targets.reshape(-1),
    ignore_index=-100,
    reduction="sum",
)
loss = loss_sum / valid_count
loss.backward()
~~~

Với loss đã gộp **toàn batch**, gradient được chia theo số token hợp lệ chứ không theo \(B\). Khi thực hiện gradient accumulation trên nhiều microbatch, nếu muốn tương đương với loss trung bình token của batch hiệu dụng, cần dùng **tổng số token hợp lệ của toàn batch hiệu dụng** làm mẫu số.

Padding cũng phải được xử lý ở phép attention hoặc pooling thích hợp; chỉ mask loss không bảo đảm mọi phép biến đổi trung gian đều bỏ qua padding theo đúng yêu cầu.

### 10.2. Batching trên tensor nhiều chiều

Các phép toán nền tảng hỗ trợ vector hóa qua một hoặc nhiều chiều đầu:

- `nn.Linear` nhận tensor \([B,T,D]\) và áp dụng cùng phép biến đổi lên chiều cuối, trả \([B,T,H]\).
- `torch.matmul` thực hiện nhân ma trận theo batch và broadcasting ở các chiều đầu khi shape tương thích.
- `torch.bmm` nhân từng cặp ma trận của hai batch có shape \([B,N,M]\) và \([B,M,P]\), trả \([B,N,P]\); nó không thực hiện broadcasting.
- `nn.Conv2d` thường nhận \([B,C_{\mathrm{in}},H,W]\), với gradient trọng số đã tổng hợp ảnh hưởng từ mọi mẫu và vị trí không gian.
- Một số GNN gộp nhiều đồ thị bằng các bảng chỉ số nút/cạnh và phép tổng hợp theo phân đoạn; batch ở đây có thể là các đồ thị rời nhau trong một đồ thị lớn.

Cần xác định trục nào biểu diễn **mẫu**, **thời gian**, **kênh**, **vị trí**, **head**, hoặc **đặc trưng** trước khi dùng `sum`, `mean`, `softmax` hay phép nhân ma trận.

## 11. Ví dụ theo kiến trúc và loại dữ liệu

| Miền/kiến trúc | Forward được vector hóa | Backward theo batch cần lưu ý |
|---|---|---|
| **CNN cho ảnh** | Input \([B,C,H,W]\), tích chập trên batch và các vị trí ảnh. | Gradient kernel tổng hợp qua batch và các vị trí không gian; kích thước ảnh/augmentation làm thay đổi lượng tính toán. |
| **Âm thanh** | Spectrogram \([B,F,T]\) hoặc đặc trưng theo frame \([B,T,D]\). | Nếu pad theo thời gian, loss và pooling cần mask; độ dài đoạn ghi có thể khác. |
| **Transformer cho văn bản** | Các phép chiếu tuyến tính và attention theo batch/head/token. | Backward đi qua ma trận attention và residual; mask padding/causal phải đúng trục. |
| **Chuỗi thời gian** | Tensor \([B,T,D]\) qua lớp tuyến tính, tích chập 1D, attention hoặc RNN. | Tham số có thể được chia sẻ qua các bước thời gian; gradient cộng đóng góp qua thời gian và batch. |
| **GNN cho đồ thị** | Gom nhiều đồ thị, message passing và pooling theo chỉ số đồ thị. | Gradient qua phép tổng hợp và trọng số chia sẻ; số nút/cạnh mỗi đồ thị khác nhau nên metric/loss cần đúng trọng số. |

### 11.1. Một phép attention theo batch

Với truy vấn, khóa và giá trị:

\[
Q,K\in\mathbb{R}^{B\times T\times d_k},\qquad
V\in\mathbb{R}^{B\times T\times d_v},
\]

scaled dot-product attention (một head, self-attention đơn giản) có dạng:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}+\text{mask}\right)V.
\]

Trong biểu thức theo batch, \(K^\top\) nghĩa là hoán vị **hai chiều cuối** \([B,d_k,T]\), không hoán vị trục batch:

~~~python
import math
import torch

# Q, K: [B, T, d_k]; V: [B, T, d_v]
scores = torch.matmul(Q, K.transpose(-2, -1)) / math.sqrt(d_k)
weights = torch.softmax(scores, dim=-1)   # theo chiều key, không theo batch
output = torch.matmul(weights, V)         # [B, T, d_v]
~~~

Đây là một đoạn minh họa toán học, giả định `Q`, `K`, `V` và `d_k` đã được tạo ở các bước trước. Trong ứng dụng thực tế phải áp dụng mask thích hợp cho padding/causality; cần tránh trường hợp một hàng softmax bị mask toàn bộ dẫn tới kết quả không xác định hoặc không hữu hạn nếu triển khai thiếu xử lý. Attention nhiều head thêm chiều head vào trước các chiều token.

Điểm mấu chốt là nhân ma trận được vector hóa đồng thời qua batch và qua các head; chiều `dim=-1` của softmax vẫn là chiều khóa tương ứng với từng truy vấn.

## 12. Hiệu năng: nhanh hơn ở đâu và tốn bộ nhớ ở đâu?

Phép toán vector hóa tận dụng:

- **Kernel tối ưu:** BLAS/cuBLAS và các triển khai tensor chuyên dụng tối ưu cho nhân ma trận, convolution và reduction.
- **Song song:** Nhiều mẫu/đặc trưng được tính đồng thời trên phần cứng phù hợp.
- **Ít overhead Python:** Giảm số lời gọi tensor nhỏ trong vòng lặp.
- **Dòng dữ liệu rõ ràng:** Có thể tối ưu bố cục tensor, phối hợp phép toán và dùng kernel hợp nhất khi framework hỗ trợ.

Tuy nhiên, vector hóa có chi phí:

- **Activation memory:** Với batch lớn, cần lưu nhiều tensor trung gian hơn cho backward. Bộ nhớ có thể tăng theo \(B\), chiều dài chuỗi và kích thước activation.
- **Padding waste:** Chuỗi dài nhất có thể buộc các chuỗi ngắn phải tính nhiều vị trí padding.
- **Chi phí chuyển thiết bị:** Chuyển dữ liệu CPU↔GPU hoặc gọi `.item()` liên tục có thể tạo đồng bộ.
- **Độ chính xác số:** Cộng song song có thứ tự khác; kiểu `float16`/bfloat16 có đặc tính làm tròn và ổn định khác `float32`/float64.
- **Không phải phép toán nào cũng dễ vector hóa:** Điều kiện phụ thuộc từng mẫu, thao tác rời rạc hoặc dữ liệu có cấu trúc bất thường có thể cần mask, phân nhóm hoặc thuật toán riêng.

### 12.1. Cách đo throughput công bằng

Nếu so sánh vòng lặp từng mẫu với code vector hóa, hãy:

1. Dùng cùng đầu vào, tham số, công thức loss và độ chính xác số; kiểm tra gradient trước khi đo tốc độ.
2. Dùng cùng thiết bị và đo sau khi khởi động thử vài lượt để tránh chỉ đo thời gian khởi tạo.
3. Với GPU, đồng bộ thiết bị **trước và sau** khoảng thời gian cần đo; nếu không, thời gian thường chỉ phản ánh việc gửi tác vụ.
4. Báo **số mẫu/giây**, thời gian một bước, bộ nhớ đỉnh và kích thước batch, đồng thời chạy nhiều lần để giảm biến động.
5. Phân biệt thời gian tính toán với thời gian đọc dữ liệu và tiền xử lý từ DataLoader.

Batch lớn hơn có thể nâng throughput nhưng tăng thời gian chờ mỗi batch hoặc giảm khả năng hội tụ trong một số thiết lập. Chọn batch size dựa trên **mục tiêu thực tế**, không đơn thuần chỉ tối đa hóa số mẫu/giây.

### 12.2. Một số thực hành trong PyTorch

- Ưu tiên `matmul`, `bmm`, các lớp `nn.Linear`, `nn.Conv*` và phép reduction có trục rõ ràng thay vì vòng lặp xử lý từng phần tử Python.
- Tránh tạo ma trận one-hot cực lớn trong huấn luyện thực tế nếu dùng được loss của framework trực tiếp trên nhãn số nguyên.
- Ghi rõ shape khi dùng `reshape`, `transpose`, `permute`, `unsqueeze`; nhớ `transpose` có thể tạo view không liên tục (non-contiguous), một số thao tác sau đó cần copy dữ liệu.
- Dùng `torch.no_grad()` hoặc `torch.inference_mode()` cho đánh giá khi không cần đạo hàm, không áp dụng cho forward của loss huấn luyện.
- Tối ưu bằng mixed precision hoặc các kỹ thuật tối ưu thực thi sau khi đã xác minh đầu ra và gradient hợp lý; kiểm tra overflow, underflow và sai số số học.
- Với GPU dung lượng hạn chế, cân nhắc microbatch, activation checkpointing hoặc giảm độ dài chuỗi; ghi rõ tác động lên thống kê BatchNorm và loss.

## 13. Những lỗi thường gặp khi vector hóa

| Hiện tượng | Nguyên nhân điển hình | Cách xử lý |
|---|---|---|
| Lỗi nhân ma trận `mat1 and mat2 shapes cannot be multiplied` | Nhầm \(W\) với \(W^\top\), hoặc chiều đặc trưng cuối sai. | Ghi \([B,D]\), \([H,D]\) rồi dùng `X @ W.T`. |
| Bias gradient có shape \([B,H]\) | Quên tổng gradient qua batch. | Dùng `G.sum(dim=0)` để thu về \([H]\). |
| Gradient nhỏ đi thêm \(B\) lần | Loss đã mean nhưng lại chia \(B\) khi tính `grad_W`. | Truy vết vị trí đã dùng \(1/B\); chỉ chuẩn hóa theo định nghĩa loss một lần. |
| Batch cuối có loss bị tính trọng số quá lớn | Trung bình loss qua các batch bằng nhau dù batch cuối nhỏ. | Tính tổng loss có trọng số theo số mẫu/phần tử hợp lệ. |
| Logits bị softmax theo batch | Dùng `dim=0` thay vì chiều lớp. | Với logits \([B,C]\), dùng `dim=1` hoặc `dim=-1`. |
| Token padding làm giảm loss bất thường | Tính trung bình cả vị trí padding. | Dùng mask hoặc `ignore_index`, chia theo phần tử hợp lệ. |
| Gradient accumulation khác batch lớn | BatchNorm, loss theo cặp, dropout hoặc quy tắc reduction không khớp. | Kiểm tra phụ thuộc liên mẫu và trọng số của từng microbatch. |
| Out-of-memory khi tăng batch | Giữ activation cho toàn bộ batch và chuỗi dài. | Giảm batch, dùng accumulation/checkpointing/bucketing phù hợp. |
| Gradient không khớp 100% từng bit | Thứ tự cộng/kiểu số/kernel khác nhau. | Dùng dung sai số học có ý nghĩa; kiểm tra sự khớp của loss và công thức. |
| Tốc độ benchmark GPU bất thường | Chưa warm-up hoặc chưa đồng bộ. | Đo trong điều kiện ổn định, có đồng bộ và nhiều lượt chạy. |
| Gradient ở một nhánh bị thiếu | Tensor bị `detach`, `no_grad` hoặc in-place làm hỏng đồ thị. | Kiểm tra đường phụ thuộc và các thao tác ngắt autograd. |

## 14. Bài tập vận dụng

**Bài 1 — Kích thước tensor.** Cho \(X\in\mathbb{R}^{12\times8}\), \(W\in\mathbb{R}^{5\times8}\), \(\mathbf{b}\in\mathbb{R}^{5}\). Hãy ghi shape của \(Z=XW^\top+\mathbf{b}\), \(G=\partial L/\partial Z\), \(\partial L/\partial X\), \(\partial L/\partial W\), \(\partial L/\partial \mathbf{b}\).

**Bài 2 — Tính gradient bằng tay.** Với \(X=\begin{bmatrix}1&2\\3&0\end{bmatrix}\), \(W=I_2\), \(\mathbf b=0\), \(T=\begin{bmatrix}0&1\\1&0\end{bmatrix}\), hãy tính \(Z,L,G,\nabla_WL,\nabla_{\mathbf b}L\) khi \(L=\frac1{2B}\sum_i\|Z_i-T_i\|_2^2\). Giải thích nguồn gốc hệ số \(1/B\).

**Bài 3 — Trung bình batch không đều.** Có 3 microbatch với kích thước \(4,4,2\); loss trung bình của chúng lần lượt \(0.5,0.3,0.1\). Tính loss trung bình của **10 mẫu**. Nếu muốn tích lũy gradient trước một lần cập nhật, mỗi loss trung bình microbatch phải được nhân với hệ số nào?

**Bài 4 — Softmax đúng chiều.** Logits có shape \([16,10]\). Nếu dùng `softmax(dim=0)` và `softmax(dim=1)`, hai cách chuẩn hóa theo chiều nào? Cách nào phù hợp với phân loại 10 lớp? Nếu cross entropy trung bình theo 16 mẫu, công thức gradient theo logits là gì?

**Bài 5 — Mask theo token.** Hai câu sau padding có độ dài tensor \(T=5\). Câu thứ nhất có 5 token hợp lệ, câu thứ hai có 2 token hợp lệ. Loss token hợp lệ lần lượt là \((1,2,1,2,4)\) và \((1,1)\). Tính loss trung bình trên **7 token hợp lệ** và loss trung bình trên **hai câu** khi mỗi câu có trọng số ngang nhau.

**Bài 6 — BatchNorm và tích lũy.** Một mô hình CNN dùng BatchNorm ở chế độ train và loss cross entropy. Bạn chia batch 64 ảnh thành bốn microbatch 16 ảnh, dùng gradient accumulation, rồi chỉ gọi `optimizer.step()` một lần. Vì sao gradient không nhất thiết bằng gradient khi chạy cả 64 ảnh trong cùng một forward?

**Bài 7 — Từ dense đến Transformer.** Với \(Q,K\) shape \([B,T,d_k]\), hãy chỉ ra shape của `Q @ K.transpose(-2,-1)`. Softmax của điểm attention phải chạy trên chiều nào để phân phối trọng số theo các key của từng query? Khi có padding, bước nào cần bổ sung?

<details>
<summary>Đáp án và hướng đối chiếu</summary>

1. \(Z,G\in\mathbb R^{12\times5}\), \(\partial L/\partial X\in\mathbb R^{12\times8}\), \(\partial L/\partial W\in\mathbb R^{5\times8}\), \(\partial L/\partial\mathbf b\in\mathbb R^{5}\). Công thức: \(G W\), \(G^\top X\), \(\sum_iG_i\).
2. \(Z=\begin{bmatrix}1&2\\3&0\end{bmatrix}\), \(L=1.5\), \(G=\begin{bmatrix}0.5&0.5\\1&0\end{bmatrix}\), \(\nabla_WL=\begin{bmatrix}3.5&1\\0.5&1\end{bmatrix}\), \(\nabla_{\mathbf b}L=(1.5,0.5)\). Hệ số \(1/B\) đến từ phép trung bình của \(B\) loss theo mẫu và đã có trong \(G\).
3. Loss \((4\times0.5+4\times0.3+2\times0.1)/10=(2+1.2+0.2)/10=\boxed{0.34}\). Các hệ số nhân loss microbatch lần lượt là \(4/10,4/10,2/10\).
4. `dim=0` chuẩn hóa qua 16 mẫu của mỗi lớp; `dim=1` chuẩn hóa 10 lớp của từng mẫu, phù hợp. Nếu \(Y\) là one-hot và \(P=\operatorname{softmax}(Z,\mathrm{dim}=1)\), thì \(\partial L/\partial Z=(P-Y)/16\) với CE thường.
5. Tổng loss câu 1 là \(10\), câu 2 là \(2\). Loss theo token: \(12/7\approx\boxed{1.7143}\). Loss theo câu: \((10/5+2/2)/2=\boxed{1.5}\). Hai cách khác nhau vì cách đầu cho mỗi token trọng số bằng nhau, còn cách sau cho mỗi câu trọng số bằng nhau.
6. BatchNorm tính mean/variance trên mỗi microbatch 16 ảnh; thống kê khác với batch 64 nên activation, loss và gradient có thể khác, dù tham số chỉ cập nhật một lần sau bốn backward.
7. Điểm attention có shape \([B,T,T]\). Softmax dùng `dim=-1` để chuẩn hóa theo key; cần bổ sung mask trước softmax để các vị trí padding hoặc các vị trí tương lai bị loại theo cấu hình tác vụ.

</details>

## Ghi nhớ khi áp dụng

- **Vector hóa forward** gom nhiều phép nhân tuyến tính thành \(XW^\top+\mathbf b\), với các hàng dùng chung tham số.
- **Vector hóa backward** dùng \(\nabla_WL=G^\top X\), \(\nabla_{\mathbf b}L=\sum_iG_{i,:}\), \(\nabla_XL=GW\); các gradient đã có đủ hệ số từ định nghĩa loss.
- **Cross entropy trung bình theo mẫu** cho \(\partial L/\partial Z=(P-Y)/B\) trong trường hợp phân loại cơ bản không có trọng số hoặc mask.
- **Gradient accumulation** có thể tái tạo gradient batch lớn khi trọng số loss đúng và không có phụ thuộc giữa mẫu làm đổi phép tính.
- **Padding, loss theo token/pixel, BatchNorm, contrastive loss và shape nhiều chiều** là những trường hợp cần kiểm soát rõ trục batch và quy tắc reduction.
- **Hiệu năng tốt** đòi hỏi kiểm tra tính đúng đắn của gradient trước khi tối ưu tốc độ, bộ nhớ và độ chính xác số.
