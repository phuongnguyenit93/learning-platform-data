# Phân biệt lỗi trong gradient với lỗi dữ liệu hoặc định nghĩa loss

> **Chương:** Lan truyền ngược  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt lỗi từ dữ liệu/nhãn, lỗi thiết kế hàm mất mát và lỗi ở đồ thị đạo hàm hoặc bước cập nhật.
2. Giải thích vì sao autograd có thể tính **đúng gradient của một mục tiêu bị định nghĩa sai**.
3. Kiểm tra đầu vào, nhãn, shape, dtype, mask, logits, loss, gradient và tham số sau optimizer step.
4. Dùng phép tính tay, sai phân hữu hạn và thí nghiệm overfit một batch nhỏ để khoanh vùng lỗi.
5. Chẩn đoán các tình huống gradient bằng 0, bằng None, NaN/inf hoặc đúng nhưng mô hình vẫn học kém.
6. Áp dụng phương pháp kiểm tra cho mô hình ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## 1. Khi mô hình không học, chưa thể kết luận gradient sai

Một chu trình học có giám sát thông thường:

~~~mermaid
flowchart TD
    A["Dữ liệu thô và nhãn gốc"] --> B["Dataset, transform, collate"]
    B --> C["Batch đầu vào x, mục tiêu y, mask"]
    C --> D["Forward tạo logits hoặc dự báo"]
    D --> E["Tính loss và reduction"]
    E --> F["Backward tính gradient"]
    F --> G["Optimizer cập nhật tham số"]
    G --> H["Đánh giá trên dữ liệu độc lập"]
~~~

Các lỗi xuất hiện ở nhiều điểm trong chu trình:

| Tầng | Ví dụ | Vì sao dễ bị hiểu nhầm |
|---|---|---|
| **Dữ liệu** | Ghép nhầm ảnh với nhãn, đảo mapping của lớp, dùng đặc trưng tương lai | Gradient vẫn đúng với cặp đầu vào/nhãn bị đưa sai |
| **Loss** | Softmax thừa trước CrossEntropyLoss, nhầm trục, mask sai, broadcast không mong muốn | Loss vẫn hữu hạn và có gradient; mô hình tối ưu mục tiêu khác |
| **Backward/graph** | Cắt graph bằng detach, toán tử không khả vi, custom backward sai | Không có gradient hoặc đạo hàm không đúng với loss |
| **Optimizer** | Không gọi step, LR bằng 0, optimizer giữ tham số của mạng cũ | Gradient có thể đúng và hữu hạn nhưng tham số không đổi |
| **Tối ưu/khái quát** | Learning rate quá lớn, mô hình thiếu năng lực, dữ liệu lệch miền | Cả dữ liệu, loss và gradient có thể đúng về mặt kỹ thuật |

Chỉ số loss không giảm, accuracy thấp hay gradient nhỏ đều là **triệu chứng**, chưa phải nguyên nhân. Cần đặt câu hỏi theo thứ tự: *mẫu đang học có đúng không; hàm mục tiêu có đúng không; đạo hàm có truyền đến tham số không; bước cập nhật có diễn ra không; dữ liệu kiểm thử có phản ánh ứng dụng thực không?*

### 1.1. Gradient là đạo hàm của một hàm cụ thể

Với mạng \(f_\theta(x)\), tập \(N\) mẫu và loss từng mẫu \(\ell\):

\[
L(\theta)=\frac1N\sum_{i=1}^{N}
\ell\!\left(f_\theta(x_i),y_i\right).
\]

Backpropagation tính \(\nabla_\theta L\) bằng quy tắc dây chuyền trên đồ thị hiện tại. Nó **không có khả năng tự phát hiện** nhãn \(y_i\) sai về nghiệp vụ, ảnh bị ghép nhầm mask hoặc tập train chứa dữ liệu từ tương lai. Ngay cả khi sai phân hữu hạn khớp gradient của autograd, điều đó chỉ chứng minh đạo hàm phù hợp với **biểu thức được chạy**, không chứng minh biểu thức đó là mục tiêu đúng.

Ba câu hỏi cần tách:

- **Đúng dữ liệu:** đầu vào, nhãn, metadata, thời điểm và biến đổi có nhất quán?
- **Đúng mục tiêu:** phép tính loss, mask, reduction và nhãn được định nghĩa đúng?
- **Đúng đạo hàm/cập nhật:** đường gradient còn kết nối và optimizer cập nhật tham số cần học?

## 2. Một ví dụ tính tay tách gradient và nhãn sai

Xét hồi quy một mẫu:

\[
\hat y=wx+b,\qquad L=(\hat y-y)^2.
\]

Theo quy tắc dây chuyền:

\[
\frac{\partial L}{\partial w}
=2(\hat y-y)x,\qquad
\frac{\partial L}{\partial b}
=2(\hat y-y).
\]

Với \(x=2,\ y=5,\ w=1,\ b=0\), ta có \(\hat y=2\), \(L=9\), \(\partial L/\partial w=-12\) và \(\partial L/\partial b=-6\). Đây là các giá trị kỳ vọng để kiểm chứng autograd.

~~~python
import torch
from torch import nn

model = nn.Linear(1, 1).double()
with torch.no_grad():
    model.weight.fill_(1.0)
    model.bias.zero_()

x = torch.tensor([[2.0]], dtype=torch.float64)
y = torch.tensor([[5.0]], dtype=torch.float64)

model.zero_grad(set_to_none=True)
prediction = model(x)
loss = nn.MSELoss()(prediction, y)
loss.backward()

print("prediction:", prediction.item())      # 2.0
print("loss:", loss.item())                  # 9.0
print("weight grad:", model.weight.grad.item())  # -12.0
print("bias grad:", model.bias.grad.item())      # -6.0

