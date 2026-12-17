# Phát hiện NaN, Inf và giá trị gradient bất thường

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **NaN**, **+Inf/-Inf**, gradient quá lớn, gradient gần bằng 0 và tham số đã bị nhiễm giá trị không hữu hạn.
2. Thiết kế điểm kiểm tra trong vòng huấn luyện: dữ liệu đầu vào, activation, logits, loss, gradient, tham số và trạng thái optimizer.
3. Giải thích các nguyên nhân số học như chia cho 0, log/sqrt ngoài miền xác định, exponential overflow, loss không ổn định, learning rate quá cao và mixed precision.
4. Đọc gradient norm, max absolute gradient, tỷ lệ gradient bằng 0 và xu hướng qua từng tầng để phân biệt vanishing, exploding và lỗi tính toán.
5. Dùng PyTorch để kiểm tra finite values, phát hiện backward lỗi, clipping gradient đúng thứ tự và xử lý an toàn khi một batch có vấn đề.
6. Xây dựng quy trình tái hiện, khoanh vùng, khắc phục và xác minh lỗi; biết khi nào phải quay lại checkpoint tốt gần nhất.

Bài thuộc chương **Quy trình huấn luyện** của module **AI_DEEP_LEARNING**. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Một vòng train chỉ đáng tin khi các phép tính và trạng thái mô hình vẫn hữu hạn, gradient mang quy mô hợp lý và lỗi được phát hiện trước khi làm hỏng nhiều bước huấn luyện.

> **Nguyên tắc:** Phát hiện giá trị bất thường là bước chẩn đoán, không phải cách che lỗi. Không tự động thay mọi NaN bằng 0, bỏ qua mọi batch lỗi, hoặc clip gradient vô hạn mà không tìm nguyên nhân.

## 1. NaN, Inf và gradient bất thường là gì?

### 1.1. NaN — Not a Number

**NaN** biểu diễn một kết quả số học không xác định hoặc không biểu diễn được theo quy tắc số thực dấu phẩy động. Ví dụ:

\[
\frac{0}{0}=\mathrm{NaN},\qquad
\sqrt{-1}=\mathrm{NaN}
\]

trong số học thực. NaN có tính chất đặc biệt: phép so sánh bằng với chính nó cũng sai, tức \(\mathrm{NaN}\ne\mathrm{NaN}\). Vì vậy, kiểm tra kiểu x bằng x không phải cách rõ ràng để phát hiện lỗi; hãy dùng phép kiểm tra hữu hạn hoặc isNaN.

Một NaN xuất hiện ở đầu vào, activation, loss, gradient hoặc tham số có thể lan sang nhiều phép toán tiếp theo. Khi loss đã là NaN, optimizer thường không thể cập nhật tham số theo hướng có ý nghĩa.

### 1.2. Inf — vô cực dương hoặc âm

\[
\frac{1}{0^+}\rightarrow+\infty,\qquad
\frac{1}{0^-}\rightarrow-\infty.
\]

Trong máy tính, **+Inf/-Inf** cũng có thể xuất hiện khi kết quả vượt miền biểu diễn của kiểu số. Ví dụ exponential của một số rất lớn có thể overflow thành Inf. Một số phép toán tiếp theo có thể biến Inf thành NaN:

\[
\infty-\infty=\mathrm{NaN},\qquad
0\times\infty=\mathrm{NaN}.
\]

Do đó, cần phát hiện **cả NaN lẫn Inf**. Chỉ kiểm tra NaN sẽ bỏ sót Inf.

### 1.3. Gradient bất thường không nhất thiết là NaN/Inf

Gradient vẫn có thể là số hữu hạn nhưng gây khó khăn cho huấn luyện:

- **Exploding gradient:** norm gradient tăng rất lớn, có thể làm tham số nhảy xa, loss dao động hoặc nhanh chóng thành Inf/NaN.
- **Vanishing gradient:** gradient rất nhỏ qua nhiều tầng hoặc bước thời gian, khiến tham số ở các tầng trước gần như không được cập nhật.
- **Gradient bằng 0:** có thể là hành vi đúng ở nhánh ReLU âm, tham số bị đóng băng, nhánh không được dùng; cũng có thể là dấu hiệu dead neuron hoặc lỗi ngắt computation graph.
- **Gradient không nhất quán:** một tầng có norm lớn bất thường, dấu/độ lớn thay đổi mạnh giữa batch, hoặc phần lớn tham số không nhận gradient ngoài dự kiến.

Không có một ngưỡng norm duy nhất phù hợp cho mọi mô hình. Gradient norm phụ thuộc số tham số, batch, loss reduction, kiểu số, kiến trúc và đơn vị dữ liệu. Cần theo dõi **xu hướng, phân bố theo tầng và quan hệ với loss/metric**, không kết luận chỉ từ một con số.

### 1.4. Bảng nhận diện nhanh

| Giá trị quan sát | Ý nghĩa | Việc cần kiểm tra |
|---|---|---|
| NaN trong input | Dữ liệu hoặc tiền xử lý đã tạo giá trị không xác định. | File nguồn, phép chia, phép biến đổi, mask và bước chuẩn hóa. |
| Inf trong activation/logits | Có thể do overflow, scale quá lớn hoặc phép toán không ổn định. | Phân phối input, trọng số, exponential, precision và normalization. |
| Loss hữu hạn nhưng rất lớn | Mô hình dự đoán rất sai hoặc loss có scale/target bất thường. | Nhãn, đơn vị target, logits, reduction và learning rate. |
| Gradient norm tăng đột ngột | Exploding gradient, batch ngoại lệ hoặc loss scale thay đổi. | Gradient từng tầng, batch cụ thể, optimizer và clipping. |
| Gradient rất nhỏ ở tầng đầu | Vanishing gradient, saturation, nhánh bị chặn hoặc scale không phù hợp. | Activation/pre-activation, đạo hàm, residual path và gradient norm theo tầng. |
| Tham số thành NaN sau optimizer step | Gradient hoặc trạng thái optimizer đã làm hỏng tham số. | Kiểm tra trước/sau step, optimizer state và checkpoint. |

