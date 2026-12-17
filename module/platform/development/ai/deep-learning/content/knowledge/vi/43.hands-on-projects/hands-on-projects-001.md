# Triển khai MLP từ đầu và kiểm chứng gradient bằng sai phân hữu hạn

> **Học phần:** **AI_DEEP_LEARNING** — chương **Dự án thực hành**. Dự án xây dựng mạng perceptron nhiều lớp (MLP) bằng NumPy, huấn luyện bộ phân loại XOR hai chiều và kiểm tra phép lan truyền ngược bằng sai phân hữu hạn trung tâm. Người học tự cài đặt khởi tạo tham số, forward pass, softmax ổn định số, cross-entropy, gradient giải tích, Adam và vòng lặp mini-batch. Trọng tâm là xác minh gradient trước khi huấn luyện, bảo đảm hàm loss nhất quán trong cả hai phép tính và diễn giải sai lệch số học.

## 1. Mục tiêu dự án

Sau bài học, người học có thể:

1. Mô tả cấu trúc MLP gồm input, hidden và output layers.
2. Phân biệt forward pass, loss computation và backward pass.
3. Tạo bài toán XOR phi tuyến với train/validation/test split.
4. Chuẩn hóa feature bằng thống kê chỉ lấy từ train set.
5. Cài đặt tanh, softmax ổn định số và cross-entropy bằng NumPy.
6. Suy ra gradient weights và biases bằng chain rule.
7. Cài đặt backpropagation cho MLP hai hidden layers.
8. Tính gradient số bằng sai phân hữu hạn trung tâm.
9. So sánh gradient giải tích và gradient số theo từng tensor.
10. Hiểu epsilon, dtype, tolerance và relative error.
11. Nhận diện lỗi thường gặp khi gradient check.
12. Huấn luyện MLP bằng mini-batch Adam.
13. Theo dõi loss, accuracy và khả năng tổng quát hóa.
14. Tách lỗi implementation khỏi vấn đề optimization và dữ liệu.
15. Lập báo cáo có seed, cấu hình, kết quả và giới hạn.

## 2. Bài toán và phạm vi

### 2.1. Vì sao chọn XOR?

XOR là bài toán phân loại phi tuyến kinh điển. Với hai đầu vào \(x_1,x_2\), nhãn phụ thuộc việc hai dấu có giống nhau hay không:

| \(x_1\) | \(x_2\) | Nhãn |
| ---: | ---: | ---: |
| âm | âm | 1 |
| âm | dương | 0 |
| dương | âm | 0 |
| dương | dương | 1 |

Một mô hình tuyến tính không thể tách hai lớp bằng một đường thẳng duy nhất. Hidden layers với activation phi tuyến cho phép MLP học ranh giới quyết định cần thiết.

Dữ liệu dự án gồm nhiều điểm nhiễu Gaussian quanh bốn góc phần tư, không chỉ bốn điểm lý tưởng. Nhờ vậy có thể thực hành chia dữ liệu, huấn luyện và đánh giá.

### 2.2. Phạm vi triển khai

Dự án dùng Python 3, NumPy, kiểu số **float64** cho gradient checking, MLP fully connected có hai hidden layers, tanh, softmax, categorical cross-entropy và Adam.

Không dùng framework deep learning để tính forward hoặc backward. Mục tiêu là tự hiện thực phép tính và hiểu rõ gradient. Có thể dùng thư viện vẽ biểu đồ sau khi phần lõi hoạt động.

### 2.3. Kiến trúc

Với input hai chiều, hidden dimensions 16 và 16, output hai lớp:

\[
2 \rightarrow 16 \rightarrow 16 \rightarrow 2.
\]

Mỗi hidden layer thực hiện:

\[
Z^{(l)}=A^{(l-1)}W^{(l)}+b^{(l)},
\qquad
A^{(l)}=\tanh(Z^{(l)}).
\]

Output layer tạo logits:

\[
Z^{(3)}=A^{(2)}W^{(3)}+b^{(3)}.
\]

Softmax chuyển logits thành xác suất:

\[
P_{ic}=
\frac{\exp(Z^{(3)}_{ic})}
{\sum_{j=1}^{C}\exp(Z^{(3)}_{ij})}.
\]

### 2.4. Luồng dữ liệu và tính toán

~~~text
2D input X
    |
    v
Linear(W1, b1) -> tanh
    |
    v
Linear(W2, b2) -> tanh
    |
    v
Linear(W3, b3) -> logits
    |
    v
softmax -> cross-entropy loss
    |
    v
backpropagation -> gradients dW, db
    |
    v
Adam update
~~~

Gradient checking được thực hiện trên một mạng nhỏ trước vòng huấn luyện đầy đủ.

## 3. Tạo dữ liệu XOR có nhiễu

### 3.1. Sinh bốn cụm

Chọn tâm bốn cụm:

\[
(-1,-1),(-1,+1),(+1,-1),(+1,+1).
\]

Hai cụm cùng dấu thuộc lớp 1; hai cụm trái dấu thuộc lớp 0. Mỗi điểm lấy từ Gaussian quanh tâm:

\[
x\sim\mathcal{N}(\mu,\sigma^2 I).
\]

Tham số \(\sigma\) điều khiển độ chồng lấn. Khi \(\sigma\) lớn, bài toán khó hơn và có thể có vùng không thể phân loại hoàn hảo.

### 3.2. Tách train, validation và test

Dùng stratified split theo nhãn:
- train: 70%;
- validation: 15%;
- test: 15%.

Validation dùng để chọn hyperparameters hoặc checkpoint. Test chỉ dùng đánh giá cuối sau khi khóa cấu hình.

### 3.3. Chuẩn hóa dữ liệu

Với mỗi feature j:

\[
\mu_j=\frac{1}{N_{\mathrm{train}}}\sum_{i\in train}x_{ij},
\]

\[
s_j=\sqrt{\frac{1}{N_{\mathrm{train}}}
\sum_{i\in train}(x_{ij}-\mu_j)^2}.
\]

Biến đổi mọi split bằng thống kê train:

\[
\tilde x_{ij}=\frac{x_{ij}-\mu_j}{s_j}.
\]

Nếu \(s_j\) gần zero, thay bằng 1. Không fit scaler riêng trên validation hoặc test vì sẽ làm rò rỉ thông tin phân phối.

## 4. Tham số và quy ước shape

### 4.1. Quy ước batch-first

Mỗi hàng là một sample:

| Tensor | Shape |
| --- | --- |
| X | [B, input_dim] |
| W1 | [input_dim, hidden1] |
| b1 | [hidden1] |
| W2 | [hidden1, hidden2] |
| b2 | [hidden2] |
| W3 | [hidden2, num_classes] |
| b3 | [num_classes] |
| logits / probabilities | [B, num_classes] |
| y | [B] |

