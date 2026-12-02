# Quyết định dừng, bỏ qua hoặc cách ly theo hợp đồng

Một pipeline DATA_PROCESSING đọc sự kiện doanh thu từ message broker, chuẩn hóa mã danh mục, lọc bản ghi, join bảng tham chiếu, gom nhóm rồi tính tổng tiền. Trong một lô 100.000 sự kiện, hệ thống gặp ba tình huống: một heartbeat không mang giao dịch; một bản ghi bán hàng thiếu `eventId`; và một sự kiện có `schemaVersion` chưa được ứng dụng hỗ trợ. Nếu mọi lỗi đều làm dừng job, pipeline dễ bị tắc chỉ vì một bản ghi đơn lẻ. Nhưng nếu mọi lỗi đều được `catch (...)` rồi bỏ qua, báo cáo có thể thiếu tiền mà không ai biết. Đưa tất cả lỗi vào dead-letter queue (DLQ) cũng không đúng: database không kết nối được không biến hàng nghìn bản ghi hợp lệ thành dữ liệu xấu.

Giải pháp là **định nghĩa một hợp đồng quyết định lỗi**: điều kiện nào buộc **dừng** (*stop/fail*), điều kiện nào được **bỏ qua** (*skip*), điều kiện nào phải **cách ly** (*quarantine*) để sửa hoặc phát lại. Những hành vi này phải được quyết định trước khi gặp sự cố, gắn với độ quan trọng nghiệp vụ, khả năng khôi phục, tính toàn vẹn kết quả, phạm vi commit và mức độ quan sát được.

Bài thuộc chương **Lỗi và khôi phục** của module **DATA_PROCESSING**. Nội dung liên hệ trực tiếp tới chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp bằng Java Collections/Stream API; đồng thời phân biệt batch, streaming, xử lý phân tán, state, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi **dữ liệu**, lỗi **hợp đồng/schema**, lỗi **nghiệp vụ**, lỗi **hạ tầng tạm thời**, lỗi **logic** và lỗi **tính nhất quán**.
2. Xây dựng bảng chính sách STOP, SKIP, QUARANTINE theo từng loại lỗi, độ nghiêm trọng và yêu cầu nghiệp vụ.
3. Biết khi nào cần **retry có giới hạn** thay vì dừng, bỏ qua hoặc cách ly ngay.
4. Định nghĩa bằng chứng cho việc bỏ qua/cách ly, ngân sách chất lượng dữ liệu và ngưỡng phải dừng toàn batch hoặc partition.
5. Thiết kế luồng quarantine/DLQ có thể phát lại, bảo vệ dữ liệu nhạy cảm và có liên kết tới source offset, schema/logic version.
6. Giải thích vì sao **ghi kết quả, ghi quarantine/skip marker và xác nhận tiến độ nguồn** phải được phối hợp để không mất/nhân đôi event.
7. Viết ví dụ Java 17 với các loại kết quả có kiểu rõ ràng, quy tắc quyết định và tổng hợp không âm thầm nuốt exception.
8. Áp dụng hợp đồng ở batch, streaming, cửa sổ event time và hệ nhiều worker; đo, kiểm thử crash/replay và đối soát số liệu.

## 2. Ba hành động cuối cùng không tương đương nhau

| Hành động | Ý nghĩa | Điều kiện tiên quyết | Tác động tới tiến độ |
|---|---|---|---|
| **STOP / FAIL** | Không tiếp tục trong phạm vi bị ảnh hưởng; báo lỗi để can thiệp/khôi phục | Tiếp tục có nguy cơ sai số liệu, mất dữ liệu hoặc không thể phân loại an toàn | **Không** đánh dấu phần chưa xử lý là thành công |
| **SKIP** | Cố ý không tạo một số hiệu lực đầu ra cho bản ghi đã được nhận diện | Hợp đồng **cho phép rõ** không xử lý; có lý do và bằng chứng | Có thể tiến nguồn **sau khi** quyết định skip được ghi nhận an toàn theo hợp đồng |
| **QUARANTINE** | Tách bản ghi khỏi đường chính, lưu dữ liệu/bằng chứng để điều tra, sửa hoặc replay | Bản ghi lỗi có thể cô lập, nơi cách ly còn khả dụng và chính sách cho phép đường chính tiếp tục | Chỉ tiến nguồn sau khi cách ly đã **được ghi bền vững** và đối soát được |

**RETRY** là một chiến lược phục hồi **trước quyết định cuối**, không phải một trong ba kết quả xử lý dữ liệu. Retry hợp lý khi có khả năng lỗi tự hết, ví dụ timeout, 429/503 có thời hạn hoặc deadlock có thể chạy lại transaction. Sau khi hết retry budget, lỗi có thể phải **STOP** thay vì QUARANTINE.

### Ví dụ cùng pipeline

```text
Input v1 | H-01 | HEARTBEAT            --> SKIP theo hợp đồng
Input v1 | E-02 | SALE, thiếu eventId  --> QUARANTINE
Input v2 | E-03 | SALE                 --> STOP: schema chưa hỗ trợ
DB timeout khi ghi E-04                  --> RETRY có giới hạn; hết budget thì STOP
```

Việc cho phép heartbeat được skip **không** đồng nghĩa cho phép một giao dịch bị parse lỗi cũng được skip. Hai loại record có mức rủi ro khác nhau.

## 3. “Theo hợp đồng” nghĩa là phải viết gì?

Một hợp đồng xử lý lỗi nên chứa ít nhất:

| Trường hợp đồng | Ví dụ | Ý nghĩa |
|---|---|---|
| `sourceName` / `sourceVersion` | `sales-events / snapshot-42` | Nguồn đang được xử lý |
| `schemaVersion` | `v1` | Những cấu trúc dữ liệu được hỗ trợ |
| `logicVersion` | `sales-pipeline-v3` | Phiên bản quy tắc chuẩn hóa/tổng hợp |
| `recordType` | `SALE/CORRECTION/HEARTBEAT` | Loại event và tác động cho phép |
| `businessKey` / `eventId` | `order-73 / E-204` | Khóa nghiệp vụ và danh tính sự kiện |
| `validationRules` | ID bắt buộc, amount hợp lệ, currency đúng | Những invariant cần giữ |
| `errorCode -> action` | `UNKNOWN_SCHEMA -> STOP` | Quy tắc quyết định tường minh |
| `qualityBudget` | Không quá 20 event bị cách ly trong một batch 10.000 event | Ngưỡng chất lượng và phạm vi đo |
| `retryPolicy` | 3 lần, exponential backoff và jitter | Lỗi tạm thời xử lý thế nào |
| `quarantineDestination` | Transactional table hoặc DLQ | Lưu gì, commit thế nào, retention |
| `progressPolicy` | Chỉ commit source offset sau effect/quarantine/skip marker | Tránh mất event khi crash |
| `replayPolicy` | Quarantine giữ original source ID/version | Đưa dữ liệu quay lại đường chính an toàn |
| `owner` / `SLA` | Nhóm vận hành dữ liệu; phản hồi trong 1 giờ | Ai chịu trách nhiệm khi lỗi |

Không chỉ lưu một bảng cấu hình có tên action; cần diễn đạt **tại sao** hành động được phép. Ví dụ với dữ liệu doanh thu tài chính, tổng tiền bị thiếu không thể coi là “đúng” chỉ vì error budget 0,5% đã được cấu hình. Error budget là **cơ chế quản trị rủi ro đã được chấp thuận**, không phải quyền xóa bất kỳ dòng nào để đạt throughput.

### Một contract mẫu

```yaml
contractVersion: sales-errors-v1
inputSchema: v1
logicVersion: sales-aggregate-v3
currencyPolicy: USD_ONLY
rules:
  HEARTBEAT: SKIP
  MISSING_EVENT_ID: QUARANTINE
  INVALID_AMOUNT_FORMAT: QUARANTINE
  UNSUPPORTED_CURRENCY: QUARANTINE
  UNKNOWN_SCHEMA: STOP
  UNKNOWN_EVENT_TYPE: STOP
  DUPLICATE_IDENTICAL_EVENT: SKIP
  DUPLICATE_CONFLICT: STOP
  AGGREGATE_OVERFLOW: STOP
  SINK_UNAVAILABLE: RETRY_THEN_STOP
quarantine:
  maxRecordsPerBatch: 2
  requireDurableWrite: true
progress:
  advanceOnlyAfterDurableDecision: true
```

Đây là **YAML minh họa hợp đồng nghiệp vụ**, không phải một cấu hình được thư viện Java/Jackson/Kafka tự nhận biết. Hệ thống thật cần parser, kiểm thử version và cơ chế áp dụng chính sách tương ứng. Khi thay đổi contract version, cần lưu version vào marker và các kết quả để có thể tái lập.

## 4. Phân loại lỗi theo nguyên nhân và mức an toàn

