# Tối ưu truyền dữ liệu giữa host và device

Trong module **AI_DEEP_LEARNING**, hiệu năng huấn luyện và suy luận phụ thuộc không chỉ vào tốc độ tính toán của GPU mà còn vào tốc độ đưa dữ liệu tới GPU. Một pipeline có thể dùng GPU mạnh nhưng vẫn chạy chậm nếu CPU đọc ảnh, giải mã audio, tokenize văn bản hoặc tạo batch không kịp. Ngược lại, tối ưu đường truyền có thể tăng throughput mà không cần thay đổi kiến trúc mạng nơ-ron.

**Host** thường là bộ nhớ và bộ xử lý phía CPU; **device** trong bài học chủ yếu là GPU. Truyền host-to-device (H2D) đưa tensor từ RAM sang bộ nhớ GPU; device-to-host (D2H) đưa kết quả từ GPU về RAM. Tối ưu đường truyền gồm giảm lượng byte cần chuyển, giảm số lần copy nhỏ, dùng pinned memory khi phù hợp, tận dụng truyền bất đồng bộ, chồng lấp copy với compute và giữ pipeline dữ liệu luôn có batch sẵn sàng.

Bài học thuộc chương **Tối ưu tài nguyên** trình bày đường đi dữ liệu từ storage tới CPU, host memory và GPU; phân tích latency, bandwidth, PCIe/NVLink, pageable/pinned memory, DMA, non-blocking transfer, CUDA streams/events và synchronization; hướng dẫn tối ưu DataLoader, batching, prefetch, dtype/layout, D2H logging và multi-GPU transfer. Các ví dụ PyTorch minh họa pinned DataLoader, H2D transfer, stream prefetcher, đo transfer time và xử lý output. Bài cũng nhấn mạnh phải đo end-to-end throughput và kiểm tra tính đúng đắn sau mọi thay đổi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả đường đi dữ liệu từ storage tới GPU.
2. Phân biệt host, device, H2D và D2H transfers.
3. Giải thích latency, bandwidth và transfer overhead.
4. Phân biệt pageable memory với pinned/page-locked memory.
5. Giải thích vai trò DMA và copy engines.
6. Sử dụng pin_memory trong DataLoader đúng cách.
7. Giải thích ý nghĩa và giới hạn của non_blocking transfer.
8. Phân biệt asynchronous API call với overlap thực sự.
9. Dùng CUDA streams và events để phối hợp copy/compute.
10. Xây dựng prefetcher và quản lý tensor lifetime bằng record_stream.
11. Giảm chi phí từ nhiều tensor nhỏ và batch transfers.
12. Tối ưu dtype, tensor layout và preprocessing placement.
13. Nhận diện D2H synchronization do item hoặc cpu conversion.
14. Điều chỉnh DataLoader workers, prefetch factor và persistent workers.
15. Đo H2D/D2H latency và end-to-end throughput đúng cách.
16. Phân tích bottleneck storage, CPU preprocessing và GPU starvation.
17. Đánh giá pinned memory và host-memory pressure.
18. Hiểu các lựa chọn zero-copy, unified memory và peer-to-peer transfer.
19. Áp dụng các nguyên tắc trong distributed training.
20. Thiết kế benchmark có kiểm soát và kiểm tra tính đúng đắn.

## 2. Đường đi dữ liệu trong deep learning

Một batch thường đi qua nhiều bước:

```mermaid
flowchart LR
    A["Storage / Dataset"] --> B["CPU read and decode"]
    B --> C["Host RAM"]
    C --> D["Pinned host buffer"]
    D --> E["H2D copy / DMA"]
    E --> F["GPU memory"]
    F --> G["Forward / Backward"]
    G --> H["GPU outputs"]
    H --> I["D2H copy"]
    I --> J["CPU metrics / logging"]
```

Không phải pipeline nào cũng cần tất cả bước. Dữ liệu có thể được cache trong RAM, giải mã trực tiếp trong worker, hoặc tạo ngay trên GPU. Nhưng nếu một bước chậm hơn các bước khác, nó có thể giới hạn throughput toàn hệ thống.

### 2.1. Host và device

- **Host:** CPU, system RAM và các tác vụ như đọc file, decode, tokenize, augmentation.
- **Device:** GPU và device memory, nơi thường chạy tensor operations.
- **H2D:** host-to-device copy.
- **D2H:** device-to-host copy.
- **P2P:** peer-to-peer transfer giữa các GPU/device có hỗ trợ.

Tensor PyTorch nằm trên CPU và GPU là các allocations khác nhau. Gọi phương thức chuyển device thường tạo một bản sao trên device; không nên giả định hai tensor dùng chung vùng nhớ.

### 2.2. Pipeline bị giới hạn bởi bước chậm nhất

Nếu CPU cần 20 ms để tạo batch, H2D cần 5 ms và GPU compute cần 12 ms, pipeline tuần tự mất khoảng 37 ms mỗi batch. Nếu có thể overlap hợp lệ, steady-state time có thể tiến gần bước lớn nhất, nhưng còn phụ thuộc resource contention và synchronization.

### 2.3. Transfer không chỉ là copy

Thời gian thực tế có thể gồm:
- Đọc từ storage.
- Giải mã và preprocessing.
- Cấp phát host/device buffers.
- Chuyển dữ liệu qua interconnect.
- Chờ stream/event.
- Chuyển đổi dtype hoặc layout.
- Synchronization khi CPU cần kết quả.

Cần phân biệt thời gian copy thuần với thời gian pipeline end-to-end.

## 3. Latency và bandwidth

Transfer time có thể xấp xỉ bằng:

\[
T_{transfer}\approx L+\frac{N_{bytes}}{B_{effective}},
\]

trong đó L là latency/overhead khởi tạo, N_bytes là số byte cần chuyển và B_effective là bandwidth hiệu dụng.

Đây là mô hình đơn giản. Thời gian thật còn phụ thuộc topology, contention, memory registration, copy engines và số transfers.

### 3.1. Latency-dominated transfers

Nhiều tensor nhỏ có thể tốn thời gian vì mỗi lần copy có overhead riêng. Tổng dung lượng không lớn nhưng hàng nghìn lần copy có thể chậm.

### 3.2. Bandwidth-dominated transfers

