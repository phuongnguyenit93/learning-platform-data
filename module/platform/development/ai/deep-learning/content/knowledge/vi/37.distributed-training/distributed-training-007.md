# Sharding tham số, gradient và optimizer state

Khi mô hình lớn hơn bộ nhớ của một GPU, hoặc khi muốn huấn luyện nhanh hơn bằng nhiều GPU, việc chỉ chia minibatch giữa các thiết bị chưa đủ. Trong data parallelism thông thường, mỗi GPU giữ một bản sao đầy đủ của model parameters, gradients và optimizer states. Cách này tăng throughput nhưng phần model state vẫn bị nhân bản trên mọi rank; với mô hình lớn, đây thường là phần chiếm bộ nhớ đáng kể.

State sharding phân phối các phần của model state trên nhiều thiết bị. Thay vì mỗi rank giữ toàn bộ parameters, gradients và optimizer states, mỗi rank chỉ lưu một shard theo một chiến lược cụ thể. Khi cần tính toán một layer, hệ thống trao đổi dữ liệu qua collective communication để tập hợp parameters hoặc tổng hợp gradients. Các họ phương pháp tiêu biểu gồm ZeRO (Zero Redundancy Optimizer) và Fully Sharded Data Parallel (FSDP).

Bài học thuộc chương **Huấn luyện phân tán** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này tập trung vào cách phân mảnh ba nhóm trạng thái chính — parameters, gradients và optimizer states — cùng chi phí bộ nhớ, giao tiếp, checkpoint và cách lựa chọn chiến lược phù hợp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt replicated data parallelism với parameter/gradient/optimizer-state sharding.
2. Ước lượng bộ nhớ model state theo số parameters và precision.
3. Giải thích ba stage của ZeRO và phần state được shard ở mỗi stage.
4. Mô tả vòng đời all-gather parameters và reduce-scatter gradients.
5. Phân biệt FSDP FULL_SHARD, SHARD_GRAD_OP và NO_SHARD ở mức khái niệm.
6. Đánh giá trade-off giữa GPU memory, communication volume và compute overlap.
7. Hiểu ảnh hưởng của activation memory, temporary buffers và parameter prefetch.
8. Tích hợp FSDP vào một PyTorch training loop cơ bản.
9. Lưu/khôi phục checkpoint phân tán và optimizer state đúng cách.
10. Chẩn đoán lỗi deadlock, out-of-memory, shard mismatch và scaling kém.

## 2. Model state trong huấn luyện

Với mô hình có $P$ parameters, quá trình training thường cần giữ nhiều dạng trạng thái:

- **Parameters ($\Theta$):** trọng số mô hình dùng trong forward và backward.
- **Gradients ($G$):** đạo hàm loss theo parameters, được tính trong backward.
- **Optimizer states ($O$):** các biến phụ mà optimizer lưu giữa các steps, ví dụ first/second moments của Adam.
- **Master parameters:** bản sao precision cao hơn trong một số mixed-precision implementations.
- **Temporary buffers:** communication buffers, flattened parameters, workspace và tensors tạm thời.
- **Activations:** intermediate tensors cần cho backward; thường phụ thuộc batch size, sequence length, architecture và activation checkpointing.

State sharding chủ yếu giảm phần parameters, gradients và optimizer states. Nó không tự động chia nhỏ activation memory hoặc mọi temporary buffers.

### 2.1. Parameters

Parameters được lưu trong model layers. Với FP32, một scalar thường chiếm 4 bytes; FP16/BF16 thường chiếm 2 bytes. Nếu model có $P$ parameters, riêng parameter storage có thể xấp xỉ:

$$
M_{\mathrm{param}}=P\,b_{\mathrm{param}},
$$

trong đó $b_{\mathrm{param}}$ là số bytes mỗi parameter ở representation đang lưu.

### 2.2. Gradients

Gradients có thể cùng precision với parameters hoặc được lưu/communicate ở precision khác tùy implementation. Nếu mỗi gradient dùng $b_{\mathrm{grad}}$ bytes:

$$
M_{\mathrm{grad}}=P\,b_{\mathrm{grad}}.
$$

Gradient buffers tồn tại sau backward cho đến khi optimizer sử dụng chúng hoặc được giải phóng/zeroed. Với gradient accumulation, gradients có thể được tích lũy qua nhiều microbatches trước một optimizer step.

### 2.3. Optimizer states

SGD không momentum có thể không cần state lớn cho mỗi parameter; SGD with momentum thường lưu một momentum buffer. Adam/AdamW thường lưu hai moment estimates:

$$
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t,
$$

$$
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2.
$$

Với hai FP32 tensors $m_t,v_t$, riêng Adam moments chiếm khoảng $8P$ bytes, chưa tính parameters, gradients, master copy hoặc metadata.

### 2.4. Ví dụ bộ nhớ state

Giả sử model có 1 tỷ parameters và dùng Adam với:

- Parameters FP32: 4 bytes/parameter.
- Gradients FP32: 4 bytes/parameter.
- First moment FP32: 4 bytes/parameter.
- Second moment FP32: 4 bytes/parameter.

Tổng model state xấp xỉ:

$$
M_{\mathrm{state}}=
P(4+4+4+4)
=16P\text{ bytes}.
$$

Với $P=10^9$, đó là khoảng 16 GB theo đơn vị thập phân (xấp xỉ 14,9 GiB), chưa gồm activations, buffers và CUDA/runtime overhead. Đây là ví dụ theo giả định precision cụ thể; không dùng 16 bytes/parameter như một hằng số cho mọi optimizer hay mixed-precision setup.

### 2.5. Mixed precision thay đổi accounting

Một implementation có thể giữ compute parameters ở BF16/FP16 nhưng optimizer/master weights ở FP32; gradients có thể được cast hoặc reduce ở một precision khác. Vì vậy, hãy ghi riêng:

$$
M_{\mathrm{state}}=
P(b_{\mathrm{param}}+
b_{\mathrm{grad}}+
b_{\mathrm{master}}+
b_{\mathrm{optimizer}}).
$$

Trong đó $b_{\mathrm{optimizer}}$ là tổng bytes của mọi optimizer tensors trên mỗi parameter. Nếu optimizer dùng two FP32 moments thì thành phần này là 8 bytes. Nếu không có master copy, đặt $b_{\mathrm{master}}=0$.

## 3. Replicated data parallelism: baseline để so sánh

Giả sử có $D$ GPUs/ranks. Trong Distributed Data Parallel (DDP):

1. Mỗi rank giữ model parameters đầy đủ.
2. Mỗi rank nhận một phần dữ liệu khác nhau.
3. Mỗi rank chạy forward/backward trên local batch.
4. Gradients được đồng bộ giữa ranks, thường bằng all-reduce.
5. Mọi rank cập nhật cùng optimizer state và parameters.

Vì mọi rank cần cùng model state, mỗi rank giữ gần như toàn bộ parameters, gradients và optimizer states:

$$
M_{\mathrm{DDP,rank}}\approx M_P+M_G+M_O.
$$

DDP giảm dữ liệu mỗi rank xử lý, nhưng không giảm đáng kể model-state memory trên mỗi GPU. Do đó, DDP phù hợp khi model state đã vừa bộ nhớ mỗi GPU và mục tiêu chính là tăng throughput.

### 3.1. Gradient all-reduce

All-reduce tổng hợp tensor trên các ranks và phân phối kết quả tổng hợp cho mọi rank. Nếu gradients được sum rồi chia cho world size, mỗi rank nhận global mean gradient:

$$
g_{\mathrm{global}}=
\frac1D\sum_{r=1}^{D}g_r.
$$

Sau đó mỗi rank cập nhật cùng optimizer state và parameters. Optimizer states vẫn được replicate.

### 3.2. Global batch size

Nếu mỗi rank dùng local batch size $B_{\mathrm{local}}$ và gradient accumulation có $A$ microbatches:

$$
B_{\mathrm{global}}=
D\,B_{\mathrm{local}}\,A.
$$

Đẳng thức này giả định mọi rank dùng cùng local batch size và mỗi microbatch có cùng số examples. Với final partial batch hoặc variable-length/token batching, cần xác định denominator theo số examples/tokens thực tế để gradient weighting chính xác.

### 3.3. Khi DDP không đủ?

- Model parameters + gradients + optimizer states vượt memory một GPU.
- Adam states chiếm phần lớn memory.
- Muốn tăng model size thay vì chỉ tăng data throughput.
- DDP communication hoặc memory replication là bottleneck.

Khi đó, có thể shard optimizer state trước, rồi gradients, rồi cả parameters.

## 4. Ý tưởng state sharding

Thay vì mỗi rank lưu toàn bộ state tensor, chia tensor thành $D$ shards:

$$
S=[S^{(0)},S^{(1)},\ldots,S^{(D-1)}],
$$

và rank $r$ giữ shard $S^{(r)}$. Nếu các shards có kích thước gần bằng nhau:

$$
M_{\mathrm{shard,rank}}\approx\frac{M_S}{D}.
$$

Đây là mức tiết kiệm lý tưởng cho phần state được shard; bộ nhớ thực tế còn communication buffers, unsharded parameters đang dùng, activations, padding và fragmentation.

### 4.1. Shard theo parameter dimension

Parameters hoặc flattened parameter groups được chia theo ranges. Mỗi rank sở hữu một phần tensor; khi layer cần full weights, các shards được all-gather hoặc materialize theo chiến lược runtime.

### 4.2. Shard gradients

Sau backward, gradients được reduce-scatter: tổng hợp gradient contributions từ các ranks và phân phối các phần kết quả cho owners. Mỗi rank giữ gradient shard tương ứng với parameter shard của mình.

### 4.3. Shard optimizer states

Optimizer state của mỗi parameter được lưu trên rank sở hữu parameter shard đó. Khi optimizer step, mỗi rank cập nhật local parameter shard bằng local gradient shard và local optimizer state.

### 4.4. Ownership

Trong một chiến lược sharding, mỗi state element cần một owner xác định. Nếu mọi rank cùng cập nhật một shard hoặc shard mapping không nhất quán, model parameters có thể lệch nhau. Framework quản lý ownership, collective order và parameter materialization; code custom phải tuân thủ cùng quy tắc.

## 5. ZeRO: ba stage của state sharding

ZeRO giảm redundancy trong data-parallel training bằng cách shard dần các model states. Có thể biểu diễn memory per rank bằng ba thành phần:

- $M_P$: toàn bộ parameter storage.
- $M_G$: toàn bộ gradient storage.
- $M_O$: toàn bộ optimizer-state storage.

Các công thức sau là mô hình lý tưởng, giả định shard cân bằng trên $D$ ranks và bỏ qua buffers/activations.

### 5.1. ZeRO Stage 1 — shard optimizer states

Stage 1 phân chia optimizer states giữa ranks. Parameters và gradients vẫn được replicate:

$$
M_{\mathrm{ZeRO-1,rank}}
\approx M_P+M_G+\frac{M_O}{D}.
$$

Mỗi rank sở hữu optimizer states cho một phần parameters. Sau khi gradients được đồng bộ, rank owner thực hiện optimizer update cho parameter partition của mình; các updated parameter values được đồng bộ để các replicas tiếp tục nhất quán.

**Khi phù hợp:** optimizer states chiếm phần lớn memory (ví dụ Adam moments) nhưng parameters và gradients vẫn vừa GPU.

### 5.2. ZeRO Stage 2 — shard optimizer states và gradients

Stage 2 tiếp tục shard gradients:

$$
M_{\mathrm{ZeRO-2,rank}}
\approx M_P+\frac{M_G+M_O}{D}.
$$

Sau backward, reduce-scatter tổng hợp gradient contributions và phân phối mỗi rank phần gradient shard mà nó sở hữu. Optimizer states và gradient shard cùng được giữ ở owner; parameter values vẫn cần được duy trì đầy đủ trên các ranks theo stage này.

**Khi phù hợp:** parameters còn vừa GPU nhưng gradient và optimizer-state memory là phần vượt ngân sách.

### 5.3. ZeRO Stage 3 — shard cả parameters

Stage 3 shard parameters cùng gradients và optimizer states:

$$
M_{\mathrm{ZeRO-3,rank}}
\approx
\frac{M_P+M_G+M_O}{D}.
$$

Khi một layer cần weights đầy đủ để tính forward/backward, runtime all-gather parameter shards. Sau khi tính xong phần cần thiết, full parameter materialization có thể được giải phóng để giảm peak memory. Gradients được reduce-scatter về owners; mỗi rank cập nhật parameter shard và optimizer state tương ứng.

**Khi phù hợp:** model parameters cũng không vừa bộ nhớ một GPU hoặc cần tăng quy mô model đáng kể.

### 5.4. So sánh ba stage

| Strategy | Parameters | Gradients | Optimizer states | Memory model mỗi rank |
| --- | --- | --- | --- | --- |
| DDP | Replicated | Replicated | Replicated | $M_P+M_G+M_O$ |
| ZeRO-1 | Replicated | Replicated | Sharded | $M_P+M_G+M_O/D$ |
| ZeRO-2 | Replicated | Sharded | Sharded | $M_P+(M_G+M_O)/D$ |
| ZeRO-3 | Sharded | Sharded | Sharded | $(M_P+M_G+M_O)/D$ |

Sharding sâu hơn giảm state memory nhưng tăng yêu cầu communication và runtime coordination. Đây là trade-off chính của ZeRO.

### 5.5. Ví dụ 8 GPUs

Giả sử tổng model state theo giả định precision ở mục 2.4 gồm:

- Parameters: 4 GB.
- Gradients: 4 GB.
- Adam states: 8 GB.