## 2. Theo dõi các điểm trong một vòng huấn luyện

Một lỗi số học có thể xuất hiện ở bất kỳ đoạn nào. Nếu chỉ kiểm tra loss cuối epoch, ta có thể mất hàng nghìn bước trước khi phát hiện lỗi.

~~~mermaid
flowchart TD
    A["Batch dữ liệu"] --> B["Kiểm tra input, target, mask"]
    B --> C["Forward: activation và logits"]
    C --> D["Kiểm tra output"]
    D --> E["Tính loss"]
    E --> F["Kiểm tra loss"]
    F --> G["Backward: tính gradient"]
    G --> H["Kiểm tra gradient từng tầng"]
    H --> I["Unscale nếu dùng AMP"]
    I --> J["Gradient clipping nếu cần"]
    J --> K["Optimizer step"]
    K --> L["Kiểm tra tham số và optimizer state"]
    L --> M["Log metric và checkpoint"]
    M --> A
~~~

Các điểm kiểm tra nên theo thứ tự:

1. **Dữ liệu:** input hữu hạn, đúng dtype/shape/range; target đúng kiểu và miền giá trị.
2. **Forward:** activation trung gian, logits và output không có NaN/Inf.
3. **Loss:** loss hữu hạn, reduction và mask đúng.
4. **Backward:** gradient của từng nhóm tham số hữu hạn; theo dõi norm và giá trị cực đại.
5. **Optimizer:** nếu dùng mixed precision, unscale gradient trước khi kiểm tra/clipping; kiểm tra optimizer state khi nghi ngờ.
6. **Sau cập nhật:** tham số vẫn hữu hạn; nếu đã bị nhiễm NaN/Inf, phục hồi checkpoint tốt gần nhất thay vì tiếp tục.

Không nhất thiết phải đồng bộ CPU-GPU và kiểm tra từng tensor lớn ở mọi step trong huấn luyện tốc độ cao. Có thể bật kiểm tra đầy đủ khi debug, sau đó chuyển sang logging theo tần suất phù hợp; nhưng vẫn nên giữ kiểm tra loss/gradient và cơ chế dừng an toàn.

## 3. Nguyên nhân thường gặp trong forward pass và loss

### 3.1. Chia cho 0 hoặc mẫu số quá nhỏ

Ví dụ:

\[
z=\frac{x-\mu}{\sigma},\quad \sigma=0
\]

hoặc chuẩn hóa bằng norm rất gần 0. Cách xử lý phụ thuộc ý nghĩa toán học: có thể thêm \(\varepsilon\) vào phương sai/norm theo đúng định nghĩa, loại bỏ đặc trưng hằng hoặc sửa dữ liệu. **Không thêm epsilon tùy tiện vào mọi mẫu số** vì điều đó có thể làm đổi mục tiêu và scale của mô hình.

### 3.2. Logarithm và căn bậc hai ngoài miền xác định

- \(\log(x)\) trong số thực yêu cầu \(x>0\).
- \(\sqrt{x}\) yêu cầu \(x\ge0\).
- \(\log(1-p)\) không ổn định nếu \(p\) bị làm tròn thành 1.

Trong phân loại, nên dùng loss nhận **logits thô** như BCEWithLogitsLoss hoặc CrossEntropyLoss, thay vì tự áp sigmoid/softmax rồi lấy log bằng phép tính ngây thơ. Khi tính log-sum-exp, dùng công thức ổn định số.

### 3.3. Exponential overflow và softmax không ổn định

Softmax dạng ngây thơ:

\[
p_i=\frac{e^{z_i}}{\sum_j e^{z_j}}
\]

có thể overflow khi logits lớn. Một cách ổn định là trừ giá trị lớn nhất:

\[
p_i=\frac{e^{z_i-m}}{\sum_j e^{z_j-m}},
\qquad m=\max_j z_j.
\]

Trừ cùng một hằng số khỏi tất cả logits không làm thay đổi softmax. Trong framework, ưu tiên hàm loss/softmax đã được triển khai ổn định số.

### 3.4. Mask hoặc reduction sai

Một số lỗi thường gặp:

- Mask có toàn phần tử không hợp lệ nhưng loss vẫn chia cho số phần tử hợp lệ bằng 0.
- Padding token được đưa vào loss như nhãn thật.
- Chia loss cho batch size cấu hình trong khi batch cuối nhỏ hơn.
- Dùng mean hai lần, làm gradient nhỏ hơn dự kiến; hoặc dùng sum thay vì mean, làm scale gradient tăng theo số phần tử.
- Target chứa NaN/Inf hoặc giá trị ngoài miền, ví dụ xác suất BCE không nằm trong \([0,1]\), nhãn class index âm hoặc vượt số lớp.

Với masked loss, phải bảo đảm mẫu số dương và tính trên **đúng số phần tử hợp lệ**:

\[
J_{\mathrm{masked}}=
\frac{\sum_i m_i\ell_i}{\sum_i m_i},
\qquad \sum_i m_i>0.
\]

Nếu \(\sum_i m_i=0\), batch không chứa mục tiêu hợp lệ; cần bỏ qua theo quy tắc được thiết kế và ghi log, không thay mẫu số bằng một con số tùy ý rồi coi loss là hợp lệ.

### 3.5. Dữ liệu hoặc preprocessing có vấn đề

Nguồn lỗi có thể là file ảnh hỏng, audio chứa giá trị bất thường, token id sai, cảm biến trả sentinel value, chia theo standard deviation bằng 0, chuẩn hóa bằng thống kê rò rỉ, phép biến đổi log trên giá trị âm hoặc chuyển dtype làm tràn số.

Nên kiểm tra **trước và sau từng bước preprocessing** trên một batch đại diện. Nếu dữ liệu đầu vào đã NaN, gradient clipping không thể sửa được nguồn lỗi.

## 4. Nguyên nhân trong backward pass và cập nhật tham số

### 4.1. Learning rate quá cao

Với SGD:

\[
\theta_{t+1}=\theta_t-\eta g_t.
\]

