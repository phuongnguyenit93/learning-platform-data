# Chọn dtype và mixed precision theo phần cứng và độ ổn định

Huấn luyện mạng nơ-ron thường dùng số thực dấu phẩy động để lưu weights, activation, gradient và optimizer states. Dtype ảnh hưởng trực tiếp đến dung lượng bộ nhớ, tốc độ tính toán và sai số số học. Một lựa chọn phù hợp có thể giúp tăng batch size, giảm thời gian huấn luyện hoặc triển khai mô hình trên phần cứng có giới hạn; lựa chọn không phù hợp có thể gây overflow, underflow, NaN hoặc làm chất lượng dự đoán suy giảm.

**Mixed precision** kết hợp nhiều dtype trong cùng một quá trình. Ví dụ, model parameters và optimizer states có thể vẫn ở FP32, trong khi một số phép nhân ma trận và convolution dùng FP16 hoặc BF16; các phép toán nhạy với số học có thể được thực hiện ở FP32. Autocast của PyTorch hỗ trợ chọn dtype theo từng toán tử dựa trên chính sách của backend.

Không có dtype tốt nhất cho mọi model và thiết bị. FP16 có mantissa nhiều bit hơn BF16 nhưng dynamic range hẹp hơn; BF16 có exponent range gần FP32 nhưng độ chính xác tương đối thấp hơn; TF32 tăng tốc một số phép toán FP32 trên GPU hỗ trợ; FP8 cần scaling và quy trình chuyên biệt hơn. Cần benchmark trên workload thật và kiểm tra numerical stability thay vì chỉ nhìn throughput.

Bài học trình bày các định dạng số phổ biến, cách phần cứng thực thi chúng, cách dùng autocast và GradScaler, cách chẩn đoán sai số, cùng các recipe PyTorch cho training và inference. Mục tiêu là chọn cấu hình đáp ứng yêu cầu chất lượng với chi phí bộ nhớ và tính toán phù hợp.

Bài học thuộc chương **Tối ưu tài nguyên** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt FP32, TF32, FP16, BF16 và các định dạng FP8 phổ biến.
2. Giải thích precision, exponent range, overflow và underflow.
3. Phân biệt mixed precision training với việc chuyển toàn bộ model sang half precision.
4. Hiểu autocast chọn dtype cho các toán tử và vai trò của FP32 accumulation.
5. Chọn FP16 hoặc BF16 theo phần cứng và đặc tính số học của mô hình.
6. Dùng GradScaler đúng cách cho FP16 training.
7. Kết hợp autocast, gradient accumulation và gradient clipping.
8. Bật TF32 hoặc thiết lập float32 matmul precision khi phần cứng hỗ trợ.
9. Nhận diện các lỗi numerical stability và xây dựng FP32 baseline để đối chiếu.
10. Đánh giá chất lượng, memory, throughput và latency giữa các dtype.
11. Áp dụng mixed precision cho training, inference và distributed training.
12. Ghi lại cấu hình phần cứng, dtype và benchmark protocol để tái lập.

## 1. Dtype ảnh hưởng gì đến deep learning?

Một tensor dấu phẩy động lưu các giá trị gần đúng. Dtype quyết định:
- Số bit dùng để biểu diễn một phần tử.
- Số chữ số có nghĩa (precision).
- Khoảng giá trị biểu diễn được (dynamic range).
- Cách làm tròn và xử lý giá trị rất nhỏ/lớn.
- Các phép toán phần cứng có thể tăng tốc.

Với tensor có N phần tử, dung lượng lý thuyết chưa tính overhead:

| Dtype | Số bit/phần tử | Bộ nhớ xấp xỉ |
|---|---:|---:|
| FP32 | 32 | \(4N\) bytes |
| FP16 | 16 | \(2N\) bytes |
| BF16 | 16 | \(2N\) bytes |
| FP8 | 8 | \(N\) bytes |

Giảm dtype có thể giảm activation memory và bandwidth. Nhưng tổng memory training còn gồm parameters, gradients, optimizer states, activations, temporary buffers, communication buffers và allocator overhead. Vì vậy, giảm số bit của activation không có nghĩa peak memory giảm đúng theo cùng tỷ lệ.

### 1.1. Precision và dynamic range

Hai yếu tố thường bị nhầm lẫn:

- **Precision**: mức độ phân biệt giữa các giá trị gần nhau.
- **Dynamic range**: khoảng từ giá trị nhỏ đến lớn có thể biểu diễn.

Một dtype có precision cao hơn chưa chắc biểu diễn được giá trị lớn hơn. FP16 có nhiều bit fraction hơn BF16 nên phân biệt giá trị gần nhau tốt hơn quanh cùng exponent; BF16 có exponent rộng hơn nên biểu diễn được khoảng giá trị gần FP32.

### 1.2. Rounding error

Khi một giá trị thực không thể biểu diễn chính xác, nó được làm tròn về giá trị gần nhất theo quy tắc của định dạng và phần cứng.

Trong mạng sâu, sai số làm tròn có thể tích lũy qua:
- Nhiều phép nhân và cộng.
- Các tầng normalization.
- Softmax và logsumexp.
- Cập nhật weights nhỏ.
- Chuỗi thời gian dài hoặc attention sequence dài.

Một sai số nhỏ ở một phép toán không nhất thiết gây vấn đề; tác động phụ thuộc kiến trúc, scale của activation/gradient và số lần tính toán.

## 2. Các định dạng dấu phẩy động phổ biến

### 2.1. FP32 (single precision)

FP32 dùng 32 bit:
- 1 bit sign.
- 8 bit exponent.
- 23 bit fraction (mantissa lưu trữ).
- Khoảng 6–7 chữ số thập phân có nghĩa trong thực tế.

