# Phân biệt data parallelism, model parallelism và pipeline parallelism

> **Chương:** Huấn luyện phân tán  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mục tiêu và cơ chế của data parallelism, model parallelism và pipeline parallelism.
2. Phân biệt việc chia dữ liệu giữa các bản sao mô hình với việc chia tham số và phép tính của một mô hình qua nhiều thiết bị.
3. Mô tả synchronous data parallelism bằng local forward/backward, gradient reduction và optimizer update.
4. Phân biệt tensor parallelism và pipeline parallelism như hai cách chia mô hình.
5. Giải thích micro-batch, pipeline stage, pipeline bubble và các lịch chạy forward/backward.
6. Tính effective global batch size khi kết hợp data parallelism và gradient accumulation.
7. Chọn chiến lược dựa trên kích thước mô hình, bộ nhớ, băng thông liên kết và đặc điểm workload.
8. Nhận biết vai trò của DDP, FSDP và ZeRO trong hệ sinh thái PyTorch/distributed training.
9. Viết baseline huấn luyện PyTorch DistributedDataParallel có sampler, checkpoint và rank handling đúng.
10. Đánh giá throughput, scaling efficiency, communication overhead, memory và tính đúng đắn khi huấn luyện nhiều GPU hoặc nhiều máy.

## 1. Vì sao cần huấn luyện phân tán?

Mạng nơ-ron hiện đại có thể cần nhiều phép tính, bộ nhớ và dữ liệu hơn khả năng của một thiết bị. Một GPU đơn lẻ có thể không đủ:
- Bộ nhớ để chứa tham số, gradient, optimizer states và activations.
- Throughput để huấn luyện trong thời gian chấp nhận được.
- Băng thông để đọc và xử lý dữ liệu lớn.
- Khả năng xử lý batch hoặc sequence dài.

**Distributed training** sử dụng nhiều thiết bị, thường là nhiều GPU trên một máy hoặc nhiều máy nối qua mạng, để thực hiện một công việc huấn luyện chung.

Mục tiêu có thể là:
- Tăng tốc thời gian huấn luyện.
- Huấn luyện mô hình lớn hơn giới hạn bộ nhớ một GPU.
- Tăng kích thước batch hoặc số token, ảnh, graph xử lý mỗi giây.
- Tận dụng cụm GPU sẵn có.

Ba ý tưởng cần phân biệt:
- **Data parallelism:** mỗi thiết bị giữ một bản sao mô hình và xử lý một phần dữ liệu khác nhau.
- **Model parallelism:** các phần của một mô hình được đặt trên nhiều thiết bị.
- **Pipeline parallelism:** mô hình được chia thành các stage tuần tự trên nhiều thiết bị; dữ liệu đi qua các stage theo dạng pipeline.

Pipeline parallelism là một nhánh của model parallelism. Trong thực tế, người ta thường so sánh ba tên gọi này vì chúng mô tả ba cách tổ chức công việc khác nhau ở cấp triển khai. Về phân loại khái niệm, pipeline là một kiểu model parallelism.

## 2. Một bước huấn luyện gồm những gì?

Với một mini-batch, huấn luyện supervised thông thường gồm:
1. Đưa input qua mô hình (forward pass).
2. Tính loss so với target.
3. Tính gradient bằng backpropagation.
4. Cập nhật tham số bằng optimizer.

Với tham số \(\theta\), batch \(B\) và loss \(\mathcal L\):

\[
g_B=\nabla_\theta
\frac{1}{|B|}\sum_{(x,y)\in B}\ell(f_\theta(x),y).
\]

Optimizer sử dụng gradient để cập nhật:

\[
\theta_{t+1}=\operatorname{Update}(\theta_t,g_B).
\]

Distributed training thay đổi cách dữ liệu, phép tính, gradient và trạng thái mô hình được phân bố giữa thiết bị. Muốn hiểu đúng chiến lược, cần xác định:
- Tham số nào nằm trên mỗi GPU?
- Mỗi GPU xử lý dữ liệu nào?
- Gradient được tính và truyền như thế nào?
- Optimizer update được thực hiện ở đâu?
- Activations phải truyền qua thiết bị nào?
- Những bước nào có thể chạy đồng thời?

## 3. Data parallelism là gì?

Trong **data parallelism**, mỗi worker/GPU giữ một bản sao của cùng mô hình. Batch toàn cục được chia thành các local mini-batches khác nhau. Mỗi worker chạy forward và backward trên phần dữ liệu của mình, sau đó gradient được đồng bộ để các bản sao cập nhật nhất quán.

Giả sử có \(P\) GPU, batch toàn cục B được chia:

\[
B=B_1\cup B_2\cup\cdots\cup B_P.
\]

Mỗi worker tính gradient cục bộ:

\[
g_p=\nabla_\theta \mathcal L_{B_p}(\theta).
\]

Với local batch có kích thước bằng nhau và loss được lấy trung bình trên mỗi local batch, synchronous data parallelism thường tính gradient trung bình:

\[
g=\frac{1}{P}\sum_{p=1}^{P}g_p.
\]

Mỗi worker nhận gradient đã đồng bộ và cập nhật bản sao tham số theo cùng optimizer state.

### 3.1. Sơ đồ data parallelism

~~~mermaid
flowchart TB
    A["Global batch"] --> B["Chia thành local batches"]
    B --> C1["GPU 0: Model copy + Batch 0"]
    B --> C2["GPU 1: Model copy + Batch 1"]
    B --> C3["GPU 2: Model copy + Batch 2"]
    C1 --> D1["Local gradients"]
    C2 --> D2["Local gradients"]
    C3 --> D3["Local gradients"]
    D1 --> E["All-reduce gradients"]
    D2 --> E
    D3 --> E
    E --> F["Mỗi GPU nhận gradient tổng hợp"]
    F --> G["Cập nhật các model copies"]
~~~

### 3.2. Đặc điểm

- Mỗi GPU chứa toàn bộ mô hình.
- Dữ liệu được chia theo sample hoặc batch.
- Các GPU thực hiện forward/backward song song.
- Gradient cần được đồng bộ.
- Các bản sao tham số phải giữ nhất quán sau mỗi optimizer step trong chế độ synchronous.

Data parallelism phù hợp khi mô hình vừa bộ nhớ một GPU nhưng dữ liệu hoặc thời gian huấn luyện quá lớn cho một GPU.

### 3.3. Synchronous và asynchronous updates

**Synchronous data parallelism** chờ các worker hoàn tất gradient của bước hiện tại rồi đồng bộ. Nó giúp các bản sao cùng cập nhật từ một trạng thái tham số nhất quán.

**Asynchronous training** cho phép worker gửi cập nhật mà không chờ tất cả worker. Cách này có thể giảm thời gian chờ nhưng tạo stale gradients: gradient được tính từ phiên bản tham số cũ. Nó làm thay đổi thuật toán tối ưu và có thể ảnh hưởng hội tụ.

PyTorch DistributedDataParallel (DDP) thường dùng synchronous gradient synchronization.

