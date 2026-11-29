# Theo dõi dữ liệu đầu vào tạo nên từng kết quả (data lineage)

Một báo cáo trong pipeline **DATA_PROCESSING** hiển thị **doanh thu USD/PHONE = 1.400 cent**. Con số đúng về mặt số học vẫn chưa đủ để tin cậy nếu người quản trị không trả lời được: nó đến từ những sự kiện nào, được làm sạch theo quy tắc nào, đã join với phiên bản danh mục sản phẩm nào, bản ghi bị gửi lại đã được loại chưa, và snapshot nào đang được công bố? **Data lineage (truy vết nguồn gốc và đường biến đổi dữ liệu)** giúp trả lời chuỗi câu hỏi đó.

Trong một pipeline chuẩn hóa → lọc → biến đổi → khử trùng lặp → join → gom nhóm → tổng hợp, mỗi kết quả có thể phụ thuộc **nhiều nguồn và nhiều phép biến đổi**. Một `SUM` có hàng triệu bản ghi đóng góp; một phép join bổ sung thuộc tính từ bảng tham chiếu; một correction có thể làm giảm giá trị của một kết quả đã công bố. Nếu chỉ có log “job succeeded”, ta không biết *những* đầu vào nào đã tạo ra giá trị hiện tại. Nếu chỉ lưu tên file nguồn, ta cũng chưa thể truy ngược chính xác record nào đóng góp.

Bài thuộc chương **Chất lượng và truy vết**, trong module **DATA_PROCESSING**. Mục tiêu là thiết kế lineage **vừa đủ để kiểm chứng**, xử lý khác biệt giữa batch, streaming và phân tán, đồng thời không làm nổ bộ nhớ, lộ dữ liệu nhạy cảm hoặc giả vờ có truy vết chính xác khi chỉ lưu thống kê tổng quát. Các ví dụ dùng Java 17, Collections và Stream API.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích lineage, provenance, business result, metadata vận hành, audit trail và log/trace; nhận ra chúng có thể liên kết nhưng không thay thế nhau.
2. Phân biệt **dataset-level**, **column/field-level**, **record-level** và khi cần **cell-level lineage**.
3. Thiết kế các danh tính bền vững: `sourceDataset`, `sourceSnapshot`, `partition/offset` hoặc file/row, `eventId`, `runId`, `logicVersion`, `referenceVersion`, `resultKey/revision`.
4. Diễn giải quan hệ nhiều-nhiều giữa source events, records tham chiếu, phép join, group/window và output revisions.
5. Xử lý lineage của `filter`, `dedup`, `map`, `join`, `groupBy`, `SUM/COUNT`, correction/retraction và dữ liệu đến muộn.
6. Phân biệt **đóng góp trực tiếp (contributors)**, **phụ thuộc chỉ để tra cứu/kiểm soát (dependencies)** và **bản ghi bị loại**.
7. Biết khi nào lưu exact contributor IDs, khi nào chỉ giữ manifest/range/checksum/lineage summary, và các giới hạn kiểm chứng của mỗi lựa chọn.
8. Xây Java 17 demo giữ provenance qua các bước normalize, dedup, join, aggregate và truy ngược một result tới input records.
9. Thiết kế bảng SQL, publication manifest, quality gate và audit để phục vụ truy vấn “vì sao có kết quả này?” hoặc “dữ liệu nguồn X ảnh hưởng kết quả nào?”.
10. Đối soát lineage khi restart, retry, update reference, rescale worker, window revision và backfill.
11. Bảo vệ dữ liệu nhạy cảm, kiểm soát cardinality, thời gian lưu và quyền truy cập cho lineage.
12. Viết test chứng minh mỗi output có provenance đúng, không nhận duplicate effect và không công bố FINAL khi lineage/độ đầy đủ chưa hợp lệ.

## 2. Lineage là gì, và nó khác audit/log/trace ra sao?

**Data lineage** mô tả *dữ liệu nào đi qua bước biến đổi nào để tạo nên dữ liệu nào*. Có hai hướng truy vấn thường gặp:

- **Backward lineage / upstream tracing:** từ một result đi ngược về source datasets, records, versions và phép biến đổi.
- **Forward lineage / impact analysis:** từ một source record hoặc rule version đi xuôi để xác định output, báo cáo, hệ thống nào bị ảnh hưởng.

**Provenance** thường nhấn mạnh bằng chứng về nguồn gốc/đóng góp của dữ liệu (record, artifact, version, derivation); trong thực tế hai thuật ngữ đôi khi được dùng gần nghĩa nhau. Bài này dùng *lineage* cho đồ thị quan hệ toàn pipeline và *provenance* cho dấu vết chứng minh nguồn/đóng góp của một output cụ thể.

| Thứ cần trả lời | Nguồn thông tin phù hợp | Không thể tự suy ra |
|---|---|---|
| “PHONE hôm nay là 1.400 cent từ đâu?” | Result lineage theo group/window/revision | Chỉ từ CPU hoặc log level |
| “Rule chuẩn hóa nào đã xử lý event E-03?” | Lineage + `logicVersion`/rule version | Chỉ từ `eventId` |
| “P2 đã retry mấy lần?” | Attempt audit, structured log, metrics | Bao nhiêu business effect đã commit |
| “Tại sao unit bị quarantine?” | Decision audit + source identity + reason code | Từ published SUM |
| “Stage join mất 2 giây ở đâu?” | Trace, latency metrics, logs | Input records nào tạo output business |
| “Nguồn X bị sửa thì cần rebuild cái gì?” | Forward lineage/impact index + dependency versions | Chỉ từ trace ID |
| “Kết quả FINAL hiện hành là bản nào?” | Publication pointer/manifest có commit | Chỉ từ log “publish started” |

**Một log có correlation ID không tự trở thành record-level lineage.** Log có thể bị sample, lặp hoặc mất theo retry. Ngược lại, lineage cũng không thay trace: biết output đến từ file nào không cho biết HTTP call bị nghẽn ở đâu. Để phục vụ kiểm toán, có thể lưu lineage, audit và commit marker trong các hệ bền vững/được phân quyền riêng rồi nối chúng bằng ID.

## 3. Ví dụ xuyên suốt: doanh thu và danh mục sản phẩm

Giả sử nguồn `sales-events` thuộc snapshot `S42`, còn bảng tham chiếu `product-catalog` thuộc snapshot `C7`. Chúng ta nhận:

| Event ID | Nơi xuất hiện | SKU | Amount (cent) | Ý nghĩa |
|---|---|---|---:|---|
| E-01 | P0:10 | P1 | +1.200 | SALE |
| E-02 | P0:11 | B1 | +500 | SALE |
| E-03 | P1:20 | P1 | +300 | SALE |
| E-04 | P1:21 | L1 | +2.500 | SALE |
| E-05 | P2:30 | P1 | -100 | CORRECTION hợp lệ |
| E-06 | P2:31 | B1 | +200 | SALE |
| E-03 | P1:22 | P1 | +300 | Bản gửi lại cùng ID và payload |

Snapshot danh mục `C7`:

| SKU | Category | Record nguồn tham chiếu |
|---|---|---|
| P1 | PHONE | C7/catalog:0 |
| B1 | BOOK | C7/catalog:1 |
| L1 | LAPTOP | C7/catalog:2 |

Giả sử tất cả là USD, validation thành công và mỗi business event ID bất biến. Sau dedup và join:

| Output key | COUNT | SUM (cent) | Các event thật sự đóng góp |
|---|---:|---:|---|
| USD/PHONE | 3 | 1.400 | E-01 (+1200), E-03 (+300), E-05 (-100) |
| USD/BOOK | 2 | 700 | E-02 (+500), E-06 (+200) |
| USD/LAPTOP | 1 | 2.500 | E-04 (+2500) |
| **Tổng USD** | **6** | **4.600** | Sáu event duy nhất |

Như vậy, truy ngược `USD/PHONE=1400` không chỉ cần ba `eventId`, mà còn cần biết chúng được join với record danh mục `P1` thuộc phiên bản `C7` và xử lý bằng logic/rule nào. Bản E-03 ở `P1:22` là **một physical source occurrence có thật**, nhưng không tạo business contribution mới; nó phải xuất hiện ở decision/dedup audit, **không** trong tập contributor đã commit hai lần.

### 3.1. Đồ thị derivation của một output

```mermaid
flowchart LR
    S1["E-01 / P0:10 / +1200"] --> N[Normalize + validate]
    S2["E-03 / P1:20 / +300"] --> N
    S3["E-05 / P2:30 / -100"] --> N
    S4["E-03 replay / P1:22"] --> D[Dedup decision: skip]
    N --> J[Join SKU P1]
    R["Catalog C7 / P1 -> PHONE"] --> J
    J --> A["Group USD/PHONE<br>COUNT=3, SUM=1400"]
    A --> V[Validate + staging]
    V --> P["Published output revision"]
    D -.-> U[Dedup/audit ledger]
```

Nét liền thể hiện đường dẫn **dữ liệu đóng góp**; nhánh replay đi tới **audit của record bị loại**, không tăng tổng. Bước `Join` phụ thuộc vào catalog `C7`; chỉ thay catalog sang `C8` mà không tái tính/kiểm chứng có thể đổi category của P1 dù không có sale nào mới.

### 3.2. Lineage có nhiều loại quan hệ

Không phải mọi cạnh đều có nghĩa “cộng thêm một record”. Trong mô hình nên phân biệt:

- **DERIVED_FROM:** output fact tạo từ một input fact.
- **CONTRIBUTED_TO:** event tạo một đóng góp `(+amount,+count)` vào aggregate.
- **LOOKED_UP_IN:** join sử dụng reference record hoặc reference snapshot.
- **FILTERED_OUT:** event không qua predicate theo rule có version.
- **DEDUP_SKIPPED:** một occurrence bị bỏ vì đã có event identity tương đương.
- **CORRECTED_BY / RETRACTED_BY:** revision/correction thay đổi hiệu lực trước.
- **PUBLISHED_AS:** staging artifact được chọn trong output snapshot/revision.

Nếu chỉ dùng một cạnh `dependsOn` chung cho mọi trường hợp, người đọc có thể đếm nhầm reference record thành một giao dịch, hoặc cho rằng bản duplicate đã đóng góp vào doanh thu.

## 4. Các mức độ chi tiết của lineage

### 4.1. Dataset-level lineage

Ví dụ:

```text
sales-events (S42) ─┐
                    ├─ normalize+join+group (logic-v5) ─ daily-sales (run-42)
product-catalog (C7) ─┘
```

Cho biết **dataset và phiên bản** nào ảnh hưởng tới dataset kết quả. Hữu ích cho catalog, discovery, dependency và impact analysis quy mô lớn.

**Không chứng minh** cụ thể E-01 hoặc E-03 đã đóng góp vào `USD/PHONE`, bởi cạnh dataset-level chỉ nói hai dataset tham gia pipeline.

### 4.2. Column/field-level lineage

Ví dụ:

```text
sales.amountCents  -> validation -> SUM -> result.totalCents
sales.eventId      -> dedup                -> unique contribution set
sales.sku          -> join catalog.sku
catalog.category   -> normalize            -> result.category
sales.currency     -> normalize            -> result.currency
```

Cho biết **trường đầu vào nào** quyết định từng trường đầu ra. Rất hữu ích khi schema drift, đổi cách làm tròn hoặc đổi mapping. Nhưng nó vẫn không xác định chính xác **record nào** đóng góp vào một output row.

### 4.3. Record-level lineage

Với `USD/PHONE` revision R1:

```text
resultId = (daily-sales, run-42, R1, USD, PHONE)

contributors:
  E-01 -> sales-events/S42/P0/offset=10; amount=+1200
  E-03 -> sales-events/S42/P1/offset=20; amount=+300
  E-05 -> sales-events/S42/P2/offset=30; amount=-100

lookup dependencies:
  catalog/C7/P1 -> category=PHONE
```

Record-level lineage hỗ trợ các câu hỏi “bản ghi nguồn nào ảnh hưởng output cụ thể?”. Với join một-nhiều, cần ghi identity của **cặp match** hoặc quy tắc multiplicity thay vì chỉ danh sách input IDs rời rạc.

### 4.4. Cell/value-level lineage

Thậm chí một output row có nhiều trường với nguồn khác nhau:

```text
output.totalCents  <- SUM(amountCents của E-01,E-03,E-05)
output.eventCount  <- COUNT(effective contributions)
output.category    <- catalog C7/P1/category
output.businessDay <- window assignment policy + eventTime
```

Cell-level lineage giúp kiểm chứng chính xác từng giá trị nhưng **đắt** hơn dataset/record-level. Không phải mọi pipeline đều cần lưu vĩnh viễn các cạnh tới từng ô. Chọn mức chi tiết theo nhu cầu audit, correction, debugging và chi phí storage.

### 4.5. Bảng chọn mức độ

| Câu hỏi | Mức tối thiểu thường cần |
|---|---|
| Dataset nào phụ thuộc file A? | Dataset-level + version |
| Rule nào tạo trường `totalCents`? | Column-level + logicVersion |
| Event E-03 đi vào nhóm nào? | Record-level + reverse index |
| Vì sao result PHONE bằng 1400? | Record contributors + transformations |
| Đổi catalog C7 sang C8 ảnh hưởng nhóm nào? | Reference dependency theo record/key hoặc conservative dataset-level |
| Tỷ giá nào áp cho ô `totalVnd`? | Field/cell-level + reference rate version |
| Có thể replay y nguyên không? | Source snapshots + versions + deterministic transforms + commit identity |

Mức thấp hơn có thể dùng để đánh giá **vùng ảnh hưởng bảo thủ**, nhưng không được tuyên bố là truy vết chính xác từng event nếu thực tế chỉ lưu dataset name.