Tổng là 16 GB. Với $D=8$, memory lý tưởng mỗi rank:

| Strategy | Ước lượng state memory/rank |
| --- | ---: |
| DDP | $4+4+8=16$ GB |
| ZeRO-1 | $4+4+8/8=9$ GB |
| ZeRO-2 | $4+(4+8)/8=5,5$ GB |
| ZeRO-3 | $(4+4+8)/8=2$ GB |

Các con số chưa gồm activations, gathered parameters, communication buffers, allocator fragmentation và runtime overhead. Với ZeRO-3, peak memory trong lúc materialize layer có thể cao hơn 2 GB.

## 6. Collective communication trong sharding

State sharding đổi memory redundancy thành communication. Hiểu đúng collective operations giúp dự đoán bottleneck và phát hiện lỗi đồng bộ.

### 6.1. All-reduce

All-reduce kết hợp các tensors cùng shape từ mọi ranks (sum/min/max tùy operation) rồi phân phối kết quả cho tất cả ranks. DDP thường dùng all-reduce gradients để mọi replica nhận cùng global gradient.

### 6.2. Reduce-scatter

Reduce-scatter gồm hai ý:

1. Reduce: tổng hợp các input tensors từ ranks.
2. Scatter: chia kết quả đã reduce thành chunks và gửi mỗi chunk tới rank tương ứng.

Trong sharded data parallelism, reduce-scatter phân phối gradient shards cho parameter owners, tránh phải giữ full reduced gradient trên mọi rank.

### 6.3. All-gather

All-gather thu thập các shards từ ranks và tạo tensor đầy đủ trên từng rank tham gia. Với parameter sharding, runtime dùng all-gather để materialize weights cho layer trước khi tính toán.

### 6.4. Broadcast và đồng bộ parameter partitions

Broadcast gửi tensor từ một source rank tới các ranks khác. Với ZeRO stage 1/2, sau khi mỗi rank cập nhật parameter partition mà nó sở hữu, các partitions đã cập nhật thường được all-gather để tái tạo parameter replicas đầy đủ. Không nhầm thao tác này với broadcast một tensor từ một source rank duy nhất.

### 6.5. Sơ đồ vòng đời của một layer ở full sharding

~~~mermaid
flowchart TD
    A[Parameter shards nằm trên các ranks] --> B[All-gather weights cho layer]
    B --> C[Forward compute]
    C --> D[Lưu activation cần cho backward]
    D --> E[Backward compute]
    E --> F[Reduce-scatter gradients]
    F --> G[Owner cập nhật local parameter và optimizer shard]
    G --> H[Giữ shards, giải phóng full materialization]
    H --> I[Layer tiếp theo hoặc optimizer step kế tiếp]
~~~

Sơ đồ mô tả ý tưởng; framework có thể prefetch, overlap communication với compute và materialize parameters theo unit lớn hơn một layer.

### 6.6. Communication volume và topology

Communication cost phụ thuộc tổng bytes của parameters/gradients được trao đổi, số ranks và thuật toán collective, interconnect (NVLink, PCIe, InfiniBand/Ethernet), topology giữa nodes và GPUs, bucket sizes, overlap và concurrency.

All-gather parameter shards ở mỗi layer có thể tạo nhiều traffic, đặc biệt khi layer nhỏ nhưng có nhiều collective calls. Ghép parameters thành groups/buckets có thể giảm launch overhead nhưng làm tăng temporary memory và có thể trì hoãn compute.

### 6.7. Overlap communication và compute

Runtime có thể prefetch parameters cho layer kế tiếp trong khi GPU đang tính layer hiện tại; hoặc khởi động gradient communication khi backward hoàn tất một bucket. Overlap giúp che giấu communication latency, nhưng cần đủ compute và tránh dùng quá nhiều buffers. Nếu communication hoàn thành muộn hơn compute, GPU có thể phải chờ.

## 7. FSDP và các chiến lược sharding

Fully Sharded Data Parallel (FSDP) là cơ chế của PyTorch để shard model state qua data-parallel ranks. FSDP quản lý parameter materialization, gradient reduction và optimizer state mapping; người dùng vẫn thiết kế module boundaries, wrap policy và training loop.

### 7.1. FULL_SHARD

FULL_SHARD sharding parameters, gradients và optimizer states. Parameters được all-gather trước khi cần dùng và có thể được reshard sau forward/backward theo runtime policy. Đây là chiến lược gần với ZeRO Stage 3 về mục tiêu memory.

### 7.2. SHARD_GRAD_OP

SHARD_GRAD_OP shard gradients và optimizer states nhưng giữ full parameters trong một số khoảng của iteration. Tùy thời điểm reshard/materialization, memory/communication trade-off khác FULL_SHARD; không nên coi tên strategy là cam kết rằng parameter tensors luôn replicated ở mọi thời điểm.

### 7.3. NO_SHARD

NO_SHARD giữ model state replicated và hành xử gần data parallelism thông thường. Nó có thể hữu ích làm baseline hoặc khi model state vừa GPU và sharding communication không đem lại lợi ích.

### 7.4. Wrap policy

FSDP thường wrap model thành các units, ví dụ transformer blocks. Wrap policy quyết định ranh giới parameter groups mà runtime materialize và reshard. Nếu wrap toàn model thành một unit lớn, all-gather có thể tạo peak memory cao; nếu wrap quá nhỏ, số collective calls tăng và communication overhead lớn.

### 7.5. Parameter lifecycle

Với full sharding, parameters có thể trải qua các trạng thái:

1. Sharded storage ở thời điểm nghỉ.
2. All-gather thành full parameter cho forward.
3. Reshard sau forward nếu policy yêu cầu.
4. All-gather lại khi backward cần weights để tính gradients.
5. Reduce-scatter gradients về owners.
6. Optimizer step trên local shards.

Việc có all-gather lại trước backward hay giữ full parameters qua forward phụ thuộc reshard policy, prefetch và implementation. Trade-off là memory residency so với communication.

### 7.6. FSDP không tự giải quyết mọi memory bottleneck

FSDP giảm model-state redundancy, nhưng activation memory vẫn có thể chiếm phần lớn GPU. Các kỹ thuật bổ sung gồm activation checkpointing/recomputation, microbatching và gradient accumulation, mixed precision, sequence/context parallelism khi sequence activation quá lớn, và CPU/NVMe offload nếu memory vẫn thiếu và latency chấp nhận được.

Không bật tất cả kỹ thuật cùng lúc mà không đo; chúng có thể tương tác và làm training chậm hơn.

## 8. Offload: đưa state ra khỏi GPU

Khi sharding qua GPUs vẫn chưa đủ, một số hệ thống chuyển một phần states sang CPU memory hoặc NVMe storage.

### 8.1. Optimizer offload