Một tensor lớn có thể chiếm phần lớn thời gian do cần chuyển nhiều byte. Giảm dtype hoặc nén/pack dữ liệu có thể hữu ích nếu chi phí encode/decode nhỏ hơn thời gian tiết kiệm.

### 3.3. Batching và coalescing

Thay vì chuyển nhiều tensor nhỏ riêng lẻ, có thể gom chúng thành một batch hoặc packed buffer. Việc gom cần giữ mapping, offsets và alignment chính xác.

### 3.4. Effective bandwidth

\[
B_{effective}=\frac{N_{bytes}}{T_{transfer}}.
\]

Khi báo cáo, ghi rõ byte count, hướng copy, memory type, warmup, device, interconnect và có tính allocation/synchronization hay không. Không so sánh hai con số bandwidth nếu protocol đo khác nhau.

## 4. PCIe, NVLink và topology

GPU có thể kết nối host qua PCIe hoặc qua các interconnect khác tùy hệ thống. Một số hệ thống multi-GPU dùng NVLink/NVSwitch cho giao tiếp GPU-to-GPU; điều đó không có nghĩa mọi H2D transfer đều đi qua NVLink.

### 4.1. PCIe

PCIe cung cấp đường truyền giữa host và device. Thế hệ, số lanes, chipset, root complex và chia sẻ băng thông với thiết bị khác ảnh hưởng throughput.

### 4.2. NVLink

NVLink có thể cung cấp bandwidth cao cho GPU-to-GPU hoặc host connectivity trong một số nền tảng. Phải kiểm tra topology thực tế; không suy ra từ tên GPU.

### 4.3. NUMA locality

Trên máy nhiều CPU sockets, RAM được gắn với NUMA nodes. Nếu worker CPU chạy ở socket xa GPU, đường truy cập host memory có thể đi qua inter-socket fabric và giảm hiệu năng. CPU affinity và memory placement có thể quan trọng.

### 4.4. Đo topology thực tế

Ghi model GPU, driver/runtime, PCIe/NVLink topology, NUMA placement và process affinity. Benchmark trên một máy không tự đại diện cho cluster khác.

## 5. Pageable memory và pinned memory

### 5.1. Pageable host memory

RAM thông thường do hệ điều hành quản lý paging. CUDA runtime có thể cần staging/copy trung gian để truyền dữ liệu an toàn sang device.

### 5.2. Pinned/page-locked memory

Pinned memory là vùng host RAM được page-lock để địa chỉ vật lý không bị di chuyển/evict theo cách làm hỏng DMA transfer. CUDA có thể dùng vùng này để truyền bất đồng bộ hiệu quả hơn.

### 5.3. Ưu điểm

- Hỗ trợ H2D/D2H asynchronous transfer hiệu quả hơn.
- Giảm nhu cầu staging trong một số đường truyền.
- Có thể giúp overlap copy với compute khi dùng streams đúng cách.

### 5.4. Chi phí và giới hạn

Pinned memory khó pageable/reclaim hơn và tiêu thụ tài nguyên hệ thống. Pin quá nhiều RAM có thể làm hệ điều hành thiếu bộ nhớ linh hoạt, ảnh hưởng các process khác. Allocation/pinning cũng có chi phí; không nên pin/unpin từng tensor nhỏ trong vòng lặp training.

### 5.5. Dùng có chọn lọc

DataLoader với pin_memory bật là điểm bắt đầu thường dùng khi batch được tạo trên CPU rồi chuyển sang CUDA. Theo dõi RAM pinned và throughput để xác nhận lợi ích.

## 6. DMA và copy engines

Direct Memory Access (DMA) cho phép thiết bị copy dữ liệu mà không cần CPU tự thực hiện từng byte. CPU vẫn điều phối công việc, nhưng copy engine xử lý transfer.

### 6.1. Asynchronous copy

Khi điều kiện phù hợp, CPU có thể enqueue copy rồi tiếp tục công việc khác trong lúc DMA diễn ra. Pinned host memory thường là điều kiện quan trọng cho asynchronous host-device transfers hiệu quả.

### 6.2. Copy engines và compute

Một GPU có thể có copy engines cho H2D/D2H và engines cho compute. Khả năng overlap phụ thuộc hardware, stream dependencies và loại operation. Copy và compute vẫn có thể tranh chấp memory bandwidth.

### 6.3. Không mặc định overlap

Một lời gọi asynchronous chỉ enqueue công việc. Nếu CPU gọi synchronization ngay sau đó, lợi ích overlap biến mất. Nếu mọi operation nằm trong cùng dependency chain, copy vẫn có thể chạy tuần tự với compute.

## 7. Non-blocking transfer trong PyTorch

Ví dụ cơ bản:

```python
import torch

device = torch.device("cuda")
host_batch = torch.randn(64, 3, 224, 224)
device_batch = host_batch.to(
    device,
    non_blocking=True,
)
```

Non-blocking yêu cầu PyTorch thực hiện transfer theo cách không chặn host thread nếu backend và memory conditions cho phép. Với pinned host memory, H2D transfer thường có thể được enqueue bất đồng bộ. Với pageable memory, runtime có thể cần staging và hành vi async/overlap bị hạn chế.

### 7.1. Host return không có nghĩa copy đã xong

Sau lời gọi chuyển tensor với non_blocking, CPU có thể tiếp tục trước khi GPU hoàn thành copy. Không đọc/ghi vùng host source hoặc sử dụng destination trên stream không có dependency phù hợp trước khi transfer hoàn tất.

### 7.2. Non-blocking không tự tạo overlap

Để copy batch kế tiếp chồng lấp với compute batch hiện tại, cần:
- Host buffers sẵn sàng.
- Copy được enqueue trên stream phù hợp.
- Compute không phụ thuộc copy kế tiếp.
- Dependency event/wait đúng.
- Hardware hỗ trợ overlap.
- Không có synchronization sớm làm serialize pipeline.

### 7.3. Khi nào dùng?

Khi batch CPU đã sẵn sàng và cần chuyển sang GPU, có thể dùng tensor.to(device, non_blocking=True) kết hợp pinned DataLoader. Đo thực tế trên workload thay vì mặc định luôn nhanh hơn.

## 8. DataLoader và pinned batches

Một DataLoader có thể pin batch tự động:

```python
from torch.utils.data import DataLoader

loader = DataLoader(
    dataset,
    batch_size=128,
    shuffle=True,
    num_workers=4,
    pin_memory=True,
    persistent_workers=True,
    prefetch_factor=2,
)
```

Sau đó:

```python
for inputs, targets in loader:
    inputs = inputs.to("cuda", non_blocking=True)
    targets = targets.to("cuda", non_blocking=True)

    logits = model(inputs)
    loss = loss_fn(logits, targets)
```

### 8.1. Ý nghĩa các tham số

- num_workers: số process đọc và chuẩn bị batches.
- pin_memory: pin các tensors trong batch host.
- persistent_workers: giữ workers sống giữa epochs.
- prefetch_factor: số batches được chuẩn bị trước trên mỗi worker khi workers hoạt động.

### 8.2. Tuning workers

Tăng workers có thể cải thiện decode/augmentation đến khi CPU, RAM hoặc storage bão hòa. Quá nhiều workers tạo contention, context switching và pinned-memory pressure.

### 8.3. Custom batch types

Với custom batch object, DataLoader chỉ pin đúng nếu object hỗ trợ cơ chế pin memory phù hợp, ví dụ method pin_memory trên custom class. Kiểm tra batch tensors thực sự pinned thay vì chỉ nhìn config.

### 8.4. Kiểm tra

```python
for inputs, targets in loader:
    print(inputs.is_pinned(), targets.is_pinned())
    break
```

Đoạn kiểm tra chỉ dùng để debug; không in trong training loop vì logging có thể làm chậm pipeline.

## 9. Tối ưu lượng dữ liệu cần chuyển

Giảm byte thường hiệu quả hơn cố tăng interconnect bandwidth.

Các hướng:
- Giữ ảnh ở uint8 trong host memory rồi chuyển và normalize trên GPU.
- Dùng dtype phù hợp cho inputs.
- Loại bỏ fields không cần thiết.
- Crop/resize theo protocol trước khi transfer nếu CPU pipeline đủ nhanh.
- Pack nhiều tensors nhỏ.
- Tránh copy thừa do layout conversion.
- Chỉ D2H những kết quả cần thiết.

### 9.1. Chuyển ảnh uint8

Ảnh RGB 224×224 ở uint8 cần ít byte hơn tensor float32 cùng shape. Có thể H2D trước rồi cast/normalize trên GPU:

```python
images = images_cpu.to(
    "cuda",
    non_blocking=True,
)
images = images.float().div_(255.0)
```

Cách này giảm H2D payload so với chuyển float32, nhưng cast trên GPU tốn compute/bandwidth device. Kiểm tra normalization, range và numerical behavior.

### 9.2. Chuyển đổi trên CPU hay GPU?

- CPU conversion: tăng CPU work và có thể tăng payload.
- GPU conversion: giảm H2D bytes nhưng tiêu tốn GPU operations.
- Compressed representation: giảm bytes nhưng cần decode.

Chọn theo bottleneck thực tế. Không chuyển đổi dtype chỉ vì tên dtype nhỏ hơn; cần đo tổng pipeline và chất lượng.

### 9.3. Labels và metadata

Labels integer thường nên giữ dạng integer phù hợp loss (ví dụ class indices dùng long). Không cần chuyển label sang float nếu operation không yêu cầu.

## 10. Tensor layout, contiguity và memory format

Một tensor có thể có strides khiến dữ liệu không contiguous. Một số operations hoặc transfer paths có thể cần materialize/copy lại layout.

### 10.1. Contiguous tensors

Kiểm tra tensor.is_contiguous() và strides khi profiling. contiguous() tạo copy nếu layout hiện tại không contiguous; gọi lặp lại trong mỗi step có thể tốn chi phí đáng kể.

### 10.2. Channels-last

Với một số convolution workloads, channels_last có thể cải thiện kernel performance. Tuy nhiên, chuyển memory format trên CPU rồi H2D hoặc chuyển trên GPU đều có cost. Giữ layout nhất quán giữa data pipeline và model.

### 10.3. Không copy vô ích

Tránh các chuỗi clone(), contiguous(), float() hoặc permute() rồi materialize nhiều lần. permute() thường chỉ đổi view/strides, còn contiguous() có thể tạo bản sao.

### 10.4. Shape và padding

Variable-length text/audio batches có thể cần padding. Bucketing theo length giảm padding bytes và compute; nhưng cần giữ mask và sample order chính xác.

## 11. CUDA streams và dependency

CUDA stream là hàng đợi operations được thực thi theo thứ tự trong stream đó. Operations trong cùng stream có ordering; các streams khác nhau có thể chạy đồng thời nếu không có dependency và hardware có tài nguyên phù hợp.

### 11.1. Default/current stream

PyTorch thường enqueue operations trên current stream của device. Một tensor được tạo hoặc copy trên stream này có thể được dùng bởi operations tiếp theo trên cùng stream theo thứ tự.

### 11.2. Side stream

Có thể dùng một stream riêng để enqueue H2D copy trong lúc current stream tính toán batch trước. Cần đồng bộ giữa streams để compute chỉ bắt đầu sau khi copy batch tương ứng hoàn tất.

### 11.3. Event

CUDA event đánh dấu một điểm trong stream. Stream khác có thể wait_event để tạo dependency mà không bắt CPU đợi toàn bộ GPU.

### 11.4. Stream ordering không thay thế lifetime management

PyTorch caching allocator cần biết tensor còn được dùng trên stream nào. Với tensor được tạo/copy trên một stream rồi dùng trên stream khác, có thể cần record_stream để allocator không tái sử dụng storage quá sớm.

## 12. Overlap copy với compute

Một pipeline hai batches có thể hoạt động như sau:
- Copy batch n lên GPU trên copy stream.
- Compute batch n trên compute stream sau khi copy hoàn tất.
- Trong khi compute batch n chạy, copy batch n+1 trên copy stream.
- Lặp lại.

Overlap thực tế phụ thuộc copy engines, pinned memory, compute workload, memory bandwidth và stream dependencies.

### 12.1. Timeline khái niệm

```mermaid
gantt
    title Pipeline copy và compute trên hai batches
    dateFormat X
    axisFormat %L ms
    section Copy stream
    H2D batch 1 :a1, 0, 3
    H2D batch 2 :a2, 3, 3
    H2D batch 3 :a3, 6, 3
    section Compute stream
    Compute batch 1 :b1, 3, 5
    Compute batch 2 :b2, 8, 5
    Compute batch 3 :b3, 13, 5
```

