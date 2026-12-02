# Ghi dữ liệu đến trễ, bản ghi trùng thời điểm và quy tắc hợp nhất

## 1. Vấn đề cốt lõi trong kho dữ liệu chuyên dụng

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập nhiều mô hình NoSQL: MongoDB cho document, Redis cho key-value, Cassandra cho wide-column và Neo4j cho graph. Với **kho chuyên dụng** — đặc biệt hệ lưu trữ chuỗi thời gian (time-series), event analytics, search index và các read model theo thời gian — ba vấn đề xuất hiện cùng lúc:

1. Sự kiện **đến trễ hoặc không theo thứ tự**: thời điểm nghiệp vụ đã xảy ra trước thời điểm kho nhận dữ liệu.
2. Nhiều bản ghi có **cùng timestamp**: có thể là sự kiện khác nhau, bản ghi truyền lại hoặc bản sửa của cùng một phép đo.
3. Kho cần **quy tắc hợp nhất (merge)** khi ghi lại: bỏ qua bản trùng, cập nhật bản mới hơn, ghép các fields, ghi bổ sung hay giữ lịch sử chỉnh sửa?

Giả sử thiết bị đo nhiệt độ gửi sự kiện:

~~~text
eventId     eventTime UTC              receivedAt UTC            temp
e-101       2026-11-29T08:00:00Z       2026-11-29T08:00:01Z      24.5
e-102       2026-11-29T08:00:10Z       2026-11-29T08:00:11Z      24.7
e-101       2026-11-29T08:00:00Z       2026-11-29T08:02:20Z      24.5  (retry)
e-103       2026-11-29T07:59:40Z       2026-11-29T08:05:00Z      24.3  (late)
e-104       2026-11-29T08:00:10Z       2026-11-29T08:05:01Z      24.8  (cùng timestamp e-102)
e-102       2026-11-29T08:00:10Z       2026-11-29T08:06:00Z      24.9  (revision 2)
~~~

Nếu khóa chỉ là <code>(deviceId,eventTime)</code>, hệ thống có thể ghi đè <code>e-102</code> bằng <code>e-104</code> dù hai sự kiện độc lập. Nếu dùng thời gian nhận thay cho thời gian xảy ra, sự kiện <code>e-103</code> sẽ nằm sai cửa sổ thời gian. Nếu ghi append mọi lần, retry của <code>e-101</code> có thể bị đếm hai lần. Nếu áp quy tắc “bản đến cuối cùng thắng”, một revision cũ đến muộn có thể ghi đè revision mới.

**Thiết kế đúng phải phân biệt ba chiều:** *thời gian nghiệp vụ*, *định danh sự kiện* và *thứ tự phiên bản*. Timestamp không mặc nhiên là event ID; thời gian đến không mặc nhiên là version.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

- Phân biệt event time, ingestion time, processing time và thời điểm cập nhật phiên bản.
- Nhận diện late-arriving data, out-of-order data, duplicate delivery, duplicate timestamp và correction.
- Định nghĩa identity, khóa idempotency, source sequence/version và policy xử lý conflict.
- Viết một phép hợp nhất **deterministic**, không phụ thuộc thứ tự nhận khi nghiệp vụ không cho phép.
- Chọn chiến lược append-only, upsert có điều kiện, versioned history hoặc aggregate retraction.
- Hiểu watermark/allowed lateness và tác động tới các cửa sổ thời gian.
- So sánh giới hạn của time-series store, PostgreSQL/TimescaleDB, ClickHouse, Elasticsearch/OpenSearch và các NoSQL read models.
- Thiết kế Java ingestion/retry/reconciliation, kiểm thử với late event, same-time collision và concurrent revisions.
- Đo lag, tỷ lệ trùng, conflict, backfill và độ chính xác của aggregates.
- Đặt ra một contract về dữ liệu đã được chấp nhận, dữ liệu chính xác theo thời gian và cách sửa kết quả đã công bố.

### 1.2. Thuật ngữ sử dụng xuyên suốt

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Event time | Thời điểm sự kiện **xảy ra** theo nguồn | 08:00:10 |
| Ingestion time | Thời điểm hệ nhận/bền vững hóa event | 08:05:01 |
| Processing time | Thời điểm consumer xử lý event | 08:05:04 |
| Source sequence | Thứ tự do nguồn phát **trong một phạm vi đã định** | sequence=9012 |
| Revision/version | Phiên bản sửa của cùng logical event | revision=2 |
| Duplicate delivery | Nhận lại cùng một thông điệp logical | e-101 nhận hai lần |
| Same-timestamp collision | Hai logical events khác nhau có cùng event time | e-102 và e-104 |
| Correction | Bản mới thay thế/sửa nội dung bản cũ | e-102 revision 2 |
| Retraction | Loại ảnh hưởng của bản đã tính sai | Trừ 24.7 khỏi tổng cũ |
| Watermark | Mốc suy đoán/contract về độ tiến triển của event time | đã xử lý tới 07:59 |
| Allowed lateness | Khoảng được phép bổ sung sự kiện sau khi window kết thúc logic | 10 phút |
| Canonical view | Một trạng thái hiện hành theo quy tắc merge | e-102 rev2 = 24.9 |
| Raw event log | Bản ghi gốc để audit/replay | cả hai revisions nếu được giữ |

## 2. Bốn trục thời gian không được trộn lẫn

Một sự kiện nên có ít nhất:

~~~json
{
  "tenantId": "tenant-a",
  "deviceId": "sensor-17",
  "measurement": "temperature",
  "eventId": "e-103",
  "eventTime": "2026-11-29T07:59:40Z",
  "receivedAt": "2026-11-29T08:05:00Z",
  "revision": 1,
  "value": 24.3,
  "unit": "C"
}
~~~

<code>eventTime</code> quyết định vị trí trong biểu đồ nhiệt độ, khung thống kê theo giờ và truy vấn lịch sử. <code>receivedAt</code> giúp đo độ trễ, điều tra lỗi mạng và quy tắc tiếp nhận. <code>processingTime</code> có thể khác receivedAt khi consumer backlog lớn. <code>revision</code> quyết định bản nào hợp lệ khi event bị hiệu chỉnh.

### 2.1. Timeline

~~~mermaid
sequenceDiagram
    participant D as Device
    participant Q as Queue
    participant J as Java consumer
    participant S as Specialized store
    D->>Q: e-103 eventTime=07:59:40
    Note over Q: Mất kết nối, message nằm trong queue
    Q->>J: e-103 lúc 08:05:00
    J->>S: Lưu theo eventTime=07:59:40
    S-->>J: ACK
~~~

Đúng là biểu đồ theo thời gian phải đưa <code>e-103</code> về mốc 07:59:40 (nếu retention/write policy cho phép), không vẽ nó như phép đo tại 08:05:00 chỉ vì Java vừa xử lý.

### 2.2. Event time và ingestion time phục vụ hai loại câu hỏi

| Câu hỏi | Thời gian cần dùng |
|---|---|
| Nhiệt độ trung bình từ 07:00–08:00 | Event time |
| Bao nhiêu messages đến trong 5 phút qua? | Ingestion time |
| Hệ xử lý mất bao lâu sau khi nhận? | Processing minus ingestion |
| Đợt backfill có gây backlog không? | Ingestion/processing lag |
| Dữ liệu lúc 08:00 được sửa phiên bản nào? | Event time + version/change history |
| Kết quả dashboard từng được công bố là gì? | Cần thêm publication/version time, không chỉ event time |

### 2.3. Sửa giờ không phải sửa định danh

Thiết bị có thể bị lệch đồng hồ hoặc gửi timestamps không có timezone. Nếu dùng timestamp như identity, việc sửa đồng hồ có thể khiến **cùng logical event trở thành một key khác**. Cần có <code>eventId</code> ổn định hoặc identity dựa trên sourceId + sourceSequence, và một quy trình rekey/relocation khi eventTime được hiệu chỉnh.

### 2.4. UTC và độ chính xác

Java <code>Instant</code> biểu thị một thời điểm tuyệt đối; <code>LocalDateTime</code> **không chứa timezone/offset**. Chuẩn hóa về UTC cho storage khi phù hợp, ghi rõ precision (mili giây, micro giây, nano giây) và tránh mặc định mọi engine lưu cùng độ chính xác.

Hai event có các chuỗi thời gian khác nhau vẫn có thể đại diện cùng instant:

~~~text
2026-11-29T08:00:10Z
2026-11-29T15:00:10+07:00
~~~

Chúng bằng nhau về thời điểm. Ngược lại, nếu ép thời gian có precision micro/nano về mili giây, **hai phép đo khác nhau có thể rơi vào cùng timestamp**. Không tạo uniqueness chỉ dựa trên mốc thời gian đã bị làm tròn.

## 3. Dữ liệu đến trễ và dữ liệu không theo thứ tự

**Late-arriving event** là sự kiện có event time cũ hơn thời gian hiện tại hoặc cũ hơn mốc mà workflow đã công bố/xử lý. **Out-of-order** là thứ tự nhận không giống thứ tự event time hoặc sequence nguồn. Hai hiện tượng liên quan nhưng không hoàn toàn đồng nghĩa.

~~~text
Event theo event time:
  A(08:00) -> B(08:01) -> C(08:02)

Thứ tự consumer nhận:
  C(08:02) -> A(08:00) -> B(08:01)
~~~

Nếu bảng/chunk 08:00 còn được phép ghi, cả A và B vẫn có thể được đưa vào đúng vị trí theo event time. Nhưng một bảng thống kê đã đóng window 08:00–08:01 có thể cần tính lại.

### 3.1. Các nguyên nhân thường gặp

- IoT sensor offline rồi gửi lại buffer.
- Kafka partition hoặc consumer group bị rebalance; nhiều nguồn có thứ tự khác nhau.
- Network retry, upstream queue backlog hoặc rate limiting.
- Dữ liệu được replay từ dead-letter queue.
- Backfill sau sự cố/đổi schema.
- Sửa đồng hồ thiết bị, đổi timezone hoặc timestamp precision.
- Hệ nguồn phát event correction sau khi đã có bản ghi gốc.
- Nhiều pipelines cùng ghi vào một canonical store.

Không mặc định bất kỳ queue nào bảo đảm thứ tự toàn cục cho mọi key. Nếu có ordering guarantee, phải xác định **phạm vi**: một partition, một device, một order hay toàn stream.

### 3.2. Thời gian trễ đo bằng gì?

Với mỗi event có thời điểm hợp lệ:

\[
lateness = receivedAt - eventTime
\]

Đây là một độ lệch nhận-vs-xảy ra, không đồng nghĩa processing latency. Nếu <code>lateness &lt; 0</code>, thiết bị có thể có clock skew hoặc eventTime diễn tả thời điểm tương lai; không được tùy tiện “ép về 0” mà không thống kê anomalies.

Đặt biến <code>processingLag = processedAt - receivedAt</code> để tách nghẽn consumer khỏi độ trễ nguồn.

### 3.3. “Dữ liệu đến trễ” không tự là dữ liệu lỗi

Một event đến sau 30 phút vẫn có thể chính xác và bắt buộc lưu để đối soát. Tùy business SLA, hệ thống có thể:

- Chấp nhận và cập nhật lịch sử/aggregate.
- Chấp nhận raw event nhưng trì hoãn cập nhật dashboard.
- Đưa vào correction/reconciliation workflow.
- Quarantine để kiểm tra vì vượt ranh giới retention hoặc giá trị nghi vấn.
- Từ chối có lý do (ví dụ ngoài hợp đồng tiếp nhận), nhưng phải ghi audit rõ.

Hệ thống **không nên âm thầm bỏ** event chỉ vì timestamp nhỏ hơn event mới nhất đã nhận, trừ khi đây là rule nghiệp vụ được công bố và kiểm thử.

## 4. Ba tình huống “trùng” cần tách biệt

~~~text
(1) Duplicate delivery:
    id=e-101, time=08:00:00, value=24.5, rev=1
    id=e-101, time=08:00:00, value=24.5, rev=1

(2) Same timestamp, different event:
    id=e-102, time=08:00:10, value=24.7, rev=1
    id=e-104, time=08:00:10, value=24.8, rev=1

(3) Correction of one event:
    id=e-102, time=08:00:10, value=24.7, rev=1
    id=e-102, time=08:00:10, value=24.9, rev=2
~~~

Nếu kết hợp cả ba vào “last write wins by timestamp”, sẽ mất dữ liệu hoặc đếm sai.

### 4.1. Duplicate delivery

