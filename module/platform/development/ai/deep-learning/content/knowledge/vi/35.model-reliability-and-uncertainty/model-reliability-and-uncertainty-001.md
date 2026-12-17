# Phân biệt aleatoric uncertainty với epistemic uncertainty

> **Chương:** Độ tin cậy mô hình  
> **Mô-đun:** AI_DEEP_LEARNING

Một mô hình có thể dự đoán sai hoặc đưa ra dự đoán thiếu chắc chắn vì hai nguyên nhân khác nhau. Thứ nhất, bản thân dữ liệu có thể mơ hồ, nhiễu hoặc biến thiên không thể quan sát hết. Thứ hai, mô hình có thể chưa biết đủ về quan hệ cần học vì dữ liệu huấn luyện còn ít, thiếu đại diện hoặc kiến trúc chưa phù hợp. Hai nguồn này thường được gọi là **aleatoric uncertainty** và **epistemic uncertainty**.

Aleatoric uncertainty mô tả bất định gắn với quá trình sinh dữ liệu và quan hệ giữa input với target. Ví dụ, hai ảnh gần như giống nhau có thể bị gán nhãn khác nhau do ranh giới đối tượng mờ; cảm biến có noise; hoặc một câu nói có nhiều cách diễn giải hợp lý. Epistemic uncertainty mô tả sự thiếu hiểu biết của mô hình về hàm dự đoán, thường thể hiện qua việc các mô hình hợp lý khác nhau đưa ra kết quả khác nhau. Nó thường cao ở vùng dữ liệu thưa hoặc ngoài phân phối huấn luyện.

Phân biệt hai nguồn bất định giúp chọn cách cải thiện đúng. Thu thập thêm dữ liệu đại diện có thể giảm epistemic uncertainty; đo tốt hơn, bổ sung modality hoặc cải thiện quy trình gán nhãn có thể giảm một phần aleatoric uncertainty. Bài học này trình bày cách hiểu, mô hình hóa và đo lường hai nguồn bất định, cách tách chúng trong regression và classification, cùng ví dụ PyTorch dùng heteroscedastic regression và deep ensembles.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa aleatoric uncertainty và epistemic uncertainty.
2. Phân biệt nhiễu vốn có của dữ liệu với sự thiếu hiểu biết của mô hình.
3. Giải thích homoscedastic và heteroscedastic aleatoric uncertainty.
4. Mô tả vì sao ensemble hoặc Bayesian approximations có thể ước lượng epistemic uncertainty.
5. Phân rã predictive variance thành thành phần aleatoric và epistemic trong regression.
6. Diễn giải predictive entropy và mutual information trong classification.
7. Triển khai Gaussian negative log-likelihood và deep ensemble bằng PyTorch.
8. Đánh giá chất lượng uncertainty bằng calibration, prediction intervals và selective prediction.
9. Hiểu giới hạn của uncertainty estimates khi gặp out-of-distribution data.
10. Chọn biện pháp cải thiện phù hợp với nguồn bất định và yêu cầu triển khai.

## 1. Hai nguồn bất định trong dự đoán

### 1.1. Aleatoric uncertainty

Aleatoric uncertainty là bất định do tính ngẫu nhiên, nhiễu hoặc mơ hồ trong quá trình tạo dữ liệu. Ngay cả khi mô hình đã biết đúng quy luật của phân phối, một input vẫn có thể tương ứng với nhiều target hợp lý.

Ví dụ:
- Một pixel ảnh nằm trên ranh giới hai vật thể nên nhãn segmentation không rõ ràng.
- Âm thanh có tiếng ồn nền, nhiều người nói chồng lấn hoặc âm tiết bị che.
- Một câu văn ngắn có thể mang nhiều ý nghĩa tùy ngữ cảnh.
- Cảm biến có noise vật lý hoặc độ phân giải giới hạn.
- Hai đồ thị có cấu trúc quan sát tương tự nhưng nhãn bị ảnh hưởng bởi biến ẩn chưa đo được.

Aleatoric uncertainty thường được xem là phần bất định còn lại khi đã biết đầy đủ thông tin có thể quan sát và mô hình hóa đúng phân phối dữ liệu. Nó không nhất thiết bất biến trước mọi thay đổi hệ thống: thêm một cảm biến hữu ích, đo chính xác hơn hoặc cải thiện nhãn có thể làm giảm phần bất định quan sát được. Tuy nhiên, chỉ tăng số lượng bản ghi giống hệt nhau không loại bỏ được nhiễu vốn có của từng quan sát.

### 1.2. Epistemic uncertainty

Epistemic uncertainty là bất định do mô hình chưa biết đủ về hàm dự đoán hoặc các tham số phù hợp. Nó có thể xuất hiện khi:
- Dữ liệu huấn luyện quá ít.
- Một vùng input space gần như chưa được quan sát.
- Các nhóm quan trọng bị thiếu trong train set.
- Model class không đủ biểu đạt quy luật thật.
- Nhiều bộ tham số phù hợp với dữ liệu train nhưng dự đoán khác nhau ở vùng chưa thấy.

Ví dụ, mô hình phân loại ảnh được huấn luyện chủ yếu trên ảnh ban ngày có thể không biết cách xử lý ảnh ban đêm. Nhiều mô hình được huấn luyện từ các mẫu khác nhau có thể đồng ý trên ảnh ban ngày nhưng bất đồng trên ảnh ban đêm.

Epistemic uncertainty thường có thể giảm bằng cách thu thập dữ liệu đại diện, cải thiện mô hình hoặc bổ sung kiến thức phù hợp. Nhưng một ước lượng epistemic uncertainty thấp không bảo đảm mô hình hiểu đúng: các mô hình cùng kiến trúc và cùng dữ liệu thiên lệch có thể đồng thuận sai.

### 1.3. Bảng phân biệt

