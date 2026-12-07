# Ranh giới giữa bộ điều phối, bộ thực thi và nơi lưu trạng thái

Một hệ thống dataflow phân tán thường có nhiều thành phần cùng tham gia vào một tác vụ: bộ điều phối chọn nơi chạy, bộ thực thi xử lý dữ liệu, còn nơi lưu trạng thái giữ kết quả đủ lâu để phục hồi sau lỗi. Nếu ba vai trò này bị trộn lẫn, hệ thống dễ gặp lỗi khó chẩn đoán: coordinator trở thành nút thắt vì giữ dữ liệu lớn, executor ghi state mà không có quyền sở hữu hợp lệ, hoặc checkpoint báo hoàn tất trong khi dữ liệu đầu ra chưa được commit.

Bài thuộc chương **Thực thi phân tán** của module **DATAFLOW_PROGRAMMING**. Ta sẽ phân chia trách nhiệm giữa control plane, execution/data plane và state plane; phân biệt metadata điều phối với state nghiệp vụ; theo dõi vòng đời task; quản lý lease, ownership và fencing token; phối hợp checkpoint với input offset; xử lý retry, replay, backpressure và lỗi node. Ví dụ Java 17 minh họa cách executor nhận assignment, phục hồi state, chạy logic và commit có kiểm tra version.

## 1. Ba vai trò và ba ranh giới

Một mô hình phổ biến có ba vai trò chính:

- **Coordinator (bộ điều phối):** quản lý topology, lập lịch, phân công partition/task, theo dõi tiến độ và quyết định phục hồi.
- **Executor/Worker (bộ thực thi):** nhận assignment, đọc input, chạy operator, trao đổi dữ liệu và tạo kết quả.
- **State store (nơi lưu trạng thái):** lưu state nghiệp vụ, checkpoint, offset, changelog hoặc snapshot theo durability contract.

~~~mermaid
flowchart TB
    C["Coordinator<br/>Control plane"]
    M[("Metadata store<br/>Task, lease, assignment")]
    E1["Executor A<br/>Execution plane"]
    E2["Executor B<br/>Execution plane"]
    S[("State store<br/>State, checkpoint, changelog")]
    I[("Input log / source")]
    O[("Output sink")]

    C <--> M
    C -->|"Assignment / lease"| E1
    C -->|"Assignment / lease"| E2
    E1 -->|"Read input"| I
    E2 -->|"Read input"| I
    E1 <--> S
    E2 <--> S
    E1 --> O
    E2 --> O
    E1 -->|"Heartbeat / status"| C
    E2 -->|"Heartbeat / status"| C
~~~

Coordinator thường có một **metadata store** riêng để lưu trạng thái điều phối. Metadata store này khác với state store của ứng dụng:

| Dữ liệu | Chủ sở hữu logic | Ví dụ |
| --- | --- | --- |
| Topology và cấu hình job | Coordinator/control plane | DAG, parallelism, resource requirements |
| Assignment và lease | Coordinator/control plane | Partition 7 được worker nào sở hữu |
| Task lifecycle | Coordinator/control plane | Pending, running, failed, completed |
| Attempt và fencing epoch | Coordinator/control plane | Lần chạy thứ 3, lease epoch 18 |
| State nghiệp vụ | State plane | Số dư, aggregate, trạng thái workflow |
| Checkpoint và input offset | State plane hoặc checkpoint service | State snapshot cùng offset đã commit |
| Output/changelog | Output plane hoặc sink | Kết quả đã publish, revision, tombstone |

Ranh giới quan trọng nằm ở **quyền quyết định**:
- Coordinator quyết định *ai được chạy việc gì và khi nào*.
- Executor quyết định *cách thực thi assignment được cấp* trong giới hạn contract.
- State store quyết định *trạng thái nào đã được ghi bền vững và phiên bản nào được chấp nhận*.

Không thành phần nào nên tự nhận luôn trách nhiệm của hai thành phần còn lại.

## 2. Coordinator: quản lý control plane

Coordinator điều khiển vòng đời của job và task. Các trách nhiệm thường gồm:

1. Nạp và xác thực topology.
2. Chia job thành stage, partition và task.
3. Lập lịch theo tài nguyên, locality, priority và dependency.
4. Cấp assignment cho executor.
5. Theo dõi heartbeat, tiến độ và trạng thái.
6. Phát hiện worker hoặc task có dấu hiệu lỗi.
7. Thu hồi lease, phân công lại và quyết định retry.
8. Quản lý graph version, job version và cấu hình triển khai.
9. Điều phối checkpoint barrier hoặc các mốc đồng bộ nếu runtime yêu cầu.

Coordinator cần giữ metadata đủ để tái tạo quyết định điều phối sau restart. Ví dụ, nếu worker A đang sở hữu partition P7 nhưng heartbeat bị mất, coordinator cần biết lease nào đã cấp, epoch hiện tại là bao nhiêu, checkpoint cuối ở đâu và task đã commit tới offset nào.

