# Triển khai mạng nơ-ron nhỏ từ đầu bằng thư viện số học

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển sơ đồ một mạng truyền thẳng thành các phép toán mảng: **nhân ma trận, cộng bias, kích hoạt, tính loss và cập nhật tham số**.
2. Tự triển khai **forward pass** và **backward pass** bằng NumPy, không dựa vào cơ chế tự động lấy đạo hàm (*autograd*) của framework deep learning.
3. Suy ra gradient đối với trọng số và bias bằng **quy tắc dây chuyền**, theo dõi shape của từng tensor và xử lý đúng cách lấy trung bình loss theo batch.
4. Kiểm tra gradient giải tích bằng **sai phân hữu hạn**, nhận diện các lỗi tính đạo hàm, broadcasting và cập nhật sai thứ tự.
5. Huấn luyện một mạng nhỏ cho bài toán XOR, giải thích được vì sao một mô hình affine đơn không phân loại đúng cả bốn điểm.
6. Biết những giới hạn của ví dụ nhỏ và cách mở rộng thiết kế thực nghiệm cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

Bài học thuộc chương **Lan truyền ngược** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron, so sánh kiến trúc, phương pháp học biểu diễn và tối ưu bằng kết quả thực nghiệm. Tự viết một mạng bằng thư viện số học là cách quan sát trực tiếp từng gradient trước khi chuyển sang PyTorch, TensorFlow hoặc các kiến trúc lớn.

> **Phạm vi:** Ta dùng **NumPy** cho mảng và đại số tuyến tính, tự viết công thức đạo hàm. NumPy được dùng để thực hiện phép toán số học; ví dụ **không sử dụng autograd hay lớp mạng có sẵn**. Dữ liệu XOR chỉ dùng để kiểm chứng phép tính và khả năng biểu diễn; độ chính xác trên bốn mẫu không phải bằng chứng về khả năng tổng quát hóa cho bài toán thực.

## 1. Cấu trúc mạng cần triển khai

Ta giải bài toán phân loại nhị phân với hai đặc trưng đầu vào, một lớp ẩn gồm \(H\) neuron dùng \(\tanh\), và một neuron đầu ra trả về **logit**. Mô hình là:

\[
\begin{aligned}
Z_1 &= XW_1+b_1,\\
A_1 &= \tanh(Z_1),\\
Z_2 &= A_1W_2+b_2,\\
P &= \sigma(Z_2),\qquad \sigma(z)=\frac{1}{1+e^{-z}}.
\end{aligned}
\]

Ở đây \(P\) chứa xác suất dự đoán nhãn 1; \(Z_2\) là logits, tức đầu ra **trước sigmoid**. Ta dùng sigmoid trong phép suy ra xác suất và đạo hàm, còn tính loss bằng một biểu thức ổn định trực tiếp từ logits.

~~~mermaid
flowchart LR
    X["X: đầu vào [B, 2]"] --> F1["Z₁ = XW₁ + b₁"]
    F1 --> A["A₁ = tanh(Z₁)"]
    A --> F2["Z₂ = A₁W₂ + b₂"]
    F2 --> P["P = sigmoid(Z₂)"]
    F2 --> L["BCE loss từ logits Z₂ và nhãn Y"]
    L --> G["Gradient: dW₂, db₂, dW₁, db₁"]
    G --> U["Cập nhật tham số bằng gradient descent"]
    U --> F1
~~~

Mũi tên từ vùng cập nhật quay về lớp đầu diễn tả **bước lặp huấn luyện**; không phải kết nối tuần hoàn trong kiến trúc feedforward.

### 1.1. Định nghĩa dữ liệu XOR

| Mẫu | \(x_1\) | \(x_2\) | Nhãn \(y=x_1\oplus x_2\) |
|---|---:|---:|---:|
| 1 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 |
| 3 | 1 | 0 | 1 |
| 4 | 1 | 1 | 0 |

Một ranh giới quyết định dạng \(w^\top x+b=0\) không tách được đồng thời hai điểm mang nhãn 1 khỏi hai điểm mang nhãn 0. Vì vậy, **một neuron tuyến tính với ngưỡng phân loại** không đủ biểu diễn XOR. Lớp ẩn phi tuyến cho phép tổ hợp các đặc trưng để tạo ranh giới phức tạp hơn.

Ta dùng **full-batch gradient descent** trên đúng bốn điểm để công thức đơn giản. Trong bài toán thực, thuật toán thường dùng các mini-batch, tập train/validation/test độc lập theo đúng đơn vị lấy mẫu và một mô hình có kích thước lớn hơn.

### 1.2. Bảng kích thước tensor

Gọi \(B\) là số mẫu trong batch, \(D=2\) là số đặc trưng đầu vào, \(H\) là số neuron ẩn, và \(K=1\) là số logit đầu ra.

| Đại lượng | Shape | Ý nghĩa |
|---|---|---|
| \(X\) | \([B,D]\) | Mỗi hàng là một mẫu. |
| \(Y\) | \([B,1]\) | Nhãn nhị phân ở dạng số 0 hoặc 1. |
| \(W_1\) | \([D,H]\) | Trọng số từ đầu vào sang lớp ẩn. |
| \(b_1\) | \([1,H]\) | Bias dùng chung cho các mẫu, broadcast theo batch. |
| \(Z_1,A_1\) | \([B,H]\) | Pre-activation và activation của lớp ẩn. |
| \(W_2\) | \([H,1]\) | Trọng số từ lớp ẩn đến logit đầu ra. |
| \(b_2\) | \([1,1]\) | Bias của neuron đầu ra. |
| \(Z_2,P\) | \([B,1]\) | Logits và xác suất đầu ra. |

