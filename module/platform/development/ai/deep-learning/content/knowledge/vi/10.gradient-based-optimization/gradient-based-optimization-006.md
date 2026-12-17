# Thiết lập learning rate và thực hiện learning rate range test

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Dù dùng CNN, MLP, Transformer hay GNN, quá trình huấn luyện đều cần một quy tắc dùng gradient để cập nhật trọng số. **Learning rate** (tốc độ học, ký hiệu \(\eta\)) là một trong những siêu tham số ảnh hưởng mạnh nhất đến tốc độ và độ ổn định của quá trình cập nhật ấy.

Learning rate quá nhỏ có thể khiến loss giảm chậm đến mức chưa thấy tiến bộ trong ngân sách huấn luyện. Learning rate quá lớn có thể khiến quá trình tối ưu dao động, loss tăng, gradient/activation trở nên không hữu hạn hoặc mô hình không hội tụ. **Learning rate range test** (LR range test, thường gọi *LR finder*) là một thử nghiệm ngắn trên **tập train**: tăng dần LR trong một khoảng rộng, ghi lại loss, rồi dùng đường cong để đề xuất **vùng LR cần kiểm tra tiếp bằng validation**.

> **Nguyên tắc:** LR range test giúp **khoanh vùng giá trị đáng thử**, không tự chứng minh một LR là tối ưu. Chỉ nên chọn cấu hình chính thức sau khi thử huấn luyện ổn định, đánh giá trên validation và giữ test ngoài vòng lựa chọn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích LR trong SGD, momentum và các optimizer thích nghi như Adam/AdamW; phân biệt LR với độ lớn gradient và số lần cập nhật tham số.
2. Nhận biết các dấu hiệu LR quá thấp, quá cao; hiểu vai trò của quy mô dữ liệu, batch, loss, normalization, warmup và weight decay.
3. Thiết kế LR range test tăng **theo cấp số nhân** từ \(\eta_{\min}\) đến \(\eta_{\max}\), biết cách ghi và làm trơn loss.
4. Đọc đồ thị **loss theo LR trên trục log**, nhận biết vùng giảm nhanh, vùng thấp và vùng mất ổn định.
5. Chạy một LR range test bằng PyTorch **không phá hỏng trạng thái mô hình dùng để train**, rồi kiểm chứng LR ứng viên trên validation.
6. Điều chỉnh LR khi dùng gradient accumulation, scheduler, mixed precision và huấn luyện phân tán; báo cáo phép so sánh tái lập được.

## 1. Learning rate điều khiển điều gì?

### 1.1. Gradient descent và SGD

Gọi \(\theta_t\) là tập trọng số ở bước cập nhật \(t\), \(L(\theta)\) là loss, \(g_t=\nabla_\theta L(\theta_t)\) là gradient. Với SGD không momentum:

\[
\boxed{\theta_{t+1}=\theta_t-\eta_t g_t.}
\]

Ở đây \(\eta_t>0\) là learning rate của **optimizer update thứ \(t\)**. Độ lớn bước cập nhật bằng \(\eta_t\lVert g_t\rVert\) trong dạng SGD đơn giản, do đó **cùng một LR nhưng gradient khác nhau có thể tạo ra bước cập nhật rất khác**.

Một ví dụ một chiều: \(\theta_t=2\), \(g_t=3\).

| LR | Phép cập nhật SGD | Trọng số mới |
|---:|---|---:|
| 0,001 | \(2-0{,}001\times3\) | 1,997 |
| 0,1 | \(2-0{,}1\times3\) | 1,7 |
| 1,0 | \(2-1\times3\) | -1 |

LR không có một ngưỡng “lớn” hay “nhỏ” tuyệt đối cho mọi mô hình: còn phụ thuộc độ cong bề mặt loss, thang đặc trưng, cách chuẩn hóa target, gradient clipping và optimizer.

Ví dụ với hàm mục tiêu đơn giản:

\[
f(\theta)=\frac{1}{2}(\theta-3)^2,\qquad
g(\theta)=\theta-3.
\]

Cập nhật SGD dẫn đến sai số:

\[
\theta_{t+1}-3=(1-\eta)(\theta_t-3).
\]

Trong bài toán bậc hai lý tưởng **một chiều** này, sai số tiến về 0 khi \(0<\eta<2\); nếu \(\eta>2\), độ lớn sai số tăng. Đây là minh họa cho **độ ổn định phụ thuộc độ cong**, không phải lời khuyên dùng LR gần 2 cho mạng nơ-ron thực.

### 1.2. Với momentum, Adam và AdamW

SGD có momentum tích lũy thông tin về các gradient trước đó, nên vector cập nhật không đơn giản là gradient hiện tại. Adam và AdamW duy trì **ước lượng moment bậc một, bậc hai** rồi chuẩn hóa từng tọa độ cập nhật, thường có dạng khái quát:

\[
\Delta\theta_t\approx
-\eta_t\frac{\widehat m_t}{\sqrt{\widehat v_t}+\varepsilon},
\]

chưa tính các thành phần như **weight decay**. LR vẫn là hệ số tỷ lệ quan trọng, nhưng không thể lấy \(\eta\lVert g\rVert\) làm độ lớn bước cập nhật chính xác cho mọi optimizer.

Với **AdamW**, weight decay được tách khỏi gradient của loss và thường áp dụng trong mỗi lần `optimizer.step()`. Vì vậy, thay LR hay số optimizer steps có thể làm **cả quỹ đạo tối ưu lẫn mức co trọng số** thay đổi. Adam, AdamW, SGD có momentum và các optimizer khác **không dùng chung một LR tối ưu mặc định**.

| Thành phần | Quyết định chính | Có thay thế LR không? |
|---|---|---|
| **Learning rate** | Quy mô bước cập nhật theo quy tắc optimizer | Không |
| **Momentum / moments** | Kết hợp lịch sử gradient; thay hướng và tỷ lệ từng tọa độ | Không |
| **Weight decay** | Regularization trên tham số, tùy optimizer | Không |
| **Gradient clipping** | Giới hạn gradient hoặc norm của gradient trước cập nhật | Không |
| **Batch size** | Số mẫu đóng góp gradient; ảnh hưởng nhiễu và số update | Không |
| **Scheduler** | Thay đổi LR theo update/epoch hoặc metric | Dùng **cùng** LR, nhưng theo một lịch |

## 2. Dấu hiệu learning rate chưa phù hợp