Optimizer states (và trong một số thiết kế cả optimizer computation) được chuyển sang CPU. GPU có thêm chỗ cho parameters/activations, nhưng optimizer step có thể phải truyền gradients và updated parameters qua PCIe hoặc interconnect.

### 8.2. Parameter offload

Một phần parameters được lưu trên CPU/NVMe và đưa về GPU khi layer cần compute. Đây là cách mở rộng dung lượng state vượt tổng VRAM, nhưng có thể làm training chậm nếu data movement không được overlap tốt.

### 8.3. NVMe offload

NVMe cung cấp dung lượng lớn hơn CPU RAM nhưng latency và bandwidth thường kém hơn GPU memory/host memory. Cần prefetch, buffering và scheduling để không khiến GPU chờ dữ liệu.

### 8.4. Khi nào offload đáng dùng?

- Model state vẫn vượt tổng VRAM sau sharding.
- Có CPU RAM/NVMe đủ lớn.
- Compute workload đủ dài để overlap transfer.
- Training throughput vẫn chấp nhận được.

Offload là trade-off capacity/throughput, không phải bộ nhớ “miễn phí”. Hãy đo host-to-device bytes, transfer time, optimizer step time và GPU idle time.

## 9. State sharding khác tensor và pipeline parallelism

Các kỹ thuật parallelism giải quyết những chiều khác nhau và có thể kết hợp.

### 9.1. Data parallelism

Mỗi rank xử lý data shard riêng; model logic giống nhau. DDP replicate model states, còn ZeRO/FSDP shard model states giữa data-parallel ranks.

### 9.2. Tensor parallelism

Tensor parallelism chia phép toán bên trong một layer, ví dụ chia weight matrix theo output features hoặc input features. Mỗi rank tính một phần của matrix multiplication và trao đổi activations/partial outputs khi cần. Nó phân chia computation và parameter tensors trong layer, khác với FSDP vốn materialize parameters đầy đủ cho layer khi tính toán.

### 9.3. Pipeline parallelism

Pipeline parallelism chia model theo các stages/layer groups. Microbatches đi qua các stages theo lịch; mục tiêu là phân bố model computation và parameters theo chiều sâu. Pipeline bubble và activation transfers ảnh hưởng utilization.

### 9.4. Hybrid parallelism

Một mô hình lớn có thể kết hợp:

- Tensor parallel trong một node.
- Pipeline parallel giữa các groups of layers.
- FSDP/ZeRO data parallel giữa các replicas.
- Sequence/context parallel cho activation tensors dài.

Hybrid setup tăng khả năng scale nhưng làm phức tạp topology, checkpoint mapping và collective scheduling.

### 9.5. Bảng chọn kỹ thuật

| Bottleneck | Kỹ thuật thường xem xét |
| --- | --- |
| Throughput thấp, model state vừa GPU | DDP |
| Optimizer states quá lớn | ZeRO-1 hoặc optimizer sharding |
| Gradients và optimizer states quá lớn | ZeRO-2 |
| Parameters cũng không vừa một GPU | ZeRO-3/FSDP FULL_SHARD |
| Một layer matrix quá lớn để tính trên một GPU | Tensor parallelism |
| Model depth/parameters cần chia theo stages | Pipeline parallelism |
| Activations dài/sequence lớn | Activation checkpointing, sequence/context parallelism |
| Tổng model state vượt tổng VRAM | Sharding kết hợp CPU/NVMe offload |

## 10. PyTorch FSDP: một training skeleton

Ví dụ dưới đây minh họa root FSDP wrapping cho một model có thể được khởi tạo trên từng rank. Với transformer lớn, nên cân nhắc wrapping theo transformer blocks để giảm kích thước materialization unit.

### 10.1. Khởi tạo process group và FSDP

~~~python
import os
import torch
import torch.distributed as dist

from torch.distributed.fsdp import (
    FullyShardedDataParallel as FSDP,
    MixedPrecision,
    ShardingStrategy,
)


def build_fsdp_model(model):
    local_rank = int(os.environ["LOCAL_RANK"])
    torch.cuda.set_device(local_rank)
    device = torch.device("cuda", local_rank)

    dist.init_process_group(backend="nccl")

    model = model.to(device)
    mixed_precision = MixedPrecision(
        param_dtype=torch.bfloat16,
        reduce_dtype=torch.bfloat16,
        buffer_dtype=torch.bfloat16,
    )
    model = FSDP(
        model,
        sharding_strategy=ShardingStrategy.FULL_SHARD,
        mixed_precision=mixed_precision,
        device_id=device,
        use_orig_params=True,
        sync_module_states=True,
    )
    return model, device
~~~

Đây là root-wrap skeleton cho model có thể được khởi tạo đầy đủ trên từng rank. Với model rất lớn, việc gọi model.to(device) trước khi wrap có thể OOM; cân nhắc khởi tạo trên CPU/meta device, dùng param_init_fn/sync_module_states theo API phù hợp và wrap theo transformer blocks. Ví dụ auto-wrap:

~~~python
from functools import partial
from torch.distributed.fsdp.wrap import transformer_auto_wrap_policy

auto_wrap_policy = partial(
    transformer_auto_wrap_policy,
    transformer_layer_cls={TransformerBlock},
)
model = FSDP(
    model,
    auto_wrap_policy=auto_wrap_policy,
    sharding_strategy=ShardingStrategy.FULL_SHARD,
    device_id=device,
    sync_module_states=True,
)
~~~

Trong đó TransformerBlock là class block thực tế của kiến trúc đang huấn luyện. Process group phải được khởi tạo trên tất cả ranks theo cùng thứ tự. BF16 cần GPU/hardware và software stack hỗ trợ; nếu không, chọn precision phù hợp và kiểm tra stability. FSDP wrapper và optimizer phải được tạo nhất quán; optimizer thường được khởi tạo sau khi model đã được wrap để nó tham chiếu đúng parameters do FSDP quản lý.

### 10.2. Distributed sampler

~~~python
from torch.utils.data import DataLoader
from torch.utils.data.distributed import DistributedSampler


def make_distributed_loader(dataset, batch_size):
    sampler = DistributedSampler(
        dataset,
        shuffle=True,
        drop_last=True,
    )
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        sampler=sampler,
        pin_memory=True,
        num_workers=4,
    )
    return loader, sampler
~~~

Mỗi rank nhận phần dữ liệu tương ứng. Gọi sampler.set_epoch(epoch) ở đầu mỗi epoch để shuffle khác nhau nhưng vẫn đồng bộ cách phân phối giữa ranks.

### 10.3. Training loop

~~~python
def train_one_epoch(
    model,
    optimizer,
    loader,
    sampler,
    device,
    loss_fn,
    epoch,
):
    model.train()
    sampler.set_epoch(epoch)
    total_loss = 0.0
    total_examples = 0

    for inputs, targets in loader:
        inputs = inputs.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)

        optimizer.zero_grad(set_to_none=True)
        outputs = model(inputs)
        loss = loss_fn(outputs, targets)
        loss.backward()
        optimizer.step()

        batch_size = targets.shape[0]
        total_loss += loss.detach().item() * batch_size
        total_examples += batch_size

    return total_loss / max(total_examples, 1)
