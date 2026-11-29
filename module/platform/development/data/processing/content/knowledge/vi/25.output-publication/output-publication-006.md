# Dùng định danh lần chạy hoặc phiên bản kết quả để đối soát

> **Công bố đầu ra · DATA_PROCESSING** — Một pipeline xử lý dữ liệu có thể chạy mỗi giờ, được retry sau khi crash, được chạy bù cho dữ liệu đến muộn hoặc thay đổi định nghĩa nghiệp vụ. Nếu chỉ lưu một con số doanh thu cuối, rất khó biết **kết quả được tạo bởi lần chạy nào, từ tập nguồn nào, theo thuật toán nào và có nên thay thế kết quả đang hiển thị không**. Định danh lần chạy (*run ID*), định danh generation và phiên bản kết quả (*result version*) giúp tạo đường truy vết để **đối soát từ nguồn tới đầu ra**, nhận diện bản cũ, phát hiện tính toán khác thường và công bố có kiểm soát. Bài này thuộc module **DATA_PROCESSING**: chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections/Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý state, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **runId**, **attemptId**, **sourceSnapshot/offset**, **generation**, **resultVersion**, **eventId**, **mutationId** và **business version** theo đúng phạm vi.
2. Xây dựng một **hợp đồng công bố kết quả** có định danh báo cáo, phạm vi dữ liệu, thuật toán, reference snapshot, trạng thái, cửa sổ, group key, phiên bản và bằng chứng đối soát.
3. Kiểm tra tính **tái lập**: hai run trên cùng nguồn và hợp đồng phải cho cùng các nhóm, số dòng, số tiền và fingerprint chuẩn hóa.
4. So sánh hai run trên **snapshot khác nhau** để xác định thêm/xóa/thay đổi nhóm và lượng tiền chênh lệch, thay vì chỉ so tổng tiền.
5. Hiểu vì sao **runId mới không đồng nghĩa dữ liệu mới**, và vì sao **resultVersion cao hơn không tự chứng minh tính đúng**.
6. Công bố một generation bằng **staging → validation → READY → conditional publish**, giữ lịch sử mà không cộng lặp các generation.
7. Sử dụng Java 17, `record`, `BigDecimal`, `Stream API` và SHA-256 để mô phỏng ba run, chênh lệch một nhóm, phiên bản cập nhật và một yêu cầu publish cũ bị từ chối.
8. Xác định cách xử lý retry, node failure, checkpoint, replay, CDC, event-time window và late correction theo nguyên tắc idempotency/fencing.
9. Thiết lập phép đối soát theo nhiều lớp: **source coverage → parse/validate → dedup → filter → join → aggregate → sink → published view**.
10. Thiết kế metric, kiểm thử lỗi và runbook **GO/NO-GO** trước khi công bố.

## 2. Vấn đề: có ba báo cáo “đúng” nhưng đâu là bản đang sử dụng?

Giả sử hệ thống tính doanh thu thanh toán theo cửa sổ năm phút và khu vực.

- Run `R101` từ snapshot `S42` tạo generation `G1`: doanh thu **480.000 VND**.
- Run `R102` đọc lại **cùng S42**, cùng thuật toán và cùng bảng khách, tạo `G2`: doanh thu **480.000 VND**.
- Sau đó nguồn được sửa một giao dịch trong snapshot `S43`; run `R103` tính lại thành `G3`: doanh thu **485.000 VND**.

Một bảng lịch sử có thể chứa:

| runId | generation | sourceSnapshot | KPI revenue | Trạng thái |
|---|---|---|---:|---|
| R101 | G1 | S42 | 480000 | Đã từng công bố |
| R102 | G2 | S42 | 480000 | Bản tái tính tương đương |
| R103 | G3 | S43 | 485000 | Bản hiện hành |

**Doanh thu hiện hành là 485.000 VND**, không phải:

\[
480000+480000+485000=1445000\ \text{VND}.
\]

Ba dòng là **ba lần tạo ra ảnh chụp của cùng một báo cáo/phạm vi logic**, không phải ba nhóm giao dịch độc lập để cộng. Một chỉ số về **khối lượng công việc đã xử lý** có thể đếm cả ba run; một chỉ số **doanh thu hiện hành** phải chọn đúng generation được công bố.

### 2.1. Ba câu hỏi phải trả lời riêng

1. **“Lần chạy nào tạo dữ liệu này?”** → `runId` và `attemptId`.
2. **“Bản dữ liệu nào đang có hiệu lực?”** → `publishedGeneration` và `resultVersion` trong phạm vi của nó.
3. **“Bản này có đúng với nguồn và hợp đồng không?”** → snapshot/offset, lineage, counters, checksum, đối soát theo group và business contract.

Không thể chỉ dùng một trường `version` không rõ phạm vi để thay cả ba.

## 3. Phân biệt các loại định danh và phiên bản

| Trường | Ví dụ | Định danh điều gì? | Không được dùng thay |
|---|---|---|---|
| `reportId` | `paid-revenue-5m-region` | Một sản phẩm dữ liệu/metric logic | runId |
| `runId` | `R103` | Một lần thực thi công việc theo bộ tham số được chốt | eventId; thế hệ report |
| `attemptId` | `P1#2` | Một lần thử của một logical partition/task trong run | runId; mutationId |
| `logicalPartitionId` | `P1` | Một phần phạm vi nguồn phải xử lý một lần về logic | workerId |
| `sourceSnapshot` | `S43` | Phiên bản tập dữ liệu nguồn | `processedAt` |
| `sourcePosition` | `topic-2/P0/offset=191` | Tiến độ đọc/replay theo partition | eventId nghiệp vụ |
| `eventId` | `orders:E10` | Một event logic, có thể được gửi lại | output result key |
| `businessVersion` | `O110/v3` | Trạng thái/phiên bản của thực thể nghiệp vụ | attempt number |
| `contractVersion` | `revenue-v2` | Ngữ nghĩa KPI, parser, filter, join, cửa sổ... | output generation |
| `referenceSnapshot` | `customers-R7` | Phiên bản dữ liệu được dùng khi làm giàu/join | ngày hệ thống |
| `generation` | `G3` | Một tập kết quả hoàn chỉnh, có thể công bố nguyên khối | nhiều lần phát event output |
| `resultKey` | `(metric,windowStart,region)` | Nhóm kết quả thuộc phạm vi metric | eventId |
| `resultVersion` | `v2` | Thứ tự cập nhật của **một resultKey trong một generation** theo quy ước bài | generation của cả báo cáo |
| `mutationId` | `G3:09h00:Nam:v2` | Một thông báo thay đổi cần áp dụng idempotent ở sink | random ID mới mỗi retry |
| `publishedGeneration` | `G3` | Con trỏ bản báo cáo hiện hành của `reportId` | SUM của lịch sử |

**Hợp đồng cần định nghĩa phạm vi tăng phiên bản.** Trong bài, `resultVersion` tăng **trong cùng `(reportId,generation,resultKey)`**. Phiên bản `v2` ở G1 không được so trực tiếp với `v1` ở G3 để quyết định generation nào “mới hơn”. Chọn generation phải theo **quy trình công bố có thẩm quyền**.

### 3.1. Run mới không phải event mới

Nếu `R102` chạy lại tập nguồn `S42` giống `R101`, nó có thể tạo **cùng giá trị ở mọi nhóm**. Không được tăng doanh thu chỉ vì `runId` khác.

### 3.2. Generation khác runId

Một run có thể tạo **một generation ứng viên**. Trong hệ thống khác, nhiều attempt hoặc run phối hợp tạo một generation; cũng có thể run thất bại **không tạo generation công bố**. Vì vậy không dựa vào công thức bắt buộc “mỗi run sinh một generation được công bố”.

### 3.3. Business version khác resultVersion

Một đơn `O101/v2` thay `O101/v1` có thể làm KPI tăng 20.000 VND. Đó là thay đổi **đầu vào**. Sau khi tính lại group, sink có thể nhận `resultVersion=3` của nhóm. Hai phiên bản liên hệ qua lineage nhưng **không cùng trục đếm**.

### 3.4. Epoch/fencing không phải resultVersion

Khi một worker mất quyền sở hữu partition, sink cần từ chối writer cũ theo **epoch/fencing token**. Một writer cũ có thể cố gửi một `resultVersion` lớn giả tạo; chỉ so số version mà không kiểm tra quyền commit sẽ không an toàn.

## 4. Chọn khóa để không làm mất grain của dữ liệu

Định danh run giúp truy vết, còn khóa nhóm giúp tính đúng:

```text
reportId       = paid-revenue-5m-region
generation     = G3
resultKey      = (windowStart=2026-11-01T09:00Z,
                  windowEnd=2026-11-01T09:05Z,
                  region=Nam)
resultVersion  = 1
orderCount     = 2
revenueVnd     = 175000
```

Một report nhiều khu vực phải giữ **mỗi nhóm một khóa**. Chỉ lưu `(runId,totalRevenue)` không thể chứng minh Bắc/Nam đúng, dù tổng bằng nhau.

### 4.1. Một resultKey không đủ nếu thiếu metric/contract

Khi ghi vào bảng có nhiều KPI, phải thêm `metricId`. Khi thay nghĩa KPI, cần `contractVersion`/generation. Nếu chỉ định danh bằng `(windowStart,region)` rồi ghi chồng `grossRevenue` lên `netRevenue`, kết quả có thể sai dù version tăng đều.

### 4.2. Khoảng thời gian nửa mở

Với tumbling window năm phút UTC:

```text
[09:00:00, 09:05:00)
[09:05:00, 09:10:00)
```

Một event đúng `09:05:00` thuộc cửa sổ **thứ hai**. Dùng `[start,end)` giúp không đếm event biên hai lần.

Nếu KPI theo ngày địa phương, `ZoneId` phải được chốt trong contract. Không đổi `UTC` thành `Asia/Ho_Chi_Minh` ở một phần worker rồi dùng cùng `resultKey`; các nhóm theo ngày có thể thay đổi.

### 4.3. Source position và eventId khác nhau

Cùng `E02` có thể xuất hiện ở hai vị trí nguồn vì producer gửi lặp:

```text
source P0:offset=1 → E02
source P1:offset=2 → E02 (duplicate cùng payload)
```

Đối soát **source coverage** phải ghi nhận **cả hai vị trí**, nhưng KPI chỉ có một đóng góp của `E02` theo hợp đồng dedup.

## 5. Đối soát theo các lớp, không chỉ so một tổng

Một pipeline có thể có nhiều điểm kiểm soát:

```mermaid
flowchart LR
    S["Source manifest<br/>partition/offset"] --> P["Parse + validate<br/>schema/invalid"]
    P --> D["Global dedup<br/>eventId/conflict"]
    D --> F["Filter business<br/>PAID"]
    F --> J["Join reference<br/>region/as-of"]
    J --> G["Group + aggregate<br/>window/region"]
    G --> T["Stage output<br/>runId/generation"]
    T --> R{"Reconcile<br/>counters + digest"}
    R -->|PASS| U["READY → publish CAS"]
    R -->|FAIL| X["BLOCKED/quarantine"]
    U --> V["Current view<br/>generation + version"]
```

### 5.1. Đối soát số bản ghi

Với thứ tự của ví dụ:

\[
\begin{aligned}
raw &= valid+invalid,\\
valid &= duplicate+unique,\\
unique &= filtered+paid,\\
paid &= unmatched+included,\\
\sum_{g}reportCount(g) &= included.
\end{aligned}
\]

Ở đây `duplicate` là bản trùng giữa các **vị trí nguồn**, còn `unique` là số event hợp lệ sau global dedup. `filtered` và `unmatched` không được vừa đếm là `included`, vừa thêm vào phương trình như một tập con. Với sliding windows, một event có thể đóng góp nhiều cửa sổ; phương trình `SUM(group counts)=included` cần đổi theo **số đóng góp hợp lệ**, không giữ nguyên máy móc.

### 5.2. Đối soát số tiền theo nhóm

Cần so từng `resultKey`:

- Group có xuất hiện đủ không?
- `count`, `sum` có đúng không?
- Có group được **thêm**, **xóa**, hoặc **thay đổi** giữa hai run không?
- Hai group có thay đổi ngược chiều khiến tổng toàn cục vẫn bằng nhau không?

Ví dụ sai phân nhóm:

```text
Run A: Bắc=200000, Nam=280000, tổng=480000
Run B: Bắc=180000, Nam=300000, tổng=480000

Tổng bằng nhau nhưng cả hai nhóm đã thay đổi.
```

Nếu business contract yêu cầu giữ vùng, `totalRevenue equal` không chứng minh hai run tương đương.

### 5.3. Đối soát nguồn và lineage

Một fingerprint của output giúp phát hiện khác biệt nhanh nhưng **không thay thế bằng chứng đọc đủ nguồn**. Cần ghi:

- `sourceSnapshotId` hoặc danh sách source ranges/manifest có checksum.
- `sourcePartitionExpected/Accepted`, offsets hoặc batch file count.
- `schema/algorithm/referenceSnapshot` và time zone/window policy.
- `raw,invalid,duplicate,filtered,unmatched,included`.
- `resultKey,groupCount,groupAmount` và digest canonical.
- `runId,generation,publicationState,publishedAt`.

Một nguồn thiếu bản ghi trị giá 100.000 và dư bản ghi khác cũng 100.000 vẫn có thể cho cùng tổng. Lineage/checksum/source coverage giúp phát hiện sai mà phép tổng đơn thuần bỏ qua.

## 6. Khi nào hai run được kỳ vọng cho kết quả giống hệt?

Hai run nên có kết quả ngữ nghĩa tương đương khi:

1. **Cùng input snapshot bất biến** (hoặc source log positions nhất quán).
2. **Cùng schema/parser/validation/dedup contract**.
3. **Cùng business filter và cách tính KPI**.
4. **Cùng reference snapshot hoặc temporal join semantics**.
5. **Cùng time basis, ZoneId, window boundaries**.
6. **Cùng quy tắc update/retraction, order, tie-break và xử lý null**.
7. **Cùng grain/groupKey và precision/rounding**.
8. **Cùng phạm vi output**, không trộn các generation.
9. **Không có side effect hoặc dữ liệu ngoài thay đổi không được version hóa**.
10. **Không có nguồn ngẫu nhiên không cố định** tác động vào kết quả.

Ví dụ không xác định được:

```java
// Không nên dùng để gán ngày nghiệp vụ trong một run tái lập:
LocalDate processingDate = LocalDate.now();

// Cần dùng event time + ZoneId theo contract:
LocalDate businessDate = occurredAt
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
```

**Mục tiêu:** runId khác vẫn có thể cho **cùng canonical result** nếu mọi điều kiện bất biến được giữ.

### 6.1. Tiền và số thực

Dùng `BigDecimal` hoặc integer đơn vị nhỏ nhất khi tính tiền. Nếu dùng `double`, phép cộng có thể không kết hợp **bit-for-bit** khi đổi thứ tự partition:

```java
double a = 1e16, b = -1e16, c = 1.0;
double left = (a + b) + c;  // thường 1.0
double right = a + (b + c); // thường 0.0
```

Đối soát với `double` cần tolerance và thuật toán số học tương thích. `BigDecimal` của tiền VND nguyên trong ví dụ không làm tròn giữa các partial, cho giá trị chính xác theo miền dữ liệu.

### 6.2. SHA-256 không thay kiểm chứng ngữ nghĩa

Hash canonical giúp so nhanh **cùng một biểu diễn đã chuẩn hóa**. Nó không chứng minh dữ liệu nguồn đã đầy đủ, thuật toán đúng hay reference snapshot hợp lệ. Một lỗi xử lý lặp lại nhất quán ở hai run vẫn có thể tạo **cùng hash sai**.

Để so hash đáng tin:

- Dùng thứ tự sort theo key xác định, không duyệt `HashMap` tùy ý.
- Chuẩn hóa đơn vị tiền, số chữ số, timestamp, encoding và null semantics.
- Xác định trường nào **thuộc ngữ nghĩa report**. `runId` thường **không** nằm trong digest nghiệp vụ so giữa hai run.
- Ghi phiên bản định dạng canonical/fingerprint để sau nâng cấp không so sai.
- Nếu dùng hash nội dung nguồn, phải tính trên bytes/manifest/version **thực**, không tự tạo chuỗi “S42” và coi là bằng chứng mật mã nguồn.

## 7. Tập kết quả nên có hai tầng: lịch sử và hiện hành

Một thiết kế dễ kiểm toán là:

```text
report_runs
  (runId, reportId, inputSnapshot, algorithmVersion,
   referenceSnapshot, status, startedAt, finishedAt, ...)

report_generations
  (reportId, generationId, runId, sourceSnapshot,
   checksum, reconciliationStatus, publicationStatus, ...)

report_rows
  (reportId, generationId, resultKey, resultVersion,
   count, sum, publicationState, rowDigest, ...)

report_current
  (reportId -> activeGeneration)
```

Người đọc dùng:

```text
reportId → report_current.activeGeneration
         → các resultKey thuộc generation đó
         → bản rowVersion hiện hành của mỗi resultKey
```

Không dùng:

```text
SUM(revenue) FROM all_report_generations
```

trừ khi chính nghiệp vụ muốn **tổng chi phí chạy job** hoặc một metric khác mà mỗi generation là một đơn vị độc lập.

### 7.1. History là nhật ký công bố, không phải ledger nghiệp vụ

Nếu G1/G2/G3 cùng mô tả doanh thu của ngày 01/11, giữ ba generation để audit là hợp lý. Nhưng chúng không tương đương ba thanh toán độc lập. Ledger của sự kiện nguồn phải lưu eventId/business version, không dùng runId làm định danh giao dịch.

### 7.2. Trạng thái công bố phải rõ

Một generation có thể đi qua:

```text
CREATED
  → BUILDING
  → STAGED
  → RECONCILED
  → READY
  → PUBLISHED
  → SUPERSEDED (khi generation mới được publish)
```

Nếu đối soát lỗi: `BLOCKED/FAILED`, không tự chuyển sang `PUBLISHED`. Nếu publish bị timeout với outcome không rõ, cần **kiểm tra con trỏ activeGeneration** rồi mới retry với cùng token; không tạo một generation mới chỉ vì mất ACK.

### 7.3. Version bên trong một generation

Một cửa sổ có thể có kết quả tạm trước khi đủ dữ liệu:

```text
(reportId, G1, window=09:00, region=Nam)
  v1 PRELIMINARY count=1 revenue=80000
  v2 ON_TIME     count=2 revenue=170000
```

Khi một thông báo `v1` tới sink **sau** `v2`, sink phải giữ `v2`. Không cộng `80000+170000`, vì đây là **snapshot thay thế**. Với output dạng delta, hợp đồng khác: áp dụng từng `mutationId` đúng một lần, không đơn thuần chọn số version lớn nhất rồi bỏ các delta khác.

## 8. Chốt hợp đồng đối soát trước khi triển khai

Một manifest công bố minh họa:

```yaml
reportId: paid-revenue-5m-region
runId: R103
generation: G3
sourceSnapshot: S43
sourceScope:
  partitions: [P0, P1, P2]
  expectedRows: 11
schemaVersion: sales-v3
algorithmVersion: revenue-v2
referenceSnapshot: customers-R7
timeBasis: EVENT_TIME
zone: UTC
window: PT5M
dedupKey: [sourceSystem, eventId]
outputMode: SNAPSHOT_UPSERT
reconciliation:
  raw: 11
  invalid: 1
  duplicate: 1
  filtered: 1
  unmatched: 1
  included: 7
  groups: 4
  revenueVnd: 485000
publicationStatus: READY
```

Đây là **cấu hình minh họa** trong bài, không phải manifest có sẵn. Một manifest sản xuất cần bổ sung object versions/checksums, nguồn/partition offset theo thực tế, author/epoch và bằng chứng audit. `sourceScope.expectedRows` phải lấy từ nguồn đáng tin, không do pipeline tự đếm rồi tự chấp nhận làm kỳ vọng.

### 8.1. Cần so snapshot và algorithm *trước* khi so output