Sơ đồ chỉ minh họa dependency: compute batch n bắt đầu sau H2D batch n. Thời gian thực tế có thể overlap một phần hoặc không overlap nếu phần cứng/stream/resource không hỗ trợ.

### 12.2. Double buffering

Hai buffers có thể luân phiên:
- Buffer A được compute.
- Buffer B nhận batch tiếp theo.
- Khi cả hai hoàn tất, đổi vai.

Double buffering cần quản lý events để không ghi đè buffer còn đang được compute sử dụng.

### 12.3. Không đồng bộ toàn device mỗi batch

torch.cuda.synchronize đợi tất cả CUDA work trên device hoàn tất và có thể phá overlap. Dùng stream/event dependencies khi chỉ cần chờ một phần công việc.

## 13. PyTorch: H2D copy trên side stream

Ví dụ minh họa copy pinned batch trên stream riêng rồi yêu cầu compute stream chờ event. Nó giả định batch CPU được pin và mọi rank/process dùng đúng device.

```python
import torch

device = torch.device("cuda")
copy_stream = torch.cuda.Stream(device=device)
compute_stream = torch.cuda.current_stream(device)

host_batch = torch.randn(
    128, 3, 224, 224,
    pin_memory=True,
)

with torch.cuda.stream(copy_stream):
    device_batch = host_batch.to(
        device,
        non_blocking=True,
    )
    copy_done = torch.cuda.Event()
    copy_done.record(copy_stream)

compute_stream.wait_event(copy_done)
device_batch.record_stream(compute_stream)

with torch.cuda.stream(compute_stream):
    output = model(device_batch)
```

### 13.1. Lifetime của host source

Không sửa hoặc tái sử dụng host_batch cho tới khi copy hoàn tất. Nếu host buffer được lấy từ reusable pool, event phải báo copy xong trước khi pool cấp buffer đó cho batch khác.

### 13.2. Lifetime của device destination

Nếu tensor được tạo trên copy stream rồi dùng trên compute stream, ghi nhận stream sử dụng để allocator quản lý lifetime:

```python
device_batch.record_stream(compute_stream)
```

Ví dụ ngắn này giả định một tensor. Với nested batches (dict/list/tuple), cần áp dụng record_stream đệ quy cho mọi tensor được dùng trên compute stream.

### 13.3. Tại sao phải có cả wait và record?

wait_event đảm bảo compute không đọc tensor trước khi copy hoàn tất. record_stream thông báo tensor được sử dụng trên compute stream, tránh caching allocator tái sử dụng vùng nhớ quá sớm khi tensor reference biến mất.

## 14. PyTorch: recursive transfer và prefetcher

Với batch gồm dictionary/list/tuple, cần chuyển từng tensor. Một prefetcher có thể enqueue batch kế tiếp trên side stream trong lúc compute batch hiện tại.

```python
import torch

def move_to_device(value, device):
    if torch.is_tensor(value):
        return value.to(device, non_blocking=True)
    if isinstance(value, dict):
        return {
            key: move_to_device(item, device)
            for key, item in value.items()
        }
    if isinstance(value, tuple):
        return tuple(move_to_device(item, device) for item in value)
    if isinstance(value, list):
        return [move_to_device(item, device) for item in value]
    return value


def record_stream_recursive(value, stream):
    if torch.is_tensor(value):
        value.record_stream(stream)
    elif isinstance(value, dict):
        for item in value.values():
            record_stream_recursive(item, stream)
    elif isinstance(value, (tuple, list)):
        for item in value:
            record_stream_recursive(item, stream)


class CUDAPrefetcher:
    def __init__(self, loader, device):
        self.loader = iter(loader)
        self.device = torch.device(device)
        self.stream = torch.cuda.Stream(device=self.device)
        self.next_batch = None
        self.preload()

    def preload(self):
        try:
            host_batch = next(self.loader)
        except StopIteration:
            self.next_batch = None
            return

        with torch.cuda.stream(self.stream):
            self.next_batch = move_to_device(
                host_batch,
                self.device,
            )

    def next(self):
        torch.cuda.current_stream(self.device).wait_stream(self.stream)
        batch = self.next_batch

        if batch is not None:
            record_stream_recursive(
                batch,
                torch.cuda.current_stream(self.device),
            )

        self.preload()
        return batch
```

Cách dùng:

```python
prefetcher = CUDAPrefetcher(loader, "cuda")

while True:
    batch = prefetcher.next()
    if batch is None:
        break

    inputs, targets = batch
    optimizer.zero_grad(set_to_none=True)
    loss = loss_fn(model(inputs), targets)
    loss.backward()
    optimizer.step()
```

### 14.1. Điều kiện và giới hạn

- Host batches nên được pin để H2D asynchronous hiệu quả.
- Phương thức next gọi wait trên stream prefetch, sau đó enqueue batch kế tiếp.
- DataLoader iteration có thể block CPU nếu worker chưa chuẩn bị xong.
- Nếu batch chứa custom objects, bổ sung logic recursive tương ứng.
- Đây là skeleton minh họa; cần kiểm tra semantics với stream, allocator và DataLoader version đang dùng.
- Không gọi item hoặc synchronize trong mỗi iteration nếu muốn giữ pipeline overlap.

## 15. Tối ưu D2H và logging

D2H transfer thường xảy ra khi đưa predictions, losses hoặc metrics về CPU. Một số thao tác có thể đồng bộ CPU với GPU.

### 15.1. Scalar extraction có thể đồng bộ

Gọi loss item thường buộc CPU lấy scalar hiện tại, nên có thể chờ GPU hoàn tất các operations trước đó. Nếu gọi mỗi batch, synchronization có thể làm giảm overlap.

### 15.2. Gom metrics

Có thể tích lũy loss/metrics trên GPU và chuyển về CPU định kỳ:

```python
running_loss = torch.zeros((), device="cuda")

for step, (inputs, targets) in enumerate(loader):
    inputs = inputs.to("cuda", non_blocking=True)
    targets = targets.to("cuda", non_blocking=True)

    optimizer.zero_grad(set_to_none=True)
    logits = model(inputs)
    loss = loss_fn(logits, targets)
    loss.backward()
    optimizer.step()

    running_loss += loss.detach()

    if (step + 1) % 100 == 0:
        mean_loss = (running_loss / 100).item()
        log_metric(mean_loss)
        running_loss.zero_()
```

Đây là ví dụ tối giản; nếu cần metric chính xác theo số samples, hãy tích lũy weighted sums/counts. item mỗi 100 steps vẫn tạo synchronization tại điểm logging, nhưng overhead ít hơn mỗi step.

### 15.3. Async D2H

Có thể copy vào pinned host buffer với non_blocking và event, sau đó CPU chỉ đọc sau event completion. Cần giữ host buffer sống và không đọc trước khi copy xong.

### 15.4. Chỉ chuyển dữ liệu cần thiết

Không copy toàn bộ logits hoặc feature maps về CPU nếu chỉ cần accuracy hoặc scalar metrics. Có thể tính argmax, sums và counts trên GPU rồi chuyển scalar/batch aggregates.

## 16. Data preprocessing ở đâu?

Chọn CPU hay GPU preprocessing dựa trên cost và resource contention.

### 16.1. CPU preprocessing

Ưu điểm:
- Không chiếm GPU compute.
- Có thể chạy song song qua DataLoader workers.
- Nhiều thư viện decode/augment tối ưu cho CPU.

Nhược điểm:
- CPU bottleneck.
- Data copy tăng nếu tạo nhiều intermediate arrays.
- Có thể cần pinned-memory staging.

### 16.2. GPU preprocessing

Ưu điểm:
- Giảm lượng xử lý CPU.
- Có thể giữ data trên GPU qua nhiều transforms.
- Hữu ích cho augmentations vectorized hoặc batch operations.

Nhược điểm:
- Tốn GPU compute/memory bandwidth.
- Có thể cạnh tranh với model kernels.
- Input vẫn phải được đưa tới GPU trước.

### 16.3. Hybrid pipeline

Một pipeline thường decode/crop cơ bản trên CPU, transfer compact tensor, rồi normalize/augment trên GPU. Đo từng stage và end-to-end để chọn điểm phân chia.

### 16.4. Data augmentation phải giữ semantics

Tối ưu preprocessing không được âm thầm thay đổi interpolation, normalization, random seed behavior hoặc label alignment. So sánh cả throughput lẫn validation quality.

## 17. Storage, caching và prefetch ở cấp dữ liệu

Nếu dataset nằm trên network storage, storage throughput hoặc metadata operations có thể giới hạn pipeline trước khi H2D bắt đầu.

Các kỹ thuật:
- Cache dataset shards trên local SSD.
- Đọc tuần tự/packed records thay vì hàng triệu file nhỏ.
- Prefetch CPU batches.
- Tăng batch decoding/coalescing.
- Dùng memory-mapped formats khi phù hợp.
- Phân chia data shards hợp lý giữa workers/ranks.

### 17.1. Cache không miễn phí

Cache có thể tăng RAM usage và startup time. Nếu dataset lớn hơn RAM, eviction policy và cache hit rate cần được đo.

### 17.2. Storage prefetch khác GPU prefetch

Storage/CPU prefetch chuẩn bị batch trong host memory. GPU prefetch enqueue H2D transfer. Hai tầng có thể phối hợp nhưng có queue depth và memory budget riêng.

### 17.3. Queue quá sâu

Prefetch quá nhiều batches có thể tăng memory footprint và khiến dữ liệu stale hơn nếu training thay đổi sample order. Dùng queue depth vừa đủ để che latency.

## 18. Pinned memory pool và allocation overhead

Pinning/allocating memory thường có chi phí. Tạo pinned buffer mới liên tục có thể tốn thời gian và fragment host memory.

### 18.1. Reuse buffers

Có thể tái sử dụng buffers có kích thước phù hợp, nhưng cần events để bảo đảm transfer trước đã hoàn tất trước khi ghi đè. Buffer pool phải giới hạn tổng memory.

### 18.2. DataLoader pinning

PyTorch DataLoader có cơ chế pinning riêng. Đo pinned memory usage và kiểm tra custom collate outputs. Không tự pin thêm lần nữa nếu batch đã pinned.

### 18.3. Memory pressure

Pinned host memory cạnh tranh với hệ thống và các processes khác. Theo dõi RAM available, page faults, swap và worker stability.

## 19. Zero-copy và unified memory

### 19.1. Zero-copy/mapped host memory

Một số thiết lập cho phép GPU truy cập mapped host memory qua interconnect mà không copy toàn bộ tensor vào device memory trước. Điều này có thể hữu ích với dữ liệu nhỏ hoặc truy cập thưa, nhưng latency cao hơn device memory và có thể bị giới hạn bandwidth.

### 19.2. Unified/managed memory

Unified Memory cung cấp không gian địa chỉ thống nhất và có thể di chuyển pages giữa CPU/GPU theo nhu cầu. Nó giảm việc quản lý explicit copies trong một số ứng dụng nhưng page migration/faults có thể tạo latency khó dự đoán.

### 19.3. Khi nào không phù hợp?

Workload deep learning thường truy cập tensor lớn và lặp lại nhiều lần. Nếu working set không nằm trong GPU memory, page migration có thể làm chậm đáng kể. Explicit batching và H2D transfer có kiểm soát thường dễ dự đoán hơn.

### 19.4. Không mặc định zero-copy nhanh hơn

Tên “zero-copy” không có nghĩa không có chi phí truyền dữ liệu. GPU vẫn phải truy cập memory qua interconnect. Benchmark bằng access pattern thực tế.

## 20. Multi-GPU và peer-to-peer transfer

Trong multi-GPU training, dữ liệu có thể được truyền giữa GPUs qua P2P nếu hardware, topology, driver và runtime hỗ trợ.

### 20.1. P2P

P2P cho phép một GPU truy cập memory của GPU khác hoặc transfer trực tiếp qua đường kết nối phù hợp. Hiệu năng phụ thuộc topology và concurrent traffic.

### 20.2. NCCL collectives

Distributed training thường dùng NCCL cho all-reduce, all-gather hoặc reduce-scatter. Đây là communication giữa ranks/devices; không đồng nhất với H2D transfer từ DataLoader.

