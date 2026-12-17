# Lựa chọn loss theo mục tiêu dự đoán và giả định về dữ liệu

Trong module **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; sau đó so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. **Hàm mất mát (loss function)** quyết định loại sai lầm nào sẽ tạo tín hiệu gradient lớn, mô hình đang học đại lượng thống kê nào và mức độ tin cậy của giả định về dữ liệu. Chọn loss chỉ theo tên kiến trúc có thể dẫn đến một mạng chạy bình thường nhưng học sai mục tiêu.

Một mô hình dự đoán **giá trị trung bình**, **trung vị**, **phân vị 90%**, **xác suất sự kiện**, **nhãn phân loại**, **vùng phân đoạn** hay **độ tương đồng embedding** cần các hàm loss khác nhau. Bài này cung cấp cách chọn dựa trên: **kiểu đầu ra → mục tiêu dự đoán → mô hình nhiễu/phân phối → giới hạn nhãn → cách đánh giá**. Mỗi lựa chọn được diễn giải bằng toán học và ví dụ PyTorch có kiểm tra shape, dtype, reduction và điều kiện sử dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt loss huấn luyện với metric đánh giá, đồng thời giải thích vai trò của gradient và reduction.
2. Lựa chọn MSE, MAE, Huber hoặc quantile loss theo mục tiêu dự đoán và đặc tính nhiễu của hồi quy.
3. Giải thích mối quan hệ giữa negative log-likelihood (NLL), phân phối Gaussian/Laplace/Bernoulli/Categorical/Poisson và một số loss thông dụng.
4. Chọn đúng đầu ra, kiểu nhãn và loss cho phân loại nhị phân, đa lớp một nhãn và đa nhãn.
5. Nhận biết khi nào cần Dice/IoU, CTC, token cross-entropy, contrastive hoặc ranking loss.
6. Xử lý dữ liệu mất cân bằng, nhãn nhiễu, padding, trọng số mẫu và dự đoán không chắc chắn.
7. Tính loss đúng theo kích thước batch, số token/pixel hợp lệ và kiểm tra tính ổn định số.
8. Thiết kế phép so sánh loss bằng train/validation/test mà không dùng tập test để quyết định mô hình.

## 2. Nguyên tắc đầu tiên: mô hình phải học đại lượng nào?

Cho dữ liệu `\mathcal D=\{(x_i,y_i)\}_{i=1}^N` và dự đoán `\hat y_i=f_\theta(x_i)`, một mục tiêu huấn luyện tổng quát là:

\[
\min_\theta\mathcal L(\theta)=
\frac{1}{N}\sum_{i=1}^{N}\ell(f_\theta(x_i),y_i)
+\lambda\Omega(\theta).
\]

Ở đây `\ell` đo mức sai lệch, `\Omega` là điều chuẩn tùy chọn, còn `\theta` chứa tham số cần cập nhật. Công thức `1/N` chỉ có tính minh họa: trong lập trình thực tế, một số loss lấy trung bình theo **phần tử**, **token**, **pixel hợp lệ** hoặc **tổng trọng số**. Việc giảm trên trục nào là một phần của định nghĩa objective.

Trước khi viết `criterion = ...`, hãy trả lời năm câu hỏi:

| Câu hỏi | Ví dụ | Hệ quả với loss |
|---|---|---|
| **Đầu ra biểu diễn điều gì?** | Số thực, logit, phân phối, embedding, chuỗi token | Quyết định miền giá trị và cấu trúc loss |
| **Một mẫu có bao nhiêu nhãn đúng?** | Một lớp, nhiều nhãn độc lập, chuỗi có thứ tự | CE một nhãn khác BCE đa nhãn và CTC |
| **Những sai lầm nào quan trọng?** | Bỏ sót bệnh, dự báo thấp tồn kho, lệch biên đối tượng | Có thể dùng trọng số, threshold, quantile/Dice |
| **Dữ liệu/nhiễu có đặc điểm gì?** | Outlier, phương sai thay đổi, nhãn chưa chắc chắn | Huber, MAE, Gaussian NLL, label smoothing |
| **Đánh giá bằng cách nào?** | MAE, F1, PR-AUC, mIoU, NLL, recall@k | Chọn loss làm tín hiệu học phù hợp và đo metric riêng |

**Điểm mấu chốt:** loss huấn luyện và metric cuối **không nhất thiết trùng nhau**. Ví dụ cross-entropy có gradient hữu ích để học xác suất phân loại, trong khi yêu cầu vận hành có thể là recall ở một mức precision tối thiểu. Đối với bài toán hồi quy, MAE đánh giá độ lệch theo đơn vị gốc còn MSE nhấn mạnh sai số lớn. Có thể huấn luyện bằng Huber và chọn mô hình theo validation MAE nếu MAE là mục tiêu sử dụng thực sự.

### 2.1. Trục của đầu ra và độ nhất quán nhãn

Các hợp đồng phổ biến trong PyTorch:

| Mục tiêu | Đầu ra của model | Target | Loss thường dùng |
|---|---|---|---|
| Hồi quy scalar | `(B,1)` float | `(B,1)` float | MSE/MAE/Huber |
| Hồi quy `D` chiều | `(B,D)` float | `(B,D)` float | MSE/MAE với reduction rõ ràng |
| Nhị phân một logit | `(B,)` hoặc `(B,1)` float | Float 0/1 **cùng shape** | `BCEWithLogitsLoss` |
| `C` lớp, một nhãn | `(B,C)` logits | Chỉ số `long` `(B,)` | `CrossEntropyLoss` |
| `C` nhãn độc lập | `(B,C)` logits | Float 0/1 `(B,C)` | `BCEWithLogitsLoss` |
| Phân đoạn `C` lớp | `(B,C,H,W)` logits | `long` `(B,H,W)` | CE, có thể kết hợp Dice |
| Phân loại token | `(B,T,V)` logits | `long` `(B,T)` | Token CE có mask |
| Dự báo phân vị | `(B,T,Q)` | `(B,T)` hoặc shape broadcast có chủ đích | Pinball/quantile loss |

`B` là batch size, `C` số lớp, `H,W` kích thước ảnh, `T` độ dài chuỗi, `V` kích thước từ vựng, `Q` số mức phân vị. Không tự ép các tensor bằng `reshape` để làm lỗi biến mất: đổi shape có thể phá ý nghĩa của trục.

## 3. Liên hệ giữa loss, xác suất và giả định dữ liệu

Một cách chọn loss có cơ sở là giả định phân phối xác suất có điều kiện `p_\theta(y\mid x)` rồi **tối thiểu hóa negative log-likelihood**:

\[
\mathcal L_{\mathrm{NLL}}(\theta)
=-\frac1N\sum_{i=1}^{N}\log p_\theta(y_i\mid x_i).
\]

Đây là **maximum likelihood estimation (MLE)** dưới mô hình xác suất đã chọn. MLE không bảo đảm giả định phân phối là đúng, không bảo đảm nghiệm toàn cục cho mạng sâu và không tự động cho hiệu năng ngoài mẫu tốt nhất.

| Giả định cho `y\mid x` | Mô hình dự đoán | Loss/NLL tương ứng | Tác động thực tiễn |
|---|---|---|---|
| Gaussian, phương sai cố định | Trung bình `\mu_\theta(x)` | Bình phương sai số, tỷ lệ với MSE | Phạt rất mạnh lỗi lớn |
| Laplace, độ rộng cố định | Vị trí `m_\theta(x)` | Trị tuyệt đối sai số, tỷ lệ với MAE | Bớt nhạy với outlier |
| Bernoulli | Xác suất lớp 1 | BCE | Nhị phân / nhiều nhãn Bernoulli |
| Categorical | Vector xác suất các lớp | Softmax cross-entropy | Một nhãn trong `C` lớp |
| Poisson | Cường độ `\lambda(x)>0` | Poisson NLL | Số đếm không âm |
| Gaussian có phương sai học được | `\mu_\theta(x),\sigma_\theta^2(x)` | Gaussian NLL | Dự đoán cả độ bất định có điều kiện |

Ví dụ với Gaussian phương sai `\sigma^2` **cố định**:

\[
p(y\mid x)=
\frac{1}{\sqrt{2\pi\sigma^2}}
\exp\left[-\frac{(y-\mu_\theta(x))^2}{2\sigma^2}\right].
\]

Lấy âm log:

\[
-\log p(y\mid x)
=\frac{(y-\mu_\theta(x))^2}{2\sigma^2}
+\frac12\log(2\pi\sigma^2).
\]