## 5. Danh tính lineage: không dùng một ID mơ hồ cho mọi việc

Một record thực tế có **ít nhất ba lớp danh tính**:

1. **Physical source occurrence:** lần xuất hiện tại file/row, topic/partition/offset hoặc object/version.
2. **Logical business event:** `eventId` ổn định để dedup các lần giao lại cùng sự kiện.
3. **Effect/output identity:** phép biến đổi, key nhóm, cửa sổ và revision nơi event tạo hiệu lực.

Ví dụ:

```text
Physical reference:
  dataset=sales-events
  snapshot=S42
  partition=P1
  offset=20
  recordId=E-03

Logical event:
  eventId=E-03
  payloadDigest=...

Output:
  dataset=daily-sales
  run=run-42
  logicVersion=logic-v5
  referenceVersion=C7
  key=(USD,PHONE)
  revision=1
```

Nếu E-03 được redeliver ở `P1:22`, physical occurrence thay đổi nhưng logical event và effect không đổi. Nếu E-03 có payload khác, đó là **conflict**, không được lặng lẽ chọn bản bất kỳ. Nếu business muốn sửa một giao dịch, nên sử dụng **correction/revision có identity riêng và quan hệ với fact gốc**, không tái sử dụng event ID bất biến cho payload mới.

### 5.1. Source snapshot quan trọng hơn timestamp đọc

Một filename có thể bị overwrite, một topic có retention, một bảng tham chiếu có thay đổi theo thời gian. Muốn truy vết/tái lập cần định danh **phiên bản nội dung**:

- File: URI/path + object version/generation hoặc immutable content digest + row range.
- Kafka-like source: cluster/topic/partition/offset cùng danh tính topic/source snapshot/retention policy.
- Database: table/schema + snapshot/transaction ID hoặc CDC log position + version rule.
- Reference: catalog version, effective time range và bản ghi được join.

**Chỉ lưu `readAt=2026-11-29T...` không đủ** để chứng minh nội dung nguồn không đổi.

### 5.2. Hàm biến đổi cũng là một phần lineage

Nguồn giống nhau nhưng:

```text
logic-v1: category = raw category
logic-v2: category = normalized catalog category
```

có thể tạo output khác. Vì vậy cần `logicVersion`, schema version, config/filter policy, timezone, window definition, currency conversion rule, rounding mode và reference snapshot phù hợp. Khi cần tái lập chính xác, phải bảo đảm code/config/artifacts hoặc một cơ chế xác thực tương đương vẫn truy cập được.

## 6. Lineage qua từng phép toán của pipeline

| Phép toán | Output cần gắn lineage thế nào? | Rủi ro khi thiếu |
|---|---|---|
| **Normalize** | Giữ source ref và rule/version đã áp dụng | Không giải thích vì sao key đổi |
| **Filter** | Ghi decision + reason với source ref khi cần audit | “Biến mất” event, khó phân biệt lỗi với skip |
| **Map/transform** | Liên hệ output field với input fields/rule | Không biết nơi tạo giá trị |
| **Dedup** | Chọn một logical effect; ghi các physical occurrences bị loại | Đếm trùng hoặc không giải thích duplicate |
| **Join** | Ghi hai/many source refs theo từng match và reference version | Không biết thuộc tính đến từ bảng nào |
| **GroupBy** | Gắn group key với tập contributions | Không thể truy từ tổng về thành viên |
| **SUM/COUNT** | Ghi đóng góp/multiplicity/delta theo contract | Sai khi replay/correction/window |
| **Sort/top-k** | Ghi comparator/rule/tie-break khi quyết định thành viên | Khó tái lập thứ hạng |
| **Window** | Ghi event-time, window bounds, watermark policy, revision | Không giải thích late update |
| **Publish** | Gắn artifact/output revision với run/manifest/commit | Trộn snapshot hoặc truy vết bản chưa active |

### 6.1. `filter`: không có output cũng phải có lý do khi cần

Một record có `kind=HEARTBEAT` được loại theo hợp đồng; record `amountCents` không parse được phải STOP hoặc QUARANTINE tùy policy. Nếu lưu chỉ output accepted, hai nguyên nhân đều trông như “record mất”.

Một decision record có thể là:

```text
sourceRef: sales-events/S42/P3:58
eventId: E-UNKNOWN
decision: QUARANTINED
reasonCode: INVALID_AMOUNT
ruleVersion: validation-v4
commitId: quarantine-334
```

**Không lưu `filtered_out` như `contributed=0`** khi đó là lỗi nguồn và chưa có quyết định nghiệp vụ cho phép skip.

### 6.2. `dedup`: mọi occurrence khác tập contributor

Trong ví dụ, E-03 nhận hai lần. Có thể có:

```text
APPLIED logical event E-03 from P1:20
DEDUP_SKIPPED occurrence P1:22 -> references E-03/P1:20
```

Lineage của `SUM` chỉ tính contribution E-03 **một lần**. Audit vẫn có thể ghi hai attempts/occurrences. Cần retention đủ dài để khử trùng lặp trong phạm vi retry/replay; một `HashSet` RAM không thay durable dedup ledger sau crash.

### 6.3. `join`: khóa nối chưa phải bằng chứng match

Nếu `sales.sku=P1` join với `catalog.sku=P1` từ snapshot `C7`, mỗi enriched event có hai nguồn liên quan:

```text
enriched(E-03) depends_on:
  sale record sales-events/S42/P1:20
  product record product-catalog/C7/catalog:0
```

Nếu catalog có hai bản ghi P1 do chất lượng dữ liệu xấu, join có thể fan-out thành hai output. Lineage phải phản ánh **hai match thật hoặc chặn join sai**; không được giữ một P1 ngẫu nhiên rồi tuyên bố duy nhất. Với as-of/temporal join còn cần validFrom/validTo, event time, processing time và reference revision.

### 6.4. `groupBy/SUM`: tập contributor và phép cộng

Với group PHONE:

```text
Contribution tuples:
  (E-01, sale=P0:10, catalog=C7/P1, +1200)
  (E-03, sale=P1:20, catalog=C7/P1, +300)
  (E-05, sale=P2:30, catalog=C7/P1, -100)

count = 3
sum   = +1200 + 300 - 100 = 1400
```

Nếu lưu **set các nguồn tham chiếu độc nhất** thì chỉ thấy một catalog row `P1`; không có nghĩa aggregate chỉ có một contribution. Một source row có thể được tra nhiều lần; một contribution cần giữ cả **fact** lẫn **reference** và quan hệ match.

### 6.5. Correction/retraction: lineage cần chiều thời gian và phiên bản

Một correction có thể được mô hình hóa bằng **delta riêng** (như E-05 = -100), hoặc **upsert/retraction** thay giá trị fact cũ. Hai hợp đồng khác nhau:

```text
Delta model:
  SUM += correctionDelta

Replacement model:
  SUM -= oldContribution
  SUM += newContribution
```

Trong replacement model, lineage nên chỉ ra output revision cũ, fact bị thay thế, contributor của bản mới và lý do correction. Không cộng toàn bộ giá trị các revision full-value để tính doanh thu; một revision mới **thay** bản trước chứ không phải event sale mới.

## 7. Chọn mô hình lưu: exact contributors, manifest hay lineage summary?

Việc ghi một cạnh lineage cho mỗi đóng góp có thể rất tốn kém. Nếu một bảng kết quả có 100 nhóm nhưng được tính từ 500 triệu event, **exact record-level lineage** có thể cần tới hàng trăm triệu quan hệ đóng góp, chưa kể join fan-out, cửa sổ trượt và output revisions. Vì vậy cần chọn mức chi tiết với ngân sách rõ ràng.

| Mô hình | Lưu gì? | Trả lời tốt | Không tự trả lời |
|---|---|---|---|
| **Exact contributor edges** | Output ID → từng event/source ref + role/amount | Tại sao tổng này có từng đóng góp? | Cần storage/index lớn, retention |
| **Lineage manifest theo unit** | Output/run → source snapshot, file/partition/offset ranges, checksum | Output dùng những unit nguồn nào? | Event cụ thể có qua filter/join không |
| **Column-level graph** | Output field → input fields + rules | Rule/field thay đổi ảnh hưởng gì? | Danh sách từng event góp vào một row |
| **Aggregate summary** | Count, sum, distinct hash/count, min/max source range | Đối soát độ đầy đủ ở mức thống kê | Tập contributor chính xác nếu không lưu ID |
| **Compact membership index** | Sorted IDs, bitmap theo miền số, compressed sets | Kiểm tra membership/truy ngược theo ID | Cần đảm bảo miền identity, version, decoding |
| **On-demand recomputation** | Manifest + immutable source + code/rules/reference version | Tính lại provenance khi truy vấn | Không thể nếu nguồn/logic đã mất |
| **Sampled lineage** | Một phần edges đại diện | Điều tra xu hướng/đường đi ví dụ | Không chứng minh mọi contribution |

**Đừng gọi manifest theo file là “exact record-level lineage”.** Một file có thể chứa 10.000 record, nhưng filter chỉ giữ 30; file có xuất hiện trong manifest **không** chứng minh cả 10.000 record đóng góp. Nếu audit yêu cầu chứng minh từng event, phải lưu đủ contributor edges hoặc có khả năng tái tạo chính xác từ immutable inputs.

### 7.1. Hai kiểu truy vấn khác nhau cần index khác nhau

- **Backward:** `outputId -> contributor source IDs`. Có thể index `(runId,resultKey,revision)`.
- **Forward:** `sourceId/sourceRef -> affected output IDs`. Có thể index `(sourceDataset,sourceSnapshot,partition,offset)` hoặc `(logicalEventId,logicVersion)`.

Nếu chỉ lưu JSON array danh sách 10 triệu ID trong một output row, truy vấn backward có thể đơn giản nhưng forward impact query rất khó và việc cập nhật/correction trở nên nặng. Bảng cạnh hoặc index đảo có thể hữu ích hơn, nhưng phải tính chi phí storage/index và quyền truy cập.

### 7.2. Một ID nguồn không đủ để tái lập giá trị

Lineage edge `E-03 -> PHONE` nói E-03 có mặt. Để giải thích `SUM` cần biết:

- Event E-03 được đọc từ **snapshot/version nào**;
- Amount được chuẩn hóa ra bao nhiêu cent;
- Currency và group key từ phiên bản catalog/rule nào;
- Contribution sign/multiplicity (+300 hay -300);
- Có correction/retraction nào thay thế;
- Result revision nào có hiệu lực.

Lưu `amount` ở lineage edge có thể giúp đối soát nhanh, nhưng nếu edge chứa giá trị nhạy cảm thì phải phân quyền; đồng thời **business result vẫn là nguồn sự thật của số liệu đã công bố**, không được cho phép edge audit tùy tiện sửa tổng sau commit.

### 7.3. Hash/checksum là bằng chứng toàn vẹn, không tự tạo lineage

Một SHA-256 digest của source file hoặc output manifest hữu ích để phát hiện content drift; nếu hash ổn định, có thể tăng độ tin cậy rằng artifact được tham chiếu không bị thay đổi. Nhưng **hash một danh sách input IDs không trả lại danh sách đó**. Hash cũng không chứng minh chính sách dedup/filter/join đã đúng khi thuật toán tạo hash sai.

Nếu cần chứng minh tập contributor bằng Merkle tree hoặc proof, cần thiết kế canonical encoding, ordering, tree/version và giao thức xác minh. Không tự tuyên bố “đã có checksum, nên truy vết đầy đủ”.

## 8. Mô hình đồ thị lineage và metadata tối thiểu

Một mô hình tổng quát có **node** và **edge**:

```text
Node types:
  SOURCE_RECORD
  SOURCE_DATASET_VERSION
  REFERENCE_RECORD_VERSION
  TRANSFORM_RUN
  WORK_UNIT_ATTEMPT
  INTERMEDIATE_ARTIFACT
  OUTPUT_RECORD_VERSION
  PUBLISHED_SNAPSHOT

Edge types:
  READ_FROM, DERIVED_FROM, CONTRIBUTED_TO,
  JOINED_WITH, FILTERED_OUT, DEDUP_SKIPPED,
  CORRECTED_BY, PUBLISHED_AS
```

Một `OUTPUT_RECORD_VERSION` có thể nối đến 10.000 `SOURCE_RECORD`; một input record có thể nối đến nhiều output windows. **Đồ thị có thể là DAG** nếu mỗi node mang version/revision bất biến và cạnh được tạo theo hướng derivation; nếu dùng một node mutable “current value” cho mọi revision, bạn dễ tạo quan hệ mơ hồ hoặc cycle khi output mới ghi đè trạng thái cũ.

### 8.1. Metadata nên được gắn sớm ở ingestion

```text
sourceDatasetId   : sales-events
sourceSnapshotId  : S42
physicalPartition : P1
physicalPosition  : offset 20
recordId          : E-03
schemaVersion     : sale-v2
eventTime         : 2026-11-29T09:59:00Z
payloadDigest     : digest nếu cần verify
```

Các thông tin như partition/offset có thể chỉ còn ở connector. Nếu mất trước khi normalize, việc “đoán lại” nguồn của một row sau join/groupBy có thể bất khả thi. Đặt provenance metadata trong một **envelope bất biến** hoặc sidecar có khóa ổn định, và bảo toàn qua transform.

### 8.2. Chốt logic và reference version cho một run

Một run manifest tối thiểu:

```yaml
runId: run-42
datasetId: daily-sales
businessScope: 2026-11-29
sourceSnapshots:
  sales-events: S42
  product-catalog: C7
logicVersion: sales-aggregation-v5
normalizationVersion: normalize-v3
joinPolicy: exact-sku-one-to-one-v2
dedupScope: eventId-within-run-plus-durable-ledger
currency: USD
windowPolicy: daily-utc-v1
expectedUnits: [P0, P1, P2]
resultRevision: 1
visibility: STAGING
```

