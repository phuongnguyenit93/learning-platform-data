# Chẩn đoán loss dao động, không giảm và phân kỳ khi tối ưu

> **Học phần:** **AI_DEEP_LEARNING** — chương **Tối ưu hóa**. Việc thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị đòi hỏi nhiều hơn một lệnh **optimizer.step()**: cần nhận ra lúc nào quá trình tối ưu đang vận hành đúng, đang tiến rất chậm, hay đã mất ổn định. Bài này cung cấp quy trình **chẩn đoán loss dao động, không giảm và phân kỳ** theo bằng chứng từ dữ liệu, phép tính forward/backward, optimizer, tài nguyên số học và tập đánh giá.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **dao động minibatch thông thường**, **dao động do cập nhật quá mạnh**, **loss không giảm**, **loss tăng dần/phân kỳ** và **NaN/Inf**.
2. Giải thích tác động của learning rate và độ cong hàm mục tiêu bằng một bài toán bậc hai có thể tính tay.
3. Kiểm tra toàn bộ chuỗi **dữ liệu → nhãn → model → logits → loss → backward → optimizer → validation**.
4. Đo norm gradient, norm tham số, tỷ lệ cập nhật và tỷ lệ activation không hữu hạn để khoanh vùng lỗi.
5. Dùng các kỹ thuật xử lý phù hợp: giảm learning rate, kiểm tra lịch học, cải thiện chuẩn hóa, gradient clipping, kiểm soát mixed precision, sửa loss/label, giảm độ phức tạp dữ liệu và overfit một batch nhỏ.
6. Thiết kế một thí nghiệm chẩn đoán có kiểm soát, báo cáo rõ điều gì đã thay đổi và bằng chứng cho từng giả thuyết.

## 2. Loss nói gì và không nói gì?

Giả sử mô hình \(f_\theta\) dự đoán từ dữ liệu \((x,y)\). Với loss cho từng mẫu \(\ell\), mục tiêu huấn luyện thường viết:

\[
L(\theta)=\frac{1}{N}\sum_{i=1}^{N}\ell(f_\theta(x_i),y_i).
\]

Trong huấn luyện theo minibatch, ta chỉ tính ước lượng từ một batch \(B_t\):

\[
\widehat L_t(\theta)
=\frac{1}{|B_t|}\sum_{i\in B_t}\ell(f_\theta(x_i),y_i).
\]

Với stochastic gradient descent:

\[
g_t=\nabla_\theta\widehat L_t(\theta_t),\qquad
\theta_{t+1}=\theta_t-\eta_t g_t.
\]

**Điểm cốt lõi:** mỗi bước dùng một batch khác nhau, trọng số cũng đã thay đổi. Bởi vậy, các điểm loss liên tiếp trên **những batch khác nhau** không phải các lần đánh giá cùng một hàm tại cùng dữ liệu. Minibatch loss nhấp nhô **không đủ** để kết luận optimizer đang phân kỳ.

Cần phân biệt:

| Đại lượng | Dữ liệu và thời điểm đo | Câu hỏi trả lời |
| --- | --- | --- |
| **Batch training loss** | Một minibatch trong lúc đang cập nhật | Một cập nhật đang thấy tín hiệu gì? |
| **Epoch training loss** | Tổng hợp qua các batch của một epoch, thường là trong lúc trọng số thay đổi | Xu hướng quá trình học ở cấp epoch? |
| **Train evaluation loss** | Đánh giá tập train cố định, model ở eval mode, không cập nhật | Mô hình hiện tại fit tập train đến đâu? |
| **Validation loss** | Tập validation độc lập; eval mode | Có tổng quát hóa tốt trên dữ liệu chưa dùng để cập nhật không? |
| **Task metric** | Accuracy, F1, WER, MAE, recall... theo protocol | Chất lượng mục tiêu thực tế có tiến triển không? |

**Cẩn thận với thống kê:** lấy trung bình đơn giản của batch losses không luôn bằng loss trung bình theo mẫu, vì batch cuối có thể nhỏ hơn. Nếu criterion trả mean trên batch và các phần tử đều có trọng số như nhau, tính:

\[
L_{\mathrm{epoch}}
=\frac{\sum_b |B_b|L_b}{\sum_b |B_b|}.
\]

Với token padding, class weights, masking hoặc reduction không chuẩn, mẫu số phải là **tổng số đơn vị hợp lệ/trọng số tương ứng**, không tự động bằng số sample.

## 3. Phân loại triệu chứng trước khi sửa

### 3.1. Loss dao động

Dấu hiệu: batch loss tăng giảm liên tục; đôi khi train loss trung bình cũng không mượt.

**Có thể hoàn toàn bình thường khi:**

- Batch nhỏ, độ khó các batch khác nhau.
- Dữ liệu được shuffle hoặc augmentation ngẫu nhiên.
- Dropout khiến forward có nhiễu trong train mode.
- Mạng thấy hard examples/hard negatives, lớp hiếm hoặc chuỗi dài không đồng đều.
- Đang trong giai đoạn warmup hoặc có schedule làm learning rate tăng.

**Cần điều tra khi:**

- Loss trên **cùng một batch cố định** dao động mạnh hoặc tăng liên tiếp.
- Validation loss cũng tăng rộng, gradient/update norm đột ngột lớn.
- Đường loss có những spike trùng với learning-rate peak, batch đặc biệt hoặc AMP overflow.
- Có run hội tụ và run phân kỳ trên cùng cấu hình dù chỉ khác seed.

### 3.2. Loss không giảm (plateau sớm)

Dấu hiệu: loss gần như giữ nguyên từ những bước đầu hoặc giảm rất chậm.

Các nguyên nhân có thể thuộc nhiều nhóm khác nhau:

- **Không có cập nhật thật:** nhầm model parameters đưa vào optimizer, quên optimizer.step(), đặt requires_grad=False, lệnh detach() cắt đồ thị, gradient bị zero trước bước cập nhật.
- **Sai đầu vào/nhãn/loss:** nhãn không khớp mẫu, logits sai shape, threshold hoặc activation sai, loss không phù hợp nhiệm vụ.
- **Gradient quá nhỏ hoặc bằng 0:** ReLU chết, saturation, khởi tạo thiếu phù hợp, mạng quá sâu, gradient đi qua nhánh bị chặn.
- **Learning rate quá nhỏ hoặc schedule hạ về 0 sớm:** có gradient nhưng \(\|\Delta\theta\|\) nhỏ tới mức không tác động đáng kể.
- **Bài toán hoặc mô hình:** thiếu thông tin trong đầu vào, underfitting, ràng buộc mô hình quá chặt, regularization quá lớn.

### 3.3. Loss tăng dần hoặc phân kỳ