assert torch.allclose(
    model.weight.grad,
    torch.tensor([[-12.0]], dtype=torch.float64),
)
assert torch.allclose(
    model.bias.grad,
    torch.tensor([-6.0], dtype=torch.float64),
)
~~~

Nếu dataset ghi nhầm nhãn \(y=-5\), autograd vẫn tính hợp lệ:

\[
L=(2-(-5))^2=49,\qquad
\frac{\partial L}{\partial w}=2(2+5)\cdot2=28.
\]

Gradient \(+28\) **đúng theo nhãn sai**, nhưng cập nhật theo nó đi ngược mục tiêu thực \(y=5\). Đây là khác biệt cốt lõi giữa **lỗi dữ liệu** và **lỗi gradient**.

## 3. Kiểm tra dữ liệu và nhãn trước khi kiểm tra backward

### 3.1. Hợp đồng dữ liệu cho một batch

Trước mỗi thí nghiệm, làm rõ đơn vị của từng trường, thời điểm các đặc trưng có sẵn, taxonomy nhãn, nguồn mẫu, ID để truy vết và phép biến đổi đang chạy.

Với phân loại \(C\) lớp bằng target dạng class-index:

\[
\text{logits.shape}=(B,C),\qquad
\text{target.shape}=(B),\qquad
y_i\in\{0,\ldots,C-1\}.
\]

Target dạng class-index phải là kiểu integer phù hợp API (trong PyTorch thường là `torch.long`). Ngược lại, với `BCEWithLogitsLoss` nhị phân, target thường là **float** cùng shape với logit. Không áp dụng một quy ước cho mọi loss.

Bộ kiểm tra tối thiểu cho bài phân loại nhiều lớp:

~~~python
import torch

def inspect_batch(x, target, num_classes):
    assert x.ndim >= 2
    assert x.shape[0] == target.shape[0]
    assert x.is_floating_point(), "Ví dụ này mong đợi input float"
    assert torch.isfinite(x).all().item(), "Input có NaN/inf"
    assert target.ndim == 1, "Class-index target phải có shape (B,)"
    assert target.dtype == torch.long
    assert ((target >= 0) & (target < num_classes)).all().item()

    print("input shape/dtype:", tuple(x.shape), x.dtype)
    print("target shape:", tuple(target.shape))
    print("input min/max:", x.min().item(), x.max().item())
    print("class counts:",
          torch.bincount(target.cpu(), minlength=num_classes).tolist())
~~~

Đoạn mã giả định input là vector/tensor float và không có `ignore_index`; cần điều chỉnh cho dữ liệu token IDs, node IDs hoặc segmentation có padding. Các phép assert là lớp bảo vệ **bài toán đã khai báo**, không phải khuôn mẫu phổ quát cho mọi tensor.

### 3.2. Sáu kiểm tra dữ liệu hữu ích

1. **Xem mẫu thật:** truy vết một số ID và kiểm tra cặp input–target trước và sau augmentation. Với ảnh phải xem cả mask, với âm thanh nghe đoạn và kiểm tra timestamp, với văn bản xem token và nhãn.
2. **Kiểm tra miền giá trị:** phát hiện NaN/inf, dữ liệu toàn 0, đơn vị hoặc phép chuẩn hóa sai, giá trị thiếu và outlier.
3. **Kiểm tra nhãn:** tập lớp, bảng ánh xạ tên ↔ ID, tỷ lệ các lớp, nhãn trùng/xung đột, nhãn lệch so với sự kiện.
4. **Kiểm tra phép chia tập:** cùng người, thiết bị, cuộc gọi, ảnh gần trùng, cửa sổ chuỗi hoặc node liên kết có bị rò rỉ train/test?
5. **Kiểm tra thời điểm:** liệu đặc trưng được thu thập sau thời điểm dự đoán có chảy vào input?
6. **Kiểm tra phân phối:** train/validation/test có cùng mục tiêu và miền áp dụng? Tỷ lệ lớp và nguồn có khác thường?

Ví dụ, nếu train chứa ảnh lỗi chụp ban đêm còn ảnh bình thường chụp ban ngày, mạng có thể học điều kiện ánh sáng. Gradient và cross-entropy vẫn đúng, nhưng biểu diễn học được không phản ánh lỗi bề mặt sản phẩm.

### 3.3. Một số mẫu lỗi đặc trưng

| Triệu chứng | Khả năng liên quan dữ liệu |
|---|---|
| Loss thấp nhưng đánh giá nghiệp vụ sai | Label mapping hoặc metric decode sai |
| Train gần như không học | Nhãn ngẫu nhiên/lệch, input mất tín hiệu, schema không đúng |
| Accuracy rất cao bất thường | Nhãn hoặc dữ liệu tương lai rò rỉ vào input, near-duplicate xuyên split |
| Lỗi chỉ ở một lớp hiếm | Mất cân bằng, ít nhãn hoặc nhiều nhãn nhiễu ở lớp đó |
| Loss NaN chỉ trên vài batch | Input/target không hữu hạn hoặc dữ liệu hỏng |
| Train tốt, môi trường mới kém | Distribution shift, normalization/feature pipeline khác |

Không xóa các mẫu khó chỉ vì mô hình dự đoán sai: có thể đó là nhóm cần được giữ để bảo đảm khả năng khái quát.

## 4. Kiểm tra định nghĩa loss: đạo hàm đúng vẫn có thể tối ưu sai

### 4.1. Chọn đúng loss theo tác vụ

