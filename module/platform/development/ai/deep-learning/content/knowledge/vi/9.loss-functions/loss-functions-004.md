# Label smoothing và cách tác động đến xác suất dự đoán

> **Chương:** Hàm mất mát  
> **Mô-đun:** AI_DEEP_LEARNING

Trong phân loại bằng mạng nơ-ron, nhãn thường được biểu diễn theo kiểu *one-hot*: lớp đúng nhận xác suất mục tiêu bằng 1, mọi lớp còn lại bằng 0. Khi tối ưu **cross-entropy** với nhãn như vậy, mô hình có động lực liên tục đẩy logit của lớp đúng lên cao so với các lớp khác. Một mô hình có thể đạt accuracy tốt nhưng vẫn đưa ra những dự đoán với độ tự tin quá lớn, kể cả khi dự đoán sai.

**Label smoothing** thay nhãn one-hot cứng bằng một **phân phối nhãn mục tiêu mềm**. Nó là kỹ thuật regularization đơn giản, thường được dùng trong phân loại ảnh và một số tác vụ văn bản, âm thanh hoặc dự đoán theo token. Tuy nhiên, smoothing **không tự bảo đảm xác suất được hiệu chỉnh tốt**, không sửa được mọi loại nhiễu nhãn, và có thể gây hại nếu mức smoothing hoặc ngữ cảnh bài toán không phù hợp.

Trong mô-đun **AI_DEEP_LEARNING**, khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, ta cần hiểu label smoothing như một **lựa chọn về mục tiêu tối ưu**. Hãy đánh giá lựa chọn đó bằng số liệu thực nghiệm, cùng điều kiện dữ liệu và kiến trúc, thay vì mặc định nó luôn nâng chất lượng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xây dựng phân phối mục tiêu label smoothing từ nhãn one-hot, số lớp và hệ số smoothing.
2. Phân biệt **softmax**, **cross-entropy**, **label smoothing** và **temperature scaling**.
3. Giải thích qua gradient vì sao smoothing có thể làm giảm động lực tạo các dự đoán quá sắc nét.
4. Dùng `torch.nn.CrossEntropyLoss(label_smoothing=...)` và kiểm chứng bằng công thức tính tay.
5. Phân tích tác động đối với confidence, accuracy, NLL, Brier score, ECE và các trường hợp khó.
6. Thiết kế một thí nghiệm so sánh nhãn cứng và label smoothing mà không làm rò rỉ tập test.

## 1. Bài toán gốc: xác suất dự đoán từ logits

Giả sử mạng nơ-ron nhận một mẫu đầu vào `x` và trả về vector logits:

$$
\mathbf z=(z_1,z_2,\ldots,z_K),
$$

trong đó `K` là số lớp loại trừ lẫn nhau và `z_k` là một điểm số **chưa được chuẩn hóa** cho lớp `k`. Softmax biến logits thành phân phối xác suất mô hình:

$$
p_k=\frac{e^{z_k}}{\sum_{j=1}^{K} e^{z_j}},
\qquad \sum_{k=1}^{K}p_k=1.
$$

Giả sử mẫu thuộc lớp `c`. Mục tiêu one-hot là:

$$
y_k=
\begin{cases}
1,&k=c,\\
0,&k\ne c.
\end{cases}
$$

Cross-entropy với nhãn cứng là:

$$
\mathcal L_{\mathrm{hard}}
=-\sum_{k=1}^{K}y_k\log p_k
=-\log p_c.
$$

Loss nhỏ khi mô hình cho xác suất cao ở lớp đúng. Chẳng hạn với mẫu lớp 0, hai mô hình dự đoán `[0.70,0.20,0.10]` và `[0.99,0.005,0.005]` đều đúng theo `argmax`, nhưng mô hình thứ hai có cross-entropy thấp hơn đối với mẫu này.

Điểm cần nhớ:

- **Logits** là điểm số chưa chuẩn hóa.
- **Softmax** tạo ra xác suất mô hình `p`.
- **Cross-entropy** so sánh `p` với phân phối mục tiêu `y`.
- **Label smoothing** thay đổi **mục tiêu huấn luyện**; nó không phải phép biến đổi softmax mới.

**Độ tự tin** (confidence) thường được định nghĩa là $\max_k p_k$. Một xác suất softmax bằng 0,99 không tự chứng minh rằng mô hình sẽ đúng 99% số lần trên các trường hợp tương tự. Muốn đánh giá diễn giải đó, cần kiểm tra **calibration** trên dữ liệu phù hợp.

## 2. Label smoothing thay đổi nhãn như thế nào?

### 2.1. Công thức chuẩn trộn với phân phối đều

Với số lớp $K\ge2$ và hệ số $0\le\varepsilon\le1$, đặt `u_k=1/K`. Label smoothing phổ biến định nghĩa:

$$
\boxed{
q_k=(1-\varepsilon)y_k+\frac{\varepsilon}{K}
}
$$

hay, nếu lớp đúng là `c`:

$$
q_c=1-\varepsilon+\frac{\varepsilon}{K},
\qquad
q_{k\ne c}=\frac{\varepsilon}{K}.
$$

Trong đó:

- `y` là nhãn one-hot gốc.
- `q` là phân phối **mục tiêu dùng trong loss sau smoothing**.
- $\varepsilon=0$ cho lại nhãn cứng.
- $\varepsilon=1$ cho mục tiêu đều `1/K`, không còn phân biệt lớp đúng.

Lưu ý `q` **không phải** xác suất dự đoán `p` của mô hình. Nó là mục tiêu mà optimizer được khuyến khích tiến gần tới.

Ví dụ có **4 lớp**, mẫu thuộc lớp 2 (chỉ số bắt đầu từ 0) và $\varepsilon=0.2$:

| Lớp | One-hot `y_k` | Nhãn sau smoothing `q_k` |
| --- | ---: | ---: |
| Lớp 0 | 0 | 0,05 |
| Lớp 1 | 0 | 0,05 |
| **Lớp 2 (đúng)** | **1** | **0,85** |
| Lớp 3 | 0 | 0,05 |
| **Tổng** | **1** | **1** |

Sở dĩ lớp đúng còn 0,85 là `1-0.2+0.2/4=0.85`; mỗi lớp còn lại nhận `0.2/4=0.05`. Cả bốn số cộng thành 1.

### 2.2. Hai quy ước smoothing dễ bị nhầm