Không có một triệu chứng nào chứng minh chắc chắn nguyên nhân là LR. Tuy nhiên, các quan sát sau giúp đặt giả thuyết kiểm tra.

| Quan sát khi train | Giả thuyết liên quan LR | Những nguyên nhân khác cần kiểm tra |
|---|---|---|
| Train loss giảm rất chậm, gradient hữu hạn | LR có thể quá thấp | Đầu vào/nhãn sai, model quá yếu, loss bị scale, gradient nhỏ |
| Train loss giảm lúc đầu rồi dao động mạnh | LR có thể quá cao gần vùng mất ổn định | Batch quá nhỏ, augmentation mạnh, BatchNorm, optimizer |
| Loss tăng liên tục hoặc thành `NaN`/`Inf` | LR có thể quá cao | Dữ liệu không hữu hạn, overflow mixed precision, log/divide không an toàn |
| Train loss giảm nhanh nhưng validation xấu | Không kết luận LR cao/thấp ngay | Overfitting, data leakage, khác phân phối, chọn metric sai |
| Train ổn định nhưng tốn nhiều epoch để đạt chất lượng | LR/scheduler có thể chưa tối ưu | Thiếu warmup, mô hình/biểu diễn chưa phù hợp, throughput thấp |
| Chỉ một vài layer có gradient rất lớn | LR chung có thể làm update không cân bằng | Scale đầu ra, loss weighting, gradient bất thường |

**Bước kiểm tra trước khi đụng LR:** xem shape và dtype của input/target, tính hữu hạn của loss/gradient, đơn vị target, train/validation split và một batch mô hình có thể overfit được hay không. Một pipeline sai không trở thành đúng chỉ nhờ tìm ra learning rate có đường cong đẹp.

## 3. Thiết lập LR ban đầu theo nguyên tắc nào?

### 3.1. Không có một LR “chuẩn” cho mọi mô hình

LR phụ thuộc vào **optimizer, kiến trúc, độ chuẩn hóa dữ liệu, batch, nhiệm vụ, precision, checkpoint và lịch huấn luyện**. Ví dụ, một giá trị phù hợp cho mô hình CNN huấn luyện từ đầu bằng SGD không nhất thiết phù hợp để fine-tune encoder Transformer bằng AdamW.

Thay vì khẳng định một giá trị tối ưu phổ quát, hãy làm việc theo quy trình:

1. Đọc cấu hình optimizer/checkpoint nếu đang fine-tune; thiết lập baseline có căn cứ.
2. Xác định phạm vi LR đủ rộng để thấy cả vùng giảm chậm và vùng trở nên không ổn định.
3. Chạy **LR range test ngắn** trên phần dữ liệu train được phép sử dụng.
4. Chọn **một vài LR ứng viên** dựa trên đường cong và yêu cầu ổn định.
5. Huấn luyện so sánh trên **cùng split, cùng kiến trúc, cùng ngân sách**; chọn dựa trên validation.

### 3.2. Thang của dữ liệu và thang của loss

Một model hồi quy dự đoán nhiệt độ theo độ C khác đáng kể về quy mô gradient với model dự đoán chi phí bằng đồng, dù shape đầu ra giống nhau. Đổi `reduction="mean"` sang `"sum"` có thể làm gradient tăng theo số phần tử. Thay trọng số các loss đa nhiệm cũng làm gradient thay đổi.

Do đó, LR range test chỉ hữu ích khi được chạy trên **đúng pipeline dự định huấn luyện**, gồm normalization, loss reduction, mask, accumulation và optimizer. Nếu sau khi test mới thay cách tính loss hoặc chuẩn hóa target, vùng LR đề xuất có thể không còn phù hợp.

### 3.3. Batch vật lý và batch hiệu dụng

Khi tích lũy \(K\) micro-batch, mỗi micro-batch \(b\) mẫu trên \(W\) rank data parallel, batch hiệu dụng của nhóm đầy thường là:

\[
B_{\mathrm{eff}}=bKW.
\]

Trong lịch học, **một optimizer update** diễn ra sau khi tích lũy đủ gradient của nhóm, không phải sau từng micro-batch. Khi thay đổi \(B_{\mathrm{eff}}\), nhiễu gradient, số update trên một epoch, tương tác với BatchNorm và hiệu quả của LR đều có thể đổi. Các quy tắc như **tăng LR tuyến tính theo batch** chỉ là **heuristic có điều kiện**, thường đi cùng warmup; không phải định luật đúng cho mọi AdamW, mọi loss và mọi mô hình.

## 4. Learning rate range test là gì?

**LR range test** là một phép huấn luyện **thăm dò**: bắt đầu ở LR rất thấp, tăng dần LR sau mỗi optimizer step, và ghi loss để xem mô hình phản ứng thế nào. Phép test có thể thực hiện trên một số lượng batch giới hạn thay vì huấn luyện đến hội tụ.

```mermaid
flowchart TD
    A["Chọn model, optimizer, loss và data pipeline thật"] --> B["Tạo trạng thái thử nghiệm riêng"]
    B --> C["Chọn LR_min, LR_max và số update T"]
    C --> D["Train micro/batch, tăng LR theo từng update"]
    D --> E["Ghi LR và train loss; làm trơn để giảm nhiễu"]
    E --> F{"Loss tăng vọt / không hữu hạn?"}
    F -- "Có" --> G["Dừng quét an toàn"]
    F -- "Chưa" --> H{"Đã đủ T update?"}
    H -- "Chưa" --> D
    H -- "Rồi" --> I["Vẽ loss theo log(LR)"]
    G --> I
    I --> J["Chọn vùng LR ứng viên, không chọn theo test"]
    J --> K["Huấn luyện độc lập; so sánh validation"]
```

### 4.1. Vì sao tăng LR theo cấp số nhân?

LR thường cần được khảo sát trên **nhiều bậc độ lớn**, chẳng hạn từ \(10^{-6}\) đến \(10^{-1}\). Nếu tăng **tuyến tính theo giá trị LR**, nhiều bước sẽ dồn vào vùng LR lớn và bỏ qua phần hữu ích ở LR nhỏ. Một quy tắc quét theo cấp số nhân:

\[
\boxed{
\eta_t=\eta_{\min}
\left(\frac{\eta_{\max}}{\eta_{\min}}\right)^{t/(T-1)},
\quad t=0,\ldots,T-1.
}
\]

Với \(T\ge2\), bước đầu dùng đúng \(\eta_{\min}\), bước cuối dùng đúng \(\eta_{\max}\). Trên đồ thị có **trục hoành log(LR)**, các giá trị LR được lấy mẫu gần như đều theo trục.

