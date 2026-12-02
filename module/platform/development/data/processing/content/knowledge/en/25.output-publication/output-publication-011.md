# Phân biệt dữ liệu kết quả với nhật ký và chỉ số theo dõi

Một pipeline **DATA_PROCESSING** đọc sự kiện bán hàng, chuẩn hóa mã sản phẩm, lọc dữ liệu lỗi, join bảng tham chiếu, gom nhóm theo ngày và danh mục rồi tính doanh thu. Khi kết thúc một lượt chạy, hệ thống tạo ra những thứ rất khác nhau: bảng tổng doanh thu, các dòng log thông báo đã đọc file hay gặp lỗi, các bộ đếm record/giây, một trace cho request chậm và một danh sách bản ghi bị cách ly. Chúng đều có thể được gọi chung là “đầu ra”, nhưng **không có cùng ý nghĩa, độ tin cậy, vòng đời hoặc quyền công bố**.

Giả sử dashboard hiển thị “Doanh thu hôm nay: 4.400 cent”. Giá trị này phải đến từ **kết quả nghiệp vụ đã được kiểm chứng và công bố**, không phải từ phép cộng các dòng log `processed amount=...` hay từ bộ đếm metric `records_processed_total`. Trong tình huống worker crash và phát lại một sự kiện, log và bộ đếm số lượt thử có thể tăng hai lần, trong khi doanh thu hợp lệ chỉ được cộng **một lần**. Ngược lại, một metric báo “500 sự kiện bị cách ly” không cho biết *những* sự kiện nào cần sửa: phải có **quarantine/audit record** được lưu đúng giao thức.

Bài thuộc chương **Công bố đầu ra** của module **DATA_PROCESSING**, tập trung vào cách nhận diện, quản trị và sử dụng **dữ liệu kết quả (result data)**, **nhật ký (logs/audit trails)** và **chỉ số theo dõi (metrics)**. Các ví dụ liên hệ tới Java Collections và Stream API, batch, streaming, xử lý phân tán, state, cửa sổ thời gian, backpressure, lỗi và kiểm chứng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu kết quả nghiệp vụ, nhật ký chẩn đoán, nhật ký kiểm toán, chỉ số đo lường, trace và dữ liệu cách ly theo **mục đích sử dụng**.
2. Thiết kế hợp đồng độc lập cho từng loại đầu ra: schema, khóa, tính bền vững, retention, quyền truy cập, cơ chế commit và đối tượng đọc.
3. Giải thích vì sao **số lượt xử lý**, **số sự kiện duy nhất**, **số hiệu lực đã commit** và **số record phát ra** là những đại lượng khác nhau.
4. Xây dựng log có cấu trúc, metric counter/gauge/histogram và trace correlation mà không biến chúng thành nguồn sự thật của doanh thu.
5. Xác định dữ liệu nào được phép **công bố**, dữ liệu nào chỉ được quan sát vận hành, và dữ liệu nào cần giữ để kiểm toán/replay.
6. Viết Java 17 minh họa phân tách result snapshot, audit decision, log vận hành và metric, với ví dụ replay, skip và quarantine.
7. Áp dụng cùng ranh giới cho batch, streaming có window/revision, shuffle, nhiều worker, checkpoint và sink.
8. Kiểm thử kết quả và quan sát bằng các bất biến riêng, tránh dùng metric “xanh” thay cho bằng chứng chất lượng dữ liệu.

## 2. Hãy phân loại theo **hợp đồng**, không theo định dạng tệp

Một file `.json` có thể chứa sự kiện nghiệp vụ, log, metric export hoặc kết quả của báo cáo. Một topic Kafka có thể là luồng **sự kiện đầu vào chính thức** hoặc chỉ mang log chẩn đoán. Một bảng SQL cũng có thể là ledger giao dịch, bảng tổng hợp, audit trail hoặc bảng lưu telemetry.

Do đó, không thể kết luận “đây là log nên không quan trọng” hoặc “nằm trong database nên là kết quả chính thức”. Phải xem **mục đích**, **danh tính**, **ngữ nghĩa**, **ai được ghi**, **ai được đọc** và **cách commit**.

| Loại dữ liệu | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Sự kiện nguồn / business facts** | Những gì đã xảy ra theo hợp đồng nguồn? | `OrderCreated(eventId, amount, currency)` |
| **Kết quả xử lý / business output** | Sau các phép biến đổi hợp lệ, giá trị nghiệp vụ là gì? | `daily_sales[USD,PHONE] = 1400 cent` |
| **Nhật ký vận hành / application log** | Hệ thống đã làm gì, cảnh báo hoặc lỗi nào xuất hiện? | `stage=join error=DB_TIMEOUT attempt=2` |
| **Audit/decision trail** | Quyết định có hiệu lực nào đã được ghi nhận và do quy tắc nào? | `eventId=E7 outcome=QUARANTINED rule=INVALID_CURRENCY` |
| **Metrics** | Hoạt động đang nhanh, chậm, lỗi hay quá tải đến mức nào? | `queue_depth=280`, `retry_attempts_total=53` |
| **Distributed traces** | Một công việc đã đi qua những service/stage nào và mất thời gian ở đâu? | `traceId` nối ingest → enrichment → sink |
| **Quarantine / DLQ** | Record nào chưa đủ điều kiện xử lý, cần sửa/phát lại? | Original payload ref + reason + source position |
| **Publication metadata** | Phiên bản kết quả nào được phép nhìn thấy? | `active_run_id, revision, FINAL` |

**Lưu ý quan trọng:** một **event log có hợp đồng bất biến, ID bền vững và cơ chế replay** có thể chính là nguồn sự thật nghiệp vụ (*event sourcing*). Trong khi đó, những dòng `logger.info(...)` chỉ phục vụ chẩn đoán thường **không** đạt hợp đồng ấy. Từ “log” trong tên gọi không quyết định giá trị pháp lý hay kỹ thuật của dữ liệu.

## 3. Ví dụ xuyên suốt: một sự kiện nhưng nhiều dấu vết

Giả sử nguồn có sự kiện:

```text
source       = sales-events
partition    = 0
offset       = 102
eventId      = E-102
kind         = SALE
category     = PHONE
currency     = USD
amountCents  = 1200
eventTime    = 2026-11-29T09:59:00Z
```

Sau normalize, filter và validate, sự kiện được góp vào tổng `(USD,PHONE,2026-11-29)`. Worker ghi kết quả nhưng crash trước khi nhận được ACK. Khi khôi phục, sự kiện có thể được nhận lại.

Những thứ xuất hiện qua hai attempt:

| Đối tượng | Attempt đầu | Attempt replay | Kỳ vọng cuối |
|---|---|---|---|
| Số lần nhận source record | 1 | +1 | Có thể là **2 lượt đọc** |
| Log `handling event` | Có | Có thể lặp | Log là dấu vết thực thi |
| Metric `attempts_total` | Tăng 1 | Tăng thêm 1 | Có thể phản ánh **2 lượt thử** |
| Dedup marker/event ID | Được commit ở lần thành công | Dùng để nhận biết đã xử lý | Cùng event ID chỉ có một trạng thái hiệu lực |
| Tổng doanh thu đã công bố | +1200 nếu commit hợp lệ | Không được cộng thêm +1200 | **Một đóng góp 1200** |
| Audit commit | Ghi một quyết định nghiệp vụ có identity bền vững | Có thể ghi thêm attempt history riêng | Có thể đối soát hiệu lực đã commit |

Nếu hệ thống đo đếm theo **attempt**, việc hai dòng log hoặc hai lần tăng counter không tự chứng minh có hai giao dịch kinh doanh. Nếu bảng tổng tăng hai lần, đó là **lỗi nghiệp vụ/commit**, dù metrics và logs đều được thu thập hoàn hảo.

## 4. Ba mặt phẳng: xử lý, quản trị và quan sát

Một kiến trúc có thể chia theo trách nhiệm:

```mermaid
flowchart LR
    A[Source facts / offsets] --> B[Normalize + filter]
    B --> C[Join + aggregate + state]
    C --> D[Staging result]
    D --> E[Validate + publish]
    E --> F[Published result API/table]
    B -.-> L[Structured logs]
    C -.-> L
    E -.-> L
    B -.-> M[Metrics / tracing]
    C -.-> M
    E -.-> M
    B --> Q[Decision / quarantine]
    Q --> R[Audit + replay workflow]
```

Trong hình:

- **Data plane:** biến đổi dữ liệu và tạo **business output**; cần kết quả đúng, có identity, version, commit và khả năng đối soát.
- **Control/publication plane:** quyết định run, checkpoint, quality gate, version nào được nhìn thấy, record nào được cách ly.
- **Observability plane:** logs/metrics/traces giúp thấy hệ thống đang hoạt động ra sao, điều tra chậm/lỗi và cảnh báo.

Observability nên **quan sát** tiến trình, không tự quyết định thay business state. Nếu exporter metrics bị lỗi, ta có thể mất khả năng quan sát; không vì thế mà phải coi toàn bộ doanh thu đã commit là 0. Ngược lại, nếu báo cáo sai, không thể “sửa” bằng cách chỉnh dashboard metric mà không sửa nguồn sự thật và quy trình publication.

