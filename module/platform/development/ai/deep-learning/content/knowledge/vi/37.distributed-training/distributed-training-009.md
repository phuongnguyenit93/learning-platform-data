# Đo chi phí truyền thông, thời gian chờ và mức sử dụng thiết bị

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Huấn luyện phân tán  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào đo lường communication cost, synchronization wait và device utilization trong quá trình huấn luyện trên nhiều GPU hoặc nhiều máy.

Huấn luyện phân tán giúp tăng thông lượng và mở rộng mô hình, nhưng thêm chi phí truyền tensor, đồng bộ giữa các tiến trình và chờ thiết bị chậm nhất. Một job dùng nhiều GPU chưa chắc nhanh hơn một GPU: GPU có thể chờ gradient từ rank khác, mạng có thể nghẽn, DataLoader có thể cấp dữ liệu chậm hoặc một rank bị straggler kéo cả nhóm xuống.

Để tìm đúng nút thắt, cần đo ba nhóm đại lượng riêng:

- **Communication cost:** số byte logic được trao đổi, số collective calls, thời gian mỗi bucket/collective và băng thông hiệu dụng.
- **Waiting and synchronization:** thời gian một rank phải chờ dữ liệu, collective hoặc rank khác; phần communication còn lộ ra sau khi đã overlap với compute.
- **Device utilization:** mức hoạt động của GPU, CPU, bộ nhớ, storage và network; đồng thời xem timeline kernel để biết thiết bị có đang làm công việc hữu ích hay chỉ bận vì một số kernel ngắn.

Một chỉ số đơn lẻ như GPU utilization 95% hoặc tổng thời gian all-reduce không đủ để kết luận nguyên nhân. Bài học xây dựng cách đo từ công thức latency-bandwidth và ring all-reduce, đến PyTorch Profiler, DDP communication hook, đồng bộ thời gian giữa ranks và công cụ giám sát thiết bị. Cuối cùng, người học sẽ biết đọc kết quả để quyết định nên tăng batch, đổi bucket size, cải thiện overlap, xử lý straggler hay thay đổi parallelism strategy.

Sau bài này, người học có thể:

1. Phân biệt logical communication payload với physical network traffic.
2. Ước lượng byte truyền trong ring all-reduce và hiểu mô hình latency-bandwidth.
3. Đo communication buckets và thời gian collective trong DDP.
4. Phân biệt collective duration với exposed communication wait.
5. Đo step time, data loading wait và độ lệch thời gian giữa các ranks.
6. Đọc GPU/CPU/memory/NIC utilization mà không nhầm utilization với occupancy.
7. Dùng PyTorch Profiler và trace để kiểm tra overlap giữa compute và communication.
8. So sánh scaling efficiency theo số thiết bị và workload.
9. Thiết kế báo cáo profiling có thể tái lập và chọn biện pháp tối ưu dựa trên bằng chứng.

## 1. Vì sao phải đo riêng communication, wait và utilization?

### 1.1. Nhiều GPU không đồng nghĩa nhiều compute hữu ích

Trong Distributed Data Parallel (DDP), mỗi rank thường giữ một bản sao mô hình và xử lý một phần minibatch. Sau backward, các gradient cần được đồng bộ để các bản sao cập nhật nhất quán. Nếu truyền gradient mất nhiều thời gian, GPU có thể chờ collective hoàn tất.

Trong Fully Sharded Data Parallel (FSDP) hoặc ZeRO, tham số và optimizer states được phân mảnh; huấn luyện có thể cần all-gather tham số và reduce-scatter gradient ở nhiều lớp. Trong tensor parallelism, các activation hoặc partial outputs được trao đổi giữa các thiết bị. Trong pipeline parallelism, activation và gradient đi qua các stage. Mỗi chiến lược tạo một mẫu communication khác nhau.

### 1.2. Ba nhóm chỉ số trả lời ba câu hỏi

| Nhóm | Câu hỏi | Chỉ số ví dụ |
|---|---|---|
| Communication | Truyền bao nhiêu và truyền nhanh đến đâu? | Payload bytes, collective count, bucket latency, effective bandwidth |
| Waiting | Thời gian nào bị lộ ra thành chờ? | Step time, data wait, exposed communication, straggler gap |
| Utilization | Thiết bị có bận và bận vì việc gì? | GPU activity, SM activity, memory usage/bandwidth, CPU, NIC |

Communication volume cao không nhất thiết là bottleneck nếu nó được overlap với compute. GPU utilization thấp cũng không chứng minh mạng nghẽn; nguyên nhân có thể là input pipeline, CPU preprocessing hoặc workload quá nhỏ.

### 1.3. Mục tiêu đo lường

Trước khi chạy profiler, xác định câu hỏi:

- Scaling từ 1 lên 8 GPU có giảm step time không?
- DDP có đang chờ all-reduce sau backward không?
- GPU có bị đói dữ liệu từ DataLoader?
- Một rank có chậm hơn các rank còn lại?
- FSDP all-gather làm tăng peak memory hay communication?
- Batch size tăng có cải thiện throughput hay chỉ làm tăng latency?

Mỗi câu hỏi cần một phép đo tương ứng. Tránh thu thập hàng trăm metric rồi chọn một đồ thị phù hợp với giả thuyết có sẵn.

## 2. Từ tensor đến communication payload

### 2.1. Số byte logic của tensor

Với tensor có \(N\) phần tử và mỗi phần tử dùng \(b\) byte:

\[
S=N\times b.
\]

Ví dụ:

- FP32: 4 byte/phần tử.
- FP16 hoặc BF16: 2 byte/phần tử.
- INT8: 1 byte/phần tử.

Đây là kích thước payload logic của tensor. Nó chưa bao gồm protocol headers, padding, retransmission, topology routing hoặc các chi phí ở transport layer.

### 2.2. Payload của gradient

Trong DDP thông thường, nếu gradient của các tham số được đồng bộ ở cùng dtype, tổng payload logic gần bằng:

\[
S_{\mathrm{grad}}=
\sum_{p\in\mathcal P}
\operatorname{numel}(\nabla p)
\times \operatorname{bytesPerElement}(p).
\]

Con số thực tế cần lấy từ gradient buckets hoặc communication buffers. Nó có thể khác tổng số parameter bytes do:

- Tham số không có gradient.
- Gradient accumulation và no_sync.
- Mixed precision hoặc communication compression.
- Bucket padding/alignment.
- Sparse gradients hoặc custom communication hooks.
- Các tensor phụ trợ được đồng bộ.

Không nên mặc định mọi tham số đều tạo một gradient FP32 được truyền trong mỗi optimizer step.

