# Chọn bộ thực thi cục bộ hoặc nền tảng phân tán

## 1. Mục tiêu và câu hỏi quyết định

Khi xây dựng một ứng dụng dataflow, bạn cần chọn nơi lập lịch và thực thi các node của graph. Hai hướng phổ biến là:

- **Bộ thực thi cục bộ (local executor):** các task được lập lịch trong một process/JVM, thường dùng executor, thread pool, CompletableFuture hoặc Reactive Streams.
- **Nền tảng dataflow phân tán (distributed platform):** graph được chia thành task/partition chạy trên nhiều process hoặc host, có runtime điều phối, truyền dữ liệu qua network và thường cung cấp state management, checkpoint hoặc recovery.

Local executor vẫn có thể chạy song song trên nhiều thread và dùng nhiều core. “Cục bộ” nói về phạm vi điều phối và thực thi trong process, không có nghĩa là chạy tuần tự hoặc chỉ có một thread. Distributed platform mở rộng phạm vi thực thi qua nhiều process/host; đổi lại, hệ thống phải xử lý serialization, network, partitioning, coordination, deployment và vận hành cluster.

Mục tiêu của bài là chọn mô hình phù hợp với workload, latency, throughput, state, failure semantics, khả năng phục hồi, chi phí và năng lực vận hành. Không có lựa chọn đúng cho mọi hệ thống; lựa chọn cần được kiểm chứng bằng benchmark và failure test.

```mermaid
flowchart TD
    A["Workload and requirements"] --> B{"Fits one process<br/>and one failure domain?"}
    B -->|Yes| C{"Need durable distributed state,<br/>replay or multi-host recovery?"}
    B -->|No| D["Evaluate distributed platform"]
    C -->|No| E["Local executor"]
    C -->|Yes| F["Hybrid or distributed runtime"]
    D --> G{"Network, partitioning,<br/>and operations budget available?"}
    G -->|Yes| H["Distributed platform"]
    G -->|No| I["Reduce scope, partition workload,<br/>or add durable queue first"]
    E --> J["Benchmark and failure test"]
    F --> J
    H --> J
    I --> J
```

## 2. Bối cảnh trong module DATAFLOW_PROGRAMMING

Module **DATAFLOW_PROGRAMMING** giúp bạn hiểu mô hình lập trình dataflow, nơi tác vụ thực thi theo luồng dữ liệu và quan hệ phụ thuộc được biểu diễn bằng đồ thị. Bạn học thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams.

Bài thuộc chương **Lựa chọn mô hình**. Nó kết nối các chủ đề graph execution, scheduling, state, failure/recovery và distributed execution thành một khung ra quyết định kiến trúc.

Sau bài học, bạn có thể:

- Phân biệt local executor với distributed dataflow runtime.
- Xác định giới hạn về process, host, failure domain và network.
- So sánh latency, throughput, scaling, state, recovery và operational complexity.
- Chọn mô hình theo yêu cầu SLO, RPO/RTO, ordering và delivery semantics.
- Đánh giá chi phí ẩn của network shuffle, serialization, coordination và state movement.
- Thiết kế local executor có bounded concurrency và backpressure.
- Nhận biết khi nào nên chuyển từ local sang distributed hoặc hybrid.
- Lập kế hoạch benchmark, rollout, migration và rollback.

## 3. Định nghĩa và phạm vi

### 3.1. Local executor

Local executor nhận task từ graph và thực thi trong một process. Một JVM có thể có nhiều executor riêng cho CPU-bound work, blocking I/O hoặc scheduler. Task thường trao đổi kết quả qua object reference, future, queue hoặc stream nội bộ.

Đặc điểm thường gặp:

- Không cần serialize object khi truyền giữa task cùng process.
- Scheduling và handoff có thể có overhead thấp.
- Shared memory giúp truy cập state nhanh nhưng đòi hỏi concurrency control.
- Process crash thường làm mất state chỉ nằm trong memory.
- Scale ngang cần thêm cơ chế partitioning, routing và phối hợp giữa process.

### 3.2. Distributed dataflow platform

Distributed platform điều phối task trên nhiều process hoặc host. Runtime thường cung cấp một số khả năng như graph deployment, partitioning, network transport, task scheduling, checkpoint, state backend, retry/restart và metrics. Mức độ hỗ trợ tùy nền tảng; phải kiểm tra contract cụ thể thay vì giả định mọi tính năng đều có.

Đặc điểm thường gặp:

- Có thể scale bằng cách thêm worker hoặc partition khi workload có thể chia.
- Network, serialization và remote coordination trở thành chi phí thực.
- Một worker fail không nhất thiết làm dừng toàn job nếu runtime hỗ trợ recovery.
- State cần được partition, persist hoặc tái tạo theo cơ chế của runtime.
- Vận hành phức tạp hơn: cluster, quota, deployment, version compatibility và observability.

### 3.3. Hybrid architecture

Hybrid kết hợp local execution và distributed infrastructure. Ví dụ: broker lưu dữ liệu bền vững; mỗi consumer process dùng local executor để xử lý các bước CPU/I/O song song; sink dùng idempotency để chịu replay. Một lựa chọn khác là distributed runtime chạy graph lớn nhưng mỗi worker vẫn có local thread pool cho operator.

Hybrid có thể giữ latency thấp ở phạm vi local trong khi dùng durable source và partitioning để scale. Nó cũng tạo thêm ranh giới cần quản lý: local queue, broker lag, retry, ordering và consistency.

## 4. Bắt đầu từ workload và SLO

