# Ghi lại giả thiết về dữ liệu, thời gian và khả năng phát lại

Một chương trình dataflow chỉ đúng khi các operator cùng hiểu dữ liệu theo một cách nhất quán. Record có thể thiếu field, timestamp có thể là event time hoặc processing time, event có thể đến trễ hoặc trùng lặp, source có thể chỉ giữ dữ liệu trong một khoảng thời gian, và replay có thể chạy lại những phép biến đổi đã tạo side effect trước đó. Nếu các điều này chỉ nằm trong suy nghĩ của người thiết kế, chúng dễ bị quên khi thay connector, tăng parallelism, đổi schema hoặc khôi phục job.

Thiết kế chương trình cần ghi lại các **giả thiết (assumptions)** về dữ liệu, thời gian và khả năng phát lại. Mỗi giả thiết phải có phạm vi, căn cứ, người chịu trách nhiệm xác nhận, cách kiểm chứng và tác động nếu sai. Nhờ đó, team có thể phân biệt điều đã được xác nhận với điều đang tạm giả định, biết điểm nào cần kiểm tra trước khi triển khai và hiểu vì sao một quyết định về window, checkpoint hoặc retry được đưa ra.

Bài thuộc chương **Thiết kế chương trình** của module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào assumption register; schema, identity, key, null và units; event time, processing time, watermark và late event; source position, retention, checkpoint và replay horizon; tính xác định của operator; idempotency của side effect; kiểm tra giả thiết ở build/runtime; và kiểm thử khi giả thiết bị vi phạm. Ví dụ Java 17 biểu diễn các nhóm giả thiết bằng kiểu dữ liệu và xác thực chúng trước khi tạo graph.

## 1. Giả thiết là gì và vì sao phải ghi lại?

Giả thiết là một điều kiện mà thiết kế đang dựa vào nhưng chưa thể xem là bảo đảm đã được chứng minh. Ví dụ:

- Mỗi order có eventId ổn định qua producer retry.
- eventTime luôn được biểu diễn theo UTC.
- Source giữ log ít nhất 7 ngày.
- Consumer có thể đọc lại từ offset đã commit.
- Event đến muộn tối đa 15 phút.
- Cùng một key luôn được route về cùng logical partition.
- Hàm transform không phụ thuộc đồng hồ hệ thống hoặc random.
- Sink hỗ trợ idempotency key cho operation có thể được replay.

Nếu một điều kiện đã được xác nhận bằng contract, test hoặc cấu hình có thẩm quyền, hãy ghi nó là **guarantee/constraint** và lưu nguồn chứng cứ. Nếu điều kiện chỉ đúng trong một workload hoặc môi trường nhất định, hãy ghi rõ scope. Nếu chưa biết, ghi UNKNOWN và nêu cách kiểm chứng.

### 1.1. Phân biệt assumption, requirement và guarantee

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Assumption | Điều thiết kế tạm dựa vào, cần xác nhận | Source giữ dữ liệu tối thiểu 7 ngày |
| Requirement | Điều hệ thống phải đáp ứng | Phục hồi job trong vòng 10 phút |
| Guarantee | Điều một thành phần cam kết theo contract | Broker cho phép đọc lại offset trong retention |
| Observation | Số liệu đo được ở một môi trường/thời điểm | P99 event lateness tuần trước là 4 phút |
| Decision | Lựa chọn thiết kế dựa trên các điều kiện trên | Cho phép late event 15 phút |

Không dùng observation thay cho guarantee. Việc tuần trước chưa có event trễ hơn 4 phút không chứng minh tuần sau không thể có event trễ 30 phút.

Không biến requirement thành assumption. Nếu nghiệp vụ yêu cầu không mất order, thiết kế phải cung cấp cách đạt yêu cầu đó; không thể ghi “giả sử không có message bị mất” để bỏ qua recovery.

### 1.2. Giả thiết có thể thay đổi

Giả thiết cần có:
- ID ổn định để tham chiếu trong thiết kế.
- Mô tả có thể kiểm chứng.
- Phạm vi: source, tenant, partition, environment hoặc workload.
- Căn cứ/evidence.
- Owner chịu trách nhiệm xác nhận.
- Cách kiểm tra và thời hạn kiểm tra.
- Hậu quả nếu sai.
- Trạng thái: proposed, verified, rejected, expired hoặc unknown.

Một assumption register có thể được review khi đổi schema, source connector, retention, timezone, event volume, replay policy hoặc sink.

## 2. Assumption register

Đừng ghi giả thiết thành một đoạn văn dài không thể truy vết. Mỗi giả thiết nên là một mục riêng.

| ID | Giả thiết | Căn cứ | Owner | Cách kiểm chứng | Hậu quả nếu sai |
| --- | --- | --- | --- | --- | --- |
| DATA-01 | eventId ổn định qua retry | Producer contract | Event producer team | Gửi lại cùng logical event và so ID | Dedupe thất bại |
| DATA-02 | amountMinor là đơn vị nhỏ nhất của currency | Schema/business contract | Domain owner | Contract test theo currency | Sai số tiền |
| DATA-03 | orderId là key ổn định cho state partition | Partitioning contract | Stream owner | Kiểm tra key mapping qua rescale | State bị chia sai owner |
| TIME-01 | eventTime là UTC instant | Event schema | Source owner | Kiểm tra serializer và sample | Window lệch |
| TIME-02 | Lateness P99 thấp hơn 10 phút | Metrics 30 ngày | Stream owner | Đo watermark lag | Late event bị drop/quarantine |
| REPLAY-01 | Source retention tối thiểu 14 ngày | Broker configuration | Platform owner | Kiểm tra cấu hình từng environment | Không thể replay đủ horizon |
| REPLAY-02 | Checkpoint tương thích với graph version được phép restore | Runtime/state backend contract | Stream owner | Restore integration test | Không thể khôi phục state |
| REPLAY-03 | Sink nhận idempotency key | Sink API contract | Sink owner | Gửi cùng key nhiều lần | Duplicate side effect |

