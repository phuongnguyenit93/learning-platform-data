# Đo latency, throughput, bộ nhớ và chi phí suy luận

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt latency, throughput, memory footprint và inference cost.
2. Tách thời gian xử lý của mô hình khỏi thời gian end-to-end của request.
3. Đo latency bằng các phân vị p50, p95, p99 thay vì chỉ báo cáo trung bình.
4. Đo throughput theo request/giây và mẫu/giây trong điều kiện batch, concurrency và tải xác định.
5. Phân biệt cold start, warm-up, latency ổn định và thời gian khởi tạo.
6. Đo bộ nhớ CPU, peak memory và GPU memory đúng phạm vi.
7. Ước lượng chi phí trên mỗi request hoặc mỗi nghìn dự đoán.
8. Thiết kế benchmark công bằng, có thể tái lập và phản ánh workload triển khai.
9. Nhận biết các đánh đổi giữa độ chính xác, latency, throughput, bộ nhớ và chi phí.
10. Dùng Python để đo thời gian, thông lượng, bộ nhớ và ước lượng chi phí suy luận.

Bài thuộc chương **Đánh giá mô hình** của module **AI_MACHINE_LEARNING**. Một mô hình có metric dự đoán tốt chưa chắc phù hợp để triển khai: nó có thể phản hồi quá chậm, tiêu thụ quá nhiều bộ nhớ hoặc có chi phí trên mỗi dự đoán vượt ngân sách. Vì vậy, đánh giá mô hình cần đo cả chất lượng dự đoán lẫn hiệu năng vận hành. Bài này tập trung vào bốn đại lượng: **latency**, **throughput**, **memory** và **inference cost**.

## 1. Bốn đại lượng cần phân biệt

| Đại lượng | Câu hỏi trả lời | Đơn vị thường gặp |
|---|---|---|
| Latency | Một request cần bao lâu để có kết quả? | ms, s |
| Throughput | Hệ thống xử lý được bao nhiêu request hoặc mẫu trong một đơn vị thời gian? | requests/s, samples/s |
| Memory | Hệ thống cần bao nhiêu bộ nhớ khi chạy? | MB, GB |
| Inference cost | Cần chi bao nhiêu để tạo ra một lượng dự đoán? | tiền/request, tiền/1.000 mẫu |

Các đại lượng có liên hệ nhưng không đồng nghĩa. Tăng batch size có thể tăng throughput và giảm chi phí trên mỗi mẫu, nhưng latency của một batch có thể tăng. Chạy nhiều worker có thể tăng throughput nhưng cũng làm tăng bộ nhớ và tranh chấp CPU/GPU.

Không nên kết luận một mô hình tốt hơn chỉ vì một trong bốn đại lượng tốt hơn. Cần đặt chúng trong yêu cầu sản phẩm, chất lượng dự đoán và ngân sách triển khai.

## 2. Latency là gì?

Latency là thời gian từ lúc một request được gửi đến lúc kết quả tương ứng sẵn sàng. Với hệ thống phục vụ dự đoán, latency người dùng cảm nhận thường là end-to-end latency.

Có thể phân rã:

\[
L_{total}=
L_{queue}+L_{network}+L_{pre}
+L_{model}+L_{post}+L_{serialize}.
\]

Trong đó:

- \(L_{queue}\): thời gian request chờ worker hoặc accelerator.
- \(L_{network}\): thời gian truyền dữ liệu qua mạng nếu đo từ client.
- \(L_{pre}\): đọc, kiểm tra và biến đổi đầu vào.
- \(L_{model}\): thời gian tính toán của mô hình.
- \(L_{post}\): giải mã, threshold, hậu xử lý hoặc ánh xạ kết quả.
- \(L_{serialize}\): đóng gói và trả kết quả.

Một benchmark chỉ đo hàm predict thường phản ánh model inference time, không phải toàn bộ thời gian người dùng chờ. Khi đặt SLA, cần đo đúng phạm vi mà SLA áp dụng.

### Ví dụ

Một API phân loại hồ sơ có:

- Kiểm tra request và giải mã JSON: 2 ms.
- Tiền xử lý feature: 3 ms.
- Model prediction: 4 ms.
- Hậu xử lý và serialization: 1 ms.
- Queue và network nội bộ: 5 ms.

End-to-end latency xấp xỉ 15 ms. Nếu chỉ đo model prediction, báo cáo 4 ms sẽ không mô tả đúng trải nghiệm của client.

## 3. Đo latency theo phân vị

Latency thường có phân phối lệch phải: phần lớn request nhanh, nhưng một số request chậm do queue, garbage collection, cache miss, contention hoặc tải hệ thống.