## 4. Gradient synchronization và All-Reduce

Trong DDP, mỗi process thường gắn với một GPU. Sau backward, gradient tương ứng của các process được tổng hợp bằng collective communication.

**All-Reduce** thực hiện phép reduction (ví dụ sum) trên các rank rồi phân phối kết quả đã reduction cho tất cả rank.

Với gradient:

\[
g=\frac{1}{P}\sum_{p=1}^{P}g_p.
\]

Các rank đều nhận được g và cập nhật cùng tham số.

### 4.1. Vì sao cần đồng bộ?

Nếu mỗi GPU tự cập nhật từ gradient riêng mà không đồng bộ, các bản sao mô hình sẽ đi theo những quỹ đạo khác nhau. Khi đó hệ thống không còn tương đương với một mô hình data-parallel đồng bộ tiêu chuẩn.

### 4.2. Reduce, All-Reduce và Broadcast

- **Reduce:** tổng hợp dữ liệu từ nhiều rank về một rank đích.
- **All-Reduce:** tổng hợp và đưa kết quả tới mọi rank.
- **Broadcast:** một rank gửi dữ liệu tới các rank khác.
- **All-Gather:** mỗi rank đóng góp tensor và mọi rank nhận các tensor đã ghép.
- **Reduce-Scatter:** reduction rồi chia các phần kết quả cho các rank.

Các primitive này là nền tảng cho DDP, tensor parallelism, FSDP và các chiến lược phân tán khác.

### 4.3. Ring All-Reduce

Một cách triển khai All-Reduce phổ biến là ring:
1. Chia tensor thành các chunk.
2. Reduce-Scatter qua các rank theo vòng.
3. All-Gather các chunk đã reduction.

Trong mô hình ring lý tưởng, lượng dữ liệu truyền mỗi rank tỷ lệ với:

\[
2\frac{P-1}{P}S,
\]

với S là kích thước tensor gradient. Thời gian còn phụ thuộc latency mỗi bước, băng thông liên kết, topology và implementation. Backend có thể chọn thuật toán khác tùy kích thước tensor và hệ thống.

### 4.4. Communication overhead

Nếu backward compute nhanh hơn thời gian truyền gradient, GPU có thể phải chờ communication. DDP thường overlap một phần gradient communication với backward computation bằng cách đồng bộ các gradient buckets khi chúng sẵn sàng.

Hiệu quả overlap phụ thuộc:
- Thứ tự layer trong backward.
- Kích thước gradient bucket.
- Network bandwidth và latency.
- GPU topology.
- Mức compute của mỗi batch.

## 5. Global batch size và gradient accumulation

Nếu mỗi GPU xử lý local batch có kích thước b, data parallel group có P GPU và accumulation qua A micro-steps, effective global batch size là:

\[
B_{\mathrm{global}}=b\times P\times A.
\]

Ví dụ: 8 GPU, mỗi GPU 16 mẫu, tích lũy 4 micro-steps:

\[
B_{\mathrm{global}}=16\times8\times4=512.
\]

Gradient accumulation giúp mô phỏng batch lớn hơn khi không đủ bộ nhớ để giữ toàn bộ batch cùng lúc.

### 5.1. Ảnh hưởng tới optimizer

Tăng global batch có thể làm thay đổi:
- Gradient noise.
- Số update trên mỗi epoch.
- Learning-rate schedule.
- Warmup.
- Generalization.
- Thời gian hội tụ theo số sample hoặc số update.

Không nên tăng batch size mà giữ mọi hyperparameter mặc định rồi kết luận distributed training làm chất lượng thay đổi. Cần điều chỉnh và báo rõ global batch.

### 5.2. Gradient accumulation với DDP

Trong PyTorch DDP, có thể dùng context no_sync cho các micro-steps chưa phải bước cuối để tránh all-reduce gradient mỗi micro-step. Ở micro-step cuối, DDP đồng bộ gradient rồi optimizer update.

Cần chia loss đúng theo số accumulation steps để gradient có scale tương đương batch lớn. Nếu mỗi micro-batch có kích thước khác nhau, phải cân nhắc trọng số theo số mẫu thực tế.

## 6. Model parallelism là gì?

Trong **model parallelism**, một mô hình được chia thành nhiều phần và đặt trên nhiều thiết bị. Mỗi GPU không nhất thiết chứa toàn bộ mô hình.

Mục tiêu thường là:
- Huấn luyện mô hình lớn hơn bộ nhớ một GPU.
- Chia phép tính hoặc tensor lớn qua nhiều GPU.
- Tăng tổng dung lượng bộ nhớ khả dụng cho mô hình.
- Khai thác tính song song bên trong layer hoặc giữa các layer.

Model parallelism có nhiều dạng. Hai dạng quan trọng:
- **Tensor parallelism:** chia tensor và phép tính bên trong một layer qua nhiều GPU.
- **Pipeline parallelism:** chia các layer thành các stage tuần tự đặt trên các GPU khác nhau.

### 6.1. Model parallelism không tự động tăng throughput

Nếu một phần mô hình phải chờ kết quả từ phần trước, communication và synchronization có thể tạo bottleneck. Chia mô hình chỉ giúp khi lợi ích về bộ nhớ hoặc song song tính toán lớn hơn chi phí truyền activation và điều phối.

### 6.2. Activation communication

Khi một phần mô hình nằm trên GPU A và phần tiếp theo ở GPU B, output activation cần được chuyển từ A sang B. Trong backward, gradient của activation đi ngược từ B về A.

Do đó, model parallelism có communication pattern khác data parallelism:
- Data parallel thường truyền gradients/parameters.
- Model parallel thường truyền activations và activation gradients giữa các partition, ngoài các collective cần cho tensor parallelism.

## 7. Tensor parallelism

Tensor parallelism chia các phép toán trong một layer giữa nhiều GPU. Ví dụ, một linear layer:

\[
Y=XW
\]

có thể chia ma trận trọng số W theo chiều output hoặc input.

### 7.1. Column parallel

Chia W theo cột:

\[
W=[W_1\;W_2\;\cdots\;W_P].
\]

Mỗi GPU tính một phần output:

\[
Y_p=XW_p.
\]

Các phần output có thể được ghép lại. Cách này chia output features và tính toán tương ứng.

### 7.2. Row parallel

Chia W theo hàng và chia input tương ứng. Mỗi GPU tính một partial output, sau đó các partial outputs được cộng/reduce để tạo output đầy đủ.

### 7.3. Communication pattern

Tensor parallelism thường cần collective communication bên trong mỗi layer hoặc giữa các phép toán. Vì vậy, latency và bandwidth của liên kết GPU có ảnh hưởng lớn.

Nó thường hiệu quả hơn trên GPU trong cùng node có liên kết tốc độ cao. Dùng tensor parallel qua mạng liên node chậm có thể làm communication chiếm phần lớn thời gian.

### 7.4. Khi nào phù hợp?

