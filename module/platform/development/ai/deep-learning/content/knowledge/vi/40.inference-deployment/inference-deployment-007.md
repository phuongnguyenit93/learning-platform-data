# Đo latency theo phân vị, throughput và mức sử dụng bộ nhớ

Một mô hình có accuracy tốt và số parameters nhỏ chưa chắc phù hợp để triển khai. Hệ thống inference còn phải đáp ứng thời gian phản hồi, lưu lượng requests, giới hạn bộ nhớ và độ ổn định khi tải tăng. Đo một lần forward trên GPU thường không phản ánh trải nghiệm thực tế vì latency còn gồm preprocessing, truyền dữ liệu, scheduling, queueing, postprocessing và serialization.

Ba nhóm chỉ số cơ bản cần được đo cùng nhau:

- **Latency:** thời gian một request hoặc một đơn vị công việc hoàn thành; cần xem phân vị như p50, p90, p95 và p99 để hiểu cả trường hợp điển hình lẫn tail latency.
- **Throughput:** số requests, samples hoặc tokens được xử lý trong một đơn vị thời gian ở một mức tải xác định.
- **Memory utilization:** dung lượng và tỷ lệ bộ nhớ đang dùng, bao gồm mức nền, mức peak, bộ nhớ cấp phát bởi framework và bộ nhớ thực tế của process/device.

Các chỉ số này tương tác với nhau. Tăng batch size thường cải thiện throughput nhưng có thể tăng latency mỗi request và memory peak. Tăng concurrency có thể tận dụng GPU tốt hơn nhưng khi vượt điểm bão hòa, queueing làm p95/p99 tăng nhanh. Vì vậy, benchmark phải ghi rõ workload, hardware, software stack, tải và ranh giới thời gian đo.

Bài học thuộc chương **Triển khai suy luận** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này hướng dẫn đo latency theo phân vị, throughput và memory utilization theo một protocol có thể tái lập, từ microbenchmark đến tải gần với production.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt latency, response time, service time và queueing time.
2. Tính p50, p90, p95, p99 và giải thích tail latency.
3. Tính throughput theo requests/s, samples/s và tokens/s.
4. Phân biệt throughput tối đa, throughput tại SLO và throughput ổn định.
5. Đo GPU memory allocated, reserved, peak và device-level memory.
6. Phân biệt GPU compute utilization với GPU memory utilization.
7. Thiết kế warm-up, steady-state benchmark và repeated runs.
8. Đo riêng model execution và end-to-end request latency.
9. Phân tích ảnh hưởng của batch size, concurrency và dynamic batching.
10. Viết benchmark PyTorch có CUDA synchronization đúng cách.
11. Xây dựng latency-throughput-memory curves và chọn operating point.
12. Báo cáo kết quả kèm hardware, software, workload và giới hạn đo.

## 2. Định nghĩa ranh giới đo

Trước khi ghi thời gian, phải xác định đồng hồ bắt đầu và kết thúc ở đâu.

### 2.1. Model execution latency

Thời gian chỉ dành cho phần model forward trên input tensor đã ở đúng device và đúng shape:

$$
L_{\mathrm{model}}=t_{\mathrm{forward\ end}}-t_{\mathrm{forward\ start}}.
$$

Chỉ số này hữu ích để so sánh model kernels, precision hoặc runtime. Nó không bao gồm đọc request, decode, preprocessing, queueing, transfer hoặc postprocessing.

### 2.2. Inference service time

Service time là thời gian server thực sự xử lý request sau khi bắt đầu phục vụ, có thể gồm:

$$
S=L_{\mathrm{pre}}+L_{\mathrm{H2D}}+
L_{\mathrm{model}}+L_{\mathrm{D2H}}+
L_{\mathrm{post}}.
$$

Các thành phần phụ thuộc kiến trúc hệ thống; H2D/D2H là host-to-device/device-to-host transfer. Nếu preprocessing hoặc postprocessing chạy song song, tổng thời gian không đơn giản bằng tổng các thành phần độc lập.

### 2.3. End-to-end latency

End-to-end latency đo từ khi request được gửi hoặc được nhận tại ingress đến khi response hoàn tất ở client:

$$
L_{\mathrm{e2e}}=
t_{\mathrm{response\ complete}}-
t_{\mathrm{request\ start}}.
$$

Nó có thể gồm network, gateway, authentication, queueing, batching wait, inference, serialization và return network. Đây là chỉ số gần với trải nghiệm người dùng nhất, nhưng cần chọn ranh giới nhất quán giữa các lần đo.

### 2.4. Queueing time

Queueing time là khoảng request chờ trước khi được worker/batch xử lý:

$$
L_{\mathrm{e2e}}\approx
L_{\mathrm{network}}+
L_{\mathrm{queue}}+
S+
L_{\mathrm{return}}.
$$

Khi hệ thống gần bão hòa, queueing time có thể tăng nhanh dù model execution latency gần như không đổi. Đây là lý do benchmark chỉ đo forward không thể dự đoán p99 của service.

### 2.5. Response time và latency theo token

Với generative models, cần phân biệt:

- **Time to first token (TTFT):** thời gian từ request đến token đầu tiên.
- **Inter-token latency (ITL):** khoảng thời gian giữa các token liên tiếp.
- **Time per output token:** thời gian sinh trung bình cho mỗi token sau token đầu.
- **End-to-end generation latency:** thời gian đến khi hoàn tất toàn bộ output.

Một hệ thống có TTFT tốt nhưng ITL cao vẫn có thể tạo cảm giác phản hồi chậm. Với batch inference không streaming, có thể dùng request completion latency; với streaming cần báo các metric theo token.

## 3. Latency theo phân vị

Latency là phân phối, không phải một số cố định. Nếu đo $N$ requests, sắp xếp thời gian:

$$
L_{(1)}\le L_{(2)}\le\cdots\le L_{(N)}.
$$

Phân vị $p$ là giá trị mà khoảng $p$ phần trăm observations nằm bằng hoặc thấp hơn nó. Ví dụ p95 là ngưỡng mà 95% requests hoàn thành không chậm hơn ngưỡng đó theo quy ước quantile được chọn.

### 3.1. Các phân vị thường báo cáo

- **p50 (median):** latency của request ở giữa phân phối; ít bị outliers chi phối.
- **p90:** cho thấy vùng chậm hơn phần lớn requests.
- **p95:** thường dùng trong service-level objectives.
- **p99:** phản ánh tail latency; hữu ích với hệ thống nhạy với các request chậm.
- **p99.9:** cần sample size rất lớn để estimate có ý nghĩa.