Giữ quy ước này nhất quán trong forward, backward và finite differences.

### 4.2. Khởi tạo Xavier

Với tanh, dùng Xavier/Glorot initialization:

\[
W_{ij}\sim
\mathcal{N}\left(0,\frac{2}{fan_{in}+fan_{out}}\right).
\]

Bias khởi tạo zero. Khởi tạo quá lớn có thể làm tanh bão hòa, đạo hàm gần zero và khiến optimization khó khăn.

### 4.3. Bộ tham số

Ký hiệu:

\[
\theta=\{W_1,b_1,W_2,b_2,W_3,b_3\}.
\]

Trong code, dùng dictionary có key cố định. Gradient dictionary phải có đúng key và shape tương ứng với params.

## 5. Forward pass

### 5.1. Linear layer

Với batch X:

\[
Z=XW+b.
\]

Nếu X có shape [B,D], W có shape [D,H], thì Z có shape [B,H]. Bias được broadcast qua B mẫu.

### 5.2. Tanh activation

\[
\tanh(z)=\frac{e^z-e^{-z}}{e^z+e^{-z}},
\qquad
\frac{d}{dz}\tanh(z)=1-\tanh^2(z).
\]

Tanh liên tục và khả vi, thuận tiện cho finite-difference checks. ReLU không khả vi tại zero; perturbation đi qua điểm gãy có thể khiến gradient số không khớp với quy ước subgradient của implementation.

### 5.3. Softmax ổn định số

Softmax trực tiếp có thể overflow khi logits lớn. Trừ giá trị lớn nhất trong mỗi hàng không thay đổi xác suất:

\[
m_i=\max_c z_{ic},
\qquad
P_{ic}=
\frac{\exp(z_{ic}-m_i)}
{\sum_j\exp(z_{ij}-m_i)}.
\]

Mỗi hàng xác suất phải có tổng gần 1.

## 6. Hàm loss

### 6.1. Cross-entropy

Với one-hot target Y và probabilities P:

\[
L_{\mathrm{CE}}
=
-\frac{1}{B}
\sum_{i=1}^{B}\sum_{c=1}^{C}
Y_{ic}\log P_{ic}.
\]

Trong code, labels là integer class IDs. Có thể lấy log-probability tại class đúng mà không cần tạo one-hot matrix.

### 6.2. Log-sum-exp

Để tránh tính log-softmax sau khi xác suất đã underflow, tính log-softmax trực tiếp:

\[
\log P_{ic}
=
(z_{ic}-m_i)
-
\log\sum_j\exp(z_{ij}-m_i).
\]

Loss:

\[
L_{\mathrm{CE}}
=
-\frac{1}{B}\sum_i \log P_{i,y_i}.
\]

### 6.3. L2 regularization

Dự án thêm weight decay chỉ lên weights:

\[
L_{\mathrm{reg}}
=
\frac{\lambda}{2}
\left(
\|W_1\|_F^2+
\|W_2\|_F^2+
\|W_3\|_F^2
\right),
\qquad
L=L_{\mathrm{CE}}+L_{\mathrm{reg}}.
\]

Gradient của regularization:

\[
\frac{\partial L_{\mathrm{reg}}}{\partial W_l}
=\lambda W_l,
\qquad
\frac{\partial L_{\mathrm{reg}}}{\partial b_l}=0.
\]

Finite-difference loss và analytic gradients phải dùng cùng weight decay, reduction và batch.

## 7. Suy ra backpropagation

### 7.1. Gradient tại output

Với softmax kết hợp cross-entropy:

\[
\frac{\partial L}{\partial Z^{(3)}}
=
\frac{P-Y}{B}.
\]

Đặt:

\[
\Delta_3=\frac{P-Y}{B}.
\]

Khi đó:

\[
\frac{\partial L}{\partial W_3}
=(A_2)^T\Delta_3+\lambda W_3,
\qquad
\frac{\partial L}{\partial b_3}
=\sum_i\Delta_{3,i}.
\]

### 7.2. Gradient hidden layer thứ hai

\[
\frac{\partial L}{\partial A_2}
=\Delta_3 W_3^T,
\]

\[
\Delta_2=
(\Delta_3 W_3^T)\odot(1-A_2^2).
\]

Sau đó:

\[
\frac{\partial L}{\partial W_2}
=A_1^T\Delta_2+\lambda W_2,
\qquad
\frac{\partial L}{\partial b_2}
=\sum_i\Delta_{2,i}.
\]

### 7.3. Gradient hidden layer thứ nhất

\[
\Delta_1=
(\Delta_2 W_2^T)\odot(1-A_1^2),
\]

\[
\frac{\partial L}{\partial W_1}
=X^T\Delta_1+\lambda W_1,
\qquad
\frac{\partial L}{\partial b_1}
=\sum_i\Delta_{1,i}.
\]

### 7.4. Kiểm tra shape

| Gradient | Shape |
| --- | --- |
| dW1 | [input_dim, hidden1] |
| db1 | [hidden1] |
| dW2 | [hidden1, hidden2] |
| db2 | [hidden2] |
| dW3 | [hidden2, num_classes] |
| db3 | [num_classes] |

Nếu shape sai, thường có lỗi transpose hoặc batch axis. Truy ngược phép nhân ma trận thay vì sửa bằng broadcasting tùy tiện.

## 8. Gradient checking bằng sai phân hữu hạn

### 8.1. Ý tưởng

Backpropagation cho gradient giải tích:

\[
g_j=\frac{\partial L}{\partial\theta_j}.
\]

Sai phân hữu hạn trung tâm xấp xỉ:

\[
\hat g_j=
\frac{
L(\theta_j+\epsilon)-L(\theta_j-\epsilon)
}{2\epsilon}.
\]

Thực hiện cho từng tham số rồi so sánh \(\hat g_j\) với \(g_j\).

### 8.2. Vì sao dùng central difference?

Forward difference:

\[
\frac{L(\theta+\epsilon)-L(\theta)}{\epsilon}
\]

có sai số cắt cụt bậc \(O(\epsilon)\).

Central difference:

\[
\frac{L(\theta+\epsilon)-L(\theta-\epsilon)}{2\epsilon}
\]

có sai số cắt cụt bậc \(O(\epsilon^2)\) khi hàm đủ trơn. Nó cần hai lần đánh giá loss cho mỗi tham số.

### 8.3. Chọn epsilon

Epsilon quá lớn làm sai số do độ cong tăng. Epsilon quá nhỏ khiến floating-point rounding chi phối, hai loss gần nhau bị trừ nhau và phép chia khuếch đại noise.

Với float64 và tanh, \(10^{-5}\) là điểm bắt đầu thực dụng. Không có epsilon tối ưu cho mọi hàm và scale tham số. Có thể thử \(10^{-4},10^{-5},10^{-6}\) và xem độ ổn định.

