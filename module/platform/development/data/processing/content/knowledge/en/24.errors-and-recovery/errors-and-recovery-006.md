# Ghi nhận nguyên nhân, vị trí dữ liệu và phiên bản quy tắc

> **Chương:** Lỗi và khôi phục  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao log chỉ có dòng “xử lý thất bại” hoặc stack trace không đủ để **tìm, tái hiện và khắc phục** bản ghi lỗi.
2. Ghi nhận tối thiểu ba thông tin liên kết: **nguyên nhân có cấu trúc**, **vị trí dữ liệu có thể tìm lại** và **phiên bản quy tắc thực sự được dùng**.
3. Phân loại lỗi parse/schema, validation nghiệp vụ, enrichment/join, biến đổi, state, hạ tầng và sink để chọn **quarantine, retry, fail-fast hoặc replay** phù hợp.
4. Phân biệt vị trí vật lý (byte offset, dòng file, object version) với vị trí logic (record ID, broker partition/offset, khóa nhóm, event time và window).
5. Xây dựng một **error envelope** không làm lộ dữ liệu nhạy cảm, có ID ổn định qua retry, provenance và trường dành cho tái xử lý.
6. Viết Java 17 đọc dữ liệu CSV đơn giản, tạo bản ghi lỗi có `stage/errorCode/field/sourceVersion/physicalLine/ruleVersion` và đối soát số dòng hợp lệ, bị loại và được tổng hợp.
7. Thiết kế DLQ/quarantine, retry, backfill, CDC, streaming và xử lý phân tán mà không làm mất hoặc nhân đôi hiệu lực của bản ghi sau sửa lỗi.
8. Đưa ra ca kiểm thử fault injection, logging/metrics, truy vấn điều tra và quy trình xử lý sự cố có thể kiểm toán.

## 2. Vì sao phải ghi đủ ba chiều thông tin?

Giả sử pipeline nhận file `payments-2026-11-29.csv`, lọc giao dịch `PAID` rồi tính doanh thu theo `customerId`. Một sự kiện có amount bằng `"NaN"` được phát hiện ở bước chuyển số tiền. Nếu chỉ log:

```text
ERROR NumberFormatException: Character N is neither a decimal digit...
```

người vận hành vẫn phải tự đi tìm:

- **Bản ghi nào?** Dòng thứ mấy, file nào, phiên bản file nào? Nếu file đã được ghi đè thì còn lấy lại được không?
- **Lỗi xảy ra ở stage nào?** Đọc CSV, parse tiền, validate trạng thái, join hồ sơ hay ghi báo cáo?
- **Quy tắc nào đã từ chối?** `payment-validation/3.2.0` hay bản trước cho phép một format khác?
- **Có thể retry không?** Retry y nguyên một chuỗi không phải số thường vẫn lỗi, trong khi timeout API có thể thành công sau chờ.
- **Dữ liệu này đã góp vào SUM/COUNT chưa?** Có được ACK/checkpoint, đưa vào quarantine hoặc gửi sang sink một phần không?

Một error record tốt cung cấp đầu mối để trả lời **“cái gì, ở đâu, theo quy tắc nào, và đã xử lý tới đâu?”**, thay vì chỉ là bản sao của exception ở Java.

```mermaid
flowchart LR
    S[(Nguồn có phiên bản)] --> P["Reader + provenance"]
    P --> V["Parse / normalize / validate"]
    V -->|Hợp lệ| E["Enrich / filter / aggregate"]
    E --> O[(Result sink)]
    V -->|Lỗi xác định| R["Error envelope"]
    E -->|Lỗi có ngữ cảnh| R
    R --> Q[(Quarantine / incident store)]
    Q --> D["Phân tích nguyên nhân"]
    D --> F["Sửa nguồn / rule / reference"]
    F --> B["Reprocess có phiên bản"]
    B --> V
```

**Lưu ý:** sơ đồ không có nghĩa mọi exception đều được đưa vào quarantine rồi tiếp tục. Lỗi hạ tầng, lỗi lập trình hoặc sink không nhất quán có thể phải **fail job**, retry ở ranh giới task hoặc dừng publish để tránh kết quả sai.

## 3. Phân biệt triệu chứng, nguyên nhân trực tiếp và nguyên nhân gốc

Ba mức mô tả khác nhau:

| Mức | Ví dụ | Tác dụng |
|---|---|---|
| **Triệu chứng** | `TASK_FAILED`, HTTP 503, `NumberFormatException` | Cho biết điều đã xảy ra ở runtime |
| **Nguyên nhân trực tiếp** | Trường `amountUsd` có `NaN`, không parse được `BigDecimal` | Giải thích vì sao record bị reject tại một quy tắc |
| **Nguyên nhân gốc (RCA)** | Nhà cung cấp thay schema nhưng chưa cập nhật hợp đồng | Dùng sau điều tra để sửa quy trình/hệ thống |

**Không gán một nguyên nhân gốc khi mới có một stack trace.** Error record có thể ghi nguyên nhân trực tiếp đã biết theo mã chuẩn; RCA bổ sung sau khi có bằng chứng. Một lỗi parse 5.000 dòng cùng lúc có thể bắt nguồn từ **một** thay đổi schema, nhưng không nên tự sửa 5.000 dòng như các sự cố độc lập.

### Mã lỗi ổn định tốt hơn message tùy ý

```text
errorCode = INVALID_AMOUNT_FORMAT
stage     = parse
field     = amountUsd
reason    = Giá trị không thể chuyển thành số thập phân
```

Mã `INVALID_AMOUNT_FORMAT` có thể dùng cho dashboard, bộ lọc, retry policy và thống kê theo phiên bản. `reason` giải thích ngắn gọn; không được phụ thuộc vào việc so chuỗi tiếng Anh/tiếng Việt của exception để ra quyết định nghiệp vụ.

### Không mất chuỗi nguyên nhân

Khi gọi HTTP, một lỗi timeout có thể được bọc trong `CompletionException`, `ExecutionException` hoặc lỗi thư viện khác. Ghi **mã lỗi ổn định và phân loại cuối** cùng một số metadata hữu ích (HTTP status, dependency name, request attempt, trace ID). Giữ stack trace đầy đủ trong hệ log được bảo vệ nếu cần điều tra, nhưng không sao chép thông tin nhạy cảm và raw response vào error record phát rộng rãi.

## 4. Phân loại lỗi theo cách xử lý

| Nhóm lỗi | Ví dụ | Hướng phản ứng mặc định cần cân nhắc |
|---|---|---|
| **Parse/encoding** | UTF-8 lỗi, CSV thiếu cột, `eventTime` sai ISO | Reject/quarantine bản ghi; nếu file/schema toàn bộ sai, có thể fail batch |
| **Schema/contract** | Trường bắt buộc thiếu, enum không được hỗ trợ | Quarantine hoặc fail theo ngưỡng/hợp đồng |
| **Business validation** | `amountUsd < 0`, customerId rỗng, trạng thái bất hợp lệ | Reject/quarantine có mã quy tắc |
| **Reference data** | Không tìm thấy profile tại thời điểm giao dịch | Phân biệt `NOT_FOUND` hợp lệ với lookup đang lỗi |
| **Transformation** | Overflow, invalid zone, divide-by-zero do dữ liệu | Reject/fail tùy nguồn gốc và mức ảnh hưởng |
| **Join cardinality** | Một giao dịch khớp nhiều profile khi đòi đúng một | Không âm thầm nhân bản số tiền; kiểm tra contract |
| **Transient dependency** | HTTP 429/503, timeout DB, connection reset | Retry có budget/backoff; không tạo lỗi dữ liệu giả |
| **State/ordering** | Revision CDC cũ đến sau, thiếu before-image | Chờ, resync hoặc recovery theo protocol |
| **Resource/infrastructure** | OOM, disk full, checkpoint failure | Thường fail/khôi phục job, không quarantine từng payment |
| **Sink/commit** | Commit không chắc chắn, thiếu quyền ghi, partial publish | Ngừng công bố, xác minh transaction/idempotency |
| **Programming bug** | `NullPointerException` không dự đoán, sai hàm merge | Fail và điều tra, không gắn cho mọi record là “bad data” |

### Không có quy tắc “mọi lỗi đều retry”

Một row chứa `amountUsd="NaN"` sẽ không tự hợp lệ chỉ vì retry mười lần với cùng rule. Ngược lại, một response `503` không chứng minh payment sai. Hệ thống cần **error classification** ổn định để tránh:

- **Poison-message loop:** cùng bản ghi sai được đọc, fail và phát lại vô hạn.
- **Retry storm:** nhiều worker đồng loạt retry làm dependency càng quá tải.
- **False success:** gán giá trị mặc định hoặc bỏ record rồi publish báo cáo như đã đầy đủ.

### Khác nhau giữa lỗi bản ghi và lỗi cả batch

Một file có 1 triệu dòng, 3 dòng vi phạm một quy tắc đã chốt có thể được cách ly theo ngưỡng chất lượng. Nhưng nếu **100% dòng** bất ngờ không parse được sau deploy, nguyên nhân có thể là schema drift; job nên fail-fast hoặc dừng publish cho tới khi điều tra. Tỷ lệ reject chấp nhận được phải là **chính sách nghiệp vụ**, không phải hằng số “thấy lỗi thì skip”.