Không chọn nền tảng trước khi mô tả workload. Hãy ghi:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Arrival rate | Trung bình, peak và burst event/s là bao nhiêu? |
| Payload | Kích thước trung bình, p95 và tối đa? |
| Compute | CPU-bound, I/O-bound hay hỗn hợp? |
| Parallelism | Có bao nhiêu key/partition độc lập? |
| State | Stateless, keyed state hay window/timer state? |
| Ordering | Cần global, per-key hay không cần ordering? |
| Latency | p95/p99 end-to-end mục tiêu? |
| Durability | Chấp nhận mất dữ liệu tới mức nào? |
| Recovery | RPO/RTO và replay window? |
| Availability | Có cần tiếp tục chạy khi một host/zone lỗi? |
| Growth | Tải dự kiến tăng theo tháng/quý? |
| Operations | Ai deploy, theo dõi và xử lý incident? |

### 4.1. Phân loại workload

- **Request/response ngắn:** một request tạo vài task, cần phản hồi nhanh; local executor thường phù hợp khi một process đáp ứng được capacity.
- **Background jobs:** task có thể chạy theo batch, retry từ durable queue; local worker hoặc hybrid thường là điểm bắt đầu tốt.
- **Continuous event stream:** dữ liệu liên tục, stateful, partitioned và cần replay; distributed runtime đáng cân nhắc khi yêu cầu vượt một process.
- **Large-scale batch:** tập dữ liệu lớn, scan/shuffle/aggregate; distributed engine có thể phù hợp nếu dữ liệu và phép tính phân vùng được.
- **Low-latency in-memory graph:** graph nhỏ, dữ liệu nằm cùng process; local executor thường tránh được network overhead.

### 4.2. SLO là điều kiện ràng buộc

Ví dụ:

- p99 completion latency không quá 300 ms;
- throughput sustained 5.000 event/s;
- không mất event đã được acknowledge;
- RPO gần 0 theo contract đã chọn;
- RTO dưới 5 phút;
- tiếp tục phục vụ khi một worker/host lỗi.

Các mục tiêu trên có thể xung đột. Local executor có thể đáp ứng latency tốt nhưng không tự bảo đảm phục hồi khi host mất. Distributed runtime có thể cải thiện recovery và scale nhưng thêm network hop, coordination và latency. SLO phải được kiểm tra đồng thời, không tối ưu một chỉ số riêng.

## 5. Ranh giới thực thi và failure domain

Đây là một trong những tiêu chí có sức nặng nhất.

### 5.1. Local process

Nếu mọi task ở trong một process:

- process crash có thể làm mất in-memory queue và state;
- lỗi JVM hoặc memory exhaustion có thể ảnh hưởng toàn graph;
- rolling restart cần drain hoặc replay từ nguồn bền vững;
- shared heap và GC có thể tác động đồng thời tới mọi operator.

Có thể giảm rủi ro bằng durable source, checkpoint ngoài process, idempotent sink và restart policy, nhưng các cơ chế này cần được xây dựng hoặc tích hợp riêng.

### 5.2. Nhiều process/host

Distributed runtime có thể cô lập task theo worker và phục hồi task/partition bị lỗi. Tuy nhiên:

- network partition có thể làm worker không liên lạc được coordinator;
- mất host có thể làm mất local state chưa persist;
- coordinator/control plane vẫn có thể là failure domain;
- recovery có thể cần restore state và replay dữ liệu;
- zone/region failure cần thiết kế riêng, không tự động được bảo vệ chỉ vì có nhiều worker.

### 5.3. Đặt câu hỏi đúng

Không chỉ hỏi “có bao nhiêu worker?”. Hãy hỏi:

- Mất một process thì những event nào bị ảnh hưởng?
- Mất một host hoặc zone thì graph có tiếp tục không?
- State nằm ở đâu và có thể restore ở worker khác không?
- Source có replay được từ offset/checkpoint không?
- Sink có idempotent hoặc transactional không?
- Ai điều phối recovery và có giới hạn retry nào?

## 6. Latency và communication cost

### 6.1. Local handoff

Trong cùng process, task có thể truyền object reference hoặc đặt item vào in-memory queue. Overhead chủ yếu là scheduling, synchronization, allocation và context switch.

### 6.2. Remote handoff

Khi task chuyển qua network, hệ thống có thể phải:

1. Serialize record hoặc batch.
2. Copy dữ liệu vào network buffer.
3. Gửi qua network và chờ receiver.
4. Deserialize ở worker đích.
5. Enqueue vào task/channel downstream.
6. Xử lý retry/timeout nếu transport lỗi.

Với payload lớn hoặc nhiều message nhỏ, chi phí này có thể đáng kể. Batching giúp giảm per-message overhead nhưng có thể tăng latency chờ đủ batch.

### 6.3. End-to-end latency

Có thể phân rã gần đúng:

\[
T_{e2e}=T_{queue}+T_{compute}+T_{network}+T_{state}+T_{sink}
\]

Đây là mô hình khái niệm; một số pha có thể overlap. Phải đo bằng trace/histogram thay vì cộng các percentile riêng lẻ.

### 6.4. Khi local không còn nhanh

Local executor có thể bị chậm do shared lock, GC pause, executor queue, blocking I/O hoặc contention. Distributed không tự động nhanh hơn; nếu workload nhỏ và communication chiếm tỷ lệ lớn, remote scheduling có thể làm latency tăng.

## 7. Throughput, scaling và partitionability

### 7.1. Scale-up