| Loại lỗi | Ví dụ | Quyết định thường phù hợp | Điểm cần chú ý |
|---|---|---|---|
| **Control event hợp lệ** | Heartbeat, marker kiểm tra sức khỏe | SKIP | Hợp đồng loại record cho phép skip rõ ràng |
| **Bản ghi trùng hoàn toàn** | Cùng event ID và nội dung đã commit | SKIP duplicate effect | Phải kiểm chứng marker và phạm vi ID |
| **Lỗi dữ liệu cô lập** | Thiếu trường bắt buộc, ngày không parse được | QUARANTINE | Không gây side effect trước khi cách ly |
| **Lỗi giá trị nghiệp vụ cô lập** | Currency không hỗ trợ, mã sản phẩm chưa nhận diện | QUARANTINE hoặc STOP | Phụ thuộc trọng yếu của báo cáo |
| **Schema version chưa hỗ trợ** | Producer phát `v2`, consumer chỉ hiểu `v1` | STOP | Có thể ảnh hưởng hàng loạt record; không đoán cách parse |
| **Không thể bảo đảm tính duy nhất** | Cùng eventId nhưng payload khác | STOP hoặc cách ly có kiểm soát toàn phạm vi | Có thể là bug/revision chưa hỗ trợ |
| **Tràn số tổng hợp** | `SUM(long)` overflow | STOP | Không được tiếp tục với tổng wrap âm |
| **Sink timeout / kết nối lỗi** | Database unavailable | RETRY, sau đó STOP | Không biến mọi record thành “bad input” |
| **429/rate limit** | API vượt QPS | RETRY theo quota; backpressure | Retry vô hạn tạo bão request |
| **Lỗi lập trình** | NPE do code giả định sai, comparator sai | STOP | Không nuốt exception để ghi dữ liệu thiếu |
| **Dữ liệu đến rất muộn** | Event thuộc cửa sổ đã FINAL | SIDE OUTPUT/QUARANTINE hoặc policy khác | Watermark/retention/business correction |
| **Sai checksum/checkpoint** | Output hoặc state không khớp snapshot | STOP/restore checkpoint hợp lệ | Không tự đánh dấu thành công |

**Không có ánh xạ hành động duy nhất áp dụng cho mọi doanh nghiệp.** Cùng lỗi “thiếu địa chỉ IP” có thể SKIP ở một thống kê không dùng IP, QUARANTINE ở bài toán chống gian lận hoặc STOP nếu hợp đồng yêu cầu IP cho mọi event. Quyết định phải phản ánh **ý nghĩa dữ liệu và hậu quả của thiếu/nhân đôi**.

## 5. Sơ đồ quyết định: lỗi hay chỉ là trạng thái cần chờ?

```mermaid
flowchart TD
    A[Nhận record hoặc lỗi xử lý] --> B{Có thay đổi/không hỗ trợ schema, logic, snapshot?}
    B -->|Có, không chứng minh được an toàn| S[STOP phạm vi ảnh hưởng]
    B -->|Không| C{Lỗi tạm thời có thể phục hồi?}
    C -->|Có| R[Retry có giới hạn + backoff/backpressure]
    R --> D{Thành công?}
    D -->|Có| E[Commit kết quả đúng hợp đồng]
    D -->|Không, hết budget| S
    C -->|Không| F{Event được phép không tạo effect?}
    F -->|Có, hợp đồng rõ| K[SKIP + audit/marker]
    F -->|Không| G{Lỗi cô lập và quarantine còn khả dụng?}
    G -->|Không| S
    G -->|Có| H{Quality budget vẫn cho phép?}
    H -->|Không| S
    H -->|Có| Q[QUARANTINE bền vững + reason]
    K --> I[Commit tiến độ an toàn]
    Q --> I
    E --> I
```

Quy trình trên là **thứ tự ưu tiên kiểm tra**, không phải một bộ luật có thể thay thế nghiệp vụ. Trong thực tế, không phải chỉ vì một record thiếu trường là không có nguy cơ hệ thống; nếu cùng lỗi xuất hiện ở 50% dữ liệu do rollout parser sai, bộ điều khiển chất lượng phải dừng thay vì cách ly hàng loạt và báo cáo vẫn “thành công”.

### Stop ở phạm vi nào?

“Dừng” không nhất thiết là kill toàn cluster. Có thể:

- Dừng **một record** và trả lỗi để upstream quyết định (API synchronous).
- Dừng **một partition/shard** vì không thể tiến offset an toàn.
- Dừng **một batch/work unit** và rollback output của unit ấy.
- Dừng **toàn job** vì schema/version chung không hợp lệ.
- Dừng **publish báo cáo** dù các work unit khác vẫn có thể xử lý để staging.

Phải chỉ rõ phạm vi; nếu chỉ dừng một worker nhưng coordinator lại cho rằng toàn batch đã commit, lỗi vẫn làm hỏng kết quả cuối.

## 6. Khi nào phải STOP?

STOP là lựa chọn **bảo vệ tính toàn vẹn** khi tiếp tục có thể tạo kết quả không thể tin cậy hoặc vi phạm hợp đồng.

Những tình huống tiêu biểu:

1. **Không đọc được schema/logic version** và không biết phải giải mã event theo quy tắc nào.
2. **Trùng ID nhưng dữ liệu mâu thuẫn** khi source không có cơ chế revision được khai báo.
3. **Overflow hoặc lỗi thuật toán** trong phép SUM/COUNT, hash join, sort, dedup hoặc conversion, khiến output không còn đáng tin.
4. **Không thể ghi quarantine** nhưng policy yêu cầu giữ mọi bản ghi không hợp lệ để điều tra.
5. **Không chắc transaction đã commit hay chưa** và không có cách idempotent/tra cứu theo ID; không được retry cộng delta mù.
6. **Số lỗi vượt ngưỡng chất lượng** trong phạm vi đánh giá được cấu hình.
7. **Nguồn bị thay đổi không có snapshot/version** khiến replay một unit có thể đọc dữ liệu khác.
8. **Mất state/checkpoint cần thiết** cho dedup, join hoặc cửa sổ; không được tiếp tục từ offset mới với state rỗng.
9. **Quy tắc pháp lý/nghiệp vụ yêu cầu tuyệt đối**: ví dụ không được thiếu giao dịch đã xác nhận hoặc không được tính tiền đa currency chưa quy đổi.

### Fail fast nhưng không làm mất bằng chứng

Khi gặp lỗi nghiêm trọng, nên dừng **trước khi ghi side effect mới**, nhưng vẫn lưu bằng chứng phù hợp: contract version, source partition/offset, input fingerprint, error code, stack trace đã loại dữ liệu nhạy cảm, attempt ID và checkpoint hiện hành.

Không nên log toàn bộ số thẻ/PII/token chỉ để “dễ debug”. Audit cần đủ để tìm và đọc lại nguồn có kiểm soát. STOP cũng không có nghĩa xóa staging data hay tự commit offset để bỏ qua record gây lỗi.

### STOP và retry có quan hệ gì?

Với lỗi cấu hình hoặc schema chưa hỗ trợ, retry cùng dữ liệu/cùng binary thường **không thay đổi kết quả**; nên STOP sớm, chờ triển khai parser hoặc sửa contract.

Với lỗi tạm thời như network timeout, có thể retry trước. Nhưng khi hết deadline/retry budget, cũng phải STOP hoặc chuyển sang cơ chế lưu bền vững đã định nghĩa; không được tự cách ly mọi event chỉ vì database quá tải.

## 7. Khi nào được SKIP?

SKIP là hành vi **cố ý không tạo hiệu lực**, không phải từ đồng nghĩa với “bắt exception rồi làm tiếp”.

Trường hợp có thể skip:

- **Control event không mang dữ liệu nghiệp vụ**, chẳng hạn heartbeat/keepalive đã được schema định nghĩa.
- **Duplicate đã commit** có cùng định danh và nội dung theo hợp đồng; không tạo effect lần hai.
- **Dữ liệu nằm ngoài phạm vi được tuyên bố** của phép lọc: ví dụ báo cáo chỉ tính `eventType=SALE` và tất cả loại khác được route theo hợp đồng.
- **Telemetry best effort** mà hợp đồng cho phép sampling/drop một số event và đã có thống kê sai số.

SKIP cần trả lời:

1. **Lý do cụ thể:** `CONTROL_RECORD`, `DUPLICATE_COMMITTED`, `OUT_OF_SCOPE`, không chỉ `UNKNOWN`.
2. **Bằng chứng:** offset/ID/logic version, kết quả kiểm tra dedup hoặc filter.
3. **Tác động dữ liệu:** event có làm thay đổi count/tổng hay không, có vào denominator QA không?
4. **Progress:** quyết định skip đã được ghi nhận đủ để source có thể được ack mà không mất event cần xử lý.
5. **Khả năng audit:** có thể đối soát số bản ghi accepted/filtered/skipped với số nguồn.

### “Skip bản ghi lỗi” là chính sách nguy hiểm

Ví dụ thiếu `amountCents` nhưng code âm thầm coi là 0:

```java
// SAI nếu hợp đồng không cho mặc định amount = 0:
long cents;
try {
    cents = Long.parseLong(rawAmount);
} catch (NumberFormatException ex) {
    cents = 0L; // biến lỗi thành giao dịch 0 đồng
}
```

Báo cáo có vẻ hoàn chỉnh vì số record không đổi, nhưng tổng tiền thiếu. Nếu trường bắt buộc sai, phải QUARANTINE hoặc STOP theo contract, không “sửa chữa” bằng giá trị đoán.

### Duplicate không đồng nghĩa business key trùng

`orderId=O-7` có thể xuất hiện trong `OrderCreated` và `OrderCorrected` với revision khác nhau; nếu dedup chỉ theo `orderId`, bạn có thể bỏ mất correction hợp lệ. Nên phân biệt:

- `eventId`: danh tính một event bất biến.
- `businessKey`: đối tượng nghiệp vụ liên quan.
- `sourceOffset`: vị trí trong partition nguồn.
- `revision`: thứ tự thay đổi của một đối tượng.
- `outputKey`: danh tính một cặp join hoặc cửa sổ tổng hợp.

Chỉ skip duplicate nếu **khóa, phạm vi retention và nội dung** phù hợp với hợp đồng.

## 8. Khi nào QUARANTINE?

QUARANTINE là cách giữ bản ghi không đủ điều kiện đi qua đường chính **mà không làm mất khả năng xử lý lại**.

Thường phù hợp khi:

- Bản ghi đơn lẻ thiếu ID hoặc thiếu field bắt buộc nhưng có thể nhận diện nguồn bằng partition/offset.
- Timestamp không parse được hoặc vượt miền hợp lệ.
- Currency/code sản phẩm chưa được mapping, và hợp đồng cho phép báo cáo tạm thời thiếu những record này với báo cáo chất lượng đi kèm.
- Payload không theo schema hỗ trợ nhưng có thể cách ly **theo version đã định nghĩa**, nếu đây là lỗi riêng lẻ và không phải sự thay đổi schema diện rộng.
- Event rất muộn sau watermark final cần một quy trình correction/backfill khác đường streaming chính.

### Quarantine không phải bãi rác

Một bản ghi cách ly tối thiểu nên gắn với:

| Trường | Vì sao cần |
|---|---|
| `quarantineId` | Idempotency khi cùng record bị gửi lại |
| `sourceName` / `partition` / `offset` | Tìm lại đúng record nguồn |
| `sourceSnapshotVersion` | Đảm bảo nguồn có thể được tái lập |
| `eventId` (nếu parse được) | Liên kết record nghiệp vụ |
| `errorCode` / `fieldPath` | Biết lỗi gì và ở trường nào |
| `contractVersion` / `logicVersion` | Biết quy tắc đã áp dụng |
| `payloadRef` hoặc bản raw được bảo vệ | Có đủ dữ liệu để sửa/replay |
| `payloadHash` | Phát hiện nội dung thay đổi ngoài hợp đồng |
| `firstSeenAt` / `attempt` | Theo dõi thời gian tồn đọng |
| `status` | OPEN, TRIAGED, FIXED, REPLAYED, CLOSED |
| `owner` / `resolutionReason` | Trách nhiệm và bằng chứng đóng |

Nếu dữ liệu có thông tin nhạy cảm, chỉ lưu payload trong kho được phân quyền/mã hóa với retention phù hợp; trong log/metric chỉ nên dùng ID/hash/trích yếu an toàn.

### Cách ly xong rồi sao?

Một quy trình khép kín:

```text
QUARANTINE (durable)
   -> phân loại nguyên nhân
   -> sửa nguồn hoặc cập nhật mapping/schema
   -> phát lại bằng cùng event identity hoặc revision mới theo hợp đồng
   -> kiểm tra idempotency ở sink
   -> đối soát kết quả + version
   -> đóng quarantine với bằng chứng
```

**Ghi vào DLQ không có nghĩa dữ liệu đã được xử lý thành công.** Hệ thống chỉ có thể tuyên bố “đường chính đã xử lý hết các record *được chấp nhận*” trong phạm vi chính sách; phải báo rõ còn bao nhiêu giá trị nghiệp vụ bị cách ly và chưa đưa vào báo cáo.

## 9. RETRY: lỗi tạm thời không phải dữ liệu xấu

Lỗi có thể phục hồi:

- Kết nối tới database bị reset; query time out.
- API trả `429 Too Many Requests` hoặc `503 Service Unavailable`.
- Deadlock/serialization conflict trong transaction có thể retry **toàn transaction** an toàn.
- Object storage trả lỗi tạm thời.
- Checkpoint upload bị gián đoạn và có cơ chế khôi phục.

Một chính sách retry có giới hạn gồm:

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| `maxAttempts` | 3 lần | Tránh vòng lặp vô hạn |
| `perAttemptTimeout` | 2 giây | Không chờ một thao tác không hồi đáp |
| `overallDeadline` | 10 giây | Chặn tổng thời gian retry |
| `backoff` | 200 ms → 400 ms → 800 ms | Giảm tải khi lỗi |
| `jitter` | Thêm ngẫu nhiên trong khoảng | Tránh mọi worker retry cùng lúc |
| `retryableCodes` | 429/503/timeout | Không retry lỗi schema vĩnh viễn |
| `idempotencyKey` | `source+partition+offset+version` | Ngăn side effect trùng khi response mất |
| `fallback` | STOP hoặc route durable backlog | Rõ hành động sau khi hết budget |

Các con số chỉ minh họa; phải tính quota của hệ đích và thời gian xử lý/SLAs thực tế. Khi bên ngoài trả `Retry-After`, cần xét và tôn trọng theo hợp đồng.

### Timeout sau ghi là trường hợp đặc biệt

Một HTTP/DB request có thể **đã commit ở server** nhưng client không nhận response. Retry một phép `UPDATE total = total + amount` không có idempotency sẽ đếm trùng. Trước khi retry, cần:

- Dùng idempotency key bền vững được server hỗ trợ;
- Hoặc tra trạng thái giao dịch theo request ID;
- Hoặc ghi delta qua transaction/unique event ID;
- Hoặc dừng và đối soát nếu đích không cho biết effect đã xảy ra.

**Retry-safe** là đặc tính của toàn thao tác và giao thức commit, không phải tính chất do đặt ba dòng `try/catch` mà có.

## 10. Ngân sách chất lượng dữ liệu: bao nhiêu lỗi thì phải dừng?

Nếu hợp đồng cho phép cách ly một số bản ghi, cần đặt **quality gate** để pipeline không chạy tiếp khi lỗi trở thành sự cố hệ thống.

Các cách định nghĩa:

- Số lỗi tuyệt đối: không quá 2 record bị cách ly trong một work unit.
- Tỷ lệ: không quá 0,1% record của batch bị cách ly.
- Theo loại lỗi: `UNKNOWN_SCHEMA = 0 tolerance`; `MISSING_OPTIONAL_FIELD` có ngưỡng riêng.
- Theo thời gian: không quá 5 event lỗi/phút trong cửa sổ đo ổn định.
- Theo khóa/tenant: không một khách hàng hoặc nguồn con nào vượt ngưỡng nghiêm trọng.
- Theo giá trị nghiệp vụ: tổng số tiền **có thể bị ảnh hưởng** bởi record cách ly, không chỉ số record.

### Mẫu số và ngưỡng khởi động

Giả sử 2 record lỗi trong 10 record đầu: tỷ lệ 20%. Sau khi xử lý đủ 100.000 record, vẫn hai lỗi: 0,002%. Nếu policy chỉ dựa trên tỷ lệ tức thời, pipeline có thể dừng quá sớm hoặc bỏ qua một đợt lỗi ngắn đáng chú ý.

Hãy quy định:

1. **Phạm vi đo:** per batch, per partition, per source, sliding event-time hay processing-time window.
2. **Mẫu số:** tất cả source record, record parse được, hay record thuộc nghiệp vụ? Heartbeat có nằm trong mẫu số không?
3. **Minimum sample size:** ví dụ chỉ đánh giá tỷ lệ khi đã nhận ít nhất 1.000 record, nhưng giới hạn tuyệt đối/critical error vẫn có hiệu lực ngay.
4. **Hành động khi vượt:** dừng publish, dừng input partition, hay dừng toàn job.
5. **Cách đếm retry:** cùng event lỗi bị phát lại ba lần phải đếm **một record lỗi** hay ba attempt? Thông thường metric cần cả hai, quality budget nên thống nhất theo record identity.

**Không điều chỉnh quality budget để “làm xanh dashboard”.** Nếu thiếu doanh thu do dữ liệu bị cách ly, báo cáo phải được đánh dấu **INCOMPLETE/PROVISIONAL** hoặc chặn publish khi hợp đồng yêu cầu đầy đủ.

### Quy tắc kết hợp

Ví dụ:

```text
STOP ngay nếu UNKNOWN_SCHEMA hoặc DUPLICATE_CONFLICT.

QUARANTINE tối đa 2 bản ghi lỗi định dạng trong một unit.
Đến lỗi thứ 3: STOP unit, không tự mark lỗi thứ 3 là đã xử lý.

SKIP HEARTBEAT được loại khỏi mẫu số dữ liệu bán hàng.

Chỉ publish doanh thu FINAL nếu:
  - mọi unit bắt buộc đã commit;
  - số quarantine còn OPEN nằm trong hợp đồng báo cáo;
  - đối soát source/accepted/skipped/quarantined thành công.
```

Ngưỡng phải được gắn version, lưu vào audit và áp dụng nhất quán qua retry/restart.

## 11. Phân biệt “bỏ qua khỏi tổng hợp” và “không được mất”

Với pipeline tài chính, một bản ghi bị quarantine **không được đóng góp vào tổng tạm thời**; nhưng dữ liệu vẫn phải được giữ để có thể sửa và hạch toán sau. Nếu báo cáo được phép công bố khi còn quarantine, phải ghi rõ:

```text
reportStatus = PROVISIONAL
acceptedSales = 9998
quarantinedSales = 2
currency = USD
logicVersion = sales-v3
```

Không được cộng lượng tiền **không parse được** thành 0 rồi tuyên bố tổng là chính xác. Nếu nguồn có thể cho tổng kiểm chứng riêng (control totals), hãy đối soát:

```text
sourceRecords
  = appliedRecords + filtered/skippedRecords
    + quarantinedRecords + recordsNotYetCommitted
```

Đẳng thức trên cần xác định cách tính **unique record identity** để replay không tăng `sourceRecords` nhiều lần. Với lỗi STOP, record gây lỗi vẫn nằm trong `recordsNotYetCommitted` hoặc một trạng thái fail được giữ để retry, chứ không được tự tính là processed.

## 12. Atomicity: không được ACK trước khi quarantine có hiệu lực bền vững

Sơ đồ sai thường gặp:

```text
1. Đọc event E-9 từ broker.
2. Gửi E-9 đến DLQ bằng API bất đồng bộ.
3. ACK offset ngay.
4. Tiến trình chết trước khi DLQ thực sự ghi E-9.

=> Nguồn đã tiến, DLQ không có E-9.
=> E-9 bị mất.
```