Ví dụ quét \(10^{-6}\to10^{-2}\) với **5 bước**:

| \(t\) | LR |
|---:|---:|
| 0 | \(10^{-6}\) |
| 1 | \(10^{-5}\) |
| 2 | \(10^{-4}\) |
| 3 | \(10^{-3}\) |
| 4 | \(10^{-2}\) |

Chỉ 5 bước là quá ít để kết luận trên một mạng thực tế, nhưng làm rõ phép tăng theo log. Một thử nghiệm thực có thể dùng vài chục đến vài trăm optimizer updates, tùy kích thước dữ liệu và biến động loss; không có một số bước bắt buộc cho mọi bài toán.

### 4.2. LR tăng sau mỗi micro-batch hay optimizer step?

Với **gradient accumulation**, LR cần được xác định cho **optimizer step của nhóm**, bởi trọng số chỉ cập nhật sau nhóm ấy. Nếu tăng LR ở từng micro-batch nhưng chưa cập nhật optimizer, ý nghĩa “LR tại mỗi backward” trở nên gây nhầm lẫn: LR chỉ có tác dụng khi `optimizer.step()` sử dụng gradient đã cộng.

Trong pipeline đơn giản không accumulation, một micro-batch tương ứng một optimizer update, nên việc tăng LR tại mỗi iteration và tại mỗi optimizer step trùng nhau.

### 4.3. Khoảng LR và thời lượng quét

- **\(\eta_{\min}\)** đủ thấp để quan sát vùng model gần như chưa tiến bộ. Nếu ngay từ điểm đầu loss đã mất ổn định, giảm \(\eta_{\min}\) hoặc kiểm tra pipeline.
- **\(\eta_{\max}\)** đủ cao để có thể thấy loss không còn cải thiện hoặc bắt đầu tăng. Không nhất thiết phải ép mô hình đến `NaN`.
- **Số bước \(T\)** phải đủ để có đường cong hữu ích. Quá ngắn có thể bị nhiễu từ một vài batch; quá dài có thể bị trộn lẫn hiệu ứng **LR và việc model đã học được bao nhiêu**.
- **Train-only:** Dùng dữ liệu train cho backward và để vẽ loss; validation chỉ dùng **sau đó** để đánh giá LR ứng viên, không tìm LR dựa trên test.
- **Khởi tạo:** Bắt đầu ở checkpoint/điều kiện gần với training thật; không đem trạng thái đã bị “quét” qua vùng LR cao sang huấn luyện chính thức.

## 5. Đọc đường cong loss theo learning rate

Một đường cong **minh họa khái niệm**, không phải kết quả đo của mô hình cụ thể:

```text
Train loss
  cao  |  __________
       |            \       giảm đều
       |             \_____________
       |                           \_  vùng thấp
       |                             \__
       |                                \___/ \      tăng/dao động
       |                                       \___/\/\/\__  mất ổn định
       +------------------------------------------------------> log(LR)
          rất nhỏ        vùng hữu ích           quá lớn
```

Đồ thị thực có thể **không đẹp như hình**: loss có nhiễu batch-to-batch, có vùng phẳng, hoặc không thấy mất ổn định trong khoảng khảo sát. Một vài hướng đọc quan trọng:

1. **Vùng LR quá thấp:** loss gần như không đổi; update có thể quá nhỏ để tạo tiến bộ rõ trong số bước quét.
2. **Vùng loss giảm nhanh và đều:** LR giúp tối ưu tiến triển; là vùng đáng chọn ứng viên.
3. **Vùng loss thấp nhất trong phép quét:** thường đáng tham khảo nhưng **không mặc định chọn chính LR tại điểm thấp nhất**, vì ngay sau đó có thể xảy ra bất ổn.
4. **Vùng loss bắt đầu tăng mạnh/dao động:** gợi ý LR đã gần hoặc vượt ngưỡng ổn định cho thiết lập này; nên tránh dùng mức đó làm LR cố định khi chưa có bằng chứng khác.
5. **Không có đoạn giảm rõ:** kiểm tra số bước, độ nhiễu loss, chất lượng dữ liệu, optimizer, khoảng LR và cách ghi metric; không tự tạo ra “LR tối ưu” từ đường cong không đủ tín hiệu.

**Một heuristic thận trọng** là chọn một hoặc vài LR **thấp hơn LR nơi loss bắt đầu tăng mạnh**, hoặc ở đoạn **loss giảm liên tục trước vùng bất ổn**; đôi khi người ta thử mức nhỏ hơn LR mất ổn định vài lần đến một bậc độ lớn. Đây là **vùng gợi ý để validation**, không phải quy tắc bắt buộc hay bảo đảm tốt nhất.

### 5.1. Làm trơn loss để tránh bị một batch chi phối

Giả sử \(\ell_t\) là loss quan sát tại bước quét \(t\), bắt đầu đếm từ \(t=1\). Trung bình trượt mũ (*exponential moving average*, EMA):

\[
s_t=\beta s_{t-1}+(1-\beta)\ell_t,\qquad s_0=0.
\]

Với \(\beta\in[0,1)\), ước lượng có hiệu chỉnh bias đầu chuỗi là:

\[
\widehat s_t=\frac{s_t}{1-\beta^t}.
\]

EMA giúp nhìn xu hướng, nhưng không làm mất hoàn toàn nhiễu hoặc bảo đảm nhận diện LR mất ổn định. \(\beta\) quá lớn có thể khiến đường cong phản ứng **chậm** khi LR tăng rất nhanh. Nên giữ cả **raw loss** và **smoothed loss** để phát hiện điểm bất thường.

### 5.2. Dừng sớm khi loss bùng nổ

Có thể dừng range test nếu loss không hữu hạn hoặc **smoothed loss cao hơn mức tốt nhất trước đó** một hệ số lớn, sau một số bước tối thiểu. Ví dụ ngưỡng “gấp 4 lần” chỉ là một **quy tắc vận hành minh họa**, không phải tiêu chuẩn khoa học chung. Nếu loss có độ nhiễu cao, dừng quá sớm có thể bỏ mất vùng LR hữu ích.

## 6. Thực hành PyTorch: chạy LR range test không làm hỏng model gốc

Ví dụ sau tự tạo bộ dữ liệu **hồi quy giả lập**: 12 đặc trưng liên tục và một nhãn dạng gần tuyến tính. Mục đích là học cách **thiết kế phép quét**, không chứng minh giá trị LR nào tốt nhất cho một ứng dụng thật.

