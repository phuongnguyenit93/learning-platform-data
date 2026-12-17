# Warmup, step decay, cosine decay và giảm learning rate theo validation

## 1. Vì sao learning rate phải thay đổi trong quá trình huấn luyện?

**Learning rate** (tốc độ học, ký hiệu \(\eta\)) quyết định quy mô cập nhật tham số của bộ tối ưu. Nếu tốc độ học quá lớn, mô hình có thể dao động hoặc phân kỳ; nếu quá nhỏ, mô hình có thể cải thiện rất chậm trong giới hạn tài nguyên huấn luyện. Một learning rate duy nhất từ đầu đến cuối không nhất thiết phù hợp với mọi giai đoạn.

Trong chương **Tối ưu hóa** của module **AI_DEEP_LEARNING**, chúng ta cần thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng **kết quả thực nghiệm**. Vì vậy, lựa chọn lịch tốc độ học (*learning rate schedule*) phải đi cùng công thức, quy tắc cập nhật, số bước thực tế, cách đo trên validation và khả năng tái lập.

Với SGD cơ bản:

\[
\boxed{\theta_{t+1}=\theta_t-\eta_t\nabla_\theta\mathcal L_t(\theta_t),}
\]

trong đó \(t\) là chỉ số bước cập nhật, \(\theta_t\) là các tham số và \(\mathcal L_t\) là loss dùng tại bước đó. Một **scheduler** quyết định \(\eta_t\) theo tiến độ huấn luyện hoặc một chỉ số theo dõi.

Với SGD có momentum, Adam hay AdamW, biểu thức cập nhật phức tạp hơn, nhưng learning rate vẫn là hệ số quan trọng điều chỉnh quy mô bước tối ưu. Cùng một lịch learning rate có thể cho kết quả khác nhau với các optimizer; không nên coi scheduler là phần độc lập hoàn toàn với thuật toán tối ưu.

### 1.1. Bốn chiến lược trong bài

| Chiến lược | Ý tưởng | Điều khiển bởi | Tình huống cần cân nhắc |
| --- | --- | --- | --- |
| **Warmup** | Tăng learning rate từ nhỏ lên mức mục tiêu trong giai đoạn đầu | Số bước/epoch đã định | Bắt đầu huấn luyện chưa ổn định, batch lớn, mô hình sâu |
| **Step decay** | Giảm learning rate theo từng mốc rời rạc | Số epoch/bước hoặc các mốc xác định | Có ngân sách huấn luyện và mốc giảm rõ ràng |
| **Cosine decay** | Giảm mượt từ learning rate cao xuống mức sàn theo đường cos | Tiến độ và tổng số bước/epoch | Có ngân sách huấn luyện cố định, muốn lịch trơn |
| **Reduce on plateau** | Giảm learning rate khi validation metric không cải thiện đủ | Kết quả validation thực tế | Khó biết trước khi nào quá trình học chững lại |

**Warmup không đối lập với decay**: có thể dùng **warmup rồi step decay** hoặc **warmup rồi cosine decay**. Reduce-on-plateau là chiến lược phản ứng với tín hiệu đánh giá, thường được xem là một lựa chọn thay thế hoặc thành phần được phối hợp cẩn thận với các lịch định trước.

## 2. Quy ước bước cập nhật, epoch và learning rate

### 2.1. Epoch khác optimizer step

- Một **epoch** là một lượt duyệt tập train theo cách `DataLoader`/sampler được cấu hình.
- Một **minibatch** là nhóm mẫu đưa qua mô hình trong một lượt forward/backward.
- Một **optimizer step** là lần thực sự gọi cập nhật tham số, ví dụ `optimizer.step()`.
- Một **scheduler step** là lần cập nhật trạng thái scheduler. Nó không phải lúc nào cũng tương ứng 1–1 với minibatch hoặc optimizer step.

Với \(N\) mẫu và batch size \(B\), số batch mỗi epoch thường khoảng:

\[
N_{\mathrm{batch}}=
\begin{cases}
\lceil N/B\rceil,&\text{khi giữ batch cuối},\\
\lfloor N/B\rfloor,&\text{khi bỏ batch cuối}.
\end{cases}
\]

Nếu tích lũy gradient qua \(A\) minibatch trước mỗi `optimizer.step()`, số **optimizer step** còn phụ thuộc cách xử lý minibatch dư và cơ chế cập nhật. Khi dùng mixed precision, một bước `GradScaler.step()` có thể bị bỏ qua nếu phát hiện gradient không hữu hạn. **Lịch theo optimizer step phải đếm những lần cập nhật tham số thực sự**, không mặc định đếm mọi batch đã đọc.

### 2.2. Hai cách định nghĩa learning rate theo thời gian

Một hàm toán học như \(\eta(t)\) chỉ đầy đủ khi biết:

1. \(t\) tính bằng **bước optimizer** hay **epoch**?
2. Bước đầu tiên đánh số \(0\) hay \(1\)?
3. Learning rate được đặt **trước** hay **sau** bước cập nhật?
4. Giá trị ở bước cuối có được **dùng để cập nhật tham số** hay chỉ được tạo sau khi huấn luyện đã kết thúc?

Trong các **bảng và hàm thủ công** dưới đây, ta ký hiệu \(t=1,\ldots,T\) là **optimizer update thứ \(t\)** và tính learning rate **trước khi gọi `optimizer.step()`**. Trong ví dụ `torch.optim.lr_scheduler` của PyTorch, ta dùng quy tắc thông dụng là **gọi `optimizer.step()` trước `scheduler.step()`**, trừ khi scheduler có giao diện nhận metric validation.

Quy ước này giúp tránh lỗi **off-by-one**: cùng một công thức nhưng đặt giá trị ở thời điểm khác có thể khiến learning rate cuối cùng chưa bao giờ được sử dụng.

## 3. Warmup: tăng learning rate có kiểm soát

### 3.1. Linear warmup

Cho learning rate ban đầu \(\eta_{\mathrm{start}}\), mức mục tiêu \(\eta_{\mathrm{peak}}\) và \(W\) optimizer updates warmup. Một lịch **tuyến tính** tính cho \(t=1,\ldots,W\):

\[
\boxed{\eta_t
=\eta_{\mathrm{start}}
+(\eta_{\mathrm{peak}}-\eta_{\mathrm{start}})\frac{t}{W}.}
\]

Ở bước \(W\), learning rate bằng \(\eta_{\mathrm{peak}}\). Với quy ước này, learning rate dùng tại update đầu tiên hơi **cao hơn** \(\eta_{\mathrm{start}}\); \(\eta_{\mathrm{start}}\) là giá trị tại mốc \(t=0\), trước update đầu tiên.

Ví dụ, \(\eta_{\mathrm{start}}=0{,}0001\), \(\eta_{\mathrm{peak}}=0{,}001\), \(W=3\):

| Optimizer update \(t\) | Learning rate dùng ở update đó |
| ---: | ---: |
| 1 | 0,0004 |
| 2 | 0,0007 |
| 3 | 0,0010 |

Một biến thể thường gặp bắt đầu chính xác tại learning rate bằng 0 hoặc tại một tỷ lệ rất nhỏ của peak. Cần **nêu rõ quy ước mốc bắt đầu và kết thúc** để hai lịch có thể so sánh được.