Đây là ví dụ khái niệm; **không phải YAML metadata bài học đang giao**. Trong hệ thật cần biểu diễn source offsets/ranges, object versions, schema evolution, quality gates, commit markers và watermark policy phù hợp. Trạng thái `STAGING` không có nghĩa consumer được đọc như FINAL.

### 8.3. Phân biệt “đã truy vết” với “đã commit”

Một worker có thể ghi lineage edges vào staging trước khi output được commit. Nếu task lỗi, các cạnh ấy là **attempt provenance**, không phải lineage của published business result.

Quy tắc nên là:

```text
Published output revision
  -> committed result artifact
  -> accepted work unit attempts
  -> immutable input snapshot/record refs
  -> immutable transform/config/reference versions
```

Nếu không có accepted-attempt/commit boundary, hai attempts của cùng work unit có thể sinh hai tập edges và làm sai phép đếm contributor.

## 9. Lineage trong Java Collections và Stream API

Với Java Stream, một pattern an toàn là đưa provenance đi cùng dữ liệu nghiệp vụ qua **immutable record**.

```java
record SourceRef(
        String dataset, String snapshot, String partition,
        long position, String recordId
) {}

record EnrichedSale(
        String eventId,
        String currency,
        String category,
        long amountCents,
        SourceRef saleRef,
        SourceRef productRef
) {}
```

Sau đó `map` biến `RawSale` thành một giá trị mới **có mang nguồn**; `filter` có thể tạo decision audit riêng; `collect` xây aggregate và contributor index.

### 9.1. Anti-pattern: chỉ giữ value, bỏ metadata quá sớm

```java
Map<String, Long> totals = rawEvents.stream()
        .map(this::normalize)
        .collect(Collectors.groupingBy(
                Sale::category,
                Collectors.summingLong(Sale::amountCents)));
```

Đoạn này phù hợp nếu **chỉ cần** tổng và đã có lineage đáng tin ở hệ khác. Nhưng nếu mọi metadata bị loại sau `normalize`, không thể từ `Map<String,Long>` duy nhất biết contributor IDs. `Map` không tự ghi ai đã đóng góp từng lần `SUM`.

### 9.2. Giữ provenance trong collector có hợp đồng

Một accumulator theo group có thể giữ:

```java
final class MutableAggregate {
    long count;
    long sumCents;
    List<Contribution> contributors = new ArrayList<>();

    void add(EnrichedSale sale) {
        long nextCount = Math.addExact(count, 1L);
        long nextSum = Math.addExact(sumCents, sale.amountCents());
        contributors.add(new Contribution(
                sale.eventId(),
                sale.saleRef(),
                sale.productRef(),
                sale.amountCents()));
        count = nextCount;
        sumCents = nextSum;
    }
}
```

`Contribution` ở đây là cấu trúc ví dụ có các trường vừa nêu; mục 12 cung cấp code tự chứa hoàn chỉnh. Mutable accumulator cần **owner rõ**: nếu nhiều task chạy song song, không chia sẻ `ArrayList`/`HashMap` không đồng bộ. Có thể dùng partial accumulators riêng từng partition và merge, hoặc một custom Collector đúng `supplier/accumulator/combiner/finisher`.

### 9.3. Không dùng `peek` để lưu lineage bắt buộc

```java
// SAI nếu edge là bằng chứng nghiệp vụ bắt buộc:
stream.peek(e -> lineageStore.saveEdge(e))
      .count();
```

`peek` là intermediate operation có thể bị lược bỏ khi kết quả terminal không cần traversal. Ngay cả khi chạy, nó không gắn output commit với cạnh lineage trong cùng giao dịch. Đối với lineage quan trọng, hãy tạo **data structure có provenance** trong đường tính toán, rồi ghi result + edge + marker theo giao thức bền vững. Không dùng `logger.info` hoặc `peek` như một transaction log.

### 9.4. Dedup trước aggregate

```java
Map<String, EnrichedSale> accepted = enriched.stream()
        .collect(Collectors.toMap(
                EnrichedSale::eventId,
                Function.identity(),
                (first, again) -> {
                    if (!sameBusinessPayload(first, again)) {
                        throw new IllegalStateException("Event conflict");
                    }
                    return first;
                },
                LinkedHashMap::new));
```

`sameBusinessPayload` là logic minh họa cần so các trường nghiệp vụ canonical, không so hai `SourceRef` vật lý khác nhau của cùng redelivery. Một collector như vậy giữ một accepted event per ID **trong phạm vi batch hiện tại**; production cần durable dedup khi replay xuyên process/checkpoint. Các physical occurrences bị loại vẫn cần audit riêng nếu yêu cầu giải thích.

### 9.5. Group key cần đủ các chiều

```text
GroupKey = (currency, category, businessDay,
            windowStart, windowEnd, logicVersion)
```

Nếu nhóm theo category đơn lẻ, lineage có thể gắn USD và EUR vào cùng result sai. Nếu window chồng lấn, một event có thể hợp lệ đóng góp nhiều cửa sổ; lúc ấy một `eventId` có nhiều cạnh `CONTRIBUTED_TO` là **đúng**, không phải duplicate effect.

## 10. Lưu lineage trong SQL: một mô hình tham khảo

Các bảng sau minh họa một dataset tổng hợp theo `(runId,revision,currency,category)`, có contributors exact và quyết định đối với physical source occurrences. Cú pháp theo PostgreSQL, cần điều chỉnh theo schema và retention của hệ thật.

```sql
-- Run có source/logic snapshot đã chốt.
CREATE TABLE lineage_runs (
    run_id             TEXT PRIMARY KEY,
    output_dataset     TEXT NOT NULL,
    sales_snapshot     TEXT NOT NULL,
    catalog_snapshot   TEXT NOT NULL,
    logic_version      TEXT NOT NULL,
    source_scope       TEXT NOT NULL,
    run_state          TEXT NOT NULL CHECK (
        run_state IN ('BUILDING','BLOCKED','VALIDATED','PUBLISHED')
    ),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Một phiên bản output; immutable sau khi commit.
CREATE TABLE output_versions (
    run_id          TEXT NOT NULL REFERENCES lineage_runs(run_id),
    revision        BIGINT NOT NULL CHECK (revision > 0),
    currency        TEXT NOT NULL,
    category        TEXT NOT NULL,
    event_count     BIGINT NOT NULL CHECK (event_count >= 0),
    total_cents     BIGINT NOT NULL,
    PRIMARY KEY (run_id,revision,currency,category)
);

-- Từng đóng góp đã CHẤP NHẬN vào output row.
-- Có thể nhiều output windows cho cùng eventId, nhưng một
-- event chỉ tạo tối đa một effect vào cùng output key/revision
-- trong hợp đồng ví dụ này.
CREATE TABLE output_contributors (
    run_id             TEXT NOT NULL,
    revision           BIGINT NOT NULL,
    currency           TEXT NOT NULL,
    category           TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    sale_dataset       TEXT NOT NULL,
    sale_snapshot      TEXT NOT NULL,
    sale_partition     TEXT NOT NULL,
    sale_position      BIGINT NOT NULL,
    catalog_snapshot   TEXT NOT NULL,
    catalog_partition  TEXT NOT NULL,
    catalog_position   BIGINT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    PRIMARY KEY (
        run_id, revision, currency, category, event_id
    ),
    FOREIGN KEY (run_id,revision,currency,category)
        REFERENCES output_versions(
            run_id,revision,currency,category
        )
);

-- Physical occurrences bị skip, quarantine hoặc applied.
-- Outcome theo chính occurrence; không dùng thay ledger
-- hiệu lực nghiệp vụ đã commit nếu giao thức khác.
CREATE TABLE processing_decisions (
    run_id           TEXT NOT NULL REFERENCES lineage_runs(run_id),
    source_dataset   TEXT NOT NULL,
    source_snapshot  TEXT NOT NULL,
    source_partition TEXT NOT NULL,
    source_position  BIGINT NOT NULL,
    event_id         TEXT,
    outcome          TEXT NOT NULL CHECK (
        outcome IN ('APPLIED','DEDUP_SKIPPED','SKIPPED','QUARANTINED')
    ),
    reason_code      TEXT NOT NULL,
    rule_version     TEXT NOT NULL,
    PRIMARY KEY (
        run_id,source_dataset,source_snapshot,
        source_partition,source_position
    )
);

-- Active pointer: consumer chỉ đọc committed publication.
CREATE TABLE published_outputs (
    dataset_id        TEXT PRIMARY KEY,
    active_run_id     TEXT NOT NULL REFERENCES lineage_runs(run_id),
    active_revision   BIGINT NOT NULL CHECK (active_revision > 0),
    visibility        TEXT NOT NULL CHECK (
        visibility IN ('PROVISIONAL','FINAL')
    )
);

CREATE INDEX idx_contributor_source
    ON output_contributors (
        sale_dataset,sale_snapshot,sale_partition,sale_position
    );

CREATE INDEX idx_contributor_event
    ON output_contributors (event_id);
```

**Lưu ý thiết kế:** đây là mô hình **giáo dục**, không phải schema production hoàn chỉnh. Hệ thật cần bảo đảm publication pointer chỉ trỏ tới run/revision đã có đủ rows và quality gate, constraint kiểm tra scope/catalog snapshot, phân quyền, partition/index, tránh thay đổi rows sau publish và transaction hợp lệ. Nếu một event hợp lệ đóng góp nhiều lần vào cùng output key theo phép join có multiplicity, khóa contributor phải bao gồm `matchId/contributionId` thay vì `event_id` đơn lẻ.

### 10.1. Truy ngược một output

```sql
SELECT
    event_id,
    sale_dataset, sale_snapshot, sale_partition, sale_position,
    catalog_snapshot, catalog_partition, catalog_position,
    amount_cents
FROM output_contributors
WHERE run_id = 'run-42'
  AND revision = 1
  AND currency = 'USD'
  AND category = 'PHONE'
ORDER BY event_id;
```

Kết quả dự kiến gồm E-01, E-03, E-05. Nếu muốn lấy **active** run, phải join `published_outputs` rồi dùng `active_run_id/active_revision` thay vì hardcode; tránh đọc output đang staging.

### 10.2. Truy xuôi từ một event

```sql
SELECT
    run_id, revision, currency, category, amount_cents
FROM output_contributors
WHERE event_id = 'E-03'
ORDER BY run_id, revision, currency, category;
```

Đây là impact index theo logical event ID. Nếu ID chỉ duy nhất trong **dataset/tenant/scope**, bổ sung các chiều đó vào khóa/truy vấn; không giả định mọi hệ sinh ID globally unique.

### 10.3. Đối soát COUNT/SUM với contributor edges

```sql
SELECT
    o.run_id, o.revision, o.currency, o.category,
    o.event_count,
    COUNT(c.event_id) AS contributors_count,
    o.total_cents,
    COALESCE(SUM(c.amount_cents), 0) AS contributors_sum
FROM output_versions AS o
LEFT JOIN output_contributors AS c
  ON c.run_id = o.run_id
 AND c.revision = o.revision
 AND c.currency = o.currency
 AND c.category = o.category
WHERE o.run_id = 'run-42'
GROUP BY
    o.run_id,o.revision,o.currency,o.category,
    o.event_count,o.total_cents;
```

Trong ví dụ mỗi event unique góp một dòng vào một output key, kỳ vọng `event_count = contributors_count` và `total_cents = contributors_sum`. Với hệ thật, phép `SUM(BIGINT)` của PostgreSQL có semantics precision riêng; cần kiểm soát range/scale khi xuất ra Java hoặc API. Nếu dùng **sampled lineage**, hai đẳng thức này không được áp dụng; phải gắn `lineageCoverage=PARTIAL/SAMPLED`.

### 10.4. Transaction công bố và tính bất biến

Một cách tổ chức là **ghi staging output/edges theo run và revision**, validate mọi unit, rồi trong transaction cập nhật run state và active pointer:

```sql
BEGIN;

-- Chỉ minh họa bước công bố sau khi tất cả artifact
-- và quality checks đã được xác minh ở ranh giới phù hợp.
UPDATE lineage_runs
SET run_state = 'PUBLISHED'
WHERE run_id = 'run-42'
  AND run_state = 'VALIDATED';

-- Trong hệ thật phải kiểm tra UPDATE trên tác động đúng 1 row,
-- revision có đủ output, không có run bị thay bất hợp lệ.
INSERT INTO published_outputs (
    dataset_id, active_run_id, active_revision, visibility
)
VALUES ('daily-sales', 'run-42', 1, 'FINAL')
ON CONFLICT (dataset_id)
DO UPDATE SET
    active_run_id = EXCLUDED.active_run_id,
    active_revision = EXCLUDED.active_revision,
    visibility = EXCLUDED.visibility;

COMMIT;
```

**Không dùng snippet như giao thức production đầy đủ:** nếu câu `UPDATE` ảnh hưởng 0 rows, `INSERT` vẫn có thể chạy; ứng dụng/stored procedure cần kiểm tra và rollback. Hơn nữa, phải có cơ chế concurrent-writer fencing/CAS cho active pointer và kiểm chứng lineage/output rows thực sự đã commit. Với object store, manifest pointer không giống atomic rename chung của mọi storage; cần thiết kế theo đảm bảo của hệ.

### 10.5. Audit attempt khác lineage của accepted output

Trong bảng `processing_decisions` có thể có một occurrence `DEDUP_SKIPPED` ở P1:22. Nó không phải contributor của `USD/PHONE`. Nếu worker crash rồi thực thi lại, có thể phát sinh nhiều attempt histories nhưng final output vẫn dùng một accepted effect theo logical event ID. Việc lưu trace/log cho mỗi attempt hữu ích, **không** thay bảng lineage được commit.

