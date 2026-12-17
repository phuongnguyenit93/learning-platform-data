# Batch normalization và khác biệt giữa chế độ train với eval

**Batch normalization (BatchNorm, BN)** là một lớp biến đổi đặc trưng sử dụng thống kê của các giá trị trong minibatch khi huấn luyện. Điểm cần nắm chắc: **cùng một tensor đầu vào có thể tạo ra hai tensor đầu ra khác nhau ở chế độ `train` và `eval`**, ngay cả khi trọng số mô hình không hề thay đổi. Sự khác biệt này ảnh hưởng đến tính ổn định của training, cách đánh giá trên validation/test, triển khai inference và khả năng tái lập thực nghiệm.

Bài học thuộc chương **Chuẩn hóa và điều chuẩn** trong mô-đun **AI_DEEP_LEARNING**. Mô-đun hướng tới thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, phương pháp học biểu diễn và cách tối ưu từ kết quả thực nghiệm. Hiểu chế độ vận hành của BatchNorm là điều kiện cần để so sánh công bằng: một lỗi chuyển chế độ có thể khiến độ chính xác validation thay đổi mà không phản ánh chất lượng kiến trúc.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết công thức chuẩn hóa theo minibatch, giải thích ý nghĩa `gamma`, `beta`, `eps` và các thống kê theo kênh.
2. Phân biệt thống kê của **minibatch hiện tại** với hai bộ đệm **`running_mean`** và **`running_var`**.
3. Giải thích chính xác hành vi của BatchNorm ở **training** và **evaluation**, kể cả khi tắt theo dõi running statistics.
4. Viết vòng train/validation/inference đúng bằng PyTorch và hiểu rằng `eval()` **không** tương đương `no_grad()`.
5. Phân tích các lỗi như minibatch quá nhỏ, lệch phân phối dữ liệu, fine-tuning, batch cuối nhỏ, kiểm tra theo từng mẫu và thay đổi trạng thái mô hình ngoài ý muốn.
6. Lập thí nghiệm so sánh BatchNorm với các phương pháp chuẩn hóa phù hợp theo kiến trúc và điều kiện huấn luyện.

## 2. BatchNorm thực hiện phép biến đổi nào?

Xét một **kênh đặc trưng** có $m$ giá trị $x_1,\ldots,x_m$ trong tập phần tử dùng để tính thống kê. Với BN trên MLP, đó thường là các mẫu trong minibatch. Với BN trên ảnh, một kênh còn gom các vị trí không gian của các mẫu.

Trước hết tính trung bình và phương sai của nhóm giá trị ấy:

$$
\mu_B=\frac{1}{m}\sum_{i=1}^m x_i,
\qquad
\sigma_B^2=\frac{1}{m}\sum_{i=1}^m(x_i-\mu_B)^2.
$$

Tiếp theo chuẩn hóa và thực hiện biến đổi affine:

$$
\hat x_i=\frac{x_i-\mu_B}{\sqrt{\sigma_B^2+\varepsilon}},
\qquad
y_i=\gamma\hat x_i+\beta.
$$

Trong đó:

- $\mu_B,\sigma_B^2$ là **thống kê của nhóm phần tử hiện tại**; công thức phương sai ở trên dùng mẫu số $m$, tức `unbiased=False` trong cách gọi PyTorch.
- $\varepsilon>0$ là hằng số nhỏ giúp hạn chế chia cho 0 hoặc mẫu số quá nhỏ; thường gọi `eps`.
- $\gamma$ (*scale*) và $\beta$ (*shift*) là hai tham số **có thể học**, một cặp cho mỗi feature/kênh trong thiết kế BatchNorm thông thường.
- Nếu `affine=False` thì không có hai tham số học $\gamma,\beta$ của BN; phép chuẩn hóa vẫn có thể hoạt động.

Khi dùng nhiều kênh, các phép tính trên được thực hiện **riêng cho từng kênh** theo những chiều thống kê quy định. BatchNorm không đơn giản lấy trung bình và phương sai của toàn bộ tensor rồi chuẩn hóa mọi phần tử bằng một cặp số chung.

### Vì sao cần $\gamma$ và $\beta$?

Chuẩn hóa đơn thuần đưa nhóm giá trị về xấp xỉ trung bình 0 và phương sai 1. Nhưng lớp tiếp theo có thể cần đặc trưng với độ lệch tâm hoặc thang đo khác. Các tham số $\gamma,\beta$ giúp mô hình học lại cách co giãn và dịch chuyển phù hợp với mục tiêu.

Ví dụ, nếu $\gamma=2$ và $\beta=1$ thì với $\hat x=0.5$, đầu ra là $y=2$. Vì vậy, **đầu ra sau toàn bộ BatchNorm không bắt buộc có trung bình 0 và phương sai 1**, ngay cả trong training; điều kiện đó chỉ gần đúng với giá trị $\hat x$ trước phép affine.

### BatchNorm có phải regularization không?

Mục đích trực tiếp của BN là thay đổi điều kiện tối ưu qua chuẩn hóa đặc trưng và phép affine học được. Trong training, thống kê từ minibatch dao động theo cách lấy mẫu, tạo thành một nguồn nhiễu phụ thuộc batch và **đôi khi** có hiệu ứng điều chuẩn. Tuy nhiên:

- BatchNorm **không tương đương** Dropout, weight decay hay các kỹ thuật tăng cường dữ liệu.
- Hiệu quả regularization không được bảo đảm; nó phụ thuộc batch size, dữ liệu, kiến trúc và thiết lập huấn luyện.
- Không nên mặc định bỏ mọi regularization khác chỉ vì mạng đã có BN.

## 3. Train và eval khác nhau ở đâu?

Trong cấu hình phổ biến của PyTorch `nn.BatchNorm1d/2d/3d` với `track_running_stats=True` và `affine=True`:

| Thành phần | `model.train()` | `model.eval()` |
| --- | --- | --- |
| Trung bình dùng để chuẩn hóa | Trung bình **minibatch hiện tại** | `running_mean` đã tích lũy |
| Phương sai dùng để chuẩn hóa | Phương sai **minibatch hiện tại**, dạng biased | `running_var` đã tích lũy |
| Cập nhật `running_mean`/`running_var` | **Có**, mỗi lần forward qua BN | **Không** |
| Cập nhật tham số $\gamma,\beta$ | Có thể tính gradient; chỉ đổi giá trị khi optimizer cập nhật | Vẫn có thể tính gradient nếu bật autograd; `eval()` không tự khóa tham số |
| Đầu ra phụ thuộc các mẫu khác trong batch | **Có**, thông qua batch statistics | Thông thường **không**, vì dùng running statistics cố định |
| BatchNorm dùng cho cùng một mẫu ở các batch khác nhau | Có thể ra kết quả khác | Thường cho cùng kết quả nếu không đổi model/buffer và phép tính xác định |
| Dropout trong các lớp khác | Dropout thông thường bật | Dropout thông thường tắt |

Điểm quan trọng nhất là **`train()` và `eval()` chuyển nhánh vận hành** của một số layer. Chúng không trực tiếp kích hoạt hay tắt engine tính đạo hàm.