### 3.2. Warmup giúp gì, và không giúp gì?

Ở đầu huấn luyện, trọng số mới khởi tạo, gradient có thể nhiễu và các trạng thái momentum/Adam mới được hình thành. Với một số kiến trúc và cấu hình batch, bước cập nhật quá lớn từ đầu có thể khiến huấn luyện bất ổn. Warmup cho phép tăng dần learning rate để hệ thống thích nghi với giai đoạn khởi động.

Tuy nhiên:

- Warmup **không bảo đảm** loại bỏ exploding gradient, NaN hay loss phân kỳ.
- Nếu \(\eta_{\mathrm{peak}}\) quá cao, mô hình vẫn có thể phân kỳ ngay sau warmup.
- Nếu warmup chiếm phần lớn ngân sách của một run ngắn, mô hình có thể **học quá chậm**.
- Mô hình nhỏ hoặc bài toán đơn giản có thể không cần warmup.
- Việc dùng warmup không thay thế cho xử lý dữ liệu, khởi tạo trọng số, gradient clipping hoặc chọn optimizer phù hợp.

Một cách lựa chọn là thử warmup \(0\%\), \(2\%\), \(5\%\) và \(10\%\) tổng số optimizer steps trên **validation**, với cùng mức peak LR và cùng ngân sách cập nhật. Các tỷ lệ này chỉ là **giá trị ứng viên để thí nghiệm**, không phải cấu hình tối ưu phổ quát.

### 3.3. Các biến thể khác

Ngoài linear warmup còn có:

- **Constant warmup:** giữ learning rate nhỏ trong vài bước đầu rồi chuyển sang lịch chính.
- **Exponential warmup:** tăng theo hàm mũ; tốc độ tăng phụ thuộc cách đặt hệ số.
- **Warmup theo epoch:** dễ triển khai nếu mỗi epoch có cấu trúc ổn định, nhưng số optimizer updates warmup thay đổi khi đổi dataset, batch size hoặc gradient accumulation.

Khi báo cáo, ghi số bước warmup thực tế \(W\), mức \(\eta_{\mathrm{start}}\), \(\eta_{\mathrm{peak}}\), loại warmup và cách nối với giai đoạn tiếp theo.

## 4. Step decay và MultiStep decay

### 4.1. Step decay theo chu kỳ

**Step decay** giữ learning rate cố định trong một khoảng rồi nhân với hệ số giảm \(0<\gamma<1\). Nếu \(e=0,1,2,\ldots\) là chỉ số epoch bắt đầu từ 0 và cứ \(S\) epoch giảm một lần:

\[
\boxed{\eta_e=\eta_0\gamma^{\lfloor e/S\rfloor}.}
\]

Ví dụ, \(\eta_0=0{,}1\), \(S=10\), \(\gamma=0{,}1\):

| Epoch dùng LR (đếm từ 1) | Learning rate |
| --- | ---: |
| 1–10 | 0,1 |
| 11–20 | 0,01 |
| 21–30 | 0,001 |
| 31–40 | 0,0001 |

Thay vì cắt giảm cứ \(S\) epoch, **MultiStep decay** giảm tại một tập mốc, ví dụ sau epoch 30 và 60. Một biểu thức với các milestone \(m_k\):