| Tác vụ | Đầu ra mô hình | Loss ví dụ | Lỗi cần phòng |
|---|---|---|---|
| Hồi quy | Giá trị số | MSE/MAE/Huber | Shape khác nhau, sai đơn vị, target chuẩn hóa không nhất quán |
| Phân loại một trong \(C\) lớp | Logits \((B,C)\) | CrossEntropyLoss | Softmax trước loss, sai trục lớp hoặc ID nhãn |
| Phân loại nhị phân | Logit \((B,1)\) | BCEWithLogitsLoss | Sigmoid trước loss, target dtype/shape sai |
| Phân loại đa nhãn | Một logit cho từng nhãn | BCEWithLogitsLoss | Dùng softmax như thể các lớp loại trừ nhau |
| Phân đoạn ảnh | Logits \((B,C,H,W)\) | Cross-entropy theo pixel, Dice phù hợp | Mask nhãn lệch hình học, ignore-index hoặc reduction sai |
| Dự báo chuỗi | Dự báo theo các horizon | MSE/MAE theo thời điểm | So nhầm vị trí thời gian, chia trung bình sai |
| Học tương phản | Embedding và cặp dương/âm | Contrastive/InfoNCE | Sai ánh xạ cặp, mask self-similarity |

### 4.2. Cross-entropy phải được tính từ logits

Với logits \(\mathbf z=(z_1,\dots,z_C)\), nhãn chỉ số \(y\):

\[
L=-\log\frac{e^{z_y}}{\sum_je^{z_j}}
=\operatorname{logsumexp}(\mathbf z)-z_y.
\]

Đạo hàm:

\[
\frac{\partial L}{\partial z_k}
=\operatorname{softmax}(\mathbf z)_k-\mathbf{1}[k=y].
\]

Trong PyTorch, `CrossEntropyLoss` nhận **logits thô** và tự thực hiện các phép toán ổn định. Ví dụ sau có gradient ở cả hai nhánh nhưng chỉ nhánh thứ nhất dùng đúng API theo mục đích:

~~~python
import torch
import torch.nn.functional as F

logits = torch.tensor([[3.0, 1.0]], requires_grad=True)
target = torch.tensor([0], dtype=torch.long)

correct = F.cross_entropy(logits, target)
incorrect = F.cross_entropy(torch.softmax(logits, dim=1), target)

print("correct:", correct.item())
print("incorrect:", incorrect.item())
assert not torch.allclose(correct, incorrect)
~~~

Ở nhánh sai, loss coi **xác suất đã softmax như logits mới** nên lại chuẩn hóa lần nữa. Việc autograd tính gradient nhất quán qua chuỗi này không biến loss sai thành đúng.

Với phân loại nhị phân, sử dụng:

~~~python
logits = torch.tensor([[2.0], [-1.0]], requires_grad=True)
target = torch.tensor([[1.0], [0.0]])

loss = F.binary_cross_entropy_with_logits(logits, target)
loss.backward()
assert logits.grad is not None
~~~

Không gọi sigmoid trước `binary_cross_entropy_with_logits`; khi cần xác suất ở bước suy luận, dùng sigmoid riêng.

### 4.3. Broadcasting có thể làm sai loss âm thầm

~~~python
import torch
import torch.nn.functional as F

prediction = torch.tensor([[1.0], [2.0], [3.0]])  # (3, 1)
target_bad = torch.tensor([1.0, 2.0, 3.0])         # (3,)

# Broadcasting thành ma trận (3, 3), so chéo các mẫu:
print((prediction - target_bad).shape)

target_good = target_bad.unsqueeze(1)               # (3, 1)
assert prediction.shape == target_good.shape
print(F.mse_loss(prediction, target_good).item())    # 0.0
~~~

Cả một biểu thức broadcast sai vẫn có đạo hàm. Vì vậy, in shape và đưa assertion vào pipeline là một phần của **kiểm tra loss**, không chỉ kiểm tra dữ liệu.

### 4.4. Reduction thay đổi thang gradient

Với \(B\) mẫu:

\[
L_{\mathrm{sum}}=\sum_{i=1}^B\ell_i,\qquad
L_{\mathrm{mean}}=\frac1B\sum_{i=1}^B\ell_i.
\]

Khi mọi điều kiện khác giống nhau:

\[
\nabla L_{\mathrm{sum}}=B\,\nabla L_{\mathrm{mean}}.
\]

Nếu đổi `reduction="mean"` thành `"sum"` mà không điều chỉnh learning rate và cách so sánh, gradient tăng theo batch size; điều này **không phải lỗi autograd**. Với phân loại token, segmentation và các dữ liệu có độ dài khác nhau, cần làm rõ mẫu số là số token/pixel hợp lệ, số chuỗi hay số batch.

### 4.5. Mask sai tạo loss hữu hạn nhưng không đúng

Cho loss mỗi phần tử \(\ell_{b,t}\) và mask \(m_{b,t}\in\{0,1\}\). Trung bình trên phần tử hợp lệ:

\[
L=\frac{\sum_{b,t}m_{b,t}\ell_{b,t}}
{\sum_{b,t}m_{b,t}},
\qquad \sum_{b,t}m_{b,t}>0.
\]

~~~python
import torch

per_token_loss = torch.tensor([[1.0, 3.0, 7.0],
                               [2.0, 4.0, 9.0]])
mask = torch.tensor([[True, True, False],
                     [True, False, False]])
count = mask.sum()
assert count.item() > 0
masked_mean = (per_token_loss * mask).sum() / count
print(masked_mean.item())  # 2.0
~~~

Đoạn trên minh họa công thức với hằng số. Trong training, tensor loss từng token phải giữ liên kết tới logits/params. Trường hợp **toàn bộ mask bằng 0** phải được xử lý rõ; chia cho 0 sẽ gây lỗi số học. Với padding, mẫu số sai có thể làm độ lớn gradient thay đổi theo chiều dài chuỗi.

### 4.6. Loss đa nhiệm và trọng số