### 2.3. Payload, sent bytes, received bytes và wire bytes

Phân biệt:

- **Payload bytes:** kích thước dữ liệu logic đưa vào collective.
- **Per-rank sent/received bytes:** lượng dữ liệu một rank gửi/nhận theo thuật toán collective.
- **Aggregate traffic:** tổng lượng gửi qua tất cả ranks hoặc links theo cách đếm đã định nghĩa.
- **Wire bytes:** byte thực tế đi qua liên kết, có thể bao gồm framing, protocol overhead, retransmission và routing.

Profiler hoặc communication hook thường đo payload và thời gian ở cấp ứng dụng. Muốn đo wire traffic cần thêm counters từ NIC, switch, fabric hoặc công cụ của hệ thống mạng.

### 2.4. Collective operations thường gặp

| Collective | Chức năng | Ví dụ trong distributed training |
|---|---|---|
| All-reduce | Gộp dữ liệu và trả kết quả cho mọi rank | Đồng bộ gradient trong DDP |
| Reduce-scatter | Reduce rồi chia các phần kết quả cho ranks | Gradient sharding trong FSDP/ZeRO |
| All-gather | Gom các shard để mọi rank nhận đủ tensor | Thu thập tham số khi cần tính forward/backward |
| Broadcast | Gửi dữ liệu từ một rank tới các rank khác | Đồng bộ trạng thái ban đầu |
| All-to-all | Mỗi rank gửi các phần khác nhau tới các rank khác | Một số kiến trúc expert/model parallel |
| Send/recv | Trao đổi điểm-điểm | Pipeline activation/gradient |

Mỗi collective có communication pattern, số vòng truyền và chi phí đồng bộ khác nhau.

## 3. Mô hình latency-bandwidth

### 3.1. Hai thành phần cơ bản

Một mô hình đơn giản cho thời gian truyền một thông điệp:

\[
T_{\mathrm{comm}}\approx \alpha+\frac{S}{B},
\]

trong đó:

- \(\alpha\): latency cố định cho việc khởi tạo/truyền thông điệp.
- \(S\): payload bytes.
- \(B\): bandwidth hiệu dụng, tính bằng byte/giây.

Với tensor nhỏ, latency có thể chiếm phần lớn. Với tensor lớn, bandwidth thường chi phối hơn. Đây là mô hình gần đúng; contention, topology, protocol và concurrency làm thời gian thực khác đi.

### 3.2. Nhiều collective nhỏ

Nếu chia một tensor thành \(K\) collective nhỏ, tổng thời gian có thể gần:

\[
T\approx K\alpha+\frac{\sum_{k=1}^{K}S_k}{B}.
\]

Do đó, nhiều bucket quá nhỏ có thể tăng latency overhead. Tuy nhiên, bucket nhỏ có thể sẵn sàng sớm hơn trong backward và overlap tốt hơn với compute. Tối ưu bucket size là cân bằng giữa launch/latency overhead và khả năng overlap.

### 3.3. Effective bandwidth

Một phép đo gần đúng:

\[
B_{\mathrm{eff}}=\frac{\text{logical bytes transferred}}
{\text{measured communication time}}.
\]

Phải ghi rõ tử số là payload mỗi rank, bytes sent, bytes received hay aggregate traffic; mẫu số là thời gian launch-to-completion hay thời gian kernel trên device. Nếu không, effective bandwidth của hai báo cáo có thể không so sánh được.

### 3.4. Không dùng bandwidth lý thuyết làm kết quả đo

Bandwidth danh nghĩa của NVLink, PCIe hoặc NIC là giới hạn phần cứng trong điều kiện nhất định. Nó không phải băng thông mà collective chắc chắn đạt được. Băng thông hiệu dụng còn phụ thuộc:

- Topology giữa GPU và NIC.
- Số ranks cùng chia sẻ link.
- Collective algorithm.
- Tensor size và bucket layout.
- Concurrent communication.
- CPU launch overhead và synchronization.

## 4. Ước lượng ring all-reduce

### 4.1. Hai pha

Ring all-reduce thường gồm:

1. Reduce-scatter: chia tensor thành các chunks, truyền vòng và cộng dồn partial sums để mỗi rank sở hữu một shard đã reduce.
2. All-gather: truyền các shards đã reduce để mọi rank có toàn bộ kết quả.

Với \(W\) ranks và tensor payload \(S\) bytes, mỗi rank gửi:

\[
V_{\mathrm{send,rank}}
=2\frac{W-1}{W}S.
\]

Mỗi rank cũng nhận cùng lượng dữ liệu trong mô hình ring cân bằng:

\[
V_{\mathrm{recv,rank}}
=2\frac{W-1}{W}S.
\]

Tổng bytes gửi cộng trên tất cả ranks là:

\[
V_{\mathrm{send,all}}
=2(W-1)S.
\]

Đây là lượng dữ liệu logic theo mô hình ring, không phải tổng wire bytes đo từ NIC.

### 4.2. Thời gian ring gần đúng

Với latency mỗi vòng \(\alpha\) và bandwidth link hiệu dụng \(B\), mô hình đơn giản:

\[
T_{\mathrm{ring}}\approx
2(W-1)\alpha+
2\frac{W-1}{W}\frac{S}{B}.
\]

Hạng đầu mô tả số bước truyền có latency; hạng sau mô tả payload trên mỗi rank. Công thức giả định ring cân bằng và bỏ qua nhiều yếu tố triển khai.

### 4.3. Ví dụ 8 ranks

Giả sử một DDP all-reduce đồng bộ payload gradient 1 GiB trên 8 ranks:

\[
V_{\mathrm{send,rank}}
=2\times\frac{7}{8}\times1
=1.75\ \mathrm{GiB}.
\]

Mỗi rank gửi xấp xỉ 1,75 GiB và nhận xấp xỉ 1,75 GiB theo mô hình ring. Tổng bytes gửi của cả 8 ranks là:

\[
8\times1.75=14\ \mathrm{GiB}.
\]

Nếu thực hiện 100 all-reduces có cùng payload, ước lượng bytes gửi trên mỗi rank là 175 GiB. Đây là ví dụ lý thuyết để hiểu cách đếm; NCCL có thể chọn thuật toán khác và DDP thường chia gradient thành nhiều buckets.

### 4.4. Tree và các thuật toán khác

Collective library có thể chọn ring, tree, hierarchical hoặc thuật toán khác tùy tensor size và topology. Ring thường có throughput tốt với payload lớn; tree có thể giảm số bước latency cho một số trường hợp. Không nên suy luận thuật toán NCCL đã dùng chỉ từ số GPU; hãy kiểm tra profiler, NCCL logs hoặc công cụ phù hợp.

