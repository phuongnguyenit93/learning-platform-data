# Ghi nhận chi phí tính toán và điều kiện tái lập thực nghiệm

Một kết quả học sâu chỉ có ý nghĩa khi người đọc hiểu được mô hình đã được huấn luyện trong điều kiện nào, đã tiêu thụ bao nhiêu tài nguyên và có thể tái lập bằng những thành phần nào. Chỉ báo cáo accuracy hoặc loss là chưa đủ: hai mô hình có thể đạt chất lượng gần nhau nhưng khác biệt rất lớn về số GPU, thời gian chạy, điện năng, số lần thử và chi phí tìm siêu tham số.

Ghi nhận compute cost cũng không đơn giản là lấy thời gian của lần train cuối. Một nghiên cứu thường có nhiều giai đoạn: chuẩn bị dữ liệu, tiền xử lý, thử nghiệm kiến trúc, tuning, huấn luyện lại, đánh giá, chạy thất bại, profiling và triển khai. Nếu chỉ tính lần chạy tốt nhất, báo cáo sẽ đánh giá thấp nguồn lực thực sự đã sử dụng.

Tái lập thực nghiệm cũng có nhiều mức độ. Chạy lại cùng code và seed trên cùng phần cứng có thể cho kết quả gần nhau, nhưng không nhất thiết giống bit-for-bit; đổi GPU, CUDA, kernel hoặc distributed topology có thể làm thay đổi thứ tự phép tính và kết quả. Vì vậy, báo cáo cần ghi cả cấu hình, dữ liệu, phần mềm, phần cứng, random seeds, quy trình đo và mức tái lập kỳ vọng.

Bài học này xây dựng một quy trình ghi nhận tài nguyên và điều kiện tái lập cho nghiên cứu deep learning: định nghĩa compute budget, đo GPU/CPU-hours, wall-clock, energy và carbon estimate; tính chi phí của toàn bộ chiến dịch; thiết kế manifest và checkpoint; kiểm soát randomness; và báo cáo kết quả sao cho người khác có thể kiểm tra, so sánh và chạy lại.

Bài học thuộc chương **Trách nhiệm nghiên cứu** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt wall-clock time, GPU-hours, CPU-hours, accelerator-hours và FLOPs.
2. Tính tổng compute cost cho toàn bộ chiến dịch nghiên cứu, gồm tuning và failed runs.
3. Phân biệt tài nguyên được cấp phát với tài nguyên thực sự tiêu thụ.
4. Đo throughput, latency, utilization và peak memory bằng quy trình nhất quán.
5. Ước lượng điện năng và phát thải carbon với ranh giới, hệ số và độ bất định rõ ràng.
6. So sánh mô hình theo cùng compute budget hoặc cùng mục tiêu chất lượng.
7. Phân biệt tái lập bitwise, tái lập thống kê và tái lập quy trình.
8. Kiểm soát random seeds và hiểu các nguồn nondeterminism.
9. Ghi nhận dataset lineage, split, preprocessing, code revision và software environment.
10. Lưu checkpoint đủ thông tin để resume và audit.
11. Thiết kế experiment manifest và báo cáo kết quả đầy đủ.
12. Xây dựng checklist compute accountability cho nghiên cứu học sâu.

## 1. Vì sao phải ghi nhận chi phí tính toán?

Compute cost ảnh hưởng đến khả năng so sánh, khả năng tái lập và tác động môi trường của nghiên cứu.

Một mô hình đạt accuracy cao hơn có thể đã sử dụng:
- Nhiều GPU hơn.
- Thời gian huấn luyện dài hơn.
- Nhiều vòng hyperparameter search hơn.
- Nhiều dữ liệu hoặc augmentation hơn.
- Một precision hoặc kernel khác.
- Nhiều lần chạy thử và chọn kết quả tốt nhất.

Nếu không báo các yếu tố này, người đọc khó xác định cải tiến đến từ kiến trúc, dữ liệu, thuật toán hay ngân sách thử nghiệm lớn hơn.

### 1.1. Compute cost là một phần của phương pháp nghiên cứu

Compute cost không chỉ là thông tin vận hành. Nó giúp trả lời:
- Kết quả có thể đạt được với ngân sách phổ biến hay không?
- Cải tiến có còn tồn tại khi giữ compute budget cố định không?
- Mô hình có hiệu quả hơn trên mỗi GPU-hour hoặc mỗi joule không?
- Chi phí tuning có lớn hơn nhiều so với chi phí train cuối không?
- Một nhóm khác có đủ tài nguyên để kiểm tra kết quả không?

### 1.2. Những gì cần công khai

Tùy quy mô nghiên cứu, nên báo cáo tối thiểu:
- Loại và số lượng accelerator.
- Thời gian chạy thực tế và tổng accelerator-hours.
- Số training steps, epochs, samples/tokens seen.
- Batch size, precision và distributed strategy.
- Số lần tuning và số lần chạy lại.
- Throughput và peak memory.
- Software versions và code revision.
- Dataset version, split và preprocessing.
- Seed policy và nondeterministic operations.
- Phương pháp đo energy/carbon nếu có báo cáo.

Không phải bài nghiên cứu nào cũng có thể đo chính xác mọi thành phần. Khi thiếu dữ liệu, nêu rõ phần nào là đo trực tiếp, phần nào là ước tính và phần nào chưa tính.

## 2. Các đại lượng tài nguyên cần phân biệt

### 2.1. Wall-clock time

Wall-clock time là thời gian thực trôi qua từ lúc bắt đầu đến lúc kết thúc một công việc. Nó bao gồm thời gian chờ data loading, synchronization, checkpointing và một số overhead khác nếu đo end-to-end.

Wall-clock trả lời câu hỏi: người nghiên cứu phải chờ bao lâu để có kết quả?

Với job phân tán trên 8 GPU chạy trong 5 giờ, wall-clock vẫn là 5 giờ, không phải 40 giờ.

### 2.2. GPU-hours và accelerator-hours

GPU-hours là tổng số giờ GPU được sử dụng:

\[
H_{\mathrm{GPU}}
=
\sum_{j=1}^{J} n_j t_j,
\]

trong đó \(n_j\) là số GPU tham gia giai đoạn j và \(t_j\) là thời gian chạy theo giờ.

Ví dụ: 8 GPU chạy 5 giờ:

\[
H_{\mathrm{GPU}}=8\times5=40\ \mathrm{GPU\ hours}.
\]

Nếu dùng nhiều loại GPU khác nhau, nên báo theo từng loại thiết bị. Một GPU-hours trên accelerator đời cũ không tương đương một GPU-hours trên accelerator đời mới.

Với TPU, NPU hoặc accelerator khác, dùng thuật ngữ accelerator-hours và ghi rõ loại thiết bị.

### 2.3. CPU-hours

CPU-hours có thể tính từ số core được cấp phát nhân wall-clock, nhưng phải nêu rõ cách tính:
- Allocated core-hours: số core được cấp phát × thời gian cấp phát.
- Measured CPU-hours: thời gian CPU thực sự bận theo telemetry.
- Process CPU time: tổng CPU time của các process được đo.

