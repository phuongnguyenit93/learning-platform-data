# Truy vết nguồn gốc dữ liệu (data lineage) qua các công đoạn

## 1. Từ một cảnh báo sai lệch đến câu hỏi “sai từ đâu?”

Một dashboard giao dịch hiển thị tổng giá trị đơn hàng của một ngày là **290 đơn vị tiền giả lập**, trong khi tổng các giá trị khai báo trong dữ liệu nguồn ở cùng phạm vi là **380**. Rule kiểm tra đối soát phát hiện chênh lệch **−90**.

Thông báo chỉ ghi:

```text
quality_gate: FAIL
rule: DAILY_TOTAL_RECONCILIATION
observed_total: 290
source_control_total: 380
difference: -90
```

Đây mới là **triệu chứng**. Có thể dữ liệu nguồn sai, bản tin bị nhận trùng, phép chuẩn hóa số sai, join nhân bản dòng, tham chiếu không đúng phiên bản, một partition bị thiếu, bộ lọc bỏ bớt đơn hàng, hoặc phép tổng hợp dùng sai đơn vị. Cần biết **bản ghi nào đã đi qua công đoạn nào, phiên bản dữ liệu/code nào được dùng, giá trị đã thay đổi ra sao và có bằng chứng gì** để xác định nguyên nhân.

**Data lineage** (truy vết nguồn gốc dữ liệu) là mô hình liên kết các dữ liệu nguồn, kết quả trung gian, phép biến đổi, tham chiếu và đầu ra để trả lời:

- **Upstream / backward trace:** Giá trị trong một báo cáo được tạo từ những inputs nào?
- **Downstream / impact analysis:** Một nguồn, trường, pipeline hoặc rule thay đổi sẽ ảnh hưởng những bảng, báo cáo và consumer nào?
- **Transformation trace:** Giá trị chuyển từ 100 thành 10 ở công đoạn nào?
- **Control trace:** Rule nào đã chặn hoặc cho phép dữ liệu, vào thời điểm/as-of nào?
- **Reproducibility:** Có thể chạy lại đúng input snapshot, code version, reference snapshot và cutoff đã dùng không?

Trong module **DATA_QUALITY**, lineage là công cụ phục vụ điều tra về **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, chứ không chỉ một sơ đồ “bảng A đổ vào bảng B”. Một pipeline có schema hợp lệ vẫn có thể làm sai amount; một lỗi accuracy trên downstream chưa chắc bắt nguồn từ downstream; và có lineage đầy đủ cũng **không tự chứng minh** dữ liệu chính xác.

### Mục tiêu học tập

Sau bài này người học có thể:

1. Phân biệt lineage theo **dataset, cột/trường, bản ghi và phép biến đổi**, cùng dữ liệu về **control/decision lineage**.
2. Mô hình hóa lineage bằng **đồ thị có hướng, có phiên bản và có provenance**, bao gồm nhiều nguồn cho một output và một nguồn đi tới nhiều outputs.
3. Truy ngược một quality finding tới **công đoạn đầu tiên có thể xác định sai lệch**, phân biệt *observation*, *hypothesis*, *verified cause* và *downstream impact*.
4. Tự dựng đồ thị minh họa **19 nodes, 19 directed edges**, với **4 logical orders, 5 receipts**, một lỗi normalize amount, một khách hàng không có trong reference fixture và một quantity sai từ nguồn.
5. Dùng **PostgreSQL recursive CTE** để tìm ancestors/descendants và đối soát số lượng/giá trị giữa các stages.
6. Dùng **Java 17** với `BigDecimal` để bảo toàn nguồn gốc qua nhiều công đoạn, tìm ancestor set, phát hiện sai lệch ở stage đúng và tính tổng.
7. Thiết kế audit, replay/correction, CDC/versioned snapshot, reference as-of, lineage coverage, privacy và quality gates.
8. Thực hành investigation runbook và trả lời bài tập có đáp án, không kết luận nguyên nhân chỉ dựa trên tương quan.

## 2. Lineage là quan hệ có nghĩa, không phải chỉ là mũi tên

### 2.1. Phân biệt bốn cấp độ lineage

| Cấp độ | Ví dụ | Giúp trả lời | Hạn chế |
|---|---|---|---|
| **Dataset-level** | `raw_orders → stg_orders → order_facts → daily_sales` | Bảng/stream nào phụ thuộc bảng nào? | Không chỉ rõ row/cột gây lỗi. |
| **Field/column-level** | `raw.unit_price → normalized.amount = quantity × unit_price` | Cột đầu ra được tạo từ các trường nào? | Nếu có filter/dedupe/join phụ thuộc điều kiện khác, expression lineage chưa đủ giải thích row nào được chọn. |
| **Record-level** | `E03 → S03 → N03 → A03 → DAY01` | Một bản ghi cụ thể đóng góp vào đâu? | Phải có ID/version và row mapping đáng tin. |
| **Operation/control-level** | `transform=NORM-v2, rule=RECON-v1, reference=customer-snap-v1` | Code, dữ liệu tham chiếu và rule nào quyết định kết quả? | Chỉ biết tên version không chứng minh code triển khai giống version đã công bố. |

**Field lineage không thay record lineage:** biết công thức `amount = qty × unit_price` không cho biết order nào góp vào dashboard. **Record lineage không thay field lineage:** biết E03 đi vào N03 không giải thích tại sao `amount` chuyển 100→10.

### 2.2. Đồ thị DAG và các quan hệ khác nhau

Thông thường một lineage graph đã chuẩn hóa có:

```text
Node:
  source record / staged row / normalized row
  reference snapshot row / enriched row
  aggregate result / output materialization

Directed edge:
  source contribution  -> derived output
  reference lookup     -> enrichment
  row participation    -> aggregate
```

Một node **có thể có nhiều cha** (join/aggregate) và **một cha có thể tạo nhiều con** (fan-out). Các edge nên có loại quan hệ, chẳng hạn:

| Edge type | Ý nghĩa | Ví dụ |
|---|---|---|
| `COPY` | Row/field được đưa sang stage sau, bảo toàn ý nghĩa. | `E01→S01` |
| `TRANSFORM` | Giá trị đổi qua phép tính/normalize. | `S03→N03` |
| `ROW_DERIVATION` | Tạo bản ghi mới từ bản ghi trước. | `N03→A03` |
| `REFERENCE_LOOKUP` | Dùng version của bảng tham chiếu để enrich. | `R02→A03` |
| `AGGREGATE_CONTRIBUTION` | Dòng đóng góp một phần vào kết quả tổng. | `A03→DAY01` |
| `FILTER_DECISION` | Input được xét nhưng có thể bị loại; cần audit reason. | `S04→rejected-record-decision` |
| `QUALITY_DECISION` | Rule đánh giá node; không đồng nghĩa source tạo dữ liệu. | `N03→DQ-FINDING` |

Không phải edge nào cũng nói input **góp số học trực tiếp** vào output: reference lookup có thể chỉ cung cấp thuộc tính vùng, filter decision có thể loại input, quality decision là kết luận kiểm tra. Khi điều tra một tổng tiền, phải hiểu ngữ nghĩa edge và phép biến đổi; chỉ lấy toàn bộ ancestors rồi cộng giá trị sẽ **đếm sai**.

### 2.3. Một lineage graph có thể chưa phải DAG nếu metadata sai

Lineage của một batch chạy theo stage nên được biểu diễn theo **versioned execution graph** không tạo vòng nhân quả. Tuy nhiên ở hệ thống thật có feedback loops, cyclic dependencies qua nhiều ngày, snapshot references hoặc một graph được nhập sai. Không nên giả định mọi graph luôn là DAG rồi chạy recursive query vô hạn.

Các cách phòng vệ:

1. Node ID có stage/instance version và thời gian hiệu lực.
2. Edge chỉ hướng **parent input → child output** trong cùng execution semantics.
3. Kiểm **missing node, self-edge, cycle, cross-tenant edge trái phép**.
4. Dùng cycle detection/depth limit khi duyệt và báo graph-incomplete/corrupt, không công bố “đã tìm mọi nguồn” nếu query dừng vì depth limit.
5. Với dòng dữ liệu feedback thật, mô hình hóa các **execution versions** để mỗi edge nói đến snapshot trước/đầu ra sau; không lẫn logical design graph với execution-level lineage graph.

### 2.4. Lineage và provenance: “đến từ đâu” phải đủ tái hiện

Một đường dẫn `E03→S03→N03` chưa đủ nếu E03 có thể được cập nhật sau đó hoặc N03 được tạo lại bằng code version khác. Cần gắn:

```text
source_system + tenant + entity/order_id
source_event_id + source_event_version / CDC LSN
source partition/offset + raw object reference + payload digest
pipeline_run_id + stage_attempt_id + writer/checkpoint epoch
transform_id + build digest/config version
schema version + normalization policy version
reference dataset/snapshot + lookup as_of/cutoff
input/output snapshot IDs + row/field identity
event_time + processing/commit times + timezone
quality rule ID/version + input population/window
```

**Tính tái lập** đòi đúng cả dữ liệu và logic. Nếu truy ngược E03 từ hôm nay rồi lấy customer reference **hiện tại**, kết quả có thể khác lúc A03 được tạo hôm trước. Phải dùng **snapshot/as-of tương ứng** và mô tả nếu snapshot không còn do retention.

### 2.5. Upstream trace và downstream trace

Với output `DAY01`:

- **Backward:** đi ngược qua `A01..A04`, `N01..N04`, `S01..S04`, `E01..E04` và các reference rows đã thực sự match.
- **Forward từ E03:** đi qua `S03,N03,A03,DAY01`, phục vụ blast-radius analysis.
- **Forward từ customer reference R01:** có thể tới nhiều enrichments (`A01` và `A04`) cùng aggregate; cần biết nó có làm thay đổi amount hay chỉ thuộc tính khách hàng.

Không kết luận **mọi ancestor là nguyên nhân**: một aggregate có thể phụ thuộc hàng nghìn rows hợp lệ. Lineage xác định **phạm vi cần kiểm tra**; chứng minh sai lệch phải bổ sung values, constraints, versions, logs và phản chứng.

## 3. Những khóa, thời điểm và loại bằng chứng bắt buộc phân biệt

### 3.1. ID sự kiện, ID nghiệp vụ, receipt ID và ID row đã materialize

Ví dụ một đơn hàng:

```text
business order ID: O-1001
source logical event ID: E01
event version: v1
transport receipt IDs: receipt-01, receipt-05
staging row ID: S01
normalized row ID: N01
enriched row ID: A01
aggregate output ID: DAY01
```

Hai receipts của **cùng E01/v1 và payload** chỉ là **một logical source event**. Không được dựng hai nhánh `receipt-01→S01` và `receipt-05→S01B` rồi nhân doanh số nếu staging dedupe theo event identity. Ngược lại, **hai source events khác nhau cùng business order ID** có thể là correction, duplicate source business key hoặc hai phiên bản — cần domain contract, không dùng `DISTINCT order_id` mù.

### 3.2. Event time khác ingestion/processing time

| Thời gian | Ví dụ | Sử dụng |
|---|---|---|
| `source_event_time` | Khi đơn hàng phát sinh. | Business day, event-time windows. |
| `received_at` | Khi broker/ingestion nhận. | Late delivery, source latency. |
| `normalized_at` | Khi stage normalize thực thi. | Pipeline processing latency. |
| `reference_valid_at` | Khoảng hiệu lực giá/khách hàng trong reference. | As-of join và accuracy. |
| `materialized_at` | Khi aggregate được commit. | Tính freshness của dashboard. |
| `evaluated_at` | Khi rule được chạy. | DQ monitoring và finding timeline. |

Nếu dùng `received_at` làm ngày doanh thu thay vì `source_event_time`, một event đến trễ có thể xuất hiện ở sai ngày. Nếu dùng reference table tại `now()` để giải thích output cũ, có thể tìm thấy trạng thái customer đã đổi và kết luận sai nguyên nhân.

### 3.3. Row lineage và field lineage phải gắn đúng grain

Một unit_price input ở order item khác hẳn unit_price của một product catalog. Khi rule so tổng:

```text
raw_order[O-1003].declared_total = 100
staging[S03].declared_total = 100
normalized[N03].amount = 10
aggregate[DAY01].amount = 290
```

Để trả lời *tại sao* amount biến thành 10, cần:

- Giá trị raw/staging/normalized với **row identity** tương ứng.
- Phép chuyển và **config/code version**: ví dụ `NORM-v2`.
- Control equation: `normalized.amount = staging.declared_total` nếu rule là bảo toàn amount.
- Evidence về commit, checksums và stage logs.

Biết một report có upstream E03 chỉ là **điều kiện cần**, chưa là **bằng chứng nguyên nhân**.

### 3.4. Phân biệt bốn mức kết luận

| Mức | Phát biểu | Có được coi verified root cause? |
|---|---|---|
| **Observation** | `DAY01` có 290 trong khi source control sum 380. | Chưa. |
| **Localization** | Sai lệch −90 xuất hiện khi chuyển `S03→N03`. | Đã xác định **điểm phát sinh sai lệch**, chưa hoàn toàn giải thích cơ chế. |
| **Hypothesis** | Code normalize v2 chia sai đơn vị ở nhánh E03. | Cần xem code/config/runtime build và tái hiện độc lập. |
| **Verified cause** | Reproduce cùng input/build cho 100→10, sửa đúng rule cho 100 và downstream tổng 380 trong scope đã chấm. | Có thể kết luận trong phạm vi bằng chứng, sau khi xem các yếu tố đồng thời. |

Nếu phát hiện số tiền biến từ 100→10, **không tự kết luận** “đội downstream gây lỗi” hay “bản ghi nguồn sai” khi chưa xem transform semantics. Root cause analysis là quá trình chứng minh có ràng buộc, không chỉ đường nối trên sơ đồ.

## 4. Quy trình điều tra có kiểm soát: từ triệu chứng đến causal boundary

### 4.1. Tám bước được khuyến nghị

1. **Định nghĩa sự cố:** rule nào FAIL, outcome, số liệu, cửa sổ, dataset, tenant, version, severity và consumer impact. Không bắt đầu bằng tìm “ai sửa code”.
2. **Đóng băng phạm vi bằng chứng:** chốt `evaluation_run_id`, source event IDs/snapshot, materialization ID, reference cutoff, rule/code versions. Đừng so output cũ với reference hiện tại.
3. **Kiểm soát mẫu số:** expected vs observed records, evaluated vs missing, duplicate deliveries, rejected/quarantined, joins fan-out, late arrivals.
4. **Truy ngược output:** tìm tất cả input contributions, transformations và reference dependencies; kiểm graph có missing edges, cycles hoặc không đủ retention.
5. **Đối chiếu theo từng stage:** so stage input→output bằng khóa lineage và invariant, không chỉ tổng cộng; ghi **bước đầu tiên sai khác có thể kiểm chứng**.
6. **Lập và thử các giả thuyết:** source data defect, schema change, transform bug, wrong as-of join, filter, dedup, aggregation, metric denominator hoặc monitor bug; kiểm evidence phản bác.
7. **Khoanh ảnh hưởng & sửa:** forward impact từ source/stage lỗi, quyết định quarantine/replay/repair có owner và phê duyệt, không tự thay amount nếu nguồn có thể cần xác minh.
8. **Xác nhận và phòng ngừa:** chạy lại trên đúng snapshots với code/rule được sửa, đối soát input/output totals, so metric và coverage, lưu RCA/audit + preventive checks.

### 4.2. Phân biệt “vị trí phát hiện” và “vị trí sinh ra lỗi”

Một rule ở `DAY01` thấy tổng 290≠380. Nếu trace ngược:

```text
DAY01 observed 290 (aggregation)
  A01 200  A02 80  A03 10   A04 0
  N01 200  N02 80  N03 10   N04 0
  S01 200  S02 80  S03 100  S04 0
  E01 200  E02 80  E03 100  E04 0
```

Lần đầu amount của order O-1003 sai là **S03→N03**, còn aggregate `DAY01` chỉ **khuếch đại hậu quả** (tổng lệch −90). Không được lập kết luận “aggregate SUM tính sai” nếu SUM của `A01..A04` thực sự là 290; phép SUM đúng trên inputs đã bị biến đổi sai.

Với lỗi quantity0 ở E04, việc đi ngược cho thấy giá trị **đã sai ngay từ source payload**; transform và aggregate có thể bảo toàn số0, nên không gán lỗi quantity cho stage normalization.

Với C-99 không match customer ref, trace tới **đầu ra join/reference snapshot** và trạng thái lookup. Nếu reference manifest chưa được xác nhận đủ, phải kết luận **reference not evaluated/unknown** thay vì khẳng định C-99 là customer không hợp lệ. Trong golden fixture, reference set được khai báo đầy đủ nên có thể ghi một finding `UNKNOWN_CUSTOMER_REFERENCE`.

### 4.3. Hypothesis matrix và phép phản chứng

| Giả thuyết | Bằng chứng cần tìm | Cách loại trừ hoặc xác nhận |
|---|---|---|
| Nguồn khai amount sai | Raw object ref, source schema, original declared/quantity/price. | Nếu raw E03 đã khai100 và arithmetic2×50=100, nguồn chưa thể là nguyên nhân trực tiếp của 100→10. |
| Duplicate delivery làm nhân tổng | Receipt IDs, logical event ID/version, canonical row count. | 5 receipts nhưng chỉ4 logical orders, không có row E01 thứ hai trong aggregate. |
| Filter loại một order | Rejected-row ledger, predicate version, expected/actual IDs. | 4/4 staged, normalized, enriched, aggregate-contributing rows trong fixture. |
| Join làm nhân rows | Key cardinalities, reference uniqueness, fan-out counters. | A01..A04 vẫn4 rows; R01 tham chiếu cho 2 đơn là quan hệ nhiều-đến-một hợp lệ. |
| Normalize đổi amount sai | Input S03=100, output N03=10, code version, formula, logs. | Sai lệch đầu tiên −90 tại edge S03→N03; reproduce trên NORM-v2. |
| SUM aggregate sai | Sum từng contribution, SQL logic, materialization version. | 200+80+10+0=290; SUM phù hợp input, không phải lỗi arithmetic của aggregate. |
| Reference snapshot khác | Customer catalog as-of, joined R01/R02, unmatched IDs. | Xác định riêng C-99; không dùng kết quả này giải thích chênh lệch amount−90 nếu không có edge thể hiện tác động lên amount. |
| Monitor dùng population khác | Evaluated/rejected counts, dates, currencies, manifest. | Chốt 4 logical orders cùng ngày/đơn vị trước khi so control totals. |