## 5. Communication trong các parallelism strategies

### 5.1. Data parallelism

Mỗi rank giữ bản sao mô hình và xử lý batch riêng. DDP đồng bộ gradient, thường qua all-reduce buckets. Communication volume thường tăng theo kích thước gradient và số lần đồng bộ.

### 5.2. Fully Sharded Data Parallel và ZeRO

FSDP/ZeRO phân mảnh tham số, gradient hoặc optimizer states. Đổi lại việc giảm bộ nhớ, hệ thống có thể all-gather tham số trước khi dùng và reduce-scatter gradient sau backward. Communication xảy ra theo layer hoặc nhóm tham số; prefetch và reshard policy ảnh hưởng overlap và peak memory.

### 5.3. Tensor parallelism

Tensor parallelism chia các phép tính ma trận giữa nhiều thiết bị. Activation hoặc partial outputs cần trao đổi trong forward và backward. Với layer có nhiều phép collective, latency có thể quan trọng ngay cả khi tensor không quá lớn.

### 5.4. Pipeline parallelism

Pipeline parallelism chia mô hình thành các stages. Activation đi từ stage này sang stage kế tiếp; gradient đi ngược lại. Pipeline bubble xuất hiện khi một stage chờ microbatch hoặc stage khác. Bubble là thời gian thiết bị không có công việc hữu ích do lịch pipeline, không đồng nghĩa với network wait.

### 5.5. Mixture-of-Experts và all-to-all

MoE có thể dispatch tokens đến expert nằm ở ranks khác nhau, thường cần all-to-all. Communication phụ thuộc số token được route, expert placement và mức mất cân bằng tải. Một expert quá tải có thể tạo straggler dù tổng GPU utilization trung bình cao.

### 5.6. Bảng đối chiếu

| Chiến lược | Dữ liệu thường truyền | Nút thắt cần đo |
|---|---|---|
| DDP | Gradient buckets | All-reduce latency, exposed wait |
| FSDP/ZeRO | Parameter all-gather, gradient reduce-scatter | Prefetch, overlap, memory/communication |
| Tensor parallel | Activation/partial outputs | Nhiều collective trong critical path |
| Pipeline parallel | Activation và gradient giữa stages | Stage imbalance, bubble, send/recv wait |
| MoE | Token dispatch/combine | All-to-all, routing imbalance |

## 6. Đo communication duration và exposed wait

### 6.1. Collective duration

Collective duration là thời gian từ lúc một communication operation được khởi chạy đến lúc hoàn tất theo điểm đo. Tùy công cụ, đây có thể là:

- Host launch-to-future-completion latency.
- CUDA/NCCL kernel duration.
- Thời gian API call đồng bộ.
- Thời gian một bucket chờ đủ gradient rồi mới bắt đầu collective.

Các đại lượng này khác nhau. Khi báo cáo, nêu chính xác điểm bắt đầu/kết thúc.

### 6.2. Exposed communication time

Trong DDP, gradient buckets có thể bắt đầu all-reduce khi backward vẫn đang tính các layer còn lại. Phần communication diễn ra đồng thời với compute được overlap; phần còn lại sau khi compute kết thúc mới làm optimizer step phải chờ.

Một mô hình khái niệm:

\[
T_{\mathrm{step}}\approx
T_{\mathrm{compute}}+
T_{\mathrm{comm}}-
T_{\mathrm{overlap}}+
T_{\mathrm{other}}.
\]

Exposed communication:

\[
T_{\mathrm{comm,exposed}}
\approx \max(0,T_{\mathrm{comm}}-T_{\mathrm{overlap}}).
\]

Đây là cách phân rã để suy luận, không phải phép cộng trực tiếp các duration của mọi bucket. Các collective có thể chạy đồng thời hoặc chồng lấp giữa nhiều stream; cộng toàn bộ bucket durations thường đếm trùng thời gian.

### 6.3. Wait tại điểm đồng bộ

Các dấu hiệu có thể quan sát:

- CPU thread ở backward/finalize reducer chờ collective.
- NCCL kernel còn chạy sau khi phần compute đã hoàn tất.
- Một rank đến collective muộn hơn các rank khác.
- Optimizer step bắt đầu muộn do bucket cuối chưa hoàn tất.

Muốn xác định exposed wait, xem timeline của cả CPU và GPU trên từng rank, không chỉ xem tổng thời gian all-reduce.

### 6.4. Data wait khác communication wait

Data wait xảy ra trước khi batch kế tiếp sẵn sàng. Communication wait xảy ra khi tiến trình cần kết quả collective hoặc dữ liệu từ rank khác. Cả hai đều có thể làm GPU utilization thấp, nhưng biện pháp khắc phục khác nhau.

### 6.5. Synchronization points

Các lệnh như torch.cuda.synchronize(), dist.barrier() hoặc đọc tensor CUDA về CPU có thể tạo synchronization. Đặt chúng bên trong vòng lặp benchmark có thể làm thay đổi workload và giảm overlap. Chỉ thêm synchronization tại ranh giới đo cần thiết và ghi rõ overhead.

## 7. Straggler và thời gian chờ giữa các ranks

### 7.1. Synchronous training bị giới hạn bởi rank chậm

Trong collective đồng bộ, các ranks cần tham gia cùng operation. Nếu một rank xử lý batch chậm, thiếu dữ liệu hoặc bị contention, các ranks nhanh hơn có thể phải chờ.

### 7.2. Đo rank skew

Gọi \(T_r\) là step time của rank \(r\). Có thể theo dõi:

\[
T_{\max}=\max_r T_r,\qquad
T_{\min}=\min_r T_r,
\]

\[
\Delta T_{\mathrm{rank}}=T_{\max}-T_{\min}.
\]

Nếu rank skew lớn và lặp lại, cần kiểm tra data loading, batch shape, CPU contention, GPU clocks, network route và workload không đồng đều.

### 7.3. Không chỉ xem rank 0

Rank 0 có thể không phải rank chậm nhất. Ghi step time, memory, communication duration và data wait cho mọi rank. Nếu log quá lớn, có thể tổng hợp min/mean/max và lưu trace riêng cho ranks đại diện, nhưng trước hết phải xác định rank nào bất thường.

### 7.4. Straggler trong pipeline và MoE

Pipeline stage chậm làm các stage khác đói microbatch. Trong MoE, expert load imbalance có thể khiến một số ranks nhận nhiều tokens hơn. Tổng GPU utilization có thể cao nhưng throughput toàn job vẫn bị giới hạn bởi stage/expert chậm nhất.