## 11. Hợp đồng Java: giá trị nghiệp vụ đi cùng provenance

Trong Java, một cách đơn giản để tránh “rơi” metadata giữa các stage là tạo record chứa cả business value và provenance. Không cần bắt mọi phép toán mang một danh sách khổng lồ: có thể dùng **SourceRef/Contribution** hoặc một ID trỏ tới kho lineage riêng.

```text
RawSale
  { SourceRef, eventId, sku, currency, kind, amountCents }
        |
        v normalize
Sale
  { SourceRef, canonical eventId/sku/currency/kind, amountCents }
        |
        v dedup(eventId)
Accepted Sale
  + dedup decision for duplicate physical occurrence
        |
        v join Product(sourceRef from catalog snapshot)
Contribution
  { eventId, sale SourceRef, catalog SourceRef, amountCents }
        |
        v group/aggregate
OutputRow
  { outputKey, count, sumCents, contributions }
```

Lưu ý hai danh tính:

- `eventId` dành cho **logical dedup** của một business event bất biến.
- `SourceRef` dành cho **physical occurrence** có thể khác giữa hai lần nhận lại.

Nếu tạo `record Sale(SourceRef,... )` rồi so hai record bằng `equals` để dedup, hai lần nhận E-03 ở vị trí khác nhau sẽ **không bằng nhau** do `SourceRef` khác nhau. Cần so **canonical business payload** theo event ID, không coi physical location là nội dung nghiệp vụ.

### 11.1. Một tác vụ nên trả gì?

Với batch nhỏ, có thể trả `List<EnrichedSale>`. Với batch lớn, task có thể ghi partial:

```text
workUnitResult:
  unitId, attemptId, sourceRange, sourceChecksum
  committedPartialStatsPath
  committedLineageEdgesPath
  resultCount/resultChecksum
  lineageCoverage=EXACT
  logicVersion, referenceVersion
```

Fan-in kiểm tra **cùng accepted attempt** cho stats và lineage. Không lấy stats của attempt A rồi lineage của attempt B nếu hai attempt có thể dùng reference snapshot khác nhau.

### 11.2. Kết quả công bố nên bất biến

`Map.copyOf` và `List.copyOf` bảo vệ cấu trúc collection qua API, nhưng chúng là **shallow copies**. Nếu map chứa `MutableAccumulator`, người đọc vẫn có thể sửa accumulator. Dùng immutable `record Stats`, `record Contribution`, `record OutputRow` và snapshot/commit rõ ràng.

### 11.3. Một event có thể tạo nhiều contributions

Trường hợp join một-nhiều:

```text
sale E7 joins payment PA, PB
=> 2 matched output records
```

Nếu hợp đồng muốn một output cho mỗi match, contribution identity cần `(saleEventId,paymentId)` hoặc một `matchId` ổn định. Đừng áp khóa `eventId` đơn lẻ rồi mất match hợp lệ. Nếu muốn **một sale một effect**, phải kiểm tra join cardinality và chọn quy tắc trước khi aggregate.

## 12. Ví dụ Java 17 hoàn chỉnh: từ output truy ngược contributor events

Ví dụ tự chứa này mô phỏng đúng dataset của mục 3 trong một JVM:

1. Nhận bảy physical sale occurrences từ snapshot `S42`.
2. Normalize fields sang dạng canonical bằng `Locale.ROOT`.
3. Dedup theo logical `eventId` nhưng giữ physical occurrence của bản bị gửi lại.
4. Join với immutable product catalog snapshot `C7`.
5. Tạo group `(currency,category)`, đồng thời lưu mỗi `Contribution` gồm sale SourceRef, catalog SourceRef và amount.
6. Đóng gói `OutputRow` có `Stats` và immutable contributor list.
7. Kiểm tra số học và lineage; truy ngược E-03; từ chối catalog bị thiếu.

Chương trình **không** có database, Kafka checkpoint, transaction hay publication thật. `status=STAGING` được in rõ để không nhầm report trong RAM với FINAL đã commit.

Lưu nguyên đoạn sau vào `RecordLineageDemo.java` và chạy với Java 17:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class RecordLineageDemo {
    static final String RUN_ID = "run-42";
    static final String LOGIC_VERSION = "sales-v5";
    static final String SALES_SNAPSHOT = "S42";
    static final String CATALOG_SNAPSHOT = "C7";

    record SourceRef(
            String dataset,
            String snapshot,
            String partition,
            long position,
            String recordId
    ) {
        SourceRef {
            Objects.requireNonNull(dataset);
            Objects.requireNonNull(snapshot);
            Objects.requireNonNull(partition);
            Objects.requireNonNull(recordId);
            if (position < 0) {
                throw new IllegalArgumentException("Negative position");
            }
        }

        String path() {
            return dataset + "/" + snapshot
                    + "/" + partition + ":" + position;
        }
    }

    record RawSale(
            SourceRef source,
            String eventId,
            String kind,
            String sku,
            String currency,
            long amountCents
    ) {}

    record Sale(
            SourceRef source,
            String eventId,
            String kind,
            String sku,
            String currency,
            long amountCents
    ) {}

    record Product(
            SourceRef source,
            String sku,
            String category
    ) {}

    record GroupKey(String currency, String category) {}

    // Một đóng góp đã được chấp nhận: fact và lookup cùng hiện diện.
    record Contribution(
            String eventId,
            SourceRef saleSource,
            SourceRef catalogSource,
            long amountCents
    ) {}

    record Stats(long count, long sumCents) {}

    record OutputRow(
            String runId,
            long revision,
            GroupKey key,
            Stats stats,
            List<Contribution> contributions
    ) {
        OutputRow {
            contributions = List.copyOf(contributions);
        }
    }

    record Report(
            String runId,
            String logicVersion,
            String catalogSnapshot,
            int physicalOccurrences,
            int uniqueBusinessEvents,
            Map<GroupKey, OutputRow> rows,
            List<SourceRef> dedupSkippedOccurrences
    ) {
        Report {
            rows = Map.copyOf(rows);
            dedupSkippedOccurrences =
                    List.copyOf(dedupSkippedOccurrences);
        }
    }

    static String canonical(String text, String name) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return text.strip().toUpperCase(Locale.ROOT);
    }

    static Sale normalize(RawSale raw) {
        Objects.requireNonNull(raw, "raw");
        SourceRef source = Objects.requireNonNull(raw.source());
        if (!source.dataset().equals("sales-events")
                || !source.snapshot().equals(SALES_SNAPSHOT)
                || !Objects.equals(
                        source.recordId(), raw.eventId())) {
            throw new IllegalArgumentException(
                    "Unexpected source snapshot/record identity");
        }

        String id = canonical(raw.eventId(), "eventId");
        String kind = canonical(raw.kind(), "kind");
        String sku = canonical(raw.sku(), "sku");
        String currency = canonical(raw.currency(), "currency");

        if (!kind.equals("SALE") && !kind.equals("CORRECTION")) {
            throw new IllegalArgumentException(
                    "Unsupported kind: " + kind);
        }
        if (!currency.equals("USD")) {
            throw new IllegalArgumentException(
                    "Demo accepts only USD");
        }
        if (kind.equals("SALE") && raw.amountCents() < 0L) {
            throw new IllegalArgumentException("Negative SALE");
        }
        return new Sale(
                source, id, kind, sku,
                currency, raw.amountCents());
    }

    // Physical SourceRef KHÔNG là thành phần của payload so sánh
    // cho logical redelivery cùng event ID.
    static boolean sameBusinessPayload(Sale a, Sale b) {
        return a.eventId().equals(b.eventId())
                && a.kind().equals(b.kind())
                && a.sku().equals(b.sku())
                && a.currency().equals(b.currency())
                && a.amountCents() == b.amountCents();
    }

    static final class MutableAggregate {
        long count;
        long sumCents;
        final List<Contribution> contributions =
                new ArrayList<>();

        void accept(Sale sale, Product product) {
            long nextCount = Math.addExact(count, 1L);
            long nextSum =
                    Math.addExact(sumCents, sale.amountCents());

            contributions.add(new Contribution(
                    sale.eventId(),
                    sale.source(),
                    product.source(),
                    sale.amountCents()));
            count = nextCount;
            sumCents = nextSum;
        }

        OutputRow freeze(GroupKey key) {
            List<Contribution> ordered =
                    contributions.stream()
                    .sorted(Comparator.comparing(
                            Contribution::eventId))
                    .toList();
            return new OutputRow(
                    RUN_ID,
                    1L,
                    key,
                    new Stats(count, sumCents),
                    ordered);
        }
    }

    static Report build(
            List<RawSale> physicalSource,
            Map<String, Product> products
    ) {
        // Stage 1: Stream normalize, không sửa source.
        List<Sale> normalized = physicalSource.stream()
                .map(RecordLineageDemo::normalize)
                .toList();

        // Stage 2: một logical event được APPLY một lần.
        Map<String, Sale> acceptedById = new LinkedHashMap<>();
        List<SourceRef> duplicates = new ArrayList<>();
        for (Sale sale : normalized) {
            Sale previous = acceptedById.putIfAbsent(
                    sale.eventId(), sale);
            if (previous != null) {
                if (!sameBusinessPayload(previous, sale)) {
                    throw new IllegalStateException(
                            "Conflicting eventId: " + sale.eventId());
                }
                duplicates.add(sale.source());
            }
        }

        // Stage 3: join với catalog đã pin version.
        Map<GroupKey, MutableAggregate> working =
                new HashMap<>();
        for (Sale sale : acceptedById.values()) {
            Product product = products.get(sale.sku());
            if (product == null) {
                throw new IllegalStateException(
                        "Missing catalog SKU: " + sale.sku());
            }
            SourceRef dimSource = product.source();
            if (!"product-catalog".equals(dimSource.dataset())
                    || !CATALOG_SNAPSHOT.equals(
                            dimSource.snapshot())
                    || !product.sku().equals(sale.sku())) {
                throw new IllegalStateException(
                        "Catalog snapshot/key mismatch");
            }
            GroupKey key = new GroupKey(
                    sale.currency(), product.category());
            working.computeIfAbsent(
                    key, ignored -> new MutableAggregate()
            ).accept(sale, product);
        }

        // Stage 4: đóng băng cả result và contributor edges.
        Map<GroupKey, OutputRow> rows = new HashMap<>();
        working.forEach((key, mutable) ->
                rows.put(key, mutable.freeze(key)));

        // Bất biến số học, trên ví dụ mỗi event tạo 1 contribution.
        long sumByGroup = rows.values().stream()
                .mapToLong(r -> r.stats().sumCents())
                .reduce(0L, Math::addExact);
        long sumByAcceptedEvents =
                acceptedById.values().stream()
                .mapToLong(Sale::amountCents)
                .reduce(0L, Math::addExact);
        long contributorsCount = rows.values().stream()
                .mapToLong(r -> r.contributions().size())
                .reduce(0L, Math::addExact);

        if (sumByGroup != sumByAcceptedEvents
                || contributorsCount != acceptedById.size()) {
            throw new AssertionError(
                    "Result and lineage mismatch");
        }

        return new Report(
                RUN_ID, LOGIC_VERSION, CATALOG_SNAPSHOT,
                physicalSource.size(), acceptedById.size(),
                rows, duplicates);
    }

    static SourceRef saleRef(
            String partition, long offset, String eventId
    ) {
        return new SourceRef(
                "sales-events", SALES_SNAPSHOT,
                partition, offset, eventId);
    }

    static SourceRef catalogRef(
            long position, String recordId
    ) {
        return new SourceRef(
                "product-catalog", CATALOG_SNAPSHOT,
                "catalog", position, recordId);
    }

    public static void main(String[] args) {
        Map<String, Product> catalog = Map.of(
                "P1", new Product(
                        catalogRef(0L, "DIM-P1"),
                        "P1", "PHONE"),
                "B1", new Product(
                        catalogRef(1L, "DIM-B1"),
                        "B1", "BOOK"),
                "L1", new Product(
                        catalogRef(2L, "DIM-L1"),
                        "L1", "LAPTOP"));

        List<RawSale> input = List.of(
                new RawSale(saleRef("P0", 10L, "E-01"),
                        "E-01", "SALE", "P1", "usd", 1200L),
                new RawSale(saleRef("P0", 11L, "E-02"),
                        "E-02", "SALE", "B1", "USD", 500L),
                new RawSale(saleRef("P1", 20L, "E-03"),
                        "E-03", "SALE", "P1", "USD", 300L),
                new RawSale(saleRef("P1", 21L, "E-04"),
                        "E-04", "SALE", "L1", "USD", 2500L),
                new RawSale(saleRef("P2", 30L, "E-05"),
                        "E-05", "CORRECTION", "P1",
                        "USD", -100L),
                new RawSale(saleRef("P2", 31L, "E-06"),
                        "E-06", "SALE", "B1", "USD", 200L),
                // Lượt giao lại cùng payload, source position khác.
                new RawSale(saleRef("P1", 22L, "E-03"),
                        "E-03", "SALE", "P1", "USD", 300L)
        );

        List<RawSale> before = List.copyOf(input);
        Report report = build(input, catalog);

        GroupKey phoneKey = new GroupKey("USD", "PHONE");
        OutputRow phone = report.rows().get(phoneKey);
        long globalTotal = report.rows().values().stream()
                .mapToLong(r -> r.stats().sumCents())
                .reduce(0L, Math::addExact);
        if (!input.equals(before)
                || report.physicalOccurrences() != 7
                || report.uniqueBusinessEvents() != 6
                || report.dedupSkippedOccurrences().size() != 1
                || phone.stats().count() != 3L
                || phone.stats().sumCents() != 1400L
                || globalTotal != 4600L) {
            throw new AssertionError("Unexpected report/lineage");
        }

        System.out.println("status=STAGING");
        System.out.println("physicalOccurrences="
                + report.physicalOccurrences());
        System.out.println("uniqueBusinessEvents="
                + report.uniqueBusinessEvents());
        System.out.println("dedupSkipped="
                + report.dedupSkippedOccurrences().size());
        System.out.println("totalCents=" + globalTotal);

        Comparator<GroupKey> order =
                Comparator.comparing(GroupKey::currency)
                        .thenComparing(GroupKey::category);
        Map<GroupKey, OutputRow> sorted = new TreeMap<>(order);
        sorted.putAll(report.rows());

        sorted.forEach((key, row) ->
                System.out.println(
                        key.currency() + "/" + key.category()
                        + " count=" + row.stats().count()
                        + " sumCents=" + row.stats().sumCents()
                        + " contributors="
                        + row.contributions().stream()
                        .map(Contribution::eventId)
                        .toList()));

        // Backward query: result USD/PHONE <- E-03 source + catalog.
        Contribution e3 = phone.contributions().stream()
                .filter(c -> "E-03".equals(c.eventId()))
                .findFirst().orElseThrow();
        System.out.println("trace E-03: "
                + e3.saleSource().path() + " -> "
                + e3.catalogSource().path()
                + " -> USD/PHONE");

        System.out.println("dedup occurrence: "
                + report.dedupSkippedOccurrences().get(0).path());

        // Missing required reference chặn tạo kết quả.
        Map<String, Product> brokenCatalog =
                new HashMap<>(catalog);
        brokenCatalog.remove("P1");
        try {
            build(input, brokenCatalog);
            throw new AssertionError(
                    "Missing catalog must fail");
        } catch (IllegalStateException expected) {
            if (!expected.getMessage()
                    .startsWith("Missing catalog SKU")) {
                throw expected;
            }
            System.out.println("missingDimensionBlocked=true");
        }
    }
}
```

Kết quả dự kiến:

```text
status=STAGING
physicalOccurrences=7
uniqueBusinessEvents=6
dedupSkipped=1
totalCents=4600
USD/BOOK count=2 sumCents=700 contributors=[E-02, E-06]
USD/LAPTOP count=1 sumCents=2500 contributors=[E-04]
USD/PHONE count=3 sumCents=1400 contributors=[E-01, E-03, E-05]
trace E-03: sales-events/S42/P1:20 -> product-catalog/C7/catalog:0 -> USD/PHONE
dedup occurrence: sales-events/S42/P1:22
missingDimensionBlocked=true
```

### 12.1. Giải thích hai dòng quan trọng

```text
trace E-03: sales-events/S42/P1:20
        -> product-catalog/C7/catalog:0
        -> USD/PHONE