**Không đủ bằng chứng để bác bỏ** khác với **đã chứng minh giả thuyết sai**. Nếu raw snapshot bị xóa hoặc log version không còn, RCA phải ghi giới hạn và độ tin cậy của kết luận.

### 4.4. Tái lập có kiểm soát, không “sửa im lặng”

Một điều tra có thể cần so hai lần chạy:

```text
Replay A:
 input: E03/v1, S03 amount declared=100
 transform: NORM-v2
 output: N03 amount=10

Replay B:
 input: exactly same E03/v1, S03
 transform: NORM-v3 (đã sửa và được duyệt)
 output: N03 amount=100

Expected diagnostic total after controlled replay:
 200 + 80 + 100 + 0 = 380
```

**Không coi việc tổng khớp là đủ để publish**: E02 còn thiếu tham chiếu C-99, E04 còn quantity0. Cần chạy lại **tất cả critical quality rules** và kiểm source/consumer coverage trước khi mở gate. Reprocess phải version output, không overwrite lịch sử lỗi v2; nếu downstream từng ghi business effect, cần idempotency hoặc compensating correction.

## 5. Golden dataset: bốn orders, năm receipts, đồ thị 19 nodes

Dữ liệu dưới đây **hoàn toàn giả lập**, không dùng tên/ID khách hàng thật và không cần kết nối nguồn bên ngoài. Tất cả orders nằm trong cùng tenant `training`, source `SYN_ORDER_API`, currency giả `VND`, business day `2026-12-09` và source event version `v1`. Các amount là **đơn vị tiền mô phỏng** để tính toán, không phải doanh số hay số liệu tài chính thực tế.

### 5.1. Source events và reference fixture

| Event | Order | Customer | Qty | Unit price | Raw declared total | Nhận xét |
|---|---|---|---:|---:|---:|---|
| E01 | O-1001 | C-01 | 2 | 100 | 200 | Hợp lệ ở nguồn. |
| E02 | O-1002 | C-99 | 1 | 80 | 80 | C-99 không có trong reference fixture đã xác nhận đủ. |
| E03 | O-1003 | C-02 | 2 | 50 | 100 | Hợp lệ ở nguồn; bị transform sai ở giai đoạn sau. |
| E04 | O-1004 | C-01 | **0** | 20 | 0 | `NON_POSITIVE_QUANTITY` từ nguồn. |

Reference fixture version `CUSTOMERS-snap-v1`:

```text
R01: customer_id=C-01, active=true
R02: customer_id=C-02, active=true
manifest: expected complete for training at cutoff
```

Không có entry R-C99. Trong dataset thực, một anti-join không đủ chứng minh khách hàng không tồn tại nếu catalog snapshot chưa đầy đủ; ở đây **manifest complete là điều kiện tiên quyết đã nêu**, không phải giả định ngầm.

Năm physical receipts:

```text
receipt-01 → E01/v1 payload-digest-h01
receipt-02 → E02/v1 payload-digest-h02
receipt-03 → E03/v1 payload-digest-h03
receipt-04 → E04/v1 payload-digest-h04
receipt-05 → E01/v1 payload-digest-h01  (verified redelivery)
```

Do đó:

\[
\mathrm{PhysicalReceipts}=5,\quad
\mathrm{DistinctLogicalEvents}=4,\quad
\mathrm{VerifiedRedeliverySurplus}=1.
\]

**Không** tạo một order O-1001 thứ hai vì receipt-05. Nếu same event ID/version có payload digest khác, đó là **identity conflict**, không phải redelivery verified để bỏ qua.

### 5.2. Các stage materialization

| Stage | IDs | Logic | Giá trị amount |
|---|---|---|---|
| **Raw** | E01–E04 | Source event đã xác nhận. | 200, 80, 100, 0 |
| **Staging** | S01–S04 | Copy/parse, giữ declared total. | 200, 80, 100, 0 |
| **Normalization** | N01–N04 | Giả lập `NORM-v2` có defect với E03. | **200, 80, 10, 0** |
| **Customer enrichment** | A01–A04 | Left join customer ref snapshot, không sửa amount. | 200, 80, 10, 0 |
| **Diagnostic aggregate** | DAY01 | SUM **cả 4 dòng** để kiểm cross-stage control total. | **290** |

Trong **golden test**, `NORM-v2` có fault injection với E03: output `amount = declared_total / 10` trong trường hợp này; các rows khác giữ nguyên. Đây là **bug minh họa**, không phải quy tắc chuyển đổi tiền tệ hợp lệ.

*Chú ý:* DAY01 là **diagnostic aggregate chưa được phép publish như doanh thu sạch**. Nó bao gồm row E02 reference fail và E04 invalid quantity để điều tra toàn bộ contribution. Nếu production policy lọc/quarantine các rows sai trước khi publish, một aggregate chính thức phải có **khóa/cutoff/selection policy khác**; không lấy tổng 380 của raw unvalidated rows làm số tiền kinh doanh được duyệt.

### 5.3. Giá trị và sai lệch theo stage

```text
Raw control total:         200 + 80 + 100 + 0 = 380
Staging declared total:    200 + 80 + 100 + 0 = 380
Normalized amount:        200 + 80 +  10 + 0 = 290
Enriched amount:          200 + 80 +  10 + 0 = 290
Diagnostic DAY01 total:                     290
Difference vs raw control: 290 - 380 =      -90
```

Theo từng order:

| Order | Raw declared | Staging declared | Normalized | Enriched | Delta normalized − staging |
|---|---:|---:|---:|---:|---:|
| O-1001 | 200 | 200 | 200 | 200 | 0 |
| O-1002 | 80 | 80 | 80 | 80 | 0 |
| O-1003 | 100 | 100 | **10** | 10 | **−90** |
| O-1004 | 0 | 0 | 0 | 0 | 0 |
| **Tổng** | **380** | **380** | **290** | **290** | **−90** |

Chênh lệch −90 **không do phép SUM** vì `A01+A02+A03+A04=290` đúng. Truy vết ngược khoanh được source event **E03**, cạnh **S03→N03**, và transform version **NORM-v2** để kiểm cơ chế cụ thể.

### 5.4. Đồ thị 19 nodes, 19 edges

Các node trong phiên bản data lineage này:

```text
Raw source orders:       E01,E02,E03,E04             (4)
Staging:                S01,S02,S03,S04             (4)
Normalized:             N01,N02,N03,N04             (4)
Enriched:               A01,A02,A03,A04             (4)
Customer reference:     R01,R02                     (2)
Diagnostic aggregate:   DAY01                       (1)
                                           Total:   19 nodes
```

Các directed edges:

```text
E01→S01→N01→A01→DAY01
E02→S02→N02→A02→DAY01
E03→S03→N03→A03→DAY01
E04→S04→N04→A04→DAY01

R01→A01
R02→A03
R01→A04

4 source→staging + 4 staging→normalized
+ 4 normalized→enriched + 3 matched reference→enriched
+ 4 enriched→aggregate = 19 edges
```

**A02 không có edge R-C99→A02** vì **không có matched reference row**. Đừng tạo node `R-C99` và nói đó là reference thật. Thay vào đó lưu failed lookup với `customer_id='C-99'`, `reference_snapshot='CUSTOMERS-snap-v1'`, complete-manifest evidence và outcome `NO_MATCH`.

Không cần một event quality finding riêng làm graph parent để giữ count 19: bảng findings nằm ngoài **19-node data-dependency graph** và liên kết tới node đích bằng `impacted_node_id`.

### 5.5. Sơ đồ quan hệ chính

```mermaid
flowchart LR
    E01["E01 raw 200"] --> S01["S01 staged 200"]
    S01 --> N01["N01 norm 200"]
    N01 --> A01["A01 enrich 200"]
    E02["E02 raw 80 C-99"] --> S02["S02 staged 80"]
    S02 --> N02["N02 norm 80"]
    N02 --> A02["A02 enrich 80 NO_MATCH"]
    E03["E03 raw 100"] --> S03["S03 staged 100"]
    S03 --> N03["N03 norm 10 FAULT"]
    N03 --> A03["A03 enrich 10"]
    E04["E04 raw 0 qty 0"] --> S04["S04 staged 0"]
    S04 --> N04["N04 norm 0"]
    N04 --> A04["A04 enrich 0"]
    R01["R01 C-01 ref"] --> A01
    R01 --> A04
    R02["R02 C-02 ref"] --> A03
    A01 --> DAY01["DAY01 diagnostic SUM 290"]
    A02 --> DAY01
    A03 --> DAY01
    A04 --> DAY01
```

### 5.6. Bốn quality findings, ba nhóm vấn đề cần điều tra

| Finding | Impacted node | Rule/reason | Khả năng định vị |
|---|---|---|---|
| F-QTY-04 | **E04** | `DQ-QTY:NON_POSITIVE_QUANTITY` | Lỗi ngay ở dữ liệu nguồn. |
| F-REF-02 | **A02** | `DQ-CUSTOMER-REF:UNKNOWN_CUSTOMER_REFERENCE` | Không match reference tại enrichment, **cần complete-manifest**. |
| F-NORM-03 | **N03** | `DQ-AMOUNT-PRESERVATION:TRANSFORM_AMOUNT_MISMATCH` | Sai khác đầu tiên trên cạnh S03→N03. |
| F-DAY-01 | **DAY01** | `DQ-CONTROL-TOTAL:DIAGNOSTIC_TOTAL_MISMATCH` | Triệu chứng downstream do N03 đóng góp sai. |

Có **4 finding occurrences** và **3 nhánh điều tra độc lập ban đầu**: input validity của E04, reference lookup của E02 và sai lệch amount của E03 lan tới DAY01. F-DAY-01 **không cần một root cause mới** nếu có đủ bằng chứng cho thấy nó là hệ quả của F-NORM-03. Nhưng số “root causes đã verified” chỉ được công bố sau khi kết thúc điều tra; số nhánh được nhóm theo giả thuyết không thay được kết luận nhân quả.

### 5.7. Kết quả ancestor/descendant bắt buộc

- Truy **backward từ DAY01** gặp **19 distinct nodes nếu tính chính DAY01**, tức **18 ancestors**.
- Các upstream root sources gồm **4 raw order events** `E01..E04` và **2 reference rows** `R01,R02`: **6 root nodes**.
- Truy **forward từ E03** gặp `S03,N03,A03,DAY01`: **4 descendants**, không tính E03.
- Truy **forward từ R01** gặp `A01,A04,DAY01`: **3 distinct descendants**; DAY01 chỉ đếm một lần dù đi qua hai paths.
- Có **4/4** order events đến staging, **4/4** đến normalization, **4/4** đến enrichment và **4/4** đóng góp vào diagnostic aggregate (theo giả định và graph đã xác minh).
- Reference lookup matches **3/4** enriched rows; unmatched **1/4**, đúng với C-99 trong fixture complete.
- Stage normalization amount preservation FAIL **1/4** rows, tại S03→N03.

**Không** lấy `18 ancestors` làm “18 bản ghi nguồn” vì chúng bao gồm stages và references. **Không** cộng mọi amount của ancestors (raw/staging/normalized/enriched) thành doanh thu: đó là các **phiên bản của cùng dữ liệu** và sẽ bị đếm nhiều lần.

## 6. PostgreSQL: truy vết backward và forward trên đồ thị versioned

### 6.1. Cách đọc các cạnh để không tự tạo nguồn giả

Một bảng lineage production thường có:

```text
node_id, node_type, environment, tenant_id,
dataset_id, data_snapshot_id, business_key,
stage_run_id, schema_version, created_at

edge_id, source_node_id, target_node_id, edge_type,
transform_id, transform_version, pipeline_run_id,
source_snapshot_id, target_snapshot_id,
evidence_ref, committed_at
```

Các node và edges phải **cùng scope execution/snapshot** để không vẽ nhầm E03/v2 của hôm nay là cha N03/v1 của hôm qua. Một công cụ biết metadata catalog ở cấp bảng có thể tạo node relation-level nhưng **không tự chứng minh row-level lineage**, nhất là với joins/filters và UDF không instrument.

### 6.2. Truy vấn tự chứa 19 edges, tìm mọi ancestors của DAY01

Chạy SQL dưới đây trên PostgreSQL. Nó không tạo bảng và không cần dữ liệu production. `WITH RECURSIVE` đi **ngược chiều edges** (từ child tới các parents), chặn vòng lặp trong path và gom `DISTINCT node_id` khi một reference có nhiều đường tới cùng output.

```sql
WITH RECURSIVE
nodes(node_id,node_type) AS (
    VALUES
      ('E01'::text,'SOURCE_ORDER'::text),
      ('E02','SOURCE_ORDER'),
      ('E03','SOURCE_ORDER'),
      ('E04','SOURCE_ORDER'),
      ('S01','STAGING'),('S02','STAGING'),
      ('S03','STAGING'),('S04','STAGING'),
      ('N01','NORMALIZED'),('N02','NORMALIZED'),
      ('N03','NORMALIZED'),('N04','NORMALIZED'),
      ('A01','ENRICHED'),('A02','ENRICHED'),
      ('A03','ENRICHED'),('A04','ENRICHED'),
      ('R01','CUSTOMER_REFERENCE'),
      ('R02','CUSTOMER_REFERENCE'),
      ('DAY01','DIAGNOSTIC_AGGREGATE')
),
edges(parent_id,child_id,edge_kind) AS (
    VALUES
      ('E01'::text,'S01'::text,'COPY'::text),
      ('E02','S02','COPY'),
      ('E03','S03','COPY'),
      ('E04','S04','COPY'),
      ('S01','N01','NORMALIZE'),
      ('S02','N02','NORMALIZE'),
      ('S03','N03','NORMALIZE'),
      ('S04','N04','NORMALIZE'),
      ('N01','A01','ENRICH_BASE'),
      ('N02','A02','ENRICH_BASE'),
      ('N03','A03','ENRICH_BASE'),
      ('N04','A04','ENRICH_BASE'),
      ('R01','A01','REFERENCE_LOOKUP'),
      ('R02','A03','REFERENCE_LOOKUP'),
      ('R01','A04','REFERENCE_LOOKUP'),
      ('A01','DAY01','AGGREGATE_CONTRIBUTION'),
      ('A02','DAY01','AGGREGATE_CONTRIBUTION'),
      ('A03','DAY01','AGGREGATE_CONTRIBUTION'),
      ('A04','DAY01','AGGREGATE_CONTRIBUTION')
),
upstream_walk(node_id,hop_count,visit_path) AS (
    SELECT
        'DAY01'::text AS node_id,
        0::integer AS hop_count,
        ARRAY['DAY01'::text] AS visit_path
    UNION ALL
    SELECT
        e.parent_id,
        w.hop_count+1,
        w.visit_path || e.parent_id
    FROM upstream_walk AS w
    JOIN edges AS e
      ON e.child_id = w.node_id
    WHERE NOT (e.parent_id = ANY(w.visit_path))
      AND w.hop_count < 32
),
unique_ancestors AS (
    SELECT node_id,MIN(hop_count) AS shortest_hops
    FROM upstream_walk
    GROUP BY node_id
)
SELECT
    a.node_id,n.node_type,a.shortest_hops,
    COUNT(*) OVER () AS reachable_nodes_including_self,
    COUNT(*) FILTER (
        WHERE a.node_id<>'DAY01'
    ) OVER () AS distinct_upstream_nodes
FROM unique_ancestors AS a
JOIN nodes AS n USING(node_id)
ORDER BY shortest_hops,a.node_id;
```

### 6.3. Đọc kết quả và giải thích `distinct`

| Shortest hops upstream | Các nodes | Count |
|---:|---|---:|
| 0 | DAY01 | 1 |
| 1 | A01,A02,A03,A04 | 4 |
| 2 | N01,N02,N03,N04,R01,R02 | 6 |
| 3 | S01,S02,S03,S04 | 4 |
| 4 | E01,E02,E03,E04 | 4 |
| **Tổng** | **19 distinct reachable nodes** | **19** |

Tổng **18 ancestors**, không tính DAY01. `R01` có hai đường qua A01 và A04 nên có thể xuất hiện **nhiều path rows trong recursive walk**, nhưng **chỉ là một distinct node** trong kết quả `unique_ancestors`. Nếu tính số source roots là E01..E04, R01 và R02, đó là **6 roots**.

**Đừng cộng 19 rows thành “19 contributions vào tổng”**: chỉ có **4 edges AGGREGATE_CONTRIBUTION**, từ A01..A04 tới DAY01, và đúng phép tính của chúng là200+80+10+0=290. Các nodes tổ tiên khác là lịch sử/nguồn tham chiếu, không phải những khoản doanh thu cộng thêm.

**Depth limit 32 chỉ là guard kỹ thuật**, không bảo đảm trace đầy đủ nếu graph thật sâu hơn. Nếu chạm depth limit hoặc phát hiện cycle, trạng thái tracing phải là `INCOMPLETE/INVALID_GRAPH` và điều tra; không công bố “đã tìm tất cả ancestors”.

### 6.4. Forward impact từ E03

Đoạn độc lập sau có thể chạy mà không cần bảng phụ vì chỉ liệt kê nhánh liên quan E03:

```sql
WITH RECURSIVE
edges(parent_id,child_id) AS (
    VALUES
      ('E03'::text,'S03'::text),
      ('S03','N03'),
      ('N03','A03'),
      ('A03','DAY01')
),
forward_walk(node_id,hop_count,path) AS (
    SELECT 'E03'::text,0::integer,ARRAY['E03'::text]
    UNION ALL
    SELECT
        e.child_id,w.hop_count+1,w.path||e.child_id
    FROM forward_walk AS w
    JOIN edges AS e
      ON e.parent_id=w.node_id
    WHERE NOT (e.child_id=ANY(w.path))
)
SELECT node_id,hop_count
FROM forward_walk
WHERE node_id<>'E03'
ORDER BY hop_count,node_id;
-- S03 1
-- N03 2
-- A03 3
-- DAY01 4
```

Đây là *forward impact cone* theo **data-dependency edges được cấp**. Nó nói E03 **có thể ảnh hưởng** DAY01 chứ không tự chứng minh mức ảnh hưởng: phải biết expression, filters và sự thay đổi giá trị. Một change upstream có thể không đổi output (ví dụ filter bỏ record, hàm làm tròn giữ nguyên giá trị), nên downstream impact là **khả năng phụ thuộc**, còn actual observed change phải tính/replay.

