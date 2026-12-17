# Nhóm tham số với learning rate hoặc weight decay khác nhau

> **Chương:** Tối ưu hóa  
> **Mô-đun:** AI_DEEP_LEARNING

Khi huấn luyện một mạng nơ-ron, chúng ta thường khởi tạo optimizer bằng lệnh `torch.optim.AdamW(model.parameters(), lr=...)`. Cách này áp dụng chung một learning rate và một hệ số weight decay mặc định cho tất cả tham số. Tuy nhiên, không phải mọi tầng đều cần học với cùng tốc độ hoặc chịu cùng loại regularization. Ví dụ, khi fine-tune mạng pretrained, **backbone** có thể cần learning rate thấp hơn **classification head** mới khởi tạo; đồng thời bias và trọng số của các tầng normalization thường được loại khỏi weight decay theo quy ước thực hành.

PyTorch hỗ trợ **parameter groups** (nhóm tham số) để cấu hình từng tập `nn.Parameter` trong **cùng một optimizer**. Bài này hướng dẫn cách thiết kế, kiểm chứng và đo lường các nhóm đó khi thực nghiệm với mạng cho ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, đúng tinh thần mô-đun **AI_DEEP_LEARNING**: lựa chọn tối ưu hóa phải được so sánh bằng kết quả huấn luyện và đánh giá, không chỉ dựa vào trực giác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **learning rate**, **weight decay** và **tham số thuộc optimizer**.
2. Tạo các `param_groups` có learning rate và weight decay riêng, ví dụ backbone/head và decay/no-decay.
3. Hiểu khác biệt giữa L2 regularization gắn với gradient và **decoupled weight decay** trong AdamW.
4. Phát hiện tham số bị bỏ sót, bị đăng ký trùng, đã freeze, không có gradient hoặc nằm trong nhóm sai.
5. Quản lý nhóm tham số khi dùng scheduler, gradient clipping, mixed precision, freeze/unfreeze và lưu checkpoint.
6. Thiết kế thí nghiệm so sánh nhóm tham số có kiểm soát và đọc được log cập nhật thực tế.

## 1. Parameter group giải quyết vấn đề gì?

Giả sử một mô hình có hai phần:

- `encoder`: mô hình pretrained đã học những biểu diễn hữu ích.
- `head`: tầng dự đoán mới, được khởi tạo ngẫu nhiên cho nhiệm vụ đích.

Nếu áp dụng `lr=10^{-3}` cho cả hai phần, encoder có nguy cơ bị thay đổi nhanh hơn mong muốn; nếu chỉ dùng `lr=10^{-5}`, head có thể học chậm. Một thiết kế hợp lý **để thử nghiệm** là:

| Nhóm | Trạng thái ban đầu | Learning rate minh họa | Weight decay minh họa |
| --- | --- | ---: | ---: |
| Encoder weight | Pretrained | `1e-4` | 0,01 |
| Encoder bias/norm | Pretrained | `1e-4` | 0 |
| Head weight | Khởi tạo mới | `1e-3` | 0,01 |
| Head bias/norm | Khởi tạo mới | `1e-3` | 0 |

Các giá trị trên **không phải quy tắc tối ưu cho mọi bài toán**. Chúng minh họa sự khác biệt về vai trò tham số. Cần kiểm chứng bằng validation metric, đường loss, độ lớn update và điều kiện thử nghiệm nhất quán.

Sơ đồ:

```mermaid
flowchart LR
    A[Model] --> E[Encoder]
    A --> H[Head]
    E --> ED[Encoder weight]
    E --> EN[Encoder bias / norm]
    H --> HD[Head weight]
    H --> HN[Head bias]
    ED --> O[AdamW optimizer]
    EN --> O
    HD --> O
    HN --> O
    O --> U[optimizer.step cập nhật từng group]
```

**Quan trọng:** Nhóm tham số không tạo ra các mô hình độc lập. Các nhóm vẫn nhận gradient từ **cùng bài toán huấn luyện** và được cập nhật trong cùng lệnh `optimizer.step()`, nhưng mỗi nhóm dùng các tùy chọn tối ưu hóa riêng khi optimizer hỗ trợ.

## 2. Ôn tập learning rate và weight decay

### 2.1. Learning rate quyết định cỡ bước cập nhật

Với SGD thuần không momentum hoặc decay, một tham số $\theta$ được cập nhật theo:

$$
\theta_{t+1}=\theta_t-\eta\,g_t,
\qquad g_t=\nabla_\theta \mathcal L_t.
$$

$\eta>0$ là **learning rate**. Với nhóm `g`, ta thay bằng $\eta_g$. Trong cùng một bước, gradient của encoder và head có thể rất khác nhau về độ lớn và hướng, vì vậy **learning rate lớn gấp 10 không có nghĩa update norm luôn lớn gấp 10**.

Trong Adam/AdamW, optimizer dùng các ước lượng moment của gradient nên không thể suy ra chính xác cỡ bước chỉ từ `lr` và `grad_norm`.

### 2.2. Weight decay làm gì?

Weight decay thường khuyến khích các trọng số không tăng quá lớn và được dùng như một dạng regularization. Hai cơ chế cần phân biệt:

**L2 penalty ghép vào gradient:** nếu tối ưu mục tiêu $\mathcal L(\theta)+\frac{\lambda}{2}\|\theta\|_2^2$, gradient có thêm $\lambda\theta$. Trong SGD thuần:

$$
\theta_{t+1}
=\theta_t-\eta(g_t+\lambda\theta_t)
=(1-\eta\lambda)\theta_t-\eta g_t.
$$