Local executor có thể tận dụng thêm core, memory và I/O bandwidth trên cùng host. Scale-up đơn giản hơn nếu workload phù hợp nhưng có giới hạn phần cứng và failure domain.

### 7.2. Scale-out

Distributed platform có thể thêm worker, nhưng chỉ hữu ích nếu graph có thể partition và công việc được phân bố cân bằng. Một hot key hoặc global aggregation có thể khiến một partition trở thành bottleneck.

### 7.3. Amdahl's Law

Nếu tỷ lệ công việc song song được là P và phần tuần tự là 1-P, speedup lý tưởng với N worker:

\[
Speedup(N)=\frac{1}{(1-P)+\frac{P}{N}}
\]

Khi P = 0,9 và N = 8:

\[
Speedup(8)=\frac{1}{0,1+\frac{0,9}{8}}\approx4,71
\]

Đây là giới hạn lý tưởng, chưa tính network, serialization, skew, coordination và resource contention.

### 7.4. Partitionability

Workload phù hợp scale-out khi:

- có key hoặc range partition rõ;
- phần lớn phép tính độc lập theo partition;
- state có thể chia và restore;
- shuffle giữa partition có chi phí chấp nhận được;
- ordering yêu cầu được giới hạn theo key/partition.

Nếu mọi event cần cập nhật một global counter đồng bộ hoặc join toàn cục, distributed execution có thể tạo bottleneck ở coordination.

## 8. State và data locality

### 8.1. Local state

In-memory state trong local process có truy cập nhanh và code đơn giản. Nhưng process restart có thể mất state nếu không persist; snapshot cần được ghi ra storage bền vững nếu yêu cầu recovery.

### 8.2. Distributed keyed state

Distributed runtime thường phân state theo key/partition. Khi parallelism thay đổi, state có thể cần redistribute hoặc restore từ checkpoint/savepoint. Serializer và key definition trở thành contract vận hành.

### 8.3. Data locality

Nếu dữ liệu đã nằm trên cùng host, local execution có thể tránh truyền dữ liệu. Distributed platform có thể tận dụng locality nếu scheduler biết vị trí dữ liệu; nếu không, remote shuffle sẽ tăng chi phí.

### 8.4. State size và access pattern

Đánh giá:

- state bytes/partition;
- read/write rate;
- key cardinality và hot key;
- TTL/window/timer count;
- snapshot duration/size;
- restore throughput;
- state migration khi đổi parallelism.

Không chọn distributed chỉ vì state lớn; trước hết xác định state có thể partition, backend nào phù hợp và chi phí remote access.

## 9. Failure, retry và recovery

| Khả năng | Local executor | Distributed platform |
|---|---|---|
| Task exception | Future/stage exceptional; app quyết định retry | Runtime có thể restart task theo policy |
| Process crash | Toàn process dừng | Worker khác có thể tiếp tục nếu runtime hỗ trợ |
| In-memory state | Mất khi process chết | Có thể restore nếu checkpoint/state backend đủ |
| Replay | Cần source/durable queue hoặc log riêng | Thường tích hợp source offsets/partition recovery, tùy connector |
| Retry | Thường do ứng dụng điều khiển | Runtime và ứng dụng phối hợp |
| Sink consistency | App phải thiết kế idempotency/transaction | Vẫn cần sink protocol phù hợp |
| Network partition | Ít liên quan nếu một process | Là failure mode cần xử lý |

### 9.1. Exactly-once không phải checkbox

Checkpoint không tự bảo đảm exactly-once end-to-end. Cần xét:

- source position có được snapshot cùng operator state không;
- replay có thể phát lại record nào;
- operator có side effect bên ngoài không;
- sink có transaction hoặc idempotency không;
- retry có thể lặp side effect không;
- external API có hỗ trợ idempotency key không.

Local và distributed đều có thể dùng at-most-once, at-least-once hoặc protocol mạnh hơn tùy thiết kế. Không chọn distributed chỉ vì muốn exactly-once.

### 9.2. RPO và RTO

- **RPO:** lượng dữ liệu hoặc thời gian xử lý có thể mất theo recovery contract.
- **RTO:** thời gian mục tiêu để dịch vụ phục hồi.

Local executor với durable source và checkpoint có thể đạt một số RPO/RTO; distributed runtime có thể giảm thao tác tự xây dựng nhưng vẫn cần restore test. Đo thời gian thực tế, không suy từ tính năng quảng cáo.

## 10. Backpressure và admission control

Local executor và distributed runtime đều cần giới hạn lượng việc đang chờ.

### 10.1. Local

- bounded thread pool queue;
- semaphore giới hạn in-flight;
- source pause hoặc reject khi queue đầy;
- tách CPU pool và blocking I/O pool;
- timeout và cancellation policy;
- metric queue depth/age và rejection.

### 10.2. Distributed

- flow-control giữa upstream/downstream;
- partition-level queue và network buffer;
- source demand/pause;
- spill hoặc durable backlog;
- task parallelism và operator capacity;
- autoscaling có giới hạn và stabilization window.

### 10.3. Backpressure không phải autoscaling

Backpressure bảo vệ downstream bằng cách điều chỉnh tốc độ hoặc giữ backlog ở ranh giới có kiểm soát. Autoscaling bổ sung capacity nhưng có thời gian khởi động và có thể không giải quyết hot key, global lock hoặc dependency quota. Hai cơ chế bổ trợ nhau.

## 11. Operational complexity và năng lực đội ngũ

Local executor thường dễ chạy và debug hơn:

- một process hoặc một service;
- ít thành phần control plane;
- triển khai và rollback đơn giản;
- profiling JVM trực tiếp;
- ít network boundary hơn.

