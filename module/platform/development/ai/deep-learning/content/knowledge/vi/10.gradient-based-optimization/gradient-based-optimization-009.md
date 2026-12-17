# Gradient clipping theo norm và theo giá trị

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Tối ưu hóa  
> **Bối cảnh:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; lựa chọn kiến trúc và phương pháp tối ưu dựa trên kết quả thực nghiệm.

Khi huấn luyện mạng nơ-ron, backpropagation tạo ra gradient để optimizer cập nhật tham số. Đôi khi một minibatch hoặc một chuỗi rất dài làm độ lớn gradient tăng đột ngột. Kết quả có thể là loss dao động mạnh, tham số nhảy xa hoặc các giá trị `NaN`/`Inf`. **Gradient clipping** giới hạn gradient trước khi optimizer sử dụng nó, nhằm giảm ảnh hưởng của những bước cập nhật có tín hiệu quá lớn.

Hai cách thông dụng là **clipping theo norm** (*norm clipping*) và **clipping theo giá trị** (*value clipping*). Chúng đều cắt bớt gradient lớn nhưng khác nhau về quy tắc, hình học, ảnh hưởng lên hướng cập nhật và cách chọn ngưỡng. Trong PyTorch, hai API tương ứng là `torch.nn.utils.clip_grad_norm_` và `torch.nn.utils.clip_grad_value_`.

Sau bài này, người học có thể:

1. Tính bằng tay gradient sau khi clip theo chuẩn \(L_2\) và theo từng giá trị.
2. Phân biệt **global norm** trên tất cả tham số với norm tính riêng từng tensor/nhóm.
3. Đặt clipping đúng vị trí trong vòng lặp `backward → optimizer.step`, kể cả khi dùng gradient accumulation hoặc mixed precision.
4. Đọc số đo gradient norm **trước và sau clipping**, hiểu vì sao clipping không sửa được mọi lỗi tối ưu.
5. Thiết kế thí nghiệm đối chứng để so sánh không clipping, clipping theo norm và clipping theo giá trị trên cùng dữ liệu, kiến trúc và ngân sách huấn luyện.

## 1. Gradient được dùng ở đâu trong bước tối ưu?

Với tham số \(\boldsymbol\theta\) và loss minibatch \(\mathcal L(\boldsymbol\theta)\), gradient là:

\[
\mathbf g=\nabla_{\boldsymbol\theta}\mathcal L.
\]

Trong gradient descent cơ bản, một bước cập nhật là:

\[
\boldsymbol\theta_{t+1}
=\boldsymbol\theta_t-\eta\mathbf g_t,
\]

với learning rate \(\eta>0\). Nếu \(\lVert\mathbf g_t\rVert\) rất lớn, độ dịch chuyển \(\eta\mathbf g_t\) cũng có thể lớn. Trong mạng sâu hoặc mạng hồi quy qua thời gian, tích nhiều Jacobian có thể khiến một số hướng gradient bị khuếch đại mạnh.

Gradient clipping thay gradient thô \(\mathbf g_t\) bằng gradient đã xử lý \(\tilde{\mathbf g}_t\):

\[
\boldsymbol\theta_{t+1}
=\boldsymbol\theta_t-\eta\tilde{\mathbf g}_t.
\]

Đây là mô hình minh họa đối với SGD cơ bản. **Với Adam/AdamW, momentum hoặc optimizer thích nghi**, \(\tilde{\mathbf g}_t\) được đưa vào cơ chế tính trạng thái và bước cập nhật của optimizer; vì vậy không thể đồng nhất “giới hạn gradient norm bằng 1” với “giới hạn độ dài bước thay đổi tham số bằng learning rate”.

~~~mermaid
flowchart LR
    B["Minibatch"] --> F["Forward"]
    F --> L["Loss"]
    L --> BW["Backward: tạo gradient thô"]
    BW --> CK["Đo và kiểm tra gradient"]
    CK --> CL["Clipping theo norm<br/>hoặc theo giá trị"]
    CL --> OP["Optimizer step"]
    OP --> M["Tham số mới"]
~~~

**Vị trí quan trọng:** clipping diễn ra **sau `loss.backward()` và trước `optimizer.step()`**. Nó tác động lên gradient của tham số, không sửa output đã tính trong forward và không tự chỉnh trực tiếp giá trị loss.

## 2. Gradient clipping theo norm

### 2.1. Global \(L_2\)-norm clipping

Hãy xem tất cả phần tử gradient của các tham số cần cập nhật như một vector dài:

\[
\mathbf g=[g_1,g_2,\ldots,g_n]^\top,
\qquad
\lVert\mathbf g\rVert_2
=\sqrt{\sum_{i=1}^{n}g_i^2}.
\]

Với ngưỡng \(c>0\), clipping theo **global \(L_2\)-norm** dùng công thức:

\[
\boxed{
\tilde{\mathbf g}=
\begin{cases}
\mathbf g, & \lVert\mathbf g\rVert_2\le c,\\[3pt]
\displaystyle\frac{c}{\lVert\mathbf g\rVert_2}\mathbf g,
& \lVert\mathbf g\rVert_2>c.
\end{cases}
}
\]

Có thể viết gọn:

\[
\tilde{\mathbf g}
=\mathbf g\min\left(1,\frac{c}{\lVert\mathbf g\rVert_2}\right)
\]

với quy ước giữ nguyên vector khi norm bằng 0. Khi norm vượt ngưỡng, **mọi phần tử** của gradient được nhân cùng **một hệ số** \(0<\alpha<1\).

Hệ quả:

- Global \(L_2\)-norm sau clip không vượt \(c\) khi gradient hữu hạn và phép tính ổn định.
- **Hướng gradient được giữ nguyên** khi vector khác 0 và bị scale bởi cùng một hệ số dương.
- Quan hệ tỷ lệ giữa các thành phần và giữa các tensor tham số vẫn được giữ **nếu tất cả cùng thuộc một nhóm global clipping**.
- Nếu gradient vốn nhỏ hơn ngưỡng, phép toán không thay đổi nó.

Norm clipping hữu ích khi quan tâm đến **độ lớn tổng thể của tín hiệu gradient**, đặc biệt khi một minibatch có nhiều thành phần cùng tăng lớn.

### 2.2. Ví dụ tính tay

Giả sử hai gradient được gom thành vector:

\[
\mathbf g=(3,4),\qquad\lVert\mathbf g\rVert_2=5.
\]

Đặt \(c=2\). Hệ số scale:

\[
\alpha=\frac{2}{5}=0{,}4.
\]

Gradient sau clipping là:

\[
\tilde{\mathbf g}_{\mathrm{norm}}
=0{,}4(3,4)
=\boxed{(1{,}2,\ 1{,}6)}.
\]

Norm mới là \(\sqrt{1{,}2^2+1{,}6^2}=2\). Tỷ lệ giữa hai thành phần vẫn là \(3:4\).

Nếu thay đầu vào thành \((0{,}3,0{,}4)\), norm bằng \(0{,}5\) nên clipping với \(c=2\) **không có tác dụng**.

### 2.3. Tính norm trên nhiều tensor tham số

Một mạng có thể có ma trận trọng số \(W\) và vector bias \(b\), mỗi tham số mang tensor gradient riêng. Nếu gọi `clip_grad_norm_` trên **toàn bộ `model.parameters()`**, global norm theo \(L_2\) tương đương:

\[
G=\sqrt{
\lVert\nabla_W\mathcal L\rVert_2^2+
\lVert\nabla_b\mathcal L\rVert_2^2+
\cdots}.
\]

Với gradient \(g_W=(3,0)\) và \(g_b=(0,4)\), global norm vẫn là \(5\). Clip global với \(c=2\) cho:

\[
\tilde g_W=(1{,}2,0),\quad
\tilde g_b=(0,1{,}6).
\]

**Nếu gọi clip riêng trên từng tensor**, mỗi tensor có norm lần lượt 3 và 4; sau khi clip riêng với \(c=2\), chúng thành \((2,0)\) và \((0,2)\). Norm của **gradient ghép toàn mô hình** khi đó là \(\sqrt8\approx2{,}83\), vượt \(c=2\).

Vì thế, cần ghi rõ đang dùng **global norm**, **per-layer norm** hay **per-parameter-group norm**. Cùng ngưỡng số học không có cùng ý nghĩa giữa ba lựa chọn.

## 3. Gradient clipping theo giá trị

### 3.1. Giới hạn từng thành phần độc lập

Với ngưỡng giá trị \(v>0\), **value clipping** áp dụng từng tọa độ:

\[
\boxed{
\tilde g_i=
\operatorname{clip}(g_i,-v,v)
=\min\left(v,\max(-v,g_i)\right).
}
\]

Mỗi phần tử dương lớn hơn \(v\) bị đưa về \(+v\); phần tử âm nhỏ hơn \(-v\) bị đưa về \(-v\). Các phần tử nằm trong khoảng \([-v,v]\) được giữ nguyên.

Ví dụ:

\[
\mathbf g=(3,4),\quad v=2
\quad\Rightarrow\quad
\tilde{\mathbf g}_{\mathrm{value}}=\boxed{(2,2)}.
\]

Norm mới là:

\[
\lVert\tilde{\mathbf g}_{\mathrm{value}}\rVert_2
=\sqrt{2^2+2^2}=\sqrt8\approx2{,}83.
\]

**Norm toàn cục không nhất thiết nhỏ hơn 2** dù mỗi phần tử đã bị giới hạn ở 2.

### 3.2. Vì sao value clipping có thể đổi hướng gradient?

Với \(\mathbf g=(100,1)\) và \(v=2\), value clipping tạo \((2,1)\). Tỷ lệ giữa hai thành phần đổi từ \(100:1\) thành \(2:1\), tức **hướng vector thay đổi**.

Nếu global norm clipping với \(c=2\):

\[
\tilde{\mathbf g}
=\frac{2}{\sqrt{100^2+1^2}}(100,1)
\approx(1{,}9999,\ 0{,}0200).
\]

Hướng của vector vẫn gần với trục tọa độ thứ nhất như gradient gốc. Value clipping, ngược lại, giữ phần tử thứ hai nguyên và chỉ chặn phần tử quá lớn.

Điều này không khiến value clipping “sai”. Nó hữu ích khi từng tọa độ có thể xuất hiện outlier cực đoan, nhưng cần hiểu nó **thay đổi hướng của bước gradient trước optimizer**.

### 3.3. Giới hạn norm suy ra từ value clipping

Nếu gradient có \(n\) phần tử và mọi phần tử được chặn bởi \(|\tilde g_i|\le v\), thì:

\[
\lVert\tilde{\mathbf g}\rVert_2
\le v\sqrt n.
\]

Khi \(n\) lớn, chặn trên vẫn có thể rất lớn. Ví dụ, với một triệu tham số và \(v=0{,}1\), chặn trên lý thuyết của \(L_2\)-norm là \(100\), **không phải** \(0{,}1\).

Vì vậy, không nên dùng cùng con số \(c=v\) rồi cho rằng hai cách clipping có sức mạnh tương đương. Ngưỡng phải được lựa chọn và ghi nhận riêng theo tác động đo được.

## 4. So sánh trực quan và hình học

| Tiêu chí | Global norm clipping | Value clipping |
|---|---|---|
| Đối tượng bị giới hạn | **Norm của vector gradient ghép** | **Từng phần tử gradient** |
| Quy tắc | Scale toàn bộ vector khi norm vượt \(c\) | Chặn mỗi phần tử về \([-v,v]\) |
| Hướng gradient trước optimizer | **Giữ nguyên** nếu gradient khác 0 và scale cùng tỷ lệ | **Có thể thay đổi** |
| Thành phần gradient nhỏ | Có thể bị scale cùng thành phần lớn | Được giữ nguyên nếu nằm trong khoảng |
| Norm toàn cục sau clip | Không vượt \(c\) theo quy tắc đã định | Có thể vượt \(v\) nhiều lần |
| Khả năng hạn chế outlier một tọa độ | Giảm toàn bộ vector theo outlier đó | Chỉ chặn tọa độ vượt ngưỡng |
| Ngưỡng điển hình trong code | `max_norm` | `clip_value` |
| PyTorch | `clip_grad_norm_` | `clip_grad_value_` |

Trong không gian hai chiều, norm clipping theo \(L_2\) đưa các vector nằm ngoài **hình tròn** bán kính \(c\) về biên hình tròn theo cùng hướng; value clipping đưa từng tọa độ về miền **hình vuông** \([-v,v]^2\). Trong không gian \(n\) chiều, hai miền tương ứng là **quả cầu** theo \(L_2\) và **hộp** theo \(L_\infty\).

Không có cách nào chắc chắn vượt trội cho mọi nhiệm vụ. Đánh giá nên dựa vào phân phối gradient, số lần clip, tiến triển loss, độ ổn định và metric trên validation/test.

