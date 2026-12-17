# Đo thời gian cho nạp dữ liệu, forward, backward và cập nhật tham số

Một training run có thể mất nhiều giờ, nhưng chỉ nhìn tổng thời gian không cho biết phần nào đang làm chậm hệ thống. GPU có thể chờ batch từ CPU; data transfer có thể chiếm nhiều thời gian; forward/backward có thể bị giới hạn bởi compute hoặc memory bandwidth; optimizer có thể tốn chi phí đáng kể khi model có nhiều tham số. Muốn tối ưu đúng chỗ, trước hết cần đo từng giai đoạn bằng một protocol có thể lặp lại.

Bài học xây dựng cách đo thời gian cho pipeline huấn luyện mạng nơ-ron: nạp dữ liệu, preprocessing/collation, chuyển dữ liệu lên thiết bị, forward, loss, backward và optimizer step. Trọng tâm là phân biệt thời gian CPU với thời gian GPU, xử lý tính bất đồng bộ của CUDA, warm-up, đồng bộ có kiểm soát, đo latency/throughput và dùng profiler để tìm bottleneck.

Một phép đo có vẻ đơn giản như gọi đồng hồ trước và sau một hàm có thể sai nếu công việc thực tế chạy bất đồng bộ. Với CUDA, Python thường enqueue kernel rồi tiếp tục chạy; GPU có thể hoàn tất sau khi hàm Python đã trả về. Ngược lại, đồng bộ sau từng operation có thể làm mất overlap giữa CPU, data transfer và GPU, khiến benchmark không còn đại diện cho training thực tế. Vì vậy, cần xác định rõ đang đo thời gian nào và ranh giới của từng phép đo.

Trong module **AI_DEEP_LEARNING**, người học thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị, đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài thuộc chương **Tối ưu tài nguyên**, tập trung vào đo thời gian cho nạp dữ liệu, forward, backward và cập nhật tham số.

Sau bài học, người học có thể:

- Xác định ranh giới đo cho từng giai đoạn của training step.
- Phân biệt CPU wall-clock time, GPU execution time, latency và throughput.
- Giải thích vì sao CUDA asynchronous execution làm phép đo ngây thơ sai lệch.
- Dùng warm-up và CUDA events để đo thời gian GPU.
- Đo thời gian chờ DataLoader và tách riêng data transfer khi cần.
- Đo forward, loss, backward và optimizer step một cách nhất quán.
- Đo end-to-end step/epoch mà không phá pipeline overlap.
- Dùng torch.profiler để xác định operator/kernel gây tốn thời gian.
- Báo cáo median, percentile, variability và workload configuration.
- So sánh hai implementation công bằng, có thể tái lập.

## 1. Mục tiêu của performance measurement

### 1.1. Vì sao cần đo theo giai đoạn?

Tổng thời gian training có thể mô tả bằng:

\[
T_{\mathrm{total}}=
T_{\mathrm{data}}+
T_{\mathrm{transfer}}+
T_{\mathrm{forward}}+
T_{\mathrm{loss}}+
T_{\mathrm{backward}}+
T_{\mathrm{optimizer}}+
T_{\mathrm{other}}.
\]

Đây là mô hình phân rã khái niệm. Trong pipeline có overlap, các thành phần không nhất thiết cộng trực tiếp thành wall-clock time; ví dụ CPU có thể chuẩn bị batch tiếp theo trong khi GPU xử lý batch hiện tại. Dù vậy, phép phân rã giúp đặt câu hỏi đúng và tìm bottleneck.

### 1.2. Các câu hỏi cần trả lời

- DataLoader có cung cấp batch đủ nhanh để giữ GPU bận không?
- CPU preprocessing hoặc collation có chiếm phần lớn thời gian không?
- H2D transfer có tốn thời gian đáng kể không?
- Forward hay backward là phần compute chính?
- Optimizer step có đắt do số lượng parameter/state lớn không?
- Mixed precision, compilation hoặc thay đổi batch size cải thiện end-to-end throughput bao nhiêu?
- Thời gian đo có ổn định qua nhiều lần chạy không?

### 1.3. Đo để tối ưu một giả thuyết

Trước khi benchmark, viết giả thuyết cụ thể. Ví dụ: “Tăng `num_workers` từ 0 lên 4 sẽ giảm thời gian chờ batch”, hoặc “fused optimizer giảm thời gian cập nhật tham số”. Chọn metric trực tiếp liên quan giả thuyết, giữ các yếu tố khác cố định và xác nhận bằng end-to-end measurement.

### 1.4. Microbenchmark và end-to-end benchmark

- **Microbenchmark:** đo một operation hoặc một giai đoạn trong điều kiện cô lập, ví dụ forward trên batch đã nằm sẵn trên GPU.
- **End-to-end benchmark:** đo toàn bộ training loop với DataLoader, transfer, forward, backward và optimizer.

Microbenchmark giúp định vị chi phí; end-to-end benchmark xác nhận cải thiện có tác động thực tế hay không. Một kernel nhanh hơn không đảm bảo epoch nhanh hơn nếu bottleneck nằm ở DataLoader.

### 1.5. Latency và throughput

- **Latency:** thời gian hoàn thành một đơn vị công việc, ví dụ một training step hoặc một request.
- **Throughput:** lượng công việc hoàn thành trong một đơn vị thời gian, ví dụ samples/second hoặc tokens/second.

Với batch size \(B\) và step time \(t\):

\[
\operatorname{throughput}=\frac{B}{t}.
\]

Nếu \(t\) tính bằng giây, đơn vị là samples/second. Cần ghi batch size và workload vì throughput phụ thuộc mạnh vào kích thước đầu vào.

### 1.6. Measurement không phải profiling

Benchmark trả lời “mất bao lâu?”. Profiler giúp trả lời “thời gian được tiêu vào đâu?”. Bắt đầu bằng benchmark để xác định hiện tượng; dùng profiler để tìm nguyên nhân; sau khi sửa, chạy benchmark lại với cùng protocol.

## 2. Ranh giới và định nghĩa từng giai đoạn

### 2.1. Nạp dữ liệu

Data loading có thể bao gồm đọc file, decode, parse, lấy sample, truy vấn storage, augmentation, preprocessing và collate thành batch. Nếu các công việc chạy trong worker process, thời gian CPU của worker không xuất hiện đầy đủ trong thread training chính.

### 2.2. Chờ batch từ DataLoader

Thời gian đo quanh `next(iterator)` phản ánh thời gian training process phải chờ batch kế tiếp sẵn sàng. Nó có thể bao gồm worker scheduling, I/O, preprocessing trong worker, IPC và pin-memory handling. Đây là metric hữu ích cho data starvation, nhưng không phải phép đo riêng chi phí decode hay augmentation.

### 2.3. Host-to-device transfer

H2D transfer chuyển tensor từ CPU memory sang GPU memory, thường bằng `.to(device, non_blocking=True)`. Transfer có thể bất đồng bộ khi điều kiện memory/stream phù hợp, đặc biệt với pinned host memory. Nếu không đồng bộ đúng ranh giới, CPU wall-clock quanh lời gọi `.to()` có thể chỉ đo enqueue.

### 2.4. Forward pass

Forward tính output từ input qua model. Nó gồm các operator như convolution, matrix multiplication, attention, normalization, activation và các phép reshape/copy. Đo forward độc lập cần input đã sẵn sàng trên device và model ở trạng thái phù hợp.

### 2.5. Loss computation

Loss có thể là một phần nhỏ hoặc đáng kể tùy task. Ví dụ contrastive loss, pairwise ranking, sequence loss hoặc nhiều auxiliary heads có thể tốn chi phí riêng. Khi cần phân tích, đo riêng loss thay vì gộp mặc định vào forward.

### 2.6. Backward pass

Backward tính gradient qua computation graph. Chi phí phụ thuộc kiến trúc, activation memory, gradient checkpointing, precision, batch/sequence size và graph structure. Không suy ra backward time chỉ bằng forward time nhân một hệ số cố định.

### 2.7. Optimizer step

Optimizer cập nhật parameter và state như momentum/variance. Adam-like optimizers thường duy trì nhiều state tensor; chi phí có thể phụ thuộc số parameter, dtype, memory bandwidth, fused implementation và cách gradient được lưu.

