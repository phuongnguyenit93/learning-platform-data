# Dropout, spatial dropout và ảnh hưởng khi suy luận

Một mạng nơ-ron có thể học rất khớp trên tập huấn luyện nhưng dự đoán kém trên dữ liệu chưa từng thấy. Một kỹ thuật **điều chuẩn** (*regularization*) thường được thử là **dropout**: trong huấn luyện, bỏ ngẫu nhiên một phần tín hiệu trung gian để mạng không quá phụ thuộc vào những đường truyền hoặc đặc trưng riêng lẻ. Với ảnh, phổ âm thanh và những tensor có cấu trúc không gian, **spatial dropout** còn có thể bỏ **toàn bộ kênh đặc trưng** thay vì từng phần tử riêng lẻ.

Điểm dễ nhầm là **dropout hoạt động khác nhau giữa huấn luyện và suy luận**. Nếu quên chuyển mô hình sang chế độ đánh giá, dự đoán có thể ngẫu nhiên mỗi lần gọi. Ngược lại, nếu chỉ dùng chế độ tắt gradient mà không chuyển chế độ mô hình, dropout có thể vẫn hoạt động.

Bài thuộc chương **Chuẩn hóa và điều chuẩn** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc và phương pháp tối ưu bằng thực nghiệm. Nội dung dùng PyTorch làm công cụ minh họa, nhưng các ý tưởng về phân phối tín hiệu và quy trình đánh giá áp dụng rộng hơn.

Sau bài học, bạn có thể:

- Giải thích dropout tiêu chuẩn và công thức **inverted dropout** được dùng khi huấn luyện.
- Phân biệt bỏ phần tử với bỏ kênh qua `nn.Dropout`, `nn.Dropout1d`, `nn.Dropout2d` và `nn.Dropout3d`.
- Dự đoán tác động của `p`, `model.train()`, `model.eval()` và `torch.no_grad()` lên đầu ra.
- Kiểm tra dropout bằng mã, kể cả tính ngẫu nhiên khi train và tính ổn định khi inference.
- Chọn vị trí và cường độ dropout phù hợp cho MLP, CNN, âm thanh, Transformer, chuỗi thời gian hoặc GNN.
- Nhận diện giới hạn của dropout và đánh giá phương án bằng validation thay vì suy luận từ training loss.

## 1. Dropout là gì và giải quyết vấn đề nào?

Cho một tầng mạng tạo vector activation `a\in\mathbb{R}^{d}`. Ở mỗi lần forward trong **chế độ huấn luyện**, dropout tiêu chuẩn lấy một mask ngẫu nhiên, giữ một số phần tử và đặt các phần tử còn lại bằng 0. Nhờ vậy, các tầng tiếp theo không thể mặc định rằng mọi tín hiệu đều luôn xuất hiện.

Ví dụ, một MLP xử lý embedding văn bản có thể dựa quá nhiều vào một vài chiều đặc trưng. Khi những chiều này đôi lúc bị bỏ trong huấn luyện, mô hình có cơ hội học cách sử dụng nhiều nguồn tín hiệu hơn. Đây là **trực giác** về cơ chế điều chuẩn, không phải bảo đảm rằng dropout luôn cải thiện khả năng khái quát hóa.

Dropout có thể giúp hạn chế hiện tượng **quá khớp** (*overfitting*), nhưng không thay thế:

- Chia train/validation/test đúng theo đối tượng hoặc thời gian để tránh rò rỉ.
- Thu thập đủ dữ liệu có nhãn và xử lý lỗi nhãn.
- Chọn kiến trúc có dung lượng phù hợp.
- Weight decay, early stopping, augmentation hoặc các kỹ thuật điều chuẩn khác khi thích hợp.

**Phân biệt thuật ngữ:** dropout là một dạng điều chuẩn bằng nhiễu ngẫu nhiên; nó **không phải phép chuẩn hóa thống kê** như BatchNorm hoặc LayerNorm. Dropout không chủ động đưa mean activation về 0 và variance về 1.

## 2. Công thức inverted dropout và kỳ vọng của activation

Gọi `p\in[0,1)` là xác suất **bỏ** một phần tử, còn `q=1-p` là xác suất **giữ**. Lấy:

$$
m_i\sim\operatorname{Bernoulli}(q).
$$

Với **inverted dropout**, đầu ra trong huấn luyện là:

$$
\widetilde a_i=\frac{m_i}{q}a_i
=
\begin{cases}
0,&\text{xác suất }p,\\
\dfrac{a_i}{1-p},&\text{xác suất }1-p.
\end{cases}
$$

Nếu xem `a_i` là một giá trị cố định tại lần forward đang xét, kỳ vọng theo mask bằng:

$$
\mathbb E_m[\widetilde a_i\mid a_i]
=p\cdot0+(1-p)\frac{a_i}{1-p}=a_i.
$$

Phương sai do riêng mask dropout gây ra là:

$$
\operatorname{Var}_m(\widetilde a_i\mid a_i)
=\frac{p}{1-p}a_i^2.
$$

**Ý nghĩa:** dropout giữ nguyên kỳ vọng của **đầu ra tại vị trí áp mask**, nhưng làm tăng phương sai của tín hiệu ở chế độ train. Do các tầng sau có phép phi tuyến, việc kỳ vọng của từng activation được giữ nguyên **không** có nghĩa:

$$
\mathbb E_m[f(\widetilde a)]=f(a)
$$

cho một mạng bất kỳ. Vì thế, đầu ra trung bình qua nhiều mask khi train không nhất thiết trùng với đầu ra của toàn mạng khi chạy eval.

### 2.1. Ví dụ tính tay

Cho `a=10`, `p=0{,}2` nên `q=0{,}8`:

- Với xác suất 20%, phần tử bị bỏ: `\widetilde a=0`.
- Với xác suất 80%, phần tử được giữ và nhân hệ số `1/0{,}8=1{,}25`: `\widetilde a=12{,}5`.
- Kỳ vọng: `0{,}2\cdot0+0{,}8\cdot12{,}5=10`.
- Phương sai theo mask: `(0{,}2/0{,}8)\cdot10^2=25`.