## 8. Đo device utilization

### 8.1. GPU utilization

GPU utilization thường là tỷ lệ thời gian trong cửa sổ lấy mẫu mà GPU có ít nhất một kernel đang hoạt động, theo định nghĩa của công cụ/driver. Nó không đồng nghĩa:

- SM occupancy.
- Tỷ lệ CUDA cores đang thực hiện phép toán hữu ích.
- Tensor Core utilization.
- Memory bandwidth utilization.
- Tỷ lệ thời gian GPU không chờ communication.

GPU utilization 90% vẫn có thể đi kèm kernel nhỏ, memory-bound hoặc communication-bound.

### 8.2. GPU memory

Phân biệt:

- Memory allocated bởi framework.
- Memory reserved bởi caching allocator.
- Memory used ở mức device.
- Memory bandwidth hoặc memory-controller activity.

Memory used cao không có nghĩa memory bandwidth đang bão hòa. Tương tự, utilization.memory trong một số công cụ là mức hoạt động của memory controller, không phải phần trăm dung lượng VRAM đã dùng.

### 8.3. SM activity và occupancy

SM activity phản ánh hoạt động của streaming multiprocessors. Occupancy thường mô tả tỷ lệ warps/threads resident so với giới hạn phần cứng. Occupancy cao không tự động nghĩa hiệu năng cao; register pressure, memory latency và instruction mix vẫn quan trọng.

### 8.4. CPU utilization

CPU có thể bị giới hạn bởi:

- DataLoader workers.
- Tokenization/augmentation/preprocessing.
- Python overhead.
- CUDA kernel launch.
- Distributed runtime và communication progress.
- Logging/checkpointing.

CPU utilization thấp không luôn là tốt: một worker đơn có thể bão hòa một core trong khi tổng CPU utilization vẫn thấp.

### 8.5. Network utilization

Đo throughput send/receive, bytes, packets, retransmissions, link errors và congestion nếu hạ tầng cung cấp counters. Phân biệt NIC throughput với logical collective payload. Một NIC bận 100% có thể là bottleneck, nhưng throughput thấp không loại trừ latency hoặc synchronization bottleneck.

### 8.6. Storage và input pipeline

Nếu dữ liệu đọc từ disk hoặc remote storage, đo read throughput, IOPS, queue depth và DataLoader wait. GPU utilization thấp kèm CPU thấp có thể là storage latency hoặc worker starvation.

## 9. Công cụ quan sát

### 9.1. PyTorch Profiler

PyTorch Profiler ghi CPU operators, CUDA kernels, shapes, memory và timeline. Với distributed training, tạo trace riêng cho mỗi rank để quan sát collective và compute trên từng process.

### 9.2. TensorBoard profiler trace

Có thể mở trace bằng TensorBoard để xem CPU/GPU timeline, operator table và kernel activities. Dùng profiling schedule để chỉ ghi một số iteration sau warmup, tránh trace quá lớn.

### 9.3. Nsight Systems

Nsight Systems hữu ích để xem timeline CUDA, NCCL, CPU threads, kernel launches, stream overlap và synchronization. Nó giúp trả lời communication có thực sự overlap với backward hay không.

### 9.4. Nsight Compute

Nsight Compute phân tích sâu từng CUDA kernel như occupancy, memory throughput, instruction mix và bottleneck trong kernel. Nó không thay thế timeline toàn job.

### 9.5. nvidia-smi và NVML

nvidia-smi/NVML có thể lấy GPU utilization, memory, power, temperature và clock theo chu kỳ. Đây là số liệu giám sát mức thiết bị, thường có độ phân giải thô hơn profiler timeline.

### 9.6. NCCL và network counters

NCCL logs, communication profiler và NIC counters giúp xác định collective algorithm, transport và tình trạng link. Debug logs có thể tạo lượng output lớn và ảnh hưởng hiệu năng; chỉ bật trong phiên profiling có kiểm soát.

## 10. PyTorch Profiler: ghi trace theo rank

### 10.1. Ví dụ profiling

~~~python
import os
import torch
from torch.profiler import (
    profile,
    ProfilerActivity,
    schedule,
    tensorboard_trace_handler,
)

def profile_training_steps(
    train_step,
    loader,
    rank,
    log_dir,
    max_steps=8,
):
    rank_dir = os.path.join(log_dir, f"rank_{rank}")
    os.makedirs(rank_dir, exist_ok=True)

    prof_schedule = schedule(
        wait=1,
        warmup=2,
        active=4,
        repeat=1,
    )

    with profile(
        activities=[
            ProfilerActivity.CPU,
            ProfilerActivity.CUDA,
        ],
        schedule=prof_schedule,
        on_trace_ready=tensorboard_trace_handler(rank_dir),
        record_shapes=True,
        profile_memory=True,
        with_stack=False,
    ) as prof:
        for step, batch in enumerate(loader):
            train_step(batch)
            prof.step()
            if step + 1 >= max_steps:
                break
~~~

Hàm train_step cần thực hiện một training iteration hoàn chỉnh. Gọi profiler ở mọi rank và dùng thư mục riêng để tránh ghi đè trace. Ví dụ giả định CUDA; với CPU-only training, chỉ dùng ProfilerActivity.CPU.

### 10.2. Warmup và active windows

Warmup cho profiler bỏ qua các iteration đầu khi CUDA context, allocator hoặc kernel autotuning chưa ổn định. Active window ghi các iteration cần phân tích. Chỉ so sánh trace ở cùng giai đoạn workload và cùng cấu hình.

### 10.3. Overhead của profiler

Profiler có overhead về CPU, memory và trace writing. Không dùng thời gian trong phiên profiling làm throughput production nếu chưa đo overhead. Dùng một run benchmark không profiler để xác nhận kết quả tối ưu cuối.

### 10.4. Đọc trace

Tìm:

- Forward/backward kernels.
- NCCL kernels và collective calls.
- Khoảng trống giữa kernels.
- CPU thread chờ hoặc launch muộn.
- Copy H2D/D2H.
- Synchronization events.
- DataLoader và Python gaps.

Đặt trace của các ranks cạnh nhau để thấy rank nào đến collective muộn hoặc có thời gian compute khác biệt.

## 11. Đếm payload và đo bucket latency bằng DDP communication hook

### 11.1. Vì sao dùng hook?

DDP gom gradient thành buckets rồi đồng bộ. Communication hook cho phép quan sát buffer thực sự được đưa vào all-reduce. Ta có thể đếm logical payload bytes và đo thời gian từ lúc bucket sẵn sàng đến khi future hoàn tất.