### 2.8. Zeroing gradients

`optimizer.zero_grad(set_to_none=True)` thường được gọi trước backward. Nó có thể có chi phí riêng và ảnh hưởng memory behavior. Khi đo training step, ghi rõ zero-grad được tính vào phần optimizer/setup hay đo riêng.

### 2.9. Logging và checkpoint

Metric synchronization, `.item()`, progress bar, logging, validation và checkpoint I/O có thể tạo overhead. Nếu mục tiêu là thời gian training thực tế, giữ các tác vụ này trong end-to-end benchmark với tần suất deployment/training thực tế. Nếu đo compute thuần, tách chúng ra và ghi rõ.

### 2.10. Ranh giới phải nhất quán

So sánh hai model chỉ có ý nghĩa khi cùng định nghĩa start/end. Ví dụ một phép đo bao gồm optimizer step và zero-grad còn phép kia chỉ đo forward/backward thì không thể so trực tiếp.

## 3. Đồng hồ CPU và thực thi bất đồng bộ trên GPU

### 3.1. Wall-clock time trên CPU

`time.perf_counter()` là đồng hồ monotonic độ phân giải cao phù hợp đo elapsed wall time:

\[
t_{\mathrm{wall}}=t_{\mathrm{end}}-t_{\mathrm{start}}.
\]

Nó đo thời gian trôi qua trên host, bao gồm thời gian chờ I/O hoặc đồng bộ nếu có. Không dùng `time.time()` làm lựa chọn mặc định cho microbenchmark vì đây là đồng hồ thời gian lịch có thể bị điều chỉnh.

### 3.2. CUDA operations thường bất đồng bộ

Khi gọi một phép toán CUDA, Python thường gửi công việc vào CUDA stream rồi tiếp tục. Ví dụ:

~~~python
start = time.perf_counter()
output = model(images)
elapsed = time.perf_counter() - start
~~~

Đoạn code trên có thể chủ yếu đo thời gian Python enqueue kernels, không phải thời gian GPU hoàn tất forward. Nếu GPU còn đang chạy khi timer dừng, phép đo sẽ thấp hơn thực tế.

### 3.3. Đồng bộ có kiểm soát

Để đo wall-clock cho một đoạn GPU, có thể đồng bộ trước và sau:

~~~python
torch.cuda.synchronize()
start = time.perf_counter()
output = model(images)
torch.cuda.synchronize()
elapsed = time.perf_counter() - start
~~~

Đồng bộ trước loại bỏ công việc CUDA còn tồn từ đoạn trước; đồng bộ sau chờ các operation đã enqueue trên device hoàn tất. Đây là cách đơn giản cho diagnostic measurement, nhưng synchronization tạo ranh giới cứng và có thể phá overlap.

### 3.4. CUDA events

CUDA events được ghi vào stream và timestamp theo timeline của GPU:

~~~python
start_event = torch.cuda.Event(enable_timing=True)
end_event = torch.cuda.Event(enable_timing=True)

start_event.record()
output = model(images)
end_event.record()
end_event.synchronize()
elapsed_ms = start_event.elapsed_time(end_event)
~~~

`elapsed_time` trả milliseconds giữa hai event. Hai event cần được ghi trên stream có thứ tự bao quanh operation cần đo. Với nhiều streams, phải hiểu dependencies và event waits; một event ở stream khác không tự động bao gồm công việc chưa được đồng bộ vào stream đo.

### 3.5. Event time khác host latency

CUDA event đo khoảng thời gian trên GPU stream timeline. Nó không nhất thiết bao gồm toàn bộ Python overhead, CPU preprocessing hoặc thời gian host bị block. Host wall time và GPU event time là hai metric bổ sung, không thay thế nhau.

### 3.6. Vì sao synchronize từng operation có thể sai mục tiêu?

Đồng bộ sau mỗi forward/backward/transfer giúp cô lập stage nhưng ngăn CPU và GPU overlap. Pipeline thực tế có thể chuyển batch kế tiếp trong khi GPU đang compute. Vì vậy:

- Dùng synchronization cho stage-level diagnostic.
- Dùng ít synchronization cho end-to-end throughput.
- Không cộng các stage times đo trong chế độ serialize để dự đoán throughput pipeline có overlap.

### 3.7. Default stream và custom streams

Nhiều chương trình chỉ dùng current/default stream. Pipeline nâng cao có thể dùng copy stream và compute stream để overlap H2D với forward. Khi đó event timing cần đặt trên đúng stream và dependencies phải rõ ràng. Nếu event end được ghi trước khi copy stream hoàn tất, thời gian đo sẽ bỏ sót transfer.

### 3.8. CPU-only workload

Nếu model chạy CPU, `perf_counter()` quanh operation thường đo wall time phù hợp. Nhưng vẫn cần warm-up, kiểm soát thread pools, CPU frequency, NUMA placement và background load. Nếu operation dispatch công việc sang thread pool, wall time phản ánh thời gian người dùng chờ kết quả, còn CPU utilization là metric khác.

## 4. Warm-up và steady-state measurement

### 4.1. Vì sao cần warm-up?

Những iteration đầu có thể bao gồm:

- CUDA context initialization.
- Kernel/module loading.
- Allocator initialization và memory pool growth.
- cuDNN/cuBLAS algorithm selection hoặc autotuning.
- JIT compilation hoặc `torch.compile` compilation.
- Cache lạnh, filesystem cache và worker startup.

Nếu gộp các iteration này vào steady-state timing, kết quả có thể không đại diện cho phần lớn training.

### 4.2. Warm-up riêng với compilation

Với `torch.compile`, lần đầu có thể biên dịch graph và tốn thời gian lớn. Cần báo hai loại:

- Startup/compile cost.
- Steady-state step time sau compilation.

Nếu workload chỉ chạy vài iteration, compile cost có thể chi phối tổng thời gian và không nên loại khỏi end-to-end comparison.

### 4.3. Số warm-up iterations

Không có số cố định cho mọi workload. Chạy đến khi thời gian và memory behavior ổn định, rồi dùng một số iteration bổ sung làm warm-up. Với DataLoader, warm-up cần đủ để worker queue/prefetch đạt steady state.

### 4.4. Không đo iteration đầu tiên

Một protocol cơ bản:

1. Khởi tạo model, optimizer và input.
2. Chạy warm-up.
3. Đồng bộ thiết bị nếu benchmark GPU.
4. Thu nhiều samples timing.
5. Tính thống kê và báo cấu hình.

Không chỉ lấy một lần đo; một sample có thể chịu ảnh hưởng bởi scheduling hoặc background tasks.

### 4.5. Cache và data locality

Benchmark sau khi data đã nằm trong OS page cache có thể nhanh hơn lần đọc đầu từ storage. Cần quyết định workload mục tiêu là cold-start hay warm-cache training. Không so một phương án cold-cache với phương án warm-cache.

### 4.6. Thermal/power state

GPU/CPU có thể thay đổi clock theo nhiệt độ, công suất và tải nền. Benchmark ngắn có thể kết thúc trước khi thiết bị ổn định nhiệt. Với benchmark dài, theo dõi clock/temperature/power và giữ điều kiện tương tự giữa các runs.

### 4.7. Warm-up có thể thay đổi model state

Training warm-up làm thay đổi parameters, optimizer states và BatchNorm running statistics. Nếu cần benchmark cùng một initial state, clone/reinitialize model và optimizer cho mỗi repeat hoặc tách riêng benchmark không cập nhật parameters. Ghi rõ warm-up có bao gồm optimizer step hay không.

### 4.8. Steady state phải phù hợp mục tiêu

Nếu đo inference latency cho một request, warm-up rồi đo request riêng. Nếu đo training throughput, giữ pipeline liên tục. Nếu đo data-loading startup, không bỏ thời gian worker creation. Protocol phụ thuộc câu hỏi.

## 5. Đo thời gian nạp dữ liệu

### 5.1. Đo thời gian chờ batch

Đo quanh thao tác lấy batch kế tiếp:

~~~python
import time