\[
\eta_e=\eta_0\gamma^{\,\#\{k:\ e\geq m_k\}},
\]

trong đó \(e\) là số epoch đã hoàn thành và mốc được định nghĩa theo **thời điểm scheduler được gọi**. Cần phân biệt mốc “sau epoch 30” với “bắt đầu epoch 30”; cách đếm này phụ thuộc lúc gọi scheduler.

### 4.2. Ví dụ PyTorch: `StepLR`

```python
import torch
from torch import nn

model = nn.Linear(16, 2)
optimizer = torch.optim.SGD(model.parameters(), lr=0.1)
scheduler = torch.optim.lr_scheduler.StepLR(
    optimizer,
    step_size=10,
    gamma=0.1,
)

for epoch in range(30):
    # Giả sử đã có train_loader chứa (features, target).
    model.train()
    for features, target in train_loader:
        optimizer.zero_grad(set_to_none=True)
        logits = model(features)
        loss = nn.functional.cross_entropy(logits, target)
        loss.backward()
        optimizer.step()

    # Một lần sau mỗi epoch, không phải sau từng batch.
    scheduler.step()
    print(
        "Epoch", epoch + 1,
        "LR cho epoch tiếp theo:", scheduler.get_last_lr()[0],
    )
```

`train_loader` là đối tượng cần được chuẩn bị trước theo đúng task; ví dụ minh họa vị trí gọi scheduler. Sau khi hoàn thành epoch 10, `scheduler.step()` đưa learning rate từ 0,1 xuống 0,01; giá trị mới được dùng **từ epoch 11**. Nếu chuyển `scheduler.step()` vào trong vòng lặp minibatch, `step_size=10` có nghĩa giảm cứ **10 minibatch** thay vì 10 epoch, thay đổi hoàn toàn lịch.

Một điểm quan trọng: giá trị in **sau** `scheduler.step()` là learning rate chuẩn bị cho bước huấn luyện tiếp theo. Để ghi đúng learning rate thực tế đã dùng ở epoch hiện tại, hãy đọc `optimizer.param_groups[0]["lr"]` **trước khi bắt đầu train epoch đó**.

### 4.3. Khi nào step decay phù hợp?

Ưu điểm: đơn giản, ít tham số, dễ tái lập, hữu ích khi có lịch huấn luyện được chứng thực bởi một baseline hoặc nghiên cứu trước. Nhược điểm: việc giảm đột ngột ở mốc có thể làm đường học thay đổi mạnh, và kết quả nhạy với thời điểm đặt milestone.

Trong một thí nghiệm CNN cho phân loại ảnh, có thể thử hai cấu hình với cùng ngân sách 90 epoch:

- A: giữ LR đến sau epoch 30, giảm \(\times0{,}1\); sau epoch 60 giảm tiếp.
- B: giảm mượt bằng cosine trong 90 epoch.

Đây mới là **thiết kế so sánh**, không phải khẳng định cấu hình nào tốt hơn. Kết luận cần dựa trên validation/test, thời gian hội tụ và độ ổn định qua nhiều seed.

## 5. Cosine decay: giảm learning rate liên tục

### 5.1. Cosine annealing không restart

Cho learning rate cao \(\eta_{\max}\), mức sàn \(\eta_{\min}\), và tiến độ \(p\in[0,1]\). Công thức cosine decay:

\[
\boxed{\eta(p)=\eta_{\min}
+\frac{\eta_{\max}-\eta_{\min}}{2}
\left(1+\cos(\pi p)\right).}
\]

Các điểm chính:

\[
\eta(0)=\eta_{\max},\quad
\eta(1/2)=\frac{\eta_{\max}+\eta_{\min}}{2},\quad
\eta(1)=\eta_{\min}.
\]

Learning rate giảm mượt, ban đầu chậm hơn, nhanh hơn ở giữa và chậm lại gần điểm kết thúc. \(\eta_{\min}\) **không nhất thiết bằng 0**; có thể chọn một mức sàn nhỏ dương để tiếp tục cập nhật.

Nếu giai đoạn cosine bắt đầu **sau warmup** ở update \(W\) và kết thúc ở update \(T\), đặt:

\[
p_t=\frac{t-W}{T-W},\qquad W\leq t\leq T.
\]

Khi đó \(\eta_W=\eta_{\max}\) và \(\eta_T=\eta_{\min}\). Yêu cầu \(T>W\).

### 5.2. Ví dụ warmup + cosine có số cụ thể

Giả sử huấn luyện tổng \(T=12\) optimizer steps, warmup \(W=3\) steps, \(\eta_{\mathrm{start}}=10^{-4}\), \(\eta_{\max}=10^{-3}\) và \(\eta_{\min}=10^{-5}\).

Ta dùng:

\[
\eta_t=
\begin{cases}
\eta_{\mathrm{start}}+
(\eta_{\max}-\eta_{\mathrm{start}})\dfrac{t}{W},
&1\leq t\leq W,\\[6pt]
\eta_{\min}+\dfrac{\eta_{\max}-\eta_{\min}}{2}
\left[1+\cos\left(\pi\dfrac{t-W}{T-W}\right)\right],
&W<t\leq T.
\end{cases}
\]

| Optimizer step \(t\) | Tiến độ cosine \((t-W)/(T-W)\) | Learning rate |
| ---: | ---: | ---: |
| 1 | Chưa bắt đầu | 0,0004000 |
| 2 | Chưa bắt đầu | 0,0007000 |
| 3 | 0 | 0,0010000 |
| 6 | \(1/3\) | 0,0007525 |
| 9 | \(2/3\) | 0,0002575 |
| 12 | 1 | 0,0000100 |

Các giá trị tại steps 6 và 9 tính từ \(\cos(\pi/3)=0{,}5\) và \(\cos(2\pi/3)=-0{,}5\). Đây là lịch **không restart**.

### 5.3. PyTorch: `CosineAnnealingLR`

Lớp `CosineAnnealingLR` hỗ trợ lịch cosine theo số lần **gọi scheduler**, với tham số `T_max` và `eta_min`:

```python
import torch
from torch import nn

model = nn.Linear(8, 2)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
    optimizer,
    T_max=20,
    eta_min=1e-5,
)

# Dữ liệu giả lập nhỏ để minh họa một optimizer update mỗi epoch.
features = torch.randn(32, 8)
targets = torch.randint(0, 2, (32,))
for epoch in range(20):
    lr_used = optimizer.param_groups[0]["lr"]
    optimizer.zero_grad(set_to_none=True)
    logits = model(features)
    loss = nn.functional.cross_entropy(logits, targets)
    loss.backward()
    optimizer.step()
    scheduler.step()   # Một lần sau mỗi epoch.
    print(epoch + 1, "LR đã dùng:", lr_used)
```

Với lịch gọi **sau** mỗi epoch, `T_max=20` nghĩa scheduler đạt `eta_min` **sau 20 lần gọi**, tức khi epoch 20 đã kết thúc. Giá trị cuối **không được dùng để cập nhật** nếu không huấn luyện epoch 21. Nếu mục tiêu là *epoch 20 thực sự dùng learning rate bằng sàn*, phải điều chỉnh lịch/điểm gọi cho nhất quán hoặc dùng hàm tính trực tiếp cho từng optimizer update như mục 5.5.

`CosineAnnealingLR` **không tự thực hiện warmup**. Có thể phối hợp các scheduler bằng `SequentialLR`, `LinearLR` hoặc một hàm `LambdaLR` tùy phiên bản PyTorch, nhưng phải kiểm tra đúng ranh giới, learning rate ở lần gọi đầu tiên và tính liên tục ở bước chuyển tiếp. Mã tự tính lịch ở mục 5.5 là cách minh họa ít phụ thuộc các chi tiết đó.

### 5.4. Cosine decay không đồng nghĩa cosine warm restarts

**CosineAnnealingWarmRestarts** khởi động lại pha cosine ở những chu kỳ mới; learning rate thường tăng trở lại gần mức cực đại tại đầu chu kỳ. Nó khác **warmup** (giai đoạn tăng LR đầu quá trình huấn luyện) và khác **cosine decay một chu kỳ** (giảm từ cao đến thấp).

Không được dùng thuật ngữ “warm restart” thay cho “warmup”, cũng không được lấy `T_0` của warm restarts làm `T_max` của cosine một chu kỳ mà không xét cách tăng lại learning rate.

### 5.5. Hàm lịch thủ công để tránh lệch một bước

Hàm sau tính learning rate **trước mỗi optimizer update**, với quy ước \(1\leq t\leq T\), \(0<W<T\):

```python
import math


def warmup_cosine_lr(
    step: int,
    total_steps: int,
    warmup_steps: int,
    lr_start: float,
    lr_peak: float,
    lr_min: float,
) -> float:
    if not (1 <= warmup_steps < total_steps):
        raise ValueError("Cần 1 <= warmup_steps < total_steps")
    if not (1 <= step <= total_steps):
        raise ValueError("step phải thuộc [1, total_steps]")
    if not (0 <= lr_min <= lr_peak and 0 <= lr_start <= lr_peak):
        raise ValueError("Các mức LR phải không âm, start/min <= peak")

    if step <= warmup_steps:
        return lr_start + (lr_peak - lr_start) * step / warmup_steps

    progress = (step - warmup_steps) / (total_steps - warmup_steps)
    return lr_min + 0.5 * (lr_peak - lr_min) * (
        1.0 + math.cos(math.pi * progress)
    )


values = [
    warmup_cosine_lr(
        t, total_steps=12, warmup_steps=3,
        lr_start=1e-4, lr_peak=1e-3, lr_min=1e-5,
    )
    for t in range(1, 13)
]

assert math.isclose(values[0], 4e-4, rel_tol=1e-12)
assert math.isclose(values[2], 1e-3, rel_tol=1e-12)
assert math.isclose(values[5], 7.525e-4, rel_tol=1e-12)
assert math.isclose(values[8], 2.575e-4, rel_tol=1e-12)
assert math.isclose(values[-1], 1e-5, rel_tol=1e-12)
print([round(v, 7) for v in values])
```

Để dùng trong huấn luyện, tính LR cho `step` và gán nó cho các `optimizer.param_groups` **trước** `optimizer.step()`. Nếu nhiều nhóm tham số có learning rate cơ sở khác nhau, không nên gán tất cả một giá trị tuyệt đối trừ khi đó là chủ đích; có thể áp dụng cùng một hệ số tiến độ lên learning rate cơ sở của mỗi nhóm.

## 6. Giảm learning rate theo validation: ReduceLROnPlateau

### 6.1. Động lực của lịch phụ thuộc metric

Một lịch cố định giảm tốc độ học sau một số bước định trước, **bất kể mô hình còn cải thiện hay không**. Trong khi đó, `ReduceLROnPlateau` theo dõi một metric từ validation và chỉ giảm learning rate khi metric **không cải thiện đủ** trong một khoảng thời gian.

Ví dụ:

- Với **validation loss**, giá trị **thấp hơn** được coi là tốt hơn → `mode="min"`.
- Với **accuracy, F1, mAP hoặc Recall@k**, giá trị **cao hơn** được coi là tốt hơn → `mode="max"`.

Một bộ quy tắc điển hình:

1. Ghi nhận giá trị validation tốt nhất đến hiện tại.
2. Xác định một epoch có “cải thiện đủ” theo ngưỡng `threshold` và kiểu so sánh `threshold_mode`.
3. Tăng bộ đếm epoch không cải thiện nếu điều kiện không đạt.
4. Khi số epoch không cải thiện vượt quá `patience`, giảm learning rate theo \(\eta_{\mathrm{new}}=\max(\eta_{\min},\gamma\eta_{\mathrm{old}})\).
5. Có thể dùng `cooldown` để chờ thêm một số epoch trước khi tính tiếp những lần giảm.

Trong PyTorch, `factor` là hệ số \(\gamma\), thường trong \((0,1)\). `patience=2` **không có nghĩa giảm ngay sau đúng hai epoch xấu** theo mọi cách đếm: trong triển khai thông dụng, sau khi có mốc tốt nhất, scheduler giảm khi số epoch xấu liên tiếp **lớn hơn** patience, tức ở epoch xấu **thứ ba**, nếu không có cooldown hoặc điều kiện đặc biệt khác.

### 6.2. Threshold: thế nào là “cải thiện đủ”?

`threshold_mode="rel"` sử dụng ngưỡng tương đối; với `mode="min"`, cải thiện cần thỏa một điều kiện kiểu:

\[
\boxed{\mathrm{val\_loss}_{\mathrm{new}}
< \mathrm{best}\cdot(1-\delta),}
\]

trong đó \(\delta\) là `threshold` tương đối. Ví dụ best loss \(=0{,}40\), \(\delta=0{,}01\) nghĩa loss mới cần **nhỏ hơn 0,396** để được xem là cải thiện đủ. Loss \(0,399\) có giảm, nhưng chưa vượt ngưỡng.

`threshold_mode="abs"` áp dụng ngưỡng tuyệt đối: với `mode="min"`, cần loss mới thấp hơn \(\mathrm{best}-\delta\). Sự khác biệt quan trọng khi metric thay đổi thang đo hoặc khi gần 0.

Metric validation có thể nhiễu do batch nhỏ hoặc tập validation hạn chế. Patience quá thấp và threshold không hợp lý có thể làm giảm LR quá sớm. Ngược lại, patience rất lớn có thể trì hoãn giai đoạn tinh chỉnh.

### 6.3. PyTorch: truyền metric sau validation

```python
import torch

model = torch.nn.Linear(16, 2)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
    optimizer,
    mode="min",
    factor=0.5,
    patience=2,
    threshold=1e-3,
    threshold_mode="rel",
    cooldown=1,
    min_lr=1e-6,
)

for epoch in range(30):
    # train_loss = train_one_epoch(model, train_loader, optimizer)
    # val_loss = evaluate_loss(model, val_loader)
    val_loss = validation_losses[epoch]  # Chuỗi đo validation đã có.

    # Không gọi scheduler.step() mà thiếu val_loss ở chiến lược này.
    scheduler.step(val_loss)
    print(epoch + 1, optimizer.param_groups[0]["lr"])
```

`validation_losses` ở đây là chuỗi metric validation được đo **mỗi epoch**; ví dụ chỉ minh họa API và chưa tự tạo dữ liệu. Với `ReduceLROnPlateau`, hãy gọi `scheduler.step(val_loss)` **sau khi hoàn tất validation**, không gọi theo minibatch nếu cấu hình patience được hiểu theo epoch.

Nếu theo dõi `val_f1`, thay `mode="max"` và gọi `scheduler.step(val_f1)`. Không được dùng training loss thay cho validation loss khi mục tiêu là giảm tốc độ học **theo khả năng khái quát**, cũng không dùng metric test để quyết định lịch.

### 6.4. ReduceLROnPlateau khác early stopping

- **ReduceLROnPlateau:** điều chỉnh learning rate để tiếp tục tìm điểm tối ưu.
- **Early stopping:** quyết định ngừng huấn luyện và thường khôi phục checkpoint tốt nhất theo validation.

Chúng có thể phối hợp, nhưng nếu early stopping patience quá ngắn, quá trình huấn luyện sẽ dừng trước khi scheduler giảm LR và có cơ hội cải thiện. Nên thiết kế thời gian chờ hợp lý và xem riêng **khi nào LR giảm**, **khi nào mô hình được lưu**, **khi nào huấn luyện dừng**.

Validation không phải tập test: nó được phép dùng cho việc chọn siêu tham số, giảm LR và dừng sớm. **Test chỉ được dùng để đánh giá cuối** sau khi pipeline đã được cố định.

## 7. Một thí nghiệm PyTorch tự chứa: StepLR, cosine và plateau

Đoạn mã sau tạo dữ liệu phân loại **giả lập**, dùng cùng kiến trúc MLP và cùng bộ chia train/validation, rồi huấn luyện ba cấu hình `StepLR`, `CosineAnnealingLR` và `ReduceLROnPlateau`.

Ví dụ **chỉ minh họa API và luồng điều khiển**; các metric được in ra không chứng minh scheduler nào tốt nhất trên dữ liệu thật. Đối với ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, cách tạo dữ liệu, encoder, split và metric phải thay đổi theo nhiệm vụ.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
gen = torch.Generator().manual_seed(2026)

# 1. Sinh dữ liệu giả lập, sau đó tách train/validation cố định.
X = torch.randn((1000, 8), generator=gen)
y = ((X[:, 0] - 0.7 * X[:, 1] + 0.3 * X[:, 2]) > 0).long()
train_loader = DataLoader(
    TensorDataset(X[:800], y[:800]), batch_size=64, shuffle=True,
)
val_loader = DataLoader(
    TensorDataset(X[800:], y[800:]), batch_size=64, shuffle=False,
)


def make_model():
    return nn.Sequential(
        nn.Linear(8, 32), nn.ReLU(),
        nn.Linear(32, 16), nn.ReLU(),
        nn.Linear(16, 2),
    ).to(device)


def run_one_epoch(model, loader, optimizer=None):
    training = optimizer is not None
    model.train(training)
    total_loss, total_correct, total_count = 0.0, 0, 0

    with torch.set_grad_enabled(training):
        for xb, yb in loader:
            xb, yb = xb.to(device), yb.to(device)
            logits = model(xb)
            loss = F.cross_entropy(logits, yb)

            if training:
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()

            n = yb.numel()
            total_loss += loss.item() * n
            total_correct += (logits.argmax(dim=1) == yb).sum().item()
            total_count += n

    # Lấy trung bình theo SỐ MẪU, không lấy trung bình đều các batch
    # khi batch cuối nhỏ hơn các batch trước.
    return total_loss / total_count, total_correct / total_count


def train_with_schedule(kind: str, epochs: int = 18):
    torch.manual_seed(77)  # Cùng khởi tạo mô hình để so sánh ban đầu.
    model = make_model()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

    if kind == "step":
        scheduler = torch.optim.lr_scheduler.StepLR(
            optimizer, step_size=6, gamma=0.3,
        )
    elif kind == "cosine":
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=epochs, eta_min=1e-5,
        )
    elif kind == "plateau":
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, mode="min", factor=0.5,
            patience=2, threshold=1e-3, min_lr=1e-5,
        )
    else:
        raise ValueError("kind phải là step/cosine/plateau")

    history = []
    for epoch in range(epochs):
        lr_used = optimizer.param_groups[0]["lr"]
        train_loss, train_acc = run_one_epoch(
            model, train_loader, optimizer,
        )
        val_loss, val_acc = run_one_epoch(model, val_loader)

        if kind == "plateau":
            scheduler.step(val_loss)
        else:
            scheduler.step()  # Đúng một lần SAU mỗi epoch.

        history.append((epoch + 1, lr_used, train_loss, val_loss, val_acc))
    return history