Nếu tối ưu đồng thời phân loại và hồi quy:

\[
L=\alpha L_{\text{class}}+\beta L_{\text{reg}}.
\]

Thang đo và trọng số khác nhau có thể làm gradient từ một nhiệm vụ lấn át nhiệm vụ còn lại. Cần in từng loss thành phần và đo metric của từng nhiệm vụ. Autograd có thể tính đúng tổng gradient \(\alpha\nabla L_{\text{class}}+\beta\nabla L_{\text{reg}}\), trong khi lựa chọn \(\alpha,\beta\) lại không phù hợp mục tiêu.

## 5. Kiểm tra graph và đường gradient

### 5.1. Vòng huấn luyện cơ bản đúng thứ tự

~~~python
model.train()
optimizer.zero_grad(set_to_none=True)

prediction = model(x)
loss = criterion(prediction, y)
assert torch.isfinite(loss).item()

loss.backward()
optimizer.step()
~~~

Ở đây giả định `model`, `optimizer`, `criterion`, `x` và `y` đã được định nghĩa phù hợp. Trong gradient accumulation hoặc mixed precision, thứ tự có thể có bước bổ sung, nhưng vẫn phải bảo đảm gradient gắn đúng loss và tham số.

### 5.2. Đọc đúng giá trị `grad`

| Kết quả | Giải thích có thể |
|---|---|
| `grad=None` | Chưa backward, tham số không tham gia graph, đang bị freeze hoặc vừa gọi `zero_grad(set_to_none=True)` |
| `grad=0` | Đạo hàm đúng bằng 0, mask tất cả, activation bão hòa/nhánh ReLU không hoạt động |
| `grad=NaN/inf` | Đầu vào không hữu hạn, phép log/division không hợp lệ, số học tràn hoặc gradient nổ |
| `grad` hữu hạn, tham số không đổi | Optimizer thiếu tham số, LR bằng 0, quên `step` hoặc cập nhật dưới độ phân giải dtype |
| `grad` hữu hạn và tham số đổi, loss tăng | Learning rate, dữ liệu, loss hoặc hình học bài toán; không đủ để kết luận đạo hàm sai |

`None` khác 0: `None` nói rằng chưa có tensor gradient được ghi ở tham số đó tại thời điểm đo. Sau `optimizer.zero_grad(set_to_none=True)`, `None` là bình thường trước backward.

### 5.3. Những cách làm đứt graph

~~~python
# Sai khi cần huấn luyện qua giá trị này:
detached = model(x).detach()

# Sai nếu training forward nằm trong no_grad:
with torch.no_grad():
    prediction = model(x)

# Sai khi dùng tensor mới từ số đã chuyển sang Python:
loss_new_leaf = torch.tensor(loss.item(), requires_grad=True)

# Argmax là phép rời rạc; không đưa gradient qua chỉ số lớp:
class_ids = model(x).argmax(dim=-1)
~~~

Cách sửa là giữ **tensor gốc và các phép toán khả vi** trong đường tạo loss; chỉ dùng `detach`/`item`/`numpy` để logging, visualization hoặc đánh giá. Các thao tác như `argmax` không khả vi theo logits theo cách gradient descent thông thường; nếu nhiệm vụ cần quyết định rời rạc trong training, phải thiết kế surrogate/objective thích hợp.

Các phép gán `inplace` hoặc sửa tham số bằng `.data` có thể phá cơ chế theo dõi phiên bản tensor và khiến backward sai hoặc bị chặn. Đừng lách kiểm tra tính nhất quán của autograd.

### 5.4. Tham số có nằm trong optimizer?

~~~python
for name, parameter in model.named_parameters():
    print(name, "requires_grad:", parameter.requires_grad,
          "grad_exists:", parameter.grad is not None)

optimizer_ids = {
    id(p) for group in optimizer.param_groups
    for p in group["params"]
}
for name, parameter in model.named_parameters():
    if parameter.requires_grad and id(parameter) not in optimizer_ids:
        print("Thiếu tham số trong optimizer:", name)
~~~

Nếu tạo optimizer rồi thay một tầng, hoặc khởi tạo lại model nhưng tái sử dụng optimizer cũ, optimizer có thể vẫn giữ tham chiếu đến tham số của **mô hình trước**. Trong trường hợp này gradient của mô hình mới có thể tồn tại nhưng optimizer không cập nhật chúng.

### 5.5. Đo thay đổi tham số thay vì đoán

~~~python
optimizer.zero_grad(set_to_none=True)
before = {
    name: p.detach().clone()
    for name, p in model.named_parameters()
}
loss = criterion(model(x), y)
loss.backward()

for name, p in model.named_parameters():
    if p.grad is not None:
        print(name, "grad_norm:", p.grad.detach().norm().item())

optimizer.step()

for name, p in model.named_parameters():
    delta = (p.detach() - before[name]).abs().max().item()
    print(name, "max_update:", delta)
~~~

Tham số không đổi trong một batch đôi khi là điều được mong đợi (tham số frozen, nhánh không sử dụng). Nếu toàn bộ tham số **cần học** không đổi qua nhiều bước, cần kiểm tra graph, param groups, learning rate và lệnh step.

### 5.6. Tích lũy gradient không được vô tình xóa

~~~python
optimizer.zero_grad(set_to_none=True)

for x_micro, y_micro in microbatches:
    micro_loss = criterion(model(x_micro), y_micro)
    (micro_loss / len(microbatches)).backward()

optimizer.step()
~~~

Cách chia đều này tương đương trung bình trên batch lớn khi các microbatch có **cùng số mẫu/phần tử hiệu lực**; với chuỗi có số token hợp lệ khác nhau phải cân theo số token/mẫu hợp lệ. Nếu gọi `zero_grad` trong mỗi vòng microbatch, gradient sẽ bị xóa trước khi tích lũy đủ. Nếu không zero giữa các optimizer step độc lập, gradient lại cộng dồn ngoài ý muốn.

