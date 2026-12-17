# Mixed precision với loss scaling và kiểm tra ổn định số học

> **Học phần:** **AI_DEEP_LEARNING** — chương **Huấn luyện phân tán**. Mixed precision training kết hợp các kiểu số dấu phẩy động có độ chính xác khác nhau để giảm bộ nhớ và tăng tốc tính toán, trong khi vẫn giữ độ ổn định cần thiết cho quá trình tối ưu. FP16 có dải biểu diễn số nhỏ hơn FP32 nên gradient nhỏ có thể bị underflow; loss scaling khắc phục vấn đề này bằng cách nhân loss với một hệ số trước backward rồi unscale gradient trước optimizer step. Bài học giải thích FP32, FP16 và BF16; cơ chế autocast; static và dynamic loss scaling; thứ tự chính xác của forward, backward, unscale, gradient clipping và optimizer step; cách kết hợp AMP với gradient accumulation và DistributedDataParallel; cùng các phép kiểm tra overflow, underflow và độ ổn định số học.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao mixed precision giúp giảm memory footprint và tăng throughput.
2. So sánh FP32, FP16 và BF16 theo exponent range, precision và giới hạn số học.
3. Phân biệt autocast, mixed precision training và việc chuyển toàn bộ model sang half precision.
4. Giải thích underflow, overflow, rounding error và accumulation error.
5. Suy ra công thức loss scaling và gradient unscaling.
6. Phân biệt static loss scaling với dynamic loss scaling.
7. Dùng PyTorch autocast và GradScaler đúng thứ tự.
8. Đặt gradient clipping sau unscale và trước optimizer step.
9. Kết hợp loss scaling với gradient accumulation mà không cập nhật scale giữa các microbatch.
10. Kết hợp AMP với DistributedDataParallel và đồng bộ gradient an toàn.
11. Kiểm tra NaN/Inf ở loss, activation, gradient và optimizer state.
12. Chọn FP16 hay BF16 theo phần cứng và độ ổn định của mô hình.
13. Lưu/khôi phục scaler state cùng model và optimizer checkpoint.
14. Thiết kế benchmark so sánh FP32, FP16 và BF16 một cách công bằng.
15. Chẩn đoán các lỗi thường gặp trong huấn luyện phân tán dùng mixed precision.

## 2. Vì sao cần mixed precision?

### 2.1. Chi phí của FP32

FP32 dùng 32 bit cho mỗi giá trị. Khi model có nhiều tham số, optimizer states và activation tensors lớn, bộ nhớ GPU có thể trở thành giới hạn trước cả compute.

Mixed precision có thể:
- giảm kích thước activation tensors;
- giảm băng thông bộ nhớ;
- tăng tốc các phép nhân ma trận trên phần cứng hỗ trợ;
- tăng batch size hoặc sequence length trong cùng bộ nhớ;
- tăng throughput khi workload phù hợp.

Mức tăng tốc thực tế phụ thuộc GPU, kiến trúc model, kích thước batch, memory bandwidth, operator coverage và chi phí communication. Không phải mọi phép toán đều chạy nhanh hơn ở half precision.

### 2.2. Mixed precision không có nghĩa mọi thứ đều ở FP16

Trong AMP (Automatic Mixed Precision), framework chọn dtype theo từng phép toán:
- một số phép nhân ma trận có thể dùng FP16/BF16;
- một số phép reduction hoặc phép toán nhạy số học có thể dùng FP32;
- tham số model thường vẫn được lưu ở FP32;
- optimizer states thường vẫn ở FP32 khi dùng cách AMP phổ biến.

Vì vậy, AMP khác với việc gọi model.half() để chuyển toàn bộ tham số và buffer sang FP16.

### 2.3. Ba kiểu precision thường gặp

| Kiểu | Số bit | Exponent bits | Fraction bits | Đặc điểm |
| --- | ---: | ---: | ---: | --- |
| FP32 | 32 | 8 | 23 | Dải biểu diễn rộng, precision cao |
| FP16 | 16 | 5 | 10 | Tiết kiệm bộ nhớ, dải exponent hẹp |
| BF16 | 16 | 8 | 7 | Dải exponent gần FP32, precision thấp hơn |

FP16 có độ chính xác phần định trị cao hơn BF16 ở cùng số bit, nhưng exponent ngắn hơn nên dải biểu diễn hẹp hơn. BF16 giữ exponent width như FP32 nên thường chịu được giá trị rất lớn/nhỏ tốt hơn, nhưng làm tròn thô hơn.

### 2.4. Dải biểu diễn và độ chính xác

Các giá trị gần đúng để định hướng:

| Kiểu | Giá trị dương lớn nhất | Giá trị normal dương nhỏ nhất |
| --- | ---: | ---: |
| FP32 | khoảng \(3.4\times10^{38}\) | khoảng \(1.18\times10^{-38}\) |
| FP16 | 65.504 | khoảng \(6.10\times10^{-5}\) |
| BF16 | khoảng \(3.39\times10^{38}\) | khoảng \(1.18\times10^{-38}\) |

FP16 còn có subnormal values nhỏ hơn normal minimum, nhưng precision ở vùng này giảm và một số phép toán/phần cứng có thể flush subnormals về zero. Do đó, gradient nhỏ dễ bị làm tròn thành 0.

BF16 có dải exponent gần FP32 nên ít gặp underflow/overflow do exponent hơn FP16, nhưng chỉ có 7 fraction bits. Điều này làm sai số làm tròn tương đối lớn hơn.

### 2.5. Khi nào chọn dtype nào?

- **FP32:** baseline ổn định, debug, hoặc operator/mô hình quá nhạy với sai số.
- **FP16 + loss scaling:** khi GPU hỗ trợ tốt FP16 và model có thể gặp gradient underflow.
- **BF16:** thường là lựa chọn thuận tiện nếu phần cứng hỗ trợ, vì dải exponent rộng và đa số trường hợp không cần loss scaling.
- **Mixed policy:** dùng BF16/FP16 cho phép toán throughput cao, giữ một số phần nhạy ở FP32.

Không có dtype tốt nhất cho mọi model. Cần benchmark trên đúng workload và kiểm tra cả quality lẫn stability.

## 3. Floating-point errors cần hiểu

### 3.1. Rounding error

Floating-point chỉ biểu diễn hữu hạn số chữ số có nghĩa. Khi kết quả thực không biểu diễn chính xác được, giá trị được làm tròn về số biểu diễn gần nhất.

Ví dụ, phép cộng một số rất nhỏ vào một số rất lớn có thể không làm thay đổi số lớn nếu phần đóng góp nhỏ hơn precision của dtype.