```

Đây là một truy vấn **backward lineage**. Ta biết E-03 nguồn ở P1:20 và thuộc PHONE do join record P1 từ catalog C7. Không cần tìm thông tin này từ log “normalized event” không đảm bảo retention.

```text
dedup occurrence: sales-events/S42/P1:22
```

Đây là dấu vết một **physical redelivery**. Nó được giữ trong danh sách quyết định riêng; không có contributor edge thứ hai cho E-03, nên `SUM` không tăng từ 1400 lên 1700.

### 12.2. Tại sao tạo `Contribution` theo từng event?

Khi một `OutputRow` chứa `List<Contribution>`, ta có thể:

- Đối soát `COUNT` với số đóng góp trong mô hình **một event một effect vào một group**.
- Tính lại `SUM(amountCents)` trên các edges và so với `Stats.sumCents`.
- Tìm sự kiện nào có amount âm, reference nào tạo category và source position nào cần kiểm tra.
- Biết cùng một reference record có thể được nhiều events dùng mà không nhân count.

Đổi lại, số cạnh tăng theo lượng event. Với dữ liệu lớn, ta không nên giữ tất cả cạnh trong heap của một worker; hãy ghi chúng theo chunk vào **durable lineage store** hoặc dùng manifest và on-demand reconstruction nếu hợp đồng cho phép.

### 12.3. Giới hạn của code

1. Mọi dữ liệu nằm trong RAM; không có Kafka, database commit, checkpoint, watermark, fencing hoặc publication pointer.
2. `Report` ở trạng thái `STAGING`, không phải FINAL. Mã chỉ chứng minh các bất biến nội bộ trong một run nhỏ.
3. Dedup state chỉ có trong `build`; restart có thể gặp lại event. Production cần durable ledger/state và commit protocol.
4. Source ref `(dataset,snapshot,partition,position)` phải được connector cấp đúng; mã không tự kiểm chứng nội dung file/broker ngoài đời.
5. `eventId` được giả định ổn định và cùng ID/payload canonical phải tương đương. Correction là event mới có ID riêng; ví dụ không kiểm chứng link tới đơn hàng gốc.
6. Join lookup `P1/B1/L1` là **một-nhiều? Không:** demo cố tình dùng **một SKU -> một catalog record**, do hợp đồng category cần unique match. Với fan-out join phải mở rộng contribution identity.
7. `Map.copyOf` là shallow copy; an toàn ở đây vì keys và values là records chứa các cấu phần bất biến.
8. `String` normalized được tạo trong RAM; dữ liệu thực có thể cần chính sách canonicalization, dictionary IDs, privacy/PII và kiểm soát memory.
9. Mọi số tiền là USD cent trong miền `long`; `Math.addExact` kiểm tra overflow nhưng không giải quyết trường hợp cần `BigInteger`/decimal tùy quy mô.
10. `Set/Map` và `ArrayList` không được chia sẻ với nhiều thread trong demo; nếu parallelize phải có ownership/collector/merge an toàn.
11. Không có schema evolution/effective-time temporal join; catalog được pin ở C7 như một ví dụ.
12. Khi reference bị thiếu, code chặn toàn bộ run; sản phẩm khác có thể dùng QUARANTINE/PROVISIONAL khi đã có policy rõ.
13. Khả năng truy ngược record cụ thể phụ thuộc vào việc **giữ input bytes/immutable source** đủ lâu; danh sách SourceRef không tái tạo được nguồn đã bị xóa.
14. Chưa chạy benchmark hoặc compiler trong STEP 4; kiểm thử chạy mã và Content QA được dành cho quy trình kiểm tra tiếp theo.

## 13. Lineage trong batch processing

Một batch hữu hạn thường có **phạm vi nguồn có thể chốt trước**: danh sách file, checksum, partition hoặc snapshot database. Điều này cho phép thiết kế lineage theo **work unit**.

```text
Run R42 / source snapshot S42
  F00.parquet -> unit U00 -> stage result S00 + lineage L00
  F01.parquet -> unit U01 -> stage result S01 + lineage L01
  F02.parquet -> unit U02 -> stage result S02 + lineage L02

fan-in:
  verify U00,U01,U02 committed exactly once
  verify result checksums and lineage checksums
  merge contributions by business key
  validate count/sum and lineage coverage
  publish immutable version
```

### 13.1. Source manifests và các ranh giới source

Một manifest nguồn có thể giữ:

```text
sourceSnapshot = S42
sourceUnits = {
  F00: objectVersion=v8, checksum=..., rows=120000
  F01: objectVersion=v3, checksum=..., rows=90000
  F02: objectVersion=v5, checksum=..., rows=110000
}

requiredUnits = {F00,F01,F02}
```

Như vậy, khi cần chạy lại, hệ biết **tập file nào** phải đọc và có thể kiểm tra drift. Tuy nhiên, rows count/checksum chỉ chứng minh scope/consistency ở mức unit; chưa chứng minh mỗi record đã thực sự qua filter, join và aggregate đúng. Phải có decision/contribution evidence hoặc deterministic replay đủ điều kiện.

### 13.2. Retry sau một unit đã ghi kết quả

Giả sử F01 đã ghi partial result và lineage rồi crash trước khi ACK. Coordinator có thể chạy F01 lần hai:

```text
F01 attempt A -> result S01-A, lineage L01-A
F01 attempt B -> result S01-B, lineage L01-B

acceptedUnitAttempt[F01] = B
```

Fan-in chỉ được dùng **cặp S01-B + L01-B**; không được cộng cả A+B và không được lấy result từ A cùng lineage B. Nếu các attempt dùng cùng source snapshot/logic version và deterministic processing, chúng có thể tạo artifact tương đương, nhưng cần **commit marker/attempt identity** để chọn một và dọn những artifact chưa được chấp nhận.

### 13.3. Backfill có làm lineage cũ biến mất không?

Một đợt backfill có thể tạo `run-43` từ cùng source nhưng logic-v6 thay logic-v5. Nên giữ:

```text
run-42 / logic-v5 / result revision 1
run-43 / logic-v6 / result revision 2
active pointer -> run-43
```

Không sửa ngầm edges của run-42 thành edges mới. Nếu cần audit lịch sử “báo cáo đã hiển thị tại thời điểm X được tạo ra như thế nào?”, phải có cách truy ra **run và revision cũ** hoặc biết retention đã làm bằng chứng không còn đầy đủ.

## 14. Lineage trong streaming: event time, watermark và state

Streaming không có một tập nguồn hữu hạn chốt sẵn theo kiểu batch. Với windowed aggregation, output có thể thay đổi theo event đến sớm/muộn, checkpoint và revision.

Ví dụ window `W=[10:00,10:05)`:

```text
revision 1 EARLY:
  contributors = {E1,E2}
  count=2, sum=300

revision 2 ON_TIME:
  contributors = {E1,E2,E3}
  count=3, sum=450

revision 3 FINAL:
  contributors = {E1,E2,E3,E4}
  count=4, sum=500
```

**Đây là ba phiên bản của cùng một result window**, không phải ba tập giao dịch mới cần cộng lại. Lineage cho revision 3 có thể được lưu:

- **Full snapshot:** lưu toàn bộ contributors của revision 3.
- **Incremental changelog:** lưu quan hệ revision 3 **bổ sung E4** so với revision 2 và một pointer tới base revision.

Nếu dùng incremental lineage, cần replay/compact theo version để tái tạo đúng contributors. Không được xóa base revision khi còn consumer/audit cần pin vào nó.

### 14.1. Event time và processing time

Một event có:

```text
eventTime      = 10:03:57
ingestedAt     = 10:07:14
window         = [10:00,10:05)
sourcePosition = topic sales, partition 3, offset 904
```

Để giải thích tại sao event làm thay đổi window đã công bố ON_TIME, lineage cần biết `eventTime` và window assignment policy, có thể cả allowed lateness/watermark trigger version. Chỉ lưu `ingestedAt` không giải thích chính xác window membership.

### 14.2. Late data và retraction

Nếu event đến muộn được phép tạo correction:

```text
Output W revision 4:
  replaces revision 3
  reason=ACCEPTED_LATE_EVENT
  addedContributor=E5
  removedContributor=NONE
```

Nếu một correction rút hiệu lực E2, lineage changelog có thể ghi `removedContributor=E2` và `addedContributor=E6`. Phải có **quan hệ giữa các revision** để tránh báo cáo E2 vẫn còn hiệu lực trong bản mới.

### 14.3. Watermark không tự chứng minh hoàn chỉnh

Một watermark tiến qua cuối cửa sổ có thể đủ cho trigger theo runtime, nhưng muốn tuyên bố FINAL vẫn cần định nghĩa **partition idleness, allowed lateness, source progress, known missing partitions và correction policy**. Nếu một partition bị đánh idle sai, window có thể final sớm dù còn input hợp lệ chưa được nhìn thấy.

Lineage chỉ ghi những contributor đã xử lý không thể tự phát hiện record nguồn **chưa bao giờ đến**. Vì vậy completeness phải được đối soát với source offsets/manifests và quality gates, không chỉ nhìn danh sách contributor hiện có.

### 14.4. State TTL và retention

Với exact dedup/window lineage, state có thể tăng theo:

```text
numberOfGroups × numberOfOpenWindows
    × contributionsPerGroupWindow
```

Một event có thể thuộc nhiều sliding windows, tạo nhiều cạnh hợp lệ. Nếu dọn state trước allowed lateness hoặc khả năng replay/backfill yêu cầu, lineage có thể mất khả năng chứng minh revision và business aggregate có thể sai. Nếu giữ tất cả events vô hạn trong heap, pipeline sẽ không vận hành được. Cần TTL, external lineage store, snapshot compaction, watermark policy và retention được định nghĩa theo yêu cầu nghiệp vụ.

## 15. Xử lý phân tán: lineage qua shuffle, reducer và speculative attempts

Trong một pipeline có nhiều mapper và reducer:

```mermaid
flowchart LR
    A[Source P0 / S42] --> M0[Mapper attempt A]
    B[Source P1 / S42] --> M1[Mapper attempt B]
    M0 --> U[Shuffle by key]
    M1 --> U
    U --> R[Reducer USD/PHONE]
    R --> O[Partial output + contributor lineage]
    O --> C{Accepted commit + version check}
    C --> P[Published output revision]