### 2.1. Coordinator không phải nơi xử lý từng record

Nếu mỗi record đều phải gọi coordinator để xin phép hoặc ghi trạng thái, coordinator sẽ trở thành bottleneck và failure domain tập trung.

Thay vào đó:
- Assignment được cấp theo task, partition hoặc batch.
- Executor đọc/ghi dữ liệu qua source, sink và state store.
- Executor gửi heartbeat/progress theo chu kỳ hoặc checkpoint.
- Coordinator chỉ nhận sự kiện điều phối cần thiết, không đứng trên đường đi của mọi record.

Coordinator có thể nhận số liệu tổng hợp như records processed, lag, throughput và task health. Dữ liệu chi tiết theo record thường nằm trong log, trace hoặc metrics của executor.

### 2.2. Coordinator giữ trạng thái điều phối

Một task có thể có trạng thái:

~~~text
PENDING
  -> SCHEDULED
  -> ASSIGNED
  -> RUNNING
  -> COMMITTING
  -> COMPLETED
~~~

Các nhánh lỗi có thể chuyển sang RETRY_WAIT, FAILED hoặc CANCELLED. Đây là trạng thái điều phối; nó không tự chứng minh output nghiệp vụ đã commit. Một task chỉ được đánh dấu COMPLETED sau khi coordinator có bằng chứng commit phù hợp từ state/checkpoint/output protocol.

## 3. Executor: thực thi assignment

Executor là process hoặc runtime nhận công việc từ coordinator. Nó thường đảm nhiệm:

- Khởi tạo operator và resource cục bộ.
- Đọc input từ source/broker/file.
- Deserialize, validate và xử lý record.
- Chạy transform, join, aggregate và user function.
- Trao đổi dữ liệu với executor khác.
- Duy trì buffer, in-flight task và local cache.
- Ghi state/changelog/checkpoint qua state backend.
- Ghi output theo sink contract.
- Báo heartbeat, progress, metrics và lỗi.

Executor có thể giữ working state trong RAM hoặc local disk để tăng tốc. Nhưng phải biết state đó là:
- Cache có thể bỏ và dựng lại.
- Working state chưa commit.
- State đã commit nhưng được cache cục bộ.
- State authoritative được bảo vệ bởi backend/checkpoint protocol.

Không được xem mọi dữ liệu đang nằm trong RAM executor là durable state.

### 3.1. Executor chỉ được chạy trong phạm vi assignment

Assignment thường chứa:
- Job/stage/task ID.
- Partition hoặc key range.
- Input offset/range bắt đầu.
- Checkpoint/version cần phục hồi.
- Attempt number.
- Lease epoch/fencing token.
- Resource limit và execution configuration.
- Graph/schema/code version.

Executor không tự ý mở rộng phạm vi sang partition khác chỉ vì partition đó đang rảnh. Việc di chuyển ownership cần coordinator cấp lease mới và state store chấp nhận fencing token tương ứng.

### 3.2. Executor có thể chết bất kỳ lúc nào

Một worker có thể:
- Bị kill do OOM.
- Mất mạng tới coordinator.
- Mất kết nối state store.
- Hết disk hoặc file descriptor.
- Bị node eviction.
- Treo vì deadlock hoặc GC pause.
- Chạy chậm hơn timeout.
- Restart trong khi task đang xử lý.

Vì vậy, executor phải coi bộ nhớ cục bộ là tạm thời trừ khi backend có quy trình recovery rõ. Task cần có thể tiếp tục từ checkpoint hoặc replay input.

## 4. State store: nơi lưu trạng thái có thẩm quyền

State store giữ dữ liệu cần tồn tại qua lần chạy hoặc restart. Tùy runtime, state store có thể là:
- Embedded state backend trên local disk với changelog/replication.
- Database hoặc key-value store.
- Distributed cache có persistence.
- Checkpoint files trên object storage.
- Log có thứ tự cùng snapshot.
- Dịch vụ lưu trữ chuyên dụng cho stateful stream processing.

State store thường quản lý:
- State theo key/partition.
- Window state và timer metadata.
- Checkpoint/snapshot.
- Input offset hoặc sequence đã commit.
- Changelog để replay.
- Version và schema metadata.
- Dedupe marker hoặc idempotency state khi cần.

### 4.1. State store không phải scheduler

State store không nên quyết định worker nào chạy task, ưu tiên job nào hay chia bao nhiêu partition. Nó cung cấp các thao tác đọc/ghi có contract rõ:
- Load state tại checkpoint.
- Apply state update.
- Commit state và offset.
- Validate version/fencing token.
- Snapshot hoặc restore.
- Trả về conflict khi version đã đổi.

Coordinator có thể hỏi state store/checkpoint service để biết checkpoint mới nhất. Tuy nhiên, quyền lập lịch và quyền xác nhận state commit vẫn cần phân định rõ.