for kind in ("step", "cosine", "plateau"):
    history = train_with_schedule(kind)
    last = history[-1]
    best_val_acc = max(row[4] for row in history)
    print(kind, "last epoch:", last[0],
          "LR used:", round(last[1], 8),
          "best val accuracy:", round(best_val_acc, 4))
```

**Những điểm nên kiểm tra khi chạy:**

- Cả ba mô hình dùng cùng kiến trúc và cùng tập train/validation.
- Learning rate được đọc **trước** khi train epoch; lịch điều chỉnh sau đó chỉ ảnh hưởng epoch tiếp theo.
- `StepLR` và `CosineAnnealingLR` được gọi **một lần mỗi epoch**.
- `ReduceLROnPlateau` nhận **validation loss** chứ không phải validation accuracy, vì `mode="min"`.
- Validation dùng chế độ `eval()` qua `model.train(False)` và vô hiệu hóa autograd; không gọi optimizer.
- Metric được tính theo trọng số số mẫu; không lấy trung bình các batch một cách sai lệch.

Mã dùng `shuffle=True` cho train. Để so sánh nghiêm ngặt, cần cố định **thứ tự minibatch trong từng run**, kiểm soát seed của sampler, random augmentation, tính quyết định của kernel và lặp nhiều seed. Dùng cùng một `DataLoader` không tự đảm bảo thứ tự shuffle là đồng nhất qua các run liên tiếp. Tập giả lập ở đây cũng không mô phỏng group/time split cần thiết cho nhiều ứng dụng thực tế.

### 7.1. Kiểm soát chính xác shuffle giữa các run

Khi thiết kế benchmark so scheduler, có thể tạo lại DataLoader với generator được seed riêng cho từng run:

```python
def make_train_loader(X_train, y_train, seed=123):
    generator = torch.Generator().manual_seed(seed)
    return DataLoader(
        TensorDataset(X_train, y_train),
        batch_size=64, shuffle=True, generator=generator,
    )