Trong PyTorch, `nn.Dropout(p=0.2)` sử dụng cơ chế **inverted dropout**. Ở chế độ đánh giá, lớp này trả về đầu vào không thay đổi (hàm đồng nhất), **không cần người dùng nhân thêm `1-p` khi inference**.

Ở trường hợp biên `p=0`, dropout không bỏ phần tử nào. Ở `p=1` trong các triển khai PyTorch hỗ trợ, đầu ra khi train bị đặt về 0; công thức chia `1/(1-p)` phía trên không áp dụng trực tiếp tại `p=1` và trạng thái cực đoan đó hiếm khi hữu ích cho học biểu diễn.

## 3. Dropout từng phần tử và spatial/channel dropout

Điểm khác nhau quan trọng nhất là **đơn vị được lấy mẫu mask**.

### 3.1. Standard dropout: từng phần tử

Với tensor `X\in\mathbb R^{B\times C\times H\times W}`, dropout tiêu chuẩn lấy mask cho từng vị trí `(b,c,h,w)`:

$$
\widetilde X_{bchw}
=\frac{m_{bchw}}{1-p}X_{bchw},
\quad m_{bchw}\sim\operatorname{Bernoulli}(1-p).
$$

Các phần tử khác nhau có mask ngẫu nhiên riêng trong cách sử dụng tiêu chuẩn. Ví dụ một feature map `4\times4` có thể còn/ mất những pixel nằm rải rác:

```text
Đầu vào của một kênh (giá trị đều = 1):
1 1 1 1
1 1 1 1
1 1 1 1
1 1 1 1

Một mask standard dropout khả dĩ:
1 0 1 1
0 1 0 1
1 1 0 1
1 0 1 0
```

Trong CNN, các vị trí lân cận trên cùng kênh thường có tương quan mạnh. Bỏ một vài pixel có thể ít tác động vì các pixel kế bên còn chứa thông tin gần giống. Đây là một lý do để cân nhắc dropout theo kênh.

### 3.2. Spatial dropout: bỏ nguyên kênh

Với tensor feature map `X\in\mathbb R^{B\times C\times H\times W}`, spatial/channel dropout điển hình lấy một mask `m_{bc}` cho từng **mẫu** và từng **kênh**, rồi sử dụng cùng mask đó cho mọi vị trí không gian của kênh:

$$
\widetilde X_{bchw}
=\frac{m_{bc}}{1-p}X_{bchw},
\quad m_{bc}\sim\operatorname{Bernoulli}(1-p).
$$

Nếu `m_{bc}=0`, **toàn bộ kênh `c` của mẫu `b`** bị bỏ. Nếu `m_{bc}=1`, tất cả phần tử trên kênh đó được giữ và cùng nhân `1/(1-p)`:

```text
Mẫu ảnh b=0, feature maps C=3:

Kênh 0       Kênh 1       Kênh 2
[1 1 1]     [1 1 1]     [1 1 1]
[1 1 1]     [1 1 1]     [1 1 1]
[1 1 1]     [1 1 1]     [1 1 1]

Mask theo kênh:  [giữ, bỏ, giữ]

Kênh 0       Kênh 1       Kênh 2
[s s s]     [0 0 0]     [s s s]
[s s s]     [0 0 0]     [s s s]
[s s s]     [0 0 0]     [s s s]

s = 1/(1-p)
```

Đây là **một kết quả mask có thể xảy ra**, không phải mẫu cố định. Sang lần forward sau, các kênh bị bỏ có thể khác. Mask còn có thể khác nhau giữa các ảnh trong cùng minibatch; spatial dropout chuẩn không bắt buộc bỏ cùng một kênh trên toàn bộ batch.

### 3.3. Các module trong PyTorch

| Module | Dữ liệu thường dùng | Đơn vị bị bỏ khi `training=True` |
|---|---|---|
| `nn.Dropout(p)` | Tensor shape bất kỳ, MLP/embedding/token | Phần tử riêng lẻ |
| `nn.Dropout1d(p)` | `[N,C,L]` hoặc `[C,L]` | Cả kênh `C` dọc chiều dài `L` |
| `nn.Dropout2d(p)` | `[N,C,H,W]` | Cả feature map `H\times W` của một kênh |
| `nn.Dropout3d(p)` | `[N,C,D,H,W]` | Cả volume `D\times H\times W` của một kênh |

Ở đây ký hiệu `N` là batch size, `C` là số kênh. Chữ “1d/2d/3d” trong tên module chủ yếu chỉ **số chiều không gian** sau chiều kênh, không phải số chiều tensor tổng cộng.

**Chú ý phiên bản:** `Dropout2d` trong một số phiên bản PyTorch còn có hành vi kế thừa đặc biệt với input 3 chiều; để tránh nhập nhằng, dùng đầu vào 4 chiều `[N,C,H,W]` cho `Dropout2d`. Với tín hiệu chuỗi `[N,C,L]`, chọn `Dropout1d`.

Spatial dropout theo kênh **khác** với:

- **DropBlock:** bỏ một vùng không gian liên tiếp trong feature map, không nhất thiết bỏ cả kênh.
- **Stochastic depth/DropPath:** bỏ cả nhánh hoặc block residual theo một xác suất; đơn vị mask khác dropout theo kênh.
- **Attention dropout:** bỏ ngẫu nhiên một số trọng số attention theo thiết kế mô hình.

Tất cả có thể là kỹ thuật điều chuẩn bằng ngẫu nhiên, nhưng không nên gộp chúng thành cùng một phép toán.

## 4. Kiểm chứng bằng PyTorch: phần tử hay cả kênh?

Ví dụ sau dùng tensor toàn số 1 để dễ nhìn pattern. Trong chế độ huấn luyện, phần tử được giữ có giá trị `1/(1-p)`; phần tử bị bỏ có giá trị 0.

