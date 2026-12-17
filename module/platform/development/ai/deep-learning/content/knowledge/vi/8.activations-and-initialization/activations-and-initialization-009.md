# Đo phân phối activation, gradient và cập nhật tham số trong thực nghiệm

Một mạng nơ-ron có thể cho loss giảm chậm, dao động mạnh hoặc đột ngột xuất hiện `NaN`. Nhìn riêng đường loss thường chưa đủ để biết nguyên nhân đến từ khởi tạo trọng số, hàm kích hoạt, chuẩn hóa, tốc độ học hay dữ liệu. **Đo phân phối activation, gradient và cập nhật tham số** giúp quan sát trực tiếp điều gì đang xảy ra trong từng tầng khi mạng thực hiện forward, backward và bước tối ưu.

Đây là một kỹ năng thực nghiệm cốt lõi trong chương **Kích hoạt và khởi tạo** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả đo được.

Sau bài này, người học có thể:

- Xác định **đại lượng nào** cần ghi ở các thời điểm trước/sau forward, backward và optimizer step.
- Tính các thống kê như mean, standard deviation (SD), root mean square (RMS), phân vị, tỷ lệ gần 0 và tỷ lệ giá trị không hữu hạn.
- Diễn giải dấu hiệu activation bão hòa, nơ-ron ReLU không hoạt động, gradient suy giảm/bùng nổ và bước cập nhật quá nhỏ/lớn.
- Dùng forward hook và tensor gradient hook của PyTorch để đo một MLP mà không biến hook thành một phần của hàm loss.
- So sánh các phép khởi tạo và hàm kích hoạt bằng một giao thức thí nghiệm công bằng, đồng thời hiểu giới hạn của số liệu đo.

## 1. Quan sát ba giai đoạn của một bước huấn luyện

Cho tầng `\ell` có ma trận tham số `W^{(\ell)}`, bias `b^{(\ell)}` và đầu vào `h^{(\ell-1)}`:

$$
z^{(\ell)}=W^{(\ell)}h^{(\ell-1)}+b^{(\ell)},\qquad
h^{(\ell)}=\phi\!\left(z^{(\ell)}\right).
$$

Đặt `L` là loss và `\theta` là toàn bộ tham số. Có ba nhóm tín hiệu chính:

1. **Activation khi forward:** `z^{(\ell)}` trước kích hoạt và `h^{(\ell)}` sau kích hoạt. Chúng cho biết tín hiệu được phân phối ra sao khi đi qua các tầng.
2. **Gradient khi backward:** `\partial L/\partial h^{(\ell)}`, `\partial L/\partial W^{(\ell)}` và `\partial L/\partial b^{(\ell)}`. Chúng cho biết loss truyền tín hiệu học trở lại tầng nào và với quy mô bao nhiêu.
3. **Cập nhật tham số sau optimizer:** `\Delta\theta_t=\theta_{t+1}-\theta_t`. Đây là mức thay đổi **thực sự được áp dụng** ở một bước tối ưu, có thể khác đáng kể biểu thức `-\eta\nabla_\theta L` do momentum, AdamW, weight decay, clipping hay mixed precision.

```text
x ──▶ Linear ──▶ z ──▶ Activation ──▶ h ──▶ ... ──▶ loss
        │                     │                     │
        │                     └── đo activation ─────┤
        │                                           ▼
        └── đo grad(W), grad(b) ◀── backward ◀── grad(loss)
                            │
                            ▼
                      optimizer.step()
                            │
                            └── đo theta_after - theta_before
```

| Mốc đo | Tensor cần quan sát | Câu hỏi giải đáp |
|---|---|---|
| Sau khởi tạo, **trước bước học đầu tiên** | Trọng số và activation từng tầng | Khởi tạo có khiến tín hiệu phình to hoặc co về 0 ngay từ đầu không? |
| Sau forward | Pre-activation `z`, post-activation `h`, logits | Có bão hòa, lệch trung bình, outlier, tỷ lệ ReLU bằng 0 quá lớn không? |
| Sau backward, **trước clipping** | Gradient tham số và activation | Tín hiệu học đang suy giảm hoặc bùng nổ ở đâu? |
| Sau `unscale_` và clipping, **trước step** | Gradient sẽ được optimizer nhận | Clipping/AMP đã thay đổi biên độ gradient ra sao? |
| Ngay trước và sau optimizer step | Tham số `\theta_t` và `\theta_{t+1}` | Trọng số đổi thực tế bao nhiêu, tỷ lệ so với kích thước trọng số là bao nhiêu? |
| Sau một số epoch | Phân phối các số đo qua thời gian và tập validation | Xu hướng có bền vững và có tương ứng với chất lượng ngoài mẫu không? |

**Không trộn thời điểm.** Giá trị `.grad` được in **sau clipping** khác gradient gốc của loss. Giá trị `\Delta\theta` sau AdamW khác gradient nhân learning rate. Một biểu đồ chỉ có ý nghĩa khi ghi rõ đang đo tín hiệu nào, tại thời điểm nào.

## 2. Những thống kê cần ghi cho mỗi tensor

Với một tensor hữu hạn `a` gồm `N` phần tử, có thể trải phẳng các phần tử thành `a_1,\ldots,a_N` để tóm tắt:

$$
\operatorname{mean}(a)=\frac1N\sum_{i=1}^{N}a_i,\qquad
\operatorname{RMS}(a)=\sqrt{\frac1N\sum_{i=1}^{N}a_i^2}.
$$

$$
\operatorname{SD}(a)=\sqrt{\frac1N\sum_{i=1}^{N}\left(a_i-\overline a\right)^2}.
$$

Ở đây dùng mẫu số `N` để **mô tả toàn bộ phần tử của tensor đang quan sát**, không phải ước lượng phương sai tổng thể từ một mẫu ngẫu nhiên iid. Giá trị RMS nhạy với các phần tử có độ lớn lớn; SD mô tả mức phân tán quanh trung bình.