Nếu \(\eta\) quá lớn, tham số có thể nhảy qua vùng loss thấp, tăng mạnh activation và gradient, rồi gây overflow. Hãy quan sát loss, gradient norm và tham số theo step; giảm learning rate có kiểm soát và chạy lại từ checkpoint tốt.

### 4.2. Khởi tạo và activation

- Trọng số khởi tạo quá lớn có thể đẩy sigmoid/tanh vào vùng bão hòa hoặc làm activation tăng qua nhiều tầng.
- ReLU có thể tạo gradient 0 trên nhánh âm; nếu neuron luôn âm trên dữ liệu train, nó có thể trở thành dead neuron.
- Mạng sâu không có thiết kế phù hợp có thể khiến gradient co lại hoặc phóng đại qua nhiều phép nhân ma trận.
- Residual connections, normalization và initialization phù hợp có thể cải thiện dòng gradient, nhưng không tự bảo đảm mọi gradient hữu hạn.

### 4.3. Optimizer state

Adam/AdamW lưu các moment của gradient. Nếu gradient đã có Inf/NaN, trạng thái tích lũy cũng có thể bị nhiễm; dù batch tiếp theo có gradient hữu hạn, optimizer state hỏng vẫn có thể tạo cập nhật sai. Kiểm tra chỉ tham số mà không kiểm tra trạng thái optimizer có thể bỏ sót nguyên nhân.

Không tự đặt lại optimizer state giữa chừng mà không ghi nhận: làm vậy thay đổi thuật toán và có thể che dấu lỗi. Khi state không hữu hạn, phương án an toàn thường là **khôi phục cả model và optimizer từ checkpoint tốt**, rồi sửa nguyên nhân trước khi chạy lại.

### 4.4. Mixed precision và giới hạn biểu diễn

Float16 có dải biểu diễn hữu hạn hẹp hơn float32; gradient nhỏ có thể underflow về 0, còn giá trị lớn có thể overflow thành Inf. **Automatic Mixed Precision (AMP)** thường dùng autocast và loss scaling cho float16 để tăng tốc mà giảm nguy cơ gradient underflow:

1. Scale loss trước backward.
2. Tính gradient theo loss đã scale.
3. **Unscale** gradient về thang thực trước khi kiểm tra norm hoặc clipping.
4. Nếu phát hiện Inf/NaN, GradScaler bỏ qua optimizer step và điều chỉnh scale.

Bfloat16 có dải exponent gần float32 hơn float16, nên thường ít cần loss scaling hơn, nhưng độ chính xác phần định trị thấp hơn; vẫn cần kiểm tra kết quả và khả năng hỗ trợ của thiết bị.

### 4.5. Lỗi trong gradient accumulation hoặc phân tán

Gradient có thể tăng sai quy mô nếu:

- Không chia loss đúng theo số mẫu/token hợp lệ trong cửa sổ accumulation.
- Quên zero_grad khi không chủ đích tích lũy gradient.
- Chia gradient hai lần hoặc cộng gradient từ batch trước ngoài ý muốn.
- Các worker phân tán dùng loss reduction khác nhau hoặc đồng bộ gradient không đúng.

Hãy ghi rõ **micro-batch, effective batch, số bước accumulation, reduction và số mẫu/token hợp lệ** khi tái hiện lỗi.

## 5. Phân biệt exploding gradient, vanishing gradient và NaN/Inf

### 5.1. Exploding gradient

Một chỉ số thường dùng là global L2 norm:

\[
\boxed{\|g\|_2=\sqrt{\sum_{k=1}^{P}g_k^2}.}
\]

Nếu norm tăng đột ngột qua nhiều step hoặc một nhóm tầng có gradient lớn hơn hẳn các tầng khác, cần kiểm tra exploding gradient. Nhưng norm lớn **không tự động là lỗi**: loss dạng tổng, batch lớn hoặc mô hình nhiều tham số có thể tạo norm lớn hơn. So sánh trong cùng cách chuẩn hóa loss, batch và mô hình.

### 5.2. Vanishing gradient

Nếu gradient norm của các tầng gần đầu vào luôn rất nhỏ so với các tầng cuối, mạng có thể học chậm ở tầng đầu. Nguyên nhân có thể là đạo hàm sigmoid/tanh gần 0, chuỗi nhân Jacobian, khởi tạo, kiến trúc hoặc dữ liệu. Cần xem gradient qua nhiều step và activation/pre-activation, không kết luận từ một batch đơn lẻ.

### 5.3. Gradient bằng 0 có thể đúng

Gradient 0 có thể xuất hiện khi:

- ReLU nhận đầu vào âm.
- Một tham số được cố ý đóng băng (requires_grad=False).
- Một nhánh không tham gia tính loss ở batch hiện tại.
- Mask loại bỏ một vị trí.
- Hàm loss đạt vùng có đạo hàm bằng 0.

Nó đáng nghi khi **toàn bộ tầng cần học** luôn không có gradient hoặc gradient bằng 0 ngoài dự kiến. Kiểm tra grad is None khác với tensor gradient có toàn số 0: trường hợp đầu có thể là tham số không nằm trên computation graph, trường hợp sau là graph có tính gradient nhưng giá trị gradient bằng 0.

### 5.4. Theo dõi gradient theo tầng

Một bảng log hữu ích:

| Tầng/nhóm tham số | Gradient L2 norm | Max \(|g|\) | Tỷ lệ phần tử bằng 0 | Có NaN/Inf? |
|---|---:|---:|---:|---|
| Embedding / stem | đo theo step | đo | đo | kiểm tra |
| Block đầu | đo theo step | đo | đo | kiểm tra |
| Block giữa | đo theo step | đo | đo | kiểm tra |
| Head / output | đo theo step | đo | đo | kiểm tra |

Không so norm giữa các tầng mà không xét số phần tử: một tầng có nhiều tham số hơn có thể có global norm lớn hơn. Nên theo dõi thêm norm trung bình hoặc RMS gradient:

\[
\operatorname{RMS}(g)=\sqrt{\frac1P\sum_{k=1}^{P}g_k^2}
=\frac{\|g\|_2}{\sqrt P}.
\]