## 6. Kiểm tra đạo hàm bằng sai phân hữu hạn

Khi nghi gradient do một công thức hoặc custom autograd bị sai, dùng sai phân trung tâm:

\[
g_j^{\mathrm{num}}
=\frac{L(\theta+\epsilon e_j)-L(\theta-\epsilon e_j)}
{2\epsilon}.
\]

So với \(g_j^{\mathrm{auto}}=\partial L/\partial\theta_j\). Một thước đo sai khác tương đối có mẫu số ổn định là:

\[
E_j=\frac{|g_j^{\mathrm{auto}}-g_j^{\mathrm{num}}|}
{\max(1,|g_j^{\mathrm{auto}}|,|g_j^{\mathrm{num}}|)}.
\]

Ngưỡng chấp nhận phụ thuộc dtype, epsilon, độ nhẵn của hàm và quy mô gradient. Sai phân hữu hạn không phải phép kiểm tra về **tính đúng của nhãn**.

### 6.1. Ví dụ tự đối chiếu trên hàm trơn

~~~python
import torch

w = torch.tensor(1.0, dtype=torch.float64, requires_grad=True)
loss = (2 * w - 5).square()
loss.backward()
autograd_value = w.grad.item()  # -12

def scalar_loss(value):
    return (2 * value - 5) ** 2

epsilon = 1e-5
center = w.detach().item()
numeric_value = (
    scalar_loss(center + epsilon)
    - scalar_loss(center - epsilon)
) / (2 * epsilon)

print("autograd:", autograd_value)
print("numeric:", numeric_value)
assert abs(autograd_value - numeric_value) < 1e-7
~~~

### 6.2. Các điều kiện để kiểm tra đáng tin

- Dùng mô hình nhỏ, batch cố định và đầu vào không thay đổi giữa hai lần tính.
- Với dropout, đặt chế độ đánh giá hoặc cố định tính ngẫu nhiên; lưu ý `model.eval()` **không tắt gradient**.
- Ưu tiên float64 cho phép thử nhỏ; epsilon quá nhỏ dễ làm tròn, quá lớn gây sai số xấp xỉ.
- Tránh điểm không khả vi như \(\operatorname{ReLU}(0)\), \(|0|\), hai giá trị max bằng nhau.
- Không để BatchNorm cập nhật thống kê trong lúc perturb; đảm bảo trạng thái mô hình nhất quán.
- Kiểm tra trên một số tham số tiêu biểu; làm từng tọa độ của mạng lớn có thể quá tốn kém.
- Đảm bảo công thức số và công thức autograd dùng **cùng mask, reduction, batch và loss**.

Với PyTorch, `torch.autograd.gradcheck` có thể được dùng cho các toán tử khả vi trên input có `requires_grad=True`, thường với float64. Kể cả khi gradient check pass, vẫn cần kiểm tra loss/nhãn bằng định nghĩa độc lập.

### 6.3. ReLU tại 0 không phải nơi kết luận autograd sai

Với \(L(w)=\operatorname{ReLU}(w)\), tại \(w=0\), sai phân trung tâm là:

\[
\frac{L(\epsilon)-L(-\epsilon)}{2\epsilon}
=\frac{\epsilon-0}{2\epsilon}=\frac12.
\]

Trong PyTorch, đạo hàm ReLU tại điểm 0 theo quy ước là 0. Hàm **không khả vi** tại đó, nên khác biệt giữa sai phân trung tâm và gradient theo quy ước không tự chứng minh có lỗi. Hãy kiểm tra tại một điểm trơn khi muốn xác minh công thức.

## 7. Chẩn đoán theo thứ tự có thể lặp lại

~~~mermaid
flowchart TD
    A["Loss/metric bất thường"] --> B{"Mẫu và nhãn đã kiểm tra trực tiếp?"}
    B -- "Chưa" --> C["Xem dữ liệu gốc, ID, transform, split"]
    B -- "Có" --> D{"Loss khớp phép tính tay?"}
    D -- "Không" --> E["Sửa API loss, shape, mask, reduction"]
    D -- "Có" --> F{"Gradient hữu hạn, graph còn nối?"}
    F -- "Không" --> G["Kiểm tra detach/no_grad, dtype, toán tử"]
    F -- "Có" --> H{"Tham số thật sự được cập nhật?"}
    H -- "Không" --> I["Kiểm tra optimizer, LR và param groups"]
    H -- "Có" --> J{"Overfit được batch nhỏ sạch?"}
    J -- "Không" --> K["Điều tra năng lực mạng, LR, nhãn, mục tiêu"]
    J -- "Có" --> L["Đánh giá leakage, shift và khái quát"]
~~~

**Bước 1 — Khóa một batch nhỏ:** chọn 4–16 ví dụ có ID, nhãn có thể xác minh; giữ cố định để lặp lại. Chỉ riêng thao tác nhìn/đọc/nghe mẫu có thể bắt được lỗi mapping, gán nhãn và augmentation mà gradient check không tìm ra.

**Bước 2 — Kiểm tra forward/loss:** in shape, dtype, min/max của input, logits và target. Tính loss của một ví dụ bằng tay. Với loss phức hợp, in loss từng thành phần trước khi cộng trọng số.

**Bước 3 — Kiểm tra backward:** xem `loss.requires_grad`, `loss.grad_fn`, `grad` trên các tầng quan trọng và số tensor không hữu hạn. Nếu custom backward đáng nghi, so autograd với sai phân hữu hạn.