Dấu hiệu: loss trên tập cố định tăng theo thời gian, update norm lớn, activation/gradient tăng mạnh hoặc thành NaN/Inf.

Các nguyên nhân thường gặp:

- Learning rate quá lớn so với độ cong và thang gradient.
- Đầu vào/target khác biệt đơn vị hoặc chưa chuẩn hóa; loss có thang không phù hợp.
- Gradient bùng nổ (mạng sâu, recurrent, attention hoặc aggregation theo tổng).
- Lỗi dấu cập nhật, thực thi optimizer sai, tích lũy gradient ngoài ý muốn.
- Cách xử lý mixed precision gây overflow/underflow; phép toán log, exp, chia, căn ngoài miền hợp lệ.
- Một batch dữ liệu lỗi hoặc rất hiếm chứa giá trị cực đoan.

**NaN/Inf là triệu chứng số học, không phải tên một nguyên nhân duy nhất.** Phải xác định **tensor đầu tiên** bị không hữu hạn, từ input qua activations, logits, loss, gradients tới tham số; đừng chỉ hạ learning rate rồi bỏ qua dữ liệu lỗi.

### 3.4. Train loss giảm nhưng validation loss tăng

Đây có thể là **overfitting** (đặc biệt nếu khoảng cách train–validation mở rộng), distribution shift, quá trình tách dữ liệu sai, khác preprocessing giữa train và validation hoặc khác chế độ đánh giá. Không đồng nghĩa optimizer “phân kỳ” trên train.

Một số metric còn có thể tăng khi loss giảm rất ít, hoặc ngược lại: cross-entropy đo độ tin cậy dự đoán, accuracy chỉ kiểm tra lớp thắng. Phải xem cả **loss lẫn metric** trước khi kết luận.

## 4. Trực giác toán học: learning rate và độ cong

Xét bài toán một chiều có thể giải chính xác:

\[
L(w)=\frac{a}{2}w^2,\qquad a>0.
\]

Gradient là \(\nabla L(w)=aw\). Gradient descent với learning rate \(\eta\) có:

\[
w_{t+1}=w_t-\eta aw_t=(1-\eta a)w_t.
\]

Sau \(t\) bước:

\[
w_t=(1-\eta a)^t w_0.
\]

Để \(w_t\to0\) khi \(w_0\ne0\), cần:

\[
|1-\eta a|<1
\quad\Longleftrightarrow\quad
\boxed{0<\eta<\frac{2}{a}}.
\]

| Khoảng learning rate | Hành vi của \(w_t\) | Hành vi loss trong bài toán này |
| --- | --- | --- |
| \(0<\eta<1/a\) | Tiến về 0 không đổi dấu | Giảm dần |
| \(\eta=1/a\) | Đến 0 sau một bước | Về 0 sau một bước |
| \(1/a<\eta<2/a\) | Dao động qua 0 nhưng biên độ giảm | **Vẫn giảm dần** |
| \(\eta=2/a\) | Đổi dấu, giữ biên độ | Không giảm |
| \(\eta>2/a\) | Đổi dấu và tăng biên độ | **Phân kỳ** |

**Lưu ý quan trọng:** tham số “dao động quanh nghiệm” **không đồng nghĩa** loss dao động hoặc tăng. Trong bài toán bậc hai trên, loss giảm ở toàn bộ khoảng ổn định \(0<\eta<2/a\).

Ví dụ \(a=4\), \(w_0=2\). Khi đó \(L_0=(4/2)\cdot2^2=8\).

- \(\eta=0{,}1\): \(w_1=(1-0{,}4)2=1{,}2\); \(L_1=2\cdot1{,}2^2=2{,}88\).
- \(\eta=0{,}4\): \(w_1=(1-1{,}6)2=-1{,}2\); \(L_1=2{,}88\). Tham số qua 0 nhưng loss vẫn giảm.
- \(\eta=0{,}55\): \(w_1=(1-2{,}2)2=-2{,}4\); \(L_1=2\cdot2{,}4^2=11{,}52\), lớn hơn 8.

Trong nhiều chiều gần một cực tiểu, độ cong mạnh nhất của Hessian ảnh hưởng giới hạn learning rate của gradient descent đơn giản. Mạng nơ-ron là bài toán phi tuyến không lồi, gradient có nhiễu và optimizer như AdamW thay đổi hướng/bước theo lịch sử; **không thể lấy \(2/a\) làm learning rate chung cho một mạng sâu**. Ví dụ chỉ cung cấp trực giác: càng dốc theo một hướng, bước cập nhật quá lớn càng dễ vượt quá vùng ổn định.

## 5. Sơ đồ chẩn đoán: bắt đầu từ dấu hiệu đo được

~~~mermaid
flowchart TD
    A["Loss khác mong đợi"] --> B{"Có NaN hoặc Inf?"}
    B -->|"Có"| C["Xác định tensor đầu tiên không hữu hạn"]
    C --> D["Kiểm tra input/target, log-exp-div, AMP, gradient"]
    B -->|"Không"| E{"Loss trên batch cố định có giảm?"}
    E -->|"Không"| F["Kiểm tra nhãn, logits/loss, đồ thị gradient và optimizer"]
    F --> G["Thử overfit batch nhỏ; log grad/update norm"]
    E -->|"Có"| H{"Xu hướng train eval trên tập cố định?"}
    H -->|"Giảm"| I["So validation, metric và phân phối dữ liệu"]
    H -->|"Không giảm hoặc tăng"| J["Kiểm tra LR/schedule, gradient, scale, batch"]
    D --> K["Chỉ đổi một nguyên nhân có giả thuyết"]
    G --> K
    I --> K
    J --> K
    K --> L["Chạy lại cùng seed/split; kiểm tra trước và sau"]
~~~

Đây là **thứ tự ưu tiên**, không phải luật tuyệt đối. Khi mô hình có loss tùy chỉnh, hãy bắt đầu bằng ví dụ tính tay và kiểm tra gradient số nếu cần; khi mô hình có AMP, kiểm tra first nonfinite tensor càng sớm càng tốt.

## 6. Gỡ lỗi pipeline dữ liệu và nhãn trước khi thay optimizer

### 6.1. Kiểm tra hợp đồng dữ liệu (data contract)

Với **batch** đầu vào, in ra các thông tin sau trên một số batch đại diện, bao gồm batch cuối, lớp hiếm và mẫu dài nhất:

- Shape: [B,C,H,W] cho ảnh, [B,T,D] cho chuỗi embedding, [B] hay [B,T] cho nhãn tùy nhiệm vụ.
- Dtype: float cho logits/input liên tục; **torch.long** cho nhãn chỉ số lớp của CrossEntropyLoss.
- Range: pixel sau chuẩn hóa, log-mel/spectrogram, token IDs, missing values, giá trị padding, nhãn.
- Tỷ lệ NaN/Inf, số lượng nhãn từng lớp, số phần tử hợp lệ theo mask.
- Đúng alignment giữa \(x\) và \(y\) sau shuffle, augmentation, time shift, crop hoặc sampling.

Một phép chuẩn hóa sai (ví dụ chia ảnh uint8 cho 255 **sau** khi ép về int sai chỗ) có thể làm thông tin đầu vào gần như mất hết. Một nhãn lệch một vị trí thời gian có thể khiến loss không giảm dù mã backward hoàn toàn hợp lệ.

### 6.2. Kiểm tra hợp đồng logits và loss

| Nhiệm vụ | Đầu ra model | Target | Hàm loss điển hình | Lỗi thường gặp |
| --- | --- | --- | --- | --- |
| Phân loại đơn nhãn C lớp | Logits [B,C] | Chỉ số [B], long trong [0,C-1] | **CrossEntropyLoss** | Softmax trước CE; sai target index |
| Phân loại nhị phân một logit | Logits [B] hoặc [B,1] | Float cùng shape trong [0,1] | **BCEWithLogitsLoss** | Sigmoid hai lần; target shape broadcast sai |
| Phân loại nhiều nhãn | Logits [B,C] | Multi-hot/float [B,C] | **BCEWithLogitsLoss** | Dùng CrossEntropyLoss dù nhiều lớp đồng thời đúng |
| Hồi quy | Giá trị dự báo/target tương thích | Float cùng shape | **MSELoss**, **HuberLoss** | Target đơn vị lớn, outlier chi phối |
| Segmentation C lớp | Logits [B,C,H,W] | Long [B,H,W] | **CrossEntropyLoss** | Resize mask bằng bilinear, nhãn ngoài miền |
| Token classification | Logits [B,T,C] đổi thành shape CE hợp lệ | Long [B,T] | CE với ignore_index đúng | Pad tokens bị tính như nhãn thật |

**CrossEntropyLoss trong PyTorch đã thực hiện log-softmax nội bộ** khi target là class index. **BCEWithLogitsLoss** đã kết hợp sigmoid theo cách ổn định số. Nếu target là xác suất mềm (soft labels), cần kiểm tra contract của loss và bản thư viện, không nhét nhãn float tùy tiện vào đường dành cho class index.

### 6.3. Kiểm tra một vài giá trị loss bằng tay

Giả sử binary logit \(z=0\), \(y=1\). Ta có \(\sigma(0)=0{,}5\), nên BCE bằng:

\[
-\log(0{,}5)\approx0{,}6931.
\]

Nếu forward cho đúng z=0 nhưng code trả loss khác xa giá trị này khi **reduction='none'**, hãy xem shape, dtype, target, weights và activation đã dùng. Với **C lớp đều nhau**, logit bằng 0 cho tất cả và nhãn hợp lệ, CE theo mẫu bằng \(\log C\). Đây là test sơ bộ, không phải kỳ vọng bắt buộc cho mọi mô hình.

### 6.4. Đặt baseline của loss

Đối với bài toán phân loại cân bằng hai lớp, dự đoán ngẫu nhiên xác suất 0,5 dẫn tới CE trung bình khoảng \(\log2\approx0{,}693\). Nếu loss đứng ở ngưỡng này rất lâu, có thể là mô hình **chưa học tín hiệu**. Tuy nhiên, với class imbalance, smoothing, sample weights hay loss nhiều thành phần, baseline khác; cần tính baseline đúng theo dữ liệu và định nghĩa loss hiện tại.

## 7. Kiểm tra backward và optimizer có thực sự cập nhật

### 7.1. Thứ tự thao tác cơ bản

Một bước PyTorch thông thường:

~~~python
model.train()
optimizer.zero_grad(set_to_none=True)

logits = model(x)
loss = criterion(logits, y)
loss.backward()

optimizer.step()
~~~

Các lỗi liên quan thứ tự thao tác:

- Quên **optimizer.step()**: gradient có nhưng tham số không đổi.
- Quên **loss.backward()**: không có gradient mới để cập nhật.
- Gọi **optimizer.zero_grad()** **sau backward và trước step** trong khi không muốn xóa gradient: optimizer không còn gradient đúng.
- Sử dụng **torch.no_grad()** hoặc **detach()** quanh forward cần học: đồ thị autograd bị cắt.
- Tạo optimizer trước khi **thay mới toàn bộ module/Parameter**: optimizer vẫn giữ tham chiếu đến các tham số cũ.
- Đặt **requires_grad=False** trên tất cả tầng cần học hoặc bỏ sót tham số khi tạo optimizer.
- Dùng phép toán in-place làm thay đổi tensor cần cho backward hoặc thao tác chuyển kiểu không phù hợp.

Khi **tích lũy gradient** qua nhiều minibatch, thứ tự khác có chủ đích: chỉ zero trước một nhóm accumulation, chia loss đúng cách và step theo lịch. Nếu quên chuẩn hóa, hiệu ứng tương đương tăng thang gradient, có thể làm loss dao động/phân kỳ.

### 7.2. Đo grad norm và update norm

Với vector tham số \(\theta\) và gradient \(g\), một thước đo đơn giản là:

\[
\|g\|_2=\sqrt{\sum_i g_i^2}.
\]

Tỷ lệ cập nhật quan sát:

\[
r=\frac{\|\theta_{t+1}-\theta_t\|_2}
{\|\theta_t\|_2+\varepsilon}.
\]

Với SGD đơn giản không momentum, không weight decay, \(\Delta\theta=-\eta g\), nên \(\|\Delta\theta\|_2=\eta\|g\|_2\). Với AdamW, clipping, momentum, mixed precision, weight decay hoặc nhiều param groups, **không thể suy ra update norm chỉ bằng learning rate nhân gradient norm**.

Không có một ngưỡng update ratio tốt cho mọi mô hình. Mục đích là phát hiện cập nhật luôn bằng 0, đột biến rất lớn hoặc chênh quá nhiều giữa các tầng.

### 7.3. Đo gradient bằng code

~~~python
import math
import torch


def global_grad_norm(model):
    squared = 0.0
    for p in model.parameters():
        if p.grad is None:
            continue
        g = p.grad.detach()
        if not bool(torch.isfinite(g).all()):
            return float("nan")
        squared += g.float().square().sum().item()
    return math.sqrt(squared)


def parameter_norm(model):
    squared = 0.0
    for p in model.parameters():
        squared += p.detach().float().square().sum().item()
    return math.sqrt(squared)