Các phân vị thường báo cáo:

- **p50:** median; một nửa request có latency không vượt giá trị này.
- **p90:** 90% request có latency không vượt giá trị này.
- **p95:** 95% request có latency không vượt giá trị này.
- **p99:** 99% request có latency không vượt giá trị này.

Ví dụ:

| Metric | Latency |
|---|---:|
| p50 | 8 ms |
| p95 | 18 ms |
| p99 | 45 ms |

Mean latency có thể thấp trong khi p99 rất cao. Với dịch vụ tương tác hoặc hệ thống có deadline, tail latency thường quan trọng hơn mean.

### Chọn phân vị theo yêu cầu

- p50 giúp hiểu trải nghiệm điển hình.
- p95 thường hữu ích cho SLA của API.
- p99 phù hợp khi tail latency có tác động lớn.

Không có phân vị bắt buộc cho mọi sản phẩm. Cần xác định SLA/SLO trước khi benchmark và ghi rõ số request đã đo.

### Cỡ mẫu cho tail latency

Nếu chỉ đo 100 request, p99 gần như phụ thuộc vào một quan sát ở cuối phân phối. Muốn ước lượng tail ổn định hơn cần nhiều request hơn, đồng thời nên báo khoảng bất định hoặc lặp lại benchmark. Không nên so sánh p99 từ các tập có cỡ mẫu rất khác nhau mà không giải thích.

## 4. Cold start, warm-up và steady state

Thời gian suy luận có thể khác đáng kể giữa lần gọi đầu tiên và các lần sau.

### Cold start

Cold start có thể gồm:

- Khởi tạo process hoặc container.
- Nạp thư viện.
- Đọc model weights từ disk hoặc object storage.
- Khởi tạo runtime, thread pool hoặc GPU context.
- Compile graph hoặc tạo kernel cache.
- Tạo connection đến dịch vụ phụ thuộc.

Cold start đặc biệt quan trọng với serverless, autoscaling hoặc workload ít request.

### Warm-up

Warm-up là một số lần gọi trước khi đo để:

- Nạp model vào bộ nhớ.
- Khởi tạo runtime.
- Kích hoạt JIT compilation nếu có.
- Làm nóng cache.
- Cho thread pool và accelerator vào trạng thái hoạt động.

Warm-up phải được ghi rõ số lần, dữ liệu và cách reset trạng thái. Nếu sản phẩm thường xuyên nhận request đầu tiên sau khi scale-to-zero, không nên loại cold start khỏi đánh giá tổng thể.

### Steady-state latency

Steady-state latency được đo sau warm-up khi hệ thống đã hoạt động ổn định. Đây là chỉ số hữu ích cho dịch vụ có tải liên tục.

Nên báo riêng cold-start latency và steady-state latency thay vì trộn chúng vào một phân phối duy nhất.

## 5. Throughput là gì?

Throughput là số lượng công việc hoàn thành trong một đơn vị thời gian:

\[
\boxed{
Throughput=\frac{\text{số đơn vị hoàn thành}}
{\text{thời gian đo}}.
}
\]

Có ít nhất hai cách tính:

- Requests per second (RPS): số request hoàn tất mỗi giây.
- Samples per second: số mẫu đầu vào được xử lý mỗi giây.

Nếu một request chứa 64 mẫu, 10 requests/s tương đương 640 samples/s, với giả định mọi mẫu đều được xử lý thành công và không bị loại bỏ.

### Throughput khác latency

Latency đo thời gian của một request. Throughput đo tốc độ hoàn thành của toàn hệ thống.

Một hệ thống có thể:

- Latency thấp nhưng throughput thấp vì chỉ xử lý một request tại một thời điểm.
- Throughput cao nhờ batching nhưng latency mỗi request cao hơn.
- Có throughput cao ở tải lớn nhưng p99 latency vượt SLA.

Vì vậy, cần báo latency và throughput cùng nhau trong điều kiện tải được mô tả rõ.

## 6. Batch size và throughput

Batch inference gom nhiều mẫu vào một lần gọi mô hình:

\[
X_{batch}\in\mathbb R^{B\times d},
\]

trong đó \(B\) là batch size và \(d\) là số feature.

Batch lớn có thể:

- Tận dụng vectorization và accelerator tốt hơn.
- Giảm overhead gọi hàm hoặc truyền dữ liệu trên mỗi mẫu.
- Tăng samples/s.

Nhưng batch lớn cũng có thể:

- Tăng latency chờ đủ batch.
- Tăng peak memory.
- Không vừa bộ nhớ GPU.
- Làm tăng thời gian xử lý của một request nếu request được giữ lại để gom batch.

