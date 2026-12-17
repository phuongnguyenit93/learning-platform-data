# Perceptron, logistic regression và liên hệ với mạng nơ-ron

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Mạng truyền thẳng  
> **Bối cảnh:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm.

Trước khi huấn luyện một mạng nơ-ron nhiều tầng, cần hiểu cách **một nơ-ron** đưa ra dự đoán. Perceptron và logistic regression đều bắt đầu từ tổng có trọng số của các đặc trưng đầu vào, nhưng khác nhau ở hàm ra, cách học và cách diễn giải kết quả. Từ logistic regression, việc thêm tầng ẩn và hàm kích hoạt phi tuyến dẫn đến **mạng truyền thẳng nhiều tầng (multilayer perceptron, MLP)**.

Bài học dùng bài toán phân loại nhị phân xuyên suốt: dự đoán một sản phẩm **đạt** (nhãn 0) hay **lỗi** (nhãn 1) từ hai đặc trưng đã trích xuất, chẳng hạn độ lệch màu và mức bất thường bề mặt. Các số và ngưỡng chỉ nhằm minh họa phương pháp, không phải kết quả đo của một dây chuyền thực.

Sau bài này, bạn có thể:

1. Viết công thức dự đoán và cập nhật trọng số của **perceptron cổ điển**.
2. Giải thích đầu ra sigmoid, binary cross-entropy và gradient của **logistic regression**.
3. Chứng minh vì sao bộ phân loại tuyến tính không giải được XOR và vì sao **tầng ẩn phi tuyến** mở rộng khả năng biểu diễn.
4. Xây mô hình logistic regression và một MLP nhỏ bằng PyTorch, theo dõi shape và dùng autograd.
5. Đánh giá mô hình theo dữ liệu, chỉ số nghiệp vụ, khả năng tổng quát hóa và chi phí tính toán thay vì chỉ nhìn accuracy.

## 1. Biểu diễn chung: tổng có trọng số và ngưỡng quyết định

Giả sử mỗi sản phẩm được mô tả bằng vector đặc trưng:

\[
\mathbf{x}=[x_1,x_2,\ldots,x_d]^\top\in\mathbb{R}^{d}.
\]

Một bộ phân loại tuyến tính tính **điểm số chưa chuẩn hóa** (score hay logit):

\[
z=\mathbf{w}^{\top}\mathbf{x}+b
=\sum_{j=1}^{d}w_jx_j+b,
\]

trong đó:

- \(\mathbf{w}\in\mathbb{R}^{d}\) là trọng số, quyết định tác động của từng đặc trưng;
- \(b\in\mathbb{R}\) là **bias**, cho phép dời ranh giới quyết định khỏi gốc tọa độ;
- \(z\in\mathbb{R}\) là một giá trị thực, chưa phải xác suất.

Với batch gồm \(B\) mẫu, đặt \(X\in\mathbb{R}^{B\times d}\). Khi đó:

\[
\mathbf{z}=X\mathbf{w}+b\mathbf{1},\qquad
\mathbf{z}\in\mathbb{R}^{B}.
\]

Trong thực hành, thư viện thường biểu diễn đầu ra nhị phân dưới shape `[B,1]`. Nếu cùng dữ liệu được dùng trong mạng sâu, \(\mathbf{x}\) có thể là đặc trưng học được từ một mạng xử lý ảnh, văn bản, âm thanh, chuỗi thời gian hoặc đồ thị, thay vì đặc trưng được thiết kế thủ công.

Ví dụ với \(\mathbf{x}=(2,1)\), \(\mathbf{w}=(1,-0{,}5)\), \(b=-0{,}2\):

\[
z = 1\cdot2+(-0{,}5)\cdot1-0{,}2=1{,}3.
\]

Perceptron và logistic regression có thể sử dụng **cùng điểm số \(z\)**; điều khác biệt nằm ở cách chuyển \(z\) thành dự đoán và cách học tham số.

## 2. Perceptron cổ điển

### 2.1. Quy tắc dự đoán với hàm bước

Perceptron cổ điển thường dùng nhãn \(y\in\{-1,+1\}\). Với \(z=\mathbf{w}^{\top}\mathbf{x}+b\), quy tắc đơn giản là:

\[
\hat y=
\begin{cases}
+1 & \text{khi }z>0,\\
-1 & \text{khi }z\leq0.
\end{cases}
\]

Ranh giới giữa hai lớp là siêu phẳng \(\mathbf{w}^{\top}\mathbf{x}+b=0\). Trong không gian hai đặc trưng, siêu phẳng này là **đường thẳng**; trong ba đặc trưng, đó là mặt phẳng. Vì vậy, một perceptron đơn lẻ là **bộ phân loại tuyến tính**.

~~~mermaid
flowchart LR
    A["Đặc trưng x1, ..., xd"] --> S["Tổng có trọng số<br/>z = w·x + b"]
    S --> H["Hàm bước<br/>z > 0 ? +1 : -1"]
    H --> Y["Nhãn dự đoán"]
~~~

Hàm bước trả về nhãn rời rạc, **không trả về xác suất**. Khoảng cách từ điểm dữ liệu tới ranh giới (nếu được chuẩn hóa phù hợp) có thể hỗ trợ diễn giải độ tin cậy của quyết định, nhưng perceptron chuẩn không cung cấp mô hình xác suất được hiệu chuẩn.

### 2.2. Quy tắc học perceptron

Với tốc độ học \(\eta>0\), xét lần lượt từng cặp \((\mathbf{x}_i,y_i)\). Nếu mẫu bị phân loại sai hoặc nằm đúng trên ranh giới, tức:

\[
y_i(\mathbf{w}^{\top}\mathbf{x}_i+b)\leq0,
\]

cập nhật:

\[
\boxed{\mathbf{w}\leftarrow\mathbf{w}+\eta y_i\mathbf{x}_i},
\qquad
\boxed{b\leftarrow b+\eta y_i}.
\]

Nếu \(y_i z_i>0\), không cập nhật. Quy tắc trên có thể xem như một dạng tối ưu theo mẫu đối với **perceptron criterion**:

\[
\mathcal{L}_{\mathrm{perc}}(\mathbf{w},b)
=\sum_{i=1}^{N}\max(0,-y_i z_i).
\]

Phần tử có \(y_i z_i<0\) đóng góp gradient \(-y_i\mathbf{x}_i\) theo \(\mathbf{w}\); bước giảm loss dẫn đến cập nhật trên. Tại \(y_i z_i=0\), có thể chọn một dưới gradient thích hợp; quy tắc perceptron cổ điển thường cập nhật cả mẫu trên ranh giới.