def copy_trainable_parameters(model):
    return [
        p.detach().clone()
        for p in model.parameters()
        if p.requires_grad
    ]


def update_norm(model, before):
    squared = 0.0
    trainable = [p for p in model.parameters() if p.requires_grad]
    assert len(trainable) == len(before)
    for p, p_before in zip(trainable, before):
        squared += (
            p.detach().float() - p_before.float()
        ).square().sum().item()
    return math.sqrt(squared)
~~~

Đây là **công cụ chẩn đoán nhỏ**, có thể chậm nếu chạy mỗi bước trên GPU vì nhiều lệnh đồng bộ về CPU qua **item()**. Chỉ bật ở một số bước hoặc khi có dấu hiệu bất thường. Trên mô hình lớn/phân tán, cần cơ chế logging hiệu quả và cộng chuẩn qua các shard/thiết bị đúng cách.

Sau khi chạy backward, có thể ghi:

~~~python
before = copy_trainable_parameters(model)
g_norm = global_grad_norm(model)
p_norm = parameter_norm(model)

optimizer.step()
step_norm = update_norm(model, before)

print({
    "gradient_norm": g_norm,
    "parameter_norm_before_step": p_norm,
    "update_norm": step_norm,
    "relative_update": step_norm / (p_norm + 1e-12),
})
~~~

Phần này giả định **model, optimizer và backward đã được thiết lập ở các dòng trước**, và các bản sao tham số phải được lấy **ngay trước step**. Không gọi đồng thời đoạn step này với một bước optimizer.step() khác, nếu không sẽ vô tình cập nhật hai lần.

## 8. Thí nghiệm then chốt: thử overfit một minibatch nhỏ

**Một trong những phép thử mạnh nhất khi loss không giảm** là bỏ augmentation, tắt random sampling phức tạp, chọn một batch nhỏ 8–32 mẫu có nhãn chắc chắn rồi lặp học chính batch đó.

Kỳ vọng với mô hình đủ khả năng và dữ liệu/nhãn nhất quán: training loss trên batch nhỏ giảm mạnh và có thể gần 0 (trừ khi có ràng buộc mạnh, nhãn nhiễu, loss vốn có chặn dưới hoặc nhiệm vụ khó). Nếu không học nổi batch này, chưa cần thử nhiều mô hình lớn; hãy kiểm tra forward, loss, gradient, optimizer, đầu vào và learning rate.

### 8.1. Ví dụ PyTorch chạy độc lập với dữ liệu tổng hợp

Ví dụ nhị phân đơn giản: 32 vector 2 chiều, nhãn tạo từ một đường thẳng. Đây là dữ liệu tổng hợp nên người học không cần dataset ngoài.

~~~python
import torch
from torch import nn

torch.manual_seed(17)

generator = torch.Generator().manual_seed(101)
x = torch.randn(32, 2, generator=generator)

# Nhãn do một quy tắc xác định; không có nhiễu gán nhãn.
y = (x[:, 0] + 0.7 * x[:, 1] > 0).long()

model = nn.Sequential(
    nn.Linear(2, 16),
    nn.Tanh(),
    nn.Linear(16, 2),
)

optimizer = torch.optim.AdamW(
    model.parameters(), lr=0.02, weight_decay=0.0
)
criterion = nn.CrossEntropyLoss()

history = []
for step in range(201):
    model.train()
    optimizer.zero_grad(set_to_none=True)

    logits = model(x)
    loss = criterion(logits, y)
    assert torch.isfinite(loss), "Loss is not finite"

    loss.backward()

    if step % 20 == 0:
        with torch.no_grad():
            acc = (logits.argmax(dim=1) == y).float().mean().item()
        history.append((step, loss.item(), acc))

    optimizer.step()

for step, batch_loss, batch_acc in history:
    print(step, round(batch_loss, 4), round(batch_acc, 3))
~~~

**Lưu ý cách đọc:** log được ghi **trước optimizer.step() tại mỗi bước**. Mô hình có thể không đạt đúng 100% mọi lần chạy/phiên bản, nhưng phải có xu hướng học được quy tắc đơn giản. Không dùng batch này để chọn mô hình tối ưu trên test; đây chỉ là bài **smoke test** cho đường huấn luyện.

Nếu loss vẫn không giảm, thử lần lượt:

1. Tắt augmentation, dropout và các thành phần stochastic không bắt buộc.
2. Kiểm tra shape/target và loss thủ công trên vài mẫu.
3. In gradient norm, phần trăm gradient bằng 0/None, update norm sau step.
4. Thử vài learning rate khác nhau theo thang log (ví dụ \(10^{-4},10^{-3},10^{-2}\)) trên cùng dữ liệu, không sửa 5 tham số cùng lúc.
5. Kiểm tra model.train(), lệnh detach/no_grad, leaf parameters và tham số trong optimizer.
6. Kiểm tra sai lệch giữa input và target do shuffle, index, slicing hay label encoding.

Không nên mặc định tăng độ lớn mạng để “giải cứu” quy trình chưa học nổi một batch nhỏ.

## 9. Learning rate, schedule và động lực cập nhật

### 9.1. Learning rate quá cao

Triệu chứng có thể gồm:

- Loss trung bình tăng rộng hoặc tăng vọt ngay sau vài bước.
- Gradient/activation nhiều tầng tăng nhanh; update ratio lớn bất thường.
- Bước tăng loss tương ứng với đỉnh schedule hoặc sau khi warmup kết thúc.
- Khi hạ learning rate đủ nhiều, cùng thí nghiệm trở nên ổn định hơn.

**Cách thử:** giảm learning rate theo hệ số 3–10, giữ nguyên seed, batch, data split, optimizer, initialization và số bước. So loss tại cùng số **optimizer steps**, không chỉ cùng epoch nếu batch size khác. Có thể dùng LR range test trên một bản sao model mới với cơ chế rollback và log cẩn thận, nhưng kết quả chỉ là gợi ý chọn vùng học, không phải bảo đảm.

### 9.2. Learning rate quá thấp

Dấu hiệu có gradient hữu hạn nhưng norm cập nhật rất nhỏ và loss thay đổi rất chậm. Kiểm tra LR thật trong param groups, scheduler state, thứ tự gọi **optimizer.step()** và **scheduler.step()**, số bước warmup và giá trị floor.

~~~python
learning_rates = [group["lr"] for group in optimizer.param_groups]
print("Learning rates by group:", learning_rates)
~~~

Ví dụ scheduler có thể hạ learning rate gần 0 sau vài epoch do **gọi scheduler.step() theo batch thay vì theo epoch** hoặc ngược lại, tùy contract của scheduler. Không có một thứ tự scheduler chung cho mọi implementation; phải tuân theo API và đơn vị bước của scheduler đang dùng.