| Tiêu chí | Aleatoric uncertainty | Epistemic uncertainty |
| --- | --- | --- |
| Nguồn | Nhiễu, mơ hồ, biến thiên trong dữ liệu | Thiếu hiểu biết của mô hình |
| Gắn với | Conditional data distribution | Model parameters/hypotheses |
| Có thể giảm bằng thêm mẫu tương tự? | Thường không đáng kể nếu noise vốn có không đổi | Có thể giảm nếu mẫu mới cung cấp thông tin |
| Có thể giảm bằng đo tốt hơn? | Có thể, nếu nguồn nhiễu đến từ phép đo | Gián tiếp, nếu dữ liệu mới giúp mô hình học |
| Thường tăng ở vùng dữ liệu thưa? | Không nhất thiết | Thường có |
| Ví dụ | Hai nhãn hợp lý cho input mơ hồ | Các mô hình bất đồng ở vùng chưa thấy |
| Cách ước lượng phổ biến | Variance head, likelihood/noise model | Ensemble, Bayesian approximation, MC dropout |

Hai loại có thể cùng xuất hiện. Một vùng dữ liệu vừa hiếm vừa có nhãn mơ hồ có thể có cả epistemic và aleatoric uncertainty cao.

### 1.4. Ví dụ trực quan

Hãy tưởng tượng dự đoán nhiệt độ từ ảnh nhiệt:
- Một bề mặt phản xạ hoặc bị che một phần khiến phép đo không chính xác. Đây là nguồn aleatoric.
- Mô hình chưa từng thấy loại vật liệu này và không biết quan hệ giữa màu ảnh với nhiệt độ. Đây là nguồn epistemic.

Nếu thu thập thêm nhiều ảnh của đúng loại vật liệu, epistemic uncertainty có thể giảm. Nếu cảm biến vẫn bị phản xạ gây nhiễu, aleatoric uncertainty có thể vẫn cao.

## 2. Aleatoric uncertainty: homoscedastic và heteroscedastic

### 2.1. Homoscedastic uncertainty

Homoscedastic uncertainty giả định mức noise có phương sai không đổi theo input:

$$
y=f(x)+\epsilon,
\qquad
\epsilon\sim\mathcal N(0,\sigma^2).
$$

Ở đây, $\sigma^2$ là một phương sai chung. Ví dụ đơn giản là một cảm biến có độ nhiễu gần như ổn định trong toàn dải hoạt động.

Mô hình có thể học một scalar $\sigma^2$ hoặc ước lượng nó từ residuals trên validation. Giả định này đơn giản và ít tham số, nhưng không phù hợp nếu độ nhiễu thay đổi mạnh theo input.

### 2.2. Heteroscedastic uncertainty

Heteroscedastic uncertainty cho phép phương sai phụ thuộc input:

$$
y\mid x
\sim
\mathcal N(\mu_\theta(x),\sigma_\theta^2(x)).
$$

Mạng dự đoán cả:
- Mean $\mu_\theta(x)$: giá trị trung tâm dự đoán.
- Variance $\sigma_\theta^2(x)$: mức biến thiên có điều kiện quanh mean.

Ví dụ:
- Dự đoán độ sâu từ ảnh: vùng xa hoặc bị che có thể khó đo hơn.
- Dự báo nhu cầu: các thời điểm cao điểm có biến động lớn hơn.
- Audio event regression: đoạn có nhiều âm thanh chồng lấn có thể có target biến thiên lớn hơn.

Heteroscedastic model có thể biểu diễn độ nhiễu khác nhau theo input, nhưng variance head vẫn là một phần của mô hình và có thể sai nếu likelihood assumption không phù hợp.

### 2.3. Gaussian negative log-likelihood

Giả sử:

$$
p(y\mid x,\theta)
=
\mathcal N(y;\mu_\theta(x),\sigma_\theta^2(x)).
$$

Bỏ hằng số không phụ thuộc tham số, negative log-likelihood cho một quan sát là:

$$
\mathcal L_{\mathrm{NLL}}
=
\frac12
\left[
\log\sigma_\theta^2(x)
+
\frac{(y-\mu_\theta(x))^2}{\sigma_\theta^2(x)}
\right].
$$

Hai hạng có vai trò khác nhau:
- Hạng squared residual chia variance phạt dự đoán mean sai.
- Hạng log variance ngăn mô hình tăng variance vô hạn để né lỗi.

Để ổn định số, mạng thường dự đoán log variance:

$$
s_\theta(x)=\log\sigma_\theta^2(x),
$$

suy ra:

$$
\mathcal L_{\mathrm{NLL}}
=
\frac12
\left[
s_\theta(x)
+
(y-\mu_\theta(x))^2e^{-s_\theta(x)}
\right].
$$

Đây là cách mô hình hóa aleatoric uncertainty trong regression khi giả định Gaussian có điều kiện hợp lý.

### 2.4. Likelihood không Gaussian

Không phải mọi target đều phù hợp Gaussian:
- Binary classification: Bernoulli likelihood.
- Multi-class classification: Categorical likelihood.
- Count data: Poisson hoặc Negative Binomial.
- Positive continuous target: Log-normal hoặc Gamma trong một số trường hợp.
- Quantile forecasting: pinball loss có thể phù hợp hơn một phân phối Gaussian.

Chọn likelihood sai có thể khiến variance/uncertainty không mang ý nghĩa thống kê mong muốn. Cần xét miền target, skewness, heavy tails và cách tạo dữ liệu.

## 3. Epistemic uncertainty: bất định về mô hình

### 3.1. Vì sao một mô hình có thể không biết?

Với một tập train hữu hạn, nhiều hàm dự đoán có thể khớp các quan sát đã thấy. Ở vùng input có nhiều dữ liệu, các mô hình hợp lý thường bị ràng buộc gần nhau. Ở vùng ít dữ liệu, chúng có thể đưa ra các dự đoán khác biệt.

Đây là trực giác về epistemic uncertainty: không chỉ xem một mô hình dự đoán gì, mà còn xem các mô hình hoặc giả thuyết phù hợp với dữ liệu có đồng ý với nhau không.

### 3.2. Deep ensembles

Deep ensemble huấn luyện nhiều mô hình độc lập:
- Khởi tạo tham số khác nhau.
- Có thể dùng bootstrap samples hoặc cùng train set với seed khác nhau.
- Dùng cùng quy trình validation và model selection.
- Tổng hợp dự đoán của các thành viên.