Hai messages có **cùng logical event identity** và cùng revision/payload. Để có exactly-once *effect* trong read model, dùng idempotency key hoặc upsert cố định. Queue at-least-once thường có thể gửi trùng, kể cả khi consumer ứng dụng đúng.

### 4.2. Same-timestamp nhưng khác sự kiện

Hai IDs khác nhau cùng mốc đo có thể là hợp lệ: hai sensor channels, nhiều giao dịch, nhiều readings độ phân giải vượt precision, hoặc hai nguồn thực hiện cùng lúc. Phải **giữ cả hai** trừ khi business thực sự định nghĩa đúng một value mỗi (tenant,device,measurement,time).

### 4.3. Revision của cùng sự kiện

<code>e-102</code> rev2 là bản sửa của rev1. Chính sách có thể là giữ cả lịch sử phiên bản trong raw store nhưng hiển thị chỉ revision cao nhất trong canonical view. Không bỏ rev1 vĩnh viễn nếu compliance/audit hoặc tính toán retractions cần biết giá trị cũ.

### 4.4. Business duplicate khác byte duplicate

Cùng eventId+revision nhưng payload khác có thể là **conflict**, không phải một retry vô hại. Hai eventIds khác nhau nhưng cùng một source transaction ID có thể vẫn là duplicate business operation. Định nghĩa event identity theo contract với producer, không chỉ hash toàn JSON.

## 5. Chọn khóa logic: timestamp đơn độc thường không đủ

Thiết kế khóa quyết định việc có ghi đè nhầm hay không. Một mô hình identity tốt cho telemetry có thể là:

~~~text
logicalEventKey = (tenantId, sourceId, eventId)
revisionKey     = (logicalEventKey, revision)
timestamp       = eventTime
measurement     = temperature
~~~

Nếu nguồn không cung cấp eventId, có thể thay bằng <code>(producerId, sequenceWithinProducer)</code> khi producer thực sự cam kết sequence unique và bền vững qua restart. Một hash payload chỉ là lựa chọn có giới hạn: thay đổi field, thứ tự JSON, canonicalization hoặc hai phép đo giống nhau có thể dẫn tới kết quả ngoài ý định.

### 5.1. Khóa cho một giá trị trên một slot thời gian

Một số nghiệp vụ định nghĩa: “mỗi thiết bị có **duy nhất một giá trị nhiệt độ hợp lệ cho mỗi phút**”. Khi đó logical key có thể là:

~~~text
(tenantId, deviceId, metricName, minuteBucket)
~~~

và rule merge chọn phiên bản cuối cùng của **slot**, không phải event. Nhưng nếu thiết bị thực sự đo mười lần/phút và hệ cần giữ tất cả mẫu, khóa minuteBucket sẽ làm mất dữ liệu. Phải chọn giữa *slot state* và *individual event history*.

### 5.2. Khóa phải bất biến trong retry

Java consumer nhận event hai lần phải tạo **cùng identity/key**:

~~~text
tenantId: từ authenticated producer context
sourceId: định danh nguồn đã xác thực
eventId: do nguồn cấp và không đổi
eventTime: từ payload gốc được validate
revision: version của cùng logical event
~~~

Không sinh <code>UUID.randomUUID()</code> trong mỗi attempt ghi nếu event đã có ID; không tính bucket bằng <code>Instant.now()</code> vì retry hôm sau sẽ chuyển partition/chunk sang ngày khác.

### 5.3. Multi-tenant isolation là thuộc tính quyền, không chỉ key

Thêm tenantId vào identity ngăn trùng logical IDs giữa tenants nhưng không tự ngăn query cross-tenant. Quyền ứng dụng/IAM/DB phải bắt buộc tenant scope ở cả write và read paths; không tin tenantId do người dùng tự khai báo.

## 6. Raw history và canonical current state là hai sản phẩm khác

Một thiết kế đáng tin thường phân biệt:

~~~mermaid
flowchart LR
    E["Events từ devices/queues"] --> V["Validate + identify"]
    V --> R["Raw immutable history"]
    R --> M["Deterministic merge"]
    M --> C["Canonical per event/slot"]
    C --> A["Aggregates / downsampled views"]
    A --> U["Dashboard API"]
    C --> Q["Reconciliation"]
    R --> Q
~~~

**Raw store** trả lời “thật sự nhận được những thông điệp nào, với revision nào, lúc nào?”. **Canonical store** trả lời “giá trị hợp lệ hiện tại của logical event hoặc time slot là gì?”. **Aggregate** trả lời “tổng, trung bình, min/max trong một window theo policy nào?”.

Nếu chỉ lưu bản ghi cuối mà không giữ cách tái dựng dữ liệu cũ, một correction có thể khiến hệ không thể giải thích vì sao dashboard hôm qua khác hôm nay. Nếu chỉ giữ raw events mà không có query-time dedupe hoặc canonical materialization, mỗi retry có thể bị tính hai lần.

### 6.1. Mẫu ba lớp

| Lớp | Khóa | Ghi | Đọc |
|---|---|---|---|
| Raw ingestion | ingestionId/eventId + revision + metadata | Append, truy vết nguyên bản | Audit, replay |
| Canonical events | stable logical event key | Conditional upsert theo revision | Dữ liệu hợp lệ |
| Aggregates | dimension + event-time bucket | Recompute/delta/retraction | Dashboard, alert |

Một hệ nhỏ có thể gộp raw/canonical nếu chấp nhận rủi ro và có thể replay từ Kafka/source. Nhưng phải ghi rõ source retention và recovery plan; “có queue” không có nghĩa nó giữ lịch sử vô hạn.

### 6.2. Bất biến cần viết thành hợp đồng

- Mỗi logical event có **tối đa một canonical revision**.
- Hai distinct event IDs cùng timestamp được giữ nếu business cho phép.
- Revision lớn hơn thắng revision nhỏ hơn, **không phụ thuộc arrival order**.
- Cùng event ID + cùng revision + cùng payload là no-op.
- Cùng event ID + cùng revision nhưng payload khác là conflict/quarantine hoặc tiebreaker được công bố, không chọn ngẫu nhiên.
- Mỗi aggregate phải tương ứng một tập canonical events theo một version/watermark đã biết.
- Event quá hạn retention phải có đường xử lý rõ, không bị xóa âm thầm khỏi audit.

## 7. Hợp đồng tiếp nhận và phân loại messages

Sau khi parse/validate, Java nên phân loại theo identity/version và business rule:

| Trường hợp | Điều kiện | Hành động mặc định minh họa |
|---|---|---|
| New | Key chưa tồn tại | Insert canonical, append raw |
| Exact duplicate | Same key/revision/payload | No-op canonical, ghi dedupe metric |
| New revision | Same key, revision cao hơn | Update canonical; sửa aggregates |
| Stale revision | Same key, revision thấp hơn | Không ghi đè canonical; lưu raw nếu cần |
| Equal revision conflict | Same key/revision, payload khác | Quarantine/alert, không quyết định tùy arrival |
| Different ID same timestamp | Khác logical key | Lưu cả hai nếu schema cho phép |
| Late in retention | EventTime cũ nhưng hợp lệ | Insert đúng window, reconcile output |
| Too old to retain | Ngoài retention contract | Reject/quarantine hoặc archive/rebuild |
| Future timestamp | Clock skew vượt ngưỡng | Quarantine hoặc policy riêng |
| Invalid tenant/source | Không xác thực | Reject, không lưu vào tenant khác |

**Chú ý:** đây là policy mẫu cho event history. Kho lưu *trạng thái cuối của một slot* có thể định nghĩa rule khác, nhưng phải công bố rõ và có integration test cho mọi hàng của bảng.

## 8. Quy tắc hợp nhất phải rõ ràng và có tính quyết định

Một hàm hợp nhất cho cùng logical event có thể trả về:

~~~text
merge(existing, incoming) -> outcome
outcome:
  INSERTED
  UPDATED
  DUPLICATE_NOOP
  STALE_IGNORED
  CONFLICT_QUARANTINED
  REJECTED_INVALID
~~~

Giả sử nguồn cấp revision tăng đơn điệu cho cùng <code>(tenantId,sourceId,eventId)</code>:

~~~text
existing không có                -> INSERT
incoming.revision > existing.rev -> UPDATE
incoming.revision < existing.rev -> IGNORE_STALE
incoming.revision = existing.rev:
  normalizedPayload giống nhau   -> DUPLICATE_NOOP
  normalizedPayload khác nhau    -> CONFLICT
~~~

Nếu các revisions 3, 1, 2 đến theo thứ tự ngẫu nhiên, canonical state cuối vẫn là **revision 3**. Nếu dùng <code>receivedAt</code> để chọn bản cuối, revision 1 đến muộn có thể ghi đè revision 3.

### 8.1. Whole-record replacement và field-level merge

**Whole-record replacement**: revision mới thay toàn bộ nội dung canonical (trừ metadata do store giữ). Phù hợp khi producer gửi **snapshot đầy đủ**.

**Field-level merge**: một message chứa patch các field riêng. Cần định nghĩa:

- Field không có trong patch nghĩa “giữ nguyên” hay “xóa”?
- Field có null nghĩa “xóa” hay “chưa xác định”?
- Nếu hai nguồn cập nhật hai fields khác nhau, revision global hay per-field?
- Nếu hai nguồn sửa cùng field, authority nào thắng?
- Có thể thực hiện patch một cách nguyên tử trong storage không?

Không dùng blind map merge hoặc update tất cả fields bằng payload mới nếu nguồn chỉ gửi partial update.

### 8.2. Version do ai cấp?

| Ordering field | Ưu điểm | Giới hạn |
|---|---|---|
| Source revision tăng tuần tự | Thể hiện thứ tự nguồn | Nguồn phải bảo đảm độ bền và phạm vi |
| Authority/database version | Có một chủ sở hữu quyết định | Phải truyền version vào event |
| Event time | Hữu ích phân bucket | Cùng timestamp, clock skew, corrections |
| Ingestion time | Dễ ghi ở collector | Thứ tự nhận khác thứ tự nghiệp vụ |
| Source physical timestamp | Thuận tiện audit | Clock lệch, không có total order |
| Source priority + revision | Có rule cho nhiều nguồn | Cần governance khi nguồn thay đổi |
| Payload hash | Phát hiện duplicate/conflict | Không diễn đạt cái nào mới hơn |

Nếu nhiều nguồn độc lập không chia sẻ version authority, không thể suy một thứ tự **đúng nghiệp vụ** chỉ bằng cách so <code>receivedAt</code>. Có thể cần ownership priority, reconciliation, vector clocks hoặc một CRDT phù hợp loại dữ liệu.

### 8.3. Equal-revision conflict

Nếu cùng eventId/revision nhưng payload khác, một tie-breaker có thể cho kết quả **deterministic** (ví dụ source priority), nhưng không chứng minh kết quả chính xác hơn. Với dữ liệu an toàn/tài chính, thường phải cách ly và giải quyết conflict thay vì âm thầm chọn bản có lexical hash lớn hơn.

Nếu business cho phép chọn theo tuple <code>(domainRevision, sourcePriority, stableOperationId)</code>, ghi rõ rule và test bằng cách đảo mọi thứ tự messages. Không để thứ tự xử lý thread hoặc timestamp hệ điều hành trở thành tie-breaker tình cờ.

### 8.4. Tính chất của một merge tốt

- **Idempotent:** <code>merge(merge(state,e),e) = merge(state,e)</code>.
- **Convergent:** replay cùng tập revisions cho cùng canonical value.
- **Order independent:** không phụ thuộc arrival order khi version và conflict policy cho phép.
- **Auditable:** có thể giải thích vì sao rev3 được chọn và rev2 bị bỏ.
- **Bounded:** lỗi poison message không làm consumer retry vô hạn.

Các tính chất trên không tự có nếu operation là cộng số, append list, thay TTL hoặc thay receivedAt mỗi retry. Phải thiết kế merge và side effects trong cả workflow.

## 9. Watermark là tiến triển event time, không phải đồng hồ hệ thống

Trong stream processing, **watermark** biểu diễn một mốc tiến triển của event time dùng để quyết định một window có thể phát/finalize kết quả. Một chiến lược phổ biến:

\[
W = \max(\text{eventTime đã thấy}) - \Delta
\]

Trong đó <code>Δ</code> là mức lệch thứ tự dự kiến. Đây chỉ là **một cách tạo watermark**, không phải quy tắc bắt buộc cho mọi stream processor.