Nếu `\sigma^2` cố định và chỉ tối ưu `\mu_\theta`, các hạng không phụ thuộc tham số có thể bỏ, nên MLE tương đương tối thiểu hóa tổng bình phương sai số. Tương tự, negative log-likelihood của phân phối Laplace với tham số độ rộng cố định tỷ lệ với `|y-m_\theta(x)|`.

**Phải phân biệt tính hợp lý của mô hình và tính hữu ích của loss.** Dù dữ liệu thực không hoàn toàn Gaussian, MSE vẫn có thể là lựa chọn tốt nếu mục tiêu là ước lượng **kỳ vọng có điều kiện** và đánh giá ưu tiên sai số bình phương. Khi dữ liệu chứa nhiều outlier hoặc chi phí dự đoán bất đối xứng, việc dùng MSE chỉ vì “đó là mặc định của hồi quy” có thể không phù hợp.

## 4. Hồi quy: MSE, MAE, Huber và phân vị

Đặt residual `e=\hat y-y`, tức dự đoán trừ giá trị thật.

### 4.1. MSE — Mean Squared Error

\[
\ell_{\mathrm{MSE}}(e)=e^2,
\qquad
\frac{\partial \ell}{\partial \hat y}=2e.
\]

Với các mẫu có đặc trưng `x` giống nhau và phương sai hữu hạn, đầu ra tối ưu theo **rủi ro MSE kỳ vọng** là `\mathbb E[Y\mid X=x]`, kỳ vọng có điều kiện.

MSE có gradient tăng theo `|e|`: một residual 10 đóng góp bình phương 100, gấp 100 lần residual 1. Điều này hữu ích khi lỗi lớn thực sự phải bị phạt mạnh, nhưng nhạy với nhãn lỗi hoặc sự kiện ngoại lai.

`torch.nn.MSELoss(reduction="mean")` lấy trung bình bình phương sai số theo **tất cả phần tử đầu ra**, không nhất thiết chỉ theo số mẫu. Với tensor `(B,D)`:

\[
L=\frac1{BD}\sum_{b,d}(\hat Y_{bd}-Y_{bd})^2.
\]

### 4.2. MAE — Mean Absolute Error

\[
\ell_{\mathrm{MAE}}(e)=|e|,
\qquad
\frac{\partial\ell}{\partial\hat y}=
\begin{cases}
-1,&e<0,\\
1,&e>0.
\end{cases}
\]

Tại `e=0`, MAE không khả vi cổ điển; autograd dùng một giá trị dưới đạo hàm phù hợp. Nghiệm tối ưu cho rủi ro MAE kỳ vọng là **trung vị có điều kiện** của `Y\mid X=x` (có thể không duy nhất).

MAE ít phóng đại lỗi cực lớn hơn MSE, nhưng gradient hầu như chỉ mang **dấu của residual** ở các điểm khác 0. Vì vậy một số tình huống tối ưu có thể chậm hoặc dao động gần nghiệm, tùy thuật toán và learning rate.

### 4.3. Huber và Smooth L1

Huber loss với ngưỡng `\delta>0`:

\[
\ell_\delta(e)=
\begin{cases}
\frac12e^2,&|e|\le\delta,\\
\delta(|e|-\frac12\delta),&|e|>\delta.
\end{cases}
\]

Đạo hàm theo dự đoán:

\[
\frac{\partial\ell_\delta}{\partial\hat y}=
\begin{cases}
e,&|e|\le\delta,\\
\delta\,\operatorname{sign}(e),&|e|>\delta.
\end{cases}
\]

Huber có phần **bậc hai** khi lỗi nhỏ và phần **tuyến tính** khi lỗi lớn. Vì vậy gradient của một outlier không tăng vô hạn theo residual như MSE.

PyTorch cung cấp `nn.HuberLoss(delta=...)` và `nn.SmoothL1Loss(beta=...)`; hai hàm liên quan nhưng **khác tỷ lệ**: với cùng tham số dương `\delta=\beta`, Huber bằng `\delta` nhân Smooth L1. Không so sánh trực tiếp giá trị hai loss khi chưa tính tới định nghĩa và reduction.

### 4.4. Ví dụ tính tay: tác động của một outlier

Cho ba residual `[0,-1,6]`. Khi lấy trung bình ba phần tử:

\[
\mathrm{MSE}=\frac{0+1+36}{3}
=\frac{37}{3}\approx12.333,
\]

\[
\mathrm{MAE}=\frac{0+1+6}{3}
=\frac73\approx2.333.
\]

Với Huber `\delta=1`: loss từng residual là `[0,0.5,5.5]`, nên:

\[
\mathrm{Huber}_{\delta=1}=\frac{0+0.5+5.5}{3}=2.
\]

Các giá trị có **thang đo khác nhau**, không được kết luận Huber tốt hơn MSE chỉ vì số 2 nhỏ hơn 12.333 trên cùng batch. Chọn loss để **huấn luyện**, sau đó đánh giá các mô hình với **cùng metric** trên dữ liệu ngoài mẫu.

### 4.5. Quantile/pinball loss — khi dự đoán phải bất đối xứng

Nếu dự báo nhu cầu tồn kho cần tránh **dự báo thiếu**, ta có thể dự đoán phân vị cao thay vì trung bình:

\[
u=y-\hat y_\tau,\qquad
\rho_\tau(u)=\max\{\tau u,(\tau-1)u\},\quad0<\tau<1.
\]

Trong đó `\hat y_\tau` là dự đoán phân vị `\tau`. Với `\tau=0.9`, dự đoán thiếu `\hat y<y` bị phạt với hệ số 0.9 trên mỗi đơn vị sai số; dự đoán thừa bị phạt với hệ số 0.1. Tối thiểu hóa pinball loss kỳ vọng nhắm đến **phân vị 90% có điều kiện**, không phải kỳ vọng hay trung vị.

`\tau=0.5` tạo loss bằng `0.5|y-\hat y|`, cùng nghiệm tối ưu với MAE. Khi cần nhiều phân vị `[0.1,0.5,0.9]`, mô hình có thể xuất `(B,3)`; cần kiểm tra hiện tượng **quantile crossing** (dự đoán phân vị cao lại thấp hơn phân vị thấp) và thiết kế ràng buộc/hiệu chỉnh nếu mục tiêu đòi hỏi.

Ví dụ hàm pinball PyTorch:

```python
import torch

def pinball_loss(prediction, target, tau=0.9):
    if not 0.0 < tau < 1.0:
        raise ValueError("tau phải nằm giữa 0 và 1")
    if prediction.shape != target.shape:
        raise ValueError("prediction và target phải cùng shape")
    u = target - prediction
    return torch.maximum(tau * u, (tau - 1.0) * u).mean()
```

**Hỏi trước khi chọn:** cần dự đoán **điểm giữa của dữ liệu**, **trị trung bình kỳ vọng**, hay **một ngưỡng an toàn có xác suất vượt quá thấp**? Đó là những đại lượng khác nhau và đòi hỏi tiêu chí học tương ứng.

## 5. Hồi quy xác suất: ước lượng độ bất định và dữ liệu đếm

### 5.1. Gaussian NLL với phương sai không cố định

Nếu mức nhiễu thay đổi theo đầu vào, mạng có thể dự đoán cả `\mu_\theta(x)` và `\sigma_\theta^2(x)>0`:

\[
\ell_{\mathrm{Gaussian}}(y;\mu,\sigma^2)
=\frac12\left[\log\sigma^2+\frac{(y-\mu)^2}{\sigma^2}\right]
+\text{hằng số}.
\]

Thành phần `\log\sigma^2` ngăn mô hình tùy ý tăng phương sai để giảm tỷ lệ residual bình phương; thành phần `(y-\mu)^2/\sigma^2` đo sai lệch tương đối với phương sai dự đoán. Có thể dùng `torch.nn.GaussianNLLLoss` với tensor `mu`, `target` và `var` có shape broadcast hợp lệ.

```python
import torch
import torch.nn.functional as F

# raw_outputs có shape (B, 2): 1 cột mean, 1 cột log-variance.
mu = raw_outputs[:, :1]
raw_log_var = raw_outputs[:, 1:]
log_var = raw_log_var.clamp(min=-10.0, max=10.0)
variance = log_var.exp()

# targets: float (B, 1), cùng device với mu.
loss = F.gaussian_nll_loss(mu, targets, variance, reduction="mean")
```