Bảng trên là ví dụ cấu trúc. Các giá trị chỉ trở thành sự thật của hệ thống khi owner xác nhận và evidence được ghi lại.

### 2.1. Trạng thái và độ tin cậy

Có thể dùng các trạng thái:
- PROPOSED: người thiết kế nêu ra, chưa xác nhận.
- VERIFIED: đã có bằng chứng trong phạm vi được ghi.
- REJECTED: kiểm tra cho thấy giả thiết sai.
- EXPIRED: bằng chứng đã cũ hoặc môi trường thay đổi.
- UNKNOWN: chưa có đủ thông tin để kết luận.

Nếu một giả thiết critical vẫn UNKNOWN, cần quyết định có chặn triển khai hay dùng fallback an toàn. Không âm thầm coi unknown là true.

### 2.2. Mức độ ảnh hưởng

Phân loại mức độ ảnh hưởng giúp chọn thứ tự kiểm chứng:
- Critical: sai có thể gây mất dữ liệu, duplicate charge, sai ledger hoặc không thể restore.
- High: sai làm kết quả window, ordering hoặc completeness thay đổi.
- Medium: sai làm hiệu năng/chi phí khác dự kiến.
- Low: sai chỉ ảnh hưởng metadata hoặc tiện ích quan sát.

Ví dụ source retention và event identity thường là critical; giả thiết về compression ratio có thể là medium nếu không ảnh hưởng semantics.

## 3. Ghi giả thiết về schema và hình dạng dữ liệu

Mỗi input port cần mô tả schema và cách diễn giải field.

| Nhóm | Câu hỏi |
| --- | --- |
| Field | Field nào bắt buộc, optional hoặc nullable? |
| Type | Integer, decimal, string, timestamp hay bytes? |
| Units | Cent, đồng, milliseconds, bytes hay phần trăm? |
| Identity | Event ID hoặc business key là gì? |
| Key | Dữ liệu được partition/group theo field nào? |
| Uniqueness | Key có unique toàn cục hay chỉ trong tenant/partition? |
| Encoding | JSON, Avro, Protobuf, Parquet hay format khác? |
| Evolution | Field mới/đổi type được xử lý thế nào? |
| Invalid data | Reject, quarantine, default hay fail task? |

### 3.1. Required, nullable và default

Ba khái niệm này không thể thay thế nhau:
- Required: field phải xuất hiện trong record/schema contract.
- Nullable: field có thể có mặt với giá trị null.
- Default: reader có thể cung cấp giá trị khi field không tồn tại theo schema/version rule.

Ví dụ customerId có thể required và non-null; middleName có thể optional và nullable. Nếu optimizer hoặc serializer tự biến null thành empty string, logic equality và dedupe có thể thay đổi.

### 3.2. Units và precision

Kiểu long không cho biết giá trị biểu diễn cent, đồng hay milliseconds. Kiểu double không bảo đảm phép tính tiền chính xác thập phân.

Ghi rõ:
- Đơn vị và scale.
- Rounding mode.
- Miền giá trị hợp lệ.
- Overflow behavior.
- Timezone/epoch unit.
- Quy tắc cast và serialize.

Ví dụ timestamp số có thể là epoch seconds, milliseconds hoặc microseconds. Diễn giải nhầm đơn vị có thể đưa event vào window sai hàng nghìn lần.

### 3.3. Identity và deduplication

Phải phân biệt:
- eventId: định danh một logical event.
- entityId: định danh entity nghiệp vụ.
- partitionKey: chọn nơi xử lý.
- sequence: thứ tự event của một entity/partition.
- attemptId: định danh một lần chạy/retry.

Không dùng attemptId làm dedupe key vì mỗi lần retry sẽ có ID khác. Event ID cần ổn định qua producer retry, broker redelivery, checkpoint restore và DLQ replay.

Nếu không có event ID toàn cục, có thể dùng composite key như (topic, partition, offset) trong phạm vi source log đó. Composite key này không tự định danh event khi event được republish vào topic khác hoặc backfill qua một source mới.

## 4. Giả thiết về key, partition và ordering

Dataflow có thể xử lý song song, nhưng stateful operation thường cần quan hệ giữa key và state owner.

Cần ghi:
- Key được lấy từ field nào.
- Key có thể null không.
- Hashing/partitioning algorithm có ổn định qua deployment không.
- Số partition có thể thay đổi không.
- Cùng key có luôn vào cùng logical state shard không.
- Ordering được đảm bảo trong phạm vi nào.
- Sequence gap và duplicate được xử lý thế nào.

### 4.1. Ordering không đồng nghĩa với event time

Hai event có thể đến theo thứ tự khác với timestamp nghiệp vụ. Ví dụ order update có sequence 12 đến trước sequence 11 do network retry. Timestamp lớn hơn không nhất thiết chứng minh event mới hơn nếu clock nguồn không đồng bộ.

Nếu nghiệp vụ yêu cầu per-entity order, dùng sequence/version do domain phát hành. Event time có thể phục vụ window, còn sequence phục vụ state transition ordering.

### 4.2. Partition count và key migration

Tăng số partition có thể làm key được hash sang partition khác. Nếu state nằm theo partition, cần kế hoạch migration hoặc restore. Giả thiết “mỗi customer luôn ở cùng partition” chỉ đúng nếu partitioning strategy và partition count không thay đổi, hoặc runtime có cơ chế stable virtual partition.

## 5. Ghi giả thiết về thời gian

Trong stream processing, thời gian có nhiều ý nghĩa. Không ghi rõ time domain sẽ khiến các operator dùng cùng một field nhưng diễn giải khác nhau.