Chẳng hạn \(B=4,H=8\), kết quả \(XW_1\) có shape \([4,8]\), \(A_1W_2\) có shape \([4,1]\). Tổng số tham số cần học:

\[
N_{\text{tham số}}=DH+H+H\cdot1+1
=2H+H+H+1=4H+1.
\]

Với \(H=8\), mạng có **33 tham số**: \(16\) phần tử của \(W_1\), \(8\) của \(b_1\), \(8\) của \(W_2\) và \(1\) của \(b_2\).

## 2. Forward pass: từ đầu vào tới loss

**Forward pass** dùng tham số hiện tại để tính dự đoán. Cần giữ lại một số giá trị trung gian như \(X,A_1,Z_1\) để sử dụng khi tính gradient.

Với một mẫu \(x=(x_1,x_2)\), một neuron ẩn thứ \(j\) tính:

\[
z_{1,j}=x_1w_{1,1j}+x_2w_{1,2j}+b_{1,j},
\qquad a_{1,j}=\tanh(z_{1,j}).
\]

Neuron đầu ra kết hợp \(H\) activation:

\[
z_2=\sum_{j=1}^{H}a_{1,j}w_{2,j}+b_2,
\qquad p=\sigma(z_2).
\]

Các biểu thức ma trận ở mục 1 chỉ là phiên bản **vectorized**: tính nhiều neuron và nhiều mẫu bằng phép toán mảng, thay vì lặp từng phần tử bằng Python.

### 2.1. Binary cross-entropy và độ ổn định số

Với nhãn \(y_i\in\{0,1\}\) và xác suất \(p_i\), binary cross-entropy trung bình trên batch:

\[
J=-\frac1B\sum_{i=1}^{B}
\Big[y_i\log p_i+(1-y_i)\log(1-p_i)\Big].
\]

Nếu tự tính sigmoid rồi lấy \(\log(p)\) hoặc \(\log(1-p)\), các logits rất lớn về trị tuyệt đối có thể khiến xác suất làm tròn thành 0 hoặc 1, gây \(\log(0)\). Biểu thức ổn định theo logits \(z_i\) là:

\[
\boxed{
J=\frac1B\sum_{i=1}^{B}
\left[\operatorname{softplus}(z_i)-y_iz_i\right],
\qquad
\operatorname{softplus}(z)=\log(1+e^z).
}
\]

Về mặt đại số, hai biểu thức bằng nhau. Khi lập trình, **NumPy có `np.logaddexp(0.0,z)`** để tính \(\log(1+e^z)\) ổn định hơn việc trực tiếp dùng `np.log(1+np.exp(z))`.

Ví dụ với \(z=2\), \(y=1\):

\[
J_i=\log(1+e^2)-2\approx0{,}1269.
\]

Với cùng logit \(z=2\), nhưng \(y=0\):

\[
J_i=\log(1+e^2)\approx2{,}1269.
\]

Mô hình bị phạt nhiều hơn khi tự tin theo hướng ngược với nhãn.

**Chú ý:** `np.mean(...)` ở đây phải được tính trên \(B\) phần tử loss ứng với \(B\) mẫu và **một logit mỗi mẫu**. Nếu đổi sang nhiều đầu ra/đa nhãn hoặc mask token, quy tắc lấy trung bình và hệ số gradient cần xác định lại.

## 3. Backward pass: suy ra đạo hàm bằng quy tắc dây chuyền

Ta cần gradient của \(J\) theo từng phần tử của \(W_1,b_1,W_2,b_2\). Thứ tự tính **ngược** so với forward: từ loss → logit → lớp ẩn → lớp đầu.

Đạo hàm sigmoid:

\[
\frac{d\sigma(z)}{dz}=\sigma(z)(1-\sigma(z)).
\]

Khi kết hợp sigmoid với binary cross-entropy, có một rút gọn quan trọng:

\[
\frac{\partial J}{\partial z_i}=\frac{p_i-y_i}{B}.
\]

Ta đặt ma trận sai số ở logit:

\[
\boxed{\Delta_2=\frac{P-Y}{B}},\qquad
\Delta_2\in\mathbb R^{B\times1}.
\]

**Hệ số \(1/B\) chỉ nên xuất hiện một lần** nếu loss đã là trung bình theo batch. Chia thêm cho \(B\) khi tính từng gradient sẽ làm các bước cập nhật nhỏ đi sai lệch.

### 3.1. Gradient lớp đầu ra

Vì \(Z_2=A_1W_2+b_2\), quy tắc dây chuyền và phép nhân ma trận cho:

\[
\boxed{
\frac{\partial J}{\partial W_2}=A_1^\top\Delta_2,
\qquad
\frac{\partial J}{\partial b_2}
=\sum_{i=1}^{B}\Delta_{2,i}.
}
\]

Kích thước: \(A_1^\top\) là \([H,B]\), \(\Delta_2\) là \([B,1]\), nên gradient \(W_2\) là \([H,1]\); gradient bias là \([1,1]\) nếu giữ chiều.

Điều này phản ánh ý nghĩa trực quan: **gradient của trọng số nối neuron ẩn \(j\) với đầu ra** là tổng các đóng góp \(\Delta_{2,i}a_{1,ij}\) theo mẫu.

### 3.2. Truyền gradient về lớp ẩn

Từ \(Z_2=A_1W_2+b_2\):

\[
\frac{\partial J}{\partial A_1}=\Delta_2W_2^\top.
\]

Hàm \(\tanh\) có đạo hàm:

\[
\tanh'(z)=1-\tanh^2(z).
\]

Vì \(A_1=\tanh(Z_1)\), ta có:

\[
\boxed{
\Delta_1
=\frac{\partial J}{\partial Z_1}
=(\Delta_2W_2^\top)\odot(1-A_1^2),
}
\]

trong đó \(\odot\) là nhân từng phần tử. Shape của \(\Delta_1\) là \([B,H]\).

Cuối cùng, vì \(Z_1=XW_1+b_1\):

\[
\boxed{
\frac{\partial J}{\partial W_1}=X^\top\Delta_1,
\qquad
\frac{\partial J}{\partial b_1}
=\sum_{i=1}^{B}\Delta_{1,i}.
}
\]

Gradient \(W_1\) có shape \([D,H]\), còn gradient \(b_1\) có shape \([1,H]\).

### 3.3. Bảng tổng hợp một vòng đạo hàm

| Thứ tự | Phép tính | Shape kết quả |
|---|---|---|
| 1 | \(\Delta_2=(P-Y)/B\) | \([B,1]\) |
| 2 | \(dW_2=A_1^\top\Delta_2\) | \([H,1]\) |
| 3 | \(db_2=\operatorname{sum}(\Delta_2,\mathrm{axis}=0)\) | \([1,1]\) |
| 4 | \(dA_1=\Delta_2W_2^\top\) | \([B,H]\) |
| 5 | \(\Delta_1=dA_1\odot(1-A_1^2)\) | \([B,H]\) |
| 6 | \(dW_1=X^\top\Delta_1\) | \([D,H]\) |
| 7 | \(db_1=\operatorname{sum}(\Delta_1,\mathrm{axis}=0)\) | \([1,H]\) |

**Lưu ý về thứ tự cập nhật:** Phải tính đủ gradient dựa trên cùng một bộ trọng số của forward pass, sau đó mới cập nhật. Nếu sửa \(W_2\) trước khi tính \(\Delta_1\), gradient tầng đầu được tính bằng **trọng số khác với trọng số dùng ở forward**, dẫn đến sai công thức.

### 3.4. Thực hiện bước gradient descent

Với tốc độ học \(\eta>0\):

\[
\begin{aligned}
W_1&\leftarrow W_1-\eta\,dW_1,&
b_1&\leftarrow b_1-\eta\,db_1,\\
W_2&\leftarrow W_2-\eta\,dW_2,&
b_2&\leftarrow b_2-\eta\,db_2.
\end{aligned}
\]

Đây là **gradient descent trên full batch** trong ví dụ XOR. Với mini-batch, phép cập nhật dùng gradient ước lượng từ từng batch. Các thuật toán như momentum, Adam và AdamW thay đổi **cách cập nhật tham số**, không thay đổi nguyên lý tính gradient bằng quy tắc dây chuyền.

## 4. Ví dụ nhỏ để kiểm tra một gradient bằng tay

Trước khi viết toàn bộ mạng, hãy kiểm tra một neuron đầu ra độc lập: \(z=wx+b\), \(p=\sigma(z)\), \(y=1\). Chọn \(x=2\), \(w=0{,}5\), \(b=-0{,}2\), batch chỉ có một mẫu.

\[
z=0{,}5(2)-0{,}2=0{,}8,\qquad
p=\sigma(0{,}8)\approx0{,}6900.
\]

Vì \(B=1\):

\[
\begin{aligned}
\frac{\partial J}{\partial z}
&=p-y\approx-0{,}3100,\\
\frac{\partial J}{\partial w}
&=(p-y)x\approx-0{,}6201,\\
\frac{\partial J}{\partial b}
&=p-y\approx-0{,}3100.
\end{aligned}
\]

Với \(\eta=0{,}1\), một bước cập nhật là:

\[
w_{\text{mới}}\approx0{,}5620,\qquad
b_{\text{mới}}\approx-0{,}1690.
\]

Logit sau cập nhật trên chính mẫu này xấp xỉ \(0{,}9550\), cao hơn \(0{,}8\). Do nhãn là 1, xác suất dự đoán lớp đúng tăng và BCE trên mẫu giảm. **Đây là ví dụ số cho một bước**; trong mạng phi tuyến và nhiều mini-batch, loss không bắt buộc giảm sau mọi bước riêng lẻ.

## 5. Triển khai NumPy hoàn chỉnh: một mạng 2 → 8 → 1

Đoạn mã sau dùng **duy nhất NumPy** và các phép toán Python cơ bản để:

1. Chuẩn bị bốn điểm XOR.
2. Khởi tạo tham số độc lập, đưa các trọng số khác nhau vào các neuron ẩn.
3. Tính forward và BCE ổn định số.
4. Tính tất cả gradient thủ công.
5. Kiểm tra gradient bằng sai phân hữu hạn trước khi huấn luyện.
6. Cập nhật tham số bằng full-batch gradient descent và xuất dự đoán cuối.

Mã là một ví dụ tự chứa; cần có NumPy trong môi trường Python. Chạy toàn bộ khối để quan sát loss và dự đoán trên bốn điểm.

~~~python
import numpy as np

# Dùng float64 để thuận tiện kiểm tra gradient bằng sai phân hữu hạn.
X = np.array(
    [[0.0, 0.0],
     [0.0, 1.0],
     [1.0, 0.0],
     [1.0, 1.0]],
    dtype=np.float64,
)  # [4, 2]

Y = np.array([[0.0], [1.0], [1.0], [0.0]], dtype=np.float64)  # [4, 1]


def initialize_parameters(hidden_size=8, seed=42):
    rng = np.random.default_rng(seed)
    # Khởi tạo theo số chiều đầu vào, giảm nguy cơ activation quá lớn.
    return {
        "W1": rng.normal(0.0, 1.0 / np.sqrt(2), size=(2, hidden_size)),
        "b1": np.zeros((1, hidden_size), dtype=np.float64),
        "W2": rng.normal(0.0, 1.0 / np.sqrt(hidden_size), size=(hidden_size, 1)),
        "b2": np.zeros((1, 1), dtype=np.float64),
    }


