# Biên dịch đồ thị, hợp nhất phép toán và giảm overhead Python

## 1. Vì sao tối ưu overhead khi huấn luyện và suy luận?

Một mạng nơ-ron có thể tốn thời gian không chỉ vì số phép nhân cộng. Trong mỗi iteration, Python phải điều phối các operator, framework phải chuẩn bị kernel launches, GPU thực thi các kernels và dữ liệu phải đi qua các tầng memory. Với mô hình nhỏ hoặc nhiều phép toán ngắn, chi phí điều phối có thể chiếm phần đáng kể so với thời gian tính toán thực tế.

Ba kỹ thuật thường được dùng để giảm chi phí đó:

- **Biên dịch đồ thị (graph compilation):** ghi nhận các phép toán tensor thành graph và tạo mã thực thi tối ưu cho phần cứng.
- **Hợp nhất phép toán (operator fusion):** kết hợp nhiều phép toán liên tiếp thành ít kernel hơn, giảm launch overhead và số lần đọc/ghi intermediate tensors.
- **Giảm overhead Python:** giảm vòng lặp và lời gọi Python nhỏ, tránh đồng bộ CPU-GPU không cần thiết, xử lý theo batch và tối ưu input pipeline.

Trong PyTorch 2.x, torch.compile là giao diện phổ biến để biên dịch model hoặc function. Nó có thể tăng tốc nhiều workload, nhưng mức cải thiện phụ thuộc kiến trúc, shape, dtype, operator, phần cứng và thời gian compile ban đầu. Không phải model nào cũng nhanh hơn sau compile.

Trong chương **Tối ưu tài nguyên** của module **AI_DEEP_LEARNING**, bài học này giải thích biên dịch đồ thị, hợp nhất phép toán và giảm overhead Python. Module hướng đến thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Nguyên tắc:** Đo bottleneck trước, tối ưu phần đang giới hạn throughput, rồi benchmark lại trên workload đại diện. Compile và fusion không thay thế việc chọn batch size, data pipeline và kiến trúc phù hợp.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt eager execution với graph compilation.
- Mô tả vai trò của TorchDynamo, FX graph, AOTAutograd và TorchInductor ở mức khái niệm.
- Giải thích operator fusion và lợi ích về kernel launches/memory traffic.
- Nhận diện graph breaks, guards, recompilation và dynamic shapes.
- Dùng torch.compile với các chế độ phổ biến và biết khi nào cần kiểm tra tương thích.
- Giảm Python overhead bằng vectorization, batching và tránh host-device synchronization.
- Hiểu CUDA Graphs và điều kiện khiến capture không phù hợp.
- Dùng profiler để tìm CPU/GPU bottlenecks và kernel launch overhead.
- Benchmark eager/compiled công bằng, tách compile time khỏi steady-state runtime.
- Nhận diện trade-offs về compile time, memory, numerical behavior và portability.

## 2. Eager execution và graph execution

### 2.1. Eager execution

Trong eager mode, mỗi lời gọi operator PyTorch được thực thi khi Python đi qua dòng lệnh tương ứng. Ví dụ:

```python
import torch


def eager_block(x, weight, bias):
    x = x @ weight
    x = x + bias
    x = torch.relu(x)
    return x
```

Mỗi phép toán có thể tạo một kernel launch riêng trên GPU và có thể tạo intermediate tensor. Eager mode dễ debug, linh hoạt và thường có thời gian khởi động thấp; nhưng với nhiều phép toán nhỏ, Python dispatch và launch overhead có thể đáng kể.

### 2.2. Graph execution

Graph execution ghi nhận một chuỗi phép toán thành biểu diễn trung gian (intermediate representation, IR). Compiler có thể phân tích chuỗi này, tối ưu thứ tự, loại bỏ phép toán dư thừa, hợp nhất operations và sinh code cho backend.

Graph không nhất thiết bao phủ toàn bộ chương trình Python. Các phần không capture được có thể tạo graph break và quay lại eager execution.

### 2.3. So sánh

| Đặc điểm | Eager | Graph compilation |
| --- | --- | --- |
| Thực thi | Python gọi operator theo thứ tự | Capture graph rồi compile graph segments |
| Debug | Trực tiếp, dễ quan sát | Cần hiểu graph breaks/guards |
| Startup | Thường nhanh | Có compile/warmup cost |
| Tối ưu liên operator | Hạn chế hơn | Có thể fusion và codegen |
| Shape thay đổi | Linh hoạt | Có thể phát sinh guards/recompiles |
| Workload phù hợp | Debug, dynamic control flow, model nhỏ | Repeated tensor workloads, operator-heavy models |