## 5. Minh họa PyTorch tối thiểu: kiểm chứng bằng tay

Các ví dụ dưới đây có thể chạy độc lập sau khi cài PyTorch. Ta chủ động tạo `torch.nn.Parameter` để quan sát `.grad` mà không cần một mô hình lớn.

### 5.1. Clip theo global \(L_2\)-norm

~~~python
import torch
from torch import nn

p = nn.Parameter(torch.tensor([0.0, 0.0]))
p.grad = torch.tensor([3.0, 4.0])

norm_before = nn.utils.clip_grad_norm_(
    [p], max_norm=2.0, norm_type=2.0
)

print("norm trước clip:", float(norm_before))   # 5.0
print("gradient sau clip:", p.grad.tolist())     # Gần [1.2, 1.6]
print("norm sau clip:", float(p.grad.norm()))     # Gần 2.0

assert torch.allclose(p.grad, torch.tensor([1.2, 1.6]),
                      atol=1e-5)
~~~

`clip_grad_norm_` thay đổi `p.grad` **in-place** và trả về **tổng norm trước clipping**. Giá trị trả về không phải norm sau clip. Một hệ số nhỏ để tránh chia 0 có thể khiến kết quả là xấp xỉ số học, nên kiểm chứng bằng `allclose` thay vì yêu cầu bằng đúng từng bit.

### 5.2. Clip theo từng giá trị

~~~python
p = nn.Parameter(torch.tensor([0.0, 0.0]))
p.grad = torch.tensor([3.0, 4.0])

result = nn.utils.clip_grad_value_([p], clip_value=2.0)

print("gradient sau clip:", p.grad.tolist())     # [2.0, 2.0]
print("norm sau clip:", float(p.grad.norm()))     # Gần 2.8284
assert torch.equal(p.grad, torch.tensor([2.0, 2.0]))

# Hàm này chỉnh gradient in-place; không dùng result làm norm.
assert result is None
~~~

### 5.3. Hai tensor: global clipping hay riêng từng tensor?

~~~python
w = nn.Parameter(torch.zeros(2))
b = nn.Parameter(torch.zeros(2))
w.grad = torch.tensor([3.0, 0.0])
b.grad = torch.tensor([0.0, 4.0])

nn.utils.clip_grad_norm_([w, b], max_norm=2.0)

assert torch.allclose(w.grad, torch.tensor([1.2, 0.0]),
                      atol=1e-5)
assert torch.allclose(b.grad, torch.tensor([0.0, 1.6]),
                      atol=1e-5)
~~~

Nếu thay bằng hai lời gọi `clip_grad_norm_([w], 2.0)` và `clip_grad_norm_([b], 2.0)`, kết quả khác vì mỗi tham số được chuẩn hóa riêng.

## 6. Đặt clipping trong một training step

Với PyTorch eager và optimizer thông thường:

~~~python
import torch
from torch import nn

model = nn.Sequential(
    nn.Linear(8, 32),
    nn.ReLU(),
    nn.Linear(32, 1),
)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
criterion = nn.BCEWithLogitsLoss()

x = torch.randn(16, 8)                       # [B=16, D=8]
target = torch.randint(0, 2, (16, 1)).float()

model.train()
optimizer.zero_grad(set_to_none=True)

logits = model(x)                            # [16, 1]
loss = criterion(logits, target)             # scalar
loss.backward()                              # Tạo p.grad

# Clip toàn bộ tham số có gradient theo global L2 norm.
norm_before = nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0,
    norm_type=2.0,
    error_if_nonfinite=True,
)
optimizer.step()                             # Dùng gradient đã clip

print("loss:", loss.detach().item())
print("global grad norm trước clip:", norm_before.item())
~~~

Muốn dùng value clipping, **thay** lời gọi `clip_grad_norm_` bằng:

~~~python
nn.utils.clip_grad_value_(
    model.parameters(),
    clip_value=0.1,
)
~~~

Hai API ở đây là **hai phương án thay thế nhau**. Không nên lần lượt gọi cả hai trong một bước rồi so sánh kết quả với riêng từng phương án; khi kết hợp, gradient bị biến đổi hai lần và trở thành một thuật toán khác.

**Các điểm cần ghi nhớ:**

- `zero_grad` thường được gọi trước forward/backward để tránh tích lũy từ bước trước. Nếu chủ đích accumulation, quy tắc sẽ khác.
- `loss.backward()` tạo gradient. Trước đó, `p.grad` có thể là `None`.
- `clip_grad_norm_`/`clip_grad_value_` chỉ thao tác lên gradient tồn tại trên các tham số truyền vào; chúng không tạo gradient cho tham số chưa được kết nối với loss.
- `optimizer.step()` phải chạy **sau clipping**.
- `error_if_nonfinite=True` của `clip_grad_norm_` giúp phát hiện global norm không hữu hạn; nếu gradient đã `NaN`/`Inf`, phải tìm nguyên nhân chứ không tin rằng clip sẽ tự sửa dữ liệu.

## 7. Ngưỡng nên chọn thế nào?

### 7.1. Không có một con số đúng cho mọi mô hình

Các giá trị như `max_norm=1.0` hay `clip_value=0.1` thường xuất hiện trong ví dụ, nhưng chúng chỉ là **điểm khởi đầu để thử**, không phải hằng số tối ưu áp dụng cho mọi bài toán.

Ngưỡng phụ thuộc:

- **Số tham số, kích thước tensor và kiến trúc**: global norm cộng đóng góp từ nhiều tensor.
- **Loss reduction**: `mean` và `sum` tạo thang gradient khác nhau.
- **Batch size** và cách tính trung bình khi gradient accumulation.
- **Optimizer và learning rate**: cùng gradient đã clip có thể tạo các thay đổi tham số khác nhau.
- **Phân phối dữ liệu**: chuỗi rất dài, outlier, nhãn nhiễu và minibatch hiếm có thể tạo spike.
- **Precision**: float32, float16, bfloat16 và trạng thái AMP ảnh hưởng miền số học.

Thay đổi ngưỡng mà đồng thời đổi learning rate hoặc batch size sẽ khiến khó xác định nguyên nhân của chênh lệch kết quả.

### 7.2. Cách khảo sát ngưỡng có căn cứ

Một quy trình thực hành:

1. Chạy baseline **không clipping** trong điều kiện kiểm soát và ghi global gradient norm trước cập nhật, số bước không hữu hạn, train/validation loss.
2. Xem phân phối norm: median, p90, p95, p99, giá trị cực đại và các spike liên quan tới minibatch nào. Nếu baseline thường xuyên mất ổn định, dùng một phiên đo chẩn đoán an toàn, không nhất thiết phải hoàn tất toàn bộ run.
3. Xác định một **lưới ngưỡng theo norm**, ví dụ `[0.5, 1.0, 2.0, 5.0]` sau khi nhìn thang số đo.
4. Với value clipping, xem **phân phối trị tuyệt đối từng phần tử** và thử một lưới ngưỡng riêng, ví dụ `[0.05, 0.1, 0.2, 0.5]`. Các lưới số ở đây chỉ để minh họa phương pháp.
5. Giữ cùng train/validation split, seed theo cặp, lịch minibatch, optimizer, ngân sách bước cập nhật và số thử nghiệm cho các phương án.
6. Chọn theo metric validation cùng độ ổn định; khóa ngưỡng trước khi báo kết quả trên test độc lập.

Không nên chọn ngưỡng chỉ để đạt một tỷ lệ clip định sẵn. **Tần suất clip** là chỉ số mô tả, còn mục tiêu chính là tối ưu ổn định và chất lượng trên dữ liệu mới.

### 7.3. Theo dõi tần suất và mức độ clipping

Với norm clipping, một bước được xem là **kích hoạt clipping** nếu `grad_norm_before > max_norm`. Có thể báo:

\[
\mathrm{clip\_rate}_{\mathrm{norm}}
=\frac{\#\{\text{bước có norm trước clip}>c\}}
{\#\{\text{bước có gradient được đo}\}}.
\]

Với value clipping, có thể báo tỷ lệ **phần tử** mà \(|g_i|>v\) trước clipping và tỷ lệ **bước** có ít nhất một phần tử vượt ngưỡng. Hai tỷ lệ này không giống clip rate theo norm.

Một model bị clip theo norm ở 95% bước có thể đang sử dụng ngưỡng quá thấp, nhưng cũng có thể nhiệm vụ có gradient lớn do cách scale loss. Cần kiểm tra phân phối và kết quả chứ không kết luận tự động.

## 8. Loss reduction và gradient accumulation

### 8.1. `mean` so với `sum`

Với batch gồm \(B\) mẫu, đặt loss từng mẫu \(\ell_i\). Hai quy tắc phổ biến:

\[
\mathcal L_{\mathrm{mean}}=\frac1B\sum_{i=1}^{B}\ell_i,
\qquad
\mathcal L_{\mathrm{sum}}=\sum_{i=1}^{B}\ell_i.
\]

Nếu các hàm khả vi ở những điểm đang xét:

\[
\nabla\mathcal L_{\mathrm{sum}}
=B\,\nabla\mathcal L_{\mathrm{mean}}.
\]

Vì vậy, cùng `max_norm=1.0` sẽ kích hoạt clipping với tần suất khác nhau nếu thay loss từ mean sang sum. Khi so sánh thí nghiệm, phải ghi **quy tắc reduction** và các trọng số/mask liên quan.

Đối với loss token-level có padding, còn phải chuẩn hóa theo số token hợp lệ hoặc quy ước trọng số đã định. Thay tổng số token giữa các batch có thể làm gradient bị scale khác nhau nếu dùng phép sum không chuẩn hóa.

### 8.2. Clipping đúng khi tích lũy gradient

Giả sử một optimizer step được tạo từ \(K\) microbatch, mỗi microbatch có loss trung bình \(\mathcal L_k\) và cùng số mẫu. Để tạo gradient trung bình của toàn bộ \(K\) microbatch, có thể tính:

\[
\mathcal L_{\mathrm{acc}}
=\frac1K\sum_{k=1}^{K}\mathcal L_k.
\]

Thực hành trong PyTorch:

~~~python
optimizer.zero_grad(set_to_none=True)

microbatches = [
    (torch.randn(4, 8), torch.rand(4, 1))
    for _ in range(4)
]
K = len(microbatches)

for micro_x, micro_y in microbatches:
    logits = model(micro_x)
    loss = nn.BCEWithLogitsLoss()(logits, micro_y)
    (loss / K).backward()  # Tích lũy gradient trung bình

# Clip một lần trên gradient đã tích lũy, trước optimizer step.
nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
~~~

**Vì sao không clip sau từng microbatch?** Nói chung:

\[
\operatorname{clip}\left(\sum_k \mathbf g_k\right)
\ne\sum_k\operatorname{clip}(\mathbf g_k).
\]

Clipping từng microbatch làm thay đổi tỷ trọng tương đối giữa các đóng góp, thậm chí khi các gradient ban đầu có khả năng bù trừ nhau. Nếu mục tiêu là clipping **gradient của optimizer step tổng**, hãy clip **sau khi tích lũy đủ**.

Nếu microbatch có số phần tử hợp lệ khác nhau, `loss/K` từ các loss trung bình **không luôn tương đương** trung bình theo toàn bộ phần tử. Khi đó cần cân theo số phần tử hợp lệ theo quy tắc mong muốn.

## 9. Mixed precision: unscale gradient trước clipping

Khi sử dụng automatic mixed precision (AMP), một số cấu hình (đặc biệt float16 với `GradScaler`) nhân loss với hệ số scale nhằm giảm nguy cơ gradient underflow. Nếu clip trực tiếp **gradient đã scale**, ngưỡng clipping sẽ áp lên sai thang đo.

Thứ tự đúng khi dùng GradScaler trong API phù hợp với thiết bị là:

~~~python
# Pseudocode: model, optimizer, criterion, x, target đã tồn tại;
# scaler và autocast_context phải được tạo bằng torch.amp phù hợp.
optimizer.zero_grad(set_to_none=True)

with autocast_context():
    logits = model(x)
    loss = criterion(logits, target)

scaler.scale(loss).backward()
scaler.unscale_(optimizer)                 # 1. Đưa grad về thang thật
nn.utils.clip_grad_norm_(                 # 2. Clip trên grad đã unscale
    model.parameters(), max_norm=1.0
)
scaler.step(optimizer)                    # 3. Bước cập nhật nếu grad hợp lệ
scaler.update()
~~~

Ở đây `autocast_context()` là ký hiệu thay thế cho context manager AMP của framework/thiết bị; **không phải hàm PyTorch tự có**. Mục tiêu đoạn mã là thể hiện chính xác thứ tự thao tác.

Một ví dụ triển khai cho **CUDA và float16**, khi thiết bị/API PyTorch hỗ trợ:

~~~python
import torch
from torch import nn

if torch.cuda.is_available():
    device = torch.device("cuda")
    model_cuda = nn.Linear(8, 1).to(device)
    optimizer_cuda = torch.optim.AdamW(
        model_cuda.parameters(), lr=1e-3
    )
    scaler = torch.amp.GradScaler("cuda")
    x_cuda = torch.randn(16, 8, device=device)
    y_cuda = torch.rand(16, 1, device=device)

    optimizer_cuda.zero_grad(set_to_none=True)
    with torch.autocast(device_type="cuda", dtype=torch.float16):
        logits = model_cuda(x_cuda)
        loss = nn.BCEWithLogitsLoss()(logits, y_cuda)

    scaler.scale(loss).backward()
    scaler.unscale_(optimizer_cuda)
    nn.utils.clip_grad_norm_(model_cuda.parameters(), max_norm=1.0)
    scaler.step(optimizer_cuda)
    scaler.update()
~~~

**Lưu ý:** Cú pháp khởi tạo GradScaler phụ thuộc phiên bản PyTorch và backend. Không phải mọi lựa chọn mixed precision đều cần GradScaler; bfloat16 thường có miền số mũ rộng hơn float16. Cần kiểm tra cách dùng tương ứng môi trường thực.

Khi có gradient accumulation với AMP, thông thường phải giữ scale nhất quán qua các microbatch của cùng optimizer step, **unscale đúng một lần trước clipping**, rồi thực hiện `step/update` theo chu kỳ tích lũy.

## 10. Không hữu hạn, gradient thiếu và optimizer state

### 10.1. Gradient không hữu hạn: phân biệt nguyên nhân

Clipping không thay thế việc kiểm tra tính đúng số học. Nếu forward đã tính `loss=NaN` do log của giá trị không hợp lệ, phép clip không thể sửa được loss đó.

Ví dụ theo dõi:

~~~python
parameters = [p for p in model.parameters() if p.grad is not None]

all_finite = all(
    bool(torch.isfinite(p.grad).all().item())
    for p in parameters
)
if not all_finite:
    raise RuntimeError("Gradient chứa NaN hoặc Inf; kiểm tra forward/loss")

norm_before = nn.utils.clip_grad_norm_(
    parameters, max_norm=1.0, error_if_nonfinite=True
)
~~~

`error_if_nonfinite=True` của `clip_grad_norm_` báo lỗi khi tổng norm không hữu hạn. Nếu pipeline chủ đích dựa vào AMP GradScaler để **phát hiện và bỏ qua** optimizer step lỗi, hãy phối hợp thứ tự thao tác và chính sách xử lý lỗi nhất quán; bật chế độ ném ngoại lệ có thể làm run dừng thay vì tự bỏ qua bước như thiết kế.

Trong các lần chạy nghiên cứu, nên ghi số step bị bỏ qua, batch gây lỗi và các tensor bất thường, thay vì im lặng và chỉ báo loss cuối cùng.

### 10.2. `p.grad is None` và gradient bằng 0 không giống nhau

Tham số có `grad=None` có thể chưa tham gia loss, bị đóng băng, bị `detach`, được reset bởi `zero_grad(set_to_none=True)` hoặc chưa gọi backward. Các hàm clip không sinh gradient cho chúng.

Tham số có gradient tensor toàn số 0 thì vẫn có gradient hợp lệ, nhưng clipping không thể biến nó thành tín hiệu học khác 0. Nếu cả mạng có gradient rất nhỏ do vanishing gradient, clipping thường **không giúp tăng** nó.

### 10.3. Adam/AdamW, weight decay và bước cập nhật

Với SGD không momentum, global norm clipping hạn chế độ dài phần cập nhật do gradient tạo ra ở một bước theo \(\eta c\), nếu xét đúng vector tham số có gradient và bỏ qua các hiệu ứng khác. Nhưng với AdamW:

- Gradient đã clip được đưa vào **ước lượng moment** và quy tắc cập nhật thích nghi.
- Adaptive scaling theo từng tọa độ có thể làm thay đổi hướng và độ lớn của **bước cập nhật tham số** so với vector gradient.
- **Decoupled weight decay** của AdamW tạo thêm thành phần thay đổi tham số không bị giới hạn chỉ bằng ngưỡng clipping gradient.

Do đó, khi cần kiểm soát bước cập nhật thực sự, hãy đo thêm \(\lVert\Delta\boldsymbol\theta\rVert\) hoặc tỷ lệ update/weight. Không gọi gradient norm là update norm.

## 11. Batch phân tán, tham số dùng chung và gradient sparse

Trong huấn luyện phân tán, clipping phải được xác định trên **gradient nào**:

- Với **data parallel** có đồng bộ gradient, bước tối ưu thường cần clipping trên **gradient đã tổng hợp từ các replica** nếu mục tiêu là giới hạn gradient chung của step. Clip riêng trên từng replica **trước khi đồng bộ** không tương đương clip sau đồng bộ.
- Với **gradient accumulation** và data parallel, phải xác định thứ tự accumulation, đồng bộ và clipping; các microbatch phải đóng góp đúng theo quy tắc loss.
- Với **tham số được chia shard** (ví dụ FSDP hoặc một số chiến lược ZeRO), norm toàn cục không thể luôn được tính bằng cách chỉ nhìn tham số cục bộ của mỗi shard. Cần dùng API thích hợp của framework phân tán để tính norm trên các shard được quản lý.
- Với **gradient sparse** (ví dụ một số embedding), không phải mọi phép clipping/backend đều hỗ trợ trực tiếp định dạng sparse. Kiểm tra khả năng hỗ trợ của API và optimizer thay vì tự chuyển toàn bộ sparse gradient sang dense với kích thước khổng lồ.

Khi làm thí nghiệm trên một GPU rồi chuyển sang nhiều GPU, cần xác minh sự tương đương của **global batch size, loss normalization, gradient aggregation** và vị trí clipping. Không nên tái sử dụng một ngưỡng chỉ vì tên mô hình không đổi.

## 12. Thí nghiệm đối chứng PyTorch: none, norm và value

Để so sánh thực nghiệm, ta dùng một bài toán **hồi quy phi tuyến tổng hợp**. Một số nhãn train được thêm nhiễu cực đoan để tạo minibatch có gradient bất thường; validation và test giữ nhãn sạch. Đây là dữ liệu mô phỏng để học cách thiết kế phép so sánh, **không đại diện cho dữ liệu công nghiệp thực**.

### 12.1. Mục tiêu và điều kiện giữ cố định

| Thành phần | Giá trị minh họa |
|---|---|
| Dữ liệu | Vector 12 đặc trưng, nhãn hồi quy có tương tác phi tuyến |
| Kiến trúc | MLP `12 → 32 → 32 → 1`, tanh |
| Loss | MSE mean |
| Optimizer | SGD, learning rate 0,02 |
| Batch size | 64 |
| Ngân sách | 240 optimizer steps, không early stopping |
| Seeds | 17, 29, 43 |
| Lịch minibatch | Cùng chuỗi index trong mỗi seed |
| So sánh chính | Không clipping; global \(L_2\)-norm `max_norm=1.0`; value `clip_value=0.2` |
| Validation | MSE trên tập dữ liệu tách riêng; train và validation dùng chung tiền xử lý |

**Hai ngưỡng `1.0` và `0.2` là minh họa**, không có nghĩa tác động clipping tương đương. Trong nghiên cứu thực, mỗi phương án nên được tuning trên validation với cùng ngân sách thử nghiệm, sau đó khóa ngưỡng trước test.

### 12.2. Tạo dữ liệu và lịch minibatch

~~~python
import math
import torch
from torch import nn
import torch.nn.functional as F

data_gen = torch.Generator(device="cpu").manual_seed(2026)
X = torch.randn(1536, 12, generator=data_gen)
y = (
    0.7 * X[:, 0:1]
    + 0.5 * X[:, 1:2] * X[:, 2:3]
    - 0.2 * X[:, 3:4]
)

# Cùng phép chia cho tất cả phương án.
indices = torch.randperm(len(X), generator=data_gen)
tr, va, te = indices[:1024], indices[1024:1280], indices[1280:]
X_train, y_train = X[tr], y[tr].clone()
X_val, y_val = X[va], y[va]
X_test, y_test = X[te], y[te]

# Nhiễu nhãn chỉ được thêm cho train. Đây là giả định của bài tập.
y_train[::128] += 8.0

STEPS = 240
BATCH_SIZE = 64

def make_schedule(seed):
    gen = torch.Generator(device="cpu").manual_seed(10_000 + seed)
    return torch.randint(
        len(X_train), (STEPS, BATCH_SIZE), generator=gen
    )
~~~

Với dữ liệu thật, phải kiểm tra rò rỉ giữa train/validation/test, đặc biệt khi các mẫu cùng đối tượng, cùng thiết bị hoặc có quan hệ thời gian. Không dùng thống kê của validation/test để điều chỉnh tiền xử lý hoặc ngưỡng.

### 12.3. Dùng cùng khởi tạo mô hình

~~~python
def make_model(seed):
    torch.manual_seed(seed)
    return nn.Sequential(
        nn.Linear(12, 32),
        nn.Tanh(),
        nn.Linear(32, 32),
        nn.Tanh(),
        nn.Linear(32, 1),
    )

@torch.no_grad()
def val_mse(model):
    model.eval()
    return F.mse_loss(model(X_val), y_val).item()

def global_grad_norm(parameters):
    # Mã minh họa: đo chuẩn L2 từ các tensor gradient có sẵn.
    sq = sum(
        p.grad.detach().float().square().sum()
        for p in parameters if p.grad is not None
    )
    return torch.sqrt(sq).item()
~~~

`global_grad_norm` chỉ dùng để ghi số đo, không clip gradient. `float()` ở đây thuận tiện để cộng tổng trên các tensor float thông thường; với mô hình lớn hoặc sharded/sparse gradients cần phép đo tương ứng backend. Ở ví dụ CPU float32 này, số đo có thể so sánh trực tiếp giữa các phương án.

### 12.4. Chạy ba phương án với các seed theo cặp

~~~python
METHODS = ("none", "norm", "value")
SEEDS = (17, 29, 43)

def run_one(method, seed):
    model = make_model(seed)
    optimizer = torch.optim.SGD(model.parameters(), lr=0.02)
    schedule = make_schedule(seed)
    params = list(model.parameters())
    history = []
    failed_step = None

    for step, ids in enumerate(schedule, start=1):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        loss = F.mse_loss(model(X_train[ids]), y_train[ids])

        if not bool(torch.isfinite(loss).item()):
            failed_step = step
            break
        loss.backward()

        all_finite = all(
            bool(torch.isfinite(p.grad).all().item())
            for p in params if p.grad is not None
        )
        if not all_finite:
            failed_step = step
            break

        before = global_grad_norm(params)
        if method == "norm":
            nn.utils.clip_grad_norm_(
                params, max_norm=1.0, error_if_nonfinite=True
            )
        elif method == "value":
            nn.utils.clip_grad_value_(params, clip_value=0.2)
        elif method != "none":
            raise ValueError(method)

        after = global_grad_norm(params)
        optimizer.step()

        if step in (1, 60, 120, 180, STEPS):
            history.append({
                "step": step,
                "train_batch_mse": loss.detach().item(),
                "grad_norm_before": before,
                "grad_norm_after": after,
                "val_mse": val_mse(model),
            })

    return {
        "method": method,
        "seed": seed,
        "steps_completed": 0 if failed_step == 1 else (
            STEPS if failed_step is None else failed_step - 1
        ),
        "failed_step": failed_step,
        "history": history,
    }

runs = [
    run_one(method, seed)
    for seed in SEEDS
    for method in METHODS
]

for run in runs:
    last = run["history"][-1] if run["history"] else None
    print(
        run["seed"], run["method"],
        "steps:", run["steps_completed"],
        "failed:", run["failed_step"],
        "last:", last,
    )
~~~

**Cách kiểm chứng tính công bằng:** tất cả phương án trong một seed được tạo từ cùng seed khởi tạo, nhận **cùng lịch chỉ số minibatch** và cùng dữ liệu. Không đổi kiến trúc, loss, LR hoặc số bước. Mỗi phương án dùng optimizer mới, không kế thừa trạng thái từ phương án khác.

Mẫu nhiễu lớn có thể kích hoạt clipping, nhưng **không bảo đảm** một phương án luôn đạt validation MSE tốt hơn. Kết quả phải do người học thực sự chạy và đo. Nếu phương án không hoàn thành đủ 240 bước do `NaN/Inf`, ghi nhận thất bại thay vì lấy số đo dở dang làm kết quả 240 bước.

### 12.5. Phân tích kết quả thay vì chọn một số đẹp nhất

Khi đã có dữ liệu đo, đặt các câu hỏi:

1. Khi không clipping, có bước nào global norm tăng đột biến? Mối liên hệ với batch chứa nhãn outlier là gì?
2. Với norm clipping, **norm sau clip có bị giới hạn gần 1.0** khi norm trước vượt 1.0 không?
3. Với value clipping, norm toàn cục sau clip có thể vẫn vượt 0.2 không? Tại sao?
4. Các phương án khác nhau bao nhiêu về validation MSE sau **cùng 240 steps**?
5. Kết luận có giữ nguyên qua ba seed không? Có seed nào đảo thứ tự phương án?
6. Nếu một phương án huấn luyện ổn định hơn, liệu hiệu quả đó đến từ clipping, hay một thay đổi không kiểm soát như thứ tự batch/optimizer?

### 12.6. Mẫu báo cáo để điền kết quả thực nghiệm

| Seed | Phương án | MSE val @240 | Grad norm trước/sau tại spike | Step bị lỗi? | Ghi chú |
|---:|---|---:|---|---|---|
| 17 | None | Đo | Đo | Ghi | Baseline |
| 17 | Norm | Đo | Đo | Ghi | \(c=1.0\) |
| 17 | Value | Đo | Đo | Ghi | \(v=0.2\) |
| 29 | None/Norm/Value | Đo | Đo | Ghi | Giữ nguyên điều kiện |
| 43 | None/Norm/Value | Đo | Đo | Ghi | Giữ nguyên điều kiện |

Không nên công bố “norm tốt hơn value” chỉ từ một seed hay một cấu hình ngưỡng. Có thể chạy lưới ngưỡng trên validation với ngân sách tuning bằng nhau và báo trung bình, độ phân tán cùng chênh lệch **theo cặp seed**.

## 13. Áp dụng trong các mô hình học sâu khác nhau

| Tác vụ / mạng | Lý do clipping có thể hữu ích | Điểm cần kiểm chứng |
|---|---|---|
| **RNN/LSTM/GRU cho âm thanh, chuỗi thời gian** | Backpropagation through time qua chuỗi dài dễ gặp spike | Global norm theo độ dài chuỗi, bước gây spike, loss theo horizon |
| **Transformer văn bản** | Nhiều tầng, loss theo token và mixed precision có thể tạo bước gradient lớn | Reduction theo token hợp lệ, AMP unscale, gradient norm trước clip |
| **CNN phân loại ảnh** | Batch outlier, augmentation mạnh hoặc learning rate lớn | Có thực sự xuất hiện gradient lớn? Clipping có cải thiện validation? |
| **GNN cho đồ thị** | Số nút/cạnh và số lượt message passing khác nhau giữa batch | Global norm theo độ lớn đồ thị, chuẩn hóa loss theo node/graph |
| **Mạng đa nhiệm** | Gradient từ các loss có thang đo khác nhau, có thể xung đột | Theo dõi gradient từng nhiệm vụ; clipping global không tự cân bằng các mục tiêu |

Clipping chỉ kiểm soát gradient; nó **không giải quyết trực tiếp** oversmoothing/oversquashing của GNN, thiếu ngữ cảnh dài của mô hình chuỗi, mất cân bằng dữ liệu hay overfitting.

Một câu hỏi thực tế trước khi bật clipping ở mọi nơi: **mô hình có bị gradient bùng nổ thật không?** Nếu không, clipping quá mạnh có thể làm giảm tốc độ học hoặc thay đổi điểm hội tụ. Đưa clipping vào pipeline cần có lý do đo được.

## 14. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `clip_grad_norm_` trả norm lớn hơn `max_norm` | Hàm trả **norm trước clip** | Đo lại `.grad` sau clip nếu muốn norm sau |
| Value clip rồi global norm vẫn cao | Chỉ giới hạn từng phần tử, không giới hạn tổng norm bằng cùng ngưỡng | Nhớ chặn trên \(v\sqrt n\); chọn phương án đúng mục tiêu |
| Clip norm theo từng layer nhưng toàn mạng vẫn vượt ngưỡng | Mỗi layer được clip riêng | Gọi một lần trên toàn bộ tham số nếu muốn global clipping |
| Không thấy tác dụng khi bật clipping | Gradient luôn dưới ngưỡng; `.grad=None`; clip đặt sai thời điểm | Log norm trước/sau, kiểm tra thứ tự backward/step |
| Loss thành `NaN` dù đã clip | Forward/loss đã không hữu hạn; AMP hoặc phép toán không ổn định | Kiểm tra `isfinite` theo pipeline, sử dụng loss ổn định |
| Huấn luyện chậm hơn hẳn sau clipping | Ngưỡng quá nhỏ hoặc bị clip gần mọi bước | Xem clip rate, gradient distribution và validation |
| Kết quả thay đổi khi dùng gradient accumulation | Clip từng microbatch, không chuẩn hóa loss phù hợp | Tích lũy đúng rồi clip một lần |
| AMP cho norm lớn bất thường | Gradient còn được nhân bởi GradScaler | `unscale_(optimizer)` trước clipping |
| Dùng AdamW nhưng update norm vẫn lớn | Adaptive moment và weight decay không bị giới hạn trực tiếp bởi gradient threshold | Theo dõi tham số trước/sau `step` |
| Kết quả nhiều GPU không giống một GPU | Tổng hợp/chuẩn hóa gradient khác, clipping trước all-reduce hoặc theo shard | Kiểm tra global batch, reduction và API distributed |
| Tham số không thay đổi vì không có gradient | `detach`, `no_grad`, frozen layer, mất kết nối đồ thị | Sửa đường gradient; clipping không tạo gradient mới |

## 15. Bài tập tự kiểm tra

Các bài dưới đây độc lập, có đủ dữ kiện để tính tay. Hãy tự giải trước khi xem phần đáp án.

### Bài 1 — So sánh hai phép clip

Cho \(\mathbf g=(6,8)\). Hãy tính:

1. Global \(L_2\)-norm clipping với \(c=5\).
2. Value clipping với \(v=5\).
3. Norm của hai vector sau clip.
4. Phương án nào giữ đúng hướng của gradient ban đầu?

### Bài 2 — Global norm và per-tensor norm

Một mô hình có hai tensor gradient \(g_A=(3,0)\) và \(g_B=(0,4)\), ngưỡng \(c=2\).

1. Tính kết quả khi clip **một lần trên cả hai tensor**.
2. Tính kết quả khi clip **riêng từng tensor**.
3. Tại sao kết quả thứ hai có global norm vượt 2?

### Bài 3 — Loss scaling

Một loss từng mẫu được cộng thay vì lấy trung bình, batch có \(B=32\). Giả sử gradient của loss trung bình có norm bằng 0.5. Gradient của loss tổng có norm bằng bao nhiêu? Với ngưỡng norm \(c=1\), hai lựa chọn reduction có kích hoạt clip giống nhau không?

### Bài 4 — Thứ tự AMP

Trong một vòng lặp AMP, người học viết:

~~~python
scaler.scale(loss).backward()
nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
scaler.step(optimizer)
scaler.update()
~~~

Điều gì sai về thứ tự thao tác? Hãy bổ sung dòng cần thiết để ngưỡng 1.0 áp đúng vào gradient thực.

### Bài 5 — Gradient accumulation

Giả sử hai microbatch sinh gradient \(g_1=(10,0)\) và \(g_2=(-10,1)\), và optimizer cần tổng gradient \(g=g_1+g_2\). Với norm clipping \(c=2\):

1. Gradient sau khi **cộng trước, clip sau** là gì?
2. Gradient khi **clip từng microbatch rồi cộng** là gì, xấp xỉ?
3. Điều này cho thấy gì về thứ tự thao tác?

### Bài 6 — Đánh giá thực nghiệm

Bạn so sánh clipping norm và value cho mạng Transformer phân loại văn bản. Run A dùng batch 32, loss mean theo token hợp lệ, clipping norm \(c=1\); run B dùng batch 64, loss sum trên mọi token và clipping value \(v=1\). Nếu B có validation accuracy cao hơn, có thể kết luận value clipping tốt hơn không? Hãy nêu các biến cần kiểm soát.

### Đáp án và tự đối chiếu

**Bài 1.** Norm ban đầu là \(\sqrt{6^2+8^2}=10\). Norm clipping \(c=5\) scale \(0.5\), tạo \((3,4)\), norm 5. Value clipping \(v=5\) tạo \((5,5)\), norm \(\sqrt{50}\approx7.071\). Global norm clipping giữ hướng của vector khác 0; value clipping làm thay đổi tỷ lệ thành phần từ \(6:8\) sang \(5:5\).

**Bài 2.** Global norm ban đầu 5; clip global \(c=2\) cho \(g_A=(1.2,0)\), \(g_B=(0,1.6)\), norm toàn mô hình 2. Clip riêng: \(g_A=(2,0)\), \(g_B=(0,2)\), norm ghép \(\sqrt8\approx2.828\). Hai ngưỡng 2 được áp **riêng**, không phải trên vector ghép.

**Bài 3.** Với cùng \(B=32\), gradient loss tổng gấp 32 lần gradient loss mean, nên norm bằng \(32\times0.5=16\). Mean không bị clip khi \(c=1\); sum bị clip. Vì vậy không thể so sánh ngưỡng khi đổi reduction mà không xét thang gradient.

**Bài 4.** Gradient sau `scaler.scale(loss).backward()` vẫn được scale. Cần thêm `scaler.unscale_(optimizer)` **trước** `clip_grad_norm_`, rồi mới `scaler.step(optimizer)` và `scaler.update()`.

**Bài 5.** Cộng trước: \(g=(0,1)\), norm 1 nên không bị clip. Clip riêng: \(\tilde g_1=(2,0)\); \(\tilde g_2\approx(-1.9901,0.1990)\) vì norm \(\sqrt{101}\). Cộng hai vector cho \((0.0099,0.1990)\), **khác** \((0,1)\). Clipping và phép cộng không giao hoán. Nếu muốn **gradient trung bình** thay vì tổng, phải quy định phép chia trước khi tính ngưỡng.

**Bài 6.** **Không thể kết luận** giá trị khác biệt do clipping vì đã đổi batch size, loss reduction và có thể tổng số token/bước. Cần giữ cùng model, trọng số ban đầu theo seed, dữ liệu/split, cách chuẩn hóa loss theo token, lịch minibatch, optimizer, learning rate, ngân sách steps và precision; sau đó thử các ngưỡng riêng trên validation với ngân sách tuning tương đương, báo nhiều seed và test độc lập.

## 16. Checklist triển khai clipping đúng

| Câu hỏi | Điều kiện cần kiểm tra |
|---|---|
| Vì sao cần clipping? | Đã quan sát gradient spike, bước mất ổn định hay `NaN/Inf` do gradient chưa? |
| Muốn giới hạn gì? | Global norm của cả mô hình hay từng tọa độ gradient? |
| Có chọn đúng API? | `clip_grad_norm_` và `clip_grad_value_` khác nhau về quy tắc, hướng và norm |
| Đặt đúng vị trí? | Sau backward, trước optimizer step; sau accumulation |
| AMP đã được xử lý? | Unscale gradient trước clipping khi dùng GradScaler |
| Dùng global norm thật? | Toàn bộ tham số liên quan cùng được truyền cho một lần clip |
| Loss/batch nhất quán? | Reduction, batch size, token mask và trọng số loss có được ghi rõ? |
| Số học an toàn? | Input, loss và gradient có hữu hạn? Có dùng loss ổn định? |
| Ngưỡng có bằng chứng? | Đã xem phân phối norm, tỷ lệ clip, validation metric và thử ngưỡng phù hợp? |
| So sánh có công bằng? | Cùng kiến trúc, split, seeds, optimizer, lịch batch, precision, ngân sách |
| Dùng nhiều GPU/sharding? | Clipping trên gradient tổng hợp và API hỗ trợ đúng chiến lược phân tán? |
| Kết luận đã đủ? | Báo loss/metric, gradient trước-sau, tỷ lệ lỗi, thời gian và độ biến thiên nhiều seed |

**Ghi nhớ:** **norm clipping** giảm **toàn bộ vector gradient theo cùng tỷ lệ** khi norm vượt ngưỡng, thường giữ hướng trước optimizer; **value clipping** giới hạn **từng thành phần**, có thể đổi hướng và không bảo đảm global norm nhỏ hơn cùng con số ngưỡng. Clipping có thể hạn chế tác động của gradient bùng nổ nhưng không khôi phục gradient biến mất, không sửa forward `NaN` và không bảo đảm optimizer hội tụ. Trong thực hành học sâu, hãy chọn cách clip theo **đại lượng cần kiểm soát**, đặt clipping đúng thời điểm, đo kết quả trên cùng điều kiện thí nghiệm và giữ validation/test độc lập.