**Một lời gọi gửi asynchronous trả về Future chưa phải bằng chứng bản ghi đã commit.** Cần đợi xác nhận bền vững và phối hợp với tiến độ nguồn, hoặc dùng giao thức transactional phù hợp.

### 12.1. Ba loại quyết định đều cần commit semantics

| Quyết định | Điều cần bền vững trước khi tiến nguồn |
|---|---|
| APPLY | Output và state/marker đã commit theo hợp đồng |
| SKIP | Quyết định skip có thể audit/dedup và không bỏ một effect bắt buộc |
| QUARANTINE | Bản ghi/bằng chứng cách ly đã được commit tại kho đích |
| STOP | **Không** tiến qua record chưa xử lý; giữ thông tin để khôi phục |

Nếu có một **database transactional** lưu progress, aggregate và quarantine, có thể ghi chúng **trong cùng transaction**. Nếu nguồn broker và DLQ là các topic Kafka, có thể dùng transaction broker cho output/offset trong phạm vi nó hỗ trợ và với cấu hình consumer phù hợp. Nếu DLQ là một SaaS API không transaction chung với nguồn, cần **outbox/inbox, idempotency hoặc checkpoint/commit protocol** để giải quyết khoảng bất định.

### 12.2. Gợi ý schema SQL cho quarantine

```sql
-- Ví dụ PostgreSQL; quarantineId phải ổn định qua retry.
CREATE TABLE quarantined_events (
    quarantine_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    source_partition TEXT NOT NULL,
    source_offset BIGINT NOT NULL,
    source_version TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    error_code TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    protected_payload_ref TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE UNIQUE INDEX quarantined_source_identity
ON quarantined_events (
    source_name, source_partition, source_offset, source_version
);
```

Nếu số thứ tự nguồn có thể bị tái sử dụng ở các snapshot, `source_version` phải phân biệt những snapshot khác nhau. Nếu nguồn có record theo ID khác hoặc offset bị thay đổi theo connector, cần thiết kế identity theo giao thức thực; đừng áp duy nhất một khóa mặc định cho mọi hệ.

### 12.3. Ghi cùng transaction

```text
BEGIN
  - Đọc progress của source partition và khóa để tránh race.
  - Tính quyết định xử lý theo contract version.
  - Nếu APPLY: ghi output/idempotency marker.
  - Nếu QUARANTINE: upsert record cách ly theo source identity.
  - Nếu SKIP: ghi marker/audit cần thiết.
  - Chỉ khi toàn bộ thành công: cập nhật next source position.
COMMIT
```

Khi rollback, cả output/quarantine/progress đều không được công bố. Khi commit nhưng ACK nguồn bị mất, lần replay nhận thấy marker/progress đã tồn tại và không tạo effect trùng. Đây là một **thiết kế cụ thể** cho các tài nguyên cùng transaction, không tự tạo atomicity với mọi hệ ngoài database.

## 13. Java 17: quyết định có kiểu, không nuốt lỗi và không bỏ record âm thầm

Ví dụ này mô phỏng **một partition batch hữu hạn trong một JVM**, dữ liệu đầu vào được biểu diễn bằng chuỗi phân cách ký tự `|`:

```text
schemaVersion|eventId|kind|category|currency|amountCents
```

Contract minh họa:

- Hỗ trợ `v1`; không hỗ trợ `v2` thì STOP để kiểm tra contract.
- `HEARTBEAT` hợp lệ, không có đóng góp tiền: SKIP.
- `SALE`: amount phải không âm; `CORRECTION` có thể âm, vẫn tính trong tổng nếu hợp lệ.
- Chỉ hỗ trợ `USD`; currency khác được QUARANTINE theo ví dụ (có thể thay STOP trong nghiệp vụ thật).
- Thiếu ID, sai số tiền hoặc định dạng: QUARANTINE nếu chưa vượt **2 record cách ly/unit**.
- Event ID đã áp với nội dung cùng dạng chuẩn hóa: SKIP duplicate; cùng ID nhưng nội dung khác: STOP.
- Bất kỳ lỗi overflow khi cộng tổng: STOP.
- Tiến độ offset trong ví dụ **liền nhau từ 0** cho cùng partition; STOP không làm tiến con trỏ qua record lỗi.