Compile thường có lợi hơn khi cùng graph được chạy nhiều lần. Với tác vụ chỉ chạy một vài iteration hoặc input shapes liên tục thay đổi, compile overhead có thể lớn hơn phần thời gian tiết kiệm.

## 3. PyTorch 2.x compile pipeline

### 3.1. TorchDynamo: capture Python execution

TorchDynamo quan sát bytecode Python và capture các phép toán tensor thành graph khi có thể. Nó sử dụng guards để kiểm tra giả định về inputs, shapes, dtypes, object state hoặc control flow. Khi giả định thay đổi, graph có thể cần được compile lại.

### 3.2. FX graph: biểu diễn phép toán

Các phép toán được biểu diễn thành graph, thường theo dạng nodes và edges. Mỗi node mô tả operator/function/module; edges mô tả tensor values được truyền giữa các operations.

Graph giúp compiler phân tích các chuỗi operator mà eager mode thực thi riêng rẽ.

### 3.3. AOTAutograd

Trong training, cần cả forward và backward computations. AOTAutograd có thể capture/biến đổi các graph liên quan đến autograd để backend tối ưu cả hai phía. Điều này cho phép compiler nhìn thấy các chuỗi phép toán trong backward thay vì chỉ forward.

### 3.4. TorchInductor

TorchInductor là compiler backend mặc định thường dùng với torch.compile trên CPU/GPU trong các cấu hình PyTorch 2.x. Nó tối ưu graph và sinh code thực thi; trên NVIDIA GPU thường có thể sinh Triton kernels cho nhiều pattern.

### 3.5. Luồng tổng quát

```mermaid
flowchart TD
    A[Python model/function] --> B[TorchDynamo capture]
    B --> C[FX graph + guards]
    C --> D[AOTAutograd for training]
    D --> E[TorchInductor optimization/codegen]
    E --> F[CPU/GPU kernels]
    B -->|Graph break| G[Eager Python segment]
    G --> B
```

Đây là sơ đồ khái niệm. Chi tiết pipeline, backend và compiler passes có thể thay đổi theo phiên bản PyTorch và thiết bị.

## 4. Operator fusion

### 4.1. Vấn đề intermediate tensors

Giả sử một block thực hiện:

\[
y=\operatorname{ReLU}(xW+b).
\]

Trong eager mode, phép nhân ma trận, cộng bias và ReLU có thể được dispatch thành các operations riêng. Với những operations pointwise nhỏ, mỗi lần dispatch có thể tạo một kernel launch và intermediate tensor phải được ghi/đọc từ memory.

### 4.2. Fusion làm gì?

Operator fusion kết hợp một số operations thành một kernel hoặc một đoạn code được tối ưu chung. Khi pattern phù hợp, compiler có thể giảm số kernel launches; tránh ghi/đọc intermediate tensors không cần thiết; tái sử dụng dữ liệu trong registers hoặc shared/local memory; tối ưu layout, scheduling và vectorization; loại bỏ operations trung gian không cần thiết.

Ví dụ pointwise:

\[
z=\operatorname{ReLU}(a\odot x+b)
\]

có thể được thực hiện trong một fused kernel thay vì nhiều kernel riêng, tùy backend và pattern.

### 4.3. Fusion không phải lúc nào cũng có lợi

Kernel lớn hơn có thể làm tăng register pressure, giảm occupancy hoặc tạo code size lớn. Một phép fusion có thể không hiệu quả nếu operations có pattern truy cập memory không tương thích hoặc nếu kernel chuyên dụng riêng lẻ đã rất tối ưu.

Các GEMM/convolution lớn thường đã dùng thư viện kernel tối ưu; lợi ích chính của compiler có thể nằm ở operations bao quanh chúng thay vì thay thế mọi kernel chuyên dụng.

### 4.4. Compute-bound và memory-bound

- **Compute-bound:** thời gian chủ yếu bị giới hạn bởi năng lực tính toán. Fusion có thể giảm một phần overhead nhưng không nhất thiết tăng đáng kể FLOPs/second.
- **Memory-bound:** thời gian chủ yếu bị giới hạn bởi băng thông hoặc lượng dữ liệu đọc/ghi. Fusion có thể giảm intermediate memory traffic và hữu ích hơn.
- **Launch-bound:** kernel rất ngắn, CPU dispatch/kernel launch chiếm tỷ lệ lớn. Fusion có thể giảm số launches.