## 5. Hợp đồng của **dữ liệu kết quả**

Kết quả là thứ mà một consumer nghiệp vụ được phép dùng để tính tiền, vẽ báo cáo, phát dữ liệu cho đối tác hoặc làm đầu vào cho pipeline khác. Vì vậy nó cần hợp đồng mạnh hơn một log line.

| Thuộc tính | Ví dụ | Lý do |
|---|---|---|
| **Dataset/result key** | `(businessDay,currency,category)` | Phân biệt nhóm/phiên bản |
| **Value schema** | `event_count: long; total_cents: long` | Kiểm tra type và đơn vị |
| **Identity/scope** | `sourceSnapshot, logicVersion` | Tái lập dữ liệu nguồn và quy tắc |
| **Dedup/commit** | Mỗi event hợp lệ tạo một hiệu lực | Retry không đếm trùng |
| **Quality gate** | Unit completeness, join cardinality, reconciliation | Chặn công bố kết quả thiếu/sai |
| **Visibility** | `STAGING/PROVISIONAL/FINAL` | Consumer biết khi nào được dùng |
| **Revision** | `revision=4` | Correction và lịch sử |
| **Retention** | Giữ snapshot đủ cho backfill/audit | Đối soát về sau |
| **Authorization** | Chỉ role được phép đọc dataset | Kiểm soát dữ liệu nhạy cảm |

### 5.1. Chọn khóa kết quả phù hợp

Một tổng doanh thu theo cửa sổ có thể dùng:

```text
OutputKey = (
  datasetId,
  logicVersion,
  currency,
  category,
  windowStart,
  windowEnd
)

Revision = 1,2,3,...
Value    = (count, totalCents, visibility)
```

Nếu hai currency khác nhau cùng category, không cộng chúng làm một. Nếu có cửa sổ trượt, một event có thể hợp lệ đóng góp vào **nhiều cửa sổ** theo hợp đồng; số output row không phải số input event.

### 5.2. Result có thể là fact, aggregate hoặc snapshot

Không phải mọi result đều là một con số:

1. **Fact output:** một record sạch có ID và schema ổn định.
2. **Joined output:** cặp khóa nguồn + version của join rule.
3. **Aggregate output:** key nhóm/cửa sổ và `SUM/COUNT` hoặc partial state được merge đúng.
4. **Snapshot/table:** tập các result có cùng `runId`, source snapshot và revision.
5. **Changelog/upsert:** bản cập nhật/retraction thay thế một result đã công bố.

Số liệu nghiệp vụ phải đến từ đúng **loại result**. Không cộng các bản `UPsert total=300` và `UPsert total=350` như thể chúng là hai giao dịch.

## 6. Hợp đồng của **nhật ký vận hành**

Log vận hành trả lời câu hỏi “*Hệ thống đã cố làm gì và gặp điều gì?*”, không phải “*Sổ cái đã ghi nhận bao nhiêu tiền?*”.

Các loại log:

- **DEBUG:** thông tin chẩn đoán chi tiết, có thể tắt theo môi trường.
- **INFO:** mốc vòng đời job, batch start/end, snapshot validation, thông báo publish.
- **WARN:** retry, tăng queue, late event, chất lượng gần ngưỡng.
- **ERROR:** lỗi gây STOP, transaction thất bại, checkpoint không thể khôi phục.
- **Security/audit log:** có thể có retention và yêu cầu chống sửa riêng, **khác** log ứng dụng thông thường.

### 6.1. Nên ghi log có cấu trúc

Thay vì:

```text
Cannot write record: something went wrong.
```

Ưu tiên một bản ghi có các trường ổn định:

```json
{
  "level": "WARN",
  "service": "DATA_PROCESSING",
  "stage": "sink",
  "runId": "sales-run-42",
  "partition": "sales-0",
  "attempt": 2,
  "errorCode": "SINK_TIMEOUT",
  "retryable": true,
  "traceId": "trace-example-89",
  "message": "Sink request timed out; retry scheduled"
}
```

Log giúp điều tra **một lần thử**, nhưng không nên chứa mặc định toàn bộ payload, token, thông tin thanh toán, PII hoặc secret. Với trường nhạy cảm, dùng ID nội bộ an toàn, fingerprint/hashing phù hợp hoặc tham chiếu đến kho audit đã phân quyền.

### 6.2. Vì sao không parse log để tính doanh thu?

Giả sử code ghi:

```java
logger.info("Processed amountCents=" + cents);
```

Một hệ thu thập log có thể:

- Mất dòng khi agent/network lỗi hoặc khi sampling.
- Ghi lặp khi retry.
- Gộp/tách message hoặc đổi định dạng theo version.
- Lưu ở các node khác nhau với clock lệch.
- Không ghi dòng nếu log level bị tắt.
- Xóa log theo retention ngắn hơn kỳ đối soát.

Không có unique event ID, giao dịch hoặc luật merge rõ thì việc cộng các số trong log **không phải** cách tính tổng hợp đáng tin. Nếu một tổ chức **cố ý** dùng nhật ký append-only bền vững làm ledger, nó phải được thiết kế với schema, identity, commit, retention và replay như dữ liệu nguồn chính thức; đó là hợp đồng khác với logger thông thường.

### 6.3. Ghi gì tại ranh giới quan trọng?

| Ranh giới | Nội dung log hữu ích | Không kết luận được chỉ từ log |
|---|---|---|
| Source read | Source, partition, offset range, attempt | Đã commit output |
| Validation | Rule/version, số record sai, reason code | Đã sửa dữ liệu lỗi |
| Retry | Error code, attempt, deadline/backoff | Request trước chưa có side effect |
| Checkpoint | Checkpoint ID, start/complete/fail | Sink ngoài đã commit |
| Quarantine | Quarantine ID/nguồn/reason, commit status | Record đã trở lại đường nghiệp vụ |
| Publication | Run/revision, gate PASS/FAIL, pointer commit | Consumer cache đã lập tức cập nhật |

Một log `publish started` **không** phải bằng chứng `publish committed`. Nếu client timeout sau commit, log của client có thể báo lỗi trong khi database đã chuyển pointer. Phải tra trạng thái bền vững theo run/revision/idempotency key.

## 7. **Audit trail** khác log DEBUG/INFO

Audit/decision trail cần trả lời “*ai hoặc quy tắc nào đã chấp nhận, bỏ qua, cách ly, sửa hoặc công bố một record/phiên bản?*”. Tùy nghiệp vụ, nó cần:

```text
decisionId
sourceName + sourcePartition + sourceOffset + sourceVersion
eventId / businessKey / revision
contractVersion + logicVersion
decision = APPLIED | SKIPPED | QUARANTINED | STOPPED
reasonCode / actor / timestamp
commitId / resultRunId / publicationId
payloadHash hoặc protectedPayloadRef
```

### 7.1. Audit có cần exactly-once không?

Nếu audit là bằng chứng cho mỗi **hiệu lực đã commit**, cần identity/unique constraint và cơ chế giao dịch để không có hai bản “đã apply” mâu thuẫn. Nhưng đôi khi audit còn lưu **tất cả attempt**, trong đó hai attempt cho một event là hợp lệ.

Nên tách:

- **Attempt history:** nhiều dòng có thể tồn tại cho cùng ID; phục vụ điều tra retry.
- **Committed decision state:** một quyết định hiệu lực theo khóa/phiên bản; dùng để đối soát tiến độ.

Một bản ghi audit `QUARANTINED` cũng khác `APPLIED`: sự kiện đã được giữ an toàn để sửa, **chưa** đóng góp vào business output. Không dùng boolean `processed=true` cho cả hai nếu cần replay quarantine về sau.

### 7.2. Audit cần bền vững và có quyền riêng

Nếu audit phục vụ compliance hoặc đối soát, không nên ghi nó bằng `logger.info` rồi hi vọng log shipper không mất dữ liệu. Có thể dùng transactional outbox, bảng append-only đã phân quyền, storage có retention/immutability hoặc một ledger có hợp đồng rõ ràng.

**Không có quy tắc bắt buộc mọi audit record cùng transaction với result**; điều này phụ thuộc ranh giới cam kết. Nhưng nếu muốn tuyên bố “mọi output đã commit đều có audit marker” hoặc “không ACK nguồn trước khi quarantine được lưu”, phải thực thi điều kiện đó bằng giao thức commit, không chỉ bằng thứ tự hai lệnh không giao dịch.

## 8. Hợp đồng của **metrics**

Metrics trả lời câu hỏi định lượng theo thời gian, ví dụ:

- Pipeline xử lý được bao nhiêu **record/giây**?
- p95/p99 thời gian xử lý hoặc chờ sink là bao nhiêu?
- Queue đang có bao nhiêu **byte**?
- Retry, timeout, quarantine tăng nhanh không?
- Checkpoint/watermark đang tụt sau nguồn bao xa?

Metrics thường được xuất cho hệ quan sát theo chu kỳ. Nó có thể bị **trễ, mất mẫu, reset khi process restart** hoặc được aggregate theo nhiều instance. Vì vậy phải nêu rõ đơn vị, nhãn và định nghĩa.

