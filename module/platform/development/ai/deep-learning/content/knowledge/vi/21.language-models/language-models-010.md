# Parameter-efficient fine-tuning với adapter hoặc LoRA

Một mô hình ngôn ngữ lớn thường có hàng triệu đến hàng tỷ tham số. Fine-tuning toàn bộ mô hình cho từng tác vụ có thể tốn nhiều GPU memory, thời gian huấn luyện và dung lượng lưu checkpoint. Khi cần điều chỉnh một mô hình cho nhiều miền dữ liệu hoặc nhiều tác vụ, việc sao chép và lưu toàn bộ trọng số sau mỗi lần fine-tuning còn làm tăng chi phí vận hành.

**Parameter-efficient fine-tuning (PEFT)** là nhóm phương pháp chỉ huấn luyện một phần nhỏ tham số bổ sung hoặc một tập con tham số của mô hình, trong khi phần lớn trọng số pretrained được giữ cố định. Hai cách tiếp cận tiêu biểu là:

- **Adapter:** chèn các module nhỏ có bottleneck vào giữa những thành phần của Transformer. Trọng số gốc được đóng băng; chỉ adapter và thường cả task head được huấn luyện.
- **LoRA (Low-Rank Adaptation):** biểu diễn cập nhật trọng số của một số lớp tuyến tính bằng tích của hai ma trận hạng thấp. Trọng số gốc được đóng băng; chỉ hai ma trận nhỏ được học.

Cả hai giúp tạo bản điều chỉnh nhỏ hơn so với checkpoint fine-tuning toàn phần. Tuy nhiên, chúng khác nhau về vị trí can thiệp, số tham số, chi phí khi inference, cách triển khai và khả năng gộp trọng số. Bài học này thuộc chương **Mô hình ngôn ngữ** của mô-đun **AI_DEEP_LEARNING**, tập trung vào nguyên lý, thiết kế thực nghiệm và triển khai adapter/LoRA trong các mô hình ngôn ngữ dựa trên Transformer.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao fine-tuning toàn phần có chi phí cao và PEFT giảm lượng tham số cần cập nhật.
2. Phân biệt frozen pretrained weights với trainable task-specific parameters.
3. Mô tả cấu trúc bottleneck adapter và vị trí có thể chèn adapter trong Transformer.
4. Suy ra công thức LoRA và số tham số bổ sung theo rank.
5. Giải thích vai trò của rank, alpha, scaling và khởi tạo LoRA.
6. So sánh adapter, LoRA và full fine-tuning về bộ nhớ, latency, lưu trữ và chất lượng.
7. Cài đặt adapter và LoRA tối giản bằng PyTorch.
8. Thiết lập LoRA bằng thư viện PEFT cho mô hình ngôn ngữ.
9. Chọn target modules và cấu hình huấn luyện phù hợp với kiến trúc.
10. Đánh giá PEFT bằng baseline, ablation, nhiều seed và các metric phù hợp.

## 2. Fine-tuning toàn phần và PEFT

### 2.1. Fine-tuning toàn phần

Giả sử mô hình pretrained có tập tham số:

\[
\theta_0=\{W_1,W_2,\ldots,W_n\}.
\]

Fine-tuning toàn phần khởi tạo từ \(\theta_0\), sau đó cập nhật hầu hết hoặc toàn bộ tham số bằng dữ liệu tác vụ:

\[
\theta^*=\arg\min_{\theta}\mathcal L_{\mathrm{task}}(\theta).
\]

Ưu điểm là mô hình có toàn quyền điều chỉnh các trọng số để thích nghi với tác vụ. Hạn chế là:

- Gradient và optimizer state cần bộ nhớ cho nhiều tham số.
- Mỗi tác vụ thường cần lưu một checkpoint đầy đủ.
- Huấn luyện nhiều biến thể của cùng một base model làm tăng dung lượng lưu trữ.
- Với mô hình lớn, chi phí phần cứng và thời gian có thể vượt ngân sách.

### 2.2. Parameter-efficient fine-tuning

PEFT giữ phần lớn tham số pretrained \(\theta_0\) cố định và chỉ học một tập tham số nhỏ \(\phi\):

\[
\theta=\theta_0\ \text{(frozen)},\qquad
\phi^*=\arg\min_{\phi}\mathcal L_{\mathrm{task}}(\theta_0,\phi).
\]

Có thể hình dung:

~~~text
                 Base model pretrained
                 (đóng băng trọng số)
                         │
Input ──────────────────►│
                         ▼
                Biểu diễn trung gian
                         │
             ┌───────────┴───────────┐
             ▼                       ▼
        Adapter modules          LoRA updates
        (nhánh nhỏ học được)    (low-rank weight delta)
             │                       │
             └───────────┬───────────┘
                         ▼
                  Output / task head
                         │
                         ▼
                       Loss
                         │
                  cập nhật phi
             (base weights không đổi)
~~~

Trong quá trình huấn luyện, gradient vẫn phải truyền qua phép tính của base model để cập nhật các module PEFT nằm trước đó trong đồ thị. Tuy nhiên, không cần lưu gradient cho các trọng số base đã đóng băng. Vì vậy, PEFT giảm đáng kể optimizer state và gradient memory, nhưng **không loại bỏ** chi phí lưu trọng số base, activation cần cho backward hoặc chi phí forward.

### 2.3. Những gì thường được huấn luyện

Một cấu hình PEFT có thể huấn luyện:

- Adapter hoặc LoRA parameters.
- Classification/regression head mới.
- Một số embedding hoặc bias nếu phương pháp/cấu hình cho phép.
- Một số layer được mở khóa có chủ đích (partial fine-tuning).

Khi báo cáo số tham số trainable, cần nói rõ task head, embedding hoặc layer nào được mở khóa. Chỉ ghi “train 0,1% parameters” mà không nêu thành phần được tính có thể gây hiểu nhầm.