### 4.2. State store không chỉ là cache

Cache có thể evict bất cứ lúc nào vì dữ liệu gốc còn ở nơi khác. State store authoritative cần xác định:
- Durability level.
- Consistency model.
- Atomicity của cập nhật.
- Replication/backup.
- Versioning và schema evolution.
- Recovery sau corruption hoặc node loss.
- Retention và cleanup.

Nếu state backend chỉ giữ dữ liệu trong RAM của một executor, coordinator không thể bảo đảm task phục hồi sau khi executor đó biến mất.

## 5. Metadata điều phối và application state khác nhau

Hai loại state thường bị gọi chung là “state”, nhưng vòng đời và quyền ghi khác nhau.

| Thuộc tính | Orchestration metadata | Application state |
| --- | --- | --- |
| Nội dung | Task, assignment, lease, attempt, topology | Aggregate, keyed state, window, user data |
| Người ghi chính | Coordinator | Executor qua state API |
| Người đọc | Coordinator, control API, executor khi nhận assignment | Executor sở hữu partition, query/restore service |
| Tần suất cập nhật | Theo sự kiện điều phối | Có thể theo batch hoặc từng record |
| Kích thước | Thường nhỏ hơn và thiên về metadata | Có thể rất lớn |
| Consistency | Cần nhất quán cho ownership và lifecycle | Theo semantics của operator/job |
| Recovery | Khôi phục scheduler và task state | Khôi phục kết quả tính toán |
| Retention | Theo lịch sử job/attempt | Theo nghiệp vụ, window và checkpoint |

Ví dụ coordinator ghi “worker-4 được cấp partition A với epoch 12”. State store lưu “partition A đã xử lý tới offset 900 và aggregate hiện tại là 72.500”.

Một task có thể đang RUNNING ở coordinator trong khi checkpoint state gần nhất vẫn là offset 850. Điều này không mâu thuẫn: task đã xử lý tiếp trong RAM nhưng chưa commit checkpoint mới.

## 6. Vòng đời của một task phân tán

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant M as Metadata store
    participant E as Executor
    participant S as State store
    participant I as Input source
    participant O as Output sink

    C->>M: Persist assignment + lease epoch
    C->>E: Task assignment
    E->>S: Load checkpoint/state
    S-->>E: State + committed offset
    E->>I: Read from committed offset
    I-->>E: Input batch
    E->>E: Execute operators
    E->>S: Commit state + next offset
    S-->>E: Commit accepted/version
    E->>O: Publish output (transaction/idempotent protocol)
    E->>C: Report progress/commit
    C->>M: Update task metadata
~~~

Một lifecycle có thể được mô tả như sau:

1. **Plan:** coordinator tạo execution plan từ topology.
2. **Schedule:** chọn executor phù hợp.
3. **Assign:** cấp task, partition và lease epoch.
4. **Restore:** executor tải checkpoint và state.
5. **Run:** đọc input và thực thi operator.
6. **Commit:** state backend ghi state/offset theo protocol.
7. **Publish:** output được ghi theo sink contract.
8. **Report:** executor báo tiến độ/commit để coordinator cập nhật metadata.
9. **Complete:** task hoàn tất khi các điều kiện commit và output cần thiết được thỏa mãn.

Thứ tự chính xác giữa state commit và output commit phụ thuộc kiến trúc. Nếu chúng nằm ở hai hệ thống không có transaction chung, cần outbox, idempotent sink hoặc protocol recovery để xử lý crash giữa hai bước.

## 7. Assignment, lease và ownership

Coordinator cấp quyền sở hữu một task/partition trong một khoảng thời gian. Lease giúp phát hiện owner không còn hoạt động; fencing token giúp ngăn owner cũ ghi sau khi quyền đã chuyển.

### 7.1. Lease

Lease thường có:
- Owner ID.
- Resource/partition ID.
- Expiration time.
- Heartbeat/renewal policy.
- Lease epoch hoặc token.

Executor định kỳ gia hạn lease. Nếu không gia hạn trong thời hạn, coordinator có thể xem worker đã mất và cấp lại partition.

Lease timeout phải cân bằng:
- Timeout ngắn: phục hồi nhanh nhưng dễ false positive khi GC pause hoặc network jitter.
- Timeout dài: giảm reassignment nhầm nhưng kéo dài thời gian phục hồi.

### 7.2. Fencing token

Giả sử worker A có epoch 10. A bị mất kết nối nhưng chưa dừng. Coordinator cấp partition cho worker B với epoch 11.

Nếu A quay lại và tiếp tục ghi state, chỉ dựa vào lease timeout là chưa đủ. State store phải từ chối mọi write có epoch thấp hơn epoch mới nhất đã được kích hoạt.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Worker A
    participant B as Worker B
    participant S as State store

    C->>A: Lease epoch 10
    A->>S: Commit with epoch 10
    S-->>A: Accepted
    Note over A: Mất kết nối, vẫn còn chạy
    C->>B: Reassign with epoch 11
    C->>S: Activate fencing epoch 11
    B->>S: Commit with epoch 11
    S-->>B: Accepted
    A->>S: Delayed commit with epoch 10
    S-->>A: Rejected as stale