Để tránh lỗi thường gặp là huấn luyện chính thức từ mô hình đã bị LR lớn làm thay đổi trọng số, ta:

- Tạo một **base model** với tham số khởi tạo được cố định bằng seed.
- Chạy LR finder trên **bản sao độc lập** của base model.
- Tạo optimizer mới **trỏ đến tham số bản sao**; không sao chép riêng optimizer đang gắn với model khác.
- Giữ model gốc nguyên vẹn để có thể tạo nhiều thí nghiệm LR ứng viên công bằng.

### 6.1. Tạo dữ liệu, model và DataLoader

```python
import copy
import math
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, TensorDataset

torch.manual_seed(2026)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Dữ liệu giả lập: 2.048 mẫu, 12 đặc trưng/mẫu.
n_samples, n_features = 2048, 12
features = torch.randn(n_samples, n_features)
true_w = torch.linspace(-0.8, 0.8, n_features).reshape(-1, 1)
targets = features @ true_w + 0.1 * torch.randn(n_samples, 1)

# Split tách biệt; ở dữ liệu thật cần chia theo nhóm/thời gian nếu có phụ thuộc.
perm = torch.randperm(n_samples)
train_ids, val_ids = perm[:1600], perm[1600:]
train_set = TensorDataset(features[train_ids], targets[train_ids])
val_set = TensorDataset(features[val_ids], targets[val_ids])

train_loader = DataLoader(
    train_set, batch_size=32, shuffle=True,
    generator=torch.Generator().manual_seed(41),
)
val_loader = DataLoader(val_set, batch_size=128, shuffle=False)

base_model = nn.Sequential(
    nn.Linear(n_features, 32),
    nn.ReLU(),
    nn.Linear(32, 1),
).to(device)
```

Ở bài toán thực, các thống kê chuẩn hóa, imputer, tokenizer hoặc phép trích đặc trưng cần được **fit trên train**, rồi chỉ **transform validation/test**. Với tín hiệu thời gian hoặc nhiều bản ghi của cùng thực thể, không được dùng `randperm` nếu điều đó làm rò rỉ dữ liệu.

### 6.2. Hàm LR finder tăng theo cấp số nhân

Hàm dưới đây thực hiện một optimizer step cho mỗi batch, giữ **raw loss**, **smoothed loss** và LR, dừng khi không hữu hạn hoặc tăng quá mạnh. Nó **không dùng validation/test** trong khi quét.

```python
def lr_range_test(
    base_model,
    train_loader,
    device,
    *,
    lr_min=1e-6,
    lr_max=1e-1,
    steps=100,
    beta=0.9,
    divergence_factor=4.0,
):
    if not (0 < lr_min < lr_max):
        raise ValueError("Cần 0 < lr_min < lr_max")
    if steps < 2 or not (0 <= beta < 1):
        raise ValueError("steps >= 2 và 0 <= beta < 1")

    # Bản sao model có tham số RIÊNG; model gốc không bị train thử.
    trial_model = copy.deepcopy(base_model).to(device)
    trial_model.train()
    optimizer = torch.optim.AdamW(
        trial_model.parameters(), lr=lr_min, weight_decay=1e-2
    )

    history = []
    avg_loss = 0.0
    best_smoothed = float("inf")
    iterator = iter(train_loader)

    for step in range(steps):
        try:
            xb, yb = next(iterator)
        except StopIteration:
            # Có thể đi qua train nhiều lượt nếu T > số batch/epoch.
            iterator = iter(train_loader)
            xb, yb = next(iterator)

        xb, yb = xb.to(device), yb.to(device)
        lr = lr_min * (lr_max / lr_min) ** (step / (steps - 1))
        for group in optimizer.param_groups:
            group["lr"] = lr

        optimizer.zero_grad(set_to_none=True)
        prediction = trial_model(xb)
        loss = F.mse_loss(prediction, yb)
        raw = float(loss.detach().item())
        if not math.isfinite(raw):
            print(f"Dừng ở step {step + 1}: loss không hữu hạn")
            break

        avg_loss = beta * avg_loss + (1.0 - beta) * raw
        smoothed = avg_loss / (1.0 - beta ** (step + 1))
        history.append({
            "step": step + 1,
            "lr": lr,
            "raw_loss": raw,
            "smoothed_loss": smoothed,
        })

        # Ngưỡng chỉ mang tính minh họa, tránh vùng mất ổn định rõ rệt.
        if step >= 10 and smoothed > divergence_factor * best_smoothed:
            print(f"Dừng ở step {step + 1}: smoothed loss tăng mạnh")
            break
        best_smoothed = min(best_smoothed, smoothed)

        loss.backward()
        optimizer.step()

    return history

history = lr_range_test(
    base_model, train_loader, device,
    lr_min=1e-6, lr_max=1e-1, steps=100,
)
assert len(history) > 0
for row in history[::max(1, len(history) // 8)]:
    print(row)
```

**Cách hiểu kết quả:** Nếu dừng ở bước 75 vì loss bùng nổ, không nhất thiết đã chạy đến `lr_max`; LR lớn nhất thực tế đã thử là `history[-1]["lr"]`. Nếu vẫn chưa thấy mất ổn định, có thể quét rộng hơn trong một phép test khác **trên bản sao mới**, nhưng chỉ khi điều kiện dữ liệu và an toàn số học cho phép.

Một số lưu ý về triển khai:

1. Nếu `train_loader` rỗng, vòng lặp sẽ lỗi vì không có batch; cần bảo đảm dữ liệu train không rỗng.
2. Mã minh họa dùng **batch vật lý = batch hiệu dụng**, không dùng gradient accumulation hoặc DDP. Với các chế độ đó, phải cập nhật LR **mỗi optimizer step**, với loss được chuẩn hóa phù hợp.
3. Model gốc không bị cập nhật; DataLoader có thể tiêu thụ trạng thái **shuffle generator** khi quét. Muốn phép so sánh thật chặt, hãy tạo **DataLoader riêng với generator được khởi tạo lại** cho mỗi thí nghiệm.
4. `trial_model` và optimizer sẽ dùng bộ nhớ bổ sung khi cùng tồn tại với base model. Trong mô hình lớn, có thể lưu/khôi phục `model.state_dict()`, `optimizer.state_dict()` và RNG thay vì giữ hai model; phải khôi phục **đầy đủ** trước training và tránh thay đổi dữ liệu validation/test. Cách sao chép model ở ví dụ này đơn giản hơn để tránh quên khôi phục optimizer state.
5. Nếu training có AMP, gradient clipping, batch-dependent augmentation hoặc optimizer state đã được warmup, LR finder trên bản sao mới có thể **khác điều kiện thực**; cần mô tả giới hạn khi diễn giải.