~~~text
max eventTime đã quan sát: 08:12:00
out-of-order bound:       00:03:00
watermark:                08:09:00
~~~

Một event 08:05 nhận lúc này đã nằm sau watermark; nó vẫn có thể được lưu raw hoặc cập nhật window tùy allowed lateness/retention. Watermark không tự là lệnh “xóa mọi record cũ hơn”.

### 9.1. Allowed lateness là khái niệm riêng

Với cửa sổ [08:00,08:10):

- Processor có thể phát kết quả ban đầu khi watermark vượt 08:10.
- Nếu allowed lateness là 5 phút **event time**, kết quả có thể còn được cập nhật cho tới khi watermark vượt 08:15, tùy semantics của framework.
- Một event đến sau mốc cuối có thể đi qua side output/quarantine hoặc workflow historical correction.

Không mặc định Spark, Flink, Kafka Streams và các nhà cung cấp dịch vụ dùng cùng từ vựng hay cùng hành vi sau window closure. Tên “grace period”, “allowed lateness”, “retraction/update mode” có semantics khác nhau theo công cụ/phiên bản.

### 9.2. Một nguồn im lặng có thể giữ watermark

Nếu hệ tổng hợp watermark từ nhiều partitions/sources, một source không phát event có thể kéo dài thời gian chờ đóng windows. Một số processors có cơ chế idleness detection, per-partition watermark và merge watermarks. Cần xác định cách xử lý source offline thay vì tự dùng <code>Instant.now()</code> làm watermark cho mọi thiết bị.

### 9.3. Watermark không phải retention

Watermark phục vụ **kết quả theo event-time windows**. Retention quy định dữ liệu/corrections còn được giữ và cho phép sửa trong bao lâu. Một event đến sau allowed lateness nhưng trước retention cutoff có thể vẫn ghi raw được, nhưng aggregate finalized cần recompute ngoài luồng.

### 9.4. Một policy minh họa

| Lateness | Xử lý | Lý do |
|---|---|---|
| Dưới 30 giây | Normal online path | Theo dõi độ trễ |
| 30 giây đến 10 phút | Late accepted, update windows | Có thể emit correction |
| 10 phút đến 24 giờ | Raw + scheduled recompute | Vượt grace của online processor |
| Trên 24 giờ | Quarantine/operational review | Phụ thuộc retention |
| Event time tương lai quá ngưỡng | Clock-skew validation | Không tự sửa bằng time nhận |

Các ngưỡng này **chỉ là ví dụ**, không phải cấu hình khuyến nghị cho mọi nghiệp vụ.

## 10. Window aggregation: late events và revisions thay đổi kết quả

Ví dụ tính nhiệt độ trung bình trong phút [08:00,08:01):

~~~text
e-101 rev1: time=08:00:00, value=24.5
e-102 rev1: time=08:00:10, value=24.7

sum=49.2, count=2, avg=24.6
~~~

Đến sau:

~~~text
e-104 rev1: time=08:00:10, value=24.8 (event KHÁC e-102)
e-102 rev2: time=08:00:10, value=24.9 (thay rev1)
~~~

Canonical đúng:

~~~text
e-101 = 24.5
e-102 = 24.9
e-104 = 24.8

sum=74.2, count=3, avg≈24.733333
~~~

Nếu cứ cộng mỗi message nhận vào window, retry e-101 và hai versions e-102 sẽ bị đếm nhiều lần. Khi thay rev1 bằng rev2, phải trừ contribution cũ rồi cộng mới:

~~~text
sum'   = sum - oldValue + newValue
count' = count   (vẫn cùng một logical event)
~~~

Còn khi thêm e-104, đây là một event khác:

~~~text
sum'   = sum + 24.8
count' = count + 1
~~~

### 10.1. Ba cách cập nhật aggregate

| Chiến lược | Cách làm | Trade-off |
|---|---|---|
| Recompute window | Query canonical rồi tính lại | Dễ tin cậy, tốn đọc/CPU |
| Delta/retraction | Trừ old, cộng new | Nhanh nhưng cần đúng idempotency |
| Versioned materialization | Mỗi aggregate có revision | Audit tốt; thêm lifecycle |

Không áp delta hai lần khi consumer crash sau khi update aggregate nhưng trước checkpoint. Với multi-store updates, outbox và replay/recompute giúp khôi phục đúng.

### 10.2. Tổng hợp nào khó sửa?

- **SUM, COUNT:** có phép inverse nếu biết old contribution và state updates an toàn.
- **AVG:** duy trì sum/count, không lấy “trung bình của các trung bình” thiếu trọng số.
- **MIN, MAX:** nếu điểm cực trị bị sửa/xóa, thường phải tìm lại extrema.
- **Median, percentile:** không có inverse đơn giản, đặc biệt approximate sketches.
- **Distinct count:** cần event identity/dedupe và cơ chế rút lại membership.
- **Rate/windowed ratio:** correction ở bucket cũ có thể ảnh hưởng nhiều kết quả downstream.

### 10.3. Công bố finality và revision

Một giá trị dashboard có thể thay đổi sau khi gửi tới client:

~~~json
{
  "windowStart": "2026-11-29T08:00:00Z",
  "windowEnd": "2026-11-29T08:01:00Z",
  "avgTemperature": 24.733333,
  "count": 3,
  "revision": 4,
  "isFinalWithinOnlineGrace": false,
  "updatedAt": "2026-11-29T08:12:03Z"
}
~~~

“Final” có thể chỉ là final trong cửa sổ online ingestion; một historical restatement sau backfill vẫn có thể xảy ra. Nếu báo cáo kế toán cần đóng kỳ không thể sửa, phải tách bản báo cáo đã công bố và các adjustment entries.

## 11. Correction thay đổi eventTime: cần rekey/bucket relocation

Ví dụ:

~~~text
e-201 rev1:
  eventTime=08:01:05, value=25.0

e-201 rev2:
  eventTime=07:59:58, value=25.0
  reason=clock-adjustment
~~~

Nếu partition/index của kho theo eventTime, rev2 phải di chuyển sang bucket/chunk khác. Chỉ ghi rev2 vào vị trí mới mà không xử lý rev1 cũ sẽ khiến cùng logical event hiện diện ở cả hai cửa sổ.

### 11.1. Quy trình relocation

1. Xác định stable logical event ID.
2. Đọc current eventTime, revision và old contribution.
3. Kiểm tra incoming revision và conflict policy.
4. Cập nhật canonical identity record.
5. Tombstone/xóa projection ở old bucket, ghi projection new bucket.
6. Recompute old và new aggregates.
7. Ghi checkpoint hoặc reconciliation task nếu các bước không cùng transaction.
8. Đối soát rằng không có cùng event identity xuất hiện hai lần trong canonical view.

Nếu raw history immutable, vẫn giữ cả rev1 và rev2 để audit. Nếu phép sửa nằm ngoài retention, cần archive restore/quarantine/rejection có lý do, không chỉ thành công ở bảng mới rồi để dashboard cũ sai.

### 11.2. Lệch đồng hồ và precision

Thiết bị clock reset có thể gửi hàng trăm events với cùng timestamp. Nếu khóa chỉ có timestamp, dữ liệu bị ghi đè. Dùng stable eventId/producer sequence, lưu clock-skew metrics và tránh thay tất cả event times bằng ingestion time khi nghiệp vụ cần timeline thật.

## 12. Duplicate có thể do queue/consumer chứ không phải producer

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant C as Java Consumer
    participant S as Canonical Store
    Q->>C: e-101
    C->>S: Upsert e-101
    S-->>C: Commit OK
    Note over C: Crash trước khi ACK queue
    Q->>C: Redelivery e-101
    C->>S: Upsert e-101
    S-->>C: No-op nếu idempotent
    C-->>Q: ACK
~~~

**At-least-once delivery** cần **idempotent effect**. Một queue/stream processor có chế độ exactly-once trong phạm vi của nó không tự tạo transaction với mọi external database.

### 12.1. Dedupe key và canonical key khác nhau

~~~text
dedupeKey    = tenantId + sourceId + eventId + revision
canonicalKey = tenantId + sourceId + eventId
~~~

Dedupe key phân biệt các lần sửa của một event để phát hiện retry cùng revision. Canonical key dùng để chọn revision cuối. Nếu dùng dedupe key làm canonical identity, rev2 thành một row khác rev1 mà không có bước chọn bản hiện hành.

### 12.2. ACK/checkpoint ở đúng ranh giới

1. Nhận và xác thực tenant/source.
2. Validate schema, units, thời gian và identity.
3. Ghi raw, áp canonical merge hoặc ghi vào transactional outbox.
4. Chỉ ACK/checkpoint khi các bước bắt buộc đã đạt durable outcome theo hợp đồng.
5. Nếu timeout, đối soát theo stable key; không tạo ID mới.
6. Quarantine permanent validation conflicts thay vì retry vô hạn.

Nếu raw/canonical/aggregates nằm ở ba kho, không thể coi ba bước writes là một ACID transaction chỉ vì cùng hàm Java gọi chúng. Dùng outbox, idempotent projectors và reconciliation.

### 12.3. Dedupe retention phải phù hợp replay

Giả sử dedupe keys chỉ giữ 24 giờ nhưng broker có thể replay sau 7 ngày: một event cũ có thể bị tính lại. Cần giữ dedupe state lâu theo contract replay **hoặc** canonical merge tự idempotent trong toàn bộ thời gian event còn hợp lệ.

## 13. Append-only, canonical upsert và versioned history

| Mô hình | Dữ liệu lưu | Phù hợp | Điểm yếu |
|---|---|---|---|
| Raw append-only | Mỗi bản nhận/revision | Audit, replay | Query cần dedupe |
| Canonical upsert | Một record mỗi logical event | Query nhanh | Không giữ revisions nếu không có raw |
| Versioned rows | Một record mỗi event+revision | Historical corrections | Chọn latest khi query |
| Time-slot state | Một value mỗi dimension+time slot | Sensor sampling theo slot | Có thể làm mất nhiều mẫu cùng timestamp |
| Window aggregates | Sum/count/min/max theo bucket | Dashboard | Sửa khi late/correction |
| Search projection | Một document theo stable ID | Search/filter | Refresh lag và index rebuild |

### 13.1. Append-only không tự trả canonical result

Query phải chọn một revision trong nhóm <code>(tenantId,sourceId,eventId)</code> **trước khi** tính COUNT/SUM; không đọc mọi revisions như events độc lập. Nếu revision sửa eventTime, latest record có thể chuyển window. Một window query cũ chỉ nhìn revisions “có eventTime thuộc window đó” chưa chắc loại được stale rev1 nếu rev2 nằm ở window khác; cần canonical identity index hoặc điều kiện thích hợp.

### 13.2. Conditional upsert cần atomicity

Mẫu logic:

~~~text
if current missing -> INSERT
else if incoming.rev > current.rev -> UPDATE
else if equal revision and same payload -> NOOP
else -> STALE hoặc CONFLICT
~~~

Get rồi Put không có conditional write không an toàn dưới concurrency: writer rev3 có thể ghi trước, writer rev2 ghi sau và canonical bị rollback. Dùng atomic compare/update, CAS/LWT, versioned append + deterministic read hoặc serialize writes theo key khi cần.

### 13.3. Source-of-truth và khả năng khôi phục

Nếu MongoDB/SQL lưu history authoritative, time-series/search có thể rebuild như read models. Nếu nguồn duy nhất chỉ là stream retention ngắn, mất raw/canonical có thể gây mất dữ liệu thật. Cần retention/backup/RPO/RTO/replay được kiểm chứng, không gọi một bảng là “projection” rồi mặc định nó khôi phục được.

## 14. InfluxDB/time-series engine: trùng point không đồng nghĩa trùng event

Các time-series database thường tối ưu ghi/đọc nhiều phép đo theo measurement, tags, fields và timestamp. Cần hiểu chính xác **định nghĩa point identity** của engine/phiên bản đang dùng trước khi quyết định cách đưa event ID vào schema.

### 14.1. Một point trong InfluxDB 1.x/2.x dùng TSM

Trong nhiều deployment InfluxDB 1.x/2.x theo storage engine TSM, point identity được xác định bằng **measurement + tag set + timestamp**. Khi ghi trùng identity, field sets có thể được hợp nhất (union), và field cùng key nhận giá trị từ write mới theo semantics của engine.

Ví dụ line protocol minh họa:

~~~text
temperature,tenant=tenant-a,device=sensor-17 value=24.7 <event_time_ns>
temperature,tenant=tenant-a,device=sensor-17 quality="ok" <event_time_ns>
~~~

