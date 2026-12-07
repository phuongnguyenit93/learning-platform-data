# Đọc log khôi phục, checkpoint và phát lại nguồn

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt application log, recovery log, audit log và durable source/event log.
- Giải thích vai trò của checkpoint trong khôi phục dataflow state.
- Hiểu vì sao checkpoint cần ghép operator state với source position tại cùng một mốc nhất quán.
- Đọc manifest checkpoint, source offset, partition và operator state metadata.
- Mô tả trình tự khôi phục từ checkpoint gần nhất đã hoàn tất.
- Phân biệt replay sau checkpoint, replay toàn bộ và backfill có chủ đích.
- Nhận diện nguy cơ mất dữ liệu, duplicate và sai thứ tự khi replay.
- Phân biệt at-most-once, at-least-once và exactly-once processing.
- Thiết kế sink idempotent hoặc transactional để xử lý retry/replay an toàn.
- Dùng log, metric, trace và recovery timeline để điều tra sự cố.
- Kiểm thử checkpoint, restore, replay, schema evolution và partial failure.

Trong **Dataflow Programming**, một pipeline có thể chạy liên tục trong nhiều giờ hoặc nhiều ngày. Khi một worker, executor hoặc cả process gặp lỗi, hệ thống cần biết phần dữ liệu nào đã được xử lý, state nào đã được cập nhật và nguồn phải đọc tiếp từ đâu. Nếu không lưu lại thông tin này nhất quán, việc khởi động lại có thể bỏ sót record hoặc xử lý lặp.

Checkpoint lưu một snapshot có thể khôi phục của pipeline tại một mốc logic. Với dataflow có state, snapshot thường cần chứa cả state của operator và vị trí đọc của source. Sau khi restore, runtime khôi phục state rồi phát lại dữ liệu từ vị trí đã ghi trong checkpoint. Cơ chế này cho phép tiếp tục xử lý mà không phải bắt đầu lại toàn bộ nguồn.

Cần phân biệt hai loại log:

- **Operational/recovery logs** ghi lại điều gì đã xảy ra trong runtime: checkpoint bắt đầu/kết thúc, restore, lỗi, retry, executor mất kết nối và replay range.
- **Durable source/event logs** giữ dữ liệu đầu vào có thể đọc lại, chẳng hạn partition log của broker hoặc event store.

Log vận hành giúp chẩn đoán; durable source log cung cấp dữ liệu để replay. Một dòng log ứng dụng thông thường không thể thay thế checkpoint hoặc nguồn dữ liệu bền vững.

## 1. Bốn loại log thường gặp

| Loại | Mục đích | Ví dụ |
| --- | --- | --- |
| Application log | Giải thích hành vi của code và lỗi | Bắt đầu xử lý order, validation failed |
| Recovery log | Ghi lại tiến trình checkpoint, restore và replay | Checkpoint 42 completed, restored from 42 |
| Audit log | Ghi lại hành động cần truy vết theo nghiệp vụ/bảo mật | Ai thay đổi cấu hình, ai replay một khoảng dữ liệu |
| Durable source/event log | Lưu dữ liệu đầu vào để consumer đọc lại | Kafka topic partition, event store, append-only log |

### 1.1. Application log

Application log mô tả sự kiện trong code: nhận record, gọi service, chuyển trạng thái, phát hiện lỗi. Log này hữu ích để hiểu một event đi qua node nào, nhưng không nhất thiết được ghi bền vững hoặc theo thứ tự đủ để phục hồi state.

Không nên cố dùng log text để dựng lại state nghiệp vụ nếu hệ thống không thiết kế log đó như một event store có schema, ordering, retention và replay contract rõ ràng.

### 1.2. Recovery log

Recovery log ghi lại vòng đời checkpoint và quá trình khôi phục:

- checkpoint được trigger lúc nào.
- checkpoint ID và loại snapshot.
- checkpoint hoàn tất hay thất bại.
- state size và source offsets đã chụp.
- checkpoint nào được chọn khi restore.
- operator state nào được khôi phục.
- source bắt đầu đọc lại từ position nào.
- replay kết thúc ở đâu.
- sink commit hoặc deduplication xử lý ra sao.

### 1.3. Audit log

Replay thủ công, thay đổi retention hoặc khôi phục từ checkpoint cũ có thể ảnh hưởng dữ liệu nghiệp vụ. Audit log nên ghi người/automation khởi tạo, lý do, phạm vi, thời điểm, approval reference nếu có và kết quả. Không ghi payload nhạy cảm không cần thiết.

### 1.4. Durable source log

Durable source log cần giữ dữ liệu đủ lâu để hệ thống có thể replay theo checkpoint hoặc theo yêu cầu backfill. Cần biết retention, compaction, partitioning, ordering, schema và quyền đọc lại.

Nếu source đã xóa record cũ trước khi checkpoint cần chúng được xử lý, recovery không thể tái tạo dữ liệu chỉ từ offset. Retention phải lớn hơn hoặc tương thích với recovery window và chính sách backfill.

## 2. Checkpoint lưu điều gì?

Một checkpoint nhất quán của dataflow có state thường chứa:

- State của từng stateful operator.
- Source position/offset của từng partition hoặc split.
- Metadata nhận diện operator và topology.
- Schema/version cần để giải mã state.
- Metadata của timer, watermark hoặc event-time state nếu runtime sử dụng.
- Tham chiếu đến state files/objects và checksum/metadata cần xác minh.
- Checkpoint ID, thời điểm tạo và trạng thái hoàn tất.

```mermaid
flowchart TD
    SOURCE["Source partitions and offsets"] --> SNAP["Consistent checkpoint"]
    STATE["Operator state"] --> SNAP
    TIMER["Timers / watermark state"] --> SNAP
    TOPO["Topology and schema metadata"] --> SNAP
    SNAP --> STORE["Durable checkpoint storage"]
    STORE --> RESTORE["Restore state and source positions"]
    RESTORE --> REPLAY["Replay records after checkpoint"]
```

### 2.1. Source position

Với nguồn chia partition, mỗi partition có position riêng. Không thể chỉ lưu một offset toàn cục nếu các partition tiến triển độc lập.

Ví dụ:

| Partition | Position được lưu |
| --- | ---: |
| orders-0 | 1050 |
| orders-1 | 980 |
| orders-2 | 1124 |

Phải ghi rõ semantics của position: offset tiếp theo cần đọc hay offset cuối đã xử lý. Chọn một cách biểu diễn và dùng nhất quán trong log, checkpoint và replay tool.

Trong ví dụ của bài, `nextOffset` là vị trí của record tiếp theo cần đọc. Nếu checkpoint ghi `nextOffset = 1050`, replay bắt đầu tại 1050. Với API dùng lastProcessedOffset, phải chuyển đổi cẩn thận và tránh cộng/trừ sai một đơn vị.

### 2.2. Operator state

State có thể là:

- Tổng hợp đang chạy như count, sum hoặc accumulator.
- Window state và event-time timer.
- Join state hoặc keyed state.
- Deduplication state.
- Sequence number, watermark hoặc progress marker.
- Buffer nội bộ mà semantics của runtime yêu cầu snapshot.

Nếu chỉ restore source offset mà không restore operator state, pipeline có thể đọc tiếp từ đúng record nhưng tính kết quả từ state rỗng hoặc state cũ.

### 2.3. Topology và operator identity

Runtime cần ghép state snapshot với đúng operator khi restore. Thay đổi graph, operator ID, key schema hoặc partitioning có thể làm state cũ không tương thích.

Một checkpoint có thể không restore được nếu:

- Operator đã bị xóa hoặc đổi identity.
- State schema không còn tương thích.
- Parallelism/key-group mapping thay đổi mà runtime không hỗ trợ rescale.
- Serializer hoặc class version thay đổi không có migration.

Trước khi triển khai thay đổi topology, cần biết runtime hỗ trợ state migration/savepoint/rescaling ở mức nào.

### 2.4. Checkpoint phải là snapshot nhất quán

Giả sử source position được lưu ở offset 100 nhưng operator state đã phản ánh đến offset 110. Khi restore, pipeline có thể đọc lại 100–110 và xử lý trùng. Ngược lại, nếu position được lưu là 111 nhưng state chỉ phản ánh đến 100, record 101–110 có thể bị bỏ qua.

Vì vậy, source position và operator state phải đại diện cùng một mốc logic. Nhiều stream processor dùng checkpoint barrier hoặc cơ chế snapshot tương đương để tạo consistent cut trên graph. Chi tiết barrier alignment, unaligned checkpoint và state backend phụ thuộc runtime.

### 2.5. Checkpoint đang chạy không phải checkpoint đã hoàn tất

Checkpoint có thể được trigger nhưng thất bại giữa chừng. Chỉ checkpoint được đánh dấu completed/committed theo contract của runtime mới nên được xem là restore point hợp lệ. File tạm hoặc state handle chưa commit có thể không đầy đủ.

## 3. Checkpoint, snapshot, savepoint và backup

Các từ này có thể được dùng gần nhau nhưng mục đích khác nhau:

| Khái niệm | Mục đích điển hình |
| --- | --- |
| Checkpoint | Khôi phục tự động từ failure trong vận hành |
| Snapshot | Ảnh chụp state tại một thời điểm; nghĩa rộng tùy hệ thống |
| Savepoint | Snapshot được tạo/quản lý có chủ đích để nâng cấp, di chuyển hoặc dừng/khởi động lại theo runtime hỗ trợ |
| Backup | Bản sao bảo vệ dữ liệu/state trước mất mát hoặc lỗi storage |

Tên gọi và semantics cụ thể khác nhau giữa Flink, Spark Structured Streaming và các engine khác. Không giả định mọi engine có savepoint hoặc cùng một định dạng checkpoint.

### 3.1. Checkpoint không thay thế source retention

Checkpoint giữ state cần restore. Nó không nhất thiết chứa toàn bộ raw input. Nếu cần replay, nguồn phải còn dữ liệu từ vị trí đã lưu đến vị trí hiện tại.

### 3.2. Checkpoint không phải backup duy nhất