| Thống kê | Ý nghĩa thực hành | Giới hạn |
|---|---|---|
| Mean, SD, RMS | Tâm phân phối, độ phân tán và thang độ lớn | Mean gần 0 vẫn có thể có outlier cực lớn |
| Min/max, `p_1,p_5,p_{50},p_{95},p_{99}` | Nhìn bất đối xứng, đuôi phân phối và giá trị cực trị | Phải dùng đủ phần tử hoặc mẫu con đại diện |
| `p_{50}(|a|)`, `p_{95}(|a|)` | Phù hợp khi quan sát độ lớn gradient có dấu ± | Không thể hiện hướng của gradient |
| `\Pr(|a|<\varepsilon)` | Phần tử gần 0 theo **một ngưỡng đã công bố** | Nhạy với đơn vị, dtype và cách chọn `\varepsilon` |
| `\Pr(a=0)` | Tỷ lệ bằng 0 chính xác, đặc biệt hữu ích sau ReLU | Bằng 0 có thể do padding/mask hoặc thiết kế |
| `\Pr(\lnot\operatorname{isfinite}(a))` | Phát hiện `NaN`, `+Inf`, `-Inf` | Cần báo cả số đếm và tầng phát sinh đầu tiên |
| Histogram hoặc density plot | Phát hiện nhiều đỉnh, lệch, vùng bão hòa, đuôi dày | Bin, thang trục và sampling ảnh hưởng hình ảnh |

Nên ghi thêm **shape, dtype, số phần tử hữu hạn, tên tầng, bước huấn luyện, chế độ train/eval và loại dữ liệu**. Một tensor `[B,T,D]` trong mô hình văn bản có thể chứa token padding; trải phẳng và đo tất cả phần tử sẽ trộn vị trí thật với phần đệm. Nếu có mask hợp lệ, phải áp dụng mask **trước khi tóm tắt**, đồng thời ghi rõ quy tắc áp dụng.

### 2.1. Phân phối theo tầng hay theo đơn vị nhỏ hơn?

Thống kê gộp một tầng là điểm khởi đầu, nhưng có thể che bất thường:

- **CNN/âm thanh dạng phổ:** đo theo kênh `C`, hoặc theo vị trí thời gian/tần số; một số kênh chết có thể bị các kênh khác che khuất.
- **Transformer:** đo theo block, vị trí token hợp lệ, head hoặc chiều embedding tùy câu hỏi; bỏ token padding trước khi tính tỷ lệ bão hòa.
- **Chuỗi thời gian:** đo theo biến, theo horizon hoặc theo khoảng thời gian; một tín hiệu cảm biến có biên độ lớn có thể áp đảo các tín hiệu khác.
- **GNN:** đo theo tầng message passing, nhóm bậc nút, kiểu nút hoặc từng đồ thị; các nút trong cùng đồ thị không độc lập.

Nếu histogram tổng hợp gợi ý vấn đề, hãy chia theo nhóm có ý nghĩa rồi mới quyết định chỉnh kiến trúc.

## 3. Activation: phát hiện bão hòa, không hoạt động và biến thiên lệch

### 3.1. Trước và sau hàm kích hoạt

Đo `z=W h+b` **trước** phi tuyến giúp kiểm tra xem khởi tạo hoặc chuẩn hóa có làm đầu vào của activation quá lớn/nhỏ. Đo `h=\phi(z)` **sau** phi tuyến giúp nhìn tỷ lệ phần tử bị đưa về 0 hoặc bị ép gần biên.

Ví dụ, với `z` được đưa vào:

- **Sigmoid:** `\sigma(z)=1/(1+e^{-z})`, đạo hàm `\sigma(z)(1-\sigma(z))`. Khi `|z|` lớn, output gần 0 hoặc 1 và đạo hàm nhỏ.
- **Tanh:** `\tanh(z)`, đạo hàm `1-\tanh^2(z)`. Khi `|\tanh(z)|` gần 1, tín hiệu vi phân qua activation suy giảm.
- **ReLU:** `\max(0,z)`, gradient bằng 0 với `z<0`, bằng 1 với `z>0` (ở `z=0` sử dụng quy ước). Một lượng đáng kể activation đúng 0 **không tự động là lỗi**; ReLU tạo tính thưa có chủ đích.
- **GELU/SiLU:** hàm mượt và có ứng xử khác ReLU; không dùng nguyên tiêu chí “dead ReLU” hay “tanh gần ±1” để đánh giá trực tiếp chúng.

### 3.2. “Dead ReLU” cần đo như thế nào?

Giả sử output của một tầng ReLU có shape `[B,H]`. Đặt `h_{b,j}` là activation nơ-ron `j` trên mẫu `b`:

$$
r_{\mathrm{zero}}
=\frac{1}{BH}\sum_{b=1}^B\sum_{j=1}^H\mathbf{1}[h_{b,j}=0].
$$

Đây là **tỷ lệ phần tử bằng 0**, không phải tỷ lệ nơ-ron chết. Để xem một nơ-ron có **không phát tín hiệu trong toàn bộ batch** hay không, xét:

$$
r_{\mathrm{inactive\ units}}
=\frac1H\sum_{j=1}^H
\mathbf{1}\!\left[\forall b,\;h_{b,j}=0\right].
$$

Một nơ-ron không hoạt động trên một batch nhỏ **chưa đủ** để khẳng định nó chết vĩnh viễn. Cần quan sát nhiều batch đa dạng và, nếu có, kiểm tra gradient tương ứng. Ngược lại, `r_{\mathrm{zero}}=0{,}5` trên một mạng ReLU có thể hoàn toàn bình thường.

### 3.3. Ví dụ định lượng bão hòa của Tanh

Với Tanh, có thể định nghĩa **ngưỡng giám sát**:

$$
r_{\mathrm{sat}}=\frac1N\sum_i \mathbf{1}[|\tanh(z_i)|>0{,}98].
$$

Ngưỡng `0{,}98` chỉ là lựa chọn quan sát, không phải tiêu chuẩn phổ quát. Tại các phần tử đó, đạo hàm `1-\tanh^2(z)` nhỏ hơn `0{,}0396`. Nếu tỷ lệ bão hòa cao ngay từ khởi tạo, đặc biệt trong một mạng sâu không có cơ chế hỗ trợ truyền tín hiệu, nên kiểm tra thang khởi tạo và chuẩn hóa.