### 6.5. Kiểm tra tính toàn vẹn trước khi tin vào đồ thị

Một graph kiểm toán cần kiểm tra:

```text
every edge.source and edge.target exists
no self-reference and no invalid cycle in execution lineage
every derived output has expected parent dependencies
source/target tenant and environment access rules respected
stage_run_id and snapshots immutable or revisioned
reference lookup edge uses committed as-of snapshot
aggregate contributor manifest matches actual edge set
source logical event IDs not multiplied by transport retries
```

Trong SQL minh họa, **19 nodes, 19 edges** được dựng bằng literal `VALUES` nên đã biết trước ID hợp lệ. Một production table có thể thiếu edges do instrumentation lỗi hoặc retention hết hạn. Không nên suy từ việc recursive query trả được vài rows rằng nguồn lineage đã đầy đủ.

### 6.6. Hai hướng trace phục vụ hai quyết định khác nhau

| Hướng | Câu hỏi | Đầu vào | Kết quả hành động |
|---|---|---|---|
| Backward | Vì sao report DAY01 sai? | Finding ID + output snapshot. | Khoanh E03/S03/N03 và transform version để kiểm. |
| Forward | Nếu sửa NORM-v2 hoặc E03, nơi nào bị ảnh hưởng? | Source stage/version và commit range. | Liệt kê A03, DAY01, downstream consumers thực tế, backfill plan. |

Nếu forward query chỉ tìm trong đồ thị 19 nodes minh họa, nó chưa bao gồm billing/alerts/export consumers ngoài graph. Production impact analysis phải kiểm **consumer inventory**, contract subscriptions và lineage coverage trước khi khẳng định blast radius đã đầy đủ.

## 7. PostgreSQL: xác định công đoạn đầu tiên làm giá trị sai

### 7.1. Ý tưởng kiểm tra theo bất biến, không theo cảm giác

Khi stage được khai báo **bảo toàn amount**, ta có invariant:

\[
\forall r:\quad
\mathrm{normalizedAmount}(r)
=\mathrm{stagingDeclaredTotal}(r).
\]

Với diagnostic aggregate dùng cùng bốn rows:

\[
\mathrm{DiagnosticTotal}
=\sum_{r\in\mathrm{enrichedRows}}\mathrm{amount}(r).
\]

Nếu normalized amount khác staging declared total cho một row, lỗi phát sinh **tại cạnh stage đó** trong phạm vi invariant, dù aggregate sau vẫn tính SUM đúng. Nếu số lượng records bị thiếu/nhân lên, phải kiểm expected→actual row identity trước khi so tổng, vì hai sai lệch ngược chiều có thể triệt tiêu.

### 7.2. Truy vấn đầy đủ trên PostgreSQL, không cần bảng có sẵn

CTE sau dựng 4 logical source events, 5 receipts, reference fixture, staging, normalization có defect E03, left join và diagnostic SUM. Nó sinh đúng **4 findings**, đồng thời báo số kiểm soát ở từng tầng. Các phép toán dùng `numeric` để tránh sai số floating-point trong tiền.

```sql
WITH
raw_orders(
    event_id,order_id,customer_id,
    quantity,unit_price,declared_total
) AS (
    VALUES
      ('E01'::text,'O-1001'::text,'C-01'::text,
       2::integer,100::numeric,200::numeric),
      ('E02','O-1002','C-99',1,80,80),
      ('E03','O-1003','C-02',2,50,100),
      ('E04','O-1004','C-01',0,20,0)
),
receipts(receipt_id,event_id,event_version,payload_tag) AS (
    VALUES
      ('receipt-01'::text,'E01'::text,'v1'::text,'h01'::text),
      ('receipt-02','E02','v1','h02'),
      ('receipt-03','E03','v1','h03'),
      ('receipt-04','E04','v1','h04'),
      ('receipt-05','E01','v1','h01')
),
receipt_identity_profile AS (
    SELECT
        event_id,
        COUNT(*) AS physical_receipt_n,
        COUNT(DISTINCT ROW(event_version,payload_tag))
          AS payload_variant_n
    FROM receipts
    GROUP BY event_id
),
stage AS (
    SELECT
        'S' || substr(event_id,2) AS stage_node_id,
        event_id,order_id,customer_id,
        quantity,unit_price,declared_total
    FROM raw_orders
),
normalized AS (
    SELECT
        'N' || substr(event_id,2) AS norm_node_id,
        stage_node_id,event_id,order_id,customer_id,
        quantity,unit_price,declared_total,
        CASE
            WHEN event_id='E03'
              THEN declared_total / 10  -- BUG giả lập ở NORM-v2
            ELSE declared_total
        END::numeric AS normalized_amount
    FROM stage
),
customer_reference(ref_node_id,customer_id) AS (
    VALUES
       ('R01'::text,'C-01'::text),
       ('R02','C-02')
),
enriched AS (
    SELECT
        'A' || substr(n.event_id,2) AS enrich_node_id,
        n.*,
        c.ref_node_id,
        n.normalized_amount AS amount
    FROM normalized AS n
    LEFT JOIN customer_reference AS c
      ON c.customer_id=n.customer_id
),
diagnostic_aggregate AS (
    SELECT
        'DAY01'::text AS report_node_id,
        SUM(amount) AS observed_total
    FROM enriched
),
source_control AS (
    SELECT SUM(declared_total) AS source_control_total
    FROM raw_orders
),
findings(finding_id,impacted_node_id,reason_code) AS (
    SELECT
        'F-QTY-04'::text,
        r.event_id,
        'NON_POSITIVE_QUANTITY'::text
    FROM raw_orders AS r
    WHERE r.quantity<=0

    UNION ALL
    SELECT
        'F-REF-02',e.enrich_node_id,
        'UNKNOWN_CUSTOMER_REFERENCE'
    FROM enriched AS e
    WHERE e.customer_id IS NOT NULL
      AND e.ref_node_id IS NULL
      -- Chỉ FAIL với reference manifest complete
      -- ở snapshot CUSTOMERS-snap-v1.

    UNION ALL
    SELECT
        'F-NORM-03',n.norm_node_id,
        'TRANSFORM_AMOUNT_MISMATCH'
    FROM normalized AS n
    WHERE n.normalized_amount
          IS DISTINCT FROM n.declared_total

    UNION ALL
    SELECT
        'F-DAY-01',a.report_node_id,
        'DIAGNOSTIC_TOTAL_MISMATCH'
    FROM diagnostic_aggregate AS a
    CROSS JOIN source_control AS s
    WHERE a.observed_total
          IS DISTINCT FROM s.source_control_total
),
stats AS (
    SELECT
        (SELECT COUNT(*) FROM receipts)
            AS physical_receipts,
        (SELECT COUNT(*) FROM receipt_identity_profile)
            AS logical_event_ids,
        (SELECT COALESCE(
           SUM(physical_receipt_n-1)
           FILTER (WHERE payload_variant_n=1),0)
         FROM receipt_identity_profile)
            AS verified_duplicate_receipts,
        (SELECT COUNT(*) FROM receipt_identity_profile
         WHERE payload_variant_n>1)
            AS identity_conflicts,
        (SELECT COUNT(*) FROM stage)
            AS staging_rows,
        (SELECT COUNT(*) FROM normalized)
            AS normalized_rows,
        (SELECT COUNT(*) FROM enriched)
            AS enriched_rows,
        (SELECT COUNT(*) FROM enriched
         WHERE ref_node_id IS NOT NULL)
            AS matched_reference_rows,
        (SELECT COUNT(*) FROM enriched
         WHERE ref_node_id IS NULL)
            AS unmatched_reference_rows,
        (SELECT source_control_total FROM source_control)
            AS source_total,
        (SELECT observed_total FROM diagnostic_aggregate)
            AS diagnostic_total
)
SELECT
    f.finding_id,f.impacted_node_id,f.reason_code,
    s.physical_receipts,s.logical_event_ids,
    s.verified_duplicate_receipts,s.identity_conflicts,
    s.staging_rows,s.normalized_rows,s.enriched_rows,
    s.matched_reference_rows,s.unmatched_reference_rows,
    s.source_total,s.diagnostic_total,
    s.diagnostic_total-s.source_total AS diagnostic_delta
FROM findings AS f
CROSS JOIN stats AS s
ORDER BY f.finding_id;
```

### 7.3. Kết quả mong đợi

Truy vấn trả **4 rows**, một dòng trên mỗi finding:

| Finding ID | Impacted node | Reason |
|---|---|---|
| F-DAY-01 | DAY01 | DIAGNOSTIC_TOTAL_MISMATCH |
| F-NORM-03 | N03 | TRANSFORM_AMOUNT_MISMATCH |
| F-QTY-04 | E04 | NON_POSITIVE_QUANTITY |
| F-REF-02 | A02 | UNKNOWN_CUSTOMER_REFERENCE |

Trên cả bốn dòng, các cột stats lặp:

```text
physical_receipts          = 5
logical_event_ids          = 4
verified_duplicate_receipts= 1
identity_conflicts         = 0
staging_rows               = 4
normalized_rows            = 4
enriched_rows              = 4
matched_reference_rows     = 3
unmatched_reference_rows   = 1
source_total               = 380
diagnostic_total           = 290
diagnostic_delta           = -90
```

**Không SUM các stats trên bốn findings**, vì đó là **một run-level measurement được lặp**, không phải bốn bản khác nhau của source. Muốn đo total findings, đếm 4 rows; muốn đo source orders, đếm 4 logical IDs; muốn đo receipts, đếm5.

### 7.4. Anti-join cho reference: ba trạng thái khác nhau

Trong ví dụ, customer reference chỉ có C-01 và C-02, và **manifest xác nhận hoàn tất theo cutoff**. Vì thế C-99 có thể được gắn `UNKNOWN_CUSTOMER_REFERENCE` theo rule của fixture.

Với production:

| Tình huống | DQ outcome được phép |
|---|---|
| Customer ID NULL/missing | `MISSING_CUSTOMER_ID` (completeness); không chạy reference check vô nghĩa. |
| Customer ID C-99, snapshot complete, không match | `UNKNOWN_CUSTOMER_REFERENCE` (referential consistency). |
| Snapshot chưa tải xong/hết hạn/không có reference coverage | `NOT_EVALUATED_REFERENCE_UNAVAILABLE`, không gắn FAIL reference giả. |
| Join ra hai reference rows cùng key khi contract unique | `REFERENCE_DUPLICATE_KEY`/join cardinality anomaly; không chọn row bất kỳ. |
| ID match nhưng as-of không trong khoảng hiệu lực | `REFERENCE_TEMPORAL_MISMATCH` theo contract, cần historical snapshot. |

**LEFT JOIN không có match không tự chứng minh khách hàng ngoài đời không tồn tại**. Nó chỉ chứng minh **không có match trong snapshot và join predicate cụ thể**. Source completeness/reference authority mới quyết định ý nghĩa nghiệp vụ.

### 7.5. Cùng tổng có thể che lỗi hai chiều

Một kiểm tra tổng đơn thuần có thể PASS dù hai rows sai đối nhau:

```text
S03=100 -> N03=90  delta=-10
S04=0   -> N04=10  delta=+10
overall source_total == normalized_total
```

Tổng chênh lệch 0 **không** có nghĩa 4/4 records đúng. Vì vậy đối soát tốt phải có:

- Row identity coverage (`expected IDs ↔ observed IDs`).
- Row count, duplicate/unique business keys.
- Field/row-level invariants và mismatch count.
- Aggregate control total, min/max/sum/null counts.
- Reference cardinality / as-of validation.
- Quarantine/exclusion reasons và source manifest.

Chọn phép invariant theo stage: một phép quy đổi tiền tệ hợp lệ có thể **cố ý làm amount đổi**, khi đó không được áp mặc định `normalized=staging`; cần formula và FX-rate snapshot để tính expected normalized.

### 7.6. Về phạm vi thực tế của SQL ví dụ

Các bảng `raw_orders,stage,normalized,enriched` trong CTE chỉ là **fixture test**, không tạo bảng production. Nó cố ý inject bug ở `E03` để bài học có một causal boundary đã biết. Trên pipeline thật, đừng hard-code `CASE WHEN event_id='E03' THEN amount/10` để minh họa sửa lỗi; hãy kiểm code/config runtime, so transformation expressions và rerun trong môi trường được phép.

Truy vấn không tự kiểm byte-level raw JSON, source manifest hay chain-of-custody; nó cũng không chứng minh reference snapshot là authoritative nếu ta bỏ giả định đã nêu. Code SQL đưa ra **đối chiếu có thể tính được** trong dataset giả, còn kết luận RCA ở production cần thêm provenance từ ingest/build/evaluation.

## 8. Java 17: dựng provenance graph, tìm ancestors và xác định delta

### 8.1. Thiết kế đơn giản nhưng tách đúng identity

JDK 17 thuần có thể dựng một execution-level lineage graph bằng `record`, `Map`, `List` và `BigDecimal`. Bài thực hành không cần JSON library, database, HTTP, broker hay truy cập production:

- `RawOrder` mô tả một **logical source event**.
- `Receipt` mô tả **một delivery** của cùng event có thể lặp.
- `NodeType` lưu loại stage, `Edge` lưu hướng phụ thuộc.
- `Finding` chứa ID, impacted node, rule và reason.
- `Audit` giữ kết quả đếm, totals, graph và evidence để so với oracle.

Java sử dụng chính dữ liệu bốn orders ở mục 5. `E03` được cố ý xử lý bằng transform `NORM-v2` sai: amount10 từ declared100; các rows khác giữ amount. Java tính số rows và edges, kiểm dedupe, trích ancestor/descendant sets và đối chiếu bốn quality findings.

### 8.2. Lớp `LineageRcaDemo.java`, phần mô hình và thuật toán

Lưu toàn bộ mã từ hai khối Java liên tiếp bên dưới vào **một file `LineageRcaDemo.java`**: khối này mở class và định nghĩa hàm, khối ở mục 8.3 hoàn tất `main` rồi đóng class. Khi sao chép cần **ghép phần thân code của cả hai khối** (không chèn Markdown headings vào source).