## 3. Adapter: module bottleneck bổ sung

### 3.1. Ý tưởng

Adapter là module nhỏ được chèn vào một hoặc nhiều vị trí trong mạng pretrained. Adapter thường có cấu trúc bottleneck:

1. Chiếu vector từ chiều lớn \(d\) xuống chiều nhỏ \(r\).
2. Áp dụng activation phi tuyến.
3. Chiếu trở lại chiều \(d\).
4. Kết hợp với đầu vào bằng residual connection.

Với đầu vào \(x\in\mathbb R^d\):

\[
\operatorname{Adapter}(x)
=
x+W_{\mathrm{up}}\,
\sigma(W_{\mathrm{down}}x+b_{\mathrm{down}})
+b_{\mathrm{up}}.
\]

Trong đó:

- \(W_{\mathrm{down}}\in\mathbb R^{r\times d}\): phép chiếu giảm chiều.
- \(W_{\mathrm{up}}\in\mathbb R^{d\times r}\): phép chiếu khôi phục chiều.
- \(r\ll d\): bottleneck dimension.
- \(\sigma\): activation như GELU hoặc ReLU.

Có thể thêm LayerNorm và dropout tùy biến thể adapter. Vị trí normalization, residual và adapter trong Transformer không giống nhau ở mọi kiến trúc; cần mô tả rõ thiết kế đang dùng.

~~~text
Input x (dimension d)
       │
       ├──────────────────────────────┐
       │                              │
       ▼                              │
   LayerNorm (tùy thiết kế)           │
       │                              │
       ▼                              │
 Linear down: d → r                   │
       │                              │
       ▼                              │
   Activation                         │
       │                              │
       ▼                              │
 Linear up: r → d                     │
       │                              │
       ▼                              │
    Dropout                           │
       │                              │
       └────────────── + ◄────────────┘
                      │
                      ▼
                   Output
~~~

Adapter học một phép biến đổi nhỏ trên biểu diễn đã được base model tạo ra. Nhờ residual connection, adapter có thể điều chỉnh biểu diễn trong khi vẫn giữ đường truyền trực tiếp từ mô hình gốc.

### 3.2. Vị trí chèn adapter

Trong Transformer, adapter có thể được chèn:

- Sau self-attention sublayer.
- Sau feed-forward network (FFN/MLP).
- Sau cả attention và FFN.
- Ở một số layer được chọn thay vì mọi layer.
- Ở encoder, decoder hoặc cả hai tùy tác vụ.

Một số thiết kế adapter dùng một module sau mỗi sublayer; một số dùng ít adapter hơn để giảm tham số và chi phí inference. Vì vậy, “adapter” không phải một cấu trúc duy nhất. Khi tái lập, cần ghi số adapter mỗi block, vị trí, bottleneck dimension, activation, normalization và dropout.

### 3.3. Số tham số adapter

Bỏ qua bias và normalization, một bottleneck adapter có:

\[
P_{\mathrm{adapter}}=dr+rd=2dr.
\]

Nếu có bias ở cả hai linear:

\[
P_{\mathrm{adapter}}=2dr+r+d.
\]

Nếu có \(L\) Transformer blocks và mỗi block chứa \(m\) adapter:

\[
P_{\mathrm{total}}\approx Lm(2dr+r+d).
\]

Ví dụ, với \(d=1024\), bottleneck \(r=64\), một adapter không tính bias có:

\[
2\times1024\times64=131\,072
\]

tham số. Nếu dùng hai adapter ở mỗi block và có 24 block, tổng tham số adapter xấp xỉ:

\[
24\times2\times131\,072=6\,291\,456.
\]

Đây là phép tính minh họa. Số thực tế phụ thuộc bias, LayerNorm, vị trí, số adapter và kiến trúc cụ thể.

### 3.4. Ưu điểm và hạn chế

Ưu điểm:

- Có thể thêm adapter mà không thay đổi trọng số base.
- Mỗi tác vụ có thể lưu một bộ adapter riêng.
- Adapter có thể biểu diễn biến đổi phi tuyến ở không gian hidden.
- Có thể chọn chèn ở một số layer để điều chỉnh chi phí.

Hạn chế:

- Adapter làm tăng số phép tính và có thể tăng latency do thêm module vào đường forward.
- Cần thay đổi cấu trúc model hoặc dùng framework hỗ trợ adapter.
- Nếu có nhiều adapter, việc quản lý vị trí và cấu hình trở nên phức tạp.
- Bottleneck dimension quá nhỏ có thể hạn chế khả năng thích nghi; quá lớn làm giảm lợi ích tiết kiệm tham số.

## 4. LoRA: cập nhật trọng số bằng ma trận hạng thấp

### 4.1. Ý tưởng

LoRA không chèn một module bottleneck vào hidden stream theo cách adapter thường làm. Thay vào đó, LoRA biểu diễn **phần cập nhật của trọng số tuyến tính** bằng tích của hai ma trận có rank thấp.

Giả sử lớp tuyến tính pretrained có:

\[
y=W_0x,
\qquad W_0\in\mathbb R^{d_{\mathrm{out}}\times d_{\mathrm{in}}}.
\]

Full fine-tuning sẽ cập nhật trực tiếp \(W_0\). LoRA giữ \(W_0\) cố định và thêm:

\[
\Delta W=BA,
\]

với:

\[
A\in\mathbb R^{r\times d_{\mathrm{in}}},
\qquad
B\in\mathbb R^{d_{\mathrm{out}}\times r},
\qquad
r\ll\min(d_{\mathrm{in}},d_{\mathrm{out}}).
\]

Khi đó:

\[
\boxed{
y=W_0x+\frac{\alpha}{r}BAx
}
\]

Trong công thức trên, \(\alpha/r\) là scaling thường dùng trong LoRA gốc. Một số biến thể thay đổi scaling, ví dụ rank-stabilized LoRA; khi triển khai cần ghi rõ biến thể.