**Decoupled weight decay (AdamW):** phần co trọng số được tách khỏi cơ chế chuẩn hóa moment của gradient. Một cách viết khái quát cho tham số có gradient hợp lệ là:

$$
\theta_{t+1}
=(1-\eta_g\lambda_g)\theta_t-\eta_g\,u_t,
$$

trong đó `u_t` là hướng bước cập nhật thích nghi do Adam tính từ gradient và trạng thái optimizer. Đây là cách mô tả hiệu ứng cập nhật cơ bản, không thay cho toàn bộ chi tiết của các biến thể triển khai.

**Kết luận:** với **SGD thuần không momentum**, L2 và decay ghép gradient có quan hệ tương đương đơn giản; với **Adam**, việc thêm L2 vào gradient không đồng nhất với decoupled decay của **AdamW** vì hệ thống moment được tính khác. Không so sánh các giá trị `weight_decay` giữa hai optimizer như thể chúng có cùng hiệu ứng.

### 2.3. Vì sao thường không decay bias và normalization?

Một quy ước phổ biến là áp weight decay lên nhiều ma trận trọng số, nhưng **không áp lên bias** và các hệ số scale/shift của LayerNorm, BatchNorm hoặc tầng normalization tương tự.

Trực giác: bias và tham số scale/shift đóng vai trò khác với các ma trận biểu diễn; đưa decay vào chúng không luôn đem lại lợi ích và có thể làm lệch khả năng hiệu chỉnh activation. **Đây là một lựa chọn thiết kế thực nghiệm**, không phải định lý mọi bias/norm đều phải no-decay. Với embedding, positional embeddings, tham số độ dài một chiều và các loại mô hình đặc biệt, cần đọc kiến trúc cụ thể trước khi phân nhóm.

## 3. Cú pháp param groups trong PyTorch

Với một mô hình đã tạo:

```python
import torch
from torch import nn


class EncoderClassifier(nn.Module):
    def __init__(self, input_dim=8, hidden_dim=16, num_classes=3):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
        )
        self.head = nn.Linear(hidden_dim, num_classes)

    def forward(self, x):
        return self.head(self.encoder(x))


model = EncoderClassifier()
```

Có thể chia đơn giản theo hai khối:

```python
optimizer = torch.optim.AdamW(
    [
        {
            "params": list(model.encoder.parameters()),
            "lr": 1e-4,
            "weight_decay": 0.01,
        },
        {
            "params": list(model.head.parameters()),
            "lr": 1e-3,
            "weight_decay": 0.01,
        },
    ]
)
```

Mỗi phần tử trong danh sách là một **dictionary của param group**:

- `params`: danh sách/iterable gồm các **đối tượng `nn.Parameter`**, không phải tên dạng chuỗi.
- `lr`: learning rate nhóm.
- `weight_decay`: hệ số weight decay nhóm.
- Các tùy chọn optimizer hỗ trợ khác, ví dụ `betas` cho AdamW, cũng có thể được đặt theo group tùy API.

Nếu nhóm không chỉ định một tùy chọn, optimizer sử dụng **giá trị mặc định** cho tùy chọn đó. Ví dụ trong `torch.optim.AdamW`, hãy cấu hình `weight_decay` rõ ràng nếu bạn muốn kiểm soát chính xác, thay vì phụ thuộc vào mặc định. `optimizer.defaults` cho biết những giá trị mặc định đang dùng, nhưng không phản ánh mọi override ở từng group.

### 3.1. Cách xem từng group

```python
for index, group in enumerate(optimizer.param_groups):
    print(
        index,
        "lr=", group["lr"],
        "weight_decay=", group["weight_decay"],
        "n_parameters=", len(group["params"]),
    )
```

Một **Parameter** không được phép xuất hiện lặp ở nhiều group trong cùng optimizer. Nếu lặp, PyTorch thông thường báo lỗi khi khởi tạo hoặc thêm group. Ngoài ra, các nhóm phải bao phủ **đúng những tham số bạn muốn tối ưu** — không phải cứ gọi được optimizer là đã đúng.

## 4. Ví dụ hoàn chỉnh: encoder/head kết hợp decay/no-decay

Thiết kế hai chiều phân nhóm:

1. **Vai trò:** encoder hay head quyết định learning rate.
2. **Loại tham số:** weight hay bias/norm quyết định weight decay.

Với model ví dụ, có thể sử dụng heuristic: tham số có `ndim >= 2` thuộc nhóm decay, tham số có `ndim < 2` thuộc nhóm no-decay. Quy tắc này phù hợp với `Linear` và `LayerNorm` trong **mô hình minh họa**, nhưng **không phải bộ phân loại tổng quát** cho mọi kiến trúc.

```python
def make_param_groups(
    model: nn.Module,
    encoder_lr: float = 1e-4,
    head_lr: float = 1e-3,
    weight_decay: float = 0.01,
):
    buckets = {
        "encoder_decay": [],
        "encoder_no_decay": [],
        "head_decay": [],
        "head_no_decay": [],
    }

    trainable = [
        (name, param)
        for name, param in model.named_parameters()
        if param.requires_grad
    ]

    for name, param in trainable:
        if name.startswith("encoder."):
            part = "encoder"
        elif name.startswith("head."):
            part = "head"
        else:
            raise ValueError(f"Chưa gán nhóm cho: {name}")

        suffix = "decay" if param.ndim >= 2 else "no_decay"
        buckets[f"{part}_{suffix}"].append(param)

    # Mỗi đối tượng Parameter trainable phải xuất hiện chính xác một lần.
    ids = [
        id(p)
        for params in buckets.values()
        for p in params
    ]
    expected = {id(p) for _, p in trainable}
    assert len(ids) == len(set(ids)), "Parameter bị gán lặp"
    assert set(ids) == expected, "Thiếu/thừa Parameter trainable"

    param_groups = []
    for group_name, params in buckets.items():
        if not params:
            continue  # Bỏ nhóm rỗng khi kiến trúc thay đổi.

        part, decay_type = group_name.split("_", maxsplit=1)
        param_groups.append(
            {
                "params": params,
                "lr": encoder_lr if part == "encoder" else head_lr,
                "weight_decay": weight_decay
                if decay_type == "decay" else 0.0,
                "group_name": group_name,  # Metadata để in log.
            }
        )

    return param_groups


groups = make_param_groups(model)
optimizer = torch.optim.AdamW(groups)

for group in optimizer.param_groups:
    n_elements = sum(p.numel() for p in group["params"])
    print(
        group["group_name"],
        "lr=", group["lr"],
        "wd=", group["weight_decay"],
        "n_tensors=", len(group["params"]),
        "n_elements=", n_elements,
    )
```