```java
import java.math.BigDecimal;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class LineageRcaDemo {
    record RawOrder(
        String eventId, String orderId, String customerId,
        int quantity, BigDecimal unitPrice,
        BigDecimal declaredTotal, String sourceVersion
    ) {}
    record Receipt(String receiptId, RawOrder payload) {}
    record Edge(String parent, String child, String edgeKind) {}
    record Finding(
        String findingId, String impactedNode,
        String ruleId, String reasonCode
    ) {}
    record Audit(
        int physicalReceipts,
        int logicalSourceEvents,
        int verifiedRetries,
        int stagingRows,
        int normalizedRows,
        int enrichedRows,
        int matchedReferenceRows,
        BigDecimal rawControlTotal,
        BigDecimal diagnosticTotal,
        Map<String,String> nodeTypes,
        Map<String,BigDecimal> nodeAmounts,
        List<Edge> edges,
        List<Finding> findings
    ) {}

    private LineageRcaDemo() {}

    static BigDecimal d(String value) {
        return new BigDecimal(value);
    }

    static String suffix(String eventId) {
        if (!eventId.matches("E[0-9]{2}")) {
            throw new IllegalArgumentException(
                "UNEXPECTED_FIXTURE_EVENT_ID");
        }
        return eventId.substring(1);
    }

    static List<Receipt> goldenReceipts() {
        RawOrder e01 = new RawOrder(
            "E01","O-1001","C-01",2,d("100"),d("200"),"v1");
        RawOrder e02 = new RawOrder(
            "E02","O-1002","C-99",1,d("80"),d("80"),"v1");
        RawOrder e03 = new RawOrder(
            "E03","O-1003","C-02",2,d("50"),d("100"),"v1");
        RawOrder e04 = new RawOrder(
            "E04","O-1004","C-01",0,d("20"),d("0"),"v1");
        return List.of(
            new Receipt("receipt-01",e01),
            new Receipt("receipt-02",e02),
            new Receipt("receipt-03",e03),
            new Receipt("receipt-04",e04),
            new Receipt("receipt-05",e01) // exact retry
        );
    }

    static Audit execute(List<Receipt> receipts) {
        Objects.requireNonNull(receipts);
        // Fixture: eventId globally unique trong tenant training.
        // Production: source + tenant + eventId + version.
        Map<String,RawOrder> canonical =
            new LinkedHashMap<>();
        Set<String> seenReceiptIds = new HashSet<>();
        int verifiedRetries = 0;
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            if (!seenReceiptIds.add(receipt.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_RECEIPT_ID");
            }
            RawOrder payload = Objects.requireNonNull(
                receipt.payload());
            RawOrder previous = canonical.putIfAbsent(
                payload.eventId(),payload);
            if (previous != null) {
                if (!previous.equals(payload)) {
                    throw new IllegalStateException(
                        "SOURCE_ID_PAYLOAD_CONFLICT");
                }
                verifiedRetries++;
            }
        }

        Map<String,String> nodes = new LinkedHashMap<>();
        Map<String,BigDecimal> amountAtNode =
            new LinkedHashMap<>();
        List<Edge> edges = new ArrayList<>();
        List<Finding> findings = new ArrayList<>();
        Map<String,String> referenceByCustomer = Map.of(
            "C-01","R01","C-02","R02");
        nodes.put("R01","CUSTOMER_REFERENCE");
        nodes.put("R02","CUSTOMER_REFERENCE");

        BigDecimal rawTotal = BigDecimal.ZERO;
        BigDecimal diagnosticTotal = BigDecimal.ZERO;
        int matchedRefs = 0;
        int stageRows = 0;
        int normRows = 0;
        int enrichedRows = 0;

        for (RawOrder r : canonical.values()) {
            String suffix = suffix(r.eventId());
            String e = r.eventId();
            String s = "S" + suffix;
            String n = "N" + suffix;
            String a = "A" + suffix;
            nodes.put(e,"SOURCE_ORDER");
            nodes.put(s,"STAGING");
            nodes.put(n,"NORMALIZED");
            nodes.put(a,"ENRICHED");

            BigDecimal staged = r.declaredTotal();
            // Cố ý tái hiện fault NORM-v2 đúng trên E03.
            BigDecimal normalized = e.equals("E03")
                ? staged.movePointLeft(1) : staged;
            BigDecimal enriched = normalized; // join không đổi amount

            amountAtNode.put(e,r.declaredTotal());
            amountAtNode.put(s,staged);
            amountAtNode.put(n,normalized);
            amountAtNode.put(a,enriched);
            edges.add(new Edge(e,s,"COPY"));
            edges.add(new Edge(s,n,"NORMALIZE"));
            edges.add(new Edge(n,a,"ENRICH_BASE"));
            edges.add(new Edge(a,"DAY01","AGGREGATE_CONTRIBUTION"));

            rawTotal = rawTotal.add(r.declaredTotal());
            diagnosticTotal = diagnosticTotal.add(enriched);
            stageRows++;
            normRows++;
            enrichedRows++;

            if (r.quantity() <= 0) {
                findings.add(new Finding(
                    "F-QTY-04",e,"DQ-QTY",
                    "NON_POSITIVE_QUANTITY"));
            }
            if (normalized.compareTo(staged) != 0) {
                findings.add(new Finding(
                    "F-NORM-03",n,"DQ-AMOUNT-PRESERVATION",
                    "TRANSFORM_AMOUNT_MISMATCH"));
            }
            // Customer reference fixture đã xác nhận complete.
            String refNode = referenceByCustomer.get(r.customerId());
            if (refNode == null) {
                findings.add(new Finding(
                    "F-REF-02",a,"DQ-CUSTOMER-REF",
                    "UNKNOWN_CUSTOMER_REFERENCE"));
            } else {
                edges.add(new Edge(refNode,a,"REFERENCE_LOOKUP"));
                matchedRefs++;
            }
        }
        nodes.put("DAY01","DIAGNOSTIC_AGGREGATE");
        amountAtNode.put("DAY01",diagnosticTotal);
        if (diagnosticTotal.compareTo(rawTotal) != 0) {
            findings.add(new Finding(
                "F-DAY-01","DAY01","DQ-CONTROL-TOTAL",
                "DIAGNOSTIC_TOTAL_MISMATCH"));
        }

        findings.sort(
            Comparator.comparing(Finding::findingId));
        validateGraph(nodes,edges);
        return new Audit(
            receipts.size(),canonical.size(),verifiedRetries,
            stageRows,normRows,enrichedRows,matchedRefs,
            rawTotal,diagnosticTotal,
            Map.copyOf(nodes),Map.copyOf(amountAtNode),
            List.copyOf(edges),List.copyOf(findings));
    }

    static void validateGraph(
        Map<String,String> nodeTypes, List<Edge> edges
    ) {
        Map<String,Integer> indegree = new HashMap<>();
        Map<String,List<String>> children = new HashMap<>();
        Set<Edge> seenEdges = new HashSet<>();
        for (String node : nodeTypes.keySet()) indegree.put(node,0);

        for (Edge edge : edges) {
            if (!nodeTypes.containsKey(edge.parent())
                || !nodeTypes.containsKey(edge.child())
                || edge.parent().equals(edge.child())
                || !seenEdges.add(edge)) {
                throw new IllegalStateException(
                    "INVALID_OR_DUPLICATE_LINEAGE_EDGE");
            }
            children.computeIfAbsent(
                edge.parent(),ignored -> new ArrayList<>()
            ).add(edge.child());
            indegree.merge(edge.child(),1,Integer::sum);
        }
        // Kahn topological check để không im lặng bỏ cycle.
        Deque<String> ready = new ArrayDeque<>();
        indegree.forEach((node,degree) -> {
            if (degree==0) ready.add(node);
        });
        int visited=0;
        while (!ready.isEmpty()) {
            String node = ready.removeFirst();
            visited++;
            for (String next : children.getOrDefault(
                     node,List.of())) {
                int degree = indegree.merge(next,-1,Integer::sum);
                if (degree==0) ready.addLast(next);
            }
        }
        if (visited!=nodeTypes.size()) {
            throw new IllegalStateException(
                "LINEAGE_GRAPH_CYCLE");
        }
    }

    static Set<String> traverse(
        String start, List<Edge> edges, boolean backwards
    ) {
        Map<String,List<String>> neighbors = new HashMap<>();
        for (Edge edge : edges) {
            String from = backwards ? edge.child() : edge.parent();
            String to = backwards ? edge.parent() : edge.child();
            neighbors.computeIfAbsent(
                from,ignored -> new ArrayList<>()).add(to);
        }
        Set<String> visited = new HashSet<>();
        Deque<String> queue = new ArrayDeque<>();
        queue.add(start);
        while (!queue.isEmpty()) {
            String current = queue.removeFirst();
            if (!visited.add(current)) continue;
            for (String neighbor : neighbors.getOrDefault(
                    current,List.of())) {
                if (!visited.contains(neighbor)) queue.addLast(neighbor);
            }
        }
        return Set.copyOf(visited); // có tính cả start
    }

    static void expect(
        boolean condition, String failure
    ) {
        if (!condition) throw new IllegalStateException(failure);
    }

    static void expectAmount(
        BigDecimal actual, String expected
    ) {
        expect(actual != null
            && actual.compareTo(d(expected))==0,
            "UNEXPECTED_AMOUNT: expected=" + expected);
    }
```

### 8.3. Phần `main`, các điều kiện kiểm tra golden result và dấu đóng class

**Nối ngay khối sau vào cuối thân class của khối 8.2**, trước khi tạo `LineageRcaDemo.java` để compile. Nếu copy cả Markdown code fences nguyên xi hoặc bỏ dấu `}` cuối, Java sẽ không biên dịch được.

```java
    public static void main(String[] args) {
        Audit audit = execute(goldenReceipts());

        expect(audit.physicalReceipts()==5,
            "PHYSICAL_RECEIPT_COUNT");
        expect(audit.logicalSourceEvents()==4,
            "LOGICAL_SOURCE_EVENT_COUNT");
        expect(audit.verifiedRetries()==1,
            "REDUPLICATION_COUNT");
        expect(audit.stagingRows()==4
            && audit.normalizedRows()==4
            && audit.enrichedRows()==4,
            "STAGE_ROW_LOSS_OR_DUPLICATION");
        expect(audit.matchedReferenceRows()==3,
            "REFERENCE_MATCH_COUNT");
        expect(audit.nodeTypes().size()==19,
            "LINEAGE_NODE_COUNT");
        expect(audit.edges().size()==19,
            "LINEAGE_EDGE_COUNT");

        expectAmount(audit.rawControlTotal(),"380");
        expectAmount(audit.diagnosticTotal(),"290");
        expectAmount(
            audit.diagnosticTotal().subtract(
                audit.rawControlTotal()),"-90");
        expectAmount(audit.nodeAmounts().get("S03"),"100");
        expectAmount(audit.nodeAmounts().get("N03"),"10");
        expectAmount(audit.nodeAmounts().get("A03"),"10");

        Set<String> ancestors = traverse(
            "DAY01",audit.edges(),true);
        Set<String> e03Downstream = traverse(
            "E03",audit.edges(),false);
        Set<String> r01Downstream = traverse(
            "R01",audit.edges(),false);
        expect(ancestors.size()==19,
            "DAY01_ANCESTORS_INCLUDING_SELF");
        expect(e03Downstream.equals(
            Set.of("E03","S03","N03","A03","DAY01")),
            "E03_FORWARD_LINEAGE");
        expect(r01Downstream.equals(
            Set.of("R01","A01","A04","DAY01")),
            "REFERENCE_FAN_OUT");

        Set<Finding> expectedFindings = Set.of(
            new Finding("F-QTY-04","E04","DQ-QTY",
                "NON_POSITIVE_QUANTITY"),
            new Finding("F-REF-02","A02","DQ-CUSTOMER-REF",
                "UNKNOWN_CUSTOMER_REFERENCE"),
            new Finding("F-NORM-03","N03",
                "DQ-AMOUNT-PRESERVATION",
                "TRANSFORM_AMOUNT_MISMATCH"),
            new Finding("F-DAY-01","DAY01",
                "DQ-CONTROL-TOTAL",
                "DIAGNOSTIC_TOTAL_MISMATCH")
        );
        expect(audit.findings().size()==4
            && new HashSet<>(audit.findings())
                      .equals(expectedFindings),
            "GOLDEN_FINDING_ORACLE_MISMATCH");

        audit.findings().forEach(f ->
            System.out.println(
                f.findingId()+" "+f.impactedNode()
                +" "+f.reasonCode()));
        System.out.println(
            "PASS: receipts=5, logical=4, retry=1,"
            +" nodes=19, edges=19, ancestors=18,"
            +" downstream_E03=4, findings=4,"
            +" raw=380, normalized=290, delta=-90");
    }
}
```

### 8.4. Kết quả dự kiến khi chạy `main`

Sau khi ghép hai khối Java thành một file, trong môi trường JDK 17:

```text
javac LineageRcaDemo.java
java LineageRcaDemo
```

Kết quả dự kiến (findings đã sort theo ID):

```text
F-DAY-01 DAY01 DIAGNOSTIC_TOTAL_MISMATCH
F-NORM-03 N03 TRANSFORM_AMOUNT_MISMATCH
F-QTY-04 E04 NON_POSITIVE_QUANTITY
F-REF-02 A02 UNKNOWN_CUSTOMER_REFERENCE
PASS: receipts=5, logical=4, retry=1, nodes=19, edges=19, ancestors=18, downstream_E03=4, findings=4, raw=380, normalized=290, delta=-90
```

Đây là **expected output suy ra từ golden fixture**; không phải lời xác nhận chương trình đã được compile hoặc chạy trong quá trình biên soạn. Kiểm tra thực thi/unit tests sẽ được xử lý ở bước QA chuyên biệt.

### 8.5. Những bất biến của chương trình

| Bất biến | Cách bảo vệ |
|---|---|
| One logical event per source event/version trong fixture | Map canonical event ID; same-ID payload khác → conflict. |
| Dedupe không xóa lỗi nguồn | E04 vẫn có finding QTY; E01 retry không nhân order. |
| Amount không được tự sửa im lặng | `nodeAmounts` giữ raw/stage/norm/enrich để đối chiếu. |
| Đồ thị có tính hợp lệ | Kiểm missing endpoints, self-edge, repeated exact edge và DAG topological order. |
| Multi-parent lineage | Enriched row có normalized parent và matched reference parent. |
| Shared reference không bị đếm thành nhiều nodes | R01 là một node, có hai edges sang A01/A04. |
| Blast radius được giữ theo source | `E03` đến bốn downstream nodes; có tập Set distinct. |
| Test oracle không chỉ kiểm count | So chính xác `Finding(findingId,node,rule,reason)`. |
| Money math chính xác | `BigDecimal`, không dùng `double` để so giá trị tiền. |

**Không nhân đôi edges reference vì cùng khách hàng xuất hiện hai orders:** R01→A01 và R01→A04 là **hai dependency edges hợp lệ** cùng một source reference node, không phải graph duplication.

### 8.6. Ranh giới code Java và dữ liệu JSON thật

Code này biểu diễn **raw payload đã được chấp nhận** bằng record, nên chưa xử lý:

- Raw JSON syntax errors, duplicate object keys, malformed encoding.
- Quantity null/missing/sai kiểu; `int` không biểu diễn sự vắng mặt.
- Multi-tenant event ID collision hoặc event revisions v1/v2 với cùng business key.
- Time travel snapshots, source watermark, CDC retract/compensate và reference temporal join.
- Durable checkpoint, database transactions, exactly-once effect/notification outbox.
- PII masking, access control, raw evidence retention hoặc thực thi external replay.

Trong production, thêm parsing/schema validation và event identity theo `(source,tenant,event_id,event_version)`; khi payload đi tới nhiều targets, capture edges cho **từng output được commit**, không chỉ lời khai thiết kế pipeline. Đừng dùng `Map.equals` của record như bằng chứng raw JSON byte-for-byte identical; parser có thể normalize representations, cần raw digest/canonical semantics và immutable source refs theo contract.

### 8.7. Parity SQL–Java cần kiểm gì?

Chỉ so `delta=-90` là chưa đủ. Một test regression mạnh cần so:

```text
receipt_count=5
logical_event_count=4
verified_retry_count=1
node_ids and node_types = exact 19-member set
typed directed edges    = exact 19-member set
DAY01 unique ancestors  = 18 upstream nodes
E03 forward descendants = S03,N03,A03,DAY01
reference_matches=3 and no_match=1
FINDINGS exact (ID,node,rule,reason) = 4 records
raw_total=380,diagnostic_total=290,delta=-90
```

Hai implementation cùng đếm 19 edges nhưng nối sai `R02→A02` thay vì `R02→A03` **không đạt parity**, vì đã thay đổi provenance. Hai implementation cùng trả tổng290 nhưng một bên lỗi E03 và bên kia lỗi E04 cũng **không đạt**. Parity phải đến từ **đúng entity identity, stage values, evidence và edge semantics**.

## 9. Thiết kế lineage ledger dùng được cho điều tra production

### 9.1. Vì sao cần nhiều bảng thay vì một chuỗi path?

Một field dạng `origin_path='/raw/orders/E03'` không ghi được:

- Source event E03 có **phiên bản nào**, raw bytes nào và rule/code nào chạy?
- Một output có **nhiều parents** từ joins, references, aggregations.
- Một source góp vào **nhiều outputs** hoặc bị filter bỏ với reason.
- Lookup sử dụng **reference as-of** nào?
- Field `amount` được tính theo expression nào, rounding/scale/currency nào?
- Khi corrected source event hoặc transform logic đổi, output version nào được commit?

Một kiến trúc tối thiểu tách:

1. **Lineage node ledger:** các phiên bản dữ liệu/row/result đã tồn tại hoặc decision nodes.
2. **Lineage edge ledger:** quan hệ parent→child đã được xác minh theo committed execution.
3. **Field derivation ledger:** input fields và expression tạo ra output field.
4. **Execution manifest:** inputs/outputs expected, source offsets, rule/transform versions, as-of cutoffs.
5. **DQ finding ledger:** rule outcome, target node, evidence và classification.
6. **Correction/replay ledger:** before/after versions, replaced materializations, compensation and approvals.

**Không tạo relation edge cho nguồn không match**: việc lookup C-99 không match được ghi như `LOOKUP_NO_MATCH` decision với reference snapshot ID/cutoff, không phải cạnh từ một reference row giả.

### 9.2. Lược đồ PostgreSQL minh họa cho row-level graph

DDL dưới đây là **thiết kế tham khảo**, không cần chạy để thực hiện các ví dụ `WITH VALUES` trước đó. Nó giả định mọi reference node được ghi dưới **execution scope** như một alias cho immutable reference snapshot row; production có thể đặt global node namespace và authorization model riêng.

```sql
CREATE TABLE dq_lineage_nodes (
    environment          text NOT NULL,
    tenant_id            text NOT NULL,
    execution_run_id     text NOT NULL,
    node_id              text NOT NULL,
    node_type            text NOT NULL,
    dataset_id           text NOT NULL,
    snapshot_ref         text NOT NULL,
    schema_version       text NOT NULL,
    entity_key_digest    text,
    source_event_version text,
    event_time           timestamptz,
    committed_at         timestamptz NOT NULL,
    PRIMARY KEY (
        environment,tenant_id,execution_run_id,node_id
    )
);

CREATE TABLE dq_lineage_edges (
    environment         text NOT NULL,
    tenant_id           text NOT NULL,
    execution_run_id    text NOT NULL,
    parent_node_id      text NOT NULL,
    child_node_id       text NOT NULL,
    edge_kind           text NOT NULL,
    transform_version   text,
    expression_ref      text,
    evidence_ref        text,
    committed_at        timestamptz NOT NULL,
    PRIMARY KEY (
        environment,tenant_id,execution_run_id,
        parent_node_id,child_node_id,edge_kind
    ),
    FOREIGN KEY (
        environment,tenant_id,execution_run_id,parent_node_id
    ) REFERENCES dq_lineage_nodes (
        environment,tenant_id,execution_run_id,node_id
    ),
    FOREIGN KEY (
        environment,tenant_id,execution_run_id,child_node_id
    ) REFERENCES dq_lineage_nodes (
        environment,tenant_id,execution_run_id,node_id
    ),
    CHECK (parent_node_id <> child_node_id)
);

CREATE TABLE dq_field_derivations (
    environment          text NOT NULL,
    tenant_id            text NOT NULL,
    execution_run_id     text NOT NULL,
    output_node_id       text NOT NULL,
    output_field_pointer text NOT NULL,
    input_node_id        text NOT NULL,
    input_field_pointer  text NOT NULL,
    expression_ref       text NOT NULL,
    expression_version   text NOT NULL,
    transform_config_ref text,
    PRIMARY KEY (
        environment,tenant_id,execution_run_id,
        output_node_id,output_field_pointer,
        input_node_id,input_field_pointer,
        expression_ref,expression_version
    )
);
```

**Giới hạn DDL:** foreign keys của edge ledger bảo vệ node endpoints nhưng **không tự kiểm DAG/cycles, reference temporal correctness, tenant authorization, retention hoặc completeness**. `dq_field_derivations` cần các foreign keys/validation bổ sung nếu được triển khai thật. Các primary keys nêu **một lựa chọn uniqueness**; nếu một expression có nhiều dependency instances cùng field node, cần thêm stable dependency ID, không âm thầm gộp edges khác nhau.

### 9.3. Gắn field lineage đúng với amount E03

Ví dụ field derivations:

| Output | Field | Input | Field | Expression / stage |
|---|---|---|---|---|
| S03 | `/declaredTotal` | E03 | `/declaredTotal` | `COPY-v1` |
| N03 | `/amount` | S03 | `/declaredTotal` | `NORM-v2`, **bug injected** |
| A03 | `/amount` | N03 | `/amount` | `ENRICH-v1`, preserve amount |
| DAY01 | `/totalAmount` | A01 | `/amount` | `SUM-v1` |
| DAY01 | `/totalAmount` | A02 | `/amount` | `SUM-v1` |
| DAY01 | `/totalAmount` | A03 | `/amount` | `SUM-v1` |
| DAY01 | `/totalAmount` | A04 | `/amount` | `SUM-v1` |

Với `N03.amount`, field lineage trỏ tới **S03.declaredTotal** chứ không phải reference R02: customer lookup tại A03 **không tạo ra amount** trong contract của fixture. Điều này giúp đặt **tập giả thuyết nguyên nhân đúng trường**. Nếu một transform dùng phí giao hàng theo khu vực từ reference R02 để tính amount, lúc ấy R02 **phải** xuất hiện trong field derivations của amount.