### Throughput theo mẫu

Nếu batch size là \(B\), một batch hoàn thành trong \(T_B\) giây:

\[
Throughput_{samples}=\frac{B}{T_B}.
\]

Latency của batch là \(T_B\), còn latency trung bình được phân bổ trên mỗi mẫu đôi khi được biểu diễn \(T_B/B\). Đại lượng \(T_B/B\) chỉ là thời gian amortized trên mỗi mẫu, không phải thời gian phản hồi thực tế của từng request.

## 7. Concurrency, queueing và tải hệ thống

Concurrency là số request hoặc tác vụ đang được xử lý đồng thời. Khi tăng concurrency:

- CPU có thể sử dụng nhiều core hơn.
- GPU có thể được tận dụng tốt hơn.
- Queue có thể dài hơn.
- Bộ nhớ và context switching tăng.
- Các request tranh chấp tài nguyên.

Throughput thường tăng khi tăng concurrency đến một điểm bão hòa. Sau điểm đó, throughput có thể gần như không tăng nhưng latency tiếp tục tăng do queueing.

### Closed-loop load

Trong closed-loop test, mỗi client gửi request mới sau khi request trước hoàn tất. Khi server chậm, tốc độ gửi request cũng tự giảm. Cách này phù hợp một số workload nhưng có thể che giấu overload.

### Open-loop load

Trong open-loop test, request được phát ra theo tốc độ đã định trước, độc lập với thời gian phản hồi. Cách này mô phỏng hệ thống có arrival rate bên ngoài. Nếu server không xử lý kịp, queue và latency tăng.

Khi benchmark tải, phải ghi rõ mô hình phát request, concurrency, arrival rate, thời gian ramp-up và thời gian đo.

## 8. Saturation point và capacity

Saturation point là vùng tải mà tài nguyên gần bão hòa và throughput không còn tăng tương ứng với lượng request thêm vào.

Các dấu hiệu:

- CPU hoặc GPU utilization cao kéo dài.
- Queue length tăng.
- p95/p99 latency tăng nhanh.
- Throughput đi ngang.
- Timeout hoặc error rate tăng.
- Memory pressure hoặc swapping xuất hiện.

Capacity nên được xác định dưới ràng buộc SLA, không phải chỉ là throughput tối đa đo được khi latency đã vượt giới hạn.

Ví dụ: hệ thống có thể đạt 2.000 samples/s ở p99 = 900 ms, nhưng SLA yêu cầu p99 dưới 200 ms. Capacity vận hành hữu ích phải được đo tại mức tải còn thỏa SLA.

## 9. Đo bộ nhớ CPU

Một số đại lượng bộ nhớ:

- **RSS (Resident Set Size):** lượng RAM vật lý đang được process giữ trong bộ nhớ.
- **VMS (Virtual Memory Size):** không gian địa chỉ ảo mà process sử dụng; không đồng nghĩa RAM thực.
- **Peak RSS:** mức RSS cao nhất trong thời gian đo.
- **Model size:** kích thước file weights hoặc artifact trên disk.

RSS có thể bao gồm thư viện, runtime, model weights, cache và buffer. Vì vậy, RSS của process không phải riêng bộ nhớ của model.

### Baseline và incremental memory

Nên ghi:

1. RSS trước khi nạp model.
2. RSS sau khi nạp model.
3. RSS sau warm-up.
4. Peak RSS trong workload benchmark.

Chênh lệch giữa các mốc giúp ước lượng phần bộ nhớ tăng thêm, nhưng cần nhớ allocator có thể giữ lại bộ nhớ đã cấp phát và RSS có thể không giảm ngay sau khi object được giải phóng.

### Python memory profiler

tracemalloc theo dõi allocation do Python memory allocator quản lý. Nó không bao quát đầy đủ:

- Buffer native của NumPy hoặc thư viện C/C++.
- Bộ nhớ do runtime bên ngoài cấp phát.
- GPU memory.
- Toàn bộ RSS của process.

Vì vậy, nên kết hợp tracemalloc với process RSS hoặc công cụ profiler phù hợp.

## 10. Đo bộ nhớ GPU

Với mô hình chạy trên GPU, cần phân biệt:

- **Allocated memory:** bộ nhớ tensor đang được framework sử dụng.
- **Reserved memory:** bộ nhớ framework đã giữ từ GPU allocator để tái sử dụng.
- **Peak allocated/reserved:** mức cao nhất trong vùng đo.
- **Device-wide memory:** tổng bộ nhớ đã dùng trên GPU, có thể gồm các process khác.

Trong PyTorch, có thể dùng các hàm như:

- torch.cuda.memory_allocated().
- torch.cuda.memory_reserved().
- torch.cuda.max_memory_allocated().
- torch.cuda.max_memory_reserved().

CUDA execution thường bất đồng bộ. Nếu đo thời gian bằng đồng hồ CPU mà không synchronize, kết quả có thể chỉ phản ánh thời gian enqueue kernel. Cần đồng bộ GPU trước và sau vùng đo hoặc dùng CUDA events phù hợp.

Khi benchmark GPU, ghi model, batch size, precision, device, framework version và có process khác dùng chung GPU hay không.

## 11. Memory footprint phụ thuộc workload

Peak memory không chỉ phụ thuộc số tham số.

Các thành phần có thể gồm:

- Model weights.
- Input tensors hoặc feature batch.
- Intermediate activations.
- Workspace của BLAS/cuDNN hoặc solver.
- Runtime và allocator cache.
- Output buffers.
- Batch queue và request buffers.

Với inference, batch size lớn thường làm tăng input/intermediate memory. Với một số kiến trúc, activation memory là phần đáng kể. Model nhỏ vẫn có thể dùng nhiều memory nếu preprocessing hoặc batching tạo buffer lớn.

### Ước lượng thô model weights

Nếu có \(P\) tham số, mỗi tham số dùng \(b\) byte:

\[
Memory_{weights}\approx P\times b.
\]

Ví dụ, 10 triệu tham số ở FP32 cần khoảng:

\[
10^7\times4=40.000.000\text{ bytes}\approx40\text{ MB}.
\]

Đây chỉ là bộ nhớ weights lý thuyết, chưa gồm runtime, activations, workspace, alignment và các buffer khác.

## 12. Chi phí suy luận

Inference cost là chi phí để phục vụ một lượng dự đoán. Có thể bao gồm:

- Compute instance hoặc GPU.
- CPU/RAM.
- Storage và đọc model.
- Network ingress/egress.
- Dịch vụ preprocessing hoặc feature store.
- Orchestration, logging và monitoring.
- License hoặc chi phí nền tảng.
- Chi phí idle capacity và autoscaling.

Chi phí thực tế phụ thuộc mô hình triển khai và mức sử dụng, không chỉ FLOPs của model.

### Chi phí trên mỗi request

Nếu tổng chi phí trong kỳ là \(C\) và có \(N\) request hoàn tất:

\[
\boxed{Cost_{request}=\frac{C}{N}.}
\]

Chi phí trên một nghìn request:

\[
Cost_{1000}=\frac{1000C}{N}.
\]

Nếu request có batch khác nhau, cần quyết định đơn vị báo cáo là request hay sample. Cost/request và cost/sample có thể rất khác nhau.

### Ước lượng từ giá compute theo giờ

Nếu một instance có giá \(r\) tiền/giờ và đạt throughput \(q\) sample/giây ở workload mục tiêu:

\[
\boxed{
Cost_{1000\ samples}
\approx
\frac{1000r}{3600q}.
}
\]

Công thức này là ước lượng compute trực tiếp khi instance chạy liên tục ở throughput \(q\). Nó chưa tính idle time, nhiều replica, storage, network, retry, logging, license hoặc chi phí nền tảng.

### Utilization và idle cost

Nếu hệ thống được cấp phát 24/7 nhưng chỉ có request trong một phần thời gian, chi phí trên mỗi dự đoán tăng do idle capacity. Serverless hoặc autoscaling có thể giảm idle cost nhưng làm tăng cold-start latency hoặc chi phí theo request.

## 13. Độ chính xác và chi phí là một bài toán đánh đổi

Một mô hình nhỏ hơn hoặc quantized có thể:

- Giảm model size.
- Giảm memory bandwidth.
- Tăng throughput trên phần cứng hỗ trợ.
- Giảm chi phí compute.

Nhưng thay đổi precision hoặc cấu trúc mô hình có thể làm giảm chất lượng dự đoán. Vì vậy, mỗi tối ưu cần được đánh giá lại bằng metric chất lượng trên cùng test set.

Nên xây dựng bảng so sánh Pareto:

| Model | Quality metric | p95 latency | Throughput | Peak memory | Cost/1.000 |
|---|---:|---:|---:|---:|---:|
| Baseline | Đo | Đo | Đo | Đo | Tính |
| Model nhỏ | Đo | Đo | Đo | Đo | Tính |
| Quantized | Đo | Đo | Đo | Đo | Tính |

Không có số liệu nào được điền bằng suy đoán. Mỗi hàng phải được đo trên cùng workload và cấu hình phần cứng.

## 14. Các yếu tố làm benchmark sai lệch