Không nên suy luận bottleneck chỉ từ số lượng operators. Dùng profiler và hardware metrics để xác định.

## 5. Dùng torch.compile

### 5.1. Compile model

Ví dụ cơ bản:

```python
import torch
import torch.nn as nn


class SmallMLP(nn.Module):
    def __init__(self, input_dim=256, hidden_dim=512, num_classes=10):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, num_classes),
        )

    def forward(self, x):
        return self.net(x)


model = SmallMLP().cuda()
compiled_model = torch.compile(model)

# The first calls may trigger tracing/compilation.
x = torch.randn(64, 256, device="cuda")
logits = compiled_model(x)
```

torch.compile trả về callable wrapper. Compile thường diễn ra lazy ở những lần gọi đầu tiên; không đánh giá tốc độ steady-state bằng cách tính cả compile time vào một iteration duy nhất.

### 5.2. Compile function hoặc training step

Có thể compile một function chứa tensor computations thay vì toàn bộ module. Chọn boundary có graph ổn định, ít side effects và ít Python control flow. Bắt đầu bằng model forward thường dễ kiểm soát hơn; compile training step cần xem xét optimizer, gradient scaler, logging và state mutations có được backend hỗ trợ hay không.

### 5.3. Các mode thường gặp

| Mode | Mục tiêu | Lưu ý |
| --- | --- | --- |
| default | Cân bằng compile effort và runtime | Điểm bắt đầu phù hợp |
| reduce-overhead | Giảm Python/launch overhead, có thể dùng CUDA Graphs | Có điều kiện capture và memory trade-offs |
| max-autotune | Tăng effort autotuning để tìm kernel nhanh | Compile/warmup có thể lâu hơn |

Mode availability và chi tiết triển khai phụ thuộc PyTorch version, backend và device. Hãy kiểm tra kết quả trên đúng môi trường triển khai.

### 5.4. Ví dụ reduce-overhead

```python
compiled_model = torch.compile(
    model,
    mode="reduce-overhead",
)
```

Mode này có thể hữu ích với workload launch-bound và shapes ổn định. Nó không bảo đảm tăng tốc cho mọi model; một số workload cần thêm memory hoặc không đáp ứng yêu cầu CUDA Graph capture.

### 5.5. fullgraph để phát hiện graph breaks

Trong lúc debug, có thể thử:

```python
strict_model = torch.compile(
    model,
    fullgraph=True,
)
```

fullgraph=True yêu cầu capture một graph liền mạch cho function được compile; nếu có graph break, compile sẽ báo lỗi thay vì âm thầm chia thành nhiều đoạn. Đây là công cụ chẩn đoán, không nhất thiết là cấu hình production.

## 6. Graph breaks, guards và recompilation

### 6.1. Graph break là gì?

Graph break xảy ra khi compiler không thể tiếp tục capture một đoạn Python/tensor code trong graph hiện tại. Phần đó được chạy eager, sau đó có thể capture tiếp đoạn sau. Một vài graph breaks không nhất thiết làm model sai, nhưng quá nhiều breaks có thể giảm cơ hội fusion và làm mất lợi ích compile.

### 6.2. Nguyên nhân thường gặp

- Python control flow phụ thuộc giá trị tensor.
- Gọi item(), chuyển tensor sang Python scalar hoặc đọc dữ liệu GPU về CPU.
- Các operator/custom extensions chưa được compiler hỗ trợ.
- Side effects hoặc mutation khó phân tích.
- Logging/printing trong vùng compile.
- Shape/dtype/device thay đổi thường xuyên.
- Dùng object Python hoặc data structures động trong tensor path.

### 6.3. Guards và recompilation

Compiler tạo guards để xác nhận các giả định lúc compile vẫn đúng. Ví dụ, graph có thể được tối ưu cho một input shape hoặc dtype cụ thể. Nếu inputs thay đổi, compiler có thể dùng graph khác hoặc compile lại.

Recompilation làm tăng latency và memory cache. Theo dõi số lần compile/recompile khi workload có nhiều sequence lengths hoặc batch sizes.

### 6.4. Dynamic shapes

Nếu input shapes thay đổi, có thể dùng dynamic=True để yêu cầu compiler xử lý dynamic dimensions trong những trường hợp được hỗ trợ:

```python
dynamic_model = torch.compile(
    model,
    dynamic=True,
)
```

Dynamic shapes có thể giảm recompilations nhưng đôi khi làm code kém chuyên biệt và runtime chậm hơn. Nếu chỉ một vài shapes phổ biến, bucketing/padding về một tập shapes hữu hạn có thể đơn giản và nhanh hơn.