### 6.3. Vẽ loss theo trục log(LR)

```python
# Dùng matplotlib nếu môi trường có cài đặt; đây là code minh họa.
import matplotlib.pyplot as plt

lrs = [item["lr"] for item in history]
raw_losses = [item["raw_loss"] for item in history]
smooth_losses = [item["smoothed_loss"] for item in history]

plt.figure(figsize=(9, 5))
plt.semilogx(lrs, raw_losses, alpha=0.3, label="Raw train loss")
plt.semilogx(lrs, smooth_losses, label="Smoothed train loss")
plt.xlabel("Learning rate (log scale)")
plt.ylabel("Training loss trong LR range test")
plt.title("Learning rate range test")
plt.grid(True, which="both", alpha=0.25)
plt.legend()
plt.show()
```

Khi đọc đồ thị, hãy đánh dấu các vùng có **xu hướng giảm ổn định**, **đáy gần đúng** và **điểm bắt đầu tăng mạnh**. Đường cong được tạo từ **training batches tuần tự với trọng số cũng thay đổi từng bước**; nó không phải đường validation loss của những mô hình được huấn luyện độc lập ở từng LR.

## 7. Chọn LR ứng viên và kiểm chứng bằng validation

Sau LR finder, ta chưa nên chọn LR “tốt nhất” chỉ bằng điểm đáy đường cong. Hãy lấy 2–4 giá trị LR **được đường cong gợi ý** và chạy các lượt huấn luyện độc lập có cùng:

- Phần train/validation, cách chuẩn hóa, augmentation và loss.
- Kiến trúc, **trọng số khởi tạo**, optimizer/weight decay và thời lượng so sánh.
- Thứ tự minibatch hoặc cách sinh ngẫu nhiên có kiểm soát khi có thể.
- Metric và quy tắc chọn checkpoint theo validation được định trước.

Trong ví dụ tiếp theo, **`1e-3` và `3e-3` chỉ là hai ứng viên minh họa**. Với dữ liệu khác, **phải xem đường cong trước khi chọn**; đừng suy diễn rằng chúng luôn phù hợp.

### 7.1. So sánh LR ứng viên với cùng ngân sách huấn luyện

```python
def train_and_validate_lr(base_model, lr, *, epochs=8):
    net = copy.deepcopy(base_model).to(device)
    optimizer = torch.optim.AdamW(
        net.parameters(), lr=lr, weight_decay=1e-2
    )
    # Mỗi ứng viên dùng cùng seed thứ tự batch.
    candidate_loader = DataLoader(
        train_set, batch_size=32, shuffle=True,
        generator=torch.Generator().manual_seed(99),
    )

    for epoch in range(epochs):
        net.train()
        for xb, yb in candidate_loader:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad(set_to_none=True)
            prediction = net(xb)
            loss = F.mse_loss(prediction, yb)
            loss.backward()
            optimizer.step()

    net.eval()
    loss_sum, count = 0.0, 0
    with torch.inference_mode():
        for xb, yb in val_loader:
            xb, yb = xb.to(device), yb.to(device)
            prediction = net(xb)
            loss_sum += F.mse_loss(
                prediction, yb, reduction="sum"
            ).item()
            count += yb.numel()
    return loss_sum / count

candidate_lrs = [1e-3, 3e-3]  # Cần điều chỉnh dựa trên LR finder thực tế.
val_scores = {
    lr: train_and_validate_lr(base_model, lr)
    for lr in candidate_lrs
}
chosen_lr = min(val_scores, key=val_scores.get)
print("Validation MSE:", val_scores)
print("LR ứng viên được chọn:", chosen_lr)
```

Đoạn mã tính **validation MSE sau cùng một số epoch** cho các ứng viên, không tự động chọn checkpoint tốt nhất ở từng epoch. Trong thí nghiệm chuyên nghiệp, có thể theo dõi validation mỗi epoch và dùng **cùng một quy tắc early stopping/checkpointing** giữa các ứng viên; nếu có scheduler, số optimizer updates và lịch LR phải được công bố rõ.

**Khác biệt cần nhớ:** LR finder quét nhanh **nhiều LR trên một model đang liên tục thay đổi**; so sánh LR ứng viên thực sự cần **nhiều lượt huấn luyện độc lập** từ điều kiện khởi đầu tương đương. Hai bước trả lời hai câu hỏi khác nhau.

## 8. Learning-rate schedule: LR finder khác lịch huấn luyện

Sau khi chọn vùng LR hợp lý, LR có thể **giữ cố định** hoặc thay đổi theo một lịch. Có ba dạng phổ biến:

| Lịch | Diễn biến LR | Khi nào cần cân nhắc |
|---|---|---|
| **Constant LR** | Giữ nguyên LR đã chọn | Baseline đơn giản, dễ kiểm chứng |
| **Step decay / MultiStep** | Giảm LR tại các mốc cập nhật/epoch | Quy trình huấn luyện nhiều giai đoạn |
| **Cosine decay** | LR giảm dần theo đường cosine | Huấn luyện dài với tổng ngân sách đã biết |
| **Warmup + decay** | Bắt đầu thấp, tăng lên LR mục tiêu rồi giảm | Mô hình sâu/Transformer, batch lớn, hoặc khi LR mục tiêu ban đầu mất ổn định |
| **One-cycle policy** | Tăng từ LR thấp đến LR cực đại, sau đó giảm đáng kể | Khi có ngân sách cập nhật đã biết và muốn thử lịch thay đổi LR mạnh |
| **ReduceLROnPlateau** | Giảm LR nếu metric validation không cải thiện | Khi tốc độ hội tụ khó dự đoán trước; cần tránh dùng test để kích hoạt |

**LR range test không đồng nghĩa OneCycleLR.** LR finder là một **phép chẩn đoán trước huấn luyện**; OneCycleLR là một **scheduler dùng trong huấn luyện chính thức**. Giá trị dùng làm `max_lr` cho one-cycle có thể lấy cảm hứng từ LR finder, nhưng vẫn cần validation vì lịch, warmup, tổng update và optimizer làm thay đổi kết quả.