Nếu các mô hình dự đoán khác nhau ở một input, độ phân tán giữa các dự đoán có thể là tín hiệu epistemic uncertainty.

Ưu điểm:
- Dễ triển khai bằng các mô hình neural network thông thường.
- Thường hoạt động tốt như baseline uncertainty.
- Có thể dùng cả regression và classification.

Hạn chế:
- Tốn compute và storage hơn một mô hình.
- Các thành viên có thể tương quan cao.
- Ensemble không bảo đảm phát hiện mọi OOD inputs.
- Bất đồng giữa mô hình không phải lúc nào cũng là xác suất sai chính xác.

### 3.3. Bayesian neural networks

Bayesian neural network đặt phân phối lên tham số:

$$
p(\theta\mid\mathcal D)
\propto
p(\mathcal D\mid\theta)p(\theta),
$$

trong đó:
- $p(\theta)$ là prior.
- $p(\mathcal D\mid\theta)$ là likelihood.
- $p(\theta\mid\mathcal D)$ là posterior.

Predictive distribution:

$$
p(y\mid x,\mathcal D)
=
\int
p(y\mid x,\theta)
p(\theta\mid\mathcal D)
\,d\theta.
$$

Integral thường khó tính chính xác với mạng sâu. Các phương pháp thực tế dùng variational inference, Laplace approximation, MCMC hoặc các xấp xỉ khác.

Bayesian formulation mô tả bất định về tham số/hypothesis một cách tường minh, nhưng chất lượng kết quả phụ thuộc prior, likelihood và độ chính xác của posterior approximation.

### 3.4. Monte Carlo dropout

Dropout thường tắt khi inference thông thường. MC dropout giữ dropout hoạt động trong nhiều forward passes để tạo một tập dự đoán:

$$
\hat y^{(1)},\hat y^{(2)},\ldots,\hat y^{(T)}.
$$

Độ phân tán giữa các lần forward là một proxy cho epistemic uncertainty. Đây là phương pháp xấp xỉ Bayesian trong một số thiết lập, không phải posterior sampling chính xác cho mọi kiến trúc.

Khi dùng BatchNorm, cần cẩn thận: chỉ bật Dropout để lấy mẫu, còn BatchNorm nên giữ evaluation behavior để running statistics không bị cập nhật ngoài ý muốn.

### 3.5. So sánh các phương pháp

| Phương pháp | Aleatoric | Epistemic | Chi phí inference | Ghi chú |
| --- | --- | --- | --- | --- |
| Single deterministic model | Không tách trực tiếp | Không tách trực tiếp | Thấp | Softmax confidence không phải decomposition |
| Heteroscedastic likelihood model | Có thể ước lượng | Không tự tách được | Thấp hơn ensemble | Variance head học theo input |
| Deep ensemble | Có nếu mỗi model dự đoán variance | Có thể ước lượng từ disagreement | Cao hơn, nhiều forward passes | Baseline mạnh và dễ triển khai |
| MC dropout | Có nếu output likelihood có variance | Proxy từ stochastic passes | Nhiều forward passes | Cần bật dropout đúng cách |
| Bayesian neural network | Có qua likelihood | Qua posterior predictive | Tùy approximation | Có cơ sở Bayesian nhưng inference phức tạp |

## 4. Phân rã predictive uncertainty trong regression

### 4.1. Predictive distribution của ensemble

Giả sử có $M$ mô hình, mỗi mô hình dự đoán Gaussian:

$$
p_m(y\mid x)
=
\mathcal N(\mu_m(x),\sigma_m^2(x)).
$$

Ensemble predictive distribution là hỗn hợp:

$$
p(y\mid x,\mathcal D)
\approx
\frac1M\sum_{m=1}^{M}
p_m(y\mid x).
$$

Predictive distribution là mixture Gaussian, nói chung không phải một Gaussian đơn. Tuy nhiên, mean và variance của mixture có thể tính được.

### 4.2. Tổng phương sai

Theo luật phương sai toàn phần:

$$
\operatorname{Var}(Y\mid x,\mathcal D)
=
\mathbb E_{\theta\mid\mathcal D}
[
\operatorname{Var}(Y\mid x,\theta)
]
+
\operatorname{Var}_{\theta\mid\mathcal D}
[
\mathbb E(Y\mid x,\theta)
].
$$

Diễn giải:
- **Aleatoric component:** trung bình variance dự đoán bên trong từng mô hình.
- **Epistemic component:** variance giữa các mean dự đoán của các mô hình.

Với ensemble hữu hạn:

$$
\hat\sigma^2_{\mathrm{aleatoric}}(x)
=
\frac1M\sum_{m=1}^{M}\sigma_m^2(x),
$$

$$
\hat\sigma^2_{\mathrm{epistemic}}(x)
=
\frac1M\sum_{m=1}^{M}
(\mu_m(x)-\bar\mu(x))^2,
$$

$$
\bar\mu(x)=\frac1M\sum_{m=1}^{M}\mu_m(x),
$$

và:

$$
\hat\sigma^2_{\mathrm{predictive}}
=
\hat\sigma^2_{\mathrm{aleatoric}}
+
\hat\sigma^2_{\mathrm{epistemic}}.
$$

Công thức dùng mẫu số $M$ để khớp variance của empirical mixture. Nếu muốn ước lượng sample variance không chệch của các ensemble means, có thể dùng $M-1$, nhưng khi đó không còn đúng chính xác decomposition của mixture hữu hạn như viết trên.

### 4.3. Diễn giải bốn trường hợp

| Aleatoric | Epistemic | Diễn giải | Hướng xử lý |
| --- | --- | --- | --- |
| Thấp | Thấp | Dữ liệu rõ và mô hình tương đối chắc chắn | Dùng dự đoán nếu các kiểm tra khác đạt |
| Cao | Thấp | Mô hình đồng ý noise/ambiguity vốn cao | Cải thiện đo lường, thêm context hoặc chấp nhận giới hạn |
| Thấp | Cao | Dữ liệu có thể rõ nhưng mô hình thiếu kiến thức | Thu thập dữ liệu đại diện, cải thiện model |
| Cao | Cao | Vừa mơ hồ vừa ngoài vùng mô hình hiểu tốt | Abstain/escalate, thu thập thêm thông tin và dữ liệu |