### 8.4. Sai số tuyệt đối và tương đối

\[
E_{\mathrm{abs}}=|g-\hat g|,
\]

\[
E_{\mathrm{rel}}=
\frac{|g-\hat g|}
{\max(\tau,|g|+|\hat g|)}.
\]

Khi cả hai gradient gần zero, relative error có thể lớn dù absolute error nhỏ. Vì vậy nên báo cả hai và không diễn giải một phần tử gần zero riêng lẻ.

### 8.5. Vì sao kiểm tra trên mạng nhỏ?

Nếu có P tham số, central finite differences cần xấp xỉ 2P lần tính loss. Với mạng lớn, chi phí cao. Gradient check nên dùng batch nhỏ, hidden dimensions nhỏ, float64, dropout tắt, BatchNorm ở inference/frozen mode hoặc loại bỏ và random seed cố định.

Sau khi kiểm tra mạng nhỏ, có thể kiểm tra subset tham số của mạng lớn.

### 8.6. Những điều phải giữ cố định

Trong suốt phép kiểm tra:
- cùng batch X và y;
- cùng tham số còn lại;
- cùng regularization;
- cùng loss reduction;
- không shuffle;
- không dropout/random augmentation;
- không update optimizer;
- không thay đổi trạng thái model giữa hai lần perturbation.

Gradient check kiểm tra đạo hàm của một objective xác định. Nếu objective thay đổi ngẫu nhiên giữa hai lần tính loss, so sánh không có ý nghĩa.

## 9. Mã nguồn hoàn chỉnh bằng NumPy

Đặt mã dưới đây vào file **mlp_numpy.py**. Cài NumPy trong môi trường Python rồi chạy lệnh **python mlp_numpy.py** từ thư mục chứa file. Chỉ cần NumPy; không dùng framework deep learning để thực hiện forward/backward.

~~~python
import numpy as np


def make_xor_dataset(n_per_cluster=250, noise=0.35, seed=7):
    if n_per_cluster < 2:
        raise ValueError("n_per_cluster must be at least 2")
    if noise <= 0:
        raise ValueError("noise must be positive")

    rng = np.random.default_rng(seed)
    clusters = [
        (-1.0, -1.0, 1),
        (-1.0,  1.0, 0),
        ( 1.0, -1.0, 0),
        ( 1.0,  1.0, 1),
    ]

    feature_parts = []
    label_parts = []

    for center_x, center_y, label in clusters:
        center = np.array([center_x, center_y], dtype=np.float64)
        points = rng.normal(
            loc=center,
            scale=noise,
            size=(n_per_cluster, 2),
        )
        labels = np.full(n_per_cluster, label, dtype=np.int64)
        feature_parts.append(points)
        label_parts.append(labels)

    X = np.vstack(feature_parts)
    y = np.concatenate(label_parts)
    order = rng.permutation(len(y))
    return X[order], y[order]


def stratified_split(
    X,
    y,
    train_fraction=0.70,
    validation_fraction=0.15,
    seed=13,
):
    if not (0.0 < train_fraction < 1.0):
        raise ValueError("Invalid train_fraction")
    if not (0.0 < validation_fraction < 1.0):
        raise ValueError("Invalid validation_fraction")
    if train_fraction + validation_fraction >= 1.0:
        raise ValueError("A non-empty test fraction is required")

    rng = np.random.default_rng(seed)
    train_indices = []
    validation_indices = []
    test_indices = []

    for label in np.unique(y):
        indices = np.flatnonzero(y == label)
        rng.shuffle(indices)

        n_train = int(len(indices) * train_fraction)
        n_validation = int(len(indices) * validation_fraction)

        train_indices.extend(indices[:n_train])
        validation_indices.extend(
            indices[n_train:n_train + n_validation]
        )
        test_indices.extend(indices[n_train + n_validation:])

    train_indices = np.asarray(train_indices, dtype=np.int64)
    validation_indices = np.asarray(validation_indices, dtype=np.int64)
    test_indices = np.asarray(test_indices, dtype=np.int64)

    rng.shuffle(train_indices)
    rng.shuffle(validation_indices)
    rng.shuffle(test_indices)

    return (
        X[train_indices],
        y[train_indices],
        X[validation_indices],
        y[validation_indices],
        X[test_indices],
        y[test_indices],
    )


def fit_standardizer(X_train):
    mean = X_train.mean(axis=0)
    scale = X_train.std(axis=0)
    scale = np.where(scale < 1e-12, 1.0, scale)
    return mean, scale


def apply_standardizer(X, mean, scale):
    return (X - mean) / scale


def init_params(input_dim, hidden1, hidden2, output_dim, seed=21):
    if min(input_dim, hidden1, hidden2, output_dim) < 1:
        raise ValueError("All layer dimensions must be positive")

    rng = np.random.default_rng(seed)

    def xavier_normal(fan_in, fan_out):
        std = np.sqrt(2.0 / (fan_in + fan_out))
        return rng.normal(
            loc=0.0,
            scale=std,
            size=(fan_in, fan_out),
        )

    return {
        "W1": xavier_normal(input_dim, hidden1),
        "b1": np.zeros(hidden1, dtype=np.float64),
        "W2": xavier_normal(hidden1, hidden2),
        "b2": np.zeros(hidden2, dtype=np.float64),
        "W3": xavier_normal(hidden2, output_dim),
        "b3": np.zeros(output_dim, dtype=np.float64),
    }


def forward_logits(X, params):
    z1 = X @ params["W1"] + params["b1"]
    a1 = np.tanh(z1)

    z2 = a1 @ params["W2"] + params["b2"]
    a2 = np.tanh(z2)

    logits = a2 @ params["W3"] + params["b3"]

    cache = {
        "X": X,
        "A1": a1,
        "A2": a2,
        "logits": logits,
    }
    return logits, cache


def log_softmax(logits):
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    log_normalizer = np.log(
        np.sum(np.exp(shifted), axis=1, keepdims=True)
    )
    return shifted - log_normalizer


def softmax(logits):
    return np.exp(log_softmax(logits))


def predict_proba(X, params):
    logits, _ = forward_logits(X, params)
    return softmax(logits)


def predict(X, params):
    return np.argmax(predict_proba(X, params), axis=1)


def validate_batch(X, y, params):
    if X.ndim != 2:
        raise ValueError("X must have shape [batch, features]")
    if y.ndim != 1:
        raise ValueError("y must have shape [batch]")
    if len(X) != len(y):
        raise ValueError("X and y must have the same batch size")
    if len(y) == 0:
        raise ValueError("Empty batches are not allowed")
    if not np.issubdtype(y.dtype, np.integer):
        raise TypeError("Labels must be integer class IDs")
    if np.any(y < 0) or np.any(y >= params["b3"].shape[0]):
        raise ValueError("Label ID is outside the output class range")