### 3.2. Underflow

Underflow xảy ra khi độ lớn một giá trị nhỏ hơn vùng biểu diễn hữu ích của dtype. Giá trị có thể:
- bị làm tròn về subnormal;
- mất nhiều chữ số có nghĩa;
- bị flush thành 0.

Trong backpropagation, gradient rất nhỏ có thể biến mất. Nếu nhiều gradient bị làm tròn thành zero, optimizer không nhận được tín hiệu cập nhật cần thiết.

### 3.3. Overflow

Overflow xảy ra khi giá trị vượt quá dải biểu diễn. Kết quả có thể thành Inf hoặc NaN sau các phép toán tiếp theo.

Nguồn overflow:
- activation/logits quá lớn;
- exponential hoặc normalization không ổn định;
- learning rate quá cao;
- gradient exploding;
- loss scale quá lớn;
- dữ liệu đầu vào sai scale.

Loss scaling không chữa được mọi overflow. Nó chủ yếu xử lý underflow của gradient bằng cách phóng đại gradient trước khi biểu diễn ở dtype thấp.

### 3.4. Cancellation và reduction error

Khi cộng các số gần bằng nhau nhưng trái dấu, significant digits có thể bị triệt tiêu. Reduction trên nhiều phần tử cũng có thể tích lũy sai số làm tròn.

Các phép:
- sum/mean trên tensor lớn;
- variance;
- normalization;
- log-sum-exp;
- softmax;
- attention score;
- loss aggregation;

có thể nhạy với dtype và thứ tự tính toán. Framework thường có autocast policy để giữ một số phép ở FP32, nhưng cần kiểm tra các operator tùy chỉnh.

### 3.5. Sai số số học và sai số mô hình

Mixed precision có thể làm thay đổi trajectory tối ưu do rounding, nhưng không đồng nghĩa mô hình học sai. Cần phân biệt:
- numerical instability: NaN/Inf, overflow, underflow hoặc sai số tích lũy;
- optimization instability: loss dao động, gradient exploding/vanishing;
- generalization gap: train tốt nhưng validation kém;
- data/label issue: input hoặc target sai.

Một loss curve dao động không tự động chứng minh FP16 là nguyên nhân.

## 4. Autocast và AMP

### 4.1. Autocast làm gì?

Autocast là context manager cho phép framework chọn dtype cho operator theo policy. Ví dụ phép nhân ma trận có thể chạy half precision, trong khi phép toán nhạy có thể chạy FP32.

Với PyTorch 2.x, API thường dùng:

~~~python
with torch.autocast(
    device_type="cuda",
    dtype=torch.float16,
):
    logits = model(inputs)
    loss = criterion(logits, targets)
~~~

BF16:

~~~python
with torch.autocast(
    device_type="cuda",
    dtype=torch.bfloat16,
):
    logits = model(inputs)
    loss = criterion(logits, targets)
~~~

Autocast không tự thực hiện loss scaling. Với FP16 training, thường kết hợp autocast với GradScaler. Với BF16, loss scaling thường không cần thiết vì dải exponent rộng hơn.

### 4.2. Tham số model thường giữ FP32

Trong AMP pattern phổ biến:
- model parameters vẫn là FP32;
- optimizer cập nhật FP32 parameters;
- autocast chọn dtype cho phép toán forward;
- gradients của FP32 parameters thường được lưu ở FP32;
- activation intermediates có thể ở FP16/BF16.

Đây là một lý do AMP thường ổn định hơn việc chuyển toàn bộ model và optimizer states sang FP16 thủ công.

### 4.3. Không lồng autocast tùy tiện

Không nên bọc toàn bộ training loop, optimizer step và data loading trong một autocast context. Autocast chủ yếu dành cho forward và tính loss. Backward thường diễn ra với dtype tương ứng được framework lưu từ forward.

Cách rõ ràng:

~~~python
optimizer.zero_grad(set_to_none=True)

with torch.autocast("cuda", dtype=torch.float16):
    logits = model(inputs)
    loss = criterion(logits, targets)

scaler.scale(loss).backward()
scaler.step(optimizer)
scaler.update()
~~~

### 4.4. Vùng cần FP32 thủ công

Nếu một phép toán custom hoặc một phần loss nhạy với precision, có thể tắt autocast cục bộ và ép input sang FP32:

~~~python
with torch.autocast("cuda", dtype=torch.float16):
    features = encoder(inputs)

with torch.autocast("cuda", enabled=False):
    stable_features = features.float()
    normalized = torch.nn.functional.normalize(
        stable_features,
        dim=-1,
    )
    stable_loss = custom_loss(normalized, targets)
~~~

Chỉ đưa phần thật sự cần FP32 ra khỏi autocast. Giữ quá nhiều phép toán ở FP32 có thể làm giảm lợi ích hiệu năng.

### 4.5. Kiểm tra dtype thật

Trong lúc debug, in dtype và device của:
- parameters;
- logits;
- activation quan trọng;
- loss;
- gradients;
- optimizer states.

Không suy đoán dtype chỉ từ việc autocast đã bật. Dtype đầu ra phụ thuộc operator policy, input dtype và implementation.

## 5. Loss scaling: cơ chế toán học

### 5.1. Vấn đề gradient quá nhỏ

Giả sử loss là \(L(\theta)\). Gradient:

\[
g=\frac{\partial L}{\partial\theta}.
\]

Trong FP16, một gradient có độ lớn quá nhỏ có thể bị làm tròn thành zero. Khi đó optimizer không nhận được tín hiệu cập nhật tương ứng.

### 5.2. Nhân loss với scale

Chọn hệ số scale \(S>0\) và tạo scaled loss:

\[
L_{\mathrm{scaled}}=S L.
\]

Theo quy tắc chain rule:

\[
\frac{\partial L_{\mathrm{scaled}}}{\partial\theta}
=S\frac{\partial L}{\partial\theta}
=Sg.
\]

Gradient được phóng đại trước khi lưu/lan truyền qua backward. Sau đó chia gradient cho S để thu lại gradient g ban đầu:

\[
g=\frac{g_{\mathrm{scaled}}}{S}.
\]

### 5.3. Vì sao không thay đổi ý nghĩa optimizer?

Nếu unscale chính xác trước optimizer step, gradient trở về giá trị ban đầu. Loss scaling chỉ thay đổi scale trung gian trong backward.

Tuy nhiên, nếu:
- quên unscale;
- clip gradient trước unscale;
- cập nhật optimizer khi gradient vẫn scaled;
- thay đổi scale giữa các microbatch accumulation;

thì optimizer nhận gradient sai và training trajectory thay đổi.