### 5.1. Ba loại timestamp

- Event time: thời điểm sự kiện xảy ra theo domain/source.
- Ingestion time: thời điểm hệ thống tiếp nhận event.
- Processing time: thời điểm operator xử lý event.

Ví dụ một thiết bị tạo event lúc 10:00, gateway nhận lúc 10:03 và stream worker xử lý lúc 10:04. Ba timestamp khác nhau có thể đều hợp lệ.

Mỗi port/operator cần xác định timestamp nào được dùng cho:
- Window assignment.
- Watermark.
- Timeout.
- SLA.
- Ordering.
- Audit.
- Retention.

Không âm thầm thay event time bằng processing time khi event đến trễ; điều đó thay đổi ý nghĩa kết quả.

### 5.2. Timezone và clock assumptions

Ghi rõ:
- Timestamp có timezone hay là local wall-clock.
- Chuẩn hóa về UTC ở đâu.
- Clock source và độ lệch tối đa được chấp nhận.
- Leap second hoặc daylight saving time được xử lý ra sao nếu liên quan.
- Timestamp thiếu hoặc sai định dạng được xử lý thế nào.
- Future timestamp vượt ngưỡng bị reject, clamp hay quarantine.

Nếu source gửi local time không có timezone, không thể khôi phục chính xác instant chỉ bằng cách giả định máy consumer đang ở cùng timezone.

### 5.3. Watermark và event lateness

Watermark là ước lượng tiến độ event time mà runtime dùng để quyết định khi nào một window có thể được coi là đủ dữ liệu để phát kết quả/finalize. Nó không chứng minh tuyệt đối sẽ không còn event cũ hơn.

Ghi lại:
- Watermark strategy: bounded out-of-orderness, punctuated hay source-provided.
- Maximum/observed lateness.
- Allowed lateness của window.
- Late event policy: update result, side output, quarantine hay drop.
- Idle partition behavior.
- Watermark alignment giữa nhiều input.
- State retention sau khi window đóng.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant W as Window operator
    participant O as Output

    S->>W: Event time 10:02
    S->>W: Event time 10:05
    S->>W: Event time 10:03 (đến trễ)
    W->>W: Watermark tiến tới 10:04
    W->>O: Emit/update window 10:00-10:05
    Note over W: Event cũ hơn watermark xử lý theo late-event policy
~~~

### 5.4. Window assumptions

Với tumbling, sliding hoặc session window, ghi rõ:
- Window size và slide/gap.
- Timezone/alignment.
- Inclusivity của start/end boundary.
- Allowed lateness.
- Trigger và early firing.
- Late update/retraction semantics.
- State cleanup time.

Ví dụ window 5 phút có thể định nghĩa [10:00, 10:05). Event đúng 10:05 thuộc window kế tiếp nếu dùng start-inclusive/end-exclusive. Boundary này phải nhất quán giữa source, operator và sink.

## 6. Giả thiết về nguồn dữ liệu và vị trí đọc

Replay chỉ có thể xảy ra nếu source giữ dữ liệu và cho phép đọc lại từ vị trí có thể xác định.

Ghi:
- Source type: append-only log, CDC, database snapshot, file, API hay socket.
- Source identity và partition topology.
- Offset/sequence semantics.
- Retention theo thời gian hoặc dung lượng.
- Compaction/deletion behavior.
- Có thể seek/read lại không.
- Snapshot boundary và changelog boundary.
- Credential/permission cần cho restore.
- Source có thể truncate, reset hoặc đổi partition không.

### 6.1. Offset không phải lúc nào cũng là record count

Offset của broker có thể tăng dù một số vị trí không có record được consumer nhìn thấy do compaction hoặc transaction filtering. Database CDC có thể dùng log sequence number; file source có thể dùng file path + row group + row index.

Không giả định offset là số thứ tự liên tục của business event. Hãy ghi semantics và cách so sánh vị trí.

### 6.2. Retention và replay horizon

Replay horizon là khoảng thời gian tối đa hệ thống dự kiến cần đọc lại dữ liệu. Nó có thể dài hơn retry timeout vì cần:
- Khôi phục từ checkpoint cũ.
- Rebuild state sau corruption.
- Backfill sau bug logic.
- Replay DLQ.
- Chạy lại sau schema migration.
- Điều tra/audit.

Source retention phải đủ cho recovery plan. Nếu cần replay 14 ngày nhưng source chỉ giữ 7 ngày, thiết kế không đáp ứng yêu cầu dù job vẫn chạy tốt trong trạng thái bình thường.

## 7. Checkpoint, snapshot và khả năng phục hồi

Checkpoint lưu một điểm nhất quán của source progress và operator state. Khi restore, runtime cần khôi phục cả state lẫn vị trí input tương ứng.

Một checkpoint có thể bao gồm:
- Source offsets/positions.
- Keyed/operator state.
- Window state, timers và watermarks.
- Pending sink transaction metadata.
- Graph/operator IDs.
- Schema/state version.
- Processing epoch hoặc checkpoint ID.

### 7.1. Giả thiết về checkpoint compatibility

Ghi rõ:
- Checkpoint có tương thích với graph version mới không?
- Operator ID có giữ ổn định không?
- State serializer/schema version thay đổi ra sao?
- Có migration path không?
- Có thể restore trên parallelism khác không?
- Snapshot có được lưu bền vững và replicate không?
- Retention của checkpoint là bao lâu?
- Ai được quyền xóa checkpoint cũ?

Không giả định code mới luôn đọc được state cũ. Một thay đổi field, key partition hoặc serializer có thể yêu cầu migration.

### 7.2. Consistent source position và state