### 11.2. Ví dụ hook đo all-reduce

~~~python
import time
import torch.distributed as dist

class DDPCommStats:
    def __init__(self, process_group=None):
        self.process_group = process_group
        self.calls = 0
        self.payload_bytes = 0
        self.bucket_latency_seconds = []

    def reset(self):
        self.calls = 0
        self.payload_bytes = 0
        self.bucket_latency_seconds.clear()


def measured_allreduce_hook(state, bucket):
    tensor = bucket.buffer()
    state.calls += 1
    state.payload_bytes += (
        tensor.numel() * tensor.element_size()
    )
    start_time = time.perf_counter()

    work = dist.all_reduce(
        tensor,
        group=state.process_group,
        async_op=True,
    )
    future = work.get_future()

    def finish_allreduce(completed):
        result = completed.value()
        reduced = (
            result[0]
            if isinstance(result, (list, tuple))
            else result
        )
        reduced.div_(
            dist.get_world_size(state.process_group)
        )
        state.bucket_latency_seconds.append(
            time.perf_counter() - start_time
        )
        return reduced

    return future.then(finish_allreduce)
~~~

Đăng ký sau khi tạo DistributedDataParallel:

~~~python
comm_stats = DDPCommStats()
ddp_model.register_comm_hook(
    comm_stats,
    measured_allreduce_hook,
)
~~~

Hook này thay thế cách đồng bộ mặc định của DDP, vì vậy nó tự thực hiện SUM all-reduce rồi chia cho world size để tạo gradient trung bình. Không đăng ký thêm một hook averaging khác. Kiểm tra API future của backend PyTorch/NCCL đang dùng trước khi áp dụng vào hệ thống production.

### 11.3. Đọc số liệu hook

- calls: số bucket all-reduce đã được hook xử lý trong khoảng đo.
- payload_bytes: tổng logical bytes của các bucket trên rank hiện tại.
- bucket_latency_seconds: thời gian từ lúc hook được gọi đến lúc future hoàn tất cho từng bucket.

Payload là số byte của buffer ở dtype thực tế tại hook. Nó không phải wire bytes. Latency là host-side launch-to-completion; nó bao gồm scheduling và progress của collective, không phải phép đo NIC thuần túy.

### 11.4. Tính thống kê bucket

~~~python
import numpy as np

def summarize_comm_stats(stats):
    latencies_ms = (
        np.asarray(stats.bucket_latency_seconds) * 1000.0
    )
    return {
        "collective_calls": stats.calls,
        "logical_payload_bytes": stats.payload_bytes,
        "logical_payload_mib": stats.payload_bytes / (1024 ** 2),
        "bucket_latency_mean_ms": (
            float(latencies_ms.mean())
            if latencies_ms.size else 0.0
        ),
        "bucket_latency_p95_ms": (
            float(np.percentile(latencies_ms, 95))
            if latencies_ms.size else 0.0
        ),
    }
~~~

Không cộng các bucket latencies để suy ra exposed wait của step nếu buckets overlap. Dùng profiler timeline để xác định phần thời gian thực sự nằm trên critical path.

### 11.5. Lưu ý khi dùng custom hook

- Hook phải giữ đúng semantics đồng bộ gradient mong muốn.
- DDP thường kỳ vọng gradient được average; hook ví dụ thực hiện phép chia world size.
- Nếu dùng compression, quantization, error feedback hoặc custom process group, payload và phép reduce có thể khác.
- Reset stats ngoài vùng timing; đồng bộ hoặc ghi log sau khi các futures đã hoàn tất.
- Mọi rank cần cùng thứ tự collective; không để một rank bỏ qua hook.

## 12. Đo step time và rank skew

### 12.1. Thời gian một training step

Với CUDA, cần đồng bộ thiết bị ở ranh giới đo để thời gian host bao gồm các GPU operations đã enqueue:

~~~python
import time
import torch
import torch.distributed as dist

def timed_training_step(
    model,
    batch,
    optimizer,
    loss_fn,
    device,
):
    torch.cuda.synchronize(device)
    start = time.perf_counter()

    optimizer.zero_grad(set_to_none=True)
    outputs = model(batch["inputs"])
    loss = loss_fn(outputs, batch["targets"])
    loss.backward()
    optimizer.step()

    torch.cuda.synchronize(device)
    local_seconds = time.perf_counter() - start
    return loss.detach(), local_seconds
~~~

Thời gian trên bao gồm forward, backward, optimizer step và các communication waits đồng bộ phát sinh trong step. Nó không bao gồm thời gian chờ lấy batch nếu batch đã được chuẩn bị trước khi gọi hàm. Synchronize có overhead và làm giảm overlap giữa các step; dùng cho một khoảng đo có kiểm soát, không chèn vào mọi step của benchmark production.

### 12.2. Tổng hợp min/max giữa ranks

~~~python
def aggregate_rank_step_time(local_seconds, device, group=None):
    max_value = torch.tensor(
        [local_seconds],
        dtype=torch.float64,
        device=device,
    )
    min_value = max_value.clone()

    dist.all_reduce(
        max_value,
        op=dist.ReduceOp.MAX,
        group=group,
    )
    dist.all_reduce(
        min_value,
        op=dist.ReduceOp.MIN,
        group=group,
    )

    return {
        "max_rank_step_seconds": float(max_value.item()),
        "min_rank_step_seconds": float(min_value.item()),
        "rank_skew_seconds": float(
            max_value.item() - min_value.item()
        ),
    }
~~~

Hai all-reduces thống kê này được gọi sau khi đã đo local_seconds, nên không nằm trong local step duration; tuy vậy chúng vẫn tạo overhead trong chương trình profiling. Chỉ gọi mỗi vài chục hoặc vài trăm steps, hoặc ghi local timings rồi tổng hợp offline. Mọi ranks phải gọi hàm theo cùng thứ tự.

### 12.3. DataLoader wait

~~~python
import time

def iterate_with_data_wait(loader):
    iterator = iter(loader)
    previous_step_end = time.perf_counter()

    while True:
        try:
            batch = next(iterator)
        except StopIteration:
            break

        batch_ready = time.perf_counter()
        data_wait_seconds = batch_ready - previous_step_end
        yield batch, data_wait_seconds

        # Chạy sau khi caller hoàn tất xử lý batch hiện tại.
        previous_step_end = time.perf_counter()
~~~

Data wait trong ví dụ bao gồm thời gian lấy batch kế tiếp sau khi step trước hoàn tất. Với prefetching, worker processes và pinned memory, thời gian này có thể thấp hơn thời gian đọc dữ liệu thực vì một phần đã chạy song song. Nếu cần tách disk, preprocessing và host-to-device copy, xem profiler và đo từng stage riêng.