Một số tài liệu/code tự viết lại phân phối mềm theo cách **chỉ chia phần smoothing cho những lớp sai**:

$$
q'_c=1-\varepsilon,\qquad
q'_{k\ne c}=\frac{\varepsilon}{K-1}.
$$

**Đây là quy ước khác** với trộn vào uniform trên toàn bộ `K` lớp. Cả hai đều hợp lệ nếu được xác định rõ; cùng giá trị ký hiệu $\varepsilon$ không cho ra cùng phân phối.

Với `K=4` và $\varepsilon=0.2$:

| Quy ước | Lớp đúng | Mỗi lớp sai |
| --- | ---: | ---: |
| Trộn đều trên **mọi** lớp (PyTorch `CrossEntropyLoss`) | 0,85 | 0,05 |
| Chia chỉ vào **3 lớp sai** | 0,80 | Khoảng 0,0667 |

Khi đọc bài báo hoặc dùng framework khác, phải kiểm tra **định nghĩa** của $\varepsilon$ trước khi so sánh kết quả. Với `K=2`, chênh lệch giữa hai quy ước đặc biệt dễ ảnh hưởng cách diễn giải cường độ smoothing.

### 2.3. Hệ số nhỏ hay lớn có ý nghĩa gì?

Theo quy ước trộn đều:

| $\varepsilon$ | Mục tiêu lớp đúng, với `K=4` | Mục tiêu lớp sai |
| ---: | ---: | ---: |
| 0 | 1,00 | 0 |
| 0,05 | 0,9625 | 0,0125 |
| 0,10 | 0,925 | 0,025 |
| 0,20 | 0,85 | 0,05 |
| 0,50 | 0,625 | 0,125 |
| 1,00 | 0,25 | 0,25 |

Hệ số tăng làm phân phối mục tiêu **bớt tập trung vào lớp được gán nhãn**. Nhưng chọn $\varepsilon=0.1$ theo thói quen có thể không phù hợp với mọi tập dữ liệu: tác động còn phụ thuộc số lớp, độ khó, nhiễu nhãn, mất cân bằng và kiến trúc.

## 3. Label smoothing thay đổi cross-entropy ra sao?

Thay `y` bằng `q` trong cross-entropy:

$$
\mathcal L_{\mathrm{LS}}
=-\sum_{k=1}^{K} q_k\log p_k.
$$

Thế công thức smoothing vào:

$$
\begin{aligned}
\mathcal L_{\mathrm{LS}}
&=-(1-\varepsilon)\log p_c
-\frac{\varepsilon}{K}\sum_{k=1}^{K}\log p_k\\
&=(1-\varepsilon)\mathcal L_{\mathrm{hard}}
+\varepsilon\,\mathcal H(\mathbf u,\mathbf p),
\end{aligned}
$$

trong đó $\mathbf u$ là phân phối đều và $\mathcal H(\mathbf u,\mathbf p)$ là cross-entropy từ uniform đến dự đoán.

Hệ quả: loss không chỉ khuyến khích tăng `p_c` mà còn phạt việc để xác suất của một số lớp khác **tiệm cận 0** quá mạnh. Đây là một cách regularize phân phối dự đoán.

### 3.1. Cực tiểu của loss cho một mục tiêu cố định

Với một mẫu riêng lẻ, giả sử mô hình có thể chọn bất kỳ phân phối `p` nào, ta có:

$$
\mathcal H(q,p)=H(q)+D_{\mathrm{KL}}(q\Vert p).
$$

Vì KL divergence không âm, $\mathcal H(q,p)$ nhỏ nhất khi `p=q`. Nếu `q` không còn one-hot, **giá trị loss nhỏ nhất không bằng 0** mà bằng entropy `H(q)`.

Điều này rất quan trọng khi xem log huấn luyện:

- Mô hình dùng label smoothing có thể không đạt train loss gần 0 ngay cả khi dự đoán lớp đều đúng.
- Không so trực tiếp **train loss có smoothing** với **train loss nhãn cứng** như thể chúng là cùng một hàm mục tiêu.
- Không hiểu “loss cao hơn” là “mô hình kém hơn” nếu hai lần chạy dùng hai định nghĩa loss khác nhau.

Trong tập dữ liệu thực, nhiều nhãn, regularization khác và giới hạn của mô hình sẽ khiến dự đoán không nhất thiết bằng đúng `q` của từng mẫu. **`q_c=0.85` không phải trần cứng**: mô hình vẫn có thể dự đoán `p_c>0.85`.

### 3.2. Trường hợp nhiều mẫu cùng đặc trưng

Giả sử xác suất lớp thực sự có điều kiện theo đầu vào là $r_k=P(Y=k\mid X=x)$. Khi lấy kỳ vọng mục tiêu smoothing và tối ưu cross-entropy lý tưởng, nghiệm mục tiêu là:

$$
p_k^*(x)=(1-\varepsilon)r_k(x)+\frac{\varepsilon}{K}.
$$

Điều này cho thấy label smoothing có xu hướng kéo **phân phối dự đoán tối ưu lý tưởng** về phân phối đều. Sự dịch chuyển có thể giúp tránh quá tự tin nhưng cũng có thể làm xác suất khác xác suất lớp thực `r`. Vì thế **calibration có thể tốt hơn hoặc xấu đi**, tùy dữ liệu và mức regularization.

## 4. Phân tích gradient: tại sao logit bớt cực đoan?

Với softmax cộng cross-entropy, đạo hàm theo logit `z_j` của một mẫu:

$$
\frac{\partial\mathcal L_{\mathrm{LS}}}{\partial z_j}
=p_j-q_j.
$$

So với nhãn cứng:

$$
\frac{\partial\mathcal L_{\mathrm{hard}}}{\partial z_j}
=p_j-y_j.
$$

Đây là **gradient loss của một mẫu, chưa có class weight và chưa chia trung bình batch**. Gradient theo tham số mạng còn phải tiếp tục nhân qua đạo hàm của logits theo tham số.

Với mẫu thuộc lớp `c`, gradient của logit lớp đúng:

$$
\frac{\partial\mathcal L_{\mathrm{LS}}}{\partial z_c}
=p_c-\left(1-\varepsilon+\frac{\varepsilon}{K}\right).
$$