Nếu state đã cập nhật tới event 120 nhưng source offset checkpoint chỉ tới 119, restore có thể replay event 120. Nếu offset checkpoint đã tới 120 nhưng state chỉ cập nhật tới 119, restore có thể bỏ mất event 120. Protocol phải giữ state và source position tại cùng consistent cut hoặc dùng transaction/replay semantics tương đương.

### 7.3. External sink khi restore

Checkpoint của stream runtime không tự rollback side effect bên ngoài. Nếu job đã gửi HTTP request hoặc ghi database rồi restore checkpoint cũ, input có thể được chạy lại.

Ghi rõ sink:
- Transactional theo checkpoint.
- Idempotent theo event/operation key.
- Có inbox/outbox.
- Có sequence/version guard.
- Hay cần reconciliation/compensation.

## 8. Determinism và tính phát lại được

Một graph có thể đọc lại cùng input nhưng tạo output khác nếu operator phụ thuộc vào yếu tố thay đổi theo lần chạy.

Nguồn không xác định thường gồm:
- System.currentTimeMillis() hoặc Instant.now() bên trong transform.
- Random không có seed ổn định.
- Thứ tự iteration của collection không được bảo đảm.
- External API trả dữ liệu thay đổi.
- Lookup bảng tham chiếu không snapshot/version.
- Locale/timezone của host.
- Floating-point aggregation theo thứ tự song song khác nhau.
- Nondeterministic tie-breaking khi sort/top-N.

### 8.1. Pure transformation

Một phép transform thuần chỉ phụ thuộc vào input và config/version đã khai báo. Cùng input và cùng version tạo cùng output.

Nếu cần thời gian hiện tại, truyền clock/timestamp như một input có version hoặc ghi timestamp ở source. Nếu cần random, dùng seed xác định theo event ID hoặc lưu kết quả random như dữ liệu đầu vào. Nếu cần reference data, gắn version/snapshot ID.

### 8.2. External lookup

Ví dụ transform gọi getCustomerTier(customerId) tới service bên ngoài. Lần chạy đầu trả GOLD, lần replay trả PLATINUM. Dù input event không đổi, output sẽ khác.

Các cách xử lý:
- Snapshot/reference-data version gắn với event.
- Cache có version và retention đủ dài.
- Enrich event ở source rồi lưu kết quả.
- Ghi lookup result vào state/changelog để replay dùng lại.
- Chấp nhận non-determinism nhưng ghi rõ semantics và quy trình correction.

### 8.3. Floating-point và parallel aggregation

Phép cộng số thực có thể không associative do rounding. Thay đổi partition/parallelism có thể đổi thứ tự cộng và kết quả cuối. Với tài chính hoặc metric cần độ chính xác, dùng decimal/fixed-point hoặc thuật toán aggregate có sai số được giới hạn và ghi rõ.

## 9. Replay modes và policy

Không có một cách replay phù hợp cho mọi tình huống.

| Mode | Điểm bắt đầu | Mục đích | Rủi ro |
| --- | --- | --- | --- |
| Restore checkpoint | Checkpoint gần nhất hợp lệ | Khôi phục sau lỗi | Cần checkpoint/state tương thích |
| Resume committed offset | Offset đã commit | Tiếp tục consumer | State phải khớp offset |
| Replay from timestamp | Từ event/ingestion time | Backfill khoảng dữ liệu | Timestamp không nhất thiết là vị trí duy nhất |
| Replay from beginning | Đầu source còn retention | Rebuild state | Chi phí lớn, duplicate side effect |
| Replay selected partitions | Partition/range chỉ định | Sửa một vùng dữ liệu | Có thể tạo kết quả lệch giữa partitions |
| DLQ replay | Event đã cách ly | Xử lý sau khi sửa lỗi | Giữ event identity và ordering |

### 9.1. Replay không đồng nghĩa reset state

Nếu replay toàn bộ input vào state đã có dữ liệu, aggregate có thể bị cộng lần nữa. Cần chọn một chiến lược:
- Restore state snapshot trước replay range.
- Rebuild vào một namespace/version mới rồi swap.
- Dùng dedupe ledger để bỏ event đã áp dụng.
- Chạy correction/upsert theo event version.
- Xóa/reset state có kiểm soát trước full replay.

Không replay từ đầu trên production state hiện tại nếu chưa xác định effect của mỗi event.

### 9.2. Replay range và offset boundary

Ghi rõ offset boundary là inclusive hay exclusive. Ví dụ checkpoint lưu nextOffset=121 nghĩa là vị trí đầu tiên chưa xử lý; không nên nhầm với lastProcessedOffset=120.

Với nhiều partition, replay position là vector các offset, không phải một số đơn lẻ. Cần ghi source identity và partition mapping cùng checkpoint.

### 9.3. Replay và schema version

Event cũ có thể được deserialize bằng schema mới. Cần xác định:
- Reader schema tương thích ra sao.
- Default field có được áp dụng không.
- Transform version nào chạy khi replay.
- Output có ghi graphVersion/schemaVersion không.
- Có cần backfill sang sink/table version mới không.

Nếu replay dùng code mới nhưng state cũ, kết quả có thể trộn semantics của hai phiên bản.

## 10. Side effect, idempotency và deduplication assumptions

Replay an toàn cần biết side effect có thể xảy ra nhiều lần hay không.

Ghi cho mỗi sink/action:
- Logical operation ID.
- Idempotency key và scope.
- Dedupe storage và retention.
- Atomicity giữa dedupe marker và business update.
- Transaction/checkpoint integration.
- Timeout/ambiguous outcome handling.
- Compensation/reconciliation.
- Behavior khi cùng key nhưng payload khác.

Ví dụ key có thể là (jobId, partitionId, eventId, operationVersion). Nếu operation thay đổi semantics, operationVersion giúp phân biệt effect của version mới với version cũ, nhưng phải có migration policy để tránh áp dụng hai lần cùng business action.