def loss_value(X, y, params, weight_decay=0.0):
    validate_batch(X, y, params)
    if weight_decay < 0:
        raise ValueError("weight_decay must be non-negative")

    logits, _ = forward_logits(X, params)
    log_probs = log_softmax(logits)
    data_loss = -np.mean(log_probs[np.arange(len(y)), y])

    reg_loss = 0.5 * weight_decay * (
        np.sum(params["W1"] ** 2)
        + np.sum(params["W2"] ** 2)
        + np.sum(params["W3"] ** 2)
    )
    return float(data_loss + reg_loss)


def loss_and_grads(X, y, params, weight_decay=0.0):
    validate_batch(X, y, params)
    if weight_decay < 0:
        raise ValueError("weight_decay must be non-negative")

    logits, cache = forward_logits(X, params)
    log_probs = log_softmax(logits)
    probs = np.exp(log_probs)

    batch_size = len(y)
    data_loss = -np.mean(log_probs[np.arange(batch_size), y])

    reg_loss = 0.5 * weight_decay * (
        np.sum(params["W1"] ** 2)
        + np.sum(params["W2"] ** 2)
        + np.sum(params["W3"] ** 2)
    )
    loss = float(data_loss + reg_loss)

    d_logits = probs.copy()
    d_logits[np.arange(batch_size), y] -= 1.0
    d_logits /= batch_size

    dW3 = cache["A2"].T @ d_logits
    db3 = np.sum(d_logits, axis=0)

    dA2 = d_logits @ params["W3"].T
    dZ2 = dA2 * (1.0 - cache["A2"] ** 2)

    dW2 = cache["A1"].T @ dZ2
    db2 = np.sum(dZ2, axis=0)

    dA1 = dZ2 @ params["W2"].T
    dZ1 = dA1 * (1.0 - cache["A1"] ** 2)

    dW1 = cache["X"].T @ dZ1
    db1 = np.sum(dZ1, axis=0)

    dW1 += weight_decay * params["W1"]
    dW2 += weight_decay * params["W2"]
    dW3 += weight_decay * params["W3"]

    grads = {
        "W1": dW1,
        "b1": db1,
        "W2": dW2,
        "b2": db2,
        "W3": dW3,
        "b3": db3,
    }
    return loss, grads


def numerical_gradients(
    X,
    y,
    params,
    weight_decay=0.0,
    epsilon=1e-5,
):
    if epsilon <= 0:
        raise ValueError("epsilon must be positive")

    numeric = {}

    for name, value in params.items():
        numeric[name] = np.zeros_like(value, dtype=np.float64)

        for index in np.ndindex(value.shape):
            original_value = value[index]
            try:
                value[index] = original_value + epsilon
                loss_plus = loss_value(X, y, params, weight_decay)

                value[index] = original_value - epsilon
                loss_minus = loss_value(X, y, params, weight_decay)
            finally:
                value[index] = original_value

            numeric[name][index] = (
                loss_plus - loss_minus
            ) / (2.0 * epsilon)

    return numeric


def gradient_check(
    X,
    y,
    params,
    weight_decay=0.0,
    epsilon=1e-5,
    absolute_tolerance=1e-7,
    relative_tolerance=1e-5,
):
    _, analytic = loss_and_grads(X, y, params, weight_decay)
    numeric = numerical_gradients(
        X, y, params, weight_decay, epsilon
    )

    reports = []
    all_absolute_errors = []
    all_relative_errors = []

    for name in params:
        analytic_flat = analytic[name].ravel()
        numeric_flat = numeric[name].ravel()

        absolute = np.abs(analytic_flat - numeric_flat)
        denominator = np.abs(analytic_flat) + np.abs(numeric_flat)

        valid = denominator > 1e-6
        relative = np.zeros_like(absolute)
        relative[valid] = absolute[valid] / denominator[valid]

        max_absolute = float(np.max(absolute))
        max_relative = (
            float(np.max(relative[valid]))
            if np.any(valid) else 0.0
        )

        reports.append({
            "parameter": name,
            "max_absolute_error": max_absolute,
            "max_relative_error": max_relative,
            "num_elements": int(analytic_flat.size),
        })
        all_absolute_errors.extend(absolute.tolist())
        all_relative_errors.extend(relative[valid].tolist())

    global_max_absolute = max(all_absolute_errors)
    global_max_relative = (
        max(all_relative_errors) if all_relative_errors else 0.0
    )

    passed = (
        global_max_absolute <= absolute_tolerance
        and global_max_relative <= relative_tolerance
    )

    return {
        "passed": bool(passed),
        "max_absolute_error": float(global_max_absolute),
        "max_relative_error": float(global_max_relative),
        "absolute_tolerance": absolute_tolerance,
        "relative_tolerance": relative_tolerance,
        "epsilon": epsilon,
        "by_parameter": reports,
    }


def init_adam_state(params):
    return {
        "m": {name: np.zeros_like(value) for name, value in params.items()},
        "v": {name: np.zeros_like(value) for name, value in params.items()},
        "t": 0,
    }


def adam_step(
    params,
    grads,
    state,
    learning_rate=0.01,
    beta1=0.9,
    beta2=0.999,
    epsilon=1e-8,
):
    if learning_rate <= 0:
        raise ValueError("learning_rate must be positive")

    state["t"] += 1
    t = state["t"]

    for name in params:
        state["m"][name] = (
            beta1 * state["m"][name]
            + (1.0 - beta1) * grads[name]
        )
        state["v"][name] = (
            beta2 * state["v"][name]
            + (1.0 - beta2) * (grads[name] ** 2)
        )

        m_hat = state["m"][name] / (1.0 - beta1 ** t)
        v_hat = state["v"][name] / (1.0 - beta2 ** t)

        params[name] -= (
            learning_rate
            * m_hat
            / (np.sqrt(v_hat) + epsilon)
        )


def evaluate(X, y, params, weight_decay=0.0):
    loss = loss_value(X, y, params, weight_decay)
    predictions = predict(X, params)
    accuracy = float(np.mean(predictions == y))
    return {
        "loss": loss,
        "accuracy": accuracy,
        "num_samples": int(len(y)),
    }