Khi `p_c` thấp hơn mục tiêu mềm, gradient âm làm bước gradient descent có xu hướng tăng logit lớp đúng. Khi `p_c` đã **cao hơn** mục tiêu mềm, gradient đổi sang dương, tạo xu hướng kéo logit này xuống. Với lớp sai:

$$
\frac{\partial\mathcal L_{\mathrm{LS}}}{\partial z_{k\ne c}}
=p_k-\frac{\varepsilon}{K}.
$$

Nếu `p_k` gần 0, gradient âm đẩy logit lớp sai lên. Như vậy smoothing làm **giảm động lực tăng khoảng cách logit tới vô hạn** trong trường hợp phân loại một mẫu đơn giản.

### 4.1. Ví dụ số với ba lớp

Giả sử logits `[2,0,-1]`, nhãn đúng là lớp 0. Softmax gần đúng:

$$
p\approx[0.844,\;0.114,\;0.042].
$$

Với `K=3`, $\varepsilon=0.1$:

$$
q\approx[0.9333,\;0.0333,\;0.0333].
$$

Gradient theo logits:

| Thành phần | Nhãn cứng `p-y` | Smoothing `p-q` |
| --- | ---: | ---: |
| Lớp 0 | -0,156 | -0,089 |
| Lớp 1 | 0,114 | 0,081 |
| Lớp 2 | 0,042 | 0,009 |

Ở điểm đang xét, smoothing vẫn muốn tăng xác suất lớp đúng nhưng yếu hơn so với nhãn cứng. Nếu dự đoán lớp đúng đã rất gần 1, hướng gradient có thể đảo lại để giảm tính cực đoan.

**Không suy rộng** từ gradient logit của một mẫu thành khẳng định mọi trọng số đều có norm gradient nhỏ hơn. Mạng thực có nhiều mẫu, nhiều tầng, các gradient có thể cộng hoặc triệt tiêu nhau và optimizer có trạng thái riêng.

## 5. Thực hành PyTorch: cấu hình và tính loss

### 5.1. Cách dùng API cho phân loại nhiều lớp

Với đầu vào `logits` shape `[B,K]` và nhãn chỉ số lớp `targets` shape `[B]`:

```python
import torch
import torch.nn.functional as F

logits = torch.tensor([
    [2.0, 0.0, -1.0],
    [0.2, -0.1, 1.5],
], dtype=torch.float32)               # [B=2, K=3]
targets = torch.tensor([0, 2], dtype=torch.long)  # [B]

hard_loss = F.cross_entropy(
    logits, targets, label_smoothing=0.0
)
smooth_loss = F.cross_entropy(
    logits, targets, label_smoothing=0.1
)

print("hard CE:", hard_loss.item())
print("label-smoothed CE:", smooth_loss.item())
```

Điểm cần nhớ:

- Truyền **logits thô** cho `F.cross_entropy` hoặc `nn.CrossEntropyLoss`; PyTorch đã kết hợp `log_softmax` và NLL theo cách ổn định số học.
- `targets` kiểu `long` chứa chỉ số từ 0 đến `K-1`.
- Trong trường hợp đơn giản này, đặt `label_smoothing=0.1` là dùng quy ước trộn nhãn one-hot với uniform trên **tất cả K lớp**.
- Không gọi `softmax` rồi truyền kết quả đó vào `F.cross_entropy` như logits: phép biến đổi bị thực hiện thêm một lần sẽ làm objective sai.

### 5.2. Kiểm tra bằng công thức làm mềm nhãn thủ công

```python
K = logits.shape[1]
eps = 0.1

one_hot = F.one_hot(targets, num_classes=K).to(logits.dtype)
soft_targets = (1.0 - eps) * one_hot + eps / K

manual_per_sample = -(
    soft_targets * F.log_softmax(logits, dim=1)
).sum(dim=1)
manual_loss = manual_per_sample.mean()

api_loss = F.cross_entropy(
    logits, targets, label_smoothing=eps
)

assert torch.allclose(manual_loss, api_loss, atol=1e-6)
print("soft targets:", soft_targets)
print("manual loss:", manual_loss.item())
```

Ví dụ trên dùng phân loại **nhiều lớp loại trừ nhau**, không có class weights hay ignore index. Với loss được gán trọng số và mask, công thức tổng hợp/reduction phải được kiểm tra riêng; so sánh với công thức đơn giản ở đây có thể không còn đúng.

### 5.3. Xác minh gradient bằng autograd

```python
z = torch.tensor([[2.0, 0.0, -1.0]], requires_grad=True)
y = torch.tensor([0])
eps = 0.1

loss = F.cross_entropy(z, y, label_smoothing=eps)
loss.backward()

with torch.no_grad():
    p = z.softmax(dim=1)
    q = (1 - eps) * F.one_hot(y, 3).float() + eps / 3
    expected_grad = p - q

print("p:", p)
print("q:", q)
print("gradient autograd:", z.grad)
print("gradient công thức:", expected_grad)
assert torch.allclose(z.grad, expected_grad, atol=1e-6)
```

Ở đây batch chỉ có một mẫu và loss được lấy trung bình nên gradient đúng bằng `p-q`. Với batch có `B` mẫu và `reduction="mean"` thông thường, gradient theo từng logit còn có hệ số `1/B`; với các trọng số lớp, gradient thay đổi theo định nghĩa loss.

### 5.4. Đặt hệ số trong cấu hình thí nghiệm

Ví dụ:

```yaml
experiment:
  name: image_classification_ls_010
  seed: 42
model:
  name: small_cnn
training:
  optimizer: adamw
  learning_rate: 0.001
  batch_size: 64
  epochs: 30
  label_smoothing: 0.10
evaluation:
  primary_metric: accuracy
  calibration_bins: 15
```

Trong vòng train:

```python
eps = float(cfg["training"]["label_smoothing"])
criterion = torch.nn.CrossEntropyLoss(
    label_smoothing=eps
)

for images, labels in train_loader:
    optimizer.zero_grad(set_to_none=True)
    logits = model(images)
    loss = criterion(logits, labels)
    loss.backward()
    optimizer.step()
```

Trích đoạn vòng train giả định `cfg`, `train_loader`, `model` và `optimizer` đã được chuẩn bị và đưa tensor lên đúng thiết bị. Khi triển khai đầy đủ cần quản lý `model.train()`, chuẩn hóa đầu vào, validation, checkpoint và thống kê số mẫu phù hợp. **Tập validation/test vẫn giữ nhãn gốc** để tính metric trên mục tiêu thực.