Kết quả đo có thể không đáng tin nếu:

- Chỉ đo một lần.
- Không warm-up hoặc warm-up không nhất quán.
- Đo lẫn thời gian load model ở một phiên bản nhưng loại ở phiên bản khác.
- Chạy nhiều tác vụ nền không được kiểm soát.
- Dùng batch size khác nhau.
- Dùng input khác phân phối hoặc kích thước thực tế.
- Không đồng bộ GPU khi đo.
- Đếm số lần gọi thay vì số request/sample hoàn tất.
- Không ghi concurrency và arrival rate.
- So sánh trên phần cứng hoặc thread count khác nhau.
- Không tính preprocessing và postprocessing khi SLA bao gồm chúng.
- Dùng throughput tối đa nhưng bỏ qua timeout và p99 latency.

Một benchmark tốt cần có protocol cố định và ghi rõ phạm vi đo.

## 15. Thiết kế benchmark có thể tái lập

Trước khi chạy, ghi lại:

### Workload

- Số feature hoặc kích thước input.
- Phân phối và tỷ lệ dữ liệu thực tế.
- Kích thước request.
- Batch size.
- Tỷ lệ request theo loại.
- Tỷ lệ cache hit nếu có.

### Runtime

- CPU/GPU model.
- RAM và GPU memory.
- Hệ điều hành.
- Python và framework versions.
- BLAS/OpenMP thread count.
- Precision, compiler và inference runtime.

### Protocol

- Cold start có tính hay không.
- Số warm-up calls.
- Số request đo.
- Thời gian ramp-up và measurement window.
- Concurrency hoặc arrival rate.
- Cách tính latency percentile.
- Cách đo peak memory.
- Số lần lặp benchmark.

### Kết quả

- Mean, p50, p95, p99 latency.
- Requests/s và samples/s.
- Peak CPU RSS và GPU memory.
- Error/timeout rate.
- Cost/request hoặc cost/1.000 samples.
- Quality metric của cùng artifact.

## 16. Đo model-only và end-to-end

Nên có hai lớp benchmark:

### Model-only benchmark

Đo thời gian gọi model với input đã được chuẩn bị sẵn. Mục tiêu là so sánh thuật toán hoặc runtime.

### End-to-end benchmark

Đo từ khi request vào hệ thống đến khi kết quả trả về, bao gồm queue, preprocessing, model, postprocessing và serialization.

Hai phép đo phục vụ mục đích khác nhau. Nếu model-only nhanh nhưng end-to-end chậm, nút thắt có thể nằm ở feature engineering, network, queue hoặc database.

## 17. Đo latency trong Python

Dùng time.perf_counter_ns() hoặc time.perf_counter() để đo khoảng thời gian ngắn. Không dùng wall-clock timestamp để đo elapsed time vì đồng hồ hệ thống có thể được điều chỉnh.

Ví dụ dưới đo latency của từng request đơn mẫu sau warm-up. Dữ liệu đầu vào đã được chuẩn bị trước; preprocessing chưa nằm trong vùng đo.

~~~python
import time
import numpy as np

def benchmark_single_request(
    model,
    X,
    warmup=50,
    repeats=1000,
):
    if len(X) < 1:
        raise ValueError("X must contain at least one sample.")
    if warmup < 0 or repeats <= 0:
        raise ValueError("Invalid warmup or repeats.")

    # Warm-up is excluded from measured latency.
    for index in range(warmup):
        row = X[index % len(X): index % len(X) + 1]
        model.predict(row)

    latencies_ms = []
    for index in range(repeats):
        row = X[index % len(X): index % len(X) + 1]
        start = time.perf_counter_ns()
        model.predict(row)
        elapsed_ns = time.perf_counter_ns() - start
        latencies_ms.append(elapsed_ns / 1_000_000)

    values = np.asarray(latencies_ms, dtype=float)
    return {
        "n_requests": int(len(values)),
        "mean_ms": float(values.mean()),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
        "min_ms": float(values.min()),
        "max_ms": float(values.max()),
    }
~~~

Đây là phép đo tuần tự trong một process. Nó không mô phỏng queue, network hoặc tải đồng thời. Nếu model chạy GPU, cần đồng bộ accelerator trước và sau vùng đo; nếu không, thời gian CPU có thể chỉ đo thời gian gửi lệnh.

## 18. Đo batch throughput trong Python

Ví dụ dưới đo tổng số mẫu hoàn tất trong một khoảng thời gian bằng cách gọi model theo batch. Latency mỗi batch cũng được lưu để có thể xem phân phối.

~~~python
import time
import numpy as np