Nhưng ứng dụng phải tự chịu trách nhiệm về bounded queue, admission control, state persistence/recovery, replay/deduplication/retry, partition coordination nếu scale nhiều process, graceful shutdown và deployment overlap.

Distributed platform giảm một phần code điều phối nhưng cần vận hành cluster/control plane, worker lifecycle, resource quota, scheduling/capacity, checkpoint storage, network/shuffle, upgrade compatibility, dashboard, alert, incident response, cost allocation và security boundary.

Nếu đội ngũ chưa có năng lực on-call cho cluster, chi phí vận hành có thể vượt lợi ích scale-out. Nếu hệ thống đã có platform team và runtime chuẩn, chi phí biên của distributed có thể thấp hơn tự xây nhiều cơ chế trong ứng dụng.

## 12. Security, compliance và data residency

Local execution có thể giữ dữ liệu trong một process/host boundary, nhưng vẫn phải bảo vệ memory dump, log, credential và host access.

Distributed execution mở rộng trust boundary:

- dữ liệu đi qua network;
- worker và control plane cần identity/authentication;
- encryption in transit và at rest;
- quyền truy cập checkpoint/object storage;
- multi-tenant isolation và resource quota;
- data residency khi worker nằm ở nhiều zone/region;
- audit log cho deployment, replay và state access.

Chọn mô hình theo policy đã được xác nhận. Distributed không mặc nhiên kém an toàn, local cũng không mặc nhiên an toàn; cả hai cần threat model và access control.

## 13. Chi phí và tổng chi phí sở hữu

Không so chỉ giá VM/worker. TCO gồm:

| Thành phần | Local executor | Distributed platform |
|---|---|---|
| Compute | Một/nhiều service instance | Worker fleet và control plane |
| Memory | Heap, off-heap, local cache | Worker memory và state backend |
| Network | Chủ yếu dependency bên ngoài | Thêm shuffle/remote transport |
| Storage | Durable source/checkpoint nếu cần | Checkpoint/state storage và metadata |
| Engineering | Tự xây retry, recovery, partitioning | Tích hợp và vận hành runtime |
| On-call | Application/service incidents | Application + platform/cluster incidents |
| Scaling | Scale instance hoặc tự partition | Worker/partition scaling, quota |
| Migration | Có thể đơn giản lúc đầu | State/schema/job compatibility |

### 13.1. Tính theo workload

Ước lượng:

\[
TCO=Compute+Storage+Network+Platform+Engineering+Operations
\]

Đưa cả thời gian phát triển, on-call và incident vào mô hình. Một giải pháp có hạ tầng rẻ hơn nhưng cần nhiều công sức vận hành có thể đắt hơn trong vòng đời.

### 13.2. Tránh overprovision và underprovision

Local scale-up có thể tạo một host lớn với headroom nhưng vẫn là single failure domain. Distributed cluster có thể bị overprovision nếu workload nhỏ hoặc partition ít. Dùng load profile và capacity test để xác định điểm vận hành.

## 14. Ma trận so sánh tổng hợp

| Tiêu chí | Local executor | Distributed platform |
|---|---|---|
| Phạm vi thực thi | Một process | Nhiều process/host |
| Parallelism | Multi-thread/multi-core | Multi-process/multi-host |
| Handoff | In-memory | Network/serialization thường cần |
| Latency cơ bản | Thường thấp hơn | Thường có thêm remote overhead |
| Scale-up | Có | Có thể, tùy worker |
| Scale-out | Cần ứng dụng/platform bổ sung | Là khả năng cốt lõi, có điều kiện |
| Shared state | Dễ truy cập nhưng cần đồng bộ | Cần partition/remote state protocol |
| Fault isolation | Process boundary | Worker/task boundary, tùy runtime |
| Recovery | App tự thiết kế/integrate | Runtime thường hỗ trợ một phần |
| Backpressure | Queue/admission control của app | Flow control + queue/partition |
| Operations | Đơn giản hơn lúc đầu | Cluster/runtime phức tạp hơn |
| Best fit | Graph nhỏ/vừa, một failure domain | Workload partitionable, stateful, scale/recovery đa host |

Đây là xu hướng tổng quát. Kết quả thực tế phụ thuộc implementation, hardware, runtime, connector và workload.

## 15. Khung ra quyết định theo điều kiện

### 15.1. Chọn local executor khi

- graph chạy trong một service/process và không cần task placement qua nhiều host;
- workload vừa với CPU, memory và I/O của một instance có headroom;
- latency rất nhạy với network hop;
- state nhỏ hoặc có thể persist/rebuild theo cơ chế ứng dụng;
- failure/recovery requirement có thể đáp ứng bằng durable source, checkpoint phù hợp và idempotent sink;
- team muốn tối giản vận hành và có thể quản lý concurrency trong ứng dụng.

### 15.2. Chọn distributed platform khi

- throughput hoặc state vượt khả năng một process sau khi đã tối ưu;
- workload partitionable và có thể scale-out hiệu quả;
- cần tiếp tục chạy khi một worker/host mất;
- cần checkpoint, replay, state redistribution hoặc scheduling tập trung;
- graph có shuffle/aggregation lớn và runtime hỗ trợ pattern đó;
- team có platform/on-call capacity và ngân sách cho cluster.

### 15.3. Chọn hybrid khi

- cần durable ingress/replay nhưng mỗi worker xử lý local;
- một phần graph cần distributed state, phần khác là CPU-local computation;
- muốn tách ingestion, processing và serving thành failure/scaling boundary riêng;
- muốn chuyển đổi dần từ local sang distributed.