~~~

Fencing token phải được kiểm tra ngay tại nơi ghi có thẩm quyền. Chỉ kiểm tra lease ở executor hoặc coordinator trước khi chạy không ngăn được tình huống quyền thay đổi ngay sau lần kiểm tra đó.

Trước khi gửi assignment cho owner mới, coordinator hoặc lease service phải công bố epoch mới cho state store/fencing registry. Sau đó, mọi commit của partition phải mang epoch này. Nếu worker cũ gửi epoch thấp hơn, backend từ chối write ngay cả khi worker đó vẫn đang chạy và không biết lease đã hết hiệu lực.

### 7.3. Lease và fencing giải quyết hai vấn đề khác nhau

- Lease giúp phát hiện owner có thể đã mất.
- Fencing token ngăn owner cũ tiếp tục ghi sau khi ownership mới được cấp.

Cả hai cần phối hợp. Nếu state store không hỗ trợ fencing hoặc conditional write, phải dùng một cơ chế khác để ngăn split-brain writer.

## 8. Checkpoint và ranh giới commit

Checkpoint biểu diễn một điểm mà runtime có thể phục hồi và tiếp tục xử lý. Với stateful dataflow, checkpoint thường cần gắn state với input position.

Một checkpoint có thể gồm:
- State snapshot hoặc changelog offset.
- Input offset/sequence cho từng partition.
- Watermark và window/timer state.
- Operator state.
- Schema/code version.
- Graph/job epoch.
- Metadata của source/sink transaction nếu có.

### 8.1. State và input offset phải nhất quán

Giả sử worker xử lý input tới offset 120.

Trong ví dụ này, checkpoint lưu next offset, tức vị trí đầu tiên chưa được xử lý. Nếu record cuối cùng đã xử lý là offset 120 thì next offset phải là 121.

Nếu commit offset 120 trước khi state được ghi:
- Worker crash.
- Lần chạy mới bắt đầu từ 121.
- State chỉ có dữ liệu tới 119.
- Record 120 bị mất khỏi kết quả.

Nếu state commit tới 120 nhưng offset chỉ lưu 119:
- Worker crash.
- Record 120 được replay.
- Nếu update không idempotent, state có thể bị cộng hai lần.

Vì vậy, state và offset cần được commit nguyên tử hoặc có protocol tương đương bảo đảm replay không làm sai kết quả.

### 8.2. Output sink là một ranh giới riêng

Ngay cả khi state và offset đã commit cùng nhau, output bên ngoài vẫn có thể chưa được ghi. Ví dụ:
- State store commit aggregate 100.
- Worker crash trước khi gửi aggregate tới database đích.

Nếu checkpoint báo hoàn tất mà output chưa được publish, downstream bị thiếu dữ liệu.

Các cách thường dùng:
- Transactional sink commit cùng checkpoint/barrier.
- Transactional outbox lưu output intent cùng state, rồi publisher gửi idempotently.
- Sink upsert theo key/version.
- At-least-once delivery kết hợp idempotency key.
- Commit protocol nhiều pha nếu hệ thống hỗ trợ.

Không nên tuyên bố exactly-once chỉ vì input offset và state được commit nguyên tử; phải tính cả output side effect.

## 9. Retry, replay và idempotency

Coordinator có thể retry task khi worker lỗi. Retry có thể chạy trên worker khác và từ checkpoint cũ hơn vị trí worker trước đã xử lý trong RAM.

Cần phân biệt:
- **Retry task:** chạy lại một assignment hoặc attempt.
- **Replay input:** đọc lại record đã đọc trước đó nhưng chưa commit.
- **Restore state:** nạp state từ checkpoint bền vững.
- **Duplicate output:** sink nhận lại cùng kết quả do retry hoặc timeout.
- **Stale writer:** executor cũ tiếp tục ghi sau reassignment.

Một task nên có identity ổn định và attempt riêng. Output nên có idempotency key như `(jobId, partitionId, inputRange, operatorVersion)` hoặc logical result key/version phù hợp.

### 9.1. At-least-once và exactly-once

| Semantics | Ý nghĩa | Điều cần xử lý |
| --- | --- | --- |
| At-most-once | Record không được xử lý lặp, nhưng có thể mất | Chỉ phù hợp khi mất dữ liệu được chấp nhận |
| At-least-once | Record được xử lý lại cho tới khi xác nhận | Sink/state update cần idempotency |
| Exactly-once | Hiệu ứng logic xuất hiện đúng một lần trong phạm vi contract | Cần transaction hoặc phối hợp state/offset/output |

Exactly-once không có nghĩa code chỉ được chạy một lần. Task có thể thực thi nhiều lần; điều quan trọng là các commit quan sát được không tạo hiệu ứng trùng hoặc mất.

