# Unstructured pruning và structured pruning

> **Chương:** Nén mô hình  
> **Mô-đun:** AI_DEEP_LEARNING

Pruning là kỹ thuật giảm độ phức tạp của mạng nơ-ron bằng cách loại bỏ hoặc vô hiệu hóa những trọng số hay thành phần được xem là ít quan trọng đối với dự đoán. Hai nhóm phổ biến là **unstructured pruning**, loại bỏ từng trọng số riêng lẻ, và **structured pruning**, loại bỏ các nhóm có cấu trúc như neuron, channel, filter, attention head hoặc block.

Khác biệt này ảnh hưởng trực tiếp đến cách triển khai và lợi ích thực tế. Unstructured pruning có thể tạo tỷ lệ trọng số bằng 0 rất cao nhưng tensor vẫn giữ nguyên kích thước; phép nhân ma trận dense thông thường vẫn xử lý các vị trí zero. Structured pruning có thể tạo ra kiến trúc nhỏ hơn khi các chiều tensor liên quan được thu gọn đồng bộ, nhờ đó giảm tham số và phép tính dense một cách trực tiếp hơn. Tuy nhiên, việc đặt cả một channel về 0 bằng mask vẫn chưa tự động thu nhỏ layer.

Bài học này trình bày nguyên lý, tiêu chí chọn trọng số/nhóm cấu trúc, pruning theo từng layer hoặc toàn mạng, fine-tuning sau pruning và cách đo hiệu quả. Phần thực hành dùng API torch.nn.utils.prune của PyTorch để minh họa unstructured magnitude pruning và structured filter pruning, đồng thời chỉ rõ bước model surgery cần thiết để biến mask có cấu trúc thành layer nhỏ hơn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục tiêu và các đánh đổi của pruning trong model compression.
2. Phân biệt unstructured pruning, structured pruning và semi-structured sparsity.
3. Tính sparsity ratio và hiểu khác biệt giữa zero weights, parameter count, FLOPs/MACs và latency.
4. Mô tả magnitude pruning, global pruning, layer-wise pruning và các tiêu chí importance khác.
5. Triển khai unstructured pruning bằng PyTorch.
6. Dùng structured pruning để chọn filter/channel hoặc neuron cần loại bỏ.
7. Giải thích vì sao mask có cấu trúc chưa chắc làm model nhỏ hơn.
8. Mô tả model surgery và các phụ thuộc giữa Conv, BatchNorm, residual connections.
9. Thiết kế pruning schedule, fine-tuning và checkpoint phù hợp.
10. Đánh giá accuracy, sparsity, memory, throughput và latency trên phần cứng mục tiêu.

## 1. Pruning trong model compression

### 1.1. Vì sao pruning có thể hữu ích?

Mạng đã huấn luyện thường có các trọng số hoặc thành phần dư thừa. Pruning tìm cách loại bỏ một phần trong số đó trong khi giữ chất lượng dự đoán ở mức chấp nhận được.

Các mục tiêu thường gặp:
- Giảm số tham số cần lưu trữ.
- Giảm phép tính khi suy luận.
- Giảm memory footprint.
- Giảm năng lượng hoặc thời gian chạy.
- Đơn giản hóa mô hình để triển khai trên thiết bị hạn chế.

Pruning thường đi cùng fine-tuning hoặc retraining để mô hình thích nghi với các kết nối bị loại bỏ. Tỷ lệ pruning càng cao không có nghĩa mô hình càng tốt: nếu loại bỏ nhầm những kết nối quan trọng, accuracy hoặc robustness có thể giảm mạnh.

### 1.2. Hai đơn vị có thể bị loại bỏ

**Trọng số riêng lẻ:** đặt một phần tử trong ma trận/tensor trọng số về 0. Đây là unstructured pruning.

**Nhóm có cấu trúc:** loại bỏ toàn bộ neuron, output channel, convolution filter, attention head, block hoặc nhóm kết nối được xác định trước. Đây là structured pruning.

Ví dụ với Conv2D có weight shape:

$$
W\in\mathbb R^{C_{\mathrm{out}}\times C_{\mathrm{in}}\times K_h\times K_w}.
$$

- Unstructured: có thể đặt riêng từng $W_{o,i,u,v}$ bằng 0.
- Structured filter pruning: loại toàn bộ lát $W_{o,:,:,:}$ của một output channel.
- Structured input-channel pruning: loại lát $W_{:,i,:,:}$ và điều chỉnh các lớp tiêu thụ channel đó.

### 1.3. Pruning khác quantization và distillation

| Kỹ thuật | Thay đổi chính | Lợi ích kỳ vọng |
| --- | --- | --- |
| Pruning | Loại trọng số hoặc nhóm cấu trúc | Ít kết nối/thành phần hơn |
| Quantization | Giảm số bit biểu diễn trọng số/activation | Model nhỏ hơn, phép tính có thể nhanh hơn |
| Knowledge distillation | Huấn luyện model nhỏ bắt chước model lớn | Model gọn hơn với kiến thức được chuyển giao |
| Low-rank factorization | Xấp xỉ ma trận bằng các nhân tử hạng thấp | Giảm tham số và phép tính trong phép toán phù hợp |