## 5. “Vị trí dữ liệu” phải đủ để mở lại đúng bản ghi

Không nên chỉ lưu `lineNumber=42`. Dòng 42 của file nào? File đó có thể được nạp lần thứ hai hoặc bị ghi đè.

### Đối với file/object storage

| Trường | Mục đích |
|---|---|
| `sourceUri` / `objectKey` | Đường dẫn hoặc key định danh file |
| `sourceVersion` / `generationId` | Nhận diện phiên bản bất biến của object |
| `sourceSnapshotId` / `batchId` | Tập dữ liệu mà job đọc nhất quán |
| `byteOffsetStart` | Vị trí byte bắt đầu của record, nếu reader có cung cấp |
| `byteLength` / `byteOffsetEnd` | Giúp trích lại phạm vi bytes nếu định dạng hỗ trợ |
| `physicalLine` | Số dòng vật lý, thường 1-based, khi reader xác định được |
| `logicalRecordIndex` | Chỉ số record theo parser, không nhất thiết bằng physical line |
| `recordId` / `paymentId` | Danh tính nghiệp vụ khi parse được |
| `rawRecordChecksum` | Dấu kiểm tra dữ liệu truy xuất, **không phải mã hóa bảo mật** |

**Byte offset không phải character index.** Trong UTF-8, ký tự tiếng Việt có thể chiếm nhiều byte. `String.length()` trong Java đếm **UTF-16 code units**, không trực tiếp là byte offset hoặc số ký tự Unicode. Nếu cần vị trí byte, hãy ghi từ **byte-oriented reader/parser tại lúc đọc**, không tính lại bằng số ký tự sau khi normalize.

### CSV chứa newline bên trong dấu nháy

```csv
paymentId,description,amount
p-01,"Giao dịch có
hai dòng",10.00
```

Đây là **một record dữ liệu** trải trên hai dòng vật lý. Nếu parser hợp lệ hỗ trợ CSV có quote và embedded newline, `recordIndex` không thể đồng nhất với `physicalLine`. `String.split(",")` hoặc `readLine()` + split không phải CSV parser tổng quát.

Lưu **record start position** do parser cung cấp, kèm version của file. Nếu parser chỉ cung cấp logical record ordinal, phải ghi rõ đó là loại vị trí nào; không bịa ra byte offset hoặc line number từ một chuỗi đã parse.

### Compressed/columnar files

Với gzip thông thường, byte offset của file nén có thể không cho phép random access tới một record giải nén. Với Parquet/ORC, cần thông tin như file version, row group, row index hoặc metadata reader hỗ trợ. **Không tự giả định byte offset luôn truy cập được**; chọn locator theo định dạng và khả năng đọc lại.

## 6. Vị trí của dữ liệu trong broker và nguồn thay đổi

Trong streaming, một bản ghi có thể được định danh bằng:

```text
cluster/topic/partition/offset
sourceSchemaVersion
eventId/paymentId
eventTime
processingAttempt/checkpointId
```

Ví dụ minh họa:

```json
{
  "sourceType": "kafka",
  "clusterAlias": "payments-prod",
  "topic": "payment-events",
  "partition": 7,
  "offset": 125048,
  "eventId": "e-00042"
}
```

`partition=7,offset=125048` có ý nghĩa trong **topic/cluster cụ thể**, nhưng offset không phải danh tính nghiệp vụ vĩnh viễn. Khi event được replay sang topic khác, partition/offset có thể thay đổi; `eventId` cần giữ ổn định để dedup hiệu lực.

Nếu nguồn có CDC, phải cân nhắc transaction ID, log sequence, table primary key, operation type, revision và before/after image. Với API phân trang, locator có thể cần endpoint, cursor/page token và snapshot/as-of version; page number đơn thuần có thể không ổn định khi nguồn cập nhật.

### Vị trí nguồn khác vị trí thất bại

Một payment gốc ở broker partition 7 offset 125048 có thể lỗi ở:

- Stage `parse_payment` tại task 3.
- Stage `enrich_customer` tại worker 12.
- Stage `aggregate_window` khi update state `(customerId,windowStart)`.
- Stage `commit_report` khi sink timeout.

Vì thế phải ghi **cả locator của record nguồn** và **stage/operator/attempt xảy ra lỗi**. Chỉ lưu “worker 12” không giúp mở lại record khi task được chuyển sang node khác.

## 7. Phiên bản quy tắc: nhiều chiều hơn một `appVersion`

Một kết quả có thể phụ thuộc vào:

| Thành phần | Ví dụ | Vì sao cần lưu |
|---|---|---|
| `schemaVersion` | `payment-csv/1` | Quy định số cột, kiểu, encoding |
| `ruleId` | `payment.amount.scale` | Danh tính của validation cụ thể |
| `ruleVersion` | `payment-validation/3.2.0` | Quy tắc nào từ chối/cho qua row |
| `pipelineBuild` / `gitCommit` | `data-processing/2026.11.29.1` | Code thực thi cụ thể |
| `configVersion` / digest | `config-7a41` | Threshold, filter, cách parse, timezone |
| `referenceSnapshotId` | `customers-snapshot-20261129` | Join/enrichment dùng dữ liệu nào |
| `windowDefinitionVersion` | `event-time-5m-utc-v2` | Origin, timezone, allowed lateness |
| `sourceSnapshotId` | `batch-payments-20261129-v3` | Input nào được xử lý |

**Không phải chỉ phiên bản code quyết định kết quả.** Cùng binary, nếu thay currency rounding, timezone, allowed lateness hoặc bảng hồ sơ khách hàng, một payment có thể chuyển từ nhóm này sang nhóm khác hoặc từ hợp lệ thành lỗi.

### Một cách đặt phiên bản dễ kiểm toán

```text
ruleId                 = payment.amount.decimal2
ruleVersion            = 3.2.0
schemaVersion          = payment-csv/1
pipelineBuild          = data-processing/2026.11.29.1
configDigest           = sha256:<digest of canonical config>
referenceSnapshotId    = customer-ref/2026-11-29T00:00Z
```

SemVer có thể hữu ích nhưng chỉ là cách đặt nhãn; cần một cơ chế **bất biến và truy xuất được artifact** thật sự. Không đổi nội dung rule rồi giữ nguyên `ruleVersion`. Nếu config có secret, **không** đưa secret vào error record để chứng minh version; dùng ID/digest an toàn và kho cấu hình có kiểm soát.

### Version phải gắn với **lần xử lý**

Một event được nhận ngày 29/11 nhưng reprocess ngày 01/12 có thể chạy rule mới. Error record mới cần ghi **rule thực sự đang áp dụng**. Nếu muốn tái hiện lỗi cũ, phải có cách lấy lại rule/build/config/reference của lần cũ, không tự suy từ “phiên bản hiện tại”.

## 8. Error envelope: cấu trúc một bản ghi lỗi

Một error record đề xuất:

```json
{
  "errorId": "err:batch-v3:row-3:INVALID_AMOUNT_FORMAT:rules-3.2.0",
  "classification": "DATA_QUALITY",
  "stage": "parse",
  "operator": "parseAmountUsd",
  "errorCode": "INVALID_AMOUNT_FORMAT",
  "field": "amountUsd",
  "safeReason": "Số tiền không có định dạng decimal hợp lệ",
  "source": {
    "type": "file",
    "sourceId": "payments-2026-11-29.csv",
    "sourceVersion": "batch-v3",
    "physicalLine": 3,
    "logicalRecordIndex": 3
  },
  "recordId": "p-003",
  "schemaVersion": "payment-csv/1",
  "ruleId": "payment.amount.decimal2",
  "ruleVersion": "payment-validation/3.2.0",
  "pipelineBuild": "data-processing/2026.11.29.1",
  "configVersion": "config-7a41",
  "firstSeenAt": "2026-11-29T10:10:00Z",
  "jobId": "payments-daily-20261129",
  "attemptId": "attempt-1",
  "retryability": "PERMANENT_UNTIL_CORRECTED",
  "disposition": "QUARANTINED",
  "traceId": "trace-example-001"
}
```

Đây là **mẫu hợp đồng**, không phải schema bắt buộc của mọi hệ. Những trường không xác định được phải dùng `null`/`unknown` có ý nghĩa, **không tự suy ra** `recordId` khi parse đã thất bại ngay từ byte đầu.

### Cốt lõi và mở rộng

**Tối thiểu:** `errorId`, `stage`, `errorCode`, `safeReason`, **locator nguồn có phiên bản**, `ruleId/ruleVersion`, `disposition` và job context. Khi phụ thuộc bên ngoài, có thêm dependency/status/timeout; khi streaming, thêm partition/offset/checkpoint; khi CDC, thêm key/revision; khi phân tán, thêm worker/task/attempt.

`errorId` nên ổn định cho **cùng sự cố logic ở cùng input và rule**, để retry không tạo hàng nghìn lỗi giống nhau trong kho điều tra. **Attempt count** vẫn cần được đo tách biệt: hai attempt có thể dùng cùng errorId nhưng là hai lần xử lý khác nhau.

### Không dùng raw payload làm error ID

Payload có thể chứa PII, thông tin thanh toán hoặc dữ liệu có miền giá trị nhỏ dễ đoán. Hash không tự biến dữ liệu đó thành vô hại: attacker có thể thử dictionary để suy ra giá trị. Dùng nguồn/position/rule làm khóa ở phạm vi phù hợp; nếu cần fingerprint của payload, phải có mô hình truy cập/bảo mật rõ.