### 9.3. Batch size và nhiễu stochastic gradient

Với các mẫu độc lập, gradient minibatch:

\[
g_B=\frac1B\sum_{i=1}^{B}g_i
\]

có độ biến thiên thường giảm khi B tăng (xấp xỉ \(1/B\) về phương sai theo các giả định độc lập/tương đương). Do đó batch nhỏ thường tạo batch loss và gradient nhấp nhô hơn. Nhưng tăng batch size **không sửa dữ liệu sai nhãn hoặc optimizer không cập nhật**; batch lớn có thể làm thay đổi hiệu năng tổng quát hóa, số bước mỗi epoch và tài nguyên.

Nếu batch thay đổi, chú ý các thành phần phụ thuộc batch như **BatchNorm**, cách chuẩn hóa gradient, loss reduction và learning-rate schedule. Một quy tắc scale LR theo batch chỉ là **heuristic** dưới điều kiện nhất định, không phải quy luật cho mọi mô hình/optimizer.

### 9.4. Optimizer và weight decay

Các optimizer khác nhau xử lý gradient khác nhau:

- **SGD:** cập nhật theo gradient minibatch, có thể dùng momentum để làm mượt một phần hướng cập nhật.
- **Adam/AdamW:** dùng ước lượng moment bậc một và bậc hai để điều chỉnh cập nhật theo từng tham số.
- **AdamW:** áp dụng weight decay tách biệt theo cách định nghĩa của optimizer, khác việc đơn giản cộng một hạng \(L_2\) vào loss trong nhiều trường hợp adaptive optimization.

Cùng một learning rate số học **không mang ý nghĩa cập nhật tương đương** giữa SGD và AdamW. Thay optimizer trong lúc chẩn đoán cũng thay động lực học; chỉ nên làm khi đã ghi lý do và giữ các yếu tố khác đủ công bằng. Weight decay quá mạnh có thể làm tham số/biểu diễn thu nhỏ và underfit, nhưng không nên kết luận như vậy chỉ từ một đường loss.

## 10. Gradient clipping: hữu ích nhưng không phải cách sửa tổng quát

Nếu gradient norm tăng đột biến, **gradient norm clipping** giới hạn độ lớn gradient:

\[
\tilde g=g\cdot \min\left(1,\frac{c}{\|g\|_2+\varepsilon}\right),
\]

trong đó \(c>0\) là ngưỡng clipping. Với gradient nhỏ hơn ngưỡng, về ý tưởng gradient được giữ nguyên; khi vượt ngưỡng, nó được co lại.

~~~python
optimizer.zero_grad(set_to_none=True)
loss = criterion(model(x), y)
loss.backward()

norm_before_clip = torch.nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0,
    error_if_nonfinite=True,
)
optimizer.step()
~~~

Hàm **clip_grad_norm_** trả norm trước clipping để phục vụ logging. **error_if_nonfinite=True** làm lộ vấn đề khi tổng norm không hữu hạn, thay vì tiếp tục một cách âm thầm. Giá trị 1.0 chỉ là minh họa, cần phù hợp với mô hình và gradient thực.

Các giới hạn:

- Clipping có thể giảm spike do gradient bùng nổ, đặc biệt trong mạng recurrent hoặc các mạng có bước tối ưu không ổn định.
- Nếu learning rate quá lớn, **cập nhật vẫn có thể quá mạnh** dù gradient bị clip; clipping không thay thế việc chọn LR.
- Nếu gradient gần 0 hoặc đường autograd bị cắt, clipping không tạo ra tín hiệu học mới.
- Nếu batch chứa NaN/Inf, không dùng clipping để “che” lỗi; tìm tensor lỗi trước.
- Với gradient accumulation, thực hiện clipping **sau khi tích lũy các gradient cần thiết**, không mặc định clip từng minibatch riêng.
- Với mixed precision và gradient scaling, phải **unscale_ trước khi clip**, theo đúng quy trình AMP.

## 11. NaN/Inf: xác định điểm hỏng đầu tiên

### 11.1. Nguồn lỗi số học thường gặp

| Phép toán hoặc điều kiện | Nguy cơ | Cách phòng ngừa phù hợp |
| --- | --- | --- |
| \(\log x\) khi \(x\le0\) | NaN hoặc -Inf | Kiểm tra miền, dùng loss ổn định như BCEWithLogits |
| Chia cho 0 hoặc số rất nhỏ | Inf hoặc giá trị cực lớn | Mẫu số có epsilon mang ý nghĩa toán học phù hợp |
| \(\exp(z)\) với \(z\) lớn | Overflow | logsumexp/log_softmax thay vì tự exp rồi log |
| Căn số âm | NaN | Kiểm tra miền hợp lệ, clamp chỉ khi lý thuyết cho phép |
| Standard deviation bằng 0 | Chia cho 0 khi chuẩn hóa | Xử lý đặc trưng hằng, epsilon ở đúng vị trí |
| float16 và giá trị quá lớn/nhỏ | Overflow/underflow, mất chính xác | AMP có scaling, kiểm soát dtype và phép toán nhạy |
| Gradient bùng nổ qua nhiều bước | Tham số trở thành không hữu hạn | Giảm LR, clip và xem cấu trúc mạng |
| Batch hỏng chứa NaN từ dữ liệu | Lây NaN qua forward | Kiểm tra data contract trước model |

**Ví dụ log-softmax ổn định:** thay vì tính **torch.log(torch.softmax(logits, dim=-1))**, ưu tiên **torch.log_softmax(logits, dim=-1)**. Với softmax CE dùng class index, ưu tiên **torch.nn.CrossEntropyLoss** thay vì tự viết exp/log thiếu ổn định.

### 11.2. Kiểm tra tensor từng điểm

~~~python
import torch


def check_finite(name, tensor):
    if tensor is None:
        return
    if not bool(torch.isfinite(tensor).all()):
        raise FloatingPointError(f"{name} has NaN or Inf")


check_finite("input", x)
check_finite("target", y.float())  # Dùng float để kiểm tra finite.
logits = model(x)
check_finite("logits", logits)
loss = criterion(logits, y)
check_finite("loss", loss)

optimizer.zero_grad(set_to_none=True)
loss.backward()

for name, p in model.named_parameters():
    if p.grad is not None:
        check_finite(f"grad:{name}", p.grad)
~~~

Đoạn này **giả định model, optimizer, criterion, x và y đã có trước**, chỉ phục vụ chẩn đoán và chưa gọi optimizer.step(). Nếu gradient không hữu hạn ngay khi backward, có thể tạm bật:

~~~python
with torch.autograd.detect_anomaly():
    loss = criterion(model(x), y)
    loss.backward()
~~~