### 5.4. Loss scaling không phải nhân learning rate

Loss scaling nhân gradient tạm thời rồi unscale trước optimizer step. Learning rate vẫn giữ nguyên.

Nếu quên unscale, scaled gradient tương đương một thay đổi rất lớn về update magnitude và có thể làm training diverge.

### 5.5. Scale quá lớn và overflow

Nếu S quá lớn, một số gradient sau khi nhân S có thể vượt dải FP16 và trở thành Inf. Vì vậy, cần chọn scale đủ lớn để tránh underflow nhưng không lớn đến mức gây overflow.

Đây là trade-off mà dynamic loss scaling tự điều chỉnh trong quá trình train.

## 6. Static và dynamic loss scaling

### 6.1. Static loss scaling

Static loss scaling dùng một S cố định:

\[
L_{\mathrm{scaled}}=S L.
\]

Ưu điểm:
- đơn giản;
- dễ tái lập;
- không cần cơ chế cập nhật scale.

Hạn chế:
- scale không phù hợp có thể gây underflow hoặc overflow;
- mỗi model/batch/optimizer có thể cần scale khác nhau;
- khó thích ứng khi gradient magnitude thay đổi trong training.

Static scaling phù hợp khi đã đo được gradient range và workload ổn định.

### 6.2. Dynamic loss scaling

Dynamic loss scaling thay đổi S theo việc phát hiện gradient hữu hạn hay overflow.

Một quy tắc điển hình:
- nếu gradient finite liên tục trong growth interval, tăng S;
- nếu phát hiện Inf/NaN, giảm S;
- nếu overflow, bỏ optimizer update của step đó;
- nếu không overflow, thực hiện optimizer update.

GradScaler của PyTorch triển khai cơ chế này và quản lý scale state.

### 6.3. Growth factor và backoff factor

Các tham số thường gặp:
- initial scale;
- growth factor: hệ số tăng scale;
- backoff factor: hệ số giảm scale khi overflow;
- growth interval: số lần update thành công trước khi tăng scale.

Ví dụ minh họa:
- scale hiện tại 1024;
- sau nhiều bước finite, tăng lên 2048;
- nếu overflow, giảm theo backoff factor, chẳng hạn về 1024 hoặc thấp hơn tùy cấu hình.

Không nên chọn giá trị chỉ theo ví dụ. Dùng mặc định trước, sau đó điều chỉnh dựa trên log và workload.

### 6.4. Khi scaler bỏ qua optimizer step

Khi GradScaler phát hiện Inf/NaN trong gradients sau unscale:
- optimizer.step bị bỏ qua;
- scaler.update giảm scale;
- model parameters không được cập nhật ở step đó.

Data batch vẫn đã được xử lý forward/backward. Việc bỏ step giúp tránh ghi giá trị không hữu hạn vào weights.

### 6.5. BF16 có cần loss scaling?

BF16 có exponent range gần FP32 nên gradient underflow/overflow do exponent ít phổ biến hơn FP16. Trong nhiều trường hợp BF16 dùng autocast mà không bật GradScaler.

Tuy vậy:
- BF16 có precision phần định trị thấp;
- phép toán custom có thể vẫn không ổn định;
- Inf/NaN do mô hình hoặc dữ liệu vẫn có thể xảy ra.

Không dùng scaler không có nghĩa bỏ qua kiểm tra finite values.

## 7. PyTorch AMP training loop

### 7.1. API khuyến nghị

Trong PyTorch 2.x, API thống nhất thường dùng:

- torch.autocast(device_type=..., dtype=...);
- torch.amp.GradScaler("cuda", ...).

Các API cũ trong torch.cuda.amp có thể vẫn tồn tại ở một số phiên bản nhưng đã được thay bằng API torch.amp thống nhất. Kiểm tra phiên bản đang triển khai nếu cần tương thích ngược.

### 7.2. Training loop với FP16

~~~python
import torch
from torch import nn


def train_one_epoch_fp16(
    model,
    loader,
    optimizer,
    criterion,
    device,
    scaler,
    max_grad_norm=None,
    scheduler=None,
):
    model.train()
    total_loss = 0.0
    total_examples = 0
    skipped_steps = 0

    for inputs, targets in loader:
        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)

        with torch.autocast(
            device_type="cuda",
            dtype=torch.float16,
        ):
            logits = model(inputs)
            loss = criterion(logits, targets)

        scaler.scale(loss).backward()

        # Unscale before inspecting or clipping gradients.
        scaler.unscale_(optimizer)

        if max_grad_norm is not None:
            torch.nn.utils.clip_grad_norm_(
                model.parameters(),
                max_norm=max_grad_norm,
            )

        scale_before = scaler.get_scale()
        scaler.step(optimizer)
        scaler.update()
        scale_after = scaler.get_scale()

        # A reduced scale indicates that the optimizer step was skipped
        # because non-finite gradients were found.
        did_update = scale_after >= scale_before

        if did_update:
            if scheduler is not None:
                scheduler.step()
        else:
            skipped_steps += 1

        batch_size = targets.shape[0]
        total_loss += float(loss.detach()) * batch_size
        total_examples += batch_size

    mean_loss = total_loss / max(total_examples, 1)

    return {
        "loss": mean_loss,
        "skipped_steps": skipped_steps,
        "total_steps": len(loader),
    }


# Setup:
# model = model.to(device)
# optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)
# scaler = torch.amp.GradScaler("cuda")
~~~

Ví dụ giả định device là CUDA và scheduler cập nhật theo optimizer step. Nếu scheduler cập nhật theo epoch hoặc validation metric, hãy gọi theo protocol của scheduler thay vì đặt trong batch loop.

Heuristic so sánh scale trước/sau để xác định step bị bỏ qua phù hợp với dynamic GradScaler: scale giảm nghĩa là overflow đã xảy ra; scale giữ nguyên hoặc tăng nghĩa là step được chấp nhận. Nếu dùng scaler tùy chỉnh, optimizer đặc biệt hoặc cơ chế step riêng, cần kiểm tra semantics của implementation.

### 7.3. BF16 training loop

~~~python
def train_one_epoch_bf16(
    model,
    loader,
    optimizer,
    criterion,
    device,
):
    model.train()
    total_loss = 0.0
    total_examples = 0

    for inputs, targets in loader:
        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)

        with torch.autocast(
            device_type="cuda",
            dtype=torch.bfloat16,
        ):
            logits = model(inputs)
            loss = criterion(logits, targets)

        loss.backward()
        optimizer.step()

        batch_size = targets.shape[0]
        total_loss += float(loss.detach()) * batch_size
        total_examples += batch_size

    return total_loss / max(total_examples, 1)