## 9. Ghi provenance ngay tại điểm đọc, không đợi đến exception

Khi hàng dữ liệu đi qua parse, normalize, filter, join và aggregate, một exception ở phía sau có thể không còn biết:

- Nó bắt đầu từ file/object version nào.
- Dòng/byte offset nào sinh ra record.
- Record đã bị đổi kiểu, đổi key hoặc chuẩn hóa ra sao.
- Kết quả join đang dựa vào version reference nào.

Thiết kế nên mang metadata cùng payload, ví dụ:

```text
RecordEnvelope<PaymentRaw>:
  payload
  origin: SourceLocator
  schemaVersion
  ingestionId
  recordId (nếu parse được)
  ruleContext
```

Stage sau giữ `origin`, thêm `stageName` và version của stage đang thực hiện. Khi ghi lỗi, dùng metadata **đã ghi từ reader**, không cố tái tạo đường dẫn bằng tên file hiện tại hoặc truy vấn dữ liệu đã bị ghi đè.

### Tại bước join

Một record đầu ra có thể đến từ **nhiều bản ghi nguồn**. Với phép join một-một, error envelope nên ghi cả:

```text
leftSource=(payment file version, row)
rightSource=(customer reference snapshot, customer key/version)
joinRuleVersion=...
```

Nếu join nhiều-nhiều, provenance có thể rất lớn; cần lưu **lineage reference/manifest** hoặc danh tính tập input thay vì nhét toàn bộ danh sách vào một log entry. Đừng phát cả bảng tham chiếu ra hệ ghi lỗi nếu nó chứa dữ liệu nhạy cảm.

### Tại bước tổng hợp

Khi nhóm một triệu event thành một aggregate, không thể luôn giữ một triệu locator trong state. Có thể lưu:

- Input snapshot + phạm vi partition/offset được bao phủ.
- Số bản ghi vào/ra, số lỗi và checksum/manifest.
- Bản lỗi chi tiết trong quarantine riêng theo record.
- `groupKey`, `windowStart`, `ruleVersion` và ID của partial đã commit.

Nhờ vậy có thể khoanh vùng record lỗi, replay theo phạm vi và đối soát mà không làm state/window phình vô hạn.

## 10. Ví dụ dữ liệu: lỗi nằm ở dòng nào, theo quy tắc nào?

Chọn hợp đồng CSV **đơn giản** (không có header, quote hoặc dấu phẩy trong trường):

```text
paymentId,customerId,status,amountUsd,eventTime
```

Đây là **mô tả thứ tự 5 cột**, không phải dòng header trong tập input bên dưới. Mỗi chuỗi trong `List<String>` của ví dụ Java biểu diễn đúng **một dòng vật lý** từ cùng một file bất biến, vị trí bắt đầu từ 1.

| Dòng | paymentId | customerId | status | amountUsd | eventTime | Kết quả |
|---:|---|---|---|---|---|---|
| 1 | `p-001` | `c-01` | PAID | 100.00 | `2026-11-29T10:01:00Z` | Hợp lệ, đóng góp |
| 2 | `p-002` | `c-02` | PAID | 25.00 | `2026-11-29T10:04:00Z` | Hợp lệ, đóng góp |
| 3 | `p-003` | `c-03` | PAID | NaN | `2026-11-29T10:05:00Z` | `INVALID_AMOUNT_FORMAT` |
| 4 | `p-004` | `c-02` | PENDING | 10.00 | `2026-11-29T10:06:00Z` | Hợp lệ nhưng bị lọc |
| 5 | `p-005` | *(rỗng)* | PAID | 20.00 | `2026-11-29T10:07:00Z` | `REQUIRED_FIELD` |
| 6 | `p-006` | `c-01` | PAID | 5.00 | `not-a-time` | `INVALID_EVENT_TIME` |
| 7 | `p-007` | `c-01` | PAID | 15.00 | `2026-11-29T10:09:00Z` | Hợp lệ, đóng góp |
| 8 | `p-008` | `c-01` | PAID | -1.00 | `2026-11-29T10:08:00Z` | `NEGATIVE_AMOUNT` |
| 9 | `p-009` | `c-01` | UNKNOWN | 20.00 | `2026-11-29T10:11:00Z` | `INVALID_STATUS` |

Tập input này có **9 dòng đọc**, **4 dòng hợp lệ**, trong đó **3 dòng PAID đóng góp** và **1 dòng PENDING bị lọc**, cùng **5 dòng lỗi**.

Kết quả doanh thu hợp lệ:

| customerId | sumUsd | count |
|---|---:|---:|
| `c-01` | 115.00 | 2 |
| `c-02` | 25.00 | 1 |

**Bất biến đối soát:** `9 = 4 + 5`; `4 = 3 + 1`; tổng `groupCount = 3`; tổng tiền `115 + 25 = 140.00 USD`.

## 11. Java 17 hoàn chỉnh: xuất lỗi có vị trí và phiên bản quy tắc

Chương trình này chỉ dùng Java SE 17, `BigDecimal`, `Instant`, Collections và `Map.merge`. Mục tiêu là **bảo toàn danh tính vị trí nguồn và mã lỗi ổn định** ngay cả khi một số trường không parse được.

**Giới hạn đã công bố:** dữ liệu mẫu là các dòng CSV đơn giản, không có quoted fields/embedded newlines. Trong production phải dùng parser CSV thực sự có provenance và byte offset nếu cần. Chương trình không ghi dữ liệu nhạy cảm, không có network I/O, không tự động ACK broker và không thực hiện checkpoint.

Lưu file `ErrorProvenanceExample.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class ErrorProvenanceExample {
    private static final String SOURCE_ID =
        "payments-2026-11-29.csv";
    private static final String SOURCE_VERSION = "batch-v3";
    private static final String SCHEMA_VERSION = "payment-csv/1";
    private static final String RULE_VERSION =
        "payment-validation/3.2.0";

    enum Status { PAID, PENDING }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    record ErrorRecord(
        String errorId,
        String sourceId,
        String sourceVersion,
        long physicalLine,
        String schemaVersion,
        String stage,
        String field,
        String errorCode,
        String ruleVersion,
        String safeReason
    ) {}

    static final class DataProblem extends Exception {
        final String stage;
        final String field;
        final String code;

        DataProblem(
                String stage, String field,
                String code, String safeMessage) {
            super(safeMessage);
            this.stage = stage;
            this.field = field;
            this.code = code;
        }
    }

    static String required(String value, String field)
            throws DataProblem {
        if (value == null || value.isBlank()) {
            throw new DataProblem(
                "validate", field, "REQUIRED_FIELD",
                "Trường bắt buộc bị thiếu");
        }
        return value.strip();
    }

    static Payment parseRow(String raw) throws DataProblem {
        String[] columns = raw.split(",", -1);
        if (columns.length != 5) {
            throw new DataProblem(
                "parse", "record", "CSV_COLUMN_COUNT",
                "Yêu cầu đúng 5 cột dữ liệu");
        }

        String paymentId = required(columns[0], "paymentId");
        String customerId = required(columns[1], "customerId");

        Status status;
        try {
            status = Status.valueOf(columns[2]);
        } catch (IllegalArgumentException ex) {
            throw new DataProblem(
                "parse", "status", "INVALID_STATUS",
                "Status phải là PAID hoặc PENDING");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(columns[3]);
        } catch (NumberFormatException ex) {
            throw new DataProblem(
                "parse", "amountUsd", "INVALID_AMOUNT_FORMAT",
                "Không thể chuyển amountUsd thành decimal");
        }
        if (amount.scale() != 2) {
            throw new DataProblem(
                "validate", "amountUsd", "INVALID_AMOUNT_SCALE",
                "Amount phải có đúng hai chữ số thập phân");
        }
        if (amount.signum() < 0) {
            throw new DataProblem(
                "validate", "amountUsd", "NEGATIVE_AMOUNT",
                "Amount phải không âm");
        }

        Instant eventTime;
        try {
            eventTime = Instant.parse(columns[4]);
        } catch (DateTimeParseException ex) {
            throw new DataProblem(
                "parse", "eventTime", "INVALID_EVENT_TIME",
                "Event time phải có định dạng ISO-8601 hợp lệ");
        }
        return new Payment(
            paymentId, customerId, status, amount, eventTime);
    }

    static ErrorRecord toError(
            long physicalLine, DataProblem problem) {
        String errorId =
            SOURCE_ID + ":" + SOURCE_VERSION + ":line-" + physicalLine
            + ":" + problem.code + ":" + RULE_VERSION;

        return new ErrorRecord(
            errorId, SOURCE_ID, SOURCE_VERSION, physicalLine,
            SCHEMA_VERSION, problem.stage, problem.field,
            problem.code, RULE_VERSION, problem.getMessage());
    }

    public static void main(String[] args) {
        List<String> rows = List.of(
            "p-001,c-01,PAID,100.00,2026-11-29T10:01:00Z",
            "p-002,c-02,PAID,25.00,2026-11-29T10:04:00Z",
            "p-003,c-03,PAID,NaN,2026-11-29T10:05:00Z",
            "p-004,c-02,PENDING,10.00,2026-11-29T10:06:00Z",
            "p-005,,PAID,20.00,2026-11-29T10:07:00Z",
            "p-006,c-01,PAID,5.00,not-a-time",
            "p-007,c-01,PAID,15.00,2026-11-29T10:09:00Z",
            "p-008,c-01,PAID,-1.00,2026-11-29T10:08:00Z",
            "p-009,c-01,UNKNOWN,20.00,2026-11-29T10:11:00Z"
        );

        Map<String, Stats> byCustomer = new HashMap<>();
        List<ErrorRecord> errors = new ArrayList<>();
        long valid = 0;
        long filtered = 0;
        long paid = 0;

        for (int i = 0; i < rows.size(); i++) {
            try {
                Payment p = parseRow(rows.get(i));
                valid++;
                if (p.status() != Status.PAID) {
                    filtered++;
                    continue;
                }
                paid++;
                byCustomer.merge(
                    p.customerId(),
                    new Stats(p.amountUsd(), 1L),
                    Stats::plus
                );
            } catch (DataProblem problem) {
                errors.add(toError(i + 1L, problem));
            }
        }

        long grouped = byCustomer.values().stream()
            .mapToLong(Stats::count).sum();
        BigDecimal total = byCustomer.values().stream()
            .map(Stats::sum)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);

        if (rows.size() != valid + errors.size()
                || valid != paid + filtered
                || grouped != paid
                || rows.size() != 9 || valid != 4
                || filtered != 1 || paid != 3
                || errors.size() != 5
                || total.compareTo(new BigDecimal("140.00")) != 0
                || !new Stats(new BigDecimal("115.00"), 2)
                    .equals(byCustomer.get("c-01"))
                || !new Stats(new BigDecimal("25.00"), 1)
                    .equals(byCustomer.get("c-02"))) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }

        System.out.println(
            "Read=" + rows.size()
            + " Valid=" + valid
            + " Rejected=" + errors.size()
            + " Paid=" + paid
            + " Filtered=" + filtered);
        new TreeMap<>(byCustomer).forEach((customer, stats) ->
            System.out.println(customer
                + " sum=" + stats.sum().toPlainString()
                + " count=" + stats.count()));
        for (ErrorRecord error : errors) {
            System.out.println("Error line=" + error.physicalLine()
                + " code=" + error.errorCode()
                + " rule=" + error.ruleVersion());
        }
        System.out.println("Reconciled=true");
    }
}
```