### 4.2. Sơ đồ LoRA

~~~text
                  Input x
                  /     \
                 /       \
                ▼         ▼
          Frozen W0      Trainable A
                │         │
                │         ▼
                │      dimension r
                │         │
                │         ▼
                │    Trainable B
                │         │
                │         ▼
                │      scale alpha/r
                │         │
                └───── + ◄┘
                      │
                      ▼
                   Output y
~~~

Nhánh base thực hiện phép biến đổi đã học trước. Nhánh LoRA học một hiệu chỉnh có rank thấp. Vì chỉ hai ma trận nhỏ được cập nhật, số tham số trainable có thể nhỏ hơn rất nhiều so với số phần tử của \(W_0\).

### 4.3. Số tham số LoRA

Một ma trận LoRA có:

\[
P_{\mathrm{LoRA}}=rd_{\mathrm{in}}+d_{\mathrm{out}}r
=r(d_{\mathrm{in}}+d_{\mathrm{out}}).
\]

Với ma trận vuông \(d\times d\):

\[
P_{\mathrm{LoRA}}=2rd.
\]

So với \(d^2\) tham số của ma trận gốc, tỷ lệ tham số bổ sung là:

\[
\frac{2rd}{d^2}=\frac{2r}{d}.
\]

Ví dụ, \(d=4096\), \(r=8\):

\[
P_{\mathrm{LoRA}}=2\times4096\times8=65\,536,
\]

so với:

\[
P_{\mathrm{base}}=4096^2=16\,777\,216.
\]

Nhánh LoRA chỉ có khoảng 0,39% số tham số của ma trận vuông gốc. Tỷ lệ này chỉ tính một ma trận được gắn LoRA; tổng số tham số phụ thuộc số layer và số target modules.

### 4.4. LoRA cho nhiều projection trong Transformer

Trong một Transformer, các phép chiếu tuyến tính thường gồm:

- Query projection \(W_Q\).
- Key projection \(W_K\).
- Value projection \(W_V\).
- Output projection \(W_O\).
- Các projection trong FFN/MLP như gate, up và down.

LoRA có thể áp dụng lên một tập con hoặc nhiều projection. Với một số mô hình ngôn ngữ, cấu hình chỉ gắn LoRA vào Q và V để tiết kiệm tham số; cấu hình khác gắn vào Q/K/V/O hoặc các linear trong MLP để tăng khả năng thích nghi.

Không có target module tối ưu cho mọi model. Tên module có thể là `q_proj`, `v_proj`, `query`, `value`, `c_attn`, `Wqkv` hoặc tên riêng của kiến trúc. Cần kiểm tra model thực tế trước khi cấu hình.

### 4.5. Rank, alpha và dropout

Ba hyperparameter thường gặp:

- **Rank \(r\):** kích thước không gian hạng thấp. Rank cao tăng khả năng biểu diễn và số tham số.
- **Alpha \(\alpha\):** hệ số điều chỉnh độ lớn nhánh LoRA.
- **LoRA dropout:** dropout áp dụng lên đầu vào nhánh LoRA khi huấn luyện để regularize.

Với scaling \(\alpha/r\), tăng rank mà giữ alpha cố định làm thay đổi hệ số scaling. Vì vậy, khi so sánh rank, cần quyết định giữ alpha hay giữ tỷ lệ alpha/r cố định và ghi rõ trong thí nghiệm.

Rank thấp hơn thường tiết kiệm bộ nhớ và lưu trữ hơn, nhưng có thể thiếu năng lực thích nghi cho tác vụ phức tạp. Rank cao hơn không bảo đảm chất lượng tốt hơn; nó có thể tăng overfitting hoặc chi phí mà không cải thiện metric.

### 4.6. Khởi tạo LoRA

Một cách khởi tạo phổ biến:

- \(A\) được khởi tạo ngẫu nhiên theo một phương pháp phù hợp.
- \(B\) được khởi tạo bằng 0.

Khi đó:

\[
\Delta W=BA=0
\]

ở bước đầu. Do đó, khi bắt đầu huấn luyện, lớp LoRA cho đầu ra bằng lớp base (bỏ qua dropout và các thành phần khác). Trong quá trình tối ưu, \(B\) và \(A\) học hiệu chỉnh cần thiết.

Khởi tạo này giúp mô hình bắt đầu gần đúng hành vi pretrained, giảm nguy cơ làm thay đổi đầu ra đột ngột ngay khi gắn adapter LoRA.

## 5. So sánh adapter, LoRA và full fine-tuning

| Tiêu chí | Full fine-tuning | Adapter | LoRA |
|---|---|---|---|
| Trọng số base | Thường được cập nhật | Đóng băng | Đóng băng |
| Tham số trainable | Phần lớn/toàn bộ | Module adapter và head | Ma trận A/B và head nếu có |
| Vị trí can thiệp | Trực tiếp vào trọng số gốc | Chèn module vào hidden stream | Thêm cập nhật vào linear weights |
| Số tham số bổ sung | Gần bằng toàn bộ model | Phụ thuộc bottleneck và số vị trí | Phụ thuộc rank và target modules |
| Latency inference | Không có module phụ nếu chỉ lưu model đã fine-tune | Có thể tăng do module phụ | Có thể merge vào trọng số base |
| Checkpoint theo tác vụ | Thường lớn | Thường nhỏ hơn base nhiều | Thường rất nhỏ so với base |
| Đa tác vụ | Lưu nhiều bản model đầy đủ | Có thể đổi adapter theo tác vụ | Có thể đổi LoRA adapter theo tác vụ |
| Triển khai | Đơn giản về cấu trúc model sau fine-tune | Cần giữ/chạy module adapter | Có thể chạy nhánh LoRA hoặc merge |
| Mức linh hoạt | Cao | Cao, biến đổi phi tuyến | Hiệu chỉnh tuyến tính hạng thấp |