### 6.5. Cách xử lý graph breaks

1. Xác định graph break bằng log/diagnostics của phiên bản PyTorch đang dùng.
2. Tách logging, metrics và Python bookkeeping ra khỏi compiled region.
3. Tránh item()/CPU transfers trong hot path nếu không cần.
4. Dùng tensor operations thay Python loops khi có thể vectorize.
5. Chuẩn hóa shapes hoặc dùng dynamic shapes có kiểm soát.
6. Giữ custom operations trong vùng compiler hỗ trợ hoặc cung cấp implementation phù hợp.
7. Đo lại số graph breaks và steady-state runtime.

Các biến môi trường/logging flags để chẩn đoán thay đổi theo phiên bản; xem tài liệu PyTorch tương ứng với môi trường thực tế.

## 7. Giảm Python overhead

### 7.1. Vectorization thay vòng lặp theo sample

Không nên gọi model riêng cho từng sample nếu có thể gom thành batch:

```python
# Avoid many small Python-dispatched calls.
outputs = [model(sample.unsqueeze(0)) for sample in samples]

# Prefer one batched call when shapes and semantics allow.
batch = torch.stack(samples, dim=0)
outputs = model(batch)
```

Batching giảm Python calls và có thể tận dụng GPU tốt hơn. Chỉ áp dụng khi các samples có thể ghép batch; sequence lengths khác nhau có thể cần padding, packing hoặc bucketing.

### 7.2. Tránh đồng bộ CPU-GPU trong hot loop

Các thao tác sau thường buộc CPU chờ kết quả từ GPU hoặc chuyển dữ liệu: item(), cpu()/numpy(), in trực tiếp tensor CUDA và đọc giá trị tensor để quyết định Python branch.

Ví dụ, gọi loss.item() mỗi iteration để log có thể tạo synchronization. Có thể cộng dồn detached scalar trên device và chỉ đọc theo chu kỳ logging, hoặc ghi metrics theo cách asynchronous phù hợp.

### 7.3. Giảm Python control flow trong tensor path

Vòng lặp Python ngắn quanh nhiều tensor operations có thể tạo nhiều dispatches. Khi có thể, dùng vectorized tensor operations, batched matrix multiplication, broadcasting, torch.vmap hoặc các primitives phù hợp. Không vectorize bằng mọi giá nếu làm tăng memory quá mức hoặc thay đổi semantics.

### 7.4. DataLoader và input pipeline

Nếu GPU chờ dữ liệu, compile model sẽ không giải quyết bottleneck chính. Các lựa chọn:

- Điều chỉnh num_workers theo CPU/storage.
- Dùng pin_memory=True khi host-to-device transfer phù hợp.
- Dùng persistent_workers=True nếu worker setup lặp lại đáng kể.
- Dùng prefetch_factor phù hợp với memory budget.
- Chuyển tensor bằng non_blocking=True khi điều kiện hỗ trợ.
- Decode/augment theo batch hoặc cache những preprocessing đắt tiền khi hợp lý.

Các thiết lập này phụ thuộc OS, storage, dataset và CPU cores. Đo data wait time thay vì chọn số workers theo công thức cố định.

### 7.5. Giảm overhead optimizer và logging

- Gọi optimizer.zero_grad(set_to_none=True) để tránh fill gradients bằng zero khi phù hợp.
- Chỉ log theo interval thay vì đồng bộ mọi step.
- Gom metric computations và giảm số lần chuyển tensor về CPU.
- Tránh tạo object Python lớn hoặc serialize dữ liệu trong hot loop.
- Dùng inference_mode() cho inference khi không cần autograd.

## 8. CUDA Graphs và giảm kernel launch overhead

### 8.1. CUDA Graph là gì?

CUDA Graphs ghi lại chuỗi công việc CUDA và replay graph đó, giúp giảm chi phí CPU phải launch từng kernel trong mỗi iteration. Đây là kỹ thuật có ích khi workload lặp lại, kernel launches ngắn và CPU launch overhead chiếm tỷ lệ lớn.

### 8.2. Điều kiện và giới hạn

CUDA Graph capture thường yêu cầu shapes và execution path ổn định trong vùng capture; memory addresses/buffers được quản lý ổn định; không có các thao tác host-side không tương thích trong capture; warmup và allocation được thực hiện theo đúng quy trình.

Dynamic shapes, data-dependent Python branches, allocations hoặc operations không capture được có thể ngăn việc dùng CUDA Graphs.