def measure_loader_wait(loader, warmup_batches=10, measured_batches=100):
    iterator = iter(loader)

    for _ in range(warmup_batches):
        try:
            next(iterator)
        except StopIteration:
            iterator = iter(loader)
            next(iterator)

    waits = []
    for _ in range(measured_batches):
        start = time.perf_counter()
        try:
            batch = next(iterator)
        except StopIteration:
            iterator = iter(loader)
            batch = next(iterator)
        waits.append(time.perf_counter() - start)

    return waits
~~~

Kết quả là thời gian training process chờ `DataLoader` trả batch. Nếu prefetch queue đã có sẵn batch, wait time có thể rất nhỏ dù worker vẫn đang làm preprocessing cho batch tiếp theo. Đây là lý do cần đo end-to-end throughput cùng với wait time.

### 5.2. Tách chi phí iterator startup

`iter(loader)` có thể khởi tạo worker processes và prefetch queue. Đo startup riêng nếu thời gian khởi chạy epoch ngắn hoặc worker được tạo lại mỗi epoch. Với `persistent_workers=True`, startup thường được amortize qua nhiều epochs; ghi cấu hình này trong benchmark.

### 5.3. DataLoader worker count

`num_workers` điều khiển số worker processes. Tăng worker có thể tăng song song I/O/CPU preprocessing, nhưng cũng tăng:

- CPU contention và context switching.
- Memory use của process và prefetch queues.
- Storage contention.
- IPC và serialization overhead.

Không mặc định nhiều worker luôn nhanh hơn. Benchmark một dải giá trị phù hợp với số core, chi phí transform và storage.

### 5.4. Prefetch factor

Khi dùng multiprocessing, `prefetch_factor` điều khiển số batch worker chuẩn bị trước theo worker. Prefetch quá thấp có thể làm training process chờ; quá cao có thể dùng nhiều RAM và tăng latency startup. Đo wait-time distribution và memory cùng lúc.

### 5.5. Pinned memory

`pin_memory=True` yêu cầu DataLoader đưa tensor CPU vào page-locked host memory, thường giúp H2D transfer bất đồng bộ hiệu quả hơn. Pinned memory có giới hạn tài nguyên; dùng quá nhiều có thể ảnh hưởng hệ thống. So sánh cả data wait, transfer và end-to-end step time.

### 5.6. CPU preprocessing và collation

Nếu muốn đo riêng preprocessing, đặt timer bên trong dataset transform hoặc collate function và ghi thời gian theo sample/batch. Cần cẩn thận với multiprocessing: log/aggregation từ nhiều worker có thể tạo overhead và đồng hồ ở các process khác nhau. Có thể dùng sampled instrumentation hoặc benchmark transform trên một tập sample cố định.

### 5.7. Đo storage/I/O riêng

Đọc dữ liệu từ local SSD, network filesystem, object storage hoặc database có profile rất khác nhau. Để đo I/O thuần, dùng một workload đọc cố định và xác định cold/warm cache. Đừng gán toàn bộ `next(iterator)` time cho storage vì nó còn bao gồm decode, augmentation, queueing và IPC.

### 5.8. Data starvation

GPU có thể rảnh giữa các iteration khi batch chưa sẵn sàng. Dấu hiệu:

- DataLoader wait time tăng hoặc có tail latency lớn.
- GPU utilization thấp trong khi CPU worker bận.
- Step time có khoảng trống dài trước compute kernels.
- Tăng batch size hoặc cache dữ liệu làm throughput thay đổi đáng kể.

Kết hợp wait-time measurement với profiler timeline để xác nhận GPU thực sự chờ dữ liệu.

### 5.9. Synthetic data control

Thay DataLoader bằng tensor đã nằm sẵn trên GPU để đo trần compute throughput. So sánh với end-to-end loader:

- Synthetic nhanh, real data chậm: nghi ngờ input pipeline.
- Cả hai đều chậm: nghi ngờ model/compute/optimizer hoặc phần cứng.
- Chỉ một vài batch chậm: kiểm tra biến thiên kích thước, decode, cache miss hoặc outlier sample.

Synthetic control không thay thế benchmark production data; nó giúp khoanh vùng nguyên nhân.

### 5.10. Đo theo epoch

Đo thời gian epoch từ trước khi iterator bắt đầu đến khi hết batch. Nếu worker startup, validation hoặc checkpoint thuộc workload thực tế, quyết định rõ có tính chúng vào hay không. Với dataset có batch cuối nhỏ hơn, ghi `drop_last` và số sample thực tế.

## 6. Đo host-to-device transfer

### 6.1. Đo transfer bằng CUDA events

Ví dụ một tensor CPU đã ở pinned memory:

~~~python
def measure_h2d_ms(cpu_tensor, device="cuda", repeats=50):
    if not cpu_tensor.is_pinned():
        raise ValueError("Use a pinned CPU tensor for this async example")

    samples = []
    for _ in range(5):
        _ = cpu_tensor.to(device, non_blocking=True)
    torch.cuda.synchronize()

    for _ in range(repeats):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)
        start.record()
        gpu_tensor = cpu_tensor.to(device, non_blocking=True)
        end.record()
        end.synchronize()
        samples.append(start.elapsed_time(end))

    return samples
~~~

Phép đo này phản ánh transfer được xếp vào stream đang ghi events. Trong workload thật, copy có thể overlap compute trên stream khác; vì vậy transfer time cô lập không nhất thiết là phần thời gian cộng thêm vào mỗi training step.

### 6.2. Pinned và pageable memory

Pageable memory có thể cần staging qua pinned memory trước khi copy; pinned memory cho phép DMA transfer hiệu quả hơn và hỗ trợ async transfer. So sánh phải dùng cùng tensor shape/dtype/device và đo cả chi phí pinning nếu pinning diễn ra trong workload.

### 6.3. Non-blocking transfer

`non_blocking=True` cho phép PyTorch yêu cầu transfer bất đồng bộ khi điều kiện hỗ trợ. Nó không bảo đảm mọi transfer luôn overlap hoặc hoàn tất trước khi tensor được sử dụng. Stream ordering và dependencies vẫn quyết định tính đúng đắn.

### 6.4. Transfer của batch lồng nhau

Batch có thể là tuple/dict gồm input, label, lengths và metadata. Cần chuyển toàn bộ tensor cần cho model, nhưng không chuyển object Python không cần thiết. Đo helper chuyển batch theo đúng cấu trúc thực tế thay vì chỉ đo một tensor đại diện.

### 6.5. Tách transfer khỏi DataLoader wait

Để đo riêng H2D, trước hết lấy batch từ loader rồi mới bắt đầu event timing transfer. Nếu timer bắt đầu trước `next(iterator)`, kết quả sẽ trộn data wait và transfer. Ngược lại, end-to-end timing nên bao gồm cả hai.

### 6.6. Copy/compute overlap

Một pipeline có thể copy batch \(n+1\) trên copy stream trong khi compute batch \(n\) trên compute stream. Trong trường hợp này:

\[
T_{\mathrm{step}}\ne
T_{\mathrm{copy}}+T_{\mathrm{compute}}
\]

vì hai giai đoạn có thể chạy đồng thời. Dùng profiler timeline hoặc end-to-end throughput để đánh giá overlap thực tế.

### 6.7. Transfer bandwidth

Nếu tensor có \(S\) bytes và transfer time là \(t\) giây:

\[
\operatorname{bandwidth}=\frac{S}{t}.
\]

Ghi rõ dùng GB/s theo hệ thập phân hay GiB/s theo hệ nhị phân. Tính bytes từ dtype và shape thực tế; với batch nhiều tensor, cộng kích thước các tensor được transfer.

### 6.8. Device-to-host transfer

Copy output/metric từ GPU về CPU cũng có thể đồng bộ. Gọi `.item()` thường buộc host chờ giá trị scalar sẵn sàng. Nếu logging mỗi iteration, overhead có thể ảnh hưởng throughput. Có thể gom metrics và đồng bộ ít thường xuyên hơn nếu phù hợp.

## 7. Đo forward và loss

### 7.1. Chuẩn bị workload

Để đo forward thuần:

- Đưa input lên device trước khi bắt đầu timer.
- Chọn model train/eval mode phù hợp câu hỏi.
- Dùng đúng dtype/precision và memory format.
- Warm-up model với cùng shape.
- Không tính DataLoader wait hoặc H2D transfer vào forward timing.