### 20.3. Device placement

Nếu model và input nằm trên GPU khác nhau, framework có thể cần P2P copy hoặc báo lỗi device mismatch. Đặt model/input đúng device và tránh chuyển qua CPU không cần thiết.

### 20.4. DataLoader per rank

Trong DDP, mỗi rank thường có DataLoader và sampler riêng. Không để tất cả ranks đọc toàn bộ cùng samples nếu mục tiêu là sharding. Tính pinned-memory budget theo tổng workers/ranks trên node.

## 21. PyTorch: đo H2D transfer đúng cách

Để đo GPU transfer time, dùng CUDA events trên stream thực hiện copy và synchronize event cuối trước khi đọc elapsed time. Benchmark nên warmup và lặp nhiều lần.

```python
import torch

def benchmark_h2d(host_tensor, device, repeats=100, warmup=10):
    if not host_tensor.is_pinned():
        raise ValueError("host_tensor must be pinned for this benchmark")

    stream = torch.cuda.Stream(device=device)

    for _ in range(warmup):
        with torch.cuda.stream(stream):
            _ = host_tensor.to(device, non_blocking=True)

    stream.synchronize()

    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)

    with torch.cuda.stream(stream):
        start.record(stream)
        for _ in range(repeats):
            device_tensor = host_tensor.to(
                device,
                non_blocking=True,
            )
        end.record(stream)

    end.synchronize()
    elapsed_ms = start.elapsed_time(end)

    total_bytes = host_tensor.numel() * host_tensor.element_size() * repeats
    seconds = elapsed_ms / 1000.0

    return {
        "elapsed_ms": elapsed_ms,
        "average_ms_per_copy": elapsed_ms / repeats,
        "effective_gib_per_second": (
            total_bytes / seconds / (1024 ** 3)
        ),
        "last_device_tensor": device_tensor,
    }
```

Benchmark này đo thời gian các copies enqueue trên một stream và không bao gồm CPU DataLoader. Các allocations của device tensor trong loop có thể ảnh hưởng số đo; benchmark chuyên sâu nên preallocate/reuse destination buffers và dùng profiler để tách allocation khỏi copy. Không dùng kết quả microbenchmark làm end-to-end throughput.

## 22. PyTorch: đo end-to-end input pipeline

Đo từ lúc lấy batch đến khi model step hoàn tất. Synchronize ở ranh giới đo, không đồng bộ mỗi operation.

```python
import time
import torch

def benchmark_training_pipeline(
    loader,
    model,
    optimizer,
    loss_fn,
    device="cuda",
    warmup_steps=10,
    measured_steps=100,
):
    iterator = iter(loader)
    model.train()

    def step(batch):
        inputs, targets = batch
        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)
        logits = model(inputs)
        loss = loss_fn(logits, targets)
        loss.backward()
        optimizer.step()

    for _ in range(warmup_steps):
        try:
            batch = next(iterator)
        except StopIteration:
            iterator = iter(loader)
            batch = next(iterator)
        step(batch)

    torch.cuda.synchronize(device)
    start = time.perf_counter()

    completed = 0
    while completed < measured_steps:
        try:
            batch = next(iterator)
        except StopIteration:
            iterator = iter(loader)
            batch = next(iterator)

        step(batch)
        completed += 1

    torch.cuda.synchronize(device)
    elapsed = time.perf_counter() - start

    return {
        "elapsed_seconds": elapsed,
        "step_time_seconds": elapsed / completed,
        "steps": completed,
    }
```

Để tính samples/second, cần biết batch size thực tế mỗi iteration, kể cả batch cuối nếu drop_last tắt. Benchmark này dùng một iterator và có thể đi qua epoch boundary; với dữ liệu có random augmentation, ghi rõ seed và sampler policy. Với distributed training, đo mỗi rank và dùng critical-path time.

## 23. D2H transfer và CPU consumption an toàn

Khi cần lấy output về CPU, dùng non-blocking với pinned destination và chờ event trước khi đọc.

```python
import torch

device_output = torch.randn(1024, 256, device="cuda")
host_output = torch.empty(
    device_output.shape,
    dtype=device_output.dtype,
    pin_memory=True,
)

copy_stream = torch.cuda.Stream()
copy_done = torch.cuda.Event()
producer_stream = torch.cuda.current_stream()
copy_stream.wait_stream(producer_stream)
device_output.record_stream(copy_stream)

with torch.cuda.stream(copy_stream):
    host_output.copy_(
        device_output,
        non_blocking=True,
    )
    copy_done.record(copy_stream)

# CPU may do unrelated work here.

copy_done.synchronize()
cpu_result = host_output
```

Không đọc host_output trước khi event hoàn tất. Nếu buffer được tái sử dụng, chỉ ghi batch tiếp theo sau khi CPU consumer đã hoàn thành đọc batch trước đó.

## 24. Đo lường và profiling

Các công cụ và chỉ số cần phân biệt:
- Wall-clock time: thời gian thực của pipeline.
- CUDA event time: thời gian trên GPU stream giữa hai events.
- Profiler trace: thứ tự kernels, copies và synchronization.
- H2D/D2H bytes: lượng dữ liệu truyền.
- DataLoader wait: thời gian CPU chờ batch.
- GPU idle gaps: khoảng GPU không có kernel hữu ích.
- CPU utilization và RAM/pinned memory.
- Copy-engine utilization và interconnect throughput nếu công cụ hỗ trợ.

### 24.1. PyTorch Profiler

Profiler có thể ghi CPU/CUDA activities và trace để xem copies, kernels, gaps và synchronization. Bật profiling trên một số steps đại diện; profiling liên tục có thể thêm overhead.

### 24.2. Nsight Systems

Timeline system-level có thể giúp quan sát H2D/D2H copies, kernels, streams, CPU launch và synchronization. Dùng để xác định overlap thực tế.

### 24.3. Đo cả warm và steady state

Startup, allocator initialization, worker startup và cache warmup có thể khác steady-state. Báo riêng nếu startup là phần đáng kể của job ngắn.