def train_model(
    X_train,
    y_train,
    X_validation,
    y_validation,
    hidden1=16,
    hidden2=16,
    epochs=500,
    batch_size=64,
    learning_rate=0.01,
    weight_decay=1e-4,
    seed=31,
):
    if epochs < 1 or batch_size < 1:
        raise ValueError("epochs and batch_size must be positive")

    params = init_params(
        input_dim=X_train.shape[1],
        hidden1=hidden1,
        hidden2=hidden2,
        output_dim=int(np.max(y_train)) + 1,
        seed=seed,
    )
    optimizer_state = init_adam_state(params)
    rng = np.random.default_rng(seed + 1)
    history = []

    for epoch in range(1, epochs + 1):
        order = rng.permutation(len(y_train))
        X_epoch = X_train[order]
        y_epoch = y_train[order]

        for start in range(0, len(y_epoch), batch_size):
            end = start + batch_size
            X_batch = X_epoch[start:end]
            y_batch = y_epoch[start:end]

            _, grads = loss_and_grads(
                X_batch, y_batch, params, weight_decay
            )
            adam_step(
                params,
                grads,
                optimizer_state,
                learning_rate=learning_rate,
            )

        if epoch == 1 or epoch % 25 == 0 or epoch == epochs:
            train_metrics = evaluate(
                X_train, y_train, params, weight_decay
            )
            validation_metrics = evaluate(
                X_validation, y_validation, params, weight_decay
            )

            history.append({
                "epoch": epoch,
                "train_loss": train_metrics["loss"],
                "train_accuracy": train_metrics["accuracy"],
                "validation_loss": validation_metrics["loss"],
                "validation_accuracy": validation_metrics["accuracy"],
            })

    return params, history


def main():
    X, y = make_xor_dataset(
        n_per_cluster=250,
        noise=0.35,
        seed=7,
    )

    (
        X_train,
        y_train,
        X_validation,
        y_validation,
        X_test,
        y_test,
    ) = stratified_split(X, y, seed=13)

    mean, scale = fit_standardizer(X_train)
    X_train = apply_standardizer(X_train, mean, scale)
    X_validation = apply_standardizer(X_validation, mean, scale)
    X_test = apply_standardizer(X_test, mean, scale)

    # Gradient check on a small network and a small fixed batch.
    check_params = init_params(
        input_dim=2,
        hidden1=4,
        hidden2=3,
        output_dim=2,
        seed=21,
    )
    check_size = min(8, len(X_train))

    # Smoke checks before the numerical gradient comparison.
    smoke_X = X_train[:check_size]
    smoke_y = y_train[:check_size]
    smoke_probs = predict_proba(smoke_X, check_params)
    if not np.isfinite(smoke_probs).all():
        raise RuntimeError("Non-finite probabilities in forward pass")
    if not np.allclose(smoke_probs.sum(axis=1), 1.0, atol=1e-10):
        raise RuntimeError("Softmax rows do not sum to one")

    smoke_loss, smoke_grads = loss_and_grads(
        smoke_X, smoke_y, check_params, weight_decay=0.03
    )
    if not np.isclose(
        smoke_loss,
        loss_value(smoke_X, smoke_y, check_params, weight_decay=0.03),
        rtol=1e-12,
        atol=1e-12,
    ):
        raise RuntimeError("Loss implementations are inconsistent")
    for name in check_params:
        if smoke_grads[name].shape != check_params[name].shape:
            raise RuntimeError(f"Gradient shape mismatch for {name}")

    check_result = gradient_check(
        smoke_X,
        smoke_y,
        check_params,
        weight_decay=0.03,
        epsilon=1e-5,
    )

    print("Gradient check:", check_result)
    if not check_result["passed"]:
        raise RuntimeError(
            "Gradient check failed; inspect parameter-wise errors."
        )

    params, history = train_model(
        X_train,
        y_train,
        X_validation,
        y_validation,
        hidden1=16,
        hidden2=16,
        epochs=500,
        batch_size=64,
        learning_rate=0.01,
        weight_decay=1e-4,
        seed=31,
    )

    print("Last training record:", history[-1])

    # Use the test split only after model/configuration are fixed.
    test_metrics = evaluate(
        X_test, y_test, params, weight_decay=1e-4
    )
    print("Final test metrics:", test_metrics)


if __name__ == "__main__":
    main()
~~~

## 10. Kiểm tra gradient từng bước

### 10.1. Chạy gradient check trước training

Chương trình tạo mạng nhỏ 2→4→3→2 và lấy tối đa tám mẫu train để kiểm tra. Mạng nhỏ làm cho số lần tính loss đủ thấp để kiểm tra toàn bộ phần tử của W và b.

Kết quả trả về:
- **passed**;
- **max_absolute_error**;
- **max_relative_error**;
- sai số lớn nhất theo từng tensor;
- số phần tử được kiểm tra;
- epsilon và tolerance.

Không dùng kết quả gradient check trên mạng nhỏ để khẳng định mọi cấu hình mạng lớn đều đúng. Nó xác minh implementation cho các đường tính đã được kiểm tra.

### 10.2. Tiêu chí đọc kết quả

Với float64, tanh và central difference, sai số thường có thể rất nhỏ. Trong code:
- absolute tolerance mặc định: \(10^{-7}\);
- relative tolerance mặc định: \(10^{-5}\);
- epsilon mặc định: \(10^{-5}\).

Đây là ngưỡng khởi đầu cho bài toán nhỏ, không phải hằng số phổ quát. Nếu fail:
1. xem tensor nào có sai số lớn;
2. xem sai số absolute hay relative chi phối;
3. thử epsilon lân cận;
4. kiểm tra regularization và batch reduction;
5. kiểm tra transpose và activation derivative.

### 10.3. Vì sao phải kiểm tra bias?

Lỗi backprop thường gặp là tính đúng dW nhưng sai db do cộng nhầm trục. Với batch-first, bias gradient là tổng theo batch axis:

\[
db=\sum_{i=1}^{B}dZ_i.
\]

Gradient checker phải bao gồm cả weights lẫn biases. Không chỉ kiểm tra một layer hoặc một vài weights rồi kết luận toàn mạng đúng.

### 10.4. Vì sao regularization phải có trong cả hai phía?

Nếu analytic gradient cộng \(\lambda W\) nhưng numerical loss không chứa L2 penalty, gradient sẽ không thể khớp. Ngược lại, nếu loss có regularization nhưng analytic gradient quên nó, gradient check sẽ phát hiện sai lệch ở weights.

Bias không được regularize trong objective hiện tại, nên gradient bias không có thành phần \(\lambda b\).

## 11. Huấn luyện và theo dõi mô hình

### 11.1. Mini-batch training

Mỗi epoch:
1. xáo trộn chỉ số train;
2. chia thành mini-batches;
3. tính loss và gradients;
4. cập nhật parameters bằng Adam;
5. đánh giá train và validation theo lịch.

Không shuffle validation/test. Dùng validation để so sánh cấu hình.

### 11.2. Adam

Adam duy trì trung bình động bậc nhất và bậc hai:

\[
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
\qquad
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
\]

Hiệu chỉnh bias:

\[
\hat m_t=\frac{m_t}{1-\beta_1^t},
\qquad
\hat v_t=\frac{v_t}{1-\beta_2^t}.
\]

Cập nhật:

\[
\theta_t=
\theta_{t-1}-
\eta\frac{\hat m_t}{\sqrt{\hat v_t}+\epsilon}.
\]