**Ví dụ tính tay.** Ban đầu \(\mathbf{w}=(0,0)\), \(b=0\), \(\eta=0{,}1\); có mẫu \(\mathbf{x}=(2,1)\), \(y=+1\):

\[
z=0 \Rightarrow
\mathbf{w}_{\mathrm{mới}}=(0,0)+0{,}1(2,1)=(0{,}2,0{,}1),
\quad b_{\mathrm{mới}}=0{,}1.
\]

Sau cập nhật, score của mẫu này thành:

\[
z_{\mathrm{mới}}=0{,}2\cdot2+0{,}1\cdot1+0{,}1=0{,}6>0,
\]

nên perceptron dự đoán \(+1\).

### 2.3. Ví dụ mã tự cài đặt perceptron

~~~python
import numpy as np

# Bốn mẫu với nhãn AND, mã hóa thành -1 và +1.
X = np.array([
    [0.0, 0.0],
    [0.0, 1.0],
    [1.0, 0.0],
    [1.0, 1.0],
])
y = np.array([-1.0, -1.0, -1.0, 1.0])

w = np.zeros(X.shape[1], dtype=float)
b = 0.0
lr = 0.2

for epoch in range(30):
    mistakes = 0
    for xi, yi in zip(X, y):
        score = np.dot(w, xi) + b
        if yi * score <= 0:
            w += lr * yi * xi
            b += lr * yi
            mistakes += 1
    if mistakes == 0:
        break

scores = X @ w + b
pred = np.where(scores > 0, 1.0, -1.0)
print("w, b:", w, b)
print("prediction:", pred.astype(int).tolist())
print("labels:", y.astype(int).tolist())
~~~

Với bài toán AND, tồn tại đường thẳng tách được lớp \(+1\) khỏi lớp \(-1\). Khi dữ liệu **phân tách tuyến tính** và các giả định của định lý hội tụ perceptron được đáp ứng (bao gồm tập dữ liệu hữu hạn hoặc chuẩn đặc trưng bị chặn và biên phân tách dương), thuật toán có bảo đảm hội tụ sau hữu hạn lần cập nhật. Nếu dữ liệu không phân tách tuyến tính hoặc nhãn nhiễu, bảo đảm này không còn; thuật toán có thể tiếp tục sửa qua lại các mẫu.

Vì hàm bước không có đạo hàm hữu ích gần như mọi nơi cho gradient descent thông thường, perceptron cổ điển sử dụng quy tắc cập nhật dựa trên mẫu phân loại sai. Đây là điểm khác với cách huấn luyện logistic regression và mạng nơ-ron sigmoid bằng một loss khả vi.

## 3. Logistic regression: cùng mô hình tuyến tính, đầu ra xác suất mô hình

### 3.1. Sigmoid biến logit thành số từ 0 đến 1

Logistic regression nhị phân dùng nhãn \(y\in\{0,1\}\), tính logit:

\[
z=\mathbf{w}^{\top}\mathbf{x}+b
\]

và đưa qua hàm sigmoid:

\[
\boxed{p=\sigma(z)=\frac{1}{1+e^{-z}}}.
\]

Mô hình đặt \(p=P_{\theta}(y=1\mid\mathbf{x})\) dưới giả định xác suất Bernoulli. Giá trị \(p\) có thể được diễn giải như **xác suất theo mô hình**; điều đó **không bảo đảm xác suất dự đoán đã được hiệu chuẩn** trên dữ liệu thực tế. Cần kiểm tra calibration nếu sản phẩm sử dụng xác suất để quyết định mức rủi ro.

Một số điểm đặc biệt:

| Logit \(z\) | Sigmoid \(\sigma(z)\), gần đúng | Nếu ngưỡng \(t=0{,}5\) |
|---:|---:|---|
| \(-2\) | \(0{,}119\) | Dự đoán 0 |
| \(-1\) | \(0{,}269\) | Dự đoán 0 |
| \(0\) | \(0{,}500\) | Ở ranh giới |
| \(1\) | \(0{,}731\) | Dự đoán 1 |
| \(2\) | \(0{,}881\) | Dự đoán 1 |

Sigmoid tăng đơn điệu nên với \(t=0{,}5\), ranh giới dự đoán dương là \(z\geq0\). Khi chọn ngưỡng khác \(0<t<1\), điều kiện trở thành:

\[
\sigma(z)\geq t
\iff z\geq\log\frac{t}{1-t}.
\]

Vì thế, **thay ngưỡng** làm đổi quyết định phân loại nhưng **không làm thay đổi biểu diễn tuyến tính đã học**.

### 3.2. Vì sao dùng binary cross-entropy?

Với nhãn \(y_i\in\{0,1\}\), likelihood của một quan sát Bernoulli là:

\[
P(y_i\mid\mathbf{x}_i;\theta)
=p_i^{y_i}(1-p_i)^{1-y_i}.
\]

Lấy âm log likelihood trung bình trên \(N\) mẫu được **binary cross-entropy (BCE)**:

\[
\boxed{
\mathcal{L}(\mathbf{w},b)=
-\frac{1}{N}\sum_{i=1}^{N}
\Big[y_i\log p_i+(1-y_i)\log(1-p_i)\Big].
}
\]

Nếu nhãn thực là 1 nhưng mô hình trả \(p\) gần 0, loss rất lớn; nếu nhãn là 0 nhưng mô hình trả \(p\) gần 1, loss cũng rất lớn. Khi dự đoán phù hợp với nhãn, loss nhỏ.

Tính trực tiếp `sigmoid(z)` rồi `log` có thể gặp mất ổn định số học ở logit lớn về trị tuyệt đối. Trong PyTorch, **`torch.nn.BCEWithLogitsLoss` nhận logits và tính kết hợp sigmoid + BCE bằng công thức ổn định hơn**. Không đưa đầu ra đã sigmoid vào `BCEWithLogitsLoss`.

Với một mẫu, dạng tương đương thuận tiện là:

\[
\ell(z,y)=\operatorname{softplus}(z)-yz,
\qquad
\operatorname{softplus}(z)=\log(1+e^z).
\]

Ở đây nên dùng cách hiện thực ổn định số học của framework thay vì tự cài biểu thức \(\log(1+e^z)\) một cách ngây thơ.

### 3.3. Gradient đơn giản nhưng rất quan trọng

Với \(\ell(z,y)\) và \(z=\mathbf{w}^{\top}\mathbf{x}+b\), dùng quy tắc dây chuyền:

\[
\frac{\partial\ell}{\partial z}=\sigma(z)-y=p-y,
\]

\[
\boxed{
\nabla_{\mathbf{w}}\ell=(p-y)\mathbf{x},
\qquad
\frac{\partial\ell}{\partial b}=p-y.
}
\]

Với batch \(N\) mẫu và loss trung bình:

\[
\nabla_{\mathbf{w}}\mathcal{L}
=\frac{1}{N}X^{\top}(\mathbf{p}-\mathbf{y}),
\quad
\frac{\partial\mathcal{L}}{\partial b}
=\frac{1}{N}\sum_{i=1}^{N}(p_i-y_i).
\]

Công thức nói lên trực giác học: nếu nhãn là 1 mà \(p<1\), ta có \(p-y<0\); gradient descent sẽ điều chỉnh các tham số nhằm tăng logit trên hướng của mẫu đó. Nếu nhãn là 0 mà \(p>0\), gradient descent có xu hướng giảm logit.

**Ví dụ tiếp từ mục 1:** \(\mathbf{x}=(2,1)\), \(\mathbf{w}=(1,-0{,}5)\), \(b=-0{,}2\), nhãn \(y=1\):

\[
\begin{aligned}
z &=1{,}3,\\
p &=\sigma(1{,}3)\approx0{,}7858,\\
\ell &=-\log p\approx0{,}2410,\\
p-y &\approx-0{,}2142,\\
\nabla_{\mathbf{w}}\ell &\approx(-0{,}4283,-0{,}2142),\\
\frac{\partial\ell}{\partial b}&\approx-0{,}2142.
\end{aligned}
\]

Một bước gradient descent với \(\eta=0{,}1\) cho:

\[
\mathbf{w}_{\mathrm{mới}}\approx(1{,}0428,-0{,}4786),
\qquad b_{\mathrm{mới}}\approx-0{,}1786.
\]

Không giống perceptron chỉ cập nhật ở mẫu bị phân loại sai hoặc nằm trên ranh giới, logistic regression vẫn có thể nhận gradient từ **mọi mẫu**; đóng góp lớn nhỏ theo sai khác \(p-y\).

### 3.4. Kiểm chứng gradient bằng autograd

~~~python
import torch
from torch import nn

features = torch.tensor([[2.0, 1.0]])  # [B=1, d=2]
target = torch.tensor([[1.0]])         # [B=1, 1]
model = nn.Linear(2, 1)

with torch.no_grad():
    model.weight.copy_(torch.tensor([[1.0, -0.5]]))
    model.bias.fill_(-0.2)

logits = model(features)                # [1, 1]
loss = nn.BCEWithLogitsLoss()(logits, target)
loss.backward()

probability = logits.detach().sigmoid()
print("logit:", logits.item())           # Gần 1.3
print("probability:", probability.item())# Gần 0.7858
print("loss:", loss.item())              # Gần 0.2410
print("weight gradient:", model.weight.grad)  # [[-0.4283, -0.2142]]
print("bias gradient:", model.bias.grad)      # [-0.2142]
~~~

Đoạn code không cần tự lập trình đạo hàm của sigmoid; autograd tạo gradient qua `nn.Linear` và loss. Dùng `.detach()` để quan sát xác suất trong ví dụ; **không detach logits trước khi tính loss để huấn luyện** vì như vậy gradient bị cắt khỏi mô hình.

## 4. Perceptron và logistic regression giống, khác nhau thế nào?

| Thuộc tính | Perceptron cổ điển | Logistic regression |
|---|---|---|
| Score cơ bản | \(z=\mathbf{w}^{\top}\mathbf{x}+b\) | \(z=\mathbf{w}^{\top}\mathbf{x}+b\) |
| Nhãn trong công thức thông dụng | \(-1,+1\) | \(0,1\) |
| Đầu ra | Dấu/hàm bước của \(z\) | Sigmoid của \(z\), có thể đổi thành nhãn theo ngưỡng |
| Đường phân chia | Tuyến tính | Tuyến tính khi ngưỡng cố định |
| Cách huấn luyện cơ bản | Cập nhật với mẫu vi phạm điều kiện dấu | Tối thiểu hóa BCE bằng gradient-based optimization |
| Diễn giải xác suất | Không trực tiếp có xác suất | Có xác suất theo mô hình, cần kiểm tra calibration |
| Mẫu phân loại đúng | Thường không cập nhật | Vẫn có đóng góp gradient, thường nhỏ nếu tự tin đúng |
| Tính chất tối ưu | Có định lý hội tụ nếu dữ liệu phân tách tuyến tính theo giả định | BCE là bài toán lồi theo \(\mathbf{w},b\) khi đặc trưng cố định; nghiệm hữu hạn còn tùy điều kiện |
| Giới hạn biểu diễn | Không mô tả được ranh giới phi tuyến bằng một đơn vị | Tương tự nếu chỉ sử dụng các đặc trưng gốc và một tầng tuyến tính |

Một điểm toán học đáng chú ý: logistic regression **không tự động có nghiệm tối ưu hữu hạn** khi dữ liệu phân tách tuyến tính hoàn toàn và ta không điều chuẩn. Loss có thể tiếp tục giảm khi độ lớn tham số tăng. Điều chuẩn (ví dụ L2), dừng sớm và việc chọn bộ tối ưu giúp kiểm soát nghiệm trong thực hành.

**Điểm chung quan trọng nhất:** cả hai là mô hình tuyến tính đối với **đặc trưng đầu vào đã cung cấp**. Một logistic regression trên đặc trưng do CNN hoặc Transformer học được vẫn là tầng cuối tuyến tính, nhưng toàn bộ hệ thống từ dữ liệu thô đến dự đoán có thể **phi tuyến** vì các tầng trước đó.

## 5. Một nơ-ron sigmoid chính là logistic regression nhị phân

Một nơ-ron nhân từng đầu vào với trọng số, cộng bias rồi dùng sigmoid:

\[
\hat p=\sigma\Big(\sum_{j=1}^{d}w_j x_j+b\Big).
\]

Đây chính là công thức logistic regression nhị phân. Trong một mạng truyền thẳng, tầng `nn.Linear(d, 1)` tạo logit, còn sigmoid có thể chỉ được dùng ở **bước diễn giải xác suất**. Khi học, dùng logits trực tiếp với `BCEWithLogitsLoss`.

~~~mermaid
flowchart LR
    X["Đầu vào x1, x2, ..., xd"] --> L["Tầng tuyến tính<br/>z = w·x + b"]
    L --> S["Sigmoid<br/>p = σ(z)"]
    S --> P["Xác suất mô hình<br/>của lớp 1"]
    P --> T["Ngưỡng t"]
    T --> Y["Nhãn 0 hoặc 1"]
~~~

**Tại sao tên “regression” lại dùng cho phân loại?** Trong logistic regression, biểu thức tuyến tính mô tả **log-odds** (log tỷ số odds) của lớp 1:

\[
\log\frac{p}{1-p}=\mathbf{w}^{\top}\mathbf{x}+b.
\]