Một trường hợp khác là **activation gần như hằng số**. SD rất nhỏ có thể biểu thị thiếu đa dạng biểu diễn, nhưng cũng có thể là kết quả hợp lệ của batch đồng nhất, lớp chuẩn hóa hoặc đầu ra đã được cố ý làm thưa. Chỉ kết luận sau khi so với dữ liệu và ngữ cảnh tầng.

## 4. Gradient: đo ở đâu và đọc xu hướng thế nào?

Xét mạng `L` tầng, gradient của loss theo activation trung gian có dạng tích liên tiếp các Jacobian:

$$
\frac{\partial L}{\partial h^{(\ell)}}
=
\left(\prod_{k=\ell+1}^{L}
\frac{\partial h^{(k)}}{\partial h^{(k-1)}}\right)^{\!\top}
\frac{\partial L}{\partial h^{(L)}}.
$$

Trong ký hiệu này, thứ tự nhân cần tuân theo cấu trúc chuỗi đạo hàm; biểu thức nhấn mạnh việc nhiều phép biến đổi có thể làm thay đổi độ lớn gradient khi truyền về tầng đầu.

- **Vanishing gradient:** norm hoặc RMS của gradient ở nhiều tầng đầu rất nhỏ so với tín hiệu ở tầng sau; tham số đầu mạng có thể cập nhật rất ít. Một số gradient nhỏ là bình thường nếu tầng đó ít ảnh hưởng loss hoặc đã gần nghiệm.
- **Exploding gradient:** norm lớn bất thường, thay đổi mạnh giữa các bước, có thể gây cập nhật quá lớn hoặc tràn số.
- **Gradient bất thường theo nhóm:** chỉ một số kênh, token hay loại nút có gradient lớn; thống kê gộp có thể bỏ sót.

### 4.1. Hai loại gradient cần phân biệt

**Gradient tham số:** `g_W=\partial L/\partial W`, đọc ở `parameter.grad` sau `backward()`. Nó dùng để tối ưu trọng số và ảnh hưởng bởi cách tính loss, batch size, reduction, trọng số lớp, weight decay gắn vào loss và clipping.

**Gradient activation:** `g_h=\partial L/\partial h`, có thể đọc bằng `tensor.register_hook` trên output của một tầng. Nó giúp khảo sát truyền tín hiệu qua các tầng, nhưng **không có đơn vị hay kích thước giống gradient tham số** nên không nên so sánh norm thô giữa hai loại như thể là cùng đại lượng.

Đặc biệt, nếu loss dùng `reduction='mean'`, gradient đối với mỗi mẫu có thể thay đổi theo batch size. Khi so thí nghiệm phải giữ cách reduction giống nhau hoặc báo quy tắc chuẩn hóa.

### 4.2. Norm tổng, RMS và phân vị

Với tensor gradient `g` gồm `N` phần tử:

$$
\|g\|_2=\sqrt{\sum_i g_i^2},
\qquad
\operatorname{RMS}(g)=\frac{\|g\|_2}{\sqrt N}.
$$

Norm tổng thường lớn hơn ở tensor có nhiều phần tử. Vì vậy, so `\|g\|_2` giữa tầng lớn và nhỏ có thể gây nhầm lẫn; RMS, trung vị của `|g|` và các phân vị cho phép đọc thêm **thang gradient trên mỗi phần tử**. Khi xem nhiều lần chạy, cần quan sát cả norm theo thời gian và các bước bùng nổ hiếm gặp.

### 4.3. `None` khác 0

Sau `optimizer.zero_grad(set_to_none=True)`, `parameter.grad` có thể là `None` cho đến khi backward. Nếu sau backward vẫn `None`, tham số có thể không tham gia đồ thị tạo loss, bị đóng băng hoặc bị ngắt liên kết. Đây **không đồng nghĩa** với một gradient hợp lệ gồm toàn số 0.

Gradient bằng 0 có thể là kết quả toán học hợp lệ; gradient `None` cần kiểm tra đường đi của dữ liệu, cờ `requires_grad` và các nhánh điều kiện.

## 5. Cập nhật tham số: đo tác động thực của optimizer

Thay vì suy diễn từ learning rate, đo trực tiếp:

$$
\Delta\theta_t=\theta_{t+1}-\theta_t,
\quad
r_{\mathrm{update}}=
\frac{\|\Delta\theta_t\|_2}{\|\theta_t\|_2+\varepsilon}.
$$

Trong đó `\varepsilon>0` ngăn chia cho 0. Tỷ lệ tương đối hữu ích khi so các tham số có thang lớn, nhưng **không nên diễn giải máy móc** ở tensor có norm gần 0, chẳng hạn bias được khởi tạo bằng 0. Khi đó nên xem thêm `\|\Delta\theta\|_2`, RMS và norm trọng số tuyệt đối.

Để so trực tiếp gradient và cập nhật, có thể ghi:

$$
r_{\mathrm{grad/weight}}=
\frac{\|g_t\|_2}{\|\theta_t\|_2+\varepsilon},
\qquad
r_{\mathrm{step/weight}}=
\frac{\|\Delta\theta_t\|_2}{\|\theta_t\|_2+\varepsilon}.
$$

Hai tỷ lệ có ý nghĩa khác nhau: tỷ lệ gradient/weight đo quy mô đạo hàm theo thang tham số; tỷ lệ step/weight đo **mức thay đổi cuối cùng**. Với SGD cơ bản không momentum, không clipping và không weight decay, `\Delta\theta=-\eta g`. Với AdamW, phép cập nhật thích ứng và weight decay tách rời có thể làm `\Delta\theta` khác cả về độ lớn lẫn hướng.

**Ví dụ số:** nếu `\|\theta_t\|_2=20` và `\|\Delta\theta_t\|_2=0{,}04` thì `r_{\mathrm{update}}\approx0{,}002=0{,}2\%` cho bước đó. Đây **không phải** quy tắc rằng “0,2% là tốt”; cùng tỷ lệ có thể bình thường ở một tầng và không phù hợp ở tầng khác.

### 5.1. Trước và sau gradient clipping

Với gradient tổng `g`, phép **global norm clipping** với ngưỡng `c` thay đổi:

$$
g_{\mathrm{clip}}=
\begin{cases}
g,& \|g\|_2\le c,\\
\dfrac{c}{\|g\|_2}g,& \|g\|_2>c.
\end{cases}
$$