```mermaid
flowchart TD
    A[Tensor đi vào BatchNorm] --> B{Chế độ vận hành?}
    B -- Train --> C[Tính mean và var từ minibatch]
    C --> D[Chuẩn hóa bằng batch statistics]
    C --> E[Cập nhật running_mean và running_var]
    B -- Eval và theo dõi running stats --> F[Dùng running_mean và running_var]
    F --> G[Chuẩn hóa bằng running statistics]
    D --> H[Scale gamma và shift beta]
    G --> H
    H --> I[Tensor đầu ra]
```

Mũi tên tới `running_mean/running_var` chỉ xảy ra **khi forward trong chế độ training** với tính năng theo dõi thống kê bật; không cần chờ gọi `optimizer.step()`. BN cập nhật các bộ đệm này ngay cả khi đang đặt `torch.no_grad()` nếu mô hình vẫn ở chế độ train.

### Phân biệt ba cơ chế độc lập

1. **`model.train()` / `model.eval()`:** quyết định trạng thái `training` của các module và cách các layer như BN/Dropout hoạt động.
2. **`torch.no_grad()` / `torch.inference_mode()`:** giới hạn hoặc vô hiệu hóa việc ghi nhận toán tử cho autograd trong ngữ cảnh tương ứng; không tự chuyển BN sang eval. `inference_mode` còn có những tối ưu và hạn chế bổ sung đối với tensor tạo bên trong ngữ cảnh.
3. **`requires_grad` và optimizer:** kiểm soát tham số có nhận gradient hay không, và tham số nào được cập nhật bằng `optimizer.step()`. Không tự quyết định BN dùng thống kê nào.

Vì vậy, để validation/inference thông thường vừa đúng hành vi BN vừa tiết kiệm bộ nhớ, dùng **`model.eval()` kết hợp `torch.no_grad()`** (hoặc `torch.inference_mode()` khi phù hợp).

## 4. Running statistics được cập nhật thế nào?

Với `track_running_stats=True`, BatchNorm lưu các bộ đệm `running_mean` và `running_var`, thường khởi tạo tương ứng bằng **0** và **1** trên từng kênh. Chúng là **buffer**, không phải `nn.Parameter` được tối ưu bởi SGD/Adam.

Trong PyTorch, với tham số `momentum=m` (mặc định thường là $0.1$), quy tắc cập nhật có dạng:

$$
\begin{aligned}
\mu_{\mathrm{run}}^{\mathrm{new}}
&=(1-m)\mu_{\mathrm{run}}^{\mathrm{old}}+m\mu_B,\\
v_{\mathrm{run}}^{\mathrm{new}}
&=(1-m)v_{\mathrm{run}}^{\mathrm{old}}+m s_B^2.
\end{aligned}
$$

Ở phương trình thứ hai, $s_B^2$ là **ước lượng phương sai không chệch** của nhóm giá trị trong minibatch:

$$
s_B^2=\frac{1}{m_B-1}\sum_{i=1}^{m_B}(x_i-\mu_B)^2,\qquad m_B>1.
$$

Trong khi đó, **giá trị được dùng để chuẩn hóa ngay trong forward của training** là phương sai dạng biased với mẫu số $m_B$, không phải $m_B-1$. Đây là chi tiết quan trọng khi đối chiếu số liệu thủ công với PyTorch.

**`momentum` của BatchNorm không cùng ngữ nghĩa với momentum của SGD**: giá trị BN càng lớn thì thống kê từ batch mới có trọng số càng cao, chạy theo thay đổi gần đây nhanh hơn nhưng có thể dao động nhiều hơn. Giá trị BN nhỏ hơn làm running stats biến đổi chậm. Với `momentum=None`, PyTorch sử dụng cơ chế **cumulative moving average** dựa trên số batch đã theo dõi; đó không phải mặc định và không phải một số tối ưu cho mọi dữ liệu.

### Vì sao có bộ đệm `num_batches_tracked`?

Khi bật theo dõi running statistics, BatchNorm cũng có bộ đếm số minibatch đã đi qua trong training, thường tên `num_batches_tracked`. Bộ đếm được dùng đặc biệt để quyết định hệ số cập nhật khi `momentum=None`. Bộ đếm tăng theo **số lần forward training qua layer**, không phải số bước optimizer hoặc số epoch.

### Running statistics không phải số liệu của toàn dataset theo nghĩa tuyệt đối

Với EMA, các minibatch gần đây có trọng số lớn hơn. Khi batch có số lượng phần tử khác nhau hoặc có sampling/curriculum thay đổi, running mean/var không nhất thiết trùng với trung bình/phương sai tính chính xác trên toàn bộ tập train. Chúng là **ước lượng đang tích lũy theo quy tắc của mô hình**.

Running variance cũng không được hiểu như “lấy phương sai của toàn bộ tập đã thấy” theo cách đơn giản, bởi vì cập nhật dựa trên phương sai từng nhóm và có thể không phản ánh đầy đủ biến thiên giữa các trung bình nhóm. Đây là lý do cần đánh giá BN dưới chính cách lấy batch được dùng thực tế.

## 5. Ví dụ tính tay: cùng đầu vào, train và eval khác nhau

Xét một kênh có minibatch:

$$
B=[1,3,5,7],\quad m_B=4,\quad \gamma=1,\quad\beta=0.
$$

Giả sử $\varepsilon$ đủ nhỏ để tạm bỏ qua trong tính nhẩm, `running_mean` ban đầu bằng 0, `running_var` ban đầu bằng 1 và BN có `momentum=0.1`.

**Bước 1 — Thống kê minibatch:**

$$
\mu_B=\frac{1+3+5+7}{4}=4,
$$

$$
\sigma_B^2=\frac{(1-4)^2+(3-4)^2+(5-4)^2+(7-4)^2}{4}
=\frac{20}{4}=5.
$$

**Bước 2 — Đầu ra tại training:** vì dùng $\mu_B=4$, $\sigma_B^2=5$:

$$
\hat B_{\mathrm{train}}
=\frac{[-3,-1,1,3]}{\sqrt5}
\approx[-1.3416,-0.4472,0.4472,1.3416].
$$

**Bước 3 — Cập nhật running statistics:** phương sai **không chệch** của batch là $s_B^2=20/3\approx6.6667$. Vì vậy:

$$
\mu_{\mathrm{run}}^{\mathrm{new}}
=0.9\cdot0+0.1\cdot4=0.4,
$$

$$
v_{\mathrm{run}}^{\mathrm{new}}
=0.9\cdot1+0.1\cdot\frac{20}{3}
=\frac{47}{30}\approx1.5667.
$$

**Bước 4 — Ngay sau đó chuyển sang eval và dùng chính minibatch cũ:**

$$
\hat B_{\mathrm{eval}}
=\frac{B-0.4}{\sqrt{1.5667}}
\approx[0.4794,2.0775,3.6757,5.2738].
$$

Số liệu khác hẳn `train` dù không thay đầu vào, $\gamma$ hoặc $\beta$: **eval dùng running stats vừa mới tích lũy**, không dùng mean/var của batch hiện tại. Việc chỉ có một minibatch rồi chuyển ngay sang eval là tình huống cực đoan cho thấy running stats có thể chưa đại diện; sau nhiều batch phù hợp, khác biệt thường có thể giảm nhưng không bắt buộc bằng 0.

### Đối chiếu bằng PyTorch