### 5.1. Khi nào cân nhắc adapter?

Adapter phù hợp khi:

- Muốn giữ nguyên base model và gắn các module riêng cho từng tác vụ.
- Muốn học biến đổi phi tuyến trên hidden representation.
- Hạ tầng hiện tại hỗ trợ adapter hoặc có thể chỉnh cấu trúc model.
- Có thể chấp nhận thêm phép tính ở inference.

### 5.2. Khi nào cân nhắc LoRA?

LoRA phù hợp khi:

- Muốn giảm mạnh số tham số trainable.
- Muốn fine-tune các projection tuyến tính trong Transformer.
- Muốn lưu một adapter nhỏ cho mỗi tác vụ hoặc miền dữ liệu.
- Cần khả năng merge trọng số để inference không phải chạy nhánh LoRA riêng.
- Muốn kết hợp với quantization trong cấu hình QLoRA.

### 5.3. Khi nào vẫn nên full fine-tuning?

Full fine-tuning có thể phù hợp khi:

- Có đủ dữ liệu, compute và ngân sách bộ nhớ.
- Tác vụ cần điều chỉnh rộng trên nhiều thành phần của mô hình.
- PEFT đã được thử có kiểm soát nhưng không đạt chất lượng yêu cầu.
- Cần baseline mạnh để xác định mức suy giảm chất lượng do giới hạn tham số.

PEFT không phải lúc nào cũng đạt chất lượng ngang full fine-tuning. Cần đánh giá bằng dữ liệu và metric của tác vụ thực tế.

## 6. Bộ nhớ, lưu trữ và latency

### 6.1. Bộ nhớ huấn luyện

Bộ nhớ huấn luyện thường gồm:

1. Trọng số model.
2. Gradient.
3. Optimizer state.
4. Activation cần cho backward.
5. Temporary buffers và workspace của kernel.

PEFT giảm gradient và optimizer state cho phần lớn trọng số frozen. Nhưng base model vẫn phải nằm trong bộ nhớ để thực hiện forward. Activation vẫn cần được giữ hoặc tái tính toán để truyền gradient về các module PEFT ở những layer trước.

Vì vậy, giảm tỷ lệ trainable parameters xuống 1% không có nghĩa tổng GPU memory giảm 99%.

### 6.2. Lưu trữ checkpoint

Giả sử base model có kích thước nhiều GB. Một LoRA adapter chỉ lưu các ma trận A/B và cấu hình; adapter có thể nhỏ hơn nhiều so với base model. Khi triển khai, cần có cả base model tương thích và adapter tương ứng.

Nên lưu kèm:

- Base model ID và revision/hash.
- PEFT method và cấu hình.
- Rank, alpha, dropout, target modules.
- Tokenizer ID/revision và normalization.
- Dataset revision, split và preprocessing.
- Training hyperparameters, seed và framework version.

Nếu chỉ có file adapter mà không biết base model nào được dùng, việc nạp lại có thể sai hoặc không tái lập được.

### 6.3. Latency inference

- Adapter thường thêm module vào forward path, nên có thể tăng latency.
- LoRA có thể chạy nhánh A/B song song với base linear.
- Với linear layer tương thích, LoRA có thể merge:
  \[
  W_{\mathrm{merged}}=W_0+\frac{\alpha}{r}BA.
  \]
  Sau merge, inference dùng một trọng số tổng hợp và không cần nhánh LoRA riêng.
- Nếu cần thay đổi adapter động giữa các tác vụ, giữ adapter tách riêng có thể thuận tiện hơn merge.

Merge/unmerge cần kiểm tra chính xác orientation của trọng số và kiến trúc linear. Không phải mọi module hoặc quantized layer đều hỗ trợ merge theo cùng cách.

## 7. Cài đặt bottleneck adapter bằng PyTorch

Ví dụ dưới đây minh họa adapter residual với LayerNorm trước bottleneck. Đây là một thiết kế cơ bản; vị trí norm và residual có thể khác trong các biến thể adapter.

~~~python
import torch
import torch.nn as nn


class BottleneckAdapter(nn.Module):
    def __init__(self, hidden_size, bottleneck_size, dropout=0.1):
        super().__init__()
        self.norm = nn.LayerNorm(hidden_size)
        self.down = nn.Linear(hidden_size, bottleneck_size)
        self.activation = nn.GELU()
        self.up = nn.Linear(bottleneck_size, hidden_size)
        self.dropout = nn.Dropout(dropout)

        # Bắt đầu gần identity: nhánh adapter ban đầu bằng 0.
        nn.init.zeros_(self.up.weight)
        nn.init.zeros_(self.up.bias)

    def forward(self, x):
        residual = self.up(
            self.activation(
                self.down(self.norm(x))
            )
        )
        return x + self.dropout(residual)


batch, length, hidden = 2, 12, 768
x = torch.randn(batch, length, hidden)

adapter = BottleneckAdapter(
    hidden_size=hidden,
    bottleneck_size=48,
    dropout=0.1,
)

y = adapter(x)
print(y.shape)  # (2, 12, 768)
~~~

Để chỉ huấn luyện adapter trong một mô hình đã có, đóng băng base model trước rồi thêm adapter vào các vị trí đã chọn. Optimizer chỉ nhận các tham số có `requires_grad=True`.

~~~python
for parameter in base_model.parameters():
    parameter.requires_grad = False

# Giả sử adapters là ModuleList đã được chèn vào model.
for parameter in adapters.parameters():
    parameter.requires_grad = True

trainable_parameters = [
    p for p in model.parameters() if p.requires_grad
]
optimizer = torch.optim.AdamW(
    trainable_parameters,
    lr=1e-3,
)
~~~

Ví dụ trên chỉ mô tả nguyên tắc quản lý tham số. Trong một Transformer hoàn chỉnh, cần tích hợp adapter vào forward của từng block, bảo đảm hidden dimension khớp và chỉ mở khóa đúng module cần huấn luyện.