Kết quả dự kiến:

```text
Read=9 Valid=4 Rejected=5 Paid=3 Filtered=1
c-01 sum=115.00 count=2
c-02 sum=25.00 count=1
Error line=3 code=INVALID_AMOUNT_FORMAT rule=payment-validation/3.2.0
Error line=5 code=REQUIRED_FIELD rule=payment-validation/3.2.0
Error line=6 code=INVALID_EVENT_TIME rule=payment-validation/3.2.0
Error line=8 code=NEGATIVE_AMOUNT rule=payment-validation/3.2.0
Error line=9 code=INVALID_STATUS rule=payment-validation/3.2.0
Reconciled=true
```

## 12. Đọc đúng ví dụ và các giới hạn của nó

1. `split(",", -1)` giữ cột rỗng, giúp phát hiện `customerId` trống ở dòng 5; dùng `split(",")` mặc định có thể làm mất cột rỗng ở cuối và thay đổi số cột.
2. `DataProblem` chứa `stage,field,code` riêng, **không** buộc downstream phải parse chuỗi exception.
3. `physicalLine=i+1` đúng **chỉ trong ví dụ** vì mỗi phần tử `rows` ứng với một dòng vật lý. Khi đọc CSV thật có quoted multiline, vị trí phải lấy từ parser.
4. `SOURCE_VERSION=batch-v3` và `RULE_VERSION=payment-validation/3.2.0` là metadata cố định của snapshot và job ví dụ. Nếu pipeline nhận nhiều phiên bản nguồn, chúng phải được mang theo **từng record**.
5. Dòng `PENDING` vẫn được parse/validate đầy đủ, nhưng không đóng góp `SUM/COUNT`; đây là hợp đồng của ví dụ, không phải quy tắc tất yếu cho mọi pipeline.
6. Chương trình **chỉ bắt `DataProblem`** — lỗi dữ liệu đã được dự báo. `NullPointerException` hoặc lỗi lập trình/hệ thống bất ngờ không bị âm thầm chuyển thành quarantine.
7. `ErrorRecord` không chứa raw value `NaN`, raw row, customer PII hoặc stack trace. Dữ liệu gốc nếu cần sửa phải lấy từ source version/kho quarantine có kiểm soát.
8. `errorId` tương đối ổn định với cùng file-version, line, code và rule. Đây là mẫu cho **một lỗi được chọn trên một record**; nếu hệ lưu nhiều lỗi/row, cần thêm `ruleId/field/errorOrdinal` để không va chạm.
9. `BigDecimal` và `Math.addExact` cho phép kiểm soát chính xác phép tổng hợp và lỗi tràn count; `Stream` dùng để đối soát tổng count/amount theo dữ liệu đã hợp lệ.
10. Ví dụ **không tự đưa lỗi vào DLQ, không ACK broker, không retry, không ghi transaction**. Trong triển khai thật phải nối các quyết định đó với chính sách khôi phục.

### Vì sao không bắt `Exception` cho mọi record?

```java
// KHÔNG NÊN: che luôn lỗi lập trình và lỗi hạ tầng.
try {
    process(row);
} catch (Exception ex) {
    errors.add(new ErrorRecord(/* mọi lỗi thành "bad row" */));
}
```

Một `RuntimeException` do bug có thể xuất hiện trên mọi bản ghi rồi được “cách ly” như dữ liệu xấu, khiến báo cáo thiếu cả ngày nhưng pipeline vẫn xanh. Hãy phân định **known data errors** và **unexpected system errors**; việc xử lý lỗi không được biến sai lệch hệ thống thành thành công giả.

## 13. Quarantine, DLQ và trạng thái của một bản ghi lỗi

**Quarantine** là khu vực lưu tham chiếu hoặc bản sao có kiểm soát của record chưa đủ điều kiện đi tiếp; **dead-letter queue (DLQ)** là một cơ chế cụ thể để chuyển message xử lý thất bại sang luồng chuyên dụng. Cả hai cần gắn với một **quy trình xử lý, bảo mật và khôi phục**, không chỉ một thư mục hoặc topic có tên “errors”.

Một state machine có thể là:

```mermaid
flowchart TD
    N["RECEIVED"] --> V{"Parse / validate"}
    V -->|Pass| P["PROCESSING"]
    V -->|Lỗi dữ liệu đã biết| Q["QUARANTINED"]
    P -->|Dependency tạm lỗi| R["RETRY_PENDING"]
    R -->|Hết backoff, còn budget| P
    R -->|Hết budget| E["FAILED / ESCALATED"]
    P -->|Đã commit effect| S["COMPLETED"]
    Q -->|Sửa dữ liệu/rule và duyệt| B["READY_TO_REPROCESS"]
    B --> T["REPROCESSING"]
    T -->|Pass + commit mới hợp lệ| C["RESOLVED"]
    T -->|Vẫn lỗi| Q
```

### Bốn tình huống không được đánh đồng

| Trạng thái | Ý nghĩa | Có được coi “đã xử lý thành công” không? |
|---|---|---|
| `COMPLETED` | Đầu ra cần thiết đã commit theo hợp đồng | Có |
| `QUARANTINED` | Lỗi được ghi và bản ghi được giữ/có thể tìm lại | **Chỉ khi** chính sách cho phép bỏ ra khỏi báo cáo và báo cáo ghi rõ độ thiếu |
| `RETRY_PENDING` | Chờ cơ hội xử lý lại sau lỗi tạm thời | Không |
| `FAILED/ESCALATED` | Cần can thiệp hoặc dừng pipeline | Không |

Nếu báo cáo là doanh thu đầy đủ, **lưu một payment lỗi vào DLQ không biến payment đó thành “đã tính doanh thu”**. Cần cảnh báo, chặn publish hoặc công bố báo cáo partial với phạm vi minh bạch theo yêu cầu nghiệp vụ.

### Giao thức chuyển vào quarantine

Một luồng xử lý tốt cần:

1. Xác định mã lỗi và source locator khi record còn trong context của reader.
2. Ghi bền vững error envelope và **tham chiếu/bản gốc được bảo vệ**, đủ để sửa hoặc replay.
3. Xác nhận ghi quarantine đã thành công (hoặc transaction/message send đã được bảo đảm theo giao thức).
4. Chỉ ACK nguồn sau khi quyền sở hữu dữ liệu được chuyển an toàn và chính sách cho phép.
5. Theo dõi số bản ghi chờ, thời gian chờ và việc khôi phục; không để DLQ thành “nghĩa địa dữ liệu”.

Nếu ghi DLQ thất bại mà vẫn ACK nguồn, có thể **mất bản ghi lỗi**. Nếu DLQ gửi thành công nhưng ACK nguồn thất bại, message có thể được gửi DLQ lần nữa; cần `errorId` ổn định hoặc duplicate handling tương ứng.

### Một lỗi có thể được quan sát nhiều lần

Với `errorId` cố định theo `sourceVersion, recordPosition, errorCode, ruleVersion`, nhiều attempt có thể dùng chung một error row và tăng `observedAttempts`. Nhưng khi rule mới tạo **lỗi khác**, cần phân biệt lỗi ở lần reprocess mới với bản ghi lỗi cũ để giữ lịch sử kiểm toán.