### 15.4. Chưa đủ dữ liệu để quyết định

Nếu chưa biết peak rate, p99, state size, partition skew, recovery target hoặc operational cost, đừng chọn dựa trên cảm giác. Bổ sung instrumentation, load test và failure drill trước khi cam kết kiến trúc.

### 15.5. Ba tình huống tham khảo

| Tình huống | Ứng viên ban đầu | Điều kiện cần xác minh |
|---|---|---|
| API tổng hợp hai service, graph ngắn, không giữ state | Local executor | Peak concurrency, timeout, queue bound, process failure và p99 |
| Stream liên tục, keyed state lớn, cần replay khi mất worker | Distributed platform | Partitionability, checkpoint/restore, hot key, source/sink semantics và on-call |
| Durable broker, nhiều consumer process, mỗi event có vài bước local | Hybrid | Offset commit, partition assignment, local in-flight bound, idempotent sink và state recovery |

Đây là điểm bắt đầu để điều tra, không phải kết luận cố định. Ví dụ API có thể cần distributed execution nếu phải chạy active-active qua nhiều zone; stream lớn vẫn có thể không scale-out nếu mọi event tranh chấp một global state.

## 16. Decision tree thực hành

1. **Có yêu cầu multi-host availability hoặc recovery?** Nếu có, đánh giá distributed/hybrid và xác định checkpoint/replay semantics.
2. **Workload có partition được không?** Nếu không, scale-out có thể không giúp; tìm global bottleneck trước.
3. **Một process có đáp ứng peak load với headroom?** Nếu có, local có thể đơn giản và nhanh hơn.
4. **State có thể persist/rebuild và restore trong RTO?** Nếu không, bổ sung state/recovery design trước khi chọn runtime.
5. **Network/serialization overhead có nằm trong latency budget?** Benchmark data movement.
6. **Đội ngũ có thể vận hành platform?** Nếu không, cân nhắc managed platform hoặc hybrid; tính chi phí vận hành thực.
7. **Có bằng chứng đo được?** Chạy cùng workload và so SLO, TCO, failure behavior.

```mermaid
flowchart TD
    A["Start: define SLO and workload"] --> B{"Single process meets<br/>peak + headroom?"}
    B -->|Yes| C{"Single failure domain<br/>acceptable?"}
    B -->|No| D{"Workload partitionable?"}
    C -->|Yes| E["Local executor candidate"]
    C -->|No| D
    D -->|No| F["Fix serial/global bottleneck;<br/>consider redesign or vertical scale"]
    D -->|Yes| G{"Need built-in durable state,<br/>replay or worker recovery?"}
    G -->|Yes| H["Distributed platform candidate"]
    G -->|No| I["Hybrid: durable queue + local workers"]
    E --> J["Benchmark + failure drill + TCO"]
    H --> J
    I --> J
    F --> J
```

## 17. Weighted decision matrix

Khi có nhiều stakeholder, dùng scoring matrix để làm rõ trade-off. Chọn trọng số theo yêu cầu hệ thống; điểm 1–5 chỉ là cách ghi nhận đánh giá, không phải phép đo khách quan.

| Tiêu chí | Trọng số ví dụ | Local score | Distributed score |
|---|---:|---:|---:|
| Latency | 5 | 5 | 3 |
| Multi-host recovery | 5 | 2 | 4 |
| Scale-out | 4 | 2 | 5 |
| State durability/redistribution | 4 | 2 | 4 |
| Operational simplicity | 3 | 5 | 2 |
| Network/data locality | 3 | 5 | 2 |
| Team platform maturity | 3 | 4 | 3 |
| TCO theo workload dự kiến | 4 | 4 | 3 |
| **Tổng điểm ví dụ** |  | **109** | **104** |

Điểm tổng có trọng số:

\[
Score=\sum_i Weight_i\times Rating_i
\]

Các điểm trong bảng chỉ minh họa một workload ưu tiên latency và vận hành đơn giản. Với hệ thống cần multi-host recovery và scale-out, trọng số/điểm sẽ thay đổi. Không dùng tổng điểm để bỏ qua điều kiện bắt buộc: nếu RPO/RTO không đạt, phương án bị loại dù tổng điểm cao.

### 17.1. Cách dùng ma trận

1. Chọn 5–10 tiêu chí gắn với SLO và rủi ro thật.
2. Đặt trọng số trước khi chấm điểm để tránh thiên vị.
3. Ghi bằng chứng cho từng điểm: benchmark, failure test, cost estimate hoặc vận hành hiện có.
4. Đánh dấu hard constraint riêng.
5. Thử độ nhạy: đổi trọng số và xem lựa chọn có đảo chiều không.
6. Ghi rõ UNKNOWN thay vì tự chấm điểm khi thiếu dữ liệu.

## 18. Java 17: local executor có giới hạn

Ví dụ dưới đây mô tả pipeline local gồm hai nhánh I/O độc lập, sau đó kết hợp kết quả trên CPU executor. Hai thread pool được tách để blocking I/O không chiếm hết worker CPU. Cả hai queue đều bounded và dùng rejection rõ ràng.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

record Order(String orderId, String customerId, String sku) {}
record Customer(String id, String tier) {}
record Stock(String sku, int available) {}
record EnrichedOrder(Order order, Customer customer, Stock stock) {}

final class LocalOrderPipeline implements AutoCloseable {
    private final ExecutorService ioPool = new ThreadPoolExecutor(
            16, 16, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy());