**Anomaly detection** có overhead đáng kể, nên sử dụng trên một batch nhỏ để định vị operation backward gây lỗi, không bật thường xuyên trong huấn luyện dài. Nó cũng không bảo đảm phát hiện mọi lỗi ngữ nghĩa như nhãn sai hay gradient hữu hạn nhưng cập nhật nhầm.

Nếu lỗi chỉ xảy ra ở batch cụ thể, lưu **ID hoặc hash của mẫu** được phép lưu, các thống kê đầu vào và seed; khi dữ liệu nhạy cảm, tránh log nội dung mẫu gốc không được phép.

### 11.3. AMP và gradient scaling

Trên GPU, automatic mixed precision (AMP) thường dùng các phép tính với độ chính xác hỗn hợp để tăng throughput. Với float16, dải giá trị và độ chính xác hạn chế có thể làm **overflow/underflow**. Gradient scaling giúp giảm nguy cơ gradient nhỏ bị underflow; GradScaler có thể phát hiện gradient không hữu hạn và **bỏ qua optimizer step** trong những trường hợp được thiết kế.

Quy trình khái niệm khi dùng scaler với float16:

1. Dùng autocast phù hợp để tính forward và loss.
2. Gọi **scaler.scale(loss).backward()**.
3. Nếu cần clipping hoặc kiểm tra gradient đã unscale, gọi **scaler.unscale_(optimizer)**.
4. Clip/kiểm tra gradient.
5. Gọi **scaler.step(optimizer)**, rồi **scaler.update()**.

**Không** gọi optimizer.step() thêm một lần sau scaler.step(). Với bfloat16, chính sách scaling có thể khác vì dải số mũ rộng hơn float16; kiểm tra tài liệu phiên bản PyTorch đang dùng. Lúc debug, có thể thử tắt AMP trong một run ngắn để xem nguồn NaN/Inf có liên quan precision hay không; đừng cho rằng AMP là nguyên nhân duy nhất nếu lỗi vẫn xuất hiện với float32.

## 12. Train và evaluation: khi loss “xấu” vì đo sai

### 12.1. Chuyển đúng chế độ

Trong PyTorch:

~~~python
model.train()
# Forward/backward/cập nhật trên train.

model.eval()
with torch.no_grad():
    # Chỉ đo loss/metric trên tập cố định.
    validation_logits = model(x_val)
    validation_loss = criterion(validation_logits, y_val)
~~~

**model.eval()** điều chỉnh hành vi của Dropout/BatchNorm; **torch.no_grad()** tắt việc xây đồ thị cho gradient. Hai cơ chế không thay thế nhau.

Nếu đo train loss lúc model.train() (có dropout) và validation loss lúc model.eval(), hai giá trị dùng **chế độ khác nhau**. Training augmentation và các loại regularization còn làm bài toán train khó hơn, nên không phải lúc nào train loss cũng thấp hơn validation loss.

Muốn so đúng cùng kiểu phép đo, có thể định kỳ đánh giá cả **train-eval loss** và **validation-eval loss** ở chế độ eval, với preprocessing phù hợp; không thay thế train loss cần log trong loop.

### 12.2. Không so loss có định nghĩa khác nhau

Ví dụ training loss có:

\[
L_{\mathrm{train,total}}
=L_{\mathrm{task}}+\lambda L_{\mathrm{regularization}},
\]

trong khi validation chỉ ghi \(L_{\mathrm{task}}\). So hai đường này mà không ghi cách tính sẽ gây nhầm. Tương tự, CrossEntropyLoss với label smoothing trong train và CE không smoothing ở validation có thể tạo hai thang không trực tiếp so bằng nhau.

Với weighted loss, cần ghi class weights và reduction; nếu không, “loss dao động” có thể đơn giản do một số batch chứa nhiều mẫu hiếm được gán trọng số lớn.

### 12.3. Phân biệt giảm loss với cải thiện mục tiêu

Ví dụ phân loại: dự đoán đúng nhưng xác suất tăng từ 0,51 lên 0,95 có thể làm CE giảm đáng kể mà accuracy giữ nguyên. Ngược lại, một vài mẫu đổi đúng/sai gần ngưỡng có thể làm accuracy biến động dù CE trung bình không thay đổi nhiều. Trong nhận dạng âm thanh/văn bản, token-level CE giảm chưa chắc WER/BLEU hoặc chất lượng sinh tăng tương ứng. Phải luôn nhìn **metric đích** bên cạnh loss.

## 13. Đặc thù theo miền dữ liệu

| Miền | Triệu chứng liên quan | Cần kiểm tra |
| --- | --- | --- |
| **Ảnh/CNN** | Loss spike khi augmentation hoặc batch nhỏ; BatchNorm nhiễu | Mean/std theo kênh; mask segmentation; crop/flip có giữ nhãn; BatchNorm với batch nhỏ |
| **Âm thanh** | NaN khi log spectrogram; loss phụ thuộc độ dài utterance | log năng lượng với epsilon hợp lệ; sample rate; padding/mask; độ dài và nhãn alignment |
| **Văn bản/Transformer** | CE không giảm; attention NaN; token loss dao động theo chuỗi | target shift; padding ignore_index; attention mask; causal mask; độ dài sequence; softmax ổn định |
| **Chuỗi thời gian** | Loss lớn do đơn vị hoặc outlier; validation xấu dù train giảm | Scale từng kênh; mốc thời gian; horizon; rò rỉ tương lai; sự đổi phân phối |
| **Đồ thị/GNN** | Gradient lớn theo bậc nút; oversmoothing; loss phân kỳ khi aggregation sum | Chuẩn hóa adjacency/aggregation, node degree, self-loop, mask nhãn, message-passing depth |

**Ảnh:** với segmentation, một mask chứa chỉ số lớp ngoài \([0,C-1]\) hoặc bị resize bằng nội suy sinh lớp không hợp lệ có thể gây lỗi CE. Một augmentation đúng shape nhưng đảo nghĩa nhãn có thể khiến loss đứng yên.

**Âm thanh:** log-mel spectrogram có thể tạo \(-\infty\) nếu lấy log từ năng lượng bằng 0; phải xử lý miền số ở bước tiền xử lý. Khi có sequence padding, loss trên frame/token phải dùng mask phù hợp, tránh tính nhãn đệm như tín hiệu thật.

**Văn bản:** mô hình causal language modeling cần logits/targets **lệch đúng một token** theo mục tiêu dự đoán token tiếp theo. Lỗi mask attention có thể gây leakage hoặc attention tới các vị trí không hợp lệ; nếu một hàng attention bị mask toàn bộ, phép softmax trên các giá trị \(-\infty\) có thể trở thành NaN.