Dedupe retention phải dài hơn maximum replay horizon có thể xảy ra. Nếu source cho replay 30 ngày nhưng marker chỉ giữ 7 ngày, replay ngày thứ 20 có thể tạo effect trùng.

## 11. Một manifest ghi giả thiết trong thiết kế

Có thể lưu assumption register cùng version của graph hoặc tài liệu thiết kế. Ví dụ YAML:

~~~yaml
program: order-enrichment
graphVersion: 3

data:
  schema:
    id: order-event
    version: 2
    compatibility: backward
  requiredFields:
    - eventId
    - orderId
    - customerId
    - amountMinor
    - currency
    - eventTime
  nullableFields:
    - couponCode
  identity:
    eventId: stable-across-producer-retries
    entityKey: orderId
  numeric:
    amountMinor:
      unit: minor-currency-unit
      precision: integer
  invalidRecordPolicy: quarantine

time:
  eventTimeField: eventTime
  timeZone: UTC
  timestampUnit: ISO-8601-instant
  watermark:
    strategy: bounded-out-of-orderness
    maximumOutOfOrderness: PT10M
  allowedLateness: PT15M
  lateEventPolicy: side-output
  futureTimestampTolerance: PT2M

replay:
  source:
    kind: partitioned-log
    position: next-offset-per-partition
    retention: P14D
  checkpoint:
    required: true
    storage: durable
    compatibility: versioned
  maximumReplayHorizon: P7D
  deduplication:
    key: [consumerName, eventId, operationVersion]
    retention: P14D
  transform:
    deterministic: true
    referenceDataVersioned: true
  sink:
    delivery: at-least-once
    effect: idempotent
    idempotencyKey: [eventId, operationVersion]

assumptions:
  - id: TIME-01
    statement: eventTime is an ISO-8601 instant in UTC
    status: verified
    owner: event-platform
    evidence: producer-schema-v2
    validation: schema-contract-test
    impactIfFalse: window assignment changes
  - id: REPLAY-01
    statement: source retains all partitions for at least 14 days
    status: proposed
    owner: platform-operations
    evidence: pending
    validation: inspect-retention-in-each-environment
    impactIfFalse: requested replay range may be unavailable
  - id: REPLAY-02
    statement: checkpoint state can be restored by the supported graph versions
    status: proposed
    owner: stream-platform
    evidence: pending
    validation: restore-integration-test
    impactIfFalse: recovery requires state migration or rebuild
  - id: REPLAY-03
    statement: sink accepts a stable idempotency key for replayed effects
    status: proposed
    owner: sink-owner
    evidence: pending
    validation: repeat-the-same-operation-key
    impactIfFalse: replay can duplicate external effects
~~~

Đây là ví dụ về hình dạng manifest, không phải cấu hình có thể áp dụng nguyên trạng cho mọi runtime. Tên field và duration syntax cần được chuẩn hóa theo công cụ của dự án.

### 11.1. Gắn giả thiết với quyết định

Một decision record nên trỏ tới assumption ID:

| Decision | Assumption phụ thuộc | Nếu assumption bị bác bỏ |
| --- | --- | --- |
| Window 5 phút, lateness 15 phút | TIME-01, TIME-02 | Tăng lateness hoặc chuyển late event sang correction |
| Restore từ checkpoint | REPLAY-02 | Rebuild state hoặc migrate snapshot |
| Replay 7 ngày | REPLAY-01 | Dùng archive/backfill source khác |
| Sink at-least-once | DATA-01, REPLAY-03 | Bổ sung inbox/idempotency hoặc transaction |
| Per-order state partition | DATA-03 | Repartition/migrate state |

Khi assumption đổi trạng thái, review các decision phụ thuộc. Không chỉ sửa một dòng trong manifest rồi để window/replay policy cũ tiếp tục tồn tại.

## 12. Java 17: mô hình hóa giả thiết và xác thực trước khi chạy

Ví dụ sau gom giả thiết dữ liệu, thời gian và replay thành các record bất biến. Validator kiểm tra một số bất biến quan trọng:
- Event identity và key phải được khai báo.
- Time domain và lateness phải hợp lệ.
- Replay horizon không vượt source retention.
- Dedupe retention phải bao phủ replay horizon khi side effect có thể được thử lại.
- Side effect không idempotent cần một cơ chế bảo vệ.

~~~java
import java.time.Duration;
import java.time.ZoneId;
import java.util.Objects;
import java.util.Set;

public final class ProgramAssumptions {
    public enum TimeDomain {
        EVENT_TIME,
        INGESTION_TIME,
        PROCESSING_TIME
    }

    public enum LateEventPolicy {
        UPDATE_WINDOW,
        SIDE_OUTPUT,
        QUARANTINE,
        DROP
    }

    public enum SideEffectSafety {
        PURE,
        IDEMPOTENT,
        DEDUPLICATED,
        NON_IDEMPOTENT
    }

    public record DataAssumptions(
        String schemaId,
        int schemaVersion,
        Set<String> requiredFields,
        Set<String> nullableFields,
        Set<String> keyFields,
        String eventIdField,
        String timestampField
    ) {
        public DataAssumptions {
            Objects.requireNonNull(schemaId);
            requiredFields = Set.copyOf(requiredFields);
            nullableFields = Set.copyOf(nullableFields);
            keyFields = Set.copyOf(keyFields);
            Objects.requireNonNull(eventIdField);
            Objects.requireNonNull(timestampField);

            if (schemaId.isBlank() || schemaVersion < 1) {
                throw new IllegalArgumentException("Invalid schema identity");
            }
            if (requiredFields.isEmpty() || keyFields.isEmpty()) {
                throw new IllegalArgumentException(
                    "Required fields and key fields must be declared"
                );
            }
            if (!requiredFields.contains(eventIdField)
                    || !requiredFields.contains(timestampField)) {
                throw new IllegalArgumentException(
                    "Event ID and timestamp must be required fields"
                );
            }
            if (!requiredFields.containsAll(keyFields)
                    || eventIdField.isBlank()
                    || timestampField.isBlank()) {
                throw new IllegalArgumentException(
                    "Key, event ID and timestamp fields must be valid and required"
                );
            }
            if (nullableFields.contains(eventIdField)
                    || !java.util.Collections.disjoint(nullableFields, keyFields)) {
                throw new IllegalArgumentException(
                    "Event ID and key fields must be non-null"
                );
            }
        }
    }