Hai dòng có cùng measurement, tags và timestamp nhưng **khác field keys**. Trên engine có duplicate-point union semantics, một logical point có thể chứa cả <code>value</code> và <code>quality</code>. Nếu cả hai ghi <code>value</code>, lần ghi sau có thể thay giá trị field tương ứng; điều này không phải một cơ chế so sánh business revision.

*Chú ý:* <code>&lt;event_time_ns&gt;</code> ở ví dụ là placeholder để diễn giải, không phải một dòng line protocol có thể chạy nguyên văn. Timestamp precision và duplicate semantics cần kiểm tra **đúng InfluxDB version/deployment**, nhất là các dòng InfluxDB 3/IOx có kiến trúc và cách hợp nhất khác. Không suy luật của TSM áp dụng cho mọi bản InfluxDB.

### 14.2. Trùng timestamp của hai events có nguy cơ bị gộp point

Nếu <code>e-102</code> và <code>e-104</code> cùng <code>(measurement,device,timestamp)</code>, ghi chúng dưới cùng tags có thể không giữ được hai mẫu độc lập theo cách ứng dụng mong muốn.

Có thể thêm <code>eventId</code> vào tag set để phân biệt, nhưng **tag cardinality** có thể tăng cực lớn (mỗi event ID tạo series/tag combination riêng), làm tăng metadata/index cost tùy version. Không mặc định “thêm eventId tag” là giải pháp tốt cho mọi sensor có hàng tỷ events.

Những lựa chọn khác:

- Nếu business định nghĩa **một value mỗi device/metric/timestamp**, coi đây là *slot merge*, có revision policy rõ.
- Nếu phải giữ **mọi event** kể cả cùng timestamp, lưu raw events ở kho có stable event key (ví dụ object/event log, SQL, document) rồi đưa metric đã chuẩn hóa/aggregate vào TSDB.
- Nếu TSDB version hỗ trợ data model có event identity phù hợp, đánh giá schema/index/cardinality và thử nghiệm duplicate semantics trước triển khai.
- Có thể tăng precision của timestamp khi nguồn có độ chính xác thật sự, nhưng **không phát minh nanoseconds** từ arrival order để che vấn đề identity.

### 14.3. Chọn số đo, tags và fields

- **Tags/indexed dimensions:** các chiều query phổ biến, cardinality được kiểm soát như tenant/device/metric group.
- **Fields:** giá trị số, quality, payload nhỏ không phải key định tuyến.
- **Timestamp:** event time chuẩn hóa, không phải receipt time nếu biểu đồ theo thời điểm đo.
- **Event identity/version:** giữ ở raw/canonical layer hoặc nơi engine quản lý được, không tự coi point key là event ID.

Một tag <code>tenantId</code> không thay permission. Cần chính sách tenant isolation, read/write authorization và tránh giữ secrets/PII trong tags.

### 14.4. Out-of-order writes vào time ranges cũ

Nhiều TSDB cho phép ghi mẫu có timestamp quá khứ nếu còn trong retention/window hỗ trợ, nhưng storage compaction, shard/chunk lifecycle, downsampling và retention có thể làm việc ghi cũ tốn kém hoặc bị từ chối theo policy. Một successful write không chứng minh aggregate đã được recompute; continuous tasks/downsampling có thể cần reprocessing hoặc manual correction.

## 15. TimescaleDB/PostgreSQL: upsert có điều kiện theo revision

TimescaleDB tận dụng PostgreSQL semantics với dữ liệu chia theo thời gian. Một lợi thế của PostgreSQL là có thể thực hiện **conditional UPSERT** dựa trên unique key; cần phân biệt một bảng identity thường với hypertable phân vùng theo thời gian.

### 15.1. Lưu canonical event identity ở bảng PostgreSQL

Ví dụ SQL (hệ dùng PostgreSQL tương thích):

~~~sql
CREATE TABLE telemetry_canonical (
    tenant_id       text NOT NULL,
    source_id       text NOT NULL,
    event_id        text NOT NULL,
    event_time      timestamptz NOT NULL,
    revision        bigint NOT NULL CHECK (revision > 0),
    temperature_c   numeric(8,3),
    payload_hash    text NOT NULL,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, source_id, event_id)
);
~~~

Unique key **không gồm event_time**. Nếu correction sửa eventTime, row canonical vẫn cùng identity. Đây là một **bảng PostgreSQL thông thường** trong ví dụ, không mặc định một hypertable theo event_time có thể có cùng unique constraint.

Upsert có điều kiện:

~~~sql
INSERT INTO telemetry_canonical (
    tenant_id, source_id, event_id,
    event_time, revision, temperature_c, payload_hash
) VALUES (
    :tenant_id, :source_id, :event_id,
    :event_time, :revision, :temperature_c, :payload_hash
)
ON CONFLICT (tenant_id, source_id, event_id)
DO UPDATE SET
    event_time = EXCLUDED.event_time,
    revision = EXCLUDED.revision,
    temperature_c = EXCLUDED.temperature_c,
    payload_hash = EXCLUDED.payload_hash,
    updated_at = now()
WHERE telemetry_canonical.revision < EXCLUDED.revision
RETURNING event_time, revision, temperature_c;
~~~

Các <code>:name</code> ở đây là placeholders kiểu named-parameter của một thư viện Java phù hợp (như Spring NamedParameterJdbcTemplate), **không phải bind syntax native của PostgreSQL JDBC PreparedStatement**. Với JDBC thuần, dùng dấu <code>?</code> theo vị trí.

### 15.2. Tại sao WHERE là phần quan trọng?

Giả sử canonical có rev3:

- incoming rev4 → UPDATE.
- incoming rev2 → không UPDATE, vì điều kiện sai.
- incoming rev3 → không UPDATE. Java vẫn phải đọc/hash-compare để phân biệt exact duplicate với conflicting payload cùng revision.

Một update count bằng 0 **không tự nói lý do**: có thể stale revision hoặc equal revision duplicate/conflict. Cần readback theo key và so revision/hash, hoặc một stored procedure/transaction design trả kết quả phân loại rõ.

### 15.3. Hypertable có ràng buộc riêng về unique indexes

Ở các hypertables của TimescaleDB, unique index/constraint thường phải bao gồm **mọi partitioning columns**. Nếu hypertable được partition theo <code>event_time</code>, không tự giả định có thể tạo một unique constraint chỉ trên <code>(tenant_id,source_id,event_id)</code> giống bảng bình thường.

Ví dụ conceptual key của hypertable:

~~~text
PRIMARY KEY (
  tenant_id, source_id, event_time, event_id
)
~~~

Ràng buộc này phân biệt cùng event ID ở **hai event times khác nhau**; nếu correction sửa time, chúng có thể cùng tồn tại. Do đó thường phải có **identity registry** độc lập theo stable event ID, hoặc versioned rows + query canonical phù hợp, kèm relocation/retraction.

Cú pháp tạo hypertable và chính sách chunk/compression có thể khác theo TimescaleDB version; cần kiểm tra version đã triển khai trước khi chạy DDL. Một ví dụ SQL table không thay thế integration test trên hypertable thật.

### 15.4. Late writes và chunk policies

Late event có thể chạm vào chunk cũ đã được nén/đổi trạng thái hoặc sắp hết retention. Khả năng update/delete/insert và chi phí có thể khác theo engine version và compression policy. Không tự chọn policy “chỉ chấp nhận dữ liệu 1 ngày” vì chunk cũ tốn sửa; cần phân loại historical corrections, recompute và lưu audit.

## 16. ClickHouse: background merge không phải upsert tức thời

ClickHouse thường phù hợp workload phân tích lớn, trong đó ghi append và tổng hợp theo cột hiệu quả. Một engine như <code>ReplacingMergeTree</code> có thể hỗ trợ lựa chọn một phiên bản trong lúc background merge theo **sorting key**, đặc biệt khi có version column.

Ví dụ khái niệm:

~~~sql
CREATE TABLE telemetry_versions
(
    tenant_id String,
    source_id String,
    event_id String,
    event_time DateTime64(3, 'UTC'),
    revision UInt64,
    temperature_c Float64
)
ENGINE = ReplacingMergeTree(revision)
PARTITION BY toYYYYMM(event_time)
ORDER BY (tenant_id, source_id, event_id);
~~~

**Không diễn giải** rằng mỗi INSERT ngay lập tức xóa bản cũ. Background merges là bất đồng bộ; truy vấn không xét đúng các versions có thể thấy nhiều rows trước merge. ClickHouse có <code>FINAL</code> hoặc chiến lược query theo version như aggregation trong các tình huống phù hợp, nhưng <code>FINAL</code> có chi phí và semantics phụ thuộc schema/partition/settings.

### 16.1. Sort key của ReplacingMergeTree là dedup identity

Trong ví dụ, <code>ORDER BY (tenant_id,source_id,event_id)</code> phục vụ nhận diện các versions có cùng logical key trong phạm vi merge được hỗ trợ. Nếu thay <code>ORDER BY</code> bằng <code>(tenant_id,source_id,event_time,event_id)</code>, correction đổi eventTime có thể trở thành một key khác và không được collapse như kỳ vọng.

Nhưng chọn <code>ORDER BY</code> không có event_time cũng ảnh hưởng locality và query efficiency. Không copy schema trên vào hệ dữ liệu thật mà không benchmark theo event-time range queries.

### 16.2. Partition boundary có thể làm duplicate sống lâu

Merges thường vận hành **trong phạm vi partition**. Nếu partition key là tháng eventTime và correction chuyển từ tháng 10 sang tháng 11, hai versions ở **hai partitions khác nhau** có thể không tự được hợp nhất bởi background merges. Cần thiết kế partitioning/dedup, DELETE/tombstone, hoặc xây canonical read logic riêng; không xem ReplacingMergeTree là global primary-key constraint.

### 16.3. Khi cần kết quả chính xác ngay

Nếu API cần một single canonical value, query phải biết xử lý versions và duplicates (ví dụ latest-by-revision với tie policy), hoặc đọc từ một canonical store có atomic conditional update. Không dùng kết quả analytics eventual như transaction confirmation mà không có consistency contract.

### 16.4. Historical correction và materialized views

Một materialized aggregate thường đã tiêu thụ rev1. Ghi rev2 vào source table không nhất thiết tự rút lại contribution cũ trong mọi materialized view. Cần changelog/retraction strategy, bảng versioned aggregate hoặc batch recompute có checkpoint.

## 17. Elasticsearch/OpenSearch: document ID khác timestamp

Search index có một khái niệm hữu ích: **document ID**. Nếu đặt <code>_id</code> ổn định dựa trên <code>(tenantId,sourceId,eventId)</code>, hai events cùng eventTime nhưng khác event ID vẫn là hai documents; retry cùng document ID có thể cập nhật cùng document thay vì sinh thêm.

~~~json
{
  "_id": "tenant-a|sensor-17|e-102",
  "_source": {
    "tenantId": "tenant-a",
    "sourceId": "sensor-17",
    "eventId": "e-102",
    "eventTime": "2026-11-29T08:00:10Z",
    "revision": 2,
    "temperatureC": 24.9
  }
}
~~~

Đây là mô hình document minh họa, không phải request API đầy đủ. Khi dùng Elasticsearch/OpenSearch, **indexing visibility** có thể trễ tới refresh, nên write acknowledgement và việc document xuất hiện trong search query không nhất thiết xảy ra cùng lúc.

### 17.1. ID cố định chưa đủ bảo vệ revision

Một request index rev3 rồi một request rev2 đến muộn, nếu cả hai đều ghi document không condition, rev2 vẫn có thể trở thành trạng thái cuối. Dùng external versioning/optimistic concurrency control tương ứng với engine/version khi có một nguồn version monotonic, hoặc serialized projector + reconciliation.

Internal index version hoặc sequence number không tự là business revision; cần hiểu phạm vi, semantics và policy mà API thực tế hỗ trợ. Cùng revision nhưng payload khác vẫn là conflict cần giải quyết.

### 17.2. Time-based indexes và rekey

Nếu index được chọn theo tháng **eventTime**, correction thay eventTime có thể làm document chuyển sang một index khác:

~~~text
telemetry-2026-10: _id=tenant-a|sensor-17|e-201
telemetry-2026-11: _id=tenant-a|sensor-17|e-201
~~~