~~~

Đoạn code dùng BF16 autocast và không bật GradScaler. Vẫn cần theo dõi loss, logits và gradients để phát hiện Inf/NaN. Nếu model có operator không hỗ trợ BF16 hoặc kết quả không ổn định, có thể giữ operator đó ở FP32 hoặc chuyển sang cấu hình khác.

### 7.4. FP32 baseline

~~~python
def train_one_epoch_fp32(
    model,
    loader,
    optimizer,
    criterion,
    device,
):
    model.train()
    total_loss = 0.0
    total_examples = 0

    for inputs, targets in loader:
        inputs = inputs.to(device)
        targets = targets.to(device)

        optimizer.zero_grad(set_to_none=True)

        logits = model(inputs)
        loss = criterion(logits, targets)

        loss.backward()
        optimizer.step()

        batch_size = targets.shape[0]
        total_loss += float(loss.detach()) * batch_size
        total_examples += batch_size

    return total_loss / max(total_examples, 1)
~~~

FP32 baseline giúp phân biệt lỗi có sẵn trong model/data với lỗi chỉ xuất hiện khi dùng mixed precision.

## 8. Thứ tự unscale, clipping và optimizer step

### 8.1. Thứ tự chuẩn

Với FP16 + GradScaler:

1. forward trong autocast;
2. tính loss;
3. scale loss;
4. backward;
5. unscale gradients;
6. kiểm tra hoặc clip gradients;
7. scaler.step(optimizer);
8. scaler.update();
9. zero gradients cho step kế tiếp.

~~~text
Forward under autocast
        |
        v
      Loss
        |
        v
  Scale loss by S
        |
        v
     Backward
        |
        v
  Scaled gradients
        |
        v
  Unscale gradients
        |
        v
  Check / clip gradients
        |
        v
  scaler.step(optimizer)
        |
        v
   scaler.update()
~~~

### 8.2. Vì sao clipping phải sau unscale?

Giả sử gradient thật là g, gradient đang lưu sau backward là Sg. Nếu clip trước unscale, norm và clipping threshold được áp dụng lên Sg.

Khi đó:
- clipping có thể kích hoạt sai;
- gradient sau unscale không tương ứng với clipping threshold mong muốn;
- kết quả khác với training FP32.

Vì vậy, gọi scaler.unscale_(optimizer) trước torch.nn.utils.clip_grad_norm_.

### 8.3. Không unscale hai lần

Trong một optimizer step, chỉ gọi unscale_ một lần cho mỗi optimizer. GradScaler ghi trạng thái đã unscale để tránh chia scale lặp lại.

Nếu có nhiều optimizer, cần unscale từng optimizer đúng một lần trước step tương ứng.

### 8.4. Gradient norm và non-finite values

Sau unscale có thể kiểm tra:

~~~python
scaler.unscale_(optimizer)

for name, parameter in model.named_parameters():
    if parameter.grad is not None:
        if not torch.isfinite(parameter.grad).all():
            print("Non-finite gradient:", name)
~~~

Đoạn kiểm tra toàn bộ gradients có chi phí đồng bộ và làm chậm training. Dùng thường xuyên khi debug hoặc sampling theo chu kỳ; trong production có thể dựa vào GradScaler và telemetry gọn hơn.

## 9. Gradient accumulation với mixed precision

### 9.1. Vì sao cần accumulation?

Khi GPU không đủ bộ nhớ cho batch lớn, có thể chia batch logic thành nhiều microbatches và tích lũy gradients trước một optimizer step.

Nếu batch logic gồm K microbatches có loss trung bình tương đương nhau:

\[
L_{\mathrm{acc}}=
\frac{1}{K}\sum_{j=1}^{K}L_j.
\]

Có thể backward từng \(L_j/K\), rồi optimizer step một lần sau K microbatches.

### 9.2. Loss scaling phải giữ cố định trong cửa sổ accumulation

Với FP16:
- scale từng microbatch loss bằng cùng scale S;
- backward và cộng scaled gradients;
- không gọi scaler.update() giữa các microbatches;
- không unscale trước mỗi microbatch;
- chỉ unscale một lần trước clipping và optimizer step cuối cửa sổ.

Nếu scale thay đổi giữa các microbatch, gradient đã tích lũy có thể chứa các hệ số scale khác nhau và không thể unscale đúng bằng một phép chia duy nhất.

### 9.3. Ví dụ accumulation

~~~python
def train_accumulation_step(
    model,
    microbatches,
    optimizer,
    criterion,
    scaler,
    max_grad_norm=None,
):
    optimizer.zero_grad(set_to_none=True)
    num_microbatches = len(microbatches)

    if num_microbatches == 0:
        raise ValueError("microbatches must not be empty")

    for inputs, targets in microbatches:
        with torch.autocast(
            device_type="cuda",
            dtype=torch.float16,
        ):
            logits = model(inputs)
            loss = criterion(logits, targets)
            loss = loss / num_microbatches

        # Keep the same scaler value for the entire accumulation window.
        scaler.scale(loss).backward()

    scaler.unscale_(optimizer)

    if max_grad_norm is not None:
        torch.nn.utils.clip_grad_norm_(
            model.parameters(),
            max_norm=max_grad_norm,
        )

    scale_before = scaler.get_scale()
    scaler.step(optimizer)
    scaler.update()
    scale_after = scaler.get_scale()

    optimizer.zero_grad(set_to_none=True)

    return scale_after >= scale_before
~~~

Ví dụ giả định mọi microbatch có cùng số mẫu. Nếu microbatch cuối nhỏ hơn, chia loss theo số lượng mẫu thực hoặc xây dựng loss weighted mean tương ứng; chia đều theo số microbatch khi batch sizes khác nhau sẽ làm trọng số mẫu sai.

### 9.4. Không update scaler ở từng microbatch

Sai:

~~~python
for microbatch in microbatches:
    scaler.scale(loss).backward()
    scaler.step(optimizer)
    scaler.update()
~~~

Cách trên thực hiện nhiều optimizer steps thay vì một accumulation step. Nó cũng thay đổi scale trong cửa sổ tích lũy và phá mục tiêu mô phỏng batch lớn.

### 9.5. Tác động tới BatchNorm và stochastic layers

Gradient accumulation không hoàn toàn tương đương một batch lớn:
- BatchNorm cập nhật running statistics theo từng microbatch;
- dropout tạo mask khác nhau;
- batch-dependent losses có thể khác;
- contrastive losses phụ thuộc số mẫu trong batch;
- in-batch negatives thay đổi.