Nếu chỉ ghi gradient **sau clipping**, hiện tượng gradient bùng nổ ban đầu có thể bị che. Nên ghi `\|g_{\mathrm{pre}}\|_2`, `\|g_{\mathrm{post}}\|_2` và tỷ lệ bước bị clipping. Lệnh `torch.nn.utils.clip_grad_norm_` trả về **norm tổng trước khi cắt** theo cách tính được chỉ định, thuận tiện để theo dõi.

### 5.2. Khi dùng mixed precision và gradient accumulation

- Nếu dùng `GradScaler`, gradient trong `.grad` sau backward có thể còn bị **nhân scale**; cần gọi `scaler.unscale_(optimizer)` trước khi ghi gradient có ý nghĩa, rồi clipping và bước cập nhật theo giao thức AMP.
- Nếu tích lũy gradient qua `K` minibatch, cần ghi rõ mỗi loss đã chia `K` hay chưa; norm giữa chừng và norm sau đủ `K` lượt backward khác nhau.
- Nếu có overflow khiến scaler bỏ qua bước optimizer, `\Delta\theta` có thể bằng 0 dù backward từng tạo gradient. Phải ghi nhận **bước bị skip** trước khi kết luận learning rate quá nhỏ.
- Đối với gradient của activation, hook chạy trong backward tại thời điểm đó; nếu đã scale loss, gradient activation cũng mang scale. Muốn so mức tương ứng với loss chưa scale, phải điều chỉnh phép đo hoặc đo trong một lượt chẩn đoán không sử dụng scaling.

## 6. Thu thập dữ liệu bằng PyTorch: ví dụ chạy độc lập

Ví dụ sau tạo MLP `20 → 64 → 32 → 2`, đo output từng tầng `Linear` và `ReLU`, đo gradient đi ngược qua các output, đồng thời đo gradient tham số và cập nhật thực sau **một** bước `AdamW`. Dữ liệu được sinh giả lập để minh họa phép đo; kết quả cụ thể phụ thuộc seed, phiên bản PyTorch và môi trường tính toán.

### 6.1. Hàm thống kê tensor

```python
import torch
from torch import nn
from collections import OrderedDict

torch.manual_seed(2026)

def summarize_tensor(t: torch.Tensor) -> dict:
    """Thống kê mô tả nhỏ để debug; không giữ graph autograd."""
    with torch.no_grad():
        v = t.detach().reshape(-1).float()
        if v.numel() == 0:
            return {"count": 0}

        finite = torch.isfinite(v)
        valid = v[finite]
        result = {
            "count": int(v.numel()),
            "finite_fraction": finite.float().mean().item(),
        }
        if valid.numel() == 0:
            return result

        abs_v = valid.abs()
        q = torch.quantile(valid, torch.tensor(
            [0.05, 0.5, 0.95], device=valid.device
        ))
        result.update({
            "mean": valid.mean().item(),
            "std": valid.std(unbiased=False).item(),
            "rms": valid.square().mean().sqrt().item(),
            "min": valid.min().item(),
            "max": valid.max().item(),
            "p05": q[0].item(),
            "median": q[1].item(),
            "p95": q[2].item(),
            "zero_fraction": (valid == 0).float().mean().item(),
            "abs_p95": torch.quantile(abs_v, 0.95).item(),
        })
        return result
```

Hàm trên **tách tensor khỏi autograd** trước khi đo; nó không giữ bản sao của toàn bộ đồ thị và không tạo gradient ngoài ý muốn. Với tensor rất lớn, phép `quantile` và đồng bộ `.item()` có chi phí đáng kể; trong production nên lấy mẫu con, giảm tần suất hoặc dùng bộ thu thập bất đồng bộ phù hợp. Số liệu vẫn phải phản ánh phần tử hợp lệ của dữ liệu.

### 6.2. Đặt hooks ở từng tầng và đo một bước huấn luyện

```python
# Tiếp tục dùng summarize_tensor đã định nghĩa ở mục 6.1.
model = nn.Sequential(OrderedDict([
    ("fc1", nn.Linear(20, 64)),
    ("relu1", nn.ReLU()),
    ("fc2", nn.Linear(64, 32)),
    ("relu2", nn.ReLU()),
    ("head", nn.Linear(32, 2)),
]))
optimizer = torch.optim.AdamW(
    model.parameters(), lr=3e-3, weight_decay=0.01
)
criterion = nn.CrossEntropyLoss()

x = torch.randn(128, 20)
y = (x[:, 0] + 0.8 * x[:, 1] - 0.5 * x[:, 2] > 0).long()

measurements = {}
handles = []

def make_forward_hook(layer_name):
    def forward_hook(module, inputs, output):
        # Ví dụ này có output là Tensor đơn, không phải tuple/list.
        if not isinstance(output, torch.Tensor):
            return
        measurements[f"{layer_name}/activation"] = summarize_tensor(output)

        # Hook trên tensor đầu ra: được gọi khi gradient theo tensor này có.
        if output.requires_grad:
            def save_output_grad(grad):
                measurements[f"{layer_name}/activation_grad"] = (
                    summarize_tensor(grad)
                )
            output.register_hook(save_output_grad)
    return forward_hook

for name, module in model.named_modules():
    if isinstance(module, (nn.Linear, nn.ReLU)):
        handles.append(module.register_forward_hook(
            make_forward_hook(name)
        ))

try:
    model.train()
    optimizer.zero_grad(set_to_none=True)

    # Snapshot trước optimizer.step() để đo Delta-theta thật.
    before = {
        name: p.detach().clone()
        for name, p in model.named_parameters()
    }

    logits = model(x)               # hooks ghi activation
    loss = criterion(logits, y)
    loss.backward()                 # hooks ghi gradient activation

    # Đo gradient tham số TRƯỚC clipping.
    for name, p in model.named_parameters():
        if p.grad is None:
            measurements[f"{name}/grad"] = {"status": "None"}
        else:
            measurements[f"{name}/grad"] = summarize_tensor(p.grad)

    pre_clip_total_norm = torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_norm=1.0
    )
    for name, p in model.named_parameters():
        if p.grad is not None:
            measurements[f"{name}/grad_after_clip"] = (
                summarize_tensor(p.grad)
            )

    optimizer.step()

    for name, p in model.named_parameters():
        delta = p.detach() - before[name]
        weight_norm = before[name].norm().item()
        measurements[f"{name}/update"] = {
            "delta_norm": delta.norm().item(),
            "weight_norm_before": weight_norm,
            "relative_update": delta.norm().item() /
                               (weight_norm + 1e-12),
        }

    print("loss:", round(loss.item(), 5))
    print("gradient norm before clipping:", pre_clip_total_norm.item())
    for key in ["fc1/activation", "relu1/activation",
                "fc1/activation_grad", "fc1.weight/grad",
                "fc1.weight/grad_after_clip", "fc1.weight/update"]:
        print(key, measurements.get(key))
finally:
    # Gỡ hook sau khi đo để tránh đo lặp ngoài ý muốn.
    for handle in handles:
        handle.remove()
```