Đây là cách phân tích chẩn đoán, không phải ngưỡng quyết định phổ quát. Ngưỡng uncertainty cần được hiệu chỉnh trên validation theo chi phí sai lầm và quy trình vận hành.

## 5. Classification: entropy và mutual information

### 5.1. Predictive entropy

Với $C$ lớp, mô hình trả phân phối xác suất:

$$
p(y=c\mid x,\mathcal D).
$$

Predictive entropy:

$$
H[\bar p(y\mid x)]
=
-\sum_{c=1}^{C}
\bar p_c(x)\log\bar p_c(x).
$$

Entropy cao cho biết predictive distribution trải đều hơn giữa các lớp. Nhưng chỉ nhìn entropy của một model không đủ phân biệt aleatoric và epistemic uncertainty.

### 5.2. Ensemble probability

Với $M$ mô hình classification, mỗi model trả:

$$
p_m(y\mid x).
$$

Xác suất ensemble là trung bình:

$$
\bar p(y\mid x)
=
\frac1M\sum_{m=1}^{M}p_m(y\mid x).
$$

Predictive entropy của trung bình có thể cao vì:
- Mỗi model đều không chắc do input mơ hồ.
- Các model tự tin nhưng bất đồng về lớp.
- Cả hai hiện tượng cùng xảy ra.

### 5.3. Expected entropy và mutual information

Expected entropy:

$$
\mathbb E_m[H(p_m)]
=
\frac1M\sum_{m=1}^{M}
\left[
-\sum_c p_{m,c}\log p_{m,c}
\right].
$$

Mutual information giữa prediction và model identity:

$$
I(Y;\Theta\mid x,\mathcal D)
=
H(\bar p)
-
\frac1M\sum_m H(p_m).
$$

Trong ensemble approximation:
- Expected entropy thường được dùng như tín hiệu bất định nội tại/aleatoric.
- Mutual information thường được dùng như proxy cho epistemic uncertainty do disagreement giữa models.

Đây là decomposition theo predictive ensemble approximation. Không nên xem expected entropy là phép đo aleatoric thuần túy trong mọi trường hợp; kết quả phụ thuộc ensemble, calibration và giả định mô hình.

### 5.4. Ví dụ hai tình huống

**Tình huống A — aleatoric cao:** tất cả model đều dự đoán gần [0.5, 0.5]. Các model đồng ý rằng input khó phân loại.

**Tình huống B — epistemic cao:** một nửa model dự đoán gần [0.99, 0.01], nửa còn lại gần [0.01, 0.99]. Trung bình gần [0.5, 0.5], nhưng mỗi model riêng lẻ tự tin. Mutual information cao thể hiện bất đồng.

## 6. Triển khai heteroscedastic regression bằng PyTorch

Ví dụ dưới đây dùng dữ liệu regression một chiều để minh họa cách model dự đoán mean và log variance. Trong ứng dụng thật, thay MLP bằng encoder phù hợp với ảnh, audio, text, time series hoặc graph.

### 6.1. Model dự đoán mean và log variance

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


class HeteroscedasticRegressor(nn.Module):
    def __init__(self, input_dim, hidden_dim=128, output_dim=1):
        super().__init__()
        self.backbone = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.mean_head = nn.Linear(hidden_dim, output_dim)
        self.log_var_head = nn.Linear(hidden_dim, output_dim)

    def forward(self, x):
        features = self.backbone(x)
        mean = self.mean_head(features)
        log_var = self.log_var_head(features).clamp(-10.0, 6.0)
        return mean, log_var
```

Clamp log variance trong ví dụ là biện pháp số học đơn giản để hạn chế variance quá nhỏ hoặc quá lớn trong lúc huấn luyện. Giá trị giới hạn cần điều chỉnh theo scale target sau preprocessing; không nên dùng một ngưỡng cố định cho mọi bài toán mà không kiểm tra.

### 6.2. Gaussian NLL

```python
def gaussian_nll(mean, log_var, target):
    target = target.reshape_as(mean)
    inverse_variance = torch.exp(-log_var)

    per_element = 0.5 * (
        log_var + (target - mean).square() * inverse_variance
    )
    return per_element.mean()
```

Hàm bỏ hằng số $\frac12\log(2\pi)$ vì không ảnh hưởng gradient theo model parameters. Nếu cần báo absolute negative log-likelihood có hằng số đầy đủ, phải cộng phần hằng số này và tính đúng số chiều target.

### 6.3. Training step

```python
def train_regression_epoch(
    model,
    loader,
    optimizer,
    device,
):
    model.train()
    total_loss = 0.0
    total_items = 0

    for features, targets in loader:
        features = features.to(device=device, dtype=torch.float32)
        targets = targets.to(device=device, dtype=torch.float32)

        mean, log_var = model(features)
        loss = gaussian_nll(mean, log_var, targets)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        batch_size = features.size(0)
        total_loss += loss.detach().item() * batch_size
        total_items += batch_size

    return total_loss / max(total_items, 1)
```

Training data phải được chia theo entity/time nếu các mẫu có quan hệ. Fit normalization chỉ trên train set. Không dùng test residuals để điều chỉnh log variance limits hoặc chọn checkpoint.

### 6.4. Predictive interval cho một model

```python
@torch.no_grad()
def predict_gaussian(model, features, device):
    model.eval()
    features = features.to(device=device, dtype=torch.float32)

    mean, log_var = model(features)
    std = torch.exp(0.5 * log_var)

    lower_95 = mean - 1.96 * std
    upper_95 = mean + 1.96 * std

    return {
        "mean": mean,
        "std": std,
        "lower_95": lower_95,
        "upper_95": upper_95,
    }