Nếu cần hành vi gần batch lớn, cân nhắc SyncBatchNorm, GroupNorm/LayerNorm hoặc điều chỉnh loss và batch-dependent operations.

## 10. Mixed precision với DistributedDataParallel

### 10.1. DDP và gradient averaging

DistributedDataParallel (DDP) chạy một process trên mỗi GPU và đồng bộ gradients giữa các rank. Mỗi rank thường:
1. nhận một shard của batch;
2. chạy forward/backward;
3. all-reduce gradients;
4. optimizer step với gradients đã đồng bộ.

Với AMP, mỗi rank cần dùng cùng precision policy và loss scale.

### 10.2. Vì sao loss scale phải nhất quán giữa ranks?

Giả sử rank r có gradient \(g_r\) và scale \(S_r\). Nếu scale giống nhau S, all-reduce scaled gradients rồi unscale:

\[
\frac{1}{S}\left(
\frac{1}{R}\sum_{r=1}^{R}Sg_r
\right)
=
\frac{1}{R}\sum_{r=1}^{R}g_r.
\]

Nếu mỗi rank dùng scale khác nhau, một phép unscale chung không còn khôi phục trung bình gradient đúng.

Trong DDP chuẩn, gradients được đồng bộ trước khi scaler kiểm tra và unscale; overflow trong gradient đã đồng bộ thường được nhìn thấy ở các rank. Dùng cùng khởi tạo và update path giúp scaler states giữ đồng bộ. Nếu dùng custom communication hooks, gradient compression hoặc custom optimizer, phải xác minh overflow/scale synchronization rõ ràng.

### 10.3. DDP training skeleton

~~~python
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP


def train_ddp_step(
    ddp_model,
    inputs,
    targets,
    optimizer,
    criterion,
    scaler,
):
    optimizer.zero_grad(set_to_none=True)

    with torch.autocast(
        device_type="cuda",
        dtype=torch.float16,
    ):
        logits = ddp_model(inputs)
        loss = criterion(logits, targets)

    scaler.scale(loss).backward()

    scaler.unscale_(optimizer)
    torch.nn.utils.clip_grad_norm_(
        ddp_model.parameters(),
        max_norm=1.0,
    )

    scale_before = scaler.get_scale()
    scaler.step(optimizer)
    scaler.update()
    scale_after = scaler.get_scale()

    return {
        "loss": float(loss.detach()),
        "did_update": scale_after >= scale_before,
    }
~~~

Đây là một bước minh họa. Trong chương trình đầy đủ, mỗi rank phải có process group, local device, DistributedSampler, seed policy và checkpoint handling đúng cách. Không gọi init_process_group nhiều lần trong cùng process.

### 10.4. Gradient accumulation và DDP no_sync

DDP có thể tránh all-reduce ở các microbatches trung gian bằng no_sync(), chỉ đồng bộ ở microbatch cuối. Context no_sync phải bao cả forward và backward.

~~~python
from contextlib import nullcontext


def ddp_accumulation_step(
    ddp_model,
    microbatches,
    optimizer,
    criterion,
    scaler,
):
    optimizer.zero_grad(set_to_none=True)
    total = len(microbatches)

    if total == 0:
        raise ValueError("microbatches must not be empty")

    for index, (inputs, targets) in enumerate(microbatches):
        is_last = index == total - 1
        sync_context = (
            nullcontext() if is_last else ddp_model.no_sync()
        )

        with sync_context:
            with torch.autocast(
                device_type="cuda",
                dtype=torch.float16,
            ):
                logits = ddp_model(inputs)
                loss = criterion(logits, targets) / total

            scaler.scale(loss).backward()

    scaler.unscale_(optimizer)
    torch.nn.utils.clip_grad_norm_(
        ddp_model.parameters(),
        max_norm=1.0,
    )

    scale_before = scaler.get_scale()
    scaler.step(optimizer)
    scaler.update()
    scale_after = scaler.get_scale()

    optimizer.zero_grad(set_to_none=True)
    return scale_after >= scale_before
~~~

Với DDP no_sync, gradients cục bộ được tích lũy trong các microbatches chưa đồng bộ; microbatch cuối kích hoạt đồng bộ. Giữ scaler cố định suốt cửa sổ accumulation và bảo đảm tất cả rank thực hiện cùng số microbatches/synchronization pattern.

### 10.5. DDP và communication hooks

Một số hệ thống dùng communication hooks để:
- nén gradient;
- chuyển dtype communication;
- thực hiện quantization;
- thay đổi reduction.

Các hook có thể thay đổi cách Inf/NaN lan truyền hoặc được phát hiện. Không giả định AMP + GradScaler hoạt động giống DDP mặc định nếu hook tự viết. Cần kiểm tra:
- dtype trước/sau hook;
- finite checks;
- scale consistency;
- skip-step synchronization;
- kết quả so với FP32 reference.

## 11. Kiểm tra ổn định số học

### 11.1. Theo dõi loss và scale

Các giá trị hữu ích:
- training loss;
- validation loss;
- current loss scale;
- số optimizer steps bị skip;
- gradient norm sau unscale;
- tỷ lệ gradient zero;
- số tensor có NaN/Inf;
- learning rate;
- throughput và memory.

Nếu scale liên tục giảm, có thể model thường xuyên overflow. Nếu scale giảm về rất thấp hoặc training không tiến triển, kiểm tra logits, loss, gradient và data scale.

### 11.2. Kiểm tra tensor finite

~~~python
def tensor_health(name, tensor):
    if tensor is None:
        return {
            "name": name,
            "present": False,
        }

    values = tensor.detach()
    return {
        "name": name,
        "present": True,
        "dtype": str(values.dtype),
        "shape": tuple(values.shape),
        "finite": bool(torch.isfinite(values).all()),
        "nan_count": int(torch.isnan(values).sum()),
        "inf_count": int(torch.isinf(values).sum()),
        "zero_fraction": float(
            (values == 0).float().mean()
        ),
    }
~~~

Zero fraction cao không nhất thiết là lỗi vì ReLU hoặc sparse activations có thể tạo nhiều zero hợp lệ. Cần diễn giải theo loại tensor và layer.

### 11.3. Kiểm tra gradients sau unscale

~~~python
def gradient_health(model):
    report = []
    for name, parameter in model.named_parameters():
        grad = parameter.grad
        if grad is None:
            report.append({
                "name": name,
                "has_grad": False,
            })
            continue

        grad_fp32 = grad.detach().float()
        report.append({
            "name": name,
            "has_grad": True,
            "finite": bool(torch.isfinite(grad_fp32).all()),
            "norm": float(torch.linalg.vector_norm(grad_fp32)),
            "zero_fraction": float(
                (grad_fp32 == 0).float().mean()
            ),
        })
    return report