    private final ExecutorService cpuPool = new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(128),
            new ThreadPoolExecutor.AbortPolicy());

    CompletableFuture<EnrichedOrder> process(Order order) {
        CompletableFuture<Customer> customer =
                CompletableFuture.supplyAsync(
                        () -> loadCustomer(order.customerId()), ioPool);

        CompletableFuture<Stock> stock =
                CompletableFuture.supplyAsync(
                        () -> loadStock(order.sku()), ioPool);

        return customer.thenCombineAsync(
                stock,
                (c, s) -> new EnrichedOrder(order, c, s),
                cpuPool);
    }

    private Customer loadCustomer(String id) {
        // Thay bằng client I/O có timeout và connection limit.
        return new Customer(id, "STANDARD");
    }

    private Stock loadStock(String sku) {
        // Thay bằng client I/O có timeout và connection limit.
        return new Stock(sku, 12);
    }

    @Override
    public void close() {
        shutdown(ioPool);
        shutdown(cpuPool);
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        try (LocalOrderPipeline pipeline = new LocalOrderPipeline()) {
            Order order = new Order("ord-42", "cust-9", "sku-17");
            EnrichedOrder result = pipeline.process(order).join();
            System.out.println(result);
        } catch (CompletionException failure) {
            System.err.println("Order processing failed: "
                    + failure.getCause());
        }
    }
}
```

### 18.1. Điều ví dụ chứng minh

- Inventory/customer lookup có thể chạy đồng thời.
- thenCombineAsync chỉ kết hợp sau khi cả hai future hoàn tất thành công.
- Blocking I/O và CPU work có pool riêng.
- Queue có capacity hữu hạn; khi đầy, submit có thể bị reject.
- Shutdown có thời gian drain rồi mới interrupt task còn lại.

### 18.2. Điều ví dụ chưa giải quyết

- Không có durable queue hoặc checkpoint.
- Process crash có thể làm mất task đang chạy.
- Chưa có retry, timeout, circuit breaker hoặc idempotent sink.
- Chưa có admission control toàn pipeline; giới hạn queue từng pool không thay thế giới hạn số request đang in-flight.
- Các hàm load là stub đồng bộ; client thực tế phải có timeout, connection pool và cancellation phù hợp.

Trong production, cần bắt RejectedExecutionException tại admission boundary và trả tín hiệu overload phù hợp; không retry vô hạn trong cùng process. Nếu dùng CompletableFuture với client asynchronous, tránh chiếm I/O thread để block chờ response.

## 19. Distributed platform: năng lực cần đánh giá

Không chọn nền tảng chỉ theo tên sản phẩm. Đánh giá contract của runtime và connector.

### 19.1. Graph scheduling

- Có hỗ trợ DAG, operator chaining và parallelism không?
- Scheduler xử lý task placement và restart thế nào?
- Có thể giới hạn resource theo job/operator không?
- Có hỗ trợ rolling update và savepoint/state migration không?

### 19.2. Partitioning và shuffle

- Partition key/range được định nghĩa ở đâu?
- Có hỗ trợ rebalance, rescale và hot-key mitigation không?
- Shuffle có spill, compression hoặc backpressure không?
- Ordering được bảo đảm ở mức nào?

### 19.3. State và recovery

- State backend nằm ở đâu?
- Checkpoint consistency bao gồm source position và operator state thế nào?
- Incremental snapshot/restore có hỗ trợ không?
- Thời gian restore ở state size thực tế là bao nhiêu?
- State có tương thích khi nâng cấp runtime/serializer không?

### 19.4. Delivery và sink

- Source connector hỗ trợ replay/offset semantics nào?
- Sink có transaction hoặc idempotency integration không?
- Retry và restart có thể tạo duplicate side effect không?
- Exactly-once claim áp dụng trong phạm vi nào?

### 19.5. Operations

- Ai quản lý control plane và worker?
- Có quota, autoscaling và resource isolation không?
- Metrics/traces/logs có đủ theo job/operator/partition không?
- Upgrade, rollback và incident response đã được diễn tập chưa?

## 20. Hybrid pattern và ranh giới

Một kiến trúc hybrid thường dùng durable ingress để giữ event, sau đó local executor trong mỗi worker thực hiện một nhóm task:

```mermaid
flowchart LR
    P["Producers"] --> B["Durable broker"]
    B --> C1["Consumer process A"]
    B --> C2["Consumer process B"]
    C1 --> L1["Local executor"]
    C2 --> L2["Local executor"]
    L1 --> S["Idempotent sink"]
    L2 --> S