Ba cách đo không đồng nghĩa. Với máy dùng nhiều process hoặc container, cần tránh cộng trùng CPU time.

### 2.4. FLOPs, MACs và training compute

FLOPs ước lượng số phép toán số học. MACs là số phép nhân-cộng tích lũy. Hai đại lượng này hữu ích để mô tả độ phức tạp nhưng không thay thế GPU-hours hoặc latency.

Compute thực tế phụ thuộc:
- Số tokens/samples và sequence length.
- Batch size và số optimizer updates.
- Kiến trúc và implementation.
- Precision và kernel.
- Hardware utilization.
- Padding, masking và skipped operations.
- Distributed communication.

Khi báo FLOPs, phải nêu quy ước 1 MAC được tính là 1 hay 2 FLOPs và phạm vi phép toán được đếm.

### 2.5. Allocated time và consumed time

Trong cluster hoặc cloud, tài nguyên được cấp phát có thể không được sử dụng liên tục. Cần phân biệt:
- **Allocated hours**: thời gian node/GPU được giữ cho job.
- **Active compute time**: thời gian thiết bị thực sự thực hiện workload.
- **Idle reservation**: thời gian thiết bị đã giữ nhưng chờ dữ liệu, synchronization hoặc tác vụ khác.
- **Queue time**: thời gian chờ scheduler cấp tài nguyên; thường không tính là accelerator-hours nhưng có thể ảnh hưởng wall-clock và chi phí dịch vụ.

Nếu cloud billing tính theo thời gian instance tồn tại, idle reservation vẫn có thể bị tính tiền. Báo cáo cần nêu đang dùng metric nào.

## 3. Tính compute cost cho toàn bộ chiến dịch

Một nghiên cứu thường gồm nhiều run, không chỉ một lần huấn luyện cuối.

### 3.1. Các giai đoạn cần tính

| Giai đoạn | Ví dụ tài nguyên |
|---|---|
| Data preparation | CPU-hours, storage, preprocessing accelerators |
| Feature extraction | CPU/GPU/NPU-hours |
| Architecture search | GPU-hours của từng candidate |
| Hyperparameter tuning | GPU-hours của mọi trial |
| Main training | GPU-hours của final runs và seeds |
| Evaluation | CPU/GPU-hours, inference queries |
| Profiling | Accelerator-hours của profiling runs |
| Failed runs/retries | Tài nguyên đã tiêu thụ trước khi thất bại |
| Ablations | GPU-hours của các cấu hình loại bỏ thành phần |
| Deployment tests | Device-hours, energy và latency tests |

Không tính lại một tài nguyên hai lần. Ví dụ, nếu cloud invoice đã tính instance-hours, không cộng thêm GPU-hours thành một khoản tiền thứ hai; GPU-hours chỉ có thể được báo như một chỉ số sử dụng bổ sung.

### 3.2. Tổng GPU-hours

Với các giai đoạn có cùng loại GPU:

\[
H_{\mathrm{total}}
=
\sum_{r=1}^{R} n_r t_r.
\]

Ví dụ minh họa:

| Giai đoạn | Số GPU | Wall-clock | GPU-hours |
|---|---:|---:|---:|
| Main training | 8 | 5 giờ | 40 |
| Hyperparameter search | 4 | 0,75 giờ × 12 trials | 36 |
| Evaluation | 2 | 0,5 giờ | 1 |
| Failed runs/retries | 4 | 0,25 giờ × 2 | 2 |
| **Tổng** | | | **79 GPU-hours** |

Nếu trials chạy song song, wall-clock của campaign không bằng tổng thời gian từng trial; GPU-hours vẫn được cộng theo từng trial. Cần báo cả hai.

### 3.3. Chi phí tiền tệ

Nếu giá thiết bị được tính theo giờ:

\[
C_{\mathrm{compute}}
=
\sum_k H_k r_k,
\]

trong đó \(H_k\) là số giờ của loại tài nguyên k và \(r_k\) là đơn giá tương ứng.

Tổng chi phí cloud có thể còn gồm:
- CPU instance.
- RAM hoặc instance class.
- Storage snapshots và object storage.
- Network egress.
- Managed training service.
- Logging, monitoring và artifact registry.

Nên tách compute cost, storage cost và data transfer cost. Giá cloud thay đổi theo region, thời điểm, discount và hợp đồng; dùng hóa đơn thực tế hoặc đơn giá có ngày hiệu lực, không dùng một mức giá chung không rõ nguồn.

### 3.4. Tuning budget và số lần thử

Cần ghi:
- Tổng số trials đã khởi chạy.
- Số trials hoàn thành.
- Số trials thất bại hoặc bị dừng sớm.
- Search space và sampling strategy.
- Số seeds cho mỗi cấu hình.
- Tiêu chí chọn checkpoint/best trial.
- Có dùng early stopping hay không.

Chỉ báo trial tốt nhất mà bỏ qua các trial đã tiêu thụ tài nguyên sẽ làm sai lệch compute budget của nghiên cứu.

## 4. Đo hiệu quả sử dụng tài nguyên

### 4.1. Throughput

Throughput mô tả số lượng công việc hoàn thành trong một đơn vị thời gian:
- Images/second.
- Samples/second.
- Tokens/second.
- Sequences/second.
- Graphs/nodes/edges per second.

Luôn ghi batch size, sequence length, precision, hardware và phạm vi đo. Tokens/s của prompt processing và generation có thể khác nhau; không gộp nếu workload khác nhau.

### 4.2. Latency

Latency là thời gian cho một request hoặc một step. Nên báo:
- Mean.
- Median/p50.
- p90 hoặc p95.
- p99 khi tail latency quan trọng.

Với GPU bất đồng bộ, cần synchronize đúng cách khi đo host wall-clock. Với CUDA events, đo thời gian trên GPU stream. Hai cách đo trả lời các câu hỏi khác nhau.

### 4.3. Utilization

GPU utilization, SM utilization, memory utilization và power utilization không giống nhau. GPU utilization cao không bảo đảm compute hiệu quả; một workload có thể dùng GPU liên tục nhưng chủ yếu chờ memory hoặc chạy kernel không tối ưu.

Nên ghi:
- GPU utilization trung bình và phân phối.
- Memory used/peak.
- Power draw.
- Data loader wait time.
- Communication/all-reduce time.
- CPU utilization.
- Accelerator idle gaps.

### 4.4. Peak memory

Peak memory cần đo trong workload đại diện, gồm batch size lớn nhất và sequence length lớn nhất. Phân biệt:
- Allocated memory.
- Reserved/cached memory.
- Model weights.
- Activations.
- Optimizer states.
- Communication/workspace buffers.

Đối với inference, ghi rõ memory sau load, sau warmup và ở concurrency mục tiêu.

## 5. Đo wall-clock và GPU time trong PyTorch

### 5.1. Đo GPU execution bằng CUDA events

CUDA events đo thời gian giữa hai điểm trên GPU stream. Chúng phù hợp để đo vùng GPU workload sau khi warmup:

~~~python
import torch

def benchmark_cuda_region(step_fn, warmup=20, iterations=100):
    for _ in range(warmup):
        step_fn()

    torch.cuda.synchronize()

    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)

    start.record()
    for _ in range(iterations):
        step_fn()
    end.record()

    torch.cuda.synchronize()
    total_ms = start.elapsed_time(end)

    return {
        "total_gpu_ms": total_ms,
        "mean_gpu_ms_per_iteration": total_ms / iterations,
        "iterations_per_second": iterations / (total_ms / 1000.0),
    }
~~~

Hàm đo vùng GPU được đưa lên stream, không tự động bao gồm thời gian CPU chuẩn bị batch hoặc thời gian data loader chờ dữ liệu. Nếu step_fn có nhiều stream, cần đảm bảo event đo đúng dependencies.

### 5.2. Đo end-to-end wall-clock

~~~python
import time
import torch

def benchmark_end_to_end(run_fn, warmup=10, iterations=50):
    for _ in range(warmup):
        run_fn()

    if torch.cuda.is_available():
        torch.cuda.synchronize()

    start = time.perf_counter()
    for _ in range(iterations):
        run_fn()

    if torch.cuda.is_available():
        torch.cuda.synchronize()

    elapsed = time.perf_counter() - start
    return {
        "wall_clock_seconds": elapsed,
        "mean_seconds_per_run": elapsed / iterations,
        "runs_per_second": iterations / elapsed,
    }
~~~

Đặt data loading, preprocessing và transfer vào run_fn nếu muốn đo end-to-end. Nếu chỉ đo model forward, đặt tên metric là model latency và mô tả phạm vi đó.

### 5.3. Đo peak CUDA memory

~~~python
import torch

def measure_peak_cuda_memory(run_fn):
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()

    run_fn()

    torch.cuda.synchronize()
    return {
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "current_allocated_bytes": torch.cuda.memory_allocated(),
        "current_reserved_bytes": torch.cuda.memory_reserved(),
    }
~~~

Gọi hàm trong process sạch hoặc reset state giữa các cấu hình để tránh cache và allocations của lần chạy trước làm sai lệch so sánh. Peak của một lần run cần được đo trên workload đại diện, không phải batch nhỏ tiện lợi.

## 6. Điện năng và phát thải carbon

### 6.1. Energy

Energy là tích phân công suất theo thời gian:

\[
E=\int_{t_0}^{t_1}P(t)\,dt.
\]

Nếu P tính bằng watt và thời gian tính bằng giây, E tính bằng joule. Đổi sang kWh:

\[
E_{\mathrm{kWh}}=\frac{E_{\mathrm{J}}}{3.6\times10^6}.
\]

Có thể đo bằng:
- Power telemetry của GPU.
- CPU energy counters như RAPL trên phần cứng hỗ trợ.
- Smart PDU hoặc power meter ngoài.
- Cloud/provider energy reports nếu có.
- Board-level telemetry của accelerator.

GPU power draw không phải tổng năng lượng của hệ thống. Nó có thể bỏ qua CPU, RAM, storage, network, cooling và power conversion.

### 6.2. Tích phân công suất rời rạc

Với các mẫu công suất \(P_i\) tại thời điểm \(t_i\), có thể xấp xỉ bằng quy tắc hình thang:

\[
E\approx
\sum_{i=1}^{n-1}
\frac{P_i+P_{i+1}}{2}(t_{i+1}-t_i).
\]

Sampling interval quá thưa có thể bỏ lỡ các spike ngắn. Ghi tần suất lấy mẫu, nguồn telemetry và cách xử lý khoảng trống.

### 6.3. PUE và ranh giới năng lượng

Power Usage Effectiveness (PUE) là tỷ lệ giữa tổng năng lượng cơ sở hạ tầng trung tâm dữ liệu và năng lượng IT:

\[
PUE=\frac{E_{\mathrm{facility}}}{E_{\mathrm{IT}}}.
\]

Nếu có IT energy và PUE phù hợp:

\[
E_{\mathrm{facility}}=E_{\mathrm{IT}}\times PUE.
\]

Nếu chỉ đo GPU energy, không được gọi đó là IT energy đầy đủ. Có thể báo GPU-only energy như lower-bound estimate và nêu rõ chưa bao gồm CPU/RAM/network/cooling.

Không nhân PUE nếu nguồn telemetry đã báo facility energy; tránh tính hai lần cooling overhead.

### 6.4. Ước lượng carbon emissions

Ước lượng phát thải vận hành:

\[
CO_{2}e
=
E_{\mathrm{facility,kWh}}
\times
CI_{\mathrm{kgCO_2e/kWh}},
\]

trong đó CI là carbon intensity của điện lưới theo địa điểm và thời gian tương ứng.

Nếu chỉ có IT energy, có thể ước lượng facility energy bằng PUE khi có số liệu phù hợp. Nếu dùng GPU-only energy, phải báo rõ đây là ước lượng một phần và không đại diện tổng phát thải của hệ thống.

### 6.5. Carbon intensity thay đổi theo thời gian và địa điểm

Carbon intensity có thể khác nhau theo:
- Quốc gia/vùng lưới điện.
- Thời điểm trong ngày.
- Mùa và điều kiện thời tiết.
- Cách tính location-based hoặc market-based.
- Nguồn dữ liệu và năm phát hành.

Báo cáo cần ghi nguồn, timestamp, region, đơn vị và phương pháp. Không dùng một hệ số carbon toàn cầu duy nhất như thể áp dụng chính xác cho mọi workload.

### 6.6. Phát thải hàm chứa và vòng đời phần cứng

Operational emissions từ điện năng không bao gồm toàn bộ embodied emissions của việc sản xuất GPU/server, xây dựng trung tâm dữ liệu và thay thế thiết bị. Nếu nghiên cứu có đánh giá vòng đời, báo riêng:
- Operational energy/emissions.
- Embodied emissions nếu có phương pháp đáng tin.
- Phạm vi phân bổ thiết bị theo thời gian sử dụng hoặc workload.
- Giả định về tuổi thọ, utilization và hạ tầng.

Không cộng các đại lượng có ranh giới khác nhau nếu chưa chuẩn hóa phương pháp.

## 7. Đo GPU power bằng NVML

Trên NVIDIA GPU, NVML có thể cung cấp power draw theo milliwatt. Ví dụ dưới đây lấy mẫu một GPU trong khoảng đo và tích phân gần đúng. Cần cài binding NVML phù hợp và chạy trên thiết bị có hỗ trợ.

~~~python
import time
from pynvml import (
    nvmlInit,
    nvmlShutdown,
    nvmlDeviceGetHandleByIndex,
    nvmlDeviceGetPowerUsage,
)