## 6. Quy trình chẩn đoán theo thứ tự

Khi gặp NaN/Inf, hãy **tìm bước đầu tiên tạo giá trị không hữu hạn**. Bắt đầu từ bước cuối thường chỉ thấy hậu quả đã lan rộng.

1. **Ghi nhận chính xác:** epoch, optimizer step, batch id, seed, learning rate, dtype, device, shape và checkpoint gần nhất.
2. **Tái hiện bằng cùng batch:** lưu chỉ số/mã định danh mẫu và dữ liệu đã tiền xử lý; tắt augmentation ngẫu nhiên nếu cần khoanh vùng.
3. **Kiểm tra input/target/mask:** xác nhận tất cả giá trị float hữu hạn, nhãn hợp lệ, denominator của mask khác 0.
4. **Kiểm tra forward theo tầng:** tìm activation hoặc logits đầu tiên có NaN/Inf; in min/max/mean và norm trên tensor hữu hạn.
5. **Kiểm tra loss:** tính lại trên cùng output/target; xem log, exp, softmax, reduction và scale.
6. **Kiểm tra backward:** bật anomaly detection khi debug; kiểm tra gradient theo từng tham số/tầng, phân biệt None, zero và non-finite.
7. **Kiểm tra optimizer:** xác minh gradient đã unscale trước clipping, optimizer state hữu hạn và zero_grad đặt đúng chỗ.
8. **Thử cấu hình ổn định hơn:** tắt AMP để so float32, giảm learning rate, dùng loss ổn định, clipping có ngưỡng và kiểm tra batch nhỏ.
9. **Xác minh lại:** chạy lại cùng batch, sau đó vài trăm step và validation; so metric, gradient norm và trạng thái tham số.
10. **Phục hồi nếu cần:** nếu tham số/state đã NaN/Inf, tải checkpoint tốt gần nhất; không tiếp tục từ mô hình đã nhiễm.

~~~mermaid
flowchart TD
    A["Phát hiện NaN / Inf / gradient bất thường"] --> B{"Input và target hữu hạn?"}
    B -->|Không| C["Sửa dữ liệu / preprocessing / mask"]
    B -->|Có| D{"Forward và logits hữu hạn?"}
    D -->|Không| E["Khoanh vùng layer, dtype, phép toán"]
    D -->|Có| F{"Loss hữu hạn?"}
    F -->|Không| G["Sửa loss, label, reduction, denominator"]
    F -->|Có| H{"Gradient hữu hạn và quy mô hợp lý?"}
    H -->|Không| I["Anomaly detection, LR, AMP, backward, clipping"]
    H -->|Có| J{"Tham số và optimizer state hữu hạn sau step?"}
    J -->|Không| K["Khôi phục checkpoint, kiểm tra optimizer state"]
    J -->|Có| L["Theo dõi validation và tái lập"]
    C --> L
    E --> L
    G --> L
    I --> L
    K --> L
~~~

## 7. Kiểm tra finite values và thống kê tensor bằng PyTorch

Phép kiểm tra torch.isfinite(x) trả về mask cho biết mỗi phần tử có hữu hạn hay không. Có thể xây hàm kiểm tra dùng trong debug:

~~~python
import torch


def check_finite(name, tensor):
    if tensor is None:
        print(f"{name}: None")
        return False

    finite_mask = torch.isfinite(tensor)
    if not bool(finite_mask.all().item()):
        bad_count = int((~finite_mask).sum().item())
        print(f"[NON-FINITE] {name}: {bad_count} phần tử NaN/Inf")
        return False

    # Chỉ tính thống kê sau khi xác nhận hữu hạn.
    values = tensor.detach().float()
    print(
        f"[OK] {name}: shape={tuple(tensor.shape)}, "
        f"min={values.min().item():.4e}, "
        f"max={values.max().item():.4e}, "
        f"mean={values.mean().item():.4e}"
    )
    return True


def check_batch(x, target):
    x_ok = check_finite("input", x) if x.is_floating_point() else True
    # Target phân loại dạng integer không chứa NaN/Inf.
    if target.is_floating_point():
        target_ok = check_finite("target", target)
    else:
        target_ok = True
    return x_ok and target_ok


# Ví dụ:
x = torch.randn(8, 3, 32, 32)
target = torch.randint(0, 5, (8,))
assert check_batch(x, target)
~~~

**Lưu ý hiệu năng:** .all().item(), .min().item() và .max().item() có thể gây đồng bộ CPU-GPU. Đây là công cụ debug hữu ích, nhưng không nhất thiết nên gọi cho mọi activation ở mọi step trong production training. Có thể kiểm tra theo tần suất, hoặc dùng profiler/hook trong giai đoạn tái hiện.

### 7.1. Kiểm tra output và loss trước backward

~~~python
import torch
from torch import nn

model = nn.Sequential(nn.Linear(16, 32), nn.ReLU(), nn.Linear(32, 3))
loss_fn = nn.CrossEntropyLoss()
optimizer = torch.optim.SGD(model.parameters(), lr=0.01)

x = torch.randn(8, 16)
y = torch.randint(0, 3, (8,), dtype=torch.long)

optimizer.zero_grad(set_to_none=True)
logits = model(x)

if not bool(torch.isfinite(logits).all().item()):
    raise FloatingPointError("Logits chứa NaN hoặc Inf")

loss = loss_fn(logits, y)
if not bool(torch.isfinite(loss).item()):
    raise FloatingPointError("Loss chứa NaN hoặc Inf")

loss.backward()
~~~

CrossEntropyLoss cần logits shape [B, số_lớp] và nhãn class index hợp lệ shape [B] trong ví dụ này. Nếu đổi sang BCE đa nhãn, shape và miền giá trị target cần được thiết kế lại.

## 8. Kiểm tra gradient theo tham số và phát hiện bất thường

Sau backward, gradient nằm trong parameter.grad. Có thể tổng hợp theo tên tham số:

~~~python
def summarize_gradients(model):
    summaries = []
    for name, parameter in model.named_parameters():
        grad = parameter.grad
        if grad is None:
            summaries.append((name, "NONE", None, None, None))
            continue

        if not bool(torch.isfinite(grad).all().item()):
            summaries.append((name, "NON-FINITE", None, None, None))
            continue

        g = grad.detach().float()
        norm = g.norm(p=2).item()
        max_abs = g.abs().max().item()
        zero_fraction = (g == 0).float().mean().item()
        summaries.append((name, "OK", norm, max_abs, zero_fraction))

    return summaries


for item in summarize_gradients(model):
    print(item)
~~~

### 8.1. Đọc kết quả

- **NONE:** tham số không có gradient. Kiểm tra nó có được cố ý đóng băng, có tham gia forward và có nối đến loss không.
- **NON-FINITE:** gradient có NaN/Inf; không gọi optimizer step.
- **Norm rất lớn:** kiểm tra batch cụ thể, loss scale, learning rate và exploding gradient.
- **Norm gần 0 hoặc tỷ lệ zero cao:** xem activation, mask, nhánh không hoạt động, saturation và việc freeze tham số.

Tỷ lệ gradient bằng 0 cao không tự động là lỗi, đặc biệt với ReLU hoặc embedding sparse. So sánh qua nhiều batch và với vai trò của từng tầng.

### 8.2. Kiểm tra gradient toàn mô hình

Nếu tất cả gradient là dense và cùng thuộc một mô hình:

\[
\|g\|_2=\sqrt{\sum_l\|g_l\|_2^2}.
\]

Trong PyTorch có thể dùng torch.nn.utils.clip_grad_norm_ để vừa tính norm toàn cục vừa clipping. Hàm trả về **norm trước khi clipping**. Chỉ nên dùng sau khi gradient đã được kiểm tra hữu hạn; error_if_nonfinite=True giúp báo lỗi nếu norm không hữu hạn.

## 9. Gradient clipping: biện pháp kiểm soát, không phải thuốc chữa mọi lỗi

Với clipping theo norm và ngưỡng \(c>0\):

\[
\boxed{
g_{\mathrm{clip}}
=g\cdot\min\left(1,\frac{c}{\|g\|_2+\varepsilon}\right).
}
\]

Nếu \(\|g\|_2\le c\), gradient giữ nguyên. Nếu vượt ngưỡng, toàn bộ vector gradient được co lại sao cho norm xấp xỉ \(c\). Clipping theo **value** thì giới hạn từng phần tử riêng lẻ; hai cách không giống nhau.

### 9.1. Khi nào clipping hữu ích?

- RNN/sequence model hoặc mạng sâu có gradient norm đôi lúc tăng mạnh.
- Batch ngoại lệ làm gradient rất lớn nhưng vẫn hữu hạn.
- Muốn giới hạn kích thước cập nhật trong một phạm vi được kiểm chứng.

### 9.2. Khi nào clipping không giải quyết nguyên nhân?

- Input hoặc logits đã NaN/Inf.
- Loss có mẫu số bằng 0 hoặc nhãn sai.
- Gradient đã bị overflow thành Inf trước khi clipping.
- Learning rate quá cao khiến bước cập nhật vẫn không ổn định.
- Optimizer state đã nhiễm NaN/Inf.

Không dùng clipping để hợp thức hóa một mô hình liên tục tạo gradient cực lớn. Hãy ghi **norm trước clipping**, tỷ lệ step bị clip và kết quả validation để biết ngưỡng có đang cắt gradient thường xuyên hay không.

### 9.3. Ví dụ PyTorch: kiểm tra trước khi clip

~~~python
optimizer.zero_grad(set_to_none=True)
logits = model(x)
loss = loss_fn(logits, y)

if not torch.isfinite(loss):
    raise FloatingPointError("Loss không hữu hạn; dừng trước backward")

loss.backward()

bad_grads = [
    name for name, p in model.named_parameters()
    if p.grad is not None and not torch.isfinite(p.grad).all()
]
if bad_grads:
    optimizer.zero_grad(set_to_none=True)
    raise FloatingPointError(f"Gradient không hữu hạn: {bad_grads}")

total_norm = torch.nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0,
    error_if_nonfinite=True,
)
print("Gradient norm trước clipping:", float(total_norm))

optimizer.step()

bad_params = [
    name for name, p in model.named_parameters()
    if not torch.isfinite(p).all()
]
if bad_params:
    raise FloatingPointError(
        f"Tham số hỏng sau optimizer step: {bad_params}; "
        "phục hồi checkpoint tốt gần nhất"
    )
~~~

Ví dụ dùng max_norm=1.0 chỉ để minh họa; **không phải ngưỡng chuẩn** cho mọi mạng. Cần xác định ngưỡng từ quy mô gradient, kiến trúc và thực nghiệm. Nếu phát hiện tham số hỏng sau step, không nên tiếp tục train từ trạng thái đó.

## 10. PyTorch anomaly detection và khoanh vùng backward

Autograd anomaly detection có thể giúp tìm phép toán trong forward đã tạo ra gradient NaN khi backward. Bật trong đoạn tái hiện nhỏ:

~~~python
with torch.autograd.detect_anomaly(check_nan=True):
    logits = model(x)
    loss = loss_fn(logits, y)
    loss.backward()
~~~

Anomaly detection lưu thông tin traceback và làm chậm đáng kể, nên **chỉ bật khi debug**, không để mặc định trong huấn luyện dài. Nó giúp xác định operation gây gradient bất thường, nhưng không tự giải thích tại sao dữ liệu, loss hoặc tham số ban đầu sai.

### 10.1. Kiểm tra activation theo module

Một cách debug là gắn forward hook cho các lớp:

~~~python
def make_finite_hook(module_name):
    def hook(module, inputs, output):
        if isinstance(output, torch.Tensor):
            if not torch.isfinite(output).all():
                raise FloatingPointError(
                    f"Activation không hữu hạn tại {module_name} "
                    f"({module.__class__.__name__})"
                )
    return hook


handles = []
for name, module in model.named_modules():
    if name:  # bỏ module gốc để tránh trùng thông báo
        handles.append(
            module.register_forward_hook(make_finite_hook(name))
        )