## 10. Backpressure và giới hạn tài nguyên

Coordinator, executor và state store đều có thể trở thành điểm nghẽn khác nhau.

- Coordinator quá tải khi có quá nhiều task nhỏ hoặc heartbeat quá dày.
- Executor quá tải khi CPU, RAM, network hoặc in-flight work vượt capacity.
- State store quá tải khi read/write latency tăng, compaction chậm hoặc quota đầy.
- Sink quá tải khi không nhận output kịp.

### 10.1. Phân biệt các loại capacity

| Capacity | Thành phần chịu trách nhiệm | Tín hiệu |
| --- | --- | --- |
| Scheduling slots | Coordinator/executor pool | Số slot trống |
| CPU/memory | Executor | CPU utilization, heap, GC, queue depth |
| State I/O | State store | Read/write latency, pending compaction |
| Disk quota | State backend/storage | Bytes used, free space, write failures |
| Network | Executor/transport | Throughput, retransmit, queue depth |
| Sink throughput | Output system | Commit latency, throttling, error rate |

### 10.2. Điều tiết theo capacity thực

Executor có thể báo số slot và mức tải. State store có thể trả backpressure/throttle khi write queue đầy. Source có thể giảm demand hoặc pause partition.

Không nên chỉ tăng task parallelism khi bottleneck nằm ở state store; làm vậy có thể khiến nhiều worker cùng tạo thêm write contention. Coordinator cần dựa vào nhiều tín hiệu để quyết định scale, pause hoặc reschedule.

### 10.3. Buffer không thay thế backpressure

Nếu producer liên tục nhanh hơn consumer, queue sẽ tăng cho tới khi hết RAM/disk. Coordinator có thể phân phối lại partition, nhưng nếu tổng capacity của cluster không đổi, reassignment không giải quyết được overload kéo dài. Cần giảm admission, tăng consumer capacity hoặc áp dụng policy từ chối/dropping theo contract.

## 11. High availability của coordinator

Coordinator là thành phần control plane quan trọng. Nếu chỉ có một coordinator và nó chết, executor có thể vẫn xử lý phần đang chạy, nhưng việc schedule/recovery/scale có thể bị đình trệ.

Các mô hình thường gặp:
- Active/standby với leader election.
- Replicated metadata store và coordinator stateless tương đối.
- Consensus-backed leadership/lease.
- Sharded coordinators theo job hoặc resource domain.

### 11.1. Leader epoch và split brain

Khi coordinator leader cũ mất kết nối nhưng vẫn chạy, leader mới có thể được bầu. Nếu cả hai cùng ra assignment, worker hoặc state store có thể nhận lệnh mâu thuẫn.

Cần:
- Leader epoch tăng đơn điệu.
- Metadata write có compare-and-set/consensus.
- Assignment mang epoch.
- Executor bỏ lệnh từ leader epoch cũ.
- State store hoặc lease service từ chối fencing token cũ.

### 11.2. Coordinator restart

Sau restart, coordinator khôi phục:
- Job topology/version.
- Task state và attempt.
- Assignment/lease còn hiệu lực.
- Checkpoint references.
- Retry policy và pending recovery actions.

Nó cần đối chiếu metadata với commit thực tế trong state store. Heartbeat cuối cùng chỉ là tín hiệu liveness; checkpoint/commit record mới là bằng chứng về dữ liệu đã bền vững.

## 12. Failure matrix: ai phát hiện và ai phục hồi?

| Sự cố | Ai phát hiện trước? | Hành động chính |
| --- | --- | --- |
| Executor process chết | Coordinator qua heartbeat/runtime | Thu hồi lease, retry từ checkpoint |
| Executor mất coordinator nhưng còn state access | Executor và coordinator | Không gia hạn lease; fencing ngăn stale commit |
| Coordinator chết | HA/leader election | Leader mới phục hồi metadata và đối chiếu lease |
| State store unavailable | Executor/backend health | Retry có backoff, pause input, không ACK commit thất bại |
| State store trả version conflict | State store | Từ chối commit cũ; coordinator reschedule/reconcile |
| Output sink timeout | Executor/sink | Retry idempotently hoặc khôi phục transaction |
| Network partition giữa worker | Runtime/coordinator | Xác định ownership, tránh hai writer |
| Checkpoint file hỏng | Restore service/state backend | Dùng replica/backup hoặc fail rõ ràng |
| Disk quota đầy | State backend | Throttle/reject, cleanup an toàn, cảnh báo |
| Worker cũ quay lại | State store khi commit | Từ chối fencing epoch cũ |

Nguyên tắc chung: thành phần phát hiện lỗi không nhất thiết là thành phần có quyền quyết định kết quả commit. Coordinator có thể quyết định retry; state store vẫn phải tự bảo vệ tính đúng đắn của write.