```

### 15.1. Không xem mọi network shuffle message là contributor duy nhất

Một mapper có thể combine 1000 events thành một partial:

```text
partialStats=(count=1000,sum=420000)
partialLineage=reference to exact event IDs or immutable range+proof
```

Một shuffle message **không** đại diện một event. Nếu reducer chỉ giữ partial stats mà bỏ contributor identities và không còn source để replay, không thể trả lời record nào tạo result. Nếu cần exact lineage, partial cần mang pointer tới lineage artifact hoặc đủ identity/provenance để tái dựng.

### 15.2. Speculative execution và fencing

Hai attempts của cùng map unit có thể cùng hoàn tất để giảm latency:

```text
M0 attempt 7 -> partial sum 900, lineage artifact L7
M0 attempt 8 -> partial sum 900, lineage artifact L8
```

Chỉ một accepted attempt được dùng trong final fan-in, trừ khi giao thức có dedup chứng minh tương đương. Nếu cả hai partial được cộng, business SUM sai; nếu chỉ một sum được cộng nhưng cả L7 và L8 đều đưa vào lineage, contributor count cũng sai. Cần **commit/fencing đồng bộ ở cả data output và lineage**.

### 15.3. Reference broadcast và version drift

Một join với bảng sản phẩm nhỏ có thể broadcast catalog tới 20 workers. Nếu 19 worker dùng C7 còn một worker dùng C8, result có thể trộn category dù mỗi worker “thành công”. Lineage phải giúp phát hiện **referenceVersion mismatch**, không chỉ báo “đã dùng product-catalog”.

Ví dụ quality gate:

```text
expectedCatalogVersion = C7
usedVersions = {C7,C8}
=> REJECT run; không publish FINAL
```

### 15.4. Hot key làm bùng lineage

Nếu 80% sự kiện rơi vào `USD/PHONE`, một reducer có thể nhận hàng chục triệu contributors. Không nên đặt một `ArrayList<Contribution>` vô hạn trong reducer chỉ để “giữ lineage”. Có thể:

- Ghi append-only lineage edges theo segment/chunk;
- Lưu external object references hoặc compact index;
- Partition lineage theo output key + segment number;
- Tạo manifest/checksum cho từng segment;
- Chỉ chuyển pointer sau khi segment và data result đều commit;
- Giới hạn số byte trong RAM và in-flight network buffers.

Điều này là **tối ưu storage/flow**, không cho phép bỏ provenance bắt buộc.

## 16. Forward impact analysis: từ một thay đổi nguồn tới output cần sửa

Giả sử phát hiện record catalog `P1` ở snapshot C7 có category bị gán sai. Cần xác định những kết quả nào bị ảnh hưởng:

```text
catalog C7/P1
 -> joined sale events E-01,E-03,E-05
 -> daily-sales USD/PHONE run-42
 -> downstream report monthly-sales
 -> dashboard/partner export
```

### 16.1. Hai loại ảnh hưởng

1. **Direct impact:** output đã sử dụng record/reference cụ thể.
2. **Potential impact:** output được tạo bởi dataset/rule có thể bị ảnh hưởng, nhưng thiếu exact dependency để xác định subset.

Nếu chỉ có dataset-level lineage, phải chọn **rebuild scope bảo thủ** như mọi run dùng C7, thay vì tuyên bố chỉ một output key bị ảnh hưởng. Nếu có record-level reference edges, có thể thu hẹp vào nhóm/partition liên quan.

### 16.2. Impact của thay đổi schema

Ví dụ nguồn đổi tên `amountCents` thành `amountMinorUnit`:

```text
sales.amountCents
  -> normalize and validate schema-v2
  -> aggregate.totalCents
  -> result.totalCents
  -> API response
```

Column-level lineage giúp liệt kê stage và consumer cần cập nhật. Record-level lineage lại cần khi schema migration gây ra **một số record sai** và muốn truy từng output bị tác động.

### 16.3. Impact không tự đồng nghĩa mức thay đổi giá trị

Một event có thể nằm trong tập đầu vào của phép `MAX` nhưng không phải giá trị max hiện tại. Thay event ấy một chút có thể không đổi output. Lineage `dependsOn` thường mô tả **phụ thuộc khả dĩ hoặc đóng góp đã tham gia tính toán**, không tự là chứng minh phản thực tế rằng xóa event chắc chắn đổi giá trị.

Muốn xác định ảnh hưởng chính xác của một thay đổi, cần tính lại theo phép toán/rule hoặc có incremental maintenance thích hợp. Với `AVG`, `COUNT(DISTINCT)`, top-k và threshold filters, tác động phụ thuộc cả trạng thái các event khác.

### 16.4. Sửa lịch sử theo phiên bản

Quy trình sửa:

```text
Detect defect in source/reference/rule
 -> find affected output versions (forward lineage)
 -> pin corrected input/reference snapshot
 -> rerun/recompute affected scope
 -> reconcile contributors and aggregate
 -> create new result revision
 -> publish atomically
 -> preserve link to superseded revision
```

Không nên sửa trực tiếp bản FINAL đã công bố mà xóa dấu vết cũ. Một hệ có thể hỗ trợ legal redaction và retention theo policy, nhưng cần quản trị rõ việc bằng chứng lịch sử nào còn được lưu.

## 17. Quality gate: lineage phải giúp kiểm chứng chứ không chỉ để hiển thị đồ thị

Một hệ lineage dễ rơi vào tình trạng “vẽ được sơ đồ rất đẹp” nhưng không đủ bằng chứng để đối soát. Quality gate của result và lineage phải kiểm tra **tính đầy đủ, đúng phạm vi, đúng đơn vị và đúng commit**.

### 17.1. Đối soát phạm vi nguồn

Giả sử một run cần các phân vùng `P0,P1,P2`:

```text
expectedPartitions = {P0,P1,P2}
receivedPartitions = {P0,P1}
lineageRecords = 100% những record đã thấy ở P0,P1
```

Lineage có thể bao phủ **toàn bộ record đã nhận** nhưng run vẫn **thiếu P2**. Do đó:

```text
completePublishedInputScope
  = requiredUnitsCovered
  AND acceptedAttemptsValidated
  AND sourceProgressCommitted
  AND schema/referenceVersionsConsistent
```

Không lấy `lineageCoverage=100%` của hai partition làm bằng chứng đã xử lý đủ ba partition. Coverage phải có **mẫu số**, scope và phương pháp tính rõ ràng.

### 17.2. Các đẳng thức đối soát trong mô hình mỗi event một effect

Trong ví dụ mục 12:

```text
PhysicalOccurrences = 7
AcceptedLogicalEvents = 6
DedupSkippedOccurrences = 1

AcceptedLogicalEvents
  = SUM(output.eventCount)
  = COUNT(output_contributor_edges)
  = 6

SUM(acceptedEvent.amountCents)
  = SUM(output.sumCents)
  = SUM(contribution.amountCents)
  = 4600
```

Các đẳng thức ấy chỉ đúng khi đã khẳng định:

1. Mỗi logical event thuộc **một** output group/revision;
2. Join không fan-out;
3. Tất cả accepted events đã đi tới output;
4. Không có correction/retraction đặc biệt ngoài delta được tính trong tập;
5. Currency/đơn vị và scope được tách đúng;
6. Không có số học overflow hoặc lost partial;
7. Contributor edges là **EXACT**, không phải sampled.

Với sliding windows hoặc join một-nhiều, một event có thể đóng góp nhiều output rows; phải thay bất biến bằng phép đối soát dựa trên **contribution identity** và quy tắc membership, không ép `COUNT(edges) == COUNT(unique events)` toàn cục.

### 17.3. Kiểm tra quan hệ giữa lineage và output

| Kiểm tra | Câu hỏi |
|---|---|
| Source snapshot valid | Source refs còn trỏ tới đúng nội dung version đã khai báo? |
| Schema/logic version | Có unit dùng rule khác? |
| Reference consistency | Tất cả join dùng catalog/FX version được chấp thuận? |
| Dedup identity | Có logical event hiệu lực hai lần trong cùng projection? |
| Join cardinality | Số match có đúng 1:1 hoặc 1:N đã định? |
| Contributor completeness | Mọi accepted business effect có edge hoặc chỉ dẫn tái lập? |
| Aggregate reconciliation | `SUM/COUNT` từ edges có khớp output? |
| Quarantine completeness | Record lỗi được lưu bền vững trước ACK? |
| Window validity | Event thuộc đúng cửa sổ theo event-time policy? |
| Revision link | Bản mới thay bản cũ với correction reason hợp lệ? |
| Accepted attempt | Stats và lineage đến từ cùng committed attempt? |
| Publication | Active pointer chỉ trỏ tới output/lineage đã VALIDATED? |

### 17.4. Lineage coverage cần định nghĩa

Một số chỉ tiêu có thể có:

```text
acceptedLogicalEvents
eventsWithExactContributorEdges
contributorCoverageRatio
expectedWorkUnits
committedWorkUnits
lineageArtifactBytes
sourceRefsResolvableCount
sourceRefsExpiredCount
stagingUncommittedEdges
```

Ví dụ `eventsWithExactContributorEdges / acceptedLogicalEvents` có thể đo mức coverage trong một phạm vi rõ; nhưng nếu một event tạo nhiều contributions thì cần định nghĩa coverage theo event hay theo contribution. Hãy gọi `recordLineageMode=EXACT|MANIFEST|SAMPLED|UNKNOWN` để consumer biết giới hạn bằng chứng.

## 18. Lineage và quyền riêng tư: truy vết không có nghĩa cho phép xem mọi payload

Một đồ thị lineage có thể tiết lộ:

- Customer/order IDs;
- Vị trí file hoặc topic chứa dữ liệu nhạy cảm;
- Tên nguồn nội bộ, endpoint, tổ chức đối tác;
- Dòng tiền, trạng thái correction, thời điểm giao dịch;
- Quan hệ giữa những bản ghi vốn không được phép kết hợp;
- Sự hiện diện của một cá nhân trong một nhóm nhỏ.

Vì vậy, lineage **cũng là dữ liệu cần quản trị**.

### 18.1. Hợp đồng truy cập theo lớp

| Người đọc | Có thể được cấp | Không mặc định được cấp |
|---|---|---|
| Business consumer | Result published, version, tổng hợp và chất lượng | Raw event IDs/PII |
| Data quality operator | Scope/record IDs được pseudonymize, rule failure, quality metadata | Payload đầy đủ, secret |
| Data engineer | Metadata phiên bản, source locations, code/rule versions | Mọi dữ liệu cá nhân không giới hạn |
| Audit/compliance role | Durable provenance theo mục đích được phép | Quyền thay đổi bản đã commit |
| Infrastructure operator | Run/attempt/trace metrics | Dữ liệu tài chính thô nếu không cần |

Truy vấn backward/forward có thể cần **row-level/field-level access control**; không chỉ kiểm soát quyền đọc bảng `output_rows` mà bỏ trống bảng `output_contributors`. Trong multi-tenant hệ thống, tenant/scope phải là một phần của authorization và đôi khi identity/index key.

### 18.2. Hash/pseudonymization có giới hạn

Thay `customerId` bằng hash có thể giảm việc hiển thị trực tiếp danh tính, nhưng **hash không tự làm dữ liệu vô danh**: với miền ID nhỏ hoặc dữ liệu có thể liên kết, người khác có thể suy ngược hoặc đối chiếu. Khi cần pseudonymization, dùng kỹ thuật thích hợp như keyed HMAC/tokenization, quản lý khóa, phân quyền và retention theo yêu cầu.

Không dùng raw personal identifiers làm **metrics labels**, vì cardinality và rò rỉ. Lineage store có thể cần identity đủ chi tiết để điều tra, nhưng phải truy cập theo quyền và audit việc tra cứu.

### 18.3. Retention của source và lineage phải đồng bộ theo khả năng truy chứng

Nếu lineage edge trỏ tới file đã bị xóa, nó còn cho biết *tên file/ID từng được dùng*, nhưng không chứng minh được nội dung record nếu không có artifact/digest/proof hay bản lưu được phép. Nếu đã có nghĩa vụ xóa dữ liệu cá nhân, không được giữ một bản sao payload vô hạn “vì lineage”.

Nên quản lý:

- Thời gian giữ source immutable/CDC logs;
- Thời gian giữ lineage edges/manifest;
- Thời gian giữ published output revisions;
- Cơ chế legal hold/retention exemption khi hợp pháp và được phê duyệt;
- Chính sách purge, redaction hoặc pseudonymization nhất quán;
- Tuyên bố rõ **mức truy vết còn khả dụng** sau khi source/artifact hết hạn.

### 18.4. Lineage cũng phải có integrity và audit

Nếu người dùng có thể chỉnh trực tiếp `output_contributors.amount_cents` sau khi result đã publish, mọi báo cáo truy vết mất giá trị. Cần giới hạn mutation, ghi revision mới khi correction, kiểm soát access, backup và audit changes. Một số hệ dùng append-only storage, checksums/signatures hoặc WORM retention khi yêu cầu; lựa chọn phụ thuộc vào compliance, threat model và chi phí.

## 19. Chi phí lưu lineage và chiến lược giảm tải

Giả sử:

```text
N = 10.000.000 accepted events/day
W = số sliding windows mà một event tham gia
J = trung bình số matches của phép join
```

Số contribution edges có thể xấp xỉ:

```text
O(N × W × J)
```

Đây là **ước lượng độ lớn**, không phải công thức chính xác cho mọi pipeline. Nếu output là aggregate không cần exact edges, chi phí có thể nhỏ hơn; nếu nhiều revisions cùng lưu full contributor sets, chi phí còn tăng theo số revision.

### 19.1. Không giữ toàn bộ danh sách IDs trong heap

Một `Map<GroupKey,List<Contribution>>` thuận tiện cho demo nhưng không hợp khi một hot key có hàng triệu events. Hướng thiết kế:

1. Stream contributor edges sang storage append-only theo segment.
2. Giữ `Map<GroupKey,PartialStats>` nhỏ trong RAM khi có thể.
3. Ghi commit/checksum của từng segment và accepted-attempt ID.
4. Fan-in bằng manifest references, không đọc tất cả payload một lúc.
5. Dùng bounded queue/byte budget, backpressure và spill khi cần.
6. Tạo index forward/backward có partitioning theo query pattern.
7. Compaction/consolidation lineage changelogs theo retention/window policy.

### 19.2. Sampling và approximate lineage phải được ghi nhãn

Một pipeline quan sát có thể lưu 1% lineage để điều tra đường đi điển hình. Nếu thế, query “E-03 có đóng góp hay không?” trả về **UNKNOWN khi không thấy edge**, không thể trả **NO**. Không áp một tập sampled edges để chứng minh `COUNT/SUM` chính xác hoặc để loại bỏ giao dịch.

### 19.3. Không đánh đổi tính đúng để tiết kiệm

Một số lựa chọn rủi ro:

- Dùng Bloom filter false-positive làm nguồn duy nhất để skip event tài chính;
- Cắt ngắn dedup TTL trước khả năng replay;
- Dọn window lineage trước allowed lateness;
- Ghi lineage edge best-effort nhưng báo coverage 100%;
- Chỉ giữ active snapshot mà xóa bản cũ khi consumer vẫn pin revision;
- Chuyển exact lineage thành sampled mà không đổi metadata.

Nếu ngân sách không đủ, cần **giảm scope exact lineage theo hợp đồng** hoặc đưa ra hệ tái dựng từ immutable sources. Không khẳng định năng lực truy vết cao hơn bằng chứng thực tế.

## 20. Logging, metrics và tracing cho chính hệ lineage

Lineage là **dữ liệu chứng cứ**; nhưng hệ thu lineage cũng cần quan sát vận hành:

| Metric/log | Mục đích | Không thể thay thế |
|---|---|---|
| `lineage_edges_written_total` | Xu hướng số edge được thử/ghi theo định nghĩa | Chính xác edge nào đã commit |
| `lineage_artifact_bytes` | Chi phí storage/output | Contributor identity |
| `lineage_commit_failures_total` | Sự cố ghi lineage | Bằng chứng result đúng |
| `lineage_coverage_ratio` | Theo dõi coverage theo scope | Chứng minh thiếu event không tới nguồn |
| `lineage_lookup_latency_seconds` | Tốc độ backward/forward query | Nội dung lineage |
| `source_ref_unresolved_total` | Phát hiện ref hết hạn/sai phiên bản | Tự khôi phục payload nguồn |
| `lineage_gc_backlog` | Dữ liệu cũ chưa dọn | Tính đúng của revision đang active |
| `runId,unitId,attemptId` trong logs | Điều tra lỗi/retry | Accepted-commit marker |
| `traceId` qua stage | Theo dõi hiệu năng | Provenance chính xác |

Một exporter metrics lỗi không được làm business result đổi; nhưng nếu **lineage bắt buộc cho commit** mà lineage sink lỗi, policy có thể phải **BLOCK** kết quả FINAL. Đó là quyết định theo ranh giới consistency của nghiệp vụ, không phải vì metrics exporter gặp lỗi.

### 20.1. Metric label cardinality

Những nhãn `stage=normalize|join|aggregate`, `outcome=success|fail`, `reason=...` có cardinality tương đối kiểm soát được. Không dùng `eventId`, raw `sourcePosition` hoặc customer ID làm label của mọi metric; hãy đưa identity chi tiết vào durable lineage/audit store có quyền truy cập.

### 20.2. Phân biệt lỗi ghi edge và lỗi transform

Một event đã normalize đúng nhưng ghi lineage store bị 503: không có lý do biến event thành “invalid business data”. Đây là **lỗi hạ tầng**. Nếu lineage bắt buộc, giữ source progress chưa commit hoặc chuyển vào retry/outbox; không quarantine record như thể tiền tệ sai.

## 21. Kiểm thử lineage bằng bất biến, truy vấn ngược và fault injection

Một thiết kế lineage đáng tin cần kiểm tra **đồ thị + dữ liệu + commit** cùng nhau. Chỉ kiểm tra rằng `COUNT(edges) > 0` không đủ: edges có thể tới nhầm version hoặc từ task chưa được chấp nhận.

### 21.1. Tạo một ground truth nhỏ nhưng có đủ trường hợp

Bắt đầu với ví dụ:

```text
Source S42:
  E-01 P0:10 +1200 SKU P1
  E-02 P0:11 +500  SKU B1
  E-03 P1:20 +300  SKU P1
  E-04 P1:21 +2500 SKU L1
  E-05 P2:30 -100  SKU P1
  E-06 P2:31 +200  SKU B1
  E-03 P1:22 +300  SKU P1 (redelivery)