Có thể kết hợp các kỹ thuật, nhưng khi đánh giá cần tách tác động của từng kỹ thuật để biết nguồn cải thiện.

## 2. Sparsity và các chỉ số cần phân biệt

### 2.1. Sparsity ratio

Với tensor trọng số $W$, sparsity ratio là tỷ lệ phần tử bằng 0:

$$
\operatorname{Sparsity}(W)
=
\frac{\#\{i:W_i=0\}}{\operatorname{numel}(W)}.
$$

Density là tỷ lệ phần tử khác 0:

$$
\operatorname{Density}(W)=1-\operatorname{Sparsity}(W).
$$

Nếu một layer có 1.000.000 trọng số và 800.000 trọng số bằng 0, sparsity là 80%, density là 20%.

### 2.2. Parameter count

Parameter count đếm số phần tử tham số được lưu trong kiến trúc. Một tensor dense chứa nhiều số 0 vẫn có cùng shape và số phần tử như trước pruning.

Vì vậy, phải phân biệt:
- Số phần tử khác 0.
- Số phần tử trong tensor dense.
- Kích thước file checkpoint.
- Bộ nhớ thực tế khi load model.
- Bộ nhớ và thời gian của kernel inference.

Sparse storage format có thể lưu chỉ values và indices, nhưng cần runtime/kernel hỗ trợ và có overhead metadata. Nếu tiếp tục dùng dense tensor, các số 0 vẫn chiếm chỗ trong storage dense.

### 2.3. FLOPs và MACs

Với Conv2D chuẩn, số MACs gần đúng:

$$
\operatorname{MACs}
=
H_{\mathrm{out}}W_{\mathrm{out}}
C_{\mathrm{out}}
\left(\frac{C_{\mathrm{in}}}{g}\right)
K_hK_w,
$$

trong đó $g$ là số groups. Một MAC thường được tính là hai FLOPs nếu tách multiply và add; quy ước báo cáo phải được ghi rõ.

Unstructured zeros không tự làm giảm MAC count của dense convolution. Structured pruning làm giảm $C_{\mathrm{in}}$, $C_{\mathrm{out}}$ hoặc kích thước layer sau khi kiến trúc được thu gọn thực sự, từ đó giảm MACs.

### 2.4. Latency và throughput

Latency là thời gian xử lý một request hoặc batch trong điều kiện đo xác định. Throughput là số mẫu xử lý trong một đơn vị thời gian.

Latency phụ thuộc:
- GPU/CPU/NPU và kiến trúc phần cứng.
- Kernel dense hay sparse có sẵn.
- Batch size.
- Input shape và sequence length.
- Precision, compiler và runtime.
- Memory bandwidth, cache và launch overhead.

Một mô hình có sparsity 90% không nhất thiết nhanh hơn mô hình dense nếu backend không tận dụng sparse pattern. Luôn đo trên thiết bị triển khai.

## 3. Unstructured pruning

### 3.1. Định nghĩa bằng mask

Unstructured pruning tạo một mask nhị phân cùng shape với tensor trọng số:

$$
M_i\in\{0,1\}.
$$

Trọng số sau pruning:

$$
W'=M\odot W,
$$

trong đó $\odot$ là phép nhân từng phần tử.

Nếu $M_i=0$, trọng số bị vô hiệu hóa. Nếu $M_i=1$, trọng số được giữ lại. Mask có thể được cố định trong quá trình fine-tuning để các vị trí đã prune tiếp tục bằng 0.

### 3.2. Magnitude pruning

Cách đơn giản và phổ biến là loại trọng số có trị tuyệt đối nhỏ:

$$
s_i=|w_i|.
$$

Chọn ngưỡng $t$ sao cho tỷ lệ phần tử dưới ngưỡng đạt mục tiêu:

$$
M_i=
\begin{cases}
0,&|w_i|\leq t,\\
1,&|w_i|>t.
\end{cases}
$$

Trực giác: trọng số có magnitude nhỏ thường đóng góp ít hơn vào phép biến đổi tuyến tính. Nhưng magnitude nhỏ không bảo đảm không quan trọng; nhiều trọng số nhỏ phối hợp có thể tạo tín hiệu đáng kể.

### 3.3. Global pruning và layer-wise pruning

**Global pruning:** xếp hạng trọng số của nhiều layer chung một danh sách rồi loại những trọng số nhỏ nhất trên toàn mạng.

Ưu điểm:
- Phân bổ sparsity theo importance tương đối giữa layers.
- Layer nhạy có thể giữ lại nhiều trọng số hơn.
- Dễ định nghĩa một target sparsity tổng thể.

Hạn chế:
- Layer có scale hoặc phân phối trọng số khác nhau có thể bị prune quá nhiều.
- Embedding, classifier head hoặc layer đầu/cuối có thể cần ràng buộc riêng.
- Global sparsity không cho biết sparsity từng layer.

**Layer-wise pruning:** chọn tỷ lệ pruning riêng cho từng layer. Có thể dùng cùng tỷ lệ hoặc điều chỉnh theo sensitivity, kích thước và vai trò layer.

Layer-wise dễ kiểm soát nhưng một tỷ lệ đồng đều không nhất thiết tối ưu. Cần đánh giá theo validation và theo cấu trúc model.

### 3.4. Tiêu chí importance khác

| Tiêu chí | Ý tưởng | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Magnitude $|w|$ | Trọng số nhỏ dễ loại | Rẻ, không cần dữ liệu | Không xét trực tiếp loss sensitivity |
| L2/group norm | Xếp hạng nhóm theo norm | Hợp với channel/filter | Norm lớn chưa chắc quan trọng |
| Gradient/Taylor $|w\cdot\nabla_w L|$ | Ước lượng ảnh hưởng loss khi bỏ trọng số | Dùng thông tin dữ liệu | Tốn forward/backward và phụ thuộc batch |
| Activation-based | Xem mức hoạt động của neuron/channel | Có xét input distribution | Activation thấp chưa chắc vô dụng |
| BatchNorm scale | Dùng độ lớn gamma như tín hiệu channel | Thuận tiện với CNN có BN | Không áp dụng trực tiếp cho mọi kiến trúc |
| Random pruning | Loại ngẫu nhiên để làm baseline | Dễ tạo đối chứng | Thường không tối ưu chất lượng |

Importance score chỉ là tiêu chí xếp hạng; phải kiểm tra chất lượng mô hình sau pruning.

### 3.5. One-shot và iterative pruning

**One-shot pruning:** loại một tỷ lệ lớn trong một lần. Nhanh và đơn giản, nhưng có thể gây tổn thất lớn nếu tỷ lệ cao.

**Iterative pruning:** loại một phần, fine-tune, rồi tiếp tục loại thêm. Cách này cho mô hình cơ hội thích nghi dần.

Nếu mỗi vòng loại tỷ lệ $p$ trong số trọng số còn lại, sau $k$ vòng sparsity lý tưởng xấp xỉ:

$$
s_k=1-(1-p)^k.
$$

Ví dụ mỗi vòng prune 20% số trọng số còn lại, sau 3 vòng:

$$
s_3=1-0.8^3=48.8\%.
$$

Đây là công thức lý tưởng khi mỗi vòng áp dụng tỷ lệ trên phần chưa bị prune. API và schedule cụ thể cần kiểm tra để tránh vô tình tính tỷ lệ trên toàn tensor ở mỗi vòng.

### 3.6. Fine-tuning sau pruning

Sau khi loại kết nối, mô hình có thể cần fine-tune:
1. Giữ mask cố định.
2. Huấn luyện lại các trọng số còn sống.
3. Theo dõi validation metric và sparsity.
4. Dừng khi chất lượng ổn định hoặc đạt giới hạn đã định.

Fine-tuning không tự khôi phục các kết nối đã prune nếu mask vẫn được áp dụng. Nếu muốn regrowth, cần thuật toán pruning/regrowth riêng.

## 4. Structured pruning

### 4.1. Định nghĩa

Structured pruning loại bỏ một nhóm tham số theo cấu trúc tensor hoặc kiến trúc:
- Neuron trong MLP.
- Output channel hoặc input channel trong CNN.
- Filter trong convolution.
- Attention head trong Transformer.
- Hidden dimension hoặc block.
- Nhóm feature hoặc projection.

Với nhóm tham số $G_j$, có thể tính importance score:

$$
S_j=\|W_{G_j}\|_p
$$

hoặc một score dựa trên gradient/activation. Sau đó loại bỏ nhóm có score thấp.

### 4.2. Filter pruning trong CNN

Với convolution weight:

$$
W\in\mathbb R^{C_{\mathrm{out}}\times C_{\mathrm{in}}\times K_h\times K_w},
$$

mỗi output filter tương ứng một lát theo chiều $C_{\mathrm{out}}$. Loại filter có thể giảm số output channels, nhưng phải điều chỉnh:
- Bias của convolution.
- BatchNorm parameters và running statistics.
- Input channels của convolution kế tiếp.
- Các nhánh residual, concatenation và projection liên quan.

Chỉ zero filter mà giữ nguyên shape chưa giảm số channel thật.

### 4.3. Neuron pruning trong MLP

Với Linear layer:

$$
W\in\mathbb R^{d_{\mathrm{out}}\times d_{\mathrm{in}}},
$$

- Loại output neuron tương ứng hàng của $W$ và phần tử bias.
- Điều chỉnh cột tương ứng của layer tiếp theo để bỏ feature neuron đó.

Nếu chỉ đặt hàng/cột bằng 0 mà không thay shape, phép nhân ma trận dense vẫn có kích thước cũ.

### 4.4. Attention head pruning

Multi-head attention chia biểu diễn thành nhiều heads. Pruning một head thường cần điều chỉnh:
- Query, key và value projections.
- Head dimension/concatenation.
- Output projection.
- Mask, cache và các thành phần phụ thuộc trong implementation.

Một số implementation có thể mask head nhưng vẫn chạy phép toán với tensor shape cũ. Muốn giảm compute cần compact projections và cập nhật cấu trúc thực tế.

### 4.5. Structured pruning có thể dễ tăng tốc hơn vì sao?

Phần cứng dense thường tối ưu cho tensor có kích thước đều và phép toán dense. Khi giảm channel hoặc neuron thực sự, kernel có ít phép toán hơn và có thể sử dụng implementation dense tối ưu hiện có.

Tuy vậy, giảm kích thước quá nhỏ có thể giảm khả năng tận dụng GPU song song; một số shape mới cũng không phù hợp kernel tối ưu. Do đó latency cần benchmark, không thể suy ra chỉ từ tỷ lệ channel bị loại.

## 5. Semi-structured và block sparsity

### 5.1. N:M sparsity

Semi-structured sparsity áp đặt pattern cố định trong nhóm trọng số. Ví dụ 2:4 sparsity yêu cầu trong mỗi nhóm 4 trọng số theo một trục được quy định, có đúng 2 trọng số khác 0 và 2 trọng số bằng 0.

Pattern này cân bằng giữa:
- Độ thưa của trọng số.
- Cách lưu trữ indices đơn giản hơn.
- Khả năng tận dụng sparse kernels/hardware chuyên dụng.

Không phải mọi GPU, dtype, shape, layer hay runtime đều tăng tốc với 2:4. Cần kiểm tra yêu cầu cụ thể của backend và benchmark end-to-end.

### 5.2. Block sparsity

Block sparsity loại cả block ma trận hoặc tensor thay vì từng phần tử. Ví dụ có thể chia ma trận thành block 16×16 và prune một số block.

Block sparsity tạo cấu trúc đều hơn và có thể phù hợp sparse matrix kernels. Kích thước block ảnh hưởng:
- Tỷ lệ tham số có thể loại.
- Độ mịn của pruning.
- Chi phí index.
- Mức độ hỗ trợ của kernel.

### 5.3. So sánh ba loại

| Loại | Đơn vị loại bỏ | Độ linh hoạt | Khả năng tận dụng phần cứng |
| --- | --- | --- | --- |
| Unstructured | Từng weight | Cao | Cần sparse storage/kernel phù hợp |
| Structured | Channel, neuron, head, block | Theo nhóm cấu trúc | Có thể chạy nhanh bằng dense kernels sau model compaction |
| Semi-structured | Pattern như N:M | Theo pattern cố định | Có thể tăng tốc nếu phần cứng/runtime hỗ trợ đúng pattern |

## 6. PyTorch: unstructured magnitude pruning

### 6.1. Model ví dụ

```python
import torch
import torch.nn as nn
import torch.nn.utils.prune as prune


class SmallCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 32, kernel_size=3, padding=1)
        self.bn1 = nn.BatchNorm2d(32)
        self.conv2 = nn.Conv2d(32, 64, kernel_size=3, padding=1)
        self.bn2 = nn.BatchNorm2d(64)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(64, num_classes)

    def forward(self, x):
        x = torch.relu(self.bn1(self.conv1(x)))
        x = torch.max_pool2d(x, 2)
        x = torch.relu(self.bn2(self.conv2(x)))
        x = self.pool(x).flatten(1)
        return self.classifier(x)
```

### 6.2. Prune từng layer

```python
model = SmallCNN()

prune.l1_unstructured(
    model.conv1,
    name="weight",
    amount=0.30,
)

prune.l1_unstructured(
    model.conv2,
    name="weight",
    amount=0.30,
)
```

PyTorch tạo các thành phần reparameterization:
- weight_orig: tham số gốc được optimizer cập nhật.
- weight_mask: mask nhị phân.
- weight: tensor hiệu dụng được tạo từ weight_orig * weight_mask qua pruning hook.

Trong fine-tuning, mask tiếp tục được áp dụng ở forward, nên các vị trí bị prune vẫn bằng 0 trong tensor hiệu dụng.

### 6.3. Global unstructured pruning

```python
global_model = SmallCNN()  # Ví dụ global độc lập, chưa áp dụng mask ở mục 6.2.

parameters_to_prune = [
    (module, "weight")
    for module in global_model.modules()
    if isinstance(module, (nn.Conv2d, nn.Linear))
]

prune.global_unstructured(
    parameters_to_prune,
    pruning_method=prune.L1Unstructured,
    amount=0.40,
)
```

Đoạn code chọn 40% trọng số theo magnitude trong toàn bộ danh sách layer của global_model. Ví dụ dùng model mới để minh họa một lượt global pruning độc lập với các lượt layer-wise ở mục 6.2. Khi thiết kế iterative pruning, cần theo dõi mask hiện có và xác định rõ tỷ lệ amount được tính trên tổng tensor hay phần weights còn sống theo schedule đã chọn.

### 6.4. Đo sparsity

```python
def module_sparsity(module):
    weight = module.weight.detach()
    zeros = torch.count_nonzero(weight == 0).item()
    return zeros / weight.numel()


def model_weight_sparsity(model):
    total_zeros = 0
    total_elements = 0

    for module in model.modules():
        if isinstance(module, (nn.Conv2d, nn.Linear)):
            weight = module.weight.detach()
            total_zeros += torch.count_nonzero(weight == 0).item()
            total_elements += weight.numel()

    return total_zeros / max(total_elements, 1)


print("conv1 sparsity:", module_sparsity(model.conv1))
print("model sparsity:", model_weight_sparsity(model))
```

Hàm tính trên các Conv2d/Linear weights và tensor hiệu dụng sau mask. Nó không tính bias hoặc BatchNorm parameters. Khi báo cáo, ghi rõ những tensor nào nằm trong mẫu số.

### 6.5. Fine-tune rồi loại bỏ reparameterization

```python
device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
model = model.to(device)

# Tạo optimizer sau khi áp dụng pruning để tham chiếu đúng parameters hiện tại.
optimizer = torch.optim.SGD(
    model.parameters(),
    lr=1e-3,
    momentum=0.9,
    weight_decay=1e-4,
)

# Chạy training loop fine-tuning với train_loader và criterion.
# Sau fine-tuning, chuyển các masks thành zeros cố định trong weight tensors.
for module in model.modules():
    for parameter_name in ("weight", "bias"):
        original_name = f"{parameter_name}_orig"
        if hasattr(module, original_name):
            prune.remove(module, parameter_name)

torch.save(model.state_dict(), "pruned_model_dense.pt")
```

prune.remove gỡ reparameterization và giữ các giá trị đã bị mask thành số 0 trong tensor có shape ban đầu. Nó **không** tự chuyển tensor thành sparse storage và không tự giảm số chiều layer. File lưu sau bước remove thường có cấu trúc state_dict đơn giản hơn, nhưng vẫn là dense tensors cùng shape.

## 7. PyTorch: structured filter pruning

### 7.1. Tạo mask theo output filters

PyTorch cung cấp ln_structured để prune các nhóm theo norm. Với Conv2d, dim=0 tương ứng output filters:

```python
model = SmallCNN()

prune.ln_structured(
    model.conv1,
    name="weight",
    amount=0.25,
    n=2,
    dim=0,
)
```

Thao tác này chọn 25% output filters dựa trên L2 norm theo từng filter và tạo mask cho cả filter. Tensor weight vẫn có shape [out_channels, in_channels, kernel_h, kernel_w].

### 7.2. Xác định các filters được giữ

```python
mask = model.conv1.weight_mask
filter_is_kept = mask.reshape(mask.size(0), -1).any(dim=1)
kept_filter_indices = torch.where(filter_is_kept)[0]

print("kept output channels:", kept_filter_indices.numel())
```

Đây là danh sách output channels được giữ sau structured masking. Để thực sự giảm kích thước model, cần dùng indices này để tạo Conv2d mới có ít output channels hơn và điều chỉnh các layer phụ thuộc.

### 7.3. Vì sao phải model surgery?

Với chuỗi đơn giản:

```text
Conv1 -> BatchNorm1 -> Activation -> Conv2 -> ...
```

Nếu bỏ output channel c của Conv1, cần đồng thời:
1. Bỏ filter c và bias c khỏi Conv1.
2. Bỏ gamma, beta, running mean và running variance tương ứng khỏi BatchNorm1.
3. Bỏ input-channel slice c khỏi weight Conv2.
4. Cập nhật các layer downstream và metadata liên quan.

Với residual addition, hai nhánh phải có số channel tương thích. Với concatenation, cần cập nhật offsets và kích thước input downstream. Với grouped/depthwise convolution, constraints còn chặt hơn.

prune.remove chỉ gỡ mask, không thực hiện các bước tái cấu trúc trên. Có thể dùng dependency-aware pruning library hoặc viết model surgery riêng cho graph kiến trúc; sau khi compact phải kiểm tra output shape, load weights, forward/backward và accuracy.

### 7.4. Phác thảo quy trình compact một CNN

Một quy trình model surgery có thể mô tả như sau:

```text
1. Chọn output channels cần giữ của Conv1.
2. Tạo Conv1_small với out_channels = số channel được giữ.
3. Copy Conv1 weights/bias theo kept_filter_indices.
4. Tạo BatchNorm nhỏ và copy parameters/buffers cùng indices.
5. Tạo Conv2_small với in_channels mới.
6. Copy Conv2 weight theo trục input-channel tương ứng.
7. Cập nhật các nhánh residual/concat và classifier nếu bị ảnh hưởng.
8. Chạy shape checks, forward/backward và đánh giá lại model.
```

Đây là quy trình cho một graph đơn giản; không thể áp dụng máy móc cho mọi kiến trúc. Transformer, residual networks và grouped convolutions cần theo dõi dependency graph chính xác.

## 8. Lập pruning schedule và fine-tuning

### 8.1. Chọn target sparsity

Bắt đầu từ baseline:
- Accuracy/task metrics.
- Parameter count.
- FLOPs/MACs.
- Latency và throughput.
- Peak memory.
- Kích thước artifact.

Sau đó chọn target theo ràng buộc triển khai. Ví dụ cần latency dưới 10 ms hoặc model nhỏ hơn 20 MB; không chọn target sparsity chỉ vì một tỷ lệ đẹp.

### 8.2. Iterative pruning

Một schedule đơn giản:
1. Train model baseline.
2. Prune một phần trọng số/nhóm.
3. Fine-tune vài epoch.
4. Đo validation metric và model size/latency.
5. Lặp đến khi đạt target hoặc quality drop quá ngưỡng.

Có thể giảm dần learning rate khi tăng sparsity. Nếu fine-tune không khôi phục được chất lượng, giảm pruning ratio hoặc thay tiêu chí importance.

### 8.3. Sensitivity analysis theo layer

Thử prune từng layer ở vài tỷ lệ rồi đo metric trên validation. Layer gây suy giảm lớn có thể:
- Giữ lại nhiều trọng số hơn.
- Dùng structured pruning ít mạnh hơn.
- Chọn importance score khác.
- Được loại khỏi pruning scope.

Đây là một cách phân bổ pruning budget theo độ nhạy thay vì áp dụng cùng tỷ lệ lên tất cả layers.

### 8.4. Fine-tuning và retraining

Fine-tuning bắt đầu từ weights đã prune và tiếp tục cập nhật các weights còn lại. Retraining có thể khởi tạo lại hoặc huấn luyện lại theo mask cố định tùy thuật toán. Hai quy trình có chi phí và hành vi khác nhau; cần ghi rõ trong thí nghiệm.

Nếu pruning mask thay đổi trong từng epoch, phải bảo đảm optimizer và scheduler phù hợp với schedule. Nếu dùng regrowth, cần mô tả quy tắc mở lại kết nối.

## 9. Đánh giá pruning đúng cách

### 9.1. Chất lượng dự đoán

Báo các metric phù hợp task:
- Classification: accuracy, macro-F1, AUROC, calibration nếu cần.
- Detection/segmentation: mAP, IoU, Dice.
- Regression: MAE, RMSE, R².
- Language modeling: perplexity và downstream task metrics.
- Audio/time series: metric theo task và subgroup.

So sánh baseline, model sau pruning trước fine-tune và model sau fine-tune để thấy mức phục hồi.

### 9.2. Compression metrics

Báo:
- Tổng parameters và non-zero parameters.
- Sparsity/density toàn model và từng layer.
- Checkpoint size.
- Peak memory khi inference.
- FLOPs/MACs theo cùng một quy ước.
- Latency p50/p95 hoặc median/quantiles.
- Throughput ở batch size mục tiêu.

Không thay parameter count bằng non-zero count mà không ghi rõ. Hai số đo trả lời hai câu hỏi khác nhau.

### 9.3. Đo latency trên GPU

Một benchmark cơ bản cần warm-up, đồng bộ CUDA trước và sau vùng đo:

```python
import time
import torch


@torch.no_grad()
def benchmark_latency(
    model,
    sample_input,
    warmup_steps=50,
    measured_steps=200,
):
    model.eval()

    for _ in range(warmup_steps):
        _ = model(sample_input)

    if sample_input.is_cuda:
        torch.cuda.synchronize(sample_input.device)

    start = time.perf_counter()

    for _ in range(measured_steps):
        _ = model(sample_input)

    if sample_input.is_cuda:
        torch.cuda.synchronize(sample_input.device)

    elapsed = time.perf_counter() - start
    return elapsed / measured_steps
```

Hàm trả average latency mỗi forward trên batch input đã cung cấp. Với đánh giá nghiêm túc, nên đo nhiều lượt độc lập, báo median và p95, cố định batch size, dtype, device, thread count và runtime. Nếu benchmark request đơn, dùng batch size 1; nếu triển khai batch lớn, đo đúng batch mục tiêu.

### 9.4. So sánh công bằng

Để so baseline với pruned model:
- Cùng input shapes và preprocessing.
- Cùng hardware, software/runtime và precision.
- Cùng batch size và concurrency.
- Warm-up giống nhau.
- Đồng bộ CUDA đúng cách.
- Không tính thời gian tải model vào inference latency trừ khi đó là metric cần đo.
- Báo cả quality và speed.

Một model có ít weights hơn nhưng latency không đổi vẫn có thể hữu ích cho storage; nhưng không thể tuyên bố tăng tốc nếu benchmark không xác nhận.

## 10. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Sparsity cao nhưng latency không giảm | Dense kernel vẫn xử lý tensor có shape cũ | Dùng sparse kernel phù hợp hoặc structured model compaction |
| prune.remove xong model vẫn cùng kích thước | Remove chỉ gỡ mask/reparameterization | Tái cấu trúc tensor/layer nếu muốn giảm shape |
| Accuracy giảm mạnh | Pruning ratio quá cao hoặc score kém | Giảm ratio, iterative pruning, fine-tune |
| Một layer gần như bị prune hết | Global threshold không phù hợp scale layer | Layer-wise constraints hoặc sensitivity analysis |
| Structured mask nhưng FLOPs không đổi | Chưa thu nhỏ downstream dimensions | Thực hiện dependency-aware model surgery |
| Checkpoint có weight_orig và weight_mask | Lưu khi pruning reparameterization còn hoạt động | Gọi prune.remove trước export nếu cần dense state_dict |
| Fine-tune không hồi phục | Learning rate, data hoặc mask schedule không phù hợp | Điều chỉnh LR, epochs và pruning schedule |
| Kết quả giữa các lần chạy khác nhau | Seed, data order hoặc nondeterminism | Lưu config, seeds và môi trường |
| Tỷ lệ sparsity báo cáo khó so sánh | Khác tensor scope hoặc tính cả bias ở lần này | Ghi rõ numerator, denominator và tensor scope |
| Model nhỏ hơn nhưng chạy chậm | Kernel shape mới không tối ưu hoặc overhead | Benchmark batch sizes, profile runtime và chọn shape phù hợp |
| Prune residual branch gây lỗi shape | Không cập nhật nhánh skip tương ứng | Theo dõi dependency graph và compact đồng bộ |

## 11. Checklist triển khai

### Trước pruning
- [ ] Lưu baseline checkpoint và config.
- [ ] Đo accuracy/task metrics, parameter count, FLOPs/MACs, latency và memory.
- [ ] Xác định tensor/layer nào được phép prune.
- [ ] Chọn unstructured, structured hay N:M theo backend triển khai.
- [ ] Đặt quality constraints và target deployment metrics.

### Trong pruning
- [ ] Ghi rõ importance score và pruning ratio.
- [ ] Phân biệt global với layer-wise pruning.
- [ ] Kiểm tra sparsity theo từng layer.
- [ ] Dùng iterative schedule nếu one-shot gây suy giảm lớn.
- [ ] Fine-tune với mask được quản lý đúng.
- [ ] Theo dõi validation metric sau mỗi vòng.

### Sau pruning
- [ ] Gỡ reparameterization đúng lúc nếu cần export.
- [ ] Nếu structured, compact các tensor phụ thuộc và kiểm tra shape.
- [ ] Đếm non-zero parameters và dense parameter count riêng.
- [ ] Đo FLOPs/MACs và latency trên phần cứng thật.
- [ ] Đánh giá quality sau fine-tune và trên subgroup.
- [ ] Lưu model, pruning config, mask/indices và benchmark environment.
- [ ] Xác nhận artifact load được trong runtime triển khai.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tính sparsity

Một layer có 250.000 weights, sau pruning còn 75.000 weights khác 0. Tính sparsity và density. Có thể kết luận số tham số dense đã giảm không?

### Bài 2 — Unstructured và structured

Một Conv2D có 64 output channels. Phương pháp A đặt 50% weights riêng lẻ bằng 0. Phương pháp B loại 16 output filters và compact layer tiếp theo. So sánh khả năng giảm dense MACs và những thông tin còn cần đo.

### Bài 3 — Global và layer-wise

Layer A có weight magnitudes nhỏ hơn layer B do scale khác nhau. Global magnitude pruning loại gần hết layer A. Vì sao có thể xảy ra? Đề xuất hai cách hạn chế.

### Bài 4 — PyTorch pruning API

Sau khi gọi l1_unstructured, vì sao state_dict có thể chứa weight_orig và weight_mask? prune.remove làm gì và không làm gì?

### Bài 5 — Structured Conv pruning

Nếu bỏ output channel thứ 5 của Conv1 trong chuỗi Conv1-BatchNorm-Conv2, những tensor/parameters nào cần điều chỉnh để model vẫn chạy đúng?

### Bài 6 — Iterative pruning

Mỗi vòng loại 15% trọng số còn sống. Theo công thức lý tưởng, sau 4 vòng sparsity xấp xỉ bao nhiêu? Nêu một lợi ích của fine-tuning giữa các vòng.

### Bài 7 — N:M sparsity

2:4 sparsity có nghĩa gì? Vì sao pattern này không bảo đảm tăng tốc trên mọi GPU hoặc runtime?

### Bài 8 — Đọc benchmark

Baseline có latency 8 ms và accuracy 92%. Pruned model có latency 7.8 ms, accuracy 91.8%, sparsity 80%. Có thể kết luận pruning đã tăng tốc đáng kể không? Cần bổ sung phép đo nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Density $=75.000/250.000=30\%$; sparsity $=70\%$. Chưa thể kết luận dense parameter count giảm; nếu shape tensor không đổi thì số phần tử dense vẫn là 250.000.

**Bài 2:** A tạo zeros nhưng dense Conv vẫn có shape cũ, nên dense MACs không tự giảm. B giảm output channels và input channels của layer tiếp theo sau compaction, do đó có thể giảm dense MACs. Cần đo accuracy, MACs, memory và latency trên target device.

**Bài 3:** Global ranking so sánh magnitude tuyệt đối giữa layers; layer A có scale nhỏ nên bị loại quá nhiều. Có thể chuẩn hóa importance theo layer, đặt sparsity constraints hoặc dùng sensitivity analysis để phân bổ budget.

**Bài 4:** PyTorch dùng weight_orig làm parameter và weight_mask làm buffer; hook tạo weight hiệu dụng. prune.remove gỡ reparameterization nhưng giữ zeros trong tensor dense cùng shape; nó không tự compact layer hay tạo sparse kernel.

**Bài 5:** Cần bỏ filter và bias của Conv1, bỏ channel tương ứng trong BatchNorm1 parameters/buffers, bỏ input-channel slice tương ứng khỏi Conv2 và cập nhật mọi nhánh downstream phụ thuộc.

**Bài 6:** $s_4=1-0.85^4\approx47.8\%$. Fine-tuning giữa các vòng cho weights còn lại thích nghi dần với kết nối đã loại.

**Bài 7:** Trong mỗi nhóm 4 weights theo pattern được hỗ trợ, giữ 2 weights khác 0 và prune 2 weights. Tăng tốc chỉ xảy ra khi hardware, dtype, tensor layout và runtime/kernel hỗ trợ pattern đó.

**Bài 8:** Chênh lệch 0.2 ms nhỏ và có thể nằm trong noise đo. Cần nhiều lần benchmark, warm-up, đồng bộ GPU, báo median/p95, cố định batch size/runtime và kiểm tra throughput. Sparsity 80% tự nó không chứng minh speedup.

</details>

## 13. Tài liệu tham khảo

- [Learning both Weights and Connections for Efficient Neural Networks](https://arxiv.org/abs/1506.02626): magnitude-based weight pruning và sparse connections.
- [Deep Compression: Compressing Deep Neural Networks with Pruning, Trained Quantization and Huffman Coding](https://arxiv.org/abs/1510.00149): kết hợp pruning, quantization và encoding.
- [Pruning Filters for Efficient ConvNets](https://arxiv.org/abs/1608.08710): structured filter pruning cho convolutional networks.
- [Channel Pruning for Accelerating Very Deep Neural Networks](https://arxiv.org/abs/1707.06168): loại channel để tăng tốc CNN.
- [The Lottery Ticket Hypothesis](https://arxiv.org/abs/1803.03635): sparse subnetworks và khả năng huấn luyện.
- [PyTorch Pruning Tutorial](https://pytorch.org/tutorials/intermediate/pruning_tutorial.html): pruning reparameterization, masks và API.
- [PyTorch torch.nn.utils.prune](https://pytorch.org/docs/stable/nn.utils.prune.html): API unstructured/structured pruning.
- [NVIDIA Structured Sparsity](https://developer.nvidia.com/blog/structured-sparsity-in-the-nvidia-ampere-architecture-and-applications-in-search-engines/): ví dụ hardware-supported structured sparsity.

## Tổng kết

Unstructured pruning loại từng weight và có thể tạo sparsity cao, nhưng tensor dense thường giữ nguyên shape nên latency không tự giảm. Structured pruning loại channel, neuron, filter hoặc head; để giảm dense parameter count và MACs, cần compact kiến trúc cùng tất cả tensor phụ thuộc. Semi-structured patterns như N:M chỉ có lợi khi phần cứng và runtime hỗ trợ.

Một quy trình pruning đáng tin cậy bắt đầu từ baseline, chọn importance score và pruning schedule, fine-tune để phục hồi chất lượng, sau đó export đúng cấu trúc và benchmark trên thiết bị mục tiêu. Luôn báo riêng sparsity, parameter count, MACs, memory, accuracy và latency; không dùng tỷ lệ zero weights làm bằng chứng duy nhất cho hiệu quả nén.