```

Sử dụng một DataLoader mới cho mỗi run với cùng seed có thể giúp so sánh thứ tự mẫu. Tuy nhiên, toàn bộ thí nghiệm vẫn chịu ảnh hưởng của các nguồn ngẫu nhiên khác; cần báo cáo điều kiện phần cứng và cách quản lý seed thay vì hứa tính quyết định tuyệt đối.

## 8. Kết hợp warmup và cosine theo optimizer update

Ví dụ sau dùng chính hàm `warmup_cosine_lr` ở **mục 5.5** để đặt LR **trước mỗi optimizer update**. Điều này làm rõ số bước được thực sự sử dụng, nhất là khi batch cuối có kích thước khác.

```python
import torch

torch.manual_seed(91)
model = make_model()
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

epochs = 5
total_steps = epochs * len(train_loader)
warmup_steps = max(1, int(0.1 * total_steps))
assert warmup_steps < total_steps

update = 0
used_lrs = []

for epoch in range(epochs):
    model.train()
    for xb, yb in train_loader:
        update += 1
        lr = warmup_cosine_lr(
            step=update,
            total_steps=total_steps,
            warmup_steps=warmup_steps,
            lr_start=1e-5,
            lr_peak=1e-3,
            lr_min=1e-6,
        )
        for group in optimizer.param_groups:
            group["lr"] = lr

        xb, yb = xb.to(device), yb.to(device)
        optimizer.zero_grad(set_to_none=True)
        loss = torch.nn.functional.cross_entropy(model(xb), yb)
        loss.backward()
        optimizer.step()
        used_lrs.append(lr)

assert update == total_steps
assert abs(used_lrs[-1] - 1e-6) < 1e-12
print("First, peak and last LR:",
      used_lrs[0], max(used_lrs), used_lrs[-1])
```

Đoạn mã trên dựa vào các hàm và dữ liệu trong **mục 5.5 và 7**; để chạy riêng cần đưa những định nghĩa đó vào cùng chương trình. Cần phân biệt **số batch** và **số optimizer updates** nếu thêm gradient accumulation. Trong huấn luyện mixed precision, scheduler thủ công nên chỉ tiến `update` khi optimizer thực sự cập nhật tham số, không đếm một bước bị bỏ qua vì gradient không hữu hạn.

Nếu cần warmup với `ReduceLROnPlateau`, một cách thiết kế là **chỉ bật plateau sau khi warmup hoàn tất**, tránh để tín hiệu validation trong vài epoch đầu giảm LR sớm. Hãy ghi rõ điểm chuyển, cách khởi tạo trạng thái best/patience và hành vi ở thời điểm giao nhau. Không gọi đồng thời hai scheduler cùng chỉnh `optimizer.param_groups["lr"]` mà không có quy tắc kết hợp minh bạch.

## 9. Theo dõi kết quả và chẩn đoán scheduler

### 9.1. Những tín hiệu nên ghi trong log

Tối thiểu nên ghi:

| Tín hiệu | Cách hiểu |
| --- | --- |
| **Learning rate thực tế** theo optimizer update hoặc epoch | Kiểm tra warmup, mốc giảm, sàn LR và off-by-one |
| Train loss | Theo dõi mức khớp trên dữ liệu huấn luyện |
| Validation loss và metric nhiệm vụ | Theo dõi khả năng khái quát và lựa chọn LR |
| Gradient norm | Phát hiện cập nhật bất thường hoặc gradient quá nhỏ |
| Số optimizer steps | Bảo đảm ngân sách cập nhật giữa các mô hình tương đương |
| Thời gian/epoch và tổng thời gian | So sánh tốc độ hội tụ với chi phí thực |
| Best validation checkpoint | Xác định mô hình nào được sử dụng ở test |

Với bài toán phân loại ảnh, âm thanh hoặc đồ thị, ngoài loss có thể cần F1, PR-AUC hay macro-recall vì accuracy có thể che giấu lớp hiếm. Với ngôn ngữ mô hình hóa token, có thể xem token-level validation cross-entropy và perplexity trong cùng quy tắc tokenization. Với dự báo chuỗi thời gian, cần kiểm tra lỗi theo chân trời dự báo, biến và mốc thời gian, không chỉ một mean loss gộp.

### 9.2. Một số dạng đường learning rate

```mermaid
flowchart LR
    A["Bắt đầu huấn luyện"] --> B{"Chọn chiến lược"}
    B --> C["Warmup → Step decay\nGiảm ở milestone"]
    B --> D["Warmup → Cosine decay\nGiảm mượt đến eta_min"]
    B --> E["Validation plateau\nGiảm khi metric ngừng cải thiện"]
    C --> F["Train và log LR thực tế"]
    D --> F
    E --> F
    F --> G["Chọn checkpoint qua validation"]
    G --> H["Đánh giá test cuối"]