FP32 thường là baseline ổn định cho training và debugging. Nó tốn bộ nhớ và bandwidth hơn FP16/BF16, đồng thời có thể chậm hơn trên GPU tối ưu cho Tensor Core operations.

FP32 vẫn có giới hạn số học; nó không ngăn mọi overflow, underflow hoặc instability do thuật toán.

### 2.2. FP16 (IEEE half precision)

FP16 dùng:
- 1 bit sign.
- 5 bit exponent.
- 10 bit fraction.
- Giá trị hữu hạn lớn nhất khoảng 65.504.
- Giá trị normal dương nhỏ nhất khoảng \(6.10\times10^{-5}\); subnormal có thể xuống khoảng \(5.96\times10^{-8}\).

Ưu điểm:
- 16-bit storage giúp giảm memory và bandwidth.
- Được nhiều GPU hỗ trợ tăng tốc matrix multiplication và convolution.
- Có nhiều bit fraction hơn BF16 nên precision tương đối tốt hơn quanh cùng exponent.

Hạn chế:
- Exponent range hẹp, dễ overflow khi activation hoặc gradient lớn.
- Gradient rất nhỏ có thể underflow về zero.
- Thường cần loss scaling khi training.

### 2.3. BF16 (Brain Floating Point)

BF16 dùng:
- 1 bit sign.
- 8 bit exponent.
- 7 bit fraction.
- Exponent range gần với FP32.
- Precision thấp hơn FP16 vì ít bit fraction hơn.

Ưu điểm:
- Dynamic range rộng, giảm nguy cơ overflow/underflow do range hẹp.
- Phù hợp với nhiều workload deep learning có activation/gradient scale biến động.
- Trên phần cứng hỗ trợ, BF16 thường có tốc độ tương tự FP16 và không cần GradScaler trong nhiều training recipes.

Hạn chế:
- Sai số làm tròn lớn hơn FP16 quanh cùng exponent.
- Những cập nhật rất nhỏ hoặc phép tính cần phân biệt giá trị gần nhau có thể nhạy hơn.
- Phải benchmark vì tốc độ phụ thuộc thế hệ GPU, CPU, backend và shape.

### 2.4. So sánh FP32, FP16 và BF16

| Đặc tính | FP32 | FP16 | BF16 |
|---|---|---|---|
| Bits | 32 | 16 | 16 |
| Exponent bits | 8 | 5 | 8 |
| Fraction bits | 23 | 10 | 7 |
| Dynamic range | Rộng | Hẹp hơn | Gần FP32 |
| Precision tương đối | Cao | Cao hơn BF16 | Thấp hơn FP16 |
| Storage | Lớn | Nhỏ | Nhỏ |
| GradScaler | Không thường cần | Thường cần | Thường không cần |
| Vai trò thường gặp | Baseline/accumulation | Mixed precision | Mixed precision |

Không thể kết luận BF16 luôn tốt hơn FP16 chỉ vì exponent range rộng. Nếu model nhạy với precision của mantissa, FP16 có thể cho kết quả tốt hơn; nếu model có activation/gradient range rộng, BF16 có thể ổn định hơn.

### 2.5. TF32 (TensorFloat-32)

TF32 là định dạng tính toán nội bộ trên một số NVIDIA GPU, đặc biệt các kiến trúc có Tensor Cores hỗ trợ TF32. Nó thường được dùng cho matrix multiplication và convolution có input/output FP32:
- Giữ exponent range như FP32.
- Dùng mantissa ngắn hơn, thường được mô tả với độ chính xác mantissa 10 bit.
- Tích lũy kết quả ở FP32 trong các phép toán được hỗ trợ.

TF32 có thể tăng tốc một số phép toán FP32 mà không yêu cầu người dùng đổi dtype tensor sang FP16/BF16. Tuy nhiên, nó không áp dụng cho mọi toán tử và có thể làm kết quả khác FP32 full precision.

Trong PyTorch, có thể điều khiển float32 matmul precision hoặc backend TF32 flags. API và mặc định có thể thay đổi theo phiên bản; cần ghi lại setting và kiểm tra backend đang dùng.

### 2.6. FP8

FP8 là nhóm định dạng 8-bit dùng trong một số accelerator thế hệ mới. Hai dạng thường gặp:
- **E4M3**: 4 exponent bits và 3 mantissa bits; ưu tiên precision tương đối hơn trong một số dải.
- **E5M2**: 5 exponent bits và 2 mantissa bits; ưu tiên dynamic range rộng hơn.

Các biến thể cụ thể như E4M3FN có quy tắc biểu diễn finite values riêng; không nên suy ra range chỉ từ tên format.

FP8 thường cần scaling factors, calibration/observation của tensor ranges và lựa chọn format khác nhau cho forward/backward hoặc tensor types. Một số hệ thống giữ master weights hoặc accumulation ở dtype cao hơn. Hỗ trợ phụ thuộc accelerator, driver, CUDA, framework và recipe; không phải cứ chọn một dtype float8 trong autocast là có training pipeline FP8 hoàn chỉnh.

FP8 nên được triển khai qua API/recipe được framework và phần cứng hỗ trợ, rồi đánh giá kỹ numerical accuracy và convergence.

## 3. Phần cứng quyết định dtype nào có lợi

### 3.1. GPU và Tensor Cores

GPU có thể có throughput rất khác nhau giữa:
- FP32 scalar/core operations.
- TF32 Tensor Core operations.
- FP16/BF16 Tensor Core operations.
- FP8 Tensor Core operations trên accelerator phù hợp.

Hiệu năng còn phụ thuộc:
- Compute capability và thế hệ GPU.
- Tensor dimensions và alignment.
- Batch size/sequence length.
- Kernel implementation và library version.
- Memory bandwidth và data loading.
- Communication overhead trong distributed training.