- Layer có ma trận rất lớn.
- Hidden dimension lớn.
- Một layer không vừa bộ nhớ một GPU.
- Có interconnect băng thông cao.
- Framework hỗ trợ partition và collective phù hợp.

Tensor parallelism thường được kết hợp với data parallelism hoặc pipeline parallelism để huấn luyện mô hình lớn.

## 8. Pipeline parallelism

Trong **pipeline parallelism**, mô hình được chia theo chiều sâu thành các stage tuần tự. Mỗi stage được đặt trên một GPU hoặc một nhóm GPU.

Ví dụ:
- GPU 0: embedding và các block đầu.
- GPU 1: các block tiếp theo.
- GPU 2: các block sâu hơn.
- GPU 3: output head.

Activation được truyền từ stage trước sang stage sau trong forward. Gradient của activation truyền ngược lại trong backward.

### 8.1. Sơ đồ pipeline

~~~mermaid
flowchart LR
    A["Input micro-batch"] --> B["Stage 0 / GPU 0"]
    B -->|Activations| C["Stage 1 / GPU 1"]
    C -->|Activations| D["Stage 2 / GPU 2"]
    D -->|Activations| E["Stage 3 / GPU 3"]
    E --> F["Loss"]
    F -. "Backward gradients" .-> D
    D -. "Backward gradients" .-> C
    C -. "Backward gradients" .-> B
~~~

### 8.2. Micro-batches

Thay vì đưa cả batch lớn qua pipeline một lần, chia batch thành nhiều micro-batches. Khi micro-batch đầu đã rời stage 0 và đi tới stage 1, stage 0 có thể bắt đầu micro-batch tiếp theo.

Nhờ vậy, nhiều stage có thể hoạt động đồng thời thay vì mỗi stage chờ toàn bộ batch.

### 8.3. Pipeline bubble

Ở đầu pipeline, các stage phía sau chưa có dữ liệu nên chưa làm việc. Ở cuối pipeline, các stage phía trước có thể phải chờ backward hoặc micro-batch cuối. Khoảng thời gian thiết bị rảnh này gọi là pipeline bubble.

Với pipeline P stages và M micro-batches, trong một lịch đơn giản lý tưởng, utilization có thể xấp xỉ:

\[
U\approx\frac{M}{M+P-1}.
\]

Đây là mô hình minh họa cho lịch pipeline đơn giản; utilization thực tế phụ thuộc schedule, thời gian stage, communication và memory constraints. Tăng số micro-batches thường giảm bubble tương đối nhưng làm tăng overhead điều phối và có thể tăng số activation cần giữ.

### 8.4. Pipeline schedule

Một số lịch phổ biến:
- **GPipe:** chạy forward qua các micro-batches rồi thực hiện backward; dễ hiểu nhưng có thể cần giữ nhiều activations cho đến backward.
- **1F1B (one-forward-one-backward):** sau giai đoạn warm-up, xen kẽ forward và backward của micro-batches để giảm activation memory.
- Các interleaved schedules: một rank có thể sở hữu nhiều virtual stages để cải thiện cân bằng hoặc utilization trong một số cấu hình.

Không có schedule tốt nhất cho mọi mô hình. Cần cân bằng bubble, activation memory, số micro-batches và communication.

### 8.5. Stage balance

Nếu stage 0 mất 10 ms, stage 1 mất 20 ms, stage 2 mất 8 ms, stage 1 trở thành bottleneck. Các stage khác có thể phải chờ.

Phân chia đều số layer không đảm bảo thời gian đều vì:
- Layer có compute khác nhau.
- Sequence length và tensor shape khác nhau.
- Embedding/output layers có chi phí riêng.
- Communication giữa stage khác nhau.
- Một stage có activation memory lớn hơn.

Cần profile theo thời gian thực thi và bộ nhớ, không chỉ đếm layer.

## 9. Phân biệt ba chiến lược

| Tiêu chí | Data parallelism | Model parallelism | Pipeline parallelism |
|---|---|---|---|
| Chia cái gì? | Dữ liệu/batch | Tham số và phép tính mô hình | Các đoạn/layer thành stage |
| Model trên mỗi GPU | Thường bản sao đầy đủ | Một phần mô hình hoặc một phần tensor | Một hoặc nhiều stage |
| Dữ liệu mỗi GPU | Khác nhau | Có thể là cùng micro-batch qua các phần model | Micro-batches đi lần lượt qua stage |
| Communication chính | Gradient synchronization | Activation/partial result và collective | Activation giữa stage và backward gradients |
| Mục tiêu thường gặp | Tăng throughput | Vượt giới hạn bộ nhớ/layer compute | Chạy mô hình sâu/lớn qua nhiều thiết bị |
| Bottleneck thường gặp | All-Reduce, input pipeline | Collective, activation transfer | Pipeline bubble, stage imbalance |
| Cấu trúc | Data shards + replicated model | Model partitions | Sequential model stages |

**Điểm cần nhớ:** pipeline parallelism không phải một khái niệm hoàn toàn tách biệt với model parallelism. Nó là cách chia mô hình theo stage; tensor parallelism là cách chia tensor/phép toán trong layer.

## 10. Ví dụ trực quan với 4 GPU

Giả sử có mô hình gồm 24 Transformer blocks và 4 GPU.

### 10.1. Data parallelism

- GPU 0: toàn bộ 24 blocks, batch shard 0.
- GPU 1: toàn bộ 24 blocks, batch shard 1.
- GPU 2: toàn bộ 24 blocks, batch shard 2.
- GPU 3: toàn bộ 24 blocks, batch shard 3.

Mỗi GPU giữ bản sao tham số. Gradient được đồng bộ.

### 10.2. Pipeline parallelism

- GPU 0: blocks 1–6.
- GPU 1: blocks 7–12.
- GPU 2: blocks 13–18.
- GPU 3: blocks 19–24 và output head.

Một micro-batch đi qua bốn GPU theo thứ tự. Nhiều micro-batches được xếp chồng để các stage chạy đồng thời.

### 10.3. Tensor parallelism

Mỗi block được chia các phép toán nội bộ trên 4 GPU. Các GPU cùng tham gia tính một layer, trao đổi partial outputs qua collectives.

### 10.4. Hybrid parallelism

Có thể dùng:
- Pipeline parallel giữa nhóm GPU.
- Tensor parallel bên trong từng pipeline stage.
- Data parallel giữa các bản sao của toàn bộ model-parallel group.

Đây là cách tổ chức thường được gọi là 3D parallelism khi kết hợp data, tensor và pipeline parallelism.

## 11. Hybrid và 3D parallelism

Một mô hình rất lớn có thể cần nhiều trục song song cùng lúc.

Gọi:
- \(D\): data parallel degree.
- \(T\): tensor parallel degree.
- \(P\): pipeline parallel degree.

Tổng số GPU theo cấu hình đơn giản:

\[
N_{\mathrm{GPU}}=D\times T\times P.
\]

Ví dụ \(D=2,T=4,P=4\) cần 32 GPU.

### 11.1. Nhóm process