## 14. Retry lỗi tạm thời nhưng không retry vô hạn dữ liệu xấu

Một chính sách retry cần xem **error class**, **operation**, **idempotency** và **deadline**.

| Tình huống | Retry cùng payload/rule? | Cách xử lý gợi ý |
|---|---|---|
| `INVALID_AMOUNT_FORMAT` | Không có ích | Quarantine và yêu cầu sửa nguồn/schema/rule |
| `REQUIRED_FIELD` | Không có ích | Reject/quarantine; không tự điền ID ngẫu nhiên |
| `CUSTOMER_NOT_FOUND` trong snapshot đúng | Thường không, trừ khi reference được cập nhật có chủ đích | Quarantine hoặc chờ reference theo hợp đồng |
| HTTP `429` | Có thể | Tôn trọng `Retry-After` và rate limit |
| HTTP `503`/network timeout | Có thể | Exponential backoff + jitter + budget |
| Database deadlock/serialization failure | Có thể | Retry transaction hoàn chỉnh nếu thao tác an toàn |
| Crash worker | Replay theo checkpoint | Giữ idempotent sink và source position |
| `NullPointerException` do bug | Không retry mù quáng | Fail job, điều tra/fix build |
| Commit response bị mất | Không biết commit đã xảy ra chưa | Kiểm tra trạng thái/idempotency key, không cộng delta mới tùy ý |

### Timeout của một attempt khác tổng deadline

`connectTimeout=2s`, `readTimeout=5s` và `retry=5` không nói tổng thời gian job bị giữ là 5 giây. Một **overall deadline** cần tính cả request, backoff, scheduling, queue và thời gian còn lại.

Một dạng exponential backoff minh họa:

\[
d_n=\min(d_{\max},d_0 2^n),
\qquad
\mathrm{sleep}_n\sim U(0,d_n)
\]

trong đó `U` là chọn ngẫu nhiên trong khoảng có giới hạn (*full jitter*). Đặt `maxAttempts`, retry budget và tôn trọng phản hồi của dependency; **mỗi lần retry lại là một request cần đi qua limiter**.

### Chọn phạm vi retry

- **Record retry** khi lỗi chỉ ảnh hưởng một record và trạng thái của nó có thể xử lý độc lập.
- **Task/chunk retry** khi đọc file, checkpoint hoặc worker lỗi; có `chunkId` ổn định và partial commit chống trùng.
- **Whole-job retry** khi đầu ra không thể công bố nhất quán từ các partial; phải kiểm soát report version.
- **Manual reprocess** khi dữ liệu/rule cần sửa; lưu nguyên nhân và ticket/approval thích hợp.

Đừng chuyển từ retry record sang retry toàn job nếu nó làm tăng khối lượng HTTP với dependency hàng nghìn lần mà không có lý do phục hồi.

## 15. Tái hiện lỗi cũ khác xử lý lại bằng quy tắc mới

Cùng một record có thể được chạy theo ba mục tiêu:

| Chế độ | Input | Quy tắc/config/reference | Mục tiêu |
|---|---|---|---|
| **Reproduce** | Chính xác source version cũ | Chính xác phiên bản đã gây lỗi | Chứng minh lỗi và nguyên nhân |
| **Repair/reprocess** | Input đã sửa hoặc overlay có phê duyệt | Rule version đã chọn cho lần sửa | Tạo kết quả hợp lệ mới |
| **Rebuild/backfill** | Snapshot nguồn được chốt lại | Một bộ version mới nhất quán cho cả kỳ | Dựng lại kết quả/report version |

### Reproduce phải giữ những gì?

Một lần tái hiện lý tưởng có manifest:

```text
sourceSnapshotId=payments-20261129-v3
sourceId=payments-2026-11-29.csv
sourceObjectGeneration=object-version-123
position=physicalLine:3
schemaVersion=payment-csv/1
ruleId=payment.amount.decimal2
ruleVersion=payment-validation/3.2.0
pipelineBuild=data-processing/2026.11.29.1
configVersion=config-7a41
referenceSnapshot=customers-snapshot-20261129
timezone=UTC
```

Nếu chạy lại với rule 3.3.0 cho phép format khác, việc record **không còn lỗi** là bằng chứng có thay đổi hành vi, **không** phải bằng chứng log cũ sai.

### Reprocess phải có danh tính phiên bản mới

Ví dụ dòng 3 được nhà cung cấp sửa từ `amountUsd="NaN"` thành `amountUsd="30.00"`. Nếu file nguồn được ghi đè nhưng vẫn gọi là `batch-v3`, hệ thống mất khả năng xác minh đã xử lý đúng bản nào.

Phương án an toàn là:

```text
sourceVersion=batch-v3  → original, lỗi
sourceVersion=batch-v4  → corrected value, có provenance
reportVersion=report-v2 → rebuild hoặc correction theo hợp đồng
```

Bản ghi lỗi cũ có thể chuyển trạng thái `RESOLVED` và tham chiếu `reprocessJobId`, nhưng không xóa lịch sử lỗi hoặc sửa source locator thành phiên bản mới như thể lỗi chưa từng xảy ra.

### Tránh “mix version” trong cùng báo cáo

Nếu một nửa partition chạy `rule-v1` và nửa còn lại chạy `rule-v2`, kết quả tổng có thể không đối soát được với một chính sách nhất quán. Khi backfill, cần chốt rule/build/config/reference cho **toàn bộ reportVersion**, hoặc ghi rõ cách phân đoạn version trong một giao thức chuyển đổi được chấp nhận.

## 16. Kho lỗi có cấu trúc: ví dụ SQL

Đối với batch hoặc một dịch vụ quản lý incident, có thể lưu error envelope trong bảng riêng. Ví dụ PostgreSQL:

```sql
CREATE TABLE processing_errors (
    error_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_version TEXT NOT NULL,
    source_locator JSONB NOT NULL,
    stage TEXT NOT NULL,
    field_name TEXT,
    error_code TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    schema_version TEXT,
    safe_reason TEXT NOT NULL,
    disposition TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    observed_attempts BIGINT NOT NULL DEFAULT 1,
    resolved_by_job_id TEXT
);

CREATE INDEX errors_by_source_position
ON processing_errors (
    source_id, source_version, error_code
);

CREATE INDEX errors_by_job_rule
ON processing_errors (
    job_id, rule_version, stage
);
```

Nếu retry cùng sự cố, có thể cập nhật `last_seen_at` và `observed_attempts` **không tạo thêm một business effect**:

```sql
INSERT INTO processing_errors (
    error_id, job_id, source_id, source_version,
    source_locator, stage, field_name, error_code,
    rule_version, schema_version, safe_reason, disposition
)
VALUES (
    :error_id, :job_id, :source_id, :source_version,
    :source_locator, :stage, :field_name, :error_code,
    :rule_version, :schema_version, :safe_reason, :disposition
)
ON CONFLICT (error_id)
DO UPDATE SET
    last_seen_at = now(),
    observed_attempts =
        processing_errors.observed_attempts + 1;
```

Đoạn trên là **mẫu minh họa**: placeholder `:parameter` phải được bind bằng prepared statement; `observed_attempts` đang đếm **lượt ghi lỗi được hệ lưu nhận**, không nhất thiết bằng mọi handler attempt. Với retries đồng thời và transaction không chắc chắn, cần thêm ID quan sát hoặc idempotent update nếu chính chỉ số attempt cũng phải chính xác.

### Thiết kế truy vấn điều tra

Một truy vấn để xem lỗi theo quy tắc trong một job:

```sql
SELECT
    rule_version,
    stage,
    error_code,
    COUNT(*) AS distinct_error_records,
    SUM(observed_attempts) AS observed_error_writes
FROM processing_errors
WHERE job_id = :job_id
GROUP BY rule_version, stage, error_code
ORDER BY distinct_error_records DESC;
```

**Không dùng duy nhất số row trong error store để suy ra số bản ghi bị mất**: một record có thể tạo nhiều loại lỗi ở những rule khác nhau, một lỗi có thể được retry nhiều lần, hoặc error store có thể được dọn theo retention.

## 17. Batch: ghi lỗi song song nhưng không mất bối cảnh nguồn

Trong batch lớn, nhiều worker có thể xử lý chunk khác nhau:

```mermaid
flowchart LR
    S[(Immutable input snapshot)] --> C["Split chunk/range"]
    C --> W1["Worker A"]
    C --> W2["Worker B"]
    W1 --> P["Partial SUM/COUNT + error manifest"]
    W2 --> P
    P --> V["Reconcile every chunk"]
    V --> ST[(Versioned staging)]
    ST --> PUB["Publish theo quality policy"]
```

Mỗi partial nên mang:

```text
jobId
sourceSnapshotId
chunkId / partitionId / exact input range
attemptId / routingEpoch
ruleVersion / schemaVersion / configVersion
recordsRead / recordsValid / recordsRejected / recordsFiltered
partialStatsByGroup
errorManifestId / checksum
```

### Đối soát trước publish

Nếu mọi input row thuộc đúng một chunk:

\[
\mathrm{recordsRead}
=\sum_{\mathrm{chunks}}\mathrm{chunkRecordsRead}.
\]

Với record-level policy xác định, và mỗi record được phân loại một lần:

\[
\mathrm{recordsRead}
=\mathrm{recordsValid}+\mathrm{recordsRejected}.
\]

Tiếp theo:

\[
\mathrm{recordsValid}
=\mathrm{recordsPaid}+\mathrm{recordsFilteredOther},
\]

\[
\sum_{\mathrm{groups}}\mathrm{groupCount}
=\mathrm{recordsPaid}.
\]

Các phương trình **phụ thuộc hợp đồng**: nếu có dedup, một-nhiều join, correction hoặc sự kiện không phải payment, cần thêm các tầng đếm thích hợp.

### Worker retry không nhân đôi manifest

`chunkId=C-07` có attempt A, B và C sau lỗi. Coordinator phải nhận **một** partial hợp lệ/chunk, cùng error manifest tương ứng; không cộng ba lần `recordsRejected` hoặc `SUM` chỉ vì ba attempt đều ghi staging.

Một mô hình an toàn là staging theo `(jobId,chunkId,attemptId)` rồi **chọn winner atomically**, sau đó mới publish manifest cuối. Nếu lỗi xảy ra sau publish, job mới có report version khác hoặc giao thức overwrite tuyệt đối, không cộng vô điều kiện vào kết quả đã công bố.

### Ngưỡng chất lượng có thể chặn publish

Ví dụ batch 100.000 payment có 5.000 record lỗi (5%). Ngay cả khi 95.000 record khác đã tính xong, báo cáo không đương nhiên là “hoàn tất”; cần một `qualityPolicyVersion` nói rõ:

- Ngưỡng reject tối đa và theo loại mã lỗi.
- Những mã lỗi **bắt buộc fail** dù chỉ một record.
- Có được công bố số liệu partial hay không, có gắn completeness flag không.
- Deadline xử lý correction, quyền phê duyệt và cách phát hành lại version.

**Tỷ lệ lỗi nhỏ vẫn có thể có tác động lớn:** một payment giá trị cao bị sai amount có thể làm báo cáo tiền tệ thiếu nghiêm trọng, dù tỷ lệ record error thấp.

## 18. Streaming: offset, ACK, checkpoint và lỗi dữ liệu

Một consumer streaming thường có ít nhất ba trạng thái:

1. **Source position:** topic/partition/offset, hoặc checkpoint của luồng.
2. **Processing state:** keyed state, window state, cache/dedup/retry metadata.
3. **Sink state:** những output/error record thực sự đã commit.

Nếu record lỗi được chuyển vào DLQ rồi source offset được ACK trước khi DLQ ghi bền vững, sự cố có thể làm **mất quyền truy xuất** record đó. Nếu sink nhận rồi source chưa ACK, record có thể được phát lại và cần idempotency.

```text
Source offset 125048
   ↓
Parse không hợp lệ
   ↓
Ghi error envelope + nguồn có thể tìm lại
   ↓
Chờ durable DLQ/quarantine commit
   ↓
ACK/checkpoint offset theo policy
```

**Không trộn vị trí broker với danh tính sự kiện:** offset khác nhau có thể chứa cùng `eventId` vì replay hoặc producer gửi trùng; ngược lại cùng event có thể được chuyển sang topic khác có offset mới. Dedup effect cần khóa phù hợp nghiệp vụ.

### Poison event trên một partition

Nếu một event sai schema luôn khiến consumer crash, partition có thể bị kẹt. Một chính sách có thể:

- Dừng và cảnh báo nếu mọi event đều bắt buộc đạt chuẩn.
- Chuyển event sai sang DLQ có kiểm chứng bền vững rồi tiến offset.
- Tạm dừng partition để điều tra khi lỗi có khả năng là schema drift toàn hệ.

Không auto-skip event mà không có dấu vết/error locator; không retry vĩnh viễn cùng payload và rule nếu lỗi là permanent.

### Async enrichment

Một event có source offset A có thể hoàn thành enrichment sau event ở offset B. Error envelope của A phải giữ **original source locator** và event time, không đổi thành vị trí của callback hoặc request vừa hoàn thành. Nếu engine cần thứ tự per-key, giải pháp phải giữ sequence/version ở tầng state, không lấy completion order làm nguồn sự thật.

## 19. Event time và window: lỗi timestamp là lỗi định tuyến

Trong cửa sổ tumbling 5 phút theo event time:

```text
10:00:00 <= eventTime < 10:05:00 → window [10:00,10:05)
10:05:00 <= eventTime < 10:10:00 → window [10:05,10:10)
```

Nếu `eventTime="not-a-time"`, pipeline **không biết cửa sổ nghiệp vụ nào** chứa event. Không tự thay bằng `Instant.now()` để “cho event đi tiếp”, trừ khi có một hợp đồng fallback công khai; nếu không, doanh thu có thể bị dịch sang ngày/cửa sổ sai.

### Lỗi event time và late event là hai loại khác nhau

| Tình huống | Bản chất | Cần ghi gì? |
|---|---|---|
| Timestamp không parse được | Dữ liệu/schema không hợp lệ | `INVALID_EVENT_TIME`, original location, ruleVersion |
| Timestamp hợp lệ nhưng quá cũ so với watermark/policy | Event đến muộn | `EVENT_TOO_LATE` hoặc disposition chuyên dụng, window và watermark context |
| Timestamp hợp lệ nhưng vượt future-skew limit | Vi phạm quy tắc business time | `EVENT_TIME_OUT_OF_RANGE`, clock policy/version |
| Lookup xong sau window end | Trễ xử lý phụ thuộc | Original eventTime + elapsed/enrichment stage và late policy |
| Window state đã bị TTL xóa | Recovery/state lifecycle | `WINDOW_STATE_EXPIRED` và window/cleanup version |

Ví dụ payment có `eventTime=10:04` nhưng làm giàu hoàn tất lúc 10:08; event vẫn thuộc `[10:00,10:05)`. Nếu window đã phát, cần chính sách late update/retraction, side output hoặc backfill. Watermark **không** tự khử trùng lặp hoặc biến một event sai timestamp thành hợp lệ.

### Đưa version cửa sổ vào provenance

Error envelope có thể bổ sung:

```text
windowDefinition=event-time-5m-utc-v2
windowStart=2026-11-29T10:00:00Z
windowEnd=2026-11-29T10:05:00Z
watermarkAtDecision=2026-11-29T10:07:00Z
allowedLateness=2m
latePolicyVersion=late-events/1
```

Các giá trị trên phải là **observed/stored context ở thời điểm ra quyết định**, không tái tính từ watermark hiện tại sau một tuần để biện minh cho lỗi cũ.

## 20. CDC, sửa dữ liệu và trách nhiệm của bản ghi lỗi

Trong nguồn CDC, một payment có thể có nhiều revision:

```text
p-01 rev=1: c-01, PAID, 100.00
p-01 rev=2: c-01, PAID, 120.00
p-01 rev=3: c-02, PAID, 120.00
```

Nếu revision 2 có payload sai định dạng, không thể đơn giản **bỏ rev 2 rồi áp rev 3** trừ khi hợp đồng CDC bảo đảm rev 3 chứa một **after image đầy đủ** và có thể xác định state hiện hành độc lập. Với partial updates, thiếu revision có thể làm state sai.

### Cần ghi những trường nào?

- `sourceTable`, primary key/`paymentId` và `operation` (INSERT/UPDATE/DELETE).
- `changeId`, transaction/log position và sequence/revision.
- `beforeImageRef/afterImageRef` có quyền truy cập phù hợp.
- `currentAppliedRevision` trong state nếu biết.
- `ruleVersion` đã quyết định reject.
- `disposition`: chờ gap, quarantine, resnapshot hay fail partition.

### Khi sửa amount hoặc customer

Nếu đã áp rev 1 vào báo cáo rồi rev 2 sửa amount, việc recovery đúng có thể là:

```text
retract(c-01, amount=100, count=1)
add(c-01, amount=120, count=1)
```

Nếu rev 3 chuyển customer:

```text
retract(c-01, amount=120, count=1)
add(c-02, amount=120, count=1)
```

**Không** cộng tất cả revision như ba payment mới. Phải ghi đủ identity/version để biết đóng góp cũ cần rút, kể cả khi event đầu tiên đã được xử lý trước nhiều ngày.

## 21. Lỗi trong join và xử lý phân tán cần thêm lineage

Một lỗi không nhất thiết thuộc riêng một row nguồn. Ví dụ:

- `JOIN_CARDINALITY_VIOLATION`: một payment khớp hai profile, trong khi hợp đồng yêu cầu một.
- `REFERENCE_VERSION_MISSING`: không tìm được snapshot khách hàng ứng với event time.
- `PARTIAL_MERGE_CONFLICT`: cùng `chunkId` có hai attempt cho checksum khác nhau.
- `SHUFFLE_PARTITION_CORRUPT`: dữ liệu trao đổi giữa worker bị lỗi checksum.
- `SINK_COMMIT_UNCERTAIN`: không biết báo cáo đã được ghi hay chưa.

Lúc này error context có thể gồm:

```text
jobId / stageId / taskId / attemptId
sourceSnapshotId / inputPartitions / inputRanges
sourcePrimaryLocator / referenceSnapshotId / referenceKey
joinRuleVersion / groupKey / windowStart
partialId / partialChecksum / routingEpoch
sinkTransactionId / reportVersion / commitStatus
```

### Với join cardinality