def sigmoid_stable(logits):
    # sigmoid(z) = exp(-log(1 + exp(-z))); logaddexp tránh overflow.
    return np.exp(-np.logaddexp(0.0, -logits))


def forward(X_batch, params):
    z1 = X_batch @ params["W1"] + params["b1"]  # [B, H]
    a1 = np.tanh(z1)                             # [B, H]
    logits = a1 @ params["W2"] + params["b2"]    # [B, 1]
    probabilities = sigmoid_stable(logits)       # [B, 1]
    cache = {"X": X_batch, "a1": a1}
    return logits, probabilities, cache


def bce_from_logits(logits, labels):
    # Mean theo B mẫu, mỗi mẫu chỉ có một logit.
    per_sample_loss = np.logaddexp(0.0, logits) - labels * logits
    return float(np.mean(per_sample_loss))


def loss_and_gradients(X_batch, Y_batch, params):
    B = X_batch.shape[0]
    logits, probabilities, cache = forward(X_batch, params)
    assert logits.shape == Y_batch.shape == (B, 1)

    loss = bce_from_logits(logits, Y_batch)
    # Backward: loss là mean BCE; chia B đúng một lần ở đây.
    delta2 = (probabilities - Y_batch) / B        # [B, 1]

    dW2 = cache["a1"].T @ delta2                 # [H, 1]
    db2 = delta2.sum(axis=0, keepdims=True)     # [1, 1]

    dA1 = delta2 @ params["W2"].T                # [B, H]
    delta1 = dA1 * (1.0 - cache["a1"] ** 2)       # [B, H]
    dW1 = cache["X"].T @ delta1                  # [2, H]
    db1 = delta1.sum(axis=0, keepdims=True)     # [1, H]

    gradients = {"W1": dW1, "b1": db1, "W2": dW2, "b2": db2}
    for name in params:
        assert gradients[name].shape == params[name].shape

    return loss, gradients


def finite_difference(X_batch, Y_batch, params, name, index, eps=1e-5):
    # Chỉ thay một phần tử tham số rồi hoàn trả giá trị gốc.
    array = params[name]
    original = float(array[index])
    try:
        array[index] = original + eps
        logits_plus, _, _ = forward(X_batch, params)
        loss_plus = bce_from_logits(logits_plus, Y_batch)

        array[index] = original - eps
        logits_minus, _, _ = forward(X_batch, params)
        loss_minus = bce_from_logits(logits_minus, Y_batch)
    finally:
        array[index] = original

    return (loss_plus - loss_minus) / (2.0 * eps)


def check_gradients(X_batch, Y_batch, params):
    _, analytical_grads = loss_and_gradients(X_batch, Y_batch, params)
    probes = [
        ("W1", (0, 0)),
        ("W1", (1, 5)),
        ("b1", (0, 2)),
        ("W2", (3, 0)),
        ("b2", (0, 0)),
    ]
    for name, index in probes:
        numerical = finite_difference(X_batch, Y_batch, params, name, index)
        analytical = float(analytical_grads[name][index])
        relative_error = abs(numerical - analytical) / max(
            1e-8, abs(numerical) + abs(analytical)
        )
        print(
            f"{name}{index}: analytical={analytical:+.8f}, "
            f"numerical={numerical:+.8f}, "
            f"relative_error={relative_error:.3e}"
        )


params = initialize_parameters(hidden_size=8, seed=42)
check_gradients(X, Y, params)

learning_rate = 0.5
epochs = 6000
for epoch in range(1, epochs + 1):
    loss, gradients = loss_and_gradients(X, Y, params)

    # Tất cả gradient đã được tính trước khi đổi bất kỳ trọng số nào.
    for name in params:
        params[name] -= learning_rate * gradients[name]

    if epoch == 1 or epoch % 1000 == 0:
        current_logits, _, _ = forward(X, params)
        current_loss = bce_from_logits(current_logits, Y)
        print(f"epoch={epoch:4d}, loss={current_loss:.6f}")

final_logits, final_probs, _ = forward(X, params)
final_labels = (final_probs >= 0.5).astype(np.int64)
accuracy = np.mean(final_labels == Y.astype(np.int64))

print("XOR probabilities:", np.round(final_probs.ravel(), 4).tolist())
print("XOR predictions:", final_labels.ravel().tolist())
print("XOR labels:", Y.astype(np.int64).ravel().tolist())
print(f"Training accuracy: {accuracy:.3f}")
print(f"Final BCE: {bce_from_logits(final_logits, Y):.6f}")
~~~

### 5.1. Cách hiểu kết quả chương trình

- **Đầu tiên**, các dòng `analytical`, `numerical` và `relative_error` cho phép đối chiếu công thức backprop với phép tính sai phân hữu hạn. Với float64, \(\varepsilon=10^{-5}\) và điểm khởi tạo không quá bất thường, hai đạo hàm **thường gần nhau**; nếu sai khác lớn, cần rà công thức hoặc shape trước khi huấn luyện.
- **Trong lúc học**, loss được đo lại **sau bước cập nhật** để tránh nhầm giữa loss trước và sau cập nhật. Khi cấu hình tối ưu phù hợp, loss trên bốn điểm thường giảm dần.
- **Sau huấn luyện**, đầu ra là bốn xác suất theo đúng thứ tự của \(X\). Nếu dự đoán khớp XOR, mạng đã học một hàm phi tuyến phù hợp với **tập nhỏ này**. Nếu chưa khớp, có thể thử các seed, learning rate, số epoch hoặc chiều rộng lớp ẩn và ghi lại điều kiện chạy.
- **Không gán số liệu giả định thành kết quả chạy thực tế.** Kết quả cụ thể phụ thuộc môi trường, khởi tạo và số vòng cập nhật; bài học không yêu cầu người học đạt một tốc độ hoặc một mốc loss cố định.