Checkpoint thường được tối ưu cho recovery của job/runtime. Backup cần xét durability, replication, retention, restore test và khả năng đọc trong tình huống mất cả cluster/storage gốc.

### 3.3. Tần suất checkpoint

Checkpoint quá thưa:

- Recovery phải replay nhiều dữ liệu.
- Restart lâu hơn.
- Có thể vượt source retention nếu downtime kéo dài.

Checkpoint quá dày:

- Tăng I/O và CPU.
- Tăng tải lên state backend/object storage.
- Có thể làm tăng barrier/alignment overhead.
- Có thể tạo nhiều checkpoint đang chờ hoàn tất.

Chọn chu kỳ dựa trên recovery time objective (RTO), recovery point objective (RPO), throughput, state size và khả năng của storage. Đo thời gian checkpoint thực tế thay vì chỉ cấu hình một khoảng cố định.

## 4. Trình tự khôi phục từ checkpoint

Một recovery flow tổng quát:

1. Phát hiện job/worker thất bại hoặc cần restart.
2. Ngừng hoặc cô lập execution attempt cũ để tránh hai bản cùng ghi sink.
3. Tìm checkpoint completed gần nhất còn hợp lệ.
4. Xác minh checkpoint metadata, state handles, schema và topology compatibility.
5. Khôi phục operator state.
6. Khôi phục source positions theo từng partition/split.
7. Khởi động lại graph và kết nối source/sink.
8. Replay record từ checkpoint position.
9. Commit state/output theo delivery contract.
10. Xác nhận job ổn định và ghi recovery completion.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant CP as Checkpoint Store
    participant S as Source
    participant O as Operators
    participant K as Sink
    C->>CP: Find latest completed checkpoint
    CP-->>C: State handles and source positions
    C->>O: Restore operator state
    C->>S: Seek each partition to saved position
    S-->>O: Replay records
    O->>K: Process and commit output
    O-->>C: Recovery progress
    C->>CP: Record recovery completion