def sample_gpu_energy(device_index=0, duration_seconds=60, interval=0.2):
    nvmlInit()
    handle = nvmlDeviceGetHandleByIndex(device_index)
    samples = []

    try:
        start = time.perf_counter()
        while True:
            now = time.perf_counter()
            power_watts = nvmlDeviceGetPowerUsage(handle) / 1000.0
            samples.append((now, power_watts))

            if now - start >= duration_seconds:
                break

            time.sleep(interval)
    finally:
        nvmlShutdown()

    energy_joules = 0.0
    for (t0, p0), (t1, p1) in zip(samples, samples[1:]):
        energy_joules += 0.5 * (p0 + p1) * (t1 - t0)

    return {
        "sample_count": len(samples),
        "gpu_energy_joules": energy_joules,
        "gpu_energy_kwh": energy_joules / 3_600_000,
        "mean_gpu_power_watts": (
            energy_joules / (samples[-1][0] - samples[0][0])
            if len(samples) > 1 else 0.0
        ),
    }
~~~

Lưu ý:
- Đây là energy của GPU được lấy mẫu, không phải toàn node.
- NVML thường báo công suất của toàn device; nếu GPU dùng chung, mức đo có thể bao gồm workload của process khác. Ưu tiên node/GPU độc quyền hoặc ghi rõ giới hạn attribution.
- Power telemetry có thể được average hoặc cập nhật theo chu kỳ phần cứng.
- Nếu có nhiều GPU, đo từng device và cộng energy theo cùng khoảng thời gian.
- Trừ idle baseline chỉ khi mục tiêu là incremental energy và cách đo được mô tả rõ; báo cả gross energy nếu có thể.
- Không so sánh các lần đo nếu một lần tính GPU-only và lần khác tính toàn hệ thống.

## 8. So sánh công bằng giữa các thí nghiệm

### 8.1. Cùng dữ liệu và evaluation protocol

So sánh cần giữ nhất quán:
- Dataset version và license/usage conditions.
- Train/validation/test splits.
- Preprocessing và augmentation.
- Evaluation code và metric definitions.
- Input shape, sequence length và batch size.
- Checkpoint selection rule.
- Số seeds và cách tổng hợp kết quả.

Nếu một cấu hình dùng dữ liệu bổ sung hoặc preprocessing khác, phải ghi rõ thay đổi đó.

### 8.2. Cùng compute budget

Khi câu hỏi là “mô hình nào hiệu quả hơn với cùng ngân sách?”, đặt giới hạn compute tương đương:
- Cùng GPU-hours hoặc accelerator-hours theo cùng loại thiết bị.
- Cùng energy budget nếu đo được.
- Cùng số trials/hyperparameter search budget.
- Cùng giới hạn thời gian hoặc tiền tệ.

Không nhất thiết phải cố định đồng thời mọi đại lượng; chọn metric chính phù hợp câu hỏi và báo các đại lượng còn lại.

### 8.3. Cùng số optimizer updates hoặc cùng số samples seen

Hai protocol trả lời các câu hỏi khác nhau:
- Cùng optimizer updates: so sánh tiến triển theo số lần cập nhật.
- Cùng samples/tokens seen: so sánh hiệu quả sử dụng dữ liệu.
- Cùng wall-clock: so sánh tốc độ đạt chất lượng.
- Cùng GPU-hours: so sánh chất lượng trên tài nguyên đã tiêu thụ.

Không kết luận một model hiệu quả hơn chỉ vì nó có accuracy cao hơn khi đã dùng nhiều data exposure hoặc compute hơn.

### 8.4. Hyperparameter tuning budget

Một mô hình được thử 200 cấu hình còn mô hình khác chỉ được thử 5 cấu hình có lợi thế tìm kiếm đáng kể. Nên:
- Đặt tuning budget trước.
- Dùng search space có mức hợp lý tương đương.
- Ghi số trials và tổng tài nguyên.
- Tách tuning cost khỏi final training cost.
- Báo cả best result và phân phối kết quả qua seeds khi phù hợp.

### 8.5. Nhiều seeds và độ bất định

Một lần chạy không mô tả đầy đủ độ biến thiên do initialization, data order và stochastic operations. Khi có thể, chạy nhiều seeds và báo:
- Mean.
- Standard deviation.
- Confidence interval hoặc bootstrap interval.
- Số runs.
- Quy tắc chọn checkpoint.

Không chỉ báo best seed. Nếu ngân sách hạn chế, ghi rõ số seeds và giới hạn suy luận.

## 9. Reproducibility có những mức nào?

### 9.1. Bitwise reproducibility

Bitwise reproducibility nghĩa là cùng input, cùng môi trường và cùng quy trình tạo ra output giống từng bit.

Điều này khó bảo đảm trên mọi GPU và backend vì:
- Floating-point addition không associative.
- Parallel reduction có thứ tự khác nhau.
- Kernel có thể nondeterministic.
- Distributed all-reduce có topology và ordering khác.
- Driver/compiler/library có thể thay đổi.

Bitwise reproducibility thường chỉ khả thi trong môi trường được kiểm soát chặt và với các operation deterministic được hỗ trợ.

### 9.2. Statistical reproducibility

Statistical reproducibility yêu cầu kết quả lặp lại có phân phối hoặc thống kê tương đương trong sai số chấp nhận được, dù từng giá trị không giống bitwise.

Ví dụ, accuracy qua nhiều seeds có mean và confidence interval tương tự. Đây thường là mục tiêu thực tế khi phần cứng hoặc kernel có nondeterminism không thể tránh.

### 9.3. Procedural reproducibility

Procedural reproducibility nghĩa là người khác có đủ thông tin để tái tạo quy trình:
- Code và revision.
- Dataset/version/splits.
- Config và hyperparameters.
- Software/hardware environment.
- Seeds và determinism settings.
- Training/evaluation commands.
- Checkpoints hoặc hướng dẫn lấy artifact.
- Metric definitions và reporting scripts.

Có thể tái tạo quy trình mà kết quả không hoàn toàn giống do môi trường khác; mức khác biệt cần được giải thích.

### 9.4. Phải nêu mức kỳ vọng

Trong báo cáo, nói rõ mục tiêu là:
- Bitwise reproducibility trong cùng môi trường.
- Statistical reproducibility qua nhiều runs.
- Procedural reproducibility cho nhóm độc lập.

Không dùng từ “reproducible” mà không nêu tiêu chí kiểm tra.

## 10. Randomness và deterministic execution

### 10.1. Các nguồn randomness

Randomness có thể đến từ:
- Model initialization.
- Data shuffling và sampling.
- Data augmentation.
- Dropout và stochastic depth.
- Random crop/masking.
- Worker processes trong DataLoader.
- DistributedSampler.
- Randomized algorithms và search.
- Nondeterministic GPU kernels.

Đặt một seed duy nhất không tự động kiểm soát tất cả các nguồn này.

### 10.2. Seed Python, NumPy và PyTorch

Ví dụ helper đặt seed cơ bản:

~~~python
import random
import numpy as np
import torch

def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
~~~

Đây là bước nền tảng, không bảo đảm mọi operator deterministic. DataLoader workers và external libraries có thể cần seed riêng.

### 10.3. Deterministic algorithms

~~~python
import torch

def configure_determinism():
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)
~~~