## 13. Giám sát GPU bằng nvidia-smi

### 13.1. Lệnh lấy mẫu

~~~bash
nvidia-smi --query-gpu=timestamp,index,utilization.gpu,utilization.memory,memory.used,power.draw,clocks.sm,clocks.mem --format=csv -lms 200
~~~

Lệnh lấy mẫu các chỉ số thiết bị mỗi 200 ms. Một số trường có thể không được hỗ trợ trên mọi GPU/driver; nếu query field không hợp lệ, kiểm tra danh sách field của phiên bản nvidia-smi đang dùng.

### 13.2. Ý nghĩa

- utilization.gpu: mức hoạt động GPU theo cửa sổ lấy mẫu.
- utilization.memory: mức hoạt động của memory controller theo định nghĩa NVML.
- memory.used: dung lượng bộ nhớ device đã dùng.
- power.draw: công suất đo được.
- clocks.sm, clocks.mem: clock của SM và memory.

Đây là dữ liệu ở cấp GPU, có thể bao gồm nhiều process. Không mặc định chúng là utilization của riêng một rank nếu nhiều job dùng chung thiết bị.

### 13.3. Lấy mẫu quá thưa hoặc quá dày

Sampling quá thưa có thể bỏ lỡ các khoảng trống ngắn giữa iterations. Sampling quá dày có thể tạo log lớn và thêm overhead. Chọn sampling interval theo độ dài step và câu hỏi cần trả lời; dùng profiler timeline khi cần độ phân giải kernel-level.

### 13.4. Đo NIC và fabric

Trên multi-node, bổ sung counters từ NIC hoặc hệ thống giám sát mạng:

- Bytes sent/received.
- Throughput theo thời gian.
- Packet drops/retransmissions.
- Link errors.
- Queue/congestion counters.
- NVLink/PCIe throughput nếu công cụ hỗ trợ.

Không quy đổi payload từ DDP hook thành wire traffic mà không biết collective algorithm, topology và protocol overhead.

## 14. Đọc utilization để tìm bottleneck

### 14.1. GPU thấp, CPU cao

Có thể CPU preprocessing, tokenization, DataLoader hoặc Python launch overhead đang giới hạn tốc độ. Kiểm tra worker count, batch preparation, pinned memory và CPU thread contention.

### 14.2. GPU thấp, CPU thấp, data wait cao

Có thể input pipeline đang chờ storage, remote filesystem hoặc worker thiếu việc. Đo data read latency, cache hit, DataLoader wait và host-to-device transfer.

### 14.3. GPU thấp, NCCL wait cao

Có thể communication chưa overlap với compute, rank khác đến collective muộn hoặc link bị contention. Xem NCCL kernels, collective timelines và rank skew trên tất cả ranks.

### 14.4. GPU cao, throughput thấp

GPU có thể đang chạy kernel memory-bound, kernel nhỏ, thao tác không hiệu quả hoặc communication kernels. Xem SM activity, memory bandwidth, Tensor Core usage và kernel-level profile thay vì kết luận chỉ từ GPU utilization.

### 14.5. GPU memory gần đầy

Memory pressure có thể gây giảm batch size, activation checkpointing hoặc allocator fragmentation. Kiểm tra allocated/reserved/peak memory, FSDP all-gather peaks và memory snapshots.

### 14.6. Một rank chậm hơn

Kiểm tra:

- Batch shape hoặc sequence length không đồng đều.
- DataLoader worker hoặc storage path riêng của rank.
- CPU affinity và NUMA placement.
- GPU clocks, thermal throttling và power limits.
- NIC path/topology.
- Process khác dùng chung GPU hoặc CPU.

### 14.7. Utilization dao động theo chu kỳ

Có thể do checkpointing, evaluation, synchronization định kỳ, data refresh hoặc pipeline bubbles. Đánh dấu các sự kiện trên timeline thay vì lấy trung bình toàn job rồi bỏ mất pattern.

## 15. Scaling efficiency và throughput

### 15.1. Step time và throughput

Với global batch size \(G\) và thời gian step \(T\):

\[
\operatorname{Throughput}=\frac{G}{T}
\quad\text{samples/second}.
\]

Với variable-length sequences, samples/second có thể gây hiểu nhầm; cân nhắc tokens/second, frames/second hoặc valid elements/second.

### 15.2. Speedup và strong scaling efficiency

Nếu \(T_1\) là thời gian hoàn thành workload trên một thiết bị và \(T_W\) là thời gian trên W thiết bị:

\[
\operatorname{Speedup}(W)=\frac{T_1}{T_W},
\]

\[
\operatorname{Efficiency}_{\mathrm{strong}}(W)
=\frac{\operatorname{Speedup}(W)}{W}.
\]

Strong scaling giữ nguyên tổng workload. Efficiency giảm khi communication, synchronization hoặc phần việc tuần tự chiếm tỷ trọng lớn.

### 15.3. Weak scaling

Weak scaling tăng workload theo số thiết bị, ví dụ giữ local batch size cố định. Theo dõi thời gian step khi W tăng. Nếu thời gian tăng nhanh, communication hoặc contention đang tăng nhanh hơn compute được thêm vào.

### 15.4. Global batch size

Trong data parallelism:

\[
G=W\times B_{\mathrm{local}}\times A,
\]

trong đó \(B_{\mathrm{local}}\) là batch mỗi rank và \(A\) là số accumulation steps giữa các lần optimizer update. Cần phân biệt microbatch transitions với số lần đồng bộ gradient; no_sync có thể giảm số collective trong gradient accumulation.

### 15.5. So sánh cùng điều kiện

Khi so sánh scaling, giữ rõ:

- Global batch hay local batch cố định.
- Precision và gradient accumulation.
- Model/checkpoint và sequence/image size.
- Optimizer và số gradient updates.
- Số ranks, node topology và interconnect.
- DataLoader và storage.
- Có hay không profiling overhead.

Không kết luận scaling tốt chỉ vì throughput tăng nếu global batch cũng tăng theo và mục tiêu workload đã thay đổi.

## 16. Tối ưu dựa trên số liệu

### 16.1. Nếu latency overhead chiếm ưu thế

- Gộp các tensor nhỏ vào bucket hợp lý.
- Giảm số collective calls nếu thuật toán cho phép.
- Dùng hierarchical communication khi topology phù hợp.
- Kiểm tra CPU launch overhead và process placement.

Bucket lớn hơn không phải lúc nào cũng tốt: nó có thể làm gradient sẵn sàng muộn và giảm overlap.