Một dtype có theoretical peak cao không bảo đảm model chạy nhanh hơn nếu workload bị giới hạn bởi data loading, memory access hoặc kernel launch overhead.

### 3.2. Kiểm tra capability bằng PyTorch

~~~python
import torch

def report_cuda_capability():
    if not torch.cuda.is_available():
        print("CUDA is not available")
        return

    for index in range(torch.cuda.device_count()):
        properties = torch.cuda.get_device_properties(index)
        with torch.cuda.device(index):
            bf16_supported = torch.cuda.is_bf16_supported()
        print({
            "device": index,
            "name": properties.name,
            "capability": torch.cuda.get_device_capability(index),
            "total_memory_gb": round(
                properties.total_memory / (1024 ** 3), 2
            ),
            "bf16_supported": bf16_supported,
        })
~~~

Các API capability là thông tin đầu vào, không thay thế benchmark. Một thiết bị có thể báo hỗ trợ BF16 nhưng performance còn phụ thuộc workload và software stack. Với multi-GPU, cần kiểm tra từng device nếu cluster có GPU không đồng nhất.

### 3.3. CPU và accelerator khác

CPU có thể hỗ trợ BF16 vector instructions hoặc matrix engines tùy kiến trúc. Một số accelerator khác hỗ trợ BF16/FP16/FP8 theo cách riêng. Không nên suy luận dtype nhanh nhất chỉ từ tên thiết bị; cần xem backend thực tế và đo trên đúng workload.

## 4. Full precision, half precision và mixed precision

### 4.1. Full precision training

Trong full FP32 training, forward, loss, backward và optimizer update chủ yếu dùng FP32 (ngoại trừ các kernel có internal precision policy riêng như TF32 nếu được bật).

Ưu điểm:
- Dễ làm baseline.
- Ít rủi ro numerical issues hơn low precision.
- Hữu ích khi debug NaN/Inf hoặc so sánh chất lượng.

Nhược điểm:
- Memory footprint lớn.
- Có thể giảm throughput trên GPU ưu tiên Tensor Cores.
- Batch size có thể bị giới hạn bởi memory.

### 4.2. Half precision training

Ép toàn bộ model và inputs sang FP16/BF16 có thể giảm memory, nhưng cần tự xử lý nhiều chi tiết:
- Parameters có thể bị lưu ở low precision.
- Optimizer state có thể theo dtype của parameters.
- Gradient và update nhỏ có thể bị mất do rounding.
- Một số toán tử không hỗ trợ hoặc không ổn định với low precision.

Cách này khác với mixed precision training phổ biến trong PyTorch.

### 4.3. Mixed precision training

Một recipe thường dùng:
- Model parameters giữ FP32.
- Optimizer states thường giữ FP32.
- Autocast chọn FP16/BF16 cho các phép toán phù hợp.
- Các phép toán nhạy cảm có thể chạy FP32 theo autocast policy.
- Với FP16, GradScaler scale loss để giảm gradient underflow.

Như vậy, mixed precision không có nghĩa mọi tensor đều dùng một dtype duy nhất. Dtype có thể khác nhau giữa parameters, activations, gradients, loss và optimizer states.

### 4.4. Master weights và optimizer states

Trong recipe autocast thông thường, model parameters vẫn là FP32; optimizer cập nhật các parameters đó và optimizer states thường là FP32. Activation trong forward có thể là FP16/BF16.

Một số recipe low-precision hoặc FP8 chuyên biệt dùng master weights/optimizer state ở dtype cao hơn để giữ cập nhật ổn định. Chi tiết phụ thuộc framework và optimizer implementation; cần kiểm tra thực tế thay vì giả định mọi mixed-precision recipe có cùng layout bộ nhớ.

## 5. Autocast trong PyTorch

Autocast tự động chọn dtype cho các toán tử dựa trên device type và dtype được chỉ định. Những phép toán có thể hưởng lợi từ low precision như matrix multiplication/convolution thường được chạy low precision trên backend hỗ trợ; một số phép toán nhạy với precision được chạy hoặc nâng lên FP32.

### 5.1. Autocast cho CUDA FP16

~~~python
import torch

model.train()

with torch.autocast(
    device_type="cuda",
    dtype=torch.float16,
):
    logits = model(inputs)
    loss = criterion(logits, targets)

loss.backward()
~~~

Đây là phần minh họa autocast. Với FP16 training đầy đủ, nên kết hợp GradScaler như phần tiếp theo. Không cần gọi phương thức half trên toàn bộ model khi dùng recipe autocast chuẩn.

### 5.2. Autocast cho CUDA BF16

~~~python
with torch.autocast(
    device_type="cuda",
    dtype=torch.bfloat16,
):
    logits = model(inputs)
    loss = criterion(logits, targets)

loss.backward()
~~~

BF16 thường không cần GradScaler do exponent range rộng, nhưng vẫn cần theo dõi loss, gradient norm và validation quality. BF16 có precision thấp hơn FP16 nên vẫn có thể ảnh hưởng các phép toán nhạy.

### 5.3. Autocast cho CPU

Một số CPU và backend hỗ trợ autocast BF16:

~~~python
with torch.autocast(
    device_type="cpu",
    dtype=torch.bfloat16,
):
    outputs = model(inputs)
    loss = criterion(outputs, targets)
~~~

Hỗ trợ và hiệu năng phụ thuộc CPU instruction set, PyTorch build và operator coverage. Nếu backend không hỗ trợ toán tử hoặc dtype cần dùng, có thể phát sinh fallback hoặc lỗi; kiểm tra trên môi trường triển khai thực tế.

### 5.4. Không ép mọi phép toán sang low precision