    public record TimeAssumptions(
        TimeDomain domain,
        Duration maximumOutOfOrderness,
        Duration allowedLateness,
        LateEventPolicy lateEventPolicy,
        String timeZone
    ) {
        public TimeAssumptions {
            Objects.requireNonNull(domain);
            Objects.requireNonNull(maximumOutOfOrderness);
            Objects.requireNonNull(allowedLateness);
            Objects.requireNonNull(lateEventPolicy);
            Objects.requireNonNull(timeZone);

            if (maximumOutOfOrderness.isNegative()
                    || allowedLateness.isNegative()
                    || timeZone.isBlank()) {
                throw new IllegalArgumentException("Invalid time assumptions");
            }
            ZoneId.of(timeZone);
        }
    }

    public record ReplayAssumptions(
        Duration sourceRetention,
        Duration maximumReplayHorizon,
        Duration dedupeRetention,
        boolean checkpointRequired,
        boolean transformDeterministic,
        boolean nonDeterminismAccepted,
        SideEffectSafety sideEffectSafety
    ) {
        public ReplayAssumptions {
            Objects.requireNonNull(sourceRetention);
            Objects.requireNonNull(maximumReplayHorizon);
            Objects.requireNonNull(dedupeRetention);
            Objects.requireNonNull(sideEffectSafety);

            if (sourceRetention.isNegative()
                    || maximumReplayHorizon.isNegative()
                    || dedupeRetention.isNegative()) {
                throw new IllegalArgumentException(
                    "Replay durations must be non-negative"
                );
            }
        }
    }

    public record Assumptions(
        DataAssumptions data,
        TimeAssumptions time,
        ReplayAssumptions replay
    ) {
        public Assumptions {
            Objects.requireNonNull(data);
            Objects.requireNonNull(time);
            Objects.requireNonNull(replay);
        }
    }

    public static void validate(Assumptions assumptions) {
        ReplayAssumptions replay = assumptions.replay();

        if (replay.maximumReplayHorizon()
                .compareTo(replay.sourceRetention()) > 0) {
            throw new IllegalArgumentException(
                "Replay horizon exceeds source retention"
            );
        }

        boolean replayCanRepeatEffects =
            replay.maximumReplayHorizon().compareTo(Duration.ZERO) > 0;

        if (replayCanRepeatEffects
                && replay.sideEffectSafety() == SideEffectSafety.NON_IDEMPOTENT) {
            throw new IllegalArgumentException(
                "Replayable non-idempotent effects need an idempotent or deduplicated strategy"
            );
        }

        if (replayCanRepeatEffects
                && !replay.transformDeterministic()
                && !replay.nonDeterminismAccepted()) {
            throw new IllegalArgumentException(
                "Non-deterministic replay must be explicitly accepted"
            );
        }

        if (replay.sideEffectSafety() == SideEffectSafety.DEDUPLICATED
                && replay.dedupeRetention()
                    .compareTo(replay.maximumReplayHorizon()) < 0) {
            throw new IllegalArgumentException(
                "Dedupe retention is shorter than replay horizon"
            );
        }

        if (assumptions.time().domain() == TimeDomain.EVENT_TIME
                && (assumptions.data().timestampField().isBlank()
                    || assumptions.data().nullableFields()
                        .contains(assumptions.data().timestampField()))) {
            throw new IllegalArgumentException(
                "Event-time processing requires a non-null timestamp field"
            );
        }
    }

    public static void main(String[] args) {
        DataAssumptions data = new DataAssumptions(
            "order-event",
            2,
            Set.of(
                "eventId", "orderId", "amountMinor",
                "currency", "eventTime"
            ),
            Set.of(),
            Set.of("orderId"),
            "eventId",
            "eventTime"
        );

        TimeAssumptions time = new TimeAssumptions(
            TimeDomain.EVENT_TIME,
            Duration.ofMinutes(10),
            Duration.ofMinutes(15),
            LateEventPolicy.SIDE_OUTPUT,
            "UTC"
        );

        ReplayAssumptions replay = new ReplayAssumptions(
            Duration.ofDays(14),
            Duration.ofDays(7),
            Duration.ofDays(14),
            true,
            true,
            false,
            SideEffectSafety.DEDUPLICATED
        );

        Assumptions assumptions = new Assumptions(data, time, replay);
        validate(assumptions);

        System.out.println("Assumptions validated for order-event v2");
    }
}
~~~

### 12.1. Validator kiểm tra điều gì?

Validator không thể chứng minh broker thực sự giữ log 14 ngày hoặc producer luôn gửi event ID ổn định. Nó chỉ kiểm tra tính nhất quán giữa các giá trị đã khai báo.

Trường nonDeterminismAccepted buộc người thiết kế xác nhận rõ rằng replay có thể tạo output khác khi transform phụ thuộc vào thời gian, random hoặc reference data không snapshot. Nếu transform không deterministic mà replay output phải tái lập, validator cần từ chối cấu hình.

Ví dụ:
- Nếu replay horizon là 7 ngày nhưng source retention chỉ 3 ngày, cấu hình không hợp lệ.
- Nếu effect có thể được replay và không idempotent, phải có dedupe hoặc transaction strategy.
- Nếu dedupe marker chỉ giữ 2 ngày nhưng replay horizon là 7 ngày, replay cũ có thể lặp effect.
- Nếu transform không deterministic, replay phải được khai báo rõ là chấp nhận output có thể thay đổi; nếu không, validator từ chối cấu hình.