Trong ví dụ, `fc1/activation` là **pre-activation** của `relu1`, `relu1/activation` là output sau ReLU, còn `fc1.weight/grad` là gradient theo **tham số** `fc1.weight`. Cách đặt tên cụ thể giúp tránh so sánh sai giữa các loại tensor.

**Chi tiết về hook:** `register_forward_hook` nhận output của module sau forward; `output.register_hook` được gọi khi gradient theo output được tính trong backward. Nếu một tensor không tham gia đường dẫn đến loss, hook gradient tương ứng có thể không chạy. Phần đo không sử dụng `tensor.retain_grad()` vì không cần lưu thuộc tính `.grad` của tensor trung gian.

**Chi tiết về cập nhật:** snapshots `before` là bản clone detached. Chúng phải được chụp **trước** `optimizer.step()`; tham số của mô hình trong bước học vẫn cần giữ nguyên graph và được cập nhật qua optimizer. Sau `optimizer.step()`, đo hiệu số của cùng tensor tham số. Không cần dùng `retain_graph=True` cho phép đo này.

## 7. Nên trình bày và so sánh các đường thống kê như thế nào?

### 7.1. Theo tầng

Một bảng đơn giản cho các tầng ẩn có thể có các cột:

| Tầng | RMS activation | ReLU zero fraction | RMS activation gradient | RMS weight gradient | `\|\Delta W\|_2/\|W\|_2` |
|---|---:|---:|---:|---:|---:|
| Hidden 1 | Số đo từ log | Số đo từ log | Số đo từ log | Số đo từ log | Số đo từ log |
| Hidden 2 | Số đo từ log | Số đo từ log | Số đo từ log | Số đo từ log | Số đo từ log |
| Hidden 3 | Số đo từ log | Số đo từ log | Số đo từ log | Số đo từ log | Số đo từ log |

Các ô mang chữ “Số đo từ log” là **mẫu cấu trúc báo cáo**, chưa phải số liệu thí nghiệm thực. Khi điền, cần ghi cùng batch, cùng loss reduction và cùng thời điểm bước huấn luyện; nếu một tầng dùng LayerNorm hay residual, phải xác định vị trí đo tương ứng.

### 7.2. Theo thời gian

Chọn những điểm đo cố định, ví dụ **sau khởi tạo (step 0)**, sau 10, 50, 200 và 1.000 bước huấn luyện, thay vì chỉ đo khi loss bất thường. Một bộ hình nên gồm:

- Histogram hoặc boxplot activation của từng tầng ở cùng trục/thang để thấy thay đổi.
- Đường RMS gradient và tổng norm gradient trước clipping theo step; sử dụng trục log khi thang độ lớn chênh lệch lớn.
- Đường `\|\Delta W\|_2/\|W\|_2` theo step, kèm learning rate và tỷ lệ step có clipping.
- Train loss, validation loss/metric và đánh dấu mốc thay đổi learning rate hay optimizer.
- Khi có hiện tượng bất thường, phân tích theo lớp, nhóm mẫu hoặc thời điểm chứ không chỉ nhìn trung bình gộp.

Một gradient spike đúng vào bước đầu dùng batch có phần lớn mẫu khó có thể là vấn đề **phân phối dữ liệu**; gradient spike xuất hiện đồng thời với learning-rate warmup kết thúc có thể liên quan đến **lịch tối ưu**. Cần ghép biểu đồ với điều kiện thí nghiệm.

### 7.3. Khi so nhiều mô hình

Không so số đo của một CNN sâu với một Transformer sâu bằng cách đối chiếu “layer 3” theo tên mà không xét chức năng của các tầng. Nên chọn các vị trí có ý nghĩa tương đương (sau projection, sau block, trước head), báo kích thước tensor và cách tổng hợp.

Đặc biệt, norm tham số thô phụ thuộc số phần tử. Nếu so mạng rộng/nông và mạng hẹp/sâu, RMS hay thống kê theo chiều có thể cung cấp thêm ngữ cảnh bên cạnh tổng norm.

## 8. Thí nghiệm có kiểm soát: lựa chọn phép khởi tạo

Mục tiêu khởi tạo không chỉ là làm trọng số “nhỏ”. Một lựa chọn hữu ích cần giúp tín hiệu và gradient có thang phù hợp khi qua nhiều tầng.

Giả sử trọng số của một tầng `Linear` có trung bình 0 và các phần tử gần độc lập; dưới các giả định đơn giản, phương sai `z=Wh` phụ thuộc vào `fan\_in`, phương sai của trọng số và phương sai đầu vào. Nếu `\operatorname{Var}(W)` quá lớn, activation có thể nở theo chiều sâu; quá nhỏ, chúng có thể co lại.

| Cách khởi tạo | Ý tưởng chính | Nơi thường thử |
|---|---|---|
| **Xavier/Glorot** | Cân bằng quy mô theo `fan_{\text{in}}` và `fan_{\text{out}}` | Tanh hoặc các phép biến đổi có đặc tính gần tuyến tính |
| **Kaiming/He** | Điều chỉnh quy mô theo fan để bù tác động của phi tuyến ReLU | Các tầng dùng ReLU hoặc biến thể gần ReLU |
| **Orthogonal** | Tạo ma trận có các hướng gần trực giao (tùy shape) | Một số mạng sâu, recurrent hoặc thí nghiệm độ ổn định |
| **Khởi tạo mặc định thư viện** | Baseline được triển khai sẵn cho từng module | Điểm xuất phát cần đối chiếu trước khi tùy biến |