```

Đối với step decay, biểu đồ learning rate có những đoạn nằm ngang và các bước nhảy xuống. Cosine decay là đường cong trơn nếu không restart. Plateau có những mức nằm ngang nhưng **thời điểm giảm phụ thuộc số liệu validation**, không thể biết chính xác trước khi chạy.

### 9.3. Khi loss giảm chậm hoặc dao động

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Loss phân kỳ ngay lúc đầu | Peak LR quá cao; không có warmup trong thiết lập nhạy | Kiểm tra LR ở 10–100 optimizer updates đầu, gradient norm |
| Warmup kéo dài, mô hình hầu như chưa học | LR start quá nhỏ hoặc tỷ lệ warmup lớn | Đối chiếu các cấu hình W và cùng tổng steps |
| Đường loss đổi mạnh tại một mốc | Step decay quá sớm hoặc quá lớn; optimizer chưa ổn định | Đánh dấu milestone trên đồ thị loss |
| Cosine decay đạt LR rất nhỏ khi training còn dài | Tổng steps hoặc `T_max` cấu hình sai | So sánh số optimizer updates thực và lịch đã tính |
| Plateau giảm LR liên tục | Metric validation nhiễu; threshold/patience quá chặt | Xem lịch sử validation, cooldown và tín hiệu theo nhóm |
| Plateau không bao giờ giảm | Patience quá dài; metric cải thiện rất nhỏ nhưng vẫn được tính | Kiểm tra `mode`, `threshold`, `threshold_mode` |
| Validation kém dù train loss tốt | Overfitting, data leakage, phân phối khác; scheduler chưa chắc là nguyên nhân | Kiểm tra split, preprocessing và metric theo nhóm |
| LR hiển thị không khớp đường lý thuyết | Gọi scheduler sai vị trí, nhiều param group, resume chưa khôi phục | Log LR trước update; lưu trạng thái scheduler/optimizer |

Không tự động tăng learning rate khi gradient nhỏ; gradient nhỏ có thể do bão hòa hàm kích hoạt, loss gần tối ưu hoặc sai preprocessing. Cần phân biệt **vấn đề scheduler** với **vấn đề dữ liệu, kiến trúc hay hàm mất mát**.

## 10. Các lỗi triển khai phổ biến trong PyTorch

### 10.1. Gọi `scheduler.step()` sai vị trí

Với các scheduler theo bước/epoch thông dụng, mẫu an toàn là:

```python
for epoch in range(epochs):
    for xb, yb in train_loader:
        optimizer.zero_grad(set_to_none=True)
        loss = compute_loss(model, xb, yb)
        loss.backward()
        optimizer.step()

    scheduler.step()  # Ví dụ StepLR/CosineAnnealingLR theo epoch.
```

Đối với **plateau**, dùng:

```python
for epoch in range(epochs):
    train_one_epoch(model, train_loader, optimizer)
    val_metric = evaluate_on_validation(model, val_loader)
    scheduler.step(val_metric)