### 8.1. Counter, gauge, histogram

| Kiểu | Ví dụ | Đọc thế nào? |
|---|---|---|
| **Counter** | `records_attempted_total` | Tăng theo sự kiện đo; có thể reset theo vòng đời process |
| **Counter** | `sink_retry_attempts_total` | Số lần thử lại, không phải số giao dịch riêng |
| **Gauge** | `queue_depth_records` | Số đang chờ tại thời điểm đo, có thể tăng/giảm |
| **Gauge** | `outstanding_payload_bytes` | Byte còn giữ trong RAM/in-flight |
| **Gauge** | `active_windows` | Số cửa sổ/state đang mở |
| **Histogram** | `record_processing_seconds` | Phân bố độ trễ, suy p95/p99 theo phương pháp hệ đo |
| **Histogram** | `sink_commit_seconds` | Phân bố thời gian commit, không thay business state |

Một counter không nên bị đặt tên quá chung là `processed_total`. “Processed” có thể là **đã parse**, **đã bắt đầu**, **đã commit**, **đã publish**, hoặc **đã nhìn thấy ở consumer**. Hãy chọn tên phản ánh ranh giới:

```text
source_read_attempts_total
records_validated_total
records_applied_committed_total
records_skipped_committed_total
records_quarantined_committed_total
sink_commit_attempts_total
sink_commit_failures_total
publication_commits_total
```

Nếu metric `records_applied_committed_total` chỉ được tăng từ một callback trước khi transaction commit, **tên đang nói sai**. Counter phản ánh commit cần được phát/khôi phục dựa trên thông tin **đã commit**; ngay cả vậy, hệ monitoring có thể mất sự kiện hoặc reset. Khi cần số hiệu lực chính xác, hãy truy vấn durable ledger/result/commit marker.

### 8.2. Counter **không** phải sổ cái

Một metric `records_applied_committed_total=10000` không cho biết chắc:

- Những `eventId` nào đã được áp.
- Có trùng lặp cross partition hay không.
- Dữ liệu thuộc currency/day/category nào nếu label bị giới hạn.
- Có mất mẫu khi exporter/collector lỗi hay không.
- Có đợt restart hoặc reprocess từ snapshot cũ không.

Metrics phù hợp **quan sát xu hướng và cảnh báo**, không thay bảng đối soát theo ID/khóa.

### 8.3. Cardinality của nhãn

Nhãn hợp lý:

```text
service=DATA_PROCESSING
stage=normalize|join|aggregate|sink
outcome=applied|skipped|quarantined
reason=invalid_amount|unknown_schema|timeout
pipeline_version=sales-v3
```

Tránh dùng `eventId`, `orderId`, `customerId`, raw SQL, request body hoặc traceId làm metric labels: mỗi giá trị có thể tạo một time series mới, khiến hệ theo dõi bùng cardinality và rò rỉ thông tin. ID cụ thể nên nằm trong trace/log/audit theo phân quyền phù hợp.

## 9. Trace: liên kết hành trình của một công việc

Một record có thể đi qua:

```text
ingest -> parse -> normalize -> enrich -> join -> aggregate -> sink
```

Trace sử dụng trace/span context để liên kết các thao tác, đặc biệt khi có nhiều service hoặc thread. Một trace có thể giúp xác định **join lookup mất 190 ms** hay **sink commit mất 2 giây**.

Nhưng trace:

- Có thể được **sample**; không phải mọi event đều có trace.
- Ghi nhận **những lời gọi/tác vụ**, không mặc định ghi outcome đã commit.
- Có thể chứa span của **nhiều lần retry** cho cùng event.
- Không thay thế audit nghiệp vụ hoặc bản ghi quarantine.

Một cấu trúc tốt là log mang `traceId`/`runId`, trace có các span theo stage, còn audit/result giữ **event identity và commit identity**. Từ đó ta tra được các lớp thông tin mà không lẫn chúng.

```mermaid
flowchart TD
    A[Event ID / source position] --> B[Commit decision / output result]
    A -.-> C[Trace spans / attempt]
    C -.-> D[Structured log]
    C -.-> E[Aggregated metrics]
    B --> F[Publication revision]
    F --> G[Business consumer]
    E --> H[Operations dashboard]
```

Các đường đứt là liên kết **quan sát**, không phải giao dịch chứng minh kết quả.

## 10. Bốn loại “số lượng” phải được phân biệt

Giả sử một batch nguồn có sáu unique business event:

```text
4 event hợp lệ -> APPLY
1 heartbeat     -> SKIP theo contract
1 event sai tiền -> QUARANTINE
```

Sau đó nguồn phát lại hai event hợp lệ vì worker restart. Những số có thể là:

| Đại lượng | Số minh họa | Ý nghĩa |
|---|---:|---|
 Số **unique source identity** trong phạm vi | 6 | Sáu record nghiệp vụ/điều khiển phân biệt |
 Số lượt **read attempt** | 8 | Có hai lần giao lại |
 Số quyết định `APPLIED` đã commit | 4 | Chỉ bốn record đóng góp vào output |
 Số `SKIPPED` đã commit | 1 | Heartbeat không tạo output nghiệp vụ |
 Số `QUARANTINED` đã lưu bền vững | 1 | Record chưa được xử lý nghiệp vụ |
 Số log `handling record` | Có thể 8 hoặc ít hơn | Phụ thuộc log level/sampling/shipper |
 Số output group | Có thể 1–4 | Không bằng số event |

Với phạm vi đã commit và identity không chồng lấn:

```text
UniqueCommittedInput
  = AppliedUnique
  + ContractuallySkippedUnique
  + DurablyQuarantinedUnique
```

Trong ví dụ: `6 = 4 + 1 + 1`. **Không** đưa hai retry attempts vào vế phải. Nếu còn record STOP/chưa commit, cần cộng nhóm `NotYetCommitted` hoặc thu hẹp phạm vi đối soát về committed prefix.

### 10.1. Khi một event tạo nhiều output

Một event có thể:

- Góp vào nhiều sliding windows.
- Tạo nhiều cặp kết quả của join một-nhiều.
- Phát nhiều phiên bản upsert/retraction cho cùng output key.
- Tạo một dòng fact và một bản aggregate tương ứng.

Vì vậy, `result_rows_total` không thể luôn bằng `input_events_applied_total`. Phải kiểm tra **quy tắc cardinality của phép biến đổi** thay vì ép hai chỉ số bằng nhau.

### 10.2. Khi một event không tạo output nhưng vẫn hợp lệ

`filter` loại record ngoài phạm vi báo cáo, heartbeat hoặc correction bị thay thế có thể là hành vi có chủ đích. “Không có output row” **không** nhất thiết là lỗi. Cần reason code và hợp đồng riêng giữa `SKIPPED`, `QUARANTINED` và `FAILED`.

## 11. Retry, crash và số liệu quan sát có thể lệch business effect

Xét:

```text
Attempt A:
  read E-102 -> normalize -> write sink -> COMMIT thành công
  -> client timeout trước ACK

Attempt B:
  read E-102 -> thấy idempotency marker -> bỏ qua effect
```

Có thể quan sát:

```text
read_attempts_total   += 2
sink_attempts_total   += 1 hoặc nhiều hơn
duplicate_skipped     += 1
published_revisions   += 0 hoặc 1
business_applied_once = true
```

**Không cố làm log và metric “khớp 1:1” với kết quả nếu chúng vốn đo attempt.** Thay vào đó, đặt tên đo rõ ràng và đối soát business effect với durable source identity/commit ledger.

### 11.1. Metric mất khi crash có làm mất output không?

Nếu sink commit đúng transaction còn process chết trước khi metrics exporter gửi cập nhật, số lượng metrics có thể thiếu một lần tăng. **Output vẫn đúng**. Trường hợp này phản ánh khoảng tin cậy của observability, không nhất thiết là lỗi nghiệp vụ.

Nếu bắt buộc có metric “đếm chính xác tổng số giao dịch đã commit”, hãy **tính nó từ durable data** (ví dụ query `COUNT(*)` trên ledger hoặc snapshot) và xuất ra gauge/counter đại diện theo cách được đặt tên đúng. Vẫn phải lưu ý độ trễ query và việc monitoring collector có thể trễ/lỗi.

### 11.2. Audit trước hay sau commit?

`logger.info("committed")` trước `db.commit()` có thể nói sai khi transaction rollback. Ghi sau `db.commit()` có thể mất dòng nếu process crash ngay sau commit. Muốn có một dấu vết bền vững “đã commit”, nên ghi **commit marker/audit row trong transaction** hoặc dùng một outbox/transaction log có thể đối soát; log chỉ phản ánh hành vi cố ghi/dòng điều khiển.

## 12. Công bố kết quả: chỉ result vượt gate mới đi tới consumer

Các loại đầu ra thường có kênh khác nhau:

```mermaid
flowchart LR
    A[Valid business input] --> B[Process result]
    B --> C[Staging run + immutable data]
    C --> D{Quality / completeness gate?}
    D -->|PASS| E[Publish snapshot pointer]
    E --> F[Result API / table / topic]
    D -->|FAIL| G[BLOCKED / PROVISIONAL according to contract]
    H[Logs / metrics / traces] -.-> I[Operations monitoring]
    J[Quarantine decisions] --> K[Durable quarantine + replay]
```