- **S42/revenue-v2 vs S42/revenue-v2:** cùng phạm vi và contract → kỳ vọng số liệu tương đương.
- **S42/revenue-v2 vs S43/revenue-v2:** nguồn thay đổi → báo khác biệt có thể **hợp lệ**, nhưng phải xác minh lineage.
- **S42/revenue-v2 vs S42/revenue-v3:** thuật toán thay đổi → không đòi kết quả bằng nhau máy móc; cần phân tích tác động.
- **S42/REF7 vs S42/REF8:** nhóm vùng có thể đổi do bảng tham chiếu; phải có chính sách as-of hoặc rebuild.

Nếu một nguồn mới cập nhật nhưng cùng `sourceSnapshot=S42` bị tái sử dụng sai, đối soát từ metadata sẽ gây hiểu lầm. Snapshot phải có **cơ chế khóa/kiểm chứng phiên bản thực sự**.

### 8.2. Mốc nguồn nhiều partition là một vector

Đối với log streaming, thường phải lưu tiến độ **theo từng partition**:

```text
P0 nextOffset=1050
P1 nextOffset=890
P2 nextOffset=1230
```

Không lấy `maxOffset=1230` rồi nói mọi partition đã xử lý tới 1230. Offset của hai partition không nhất thiết nằm trên cùng một trục tuyệt đối. Reconciliation coverage cần biết vector offset và checkpoint tương ứng với state/sink.

## 9. Java 17: ba run, hai snapshot, một nhóm thay đổi

Ta mô phỏng phép tính doanh thu `PAID` theo `(tumbling 5-minute window, region)` trên Java 17. Chương trình **không phải streaming engine**; dữ liệu nằm trong `List`. Mục đích là chỉ ra cách dùng **runId và sourceSnapshot để so tính tái lập**, **generation để công bố**, **resultVersion để bỏ update cũ** và **bộ đếm để đối soát**.

### 9.1. Đầu vào của ba run

Run đầu `R101/G1` đọc snapshot `S42` gồm 11 dòng từ ba partition mô phỏng:

| Partition | Event | Status | Customer | Amount (VND) | eventTime UTC | Kết quả |
|---|---|---|---|---:|---|---|
| P0 | E01 | PAID | C01 | 100000 | 09:00:10 | Bắc / 09:00 |
| P0 | E02 | PAID | C02 | 80000 | 09:01:20 | Nam / 09:00 |
| P0 | E03 | CANCELLED | C01 | 30000 | 09:02:10 | FILTERED |
| P0 | E04 | PAID | C02 | `"bad"` | 09:04:00 | INVALID |
| P1 | E05 | PAID | C01 | 50000 | 09:03:00 | Bắc / 09:00 |
| P1 | E06 | PAID | C02 | 70000 | 09:06:00 | Nam / 09:05 |
| P1 | E02 | PAID | C02 | 80000 | 09:01:20 | DUPLICATE P0 |
| P1 | E07 | PAID | C99 | 40000 | 09:02:30 | UNMATCHED |
| P2 | E08 | PAID | C01 | 30000 | 09:07:00 | Bắc / 09:05 |
| P2 | E09 | PAID | C02 | 60000 | 09:08:00 | Nam / 09:05 |
| P2 | E10 | PAID | C02 | 90000 | 09:04:40 | Nam / 09:00 |

Run `R102/G2` đọc lại **cùng 11 dòng của S42**, cùng `revenue-v2` và `customers-R7`.

Run `R103/G3` đọc `S43`: có cùng phạm vi 11 dòng nhưng **E10 được sửa từ 90.000 thành 95.000 VND** theo bản snapshot nguồn mới. Không trộn E10/S42 với E10/S43 trong một generation.

Kết quả dự kiến:

| Group | R101/G1 và R102/G2 | R103/G3 | Chênh lệch |
|---|---:|---:|---:|
| Bắc / 09:00 | 150000 | 150000 | 0 |
| Nam / 09:00 | 170000 | 175000 | +5000 |
| Bắc / 09:05 | 30000 | 30000 | 0 |
| Nam / 09:05 | 130000 | 130000 | 0 |
| **Toàn báo cáo** | **480000** | **485000** | **+5000** |

**Cả ba run đều có** 11 raw → 10 valid → 1 duplicate → 9 unique → 1 filtered → 8 paid → 1 unmatched → **7 included**. Việc source snapshot sửa amount **không đổi số event được tính**, chỉ đổi tiền của một nhóm.