```

Khoảng mean ± 1.96 standard deviations có coverage gần 95% chỉ khi Gaussian assumption và calibration phù hợp. Đây là prediction interval cho một quan sát mới, không phải confidence interval của mean. Cần kiểm tra empirical coverage trên validation/test độc lập.

## 7. Deep ensemble để ước lượng hai thành phần

### 7.1. Huấn luyện nhiều thành viên

Mỗi ensemble member là một heteroscedastic regressor độc lập, được huấn luyện với seed hoặc bootstrap sample khác nhau. Ví dụ tạo các mô hình:

```python
def make_ensemble(
    input_dim,
    ensemble_size,
    device,
    hidden_dim=128,
):
    models = [
        HeteroscedasticRegressor(
            input_dim=input_dim,
            hidden_dim=hidden_dim,
        ).to(device)
        for _ in range(ensemble_size)
    ]
    return models
```

Trong quy trình thực tế, mỗi model cần optimizer riêng và được train độc lập. Có thể dùng cùng train split với initialization/seed khác nhau hoặc bootstrap sample; cần ghi rõ lựa chọn để kết quả tái lập.

### 7.2. Tổng hợp aleatoric và epistemic variance

```python
@torch.no_grad()
def ensemble_regression_uncertainty(models, features, device):
    if len(models) < 2:
        raise ValueError("Cần ít nhất hai model để đo disagreement")

    features = features.to(device=device, dtype=torch.float32)

    means = []
    variances = []

    for model in models:
        model.eval()
        mean, log_var = model(features)
        means.append(mean)
        variances.append(torch.exp(log_var))

    # Shape: [ensemble_size, batch_size, output_dim]
    means = torch.stack(means, dim=0)
    variances = torch.stack(variances, dim=0)

    predictive_mean = means.mean(dim=0)

    aleatoric_variance = variances.mean(dim=0)
    epistemic_variance = means.var(dim=0, unbiased=False)
    predictive_variance = aleatoric_variance + epistemic_variance

    return {
        "mean": predictive_mean,
        "aleatoric_variance": aleatoric_variance,
        "epistemic_variance": epistemic_variance,
        "predictive_variance": predictive_variance,
        "predictive_std": predictive_variance.clamp_min(0).sqrt(),
    }
```

Ở đây dùng population variance với unbiased=False để khớp decomposition của empirical mixture gồm đúng các thành viên đã huấn luyện. Aleatoric component là trung bình variance từng member; epistemic component là độ phân tán mean giữa members. Nếu các members quá tương quan, epistemic estimate có thể bị thấp.

### 7.3. Training ensemble

Một skeleton huấn luyện độc lập:

```python
def train_ensemble(
    models,
    train_loader_factory,
    device,
    epochs=30,
    learning_rate=1e-3,
):
    histories = []

    for member_index, model in enumerate(models):
        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=learning_rate,
            weight_decay=1e-4,
        )
        loader = train_loader_factory(member_index)
        member_losses = []

        for epoch in range(epochs):
            epoch_loss = train_regression_epoch(
                model,
                loader,
                optimizer,
                device,
            )
            member_losses.append(epoch_loss)

        histories.append(member_losses)

    return histories
```

train_loader_factory cần tạo loader từ train data được phép. Nếu bootstrap, lấy mẫu có hoàn lại trong train split; không đưa validation hoặc test records vào bootstrap. Dùng validation độc lập để chọn epoch/checkpoint cho từng member hoặc dùng cùng quy tắc dừng được định trước.

## 8. MC dropout và các xấp xỉ Bayesian

### 8.1. Bật dropout trong inference

Nếu model dùng Dropout, có thể giữ các lớp Dropout ở train mode trong nhiều forward passes trong khi các module khác, đặc biệt BatchNorm, vẫn ở eval mode.

```python
@torch.no_grad()
def mc_dropout_predictions(model, features, device, num_samples=30):
    model.eval()

    dropout_types = (
        nn.Dropout,
        nn.Dropout1d,
        nn.Dropout2d,
        nn.Dropout3d,
        nn.AlphaDropout,
        nn.FeatureAlphaDropout,
    )
    for module in model.modules():
        if isinstance(module, dropout_types):
            module.train()

    features = features.to(device=device, dtype=torch.float32)
    samples = []

    for _ in range(num_samples):
        mean, log_var = model(features)
        samples.append(mean)

    samples = torch.stack(samples, dim=0)
    # Trả các lớp Dropout về eval để không làm thay đổi trạng thái model.
    for module in model.modules():
        if isinstance(module, dropout_types):
            module.eval()

    return {
        "mean": samples.mean(dim=0),
        "epistemic_variance": samples.var(
            dim=0,
            unbiased=False,
        ),
    }
```

Đoạn code này minh họa epistemic proxy từ variation giữa dropout passes của mean prediction. Nếu model có aleatoric variance head, có thể đồng thời lưu exp(log_var) ở mỗi pass và tính tổng variance bằng luật phương sai toàn phần. MC dropout phụ thuộc vị trí dropout, dropout rate và kiến trúc; cần đánh giá calibration và chất lượng uncertainty trên dữ liệu thật.

### 8.2. Khi nào chọn ensemble hay MC dropout?

Deep ensemble thường dễ triển khai và có thể tạo diversity rõ hơn, đổi lại tốn nhiều model storage và compute. MC dropout tiết kiệm số bộ tham số lưu trữ nhưng cần nhiều forward passes và kết quả phụ thuộc dropout approximation. Bayesian methods phù hợp khi cần formulation posterior rõ hơn, nhưng yêu cầu tính toán và kiểm định approximation kỹ hơn.

## 9. Classification uncertainty với ensemble

### 9.1. Entropy và mutual information bằng PyTorch

```python
def categorical_entropy(probabilities, eps=1e-8):
    probabilities = probabilities.clamp_min(eps)
    return -(
        probabilities * probabilities.log()
    ).sum(dim=-1)