Đây là mô hình **quyết định và state trong RAM** để giải thích thuật toán. Nó **không tự cung cấp durable quarantine, transaction hay exactly-once**. Production cần kết hợp với giao thức ở mục 12.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class ErrorDecisionContractDemo {
    enum Action {
        APPLIED, SKIPPED, QUARANTINED, STOPPED
    }

    enum Reason {
        NONE,
        CONTROL_RECORD,
        DUPLICATE_EVENT,
        REPLAY_OFFSET,
        BAD_FORMAT,
        MISSING_FIELD,
        INVALID_AMOUNT,
        NEGATIVE_SALE,
        UNSUPPORTED_CURRENCY,
        UNKNOWN_SCHEMA,
        UNKNOWN_KIND,
        DUPLICATE_CONFLICT,
        OFFSET_GAP,
        NUMERIC_OVERFLOW,
        QUALITY_BUDGET_EXCEEDED
    }

    record SourceRow(String partition, long offset, String payload) {}
    record Event(
            String eventId,
            String kind,
            String category,
            String currency,
            long amountCents
    ) {}
    record Stats(long count, long amountCents) {}
    record Decision(Action action, Reason reason, String note) {}
    record Quarantine(
            String partition, long offset, String payload,
            Reason reason, String contractVersion
    ) {}
    record Parsed(Event event, Decision decision) {}

    static final class Processor {
        private static final String CONTRACT_VERSION = "sales-errors-v1";
        private static final int MAX_QUARANTINED = 2;

        private final Map<String, Long> nextOffset = new HashMap<>();
        private final Map<String, Event> acceptedById = new HashMap<>();
        private final Map<String, Stats> totals = new TreeMap<>();
        private final List<Quarantine> quarantine = new ArrayList<>();

        private int applied;
        private int skipped;
        private int stopped;

        static Decision decision(Action action, Reason reason,
                                 String note) {
            return new Decision(action, reason, note);
        }

        static Parsed classify(String payload) {
            if (payload == null) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.BAD_FORMAT,
                        "Payload rỗng/null"));
            }

            String[] fields = payload.split("\\|", -1);
            if (fields.length != 6) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.BAD_FORMAT,
                        "Cần đúng 6 cột"));
            }
            if (!"v1".equals(fields[0])) {
                return new Parsed(null, decision(
                        Action.STOPPED, Reason.UNKNOWN_SCHEMA,
                        "Schema version chưa được hỗ trợ"));
            }

            String id = fields[1].trim();
            String kind = fields[2].trim()
                    .toUpperCase(Locale.ROOT);
            String category = fields[3].trim()
                    .toUpperCase(Locale.ROOT);
            String currency = fields[4].trim()
                    .toUpperCase(Locale.ROOT);

            if (id.isBlank()) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.MISSING_FIELD,
                        "Thiếu eventId"));
            }

            if (!kind.equals("SALE") && !kind.equals("CORRECTION")
                    && !kind.equals("HEARTBEAT")) {
                return new Parsed(null, decision(
                        Action.STOPPED, Reason.UNKNOWN_KIND,
                        "Event kind chưa được định nghĩa"));
            }

            long amount;
            try {
                amount = Long.parseLong(fields[5].trim());
            } catch (NumberFormatException ex) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.INVALID_AMOUNT,
                        "Amount không phải long hợp lệ"));
            }

            if (kind.equals("HEARTBEAT")) {
                if (amount != 0L) {
                    return new Parsed(null, decision(
                            Action.STOPPED, Reason.UNKNOWN_KIND,
                            "HEARTBEAT không được mang amount"));
                }
                return new Parsed(null, decision(
                        Action.SKIPPED, Reason.CONTROL_RECORD,
                        "Heartbeat không đóng góp vào doanh thu"));
            }

            if (category.isBlank()) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.MISSING_FIELD,
                        "Thiếu category"));
            }
            if (!currency.equals("USD")) {
                return new Parsed(null, decision(
                        Action.QUARANTINED,
                        Reason.UNSUPPORTED_CURRENCY,
                        "Currency chưa có chính sách xử lý"));
            }
            if (kind.equals("SALE") && amount < 0L) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.NEGATIVE_SALE,
                        "SALE không cho phép amount âm"));
            }

            return new Parsed(
                    new Event(id, kind, category, currency, amount),
                    decision(Action.APPLIED, Reason.NONE, "Hợp lệ"));
        }

        private Decision stop(Reason reason, String note) {
            stopped++;
            return decision(Action.STOPPED, reason, note);
        }

        private void advance(SourceRow raw) {
            nextOffset.put(raw.partition(),
                    Math.addExact(raw.offset(), 1L));
        }

        Decision handle(SourceRow raw) {
            Objects.requireNonNull(raw);
            if (raw.partition() == null
                    || raw.partition().isBlank()
                    || raw.offset() < 0L
                    || raw.offset() == Long.MAX_VALUE) {
                return stop(Reason.BAD_FORMAT,
                        "Source identity không hợp lệ");
            }

            long expected = nextOffset.getOrDefault(
                    raw.partition(), 0L);
            if (raw.offset() < expected) {
                // Demo giả định source snapshot bất biến.
                // Production phải xác minh nguồn/offset/version,
                // không chỉ so sánh số offset nhỏ hơn.
                skipped++;
                return decision(Action.SKIPPED,
                        Reason.REPLAY_OFFSET,
                        "Offset đã được xử lý trong demo");
            }
            if (raw.offset() > expected) {
                return stop(Reason.OFFSET_GAP,
                        "Không được nhảy qua offset chưa xử lý");
            }

            Parsed classified = classify(raw.payload());
            Decision result = classified.decision();
            if (result.action() == Action.STOPPED) {
                return stop(result.reason(), result.note());
            }
            if (result.action() == Action.SKIPPED) {
                skipped++;
                advance(raw);
                return result;
            }
            if (result.action() == Action.QUARANTINED) {
                if (quarantine.size() >= MAX_QUARANTINED) {
                    return stop(Reason.QUALITY_BUDGET_EXCEEDED,
                            "Vượt ngân sách quarantine của unit");
                }
                quarantine.add(new Quarantine(
                        raw.partition(), raw.offset(),
                        raw.payload(), result.reason(),
                        CONTRACT_VERSION));
                advance(raw);
                return result;
            }

            Event event = classified.event();
            Event old = acceptedById.get(event.eventId());
            if (old != null) {
                if (!old.equals(event)) {
                    return stop(Reason.DUPLICATE_CONFLICT,
                            "Cùng eventId nhưng nội dung khác");
                }
                skipped++;
                advance(raw);
                return decision(Action.SKIPPED,
                        Reason.DUPLICATE_EVENT,
                        "Đã áp cùng eventId/content");
            }

            String groupKey =
                    event.currency() + "/" + event.category();
            Stats current = totals.getOrDefault(
                    groupKey, new Stats(0L, 0L));
            final Stats updated;
            try {
                updated = new Stats(
                        Math.addExact(current.count(), 1L),
                        Math.addExact(
                                current.amountCents(),
                                event.amountCents()));
            } catch (ArithmeticException ex) {
                return stop(Reason.NUMERIC_OVERFLOW,
                        "Aggregate không thể biểu diễn bằng long");
            }

            // Một thread, không có external side effect.
            totals.put(groupKey, updated);
            acceptedById.put(event.eventId(), event);
            applied++;
            advance(raw);
            return result;
        }

        int appliedCount() { return applied; }
        int skippedCount() { return skipped; }
        int quarantinedCount() { return quarantine.size(); }
        int stoppedCount() { return stopped; }
        Map<String, Stats> totals() { return Map.copyOf(totals); }
        List<Quarantine> quarantine() {
            return List.copyOf(quarantine);
        }
        long nextOffset(String partition) {
            return nextOffset.getOrDefault(partition, 0L);
        }
    }

    public static void main(String[] args) {
        List<String> payloads = List.of(
                "v1|E-01|SALE|phone|USD|1200",
                "v1|H-01|HEARTBEAT|-|-|0",
                "v1|E-02|SALE|laptop|USD|2500",
                "v1|E-03|SALE|phone|USD|300",
                "v1|X-01|SALE|phone|EUR|99",
                "v1|E-03|SALE|phone|USD|300",
                "v1|E-04|CORRECTION|phone|USD|-100",
                "v2|E-05|SALE|book|USD|500",
                "v1|E-06|SALE|book|USD|600"
        );

        Processor processor = new Processor();
        for (int offset = 0; offset < payloads.size(); offset++) {
            Decision result = processor.handle(
                    new SourceRow("sales-0", offset,
                            payloads.get(offset)));
            System.out.println(offset + ": " + result.action()
                    + " / " + result.reason());
            if (result.action() == Action.STOPPED) {
                // Chưa xử lý offset dừng và những offset sau.
                break;
            }
        }

        System.out.println(
                "applied=" + processor.appliedCount());
        System.out.println(
                "skipped=" + processor.skippedCount());
        System.out.println(
                "quarantined=" + processor.quarantinedCount());
        System.out.println(
                "nextOffset=" + processor.nextOffset("sales-0"));
        System.out.println(
                "totals=" + new TreeMap<>(processor.totals()));
    }
}
```

Kết quả kỳ vọng:

```text
0: APPLIED / NONE
1: SKIPPED / CONTROL_RECORD
2: APPLIED / NONE
3: APPLIED / NONE
4: QUARANTINED / UNSUPPORTED_CURRENCY
5: SKIPPED / DUPLICATE_EVENT
6: APPLIED / NONE
7: STOPPED / UNKNOWN_SCHEMA
applied=4
skipped=2
quarantined=1
nextOffset=7
totals={USD/LAPTOP=Stats[count=1, amountCents=2500], USD/PHONE=Stats[count=3, amountCents=1400]}
```

Record ở offset `8` **không** được xử lý vì schema `v2` ở offset `7` buộc STOP. Con trỏ vẫn ở `nextOffset=7`, không bỏ qua record đang lỗi. Tổng minh họa của các event đã APPLY là `2500 + 1400 = 3900` cent; heartbeat và bản gửi lại E-03 không được cộng; sự kiện dùng EUR ở quarantine không bị tự động quy đổi hoặc coi là 0 USD.

### 13.1. Tại sao code trả kết quả có kiểu?

`Decision(Action, Reason, note)` cho caller biết **hành động** và **lý do**. Điều này tốt hơn `boolean success` vì:

- `SKIPPED` là hành động hợp lệ, không phải ngẫu nhiên “không có output”.
- `QUARANTINED` cần một giao dịch lưu bằng chứng, không thể được coi giống `APPLIED`.
- `STOPPED` phải ngăn commit tiến độ và báo lỗi lên coordinator.
- Các reason code ổn định giúp audit, quality metrics và phân loại cảnh báo.

Trong production có thể dùng `sealed interface` cho kết quả với payload chi tiết theo từng loại, hoặc các dạng `Result<T, Error>`; mục tiêu chính là **không để sai sót bị chôn trong `catch(Exception) {}`**.

### 13.2. Giới hạn minh họa cần nêu rõ

1. **Toàn bộ dữ liệu ở RAM**, không có transaction, DLQ bền vững hoặc consumer broker thật. Việc `nextOffset` tăng trong mã **không phải** một source commit an toàn sau crash.
2. Không hỗ trợ source offset có khoảng nhảy do cơ chế nguồn. Kafka thật có thể có gap trong offset được giao vì control records, compaction, read isolation...; adapter phải cung cấp hợp đồng prefix phù hợp, không copy quy tắc offset liền nhau máy móc.
3. `acceptedById` chỉ sống trong JVM. Sau restart, bản gửi lại có thể được cộng lại; production phải giữ dedup marker trong transaction/state checkpoint.
4. `quarantine` là `ArrayList` để demo. Trong streaming vô hạn, phải ghi side output bền vững, có quota/retention và không để raw payload nhạy cảm trong log.
5. Mã chỉ giới hạn **số quarantine tuyệt đối** trong unit, chưa có tỷ lệ, rolling window, per-type quota hoặc chất lượng theo số tiền.
6. Một đơn vị chỉ có một thread và chỉ xét một source partition; dùng nhiều worker phải khóa/fencing/atomic progress và identity theo source version.
7. String phân cách `|` chỉ để dễ xem; dữ liệu thực nên dùng serializer/schema được version và cơ chế escape/trường hợp chuỗi chứa ký tự phân cách.
8. Giá trị âm của `CORRECTION` được chấp nhận theo contract minh họa nhưng **chưa liên kết với bản SALE trước**. Nghiệp vụ có thể đòi correction ID, revision, quyền và quy tắc rút đóng góp đúng.
9. Không có retry transient trong code vì lỗi I/O của sink không được mô phỏng; chính sách retry phải được thực hiện ở tầng I/O/transaction với idempotency.
10. Khi STOP, các phép APPLY trước đó chỉ là state RAM trong cùng chương trình; production cần quyết định rollback **cả unit** hay commit prefix đã hoàn tất và có bằng chứng rõ.

## 14. Bất biến dữ liệu để chứng minh quyết định đúng

Giả sử mỗi record trong nguồn có một **identity duy nhất theo version**, và ta chỉ xét prefix đã commit.

```text
SourceRecordsInCommittedPrefix
   = AppliedRecords
   + ContractuallySkippedRecords
   + DurablyQuarantinedRecords