## 25. Những lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| GPU utilization thấp | DataLoader/CPU không cấp batch kịp | Đo loader wait và CPU preprocessing |
| Non-blocking không nhanh hơn | Source pageable hoặc workload không transfer-bound | Kiểm tra is_pinned và profile |
| Pinned memory làm máy chậm | Pin quá nhiều RAM | Theo dõi host memory pressure |
| Copy và compute vẫn tuần tự | Cùng stream hoặc dependency/sync sớm | Xem stream timeline |
| Kết quả sai ngẫu nhiên | Buffer bị tái sử dụng trước khi copy xong | Kiểm tra event và tensor lifetime |
| Scalar extraction làm step chậm | CPU sync mỗi batch | Gom metrics và đọc định kỳ |
| H2D bandwidth thấp | Tensor nhỏ, allocation overhead hoặc topology | Tăng payload, reuse buffers, kiểm tra topology |
| D2H stall | CPU đọc trước khi copy hoàn tất | Dùng pinned destination và event |
| DataLoader workers tăng nhưng chậm hơn | CPU/storage contention | Tuning workers, profile decode/storage |
| Memory tăng khi prefetch | Queue depth hoặc buffers quá nhiều | Giảm prefetch và giới hạn pool |
| Custom batch không pinned | Custom type thiếu pin_memory method | Kiểm tra từng tensor |
| Layout conversion tốn thời gian | Contiguous/cast copy lặp lại | Profile strides và memory format |
| Multi-GPU input duplicated | Sampler không shard dữ liệu | Dùng DistributedSampler đúng rank |
| Throughput microbenchmark cao, training chậm | Không đo DataLoader/evaluation/logging | Đo end-to-end pipeline |

## 26. Quy trình tối ưu theo bottleneck

Không bật mọi kỹ thuật cùng lúc. Xác định bottleneck rồi thay đổi một yếu tố để biết tác động.

1. Đo baseline end-to-end throughput và step time.
2. Đo riêng DataLoader wait, H2D, compute và D2H.
3. Xác định pipeline bị CPU-, storage-, transfer- hay compute-bound.
4. Thử pin_memory và non_blocking.
5. Tuning workers/prefetch factor.
6. Giảm payload bằng dtype/packing nếu phù hợp.
7. Thử side stream/prefetch nếu copy nằm trên critical path.
8. Giảm D2H synchronization/logging.
9. Profile lại để xác nhận overlap và bottleneck mới.
10. Kiểm tra model quality và numerical correctness.

### 26.1. One change at a time

Nếu cùng lúc thay dtype, batch size, workers và streams, không biết yếu tố nào tạo cải thiện hoặc lỗi. Giữ baseline và ghi config mỗi run.

### 26.2. Đo lại sau tối ưu

Sau khi transfer nhanh hơn, bottleneck có thể chuyển sang compute hoặc storage. Lặp lại profiling cho tới khi đạt mục tiêu hoặc lợi ích biên không còn đáng chi phí.

## 27. Kiểm tra tính đúng đắn sau tối ưu

Performance improvement không có ý nghĩa nếu data bị thay đổi hoặc samples bị lệch.

Kiểm tra:
- Input/label pairs giữ đúng thứ tự.
- Không mất hoặc lặp samples ngoài policy đã định.
- Dtype/range/normalization giống baseline.
- Padding masks và sequence lengths chính xác.
- Augmentation semantics không đổi ngoài chủ đích.
- Không đọc host buffer trước khi transfer hoàn tất.
- Không ghi đè device buffer khi compute còn sử dụng.
- Distributed ranks xử lý shard đúng.
- Validation metrics giữ trong tolerance đã định.

### 27.1. Numerical differences

Mixed precision, cast order và preprocessing placement có thể tạo sai khác số học. So sánh tensors/predictions với tolerance phù hợp và đánh giá validation quality.

### 27.2. Reproducibility

Ghi PyTorch/CUDA versions, GPU, driver, DataLoader config, batch size, dtype, stream policy, seeds và benchmark script.

## 28. Ví dụ thực tế: huấn luyện mô hình ảnh

Một pipeline ảnh có:
- JPEG files trên local SSD.
- CPU decode/resize/augmentation.
- Batch RGB uint8.
- H2D copy sang GPU.
- GPU normalize, forward/backward và optimizer.
- D2H metrics/logging.

### 28.1. Baseline

Đo DataLoader wait, H2D time, GPU step time, D2H/logging stalls và end-to-end images/second.

### 28.2. Tối ưu theo thứ tự

1. Tăng DataLoader workers đến điểm CPU/storage không còn bottleneck.
2. Bật pinned memory và non-blocking H2D.
3. Giữ ảnh uint8 trên host rồi cast/normalize trên GPU.
4. Dùng prefetch side stream nếu copy còn nằm trên critical path.
5. Gom metric reads mỗi N steps.
6. Kiểm tra batch/layout và model quality.

### 28.3. Kết luận

Nếu sau các thay đổi GPU compute trở thành bottleneck, thêm tối ưu H2D có thể không tăng throughput nữa. Lúc đó cần tối ưu model kernels hoặc tăng compute efficiency. Không đánh giá thành công chỉ qua thời gian copy riêng lẻ.

## 29. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Tính transfer time

Một batch có 256 MiB và bandwidth hiệu dụng 16 GiB/s, bỏ qua latency. Tính thời gian copy lý tưởng.

<details>
<summary>Đáp án bài 1</summary>

256 MiB = 0.25 GiB. Thời gian = 0.25/16 giây = 0.015625 giây, tức khoảng 15.6 ms.

</details>

### Bài 2 — Nhiều tensor nhỏ

Một pipeline chuyển 2.000 tensors nhỏ với tổng dung lượng 20 MiB. Vì sao có thể chậm hơn một tensor packed 20 MiB?

<details>
<summary>Đáp án bài 2</summary>

Mỗi copy có launch/dispatch/allocation overhead. Nhiều transfers nhỏ chịu latency lặp lại và bookkeeping. Packing giảm số transfers nhưng cần giữ offsets, shapes và mapping đúng.

</details>

### Bài 3 — Pinned memory

Tại sao không nên pin toàn bộ RAM của máy?

<details>
<summary>Đáp án bài 3</summary>

Pinned pages khó reclaim/paging hơn, làm giảm RAM linh hoạt của hệ điều hành và các processes khác. Pin memory quá nhiều có thể gây memory pressure và làm hệ thống kém ổn định.

</details>

### Bài 4 — Non-blocking

Đặt non_blocking=True cho tensor.to("cuda") có bảo đảm copy overlap với compute không?