```

Hai đoạn này là **mẫu cấu trúc**, không phải chương trình độc lập: các hàm `compute_loss`, `train_one_epoch`, `evaluate_on_validation` và loader cần được định nghĩa theo bài toán. Với per-update `LambdaLR`/scheduler tương tự, gọi scheduler sau **mỗi optimizer step**, không đợi cuối epoch.

### 10.2. Tính sai `T` khi gradient accumulation

Giả sử mỗi epoch có 103 minibatch, gradient accumulation \(A=4\) và **cập nhật cả nhóm batch dư**. Khi đó số optimizer updates là:

\[
\left\lceil103/4\right\rceil=\boxed{26}
\]

chứ không phải 103. Nếu huấn luyện 10 epoch thì \(T=260\) updates. Nếu bỏ phần dư hoặc số batch mỗi epoch thay đổi, phải đếm theo thực tế. Một lịch cosine đặt \(T=1030\) nhưng optimizer chỉ chạy 260 lần sẽ **chưa giảm xuống mức sàn mong muốn**.

Khi thay batch size, số GPU, độ dài chuỗi hoặc sampler, số optimizer updates có thể đổi. Do đó **lịch theo update** cần được tính lại nếu mục tiêu là duy trì cùng tỷ lệ warmup và decay trong tổng ngân sách cập nhật.

### 10.3. Nhiều parameter groups

Fine-tuning một encoder tiền huấn luyện có thể dùng LR thấp cho backbone và LR cao hơn cho head:

```python
optimizer = torch.optim.AdamW([
    {"params": backbone.parameters(), "lr": 1e-5},
    {"params": head.parameters(), "lr": 1e-3},
])
```

`StepLR` có thể nhân cùng \(\gamma\) cho từng group, giữ tỷ lệ giữa chúng. Nhưng nếu đặt một LR tuyệt đối cho **mọi group** trong hàm warmup thủ công, ta vô tình xóa khác biệt giữa backbone và head. Nên thiết kế **hệ số tiến độ** \(s(t)\) và áp dụng:

\[
\eta_{t,g}=\eta_{\mathrm{base},g}\,s(t)
\]

cho mỗi group \(g\), hoặc định nghĩa lịch riêng khi có lý do thực nghiệm. Khi báo cáo, ghi **LR của tất cả groups**, không chỉ `optimizer.param_groups[0]`.

### 10.4. Resume training từ checkpoint

Tiếp tục huấn luyện chỉ từ trọng số mô hình mà không khôi phục optimizer/scheduler có thể khiến learning rate trở lại ban đầu, sai thứ tự momentum hoặc thay đổi kế hoạch decay. Một checkpoint phục vụ resume nên chứa:

- `model.state_dict()`.
- `optimizer.state_dict()`.
- `scheduler.state_dict()` (nếu có scheduler).
- Epoch/optimizer update đã hoàn thành, global step và cấu hình LR.
- Trạng thái scaler khi dùng mixed precision; seed/trạng thái RNG và sampler nếu cần tái lập chính xác.

Ví dụ minh họa những thành phần lưu:

```python
checkpoint = {
    "model": model.state_dict(),
    "optimizer": optimizer.state_dict(),
    "scheduler": scheduler.state_dict(),
    "epoch_completed": epoch + 1,
}
torch.save(checkpoint, "training_checkpoint.pt")
```

Khi nạp lại, cần khởi tạo đúng kiến trúc, optimizer và scheduler, sau đó khôi phục trạng thái theo hướng dẫn của phiên bản PyTorch đang dùng. Phải kiểm tra LR thực tế sau resume; việc tạo scheduler hoặc nạp state sai thứ tự có thể ghi đè hoặc đặt lại LR. **Chỉ nạp checkpoint từ nguồn đáng tin**, vì định dạng tuần tự hóa có rủi ro bảo mật nếu xử lý nội dung không tin cậy.

### 10.5. Scheduler không sửa được rò rỉ dữ liệu

`ReduceLROnPlateau` dùng validation **để điều chỉnh quá trình huấn luyện**, nhưng không được cho phép scheduler học từ dữ liệu test. Các biến đổi như StandardScaler, tokenizer tự fit, chuẩn hóa spectrogram hoặc feature selection phải học từ **train**; validation/test chỉ được transform theo tham số đã cố định.

Khi các cửa sổ thời gian chồng nhau, nhiều ảnh cùng sản phẩm hoặc các đoạn âm thanh của cùng bản ghi xuất hiện ở train và validation, validation metric trở nên quá lạc quan. Scheduler có thể trông như “thông minh” nhưng thực chất đang phản ứng với một phép đo không độc lập.

## 11. Lựa chọn theo bối cảnh của năm miền dữ liệu

| Miền | Trường hợp đáng cân nhắc | Chỉ số validation và ràng buộc |
| --- | --- | --- |
| **Ảnh** | CNN/ViT huấn luyện từ đầu hoặc fine-tuning; thử warmup + cosine, MultiStep | Macro-F1, top-1 accuracy, mAP; chia theo sản phẩm/đối tượng gốc |
| **Âm thanh** | Encoder tiếng nói và âm thanh, batch dài/ngắn khác nhau | WER/CER cho ASR, mAP/accuracy cho phân loại; chia theo người nói/bản thu |
| **Văn bản** | Transformer fine-tuning, nhiều param groups; warmup + linear/cosine | Validation CE/perplexity hoặc F1/retrieval metric; tránh trùng tài liệu |
| **Chuỗi thời gian** | Forecasting trên nhiều cửa sổ, huấn luyện theo mốc | MAE/RMSE/MASE tùy bài toán; chia theo thời gian và tránh look-ahead |
| **Đồ thị** | GNN node/edge/graph classification; chạy batch theo lân cận | ROC-AUC, AP/F1, Recall@k; tránh dùng cạnh/nhãn tương lai |

Ví dụ, **fine-tuning Transformer văn bản** thường dùng warmup theo optimizer steps rồi decay vì tổng số bước huấn luyện đã xác định. Với **mô hình dự báo điện năng**, validation loss theo mốc thời gian có thể phù hợp cho ReduceLROnPlateau, nhưng việc giảm LR không thể sửa một split làm lộ thông tin tương lai. Với **nhận dạng tiếng nói**, metric WER được tối thiểu hóa nhưng có thể dao động mạnh trên tập nhỏ; patience và threshold cần được kiểm chứng thay vì sao chép nguyên từ bài toán phân loại ảnh.

Đối với mạng đồ thị rất lớn, độ dài epoch có thể phụ thuộc sampler hoặc quy trình lấy subgraph. Khi chuyển từ lịch theo epoch sang lịch theo update, cần hiểu **một epoch chứa bao nhiêu optimizer steps** trong từng thiết lập. So sánh hai lịch bằng cùng số epoch nhưng tổng updates khác nhau có thể gây kết luận sai.

## 12. Thiết kế thí nghiệm so sánh scheduler

### 12.1. Câu hỏi nên được đặt trước khi chạy

Ví dụ: “Trên cùng bộ phân loại ảnh có 50 epoch và batch size cố định, warmup 5% + cosine có giúp đạt validation macro-F1 cao hơn step decay giảm ở epoch 25 và 40 không? ReduceLROnPlateau có cải thiện thời gian để đạt ngưỡng chất lượng không?”

Cần xác định:

- **Biến độc lập:** loại scheduler, tham số warmup, \(\gamma\), milestone, \(\eta_{\min}\), patience, threshold.
- **Biến kiểm soát:** model, dữ liệu, chia tập, optimizer, peak LR, batch/accumulation, augmentation, số updates hoặc ngân sách thời gian.
- **Biến phụ thuộc:** metric validation, loss theo steps, số updates để đạt mục tiêu, latency/throughput, độ ổn định qua seed.
- **Quy tắc lựa chọn:** chọn cấu hình bằng validation; sau khi cố định, đánh giá trên test độc lập.

Không phải lúc nào cũng có thể giữ mọi đại lượng hoàn toàn giống nhau. Chẳng hạn step decay và cosine có thể có learning rate trung bình tích lũy khác; đó là một phần **đặc tính của lịch**. Nên ghi rõ các điều kiện, không cố diễn giải sự khác biệt như chỉ có một yếu tố nhân quả duy nhất nếu còn yếu tố khác thay đổi.

### 12.2. Mẫu bảng so sánh (chưa có dữ liệu thực nghiệm)

| Cấu hình | Peak LR | Warmup | Quy tắc decay | Best val metric | Test metric | Updates đạt ngưỡng |
| --- | ---: | --- | --- | --- | --- | --- |
| A | 0,001 | Không | Step: \(\gamma=0{,}1\), tại hai milestone | Chưa đo | Chưa đo | Chưa đo |
| B | 0,001 | 5% updates | Cosine xuống \(10^{-5}\) | Chưa đo | Chưa đo | Chưa đo |
| C | 0,001 | Không | Plateau: factor 0,5, patience 3 | Chưa đo | Chưa đo | Chưa đo |
| D | 0,001 | 5% updates | Plateau sau warmup | Chưa đo | Chưa đo | Chưa đo |

Các dòng chỉ là **cấu hình ứng viên**, không phải kết quả đã chạy. Trong báo cáo thật, nên lặp nhiều seed, nêu mean/std hoặc khoảng tin cậy nếu phù hợp, và thể hiện cả đường learning rate lẫn đường validation metric theo **optimizer updates** để so sánh công bằng.

### 12.3. Chọn cấu hình tối ưu không có nghĩa nhìn test nhiều lần

Một quy trình hợp lệ:

1. Chia train/validation/test theo đơn vị độc lập (người, máy, bản ghi, tài liệu, thời gian, đồ thị...).
2. Fit tiền xử lý trên train; xác định metric trước khi chạy.
3. Với mỗi scheduler, chạy ngân sách đã định và chọn **checkpoint tốt nhất trên validation**.
4. So sánh các scheduler bằng validation và chi phí huấn luyện; chọn cấu hình.
5. Cố định model, lịch LR, ngưỡng dự đoán và quy tắc suy luận.
6. Đánh giá một lần trên test độc lập; báo cáo hạn chế nếu thử nghiệm chưa đủ seed hoặc chưa xử lý sự thay đổi phân phối.

Nếu validation đã bị tối ưu qua quá nhiều lượt thử, kết quả cũng có thể bị overfit theo quá trình lựa chọn. Khi cần kết luận có độ tin cậy cao, nên dùng nested validation/cross-validation theo nhiệm vụ, hoặc một tập holdout độc lập thực sự.

## 13. Bài tập tự kiểm tra

Hãy tính hoặc lý giải trước khi xem phần đáp án. Các bài dùng quy ước learning rate đặt **trước optimizer update** khi công thức được cho theo \(t\).

### Bài 1 — Linear warmup

Cho \(W=4\), \(\eta_{\mathrm{start}}=0{,}0001\), \(\eta_{\mathrm{peak}}=0{,}0013\). Tính learning rate sử dụng tại optimizer updates \(t=1,2,3,4\).

### Bài 2 — Step decay

Một mô hình huấn luyện 28 epoch với \(\eta_0=0{,}08\), \(\gamma=0{,}5\) và `StepLR(step_size=7)`, gọi scheduler **sau mỗi epoch**. Learning rate được dùng trong epoch 1, 8, 15, 22 và 28 là bao nhiêu?

### Bài 3 — Cosine decay

Không có warmup, \(\eta_{\max}=0{,}001\), \(\eta_{\min}=0{,}0001\), tiến độ \(p=0\), \(p=1/2\), \(p=1\). Tính LR ở ba thời điểm. Nếu `CosineAnnealingLR(T_max=10)` được gọi **sau** 10 epoch, LR sàn có được dùng trong epoch 10 không?

### Bài 4 — Warmup + cosine

Cho \(T=12\), \(W=3\), \(\eta_{\mathrm{start}}=10^{-4}\), \(\eta_{\max}=10^{-3}\), \(\eta_{\min}=10^{-5}\). Tính \(\eta_3\), \(\eta_6\), \(\eta_9\) và \(\eta_{12}\) theo công thức mục 5.2.

### Bài 5 — Plateau

Một scheduler dùng `mode="min"`, `factor=0.5`, `patience=2`, `threshold=0`, `cooldown=0`, min LR đủ nhỏ. Sau khi có best validation loss là 0,40 và LR là 0,001, ba epoch tiếp theo có loss 0,42; 0,41; 0,43. Learning rate thường đổi vào lúc nào, và xuống mức nào?

### Bài 6 — Gradient accumulation

Mỗi epoch có 103 minibatch, gradient accumulation 4 minibatch mỗi optimizer update, **cập nhật cả phần dư**, tổng 10 epoch. Có bao nhiêu optimizer updates? Nếu warmup 5% tổng updates, lấy số warmup bằng \(\max(1,\lfloor 0{,}05T\rfloor)\), được bao nhiêu bước?

### Bài 7 — Tìm lỗi trong vòng lặp

```python
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
scheduler = torch.optim.lr_scheduler.StepLR(
    optimizer, step_size=10, gamma=0.1
)
for epoch in range(20):
    for batch in train_loader:
        scheduler.step()
        optimizer.zero_grad()
        loss = compute_loss(model, batch)
        loss.backward()
        optimizer.step()