**Bước 4 — Kiểm tra optimizer:** sao chép giá trị tham số trước step, gọi optimizer step và đo max update; kiểm tra learning rate, freeze và accumulation.

**Bước 5 — Overfit một batch sạch:** với mạng đủ biểu diễn và loss đúng, việc giảm loss rõ trên ít mẫu thường giúp xác minh nhiều thành phần pipeline. Không overfit được **không đủ** kết luận backward sai; có thể do nhãn, loss, learning rate hoặc capacity. Overfit được cũng **không chứng minh khái quát**.

**Bước 6 — Mở rộng đánh giá:** chỉ sau khi kiểm tra nhỏ pass, đánh giá trên train/validation/test độc lập và theo nhóm dữ liệu; không chọn hyperparameter bằng test.

## 8. Ví dụ PyTorch: xác nhận forward → loss → backward → step

Mã dưới đây độc lập, chạy trên CPU với PyTorch được cài sẵn, nhằm kiểm tra phép cập nhật cơ bản. Dữ liệu tổng hợp chỉ kiểm tra **cơ chế**, không mô phỏng độ khó của một tác vụ thật.

~~~python
import torch
from torch import nn

torch.manual_seed(2026)
x = torch.randn(8, 4)
y = torch.tensor([0, 1, 2, 0, 1, 2, 1, 0], dtype=torch.long)

model = nn.Sequential(
    nn.Linear(4, 8),
    nn.ReLU(),
    nn.Linear(8, 3),
)
optimizer = torch.optim.SGD(model.parameters(), lr=0.05)
criterion = nn.CrossEntropyLoss()

assert x.shape == (8, 4) and y.shape == (8,)
assert torch.isfinite(x).all().item()
assert ((y >= 0) & (y < 3)).all().item()

model.train()
optimizer.zero_grad(set_to_none=True)
before = [p.detach().clone() for p in model.parameters()]

logits = model(x)
assert logits.shape == (8, 3)
assert torch.isfinite(logits).all().item()
loss = criterion(logits, y)
assert loss.ndim == 0 and loss.requires_grad
assert torch.isfinite(loss).item()

loss.backward()
norms = []
for param in model.parameters():
    assert param.grad is not None
    assert torch.isfinite(param.grad).all().item()
    norms.append(param.grad.detach().norm().item())

optimizer.step()
changes = [
    (param.detach() - old).abs().max().item()
    for param, old in zip(model.parameters(), before)
]
print("loss:", loss.item())
print("grad norms:", norms)
print("max parameter changes:", changes)
assert any(change > 0 for change in changes)
~~~

Nếu đoạn mã chạy ổn, có thể tin rằng chuỗi Linear/ReLU/CrossEntropy/SGD hoạt động trên batch minh họa. Khi chuyển sang hệ thống thật, thay từng thành phần và giữ những assertion thích hợp để định vị khâu gây lỗi. **Không suy rộng** kết quả của smoke test thành kết luận dữ liệu hay model thực đã đúng.

### 8.1. Cần ghi gì khi báo cáo lỗi?

Một báo cáo có thể ghi:

~~~text
run_id, data_version, code_commit, batch_sample_ids
model_architecture, loss_name, reduction, ignore_index/mask_policy
input_shape/dtype/range, target_shape/dtype/range, logits_shape
loss_total, loss_components, nonfinite_count
gradient_norm_per_layer, grad_none_count, max_update_per_layer
optimizer, learning_rate, seed, device, framework_version
train_metric, validation_metric, split_and_group_policy
~~~

Chỉ lưu dữ liệu theo chính sách quyền riêng tư; ID và thống kê thường đủ để truy vết mà không phải xuất ảnh, văn bản riêng tư hoặc âm thanh người dùng vào log chia sẻ.

## 9. Những lỗi thường gặp theo phương thức dữ liệu

| Dữ liệu | Lỗi dữ liệu điển hình | Lỗi loss/gradient điển hình | Kiểm tra đầu tiên |
|---|---|---|---|
| **Ảnh** | Augmentation ảnh khác với mask, BGR/RGB lẫn, resize nhãn lớp sai | Dice chia 0, CrossEntropy sai chiều lớp hoặc class weights | Hiển thị ảnh và annotation **sau transform** |
| **Âm thanh** | Sampling rate không đúng, nhãn sự kiện lệch timestamp, các đoạn gần trùng | Loss tính trên padding, bước trích xuất đặc trưng làm đứt graph | Nghe đoạn, vẽ waveform, đối chiếu frame/mask |
| **Văn bản** | Tokenizer khác checkpoint, mapping nhãn sai, shift token mục tiêu sai | CrossEntropy sai trục vocabulary, ignore_index sai, argmax trước loss | In token IDs, nhãn theo vị trí, decoded text và mask |
| **Chuỗi thời gian** | Nhìn dữ liệu tương lai, target lệch horizon, cửa sổ chồng lấn qua split | Loss tính sai chiều thời gian hoặc normalize toàn dataset | Vẽ timeline input/forecast/target |
| **Đồ thị** | Node ID/edge sai, cạnh tương lai, nhãn test lộ qua mask | Aggregation đổi thang gradient, detach sau message passing | Kiểm tra subgraph, masks, số láng giềng, grad từng tầng |

Với **ảnh segmentation**, crop/flip phải tác động đồng bộ lên ảnh và mask. Nếu ảnh bị lật nhưng mask không lật, gradient có thể đúng của cặp sai. Mask rời rạc thường được resize bằng nội suy nearest-neighbor để không tạo các giá trị lớp trung gian.

Với **âm thanh**, nhãn onset/offset tính theo sample index phải được thay đổi khi resample; loss mask phải bỏ vùng padding và dùng đúng số frame hợp lệ.