### 7.2. CUDA event cho forward

~~~python
def measure_forward_ms(model, inputs, repeats=50):
    model.eval()
    for _ in range(10):
        _ = model(inputs)
    torch.cuda.synchronize()

    times = []
    for _ in range(repeats):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)
        start.record()
        _ = model(inputs)
        end.record()
        end.synchronize()
        times.append(start.elapsed_time(end))
    return times
~~~

Đoạn này đo inference-style forward ở eval mode. Để đo training forward, cần đặt model ở train mode và giữ các thiết lập như autocast, dropout, BatchNorm đúng với training workload.

### 7.3. Gradient tracking

`torch.no_grad()` và `torch.inference_mode()` giảm chi phí lưu autograd metadata, nên chỉ dùng khi đo inference. Training forward phải tạo graph để backward; nếu benchmark forward training, không vô tình tắt gradient tracking.

### 7.4. Đo loss riêng

Nếu output đã được tính, đo loss trên output/target đã nằm trên device. Với CUDA, dùng event pair quanh loss operation. Loss có reduction, masking, sequence packing hoặc nhiều terms có thể có chi phí khác nhau; báo shape và reduction mode.

### 7.5. Gộp forward và loss

Trong training step thực tế, forward và loss thường được gọi liên tiếp. Có thể đo riêng để định vị chi phí, sau đó đo gộp để xác nhận overhead tổng. Không cộng số đo microbenchmark nếu mỗi lần đo có setup/synchronization khác nhau.

### 7.6. Dynamic shapes

Sequence length, image resolution hoặc graph size thay đổi có thể làm thời gian forward thay đổi đáng kể. Báo phân phối shape hoặc benchmark các buckets riêng. Nếu padding làm batch shape cố định, ghi tỷ lệ padding vì nó ảnh hưởng compute thực tế.

### 7.7. Model mode và operator behavior

Train/eval mode có thể đổi BatchNorm, Dropout và các đường code khác. CuDNN autotuning, fused kernels hoặc graph compilation cũng phụ thuộc shape và mode. Benchmark phải khớp workload đang cần tối ưu.

## 8. Đo backward và optimizer step

### 8.1. Backward cần forward graph mới

Một computation graph thường chỉ backward một lần nếu không giữ graph. Vì vậy, mỗi repeat backward cần tạo forward/loss mới hoặc dùng một graph được thiết kế cho repeated backward. Không đo lặp `loss.backward()` trên cùng graph mà không tái tạo graph.

### 8.2. Đo backward

~~~python
def measure_backward_ms(model, inputs, targets, loss_fn, repeats=50):
    model.train()
    times = []
    for _ in range(10):
        model.zero_grad(set_to_none=True)
        output = model(inputs)
        loss = loss_fn(output, targets)
        loss.backward()

    torch.cuda.synchronize()
    for _ in range(repeats):
        model.zero_grad(set_to_none=True)
        output = model(inputs)
        loss = loss_fn(output, targets)

        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)
        start.record()
        loss.backward()
        end.record()
        end.synchronize()
        times.append(start.elapsed_time(end))
    return times
~~~

Ở đây forward/loss nằm ngoài event interval; gradient zeroing cũng nằm ngoài. Đây là backward-only measurement, nhưng vẫn cần forward graph mới cho mỗi repeat.

### 8.3. Đo forward + loss + backward

Để đo training compute trước optimizer:

~~~python
start.record()
optimizer.zero_grad(set_to_none=True)
output = model(inputs)
loss = loss_fn(output, targets)
loss.backward()
end.record()
end.synchronize()
compute_ms = start.elapsed_time(end)
~~~

Ranh giới trên bao gồm zero-grad, forward, loss và backward. Ghi rõ điều đó; không gọi nó là backward time.

### 8.4. Optimizer step cần gradients hợp lệ

Optimizer step phải có gradient đã tính và optimizer state ở trạng thái hợp lệ. Nếu benchmark step riêng, tạo gradients trước timer. Có thể dùng cùng gradient tensor qua các repeats để đo update cost, nhưng optimizer state/parameter sẽ thay đổi; nếu cần so sánh chính xác cùng state, khôi phục snapshot giữa repeats hoặc dùng benchmark harness riêng.

### 8.5. Đo optimizer step

~~~python
def measure_optimizer_ms(optimizer, model, inputs, targets, loss_fn, repeats=50):
    # Prepare one valid gradient set before timing.
    model.zero_grad(set_to_none=True)
    loss_fn(model(inputs), targets).backward()
    torch.cuda.synchronize()

    times = []
    for _ in range(repeats):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)
        start.record()
        optimizer.step()
        end.record()
        end.synchronize()
        times.append(start.elapsed_time(end))
    return times
~~~

Mỗi lần `step()` cập nhật parameters và state, nên các repeat không còn cùng initial state. Với optimizer có behavior phụ thuộc gradient sparsity/step count, benchmark riêng cần mô tả rõ. End-to-end training loop vẫn là phép đo cuối cùng.

### 8.6. Zero-grad time

Có thể đo riêng `optimizer.zero_grad(set_to_none=True)` hoặc `model.zero_grad(...)`. `set_to_none=True` tránh ghi zero vào từng gradient buffer và có thể giảm memory traffic; nó cũng làm trạng thái gradient thành `None` cho đến khi backward tạo gradient mới. So sánh cùng setting.

### 8.7. Gradient clipping

`clip_grad_norm_` hoặc các bước gradient scaling/unscaling trong AMP có chi phí. Nếu training workload thực tế dùng chúng, đo chúng riêng hoặc tính vào backward/update preparation. Không bỏ qua chúng khi so sánh tổng training step.

### 8.8. AMP và GradScaler

Automatic mixed precision có thể thêm autocast context và GradScaler operations. Trong AMP, optimizer step có thể bị skip nếu gradient overflow. Ghi dtype, scaler settings và số step thực sự được cập nhật. Đo steady-state với cùng precision mode.

### 8.9. Optimizer variants

SGD, AdamW, fused AdamW và foreach implementations có chi phí khác nhau. So sánh cùng parameter groups, weight decay, state initialization và gradient dtype. Nếu benchmark fused optimizer, ghi phiên bản PyTorch/CUDA và hardware support.

### 8.10. Memory bandwidth và parameter count

Optimizer thường đọc/ghi parameters, gradients và state tensors. Với model lớn, thời gian có thể bị giới hạn bởi memory bandwidth hơn là arithmetic throughput. Báo số parameters, optimizer states và dtype để người đọc hiểu quy mô workload.

## 9. Đo training step và end-to-end throughput

### 9.1. Một training step đầy đủ

Training step thông thường:

~~~python
def train_step(model, optimizer, inputs, targets, loss_fn):
    optimizer.zero_grad(set_to_none=True)
    predictions = model(inputs)
    loss = loss_fn(predictions, targets)
    loss.backward()
    optimizer.step()
    return loss
~~~

Đo riêng từng stage giúp định vị chi phí; đo hàm trên phản ánh phần training compute nhưng chưa bao gồm DataLoader và transfer nếu input đã ở device.

### 9.2. End-to-end benchmark

~~~python
import time
import torch


def benchmark_training_loop(
    model, optimizer, loader, loss_fn, device,
    warmup_steps=20, measured_steps=200,
):
    model.train()
    iterator = iter(loader)

    # Warm-up: includes loader, transfer and optimizer state initialization.
    for _ in range(warmup_steps):
        try:
            inputs, targets = next(iterator)
        except StopIteration:
            iterator = iter(loader)
            inputs, targets = next(iterator)
        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)
        train_step(model, optimizer, inputs, targets, loss_fn)

    torch.cuda.synchronize(device)
    start = time.perf_counter()
    total_samples = 0
    completed_steps = 0

    for _ in range(measured_steps):
        try:
            inputs, targets = next(iterator)
        except StopIteration:
            iterator = iter(loader)
            inputs, targets = next(iterator)

        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)
        train_step(model, optimizer, inputs, targets, loss_fn)
        total_samples += int(inputs.shape[0])
        completed_steps += 1

    # One synchronization closes the whole measured interval.
    torch.cuda.synchronize(device)
    elapsed = time.perf_counter() - start

    return {
        "elapsed_seconds": elapsed,
        "steps": completed_steps,
        "samples": total_samples,
        "seconds_per_step": elapsed / completed_steps,
        "samples_per_second": total_samples / elapsed,
    }