### 3.2. Ví dụ trực giác

Giả sử p50 = 18 ms, p95 = 42 ms và p99 = 95 ms. Một request điển hình hoàn thành khoảng 18 ms, nhưng 1% request chậm nhất có latency ít nhất quanh vùng 95 ms trở lên theo định nghĩa quantile. Chỉ báo cáo mean 23 ms sẽ che giấu phần đuôi này.

### 3.3. Cách tính nearest-rank

Một định nghĩa đơn giản là nearest-rank:

$$
k=\lceil pN\rceil,\qquad
Q_p=L_{(k)},
$$

với $p\in(0,1]$ và observations được đánh số từ 1. Các thư viện thống kê có thể dùng interpolation khác; vì vậy cần ghi quantile method trong báo cáo.

### 3.4. Phân vị không cộng tuyến tính

Nói chung:

$$
Q_{0.95}(X+Y)\ne
Q_{0.95}(X)+Q_{0.95}(Y).
$$

Không cộng p95 preprocessing với p95 model latency để suy ra p95 end-to-end, vì các component times có thể tương quan và quantile của tổng không bằng tổng quantiles. Hãy đo trực tiếp end-to-end latency cho request hoàn chỉnh.

### 3.5. Sample size và độ tin cậy

Muốn ước lượng p99, cần đủ nhiều samples; với 100 requests, chỉ khoảng một request nằm ở 1% tail nên estimate rất nhiễu. Chạy nhiều requests qua nhiều independent runs, báo sample count và variation giữa runs. Với p99.9, cần lượng observations lớn hơn nhiều.

### 3.6. Histogram và latency distribution

Ngoài các phân vị, nên lưu histogram/buckets để thấy multimodal latency, spikes và thay đổi theo thời gian. Histogram giúp phân biệt một tail dài liên tục với một nhóm requests bị chậm do cold cache, batch wait hoặc background contention.

## 4. Throughput

Throughput là lượng công việc hoàn thành trong một khoảng thời gian:

$$
\operatorname{Throughput}=
\frac{\text{completed work units}}{\text{elapsed time}}.
$$

Đơn vị phải phù hợp task và workload.

### 4.1. Requests per second

$$
\operatorname{RPS}=
\frac{N_{\mathrm{completed\ requests}}}{\Delta t}.
$$

RPS phù hợp khi requests có kích thước/chi phí tương đối đồng đều. Nếu một request xử lý 1 ảnh còn request khác xử lý 128 ảnh, RPS có thể gây hiểu lầm.

### 4.2. Samples per second

$$
\operatorname{SPS}=
\frac{N_{\mathrm{processed\ samples}}}{\Delta t}.
$$

SPS phù hợp image/audio classification hoặc batch workloads có số samples rõ ràng.

### 4.3. Tokens per second

Với language models, có thể báo:

$$
\operatorname{Input\ TPS}=
\frac{N_{\mathrm{input\ tokens}}}{\Delta t},
\qquad
\operatorname{Output\ TPS}=
\frac{N_{\mathrm{generated\ tokens}}}{\Delta t}.
$$

Nên phân biệt prefill throughput và decode throughput vì chúng có compute/memory behavior khác nhau. Nếu báo aggregate tokens/s, nêu rõ input hay output tokens hoặc tổng cả hai.

### 4.4. Throughput theo batch

Nếu mỗi inference step xử lý batch size $B$ và hoàn thành $K$ steps trong $\Delta t$:

$$
\operatorname{SPS}=\frac{BK}{\Delta t}.
$$

Với dynamic batching, batch sizes có thể thay đổi; cần cộng tổng samples thật sự hoàn tất thay vì nhân một batch size cố định.

### 4.5. Throughput không đồng nghĩa latency thấp

Một server có thể xử lý 10.000 samples/s bằng batch lớn nhưng mỗi sample phải chờ batch được gom đủ lâu. Throughput cao không tự đảm bảo p95/p99 đạt SLO.

### 4.6. Saturation throughput

Khi tăng offered load, throughput thường tăng đến một vùng bão hòa. Sau đó, throughput có thể gần như đứng yên trong khi queueing và latency tăng nhanh. Operating point nên được chọn theo cả throughput lẫn latency SLO, không chỉ throughput tối đa.

## 5. Memory utilization và memory footprint

“Memory utilization” có thể chỉ nhiều đại lượng khác nhau. Báo cáo cần nêu rõ đang đo framework allocation, device-level usage hay phần trăm dung lượng VRAM.

### 5.1. Allocated memory

Trong PyTorch, allocated memory là dung lượng CUDA memory hiện đang được tensors quản lý/cấp phát bởi PyTorch allocator:

$$
M_{\mathrm{allocated}}=
\texttt{torch.cuda.memory\_allocated()}.
$$

Giá trị này tăng khi tensors được tạo và giảm khi tensors được giải phóng (sau khi references không còn và allocator xử lý). Nó không nhất thiết bằng tổng VRAM mà process chiếm trên thiết bị.

### 5.2. Reserved memory

Reserved memory là dung lượng caching allocator đã lấy từ CUDA driver để quản lý các allocations:

$$
M_{\mathrm{reserved}}=
\texttt{torch.cuda.memory\_reserved()}.
$$

Reserved thường lớn hơn hoặc bằng allocated. PyTorch giữ các blocks đã giải phóng để tái sử dụng; vì vậy reserved cao không tự động có nghĩa tensors đang dùng hết bộ nhớ.

### 5.3. Peak memory

Peak allocated/reserved là mức lớn nhất được ghi nhận kể từ lần reset peak stats:

$$
M_{\mathrm{peak}}=
\max_t M(t).
$$

Peak quan trọng vì OOM thường xảy ra trong một bước tạm thời như model loading, warm-up, batch lớn hoặc workspace allocation. Báo cả baseline và peak để thấy phần tăng thêm do inference.

### 5.4. Device-level memory

Các công cụ như nvidia-smi báo memory usage ở cấp device/process, có thể gồm CUDA context, kernels, libraries, non-PyTorch allocations và các process khác. Nó hữu ích để hiểu VRAM thực tế còn lại, nhưng không đồng nhất với memory_allocated().

### 5.5. Memory utilization percentage

Nếu đo device memory used:

$$
U_{\mathrm{memory}}=
\frac{M_{\mathrm{used}}}{M_{\mathrm{total}}}\times100\%.
$$