Với **văn bản sinh tự hồi quy**, kiểm tra model/loss đã tự shift mục tiêu sang token tiếp theo chưa. Dịch nhãn sai một vị trí hoặc shift hai lần tạo mục tiêu khác; gradient vẫn hợp lệ theo loss đó.

Với **chuỗi thời gian**, các đặc trưng tại \(t\) phải có sẵn vào thời điểm \(t\); không dùng kết quả từ \((t,t+24h]\) để dự đoán sự cố trong 24 giờ tiếp theo. Với **GNN**, một quy trình transductive có thể cho nhìn một phần cấu trúc đồ thị test nhưng không nhìn nhãn; quy ước hợp lệ phụ thuộc giao thức đánh giá. Sai mask hoặc quan hệ cạnh có thể gây rò rỉ dù GNN backprop đúng.

## 10. Mixed precision, clipping và tối ưu

### 10.1. Loss NaN/inf chưa chắc do lỗi đạo hàm

Nguyên nhân số học gồm \(\exp(x)\) tràn, \(\log(0)\), mẫu số bằng 0, toán tử bất ổn, activation nổ, dữ liệu đã có NaN/inf, hoặc phép tính trong float16 thiếu miền biểu diễn. Cần tìm **tensor đầu tiên** không hữu hạn ở forward/backward.

Tăng dtype lên float64 trong một phép thử nhỏ có thể giúp chẩn đoán độ nhạy số học, nhưng không thay thế công thức ổn định (log-sum-exp, loss nhận logits). Nếu đổi dtype và hết NaN, chưa thể kết luận loss/nhãn đúng.

### 10.2. Gradient clipping chỉ giới hạn độ lớn

Với norm \(\lVert g\rVert\) và ngưỡng \(\tau>0\):

\[
g\leftarrow g\cdot
\min\left(1,\frac{\tau}{\lVert g\rVert_2}\right).
\]

Clipping có thể tránh một cập nhật quá lớn, nhưng không sửa nhãn sai, mask sai, loss không đúng hoặc gradient đã NaN. Khi dùng mixed precision `GradScaler`, cần unscale gradient trước khi clip theo hướng dẫn của framework.

### 10.3. Learning rate thay đổi kết quả dù gradient đúng

Với SGD:

\[
\theta_{t+1}=\theta_t-\eta\nabla_\theta L(\theta_t).
\]

Nếu \(\eta\) quá lớn, loss có thể dao động hoặc phân kỳ. Nếu quá nhỏ, tham số gần như không đổi. Một phép thử trên **batch cố định** với vài learning rate và các thông số khác giữ nguyên có thể giúp định vị vấn đề tối ưu.

### 10.4. Train/eval mode khác với bật/tắt autograd

`model.train()` và `model.eval()` điều khiển Dropout/BatchNorm cùng những module phụ thuộc trạng thái; chúng **không trực tiếp bật/tắt tracking gradient**. `torch.no_grad()` hoặc `torch.inference_mode()` mới làm thay đổi việc theo dõi graph. Vô tình dùng no_grad trong train làm mất đường đạo hàm, còn dùng eval trong train có thể vẫn backward nhưng hành vi mô hình thay đổi.

## 11. Tình huống đối chứng: ba lỗi cho triệu chứng tương tự

Giả sử một bộ phân loại phản hồi có ba nhãn **positive / neutral / negative**. Sau nhiều epoch, metric theo tên lớp thấp dù loss giảm. Để tìm nguyên nhân, kiểm tra ba giả thuyết độc lập.

### A. Label mapping sai

Training dùng:

~~~python
label_to_id = {"positive": 0, "neutral": 1, "negative": 2}
~~~

Nhưng evaluation giải mã:

~~~python
id_to_label = {0: "negative", 1: "neutral", 2: "positive"}
~~~

Gradient và loss trong training có thể đúng, nhưng metric theo lớp sai. Cách sửa là xác minh mapping nhất quán từ nhãn gốc đến ID, không thay optimizer.

### B. Loss được định nghĩa sai

Mô hình trả logits shape \((B,3)\), nhưng đưa softmax vào CrossEntropyLoss. Gradient vẫn tồn tại; mục tiêu đã bị thay đổi. Tính lại loss trên một ví dụ bằng log-sum-exp và sửa theo API.

### C. Đứt graph

~~~python
def broken_forward(features, classifier):
    logits = classifier(features)
    return logits.detach()  # Không dùng cho nhánh cần huấn luyện
~~~

Loss trên kết quả này không liên kết ngược đến classifier. Nếu không còn nhánh có gradient, backward thường lỗi; nếu còn nhánh khác, backward có thể chạy nhưng classifier vẫn không nhận gradient.

| Kiểm tra | A: nhãn | B: loss | C: graph |
|---|---|---|---|
| Truy vết văn bản và nhãn gốc | **Phát hiện sai** | Có thể đúng | Có thể đúng |
| Loss tính tay trên logits và nhãn | Có thể khớp nhãn số sai | **Không khớp mục tiêu dự kiến** | Có thể đúng công thức |
| loss.requires_grad | Thường True | Thường True | Có thể False |
| Tham số classifier có grad | Thường có | Thường có | Có thể None |
| Sai phân hữu hạn trên loss đang chạy | Có thể pass | **Vẫn có thể pass** | Không áp dụng hoặc không khớp |
| Hướng khắc phục | Sửa mapping | Sửa công thức | Khôi phục graph |

Điểm quan trọng là **gradcheck pass vẫn không loại trừ lỗi A hay B**. Gradient check đánh giá đạo hàm của hàm đã lập trình, không đánh giá sự đúng đắn của đặc tả bài toán.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tách lỗi nhãn khỏi gradient

Cho \(x=2,w=1,b=0\), nhãn thật \(y=5\) nhưng dataset ghi nhãn \(-5\). Tính đạo hàm MSE theo \(w\) cho cả hai nhãn. Phần nào sai: dữ liệu, loss hay backward?