~~~

Nên gọi sau scaler.unscale_(optimizer). Nếu gọi trước unscale, norm phản ánh scaled gradients và khó so với FP32 reference.

### 11.4. Anomaly detection

Trong quá trình debug có thể bật:

~~~python
with torch.autograd.detect_anomaly():
    with torch.autocast("cuda", dtype=torch.float16):
        logits = model(inputs)
        loss = criterion(logits, targets)
    scaler.scale(loss).backward()
~~~

Anomaly detection tốn thời gian và bộ nhớ, nên chỉ bật trong các bước debug có chọn lọc. Nó giúp truy vết một số lỗi backward nhưng không thay thế kiểm tra dữ liệu và forward outputs.

### 11.5. Phân biệt lỗi forward và gradient overflow

Nếu loss hoặc logits đã NaN/Inf trước backward, giảm loss scale thường không giải quyết nguyên nhân. Hãy kiểm tra:
- input range;
- normalization;
- activation saturation;
- division by zero;
- log of non-positive values;
- exponential overflow;
- custom kernels;
- invalid labels.

Nếu forward loss finite nhưng gradients overflow sau scaling, giảm scale có thể giúp. GradScaler chỉ quan sát gradient ở điểm unscale; nó không tự sửa forward NaN.

## 12. Các operator nhạy với precision

### 12.1. Softmax và log-sum-exp

Softmax chứa exponential và normalization. Với logits lớn hoặc chênh lệch lớn, phép tính có thể nhạy với precision. Dùng implementation ổn định (log-sum-exp trick) và kiểm tra dtype của operator.

Khi cần, tính softmax trên logits FP32:

~~~python
with torch.autocast("cuda", dtype=torch.float16):
    logits = model(inputs)

with torch.autocast("cuda", enabled=False):
    probabilities = torch.softmax(logits.float(), dim=-1)
~~~

### 12.2. Normalization và variance

BatchNorm/LayerNorm/RMSNorm tính thống kê có thể nhạy với rounding. Nhiều implementation AMP giữ accumulation hoặc một số phép tính nội bộ ở FP32. Với custom normalization, hãy dùng FP32 cho mean/variance nếu cần và xác minh backward.

### 12.3. Attention scores

Dot product QKᵀ có thể tạo logits lớn khi dimension hoặc activation scale cao. Scaled dot-product attention chia cho căn bậc hai head dimension, nhưng vẫn cần kiểm tra:
- input magnitude;
- attention mask;
- softmax precision;
- accumulation dtype;
- fused kernel behavior.

Không ép mọi attention về FP32 nếu kernel đã có stable implementation và hiệu năng quan trọng. Benchmark cả quality lẫn stability.

### 12.4. Loss functions

Cross-entropy, BCE, regression losses và contrastive losses có thể có miền giá trị khác nhau. Một số loss custom cần:
- logits FP32;
- reduction FP32;
- clamp có ý nghĩa;
- epsilon phù hợp;
- masking đúng.

Không thêm epsilon tùy tiện để che lỗi; phải hiểu miền toán học của loss.

### 12.5. Optimizer states

Trong AMP pattern thông thường, model parameters và optimizer states vẫn là FP32. Nếu tự chuyển parameters sang FP16, optimizer state có thể cũng dùng dtype thấp tùy optimizer, làm giảm độ ổn định.

Một số optimizer hoặc framework có master weights riêng. Không giả định cách lưu weights nếu chưa kiểm tra implementation.

## 13. Benchmark FP32, FP16 và BF16

### 13.1. So sánh công bằng

Giữ cố định:
- model architecture;
- dataset/split;
- batch size logic;
- optimizer và learning rate;
- training steps/epochs;
- seed policy;
- augmentation;
- checkpoint selection;
- evaluation protocol.

Nếu batch size thay đổi vì tiết kiệm memory, ghi rõ vì batch size ảnh hưởng optimization và BatchNorm.

### 13.2. Metric hiệu năng

Báo:
- examples/sec hoặc tokens/sec;
- step time;
- peak GPU memory;
- utilization;
- communication time;
- data loading time;
- total training wall time.

Đo sau warm-up và đủ iterations. Không so một lần chạy ngắn có startup overhead với một lần chạy đã warm-up.

### 13.3. Metric chất lượng

Báo:
- validation/test metric;
- loss curve;
- convergence steps;
- gradient health;
- number of skipped steps;
- calibration hoặc task-specific metrics nếu liên quan.

Mixed precision tốt khi cải thiện throughput/memory mà chất lượng và stability vẫn trong giới hạn chấp nhận.

### 13.4. Tolerance với FP32 reference

Không kỳ vọng mọi tensor hoặc weight cuối cùng trùng tuyệt đối với FP32. Training có stochasticity và rounding. So sánh:
- loss trend;
- validation metrics;
- convergence;
- gradient norms;
- update magnitudes;
- stability events.

Đặt tolerance dựa trên tác vụ, không chọn ngưỡng sau khi chỉ nhìn kết quả thuận lợi.

## 14. Lưu và khôi phục checkpoint

### 14.1. Lưu scaler state

Đối với FP16, scaler state là một phần của training state:

~~~python
checkpoint = {
    "model": model.state_dict(),
    "optimizer": optimizer.state_dict(),
    "scaler": scaler.state_dict(),
    "epoch": epoch,
    "global_step": global_step,
    "config": config,
}

torch.save(checkpoint, checkpoint_path)
~~~

Nếu không lưu scaler state, khi resume scale có thể quay về initial value. Training vẫn có thể chạy nhưng trajectory và overflow behavior có thể khác.

### 14.2. Khôi phục

~~~python
checkpoint = torch.load(
    checkpoint_path,
    map_location=device,
)

model.load_state_dict(checkpoint["model"])
optimizer.load_state_dict(checkpoint["optimizer"])
scaler.load_state_dict(checkpoint["scaler"])

start_epoch = checkpoint["epoch"] + 1
global_step = checkpoint["global_step"]
~~~

Đảm bảo model và optimizer đã được khởi tạo đúng trước khi load state. Với DDP, load model/optimizer/scaler theo quy trình rank phù hợp và giữ states đồng nhất. Nếu cần resume chính xác, lưu RNG states và sampler state theo rank.

### 14.3. Gắn dtype policy vào artifact

Lưu:
- autocast dtype;
- scaler enabled/config;
- initial/growth/backoff parameters;
- PyTorch/CUDA version;
- GPU model;
- model checkpoint ID;
- optimizer config;
- batch/accumulation policy.

Inference thường không cần GradScaler vì không backward. Tuy vậy, inference dtype vẫn cần được version hóa và kiểm thử.