Một transform computed field có thể phụ thuộc nhiều inputs:

```text
line_total = quantity * unit_price
input dependencies:
  /quantity
  /unitPrice
output:
  /lineTotal
formula version:
  PRICE_MULTIPLY-v3, scale and rounding policy
```

Không chỉ lưu `expression_text` nếu code thật dùng Java UDF/version/config khác; nên có build ID/digest, entrypoint, versioned config và input/output snapshots.

### 9.4. Lineage cho filter, quarantine và dropped rows

Một pipeline có thể reject E04 vì `quantity=0`. Nếu không ghi gì sau source, người điều tra thấy E04 **biến mất** và phải đoán do lỗi ingestion hay filter. Thiết kế tốt hơn:

```text
E04 (source event)
  -> S04 (staged)
  -> DQ-REJECT-04 (FILTER_DECISION,
                   rule=DQ-QTY-v1,
                   reason=NON_POSITIVE_QUANTITY)
  -> quarantine_ref / rejected_rows_manifest
```

Đây là **một graph production-policy khác** với golden diagnostic graph, nơi E04 vẫn được đưa vào diagnostic aggregate để đối soát. **Không cộng node DQ-REJECT-04 vào số 19 nodes** khi đọc kết quả golden dataset; phải chọn đúng execution/run/snapshot.

Nếu cần chứng minh đầy đủ:

\[
\mathrm{IngestedLogicalRows}
=\mathrm{AcceptedRows}
+\mathrm{RejectedRows}
+\mathrm{HeldRows}
+\mathrm{DeferredRows}
\]

với điều kiện các trạng thái **loại trừ nhau tại một cutoff** và mỗi logical row được đếm đúng một lần. Nếu một row vừa bị quarantine rồi replay và accepted, phải chọn snapshot/status hiện tại hoặc dùng **event history** với version, không đếm nó hai lần trong một partition của phương trình.

### 9.5. As-of reference phải được gắn với edge

Customer C-01 có thể đang ACTIVE hôm nay nhưng đã INACTIVE vào event time của một order cũ. Một enrichment cần ghi:

```text
lookup_key=C-01
reference_dataset=CUSTOMERS
reference_snapshot=CUSTOMERS-snap-v1
lookup_as_of=2026-12-09T10:00:00Z
validity_predicate=valid_from <= as_of < valid_to
matched_ref_node=R01
join_cardinality=ONE_MATCH
```

Nếu source đã được sửa lịch sử hoặc bảng tham chiếu là **slowly changing dimension (SCD Type 2)**, lookup phải dùng **valid-time interval** và snapshot/transaction time phù hợp. Không dùng current customer table để tái hiện câu trả lời của một execution đã commit hôm trước rồi coi sai khác là bug.

**Nếu có hai reference rows match cùng key/as-of** khi contract yêu cầu đúng một, đó là `REFERENCE_CARDINALITY_BREACH` và có thể làm nhân rows/amount. Không chọn một row ngẫu nhiên bằng `LIMIT 1` để “sửa” giả thống kê.

### 9.6. Indexing, partitioning và retention

Lineage record-level có thể tăng rất lớn. Những chiến lược tối thiểu:

- Partition ledger theo `environment,tenant,time/run` nếu cần nhưng phải giữ khả năng tìm ancestor qua run IDs/cutoff.
- Index theo `(execution_run_id,child_node_id)` cho backward và `(execution_run_id,parent_node_id)` cho forward traces.
- Lưu digest/source refs cho raw payload, không buộc copy toàn PII vào mỗi edge.
- Áp retention rõ giữa graph metadata, raw input snapshots, field-value evidence và downstream artifacts.
- Khi raw hết hạn retention, ghi `EVIDENCE_UNAVAILABLE` và độ chắc chắn của RCA; không bịa raw values từ output còn lại.
- Lưu build/config/rule versions immutable, review các migration làm thay đổi fingerprint/node identity.

**Graph metadata không phải công khai mặc định:** tenant IDs, business keys, file paths, topic names, temporal patterns và dependency graph có thể tiết lộ thông tin nội bộ hoặc cá nhân. Dùng tokenized IDs, ACL và audit truy cập phù hợp.

## 10. CDC, correction, late arrivals và replay an toàn

### 10.1. Same event retry khác source correction

| Tình huống | Identity/version | Nghĩa | Xử lý lineage |
|---|---|---|---|
| Receipt-05 là retry E01/v1 giống payload. | Same event ID/version/digest. | Delivery duplicate. | Không tạo logical event mới hoặc cộng amount lần hai; ghi receipt audit. |
| E03/v2 có giá trị khác E03/v1. | New source revision/CDC LSN. | Source correction hợp lệ nếu được xác minh. | Tạo source node/revision mới, re-evaluate downstream. |
| NORM-v3 thay NORM-v2 trên cùng E03/v1. | New transform build/run version. | Reprocessing cùng input qua code mới. | Tạo N03 output revision mới và correction materialization. |
| Same E03/v1/digest label nhưng raw bytes khác. | Identity collision/conflict. | Data integrity incident. | Quarantine, không tự chọn bản “mới hơn”. |
| E03 source event time cũ nhưng đến muộn. | Late delivery theo event time, distinct logical event. | Backfill/correction window. | Thêm/reconcile window theo watermark/manifest, không drop im lặng. |
| E03 bị DELETE/tombstone hợp lệ. | CDC deletion với nguồn và version. | Retract contribution khỏi current aggregate. | Giữ historical lineage, current state trừ/recompute đúng version. |

Không lấy `received_at` hay `processing_time` làm revision ordering duy nhất nếu nguồn có CDC sequence/LSN. Một worker chạy chậm có thể commit revision cũ **sau** revision mới; sink phải có **monotonic version gate** để chặn overwrite.

### 10.2. Sửa bug transform nhưng giữ nguyên nguồn

Trên golden fixture:

```text
Input:
  E03/v1 raw declared=100
  S03/v1 staged declared=100

Old execution:
  NORM-v2 → N03/v1 amount=10
  DAY01/v1 observed=290

Corrected execution:
  NORM-v3 → N03/v2 amount=100
  DAY01/v2 observed=380

Change to E03 contribution:
  new 100 - old 10 = +90

Change to diagnostic aggregate:
  new 380 - old 290 = +90
```

Phải ghi **new output snapshot / materialization version** và quan hệ `supersedes` giữa N03/v1→N03/v2, DAY01/v1→DAY01/v2. Trong current view, chỉ dùng contribution mới; không `SUM(old+new)`. Nếu hệ thống đã gửi kết quả v1 cho downstream consumer, cần **version-aware upsert hoặc compensating adjustment** kèm stable operation ID, không tự phát lại làm tăng doanh số.

**Phạm vi business gate vẫn chưa đạt:** E04 quantity0 và E02 C-99 không có reference. Việc tổng chuyển từ290 lên380 chứng minh đã sửa **mismatch theo stage** trong fixture, không biến mọi bản ghi thành hợp lệ để publish.

### 10.3. Source correction đồng thời thay amount

Một **kịch bản khác, độc lập**, giả sử source E03/v2 sửa giá từ50→55 và declared total từ100→110. Nếu chạy qua NORM-v3 đã đúng:

```text
Old current contribution from NORM-v2: 10
New source E03/v2 declaredTotal:       110
New normalized amount under v3:       110
Replacement delta:                    +100
New diagnostic total:                 290 + 100 = 390
New source control total:             200+80+110+0 = 390
```

**Không trộn hai kịch bản** và kết luận cùng lúc delta+90 và+100 cho một sự kiện duy nhất. Phải chỉ rõ input revision và transform version nào là **current authorized state**. Nếu stream dùng changelog/upsert, một correction update cũ thường cần retract old contribution rồi add new, hoặc recompute cả aggregate; append-only sum không an toàn.

### 10.4. Event-time lateness và source completeness

Giả sử source expected theo manifest **5 logical order IDs**, nhưng mới quan sát 4:

```text
manifest_expected=5
observed_distinct=4
coverage=4/5=80%
missing_expected_id=O-1005
```

Không thể nói `DAY01` là tổng cuối ngày nếu cửa sổ chưa final và order thứ năm chưa tới. Đây là **một tình huống giả định mở rộng**, không thay kết quả golden fixture bốn logical events. Cần quan sát:

- Manifest hoặc producer sequence/expected count theo partition và cutoff.
- Event-time watermark + allowed lateness policy.
- Ingestion and rule-evaluation coverage theo cùng identity/window.
- Late arrival and correction/retraction semantics.
- Source restart/cursor/checkpoint state và sink commit version.

**Watermark chỉ là một tín hiệu tiến độ event-time**, không tự chứng minh mọi expected IDs đã đến. Nếu nguồn không gửi gì, `invalid_n=0` không có nghĩa completeness PASS. Có thể mở operational alert `SOURCE_COVERAGE_MISSING` thay vì tự đổi tổng.

### 10.5. Thứ tự commit và fencing

Một lỗi thường gặp sau failover:

```text
worker-A owns E03/v1 transform NORM-v2
worker-B takes over and commits E03/v1 with NORM-v3
worker-A wakes and writes old N03 amount=10 after new amount=100
```

Nếu sink cập nhật “last write wins” theo processing timestamp, revision cũ có thể ghi đè bản đúng. Để tránh:

1. Dùng `lease/writer_epoch` hoặc fencing token.
2. Áp version comparison theo domain: input snapshot, transform build, materialization revision.
3. Commit output + lineage edges + DQ results qua **atomic transaction/outbox pattern** hoặc reconciliation có rõ giới hạn.
4. Chỉ publish một materialization khi input/reference/transform versions đã được xác nhận.
5. Đảm bảo replay cùng event/version/operation ID là idempotent.
6. Khi duplicate commit hoặc stale writer phát hiện, giữ evidence và báo operational incident.

**Không thể dùng dedup cache RAM như bằng chứng xử lý exactly-once end-to-end.** Khi restart, cache mất; sink cần unique keys, snapshots và idempotent operations.

### 10.6. Source lineage và output lineage nên có hai chiều thời gian

Trong hệ thống có correction/history, có thể cần mô hình **bitemporal**:

- **Valid time:** giá trị được cho là có hiệu lực khi nào trong nghiệp vụ.
- **System/transaction time:** hệ thống đã ghi nhận phiên bản ấy vào lúc nào.

Ví dụ customer reference C-02 có region cũ đến ngày 9/12, sửa region ngày10/12 nhưng correction backdated. Một report được dựng ngày9/12 cần biết **data as known then** và **data valid for event time**. Nếu chỉ đọc bảng hiện tại và join theo một timestamp duy nhất, RCA không thể giải thích vì sao report của hôm trước dùng region khác.

Ghi source/target snapshot refs, valid-time boundaries, commit/revision timestamps và reference version; nếu không có lịch sử, nêu **evidence gap**.

### 10.7. Materialized current, history và lineage không cùng một grain

```text
source_event_history:
  E03/v1, E03/v2

execution_history:
  N03 under NORM-v2, N03 under NORM-v3

materialized_current:
  one effective N03 contribution (authorized revision)

lineage_history:
  both input→output versioned chains,
  plus supersession/retraction edges
```

Nếu chạy query từ `DAY01/v1`, phải thấy N03/v1 và build v2; nếu chạy từ `DAY01/v2`, phải thấy N03/v2 và build v3. Nếu hai versions bị gộp vào một node ID `N03` mà không lưu revision, ảnh hưởng của bug và correction sẽ bị lẫn, làm RCA không reproducible.

## 11. Lineage về quyết định lọc, join, aggregate và chất lượng

### 11.1. Không phải mọi input xuất hiện trong source đều đóng góp output

Một row có thể:

```text
SOURCE
  -> PARSE_OK
  -> SCHEMA_FAIL
  -> QUARANTINE
  -> NO_PUBLISH
```

Nếu chỉ tạo edges cho **rows đã publish**, trace backward từ báo cáo sẽ không thấy row bị loại. Điều này phù hợp để tìm numeric contributors hiện có nhưng không đủ cho câu hỏi **“tại sao nguồn có 100 rows mà report chỉ có 97?”**. Cần thêm **filter/exclusion decision ledger** để giải thích 3 rows không xuất hiện.

Phân biệt:

| Đối tượng | Lineage |
|---|---|
| **Included rows** | Có contribution edge tới output. |
| **Rejected rows** | Có reject/quarantine decision edge, không có amount contribution. |
| **Deferred rows** | Chờ reference/source/late-data cutoff, chưa publish. |
| **Dropped rows ngoài ý muốn** | Không có decision/evidence giải thích; source→output coverage gap. |

Không gọi một row không có output là “đã bị reject hợp lệ” nếu thiếu rejected-row ledger hoặc manifest đủ để kết luận.

### 11.2. Join fan-out có thể làm tổng sai mà không sai phép nhân

Giả sử reference C-01 vô tình có hai entries cùng hiệu lực. Khi join:

```text
N01 amount=200
  -> A01a amount=200 with R01a
  -> A01b amount=200 with R01b
```

Nếu aggregate SUM cả hai A01a/A01b, giá trị **bị nhân đôi**. Lineage hiển thị một normalized row có **hai enriched children**; kiểm `join_cardinality_expected=1`, actual2. Nếu chỉ nhìn diagnostic total và query plan chưa có edge/row mapping, có thể kết luận nhầm “source có hai orders”.

Một kiểm soát:

\[
\mathrm{JoinFanoutFactor}
=\frac{\text{output joined rows}}
{\text{eligible input rows}}
\]

chỉ có nghĩa nếu input/output cùng **grain, window, policy** và không có legitimate one-to-many joins. Trong fixture, normalized4→enriched4, factor1; nhưng `REFERENCE_LOOKUP` edges chỉ3 vì A02 **không match**, không vì có row bị mất. **Join factor 1 không chứng minh lookup coverage 100%.**

### 11.3. Aggregate lineage và đóng góp có trọng số

Với phép `SUM(amount)`, mỗi contributing row có weight1 trong ví dụ. Với `AVG`, tỷ lệ, weighted scores, dedupe hoặc window aggregates:

- Không thể cộng thẳng các values ancestor để suy output.
- Phải biết **measure expression** và mẫu số.
- Một row có thể đóng góp vào cả numerator và denominator.
- Aggregation có thể dùng DISTINCT, filter, quantile hoặc non-linear function.
- Một sự thay đổi upstream có thể thay cả group membership và contribution weight.

Ví dụ tỷ lệ completeness:

\[
\mathrm{CompletenessRate}
=\frac{\mathrm{recordsWithRequiredField}}
{\mathrm{recordsExpected}}.
\]

Nếu source expected manifest thiếu, lineage numerator alone không đủ xác định denominator. Khi RCA thấy completeness 95%, cần tìm cả **kết quả tồn tại trong bảng** và **những record được mong đợi nhưng không có bảng** — hai loại nguồn bằng chứng khác nhau.

### 11.4. Quality finding là metadata trên node, không tự là root cause

Các findings có thể liên kết:

```text
F-QTY-04 targets E04
F-REF-02 targets A02
F-NORM-03 targets N03
F-DAY-01 targets DAY01
```

Giả thuyết nhân quả:

```text
NORM-v2 defect
  -> N03 amount diverged from S03
  -> A03 preserved incorrect amount
  -> DAY01 SUM used incorrect contribution
  -> F-DAY-01 downstream mismatch
```

Đây là **causal hypothesis có thể kiểm tra** bằng replay/counterfactual. Nó **không** có nghĩa F-DAY-01 và F-NORM-03 là cùng finding ID, vì rule, impacted node và grain khác nhau. Một incident RCA có thể nhóm hai findings thành một causal chain, nhưng vẫn lưu cả hai cho audit/consumer impact.

### 11.5. Dữ liệu đúng cú pháp không tự đúng về nghiệp vụ

| Dimension DATA_QUALITY | Ví dụ phát hiện | Lineage giúp gì? |
|---|---|---|
| **Completeness** | Một order dự kiến không tới. | Manifest/producer sequence, ingest stages, missing-window decisions. |
| **Validity** | E04 quantity0. | Truy source field, schema/rule version, không đổ lỗi aggregate. |
| **Accuracy** | Normalized amount sai so với authoritative/calculated expected. | Trace input, reference/expression/as-of và counterfactual. |
| **Consistency** | DAY01 290 so source control380. | So từng stage và exact contribution edges. |
| **Uniqueness** | Cùng business order được nhân bởi retry hoặc join. | Distinguish receipt/event/business keys, cardinality/edges. |
| **Timeliness** | Source E03 đến quá muộn hoặc publish chậm. | Source event time→ingest→transform→commit timestamps và cutoff. |

**Không thể chỉ dùng data lineage để kết luận mọi dimension đạt chuẩn.** Lineage mô tả derivation/provenance; đánh giá chất lượng cần rule, population, authority, ground truth và thresholds riêng.

## 12. Đo chất lượng của lineage và thiết lập quality gates

### 12.1. Một hệ thống lineage cũng có thể tạo dữ liệu sai

Nếu pipeline tạo đúng E01..E04 nhưng quên ghi edge `S03→N03`, report DAY01 vẫn có thể tính ra 290; tuy nhiên investigator không còn chứng minh được N03 đến từ S03. Vì vậy phải giám sát **quality của lineage metadata**:

| Dimension | Kiểm soát | Hậu quả khi không đạt |
|---|---|---|
| **Completeness** | Expected nodes/edges/field derivations vs committed lineage. | Trace bị đứt, false “unaffected” trong blast radius. |
| **Validity** | Node/edge type, schema/ID/version, source target FK. | Graph không thể diễn giải hoặc traversal lỗi. |
| **Accuracy** | Edge đúng với runtime dependency thực; source snapshot digests. | Vẽ đường dẫn giả, điều tra sai stage. |
| **Consistency** | Edge direction, stage run IDs, tenant/snapshot, no invalid cycles. | Graph mâu thuẫn với execution. |
| **Uniqueness** | Unique event/version/node/edge identities, verified dedup. | Nhân hoặc mất source contributions. |
| **Timeliness** | Edges/findings được commit kịp output và retained qua SLA. | Khi có incident, lineage chưa sẵn để điều tra. |

Một catalog có thông tin “bảng A dùng bảng B” chưa đảm bảo **row-level lineage coverage**. Nếu connector chỉ hỗ trợ dataset-level, hãy ghi `LINEAGE_GRANULARITY=DATASET`; không công bố ancestor set ở mức row chính xác khi chưa instrument.

### 12.2. Control totals của golden dataset