```

### 4.1. Chọn checkpoint hợp lệ

Checkpoint mới nhất chưa chắc là checkpoint hợp lệ nếu metadata/state file thiếu hoặc checksum sai. Recovery phải dùng checkpoint đã hoàn tất và vượt qua kiểm tra integrity/compatibility.

Nếu checkpoint mới nhất hỏng, runtime có thể thử checkpoint cũ hơn theo policy. Cần log rõ checkpoint bị bỏ qua và nguyên nhân.

### 4.2. Restore state trước khi replay

Source position chỉ có ý nghĩa khi operator state tương ứng đã được restore. Nếu source phát record trước khi state được khôi phục xong, pipeline có thể xử lý record bằng state sai.

Runtime thường điều phối restore trước khi cho graph tiếp tục processing. Với custom pipeline, phải thiết kế lifecycle tương đương.

### 4.3. Replay range

Nếu checkpoint ghi nextOffset 1050 và source hiện có end offset 1300, range cần replay là [1050, 1300) theo quy ước half-open. Cần ghi rõ:

- start inclusive hay exclusive.
- end inclusive hay exclusive.
- source partition.
- offset bị compacted/expired.
- dữ liệu mới tiếp tục đến trong khi replay.

Không nên dùng cụm “replay từ offset 1050” nếu chưa định nghĩa semantics của offset.

### 4.4. Recovery hoàn tất khi nào?

Restore state thành công không đồng nghĩa replay đã bắt kịp realtime. Cần phân biệt:

- Restore completed: state đã nạp.
- Source resumed: consumer đã bắt đầu đọc.
- Replay in progress: còn backlog cần xử lý.
- Caught up: consumer lag đạt ngưỡng mục tiêu.
- Recovery completed: pipeline đáp ứng tiêu chí ổn định đã định nghĩa.

## 5. Phát lại nguồn (source replay)

Replay là đọc lại record từ một vị trí trước đó. Nó có thể diễn ra tự động sau recovery hoặc được chủ động thực hiện để sửa dữ liệu/backfill.

### 5.1. Replay sau checkpoint

Runtime restore source position từ checkpoint và đọc lại mọi record chưa được phản ánh trong snapshot. Đây là đường recovery phổ biến.

### 5.2. Replay toàn bộ nguồn

Replay từ đầu có thể dùng để tái tạo state hoặc kiểm tra logic mới. Nó chỉ khả thi nếu source còn lưu đủ dữ liệu và pipeline có thể xử lý lại trong giới hạn thời gian/tài nguyên.

### 5.3. Backfill có chủ đích

Backfill chạy một khoảng dữ liệu lịch sử để sửa output hoặc tính lại một bảng. Backfill nên có job ID, source range, sink destination/version và policy commit riêng. Không nên tùy tiện rewind consumer production đang chạy.

### 5.4. Dead-letter replay

Record bị reject hoặc chuyển dead-letter queue có thể được sửa rồi phát lại. Cần giữ original event ID, failure reason, schema version và replay attempt. Nếu sửa payload, phải ghi lại lineage/audit để phân biệt original và corrected event.

### 5.5. Replay cần source có thể đọc lại

Replay không thể khôi phục dữ liệu đã bị xóa khỏi source nếu không có bản lưu khác. Kiểm tra retention, compaction, tombstone, access policy và khả năng đọc offset cũ.

## 6. Delivery semantics khi khôi phục

Ba khái niệm thường gặp:

| Semantics | Hành vi | Rủi ro |
| --- | --- | --- |
| At-most-once | Record có thể được bỏ qua để tránh xử lý lại | Mất dữ liệu |
| At-least-once | Record được retry/replay đến khi xử lý được theo contract | Có thể xử lý lặp |
| Exactly-once | Mỗi record ảnh hưởng state/output đúng một lần theo phạm vi được bảo đảm | Cần phối hợp snapshot, source và sink |

### 6.1. At-most-once

Nếu source position được commit trước khi state/output được commit, process có thể crash ở giữa và record bị bỏ qua khi restart. Cách này tránh duplicate nhưng có thể mất dữ liệu.

### 6.2. At-least-once

Nếu source position chỉ được tiến lên sau khi xử lý thành công, crash trước khi commit position có thể khiến record được đọc lại. Sink cần chịu được duplicate hoặc application phải deduplicate.

### 6.3. Exactly-once có phạm vi

Một runtime có thể bảo đảm exactly-once cho state nội bộ trong checkpoint protocol, nhưng điều đó không tự động bảo đảm mọi HTTP call, email, payment hoặc database ngoài chỉ xảy ra một lần.

Exactly-once end-to-end thường cần phối hợp:

- Snapshot nhất quán giữa source position và operator state.
- Replay xác định được.
- Sink transaction hoặc idempotency/deduplication.
- Commit protocol xử lý failure giữa prepare và commit.
- Stable event identity.

### 6.4. Retry không đồng nghĩa với exactly-once

Retry làm tăng khả năng hoàn tất nhưng cũng có thể lặp side effect. Một request timeout có thể đã được server xử lý. Caller không biết outcome không có nghĩa server chưa thực hiện.

### 6.5. Idempotent sink

Sink idempotent bảo đảm xử lý lại cùng event identity không tạo thêm effect. Một cách phổ biến là ghi processed-event ID và cập nhật business state trong cùng transaction có unique constraint.

Nếu sink là external API, dùng idempotency key do provider hỗ trợ hoặc outbox/saga/reconciliation. Không chỉ lưu dedup key ở bộ nhớ process vì key sẽ mất khi restart.

## 7. Ví dụ về checkpoint manifest và replay range

Checkpoint manifest nên mô tả rõ ID, topology/schema version, operator state và next offset theo từng partition.

Ví dụ JSON minh họa:

```json
{
  "checkpointId": 42,
  "createdAt": "2026-12-06T08:15:00Z",
  "topologyVersion": "orders-v3",
  "stateSchemaVersion": 5,
  "operatorState": {
    "aggregate-by-customer": "state/42/aggregate.bin",
    "deduplicate-orders": "state/42/dedup.bin"
  },
  "sourcePositions": {
    "orders-0": { "nextOffset": 1050 },
    "orders-1": { "nextOffset": 980 },
    "orders-2": { "nextOffset": 1124 }
  },
  "status": "COMPLETED"
}
```

Đây là schema minh họa, không phải định dạng checkpoint chung của mọi engine. Không tự chỉnh sửa manifest checkpoint do runtime quản lý.

### 7.1. Tạo replay plan có kiểm tra

```java
import java.util.Map;
import java.util.Objects;

public class ReplayPlanner {
    record Partition(String topic, int partition) {}

    record ReplayRange(
        Partition partition,
        long startInclusive,
        long endExclusive
    ) {
        ReplayRange {
            Objects.requireNonNull(partition);
            if (startInclusive < 0 || endExclusive < startInclusive) {
                throw new IllegalArgumentException("Invalid replay range");
            }
        }
    }

    static ReplayRange plan(
        Partition partition,
        long checkpointNextOffset,
        long sourceEndOffset
    ) {
        return new ReplayRange(
            partition,
            checkpointNextOffset,
            sourceEndOffset
        );
    }