~~~

Đây là skeleton tối giản. Trong production, loss logging cần reduce tổng loss và số examples qua ranks để tạo global metric; nếu loss_fn trả mean theo local batch, cách nhân lại batch size ở trên chỉ đúng khi batch sizes bằng nhau. Với variable token counts hoặc weighted losses, cần reduce đúng numerator và denominator.

### 10.4. Khởi tạo optimizer sau FSDP wrapping

~~~python
model, device = build_fsdp_model(Model())
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=3e-4,
    weight_decay=0.01,
)
~~~

Hyperparameters ở đây chỉ là ví dụ. FSDP không tự chọn learning rate hoặc global batch size phù hợp; cần tune theo model, dataset và number of ranks.

### 10.5. Launch bằng torchrun

Ví dụ chạy một node có 4 GPUs:

~~~bash
torchrun --standalone --nproc_per_node=4 train_fsdp.py
~~~

Với nhiều nodes, cần cấu hình node rank, rendezvous endpoint và số processes per node đồng nhất. Mọi ranks phải chạy cùng script và tham gia cùng collective sequence.

## 11. Gradient accumulation và synchronization

Gradient accumulation tăng effective batch size mà không cần giữ toàn bộ batch trên GPU cùng lúc. Với FSDP, cách tắt gradient synchronization ở các microbatches đầu có thể giảm communication, nhưng cần hiểu memory implications.

### 11.1. Accumulation cơ bản

Nếu có $A$ microbatches và loss mỗi microbatch là mean, thường scale loss:

$$
\mathcal L_{\mathrm{micro}}=
\frac{1}{A}\mathcal L_{\mathrm{mean}}.
$$

Sau $A$ backward passes mới optimizer step. Điều này mô phỏng gradient trung bình của batch lớn nếu microbatches có cùng số examples và loss weighting đồng nhất.

### 11.2. Synchronization và no_sync

Một số wrappers cung cấp no_sync context để trì hoãn gradient synchronization trong các microbatches đầu. Với FSDP, no_sync có thể giữ gradients đầy đủ thay vì reduce-scatter ngay, làm tăng memory. Dùng no_sync chỉ khi có đủ memory và đã xác minh semantics cho FSDP version đang chạy.

### 11.3. Global batch và loss weighting

Nếu các ranks có số samples khác nhau, lấy mean gradient cục bộ rồi average đều theo rank có thể không bằng global sample mean. Cần scale theo số examples/tokens thật:

$$
g_{\mathrm{global}}=
\frac{\sum_r n_r g_r^{\mathrm{mean}}}
{\sum_r n_r}.
$$

Với token-level losses, $n_r$ nên là số valid tokens chứ không nhất thiết là số sequences.

## 12. Checkpoint và optimizer state trong FSDP

Checkpoint của mô hình sharded không đơn giản là lấy state dict trên rank 0 rồi lưu như model replicated. Mỗi rank chỉ có một phần parameters/optimizer states theo shard mapping; checkpoint protocol phải thu thập hoặc lưu đúng các phần cần thiết.

### 12.1. Full state dict

Full state dict tập hợp parameters thành một state dict đầy đủ. Nó thuận tiện để dùng ngoài FSDP hoặc chuyển sang inference, nhưng có thể cần nhiều CPU RAM và communication khi gather. Cấu hình rank0-only giúp chỉ rank 0 giữ full state dict cuối cùng; các ranks khác vẫn phải tham gia collectives cần thiết.

Ví dụ theo FSDP state-dict API:

~~~python
import torch
import torch.distributed as dist

from torch.distributed.fsdp import (
    FullyShardedDataParallel as FSDP,
    FullOptimStateDictConfig,
    FullStateDictConfig,
    StateDictType,
)


def save_full_checkpoint(model, optimizer, path):
    rank = dist.get_rank()
    with FSDP.state_dict_type(
        model,
        StateDictType.FULL_STATE_DICT,
        FullStateDictConfig(
            offload_to_cpu=True,
            rank0_only=True,
        ),
        FullOptimStateDictConfig(
            offload_to_cpu=True,
            rank0_only=True,
        ),
    ):
        model_state = model.state_dict()
        optimizer_state = FSDP.optim_state_dict(
            model, optimizer
        )

    if rank == 0:
        torch.save(
            {
                "model": model_state,
                "optimizer": optimizer_state,
            },
            path,
        )
    dist.barrier()
~~~

API state-dict có thể thay đổi giữa các thế hệ FSDP/PyTorch; cần đối chiếu phiên bản đang dùng. Mọi ranks phải gọi save routine theo cùng thứ tự để tránh collective mismatch. Chỉ rank 0 ghi file full checkpoint.

### 12.2. Khôi phục full checkpoint

Với full checkpoint, load model state và chuyển optimizer state về format mà optimizer của FSDP instance hiện tại sử dụng:

~~~python
def load_full_checkpoint(model, optimizer, path):
    rank = dist.get_rank()
    checkpoint = None
    if rank == 0:
        checkpoint = torch.load(
            path,
            map_location="cpu",
            weights_only=False,
        )

    objects = [checkpoint]
    dist.broadcast_object_list(objects, src=0)
    checkpoint = objects[0]

    with FSDP.state_dict_type(
        model,
        StateDictType.FULL_STATE_DICT,
        FullStateDictConfig(
            offload_to_cpu=True,
            rank0_only=False,
        ),
        FullOptimStateDictConfig(
            offload_to_cpu=True,
            rank0_only=False,
        ),
    ):
        model.load_state_dict(checkpoint["model"])
        optim_state = FSDP.optim_state_dict_to_load(
            model,
            optimizer,
            checkpoint["optimizer"],
        )
        optimizer.load_state_dict(optim_state)
~~~

Đoạn broadcast object để minh họa đơn giản, không phù hợp với checkpoint rất lớn vì có thể tạo bottleneck host memory/network. Với checkpoint lớn, ưu tiên distributed checkpoint APIs hoặc cơ chế lưu shard song song. Cần kiểm tra format/API theo phiên bản PyTorch.

### 12.3. Sharded state dict và distributed checkpoint

Sharded checkpoint lưu từng phần state theo ranks hoặc state chunks, tránh tập hợp toàn bộ model state vào một process. Distributed Checkpoint (DCP) của PyTorch hỗ trợ lưu/khôi phục state phân tán và có thể giúp thay đổi topology/world size trong những trường hợp được hỗ trợ bởi state-dict representation.

Khi dùng sharded checkpoint, ghi:

- World size và mesh/process topology.
- Model architecture/config và parameter naming.
- PyTorch/FSDP version.
- Optimizer type và hyperparameters.
- Checkpoint format (full hay sharded).
- Cách map shards khi load.