## 6. Tác động đến xác suất dự đoán và độ tin cậy

### 6.1. Confidence thay đổi như thế nào?

Label smoothing thay đổi mục tiêu huấn luyện, vì vậy thường có xu hướng **giảm độ sắc nét của phân phối softmax** trong những điều kiện nhất định. Trong thực nghiệm, có thể thấy:

- Một số dự đoán từng có $p_{\max}$ rất gần 1 trở nên bớt cực đoan.
- Logit margin giữa lớp đứng đầu và lớp kế tiếp có thể giảm.
- Accuracy có thể giữ nguyên, tăng hoặc giảm.
- Negative log-likelihood (NLL), Brier score và calibration có thể thay đổi theo những hướng khác nhau.

Không có quy tắc $p_{\max}=q_c$ cho mọi mẫu: `q` chỉ là mục tiêu huấn luyện và khả năng biểu diễn của mô hình có thể khiến dự đoán nằm ở nhiều mức khác nhau. Đặc biệt, mô hình có thể **vẫn quá tự tin trên đầu vào ngoài phân phối (OOD)**.

### 6.2. Phân biệt confidence và calibration

**Confidence** trả lời “mô hình tự tin tới mức nào ở dự đoán này?”. **Calibration** trả lời “trên một tập các dự đoán có confidence gần nhau, tỷ lệ đúng thực tế có khớp với confidence không?”.

Ví dụ giả định: Trong 100 dự đoán được mô hình gán confidence xấp xỉ 0,8, nếu có 80 dự đoán đúng thì nhóm đó gần được hiệu chỉnh; nếu chỉ 55 dự đoán đúng thì mô hình **quá tự tin** ở nhóm này; nếu 95 đúng thì mô hình **thiếu tự tin**.

Label smoothing có thể cải thiện calibration của mô hình vốn quá tự tin, nhưng cũng có thể kéo dự đoán của mô hình đã được hiệu chỉnh tốt về phía **thiếu tự tin**. Vì vậy không nên báo cáo “label smoothing giúp calibration” mà không đo.

### 6.3. Những chỉ số cần so sánh

| Chỉ số | Đo điều gì? | Điểm cần chú ý |
| --- | --- | --- |
| **Accuracy / top-k accuracy** | Tỷ lệ dự đoán đúng | Không trực tiếp phản ánh confidence |
| **NLL trên nhãn cứng** | Phạt xác suất thấp đặt vào nhãn đúng | Dùng cùng định nghĩa ở mọi run; nhạy với dự đoán sai rất tự tin |
| **Brier score** | Sai số bình phương giữa vector xác suất và one-hot nhãn thật | Multi-class thường là tổng bình phương qua các lớp rồi trung bình |
| **ECE** | Chênh lệch giữa confidence và accuracy trung bình theo các bin | Phụ thuộc số/cách chia bin và cỡ mẫu; có thể che lệch theo nhóm |
| **Reliability diagram** | Quan hệ trực quan giữa confidence và accuracy | Cần số lượng mẫu đủ trong từng bin |
| **Entropy dự đoán** | Mức phân tán của `p` | Entropy lớn hơn không đồng nghĩa calibration tốt hơn |
| **PR-AUC, recall lớp hiếm** | Chất lượng nhận diện lớp hiếm | Quan trọng khi mất cân bằng; kết hợp với accuracy/calibration |

Với `N` mẫu, Brier score nhiều lớp thường được viết:

$$
\mathrm{Brier}
=\frac1N\sum_{i=1}^{N}\sum_{k=1}^{K}
\big(p_{ik}-\mathbf1[y_i=k]\big)^2.
$$

Chỉ số này khác với train loss đã được smoothing: **khi đánh giá dự đoán xác suất, nên so với nhãn kiểm thử gốc** theo giao thức thống nhất.

Một dạng Expected Calibration Error dùng các bin `B_m`:

$$
\mathrm{ECE}
=\sum_{m=1}^{M}\frac{|B_m|}{N}
\left|\operatorname{acc}(B_m)
-\operatorname{conf}(B_m)\right|.
$$

Đây là phép đo **top-label calibration** khi `conf` là xác suất lớp dự đoán. ECE không đo mọi sai lệch xác suất theo từng lớp, có thể có độ lệch ước lượng và không thay thế việc quan sát toàn bộ reliability diagram.

### 6.4. Ví dụ tính ECE để so sánh các run

```python
import torch
import torch.nn.functional as F


@torch.no_grad()
def classification_summary(logits, labels, n_bins=15):
    if logits.ndim != 2 or labels.ndim != 1:
        raise ValueError("Yêu cầu logits [N,K] và labels [N]")
    if logits.shape[0] != labels.shape[0] or labels.numel() == 0:
        raise ValueError("Số mẫu không hợp lệ")
    if n_bins <= 0:
        raise ValueError("n_bins phải dương")

    probs = F.softmax(logits.float(), dim=1)
    confidence, pred = probs.max(dim=1)
    correct = pred.eq(labels)
    accuracy = correct.float().mean().item()
    nll = F.cross_entropy(logits.float(), labels).item()

    one_hot = F.one_hot(labels, logits.shape[1]).to(probs)
    brier = (probs - one_hot).square().sum(dim=1).mean().item()

    # Bin 0: [0, 1/M), bin cuối bao gồm confidence = 1.
    bin_id = (confidence * n_bins).long().clamp(max=n_bins - 1)
    ece = 0.0
    for i in range(n_bins):
        mask = bin_id.eq(i)
        if mask.any():
            mean_conf = confidence[mask].mean().item()
            mean_acc = correct[mask].float().mean().item()
            ece += mask.float().mean().item() * abs(mean_acc - mean_conf)

    return {
        "accuracy": accuracy,
        "nll_hard_labels": nll,
        "brier": brier,
        "ece": ece,
        "mean_confidence": confidence.mean().item(),
    }
```

Hàm này giả định một tập phân loại nhiều lớp có **logits và nhãn chỉ số lớp hợp lệ**, không chứa mục tiêu `ignore_index` và không lặp mẫu do sampler phân tán. Để so sánh giữa hai mô hình, dùng **cùng tập và quy ước chia bin**. Với tập nhỏ hoặc bin ít mẫu, không diễn giải ECE như một giá trị chắc chắn tuyệt đối; có thể báo cáo biểu đồ và khoảng tin cậy bằng bootstrap theo đơn vị mẫu độc lập phù hợp.