## 13. Ví dụ Java 17: ranh giới giữa coordinator, executor và state store

Ví dụ sau tập trung vào giao kèo giữa ba thành phần:
- Coordinator cấp assignment và theo dõi lease.
- Executor khôi phục state, chạy task logic và gửi commit.
- State store kiểm tra fencing epoch và expected version trước khi ghi state cùng input offset.

Đây là skeleton minh họa trong một JVM. Nó không cài đặt network protocol, consensus, transaction với sink hoặc storage engine production.

TaskLogic trong ví dụ nên là phép biến đổi xác định từ assignment và snapshot sang StateUpdate. Không thực hiện side effect bên ngoài trực tiếp trong hàm này; output intent cần đi qua transactional sink, outbox hoặc cơ chế idempotent riêng.

~~~java
import java.util.Map;
import java.util.Objects;

public final class DistributedTaskRunner {
    public record TaskAssignment(
        String taskId,
        String partitionId,
        int attempt,
        long leaseEpoch,
        long expectedStateVersion,
        long fromOffset
    ) {}

    public record StateSnapshot(
        long version,
        long nextOffset,
        Map<String, Long> counters
    ) {
        public StateSnapshot {
            counters = Map.copyOf(counters);
        }
    }

    public record StateUpdate(
        long nextOffset,
        Map<String, Long> counters
    ) {
        public StateUpdate {
            counters = Map.copyOf(counters);
        }
    }

    public record CommitResult(
        boolean accepted,
        StateSnapshot snapshot,
        String reason
    ) {}

    public interface Coordinator {
        boolean isLeaseCurrent(String taskId, long leaseEpoch);

        void reportStarted(String taskId, int attempt);

        void reportStateCommitted(
            String taskId,
            long stateVersion,
            long nextOffset
        );

        void requestReschedule(String taskId, String reason);

        void reportFailed(
            String taskId,
            int attempt,
            String errorType
        );
    }

    public interface StateStore {
        StateSnapshot load(String partitionId);

        // Backend phải kiểm tra fencing token và expected version,
        // đồng thời bảo đảm nextOffset tăng đơn điệu khi commit.
        CommitResult commit(
            String partitionId,
            long leaseEpoch,
            long expectedVersion,
            StateUpdate update
        );
    }

    @FunctionalInterface
    public interface TaskLogic {
        StateUpdate process(
            TaskAssignment assignment,
            StateSnapshot restoredState
        ) throws Exception;
    }

    public static final class WorkerExecutor {
        private final Coordinator coordinator;
        private final StateStore stateStore;
        private final TaskLogic taskLogic;

        public WorkerExecutor(
                Coordinator coordinator,
                StateStore stateStore,
                TaskLogic taskLogic) {
            this.coordinator = Objects.requireNonNull(coordinator);
            this.stateStore = Objects.requireNonNull(stateStore);
            this.taskLogic = Objects.requireNonNull(taskLogic);
        }

        public void execute(TaskAssignment assignment) {
            if (!coordinator.isLeaseCurrent(
                    assignment.taskId(), assignment.leaseEpoch())) {
                return;
            }

            coordinator.reportStarted(
                assignment.taskId(), assignment.attempt()
            );

            try {
                StateSnapshot restored =
                    stateStore.load(assignment.partitionId());

                if (restored.version()
                        != assignment.expectedStateVersion()
                    || restored.nextOffset() != assignment.fromOffset()) {
                    coordinator.requestReschedule(
                        assignment.taskId(),
                        "Checkpoint version or input offset changed"
                    );
                    return;
                }

                StateUpdate update =
                    taskLogic.process(assignment, restored);

                if (update.nextOffset() < restored.nextOffset()) {
                    throw new IllegalStateException(
                        "Input offset must be monotonic"
                    );
                }

                // Đây chỉ là pre-check. Ownership có thể đổi ngay sau đó.
                if (!coordinator.isLeaseCurrent(
                        assignment.taskId(), assignment.leaseEpoch())) {
                    return;
                }

                // Fencing token và version phải được kiểm tra tại store.
                CommitResult result = stateStore.commit(
                    assignment.partitionId(),
                    assignment.leaseEpoch(),
                    restored.version(),
                    update
                );

                if (!result.accepted()) {
                    coordinator.requestReschedule(
                        assignment.taskId(), result.reason()
                    );
                    return;
                }

                coordinator.reportStateCommitted(
                    assignment.taskId(),
                    result.snapshot().version(),
                    result.snapshot().nextOffset()
                );
            } catch (Exception failure) {
                coordinator.reportFailed(
                    assignment.taskId(),
                    assignment.attempt(),
                    failure.getClass().getSimpleName()
                );
            }
        }
    }
}
~~~

### 13.1. Ý nghĩa của các trường trong assignment