### 8.3. Liên hệ với torch.compile

Mode reduce-overhead có thể sử dụng CUDA Graphs để giảm Python/launch overhead trong các trường hợp phù hợp. Đây là một lựa chọn compiler mode, không có nghĩa mọi model compile theo mode này đều được capture toàn bộ.

### 8.4. CUDA Graph không thay thế fusion

CUDA Graphs giảm CPU launch overhead bằng cách replay chuỗi launches. Operator fusion giảm số kernels và có thể giảm intermediate memory traffic. Hai kỹ thuật tác động ở các lớp khác nhau và có thể bổ trợ nhau.

## 9. Profiling để tìm bottleneck

### 9.1. Không tối ưu theo cảm giác

Trước khi sửa code, đo CPU time trong Python/operator dispatch; GPU kernel time và kernel launch gaps; DataLoader wait time; host-to-device/device-to-host transfer; peak memory và allocation patterns; GPU utilization, memory bandwidth và compute utilization.

### 9.2. PyTorch Profiler

Ví dụ ghi trace cho một đoạn workload:

```python
import torch
from torch.profiler import profile, ProfilerActivity


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
activities = [ProfilerActivity.CPU]
if device.type == "cuda":
    activities.append(ProfilerActivity.CUDA)

with profile(
    activities=activities,
    record_shapes=True,
    profile_memory=True,
    with_stack=True,
) as prof:
    for step, batch in enumerate(train_loader):
        if step == 10:
            break
        inputs, labels = batch
        inputs = inputs.to(device, non_blocking=(device.type == "cuda"))
        labels = labels.to(device, non_blocking=(device.type == "cuda"))
        optimizer.zero_grad(set_to_none=True)
        loss = criterion(model(inputs), labels)
        loss.backward()
        optimizer.step()

sort_key = (
    "self_cuda_time_total"
    if device.type == "cuda"
    else "self_cpu_time_total"
)
print(prof.key_averages().table(sort_by=sort_key, row_limit=20))
```

Profiler có overhead; dùng một khoảng ngắn đại diện và không lấy số profiler làm benchmark production. Ví dụ tự chọn CPU/CUDA activities, device transfer và sort key theo thiết bị.

### 9.3. Đọc trace

- Nhiều kernels rất ngắn liên tiếp: có thể launch-bound/fusion opportunity.
- GPU idle giữa các kernels: Python hoặc input pipeline có thể là bottleneck.
- H2D copies chiếm nhiều thời gian: kiểm tra pinning, batch transfer và preprocessing.
- Một kernel chiếm phần lớn runtime: cần tối ưu kernel/model operation đó.
- Recompile hoặc graph breaks lặp lại: shapes/control flow chưa ổn định.

### 9.4. Benchmark compile đúng cách

Tách ít nhất ba con số: compile/startup time; steady-state latency sau warmup; end-to-end throughput gồm DataLoader, transfer, forward/backward và optimizer.

Không chỉ benchmark model forward nếu production bottleneck nằm ở preprocessing hoặc data loading.

## 10. PyTorch: benchmark eager và compiled

### 10.1. Benchmark GPU bằng CUDA events

```python
import torch


@torch.inference_mode()
def benchmark_cuda(fn, inputs, warmup=20, iterations=100):
    for _ in range(warmup):
        fn(inputs)
    torch.cuda.synchronize()

    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)

    start.record()
    for _ in range(iterations):
        fn(inputs)
    end.record()
    torch.cuda.synchronize()

    return start.elapsed_time(end) / iterations


model.eval()
eager_fn = model
compiled_fn = torch.compile(model)

x = torch.randn(128, 256, device="cuda")

# First compiled call includes compilation and must not be
# interpreted as steady-state latency.
_ = compiled_fn(x)
torch.cuda.synchronize()

eager_ms = benchmark_cuda(eager_fn, x)
compiled_ms = benchmark_cuda(compiled_fn, x)

print("eager ms:", eager_ms)
print("compiled ms:", compiled_ms)
print("speedup:", eager_ms / compiled_ms)
```

Benchmark trên đo model inference trên một input shape cố định. Với training, cần benchmark forward + loss + backward + optimizer step. Chạy nhiều repetitions và báo median/percentiles khi latency biến động.

### 10.2. Kiểm tra tính đúng trước khi so tốc độ

```python
with torch.inference_mode():
    eager_output = eager_fn(x)
    compiled_output = compiled_fn(x)

torch.testing.assert_close(
    eager_output,
    compiled_output,
    rtol=1e-3,
    atol=1e-4,
)
```