### 8.1. Warmup là gì?

Warmup tăng LR từ mức thấp lên mức mục tiêu trong một số bước đầu, ví dụ theo tuyến tính:

\[
\eta_t=\eta_{\mathrm{start}}+
\frac{t}{T_{\mathrm{warmup}}}
(\eta_{\mathrm{peak}}-\eta_{\mathrm{start}}),
\qquad 0\le t\le T_{\mathrm{warmup}}.
\]

Warmup có thể giúp giảm thay đổi lớn trong những bước đầu khi thống kê optimizer/chất lượng biểu diễn còn chưa ổn định. Nó **không phải yêu cầu bắt buộc** và không tự sửa được pipeline sai hoặc LR cuối cùng quá cao. Nếu LR finder được chạy từ trạng thái mới và lịch chính thức có warmup, cần kiểm chứng lịch đầy đủ trên validation.

### 8.2. Scheduler cần đếm đúng optimizer step

Với batch thực \(b=8\), accumulation \(K=4\), số mẫu train \(N=1.000\), một GPU và không bỏ mẫu, mỗi epoch có **125 micro-batch**, nhưng chỉ có **32 optimizer updates** khi xử lý cả nhóm cuối. Nếu scheduler định nghĩa theo **optimizer update**, phải gọi `scheduler.step()` **sau mỗi optimizer step thực sự**, không gọi 125 lần mỗi epoch.

```python
# Ví dụ khái niệm cho lịch theo optimizer update.
optimizer.zero_grad(set_to_none=True)
for step, (xb, yb) in enumerate(train_loader):
    # ... tính loss với chuẩn hóa đúng theo accumulation window ...
    # loss.backward()
    if should_update:             # Quyết định theo nhóm accumulation.
        optimizer.step()
        scheduler.step()         # Scheduler theo UPDATE, không theo micro-batch.
        optimizer.zero_grad(set_to_none=True)
```

Đây là **mã khung**: `should_update` và `loss.backward()` phải được cài đúng, đồng thời xử lý nhóm cuối không đầy. Một số scheduler **theo epoch** hoặc **theo validation metric** có vị trí gọi khác; không áp dụng máy móc mọi scheduler tại mỗi update.

**AMP và GradScaler:** trong một số quy trình mixed precision float16, optimizer step có thể **bị bỏ qua** khi gradient không hữu hạn. Scheduler theo optimizer update cần tránh ghi nhận một update chưa thực sự xảy ra. Gradient clipping phải thực hiện **sau unscale** và **trước optimizer step**, theo đúng thiết kế pipeline.

## 9. Những yếu tố làm LR range test khó diễn giải

### 9.1. BatchNorm, dropout và nguồn ngẫu nhiên

BatchNorm tính thống kê theo batch khi train; đổi batch vật lý hoặc dùng accumulation có thể làm thống kê khác ngay cả khi batch hiệu dụng bằng nhau. Dropout và augmentation ngẫu nhiên cũng có thể khiến raw loss dao động giữa các bước. Đừng lấy một “đáy” xuất hiện trên **một batch may mắn** làm bằng chứng LR tối ưu.

### 9.2. Loss phụ thuộc thành phần batch

Contrastive learning, một số loss metric learning và augmentation như mixup/cutmix có thể phụ thuộc những mẫu cùng xuất hiện trong batch. Khi giảm micro-batch và tăng accumulation, **gradient tổng chưa chắc tương đương** với một batch lớn thật vì các cặp/negative trong forward đã khác. Trong GNN, batch graph có số nút/cạnh biến động mạnh; trong bài toán token, số token hợp lệ khác nhau gây biến động độ lớn loss nếu chuẩn hóa sai.

### 9.3. Loss scale và mixed precision

Một loss có `reduction="sum"` trên 8.192 token tạo gradient thang khác với mean trên số token hợp lệ. Trong mixed precision, tràn số hoặc gradient không hữu hạn có thể xuất hiện trước khi bản thân LR là vấn đề chính. Hãy kiểm tra **loss, gradient norm, số mẫu/token được dùng để tính loss và trạng thái GradScaler**, thay vì tăng/giảm LR theo cảm tính.

### 9.4. Trạng thái optimizer và checkpoint

Nếu mô hình đang **fine-tune từ checkpoint có optimizer state**, LR finder với optimizer khởi tạo mới có thể cho đường cong khác so với việc tiếp tục dùng momentum/moment cũ. Nếu muốn phép thử phản ánh đúng trạng thái fine-tuning, tạo **bản sao nhất quán của cả model lẫn optimizer state** hoặc thiết kế chạy riêng có khả năng khôi phục. Không thể copy optimizer độc lập rồi gắn ngầm với model mới mà không đảm bảo các tham số được tham chiếu đúng.

### 9.5. Quét quá lâu hoặc quá ít dữ liệu độc lập

Trong LR finder, trọng số **thay đổi trong khi LR cũng tăng**. Nếu quét quá nhiều epoch, ảnh hưởng do model đã học giỏi hơn bị trộn với ảnh hưởng của LR. Nếu quét quá ít bước, đường cong không đủ mượt. Với chuỗi thời gian hoặc đồ thị, các batch liên tiếp có thể phụ thuộc mạnh; cần chú ý tính đại diện của đoạn train được quét.

## 10. Lựa chọn LR cho các dạng mạng và nhiệm vụ

Một LR phù hợp cho **mô hình và optimizer cụ thể** chứ không phải cho riêng tên dữ liệu:

| Nhiệm vụ | Điều cần cân nhắc khi quét LR | Kiểm chứng nên bổ sung |
|---|---|---|
| **Phân loại ảnh với CNN** | BatchNorm, batch vật lý, augmentation, độ phân giải; optimizer SGD/AdamW | Accuracy/macro-F1 validation, peak VRAM, throughput |
| **Fine-tune ViT/encoder ảnh** | Checkpoint pretrained, tầng head mới, warmup, LR khác nhau theo nhóm tham số | Độ ổn định gradient backbone/head, metric trên ảnh độc lập |
| **Âm thanh/ASR** | Chuỗi dài khác nhau, CTC/sequence loss, frame padding, AMP | WER/CER trên speaker/session validation; loss chuẩn hóa đúng |
| **Văn bản/Transformer** | Token hợp lệ, độ dài chuỗi, AdamW, warmup, accumulation | Loss/token và perplexity nếu phù hợp; metric downstream |
| **Chuỗi thời gian** | Nhãn/biến ở thang khác nhau, độ dài cửa sổ, temporal split | MAE/RMSE theo horizon, độ ổn định theo mốc thời gian |
| **GNN** | Batch graph khác số nút/cạnh, neighbor sampling, normalization | Metric trên nút/cạnh/graph độc lập theo giao thức, gradient norm |