Hệ số \(w_j\) là mức thay đổi log-odds dự đoán khi tăng \(x_j\) một đơn vị **và giữ nguyên các đặc trưng khác**. Nếu đặc trưng được chuẩn hóa hoặc biến đổi, ý nghĩa “một đơn vị” cũng thay đổi. Một tương quan dự đoán không đủ để kết luận rằng đặc trưng gây ra nhãn.

## 6. Vì sao cần mạng truyền thẳng nhiều tầng?

### 6.1. Giới hạn ranh giới tuyến tính: bài toán XOR

Xét bốn mẫu có đầu vào nhị phân:

| \(x_1\) | \(x_2\) | Nhãn XOR |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

Hai điểm dương nằm ở hai góc đối diện, hai điểm âm ở hai góc còn lại. **Không tồn tại một đường thẳng tách cả hai điểm dương khỏi cả hai điểm âm**.

Có thể chứng minh bằng bất đẳng thức. Giả sử logistic regression với ngưỡng 0,5 phân loại đúng cả bốn điểm và dùng quy tắc dự đoán 1 khi \(z\geq0\):

\[
\begin{array}{lll}
(0,0)\to0 &: & b<0,\\
(1,1)\to0 &: & w_1+w_2+b<0,\\
(1,0)\to1 &: & w_1+b\geq0,\\
(0,1)\to1 &: & w_2+b\geq0.
\end{array}
\]

Cộng hai bất đẳng thức cho lớp dương:

\[
w_1+w_2+2b\geq0.
\]

Nhưng \(w_1+w_2+b<0\) và \(b<0\) kéo theo \(w_1+w_2+2b<0\), **mâu thuẫn**. Vì thế, một perceptron đơn lẻ hoặc logistic regression trên đúng hai đặc trưng gốc không thể phân loại hoàn hảo XOR bằng một ngưỡng.

Giới hạn này đến từ **biểu diễn tuyến tính**, không phải do chưa thử đủ nhiều learning rate hay epoch. Thêm đặc trưng phi tuyến được thiết kế thủ công có thể giúp mô hình tuyến tính, còn mạng sâu có thể học các biểu diễn phi tuyến từ dữ liệu.

### 6.2. MLP: tầng tuyến tính xen kẽ kích hoạt phi tuyến

Một MLP có một tầng ẩn:

\[
\begin{aligned}
\mathbf{h} &= \phi(W_1\mathbf{x}+\mathbf{b}_1),\\
z &= W_2\mathbf{h}+b_2,\\
p &= \sigma(z),
\end{aligned}
\]

trong đó \(\phi\) có thể là ReLU, tanh hoặc một hàm kích hoạt phi tuyến thích hợp. Với batch:

\[
H=\phi(XW_1+B_1),\quad
Z=HW_2+B_2.
\]

Cho \(X\) shape `[B,d]`, \(W_1\) shape `[d,h]` trong cách viết đại số và \(W_2\) shape `[h,1]`, ta có \(H\) shape `[B,h]` và \(Z\) shape `[B,1]`. **Lưu ý:** trong PyTorch, `nn.Linear(d,h).weight` được lưu theo shape `[h,d]`, tương ứng chuyển vị của ký hiệu \(W_1\) vừa viết.

~~~mermaid
flowchart LR
    X["Đầu vào<br/>d đặc trưng"] --> L1["Linear d → h"]
    L1 --> A1["Kích hoạt phi tuyến<br/>ReLU / tanh"]
    A1 --> L2["Linear h → 1"]
    L2 --> Z["Logit z"]
    Z --> S["Sigmoid khi suy luận<br/>để đọc xác suất"]
~~~

Nếu **bỏ hàm kích hoạt phi tuyến**, hai phép affine liên tiếp rút gọn:

\[
W_2(W_1\mathbf{x}+\mathbf{b}_1)+b_2
=(W_2W_1)\mathbf{x}+(W_2\mathbf{b}_1+b_2),
\]

vẫn là **một phép affine**. Vì vậy, chỉ tăng số tầng tuyến tính mà không có phi tuyến không tạo ranh giới phi tuyến mới.

### 6.3. Xây dựng thủ công mạng ReLU giải được XOR

Với \(x_1,x_2\in\{0,1\}\), đặt \(s=x_1+x_2\), rồi tính:

\[
h_1=\operatorname{ReLU}(s),
\quad
h_2=\operatorname{ReLU}(s-1),
\quad
q=h_1-2h_2.
\]

Kiểm tra ba trường hợp:

| \(s\) | \(h_1\) | \(h_2\) | \(q=h_1-2h_2\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 1 | 1 | 0 | 1 |
| 2 | 2 | 1 | 0 |

Vì vậy \(q\) đúng bằng giá trị XOR trên bốn điểm nhị phân. Chọn logit \(z=8(q-0{,}5)\) sẽ cho:

- \(q=0\): \(z=-4\), \(p=\sigma(-4)\approx0{,}018\);
- \(q=1\): \(z=4\), \(p=\sigma(4)\approx0{,}982\).

Ví dụ mã khởi tạo **trọng số bằng tay**, không dùng quá trình học:

~~~python
import torch
from torch import nn

X = torch.tensor([
    [0., 0.],
    [0., 1.],
    [1., 0.],
    [1., 1.],
])
y = torch.tensor([0, 1, 1, 0])

xor_net = nn.Sequential(
    nn.Linear(2, 2),
    nn.ReLU(),
    nn.Linear(2, 1),
)

with torch.no_grad():
    # h1 = ReLU(x1 + x2)
    # h2 = ReLU(x1 + x2 - 1)
    xor_net[0].weight.copy_(torch.tensor([[1., 1.], [1., 1.]]))
    xor_net[0].bias.copy_(torch.tensor([0., -1.]))
    # z = 8 * (h1 - 2*h2 - 0.5)
    xor_net[2].weight.copy_(torch.tensor([[8., -16.]]))
    xor_net[2].bias.fill_(-4.)

with torch.no_grad():
    logits = xor_net(X).squeeze(1)     # [B=4]
    probabilities = logits.sigmoid()
    predicted = (probabilities >= 0.5).long()

print("logits:", logits.tolist())             # [-4., 4., 4., -4.]
print("probabilities:", probabilities.tolist())
print("predicted:", predicted.tolist())       # [0, 1, 1, 0]
assert torch.equal(predicted, y)
~~~

Ví dụ này chứng minh **năng lực biểu diễn** của một MLP nhỏ: tồn tại bộ trọng số giải được XOR. Nó **không chứng minh** rằng mọi lần khởi tạo hoặc mọi thuật toán huấn luyện đều sẽ học được bộ trọng số như vậy. Muốn kiểm chứng quá trình học, cần huấn luyện và đo trên nhiều seed, theo dõi loss và so sánh với baseline.

## 7. Từ sigmoid đến backpropagation trong MLP

Logistic regression sử dụng \(p-y\) làm gradient theo logit. Với MLP, gradient ở tầng cuối vẫn có cấu trúc tương tự nhưng phải **lan truyền ngược** qua các tầng ẩn theo quy tắc dây chuyền.

Giả sử:

\[
\begin{aligned}
\mathbf{a}_1 &=W_1\mathbf{x}+\mathbf{b}_1,\\
\mathbf{h}&=\phi(\mathbf{a}_1),\\
z&=\mathbf{w}_2^\top\mathbf{h}+b_2,\\
\ell&=\operatorname{BCEWithLogits}(z,y).
\end{aligned}
\]

Đặt \(\delta_2=\sigma(z)-y\). Khi đó:

\[
\begin{aligned}
\nabla_{\mathbf{w}_2}\ell &=\delta_2\mathbf{h},\\
\frac{\partial\ell}{\partial b_2} &=\delta_2,\\
\boldsymbol{\delta}_1 &=
(\delta_2\mathbf{w}_2)\odot\phi'(\mathbf{a}_1),\\
\nabla_{W_1}\ell &=\boldsymbol{\delta}_1\mathbf{x}^{\top},\\
\nabla_{\mathbf{b}_1}\ell &=\boldsymbol{\delta}_1.
\end{aligned}
\]

Ký hiệu \(\odot\) là phép nhân từng phần tử. Với nhiều mẫu và loss trung bình, gradient các mẫu được tổng hợp theo quy tắc reduction. Đối với ReLU, đạo hàm là 1 khi đầu vào dương, 0 khi âm; tại 0 không khả vi theo nghĩa cổ điển và framework sử dụng một giá trị dưới gradient theo quy ước.

Đây là nền tảng của **backpropagation**: mỗi tầng nhận tín hiệu sai khác từ đầu ra, nhân với đạo hàm tại tầng mình và truyền về trước. Autograd thực hiện phép tính này tự động, nhưng hiểu phương trình giúp phát hiện lỗi khi tự xây layer/loss hoặc làm thay đổi đường truyền gradient.

### 7.1. Code PyTorch cho một MLP nhị phân

~~~python
import torch
from torch import nn

class BinaryMLP(nn.Module):
    def __init__(self, input_dim, hidden_dim=16):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1),
        )

    def forward(self, x):
        # Trả về logit, chưa sigmoid.
        return self.layers(x)

model = BinaryMLP(input_dim=2, hidden_dim=16)
batch_x = torch.randn(8, 2)            # [B=8, d=2]
batch_y = torch.randint(0, 2, (8, 1)).float()

criterion = nn.BCEWithLogitsLoss()
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

model.train()
optimizer.zero_grad(set_to_none=True)
logits = model(batch_x)                 # [8, 1]
loss = criterion(logits, batch_y)       # scalar
loss.backward()
optimizer.step()

print("loss:", float(loss.detach()))
print("logits shape:", tuple(logits.shape))

model.eval()
with torch.no_grad():
    probability = torch.sigmoid(model(batch_x))
    prediction = (probability >= 0.5).long()
print("prediction shape:", tuple(prediction.shape))  # (8, 1)
~~~

Ở phần train, tham số của cả hai tầng tuyến tính đều được cập nhật. `model.train()` và `model.eval()` đặc biệt quan trọng nếu mạng có dropout hoặc batch normalization; trong ví dụ này không có hai loại tầng đó nên output không phụ thuộc riêng chế độ train/eval.

## 8. Huấn luyện logistic regression đầy đủ với PyTorch

Để thấy logistic regression như một nơ-ron, ta dùng dữ liệu logic OR nhỏ. Đây là bài tập **kiểm tra đường chạy** và shape, không phải đánh giá khả năng khái quát trên dữ liệu thực.

~~~python
import torch
from torch import nn

torch.manual_seed(42)

# OR: chỉ (0,0) thuộc lớp 0; ba mẫu còn lại thuộc lớp 1.
X = torch.tensor([
    [0., 0.],
    [0., 1.],
    [1., 0.],
    [1., 1.],
])                                             # [B=4, d=2]
y = torch.tensor([[0.], [1.], [1.], [1.]])    # [B=4, 1]

model = nn.Linear(in_features=2, out_features=1)
loss_fn = nn.BCEWithLogitsLoss()
optimizer = torch.optim.Adam(model.parameters(), lr=0.1)

for epoch in range(400):
    model.train()
    optimizer.zero_grad(set_to_none=True)
    logits = model(X)
    loss = loss_fn(logits, y)
    loss.backward()
    optimizer.step()

    if (epoch + 1) % 100 == 0:
        print(f"epoch={epoch + 1}, loss={loss.item():.4f}")

model.eval()
with torch.no_grad():
    logits = model(X)
    probs = torch.sigmoid(logits)
    pred = (probs >= 0.5).int()

print("weights:", model.weight)
print("bias:", model.bias)
print("probs:", probs.squeeze(1).tolist())
print("pred:", pred.squeeze(1).tolist())
print("true:", y.int().squeeze(1).tolist())
~~~

Đặc điểm cần quan sát:

- `nn.Linear(2,1)` là đúng một tầng affine, nên **chưa có tầng ẩn**.
- `logits` và `y` cùng shape `[B,1]`, còn nhãn phải là kiểu số thực khi đưa vào `BCEWithLogitsLoss`.
- `zero_grad()` xóa gradient đã tích lũy trước bước mới; `backward()` tính gradient; `step()` cập nhật tham số.
- Dữ liệu OR phân tách tuyến tính, vì vậy mô hình tuyến tính có thể học ranh giới phù hợp.
- Việc báo cáo metric trên **chính bốn mẫu đã huấn luyện** chỉ chứng minh khả năng khớp dữ liệu minh họa, không phải điểm test độc lập.

### 8.1. Nếu đổi OR thành XOR thì sao?

Với cùng `nn.Linear(2,1)` và dữ liệu XOR ở mục 6, dù tối ưu đúng và chạy đủ lâu, mô hình vẫn không thể dựng một đường thẳng phân loại đúng cả bốn điểm. Có thể thử MLP với ReLU hoặc bổ sung đặc trưng phi tuyến như \(x_1x_2\), rồi so sánh trên cùng dữ liệu và metric.

Tuy nhiên, nếu dùng dữ liệu thực, việc MLP mạnh hơn trên **train** chưa có nghĩa nó mạnh hơn trên **test**: mạng nhiều tham số hơn cũng dễ overfit hơn khi dữ liệu ít hoặc nhiễu.

## 9. Từ hai lớp sang nhiều lớp