def benchmark_batch_throughput(
    model,
    X,
    batch_size=256,
    warmup_batches=5,
):
    if batch_size <= 0:
        raise ValueError("batch_size must be positive.")
    if len(X) == 0:
        raise ValueError("X must not be empty.")

    first_batch = X[:min(batch_size, len(X))]
    for _ in range(warmup_batches):
        model.predict(first_batch)

    batch_latencies_ms = []
    completed_samples = 0
    start_total = time.perf_counter()

    for start_index in range(0, len(X), batch_size):
        batch = X[start_index:start_index + batch_size]
        start_batch = time.perf_counter_ns()
        model.predict(batch)
        elapsed_ns = time.perf_counter_ns() - start_batch

        batch_latencies_ms.append(elapsed_ns / 1_000_000)
        completed_samples += len(batch)

    total_seconds = time.perf_counter() - start_total
    latencies = np.asarray(batch_latencies_ms, dtype=float)

    return {
        "completed_samples": completed_samples,
        "elapsed_seconds": total_seconds,
        "samples_per_second": completed_samples / total_seconds,
        "batches": len(latencies),
        "batch_latency_p50_ms": float(np.percentile(latencies, 50)),
        "batch_latency_p95_ms": float(np.percentile(latencies, 95)),
        "batch_latency_p99_ms": float(np.percentile(latencies, 99)),
    }
~~~

Throughput ở đây là offline batch throughput trên một mảng đã có trong RAM. Nó không phải RPS của API và không phản ánh thời gian request chờ gom batch trong một hệ thống online.

## 19. Đo CPU memory và GPU memory

### CPU RSS với psutil

Ví dụ sau ghi RSS trước và sau khi nạp model hoặc chạy workload. Đây là snapshot, không phải peak memory:

~~~python
import os
import psutil

process = psutil.Process(os.getpid())

rss_before = process.memory_info().rss

# Load model and run the inference workload here.
# model = ...
# predictions = model.predict(X)

rss_after = process.memory_info().rss

print("RSS before MB:", rss_before / (1024 ** 2))
print("RSS after MB:", rss_after / (1024 ** 2))
print("RSS delta MB:", (rss_after - rss_before) / (1024 ** 2))
~~~

Để đo peak RSS, cần dùng bộ đếm peak của hệ điều hành hoặc profiler phù hợp. Snapshot trước/sau có thể bỏ lỡ vùng memory tăng cao rồi được giải phóng.

### GPU memory với PyTorch

Ví dụ này chỉ áp dụng khi model chạy bằng CUDA:

~~~python
import torch

model = model.to("cuda").eval()
inputs = inputs.to("cuda")

with torch.inference_mode():
    for _ in range(10):
        _ = model(inputs)

torch.cuda.synchronize()
torch.cuda.reset_peak_memory_stats()

with torch.inference_mode():
    _ = model(inputs)

torch.cuda.synchronize()

print(
    "Allocated MB:",
    torch.cuda.memory_allocated() / (1024 ** 2),
)
print(
    "Reserved MB:",
    torch.cuda.memory_reserved() / (1024 ** 2),
)
print(
    "Peak allocated MB:",
    torch.cuda.max_memory_allocated() / (1024 ** 2),
)
print(
    "Peak reserved MB:",
    torch.cuda.max_memory_reserved() / (1024 ** 2),
)
~~~

Đoạn mã minh họa reset peak counter sau warm-up để peak phản ánh vùng inference được đo. Nó không bao gồm mọi process khác trên GPU và không nên diễn giải reserved memory như memory tensor đang sử dụng.

## 20. Ước lượng inference cost bằng Python

Giả sử đã biết giá compute theo giờ và throughput đo được ở workload mục tiêu:

~~~python
def estimate_inference_cost(
    hourly_instance_cost,
    samples_per_second,
    target_samples=1000,
):
    if hourly_instance_cost < 0:
        raise ValueError("hourly_instance_cost must be non-negative.")
    if samples_per_second <= 0:
        raise ValueError("samples_per_second must be positive.")
    if target_samples <= 0:
        raise ValueError("target_samples must be positive.")

    cost_per_sample = (
        hourly_instance_cost
        / (samples_per_second * 3600)
    )
    return {
        "cost_per_sample": cost_per_sample,
        "cost_per_target_volume": cost_per_sample * target_samples,
        "target_samples": target_samples,
    }


estimate = estimate_inference_cost(
    hourly_instance_cost=0.80,
    samples_per_second=400,
    target_samples=1000,
)
print(estimate)
~~~