Nếu payment `p-01` từ file version V dòng 17 khớp hai profile cùng customer key trong snapshot R, điều tra cần **cả p-01 locator và reference version R**. Chỉ ghi `customerId=c-01` không đủ nếu reference thay đổi sau đó.

Nếu join output có 100 nghìn hàng, không thể nhét toàn bộ lineage vào một log string. Dùng danh tính input-range, reference snapshot, checksum hoặc bảng lineage riêng; một record lỗi tham chiếu tới chúng.

### Với partial aggregation

Một worker có thể thử lại chunk sau crash. Nếu bản lỗi `INVALID_AMOUNT_FORMAT` được đếm trong error manifest của **cả attempt A và B**, coordinator không được tính thành hai record dữ liệu xấu. Chọn một attempt hợp lệ cho mỗi chunk rồi đối soát:

```text
Input chunk C-07:
  1 logical record INVALID_AMOUNT_FORMAT

Attempt A:
  errors=1, failed before final commit
Attempt B:
  errors=1, committed manifest

Final accepted error count for C-07 = 1
```

Lỗi được **quan sát hai lần**, nhưng chỉ **một record nguồn** vi phạm. Thống kê attempts/error-write count và distinct rejected source records phải được lưu riêng.

## 22. Bảo mật dữ liệu trong log, DLQ và error store

Một error record chi tiết vẫn phải tuân thủ nguyên tắc **thu thập tối thiểu**:

- Không ghi nguyên raw payment line nếu có PAN, email, số điện thoại, địa chỉ, access token hoặc thông tin định danh nhạy cảm.
- Không in HTTP Authorization header, cookie, connection string có mật khẩu hoặc toàn bộ response chứa dữ liệu khách hàng.
- Phân quyền truy cập `quarantineRawRef` riêng với dashboard error summary.
- Nếu giữ bản gốc để sửa, mã hóa theo cơ chế tổ chức và áp retention/audit phù hợp.
- Không coi SHA-256 của một trường ít giá trị (ví dụ phone hoặc ZIP) là ẩn danh hoàn toàn; có thể bị đoán bằng dictionary.
- Tránh đưa `recordId` hoặc `customerId` làm **metric label** phổ biến: gây cardinality rất lớn và có thể rò thông tin.
- Stack trace/exception cause chỉ lưu trong kênh bảo mật phù hợp, với bộ lọc secrets và thời hạn giữ.

### Một ví dụ log có cấu trúc, đã giảm dữ liệu

```json
{
  "level": "WARN",
  "jobId": "payments-daily-20261129",
  "errorId": "err:batch-v3:row-3:INVALID_AMOUNT_FORMAT:rules-3.2.0",
  "stage": "parse",
  "errorCode": "INVALID_AMOUNT_FORMAT",
  "field": "amountUsd",
  "sourceId": "payments-2026-11-29.csv",
  "sourceVersion": "batch-v3",
  "physicalLine": 3,
  "ruleVersion": "payment-validation/3.2.0",
  "disposition": "QUARANTINED"
}
```

Log này giúp định tuyến điều tra **không** phát tán nguyên raw row. Nếu tên file/source ID cũng nhạy cảm, dùng alias/ID được kiểm soát. Khi cần truy cập bản gốc, hệ điều tra đi qua kho và cơ chế quyền riêng.

## 23. Metrics và cảnh báo: đếm nguyên nhân, không chỉ số exception

| Metric | Ý nghĩa |
|---|---|
| `recordsRead` | Số record logic đã đọc |
| `recordsValidated` | Số record qua parse và validate |
| `recordsRejectedDistinct` | Số record nguồn lỗi được công nhận trong phiên bản job |
| `errorsObservedAttempts` | Số lần handler quan sát/ghi lỗi, kể cả retry |
| `errorCountByCode` | Phân bố mã lỗi; nên gắn stage/ruleVersion |
| `errorRateBySourceVersion` | Có schema drift tại một source snapshot không? |
| `quarantineBacklog` / `quarantineOldestAge` | Có lỗi cần sửa đang tồn đọng không? |
| `retryAttemptsByDependency` | Retry có đang khuếch đại tải không? |
| `DLQPublishFailure` | Bản ghi lỗi có nguy cơ mất khi chuyển tuyến |
| `reprocessSuccessRate` | Tỷ lệ record đã sửa và áp dụng thành công |
| `ruleVersionMismatch` | Các worker có dùng rule/config khác nhau không? |
| `sourceLocatorMissing` | Lỗi không có đủ vị trí để replay |
| `recordCoverageMismatch` | Read/valid/rejected/group count không khớp |
| `sinkCommitUncertain` | Chưa thể khẳng định effect đã commit hay chưa |

**Metric label nên có cardinality thấp:** `errorCode`, `stage`, `ruleVersion`, `sourceType` và nhóm job được kiểm soát. `eventId`/`sourceUri` dài/hàng triệu giá trị nên nằm trong log/tracing/error store có truy vấn, không là nhãn cho mọi time series.

### Alert theo mẫu lỗi, không chỉ tổng số lỗi

- **Bùng nổ lỗi schema** sau deploy mới: so `INVALID_STATUS` hay `CSV_COLUMN_COUNT` theo `pipelineBuild` và `sourceVersion`.
- **Gia tăng lỗi tham chiếu** khi một snapshot customer bị thiếu: so `REFERENCE_NOT_FOUND` theo reference version.
- **Tăng retry/timeout** nhưng số data-quality error không đổi: nghi dependency hoặc queue, không sửa raw payment.
- **DLQ backlog quá hạn**: không đủ chỉ lưu rồi quên.
- **Output được publish khi completeness thấp**: đây là lỗi kết quả nghiệp vụ, thường quan trọng hơn chỉ số throughput.

### Giữ chứng cứ cho RCA

Một incident cần liên kết `errorCode`, tập lỗi nguồn, thời điểm deploy, rule/config/reference snapshot, metrics, trace và hành động reprocess. RCA có thể xác nhận sau; không nên sửa nguyên error record để xóa dấu vết của bản rule cũ.

## 24. Ma trận kiểm thử ghi lỗi và khôi phục

| Ca | Input/hành vi | Kỳ vọng |
|---|---|---|
| Không có row | Batch rỗng | 0 lỗi, 0 nhóm, không tạo locator giả |
| CSV thiếu cột | Chỉ có 4 field | `CSV_COLUMN_COUNT` và đúng source version/line |
| CSV có cột rỗng | `customerId=""` | `REQUIRED_FIELD`, không mất vị trí |
| Tiền không parse được | `NaN` | `INVALID_AMOUNT_FORMAT`, không cộng vào SUM |
| Tiền âm | `-1.00` | `NEGATIVE_AMOUNT` và field `amountUsd` |
| Timestamp sai | `not-a-time` | `INVALID_EVENT_TIME`, không tự gán `Instant.now()` |
| Trạng thái không hợp lệ | `UNKNOWN` | `INVALID_STATUS`, không ngầm coi PENDING |
| Bản ghi PENDING hợp lệ | Đúng schema, khác PAID | Valid rồi filter; không ghi error |
| Quoted multiline CSV | Một record dài 2 physical lines | Reader giữ logical record index và start physical line đúng |
| UTF-8 đa byte | Giá trị chứa tiếng Việt | Byte offset không lấy từ `String.length()` |
| File ghi đè | Cùng path, object version khác | Error locator vẫn truy xuất đúng bản đã đọc |
| Nén gzip | Record nằm giữa stream nén | Locator theo khả năng parser, không bịa random-access offset |
| Message broker retry | Cùng topic/partition/offset được phát lại | Error ID ổn định, attempt count tách riêng |
| Retry tạo offset mới | Cùng eventId ở topic khác | Nhận diện event nghiệp vụ, không chỉ offset |
| Cùng rule nhưng config đổi | Threshold khác | Config/version trong error context khác |
| Rule mới cho phép giá trị cũ | Reprocess version mới | Ghi kết quả mới và liên kết lỗi cũ, không xóa lịch sử |
| Bản ghi nguồn được sửa | Source version tăng | Locator/version mới, báo cáo mới có provenance |
| HTTP 503 | Lỗi phụ thuộc tạm thời | Retry trong budget, không quarantine thành `INVALID_AMOUNT` |
| Poison message lặp | Permanent data error | Quarantine/stop theo policy, không retry vô hạn |
| DLQ ghi thất bại | Error record chưa bền vững | Không ACK nguồn như đã chuyển thành công |
| DB commit response mất | Không chắc đã ghi | Retry cùng idempotency key/kiểm tra trạng thái |
| Hai task cùng chunk | Speculation/retry | Một manifest/error count được công nhận/chunk |
| Join profile version sai | Một payment khớp nhiều reference | Ghi cả input và reference locator, không nhân bản tiền |
| Event time hợp lệ nhưng late | Đến sau watermark | Áp late policy; không gắn `INVALID_EVENT_TIME` |
| CDC revision đến sai thứ tự | rev 3 trước rev 2 | Không ghi đè state mới bằng revision cũ |
| Crash sau quarantine trước ACK | Source replay | Không tạo thêm record lỗi logic hoặc bỏ mất record |
| Batch 100% parse error | Schema drift | Fail/alert theo quality policy, không publish success giả |
| Field nhạy cảm ở raw row | API trả lỗi chứa token | Log safe reason, không rò token |
| Không đủ source version | Chỉ có filename | Phát hiện `LOCATOR_INCOMPLETE`, không tuyên bố replay chắc chắn |