Không giả định mọi sharded checkpoint có thể load trực tiếp với mọi world size hoặc mọi phiên bản framework.

### 12.4. Model checkpoint và training resume

Inference checkpoint có thể chỉ cần model weights. Training-resume checkpoint thường cần optimizer state, scheduler state, gradient scaler nếu dùng FP16, random number generator states, training step/epoch, sampler progress và config. Nếu bỏ optimizer state, resume không tương đương tiếp tục cùng trajectory optimization.

### 12.5. Atomicity và checkpoint consistency

Trong distributed job, tất cả ranks phải hoàn tất các collectives liên quan trước khi checkpoint được coi là hợp lệ. Ghi vào temporary path rồi rename/commit sau khi save hoàn tất giúp tránh để lại checkpoint dở dang khi job bị ngắt.

## 13. Ước lượng bộ nhớ thực tế và peak memory

State sharding thường được giới thiệu bằng công thức chia $D$, nhưng GPU memory peak phụ thuộc vòng đời tensors.

### 13.1. Memory budget

Một mô hình đơn giản:

$$
M_{\mathrm{GPU}}=
M_{\mathrm{persistent\ state}}
+M_{\mathrm{activations}}
+M_{\mathrm{gathered\ params}}
+M_{\mathrm{communication}}
+M_{\mathrm{workspace}}
+M_{\mathrm{fragmentation}}.
$$

Các thành phần thay đổi theo thời điểm. Peak memory là giá trị lớn nhất của tổng đồng thời, không phải chỉ tổng persistent state sau khi chia shard.

### 13.2. Prefetch window

Prefetch parameters cho layer kế tiếp có thể tăng overlap nhưng làm nhiều parameter groups cùng tồn tại trên GPU. Tăng prefetch depth có thể giảm communication stalls nhưng tăng peak memory. Cần đo throughput và peak allocated/reserved memory cùng lúc.

### 13.3. Activation checkpointing

Checkpointing giữ ít activations hơn trong forward rồi recompute một phần khi backward. Nó giảm activation memory nhưng tăng compute. FSDP và activation checkpointing giải quyết hai thành phần memory khác nhau nên thường bổ sung cho nhau.

### 13.4. Fragmentation và allocator

Nhiều tensor allocations có kích thước thay đổi có thể gây fragmentation. Một model có tổng tensor bytes nhỏ hơn VRAM vẫn có thể OOM vì cần một contiguous block hoặc temporary buffer tại một thời điểm. Đo peak allocated và reserved memory, không chỉ nhìn parameter count.

### 13.5. Padding và uneven shards

Khi tensor size không chia hết cho world size hoặc flattening groups có alignment constraints, shards có thể cần padding. Công thức $M/D$ là lý tưởng; phần padding và metadata làm tăng storage.

## 14. Hiệu năng và scaling

### 14.1. Memory savings không đồng nghĩa training nhanh hơn

ZeRO-3/FSDP có thể cho phép model lớn hơn, nhưng parameter all-gather và gradient reduce-scatter tạo communication. Nếu model state đã vừa GPU, DDP có thể nhanh hơn do ít materialization overhead.

### 14.2. Strong scaling

Strong scaling giữ tổng batch/data cố định và tăng số GPUs. Lý tưởng, thời gian mỗi step giảm theo số GPUs; thực tế communication, synchronization, kernel launch và input pipeline làm scaling sublinear.

### 14.3. Weak scaling

Weak scaling giữ local batch size cố định khi tăng GPUs, do đó global batch tăng. Throughput có thể tăng nhưng optimization dynamics thay đổi vì effective batch lớn hơn; cần tune learning rate/schedule và đánh giá convergence.

### 14.4. Throughput metrics

Theo dõi:

- Samples/sec hoặc tokens/sec toàn job.
- Step time và time spent in collectives.
- GPU utilization và memory peak.
- Host-to-device/NVMe transfer time nếu offload.
- Scaling efficiency theo world size.
- Time-to-quality, không chỉ time-per-step.

### 14.5. Scaling efficiency

Với $D$ devices, speedup:

$$
S(D)=\frac{T(1)}{T(D)},
$$

và parallel efficiency:

$$
E(D)=\frac{S(D)}{D}.
$$

Trong đó $T(D)$ là thời gian hoàn thành cùng một workload với $D$ devices (strong scaling). Với sharded training, so sánh phải cùng model, effective batch, number of optimizer steps và quality target; nếu đổi batch size hoặc convergence behavior thì time-per-step đơn lẻ không đủ.

## 15. Cấu hình ZeRO và chọn stage

Các framework như DeepSpeed cho phép khai báo ZeRO stage cùng communication/offload options bằng config. Ví dụ dưới đây minh họa cấu trúc cấu hình stage 3:

~~~json
{
  "train_micro_batch_size_per_gpu": 2,
  "gradient_accumulation_steps": 8,
  "zero_optimization": {
    "stage": 3,
    "overlap_comm": true,
    "contiguous_gradients": true,
    "reduce_scatter": true
  }
}
~~~

Đây là cấu hình khởi đầu minh họa, không phải recipe tối ưu cho mọi model. Cần kiểm tra các field được hỗ trợ trong DeepSpeed version đang cài, sau đó tune microbatch size, accumulation, bucket sizes, prefetch và communication overlap.

### 15.1. Optimizer offload tùy chọn

Nếu optimizer states vẫn chiếm nhiều VRAM, một config có thể bổ sung CPU offload:

~~~json
{
  "zero_optimization": {
    "stage": 2,
    "offload_optimizer": {
      "device": "cpu",
      "pin_memory": true
    }
  }
}
~~~

Đoạn trên chỉ minh họa phần zero_optimization; trong config thực tế phải kết hợp với batch size, optimizer, precision và các trường bắt buộc khác của framework. CPU offload có thể giảm VRAM nhưng tăng host memory/transfer cost.

### 15.2. Quy tắc chọn stage ban đầu

1. Đo model-state breakdown trên một GPU trước.
2. Nếu optimizer state là phần vượt memory, thử Stage 1.
3. Nếu gradients cũng cần giải phóng, thử Stage 2.
4. Nếu parameters không vừa GPU, thử Stage 3/FSDP FULL_SHARD.
5. Nếu Stage 3 vẫn không đủ, cân nhắc activation checkpointing, smaller microbatch, tensor/pipeline parallelism hoặc offload.
6. Đo time-to-quality và throughput trước khi quyết định.

## 16. Chẩn đoán lỗi và lựa chọn cấu hình

### 16.1. Out of memory trước forward

Nguyên nhân có thể là parameters/optimizer states được khởi tạo replicated trước khi wrap, root FSDP unit quá lớn, hoặc optimizer được tạo trước FSDP wrapping. Với model rất lớn, cần cân nhắc CPU/meta initialization, auto-wrap theo blocks và tạo optimizer sau wrapping.