Các rank được tổ chức thành process groups:
- Tensor-parallel group: cùng xử lý layer.
- Pipeline-parallel group: truyền activation giữa stage.
- Data-parallel group: đồng bộ gradient giữa các replica tương ứng.

Một rank có thể tham gia nhiều process groups. Topology phải được ánh xạ lên phần cứng để giảm communication qua liên kết chậm.

### 11.2. Thứ tự bố trí trên topology

Thông thường nên đặt các GPU giao tiếp dày đặc trong cùng node hoặc cùng high-bandwidth fabric. Ví dụ tensor-parallel collectives thường nhạy với latency/bandwidth nên cần topology tốt.

Pipeline communication chủ yếu giữa các stage; data-parallel all-reduce có thể đi qua nhiều node. Nhưng quyết định cuối cùng phụ thuộc network topology, model architecture và framework.

### 11.3. Global batch trong hybrid parallelism

Data parallel degree là số bản sao model-parallel group. Vì vậy, effective global batch thường là:

\[
B_{\mathrm{global}}=b\times D\times A,
\]

với b là micro-batch trên mỗi data-parallel replica và A là gradient accumulation steps. Không nhân thêm T hoặc P như thể mỗi tensor/pipeline rank là một bản sao dữ liệu độc lập.

## 12. DDP, DataParallel, FSDP và ZeRO

Tên API/framework có thể làm người học nhầm với khái niệm song song ở cấp thuật toán.

### 12.1. torch.nn.DataParallel

DataParallel là cách triển khai data parallelism trong một process:
- Scatter batch tới nhiều GPU.
- Replicate module.
- Gather outputs.
- Tính backward và tổng hợp gradient.

Cách này dễ bắt đầu nhưng có overhead do scatter/gather và single-process coordination. Với multi-GPU training hiện đại, DistributedDataParallel thường được khuyến nghị hơn.

### 12.2. DistributedDataParallel (DDP)

DDP thường dùng một process cho mỗi GPU:
- Mỗi process giữ model replica.
- Mỗi process đọc local data shard.
- Gradient được đồng bộ qua process group.
- Mỗi process thực hiện optimizer update giống nhau.

DDP phù hợp khi model vừa bộ nhớ một GPU.

### 12.3. Fully Sharded Data Parallel (FSDP)

FSDP chia/shard model states giữa các rank, gồm tham số, gradient và optimizer states theo cấu hình. Khi cần tính toán một module, các tham số liên quan được all-gather; sau tính toán có thể reshard.

FSDP giúp giảm bộ nhớ phải giữ thường trực trên mỗi GPU. Đây thường được gọi là sharded data parallelism. Nó không giống pipeline parallelism: FSDP không nhất thiết chia các layer thành stage cố định đặt trên từng GPU để chuyển activations tuần tự.

### 12.4. ZeRO

ZeRO (Zero Redundancy Optimizer) giảm sự lặp lại của trạng thái huấn luyện:
- Stage 1: shard optimizer states.
- Stage 2: shard optimizer states và gradients.
- Stage 3: shard optimizer states, gradients và parameters.

ZeRO có thể giảm memory footprint mạnh, nhưng có communication và quản lý parameter gathering tương ứng. Tên stage và cách triển khai cụ thể phụ thuộc framework.

### 12.5. So sánh nhanh

| Công nghệ | Cách tổ chức chính | Khi cân nhắc |
|---|---|---|
| DataParallel | Data parallel trong một process | Prototype đơn giản, legacy/small setup |
| DDP | Replicated model, distributed processes, gradient sync | Model vừa một GPU, muốn scale throughput |
| FSDP | Shard model states qua ranks | Model state không vừa mỗi GPU |
| ZeRO | Shard optimizer/gradient/parameter states | Giảm redundancy và memory |
| Tensor parallel | Chia tensor/layer compute | Layer quá lớn hoặc cần tăng compute song song |
| Pipeline parallel | Chia layer thành stages | Model sâu/lớn, muốn phân bố theo stage |

FSDP/ZeRO, tensor parallel và pipeline parallel có thể kết hợp tùy framework và topology.

## 13. Chọn chiến lược theo giới hạn thực tế

### 13.1. Model vừa một GPU, dữ liệu lớn

Bắt đầu với DDP:
- Dễ tổ chức.
- Có gradient synchronization chuẩn.
- Tăng throughput bằng nhiều GPU.
- Giữ mô hình đầy đủ trên mỗi GPU.

Nếu input pipeline hoặc communication bottleneck, tăng GPU có thể không cải thiện tốc độ.

### 13.2. Model state không vừa một GPU

Cân nhắc:
- FSDP hoặc ZeRO để shard parameters/gradients/optimizer states.
- Tensor parallel nếu layer lớn.
- Pipeline parallel nếu model sâu và có thể chia stage.
- Kết hợp nhiều cách khi cần.

Cần xác định phần bộ nhớ lớn nhất là parameters, optimizer states, gradients hay activations. Mỗi kỹ thuật giải quyết nút thắt khác nhau.

### 13.3. Activation memory quá lớn

Nếu model weights vừa GPU nhưng activations quá lớn, có thể:
- Giảm micro-batch.
- Gradient checkpointing/recomputation.
- Activation offloading.
- Sequence/context parallelism nếu kiến trúc hỗ trợ.
- Pipeline parallelism.
- Mixed precision.

FSDP sharding parameters không tự động loại bỏ mọi activation memory bottleneck.

### 13.4. Network chậm

Nếu nhiều collective communication, tăng số GPU có thể làm training chậm hơn. Cân nhắc:
- Giảm communication frequency.
- Dùng gradient accumulation.
- Tối ưu bucket size.
- Đặt process groups theo topology.
- Giảm tensor-parallel degree qua liên node.
- Chọn chiến lược có compute/communication ratio tốt hơn.

## 14. Hiệu năng: speedup và scaling efficiency

Gọi:
- \(T_1\): thời gian huấn luyện trên một GPU.
- \(T_P\): thời gian trên P GPU.

Speedup:

\[
S(P)=\frac{T_1}{T_P}.
\]

Scaling efficiency:

\[
E(P)=\frac{S(P)}{P}.
\]

Nếu 4 GPU giúp tăng tốc 3 lần:

\[
E(4)=\frac{3}{4}=75\%.
\]

### 14.1. Strong scaling

Giữ tổng workload cố định và tăng số GPU. Mục tiêu là giảm wall-clock time. Khi workload mỗi GPU nhỏ đi, communication và synchronization chiếm tỷ lệ lớn hơn nên efficiency có thể giảm.

### 14.2. Weak scaling

Tăng workload tỷ lệ với số GPU để mỗi GPU giữ lượng công việc gần như cố định. Mục tiêu là tăng tổng throughput mà thời gian mỗi bước không tăng quá nhiều.

### 14.3. Throughput

Có thể đo:
- Samples/second.
- Tokens/second.
- Frames/second.
- Graphs/second.
- Steps/second.