Tolerance cần phù hợp dtype, model và yêu cầu ứng dụng. Compiler có thể thay đổi thứ tự phép toán/floating-point rounding; không nên đòi bitwise equality nếu không có bảo đảm.

### 10.3. Benchmark CPU

Với CPU, có thể dùng time.perf_counter() sau warmup, lặp đủ nhiều lần và kiểm soát thread count. Không dùng torch.cuda.synchronize() trong benchmark CPU-only. Tránh so một lần chạy ngắn vì scheduler, cache và background processes có thể làm số đo nhiễu.

## 11. Shape specialization và bucketing

### 11.1. Vì sao shape quan trọng?

Compiler có thể chuyên biệt code theo shapes để tối ưu memory layout, tiling và kernel launch configuration. Nếu mỗi batch có sequence length hoặc image size khác nhau, graph có thể tạo guards và recompilation.

### 11.2. Bucketing

Với text/audio/time-series variable lengths, gom samples có độ dài gần nhau thành buckets. Padding về một số shape chuẩn giúp giảm padding waste và giảm số graph variants.

### 11.3. Dynamic shapes

Dynamic shapes giảm nhu cầu compile lại khi dimensions thay đổi, nhưng compiler phải tạo code tổng quát hơn. Fixed shapes có thể chuyên biệt và nhanh nhưng cần nhiều variants; bucketing cân bằng số variants và padding; dynamic shapes linh hoạt hơn nhưng có thể kém chuyên biệt.

Chọn dựa trên phân phối shapes thực tế và compile cache behavior.

## 12. Custom operations và compiler compatibility

### 12.1. Operator chưa được hỗ trợ

Custom C++/CUDA extensions, Python functions hoặc operations ngoài graph capture có thể gây graph break. Kiểm tra compiler logs để biết đoạn nào không được capture.

### 12.2. Giữ boundary hợp lý

Nếu một preprocessing step khó compile nhưng chỉ chạy một lần mỗi sample, có thể để ngoài compiled model. Nếu một đoạn tensor computation lặp lại hàng nghìn lần trong hot path, cân nhắc viết custom operator hoặc thay bằng operator được hỗ trợ.

### 12.3. Custom Triton/CUDA kernel

Custom kernel có thể giúp với operation đặc thù chưa được compiler tối ưu tốt. Tuy nhiên, chi phí phát triển, kiểm thử correctness, hỗ trợ dtype/device và bảo trì có thể cao. Trước khi viết kernel, hãy xác nhận bằng profiler rằng operation đó thật sự là bottleneck.

## 13. Đánh đổi và giới hạn

| Kỹ thuật | Lợi ích chính | Chi phí/rủi ro |
| --- | --- | --- |
| torch.compile | Fusion/codegen và tối ưu graph | Compile time, graph breaks, recompiles |
| Operator fusion | Ít launches, giảm intermediate memory traffic | Register pressure, occupancy, numerical differences |
| Vectorization | Giảm Python dispatch, tăng batch utilization | Có thể tăng peak memory |
| DataLoader tuning | Giảm GPU idle do chờ dữ liệu | CPU/RAM/storage contention |
| CUDA Graphs | Giảm CPU launch overhead | Capture constraints, static buffers, memory |
| Shape bucketing | Giảm padding/recompiles | Batch construction phức tạp, bucket imbalance |
| Custom kernels | Tối ưu pattern đặc thù | Chi phí phát triển và portability |

### 13.1. Compile time có thể không được hoàn vốn

Nếu model chỉ chạy một lần hoặc mỗi shape chỉ xuất hiện một lần, compile time có thể lớn hơn tổng runtime tiết kiệm. Đánh giá theo số lần gọi dự kiến và cache reuse.

### 13.2. Memory trade-offs

Compiler caches, compiled variants, temporary buffers và CUDA Graph memory pools có thể làm memory usage tăng. Đo peak memory sau warmup và với số shapes đại diện.

### 13.3. Numerical behavior

Fusion có thể thay đổi thứ tự cộng, precision hoặc rounding. Với mixed precision, kiểm tra loss/gradient stability, NaN/Inf và metric validation. Chọn tolerance dựa trên yêu cầu thực tế.

### 13.4. Portability

Backend, GPU architecture, driver, CUDA/PyTorch version có thể ảnh hưởng compile results. Ghi rõ môi trường và benchmark lại trên phần cứng deployment.

## 14. Quy trình tối ưu thực tế