### 12.1. Kết quả đã ghi chưa chắc được nhìn thấy

Một batch ghi 19/20 partition output nhưng vẫn còn một partition lỗi. Kết quả đã có nhiều row ở staging; tuy nhiên, **FINAL** chỉ nên xuất hiện khi:

1. Tập nguồn/partition bắt buộc đã đầy đủ theo source snapshot.
2. Schema, currency/unit, logic và reference version hợp lệ.
3. Dedup, join cardinality, aggregate và reconciliation đạt.
4. Quarantine/open error nằm trong ngưỡng hợp đồng.
5. Mọi staging artifact đã commit bền vững.
6. Publication pointer/manifest được chuyển **nguyên tử** theo giao thức.

Log `job completed` hoặc metric `worker_active=0` không chứng minh bất kỳ điều kiện nào trong sáu điều này.

### 12.2. PROVISIONAL phải được ghi nhãn

Nếu sản phẩm cho phép số liệu gần thời gian thực dù chưa đầy đủ, có thể công bố:

```text
dataset        = daily-sales
businessDay    = 2026-11-29
revision       = 7
visibility     = PROVISIONAL
completedUnits = 19
expectedUnits  = 20
quality        = PARTIAL
```

Consumer phải biết đây là dữ liệu **tạm**, không được tự hiển thị như báo cáo quyết toán FINAL. Khi đủ điều kiện, publisher có thể tạo revision 8 FINAL và thay active snapshot.

## 13. Batch: result, processing log và metric tại ba thời điểm khác nhau

Batch hữu hạn:

```text
read file -> parse -> validate -> join -> partial SUM/COUNT
          -> merge -> stage -> reconcile -> publish
```

**Result:**

- Tập output theo `runId` và nguồn snapshot/logic version.
- Có thể dùng staging table/file, manifest, checksum, count và total theo khóa.
- Chỉ được công bố khi run đủ unit, quality PASS.

**Log:**

- File/partition nào bắt đầu, hoàn thành, gặp lỗi.
- Có bao nhiêu retry, attempt ID, bước nào chậm.
- Có thể có log ở nhiều worker và nhiều attempt cho cùng file.

**Metric:**

- File/s, records/s, bytes/s, processing latency.
- CPU, heap, GC, queue depth, sink commit lag.
- Có thể reset theo lần chạy; dùng nhãn run/stage có cardinality phù hợp.

### 13.1. Khi một file được chạy lại

Nếu unit `part-004` đã commit rồi runner retry do mất ACK:

- Log có thể ghi `part-004 started` hai lần.
- Metrics attempt count có thể tăng hai.
- Result manifest phải **chỉ nhận một committed attempt** theo work-unit identity.
- Nếu audit cần ghi cả hai attempt, chúng phải mang attempt ID riêng; committed output vẫn giữ một logical effect.

### 13.2. Một báo cáo có thể thành công về kỹ thuật nhưng chưa công bố

Ví dụ `20/20` file đã ghi nhưng một file mang mapping version khác. Metric `files_processed_total=20` không chứng minh chất lượng. Gate có thể chặn FINAL; operator cần điều tra log/trace hoặc query audit để tìm unit sai, rồi rebuild/công bố revision mới.

## 14. Streaming: window state, output revision và chỉ số thời gian

Trong streaming, một event có thể đến sai thứ tự, muộn hoặc rất muộn. Các loại đầu ra:

| Thành phần | Nội dung | Dùng làm gì? |
|---|---|---|
| Keyed/window state | Sum/count, dedup IDs, join state, timers | Tạo kết quả đúng khi event đến |
| EARLY/ON_TIME/FINAL result | Giá trị tổng theo cửa sổ và revision | Business consumer hiển thị theo visibility |
| Late-data side output | Event bị tách theo chính sách | Correction/backfill/quarantine |
| Log | Watermark stall, checkpoint failure, event quá muộn | Điều tra |
| Metrics | `watermark_lag`, `open_windows`, `late_events_total` | Vận hành và cảnh báo |

### 14.1. Ví dụ một cửa sổ có nhiều bản cập nhật

```text
Window W = [10:00, 10:05)

Result revision 1: EARLY    count=1 total=100
Result revision 2: ON_TIME  count=2 total=300
Result revision 3: UPSERT   count=3 total=350
Result revision 4: FINAL    count=3 total=350
```

**Business total tại revision 4 là 350**, không phải `100+300+350+350=1100`. Metric `window_updates_emitted_total=4` đo số lần phát bản cập nhật; nó không phải tổng doanh thu, cũng không phải số unique events.

### 14.2. Watermark là metric tiến độ, không phải chứng cứ đối soát duy nhất

Một gauge `watermark_lag_seconds` có thể giảm khi các partition nhanh; nhưng nếu một partition bị đánh idle không đúng, hệ có thể final sớm và bỏ event hợp lệ. Không được dùng “watermark lag = 0” như chứng cứ duy nhất rằng mọi nguồn đã đầy đủ.

Phải kết hợp hợp đồng event time, allowed lateness, độ sẵn sàng của partition, checkpoint/source progress và khả năng correction/backfill.

### 14.3. State nội bộ không phải kết quả công bố

`HashMap<Key,WindowSum>` trong worker hoặc state backend có thể thay đổi sau mỗi event, replay và checkpoint. Consumer không nên truy vấn trực tiếp state đang biến đổi để làm báo cáo chính thức nếu chưa có snapshot/commit/publication boundary.

## 15. Xử lý phân tán: mỗi node có log, metric và attempt riêng

Giả sử ba worker xử lý ba partition:

```text
Worker A: partition 0 -> 4,000 event accepted
Worker B: partition 1 -> 3,000 event accepted
Worker C: partition 2 -> 3,000 event accepted
```

Worker B crash và replay 500 event. Hệ thống có thể đo:

```text
worker_read_attempts ≈ 10,500
unique_input_events  = 10,000
business_contributions_committed = 10,000 (nếu đều hợp lệ)
```

Nếu pipeline dùng `SUM/COUNT` có partial combine, số thông điệp shuffle có thể **nhỏ hơn** số input event; nếu join một-nhiều, số output fact có thể **lớn hơn** số input event. Không ép số lượng metric của các stage bằng số dòng business output.

### 15.1. Tập hợp metrics đa worker

- Counter theo process có thể reset khi worker restart; hệ metrics thường cần xử lý counter reset khi tính rate.
- Gauge `queue_depth` có thể cộng giữa worker nếu các queue độc lập và cùng đơn vị; nhưng p99 latency **không** được tính đơn giản bằng trung bình các p99 của mỗi worker.
- Histogram latency cần aggregate theo bucket/phương pháp hệ đo, hiểu phân bố và số mẫu.
- `max partition backlog` quan trọng vì một hot key có thể làm một reducer nghẽn trong khi trung bình toàn cụm thấp.
- Label `workerId/runId` có thể hữu ích nhưng phải kiểm soát cardinality và vòng đời, tránh tạo series vô hạn khi scale.

### 15.2. Tính đúng của partial result

Đối với `SUM/COUNT`:

```text
FinalSum(key) = SUM(CommittedPartialSum(key) từ các unit không trùng)
FinalCount(key) = SUM(CommittedPartialCount(key))
```

Nếu mapper retry và reducer nhận partial từ hai attempt của cùng unit, kết quả có thể sai dù `shuffle_bytes_total` chỉ đo đúng số byte đã truyền. **Execution metrics không phải commit protocol**. Cần unit/attempt ID, manifest hoặc dedup effect theo hợp đồng.

## 16. Quarantine, DLQ và error metric

Một event thiếu `amountCents`:

```text
Input: E-204 (missing amount)
Business result: chưa có đóng góp doanh thu
Quarantine: lưu bản gốc/tham chiếu + reason + source position
Log: cảnh báo MISSING_AMOUNT, không lộ payload nhạy cảm
Metric: records_quarantined_total{reason="missing_amount"} tăng
```

Nếu record được sửa sau đó:

1. Quarantine entry chuyển trạng thái có audit, không bị xóa mất provenance.
2. Replay giữ identity/revision theo hợp đồng.
3. Business effect mới được commit idempotent.
4. Bản result mới hoặc revision của aggregate được publish.
5. Log/metric có thể ghi thêm replay attempt, resolved count và publication event.

**Không lấy hiệu số `quarantined_total - replay_success_total` làm số record đang chờ xử lý nếu counters đo attempts/khác phạm vi.** Để biết số quarantine đang mở chính xác, truy vấn **durable quarantine state** theo identity; có thể xuất một gauge dẫn xuất cho monitoring.

### 16.1. STOP không đồng nghĩa metric lỗi tăng một lần

Một record “poison pill” có thể gây 100 retry rồi STOP. Counter error attempts có thể là 100, nhưng số unique failed business record chỉ là một. Hãy đặt tên metric rõ: `processor_failures_total` cho attempt và `quarantine_open_records` cho trạng thái hiện hành.