Các phép toán như reductions, normalization, softmax, logsumexp hoặc loss có thể nhạy với numerical range. Autocast policy của framework được thiết kế để xử lý nhiều trường hợp phổ biến. Nếu tự cast thủ công, có thể vô tình làm các phép toán này mất ổn định.

Khi custom operation có vấn đề:
- Kiểm tra dtype input/output của operation.
- Thử đưa phần nhạy cảm về FP32.
- Giữ phần matrix/convolution ở low precision nếu có lợi.
- Đo lại cả performance và numerical error.

## 6. GradScaler cho FP16 training

FP16 có dynamic range hẹp. Gradient rất nhỏ có thể bị làm tròn thành zero trước khi optimizer dùng chúng. Loss scaling nhân loss với một hệ số S:

\[
L_{\mathrm{scaled}}=S L.
\]

Theo chain rule:

\[
\nabla_\theta L_{\mathrm{scaled}}
=
S\nabla_\theta L.
\]

Sau backward, GradScaler unscale gradients trước optimizer step. Nếu phát hiện Inf/NaN, scaler bỏ qua optimizer update và giảm scale; nếu nhiều steps ổn định, scale có thể tăng dần.

### 6.1. Vì sao loss scaling giúp?

Nhân loss trước backward làm gradient có magnitude lớn hơn trong quá trình biểu diễn low precision. Khi unscale, gradient được đưa về scale ban đầu, hạn chế underflow.

Loss scaling không tăng độ chính xác của forward pass, không sửa overflow trong activation và không giải quyết lỗi logic. Nếu forward logits đã Inf, GradScaler không thể tự khôi phục thông tin đã mất.

### 6.2. Dynamic loss scaling

GradScaler tự điều chỉnh scale dựa trên việc có gradient không hữu hạn hay không:
- Scale giảm khi gặp overflow.
- Scale tăng sau một khoảng steps không overflow.
- Optimizer update bị bỏ qua khi gradients không hữu hạn.

Theo dõi scale giúp chẩn đoán. Nếu scale liên tục giảm hoặc optimizer step thường xuyên bị bỏ qua, cần kiểm tra learning rate, activation range, loss, custom ops và input data.

### 6.3. BF16 có cần GradScaler không?

Trong nhiều recipe BF16, GradScaler không cần thiết vì exponent range gần FP32. Dùng scaler thường không đem lại lợi ích tương tự FP16. Tuy nhiên, BF16 không loại bỏ rounding error; cần đánh giá loss và quality trên workload thực tế.

## 7. PyTorch: training loop với FP16 và GradScaler

Ví dụ dùng PyTorch AMP API hiện đại. Model parameters giữ FP32; autocast chọn dtype cho các phép toán phù hợp.

~~~python
import torch

device = torch.device("cuda")
amp_dtype = torch.float16

model = model.to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)
scaler = torch.amp.GradScaler(
    "cuda",
    enabled=(amp_dtype == torch.float16),
)

for inputs, targets in train_loader:
    inputs = inputs.to(device, non_blocking=True)
    targets = targets.to(device, non_blocking=True)

    optimizer.zero_grad(set_to_none=True)

    with torch.autocast(
        device_type="cuda",
        dtype=amp_dtype,
    ):
        logits = model(inputs)
        loss = criterion(logits, targets)

    scaler.scale(loss).backward()

    scaler.unscale_(optimizer)
    torch.nn.utils.clip_grad_norm_(
        model.parameters(),
        max_norm=1.0,
    )

    old_scale = scaler.get_scale()
    scaler.step(optimizer)
    scaler.update()
    new_scale = scaler.get_scale()

    # Scheduler chỉ tiến nếu optimizer update không bị GradScaler bỏ qua.
    if new_scale >= old_scale:
        scheduler.step()
~~~

Nếu dùng BF16, đặt amp_dtype thành torch.bfloat16; scaler được disabled trong ví dụ. Với scaler disabled, các phương thức vẫn thực hiện optimizer step theo cách tương thích với recipe này.

### 7.1. Thứ tự các bước quan trọng

1. Forward dưới autocast.
2. Tính loss.
3. Scale loss và backward.
4. Unscale gradients.
5. Gradient clipping.
6. Optimizer step qua scaler.
7. Cập nhật scaler.
8. Scheduler step nếu optimizer update thực sự diễn ra.

Không clip gradients trước unscale, vì khi đó gradients còn bị nhân với loss scale.

### 7.2. Gradient accumulation

Với A micro-batches cho một optimizer update, loss mean mỗi micro-batch thường được chia cho A trước khi backward:

~~~python
optimizer.zero_grad(set_to_none=True)

for micro_batch in micro_batches:
    with torch.autocast("cuda", dtype=amp_dtype):
        logits = model(micro_batch["inputs"])
        loss = criterion(logits, micro_batch["targets"])
        loss = loss / len(micro_batches)

    scaler.scale(loss).backward()

scaler.unscale_(optimizer)
torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
scaler.step(optimizer)
scaler.update()
~~~

Nếu micro-batches có số mẫu/token hợp lệ khác nhau, chia đều cho số micro-batches không còn tương đương global mean. Khi đó cần tính loss sum và chuẩn hóa theo tổng valid count.

## 8. TF32 và float32 matmul precision

TF32 có thể tăng tốc một số phép toán FP32 trên NVIDIA GPU có hỗ trợ. Trong PyTorch, một cách điều khiển matmul precision là:

~~~python
import torch

# Cho phép backend dùng precision thấp hơn FP32 đầy đủ
# cho một số float32 matrix multiplications khi phù hợp.
torch.set_float32_matmul_precision("high")
~~~

Một lựa chọn khác trên một số phiên bản PyTorch/backend:

~~~python
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
~~~

Các flags và API có thể khác nhau theo phiên bản. set_float32_matmul_precision điều khiển float32 matrix multiplication; convolution backend có setting riêng. Kiểm tra tài liệu của phiên bản đang dùng và log cấu hình khi benchmark.