Gradient checker chỉ kiểm tra loss và gradient; nó không kiểm tra tính đúng của optimizer. Có thể kiểm tra Adam riêng bằng bài toán một tham số có gradient biết trước.

### 11.3. Theo dõi train và validation

Quan sát train loss giảm, validation loss có xu hướng giảm rồi ổn định, train/validation accuracy không chênh quá lớn. Validation loss tăng trong khi train loss tiếp tục giảm có thể là overfitting.

Không đòi hỏi loss giảm tuyệt đối ở từng mini-batch vì SGD/Adam có nhiễu. So sánh xu hướng qua epoch.

### 11.4. Đánh giá test

Chỉ chạy test sau khi đã chọn hidden dimensions, learning rate, batch size, epochs, weight decay và seed hoặc quy tắc lặp seed. Nếu dùng test để chọn hyperparameters, kết quả test không còn là đánh giá độc lập.

## 12. Phân tích lỗi khi gradient check thất bại

### 12.1. Sai đạo hàm activation

Với tanh:

\[
dZ=dA\odot(1-A^2).
\]

Các lỗi thường gặp:
- dùng \(1-Z^2\) thay vì \(1-A^2\);
- quên element-wise multiplication;
- dùng nhầm activation của layer khác;
- tính derivative trên batch đã bị overwrite.

### 12.2. Sai thứ tự nhân ma trận

Nếu:

\[
Z=XW,
\]

thì:

\[
dW=X^TdZ,\qquad dX=dZW^T.
\]

Nhầm W và \(W^T\) có thể tạo shape hợp lệ ở một số mạng vuông nhưng gradient vẫn sai. Gradient check giúp phát hiện loại lỗi khó thấy này.

### 12.3. Sai reduction

Nếu loss dùng mean theo batch thì gradient phải chia B. Nếu loss dùng sum, gradient không chia B. Một bên dùng mean và bên kia dùng sum sẽ làm sai khác theo hệ số batch size.

### 12.4. Sai regularization

Kiểm tra có regularize tất cả W không, có vô tình regularize bias không, hệ số có phải \(\lambda\) hay \(2\lambda\), loss có hệ số \(1/2\) không và numerical/analytic có cùng weight decay không.

Với \(L_{\mathrm{reg}}=\lambda\|W\|^2/2\), đạo hàm là \(\lambda W\). Nếu bỏ \(1/2\), đạo hàm thành \(2\lambda W\).

### 12.5. Sai do trạng thái ngẫu nhiên

Dropout, random augmentation hoặc noise injection có thể làm hai lần tính loss khác nhau. Khi gradient checking, tắt stochastic layers, cố định random state nếu cần, dùng cùng batch, không cập nhật optimizer và không thay đổi batch normalization state.

### 12.6. Sai do dtype hoặc epsilon

Float32 thường có sai số làm tròn lớn hơn float64. Nếu epsilon quá nhỏ, hai loss gần nhau có thể bị lượng tử hóa về cùng giá trị. Thử epsilon theo thang lân cận và kiểm tra xem sai số giảm rồi tăng hay không.

## 13. Bài kiểm tra bổ sung cho implementation

### 13.1. Shape checks

Trước training, xác minh logits và probabilities có shape [B,2], tổng mỗi hàng probabilities gần 1, mỗi gradient có shape bằng parameter tương ứng và mọi loss/gradient đều finite.

### 13.2. Finite-value checks

Nếu loss hoặc gradient có NaN/Inf, kiểm tra softmax stabilization, input scale, learning rate, dữ liệu NaN/Inf, activation saturation và gradient explosion.

### 13.3. Loss consistency check

Với cùng X, y và params:

\[
L_{\mathrm{loss\_value}}
\approx
L_{\mathrm{loss\_and\_grads}}.
\]

Hai hàm phải dùng cùng log-softmax, regularization, batch mean và label indexing. Có thể thêm assertion trong development để phát hiện divergence khi refactor.

### 13.4. Gradient shape check

Với mọi key:

\[
shape(\nabla_\theta L)=shape(\theta).
\]

Không để optimizer âm thầm broadcast gradient có shape sai.

### 13.5. Gradient check không chứng minh mọi thứ đúng

Gradient checker xác minh đạo hàm của objective đã cài đặt tại các điểm đã kiểm tra. Nó không xác minh objective có đúng mục tiêu bài toán, labels có đúng, split có leakage, mô hình có đủ capacity, optimizer có đúng hoặc model có tổng quát hóa tốt hay không. Cần kết hợp unit checks, dữ liệu kiểm thử, convergence và evaluation.

## 14. Thí nghiệm có kiểm soát

### 14.1. Hidden dimensions

Giữ seed, data, optimizer và training budget cố định; thử 4→4, 8→8, 16→16 và 32→32. Quan sát train/validation loss, accuracy, số tham số và thời gian. Mạng lớn hơn có thể học dễ hơn nhưng cũng tăng capacity và nguy cơ overfit.

### 14.2. Learning rate

Thử 0.001, 0.003, 0.01 và 0.03. Giữ các yếu tố khác cố định. Learning rate quá nhỏ hội tụ chậm; quá lớn có thể dao động hoặc diverge.

### 14.3. Weight decay

Thử 0, \(10^{-5}\), \(10^{-4}\) và \(10^{-3}\). Weight decay làm thay đổi objective nên phải được bật giống nhau trong loss và gradient checker.

### 14.4. Noise của dữ liệu

Thử noise 0.2, 0.35 và 0.5. Khi noise tăng, hai lớp chồng lấn nhiều hơn. Accuracy test có thể giảm vì bài toán khó hơn, không nhất thiết do code sai.

### 14.5. Gradient checker epsilon

Thử \(10^{-4},10^{-5},10^{-6}\). Ghi max absolute và relative errors. Không chọn epsilon chỉ vì một lần chạy cho sai số thấp nhất; kiểm tra xu hướng và độ ổn định.

### 14.6. Bảng thí nghiệm

| Experiment | Tham số thay đổi | Cố định | Metric |
| --- | --- | --- | --- |
| A | Hidden dimensions | Data, seed, optimizer | Val loss/accuracy, params |
| B | Learning rate | Architecture, data | Convergence, val loss |
| C | Weight decay | Architecture, data | Train/val gap |
| D | Data noise | Training protocol | Test accuracy |
| E | Finite-difference epsilon | Params, batch, objective | Max abs/relative error |

Chỉ thay một nhóm yếu tố trong mỗi thí nghiệm để dễ quy kết nguyên nhân.

## 15. Trực quan hóa ranh giới quyết định

Với dữ liệu 2D, tạo lưới điểm trên mặt phẳng:
1. xác định min/max của hai feature;
2. tạo meshgrid;
3. chuẩn hóa bằng mean/scale của train;
4. chạy predict_proba trên từng điểm;
5. vẽ vùng argmax và scatter train/test.