1. **Thiết lập baseline:** lưu model/data/config, correctness tests, latency, throughput và peak memory.
2. **Profile:** xác định CPU dispatch, GPU kernels, memory traffic hay input pipeline là bottleneck.
3. **Thử compile:** bắt đầu với torch.compile(model) trên shapes đại diện.
4. **Kiểm tra graph:** xem graph breaks, recompiles và guards; thử fullgraph=True như một chẩn đoán khi phù hợp.
5. **Thử mode:** so default, reduce-overhead hoặc max-autotune nếu workload có lý do.
6. **Giảm Python overhead:** vectorize, batch calls, giảm item()/CPU sync và tối ưu DataLoader.
7. **Xem xét shape strategy:** bucketing hoặc dynamic shapes nếu input dimensions thay đổi.
8. **Benchmark lại:** tách compile time, steady-state latency và end-to-end throughput.
9. **Kiểm tra correctness:** so outputs/loss/gradients trong tolerance và đánh giá validation.
10. **Ghi quyết định:** chỉ giữ tối ưu có lợi trên workload và môi trường deployment thực tế.

## 15. Ví dụ theo modality

### 15.1. Ảnh

CNN có nhiều pointwise activations/normalization có thể hưởng lợi từ fusion. Image size cố định giúp compile specialize; multi-resolution training có thể tạo nhiều variants. Data augmentation CPU có thể là bottleneck, vì vậy profile input pipeline trước khi chỉ compile backbone.

### 15.2. Âm thanh

Spectrogram pipelines có thể gồm nhiều tensor transforms nhỏ. Có thể vectorize theo batch và compile tensor portions có shapes ổn định. Variable-duration audio có thể dùng length buckets; tránh CPU-GPU sync khi đọc duration hoặc decode metadata trong hot loop.

### 15.3. Văn bản

Sequence lengths thay đổi tạo nhiều shapes. Bucketing theo token length giúp giảm padding và graph variants. Attention/MLP blocks có thể hưởng lợi từ fused kernels; tuy nhiên, compile behavior phụ thuộc attention implementation và PyTorch/backend version.

### 15.4. Chuỗi thời gian

Sliding-window feature extraction có thể có nhiều Python loops. Vectorize window construction khi memory cho phép; compile temporal model với shape buckets theo sequence length. Với streaming inference, latency của một request có thể quan trọng hơn throughput batch lớn.

### 15.5. Đồ thị

Graph mini-batches có số nodes/edges thay đổi mạnh, dễ tạo dynamic shapes và ragged operations. Bucket theo graph size hoặc node/edge count có thể giảm recompiles; profile message passing và scatter/gather để xác định bottleneck. Không pad graph quá nhiều nếu làm lãng phí memory.

## 16. Bài tập tự kiểm tra

Các con số dưới đây là tình huống luyện tập, không phải kết quả benchmark.

### Bài 1 — Launch overhead

Một model gồm nhiều phép toán pointwise nhỏ. GPU kernels chạy nhanh nhưng CPU dispatch chiếm tỷ lệ lớn. Nêu hai kỹ thuật có thể thử và cách xác nhận bottleneck.

### Bài 2 — Operator fusion

Vì sao hợp nhất multiply, bias add và activation có thể giảm memory traffic? Nêu một trường hợp fusion có thể không cải thiện hiệu năng.

### Bài 3 — Compile time

Một function chạy 5 lần, compile tốn 2 giây và mỗi lần eager mất 20 ms, compiled mất 8 ms. Tổng thời gian eager và compiled (bỏ qua các overhead khác) là bao nhiêu? Compile có lợi trong workload này không?

### Bài 4 — Graph breaks

Một model gọi item() trên CUDA tensor trong forward để chọn Python branch. Vì sao đây có thể gây graph break hoặc synchronization? Nêu cách thiết kế lại.

### Bài 5 — Dynamic shapes

Một language model nhận sequence lengths từ 32 đến 2.048 tokens. So sánh fixed-shape, bucketing và dynamic-shape strategies.

### Bài 6 — CUDA Graphs

Vì sao CUDA Graphs hữu ích với workload launch-bound nhưng khó áp dụng cho input shapes và control flow thay đổi liên tục?

### Bài 7 — Benchmark

Một benchmark đo lần gọi compiled đầu tiên rồi kết luận compiled chậm hơn eager. Sai ở đâu? Cần tách những thời gian nào?

### Bài 8 — Chọn tối ưu