Với cách viết đơn giản:

$$
\operatorname{Var}(W)_{\mathrm{He}}\approx\frac{2}{fan_{\mathrm{in}}},
\qquad
\operatorname{Var}(W)_{\mathrm{Xavier}}\approx
\frac{2}{fan_{\mathrm{in}}+fan_{\mathrm{out}}}.
$$

Đây là các hệ thức **định hướng** cho trường hợp và giả định cụ thể; chúng không bảo đảm mọi mô hình, hàm kích hoạt, chuẩn hóa hay residual sẽ tối ưu tốt. Cần áp dụng `gain` và tham số `mode` đúng theo API khi tự khởi tạo.

### 8.1. Gợi ý phép so sánh tối thiểu

Thiết kế thí nghiệm cho một MLP có `6` tầng ẩn, cùng số chiều, cùng dữ liệu train/validation:

| Cấu hình | Kích hoạt | Khởi tạo tầng ẩn | Điều cần theo dõi |
|---|---|---|---|
| A | ReLU | Xavier | SD/RMS activation và gradient đầu mạng |
| B | ReLU | Kaiming `fan_in` | Cùng tập thống kê, train/validation loss |
| C | Tanh | Xavier với gain phù hợp | Tỷ lệ bão hòa Tanh, gradient tầng đầu |
| D | Tanh | Kaiming dành cho ReLU (cố ý dùng không phù hợp) | Phân phối activation và dấu hiệu bão hòa, nhưng vẫn cần đo thật |

Mọi cấu hình phải có **cùng cách chia dữ liệu**, batch size, ngân sách bước, optimizer, cách normalization và quy trình chọn checkpoint. Đặt seed trước và lặp nhiều seed đã định để tránh kết luận từ một lần khởi tạo may rủi.

### 8.2. Ví dụ áp dụng khởi tạo trong PyTorch

```python
import torch
from torch import nn

def init_relu_linear(module):
    if isinstance(module, nn.Linear):
        nn.init.kaiming_normal_(
            module.weight, mode="fan_in", nonlinearity="relu"
        )
        if module.bias is not None:
            nn.init.zeros_(module.bias)

def init_tanh_linear(module):
    if isinstance(module, nn.Linear):
        nn.init.xavier_normal_(
            module.weight, gain=nn.init.calculate_gain("tanh")
        )
        if module.bias is not None:
            nn.init.zeros_(module.bias)

relu_model = nn.Sequential(
    nn.Linear(20, 64), nn.ReLU(),
    nn.Linear(64, 64), nn.ReLU(),
    nn.Linear(64, 2),
)
relu_model.apply(init_relu_linear)

tanh_model = nn.Sequential(
    nn.Linear(20, 64), nn.Tanh(),
    nn.Linear(64, 64), nn.Tanh(),
    nn.Linear(64, 2),
)
tanh_model.apply(init_tanh_linear)
```

Đoạn mã áp dụng cùng một quy tắc cho **tất cả** tầng Linear để trình bày API. Trong một mạng thực tế, tầng cuối tạo logits có thể cần khởi tạo riêng; cần định nghĩa và giữ nhất quán quy tắc tầng đầu ra khi so sánh. Không dùng kết quả một ví dụ làm bằng chứng “Kaiming luôn tốt hơn Xavier”.

## 9. Đo trên các kiến trúc và phương thức dữ liệu khác nhau

### 9.1. Ảnh và CNN

Activation CNN có dạng `[B,C,H,W]`. Ngoài thống kê gộp, có thể đo RMS/SD theo **kênh**, tỷ lệ kênh hoàn toàn 0 sau ReLU và phân phối gradient ở tầng đầu so với tầng cuối. Nếu chỉ một số kênh có giá trị cực lớn, thống kê tổng thể có thể che dấu.

Tách các ảnh gốc theo người, nguồn hoặc nhóm trước khi tạo augmentation để không làm sai kết quả validation. Đo train batch và validation batch riêng vì augmentation có thể làm phân phối activation thay đổi.

### 9.2. Âm thanh

Với phổ `[B,C,F,T]`, đo theo kênh và tần số nếu cần. Chỉ lấy các khung thời gian/tần số hợp lệ; padding dài có thể làm tỷ lệ gần 0 tăng giả tạo. Gradient của các lớp xử lý phổ có thể thay đổi theo biên độ đầu vào và phép chuẩn hóa âm thanh.

### 9.3. Văn bản và Transformer

Hidden state có dạng `[B,T,D]`; loại token padding theo attention mask khi tính thống kê. Nếu dùng attention, có thể ghi thêm logit attention và entropy hoặc phân phối trọng số attention theo head, nhưng **không** diễn giải trọng số attention như lời giải thích nhân quả cho dự đoán.

Ở mô hình có residual và LayerNorm, nên đo **trước/sau normalization** và trên nhánh residual riêng biệt khi cần, vì norm tổng thể ổn định chưa chắc đồng nghĩa từng nhánh đều nhận gradient tốt.

### 9.4. Chuỗi thời gian

Đo gradient theo **horizon dự báo** và phân phối activation theo từng biến hoặc vùng giá trị. Mask dữ liệu thiếu và các cửa sổ chồng lấn cần được giải thích đúng trong thống kê. Nếu đánh giá theo thời gian, chỉ dùng feature có sẵn tại mốc dự báo; việc đo activation không thay thế kiểm tra rò rỉ dữ liệu tương lai.

### 9.5. GNN

Node embedding có dạng `[N,D]`. Thống kê gộp theo tất cả nút dễ bị chi phối bởi đồ thị lớn hoặc nút bậc cao. Có thể tách theo graph ID, node type và degree bucket; khi thêm nhiều tầng message passing, đo **mức tương đồng giữa các biểu diễn nút** để tìm dấu hiệu over-smoothing, bên cạnh RMS activation/gradient.

Các node/cạnh liên kết với nhau không phải các quan sát độc lập; thống kê mô tả trên một batch đồ thị không nên được diễn giải thành khoảng tin cậy quần thể nếu chưa xét cấu trúc phụ thuộc.