```python
import torch
from torch import nn

bn = nn.BatchNorm1d(
    num_features=1,
    eps=1e-5,
    momentum=0.1,
    affine=False,
    track_running_stats=True,
)
x = torch.tensor([[1.0], [3.0], [5.0], [7.0]])

bn.train()
train_output = bn(x)
print("train:", train_output.squeeze(-1))
print("running_mean:", bn.running_mean)
print("running_var:", bn.running_var)
# running_mean ~ [0.4]; running_var ~ [1.5667]

bn.eval()
with torch.no_grad():
    eval_output = bn(x)
print("eval:", eval_output.squeeze(-1))

assert not torch.allclose(train_output, eval_output)
```

Nếu đặt `affine=True` với $\gamma=1,\beta=0$, ví dụ giữ nguyên đầu ra. Nếu thay `eps`, các giá trị có thể chênh một chút so với phép tính nhẩm. Nếu gọi lại `bn(x)` nhiều lần khi vẫn ở train, các running stats tiếp tục thay đổi sau mỗi forward.

## 6. BatchNorm chuẩn hóa theo những chiều nào?

Trong PyTorch, số chiều và trục của tensor quyết định nhóm phần tử dùng để tính trung bình/phương sai cho **mỗi kênh**.

| Lớp | Shape đầu vào | Trục kênh | Các phần tử gom để tính một cặp mean/var cho kênh |
| --- | --- | --- | --- |
| `nn.BatchNorm1d(C)` | `[N,C]` | 1 | Trục `N` |
| `nn.BatchNorm1d(C)` | `[N,C,L]` | 1 | Trục `N,L` |
| `nn.BatchNorm2d(C)` | `[N,C,H,W]` | 1 | Trục `N,H,W` |
| `nn.BatchNorm3d(C)` | `[N,C,D,H,W]` | 1 | Trục `N,D,H,W` |

Trong bảng, `N` là số phần tử batch, `C` là số kênh. `BatchNorm1d` có thể được dùng cho MLP và dữ liệu chuỗi bố trí đúng chiều; `BatchNorm2d` phổ biến trong CNN xử lý ảnh hoặc spectrogram; `BatchNorm3d` phù hợp dữ liệu thể tích/video trong bố trí tensor tương ứng.

Một điểm dễ nhầm: với ảnh `[N,C,H,W]`, BatchNorm2d **không** tính độc lập một mean/var cho mỗi ảnh; nó tính mean/var cho mỗi kênh trên cả batch **và các vị trí không gian**. Việc tính theo `H,W` giúp BN2d có thể còn đủ phần tử để thống kê khi `N=1` nhưng `H\cdot W>1`. Tuy vậy, batch nhỏ vẫn có thể khiến thống kê khác nhau mạnh hoặc không đại diện, tùy dữ liệu.

### Ví dụ shape và buffer

```python
import torch
from torch import nn

bn1 = nn.BatchNorm1d(16)
x1 = torch.randn(8, 16)
assert bn1(x1).shape == x1.shape
assert bn1.running_mean.shape == (16,)
assert bn1.running_var.shape == (16,)

bn2 = nn.BatchNorm2d(32)
x2 = torch.randn(4, 32, 20, 20)
assert bn2(x2).shape == x2.shape
assert bn2.running_mean.shape == (32,)

bn3 = nn.BatchNorm3d(8)
x3 = torch.randn(2, 8, 4, 16, 16)
assert bn3(x3).shape == x3.shape
```

Không dùng `BatchNorm2d` trực tiếp cho tensor theo thứ tự `[N,H,W,C]` nếu chưa chuyển trục thành `[N,C,H,W]`; thư viện sẽ coi chiều thứ hai là số kênh, dẫn đến lỗi shape hoặc chuẩn hóa sai ý định.

## 7. Viết đúng vòng training, validation và inference

Với một bộ phân loại ảnh sử dụng convolution, BatchNorm, ReLU và head phân loại, có thể tổ chức code theo mẫu sau. Các tensor và loader thật phải được cung cấp từ pipeline dữ liệu; ví dụ dưới đây minh họa **đúng cơ chế chuyển chế độ**.

```python
import torch
from torch import nn


class SmallCNN(nn.Module):
    def __init__(self, num_classes: int = 4):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(16),
            nn.ReLU(),
            nn.Conv2d(16, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(32),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.head = nn.Linear(32, num_classes)

    def forward(self, x):
        h = self.features(x).flatten(start_dim=1)
        return self.head(h)  # logits chưa softmax


model = SmallCNN(num_classes=4)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
criterion = nn.CrossEntropyLoss()

# Minh họa 2 batch train và 1 batch validation.
train_batches = [
    (torch.randn(8, 3, 32, 32),
     torch.randint(0, 4, (8,), dtype=torch.long))
    for _ in range(2)
]
valid_batches = [
    (torch.randn(5, 3, 32, 32),
     torch.randint(0, 4, (5,), dtype=torch.long))
]

for epoch in range(3):
    model.train()  # BẬT batch stats/update running stats
    for x, y in train_batches:
        optimizer.zero_grad(set_to_none=True)
        logits = model(x)
        loss = criterion(logits, y)
        loss.backward()
        optimizer.step()

    model.eval()  # DÙNG running stats và tắt Dropout (nếu có)
    correct = 0
    total = 0
    with torch.no_grad():  # không cần lưu đồ thị gradient
        for x, y in valid_batches:
            logits = model(x)
            pred = logits.argmax(dim=1)
            correct += (pred == y).sum().item()
            total += y.numel()
    print("epoch", epoch, "valid accuracy", correct / total)
```

Ví dụ dùng dữ liệu **ngẫu nhiên**, nên độ chính xác không có giá trị khoa học; mục đích chỉ là làm rõ luồng train/validation. Điểm mấu chốt:

1. Gọi `model.train()` ở **đầu mỗi epoch huấn luyện**, đặc biệt sau một lượt validation đã gọi `model.eval()`.
2. Gọi `model.eval()` trước validation/test/inference. Nếu quên, BN cập nhật buffer bằng **dữ liệu validation/test** và kết quả còn phụ thuộc vào các mẫu ghép cùng batch.
3. Dùng `torch.no_grad()` hoặc `torch.inference_mode()` để tránh chi phí autograd không cần thiết khi suy luận. Chỉ dùng `no_grad()` mà quên `eval()` **không đủ**.
4. Không dùng `optimizer.step()` ở validation. Với các bài toán cần gradient đầu vào khi đánh giá, có thể vẫn đặt `model.eval()` nhưng để autograd hoạt động cho phép tính đó.
5. Gọi `eval()` không thay đổi trạng thái `requires_grad` và không tự đưa các tham số về trạng thái “frozen”.

### Sai lầm tinh vi: validation trong train làm nhiễm running statistics

Giả sử một epoch kết thúc, code vẫn đang ở `model.train()` và chạy validation dưới `with torch.no_grad():`. BN vẫn:

- Tính mean/var từ **batch validation**;
- Cập nhật `running_mean`/`running_var` với phân bố validation;
- Tạo kết quả validation phụ thuộc vào cách chia batch và thứ tự mẫu.

Điều này là **rò rỉ thông tin từ tập đánh giá vào trạng thái mô hình**, dù không hề có `loss.backward()` hoặc `optimizer.step()`. Cần xem một pipeline như vậy là lỗi đánh giá, không coi đó là “cách tính metric khác nhưng hợp lệ”.

## 8. `track_running_stats=False`: trường hợp ngoại lệ quan trọng