```

Đẳng thức chỉ đúng nếu các tập **không chồng lấn**, mọi record có đúng một trạng thái cuối và số liệu tính theo identity thay vì attempt. Khi có replay, số lượt `recordsReadFromBroker` có thể lớn hơn `sourceRecordsInCommittedPrefix`, không được lấy số lượt đọc làm mẫu số tự nhiên cho quality budget.

### Một số bất biến cần test

- **Không record nào vừa APPLY vừa QUARANTINE** trong cùng projection/logic version.
- **Không record đã STOP được đánh dấu completed** nếu chưa có quyết định sau xử lý/khôi phục.
- **SKIP có lý do và nằm trong danh mục cho phép**, không phát sinh từ exception không phân loại.
- **Mỗi event accepted có đúng một đóng góp** vào `SUM/COUNT` theo identity/revision tương ứng.
- **Quarantine có thể tra cứu lại** từ source partition/offset/snapshot và reason code.
- **Không có nguồn đã ACK nhưng không tìm thấy output/skip/quarantine marker** trong phạm vi transaction được cam kết.
- **Quality budget được tính trên unique record identity**, không tăng chỉ vì broker replay.
- **Báo cáo FINAL chỉ được publish** khi chất lượng/phạm vi dữ liệu đáp ứng hợp đồng; nếu còn thiếu phải thể hiện rõ.

Với `SUM/COUNT` trên input hợp lệ, dùng `Math.addExact` hoặc kiểu số phù hợp để không âm thầm overflow. Với `COUNT(DISTINCT)`, cần state dedup theo phạm vi; không cộng distinct của các partition có giao nhau.

## 15. Batch: dừng theo work unit, không phá cả dataset

Batch hữu hạn thường xử lý file hoặc partition dữ liệu:

```text
File A  -> parse -> normalize -> process -> committed result A
File B  -> parse -> BAD_FORMAT -> quarantine evidence
File C  -> unknown schema -> STOP work unit C
```

Để restart được:

1. Mỗi unit có ID, source fingerprint và logic/contract version.
2. Chỉ đánh dấu **COMMITTED** khi output và trạng thái xử lý lỗi đã bền vững.
3. Nếu unit cần **đầy đủ 100% record hợp lệ**, một quarantine có thể chặn publish dù worker khác đã tính xong.
4. Nếu contract cho phép báo cáo tạm, kết quả phải kèm số record/giá trị bị quarantine và trạng thái PROVISIONAL.
5. Một unit STOP không tự làm unit khác thành lỗi, nhưng global report không được tuyên bố FINAL nếu unit bắt buộc chưa commit.
6. Khi retry, không phát lại side effect của các unit đã commit; output staging/manifest phải có attempt ID và kiểm chứng checksum.

### 15.1. Commit partial batch hay rollback toàn batch?

Có hai hướng hợp lệ tùy thiết kế:

| Hướng | Hành vi | Khi nào phù hợp? |
|---|---|---|
| **Atomic work unit** | Toàn unit commit hoặc rollback, kể cả quarantine | Cần kết quả nhất quán và unit đủ nhỏ để retry |
| **Committed prefix** | Commit từng microbatch/record kèm tiến độ, dừng ở record lỗi | Nguồn tuần tự replay được và mỗi phần đã commit độc lập |

Nếu chọn committed prefix, progress phải trỏ đến **prefix liên tiếp đã hoàn tất**, không dùng offset lớn nhất mà một worker từng xử lý. Khi song song nhiều unit, lưu tập unit/partition đã commit, không suy rằng mọi ID nhỏ hơn `maxCommittedId` đều hoàn thành.

### 15.2. Quarantine sau khi chạy batch

Một batch cần tính tổng doanh thu ngày D có 10.000 record, trong đó ba record sai currency. Nếu contract chỉ cho phép tối đa hai quarantine/unit, batch phải STOP ở lỗi thứ ba; **không được tự bỏ lỗi thứ ba** rồi công bố tổng. Nếu sửa contract lên năm lỗi sau khi đã chạy, cần tạo logic/contract version mới và đánh giá lại tính hợp lệ của kết quả cũ.

## 16. Streaming: poison pill và tiến độ partition

Trong streaming, một record lỗi có thể trở thành **poison pill**: consumer đọc lại cùng offset, ném lỗi và restart mãi. Cách xử lý đúng tùy contract:

- STOP partition, báo lỗi và chờ deploy schema/mapping mới.
- QUARANTINE record bền vững, commit tiến độ an toàn và tiếp tục record sau.
- SKIP nếu record đó được phép không có effect, kèm audit.
- RETRY có giới hạn khi lỗi do sink/nguồn tạm thời, không retry parser lỗi vĩnh viễn vô hạn.

### 16.1. Không để retry loop phá hệ thống

Nếu consumer restart ngay hàng trăm lần/giây:

- Source và broker bị tăng số request.
- DLQ có thể nhận bản ghi trùng nếu không dùng idempotency.
- Log ngập cùng stack trace.
- Backpressure/queue và watermark có thể không tiến.
- Các partition khác có thể bị ảnh hưởng nếu chia chung thread/pool.

Nên có retry budget, backoff/jitter, thông báo owner và trạng thái **PAUSED/BLOCKED** cho partition. Nếu cần phân loại record, ghi reason code một lần theo source identity, đồng thời đếm số attempt riêng.

### 16.2. Watermark và dữ liệu đến rất muộn

Một payment đúng event time nhưng đến sau khi interval join state đã bị dọn theo watermark/allowed lateness không nhất thiết là “bad schema”. Đây là **late-data policy**:

| Loại tình huống | Đường xử lý có thể phù hợp |
|---|---|
| Event đến sai thứ tự nhưng còn trong cửa sổ chấp nhận | Tiếp tục vào keyed state và update/retraction nếu được phép |
| Event quá muộn sau FINAL | Side output/quarantine để đối soát/backfill |
| Timestamp không parse được | Quarantine/STOP theo data quality |
| Watermark bị đẩy sai do timestamp bất thường | STOP/điều tra nguồn và state, không chỉ drop late |

**Exactly-once effect** không có nghĩa event cực muộn tự động góp vào cửa sổ đã FINAL. Nếu nghiệp vụ đòi correction lịch sử, cần quy trình versioned backfill/upsert đúng source snapshot.

### 16.3. State cần khôi phục

Nếu một job có dedup state, keyed join và window aggregate, khôi phục đúng phải gắn:

```text
source position(s)
  + dedup state / processed event IDs
  + keyed aggregate / join state
  + watermark và timers
  + quarantine/skip decisions đã commit
  + sink transaction/revision state