## 8. Cài đặt LoRA tối giản bằng PyTorch

### 8.1. Một lớp Linear có nhánh LoRA

~~~python
import math
import torch
import torch.nn as nn


class LoRALinear(nn.Module):
    def __init__(
        self,
        base_layer,
        rank=8,
        alpha=16,
        dropout=0.0,
    ):
        super().__init__()

        if not isinstance(base_layer, nn.Linear):
            raise TypeError("Ví dụ này chỉ hỗ trợ nn.Linear")

        self.base = base_layer
        self.rank = rank
        self.scaling = alpha / rank
        self.dropout = nn.Dropout(dropout)

        in_features = base_layer.in_features
        out_features = base_layer.out_features

        # Đóng băng trọng số pretrained.
        for parameter in self.base.parameters():
            parameter.requires_grad = False

        self.lora_A = nn.Linear(
            in_features, rank, bias=False
        )
        self.lora_B = nn.Linear(
            rank, out_features, bias=False
        )

        nn.init.kaiming_uniform_(self.lora_A.weight, a=math.sqrt(5))
        nn.init.zeros_(self.lora_B.weight)

    def forward(self, x):
        base_output = self.base(x)
        lora_output = self.lora_B(
            self.lora_A(self.dropout(x))
        )
        return base_output + self.scaling * lora_output


base = nn.Linear(32, 64)
layer = LoRALinear(base, rank=4, alpha=8, dropout=0.05)

x = torch.randn(2, 10, 32)
y = layer(x)

print(y.shape)  # (2, 10, 64)
print("base trainable:", any(p.requires_grad for p in layer.base.parameters()))
print("LoRA trainable:", sum(p.numel() for p in layer.parameters() if p.requires_grad))
~~~

Lớp minh họa này dùng quy ước ma trận của `nn.Linear` và không xử lý mọi kiến trúc linear tùy biến. Một số model dùng `Conv1D`, fused QKV projection, tensor parallelism hoặc trọng số có orientation khác. Trong trường hợp đó, nên dùng thư viện tương thích kiến trúc hoặc viết lớp wrapper riêng sau khi xác minh shape.

### 8.2. Kiểm tra khởi tạo

Vì ma trận B khởi tạo bằng 0, nhánh LoRA ban đầu tạo hiệu chỉnh bằng 0:

~~~python
base = nn.Linear(16, 16)
layer = LoRALinear(base, rank=4, alpha=8)

x = torch.randn(3, 16)

with torch.no_grad():
    expected = layer.base(x)
    actual = layer(x)

assert torch.allclose(expected, actual)
~~~

Đây là kiểm tra tính chất khởi tạo trong ví dụ tối giản. Trong huấn luyện thật, dropout chỉ hoạt động ở chế độ train và cần xét cả dtype, device cùng các thành phần khác của mô hình.

## 9. Dùng LoRA với thư viện PEFT

Thư viện PEFT cung cấp cách gắn LoRA vào nhiều kiến trúc Hugging Face Transformers. Ví dụ dưới đây minh họa cấu hình cho causal language model. Tên `target_modules` phải được điều chỉnh theo đúng model.

### 9.1. Tạo model và LoRA config

~~~python
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import LoraConfig, TaskType, get_peft_model

model_name = "ten-checkpoint-da-chon"

tokenizer = AutoTokenizer.from_pretrained(model_name)
base_model = AutoModelForCausalLM.from_pretrained(
    model_name,
    torch_dtype=torch.float16,
)

lora_config = LoraConfig(
    task_type=TaskType.CAUSAL_LM,
    r=8,
    lora_alpha=16,
    lora_dropout=0.05,
    target_modules=["q_proj", "v_proj"],
    bias="none",
)

model = get_peft_model(base_model, lora_config)
model.print_trainable_parameters()
~~~

`ten-checkpoint-da-chon` là giá trị cần thay bằng checkpoint thực tế. Ví dụ `q_proj` và `v_proj` thường gặp ở một số kiến trúc decoder, nhưng không phải tên module phổ quát. Nếu model dùng tên khác, PEFT có thể báo không tìm thấy target modules hoặc gắn sai tập layer.

### 9.2. Kiểm tra target modules trước khi huấn luyện

Có thể liệt kê các module tuyến tính để xác định tên cần gắn LoRA:

~~~python
for name, module in base_model.named_modules():
    if isinstance(module, torch.nn.Linear):
        print(name, module.in_features, module.out_features)
~~~

Với mô hình dùng lớp tuyến tính tùy biến, `isinstance(module, nn.Linear)` có thể không liệt kê đủ. Cần kiểm tra đúng kiến trúc và tài liệu checkpoint.

### 9.3. Vòng lặp huấn luyện minh họa

Giả sử mỗi batch đã được tokenizer và có `input_ids`, `attention_mask`, `labels`. Với causal LM, labels thường được đặt bằng `-100` ở các vị trí không tính loss; mô hình causal LM tiêu chuẩn tự dịch logits và labels nội bộ theo quy ước của nó.

~~~python
import torch

device = "cuda" if torch.cuda.is_available() else "cpu"
model.to(device)
model.train()

optimizer = torch.optim.AdamW(
    [p for p in model.parameters() if p.requires_grad],
    lr=2e-4,
)

for batch in train_loader:
    batch = {
        key: value.to(device)
        for key, value in batch.items()
    }

    optimizer.zero_grad(set_to_none=True)

    outputs = model(
        input_ids=batch["input_ids"],
        attention_mask=batch.get("attention_mask"),
        labels=batch["labels"],
    )
    loss = outputs.loss

    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        [p for p in model.parameters() if p.requires_grad],
        max_norm=1.0,
    )
    optimizer.step()
~~~