## 7. Label smoothing khác gì temperature scaling?

Cả hai có thể khiến phân phối xác suất bớt sắc nét, nhưng mục đích và nơi tác động khác nhau:

| Kỹ thuật | Áp dụng khi nào? | Thay đổi gì? | Dữ liệu dùng để chọn? |
| --- | --- | --- | --- |
| **Label smoothing** | Trong **huấn luyện** | Thay phân phối mục tiêu `y` thành `q` trong loss | Chọn $\varepsilon$ trên validation |
| **Temperature scaling** | Thường **sau huấn luyện** | Biến logits `z` thành `z/T` trước softmax | Fit `T>0` trên calibration/validation độc lập |
| **Distillation** | Trong huấn luyện student | Dùng phân phối của teacher, thường có temperature | Chọn cấu hình trên validation |
| **Mixup** | Trong huấn luyện | Trộn đầu vào và mục tiêu của nhiều mẫu | Chọn cách trộn/hệ số trên validation |

Với temperature scaling:

$$
p_k(T)=\frac{\exp(z_k/T)}{\sum_j\exp(z_j/T)}.
$$

Nếu `T>1`, phân phối mềm hơn; nếu `0<T<1`, sắc nét hơn. Với **một temperature dương dùng chung**, thứ tự các logits không đổi nên argmax và accuracy top-1 không đổi (nếu không có quy tắc quyết định phụ thuộc ngưỡng); NLL, confidence và calibration có thể thay đổi.

Label smoothing **có thể thay đổi chính trọng số mô hình và ranh giới quyết định**, nên accuracy sau train cũng có thể thay đổi. Temperature scaling trên một model cố định không huấn luyện lại ranh giới đó.

**Lưu ý chống rò rỉ:** nếu thử nhiều $\varepsilon$ hoặc fit temperature, dùng train/validation (hoặc một tập calibration riêng). Tập test cuối chỉ dùng sau khi đã chốt cấu hình; không điều chỉnh tiếp $\varepsilon$ hay `T` dựa vào test.

## 8. Khi nào nên thử và khi nào phải thận trọng?

### 8.1. Những trường hợp có thể hữu ích

- **Phân loại nhiều lớp với nhãn khá tin cậy:** giảm xu hướng cực kỳ chắc chắn vào nhãn one-hot và có thể tăng khả năng khái quát hóa.
- **Mô hình lớn dễ quá khớp:** thêm một dạng regularization tương đối đơn giản để so sánh với baseline.
- **Dữ liệu có sự nhập nhằng nhãn nhất định:** mục tiêu mềm có thể giảm việc tối ưu quá mạnh về một lớp; nhưng cần đánh giá riêng vấn đề nhãn sai.
- **Phân loại ảnh, đoạn âm thanh, tài liệu hoặc token:** có thể áp dụng khi mục tiêu lớp được định nghĩa rõ ràng và có mask phù hợp.

Ví dụ, trong phân loại ảnh lỗi bề mặt, một số ảnh vùng biên có thể khó phân loại nhất quán. Smoothing có thể được thử để tránh mô hình học các dự đoán quá sắc nét, nhưng **không thể thay thế quy trình kiểm định nhãn hay bổ sung ảnh ngoài điều kiện chụp ban đầu**.

### 8.2. Các giới hạn quan trọng

| Tình huống | Rủi ro của label smoothing | Điều nên kiểm chứng |
| --- | --- | --- |
| **Lớp hiếm hoặc dữ liệu mất cân bằng** | Uniform prior có thể không phản ánh xác suất lớp thực hoặc chi phí bỏ sót | Recall/precision từng lớp, PR-AUC, confusion matrix |
| **Nhãn sai có hệ thống** | Smoothing không xác định nhãn nào bị gán sai | Rà soát nhãn, nguồn dữ liệu, nhóm lỗi |
| **Đòi hỏi xác suất xác đáng** | Phân phối mềm lý tưởng $(1-\varepsilon)r+\varepsilon u$ có thể lệch `r` | NLL, Brier, calibration theo nhóm |
| **Tác vụ mở hoặc đầu vào ngoài phân phối** | Mô hình vẫn có thể tự tin trên lớp chưa gặp | OOD test, kiểm tra khả năng từ chối |
| **Mục tiêu nhiều nhãn độc lập** | Công thức categorical uniform không áp dụng nguyên dạng | Chọn loss và smoothing theo semantics multi-label |
| **Phân đoạn ảnh có ignore mask** | Pad pixel hoặc nhãn ignore có thể đi vào loss sai | Kiểm tra `ignore_index` và số pixel hợp lệ |
| **Huấn luyện với distillation/Mixup** | Mục tiêu vốn đã mềm; thêm smoothing có thể làm mềm quá mức | Ablation từng thành phần và tổ hợp |

Label smoothing thường sử dụng cùng $\varepsilon$ cho mọi mẫu. Nó **không biết** mẫu nào bị sai nhãn, mẫu nào khó thực sự, và không phân biệt hai lớp dễ bị nhầm với hai lớp hoàn toàn khác nhau. Nếu cần phân phối mục tiêu mang ý nghĩa cấu trúc, có thể nghiên cứu prior theo lớp, nhãn mềm từ chuyên gia hoặc distillation, nhưng phải ghi rõ giả định và tránh rò rỉ thông tin.

### 8.3. Class weights và chi phí lỗi

Trong bài toán phân loại mất cân bằng, một số pipeline dùng `CrossEntropyLoss(weight=class_weights)`. Khi thêm smoothing, các hạng đóng góp từ những lớp sai **cũng có xác suất mục tiêu dương**, vì vậy class weights có thể ảnh hưởng các thành phần mà trước đó bằng 0; công thức gradient đơn giản `p-q` không còn đúng nguyên dạng.

Không nên mặc định việc kết hợp **oversampling + class weights + label smoothing** sẽ cải thiện lớp hiếm. Phải định nghĩa rõ metric mục tiêu, kiểm tra sự thay đổi effective training objective, kiểm thử từng yếu tố và quan sát cả false positive lẫn false negative.

## 9. Các biến thể theo cấu trúc bài toán

### 9.1. Phân loại nhiều lớp trên ảnh

Với `logits` shape `[N,K]` và `target` shape `[N]`:

```python
loss = F.cross_entropy(logits, target, label_smoothing=0.1)
```

Đây là trường hợp API đơn giản nhất. Đầu ra của model là logits, target là chỉ số lớp; softmax chỉ dùng khi cần đọc/xuất xác suất hoặc đánh giá calibration.

### 9.2. Phân đoạn ảnh

Với segmentation nhiều lớp có logits `[N,K,H,W]` và nhãn `[N,H,W]`, có thể dùng smoothing trên các pixel hợp lệ:

```python
criterion = torch.nn.CrossEntropyLoss(
    ignore_index=255,
    label_smoothing=0.05,
)
loss = criterion(seg_logits, seg_targets)
```

Ở đây `seg_logits` và `seg_targets` phải có shape phù hợp, giá trị nhãn 255 được dành riêng cho pixel cần bỏ qua. Kiểm tra trường hợp **toàn bộ pixel bị ignore** trước khi tính trung bình loss. Khi đánh giá mIoU/Dice hoặc pixel accuracy, vẫn so nhãn gốc và mask đánh giá phù hợp.

### 9.3. Phân loại từng token trong văn bản

Với logits từ Transformer có shape `[B,L,K]` và target `[B,L]`, có thể đưa chiều lớp về vị trí thứ hai:

```python
# token_logits: [B, L, K]
# token_labels: [B, L], giá trị -100 tại padding cần bỏ qua
loss = F.cross_entropy(
    token_logits.transpose(1, 2),  # [B, K, L]
    token_labels,
    ignore_index=-100,
    label_smoothing=0.1,
)
```

Smoothing được áp dụng cho những vị trí có nhãn hợp lệ; nó không thay thế cơ chế **attention mask** cần thiết cho mô hình. Nếu tính loss theo token, số token hợp lệ của mỗi batch có thể thay đổi; cần nhất quán cách chuẩn hóa loss khi dùng batch biến độ dài và gradient accumulation.

### 9.4. Phân loại nhị phân và nhiều nhãn

Với **một logit** và `BCEWithLogitsLoss`, nhãn mục tiêu có dạng scalar `0` hoặc `1`, không phải vector one-hot cho softmax. Nếu muốn làm mềm nhãn nhị phân về 0,5, có thể định nghĩa rõ:

$$
q=(1-\varepsilon)y+\frac{\varepsilon}{2}.
$$

Ví dụ:

```python
# binary_logits, binary_targets cùng shape [B] (hoặc [B, 1]).
# binary_targets là float với giá trị 0 hoặc 1.
eps = 0.1
soft_binary_targets = (
    (1.0 - eps) * binary_targets + eps * 0.5
)
loss = F.binary_cross_entropy_with_logits(
    binary_logits, soft_binary_targets
)
```

**Đây là một định nghĩa smoothing cho bài toán Bernoulli**, chứ `BCEWithLogitsLoss` không có tham số `label_smoothing` giống `CrossEntropyLoss`. Với **multi-label**, mỗi nhãn là một biến Bernoulli riêng và có thể đồng thời đúng; việc làm mềm từng nhãn về 0,5 phải được đánh giá theo semantics riêng. Không ép nhiều nhãn cùng đúng vào softmax categorical chỉ để dùng label smoothing.

### 9.5. Âm thanh, chuỗi thời gian và đồ thị

- **Âm thanh:** phân loại loại âm thanh, người nói hoặc sự kiện có thể là multi-class; bài toán phát hiện nhiều sự kiện đồng thời thường là multi-label. Chọn `CrossEntropyLoss` hay BCE theo **kiểu nhãn**, không chỉ theo miền âm thanh.
- **Chuỗi thời gian:** phân loại trạng thái có thể dùng smoothing; bài toán dự báo giá trị liên tục dùng MAE/MSE/Huber hay loss phân phối thích hợp, không áp dụng công thức nhãn categorical trực tiếp.
- **Đồ thị:** phân loại graph/node/edge nhiều lớp có thể dùng smoothing nếu nhãn loại trừ nhau; phải tôn trọng train/val/test mask và tránh rò rỉ liên kết/nhãn.
- **Sinh văn bản:** có thể dùng smoothing trong dự đoán token, nhưng cần xét `ignore_index`, từ vựng lớn, chỉ số padding và ảnh hưởng của hệ số làm mềm lên entropy đầu ra. Cách áp dụng cũng phải tương thích với mục tiêu huấn luyện và cách lấy mẫu khi suy luận.

## 10. Thiết kế thí nghiệm so sánh có ý nghĩa

Một câu hỏi nghiên cứu thực tế là: **“Với cùng kiến trúc, dữ liệu và ngân sách huấn luyện, label smoothing có giúp mô hình dự đoán tốt và hiệu chỉnh xác suất tốt hơn không?”**

### 10.1. Tập dữ liệu và giả định

**Tình huống giả định:** Một nhóm dùng CNN phân loại ảnh thành 4 loại lỗi bề mặt. Dataset đã có train/validation/test tách theo sản phẩm gốc; các ảnh cùng sản phẩm không xuất hiện qua nhiều split. Nhãn là một trong bốn lớp, và nhóm muốn đánh giá cả accuracy lẫn NLL/Brier/ECE.

Để kiểm tra tác động riêng của smoothing:

1. Giữ nguyên **tập dữ liệu, split, preprocessing, augmentation** hợp lệ.
2. Giữ nguyên **kiến trúc, optimizer, learning-rate schedule, batch size, số epoch hoặc step**, quy tắc chọn checkpoint.
3. Chỉ thay $\varepsilon$ theo danh sách được chốt trước; ví dụ `0`, `0.05`, `0.10`, `0.20`.
4. Dùng nhiều seed nếu có ngân sách; lưu từng run ID, cấu hình và checkpoint.
5. Chọn hệ số dựa trên **validation**, theo tiêu chí đã xác định trước (chẳng hạn validation NLL kèm điều kiện accuracy không suy giảm quá ngưỡng).
6. Sau khi chốt, đánh giá **một lần trên test độc lập**. Báo cáo cả chỉ số chất lượng và hiệu chỉnh, đặc biệt trên các nhóm ảnh khó.

### 10.2. Bảng ghi kết quả