Các giả thiết về hành vi hệ thống cần được xác minh bằng connector contract, configuration inspection, integration test và runtime metrics.

### 12.2. Validation ở build-time và runtime

Build-time:
- Schema/version có hợp lệ không?
- Required field và key đã khai báo chưa?
- Time domain có strategy tương ứng không?
- Replay horizon có phù hợp retention không?
- Sink guarantee có đáp ứng delivery contract không?

Runtime:
- Source retention/config có đúng environment hiện tại không?
- Timestamp có vượt skew tolerance không?
- Event ID có trống hoặc trùng payload không?
- Watermark lag có vượt assumption không?
- Checkpoint age và restore compatibility có nằm trong giới hạn?
- Dedupe store có còn đủ retention/quota không?

## 13. Khi giả thiết bị vi phạm

Một giả thiết bị vi phạm phải tạo ra hành động rõ ràng. Không phải mọi vi phạm đều nên làm job fail, nhưng không được âm thầm tiếp tục với kết quả sai.

| Giả thiết bị vi phạm | Dấu hiệu | Hành động phù hợp |
| --- | --- | --- |
| Event ID không ổn định | Một logical event có nhiều ID | Dừng dedupe-dependent path, quarantine và sửa producer |
| Required field bị thiếu | Schema validation error | Reject/quarantine hoặc fail theo policy |
| Timestamp sai timezone | Event nằm lệch window | Quarantine, sửa parser hoặc replay có kiểm soát |
| Lateness vượt ngưỡng | Late event tăng | Side output, correction hoặc điều chỉnh policy |
| Source retention ngắn hơn replay horizon | Offset cũ không còn | Dừng restore plan, tìm archive/backfill source |
| Checkpoint không tương thích | Restore serializer/version fail | Migration hoặc rebuild state |
| Reference data không versioned | Replay tạo output khác | Snapshot/version lookup hoặc correction |
| Dedupe retention hết hạn | Replay event cũ | Dừng replay range hoặc dùng ledger dài hạn |
| Sink idempotency không hoạt động | Duplicate effect | Pause consumer, reconcile và sửa sink contract |
| Partition mapping thay đổi | Key state bị phân tán | Chạy repartition/migration có checkpoint |

### 13.1. Safe fallback

Với assumption critical, fallback có thể là:
- Pause source hoặc stop task.
- Quarantine record.
- Route sang side output.
- Dùng processing time thay event time chỉ khi nghiệp vụ cho phép và ghi rõ degraded mode.
- Replay từ archive.
- Rebuild vào state namespace mới.
- Tắt side effect không idempotent cho tới khi reconcile xong.

Không chọn drop làm fallback mặc định nếu requirement yêu cầu completeness.

### 13.2. Assumption drift

Một giả thiết đã verified có thể hết hiệu lực khi:
- Source connector được thay.
- Retention config đổi.
- Schema registry đổi compatibility mode.
- Timezone/clock configuration đổi.
- Parallelism hoặc partition count thay đổi.
- Sink chuyển provider/API version.
- Job graph hoặc state serializer đổi.

Vì vậy, assumption register cần được review theo change event, không chỉ khi viết tài liệu lần đầu.

## 14. Kiểm thử giả thiết bằng evidence

Mỗi assumption cần một phương pháp kiểm chứng phù hợp.

### 14.1. Contract test

Kiểm tra producer/consumer thống nhất schema:
- Field required/null.
- Units và precision.
- Event ID stability.
- Schema evolution.
- Timestamp encoding.
- Key semantics.

### 14.2. Integration test

Kiểm tra hành vi thật của connector:
- Source seek từ offset cũ.
- Source retention và partition discovery.
- Checkpoint restore.
- Sink idempotency.
- Transaction commit/abort.
- Watermark và late event.
- Cancellation và backpressure.

### 14.3. Fault-injection test

Cố ý dừng worker ở các thời điểm:
- Sau khi đọc nhưng trước state update.
- Sau state update nhưng trước checkpoint commit.
- Sau sink commit nhưng trước source ACK.
- Trong lúc restore checkpoint.
- Khi source partition reassignment xảy ra.
- Khi dedupe store mất kết nối.

Kiểm tra invariant sau restart, không chỉ kiểm tra process có tự chạy lại.

### 14.4. Production observation

Metrics có thể xác nhận giả thiết trong phạm vi thời gian đã quan sát:
- Event lateness histogram.
- Missing/null field rate.
- Duplicate event rate.
- Source retention headroom.
- Checkpoint age/restore duration.
- Dedupe hit rate và marker age.
- Replay volume.
- Sink commit conflict.
- Clock skew.

Observation giúp phát hiện drift, nhưng không thay thế contract đối với điều kiện phải được bảo đảm.

## 15. Review checklist trước khi triển khai

**Dữ liệu**
- Schema ID/version là gì?
- Required, nullable và default fields đã phân biệt chưa?
- Units, precision và encoding đã ghi chưa?
- Event identity và entity key có ổn định không?
- Duplicate và sequence gap được xử lý ra sao?
- Schema evolution có compatibility rule không?

**Thời gian**
- Timestamp nào là event time?
- Timezone/unit/clock skew được xác định thế nào?
- Watermark strategy là gì?
- Maximum out-of-orderness và allowed lateness bao nhiêu?
- Late event được update, side-output, quarantine hay drop?
- Window boundary và state cleanup được định nghĩa chưa?