Đoạn này minh họa cách giữ phương sai dương. Việc **clamp** log-variance đặt giới hạn thực nghiệm và có thể làm gradient bằng 0 ngoài khoảng giới hạn; những giới hạn như vậy phải được nêu trong báo cáo. Một lựa chọn khác là dự đoán `raw_scale` rồi dùng `softplus` cộng epsilon dương nhỏ. Không đánh đồng **độ bất định dữ liệu có điều kiện** (aleatoric uncertainty) với **độ bất định do thiếu dữ liệu/tham số** (epistemic uncertainty); Gaussian NLL với một đầu dự đoán phương sai chủ yếu mô hình hóa loại đầu tiên theo giả định.

Nếu cần dự đoán **khoảng tin cậy/khoảng dự báo** có ý nghĩa thực tế, nên đánh giá coverage, sharpness và calibration của khoảng trên validation/test, không chỉ xem giá trị NLL.

### 5.2. Poisson NLL cho số đếm

Khi `Y\in\{0,1,2,\ldots\}` biểu diễn số sự kiện trong một khoảng phơi nhiễm, giả định Poisson với cường độ `\lambda>0`:

\[
p(y\mid\lambda)=\frac{\lambda^y e^{-\lambda}}{y!},
\qquad
-\log p(y\mid\lambda)=\lambda-y\log\lambda+\log(y!).
\]

Đặt `z=\log\lambda` là **log-rate** để bảo đảm `\lambda=e^z>0`. `nn.PoissonNLLLoss(log_input=True)` nhận `z` và target số đếm không âm; khi `full=False`, phần `\log(y!)` không phụ thuộc tham số bị lược bỏ.

```python
import torch.nn as nn

criterion = nn.PoissonNLLLoss(log_input=True, full=False)
log_rate = model(features)       # shape (B, 1); giá trị thực
count_target = targets.float()   # (B, 1), không âm
loss = criterion(log_rate, count_target)
```

Phân phối Poisson giả định `\mathrm{Var}(Y\mid X)=\mathbb E[Y\mid X]`. Nếu dữ liệu **overdispersed** (phương sai lớn hơn trung bình đáng kể) hoặc có rất nhiều số 0, có thể cân nhắc negative binomial hoặc mô hình zero-inflated với NLL phù hợp. Khi các mẫu có **thời gian quan sát khác nhau**, cần điều chỉnh mô hình để đưa thời gian phơi nhiễm vào cường độ (ví dụ một offset log-exposure), tránh so sánh hai số đếm thuộc hai khoảng thời gian khác nhau như thể chúng tương đương.

## 6. Phân loại nhị phân: BCE trên logits

Giả sử nhãn `y\in\{0,1\}` và mạng xuất **một logit thực** `z`. Xác suất mô hình:

\[
p=P(Y=1\mid x)=\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Với giả định nhãn Bernoulli có điều kiện, negative log-likelihood là binary cross-entropy:

\[
\ell_{\mathrm{BCE}}(z,y)
=-y\log\sigma(z)-(1-y)\log(1-\sigma(z)).
\]

Đạo hàm theo logit:

\[
\frac{\partial\ell}{\partial z}=\sigma(z)-y.
\]

Trong PyTorch, dùng **`nn.BCEWithLogitsLoss`** nhận trực tiếp logits vì nó kết hợp sigmoid và BCE trong phép toán ổn định số. Không tự gọi `sigmoid` trước loss này.

```python
import torch
from torch import nn

logits = torch.tensor([[-1.0], [0.5], [2.0]], requires_grad=True)
targets = torch.tensor([[0.0], [1.0], [1.0]])

criterion = nn.BCEWithLogitsLoss()
loss = criterion(logits, targets)
loss.backward()

assert logits.shape == targets.shape == (3, 1)
assert torch.isfinite(loss)
assert torch.isfinite(logits.grad).all()

# Dùng sigmoid khi cần xác suất hoặc quyết định nhãn.
probabilities = torch.sigmoid(logits.detach())
predictions = (probabilities >= 0.5).long()
```

### 6.1. Khi nào dùng BCE, khi nào dùng CrossEntropyLoss hai lớp?

Cả hai kiểu đầu ra sau có thể dùng cho bài toán nhị phân, nhưng hợp đồng khác nhau:

- **Một logit:** `(B,1)` hoặc `(B,)`; target **float** cùng shape; `BCEWithLogitsLoss`.
- **Hai logits:** `(B,2)`; target **long** `(B,)` chứa 0 hoặc 1; `CrossEntropyLoss`.

Hai logits có thể tương đương về phân phối dự đoán với logit biểu diễn **hiệu** giữa hai logits, nhưng số tham số, cách triển khai và điều chuẩn có thể khác. Không kết hợp một logit với target class-index và `CrossEntropyLoss` rồi kỳ vọng nó tự hiểu hai lớp.

### 6.2. Threshold là quyết định sau khi học

Đối với hai lớp, xác suất không tự động chuyển thành nhãn. Ngưỡng `t=0.5` chỉ là mặc định khi chi phí lỗi và độ hiệu chỉnh xác suất phù hợp. Nếu bỏ sót sự kiện hiếm rất tốn kém, threshold có thể cần thấp hơn; điều đó làm recall tăng trong nhiều trường hợp nhưng cũng có thể tăng false positive.

**Chọn threshold trên validation** theo chi phí, F1, recall ở precision tối thiểu hoặc một mục tiêu định nghĩa trước; giữ test làm phép kiểm tra cuối. Đừng gán cho loss mục tiêu mà nó không trực tiếp tối ưu, ví dụ nói “BCE là loss tối ưu F1”.

## 7. Phân loại đa lớp: softmax cross-entropy

Với `C` lớp **loại trừ lẫn nhau**, một mẫu có **đúng một nhãn** `y\in\{0,\ldots,C-1\}`, mạng xuất `z\in\mathbb R^C`. Softmax chuyển logits thành phân phối Categorical:

\[
p_c=\frac{e^{z_c}}{\sum_{j=1}^{C}e^{z_j}},
\qquad\sum_c p_c=1.
\]

Cross-entropy cho nhãn dạng class index:

\[
\ell(z,y)=-\log p_y
=-z_y+\log\sum_{j=1}^{C}e^{z_j}.
\]

Với one-hot `e_y`, gradient một mẫu:

\[
\nabla_z\ell=p-e_y.
\]

`nn.CrossEntropyLoss` nhận **logits chưa softmax** và target `long` với chỉ số lớp. Trong trường hợp này `CrossEntropyLoss` tương đương với `LogSoftmax` kết hợp `NLLLoss`, theo cách tính ổn định hơn việc tự dùng `torch.log(torch.softmax(...))`.

```python
import torch
from torch import nn

logits = torch.tensor(
    [[2.0, 0.0, -1.0],
     [0.1, 1.8, -0.5]], requires_grad=True
)  # (B=2, C=3)
labels = torch.tensor([0, 1], dtype=torch.long)  # (B,)

criterion = nn.CrossEntropyLoss()
loss = criterion(logits, labels)
loss.backward()

assert loss.ndim == 0
assert logits.grad.shape == logits.shape

probabilities = logits.detach().softmax(dim=1)
predicted_class = probabilities.argmax(dim=1)
```

Nếu dataset mã hóa nhãn là `[1,2,3]` thay vì `[0,1,2]`, phải ánh xạ đúng sang `0,\ldots,C-1` trước khi gọi CE theo class-index. **Không** dùng CE đa lớp một nhãn khi mỗi mẫu có thể đồng thời mang nhiều nhãn độc lập.

### 7.1. Target phân phối và label smoothing

Khi target là phân phối `q\in[0,1]^C` với `\sum_c q_c=1`, cross-entropy:

\[
H(q,p)=-\sum_c q_c\log p_c.
\]

Phù hợp khi nhãn được diễn đạt bằng phân phối xác suất, ví dụ soft target từ mô hình giáo viên. Với **label smoothing**, nhãn one-hot được trộn với phân phối nền để tránh nhãn cứng quá mức trong một số tình huống. PyTorch hỗ trợ `label_smoothing` trong `CrossEntropyLoss`; hệ số phải được chọn bằng validation.

Những điểm cần lưu ý:

- CE với soft target đòi hỏi **target là phân phối hợp lệ** nếu muốn diễn giải theo xác suất; không phải mọi phiên bản API đều kiểm tra đầy đủ điều kiện đó.
- Label smoothing có thể cải thiện tổng quát hóa hoặc calibration trong một số điều kiện, nhưng cũng có thể làm giảm khả năng phân biệt các lớp hiếm hoặc phá vỡ mục tiêu cần dự đoán sắc nét.
- Với **knowledge distillation**, dùng KL/CE giữa phân phối teacher và student, thường đi kèm nhiệt độ `T`; khi dùng softmax nhiệt độ, việc scale loss `T^2` có thể được cân nhắc để điều chỉnh độ lớn gradient theo thiết kế distillation.

## 8. Phân loại đa nhãn: nhiều Bernoulli cùng một mẫu

Trong phân loại đa nhãn, một ảnh có thể vừa chứa “người”, vừa chứa “xe”; một đoạn âm thanh vừa có “tiếng nói” và “nhạc”; một tài liệu thuộc nhiều chủ đề. Khi đó target có dạng:

\[
Y\in\{0,1\}^{B\times C}.
\]

Mỗi cột tương ứng một nhãn nhị phân; dùng **`BCEWithLogitsLoss` trên `(B,C)`** thay vì softmax CE. Softmax ép tổng xác suất các lớp bằng 1, không phù hợp khi nhiều lớp có thể cùng đúng.

```python
import torch
from torch import nn

logits = torch.tensor([
    [1.0, -1.0, 0.7],
    [-0.4, 0.9, 2.0],
], requires_grad=True)

targets = torch.tensor([
    [1.0, 0.0, 1.0],
    [0.0, 1.0, 1.0],
])

loss = nn.BCEWithLogitsLoss()(logits, targets)
loss.backward()

# Xác suất theo từng nhãn, không cần cộng thành 1.
probabilities = logits.detach().sigmoid()
```

BCE coi các nhãn là các biến Bernoulli theo dạng phân tích loss thành từng nhãn. Điều này **không có nghĩa các nhãn thực tế độc lập tuyệt đối**; mạng có thể học biểu diễn chung và quan hệ thống kê thông qua tham số dùng chung. Nếu cần mô hình hóa sự phụ thuộc có cấu trúc giữa các nhãn, có thể cần kiến trúc/loss khác.

Với dữ liệu mất cân bằng từng nhãn, `BCEWithLogitsLoss(pos_weight=...)` nhận vector `(C,)` để tăng đóng góp của positive theo lớp; không nhân trực tiếp lên toàn bộ loss âm tính. Phải tính trọng số **chỉ từ train** và kiểm tra cách broadcast.

## 9. Phân đoạn ảnh và các mục tiêu có cấu trúc không gian

Trong phân đoạn ảnh, một mẫu gồm rất nhiều pixel có nhãn. Ví dụ semantic segmentation `C` lớp:

\[
Z:(B,C,H,W),\qquad
Y:(B,H,W).
\]

Một baseline thường dùng là `CrossEntropyLoss` trên logits `Z` và nhãn class-index `Y`:

```python
criterion = torch.nn.CrossEntropyLoss(ignore_index=255)
# logits: (B, C, H, W), target: (B, H, W) kiểu long
loss = criterion(logits, target_mask)
```

`ignore_index=255` chỉ là ví dụ quy ước nhãn “không xác định”, cần khớp dataset. Khi mặc định reduction mean, các pixel được ignore không đóng góp loss; nếu **toàn bộ pixel bị ignore** thì không nên coi batch là hợp lệ để huấn luyện — phải bỏ qua hoặc xử lý riêng trước khi tính trung bình.

### 9.1. Dice và IoU khi đối tượng nhỏ

Với phân đoạn nhị phân, pixel background có thể chiếm trên 99% diện tích. Mô hình chỉ đoán background vẫn có pixel accuracy cao. Khi mục tiêu là độ phủ vùng đối tượng, có thể xem xét soft Dice:

\[
\operatorname{Dice}_{\mathrm{soft}}
=\frac{2\sum_i p_i y_i+\varepsilon}
{\sum_i p_i+\sum_i y_i+\varepsilon},
\quad
L_{\mathrm{Dice}}=1-\operatorname{Dice}_{\mathrm{soft}},
\]

trong đó `p_i=\sigma(z_i)` là xác suất foreground, `y_i\in\{0,1\}` là nhãn. Một biến thể khác dùng mẫu số `\sum p_i^2+\sum y_i^2`; các biến thể **không hoàn toàn tương đương**, vì vậy phải ghi công thức chính xác.

Với nhãn nhị phân cứng, Dice coefficient là `2TP/(2TP+FP+FN)`; IoU/Jaccard là `TP/(TP+FP+FN)`. Soft Dice dùng xác suất để tạo loss khả vi và không đồng nhất tuyệt đối với Dice đánh giá trên mask đã threshold.

Cần quyết định rõ cách gộp **theo ảnh, batch hay lớp**, xử lý ảnh **không có đối tượng**, mask pixel không hợp lệ và epsilon. Có thể kết hợp CE/BCE với Dice bằng một trọng số được chọn dựa trên validation; không mặc định mọi bộ dữ liệu cần Dice.

### 9.2. Bài toán phát hiện đối tượng

Detection thường có **nhiều thành phần loss**: phân loại đối tượng, dự đoán hộp và đôi khi dự đoán objectness hoặc mask. Phần hộp có thể dùng `L1`, `SmoothL1` hoặc biến thể IoU/GIoU/DIoU; mỗi phương án ưu tiên sai lệch hình học khác nhau. Tổng loss có thể là:

\[
L=L_{\mathrm{cls}}+
\lambda_{\mathrm{box}}L_{\mathrm{box}}+
\lambda_{\mathrm{obj}}L_{\mathrm{obj}}.
\]

Cần xác định điểm nào/hộp nào được coi là positive, negative và ignored; cách gán target ảnh hưởng lớn đến tối ưu. Không chọn loss chỉ vì “mạng xử lý ảnh”: **classification, segmentation và detection có target khác nhau**.

## 10. Chuỗi, âm thanh và văn bản: token loss, mask và CTC

### 10.1. Dự đoán token kế tiếp

Với mô hình ngôn ngữ hoặc giải mã chuỗi, logits có shape `(B,T,V)`, trong đó `V` là kích thước từ vựng. Nhãn thường là token ID của **bước tiếp theo**, đã dịch chuyển so với đầu vào:

\[
L=-\frac{1}{M}\sum_{\text{token hợp lệ}}\log
P_\theta(y_{b,t}\mid x_{b,\le t}),
\]

với `M` là số token hợp lệ được dùng để tính loss. Để dùng `F.cross_entropy`, có thể chuyển logits thành `(B,V,T)` và target `(B,T)`:

```python
import torch.nn.functional as F

# logits: (B, T, V); targets: (B, T), dtype long
loss = F.cross_entropy(
    logits.transpose(1, 2),
    targets,
    ignore_index=pad_token_id,
)
```

Trong chuỗi, các bước padding không phải mục tiêu học thật. Nếu tính loss trên padding, mô hình có thể “học” dự đoán token PAD và metric trở nên sai lệch. Với input là chuỗi chiều dài thay đổi, cần kiểm tra target đã **shift đúng** và causal mask được áp dụng trong mô hình.

**Trục reduction:** Nếu token dài hơn có nhiều phần tử hợp lệ, tính mean trên **mọi token hợp lệ** sẽ cho chuỗi dài trọng số lớn hơn so với cách lấy trung bình loss **trong mỗi chuỗi rồi trung bình các chuỗi**. Cả hai đều có thể hợp lý tùy mục tiêu, nhưng phải tuyên bố rõ khi so sánh mô hình.

### 10.2. CTC cho chuỗi nhãn chưa căn chỉnh

Trong nhận dạng tiếng nói hoặc chữ viết, dữ liệu có chuỗi đầu ra nhãn nhưng **không biết chính xác token nào ứng với frame nào**. Connectionist Temporal Classification (CTC) tính xác suất của chuỗi đích bằng cách cộng trên các đường căn chỉnh hợp lệ, có ký hiệu **blank**:

\[
L_{\mathrm{CTC}}=-\log P_\theta(\text{target sequence}\mid\text{input}).
\]

`torch.nn.CTCLoss` thường dùng:

- `log_probs` có shape **`(T,N,C)`** (thời gian, batch, số lớp) và là **log-softmax** theo lớp.
- `targets` là chuỗi nhãn đích, có thể được gộp một chiều hoặc padding theo dạng hỗ trợ.
- `input_lengths`: chiều dài thời gian hợp lệ cho mỗi mẫu.
- `target_lengths`: số token đích hợp lệ cho mỗi mẫu.
- `blank`: chỉ số lớp dành riêng cho ký hiệu blank.

```python
import torch
from torch import nn

T, N, C = 12, 2, 6
raw_logits = torch.randn(T, N, C, requires_grad=True)
log_probs = raw_logits.log_softmax(dim=2)
target_ids = torch.tensor([1, 2, 3, 2, 4], dtype=torch.long)
input_lengths = torch.tensor([12, 10], dtype=torch.long)
target_lengths = torch.tensor([3, 2], dtype=torch.long)

ctc = nn.CTCLoss(blank=0, reduction="mean", zero_infinity=True)
loss = ctc(log_probs, target_ids, input_lengths, target_lengths)
loss.backward()
```

Ví dụ chỉ minh họa định dạng tensor và các chiều dài hợp lệ; không có dữ liệu âm thanh thật. `zero_infinity=True` có thể đặt loss/gradient vô hạn về 0 khi không có căn chỉnh hợp lệ, hữu ích để tránh NaN ở một số batch nhưng **không sửa nguyên nhân** target dài hoặc không tương thích; phải kiểm tra input length và target length.

### 10.3. Seq2seq với căn chỉnh đã biết

Trong mô hình encoder–decoder có chuỗi target cho từng bước giải mã (teacher forcing), loss phổ biến là token CE với target shift và mask, **khác CTC**. Không dùng CTC chỉ vì dữ liệu là âm thanh; nếu bài toán có alignment rõ hoặc mô hình sinh autoregressive, kiến trúc và giả định chuỗi khác nhau.

## 11. Học biểu diễn: contrastive, ranking và liên kết đồ thị

Một số bài toán deep learning không có target dạng nhãn lớp trực tiếp, mà muốn các cặp mẫu liên quan nằm gần nhau trong không gian embedding.

### 11.1. Contrastive/InfoNCE

Giả sử có embedding query `q`, một positive `k^+` và tập candidate `\{k_j\}` gồm positive và negative. Một dạng InfoNCE:

\[
L=-\log\frac{\exp(s(q,k^+)/\tau)}
{\sum_j\exp(s(q,k_j)/\tau)},
\]

trong đó `s` là similarity (thường là dot product hoặc cosine) và `\tau>0` là temperature. Loss này khuyến khích query cho điểm cao hơn với positive so với các candidate khác.

Điều kiện thiết kế quan trọng:

- **Positive pair** phải phản ánh thực sự cùng nội dung hoặc cùng ngữ nghĩa theo tác vụ; hai augmentation quá mạnh có thể làm thay đổi nhãn cần học.
- **Negative pair** có thể thực ra cùng lớp/ngữ nghĩa (false negative), gây tín hiệu huấn luyện mâu thuẫn.
- Temperature, chuẩn hóa embedding, kích thước batch và cách chọn negative ảnh hưởng trực tiếp gradient.
- Metric đánh giá có thể là recall@k, mAP retrieval hoặc độ hữu ích embedding cho tác vụ tiếp theo; không thể chỉ so sánh train contrastive loss giữa các thiết lập candidate khác nhau.

Ví dụ với batch `B` cặp đã sắp đúng thứ tự, ma trận similarity `S=QK^\mathsf T/\tau` có shape `(B,B)`; mỗi hàng có positive tại cột cùng chỉ số. Khi đó `CrossEntropyLoss(S,torch.arange(B))` là một dạng contrastive loss theo **chiều query→candidate**. Nếu cần hai chiều, tính thêm CE cho `S^\mathsf T` rồi lấy trung bình.

### 11.2. Ranking loss

Trong hệ thống tìm kiếm hoặc gợi ý, đôi khi mục tiêu là **xếp hạng item positive cao hơn item negative**, không nhất thiết dự đoán xác suất tuyệt đối. Hinge ranking đơn giản:

\[
L=\max(0,m-s^++s^-),\qquad m>0,
\]

với `s^+` là điểm cặp phù hợp, `s^-` điểm cặp không phù hợp. Có thể dùng logistic pairwise ranking hoặc các loss listwise khi cần tối ưu thứ hạng cả danh sách. **Cách tạo negative** là một phần thiết yếu của định nghĩa bài toán: negative không quan sát được chưa chắc là negative thực sự.

### 11.3. Đồ thị và link prediction

Trong graph neural network (GNN), phân loại nút một nhãn dùng CE, đa nhãn dùng BCE, hồi quy giá trị của nút dùng MSE/MAE. Với **link prediction**, mô hình sinh một logit cho cặp nút `(u,v)`, và có thể dùng BCEWithLogits để phân biệt cạnh quan sát được với cặp negative được lấy mẫu.

Việc lấy negative ngẫu nhiên làm thay đổi **tỷ lệ positive/negative train**; điểm sigmoid không tự động được hiệu chỉnh thành xác suất tồn tại cạnh dưới phân phối thực tế. Chia cạnh train/validation/test phải ngăn dùng thông tin cạnh đánh giá theo cách gây rò rỉ, đặc biệt khi message passing sử dụng đồ thị quan sát.

## 12. Mất cân bằng lớp, nhãn nhiễu và trọng số loss

### 12.1. Phạt lớp hiếm bằng trọng số

Với phân loại đa lớp một nhãn và `n_c` mẫu train ở lớp `c`, một cách đặt trọng số khởi đầu là:

\[
w_c=\frac{N}{C n_c},\qquad n_c>0.
\]

Ví dụ train có `[900,100]` mẫu thì `w=[1000/(2\cdot900),\,1000/(2\cdot100)]\approx[0.556,5]`. `CrossEntropyLoss(weight=...)` nhận vector `(C,)` để nhân loss của từng mẫu theo lớp đích.

```python
import torch
from torch import nn

counts = torch.tensor([900, 100], dtype=torch.float32)
weights = counts.sum() / (len(counts) * counts)
criterion = nn.CrossEntropyLoss(weight=weights.to(device))
```

Với nhị phân **một logit**, `nn.BCEWithLogitsLoss(pos_weight=q)` tăng đóng góp của phần **positive**. Giá trị thử ban đầu có thể là `q=n_{\mathrm{negative}}/n_{\mathrm{positive}}=9`. Với `reduction="mean"`, BCE vẫn chia theo **số phần tử**, không phải tổng hệ số positive; weighted CE và weighted BCE không dùng cùng quy tắc chuẩn hóa.

**Không tính weights từ validation/test.** Không tự động nhân trọng số lớn cùng với oversampling mạnh, vì hai cơ chế có thể cùng tăng ảnh hưởng lớp hiếm. Tăng recall có thể đổi lấy giảm precision; cần kiểm tra confusion matrix, PR curve và metric theo lớp trên dữ liệu đánh giá đại diện.

### 12.2. Focal loss và mẫu khó

Focal loss cho phân loại nhị phân có dạng:

\[
\mathrm{FL}(p_t)=-\alpha_t(1-p_t)^\gamma\log p_t,
\quad\gamma\ge0.
\]

`p_t` là xác suất của nhãn đúng, `\alpha_t` là trọng số theo nhãn. Khi `\gamma=0` và `\alpha_t=1`, focal loss trở thành BCE chuẩn; với `\gamma>0`, các ví dụ **dễ và được dự đoán đúng** có đóng góp tương đối nhỏ hơn. Điều này có thể hữu ích trong phát hiện đối tượng với nhiều negative dễ.

Focal loss cũng có thể tập trung vào **nhãn sai, outlier và mẫu nhiễu**. Đó là lý do cần kiểm tra phân bố loss, chất lượng nhãn và validation metric thay vì mặc định focal loss luôn tốt hơn weighted CE/BCE.

### 12.3. Nhãn nhiễu và độ tin cậy của target

- **Label smoothing** có thể giúp giảm quá tự tin trong một số bài toán đa lớp, nhưng không phải phương pháp bảo đảm sửa lỗi nhãn.
- **Soft labels** có thể hợp lý nếu được xây dựng từ nhiều người gán nhãn hoặc nguồn xác suất đáng tin, nhưng phải lưu rõ nguồn và chuẩn hóa.
- **Sample weighting** có thể phản ánh mức tin cậy của nhãn theo quy tắc hợp lệ, song nếu độ tin cậy được ước lượng từ chính mô hình, cần đánh giá nguy cơ tự củng cố sai lầm.
- **Robust regression** như Huber hữu ích khi nhãn số có ngoại lai; không đồng nghĩa với mọi loại nhiễu label trong phân loại.

Không thể giải quyết hoàn toàn vấn đề dữ liệu sai nhãn chỉ bằng thay hàm loss. Kiểm tra dữ liệu, cách thu thập và quy trình gán nhãn thường quan trọng không kém.

## 13. Reduction, mask, trọng số và tỷ lệ gradient

### 13.1. `mean` không luôn có nghĩa “chia cho số mẫu”

Khi dùng `MSELoss(mean)` trên `(B,D)`, mẫu số thường là `BD`. `BCEWithLogitsLoss(mean)` trên `(B,C)` cũng chia theo số phần tử `BC`; `CrossEntropyLoss(mean)` với class-index không trọng số thường chia theo số mục tiêu **không bị ignore**, chứ không chia theo số lớp.

Với target biến độ dài, có hai mục tiêu giảm loss hợp lý nhưng khác nhau:

\[
L_{\mathrm{token}}=
\frac{\sum_{b,t}m_{bt}\ell_{bt}}{\sum_{b,t}m_{bt}},
\]

\[
L_{\mathrm{sequence}}=
\frac1B\sum_{b=1}^{B}
\frac{\sum_t m_{bt}\ell_{bt}}{\sum_t m_{bt}}.
\]

Trong đó `m_{bt}\in\{0,1\}` đánh dấu token hợp lệ; công thức thứ hai giả định mỗi chuỗi có ít nhất một token hợp lệ. Mục tiêu thứ nhất gán trọng số lớn hơn cho chuỗi dài, mục tiêu thứ hai gán trọng số **ngang nhau cho từng chuỗi**. Không có lựa chọn đúng tuyệt đối cho mọi tác vụ.

```python
import torch
import torch.nn.functional as F

# logits: (B,T,V), target_ids: (B,T), valid_mask: bool (B,T)
B, T, V = logits.shape
per_token_loss = F.cross_entropy(
    logits.reshape(B * T, V),
    target_ids.reshape(B * T),
    reduction="none",
).reshape(B, T)

mask = valid_mask.to(per_token_loss.dtype)
n_valid = mask.sum()
if n_valid.item() == 0:
    raise ValueError("Batch không có token hợp lệ")

loss = (per_token_loss * mask).sum() / n_valid
```

Đoạn này giả định **mọi `target_ids` trong các ô padding vẫn nằm trong miền chỉ số hợp lệ** `[0,V-1]`, vì CE được tính **trước** khi nhân mask. Nếu padding dùng chỉ số ngoại lệ như `-100`, phải dùng `ignore_index=-100` trong CE hoặc thay thế giá trị padding trước khi tính `per_token_loss`. Việc chỉ nhân mask **sau** CE không bảo vệ khỏi lỗi chỉ số ngoài miền hay NaN sinh trong quá trình tính.

### 13.2. Trọng số theo mẫu và vấn đề chuẩn hóa

Một định nghĩa trung bình có trọng số phổ biến là:

\[
L=\frac{\sum_i w_i\ell_i}{\sum_i w_i},
\quad w_i\ge0,\quad\sum_iw_i>0.
\]

`w_i` phải được xác định rõ: là trọng số mẫu, lớp, pixel hay token. Với PyTorch, có thể dùng `reduction="none"` rồi tự tổng hợp. Không thể mặc định mọi API dùng công thức trên; ví dụ `BCEWithLogitsLoss(mean)` có `pos_weight` không chia theo tổng trọng số hiệu dụng.

Nếu `w_i` gấp 10, dạng trung bình chuẩn hóa theo tổng trọng số ở công thức trên **không đổi**, nhưng nếu dùng trung bình chia `N`, loss và gradient sẽ tăng gấp 10. Điều này tác động đến learning rate, gradient clipping và cách so sánh log.

### 13.3. Multi-task loss: nhiều mục tiêu cùng lúc

Trong mô hình học đa nhiệm, có thể kết hợp:

\[
L_{\mathrm{total}}
=\lambda_1 L_{\mathrm{classification}}
+\lambda_2 L_{\mathrm{regression}}
+\lambda_3 L_{\mathrm{segmentation}}.
\]

Các loss thường có thang đo khác nhau, chẳng hạn CE quanh 0.5 và MSE có thể hàng trăm tùy đơn vị target. Gán `\lambda_i=1` cho tất cả chỉ là một giả định. Cần xem cả **gradient norm của từng task**, vì cùng giá trị scalar loss không bảo đảm mức ảnh hưởng lên tham số bằng nhau. Có thể dùng trọng số thủ công, học trọng số dựa trên uncertainty hoặc phương pháp cân bằng gradient; phải nêu rõ cách chọn để so sánh thực nghiệm có ý nghĩa.

Không nên suy luận rằng kiến trúc A tốt hơn B vì **training loss thấp hơn** khi hai mô hình dùng định nghĩa/reduction/trọng số loss khác nhau. Chỉ so sánh trên một metric chung và điều kiện đánh giá nhất quán.

## 14. So sánh loss bằng một thí nghiệm PyTorch hoàn chỉnh

Thí nghiệm dưới đây mô phỏng **hồi quy có outlier trên tập train**. Dữ liệu gốc tuân theo quan hệ `y=2x+0.5+\epsilon` với nhiễu nhỏ; một phần nhãn train bị cộng thêm sai số ngoại lai ±6. Validation và test được sinh độc lập theo cùng quá trình sạch, đại diện cho mục tiêu triển khai giả định. Ta thử MSE và Huber loss với **cùng kiến trúc**, cách khởi tạo và số epoch. Việc lựa chọn mô hình và epoch tốt nhất dựa trên **validation MAE**. Test chỉ được dùng sau khi đã chốt.

Mục đích là kiểm tra **độ nhạy với outlier**, không dự đoán trước rằng Huber phải thắng trong mọi lần chạy. Khi môi trường triển khai cũng chứa nhiều outlier thật và mục tiêu phạt lớn, kết luận có thể thay đổi.

### 14.1. Chương trình tự chứa

```python
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


def make_data(n, seed, outlier_rate=0.0):
    rng = torch.Generator().manual_seed(seed)
    x = 4.0 * torch.rand(n, 1, generator=rng) - 2.0
    noise = 0.15 * torch.randn(n, 1, generator=rng)
    y = 2.0 * x + 0.5 + noise

    if outlier_rate > 0.0:
        contaminated = torch.rand(n, 1, generator=rng) < outlier_rate
        random_sign = torch.where(
            torch.rand(n, 1, generator=rng) < 0.5, -1.0, 1.0
        )
        y = y + contaminated.float() * random_sign * 6.0

    return x.float(), y.float()


class Regressor(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(1, 16),
            nn.Tanh(),
            nn.Linear(16, 1),
        )

    def forward(self, x):
        return self.net(x)


def validation_mae(model, x, y):
    model.eval()
    with torch.inference_mode():
        prediction = model(x)
        return torch.mean(torch.abs(prediction - y)).item()


def train_one(loss_name, train, valid, epochs=60):
    x_train, y_train = train
    x_valid, y_valid = valid

    # Seed cố định trước mỗi cấu hình: cùng khởi tạo mô hình.
    torch.manual_seed(2026)
    model = Regressor()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.005)
    loader = DataLoader(
        TensorDataset(x_train, y_train),
        batch_size=64,
        shuffle=True,
        num_workers=0,
        generator=torch.Generator().manual_seed(17),
    )

    if loss_name == "mse":
        criterion = nn.MSELoss()
    elif loss_name == "huber":
        criterion = nn.HuberLoss(delta=1.0)
    else:
        raise ValueError("Loss không được hỗ trợ")

    best_val = float("inf")
    best_state = None
    best_epoch = None

    for epoch in range(1, epochs + 1):
        model.train()
        for x, y in loader:
            optimizer.zero_grad(set_to_none=True)
            prediction = model(x)
            loss = criterion(prediction, y)
            loss.backward()
            optimizer.step()

        current_val = validation_mae(model, x_valid, y_valid)
        if current_val < best_val:
            best_val = current_val
            best_epoch = epoch
            best_state = {
                name: tensor.detach().clone()
                for name, tensor in model.state_dict().items()
            }

    model.load_state_dict(best_state)
    return model, best_val, best_epoch


def main():
    train = make_data(n=1000, seed=1, outlier_rate=0.15)
    valid = make_data(n=240, seed=2, outlier_rate=0.0)
    test = make_data(n=240, seed=3, outlier_rate=0.0)

    candidates = []
    for name in ("mse", "huber"):
        model, val_mae, epoch = train_one(name, train, valid)
        candidates.append((val_mae, name, epoch, model))
        print(f"{name:5s} | best epoch={epoch:2d} | val MAE={val_mae:.4f}")

    # Chọn loss và checkpoint bằng validation, trước khi xem test.
    best_val_mae, best_name, best_epoch, chosen_model = min(
        candidates, key=lambda item: item[0]
    )

    x_test, y_test = test
    chosen_model.eval()
    with torch.inference_mode():
        test_prediction = chosen_model(x_test)
        test_mae = torch.mean(torch.abs(test_prediction - y_test)).item()
        test_rmse = torch.sqrt(
            torch.mean((test_prediction - y_test).square())
        ).item()

    print(
        f"Selected={best_name}, epoch={best_epoch}, "
        f"validation_MAE={best_val_mae:.4f}, "
        f"test_MAE={test_mae:.4f}, test_RMSE={test_rmse:.4f}"
    )


if __name__ == "__main__":
    main()
```

**Những điều cần ghi nhận khi chạy:**

- `train` có 1.000 mẫu với xác suất 15% nhãn bị nhiễu lớn; `valid` và `test` có 240 mẫu sạch mỗi tập theo giả định bài toán.
- Hai cấu hình được khởi tạo cùng seed, cùng kiến trúc và cùng bộ train; trộn batch cũng dùng generator cùng seed để tăng khả năng so sánh công bằng.
- Chương trình **không dùng test** để chọn loss hay epoch. Sau khi đã chốt theo validation MAE, mới tính test MAE và RMSE của mô hình đã chọn.
- Chênh lệch giữa MSE và Huber có thể nhỏ hoặc đổi chiều do kích thước dữ liệu, tỷ lệ outlier, ngưỡng Huber, learning rate và seed.
- Muốn có kết luận thực nghiệm đủ mạnh, cần **lặp nhiều seed**, báo trung bình và độ phân tán trên validation, sau đó dùng test để đánh giá phương án được chọn theo giao thức nhất quán.
- Nếu mục tiêu thực là bảo đảm **không dự đoán thiếu** thay vì dự đoán trung vị/giá trị gần đúng, cần bổ sung quantile loss và metric phù hợp; không chỉ thử MSE–Huber.

### 14.2. Thêm đối chiếu gradient và shape cho loss

Một số lỗi xảy ra do `prediction.shape` không trùng `target.shape` và PyTorch broadcasting mà không có chủ đích. Trước khi huấn luyện lâu:

```python
import torch
from torch import nn

prediction = torch.randn(8, 1, requires_grad=True)
target = torch.randn(8, 1)

assert prediction.shape == target.shape
loss = nn.MSELoss()(prediction, target)
assert loss.ndim == 0 and torch.isfinite(loss)

loss.backward()
assert prediction.grad.shape == prediction.shape
assert torch.isfinite(prediction.grad).all()
```

Dùng `torch.isfinite` để phát hiện NaN/Inf và in thống kê gradient, kích thước batch và dtype tại các điểm quan trọng. Nếu cả loss và gradient hữu hạn nhưng chất lượng kém, cần kiểm tra target, phân phối dữ liệu, lựa chọn loss và metric trước khi tăng độ phức tạp mô hình.

## 15. Lựa chọn loss theo các loại dữ liệu trong module

| Loại dữ liệu và nhiệm vụ | Target thực tế | Loss nên thử đầu tiên | Khi cần mở rộng |
|---|---|---|---|
| Ảnh: phân loại một nhãn | Chỉ số lớp `0,\ldots,C-1` | Cross-entropy trên logits | Weighted CE/focal nếu lớp mất cân bằng |
| Ảnh: phân đoạn | Nhãn từng pixel | Pixel CE hoặc BCE nhị phân | Dice/IoU, mask ignore, class weights |
| Ảnh: dự đoán tọa độ/hộp | Tọa độ số thực | L1/Smooth L1 | IoU-based loss và quy tắc gán positive |
| Âm thanh: phân loại sự kiện | Nhị phân/đa nhãn | BCEWithLogits | Focal, trọng số nhãn, event-level metric |
| Âm thanh: nhận dạng tiếng nói chưa căn chỉnh | Chuỗi token không có vị trí frame | CTC với log_probs | Encoder–decoder CE nếu bài toán alignment khác |
| Văn bản: phân loại chủ đề một nhãn | Chỉ số lớp | Cross-entropy | Label smoothing, weighted CE |
| Văn bản: dự đoán token | Token ID bước tiếp theo | Token cross-entropy | Mask đúng, điều chỉnh normalizer |
| Chuỗi thời gian: dự báo điểm | Giá trị tương lai | MSE/MAE/Huber | Quantile, Gaussian NLL theo độ bất định |
| Chuỗi thời gian: dự báo số sự kiện | Số đếm không âm | Poisson NLL (nếu giả định phù hợp) | Negative binomial nếu overdispersion |
| Đồ thị: phân loại nút | Class index/đa nhãn | CE/BCE tương ứng | Chỉnh sampling và loss theo nút hợp lệ |
| Đồ thị: dự đoán cạnh | Cạnh quan sát/negative sampled | BCEWithLogits trên điểm cặp nút | Pairwise ranking, đánh giá recall@k |
| Học biểu diễn đa phương thức | Cặp ảnh–văn bản hoặc âm thanh–văn bản | Contrastive/InfoNCE | Negative mining, temperature, retrieval metric |

Bảng là **đường cơ sở để bắt đầu**, không phải một danh mục loss “tốt nhất” cố định. Khi so sánh kiến trúc và tối ưu, cùng một dataset có thể đòi hỏi thêm chuẩn hóa mục tiêu, loss trọng số, mask và một giao thức đánh giá riêng.

## 16. Quy trình ra quyết định khi chọn loss

Có thể dùng sơ đồ này trước mỗi thí nghiệm:

```mermaid
flowchart TD
    A["Bắt đầu: xác định mục tiêu dự đoán"] --> B{"Target là gì?"}
    B -->|Giá trị liên tục| C{"Cần đại lượng nào?"}
    C -->|Kỳ vọng| D["MSE; xem Gaussian NLL nếu cần variance"]
    C -->|Trung vị / bền với outlier| E["MAE hoặc Huber"]
    C -->|Phân vị / chi phí bất đối xứng| F["Pinball / quantile"]
    B -->|Phân loại| G{"Một nhãn hay nhiều nhãn?"}
    G -->|Nhị phân 1 logit| H["BCEWithLogits"]
    G -->|Một nhãn trong C lớp| I["CrossEntropy trên logits"]
    G -->|Nhiều nhãn| J["BCEWithLogits theo từng nhãn"]
    B -->|Chuỗi / vùng / cặp| K{"Cấu trúc target"}
    K -->|Token có alignment| L["Token CE + mask"]
    K -->|Chuỗi chưa căn chỉnh| M["CTC"]
    K -->|Vùng pixel| N["Pixel CE/BCE; xét Dice"]
    K -->|Positive / negative pairs| O["Contrastive hoặc ranking"]
```

Sơ đồ này không bao phủ mọi bài toán. Ví dụ hồi quy số đếm nên xét Poisson/negative binomial; bài toán dự đoán phân phối liên tục phức tạp có thể cần distributional NLL hoặc continuous ranked probability score (CRPS) khi có căn cứ. Tuy nhiên, quy tắc bao trùm vẫn là: **định nghĩa target và mục tiêu thống kê trước, rồi mới chọn loss**.

### 16.1. Checklist trước khi bắt đầu một lần huấn luyện

- [ ] Mục tiêu dự đoán được phát biểu rõ (trung bình, trung vị, lớp, phân phối, phân vị, chuỗi, vùng, ranking).
- [ ] Đã xác nhận shape, dtype, miền giá trị và cách mã hóa target.
- [ ] Đầu ra mạng là logits hay xác suất; sigmoid/softmax được đặt đúng vị trí.
- [ ] Đã ghi công thức loss, reduction, trọng số, mask và cách xử lý giá trị thiếu.
- [ ] Giả định nhiễu/phân phối được cân nhắc; không tự động dùng Gaussian/Poisson khi dữ liệu trái giả định.
- [ ] Cách chia train/validation/test ngăn rò rỉ theo đối tượng, thời gian hoặc quan hệ đồ thị.
- [ ] Metric validation/test gắn với chi phí sai lầm và mục đích sử dụng.
- [ ] Không dùng kết quả test để thử lại loss, chọn threshold hay chỉnh hyperparameter nhiều lần.
- [ ] Nếu so sánh loss, giữ mô hình, dữ liệu, số bước, ngân sách tuning và seed đủ tương đương.
- [ ] Đã kiểm tra loss và gradient hữu hạn trên một batch trước khi chạy thí nghiệm lớn.

## 17. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Chọn loss cho mục tiêu thống kê

Một nhà vận hành cần ba dự báo cùng lúc về nhu cầu ngày mai: (a) mức tiêu thụ kỳ vọng, (b) mức tiêu thụ trung vị, (c) phân vị 90% để đặt tồn kho dự phòng. Hãy đề xuất loss cho từng đầu ra và giải thích ngắn gọn.

<details>
<summary>Đáp án bài 1</summary>

(a) MSE là lựa chọn tự nhiên nếu mục tiêu là kỳ vọng có điều kiện và lỗi bình phương phù hợp. (b) MAE nhắm đến trung vị có điều kiện. (c) Pinball loss với `\tau=0.9` nhắm đến phân vị 90%; nó phạt dự báo thiếu mạnh hơn dự báo thừa. Nếu cần cả ba đầu ra, có thể huấn luyện các head/loss riêng và xác định trọng số kết hợp, đánh giá đúng từng mục tiêu.

</details>

### Bài 2 — Sai số ngoại lai

Cho residual `[0,-1,6]`, hãy tính MSE, MAE và Huber với `\delta=1` khi `reduction="mean"` trên ba giá trị. Có thể kết luận loss nào huấn luyện tốt hơn chỉ từ các số vừa tính không?

<details>
<summary>Đáp án bài 2</summary>

MSE = `37/3\approx12.333`; MAE = `7/3\approx2.333`; Huber(1) = `(0+0.5+5.5)/3=2`. Không. Các hàm có đơn vị/thang đo khác nhau và mục tiêu thống kê khác nhau; phải huấn luyện các mô hình theo cùng ngân sách rồi đo cùng metric trên validation/test.

</details>

### Bài 3 — Định dạng nhị phân

Mạng sinh logits shape `(32,1)`, target `long` shape `(32,)`, người học dùng `CrossEntropyLoss`. Nêu vấn đề và hai cách sửa đúng.

<details>
<summary>Đáp án bài 3</summary>

Đầu ra một logit và target long một chiều không khớp hợp đồng CE cho phân loại hai lớp. Cách 1: dùng logits `(32,1)` và target float `(32,1)` với `BCEWithLogitsLoss`; không sigmoid trước loss. Cách 2: đổi tầng cuối thành hai logits `(32,2)`, giữ target long `(32,)` và dùng `CrossEntropyLoss`.

</details>

### Bài 4 — Phân loại đa nhãn

Một ảnh có thể đồng thời chứa “xe”, “người”, “đèn giao thông”. Bộ dữ liệu lưu nhãn thành vector `[1,1,0]`. Cần dùng softmax CE hay sigmoid BCE? Nếu dùng logits `(B,3)`, target phải có shape/dtype nào?

<details>
<summary>Đáp án bài 4</summary>

Dùng BCEWithLogits cho ba nhãn Bernoulli, vì nhiều nhãn có thể cùng đúng. Target là tensor float shape `(B,3)` chứa 0/1; logits float cùng shape. Sigmoid theo từng cột khi cần xác suất. Softmax CE chuẩn sẽ giả định một lớp duy nhất, không phù hợp.

</details>

### Bài 5 — Mục tiêu dự đoán số đếm

Một mô hình dự đoán số lần thiết bị gặp lỗi trong 24 giờ, target là số nguyên không âm. Hãy nêu một phân phối và loss có thể bắt đầu thử, cùng một dấu hiệu cho biết giả định đó chưa phù hợp.

<details>
<summary>Đáp án bài 5</summary>

Có thể thử Poisson với log-rate và PoissonNLLLoss, nếu đơn vị phơi nhiễm thống nhất và giả định số sự kiện có điều kiện phù hợp. Nếu phương sai số đếm lớn hơn trung bình đáng kể (overdispersion), nhiều số 0 bất thường hoặc có khác biệt thời gian quan sát, mô hình Poisson đơn giản có thể chưa phù hợp. Cân nhắc negative binomial, zero-inflated hoặc offset phơi nhiễm khi có căn cứ.

</details>

### Bài 6 — Token padding

Model sinh logits `(B,T,V)`, target có token PAD với mã `-100`. Nếu chỉ tính CE `reduction="none"` rồi nhân mặt nạ 0 vào vị trí PAD, có đủ để tránh lỗi không? Viết cách xử lý hợp lý.

<details>
<summary>Đáp án bài 6</summary>

Không nhất thiết. Nếu CE tính trước khi mask và token PAD là chỉ số ngoài miền `[0,V-1]`, cần dùng `ignore_index=-100` ngay trong CE, hoặc thay thế PAD bằng một chỉ số hợp lệ trước khi tính per-token loss. Sau đó tổng hợp chỉ trên token hợp lệ và chuẩn hóa theo số token/chuỗi được định nghĩa. Không nên để batch toàn token bị ignore đi vào phép trung bình không có mẫu số hợp lệ.

</details>

### Bài 7 — Nhiều loại loss trong một mạng

Một mô hình vừa phân loại cảm xúc (CE) vừa dự đoán mức độ cảm xúc 0–100 (MSE), dùng `L=L_{\mathrm{CE}}+L_{\mathrm{MSE}}`. Tại sao cấu hình này có thể bất ổn? Hãy nêu cách kiểm tra.

<details>
<summary>Đáp án bài 7</summary>

CE và MSE có đơn vị/thang đo khác nhau; nếu target 0–100, MSE có thể lớn vượt trội, dẫn tới gradient task hồi quy chi phối cập nhật. Nên kiểm tra metric từng task, gradient norm từng nhánh và cách chuẩn hóa target; thử trọng số `\lambda_{\mathrm{CE}},\lambda_{\mathrm{MSE}}` theo validation, hoặc cơ chế cân bằng task phù hợp. Không kết luận từ giá trị tổng loss nếu định nghĩa loss thay đổi.

</details>

### Bài 8 — Chọn loss bằng validation

Một thử nghiệm ảnh phân đoạn so sánh Pixel CE, Dice và CE+Dice. Người học chọn phương án theo **test mIoU** sau nhiều lần thử và báo test mIoU tốt nhất. Vấn đề là gì và cần sửa quy trình ra sao?

<details>
<summary>Đáp án bài 8</summary>

Người học đã dùng test để chọn phương án, gây thiên lệch ước lượng hiệu năng tổng quát. Cần giữ train/validation/test tách biệt, dùng validation để lựa chọn loss, trọng số kết hợp và checkpoint, sau đó đánh giá test trên phương án đã chốt. Báo mIoU/Dice theo lớp, quy ước xử lý lớp vắng mặt, độ phân tán qua seed và phân phối dữ liệu.

</details>

### Bài 9 — Probability và threshold

Một mô hình nhị phân dùng `BCEWithLogitsLoss(pos_weight=9)` trên train lệch lớp 9:1 và đạt recall cao nhưng precision thấp khi triển khai. Có thể kết luận mô hình dự đoán xác suất đã được hiệu chỉnh chỉ vì dùng BCE không? Nêu bước kiểm tra.

<details>
<summary>Đáp án bài 9</summary>

Không. `pos_weight` làm thay đổi trọng số đóng góp của positive trong objective; xác suất sigmoid có thể không phản ánh prevalence thực tế. Cần xem confusion matrix, PR curve, calibration (Brier score/reliability diagram), prevalence train và triển khai, sau đó chọn threshold trên validation đại diện với chi phí FP/FN rõ ràng. Không dùng test để liên tục điều chỉnh threshold.

</details>

## 18. Ghi nhớ cốt lõi

**Loss là cách phát biểu một mục tiêu học, không chỉ là một tham số trong API.** MSE và MAE hỏi về đại lượng thống kê khác nhau; BCE và CE đặt giả định khác nhau về nhãn; token CE, CTC, Dice và contrastive loss phù hợp với những cấu trúc target khác nhau. Các cơ chế class weighting, focal, mask, reduction và multi-task weighting tiếp tục điều chỉnh **mức độ từng lỗi tác động lên gradient**.

Với mọi mô hình của **AI_DEEP_LEARNING**, hãy bắt đầu bằng việc mô tả target và giả định dữ liệu, kiểm tra hợp đồng logits/shape/dtype, viết rõ loss/reduction và chọn metric dựa trên yêu cầu sử dụng. Sau đó mới tiến hành thực nghiệm so sánh kiến trúc và phương pháp tối ưu trên dữ liệu validation/test phù hợp. Quy trình này giúp kết quả trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị có cơ sở giải thích và khả năng kiểm chứng.