# Chạy một batch tái hiện lỗi:
# logits = model(x)

for handle in handles:
    handle.remove()
~~~

Hook này minh họa kiểm tra **output của module**, không bắt được mọi tensor trung gian trong một module tự viết phức tạp. Nếu lỗi xảy ra bên trong forward trước khi module trả output, cần chèn kiểm tra ngay sau phép toán nghi ngờ hoặc chia nhỏ module để khoanh vùng.

## 11. Mixed precision: kiểm tra và xử lý đúng thứ tự

Khi dùng float16 AMP, không nên clip gradient đã scale. Quy trình đúng:

1. Forward trong autocast.
2. Tính loss.
3. scaler.scale(loss).backward().
4. scaler.unscale_(optimizer) để đưa gradient về thang thực.
5. Kiểm tra norm và clip gradient.
6. scaler.step(optimizer) và scaler.update().

~~~python
import torch
from torch import nn

# Ví dụ CUDA với PyTorch 2.x và thiết bị hỗ trợ autocast float16.
device = torch.device("cuda")
model = model.to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-4)
scaler = torch.amp.GradScaler("cuda")

for x, y in train_loader:
    x = x.to(device, non_blocking=True)
    y = y.to(device, non_blocking=True)
    optimizer.zero_grad(set_to_none=True)

    with torch.autocast(device_type="cuda", dtype=torch.float16):
        logits = model(x)
        loss = loss_fn(logits, y)

    if not torch.isfinite(loss):
        raise FloatingPointError("Loss không hữu hạn trước AMP backward")

    scaler.scale(loss).backward()
    scaler.unscale_(optimizer)  # bắt buộc trước gradient inspection/clipping

    grads_finite = all(
        bool(torch.isfinite(p.grad).all().item())
        for p in model.parameters()
        if p.grad is not None
    )
    if grads_finite:
        grad_norm = torch.nn.utils.clip_grad_norm_(
            model.parameters(), max_norm=1.0, error_if_nonfinite=True
        )
        print("Gradient norm trước clipping:", float(grad_norm))
    else:
        # unscale_ đã ghi nhận Inf/NaN; scaler.step sẽ bỏ optimizer update.
        print("Gradient không hữu hạn; GradScaler sẽ bỏ bước cập nhật")

    scaler.step(optimizer)  # GradScaler có thể bỏ step nếu phát hiện Inf/NaN
    scaler.update()
~~~

Đoạn mã giả định model, loss_fn và train_loader đã được khai báo, mô hình phân loại nhận đúng target. Nếu GradScaler bỏ qua step vì phát hiện Inf/NaN, cần log scale và tỷ lệ step bị bỏ qua; nếu lỗi đến từ dữ liệu hoặc forward thì scaler không thể tự sửa nguồn lỗi.

Với bfloat16, cách dùng autocast có thể tương tự trên phần cứng hỗ trợ, nhưng thường không cần GradScaler theo cách float16; vẫn phải kiểm tra loss, gradient và metric. API AMP có thể thay đổi giữa các phiên bản PyTorch; đối chiếu phiên bản đang dùng trước khi triển khai vào môi trường lớp học.

## 12. Lưu checkpoint tốt và phục hồi khi phát hiện lỗi

Khi phát hiện tham số hoặc optimizer state đã thành NaN/Inf, **không tiếp tục từ trạng thái đó**. Nên lưu checkpoint tại các mốc hợp lý:

- model.state_dict(): tham số và buffer của mô hình (ví dụ running stats BatchNorm).
- optimizer.state_dict(): moment, step count và trạng thái optimizer.
- epoch/step, scheduler state, AMP scaler state nếu có.
- seed hoặc trạng thái random generator nếu cần tái lập chặt chẽ.
- cấu hình, phiên bản framework, tên dataset/split và metric validation.

Mẫu checkpoint:

~~~python
checkpoint = {
    "epoch": epoch,
    "global_step": global_step,
    "model": model.state_dict(),
    "optimizer": optimizer.state_dict(),
    "scheduler": scheduler.state_dict() if scheduler is not None else None,
    "scaler": scaler.state_dict() if scaler is not None else None,
}
torch.save(checkpoint, checkpoint_path)
~~~

Khi phục hồi, tải **cùng model/optimizer/scheduler/scaler tương ứng** và kiểm tra trạng thái sau khi nạp. Nếu lỗi xuất hiện ngay sau step \(t\), checkpoint cuối cùng được xác minh tốt trước step đó là điểm bắt đầu phù hợp để tái hiện.

**Không chỉ lưu model weights khi đang dùng Adam/AdamW** nếu mục tiêu là tiếp tục cùng quỹ đạo tối ưu: thiếu optimizer state sẽ khởi động lại moment và làm thay đổi quá trình huấn luyện.

## 13. Thực hành theo loại dữ liệu

| Miền dữ liệu | Nguồn NaN/Inf hoặc gradient bất thường có thể gặp | Kiểm tra ưu tiên |
|---|---|---|
| **Ảnh** | Ảnh hỏng, chuẩn hóa bằng std bằng 0, giá trị pixel không đúng range, activation/BN overflow, loss segmentation chia cho số pixel hợp lệ bằng 0. | Kiểm tra ảnh trước/sau augmentation, range theo kênh, mask pixel, activation và BN running stats. |
| **Âm thanh** | Waveform có Inf, log-Mel trên năng lượng bằng 0, chia theo độ dài sai, padding chiếm phần lớn batch. | Kiểm tra sample rate, waveform range, log epsilon, độ dài thật, mask frame và loss theo frame hợp lệ. |
| **Văn bản** | Token id ngoài vocab, label shift sai, softmax/log không ổn định, loss tính trên padding, chuỗi quá dài. | Kiểm tra token range, causal/key padding mask, số token hợp lệ, logits và AMP. |
| **Chuỗi thời gian** | Giá trị cảm biến sentinel, std cửa sổ bằng 0, NaN do missing value, leakage hoặc target ở thang đo khác. | Kiểm tra missingness, scaler fit trên train, causal window, đơn vị và mask mục tiêu. |
| **Đồ thị** | Đặc trưng nút/cạnh bất thường, degree zero trong chuẩn hóa adjacency, sampler tạo batch rỗng, loss chia số nút hợp lệ bằng 0. | Kiểm tra adjacency/degree, self-loop, node/edge feature, sampler và số nút được giám sát. |