Dù cùng <code>_id</code>, hai documents có thể tồn tại trong **hai indexes khác nhau**. Cần delete/tombstone old index hoặc reconciliation qua stable event registry; alias/query trên nhiều indexes có thể thấy duplicates nếu bỏ quên migration.

### 17.3. Search không thay nguồn dữ liệu gốc

Search index tối ưu filter/text search/aggregations theo những quy tắc riêng. Nó có thể rebuild từ raw source và không nên mặc nhiên được coi là nơi duy nhất lưu correction history. Dùng stable IDs, mapping/schema version, indexing lag metrics và dead-letter handling.

## 18. Đối chiếu các kho với cùng bài toán duplicate timestamp

| Kho/kiểu lưu trữ | Logical identity thường dùng | Điểm cần kiểm tra khi trùng time/revision |
|---|---|---|
| InfluxDB TSM point model | Measurement + tags + timestamp | Duplicate point fields merge/overwrite theo phiên bản; tag cardinality |
| TimescaleDB/PostgreSQL | Unique constraint theo event ID hoặc key có time | Hypertable unique restrictions, late chunk writes, CAS |
| ClickHouse ReplacingMergeTree | Sorting key + version trong merge scope | Background merge eventual, partition boundary |
| Elasticsearch/OpenSearch | Index + document ID | External version/OCC, refresh lag, index relocation |
| MongoDB canonical collection | Unique key tenant+source+eventId | Atomic conditional update, indexing, change events |
| Cassandra timeline table | Partition key + clustering columns | Stable eventId trong PK, timestamp-based conflict != business revision |
| Redis cache/dedupe | Key namespace + TTL | TTL expiry, atomic command/conditional script, không giữ history vĩnh viễn |
| Neo4j graph projection | Node/relationship business keys | MERGE + uniqueness + out-of-order version guards |

### 18.1. Chọn công nghệ theo quyền sở hữu dữ liệu

Một chiến lược thực tế trong hệ Java có thể là:

~~~mermaid
flowchart TD
    A["Producer events"] --> B["Durable event log / outbox"]
    B --> C["Canonical identity store"]
    C --> D["Time-series measurements"]
    C --> E["Analytics ClickHouse"]
    C --> F["Search projection"]
    C --> G["Redis cache"]
    C --> H["Neo4j graph read model"]
~~~

Không phải hệ thống nào cũng cần tất cả. Mục tiêu của sơ đồ là: một identity/revision contract áp dụng nhất quán, mỗi projection dùng đúng semantics kho của nó và có thể được kiểm tra/rebuild.

### 18.2. Khác nhau giữa “same key” và “same timestamp”

Một database có uniqueness trên document ID/primary key không tự coi hai records trùng timestamp là duplicate. Ngược lại, một TSDB có point identity dựa trên timestamp+tags có thể gộp nhiều logical events nếu schema thiếu event identity. Không chuyển quy tắc của engine A sang engine B chỉ vì cùng gọi là “time-series data”.

### 18.3. Phiên bản là một phần của giải pháp

Duplicate handling, indexing, compaction, LWT/upsert, compression policy và query visibility thay đổi theo engine/version/deployment. Trước khi đưa một policy vào production, cần chạy integration test trên **phiên bản thực**, thay vì dùng một ví dụ SQL/line protocol của bản khác làm bảo đảm.

## 19. Java event contract: chuẩn hóa trước khi ghi

Một ingestion pipeline cần xác định schema từ nguồn. Ví dụ Java 17:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record TelemetryEvent(
        String tenantId,
        String sourceId,
        String eventId,
        Instant eventTime,
        long revision,
        BigDecimal temperatureC,
        String payloadHash,
        Instant receivedAt
) {}
~~~

Các field có vai trò khác nhau:

- <code>tenantId</code>/<code>sourceId</code>/<code>eventId</code>: định danh logical event có namespace.
- <code>eventTime</code>: nơi event thuộc về trên timeline, có thể bị correction theo contract.
- <code>revision</code>: thứ tự phiên bản **do authoritative producer cấp**.
- <code>temperatureC</code>: giá trị đã chuẩn hóa đơn vị.
- <code>payloadHash</code>: dấu vân tay **của nội dung canonicalized**, dùng phát hiện equal-version conflict.
- <code>receivedAt</code>: thời gian collector ghi nhận; không tự làm revision.

### 19.1. Validation và clock skew

~~~java
import java.time.Duration;
import java.time.Instant;

static void validate(TelemetryEvent e, Instant now) {
    if (e == null ||
        e.tenantId() == null || e.tenantId().isBlank() ||
        e.sourceId() == null || e.sourceId().isBlank() ||
        e.eventId() == null || e.eventId().isBlank() ||
        e.eventTime() == null || e.revision() <= 0 ||
        e.temperatureC() == null ||
        e.payloadHash() == null || e.payloadHash().isBlank()) {
        throw new IllegalArgumentException(
                "Missing required telemetry fields");
    }

    // Policy ví dụ, không phải limit phổ quát.
    if (e.eventTime().isAfter(now.plus(Duration.ofMinutes(5)))) {
        throw new IllegalArgumentException(
                "Event time is too far in future");
    }
}
~~~

Không chặn mọi event cũ trong schema validator; backfill hợp lệ có thể cần lịch sử cũ. Lateness acceptance là **business policy**, độc lập với validation của dữ liệu nhập.

### 19.2. Canonical payload hash phải ổn định

Hash nên tính từ **normalized content**: units, scale, UTC timestamp, field names/value types, map-key ordering được quy định. Không hash <code>receivedAt</code>, trace ID hoặc thứ tự properties JSON rồi xem retries có hash khác là logical event mới.

Với temperature, hai biểu diễn <code>24.50</code> và <code>24.5</code> có thể cùng giá trị đo tùy business precision; chọn rounding/scale policy trước khi hash. Nếu precision gốc có giá trị pháp lý, giữ raw source representation trong audit.

### 19.3. Source ID phải từ nguồn đã xác thực

Không để một device tự ghi sourceId của device khác, kể cả khi chuỗi tenantId trong event là hợp lệ. Xác thực credential/certificate/IAM và map quyền producer vào tenant/source ở ingestion boundary.

### 19.4. Schema metadata đầy đủ

~~~text
eventId       stable
eventTime     UTC, precision rõ
revision      monotonic theo eventId/entity
measurement   metric + unit + schemaVersion
value         typed
sourceId      authenticated producer identity
receivedAt    server-generated metadata
operation     INSERT / CORRECT / RETRACT nếu có
~~~

Đây là bản hợp đồng mẫu; một nguồn dữ liệu có thể thiếu revision nhưng lúc đó phải có chiến lược ordering riêng, không tự gán currentTimeMillis làm phiên bản nghiệp vụ.

## 20. Java conditional merge: ví dụ PostgreSQL canonical store

Một cách để minh họa atomic conditional update là dùng bảng PostgreSQL <code>telemetry_canonical</code> ở phần 15. Java sử dụng <code>NamedParameterJdbcTemplate</code> (Spring JDBC), và nếu cần history/TSDB thì thêm projector riêng. PostgreSQL là **một ví dụ triển khai**, không có nghĩa mọi kho chuyên dụng đều dùng SQL.

### 20.1. Kết quả merge

~~~java
public enum MergeOutcome {
    APPLIED,
    DUPLICATE_NOOP,
    STALE_IGNORED,
    CONFLICT_QUARANTINED
}
~~~

<code>APPLIED</code> trong ví dụ bao gồm INSERT hoặc UPDATE, bởi affected-row count không phân biệt chặt hai loại đó nếu chưa dùng RETURNING/metadata khác.

### 20.2. Atomic upsert theo revision

~~~sql
INSERT INTO telemetry_canonical (
    tenant_id, source_id, event_id,
    event_time, revision, temperature_c, payload_hash
) VALUES (
    :tenantId, :sourceId, :eventId,
    :eventTime, :revision, :temperatureC, :payloadHash
)
ON CONFLICT (tenant_id, source_id, event_id)
DO UPDATE SET
    event_time = EXCLUDED.event_time,
    revision = EXCLUDED.revision,
    temperature_c = EXCLUDED.temperature_c,
    payload_hash = EXCLUDED.payload_hash,
    updated_at = now()
WHERE telemetry_canonical.revision < EXCLUDED.revision;
~~~

Các placeholders <code>:name</code> do Spring named-parameter layer xử lý; JDBC thuần dùng <code>?</code> theo vị trí. Điều kiện trên cùng UPSERT đảm bảo revision cũ không ghi đè revision cao hơn dưới những race mà Get-then-Put không condition dễ gặp.

### 20.3. Repository Java tối giản

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public final class CanonicalTelemetryRepository {
    private final NamedParameterJdbcTemplate db;

    public CanonicalTelemetryRepository(
            NamedParameterJdbcTemplate db) {
        this.db = db;
    }

    private static final String UPSERT = """
        INSERT INTO telemetry_canonical (
            tenant_id, source_id, event_id,
            event_time, revision, temperature_c, payload_hash
        ) VALUES (
            :tenantId, :sourceId, :eventId,
            :eventTime, :revision, :temperatureC, :payloadHash
        )
        ON CONFLICT (tenant_id, source_id, event_id)
        DO UPDATE SET
            event_time = EXCLUDED.event_time,
            revision = EXCLUDED.revision,
            temperature_c = EXCLUDED.temperature_c,
            payload_hash = EXCLUDED.payload_hash,
            updated_at = now()
        WHERE telemetry_canonical.revision < EXCLUDED.revision
        """;

    private static final String READ_CURRENT = """
        SELECT revision, payload_hash
        FROM telemetry_canonical
        WHERE tenant_id = :tenantId
          AND source_id = :sourceId
          AND event_id = :eventId
        """;

    public MergeOutcome merge(TelemetryEvent e) {
        validate(e, Instant.now());

        var params = new MapSqlParameterSource()
                .addValue("tenantId", e.tenantId())
                .addValue("sourceId", e.sourceId())
                .addValue("eventId", e.eventId())
                .addValue("eventTime", e.eventTime())
                .addValue("revision", e.revision())
                .addValue("temperatureC", e.temperatureC())
                .addValue("payloadHash", e.payloadHash());

        int changed = db.update(UPSERT, params);
        if (changed == 1) {
            return MergeOutcome.APPLIED;
        }

        List<CurrentVersion> rows = db.query(
                READ_CURRENT, params,
                (rs, rowNum) -> new CurrentVersion(
                    rs.getLong("revision"),
                    rs.getString("payload_hash")));

        if (rows.size() != 1) {
            throw new IllegalStateException(
                    "Canonical row changed; reconcile/retry");
        }
        var current = rows.get(0);

        if (e.revision() < current.revision()) {
            return MergeOutcome.STALE_IGNORED;
        }
        if (e.revision() == current.revision()) {
            return e.payloadHash().equals(current.payloadHash())
                    ? MergeOutcome.DUPLICATE_NOOP
                    : MergeOutcome.CONFLICT_QUARANTINED;
        }
        throw new IllegalStateException(
                "Concurrent change; bounded retry required");
    }

    private record CurrentVersion(
            long revision, String payloadHash) {}
}
~~~

Đoạn code giả định hàm <code>validate</code> ở phần trước nằm trong phạm vi truy cập phù hợp khi triển khai thật; nếu tách thành class khác, gọi qua validator/service đã định nghĩa.

### 20.4. Race ở bước phân loại sau UPSERT

Sau khi UPSERT bị từ chối vì không thắng revision hiện tại, một writer khác có thể nâng revision tiếp trước khi Java đọc row để phân loại. Giá trị readback là trạng thái tại thời điểm SELECT, không nhất thiết là trạng thái lúc UPSERT vừa bị từ chối.

Nếu business cần **kết quả duplicate/conflict tuyệt đối tuyến tính** cho mỗi attempt, phải thiết kế transaction isolation/locking hoặc stored procedure/RETURNING hợp lệ rồi test concurrency. Invariant canonical **không được rollback revision** vẫn phải đúng trước tiên.

### 20.5. Sửa eventTime cần outbox cho projections

Code trên cập nhật identity row, nhưng **chưa sửa aggregate** hay xóa time-series sample ở bucket cũ. Trong production:

1. Ghi canonical update và outbox correction task trong cùng database transaction khi có thể.
2. Projectors xử lý old/new event-time buckets, remove old contribution và add new.
3. Idempotent correction ID ngăn áp delta hai lần.
4. Recompute/đối soát định kỳ với canonical.
5. Không cho rằng Spring transaction PostgreSQL có thể rollback ClickHouse, Redis hoặc search write.