~~~

Đây là throughput benchmark với một synchronization trước và sau vùng đo. Nó bao gồm thời gian chờ batch, transfer, CPU dispatch, GPU compute và optimizer. Nó không đồng bộ sau từng step, nên giữ được phần lớn overlap tự nhiên của pipeline. Code giả định CUDA device; với CPU, bỏ các lệnh CUDA synchronization.

### 9.3. Đo số sample thực tế

Không tính `batch_size * steps` nếu batch cuối nhỏ hơn hoặc dataset có batch variable-length. Dùng số sample thực tế. Với NLP, có thể báo tokens/second và số non-padding tokens; với graph, báo graphs/second hoặc nodes/edges processed.

### 9.4. Warm-up và measured window

Warm-up phải dùng cùng batch shapes, precision, optimizer và pipeline. Nếu measured window đi qua epoch boundary, iterator restart có thể tạo startup cost; quyết định có tính chi phí đó theo workload thực tế. Nếu muốn steady-state thuần, dùng `persistent_workers` và đo sau khi iterator đã ổn định.

### 9.5. Per-step latency trong loop

Ghi timer CPU quanh từng step mà không synchronize sẽ chỉ đo enqueue/host overhead. Nếu cần latency GPU per step, dùng CUDA events; nhưng không đồng bộ mỗi step trong throughput benchmark chính. Có thể thu events theo một số step mẫu rồi đồng bộ sau.

### 9.6. Training step time và optimizer updates

Gradient accumulation có nhiều microbatches cho một optimizer update. Báo cả:

- Microbatch latency.
- Optimizer update latency.
- Samples/tokens trên mỗi update.
- End-to-end samples/second.

Nếu chỉ báo step time, cần định nghĩa “step” là microbatch hay optimizer update.

### 9.7. Gradient accumulation

Khi accumulation \(K\) microbatches:

\[
T_{\mathrm{update}}\approx
\sum_{k=1}^{K}T_{\mathrm{microbatch},k}
+T_{\mathrm{optimizer}}.
\]

Đây là tổng thời gian tuần tự nếu không có overlap giữa các microbatches. Throughput phải tính trên tổng samples/tokens đã tích lũy, không lấy một microbatch time làm optimizer-update time.

### 9.8. Distributed training

Với DDP/FSDP, training step còn có communication, gradient synchronization, parameter all-gather/reduce-scatter và rank stragglers. Đo end-to-end trên tất cả ranks; đồng bộ trước/sau benchmark phù hợp và báo max/critical-path time giữa ranks, không chỉ average rank time.

### 9.9. Epoch time

Epoch time phản ánh toàn bộ workload qua dataset, gồm batch cuối, iterator behavior, scheduler, validation/checkpoint nếu được tính. Báo số batches và samples, `drop_last`, worker persistence và có hay không warm-up. Với iterable dataset, xác định rõ số bước dừng.

### 9.10. Vì sao tổng stage time có thể lớn hơn step time?

Stage microbenchmarks thường đo từng phần trong isolation và đồng bộ ở ranh giới. Pipeline thật có thể overlap data loading, H2D và compute. Do đó tổng các isolated times có thể lớn hơn end-to-end wall time; điều này không phải lỗi số học mà phản ánh concurrency.

## 10. CUDA event helpers và stage-level benchmark

### 10.1. Helper đo một CUDA stage

~~~python
def cuda_event_samples(fn, warmup=10, repeats=50, device="cuda"):
    for _ in range(warmup):
        fn()
    torch.cuda.synchronize(device)

    events = []
    for _ in range(repeats):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)
        start.record()
        fn()
        end.record()
        events.append((start, end))

    events[-1][1].synchronize()
    return [start.elapsed_time(end) for start, end in events]
~~~

Helper enqueue nhiều cặp event trước khi chờ event cuối, giảm host synchronization lặp lại. Các operation được đưa vào cùng stream theo thứ tự. `fn` phải an toàn khi chạy lặp; nếu nó cập nhật model/optimizer, state sẽ thay đổi qua warm-up và repeats.

### 10.2. Đo forward

~~~python
model.eval()
forward_times = cuda_event_samples(
    lambda: model(inputs),
    warmup=20,
    repeats=100,
)
~~~

Đảm bảo `inputs` đã ở device và giữ nguyên shape. Nếu muốn đo training forward, bật `model.train()` và giữ autograd graph như training thực tế.

### 10.3. Đo loss

~~~python
loss_times = cuda_event_samples(
    lambda: loss_fn(predictions, targets),
    warmup=20,
    repeats=100,
)
~~~

`predictions` và `targets` phải được chuẩn bị trước, cùng device và dtype phù hợp. Nếu loss function có state hoặc randomness, kiểm soát chúng.

### 10.4. Đo backward

Backward không thể lặp trên cùng graph mặc định. Dùng một hàm stage tạo forward/loss mới rồi đo backward; nhưng nếu event bắt đầu sau forward, phải tạo graph trước event và gọi backward trong event interval:

~~~python
def one_backward():
    model.zero_grad(set_to_none=True)
    output = model(inputs)
    loss = loss_fn(output, targets)
    loss.backward()


backward_step_times = cuda_event_samples(
    one_backward, warmup=10, repeats=50
)
~~~

Đoạn này thực tế bao gồm zero-grad, forward, loss và backward. Nếu cần backward-only, tạo graph trước khi ghi start event như ví dụ ở mục 8.2.

### 10.5. Đo optimizer

Chuẩn bị gradients trước khi gọi helper. Tuy nhiên, `optimizer.step()` thay đổi parameters và state qua mỗi repeat; hãy ghi rõ đây là repeated update timing, hoặc khôi phục snapshot nếu cần so sánh cùng initial state.

### 10.6. Đồng bộ và event lifetime

Giữ references đến start/end events cho đến khi kết quả được đọc. Chờ event cuối trong cùng stream đảm bảo các event trước đó trong stream đã hoàn tất. Nếu dùng nhiều streams, tạo event dependencies rõ ràng và không giả định stream khác đã hoàn tất.

### 10.7. Event resolution và rất ngắn operations

Operation cực ngắn có thể gần độ phân giải/overhead của event timing. Đo một chuỗi nhiều lần operation trong cùng event pair rồi chia cho số lần lặp, hoặc dùng profiler phù hợp. Đừng diễn giải vài microseconds khác biệt từ một sample như cải thiện chắc chắn.

### 10.8. CPU timing helper

~~~python
import time


def wall_clock_samples(fn, warmup=10, repeats=50):
    for _ in range(warmup):
        fn()

    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - start)
    return samples
~~~

Helper này phù hợp CPU-bound function hoặc function đã tự đồng bộ. Nếu `fn` chỉ enqueue CUDA operations, kết quả không phải GPU completion time. Với CUDA, dùng event hoặc đồng bộ có chủ đích.

## 11. Profiling để tìm bottleneck

### 11.1. Khi nào dùng profiler?

Dùng profiler sau khi benchmark đã xác nhận có bottleneck hoặc biến thiên bất thường. Profiler có overhead; không dùng trace dài làm benchmark throughput chính. Thu một cửa sổ ngắn, đại diện cho steady state.

### 11.2. torch.profiler

PyTorch profiler có thể thu CPU/CUDA activities, operator shapes, memory và stack traces:

~~~python
from torch.profiler import (
    profile, ProfilerActivity, record_function,
)

activities = [ProfilerActivity.CPU]
if torch.cuda.is_available():
    activities.append(ProfilerActivity.CUDA)

with profile(
    activities=activities,
    record_shapes=True,
    profile_memory=True,
) as prof:
    for step, (inputs, targets) in enumerate(loader):
        with record_function("data_to_device"):
            inputs = inputs.to(device, non_blocking=True)
            targets = targets.to(device, non_blocking=True)

        with record_function("forward_and_loss"):
            predictions = model(inputs)
            loss = loss_fn(predictions, targets)

        with record_function("backward"):
            optimizer.zero_grad(set_to_none=True)
            loss.backward()

        with record_function("optimizer_step"):
            optimizer.step()

        prof.step()
        if step + 1 >= 10:
            break