```python
import torch
from torch import nn

torch.manual_seed(2026)

x = torch.ones(2, 4, 3, 3)    # [N=2, C=4, H=3, W=3]
p = 0.25

standard = nn.Dropout(p=p)
spatial = nn.Dropout2d(p=p)
standard.train()
spatial.train()

y_standard = standard(x)
y_spatial = spatial(x)

print("Input shape:", tuple(x.shape))
print("Standard output:", tuple(y_standard.shape))
print("Spatial output:", tuple(y_spatial.shape))
print("One standard feature map:\n", y_standard[0, 0])
print("One spatial feature map:\n", y_spatial[0, 0])

# Với input toàn 1, mọi vị trí trong một kênh của Dropout2d
# đều nhận cùng hệ số: 0 hoặc 1/(1-p).
for n in range(x.shape[0]):
    for c in range(x.shape[1]):
        channel_values = torch.unique(y_spatial[n, c])
        assert channel_values.numel() == 1
        value = channel_values.item()
        assert value == 0.0 or abs(value - 1 / (1 - p)) < 1e-6

print("PASS: spatial dropout dùng cùng mask trên toàn feature map")
```

Đoạn mã **không bắt buộc** mỗi lần phải có ít nhất một kênh bị bỏ: số kênh chỉ có 4 nên hoàn toàn có thể tình cờ giữ tất cả. Phép kiểm tra đúng là **mỗi kênh có mask nhất quán theo không gian**, không phải khẳng định một mẫu mask cụ thể chắc chắn sẽ xuất hiện.

### 4.1. Kiểm tra bảo toàn kỳ vọng trên nhiều phần tử

```python
import torch
from torch import nn

torch.manual_seed(7)
x = torch.ones(100_000)
drop = nn.Dropout(p=0.2)
drop.train()

y = drop(x)
print("Mean output (gần 1):", y.mean().item())
print("Fraction of exact zero (gần 0.2):", (y == 0).float().mean().item())
print("Variance (gần 0.25):", y.var(unbiased=False).item())

drop.eval()
z = drop(x)
assert torch.equal(z, x)
print("Eval is identity:", torch.equal(z, x))
```

Với input bằng 1, `p=0{,}2`, phương sai có điều kiện bằng `p/(1-p)=0{,}25`. Số đo thực tế chỉ **xấp xỉ** kỳ vọng vì mask được lấy mẫu hữu hạn. Trong eval, đầu ra `z=x` chính xác ở phép toán dropout; không có nhiễu mask hay phép nhân bù thêm.

## 5. Train, eval, no_grad và inference_mode khác nhau ra sao?

Đây là phần quan trọng nhất khi đưa mô hình vào sử dụng.

| Lệnh/cơ chế | Thay đổi hành vi Dropout? | Thay đổi hành vi BatchNorm? | Tự tắt theo dõi gradient? |
|---|---|---|---|
| `model.train()` | **Bật** dropout ngẫu nhiên | Dùng hành vi train, cập nhật running statistics theo cấu hình | Không |
| `model.eval()` | **Tắt** dropout, thường trở thành phép đồng nhất | Dùng hành vi eval, thường là running statistics | Không |
| `torch.no_grad()` | **Không** | **Không** | Có, đối với các phép toán thông thường |
| `torch.inference_mode()` | **Không** | **Không** | Có, với tối ưu và hạn chế bổ sung dành cho suy luận |

`model.train()` và `model.eval()` thay đổi thuộc tính `training` của module và các module con. Chúng **không tự bật hoặc tắt gradient**. Ngược lại, `torch.no_grad()` và `torch.inference_mode()` ảnh hưởng đến autograd, nhưng **không tự gọi `model.eval()`**.

Quy trình suy luận thông thường:

```python
model.eval()
with torch.inference_mode():
    predictions = model(inputs)
```

Ở đây `model` và `inputs` là các đối tượng do chương trình đã tạo. Chế độ eval đảm bảo dropout và các tầng phụ thuộc chế độ train/eval hoạt động đúng khi đánh giá; `inference_mode()` giúp tránh chi phí ghi đồ thị autograd. Nếu chưa chắc đầu ra cần được dùng lại trong phép toán có gradient, `torch.no_grad()` có thể là lựa chọn dễ tích hợp hơn.

### 5.1. Ví dụ: no_grad không tự tắt dropout

```python
import torch
from torch import nn

torch.manual_seed(99)
layer = nn.Dropout(p=0.5)
x = torch.ones(1000)

layer.train()
with torch.no_grad():
    a = layer(x)
    b = layer(x)

print("Train + no_grad: two draws equal?",
      torch.equal(a, b))  # Gần như chắc chắn False

layer.eval()
with torch.no_grad():
    c = layer(x)
    d = layer(x)

assert torch.equal(c, d)
assert torch.equal(c, x)
print("Eval + no_grad: stable and equal input.")
```

Lưu ý “gần như chắc chắn” vì hai mask độc lập **vẫn có xác suất cực nhỏ trùng nhau**; không nên xây bài kiểm tra tính đúng dựa vào một khẳng định xác suất phải luôn sai.

### 5.2. Bẫy thường gặp: functional dropout luôn ở chế độ train

`nn.Dropout` tự xét thuộc tính `training` của module. Nhưng gọi trực tiếp `torch.nn.functional.dropout` thường có tham số `training=True` theo mặc định; nếu không truyền cờ, phép dropout có thể vẫn bật ngay cả khi module đã được đặt `eval()`.

```python
import torch.nn as nn
import torch.nn.functional as F

class WrongHead(nn.Module):
    def forward(self, x):
        # SAI cho inference: mặc định training=True.
        return F.dropout(x, p=0.3)

class CorrectHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.dropout = nn.Dropout(p=0.3)

    def forward(self, x):
        return self.dropout(x)

class AlsoCorrectHead(nn.Module):
    def forward(self, x):
        return F.dropout(x, p=0.3, training=self.training)
```