Biểu đồ giúp quan sát ranh giới phi tuyến, vùng không chắc chắn, cụm bị phân loại sai và ảnh hưởng của noise/hidden dimensions.

Không dùng test để điều chỉnh model sau khi xem hình. Nếu hình test được dùng để chọn cấu hình, cần giữ một test set cuối khác hoặc ghi rõ test đã trở thành validation.

## 16. Reproducibility và ghi nhận thí nghiệm

### 16.1. Seed

Ghi riêng seed cho dataset generation, train/validation/test split, parameter initialization và mini-batch shuffle. Tách seed giúp thay đổi một thành phần mà không làm thay đổi các thành phần khác.

### 16.2. Cấu hình

Lưu số mẫu mỗi cụm, noise, split ratios, hidden dimensions, activation, loss, weight decay, optimizer, learning rate, batch size, epochs, dtype và gradient check epsilon/tolerance.

### 16.3. Nhiều seed

Một lần chạy cho thấy một realization. Với kết luận so sánh, chạy nhiều seeds và báo mean, standard deviation, min/max hoặc interval, số lần chạy và protocol split. Không chọn seed tốt nhất rồi báo như kết quả đại diện.

### 16.4. Artifact

Gói bàn giao dự án có thể gồm:
- **mlp_numpy.py**;
- **experiment_config.json**;
- **gradient_check_report.json**;
- **training_history.csv**;
- **decision_boundary.png**;
- **report.md**.

Đây là deliverables gợi ý; bài học hiện tại mô tả cấu trúc và cách tạo chúng.

## 17. Các câu hỏi chẩn đoán

### 17.1. Gradient check fail ở tất cả weights và biases

Kiểm tra objective và gradient có cùng batch reduction, loss có cùng regularization, label indexing, numerical loss có thực sự perturb parameter và tham số có được khôi phục sau perturbation không.

### 17.2. Chỉ một layer fail

Kiểm tra transpose, activation derivative, cache activation, gradient truyền về từ layer kế tiếp và shape của weight/bias.

### 17.3. Weight gradients pass nhưng bias gradients fail

Kiểm tra phép sum theo batch axis và bias broadcasting trong forward.

### 17.4. Sai số relative lớn nhưng absolute nhỏ

Xem các phần tử gradient gần zero. Dùng denominator ổn định, báo cả hai loại error và không để một phần tử gần zero chi phối kết luận.

### 17.5. Gradient check pass nhưng training không hội tụ

Kiểm tra learning rate, labels, feature scaling, initialization, optimizer update sign, loss/metric, model capacity, batch shuffle và training loop. Gradient check pass chỉ nói đạo hàm khớp với objective đã code.

## 18. Mở rộng dự án

1. Thay tanh bằng ReLU và thêm kiểm tra tránh điểm gãy.
2. Thêm hidden layer và tổng quát hóa forward/backward theo danh sách layers.
3. Thay Adam bằng SGD và momentum.
4. Thêm mini-batch gradient accumulation.
5. Thêm early stopping dựa trên validation loss.
6. Thêm confusion matrix và per-class precision/recall.
7. Thử multiclass spiral dataset.
8. Thử regression với MSE.
9. Thêm finite-difference checker theo random subset tham số cho mạng lớn.
10. So sánh float32 với float64 trong gradient checking.
11. Thêm dropout nhưng tắt dropout khi kiểm tra gradient hoặc cố định mask.
12. Thêm gradient clipping và kiểm tra norm trước/sau clipping.

Mỗi mở rộng phải có test riêng. Không đưa thêm kỹ thuật trước khi baseline nhỏ đã hoạt động và gradient check pass.

## 19. Các lỗi thường gặp

| Lỗi | Triệu chứng | Cách khắc phục |
| --- | --- | --- |
| Quên chia gradient cho batch size | Gradient lớn hơn numerical theo hệ số B | Đồng bộ mean/sum reduction |
| Dùng \(1-Z^2\) cho tanh | Gradient hidden layer sai | Dùng \(1-A^2\) |
| Sai transpose | Một hoặc nhiều layer fail | Suy ra shape từ phép nhân |
| Không khôi phục tham số sau perturbation | Gradient số phụ thuộc thứ tự | Lưu và restore trong finally |
| Epsilon quá nhỏ | Sai số số học lớn | Thử epsilon lớn hơn và float64 |
| Epsilon quá lớn | Sai số xấp xỉ tăng | Thử epsilon nhỏ hơn |
| Softmax không ổn định | Overflow/NaN | Trừ max logits |
| Regularization chỉ có ở một phía | W gradients fail có hệ thống | Đồng bộ loss và gradient |
| Regularize bias ngoài ý muốn | db không khớp | Giữ objective chỉ phạt W |
| Dùng dropout khi gradient check | Kết quả thay đổi ngẫu nhiên | Tắt stochastic layers |
| Fit scaler trên toàn bộ dữ liệu | Validation/test leakage | Fit train-only |
| Test được dùng để tune | Kết quả cuối lạc quan | Chỉ dùng validation để chọn |
| Learning rate quá cao | Loss dao động hoặc NaN | Giảm learning rate |
| Chỉ kiểm tra một tensor | Lỗi layer khác không bị phát hiện | Kiểm tra tất cả W và b |
| Chỉ nhìn relative error | Gradient gần zero gây báo động giả | Báo absolute và relative |
| Nhầm gradient với update | Parameters tăng theo hướng loss tăng | Optimizer phải trừ learning-rate × gradient |
| Chỉ báo accuracy | Bỏ qua loss/confidence | Báo loss và accuracy cùng nhau |
| Một seed duy nhất | Kết luận thiếu ổn định | Lặp nhiều seeds khi so sánh |

## 20. Quy trình hoàn thành dự án

1. **Tạo dữ liệu:** sinh noisy XOR với seed cố định.
2. **Tách dữ liệu:** stratified train/validation/test.
3. **Chuẩn hóa:** fit mean/std trên train, áp dụng cho các split còn lại.
4. **Khởi tạo mạng nhỏ:** dùng float64 và Xavier initialization.
5. **Kiểm tra forward:** shape, finite values và softmax row sums.
6. **Kiểm tra loss:** so sánh loss_value và loss trả về từ loss_and_grads.
7. **Kiểm tra backprop:** xác minh shape tất cả gradients.
8. **Gradient check:** central difference cho mọi W và b trên batch nhỏ.
9. **Sửa lỗi:** không bắt đầu training nếu gradient check fail.
10. **Huấn luyện:** mini-batch Adam trên train set.
11. **Theo dõi:** lưu train/validation loss và accuracy.
12. **Chọn cấu hình:** dùng validation, không dùng test.
13. **Đánh giá cuối:** chạy test với cấu hình đã khóa.
14. **Phân tích:** xem lỗi, decision boundary và ảnh hưởng noise.
15. **Báo cáo:** lưu seed, config, gradient errors, metrics và limitations.