print(prof.key_averages().table(
    sort_by="self_cuda_time_total", row_limit=20
))
~~~

Đoạn code minh họa trace ngắn. Trong profiler output, xem cả self time và total time; operator cha có thể bao gồm thời gian của các operator con. Nếu chạy CPU-only, cột CUDA không có ý nghĩa.

### 11.3. Profiler schedule

Với workload dài, dùng schedule gồm wait, warmup và active windows để bỏ phần startup:

~~~python
from torch.profiler import schedule

prof_schedule = schedule(
    wait=2, warmup=2, active=4, repeat=1
)
~~~

Kết hợp schedule với `on_trace_ready` để ghi trace. Số bước active cần đủ đại diện nhưng không quá dài gây overhead và file trace lớn.

### 11.4. record_function ranges

Đặt `record_function` quanh data transfer, forward/loss, backward, optimizer và logging để dễ đọc timeline. Tên range cần ổn định giữa các runs. Range Python giúp phân loại vùng code, nhưng không tự tách mọi CUDA kernel nếu operation được enqueue bất đồng bộ.

### 11.5. Timeline

Timeline giúp nhận diện:

- GPU idle trước khi batch đến.
- CPU launch gaps giữa kernels.
- H2D transfer không overlap compute.
- Synchronization hoặc `.item()` làm host block.
- Một kernel dài chi phối step.
- Communication gaps trong distributed training.

Tìm critical path, không chỉ operator có tổng self time lớn nhất.

### 11.6. Self time và total time

- **Self time:** thời gian trực tiếp của operation, không tính children.
- **Total time:** tổng thời gian trong operation và các children.

Không cộng total time của parent và child vì sẽ đếm trùng. Dùng self time để tìm operator trực tiếp tốn thời gian; dùng total time để hiểu nhóm operation.

### 11.7. CPU/GPU activity correlation

CPU operator có thể enqueue CUDA kernel rồi kết thúc nhanh. GPU kernel chạy sau đó. Ghép timeline CPU/GPU để biết CPU có cấp công việc đủ nhanh không, thay vì chỉ nhìn CPU operator time.

### 11.8. Memory profiling

`profile_memory=True` giúp quan sát allocation/deallocation và memory usage theo operator. Memory profiling có overhead và không thay thế peak memory measurement riêng. Nếu thay đổi memory behavior, benchmark lại vì allocator/cache có thể làm timing khác.

### 11.9. Nsight và profiler cấp hệ thống

Khi cần phân tích sâu kernel, stream, PCIe/NVLink hoặc GPU utilization, có thể dùng NVIDIA Nsight Systems/Compute nếu môi trường hỗ trợ. System profiler cho timeline rộng; kernel profiler cho counters và bottleneck bên trong kernel. Chọn công cụ theo câu hỏi, không thu trace nặng hơn mức cần thiết.

### 11.10. Profiler không phải benchmark cuối

Profiler instrumentation làm thay đổi timing. Sau khi tìm bottleneck và sửa code, chạy lại benchmark không bật profiler để xác nhận speedup end-to-end.

## 12. Thống kê latency và throughput

### 12.1. Không chỉ báo một sample

Timing có thể biến động do scheduler, cache, worker queue, GPU clocks và background tasks. Thu nhiều samples sau warm-up. Một lần đo duy nhất không đủ để khẳng định implementation nhanh hơn.

### 12.2. Mean và median

- Mean nhạy với outliers và phản ánh tổng chi phí trung bình.
- Median (p50) mô tả sample ở giữa, ít nhạy outliers hơn.

Với training throughput ổn định, mean/median step time đều hữu ích. Với latency nhạy tail, cần báo p90/p95/p99.

### 12.3. Percentiles

Sắp xếp samples tăng dần \(t_{(1)}\le\cdots\le t_{(N)}\). Percentile \(p\) là giá trị tại vị trí gần \(pN\), theo một convention interpolation được chọn. Báo convention hoặc dùng thư viện thống kê chuẩn để tránh khác biệt giữa implementations.

### 12.4. Độ phân tán

Báo standard deviation, interquartile range (IQR) hoặc median absolute deviation (MAD). IQR:

\[
\operatorname{IQR}=P_{75}-P_{25}.
\]

MAD:

\[
\operatorname{MAD}=
\operatorname{median}_i
\left|t_i-\operatorname{median}(t)\right|.
\]

Độ phân tán lớn có thể là dấu hiệu batch shapes thay đổi, storage/cache miss, GPU contention hoặc synchronization không nhất quán.

### 12.5. Speedup

Với baseline time \(T_A\) và optimized time \(T_B\):

\[
\operatorname{speedup}=\frac{T_A}{T_B}.
\]

Speedup lớn hơn 1 nghĩa là B nhanh hơn. Phần trăm giảm thời gian:

\[
\operatorname{reduction}=
\frac{T_A-T_B}{T_A}\times100\%.
\]

Không nhầm speedup với phần trăm giảm thời gian. Giảm 20% thời gian tương ứng speedup \(1/0.8=1.25\times\).

### 12.6. Confidence interval

Nếu cần suy luận về hiệu quả trên nhiều runs, lặp benchmark độc lập và tính confidence interval, có thể dùng bootstrap theo run hoặc sample blocks. Không xem các iterations liên tiếp có tương quan như các quan sát độc lập hoàn toàn.

### 12.7. Warm-up samples và measured samples

Ghi số warm-up iterations, số measured iterations, số repeats độc lập và cách tổng hợp. Không trộn compile/startup samples vào steady-state summary; báo chúng riêng nếu startup là một phần của use case.

### 12.8. Throughput theo workload

Các đơn vị thường dùng:

- Images/second hoặc samples/second.
- Tokens/second, cả non-padding tokens nếu phù hợp.
- Audio seconds processed/second.
- Graphs/second, nodes/second hoặc edges/second.
- Training steps/second và optimizer updates/second.

Chọn đơn vị phản ánh lượng công việc thực sự; batch count không đủ khi batch sizes/sequence lengths khác nhau.

### 12.9. Throughput và latency tail

Throughput cao không đảm bảo p99 latency thấp. DataLoader có thể cung cấp batch nhanh phần lớn thời gian nhưng thỉnh thoảng chậm do I/O. Nếu training loop có deadline hoặc online serving, báo tail percentiles và nguyên nhân outlier.

### 12.10. Ví dụ summary helper

~~~python
import math
import statistics


def summarize_ms(samples):
    values = sorted(float(value) for value in samples)
    if not values:
        raise ValueError("Need at least one timing sample")

    def percentile(p):
        index = max(0, math.ceil(p * len(values)) - 1)
        return values[index]

    return {
        "count": len(values),
        "mean_ms": statistics.fmean(values),
        "median_ms": statistics.median(values),
        "p90_ms": percentile(0.90),
        "p95_ms": percentile(0.95),
        "p99_ms": percentile(0.99),
        "min_ms": values[0],
        "max_ms": values[-1],
    }
~~~

Helper dùng nearest-rank percentile đơn giản, không nội suy. Khi so với công cụ khác, dùng cùng percentile convention.

## 13. Thiết kế benchmark công bằng và có thể tái lập

### 13.1. Khóa workload

Giữ cố định hoặc báo rõ:

- Model architecture và parameter count.
- Batch size, sequence length, image resolution hoặc graph size.
- Dataset/split, sampling order và preprocessing.
- Optimizer, learning rate, parameter groups và gradient accumulation.
- Precision (FP32, BF16, FP16) và autocast/GradScaler.
- Train/eval mode, dropout và normalization behavior.
- Device, number of GPUs và distributed configuration.

### 13.2. Khóa software environment

Ghi phiên bản Python, PyTorch, CUDA runtime, cuDNN, driver, compiler và thư viện data pipeline. Kernel dispatch hoặc fused implementations có thể thay đổi giữa các versions.

### 13.3. Phần cứng và tải nền

Ghi CPU model/core count, RAM, storage, GPU model/memory, interconnect và power mode. Đóng các workload cạnh tranh hoặc ghi nhận tải nền. Không so một run trên GPU rảnh với run khác trên GPU đang chia sẻ.