Khi đánh giá mô hình có functional dropout tự viết, cần kiểm toán `training=self.training` hoặc chuyển sang module `nn.Dropout`. Tương tự, `F.dropout2d` và các hàm dropout dạng functional có cờ `training`; phải truyền đúng nếu logic phụ thuộc chế độ mô hình.

## 6. Dropout nên đặt ở đâu trong kiến trúc?

Không có vị trí hay giá trị `p` tốt nhất cho mọi nhiệm vụ. Một số điểm khởi đầu có thể thử:

| Kiến trúc / dữ liệu | Vị trí thường cân nhắc | Lưu ý |
|---|---|---|
| MLP trên đặc trưng bảng hoặc embedding | Giữa các tầng ẩn, thường sau activation | Quá nhiều dropout dễ gây underfitting trên dữ liệu nhỏ |
| CNN cho ảnh | Sau block conv/activation, đôi khi gần classifier head | Thử `Dropout2d` khi các vị trí trong feature map có tương quan mạnh |
| Phổ âm thanh với CNN | Các feature map kênh–tần số–thời gian | Chú ý shape và ý nghĩa kênh; chọn 2D hay 1D theo representation |
| Mô hình văn bản/Transformer | Embedding, attention probabilities, đầu ra nhánh feed-forward hoặc head | Mỗi vị trí dùng mask/định nghĩa khác nhau; theo kiến trúc gốc và ablation |
| Chuỗi thời gian | Đầu ra các tầng, feature channels hoặc trong head dự báo | Không làm rò rỉ tương lai; với recurrent network cần xem cách mask theo thời gian |
| GNN | Node features, embedding trung gian, MLP head hoặc edge/attention dropout theo thiết kế | Phân biệt bỏ feature với thay đổi cạnh/thông điệp; xem tác động theo degree |

Ví dụ một block MLP:

```python
import torch.nn as nn

block = nn.Sequential(
    nn.Linear(128, 128),
    nn.ReLU(),
    nn.Dropout(p=0.2),
)
```

Ví dụ một block ảnh dùng spatial dropout:

```python
import torch.nn as nn

conv_block = nn.Sequential(
    nn.Conv2d(32, 64, kernel_size=3, padding=1),
    nn.BatchNorm2d(64),
    nn.ReLU(inplace=False),
    nn.Dropout2d(p=0.15),
)
# Input [N, 32, H, W] -> output [N, 64, H, W]
```

Đây là **cấu hình minh họa để thử**, không phải quy tắc bắt buộc. Đặt dropout trước BatchNorm có thể làm thống kê BatchNorm trong train chịu nhiễu mạnh, trong khi eval lại không có dropout; sự không khớp này có thể làm suy luận kém. Ngay cả khi đặt dropout sau BatchNorm, các block kế tiếp vẫn có thể chịu tác động phân phối. Cần so sánh validation và kiểm tra running statistics, không chỉ tin vào trực giác.

### 6.1. Dropout trong CNN sâu có luôn cần thiết?

Không. Nhiều CNN có augmentation mạnh, weight decay, BatchNorm và lượng dữ liệu lớn có thể không hưởng lợi từ dropout nặng. Spatial dropout đôi khi làm mất hẳn kênh đặc trưng quan trọng trong các tầng sớm, gây khó học. Thử tăng độ điều chuẩn **từng bước**, đặc biệt ở phần head hoặc tầng sâu, rồi đánh giá.

### 6.2. Khi đầu vào là chuỗi, hãy chú ý chiều kênh

Với tín hiệu `[N,C,L]`, `nn.Dropout1d` bỏ nguyên kênh trên chiều `L`, thích hợp khi `C` là feature channels. Với hidden state Transformer `[N,T,D]`, áp `Dropout1d` trực tiếp sẽ khiến `T` bị hiểu thành **kênh** trong nhiều trường hợp, không đúng mục tiêu “bỏ nguyên chiều embedding”. Cần đổi trục có chủ đích, ví dụ `x.transpose(1,2)` thành `[N,D,T]`, áp `Dropout1d` rồi đổi lại, **nếu** thực sự muốn cùng một mask theo chiều embedding trên toàn bộ thời gian.

Một số biến thể *locked dropout/variational dropout* trong mạng tuần tự giữ mask nhất quán theo thời gian, nhưng quy tắc mask cụ thể phải được xác định rõ theo thuật toán; nó không đồng nghĩa mọi module dropout của PyTorch đều tự giữ cùng mask qua mọi timestep.

## 7. Dropout tương tác với BatchNorm, LayerNorm và residual như thế nào?

Các phép chuẩn hóa và điều chuẩn tác động khác nhau:

**BatchNorm** chuẩn hóa bằng thống kê theo batch và có trạng thái running statistics trong nhiều cấu hình. **LayerNorm** tính thống kê theo chiều đặc trưng của từng mẫu và thường có hành vi cùng phép tính giữa train/eval. **Dropout** thay đổi ngẫu nhiên các phần tử hoặc kênh khi train và bỏ nhiễu khi eval.

Khi phối hợp:

- Nếu dropout nằm **trước BatchNorm**, phân phối activation mà BatchNorm thấy trong train chịu mask/scaling, khác phân phối không dropout ở eval. Tác động phải được đánh giá, không mặc nhiên kết luận luôn thất bại.
- Với **LayerNorm**, không có running mean/variance như BatchNorm chuẩn, nhưng các tương tác qua thứ tự dropout–normalization–residual vẫn ảnh hưởng phân phối và gradient.
- Với **residual blocks**, nếu dropout được áp chỉ lên **nhánh residual**, kết nối tắt vẫn truyền tín hiệu trực tiếp. Đây là cơ chế khác với dropout sau phép cộng của cả block.
- Trong một số mô hình có dropout vừa ở attention vừa ở feed-forward, tổng mức nhiễu có thể lớn; tăng đồng thời tất cả `p` khó xác định thành phần nào hữu ích.