Catalog C7:
  P1 -> PHONE, B1 -> BOOK, L1 -> LAPTOP
```

Sau đó khẳng định:

- E-03 có **một** contributor edge hiệu lực và một occurrence bị dedup.
- PHONE có đúng {E-01,E-03,E-05} với tổng 1400.
- BOOK có {E-02,E-06} với tổng 700.
- LAPTOP có {E-04} với tổng 2500.
- Output chỉ phụ thuộc **catalog C7**, không trộn C8.
- Tất cả edge trỏ tới snapshot S42 và SourceRefs có thể giải quyết.
- Source input list không bị mutate.
- Nếu thêm E-07 hợp lệ thì phải phát sinh contribution mới/revision theo contract.

### 21.2. Test truy vết hai chiều

**Backward query:**

```text
OUTPUT USD/PHONE/run-42/revision-1
  -> E-01 / S42/P0:10 / C7/P1
  -> E-03 / S42/P1:20 / C7/P1
  -> E-05 / S42/P2:30 / C7/P1
```

**Forward query:**

```text
SOURCE E-03/S42/P1:20
  -> output USD/PHONE/run-42/revision-1
```

Nếu thêm một cửa sổ trượt hoặc báo cáo monthly, một source event có thể truy ra **nhiều outputs**; test phải cho phép fan-out đó khi hợp đồng đúng.

### 21.3. Test tính bất biến và uniqueness

Tạo hai occurrence cùng eventId/canonical payload nhưng khác offset. Kỳ vọng **một accepted contribution** và một `DEDUP_SKIPPED` audit. Tạo hai occurrence cùng ID nhưng amount khác: phải **STOP/conflict** hoặc xử lý theo revision model đã định, không im lặng lấy bản đầu.

Kiểm tra unique constraint hoặc ledger `(projectionId,eventId)` có tác dụng qua restart; một `HashMap` RAM của demo không đủ để chứng minh exactly-once ở production.

### 21.4. Test source/checkpoint/commit boundaries

| Điểm gây lỗi | Lineage/result kỳ vọng |
|---|---|
| Crash trước khi đọc nguồn | Không có accepted contribution mới |
| Crash sau normalize, trước dedup | Retry có thể chạy lại; chỉ một effect sau commit |
| Duplicate source delivery | Physical audit có thể tăng, business contribution không nhân |
| Reference lookup thiếu | STOP/QUARANTINE theo policy; không tự tạo group UNKNOWN |
| Schema drift | Không gắn source vào output với rule sai |
| Join fanout bất thường | Chặn hoặc ghi đúng số match theo contract |
| Task đã ghi result nhưng lineage chưa ghi | Không FINAL nếu lineage là gate bắt buộc |
| Lineage đã ghi nhưng result rollback | Edges chưa committed không xuất hiện như active lineage |
| Task commit rồi mất ACK | Replay nhận ra accepted attempt/ledger, không thêm effect |
| Two speculative attempts | Chỉ một pair result+lineage được chọn |
| Mapper dùng catalog C7, reducer nhận C8 | Reject version mismatch |
| Watermark final sớm | Có cơ chế phát hiện/đánh dấu scope và correction policy |
| Correction sau FINAL | New revision/supersedes edge, không sửa lịch sử âm thầm |
| Publication pointer commit rồi notification mất | Active version vẫn đúng, notification có thể retry idempotent |
| Source object bị overwrite | Digest/version check phát hiện; không tái dựng từ bytes khác |
| Source hết retention | Nêu rõ unresolved lineage hoặc dùng retained proof đúng quyền |
| Một worker mất metrics exporter | Output/lineage đã commit không tự thay đổi |
| Quarantine sink lỗi | Không ACK record như xử lý xong |
| User chỉ có quyền xem aggregate | Không trả raw source IDs trái quyền |

### 21.5. Test theo property thay vì chỉ theo ví dụ

Một số property nên được sinh dữ liệu ngẫu nhiên có kiểm soát:

1. **Permutation invariance:** nếu phép tổng hợp không phụ thuộc thứ tự, đảo input không làm đổi `SUM/COUNT` hoặc *tập contributor IDs* (có thể thứ tự hiển thị khác).
2. **Duplicate invariance:** thêm bản giao lại đúng payload/ID không làm đổi business output.
3. **Partition invariance:** chia cùng tập input thành nhiều work units rồi merge accepted results đúng protocol sẽ cho cùng output.
4. **Reference consistency:** thay catalog snapshot chỉ tạo output khác khi có một run/revision mới; không âm thầm đổi accepted run.
5. **Window membership:** event được gắn đúng mỗi window mà policy định nghĩa.
6. **Exact lineage reconciliation:** tổng contributions bằng aggregate trong scope mà mô hình mỗi event một effect cho phép.
7. **Forward-backward reciprocity:** edge `A→B` tìm được từ cả truy vấn upstream của B lẫn downstream của A.
8. **Commit visibility:** staging/unaccepted attempt edges không xuất hiện trong active lineage queries.

Nếu gặp overflow `long`, property so với baseline cần xử lý exception hoặc dùng `BigInteger` làm oracle; không coi wrap-around âm là result đúng.

## 22. Một quy trình triển khai lineage có thể vận hành

**Bước 1 — Chốt câu hỏi lineage.** Hệ chỉ cần “dataset nào ảnh hưởng dashboard?” hay phải chứng minh từng sale event tạo một output row? Chọn dataset/column/record/cell scope từ mục tiêu sử dụng và retention thực tế.

**Bước 2 — Định nghĩa identity.** Chọn nguồn và version immutable, source position, eventId, group/window key, runId/logicVersion/referenceVersion, attemptId và output revision. Làm rõ event ID có unique theo tenant/source hay toàn cục.

**Bước 3 — Gắn metadata ở ingestion.** Lưu source envelope trước khi normalize. Đối với lỗi parse không có event ID, dùng source physical identity để quarantine và tra lại.

**Bước 4 — Chỉ định semantics cho từng transform.** Với `filter`, ghi decision; với `dedup`, phân biệt accepted và skipped; với join, ghi match identity/reference version; với aggregate, ghi contributor hoặc reconstruction pointer.

**Bước 5 — Chọn storage.** Exact edges, compressed index, manifest, external store hoặc on-demand replay. Tính capacity theo số contributors × window memberships × join fanout, cùng index và retention.

**Bước 6 — Gắn lineage với giao thức commit.** Result và lineage phải cùng accepted work unit/snapshot. Nếu khác hệ lưu trữ, dùng giao thức outbox/manifest/commit marker có thể khôi phục thay vì hai thao tác best-effort độc lập.

**Bước 7 — Xây backward/forward queries.** Truy result → source và source → affected outputs; kiểm tra pagination, phân quyền, query latency và khả năng resolution của source refs.

**Bước 8 — Xây quality gate.** Kiểm tra expected units, completeness, schema/version consistency, cardinality, COUNT/SUM reconciliation, source digest và lineageCoverage.

**Bước 9 — Fault injection và backfill.** Test retry, crash sau commit trước ACK, reference drift, late events, duplicate ID conflict và concurrent publication; đảm bảo revision cũ vẫn truy ra khi policy yêu cầu.

**Bước 10 — Quan sát và vận hành.** Metrics về lineage write/lookup latency, coverage, storage bytes, unresolved refs, fail/retry, GC backlog và chi phí theo group; làm rõ trách nhiệm chủ sở hữu dữ liệu/chính sách retention.

### 22.1. Đặt ranh giới trách nhiệm

| Thành phần | Trách nhiệm |
|---|---|
| Source connector | Gắn source ref/version/offset ổn định, không tự đoán lại |
| Parser/validator | Biến đổi theo schema/rule version, ghi decision lỗi |
| Dedup stage | Xác định logical identity, reason và accepted state |
| Join stage | Liên kết đúng source fact với reference version và match identity |
| Aggregator | Giữ contribution semantics và tạo SUM/COUNT đúng |
| Lineage writer | Lưu edges/manifests bền vững, có index/coverage |
| Coordinator/commit layer | Chọn accepted attempts, quản lý atomic visibility |
| Publisher | Chỉ công bố result/lineage cùng revision đã VALIDATED |
| Data quality service | Đối soát completeness, uniqueness, schema và totals |
| Governance/security | Phân quyền, retention, audit truy vấn, bảo vệ PII |

### 22.2. Ba câu hỏi buộc phải trả lời trước khi nói “có lineage”

1. **Lineage ở mức nào?** Dataset/field/record/cell, exact/sampled/on-demand?
2. **Lineage thuộc phiên bản nào?** Source snapshots, code/config versions, output revision và accepted attempts?
3. **Lineage đã commit và còn truy được không?** Gắn với active publication, retention, quyền và nguồn có thể resolve?

Nếu thiếu một trong ba, nên công bố mức độ sẵn có của lineage một cách rõ ràng thay vì tuyên bố mọi kết quả đều truy vết được tới từng record.

## 23. Những sai lầm thường gặp

1. **Đồng nhất data lineage với log/debug trace.** Log có thể mất hoặc lặp; trace thường dùng để đo hành trình thực thi, không giữ exact contributors.
2. **Chỉ lưu tên dataset rồi tuyên bố truy vết từng record.** Dataset-level không xác định event nào thực sự qua filter/join.
3. **Không chốt source snapshot.** Một file/DB table thay đổi sẽ khiến replay không tái lập.
4. **Chỉ giữ `readAt` mà bỏ object version/offset.** Timestamp không đủ chứng minh nội dung nguồn.
5. **Nhầm logical event ID với physical offset.** Redelivery cùng event ID có nhiều physical occurrences.
6. **Cho cả hai occurrences của event gửi lại vào contributor list.** SUM/COUNT bị nhân đôi.
7. **Dùng `orderId` để dedup mọi event.** Có thể bỏ correction hợp lệ mang event ID mới.
8. **Cùng ID nhưng payload khác bị im lặng bỏ qua.** Che data corruption.
9. **Bỏ SourceRef sau `normalize` rồi cố suy ngược từ aggregate.** Dữ liệu nguồn có thể không còn truy ra.
10. **Chỉ ghi lineage trong `peek`.** Callback không bảo đảm được gọi đủ hoặc commit bền vững.
11. **Ghi lineage nhưng không gắn output revision.** Không biết edge thuộc staging hay published version nào.
12. **Lưu result và lineage từ hai attempts khác nhau.** Có thể không cùng source/logic/reference.
13. **Coi completed task là committed output.** Task có thể xong nhưng sink lỗi.
14. **Giữ cả speculative attempts khi merge.** Nhân partial SUM và edge count.
15. **Join một-nhiều nhưng dùng `eventId` làm khóa contributor duy nhất.** Mất match hợp lệ hoặc đếm sai.
16. **Lấy key danh mục từ catalog hiện tại thay catalog lúc tính.** Lineage quá khứ bị sai khi reference đổi.
17. **Không lưu match identity/temporal join condition.** Không tái lập được fanout hoặc as-of join.
18. **Cộng nhiều currency do GroupKey không có currency.** Số học đúng cú pháp nhưng sai nghiệp vụ.
19. **Gộp mọi window revisions như dữ liệu mới.** Full-value updates bị nhân.
20. **Dọn state quá sớm để giảm RAM.** Late event/replay còn hợp lệ có thể mất provenance.
21. **Nhầm số physical rows với business contributors.** Filter/dedup/quarantine và join làm cardinality khác.
22. **Tin lineage coverage 100% trong những partition đã thấy chứng minh đủ toàn bộ nguồn.** Còn missing partitions.
23. **Dùng sampled edges để chứng minh exact sum.** Không có toàn bộ evidence.
24. **Dùng hash của IDs như một danh sách IDs có thể truy xuất.** Hash không thể đảo về members.
25. **Coi edge “dependsOn” là bằng chứng thay input chắc chắn đổi output.** Phụ thuộc không luôn đồng nghĩa nhạy cảm phản thực tế.
26. **Không có forward index.** Truy xuôi từ lỗi nguồn sang output có thể cực tốn kém.
27. **Đặt toàn bộ contributor list vào một row/heap object lớn vô hạn.** OOM hoặc query không quản lý nổi.
28. **Không quản lý storage retention.** Lineage trỏ nguồn đã mất, không còn tái dựng được.
29. **Giữ PII/raw payload vô hạn trong lineage.** Nguy cơ pháp lý/quyền riêng tư.
30. **Dùng eventId hoặc customerId làm metric label.** Bùng cardinality và rò rỉ dữ liệu.
31. **Cho business reader đọc source refs nhạy cảm.** Thiếu authorization ở lineage query.
32. **Cho phép sửa contributor edge sau khi FINAL đã publish.** Mất bằng chứng lịch sử.
33. **Coi `Map.copyOf` là deep copy.** Nested mutable objects vẫn có thể bị thay.
34. **Chỉ đo throughput mà không kiểm tra COUNT/SUM và lineage edges.** Pipeline có thể nhanh nhưng sai.
35. **Không thử lỗi sau commit trước ACK.** Replay có thể nhân cả result và provenance.
36. **Không ghi logicVersion/normalization rule.** Replay cùng source tạo số khác mà không giải thích.
37. **Tin watermark=FINAL luôn nghĩa không có late data.** Còn phụ thuộc policy và source completeness.
38. **Dùng exact lineage bắt buộc cho mọi telemetry không xét chi phí.** Có thể làm nghẽn pipeline thay vì lựa chọn scope hợp lý.

## 24. Bài tập vận dụng

**Bài 1 — Phân loại mức lineage.** Cho báo cáo `daily-sales` lấy từ `sales-events` và `product-catalog`. Viết một dataset-level lineage, một column-level lineage cho `totalCents` và một record-level lineage cho `USD/PHONE`.

**Bài 2 — Backward query.** Từ `USD/PHONE=1400` ở ví dụ, liệt kê ba accepted events, source positions và catalog snapshot. Vì sao bản E-03 ở P1:22 không được tính thêm?

**Bài 3 — Forward query.** Nếu E-03 phát hiện sai amount, những group/revision nào cần kiểm tra? Mở rộng giả định E-03 cũng thuộc một sliding window khác.

**Bài 4 — Physical vs logical identity.** E-03 có hai physical occurrences. Thiết kế `SourceRef` và `eventId` để vừa audit đầy đủ vừa dedup chính xác.

**Bài 5 — Payload conflict.** Thay bản E-03 gửi lại thành +301 cent nhưng cùng `eventId`. Vì sao không được tự chọn bản đầu/cuối? Đề xuất correction model hợp lệ.

**Bài 6 — Normalize.** Một input có `category=" Phone "`, reference có `category="PHONE"`. Làm sao gắn normalization version để replay tạo cùng key?

**Bài 7 — Column lineage.** Trường `totalVnd` được tính từ `amountUsd` × tỷ giá. Hãy ghi đủ dependency fields, FX snapshot/version, rounding mode và effective time.

**Bài 8 — Filter decision.** Một heartbeat bị skip, một sale thiếu amount bị quarantine. Phân biệt lineage và audit cho hai record; có được cho cả hai là giao dịch 0 đồng không?

**Bài 9 — Join một-nhiều.** Một sale match hai payment records. Thiết kế contribution identity `(saleId,paymentId)` và giải thích vì sao `eventId` đơn lẻ không đủ.

**Bài 10 — Reference drift.** Một worker dùng catalog C7, worker khác dùng C8. Những quality gates nào cần chặn FINAL và metadata nào giúp phát hiện?

**Bài 11 — SQL backward.** Viết truy vấn lấy `event_id`, `sale_partition`, `sale_position` và `catalog_snapshot` từ `output_contributors` theo `run_id/revision/currency/category`.

**Bài 12 — SQL forward.** Viết truy vấn tìm mọi output revisions phụ thuộc event E-03. Khi ID chỉ unique trong tenant, cần thay đổi khóa/query ra sao?

**Bài 13 — Reconciliation.** Với sáu accepted events, tính số contributor edges, `COUNT/SUM` từng nhóm và tổng. Nêu những điều kiện làm `SUM(groupCount)==uniqueEventCount` không còn đúng.

**Bài 14 — Code Java.** Chạy `RecordLineageDemo` trên Java 17. Xác minh `physicalOccurrences=7`, `uniqueBusinessEvents=6`, `dedupSkipped=1` và `totalCents=4600`.

**Bài 15 — Source integrity.** Trong demo, sửa `SourceRef` của E-03 thành snapshot S41. Hệ nên phản ứng thế nào? Vì sao chỉ so event ID chưa đủ?

**Bài 16 — Missing reference.** Xóa SKU P1 khỏi catalog và chạy demo. Vì sao không nên tự gắn category UNKNOWN rồi công bố FINAL nếu hợp đồng đòi join đầy đủ?

**Bài 17 — Correction.** E-05=-100 là delta correction. Viết một mô hình thay thế `oldEffect/newEffect` và cách nối revision mới với revision cũ.

**Bài 18 — Batch retry.** F01 attempt A và B đều ghi partial result + lineage. Thiết kế accepted-attempt manifest, checksum và fencing sao cho chỉ một effect được merge.

**Bài 19 — Lineage granularity.** Hệ chỉ lưu file hashes và source ranges. Có thể khẳng định record E-03 đã đóng góp `USD/PHONE` không? Nếu không, cần gì thêm?

**Bài 20 — Exact vs sampled.** Từ 10 triệu events, chỉ ghi 1% edges. Nếu một event không có edge, có thể kết luận “không đóng góp” không? Gắn metadata coverage nào?

**Bài 21 — Bitmap.** Khi record IDs là số nguyên dày đặc từ 0 tới 1 triệu, so chi phí lưu `HashSet<Long>` với bitmap; vì sao bitmap không tự áp được cho UUID ngẫu nhiên?

**Bài 22 — Sliding windows.** Một event thuộc ba cửa sổ. Khi truy contributor count toàn bộ cửa sổ, vì sao event xuất hiện ba lần có thể hợp lệ? Làm sao tính unique toàn bộ khoảng?

**Bài 23 — Watermark.** Một partition bị đánh idle sai, watermark cho FINAL nhưng event hợp lệ chưa đến. Vì sao exact lineage của những event đã xử lý không chứng minh completeness?

**Bài 24 — Incremental lineage.** Revision 1 có {E1,E2}, revision 2 thêm E3, revision 3 rút E2. Thiết kế changelog và cách tái dựng tập contributor của revision 3.

**Bài 25 — Impact of catalog change.** Catalog C7/P1 bị sửa category từ PHONE sang ACCESSORY. Dùng forward lineage tìm các result cần rebuild; khi chỉ có dataset-level lineage phải làm gì?

**Bài 26 — Column dependency.** `COUNT(DISTINCT customerId)` phụ thuộc trường nào? Vì sao chỉ lưu `SUM(amount)` không đủ cho distinct hoặc median?

**Bài 27 — Storage planning.** Có 10 triệu event/ngày, mỗi event tham gia 4 sliding windows và 2 join matches trung bình. Ước lượng số contribution edges trong mô hình mỗi match mỗi window và đề xuất phân đoạn storage.

**Bài 28 — Security.** Một lineage edge chứa `customerId` và path file giao dịch. Phân biệt quyền truy cập của business viewer, engineer và auditor; đề xuất pseudonymization và audit query.

**Bài 29 — Retention.** Result giữ 7 năm, raw source giữ 90 ngày, exact lineage edge giữ 1 năm. Sau 18 tháng, hệ có thể chứng minh được gì? Cần thay đổi policy nếu audit yêu cầu replay chi tiết sau 5 năm?

**Bài 30 — Fault injection.** Tạo lỗi sau result commit nhưng trước lineage commit, rồi lỗi sau cả hai commit trước ACK. Thiết kế recovery để không tạo output không có lineage bắt buộc hoặc nhân contributor edges.

**Bài 31 — Concurrent publication.** Hai run cùng muốn chuyển active pointer. Vì sao cần compare-and-swap/fencing? Snapshot và lineage phải có identity chung thế nào?

**Bài 32 — Thực hành tổng hợp.** Thiết kế pipeline nguồn order + payment + product reference, tính doanh thu mỗi ngày/currency/category; liệt kê required lineage edges, quality gates, retry semantics, window revision, báo cáo impact và bài test đối soát.

### Gợi ý bài 2

```text
USD/PHONE=1400
  E-01 sales-events/S42/P0:10 +1200, catalog/C7/P1
  E-03 sales-events/S42/P1:20 +300,  catalog/C7/P1
  E-05 sales-events/S42/P2:30 -100,  catalog/C7/P1