Đây là khung huấn luyện, không phải pipeline dữ liệu hoàn chỉnh. Cần xác định collator, padding, label masking, mixed precision, scheduler, gradient accumulation, checkpointing và evaluation phù hợp với kích thước mô hình/phần cứng. Không nên giả định mọi causal LM đều dùng cùng quy ước labels hoặc tokenizer.

### 9.4. Lưu và nạp adapter

Với PEFT model, có thể lưu adapter riêng:

~~~python
model.save_pretrained("output/lora-adapter")
tokenizer.save_pretrained("output/lora-adapter")
~~~

Khi nạp lại, trước hết tải đúng base model rồi gắn adapter:

~~~python
from transformers import AutoModelForCausalLM
from peft import PeftModel

base_model = AutoModelForCausalLM.from_pretrained(
    model_name,
    torch_dtype=torch.float16,
)

model = PeftModel.from_pretrained(
    base_model,
    "output/lora-adapter",
)
~~~

Adapter checkpoint không thay thế base model. Cần lưu base model ID/revision tương ứng để nạp lại đúng.

### 9.5. Merge LoRA

Nếu muốn tạo model inference với trọng số đã gộp, PEFT hỗ trợ merge trong các cấu hình tương thích:

~~~python
merged_model = model.merge_and_unload()
merged_model.save_pretrained("output/merged-model")
~~~

Merge làm mất cấu trúc adapter tách riêng trong model đã xuất. Nên giữ bản adapter riêng nếu cần đổi adapter, tiếp tục huấn luyện hoặc so sánh nhiều tác vụ. Một số kiểu quantization/layer hoặc cấu hình đặc biệt không hỗ trợ merge theo cách thông thường; cần kiểm tra trước khi xuất.

## 10. QLoRA và huấn luyện với base model lượng tử hóa

QLoRA kết hợp LoRA với base model được lượng tử hóa để giảm bộ nhớ lưu trọng số pretrained. Trong thiết kế phổ biến, base model được lưu ở 4-bit, còn LoRA adapter được huấn luyện ở độ chính xác cao hơn.

Một số thành phần thường được nhắc đến:

- 4-bit quantization, thường dùng định dạng NF4 cho trọng số có phân phối gần chuẩn.
- Double quantization để giảm thêm bộ nhớ lưu quantization constants.
- Paged optimizer để xử lý áp lực bộ nhớ trong một số cấu hình.
- LoRA adapters là phần tham số được cập nhật.

QLoRA không có nghĩa mọi phép tính đều thực hiện ở 4-bit. Trong forward, trọng số lượng tử hóa được sử dụng qua kernel hỗ trợ và có thể được chuyển đổi/giải lượng tử trong phép tính. Chi tiết phụ thuộc thư viện, phần cứng và backend.

QLoRA hữu ích khi base model quá lớn so với bộ nhớ GPU hiện có. Tuy nhiên, cần đo chất lượng và tốc độ thực tế, kiểm tra hỗ trợ phần cứng, dtype, quantization backend và khả năng nạp/merge adapter. Không nên so sánh QLoRA với LoRA thường mà thay đổi đồng thời dataset, batch size, số bước và precision.

## 11. Chọn cấu hình PEFT theo bài toán

### 11.1. Rank và bottleneck dimension

Rank LoRA và bottleneck dimension của adapter đều kiểm soát kích thước nhánh học được, nhưng không hoàn toàn tương đương:

- LoRA rank giới hạn hạng của cập nhật ma trận trọng số.
- Adapter bottleneck giới hạn chiều biểu diễn trung gian của module phi tuyến.

Không nên so sánh hai con số rank như thể chúng biểu thị cùng năng lực. Cần so sánh theo tổng trainable parameters, FLOPs/latency và metric downstream.

### 11.2. Target modules của LoRA

Một số chiến lược:

| Target modules | Đặc điểm |
|---|---|
| Q, V | Cấu hình gọn thường dùng làm baseline |
| Q, K, V, O | Điều chỉnh rộng hơn trong attention |
| Attention và MLP | Bao phủ nhiều phép chiếu hơn, tăng tham số |
| Một số layer sâu | Giảm chi phí, có thể hạn chế khả năng thích nghi |
| Tất cả linear tương thích | Mức can thiệp rộng, cần kiểm soát ngân sách |

Để chọn target modules, nên bắt đầu với cấu hình nhỏ, kiểm tra số tham số thực tế, sau đó mở rộng từng nhóm module theo ablation.

### 11.3. Learning rate và số bước

PEFT chỉ cập nhật ít tham số nên learning rate phù hợp có thể khác full fine-tuning. Tuy vậy, không có một learning rate chuẩn cho mọi mô hình. Cần tìm kiếm trên validation, giữ cùng protocol và tránh dùng test để chọn hyperparameter.

Các biến quan trọng gồm:

- Learning rate và scheduler.
- Warmup ratio/steps.
- Batch size và gradient accumulation.
- Sequence length và truncation.
- Number of epochs hoặc total optimizer steps.
- Weight decay.
- LoRA dropout hoặc adapter dropout.
- Rank, alpha hoặc bottleneck dimension.
- Seed và precision.

### 11.4. Chọn adapter hay LoRA

| Điều kiện dự án | Hướng thử nghiệm ban đầu |
|---|---|
| Muốn thêm nhánh phi tuyến trên hidden representation | Bottleneck adapter |
| Muốn thay đổi tuyến tính nhỏ trên attention/MLP projections | LoRA |
| Cần merge để giảm overhead inference | LoRA, nếu layer tương thích |
| Cần module riêng có thể thay theo tác vụ | Adapter hoặc LoRA |
| GPU memory rất hạn chế | LoRA/QLoRA; cân nhắc checkpointing và batch |
| Muốn baseline so sánh với full fine-tuning | Chạy full FT nếu ngân sách cho phép |

Đây là gợi ý thiết kế thí nghiệm, không phải quy tắc bảo đảm kết quả tốt hơn.