Với mô hình nhiều tầng và fine-tune, có thể dùng **parameter groups**: ví dụ learning rate nhỏ hơn cho backbone đã tiền huấn luyện, LR lớn hơn cho classification head mới. Khi đó một LR range test với **một giá trị chung** chưa mô tả đủ tỷ lệ giữa các nhóm; nên ghi rõ LR gốc và **hệ số tương đối** của từng group. Tất cả các `param_groups` đều phải được xử lý nhất quán khi đổi LR theo lịch.

## 11. Debugging: các sai sót thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/sửa |
|---|---|---|
| LR finder không thay LR thật | Đang sửa nhầm biến Python, không phải `param_groups` | In `optimizer.param_groups[i]["lr"]` ngay trước step |
| Đường cong không thấy vùng tăng mạnh | `lr_max` chưa đủ cao, LR được thay quá chậm hoặc mô hình ổn định trong khoảng | Kiểm tra các LR thực tế, thử khoảng khác trên bản sao mới |
| Loss tăng vọt ở LR rất nhỏ | Dữ liệu/loss không hữu hạn, input chưa chuẩn hóa, lỗi nhãn, optimizer state | Kiểm tra mini-batch, gradient norm và forward trước khi kết luận |
| “Training chính thức” kém sau LR finder | Đã dùng tiếp model/optimizer bị quét qua LR cao | Khôi phục trạng thái hoặc dùng bản sao/khởi tạo lại |
| Đường cong chỉ có vài điểm | Số bước quá ít hoặc break quá sớm | Kiểm tra số batch, smoothing và divergence threshold |
| Loss nhìn thấp bất thường | Sai `reduction`, padding, masking hoặc weighted loss | Xác định mẫu số và xem raw per-element loss |
| LR thay đổi giữa micro-step nhưng optimizer chỉ step sau \(K\) lần | Lịch quét bị hiểu sai | Đổi LR theo **optimizer update** |
| Scheduler chạy nhanh hơn dự kiến | Gọi scheduler mỗi backward hoặc step AMP bị skip | Theo dõi optimizer update thành công |
| Các LR ứng viên không thể so công bằng | Khác seed, initialization, split, số epoch, data order, normalization | Cố định giao thức, ghi seed và thiết lập |
| Loss giảm tốt nhưng validation tệ | Overfitting, leakage, domain shift, LR/scheduler chưa hợp lý | Kiểm tra split, metric, regularization và huấn luyện dài hơn |
| Kết quả quét khác giữa các lần chạy | RNG, shuffle, dropout, backend nondeterminism, GPU precision | Cố định nguồn ngẫu nhiên có thể kiểm soát và báo độ phân tán |

### 11.1. Checklist trước, trong và sau LR range test

**Trước khi quét:** xác định optimizer, model/checkpoint, batch/accumulation, loss, độ chuẩn hóa, device/precision, phạm vi \(\eta_{\min},\eta_{\max}\), số update và seed; tách train/validation/test theo đúng cấu trúc bài toán.

**Trong khi quét:** mỗi lần optimizer update dùng một LR được ghi lại; lưu cả raw/smoothed train loss; kiểm tra `NaN`/`Inf` và điểm bùng nổ; không dùng test để can thiệp.

**Sau khi quét:** giữ bản gốc, vẽ theo log(LR), chọn vài LR ứng viên, huấn luyện độc lập với cùng ngân sách và chọn trên validation; chỉ đánh giá test sau khi quy trình đã khóa.

## 12. Thiết kế một thí nghiệm so sánh có ý nghĩa

Giả sử muốn so sánh cùng một encoder chuỗi thời gian với **SGD có momentum** và **AdamW**:

| Yếu tố | Giữ cố định | Cho phép thay đổi có kiểm soát |
|---|---|---|
| Dữ liệu | Cùng tập train/validation/test theo **thời gian**; không rò tương lai | Không |
| Kiến trúc | Cùng lớp, số tham số và preprocessing | Không |
| Loss/metric | Cùng loss train, MAE/RMSE validation theo horizon | Không |
| Optimizer | — | SGD momentum vs AdamW, với weight decay được công bố rõ |
| LR | — | Quét và chọn LR riêng hợp lý cho từng optimizer |
| Scheduler | Cùng loại ngân sách và giao thức đánh giá | Có thể dùng lịch phù hợp nhưng cần báo rõ |
| Kết quả | Cùng số mẫu/token, cập nhật hoặc cùng ngân sách tính toán theo mục tiêu | Metric, thời gian, peak memory, độ ổn định |

Vì hai optimizer có cơ chế khác nhau, “công bằng” **không có nghĩa bắt buộc dùng cùng LR số học**. Công bằng là cho mỗi phương pháp một quy trình lựa chọn siêu tham số **đồng nhất về quyền truy cập dữ liệu, ngân sách và tiêu chí đánh giá**, rồi báo rõ chi phí để đạt được kết quả.

Một báo cáo có thể ghi: `optimizer=AdamW`, `weight_decay=0.01`, `per_device_batch=16`, `accumulation_steps=2`, `world_size=1`, `LR range=1e-6..1e-1`, `number_of_updates=100`, `candidate LRs=...`, `best_val_MAE=...`, `seed=...`. Những trường có dấu ba chấm cần điền bằng **số đo thực tế**, không tự gán kết quả. Nếu dùng warmup/cosine, phải ghi thêm **LR đỉnh, LR cuối, warmup updates và tổng số updates**.

## 13. Bài tập tự luyện

**Bài 1 — Tính cập nhật SGD.** Với \(\theta=4\), gradient \(g=-6\), hãy tính \(\theta_{\mathrm{new}}\) cho LR 0,01; 0,1; 1,0. Kết quả nào dịch chuyển lớn nhất?

**Bài 2 — LR quét theo cấp số nhân.** LR finder dùng \(\eta_{\min}=10^{-6}\), \(\eta_{\max}=10^{-2}\) và 5 optimizer steps. Hãy liệt kê LR tại các bước \(t=0,1,2,3,4\). Vì sao dùng trục log(LR) khi vẽ?