Nêu rõ $M_{\mathrm{used}}$ lấy từ nguồn nào và có tính các process khác không. Không dùng từ “GPU utilization” chung chung: GPU compute utilization (%) thường chỉ mức độ GPU bận xử lý, khác với memory utilization (% VRAM đang dùng).

### 5.6. CPU memory

Inference server cũng dùng host RAM cho model weights, input queues, decoded data, pinned buffers, tokenizer, caches và runtime. RSS (resident set size) hoặc peak RSS là các chỉ số thường dùng. Cần phân biệt process RSS với virtual memory size.

### 5.7. Memory theo request và theo batch

Memory peak có thể tăng theo batch size, input resolution, sequence length, number of concurrent requests và dynamic shapes. Với transformer, KV cache trong generation tăng theo batch, số layers, hidden/head dimensions và số tokens đã cache. Với vision, activation/workspace memory có thể tăng theo resolution.

### 5.8. Memory headroom

Không nên triển khai sát giới hạn VRAM. Cần headroom cho batch size dao động và long sequences, concurrent requests và temporary buffers, model reload/update hoặc warm-up, CUDA context/kernels/graph capture/fragmentation và các process khác trên cùng thiết bị. Headroom cần được xác định từ peak measurements trên workload đại diện và stress tests.

## 6. Quan hệ giữa concurrency, queueing và latency

Tăng số requests đang được xử lý đồng thời có thể tăng device utilization, nhưng cũng làm tăng contention và queueing.

### 6.1. Concurrency

Concurrency là số requests/inference jobs đang đồng thời ở trạng thái in-flight. Nó khác offered rate (requests được gửi mỗi giây) và throughput (requests hoàn thành mỗi giây).

### 6.2. Little's Law

Trong hệ thống ổn định:

$$
L=\lambda W,
$$

trong đó $L$ là số jobs trung bình trong hệ thống, $\lambda$ là throughput/arrival rate trung bình trong điều kiện ổn định và $W$ là thời gian trung bình một job ở trong hệ thống.

Ví dụ nếu hệ thống hoàn thành trung bình 200 requests/s và thời gian response trung bình là 0,1 s, số requests trung bình đang ở trong hệ thống là khoảng 20. Đây là quan hệ trung bình, không dùng trực tiếp để suy ra p99.

### 6.3. Open-loop load test

Open-loop generator gửi requests theo arrival schedule định trước, không chờ request trước hoàn thành. Cách này mô phỏng offered load độc lập với response time và giúp quan sát queueing khi hệ thống quá tải.

Nếu generator không ghi nhận các requests bị trễ do chính generator, có thể gặp coordinated omission: hệ thống trông có latency tốt giả tạo vì load generator ngừng gửi trong lúc server chậm.

### 6.4. Closed-loop load test

Closed-loop generator chỉ gửi request tiếp theo khi request trước hoàn tất (hoặc khi có worker slot rảnh). Cách này dễ triển khai và hữu ích cho fixed concurrency, nhưng khi server chậm, offered load tự giảm. Nó có thể che giấu behavior dưới arrival rate cố định.

### 6.5. Chọn loại load test

- Dùng closed-loop để đo capacity/latency theo fixed concurrency và mô phỏng client có giới hạn in-flight.
- Dùng open-loop để kiểm tra service dưới arrival rate cố định, burst và overload.
- Báo rõ load model, concurrency/arrival rate, ramp-up và duration.

### 6.6. Tail latency khi gần bão hòa

Khi utilization tiến gần capacity, một lượng nhỏ service-time variation có thể tạo queue dài. p50 có thể tăng vừa phải trong khi p99 tăng rất mạnh. Cần tìm operating point có headroom thay vì chạy liên tục ở saturation.

## 7. Batch size và dynamic batching

Batching gộp nhiều inputs vào một forward pass để tăng phần compute song song và amortize overhead.

### 7.1. Static batching

Static batching dùng batch size cố định. Dễ benchmark và triển khai, nhưng request đầu tiên có thể phải chờ đủ batch; batch cuối có thể không đầy, gây lãng phí compute.

### 7.2. Dynamic batching

Dynamic batching gom requests đến khi đạt max batch size hoặc hết batch-wait timeout. Max batch lớn có thể tăng throughput nhưng cũng tăng memory và latency; batch-wait timeout dài giúp batch đầy hơn nhưng requests chờ lâu hơn; timeout ngắn giảm batching wait nhưng batch có thể nhỏ.

### 7.3. Length bucketing cho sequence models

Với NLP/speech, gom sequences có độ dài gần nhau giúp giảm padding waste. Tuy nhiên, scheduling theo length có thể ảnh hưởng fairness và tail latency; cần đo theo phân phối sequence lengths thực tế.

### 7.4. Continuous batching

Trong autoregressive generation, continuous batching cho phép thêm requests mới khi các sequences khác kết thúc. Nó cải thiện GPU utilization và output throughput, nhưng cần theo dõi TTFT, inter-token latency, queue time và KV-cache memory.

### 7.5. Batch throughput và per-request latency

Khi batch size tăng, forward time của batch có thể tăng nhưng time per sample có thể giảm. Hãy báo cả batch latency và samples/s; đừng chia batch latency cho batch size rồi gọi kết quả đó là request latency nếu requests phải đợi gom batch.

## 8. Warm-up và steady-state measurement

Các inference runs đầu tiên thường khác steady state do initialization, kernel selection, compilation, allocator growth, cache population hoặc GPU clock ramp-up.

### 8.1. Warm-up

Warm-up chạy model nhiều lần trước khi đo để khởi tạo CUDA context/libraries, trigger lazy allocations và kernel selection, làm nóng caches, hoàn tất compile/graph capture nếu dùng, và đưa GPU đến trạng thái clock/power gần steady state. Warm-up phải dùng shape/dtype/workload đại diện; nếu production có nhiều shapes, warm-up một shape duy nhất có thể không đại diện.

### 8.2. Đo cold start riêng

Cold-start latency gồm process start, model load, weight deserialization, device transfer, compilation và first request. Báo riêng cold start với steady-state latency; không trộn hai nhóm thành một percentile nếu mục tiêu là phân tích serving steady state.

### 8.3. Độ dài run

Run quá ngắn nhạy với timer noise và background activity. Run quá dài có thể chịu thermal throttling, memory leaks hoặc drift. Chọn duration đủ để có sample size cho percentiles và quan sát stability theo thời gian.

### 8.4. Repeated runs