| Metric / grain | Expected numerator/denominator | Giá trị |
|---|---|---:|
| Verified source receipt surplus | `1 / 5 physical receipts` | 20% receipts là redelivery xác nhận. |
| Staging materialization coverage | `4 staged logical orders / 4 canonical source orders` | **100%**. |
| Normalization materialization coverage | `4 normalized rows / 4 expected staged rows` | **100%**. |
| Enrichment row continuity | `4 enriched rows / 4 normalized rows` | **100%**. |
| Aggregate contributor edge coverage | `4 recorded contribution edges / 4 expected input rows` | **100%**. |
| Reference match coverage | `3 matched enriched rows / 4 eligible lookups` | **75%**. |
| Reference no-match rate | `1 unmatched / 4 eligible lookups` | **25%**. |
| Amount preservation failure | `1 mismatch / 4 evaluated normalization rows` | **25%**. |
| Node capture (fixture manifest) | `19 committed nodes / 19 expected nodes` | **100%**. |
| Edge capture (fixture manifest) | `19 committed edges / 19 expected edges` | **100%**. |

Những **mẫu số đều là của golden test**. Đừng nói “100% lineage completeness trong production” chỉ vì fixture 19/19; cần manifest/commit inventory thực tế, sampling, instrumentation coverage và detector cho các output **không xuất hiện**.

**Reference match coverage75% không tự là lineage edge coverage75%**: A02 cố ý không có reference match, nhưng nếu nó có **failed lookup decision record** với đúng snapshot/cutoff thì phần lineage có thể hoàn chỉnh về mặt mô tả. Ngược lại, nếu hệ thống không ghi `LOOKUP_NO_MATCH`, graph data nodes có thể đúng19/19 nhưng forensic evidence còn thiếu.

### 12.3. Chỉ số root-cause attribution không tự có từ graph

Một số metrics vận hành:

```text
incidents_with_reproducible_source_snapshot / incidents_reviewed
findings_with_complete_upstream_trace / applicable_findings
source_to_output_reconciliation_passes / assessed_populations
verified_root_causes / root_cause_investigations_closed
unresolved_reference_dependencies / expected_reference_lookups
time_to_identify_first_divergent_stage
time_to_reproduce_with_original_build
time_to_approved_fix_and_reprocessing
downstream_impacts_with_owner_ack / affected_consumers
```

Không gọi `F-DAY-01 linked to F-NORM-03` là “root cause đã kiểm chứng” nếu chưa reproduce công đoạn NORM-v2. **Lineage-linked findings** và **verified causality** là hai mức bằng chứng khác nhau; có thể có nhiều plausible causes.

### 12.4. Bốn mức coverage phải công bố riêng

1. **Source presence coverage:** expected logical events từ manifest vs ingested logical events.
2. **Evaluation coverage:** eligible records/rules vs actually evaluated, tách NOT_EVALUATED.
3. **Data lineage capture coverage:** expected committed dependency edges vs observed edges theo stage/run.
4. **Diagnostic evidence coverage:** findings có đủ source/ref/config versions, values/hash và reproduction eligibility.

Một pipeline có `evaluation coverage 100%` nhưng `lineage capture coverage 60%` vẫn có thể phát hiện lỗi nhưng khó điều tra. Ngược lại, graph 100% không chứng minh business accuracy nếu rule hoặc authoritative reference còn thiếu.

### 12.5. Quality gates theo stage

| Gate | Điều kiện minh họa | Nếu không đạt |
|---|---|---|
| `SOURCE_MANIFEST_GATE` | Đúng event identity/versions, expected presence/cutoff. | HOLD unknown population, alert ingestion gap. |
| `RAW_SCHEMA_GATE` | Parse/type/required/uniqueness, raw snapshot durable. | Quarantine raw defect, không bịa downstream value. |
| `STAGING_IDENTITY_GATE` | Source→stage mapping 1:1 theo contract, không nhân retries. | Stop/reconcile duplicate or missing rows. |
| `NORMALIZATION_INVARIANT_GATE` | Amount preserve hoặc transform formula+reference đúng. | F-NORM-03; block derived data. |
| `REFERENCE_ASOF_GATE` | Snapshot complete, match cardinality/temporal validity. | NOT_EVALUATED hoặc FAIL reference theo evidence. |
| `AGGREGATE_CONTROL_GATE` | Expected contributor set, sum/denominator invariant. | F-DAY-01; không publish diagnostic total như sạch. |
| `LINEAGE_INTEGRITY_GATE` | Nodes/edges complete, correctly scoped, acyclic. | Mark RCA trace incomplete, operational alert. |
| `PUBLICATION_GATE` | Critical DQ rules pass hoặc approved exception có scope. | HOLD/quarantine/review, không tự mark PASS. |

Trong fixture, **publication gate không đạt** cho dữ liệu được yêu cầu chất lượng cao: F-QTY-04/F-REF-02/F-NORM-03 vẫn cần xử lý (F-DAY-01 là downstream symptom). Bài chỉ dùng aggregate để **điều tra**.

### 12.6. Một pipeline có lineage không đủ vẫn phải cảnh báo

Giả sử record E03 ở nguồn có mặt, N03 amount10 có mặt, nhưng `S03→N03` không được ghi do instrumentation fail:

```text
source=E03/v1
downstream=N03/v1
expected_edge=S03->N03
observed_edge=ABSENT
lineage_coverage=INCOMPLETE
RCA_confidence=LIMITED
```

Không nói “E03 không ảnh hưởng N03” chỉ vì graph thiếu edge. **Missing recorded edge có thể là missing instrumentation**, không phải bằng chứng không có dependency. Khi phân tích blast radius, những phạm vi thiếu lineage cần **conservative fallback** (catalog-level dependencies, code inspection, owner review) và gắn nhãn uncertainty.

### 12.7. Evidence/privacy: dữ liệu nhạy cảm nằm cả trong metadata

Các trường lineage có thể tiết lộ:

- Customer ID, order ID, internal dataset/tenant names.
- Business workflow, vendor/partner names và temporal behavior.
- Reference table keys, masked field values, source object locations.
- Secret-bearing paths/config strings, trace logs và account IDs.
- Source event versions/snapshots có thể liên kết tới cá nhân.

Nguyên tắc:

1. Dùng **opaque IDs/digests** trong dashboard; raw references ở secure evidence store.
2. Áp tenant isolation/RBAC/ABAC và audit truy cập graph.
3. Không xuất raw PII vào notifications, tickets, screenshots hay bài học/test fixtures.
4. Giữ field values ở mức cần thiết cho đối soát, có redaction/minimization.
5. Review lineage retention cùng source retention/deletion obligations.
6. Không cố khôi phục dữ liệu đã xóa hợp pháp chỉ vì graph còn hash/IDs.

**Dấu checksum giúp phát hiện không nhất quán**, nhưng không tự chứng minh nguồn dữ liệu thật đáng tin, không thay chữ ký/xác thực quyền, và không thay quyền truy cập.

## 13. Runbook điều tra một cảnh báo quality bằng lineage

### 13.1. Nhận incident và chốt thông tin ban đầu

Một thông báo đủ để mở điều tra nên có:

```text
incident_id / finding_id
environment,tenant,dataset,source
rule_id + rule_version + dimension
window_start/end + evaluated_at + cutoff
observed value + expected/control value
expected_count + assessed_count + excluded_count
output materialization ID + snapshot/version
source manifest / raw evidence reference
current severity + consumer impact
owner and runbook version
```

Nếu thiếu một trong các thông tin nguồn/snapshot thiết yếu, ưu tiên **bổ sung evidence** hoặc tách operational issue. Không gọi một báo cáo tổng lệch là đủ chứng minh lỗi ở nhà cung cấp nguồn.

### 13.2. Runbook cho vụ DAY01=290 thay vì380

| Bước | Hành động cụ thể | Golden evidence |
|---:|---|---|
| 1 | Xác nhận cùng tenant/ngày/currency/selection policy. | `training`, 2026-12-09, diagnostic scope 4 rows. |
| 2 | Xác nhận nguồn đầy đủ và dedupe. | 5 receipts→4 logical E01–E04, E01 retry. |
| 3 | Tìm materialization/result version. | DAY01, SUM của A01–A04. |
| 4 | Backward traverse tới contributions. | 19 distinct reachable nodes gồm DAY01. |
| 5 | Đối chiếu tổng ở từng stage. | Raw380, staging380, normalized290, enriched290. |
| 6 | Đối chiếu từng order bằng identity. | E03/S03=100, N03=10; delta−90. |
| 7 | Kiểm transform deployment/config/replay. | NORM-v2 bị cài fault trong fixture, cần verification ở hệ thật. |
| 8 | Kiểm vấn đề độc lập. | E02 C-99 no-match, E04 qty0, không giải thích trực tiếp delta−90. |
| 9 | Chạy lại NORM-v3 trên same source snapshot. | N03=100, DAY01 diagnostic=380. |
| 10 | Kiểm toàn bộ critical quality gates trước publish. | E02/E04 vẫn FAIL; giữ HOLD. |
| 11 | Forward impact + correction. | N03→A03→DAY01, versioned materializations. |
| 12 | Viết RCA và preventive controls. | Root causal mechanism, scope, affected consumers, invariant tests. |

### 13.3. Phân biệt cause, contributing factors và symptoms

```text
Symptom:
  DAILY_TOTAL_RECONCILIATION FAIL at DAY01
  observed=290,control=380,delta=-90

Localization:
  E03 amount divergence at S03→N03

Candidate root cause:
  NORM-v2 incorrectly scales E03 amount by factor 1/10

Evidence to verify:
  immutable code/build/config + stage inputs/outputs
  independent replay (same snapshot) reproduces 100→10
  corrected v3 replay yields 100 and diagnostic sum380

Other independent findings:
  E04 quantity0 in source
  E02 customer C-99 no-match under complete ref fixture

Publication decision:
  HOLD until all critical issues addressed/approved
```

**F-DAY-01 và F-NORM-03** thuộc một causal chain, nhưng chúng là hai findings trên hai nodes. **F-QTY-04** và **F-REF-02** không nên được “sửa hết” bằng cách thay NORM-v3; chúng cần nguồn/owner/quy tắc riêng.

### 13.4. Khi chỉ có metadata lineage chứ không có raw values

Nếu raw snapshot đã hết retention nhưng còn:

```text
E03 -> S03 -> N03 -> A03 -> DAY01
NORM-v2 build digest
source_event_digest
field-level metadata
```

thì ta biết **đường phụ thuộc** nhưng có thể không tái hiện được giá trị E03=100. Các bước:

1. Ghi rõ `RAW_EVIDENCE_UNAVAILABLE` và nguyên nhân retention.
2. Kiểm source manifest, approved snapshots, audit logs trong phạm vi quyền.
3. Nếu source of truth vẫn tồn tại, yêu cầu snapshot/replay theo quy trình hợp lệ.
4. Nếu không còn bằng chứng, hạ độ tin cậy RCA; không tưởng tượng lại raw value.
5. Có thể bổ sung test synthetic mô phỏng bug, nhưng **test mô phỏng không thay bằng chứng của incident thật**.

### 13.5. Khi một ancestor có rất nhiều downstream consumers

Nếu forward impact từ E03 trong production đi tới hàng trăm reports:

- Ưu tiên consumer theo business criticality, external publication, finance/regulatory impact.
- Nhóm theo output materialization/version và common dependency, tránh gửi trùng tickets.
- Liệt kê **known affected**, **potentially affected** và **unknown due to lineage gaps**.
- Ghi owner/acknowledgement trước khi replay/correction.
- Dùng idempotent update hoặc compensating event, tránh tăng double-count.
- Truy cập PII/tenant evidence theo quyền; không gộp dữ liệu thô từ nhiều tenants vào một alert.

Không đánh đồng **downstream dependency reachability** với **actual changed records**; cần tính delta theo expression và source revision.

### 13.6. Khi reference không match nhưng source bảo “khách hàng có thật”

Với C-99:

1. Xác minh raw key không bị trim/case/Unicode mapping sai.
2. Xác minh reference dataset, snapshot, effective time và tenant scope.
3. Xác minh reference manifest đã commit đủ.
4. Kiểm SCD temporal join và duplicate reference keys.
5. Nếu reference chưa sẵn, chuyển rule từ FAIL sang `NOT_EVALUATED` theo semantics, chờ retry.
6. Nếu reference hoàn tất và thật sự không có key, chuyển owner/source correction, không tạo customer giả để làm FK PASS.

Một lỗi referential integrity có thể do source key sai **hoặc** reference ETL thiếu/cũ. Lineage của cả hai nhánh và cutoff mới giúp phân biệt nguyên nhân; anti-join đơn độc không đủ.

### 13.7. Khi số dòng tăng bất ngờ sau join

Nếu normal rows4 nhưng enriched rows6:

- So join keys và uniqueness của reference theo tenant/as-of.
- Phân tích `N01→A01a,A01b` để tìm nhân bản, kiểm reference duplicates.
- So `count(distinct source_event_id)` và total joined rows.
- Kiểm filter/currency/rule policy, không cho một row đóng góp hai lần trái contract.
- Quarantine/disable publication cho đến khi cardinality được giải thích.
- Gắn `JOIN_CARDINALITY_BREACH` tại stage join, không tự gán data source “có 6 orders”.

Nếu join many-to-many là **đúng nghiệp vụ**, phải dùng aggregation/dedup policy theo grain được định nghĩa; factor >1 chưa tự là lỗi.

### 13.8. Khi sửa xong giá trị mà cảnh báo vẫn mở

Sửa N03 theo NORM-v3 nhưng `F-DAY-01` vẫn FAIL có thể vì:

- Materialized DAY01 chưa refresh/backfill.
- Replay được thực hiện nhưng sink append cả old/new contributions.
- Một consumer dùng stale cache hoặc old snapshot.
- Reference join/filter làm khác tập rows sau update.
- Rule monitor đánh giá cửa sổ khác hoặc dùng source cutoff cũ.
- Correction downstream bị retry/rollback hoặc writer stale ghi đè.

Theo lineage và output version IDs, xác định **node/snapshot mà consumer thực sự đọc**, không chỉ node mới nhất trong một bảng trung gian. Đóng incident khi **consumer observable output** và quality gates đạt, không chỉ khi commit một patch.

### 13.9. Mẫu kết luận RCA có thể kiểm toán

```text
Incident: RCA-DAY01-EXAMPLE
Status: VERIFIED_IN_SYNTHETIC_FIXTURE
Scope: training / 2026-12-09 / diagnostic aggregate
Finding: F-DAY-01, observed290 vs source-control380
Trace: E03/v1→S03→N03(NORM-v2)→A03→DAY01
First divergent boundary: S03=100 -> N03=10
Delta: -90
Cause hypothesis: defective amount scaling in NORM-v2
Verification: replay input snapshot using corrected NORM-v3
Corrected diagnostic total: 380
Independent open findings: F-QTY-04, F-REF-02
Publication: HOLD pending additional DQ decisions
Lineage gaps: none within 19-node example
Owners: source, transform, DQ and consumer as assigned
Artifacts: source, reference, code and output snapshot refs
```

**Không dùng status `VERIFIED_IN_SYNTHETIC_FIXTURE` để nói một production incident đã được chứng minh.** Khi dùng thật, chỉ ghi `VERIFIED` nếu evidence, replay và owner review đáp ứng quy trình của tổ chức.

## 14. Bài thực hành

Tất cả bài dùng golden dataset ở mục 5, gồm **E01..E04, receipt-01..05, reference R01/R02, staging S01..S04, normalization N01..N04, enrichment A01..A04 và DAY01**, trừ khi một câu ghi rõ là kịch bản khác. Các thay đổi trong từng câu **độc lập**, không cộng dồn; kết quả phải nêu **grain, version, time/cutoff, rule và evidence**. Không dùng dữ liệu thật để làm bài.

### Bài 1 — Nhận diện lineage và bằng chứng

1. Phân biệt dataset-level, column-level, row-level và operation/control lineage, lấy một ví dụ cụ thể từ golden dataset cho mỗi loại.
2. Với báo cáo DAY01 sai, backward trace trả lời câu hỏi gì? Forward trace từ E03 trả lời câu hỏi gì?
3. Vì sao `DAY01→E03` trong sơ đồ không đủ để nói E03 là root cause?
4. `N03.amount=10` và `S03.declaredTotal=100` cho phép kết luận gì, và còn thiếu gì để khẳng định mã NORM-v2 là nguyên nhân?
5. Vì sao customer reference R01 có thể là ancestor của DAY01 nhưng **không** trực tiếp tạo amount?
6. Sơ đồ bảng A→B→C thiếu những gì để kết luận row O-1003 đã đi qua C?
7. Một graph có chu trình `A→B→A` trong cùng version/run thì nên xử lý thế nào?
8. Giải thích khác biệt observation, localization, hypothesis và verified cause.

### Bài 2 — Golden graph và ancestors

1. Có bao nhiêu nodes theo từng stage/type và tổng nodes?
2. Tính số edges theo từng type; giải thích vì sao chỉ có 3 reference lookup edges.
3. Tính số distinct nodes reachable từ DAY01 theo chiều backward, có tính root và không tính root.
4. Liệt kê sáu upstream source roots.
5. Liệt kê bốn downstream nodes của E03.
6. Liệt kê distinct downstream nodes của R01 và vì sao DAY01 chỉ đếm một lần.
7. Nếu gỡ edge `R01→A04`, số edges/nodes và ancestor set DAY01 có thay đổi thế nào?
8. Nếu gỡ edge `S03→N03` nhưng output N03 vẫn có, có thể kết luận E03 không ảnh hưởng DAY01 không? Vì sao?
9. Vì sao không cộng amount ở tất cả 18 ancestor nodes để tính daily total?

### Bài 3 — Số học và xác định causal boundary

1. Tính raw control total, staging, normalized, enriched và diagnostic DAY01 totals.
2. Tính delta cuối và delta tại từng order.
3. Công đoạn đầu tiên xuất hiện delta khác0 ở đâu?
4. Nếu NORM-v3 sửa E03 amount10→100 nhưng nguồn không đổi, tính diagnostic total mới và delta điều chỉnh.
5. Nếu sửa E03 source v2 declared100→110 và transform đúng, tính total mới theo kịch bản độc lập.
6. Nếu chỉ sửa F-NORM-03, hai findings độc lập nào còn lại?
7. Vì sao tổng290 có thể do phép SUM đúng nhưng dữ liệu vẫn sai?
8. Nếu hai rows sai −10 và +10 khiến tổng không đổi, có thể đóng quality gate không?
9. Tại sao raw control total380 trong ví dụ chưa tự được phép publish làm doanh thu sạch?