### 8.1. Khi nào nên thử TF32?

- Model đang chạy FP32 trên GPU hỗ trợ TF32.
- Matrix multiplication/convolution chiếm phần lớn runtime.
- Muốn giữ tensor dtype ở FP32 trong phần lớn code.
- Sai số so với FP32 đầy đủ nằm trong giới hạn task.

TF32 không giảm storage của tensor FP32. Lợi ích chính là tốc độ tính toán ở các operation được hỗ trợ, không phải giảm bộ nhớ parameters/activations xuống một nửa.

### 8.2. So sánh TF32 với AMP

| Tiêu chí | TF32 | AMP FP16/BF16 |
|---|---|---|
| Tensor dtype phía user | Thường vẫn FP32 | Autocast chọn low precision cho một số ops |
| Storage tensor | Không tự giảm | Có thể giảm activation storage |
| Operation coverage | Một số matmul/conv backend | Nhiều op theo autocast policy |
| GradScaler | Không cần chỉ vì TF32 | Thường cần với FP16; thường không với BF16 |
| Mục tiêu | Tăng tốc phép toán FP32 | Tăng tốc và giảm memory |

## 9. Chọn dtype theo workload

Không nên chọn dtype chỉ dựa trên model family. Cần xét phần cứng, toán tử chiếm runtime, range activation/gradient và yêu cầu chất lượng.

| Tình huống | Cấu hình nên benchmark trước | Điểm cần kiểm tra |
|---|---|---|
| Debug numerical issue | FP32 | NaN/Inf và baseline quality |
| GPU hỗ trợ BF16 tốt, model có range rộng | BF16 autocast | Rounding và validation drift |
| GPU Tensor Core hỗ trợ FP16, workload ổn định | FP16 autocast + GradScaler | Overflow/underflow, scaler behavior |
| Model FP32 trên GPU hỗ trợ TF32 | TF32 matmul/conv | Sai số so FP32 đầy đủ |
| CPU hỗ trợ BF16 acceleration | CPU BF16 autocast | Operator coverage và throughput |
| Accelerator có FP8 recipe được hỗ trợ | FP8 theo framework recipe | Scaling, calibration và quality |
| Inference có giới hạn memory | BF16/FP16 autocast hoặc weight dtype phù hợp | Latency, memory và output drift |

### 9.1. Ảnh và CNN

Convolution thường có thể hưởng lợi từ Tensor Cores. Kiểm tra:
- Input resolution và channels.
- Batch size.
- Convolution shapes.
- BatchNorm behavior.
- Accuracy trên ảnh khó và class hiếm.

Nếu dùng BatchNorm, lưu ý running statistics và autocast policy; không chuyển toàn model sang train/eval sai mục đích chỉ để bật mixed precision.

### 9.2. Transformer và attention

Transformer dùng nhiều matrix multiplications, attention scores, softmax và normalization. Mixed precision có thể tăng tốc projection/MLP, nhưng softmax, reductions và normalization nhạy với precision.

Kiểm tra:
- Sequence length.
- Attention score range.
- Masking và causal mask.
- Loss scaling với FP16.
- BF16 precision cho logits và small updates.
- Padding/masked tokens.

### 9.3. Audio và time series

Các input có dynamic range lớn, signal scaling hoặc chuỗi dài có thể tạo activation/gradient ranges khác nhau. Chuẩn hóa dữ liệu và theo dõi signal magnitudes trước khi đổi dtype.

### 9.4. Graph neural networks

Scatter, segment reductions và aggregation có thể có behavior khác với dense matrix multiplication. Không giả định mọi GNN operator đều được tăng tốc như GEMM. Kiểm tra dtype support của sparse/scatter kernels và accuracy trên graph có degree lớn.

## 10. Numerical stability: overflow, underflow và NaN

### 10.1. Overflow

Overflow xảy ra khi giá trị vượt maximum finite value của dtype và trở thành Inf hoặc một giá trị không hợp lệ theo operation.

Dấu hiệu:
- Activation có Inf.
- Loss thành Inf.
- Gradient norm vô hạn.
- Parameters trở thành NaN sau update.

Cách xử lý:
- Kiểm tra input/reward/loss scale.
- Kiểm tra learning rate và initialization.
- Dùng BF16 hoặc FP32 cho operation nhạy.
- Giảm activation scale hoặc chuẩn hóa dữ liệu.
- Với FP16, dùng GradScaler cho gradient underflow, nhưng nhớ scaler không sửa forward overflow.

### 10.2. Underflow

Underflow xảy ra khi magnitude quá nhỏ để biểu diễn và bị làm tròn về zero hoặc subnormal. Gradient nhỏ có thể biến mất, khiến một số weights không cập nhật như mong muốn.

Cách xử lý:
- Dùng GradScaler trong FP16 training.
- Kiểm tra gradient distribution.
- Dùng BF16/FP32 cho operation cần range rộng.
- Xem lại loss normalization và architecture.

### 10.3. NaN propagation

Một operation có thể tạo NaN khi:
- Chia 0.
- Log số không dương.
- Inf trừ Inf.
- Softmax/logsumexp trên input bất thường.
- Custom kernel xử lý mask sai.

NaN thường lan qua nhiều tầng và làm hỏng optimizer state. Nên phát hiện sớm ở input, loss, gradients và parameters.

### 10.4. Kiểm tra finite values

~~~python
import torch

def check_finite(name, tensor):
    if not torch.isfinite(tensor).all():
        finite_mask = torch.isfinite(tensor)
        finite_count = int(finite_mask.sum().item())
        total_count = tensor.numel()
        raise FloatingPointError(
            f"{name} contains non-finite values: "
            f"{total_count - finite_count}/{total_count}"
        )