PyTorch có thể báo lỗi nếu một operation không có deterministic implementation. Không nên âm thầm bỏ qua lỗi đó nếu mục tiêu nghiên cứu yêu cầu deterministic execution. Có thể thay operation, chọn implementation khác hoặc ghi rõ ngoại lệ.

Deterministic algorithms có thể làm chậm training hoặc tăng memory. Báo cấu hình deterministic và chi phí performance của nó.

### 10.4. CUBLAS workspace configuration

Một số CUDA operations cần workspace setting để deterministic behavior. Biến môi trường CUBLAS_WORKSPACE_CONFIG phải được đặt trước khi CUDA context được khởi tạo; giá trị được hỗ trợ phụ thuộc CUDA/PyTorch version.

Ví dụ shell minh họa:

~~~bash
export CUBLAS_WORKSPACE_CONFIG=:4096:8
python train.py
~~~

Trên Windows PowerShell, cách đặt biến môi trường khác shell POSIX. Ghi lại giá trị thực tế trong experiment manifest. Nếu setting không áp dụng hoặc operation không hỗ trợ deterministic mode, nêu rõ giới hạn.

### 10.5. DataLoader worker seeding

~~~python
import random
import numpy as np
import torch

def seed_worker(worker_id):
    worker_seed = torch.initial_seed() % (2**32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)

generator = torch.Generator()
generator.manual_seed(1234)

train_loader = torch.utils.data.DataLoader(
    train_dataset,
    batch_size=64,
    shuffle=True,
    num_workers=4,
    worker_init_fn=seed_worker,
    generator=generator,
)
~~~

Trong distributed training, mỗi rank cần sampler và seed policy phù hợp. Gọi DistributedSampler.set_epoch(epoch) để thay đổi shuffle deterministically theo epoch; ghi world size và sampler configuration vì thay topology có thể thay đổi thứ tự dữ liệu.

## 11. Dataset lineage và split reproducibility

### 11.1. Dataset identity

Tên dataset không đủ để xác định dữ liệu đã dùng. Nên ghi:
- Dataset name và version.
- Nguồn và ngày snapshot.
- License/usage terms.
- File manifest hoặc immutable object version.
- Số samples, entities, classes và tokens.
- Quy tắc loại bỏ records.
- Hash/fingerprint của manifest nếu phù hợp.
- Data transformation version.

Không cần công khai raw identifiers hoặc hash có thể bị dò ngược từ dữ liệu nhạy cảm. Fingerprint nên áp dụng trên manifest đã kiểm soát và không thay thế access control.

### 11.2. Split definitions

Ghi:
- Train/validation/test IDs hoặc immutable split manifest.
- Split seed và grouping rule.
- Entity/person-level grouping nếu cần.
- Temporal boundaries cho time series.
- Deduplication policy.
- Class distribution và sample counts.
- Có thay đổi split sau khi xem test results hay không.

Không chỉ lưu tỷ lệ 80/10/10; cần lưu cách chọn bản ghi cụ thể.

### 11.3. Preprocessing lineage

Mỗi transformation cần ghi:
- Code/version.
- Parameters.
- Fit chỉ trên train hay trên toàn bộ dữ liệu.
- Tokenizer/vocabulary version.
- Normalization statistics.
- Image resize/crop policy.
- Audio resampling/filter settings.
- Time-series windowing and imputation.
- Graph construction and sampling.

Nếu preprocessing học tham số từ dữ liệu, tránh fit trên test để không gây leakage.

## 12. Code, configuration và software environment

### 12.1. Code revision

Mỗi experiment nên lưu:
- Git commit SHA.
- Branch hoặc release tag.
- Working tree có dirty changes hay không.
- Patch/diff nếu chạy với thay đổi chưa commit.
- Training entrypoint và command.
- Config file và resolved config.

Commit SHA không đủ nếu code đang có thay đổi chưa commit. Hãy lưu patch hoặc commit changes trước khi chạy benchmark quan trọng.

### 12.2. Software versions

Ghi ít nhất:
- Operating system và kernel.
- Python version.
- PyTorch version.
- CUDA runtime/toolkit version.
- cuDNN version.
- NVIDIA driver.
- Compiler and accelerator runtime.
- Libraries như torchvision, transformers, tokenizers, Opacus.
- Container image digest hoặc environment lockfile.

Một package version có thể phụ thuộc build flags và binary wheel. Nếu cần tái lập chặt, lưu environment lockfile và container digest.

### 12.3. Hardware inventory

Ghi:
- CPU model và số core.
- RAM capacity.
- GPU/accelerator model và số lượng.
- Device memory.
- Compute capability hoặc accelerator generation.
- Interconnect và topology nếu distributed.
- Storage type và network.
- Power limit/clock settings nếu được thay đổi.

Nếu dùng shared cluster, ghi loại node và cấu hình được cấp phát; không cần công khai host identifiers nhạy cảm.

### 12.4. PyTorch environment manifest

~~~python
import platform
import sys
import torch

def collect_environment():
    result = {
        "python": sys.version,
        "platform": platform.platform(),
        "pytorch": torch.__version__,
        "cuda_runtime": torch.version.cuda,
        "cudnn": (
            torch.backends.cudnn.version()
            if torch.backends.cudnn.is_available()
            else None
        ),
        "cuda_available": torch.cuda.is_available(),
    }

    if torch.cuda.is_available():
        result["devices"] = []
        for index in range(torch.cuda.device_count()):
            props = torch.cuda.get_device_properties(index)
            result["devices"].append({
                "index": index,
                "name": props.name,
                "capability": torch.cuda.get_device_capability(index),
                "memory_bytes": props.total_memory,
            })

    return result
~~~

Bổ sung driver version, package versions, Git revision, container digest và environment variables từ hệ thống quản lý experiment. Không đưa credentials, access tokens hoặc private host details vào manifest chia sẻ.

## 13. Experiment manifest

Manifest là bản ghi máy đọc được về một lần chạy. Có thể lưu JSON/YAML hoặc dùng experiment tracker; điều quan trọng là trường dữ liệu rõ ràng và không bị sửa sau khi run kết thúc.

### 13.1. Các nhóm trường

| Nhóm | Trường gợi ý |
|---|---|
| Identity | experiment_id, run_id, timestamp |
| Research | hypothesis, objective, owner |
| Code | git_commit, dirty_diff, entrypoint |
| Data | dataset_version, split_id, preprocessing_version |
| Model | architecture, parameter_count, initialization |
| Training | optimizer, LR, batch, epochs, steps, precision |
| Randomness | seeds, sampler, deterministic flags |
| Hardware | device_type, count, topology, memory |
| Software | OS, Python, PyTorch, CUDA, driver, libraries |
| Resources | wall_clock, GPU-hours, CPU-hours, energy |
| Results | metrics, checkpoint_id, evaluation_protocol |
| Status | completed, failed, early_stopped, reason |

### 13.2. Ví dụ manifest YAML

~~~yaml
experiment_id: vision-small-2026-001
run_id: seed-1234
created_at_utc: "2026-12-15T10:00:00Z"

research:
  objective: "Compare compact CNN variants"
  hypothesis: "Depthwise blocks reduce target-device latency"