Chạy nhiều repetitions độc lập, báo median/mean của các run-level metrics và variation (min/max, standard deviation hoặc confidence interval). Đừng chỉ lấy lần chạy tốt nhất.

## 9. Đo latency bằng PyTorch

CUDA operations thường được enqueue bất đồng bộ. Nếu chỉ lấy wall-clock time quanh lời gọi model mà không synchronize, phép đo có thể kết thúc trước khi GPU hoàn thành công việc. Cần chọn phương pháp đo phù hợp với câu hỏi.

### 9.1. Benchmark latency tuần tự cho batch 1

Đo end-to-end trên một process với input đã ở GPU:

~~~python
import time
import numpy as np
import torch


def benchmark_latency(
    model,
    inputs,
    warmup_steps=50,
    measured_requests=1000,
):
    model.eval()
    is_cuda = inputs.is_cuda

    def synchronize():
        if is_cuda:
            torch.cuda.synchronize(inputs.device)

    with torch.inference_mode():
        for _ in range(warmup_steps):
            output = model(inputs)
            del output
        synchronize()

        latencies_ms = []
        for _ in range(measured_requests):
            synchronize()
            start = time.perf_counter()
            output = model(inputs)
            synchronize()
            latencies_ms.append(
                (time.perf_counter() - start) * 1000.0
            )
            del output

    values = np.asarray(latencies_ms)
    return {
        "count": int(values.size),
        "mean_ms": float(values.mean()),
        "p50_ms": float(np.percentile(values, 50, method="linear")),
        "p90_ms": float(np.percentile(values, 90, method="linear")),
        "p95_ms": float(np.percentile(values, 95, method="linear")),
        "p99_ms": float(np.percentile(values, 99, method="linear")),
        "max_ms": float(values.max()),
    }
~~~

Đây là closed-loop microbenchmark tuần tự: mỗi request hoàn tất trước khi request kế tiếp bắt đầu. Nó đo latency khi không có queue/concurrency và không bao gồm preprocessing hay host-to-device transfer. Nếu dùng NumPy phiên bản cũ chưa hỗ trợ tham số method, dùng interpolation option tương ứng và ghi rõ quantile method.

### 9.2. CUDA events

CUDA events đo khoảng thời gian trên GPU stream:

~~~python
import torch


def benchmark_cuda_event(model, inputs, warmup_steps=50, steps=500):
    model.eval()
    for _ in range(warmup_steps):
        with torch.inference_mode():
            output = model(inputs)
            del output
    torch.cuda.synchronize(inputs.device)

    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)
    start.record()
    with torch.inference_mode():
        for _ in range(steps):
            output = model(inputs)
            del output
    end.record()
    end.synchronize()

    total_ms = start.elapsed_time(end)
    return {
        "total_gpu_ms": total_ms,
        "mean_gpu_ms_per_step": total_ms / steps,
    }
~~~

CUDA events hữu ích cho GPU execution timing nhưng không bao gồm đầy đủ Python overhead, queueing bên ngoài stream, network hoặc end-to-end request processing. Trong ví dụ, thời gian là tổng của nhiều forwards liên tiếp trên stream rồi chia steps; không phải p95 latency từng request.

### 9.3. Đo host-to-device transfer

Nếu deployment nhận CPU tensors, benchmark cần quyết định transfer có nằm trong SLA hay không. Để đo end-to-end inference trên một process, bắt đầu timer trước transfer, chạy model và synchronize trước khi dừng timer. Pinned memory và non_blocking transfer chỉ có ích nếu pipeline được tổ chức để overlap đúng cách.

### 9.4. Inference mode

Dùng model.eval() để đặt Dropout/BatchNorm ở evaluation behavior; dùng torch.inference_mode() hoặc torch.no_grad() để tránh autograd overhead. Không so sánh một model ở training mode với model khác ở eval mode.

## 10. Đo throughput

Throughput benchmark thường chạy nhiều inference steps trong một khoảng thời gian, đồng bộ trước khi bắt đầu và sau khi hoàn tất.

### 10.1. Throughput cho fixed batch

~~~python
import time
import torch


def benchmark_throughput(
    model,
    inputs,
    warmup_steps=50,
    measured_steps=1000,
):
    model.eval()
    is_cuda = inputs.is_cuda

    def synchronize():
        if is_cuda:
            torch.cuda.synchronize(inputs.device)

    with torch.inference_mode():
        for _ in range(warmup_steps):
            output = model(inputs)
            del output
        synchronize()

        start = time.perf_counter()
        for _ in range(measured_steps):
            output = model(inputs)
            del output
        synchronize()
        elapsed = time.perf_counter() - start

    batch_size = inputs.shape[0]
    samples = batch_size * measured_steps
    return {
        "elapsed_seconds": elapsed,
        "samples": samples,
        "samples_per_second": samples / elapsed,
        "batches_per_second": measured_steps / elapsed,
    }
~~~

Đoạn code đo throughput của fixed-shape batch trên một process, input đã ở device. Nó không đo request scheduling hoặc batch-formation wait. Nếu benchmark service, lấy số requests/samples thực sự hoàn thành ở server trong khoảng đo và đo latency từ client.

### 10.2. Đo throughput cho variable batches

Với dynamic batches, tổng số samples là:

$$
N_{\mathrm{samples}}=\sum_{j=1}^{K}B_j,
\qquad
\operatorname{SPS}=
\frac{\sum_jB_j}{\Delta t}.
$$

Không lấy số batches nhân một batch size trung bình ước lượng nếu có thể đếm chính xác samples đã xử lý.

### 10.3. Input pipeline

Nếu DataLoader, decode hoặc preprocessing không theo kịp GPU, throughput đo end-to-end có thể thấp dù model forward nhanh. Benchmark hai chế độ:

- **Model-only:** tensors đã chuẩn bị sẵn trên device.
- **Pipeline/end-to-end:** đọc/decode/preprocess/transfer/inference/postprocess như deployment.

Chênh lệch giữa hai kết quả giúp xác định input pipeline có phải bottleneck hay không.

### 10.4. Aggregate throughput nhiều workers

Với nhiều workers/replicas, throughput hệ thống là tổng completed work trên toàn hệ thống chia elapsed time. Không cộng throughput riêng của từng worker nếu chúng đo trong các khoảng thời gian không trùng nhau hoặc cùng tranh chấp một GPU.

## 11. Đo GPU memory và peak memory bằng PyTorch

PyTorch cung cấp allocator statistics để đo memory do framework quản lý. Nên warm-up trước, reset peak counters, rồi chạy workload đúng batch/shape cần đánh giá.