**Dự kiến ở mô hình này:**

| Group | Các tham số | `lr` | `weight_decay` |
| --- | --- | ---: | ---: |
| `encoder_decay` | `encoder.0.weight` | `1e-4` | 0,01 |
| `encoder_no_decay` | `encoder.0.bias`, `encoder.1.weight`, `encoder.1.bias` | `1e-4` | 0 |
| `head_decay` | `head.weight` | `1e-3` | 0,01 |
| `head_no_decay` | `head.bias` | `1e-3` | 0 |

Thông tin `group_name` là một khóa metadata thêm vào dictionary; optimizer không tự dùng khóa này để thay đổi thuật toán. Khi chuyển sang công cụ optimizer khác, cần xác minh nó có chấp nhận các khóa bổ sung hay không.

### 4.1. Chạy một bước train và đọc báo cáo

```python
torch.manual_seed(42)
x = torch.randn(12, 8)
y = torch.randint(0, 3, (12,))

model.train()
optimizer.zero_grad(set_to_none=True)

before = {
    name: p.detach().clone()
    for name, p in model.named_parameters()
}

logits = model(x)
loss = nn.functional.cross_entropy(logits, y)
loss.backward()

grad_norms = {
    name: None if p.grad is None
    else p.grad.detach().float().norm().item()
    for name, p in model.named_parameters()
}

optimizer.step()

for name, p in model.named_parameters():
    delta = (p.detach() - before[name]).float().norm().item()
    print(name, "grad_norm=", grad_norms[name], "update_norm=", delta)
```

Ở bước này, encoder và head cùng nhận gradient từ một loss, nhưng AdamW dùng learning rate và decay theo từng group. **Không yêu cầu mọi tham số đều đổi đúng một lượng**: update còn phụ thuộc gradient, trạng thái moment, giá trị tham số và sai số số học.

Ví dụ chạy trên CPU với tham số mặc định của model. Nếu chuyển lên GPU, phải đưa cả model, input và target sang cùng device. Nên tạo optimizer sau khi đã đặt model vào thiết bị/kiểu dữ liệu dự kiến và hoàn thiện kiến trúc.

## 5. Group theo kiểu module hay theo chiều tensor?

Quy tắc `param.ndim >= 2` ở trên thường tiện cho CNN/Transformer nhưng có giới hạn:

- Một số embedding có shape hai chiều, nhưng bạn có thể muốn **không decay embedding**.
- Một số ma trận được dùng như tham số đặc biệt, không phải weight thông thường.
- Có các hệ số một chiều mà bài toán lại muốn regularize.
- Tên module không luôn chứa chữ `norm`, và nhiều module normalization khác nhau có tên lớp khác nhau.

Khi cần chính sách chặt chẽ, có thể phân loại theo **kiểu module sở hữu tham số** và tên tham số trực tiếp:

```python
def build_decay_sets(model):
    decay = []
    no_decay = []
    seen = set()

    norm_types = (
        nn.LayerNorm,
        nn.BatchNorm1d,
        nn.BatchNorm2d,
        nn.BatchNorm3d,
        nn.GroupNorm,
    )

    for module in model.modules():
        for local_name, param in module.named_parameters(recurse=False):
            if not param.requires_grad or id(param) in seen:
                continue
            seen.add(id(param))

            if local_name == "bias" or isinstance(module, norm_types):
                no_decay.append(param)
            elif isinstance(module, nn.Embedding):
                no_decay.append(param)  # Chính sách ví dụ: loại embedding.
            else:
                decay.append(param)

    return decay, no_decay
```

Đây là **một chính sách khác** để bạn tùy chỉnh theo kiến trúc, không phải phải chạy đồng thời với hàm `make_param_groups` ở mục 4. Hàm cũng cố ý loại bỏ đối tượng trùng `id` để xử lý mô hình có chia sẻ tham số. Trong mô hình thực tế, có thể có module tùy biến, tham số trên module cha, hoặc một `Parameter` được dùng chung ở nhiều chỗ; cần định nghĩa **quyền sở hữu nhóm** rõ ràng, nhất là khi tham số chia sẻ nằm giữa encoder và head.

**Không nên phân nhóm chỉ bằng đuôi tên** như `"weight"` và `"bias"` khi chưa kiểm tra kiến trúc. Các thư viện pretrained có thể quy định một danh sách no-decay riêng cho LayerNorm, embedding, relative position bias, v.v.

## 6. Kiểm tra tính đúng của param groups

### 6.1. Vì sao cần kiểm toán coverage?

Có ba lỗi rất phổ biến:

1. **Thiếu tham số:** head mới được gắn vào model sau khi optimizer đã khởi tạo; nó có grad nhưng không được cập nhật.
2. **Tham số trùng:** một Parameter được liệt kê nhiều lần, đôi khi do trộn `model.parameters()` với `model.head.parameters()`.
3. **Tham số không đúng chính sách:** layer normalization bị decay, backbone được gán learning rate của head hoặc tham số đã freeze vẫn nằm trong tập cần tối ưu.

Hàm kiểm toán sau kiểm tra tất cả tham số hiện tại `requires_grad=True` của model và nhận biết tham số thuộc optimizer nhưng không còn gắn với model:

```python
def audit_optimizer(model, optimizer):
    named = dict(model.named_parameters())
    active = {id(p): name for name, p in named.items() if p.requires_grad}
    all_model = {id(p): name for name, p in named.items()}

    group_items = []
    for i, group in enumerate(optimizer.param_groups):
        for p in group["params"]:
            group_items.append((id(p), i))

    optimizer_ids = [pid for pid, _ in group_items]
    missing = [
        name for pid, name in active.items()
        if pid not in optimizer_ids
    ]
    repeated = [
        pid for pid in set(optimizer_ids)
        if optimizer_ids.count(pid) > 1
    ]
    stale = [pid for pid in optimizer_ids if pid not in all_model]
    frozen_in_optimizer = [
        all_model[pid] for pid in optimizer_ids
        if pid in all_model and not named[all_model[pid]].requires_grad
    ]

    report = {
        "missing_trainable": missing,
        "duplicate_parameter_ids": repeated,
        "stale_parameter_ids": stale,
        "frozen_in_optimizer": frozen_in_optimizer,
    }
    return report


print(audit_optimizer(model, optimizer))
```

Hàm trên đủ cho mô hình nhỏ và các `nn.Parameter` bình thường. Trên mô hình rất lớn, việc dùng `optimizer_ids.count(pid)` trong vòng lặp là không tối ưu; dùng `collections.Counter` sẽ hiệu quả hơn. Khi có **weight tying** hoặc tham số chia sẻ, một tên tham số có thể là alias của tên khác; `model.named_parameters()` mặc định tránh báo trùng đối tượng. Nếu triển khai dùng sharding/wrapping đặc biệt, phải dùng API inspection tương ứng.

### 6.2. Phân biệt `grad=None`, grad bằng 0 và thiếu trong optimizer

Một tham số có thể:

| Hiện tượng | Nguyên nhân gợi ý | Kiểm tra cần làm |
| --- | --- | --- |
| Không xuất hiện trong `named_parameters()` | Tạo tensor thường không bọc `nn.Parameter`, dùng list Python không đăng ký module | `nn.Parameter`, `nn.ModuleList`, `nn.ParameterList` |
| `requires_grad=False` | Freeze có chủ đích hoặc quên unfreeze | Kiểm tra lịch fine-tune |
| `p.grad is None` sau backward | Không đi tới loss, bị detach, no_grad hoặc đã reset | Kiểm tra graph và thời điểm quan sát |
| Có grad nhưng không nằm trong optimizer | Khởi tạo optimizer quá sớm, filter nhầm, thêm head sau | Đối chiếu `id(p)` trong param group |
| Có grad và nằm trong optimizer nhưng không đổi | Chưa step, lr=0, AMP skip, clipping, độ chính xác, v.v. | Đọc scheduler, grad norm, update norm và scaler |
| Tham số đổi dù gradient tensor bằng 0 | Optimizer state/momentum hoặc weight decay tác động | Kiểm tra thuật toán và trạng thái optimizer |

Lưu ý: trong nhiều optimizer PyTorch thông dụng, khi `p.grad is None`, optimizer sẽ **bỏ qua tham số đó**, kể cả phần weight decay. Do đó không suy luận rằng đưa một tham số vào AdamW là nó nhất định co trọng số ở mọi step. Cũng cần phân biệt **gradient bằng 0** với `grad=None`.

### 6.3. Lỗi sao chép Parameter thành tensor mới

```python
# SAI: Đây là tensor tách rời, không còn là Parameter của model:
copied = model.head.weight.detach().clone().requires_grad_(True)

# Nếu optimizer được khởi tạo trên copied, nó không tự cập nhật
# model.head.weight. Hãy truyền chính Parameter của model.
correct_param = model.head.weight
```

Optimizer giữ tham chiếu **đối tượng Parameter**, không tra cứu tên ở mỗi bước. Thay model/head sau khi khởi tạo optimizer có thể để optimizer giữ các tham số cũ. Bằng chứng chính xác nhất là so danh tính đối tượng, không chỉ shape/tên.

## 7. Fine-tuning: freeze, unfreeze và thêm nhóm

### 7.1. Giai đoạn đầu chỉ huấn luyện head

Ví dụ:

```python
for p in model.encoder.parameters():
    p.requires_grad_(False)

optimizer = torch.optim.AdamW(
    [{"params": list(model.head.parameters()), "lr": 1e-3,
      "weight_decay": 0.01}]
)
```

Đây là **head-only training**: encoder vẫn tham gia forward, nhưng trọng số encoder không nhận gradient để cập nhật. Nếu encoder có BatchNorm, freeze tham số **không đồng nghĩa** đóng băng các running statistics; cần quyết định rõ cách dùng chế độ train/eval cho các module thống kê.

### 7.2. Mở khóa encoder ở giai đoạn sau

```python
for p in model.encoder.parameters():
    p.requires_grad_(True)

encoder_params = list(model.encoder.parameters())
optimizer.add_param_group({
    "params": encoder_params,
    "lr": 1e-4,
    "weight_decay": 0.01,
})
```

`add_param_group` có thể giữ state của optimizer đối với head đã huấn luyện. Tuy nhiên:

- Chỉ thêm **tham số chưa có trong optimizer**; nếu trùng sẽ lỗi.
- Nếu muốn chính sách no-decay cho encoder bias/norm, phải chia encoder thành các nhóm riêng trước khi thêm.
- Khi sử dụng scheduler đã tạo trước đó, **thêm group giữa chừng có thể không được scheduler xử lý như mong muốn**: cần xem hợp đồng scheduler, giá trị `base_lrs` và tình huống resume. Không được giả định group mới tự nhận đúng lịch.
- Nếu xây dựng lại optimizer để tạo bốn group đầy đủ, state tích lũy trước đó có thể bị reset; phải cân nhắc ý nghĩa thực nghiệm.

Một phương án rõ ràng khác là dựng lại optimizer với các group đã thiết kế cho giai đoạn hai, **chấp nhận reset state** và đặt lại lịch huấn luyện có ghi chú trong metadata. Không có một phương án tốt cho mọi dự án.

### 7.3. Khi nào thay toàn bộ optimizer?

Nếu thay kiến trúc (ví dụ gắn LoRA adapter mới), đổi policy nhóm mạnh, đổi optimizer hoặc chuyển lịch huấn luyện, dựng lại optimizer có thể đơn giản và ít rủi ro hơn so với sửa `param_groups` thủ công. Nhưng với mục tiêu **resume cùng thí nghiệm**, cần khôi phục chính xác state, số step và cấu trúc group; không thể xem mọi thay đổi optimizer là tiếp tục nguyên trạng.

## 8. Scheduler khi có nhiều learning rate

Một optimizer có nhiều group có thể được điều khiển bởi **một scheduler**. Nhiều scheduler trong PyTorch điều chỉnh learning rate theo từng group dựa trên giá trị lúc khởi tạo hoặc lịch riêng.

Ví dụ giảm theo cùng một hệ số để giữ tỷ lệ learning rate encoder/head:

```python
optimizer = torch.optim.AdamW(make_param_groups(
    model, encoder_lr=1e-4, head_lr=1e-3, weight_decay=0.01
))

def lr_multiplier(epoch_index: int) -> float:
    # Minh họa: giảm còn 10% từ epoch thứ 5 (epoch index >= 4).
    return 1.0 if epoch_index < 4 else 0.1

scheduler = torch.optim.lr_scheduler.LambdaLR(
    optimizer,
    lr_lambda=lr_multiplier,
)

for epoch in range(8):
    train_one_epoch(model, optimizer, train_loader)
    scheduler.step()
    values = {
        group["group_name"]: group["lr"]
        for group in optimizer.param_groups
    }
    print(epoch, values)
```

Đây là **đoạn minh họa lịch**; hàm `train_one_epoch` và `train_loader` do ứng dụng cung cấp. Chi tiết ranh giới epoch trong scheduler phụ thuộc cách gọi và phiên bản API. Nếu lịch cần đặt **theo optimizer step** (warmup, cosine theo số bước), hãy gọi scheduler ở đúng số **bước optimizer thực sự thực hiện**, không mặc định ở mỗi micro-batch trong gradient accumulation.

Với lịch nhân cùng hệ số, **tỷ lệ** giữa hai learning rate thường được giữ nguyên trong quá trình giảm; nhưng nếu chủ đích là **encoder warmup chậm hơn head**, cần lịch riêng theo group hoặc LambdaLR với một hàm cho từng group.

Ví dụ lưu log:

```python
def current_optimizer_groups(optimizer):
    return [
        {
            "name": group.get("group_name", f"group_{i}"),
            "lr": float(group["lr"]),
            "weight_decay": float(group["weight_decay"]),
            "num_tensors": len(group["params"]),
        }
        for i, group in enumerate(optimizer.param_groups)
    ]

print(current_optimizer_groups(optimizer))
```

**Không đọc chỉ `optimizer.defaults["lr"]`** để báo cáo learning rate trong mô hình nhiều nhóm. Nó chỉ cho biết mặc định, không phải tất cả giá trị nhóm sau khi scheduler đã chạy.

## 9. Những tương tác dễ bỏ sót

### 9.1. Gradient clipping

`torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=...)` thường tính norm gộp trên các gradient được cung cấp. Nó **không tự chia clipping theo learning rate hay weight decay của từng group**.

Nếu muốn clipping chỉ trên các tham số được optimizer tối ưu, có thể lấy:

```python
optimized_params = [
    p
    for group in optimizer.param_groups
    for p in group["params"]
    if p.grad is not None
]
total_norm = torch.nn.utils.clip_grad_norm_(
    optimized_params, max_norm=1.0
)
```

Chỉ dùng ví dụ khi optimizer group không trùng đối tượng và mô hình không có chính sách clipping đặc biệt. Với multi-head, có thể muốn clipping theo group riêng, nhưng làm vậy thay đổi hướng gradient tổng và cần đánh giá thực nghiệm. Kiểm tra chuẩn gradient trước/sau clipping khi debug.

### 9.2. Mixed precision và bước bị bỏ qua

Trong một vòng huấn luyện AMP có `GradScaler`, nếu phát hiện gradient không hữu hạn, scaler có thể **bỏ qua `optimizer.step()`**. Khi đó mọi group có thể chưa thay đổi ở bước đó, dù gradient đã được tính.

```python
# Trích đoạn AMP: scaler và loss đã được tạo.
scaler.scale(loss).backward()
scaler.unscale_(optimizer)
torch.nn.utils.clip_grad_norm_(optimized_params, max_norm=1.0)
scaler.step(optimizer)
scaler.update()
```