**Gợi ý kiểm tra:** đo loss train/eval, validation metric, distribution activation và gradient ở từng vị trí; thay đổi một yếu tố mỗi lần. Các dấu hiệu có thể bao gồm train loss tăng vì nhiễu, validation tốt hơn nhờ giảm overfit hoặc validation xấu đi nếu điều chuẩn quá mạnh.

## 8. Chọn xác suất dropout p và nhận biết underfitting/overfitting

`p` là **xác suất bỏ**, không phải xác suất giữ. Khi `p` tăng, tín hiệu giữ lại được nhân hệ số `1/(1-p)` lớn hơn, đồng thời nhiều phần tử/kênh hơn bị xóa:

| `p` | Xác suất giữ `1-p` | Hệ số cho phần tử được giữ | Diễn giải |
|---:|---:|---:|---|
| 0,0 | 1,0 | 1,00 | Không có dropout |
| 0,1 | 0,9 | ≈1,11 | Nhiễu nhẹ |
| 0,2 | 0,8 | 1,25 | Nhiễu vừa |
| 0,5 | 0,5 | 2,00 | Bỏ một nửa phần tử/kênh theo kỳ vọng |
| 0,8 | 0,2 | 5,00 | Nhiễu rất mạnh, có thể làm khó tối ưu |

Các mức trên chỉ mô tả **cường độ mask**, không phải phân loại tốt/xấu cho mọi mạng. Với `p=0{,}5`, số phần tử bị bỏ trong một lượt forward là ngẫu nhiên; nó **không bắt buộc chính xác bằng 50%**.

### 8.1. Quan sát đường train và validation

| Dấu hiệu | Giả thuyết có thể | Hướng thử |
|---|---|---|
| Train loss rất thấp, validation loss cao | Quá khớp | Thử dropout/weight decay/augmentation, giảm dung lượng, tăng dữ liệu |
| Train loss cao và validation loss cũng cao | Thiếu khớp hoặc tối ưu chưa tốt | Giảm `p`, xem learning rate, kiến trúc, dữ liệu và số epoch |
| Train loss cao hơn validation loss trong một số giai đoạn | Có thể do dropout/augmentation chỉ bật khi train | So loss trên **cùng batch**, cùng mode và cùng công thức loss trước khi kết luận |
| Thêm dropout làm train chậm nhưng validation cải thiện | Điều chuẩn có thể hữu ích | Kiểm tra nhiều seed và chi phí để xác nhận |
| Validation giảm khi tăng `p` quá cao | Mất quá nhiều đặc trưng hoặc nhiễu mạnh | Giảm `p`, thử spatial vs standard hoặc đổi vị trí |
| Các dự đoán test khác nhau giữa hai lần chạy cùng mô hình | Có thể quên `eval()` hoặc dùng dropout functional sai | Kiểm toán train/eval, preprocessing và nguồn ngẫu nhiên khác |

**Chú ý về so sánh train loss và validation loss:** train loss thường được ghi trên minibatch trong khi `model.train()` và augmentation đang bật. Validation loss được tính trong `model.eval()` và dữ liệu không augmentation. Hai giá trị không nhất thiết đo cùng một phân phối/điều kiện; sự đảo thứ tự tự nó không chứng minh có lỗi.

### 8.2. Thiết kế ablation có kiểm soát

Để kiểm chứng ảnh hưởng dropout, giữ nguyên cấu trúc mô hình, dữ liệu đã chia và phương pháp đánh giá. Có thể thử:

| Mã | Điều chuẩn | `p` | Câu hỏi |
|---|---|---:|---|
| A0 | Không dropout | 0,0 | Baseline |
| A1 | Standard dropout ở head | 0,1 | Nhiễu nhẹ có cải thiện không? |
| A2 | Standard dropout ở head | 0,3 | Tăng cường độ có giúp nữa không? |
| A3 | Spatial dropout sau conv block | 0,1 | Bỏ nguyên kênh có khác bỏ từng phần tử không? |
| A4 | Spatial dropout sau conv block | 0,3 | Nhiễu theo kênh mạnh hơn có phù hợp không? |

Các giá trị `p` là **lựa chọn để thí nghiệm**, không phải tham số tối ưu đã được xác nhận. Nếu A1 và A3 đặt dropout ở **vị trí khác nhau**, chênh lệch là tổng hợp **kiểu dropout lẫn vị trí**. Muốn cô lập tác động của loại mask, so standard và spatial tại **cùng vị trí, cùng `p` và cùng điều kiện tối ưu**.

Nên dùng cùng split và các seed huấn luyện được định trước, ghi mean/SD metric validation qua seed, số bước huấn luyện, thời gian suy luận và kích thước mô hình. Chỉ chọn cấu hình bằng validation, rồi đánh giá test cuối khi đã chốt mô hình.

## 9. Ví dụ PyTorch: MLP và CNN có quy trình train/eval đúng

Đoạn mã dưới đây minh họa hai mô hình nhỏ:

```python
import torch
from torch import nn

class MLPClassifier(nn.Module):
    def __init__(self, input_dim=20, classes=3, p=0.2):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Dropout(p=p),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(p=p),
            nn.Linear(32, classes),
        )

    def forward(self, x):
        return self.network(x)  # logits

class TinyCNN(nn.Module):
    def __init__(self, classes=3, p=0.15):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv2d(3, 16, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.Dropout2d(p=p),
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.head = nn.Linear(32, classes)

    def forward(self, x):
        x = self.encoder(x)
        return self.head(x.flatten(start_dim=1))  # logits

torch.manual_seed(2026)
mlp = MLPClassifier()
cnn = TinyCNN()

print("MLP shape:", tuple(mlp(torch.randn(4, 20)).shape))
print("CNN shape:", tuple(cnn(torch.randn(4, 3, 16, 16)).shape))
```

Hai mô hình trả **logits**, không tự áp softmax. Nếu huấn luyện phân loại đa lớp với nhãn integer, có thể dùng `nn.CrossEntropyLoss`. Với class imbalance hoặc bài toán đa nhãn, cần định nghĩa loss và metric riêng theo mục tiêu.