**Chuỗi thời gian:** scaling fit toàn bộ dữ liệu có thể làm metric validation/test không còn độc lập. Việc loss tăng trên phân phối mới cũng có thể phản ánh **concept drift**, không phải lỗi optimizer.

**Đồ thị:** GNN dùng tổng thông điệp từ láng giềng có thể sinh biểu diễn lớn tại các nút bậc cao; cần xem chuẩn hóa, độ sâu, rescaling và per-degree metric. Một phép chia train/test nút hoặc cạnh sai còn có thể gây đánh giá lạc quan quá mức.

## 14. Thí nghiệm đối chứng: sửa một nguyên nhân tại một thời điểm

### 14.1. Quy trình ưu tiên

1. **Lưu lại cấu hình đang lỗi:** seed, commit/version code, dataset/split, optimizer, LR, batch, loss reduction, scheduler, precision, hardware và log.
2. **Phân loại triệu chứng** bằng train-batch loss, train-eval loss trên tập cố định, validation loss/metric, NaN counter.
3. **Chặn các lỗi hiển nhiên:** input/label hữu hạn, shape/dtype, target alignment, optimizer tham chiếu đúng parameters, update norm khác 0.
4. **Overfit batch nhỏ** để cô lập dòng gradient khỏi tính phức tạp của toàn bộ dataset.
5. Nếu overfit được, **thử thay một yếu tố**: learning rate, schedule, batch, preprocessing, weight decay, clipping, AMP hoặc augmentation.
6. Đánh giá sau **cùng số optimizer steps**, cùng split và cùng metric; báo tác dụng, độ biến thiên seed và chi phí.
7. Chỉ kết luận nguyên nhân khi thay đổi có **dấu hiệu phù hợp giả thuyết** và kết quả lặp lại đủ tin cậy.

### 14.2. Bảng ablation minh họa giả định

**Tất cả số dưới đây là giả định phục vụ diễn giải**, không phải kết quả chạy mô hình ở mục 8. Giả sử 5 seed của một MLP trên cùng tập train/validation và cùng số bước:

| Cấu hình | Train-eval loss cuối ↓ | Validation loss ↓ | Run phân kỳ/5 | Nhận xét thăm dò |
| --- | ---: | ---: | ---: | --- |
| AdamW, LR=0,1 | 2,9 ± 1,4 | 3,2 ± 1,5 | 3 | Nhiều run tăng loss mạnh |
| AdamW, LR=0,01 | 0,31 ± 0,04 | 0,39 ± 0,05 | 0 | Xu hướng ổn định hơn |
| AdamW, LR=0,001 | 0,78 ± 0,09 | 0,82 ± 0,10 | 0 | Có thể chưa học đủ số bước |
| AdamW, LR=0,01 + clip 1,0 | 0,33 ± 0,05 | 0,40 ± 0,06 | 0 | Clipping chưa cho cải thiện rõ |

Bảng gợi ý: trong **thiết lập minh họa**, LR=0,1 dễ bất ổn, LR=0,001 có thể quá chậm dưới ngân sách đã cho, LR=0,01 hoạt động tốt. Tuy nhiên, nguyên nhân cuối cần xác minh bằng **đường learning rate, gradient/update norm, thống kê từng batch và kết quả nhiều seed**. Mean ± SD không phải CI 95%. Đừng chọn cấu hình theo test rồi dùng test làm bằng chứng độc lập.

### 14.3. Log tối thiểu cho một run

| Nhóm | Trường cần ghi | Đơn vị/quy ước |
| --- | --- | --- |
| Tiến trình | epoch, global step, samples/tokens seen | Bước optimizer, không nhầm batch với step khi accumulation |
| Loss | batch train, epoch train, train-eval, validation | Reduction và mẫu số |
| Optimizer | LR của từng param group, weight decay, scheduler phase | Giá trị thực đang dùng |
| Gradient | global norm trước/sau clip, tỷ lệ nonfinite/None | Mỗi vài bước hoặc khi lỗi |
| Tham số | weight norm, update norm/ratio | Đo sau đúng một optimizer step |
| Dữ liệu | ID batch hợp lệ, nhãn, min/max/mean/std, NaN count | Không log nội dung nhạy cảm |
| Evaluation | metric chính, metric theo nhóm, gap train–val | Đánh giá cố định |
| Môi trường | seed, framework, precision, device, code/data version | Dùng để chạy lại |

Đối với dữ liệu lớn, không nên dump toàn bộ tensor ra log; giữ các thống kê có giá trị và mẫu lỗi được phép truy cập theo chính sách dữ liệu. Với hệ phân tán, cần phân biệt **global loss**, **per-rank loss**, effective batch size và bước optimizer thực sự.

## 15. Bài tập tình huống và tự đối chiếu

Đọc từng tình huống, đưa ra **giả thuyết ưu tiên**, **phép đo kiểm chứng** và **thay đổi nhỏ nhất** trước khi xem đáp án.

### Câu hỏi

1. Với \(L(w)=2w^2\), \(w_0=2\) và gradient descent, tính \(w_1,L_1\) cho \(\eta=0{,}1\) và \(\eta=0{,}55\). Trường hợp nào cho loss tăng?
2. Batch training loss dao động quanh 0,3–0,6 nhưng **train-eval loss** trên cùng tập cố định giảm đều và validation accuracy tăng. Có nên coi đó là phân kỳ và giảm learning rate ngay không?
3. Mô hình BCE nhị phân trả một logit mỗi mẫu, nhưng code dùng **Sigmoid** trong model rồi truyền tiếp vào **BCEWithLogitsLoss**. Sai gì, và nên sửa như thế nào?
4. Trong một mô hình MLP, grad norm của mọi tham số cần học luôn bằng 0 hoặc None dù loss vẫn có giá trị. Nêu ít nhất ba vị trí phải kiểm tra trước khi thay kiến trúc.
5. Model có gradient hữu hạn nhưng parameter update norm luôn bằng 0 sau **optimizer.step()**. Có thể do những nguyên nhân nào?
6. Một chuỗi Transformer chỉ xuất hiện NaN khi đầu vào có nhiều padding; với một query, tất cả vị trí key đều bị che bởi \(-\infty\). Giải thích nguy cơ và hướng xử lý.
7. Đường train loss thấp dần, validation loss tăng sau epoch 10, còn train accuracy tiếp tục tăng. Đây có nhất thiết là lỗi thuật toán gradient descent không? Cần kiểm tra gì?
8. Dự án đổi từ batch size 32 sang 256 và giữ cùng số epoch, sau đó so learning curve theo epoch và kết luận mô hình mới học chậm hơn. So sánh như vậy đã công bằng chưa?
9. Với mixed precision, nhóm gọi **clip_grad_norm_** trước **scaler.unscale_**. Vấn đề nào xảy ra?
10. Trong segmentation, 90% ảnh có mask rỗng và augmentation crop có thể làm biến mất toàn bộ đối tượng; training loss giảm nhưng recall tổn thương nhỏ trên validation thấp. Cần kiểm tra gì ngoài optimizer?
11. Một run có LR=0,01 hội tụ, LR=0,1 xuất hiện NaN tại bước 15. Có thể kết luận learning rate là nguyên nhân duy nhất không? Thiết kế phép kiểm chứng.
12. Vì sao việc kiểm tra **một batch cố định** quan trọng hơn nhìn một vài điểm batch loss ngẫu nhiên khi khoanh vùng lỗi tối ưu?