Đoạn trên minh họa trình tự khi clipping cần gradient đã unscale; trong ứng dụng thật, tính `optimized_params` **sau backward**, sử dụng đúng device/dtype và không gọi `optimizer.step()` thêm sau `scaler.step(optimizer)`. Phiên bản PyTorch/thiết bị có thể yêu cầu cách khởi tạo scaler khác nhau.

### 9.3. Gradient accumulation

Khi tích lũy gradient qua nhiều micro-batch, `optimizer.step()` có thể chỉ diễn ra một lần sau nhiều vòng forward/backward. Mọi group được cập nhật tại thời điểm đó. Nếu `scheduler.step()` gọi ở mỗi micro-batch nhưng thiết kế theo optimizer update, lịch learning rate có thể chạy nhanh sai dự kiến.

Nếu các micro-batch có kích thước khác nhau, cần chuẩn hóa loss theo **tổng số đơn vị được tối ưu** (mẫu/token/pixel hợp lệ) để tránh tạo trọng số sai giữa các micro-batch. Grouping không tự giải quyết lỗi loss scaling.

### 9.4. Tham số chia sẻ và tied weights

Nhiều mô hình ngôn ngữ chia sẻ trọng số embedding đầu vào với ma trận dự đoán token. Nếu **cùng một Parameter** thuộc cả “encoder” và “head”, nó không thể nằm đồng thời trong hai group với hai learning rate của cùng optimizer.

Cần chọn **một chính sách duy nhất** cho Parameter chia sẻ. Nếu muốn hai phần có chế độ cập nhật khác nhau, phải thay đổi thiết kế tham số hoặc phương pháp tối ưu một cách minh bạch, không chỉ nhân đôi đối tượng trong các group.

### 9.5. Buffers không phải tham số tối ưu

BatchNorm có `running_mean`, `running_var` là buffers, không phải `Parameter` được tối ưu qua gradient. `optimizer.param_groups` không điều khiển chúng bằng learning rate/weight decay. Thay `requires_grad_(False)` cho weight/bias BatchNorm không tự cố định các running statistics khi module vẫn ở chế độ train.

### 9.6. Huấn luyện phân tán hoặc tham số bị sharding

Với DDP cơ bản, thiết kế group thường tương tự mô hình một GPU, nhưng cần nhất quán giữa các rank. Với FSDP, ZeRO hoặc các wrapper flatten/shard tham số, **cách lấy Parameter và thời điểm tạo optimizer có thể khác**. Hãy áp dụng hợp đồng của framework cụ thể; không mặc định `named_parameters()` và danh tính đối tượng được giữ nguyên qua mọi bước wrapping.

## 10. Checkpoint và khả năng tái lập

Để resume cùng cấu hình tối ưu, lưu:

- `model.state_dict()` và `optimizer.state_dict()`.
- `scheduler.state_dict()` nếu có scheduler.
- Epoch/global optimizer step, seed/trạng thái ngẫu nhiên khi cần khôi phục sát.
- Cấu hình hiệu lực: các nhóm, tên/pattern lựa chọn, learning rate ban đầu/hiện tại, weight decay và chiến lược freeze.
- Phiên bản model/dataset, commit mã nguồn và môi trường chạy.
- Với mixed precision, lưu scaler state nếu cần tiếp tục trạng thái scaling.

```python
# Tại một checkpoint hợp lệ trong vòng train:
checkpoint = {
    "model_state_dict": model.state_dict(),
    "optimizer_state_dict": optimizer.state_dict(),
    "scheduler_state_dict": scheduler.state_dict(),
    "global_step": global_step,
    "config": cfg,
}
torch.save(checkpoint, checkpoint_path)
```

Đây là trích đoạn giả định `scheduler`, `global_step`, `cfg` và `checkpoint_path` đã được định nghĩa.

**Cảnh báo về restore:** optimizer state gắn với các tham số và thứ tự group; thay đổi thứ tự, số lượng hoặc danh tính tham số giữa lúc lưu và khôi phục có thể làm state không tương ứng như mong đợi. Đừng dựa vào `group_name` để cho rằng PyTorch tự remap state theo tên tham số. Hãy khởi tạo lại **cùng cấu trúc model/group**, kiểm tra tương thích trước khi `optimizer.load_state_dict(...)` và xác nhận giá trị `lr`/`weight_decay` sau load. Khi dùng scheduler, chú ý thứ tự khởi tạo và nạp state theo tài liệu framework đang dùng.

Không nạp checkpoint không tin cậy: các cơ chế serialization bằng pickle có thể gây rủi ro nếu nội dung bị thay thế. Với triển khai lâu dài, cân nhắc định dạng an toàn/phân quyền artifact phù hợp.

## 11. Thiết kế thí nghiệm: nhóm tham số có thực sự tốt hơn?

### 11.1. Câu hỏi nghiên cứu

**Tình huống minh họa:** Fine-tune một mô hình CNN pretrained để phân loại ảnh sản phẩm. Nhóm muốn biết learning rate head cao hơn encoder và việc loại bias/norm khỏi weight decay có giúp validation accuracy, recall của lớp hiếm hoặc chi phí hội tụ hay không.

Giữ nguyên:

1. Dữ liệu, manifest train/validation/test và cách kiểm tra rò rỉ nhóm sản phẩm.
2. Preprocessing, augmentation, batch size, số epoch hoặc số optimizer step.
3. Kiến trúc, trọng số pretrained ban đầu, cách seed và thuật toán optimizer (AdamW).
4. Quy tắc chọn checkpoint theo validation và giao thức đánh giá.
5. Thiết bị, precision và tiêu chí đo chi phí khi cần so tốc độ/peak memory.

Thay đổi **có chủ đích** theo các lần chạy:

| Run | Learning rate encoder/head | Weight decay bias/norm | Câu hỏi kiểm định |
| --- | --- | --- | --- |
| A — baseline | `1e-4 / 1e-4` | `0.01` như weight thường | Mọi tham số cùng chính sách |
| B — LR groups | `1e-4 / 1e-3` | `0.01` như weight thường | Tách LR có cải thiện không? |
| C — LR + no-decay | `1e-4 / 1e-3` | `0` cho bias/norm | No-decay có thêm lợi ích không? |
| D — no-decay only | `1e-4 / 1e-4` | `0` cho bias/norm | Tách ảnh hưởng no-decay khỏi LR |

Bảng là **thiết kế ablation**, không phải số liệu đã đo. Nếu run A và B chỉ đổi LR, chênh lệch có thể xem xét dưới góc hiệu quả LR groups; nếu đồng thời thay scheduler hoặc cách chọn checkpoint thì không thể gán riêng nguyên nhân đó.

### 11.2. Cần ghi gì trong bảng kết quả?

| Chỉ số | Tại sao cần? |
| --- | --- |
| Validation accuracy/F1/recall theo lớp | Chất lượng dự đoán, không chỉ loss |
| Validation NLL/loss với định nghĩa thống nhất | So khả năng khái quát hóa |
| Train/validation loss theo optimizer step | Tốc độ hội tụ, quá khớp |
| LR theo group qua thời gian | Bảo đảm scheduler thực sự dùng LR đã định |
| Gradient norm và update norm theo encoder/head | Chẩn đoán có group bị bỏ quên hoặc cập nhật quá mạnh |
| Peak memory, thời gian/optimizer step | Chi phí của cấu hình |
| Mean và độ phân tán qua nhiều seed | Tránh kết luận từ dao động ngẫu nhiên |

**Đặc biệt:** không dùng tập test để chọn LR/weight decay hoặc quyết định dừng sớm; sau khi chốt trên validation mới đánh giá test theo giao thức độc lập. Các con số trong bảng kết quả phải là số đo thực, liên kết đến run ID, config, dataset version và checkpoint.

### 11.3. Những vấn đề cần phân tích khi chất lượng giảm

- Encoder update norm quá lớn ngay sau khi fine-tune? Có thể LR encoder quá cao, nhưng cần xem gradient và regularization trước khi kết luận.
- Head train loss không giảm? Kiểm tra head có thật trong optimizer, có gradient và learning rate thực tế.
- Training tốt nhưng validation giảm? Cân nhắc quá khớp, decay policy, dữ liệu và checkpoint selection.
- Mô hình pretrained có normalization đặc biệt? Kiểm tra tên/loại tham số, chứ không áp blind heuristic từ mô hình ví dụ.
- Kết quả chỉ tốt ở một seed? Cần xem phân phối kết quả và ngân sách thí nghiệm.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hành động kiểm tra |
| --- | --- | --- |
| Head có gradient nhưng không thay đổi | Head không được thêm optimizer, hoặc lr=0 | So `id(p)`, `param_groups`, đo update norm |
| Encoder thay đổi rất nhiều | LR của encoder bị gán nhầm thành LR của head | In tên tham số thuộc từng group |
| `ValueError` khi tạo optimizer | Một tham số nằm trong nhiều group | Dùng tập `id(p)` kiểm toán trùng |
| Norm bị weight decay ngoài ý muốn | Phân nhóm theo tên/chiều chưa đúng chính sách | In module type và `weight_decay` theo nhóm |
| Loss vẫn giảm nhưng một số nhóm không có grad | Tầng không dùng, freeze hoặc detach | Kiểm tra `requires_grad`, graph, mask và loss |
| LR không giống cấu hình sau vài epoch | Scheduler ghi đè `group["lr"]` | Log LR từng group sau scheduler step |
| Mở khóa encoder mà nó vẫn không học | Encoder chưa vào optimizer hoặc scheduler chưa hỗ trợ group mới | Kiểm tra coverage/gradient/update, dựng lại scheduler nếu cần |
| Resume cho kết quả lạ | Thứ tự group/param thay đổi; optimizer state mismatch | Khôi phục cùng cấu trúc, xác minh group và state |
| AMP step không làm đổi trọng số | Scaler bỏ qua bước khi gradient không hữu hạn | Quan sát finite gradient, scale và trạng thái update |
| Chuyển model sau khi tạo optimizer gây lỗi | Một số chuyển đổi/wrapper có thể thay đối tượng Parameter | Hoàn thiện model/device/wrapper trước optimizer |
| Training trên nhiều GPU lệch giữa rank | Khởi tạo group khác nhau hoặc sampler/step không đồng bộ | So cấu hình group, graph và số step giữa rank |

## 13. Bài tập tự kiểm tra

### Bài 1 — Đọc cấu hình nhóm

Một optimizer AdamW gồm:

| Group | Tham số | Learning rate | Weight decay |
| --- | --- | --- | --- |
| G1 | Encoder weight | `1e-4` | 0,01 |
| G2 | Encoder bias/norm | `1e-4` | 0 |
| G3 | Head weight | `5e-4` | 0,01 |
| G4 | Head bias | `5e-4` | 0 |

Hãy cho biết LR head lớn gấp mấy lần encoder và các tham số nào được chủ động miễn weight decay. Có thể kết luận update norm của head lớn gấp đúng tỷ lệ LR không?

### Bài 2 — Phát hiện tham số bị bỏ sót

Xét:

```python
model = EncoderClassifier()
optimizer = torch.optim.AdamW(model.encoder.parameters(), lr=1e-4)
logits = model(torch.randn(4, 8))
loss = logits.square().mean()
loss.backward()
optimizer.step()
```