## 12. Đánh giá PEFT một cách công bằng

### 12.1. Baseline cần có

Một thí nghiệm có ý nghĩa nên có ít nhất:

1. Base model pretrained không fine-tune.
2. Full fine-tuning nếu ngân sách cho phép, hoặc một baseline partial fine-tuning được mô tả rõ.
3. Adapter với cấu hình được ghi đầy đủ.
4. LoRA với rank/alpha/target modules được ghi đầy đủ.
5. QLoRA nếu mục tiêu là đánh giá huấn luyện trong giới hạn GPU memory.

Không nên chỉ so sánh adapter và LoRA bằng một metric duy nhất mà bỏ qua chi phí và protocol.

### 12.2. Metric chất lượng

Chọn metric theo tác vụ:

| Tác vụ | Metric có thể dùng |
|---|---|
| Phân loại văn bản | Accuracy, macro-F1, precision, recall |
| Trích xuất thực thể | Entity-level precision/recall/F1 |
| Sinh văn bản | Perplexity, exact match hoặc đánh giá theo rubric phù hợp |
| Hỏi đáp | Exact match, token F1 hoặc metric tác vụ |
| Dịch máy | BLEU, chrF hoặc metric phù hợp corpus |
| Instruction following | Bộ đánh giá chuẩn, rubric người đánh giá và phân tích lỗi |

Perplexity chỉ có ý nghĩa khi tokenizer, cách tính loss, tập đánh giá và masking được xác định nhất quán. Không nên so perplexity giữa hai tokenizer khác nhau mà không giải thích khác biệt.

### 12.3. Metric hiệu quả

Ngoài chất lượng, đo:

- Trainable parameter count và tỷ lệ so với base model.
- Kích thước adapter checkpoint.
- Peak GPU memory trong train và inference.
- Thời gian train và số optimizer steps.
- Throughput (tokens/second).
- Latency theo batch size và sequence length.
- Kích thước model sau merge.
- Chi phí lưu trữ khi có nhiều tác vụ.

Đo latency trên cùng phần cứng, cùng dtype, cùng batch/sequence length và warm-up. Đồng bộ GPU khi đo thời gian để tránh chỉ đo thời gian enqueue kernel.

### 12.4. Ablation có kiểm soát

Có thể thay đổi lần lượt:

- LoRA rank: ví dụ 4, 8, 16.
- Target modules: Q/V so với Q/K/V/O.
- Alpha/rank scaling.
- LoRA dropout.
- Adapter bottleneck dimension.
- Số layer có adapter/LoRA.
- Có/không merge khi benchmark inference.

Giữ cố định base checkpoint, dataset split, preprocessing, seed (hoặc chạy nhiều seed), optimizer protocol, số bước và precision. Nếu thay nhiều yếu tố cùng lúc, khó xác định yếu tố tạo ra khác biệt.

## 13. Các lỗi thường gặp

**Tưởng PEFT không cần lưu base model.** Adapter chỉ lưu phần cập nhật nhỏ; cần base model tương thích để tái tạo mô hình đầy đủ.

**Đếm tham số trainable không chính xác.** Có thể vô tình để embedding, LM head hoặc bias được mở khóa. Hãy đếm trực tiếp các tham số có `requires_grad=True`.

**Chọn target modules theo tên của model khác.** Tên projection khác nhau giữa kiến trúc; cần liệt kê module thực tế và xác nhận adapter được gắn vào đúng layer.

**Đặt LoRA B không bằng 0 nhưng vẫn kỳ vọng output ban đầu giống base.** Nếu cả hai ma trận tạo delta khác 0, đầu ra ban đầu có thể thay đổi. Kiểm tra quy tắc khởi tạo đang dùng.

**Nhầm rank với số head attention.** LoRA rank là hạng của cập nhật trọng số; số head là cấu trúc chia attention. Hai hyperparameter có vai trò khác nhau.

**Cho rằng rank càng lớn càng tốt.** Rank cao tăng năng lực và chi phí; có thể không cải thiện validation hoặc gây overfit.

**Cho rằng PEFT giảm mọi loại bộ nhớ theo tỷ lệ trainable parameters.** Base weights và activation vẫn cần cho forward/backward. Cần đo peak memory thực tế.

**So sánh adapter và LoRA chỉ theo số tham số.** Adapter có thể thêm latency trong forward; LoRA có thể merge. Cần đo cả latency và chất lượng.

**Merge LoRA rồi xóa adapter gốc.** Giữ checkpoint adapter riêng để có thể tái lập, thay đổi base revision hoặc tiếp tục huấn luyện.

**Dùng tokenizer hoặc preprocessing khác với base model.** Token ID và phân phối đầu vào có thể thay đổi, khiến kết quả fine-tuning không còn tương thích.

**Đánh giá trên test nhiều lần để chọn rank.** Điều chỉnh hyperparameter theo test làm rò rỉ thông tin đánh giá. Dùng validation để chọn cấu hình và giữ test cho đánh giá cuối.

**Bỏ qua license và quyền sử dụng base model/dữ liệu.** PEFT không thay đổi nghĩa vụ license của base model hoặc dữ liệu huấn luyện.

## 14. Bài tập thực hành

### Bài 1. Tính số tham số LoRA

Một lớp linear có \(d_{\mathrm{in}}=2048\), \(d_{\mathrm{out}}=2048\), LoRA rank \(r=8\).

1. Có bao nhiêu tham số trong ma trận base?
2. Có bao nhiêu tham số LoRA A và B?
3. Tỷ lệ số tham số LoRA so với base là bao nhiêu phần trăm (bỏ qua bias)?

### Bài 2. Tính số tham số adapter

Một adapter có hidden dimension \(d=768\), bottleneck \(r=32\), hai linear có bias.

1. Tính số tham số down projection.
2. Tính số tham số up projection.
3. Tính tổng tham số một adapter.
4. Nếu chèn 2 adapter trong mỗi block của 12 block, tổng tham số adapter là bao nhiêu?