### Kiểm thử deterministic

Để kiểm tra error envelope, dùng bộ input nhỏ như mục 10 và cố định `SOURCE_VERSION`, `RULE_VERSION`. So **errorCode, stage, field, line** và số lỗi, không so timestamp động từng mili giây. Với mã tạo timestamp/error ID từ clock, dùng fake clock hoặc clock injection trong unit test.

### Kiểm thử tái hiện

```text
originalError = run(sourceVersion=V3, ruleVersion=R3)
assert originalError.code == INVALID_AMOUNT_FORMAT
assert originalError.locator points to V3 row 3

reproducedError = rerun(exactSnapshot=V3, exactRules=R3)
assert same logical cause and source location

repairedResult = rerun(correctedSnapshot=V4, ruleVersion=R4)
assert repairedResult matches new agreed business oracle
assert original error history still exists
```

Đây là **pseudocode kiểm thử**. Nếu rule phụ thuộc reference snapshot, timezone, ngày hiện tại hoặc non-deterministic input, phải cố định các đầu vào đó để kỳ vọng replay là deterministic.

## 25. Quy trình điều tra và sửa lỗi có khả năng kiểm toán

1. **Đánh giá phạm vi ảnh hưởng:** lỗi chỉ thuộc vài record, một file, toàn stage hay sink? Báo cáo đã publish chưa?
2. **Tạm dừng hành động nguy hiểm:** chặn publish version mới nếu chưa biết tính đầy đủ; không xóa source/marker để “chạy lại từ đầu” tùy tiện.
3. **Phân loại lỗi:** mã ổn định, stage, transient/permanent, data error hay system failure, retryability và deadline.
4. **Tìm bản ghi chính xác:** dùng source URI/object generation/topic partition-offset/log position, record ID, schema version.
5. **Khôi phục bối cảnh xử lý:** rule/build/config/reference snapshot, timezone, window definition, job/attempt/checkpoint.
6. **Tái hiện có kiểm soát:** chạy lại nguồn và rule cũ trong môi trường cô lập để xác nhận lỗi; không thay nguồn trước khi giữ chứng cứ.
7. **Chọn cách sửa:** correction dữ liệu, cập nhật schema/rule, bổ sung reference, retry dependency hoặc rollback code.
8. **Tạo version mới:** nguồn/config/rule/report được đánh dấu rõ; giữ liên kết tới errorId và ticket/approval.
9. **Reprocess ở staging:** không ghi cộng delta trùng vào báo cáo đã publish; giữ idempotency và source ownership.
10. **Đối soát:** records read/valid/rejected/filtered, hiệu lực theo eventId, `SUM/COUNT` theo khóa và số dòng quarantine còn lại.
11. **Publish an toàn:** atomic version/manifest hoặc transaction theo hợp đồng; tránh cung cấp cho consumer báo cáo nửa vời.
12. **Đóng incident bằng chứng:** ghi resolution, `reprocessJobId`, root cause đã xác nhận, version sửa và metric sau khắc phục.

### Ba câu hỏi trước khi chấp nhận một kết quả reprocess

**(1) Có sửa đúng record nguồn không?** Locator phải mở đúng phiên bản đã từng được đọc và phiên bản mới đã được phê duyệt.

**(2) Có biết rule nào đã xử lý không?** Nếu version/config/reference thay đổi, phải đối soát theo hợp đồng của phiên bản kết quả mới.

**(3) Có tránh mất hoặc nhân đôi effect không?** Phải chứng minh record đã sửa đóng góp đúng số lần, cùng với các record vốn đã hợp lệ.

Nếu chưa trả lời được ba câu hỏi này, việc retry thành công về mặt kỹ thuật vẫn chưa đủ để kết luận báo cáo đã được khôi phục.

## 26. Bài tập vận dụng

**Bài 1 — Thiết kế error envelope.** Một file CSV có lỗi `amountUsd="NaN"` ở logical record thứ 125, nhưng record bắt đầu ở dòng vật lý 130 vì trước đó có quoted multiline. Hãy liệt kê các trường source locator, error code, field, schema/rule version và safe reason; giải thích vì sao `line=125` có thể sai.

**Bài 2 — Version và replay.** Một payment hợp lệ dưới `rule-v1` nhưng bị từ chối dưới `rule-v2` do yêu cầu chính xác hai chữ số thập phân. Hãy mô tả cách tái hiện lỗi bằng rule-v2, cách so sánh với rule-v1 và vì sao chỉ lưu `appVersion=latest` không đủ.

**Bài 3 — Java 17.** Chạy `ErrorProvenanceExample`. Thay đổi dòng 8 từ `-1.00` thành `1.00`, đặt `SOURCE_VERSION=batch-v4` rồi cập nhật kỳ vọng. Chứng minh số valid/rejected/paid và `SUM/COUNT` thay đổi đúng; giữ error history cũ ở một kho riêng (mô tả giao thức, không cần sửa source thật).

**Bài 4 — Các kiểu vị trí.** So sánh source locator của CSV UTF-8 có newline trong quotes, file Parquet có row group, Kafka có partition/offset và CDC có transaction log position. Trường nào đủ để tìm lại đúng record khi nguồn đã bị overwrite hoặc broker đã hết retention?

**Bài 5 — Phân loại lỗi.** Cho các tình huống HTTP `429`, `503`, `404`, `INVALID_AMOUNT_FORMAT`, `SINK_COMMIT_UNCERTAIN` và `NullPointerException`. Thiết kế bảng retry/quarantine/fail/escalate với lý do, deadline và yêu cầu idempotency.

**Bài 6 — DLQ và ACK.** Consumer nhận message lỗi ở offset 500. DLQ đã nhận message nhưng ACK source thất bại; lần xử lý sau consumer gửi lỗi đó lần nữa. Thiết kế `errorId` và kho error log để không tăng số **record lỗi logic** lên hai, đồng thời vẫn giữ số attempt thực tế.

**Bài 7 — Streaming window.** Một sự kiện có `eventTime=10:04` được làm giàu xong lúc 10:08; cửa sổ `[10:00,10:05)` đã phát. Hãy mô tả error/late context cần ghi nếu allowed lateness đã hết, rồi chọn chính sách correction hoặc backfill mà không gán event sang cửa sổ 10:05–10:10.

**Bài 8 — CDC correction.** Payment `p-01` rev1 `(c-01,100)`; rev2 amount 120 nhưng payload sai format, rev3 `(c-02,120)` có after image đầy đủ. Hãy phân tích khác biệt giữa CDC partial update và full after image, dữ liệu phiên bản cần giữ, và cách áp revision hợp lệ để không tăng `SUM` gấp đôi.

**Bài 9 — Quarantine và tính đầy đủ.** Một batch đọc 100.000 record: 500 lỗi parse, 2.000 PENDING hợp lệ, phần còn lại PAID. Viết phương trình đối soát, xác định `SUM(groupCount)` dự kiến và điều kiện để publish báo cáo là FULL hay PARTIAL. Nếu lỗi parse thuộc các giao dịch giá trị lớn, tại sao tỷ lệ lỗi 0,5% không đủ quyết định?

**Bài 10 — Xử lý phân tán.** Chunk `C-07` có một lỗi validation; attempt A và B đều ghi error manifest, nhưng chỉ B được commit. Hãy thiết kế manifest key/attempt winner và phương trình `recordsRejectedDistinct` để lỗi logic chỉ được tính một lần. Nếu kết quả merge từ attempt A vẫn được cộng vào tổng, hiện tượng nào xảy ra?

**Bài 11 — Bảo mật và quan sát.** Thiết kế bộ metric theo `errorCode/stage/ruleVersion` và một bản log an toàn có `errorId` để truy ngược nguồn. Giải thích vì sao không đưa `customerId`, raw card number hoặc access token vào metric label/log thường, và tại sao hash PII không mặc nhiên làm nó vô hại.

**Bài 12 — Fault injection.** Tạo bốn tình huống: lỗi trước ghi DLQ, DLQ đã commit nhưng source chưa ACK, DB tổng đã commit nhưng worker mất phản hồi, và report version ghi staging xong nhưng chưa publish. Chỉ rõ ai sở hữu công việc sau crash, nguồn sẽ replay ra sao và cách chứng minh không mất/nhân đôi đóng góp.

### Ghi nhớ

**Ghi lỗi có ích phải trả lời được ba câu hỏi: vì sao lỗi, bản ghi nằm ở đâu và quy tắc phiên bản nào đã quyết định kết quả.** Hãy mang provenance từ reader qua các stage, dùng mã lỗi có cấu trúc, source locator gắn phiên bản bất biến, rule/schema/config/reference context và disposition minh bạch. Phân biệt lỗi dữ liệu với lỗi hạ tầng để chọn quarantine hay retry; chỉ ACK/checkpoint sau khi dữ liệu hoặc trạng thái lỗi đã được giữ an toàn; lưu lịch sử khi reprocess bằng nguồn/rule mới. Với `DATA_PROCESSING`, kết quả khôi phục chỉ đáng tin khi số bản ghi và phép `SUM/COUNT` theo khóa vẫn đối soát được, không bỏ sót hay nhân đôi hiệu lực sau retry, replay và xử lý phân tán.