Nếu khởi tạo:

```python
from torch import nn

bn = nn.BatchNorm1d(4, track_running_stats=False)
assert bn.running_mean is None
assert bn.running_var is None
```

BatchNorm **không tạo running mean/var để dùng ở eval**. Khi đó, cả ở chế độ `train` lẫn `eval`, layer dùng **thống kê của batch hiện tại** để chuẩn hóa. Vì thế:

| Cấu hình BN | Train | Eval |
| --- | --- | --- |
| `track_running_stats=True` (phổ biến) | Dùng mean/var của batch; cập nhật running stats | Dùng running stats, không cập nhật |
| `track_running_stats=False` | Dùng mean/var của batch; không có running stats | **Vẫn dùng mean/var của batch**, dù `eval()` đã gọi |

Điều này có hệ quả thực tế:

- Kết quả của một mẫu **có thể thay đổi** khi đặt cùng mẫu đó vào batch khác nhau ở eval.
- Với tensor `[N,C]`, nếu chỉ có **một giá trị cho mỗi kênh**, BN không thể ước lượng phương sai trong đường train-style và PyTorch thường báo lỗi cần hơn một giá trị trên mỗi kênh.
- Tắt theo dõi running stats không tự làm BN trở thành LayerNorm hoặc InstanceNorm; **những trục thống kê vẫn là trục của BatchNorm**.
- Khi triển khai dự đoán từng mẫu và yêu cầu tính độc lập giữa các yêu cầu, cấu hình này cần cân nhắc đặc biệt.

### Đối chiếu cùng một mẫu ở hai batch khác nhau

```python
import torch
from torch import nn

bn = nn.BatchNorm1d(1, affine=False, track_running_stats=False)
bn.eval()  # eval KHÔNG tạo running stats khi track_running_stats=False

sample = torch.tensor([[1.0]])
batch_a = torch.cat([sample, torch.tensor([[3.0], [5.0]])], dim=0)
batch_b = torch.cat([sample, torch.tensor([[1.0], [1.0]])], dim=0)

with torch.no_grad():
    value_a = bn(batch_a)[0].item()
    value_b = bn(batch_b)[0].item()

print(value_a, value_b)  # thường khác nhau
assert abs(value_a - value_b) > 0.5
```

Trong `batch_a`, mẫu giá trị 1 nằm dưới mean của batch; trong `batch_b`, tất cả giá trị bằng nhau nên đầu ra của mẫu đó xấp xỉ 0. Dù ở eval, việc đổi **các mẫu đi kèm** đã làm đổi dự đoán qua BN.

### Có nên bật/tắt `track_running_stats` sau khi layer đã tạo?

Thay cờ cấu hình trên một layer **đã có buffer** không tự động chuyển buffer đã có thành `None` hoặc tạo buffer thiếu. Để kiểm soát hành vi đúng, nên cấu hình từ lúc khởi tạo lớp và kiểm tra `running_mean/running_var`; nếu thay đổi thiết kế, tạo lớp mới hoặc quản lý trạng thái một cách tường minh. Không giả định chỉ gán `bn.track_running_stats = False` lúc runtime sẽ luôn cho chính xác hành vi “tắt running stats” trên mọi trạng thái buffer hiện có.

## 9. Minibatch nhỏ: khi nào BatchNorm kém phù hợp?

BatchNorm phụ thuộc thống kê trên các giá trị đang gom. Khi số giá trị hiệu dụng trên mỗi kênh quá ít, các ước lượng có thể nhiễu hoặc không tính được trong chế độ cần batch stats.

### Trường hợp dễ gây lỗi

```python
import torch
from torch import nn

bn = nn.BatchNorm1d(8)
bn.train()
single_sample = torch.randn(1, 8)

try:
    bn(single_sample)
except ValueError as exc:
    print("Ví dụ lỗi khi chỉ có một giá trị trên mỗi kênh:")
    print(exc)

bn.eval()  # track_running_stats=True, dùng buffer
with torch.no_grad():
    output = bn(single_sample)
assert output.shape == single_sample.shape
```

Với `BatchNorm1d` trên `[N,C]`, $N=1$ trong training thường không đủ phần tử mỗi kênh. Nhưng với `BatchNorm2d` trên `[1,C,H,W]` và $H\cdot W>1$, BN vẫn có nhiều phần tử mỗi kênh, nên **không mặc nhiên lỗi chỉ vì batch size bằng 1**.

### Batch cuối nhỏ

Nếu dataset có $N_{\mathrm{samples}}$ không chia hết cho batch size, batch cuối có thể chỉ còn 1 mẫu. Với MLP + `BatchNorm1d`, training có thể thất bại ở batch cuối. Một lựa chọn là `DataLoader(..., drop_last=True)` cho tập train, nhưng việc bỏ batch cuối **làm thay đổi số mẫu được thấy ở mỗi epoch**. Các lựa chọn khác là điều chỉnh batch/sampler hoặc dùng phương pháp normalization không phụ thuộc batch.

Không nên đặt `drop_last=True` một cách máy móc cho validation/test: có thể bỏ mất dữ liệu đánh giá. Với BN dùng running stats tại eval, batch size bằng 1 vẫn hợp lệ về mặt thống kê BN.

### Gradient accumulation không tăng batch thống kê của BN

Ví dụ, thực hiện bốn lần forward/backward, mỗi lần batch size 2, sau đó mới gọi `optimizer.step()` để mô phỏng batch gradient size 8. **BatchNorm vẫn tính mean/var trên từng microbatch size 2**, không tính trên tập 8 phần tử gộp, trừ khi có cơ chế chuyên biệt. Vì thế gradient accumulation có thể giúp ngân sách bộ nhớ nhưng không tự khắc phục thống kê BN nhiễu.

### Các chiến lược cần cân nhắc

- Tăng batch hiệu dụng **thực sự trong forward của BN** nếu tài nguyên cho phép.
- Với CNN có batch nhỏ, thử `GroupNorm` hoặc biến thể chuẩn hóa ít phụ thuộc batch; với Transformer/thao tác chuỗi, `LayerNorm`/`RMSNorm` thường phổ biến.
- Nếu huấn luyện phân tán và mỗi GPU có ít mẫu, cân nhắc `SyncBatchNorm` **khi kiến trúc/hạ tầng tương thích**, để đồng bộ thống kê batch giữa các tiến trình.
- Khi fine-tune với dataset nhỏ, cân nhắc **giữ BN ở eval** để dùng running stats có sẵn, hoặc hiệu chỉnh running stats bằng dữ liệu train đại diện; cần đánh giá tác động và ghi rõ quy trình.

Không có lựa chọn thay thế nào luôn thắng BN. Quyết định nên dựa trên loại dữ liệu, kích thước batch, phần cứng, phân phối train/validation và chi phí suy luận.

## 10. BatchNorm so với LayerNorm, GroupNorm và InstanceNorm

Các lớp normalization khác nhau chủ yếu ở **những trục nào được dùng để tính thống kê**, việc có running buffer, và cách chúng phụ thuộc vào các mẫu khác.