~~~

Trong debug, có thể kiểm tra inputs, labels, model outputs/logits, loss, gradients sau backward, parameters sau optimizer step và optimizer states.

Không cần đồng bộ GPU và scan toàn bộ tensor ở mọi step trong production vì có thể làm chậm training. Có thể bật checks theo interval hoặc trong debug runs.

## 11. Custom operations và vùng cần FP32

Autocast có policy theo operation. Custom autograd functions hoặc extension có thể không tự xử lý dtype như các PyTorch operators chuẩn.

Nếu một vùng nhạy cần FP32, có thể tắt autocast cục bộ:

~~~python
with torch.autocast("cuda", dtype=torch.float16):
    features = encoder(inputs)

    with torch.autocast("cuda", enabled=False):
        stable_features = features.float()
        probabilities = stable_custom_operation(stable_features)

    logits = head(features)
~~~

Khi tắt autocast, phải cast input phù hợp với dtype mà operation mong đợi. Không cast mọi tensor sang FP32 tùy tiện vì có thể tăng memory và làm mất lợi ích mixed precision. Cô lập đúng phần nhạy và đo tác động.

## 12. Mixed precision cho inference

Inference không cần backward hoặc GradScaler. Có thể dùng autocast cùng torch.inference_mode():

~~~python
model.eval()

with torch.inference_mode():
    with torch.autocast(
        device_type="cuda",
        dtype=torch.bfloat16,
    ):
        predictions = model(inputs)
~~~

Nếu phần cứng không hỗ trợ BF16 hiệu quả, thử FP16 hoặc FP32/TF32. Với deployment, cần kiểm tra accuracy và calibration, output drift so với reference FP32, latency p50/p95, throughput, peak memory, batch size thực tế, warmup và concurrency.

Một model có throughput cao trên batch lớn có thể có latency đơn request không tốt; benchmark phải khớp serving pattern.

## 13. So sánh numerical quality với FP32 baseline

FP32 baseline giúp phát hiện ảnh hưởng của dtype. Với classification:
- Accuracy/top-k accuracy.
- Macro-F1 hoặc metric task.
- NLL/Brier/ECE nếu xác suất quan trọng.
- Per-class/per-domain metrics.

Với regression:
- MAE/RMSE.
- Relative error.
- Prediction interval coverage nếu có.
- Error theo target magnitude.

Có thể đo output difference:

\[
E_{\mathrm{abs}}=
\frac{1}{N}\sum_i
|y_i^{\mathrm{low}}-y_i^{\mathrm{FP32}}|,
\]

\[
E_{\mathrm{rel}}=
\frac{
\|y^{\mathrm{low}}-y^{\mathrm{FP32}}\|_2
}{
\|y^{\mathrm{FP32}}\|_2+\epsilon
}.
\]

Output closeness không bảo đảm task quality giống nhau; cần đo cả metric downstream và phân tích các mẫu có prediction thay đổi.

## 14. Benchmark throughput và memory

### 14.1. Throughput

Throughput có thể đo bằng images/second, tokens/second, sequences/second hoặc samples/second.

Nên warm up trước khi đo, đồng bộ CUDA quanh vùng timing và dùng nhiều iterations. Với GPU, host wall-clock đơn giản có thể đo sai do kernel execution bất đồng bộ.

~~~python
import time
import torch

def benchmark_cuda_step(step_fn, warmup=20, iterations=100):
    for _ in range(warmup):
        step_fn()

    torch.cuda.synchronize()
    start = time.perf_counter()

    for _ in range(iterations):
        step_fn()

    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    return {
        "seconds_per_step": elapsed / iterations,
        "steps_per_second": iterations / elapsed,
    }
~~~

Benchmark function cần thực hiện cùng workload và cùng trạng thái model/optimizer giữa các cấu hình. Nếu đo training step, bảo đảm không vô tình giữ graph hoặc làm tăng memory qua iterations.

### 14.2. Peak memory

~~~python
import torch

torch.cuda.reset_peak_memory_stats()

# Chạy workload cần đo tại đây.

torch.cuda.synchronize()
peak_allocated_gb = (
    torch.cuda.max_memory_allocated() / (1024 ** 3)
)
peak_reserved_gb = (
    torch.cuda.max_memory_reserved() / (1024 ** 3)
)

print({
    "peak_allocated_gb": peak_allocated_gb,
    "peak_reserved_gb": peak_reserved_gb,
})
~~~

Allocated là memory đang được tensor allocator sử dụng; reserved là memory allocator đã giữ từ CUDA. Hai giá trị khác nhau và cần ghi riêng.

### 14.3. So sánh công bằng

Khi so dtype:
- Dùng cùng model, data split và preprocessing.
- Dùng cùng batch size trước, sau đó benchmark batch size tối đa nếu cần.
- Cùng optimizer, schedule và số samples/updates.
- Warm up kernel và dataloader.
- Đồng bộ GPU khi đo.
- Chạy nhiều lần và báo median/percentiles.
- Đo peak memory và task quality cùng lúc.

Nếu một dtype cho phép batch lớn hơn, hãy báo cả so sánh cùng batch và best-throughput dưới memory budget.

## 15. PyTorch: chọn dtype theo capability

Một helper đơn giản có thể chọn BF16 khi CUDA báo hỗ trợ, còn lại dùng FP16. Đây chỉ là điểm khởi đầu; benchmark có thể cho thấy FP16 nhanh hoặc ổn định hơn trên workload cụ thể.

~~~python
import torch

def choose_cuda_amp_dtype(prefer_bf16=True):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available")

    if prefer_bf16 and torch.cuda.is_bf16_supported():
        return torch.bfloat16

    return torch.float16

amp_dtype = choose_cuda_amp_dtype()
use_grad_scaler = amp_dtype == torch.float16
~~~