### Bài 4 — Source ID, receipts và CDC

1. Có bao nhiêu physical receipts và distinct logical events?
2. Receipt-05 lặp E01/v1 có tạo source order O-1001 thứ hai không?
3. Nếu receipt-05 giữ ID/version E01/v1 nhưng amount đổi thành210, phải xử lý ra sao?
4. Nếu E03/v2 có amount110 do source correction, có phải receipt duplicate E03/v1 không?
5. Vì sao chỉ dedupe theo `business order_id` có thể làm mất một correction hợp lệ?
6. Khi worker-A cũ ghi N03/v1 sau worker-B đã ghi N03/v2, cần control nào?
7. Vì sao `received_at` không phải là business event time hay CDC revision?
8. Cách bảo đảm correction vào aggregate **thay thế** contribution cũ thay vì cộng thêm?

### Bài 5 — PostgreSQL ancestor query

1. Truy vấn `WITH RECURSIVE nodes/edges` có bao nhiêu kết quả sau `unique_ancestors`?
2. Vì sao `R01` có thể có nhiều traversal paths nhưng chỉ một output row?
3. Trong bảng expected shortest hops, DAY01, A03, R02, S03, E03 ở các mức nào?
4. Vì sao tham số `hop_count<32` không chứng minh graph đầy đủ?
5. Nếu graph chứa self-edge, foreign key và cycle guard có đủ bảo vệ không? Cần gì thêm?
6. Viết định hướng sửa query để bắt đầu từ `A03` thay vì DAY01. Những ancestors nào cần thấy?
7. Query forward E03 trả những nodes nào, và vì sao không bao gồm R02?
8. Nếu graph thực tế chỉ lưu dataset-level relations, có thể dùng kết quả để tuyên bố ancestry row-level 18 nodes không?

### Bài 6 — SQL amount query và quality oracle

1. Truy vấn `WITH raw_orders/receipts/stage/normalized/enriched` tạo mấy finding rows, gồm những reason nào?
2. Giá trị `physical_receipts,logical_event_ids,verified_duplicate_receipts,identity_conflicts` là bao nhiêu?
3. Vì sao `reference match=3`, `unmatched=1` nhưng `enriched_rows=4`?
4. Vì sao F-NORM-03 ở node N03 chứ không ở E03?
5. Vì sao F-DAY-01 không tự là một nguyên nhân độc lập của−90?
6. Nếu SQL `CASE WHEN event_id='E03'` bị bỏ, số findings còn bao nhiêu và total là bao nhiêu?
7. Nếu reference fixture thêm C-99 và có manifest đầy đủ, findings nào biến mất?
8. Nếu reference snapshot chưa hoàn tất, có thể vẫn report `UNKNOWN_CUSTOMER_REFERENCE` cho C-99 không?
9. Vì sao không được SUM các cột stats lặp trên bốn finding rows?

### Bài 7 — Java 17 và parity

1. Ghép hai khối `LineageRcaDemo.java` và nêu các control totals chương trình kiểm.
2. Vì sao cần `Map<String,RawOrder> canonical` theo event identity thay vì tạo một node trên mỗi receipt?
3. Nếu cùng E01 nhưng payload khác, chương trình làm gì?
4. Java kiểm DAG theo thuật toán nào? Khi phát hiện cycle thì sao?
5. Tập ancestor của DAY01 và downstream E03 có cardinalities bao nhiêu (có/không tính node gốc)?
6. Nếu code giữ tổng290 nhưng gắn edge `R02→A02` thay vì `R02→A03`, số count có thể đúng không? Parity đạt không?
7. Tại sao `BigDecimal` phù hợp để kiểm tiền thay vì `double`?
8. Java dùng `int quantity`. Điều này giới hạn những negative schema cases nào?
9. Nếu cùng seed/values nhưng đổi transform build version, có cần cập nhật lineage run/manifest không?

### Bài 8 — Reference lookup, filter và join fan-out

1. Khi C-99 không có trong complete reference fixture, outcome có thể là gì?
2. Khi reference snapshot chưa tải xong, outcome cần khác như thế nào?
3. Nếu C-01 có hai reference entries cùng hiệu lực, join có thể ảnh hưởng row count/tổng ra sao?
4. Nếu filter loại E04 vì quantity0, làm sao ghi lineage để biết E04 bị loại có chủ đích?
5. Nếu input4, accepted2, rejected1, deferred1, có thể kết luận conservation status không? Điều kiện nào cần?
6. Vì sao `joinFanoutFactor=1` không chứng minh reference match100%?
7. Với AVG(amount), vì sao không cộng ancestor amounts để suy output?
8. Một reference dùng để enrich region nhưng không để tính amount; có cần field lineage từ reference tới amount không?

### Bài 9 — Metrics, completeness và privacy

1. Tính source→staging, stage→normalized, normalized→enriched và aggregate contribution coverage.
2. Tính reference match/no-match rate và amount-preservation mismatch rate.
3. Tính node/edge capture coverage **trong fixture**; có thể dùng kết quả đó để chứng minh production completeness không?
4. Nếu manifest mong 5 source orders nhưng observed4, source presence bằng bao nhiêu? Có được xem DAY01 là final không?
5. Nếu lineage graph thiếu edge E03→S03 nhưng record output vẫn có, trace hiện tại có chứng minh E03 không liên quan không?
6. Tại sao `verified_root_causes/findings` không tự tính được từ số nodes/edges?
7. Những field metadata nào có thể mang thông tin nhạy cảm, dù raw amounts không được lưu?
8. Đề xuất ít nhất tám fields phục vụ forensic evidence mà không in raw PII trên dashboard.
9. Phân biệt source presence, evaluation coverage, lineage capture và diagnostic evidence coverage.

### Bài 10 — Thiết kế điều tra production

Giả sử một deployment vừa đổi `NORM-v2→v3`, một customer snapshot cũng vừa đổi, và input corrections đến muộn. Dashboard báo tổng bị lệch, nhưng runtime logs chưa đầy đủ.

1. Nêu mười bước runbook điều tra theo thứ tự hợp lý.
2. Mô tả cách khóa input/reference/transform/rule snapshots trước khi replay.
3. Giả sử code v3 sửa tổng nhưng một consumer vẫn hiển thị290. Cần kiểm thêm những nguồn evidence gì?
4. Nếu một source row bị reject, làm sao phân biệt chủ đích quarantine với missing ingestion?
5. Nêu một giả thuyết có thể kiểm về lỗi duplicate join và một phép phản chứng.
6. Một kết luận “NORM-v2 đã gây lỗi production” cần những bằng chứng bổ sung nào so với test synthetic?
7. Thiết kế cơ chế versioned correction không làm nhân business effects khi replay.
8. Những trường nào trong báo cáo RCA nên phân biệt VERIFIED, HYPOTHESIS và INCOMPLETE?
9. Kể ít nhất ba preventive controls để sự cố tương tự không tái phát.

## 15. Đáp án và lời giải chi tiết

### 15.1. Bài 1 — Lineage và mức độ chứng minh

1. **Dataset lineage:** `raw_orders→staging→normalized→enriched→DAY01`. **Field lineage:** `S03.declaredTotal→N03.amount` qua NORM-v2. **Row lineage:** `E03→S03→N03→A03→DAY01`. **Control lineage:** `DQ-AMOUNT-PRESERVATION-v1` kiểm N03 dưới build `NORM-v2` và source snapshot đã chốt.
2. Backward trace từ DAY01 tìm **những dependencies đã góp hoặc liên quan** tới output sai. Forward trace từ E03 tìm **những kết quả downstream có khả năng bị ảnh hưởng** khi E03 hay transform của nó thay đổi.
3. Đường phụ thuộc chỉ cho biết **E03 có thể ảnh hưởng** DAY01. Nó chưa chứng minh E03 sai: có thể E03 hợp lệ, bị aggregate filter, hoặc biến đổi đúng. Cần delta, expression semantics và reproduction.
4. `S03=100,N03=10` xác định **một bất biến amount preservation đã bị vi phạm tại stage normalization**. Để kết luận NORM-v2 gây lỗi, cần build digest/config, code path, lineage commit và replay cùng input với v2/v3, loại trừ source revision/measurement mismatch.
5. R01 là reference của C-01 cho A01/A04; trong fixture join chỉ gắn customer metadata, **không đưa R01 vào công thức SUM amount**. Dataset ancestor ≠ numeric contribution.
6. Bảng A→B→C thiếu **record IDs, execution/version, parent-child row mappings, filters, reference as-of và output snapshot**; không thể suy riêng O-1003 xuất hiện ở C.
7. Một cycle cùng run/version có thể làm recursive query sai/không kết thúc; kiểm self-edge, endpoints, cycles (Kahn/topological, recursive cycle detection), gắn `INVALID_GRAPH` và không tuyên bố trace đầy đủ.
8. **Observation:** DAY01 sai90. **Localization:** S03→N03 là cạnh đầu tiên lệch90. **Hypothesis:** scale bug v2. **Verified cause:** tái hiện bug và sửa/replay có cùng source/config; chứng minh nguyên nhân và tác động trong phạm vi đã kiểm.

### 15.2. Bài 2 — Graph 19 nodes/19 edges

Nodes:

```text
SOURCE_ORDER          4  E01..E04
STAGING               4  S01..S04
NORMALIZED            4  N01..N04
ENRICHED              4  A01..A04
CUSTOMER_REFERENCE    2  R01,R02
DIAGNOSTIC_AGGREGATE  1  DAY01
TOTAL                19
```

Edges:

```text
COPY                      4
NORMALIZE                 4
ENRICH_BASE               4
REFERENCE_LOOKUP          3
AGGREGATE_CONTRIBUTION    4
TOTAL                    19
```

Reference edges chỉ3 vì A01/A04 cùng R01, A03 dùng R02, **A02 không match C-99**. DAY01 backward traversal có **19 distinct nodes kể cả chính DAY01**, **18 ancestors** khi không tính DAY01. Sáu root source nodes: E01,E02,E03,E04,R01,R02.

Forward from E03, không tính root: `S03,N03,A03,DAY01` → 4. Forward from R01: `A01,A04,DAY01` → 3; DAY01 chỉ tính một lần trong `Set DISTINCT` dù có hai đường.

Gỡ `R01→A04`: **edge count18**, **node count19** (R01 còn tồn tại), ancestors DAY01 **vẫn đủ19 distinct nodes** vì R01 còn đi qua A01→DAY01. Nhưng **mất một dependency edge thực tế**, tức graph incomplete và A04 không còn field/reference provenance đúng; chỉ kiểm ancestor cardinality sẽ **không bắt được lỗi này**.

Gỡ `S03→N03`: traversal từ DAY01 không còn tới **S03 và E03** qua nhánh ấy; ancestry output của graph sẽ thiếu hai nodes. Điều đó **không chứng minh E03 không ảnh hưởng**; có thể là instrumentation gap. Không cộng amounts từ 18 ancestors vì E03,S03,N03,A03 là **các phiên bản** của cùng dòng, reference không phải dòng tiền, và aggregate contributions đã được xác định ở A01–A04.

### 15.3. Bài 3 — Số học và causal boundary

\[
\begin{aligned}
\mathrm{Raw} &=200+80+100+0=380,\\
\mathrm{Staging}&=380,\\
\mathrm{Normalized}&=200+80+10+0=290,\\
\mathrm{Enriched}&=290,\\
\mathrm{DAY01}&=290,\\
\mathrm{Delta}&=290-380=\boxed{-90}.
\end{aligned}
\]

Per order delta:

| Order | Staged declared | Normalized | Delta |
|---|---:|---:|---:|
| O-1001 | 200 | 200 | 0 |
| O-1002 | 80 | 80 | 0 |
| O-1003 | 100 | **10** | **−90** |
| O-1004 | 0 | 0 | 0 |

Sai lệch đầu tiên nằm tại **S03→N03**, không phải phép SUM. Khi sửa duy nhất bug NORM-v3 trên cùng source E03/v1: N03 mới100, DAY01 mới **380**, correction delta **+90**, source control vẫn380.

Kịch bản độc lập **source E03/v2 declared110** với transform v3 đúng: thay contribution cũ10 bằng110, correction delta **+100**; diagnostic total **390**; source control mới `200+80+110+0=390`. Không cộng old10 và new110.

Sửa riêng F-NORM-03 (và do đó F-DAY-01 symptom nếu aggregate được refresh) vẫn còn **F-QTY-04** và **F-REF-02**. SUM290 là kết quả arithmetic đúng trên contribution values 200+80+10+0, nhưng một contribution đã bị biến đổi sai. Nếu delta−10 và+10 triệt nhau, **row-level invariants vẫn FAIL**, không được đóng gate chỉ do total PASS.

Raw control380 là **control total của cả bốn source rows**, trong đó E02 C-99 không match reference và E04 quantity0, nên **chưa phải doanh thu được duyệt**. Production có thể cần quarantine/filter/rule decisions trước khi publish.

### 15.4. Bài 4 — Receipts/CDC

Có **5 physical receipts**, **4 logical events**, **1 redelivery verified** (receipt-05 của E01). Không có source order thứ hai chỉ vì giao lại E01.

- Same E01/v1 nhưng declared amount210 thay vì200 là `IDENTITY_PAYLOAD_CONFLICT`; **không** tự chọn bản cuối theo arrival time.
- E03/v2 có update110 là **source revision**, không là duplicate E03/v1; cần provenance/correction rules.
- Dedup chỉ theo business order ID có thể làm rơi **update hợp lệ của cùng order** hoặc **che duplicate source events**; dùng event identity/revision và kiểm business uniqueness riêng.
- Worker-A stale có thể bị ngăn bằng **fencing/writer epoch**, monotonic materialization version và idempotent commit.
- `received_at` mô tả arrival transport; **event time** mô tả business occurrence, **CDC LSN/revision** mô tả update ordering. Ba trục không thay thế cho nhau.
- Aggregate correction phải **retract/replace contribution cũ** hoặc recompute output theo authoritative current snapshot, ghi trước–sau và stable operation ID; không append tất cả versions rồi SUM.

### 15.5. Bài 5 — PostgreSQL recursive trace

Query `unique_ancestors` trả **19 distinct rows**. `R01` có hai đường `R01→A01→DAY01` và `R01→A04→DAY01` nên `upstream_walk` có thể chứa hai path rows, nhưng `GROUP BY node_id` chỉ xuất R01 một lần.

| Node | Shortest hops từ DAY01 |
|---|---:|
| DAY01 | 0 |
| A03 | 1 |
| R02 | 2 |
| S03 | 3 |
| E03 | 4 |

`hop_count<32` chỉ dừng traversal theo depth, **không chứng minh không có nodes ở depth33+**. Nếu thấy depth limit chạm trần hoặc graph có cycle, đánh dấu `INCOMPLETE/INVALID_GRAPH`, tăng giới hạn sau khi đánh giá và kiểm graph validation, không trả kết luận hoàn chỉnh. Self-edge nên bị **CHECK (parent<>child)** hoặc validator từ chối; foreign key chỉ bảo vệ endpoints tồn tại, **không bảo vệ cycle length>1**. Cần DAG validation/cycle detection.

Đổi anchor từ DAY01 thành A03 và truy reverse theo cùng edges sẽ thấy `A03` chính nó, cùng **N03,S03,E03,R02**: tổng **5 nodes gồm A03**, **4 ancestors**. A03 có hai loại parent: normal row contribution N03 và matched reference R02.

Forward E03 theo directed edges trả `S03,N03,A03,DAY01`, không đi ngược từ A03 tới R02 vì R02 là **một parent cùng cấp dependency**, không phải **descendant của E03**.

Một graph chỉ chứa dataset-level metadata **không được** dùng để khẳng định đã trace đủ 18 row-level ancestors; phải công bố granularity và giới hạn instrument.

### 15.6. Bài 6 — SQL đối soát stage và finding

Truy vấn hoàn chỉnh trả **4 finding rows**:

```text
F-DAY-01   DAY01  DIAGNOSTIC_TOTAL_MISMATCH
F-NORM-03  N03    TRANSFORM_AMOUNT_MISMATCH
F-QTY-04   E04    NON_POSITIVE_QUANTITY
F-REF-02   A02    UNKNOWN_CUSTOMER_REFERENCE
```

Controls:

```text
physical_receipts=5
logical_event_ids=4
verified_duplicate_receipts=1
identity_conflicts=0
staging_rows=4
normalized_rows=4
enriched_rows=4
matched_reference_rows=3
unmatched_reference_rows=1
source_total=380
diagnostic_total=290
diagnostic_delta=-90
```

Enrichment dùng **LEFT JOIN**, nên A02 vẫn là một output row dù C-99 không match; matched3, unmatched1, total enriched4. F-NORM-03 target N03 vì **N03=10 là nơi sai lệch lần đầu xuất hiện**, còn raw E03 có declared100 khớp `qty×price`. F-DAY-01 phản ánh tổng sai downstream, nhưng không tự chứng minh SUM implementation lỗi; nó cộng đúng các inputs 200+80+10+0.

Bỏ defect `CASE WHEN E03 THEN /10` làm N03=100, source/diagnostic totals cùng380; F-NORM-03 và F-DAY-01 biến mất. **Còn 2 findings**: F-QTY-04 và F-REF-02.

Thêm customer C-99 vào **complete reference snapshot mới có approval** làm F-REF-02 biến mất; reference match từ3/4→4/4, graph execution version mới phải có một reference node/edge tương ứng, **không còn chính xác đồ thị19 nodes/19 edges cũ**. Nếu reference chưa hoàn tất, phải là `NOT_EVALUATED_REFERENCE_UNAVAILABLE`, không thể dựa một anti-join để chắc C-99 không tồn tại.

Các cột stats xuất hiện **lặp lại trên mỗi finding** do `CROSS JOIN stats`; không SUM bốn lần. Muốn run-level count, lấy một dòng hoặc query riêng CTE stats; muốn số findings, đếm bốn rows.

### 15.7. Bài 7 — Java parity

Chương trình kiểm:

```text
receipts=5, logical events=4, verified retries=1
stage=4, normalized=4, enriched=4, reference matched=3
nodes=19, typed directed edges=19
DAY01 ancestors=18 excluding DAY01
E03 descendants=4 excluding E03
R01 descendants=3 excluding R01
staged S03=100, normalized N03=10
source total=380, diagnostic total=290, delta=-90
exact four Finding IDs/node/rule/reason
```