| Phương pháp | Nhóm phần tử để lấy thống kê | Khi nào thường gặp | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **BatchNorm2d** | Mỗi kênh trên `N,H,W` | CNN với batch tương đối ổn định | Mặc định train dùng batch stats, eval dùng running stats. |
| **LayerNorm** | Các chiều cuối do `normalized_shape` quy định **trong mỗi mẫu** | Transformer, sequence model, nhiều MLP | Cùng cách tính thống kê trong train/eval; không phụ thuộc batch theo cùng nghĩa BN. |
| **GroupNorm** | Các kênh chia theo nhóm và các chiều không gian **trong mỗi mẫu** | CNN batch nhỏ, segmentation | Dùng thống kê từ input ở cả train và eval, không cần running stats. |
| **InstanceNorm** | Trên không gian của mỗi cặp mẫu–kênh | Một số CNN/generative/style models | Nhiều cấu hình mặc định không theo dõi running stats; nếu bật, hành vi eval có thể khác. |
| **RMSNorm** | Trung bình bình phương trên những chiều đã chọn, không trừ mean | Transformer/sequence model | Không chuẩn hóa về mean 0; thường dùng thống kê input trong cả train/eval. |

Ví dụ BatchNorm2d dùng một mean/var chung cho **mỗi kênh của toàn minibatch**; GroupNorm chia kênh thành nhóm và chuẩn hóa riêng từng **mẫu**. LayerNorm cho tensor `[B,T,D]` thường chuẩn hóa trên chiều đặc trưng $D$ của **từng token** khi đặt `normalized_shape=D`. Tùy cấu hình normalized shape, LayerNorm có thể chuẩn hóa trên tập chiều khác, nên không chỉ mô tả bằng tên lớp.

### Ví dụ CNN nhỏ: thay BN bằng GroupNorm

```python
import torch
from torch import nn

bn_block = nn.Sequential(
    nn.Conv2d(3, 32, 3, padding=1, bias=False),
    nn.BatchNorm2d(32),
    nn.ReLU(),
)

gn_block = nn.Sequential(
    nn.Conv2d(3, 32, 3, padding=1, bias=False),
    nn.GroupNorm(num_groups=8, num_channels=32),
    nn.ReLU(),
)

x = torch.randn(1, 3, 32, 32)
assert bn_block(x).shape == gn_block(x).shape == (1, 32, 32, 32)
```

Ví dụ shape cho thấy thay thế khả thi về kích thước tensor nhưng **không chứng minh hai block học tốt tương đương**. Nếu đổi BN sang GN, trạng thái tham số học, số lượng nhóm, hyperparameter và checkpoint pretrained có thể cần được xử lý lại.

## 11. Fine-tuning và “đóng băng” BatchNorm: ba tình huống khác nhau

Khi fine-tune một backbone đã huấn luyện trên dữ liệu lớn, người dùng thường nói “freeze BN” nhưng câu này **mơ hồ**. Ít nhất phải phân biệt:

| Mục tiêu | Hành động | Điều vẫn có thể diễn ra |
| --- | --- | --- |
| **Không cập nhật running stats** | Đặt riêng BN ở `eval()` với `track_running_stats=True` | $\gamma,\beta$ vẫn nhận gradient nếu chưa freeze; các layer khác vẫn train. |
| **Không cập nhật affine BN** | Đặt `requires_grad_(False)` cho `weight`/`bias` của BN, hoặc loại khỏi optimizer | Nếu BN vẫn ở `train()`, running stats **vẫn cập nhật** khi forward. |
| **Đóng băng cả running stats và affine** | Đặt BN ở `eval()` **và** tắt gradient của affine parameters | Các layer khác vẫn có thể học; dữ liệu mới đi qua BN theo thống kê đã lưu. |

### Ví dụ freeze cả buffer và affine trong backbone

```python
from torch import nn


def freeze_batchnorm(module: nn.Module):
    """Giữ BN dùng running stats và đóng băng gamma/beta."""
    if isinstance(
        module, (nn.BatchNorm1d, nn.BatchNorm2d, nn.BatchNorm3d)
    ):
        module.eval()
        for parameter in module.parameters(recurse=False):
            parameter.requires_grad_(False)


# Với model đã khởi tạo:
# model.train()
# model.apply(freeze_batchnorm)
#
# Lưu ý: mỗi lần gọi lại model.train() sẽ chuyển BN về train;
# do đó phải áp dụng freeze_batchnorm lại sau model.train()
# hoặc triển khai cơ chế quản lý chế độ riêng trong vòng train.
```

**Vấn đề thứ tự:** `model.train()` gọi trên mô hình cha sẽ chuyển các module con (bao gồm BN) trở về training. Nếu bạn muốn phần backbone giữ BN ở eval trong khi head vẫn học, cần đặt lại BN sau khi gọi train ở mỗi epoch, hoặc viết lớp/quy trình riêng có kiểm tra trạng thái.

Nếu BN có `track_running_stats=False` và không có running buffers, đặt `eval()` **không làm nó sử dụng thống kê cố định**; cần xử lý kiến trúc hoặc cấu hình lại normalization để có hành vi mong muốn.

### Khi phân phối dữ liệu mới khác tập pretrained

Giữ running stats pretrained có thể hữu ích khi dataset nhỏ, nhưng nếu miền dữ liệu đổi mạnh (ảnh y tế so với ảnh tự nhiên, spectrogram từ thiết bị khác, cảm biến thay đổi), các buffer cũ có thể không đại diện. Có ba hướng thí nghiệm:

1. **Giữ BN cố định** để giảm dao động từ batch nhỏ.
2. **Cho BN cập nhật trên tập train mới**, cùng các trọng số khác nếu phù hợp.
3. **Hiệu chỉnh riêng running statistics** bằng một tập dữ liệu train đại diện, với quy trình có kiểm soát và ghi checkpoint trước/sau.

Không hiệu chỉnh running stats bằng **validation/test** rồi vẫn gọi đó là đánh giá độc lập. Nếu dùng dữ liệu production chưa có nhãn để thích nghi miền, phải xác định đây là một giao thức *test-time adaptation* riêng và báo cáo khác với suy luận thông thường; không lẫn vào benchmark độc lập.

## 12. Kiểm tra BN bằng buffer, gradient và checkpoint

Khi nghi ngờ train/eval đang hoạt động sai, đừng chỉ nhìn loss hoặc accuracy. Hãy kiểm tra:

- Trạng thái `module.training` của từng lớp BN.
- Giá trị `running_mean`, `running_var` và `num_batches_tracked`.
- `weight` và `bias` của BN có `requires_grad=True` không.
- Sau một lượt validation, các buffer BN **có bị thay đổi ngoài ý muốn không**.
- Checkpoint có chứa buffer BN và khi tải lại mô hình có dùng đúng cấu hình kiến trúc không.

### Kiểm tra buffer thay đổi ở train nhưng không đổi ở eval

```python
import torch
from torch import nn

bn = nn.BatchNorm1d(num_features=2, momentum=0.1)
x = torch.tensor([
    [1.0, 2.0],
    [3.0, 4.0],
    [5.0, 6.0],
])

before = bn.running_mean.detach().clone()
bn.train()
with torch.no_grad():
    _ = bn(x)  # không lưu gradient, nhưng BN VẪN cập nhật buffer

after_train = bn.running_mean.detach().clone()
assert not torch.allclose(before, after_train)
assert torch.allclose(after_train, torch.tensor([0.3, 0.4]))

bn.eval()
before_eval = bn.running_mean.detach().clone()
with torch.no_grad():
    _ = bn(x * 10)  # phân phối input thay đổi mạnh
after_eval = bn.running_mean.detach().clone()
assert torch.equal(before_eval, after_eval)  # eval không đổi buffer

print("BN training mode:", bn.training)
print("running mean:", bn.running_mean)
print("tracked batches:", bn.num_batches_tracked)
```