Helper không kiểm tra toàn bộ operator coverage, driver, custom kernels hoặc multi-GPU heterogeneity. Hãy xác nhận trên model thật và ghi rõ dtype cuối cùng được dùng.

## 16. Mixed precision trong distributed training

Trong DDP, mỗi rank chạy autocast trên local forward. Gradient synchronization vẫn diễn ra theo DDP semantics. Cần:
- Dùng cùng autocast dtype trên các rank.
- Dùng cùng loss scaling configuration.
- Unscale trước gradient clipping.
- Chỉ optimizer-step và scheduler-step theo đúng update boundary.
- Kiểm tra overflow/skip behavior nhất quán.
- Log scaler scale và non-finite events.

Khi accumulation kết hợp DDP, chia loss theo effective window và dùng no_sync cho các micro-batches chưa cần all-reduce. Mixed precision không thay đổi công thức global batch size, nhưng numerical scale của gradients và communication dtype có thể phụ thuộc backend/configuration.

## 17. Chẩn đoán chọn dtype không phù hợp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Loss thành Inf ở FP16 | Activation hoặc loss vượt range | Thử BF16/FP32, kiểm tra input và logits |
| GradScaler giảm scale liên tục | Gradient overflow thường xuyên | LR, loss scale, gradient distribution |
| Gradients bằng 0 nhiều | Underflow hoặc masking/loss bug | So FP32, BF16, scaler và loss normalization |
| BF16 loss ổn nhưng metric giảm | Mantissa precision không đủ cho task | So FP32/FP16, kiểm tra output drift |
| NaN xuất hiện sau optimizer step | Gradient hoặc optimizer state không hữu hạn | Check gradients trước step và states sau step |
| AMP không nhanh hơn FP32 | Workload memory/data-bound hoặc op fallback | Profiler, kernel coverage, batch size |
| Memory không giảm như dự kiến | Optimizer states/parameters vẫn FP32 | Phân tích tensor dtypes và peak memory |
| Inference output lệch nhiều | Op nhạy với low precision | Đưa vùng nhạy về FP32 |
| Một GPU chạy được, GPU khác lỗi | Capability/software stack khác nhau | Kiểm tra từng device và backend |
| TF32 không tăng tốc | Workload không bị matmul-bound hoặc setting không áp dụng | Profile operators và backend flags |

### 17.1. Quy trình debug có kiểm soát

1. Chạy một batch cố định bằng FP32.
2. Lưu outputs, loss và metric làm reference.
3. Chạy cùng batch bằng BF16 autocast.
4. Chạy FP16 autocast cùng GradScaler nếu phần cứng hỗ trợ.
5. So outputs, gradients và task metrics.
6. Bật finite checks để xác định bước đầu tiên có Inf/NaN.
7. Nếu cần, tắt autocast cục bộ ở operation nhạy.
8. Đánh giá lại trên nhiều batches và validation set.
9. Chỉ sau đó mới chạy benchmark throughput.

Đừng thay dtype, learning rate, batch size và optimizer cùng lúc; nếu kết quả thay đổi sẽ khó xác định nguyên nhân.

## 18. Thiết kế benchmark dtype

Một benchmark có thể dùng các cấu hình:

| Run | Compute mode | GradScaler | Mục đích |
|---|---|---|---|
| A | FP32 baseline | Không | Reference quality/stability |
| B | FP32 + TF32 nếu hỗ trợ | Không | Tăng tốc matmul/conv |
| C | FP16 autocast | Có | Throughput và range sensitivity |
| D | BF16 autocast | Thường không | Dynamic range và precision |
| E | FP8 recipe chuyên biệt | Theo recipe | Thử nghiệm accelerator mới |

### 18.1. Các metric cần báo

- Task metric cuối.
- Training loss và validation loss.
- NLL/calibration nếu xác suất quan trọng.
- Samples/s hoặc tokens/s.
- Step time và latency.
- Peak allocated/reserved memory.
- Số optimizer updates và samples/tokens seen.
- GradScaler scale và số lần skip update.
- Gradient norm và non-finite events.
- Hardware, driver, CUDA, PyTorch và library versions.

### 18.2. Chọn cấu hình triển khai

Chọn dtype theo ràng buộc:
- Chất lượng không thấp hơn ngưỡng chấp nhận.
- Không có lỗi numerical không kiểm soát.
- Throughput/latency đạt mục tiêu.
- Peak memory phù hợp thiết bị.
- Calibration và subgroup performance không suy giảm ngoài giới hạn.
- Cấu hình có thể tái lập trên software stack triển khai.

Cấu hình nhanh nhất không nhất thiết là cấu hình tốt nhất nếu gây suy giảm trên nhóm dữ liệu quan trọng.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho rằng mọi 16-bit dtype giống nhau | Bỏ qua khác biệt exponent/precision | So FP16 và BF16 riêng |
| Gọi autocast là chuyển toàn bộ model sang half | Hiểu sai parameter/optimizer dtypes | Kiểm tra từng tensor dtype |
| Dùng FP16 mà không GradScaler khi gradient rất nhỏ | Underflow và mất update | Dùng dynamic loss scaling |
| Nghĩ GradScaler sửa mọi overflow | Forward activation vẫn có thể Inf | Kiểm tra logits/activations và thử BF16/FP32 |
| Clip gradients trước unscale | Ngưỡng clipping sai | Unscale trước khi clip |
| Dùng BF16 nhưng không đo quality | Rounding error có thể ảnh hưởng task | So với FP32 baseline |
| Dùng TF32 và nghĩ tensor đã giảm storage | Memory không giảm như kỳ vọng | Phân biệt compute precision và storage dtype |
| Ép mọi custom ops sang low precision | Numerical instability hoặc unsupported kernels | Cô lập operation nhạy trong FP32 |
| So throughput mà không warmup/synchronize | Timing không chính xác | Warmup và synchronize CUDA |
| Chỉ đo memory của model weights | Bỏ qua activation/optimizer states | Đo peak allocated/reserved |
| So batch size khác nhau mà không báo | Benchmark không công bằng | Báo batch, samples seen và updates |
| Bật FP8 bằng cast đơn giản | Thiếu scaling/calibration recipe | Dùng API được accelerator/framework hỗ trợ |
| Bỏ qua multi-GPU capability mismatch | Một rank lỗi hoặc chạy chậm | Kiểm tra từng device và software stack |