### 16.2. Nếu bandwidth là bottleneck

- Kiểm tra topology GPU-NIC và network congestion.
- Cân nhắc BF16/FP16 communication nếu thuật toán và độ chính xác cho phép.
- Dùng compression hoặc quantization có kiểm soát.
- Điều chỉnh parallelism strategy và tensor placement.
- Kiểm tra NCCL algorithm/protocol theo hướng dẫn của môi trường.

Compression có thể thêm compute và error; cần đo end-to-end step time và chất lượng mô hình.

### 16.3. Nếu exposed wait cao

- Tăng overlap bằng bucketization hoặc prefetch phù hợp.
- Giảm compute imbalance giữa ranks.
- Kiểm tra thứ tự gradient readiness.
- Giảm synchronization points không cần thiết.
- Kiểm tra rank chậm và network contention.

Không tối ưu tổng communication duration nếu phần lớn đã overlap và không nằm trên critical path.

### 16.4. Nếu data wait cao

- Tăng hoặc điều chỉnh DataLoader workers.
- Bật pinned memory và non-blocking copies khi phù hợp.
- Cache/preprocess dữ liệu.
- Cải thiện storage throughput.
- Cân bằng data sharding giữa ranks.

Thêm worker quá nhiều có thể gây CPU contention hoặc memory pressure; đo lại sau mỗi thay đổi.

### 16.5. Nếu device utilization thấp do workload nhỏ

Có thể tăng local batch, fuse operations, dùng larger kernels hoặc tăng sequence/token packing. Nhưng tăng batch có thể thay đổi optimization dynamics và global batch; cần đánh giá cả chất lượng mô hình.

### 16.6. Nếu straggler là nguyên nhân

- Cân bằng số samples/tokens mỗi rank.
- Bucket hoặc batch theo độ dài phù hợp.
- Sửa data sharding và CPU affinity.
- Kiểm tra GPU throttling hoặc shared resources.
- Với pipeline/MoE, cân bằng stage/expert load.

## 17. Protocol profiling có thể tái lập

### 17.1. Warmup

Chạy đủ iterations để CUDA context, allocator, compilation và autotuning ổn định. Không lấy iteration đầu tiên làm đại diện nếu nó bao gồm khởi tạo.

### 17.2. Baseline không profiler

Đo step time và throughput trong một khoảng đủ dài không bật profiler. Lưu median, p50/p95 và variance.

### 17.3. Profiling window

Chọn một cửa sổ iterations đại diện, tránh checkpointing/evaluation trừ khi đang điều tra chính các sự kiện đó. Thu trace riêng cho mỗi rank hoặc node.

### 17.4. Lặp lại

Chạy nhiều lần với cùng cấu hình, cùng warmup và cùng workload. Nếu có multi-node, ghi node placement và network topology.

### 17.5. Ghi metadata

Ghi:

- Model, parameter count và input shapes.
- World size, rank mapping và local/global batch.
- Parallelism strategy.
- Precision và gradient accumulation.
- PyTorch, CUDA, NCCL, driver versions.
- GPU model, NIC và topology.
- Bucket size và communication hooks.
- DataLoader workers và storage source.
- Profiler settings và sampling interval.

### 17.6. Đánh giá lại sau tối ưu

Mỗi thay đổi phải được so với baseline không profiler và trên cùng workload. Báo cả step time, throughput, communication payload, exposed wait, utilization và metric chất lượng mô hình nếu thay đổi precision/compression/batch.

## 18. Ví dụ phân tích một job DDP

Giả sử mô hình Transformer được huấn luyện trên 8 GPU, mỗi rank xử lý local batch 8 sequences. Gradient communication dùng FP16 buckets có tổng payload 1 GiB mỗi optimizer step. Profiling cho thấy:

- Forward/backward compute trên rank nhanh nhất: 420 ms.
- Tổng bucket launch-to-completion durations cộng lại: 310 ms.
- Phần collective còn nằm trên critical path sau backward: 65 ms.
- DataLoader wait trung bình: 18 ms.
- Step time chậm nhất giữa ranks: 503 ms.
- Step time nhanh nhất giữa ranks: 476 ms.

### 18.1. Đọc communication

Payload 1 GiB là logical bytes mỗi rank. Với ring all-reduce 8 ranks, ước lượng mỗi rank gửi 1,75 GiB và nhận 1,75 GiB. Tổng bytes gửi toàn nhóm xấp xỉ 14 GiB mỗi all-reduce.

### 18.2. Đọc wait

Không lấy 310 ms cộng thẳng vào 420 ms vì bucket collectives có thể overlap với backward. Dữ kiện critical path 65 ms cho thấy phần communication còn lộ ra sau compute nhỏ hơn tổng bucket duration.

### 18.3. Đọc rank skew

\[
\Delta T_{\mathrm{rank}}=503-476=27\ \mathrm{ms}.
\]

Rank chậm nhất dài hơn rank nhanh nhất 27 ms. Cần xem trace từng rank để xác định chênh lệch đến từ data wait, compute hoặc thời điểm bucket readiness.

### 18.4. Ưu tiên điều tra

1. Xem timeline NCCL và backward để xác định bucket nào chưa overlap.
2. So sánh rank 0–7 về batch shape, data wait và compute duration.
3. Kiểm tra NIC throughput và network contention.
4. Nếu bucket quá nhỏ, thử thay đổi bucket size; nếu gradient readiness muộn, thử bucket/prefetch strategy khác.
5. Chạy lại benchmark không profiler để xác nhận step time và throughput.

Đây là số liệu giả định để minh họa cách đọc, không phải benchmark thực tế. Tổng bucket durations không phải exposed communication time.

## 19. Những lỗi đo lường thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Gọi payload là wire bytes | Đánh giá sai traffic vật lý | Ghi rõ nguồn và tầng đo |
| Cộng mọi bucket duration | Đếm trùng thời gian overlap | Dùng timeline và exposed wait |
| Chỉ đo rank 0 | Bỏ lỡ straggler | Ghi số liệu mọi rank |
| Dùng GPU utilization làm occupancy | Diễn giải sai metric | Dùng profiler/Nsight cho SM và kernel |
| Nhầm utilization.memory với VRAM used | Đánh giá sai memory bottleneck | Theo dõi cả activity và allocated/used bytes |
| Thêm barrier mỗi iteration | Thay đổi workload và giảm overlap | Đặt synchronization tại ranh giới đo |
| Không warmup | Đo lẫn khởi tạo/autotuning | Warmup trước cửa sổ đo |
| Profiler chạy toàn job | Overhead và trace quá lớn | Dùng schedule/window |
| Gộp trace nhiều rank vào một file | Ghi đè hoặc khó định vị | Tạo trace directory riêng theo rank |
| So sánh khác global batch | Throughput không tương đương | Ghi local/global batch và accumulation |
| Đếm vector calls thay transitions | Sai interaction/communication accounting | Quy đổi theo số ranks/environments |
| Không đo data wait | Quy nhầm input bottleneck thành GPU/communication | Đo DataLoader wait riêng |
| Không ghi topology | Không giải thích được bandwidth | Ghi GPU-NIC mapping và node placement |
| Tối ưu chỉ theo utilization | Có thể tăng hoạt động nhưng không tăng throughput | Xác nhận bằng step time và throughput |