```

Chỉ lưu offset nguồn mà không khôi phục state có thể khiến join mất cặp hoặc aggregate cộng lại. Chỉ lưu state nhưng tiến offset nguồn không tương ứng có thể tạo thiếu/trùng effect.

## 17. Song song và phân tán: ai được quyền quyết định?

Khi nhiều worker xử lý cùng dataset, quyết định STOP/SKIP/QUARANTINE phải nhất quán:

- **Cùng contract version** và cùng schema/reference snapshot cho một job logic.
- **Định danh record ổn định** across partition/worker.
- Quality budget chung hoặc theo partition được chia rõ, không để mỗi worker tự cho phép 2% lỗi rồi cả cụm lên 20%.
- Quarantine phải có **unique key** ở sink để nhiều attempt không tạo bản ghi cách ly trùng.
- Một worker STOP phải truyền trạng thái cho coordinator, không bị coi là “task đã hoàn thành với 0 output”.
- **Lease/fencing** nếu worker cũ có thể commit sau khi quyền xử lý chuyển sang worker mới.
- Nếu từng worker ném lỗi và retry, cần backpressure/rate limiter ở cấp cluster để không tạo storm.

### 17.1. Một lỗi nhỏ cũng có thể thành lỗi toàn cụm

Giả sử công thức chuẩn hóa sản phẩm dùng bảng mapping `v7`. Một worker đang dùng `v6` tạo output khác với các worker còn lại. Nếu chỉ QUARANTINE một vài record “không khớp mapping”, ta bỏ qua nguyên nhân thật: **các worker đang chạy khác phiên bản**. Trường hợp này nên STOP phạm vi bị ảnh hưởng và chốt lại phiên bản mapping trước khi công bố kết quả.

### 17.2. Stop không có nghĩa mất state của worker khác

Trong streaming phân tán, việc pause một partition/hot key có thể ảnh hưởng watermark toàn stage. Cần:

- Giữ/checkpoint state theo giao thức của engine.
- Không tự xóa state đang hiệu lực để giải phóng RAM khi một partition tắc.
- Theo dõi watermark lag và backlog.
- Tiếp tục các partition độc lập chỉ khi execution model và hợp đồng cho phép.
- Không phát final window khi vẫn còn event hợp lệ từ partition bị dừng.

## 18. Lỗi xử lý pipeline: parse, normalize, filter, join và aggregate

| Công đoạn | Lỗi ví dụ | Hợp đồng cần trả lời |
|---|---|---|
| Parse | JSON không hợp schema, UTF-8 lỗi | Quarantine record riêng hay STOP do format toàn nguồn thay đổi? |
| Normalize | Mã danh mục lạ, timezone thiếu | Có mapping fallback được phê duyệt không, hay phải cách ly? |
| Filter | Event ngoài phạm vi, heartbeat | SKIP là filter chủ ý hay bỏ do lỗi? |
| Dedup | Trùng ID, payload khác | Có revision hay identity conflict buộc STOP? |
| Transformation | Overflow, NPE, phép chia không xác định | Không âm thầm thay số 0/NaN rồi tổng hợp |
| Join | Reference không có khóa, duplicate mapping | Outer join/default hợp đồng hay quarantine/STOP? |
| GroupBy | Null/blank group key | Có nhóm UNKNOWN hợp lệ hay phải quarantine? |
| Aggregate | Tổng tiền đa currency, long overflow | Không gộp sai đơn vị, không silent wrap |
| Window | Timestamp rất muộn | Side output/retraction/backfill theo allowed lateness |
| Sink | Timeout, unique constraint, DB unavailable | Retry/idempotency, rollback/STOP, không chuyển thành lỗi record |

### 18.1. Một số giá trị mặc định có thể hợp lệ — nếu được khai báo

Ví dụ nhóm `UNKNOWN_CATEGORY` có thể là một **nhóm nghiệp vụ chính thức**, được chấp thuận và được tính riêng. Khi đó một record không có mã sản phẩm có thể được **APPLY vào nhóm UNKNOWN** theo contract; không cần QUARANTINE. Nhưng nếu bắt buộc join với bảng sản phẩm để xác định thuế, việc dùng UNKNOWN có thể làm sai nghĩa vụ thuế; khi ấy nên STOP hoặc QUARANTINE.

Không tự quyết định fallback trong code mà không gắn contract và test. Một giá trị “mặc định tiện lợi” có thể làm báo cáo có vẻ đầy đủ trong khi mất ý nghĩa.

### 18.2. Sửa dữ liệu thay vì che lỗi

Nếu parse có thể nhận hai định dạng ngày đã được hỗ trợ chính thức, chuẩn hóa cả hai là điều hợp lệ. Nếu gặp ngày sai kiểu `2026-99-88`, “sửa” thành ngày hiện tại là tạo dữ liệu giả.

Khi một event cần enrichment nhưng mapping chưa có, có thể QUARANTINE để đợi bảng tham chiếu và xử lý lại; không phát ra join sai chỉ vì không muốn dừng pipeline.

## 19. Observability: không chỉ đếm exception

Nên đo riêng:

| Metric | Ý nghĩa |
|---|---|
| `source_unique_records_seen` | Số record identity duy nhất đã quan sát |
| `records_applied` | Số event có effect đã commit |
| `records_skipped_by_reason` | Phần bị bỏ có chủ đích và nguyên nhân |
| `records_quarantined_by_reason` | Dữ liệu còn cần sửa/đối soát |
| `records_stopped_by_reason` | Lỗi khiến phạm vi không thể tiến |
| `transient_retry_attempts` | Số attempt, tách khỏi số record |
| `quality_error_rate` | Tỷ lệ theo mẫu số đã định |
| `quarantine_open_age_p95` | Bản ghi lỗi tồn đọng bao lâu |
| `quarantine_replay_success` | Tỷ lệ xử lý lại thành công |
| `source_offset_lag` | Progress bị giữ lại bởi lỗi/STOP |
| `late_event_count` | Event đến muộn theo cửa sổ/time policy |
| `sink_commit_failures` | Vấn đề hạ tầng/transaction |
| `backpressure_seconds` | Thời gian nguồn bị điều tiết |
| `checkpoint_restore_failures` | State/progress không khôi phục được |
| `reconciliation_diff` | Sai lệch giữa source và output cuối |
| `publish_blocked_by_quality` | Bao nhiêu lần báo cáo bị chặn vì vượt ngưỡng |

Metric phải có nhãn **errorCode, sourceName, schemaVersion, contractVersion** với cardinality kiểm soát được. Không gắn mỗi `eventId` hoặc raw payload thành nhãn metric. Dữ liệu nhạy cảm chỉ nên có trong audit log/kho được bảo vệ với retention và quyền truy cập phù hợp.

### Alert nên dựa trên tác động

- STOP do UNKNOWN_SCHEMA: báo ngay cho owner triển khai/producer.
- QUARANTINE tăng từ 0,01% lên 4%: có thể là schema drift; kích hoạt quality gate.
- DLQ không ghi được: cảnh báo nghiêm trọng vì có nguy cơ mất bằng chứng nếu vẫn ack.
- Retry timeout liên tục: kiểm tra sink/circuit breaker/backpressure, không tăng retry vô hạn.
- Watermark không tiến: kiểm tra partition dừng hoặc queue/hot key, không tự nâng watermark để “làm đẹp” lag.
- Báo cáo FINAL thiếu một unit bắt buộc: chặn publish/đánh dấu incomplete.

## 20. Kế hoạch kiểm thử có chủ đích

### 20.1. Bảng test quyết định

| Input/sự cố | Quyết định kỳ vọng | Bất biến |
|---|---|---|
| Heartbeat hợp lệ | SKIP | Không thêm doanh thu |
| Bản gửi lại cùng eventId và canonical payload | SKIP | Không cộng lần hai |
| Thiếu eventId | QUARANTINE | Giữ raw/source offset, không cộng tiền |
| Sai số tiền/overflow parse | QUARANTINE | Không dùng giá trị 0 thay thế |
| SALE âm trái contract | QUARANTINE | Không tự sửa thành số dương |
| CORRECTION âm hợp lệ | APPLY | Có đóng góp đúng theo correction rule |
| Currency chưa hỗ trợ | QUARANTINE hoặc STOP theo version | Không gộp vào USD |
| Schema `v2` khi chỉ hỗ trợ `v1` | STOP | Không tiến offset qua record |
| Cùng eventId nhưng payload khác | STOP | Không che mâu thuẫn bằng dedup |
| Vượt quality budget | STOP | Không commit record vượt ngưỡng như đã xử lý |
| Long overflow khi aggregate | STOP | Không công bố số wrap |
| DB timeout tạm thời | RETRY với budget | Không gắn nhãn input xấu |
| DB timeout sau commit mơ hồ | Query idempotency/status | Không cộng delta mù |
| Quarantine sink unavailable | STOP | Không ACK record chưa ghi quarantine |
| Event sau watermark FINAL | Side output/quarantine theo policy | Không tự tạo kết quả final mới |
| Restart trước ACK | Replay đúng effect/skip/quarantine marker | Không trùng/lost record |
| Hai worker cùng offset | Một commit hợp lệ | Có lock/fencing/unique constraint |

### 20.2. Kiểm thử sự cố ở từng điểm commit

Tạo **ground truth** cho tập dữ liệu đầu vào, rồi chủ động gây lỗi:

1. Trước khi parse record.
2. Sau khi phân loại nhưng trước khi ghi output.
3. Sau khi ghi quarantine staging nhưng trước khi commit.
4. Sau khi ghi aggregate nhưng trước commit marker.
5. Sau transaction commit nhưng trước ACK nguồn.
6. Khi worker cũ quay lại sau khi lease hết hạn.
7. Khi DLQ quá tải hoặc bị khóa.
8. Khi restart từ checkpoint có state/window/timer và nguồn replay.

Với mỗi lần, so số record trong **tập đã commit**, giá trị tổng hợp, marker skip/quarantine, tiến độ nguồn và số lần source replay. Việc cùng một event xuất hiện ở log nhiều lần không được tự động làm tăng `recordsApplied`.

### 20.3. Kiểm thử biến đổi cấu hình

Thử thêm:

- Contract version thay từ `sales-errors-v1` sang `v2`, một reason code đổi từ QUARANTINE sang STOP.
- Mapping/currency được bổ sung, các record cách ly được phát lại.
- Số worker tăng/giảm trong lúc có queued events.
- Tỷ lệ record lỗi thay đổi mạnh theo partition, kiểm tra ngưỡng toàn cụm.
- Cùng event ID xuất hiện ở hai partition.
- Một group key rất nóng có nhiều correction và rollback/retry.
- Bộ đệm và source backlog tăng, DLQ bị nghẽn.

Hệ thống chỉ được coi là đúng nếu **hợp đồng phiên bản tương ứng** cho ra các quyết định và hiệu lực được kỳ vọng; việc config mới có hành động khác không đồng nghĩa có thể tự đánh giá lại kết quả đã commit cũ mà không versioning/backfill.

## 21. Replay dữ liệu cách ly: không sửa bản gốc theo cách phá audit

Giả sử một sự kiện ở source partition 3/offset 120 bị cách ly vì `productCode` không có trong mapping. Ngày sau mapping được cập nhật.

Một workflow an toàn:

```text
Quarantine key:
  sales-events / partition-3 / offset-120 / snapshot-v5

Lý do cũ:
  UNKNOWN_PRODUCT_CODE, contract=sales-errors-v1

Khắc phục:
  mapping-v8 có productCode phù hợp
  replay với logicVersion/revision được công bố

Khi thành công:
  - ghi business effect có idempotency
  - ghi evidence replay/commit
  - đổi quarantine status => RESOLVED
  - đối soát tổng đã cập nhật