### 16.2. Out of memory ở forward/backward

Kiểm tra activation memory, full parameters đang materialize, prefetch depth, communication buffers, batch/sequence length và checkpointing. Sharding state không làm activation tensors tự nhỏ đi.

### 16.3. OOM ở optimizer step

Optimizer states có thể được khởi tạo lazy ở lần step đầu; peak memory khi đó cao hơn sau warmup. Kiểm tra optimizer implementation, master weights, temporary update buffers và offload strategy.

### 16.4. GPU memory thấp nhưng training chậm

Có thể communication trở thành bottleneck. Đo all-gather/reduce-scatter time, interconnect bandwidth, bucket size, wrap granularity và overlap. Nếu model state vừa GPU, DDP hoặc sharding ít sâu hơn có thể nhanh hơn.

### 16.5. Hang hoặc collective timeout

Các nguyên nhân phổ biến:

- Một rank gặp exception trước collective trong khi ranks khác vẫn chờ.
- Ranks gọi collectives với thứ tự khác nhau.
- Một rank skip batch/optimizer step do local condition.
- World size, rendezvous hoặc device mapping sai.
- Data loader của một rank bị treo hoặc hết dữ liệu sớm.

Kiểm tra logs của mọi ranks, bật distributed debug logging, bảo đảm control flow giống nhau và dùng timeout phù hợp. Một lỗi ở rank đơn lẻ thường biểu hiện thành hang trên các ranks còn lại.

### 16.6. Loss khác nhau giữa ranks

Trong data parallel training, local losses khác nhau là bình thường vì mỗi rank nhận data khác nhau. Sau đồng bộ, model parameters nên nhất quán theo strategy. Để so sánh loss toàn cục, reduce numerator/denominator thay vì lấy trung bình đơn giản các rank means khi batch sizes khác nhau.

### 16.7. Checkpoint load lỗi

Kiểm tra format full/sharded, world size, model wrapping order, parameter names, optimizer type và framework version. Không load local shard như full state dict hoặc bỏ qua optimizer-state conversion.

### 16.8. Quyết định bằng profile

Trước khi đổi stage, lập profile:

| Triệu chứng | Thành phần cần đo |
| --- | --- |
| OOM ngay khi khởi tạo | Parameter/optimizer state và initialization peak |
| OOM khi forward | Activations, gathered parameters, prefetch buffers |
| OOM khi backward | Activations, gradients, reduce-scatter buffers |
| OOM khi optimizer step | Optimizer states, master weights, update temporaries |
| GPU utilization thấp | Communication waits, input pipeline, CPU/NVMe transfer |
| Scaling kém | Collective time, topology, synchronization, batch size |

## 17. Case study: huấn luyện transformer vượt bộ nhớ một GPU

Một nhóm cần fine-tune transformer có 8 tỷ parameters. Mỗi GPU có 80 GiB VRAM; AdamW và activations khiến replicated training không vừa bộ nhớ. Nhóm có 8 GPUs trong một node, kết nối tốc độ cao giữa các GPUs.

### 17.1. Ước lượng ban đầu

Giả sử state accounting đơn giản là 16 bytes/parameter:

$$
M_{\mathrm{state}}=
8\times10^9\times16
=128\times10^9\text{ bytes}
\approx119,2\text{ GiB}.
$$

Replicated model state vượt dung lượng một GPU 80 GiB, chưa kể activations và buffers.

### 17.2. So sánh memory lý tưởng

Với 8 ranks, nếu shard cân bằng:

- DDP: khoảng 119,2 GiB state mỗi rank.
- ZeRO-1: chỉ shard optimizer states; vẫn còn parameters và gradients replicate.
- ZeRO-2: parameters replicate; gradients và optimizer states được chia.
- ZeRO-3/FSDP FULL_SHARD: model-state storage lý tưởng khoảng $119,2/8\approx14,9$ GiB/rank.

Con số 14,9 GiB là persistent-state estimate, không phải peak memory. Layer parameters được all-gather, activations và buffers vẫn cần chỗ.

### 17.3. Kế hoạch thực nghiệm

1. Đo memory breakdown và throughput baseline ở một GPU với model nhỏ hơn hoặc một cấu hình khả thi.
2. Chạy FSDP FULL_SHARD trên 8 GPUs; wrap theo transformer blocks.
3. Bắt đầu với microbatch nhỏ, mixed precision phù hợp và optimizer AdamW.
4. Đo peak memory ở forward, backward và optimizer step.
5. Nếu activation peak lớn, thêm activation checkpointing hoặc giảm sequence length/microbatch.
6. Profile all-gather/reduce-scatter và thử prefetch/overlap.
7. Lưu sharded checkpoint, sau đó kiểm tra resume từ checkpoint.
8. So sánh tokens/sec và time-to-validation-quality qua nhiều runs.

### 17.4. Đánh giá trade-off

Nếu FULL_SHARD vừa bộ nhớ nhưng tokens/sec thấp, kiểm tra collective time và wrap granularity. Nếu root wrap tạo full model materialization quá lớn, wrap theo blocks. Nếu communication chiếm phần lớn step time, thử hybrid sharding hoặc tensor parallelism theo topology. Nếu model state vừa nhưng activations vẫn OOM, sharding sâu hơn có thể không giải quyết nguyên nhân; cần activation checkpointing hoặc sequence parallelism.

### 17.5. Điều kiện chấp nhận

Chọn cấu hình khi:

- Training không OOM trong đủ nhiều steps/epochs.
- Loss/gradients hữu hạn và model state đồng bộ đúng.
- Checkpoint save/load/resume thành công.
- Throughput và time-to-quality đáp ứng yêu cầu.
        - Evaluation quality tương đương baseline trong sai số dự kiến.

## 18. Các lỗi thường gặp