### 20.6. Không dùng một Java map merge thay CAS

Dù có thể gọi <code>Map.putAll</code> rồi PutItem/UpdateOne, việc so revision phải nằm trong một phép atomic conditional update của backend hoặc một transaction có lock; so sánh trong JVM rồi gửi write không condition sẽ bị concurrent writers ghi đè nhau.

## 21. Pipeline Java: ACK queue và ranh giới giao dịch

Một sơ đồ luồng xử lý:

~~~mermaid
flowchart TD
    A["Receive event"] --> B["Authenticate source + tenant"]
    B --> C["Validate schema/time/identity"]
    C --> D["Raw append + conditional canonical merge"]
    D --> E{"Conflict?"}
    E -->|Yes| F["Durable quarantine + alert"]
    E -->|No| G["Commit canonical + outbox"]
    G --> H["ACK queue offset"]
    H --> I["Async projections: TSDB, analytics, search"]
    I --> J["Checkpoint + reconciliation"]
~~~

Đây là kiến trúc mẫu có canonical authority. Nếu nguồn sự thật là MongoDB Order + outbox, canonical stage có thể là MongoDB, và các stages khác là projections; **không mặc định phải bổ sung PostgreSQL** chỉ vì ví dụ ở phần 20 dùng Spring JDBC.

### 21.1. Các điểm lỗi và đường phục hồi

| Lỗi ở thời điểm | Hệ quả có thể xảy ra | Khôi phục |
|---|---|---|
| Trước raw append | Message chưa lưu | Redelivery |
| Raw commit, crash trước canonical | Raw có, canonical thiếu | Replay từ raw |
| Canonical commit, trước queue ACK | Message bị gửi lại | Conditional merge no-op |
| Canonical commit, TSDB chưa cập nhật | Biểu đồ cũ | Outbox/projector lag |
| TSDB đã ghi, checkpoint chưa ghi | Projector lặp write | Hiểu point collision/idempotency |
| Aggregate delta đã cộng, ACK mất | Có nguy cơ cộng đôi | Correction ID dedupe/recompute |
| Search reindex new bucket, old index chưa xóa | Hai documents cùng logical ID | Relocation job + reconciliation |
| Source retention hết hạn | Không thể replay đầy đủ | Snapshot/backup hoặc chấp nhận mất data theo SLA |

### 21.2. Mỗi projection phải idempotent theo đúng engine

Event <code>e-102 rev2</code> có thể cần:

- **Time-series:** cập nhật point theo slot policy hoặc ghi versioned sample; không tự coi timestamp là event ID.
- **ClickHouse:** append version; aggregate query phải tính latest-by-version hoặc dựa trên materialized canonical view đã hợp nhất.
- **Search:** dùng stable document ID và version guard, có logic xóa document ở old time index nếu eventTime đổi.
- **MongoDB:** conditional update theo business revision, unique compound index.
- **Cassandra:** primary key có stable event ID hoặc clustering tie-breaker; timestamp-based conflict không đồng nghĩa revision-based ordering.
- **Redis:** cache value có version/TTL, không để projector rev1 ghi đè rev3.
- **Neo4j:** MERGE theo stable node identity, version guards cho mutable state; không tăng counter mỗi retry.

Queue “có eventId” chưa đủ: từng projector phải dùng eventId đúng trong key/condition/operation.

### 21.3. Backpressure và phân luồng

Khi nhận 100.000 events cũ cho một tenant, không tạo 100.000 futures rồi đẩy thẳng vào tất cả storage connections. Dùng bounded concurrency, separate capacity budgets cho online vs backfill, batch size theo backend, deadline và checkpoint. Đo retry/throttle, tránh để repair traffic làm mất SLA online.

### 21.4. Ordering trong queue có phạm vi

Một broker có thể giữ thứ tự **trong một partition**, không bảo đảm thứ tự toàn bộ tenant/cluster. Nếu revisions cùng logical event phân vào nhiều partitions, chúng có thể đến consumer khác nhau; conditional merge vẫn phải bảo vệ canonical version. Có thể dùng partition key theo source/entity để giảm race, nhưng vẫn cần xử lý duplicate.

### 21.5. ACK và “exactly once”

ACK broker **sau** durable canonical commit giúp tránh mất event nhưng có cửa sổ crash gây redelivery. Kết quả đúng cần idempotent merge. Không tuyên bố exactly-once effect xuyên MongoDB/Redis/Cassandra/Neo4j chỉ vì broker hỗ trợ transactional producer/stream processing trong phạm vi riêng.

## 22. Truy vấn event-time windows sau khi có correction

Nếu raw/history lưu nhiều revisions, **chọn canonical revision trước khi lọc eventTime**. Ví dụ PostgreSQL với bảng lịch sử giả định <code>telemetry_event_versions</code>:

~~~sql
WITH latest AS (
    SELECT DISTINCT ON (
        tenant_id, source_id, event_id
    )
        tenant_id, source_id, event_id,
        event_time, revision, temperature_c
    FROM telemetry_event_versions
    ORDER BY
        tenant_id, source_id, event_id,
        revision DESC
)
SELECT
    date_trunc('minute', event_time) AS minute_start,
    count(*) AS sample_count,
    avg(temperature_c) AS avg_temperature_c
FROM latest
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY 1
ORDER BY 1;
~~~

SQL dùng named parameters của framework Java, không phải JDBC positional placeholders. Cần tạo bảng lịch sử và indexes riêng nếu chạy ví dụ; đây không phải bảng được tạo trong phần 15.

### 22.1. Vì sao WHERE eventTime ở sau latest?

Nếu e-201 rev1 ở 08:01, rev2 sửa về 07:59, query trước tiên lọc [08:00,08:10) sẽ **loại rev2** rồi chọn rev1 như bản hiện hành — sai. Trước tiên chọn highest revision của logical event, sau đó lọc eventTime của bản được chọn mới đúng.

**Đổi lại:** chọn latest trên toàn raw history có thể rất tốn kém. Production thường materialize canonical table có index theo tenant/source/eventTime hoặc một projection chuyên dụng, thay vì dùng truy vấn toàn history cho mọi dashboard refresh.

### 22.2. Một value mỗi slot khác nhiều samples cùng timestamp

Nếu business chỉ muốn một value cho mỗi <code>(device,metric,minuteBucket)</code>, có thể định nghĩa slot-state merge. Nếu business muốn mọi sample, hai events khác ID nhưng cùng timestamp phải được giữ cả hai; một <code>GROUP BY timestamp</code> rồi lấy <code>max(value)</code> không thể thay thế event identity.

### 22.3. Stable ordering cho pagination

Khi liệt kê samples theo thời gian, dùng sort tuple gồm <code>eventTime</code>, <code>sourceId</code> và <code>eventId</code> để phân biệt nhiều events cùng timestamp. Cursor chỉ có timestamp có thể bỏ sót phần tử đứng sau trong cùng mốc. Nếu historical correction thay eventTime giữa các trang, cursor không phải snapshot bất biến; định nghĩa watermark/snapshot/version contract nếu cần.

## 23. Late writes gặp retention, compression và backfill

### 23.1. Retention cutoff là một quyết định nghiệp vụ

Giả sử raw events chỉ giữ 30 ngày nhưng dashboard giữ 365 ngày. Một correction đến sau 45 ngày có thể cần khôi phục raw ở archive, điều chỉnh historical aggregate bằng một workflow riêng hoặc được từ chối/quarantine theo contract. Không cho một write “đã ACK” ở canonical layer rồi bỏ qua việc sửa downstream report mà không có trạng thái/cảnh báo.

### 23.2. Storage lifecycle khác nhau theo engine

- **Time-series DB:** shard/time range cũ có thể đã downsampled hoặc bị xóa do retention.
- **TimescaleDB:** chunk cũ có thể được nén/áp chính sách khác; update/delete có chi phí hoặc ràng buộc theo version.
- **ClickHouse:** partition/merge/materialized views không tự suy retraction của revision cũ.
- **Search:** index theo tháng có thể đã archive; correction đòi reindex và xóa old document.
- **Cassandra:** TTL/tombstone/compaction ảnh hưởng đường ghi/đọc lịch sử, repair.
- **MongoDB:** TTL index, archive policy và write/read model consistency phải tương thích.

Một phép ghi thành công tại một store không chứng minh mọi materialized views đã đồng bộ.

### 23.3. Quy trình backfill có thể kiểm chứng

1. Đóng băng schema, identity và revision contract cho backfill.
2. Xác định nguồn lịch sử có checkpoint/snapshot tin cậy.
3. Gắn operation ID và schemaVersion cho từng batch.
4. Đi qua **cùng conditional merge rule** như online path.
5. Giới hạn concurrency/capacity để không làm nghẽn requests mới.
6. Đảm bảo online revision mới thắng backfill revision cũ, không dùng arrival order.
7. Đăng ký recompute cho mọi event-time buckets bị ảnh hưởng.
8. Đối chiếu distinct event IDs/revision hashes, counts và aggregate checksums theo tenant/source/day.
9. Công bố backfill complete khi DLQ/conflicts được phân loại và projections đạt convergence target.

### 23.4. Rebuild phải có thể lặp lại

Nếu pipeline lưu raw history đủ dài, chạy replay nhiều lần theo các thứ tự khác nhau phải cho **cùng canonical state** và aggregates (trong phạm vi numerical rounding policy). Nếu các projectors có side effect không-idempotent, kết quả sẽ không hội tụ; đó là lỗi contract, không chỉ lỗi hiệu năng.

## 24. Observability: đo chất lượng dữ liệu, không chỉ tốc độ ghi

| Metric | Điều phản ánh | Tín hiệu đáng cảnh báo |
|---|---|---|
| Event lateness p50/p95/p99 | Nguồn → collector trễ bao lâu | P99 vượt SLA |
| Processing lag | Collector → consumer backlog | Consumer yếu/quá tải |
| Duplicate delivery rate | Tỷ lệ cùng event/revision nhận lại | Producer/retry lỗi |
| Equal-revision conflict rate | Cùng key/version khác hash | Data contract bị vi phạm |
| Stale revision ignored | Out-of-order revisions | Nguồn/queue/consumer thay đổi |
| Future timestamp anomalies | Clock skew | Device clock reset |
| Late-after-watermark count | Vượt tiến trình event time | Window corrections tăng |
| Rejected-after-retention count | Dữ liệu không thể đưa vào lịch sử | Lost-data risk |
| Aggregate revisions/retractions | Sửa dashboard đã phát | Restatements tăng |
| Projection lag | Canonical → TSDB/search/analytics | Người dùng đọc stale |
| Reconciliation mismatches | Source vs projections sai | Chưa đạt correctness SLO |
| DLQ age | Conflict chưa xử lý | Gần hết replay retention |
| Hot old buckets | Backfill đổ vào chunk cũ | IO/compaction/throttling |

### 24.1. Không dùng từng eventId làm metric label

EventId, full timestamp và customerId có cardinality cực lớn. Không đẩy từng value vào metrics labels gây nổ cardinality. Dùng histograms/counters theo operation, tenant tier, source group hoặc error class; chi tiết event nằm trong audit store có phân quyền.

### 24.2. Audit quyết định merge

Một bản audit có thể lưu:

~~~text
operationId, tenantId, sourceId, eventId
incomingRevision / previousRevision
incomingHash / previousHash
mergeOutcome
eventTimeBefore / eventTimeAfter
receivedAt / processedAt
sourceSchemaVersion
recomputeTaskId / projectionCheckpoint
~~~

Không log raw PII, credentials hay payload không cần thiết. Với thông tin nhạy cảm, áp encryption/retention và kiểm soát quyền truy cập.

### 24.3. Định nghĩa Data Correctness SLO

Một pipeline ghi 10 ms nhưng bỏ mất 5% events vì same-timestamp collision là **sai dữ liệu**. SLO cần phản ánh tỷ lệ missing IDs, canonical conflicts, aggregate mismatches, thời gian tối đa xử lý late corrections và khả năng rebuild từ raw. Kiểm thử phục hồi phải kiểm tra **dữ liệu đúng**, không chỉ health endpoint.

## 25. Kiểm thử merge bằng pure function và đảo thứ tự nhận

Một bài test mạnh hơn “INSERT không ném exception” là chứng minh: **đảo thứ tự nhận revisions vẫn cho cùng canonical state**.

### 25.1. Hàm merge thuần ở domain layer

Giả sử <code>payloadHash</code> đã tính từ normalized payload. Một mô hình tối giản bằng Java 17:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