### 11.1. Đo allocated, reserved và peak

~~~python
import torch


def benchmark_cuda_memory(model, inputs, warmup_steps=20):
    if not inputs.is_cuda:
        raise ValueError("inputs must be on CUDA for this benchmark")

    model.eval()
    device = inputs.device

    with torch.inference_mode():
        for _ in range(warmup_steps):
            warmup_output = model(inputs)
            del warmup_output
    torch.cuda.synchronize(device)

    baseline_allocated = torch.cuda.memory_allocated(device)
    baseline_reserved = torch.cuda.memory_reserved(device)
    torch.cuda.reset_peak_memory_stats(device)

    with torch.inference_mode():
        output = model(inputs)
    torch.cuda.synchronize(device)

    current_allocated = torch.cuda.memory_allocated(device)
    current_reserved = torch.cuda.memory_reserved(device)
    peak_allocated = torch.cuda.max_memory_allocated(device)
    peak_reserved = torch.cuda.max_memory_reserved(device)
    total_bytes = torch.cuda.get_device_properties(device).total_memory

    result = {
        "baseline_allocated_mib": baseline_allocated / (1024 ** 2),
        "baseline_reserved_mib": baseline_reserved / (1024 ** 2),
        "current_allocated_mib": current_allocated / (1024 ** 2),
        "current_reserved_mib": current_reserved / (1024 ** 2),
        "peak_allocated_mib": peak_allocated / (1024 ** 2),
        "peak_reserved_mib": peak_reserved / (1024 ** 2),
        "peak_allocated_delta_mib": (
            peak_allocated - baseline_allocated
        ) / (1024 ** 2),
        "peak_allocated_percent_of_vram": (
            100.0 * peak_allocated / total_bytes
        ),
    }
    del output
    return result
~~~

Code đo peak allocator memory trong một forward sau warm-up. Nó không bao gồm mọi process/device allocations và không phải production peak khi có nhiều concurrent requests. Để đo server thật, theo dõi process/device memory bằng công cụ hệ thống cùng lúc với load test.

### 11.2. Reset peak đúng thời điểm

Gọi reset_peak_memory_stats sau khi model, inputs và warm-up allocations đã tồn tại nếu muốn đo phần peak tăng thêm của workload inference. Nếu reset trước model loading, peak sẽ bao gồm cả model initialization. Cả hai đều có ích nhưng trả lời câu hỏi khác nhau; hãy ghi rõ.

### 11.3. Memory allocated delta

Có thể báo:

$$
\Delta M_{\mathrm{peak}}=
M_{\mathrm{peak,allocated}}-
M_{\mathrm{baseline,allocated}}.
$$

Delta giúp ước lượng phần tăng do inference workload so với baseline model/input. Tuy nhiên, nó không đại diện toàn bộ device memory cost nếu CUDA context, libraries hoặc external allocations không nằm trong PyTorch allocator.

### 11.4. Theo dõi memory theo thời gian

Lưu time series của device memory used, process memory, allocated/reserved và request concurrency. Một peak duy nhất có thể bỏ lỡ gradual memory growth do cache hoặc memory leak. Sau nhiều thousands requests, kiểm tra memory có ổn định hay tăng liên tục.

### 11.5. CPU RSS với psutil

Trong CPU inference hoặc server có host memory bottleneck, có thể dùng psutil để lấy process RSS:

~~~python
import os
import psutil


def process_rss_mib():
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 ** 2)
~~~

RSS là resident memory của process tại thời điểm lấy mẫu. Nếu server dùng nhiều processes/workers, cần đo từng process và tổng mức sử dụng của service; shared memory có thể khiến phép cộng RSS bị đếm trùng.

## 12. Latency SLO và operating point

Benchmark cần trả lời hệ thống có đáp ứng mục tiêu phục vụ hay không, không chỉ cho biết model nhanh đến đâu.

### 12.1. Service-level objective

Ví dụ một SLO có thể yêu cầu:

- p95 end-to-end latency dưới một ngưỡng.
- p99 dưới một ngưỡng nghiêm ngặt hơn.
- Throughput tối thiểu ở offered load xác định.
- Error/timeout rate dưới giới hạn.
- Memory peak dưới phần VRAM được cấp.

Các ngưỡng phải lấy từ yêu cầu sản phẩm/hệ thống. Không có một p95 hoặc memory utilization target phù hợp cho mọi ứng dụng.

### 12.2. Throughput tại SLO

Throughput tối đa thường đạt ở vùng latency đã vượt SLO. Chỉ số hữu ích hơn là throughput lớn nhất mà hệ thống vẫn giữ các latency percentiles và error rate trong giới hạn:

$$
\lambda_{\mathrm{SLO}}=
\max\{\lambda:
p95(\lambda)\le L_{95}^{\max},
p99(\lambda)\le L_{99}^{\max},
e(\lambda)\le e_{\max}\}.
$$

Đây là capacity vận hành dưới SLO, phụ thuộc workload và load model.

### 12.3. Latency-throughput curve

Tăng offered load/concurrency qua nhiều mức, tại mỗi mức đo throughput, p50/p95/p99, error rate và memory. Vẽ latency percentiles theo achieved throughput để tìm vùng mà throughput còn tăng nhưng tail latency chưa vượt ngưỡng.

### 12.4. Memory-concurrency curve

Tương tự, đo peak memory khi concurrency/batch size tăng. Điểm OOM hoặc memory gần cạn có thể xuất hiện trước khi throughput bão hòa. Với generation, đo KV cache theo active sequences và context/output lengths.

### 12.5. Headroom và autoscaling

Chọn operating point dưới saturation để hấp thụ bursts, noisy neighbors và workload variation. Autoscaling cần đủ thời gian khởi động model/replica; cold-start và warm-up phải được tính vào capacity planning.

## 13. Profiling bottleneck

Khi latency hoặc throughput không đạt mục tiêu, cần xác định phần pipeline đang chiếm thời gian.

### 13.1. Decompose pipeline

Đo các spans:

- Request parsing/authentication.
- Queue wait và batch formation.
- Decode/tokenization/preprocessing.
- Host-to-device transfer.
- Model forward.
- Device-to-host transfer.
- Postprocessing/decoding.
- Serialization/network response.

Đo end-to-end và từng span trong cùng request tracing nếu có thể. Không cộng các p95 span độc lập để suy ra p95 tổng.

### 13.2. CPU bottleneck