Trong ví dụ này, `np.tanh`, `@ ` (nhân ma trận), `np.logaddexp`, `np.mean` và phép toán mảng là các công cụ số học. **Không hàm nào tự suy ra gradient**: tất cả biểu thức `dW1, db1, dW2, db2` được tác giả tính bằng công thức đạo hàm viết tay.

### 5.2. Vì sao khởi tạo tham số khác 0?

Nếu tất cả neuron cùng một lớp bắt đầu với **trọng số giống hệt nhau** và bias giống nhau, chúng có thể nhận cùng gradient, tiếp tục học giống nhau và không tận dụng được nhiều neuron khác nhau. Đây là vấn đề **đối xứng**.

Mã khởi tạo trọng số ngẫu nhiên quanh 0 và cho bias ban đầu bằng 0. Cách này phá đối xứng giữa các trọng số mà không buộc các bias phải ngẫu nhiên. Quy mô khởi tạo được chia theo căn bậc hai số chiều vào để hạn chế pre-activation quá lớn. Với mạng sâu, lựa chọn khởi tạo cần phù hợp activation (ví dụ Xavier/Glorot hay He/Kaiming tùy kiến trúc), nhưng không có công thức đơn lẻ bảo đảm luôn hội tụ.

## 6. Kiểm tra gradient: vì sao cần và làm thế nào?

Trong mạng tự triển khai, lỗi nguy hiểm là code **vẫn chạy, loss vẫn có vẻ giảm, nhưng gradient không đúng**. *Gradient checking* là phép kiểm tra nhỏ, dùng đạo hàm số để so với gradient giải tích.

Với một tham số vô hướng \(\theta_j\) trong vector tham số \(\theta\):

\[
\boxed{
\frac{\partial J}{\partial \theta_j}
\approx
\frac{J(\theta_j+\varepsilon)-J(\theta_j-\varepsilon)}
{2\varepsilon}.
}
\]

Phép lấy sai phân **trung tâm** có sai số xấp xỉ bậc \(O(\varepsilon^2)\) trong điều kiện hàm đủ trơn và không bị chi phối bởi sai số dấu phẩy động. Chọn \(\varepsilon\) quá lớn làm xấp xỉ thô, quá nhỏ có thể dẫn đến hủy chữ số và sai số số học.

Trong bài:

- Dùng **float64** để giảm lỗi làm tròn khi hiệu hai giá trị loss rất gần nhau.
- Không cập nhật tham số trong khi lấy sai phân. Sau mỗi phép thử \(\theta_j\pm\varepsilon\), trả tham số đúng về giá trị cũ.
- So gradient trên **cùng dữ liệu và cùng loss**, với những thành phần ngẫu nhiên (dropout, augmentation ngẫu nhiên...) được tắt hoặc cố định.
- Kiểm tra vài phần tử ở **cả hai lớp, gồm cả bias**. Nếu cần chắc chắn hơn, duyệt nhiều chỉ số hoặc toàn bộ tham số trên mạng nhỏ.
- Sau khi gradient giải tích khớp gradient số, mới bắt đầu tìm learning rate và huấn luyện dài hơn.

### 6.1. Đánh giá sai số tương đối

Một chuẩn so sánh phổ biến là:

\[
r_j=
\frac{|g_j^{\mathrm{analytic}}-g_j^{\mathrm{numeric}}|}
{\max(\varepsilon_0, |g_j^{\mathrm{analytic}}|+|g_j^{\mathrm{numeric}}|)},
\]

trong đó \(\varepsilon_0>0\) tránh chia cho 0. Với giá trị gradient rất gần 0, nên xem thêm **sai số tuyệt đối**, vì tỷ số tương đối có thể bất ổn. Không đặt một ngưỡng phổ quát cho mọi bài toán; với hàm trơn và `float64`, sai số nhỏ (chẳng hạn cỡ \(10^{-5}\) hoặc thấp hơn tùy phần tử/epsilon) thường là tín hiệu thuận lợi.

**Đừng dùng gradient checking làm phương pháp huấn luyện.** Mỗi phép đạo hàm số cần ít nhất hai lần tính loss cho một tham số, nên chi phí tăng theo số tham số và không phù hợp mô hình lớn. Nó chỉ dùng để **kiểm chứng implementation**.

## 7. Những lỗi dễ gặp khi triển khai bằng mảng