    public static void main(String[] args) {
        Partition partition = new Partition("orders", 0);
        ReplayRange range = plan(partition, 1050, 1300);

        System.out.println(
            range.partition() + ": ["
                + range.startInclusive() + ", "
                + range.endExclusive() + ")"
        );
    }
}
```

Kết quả:

```text
Partition[topic=orders, partition=0]: [1050, 1300)
```

ReplayPlanner chỉ minh họa cách biểu diễn range. Production cần kiểm tra checkpoint đã completed, partition còn tồn tại, offset nằm trong retention, topology tương thích và quyền replay.

### 7.2. Kiểm tra checkpoint manifest trước restore

Các điều kiện nên xác minh:

- Checkpoint ID duy nhất và status completed.
- Tất cả state reference tồn tại.
- Checksum/metadata integrity hợp lệ.
- Mỗi source partition có position.
- Position không âm và không vượt source end theo contract.
- Topology/operator identity tương thích.
- State schema version có migration nếu cần.
- Checkpoint storage có thể truy cập từ worker sẽ restore.

## 8. Structured recovery logs

Recovery log nên có field ổn định để truy vấn theo job/checkpoint/partition. Ví dụ:

```json
{
  "event": "checkpoint_restore_started",
  "job": "orders-enrichment",
  "attempt": 7,
  "checkpointId": 42,
  "checkpointCreatedAt": "2026-12-06T08:15:00Z",
  "topologyVersion": "orders-v3",
  "stateBytes": 73400320,
  "sourcePartitions": 3,
  "replayRecordsEstimated": 18420,
  "reason": "executor_lost",
  "correlationId": "recovery-7-42"
}
```

Khi replay hoàn tất:

```json
{
  "event": "source_replay_completed",
  "job": "orders-enrichment",
  "attempt": 7,
  "checkpointId": 42,
  "partition": "orders-0",
  "startInclusive": 1050,
  "endExclusive": 1300,
  "recordsRead": 250,
  "recordsCommitted": 250,
  "durationMs": 1820,
  "correlationId": "recovery-7-42"
}
```

### 8.1. Field nên có

- job/pipeline name và deployment version.
- execution attempt hoặc run ID.
- checkpoint ID và checkpoint timestamp.
- operator ID/state handle.
- source name, partition và offset range.
- replay record count và duration.
- sink transaction/commit ID.
- failure category và root cause.
- correlation/trace ID.

### 8.2. Log không nên chứa

- Secret, access token hoặc credential.
- Raw payload nhạy cảm không cần thiết.
- PII không có mục đích truy vết rõ.
- Toàn bộ record stream trong một log event.
- Cardinality cao trong metric label.

Log cần đủ để chẩn đoán nhưng không làm lộ dữ liệu và không tạo thêm tải I/O quá mức.

## 9. Metric và dashboard cho recovery

| Metric | Ý nghĩa |
| --- | --- |
| checkpoint_trigger_total | Số checkpoint được trigger |
| checkpoint_completed_total | Số checkpoint hoàn tất |
| checkpoint_failed_total | Số checkpoint thất bại |
| checkpoint_duration_seconds | Thời gian tạo checkpoint |
| checkpoint_state_bytes | Kích thước state snapshot |
| checkpoint_age_seconds | Tuổi checkpoint mới nhất |
| restore_duration_seconds | Thời gian restore state |
| replay_records_total | Số record được replay |
| replay_duration_seconds | Thời gian replay |
| source_lag_records | Số record consumer còn chậm |
| source_offset_gap | Khoảng cách giữa checkpoint position và source end |
| sink_commit_total | Số lần commit sink |
| deduplicated_records_total | Số record bị deduplicate |
| recovery_attempt_total | Số lần thử khôi phục |
| recovery_success_total | Số lần recovery thành công |
| recovery_failure_total | Số lần recovery thất bại |

### 9.1. Đọc checkpoint age

Checkpoint age tăng có thể do checkpoint không chạy, checkpoint chậm hoặc thất bại liên tục. Nếu job vẫn xử lý dữ liệu, khoảng thời gian phải replay khi crash có thể tăng.

### 9.2. Đọc source lag

Source lag tăng trong replay có thể là bình thường nếu consumer đang bắt kịp backlog. Nếu lag không giảm, throughput replay có thể thấp hơn tốc độ dữ liệu mới đến hoặc sink đang nghẽn.

### 9.3. Đọc checkpoint duration

Checkpoint duration tăng có thể liên quan đến state lớn, storage chậm, barrier alignment, backpressure hoặc một operator/partition chậm. Cần xem breakdown theo runtime và operator thay vì chỉ nhìn tổng duration.

### 9.4. Đặt alert theo tác động

Alert nên gắn với RTO/RPO, source retention và khả năng recovery:

- Không có checkpoint completed trong khoảng cho phép.
- Checkpoint failure liên tục.
- Checkpoint age tiến gần giới hạn retention.
- Restore duration vượt RTO.
- Replay lag không giảm.
- State backend hoặc storage lỗi.
- Sink commit/dedup failure.

## 10. Failure scenarios và cách điều tra

| Tình huống | Dấu hiệu | Hướng kiểm tra |
| --- | --- | --- |
| Worker/executor mất | Task failure, restart attempt | Checkpoint được chọn, state restore và replay range |
| Checkpoint thất bại | Trigger có nhưng không completed | State backend, timeout, storage, alignment/backpressure |
| Checkpoint hỏng | Restore checksum/handle error | Thử checkpoint completed trước đó, kiểm tra storage integrity |
| Source offset hết retention | Offset out of range | Retention, archive, backup hoặc backfill source |
| Duplicate sau recovery | Sink nhận cùng event nhiều lần | At-least-once path, commit timing, idempotency key |
| Missing records | Output count thấp hơn kỳ vọng | Offset semantics, snapshot consistency, early commit |
| Restore state không tương thích | Serializer/schema/operator error | Topology version, operator identity, state migration |
| Replay không bắt kịp | Source lag không giảm | Source throughput, sink capacity, partition skew |
| Hai attempt cùng ghi sink | Duplicate/conflicting output | Fencing, lease, transaction và attempt ownership |
| External API timeout | Outcome không rõ | Provider idempotency key, query/reconciliation |

### 10.1. Checkpoint age tăng bất thường

Kiểm tra checkpoint trigger, completion, state size, storage latency và job backpressure. Nếu checkpoint liên tục fail, tìm failure đầu tiên thay vì chỉ xem restart cuối.

### 10.2. Restore thành công nhưng dữ liệu sai

Đối chiếu:

1. Checkpoint ID và completed timestamp.
2. Operator state version.
3. Source position semantics.
4. Replay start/end theo từng partition.
5. Sink commit/dedup record.
6. Record count trước và sau recovery.

### 10.3. Replay tạo duplicate

Kiểm tra checkpoint snapshot có trước sink commit hay không, sink transaction có được commit cùng checkpoint không, và record identity có ổn định không. Không xóa duplicate bằng thao tác thủ công trước khi biết source of truth.

### 10.4. Replay thiếu record

Kiểm tra offset được commit sớm, range start có inclusive không, retention/compaction có xóa dữ liệu không và checkpoint có ghép state với source position nhất quán không.

## 11. Java: idempotent sink với transaction

Ví dụ sau minh họa ý tưởng deduplicate event trong cùng transaction với cập nhật state. Repository cần bảo đảm processed event ID có unique constraint và hai thao tác nằm trong cùng transaction của database.

```java
import java.math.BigDecimal;