Ví dụ chỉ tính chi phí compute trực tiếp trong thời gian xử lý. Để ra chi phí thực tế, cần cộng chi phí idle capacity, replica, storage, network, orchestration, logging, retries và các dịch vụ phụ trợ. Nếu throughput đo được dưới concurrency cao nhưng workload thực tế thưa, dùng throughput cực đại sẽ đánh giá thấp chi phí.

## 21. Tối ưu latency, throughput, memory và cost

### Tối ưu preprocessing

- Vector hóa phép biến đổi thay cho vòng lặp Python khi phù hợp.
- Tránh chuyển đổi dtype hoặc copy mảng lặp lại.
- Fit preprocessing một lần và tái sử dụng artifact.
- Đo riêng thời gian đọc dữ liệu, feature extraction và model.

### Tối ưu batching

- Thử nhiều batch sizes trên workload thật.
- Dùng dynamic batching khi request đến không đồng đều.
- Đặt giới hạn thời gian chờ gom batch để kiểm soát latency.
- Theo dõi peak memory và tail latency.

### Tối ưu model/runtime

- Chọn mô hình nhỏ hơn nếu chất lượng vẫn đạt yêu cầu.
- Dùng quantization khi runtime và phần cứng hỗ trợ.
- Pruning hoặc distillation nếu có lợi trong workload thực tế.
- Dùng compiler hoặc inference runtime tối ưu.
- Chọn CPU/GPU theo batch size và kích thước mô hình.

### Tối ưu phục vụ

- Điều chỉnh worker count và thread count.
- Dùng queue có giới hạn để tránh memory tăng vô hạn.
- Cache kết quả khi đầu vào lặp lại và cache key an toàn.
- Autoscale theo queue, latency hoặc utilization.
- Dùng fallback hoặc load shedding khi quá tải.

Mỗi thay đổi cần benchmark lại cả chất lượng dự đoán lẫn hiệu năng. Tối ưu một thành phần có thể làm nút thắt chuyển sang thành phần khác.

## 22. So sánh CPU và GPU

GPU không phải lúc nào cũng nhanh hơn CPU:

- Model nhỏ, batch nhỏ có thể bị chi phối bởi overhead chuyển dữ liệu và kernel launch.
- Model lớn hoặc batch lớn thường tận dụng parallelism của GPU tốt hơn.
- CPU có thể hiệu quả với model cây, tuyến tính hoặc workload ít request.
- GPU memory giới hạn batch size và số model đồng thời.

Nên benchmark trên đúng batch size, concurrency, input shape và runtime dự kiến. Không suy luận hiệu năng triển khai chỉ từ FLOPs hoặc tên phần cứng.

## 23. Những lỗi thường gặp

| Lỗi | Vì sao không tốt | Cách khắc phục |
|---|---|---|
| Chỉ đo thời gian model prediction | Bỏ qua preprocessing, queue và network | Đo model-only và end-to-end riêng |
| Chỉ báo mean latency | Che giấu tail latency | Báo p50, p95, p99 và số mẫu đo |
| Không warm-up | Lần đầu có thể gồm khởi tạo và compile | Tách cold start, warm-up và steady state |
| Warm-up quá nhiều hoặc quá ít | Không phản ánh trạng thái vận hành | Ghi protocol và đo độ ổn định |
| Nhầm batch latency với per-sample latency | Diễn giải sai trải nghiệm request | Báo batch latency và samples/s riêng |
| Dùng throughput tối đa làm capacity | Có thể vượt SLA khi tải cao | Đo capacity tại latency/error budget |
| Không ghi concurrency | Không thể tái lập kết quả | Cố định arrival rate và concurrency |
| Không đồng bộ GPU | Đo thời gian enqueue thay vì thực thi | Synchronize hoặc dùng CUDA events |
| Dùng tracemalloc làm tổng memory | Bỏ sót native và GPU allocations | Kết hợp RSS, peak RSS và GPU counters |
| Coi model file size là peak memory | Bỏ qua activation, workspace và batch | Đo memory trong workload thực |
| Ước lượng cost bằng FLOPs | Bỏ qua utilization và giá tài nguyên | Dùng throughput đo được và bill thực tế |
| So sánh trên hardware khác nhau | Không cô lập tác động của model | Dùng cùng môi trường hoặc ghi rõ khác biệt |
| Không đo error/timeout rate | Throughput có thể chỉ tính request thành công | Báo cả success, error và timeout |
| Bỏ qua chất lượng sau quantization | Tối ưu tốc độ nhưng hỏng metric | Đánh giá lại trên test set cố định |

## 24. Bài tập tự kiểm tra

Hãy tự giải trước khi xem gợi ý.

### Bài 1 — End-to-end latency

Một request có các thành phần:

- Queue: 3 ms.
- Preprocessing: 4 ms.
- Model: 6 ms.
- Postprocessing: 2 ms.
- Network/serialization: 5 ms.

Tính latency end-to-end theo mô hình cộng đơn giản. Vì sao đo riêng model không đủ để báo SLA API?

### Bài 2 — Percentile

Một benchmark có p50 = 12 ms, p95 = 30 ms và p99 = 110 ms.

1. Điều gì có thể suy ra về tail latency?
2. Nếu SLA p99 dưới 100 ms, hệ thống đã đạt chưa?
3. Vì sao cần biết số request được đo?

### Bài 3 — Throughput theo batch

Batch 128 mẫu được xử lý trong 40 ms.

1. Tính samples/second.
2. 40 ms có phải latency của từng mẫu trong batch không?

### Bài 4 — Cost per 1.000 samples

Instance có giá 0,72 đơn vị tiền/giờ và throughput đo được là 300 samples/s. Ước lượng chi phí compute cho 1.000 samples theo công thức trong bài. Nêu ít nhất ba khoản chưa được tính.

### Bài 5 — Bộ nhớ

Model weights chiếm 200 MB, nhưng peak GPU memory là 1,4 GB.

Nêu các thành phần có thể giải thích phần chênh lệch. Vì sao không thể dùng model file size để dự đoán peak memory?

### Bài 6 — Benchmark công bằng

Model A được đo với batch size 1 trên CPU. Model B được đo với batch size 256 trên GPU. B có throughput cao hơn.

Có thể kết luận B nhanh hơn không? Hãy đề xuất protocol so sánh phù hợp.

### Gợi ý tự đối chiếu

1. Tổng là \(3+4+6+2+5=20\) ms. Model-only chỉ là 6 ms và bỏ qua 14 ms còn lại trong request path.
2. p99 cho thấy khoảng 1% request có latency ít nhất quanh hoặc vượt 110 ms theo định nghĩa phân vị. SLA p99 dưới 100 ms chưa đạt. Cần biết cỡ mẫu vì tail percentile cần đủ request để ước lượng ổn định.
3. \(128/0,040=3.200\) samples/s. 40 ms là thời gian xử lý batch, không phải latency thực tế của từng mẫu hay từng request trước khi batch được tạo.
4. \(1000\times0,72/(300\times3600)\approx0,000667\) đơn vị tiền cho 1.000 samples. Chưa gồm idle time, storage, network, orchestration, logging, license và replica overhead.
5. Có thể gồm input batch, activations, workspace, runtime, allocator cache và output buffers. File size chỉ mô tả weights đã lưu, không mô tả toàn bộ memory trong inference.
6. Chưa thể kết luận vì phần cứng và batch size khác nhau. So sánh từng model trên cùng CPU/GPU, cùng input, batch sizes, concurrency, runtime và protocol; báo latency percentile, throughput, memory, cost và quality.

## 25. Checklist trước khi chốt benchmark suy luận

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Scope | Đang đo model-only hay end-to-end? |
| Workload | Input shape, request size và phân phối có giống thực tế không? |
| Cold start | Có đo riêng thời gian khởi tạo và load model không? |
| Warm-up | Số lần warm-up có được ghi lại không? |
| Latency | Có p50, p95, p99 và số request đủ lớn không? |
| Throughput | Đang báo requests/s hay samples/s? |
| Batch | Batch size và thời gian chờ gom batch có được ghi không? |
| Concurrency | Arrival rate, worker count và queue có được cố định không? |
| Saturation | Capacity có còn thỏa latency SLA và error budget không? |
| CPU memory | Có RSS và peak memory theo process không? |
| GPU memory | Có allocated, reserved và peak memory không? |
| Cost | Đơn vị cost là request hay sample? Đã tính idle/replica chưa? |
| Hardware | CPU/GPU, RAM, thread count và runtime version có được ghi không? |
| Quality | Metric dự đoán có được kiểm tra lại sau tối ưu không? |
| Reliability | Có error rate, timeout và retry rate không? |
| Reproducibility | Có lưu code, seed, workload, protocol và số lần lặp không? |

**Ghi nhớ:** Latency đo thời gian phản hồi của request; throughput đo lượng công việc hoàn tất trong một khoảng thời gian; memory mô tả tài nguyên cần để chạy; inference cost quy đổi tài nguyên thành chi phí trên một đơn vị dự đoán. Đo đúng phạm vi end-to-end, báo tail latency, cố định workload và concurrency, đo peak memory trên đúng thiết bị, rồi tính cost từ throughput thực tế và chi phí vận hành. Mọi tối ưu hiệu năng đều cần được kiểm tra lại cùng chất lượng dự đoán.