Perceptron và logistic regression vừa trình bày chủ yếu xử lý **nhị phân**. Nếu nhiệm vụ cần dự đoán một trong \(K\) lớp loại trừ nhau, mô hình có thể dùng \(K\) logits:

\[
\mathbf{z}=W\mathbf{x}+\mathbf{b},\qquad
z_k\in\mathbb{R},\ k=1,\ldots,K.
\]

Softmax chuyển các logits thành phân phối:

\[
p_k=\frac{e^{z_k}}{\sum_{j=1}^{K}e^{z_j}},
\qquad
\sum_{k=1}^{K}p_k=1.
\]

Mô hình tuyến tính với softmax thường được gọi là **multinomial logistic regression** hoặc **softmax regression**. Nó vẫn có ranh giới giữa các cặp lớp thuộc họ tuyến tính theo đặc trưng đầu vào; thêm tầng ẩn phi tuyến tạo MLP đa lớp.

~~~python
import torch
from torch import nn

features = torch.randn(10, 8)        # [B=10, d=8]
labels = torch.randint(0, 3, (10,)) # [B], index lớp 0,1,2

head = nn.Linear(8, 3)               # [B, K=3]
logits = head(features)
loss = nn.CrossEntropyLoss()(logits, labels)

with torch.no_grad():
    probabilities = logits.softmax(dim=1)
    predicted_classes = probabilities.argmax(dim=1)

assert logits.shape == (10, 3)
assert probabilities.shape == (10, 3)
assert predicted_classes.shape == (10,)
~~~

`nn.CrossEntropyLoss` trong trường hợp nhãn là index lớp nhận **raw logits** và xử lý log-softmax nội bộ. Đừng đưa đầu ra đã softmax vào hàm loss này.

**Phân biệt đa lớp với đa nhãn:** nếu một mẫu có thể mang đồng thời nhiều nhãn (ví dụ ảnh vừa có vết nứt vừa có vết xước), đầu ra có thể dùng \(K\) logits độc lập, sigmoid từng logit và BCE cho từng nhãn. Softmax không phù hợp nếu các nhãn không loại trừ nhau.

## 10. Chọn baseline và đánh giá bằng thí nghiệm

### 10.1. Thiết kế so sánh có thể kết luận

Với dữ liệu đặc trưng \(X\) và nhãn \(y\), một so sánh hữu ích có thể gồm:

| Phương án | Kiến trúc | Mục tiêu so sánh |
|---|---|---|
| **A — Đối chứng đơn giản** | Quy tắc nghiệp vụ hoặc luôn dự đoán lớp phổ biến | Phát hiện metric đánh lừa khi mất cân bằng |
| **B — Perceptron** | Score tuyến tính + hàm bước; quy tắc cập nhật perceptron | Khả năng tách tuyến tính và hành vi học online |
| **C — Logistic regression** | `Linear(d,1)` + BCE với logits | Xác suất theo mô hình, tính ổn định tối ưu và mức tổng quát |
| **D — MLP** | `Linear(d,h) → ReLU → Linear(h,1)` | Giá trị bổ sung của biểu diễn phi tuyến |

Cố gắng giữ nguyên tập dữ liệu và phép chia, cách chuẩn hóa, nhãn, metric và điều kiện phần cứng. Cấu hình optimizer và learning rate cần phù hợp từng mô hình; so sánh **công bằng** không có nghĩa bắt buộc dùng cùng learning rate khi các kiến trúc có tính chất tối ưu khác nhau. Hãy xác định trước ngân sách tuning và báo cáo đầy đủ các thử nghiệm.

Các bước của một thí nghiệm có căn cứ:

1. **Định nghĩa bài toán:** đầu vào, nhãn, thời điểm dự đoán, chi phí nhầm lớp và ngưỡng chất lượng.
2. **Chia dữ liệu:** train để học trọng số; validation để chọn kiến trúc, siêu tham số và ngưỡng; test giữ độc lập để đánh giá cuối.
3. **Tiền xử lý:** tính tham số chuẩn hóa từ train; áp dụng **cùng phép biến đổi** cho validation/test. Chia theo sản phẩm, người dùng, thiết bị hoặc thời gian nếu dữ liệu có nhóm phụ thuộc.
4. **Huấn luyện:** ghi seed, cấu hình, số epoch, loss, gradient bất thường, regularization và thời gian.
5. **Chọn mô hình:** so sánh trên validation; kiểm tra overfitting và độ ổn định theo seed; khóa cấu hình trước khi xem test.
6. **Đánh giá test:** báo confusion matrix, metric phù hợp, sai số theo từng nhóm dữ liệu, thời gian suy luận và giới hạn suy rộng.

**Rò rỉ dữ liệu** xuất hiện khi mô hình hoặc quy trình chọn mô hình được tiếp xúc thông tin không sẵn có tại thời điểm dự đoán. Ví dụ, ảnh cùng một sản phẩm lọt vào train và test, hoặc chuẩn hóa đặc trưng dựa trên toàn bộ dữ liệu trước khi chia; kết quả test khi đó có thể lạc quan giả.

### 10.2. Accuracy không đủ khi dữ liệu mất cân bằng

Giả sử 1.000 sản phẩm có 50 lỗi và 950 đạt. Bộ phân loại “luôn đạt” có:

\[
\mathrm{Accuracy}=950/1000=95\%,
\qquad \mathrm{Recall}_{\mathrm{lỗi}}=0\%.
\]

Đây là baseline **không hữu dụng cho mục tiêu phát hiện lỗi** dù accuracy cao. Một mô hình khác cho confusion matrix:

| Thực tế / dự đoán | Dự đoán lỗi | Dự đoán đạt |
|---|---:|---:|
| **Thực sự lỗi** | TP = 40 | FN = 10 |
| **Thực sự đạt** | FP = 60 | TN = 890 |

Khi đó:

\[
\begin{aligned}
\mathrm{Precision}&=\frac{TP}{TP+FP}
=\frac{40}{100}=40\%,\\
\mathrm{Recall}&=\frac{TP}{TP+FN}
=\frac{40}{50}=80\%,\\
\mathrm{F1}&=\frac{2TP}{2TP+FP+FN}
=\frac{80}{150}\approx53{,}3\%,\\
\mathrm{Accuracy}&=\frac{TP+TN}{1000}
=\frac{930}{1000}=93\%.
\end{aligned}
\]

Mặc dù accuracy **93%** thấp hơn baseline **95%**, mô hình này tìm được 40/50 sản phẩm lỗi. Nó có thể hữu ích hơn cho quy trình kiểm tra, nhưng còn 60 báo động giả; cần cân nhắc năng lực kiểm tra thủ công và chi phí bỏ sót. Chọn ngưỡng trên validation rồi đánh giá độc lập trên test; không thay đổi ngưỡng sau khi nhìn kết quả test để “đạt mục tiêu”.