### 13.1. Ví dụ: mẫu số bằng 0 trong chuẩn hóa đồ thị

Một phép chuẩn hóa adjacency có thể dùng:

\[
\tilde A=D^{-1/2}(A+I)D^{-1/2}.
\]

Nếu tính \(D^{-1/2}\) mà có nút bậc 0 và **không có self-loop hoặc xử lý degree zero**, phép chia có thể tạo Inf. Cộng \(I\) trong công thức thường giúp degree dương cho nút cô lập, nhưng implementation vẫn cần kiểm tra adjacency, degree và mask. Không thay tất cả Inf bằng 0 sau khi tính rồi mặc định đồ thị đúng.

### 13.2. Ví dụ: masked loss cho chuỗi

Nếu batch không có token/frame hợp lệ, denominator của masked mean bằng 0. Quy tắc cần được xác định trước:

- Nếu batch thực sự rỗng do sampler/padding bug: sửa sampler hoặc bỏ batch với log cảnh báo rõ ràng.
- Nếu batch không có nhãn giám sát theo thiết kế: không cập nhật optimizer từ batch đó; ghi số batch bị bỏ.
- Nếu chỉ một phần vị trí không hợp lệ: mask numerator và denominator theo đúng mục tiêu.

Không dùng loss = loss_sum / max(valid_count, 1) như cách che mọi trường hợp; khi valid_count=0, loss 0 có thể làm hệ thống tưởng batch đã được huấn luyện bình thường.

## 14. Thiết kế logging và cảnh báo

Một log hữu ích không chỉ ghi loss. Với mỗi mốc step hoặc mỗi \(k\) step, có thể ghi:

| Trường log | Mục đích |
|---|---|
| epoch, global step, batch id | Tái hiện đúng vị trí lỗi. |
| learning rate theo từng parameter group | Phát hiện scheduler hoặc cấu hình LR bất thường. |
| train loss và metric | Xem thời điểm bắt đầu lệch. |
| input min/max, tỷ lệ missing/mask | Phát hiện batch dữ liệu ngoại lệ. |
| logits/activation min/max và finite count | Khoanh vùng forward. |
| global gradient norm, max abs, per-layer norm | Phát hiện exploding/vanishing. |
| số step bị clipping hoặc bị GradScaler bỏ qua | Đánh giá tần suất bất ổn. |
| parameter norm và optimizer state finite | Phát hiện tham số/state hỏng. |
| dtype, device, peak VRAM/RAM | Liên hệ với precision và tài nguyên. |
| checkpoint id và seed | Khôi phục, tái lập. |

### 14.1. Cảnh báo theo xu hướng

Thay vì chỉ cảnh báo khi đã NaN, có thể cảnh báo khi:

- Gradient norm tăng nhiều lần liên tiếp so với baseline của chính mô hình.
- Một tầng có norm gần 0 trong nhiều step trong khi các tầng khác vẫn học.
- Tỷ lệ clipping tăng đột ngột hoặc gần như mọi step đều bị clip.
- Loss tăng mạnh trong khi validation metric giảm.
- GradScaler giảm scale liên tục hoặc bỏ nhiều optimizer step.

Ngưỡng cảnh báo nên được chọn dựa trên log baseline và mục tiêu. Không áp một giá trị tuyệt đối cho mọi mạng CNN, Transformer, RNN hoặc GNN.

### 14.2. Tránh làm logging trở thành nút thắt

Kiểm tra isfinite, lấy item() hoặc chuyển tensor về CPU có thể đồng bộ GPU. Khi debug một lỗi hiếm, chấp nhận chi phí này để tìm nguyên nhân. Trong train dài:

- Ghi thống kê theo chu kỳ thay vì mọi tensor mọi step.
- Chỉ bật forward hooks/anomaly detection khi tái hiện lỗi.
- Giữ cơ chế dừng khi loss hoặc gradient không hữu hạn.
- Lưu batch id và checkpoint để chạy lại offline.

## 15. Bài tập tự kiểm tra

### Bài 1 — Nhận diện lỗi số học

Một batch có các giá trị đầu vào \([1,2,0]\). Pipeline chuẩn hóa dùng:

\[
z_i=\frac{x_i-\bar x}{s},\qquad
s=\sqrt{\frac1N\sum_i(x_i-\bar x)^2}.
\]

1. Tính \(\bar x\) và \(s\).
2. Nếu cả ba giá trị đầu vào bằng 2, điều gì xảy ra?
3. Nêu hai cách xử lý hợp lý tùy ý nghĩa của đặc trưng.

### Bài 2 — Kiểm tra logit và loss

Một mô hình phân loại nhị phân xuất logit \(z=1000\), nhãn \(y=1\).

1. Vì sao cách tính sigmoid(z) rồi -log(p) có thể mất độ ổn định số?
2. Viết công thức BCE ổn định theo logits.
3. Nếu nhãn là \(y=0\), loss có xu hướng lớn hay nhỏ? Giải thích.

### Bài 3 — Phân biệt gradient None, zero và non-finite

Một mạng có ba tham số:

- w1.grad is None
- w2.grad là tensor toàn số 0
- w3.grad chứa Inf

Giải thích ý nghĩa có thể của từng trường hợp và nêu bước kiểm tra tiếp theo trước khi optimizer step.

### Bài 4 — Tính gradient norm và clipping

Gradient của hai tham số là \(g_1=(3,4)\), \(g_2=(0,12)\).

1. Tính global L2 norm.
2. Nếu ngưỡng clipping \(c=5\), hệ số co là bao nhiêu?
3. Viết gradient sau clipping.
4. Nếu một phần tử gradient là NaN, clipping có phải cách sửa phù hợp không?

### Bài 5 — AMP và thứ tự thao tác