Profiler cho thấy GPU utilization thấp và DataLoader wait chiếm 60% iteration time. Có nên ưu tiên compile model không? Hãy đề xuất thứ tự xử lý.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Thử torch.compile để fusion/codegen và vectorize/batch calls để giảm Python dispatch. Dùng PyTorch Profiler xem CPU operator time, GPU kernel gaps và số launches.

**Bài 2.** Intermediate tensors có thể không cần ghi ra global memory rồi đọc lại; một fused kernel có thể giữ values trong registers. Fusion có thể không có lợi nếu làm tăng register pressure/giảm occupancy hoặc kernel riêng đã được tối ưu tốt.

**Bài 3.** Eager: \(5\times20=100\) ms. Compiled: \(2.000+5\times8=2.040\) ms. Với chỉ 5 calls, compile không hoàn vốn. Nếu function được gọi nhiều lần hơn và cache được tái sử dụng, kết luận có thể khác.

**Bài 4.** item() phải lấy scalar từ device về host, có thể buộc synchronization và đưa giá trị vào Python control flow mà graph không capture liền mạch. Có thể dùng tensor control flow/operations phù hợp hoặc đưa decision ra ngoài compiled region nếu semantics cho phép.

**Bài 5.** Fixed shapes chuyên biệt tốt nhưng nhiều lengths có thể tạo nhiều graph variants hoặc padding lãng phí. Bucketing gom lengths gần nhau để cân bằng padding và số variants. Dynamic shapes linh hoạt nhưng code có thể ít chuyên biệt hơn; benchmark trên phân phối length thực tế.

**Bài 6.** CUDA Graph replay giảm CPU launch overhead cho chuỗi công việc lặp lại với buffers/shapes ổn định. Dynamic allocations, shapes hoặc branches có thể không đáp ứng capture constraints và làm graph không thể replay như mong muốn.

**Bài 7.** Lần gọi đầu có tracing/compilation/warmup, không đại diện steady-state. Đo compile/startup time riêng, warmup, rồi đo steady-state latency và end-to-end throughput.

**Bài 8.** Chưa nên ưu tiên compile backbone. Trước tiên profile và cải thiện DataLoader/decode/augmentation/transfer vì GPU đang chờ dữ liệu phần lớn thời gian; sau đó benchmark lại rồi mới tối ưu model compute/launch overhead.

## 17. Checklist biên dịch và tối ưu overhead

### Đo trước

- [ ] Lưu baseline correctness, latency, throughput và peak memory.
- [ ] Profile CPU, GPU, data wait, transfers và kernel launches.
- [ ] Xác định workload compute-bound, memory-bound hay launch-bound.

### Compile và fusion

- [ ] Thử torch.compile trên model/function có tensor path ổn định.
- [ ] Tách compile time khỏi steady-state benchmark.
- [ ] Kiểm tra graph breaks, guards và recompilations.
- [ ] Chọn mode theo workload, device và PyTorch version.
- [ ] Kiểm tra output/loss/gradient trong tolerance phù hợp.

### Giảm Python overhead

- [ ] Vectorize hoặc batch calls khi semantics cho phép.
- [ ] Tránh item(), cpu(), numpy() và print CUDA tensors trong hot loop.
- [ ] Đưa logging/metrics ra khỏi compiled region khi phù hợp.
- [ ] Tối ưu DataLoader, pinning, prefetch và non-blocking transfers bằng đo đạc.

### Shapes và CUDA Graphs

- [ ] Đo phân phối input shapes và số graph variants.
- [ ] Thử bucketing hoặc dynamic shapes.
- [ ] Dùng CUDA Graph/reduce-overhead khi workload lặp lại và capture phù hợp.
- [ ] Theo dõi memory pools, compile cache và peak memory.

### Xác nhận

- [ ] Benchmark cùng inputs, dtype, device, batch size và warmup.
- [ ] Báo compile/startup, steady-state latency và end-to-end throughput riêng.
- [ ] Đánh giá nhiều repetitions và workload đại diện.
- [ ] Giữ tối ưu chỉ khi có lợi ích đo được trong deployment constraints.

**Ghi nhớ:** Graph compilation cho compiler cơ hội tối ưu chuỗi tensor operations; operator fusion có thể giảm kernel launches và intermediate memory traffic; vectorization và giảm host-device synchronization làm Python ít cản trở GPU hơn. Nhưng compile time, graph breaks, dynamic shapes, memory và batch-dependent behavior đều có thể giới hạn lợi ích. Hãy profile trước, compile có kiểm soát, benchmark sau warmup và đánh giá cả correctness lẫn end-to-end throughput trên workload thực tế.