## 17. SQL: tách result table, audit ledger và metric view

Một mô hình đơn giản trong PostgreSQL:

```sql
-- 1. Result: giá trị kinh doanh theo run, không phải log.
CREATE TABLE result_snapshots (
    run_id       TEXT NOT NULL,
    currency     TEXT NOT NULL,
    category     TEXT NOT NULL,
    event_count  BIGINT NOT NULL CHECK (event_count >= 0),
    total_cents  BIGINT NOT NULL,
    PRIMARY KEY (run_id, currency, category)
);

-- 2. Ledger quyết định: một ID có một effect theo projection.
CREATE TABLE processing_decisions (
    projection_id   TEXT NOT NULL,
    event_id        TEXT NOT NULL,
    source_partition TEXT NOT NULL,
    source_offset   BIGINT NOT NULL,
    outcome         TEXT NOT NULL CHECK (
        outcome IN ('APPLIED','SKIPPED','QUARANTINED')
    ),
    reason_code     TEXT NOT NULL,
    logic_version   TEXT NOT NULL,
    committed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (projection_id, event_id)
);

-- 3. Publication pointer: chỉ run được phép hiện.
CREATE TABLE active_results (
    dataset_id     TEXT PRIMARY KEY,
    active_run_id  TEXT NOT NULL,
    revision       BIGINT NOT NULL CHECK (revision > 0),
    visibility     TEXT NOT NULL CHECK (
        visibility IN ('PROVISIONAL','FINAL')
    )
);
```

Mã trên chỉ minh họa **các lớp dữ liệu**, chưa phải đầy đủ transaction/foreign key/retention cho production. Nếu `run_id` có scope ngày, cần bổ sung khóa và constraint tránh active pointer trỏ sai dataset/day; bảng quyết định cũng cần xử lý event không parse được ID bằng source identity phù hợp.

### 17.1. Query business output

```sql
SELECT
    a.dataset_id,
    a.revision,
    a.visibility,
    r.currency,
    r.category,
    r.event_count,
    r.total_cents
FROM active_results AS a
JOIN result_snapshots AS r
  ON r.run_id = a.active_run_id
WHERE a.dataset_id = 'daily-sales'
  AND a.visibility = 'FINAL';
```

Đây là câu hỏi về **result đã công bố**. Cần bảo vệ snapshot `result_snapshots` không bị sửa sau khi publish; toàn bộ staging/validate/publish phải theo giao thức commit của hệ.

### 17.2. Query số quyết định đã commit

```sql
SELECT outcome, COUNT(*) AS committed_decisions
FROM processing_decisions
WHERE projection_id = 'sales-v3'
GROUP BY outcome
ORDER BY outcome;
```

Đây là phép đếm **ledger quyết định** trong phạm vi projection, không phải `records_attempted_total`. Nếu muốn lấy số lượng lỗi gần thời gian thực, có thể export một metric từ view hoặc transaction log đó, nhưng monitoring vẫn không thay bảng nguồn sự thật.

### 17.3. Tại sao không lưu mọi log vào result table?

Result có khóa và retention/visibility riêng; log thường có số lượng lớn hơn nhiều, bị sample, nhiều attempt và có thể chứa lỗi stack trace. Trộn cả hai sẽ gây:

- Khó bảo đảm schema business không thay đổi khi log format đổi.
- Khó kiểm soát quyền truy cập và retention khác nhau.
- Dễ truy vấn nhầm log retry thành transaction.
- Dễ tạo gánh storage/IO cho bảng báo cáo.

Việc **liên kết qua runId/traceId/source position** tốt hơn việc nhét mọi thông tin vào một bảng có ý nghĩa mơ hồ.

## 18. Java 17: tách ba đầu ra bằng kiểu và ranh giới rõ ràng

Ví dụ tự chứa này mô phỏng một batch trong một JVM. Các sự kiện có `eventId` ổn định; record duplicate có cùng ID/nội dung được nhận biết, record không thuộc currency được cách ly theo hợp đồng minh họa. Một luồng xử lý:

- Tính `Map<GroupKey, Stats>` như **candidate business result**.
- Ghi một `DecisionAudit` trong bộ nhớ cho mỗi attempt để thấy đường phân loại.
- Ghi `java.util.logging.Logger` chỉ cho **thông tin vận hành**, không chứa số tiền/payload.
- Cập nhật `LongAdder` counters đo **lượt thử và quyết định của process**, không giả là durable metric sau restart.
- Khi chuẩn bị hiển thị, chỉ trả `ResultSnapshot` bất biến có trạng thái `PROVISIONAL` nếu còn quarantine.

**Quan trọng:** demo **không tạo transaction database, checkpoint hoặc publication bền vững**. Audit list, dedup map và metrics đều chỉ ở RAM. Production phải thay chúng bằng giao thức commit/source progress/ledger được thiết kế riêng.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.atomic.LongAdder;
import java.util.logging.Logger;

public class ResultLogMetricsDemo {
    private static final Logger LOG =
            Logger.getLogger(ResultLogMetricsDemo.class.getName());