```

Giả sử mục tiêu là **giảm LR mỗi 10 epoch**. Có hai vấn đề chính nào với cách gọi scheduler? Hãy viết lại thứ tự đúng ở mức pseudocode.

### Bài 8 — Validation, test và early stopping

Một nhóm thử 20 giá trị `patience` cho `ReduceLROnPlateau`, chọn giá trị đạt test accuracy cao nhất, rồi công bố test accuracy như kết quả khách quan. Họ còn dùng early stopping patience bằng 1 trong khi LR scheduler patience bằng 5. Hãy chỉ ra lỗi đánh giá và rủi ro vận hành.

### Đáp án tự đối chiếu

**Bài 1.** Mức tăng mỗi update bằng:

\[
\Delta\eta=\frac{0{,}0013-0{,}0001}{4}=0{,}0003.
\]

Vì vậy learning rate lần lượt là **0,0004; 0,0007; 0,0010; 0,0013**.

**Bài 2.** Epoch 1–7 dùng 0,08; 8–14 dùng 0,04; 15–21 dùng 0,02; 22–28 dùng 0,01. Do đó LR được hỏi lần lượt **0,08; 0,04; 0,02; 0,01; 0,01**.

**Bài 3.** Tại \(p=0\): 0,001; tại \(p=1/2\): \((0{,}001+0{,}0001)/2=0{,}00055\); tại \(p=1\): 0,0001. Nếu scheduler được gọi sau epoch, việc đạt sàn **sau epoch 10** không có nghĩa epoch 10 đã dùng sàn; cần điều chỉnh lịch nếu yêu cầu bước cập nhật cuối dùng đúng giá trị đó.

**Bài 4.**

\[
\begin{aligned}
\eta_3 &=0{,}001,\\
\eta_6 &=0{,}00001+\tfrac12(0{,}00099)(1+0{,}5)
=0{,}0007525,\\
\eta_9 &=0{,}00001+\tfrac12(0{,}00099)(1-0{,}5)
=0{,}0002575,\\
\eta_{12} &=0{,}00001.
\end{aligned}
\]

**Bài 5.** Sau mốc best 0,40, cả 0,42; 0,41; 0,43 đều không cải thiện. Với `patience=2`, bộ đếm lần lượt 1, 2, 3; đến **epoch xấu thứ ba**, điều kiện `num_bad_epochs > patience` được thỏa, LR giảm từ **0,001 xuống 0,0005**, nếu không bị giới hạn bởi min LR hoặc `eps`.

**Bài 6.** Số updates mỗi epoch \(=\lceil103/4\rceil=26\); tổng \(T=260\). Warmup \(=\max(1,\lfloor0{,}05\times260\rfloor)=13\) updates.

**Bài 7.** Vòng lặp gọi scheduler **trước** optimizer update và gọi **theo batch**, khiến `step_size=10` nghĩa cứ 10 batch thay vì 10 epoch. Pseudocode đúng:

```python
for epoch in range(20):
    for batch in train_loader:
        optimizer.zero_grad(set_to_none=True)
        loss = compute_loss(model, batch)
        loss.backward()
        optimizer.step()
    scheduler.step()  # Một lần sau khi train xong epoch.
```

**Bài 8.** Chọn `patience` bằng test accuracy là **điều chỉnh siêu tham số trên test**, làm test mất độc lập; phải dùng validation để chọn, rồi đánh giá test cuối. Early stopping patience 1 có thể khiến mô hình ngừng trước khi ReduceLROnPlateau patience 5 giảm LR; cần phối hợp các thời gian chờ để scheduler có cơ hội hoạt động.

## 14. Checklist trước khi chạy và công bố thực nghiệm

1. **Định nghĩa tiến độ:** scheduler theo optimizer update hay epoch, đánh số từ 0 hay 1, LR được đặt trước hay sau cập nhật?
2. **Chọn peak/base/min LR:** có gắn với optimizer, batch size, số param groups và precision thực tế?
3. **Warmup:** có thực sự cần không, bao nhiêu updates, bắt đầu và kết thúc ở mức nào?
4. **Decay:** step milestones, \(\gamma\), cosine `T_max`, \(\eta_{\min}\) và các ranh giới có đúng ngân sách?
5. **Plateau:** metric validation nào, `mode`, `patience`, `threshold`, `cooldown`, `factor`, `min_lr` có được nêu rõ?
6. **Vòng lặp:** `optimizer.step()` và `scheduler.step()` có đúng thứ tự, đúng tần suất; có accounting cho gradient accumulation và skipped optimizer steps?
7. **Checkpoint/resume:** có lưu và khôi phục optimizer, scheduler, global update và các trạng thái cần thiết?
8. **Đánh giá độc lập:** train/validation/test và thống kê preprocessing có được phân tách đúng; test có bị dùng để chọn lịch không?
9. **So sánh công bằng:** có ghi LR thực tế, số optimizer updates, seed, thời gian, chất lượng và độ biến thiên qua các run?
10. **Triển khai:** checkpoint tốt nhất và quy tắc suy luận có được đóng băng và kiểm thử trên dữ liệu mới?

**Ghi nhớ:** **Warmup** tăng learning rate có kiểm soát lúc khởi đầu; **step decay** giảm theo các mốc rời rạc; **cosine decay** giảm mượt theo tiến độ; còn **ReduceLROnPlateau** phản ứng với sự chững lại của metric validation. Không chiến lược nào luôn tối ưu cho mọi mạng và dữ liệu. Một lựa chọn đáng tin phải được triển khai đúng **đơn vị thời gian và thứ tự optimizer step**, được kiểm tra bằng **đường learning rate thực tế**, rồi so sánh bằng **metric, ngân sách và dữ liệu đánh giá độc lập**.