### Bài 3. Phân tích khởi tạo LoRA

Giải thích vì sao khởi tạo ma trận B bằng 0 làm cho \(\Delta W=BA\) bằng 0 lúc đầu. Điều này giúp gì khi gắn LoRA vào một base model đã pretrained?

### Bài 4. Chọn target modules

Bạn fine-tune một decoder-only Transformer cho phân loại hướng dẫn và muốn bắt đầu với cấu hình LoRA nhỏ. Hãy đề xuất một cấu hình target modules ban đầu, các hyperparameter cần ghi và cách mở rộng qua ablation.

### Bài 5. Phân tích ngân sách bộ nhớ

Một nhóm giảm trainable parameters từ 100% xuống 1% nhưng peak GPU memory chỉ giảm một phần. Giải thích vì sao điều này vẫn hợp lý. Nêu ít nhất ba thành phần bộ nhớ còn tồn tại khi dùng PEFT.

### Bài 6. Thiết kế benchmark adapter và LoRA

Bạn cần chọn adapter hay LoRA cho một mô hình ngôn ngữ dùng trong môi trường inference có yêu cầu latency thấp và nhiều tác vụ. Hãy thiết kế phép so sánh bao gồm chất lượng, checkpoint size, latency, memory và khả năng đổi adapter.

### Gợi ý tự đối chiếu

**Bài 1.**

Base có \(2048^2=4\,194\,304\) tham số. LoRA có:

\[
P=8(2048+2048)=32\,768.
\]

Tỷ lệ:

\[
\frac{32\,768}{4\,194\,304}\times100\%\approx0,78125\%.
\]

**Bài 2.**

Down projection có \(32\times768+32=24\,608\) tham số. Up projection có \(768\times32+768=25\,344\) tham số. Một adapter có \(49\,952\) tham số. Hai adapter mỗi block trong 12 block có:

\[
49\,952\times2\times12=1\,198\,848.
\]

Không tính thêm LayerNorm hoặc các tham số phụ khác.

**Bài 3.**

Nếu \(B=0\), tích \(BA=0\) nên lớp ban đầu cho cùng hiệu chỉnh bằng 0. Mô hình bắt đầu với hành vi của base pretrained; trong quá trình huấn luyện, nhánh LoRA học delta cần thiết. Đây là cách khởi tạo phổ biến, không phải cách duy nhất của mọi biến thể.

**Bài 4.**

Có thể bắt đầu với Q/V projection, rank nhỏ như 8, alpha 16, dropout 0,05 và bias none, nếu kiến trúc thực tế có đúng tên module đó. Kiểm tra danh sách module, trainable parameter count và loss trước khi train. Sau đó so sánh rank 4/8/16, mở rộng target sang Q/K/V/O hoặc MLP trong các thí nghiệm riêng.

**Bài 5.**

PEFT vẫn phải giữ base weights trong GPU hoặc cơ chế offload; cần activation cho backward qua mạng; cần temporary buffers/workspace; còn có embedding, output head hoặc layer được mở khóa nếu cấu hình yêu cầu. Gradient và optimizer state giảm mạnh ở phần frozen, nhưng tổng memory không giảm theo cùng tỷ lệ.

**Bài 6.**

Dùng cùng base checkpoint, tokenizer, dataset split, preprocessing, sequence length, batch protocol, seed và số optimizer steps. So sánh full FT nếu có ngân sách, adapter và LoRA với trainable params được ghi rõ. Đo macro-F1 hoặc metric tác vụ, checkpoint size, peak memory, throughput và p50/p95 latency ở cùng batch/sequence length. Thử đổi adapter giữa các tác vụ; với LoRA, đo cả inference khi giữ nhánh tách riêng và khi merge. Chạy nhiều seed nếu kết quả dùng để chọn cấu hình sản xuất.

## 15. Checklist triển khai PEFT

- **Chốt base model:** ghi model ID, revision, tokenizer và license.
- **Xác định tác vụ:** causal LM, sequence classification, seq2seq hay tác vụ khác.
- **Chọn phương pháp:** adapter, LoRA, QLoRA hoặc full fine-tuning làm baseline.
- **Đóng băng đúng trọng số:** kiểm tra requires_grad của base model.
- **Chọn vị trí:** ghi adapter placement hoặc LoRA target modules.
- **Ghi kích thước:** bottleneck dimension hoặc rank, alpha và scaling.
- **Khởi tạo:** xác minh nhánh LoRA bắt đầu với delta mong muốn.
- **Đếm tham số:** báo trainable count và tỷ lệ so với tổng model.
- **Kiểm soát dữ liệu:** tokenizer, preprocessing, split và label masking nhất quán.
- **Huấn luyện:** ghi optimizer, learning rate, batch, steps, precision, seed và clipping.
- **Lưu metadata:** base revision, adapter config, dataset revision và framework version.
- **Đánh giá:** metric tác vụ, checkpoint size, peak memory, throughput và latency.
- **Kiểm tra inference:** thử nạp adapter, đổi adapter và merge nếu phù hợp.
- **Tái lập:** giữ adapter gốc, log cấu hình và kết quả nhiều seed khi cần.

**Ghi nhớ:** Adapter chèn module bottleneck vào hidden stream để học biến đổi nhỏ; LoRA học cập nhật trọng số tuyến tính bằng tích hai ma trận hạng thấp. Cả hai giữ phần lớn trọng số pretrained cố định và giảm gradient/optimizer state, nhưng vẫn cần base model cùng activation cho quá trình huấn luyện. Adapter thường thêm phép tính ở forward, còn LoRA có thể merge vào trọng số gốc khi layer tương thích. Hãy chọn phương pháp dựa trên chất lượng, trainable parameters, memory, latency, khả năng triển khai và yêu cầu quản lý nhiều tác vụ.