### 10.3. Tối ưu mô hình và ngưỡng là hai quyết định khác nhau

Thay loss, optimizer hoặc thêm tầng ẩn sẽ thay **hàm điểm số học được**. Thay ngưỡng \(t\) trên cùng mô hình chỉ thay **quyết định từ score**. Giảm ngưỡng thường tăng recall đồng thời có thể làm tăng false positive; tăng ngưỡng thường làm điều ngược lại. Hãy nhìn precision–recall curve, PR-AUC và chi phí nghiệp vụ khi lớp lỗi hiếm.

Các vấn đề cần kiểm soát:

- **Chuẩn hóa đặc trưng:** đặc trưng có thang đo quá khác nhau có thể khiến tối ưu chậm hoặc thiếu ổn định.
- **Regularization:** L2/weight decay và dừng sớm giúp hạn chế tham số quá lớn; với MLP có thể cân nhắc dropout, chọn theo validation.
- **Mất cân bằng lớp:** trọng số lớp, lấy mẫu và chọn ngưỡng cần được đánh giá tổng thể; không kết luận từ accuracy đơn lẻ.
- **Nhãn nhiễu hoặc lệch phân phối:** tăng độ sâu mạng không giải quyết chắc chắn dữ liệu gán nhãn sai hoặc khác bối cảnh triển khai.
- **Hiệu chuẩn xác suất:** so sánh calibration curve, Brier score hoặc log loss khi đầu ra dùng để ước lượng rủi ro.
- **Tính tái lập:** báo cả độ biến thiên qua nhiều seed và thời gian huấn luyện/suy luận, không chỉ điểm tốt nhất.

## 11. Mối liên hệ với mạng học sâu trên nhiều loại dữ liệu

Trong nhiều hệ thống, logistic regression không biến mất khi sử dụng deep learning: nó trở thành **đầu phân loại tuyến tính** đặt sau một mạng học biểu diễn.

| Nhiệm vụ | Bộ mã hóa biểu diễn | Tầng đầu ra thường gặp | Ý nghĩa |
|---|---|---|---|
| Ảnh | CNN hoặc Vision Transformer | `Linear(D,1)` cho lỗi/không lỗi; `Linear(D,K)` cho K lớp | Mạng học đặc trưng cạnh, họa tiết, hình dạng rồi đầu ra quyết định |
| Âm thanh | CNN trên phổ, Conformer hoặc Transformer | Logistic head cho sự kiện âm thanh hoặc softmax cho nhiều lớp | Đầu ra tuyến tính nhưng biểu diễn âm thanh là phi tuyến |
| Văn bản | Transformer encoder hoặc pooling embedding | Linear + sigmoid/softmax | Biểu diễn theo ngữ cảnh hỗ trợ phân loại ý định/chủ đề |
| Chuỗi thời gian | MLP, RNN, TCN hoặc Transformer | Linear head cho cảnh báo nhị phân hay hồi quy | Mạng học quy luật thời gian trước khi ra quyết định |
| Đồ thị | GNN và phép pooling nút/đồ thị | Linear head cho node hoặc graph classification | Tổng hợp cấu trúc và đặc trưng lân cận trước phân loại |

Với đầu vào thô có cấu trúc phong phú, logistic regression trên các đặc trưng thủ công có thể là **baseline rẻ và dễ diễn giải**; MLP trên dữ liệu vector phù hợp khi cần tương tác phi tuyến giữa các đặc trưng. CNN, Transformer, RNN hoặc GNN có thêm kiến trúc chuyên dụng để khai thác không gian, chuỗi và quan hệ đồ thị.

Một baseline mạnh không nhất thiết phải lớn. Nếu logistic regression với đặc trưng tốt đạt yêu cầu về recall, precision, latency và chi phí, việc chuyển sang mạng lớn hơn cần được chứng minh bằng kết quả thực nghiệm trên dữ liệu độc lập.

## 12. Những nhầm lẫn thường gặp

### 12.1. “Perceptron là logistic regression”

Hai mô hình có chung tổng có trọng số và ranh giới tuyến tính, nhưng **khác hàm dự đoán và quy tắc học**. Perceptron cổ điển dùng hàm bước và cập nhật theo lỗi phân loại; logistic regression dùng sigmoid và tối ưu likelihood/BCE. Trong một số tài liệu, từ “perceptron” còn chỉ khái niệm nơ-ron nhân tạo tổng quát; cần đọc định nghĩa để biết đang nói tới thuật toán cổ điển hay đơn vị tính toán trong mạng.

### 12.2. “Đặt sigmoid sau linear sẽ làm ranh giới phi tuyến”

Sigmoid là phi tuyến theo **score**, nhưng vì nó đơn điệu nên ngưỡng xác suất bất kỳ \(t\in(0,1)\) vẫn tương đương một ngưỡng trên \(\mathbf{w}^{\top}\mathbf{x}+b\). Do đó, một logistic regression với đặc trưng cố định vẫn tạo ranh giới tuyến tính. Muốn biểu diễn ranh giới phi tuyến, cần thêm đặc trưng phi tuyến hoặc tầng ẩn có kích hoạt phi tuyến.

### 12.3. “BCEWithLogitsLoss nhận đầu ra đã sigmoid”

Không đúng. Hàm này nhận **logit thô**. Đưa xác suất qua sigmoid trước rồi lại dùng `BCEWithLogitsLoss` làm biến dạng hàm loss và gradient. Trong suy luận, mới chuyển logit sang xác suất khi cần.

### 12.4. “Sigmoid là xác suất đã chắc chắn đúng”

Sigmoid cho giá trị nằm trong \((0,1)\), nhưng mô hình có thể quá tự tin, đặc biệt ngoài phân phối train. Muốn sử dụng như xác suất rủi ro, hãy kiểm tra **hiệu chuẩn** trên dữ liệu đại diện và mô tả giới hạn.

### 12.5. “Thêm tầng ẩn chắc chắn tăng điểm test”

MLP có khả năng biểu diễn mạnh hơn trên các bài phi tuyến như XOR nhưng cũng có nhiều tham số và lựa chọn tối ưu hơn. Khi dữ liệu ít, nhiễu hoặc thiếu đại diện, mạng lớn có thể overfit. Cần đánh giá trên validation/test độc lập và quan sát chi phí tính toán.

### 12.6. “Loss nhỏ là đủ chứng minh mô hình triển khai tốt”

Loss trên train chỉ cho biết mô hình phù hợp các mẫu đã học ở mức nào. Để triển khai, cần metric nghiệp vụ, kiểm tra lỗi theo nhóm, khả năng chống thay đổi phân phối, độ trễ, bộ nhớ và cơ chế giám sát.