### Bài 2 — Kiểm tra giảm loss

Một mạng chỉ có một đầu ra hồi quy. Prediction có shape \((32,1)\), target có shape \((32,)\). Loss MSE vẫn ra số. Tính shape của phép trừ sau broadcasting; đề xuất assertion ngăn lỗi.

### Bài 3 — Gradient scaling do reduction

Đổi loss `mean` sang `sum` trên batch 16 mẫu có cùng thành phần loss. Gradient lý thuyết thay đổi bao nhiêu lần? Vì sao so sánh hai optimizer lúc này không công bằng?

### Bài 4 — Khó phân biệt `None` và 0

Sau `zero_grad(set_to_none=True)` thấy `param.grad is None`. Điều này có phải lỗi? Sau khi gọi backward, nếu parameter vẫn có None thì cần kiểm tra điều gì?

### Bài 5 — Sai phân tại điểm không trơn

Với \(f(w)=\operatorname{ReLU}(w)\), tính sai phân trung tâm tại 0 và so với gradient theo quy ước của PyTorch. Có thể kết luận autograd sai không?

### Bài 6 — Điều tra lỗi segmentation

Một mô hình phân đoạn ảnh luôn đoán nền. Nêu ba phép kiểm tra tách bạch nhằm phát hiện: (a) mask không khớp ảnh sau augmentation, (b) loss tính cả pixel bị ignore, (c) encoder bị detach.

### Đáp án và gợi ý đối chiếu

**Bài 1.** Prediction bằng \(2\). Với \(y=5\): \(\partial L/\partial w=2(2-5)\cdot2=-12\). Với \(y=-5\): \(\partial L/\partial w=2(2+5)\cdot2=28\). Cả hai đạo hàm đúng theo target đầu vào; sai ở **nhãn dữ liệu**.

**Bài 2.** Shape \((32,1)\) trừ \((32,)\) broadcast thành \((32,32)\), so sánh chéo các mẫu. Cần `assert prediction.shape == target.shape` và chuẩn hóa target về \((32,1)\) bằng `unsqueeze(1)` khi phù hợp.

**Bài 3.** Gradient của tổng bằng \(16\) lần gradient trung bình trong giả thiết trên. Thang cập nhật bị thay đổi, nên không thể chỉ quy chênh lệch học cho optimizer nếu learning rate giữ nguyên.

**Bài 4.** Trước backward, None là **bình thường** vì vừa zero_grad theo tùy chọn đó. Nếu sau backward vẫn None, kiểm tra `requires_grad`, đường graph đến loss, nhánh dữ liệu có thực sự dùng parameter hay không, các phép detach/no_grad và thứ tự lệnh.

**Bài 5.** Sai phân trung tâm tại 0 là \(\frac12\), còn PyTorch thường dùng gradient ReLU tại 0 bằng 0. Hàm không khả vi tại điểm này, nên hai quy ước khác nhau **không chứng minh** backward sai; thử tại điểm trơn.

**Bài 6.** (a) Hiển thị cặp ảnh và mask **sau transform** kèm ID và kiểm tra tọa độ. (b) Tính loss tay trên ví dụ cực nhỏ với pixel hợp lệ và ignore; xác minh mask và mẫu số reduction. (c) Kiểm tra `requires_grad`, `grad_fn`, `param.grad` của encoder sau backward và các đường detach; đối chiếu param groups của optimizer.

## 13. Checklist chẩn đoán trước khi thay kiến trúc

- [ ] Có thể truy vết batch về dữ liệu gốc và nhãn đúng.
- [ ] Input, target và logits có shape, dtype, đơn vị, miền giá trị như dự kiến.
- [ ] Phép transform không làm lệch input–annotation.
- [ ] Loss tính đúng từ logits/prediction, đúng trục, reduction và mask.
- [ ] Loss của một mẫu đối chiếu được bằng phép tính tay.
- [ ] loss có graph trong chế độ huấn luyện.
- [ ] Tham số cần học có requires_grad, nhận gradient và nằm trong optimizer.
- [ ] Gradient hữu hạn; không có detach, no_grad hoặc thao tác rời rạc vô tình ngắt đường học.
- [ ] Optimizer.step thay đổi tham số cần học và learning rate hợp lý.
- [ ] Với custom backward, có kiểm tra sai phân hữu hạn tại điểm khả vi.
- [ ] Có thể giảm loss trên một batch nhỏ đã xác minh trước khi huấn luyện toàn bộ.
- [ ] Test độc lập và không bị dùng để lựa chọn mô hình/hyperparameter.
- [ ] Log có phiên bản dữ liệu, loss, seed, mô hình, optimizer, phần cứng và chỉ số.

## Kết luận

Lỗi khi huấn luyện mạng nơ-ron cần được phân tích theo **dữ liệu → loss → đồ thị đạo hàm → optimizer → đánh giá**. Một gradient hữu hạn và đúng theo autograd có thể được tạo từ nhãn sai hoặc loss bị định nghĩa sai; ngược lại, dữ liệu tốt và loss đúng vẫn vô ích nếu graph bị cắt hoặc optimizer không cập nhật tham số.

Kết hợp kiểm tra dữ liệu gốc, phép tính loss bằng tay, quan sát gradient, sai phân hữu hạn và thí nghiệm nhỏ có kiểm soát sẽ giúp xác định nguyên nhân thực sự. Cách tiếp cận này đặc biệt cần thiết khi so sánh các kiến trúc, cách học biểu diễn và phương pháp tối ưu trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị: chỉ khi pipeline được xác minh, chênh lệch kết quả thực nghiệm mới có ý nghĩa.