- **DDP:** DDP mặc định replicate parameters và optimizer states.
- **Dùng công thức $M/D$ cho toàn bộ memory:** activations và temporary buffers không tự chia như vậy.
- **Coi bytes/parameter là hằng số:** optimizer, precision và master weights làm thay đổi accounting.
- **Chọn ZeRO-3 dù model đã vừa GPU:** communication overhead có thể làm chậm training.
- **Cho rằng ZeRO-1 shard parameters:** Stage 1 shard optimizer states; parameters vẫn replicated.
- **Cho rằng ZeRO-2 shard parameters:** Stage 2 shard gradients và optimizer states; parameters vẫn replicated.
- **Quên all-gather ở Stage 3:** parameters phải được materialize khi layer cần compute.
- **Bỏ qua reduce-scatter:** gradient ownership và communication semantics bị hiểu sai.
- **Wrap FSDP toàn model quá lớn:** peak memory khi all-gather có thể OOM.
- **Wrap quá nhiều module nhỏ:** collective launch overhead tăng.
- **Tạo optimizer trước FSDP wrapping:** optimizer có thể giữ references không phù hợp với wrapped parameters.
- **Khởi tạo full model trên mọi GPU rồi mới shard:** initialization peak vẫn có thể OOM.
- **Bật mixed precision mà không kiểm tra state dtype:** memory estimate sai.
- **Dùng no_sync không tính memory:** full gradients có thể tồn tại lâu hơn và tăng VRAM.
- **Tính global loss bằng mean-of-means:** sai khi rank batch sizes hoặc token counts khác nhau.
- **Lưu mỗi local shard như full checkpoint:** checkpoint không thể khôi phục đúng.
- **Chỉ lưu model weights khi cần resume:** optimizer/scheduler/scaler/RNG states bị mất.
- **Giả định checkpoint đổi world size luôn được:** phụ thuộc format và API.
- **Bỏ qua collective order:** một rank đi nhánh khác có thể làm cả job hang.
- **Đánh giá scaling bằng step time duy nhất:** bỏ qua batch size, optimizer steps và time-to-quality.
- **Dùng offload mà không đo PCIe/NVMe:** tiết kiệm VRAM nhưng transfer trở thành bottleneck.
- **Không profile peak memory:** OOM có thể xảy ra trong gather/prefetch dù persistent state nhỏ.

## 19. Bài tập tự luyện

### Bài A — Memory accounting

Một model có 2 tỷ parameters. Giả sử parameters FP32, gradients FP32 và Adam có hai FP32 moments. Tính tổng model-state memory theo GB thập phân và GiB, chưa tính activations.

### Bài B — ZeRO stages

Với model ở bài A, giả sử $M_P=8$ GB, $M_G=8$ GB, $M_O=16$ GB và có 4 ranks. Tính state memory lý tưởng mỗi rank cho DDP, ZeRO-1, ZeRO-2 và ZeRO-3.

### Bài C — Global batch

Có 8 ranks, local batch size 4 và gradient accumulation 3 microbatches. Tính global batch size nếu mỗi microbatch có đúng 4 examples trên mọi rank.

### Bài D — Chọn strategy

Parameters vừa GPU nhưng Adam states gây OOM. Nên thử ZeRO stage nào trước? Giải thích vì sao.

### Bài E — Activation bottleneck

FSDP FULL_SHARD giảm persistent model state xuống còn 10 GiB/rank nhưng peak memory vẫn OOM ở backward. Nêu ít nhất ba thành phần hoặc kỹ thuật cần kiểm tra.

### Bài F — Communication

Giải thích vai trò của all-gather và reduce-scatter trong full sharding. Vì sao tăng prefetch depth có thể cải thiện throughput nhưng làm tăng peak memory?

### Bài G — Checkpoint

Một job FSDP có 8 ranks. Rank 0 lưu local parameter shard vào file tên model.pt rồi nhóm dùng file đó để load trên một GPU. Vì sao cách này không đúng? Nêu hai cách checkpoint phù hợp hơn.

### Đáp án tự đối chiếu

**A.** Mỗi parameter cần 4 bytes cho parameters, 4 bytes cho gradients và 8 bytes cho Adam moments, tổng 16 bytes. Với $2\times10^9$ parameters: $32\times10^9$ bytes = 32 GB = khoảng 29,8 GiB.

**B.** DDP: $8+8+16=32$ GB/rank. ZeRO-1: $8+8+16/4=20$ GB/rank. ZeRO-2: $8+(8+16)/4=14$ GB/rank. ZeRO-3: $(8+8+16)/4=8$ GB/rank. Đây là persistent-state estimates, chưa gồm temporary memory.

**C.** $B_{\mathrm{global}}=8\times4\times3=96$ examples mỗi optimizer step.

**D.** Thử ZeRO-1 vì nó shard optimizer states trong khi parameters/gradients vẫn replicated. Nếu gradients tiếp tục là bottleneck thì thử Stage 2.

**E.** Kiểm tra activations, gathered parameter units, communication/prefetch buffers, workspace và fragmentation. Thử activation checkpointing, giảm microbatch/sequence length hoặc giảm prefetch depth.

**F.** All-gather tập hợp parameter shards thành weights cần cho layer compute; reduce-scatter tổng hợp gradient contributions rồi chia gradient shards về owners. Prefetch depth đưa weights của nhiều layers lên GPU sớm hơn để overlap communication với compute, nhưng nhiều full parameter groups cùng tồn tại làm peak memory tăng.

**G.** Rank 0 chỉ có local shard, không phải full model; file đó thiếu các shards còn lại. Có thể tạo full state dict qua collective với rank0-only save, hoặc lưu sharded/distributed checkpoint từ tất cả ranks bằng checkpoint API phù hợp.

## 20. Checklist sharding parameters, gradients và optimizer states

- [ ] Đo số parameters, dtype và model-state bytes theo từng thành phần.
- [ ] Tính activations, buffers và peak memory riêng với persistent state.
- [ ] Thiết lập DDP baseline và đo throughput.
- [ ] Chọn ZeRO stage theo phần state đang gây memory bottleneck.
- [ ] Hiểu parameters/gradients/optimizer ownership ở mỗi stage.
- [ ] Kiểm tra all-gather, reduce-scatter, all-reduce và broadcast semantics.
- [ ] Chọn FSDP wrap policy theo block/module boundaries.
- [ ] Tạo optimizer sau khi FSDP wrapping.
- [ ] Cấu hình mixed precision và xác minh state dtypes.
- [ ] Kiểm tra global batch, gradient accumulation và loss weighting.
- [ ] Đo peak memory ở initialization, forward, backward và optimizer step.
- [ ] Profile communication volume, collective time và overlap.
- [ ] Chỉ bật CPU/NVMe offload khi transfer cost chấp nhận được.
- [ ] Lưu full hoặc sharded checkpoint theo mục tiêu inference/resume.
- [ ] Kiểm tra checkpoint load/resume và optimizer state mapping.
- [ ] Đồng bộ control flow/collective order trên tất cả ranks.
- [ ] Báo samples/tokens per second, scaling efficiency và time-to-quality.
- [ ] So sánh nhiều seeds/configs với cùng evaluation protocol.
- [ ] Lưu framework version, topology, world size và config.

**Kết luận:** Sharding phân phối parameters, gradients và optimizer states giữa các ranks để giảm model-state memory trên mỗi GPU. ZeRO-1 shard optimizer states; ZeRO-2 shard thêm gradients; ZeRO-3 shard cả parameters và dùng all-gather/reduce-scatter trong vòng đời tính toán. FSDP cung cấp cơ chế sharding tương ứng trong PyTorch. Lợi ích về dung lượng luôn đi cùng chi phí communication, temporary materialization và checkpoint coordination. Trong **AI_DEEP_LEARNING**, lựa chọn đúng phải dựa trên memory profile thực tế, throughput, time-to-quality và khả năng khôi phục checkpoint, không chỉ dựa trên công thức chia bộ nhớ lý tưởng.