**Bài 3 — Đọc đường cong.** Một phép quét ghi nhận loss gần như không đổi dưới \(10^{-5}\), giảm ổn định từ \(10^{-4}\) đến \(2\times10^{-3}\), bắt đầu tăng rất nhanh từ \(2\times10^{-2}\). Bạn nên ưu tiên thử LR trong vùng nào, và bước xác minh kế tiếp là gì?

**Bài 4 — Accumulation và scheduler.** Một GPU có 1.000 mẫu train, micro-batch 8 và accumulation 4, không bỏ nhóm cuối. Có bao nhiêu micro-batch, bao nhiêu optimizer updates mỗi epoch? Nếu scheduler định nghĩa theo update, gọi `scheduler.step()` bao nhiêu lần?

**Bài 5 — Bảo vệ trạng thái.** Một nhóm chạy LR finder trên model và optimizer chính thức, rồi khởi động huấn luyện bằng LR thấp nhưng giữ nguyên các trạng thái đã bị quét. Có thể có vấn đề gì? Kể tên ít nhất hai cách tránh.

**Bài 6 — Loss scale.** Mô hình chuyển loss từ `reduction="mean"` sang `"sum"` với micro-batch 64 phần tử loss. Nếu các phần tử có gradient cùng chiều, bạn kỳ vọng độ lớn gradient sẽ đổi ra sao? Có nên giữ nguyên LR mà mặc định đường cong quét vẫn đúng không?

**Bài 7 — Contrastive learning.** Hai cấu hình đều báo batch hiệu dụng 128: A tính một contrastive loss trên batch 128, B tích lũy gradient từ tám batch 16. Tại sao LR finder và loss có thể khác nhau dù \(B_{\mathrm{eff}}\) bằng nhau?

**Bài 8 — LR và metric.** Một LR cho train loss giảm nhanh nhất trong 50 bước đầu nhưng validation metric sau 10 epoch kém hơn LR nhỏ hơn. Bạn nên chọn theo chỉ số nào nếu yêu cầu là chất lượng trên dữ liệu chưa gặp? LR finder có “sai” không?

**Bài 9 — Fine-tune hai nhóm tham số.** Backbone pretrained có LR bằng 0,1 lần LR của head; trong range test LR cơ sở tăng từ \(10^{-6}\) đến \(10^{-3}\). Hãy cho biết khoảng LR tương ứng của backbone và head nếu LR cơ sở được định nghĩa là LR head. Cần lưu ý điều gì khi ghi kết quả?

### Đáp án tự đối chiếu

1. \(\theta_{\mathrm{new}}=4-\eta(-6)=4+6\eta\). LR 0,01 → **4,06**; LR 0,1 → **4,6**; LR 1,0 → **10**. LR 1,0 tạo bước lớn nhất nhưng không đủ thông tin để kết luận tốt hơn.
2. Các LR là **\(10^{-6},10^{-5},10^{-4},10^{-3},10^{-2}\)**. Trục log phân bố đều các bậc độ lớn và giúp quan sát vùng LR nhỏ.
3. Nên chọn **vài ứng viên trong vùng giảm đều**, ví dụ mức nằm từ gần \(10^{-4}\) đến vài \(10^{-3}\) tùy đồ thị và độ nhiễu; tránh lấy mức \(2\times10^{-2}\) vừa bắt đầu bùng nổ làm lựa chọn mặc định. Huấn luyện độc lập rồi **chọn trên validation**.
4. Có \(\lceil1000/8\rceil=125\) micro-batch và \(\lceil125/4\rceil=32\) optimizer updates nếu xử lý nhóm cuối. Scheduler theo update được gọi **32 lần**, trừ khi có update bị bỏ qua do điều kiện như AMP overflow.
5. Trọng số có thể đã bị kéo vào vùng xấu, và trạng thái momentum/Adam đã bị thay đổi; huấn luyện không còn xuất phát từ điều kiện dự kiến. Dùng **bản sao model + optimizer riêng**, hoặc lưu/khôi phục **model state, optimizer state và RNG** trước khi train.
6. Khi tổng loss gồm 64 phần tử và mean là tổng chia 64, gradient của sum là **64 lần** gradient của mean theo định nghĩa toán học (trừ các lưu ý về trọng số/độ chính xác số); LR từ phép test trước **không mặc định còn phù hợp**.
7. Contrastive loss dùng **negative samples trong cùng forward batch**; batch 16 có tập negatives khác batch 128. Accumulation không tự khôi phục các cặp tương tác đã mất nên cả loss và gradient có thể khác.
8. **Chọn theo metric validation phù hợp với mục tiêu**, trong cùng ngân sách và giao thức. LR finder không “sai”; nó chỉ đo phản ứng ngắn hạn trên train và đưa ra vùng LR ứng viên.
9. Head nhận khoảng \(10^{-6}\to10^{-3}\); backbone nhận \(10^{-7}\to10^{-4}\). Cần ghi rõ group nào dùng LR cơ sở, tỷ lệ nhân và cách scheduler cập nhật từng group, không chỉ báo một LR mơ hồ.

## Ghi nhớ

- **Learning rate** điều khiển tỷ lệ cập nhật của optimizer; giá trị phù hợp phụ thuộc kiến trúc, optimizer, loss, dữ liệu và lịch huấn luyện.
- **LR range test** tăng LR theo **cấp số nhân**, ghi train loss và vẽ theo **trục log(LR)** để nhận biết vùng học hiệu quả và vùng mất ổn định.
- **Đường cong LR finder chỉ đề xuất ứng viên**; phải so sánh các LR bằng những lượt huấn luyện độc lập và **metric validation**, không lựa chọn theo test.
- **Giữ nguyên trạng thái training chính thức**: dùng model/optimizer riêng hoặc khôi phục đầy đủ sau LR finder.
- **Scheduler, accumulation, AMP, DDP và parameter groups** khiến việc xác định “một step” và “một LR” cần chính xác.
- **Báo cáo đúng điều kiện thí nghiệm**: split, seed, optimizer, batch, learning rate range, số updates, scheduler, peak memory, throughput và metric.

Với cùng mô hình, lựa chọn LR thiếu kiểm chứng có thể làm so sánh kiến trúc, cách học biểu diễn hoặc phương pháp tối ưu trở nên sai lệch. Một phép LR range test được thiết kế đúng, đi kèm **huấn luyện xác nhận trên validation**, là bước thực hành hữu ích để nâng chất lượng và độ tin cậy của thí nghiệm **AI_DEEP_LEARNING**.