P1:22 là occurrence được giao lại của E-03,
không tạo contribution thứ hai.
```

### Gợi ý bài 24

```text
Revision 1 = {E1,E2}
Revision 2 = Revision 1 ∪ {E3} = {E1,E2,E3}
Revision 3 = Revision 2 \ {E2} = {E1,E3}
```

Đây là phép cập nhật tập contributor. Với các giá trị SUM/COUNT tương ứng, cần cập nhật effect/retraction theo amount của E2, không chỉ sửa danh sách ID mà để nguyên tổng cũ.

### Gợi ý bài 27

```text
10.000.000 events/day × 4 windows × 2 matches
  = 80.000.000 potential contribution edges/day
```

Đây chỉ là estimate theo giả định mọi event tạo đúng hai match trong bốn windows và mỗi match cần một edge. Storage thực phụ thuộc filtering, dedup, compression, revision, index, record size và retention.

## 25. Ghi nhớ

**Data lineage trả lời “đầu vào nào và quy tắc nào tạo nên từng kết quả?”**, còn audit/log/trace/metrics trả lời những câu hỏi bổ trợ về quyết định, lượt thực thi hoặc vận hành. Truy vết hiệu quả phải xác định rõ **mức chi tiết** (dataset, field, record, cell), **mức chứng cứ** (exact, manifest, sampled hoặc on-demand) và **phiên bản** (source snapshot, logic/config/reference version, work-unit accepted attempt, output revision).

Trong **DATA_PROCESSING**, hãy giữ `SourceRef`/event identity qua normalize, filter, dedup, join và aggregation; lưu riêng những occurrence bị loại/quarantine, và gắn từng accepted contribution với kết quả theo khóa group/window. Với `SUM/COUNT`, đối soát contributors với output trong **phạm vi có giả định đúng**; với join fan-out, distinct, correction hoặc sliding window, dùng match/contribution identity và revision semantics phù hợp. **Không** tính replay hai lần, trộn reference versions, xem sampled edges như exact, hoặc dùng log/`peek` làm bằng chứng commit.

Với batch, bảo đảm result và lineage của **cùng một accepted work-unit attempt**. Với streaming, gắn event-time/window/watermark/late policy và lưu cách diễn giải các revision. Với phân tán, cần manifest, fencing, source scope, checkpoint và atomic publication. Cuối cùng, kiểm soát RAM/storage, thời gian lưu, khả năng resolve source và quyền riêng tư. **Một kết quả đáng tin cậy không chỉ có giá trị đúng, mà còn có thể truy ngược tới những dữ liệu và phép biến đổi đã thực sự được chấp nhận để tạo ra phiên bản kết quả đang được công bố.**