```

**Không xóa dòng quarantine sau replay rồi mất bằng chứng từng có lỗi.** Nên lưu trạng thái/trace liên kết bản đầu và bản đã sửa, bao gồm ai hoặc quy trình nào cho phép phát lại. Nếu nghiệp vụ yêu cầu không thay đổi báo cáo quá khứ, có thể công bố một revision/adjustment thay vì ghi đè bản đã FINAL.

### Cẩn thận với dedup khi replay

Nếu quarantine ban đầu đã **được ghi dấu như một event đã xử lý hoàn chỉnh**, lần replay có thể bị cơ chế dedup bỏ qua. Thiết kế cần phân biệt:

- `QUARANTINED`: event đã được route an toàn nhưng **chưa tạo effect nghiệp vụ**.
- `APPLIED`: event đã tạo effect tương ứng.
- `REPLAYED/RESOLVED`: quarantine đã được xử lý thành công và effect idempotent đã commit.

Không dùng một boolean `processed=true` cho cả quarantine và apply nếu sau này cần đưa bản ghi quay vào đường nghiệp vụ. Có thể dùng trạng thái nghiệp vụ có phiên bản và idempotency theo `(eventId, projectionVersion, revision)` hoặc một giải pháp tương đương.

## 22. Cách xử lý khi error budget đã đầy

Giả sử trong một unit, hợp đồng cho tối đa hai record bị cách ly:

```text
Record A: BAD_FORMAT       -> QUARANTINE #1
Record B: UNSUPPORTED_CODE -> QUARANTINE #2
Record C: MISSING_ID       -> STOP (vượt budget)
```

Điều gì xảy ra với A và B?

- Nếu unit dùng **atomic transaction cho toàn bộ unit**, có thể rollback cả A/B/C và retry khi hợp đồng/sửa lỗi hoàn tất.
- Nếu unit commit **prefix** theo từng record, A/B có thể đã cách ly bền vững, progress đứng trước C. Lần retry không được ghi trùng A/B.
- Nếu hệ thống muốn tiếp tục nhận những partition khác, phải kiểm tra kết quả report có còn được coi là FINAL không và watermark/state có bị ảnh hưởng.

**Quality gate có thể ngăn publish** ngay cả khi phần lớn record đã được xử lý. Không được đánh dấu job SUCCESS chỉ vì có 99,99% dữ liệu đã qua nếu phần thiếu nằm ở những giao dịch bắt buộc.

## 23. Các lỗi thiết kế dễ gặp

1. **`catch (Exception ignored)` rồi tiếp tục.** Làm biến mất cả lỗi dữ liệu và lỗi hạ tầng.
2. **Mọi lỗi đều retry.** Một record sai schema không tự sửa sau 1.000 lần chạy lại.
3. **Mọi lỗi đều đẩy DLQ.** Database down trở thành triệu record cách ly hợp lệ giả tạo.
4. **Mọi lỗi đều STOP toàn cụm.** Một event lỗi cô lập có thể làm mất khả dụng không cần thiết.
5. **SKIP thiếu chứng cứ.** Không biết lý do khi đối soát số liệu.
6. **Quarantine không bền vững nhưng vẫn ACK.** Crash làm mất record.
7. **Không đặt ngưỡng chất lượng.** Rollout lỗi khiến 50% record bị cách ly và báo cáo vẫn “xong”.
8. **Dùng tỷ lệ mà không định nghĩa mẫu số.** Số liệu quality không thể so sánh.
9. **Đếm retry attempt là record lỗi mới.** Error budget bị thổi phồng do replay.
10. **Dùng cùng key cho business entity và event identity.** Bỏ correction hợp lệ.
11. **Gắn `processed=true` cho cả quarantine và apply.** Sau này không đưa record cách ly quay vào nghiệp vụ được.
12. **Không version contract/schema/mapping.** Retry tạo quyết định khác mà không có dấu vết.
13. **Đặt amount sai thành 0 hoặc currency sai thành USD.** Báo cáo có thể sai nhưng không phát hiện.
14. **Quên overflow và trạng thái tổng hợp có thứ tự.** Kết quả sai dù không có lỗi I/O.
15. **Không bảo vệ quorum/quota quarantine.** DLQ đầy làm backlog tăng hoặc mất dữ liệu.
16. **Không phân biệt STOP của một partition với STOP publish toàn báo cáo.** Có thể công bố kết quả thiếu shard.
17. **Khi retry không dùng idempotency.** Duplicate effect sau timeout không rõ trạng thái commit.
18. **Đẩy watermark để giảm state sau lỗi.** Event hợp lệ có thể thành quá muộn.
19. **Log raw payload nhạy cảm vào metric hoặc console.** Tạo rủi ro bảo mật và vận hành.
20. **Chỉ test đường đi thành công.** Không phát hiện khe hở giữa DLQ commit, output commit và ACK nguồn.

## 24. Bài tập vận dụng

**Bài 1 — Phân loại lỗi.** Trong một pipeline bán hàng, hãy phân loại heartbeat, currency không hỗ trợ, schema mới, DB timeout và trùng event ID. Gán STOP/SKIP/QUARANTINE/RETRY với lý do theo một hợp đồng tự viết.

**Bài 2 — Giá trị mặc định.** Event `SALE` thiếu `amountCents`. Vì sao mặc định amount=0 có thể gây sai số liệu? Khi nào một field thiếu có thể được thay bằng giá trị mặc định theo contract?

**Bài 3 — Quarantine bền vững.** Broker đã gửi E-7, ứng dụng gửi E-7 tới DLQ bất đồng bộ rồi ACK, sau đó crash. Mô tả kịch bản mất record và cách sửa bằng commit/transaction/idempotency.

**Bài 4 — Replay.** Một event đã được quarantine vì thiếu mapping, sau đó mapping có dữ liệu. Thiết kế trạng thái record và khóa idempotency để replay tạo hiệu lực một lần mà vẫn giữ audit.

**Bài 5 — Error budget.** Unit 10.000 record cho phép tối đa 0,2% quarantine và tối đa 10 record tuyệt đối. Số record cách ly tối đa là bao nhiêu nếu **cả hai điều kiện** đều phải thỏa? Điều gì xảy ra với record vượt ngưỡng?

**Bài 6 — Small sample.** Một luồng 10 record đầu có 2 record lỗi nhưng sau 10.000 record chỉ còn đúng 2 record lỗi. Tại sao kiểm tra tỷ lệ ngay từ record đầu có thể gây STOP quá sớm? Đề xuất minimum sample size và critical error rule.

**Bài 7 — Java.** Thay đổi dữ liệu demo để có hai event trùng `eventId` nhưng `amountCents` khác nhau. Xác minh chương trình STOP, không cập nhật tổng và không tiến offset gây lỗi.

**Bài 8 — Java quality budget.** Thêm ba record có currency không hỗ trợ vào một unit. Xác minh hai record đầu được quarantine và record thứ ba buộc STOP theo budget=2; giải thích tại sao budget tính theo **unique record** trong hệ replay thực.

**Bài 9 — Overflow.** Một tổng hiện có gần `Long.MAX_VALUE`. Một event mới khiến `Math.addExact` lỗi. Vì sao không được để phép cộng wrap rồi tiếp tục? Đề xuất dùng `BigInteger`/`BigDecimal` hoặc giới hạn nghiệp vụ.

**Bài 10 — Sink timeout.** Database đã commit nhưng client mất response. Tại sao retry `total=total+delta` là nguy hiểm? Thiết kế transaction với processed marker hoặc upsert theo khóa kết quả.

**Bài 11 — Join.** Bảng tham chiếu có hai dòng cùng `productId` ngoài hợp đồng. Có thể quarantine từng đơn hàng sau join không, hay cần STOP để sửa uniqueness? Nêu cách kiểm chứng cardinality trước khi phát output.

**Bài 12 — Window.** Event thuộc cửa sổ đã FINAL đến rất muộn. So sánh skip vĩnh viễn, quarantine/side output và backfill revision. Điều kiện nghiệp vụ nào quyết định chọn phương án?

**Bài 13 — Streaming poison pill.** Consumer gặp record sai schema ở offset 200 và restart liên tục. Thiết kế chiến lược STOP/Pause hoặc quarantine có transaction để không tạo vòng lặp vô tận.

**Bài 14 — Batch.** Ba file A/B/C: A COMMITTED, B có ba record lỗi vượt budget, C chưa chạy. Khi restart, file nào được skip và khi nào báo cáo cuối được publish?

**Bài 15 — Multi-worker.** Hai worker cùng retry một record bị quarantine sau lease timeout. Thiết kế khóa unique, attempt ID và fencing để chỉ một bản quarantine có hiệu lực.

**Bài 16 — Privacy.** DLQ đang lưu payload chứa thông tin khách hàng. Đề xuất `payloadRef` có mã hóa, quyền truy cập, retention và cách log lỗi không lộ dữ liệu nhạy cảm.

**Bài 17 — Quality reconciliation.** Source có 10.000 identity: 9.980 APPLIED, 10 SKIPPED và 10 QUARANTINED. Nếu broker phát lại 100 event nhưng không có effect mới, đối soát identity và metric attempt nên thay đổi thế nào?

**Bài 18 — Partial publish.** Một báo cáo doanh thu có 2% record chưa được xử lý vì quarantine. Khi nào được publish PROVISIONAL, khi nào phải STOP publish FINAL? Cần hiển thị thông tin thiếu nào?

**Bài 19 — Versioning.** Một bản ghi thiếu category theo contract v1 thì quarantine; theo contract v2 thì nhóm UNKNOWN hợp lệ. Thiết kế cách chạy lại và ghi version để kết quả lịch sử được kiểm chứng.

**Bài 20 — Retry budget.** API trả 429 với `Retry-After`. Có 100 worker cùng retry. Thiết kế giới hạn toàn cụm và jitter/backpressure, cùng hành vi khi hết deadline.

**Bài 21 — Test fault injection.** Liệt kê các thời điểm crash quanh ghi quarantine, ghi totals và commit source progress. Tại mỗi điểm, nêu kết quả được phép tồn tại sau restore.

**Bài 22 — Hợp đồng chi tiết.** Viết policy cho dữ liệu telemetry cho phép sampling và dữ liệu giao dịch tài chính không được bỏ record; so sánh action và SLO/metric của hai pipeline.

### Gợi ý bài 5

Nếu cùng lúc áp giới hạn tỷ lệ 0,2% và giới hạn tuyệt đối 10:

```text
10.000 × 0,2% = 20 record
Min(20, 10) = 10 record
```

Vậy tối đa **10 record cách ly** được chấp nhận theo hai giới hạn này. Record thứ 11 phải kích hoạt STOP hoặc chặn publish theo phạm vi đã khai báo, không được âm thầm skip. Nếu tỷ lệ được đánh giá trong rolling window thay vì toàn batch, phải định nghĩa lại mẫu số và chính sách.

### Gợi ý bài 17

Đối soát theo identity:

```text
9.980 + 10 + 10 = 10.000 identity
```

Sau 100 lần redelivery, số **attempt đọc nguồn** có thể tăng 100; nhưng số identity đã APPLY/SKIP/QUARANTINE theo trạng thái cuối **không được tăng** chỉ vì replay. Nếu một marker chưa commit và record được làm lại, kết quả cuối vẫn phải tuân cùng định danh và idempotency.

## 25. Ghi nhớ

**Dừng, bỏ qua và cách ly không phải ba cách “xử lý exception” có thể chọn tùy ý tại runtime.** Chúng là **ba quyết định nghiệp vụ-vận hành theo hợp đồng**, cần gắn với schema, version, ID nguồn, mức quan trọng dữ liệu, quality budget và khả năng commit. STOP khi không còn đủ bằng chứng để tiếp tục đúng; SKIP chỉ khi hợp đồng cho phép record không tạo hiệu lực; QUARANTINE khi có thể tách bản ghi và giữ bằng chứng bền vững để sửa/replay. Lỗi hạ tầng tạm thời cần retry có giới hạn, không bị biến thành bad data.

Trong **DATA_PROCESSING**, phải phối hợp quyết định lỗi với chuẩn hóa, dedup, join, aggregate, window, tiến độ nguồn và sink. Không được ACK source trước khi output/skip/quarantine đã được commit theo giao thức; không được làm sai tổng doanh thu bằng giá trị mặc định đoán mò; không được publish FINAL khi quality gate chưa đạt. Hãy ghi reason code ổn định, theo dõi tỷ lệ lỗi và tuổi quarantine, kiểm thử crash/retry và đối soát trên **unique record identity**. Một pipeline đáng tin cậy không phải pipeline không bao giờ báo lỗi, mà là pipeline **biết dừng đúng lúc, chỉ bỏ qua những gì được phép và giữ lại mọi dữ liệu cần cứu vãn**.