## 10. Chẩn đoán từ số liệu: giả thuyết rồi kiểm chứng

| Dấu hiệu quan sát | Nguyên nhân khả dĩ | Kiểm tra tiếp theo |
|---|---|---|
| RMS activation tăng rất mạnh qua từng tầng ngay step 0 | Khởi tạo quá lớn, thiếu chuẩn hóa, cộng residual không cân bằng | So pre/post activation, xem SD trọng số và `fan_in`, thử khởi tạo khác |
| RMS activation giảm dần gần 0 qua tầng sâu | Khởi tạo quá nhỏ, tầng hẹp/activation gây co tín hiệu | Đo pre-activation, gradient từng tầng, thử khởi tạo/phép chuẩn hóa phù hợp |
| Tỷ lệ Tanh gần ±1 cao, gradient ở tầng đầu nhỏ | Bão hòa Tanh, scale đầu vào lớn | Đo `z`, rescale dữ liệu, đổi init hoặc activation |
| Một số nơ-ron ReLU bằng 0 trên nhiều batch và gradient bằng 0 | Có thể có ReLU chết | Đo theo từng unit qua nhiều batch, kiểm tra bias, LR và input |
| Gradient norm trước clipping tăng đột biến, loss không ổn định | LR cao, batch ngoại lệ, mất ổn định số | Xem batch nguồn, LR schedule, finite fraction, clipping ratio |
| Gradient trước clipping lớn nhưng sau clipping luôn gần ngưỡng | Clipping xảy ra liên tục | Báo tỷ lệ clip, giảm LR hoặc xử lý nguyên nhân bùng nổ |
| Gradient vừa phải, tỷ lệ update/weight tăng mạnh bất thường | Optimizer thích ứng, norm weight gần 0, weight decay hoặc LR | Xem delta tuyệt đối, trạng thái optimizer, nhóm tham số và LR |
| `.grad=None` ở tầng cần học | Mất đường đi đến loss, tham số đóng băng hoặc branch không chạy | Kiểm tra `requires_grad`, graph, loss và control flow |
| `NaN/Inf` xuất hiện lần đầu ở một tầng | Overflow, chia 0, log không hợp lệ, không ổn định số | Ghi tầng phát sinh đầu tiên, input vào tầng, dtype và phép toán |
| Train loss giảm nhưng validation kém | Quá khớp, lệch phân phối hoặc rò rỉ trong cách đánh giá | Kiểm tra split, regularization và dữ liệu mới; không kết luận chỉ từ gradient |

Một **mức độ lớn hoặc nhỏ đơn lẻ không đủ để chẩn đoán**. Các tầng khác nhau có chức năng, kích thước và phép chuẩn hóa khác nhau. Ưu tiên xem **xu hướng theo thời gian**, tương quan với loss/metric, so với baseline và phản ứng khi chỉ thay đổi một yếu tố.

## 11. Thiết kế nhật ký thực nghiệm đáng tin cậy

Một bản ghi ở mỗi mốc nên mang đủ ngữ cảnh:

```text
run_id: exp_relu_he_seed_2026
step: 50
mode: train
batch_id: train_batch_0017
layer: encoder.fc2
signal: weight_gradient_pre_clip
dtype: float32
shape: [64, 64]
count: 4096
finite_fraction: 1.0
mean: ...
std: ...
rms: ...
abs_p95: ...
lr: 0.001
grad_clip_max_norm: 1.0
```

Các dấu `...` chỉ chỗ chờ dữ liệu đo thật; đây là **mẫu schema**, không phải kết quả của một lần chạy. Có thể lưu log thành JSONL hoặc qua công cụ theo dõi thí nghiệm, miễn mỗi bản ghi xác định được tầng, thời điểm, điều kiện và kiểu tín hiệu. Không trộn thống kê lấy từ train batch với metric test rồi xem chúng là một phép đo duy nhất.

### 11.1. Hạn chế tác động của bộ đo

1. **Không giữ tensor sống trong danh sách log.** Đưa vào log số liệu tổng hợp từ `detach()`; nếu cần histogram đầy đủ, sao chép có kiểm soát và giải phóng tham chiếu.
2. **Gỡ hook sau khi đo.** Hook đăng ký nhiều lần mà không gỡ có thể gây lặp log, tăng thời gian hoặc bộ nhớ.
3. **Lấy mẫu theo kế hoạch.** Có thể ghi 1–5 batch đại diện tại từng checkpoint để giảm overhead; công bố cách chọn batch.
4. **Tránh `.item()` quá thường xuyên trên GPU.** Nó có thể buộc đồng bộ CPU/GPU, ảnh hưởng latency và throughput. Đo kiểm soát trên các bước riêng thay vì mọi bước production.
5. **Tách ghi log và cập nhật.** Mã đo không nên vô ý thêm phép toán vào loss, chỉnh tham số, gọi optimizer hoặc đổi chế độ train/eval.
6. **Ghi điều kiện tạo ra số đo.** Dtype, AMP, loss reduction, gradient accumulation, batch size, nguồn dữ liệu, seed và phiên bản thư viện có thể ảnh hưởng trực tiếp các con số.

### 11.2. Thực nghiệm lặp lại

Để so He và Xavier trên MLP dùng ReLU, chọn trước các seed và tập dữ liệu, rồi với mỗi seed chạy hai cấu hình ở cùng ngân sách bước. Ghi bộ đo ở step 0, step 20, step 100; đo validation loss/metric theo cùng mốc; báo cả **trung bình và mức phân tán** giữa các lần chạy.

Nếu một phương án có gradient RMS “đẹp” nhưng validation tệ hơn, không nên kết luận đó là phương án tốt. Mục tiêu là học biểu diễn hữu ích và đạt chất lượng trên dữ liệu chưa thấy; thống kê activation/gradient là **công cụ giải thích quá trình**, không tự thân là metric chất lượng.