    record Event(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record SourceRecord(
            String partition, long offset, Event event
    ) {}

    record GroupKey(String currency, String category) {}

    record Stats(long count, long totalCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(totalCents, other.totalCents()));
        }
    }

    enum Outcome { APPLIED, SKIPPED, QUARANTINED }
    enum Visibility { PROVISIONAL, FINAL }

    record DecisionAudit(
            String partition,
            long offset,
            Outcome outcome,
            String reasonCode
    ) {}

    record MetricsSnapshot(
            long readAttempts,
            long appliedAttempts,
            long skippedAttempts,
            long quarantinedAttempts
    ) {}

    record ResultSnapshot(
            String runId,
            Visibility visibility,
            Map<GroupKey, Stats> groups,
            int openQuarantine
    ) {
        ResultSnapshot {
            groups = Map.copyOf(groups);
        }
    }

    static final class Engine {
        private final Map<String, Event> appliedById =
                new HashMap<>();
        private final Map<GroupKey, Stats> totals =
                new HashMap<>();
        private final List<DecisionAudit> audit =
                new ArrayList<>();

        // Process-local monitoring; KHÔNG phải durable ledger.
        private final LongAdder readAttempts = new LongAdder();
        private final LongAdder appliedAttempts = new LongAdder();
        private final LongAdder skippedAttempts = new LongAdder();
        private final LongAdder quarantinedAttempts = new LongAdder();

        private void recordDecision(
                SourceRecord source,
                Outcome outcome,
                String reason
        ) {
            audit.add(new DecisionAudit(
                    source.partition(),
                    source.offset(),
                    outcome,
                    reason));

            // Log chỉ chứa metadata vận hành, không ghi payload.
            LOG.fine(() -> "stage=process partition="
                    + source.partition()
                    + " offset=" + source.offset()
                    + " outcome=" + outcome
                    + " reason=" + reason);
        }

        void handle(SourceRecord source) {
            readAttempts.increment();
            if (source == null || source.partition() == null
                    || source.partition().isBlank()
                    || source.offset() < 0L
                    || source.event() == null) {
                throw new IllegalArgumentException(
                        "Source identity/payload không hợp lệ");
            }

            Event event = source.event();
            if ("HEARTBEAT".equals(event.kind())) {
                skippedAttempts.increment();
                recordDecision(source, Outcome.SKIPPED,
                        "CONTROL_RECORD");
                return;
            }
            if (!"SALE".equals(event.kind())
                    && !"CORRECTION".equals(event.kind())) {
                throw new IllegalArgumentException(
                        "Unsupported event kind; STOP batch");
            }
            if (event.eventId() == null
                    || event.eventId().isBlank()
                    || event.category() == null
                    || event.category().isBlank()) {
                quarantinedAttempts.increment();
                recordDecision(source, Outcome.QUARANTINED,
                        "MISSING_REQUIRED_FIELD");
                return;
            }
            if (!"USD".equals(event.currency())
                    || ("SALE".equals(event.kind())
                        && event.amountCents() < 0L)) {
                quarantinedAttempts.increment();
                recordDecision(source, Outcome.QUARANTINED,
                        "OUT_OF_CONTRACT");
                return;
            }

            Event previous = appliedById.get(event.eventId());
            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                            "Event ID conflict; STOP batch");
                }
                skippedAttempts.increment();
                recordDecision(source, Outcome.SKIPPED,
                        "DUPLICATE_SAME_EVENT");
                return;
            }

            GroupKey key = new GroupKey(
                    event.currency(), event.category());
            Stats old = totals.getOrDefault(
                    key, new Stats(0L, 0L));
            Stats next = old.plus(
                    new Stats(1L, event.amountCents()));

            // Demo một thread: cập nhật state tại một nơi.
            // Không thay thế database transaction trong production.
            totals.put(key, next);
            appliedById.put(event.eventId(), event);
            appliedAttempts.increment();
            recordDecision(source, Outcome.APPLIED, "VALID");
        }

        MetricsSnapshot metrics() {
            return new MetricsSnapshot(
                    readAttempts.sum(),
                    appliedAttempts.sum(),
                    skippedAttempts.sum(),
                    quarantinedAttempts.sum());
        }

        List<DecisionAudit> audit() {
            return List.copyOf(audit);
        }

        ResultSnapshot candidate(String runId) {
            long quarantined = quarantinedAttempts.sum();
            if (quarantined > Integer.MAX_VALUE) {
                throw new IllegalStateException("Quarantine count overflow");
            }
            Visibility visibility = quarantined == 0
                    ? Visibility.FINAL : Visibility.PROVISIONAL;
            return new ResultSnapshot(
                    runId, visibility, totals, (int) quarantined);
        }
    }

    public static void main(String[] args) {
        List<SourceRecord> input = List.of(
                new SourceRecord("sales-0", 0,
                        new Event("E1", "SALE", "USD", "PHONE", 1200)),
                new SourceRecord("sales-0", 1,
                        new Event("E2", "SALE", "USD", "LAPTOP", 2500)),
                new SourceRecord("sales-0", 2,
                        new Event("H1", "HEARTBEAT", "USD", "-", 0)),
                new SourceRecord("sales-0", 3,
                        new Event("E3", "SALE", "USD", "PHONE", 300)),
                new SourceRecord("sales-0", 4,
                        new Event("E4", "CORRECTION", "USD",
                                "PHONE", -100)),
                // Replay: cùng E3 và cùng payload, khác offset.
                new SourceRecord("sales-0", 5,
                        new Event("E3", "SALE", "USD", "PHONE", 300)),
                new SourceRecord("sales-0", 6,
                        new Event("E5", "SALE", "EUR", "PHONE", 700)),
                new SourceRecord("sales-0", 7,
                        new Event("E6", "SALE", "USD", "BOOK", 500))
        );

        Engine engine = new Engine();
        input.forEach(engine::handle);

        ResultSnapshot result = engine.candidate("demo-run-1");
        MetricsSnapshot metrics = engine.metrics();

        Map<String, Stats> sorted = new TreeMap<>();
        result.groups().forEach((key, value) ->
                sorted.put(key.currency() + "/" + key.category(),
                        value));

        System.out.println("visibility=" + result.visibility());
        System.out.println("results=" + sorted);
        System.out.println("readAttempts=" + metrics.readAttempts());
        System.out.println("appliedAttempts=" + metrics.appliedAttempts());
        System.out.println("skippedAttempts=" + metrics.skippedAttempts());
        System.out.println("quarantinedAttempts="
                + metrics.quarantinedAttempts());
        System.out.println("auditRows=" + engine.audit().size());
        System.out.println("openQuarantine=" + result.openQuarantine());
    }
}
```

Kết quả của các dòng `System.out.println` (không tính output của logger, vốn tùy cấu hình log level):

```text
visibility=PROVISIONAL
results={USD/BOOK=Stats[count=1, totalCents=500], USD/LAPTOP=Stats[count=1, totalCents=2500], USD/PHONE=Stats[count=3, totalCents=1400]}
readAttempts=8
appliedAttempts=5
skippedAttempts=2
quarantinedAttempts=1
auditRows=8
openQuarantine=1
```

**Các con số có ý nghĩa khác nhau:**

- `readAttempts=8`: số lượt xử lý mà demo nhận, **không** phải số giao dịch được cộng.
- `appliedAttempts=5`: năm event ID được tính vào candidate trong lần chạy này; bản E3 replay không cộng lần hai.
- `skippedAttempts=2`: một heartbeat và một duplicate.
- `quarantinedAttempts=1`: một event EUR chưa có hợp đồng xử lý theo demo.
- `results`: ba nhóm doanh thu USD, với tổng `500+2500+1400=4400` cent.
- `auditRows=8`: một dòng quyết định **trong RAM** cho mỗi lượt chạy qua `handle`; không phải tám event kinh doanh riêng.
- `visibility=PROVISIONAL`: có sự kiện bị cách ly nên demo **không** gắn nhãn FINAL, dù ba nhóm USD có số học đúng.

### 18.1. Vì sao chọn những cấu trúc này?

| Cấu trúc Java | Trách nhiệm |
|---|---|
| `Map<String,Event> appliedById` | Dedup trong một lượt chạy; cần persistent state khi production |
| `Map<GroupKey,Stats> totals` | Candidate business aggregate |
| `List<DecisionAudit> audit` | Minh họa dòng quyết định; không bền vững |
| `LongAdder` | Đếm attempt cục bộ; không phải source of truth |
| `Logger` | Thông báo stage/reason cho quan sát |
| `ResultSnapshot` + `Map.copyOf` | Đóng băng view result trong một JVM |
| `Visibility` | Trạng thái được phép hiển thị theo chính sách minh họa |

Các bản ghi `Event`, `Stats` và `GroupKey` là immutable record. `Map.copyOf` tạo một map không sửa được qua API công bố; khi value có object mutable, cần tạo bản sao sâu hoặc serialize snapshot bền vững.

### 18.2. Giới hạn của mã minh họa

1. **Không có database transaction, broker ACK, checkpoint hay publication pointer thật.** Gọi `candidate()` tạo bản snapshot trong RAM, không chứng minh run đã được publish chính thức.
2. `LongAdder` phục vụ process monitoring; khi restart, counter và mọi state demo được tạo lại. Không được dùng nó như số lượng transaction đã commit xuyên nhiều instance.
3. `DecisionAudit` là `ArrayList` trong RAM; production muốn audit bền vững phải có storage/commit protocol, idempotency và quyền truy cập.
4. Code không có bộ đo thời gian hoặc exporter Prometheus/OpenTelemetry; cần instrument theo hệ cụ thể khi dùng thật.
5. Nguồn `List` hữu hạn và một thread. Parallel processing phải bảo vệ shared state và merge partial đúng; không gọi trực tiếp `HashMap.put` từ nhiều worker.
6. Record EUR bị cách ly chỉ theo hợp đồng ví dụ. Hệ thực có thể dùng nhiều currency và cần group riêng hoặc quy đổi bằng tỷ giá có version.
7. `CORRECTION -100` được coi là một delta hợp lệ đã xác minh upstream; sản phẩm thật cần liên kết revision/transaction gốc và chống correction trùng.
8. Code không đo số byte RAM, queue, sink retry hoặc p99 latency. Không dùng output của demo làm benchmark.
9. Event ID được giả định ổn định; mã không kiểm tra content hash/retention xuyên restart. Duplicate mâu thuẫn làm STOP, không phải tự ghi đè.
10. Việc có quarantine làm PROVISIONAL chỉ là chính sách minh họa. Với nghiệp vụ yêu cầu đầy đủ, phải **BLOCK publication** thay vì cho hiển thị số tạm.

## 19. Java Collections, Stream API và đúng đối tượng cần tổng hợp

Java Streams hữu ích để xử lý **dữ liệu nguồn đã được phân loại hợp lệ** hoặc các business contributions được commit:

```java
record Sale(String currency, String category, long cents) {}

// Input ở đây phải là tập đóng góp hợp lệ, không trùng ID.
Map<String, Long> byGroup = validSales.stream().collect(
        java.util.stream.Collectors.groupingBy(
                s -> s.currency() + "/" + s.category(),
                java.util.stream.Collectors.reducing(
                        0L,
                        Sale::cents,
                        Math::addExact
                )
        )
);
```

Đây là **đoạn minh họa** khi biến `validSales` đã được xác định trước, không phải code độc lập thay cho ví dụ đầy đủ ở mục 18. Nếu `validSales` lấy bằng cách parse log `INFO processed ...` hoặc đọc mọi message từ DLQ thì pipeline đã chọn sai nguồn dữ liệu.

### 19.1. Không lạm dụng `peek` cho effect quan trọng

```java
// Không nên dựa vào side effect trong peek để tính chính xác
// số record đã COMMIT:
stream.peek(row -> metrics.incrementProcessed())
      .filter(this::isValid)
      .collect(...);