### Tự đối chiếu

1. Vì \(a=4\), \(w_1=(1-4\eta)w_0\). Với \(\eta=0{,}1\): \(w_1=1{,}2\), \(L_1=2(1{,}2)^2=2{,}88\). Với \(\eta=0{,}55\): \(w_1=-2{,}4\), \(L_1=2(2{,}4)^2=11{,}52\). So \(L_0=8\), chỉ trường hợp 0,55 tăng loss.
2. **Không nhất thiết.** Dao động minibatch có thể do batch khác độ khó, shuffle và augmentation. Train-eval giảm và validation metric tăng là bằng chứng đang học; tiếp tục theo dõi trend và các spike bất thường.
3. BCEWithLogitsLoss **cần logits thô** và đã tự kết hợp sigmoid. Bỏ Sigmoid trước loss, chỉ sigmoid ở bước suy luận khi cần xác suất; kiểm tra target float cùng shape.
4. Kiểm tra **requires_grad**, loss có được kết nối với forward hay bị detach/no_grad, các tham số đưa vào optimizer, thứ tự zero_grad/backward/step, hàm kích hoạt làm gradient 0 và việc in grad đúng thời điểm (sau backward, trước zero).
5. Có thể optimizer tham chiếu tham số cũ, LR=0, optimizer.step không được gọi đúng, gradient bằng 0/None, update quá nhỏ so với dtype, hoặc có cơ chế skip step như AMP overflow. Kiểm tra param groups, bản sao tham số trước/sau và log actual step.
6. Softmax của toàn bộ logits \(-\infty\) có dạng \(0/0\) sau chuẩn hóa và có thể tạo NaN. Sửa mask để mỗi hàng có ít nhất một vị trí key hợp lệ hoặc dùng cơ chế attention xử lý row-all-masked theo contract, loại bỏ/đánh dấu query padding đúng quy tắc; không cho phép nhìn future trái mục tiêu.
7. Không nhất thiết: đây có thể là **overfitting**, shift, sai quy trình eval hoặc regularization. Kiểm tra split, leakage, model.eval(), loss reduction, metric theo lớp; thử early stopping/regularization khi phù hợp.
8. **Chưa công bằng.** Batch 256 thường tạo ít optimizer steps mỗi epoch hơn batch 32 nếu số mẫu như nhau. So theo số bước, số mẫu/token đã thấy, ngân sách thời gian và LR schedule; kiểm tra BatchNorm và effective batch.
9. Gradient vẫn đang được nhân **scale factor** nên clipping trên giá trị đã scale tạo ngưỡng không đúng; phải gọi **scaler.unscale_(optimizer)** rồi mới clip, trước **scaler.step(optimizer)**.
10. Kiểm tra nhãn mask/ignore_index, sự đồng bộ crop–mask, tỷ lệ crop làm mất đối tượng, class imbalance, sampling, per-class recall và metric theo kích thước vùng. Loss tổng giảm có thể nhờ dự đoán lớp nền nhiều hơn, không đạt nhiệm vụ phát hiện tổn thương nhỏ.
11. LR có thể là yếu tố kích hoạt nhưng NaN cũng có thể xuất phát từ batch lỗi, precision hoặc phép toán số học. Lặp cùng seed/split, ghi first nonfinite tensor ở bước 15, chạy float32 không AMP trên batch đó và thử giảm LR riêng biệt. Nếu nguyên nhân phù hợp và lặp lại, mới kết luận trong phạm vi thí nghiệm.
12. Cùng batch loại bớt thay đổi dữ liệu giữa các bước, giúp xem mô hình có thật sự giảm loss trên một hàm gần cố định và backward/optimizer có hoạt động không. Nó không chứng minh khả năng tổng quát hóa, nhưng rất hữu ích để phân biệt **lỗi pipeline** với **nhiễu do sampling**.

## 16. Checklist chẩn đoán loss trước khi tăng độ phức tạp mô hình

- [ ] Đã phân biệt batch loss, epoch train loss, train-eval loss và validation loss; cách tổng hợp không sai mẫu số.
- [ ] Đã kiểm tra input, target, mask, logits, dtype, range và NaN/Inf trên các batch đại diện.
- [ ] Loss phù hợp với nhiệm vụ; không sigmoid/softmax hai lần; reduction và class weights được ghi rõ.
- [ ] Optimizer tham chiếu đúng parameters; requires_grad, backward, zero_grad và step đúng thứ tự.
- [ ] Đã thử overfit một minibatch nhỏ, có quan sát grad norm và update norm.
- [ ] Learning rate thực, lịch warmup/decay, số optimizer steps và effective batch size được ghi lại.
- [ ] Nếu có clipping, đã biết lý do chọn ngưỡng; nếu có AMP, unscale trước khi clip và biết khi nào step bị skip.
- [ ] Đã xác định tensor đầu tiên không hữu hạn, không chỉ xử lý triệu chứng ở loss cuối.
- [ ] Validation dùng model.eval(), preprocessing nhất quán và tập dữ liệu độc lập; không dùng test để tuning.
- [ ] Mỗi lần sửa chỉ thay một biến có giả thuyết; so cùng split, seed, ngân sách và log đủ chi tiết.
- [ ] Kết luận được hỗ trợ bằng loss trên tập cố định, metric mục tiêu, nhiều seed khi cần và chi phí tính toán.

**Kết luận:** Loss dao động không tự động nghĩa là tối ưu thất bại; loss không giảm không tự động nghĩa là cần mô hình lớn hơn; NaN/Inf không tự động nghĩa là learning rate quá lớn. Chẩn đoán hiệu quả dựa trên **phân loại triệu chứng, kiểm tra hợp đồng dữ liệu/loss, xác nhận gradient–tham số thật sự cập nhật, đối chứng batch cố định và ablation có kiểm soát**. Chính những phép đo này giúp so sánh kiến trúc và phương pháp tối ưu trong học sâu dựa trên bằng chứng thay vì suy đoán.