## 15. Chẩn đoán sự cố

### 15.1. Loss thành NaN ngay từ đầu

Kiểm tra:
- input có NaN/Inf;
- label/index ngoài miền;
- normalization chia cho zero;
- log/sqrt miền không hợp lệ;
- learning rate quá lớn;
- model initialization;
- custom operator;
- autocast dtype không được hỗ trợ.

Chạy lại một batch bằng FP32 để khoanh vùng. Nếu FP32 cũng NaN, nguyên nhân có thể nằm ở data/model/loss thay vì loss scaling.

### 15.2. Loss finite nhưng scaler liên tục giảm

Kiểm tra:
- gradient norm;
- activation magnitude;
- learning rate;
- loss scale ban đầu;
- layer có gradient lớn;
- clipping order;
- custom backward;
- optimizer state.

Thử BF16 nếu GPU hỗ trợ, hoặc giữ các operator nhạy ở FP32. Không chỉ tăng backoff/growth settings mà không tìm nguyên nhân.

### 15.3. Training chậm hơn FP32

Có thể do:
- batch quá nhỏ;
- operator không có half-precision kernel nhanh;
- autocast cast qua lại nhiều;
- data loading bottleneck;
- communication chiếm phần lớn;
- model không tận dụng tensor cores;
- kiểm tra finite quá thường xuyên.

Profiler và benchmark theo stage giúp xác định bottleneck.

### 15.4. Validation giảm khi bật AMP

Kiểm tra:
- FP32 vs AMP loss/metric;
- dtype của custom loss;
- gradient clipping;
- scheduler step khi scaler skip;
- seed và data order;
- số optimizer updates thực tế;
- BatchNorm statistics;
- accumulation normalization.

Chạy nhiều seed và so cùng compute budget trước khi kết luận.

### 15.5. Các rank bị lệch scaler state

Trong DDP chuẩn, các rank nên có scale giống nhau nếu nhận cùng overflow outcome. Nếu scale khác:
- kiểm tra mỗi rank có cùng số optimizer steps;
- kiểm tra batch/microbatch count;
- kiểm tra custom communication hooks;
- kiểm tra scaler state restore;
- kiểm tra rank-specific skipped updates;
- kiểm tra exception làm một rank bỏ qua update.

Nếu một rank step còn rank khác skip, weights sẽ lệch. Cần bảo đảm quyết định step/skip nhất quán toàn bộ process group.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chuyển toàn bộ model sang FP16 không kiểm tra | Parameters/buffers/optimizer state có thể mất precision | Bắt đầu bằng autocast AMP |
| Dùng FP16 mà không loss scaling | Gradient nhỏ có thể underflow | Dùng GradScaler hoặc cân nhắc BF16 |
| Nghĩ loss scaling sửa mọi NaN | Forward NaN/Inf vẫn tồn tại | Kiểm tra forward và input |
| Quên unscale trước optimizer step | Optimizer nhận scaled gradients | scaler.unscale_ trước step |
| Clip trước unscale | Clip theo norm bị nhân scale | Unscale rồi clip |
| Gọi unscale_ nhiều lần | Sai state hoặc lỗi GradScaler | Một lần mỗi optimizer mỗi step |
| scaler.update mỗi microbatch | Scale thay đổi trong accumulation | Update sau optimizer step |
| Accumulate loss nhưng quên chia K | Effective gradient lớn gấp K | Normalize theo microbatch/sample count |
| DDP ranks dùng scale khác nhau | All-reduce gradient bị scale sai | Đồng bộ scaler/update path |
| Dùng no_sync chỉ quanh backward | Forward hooks/sync behavior không đúng ý định | Bọc cả forward và backward |
| Scheduler step khi optimizer step bị skip | LR schedule tiến dù weights không cập nhật | Chỉ step scheduler khi update thành công |
| So FP32/AMP với số optimizer steps khác nhau | Benchmark không công bằng | Khóa compute/update budget |
| Dùng test để chọn dtype/scale | Test leakage | Chọn trên validation |
| Không lưu scaler state | Resume có thể thay đổi dynamics | Lưu scaler.state_dict |
| Chỉ xem mean loss | Che overflow/rare instability | Theo dõi scale, gradient và skipped steps |
| Ép custom loss sang half | Sai số hoặc overflow | Tính loss/reduction nhạy ở FP32 |
| Bật anomaly detection production | Training chậm đáng kể | Chỉ bật khi debug |
| Coi BF16 luôn ổn định | Precision mantissa vẫn hạn chế | Kiểm tra task metrics và finite values |

## 17. Quy trình thực nghiệm đề xuất

1. **Tạo FP32 baseline:** xác nhận model/data/loss chạy ổn định.
2. **Chọn precision:** FP16 hoặc BF16 theo GPU và operator support.
3. **Bật autocast:** giữ model parameters ở FP32 theo AMP pattern thông thường.
4. **Bật GradScaler cho FP16:** dùng dynamic scaling trước khi tự tune static scale.
5. **Giữ loss semantics:** kiểm tra reduction và normalization.
6. **Đúng thứ tự backward:** scale, backward, unscale, clip, step, update.
7. **Thử accumulation:** giữ scale cố định trong toàn cửa sổ và normalize loss đúng.
8. **Thử DDP:** bảo đảm rank synchronization và scaler consistency.
9. **Theo dõi stability:** loss, scale, skipped steps, gradient norm, NaN/Inf.
10. **So quality:** validation metric và convergence với FP32.
11. **Benchmark performance:** throughput, memory, communication và wall time.
12. **Kiểm tra resume:** save/load model, optimizer, scaler và RNG state.
13. **Stress test:** batch extremes, long sequence, rare labels và input range.
14. **Chốt policy:** lưu dtype, scaler config, versions và benchmark report.

### 17.1. Mẫu báo cáo mixed precision

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Model/checkpoint | ... |
| GPU/hardware | ... |
| PyTorch/CUDA version | ... |
| Precision policy | FP32/FP16/BF16 |
| Autocast scope | ... |
| GradScaler | Enabled/disabled/config |
| Initial/final scale | ... |
| Overflow/skipped steps | ... |
| Batch size | ... |
| Gradient accumulation | ... |
| DDP world size | ... |
| Optimizer/scheduler | ... |
| Gradient clipping | ... |
| Validation metric | ... |
| NaN/Inf checks | ... |
| Throughput | ... |
| Peak memory | ... |
| Total wall time | ... |
| Resume test | ... |
| Known limitations | ... |

## 18. Bài tập và tự đối chiếu

### 18.1. Đề bài