```

`peek` và các side effect trong pipeline phụ thuộc cách thực thi, phép toán terminal, short-circuiting và tối ưu hóa của Stream. Ngoài ra, việc chạy qua `peek` **không đồng nghĩa** sink đã commit. Hãy đo ranh giới được định nghĩa rõ; lưu business effect trong hệ dữ liệu có commit protocol.

### 19.2. `parallelStream` không làm metric trở thành chính xác toàn cục

Với parallel stream, một `HashMap` hoặc bộ đếm `long` chia sẻ không đồng bộ có thể race. `LongAdder` tốt cho bộ đếm process-local khi nhiều thread cùng cập nhật, nhưng việc dùng concurrent counter chỉ giải quyết **thread safety của metric**, không giải quyết replay, transaction và exactly-once effect.

## 20. Hợp đồng lưu giữ, quyền truy cập và chi phí

| Loại dữ liệu | Vòng đời thường gặp | Trách nhiệm quản trị |
|---|---|---|
| Result đã công bố | Theo kỳ báo cáo và quy định audit/backup | Schema, version, quyền consumer, retention |
| Source facts/ledger | Theo khả năng replay và yêu cầu nghiệp vụ | Identity, ordering, commit, privacy |
| Audit decision | Theo yêu cầu đối soát/compliance | Tamper resistance, access control, evidence |
| Application log | Retention phục vụ điều tra; có thể sample/rotate | PII redaction, log-level, chi phí lưu |
| Metrics | Time series retention/downsampling | Unit, labels, cardinality, aggregation |
| Traces | Thường sample/retention có giới hạn | Correlation và bảo vệ span attributes |
| Quarantine | Tới khi xử lý/retention theo hợp đồng | Payload protection, replay state, owner |
| Staging artifacts | Cho đến publish/rollback và hết khả năng recovery | GC an toàn, checksum, snapshot pinning |

**Không đưa payload thô hoặc thông tin nhạy cảm vào nhãn metrics.** Dữ liệu trace/log cũng cần áp chính sách masking, quyền truy cập, mã hóa và thời gian lưu. Việc kiểm toán đòi hỏi có thể truy lại nguyên nhân không đồng nghĩa cho phép mọi operator đọc toàn bộ dữ liệu cá nhân.

### 20.1. Tại sao retention khác nhau?

Một log debug có thể chỉ cần một thời gian ngắn để điều tra sự cố; nhưng một báo cáo đã được ký/công bố có thể cần được giữ lâu theo chính sách nghiệp vụ. Nếu dùng retention của log để quản lý source facts, bạn có thể không còn đủ dữ liệu để replay/backfill. Nếu giữ mọi trace thô vô hạn như ledger, chi phí storage và rủi ro dữ liệu tăng không kiểm soát.

### 20.2. Chỉ metric đúng đơn vị mới được cộng

`queue_depth_records` không cộng trực tiếp với `queue_bytes`; p99 latency của các worker không phải cứ lấy trung bình là p99 toàn cụm. Một `histogram` có bucket/semantic phù hợp mới giúp tổng hợp phân bố theo hệ quan sát. Khi tính tiền, `USD` và `VND` cũng không được cộng nếu chưa có phép quy đổi và version.

## 21. Kiểm thử bằng các bất biến riêng

### 21.1. Bất biến business result

Với tập input hợp lệ đã xác định:

```text
ResultCount(group)
  = số đóng góp hợp lệ thuộc group theo contract.

ResultSum(group)
  = tổng amount theo group, cùng currency/unit.

ResultVersion
  = bản đang được publication pointer tham chiếu.
```

Nếu input được phát lại, **business result không đổi** trừ khi có correction/revision hợp lệ. Nếu gọi lại cùng event ID sau commit, phải dùng dedup/idempotency.

### 21.2. Bất biến audit/decision

```text
CommittedSourceIdentities
  = APPLIED + SKIPPED + QUARANTINED
```

Đẳng thức này dành cho **committed prefix**, các trạng thái loại trừ nhau và identity ổn định. Khi còn STOP/uncommitted, phải tách riêng phần chưa hoàn thành. Audit attempts có thể nhiều hơn số identity, nên không cộng tất cả audit rows không phân loại.

### 21.3. Bất biến metrics và logging

- `attempts_total` có thể tăng vì retry; nó **không** cần bằng số unique event.
- `queue_depth` không được âm, byte outstanding phải có trần theo thiết kế.
- Histogram latency phải nhận mẫu ở ranh giới đo đúng.
- Log ERROR/STOP phải có reason/trace/run đủ để điều tra, nhưng không làm lộ payload nhạy cảm.
- Metric labels phải ổn định và cardinality hữu hạn theo chiến lược đã chọn.
- Khi exporter mất kết nối, pipeline phải có chính sách quan sát/quản trị riêng; **không giả mạo business output** để che mất metric.

### 21.4. Bất biến publication

```text
Mỗi lần đọc result chính thức:
  thấy một snapshot đủ điều kiện với revision xác định.

Không được:
  thấy nửa snapshot cũ + nửa snapshot mới;
  thấy STAGING như FINAL;
  thấy bản PROVISIONAL bị coi là không thể sửa.