Một vòng huấn luyện/đánh giá rút gọn:

```python
import torch
from torch import nn

# Model, train_loader, val_loader và optimizer phải được tạo trước.
criterion = nn.CrossEntropyLoss()

def train_one_epoch(model, train_loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_count = 0
    for inputs, labels in train_loader:
        inputs = inputs.to(device)
        labels = labels.to(device)
        optimizer.zero_grad(set_to_none=True)
        logits = model(inputs)
        loss = criterion(logits, labels)
        loss.backward()
        optimizer.step()

        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size
        total_count += batch_size
    return total_loss / max(total_count, 1)

@torch.no_grad()
def evaluate(model, val_loader, device):
    model.eval()
    total_loss = 0.0
    correct = 0
    total_count = 0
    for inputs, labels in val_loader:
        inputs = inputs.to(device)
        labels = labels.to(device)
        logits = model(inputs)
        batch_size = labels.size(0)
        total_loss += criterion(logits, labels).item() * batch_size
        correct += (logits.argmax(dim=1) == labels).sum().item()
        total_count += batch_size
    return {
        "loss": total_loss / max(total_count, 1),
        "accuracy": correct / max(total_count, 1),
    }
```

Hai hàm giả định dữ liệu là phân loại **mỗi mẫu một nhãn**, `CrossEntropyLoss` dùng mean theo mẫu, không có ignored labels. Với phân đoạn ảnh, token loss hay masked regression, cần chọn mẫu số phù hợp; không được sao chép công thức nhân batch size khi `reduction="mean"` mang nghĩa khác.

## 10. Kiểm thử hành vi train/eval và xác suất

Khi tạo một mô hình dùng dropout, nên có phép thử tự động để tránh lỗi suy luận ngẫu nhiên ngoài ý muốn.

### 10.1. Phép thử trên module Dropout

```python
import torch
from torch import nn

torch.manual_seed(5)
layer = nn.Dropout(p=0.4)
x = torch.ones(20_000)

layer.train()
train_output = layer(x)
zero_fraction = (train_output == 0).float().mean().item()
print("Observed zero fraction:", zero_fraction)  # gần 0.4
assert abs(zero_fraction - 0.4) < 0.03

layer.eval()
assert torch.equal(layer(x), x)
assert torch.equal(layer(x), layer(x))

# Kiểm tra rằng no_grad() KHÔNG tự thay đổi chế độ module.
layer.train()
with torch.no_grad():
    no_grad_output = layer(x)
assert (no_grad_output == 0).any().item()
```

Ngưỡng `0{,}03` là **dung sai của phép thử lấy mẫu hữu hạn**, không phải định luật về tỷ lệ mask. Khi `p` gần 0 hoặc 1, số phần tử ít hoặc thiết kế mask theo kênh, cần chọn thống kê và ngưỡng thích hợp hơn.

### 10.2. Kiểm tra đầu ra của toàn bộ mạng

```python
import torch

# Sử dụng MLPClassifier ở mục 9.
torch.manual_seed(2026)
model = MLPClassifier(input_dim=20, classes=3, p=0.5)
inputs = torch.randn(8, 20)

model.eval()
with torch.no_grad():
    y1 = model(inputs)
    y2 = model(inputs)
assert torch.equal(y1, y2)

model.train()
with torch.no_grad():
    train_predictions = [model(inputs) for _ in range(5)]
print("Train-mode outputs may vary:",
      not torch.equal(train_predictions[0], train_predictions[1]))
```

Kiểm tra eval bằng `torch.equal` phù hợp cho ví dụ này với cùng mô hình, cùng input, cùng thiết bị và các phép toán thường có hành vi xác định trong bối cảnh đang dùng. Một số hệ thống lớn có các phép toán không tất định trên phần cứng hoặc xử lý ngẫu nhiên ở nơi khác; khi đó cần đặt chính sách reproducibility và có thể so sánh trong dung sai.

**Không dùng “train outputs phải khác nhau” làm unit test tuyệt đối:** trùng mask vẫn là một biến cố có xác suất khác 0, và mô hình có thể có nhánh khiến dropout không ảnh hưởng đầu ra. Kiểm tra chính nên là chế độ eval đúng, vị trí mask đúng và thống kê được đo trên đủ mẫu.

## 11. Monte Carlo dropout: ngoại lệ có chủ đích khi suy luận

Trong suy luận thông thường, dropout **phải tắt**. Tuy nhiên, có một phương pháp nghiên cứu gọi là **Monte Carlo (MC) dropout**, cố ý để dropout hoạt động qua nhiều lần forward trên cùng đầu vào để ước lượng mức biến động dự đoán theo các mask khác nhau.

Với `T` lần lấy mẫu mask và xác suất dự đoán lớp `c` tại lần `t` là `p_t(c\mid x)`:

$$
\widehat p(c\mid x)
=\frac1T\sum_{t=1}^T p_t(c\mid x).
$$

Có thể mô tả độ phân tán giữa các lần dự đoán hoặc entropy của xác suất trung bình. Đây là **ước lượng độ bất định phụ thuộc thiết kế dropout và quá trình huấn luyện**, không phải xác suất tin cậy đã được hiệu chuẩn theo mặc định.

**Không bật toàn bộ `model.train()` chỉ để kích hoạt dropout khi dùng MC dropout**, vì BatchNorm và các tầng phụ thuộc mode khác có thể đổi hành vi hoặc cập nhật running statistics. Thay vào đó:

1. Đặt toàn bộ mô hình ở `eval()` để giữ hành vi suy luận của phần lớn tầng.
2. Chỉ bật `train()` cho **các module dropout được chọn**.
3. Tắt autograd bằng `torch.no_grad()`/`torch.inference_mode()` khi không cần gradient.
4. Lặp nhiều forward, tổng hợp **xác suất**, rồi đánh giá hiệu chuẩn và chất lượng trên validation/test riêng.

Ví dụ độc lập:

```python
import torch
from torch import nn

torch.manual_seed(2026)
model = nn.Sequential(
    nn.Linear(10, 32),
    nn.BatchNorm1d(32),
    nn.ReLU(),
    nn.Dropout(p=0.3),
    nn.Linear(32, 3),
)
inputs = torch.randn(5, 10)

model.eval()  # Giữ BatchNorm ở eval.
for module in model.modules():
    if isinstance(module, (nn.Dropout, nn.Dropout1d,
                           nn.Dropout2d, nn.Dropout3d)):
        module.train()

assert not model[1].training          # BatchNorm ở eval.
assert model[3].training              # Chỉ Dropout ở train.

with torch.no_grad():
    probabilities = torch.stack([
        model(inputs).softmax(dim=-1)
        for _ in range(40)
    ], dim=0)                         # [T, B, C]

mean_prob = probabilities.mean(dim=0) # [B, C]
std_prob = probabilities.std(dim=0, unbiased=False)
print("Mean probs:", mean_prob.shape)
print("Std probs:", std_prob.shape)
print("Predicted classes:", mean_prob.argmax(dim=-1))

# Trở về chế độ eval bình thường sau khi thu mẫu.
model.eval()
```

Trong ví dụ này, mô hình chưa được huấn luyện nên **các xác suất không có giá trị dự đoán thực tế**; mục đích chỉ để minh họa kỹ thuật lấy mẫu. Với mô hình đã huấn luyện, cần đánh giá predictive accuracy, NLL, calibration, hành vi trên dữ liệu dịch chuyển phân phối và chi phí suy luận trước khi sử dụng độ bất định để ra quyết định.

**Phân biệt thêm:**

- Trung bình **probability sau softmax** qua các lượt MC thường khác softmax của **logit trung bình**.
- Entropy của `\widehat p` mô tả mức không chắc chắn tổng hợp; không thể tự động coi đó là riêng *epistemic uncertainty*. Một số phân tích so entropy dự đoán trung bình với mean entropy từng lượt để ước lượng sự khác biệt, nhưng còn phụ thuộc giả định và chất lượng mô hình.
- `T` lượt forward có thể làm chi phí suy luận tăng gần `T` lần; thực tế còn tùy khả năng batching/song song hóa.
- Không nên mô tả MC dropout là tính năng mặc định của `model.eval()`; đó là **chế độ thí nghiệm có chủ đích**.

## 12. Những sai lầm thường gặp và hướng khắc phục

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng `p=0.2` và tưởng giữ 20% | Mức điều chuẩn không như dự tính | Nhớ `p` là **xác suất bỏ** |
| Dùng standard dropout khi muốn xóa cả feature map | Pixel lân cận vẫn có thể giữ tín hiệu gần giống | Dùng `Dropout2d` với shape `[N,C,H,W]` nếu muốn bỏ kênh |
| Dùng `Dropout2d` trên tensor `[N,T,D]` | Mask theo trục ngoài ý muốn hoặc hành vi API không phù hợp | Xác định trục kênh trước, cân nhắc `Dropout1d` hay mask tùy biến |
| Quên `model.eval()` trước dự đoán | Dropout vẫn ngẫu nhiên; BatchNorm vẫn có hành vi train | Gọi `eval()` trước inference/validation |
| Chỉ bọc `torch.no_grad()` và tưởng tắt dropout | Gradient tắt nhưng dropout vẫn có thể bật | Dùng cả `model.eval()` và `no_grad()`/`inference_mode()` |
| Dùng `F.dropout(x,p=...)` không truyền `training=self.training` | Dropout tiếp tục bật khi eval | Dùng `nn.Dropout` hoặc truyền cờ training đúng |
| Tự nhân `1-p` khi suy luận với `nn.Dropout` | Đầu ra bị giảm thang sai | Inverted dropout đã scale ở chế độ train; eval là đồng nhất |
| Đặt dropout quá cao vào mọi tầng | Tín hiệu học bị xóa quá mạnh, dễ underfitting | Tìm kiếm `p` theo vị trí, dùng validation và ablation |
| Giải thích fraction zero cao là “nơ-ron chết” | Dropout cố ý tạo số 0, không chứng minh dead ReLU | Đo riêng activation trước/sau dropout và qua nhiều batch |
| Quên BatchNorm khi triển khai MC dropout | Running stats có thể bị cập nhật, kết quả bị nhiễu không đúng ý | Giữ mô hình eval, chỉ bật module dropout cần thiết |
| Chỉ so training loss khi thêm dropout | Training loss ở train mode bị nhiễu và không cùng điều kiện | So validation metric/loss tại eval và nhiều seed |
| Test lại nhiều lần để chọn `p` tốt nhất | Vô tình dùng test để tuning | Chỉ chọn bằng validation, khóa cấu hình trước test |
| Gọi dropout là phép chuẩn hóa | Lẫn mục tiêu và cách tính với BatchNorm/LayerNorm | Phân biệt nhiễu điều chuẩn với chuẩn hóa thống kê |

## 13. Quy trình thực nghiệm để lựa chọn dropout

Một quy trình gọn, có thể tái lập:

1. **Xác định mục tiêu:** hệ thống sẽ dự đoán trên ảnh, phổ âm thanh, câu văn, dãy thời gian hay nút/đồ thị? Tín hiệu nào có tương quan theo không gian/thời gian?
2. **Giữ baseline không dropout** với cùng cấu trúc và pipeline dữ liệu.
3. **Chọn đơn vị mask**: từng phần tử, kênh 1D, feature map 2D, volume 3D hoặc biến thể khác có lý do cụ thể.
4. **Xác định vị trí áp dropout** và một tập nhỏ các giá trị `p` để thử; ưu tiên thí nghiệm cô lập một yếu tố.
5. **Huấn luyện cùng điều kiện:** cùng dữ liệu train/validation/test, loss, optimizer, ngân sách bước, checkpointing và các seed định trước.
6. **Đánh giá trong `model.eval()`**; ghi metric (accuracy, macro-F1, MAE, WER, NDCG...) tùy bài toán, cùng train loss và validation loss để nhận biết underfit/overfit.
7. **Kiểm tra suy luận:** output lặp trên cùng input phải ổn định trong điều kiện deterministic mong muốn; đo latency, VRAM, số lần forward và chất lượng trên dữ liệu mới.
8. **Chốt mô hình rồi đánh giá test**. Nếu dùng MC dropout, xem đó là một giao thức suy luận khác và báo riêng kết quả/chi phí.