record EventRevision(
        String eventId,
        long revision,
        Instant eventTime,
        BigDecimal value,
        String payloadHash
) {}

enum Decision {
    INSERT, UPDATE, DUPLICATE, STALE, CONFLICT
}

record MergeResult(
        EventRevision current,
        Decision decision
) {}

static MergeResult merge(
        EventRevision current,
        EventRevision incoming) {

    if (incoming == null || incoming.revision() <= 0) {
        throw new IllegalArgumentException("Invalid revision");
    }
    if (current == null) {
        return new MergeResult(incoming, Decision.INSERT);
    }
    if (!current.eventId().equals(incoming.eventId())) {
        throw new IllegalArgumentException(
                "Cannot merge different event IDs");
    }

    if (incoming.revision() > current.revision()) {
        return new MergeResult(incoming, Decision.UPDATE);
    }
    if (incoming.revision() < current.revision()) {
        return new MergeResult(current, Decision.STALE);
    }
    if (current.payloadHash().equals(
            incoming.payloadHash())) {
        return new MergeResult(current, Decision.DUPLICATE);
    }
    return new MergeResult(current, Decision.CONFLICT);
}
~~~

Hàm này minh họa rule; **không** thay CAS của database, không quản lý raw history hay event relocation. Trong ứng dụng thật identity là tuple <code>(tenantId,sourceId,eventId)</code> chứ không chỉ eventId; cần kiểm tra null và normalized hash theo contract.

### 25.2. Property-based test theo permutations

Với ba revisions của e-102:

~~~text
rev1: value=24.7, hash=h1
rev2: value=24.9, hash=h2
rev3: value=25.1, hash=h3
~~~

Tất cả sáu permutations:

~~~text
1 2 3
1 3 2
2 1 3
2 3 1
3 1 2
3 2 1
~~~

đều phải kết thúc canonical revision 3, value=25.1 nếu revisions hợp lệ và không có conflicts. Thêm duplicate mỗi message 1–3 lần ở các vị trí ngẫu nhiên; kết quả cuối vẫn phải như nhau.

Hai event IDs khác nhau cùng timestamp phải đi qua **hai canonical identities**, không gọi merge như cùng event.

### 25.3. Các invariants cần assert

~~~text
For each (tenantId, sourceId, eventId):
  canonicalRevision = max(accepted revisions)
  canonicalPayload = content of canonicalRevision
  repeat same revision/hash -> no state change
  lower revision after higher -> no state change
  same revision, different hash -> explicit conflict
  time correction -> old slot no longer contributes
~~~

Nếu revisions do nhiều nguồn khác nhau cấp mà không cùng một authority, không dùng <code>max(revision)</code> trên số không so sánh được; phải áp quy tắc owner/priority cho từng namespace nguồn.

### 25.4. Race test trên backend thật

Pure function tuần tự không bảo đảm store đúng dưới concurrency. Hai threads ghi rev2 và rev3 cùng event ID, dùng barrier để cố bắt đầu đồng thời và lặp lại nhiều lần; canonical luôn phải giữ rev3. Hai threads ghi cùng revision nhưng hash khác phải được phát hiện conflict theo policy, không cho write commit order ngẫu nhiên quyết định winner mà không báo.

## 26. Ma trận lỗi và fault injection

| Tình huống | Điểm lỗi/input | Bất biến |
|---|---|---|
| Redelivery | e101 rev1 nhận ba lần | Một canonical event; count không tăng ba lần |
| Out-of-order | rev3, rev1, rev2 | Canonical rev3 |
| Equal-version conflict | e102 rev2, hai hashes | Quarantine hoặc tie policy rõ |
| Same timestamp distinct IDs | e102 và e104 cùng 08:00:10 | Hai events nếu domain cho phép |
| Precision collapse | Nhiều nanos thành cùng ms | IDs vẫn phân biệt |
| Late in retention | 07:59 nhận lúc 08:05 | Vào đúng event-time bucket |
| Late after watermark | Window đã phát online result | Correction/recompute |
| Beyond retention | Chunk cũ bị xóa | Không ACK như fully applied |
| EventTime correction | rev2 di chuyển bucket | Old retract, new add |
| Future clock skew | Timestamp vượt ngưỡng | Validate/quarantine |
| Crash before raw commit | Message chưa durable | Redelivery |
| Crash after canonical commit | ACK chưa xảy ra | Merge retry no-op |
| Crash after aggregate delta | Chưa checkpoint | Dedupe correction/recompute |
| Search index relocation incomplete | Old index chưa xóa | Reconciliation removes old |
| ClickHouse merge pending | Raw query thấy nhiều versions | Canonical query không double-count |
| TSDB point collision | Trùng measurement+tags+time | Slot policy hoặc raw giữ events |
| Network timeout | Outcome unknown | Stable key/readback/bounded retry |
| Replay sau dedupe TTL | Dedupe cache hết hạn | Canonical state vẫn idempotent |
| Concurrent rev2/rev3 | Database race | CAS không rollback state |
| Hot historical bucket | Backfill cùng time range | Bounded load |
| Schema migration | Source V1/V2 cùng tồn tại | Normalization theo version |
| Cross-tenant input | tenantId giả | Auth context chặn |

### 26.1. Test trong môi trường cô lập

1. Consumer commit canonical xong, giả lập crash trước queue ACK.
2. Broker gửi lại event; assert duplicate-no-op và aggregate giữ nguyên.
3. Gửi rev3 trước rev2 từ hai threads.
4. Correction thay eventTime của một sample đã được tính vào window.
5. Tắt projector search sau canonical commit, bật lại và replay outbox.
6. Ghi late event vào time bucket đã nén/archived, xác nhận semantics engine thật.
7. Tăng concurrency và thử bounded backpressure.
8. Reconcile full set distinct event IDs/revisions và aggregates.

Không cố ý cắt kết nối hoặc xóa dữ liệu ở production để minh họa bài học.

### 26.2. Correctness và performance là hai bộ bằng chứng

Integration test với vài trăm events chứng minh rule cơ bản, không chứng minh throughput hàng triệu samples/giờ. Benchmark 100.000 writes/s lại không chứng minh duplicate/correction chính xác. Cần cả unit/property tests, backend concurrency tests, fault-injection tests và performance tests trên workload đại diện.

### 26.3. Dùng oracle độc lập

Trong tập test nhỏ, dùng Java xây expected canonical map theo highest revision, sau đó group theo event time và so với materialized aggregate. Test với duplicate timestamps, timezone khác nhau, một event move bucket, late window, equal-revision conflict và hai tenants có cùng event ID.

## 27. Những anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Dùng receivedAt thay eventTime | Sai biểu đồ và window | Lưu cả hai, query đúng mục đích |
| Timestamp làm event ID | Mất sự kiện đồng thời | Stable source ID/event ID |
| Round tới ms rồi coi là unique | Precision collision | Tie-breaker ID |
| Last arrival wins | Stale revision ghi đè | Version authority/CAS |
| Cùng revision khác hash vẫn ghi đè | Conflict bị che | Validate/quarantine |
| Append mọi message rồi COUNT trực tiếp | Duplicate double count | Canonical dedupe trước aggregate |
| Hash raw JSON làm identity | Metadata/order khác làm hash khác | Canonical hash và ID nguồn |
| Hash payload thay event ID cho mọi nghiệp vụ | Hai events giống nội dung bị gộp | Identity từ producer |
| Gắn eventId thành InfluxDB tag cho mọi event không đo | Tag cardinality bùng nổ | Raw store + TSDB slot/aggregate |
| Áp luật duplicate point của một engine cho mọi phiên bản | Gộp/sai mất data | Test đúng version/storage engine |
| Cho rằng ReplacingMergeTree dedupe ngay | Query đọc nhiều revisions | Version-aware query/materialize |
| Partition theo time rồi sửa time không xóa old | Một event ở hai buckets | Relocation/retraction |
| Read current rồi Put không condition | Lost update khi concurrent | Atomic conditional upsert |
| Retry increment | Double count | Dedupe operation ID/recompute |
| Dùng wall clock làm watermark chung | Sai khi sources offline/clock skew | Event-time watermark theo scope |
| Bỏ late events không audit | Mất data âm thầm | Quarantine/repair SLA |
| Coi “final” là bất biến tuyệt đối | Historical restatement sai contract | Các mức finality rõ |
| Dedupe TTL ngắn hơn replay window | Event cũ tính lại | Dedupe retention/canonical identity |
| ACK trước durable canonical | Crash mất event | ACK sau commit |
| Dual-write nhiều kho như một transaction | Partial failure | Outbox/idempotent projection |
| Backfill bỏ qua revision condition | Ghi đè online state mới | Dùng cùng merge rule |
| Chỉ so tổng số rows khi reconcile | Missing/trùng có thể triệt tiêu | Distinct IDs/revisions/hashes |
| Chỉ đo write latency | Data correctness không được kiểm tra | Correctness SLO |
| Ghi event ID/PII vào metric labels | Cardinality/privacy risk | Histograms/protected audit |

### 27.1. Checklist trước khi chọn policy merge

1. Logical identity là gì, ai cấp?
2. Cùng timestamp được phép có bao nhiêu events?
3. Revision tăng đơn điệu trong phạm vi nào?
4. Equal-version differing payload là conflict hay có source priority?
5. Producer gửi snapshot hay patch?
6. EventTime có được sửa không, cần relocate indexes nào?
7. Chấp nhận lateness trong bao lâu?
8. Watermark/grace được áp ở stage nào?
9. Window cũ cần recompute hay retraction?
10. Dedupe retention có phủ hết replay window không?
11. Source-of-truth giữ raw history bao lâu?
12. Có thể chứng minh đảo thứ tự nhận vẫn cho cùng state không?

## 28. Case study: telemetry nhà máy bị gửi lại và sửa đồng hồ

**Bối cảnh:** Một nhà máy có 5.000 sensors. Mỗi sensor gửi một sample mỗi 5 giây; khi mất mạng, thiết bị lưu buffer rồi gửi lại. Đôi lúc firmware tạo nhiều readings cùng timestamp, và khi đồng bộ đồng hồ, nguồn phát correction cho các mẫu thời gian sai.

~~~text
5.000 sensors
× 12 samples/phút
× 60 phút/giờ
× 24 giờ/ngày
= 86.400.000 logical samples/ngày
~~~

Đây là số mẫu **dự kiến** nếu toàn bộ sensors hoạt động liên tục. Nó chưa tính duplicate/correction, không có nghĩa mọi mẫu phải được giữ nguyên trong một TSDB vô thời hạn.

### 28.1. Mô hình naive dễ mất dữ liệu

~~~text
measurement = temperature
tags = tenantId, deviceId
timestamp = eventTime rounded to seconds
field = temperatureC
~~~

Nếu hai samples cùng timestamp trên cùng device, engine dùng identity measurement+tags+timestamp có thể gộp thành một point. Nếu correction tới sau, giá trị cũ có thể bị ghi đè theo arrival order mà không xét revision. Dashboard chỉ thấy “write succeeded” vẫn có thể đang thiếu logical events.

### 28.2. Mô hình có thể audit

~~~text
Raw event:
  tenant, sourceId, eventId, revision,
  eventTime, receivedAt, normalizedValue, rawPayload

Canonical identity:
  key = tenant + sourceId + eventId
  value = highest accepted revision

Time-series projection:
  rõ slot semantics hoặc sample semantics
  event-time placement, correction workflow

Aggregate:
  key = tenant + sourceId + metric + minute
  sum, count, min, max, revision, recompute status
~~~

Không nhất thiết giữ raw payload vô thời hạn. Cần thống nhất retention, nguồn sự thật, backup/replay, và mức thời gian cho phép sửa lại số liệu.

### 28.3. Timeline kiểm thử

| Ingest time | Message | Kỳ vọng |
|---|---|---|
| 08:00:01 | e101 rev1, time=08:00:00, 24.5 | Insert |
| 08:00:11 | e102 rev1, time=08:00:10, 24.7 | Insert |
| 08:02:20 | e101 rev1 lặp | Duplicate no-op |
| 08:05:00 | e103 rev1, time=07:59:40, 24.3 | Late, vào window 07:59 |
| 08:05:01 | e104 rev1, time=08:00:10, 24.8 | Same timestamp, khác event |
| 08:06:00 | e102 rev2, time=08:00:10, 24.9 | Replace e102, sửa aggregate |
| 08:07:00 | e102 rev1 lặp | Ignore stale |
| 08:08:00 | e102 rev2 nhưng hash khác | Conflict surfaced |
| 08:09:00 | e103 rev2 đổi time sang 08:00:01 | Relocate và recompute hai windows |