```

Ưu điểm:

- broker tách producer khỏi tốc độ consumer;
- partition có thể phân cho nhiều process;
- local executor giảm overhead cho task nội bộ;
- replay có thể bắt đầu từ offset đã lưu;
- sink idempotency bảo vệ duplicate delivery.

Rủi ro:

- consumer group/partition assignment cần được vận hành;
- local queue có thể đầy dù broker còn capacity;
- offset commit sai thời điểm có thể làm mất hoặc lặp event;
- scale consumer vượt partition count không tăng parallelism hữu ích;
- state local cần checkpoint hoặc rebuild khi consumer chuyển host.

Hybrid không loại bỏ distributed systems complexity; nó đặt complexity ở broker/consumer boundary và yêu cầu contract rõ ràng.

## 21. Khi nào nên chuyển từ local sang distributed?

Không migration chỉ vì hệ thống “có vẻ lớn”. Dùng tín hiệu đo được:

- CPU/memory/I/O của một process đã gần giới hạn và không còn scale-up hợp lý;
- queue/lag tăng ở peak dù đã tối ưu operator và bounded concurrency;
- cần multi-host failure recovery theo RTO/RPO không thể đạt bằng thiết kế hiện tại;
- state size hoặc replay time vượt ngân sách;
- workload có partition độc lập đủ để scale-out;
- deployment/release của một process gây blast radius quá lớn;
- nhiều team cần chạy job độc lập với quota/isolation.

### 21.1. Chưa nên chuyển nếu

- bottleneck là một global lock hoặc một hot key chưa được xử lý;
- source/sink dependency đã bão hòa;
- workload quá nhỏ để bù network/cluster overhead;
- không có durable data contract hoặc idempotency;
- chưa có metrics để biết bottleneck thực sự;
- không có người vận hành cluster hoặc managed service.

### 21.2. Tối ưu local trước

Trước migration, kiểm tra thread pool sizing và queue wait; blocking I/O trên CPU pool; allocation/GC và object copying; lock contention; batching và serialization; source/sink throughput; partitioning ở mức application; backpressure/admission control.

## 22. Kế hoạch migration có kiểm soát

1. **Instrument baseline:** đo offered/accepted/completed rate, p95/p99, queue, CPU, memory, state và recovery.
2. **Tách business operation:** làm rõ input/output contract, pure computation và side effect.
3. **Định nghĩa partition key:** bảo đảm ordering/state semantics có thể giữ khi phân tán.
4. **Bổ sung durable boundary:** source log/queue, offset và replay policy.
5. **Idempotent sink:** bảo vệ retry và dual processing.
6. **Chọn state strategy:** local state, remote state, checkpoint và restore.
7. **Chạy shadow/canary:** xử lý bản sao hoặc subset traffic, so output và latency.
8. **Test failure:** kill worker, network interruption, checkpoint restore, sink outage.
9. **Cutover:** chuyển traffic theo batch/partition với rollback condition rõ ràng.
10. **Decommission local path:** chỉ sau khi correctness, recovery và operational ownership được xác nhận.

### 22.1. Dual-run và consistency

Nếu chạy local và distributed song song, tránh để cả hai cùng ghi side effect không kiểm soát. Dùng shadow output, sink riêng hoặc idempotency/deduplication key có thiết kế. So sánh output theo event ID và version, không chỉ so throughput.

### 22.2. Rollback

Rollback cần biết source offset nào đã được commit; state/checkpoint nào tương thích với phiên bản cũ; event nào đã ghi sink; có thể replay mà không tạo duplicate không; thay đổi partition key có đảo ngược được không.

Không coi rollback binary là rollback state.

## 23. Benchmark và validation trước quyết định

So sánh local và distributed trên cùng workload:

| Nhóm test | Đo lường |
|---|---|
| Baseline | Throughput, p50/p95/p99, CPU, memory |
| Peak/burst | Queue, lag, backpressure, rejection |
| Payload size | Serialization, network bytes, allocation |
| Key skew | Per-partition throughput/lag |
| State growth | State bytes, checkpoint duration/size |
| Dependency slowdown | Timeout, retry, in-flight |
| Worker failure | RPO, RTO, replay volume |
| Network degradation | Retry, duplicate, recovery |
| Long soak | Memory/state growth, compaction, drift |
| Cost | Compute, storage, network, platform and on-call |

### 23.1. Đo end-to-end đúng ranh giới

Latency phải bắt đầu tại source acceptance và kết thúc tại sink commit/ack nếu đó là business completion. Không so local enqueue latency với distributed sink completion latency.

### 23.2. Kiểm tra correctness

- số record không mất ngoài policy;
- duplicate không tạo side effect trùng;
- ordering theo key được giữ nếu contract yêu cầu;
- state/checkpoint restore nhất quán;
- late event/replay có hành vi xác định;
- output giữa hai mô hình khớp theo business invariant.

### 23.3. Kiểm tra capacity headroom

Không chọn phương án chỉ vừa đủ ở average load. Kiểm tra peak, burst, dependency degradation, checkpoint và worker failure. Sustainable capacity cần đáp ứng SLO với headroom đã định.

## 24. Anti-patterns khi lựa chọn

| Anti-pattern | Vì sao sai | Cách sửa |
|---|---|---|
| Chọn distributed vì “nhiều data” | Không xét partitionability và network cost | Benchmark và phân tích graph |
| Chọn local vì “ít latency” | Bỏ qua failure/recovery và scale | Đặt SLO/RPO/RTO |
| Dùng số worker làm proxy capacity | Hot key/global stage vẫn bottleneck | Đo per-stage/per-partition |
| Coi checkpoint là exactly-once | Sink/source protocol có thể không atomic | Xác minh end-to-end semantics |
| Queue không giới hạn | Memory tăng tới OOM | Bounded queue/admission control |
| Scale-out khi dependency đã full | Tăng worker làm downstream quá tải | Rate limit và capacity budget |
| Chạy dual-write không idempotent | Duplicate side effect | Shadow output hoặc dedup |
| Không tính on-call vào TCO | Chi phí thực bị đánh giá thấp | Tính engineering/operations |
| Migration không test restore | Code chạy nhưng state không phục hồi | Recovery drill |

## 25. Checklist lựa chọn mô hình

Trước khi quyết định, xác nhận:

- [ ] Đã mô tả workload average, peak, burst và growth.
- [ ] Đã xác định latency SLO và end-to-end boundary.
- [ ] Đã xác định RPO, RTO và failure domain.
- [ ] Đã đánh giá khả năng partition và hot-key risk.
- [ ] Đã đo CPU, memory, queue, network và dependency.
- [ ] Đã hiểu state size, state access và restore cost.
- [ ] Đã định nghĩa ordering, replay, retry và sink idempotency.
- [ ] Đã xác định backpressure và admission policy.
- [ ] Đã tính platform/engineering/on-call TCO.
- [ ] Đã xác nhận năng lực vận hành và ownership.
- [ ] Đã chạy benchmark local/distributed trên workload tương đương.
- [ ] Đã kiểm thử worker/process failure và recovery.
- [ ] Đã có migration/rollback plan nếu thay mô hình.

## 26. Bài tập tự thực hành

**Bài 1 — API aggregation.** Một API nhận request, gọi hai service song song rồi trả kết quả trong 200 ms. Tải peak 300 request/s, state không cần giữ sau response. Mô hình nào là ứng viên đầu tiên? Cần kiểm tra điều gì?

**Bài 2 — Continuous stream.** Một pipeline xử lý 2 triệu event/phút, keyed state lớn, cần replay và phục hồi khi mất worker. Những tiêu chí nào nghiêng về distributed platform?

**Bài 3 — Hot key.** Cluster có 30 worker nhưng một partition nhận 40% traffic. Vì sao thêm worker có thể không cải thiện throughput?

**Bài 4 — Local executor overload.** CPU còn thấp nhưng executor queue tăng và p99 tăng. Nêu các nguyên nhân có thể và metric cần kiểm tra.

**Bài 5 — Exactly-once.** Runtime có checkpoint nhưng sink gọi external payment API. Vì sao chưa thể kết luận exactly-once?

**Bài 6 — Hybrid.** Thiết kế broker + local executor. Hãy xác định nơi lưu offset, giới hạn local in-flight và cách đảm bảo sink idempotency.

**Bài 7 — TCO.** Distributed platform tăng compute cost 20% nhưng giảm 2 FTE vận hành custom recovery. Những thành phần nào cần đưa vào so sánh?

**Bài 8 — Migration trigger.** Một local process đã dùng 90% CPU ở peak nhưng workload không partition được. Có nên chuyển distributed ngay không? Vì sao?

**Bài 9 — RPO/RTO.** Local executor có durable source replay nhưng restore state mất 25 phút; RTO yêu cầu 5 phút. Nêu các hướng thiết kế cần đánh giá.

**Bài 10 — Benchmark.** Thiết kế test để so local và distributed mà không so nhầm enqueue latency với sink completion latency.

### Gợi ý đáp án

- **Bài 1:** Local executor là ứng viên đầu tiên vì graph nhỏ, stateless và latency nhạy; cần benchmark peak concurrency, timeout, connection pool, queue bound, failure behavior và instance headroom.
- **Bài 2:** Distributed đáng cân nhắc do throughput, keyed state, replay và worker recovery; cần kiểm tra partitionability, checkpoint/restore, hot key, storage, RPO/RTO và operations.
- **Bài 3:** Partition nóng vẫn chạy tuần tự hoặc giới hạn ở một worker; thêm worker không chia được một key nếu semantics yêu cầu ordering/state duy nhất. Cần xử lý key skew hoặc thiết kế state/aggregation khác.
- **Bài 4:** Blocking I/O trên pool, lock contention, task submit burst, queue capacity thấp, downstream wait hoặc thread starvation. Xem queue wait, thread state, in-flight, dependency latency, rejection và CPU per thread.
- **Bài 5:** Payment API có thể thực hiện side effect rồi response bị mất; retry có thể thanh toán trùng. Cần idempotency key/transaction protocol và reconciliation.
- **Bài 6:** Broker lưu event/offset; commit offset sau khi sink outcome được xác nhận theo contract; semaphore/bounded queue giới hạn in-flight; sink deduplicate theo eventId hoặc idempotency key.
- **Bài 7:** Compute, storage, network, license/managed service, platform team, engineering, on-call, incident risk, migration và cost của downtime/recovery.
- **Bài 8:** Chưa chắc. Workload không partition được nên scale-out ít tác dụng; profile serial section, optimize algorithm, scale-up, reduce payload hoặc redesign workload trước.
- **Bài 9:** Giảm state restore time bằng snapshot/restore parallelism, state backend, incremental checkpoint, local recovery có kiểm soát hoặc thay state model; kiểm thử RPO/RTO thực tế và failure domain.
- **Bài 10:** Cùng source acceptance timestamp và sink commit/ack boundary, cùng payload/key distribution/state, same arrival profile, đo offered/accepted/completed, p95/p99, queue, resource, errors và correctness.

## 27. Tổng kết

Local executor phù hợp khi graph có thể chạy trong một process với latency thấp, state và resource nằm trong giới hạn, và ứng dụng có thể đáp ứng recovery contract. Distributed platform phù hợp khi workload có thể partition, cần scale-out, state/replay/recovery đa host và đội ngũ có khả năng vận hành runtime. Hybrid kết hợp durable ingress hoặc distributed partitioning với local execution để giữ ranh giới scale và latency rõ ràng.

Trong **DATAFLOW_PROGRAMMING**, hãy bắt đầu từ workload, SLO, failure domain và data contract. Đo queue, compute, network, state và recovery; xác định phần việc có thể partition; tính cả engineering và on-call trong TCO. Chỉ chọn mô hình sau khi benchmark và failure test trên cùng điều kiện, đồng thời chứng minh ordering, replay, idempotency và rollback vẫn đúng.