- `taskId`: định danh task logic.
- `partitionId`: phạm vi state/input mà task sở hữu.
- `attempt`: lần thử hiện tại; retry có thể tăng attempt.
- `leaseEpoch`: fencing token do control plane cấp.
- `expectedStateVersion`: version state mà executor dự kiến phục hồi.
- `fromOffset`: vị trí input phải bắt đầu sau checkpoint.

Assignment là contract giữa coordinator và executor. Nếu checkpoint đã thay đổi trước khi executor bắt đầu, executor yêu cầu reschedule/reconcile thay vì tự suy đoán vị trí mới.

### 13.2. Vì sao kiểm tra lease hai lần?

Lần kiểm tra đầu ngăn executor nhận task đã stale. Lần kiểm tra trước commit giảm công việc vô ích nếu lease đã mất trong lúc xử lý.

Tuy nhiên, cả hai lần kiểm tra đều có thể gặp race: lease có thể đổi ngay sau pre-check. Vì vậy `StateStore.commit` phải tự kiểm tra fencing token tại thời điểm ghi. Đây là lớp bảo vệ cuối cùng.

### 13.3. State và offset commit cùng nhau

Trong ví dụ, state store commit `StateUpdate` với `nextOffset` bằng một thao tác nguyên tử. Nếu không thể commit cùng nhau, backend cần write-ahead log, transaction hoặc replay/idempotency protocol tương đương.

Ví dụ chưa commit output sink. Trong hệ thống thực, output cần transaction theo checkpoint, outbox hoặc idempotent upsert. Chỉ sau khi protocol output đạt trạng thái an toàn, coordinator mới nên ghi nhận task/job hoàn tất.

### 13.4. Điều gì xảy ra nếu worker chết?

- Chết trước state commit: lần chạy mới nạp checkpoint cũ và replay input.
- Chết sau state commit nhưng trước báo coordinator: coordinator đối chiếu state version/offset rồi reconcile, không chạy mù từ offset cũ.
- Worker cũ quay lại sau reassignment: state store từ chối commit với fencing epoch cũ.
- Commit gặp version conflict: coordinator reschedule hoặc reconcile theo checkpoint mới.

## 14. Những quyết định kiến trúc cần ghi thành contract

Ranh giới chỉ hữu ích khi được thể hiện trong API và protocol, không chỉ nằm trong sơ đồ.

| Contract | Câu hỏi cần trả lời |
| --- | --- |
| Assignment | Task sở hữu partition/key range nào? |
| Ownership | Ai có quyền ghi partition tại một thời điểm? |
| Lease | Khi nào lease hết hạn và gia hạn ra sao? |
| Fencing | Backend từ chối stale writer như thế nào? |
| Checkpoint | Bao gồm state, offset, timer và watermark nào? |
| Commit | State và input offset được ghi nguyên tử không? |
| Output | Sink transaction, outbox hay idempotency key? |
| Retry | Attempt mới bắt đầu từ checkpoint nào? |
| Cancellation | Task cũ dừng và giải phóng resource ra sao? |
| Schema | State cũ được migrate hoặc đọc tương thích thế nào? |
| Backpressure | Executor/store báo capacity và throttle ra sao? |
| Recovery | Khi mất checkpoint hoặc replica, dùng nguồn nào? |

Các contract này cần version hóa. Thay đổi cách serialize state hoặc cách diễn giải offset có thể làm checkpoint cũ không còn đọc được; rollout cần có migration hoặc compatibility window.

## 15. Quan sát và chẩn đoán theo từng ranh giới

Đừng gom mọi lỗi thành “task failed”. Metric và log nên cho biết lỗi nằm ở control plane, execution plane hay state plane.

| Thành phần | Metric/log hữu ích |
| --- | --- |
| Coordinator | Scheduling latency, pending tasks, assignment churn, lease expiry, leader epoch |
| Executor | Active tasks, CPU/heap, GC pause, input lag, queue depth, task duration |
| State store | Read/write latency, commit conflicts, checkpoint age, restore duration, bytes used |
| Network | RPC latency, reconnect, retry, partition errors |
| Output sink | Commit latency, duplicate/stale writes, transaction aborts, pending outbox |

Nên gắn các ID có ích vào structured log/trace:
- jobId, stageId, taskId.
- partitionId, attempt.
- leaseEpoch, graphVersion.
- checkpointId, stateVersion.
- inputOffset hoặc offset range.

Tránh biến các ID có cardinality lớn thành metric label. Dùng trace/log để tra cứu từng task và partition.

### 15.1. Một số dấu hiệu chẩn đoán