**Replay**
- Source giữ dữ liệu bao lâu?
- Offset/position có thể seek lại không?
- Replay horizon là bao lâu?
- Checkpoint gồm state và source position nào?
- Checkpoint có tương thích graph/schema version mới không?
- Transform có deterministic không?
- Reference data có version/snapshot không?
- Sink có transaction hoặc idempotency không?
- Dedupe retention có bao phủ replay horizon không?
- Replay có thể chạy trên production state hiện tại không?

**Quản trị giả thiết**
- Mỗi assumption có owner và evidence không?
- Unknown critical assumptions đã có cách xác minh chưa?
- Decision nào phụ thuộc assumption đó?
- Khi assumption sai, fallback là gì?
- Change nào làm assumption hết hạn?

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Ghi “event time đáng tin cậy” mà không có căn cứ | Window có thể sai khi clock lệch | Định nghĩa timezone/skew và đo thực tế |
| Coi observation là guarantee | Thiết kế vỡ khi workload thay đổi | Ghi rõ evidence và phạm vi |
| Không ghi units | Sai tiền, timestamp hoặc counter | Ghi unit/scale trong schema |
| Dùng entity ID làm event ID | Update khác nhau bị deduplicate nhầm | Phân biệt event identity và entity identity |
| Giả định source giữ dữ liệu vô hạn | Không thể replay khi cần | So retention với replay horizon |
| Replay trên state hiện tại | Aggregate hoặc side effect bị nhân đôi | Restore snapshot, dedupe hoặc rebuild namespace |
| Dùng processing time thay event time ngầm | Kết quả window thay đổi | Ghi time domain và degraded-mode policy |
| Transform gọi external lookup không version | Replay tạo kết quả khác | Snapshot/version reference data |
| Dedupe marker ngắn hơn replay horizon | Duplicate effect sau backfill | Kéo dài retention hoặc dùng ledger |
| Không version checkpoint/state | Restore thất bại sau deploy | Serializer/schema compatibility và migration |
| Không có owner cho assumption | Không ai xác nhận khi thay đổi | Gán owner và validation deadline |
| Để unknown thành true | Lỗi chỉ xuất hiện ở production | Block, fallback hoặc chấp nhận rủi ro có chủ đích |

## 17. Bài tập tự luyện

**Bài 1 — Phân biệt assumption và guarantee.**

Dashboard cho thấy P99 event lateness là 3 phút trong 30 ngày. Có thể ghi guarantee rằng mọi event đến trễ tối đa 3 phút không?

*Gợi ý:* Không. Đây là observation trong một khoảng thời gian; cần source contract hoặc policy mới có thể đặt guarantee. Có thể chọn allowed lateness lớn hơn và ghi rõ căn cứ.

**Bài 2 — Replay horizon.**

Job cần replay tối đa 10 ngày. Source retention là 7 ngày và archive giữ 30 ngày. Thiết kế nên ghi gì?

*Gợi ý:* Replay horizon 10 ngày vượt source retention; phải định nghĩa archive là replay source cho phần dữ liệu cũ và kiểm thử offset/schema compatibility.

**Bài 3 — Identity.**

Hai event khác nhau cùng orderId nhưng có event ID khác nhau. Có nên deduplicate chỉ theo orderId không?

*Gợi ý:* Không nếu chúng là hai update hợp lệ của cùng order. Dùng event ID hoặc (orderId, sequence) tùy semantics.

**Bài 4 — Time domain.**

Một event có event time 09:00, ingestion time 09:08 và processing time 09:09. Window nghiệp vụ theo thời điểm xảy ra sự kiện nên dùng field nào?

*Gợi ý:* Event time, với timezone và lateness policy được xác định.

**Bài 5 — Checkpoint boundary.**

Checkpoint lưu nextOffset=121. Vị trí đầu tiên cần đọc sau restore là gì?

*Gợi ý:* Offset 121; 120 là offset cuối đã xử lý nếu source dùng offset liên tục theo semantics đã khai báo.

**Bài 6 — Non-deterministic transform.**

Operator gọi Instant.now() để gắn processedAt. Replay tạo timestamp mới. Đây có phải lỗi không?

*Gợi ý:* Tùy contract. Nếu cần reproducible output, timestamp phải được truyền vào như input hoặc lưu ở source. Nếu processedAt là processing observation, phải ghi nhận nó thay đổi qua replay.

**Bài 7 — Dedupe retention.**

Source cho phép replay 14 ngày nhưng dedupe marker giữ 5 ngày. Rủi ro và hướng xử lý là gì?

*Gợi ý:* Replay cũ có thể tạo side effect lần nữa. Tăng retention, dùng durable ledger hoặc giới hạn replay horizon theo policy.

**Bài 8 — Assumption bị bác bỏ.**

Producer bắt đầu gửi timestamp local không có timezone trong khi contract giả định UTC instant. Cần xử lý ra sao?

*Gợi ý:* Quarantine hoặc dừng path phụ thuộc time, xác minh producer timezone, sửa serializer và chỉ replay khi có quy tắc chuyển đổi đáng tin cậy.

## Kết luận

Giả thiết về dữ liệu, thời gian và replay là một phần của thiết kế chương trình dataflow. Chúng quyết định schema được diễn giải thế nào, event được định danh ra sao, window đóng khi nào, source có thể đọc lại đến đâu, checkpoint có thể restore với graph version nào và side effect có an toàn khi chạy lại hay không.

Hãy ghi mỗi giả thiết thành một mục có scope, evidence, owner, cách kiểm chứng, trạng thái và hậu quả nếu sai. Tách assumption khỏi requirement, guarantee và observation; kiểm tra critical assumptions ở build-time, integration test và runtime; liên kết chúng với các decision về window, partition, checkpoint và sink. Khi một giả thiết thay đổi, review mọi quyết định phụ thuộc và chọn fallback có chủ đích. Nhờ vậy, graph không chỉ chạy đúng với dữ liệu hiện tại mà còn có cơ sở để phục hồi, replay và thay đổi an toàn.