### 13.4. Cùng trạng thái khởi tạo

Để so optimizer hoặc training changes, dùng cùng seed và initial weights/optimizer state khi phù hợp. Nếu mỗi phương án cần warm-up cập nhật parameters, khôi phục checkpoint trước measured window hoặc tạo independent copies.

### 13.5. So sánh một biến tại một thời điểm

Thay một yếu tố như `num_workers`, pinned memory, batch size hoặc optimizer implementation trong mỗi ablation. Nếu thay nhiều yếu tố cùng lúc, không thể quy speedup cho một thay đổi cụ thể.

### 13.6. Không tối ưu một stage làm hại stage khác

Tăng worker count có thể giảm data wait nhưng làm CPU contention tăng. Tăng batch size có thể tăng throughput nhưng tăng memory/latency. Fused optimizer có thể giảm update time nhưng tăng compilation/startup. Luôn kiểm tra end-to-end metric và giới hạn tài nguyên.

### 13.7. Amdahl's law

Nếu phần được tối ưu chiếm fraction \(p\) tổng thời gian và được tăng tốc \(s\) lần, speedup tối đa theo mô hình tuần tự:

\[
S=\frac{1}{(1-p)+p/s}.
\]

Ví dụ data loading chiếm 40% thời gian; nếu tối ưu nó nhanh gấp đôi:

\[
S=\frac{1}{0.6+0.4/2}
=\frac1{0.8}=1.25.
\]

Tổng workload chỉ nhanh hơn 1.25 lần theo mô hình này. Trong pipeline có overlap, cần đo end-to-end thay vì áp dụng phân rã tuần tự một cách máy móc.

### 13.8. Lựa chọn số repeats

Benchmark dài đủ để giảm nhiễu nhưng không quá dài đến mức thay đổi nhiệt độ, cache hoặc trạng thái workload. Thực hiện vài independent runs, báo cả within-run và between-run variability.

### 13.9. Kiểm tra correctness trước timing

Trước khi so tốc độ, xác nhận:

- Output/gradient tương đương trong tolerance phù hợp.
- Số optimizer updates và samples giống nhau.
- Không có batch bị bỏ ngoài dự kiến.
- Không có AMP overflow/optimizer skip khác biệt ngoài protocol.
- Không thay đổi loss reduction hoặc preprocessing.

Một implementation nhanh hơn do bỏ tính toán hoặc xử lý ít dữ liệu hơn không phải speedup tương đương.

### 13.10. Báo cáo tối thiểu

Một benchmark report nên ghi:

| Nhóm | Thông tin |
| --- | --- |
| Workload | Model, input shapes, batch size, sample/token count |
| Pipeline | DataLoader settings, preprocessing, pinned memory |
| Compute | Forward/loss/backward/optimizer boundaries |
| Timing | Clock/event method, warm-up, repeats, synchronization |
| Hardware | CPU, RAM, GPU, storage, interconnect |
| Software | PyTorch, CUDA, driver và library versions |
| Results | Mean/median/p95, throughput, speedup, variability |
| Correctness | Output/gradient check, updates, samples processed |

### 13.11. Kết luận theo evidence

Kết luận nên nêu stage nào là bottleneck, metric nào cải thiện, mức cải thiện end-to-end, workload/phần cứng và độ biến thiên. Tránh khẳng định “GPU nhanh hơn” nếu chỉ đo một kernel trên một shape.

## 14. Ví dụ phân tích bottleneck

### 14.1. Số đo minh họa

Giả sử một benchmark diagnostic cho batch cố định thu được:

| Giai đoạn cô lập | Thời gian trung vị |
| --- | ---: |
| DataLoader wait | 7.0 ms |
| H2D transfer | 1.2 ms |
| Forward | 5.0 ms |
| Loss | 0.4 ms |
| Backward | 9.0 ms |
| Optimizer step | 1.8 ms |

Các số liệu là giả định để minh họa cách đọc kết quả, không phải benchmark thực tế. Tổng isolated stage times là 24.4 ms; end-to-end step có thể thấp hơn nếu data loading/transfer overlap compute hoặc cao hơn nếu còn CPU overhead, logging và synchronization.

### 14.2. Đặt giả thuyết

Backward là stage compute dài nhất trong số đo cô lập; data wait cũng đáng chú ý. Thay vì tối ưu cả hai cùng lúc, đo end-to-end với synthetic data để xác định input pipeline có đang giới hạn throughput hay không.

### 14.3. So sánh real và synthetic input

Nếu synthetic input làm throughput tăng mạnh, data pipeline có thể là bottleneck. Nếu throughput gần như không đổi, ưu tiên profiling forward/backward/optimizer. Kết quả cần xác nhận bằng profiler timeline và workload thực tế.

### 14.4. Đọc timeline

Nếu GPU có khoảng idle trước mỗi batch, điều tra DataLoader wait/CPU preprocessing. Nếu GPU luôn bận và kernels kéo dài, điều tra compute/memory bandwidth. Nếu copy và compute nối tiếp dù có pinned memory, xem stream dependencies và khả năng overlap.

### 14.5. Chọn thay đổi

Tùy kết quả, có thể:

- Tăng/giảm worker count và prefetch.
- Cache hoặc chuyển định dạng dữ liệu để giảm decode.
- Dùng pinned memory và non-blocking transfer.
- Thay đổi batch size hoặc precision.
- Dùng fused/foreach optimizer nếu phù hợp.
- Giảm Python overhead hoặc dùng compilation khi có lợi.

Mỗi thay đổi cần benchmark lại cả stage và end-to-end throughput.

### 14.6. Tính speedup

Giả sử end-to-end step time giảm từ 20 ms xuống 17 ms:

\[
\operatorname{speedup}=\frac{20}{17}\approx1.176\times,
\]

\[
\operatorname{reduction}=
\frac{20-17}{20}\times100\%=15\%.
\]

Đây là cải thiện 15% về step time, tương ứng throughput tăng khoảng 17.6% nếu số samples mỗi step giữ nguyên.

### 14.7. Tránh kết luận từ stage đơn lẻ

Nếu optimizer step giảm từ 1.8 ms xuống 0.9 ms nhưng end-to-end step chỉ giảm 0.2 ms, phần optimizer không nằm trên critical path ở mức tương ứng hoặc các giai đoạn khác chi phối. Báo cả isolated stage improvement lẫn end-to-end result.

### 14.8. Khi bottleneck thay đổi

Sau khi tăng tốc data pipeline, backward có thể trở thành bottleneck mới. Đây là điều bình thường: tối ưu một stage làm tỷ trọng các stage còn lại thay đổi. Đo lại sau mỗi thay đổi lớn thay vì tiếp tục tối ưu bottleneck cũ.

## 15. Bài tập và checklist đo thời gian

Các số liệu dưới đây là giả định để luyện tính toán và thiết kế benchmark, không phải kết quả đo trên thiết bị thực tế.

### Bài 1 — Throughput

Một training loop xử lý 256 samples trong 0.8 giây.

1. Tính throughput samples/second.
2. Nếu step time giảm còn 0.64 giây với cùng batch size, throughput mới là bao nhiêu?

### Bài 2 — CUDA asynchronous timing

Một người đo bằng `perf_counter()` quanh `output = model(inputs)` trên GPU và thu được 0.4 ms. Sau khi gọi `torch.cuda.synchronize()` ở cuối đoạn, wall time là 8.4 ms.

1. Vì sao hai kết quả khác nhau?
2. Phép đo nào gần với GPU completion wall time hơn?
3. Vì sao không nên synchronize sau mỗi step trong throughput benchmark?

### Bài 3 — CUDA events

Một event pair báo 6.2 ms cho forward. Host wall time của cùng đoạn là 7.5 ms sau khi đồng bộ.

1. Nêu các loại overhead có thể tạo chênh lệch.
2. Event time có bao gồm CPU preprocessing trước forward không?
3. Cần đặt event ở đâu nếu muốn đo cả H2D transfer?

### Bài 4 — DataLoader

Thời gian `next(iterator)` có median 2 ms nhưng p95 là 25 ms.