Cần nêu global batch, sequence length, precision và cách đo. Throughput cao không đồng nghĩa time-to-quality thấp nếu số update hoặc hội tụ thay đổi.

### 14.4. Time-to-quality

Một hệ thống có thể đạt throughput cao nhưng cần nhiều steps hơn để đạt metric mục tiêu. Đo thời gian đạt validation target thường có ý nghĩa thực tế hơn chỉ đo samples/second.

## 15. Communication và compute bottlenecks

### 15.1. Compute-bound

GPU bận thực hiện phép tính; communication tương đối nhỏ. Tăng batch hoặc tối ưu kernels có thể giúp.

### 15.2. Communication-bound

GPU thường chờ All-Reduce, All-Gather hoặc truyền activations. Tăng số GPU có thể làm chậm hơn.

### 15.3. Input-bound

DataLoader, storage hoặc preprocessing không cung cấp dữ liệu đủ nhanh. GPU utilization thấp dù distributed communication tốt.

### 15.4. Stragglers

Một rank chậm hơn có thể khiến các rank khác chờ collective. Nguyên nhân:
- Khác phần cứng.
- Batch có độ dài/độ phức tạp khác nhau.
- CPU contention.
- Data loading không đều.
- Network congestion.
- Thermal throttling.

### 15.5. Profile theo từng pha

Đo riêng:
- Data loading.
- Forward.
- Backward.
- Gradient synchronization.
- Optimizer step.
- Checkpointing.
- Validation.

Nếu chỉ đo tổng epoch, khó xác định nút thắt.

## 16. Đồng bộ dữ liệu và DistributedSampler

Trong data parallelism, mỗi rank phải xử lý phần dữ liệu phù hợp và tránh mọi rank lặp cùng một batch ngoài chủ đích.

PyTorch thường dùng DistributedSampler:
- Chia indices theo rank.
- Hỗ trợ shuffle.
- Có thể drop hoặc pad để số samples giữa ranks bằng nhau.

### 16.1. set_epoch

Khi shuffle theo epoch, gọi sampler.set_epoch(epoch) để mỗi epoch có thứ tự phân phối khác nhau nhưng nhất quán giữa ranks theo seed/schedule.

Nếu quên gọi, thứ tự shuffle có thể lặp lại qua các epoch.

### 16.2. drop_last

Có hai cấp cần phân biệt:
- DistributedSampler(drop_last=...): xử lý số index không chia đều cho world size.
- DataLoader(drop_last=...): xử lý batch cuối không đủ local batch size.

Nếu rank có số batch khác nhau, một số collective có thể bị treo do các rank không gọi cùng số lần. Cần thiết kế sampler và DataLoader để số training steps đồng nhất, hoặc dùng cơ chế xử lý uneven inputs phù hợp.

### 16.3. Weighted loss với local batch không đều

DDP thường average gradients giữa ranks. Nếu local batch sizes khác nhau nhưng mỗi rank dùng mean loss riêng, trung bình gradient theo rank không tương đương mean loss trên toàn bộ samples.

Cần:
- Đảm bảo local batch sizes bằng nhau; hoặc
- Scale loss/gradient theo số sample thực tế; hoặc
- Dùng cơ chế reduction phù hợp.

Đây là chi tiết quan trọng khi xử lý batch cuối hoặc dữ liệu không chia đều.

## 17. Optimizer, scheduler và BatchNorm trong distributed training

### 17.1. Optimizer state

Với DDP, mỗi rank thường giữ optimizer state cho bản sao tham số của mình. Vì gradient đồng bộ và mọi rank chạy cùng optimizer step, các bản sao giữ trạng thái giống nhau nếu initialization và execution nhất quán.

Với FSDP/ZeRO, optimizer states có thể được shard nên checkpoint và restore cần đúng API/state-dict mode.

### 17.2. Learning-rate schedule

Nếu tăng global batch, số optimizer updates trên một epoch giảm. Cần xác định scheduler theo:
- Epoch.
- Optimizer steps.
- Samples/tokens đã thấy.
- Wall-clock hoặc validation metric.

Warmup và learning rate scaling cần điều chỉnh theo bài toán. Quy tắc linear scaling không phải bảo đảm phổ quát.

### 17.3. BatchNorm

Trong DDP, BatchNorm mặc định tính statistics theo local batch trên từng rank. Nếu local batch nhỏ, statistics có thể khác nhau. SyncBatchNorm có thể đồng bộ statistics giữa process group phù hợp nhưng tăng communication.

LayerNorm thường ít phụ thuộc batch dimension và phổ biến trong Transformer.

### 17.4. Randomness

Cần quản lý:
- Global seed.
- Rank-specific seed.
- Data sampler seed.
- Augmentation RNG.
- Dropout RNG.
- Worker seed.

Các rank nên có dữ liệu/augmentation khác nhau nhưng vẫn tái lập theo cấu hình đã lưu. Không đặt mọi random stream giống hệt nhau nếu điều đó khiến các rank vô tình tạo cùng sample/augmentation.

## 18. Mixed precision và numerical stability

Distributed training thường kết hợp:
- FP32.
- FP16.
- BF16.
- Gradient scaling khi cần.

Mixed precision giảm memory và tăng throughput trên phần cứng hỗ trợ. Tuy nhiên:
- FP16 có dynamic range hẹp hơn BF16.
- Gradient overflow/underflow có thể xảy ra.
- Reduction và optimizer states có thể dùng precision khác.
- Kết quả có thể khác một chút do thứ tự phép cộng và rounding.

Cần theo dõi loss scale, NaN/Inf, gradient norm và validation metrics. Không kết luận distributed implementation sai chỉ vì sai số floating-point nhỏ, nhưng phải điều tra khi divergence hoặc metric degradation vượt tolerance.

## 19. PyTorch DDP: baseline một process mỗi GPU

Ví dụ dưới đây minh họa cấu trúc training script chạy bằng torchrun. Dataset và model được giả định đã định nghĩa phù hợp với bài toán.

~~~python
import os
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP
from torch.utils.data import DataLoader, DistributedSampler

def main(train_dataset, build_model, epochs=10, batch_size=32):
    use_cuda = torch.cuda.is_available()
    local_rank = int(os.environ.get("LOCAL_RANK", "0"))
    world_size = int(os.environ.get("WORLD_SIZE", "1"))
    rank = int(os.environ.get("RANK", "0"))

    if use_cuda:
        torch.cuda.set_device(local_rank)
        device = torch.device("cuda", local_rank)
        backend = "nccl"
    else:
        device = torch.device("cpu")
        backend = "gloo"

    dist.init_process_group(backend=backend)

    try:
        model = build_model().to(device)

        if use_cuda:
            model = DDP(
                model,
                device_ids=[local_rank],
                output_device=local_rank,
            )
        else:
            model = DDP(model)

        sampler = DistributedSampler(
            train_dataset,
            num_replicas=world_size,
            rank=rank,
            shuffle=True,
            drop_last=True,
        )

        loader = DataLoader(
            train_dataset,
            batch_size=batch_size,
            sampler=sampler,
            num_workers=4,
            pin_memory=use_cuda,
            drop_last=True,
        )

        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=1e-4,
            weight_decay=1e-2,
        )

        for epoch in range(epochs):
            sampler.set_epoch(epoch)
            model.train()

            for inputs, targets in loader:
                inputs = inputs.to(device, non_blocking=use_cuda)
                targets = targets.to(device, non_blocking=use_cuda)

                optimizer.zero_grad(set_to_none=True)
                predictions = model(inputs)
                loss = torch.nn.functional.cross_entropy(
                    predictions, targets
                )
                loss.backward()
                optimizer.step()

            if rank == 0:
                checkpoint = {
                    "epoch": epoch,
                    "model": model.module.state_dict(),
                    "optimizer": optimizer.state_dict(),
                }
                torch.save(checkpoint, "checkpoint.pt")

    finally:
        dist.destroy_process_group()