1. Vì sao FP16 thường cần loss scaling trong training?
2. BF16 khác FP16 ở exponent và fraction bits như thế nào?
3. Mixed precision AMP khác model.half() ra sao?
4. Nếu loss là L và scale là S, gradient sau backward trên scaled loss bằng gì?
5. Vì sao phải unscale trước optimizer step?
6. Vì sao gradient clipping phải thực hiện sau unscale?
7. GradScaler làm gì khi phát hiện Inf/NaN trong gradient?
8. Vì sao loss scaling không sửa được NaN đã xuất hiện trong forward?
9. Trong gradient accumulation gồm K microbatches, loss mỗi microbatch thường được chia cho bao nhiêu?
10. Vì sao không update scaler giữa các microbatches trong cùng accumulation window?
11. Với DDP, vì sao các ranks cần cùng loss scale?
12. no_sync() nên bao quanh phần nào của microbatch?
13. Nếu scaler scale giảm sau update, điều đó thường cho biết gì?
14. Vì sao scheduler theo optimizer step cần bỏ qua step khi GradScaler skip optimizer update?
15. Một model chạy FP16 nhanh hơn nhưng validation metric giảm mạnh. Nêu bốn kiểm tra.
16. Vì sao phải lưu scaler.state_dict khi checkpoint/resume FP16 training?
17. BF16 không dùng GradScaler có nghĩa không cần kiểm tra NaN/Inf không?
18. Nêu ba chỉ số performance và ba chỉ số numerical stability nên theo dõi.

### 18.2. Tự đối chiếu

1. FP16 có exponent range hẹp; gradient nhỏ có thể underflow về zero. Loss scaling phóng đại gradient trước khi backward lưu giá trị ở dtype thấp.
2. FP16 có 5 exponent bits và 10 fraction bits; BF16 có 8 exponent bits và 7 fraction bits. BF16 có range rộng hơn, FP16 có mantissa precision cao hơn.
3. AMP dùng autocast policy theo operator và thường giữ parameters FP32; model.half() chuyển parameters/buffers sang half precision một cách tường minh.
4. \(\partial(SL)/\partial\theta=S\partial L/\partial\theta=Sg\).
5. Nếu không unscale, optimizer cập nhật theo gradient bị nhân S và update magnitude sai.
6. Clipping trước unscale đo norm của Sg nên threshold không còn áp dụng cho gradient thật g.
7. GradScaler bỏ optimizer update của step có non-finite gradients và giảm scale để thử lại ở bước sau.
8. Loss scaling tác động lên gradient backward; nó không sửa input, activation hoặc loss đã NaN/Inf trong forward.
9. Chia cho K nếu microbatches có cùng trọng số/số mẫu và muốn mean gradient của logical batch.
10. Vì gradients đã tích lũy được nhân bởi scale tại thời điểm backward; thay scale giữa chừng làm chúng không còn cùng hệ số.
11. All-reduce scaled gradients chỉ khôi phục đúng mean gradient nếu mọi rank dùng cùng S trước khi unscale.
12. Bọc cả forward và backward của các microbatches chưa đồng bộ trong no_sync(); microbatch cuối chạy đồng bộ bình thường.
13. Thường có overflow/non-finite gradients nên optimizer step đã bị bỏ qua và scale bị backoff.
14. Nếu weights không cập nhật mà scheduler vẫn tiến, learning-rate schedule không còn khớp số optimizer updates thực tế.
15. So FP32 baseline; kiểm tra loss/logits/gradients finite; kiểm tra clipping/unscale và skipped steps; kiểm tra BatchNorm/accumulation/optimizer update count; chạy nhiều seed và cùng compute budget.
16. Để resume đúng trạng thái dynamic scale, tránh quay về initial scale và thay đổi overflow behavior sau khi khởi động lại.
17. Không. BF16 có exponent range rộng nhưng vẫn có thể NaN/Inf do dữ liệu, operator, model hoặc optimization; luôn cần kiểm tra stability.
18. Performance: examples/sec, step time, peak memory. Stability: loss scale/skipped steps, gradient norm/zero fraction, NaN/Inf counts.

## 19. Checklist mixed precision và loss scaling

- [ ] Đã có FP32 baseline ổn định.
- [ ] Đã chọn FP16/BF16 dựa trên phần cứng và workload.
- [ ] Đã hiểu autocast policy và kiểm tra dtype thực tế.
- [ ] Đã giữ model parameters FP32 theo AMP pattern nếu không có lý do khác.
- [ ] Đã bật GradScaler cho FP16 khi cần.
- [ ] Đã hiểu công thức scaled loss và gradient unscale.
- [ ] Đã dùng đúng thứ tự forward, scale, backward, unscale, clip, step, update.
- [ ] Đã unscale mỗi optimizer đúng một lần mỗi step.
- [ ] Đã giữ scale cố định trong cửa sổ gradient accumulation.
- [ ] Đã normalize loss theo số microbatches/mẫu thực.
- [ ] Đã kiểm tra BatchNorm và batch-dependent operations khi accumulation.
- [ ] Đã đồng bộ scaler state và optimizer update giữa DDP ranks.
- [ ] Đã bọc cả forward/backward trong no_sync cho microbatches phù hợp.
- [ ] Đã kiểm tra finite values ở input, logits, loss và gradients.
- [ ] Đã phân biệt forward overflow với gradient overflow.
- [ ] Đã theo dõi scale, skipped steps và gradient norms.
- [ ] Đã giữ operator/loss nhạy ở FP32 khi cần.
- [ ] Đã so sánh quality với FP32 reference.
- [ ] Đã benchmark throughput, peak memory và wall time sau warm-up.
- [ ] Đã lưu scaler state cùng model/optimizer checkpoint.
- [ ] Đã kiểm tra resume và reproducibility.
- [ ] Đã lưu precision policy, hardware/software versions và cấu hình thực nghiệm.

**Kết luận:** Mixed precision dùng FP16 hoặc BF16 cho các phép toán phù hợp để giảm chi phí bộ nhớ và tăng throughput, trong khi AMP có thể giữ tham số và những phép toán nhạy ở FP32. Với FP16, loss scaling nhân loss trước backward rồi unscale gradients trước clipping và optimizer step; dynamic GradScaler tự giảm scale khi overflow và bỏ update không an toàn. Khi dùng gradient accumulation hoặc DDP, scale phải nhất quán trong cửa sổ tích lũy và giữa các ranks. Chất lượng triển khai cần được xác nhận bằng FP32 baseline, finite checks, skipped-step telemetry, benchmark hiệu năng và kiểm thử resume, thay vì chỉ dựa vào việc training loop chạy không báo lỗi.