| Run | $\varepsilon$ | Val accuracy | Val NLL (nhãn cứng) | Val Brier | Val ECE | Nhận xét |
| --- | ---: | --- | --- | --- | --- | --- |
| baseline | 0 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | One-hot CE |
| smooth_005 | 0,05 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Smoothing nhẹ |
| smooth_010 | 0,10 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Smoothing vừa |
| smooth_020 | 0,20 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Smoothing mạnh hơn |

Bảng trên là **khuôn thực nghiệm**, không phải kết quả đo. Không điền số liệu giả thành kết quả huấn luyện. Khi có kết quả thật, bổ sung mean/độ lệch chuẩn hoặc khoảng tin cậy giữa các seed; nếu giá trị cải thiện rất nhỏ, tránh khẳng định hiệu quả chắc chắn chỉ từ một lần chạy.

**Cần đặc biệt phân biệt ba loại loss:**

- **Training objective:** nhãn cứng hoặc label smoothing theo cấu hình run.
- **Validation loss để chọn checkpoint:** nên chốt một quy ước trước; nếu muốn so xác suất, dùng **NLL trên nhãn cứng** đồng nhất giữa các run.
- **Test metric:** các chỉ số tính trên nhãn test gốc; không lấy smoothed train loss để so calibration với baseline.

### 10.3. Phân tích theo ngưỡng và theo lớp

Nếu mô hình đưa ra cảnh báo khi $p_{\max}<\tau$ hoặc dùng ngưỡng cho một lớp quan trọng, smoothing có thể làm thay đổi tỷ lệ mẫu vượt ngưỡng **ngay cả khi argmax giữ nguyên**. Vì vậy cần đo:

- Số mẫu phải chuyển kiểm tra thủ công tại ngưỡng đã chọn.
- Độ chính xác và recall trên phần mẫu được chấp nhận.
- Confusion matrix và sai số từng lớp.
- Độ tự tin ở các dự đoán đúng và sai.
- Độ tin cậy trên nhóm nguồn dữ liệu (thiết bị, môi trường, thời điểm, độ dài chuỗi).

Không dùng cùng một ngưỡng cũ với smoothing rồi kết luận chính sách vận hành tốt/xấu nếu ngưỡng chưa được thiết kế cho mục tiêu so sánh. Có thể báo cáo **cả hiệu năng tại ngưỡng cố định** và **đường đánh đổi theo nhiều ngưỡng**, với bước chọn ngưỡng trên validation.

## 11. Những lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Loss khác kỳ vọng khi tính tay | Nhầm hai quy ước smoothing hoặc quên chia đều cho K | In phân phối `q` và kiểm tra tổng bằng 1 |
| Loss huấn luyện không thể về gần 0 | Entropy mục tiêu mềm `H(q)>0` | Đừng dùng train loss giữa các $\varepsilon$ như cùng một chuẩn |
| Model học kém mạnh | $\varepsilon$ quá cao, đặc biệt với ít lớp | So với baseline và quét hệ số trên validation |
| Báo cáo calibration tốt chỉ vì confidence giảm | Đồng nhất giảm độ tự tin với hiệu chỉnh | Kiểm tra NLL, Brier, ECE và reliability diagram |
| `CrossEntropyLoss` cho kết quả bất thường | Đã `softmax` đầu vào rồi mới truyền cho CE | Truyền logits thô |
| Loss token/pixel sai | Padding hoặc ignore label đi vào loss | Kiểm tra `ignore_index` và mẫu số hợp lệ |
| Test NLL so giữa các run không công bằng | Tính NLL có smoothing ở một run | Tính NLL trên **nhãn cứng** ở mọi run |
| Kết hợp class weight sai mục tiêu | Không xét smoothing làm các lớp sai có target dương | Kiểm tra objective thực sự, làm ablation |
| Nhãn soft bị smoothing lần nữa | Mixup/distillation tạo soft targets, vẫn bật thêm `label_smoothing` không chủ đích | Lưu rõ công thức target cuối cùng và tránh double smoothing |
| Multi-label dùng CE softmax | Nhầm các nhãn độc lập với lớp loại trừ nhau | Dùng BCE hoặc loss phù hợp và định nghĩa smoothing riêng |
| Đặt một confidence threshold cho mọi mô hình | Smoothing đổi phân phối confidence | Chọn/kiểm chứng threshold trên validation |
| Dùng test để chọn $\varepsilon$ | Rò rỉ thông tin đánh giá vào huấn luyện | Chốt config bằng validation, giữ test độc lập |

### 11.1. Checklist trước khi chạy thí nghiệm

```python
def check_multiclass_batch(logits, targets, epsilon):
    assert logits.ndim == 2
    assert targets.ndim == 1
    assert logits.shape[0] == targets.shape[0]
    assert logits.shape[0] > 0
    assert logits.shape[1] >= 2
    assert targets.dtype == torch.long
    assert 0.0 <= epsilon <= 1.0
    assert torch.isfinite(logits).all().item()
    assert ((targets >= 0) & (targets < logits.shape[1])).all().item()

    n_classes = logits.shape[1]
    q = (
        (1.0 - epsilon)
        * F.one_hot(targets, num_classes=n_classes).float()
        + epsilon / n_classes
    )
    assert torch.allclose(
        q.sum(dim=1),
        torch.ones(len(targets), device=q.device, dtype=q.dtype),
    )
```

Checklist kiểm tra tổng xác suất của mỗi nhãn mềm và tạo tensor đối chiếu trên đúng thiết bị/kiểu dữ liệu. Khi triển khai, hãy thống nhất device/dtype và xử lý mask/ignore label theo bài toán. Đây là **kiểm tra hợp đồng đầu vào**, không bảo đảm cấu hình smoothing tối ưu.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tính phân phối smoothing

Một bộ phân loại có `K=5`, nhãn đúng là lớp 3 (đếm từ 0). Dùng quy ước trộn uniform trên mọi lớp với $\varepsilon=0.2$. Hãy tính `q_3`, `q_k` của các lớp khác và kiểm tra tổng bằng 1. Tính lại theo quy ước chỉ chia cho các lớp sai.

### Bài 2 — So sánh gradient

Mẫu thuộc lớp 0 trong bài toán ba lớp. Mô hình dự đoán `p=[0.95,0.03,0.02]`; $\varepsilon=0.1$ theo uniform trên mọi lớp. Hãy tính gradient theo từng logit khi dùng nhãn cứng và khi smoothing. Có thể diễn giải hướng cập nhật logit lớp 0 ra sao?

### Bài 3 — Đọc kết quả thực nghiệm