code:
  git_commit: "REPLACE_WITH_COMMIT_SHA"
  working_tree_dirty: false
  entrypoint: "train.py"

data:
  dataset_version: "dataset-v3"
  split_manifest: "splits-v3.json"
  preprocessing_version: "preprocess-v2"

model:
  architecture: "small_cnn"
  width_multiplier: 0.75
  parameter_count: 1250000

training:
  seed: 1234
  epochs: 100
  optimizer: "AdamW"
  learning_rate: 0.0003
  per_device_batch: 64
  world_size: 1
  precision: "bf16-mixed"
  optimizer_steps: 18000

environment:
  python: "RECORD_ACTUAL_VERSION"
  pytorch: "RECORD_ACTUAL_VERSION"
  cuda: "RECORD_ACTUAL_VERSION"
  gpu: "RECORD_ACTUAL_DEVICE"

resources:
  wall_clock_seconds: null
  gpu_hours: null
  energy_kwh: null
  carbon_kg_co2e: null

results:
  validation_accuracy: null
  test_accuracy: null
  checkpoint: "checkpoint-best.pt"

status: "completed"
~~~

Các giá trị placeholder phải được thay bằng dữ liệu thực tế. Nếu một trường không đo được, để null và giải thích trong báo cáo thay vì tự điền số ước đoán.

### 13.3. Immutable run records

Khi run bắt đầu, ghi config đã resolve. Khi run kết thúc, append metrics và resource usage. Tránh sửa config lịch sử để làm cho nó giống cấu hình mới; nếu có correction, ghi revision và lý do.

## 14. Checkpoint và khả năng resume

Checkpoint tốt không chỉ chứa model weights. Để resume gần đúng trạng thái trước đó, cần lưu:
- Model state.
- Optimizer state.
- Scheduler state.
- GradScaler state nếu dùng AMP.
- Epoch và global optimizer step.
- Sampler epoch và progress nếu hỗ trợ.
- Python, NumPy, Torch CPU và CUDA RNG states.
- Config đã resolve.
- Dataset/split identifiers.
- Code revision và environment metadata.
- Best metric/checkpoint selection state.

Khi khôi phục, tạo model/optimizer/scheduler/scaler với cùng cấu trúc trước, sau đó load state tương ứng và phục hồi RNG trước khi tạo iterator dữ liệu tiếp theo. Nếu dùng distributed sampler, khôi phục epoch và vị trí dữ liệu theo khả năng của pipeline.

~~~python
import random
import numpy as np
import torch

def save_training_checkpoint(
    path,
    model,
    optimizer,
    scheduler,
    scaler,
    epoch,
    global_step,
    config,
    metadata,
):
    checkpoint = {
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "scheduler": (
            scheduler.state_dict() if scheduler is not None else None
        ),
        "scaler": (
            scaler.state_dict() if scaler is not None else None
        ),
        "epoch": epoch,
        "global_step": global_step,
        "config": config,
        "metadata": metadata,
        "rng": {
            "python": random.getstate(),
            "numpy": np.random.get_state(),
            "torch_cpu": torch.get_rng_state(),
            "torch_cuda": (
                torch.cuda.get_rng_state_all()
                if torch.cuda.is_available()
                else None
            ),
        },
    }
    torch.save(checkpoint, path)
~~~

Ví dụ khôi phục phần state cốt lõi:

~~~python
import random
import numpy as np
import torch

def restore_training_checkpoint(
    checkpoint,
    model,
    optimizer,
    scheduler=None,
    scaler=None,
):
    model.load_state_dict(checkpoint["model"])
    optimizer.load_state_dict(checkpoint["optimizer"])

    if scheduler is not None and checkpoint["scheduler"] is not None:
        scheduler.load_state_dict(checkpoint["scheduler"])
    if scaler is not None and checkpoint["scaler"] is not None:
        scaler.load_state_dict(checkpoint["scaler"])

    rng = checkpoint["rng"]
    random.setstate(rng["python"])
    np.random.set_state(rng["numpy"])
    torch.set_rng_state(rng["torch_cpu"])
    if torch.cuda.is_available() and rng["torch_cuda"] is not None:
        torch.cuda.set_rng_state_all(rng["torch_cuda"])

    return checkpoint["epoch"], checkpoint["global_step"]
~~~

Khi load, chỉ mở checkpoint từ nguồn tin cậy; checkpoint có thể chứa dữ liệu được pickle. Dùng API loading an toàn phù hợp phiên bản PyTorch và cấu trúc checkpoint của project.

### 14.1. Resume không luôn giống uninterrupted run

Ngay cả khi khôi phục RNG states, resume có thể khác nếu:
- DataLoader workers đang ở trạng thái giữa epoch.
- Prefetch queue đã chứa samples.
- Distributed topology thay đổi.
- Kernel hoặc software version khác.
- Checkpoint được lưu giữa accumulation window.
- Một optimizer update đã bắt đầu nhưng chưa hoàn tất.
- External data source thay đổi.

Để resume nhất quán, ưu tiên lưu tại optimizer-step boundary và ghi sampler/data progress. Nếu không thể khôi phục chính xác worker state, nêu mức tái lập kỳ vọng.

## 15. Quản lý nhiều seeds và tổng hợp kết quả

### 15.1. Seed policy

Ghi seed cho:
- Python random.
- NumPy.
- PyTorch CPU.
- PyTorch CUDA từng device.
- DataLoader generator/workers.
- DistributedSampler.
- Augmentation library.
- Hyperparameter search sampler.

Một experiment có thể có master seed và derived seeds cho từng component. Quy tắc tạo seed phải được lưu để người khác tái lập.

### 15.2. Tổng hợp thống kê

Với metric \(x_1,\ldots,x_n\), mean:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i.
\]

Sample standard deviation:

\[
s=
\sqrt{
\frac{1}{n-1}
\sum_{i=1}^{n}(x_i-\bar{x})^2
}.
\]

Báo mean ± standard deviation cùng số runs. Nếu dùng confidence interval, nêu phương pháp (ví dụ bootstrap hoặc t-interval) và đơn vị resampling phù hợp. Với dữ liệu có nhiều samples từ cùng một subject, không coi mọi sample là độc lập khi tính uncertainty.

### 15.3. Best checkpoint và final checkpoint

Phân biệt:
- Last checkpoint: weights ở optimizer step cuối.
- Best validation checkpoint: checkpoint có validation metric tốt nhất theo rule định trước.
- Test checkpoint: checkpoint được chọn trước khi chạy test.

Không chọn checkpoint theo test metric rồi báo kết quả test như evaluation độc lập.

## 16. Theo dõi chi phí theo từng run

Một bảng experiment log giúp tổng hợp compute:

| Run ID | Seed | Device | Count | Wall-clock h | GPU-hours | Status | Notes |
|---|---:|---|---:|---:|---:|---|---|
| run-001 | 1 | GPU-A | 4 | 2,0 | 8,0 | completed | baseline |
| run-002 | 2 | GPU-A | 4 | 2,1 | 8,4 | completed | second seed |
| run-003 | 3 | GPU-A | 4 | 0,4 | 1,6 | failed | OOM |
| run-004 | 4 | GPU-A | 4 | 1,0 | 4,0 | early_stopped | no improvement |