Sau revision 2 của e102, trước khi e103 di chuyển:

~~~text
Window 08:00:
  e101 = 24.5
  e102 = 24.9
  e104 = 24.8
  sum = 74.2
  count = 3
  avg ≈ 24.733333

Window 07:59:
  e103 = 24.3
  count = 1
~~~

Sau khi e103 được sửa eventTime sang 08:00:01, nếu value vẫn là 24.3:

~~~text
Window 08:00:
  sum = 74.2 + 24.3 = 98.5
  count = 4
  avg = 24.625

Window 07:59:
  e103 không còn
  count = 0
~~~

Nếu chỉ cộng e103 vào window 08:00 mà không trừ nó khỏi 07:59, tổng số samples xuyên hai windows sẽ sai. Nếu source gửi một e105 khác cùng timestamp với e103, nó vẫn là một event độc lập nếu business không dùng time-slot state.

### 28.4. Chọn công nghệ vừa đủ

Một kiến trúc *có thể* phù hợp:

- Event log/source transaction giữ bản gốc đủ cho replay.
- Identity registry hoặc canonical collection dùng stable event key và CAS version.
- TSDB lưu dữ liệu theo event-time slots/samples được thiết kế rõ.
- ClickHouse/warehouse cho analytics với version-aware queries hoặc canonical materialization.
- Search index phục vụ search; Redis cache kết quả khi có lợi; Neo4j chỉ khi cần quan hệ graph.
- Java projector dùng outbox/checkpoint/reconciliation, được kiểm thử fault injection.

Không bắt buộc triển khai nhiều kho nếu một TSDB và raw backup đã đáp ứng mục tiêu. Mỗi thành phần mới phải giải quyết một access pattern hoặc nhu cầu resilience cụ thể.

## 29. Bài thực hành: xây late-event ingestion có kiểm chứng

**Mục tiêu:** xây một Java service hoặc CLI xử lý telemetry, chứng minh không mất events cùng timestamp, không đếm trùng retries và không ghi đè revision mới bởi revision cũ.

### Phần A — Định nghĩa event contract

Ví dụ đầu vào:

~~~json
{
  "tenantId": "tenant-a",
  "sourceId": "sensor-17",
  "eventId": "e-102",
  "eventTime": "2026-11-29T08:00:10Z",
  "revision": 2,
  "measurement": "temperature",
  "value": 24.9,
  "unit": "C",
  "schemaVersion": 1
}
~~~

Yêu cầu validation cho required fields, UTC/timezone/precision, unit, revision, size bounds và quyền tenant/source. Xây normalized-content hash, chứng minh hai JSON khác thứ tự property nhưng cùng nội dung nghiệp vụ có cùng hash. Cùng event ID/revision với normalized payload khác phải được báo conflict.

### Phần B — Tạo CanonicalEventStore

~~~java
interface CanonicalEventStore {
    MergeOutcome apply(TelemetryEvent event);

    java.util.Optional<TelemetryEvent> findCurrent(
            String tenantId,
            String sourceId,
            String eventId);
}
~~~

Yêu cầu thực hiện:

1. Missing key → insert.
2. Higher revision → update.
3. Lower revision → ignore stale.
4. Same revision/same hash → duplicate no-op.
5. Same revision/different hash → conflict/quarantine.
6. Different event IDs/same timestamp → giữ cả hai.
7. EventTime correction → tạo relocation + recompute task.
8. Không dùng receivedAt để chọn winner.
9. Dưới concurrency, rev3 không bị rollback về rev2.
10. Ghi audit có operation ID/outcome nhưng không lộ raw PII.

### Phần C — Window aggregation

Tạo minute bucket theo **event time UTC**:

~~~text
windowKey =
  tenant + sourceId + measurement + floorToMinute(eventTime)
~~~

Triển khai cách recompute từ canonical events cho SUM/COUNT/AVG, sau đó MIN/MAX. Chứng minh:

- Rev1→rev2 của cùng event không tăng count.
- Một event khác ID cùng timestamp phải tăng count.
- Duplicate delivery không thay đổi aggregate.
- Nếu MAX cũ bị sửa, phải tính lại cực trị hoặc dùng cấu trúc hỗ trợ.
- Khi một event chuyển bucket, old bucket giảm và new bucket tăng.
- Nếu query từ raw versions, chọn latest revision **trước** khi filter eventTime.

### Phần D — Watermark, grace và retention

Chọn policy bài tập:

~~~text
outOfOrderBound = 3 phút
onlineGrace = 5 phút
historicalCorrectionWindow = 30 ngày
futureClockTolerance = 5 phút
~~~

Trả lời:

- Với max eventTime=08:12, watermark minh họa là gì?
- Khi watermark qua 08:10, window [08:00,08:10) có thể phát kết quả nào?
- Event đến sau watermark nhưng trong grace sẽ cập nhật như thế nào?
- Sau grace nhưng trước retention thì dùng correction/recompute path nào?
- Nếu một source offline 30 phút, watermark toàn pipeline bị ảnh hưởng ra sao?
- Nếu correction vượt 30 ngày, quarantine/archive và thông báo lỗi thế nào?

Các ngưỡng chỉ phục vụ học tập, không phải khuyến nghị sản xuất.

### Phần E — Kiểm tra ít nhất hai storage targets

| Backend | Thí nghiệm | Điều cần chứng minh |
|---|---|---|
| InfluxDB version xác định | Hai writes cùng measurement/tags/time | Duplicate point semantics, tag cardinality |
| PostgreSQL/TimescaleDB | Concurrent conditional UPSERT rev2/rev3 | CAS/uniqueness, relocation |
| ClickHouse | Append revisions, query trước/sau merge | Version-aware reads, FINAL/partition limits |
| Elasticsearch/OpenSearch | Cùng ID qua hai time indexes | Refresh lag, OCC và old-index cleanup |
| Cassandra | Hai events cùng time, khác eventId | Composite primary key không mất row |
| MongoDB | Unique event ID và revision-aware update | No rollback bởi stale revision |
| Redis | Versioned cache/dedupe TTL | TTL không thay canonical identity |

Không cần đưa tất cả backends vào cùng một bài lab. Chọn những kho có vai trò thực tế và so sánh bằng cùng tập events/expected outcomes.

### Phần F — Replay/fault injection

1. Sinh 1000 logical events có nhiều tenants/sources.
2. Nhân đôi ngẫu nhiên 20% messages.
3. Đảo thứ tự nhận của 30% messages.
4. Tạo revision cao hơn cho 10% events.
5. Chọn 5% events và sửa eventTime chuyển bucket.
6. Thêm ba equal-version conflicting payloads.
7. Giả lập crash sau canonical commit trước queue ACK.
8. Replay toàn bộ dataset hai lần với thứ tự khác nhau.
9. So distinct IDs, revisions, hashes và aggregates với oracle.
10. Báo metrics: lateness histogram, duplicates, stale, conflicts, projection lag và mismatches.

### Phần G — Báo cáo và tiêu chí đạt

| Hạng mục | Bằng chứng |
|---|---|
| Identity | Tenant/source/eventId độc lập timestamp |
| Time semantics | Event time vs receivedAt vs processing time |
| Duplicate | No-op retry, same-time distinct events |
| Revision | Conditional update không rollback dưới concurrency |
| Conflict | Equal-revision different hash surfaced |
| Watermark | Online grace và late policy |
| Aggregates | SUM/COUNT/AVG, old/new bucket relocation |
| Storage | Duplicate/index/retention semantics theo version |
| Java | Validation, conditional merge, ACK timing, bounded retries |
| Recovery | Rebuild, replay, audit và reconciliation |
| Security | Source authentication và tenant scoping |
| Performance | Throughput, p95/p99, hot bucket và capacity |

**Tiêu chí đạt:** bất kể thứ tự nhận hợp lệ, tập events/revisions sau merge cho cùng canonical state; events khác ID cùng timestamp không bị mất; correction cập nhật đủ old/new windows; lỗi ngoài retention/conflict được phát hiện; có bằng chứng backend integration test và reconciliation.

## 30. Câu hỏi tự đánh giá

1. Event time khác receivedAt và processing time như thế nào?
2. Biểu đồ theo thời điểm đo phải group bằng thời gian nào?
3. Tại sao late-arriving event không mặc định là data invalid?
4. Out-of-order khác late arrival như thế nào?
5. Queue giữ thứ tự trong một partition có đồng nghĩa thứ tự toàn cục không?
6. Lateness âm có thể chỉ ra vấn đề gì?
7. Hai messages cùng timestamp có chắc là cùng logical event không?
8. Duplicate delivery khác revision correction thế nào?
9. Tại sao không dùng timestamp làm event ID?
10. Mất precision micro/nano có thể gây loại collision nào?
11. Khi nào key bằng (device,metric,minuteBucket) là hợp lệ?
12. Raw revision key khác canonical key như thế nào?
13. Vì sao normalized hash không chứa receivedAt?
14. Equal-revision differing hash phải được xử lý ra sao?
15. Revision từ hai nguồn độc lập có luôn so sánh được không?
16. Last-arrival-wins có thể làm stale revision thắng thế nào?
17. Idempotency của một merge function phát biểu ra sao?
18. Replay mọi permutations có kỳ vọng hội tụ gì?
19. Watermark là một tiến trình hay lời hứa không bao giờ còn events cũ?
20. Công thức bounded-out-of-orderness watermark được tính thế nào?
21. Allowed lateness và retention khác nhau ra sao?
22. Một source idle có thể trì hoãn window close như thế nào?
23. Correction rev1→rev2 của cùng event có tăng count không?
24. Event khác ID cùng timestamp có tăng count không?
25. SUM có thể delta khi nào; AVG cần state nào?
26. Vì sao sửa một value từng là MAX có thể cần recompute?
27. Kết quả “final” trong online grace có tuyệt đối bất biến không?
28. Correction đổi eventTime ảnh hưởng những buckets nào?
29. Nếu time partition là một phần uniqueness key, rekey gặp gì?
30. InfluxDB TSM point identity gồm những thành phần nào?
31. Vì sao eventId thành tag có thể gây cardinality cao?
32. Conditional UPSERT PostgreSQL bảo vệ khỏi race gì?
33. Hypertable có unique-index restrictions nào quan trọng?
34. ReplacingMergeTree có dedupe ngay sau mỗi INSERT không?
35. Partition boundary ảnh hưởng background merge như thế nào?
36. Cùng document ID ở hai time-based indexes có thể là hai documents không?
37. Internal search index version có tự là business revision không?
38. ACK queue sau database commit có thể vẫn gây duplicate không?
39. Exactly-once broker có đồng nghĩa exactly-once external effects không?
40. Dedupe TTL phải so với replay retention thế nào?
41. Backfill có nên dùng cùng conditional merge rule với online path không?
42. Nếu projection lag, API cần dữ liệu mới nhất nên đọc nguồn nào?
43. Vì sao phải chọn latest revision trước khi filter eventTime?
44. Vì sao cursor chỉ có timestamp có thể bỏ sót records?
45. Metric nào giúp phát hiện stale conflicts và missing IDs?
46. Vì sao eventId không nên thành metric label?
47. Test đảo thứ tự/nhân đôi messages phát hiện những lỗi gì?
48. Unit test pure function có chứng minh CAS dưới concurrency không?
49. Nếu raw history hết retention, có thể rebuild mọi dữ liệu không?
50. Tiêu chí nào phân biệt hệ ghi nhanh với hệ ghi **đúng**?

**Kết luận:** Với các kho chuyên dụng và pipeline xử lý thời gian, **event time**, **ingestion time**, **logical event identity** và **business revision** là các chiều độc lập. Sự kiện đến trễ vẫn phải vào đúng window; hai sự kiện khác ID cùng timestamp không tự gộp; một bản sửa cùng event ID phải được chọn theo **quy tắc hợp nhất rõ ràng**, không theo thứ tự network ngẫu nhiên. Time-series, analytics và search engines có duplicate semantics, partition/index lifecycle và consistency khác nhau, nên Java ingestion cần chuẩn hóa identity, conditional merge hoặc versioned history, watermark/retention policy, retraction/recompute, idempotent retries và reconciliation. Chất lượng hệ thống được đánh giá không chỉ qua throughput mà qua khả năng **khôi phục và chứng minh dữ liệu đúng** khi messages đến trễ, lặp hoặc trái thứ tự.