~~~

Đây là baseline tối giản. Trong dự án thực tế cần bổ sung validation, scheduler, logging, checkpoint atomicity, resume, mixed precision và xử lý lỗi. Với dataset nhỏ hơn world size hoặc sampler drop_last khiến không còn batch, cần xử lý trước khi khởi chạy.

### 19.1. Chạy bằng torchrun

Ví dụ một máy có 4 GPU:

~~~bash
torchrun --standalone --nproc_per_node=4 train_ddp.py
~~~

Ví dụ nhiều máy cần khai báo node count, node rank, rendezvous endpoint và port phù hợp với cụm. Các biến môi trường và cấu hình mạng phải nhất quán trên mọi node.

### 19.2. Vì sao chỉ rank 0 lưu checkpoint?

Trong DDP, các model replicas được đồng bộ. Nếu mọi rank cùng ghi một file, chúng có thể ghi đè hoặc gây race condition. Thông thường rank 0 chịu trách nhiệm ghi checkpoint/logging dùng chung.

Với FSDP/ZeRO hoặc sharded checkpoint, việc lưu có thể cần tất cả ranks tham gia tạo state dict; không áp dụng máy móc quy tắc rank 0 cho mọi framework.

## 20. Gradient accumulation và no_sync trong DDP

Khi batch không vừa GPU, chia thành A micro-batches. Chỉ đồng bộ gradient ở micro-batch cuối.

~~~python
from contextlib import nullcontext

accumulation_steps = 4

for step, batch in enumerate(loader):
    is_last_microbatch = (
        (step + 1) % accumulation_steps == 0
    )

    sync_context = (
        nullcontext()
        if is_last_microbatch
        else model.no_sync()
    )

    with sync_context:
        inputs, targets = batch
        inputs = inputs.to(device)
        targets = targets.to(device)

        logits = model(inputs)
        loss = torch.nn.functional.cross_entropy(
            logits, targets
        )
        loss = loss / accumulation_steps
        loss.backward()

    if is_last_microbatch:
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
~~~

Ví dụ giả định số micro-batches chia hết cho accumulation_steps và local batch sizes bằng nhau. Nếu cuối epoch còn micro-batch chưa đủ accumulation window, cần xử lý riêng và scale loss theo số micro-batches thực tế. Không được bỏ sót hoặc cập nhật gradient không đúng scale.

## 21. Pipeline parallelism: micro-batch schedule minh họa

Giả sử có 4 stages và 4 micro-batches. Lịch pipeline đơn giản có thể biểu diễn khái niệm như sau:

~~~text
Thời điểm    Stage 0    Stage 1    Stage 2    Stage 3
----------------------------------------------------
t0           F0         -          -          -
t1           F1         F0         -          -
t2           F2         F1         F0         -
t3           F3         F2         F1         F0
t4           -          F3         F2         F1
t5           B3         -          F3         F2
t6           B2         B3         -          F3
t7           B1         B2         B3         -
t8           B0         B1         B2         B3
----------------------------------------------------
F = forward, B = backward; bảng chỉ minh họa luồng,
không phải lịch tối ưu hay schedule chuẩn cho mọi framework.
~~~

Một pipeline thực tế phải quản lý:
- Thứ tự forward/backward.
- Activation lifetime.
- Gradient transfer.
- Micro-batch dependencies.
- Optimizer update boundary.
- Pipeline flush và weight version consistency.

### 21.1. GPipe và 1F1B

GPipe có thể tích lũy nhiều micro-batch forward trước khi backward, dẫn tới cần giữ activations của các micro-batches. 1F1B xen kẽ forward và backward sau warm-up, thường giảm activation memory.

Schedule cụ thể có thể khác theo framework, số stage, số micro-batch và virtual stages. Cần đọc API/version của framework triển khai thay vì giả định mọi schedule có cùng semantics.

### 21.2. Gradient consistency

Nếu pipeline schedule cập nhật weights giữa các micro-batches không đúng cách, một batch có thể được forward bằng các phiên bản weights khác nhau. Pipeline training cần bảo đảm semantics update nhất quán theo schedule được chọn.

## 22. Checkpointing, restart và fault tolerance

Distributed job có thể chạy nhiều giờ hoặc nhiều ngày. Một lỗi node hoặc network có thể làm mất nhiều compute nếu không lưu trạng thái phù hợp.

Checkpoint có thể bao gồm:
- Model parameters.
- Optimizer state.
- Scheduler state.
- AMP GradScaler.
- Epoch/step.
- RNG states.
- Sampler/data position nếu cần resume chính xác.
- Configuration và software versions.

### 22.1. Atomic checkpoint

Ghi ra file tạm rồi rename khi hoàn tất để giảm nguy cơ checkpoint bị hỏng nếu process dừng giữa chừng. Với distributed/sharded checkpoints, dùng cơ chế checkpoint của framework.

### 22.2. Resume consistency

Khi resume, cần:
- Khôi phục đúng world size hoặc hỗ trợ thay đổi world size theo framework.
- Khôi phục optimizer/scheduler.
- Khôi phục RNG nếu yêu cầu reproducibility.
- Đảm bảo sampler bắt đầu đúng epoch/position.
- Kiểm tra model/optimizer state mapping.

Resume từ weights đơn thuần không tương đương tiếp tục cùng một training run nếu optimizer state bị mất.

### 22.3. Failure modes

- Một rank chết khiến collective bị treo hoặc job abort.
- Network timeout.
- Disk full khi checkpoint.
- Một node dùng model/config khác.
- CUDA OOM ở một rank.
- Rank 0 dừng trước khi ghi log/checkpoint.
- Data shard bị corrupt.

Cần timeout, error propagation, restart policy và log rank/host rõ ràng.