Giả sử hai run giữ nguyên dataset, kiến trúc và cách đánh giá:

| Run | Accuracy | Mean confidence | ECE | NLL |
| --- | ---: | ---: | ---: | ---: |
| Hard labels | 91% | 0,97 | 0,06 | 0,30 |
| Label smoothing | 91% | 0,90 | 0,03 | 0,27 |

Bạn có thể kết luận điều gì **trong điều kiện đánh giá này**? Có thể nói label smoothing luôn tốt hơn trên tập ngoài phân phối hoặc lớp hiếm không?

### Bài 4 — Tìm lỗi PyTorch

```python
probs = torch.softmax(model(images), dim=1)
loss = F.cross_entropy(probs, labels, label_smoothing=0.1)
```

Hãy sửa code và giải thích vì sao thao tác ban đầu thay đổi objective. Cho biết lúc nào mới nên tính softmax.

### Bài 5 — Mục tiêu nhiều nhãn

Một đoạn âm thanh có thể chứa **đồng thời** tiếng còi và tiếng động cơ. Có nên đưa hai nhãn này vào softmax đa lớp và dùng smoothing categorical mặc định không? Hãy chọn cách biểu diễn mục tiêu phù hợp và giải thích rủi ro nếu làm mềm từng nhãn độc lập quá mạnh.

### Bài 6 — Thiết kế ablation

Bạn được giao kiểm chứng hệ số $\varepsilon\in\{0,0.05,0.1,0.2\}$ cho một CNN. Hãy đề xuất dữ liệu chia tập, tiêu chí chọn checkpoint, cách chọn hệ số, các chỉ số đánh giá và thông tin cần lưu để kết luận có thể tái lập.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Với uniform trên cả 5 lớp, `q_3=1-0.2+0.2/5=0.84`, mỗi lớp sai `0.04`; tổng $0.84+4\cdot0.04=1$. Nếu chỉ chia cho 4 lớp sai, `q'_3=0.8` và mỗi lớp sai `0.05`.

**Bài 2:** Nhãn cứng: `p-y=[-0.05,0.03,0.02]`. Nhãn smoothing: $q\approx[0.9333,0.0333,0.0333]$ và $p-q\approx[0.0167,-0.0033,-0.0133]$. Lớp đúng đang có `p_0>q_0` nên riêng gradient logit của mẫu này có xu hướng giảm logit đó.

**Bài 3:** Hai run bằng accuracy, run smoothing có ECE và NLL thấp hơn trên tập giả định đã đo, gợi ý cải thiện hiệu chỉnh/likelihood ở điều kiện đó. Không thể suy ra tốt hơn trên dữ liệu OOD, lớp hiếm hoặc sau triển khai nếu chưa đo; cần xem sai số thống kê và các nhóm dữ liệu.

**Bài 4:** `logits = model(images)` rồi `loss = F.cross_entropy(logits, labels, label_smoothing=0.1)`. Hàm CE đã xử lý logits bằng log-softmax ổn định. Chỉ gọi `softmax(logits, dim=1)` khi cần xuất xác suất/metric.

**Bài 5:** Đây là bài toán multi-label; mỗi sự kiện có thể là biến Bernoulli độc lập, thường dùng sigmoid/BCE theo từng nhãn. Không dùng softmax loại trừ nhau. Nếu làm mềm target về 0,5 quá mạnh, tín hiệu phân biệt hiện diện/vắng mặt bị yếu đi và calibration/threshold có thể xấu hơn.

**Bài 6:** Giữ split độc lập theo đơn vị dữ liệu gốc, cùng kiến trúc/preprocessing/budget/optimizer; huấn luyện nhiều seed nếu có thể; chọn config theo validation NLL và ràng buộc accuracy; báo cáo accuracy, NLL nhãn cứng, Brier, ECE/reliability diagram, nhóm khó và confidence. Lưu config, code commit, dataset version, split, seed, checkpoint, thư viện và điều kiện đo; test độc lập chỉ dùng cuối.

</details>

## 13. Tài liệu tham khảo

- [PyTorch — CrossEntropyLoss](https://docs.pytorch.org/docs/stable/generated/torch.nn.CrossEntropyLoss.html): loss nhiều lớp, `label_smoothing`, class weights và `ignore_index`.
- [PyTorch — cross_entropy](https://docs.pytorch.org/docs/stable/generated/torch.nn.functional.cross_entropy.html): hàm functional tương ứng.
- [PyTorch — BCEWithLogitsLoss](https://docs.pytorch.org/docs/stable/generated/torch.nn.BCEWithLogitsLoss.html): loss cho target Bernoulli, thường dùng trong phân loại nhị phân/nhiều nhãn.
- Szegedy và cộng sự, *Rethinking the Inception Architecture for Computer Vision* (2016): một công trình nổi tiếng đưa label smoothing vào thiết kế mạng phân loại ảnh.
- Guo và cộng sự, *On Calibration of Modern Neural Networks* (2017): thảo luận bài toán calibration và temperature scaling.

Các đường dẫn API là tài liệu tham khảo; khi triển khai, kiểm tra tương thích với **phiên bản thư viện đang dùng**. Các công thức trong bài sử dụng quy ước label smoothing được ghi rõ ở mục 2; không mặc định mọi framework hay công trình đều dùng cùng quy ước.

## Tổng kết

**Label smoothing thay đổi phân phối nhãn mục tiêu từ one-hot sang một phân phối mềm**, thường là trộn một phần với uniform. Nó khiến gradient cross-entropy theo logit đổi từ `p-y` thành `p-q`, giảm động lực ép xác suất lớp đúng lên gần 1 trong trường hợp mẫu đã được dự đoán quá chắc chắn. Đó là một hình thức regularization của **quá trình huấn luyện**, không phải cam kết rằng xác suất đầu ra sau huấn luyện đã được hiệu chỉnh.

Để quyết định có sử dụng kỹ thuật này, hãy nêu đúng **quy ước smoothing**, chọn $\varepsilon$ bằng validation, giữ test độc lập, và so sánh cùng lúc **accuracy, NLL nhãn cứng, Brier score, ECE, reliability diagram và hiệu năng nhóm dữ liệu quan trọng**. Cách đánh giá đó giúp phân biệt lợi ích khái quát hóa, thay đổi mức tự tin và chất lượng xác suất dự đoán một cách có cơ sở thực nghiệm.