Thí nghiệm công bằng cần tránh nhầm **standard dropout vs spatial dropout** với thay đổi **kiến trúc**, **vị trí**, **tập dữ liệu** hoặc **điều kiện train/eval**. Nếu mọi thứ thay cùng lúc, không thể biết vì sao metric tăng hay giảm.

## 14. Bài luyện tập tự kiểm tra

Hãy trả lời trước khi xem gợi ý; với câu có số, nên viết rõ công thức:

1. Dropout tiêu chuẩn có `p=0{,}2`, một activation cố định bằng 5. Đầu ra train có thể nhận những giá trị nào và với xác suất bao nhiêu? Kỳ vọng, phương sai theo mask là bao nhiêu?
2. Với `p=0{,}5`, một phần tử được giữ thì nhân hệ số nào trong inverted dropout? Khi `model.eval()`, có cần nhân đầu ra thêm `0{,}5` không?
3. Tensor CNN có shape `[8,64,16,16]`. Dùng `nn.Dropout2d(p=0.3)` thì trong một mẫu, mỗi kênh bị bỏ theo cách nào? Trung bình theo xác suất có bao nhiêu kênh trong 64 kênh bị bỏ?
4. Tại sao `nn.Dropout` thường không tương đương `nn.Dropout2d` trên feature map CNN dù `p` giống nhau?
5. Chương trình gọi `model.train()`, sau đó `with torch.no_grad(): model(x)` để chạy inference. Dropout có chắc bị tắt không? Vì sao?
6. Một lớp tự viết sử dụng `F.dropout(x,p=0.3)` và vẫn cho dự đoán khác nhau sau `model.eval()`. Sai ở đâu?
7. Trong mô hình có BatchNorm và Dropout, muốn chạy MC dropout thì tại sao không chỉ gọi `model.train()` rồi chạy 50 lần?
8. Một Transformer có hidden state `[B,T,D]`. Muốn bỏ **nguyên chiều đặc trưng D** cùng mask theo thời gian, cần làm gì với shape trước khi dùng `Dropout1d`?
9. Thí nghiệm B có dropout làm train accuracy thấp hơn A không dropout, nhưng validation macro-F1 cao hơn qua nhiều seed. Có thể kết luận “B chắc chắn tốt hơn” không? Cần kiểm tra thêm gì?
10. Mô hình dùng dropout sau ReLU; tỷ lệ output bằng 0 tăng mạnh. Có thể kết luận tỷ lệ nơ-ron ReLU chết tăng tương ứng không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `p=0{,}2` nên đầu ra bằng 0 với xác suất 0,2 hoặc `5/0{,}8=6{,}25` với xác suất 0,8. Kỳ vọng `5`; phương sai `[0{,}2/(0{,}8)]\cdot5^2=6{,}25`.
2. Phần tử được giữ nhân `1/(1-0{,}5)=2`. Trong eval, `nn.Dropout` là hàm đồng nhất, **không** nhân thêm 0,5.
3. Mỗi mask được lấy theo cặp **mẫu–kênh**, rồi áp cho cả feature map `16\times16`. Số kênh bị bỏ **kỳ vọng** mỗi mẫu là `64\cdot0{,}3=19{,}2`, không phải lúc nào cũng là 19 hoặc 20.
4. `nn.Dropout` lấy mask từng phần tử, còn `nn.Dropout2d` dùng một mask cho toàn bộ kênh trên mỗi mẫu. Hai kiểu tạo nhiễu khác nhau dù tỷ lệ bỏ kỳ vọng giống nhau.
5. **Không.** `torch.no_grad()` chỉ tắt theo dõi gradient; nó không thay đổi `module.training`. Cần gọi `model.eval()` để tắt dropout thông thường.
6. `F.dropout` mặc định có thể đang dùng `training=True`; nên thay bằng `nn.Dropout` hoặc `F.dropout(x,p=0.3,training=self.training)`.
7. `model.train()` còn chuyển BatchNorm sang hành vi train và có thể cập nhật running statistics. MC dropout thường cần giữ toàn mô hình ở eval rồi chỉ bật dropout, tránh thay đổi cơ chế BatchNorm ngoài mục tiêu lấy mẫu mask.
8. Nếu `D` là chiều kênh cần bỏ, chuyển `[B,T,D]` thành `[B,D,T]`, áp `Dropout1d`, rồi chuyển về `[B,T,D]`; phải bảo đảm đây chính là quy tắc mask mong muốn.
9. Chưa nên khẳng định tuyệt đối. Cần xem tính nhất quán giữa seed, kích thước chênh lệch, chi phí suy luận, phân phối validation/test, giao thức chọn checkpoint và đánh giá test sau khi chốt.
10. **Không.** Một số giá trị 0 do chính dropout tạo ra. Muốn đo dead ReLU cần quan sát output **trước dropout**, hoạt động theo nơ-ron qua nhiều batch và gradient.

</details>

**Ghi nhớ:** Dropout tiêu chuẩn **bỏ từng phần tử**, spatial dropout **bỏ nguyên kênh/feature map** theo shape được chọn. PyTorch dùng **inverted dropout**: scale phần tử được giữ trong train và trở thành đồng nhất trong eval. Khi suy luận thông thường, luôn kết hợp `model.eval()` với cơ chế tắt autograd phù hợp; chỉ chủ động bật dropout trong inference nếu đang thực hiện một giao thức riêng như MC dropout và đã đánh giá rõ độ bất định, chất lượng và chi phí.