### 9.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class RunIdVersionedPublicationDemo {
    enum Status { PAID, CANCELLED }

    record RawEvent(
        String eventId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    record Event(
        String eventId, String customerId, Status status,
        BigDecimal amountVnd, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Good, Bad {}
    record Good(Event event) implements ParseResult {}
    record Bad(String eventId, String reason)
        implements ParseResult {}

    record RunSpec(
        String runId, String generation, int generationOrder,
        String sourceSnapshot, String algorithmVersion,
        String referenceSnapshot, List<RawEvent> source
    ) {
        RunSpec {
            source = List.copyOf(source);
        }
    }

    record GroupKey(Instant windowStart, String region) {}

    record Totals(long count, BigDecimal amount) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.amount().add(b.amount()));
        }
    }

    record Counts(
        int raw, int valid, int invalid, int duplicate,
        int unique, int filtered, int paid, int unmatched,
        int included
    ) {}

    record Enriched(Event event, String region) {}

    record Report(
        RunSpec spec, Counts counts,
        Map<GroupKey, Totals> groups, String fingerprint
    ) {
        Report {
            groups = Map.copyOf(groups);
        }

        long count() {
            return groups.values().stream()
                .mapToLong(Totals::count).sum();
        }

        BigDecimal revenue() {
            return groups.values().stream()
                .map(Totals::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    record Difference(
        int added, int removed, int changed,
        BigDecimal deltaRevenue
    ) {}

    record VersionKey(String generation, GroupKey group) {}
    record VersionedRow(
        VersionKey key, int version, Totals snapshot
    ) {}

    static Comparator<GroupKey> groupOrder() {
        return Comparator.comparing(GroupKey::windowStart)
            .thenComparing(GroupKey::region);
    }

    static String upper(String value) {
        return value == null
            ? "" : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Bad("?", "NULL_ROW");

        String id = upper(raw.eventId());
        String customer = upper(raw.customerId());
        String status = upper(raw.statusText());

        if (id.isBlank())
            return new Bad("?", "MISSING_EVENT_ID");
        if (customer.isBlank())
            return new Bad(id, "MISSING_CUSTOMER");
        if (!status.equals("PAID") &&
                !status.equals("CANCELLED")) {
            return new Bad(id, "INVALID_STATUS");
        }
        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+")) {
            return new Bad(id, "INVALID_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Bad(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null)
            return new Bad(id, "MISSING_TIMESTAMP");
        try {
            Instant time = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();

            return new Good(new Event(
                id, customer, Status.valueOf(status),
                amount, time));
        } catch (DateTimeParseException ex) {
            return new Bad(
                id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static Instant windowStart(Instant time) {
        long sec = Math.floorDiv(
            time.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(sec);
    }

    static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "SHA256_NOT_AVAILABLE", ex);
        }
    }

    // Canonical fingerprint KHÔNG chứa runId/generation:
    // cho phép so ngữ nghĩa hai run trên cùng input/contract.
    static String fingerprint(
        RunSpec spec, Counts counts,
        Map<GroupKey, Totals> groups
    ) {
        StringBuilder text = new StringBuilder();
        text.append("format=report-fingerprint-v1\n")
            .append("source=").append(spec.sourceSnapshot())
            .append("\nalgorithm=")
            .append(spec.algorithmVersion())
            .append("\nreference=")
            .append(spec.referenceSnapshot())
            .append("\ntimeBasis=EVENT_TIME")
            .append("\nzone=UTC\nwindow=PT5M\n")
            .append("counts=").append(counts).append('\n');

        groups.entrySet().stream()
            .sorted(Map.Entry.comparingByKey(groupOrder()))
            .forEach(e -> text
                .append(e.getKey().windowStart()).append('|')
                .append(e.getKey().region()).append('|')
                .append(e.getValue().count()).append('|')
                .append(e.getValue().amount().toPlainString())
                .append('\n'));
        return sha256(text.toString());
    }

    static Report build(RunSpec spec) {
        List<ParseResult> parsed = spec.source().stream()
            .map(RunIdVersionedPublicationDemo::parse)
            .toList();

        List<Bad> invalid = parsed.stream()
            .filter(r -> r instanceof Bad)
            .map(r -> (Bad) r)
            .toList();

        List<Event> valid = parsed.stream()
            .filter(r -> r instanceof Good)
            .map(r -> ((Good) r).event())
            .toList();

        // Dedup xuyên tất cả partition mô phỏng của run.
        Map<String, Event> unique = new LinkedHashMap<>();
        int duplicates = 0;
        for (Event event : valid) {
            Event old = unique.putIfAbsent(
                event.eventId(), event);
            if (old == null) continue;
            if (!old.equals(event)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID " + event.eventId());
            }
            duplicates++;
        }

        List<Event> paid = unique.values().stream()
            .filter(e -> e.status() == Status.PAID)
            .toList();

        // Snapshot tham chiếu cố định customers-R7.
        Map<String, String> regions =
            Map.of("C01", "Bắc", "C02", "Nam");

        List<Event> unmatched = paid.stream()
            .filter(e -> !regions.containsKey(
                e.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    regions.get(e.customerId()))
                .map(region -> new Enriched(e, region))
                .stream())
            .toList();

        Map<GroupKey, Totals> groups =
            included.stream().collect(Collectors.toMap(
                e -> new GroupKey(
                    windowStart(e.event().occurredAt()),
                    e.region()),
                e -> new Totals(1L, e.event().amountVnd()),
                Totals::merge
            ));

        Counts counts = new Counts(
            parsed.size(), valid.size(), invalid.size(),
            duplicates, unique.size(),
            unique.size() - paid.size(), paid.size(),
            unmatched.size(), included.size());

        Report report = new Report(
            spec, counts, groups,
            fingerprint(spec, counts, groups));

        if (counts.raw() != counts.valid() + counts.invalid()
                || counts.valid()
                    != counts.duplicate() + counts.unique()
                || counts.unique()
                    != counts.filtered() + counts.paid()
                || counts.paid()
                    != counts.unmatched() + counts.included()
                || report.count() != counts.included()) {
            throw new AssertionError(
                "RUN_RECONCILIATION_FAILED " + spec.runId());
        }
        return report;
    }

    static boolean equivalent(Report a, Report b) {
        return a.spec().sourceSnapshot().equals(
                    b.spec().sourceSnapshot())
            && a.spec().algorithmVersion().equals(
                    b.spec().algorithmVersion())
            && a.spec().referenceSnapshot().equals(
                    b.spec().referenceSnapshot())
            && a.counts().equals(b.counts())
            && a.groups().equals(b.groups())
            && a.fingerprint().equals(b.fingerprint());
    }

    static Difference diff(Report old, Report newer) {
        Set<GroupKey> all = new TreeSet<>(groupOrder());
        all.addAll(old.groups().keySet());
        all.addAll(newer.groups().keySet());

        int added = 0, removed = 0, changed = 0;
        for (GroupKey key : all) {
            Totals before = old.groups().get(key);
            Totals after = newer.groups().get(key);
            if (before == null) added++;
            else if (after == null) removed++;
            else if (!before.equals(after)) changed++;
        }
        return new Difference(
            added, removed, changed,
            newer.revenue().subtract(old.revenue()));
    }

    // Minimized materialized view: mỗi generation/key giữ
    // bản snapshot có version cao nhất, không cộng lại bản cũ.
    static final class VersionedView {
        private final Map<VersionKey, VersionedRow> rows =
            new HashMap<>();
        int staleIgnored;

        void apply(VersionedRow incoming) {
            VersionedRow old = rows.get(incoming.key());
            if (old != null) {
                if (incoming.version() < old.version()) {
                    staleIgnored++;
                    return;
                }
                if (incoming.version() == old.version()) {
                    if (!incoming.snapshot().equals(
                            old.snapshot())) {
                        throw new IllegalStateException(
                            "SAME_VERSION_DIFFERENT_PAYLOAD");
                    }
                    return; // retry idempotent
                }
            }
            rows.put(incoming.key(), incoming);
        }

        VersionedRow get(VersionKey key) {
            return rows.get(key);
        }
    }

    static final class PublicationStore {
        private final Map<String, Report> history =
            new LinkedHashMap<>();
        private String activeGeneration;

        synchronized void stage(Report report) {
            String generation = report.spec().generation();
            Report old = history.putIfAbsent(
                generation, report);
            if (old != null && !old.equals(report)) {
                throw new IllegalStateException(
                    "GENERATION_CONFLICT " + generation);
            }
            System.out.printf(
                "STAGE %s %s%n",
                generation, report.spec().runId());
        }

        // Trong production: transaction/CAS, kiểm tra READY,
        // writer epoch/fencing và lineage tại storage có thẩm quyền.
        synchronized boolean publish(
            String expectedActive, String target
        ) {
            Report next = history.get(target);
            if (next == null) {
                throw new IllegalStateException(
                    "UNKNOWN_GENERATION " + target);
            }

            if (Objects.equals(activeGeneration, target)) {
                return true; // retry đã publish, idempotent
            }

            Report current = history.get(activeGeneration);
            boolean oldOrNotExpected =
                !Objects.equals(activeGeneration, expectedActive)
                || (current != null &&
                    next.spec().generationOrder()
                        <= current.spec().generationOrder());

            if (oldOrNotExpected) {
                System.out.printf(
                    "PUBLISH_REJECT expected=%s target=%s active=%s%n",
                    expectedActive, target, activeGeneration);
                return false;
            }

            activeGeneration = target;
            System.out.printf(
                "PUBLISH %s active=%s%n",
                target, activeGeneration);
            return true;
        }

        Report current() {
            return history.get(activeGeneration);
        }

        int generationCount() {
            return history.size();
        }

        BigDecimal naiveHistorySum() {
            return history.values().stream()
                .map(Report::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }

        String active() {
            return activeGeneration;
        }
    }

    static RawEvent row(
        String id, String customer, String status,
        String amount, String time
    ) {
        return new RawEvent(id, customer, status, amount, time);
    }

    static void printRun(Report r) {
        Counts c = r.counts();
        System.out.printf(
            "RUN %s %s %s raw=%d valid=%d invalid=%d " +
            "duplicate=%d unique=%d filtered=%d paid=%d " +
            "unmatched=%d included=%d groups=%d " +
            "count=%d revenue=%s%n",
            r.spec().runId(), r.spec().generation(),
            r.spec().sourceSnapshot(),
            c.raw(), c.valid(), c.invalid(),
            c.duplicate(), c.unique(), c.filtered(),
            c.paid(), c.unmatched(), c.included(),
            r.groups().size(), r.count(),
            r.revenue().toPlainString());
    }

    public static void main(String[] args) {
        // 11 raw rows thuộc snapshot S42.
        List<RawEvent> s42 = List.of(
            row("E01", "C01", "PAID", "100000",
                "2026-11-01T09:00:10Z"),
            row("E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:20Z"),
            row("E03", "C01", "CANCELLED", "30000",
                "2026-11-01T09:02:10Z"),
            row("E04", "C02", "PAID", "bad",
                "2026-11-01T09:04:00Z"),
            row("E05", "C01", "PAID", "50000",
                "2026-11-01T09:03:00Z"),
            row("E06", "C02", "PAID", "70000",
                "2026-11-01T09:06:00Z"),
            row("E02", "C02", "PAID", "80000",
                "2026-11-01T09:01:20Z"), // duplicate across P0/P1
            row("E07", "C99", "PAID", "40000",
                "2026-11-01T09:02:30Z"),
            row("E08", "C01", "PAID", "30000",
                "2026-11-01T09:07:00Z"),
            row("E09", "C02", "PAID", "60000",
                "2026-11-01T09:08:00Z"),
            row("E10", "C02", "PAID", "90000",
                "2026-11-01T09:04:40Z")
        );

        // S43 sửa E10 theo source snapshot mới.
        List<RawEvent> s43 = s42.stream()
            .map(r -> r.eventId().equals("E10")
                ? row("E10", "C02", "PAID", "95000",
                      "2026-11-01T09:04:40Z")
                : r)
            .toList();

        Report r1 = build(new RunSpec(
            "R101", "G1", 1, "S42", "revenue-v2",
            "customers-R7", s42));

        Report r2 = build(new RunSpec(
            "R102", "G2", 2, "S42", "revenue-v2",
            "customers-R7", s42));

        Report r3 = build(new RunSpec(
            "R103", "G3", 3, "S43", "revenue-v2",
            "customers-R7", s43));

        printRun(r1);
        printRun(r2);
        printRun(r3);

        boolean identical = equivalent(r1, r2);
        System.out.println(
            "S42_RERUN_EQUIVALENT=" + identical);

        Difference change = diff(r2, r3);
        System.out.printf(
            "S42_TO_S43 added=%d removed=%d changed=%d " +
            "deltaRevenue=%s%n",
            change.added(), change.removed(),
            change.changed(),
            change.deltaRevenue().toPlainString());

        // Một nhóm trong G1 phát v1 tạm, rồi v2 hiện hành.
        // v1 tới muộn sau v2 không được ghi đè.
        GroupKey nam0900 = new GroupKey(
            Instant.parse("2026-11-01T09:00:00Z"),
            "Nam");
        VersionKey versionKey = new VersionKey(
            "G1", nam0900);
        VersionedView view = new VersionedView();
        VersionedRow v1 = new VersionedRow(
            versionKey, 1,
            new Totals(1L, new BigDecimal("80000")));
        VersionedRow v2 = new VersionedRow(
            versionKey, 2, r1.groups().get(nam0900));
        view.apply(v1);
        view.apply(v2);
        view.apply(v1); // mạng gửi bản cũ sau bản mới
        VersionedRow visible = view.get(versionKey);
        System.out.printf(
            "VERSIONED_VIEW G1 Nam09 v%d count=%d " +
            "revenue=%s staleIgnored=%d%n",
            visible.version(), visible.snapshot().count(),
            visible.snapshot().amount().toPlainString(),
            view.staleIgnored);

        PublicationStore publication = new PublicationStore();
        publication.stage(r1);
        publication.publish(null, "G1");
        publication.stage(r2);
        publication.publish("G1", "G2");
        publication.stage(r3);
        publication.publish("G2", "G3");

        // Một yêu cầu cũ đến sau khi G3 đã active.
        boolean staleAccepted =
            publication.publish("G2", "G2");
        System.out.println(
            "STALE_PUBLISH_ACCEPTED=" + staleAccepted);

        Report current = publication.current();
        current.groups().entrySet().stream()
            .sorted(Map.Entry.comparingByKey(groupOrder()))
            .forEach(e -> System.out.printf(
                "CURRENT %s | %s | count=%d | revenue=%s%n",
                e.getKey().windowStart(),
                e.getKey().region(),
                e.getValue().count(),
                e.getValue().amount().toPlainString()));

        System.out.printf(
            "CURRENT_GENERATION=%s groups=%d count=%d " +
            "revenue=%s historyGenerations=%d " +
            "naiveHistorySum=%s%n",
            publication.active(),
            current.groups().size(), current.count(),
            current.revenue().toPlainString(),
            publication.generationCount(),
            publication.naiveHistorySum().toPlainString());

        if (!identical
                || change.added() != 0
                || change.removed() != 0
                || change.changed() != 1
                || change.deltaRevenue().compareTo(
                    new BigDecimal("5000")) != 0
                || staleAccepted
                || visible.version() != 2
                || view.staleIgnored != 1
                || r1.revenue().compareTo(
                    new BigDecimal("480000")) != 0
                || r3.revenue().compareTo(
                    new BigDecimal("485000")) != 0
                || current.count() != 7
                || current.groups().size() != 4
                || !publication.active().equals("G3")
                || publication.naiveHistorySum().compareTo(
                    new BigDecimal("1445000")) != 0) {
            throw new AssertionError(
                "RECONCILIATION_FAILED");
        }
    }
}
```

### 9.3. Kết quả dự kiến

```text
RUN R101 G1 S42 raw=11 valid=10 invalid=1 duplicate=1 unique=9 filtered=1 paid=8 unmatched=1 included=7 groups=4 count=7 revenue=480000
RUN R102 G2 S42 raw=11 valid=10 invalid=1 duplicate=1 unique=9 filtered=1 paid=8 unmatched=1 included=7 groups=4 count=7 revenue=480000
RUN R103 G3 S43 raw=11 valid=10 invalid=1 duplicate=1 unique=9 filtered=1 paid=8 unmatched=1 included=7 groups=4 count=7 revenue=485000
S42_RERUN_EQUIVALENT=true
S42_TO_S43 added=0 removed=0 changed=1 deltaRevenue=5000
VERSIONED_VIEW G1 Nam09 v2 count=2 revenue=170000 staleIgnored=1
STAGE G1 R101
PUBLISH G1 active=G1
STAGE G2 R102
PUBLISH G2 active=G2
STAGE G3 R103
PUBLISH G3 active=G3
PUBLISH_REJECT expected=G2 target=G2 active=G3
STALE_PUBLISH_ACCEPTED=false
CURRENT 2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
CURRENT 2026-11-01T09:00:00Z | Nam | count=2 | revenue=175000
CURRENT 2026-11-01T09:05:00Z | Bắc | count=1 | revenue=30000
CURRENT 2026-11-01T09:05:00Z | Nam | count=2 | revenue=130000
CURRENT_GENERATION=G3 groups=4 count=7 revenue=485000 historyGenerations=3 naiveHistorySum=1445000
```

### 9.4. Ý nghĩa của những dòng quan trọng

- **`R101` và `R102` khác runId/generation**, nhưng cùng `S42`, `revenue-v2`, `customers-R7` và các sự kiện giống nhau → **equivalent=true**. Fingerprint của chúng không chứa runId/generation nên bằng nhau.
- **`R103` đọc S43** với E10 tăng 5.000 VND → chỉ nhóm **Nam/09:00** thay đổi, số event included vẫn là 7. Đây là **khác biệt cần giải thích qua lineage**, không phải mặc nhiên bug.
- **`VERSIONED_VIEW`** minh họa một output snapshot thuộc **G1** có v1 tạm và v2 đầy đủ. Sau khi v2 đã được áp dụng, v1 tới muộn bị từ chối; không được cộng `80000+170000`.
- **`PUBLISH_REJECT`** thể hiện yêu cầu cũ muốn quay activeGeneration về G2 sau khi G3 đã công bố. Quy tắc expected-current và thứ tự generation của mô hình chặn yêu cầu ấy.
- **`CURRENT_GENERATION=G3`** là câu trả lời cho báo cáo hiện hành. Tổng `naiveHistorySum=1445000` chỉ cho biết **ba ảnh báo cáo lịch sử cộng lại**, không phải doanh thu của nguồn.

### 9.5. Đối soát đầy đủ trên S42

```text
Raw positions: 11
  P0 = 4
  P1 = 4
  P2 = 3

raw      = valid + invalid
11       = 10 + 1

valid    = duplicate + unique
10       = 1 + 9

unique   = filtered + paid
9        = 1 + 8

paid     = unmatched + included
8        = 1 + 7

Bắc / 09:00:
 E01 100000 + E05 50000 = 150000 (2)

Nam / 09:00:
 E02 80000 + E10 90000 = 170000 (2)

Bắc / 09:05:
 E08 30000 = 30000 (1)

Nam / 09:05:
 E06 70000 + E09 60000 = 130000 (2)

count = 2+2+1+2 = 7
sum = 150000+170000+30000+130000
    = 480000 VND
```

Với **S43**, chỉ E10 từ `90000` thành `95000`:

```text
Nam / 09:00: 80000 + 95000 = 175000
newRevenue = 480000 + 5000 = 485000 VND

groupAdded = 0
groupRemoved = 0
groupChanged = 1
included = 7 (không đổi)
```

Một phép đối soát nghiêm túc cần kiểm tra **những nhóm cụ thể thay đổi và lý do trong nguồn**, không đơn thuần “chênh lệch 5.000 là nhỏ, chấp nhận”.

### 9.6. Điểm cần giới hạn khi dùng demo

- Mọi `List`, `Map` và `PublicationStore` nằm trong **một JVM**. Chúng không có storage bền vững, transaction đa máy hay crash recovery thật.
- Bảng đầu vào mô phỏng ba partition bằng thứ tự dòng, nhưng code không chạy ba worker thật và không xử lý offset/manifest checksum.
- `S42` và `S43` là **nhãn snapshot mô phỏng**; code không chứng minh bytes nguồn hay đồng bộ CDC. Production cần manifest/ETag/checksum có thẩm quyền.
- SHA-256 chỉ dùng để so canonical aggregate **và counter/metadata đã chọn**; không bảo đảm business logic đúng hoặc snapshot nguồn đủ record.
- `generationOrder=1,2,3` là thứ tự được **điều phối sẵn trong ví dụ**. Trong production không tin giá trị thứ tự do worker tùy ý gửi; cần coordinator/transaction/epoch và chính sách phát hành có thẩm quyền.
- `PublicationStore.stage` giả định `build` đã kiểm tra các bất biến chính. Production cần manifest coverage, checksums, expected partitions, source lineage và trạng thái `READY` có transaction.
- `VersionedView` áp dụng một snapshot cho đúng một nhóm trong G1, tách khỏi bước build generation để minh họa stale update. Một snapshot version không phải delta; nếu output là delta phải dùng mutation ID và quy tắc apply khác.
- `BigDecimal` nhận VND nguyên; ví dụ không bao gồm currency conversion, refund, dữ liệu thay version của cùng order, multi-source duplicate conflict hay join 1:N.
- Demo chưa triển khai event-time watermark, allowed lateness, checkpoint, source offset commit, outbox, retry network thực hoặc phân tán. Các cơ chế này cần engine/storage cụ thể.
- Đối chiếu `Report.equals` giữa hai run **không phù hợp** nếu record chứa runId/generation; vì thế chương trình dùng `equivalent` so **business evidence**.
- Kết quả mẫu được trình bày như **expected output**, chưa qua vòng QA chuyên môn/biên dịch trong bước viết knowledge.

## 10. SQL minh họa: lưu lịch sử và chọn một bản hiện hành

Một schema quan hệ có thể có:

```sql
-- Cú pháp mang tính định hướng PostgreSQL.
CREATE TABLE report_generation (
    report_id TEXT NOT NULL,
    generation_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    source_snapshot TEXT NOT NULL,
    algorithm_version TEXT NOT NULL,
    reference_snapshot TEXT NOT NULL,
    reconciliation_status TEXT NOT NULL,
    publication_status TEXT NOT NULL,
    result_digest TEXT,
    PRIMARY KEY (report_id, generation_id),
    UNIQUE (run_id)
);

CREATE TABLE report_result_version (
    report_id TEXT NOT NULL,
    generation_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    region TEXT NOT NULL,
    result_version BIGINT NOT NULL,
    order_count BIGINT NOT NULL,
    revenue_vnd NUMERIC(20,0) NOT NULL,
    publication_state TEXT NOT NULL,
    PRIMARY KEY (
        report_id, generation_id,
        window_start, region, result_version
    )
);

CREATE TABLE report_active_generation (
    report_id TEXT PRIMARY KEY,
    active_generation TEXT,
    active_epoch BIGINT NOT NULL
);
```

Các bảng là **một mô hình khái niệm**. Production cần thêm khóa ngoại, kiểm tra sự tồn tại READY, transaction, quyền tác giả, index, bảo vệ ghi vào generation đã khóa và ràng buộc version/epoch.

### 10.1. Truy vấn chọn bản mới nhất theo khóa trong generation active

```sql
WITH current_gen AS (
    SELECT active_generation
    FROM report_active_generation
    WHERE report_id = 'paid-revenue-5m-region'
),
latest AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.window_start, r.region
            ORDER BY r.result_version DESC
        ) AS rank_in_group
    FROM report_result_version r
    JOIN current_gen g
      ON r.generation_id = g.active_generation
    WHERE r.report_id = 'paid-revenue-5m-region'
)
SELECT window_start, region, order_count, revenue_vnd
FROM latest
WHERE rank_in_group = 1;
```

Điều kiện **generation active** phải được áp dụng trước khi chọn version. Nếu bỏ điều kiện này, một version thuộc G1 có thể chen vào kết quả G3.

### 10.2. Upsert version có điều kiện

Khi sink giữ đúng một bản hiện hành trên mỗi key, có thể dùng:

```sql
-- Minh họa bảng materialized current riêng.
INSERT INTO result_current AS cur (
    report_id, generation_id, window_start, region,
    result_version, order_count, revenue_vnd
)
VALUES (
    :report_id, :generation_id, :window_start, :region,
    :result_version, :order_count, :revenue_vnd
)
ON CONFLICT (
    report_id, generation_id, window_start, region
)
DO UPDATE SET
    result_version = EXCLUDED.result_version,
    order_count = EXCLUDED.order_count,
    revenue_vnd = EXCLUDED.revenue_vnd
WHERE cur.result_version < EXCLUDED.result_version;
```

Nếu cùng resultVersion nhưng payload khác nhau, nên phát hiện **conflict**, không chỉ `DO NOTHING` rồi lặng lẽ bỏ qua. Hệ thống cũng phải kiểm tra writer epoch, status của generation và source lineage. Một câu upsert không thay thế toàn bộ giao thức công bố.

### 10.3. Atomic cutover và chống writer cũ

```sql
-- Chạy trong transaction phù hợp, kèm kiểm tra READY,
-- quyền writer/epoch và số dòng đã cập nhật.
UPDATE report_active_generation
SET active_generation = 'G3',
    active_epoch = active_epoch + 1
WHERE report_id = 'paid-revenue-5m-region'
  AND active_generation = 'G2'
  AND active_epoch = :expected_epoch;
```

Nếu update trả 0 dòng, writer phải **kiểm tra lại trạng thái**, không tự ép con trỏ về bản mong muốn. Một yêu cầu cũ ghi G2 sau khi G3 đã active phải bị từ chối hoặc được nhận diện là retry đã hoàn tất, không được rollback generation.

### 10.4. Bước publish phải kiểm tra READY

Chỉ vì `report_generation` có một dòng G3 không có nghĩa G3 đủ điều kiện công bố. Cần kiểm tra:

- Source coverage đủ partition/file/offset theo manifest.
- Không có partial thiếu/chưa commit.
- Dữ liệu valid/invalid/duplicate/unmatched có policy rõ.
- Group totals và fingerprint khớp các bất biến.
- Tham chiếu/algorithm/snapshot đúng phiên bản.
- Các output row version có hiệu lực nhất quán.
- Con trỏ active được chuyển trong giao thức transaction/fencing.

Một generation **STAGED** không được hiển thị như **READY/PUBLISHED** chỉ vì đã ghi xong một số bản ghi.

## 11. Đối soát khi hai run không đồng nhất

Khác biệt không nhất thiết là lỗi; cần phân loại:

| Quan sát | Khả năng | Hành động |
|---|---|---|
| Cùng snapshot/contract, khác digest hoặc group | Có thể thiếu dữ liệu, race, nondeterminism, sai join | **BLOCKED**, tìm nguyên nhân |
| Cùng snapshot/contract, cùng digest và coverage | Tái lập được trên các bằng chứng đã chọn | Có thể dùng làm điều kiện GO tiếp theo |
| Snapshot mới, một nhóm tăng 5000 | Source correction có thể hợp lệ | Kiểm tra E10/version, đối chiếu chứng từ |
| Algorithm version mới, nhiều nhóm đổi | Đổi định nghĩa KPI | Lập báo cáo diff/migration, phê duyệt |
| Reference snapshot đổi, vùng bị chuyển | Làm giàu khác thời điểm | Kiểm tra temporal join và version |
| Source count giảm nhưng total bằng | Có thể mất và đếm thừa bù nhau | Kiểm tra ID/coverage/checksum, không cho GO |
| ResultVersion giảm trong cùng generation/key | Stale update | Từ chối và ghi metric |
| Cùng version khác payload | Xung đột/ghi không xác định | Quarantine, không chọn ngẫu nhiên |
| Run hoàn tất sau nhưng snapshot cũ | Backfill đến sau live | Không dùng finish time quyết định current |
| Sink chưa nhận đủ group dù run READY | Công bố chưa bền vững | Giữ STAGED hoặc rollback/repair |

### 11.1. So diff theo key, không chỉ một scalar

Giả sử group key `(windowStart,region)`:

```text
old.keys = {A,B,C,D}
new.keys = {A,B,C,D,E}

added   = {E}
removed = {}
changed = các key chung có count/sum/version nghiệp vụ khác
```

Khi một nhóm bị đổi từ Bắc sang Nam, có thể xuất hiện **removed** ở khóa cũ và **added** ở khóa mới; tổng tiền toàn báo cáo không đổi. Vì thế diff phải hỗ trợ cả **thêm, xóa, sửa nhóm**.

### 11.2. Dung sai phải được ghi trong hợp đồng

Với tiền VND nguyên, kỳ vọng bằng chính xác. Với metric thống kê dùng `double`, có thể đặt tolerance theo absolute/relative error, nhưng phải giải thích vì sao sai số xuất hiện và có phù hợp KPI không. Không tự bỏ qua mọi chênh lệch nhỏ khi đó là tiền thực.

### 11.3. Khi report có nhiều metric

Một report có thể có:

```text
orderCount, grossRevenue, netRevenue,
distinctCustomers, avgTicket, refundRate
```

Không đối soát mỗi `grossRevenue` rồi coi toàn bộ report PASS. `AVG` cần `(sum,count)` hợp lệ; `COUNT DISTINCT` không thể cộng local distinct vô điều kiện; `refundRate` cần mẫu số đúng. Mỗi metric cần partial state/đối soát phù hợp.

## 12. Batch: runId giúp quản lý retry partition và partial

Một batch được chia thành nhiều partition có thể phát nhiều attempt:

```text
runId = R101
manifest = S42
logicalPartition = P1

P1#1: worker A chậm
P1#2: worker B hoàn tất trước
coordinator: chấp nhận P1#2
P1#1: trả về muộn → không cộng thêm
```

Không dùng `attemptId` như một nhóm khác trong aggregate. Cần:

1. Gắn partial với `(runId,manifest,logicalPartition,attemptId)`.
2. Ghi partial vào staging **có version/checksum**.
3. Coordinator chỉ chấp nhận **một winner** theo `(runId,manifest,logicalPartition)`.
4. Đối soát đủ các partition trước khi merge và publish generation.
5. Sau retry, không cộng cả partial cũ và mới chỉ vì phép `SUM` có tính kết hợp.

Nếu một eventId xuất hiện ở nhiều **logical partitions**, chọn một partial per partition vẫn không tự bảo đảm global dedup. Cần áp dụng dedup theo eventId ở phạm vi dataset, có thể shuffle/repartition hoặc dùng store bền vững.

### 12.1. Phân biệt retry cùng run và rerun mới

- **Retry attempt P1**: cùng runId R101, cùng manifest S42, thêm attempt ID.
- **Resume R101**: vẫn runId R101, tái sử dụng partial/checkpoint đủ điều kiện.
- **Full rerun R102**: runId mới, có thể cùng S42, thường build generation mới.
- **Rebuild R103**: runId mới, snapshot S43 hoặc contract khác, cần so lineage trước cutover.

Không mặc nhiên tạo một generation công bố mới cho mỗi retry attempt.

### 12.2. Partial có thể hợp lệ nhưng chưa được công bố

Giả sử run cần P0/P1/P2, mới accept P0 và P1. `resultRow` của P0/P1 được staged không có nghĩa toàn bộ report **COMPLETED**. Nếu UI muốn hiển thị một chỉ số tạm, phải gắn `PRELIMINARY`, completeness và phạm vi, không ngụy trang thành report hoàn chỉnh.

## 13. Streaming: runId, checkpoint, offset và resultVersion

Trong streaming liên tục, “run” có thể là phiên triển khai/cấu hình pipeline thay vì một batch hữu hạn. Một checkpoint có:

```text
executionRunId = stream-run-87
checkpointId = CP-1024
sourcePosition = {P0:1050, P1:890, P2:1230}
stateVersion = state-v3
algorithmVersion = revenue-v2
sinkTransaction = txn-1024
```

Khi crash, engine restore state và tiến độ nguồn theo checkpoint đã commit. RunId vẫn giúp audit, nhưng **không đủ để xác định offset/state/sink đã phối hợp đúng**.

### 13.1. Replay sau checkpoint

```text
E01 đã được cộng state và ghi output.
Worker crash trước khi source offset được commit.
Consumer nhận lại E01 sau restart.
```

Cần idempotency/transactional protocol. Nếu mỗi retry dùng mutationId mới dựa trên runId mới, sink có thể cộng E01 hai lần. Định danh mutation cần dựa trên **event logic + business contract** hoặc một sequence đã được phối hợp bền vững, không tạo tùy tiện theo attempt.

### 13.2. Version của cửa sổ khi có late event

```text
(window=09:00, region=Bắc, G3)
v1 PRELIMINARY revenue=100000
v2 ON_TIME     revenue=100000
v3 CORRECTION  revenue=120000
```

Với **snapshot/upsert**, current là v3=120000. Các bản v1/v2 còn trong lịch sử để audit nhưng không cộng vào doanh thu. Với **changelog/delta**, mỗi mutation phải có ID/sequence để đảm bảo apply một lần.

Watermark giúp quyết định mốc công bố theo event time; nó **không phải runId, resultVersion hoặc processing timestamp**. Một cửa sổ có thể chốt theo policy nhưng vẫn cần business correction sau này qua generation mới.

### 13.3. State TTL và khoảng có thể chạy lại

Nếu seen-event ID chỉ giữ bảy ngày nhưng nguồn có thể replay ba mươi ngày, một event lịch sử có thể bị tính mới khi quay lại. Hợp đồng idempotency cần tương thích **source retention, backfill horizon và kết quả đã công bố**.

Không xóa state/dedup chỉ vì đã tăng resultVersion. Versioning output không tự khắc phục đầu vào bị đếm lặp.

### 13.4. Snapshot lịch sử kết hợp CDC

Một rebuild thường:

```text
1. Lấy snapshot S43 và source log position H nhất quán.
2. Rebuild nhóm đến mốc H trong G3 staging.
3. Catch-up những thay đổi CDC sau H.
4. Dedup/áp dụng update và retraction đúng business version.
5. Đối soát G3 với nguồn/live ở mốc cutover.
6. CAS chuyển activeGeneration sang G3.
```

Nếu chỉ đọc snapshot cũ và publish sau live mà không catch-up, report mới có thể **lùi dữ liệu** dù generationId mới hơn. Một generation mới không tự đồng nghĩa “nguồn gần hiện tại nhất”.

## 14. Phân tán: độ trễ, node failure và writer cũ

Ở hệ thống đa node, một output có thể đến muộn vì:

- Worker A xử lý chậm hơn worker B.
- Network đưa message v1 tới sau v2.
- Worker cũ hồi phục sau khi coordinator đã chuyển quyền cho worker khác.
- Sink retry sau timeout không rõ đã commit.
- Batch rebuild lịch sử hoàn tất sau live.

Một so sánh `resultVersion` chỉ hợp lệ trong đúng phạm vi; cần thêm:

- **Logical task ownership** và fencing epoch.
- **Transaction/CAS** tại nơi có thẩm quyền.
- **One accepted partial per partition**, không per attempt.
- **Idempotency key** cho bản mutation/delta.
- **Generation cutover** để không trộn source versions.
- **Checkpoint/source position** cùng state.
- **Sink acknowledgement** và cơ chế kiểm tra unknown commit outcome.

### 14.1. Timeout không chứng minh đã ghi thất bại

Ví dụ:

```text
Worker gửi UPSERT G3:v2 tới DB.
DB commit.
Response bị mất; worker timeout.
Worker retry cùng G3:v2.
```

Nếu thao tác là snapshot có điều kiện theo version và cùng payload, retry có thể idempotent. Nếu thao tác là `revenue += 5000` không có mutationId duy nhất, retry có thể cộng hai lần.

**RunId và resultVersion là metadata hữu ích, nhưng không thay thế transaction/idempotency của sink.**

### 14.2. Fencing trước khi publish

Đừng tin một worker còn quyền chỉ vì nó mang `runId=R103`. Một coordinator khác có thể đã công bố `G4` và thu hồi epoch của R103. Nơi ghi con trỏ current phải kiểm tra **expectedGeneration, epoch và trạng thái READY**.

## 15. Backpressure, chi phí phiên bản và vòng đời lưu trữ

Mỗi run/generation/version tạo thêm dữ liệu:

- History report rows.
- Changelog và outbox.
- Fingerprint/manifest/lineage.
- Partial state/checkpoint.
- Audit logs và reconciliation diff.
- Các bản correction của cửa sổ.

Nếu sink chỉ ghi được 3.000 event/s còn nguồn gửi 5.000 event/s trong 10 phút, backlog lý tưởng hóa tăng:

\[
(5000-3000)\times600=1{,}200{,}000\ \text{event}.
\]

Các cơ chế cần thiết:

1. **Bounded queue, in-flight limit, rate limit** theo tài nguyên downstream.
2. **Backpressure** tới nguồn hoặc broker bền vững.
3. **Batching và checkpoint** trong giới hạn latency.
4. **Retry budget, backoff, jitter** để tránh retry storm.
5. **Quota theo generation/backfill** để không làm nghẽn live.
6. **Retention có chính sách**: giữ lineage và ID chống trùng đủ lâu cho cửa sổ replay/kiểm toán.
7. **Compaction** các version snapshot cũ nếu phù hợp, nhưng không xóa bằng chứng cần cho đối soát.
8. **Cảnh báo lag** của broker, outbox và các generation chưa READY.

Đừng tăng version liên tục chỉ để báo “đã tiến bộ” mà không có sự thay đổi dữ liệu hoặc trạng thái có nghĩa. Số lượng version rất lớn làm storage, query current và audit phức tạp hơn.

## 16. Phương án tổ chức đối soát nhiều cấp

### 16.1. Cấp nguồn

```text
expectedSourcePartitions
expectedInputRows / source positions
actualInputRows
sourceObjectVersion / checksum
sourceSnapshotId
```

Cần nguồn kỳ vọng **độc lập** với pipeline tính output. Nếu parser chỉ đọc 9/11 dòng rồi tự ghi `expectedRows=9`, đối soát nội bộ có thể PASS giả.

### 16.2. Cấp xử lý

```text
raw, valid, invalid
duplicate, conflictingId
filtered, paid, unmatched, included
joinOutputRows, fanout
window/groupCount
```

Một phép join 1:N có thể nhân dòng làm `SUM(order.amount)` sai. Versioning không sửa được lỗi logic; phải kiểm tra grain và cardinality trước khi xác nhận.

### 16.3. Cấp partial/partition

```text
logicalPartitionExpected
logicalPartitionAccepted
partialAttemptCount
partialChecksum
sourceRangePerPartition
algorithm/referenceVersion
```

Nếu có speculative execution, chỉ chấp nhận **một winner per logical partition**, dù có nhiều attempts. Nếu cùng một event nằm ở nhiều partition, vẫn cần global dedup riêng.

### 16.4. Cấp report row

```text
resultKey
count, revenue
resultVersion, publicationState
rowFingerprint
sourceLineage
```

Có thể so nhóm ở bản A và B bằng full outer join theo key để phát hiện thêm/xóa/sửa. Không chỉ nhìn hash toàn báo cáo.

### 16.5. Cấp công bố

```text
reportId, generation, runId
reconciliation=PASS
publicationStatus=PUBLISHED
activeGeneration
publishedAt
writerEpoch
```

Người dùng cuối phải có thể nhìn thấy tối thiểu **thời điểm dữ liệu, phạm vi, trạng thái provisional/final, generation/run và nguồn kiểm toán** tùy nhu cầu. Đừng để giao diện lẫn một bản preview với bản đã chốt.

## 17. Khi resultVersion không tăng đúng

### 17.1. Thứ tự version phải do nơi có thẩm quyền cấp

Giả sử hai worker cùng đọc v2, cùng tính và muốn ghi v3 khác nhau. Nếu cả hai chỉ tự dùng `version+1` trong RAM, chúng có thể tranh chấp. Sink cần transaction/CAS hoặc sequence có thẩm quyền, và phải phát hiện **cùng version khác payload**.

### 17.2. Version cao hơn có thể vẫn sai

Một bản v999 được tính từ snapshot nguồn **cũ hơn** không mặc nhiên đáng tin hơn v5 của generation mới. Tăng version không chứng minh data quality. Quy tắc đúng là:

```text
Chọn generation do publish protocol quyết định.
Trong generation đó, chọn resultVersion hợp lệ
của từng resultKey theo contract.
```

### 17.3. Từ chối stale mà không làm mất khả năng điều tra

Một sink có thể ghi:

```text
STALE_IGNORED:
  reportId
  generation
  resultKey
  incomingVersion
  currentVersion
  workerEpoch
  reason
```

Không cộng dữ liệu cũ và không âm thầm xóa bằng chứng nếu stale update xuất hiện bất thường nhiều lần.

## 18. Metric và dashboard để theo dõi công bố

| Metric | Ý nghĩa |
|---|---|
| `pipeline_run_started_total` | Số run bắt đầu, bao gồm retry/rebuild |
| `pipeline_run_completed_total` | Số run hoàn thành xử lý |
| `pipeline_run_failed_total{reason}` | Lỗi theo loại |
| `logical_partitions_expected` | Phạm vi partition bắt buộc |
| `logical_partitions_accepted` | Số partial winner đã chốt |
| `source_input_rows` | Dòng đầu vào được nhìn thấy |
| `source_coverage_gap_total` | Partition/range chưa bao phủ |
| `rows_invalid/duplicate/conflict_total` | Lỗi parser/dedup |
| `rows_filtered/unmatched/included_total` | Phân loại nghiệp vụ |
| `join_fanout_rows` | Phát hiện nở dòng sau join |
| `report_group_count` | Số group kết quả |
| `report_revenue_vnd` | Tổng tiền theo contract |
| `result_fingerprint_mismatch_total` | Run cùng snapshot/contract nhưng khác digest |
| `result_group_diff_total{type}` | Nhóm thêm/xóa/thay đổi |
| `result_version_stale_ignored_total` | Update cũ bị bỏ |
| `result_version_conflict_total` | Cùng version khác payload |
| `generation_staged_total` | Generation đã build staging |
| `generation_ready_total` | Generation đối soát PASS |
| `generation_publish_failed_total` | CAS/fencing/transaction lỗi |
| `generation_active_age_seconds` | Bản hiện hành đã cũ bao lâu |
| `outbox_pending_total` | Mutation cần chuyển chưa xong |
| `checkpoint_duration_ms` | Tốc độ chốt state |
| `source_lag/watermark_lag` | Độ trễ nguồn và event time |
| `backfill_catchup_lag` | Generation rebuild còn cách live bao xa |

Không đặt `runId`, `eventId` hoặc `resultKey` tự do thành metric label nếu cardinality có thể quá lớn. Dùng log/trace/bảng audit có retention; metric chỉ mang các chiều có số giá trị được kiểm soát.

### 18.1. Một bản audit đủ để truy vết

```json
{
  "reportId": "paid-revenue-5m-region",
  "runId": "R103",
  "generation": "G3",
  "sourceSnapshot": "S43",
  "algorithmVersion": "revenue-v2",
  "referenceSnapshot": "customers-R7",
  "groupKey": {
    "windowStart": "2026-11-01T09:00:00Z",
    "region": "Nam"
  },
  "resultVersion": 1,
  "publicationState": "PUBLISHED",
  "orderCount": 2,
  "revenueVnd": "175000",
  "reconciliation": "PASS",
  "sourceChecksum": "gia-tri-thuc-can-dien"
}
```

`sourceChecksum` ở đây là **placeholder minh họa**, không phải checksum được tính trong code. Audit thực phải lấy checksum từ source bytes/manifest đáng tin, không dùng một chuỗi placeholder khi đưa vào production.

## 19. Kiểm thử lỗi và điều kiện GO/NO-GO

### 19.1. Ma trận tình huống

| Tình huống | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Hai run cùng S42 và contract | So counts, group keys, digest | Tương đương |
| Run mới dùng S43 | So diff và chứng từ source | +5000 ở Nam/09:00 |
| Cùng snapshot nhưng thiếu 1 partition | Đối soát manifest | BLOCKED, không publish |
| Cùng snapshot nhưng đổi reference | So referenceSnapshot | Không gọi là rerun tương đương |
| Invalid tăng bất ngờ | So reason code và source coverage | Chặn hoặc cảnh báo theo policy |
| Duplicate xuyên partition | Hai vị trí cùng E02 | Chỉ một đóng góp |
| EventId conflict | Cùng E02 khác payload trong một snapshot | Quarantine, không chọn ngẫu nhiên |
| Join N:M fan-out | Một đơn có nhiều item/promo | Không nhân doanh thu |
| AVG từ partial | Shard có count khác nhau | Merge sum/count, không avg(avg) |
| Floating point order | Đổi cách merge double | Sai số theo tolerance định nghĩa |
| Same version different payload | Hai writer ghi v2 khác số | Conflict, không tự ghi đè |
| Stale version sau bản mới | v1 tới sau v2 | Giữ v2 |
| Stale generation publish | G2 yêu cầu publish sau G3 | CAS/fencing từ chối |
| Publish timeout không rõ | ACK response mất | Đọc active pointer, retry idempotent |
| Retry một partition | Hai attempt cùng logical task | Chỉ một accepted partial |
| Sink commit trước ACK nguồn | Source redelivery | Không cộng mutation hai lần |
| Outbox relay gửi lặp | Mất ACK sink | Unique mutationId ngăn trùng |
| Checkpoint offset không khớp state | Crash/replay | Khôi phục nhất quán |
| Late event sau ON_TIME | Phát correction | resultVersion tăng đúng trong generation |
| Business correction sau FINAL | Rebuild/adjustment | Generation có lineage và phê duyệt |
| Backfill chạy xong sau live | Snapshot cũ hơn | Không tự chuyển active sang bản lùi |
| Source log hết retention | Cần replay nhưng offset mất | BLOCKED hoặc chọn nguồn rebuild khác |
| Queue backlog tăng | Sink bị throttling | Backpressure, không ACK mất dữ liệu |
| History có G1,G2,G3 | Query tổng | Chỉ lấy G3 hiện hành |
| Đồng tổng nhưng sai phân nhóm | Bắc giảm, Nam tăng | Diff theo key phát hiện |

### 19.2. GO khi có những bằng chứng nào?

Trước khi publish, tối thiểu:

1. **Source coverage** đúng manifest/offset, các partition bắt buộc đã hoàn tất.
2. **Contract** rõ: schema, algorithm, reference snapshot, time basis, ZoneId, group key, grain.
3. **Input classifications** đối soát: raw, invalid, duplicate, filtered, unmatched, included.
4. **Group-level values** khớp các bất biến và chính sách số học.
5. **Diff với generation hiện hành** được giải thích, gồm chênh lệch mong đợi hoặc phê duyệt nghiệp vụ.
6. **Output staging** có checksum/lineage/version, không thiếu group.
7. **Sink commit/idempotency** được thiết kế, các lỗi chưa rõ đã được xử lý.
8. **Publication protocol** có CAS/fencing và trạng thái READY.
9. **Audit** lưu runId/generation/source snapshot/version đầy đủ.
10. **Khả năng rollback/correction** được quy định, không làm mất history.

Nếu không đạt, đánh dấu `BLOCKED` hoặc `FAILED` theo nguyên nhân; không dùng tên `G3` lớn hơn `G2` làm cớ bỏ qua đối soát.

## 20. Sai lầm thường gặp

1. **“runId mới nghĩa là doanh thu mới.”** Một rerun có thể đọc lại cùng sự kiện.
2. **“Có resultVersion là đủ biết source nào đúng.”** Version không thay thế lineage.
3. **“Bản v99 luôn tốt hơn v2.”** Phải xác định cùng phạm vi và nguồn hợp lệ.
4. **“Thời điểm job hoàn thành quyết định bản nào mới nhất.”** Backfill snapshot cũ có thể hoàn tất sau live.
5. **“SUM mọi generation để lấy current revenue.”** Cộng chồng các ảnh chụp.
6. **“Hash hai report giống nhau nghĩa là đã đọc đủ nguồn.”** Có thể cùng thiếu bản ghi.
7. **“Chỉ so tổng tiền.”** Có thể sai vùng/window với tổng không đổi.
8. **“Đếm số row đầu ra là đếm số giao dịch.”** Một event có thể tạo nhiều group/sliding window.
9. **“Bản trùng across partition sẽ tự mất khi merge SUM.”** Cần global dedup.
10. **“Version có thể tăng từ worker nào cũng được.”** Cần concurrency/CAS/authority.
11. **“Cùng resultVersion nhưng khác payload thì bỏ lặng lẽ.”** Đó là conflict cần điều tra.
12. **“Retry có thể dùng mutationId mới.”** Dễ cộng lại side effect.
13. **“G1 v3 có thể so với G3 v1 để chọn bản mới.”** Hai trục version khác nhau.
14. **“Đã có output staging nghĩa là published.”** Còn cần reconciliation và cutover.
15. **“Một attempt thắng nghĩa là dữ liệu không trùng.”** Dedup event ở tầng khác.
16. **“Chạy lại từ nguồn sẽ tự sửa join sai.”** Nếu thuật toán vẫn sai, output vẫn sai.
17. **“Thay tên ZoneId không đổi số liệu.”** Group theo ngày địa phương có thể khác.
18. **“Lấy current runId từ `Instant.now()` trong output.”** Không phải định danh ổn định hay lineage.
19. **“Một offset cao nhất đại diện mọi partition.”** Cần vector nguồn.
20. **“Checkpoint của engine tự bảo đảm external sink.”** Cần giao thức tương thích.
21. **“Mark FINAL nghĩa là không bao giờ có correction.”** Business correction có thể cần generation mới.
22. **“Chỉ cần version của file output, không cần algorithmVersion.”** Đổi semantics tạo kết quả khó so.
23. **“Không cần lưu resultVersion cũ.”** Mất bằng chứng kiểm toán khi có correction.
24. **“Tăng số worker không ảnh hưởng correctness.”** Retry/race/hot key có thể làm ghi trùng, lệch order.
25. **“Mọi sai lệch nhỏ được chấp nhận.”** 5.000 VND có thể là một khoản sai nghiệp vụ cần truy vết.

## 21. Câu hỏi và bài tập vận dụng

1. Giải thích riêng `runId`, `attemptId`, `generation`, `resultVersion`, `eventId`, `mutationId`.
2. R101 và R102 dùng cùng S42 và hợp đồng. Có cần tổng doanh thu gấp đôi không? Vì sao?
3. Nếu R103/S43 thay E10 tăng 5.000 VND, group nào khác đi? Những counter nào vẫn giữ nguyên?
4. Tính bốn nhóm S42 và S43 từ bảng dữ liệu; chứng minh `480000→485000`.
5. Vì sao `naiveHistorySum=1445000` không phải current revenue?
6. Nếu G1 có v2 và G3 có v1, so `2>1` để chọn G1 có hợp lệ không? Giải thích phạm vi version.
7. Một versioned sink nhận `v1=80000`, `v2=170000` rồi lại `v1`. Giá trị nào phải hiển thị?
8. Nếu hai writer cùng ghi v2 nhưng một payload 170000, một payload 175000, nên làm gì?
9. Thiết kế khóa unique cho bảng `report_result_version` có reportId, generation, window và region.
10. Viết truy vấn chọn version mới nhất từng nhóm trong **activeGeneration**.
11. Cho dữ liệu Bắc=200000/Nam=280000 và Bắc=180000/Nam=300000. Tổng bằng nhau có nghĩa report tương đương không?
12. Tại sao fingerprint phải canonical-sort theo key thay vì dùng thứ tự duyệt `HashMap`?
13. Hash output giống nhau có chứng minh input snapshot đủ không? Cần thêm nguồn bằng chứng nào?
14. Khi reference snapshot đổi vùng của C01, nên so R101 và R103 theo quy trình nào?
15. Tại sao source offset và eventId không thể dùng thay nhau khi producer gửi lại event?
16. Nếu worker A và B cùng xử lý partition P1, cần bảo đảm nào trước khi merge partial?
17. Nếu E02 có mặt ở P0 và P1, việc chỉ chọn một partial mỗi partition có đủ không?
18. Một output v3 là **delta +5000** hay **snapshot 175000**? Cách consumer phải xử lý khác nhau thế nào?
19. Một event `occurredAt=09:02` được nhận lúc `09:30`. ResultVersion và watermark liên hệ thế nào?
20. Một batch đã có 3/4 partition, có thể publish FULL report không? Nếu muốn preview cần metadata nào?
21. Một job G4 chạy backfill từ snapshot S42 nhưng G3 live đã dùng S43. Có được publish G4 chỉ vì ID lớn hơn?
22. Khi publish G3 timeout và client không biết CAS đã commit chưa, nên kiểm tra điều gì?
23. Nếu `REPORT_COUNT=7` nhưng `included=6`, cần kiểm tra join, sliding windows và grain nào?
24. Thiết kế metric cho stale version, same-version conflict, generation CAS fail và source coverage gap.
25. Khi `COUNT DISTINCT` chạy nhiều partition, vì sao tổng các local distinct counts có thể sai?
26. Một report có `AVG(orderAmount)`, thiết kế partial state để chạy song song và so giữa các run.
27. Với dữ liệu tài chính, khi nào có thể dùng tolerance và khi nào bắt buộc bằng chính xác?
28. Một worker cũ cố ghi sau rescale/rebalance. Fencing token phải được kiểm tra tại đâu?
29. Thiết kế quy trình G2 từ snapshot + CDC catch-up rồi công bố thay G1, chỉ rõ mốc source position.
30. Một source snapshot S43 sửa amount nhưng giữ cùng eventId E10. Vì sao không được trộn hai payload E10/S42 và E10/S43 trong một run rồi chọn theo thứ tự tới?
31. Nêu những trường quan trọng của một audit record có thể trả lời “ai chạy, dữ liệu nào, thuật toán gì, chốt lúc nào”.
32. Viết property test tạo hai cách chia partition cho cùng tập đã dedup, kiểm chứng group totals và canonical fingerprint.
33. Giải thích tại sao thay thế output generation khác với append các giao dịch ledger thật.
34. Xây checklist GO/NO-GO cho một report tài chính trước khi cho dashboard đọc generation mới.
35. Đề xuất chính sách retention của run history, row versions, outbox IDs và source manifest khi có yêu cầu backfill 90 ngày.

**Ghi nhớ:** **runId** dùng để biết **lần xử lý nào** tạo dữ liệu; **sourceSnapshot/contractVersion** giải thích **nguồn và cách tính nào**; **generation** xác định **toàn bộ bản báo cáo nào đang có hiệu lực**; còn **resultVersion** giúp chọn **phiên bản đúng của từng nhóm trong generation**. Chúng hỗ trợ đối soát nhưng **không tự chứng minh kết quả đúng**: phải kiểm tra phạm vi nguồn, các nhánh parse/dedup/filter/join, nhóm/cửa sổ, số tiền, fingerprint và giao thức sink. Trong **DATA_PROCESSING**, hãy giữ lịch sử để audit, dùng conditional publish/CAS và idempotency khi retry, không cộng các bản snapshot hay generation thay thế, và chỉ công bố khi **dữ liệu nguồn, trạng thái và đầu ra đã được đối soát nhất quán**.