public class IdempotentOrderHandler {
    record OrderPaid(String eventId, String orderId, BigDecimal amount) {}

    interface ProcessedEventRepository {
        // Returns true only when this event ID was inserted for the first time.
        boolean insertIfAbsent(String eventId);
    }

    interface AccountRepository {
        void applyPayment(String orderId, BigDecimal amount);
    }

    private final ProcessedEventRepository processedEvents;
    private final AccountRepository accounts;

    public IdempotentOrderHandler(
        ProcessedEventRepository processedEvents,
        AccountRepository accounts
    ) {
        this.processedEvents = processedEvents;
        this.accounts = accounts;
    }

    // In production, run this method inside one database transaction.
    public void handle(OrderPaid event) {
        if (!processedEvents.insertIfAbsent(event.eventId())) {
            return; // A replay of an already committed event.
        }
        accounts.applyPayment(event.orderId(), event.amount());
    }
}
```

Nếu process crash sau khi insert event ID nhưng trước khi cập nhật account, transaction phải rollback cả hai thao tác. Nếu hai thao tác không atomic, dedup marker có thể được ghi nhưng business effect chưa xảy ra, dẫn đến mất effect khi replay.

Với external payment provider, database transaction không bao phủ được API ngoài. Dùng idempotency key do provider hỗ trợ, outbox/saga và reconciliation để xử lý unknown outcome.

## 12. Java: ghi recovery event có cấu trúc

Ví dụ đơn giản biểu diễn recovery event bằng record để tránh log text khó truy vấn:

```java
import java.time.Instant;

public class RecoveryEvents {
    record RecoveryStarted(
        String jobId,
        long attempt,
        long checkpointId,
        Instant checkpointTime,
        String reason
    ) {}

    record ReplayCompleted(
        String jobId,
        long checkpointId,
        String sourcePartition,
        long startInclusive,
        long endExclusive,
        long recordsRead,
        long durationMillis
    ) {
        ReplayCompleted {
            if (startInclusive < 0 || endExclusive < startInclusive) {
                throw new IllegalArgumentException("Invalid replay range");
            }
            if (recordsRead < 0 || durationMillis < 0) {
                throw new IllegalArgumentException("Invalid recovery metrics");
            }
        }
    }