Một nhóm dùng GradScaler, gọi scale(loss).backward() rồi ngay lập tức clip_grad_norm_, sau đó mới gọi unscale_(optimizer).

1. Thứ tự này đúng hay sai?
2. Hãy viết lại thứ tự chuẩn.
3. Vì sao clipping gradient đã scale có thể khiến ngưỡng clipping không mang ý nghĩa mong muốn?

### Bài 6 — Khoanh vùng lỗi sau optimizer step

Loss và gradient trước cập nhật đều hữu hạn, nhưng sau optimizer.step() một trọng số trở thành NaN. Nêu ít nhất bốn khả năng cần kiểm tra, trong đó có optimizer state và learning rate. Đề xuất cách phục hồi an toàn.

### Bài 7 — Thiết kế giám sát theo miền dữ liệu

Chọn một trong các tác vụ: phân loại ảnh, nhận dạng âm thanh, language modeling, dự báo chuỗi thời gian hoặc node classification. Hãy thiết kế:

1. Ba điểm kiểm tra trong preprocessing/forward/loss.
2. Hai chỉ số gradient cần log.
3. Một điều kiện dừng khẩn cấp.
4. Thông tin cần lưu để tái hiện đúng batch gây lỗi.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Với \([1,2,0]\), mean \(=1\), variance \(=[0^2+1^2+(-1)^2]/3=2/3\), \(s=\sqrt{2/3}\). Nếu cả ba giá trị bằng 2, \(s=0\), chia cho 0. Có thể loại/bỏ đặc trưng hằng hoặc thêm epsilon theo định nghĩa chuẩn hóa đã chọn; cần kiểm tra ý nghĩa đặc trưng và dữ liệu thiếu.

**Bài 2.** Với \(z=1000\), sigmoid có thể làm tròn thành 1 ở precision hữu hạn; -log(1) thành 0 và gradient có thể mất độ chính xác. BCE từ logits: \(\operatorname{softplus}(z)-yz=\log(1+e^z)-yz\), tính bằng log-sum-exp ổn định. Nếu \(y=0\), loss xấp xỉ 1000, rất lớn vì mô hình tự tin sai.

**Bài 3.** None: tham số có thể không nằm trong graph, bị freeze hoặc nhánh không chạy; kiểm tra requires_grad và kết nối tới loss. Tensor zero: có gradient nhưng giá trị bằng 0; kiểm tra ReLU, mask và saturation. Inf: gradient không hữu hạn; không gọi optimizer step, tìm nguồn ở loss/backward/precision và khôi phục nếu state đã hỏng.

**Bài 4.** Bình phương norm tổng \(=3^2+4^2+0^2+12^2=169\), norm \(=13\). Hệ số \(5/13\). Gradient mới: \(g_1=(15/13,20/13)\), \(g_2=(0,60/13)\). Nếu có NaN, clipping không khôi phục được thông tin; phải dừng và tìm nguyên nhân.

**Bài 5.** Sai: phải unscale trước clipping. Thứ tự: scale(loss).backward() → unscale_(optimizer) → kiểm tra/clipping → step(optimizer) → update(). Nếu clip khi gradient còn nhân loss scale, ngưỡng áp dụng vào thang sai và có thể co gradient quá mạnh; unscale_ còn giúp GradScaler ghi nhận Inf/NaN.

**Bài 6.** Kiểm tra: LR quá cao; optimizer moment/state đã NaN/Inf; gradient hữu hạn nhưng rất lớn gây update overflow; weight decay hoặc parameter group cấu hình sai; dtype/precision; scheduler thay LR đột ngột. Dừng, lưu log, phục hồi cả model và optimizer từ checkpoint tốt gần nhất, rồi tái hiện batch và sửa nguyên nhân.

**Bài 7.** Ví dụ audio: kiểm tra waveform/log-Mel finite, độ dài và padding mask, logits/loss theo frame hợp lệ; log global gradient norm và max abs/per-layer norm; dừng trước step nếu loss/gradient non-finite; lưu recording id, segment offset, preprocessing config, seed, model checkpoint, LR, dtype và batch id.

</details>

## 16. Checklist trước khi tiếp tục huấn luyện sau sự cố

- [ ] Đã xác định **giá trị đầu tiên** trở thành NaN/Inf: input, activation, logits, loss, gradient, parameter hay optimizer state.
- [ ] Đã lưu batch gây lỗi, chỉ số mẫu, seed, cấu hình, phiên bản thư viện, dtype, device và learning rate.
- [ ] Đã xác nhận shape, target range, mask và denominator của loss.
- [ ] Đã kiểm tra phép toán có nguy cơ overflow/underflow và dùng hàm loss ổn định số.
- [ ] Đã kiểm tra gradient theo tầng, phân biệt None, zero, rất nhỏ, rất lớn và non-finite.
- [ ] Nếu dùng AMP, đã unscale trước khi kiểm tra/clipping và theo dõi step bị GradScaler bỏ qua.
- [ ] Nếu dùng clipping, đã log norm trước clip và tỷ lệ step bị clip; không dùng clipping để che lỗi nguồn.
- [ ] Đã kiểm tra optimizer state và tham số sau cập nhật.
- [ ] Nếu trạng thái đã hỏng, đã khôi phục **cả model và optimizer** từ checkpoint tốt.
- [ ] Đã tái chạy cùng batch, rồi kiểm tra thêm train/validation trước khi tiếp tục thí nghiệm dài.

**Kết luận:** NaN/Inf là dấu hiệu phép tính hoặc dữ liệu đã ra khỏi miền hữu hạn; gradient quá lớn hoặc quá nhỏ là dấu hiệu cần phân tích theo tầng và theo thời gian. Quy trình đáng tin là **kiểm tra input → forward → loss → backward → optimizer → tham số/state**, tìm bước đầu tiên có vấn đề, khắc phục nguồn và xác minh bằng batch tái hiện. Gradient clipping, AMP và normalization là công cụ hữu ích khi được đặt đúng chỗ, nhưng không thay thế kiểm tra dữ liệu, công thức loss và trạng thái tối ưu.