@torch.no_grad()
def ensemble_classification_uncertainty(
    models,
    inputs,
    device,
):
    if len(models) < 2:
        raise ValueError("Cần ít nhất hai model trong ensemble")

    inputs = inputs.to(device=device, dtype=torch.float32)
    member_probabilities = []

    for model in models:
        model.eval()
        logits = model(inputs)
        member_probabilities.append(
            torch.softmax(logits, dim=-1)
        )

    # [ensemble_size, batch_size, num_classes]
    probabilities = torch.stack(member_probabilities, dim=0)
    mean_probabilities = probabilities.mean(dim=0)

    predictive_entropy = categorical_entropy(mean_probabilities)
    expected_entropy = categorical_entropy(probabilities).mean(dim=0)
    mutual_information = (
        predictive_entropy - expected_entropy
    ).clamp_min(0.0)

    return {
        "probabilities": mean_probabilities,
        "predictive_entropy": predictive_entropy,
        "expected_entropy": expected_entropy,
        "epistemic_proxy_mi": mutual_information,
    }
```

Predictive entropy đo độ phân tán của xác suất trung bình. Expected entropy đo độ bất định trung bình bên trong từng member. Mutual information xấp xỉ phần bất định do disagreement giữa các member. Đây là decomposition hữu ích nhưng phụ thuộc chất lượng calibration của từng model.

### 9.2. Cách đọc kết quả

| Predictive entropy | Expected entropy | Mutual information | Diễn giải |
| --- | --- | --- | --- |
| Cao | Cao | Thấp | Các model cùng thấy input mơ hồ |
| Cao | Thấp | Cao | Các model tự tin nhưng bất đồng |
| Thấp | Thấp | Thấp | Ensemble đồng thuận và dự đoán tự tin |
| Trung bình/cao | Trung bình | Trung bình | Có thể vừa có ambiguity vừa có disagreement |

Không nên chỉ dùng một ngưỡng entropy để phân biệt OOD và dữ liệu mơ hồ. Cần kiểm tra với các tập in-distribution, near-OOD và far-OOD phù hợp.

## 10. Calibration và đánh giá uncertainty

### 10.1. Calibration là gì?

Một mô hình classification được calibrated nếu trong nhóm dự đoán confidence khoảng 0.8, tỷ lệ dự đoán đúng thực tế xấp xỉ 0.8. Calibration đo mức độ phù hợp giữa confidence và tần suất đúng.

Một model có accuracy cao vẫn có thể overconfident. Ngược lại, model calibrated không nhất thiết có accuracy cao. Calibration và discrimination là hai thuộc tính khác nhau.

### 10.2. Classification metrics

Các metric thường dùng:
- Negative log-likelihood (NLL).
- Brier score.
- Expected Calibration Error (ECE).
- Reliability diagram.
- Accuracy/AUROC/PR-AUC cho năng lực dự đoán.
- Selective risk khi model được phép abstain.

ECE chia dự đoán thành bins theo confidence rồi so confidence trung bình với accuracy trong từng bin. ECE phụ thuộc số bins và cách chia; không nên dùng một con số duy nhất để kết luận calibration tốt trong mọi nhóm.

### 10.3. Regression uncertainty metrics

Các metric có thể gồm:
- Gaussian NLL hoặc likelihood phù hợp.
- Empirical coverage của prediction intervals.
- Average interval width.
- Calibration theo quantiles.
- CRPS nếu có predictive distribution.
- MAE/RMSE cho point predictions.

Một interval rất rộng có thể đạt coverage cao nhưng ít hữu ích. Cần xem coverage cùng interval width hoặc proper scoring rules.

### 10.4. Coverage của prediction interval

Với khoảng dự đoán $[l_i,u_i]$, empirical coverage:

$$
\operatorname{Coverage}
=
\frac1N\sum_{i=1}^{N}
\mathbf 1[l_i\leq y_i\leq u_i].
$$

Nếu mục tiêu là 95% prediction interval, coverage thực nghiệm trên dữ liệu phù hợp nên gần 0.95. Cần kiểm tra theo subgroup/domain; coverage tổng thể tốt có thể che nhóm bị under-covered.

### 10.5. Conformal prediction

Conformal prediction có thể hiệu chỉnh prediction sets/intervals bằng calibration set độc lập để đạt coverage marginal dưới các giả định exchangeability phù hợp. Nó không trực tiếp phân rã aleatoric và epistemic uncertainty, nhưng có thể biến uncertainty scores hoặc residuals thành intervals/sets với coverage được kiểm soát theo protocol. Khi distribution drift hoặc dữ liệu phụ thuộc mạnh, bảo đảm coverage tiêu chuẩn có thể không còn đúng.

## 11. Out-of-distribution và giới hạn của uncertainty estimates

### 11.1. OOD không đồng nghĩa epistemic score luôn cao

OOD inputs thường nằm ngoài vùng dữ liệu huấn luyện và có thể tạo epistemic uncertainty cao. Tuy nhiên:
- Mô hình neural network có thể tự tin sai ở OOD.
- Ensemble members có thể cùng chia sẻ bias.
- OOD detector có thể không nhận ra shift nhỏ nhưng quan trọng.
- Một input in-distribution nhưng nhãn mơ hồ có thể có predictive entropy cao.

Vì vậy uncertainty score là tín hiệu cần kiểm định, không phải bằng chứng chắc chắn về OOD.

### 11.2. Các kiểu shift

- Covariate shift: $P(x)$ thay đổi.
- Label shift: $P(y)$ thay đổi.
- Concept shift: $P(y\mid x)$ thay đổi.
- Sensor/measurement shift: thiết bị hoặc quy trình đo thay đổi.
- Temporal drift: phân phối thay đổi theo thời gian.
- Novel classes/entities: xuất hiện lớp hoặc thực thể chưa có trong train.

Cần tạo evaluation sets đại diện từng loại shift và đo false alarm/missed detection.

### 11.3. Reliability không chỉ là uncertainty

Một hệ thống đáng tin cậy cần xem:
- Predictive performance.
- Calibration.
- Robustness under shift.
- Data quality và monitoring.
- Abstention/fallback behavior.
- Human review và incident handling.

Uncertainty estimate chỉ là một thành phần trong hệ thống reliability. Một mô hình có uncertainty thấp nhưng calibration sai hoặc input pipeline lỗi vẫn không đáng tin cậy.

## 12. Chuyển uncertainty thành quyết định

### 12.1. Selective prediction

Một hệ thống có thể chỉ tự động đưa ra dự đoán khi uncertainty dưới ngưỡng; trường hợp còn lại chuyển sang human review hoặc quy trình fallback.

Ví dụ:
- Tự động xử lý mẫu có predictive risk thấp.
- Chuyển mẫu mơ hồ cho chuyên gia.
- Yêu cầu đo lại khi sensor noise cao.
- Từ chối dự đoán khi epistemic score cao ở vùng chưa được hỗ trợ.

Ngưỡng phải được chọn trên validation theo chi phí false acceptance, false rejection, review capacity và mức rủi ro. Không chọn threshold dựa trên test outcomes.

### 12.2. Risk-coverage curve

Coverage là tỷ lệ mẫu mà model chấp nhận dự đoán; risk là lỗi trên các mẫu được chấp nhận. Khi tăng ngưỡng chấp nhận, coverage thường tăng nhưng risk có thể tăng theo. So sánh risk-coverage curve giúp đánh giá khả năng xếp hạng mẫu khó.

### 12.3. Khi nào thu thập thêm dữ liệu?

Nếu epistemic uncertainty cao:
- Tìm vùng input hoặc subgroup mô hình chưa thấy.
- Thu thập mẫu đại diện ở vùng đó.
- Ưu tiên active learning nếu có quy trình gán nhãn.
- Kiểm tra model misspecification và label quality.

Nếu aleatoric uncertainty cao:
- Xem có thể đo thêm modality/context không.
- Cải thiện sensor, annotation guideline hoặc repeat measurement.
- Dùng likelihood phù hợp noise distribution.
- Đặt giới hạn kỳ vọng cho độ chính xác có thể đạt.

## 13. Ví dụ theo modality

| Modality | Aleatoric uncertainty | Epistemic uncertainty |
| --- | --- | --- |
| Ảnh | Blur, occlusion, ranh giới pixel mơ hồ | Camera/domain chưa xuất hiện trong train |
| Âm thanh | Noise, reverberation, speech chồng lấn | Accent, speaker hoặc acoustic domain hiếm |
| Văn bản | Câu đa nghĩa, thiếu ngữ cảnh, annotation disagreement | Ngôn ngữ/chủ đề/thuật ngữ chưa gặp |
| Chuỗi thời gian | Sensor noise và biến động ngẫu nhiên | Chế độ vận hành hoặc regime mới |
| Đồ thị | Edge thiếu/không chắc, node attributes noisy | Kiểu topology hoặc nhóm node chưa có đại diện |

Một nguồn uncertainty có thể khác nhau theo thời điểm và subgroup. Cần báo uncertainty distribution theo điều kiện thay vì chỉ đưa một giá trị trung bình toàn tập.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Softmax confidence cao nhưng model sai | Overconfidence hoặc OOD | Kiểm tra calibration và OOD sets |
| Variance head dự đoán rất lớn ở mọi input | NLL/scale không ổn định hoặc model dùng variance để che lỗi | Chuẩn hóa target, kiểm tra likelihood và residuals |
| Ensemble disagreement thấp ở OOD | Members tương quan hoặc cùng bias | Đa dạng hóa data/model, kiểm tra OOD benchmarks |
| Aleatoric variance thấp dù nhãn mơ hồ | Noise model không phù hợp hoặc labels không phản ánh ambiguity | Audit labels và likelihood |
| Epistemic score cao ở mọi input | Ensemble chưa hội tụ hoặc initialization/architecture không ổn định | Kiểm tra member performance và calibration |
| Prediction interval quá rộng | Variance inflation hoặc calibration sai | Đo coverage cùng interval width, fit calibration trên validation |
| Coverage tổng thể tốt nhưng subgroup kém | Calibration không đồng nhất | Báo group-wise coverage và calibration |
| MC dropout làm kết quả bất thường | BatchNorm bị chuyển sang train mode | Chỉ bật dropout, giữ BatchNorm eval |
| OOD score không phát hiện shift | Shift không tạo disagreement/entropy | Kiểm tra nhiều OOD types và feature-space diagnostics |
| Uncertainty thấp nhưng sai nghiêm trọng | Model confidently wrong | Fallback, monitoring và human review |

## 15. Checklist triển khai uncertainty estimation

### Định nghĩa bài toán
- [ ] Xác định target, input modalities và unit of prediction.
- [ ] Liệt kê nguồn noise/ambiguity có thể có.
- [ ] Xác định vùng dữ liệu thưa và domain có thể shift.
- [ ] Chọn likelihood phù hợp với target.

### Mô hình hóa
- [ ] Phân biệt variance theo input và uncertainty giữa models.
- [ ] Nếu dùng heteroscedastic head, kiểm tra log variance và target scaling.
- [ ] Nếu dùng ensemble, train members độc lập và ghi seeds.
- [ ] Nếu dùng MC dropout, giữ BatchNorm behavior đúng.
- [ ] Tính predictive uncertainty bằng decomposition rõ ràng.

### Đánh giá
- [ ] Đo predictive quality cùng uncertainty quality.
- [ ] Kiểm tra calibration trên validation độc lập.
- [ ] Đo interval coverage và width cho regression.
- [ ] Đánh giá entropy/MI cho classification.
- [ ] Kiểm tra in-distribution, near-OOD và far-OOD.
- [ ] Báo group-wise metrics và uncertainty.
- [ ] Chạy nhiều seeds khi phù hợp.

### Vận hành
- [ ] Định nghĩa threshold abstention theo chi phí.
- [ ] Có fallback/human review khi cần.
- [ ] Theo dõi drift và calibration sau triển khai.
- [ ] Không coi uncertainty thấp là bảo đảm an toàn.
- [ ] Ghi lại model version, data version và calibration version.

## 16. Bài tập tự kiểm tra

### Bài 1 — Phân loại nguồn bất định

Một camera bị noise mạnh vào ban đêm và mô hình chưa từng được huấn luyện trên ảnh ban đêm. Phân tích thành phần aleatoric và epistemic có thể xuất hiện. Nêu dữ liệu hoặc thay đổi nào giúp giảm từng phần.

### Bài 2 — Homoscedastic và heteroscedastic

Một mô hình dự báo nhu cầu điện có residual variance cao hơn nhiều vào giờ cao điểm. Giả định homoscedastic có phù hợp không? Hãy đề xuất một likelihood model.

### Bài 3 — Gaussian NLL

Với residual $y-\mu=2$ và variance $\sigma^2=4$, tính phần NLL bỏ hằng số: $\frac12[\log\sigma^2+(y-\mu)^2/\sigma^2]$. Giải thích vai trò của hai hạng.

### Bài 4 — Variance decomposition

Hai ensemble members dự đoán mean lần lượt 10 và 14, mỗi member dự đoán aleatoric variance là 4. Tính ensemble mean, aleatoric variance, epistemic variance theo empirical mixture và predictive variance.

### Bài 5 — Entropy và mutual information

Hai classifiers đều tự tin nhưng một model dự đoán class A, model kia dự đoán class B. Predictive entropy và mutual information có xu hướng thế nào? So sánh với trường hợp tất cả model cùng dự đoán [0.5, 0.5].

### Bài 6 — Chọn phương pháp

Bạn cần dự đoán giá trị cảm biến có noise thay đổi theo trạng thái vận hành và dữ liệu còn ít ở một số chế độ. Vì sao chỉ dùng heteroscedastic model chưa đủ? Đề xuất một cách kết hợp.

### Bài 7 — Calibration

Một mô hình có accuracy 92% nhưng các dự đoán confidence 0.95 chỉ đúng 80% trong nhóm tương ứng. Điều này cho biết điều gì? Nêu hai metric/biện pháp đánh giá hoặc hiệu chỉnh.

### Bài 8 — Quyết định abstention

Một hệ thống có thể tự động xử lý 90% mẫu với error 2%, hoặc chỉ xử lý 70% mẫu với error 0.5%. Cần thêm thông tin gì để chọn operating point? Giải thích risk-coverage trade-off.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Noise camera và thiếu ánh sáng tạo aleatoric uncertainty; thiếu dữ liệu ban đêm tạo epistemic uncertainty. Cải thiện sensor/exposure hoặc thêm context có thể giảm phần noise quan sát; thu thập ảnh ban đêm đa dạng và fine-tune có thể giảm epistemic uncertainty.

**Bài 2:** Residual variance phụ thuộc thời điểm nên homoscedastic assumption không phù hợp. Dùng heteroscedastic regression với mean và log variance phụ thuộc input; kiểm tra calibration theo giờ và subgroup.

**Bài 3:** $\frac12[\log 4+4/4]=\frac12(\log4+1)\approx1.193$. Hạng log variance phạt variance lớn; hạng residual/variance phạt mean sai tương đối với mức noise giả định.

**Bài 4:** Mean ensemble là 12. Aleatoric variance là 4. Epistemic variance empirical mixture là $[(10-12)^2+(14-12)^2]/2=4$. Predictive variance là 8.

**Bài 5:** Hai model tự tin nhưng bất đồng tạo predictive entropy cao và expected entropy thấp, do đó mutual information cao. Nếu mọi model cùng [0.5,0.5], predictive entropy cao, expected entropy cũng cao và MI thấp; đây là bất định nội tại cao hơn disagreement.

**Bài 6:** Heteroscedastic head mô hình hóa noise theo input nhưng không tự đo được thiếu hiểu biết ở vùng dữ liệu thưa. Dùng deep ensemble gồm heteroscedastic regressors để lấy trung bình aleatoric variance và variance giữa mean predictions.

**Bài 7:** Mô hình overconfident/poorly calibrated trong nhóm đó. Dùng reliability diagram, ECE, NLL hoặc Brier score; temperature scaling trên validation có thể hiệu chỉnh confidence nhưng không tự cải thiện accuracy.

**Bài 8:** Cần biết chi phí lỗi, chi phí chuyển human review, throughput, loại lỗi và mức rủi ro chấp nhận được. Operating point 70% coverage có risk thấp hơn; lựa chọn phụ thuộc utility và năng lực xử lý phần bị abstain.

</details>

## 17. Tài liệu tham khảo

- [What Uncertainties Do We Need in Bayesian Deep Learning for Computer Vision?](https://arxiv.org/abs/1703.04977): phân biệt aleatoric và epistemic uncertainty, heteroscedastic likelihood.
- [Simple and Scalable Predictive Uncertainty Estimation using Deep Ensembles](https://arxiv.org/abs/1612.01474): deep ensembles cho predictive uncertainty.
- [Dropout as a Bayesian Approximation: Representing Model Uncertainty in Deep Learning](https://arxiv.org/abs/1506.02142): MC dropout và xấp xỉ Bayesian.
- [A Tutorial on Uncertainty Quantification in Deep Learning](https://arxiv.org/abs/2207.09048): tổng quan uncertainty quantification.
- [On Calibration of Modern Neural Networks](https://arxiv.org/abs/1706.04599): calibration và temperature scaling.
- [A Tutorial on Conformal Prediction](https://arxiv.org/abs/0706.3188): nền tảng prediction sets/intervals và coverage.
- [PyTorch Documentation](https://pytorch.org/docs/stable/index.html): neural networks, autograd và likelihood implementation.

## Tổng kết

Aleatoric uncertainty phản ánh noise hoặc ambiguity trong dữ liệu; epistemic uncertainty phản ánh điều mô hình chưa biết về quan hệ dự đoán. Heteroscedastic likelihood có thể mô hình hóa variance phụ thuộc input, trong khi deep ensembles, MC dropout và Bayesian approximations cung cấp tín hiệu về độ bất đồng giữa các giả thuyết mô hình.

Trong regression, predictive variance có thể được phân rã thành kỳ vọng aleatoric variance và variance giữa model means. Trong classification, predictive entropy và mutual information giúp phân tích uncertainty nội tại với disagreement, nhưng chỉ là decomposition theo approximation đã chọn. Cần đánh giá calibration, interval coverage, subgroup performance và OOD behavior trên dữ liệu độc lập. Cuối cùng, uncertainty chỉ có giá trị vận hành khi gắn với quyết định rõ ràng như dự đoán, yêu cầu thêm dữ liệu, abstain hoặc chuyển cho người kiểm tra.