## 12. Những lỗi đo và cách sửa

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đo `.grad` ngay sau `zero_grad()` | Thấy `None` hoặc 0, tưởng gradient biến mất | Đo sau `backward()` |
| Gọi `retain_grad()` mọi activation và lưu toàn bộ tensor | Tăng bộ nhớ, có thể giữ graph ngoài ý muốn | Dùng hook tóm tắt bằng `detach()`; chỉ giữ tensor cần debug |
| Ghi gradient sau clipping và gọi là “gradient tự nhiên” | Che dấu các bước gradient bùng nổ | Ghi cả trước và sau clipping |
| Dùng `GradScaler` rồi ghi gradient đang được scale | So số liệu sai giữa các bước/thiết bị | Unscale trước khi ghi và clip; hoặc ghi rõ scale và quy đổi |
| So tổng norm của tầng có 1 triệu phần tử với tầng 100 phần tử | Kết luận lệch do kích thước tensor | Báo thêm RMS, phân vị và số phần tử |
| Tính histogram trên cả token padding | Tỷ lệ bằng 0 và phân phối bị sai | Áp mask và ghi tỷ lệ phần tử hợp lệ |
| Dùng threshold Tanh cho ReLU/GELU | Chẩn đoán không đúng ý nghĩa hàm | Chọn tiêu chí phù hợp từng activation |
| Chụp snapshot tham số sau optimizer step | `\Delta\theta=0` giả tạo | Snapshot trước step, tính hiệu sau step |
| So gradient norm với `\Delta\theta` như thể optimizer là SGD đơn giản | Bỏ qua AdamW, momentum, weight decay | Đo cập nhật thực và ghi cấu hình optimizer |
| Chỉ nhìn một batch rồi tuyên bố toàn bộ tầng chết | Mẫu quá ít, batch có thể không đại diện | Đo nhiều batch/nhóm và theo thời gian |
| Cho hook sửa output hoặc gọi `backward()` trong hook thống kê | Thay đổi quá trình học, dễ lỗi autograd | Hook chỉ quan sát và tóm tắt |
| Kết luận mô hình tốt chỉ từ phân phối activation cân đối | Không đo mục tiêu dự đoán | Đánh giá loss/metric validation và test độc lập |

## 13. Bài luyện tập

Hãy trả lời dựa trên **đại lượng đo, thời điểm đo và phép kiểm tra tiếp theo**:

1. Tầng ReLU có 55% giá trị output bằng 0. Có thể kết luận 55% nơ-ron đã chết không? Cần đo gì để biết?
2. Một MLP gồm tám tầng Tanh có `|\tanh(z)|>0{,}98` trên 90% phần tử của ba tầng đầu. Gradient tầng đầu rất nhỏ. Hãy nêu hai giả thuyết và hai thử nghiệm kiểm tra.
3. Tầng A có 100 phần tử gradient, `\|g_A\|_2=1`; tầng B có 10.000 phần tử gradient, `\|g_B\|_2=10`. RMS gradient của từng tầng bằng bao nhiêu? Chỉ nhìn norm tổng có đủ để nói B chịu gradient lớn hơn trên mỗi tham số không?
4. Với `\|\theta\|_2=5` và `\|\Delta\theta\|_2=0{,}025`, tỷ lệ cập nhật tương đối xấp xỉ bao nhiêu? Điều gì cần kiểm tra nếu `\|\theta\|_2` gần bằng 0?
5. Khi dùng AdamW và clipping, vì sao không thể tính chắc `\Delta\theta=-\eta g_{\mathrm{raw}}` chỉ từ gradient được log trước clipping?
6. Một mô hình Transformer cho thấy tỷ lệ activation đúng 0 rất cao ở vị trí cuối chuỗi. Bạn cần kiểm tra điều gì về attention mask/padding trước khi thay đổi khởi tạo?
7. Sau `loss.backward()`, `encoder.weight.grad is None` nhưng loss vẫn hữu hạn và giảm ở head. Nêu các nguyên nhân khả dĩ.
8. Trong thí nghiệm so Xavier và Kaiming, cấu hình B có RMS gradient ổn định hơn nhưng validation loss cao hơn A. Bạn nên kết luận điều gì, và cần đo thêm gì?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **Không.** 55% là tỷ lệ phần tử bằng 0 trên batch; cần đo theo **nơ-ron qua nhiều batch**, quan sát đầu vào ReLU, gradient và mức hoạt động theo thời gian.
2. Có thể tín hiệu đầu vào quá lớn hoặc khởi tạo làm pre-activation phình to. Thử đo phân phối `z` trước Tanh và so khởi tạo/chuẩn hóa phù hợp, cùng dữ liệu và ngân sách huấn luyện.
3. `\mathrm{RMS}(g_A)=1/\sqrt{100}=0{,}1` và `\mathrm{RMS}(g_B)=10/\sqrt{10000}=0{,}1`. RMS bằng nhau, dù norm tổng khác nhau; nên xem thêm phân vị và chức năng tầng.
4. `0{,}025/5=0{,}005=0{,}5\%`. Với norm tham số gần 0, tỷ lệ có thể tăng rất lớn và mất ý nghĩa so sánh; xem delta tuyệt đối, dtype và loại tensor (ví dụ bias).
5. AdamW dùng các thống kê moment và weight decay tách rời; clipping còn thay đổi gradient được dùng trong step. Cần đo `\theta_{t+1}-\theta_t` và ghi trạng thái optimizer liên quan.
6. Kiểm tra các vị trí đó có phải token **padding** hay không, cách áp mask và phân phối độ dài câu. Chỉ thống kê token hợp lệ mới phù hợp để kết luận về activation.
7. Encoder có thể bị đóng băng, không nằm trên đường đi đến loss, bị `detach()` hoặc nằm trong nhánh không được gọi. `None` khác gradient hợp lệ bằng 0.
8. Chưa đủ cơ sở kết luận B tốt hơn. Nên so kết quả validation, thử nhiều seed, đo theo giai đoạn và kiểm tra chênh lệch ở optimizer, loss và cấu hình; gradient ổn định chỉ là một tín hiệu chẩn đoán.

</details>

**Ghi nhớ:** Muốn hiểu tác động của hàm kích hoạt và khởi tạo, hãy đo **activation khi forward, gradient khi backward và cập nhật tham số sau optimizer** trong cùng một giao thức có kiểm soát. Đánh giá xu hướng qua tầng, qua bước và qua nhiều seed; dùng các số đo để đặt giả thuyết, rồi kiểm chứng bằng loss và metric trên dữ liệu đánh giá thích hợp.