```

Một lần publish thất bại **không** được làm active pointer trỏ vào run chưa hoàn tất.

## 22. Ma trận thử nghiệm lỗi và khôi phục

| Tình huống | Business result kỳ vọng | Log/metric có thể thế nào? |
|---|---|---|
| Worker crash trước khi ghi sink | Không nhận effect chưa commit | Có log bắt đầu xử lý, attempts tăng |
| Sink commit rồi mất ACK | Không cộng lại event khi replay | Retry/timeout log tăng |
| Log collector mất kết nối | Result vẫn đúng nếu sink bền vững | Thiếu log trong collector |
| Metrics exporter bị restart | Không thay business result | Counter process có thể reset |
| Source gửi duplicate E3 | Không thêm đóng góp | `duplicate_skipped_total` có thể tăng |
| Event thiếu amount | Không coi amount=0; quarantine/STOP | Metric lỗi và audit reason có thể xuất hiện |
| Quarantine sink lỗi | Không ACK record như đã xử lý | Error/STOP, queue/backpressure |
| Audit commit thất bại khi là điều kiện giao dịch | Không công bố effect nửa vời | Log lỗi có thể xuất hiện |
| Join fanout do reference trùng | Chặn hoặc xử lý theo hợp đồng | Throughput metric có thể vẫn “tốt” |
| Watermark chậm | Không FINAL sớm trái policy | `watermark_lag` tăng, log cảnh báo |
| Task shuffle được retry | Không nhận partial từ hai committed attempts | Traffic/log/attempt count tăng |
| Publication pointer rollback | Reader vẫn thấy revision trước | Log publish failed |
| Pointer commit nhưng notification mất | Result mới đã active theo DB | Consumer/cache có thể trễ |
| Reader pin snapshot cũ | Tiếp tục xem cùng revision hợp lệ | Metric cache freshness có thể chênh |
| Nhiều worker cùng sửa shared map | Không cho phép race ảnh hưởng totals | Metrics race có thể không chỉ ra kết quả sai |

### 22.1. Cách kiểm tra mạnh hơn “metric xanh”

Hãy lấy snapshot nguồn đã chốt, chạy **baseline tuần tự** và so:

1. Tập unique event IDs được APPLY/SKIP/QUARANTINE.
2. Result theo `(currency,category,window,logicVersion)`.
3. Quan hệ join, số cặp hợp lệ và correction/retraction.
4. Kết quả trước/sau retry, restart và thay số worker.
5. Snapshot được phép nhìn thấy trước/sau commit publication.

Metrics/logs/traces dùng để **giải thích** nguyên nhân khi hai kết quả khác nhau, không phải tiêu chí duy nhất thay cho so sánh dữ liệu.

### 22.2. Test độ chịu lỗi của observability

Tắt logger, chặn network collector, hoặc tăng sampling để thấy ít trace hơn. Nếu pipeline vẫn commit đúng, business result phải không thay đổi. Tuy nhiên, nếu tổ chức có yêu cầu **audit bắt buộc**, không được coi audit như logger tùy chọn: thất bại khi ghi audit có thể phải chặn commit theo hợp đồng.

## 23. Hướng dẫn điều tra sự cố theo đúng lớp dữ liệu

### Trường hợp A: Dashboard báo doanh thu sai

1. Xác nhận dataset, revision, currency và scope của snapshot đang active.
2. Đối soát `COUNT/SUM` với source facts đã dedup và hợp đồng join/correction.
3. Kiểm tra quarantine và bản ghi chưa commit.
4. Dùng log/trace tìm stage/sink hoặc worker có lỗi.
5. Dùng metrics xem backlog, timeout, late-data spike.

Đừng bắt đầu bằng cách sửa counter `sales_total` trên monitoring rồi coi lỗi doanh thu được giải quyết.

### Trường hợp B: Dashboard đúng nhưng metric `processed_total` thấp

1. Kiểm tra metric đang đếm **attempt**, **commit** hay record đã publish.
2. Xem exporter/collector bị restart/mất mẫu hay counter reset không.
3. So dữ liệu bền vững với snapshot đầu ra.
4. Sửa instrument/metric pipeline và mô tả độ tin cậy; **không** thay đổi result đúng để khớp metric sai.

### Trường hợp C: Nhiều log ERROR nhưng không mất record

Có thể là retry đã thành công với idempotency. Cần kiểm tra:

- Có bao nhiêu distinct event IDs thật sự bị lỗi vĩnh viễn?
- Có timeout sau commit rồi replay được skip?
- Các error attempts có đang tạo retry storm không?
- Có tăng p99 latency và backlog dù kết quả cuối vẫn đúng?

Vì vậy, kết quả đúng và hệ thống khỏe mạnh là **hai mục tiêu cần đo riêng**. Một hệ đúng sau 10.000 retry vẫn có thể tốn tài nguyên/vi phạm SLA; một hệ chạy rất nhanh vẫn có thể ghi sai.

## 24. Những sai lầm thường gặp

1. **Cộng các số trong application log để tính doanh thu.** Log có thể lặp/mất/sampled.
2. **Dùng counter process-local như ledger đã commit.** Restart làm reset và không có event identity.
3. **Dùng nhãn metric `eventId` hoặc `customerId`.** Bùng cardinality và có nguy cơ lộ dữ liệu.
4. **Đặt tên `processed_total` mà không định nghĩa ranh giới xử lý.** Người đọc hiểu nhầm attempt với effect.
5. **Coi trace là bản ghi mọi sự kiện.** Trace có thể sampled hoặc mất context.
6. **Đặt `logger.info("committed")` trước transaction commit.** Log có thể ghi trong khi rollback.
7. **Không phân biệt audit attempt với committed decision.** Replay bị đếm như giao dịch mới.
8. **Coi quarantine là đã APPLY.** Result thiếu giao dịch nhưng bị công bố như đầy đủ.
9. **Đặt `processed=true` cho cả SKIPPED, QUARANTINED và APPLIED.** Khó replay/đối soát.
10. **Dùng `COUNT(log lines)` như `COUNT(DISTINCT eventId)`.** Retry phá đẳng thức.
11. **Tin rằng mọi output rows đều đại diện một input event.** Join/window có thể tăng cardinality.
12. **Cộng các revision EARLY/UPSERT/FINAL như fact.** Nhân số liệu cửa sổ.
13. **Đọc bảng staging vì thấy row đã có.** Bỏ publication gate.
14. **Coi `worker_active=0` là tất cả partition đã commit.** Có thể có unit thiếu.
15. **Dùng metrics để che chất lượng: “error rate thấp nên tổng đúng”.** Sai join/currency vẫn tồn tại.
16. **Giữ raw payload và secret trong log ở mọi stage.** Tăng rủi ro quyền riêng tư.
17. **Lưu audit bắt buộc bằng log best-effort.** Không đủ durability/retention cho compliance.
18. **Gộp p99 của worker bằng trung bình p99.** Thống kê sai khi phân bố/lượng mẫu khác nhau.
19. **Chỉ kiểm thử đường thành công.** Không phát hiện mất log, reset metric hoặc commit mơ hồ.
20. **Không tính retention/GC của snapshot cũ.** Reader còn pin revision có thể lỗi.
21. **Tự sửa result để cho khớp dashboard metric.** Đảo ngược nguồn sự thật.
22. **Tin rằng Kafka topic tên “events-log” tự bảo đảm ledger.** Cần schema, identity và commit contract.

## 25. Bài tập vận dụng

**Bài 1 — Phân loại.** Hãy phân loại `daily_sales`, `logger.warn`, `http_requests_total`, `traceId`, `quarantine_table` và `published_run_id`. Mỗi loại cần hợp đồng gì?

**Bài 2 — Retry.** Một event được xử lý thành công ở attempt 1 nhưng mất ACK, sau đó replay và skip. Hãy xác định số read attempts, committed effects, duplicate skips và số dòng log có thể có.

**Bài 3 — Metrics.** Giải thích khác nhau giữa `records_attempted_total`, `records_applied_committed_total`, `queue_depth_records` và `sink_commit_seconds`.

**Bài 4 — Metric reset.** Worker A restart ba lần, counter cục bộ trở về 0 mỗi lần. Tại sao lấy giá trị hiện tại của counter để suy tổng lịch sử là sai? Đề xuất tính rate/ledger đúng.

**Bài 5 — Cardinality.** Vì sao `eventId` không nên là nhãn metric, nhưng có thể cần xuất hiện trong audit log có quyền truy cập? Thiết kế cách liên kết bằng trace/correlation ID.

**Bài 6 — Privacy.** Một log `INFO` chứa nguyên JSON của khách hàng và số tài khoản. Hãy thiết kế log có cấu trúc với errorCode, runId, partition, offset mà không làm lộ payload.

**Bài 7 — Result schema.** Thiết kế khóa và schema của báo cáo doanh thu theo ngày, currency, category, logicVersion; nêu cách correction tạo revision.

**Bài 8 — Stream API.** Với tập `Sale` hợp lệ, viết collector tính `SUM/COUNT` theo `(currency,category)`, dùng `Math.addExact`. Vì sao không tạo source list bằng cách đọc application logs?

**Bài 9 — Java.** Chạy `ResultLogMetricsDemo`, giải thích vì sao tổng USD=4400 cent nhưng `readAttempts=8` và `auditRows=8`.

**Bài 10 — Duplicate conflict.** Sửa demo để event E3 lần replay có amount khác. Kỳ vọng xử lý thế nào để không ghi sai kết quả?

**Bài 11 — Quarantine.** Record EUR chưa được hỗ trợ bị quarantine. Khi thêm chính sách tiền tệ, cần làm gì để đưa record quay vào result và giữ provenance?

**Bài 12 — Log shipper.** Hệ thống log mất kết nối nhưng sink commit bình thường. Có cần thay đổi số doanh thu đã công bố không? Những biện pháp observability nào cần làm?

**Bài 13 — Audit durability.** Vì sao một bảng transactionally committed audit khác với `logger.info`? Thiết kế ranh giới commit nếu audit là bắt buộc.

**Bài 14 — Batch unit.** Một worker retry file `part-003` hai lần nhưng chỉ một attempt được commit. Những counter/log/result marker nào có thể khác nhau?

**Bài 15 — Streaming.** Một cửa sổ phát EARLY 100, ON_TIME 300, UPSERT 350, FINAL 350. Kết quả hiện tại là bao nhiêu? Metric `window_updates_emitted_total` tăng mấy lần?

**Bài 16 — Late data.** Event tới rất muộn sau FINAL. Phân biệt business correction, quarantine record, log cảnh báo và metric `late_events_total`.

**Bài 17 — Shuffle.** 100 triệu input event được map-side combine thành 50.000 partial message. Vì sao `shuffle_messages_total` khác `applied_events_total` mà không phải lỗi?

**Bài 18 — Join fanout.** Một order join với ba payment hợp lệ. Tổng số result rows có thể lớn hơn số order ra sao? Lựa chọn khóa cặp join để chống replay mà không bỏ match hợp lệ.

**Bài 19 — Snapshot.** Publisher đã ghi 19/20 partition output và log “all running workers complete”. Có được publish FINAL không? Cần những bằng chứng nào khác?

**Bài 20 — SQL.** Dùng `result_snapshots`, `processing_decisions` và `active_results` để viết query đối soát số committed decisions theo outcome, và query lấy result FINAL.

**Bài 21 — P99.** Hai worker có p99 riêng và lượng mẫu khác nhau. Tại sao trung bình hai p99 không phải p99 toàn cụm? Cần thống kê/histogram nào?

**Bài 22 — Backpressure.** Một queue tăng tới 100.000 record nhưng log vẫn chủ yếu INFO. Metric nào giúp phát hiện quá tải, và quyết định nghiệp vụ nào **không** được thay chỉ vì queue sâu?

**Bài 23 — Publication revision.** Reader gọi hai API khác nhau và lấy revision 4 từ API 1, revision 5 từ API 2. Thiết kế cách pin snapshot cho cùng một báo cáo.

**Bài 24 — Fault injection.** Tạo thử nghiệm crash sau sink commit trước ACK; chặn log collector và reset metrics exporter. Chứng minh business result vẫn đúng và chỉ rõ lớp nào có thể mất quan sát.

**Bài 25 — Hợp đồng đầy đủ.** Viết bảng metadata cho business result, audit, log, metrics, trace và quarantine của một pipeline giao dịch: identity, retention, owner, commit, reader và quality gates.

### Gợi ý bài 2 và bài 15

**Bài 2:**

```text
Read attempts:       2
Committed effects:   1
Duplicate skip:      1
Log lines:           phụ thuộc cấu hình và hệ thu thập
```

**Bài 15:**

```text
Revision 1 EARLY    100
Revision 2 ON_TIME  300
Revision 3 UPSERT   350
Revision 4 FINAL    350

Current full value = 350
Window updates emitted = 4 attempts thành công nếu metric
định nghĩa đếm mỗi lần phát output.
```

## 26. Ghi nhớ

**Dữ liệu kết quả, nhật ký và chỉ số theo dõi không thể thay thế lẫn nhau.** **Result** trả lời “giá trị nghiệp vụ được công bố là gì?” và cần schema, identity, state/commit, đối soát và revision. **Log** trả lời “công việc đã xảy ra như thế nào?” và có thể lặp/mất theo retry, log level hoặc sampling. **Metrics** trả lời “hệ thống đang vận hành ra sao theo thời gian?” và phản ánh attempts, queue, latency hoặc các trạng thái được đặt tên rõ; metric không phải ledger bền vững. **Audit/quarantine** có hợp đồng riêng khi cần giữ bằng chứng và phát lại dữ liệu chưa hợp lệ.

Trong **DATA_PROCESSING**, hãy tạo business output từ **input hợp lệ và state/transaction có kiểm chứng**, không tính kết quả bằng log/metric. Gắn mọi đầu ra với run, partition, event ID/logic version ở mức phù hợp, nhưng giới hạn cardinality và dữ liệu nhạy cảm của telemetry. Với batch, chỉ công bố snapshot đã đủ unit và qua quality gate; với streaming, phân biệt window revision với fact; với phân tán, phân biệt attempt/partial/shuffle metric với committed effect. Khi lỗi và replay, **đối soát result theo unique identity và khóa nghiệp vụ**, dùng log/metrics/traces để điều tra, và chỉ tuyên bố FINAL sau ranh giới công bố bền vững và nhất quán.