## 20. Bài tập tự luyện

**Bài 1 — Precision và range.** Vì sao BF16 có dynamic range gần FP32 nhưng precision thấp hơn FP16? Hãy nêu hệ quả có thể xảy ra khi training model nhạy với các cập nhật nhỏ.

**Bài 2 — Chọn dtype.** Một GPU hỗ trợ FP16 và BF16 Tensor Cores. Model thỉnh thoảng có activation rất lớn và FP16 xuất hiện Inf. Bạn sẽ thử cấu hình nào trước và cần đo những gì?

**Bài 3 — GradScaler.** Mô tả loss scaling, unscale và điều kiện GradScaler bỏ qua optimizer update. Vì sao scaler không sửa được forward overflow?

**Bài 4 — AMP và optimizer states.** Trong autocast training thông thường, vì sao không thể kết luận optimizer states đã giảm từ FP32 xuống FP16 chỉ vì forward dùng FP16?

**Bài 5 — TF32.** TF32 khác AMP FP16 ở storage dtype và phạm vi operation như thế nào? Khi nào nên benchmark TF32?

**Bài 6 — Numerical debugging.** FP16 training có loss Inf nhưng BF16 không gặp lỗi. Hãy đề xuất quy trình kiểm tra để xác định nguyên nhân và đánh giá BF16 có giữ chất lượng không.

**Bài 7 — Inference.** Một model chạy BF16 nhanh hơn nhưng NLL tăng và calibration xấu hơn. Hãy nêu các kiểm tra và lựa chọn có thể thử trước khi triển khai.

**Bài 8 — Thiết kế benchmark.** Bạn tối ưu Transformer trên GPU mới. Hãy lập benchmark FP32, TF32, FP16 và BF16; nêu cách cố định workload, đo throughput/memory, kiểm tra numerical stability, so task quality và chọn cấu hình cuối.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. BF16 có 8 exponent bits nên range gần FP32, nhưng chỉ có 7 fraction bits nên khoảng cách giữa các giá trị biểu diễn lớn hơn FP16. Các update nhỏ có thể bị rounding và mất tác động.
2. Thử BF16 autocast trước vì exponent range rộng hơn; vẫn so FP32 baseline và FP16+GradScaler. Đo Inf/NaN, loss, gradient norms, validation metric, memory và throughput.
3. Scale loss trước backward để gradient lớn hơn; unscale trước clipping/optimizer. Nếu gradients sau backward có Inf/NaN, scaler bỏ optimizer step và giảm scale. Forward overflow đã tạo Inf trước backward nên scaling gradient không khôi phục được.
4. Autocast chọn dtype theo operation nhưng model parameters thường vẫn FP32; optimizer giữ state theo parameters/implementation. Cần inspect state tensors thay vì suy ra từ autocast dtype.
5. TF32 thường giữ tensor storage FP32 nhưng dùng mantissa thấp hơn trong một số matmul/conv backend; AMP cho phép một số ops dùng FP16/BF16 và có thể giảm activation storage. Benchmark TF32 khi workload FP32 bị matmul/conv-bound trên GPU hỗ trợ.
6. Dùng cùng batch FP32 làm reference; inspect inputs/logits/loss/gradients; so range; thử BF16 và FP16+GradScaler; cô lập custom ops nhạy; đo metric trên validation, không chỉ xem hết Inf. Chỉ chọn BF16 nếu quality trong giới hạn.
7. So output drift, per-class/subgroup metrics, NLL/ECE/Brier, thử FP16 hoặc vùng nhạy FP32, temperature calibration trên validation nếu phù hợp; benchmark lại latency và memory.
8. Dùng cùng checkpoint initialization protocol, data order, batch, optimizer và schedule; warmup/synchronize benchmark; ghi hardware/software versions; đo samples/tokens per second, latency, peak memory, scaler events, loss/gradients, validation quality/calibration qua nhiều seeds; chọn trên validation rồi đánh giá test một lần.

</details>

## Ghi nhớ khi áp dụng

- FP32 là baseline hữu ích; FP16 có precision tương đối cao hơn BF16 nhưng exponent range hẹp hơn.
- BF16 có exponent range gần FP32, thường giảm rủi ro overflow/underflow và thường không cần GradScaler.
- Mixed precision dùng nhiều dtype theo operation; model parameters và optimizer states thường vẫn FP32 trong recipe autocast phổ biến.
- FP16 training thường dùng autocast kết hợp GradScaler; unscale trước gradient clipping.
- GradScaler xử lý gradient underflow/overflow trong backward, không sửa forward overflow.
- TF32 tăng tốc một số FP32 matmul/convolution trên phần cứng hỗ trợ nhưng không giảm storage dtype.
- FP8 cần scaling và recipe chuyên biệt theo accelerator/framework; không phải chỉ cast tensor sang float8.
- Giữ FP32 cho operation nhạy nếu cần và đo lại cả numerical quality lẫn performance.
- So sánh với FP32 baseline bằng task metrics, output drift, finite checks, memory và throughput.
- Benchmark phải warm up, synchronize GPU, dùng cùng workload và ghi rõ hardware/software versions.