Dấu hiệu: GPU compute utilization thấp, CPU cores bận, input queue không đủ dữ liệu hoặc preprocessing chiếm nhiều thời gian. Kiểm tra tokenizer/image decode, thread pools, DataLoader workers, Python overhead và CPU affinity.

### 13.3. GPU compute bottleneck

Dấu hiệu: GPU compute utilization cao, kernel time chiếm phần lớn service time. Xem precision, operator fusion, compilation, tensor shapes, batch size và model architecture. Mixed precision hoặc optimized kernels có thể giúp nếu hardware hỗ trợ và chất lượng vẫn đạt.

### 13.4. Memory bandwidth bottleneck

Model lớn với batch nhỏ có thể bị giới hạn bởi đọc weights/KV cache hơn là FLOPs. Kiểm tra memory bandwidth, batch size, quantization, cache behavior và sequence lengths.

### 13.5. Communication/transfer bottleneck

Host-device transfer, network calls, RPC hops hoặc multi-GPU communication có thể chiếm nhiều thời gian. Đo transfer separately; xem pinned memory, batching, locality và overlap.

### 13.6. Queueing bottleneck

Nếu model service time ổn định nhưng end-to-end p95/p99 tăng theo offered load, nghi ngờ queueing/scheduler. Giảm arrival rate, thêm replicas, điều chỉnh max in-flight hoặc dynamic batching timeout rồi đo lại.

### 13.7. Tools

- PyTorch Profiler: operator/kernel traces, CPU/GPU activities và memory events.
- Nsight Systems/Compute: timeline và kernel-level profiling trên NVIDIA GPUs.
- nvidia-smi/DCGM: device utilization, memory, power, clocks và process usage.
- OS/process metrics: CPU, RSS, thread count, I/O và network.
- Distributed tracing/load testing tools: queue spans, request rate, latency histogram và error rates.

Chọn công cụ theo câu hỏi; profiler instrumentation có overhead, vì vậy tách diagnostic runs khỏi final benchmark.

## 14. Protocol benchmark có thể tái lập

Một benchmark đáng tin cậy phải cố định workload, môi trường, tải và cách tổng hợp số liệu.

### 14.1. Ghi cấu hình phần cứng

- CPU model, core count và RAM.
- GPU model, VRAM, số GPUs và interconnect.
- Driver, CUDA/cuDNN và power/clock settings nếu kiểm soát được.
- Storage/network nếu pipeline có I/O hoặc remote calls.
- Thermal state và các workloads/processes khác trên máy.

### 14.2. Ghi cấu hình phần mềm

- OS, Python, framework/runtime version.
- Model architecture, checkpoint hash và preprocessing.
- Precision (FP32/FP16/BF16/INT8/INT4) và quantization mode.
- Compiler/graph capture/kernel settings.
- Thread counts, worker counts và server configuration.

### 14.3. Định nghĩa workload

Ghi input shape/range, batch size, sequence length distribution, image resolution, output length, request mix, cache hit ratio nếu có, concurrency/arrival rate và warm-up policy. Với variable shapes, báo histogram/percentiles của input sizes.

### 14.4. Định nghĩa tải

Mỗi run nên ghi:

- Open-loop hay closed-loop.
- Offered request rate hoặc fixed concurrency.
- Ramp-up duration.
- Warm-up duration.
- Measurement duration.
- Số clients/workers.
- Timeout/retry policy.
- Request error và dropped request counts.

### 14.5. Định nghĩa latency

Ghi start/end timestamps và các thành phần được tính. Nêu latency là model-only, service time hay end-to-end; có bao gồm queueing, transfer và preprocessing không. Ghi đơn vị và quantile method.

### 14.6. Lặp lại và báo variation

Chạy nhiều independent repetitions, không chỉ một lần. Có thể báo:

- Median của run-level p50/p95/p99.
- Range hoặc standard deviation giữa các runs.
- Confidence intervals nếu protocol thống kê phù hợp.
- Số observations trong mỗi run.

Không gộp raw samples từ các môi trường/run khác nhau nếu mục tiêu là đánh giá variability giữa runs; nêu rõ cách aggregation.

### 14.7. Kiểm tra correctness trước performance

Trước khi benchmark, xác minh output của deployment model gần với reference trong tolerance phù hợp, đặc biệt khi dùng mixed precision/quantization/compilation. Benchmark nhanh một model trả kết quả sai không có ý nghĩa.

### 14.8. Bảng benchmark config

| Nhóm | Trường cần lưu |
| --- | --- |
| Hardware | CPU/GPU/RAM/VRAM/interconnect |
| Software | OS, driver, CUDA, framework, runtime |
| Model | Architecture, checkpoint, precision |
| Input | Shape, resolution, sequence lengths |
| Serving | Batch, concurrency, workers, queue policy |
| Load | Open/closed loop, offered rate, duration |
| Warm-up | Steps/time, cold-start policy |
| Metrics | p50/p90/p95/p99, throughput, errors, memory |
| Method | Timer boundary, synchronization, quantile method |

## 15. Đọc kết quả benchmark và so sánh cấu hình

Giả sử hai cấu hình được benchmark trên cùng model, hardware và request distribution. Các số dưới đây chỉ là ví dụ minh họa.