Đoạn này cho thấy `torch.no_grad()` **không ngăn update buffer** khi BN ở training. Ngược lại, `eval()` không cần `no_grad()` mới ngăn được cập nhật running stats; `no_grad()` chỉ làm phần tính toán forward không được theo dõi cho autograd. Không nên dùng `torch.no_grad()` cho training thực sự vì gradient của tham số mô hình sẽ không được xây dựng.

### `state_dict` lưu gì?

Với BatchNorm có `affine=True` và `track_running_stats=True`, `state_dict` thường chứa:

| Tên trong state của một BN | Loại | Ý nghĩa |
| --- | --- | --- |
| `weight` | `nn.Parameter` | $\gamma$, hệ số scale học được. |
| `bias` | `nn.Parameter` | $\beta$, hệ số shift học được. |
| `running_mean` | buffer | Mean tích lũy qua các lần forward training. |
| `running_var` | buffer | Variance tích lũy qua các lần forward training. |
| `num_batches_tracked` | buffer | Số minibatch được theo dõi. |

`state_dict` của toàn mô hình chứa các trạng thái tương ứng với prefix của module, chẳng hạn `features.1.running_mean`. Nếu chỉ lưu một tập tham số tối giản và bỏ BN buffers, hành vi inference sau khi tải lại có thể khác hẳn checkpoint gốc.

```python
from torch import nn

bn = nn.BatchNorm2d(4)
expected = {
    "weight", "bias", "running_mean",
    "running_var", "num_batches_tracked",
}
assert expected.issubset(set(bn.state_dict().keys()))
print(sorted(bn.state_dict().keys()))
```

Chú ý **`model.eval()` không phải trạng thái được lưu như một cờ triển khai vĩnh viễn trong trọng số**. Khi tạo model mới và load checkpoint, cần gọi `model.eval()` một cách tường minh trước suy luận. Nếu có tính năng khác như Dropout, việc quên eval cũng ảnh hưởng những layer đó.

### Xác nhận tính bất biến theo cách chia batch

Với `track_running_stats=True`, model đã cố định trọng số và ở `eval()`, một mẫu riêng lẻ và mẫu đó nằm trong batch lớn thường cho kết quả rất gần nhau trong cùng điều kiện tính. Có thể kiểm tra:

```python
import torch
from torch import nn

model = nn.Sequential(
    nn.Linear(6, 4),
    nn.BatchNorm1d(4),
    nn.ReLU(),
    nn.Linear(4, 2),
)

# Minh họa cập nhật BN running stats trên data train đại diện.
model.train()
with torch.no_grad():
    for _ in range(10):
        _ = model(torch.randn(16, 6))

model.eval()
sample = torch.randn(1, 6)
other_samples = torch.randn(7, 6)
batch = torch.cat([sample, other_samples], dim=0)

with torch.no_grad():
    alone = model(sample)
    together = model(batch)[:1]

assert torch.allclose(alone, together, atol=1e-5, rtol=1e-5)
```

Trong thực tế, khác biệt số học rất nhỏ vẫn có thể xuất hiện do cách tính toán của kernel/thiết bị. Không nên diễn giải một sai lệch làm tròn cực nhỏ là bằng chứng BatchNorm đang dùng thống kê khác.

## 13. BatchNorm trong kiến trúc: vị trí và ràng buộc

### MLP và CNN

Một mẫu khối CNN thường gặp:

$$
h_{\ell+1}
=\operatorname{ReLU}\!\left(
\operatorname{BatchNorm}\!\left(
\operatorname{Conv}(h_\ell)\right)\right).
$$

Lớp convolution trước BN đôi khi không cần bias riêng (`bias=False`) vì BN có tham số dịch chuyển $\beta$; điều này là một **lựa chọn kiến trúc thường dùng**, không phải luật bắt buộc cho mọi cách sắp xếp và mọi trường hợp `affine=False`.

BN trong ResNet cần tôn trọng vị trí **skip connection, activation và normalization** của block cụ thể. Không tự thay thứ tự lớp chỉ vì hai biểu thức đều có “Conv + BN + ReLU”: `Conv→BN→ReLU` và `BN→ReLU→Conv` là hai thiết kế khác nhau, có thể cho dynamics và trạng thái checkpoint khác nhau.

### Transformer, chuỗi và đồ thị

Với tensor Transformer `[B,T,D]`, **LayerNorm/RMSNorm** thường được ưu tiên vì chuẩn hóa theo đặc trưng trong từng token và không phụ thuộc vào các token thuộc mẫu khác theo cách BN. BatchNorm vẫn có thể được dùng trong kiến trúc chuỗi chuyên biệt, nhưng phải định nghĩa rõ trục và **mask padding**; nếu các bước padding bị đưa vào batch statistics như dữ liệu thật, running stats có thể lệch.

Trong mô hình xử lý chuỗi thời gian hoặc audio, các batch có độ dài thay đổi và lượng padding khác nhau có thể làm thống kê BN phụ thuộc vào cách gom batch. Với GNN, kích thước đồ thị và số nút trong minibatch không đồng đều cũng cần được tính đến khi chọn lớp chuẩn hóa. Một kỹ thuật gọi là *batch normalization* trong thư viện GNN có thể có quy ước gom nút/đồ thị và API khác; cần kiểm tra đúng định nghĩa của lớp đang dùng.

### Phân tán: `SyncBatchNorm`

Trong training nhiều GPU, một BN thông thường thường chỉ nhìn thấy thống kê của **microbatch tại thiết bị/process cục bộ**. `nn.SyncBatchNorm` có thể đồng bộ thống kê trên các tiến trình tham gia nhóm đồng bộ trong thiết lập phân tán được hỗ trợ (thường dùng với DDP, một GPU mỗi process). Điều này làm tăng số phần tử góp vào thống kê nhưng có **chi phí truyền thông**.

- Khi **training**, `SyncBatchNorm` dùng thống kê đồng bộ theo nhóm ở những thiết lập phù hợp.
- Khi **evaluation**, với running stats bật, vẫn dùng running buffer thay vì yêu cầu batch hiện tại có nhiều mẫu.
- Đồng bộ thống kê không thay thế việc dùng dữ liệu đại diện, và không bảo đảm cải thiện trên mọi kiến trúc.

## 14. Thiết kế thí nghiệm kiểm chứng chế độ train/eval

Một báo cáo “dùng BatchNorm giúp tăng accuracy” sẽ không đáng tin nếu cách gọi eval, batch size hoặc running stats khác nhau giữa các cấu hình. Nên chuẩn bị hai nhóm thí nghiệm riêng.

### Nhóm A — Thí nghiệm hành vi của BatchNorm

Giữ **cùng một mô hình, cùng trọng số, cùng tensor đầu vào** và đo:

1. Đầu ra BN tại train sau khi tính batch stats.
2. `running_mean/running_var` trước và sau forward train.
3. Đầu ra BN tại eval trên cùng tensor sau một số lượt training.
4. Kết quả eval với batch size 1 và batch size lớn khi dùng running stats.
5. Sự thay đổi khi đặt `track_running_stats=False` từ lúc tạo lớp.