Hãy giải thích vì sao `head.weight.grad` có thể khác 0 nhưng `head.weight` không đổi. Đưa ra sửa lỗi và cách xác minh bằng `id`.

### Bài 3 — Phân tích weight decay

Với SGD thuần, $\theta=2$, `g=0.5`, $\eta=0.1$, $\lambda=0.01$, dùng quy tắc $\theta_{\mathrm{new}}=(1-\eta\lambda)\theta-\eta g$. Hãy tính $\theta_{\mathrm{new}}$. Quy tắc số này có thể được áp nguyên xi cho AdamW nếu thay `g` bằng gradient hiện tại không?

### Bài 4 — Tied weights

Một Transformer chia sẻ đúng một `Parameter` giữa embedding và output projection. Bạn muốn learning rate embedding là `1e-4`, projection là `1e-3`. Có thể đưa đối tượng Parameter này vào cả hai group hay không? Cần xử lý thế nào?

### Bài 5 — Unfreeze giữa quá trình

Encoder đã bị freeze trong 5 epoch đầu, optimizer chỉ chứa head, scheduler đang giảm LR theo epoch. Ở epoch 6, bạn mở khóa encoder. Nêu ít nhất bốn kiểm tra cần làm trước khi khẳng định encoder bắt đầu được fine-tune đúng.

### Bài 6 — Thiết kế thí nghiệm

Đề xuất một bảng ablation tối thiểu để tách tác động của **discriminative learning rate** khỏi tác động **no-decay cho bias/norm**. Bạn sẽ dùng metric và metadata nào để tránh kết luận không có cơ sở?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `(5e-4)/(1e-4)=5`, nên LR head gấp 5 lần encoder. Bias và tham số normalization trong các group G2/G4 có `weight_decay=0`. Không thể suy ra update norm đúng gấp 5 lần vì gradient, moment và tham số khác nhau.

**Bài 2:** Head tham gia forward và có thể có gradient, nhưng optimizer chỉ chứa encoder. Thêm đúng `model.head.parameters()` vào group hoặc tạo lại optimizer với encoder/head. Kiểm tra `id(p)` của tham số head có trong `optimizer.param_groups`, đo giá trị trước/sau `step()`.

**Bài 3:** $\theta_{\mathrm{new}}=(1-0.001)\cdot2-0.1\cdot0.5=1.998-0.05=1.948$. Với AdamW, phần decay tách riêng nhưng hướng cập nhật thích nghi `u_t` không phải lúc nào bằng gradient thô `g`, nên không dùng phép thay trực tiếp.

**Bài 4:** Không đưa cùng một `Parameter` vào hai group của cùng optimizer. Phải chọn một chính sách LR thống nhất cho tham số chia sẻ hoặc thay thiết kế chia sẻ tham số/thuật toán tối ưu một cách minh bạch.

**Bài 5:** Kiểm tra `requires_grad=True` của encoder; encoder đã được đưa vào optimizer; LR/decay và scheduler có chính sách đúng cho group mới; backward cho gradient hữu hạn; update norm khác 0 khi step thật; freeze BatchNorm và optimizer state phù hợp lịch fine-tune.

**Bài 6:** So bốn cấu hình: baseline; LR groups; no-decay only; LR groups + no-decay. Giữ nguyên dataset/split/preprocessing/kiến trúc/seed/budget/scheduler, ghi metrics validation và gradient/update norm, log LR theo group, run ID, commit, dataset version, optimizer config và checkpoint. Dùng test độc lập sau khi chọn trên validation.

</details>

## 14. Tài liệu tham khảo

- [PyTorch — Optimizing model parameters](https://docs.pytorch.org/tutorials/beginner/basics/optimization_tutorial.html): khởi tạo optimizer, gradient, bước cập nhật và lịch learning rate.
- [PyTorch — Per-parameter options](https://docs.pytorch.org/docs/stable/optim.html#per-parameter-options): cơ chế truyền danh sách các dictionary để tạo `param_groups`.
- [PyTorch — AdamW](https://docs.pytorch.org/docs/stable/generated/torch.optim.AdamW.html): tùy chọn `lr`, `weight_decay` và cập nhật decoupled.
- [PyTorch — Optimizer.add_param_group](https://docs.pytorch.org/docs/stable/generated/torch.optim.Optimizer.add_param_group.html): thêm nhóm khi fine-tuning.

Các ví dụ mô tả API PyTorch thông dụng; khi triển khai cần đối chiếu phiên bản PyTorch, wrapper phân tán và scheduler thực tế. Không nên suy ra rằng mọi optimizer đều hỗ trợ chính xác cùng tập tùy chọn nhóm hoặc có cùng mặc định.

## Tổng kết

**Parameter groups** cho phép mô hình dùng **nhiều learning rate hoặc weight decay trong cùng optimizer**. Chúng đặc biệt hữu ích khi fine-tuning backbone/head và khi tách các tham số weight khỏi bias/normalization. Tuy vậy, mỗi tham số cần được gán **đúng một nhóm với chính sách rõ ràng**; các quyết định nhóm phải được kiểm tra bằng danh tính `Parameter`, gradient, learning rate thực tế và độ thay đổi trọng số sau bước cập nhật.

Để xây dựng thí nghiệm học sâu đáng tin cậy, hãy bắt đầu bằng mục tiêu rõ ràng, cấu hình param groups có kiểm toán, scheduler và checkpoint nhất quán. Sau đó đo cả chất lượng validation, tốc độ hội tụ và mức cập nhật từng khối, thay vì xem một learning rate cao hay thấp là “tốt” chỉ vì mô hình vẫn chạy. Kết quả của mọi thay đổi cần được đặt trong cùng giao thức dữ liệu và đánh giá, có khả năng tái lập.