`Map<String,RawOrder> canonical` tránh tạo hai source nodes từ cùng event E01/v1 khi receipt-05 retry; production phải scope event identity theo source,tenant,event version. Nếu cùng E01 có payload khác, chương trình throw `SOURCE_ID_PAYLOAD_CONFLICT`, không chọn một bản bất kỳ.

Java kiểm DAG bằng **Kahn topological sort**: tính indegree của từng node, xử lý indegree0, loại dần edges; nếu xử lý ít hơn tổng nodes thì có cycle. Đồng thời từ chối missing endpoints, self-edges và duplicated exact edges. Trong một pipeline production cần kiểm temporal/tenant constraints bổ sung.

`traverse("DAY01",...,true)` có **19 nodes tính root**, tức18 ancestors; `traverse("E03",...,false)` có **5 nodes tính E03**, tức4 descendants.

Nếu gắn sai `R02→A02` mà vẫn có 19 edges, count **có thể** trông đúng. Nhưng provenance, reference as-of và test expected edge set sai; **parity không đạt**. Phải so exact typed directed edges, không chỉ số lượng.

`BigDecimal` cung cấp số học thập phân chính xác cho tiền/amount invariants; `double` có thể sai do biểu diễn nhị phân và rounding. `int quantity` không biểu diễn field JSON **missing, explicit null, string sai kiểu, số thập phân**; cần raw parser/typed presence schema tests riêng.

Đổi transform build version vẫn cần execution/run manifest và node output revision mới (ngay cả khi output values không đổi) để biết **code nào đã tạo materialization**. Seed/values trùng không đồng nghĩa provenance trùng.

### 15.8. Bài 8 — Reference, filter và join

Với C-99 không match trong `CUSTOMERS-snap-v1` có complete manifest, outcome `UNKNOWN_CUSTOMER_REFERENCE` theo rule fixture. Nếu snapshot chưa sẵn hoặc thiếu population, outcome phải **NOT_EVALUATED_REFERENCE_UNAVAILABLE**, không thể kết luận “khách hàng chắc chắn không tồn tại”.

Nếu C-01 có hai matched reference rows cùng validity window, mỗi normalized row dùng C-01 có thể tạo **hai enriched rows**. Khi đó N01 amount200 có thể bị cộng **hai lần** nếu aggregate thiếu cardinality guard. Kiểm reference unique per `tenant/customer_id/as_of`, output row count và source→enriched fan-out.

Nếu policy production loại E04 vì quantity0, ghi **FILTER_DECISION/QUARANTINE edge** từ E04/S04 và reason `NON_POSITIVE_QUANTITY`; ghi accepted/rejected manifest. Golden diagnostic fixture **không** loại E04, nên không thay số 19 nodes của ví dụ bằng graph production mới.

Với input4, accepted2, rejected1, deferred1:

\[
4=2+1+1
\]

chỉ là conservation đúng nếu **cùng cutoff, cùng logical grain/version** và mọi row thuộc **đúng một** status hiện tại. Nếu một row từng rejected rồi replay accepted, không đếm cùng nó ở cả hai statuses current.

`joinFanoutFactor=4/4=1` không chứng minh tất cả lookup match: **A02 là một left-join row có reference null**, nên match3/4=75% dù row continuity100%. Với AVG, cần cả SUM và denominator/selection; không cộng ancestor values vì các stage lặp lại cùng records, reference không trực tiếp đóng góp amount và AVG không là phép SUM đơn.

Nếu reference chỉ enrich region, **không cần edge reference→amount field** trong formula lineage, nhưng vẫn cần **row-level REFERENCE_LOOKUP edge** và reference→region field derivation. Thêm dependency tới amount chỉ khi công thức thực sự dùng region/reference value.

### 15.9. Bài 9 — Coverage, lineage quality và PII

Trong golden fixture, source→staging, staging→normalized, normalized→enriched và enriched→diagnostic contribution đều **4/4=100%**. Reference matches `3/4=75%`, no-matches `1/4=25%`. Amount preservation mismatch `1/4=25%`.

Node capture `19/19=100%`; edge capture `19/19=100%` **chỉ theo fixture manifest được khai báo đầy đủ**, không chứng minh production instrumentation/lineage completeness.

Nếu mở rộng hypothetical manifest expected5 logical source orders nhưng observed4:

\[
\mathrm{SourcePresence}=\frac{4}{5}=80\%.
\]

Chưa được kết luận DAY01 final cho population 5. Cần missing-source/late-event incident và cutoff. Đây là **một kịch bản mở rộng**; đừng sửa ngầm expected count của golden fixture bốn events.

Nếu graph thiếu E03→S03, ta không biết edge ấy thiếu vì không có dependency hay instrumentation bị lỗi. Vì output còn E03 contribution theo source controls, phải ghi `INCOMPLETE_LINEAGE`, dùng code/manifest/evidence fallback và **không nói E03 vô can**.

`VerifiedRootCauseRate` cần investigated-case ground truth và reproduction/owner review; node/edge counts không tạo ra nhãn causal. Một finding có trace đầy đủ có thể vẫn có nhiều hypotheses chưa loại trừ.

Metadata nhạy cảm có thể gồm tenant ID, customer/order business keys, source object ref, topic/partition offset, deployment path, build/config reference, pipeline timestamps, reference join keys và link tới raw payload. Nên lưu evidence refs có ACL, chỉ hiển thị masked/opaque identifiers.

Ít nhất tám fields hỗ trợ forensic:

```text
incident_id,finding_id
environment,tenant_id,source_system,dataset_id
source_event_id,source_event_version
input_snapshot_ref,output_snapshot_ref
pipeline_run_id,transform_build_digest
schema_version,rule_id,rule_version
reference_snapshot_id,lookup_as_of
source_event_time,ingested_at,committed_at
impacted_node_id,edge_kind,field_pointer
observed_digest,expected_digest
evidence_acl_classification,owner_team
```

**Không** cho rằng hash là ẩn danh hoàn toàn hoặc một opaque link cho phép mọi user xem raw source. Quản trị quyền theo tenant, data classification, retention và audit.

Bốn coverage:

1. **Source presence:** expected logical events vs actually ingested.
2. **Evaluation:** eligible rule population vs assessed, NOT_EVALUATED tách riêng.
3. **Lineage capture:** expected committed nodes/edges/expressions vs observed.
4. **Diagnostic evidence:** incidents/findings có đủ snapshots, source/ref/code lineage để reproduce.

### 15.10. Bài 10 — RCA production và bằng chứng độc lập

Một trình tự mười bước:

1. Xác nhận severity, impacted consumer, dimension, rule và population.
2. Chốt incident scope: environment/tenant/dataset, event-time window, cutoff.
3. Chốt input/output materialization/version và source manifest.
4. Kiểm receipt redeliveries, logical events và missing/duplicate IDs.
5. Backward trace target, xác nhận graph integrity/coverage.
6. So per-row/per-field values và invariants theo từng stage.
7. Xác minh reference as-of, join cardinality, filters/quarantines.
8. Kiểm build digest/config/runtime logs, lập và phản chứng hypotheses.
9. Replay với immutable input/reference snapshots và corrected transform trong test environment; forward impact, idempotent correction.
10. Re-evaluate mọi quality gate, nhận owner approval, cập nhật RCA/audit và preventive actions.

Snapshot cần đóng băng tối thiểu `source event IDs+versions/raw refs, reference dataset/as-of, transform build/config digest, schema/rule versions, pipeline run/checkpoint, output materialization version`. Nếu không thể lấy đúng snapshot, ghi limitation trước khi so output.

Nếu NORM-v3 đúng nhưng consumer vẫn hiện290, kiểm **DAY01 materialization refresh, sink/output revision, cache TTL, retraction/upsert, stale writer, aggregator selection, monitor cutoff và consumer read version**. Có thể consumer đang xem DAY01/v1. Không đóng incident chỉ vì N03/v2 đã commit.

Một row không tới staging có thể do source missing, parser quarantine, filter, missing upstream partition hoặc instrumentation gap. Chỉ khi **manifest + rejection/filter ledger** cho thấy deliberate quarantine cùng reason/version mới kết luận row bị loại hợp lệ.

**Join-duplication hypothesis:** reference C-01 có hai active rows trong as-of interval khiến N01 hoặc N04 fan-out; kiểm `COUNT(*) BY join key/as_of` và edges N01→A01a/A01b. **Phản chứng:** source/ref keys unique theo contract và enrolled output row count không nhân, hoặc amount comparison chứng minh bug ở stage normalization trước join.

Để kết luận NORM-v2 gây lỗi **production**, cần thêm:

- Immutable source and code/config snapshots, deployment audit chứng minh build v2 chạy đúng cửa sổ.
- Evidence raw/staging/normalized values trên affected records, không chỉ metric tổng.
- Reproduction cùng build trên approved input (100→10) và corrected build (100→100).
- Kiểm alternative causes: late source correction, currency conversion, join/filter/denominator, sink duplicate.
- Owner/reviewer sign-off, impact/correction verification và các giới hạn còn lại.

Correction an toàn: versioned source/transform output, monotonic revision/fencing, transactionally linked lineage+materialization metadata, retract/recompute old contribution, idempotent outbox với stable operation IDs, consumer acknowledgement/reconciliation.

Báo cáo RCA nên có:

| Trường | Giá trị/ý nghĩa |
|---|---|
| `observation` | Triệu chứng và số đo đã xác nhận. |
| `evidence_status` | Complete/incomplete và nguồn chứng cứ. |
| `first_divergent_boundary` | Điểm sớm nhất phát sinh sai lệch có thể quan sát. |
| `candidate_cause` | HYPOTHESIS chưa verified, alternatives. |
| `causal_verification` | VERIFIED bằng reproduce, hoặc INCOMPLETE nếu thiếu dữ liệu. |
| `independent_findings` | Những lỗi không giải thích trực tiếp triệu chứng chính. |
| `blast_radius` | Known, possible và unknown downstream effects. |
| `correction` | Before/after versions, approver, rollback/compensation. |
| `gates` | Publish/quarantine/review và residual risks. |

Preventive controls: **amount preservation hoặc formula invariants ngay stage**, **reference as-of/cardinality checks**, **source→stage row count/identity reconciliation**, **lineage capture completeness gate**, **golden SQL–Java regression**, **fencing+idempotent replay** và **rule/transform version audit**. Một preventive control hiệu quả phải tạo được observable failure khi bị phá trong unit/integration/production-safe tests.

## 16. Checklist áp dụng và tổng kết

### 16.1. Checklist nguồn, ID và thời gian

1. **Định nghĩa incident scope:** environment, source, tenant, dataset, rule, window, consumer.
2. **Chốt source manifest:** expected event IDs/count, partitions, cutoff và source presence.
3. **Tách receipt với logical event:** dedupe chỉ khi event ID/version/payload thật sự tương đương.
4. **Không gộp correction vào retry:** có source revision/CDC LSN và source of truth rõ.
5. **Lưu raw source snapshot/digest:** có quyền, retention, event time, receive time.
6. **Lưu execution/build version:** transform/config/schema/rule versions không mơ hồ.
7. **Reference as-of xác định:** snapshot, valid-time interval, match cardinality và completeness.
8. **Vị trí output cụ thể:** materialization ID/revision và consumer read version.

### 16.2. Checklist mô hình lineage

9. **Granularity được công bố:** dataset, field hay record, không tự nâng mức độ chi tiết.
10. **Node identity đúng grain:** input/row/output versions và tenant isolation.
11. **Typed directed edges:** parent input→child output, phân biệt COPY, TRANSFORM, LOOKUP, AGGREGATE và FILTER/DECISION.
12. **Multi-parent/multi-child đúng:** không xóa một nguồn tham chiếu vì nó xuất hiện ở hai nhánh.
13. **Không dựng nguồn giả cho lookup không match:** ghi lookup decision và snapshot evidence.
14. **Edges tồn tại với committed outputs:** stage runs, source and target snapshot refs nhất quán.
15. **Kiểm completeness theo manifest:** nodes, edge types, expected row contribution sets.
16. **Reject invalid graph:** missing endpoint, self-edge, cycle, unexpected cross-tenant dependency.
17. **Backward và forward đều khả dụng:** xem cả cause candidates và downstream impact.
18. **Field expressions có version:** scale/rounding, formula input dependencies, UDF/build digest.
19. **Không cộng số tiền từ mọi ancestor:** chỉ dùng contribution edges và đúng aggregation semantics.

### 16.3. Checklist phát hiện sai lệch và nhân quả

20. **Đo data quality theo mẫu số đúng:** source, evaluated, quarantine, missing, published khác nhau.
21. **Tìm first divergent boundary:** so stage input/output trên same logical records.
22. **Phân biệt source-origin defect với transform-introduced defect:** ví dụ E04 vs N03.
23. **Phân biệt reference no-match với reference unavailable:** manifest/cutoff quyết định.
24. **Tìm filter/rejected-row decisions:** không gọi row mất là intentional reject nếu không có evidence.
25. **Kiểm join cardinality:** không mặc định 1:1 nếu có temporal/one-to-many relation.
26. **Đối soát per-row + aggregate:** tổng khớp chưa chứng minh các rows đúng.
27. **Tách symptoms và verified causes:** F-DAY-01 không tự là root cause mới.
28. **Phản chứng các giả thuyết:** duplicate deliveries, wrong filter, reference version, monitor population, join fan-out.
29. **Replay trên immutable snapshots và build có version:** không lấy latest reference im lặng.
30. **Ghi rõ uncertainty/evidence gaps:** thiếu raw hoặc instrumentation không là bằng chứng không ảnh hưởng.

### 16.4. Checklist correction, monitoring và bảo mật

31. **Correction không overwrite history:** ghi old/new materialization versions.
32. **Idempotent downstream effects:** retract/upsert/recompute và stable operation ID.
33. **Monotonic version/fencing:** worker cũ không commit đè snapshot mới.
34. **Backfill theo event-time và manifest:** late events, retractions, deleted rows được tính đúng.
35. **Consumer blast radius:** known/potential/unknown impacts, owner và acknowledgement.
36. **Gắn quality gate trước publish:** diagnostic aggregate có thể hữu ích cho RCA nhưng không phải output sạch.
37. **Theo dõi lineage capture health:** graph thiếu cạnh cũng cần operational alert.
38. **Bảo vệ PII trong metadata:** opaque refs, tenant isolation, ACL, audit và retention.
39. **RCA đóng khi bằng chứng đủ:** cause verified/reproduction, fixes, residual failures và owner approval.
40. **Regressions dùng golden dataset:** exact nodes, typed edges, stage totals, findings, version behavior, not just counts.

### 16.5. Bốn câu hỏi kiểm tra cuối bài

**Câu hỏi 1:** Vì sao `DAY01=290` không đủ để kết luận câu lệnh `SUM` trong aggregate bị lỗi?

**Đáp án:** Vì `A01+A02+A03+A04=200+80+10+0=290` đúng. Sai lệch bắt đầu sớm hơn ở `S03=100→N03=10`; aggregate chỉ sử dụng một contribution đã bị biến đổi sai.

**Câu hỏi 2:** Tại sao 5 physical receipts không có nghĩa source gửi năm orders độc lập?

**Đáp án:** Vì receipt-05 là **verified redelivery E01/v1** với cùng payload. Có **4 logical source events**, không nên nhân thêm O-1001.

**Câu hỏi 3:** Trong graph có R01→A01 và R01→A04, vì sao ancestors của DAY01 vẫn chỉ có **một R01**?

**Đáp án:** R01 là **một reference node dùng chung**, có hai đường phụ thuộc khác nhau. Truy vấn `GROUP BY node_id`/`Set` đếm distinct nodes; hai edges vẫn phải được giữ để minh bạch provenance.

**Câu hỏi 4:** Sau khi sửa bug normalization, tổng kiểm soát đúng380 nhưng E04 quantity0 và E02 C-99 chưa sửa. Có thể publish toàn bộ như data quality PASS không?

**Đáp án:** **Không.** Việc sửa N03 giải quyết mismatch và triệu chứng aggregate, nhưng source validity và reference integrity vẫn FAIL theo rule hiện hành; cần xử lý/quarantine/approval riêng cho các findings còn lại.

### 16.6. Bảng nhắc nhanh: loại câu hỏi và loại bằng chứng

| Câu hỏi | Bằng chứng phù hợp |
|---|---|
| “Báo cáo này lấy từ đâu?” | Backward typed lineage + snapshot refs. |
| “Nguồn này ảnh hưởng cái gì?” | Forward lineage + consumer inventory + output versions. |
| “Sai lệch xuất hiện ở đâu trước?” | Per-row field invariants qua stages + input/output evidence. |
| “Có do code phiên bản mới không?” | Build digest/config, deployment history, controlled replay/counterfactual. |
| “Có mất dữ liệu không?” | Source manifest, expected vs ingested, reject/defer ledgers, event-time cutoff. |
| “Có nhân bản record không?” | Source event identity, receipt/CDC versions, join cardinality, contribution edge count. |
| “Reference có đúng không?” | Reference snapshot/as-of, manifest completeness, valid-time and key uniqueness. |
| “Có thể phát hành sau sửa không?” | Re-run all applicable DQ gates, approved quarantine/waiver, consumer impact. |

**Ghi nhớ:** **Data lineage chỉ có giá trị điều tra khi phản ánh đúng đường đi, đúng phiên bản và đúng ý nghĩa của từng phép biến đổi.** Trong bài, **5 receipts** chứa **4 logical orders** và dẫn tới đồ thị **19 nodes, 19 edges**. Truy ngược từ **DAY01** cho **18 upstream ancestors**, nhưng chỉ phép đối soát **S03=100→N03=10** mới xác định điểm phát sinh delta **−90**; F-DAY-01 là triệu chứng downstream, còn quantity0 ở E04 và reference C-99 ở E02 là các vấn đề khác. Kết hợp **PostgreSQL recursive CTE, Java 17, field derivations, source/reference snapshots, source completeness, versioned replay, quality gates và RCA evidence** giúp hệ thống **DATA_QUALITY** không chỉ biết có dữ liệu sai mà còn **truy được đường biến đổi, kiểm chứng giả thuyết nguyên nhân và sửa đúng mà không làm mất lịch sử hoặc nhân tác động downstream**.