Các run failed hoặc early-stopped vẫn đã tiêu thụ tài nguyên và nên được ghi trong campaign total. Nếu run bị preempted, ghi thời gian đã tiêu thụ trước khi dừng và có tính vào billing hay không.

### 16.1. Tổng hợp campaign

Báo cáo campaign có thể tách:
- Final model training.
- Hyperparameter search.
- Ablations.
- Seeds/repeats.
- Evaluation.
- Failed runs/retries.
- Profiling and deployment validation.

Bảng này giúp người đọc thấy kết quả cuối là sản phẩm của bao nhiêu compute, không chỉ chi phí của checkpoint được công bố.

## 17. Inference cost và chi phí vòng đời

Training không phải chi phí duy nhất. Với model triển khai lâu dài, inference có thể vượt training cost.

### 17.1. Cost per inference

Nếu một service tiêu thụ energy \(E_{\mathrm{total}}\) cho N requests:

\[
E_{\mathrm{per\ request}}
=
\frac{E_{\mathrm{total}}}{N}.
\]

Có thể tính cost per 1,000 requests hoặc per million tokens. Cần ghi batch/concurrency, input length, output length, cache behavior và idle baseline.

### 17.2. Amortized training cost

Nếu training cost là C và model phục vụ N requests trong vòng đời:

\[
C_{\mathrm{amortized/request}}=\frac{C}{N}.
\]

Đây là phép phân bổ đơn giản, không phải total cost of ownership. Cần cộng inference, storage, monitoring, retraining, model updates và serving infrastructure nếu đánh giá vòng đời.

### 17.3. Model refresh

Nếu model retrain hàng tuần hoặc mỗi tháng, training cost lặp lại. Báo tần suất retraining và số lượng deployment replicas để đánh giá chi phí dài hạn.

## 18. Báo cáo energy/carbon với độ bất định

Energy và carbon thường là ước lượng, không phải con số tuyệt đối. Nguồn bất định:
- Sampling interval và telemetry resolution.
- Power sensor calibration.
- Idle power baseline.
- CPU/RAM/network bị bỏ sót.
- PUE theo năm hoặc trung tâm dữ liệu.
- Carbon intensity theo vùng và thời điểm.
- Shared infrastructure allocation.

### 18.1. Báo range thay vì độ chính xác giả

Nếu PUE hoặc carbon intensity chỉ có range, tính một khoảng phát thải theo giả định thấp/cao. Ví dụ:
- IT energy: đo được.
- PUE: lấy từ báo cáo trung tâm dữ liệu trong một khoảng thời gian.
- Carbon intensity: lấy từ grid data theo vùng và thời điểm.

Báo cả inputs và range. Không báo số thập phân quá chi tiết khi nguồn đo chỉ có độ chính xác thấp.

### 18.2. Location-based và market-based

Một số báo cáo điện năng dùng hệ số location-based (theo lưới điện nơi tiêu thụ) và market-based (theo hợp đồng/chứng chỉ năng lượng). Hai phương pháp có ý nghĩa khác nhau; ghi rõ phương pháp và nguồn hệ số.

### 18.3. Carbon-aware scheduling

Nếu workload linh hoạt và hệ thống có dữ liệu carbon intensity đáng tin, có thể cân nhắc chạy job vào thời điểm cường độ carbon thấp hơn. Cần cân bằng với:
- Deadline.
- Queueing và availability.
- Chi phí cloud theo thời điểm.
- Nhiệt và hiệu suất thiết bị.
- Công bằng trong phân bổ cluster.

Không trì hoãn workload quan trọng hoặc vi phạm SLA chỉ để tối ưu một ước lượng carbon thiếu chắc chắn.

## 19. Compute efficiency và quality trade-off

Một mô hình hiệu quả nên được đánh giá bằng chất lượng cùng nguồn lực.

Có thể báo:
- Accuracy/F1/mAP hoặc task-specific metric.
- GPU-hours trên một mức chất lượng.
- Samples/tokens per GPU-hour.
- Joules per sample/token.
- Carbon estimate per training campaign.
- p50/p95 latency.
- Peak memory.
- Cost per inference.

### 19.1. Quality versus compute curve

Thay vì chỉ báo một điểm cuối, ghi quality theo:
- Optimizer updates.
- Samples/tokens seen.
- Wall-clock.
- GPU-hours.

Điều này cho thấy model nào học nhanh hơn, model nào cần nhiều compute hơn để đạt cùng chất lượng.

### 19.2. Pareto comparison

Một model có thể tốt hơn về quality nhưng kém hơn về energy; model khác có thể nhỏ hơn nhưng latency cao hơn do operator không tối ưu.

Không gộp mọi chỉ số thành một score nếu không có trọng số và mục đích rõ. Có thể trình bày Pareto frontier để người đọc thấy các lựa chọn không bị trội hoàn toàn.

## 20. Quy trình tái lập thực nghiệm

1. Xác định câu hỏi nghiên cứu và metric chính.
2. Chốt dataset version, split manifest và preprocessing.
3. Commit code hoặc lưu patch cùng revision.
4. Tạo environment lockfile/container digest.
5. Ghi hardware inventory và accelerator topology.
6. Đặt seed policy và determinism settings.
7. Lưu resolved experiment config trước khi run.
8. Đo wall-clock, accelerator-hours, peak memory và utilization.
9. Ghi energy/carbon nếu có nguồn đo phù hợp.
10. Lưu checkpoint, optimizer/scheduler/scaler và RNG states.
11. Chạy evaluation bằng protocol cố định.
12. Lặp nhiều seeds nếu ngân sách cho phép.
13. Tổng hợp failed runs, tuning và ablations.
14. Lưu report cùng manifest, logs và artifact IDs.
15. Kiểm tra một run độc lập hoặc reproduction attempt.
16. Nêu giới hạn và phần chưa tái lập được.

### 20.1. Reproduction package

Một package tái lập nên có:
- Source code/revision.
- Environment lockfile hoặc container.
- Dataset access instructions và split manifests.
- Config files.
- Training/evaluation commands.
- Seeds.
- Checkpoint hoặc download location có quyền.
- Resource report.
- Metric scripts.
- Expected output ranges và known nondeterminism.