    public static void main(String[] args) {
        RecoveryStarted started = new RecoveryStarted(
            "orders-enrichment",
            7,
            42,
            Instant.parse("2026-12-06T08:15:00Z"),
            "executor_lost"
        );

        ReplayCompleted completed = new ReplayCompleted(
            started.jobId(),
            started.checkpointId(),
            "orders-0",
            1050,
            1300,
            250,
            1820
        );

        System.out.println(started);
        System.out.println(completed);
    }
}
```

Trong production, chuyển record sang structured logging/telemetry backend. Không dùng toString() làm schema log ổn định; serializer và field naming cần được version hóa.

## 13. Kiểm thử checkpoint và replay

Một test recovery cần bao phủ cả happy path lẫn failure ở các điểm commit.

### 13.1. Checkpoint creation

- Trigger checkpoint khi source đang phát dữ liệu.
- Xác minh operator state và source position cùng một mốc.
- Xác minh checkpoint chỉ được công bố completed sau khi state handles bền vững.
- Tiêm lỗi storage giữa lúc ghi state.
- Kiểm tra checkpoint lỗi không được chọn để restore.

### 13.2. Restore

- Restore checkpoint mới nhất completed.
- Restore checkpoint cũ hơn khi checkpoint mới nhất hỏng.
- Kiểm tra state schema/operator identity không tương thích.
- Kiểm tra source partition mới/mất hoặc offset ngoài retention.
- Kiểm tra parallelism/rescaling theo khả năng runtime.

### 13.3. Replay correctness

- Replay bắt đầu đúng offset.
- Không bỏ record tại boundary start/end.
- Không phát record ngoài range.
- Record mới đến trong khi replay không bị mất.
- Ordering theo partition/key được giữ theo contract.
- State sau replay tương đương state khi chạy liên tục không lỗi.

### 13.4. Sink behavior

- Crash trước sink commit.
- Crash sau sink commit nhưng trước checkpoint completion.
- Retry cùng event ID.
- External API timeout sau khi provider có thể đã xử lý.
- Hai execution attempt cạnh tranh ghi cùng output.

Xác minh duplicate, missing, transaction rollback, idempotency và reconciliation.

### 13.5. Recovery time

Đo riêng:

- Detect failure time.
- Restart/scheduling time.
- Restore state duration.
- Replay duration.
- Catch-up time.
- Total time đến khi service ổn định.

RTO thường phải đo end-to-end đến khi pipeline đáp ứng SLO, không chỉ thời gian load checkpoint.

## 14. Schema evolution và thay đổi topology

Checkpoint có thể tồn tại lâu hơn một phiên bản ứng dụng. Khi deploy code mới, cần xử lý:

- Thêm/bỏ field trong operator state.
- Thay đổi serializer.
- Đổi key type hoặc partition key.
- Đổi operator identity.
- Thay đổi parallelism.
- Đổi semantics của transformation.

### 14.1. Version state rõ ràng

Gắn schema version vào state hoặc checkpoint metadata. Restore phải biết dùng serializer nào hoặc migration nào.

### 14.2. Migration có kiểm thử

Trước production:

1. Tạo checkpoint từ phiên bản cũ.
2. Restore bằng phiên bản mới trên môi trường test.
3. Xác minh state và output.
4. Chạy replay qua boundary có dữ liệu cũ/mới.
5. Kiểm tra rollback path.

### 14.3. Không sửa checkpoint bằng tay

Checkpoint format có thể gồm metadata, state handle và file nội bộ do runtime quản lý. Sửa trực tiếp có thể làm mất consistency hoặc khiến restore thất bại. Dùng migration/savepoint tooling được runtime hỗ trợ.

## 15. Quy trình đọc recovery log khi có sự cố

1. **Xác định job/run:** lấy job ID, attempt ID, deployment version và failure time.
2. **Tìm lỗi đầu tiên:** phân biệt nguyên nhân gốc với lỗi dây chuyền sau restart.
3. **Tìm checkpoint gần nhất completed:** ghi ID, age, state size và completion status.
4. **Kiểm tra restore:** state handles, schema version, operator identity và topology compatibility.
5. **Đối chiếu source positions:** theo từng partition và semantics inclusive/exclusive.
6. **Tính replay range:** start/end, retention và record count dự kiến.
7. **Theo dõi replay:** throughput, lag, error, duplicate và partition skew.
8. **Kiểm tra sink commit:** transaction ID, idempotency key và unknown outcome.
9. **Xác nhận catch-up:** source lag, output count và SLO.
10. **Ghi audit:** checkpoint/replay đã dùng, phạm vi và kết quả.
11. **Đối chiếu correctness:** missing, duplicate, ordering và state invariant.
12. **Ghi post-incident finding:** nguyên nhân, tác động và biện pháp phòng ngừa.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm application log với durable event log | Không thể replay đáng tin cậy | Giữ source log bền vững và checkpoint riêng |
| Chỉ checkpoint offset | Operator state không khớp | Snapshot state và source position nhất quán |
| Chỉ checkpoint operator state | Không biết đọc tiếp từ đâu | Lưu source position theo partition |
| Dùng checkpoint đang chạy | Restore state thiếu | Chỉ chọn checkpoint completed hợp lệ |
| Mơ hồ offset inclusive/exclusive | Mất hoặc lặp một record | Chuẩn hóa nextOffset/lastProcessed semantics |
| Commit source position quá sớm | Mất dữ liệu | Đồng bộ commit với state checkpoint |
| Retry sink không idempotent | Duplicate side effect | Transaction, unique event ID hoặc provider idempotency |
| Cho rằng exactly-once bao phủ HTTP/email | Side effect ngoài bị lặp | Outbox/saga/idempotency/reconciliation |
| Replay từ nguồn đã hết retention | Không tái tạo được state | Retention, archive và backup phù hợp |
| Restore checkpoint sau thay đổi schema | Decode/state mapping lỗi | Version và migration state |
| Hai attempt cùng ghi sink | Duplicate hoặc conflict | Fencing, lease, transaction ownership |
| Chỉ đo restore time | RTO bị đánh giá thấp | Đo cả replay và catch-up |
| Log toàn bộ payload | Rò rỉ dữ liệu và tăng chi phí | Log metadata, ID và correlation |
| Replay production không có audit | Khó truy vết tác động | Ghi actor, reason, range và result |

## 17. Bài tập thực hành

### Bài 1: source position

Checkpoint lưu nextOffset = 500 và source end offset = 620.

1. Replay range theo quy ước half-open là gì?
2. Có bao nhiêu offset nằm trong range?
3. Nếu log lưu lastProcessedOffset = 499 thì có tương đương không?

### Bài 2: consistency

Operator state đã xử lý đến offset 1000 nhưng checkpoint source position lưu 990.

1. Khi restore, điều gì có thể xảy ra?
2. Trường hợp ngược lại: source position là 1010 nhưng state chỉ đến 1000?
3. Cần cơ chế nào để tránh hai tình huống?

### Bài 3: checkpoint failure

Checkpoint 21 được trigger nhưng state upload thất bại. Checkpoint 20 đã completed.

1. Nên restore từ checkpoint nào?
2. Vì sao không dùng checkpoint 21?
3. Log nào cần ghi?

### Bài 4: at-least-once

Sink commit thành công, process crash trước khi source position/checkpoint được commit.

1. Record có thể được đọc lại không?
2. Delivery semantics nào thường dẫn đến tình huống này?
3. Sink cần bảo vệ ra sao?

### Bài 5: exactly-once

Một pipeline dùng checkpoint exactly-once nhưng gọi external payment API.

1. Checkpoint có tự bảo đảm payment chỉ xảy ra một lần không?
2. Cần cơ chế gì ở provider/application?
3. Nếu request timeout nhưng provider đã charge thì xử lý thế nào?

### Bài 6: retention

Checkpoint cần replay từ offset 1000 nhưng broker chỉ còn giữ từ offset 1200.

1. Có thể replay bình thường không?
2. Cần tìm nguồn dữ liệu nào khác?
3. Chính sách retention nên liên hệ thế nào với recovery window?

### Bài 7: recovery metrics

Restore mất 30 giây, replay mất 8 phút và catch-up mất thêm 4 phút.

1. Tổng thời gian đến catch-up là bao lâu, chưa tính detect/restart?
2. Vì sao chỉ báo restore duration 30 giây gây hiểu lầm?
3. Metric nào giúp xác định replay đang tiến triển?

### Bài 8: schema evolution

Phiên bản mới đổi key type và operator state schema.

1. Vì sao checkpoint cũ có thể không restore được?
2. Cần chuẩn bị gì trước deployment?
3. Có nên sửa file checkpoint trực tiếp không?

### Đáp án tham khảo

- **Bài 1:** Range là [500, 620), gồm 120 offset. lastProcessedOffset = 499 tương đương nếu quy ước nextOffset = lastProcessedOffset + 1.
- **Bài 2:** State đến 1000 nhưng replay từ 990 có thể xử lý lặp 990–999. Nếu position là 1010 nhưng state mới đến 1000, dữ liệu 1001–1009 có thể bị bỏ qua. Cần consistent snapshot ghép operator state và source position tại cùng một mốc.
- **Bài 3:** Restore từ checkpoint 20 đã completed. Checkpoint 21 chưa có state đầy đủ nên không phải restore point hợp lệ. Ghi trigger, failure stage/cause, checkpoint bị loại và checkpoint được chọn.
- **Bài 4:** Có, record có thể được đọc lại vì source position chưa được commit. Đây là tình huống at-least-once điển hình. Sink dùng transaction, unique event ID hoặc idempotency key để không tạo effect lặp.
- **Bài 5:** Không. Exactly-once checkpoint thường bảo đảm state nội bộ theo protocol, không tự bao phủ external API. Dùng idempotency key ổn định, outbox/saga và provider lookup/reconciliation. Khi timeout, tra cứu outcome theo key trước khi gửi lại.
- **Bài 6:** Không thể replay offset đã bị retention xóa. Tìm archive, backup, mirror hoặc event store khác; nếu không còn bản dữ liệu, recovery cần quy trình xử lý missing range. Retention phải bao phủ downtime/recovery window cộng safety margin.
- **Bài 7:** 12 phút 30 giây, chưa tính detect/restart. Chỉ báo 30 giây bỏ qua phần lớn thời gian service chưa bắt kịp. Theo dõi replay_records_total, source_lag_records, replay throughput và catch-up duration.
- **Bài 8:** Serializer/key mapping/operator identity có thể không tương thích. Tạo checkpoint từ phiên bản cũ, thử restore/migration trên staging, xác minh state và rollback. Không sửa checkpoint nội bộ bằng tay; dùng tooling migration của runtime.

## Tổng kết

Recovery đáng tin cậy cần kết hợp checkpoint nhất quán, source có thể đọc lại và sink chịu được retry. Checkpoint phải ghép operator state với source position theo từng partition tại cùng một mốc logic; chỉ checkpoint offset hoặc chỉ state đều có thể gây missing/duplicate. Recovery log cho biết runtime đã trigger, hoàn tất, restore và replay ra sao; durable source log mới cung cấp record để phát lại. Khi điều tra, xác minh checkpoint completed, topology/schema compatibility, offset semantics, retention, replay range và sink commit. Exactly-once cần xác định phạm vi bảo đảm và phối hợp với transaction hoặc idempotency ở sink; nó không tự bao phủ mọi side effect ngoài hệ thống. Cuối cùng, đo cả restore, replay và catch-up để đánh giá RTO thực tế, đồng thời giữ audit trail cho replay thủ công và thay đổi state.