| Triệu chứng | Lỗi có thể nằm ở đâu | Cách kiểm tra |
|---|---|---|
| Loss không giảm hoặc tăng mạnh | Learning rate quá lớn; gradient sai dấu; chuẩn hóa loss sai. | In norm gradient, thử learning rate nhỏ và gradient checking. |
| Gradient lớp đầu sai, lớp cuối đúng | Thiếu \(\tanh'(Z_1)\), nhầm \(W_2^\top\) hoặc cập nhật \(W_2\) trước. | So `dA1`, `delta1`, `dW1` và kiểm tra thứ tự cập nhật. |
| Bias gradient sai hoặc ra scalar | Quên cộng theo trục batch hoặc quên giữ chiều. | Dùng `sum(axis=0, keepdims=True)`; so shape với bias. |
| Loss thấp bất thường hay lỗi broadcasting | \(Y\) có shape \([B]\), \(P\) có shape \([B,1]\): phép trừ có thể broadcast thành \([B,B]\). | `assert Y.shape == P.shape == (B,1)`. |
| NaN/Inf ở loss | Tính \(\log(0)\), `exp` overflow hoặc dữ liệu không hợp lệ. | Dùng `logaddexp`, kiểm tra logits và giá trị finite. |
| Các neuron ẩn học gần như giống nhau | Trọng số khởi tạo bằng nhau, phá đối xứng chưa đủ. | So các cột \(W_1\) lúc đầu; dùng khởi tạo ngẫu nhiên thích hợp. |
| Loss giảm quá chậm | Đã chia \(1/B\) nhiều lần; learning rate quá nhỏ. | Theo dõi số lần chia trong công thức gradient và thử đối chiếu gradient số. |
| Chạy được XOR nhưng thất bại trên dữ liệu mới | Bài toán khác, dữ liệu ít/không đại diện, mô hình quá nhỏ hoặc đã quá khớp. | Chia dữ liệu hợp lệ, so baseline và metric validation/test trên tác vụ thực. |
| Đạo hàm số không khớp dù gradient tay trông đúng | Tham số không được hoàn trả; loss forward khác loss backward; kiểu float32; có ngẫu nhiên. | Khôi phục mỗi phần tử, cố định dữ liệu, dùng float64 và kiểm tra các bước. |

**Ví dụ về broadcasting nguy hiểm:** \(P\) shape \([4,1]\), \(Y\) shape \([4]\). Trong NumPy, \(P-Y\) có thể sinh ra ma trận \([4,4]\), không phải vector sai số bốn mẫu. Code đôi khi không báo lỗi ngay mà cho gradient không đúng. Ghi rõ shape ở từng bước là một biện pháp kiểm tra rất hiệu quả.

### 7.1. Tránh dùng vòng lặp Python cho mọi neuron nếu không cần

Với \(B\) mẫu, \(D\) đầu vào và \(H\) neuron ẩn, có thể viết ba vòng `for` cho từng mẫu, từng neuron và từng đặc trưng. Cách đó có ích khi học phép tính nhưng chậm và dễ nhầm chỉ số. NumPy sử dụng **broadcasting và nhân ma trận** để đẩy các phép tính sang thư viện số học tối ưu hơn. Khi chuyển sang GPU, tư duy vector hóa này càng cần thiết.

**Vectorization không làm thay đổi đạo hàm toán học**: `dW1 = X.T @ delta1` là cách gộp những tổng theo mẫu và neuron. Để xác minh khi học, hãy thử tính thủ công một phần tử \((dW_1)_{kj}\) rồi đối chiếu với vị trí `dW1[k,j]`.

## 8. Mở rộng từ full-batch sang mini-batch và thêm điều chuẩn

### 8.1. Mini-batch gradient descent

Với \(N\) mẫu, một epoch thường duyệt các mini-batch. Trong mỗi mini-batch có \(B_t\) mẫu, ta dùng:

\[
\Delta_2=\frac{P-Y}{B_t}
\]

nếu loss là **trung bình từng mẫu**. Gradient chỉ ước lượng xu hướng của toàn bộ tập train, nên loss của từng mini-batch có thể dao động. Khi batch cuối có ít mẫu hơn, phải dùng **kích thước batch thực tế**, không cố chia cho batch size cấu hình.

Một vòng huấn luyện mini-batch đơn giản về mặt thuật toán:

~~~text
for epoch in range(epochs):
    hoan_vi_du_lieu_train_bang_seed_duoc_ghi_lai()
    for X_batch, Y_batch in cac_mini_batch:
        loss, gradients = loss_and_gradients(X_batch, Y_batch, params)
        for ten_tham_so in params:
            params[ten_tham_so] -= learning_rate * gradients[ten_tham_so]
    do_loss_va_metric_tren_validation_khong_cap_nhat_tham_so()
~~~

Đoạn trên là **mã giả mô tả thuật toán**, không phải Python chạy trực tiếp: các tên hàm tiếng Việt cần được hiện thực khi chuyển sang chương trình đầy đủ.

### 8.2. Điều chuẩn L2

Nếu muốn giới hạn độ lớn các trọng số, có thể thêm:

\[
J_{\mathrm{total}}=J_{\mathrm{BCE}}+
\frac{\lambda}{2}\left(\|W_1\|_F^2+\|W_2\|_F^2\right).
\]

Khi đó:

\[
\frac{\partial J_{\mathrm{total}}}{\partial W_1}
=dW_1+\lambda W_1,\qquad
\frac{\partial J_{\mathrm{total}}}{\partial W_2}
=dW_2+\lambda W_2.
\]

Trong định nghĩa trên, bias **không** bị điều chuẩn. Nếu dùng \((\lambda/2N)\sum\|W\|^2\) hay một quy ước chuẩn hóa khác, gradient penalty phải thay đổi tương ứng. Không tự động chia hạng L2 thêm theo mini-batch nếu mục tiêu đã quy ước dùng một \(\lambda\) nhất định.

Trong bài XOR nhỏ, thêm L2 không bắt buộc. Với dữ liệu thực và nhiều tham số, cần chọn \(\lambda\) qua validation và theo dõi sự đánh đổi train/validation.

### 8.3. Đổi hàm kích hoạt

Nếu thay \(\tanh\) bằng **ReLU**:

\[
A_1=\max(0,Z_1),\qquad
\Delta_1=(\Delta_2W_2^\top)\odot\mathbf{1}[Z_1>0].
\]

Tại \(Z_1=0\), ReLU không có đạo hàm cổ điển; cần chọn quy ước đạo hàm dưới, thường chọn 0. Khi gradient checking bằng sai phân hữu hạn, tránh những điểm rất gần chỗ gãy vì đạo hàm số có thể không khớp quy ước đạo hàm dưới đó.

Đổi activation phải đi kèm **đổi công thức backward**, không chỉ sửa forward. Đây là một phép thử tốt để hiểu vì sao thư viện autograd hữu ích khi mô hình có nhiều phép toán.

## 9. Đánh giá đúng khi rời ví dụ XOR

Trong bài XOR, cả bốn điểm được dùng để huấn luyện; **không có tập validation/test độc lập**. Việc mạng cho dự đoán đúng bốn điểm chỉ chứng minh nó có thể biểu diễn và khớp ví dụ. Khi dùng dữ liệu thật, quy trình nên gồm:

1. **Tách dữ liệu** trước khi chọn mô hình, theo đơn vị độc lập phù hợp: đối tượng/phiên chụp cho ảnh, người nói/bản ghi cho âm thanh, tài liệu cho văn bản, thứ tự thời gian cho dự báo, nút/cạnh/đồ thị theo bài toán.
2. **Chuẩn hóa từ train** và áp dụng cùng phép biến đổi lên validation/test; tránh dùng thống kê từ toàn bộ dữ liệu nếu việc đó gây rò rỉ.
3. **Giữ baseline đơn giản** như hồi quy logistic để biết phần cải thiện nào đến từ lớp ẩn phi tuyến.
4. **Dùng validation** để so số neuron, activation, learning rate, số epoch và điều chuẩn. **Dùng test** cho đánh giá cuối sau khi chốt lựa chọn.
5. **Báo metric gắn với tác vụ**, không chỉ loss: accuracy, macro-F1 hoặc recall lớp hiếm cho phân loại; MAE/RMSE cho hồi quy; WER/CER cho âm thanh; đánh giá horizon cho chuỗi thời gian; metric phù hợp với split của đồ thị.
6. **Ghi seed và chi phí thí nghiệm** để so sánh có căn cứ. Mạng từ đầu bằng NumPy giúp hiểu toán học, còn một framework chuyên dụng thường cần thiết để huấn luyện mô hình lớn trên GPU.

### 9.1. Bài học được tái sử dụng thế nào trong các kiến trúc khác?

| Dữ liệu | Mạng số học nhỏ có thể dùng để học gì? | Khi mở rộng cần chú ý |
|---|---|---|
| **Ảnh** | Flatten ảnh nhỏ rồi dùng MLP để kiểm tra forward/backward. | MLP làm mất cấu trúc không gian; CNN chia sẻ trọng số và học đặc trưng cục bộ hiệu quả hơn trong nhiều tác vụ. |
| **Âm thanh** | Dùng vector đặc trưng phổ tổng hợp hoặc thống kê MFCC/log-Mel làm input. | Âm thanh có thứ tự thời gian, độ dài khác nhau; cần kiểm soát cách tạo đặc trưng và split theo bản ghi. |
| **Văn bản** | Phân loại từ vector biểu diễn đã có hoặc bag-of-words. | Token và ngữ cảnh có cấu trúc; Transformer bổ sung attention và các phép biến đổi phức tạp. |
| **Chuỗi thời gian** | Từ các biến trễ đã biết, học hàm phi tuyến dự báo bước tiếp theo. | Không dùng thông tin tương lai; đánh giá theo thời gian và horizon. |
| **Đồ thị** | Từ đặc trưng nút đã tổng hợp, huấn luyện MLP dự đoán nhãn. | MLP đơn lẻ không tự mô hình hóa cạnh; GNN bổ sung cơ chế truyền thông điệp và tổng hợp láng giềng. |

Trong CNN, Transformer và GNN, các tầng vẫn biến đổi đầu vào, lưu activation và dùng chain rule để lan truyền gradient. Tuy nhiên, đạo hàm của tích chập, attention, chuẩn hóa và phép tổng hợp trên đồ thị đòi hỏi nhiều quy tắc đạo hàm hơn ví dụ dense ở đây. Hiểu mạng nhỏ giúp **đọc và gỡ lỗi** các triển khai phức tạp mà không nhầm giữa mục tiêu học, kiến trúc và optimizer.

## 10. Bài tập thực hành

### Bài 1 — Tính shape và số tham số

Một mạng có \(D=5\) đầu vào, \(H=7\) neuron ẩn dùng tanh, đầu ra một logit, batch size \(B=16\).

1. Ghi shape của \(X,W_1,b_1,Z_1,A_1,W_2,b_2,Z_2,Y\).
2. Tính tổng số tham số có thể học.
3. Tính shape của \(dW_1,db_1,dW_2,db_2\).

### Bài 2 — Tự tính đạo hàm BCE cho một neuron

Cho \(x=3\), \(w=0{,}2\), \(b=-0{,}1\), nhãn \(y=0\), sigmoid ở đầu ra và BCE loss cho một mẫu.

1. Tính logit \(z\) và xác suất \(p\) gần đúng.
2. Tính \(\partial J/\partial z\), \(\partial J/\partial w\), \(\partial J/\partial b\).
3. Với learning rate \(0{,}1\), tính \(w,b\) sau một bước gradient descent.

### Bài 3 — Kiểm tra gradient và tìm lỗi

Trong code NumPy của mục 5, cố ý thay:

```python
delta1 = dA1 * (1.0 - cache["a1"])
```

thay vì dùng \(1-A_1^2\). Chạy lại **gradient checking** trước khi huấn luyện và quan sát các phần tử của `dW1` và `db1`. Giải thích vì sao gradient của lớp đầu ra có thể vẫn đúng trong khi gradient lớp ẩn bị sai. Khôi phục công thức đúng sau thí nghiệm.

### Bài 4 — Đổi sang mini-batch

Giả sử có 10 mẫu, dùng batch size 4, nên mỗi epoch có các batch 4, 4 và 2 mẫu nếu không bỏ batch cuối. Mô tả cách lấy trung bình loss và chia gradient ở từng batch. Có cần chia gradient của batch cuối cho 4 không? Vì sao?

### Bài 5 — Từ tanh sang ReLU

Thay activation lớp ẩn bằng ReLU. Viết lại công thức forward và backward của lớp ẩn. Tại sao không nên dùng gradient checking ở đúng điểm \(z_1=0\) mà không quy định trước đạo hàm dưới?

### Bài 6 — Thiết kế thử nghiệm thực tế

Một nhóm muốn phân loại âm thanh "máy hoạt động bình thường" và "máy có dấu hiệu bất thường" từ vector 20 đặc trưng đã trích xuất. Mỗi bản ghi dài được cắt thành nhiều đoạn, nên các đoạn từ một bản ghi có tương quan.

1. Thiết kế MLP hai lớp với đầu ra và loss phù hợp.
2. Nêu cách tách train/validation/test để hạn chế rò rỉ.
3. Chọn metric nếu âm thanh bất thường chỉ chiếm khoảng 5% mẫu.
4. Nêu các điều kiện cần giữ cố định khi so MLP của nhóm với một mô hình tuyến tính.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** \(X:[16,5]\), \(W_1:[5,7]\), \(b_1:[1,7]\), \(Z_1,A_1:[16,7]\), \(W_2:[7,1]\), \(b_2:[1,1]\), \(Z_2,Y:[16,1]\). Số tham số: \(5\cdot7+7+7+1=50\). Gradient cùng shape với tham số tương ứng.

**Bài 2.** \(z=3(0{,}2)-0{,}1=0{,}5\), \(p=\sigma(0{,}5)\approx0{,}62246\). Vì \(y=0\), \(\partial J/\partial z=p-y\approx0{,}62246\); \(\partial J/\partial w=(p-y)x\approx1{,}86738\); \(\partial J/\partial b\approx0{,}62246\). Cập nhật: \(w_{\mathrm{mới}}\approx0{,}01326\), \(b_{\mathrm{mới}}\approx-0{,}16225\).

**Bài 3.** Đạo hàm thật của tanh là \(1-\tanh^2(z)\). Viết \(1-A_1\) làm \(\Delta_1\) sai; các gradient `W1` và `b1` sẽ lệch đạo hàm số. Gradient `W2`, `b2` vẫn có thể đúng vì chúng được tính từ \(\Delta_2\) và activation forward, trước khi truyền về lớp ẩn.

**Bài 4.** Nếu dùng mean loss theo từng batch, \(\Delta_2=(P-Y)/B_t\) với \(B_t\) là kích thước **thực tế** của batch: 4, 4, rồi **2**. Chia batch cuối cho 4 làm giảm sai mức gradient. Nếu cần trung bình loss của **cả epoch**, phải lấy trung bình có trọng số theo tổng số mẫu hoặc cộng loss từng mẫu rồi chia 10.

**Bài 5.** \(A_1=\max(0,Z_1)\) và \(\Delta_1=(\Delta_2W_2^\top)\odot\mathbf{1}[Z_1>0]\). ReLU không khả vi cổ điển tại 0; sai phân hai phía có thể không bằng quy ước đạo hàm dưới của implementation tại điểm gãy.

**Bài 6.** Có thể dùng `Linear(20,H) → tanh/ReLU → Linear(H,1)`, với BCE từ logits và sigmoid khi cần đọc xác suất. Chia theo **bản ghi hoặc phiên thu âm**, không trộn đoạn cùng bản ghi giữa các tập; cân nhắc tách theo thiết bị nếu môi trường triển khai thay đổi. Theo dõi precision, recall và PR-AUC/F1 của lớp bất thường, không chỉ accuracy. Giữ cách chia, tiền xử lý từ train, nhãn, metric, ngân sách huấn luyện và ghi seed/optimizer để so sánh minh bạch.

</details>

## 11. Kết nối lý thuyết với kỹ năng thực hành

- **Forward pass** là chuỗi biến đổi số học từ \(X\) tới logits và loss; **backward pass** áp dụng quy tắc dây chuyền theo hướng ngược lại để tìm đạo hàm của loss theo từng tham số.
- **Shape là một phần của công thức**: \(X^\top\Delta_1\) và \(A_1^\top\Delta_2\) có kích thước đúng bằng các ma trận trọng số cần cập nhật. Kiểm tra shape giúp bắt lỗi trước khi tối ưu.
- **Mean loss theo batch** đưa hệ số \(1/B\) vào gradient một lần; bias gradient cần cộng trên trục batch, giữ shape của bias.
- **BCE từ logits** nên được tính bằng biểu thức ổn định số; sai khác giữa xác suất và nhãn tạo \(\Delta_2=(P-Y)/B\).
- **Gradient checking** bằng sai phân trung tâm giúp xác minh implementation của gradient trước khi dùng kết quả để đưa ra kết luận.
- **Khởi tạo, phi tuyến, optimizer và giao thức đánh giá** cùng quyết định kết quả thực nghiệm. Khớp bốn điểm XOR là bài kiểm tra kỹ thuật, không phải phép đánh giá năng lực mô hình trên dữ liệu mới.

Khi đã tự triển khai được mạng \(2\rightarrow8\rightarrow1\), người học có thể đối chiếu từng bước với `forward()`, `loss.backward()` và `optimizer.step()` của framework học sâu. Điều quan trọng là hiểu **tensor nào được tính, gradient nào được lan truyền, tham số nào được cập nhật và chỉ số nào chứng minh mô hình học tốt trên dữ liệu chưa thấy**.