<details>
<summary>Đáp án bài 4</summary>

Không. Nó cho phép enqueue bất đồng bộ khi điều kiện phù hợp. Overlap cần pinned memory, streams/dependencies đúng, hardware hỗ trợ và không có synchronization sớm.

</details>

### Bài 5 — D2H synchronization

Vì sao gọi loss.item mỗi training step có thể làm giảm throughput?

<details>
<summary>Đáp án bài 5</summary>

CPU cần lấy scalar từ GPU, thường buộc đồng bộ các operations trước đó. Điều này có thể làm CPU chờ GPU và phá overlap. Có thể tích lũy metrics trên GPU rồi đọc định kỳ.

</details>

### Bài 6 — Batch uint8

Ảnh 224×224×3 được lưu uint8. So với float32 cùng shape, payload H2D thay đổi thế nào?

<details>
<summary>Đáp án bài 6</summary>

Uint8 dùng 1 byte/element, float32 dùng 4 bytes/element. Payload uint8 bằng một phần tư, nếu shape và số phần tử giống nhau.

</details>

### Bài 7 — Stream dependency

Copy stream tạo device_batch; compute stream dùng tensor đó. Cần làm gì để compute không đọc trước copy và allocator không tái sử dụng storage quá sớm?

<details>
<summary>Đáp án bài 7</summary>

Compute stream phải wait event/stream sau copy completion. Gọi device_batch.record_stream(compute_stream) để thông báo allocator tensor được dùng trên compute stream. Quản lý host source lifetime tới khi copy hoàn tất.

</details>

### Bài 8 — DataLoader tuning

Tăng num_workers từ 4 lên 32 làm throughput giảm. Nêu các nguyên nhân có thể.

<details>
<summary>Đáp án bài 8</summary>

CPU contention, context switching, storage saturation, memory pressure, quá nhiều concurrent decoders hoặc pinned-memory pressure. Cần profile từng stage và tuning theo node/rank.

</details>

### Bài 9 — Benchmark

Một H2D microbenchmark đo 20 GiB/s nhưng training end-to-end không nhanh hơn khi bật prefetch. Điều đó có thể xảy ra vì sao?

<details>
<summary>Đáp án bài 9</summary>

H2D có thể không nằm trên critical path; DataLoader hoặc model compute có thể là bottleneck. Copy và compute có thể không overlap do stream dependencies, pageable source hoặc synchronization. Microbenchmark cũng không bao gồm loader/transfer allocation.

</details>

### Bài 10 — Thiết kế tối ưu

Thiết kế kế hoạch tối ưu cho pipeline audio: đọc waveform, resample, tạo spectrogram, H2D, model inference và ghi kết quả. Nêu metrics và các kiểm tra đúng đắn.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Đo storage/read, resample/spectrogram CPU time, batch wait, H2D, GPU inference và D2H separately cùng end-to-end clips/second và latency percentiles. Thử batching, pinned DataLoader, non-blocking transfer, GPU preprocessing nếu phù hợp, side-stream prefetch và gom D2H outputs. Kiểm tra sample/timestamp alignment, sample rate, channel order, normalization, spectrogram parameters, labels và output consistency; báo RAM/pinned memory, GPU memory và model quality.

</details>

## 30. Checklist trước khi phát hành tối ưu host-device transfer

- [ ] Đã xác định bottleneck bằng profiling.
- [ ] Đã tách storage, CPU preprocessing, H2D, compute và D2H.
- [ ] Đã ghi byte count, dtype và tensor shapes.
- [ ] Đã kiểm tra host source có pinned khi kỳ vọng async H2D.
- [ ] Đã dùng non_blocking ở nơi phù hợp.
- [ ] Đã không giả định non-blocking tự bảo đảm overlap.
- [ ] Đã kiểm tra CUDA stream/event dependencies.
- [ ] Đã quản lý tensor lifetime với record_stream khi cần.
- [ ] Đã giữ host buffers sống tới khi copy hoàn tất.
- [ ] Đã kiểm soát pinned-memory budget.
- [ ] Đã tuning DataLoader workers/prefetch factor theo đo đạc.
- [ ] Đã tránh item/cpu conversion đồng bộ mỗi step.
- [ ] Đã kiểm tra layout/contiguity và tránh copies thừa.
- [ ] Đã đo warmup và steady-state riêng.
- [ ] Đã đo end-to-end throughput ngoài microbenchmark.
- [ ] Đã ghi hardware/topology/software versions.
- [ ] Đã kiểm tra distributed ranks và data sharding.
- [ ] Đã kiểm tra numerical correctness và validation quality.
- [ ] Đã báo memory usage và resource cost.
- [ ] Đã lưu configs, benchmark scripts và kết quả.

## 31. Ghi nhớ cốt lõi

Tối ưu host-device transfer bắt đầu bằng việc đo đường đi dữ liệu, không phải bật mọi tùy chọn async. Latency khiến nhiều tensor nhỏ tốn overhead; bandwidth giới hạn transfers lớn. Pinned memory có thể hỗ trợ DMA và asynchronous copies, nhưng dùng quá nhiều sẽ gây host-memory pressure. Non-blocking transfer cho phép enqueue không chặn host trong điều kiện phù hợp; overlap thực sự cần stream/event dependencies, hardware support và quản lý tensor lifetime chính xác.

Giảm bytes, batch/coalesce tensors, chọn dtype/layout phù hợp, tối ưu DataLoader và hạn chế D2H synchronization thường mang lại cải thiện rõ rệt. Side-stream prefetch có thể chồng lấp H2D của batch kế tiếp với compute hiện tại, nhưng phải dùng wait_event/wait_stream, record_stream và giữ host buffers sống tới khi copy xong. Benchmark transfer riêng không thay thế end-to-end throughput.

Với **AI_DEEP_LEARNING**, hãy profile storage, CPU preprocessing, H2D, compute và D2H; đo bằng warmup, CUDA events và wall-clock synchronization phù hợp. Sau mỗi tối ưu, kiểm tra sample/label alignment, dtype, normalization, tensor lifetime và validation quality. Mục tiêu là giữ GPU có dữ liệu đúng lúc với mức memory, latency và chi phí phù hợp, đồng thời bảo toàn semantics của pipeline học sâu.