1. Điều gì có thể gây tail latency?
2. Nêu ba cấu hình cần thử.
3. Vì sao chỉ nhìn median có thể bỏ sót data starvation?

### Bài 5 — Phân rã training step

Một diagnostic run cho:

| Stage | Time |
| --- | ---: |
| Data wait | 4 ms |
| H2D | 1 ms |
| Forward + loss | 6 ms |
| Backward | 10 ms |
| Optimizer | 2 ms |

1. Tính tổng isolated stage times.
2. Nêu vì sao không thể mặc định đây là end-to-end step time.
3. Stage nào dài nhất trong số đo cô lập?

### Bài 6 — Speedup và time reduction

Một implementation giảm step time từ 50 ms xuống 40 ms.

1. Tính speedup.
2. Tính phần trăm giảm thời gian.
3. Nếu batch size không đổi, throughput tăng bao nhiêu phần trăm?

### Bài 7 — Amdahl's law

Data loading chiếm 30% tổng thời gian tuần tự. Tối ưu data loading nhanh gấp 3 lần.

1. Tính speedup tổng theo Amdahl's law.
2. Vì sao kết quả thực tế có thể khác trong pipeline overlap?

### Bài 8 — Backward benchmark

Một benchmark gọi `loss.backward()` 100 lần trên cùng một graph mà không đặt `retain_graph=True` và không tạo forward graph mới.

1. Vì sao cách này sai?
2. Đề xuất cách đo backward hợp lệ.
3. Nếu tạo forward graph mới trong mỗi repeat, phép đo stage nào bị bao gồm nếu timer bắt đầu trước forward?

### Bài 9 — Optimizer timing

Optimizer step được đo sau khi tạo gradients một lần, rồi gọi `optimizer.step()` 50 lần.

1. State nào thay đổi qua các repeats?
2. Vì sao timing vẫn hữu ích nhưng cần ghi giới hạn?
3. Làm sao benchmark trên cùng initial state?

### Bài 10 — Profiler

Profiler cho thấy GPU kernels chạy nhanh nhưng có khoảng trống dài giữa các kernels; CPU thread chính thường chờ batch.

1. Bottleneck có khả năng nằm ở đâu?
2. Nêu ba phép đo/kiểm tra tiếp theo.
3. Vì sao không nên chỉ tối ưu kernel?

### Bài 11 — Percentiles

Một bộ timing đã sắp xếp có 10 samples (ms): 4, 4, 5, 5, 5, 6, 6, 7, 8, 20.

1. Tính median.
2. Với nearest-rank, p90 là bao nhiêu?
3. Vì sao mean bị kéo lên bởi sample 20 ms?

### Bài 12 — Thiết kế benchmark công bằng

Bạn so sánh hai optimizer implementation. Liệt kê ít nhất sáu yếu tố cần giữ cố định hoặc báo cáo và ba kiểm tra correctness cần chạy trước khi chấp nhận speedup.

<details>
<summary><strong>Đáp án và gợi ý tự đối chiếu</strong></summary>

**Bài 1.** Throughput \(=256/0.8=\boxed{320}\) samples/s. Với 0.64 s, throughput \(=256/0.64=\boxed{400}\) samples/s.

**Bài 2.** CUDA calls thường enqueue bất đồng bộ; timer dừng trước khi GPU hoàn tất nên 0.4 ms gần host dispatch time. Synchronize cuối chờ công việc hoàn tất, nên 8.4 ms gần wall-clock completion hơn. Synchronize mỗi step phá overlap và làm throughput thấp giả tạo so với pipeline thật.

**Bài 3.** Chênh lệch có thể do Python dispatch, host scheduling, synchronization và các operation ngoài event interval. Event quanh forward không gồm CPU preprocessing trước forward. Muốn đo H2D, ghi start event trước transfer và end event sau transfer trên stream phù hợp, rồi chờ end event.

**Bài 4.** Tail có thể do storage/cache miss, worker scheduling, decode/augmentation outlier, IPC hoặc worker contention. Thử num_workers, prefetch_factor, persistent_workers, cache/data format và pin_memory. Median không phản ánh các lần chờ hiếm nhưng rất dài.

**Bài 5.** Tổng isolated times \(=4+1+6+10+2=\boxed{23}\) ms. Pipeline có thể overlap data loading/transfer với compute, hoặc có CPU/logging overhead chưa tính; do đó tổng không mặc định bằng end-to-end. Backward dài nhất với 10 ms.

**Bài 6.** Speedup \(=50/40=\boxed{1.25\times}\). Time reduction \(=(50-40)/50=\boxed{20\%}\). Throughput mới tăng \(1.25-1=\boxed{25\%}\).

**Bài 7.** \(S=1/((1-0.3)+0.3/3)=1/(0.8)=\boxed{1.25\times}\). Pipeline overlap, queueing và critical path khiến phân rã tuần tự không mô tả chính xác end-to-end time.

**Bài 8.** Autograd graph mặc định được giải phóng sau backward đầu tiên; lần tiếp theo sẽ báo lỗi vì graph đã được giải phóng. Mỗi repeat cần tạo forward/loss graph mới, hoặc dùng graph-retention có chủ đích. Nếu timer bắt đầu trước forward, phép đo bao gồm forward, loss và backward.

**Bài 9.** Parameters và optimizer states như momentum/variance thay đổi qua mỗi step. Timing vẫn cho repeated-update cost trong trạng thái tiến triển, nhưng không so sánh cùng initial state. Có thể snapshot/restore model và optimizer state cho mỗi repeat hoặc dùng independent copies.

**Bài 10.** Có khả năng input pipeline/CPU dispatch làm GPU starvation. Đo next(iterator) wait distribution, thử synthetic input trên GPU và xem profiler CPU/GPU timeline; kiểm tra worker/preprocessing/prefetch. Kernel optimization không giải quyết khoảng idle do thiếu batch.

**Bài 11.** Median \(=(5+6)/2=\boxed{5.5}\) ms. Nearest-rank p90 ở vị trí \(\lceil0.9\times10\rceil=9\), bằng \(\boxed8\) ms. Sample 20 ms là outlier lớn nên kéo mean lên dù median ít thay đổi.

**Bài 12.** Giữ model/parameters, optimizer groups/hyperparameters, gradients, dtype, device, software versions, warm-up, repeats, batch/workload, synchronization và hardware load. Correctness: xác nhận update/output tương đương trong tolerance; số updates và samples giống nhau; không có NaN/Inf/AMP skips bất thường; state initialization tương đương.

</details>

### Checklist trước khi công bố timing

- [ ] Đã xác định rõ start/end của từng stage.
- [ ] Đã phân biệt CPU wall time với GPU event time.
- [ ] CUDA workload được warm-up trước measured window.
- [ ] Đồng bộ trước/sau chỉ ở ranh giới cần thiết.
- [ ] Không synchronize mỗi step trong throughput benchmark chính.
- [ ] DataLoader wait được đo riêng với H2D transfer.
- [ ] Forward, loss, backward và optimizer có định nghĩa ranh giới rõ.
- [ ] Backward repeats tạo graph mới.
- [ ] Optimizer timing có gradients hợp lệ và ghi rõ state behavior.
- [ ] End-to-end benchmark dùng số samples/tokens thực tế.
- [ ] Profiler trace ngắn, có ranges và không dùng làm timing cuối.
- [ ] Có nhiều timing samples, median và tail percentiles phù hợp.
- [ ] Hardware/software/workload settings được ghi lại.
- [ ] Correctness và số optimizer updates được xác nhận.
- [ ] Speedup được xác nhận bằng end-to-end throughput/latency.

**Kết luận:** Đo thời gian đúng bắt đầu từ việc định nghĩa ranh giới và loại thời gian cần quan sát. CPU wall-clock phù hợp cho DataLoader wait và end-to-end elapsed time; CUDA events phù hợp cho thời gian trên GPU stream; profiler giúp tìm khoảng chờ và operator gây bottleneck. Warm-up, đồng bộ có kiểm soát, thống kê nhiều samples và benchmark end-to-end giúp tránh các kết luận sai do asynchronous execution hoặc pipeline overlap. Chỉ chấp nhận một tối ưu khi correctness được giữ nguyên và cải thiện được xác nhận trên workload thực tế.