| Cấu hình | Batch | p50 (ms) | p95 (ms) | p99 (ms) | Throughput (samples/s) | Peak VRAM (GiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 1 | 12 | 18 | 25 | 78 | 3,2 |
| B | 8 | 24 | 39 | 58 | 260 | 5,8 |
| C | 16 | 39 | 72 | 110 | 310 | 8,9 |

### 15.1. Diễn giải

- A có latency thấp nhất, phù hợp khi request interactive và batch-1 SLO quan trọng.
- B tăng throughput đáng kể; latency tăng nhưng có thể vẫn nằm trong SLO.
- C throughput cao hơn B một phần nhưng p95/p99 tăng nhiều và memory peak cao hơn.

Nếu p95 SLO là 50 ms và p99 SLO là 80 ms, B đạt cả hai trong ví dụ, còn C không đạt. Vì vậy B có thể là operating point tốt hơn dù throughput tối đa thuộc C.

### 15.2. Không so sánh khi workload khác nhau

Không kết luận model B nhanh hơn model A nếu B dùng batch lớn hơn, precision khác, input resolution thấp hơn hoặc output length ngắn hơn mà không tách các yếu tố. So sánh công bằng cần cố định workload hoặc báo rõ trade-off.

### 15.3. Throughput và latency ở cùng một điểm tải

Latency percentiles và throughput phải được đo đồng thời trong cùng load condition. Báo p99 ở concurrency 1 cùng throughput tối đa ở concurrency 64 như thể chúng là một cấu hình vận hành duy nhất sẽ tạo kết luận sai.

### 15.4. Error rate và timeout

Một server có thể đạt throughput cao bằng cách reject hoặc timeout requests. Luôn báo completed requests, failed requests, timeouts, retries và dropped requests. Throughput chỉ tính completed work; error rate phải được báo riêng.

### 15.5. Per-replica và aggregate metrics

Aggregate throughput có thể che giấu một replica chậm hoặc mất cân bằng. Khi triển khai nhiều replicas, xem latency theo replica, queue depth, memory peak và request distribution.

## 16. Case study: chọn batch size cho image inference service

Một service phân loại ảnh sản phẩm nhận requests liên tục. Model đã được export sang runtime GPU; yêu cầu sản phẩm là p95 end-to-end latency không vượt 50 ms và p99 không vượt 80 ms. Thiết bị có giới hạn VRAM và cần headroom cho background workloads.

### 16.1. Thiết kế benchmark

1. Dùng cùng checkpoint, input resolution và preprocessing.
2. Warm-up cho từng batch shape.
3. Thử batch sizes 1, 4, 8 và 16.
4. Với mỗi batch, chạy fixed-concurrency tests và open-loop tests ở nhiều offered rates.
5. Đo client-side end-to-end p50/p95/p99, achieved samples/s và error rate.
6. Theo dõi peak device memory/process memory trong suốt run.
7. Lặp lại nhiều runs trong cùng hardware/software configuration.

### 16.2. Các giả thuyết

- Batch 1 có latency tốt nhưng GPU có thể chưa được tận dụng hết.
- Batch 8 có thể đạt throughput tốt mà vẫn nằm trong SLO.
- Batch 16 có thể tăng throughput nhưng queueing, memory peak và p99 tăng.
- Nếu open-loop p99 tăng mạnh ở offered rate cao, service đang tiến gần saturation.

### 16.3. Chọn operating point

Chọn cấu hình có achieved throughput cao nhất mà p95/p99, error rate và memory headroom vẫn đáp ứng giới hạn. Không chọn theo maximum throughput nếu cấu hình đó vi phạm SLO hoặc thường xuyên gần OOM.

### 16.4. Theo dõi sau triển khai

Giám sát latency histogram theo endpoint/model version, request rate, queue depth, batch size distribution, error/timeout rate, GPU memory/compute utilization và CPU RSS. Khi input mix thay đổi, benchmark lại vì ảnh resolution/shape distribution ảnh hưởng batching và memory.

## 17. Đo latency cho generative inference

Với autoregressive generation, một latency duy nhất không mô tả đủ trải nghiệm.

### 17.1. Time to first token

TTFT đo từ request start đến token đầu tiên. Nó chịu ảnh hưởng bởi queueing, tokenization, prompt prefill và scheduling.

### 17.2. Inter-token latency

ITL là thời gian giữa các output tokens liên tiếp. Có thể báo mean/median/p95 ITL; cần ghi cách xử lý token đầu và cuối. ITL cao khiến stream output bị ngắt quãng.

### 17.3. Output tokens per second

$$
\operatorname{Output\ TPS}=
\frac{N_{\mathrm{generated\ tokens}}}
{t_{\mathrm{last\ token}}-t_{\mathrm{first\ token}}}.
$$

Nêu rõ có tính thời gian chờ token đầu hay không. Nếu muốn end-to-end generation throughput, dùng tổng output tokens chia tổng wall-clock interval bao gồm request start/queueing theo định nghĩa.

### 17.4. KV cache memory

KV cache tăng theo số active sequences và context length. Khi concurrency hoặc max sequence length tăng, peak memory có thể tăng dù weights không đổi. Benchmark cần có phân phối prompt/output lengths đại diện và stress test long-context.

### 17.5. Streaming và request completion

Với streaming, đo TTFT, ITL và total completion latency. Với non-streaming, đo thời gian đến khi toàn bộ response được trả. Không so TTFT của hệ thống streaming với full completion latency của hệ thống khác.

## 18. Các lỗi benchmark thường gặp

1. **Chỉ báo mean latency:** che giấu tail latency và request chậm.
2. **Không nêu ranh giới timer:** không biết latency gồm model, queue hay network.
3. **Không synchronize CUDA:** wall-clock time có thể chỉ đo enqueue overhead.
4. **Dùng CUDA events để kết luận end-to-end latency:** events chủ yếu đo GPU stream execution.
5. **Không warm-up:** trộn compilation/initialization với steady state.
6. **Trộn cold start với steady state:** percentile không còn đại diện một operating mode.
7. **Quá ít samples cho p99:** tail estimate nhiễu và thiếu tin cậy.
8. **Không ghi quantile method:** các thư viện có thể nội suy phân vị khác nhau.
9. **Cộng p95 của các spans:** quantile tổng không bằng tổng quantiles từng thành phần.
10. **Nhầm throughput với latency:** throughput cao không bảo đảm từng request nhanh.
11. **Chỉ đo throughput tối đa:** có thể vi phạm p95/p99 SLO.
12. **Không báo error/timeout rate:** throughput có thể cao do requests bị loại.
13. **Chỉ dùng closed-loop:** offered load tự giảm khi server chậm, che giấu overload.
14. **Không kiểm soát coordinated omission:** load generator bỏ lỡ khoảng thời gian server bị treo/chậm.
15. **Không ghi concurrency/arrival rate:** không thể tái lập operating point.
16. **Nhân batch size cố định với steps khi batch thay đổi:** throughput bị tính sai.
17. **Nhầm GPU compute utilization với memory utilization:** hai metric đo hai thứ khác nhau.
18. **Coi reserved memory là allocated memory:** caching allocator giữ blocks để tái sử dụng.
19. **Chỉ đo PyTorch allocated:** bỏ qua CUDA context, non-PyTorch allocations và process khác.
20. **Không đo peak memory:** OOM có thể xảy ra ở batch/gather/workspace tạm thời.
21. **Không đo CPU RSS:** tokenizer, decode và queues có thể làm host RAM cạn.
22. **Benchmark một input shape duy nhất:** bỏ qua dynamic shapes và long-tail sequence lengths.
23. **Không tính preprocessing/transfer:** model-only benchmark không phản ánh service.
24. **So sánh batch/precision khác nhau mà không ghi:** kết quả không công bằng.
25. **Đo model sai mode:** training mode, autograd hoặc dropout làm sai latency.
26. **Không kiểm tra correctness:** model nhanh nhưng output sai không phải tối ưu hợp lệ.
27. **Chỉ chạy một repetition:** kết quả có thể bị ảnh hưởng bởi background activity/thermal state.
28. **Chạy profiler trong final timing:** instrumentation overhead làm thay đổi kết quả.
29. **Bỏ qua KV cache:** generative inference có memory tăng theo active sequences/lengths.
30. **Chọn operating point sát saturation:** bursts nhỏ cũng có thể làm p99 vượt SLO.

## 19. Bài tập tự luyện

### Bài A — Nearest-rank percentiles

Có 20 latency samples đã sắp xếp (ms):

$$
[10,11,11,12,12,13,13,14,14,15,
15,16,16,18,18,20,22,25,40,100].
$$

Theo nearest-rank, tính p50, p90, p95 và p99.

### Bài B — Throughput

Một benchmark hoàn thành 12.000 samples trong 40 giây. Tính samples/s. Nếu batch size là 16 và số steps hoàn tất là 750, kiểm tra kết quả có khớp không.

### Bài C — Little's Law

Một service hoàn thành 300 requests/s và response time trung bình là 80 ms. Ước lượng số requests trung bình trong hệ thống ở trạng thái ổn định.

### Bài D — Memory percentage

GPU có tổng VRAM 24 GiB. Device-level memory used là 18 GiB. Tính memory utilization percentage. Vì sao con số này không nhất thiết bằng PyTorch memory_allocated()/total?

### Bài E — SLO operating point

Hai cấu hình có kết quả:

| Cấu hình | Throughput | p95 | p99 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: |
| A | 180 samples/s | 35 ms | 65 ms | 8 GiB |
| B | 240 samples/s | 58 ms | 105 ms | 11 GiB |

SLO là p95 dưới 50 ms và p99 dưới 80 ms. Cấu hình nào đáp ứng SLO? Vì sao không nên chọn B chỉ vì throughput cao hơn?

### Bài F — CUDA timing

Một benchmark đo thời gian quanh model(inputs) bằng time.perf_counter() nhưng không gọi torch.cuda.synchronize(). Vì sao kết quả có thể thấp giả tạo? Nêu hai cách đo phù hợp.

### Bài G — Open-loop và closed-loop

Khi server chậm, closed-loop generator tự giảm request rate. Hiện tượng này có thể che giấu điều gì? Khi nào cần open-loop test?

### Bài H — Generative inference

Một LLM có TTFT tốt nhưng output streaming bị ngắt quãng. Nên đo thêm những metrics nào? Vì sao KV cache cần được theo dõi theo concurrency và sequence length?

### Đáp án tự đối chiếu

**A.** Với $N=20$: p50 có $k=\lceil10\rceil=10$, nên 15 ms; p90 có $k=18$, nên 25 ms; p95 có $k=19$, nên 40 ms; p99 có $k=20$, nên 100 ms.

**B.** $12.000/40=300$ samples/s. Với batch 16 và 750 steps: $16\times750=12.000$ samples, khớp.

**C.** Đổi 80 ms = 0,08 s. Little's Law cho $L=\lambda W=300\times0,08=24$ requests trung bình.

**D.** $18/24\times100\%=75\%$. Device-level usage có thể gồm CUDA context, libraries, non-PyTorch allocations và process khác; PyTorch allocated chỉ tính tensors do allocator quản lý.

**E.** A đáp ứng cả p95 và p99 SLO. B vượt cả hai ngưỡng dù throughput cao hơn; chọn B sẽ vi phạm yêu cầu phản hồi.

**F.** CUDA enqueue bất đồng bộ nên timer có thể dừng trước khi GPU hoàn tất. Có thể synchronize trước/sau mỗi request để đo serialized wall-clock latency, hoặc dùng CUDA events để đo GPU stream time (không phải end-to-end).

**G.** Closed-loop có thể che giấu queueing/overload vì client gửi ít requests hơn khi response chậm. Dùng open-loop để giữ offered arrival rate cố định và quan sát latency/error behavior dưới tải định trước.

**H.** Đo inter-token latency (mean/p95), output tokens/s, queue wait, completion latency và memory. KV cache tăng theo số active sequences và token lengths, nên concurrency/long context có thể làm VRAM peak tăng.

## 20. Checklist đo latency, throughput và memory

- [ ] Xác định latency boundary: model, service hay end-to-end.
- [ ] Tách queueing, preprocessing, transfer, model và postprocessing spans.
- [ ] Báo p50/p90/p95/p99, sample count và quantile method.
- [ ] Đủ observations để estimate tail percentiles.
- [ ] Phân biệt RPS, samples/s, input TPS và output TPS.
- [ ] Đo throughput và latency tại cùng concurrency/offered load.
- [ ] Ghi open-loop/closed-loop, arrival rate và concurrency.
- [ ] Kiểm soát warm-up, cold start và steady-state duration.
- [ ] Dùng CUDA synchronization hoặc CUDA events đúng mục đích.
- [ ] Chạy repeated independent runs và báo variation.
- [ ] Đo model-only và end-to-end pipeline.
- [ ] Đo allocated, reserved, peak và device-level memory.
- [ ] Ghi GPU compute utilization riêng với VRAM utilization.
- [ ] Theo dõi CPU RSS, input queues và memory theo thời gian.
- [ ] Stress test batch sizes, concurrency và dynamic input shapes.
- [ ] Với generation, đo TTFT, ITL, output TPS và KV-cache peak.
- [ ] Báo error/timeout/dropped requests cùng throughput.
- [ ] Chọn operating point đáp ứng SLO và có memory headroom.
- [ ] Ghi hardware, software, model version, precision và workload.
- [ ] Xác minh output correctness trước khi so sánh performance.

**Kết luận:** Latency cần được báo theo phân vị và gắn với ranh giới đo; throughput phải gắn với workload và mức tải; memory phải phân biệt allocated, reserved, peak và device-level usage. Batch size/concurrency có thể tăng throughput nhưng đồng thời làm latency tail và memory peak tăng. Một benchmark triển khai có ý nghĩa phải kết hợp load model, warm-up, synchronization, repeated runs, correctness checks và SLO. Trong **AI_DEEP_LEARNING**, hãy chọn operating point dựa trên latency-throughput-memory trade-off và đo trên đúng hardware/runtime cùng workload mà hệ thống sẽ phục vụ.