Không đưa dữ liệu nhạy cảm, secrets hoặc private credentials vào package. Với dataset bị hạn chế, cung cấp thủ tục truy cập và mô tả rõ những gì người tái lập cần được cấp phép.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ báo thời gian của final run | Đánh giá thấp campaign compute | Cộng tuning, ablations, eval và failed runs |
| Nhầm wall-clock với GPU-hours | Sai quy mô tài nguyên | Báo riêng thời gian và số GPU-hours |
| Dùng GPU-hours để so GPU khác thế hệ | Metric không tương đương compute | Ghi model/precision và báo thêm throughput/FLOPs |
| Chỉ báo allocated hours | Có thể không phản ánh active use | Ghi allocated và measured utilization |
| Đo GPU power rồi gọi là system energy | Bỏ qua CPU/RAM/network/cooling | Nêu energy boundary |
| Nhân PUE hai lần | Carbon estimate bị phóng đại | Kiểm tra nguồn energy đã là facility hay IT |
| Dùng carbon intensity không ghi region/time | Kết quả khó kiểm tra | Lưu nguồn, vùng, thời gian và phương pháp |
| Bỏ qua failed runs | Campaign cost thấp giả tạo | Ghi mọi run và trạng thái |
| Chỉ báo best seed | Che giấu variance | Báo số seeds và mean/std/CI |
| Chỉ đặt một seed | Không kiểm soát hết randomness | Seed từng component và ghi policy |
| Cho rằng deterministic flag bảo đảm bitwise trên mọi GPU | Tuyên bố quá mức | Nêu environment và mức reproducibility |
| Không lưu split manifest | Không thể tái tạo dataset cụ thể | Lưu immutable split IDs/version |
| Không lưu dirty diff | Commit SHA không mô tả code chạy | Commit hoặc lưu patch |
| Checkpoint chỉ có model weights | Resume không đúng optimizer/RNG | Lưu optimizer, scheduler, scaler, RNG |
| Không tính inference/retraining cost | Thiếu lifecycle cost | Báo training và serving riêng |
| Ghi số energy/carbon quá chính xác | Tạo cảm giác chính xác giả | Báo range và uncertainty |

## 22. Bài tập tự luyện

**Bài 1 — Wall-clock và GPU-hours.** Một job chạy 6 GPU trong 3,5 giờ. Tính wall-clock và GPU-hours. Nếu job chờ data loader 20% thời gian, giải thích allocated GPU-hours và active compute time khác nhau thế nào.

**Bài 2 — Campaign accounting.** Một nghiên cứu có 4 GPU chạy 2 giờ cho baseline, 8 trials mỗi trial 2 GPU chạy 0,5 giờ, 3 seeds final mỗi seed 4 GPU chạy 1,5 giờ và 2 failed runs mỗi run 4 GPU chạy 0,25 giờ. Tính tổng GPU-hours và giải thích vì sao chỉ báo final training sẽ thiếu.

**Bài 3 — Energy.** Một node có 4 GPU, mỗi GPU trung bình 220 W trong 2 giờ. Tính GPU-only energy theo kWh. Nêu những thành phần còn thiếu nếu muốn ước lượng facility energy.

**Bài 4 — Carbon estimate.** IT energy đo được là 12 kWh, PUE giả định 1,3 và carbon intensity là 0,45 kgCO2e/kWh. Tính phát thải vận hành ước lượng. Nêu hai nguồn bất định.

**Bài 5 — Reproducibility.** Phân biệt bitwise, statistical và procedural reproducibility. Cho ví dụ một trường hợp cùng seed nhưng output vẫn khác.

**Bài 6 — Determinism.** Một phép toán CUDA không có deterministic implementation và PyTorch deterministic mode báo lỗi. Nhóm nghiên cứu nên xử lý và ghi nhận thế nào?

**Bài 7 — Experiment manifest.** Liệt kê ít nhất 12 trường cần có trong manifest cho một thí nghiệm Transformer, bao gồm data, code, software, hardware, seed, compute và evaluation.

**Bài 8 — Báo cáo nghiên cứu.** Bạn so sánh hai mô hình có chất lượng gần nhau nhưng một mô hình dùng gấp ba GPU-hours và nhiều tuning trials hơn. Hãy thiết kế bảng báo cáo để người đọc đánh giá quality, compute, energy, uncertainty và reproducibility.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Wall-clock là 3,5 giờ; GPU-hours là \(6\times3,5=21\). Nếu chờ data loader 20%, allocated GPU-hours vẫn có thể là 21 nếu GPU bị giữ suốt job; active compute time thấp hơn và cần telemetry để đo.
2. Baseline: \(4\times2=8\). Tuning: \(8\times2\times0,5=8\). Final: \(3\times4\times1,5=18\). Failed: \(2\times4\times0,25=2\). Tổng là 36 GPU-hours. Chỉ báo final sẽ bỏ 18 GPU-hours từ tuning/baseline/failed runs.
3. GPU-only energy \(=4\times220\times2=1760\) Wh \(=1,76\) kWh. Còn CPU, RAM, storage, network, cooling, power conversion và idle baseline.
4. Facility energy ước lượng \(=12\times1,3=15,6\) kWh. Phát thải \(=15,6\times0,45=7,02\) kgCO2e. Bất định có thể đến từ PUE không đúng thời điểm, carbon intensity theo vùng/giờ, ranh giới IT energy và sampling power.
5. Bitwise: output giống từng bit trong môi trường xác định. Statistical: phân phối/metric qua runs tương đương trong sai số. Procedural: đủ code/data/config để chạy lại. Cùng seed nhưng GPU kernel nondeterministic hoặc reduction order khác có thể cho output khác.
6. Xác định operation, thay bằng implementation deterministic nếu phù hợp; nếu không thể, ghi rõ ngoại lệ, phiên bản, ảnh hưởng và mức reproducibility. Không tuyên bố bitwise deterministic.
7. Experiment ID, dataset/version/split, preprocessing, git SHA/dirty diff, architecture, optimizer/LR, batch/sequence length, seed, precision, GPU model/count, CUDA/PyTorch/driver, steps/tokens, wall-clock, GPU-hours, metrics, checkpoint ID.
8. Báo quality và CI qua seeds; campaign GPU-hours tách tuning/final/failed; số trials và search space; energy/carbon boundary và uncertainty; hardware/software manifest; quality-vs-compute curve; checkpoint/config/data lineage. Nêu rõ protocol cùng budget và giới hạn so sánh.

</details>

## Ghi nhớ khi áp dụng

- Wall-clock, GPU-hours, CPU-hours, FLOPs và energy là các đại lượng khác nhau; báo riêng và định nghĩa cách đo.
- Tính cả preprocessing, tuning, ablations, evaluation, profiling, failed runs và retries trong campaign compute.
- Ghi allocated time và active utilization khi có thể; cloud billing có thể tính cả thời gian idle reservation.
- GPU power chỉ là một phần của system energy; nêu ranh giới đo, PUE và carbon intensity theo vùng/thời gian.
- Báo nguồn và độ bất định của carbon estimate; không tạo độ chính xác giả.
- So sánh mô hình theo cùng compute budget, samples/tokens, optimizer updates hoặc wall-clock tùy câu hỏi.
- Ghi nhiều seeds, seed policy và nondeterministic operations; không hứa bitwise reproducibility khi không kiểm soát được.
- Lưu dataset/split/preprocessing lineage, code revision, environment, hardware, config và checkpoint states.
- Checkpoint để resume nên có optimizer, scheduler, scaler, global step và RNG states, không chỉ model weights.
- Báo cả chất lượng, chi phí, energy, uncertainty và điều kiện tái lập để người khác kiểm tra kết quả.