- Pending task tăng nhưng executor còn slot: xem scheduler constraints, locality hoặc dependency chưa hoàn tất.
- Task liên tục bị reassignment: xem heartbeat timeout, GC pause, network jitter và lease duration.
- Executor chạy nhanh nhưng checkpoint chậm: xem state store write latency, compaction hoặc checkpoint size.
- State commit thành công nhưng output lag tăng: xem sink transaction/outbox publisher.
- Commit conflict tăng: xem ownership churn, concurrent writer hoặc checkpoint stale.
- Coordinator CPU cao: xem số task quá nhỏ, heartbeat quá dày và metadata write amplification.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coordinator xử lý từng record | Control plane thành bottleneck | Giao task/partition, xử lý data trên executor |
| Dùng metadata store làm application state store | Metadata phình lớn và khó phục hồi | Tách orchestration metadata khỏi keyed state |
| Xem RAM executor là durable | Mất state khi worker chết | Checkpoint/changelog ở state backend |
| Coordinator tự kết luận state đã commit từ heartbeat | Báo hoàn tất sai | Đối chiếu commit record/version |
| Chỉ kiểm tra lease ở worker | Stale writer vẫn có thể ghi | Fencing tại state store |
| Không gắn offset với state | Replay gây mất hoặc cộng trùng | Commit state và offset cùng protocol |
| Exactly-once chỉ ở source | Output side effect vẫn trùng/mất | Transaction, outbox hoặc idempotent sink |
| Retry cùng assignment cũ vô hạn | Lặp conflict và tải tăng | Cấp attempt/lease mới và reconcile checkpoint |
| Reassign ngay khi heartbeat trễ ngắn | Ownership churn | Timeout có xét pause/jitter và fencing |
| Một state partition có nhiều writer không kiểm soát | Lost update | Single-writer ownership hoặc atomic concurrency control |
| Cleanup checkpoint quá sớm | Không còn điểm phục hồi | Retention theo recovery/backup contract |
| Tăng parallelism khi state store nghẽn | Tăng contention | Scale đúng bottleneck và áp dụng backpressure |

## 17. Bài tập tự luyện

**Bài 1 — Phân loại dữ liệu.**

Một hệ thống lưu task status, lease owner, số dư tài khoản và input offset đã commit. Hãy xác định dữ liệu nào thuộc orchestration metadata và dữ liệu nào thuộc state plane.

*Gợi ý:* Task status/lease owner thuộc control plane; số dư và offset/checkpoint thuộc state plane hoặc checkpoint service.

**Bài 2 — Worker cũ quay lại.**

Worker A có epoch 7. Coordinator đã cấp worker B epoch 8. Vì sao state store phải từ chối write của A dù A vẫn nghĩ lease của mình còn hiệu lực?

*Gợi ý:* Network partition hoặc pause có thể khiến A không biết lease đã đổi. Fencing token được kiểm tra tại nơi ghi để ngăn stale writer.

**Bài 3 — Commit sai thứ tự.**

Input đã xử lý tới offset 50. Nếu offset được commit trước state, điều gì xảy ra khi worker crash ngay sau đó?

*Gợi ý:* Lần chạy mới có thể bỏ qua offset 50 trong khi state chưa chứa hiệu ứng của record đó.

**Bài 4 — State commit trước output.**

State và offset đã commit, nhưng worker chết trước khi publish output. Cần cơ chế nào để downstream không bị thiếu kết quả?

*Gợi ý:* Transactional sink, outbox hoặc protocol publish idempotent gắn với checkpoint.

**Bài 5 — Coordinator mất kết nối.**

Executor còn xử lý được input nhưng không renew được lease. Executor nên tiếp tục ghi state vô thời hạn không?

*Gợi ý:* Không. Khi lease hết hiệu lực, nó phải dừng commit; fencing token bảo vệ state khi coordinator cấp owner mới.

**Bài 6 — State store chậm.**

Executor còn CPU nhưng commit latency tăng mạnh và queue state update lớn dần. Có nên tăng số executor ngay không?

*Gợi ý:* Không trước khi xác định bottleneck. Tăng worker có thể tăng contention; cần throttle/backpressure hoặc mở rộng state backend.

**Bài 7 — Coordinator restart.**

Coordinator khởi động lại và thấy task metadata là RUNNING, nhưng executor không còn heartbeat. Những dữ liệu nào cần đối chiếu trước khi retry?

*Gợi ý:* Lease/epoch, checkpoint ID, state version, committed input offset và output commit status.

## Kết luận

**Coordinator** quản lý topology, assignment, lease, task lifecycle và quyết định phục hồi. **Executor** thực thi task trong phạm vi ownership được cấp, xử lý input và phối hợp state/output commit. **State store** giữ application state, checkpoint và input position theo durability/consistency contract. Metadata điều phối cần được tách khỏi state nghiệp vụ để mỗi thành phần có thể mở rộng và phục hồi theo trách nhiệm riêng.

Ranh giới quan trọng nhất nằm ở commit: coordinator có thể cấp quyền và yêu cầu retry, nhưng state store phải kiểm tra version/fencing token tại nơi ghi; executor chỉ báo hoàn tất sau khi state và output đạt protocol commit đã định. Khi kết hợp lease, fencing, checkpoint, idempotency và backpressure, hệ thống có thể phục hồi task mà không để worker cũ ghi đè state hoặc biến retry thành mất dữ liệu và duplicate side effect.