Với nhóm A, việc output train và eval khác nhau là **đặc điểm thiết kế** chứ chưa phải lỗi; lỗi chỉ xuất hiện khi dùng nhầm thống kê trong bối cảnh không mong muốn hoặc đánh giá sai giả định.

### Nhóm B — Ablation chất lượng mô hình

Giữ cố định tập train/validation/test, preprocessing, kiến trúc (trừ lớp normalization cần thay), head, loss và ngân sách training. So sánh có kiểm soát các lựa chọn:

| Cấu hình | Batch ở training | Norm | Cách kiểm tra |
| --- | --- | --- | --- |
| A | Vừa/lớn | BatchNorm | Track train/eval metric, BN buffers và batch size. |
| B | Nhỏ | BatchNorm | Kiểm tra nhiễu thống kê, thời gian train, metric theo seed. |
| C | Nhỏ | GroupNorm | So sánh trên cùng backbone/head và tài nguyên. |
| D | Phù hợp kiến trúc | LayerNorm hoặc RMSNorm | Đánh giá theo trục dữ liệu và đặc điểm task. |
| E | Nhỏ khi fine-tune | BN ở eval + affine có thể học hoặc freeze | Ghi rõ phần nào được freeze. |

Những điểm cần giữ/ghi cụ thể:

- **Dataset/split:** cố định phiên bản, dữ liệu đồng nhất theo nhóm nguồn, tránh rò rỉ từ validation/test.
- **Optimizer và learning-rate schedule:** cùng số bước cập nhật hoặc cùng ngân sách thời gian; nếu tune riêng, dùng ngân sách tìm kiếm tương đương.
- **Batch size:** đây là một **biến ảnh hưởng trực tiếp** tới thống kê BN, không chỉ tốc độ tính toán.
- **Seed và độ lặp lại:** chạy nhiều seed, báo trung bình và độ phân tán; kiểm tra khác biệt trên lớp hiếm và dữ liệu miền khác.
- **Theo dõi train vs eval:** log loss/metric theo đúng mode và so sánh thay đổi khi running stats tích lũy.
- **Gradient:** quan sát gradient norms, mất ổn định số, hiệu ứng learning rate và điều chuẩn.
- **Tài nguyên:** đo thời gian bước train, độ trễ inference, bộ nhớ, chi phí đồng bộ nếu dùng SyncBN.

### Ví dụ đọc nhanh thống kê mà không thay đổi mô hình

```python
import torch
from torch import nn


@torch.no_grad()
def snapshot_bn_buffers(model: nn.Module):
    snapshots = {}
    for name, module in model.named_modules():
        if isinstance(
            module, (nn.BatchNorm1d, nn.BatchNorm2d, nn.BatchNorm3d)
        ):
            snapshots[name] = {
                "training": module.training,
                "running_mean": (
                    None if module.running_mean is None
                    else module.running_mean.detach().cpu().clone()
                ),
                "running_var": (
                    None if module.running_var is None
                    else module.running_var.detach().cpu().clone()
                ),
                "num_batches_tracked": (
                    None if module.num_batches_tracked is None
                    else int(module.num_batches_tracked.item())
                ),
            }
    return snapshots


model = nn.Sequential(
    nn.Linear(8, 8),
    nn.BatchNorm1d(8),
    nn.ReLU(),
)
model.train()
_ = model(torch.randn(4, 8))
print(snapshot_bn_buffers(model))
```

Hàm chỉ đọc buffer và sao chép ra CPU để xem, không gọi forward nên không tự làm cập nhật thống kê. Giá trị snapshot giúp đối chiếu buffer giữa trước/sau validation, checkpoint hoặc quá trình fine-tune.

## 15. Các lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Gọi validation sau training mà quên `model.eval()` | BN dùng batch stats của validation và làm thay đổi buffer | Chuyển eval rõ ràng trước đánh giá. |
| Chỉ gọi `torch.no_grad()` để “đóng băng BN” | Autograd tắt nhưng BN vẫn có thể cập nhật buffer ở train | Dùng `eval()` cho BN nếu cần ngăn running update. |
| Chỉ gọi `model.eval()` để “freeze trọng số” | Eval không đổi `requires_grad` hay optimizer | Tắt gradient hoặc cấu hình optimizer phù hợp. |
| Tiếp tục training sau validation mà quên `model.train()` | BN vẫn dùng running stats và Dropout có thể vẫn tắt | Gọi train ở đầu epoch/pha training. |
| Chỉ có một giá trị trên mỗi kênh ở BN training | Không đủ phần tử để thống kê theo đường train-style | Điều chỉnh batch hoặc dùng norm khác; kiểm tra chiều không gian. |
| Tưởng gradient accumulation làm BN thấy batch lớn | BN tính stats tại từng forward microbatch | Tăng batch thực hoặc chọn normalization khác. |
| Đánh giá BN tắt tracking như BN thường ở eval | BN không có running buffer và vẫn dùng thống kê batch | Kiểm tra cấu hình `track_running_stats`. |
| Coi `momentum=0.1` giống SGD momentum 0.1 | Công thức update BN đặt trọng số 0.1 lên thống kê batch mới | Dùng đúng công thức EMA của BN. |
| Thấy running variance khác variance batch rồi kết luận bug | Forward train dùng biased variance; update buffer dùng unbiased estimate | Đối chiếu đúng mẫu số và thời điểm buffer được cập nhật. |
| Dùng dữ liệu test để cập nhật stats rồi đánh giá độc lập | Trạng thái mô hình đã thích nghi với tập test | Đánh giá lại theo giao thức không rò rỉ; adaptation phải tách riêng. |
| Freeze BN trước `model.train()` rồi không reapply | Lệnh train trên module cha bật train ở BN con | Đặt lại mode BN sau mỗi lần train hoặc thiết kế cơ chế giữ freeze. |
| Load checkpoint nhưng quên `eval()` | Mô hình mới thường ở mode train | Gọi eval trước suy luận. |
| Chia ảnh/chunk theo batch khác khi eval với `track_running_stats=False` | Output phụ thuộc các mẫu cùng batch | Tránh cấu hình này nếu cần dự đoán độc lập từng mẫu. |

## 16. Bài tập tự luyện

### Bài A — Tính thống kê và cập nhật buffer

BN một kênh nhận minibatch $[2,4,6,8]$. Giả sử $\varepsilon$ rất nhỏ, $\gamma=1,\beta=0$, `running_mean` ban đầu $0$, `running_var` ban đầu $1$, `momentum=0.2`.

1. Tính $\mu_B$, phương sai dùng để chuẩn hóa trong training.
2. Tính phương sai không chệch dùng để cập nhật running variance.
3. Tính running mean/variance sau một lần forward training.
4. Với đầu vào giá trị 2, nêu công thức đầu ra ở train và eval ngay sau bước cập nhật.

### Bài B — Phân biệt eval và no_grad

Đoạn mã sau đã kết thúc training và muốn đánh giá bằng tập test:

```python
with torch.no_grad():
    for x, y in test_loader:
        logits = model(x)
        # tính metrics
```

Mô hình có BatchNorm2d và Dropout, và trước đoạn trên `model.training=True`. Hãy xác định lỗi và sửa mã để đánh giá thông thường không gây thay đổi trạng thái chạy.

### Bài C — Batch size 1