### 20.1. Mẫu báo cáo kết quả

| Hạng mục | Giá trị |
| --- | --- |
| Dataset | Noisy XOR |
| Dataset seed | ... |
| Split seed | ... |
| Samples train/validation/test | ... |
| Standardization | Train-only |
| Architecture | 2-16-16-2 |
| Activation | tanh |
| Output/loss | Softmax / cross-entropy |
| Optimizer | Adam |
| Learning rate | ... |
| Batch size | ... |
| Epochs | ... |
| Weight decay | ... |
| Gradient-check epsilon | ... |
| Max absolute gradient error | ... |
| Max relative gradient error | ... |
| Gradient check | PASS/FAIL |
| Best validation loss | ... |
| Final test loss | ... |
| Final test accuracy | ... |
| Seeds/repetitions | ... |
| Limitations | ... |

## 21. Bài tập và tự đối chiếu

### 21.1. Đề bài

1. Vì sao XOR không thể được phân loại hoàn hảo bằng một đường thẳng?
2. Với input dimension 2, hidden layers 16 và 16, output 2, shape của W1, W2, W3 là gì?
3. Vì sao tanh phù hợp cho gradient checking hơn ReLU trong dự án cơ bản?
4. Viết công thức đạo hàm của tanh theo activation A.
5. Với batch size B, vì sao \(dZ_3=(P-Y)/B\)?
6. Nếu loss dùng mean nhưng gradient không chia B, điều gì xảy ra?
7. Với \(L_{\mathrm{reg}}=\lambda\|W\|^2/2\), gradient theo W là gì?
8. Bias có được regularize trong objective hiện tại không?
9. Viết công thức central finite difference.
10. Central difference có bậc sai số cắt cụt nào?
11. Vì sao epsilon quá nhỏ có thể làm gradient check tệ hơn?
12. Vì sao cần float64 cho gradient checking?
13. Nếu chỉ dW3 fail, nên kiểm tra phần nào trước?
14. Vì sao phải kiểm tra db1, db2 và db3?
15. Vì sao numerical gradient phải dùng đúng regularization như analytic gradient?
16. Gradient check pass có chứng minh model tổng quát hóa tốt không?
17. Vì sao scaler chỉ được fit trên train set?
18. Phân biệt validation set và test set trong dự án.
19. Nếu train loss giảm nhưng validation loss tăng, có thể là hiện tượng gì?
20. Nêu ba cách kiểm tra implementation ngoài gradient check.

### 21.2. Tự đối chiếu

1. XOR có hai lớp nằm ở hai cặp góc đối diện; không tồn tại một hyperplane duy nhất tách chúng.
2. W1 [2,16], W2 [16,16], W3 [16,2].
3. Tanh trơn và khả vi mọi nơi; ReLU không khả vi tại zero và perturbation có thể đi qua điểm gãy.
4. \(dA/dZ=1-A^2\).
5. Cross-entropy được lấy trung bình trên B samples, nên gradient mỗi sample được scale \(1/B\).
6. Gradient có độ lớn lớn hơn B lần so với gradient của mean objective, làm update sai scale.
7. \(\partial L_{\mathrm{reg}}/\partial W=\lambda W\).
8. Không. Objective chỉ regularize W1, W2, W3.
9. \([L(\theta+\epsilon)-L(\theta-\epsilon)]/(2\epsilon)\).
10. Sai số cắt cụt bậc \(O(\epsilon^2)\) với hàm đủ trơn.
11. Subtraction cancellation và floating-point rounding có thể chi phối chênh lệch loss.
12. Float64 giảm rounding error, giúp phát hiện sai lệch gradient nhỏ hơn.
13. Output logits, softmax-cross-entropy derivative, cache A2 và phép nhân \(A_2^T dZ_3\).
14. Bias được broadcast trong forward; gradient phải sum đúng theo batch. Sai axis có thể không làm dW fail.
15. Gradient giải tích là đạo hàm của đúng objective; nếu objective số khác regularization, chúng đang kiểm tra hai hàm khác nhau.
16. Không. Nó chỉ kiểm tra đạo hàm của implementation tại các điểm/batch đã chọn.
17. Để validation/test không tham gia ước lượng preprocessing statistics, tránh leakage.
18. Validation dùng chọn cấu hình; test dùng đánh giá cuối sau khi khóa model/config.
19. Có thể là overfitting hoặc validation distribution khác; cần xem thêm split, noise và metric.
20. Shape/finite checks, softmax row-sum checks, loss consistency, unit tests cho optimizer hoặc kiểm tra loss decrease trên bài nhỏ.

## 22. Checklist nghiệm thu

- [ ] Dữ liệu XOR được sinh bằng seed cố định.
- [ ] Train/validation/test được tách riêng và có phân bố lớp phù hợp.
- [ ] Mean/std chỉ được fit trên train set.
- [ ] Input, weights, biases và logits có shape đúng.
- [ ] Xavier initialization và tanh được cài đặt nhất quán.
- [ ] Softmax trừ max logits để ổn định số.
- [ ] Cross-entropy dùng log-softmax.
- [ ] L2 penalty chỉ áp dụng lên weights theo đúng hệ số.
- [ ] Backprop tính đúng dW và db ở mọi layer.
- [ ] Gradient checker dùng central finite differences.
- [ ] Numerical loss và analytic gradients dùng cùng objective.
- [ ] Mọi parameter được khôi phục sau perturbation.
- [ ] Gradient check chạy trên batch nhỏ và dtype float64.
- [ ] Báo cả maximum absolute và relative errors.
- [ ] Tolerance và epsilon được ghi trong báo cáo.
- [ ] Không dùng dropout hoặc randomness trong gradient check.
- [ ] Chỉ bắt đầu training khi gradient check pass.
- [ ] Adam update dùng dấu trừ gradient.
- [ ] Train/validation loss và accuracy được lưu.
- [ ] Validation được dùng để chọn cấu hình.
- [ ] Test chỉ được dùng sau khi model/config đã khóa.
- [ ] Seed, architecture, optimizer và hyperparameters được lưu.
- [ ] Các hạn chế của gradient checking và kết quả được nêu rõ.

**Kết luận:** Dự án hoàn thành khi MLP tự cài đặt có forward pass và loss ổn định, backpropagation cho mọi weights/biases khớp với central finite differences trong tolerance đã công bố, và vòng huấn luyện được đánh giá trên validation/test tách biệt. Gradient checking là công cụ xác minh phép đạo hàm của code; nó không thay thế kiểm thử dữ liệu, optimizer, khả năng tổng quát hóa hoặc thiết kế thí nghiệm. Khi gradient check thất bại, cần xác định tensor và phép tính gây sai lệch trước khi huấn luyện, thay vì dùng optimizer để che lỗi implementation.