## 23. Những lỗi thường gặp khi huấn luyện phân tán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| GPU utilization thấp | DataLoader/input bottleneck | Profile data wait và storage |
| Tăng GPU nhưng chậm hơn | Communication overhead hoặc batch quá nhỏ | Profile All-Reduce, batch size |
| Job treo ở backward | Rank thiếu collective hoặc chết | Kiểm tra rank logs và process group |
| Loss khác nhau giữa ranks | Dữ liệu/seed/model state không đồng bộ | So sampler, initialization và optimizer |
| Mỗi epoch lặp cùng dữ liệu | Quên sampler.set_epoch | Log sample IDs theo epoch |
| Kết quả lệch khi batch cuối | Local batch sizes khác nhau | Kiểm tra sampler/drop_last và loss scaling |
| OOM ở một rank | Batch/sequence/graph size không đều | Log peak memory từng rank |
| Checkpoint bị ghi đè | Mọi rank cùng ghi file | Chỉ định writer hoặc sharded checkpoint API |
| Pipeline GPU rảnh nhiều | Bubble hoặc stage imbalance | Profile từng stage/micro-batch |
| Tensor parallel chậm qua node | Collective latency/bandwidth | Đo topology và network |
| BatchNorm không ổn định | Local batch quá nhỏ | SyncBatchNorm hoặc normalization khác |
| Resume không tái lập | Thiếu optimizer/RNG/sampler state | Kiểm tra checkpoint contents |

## 24. Thiết kế benchmark distributed training

Một benchmark có ý nghĩa cần cố định:
- Model architecture và parameter count.
- Dataset/version.
- Global batch size.
- Precision.
- Optimizer và schedule.
- Số sample/token đã xử lý.
- Hardware và topology.
- Warm-up steps.
- Số lần lặp và cách tổng hợp.

### 24.1. Đo throughput và latency

Báo:
- Step time.
- Samples/tokens per second.
- Epoch time.
- Time-to-target metric.
- Data loading time.
- Communication time.
- Peak GPU memory.

Không đo ngay vài bước đầu khi CUDA compilation, cache warm-up hoặc autotuning chưa ổn định.

### 24.2. Strong scaling benchmark

Giữ global workload cố định, tăng số GPU và đo:
- Speedup.
- Scaling efficiency.
- Step time.
- Communication share.

Nếu tăng GPU nhưng mỗi GPU có local batch quá nhỏ, communication có thể chiếm tỷ trọng lớn.

### 24.3. Weak scaling benchmark

Tăng batch toàn cục theo số GPU để giữ local batch gần cố định. Đo throughput tổng và step time.

Cần báo global batch thay đổi vì chất lượng hội tụ có thể thay đổi theo batch.

### 24.4. Time-to-quality

Đánh giá thời gian đạt cùng validation target. Nếu một chiến lược chạy nhanh hơn mỗi step nhưng cần nhiều step hơn, throughput không phản ánh lợi ích cuối cùng.

## 25. Quy trình chọn chiến lược

Có thể dùng các câu hỏi sau:

1. Mô hình và trạng thái optimizer có vừa một GPU không?
   - Có: bắt đầu thử DDP nếu muốn tăng throughput.
   - Không: xem FSDP/ZeRO, tensor parallel hoặc pipeline parallel.

2. Bottleneck là model states hay activations?
   - Model states: FSDP/ZeRO hoặc model parallel.
   - Activations: giảm micro-batch, checkpointing, sequence/pipeline parallelism.

3. Layer riêng lẻ có quá lớn không?
   - Có: cân nhắc tensor parallel.
   - Không nhưng mô hình sâu/lớn: cân nhắc pipeline parallel.

4. Network topology có hỗ trợ collective nhanh không?
   - Nếu không, giảm các giao tiếp thường xuyên qua liên node hoặc thay cách bố trí.

5. Có thể kết hợp nhiều trục không?
   - Có: hybrid data + tensor + pipeline parallelism.

### 25.1. Gợi ý theo workload

| Workload | Chiến lược thường cân nhắc |
|---|---|
| CNN vừa, dataset lớn | DDP |
| Transformer vừa một GPU | DDP |
| Transformer rất lớn, nhiều layer | FSDP/ZeRO + pipeline |
| Transformer với hidden size rất lớn | Tensor parallel, có thể kết hợp pipeline |
| Sequence dài, activation lớn | Checkpointing, sequence/context parallelism và/hoặc pipeline |
| GNN graph lớn | DDP với graph/neighbor sampling; sharding/partition graph khi cần |
| Nhiều tác vụ độc lập | Data parallel hoặc job-level parallelism |

Đây là gợi ý ban đầu. Quyết định cuối cần dựa trên profile memory, compute, communication và khả năng hỗ trợ của framework.

## 26. Bài tập tự kiểm tra

### Bài 1 — Nhận diện chiến lược

Một mô hình có 12 Transformer blocks. Nhóm có 4 GPU.

- Cấu hình A: mỗi GPU giữ đủ 12 blocks nhưng xử lý một batch shard khác nhau.
- Cấu hình B: GPU 0 giữ blocks 1–3, GPU 1 giữ blocks 4–6, GPU 2 giữ blocks 7–9, GPU 3 giữ blocks 10–12.
- Cấu hình C: mỗi Transformer block được chia ma trận attention/MLP qua cả 4 GPU.

Hãy xác định chiến lược của từng cấu hình và giải thích dữ liệu/activation di chuyển như thế nào.

### Bài 2 — Global batch

Có 8 GPU, local batch size 12 và gradient accumulation 3 steps.

1. Tính effective global batch size.
2. Nếu tăng GPU lên 16 và giữ local batch/accumulation, global batch thay đổi thế nào?
3. Vì sao không thể giả định chất lượng mô hình giữ nguyên khi global batch tăng?

### Bài 3 — DDP synchronization

Ba rank có local mean gradients lần lượt là \(g_1=2\), \(g_2=4\), \(g_3=6\) cho cùng một tham số.

1. Gradient trung bình sau All-Reduce là bao nhiêu nếu local batch sizes bằng nhau?
2. Nếu rank 0 có 8 mẫu, rank 1 có 8 mẫu, rank 2 có 4 mẫu và mỗi rank vẫn dùng mean loss, trung bình theo rank có còn bằng mean gradient trên toàn bộ 20 mẫu không?
3. Nêu hai cách tránh sai lệch do local batch size không đều.

### Bài 4 — Pipeline bubble

Một pipeline có 4 stages và 4 micro-batches. Dùng công thức utilization minh họa:

\[
U\approx\frac{M}{M+P-1}.
\]

1. Tính utilization lý tưởng xấp xỉ.
2. Nếu tăng lên 12 micro-batches, utilization thay đổi thế nào?
3. Vì sao tăng micro-batches không miễn phí?

### Bài 5 — Chọn tensor hay pipeline parallelism

Một mô hình có một số layer với hidden dimension rất lớn, đồng thời tổng số layer cũng nhiều.

1. Tensor parallelism giải quyết phần nào?
2. Pipeline parallelism giải quyết phần nào?
3. Đề xuất một cấu hình hybrid và nêu communication bottleneck cần kiểm tra.

### Bài 6 — FSDP/ZeRO

Mô hình vừa bộ nhớ một GPU về activations nhưng không vừa khi tính cả parameters, gradients và optimizer states.