Với `nn.BatchNorm1d(16)`, input shape `[1,16]` trong training có thể gây lỗi. Với `nn.BatchNorm2d(16)` và input shape `[1,16,8,8]`, liệu có nhất thiết lỗi không? Giải thích dựa trên số giá trị trên mỗi kênh.

### Bài D — Freeze BN ở backbone

Bạn fine-tune một CNN pretrained trên dữ liệu ảnh mới rất nhỏ. Nhóm muốn **không cập nhật running stats và cũng không cập nhật gamma/beta**, nhưng vẫn học các lớp convolution/head còn lại. Hãy mô tả chính xác các thao tác cần làm và một lỗi có thể xuất hiện khi bắt đầu epoch mới.

### Bài E — Không theo dõi running stats

Một layer được tạo với `track_running_stats=False`. Sau khi gọi `model.eval()`, kết quả dự đoán của một mẫu thay đổi khi mẫu đó được ghép với các mẫu khác vào batch. Đây có nhất thiết là bug của PyTorch không? Giải thích và đưa ra hai hướng giải quyết phù hợp nếu hệ thống cần inference từng mẫu.

### Bài F — Gradient accumulation

Bạn không đủ GPU RAM cho batch size 64 nên dùng microbatch size 4 và tích lũy gradient 16 bước rồi cập nhật optimizer. BatchNorm trong mỗi forward đang tính thống kê trên bao nhiêu mẫu ở MLP dạng `[B,C]`? Nếu kết quả BN dao động mạnh, có những lựa chọn nào?

### Bài G — Kiểm tra tính công bằng của một thí nghiệm

Hai CNN giống nhau được so sánh: mô hình A dùng BN và được đánh giá bằng `eval()`, mô hình B cũng dùng BN nhưng đánh giá khi vẫn ở `train()`. B có điểm validation cao hơn. Có thể kết luận B có normalization tốt hơn không? Bạn sẽ chuẩn hóa quy trình ra sao?

### Đáp án tự đối chiếu

**A.** $\mu_B=(2+4+6+8)/4=5$. Phương sai biased:

$$
\sigma_B^2=[(2-5)^2+(4-5)^2+(6-5)^2+(8-5)^2]/4
=20/4=5.
$$

Phương sai không chệch là $20/3\approx6.6667$. Running mean mới $=0.8\cdot0+0.2\cdot5=1$. Running var mới $=0.8\cdot1+0.2\cdot20/3=0.8+4/3=32/15\approx2.1333$. Giá trị 2 ở train có $\hat x=(2-5)/\sqrt5\approx-1.3416$; ở eval ngay sau đó có $\hat x=(2-1)/\sqrt{32/15}\approx0.6847$. Phép tính nhẩm bỏ qua $\varepsilon$ như đề bài.

**B.** Thiếu `model.eval()`. `no_grad()` không chuyển BN sang running stats và không tắt Dropout. Sửa:

```python
model.eval()
with torch.no_grad():
    for x, y in test_loader:
        logits = model(x)
        # tính metrics
```

Nếu quay lại training, gọi lại `model.train()` trước pha train.

**C.** BN1d trên `[1,16]` chỉ có **1 giá trị/kênh**, nên train-style normalization không hợp lệ. BN2d trên `[1,16,8,8]` có **64 giá trị/kênh**, thường không báo cùng lỗi đó; điều này không bảo đảm thống kê đủ ổn định cho bài toán thực tế.

**D.** Đặt các lớp BN vào `eval()` để không update running stats; đặt `requires_grad_(False)` cho tham số affine BN (weight/bias); các lớp convolution/head khác vẫn train/nhận gradient. Nếu gọi lại `model.train()` trên module cha ở đầu epoch, BN có thể bị bật lại train; phải đặt BN về eval **sau** lệnh ấy hoặc có cơ chế giữ chế độ.

**E.** Không nhất thiết là bug. Với `track_running_stats=False`, cả train và eval đều dùng mean/var của batch hiện tại, nên cùng mẫu có thể cho đầu ra khác nếu batch khác. Có thể dùng BN có running stats được huấn luyện/calibrate phù hợp, hoặc thay normalization không phụ thuộc batch như LayerNorm/GroupNorm theo kiến trúc. Không chỉ đơn giản gọi `eval()` là đủ.

**F.** Với MLP `[B,C]`, BN thấy **4 mẫu mỗi forward**, không phải 64. Gradient accumulation chỉ gộp đóng góp gradient trước optimizer step. Cân nhắc batch train thực sự lớn hơn, GroupNorm/LayerNorm khi phù hợp, hoặc các giải pháp chuẩn hóa/chế độ freeze BN đã được đánh giá riêng.

**G.** Không thể kết luận vì **quy trình đánh giá khác nhau**. Chế độ train dùng thống kê validation hiện tại, cập nhật buffer và có thể bật Dropout; eval dùng running stats và tắt Dropout. Phải đánh giá cả hai ở `eval()`, với cùng tập/split, metric, batch protocol và checkpoint hợp lệ. Nếu muốn nghiên cứu batch-stat inference như một phương pháp riêng thì phải khai báo giao thức và kiểm soát rò rỉ khác biệt.

## 17. Checklist trước khi báo cáo kết quả

- [ ] Xác định rõ loại BN (`BatchNorm1d/2d/3d` hoặc biến thể) và trục dữ liệu dùng để tính thống kê.
- [ ] Kiểm tra `eps`, `momentum`, `affine` và `track_running_stats` đúng cấu hình.
- [ ] Khi train, có dùng `model.train()` và batch đủ phần tử/kênh; theo dõi batch cuối.
- [ ] Khi validation/test/inference, gọi `model.eval()` **và** dùng `no_grad()/inference_mode()` nếu không cần gradient.
- [ ] Không để lượt đánh giá thông thường làm đổi `running_mean/running_var`.
- [ ] Phân biệt freeze affine parameters với freeze running buffers.
- [ ] Sau khi gọi lại `model.train()`, kiểm tra có BN nào cần giữ ở eval khi fine-tune.
- [ ] Khi so sánh microbatch/gradient accumulation, không nhầm batch gradient với batch thống kê BN.
- [ ] Đã ghi số lượng batch và điều kiện lấy mẫu ảnh hưởng đến running stats.
- [ ] Checkpoint lưu đầy đủ tham số, buffer và cấu hình inference; load xong gọi eval.
- [ ] Với batch quá nhỏ, non-IID hoặc lệch phân phối, đã so sánh với GroupNorm/LayerNorm hay chiến lược khác nếu phù hợp.
- [ ] Chạy nhiều seed, theo dõi metric theo lớp/miền, thời gian và tài nguyên để đánh giá tác động BN thực sự.

**Kết luận:** Batch normalization không đơn thuần là “trừ mean, chia std”. Trong huấn luyện, lớp dùng thống kê **của minibatch hiện tại** và có thể cập nhật các running buffers; trong đánh giá thông thường, lớp dùng **running statistics tích lũy**, không cập nhật chúng. Hai cơ chế là khác nhau có chủ đích. Khi xây dựng và so sánh các mạng nơ-ron của **AI_DEEP_LEARNING** cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, cần quản lý rõ mode `train/eval`, khả năng theo dõi buffer, kích thước batch và tính độc lập của phép đánh giá để kết quả mô hình vừa đúng vừa có thể tái lập.