## 20. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Tensor payload

Một gradient bucket có 100 triệu phần tử FP16. Tính logical payload theo MB thập phân và MiB nhị phân.

### Bài 2 — Ring all-reduce

Với 4 ranks và payload \(S=2\) GiB, mỗi rank gửi bao nhiêu dữ liệu theo công thức ring all-reduce?

### Bài 3 — Aggregate sent bytes

Dùng dữ kiện bài 2, tính tổng bytes gửi cộng trên cả 4 ranks cho một all-reduce.

### Bài 4 — Latency-bandwidth

Một message có payload 64 MiB, latency \(\alpha=20\) microseconds và bandwidth hiệu dụng 16 GiB/s. Ước lượng thời gian theo mô hình một message \(T=\alpha+S/B\), bỏ qua protocol overhead.

### Bài 5 — Overlap

Một iteration có compute 400 ms, tổng collective durations 300 ms, trong đó 250 ms overlap với compute. Ước lượng exposed communication và step time theo mô hình đơn giản, bỏ qua overhead khác.

### Bài 6 — Rank skew

Rank nhanh nhất mất 470 ms, rank chậm nhất mất 515 ms. Tính rank skew và nêu hai nguyên nhân cần kiểm tra.

### Bài 7 — Utilization

GPU utilization là 95%, nhưng throughput thấp. Vì sao không thể kết luận GPU đang đạt hiệu suất tốt? Nêu hai metric cần kiểm tra thêm.

### Bài 8 — DDP hook

Một hook ghi 20 buckets, mỗi bucket 8 MiB trên một rank. Tổng logical payload được hook quan sát là bao nhiêu? Con số đó có phải bytes gửi trên dây không?

### Bài 9 — Scaling

Một workload chạy 1 GPU trong 800 giây và 8 GPU trong 160 giây. Tính speedup và strong scaling efficiency.

### Lời giải tự đối chiếu

**Bài 1.** FP16 dùng 2 bytes/phần tử. Payload \(=100.000.000\times2=200.000.000\) bytes = 200 MB thập phân, xấp xỉ 190,73 MiB.

**Bài 2.** \(2\times(4-1)/4\times2=3\) GiB gửi trên mỗi rank.

**Bài 3.** Tổng sent bytes \(=2(W-1)S=2\times3\times2=12\) GiB.

**Bài 4.** \(64\ \mathrm{MiB}=0,0625\ \mathrm{GiB}\), nên \(S/B=0,0625/16=0,00390625\) giây, xấp xỉ 3,906 ms. Cộng latency 0,020 ms, tổng xấp xỉ 3,926 ms (khoảng 3,93 ms).

**Bài 5.** Exposed communication \(=300-250=50\) ms. Step time xấp xỉ \(400+50=450\) ms nếu không có overhead khác.

**Bài 6.** Rank skew \(=515-470=45\) ms. Có thể kiểm tra DataLoader wait, batch/sequence length imbalance, CPU contention, GPU throttling hoặc network path.

**Bài 7.** GPU utilization chỉ cho biết thiết bị có kernel hoạt động trong cửa sổ lấy mẫu, không phản ánh kernel hữu ích hoặc throughput. Kiểm tra SM/memory bandwidth, kernel timeline, step time, communication wait và samples/tokens per second.

**Bài 8.** \(20\times8=160\) MiB logical payload trên rank. Đây không phải wire bytes; sent bytes phụ thuộc collective algorithm và topology, còn wire traffic có thêm protocol overhead.

**Bài 9.** Speedup \(=800/160=5\). Strong scaling efficiency \(=5/8=0,625=62,5\%\).

## 21. Checklist đo distributed training

- [ ] Xác định parallelism strategy và collective operations.
- [ ] Ghi world size, rank mapping, node và GPU-NIC topology.
- [ ] Đo logical payload theo dtype và tensor thực truyền.
- [ ] Phân biệt payload, per-rank sent/received và wire bytes.
- [ ] Ước lượng ring all-reduce nếu phù hợp, không giả định đó là thuật toán thực tế.
- [ ] Ghi collective count và bucket sizes.
- [ ] Đo launch-to-completion latency và ghi rõ điểm đo.
- [ ] Dùng profiler timeline để tìm exposed communication wait.
- [ ] Không cộng bucket durations khi chúng overlap.
- [ ] Đo step time có warmup và đồng bộ tại ranh giới đo.
- [ ] Đo DataLoader wait riêng.
- [ ] Theo dõi min/max step time và rank skew.
- [ ] Lấy trace riêng cho từng rank.
- [ ] Theo dõi GPU utilization, SM activity, memory usage và bandwidth.
- [ ] Theo dõi CPU, storage và NIC counters.
- [ ] Phân biệt utilization, occupancy và memory capacity.
- [ ] Ghi profiler overhead và benchmark lại khi tắt profiler.
- [ ] So sánh cùng global batch, precision và workload.
- [ ] Báo throughput, speedup và scaling efficiency.
- [ ] Sau mỗi tối ưu, đo lại step time, throughput, wait và chất lượng mô hình.
- [ ] Lưu traces, logs, configs và software/hardware versions.

**Ghi nhớ:** Communication payload cho biết có bao nhiêu dữ liệu logic cần trao đổi; collective latency cho biết thời gian một lần truyền theo điểm đo; exposed communication wait cho biết phần truyền thông thực sự kéo dài critical path. GPU utilization chỉ là tín hiệu mức thiết bị, cần đọc cùng SM/kernel timeline, memory, CPU, NIC và data wait. Đo mọi rank, phân biệt transitions với gradient updates, tránh cộng thời gian các bucket overlap và xác nhận tối ưu bằng step time cùng throughput. Mục tiêu là **giảm thời gian huấn luyện thực tế bằng cách xử lý đúng nút thắt trên critical path**, không chỉ làm một metric utilization trông đẹp hơn.