1. Vì sao DDP có thể không chạy được?
2. FSDP/ZeRO sharding giúp gì?
3. Vì sao FSDP không đồng nghĩa với pipeline parallelism?

### Bài 7 — Debug DDP hang

Một job DDP có 4 ranks. Sau một số epoch, job treo ở backward. Log cho thấy rank 2 hết batch sớm hơn các rank khác.

1. Nêu nguyên nhân có thể.
2. Kiểm tra sampler và DataLoader như thế nào?
3. Vì sao các rank cần tham gia collective theo cùng thứ tự/số lần?

### Bài 8 — Thiết kế benchmark

Bạn cần so sánh DDP, FSDP và pipeline parallelism cho một Transformer lớn.

Hãy đề xuất protocol gồm:
- Cùng model/data/precision.
- Memory và batch size.
- Strong/weak scaling.
- Throughput và time-to-quality.
- Communication profiling.
- Checkpoint/resume.
- Validation quality.
- Nhiều lần chạy và cách báo variance.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** A là data parallelism: mỗi GPU giữ model replica và xử lý batch shard riêng, gradient được đồng bộ. B là pipeline parallelism: các layer được chia thành stage; activation đi tiến qua GPU và gradient đi ngược. C là tensor parallelism: các phép toán trong từng layer được chia qua GPU, cần collective để ghép/reduce partial results.

**Bài 2.** Effective global batch là \(8\times12\times3=288\). Với 16 GPU là \(16\times12\times3=576\). Global batch lớn làm thay đổi gradient noise, số update, learning-rate schedule và có thể ảnh hưởng generalization; cần điều chỉnh schedule và benchmark lại.

**Bài 3.** Với local batch bằng nhau, mean là \((2+4+6)/3=4\). Khi batch sizes 8, 8, 4, trung bình ba local means không bằng weighted mean theo 20 samples nói chung. Có thể bảo đảm local batch bằng nhau bằng sampler/drop_last, hoặc scale loss/gradient theo số sample thực tế trước reduction.

**Bài 4.** Với M=4, P=4: \(U\approx4/(4+3)=4/7\approx57,1\%\). Với M=12: \(U\approx12/(12+3)=80\%\). Tăng micro-batches có thể tăng activation scheduling/communication overhead, ảnh hưởng memory và latency, đồng thời đòi hỏi schedule phù hợp.

**Bài 5.** Tensor parallelism chia phép tính trong layer lớn; pipeline parallelism chia chiều sâu model thành stages. Có thể dùng tensor degree 4 trong mỗi stage và pipeline degree 4 giữa các nhóm GPU. Cần đo tensor collectives, activation transfers, stage imbalance và network topology.

**Bài 6.** DDP giữ model state replica trên mỗi GPU nên tổng memory có thể vượt giới hạn. FSDP/ZeRO shard optimizer states, gradients và có thể cả parameters. FSDP tập trung shard model states cho data-parallel computation; pipeline parallel chia layer thành stage tuần tự và truyền activations giữa stage.

**Bài 7.** Các rank không gọi collective cùng số lần hoặc thứ tự nên rank khác phải chờ. Kiểm tra DistributedSampler, drop_last ở sampler và DataLoader, dataset size, batch count mỗi rank và lỗi data loading. DDP collectives cần các rank tham gia tương ứng để hoàn tất reduction; lệch luồng có thể gây hang hoặc abort.

**Bài 8.** Giữ cùng model semantics, dataset, global batch hoặc báo rõ khác biệt, precision, optimizer và validation. Đo peak memory, samples/tokens per second, step time, communication, strong/weak scaling và time-to-quality. Kiểm tra checkpoint/resume, chất lượng validation và nhiều runs. Nếu batch size hoặc schedule khác, cần tách tác động đó khỏi tác động chiến lược phân tán.

## 27. Checklist trước khi chạy distributed training

- [ ] Đã xác định mục tiêu là throughput, model capacity hay cả hai.
- [ ] Đã đo memory của parameters, gradients, optimizer states và activations.
- [ ] Đã chọn data/model/pipeline parallelism theo bottleneck.
- [ ] Đã hiểu pipeline parallelism là một dạng model parallelism.
- [ ] Đã xác định world size, rank, local rank và process groups.
- [ ] Data shards không trùng ngoài chủ đích và có số steps tương thích.
- [ ] Đã gọi DistributedSampler.set_epoch mỗi epoch.
- [ ] Đã xử lý local batch size không đều và loss scaling.
- [ ] Global batch và gradient accumulation được tính đúng.
- [ ] Learning-rate schedule phù hợp với global batch/update count.
- [ ] Gradient synchronization và communication topology được kiểm tra.
- [ ] Tensor/pipeline stage partition có cân bằng compute và memory.
- [ ] Micro-batch count và pipeline schedule được chọn có lý do.
- [ ] BatchNorm/normalization policy phù hợp local batch.
- [ ] RNG và seed được quản lý theo rank.
- [ ] Mixed precision có kiểm tra NaN/Inf và gradient stability.
- [ ] Checkpoint gồm model, optimizer, scheduler và state cần resume.
- [ ] Chỉ rank phù hợp ghi checkpoint hoặc dùng sharded checkpoint API.
- [ ] Có test restart, failure handling và process-group cleanup.
- [ ] Đã đo throughput, scaling efficiency, peak memory và time-to-quality.
- [ ] Có validation để xác nhận chất lượng không suy giảm ngoài tolerance.
- [ ] Có log rank/host và profile data, compute, communication riêng.

## Kết luận

Data parallelism chia dữ liệu giữa các bản sao mô hình; mỗi GPU xử lý local batch rồi đồng bộ gradient để các bản sao cập nhật nhất quán. Model parallelism chia tham số hoặc phép tính của một mô hình qua nhiều thiết bị. Tensor parallelism chia phép toán bên trong layer, còn pipeline parallelism chia các layer thành stage tuần tự và dùng micro-batches để chồng lấp hoạt động. Vì vậy pipeline parallelism là một nhánh của model parallelism, không phải một họ hoàn toàn độc lập.

DDP là lựa chọn tự nhiên khi mô hình vừa một GPU và mục tiêu chính là tăng throughput. FSDP/ZeRO giảm bộ nhớ model states bằng sharding; tensor và pipeline parallelism giúp phân bố mô hình quá lớn hoặc phép tính quá nặng. Các chiến lược có thể kết hợp thành hybrid parallelism, nhưng hiệu quả phụ thuộc global batch, communication, topology, stage balance và activation memory.

Một thiết kế phân tán tốt cần được đánh giá bằng cả tốc độ lẫn chất lượng: step time, throughput, scaling efficiency, peak memory, communication overhead và time-to-quality. Đồng thời phải kiểm tra sampler, loss scaling, rank synchronization, checkpoint/restart và numerical stability. Chọn chiến lược dựa trên bottleneck đã đo được giúp hệ thống tận dụng GPU hiệu quả mà vẫn giữ quy trình huấn luyện đúng và có thể tái lập.