## 13. Bài tập vận dụng và tự đối chiếu

Các bài tập dưới đây dùng dữ liệu giả định độc lập; không cần tải dữ liệu từ bên ngoài. Nên tự làm trước khi đọc lời giải.

### Bài 1. Cập nhật perceptron

Cho \(\mathbf{x}=(1,2)\), \(y=-1\), \(\mathbf{w}=(0{,}5,0{,}5)\), \(b=0\), \(\eta=0{,}1\). Tính score, kiểm tra điều kiện cập nhật, rồi tìm trọng số và bias sau một bước.

### Bài 2. Sigmoid, loss và gradient

Với một mẫu \(\mathbf{x}=(1,0)\), \(y=1\), \(\mathbf{w}=(0,0)\), \(b=0\): tính \(z\), \(p\), BCE, gradient theo \(\mathbf{w}\) và \(b\). Nếu learning rate là \(0{,}2\), tham số mới sau một bước gradient descent là gì?

### Bài 3. Phân biệt khả năng biểu diễn

Cho dữ liệu XOR ở mục 6. Giải thích vì sao logistic regression trên \([x_1,x_2]\) không phân loại hoàn hảo. Nếu thêm đặc trưng \(x_1x_2\), hãy tìm một logit tuyến tính trên \([x_1,x_2,x_1x_2]\) có thể tách hai lớp bằng ngưỡng 0.

### Bài 4. Kiểm tra shape và API PyTorch

Một batch có `X.shape=[32,5]`, `y.shape=[32,1]`. Hãy nêu:

1. Shape đầu ra của `nn.Linear(5,1)(X)`.
2. Loss thích hợp nếu nhãn là 0/1 và output đang ở dạng logits.
3. Có cần gọi `sigmoid` trước khi đưa vào loss trên không?
4. Nếu dùng MLP `Linear(5,12) → ReLU → Linear(12,1)`, shape sau mỗi bước là gì?

### Bài 5. Đánh giá mô hình hiếm lỗi

Tập test có \(TP=30\), \(FP=20\), \(FN=10\), \(TN=940\). Tính precision, recall, accuracy và F1 của lớp lỗi. Nếu mục tiêu recall tối thiểu 90%, mô hình có đạt không?

### Lời giải tự đối chiếu

**Bài 1.** \(z=0{,}5\cdot1+0{,}5\cdot2=1{,}5\). Vì \(y z=-1{,}5\leq0\), cần cập nhật:

\[
\mathbf{w}_{\mathrm{mới}}=(0{,}5,0{,}5)+0{,}1(-1)(1,2)
=(0{,}4,0{,}3),\quad b_{\mathrm{mới}}=-0{,}1.
\]

**Bài 2.** \(z=0\), \(p=0{,}5\), \(\ell=-\log(0{,}5)=\log2\approx0{,}6931\). Gradient \(\nabla_{\mathbf{w}}\ell=(0{,}5-1)(1,0)=(-0{,}5,0)\), \(\partial\ell/\partial b=-0{,}5\). Cập nhật gradient descent với \(\eta=0{,}2\) cho \(\mathbf{w}_{\mathrm{mới}}=(0{,}1,0)\) và \(b_{\mathrm{mới}}=0{,}1\).

**Bài 3.** XOR không thể tách bằng một đường thẳng trong không gian \([x_1,x_2]\). Với đặc trưng bổ sung \(x_1x_2\), logit:

\[
z=x_1+x_2-2x_1x_2-0{,}5
\]

cho \(z=-0{,}5\) ở hai điểm nhãn 0 và \(z=0{,}5\) ở hai điểm nhãn 1. Tức logistic regression trên **không gian đặc trưng đã mở rộng** có thể phân loại đúng XOR.

**Bài 4.** `Linear(5,1)` cho logits shape `[32,1]`; dùng `nn.BCEWithLogitsLoss()` với `y` kiểu float và cùng shape; **không sigmoid trước loss**. MLP có shapes lần lượt `[32,12] → [32,12] → [32,1]`.

**Bài 5.** Precision \(=30/(30+20)=60\%\); recall \(=30/(30+10)=75\%\); accuracy \(=(30+940)/1000=97\%\); F1 \(=2\cdot30/(2\cdot30+20+10)=60/90\approx66{,}7\%\). Vì recall \(75\%<90\%\), mô hình **không đạt** mục tiêu.

## 14. Checklist khi xây bộ phân loại bằng mạng truyền thẳng

| Cần xác minh | Câu hỏi tự kiểm tra |
|---|---|
| Đầu vào và nhãn | Vector đặc trưng có nguồn gốc/đơn vị rõ ràng? Nhãn là \(\{0,1\}\) hay \(\{-1,+1\}\)? |
| Hình dạng tensor | Với batch \(B\), \(X\) có shape `[B,d]` và logit nhị phân có shape `[B,1]`? |
| Loại mô hình | Đang dùng perceptron cổ điển, logistic regression một nơ-ron hay MLP có tầng ẩn? |
| Tính phi tuyến | Có activation giữa các tầng không? Nếu không, nhiều linear liên tiếp vẫn là một affine |
| Loss và gradient | Sigmoid/BCE có phối hợp đúng? `BCEWithLogitsLoss` nhận logits? Có làm đứt autograd không? |
| Khả năng biểu diễn | Bài toán có thể tách tuyến tính trên đặc trưng hiện có không? Có cần đặc trưng/kiến trúc phi tuyến? |
| Thiết kế dữ liệu | Có chia train/validation/test độc lập, ngăn rò rỉ và chuẩn hóa chỉ từ train? |
| Đánh giá | Có confusion matrix, precision/recall/F1, PR-AUC hoặc metric phù hợp cùng ngưỡng đã khóa? |
| Thực nghiệm | Có so sánh baseline, số seed, cấu hình optimizer, chi phí huấn luyện/suy luận và độ ổn định? |
| Vận hành | Đầu ra xác suất có cần hiệu chuẩn? Độ trễ và lỗi trên dữ liệu mới có được giám sát? |

**Điểm cần nhớ:** perceptron và logistic regression cùng sử dụng điểm số affine nhưng khác cách biến score thành đầu ra và cập nhật tham số. Một logistic regression nhị phân chính là **một nơ-ron sigmoid**; thêm tầng ẩn và hàm kích hoạt phi tuyến cho phép mạng truyền thẳng học **biểu diễn phức tạp hơn**, như cách giải XOR. Mô hình sâu chỉ đáng chọn khi lợi ích thực nghiệm trên dữ liệu độc lập tương xứng với chi phí, độ phức tạp và yêu cầu vận hành.
