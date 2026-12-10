# Ước lượng phạm vi dữ liệu và báo cáo cần sửa

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xây dựng **affected-scope inventory** cho một sự cố chất lượng dữ liệu, phân biệt **bản ghi, khóa thực thể, kỳ dữ liệu, phiên xử lý, phiên báo cáo, bản sao phân phối và người nhận**.
2. Xác định **ranh giới thời gian và phiên bản** của sự cố bằng last-known-good, first-known-bad, deployment window, source manifests, lineage và evidence chưa được thu thập.
3. Phân loại **confirmed affected**, **verified unaffected**, **potential/needs audit** và **unknown outside observed inventory**, không nhầm chưa kiểm với đã đúng hoặc đã sai.
4. Định lượng độc lập **số record keys cần sửa, extra rows, numeric delta theo đơn vị, số batch/run, số report artifacts có nội dung sai, số bản đã phân phối và mức phơi nhiễm downstream**.
5. Tránh **cộng trùng cùng lỗi** khi một batch sai được đưa vào báo cáo ngày, tuần, dashboard, feature và export.
6. Dùng **PostgreSQL** dựng các manifest nguồn/run/báo cáo, so nguồn với bản công bố theo khóa, đo chênh lệch và đối soát danh mục báo cáo theo từng input run/version.
7. Dùng **Java 17+** tái hiện phép kiểm phạm vi bản ghi và phân loại báo cáo, giữ thông tin unassessed và không gọi tập phụ thuộc là tập đã phát hành.
8. Ước lượng có điều kiện khi **không có đủ artifacts**, với mẫu số, mức độ hoàn tất kiểm toán, bounds và hạn chế ngoại suy được nêu minh bạch.
9. Lập **correction manifest**, bảng ưu tiên, kế hoạch regenerate/retract/resend/recompute và chứng cứ xác minh downstream recovery.
10. Áp dụng các quy tắc trên vào sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của module **DATA_QUALITY**, trong SQL/Java, data profiling, giám sát pipeline và xử lý dữ liệu lỗi.

**Vị trí trong chương:** “Điều tra nguyên nhân” không kết thúc ở việc xác nhận một rule FAIL. Sau khi phát hiện sai lệch và khoanh vùng cơ chế khả dĩ, đội dữ liệu phải trả lời câu hỏi thực tiễn: **Những bản ghi và báo cáo nào cần sửa, bản nào cần kiểm tiếp, đã phát hành cho ai, và làm thế nào chứng minh đã khôi phục đúng?** Bài tự chứa này tập trung vào **đo phạm vi và lập danh mục khắc phục**, không đồng nhất phạm vi lỗi kỹ thuật với tổn thất tiền mặt hay số người đã đưa ra quyết định sai.

> **Nguyên tắc:** Tập **“phụ thuộc vào dữ liệu lỗi”** không nhất thiết bằng tập **“đã có nội dung sai”**; tập **“báo cáo sai”** không nhất thiết bằng tập **“đã gửi”**; tập **“đã gửi”** không nhất thiết bằng tập **“đã đọc và sử dụng”**. Mọi con số phải có **grain, nguồn, as-of, phiên bản, đơn vị, evidence và trạng thái xác minh**.

## 1. Tình huống xuyên suốt: một lỗi nguồn lan vào nhiều báo cáo

Một data product `order_revenue_usd` phải công bố đúng **một dòng trên mỗi đơn hàng trong mỗi run**, với `amount_cents` là số nguyên **USD cents**. Nguồn đơn hàng có **bốn order IDs mỗi ngày**, một order có thể có nhiều shipments nhưng **không được nhân amount theo số shipments**.

Trong ví dụ giả lập, có ba kỳ đã xử lý:

| Source day (UTC) | Run | Transform build | Expected source orders | Published rows | Distinct published orders | Source USD cents | Published USD cents |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 07/12/2026 | `RUN-07` | `revenue-v1` | 4 | 4 | 4 | 100.000 | 100.000 |
| 08/12/2026 | `RUN-08` | `revenue-v2` | 4 | **5** | 4 | 100.000 | **120.000** |
| 09/12/2026 | `RUN-09` | `revenue-v2` | 4 | **5** | 4 | 100.000 | **130.000** |
| **Tổng 3 ngày** | | | **12** | **14** | **12** | **300.000** | **350.000** |

Các amounts gốc ở mỗi ngày là **10.000, 20.000, 30.000, 40.000 cents** (tổng **$1,000**). Một phép nối `orders LEFT JOIN shipments` không giữ đúng *order grain* trên hai ngày:

- **08/12:** order `O-20261208-02` có hai shipments; amount **$200** bị xuất hai lần ⇒ reported total cao hơn **$200**.
- **09/12:** order `O-20261209-03` có hai shipments; amount **$300** bị xuất hai lần ⇒ reported total cao hơn **$300**.
- **07/12:** build trước chỉ tạo một dòng/order và không có fan-out theo fixture.

Vậy trong phạm vi ba runs **đã kiểm**:

```text
Expected source order versions:              12
Distinct published order versions:           12
Published rows:                              14
Duplicate logical order keys:                 2
Extra published rows:                         2
Confirmed affected source order keys:         2
Confirmed affected processed batches:         2
Authoritative source amount:             $3,000.00
Published amount:                        $3,500.00
Unique reported metric overstatement:       $500.00
Relative reported overstatement:            16.67%
```

**Quan trọng:** $500 là **độ chênh lệch của tập published revenue trong ba runs**, không tự là **$500 thiệt hại thanh toán thực tế**. Nếu một báo cáo tuần và hai báo cáo ngày cùng chứa những amounts sai này, **không được cộng cả ba chênh lệch báo cáo rồi tuyên tăng gấp đôi thiệt hại nguồn**.

### 1.1. Từ nguồn lỗi đến catalog báo cáo

Giả định một catalog có **7 report artifacts** có quan hệ trực tiếp tới ba runs:

| ID | Loại/nguồn | Trạng thái phân phối | Kiểm nội dung | Kết luận hiện có |
| --- | --- | --- | --- | --- |
| `RPT-D07` | Doanh thu ngày 07, RUN-07 | SENT | AUDITED | **Đúng**, không cần sửa nội dung |
| `RPT-D08` | Doanh thu ngày 08, RUN-08 | SENT | AUDITED | **Sai $200**, cần correction/resend |
| `RPT-D09` | Doanh thu ngày 09, RUN-09 | DRAFT | AUDITED | **Sai $300**, sửa trước khi gửi |
| `RPT-WEEK` | Tổng hợp 07–09, cả ba runs | SENT | AUDITED | **Sai $500**, cần correction/resend |
| `RPT-COUNT08` | Distinct orders ngày 08 | SENT | AUDITED | **Đúng 4 orders** trong metric đã kiểm |
| `RPT-SALES08` | Bảng điều hành phụ thuộc RUN-08 | PUBLISHED | **UNASSESSED** | Có nguy cơ, **chưa xác nhận sai** |
| `RPT-FEATURE09` | Materialization phụ thuộc RUN-09 | MATERIALIZED | **UNASSESSED** | Có nguy cơ, **chưa xác nhận sai** |

**Tổng catalog có 7 artifacts**, nhưng phân loại đúng là:

<text color="secondary" size="xs">Các con số chỉ thuộc inventory đã khai báo trong bài, không khẳng định đã khám phá mọi bản sao/export bên ngoài catalog.</text>

- **3 confirmed incorrect artifacts:** `RPT-D08`, `RPT-D09`, `RPT-WEEK`.
- **2 verified correct for audited metrics:** `RPT-D07`, `RPT-COUNT08`.
- **2 unassessed/potential artifacts:** `RPT-SALES08`, `RPT-FEATURE09`.
- Trong **3 confirmed incorrect**, **2 SENT** cần xử lý bản đã phân phối, **1 DRAFT** cần regenerate/review trước khi gửi.

Hai artifacts unassessed **không được tự phân loại là sai**, cũng không được gọi là an toàn chỉ vì chưa có findings. Với catalog giả định **đầy đủ và đúng scope**, số báo cáo có nội dung cần sửa nằm trong khoảng **ít nhất 3, tối đa 5** trước khi audit hai artifacts còn lại. Nếu catalog còn thiếu exports/copies thì **không được lấy 5 làm cận trên cho toàn hệ thống**.

### 1.2. Phân phối chưa phải đọc và sử dụng

Hai báo cáo có nội dung sai ở trạng thái SENT được gửi:

```text
RPT-D08  -> FINANCE, SALES
RPT-WEEK -> FINANCE, EXECUTIVE

Transport retry:
RPT-WEEK -> FINANCE (same artifact/version resent)
```

Vì vậy:

```text
Raw successful delivery attempts:       5
Distinct report-recipient pairs:         4
Distinct recipient identities:           3
Distinct incorrect artifacts SENT:       2
Human readers / decisions made:          UNKNOWN
```

Transport trả `SUCCEEDED` chỉ là **bằng chứng bản sao đã được giao/endpoint chấp nhận** trong giả định fixture, **chưa chứng minh người nhận mở, đọc hay ra quyết định**. Nếu một recipient nhận lại cùng artifact, không biến nó thành **hai báo cáo sai khác nhau**.

### 1.3. Ba câu hỏi cần trả lời tách riêng

1. **Dữ liệu nào cần sửa?** Hai order keys trực tiếp bị nhân, 2 extra published rows, 2 bad runs cần tạo output đúng theo source/version.
2. **Báo cáo nào cần sửa?** Ba artifacts confirmed incorrect; hai artifacts khác cần audit trước khi quyết định; hai đúng trong metrics đã kiểm thì không sửa chỉ vì lineage phụ thuộc.
3. **Bản phát hành nào cần thông báo/thu hồi/thay thế?** Hai artifacts đã gửi với **4 distinct report-recipient pairs**, một report draft chưa gửi; các bản PUBLISHED/MATERIALIZED chưa audit cần rà soát phạm vi consumers.

## 2. Các trục phạm vi phải giữ độc lập

| Trục | Grain | Cách đo và lỗi thường gặp |
| --- | --- | --- |
| **Source record** | `(batch_id,order_id,version)` | Expected source identities, không đếm giao nhận lặp |
| **Published row** | `(run_id,emission_id)` | Có thể nhiều rows cho một source key |
| **Logical published entity** | `(run_id,order_id,source_version)` | GROUP BY và multiplicity |
| **Confirmed affected entity** | Distinct source key trong scope bị vi phạm | Không đếm số findings thay số entities |
| **Finding** | `(rule_id,entity_key,scope,run)` | Một entity vi phạm nhiều rules |
| **Batch/run** | `(batch_id,run_id,build)` | Một batch có thể được replay nhiều lần |
| **Data product** | Product ID + published version | Một nguồn lỗi có thể nuôi nhiều products |
| **Report artifact** | `(artifact_id,artifact_version)` | Không nhầm report family và mỗi bản version |
| **Report input lineage** | `(artifact_version,input_run_id)` | Một report tổng hợp nhiều runs |
| **Delivery attempt** | `(delivery_id,artifact_version,recipient)` | Retry có thể nhân attempts |
| **Distinct delivery obligation** | `(artifact_version,recipient)` | Đếm một lần cho một bản cần thay thế đến một người nhận |
| **Consumer service** | `(consumer_id)` | Không bằng end-user |
| **Human/business decision** | Decision/output transaction có evidence | Không suy chỉ từ access |
| **Financial impact** | Ledger/payment/contract basis | Không tự suy từ reported metric delta |

### 2.1. Không biến mọi con số thành “số bản ghi lỗi”

Trong cùng một incident:

```text
2 affected orders
2 extra published rows
2 affected batches
3 confirmed incorrect report artifacts
4 distinct report-recipient obligations
5 delivery attempts
```

Các đại lượng trên **không cộng được với nhau** vì đơn vị và grain khác nhau. Một báo cáo đúng có thể vẫn **phụ thuộc** vào run sai nếu nó dùng metric bất biến trước lỗi (ví dụ `COUNT(DISTINCT order_id)` vẫn đúng 4).

### 2.2. Cùng một report family có thể có nhiều phiên bản

`RPT-D08@v1` là bản nội dung sai đã gửi. Sau khi sửa, tạo `RPT-D08@v2` với `supersedes=RPT-D08@v1`, kiểm số mới và phân phối đến các recipients cần thiết. **Không overwrite v1 rồi mất bằng chứng từng phát hành sai**. Một báo cáo weekly có thể phải regenerate dù constituent daily reports đã được sửa nếu weekly được **materialized**, không tự cập nhật.

### 2.3. Cùng một lỗi có nhiều downstream manifestations

Một bản ghi O-20261208-02 bị nhân chỉ xuất hiện một lần trong **tập source keys trực tiếp sai**, nhưng có thể ảnh hưởng:

- bảng revenue theo order RUN-08;
- báo cáo ngày RPT-D08;
- báo cáo tuần RPT-WEEK;
- dashboard/feature materializations không có bản sao truy xuất trực tiếp;
- file export hoặc email đã gửi.

Không vì có 5 đường lan truyền mà kết luận có **5 orders nguồn bị sai**.

## 3. Bốn trạng thái của inventory khắc phục

Mỗi data scope/report artifact nên mang **trạng thái evidence**, không chỉ một cờ boolean `affected`.

| Trạng thái | Điều kiện | Action đúng |
| --- | --- | --- |
| `CONFIRMED_INCORRECT` | Có kiểm đúng source/contract và phát hiện mismatch trong scope/version | Lập correction theo loại artifact |
| `VERIFIED_CORRECT_FOR_AUDITED_METRICS` | Những metric bắt buộc đã kiểm khớp nguồn và evidence | Không sửa nội dung đó; giữ trạng thái scope-limited |
| `UNASSESSED_POTENTIALLY_EXPOSED` | Lineage tới bad run nhưng chưa xác minh output/semantics | Ưu tiên audit; containment tùy criticality |
| `UNKNOWN_NOT_IN_INVENTORY` | Không chứng minh catalog/exports đã đầy đủ | Discovery, không đưa vào cận trên |

**Trạng thái không tương đương “confirmed unaffected”:** Một artifact có `COUNT(DISTINCT orders)` đúng không chứng minh **mọi chart/page/metric khác của cùng workbook đều đúng**. Nếu audit chỉ đụng một metric, ghi `verified_metric_scope` rõ ràng.

### 3.1. Tách tình trạng nội dung khỏi tình trạng phát hành

```text
Content audit:
  CONFIRMED_INCORRECT | VERIFIED_CORRECT | UNASSESSED

Distribution:
  DRAFT | PUBLISHED | MATERIALIZED | SENT

Correction:
  NOT_PLANNED | NEEDS_REVIEW | QUEUED | REBUILT
  | VALIDATED | APPROVED | REISSUED | ACKNOWLEDGED
```

Một report **DRAFT** có thể sai chắc chắn nhưng không cần thu hồi bản đã gửi. Một report **SENT** có thể đúng và không cần thay thế. Một report `UNASSESSED+PUBLISHED` là **rủi ro phơi nhiễm chưa được định lượng**, cần điều tra trước khi tuyên an toàn.

### 3.2. Không dùng `UNKNOWN` như `0`

Số “reports not audited” là một metric độc lập. Nếu catalog có 7 artifacts và 5 đã kiểm, tỷ lệ audit completeness `5/7≈71,43%`; không được lấy denominator 5 rồi báo “100% audit completeness vì 5/5 assessed results đều có kết luận”.

### 3.3. Tăng mức chắc chắn khi có chứng cứ

```mermaid
flowchart LR
    A["Lineage exposure suspected"] --> B["Locate exact artifact version and input runs"]
    B --> C{"Artifact available and metric semantics known?"}
    C -->|"Không"| D["UNASSESSED / evidence gap"]
    C -->|"Có"| E["Recompute expected and compare actual"]
    E --> F{"Mismatch?"}
    F -->|"Có"| G["CONFIRMED_INCORRECT"]
    F -->|"Không"| H["VERIFIED_CORRECT for audited metrics"]
    G --> I["Plan correction by distribution state"]
    H --> J["Keep evidence and monitor"]
```

## 4. Phạm vi thời gian: confirmed window không đồng nghĩa toàn bộ window có nguy cơ

Một build mới `revenue-v2` được deploy trước run ngày 08. Các source days trong fixture:

```text
07/12: RUN-07 revenue-v1  -> verified good in audited metrics
08/12: RUN-08 revenue-v2  -> confirmed bad
09/12: RUN-09 revenue-v2  -> confirmed bad
10/12: next run planned  -> not yet published in fixture
```

Ta có thể nói **hai runs đã xác nhận bị sai trong ba runs được kiểm**, chứ không được nói “mỗi run dùng revenue-v2 đều sai ở mọi business segment” nếu chưa biết có order nhiều shipments hay không.

### 4.1. Các mốc cần lưu

```text
last_known_good_run_id
first_confirmed_bad_run_id
last_confirmed_bad_run_id
build_deployed_at and config effective_at
source business period and snapshot version
raw ingestion cutoff / evaluation_as_of
report generated_at / published_at / distributed_at
consumer access and retention cutoff
containment effective_at
corrected artifact approved_at / reissued_at
```

Đừng lấy thời điểm **phát hiện** làm thời điểm **bắt đầu sự cố**. Một report có thể đã gửi nhiều giờ/ngày trước khi monitor cảnh báo.

### 4.2. Quét run inventory thay vì suy từ folder

Để đánh giá toàn bộ phạm vi production cần **run registry có thẩm quyền**: mỗi run, source batch/version, deployed build/config, published artifact refs và trạng thái. Nếu run registry bị mất một khoảng thời gian hoặc các ad-hoc replays không được ghi, **không được tuyên đã quét đủ tất cả runs** chỉ vì SQL trên phần inventory hiện có trả 2 bad runs.

### 4.3. Đừng sửa future jobs như thể đã phát hành

Nếu run ngày 10 chưa thực hiện nhưng vẫn được lên lịch với build v2, đó là **risk requiring containment before execution**, **không phải published data cần sửa**. Một alert “planned run at risk” cần owner khác với “confirmed report sent containing wrong value”.

### 4.4. Một report tổng hợp có thể chứa cả run tốt và xấu

`RPT-WEEK` dùng RUN-07 (tốt), RUN-08 và RUN-09 (lỗi). Không gọi **cả ba ngày trong report đều sai**; cần đánh:

```text
RUN-07: 100000 expected / 100000 published -> 0 delta
RUN-08: 100000 expected / 120000 published -> +20000
RUN-09: 100000 expected / 130000 published -> +30000
Weekly: 300000 expected / 350000 published -> +50000
```

Đây là lý do báo cáo lineage phải giữ **tập input run IDs** và phép tính cụ thể, không chỉ một mốc `created_at`.

## 5. Quy tắc không đếm trùng khi một lỗi vào nhiều báo cáo

### 5.1. Hai loại chênh lệch không được cộng chung

Ta có:

```text
Daily 08 report:   +$200
Daily 09 report:   +$300
Weekly report:     +$500
Naive sum:        +$1,000  <-- WRONG as unique underlying effect

Underlying distinct order-level overstatement:
  +$200 + $300 = $500
```

**Tổng +$1,000** là tổng **các số chênh lệch xuất hiện trên ba artifacts**, nếu muốn đo “displayed discrepancy across report copies” cần ghi **đơn vị report-metric occurrences** và không gọi đó là **unique wrong revenue** hay **cash loss**.

### 5.2. Dùng tập source fact keys làm gốc của tác động

Một *impact graph* có:

```text
O-20261208-02/V1 -> RUN-08 -> RPT-D08
                          -> RPT-WEEK
                          -> RPT-SALES08 (UNASSESSED)

O-20261209-03/V1 -> RUN-09 -> RPT-D09
                          -> RPT-WEEK
                          -> RPT-FEATURE09 (UNASSESSED)
```

Nếu muốn tính **unique source amount overstatement**, group theo **(source fact key, run semantics)** và amount delta, không group theo report. Nếu muốn tính số **artifacts phải thay thế**, group theo **(report ID, version)**. Hai số cùng cần nhưng đo hai thứ khác nhau.

### 5.3. Bài toán entity set và báo cáo có giao nhau

Đặt:

\[
A_{\mathrm{daily08}}=\{\text{O-20261208-02}\},\quad
A_{\mathrm{daily09}}=\{\text{O-20261209-03}\}
\]

\[
A_{\mathrm{weekly}}=
A_{\mathrm{daily08}}\cup A_{\mathrm{daily09}}
\]

Khi đó:

\[
\left|A_{\mathrm{daily08}}\cup A_{\mathrm{daily09}}\cup
A_{\mathrm{weekly}}\right|=2,
\]

không phải \(1+1+2=4\) distinct affected orders. Với doanh thu tiền, mỗi fact amount phải được tính **một lần** theo source/run accounting scope trước khi tổng hợp.

### 5.4. Không chỉ dùng DISTINCT amount

Hai orders khác nhau có thể cùng amount $200; `SUM(DISTINCT amount_cents)` sẽ bỏ một order hợp lệ. Phải dedup **logical identity với version/grain** và kiểm **conflicting payloads**. `SELECT DISTINCT` trước khi audit có thể che retry, fan-out và sink side effects.

## 6. Sáu chiều chất lượng và cách scope ảnh hưởng correction

| Chiều | Ví dụ root violation | Đơn vị đo phạm vi | Cách sửa và lưu ý |
| --- | --- | --- | --- |
| **Đầy đủ** | Mất source day/partition | Expected IDs/files/periods | Backfill/replay, audit cả downstream missing data |
| **Hợp lệ** | Sai type/currency code | Distinct affected records/paths | Fix source/parse/policy, retry đúng version |
| **Chính xác** | Amount sai theo authoritative ledger | Currency/field per source key | Correct per-key mapping và affected reports |
| **Nhất quán** | Tổng header/detail/ledger lệch | Groups/windows/metric units | Reconcile đúng grain; tránh nhân join |
| **Duy nhất** | Order row nhân do shipments join | Duplicate logical groups và extra emissions | Fix 1:n join/sink, không xóa mù |
| **Kịp thời** | Đến muộn, publish stale | Affected windows, minutes, consumers | Giữ SLA breach lịch sử, cập nhật bản đúng |

**Một failure có thể đồng thời vi phạm nhiều chiều** nhưng **không tự thành nhiều sự cố độc lập**. Ví dụ join fan-out gây uniqueness breach và reported amount accuracy breach; report inventory phải giữ các findings theo rule nhưng affected orders tính **distinct**.

## 7. Khi nào là sửa dữ liệu, khi nào là sửa báo cáo?

| Tình huống | Corrective target | Cần kiểm thêm |
| --- | --- | --- |
| Raw source sai đã xác minh | Source correction/new source version | Producer authority, raw lineage |
| Raw đúng, transform làm nhân order rows | Transform + new published run | Target identity/fidelity, old run invalidation |
| Published run đúng, report query SUM sai | Report logic + report artifact new version | Query version, output recipients |
| Published run sai nhưng report distinct-order count đúng | Correct underlying run; **không mặc định** report content cần sửa | Audit các metrics khác trong report |
| Report đã gửi nội dung sai | Regenerate, reissue, notify/withdraw as authorized | Recipient/version/delivery receipts |
| Report draft sai chưa gửi | Regenerate và approve trước release | Không gửi thư thu hồi giả |
| Report phụ thuộc run lỗi nhưng chưa audit | Trace metric semantics, access and recompute | Status potential/unknown, không auto-correct |
| Feature model được train từ data run lỗi | Recompute feature/training snapshots và evaluate impact | Model/version lineage, downstream decisions |

**Sửa bảng nguồn một lần không đồng nghĩa mọi báo cáo/caches/materializations đã được sửa.** Ngược lại, việc tạo một báo cáo đính chính không thay thế sửa **published data product** nếu nhiều consumers tiếp tục lấy trực tiếp từ run lỗi.

## 8. Kiến trúc inventory: từ source identity đến phiên báo cáo

```mermaid
flowchart TD
    M["Producer manifests / expected order keys"] --> R["Immutable raw orders"]
    R --> T["Transform runs: build, as-of, source batch"]
    S["Shipments: 0..N per order"] --> T
    T --> P["Published rows and row-level findings"]
    P --> A["Reconciled affected source keys/runs"]
    P --> L["Report input lineage by exact run"]
    L --> C["Report artifact versions and metric semantics"]
    C --> V["Content audit: incorrect / correct / unassessed"]
    V --> D["Correction manifest and approval"]
    C --> X["Distribution attempts and recipients"]
    X --> D
    D --> Y["Regenerate, revalidate, reissue and verify"]
```

Một dashboard theo lineage chỉ trả về **“những nơi có thể bị ảnh hưởng”**. Muốn quyết định **những bản nào cần sửa nội dung**, phải kiểm:

1. Artifact version có thực sự **đọc run lỗi** không?
2. Metric/report logic có **sử dụng trường hoặc phép tổng hợp bị sai** không?
3. File/report output có **số sai đã xác minh** không?
4. Artifact đã **SENT/PUBLISHED/MATERIALIZED/DRAFT** và có bản sao ở đâu?
5. Có **consumer-side correction/cache invalidation** chưa?

### 8.1. Hai danh mục đều cần được rà

- **Data inventory:** expected source identities, raw capture, transform runs, published versions, column/field-level findings.
- **Report inventory:** artifact/version, metric semantics, explicit input run IDs, output checksums, publication/delivery records, data product owners.

Không nên đo phạm vi báo cáo bằng cách tìm chuỗi `daily_revenue` trong filename: tên file có thể đổi, dashboard có cached extract, feature pipeline có tên không liên quan. Cần **lineage có version và audit của phép tính**.

## 9. PostgreSQL: lược đồ để tái lập phép đo phạm vi

Các đoạn dưới đây dùng **PostgreSQL**, chạy lần lượt trong **database sandbox**. Chúng chỉ dựng **dữ liệu giả lập**, không đại diện một sự cố thật. Các `restricted:...` là chuỗi tham chiếu minh họa, **không phải object store/signed proofs**.

### 9.1. Manifest và source identity frame

```sql
CREATE TABLE dq_scope_batches (
    batch_id             TEXT PRIMARY KEY,
    source_day           DATE NOT NULL,
    manifest_version     TEXT NOT NULL,
    manifest_state       TEXT NOT NULL
        CHECK (manifest_state IN (
            'DRAFT','FINALIZED','REVOKED'
        )),
    declared_source_n    INTEGER NOT NULL
        CHECK (declared_source_n >= 0),
    source_manifest_ref  TEXT NOT NULL
);

CREATE TABLE dq_scope_expected_orders (
    batch_id           TEXT NOT NULL
        REFERENCES dq_scope_batches(batch_id),
    order_id           TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    expected_ref       TEXT NOT NULL,
    PRIMARY KEY (
        batch_id,order_id,source_version_id
    )
);

CREATE TABLE dq_scope_raw_orders (
    batch_id           TEXT NOT NULL
        REFERENCES dq_scope_batches(batch_id),
    order_id           TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    customer_id        TEXT NOT NULL,
    currency           TEXT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    raw_evidence_ref   TEXT NOT NULL,
    PRIMARY KEY (
        batch_id,order_id,source_version_id
    ),
    CHECK (currency='USD'),
    CHECK (amount_cents>=0)
);
```

Tách `dq_scope_expected_orders` và `dq_scope_raw_orders` để khi raw thiếu cả partition, expected identities vẫn tồn tại. Không bắt raw phải có FK tới expected IDs, vì cần phát hiện **unexpected arrivals** và source version mismatch. `CHECK(amount_cents>=0)` chỉ kiểm một bất biến hợp lệ trong fixture, **không chứng minh amount chính xác theo ledger**.

### 9.2. Shipments, run registry và published emissions

```sql
CREATE TABLE dq_scope_shipments (
    batch_id           TEXT NOT NULL,
    shipment_id        TEXT NOT NULL,
    order_id           TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    PRIMARY KEY (batch_id,shipment_id),
    FOREIGN KEY (
        batch_id,order_id,source_version_id
    ) REFERENCES dq_scope_raw_orders(
        batch_id,order_id,source_version_id
    )
);

CREATE TABLE dq_scope_runs (
    run_id              TEXT PRIMARY KEY,
    batch_id            TEXT NOT NULL
        REFERENCES dq_scope_batches(batch_id),
    transform_build     TEXT NOT NULL,
    source_snapshot_ref TEXT NOT NULL,
    evaluation_as_of    TIMESTAMPTZ NOT NULL,
    published_at        TIMESTAMPTZ NOT NULL,
    run_state           TEXT NOT NULL
        CHECK (run_state IN (
            'STAGED','PUBLISHED','RETRACTED'
        ))
);

CREATE TABLE dq_scope_published_rows (
    emission_id         TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL
        REFERENCES dq_scope_runs(run_id),
    order_id            TEXT NOT NULL,
    source_version_id   TEXT NOT NULL,
    customer_id         TEXT NOT NULL,
    currency            TEXT NOT NULL,
    amount_cents        BIGINT NOT NULL,
    shipment_id         TEXT,
    source_evidence_ref TEXT NOT NULL
);
```

`dq_scope_published_rows` **cố ý không enforce UNIQUE(run_id,order_id,source_version_id)** để cho phép người học nhìn thấy các duplicate emissions của build lỗi. Production nên giữ attempts/staging riêng và **final sink** enforce logical uniqueness + compare-on-conflict/transactional commit; không lấy bảng fixture này làm thiết kế công bố an toàn.

### 9.3. Danh mục report artifact và input lineage

```sql
CREATE TABLE dq_scope_report_artifacts (
    report_id          TEXT PRIMARY KEY,
    report_family      TEXT NOT NULL,
    artifact_version   TEXT NOT NULL,
    report_name        TEXT NOT NULL,
    publication_state  TEXT NOT NULL
        CHECK (publication_state IN (
            'DRAFT','SENT','PUBLISHED','MATERIALIZED'
        )),
    metric_kind        TEXT NOT NULL
        CHECK (metric_kind IN (
            'REVENUE_USD_CENTS',
            'DISTINCT_ORDER_COUNT','UNASSESSED'
        )),
    observed_metric_value NUMERIC,
    content_audit_state TEXT NOT NULL
        CHECK (content_audit_state IN (
            'AUDITED','UNASSESSED'
        )),
    generated_at       TIMESTAMPTZ NOT NULL,
    artifact_ref       TEXT NOT NULL,
    UNIQUE (report_family,artifact_version),
    CHECK (
        (
            content_audit_state='AUDITED'
            AND metric_kind<>'UNASSESSED'
            AND observed_metric_value IS NOT NULL
        )
        OR (
            content_audit_state='UNASSESSED'
            AND metric_kind='UNASSESSED'
            AND observed_metric_value IS NULL
        )
    )
);

CREATE TABLE dq_scope_report_inputs (
    report_id TEXT NOT NULL
        REFERENCES dq_scope_report_artifacts(report_id),
    run_id TEXT NOT NULL
        REFERENCES dq_scope_runs(run_id),
    PRIMARY KEY (report_id,run_id)
);
```

Mỗi report artifact phải **tham chiếu đúng run/version nó đã dùng**, thay vì link tới “latest revenue” có thể thay đổi sau incident. Trong production, còn cần **report query build/version, timezone/calendar, filters, metrics columns, output checksum/digest, cache source references** và catalog completeness evidence.

### 9.4. Bảng phát hành tới người nhận giữ retries

```sql
CREATE TABLE dq_scope_deliveries (
    delivery_attempt_id  TEXT PRIMARY KEY,
    report_id            TEXT NOT NULL
        REFERENCES dq_scope_report_artifacts(report_id),
    recipient_id         TEXT NOT NULL,
    delivered_at         TIMESTAMPTZ NOT NULL,
    delivery_status      TEXT NOT NULL
        CHECK (delivery_status IN (
            'SUCCEEDED','FAILED','UNKNOWN'
        )),
    receipt_ref          TEXT NOT NULL
);
```

`delivery_status='SUCCEEDED'` là **delivery transport acknowledgement** trong contract giả định, không phải open/read/approval. Việc giữ mọi `delivery_attempt_id` cho phép phân biệt **năm attempts** và **bốn distinct report–recipient pairs**; không xóa retry trước audit.

## 10. PostgreSQL: dựng nguồn có thẩm quyền trong fixture

### 10.1. Ba manifest 4 orders/ngày

```sql
INSERT INTO dq_scope_batches (
    batch_id,source_day,manifest_version,
    manifest_state,declared_source_n,source_manifest_ref
) VALUES
(
    'B-20261207',DATE '2026-12-07','orders-v1',
    'FINALIZED',4,'restricted:manifest/B-20261207/v1'
),
(
    'B-20261208',DATE '2026-12-08','orders-v1',
    'FINALIZED',4,'restricted:manifest/B-20261208/v1'
),
(
    'B-20261209',DATE '2026-12-09','orders-v1',
    'FINALIZED',4,'restricted:manifest/B-20261209/v1'
);

INSERT INTO dq_scope_expected_orders (
    batch_id,order_id,source_version_id,expected_ref
)
SELECT
    b.batch_id,
    'O-' || TO_CHAR(b.source_day,'YYYYMMDD')
        || '-' || LPAD(i::text,2,'0'),
    'V1',
    'restricted:expected/' || b.batch_id
        || '/order-' || LPAD(i::text,2,'0')
FROM dq_scope_batches AS b
CROSS JOIN generate_series(1,4) AS g(i);
```

Đây là producer manifest **đã được giả định FINALIZED** để minh họa. Một hệ production phải kiểm manifest authority và raw object versions; việc viết một chuỗi `FINALIZED` vào bảng không tạo ra tính đáng tin.

### 10.2. Raw orders chứa đủ 12 expected identities

```sql
INSERT INTO dq_scope_raw_orders (
    batch_id,order_id,source_version_id,
    customer_id,currency,amount_cents,raw_evidence_ref
)
SELECT
    e.batch_id,e.order_id,e.source_version_id,
    'C-' || RIGHT(e.order_id,2),
    'USD',
    RIGHT(e.order_id,2)::integer * 10000,
    'restricted:raw/' || e.batch_id
        || '/' || e.order_id || '/V1'
FROM dq_scope_expected_orders AS e;
```

Ở mỗi ngày, raw amount cents lần lượt **10.000, 20.000, 30.000, 40.000**. Tổng mỗi batch **100.000 cents**. `customer_id` ở ví dụ có thể lặp qua các ngày; do đó **12 distinct order versions không đồng nghĩa 12 unique customer IDs**.

### 10.3. Ba shipments cơ bản và hai shipments thêm

```sql
-- Source orders 01/02/03 mỗi ngày có một shipment;
-- order 04 không có shipment.
INSERT INTO dq_scope_shipments (
    batch_id,shipment_id,order_id,source_version_id
)
SELECT
    o.batch_id,
    'S-' || o.batch_id || '-'
        || RIGHT(o.order_id,2) || '-A',
    o.order_id,o.source_version_id
FROM dq_scope_raw_orders AS o
WHERE RIGHT(o.order_id,2)::integer <= 3;

-- Trong 08/12, order 02 có shipment thứ hai.
INSERT INTO dq_scope_shipments (
    batch_id,shipment_id,order_id,source_version_id
) VALUES (
    'B-20261208','S-B-20261208-02-B',
    'O-20261208-02','V1'
);

-- Trong 09/12, order 03 có shipment thứ hai.
INSERT INTO dq_scope_shipments (
    batch_id,shipment_id,order_id,source_version_id
) VALUES (
    'B-20261209','S-B-20261209-03-B',
    'O-20261209-03','V1'
);
```

**Kỳ vọng:**

| Batch | Orders | Shipment rows | LEFT JOIN rows |
| --- | ---: | ---: | ---: |
| B-20261207 | 4 | 3 | 4 |
| B-20261208 | 4 | 4 | **5** |
| B-20261209 | 4 | 4 | **5** |

Order 04 không có shipment nhưng `LEFT JOIN` sinh **một dòng placeholder với shipment NULL**; order có hai shipments sinh **hai dòng join**. Đây là phép nhân **grain**, không phải bản thân shipment source bị sai.

## 11. PostgreSQL: tạo ba runs và output lỗi

### 11.1. Ghi run registry trước khi phân loại

```sql
INSERT INTO dq_scope_runs (
    run_id,batch_id,transform_build,
    source_snapshot_ref,evaluation_as_of,
    published_at,run_state
)
SELECT
    'RUN-' || TO_CHAR(b.source_day,'DD'),
    b.batch_id,
    CASE
        WHEN b.source_day=DATE '2026-12-07'
            THEN 'revenue-v1'
        ELSE 'revenue-v2'
    END,
    'restricted:raw-snapshot/' || b.batch_id,
    ((b.source_day + 1)::timestamp
        AT TIME ZONE 'UTC') + INTERVAL '1 hour',
    ((b.source_day + 1)::timestamp
        AT TIME ZONE 'UTC') + INTERVAL '1 hour 20 minutes',
    'PUBLISHED'
FROM dq_scope_batches AS b;
```

**Giới hạn:** Tên build là metadata của fixture, không chứng minh nguyên nhân gốc chỉ từ trùng thời gian. Ở incident thật cần deployed artifact/config/trace và controlled reproduction.

### 11.2. Build tốt cho ngày 07, build lỗi cho 08–09

```sql
-- Run tốt v1: đúng một output row trên mỗi source order.
INSERT INTO dq_scope_published_rows (
    emission_id,run_id,order_id,source_version_id,
    customer_id,currency,amount_cents,
    shipment_id,source_evidence_ref
)
SELECT
    'E-RUN-07-' || o.order_id,
    'RUN-07',o.order_id,o.source_version_id,
    o.customer_id,o.currency,o.amount_cents,
    NULL,o.raw_evidence_ref
FROM dq_scope_raw_orders AS o
WHERE o.batch_id='B-20261207';

-- ANTI-PATTERN cố ý trên hai ngày v2:
-- ghi mỗi LEFT JOIN row vào target vốn có order grain.
INSERT INTO dq_scope_published_rows (
    emission_id,run_id,order_id,source_version_id,
    customer_id,currency,amount_cents,
    shipment_id,source_evidence_ref
)
SELECT
    'E-' || r.run_id || '-' || o.order_id
        || '-' || COALESCE(s.shipment_id,'NO-SHIPMENT'),
    r.run_id,
    o.order_id,o.source_version_id,
    o.customer_id,o.currency,o.amount_cents,
    s.shipment_id,o.raw_evidence_ref
FROM dq_scope_runs AS r
JOIN dq_scope_raw_orders AS o
  ON o.batch_id=r.batch_id
LEFT JOIN dq_scope_shipments AS s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
WHERE r.transform_build='revenue-v2';
```

**Kỳ vọng:** 4 + 5 + 5 = **14 published emissions**, **12 distinct order keys**, hai duplicate order groups. **Không nên áp dụng phép INSERT v2 này trong production**; nó tồn tại để tạo sự cố có chủ đích và dạy cách phát hiện/ước lượng.

### 11.3. Đếm summary theo run

```sql
SELECT
    r.run_id,r.transform_build,
    COUNT(p.emission_id) AS published_row_n,
    COUNT(DISTINCT (
        p.order_id,p.source_version_id
    )) AS distinct_order_n,
    COALESCE(
        SUM(p.amount_cents),0
    ) AS published_amount_cents
FROM dq_scope_runs AS r
LEFT JOIN dq_scope_published_rows AS p
  ON p.run_id=r.run_id
GROUP BY r.run_id,r.transform_build
ORDER BY r.run_id;
```

**Kỳ vọng:**

```text
RUN-07  revenue-v1  4 rows  4 orders  100000 cents
RUN-08  revenue-v2  5 rows  4 orders  120000 cents
RUN-09  revenue-v2  5 rows  4 orders  130000 cents
```

### 11.4. Vì sao không dùng `MAX(amount)` hoặc `SUM(DISTINCT amount)`?

Nếu một source order có hai shipments, đúng là amount chỉ được ghi một lần cho **order key**. Nhưng dùng `MAX(amount_cents)` theo key mà không kiểm hai emissions có **cùng source version/content** có thể che conflict; dùng `SUM(DISTINCT amount_cents)` trên toàn run có thể loại hai orders thật có amount bằng nhau. Phải **so source key/version và per-key amount**, ghi findings và sửa transform đúng order grain.

## 12. PostgreSQL: thêm report inventory, lineage và bản sao phân phối

### 12.1. Bảy artifacts có nội dung kiểm được hoặc chưa được kiểm

```sql
INSERT INTO dq_scope_report_artifacts (
    report_id,report_family,artifact_version,report_name,
    publication_state,metric_kind,observed_metric_value,
    content_audit_state,generated_at,artifact_ref
) VALUES
(
    'RPT-D07','DAILY-07','v1','Daily revenue 07',
    'SENT','REVENUE_USD_CENTS',100000,'AUDITED',
    TIMESTAMPTZ '2026-12-08 02:00:00+00',
    'restricted:reports/RPT-D07/v1'
),
(
    'RPT-D08','DAILY-08','v1','Daily revenue 08',
    'SENT','REVENUE_USD_CENTS',120000,'AUDITED',
    TIMESTAMPTZ '2026-12-09 02:00:00+00',
    'restricted:reports/RPT-D08/v1'
),
(
    'RPT-D09','DAILY-09','v1','Daily revenue 09',
    'DRAFT','REVENUE_USD_CENTS',130000,'AUDITED',
    TIMESTAMPTZ '2026-12-10 02:00:00+00',
    'restricted:reports/RPT-D09/v1'
),
(
    'RPT-WEEK','WEEK-07-09','v1','Weekly revenue 07-09',
    'SENT','REVENUE_USD_CENTS',350000,'AUDITED',
    TIMESTAMPTZ '2026-12-10 03:00:00+00',
    'restricted:reports/RPT-WEEK/v1'
),
(
    'RPT-COUNT08','COUNTS-08','v1',
    'Distinct orders 08',
    'SENT','DISTINCT_ORDER_COUNT',4,'AUDITED',
    TIMESTAMPTZ '2026-12-09 02:10:00+00',
    'restricted:reports/RPT-COUNT08/v1'
),
(
    'RPT-SALES08','SALES-08','v1',
    'Sales operations workspace',
    'PUBLISHED','UNASSESSED',NULL,'UNASSESSED',
    TIMESTAMPTZ '2026-12-09 02:20:00+00',
    'restricted:reports/RPT-SALES08/v1'
),
(
    'RPT-FEATURE09','FEATURE-09','v1',
    'Forecast features materialization',
    'MATERIALIZED','UNASSESSED',NULL,'UNASSESSED',
    TIMESTAMPTZ '2026-12-10 03:05:00+00',
    'restricted:reports/RPT-FEATURE09/v1'
);
```

**AUDITED trong fixture** nghĩa ta có expected metric semantics và recorded value để **so theo SQL giả lập**; không thay cho kiểm **bytes/chữ ký thực của file report**. Hai bản unassessed lưu `NULL` để tránh vô tình hiển thị `0` như một số liệu đã được xác nhận.

### 12.2. Gắn đúng nguồn run cho từng report

```sql
INSERT INTO dq_scope_report_inputs (
    report_id,run_id
) VALUES
('RPT-D07','RUN-07'),
('RPT-D08','RUN-08'),
('RPT-D09','RUN-09'),
('RPT-WEEK','RUN-07'),
('RPT-WEEK','RUN-08'),
('RPT-WEEK','RUN-09'),
('RPT-COUNT08','RUN-08'),
('RPT-SALES08','RUN-08'),
('RPT-FEATURE09','RUN-09');
```

Đây là **report→exact run lineage**, không phải report→table name chung chung. Weekly có **ba input runs**, nên nếu correction rebuild từng ngày thì vẫn phải **regenerate weekly artifact** nếu file đã được materialize và chưa tự tính lại.

### 12.3. Phân phối hai báo cáo sai đã gửi

```sql
INSERT INTO dq_scope_deliveries (
    delivery_attempt_id,report_id,recipient_id,
    delivered_at,delivery_status,receipt_ref
) VALUES
(
    'DEL-D08-FIN-1','RPT-D08','FINANCE',
    TIMESTAMPTZ '2026-12-09 02:15:00+00',
    'SUCCEEDED','restricted:delivery/DEL-D08-FIN-1'
),
(
    'DEL-D08-SAL-1','RPT-D08','SALES',
    TIMESTAMPTZ '2026-12-09 02:16:00+00',
    'SUCCEEDED','restricted:delivery/DEL-D08-SAL-1'
),
(
    'DEL-WK-FIN-1','RPT-WEEK','FINANCE',
    TIMESTAMPTZ '2026-12-10 03:15:00+00',
    'SUCCEEDED','restricted:delivery/DEL-WK-FIN-1'
),
(
    'DEL-WK-EXE-1','RPT-WEEK','EXECUTIVE',
    TIMESTAMPTZ '2026-12-10 03:16:00+00',
    'SUCCEEDED','restricted:delivery/DEL-WK-EXE-1'
),
(
    'DEL-WK-FIN-2','RPT-WEEK','FINANCE',
    TIMESTAMPTZ '2026-12-10 03:18:00+00',
    'SUCCEEDED','restricted:delivery/DEL-WK-FIN-2'
);
```

**Phạm vi nhật ký ở fixture:** Bảng `dq_scope_deliveries` chỉ có **các delivery events đã dựng cho hai report xác nhận sai**. Không có events của RPT-D07 hay RPT-COUNT08 ở đây **không chứng minh hai bản SENT đó chưa từng được gửi**; đây là **partial selected log**, không phải hệ audit phát hành đầy đủ. Ở production, cần kiểm độ phủ log, API/mail/workspace/export và downstream copies.

### 12.4. Report cùng metric nhưng trạng thái khác dẫn tới action khác

```text
RPT-D08:   AUDITED WRONG + SENT
  -> regenerate v2, approve, reissue/notify recipients

RPT-D09:   AUDITED WRONG + DRAFT
  -> regenerate/approve before first distribution

RPT-WEEK:  AUDITED WRONG + SENT
  -> regenerate from corrected runs, reissue/notify

RPT-COUNT08: AUDITED CORRECT for DISTINCT_ORDER_COUNT
  -> no metric correction based on this finding

RPT-SALES08 / RPT-FEATURE09: UNASSESSED
  -> investigate metric semantics and actual artifacts
```

## 13. PostgreSQL: xác minh source population và những lần công bố

### 13.1. Declared manifest counts phải khớp identity list

```sql
SELECT
    b.batch_id,
    b.manifest_state,
    b.declared_source_n,
    COUNT(e.order_id) AS listed_expected_order_n,
    b.declared_source_n=COUNT(e.order_id)
        AS declared_matches_identity_list
FROM dq_scope_batches AS b
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=b.batch_id
GROUP BY
    b.batch_id,b.manifest_state,b.declared_source_n
ORDER BY b.batch_id;
```

**Kỳ vọng:** cả ba batches declared=4 và listed=4. Với nguồn thật, còn phải kiểm manifest **authority/integrity** và phạm vi version; hai con số cùng sai vẫn có thể khớp.

### 13.2. Expected→raw: thiếu bản ghi nguồn?

```sql
SELECT
    e.batch_id,e.order_id,e.source_version_id
FROM dq_scope_expected_orders AS e
LEFT JOIN dq_scope_raw_orders AS o
  ON o.batch_id=e.batch_id
 AND o.order_id=e.order_id
 AND o.source_version_id=e.source_version_id
WHERE o.order_id IS NULL
ORDER BY e.batch_id,e.order_id;
```

**Kỳ vọng:** 0 rows. Nếu raw thiếu `O-20261208-02` và một unexpected record khác đến bù, so tổng count đơn thuần sẽ không bắt, nhưng **anti-join theo identity** sẽ bắt.

### 13.3. Raw→expected: bản ghi ngoài nguồn kỳ vọng?

```sql
SELECT
    o.batch_id,o.order_id,o.source_version_id
FROM dq_scope_raw_orders AS o
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=o.batch_id
 AND e.order_id=o.order_id
 AND e.source_version_id=o.source_version_id
WHERE e.order_id IS NULL
ORDER BY o.batch_id,o.order_id;
```

**Kỳ vọng:** 0 rows. Bài chủ động dựng raw đúng, nên nguyên nhân lỗi **không nằm ở source identity frame trong fixture**. Điều này chưa chứng minh source amount theo nghiệp vụ là đúng khi không có authoritative ledger ngoài fixture.

### 13.4. Published→expected: output ID ngoài manifest?

```sql
SELECT
    p.run_id,p.order_id,p.source_version_id,
    COUNT(*) AS emission_n
FROM dq_scope_published_rows AS p
JOIN dq_scope_runs AS r
  ON r.run_id=p.run_id
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=r.batch_id
 AND e.order_id=p.order_id
 AND e.source_version_id=p.source_version_id
WHERE e.order_id IS NULL
GROUP BY
    p.run_id,p.order_id,p.source_version_id
ORDER BY p.run_id,p.order_id;
```

**Kỳ vọng:** 0 rows. Một unexpected ID không phải duplicate của expected key; cần phân loại riêng để xử lý nguồn/version.

### 13.5. Expected→published: thiếu key dù count đủ?

```sql
SELECT
    r.run_id,e.order_id,e.source_version_id
FROM dq_scope_runs AS r
JOIN dq_scope_expected_orders AS e
  ON e.batch_id=r.batch_id
LEFT JOIN dq_scope_published_rows AS p
  ON p.run_id=r.run_id
 AND p.order_id=e.order_id
 AND p.source_version_id=e.source_version_id
WHERE p.emission_id IS NULL
ORDER BY r.run_id,e.order_id;
```

**Kỳ vọng:** 0 rows. Trong tình huống thực **missing order và duplicate output bù nhau**, phép này và kiểm multiplicity phải được dùng cùng nhau.

## 14. PostgreSQL: tính phạm vi dữ liệu cần sửa đúng grain

### 14.1. Tập duplicate logical order keys

```sql
CREATE VIEW dq_scope_published_order_rollup AS
SELECT
    p.run_id,p.order_id,p.source_version_id,
    COUNT(*) AS emission_n,
    SUM(p.amount_cents)::numeric AS published_cents,
    COUNT(DISTINCT p.currency) AS currencies_n,
    COUNT(DISTINCT p.customer_id) AS customers_n,
    COUNT(DISTINCT p.source_evidence_ref)
        AS evidence_refs_n,
    MIN(p.currency) AS one_currency,
    MIN(p.customer_id) AS one_customer_id,
    MIN(p.source_evidence_ref) AS one_source_ref
FROM dq_scope_published_rows AS p
GROUP BY
    p.run_id,p.order_id,p.source_version_id;
```

View trên **giữ `emission_n`** và thống kê version/content để không ép một key trùng thành một PASS. `MIN` chỉ dùng làm **phép so khi biết giá trị variant count=1**, không tự chọn row đúng giữa các emissions xung đột.

### 14.2. Tạo view expected→actual đầy đủ

```sql
CREATE VIEW dq_scope_order_audit AS
SELECT
    r.run_id,r.batch_id,r.transform_build,
    e.order_id,e.source_version_id,
    s.customer_id AS expected_customer,
    s.currency AS expected_currency,
    s.amount_cents AS expected_cents,
    a.emission_n,
    a.published_cents,
    a.published_cents-s.amount_cents AS delta_cents,
    CASE
        WHEN s.order_id IS NULL
            THEN 'MISSING_RAW_SOURCE'
        WHEN a.order_id IS NULL
            THEN 'MISSING_PUBLISHED_ORDER'
        WHEN a.emission_n>1
            THEN 'DUPLICATED_PUBLISHED_KEY'
        WHEN a.currencies_n<>1
          OR a.one_currency IS DISTINCT FROM s.currency
            THEN 'CURRENCY_CONFLICT'
        WHEN a.customers_n<>1
          OR a.one_customer_id
             IS DISTINCT FROM s.customer_id
            THEN 'CUSTOMER_MAPPING_CONFLICT'
        WHEN a.evidence_refs_n<>1
          OR a.one_source_ref
             IS DISTINCT FROM s.raw_evidence_ref
            THEN 'SOURCE_PROVENANCE_CONFLICT'
        WHEN a.published_cents
             IS DISTINCT FROM s.amount_cents
            THEN 'AMOUNT_MISMATCH'
        ELSE 'MATCH_METADATA_ONLY'
    END AS primary_audit_state
FROM dq_scope_runs AS r
JOIN dq_scope_expected_orders AS e
  ON e.batch_id=r.batch_id
LEFT JOIN dq_scope_raw_orders AS s
  ON s.batch_id=e.batch_id
 AND s.order_id=e.order_id
 AND s.source_version_id=e.source_version_id
LEFT JOIN dq_scope_published_order_rollup AS a
  ON a.run_id=r.run_id
 AND a.order_id=e.order_id
 AND a.source_version_id=e.source_version_id;
```

Một bản ghi có thể đồng thời **duplicate** và **amount mismatch**, nên `primary_audit_state` chỉ là **nhóm chính để điều tra**, không phải toàn bộ findings. Production nên lưu nhiều rule findings riêng và phát hiện **source receipt, schema version, time window, evidence verification**.

### 14.3. Tập order keys cần sửa và amount chênh lệch

```sql
SELECT
    run_id,order_id,source_version_id,
    emission_n,expected_cents,published_cents,
    delta_cents,primary_audit_state
FROM dq_scope_order_audit
WHERE primary_audit_state<>'MATCH_METADATA_ONLY'
ORDER BY run_id,order_id;
```

**Kỳ vọng:** đúng hai rows:

| Run | Order | Emissions | Expected cents | Published cents | Delta cents |
| --- | --- | ---: | ---: | ---: | ---: |
| RUN-08 | O-20261208-02 | 2 | 20.000 | 40.000 | **+20.000** |
| RUN-09 | O-20261209-03 | 2 | 30.000 | 60.000 | **+30.000** |

### 14.4. Tổng hợp theo run, đúng mẫu số

```sql
WITH by_run AS (
    SELECT
        run_id,
        COUNT(*) AS expected_order_keys,
        COUNT(*) FILTER (
            WHERE primary_audit_state
                <> 'MATCH_METADATA_ONLY'
        ) AS affected_order_keys,
        COUNT(*) FILTER (
            WHERE emission_n>1
        ) AS duplicate_groups,
        COALESCE(
            SUM(emission_n-1) FILTER (
                WHERE emission_n>1
            ),0
        ) AS extra_emission_rows,
        SUM(expected_cents)::numeric
            AS source_cents,
        SUM(published_cents)::numeric
            AS published_cents
    FROM dq_scope_order_audit
    GROUP BY run_id
)
SELECT
    *,
    published_cents-source_cents
        AS reported_delta_cents
FROM by_run
ORDER BY run_id;
```

**Kỳ vọng:**

| Run | Expected keys | Affected keys | Duplicate groups | Extra rows | Source cents | Target cents | Delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RUN-07 | 4 | 0 | 0 | 0 | 100.000 | 100.000 | 0 |
| RUN-08 | 4 | 1 | 1 | 1 | 100.000 | 120.000 | +20.000 |
| RUN-09 | 4 | 1 | 1 | 1 | 100.000 | 130.000 | +30.000 |

**Không dùng `COUNT(*)` trên output để suy số order source bị ảnh hưởng**: 5 output rows có thể chỉ có **một** logical order bị nhân. Với actual null/unknown, aggregate cần trạng thái **incomplete**, không tự `COALESCE` mọi missing amount thành zero rồi coi đã reconcile.

### 14.5. Phạm vi trực tiếp đã xác nhận không đồng nghĩa tổn thất tiền

Trong scope 12 source order versions:

```text
Affected distinct source order keys:    2 / 12 = 16.67%
Affected published runs:               2 / 3 = 66.67%
Extra published row fraction:          2 / 14 = 14.29%
Underlying reported amount deviation: 50000 / 300000 = 16.67%
```

Mỗi tỷ lệ trên có **mẫu số khác**; không gọi 66,67% runs sai là “66,67% customers affected”. **Không** suy USD 500 overstatement là USD 500 thực thu, hoàn tiền hay bị thất thoát nếu không có payment/ledger/decision evidence.

## 15. PostgreSQL: kiểm từng report từ nguồn, không chỉ từ lineage

### 15.1. Report đã dùng những runs nào?

```sql
SELECT
    a.report_id,a.report_family,
    a.publication_state,a.content_audit_state,
    ARRAY_AGG(i.run_id ORDER BY i.run_id)
        AS exact_input_runs,
    BOOL_OR(r.transform_build='revenue-v2')
        AS has_new_build_dependency
FROM dq_scope_report_artifacts AS a
JOIN dq_scope_report_inputs AS i
  ON i.report_id=a.report_id
JOIN dq_scope_runs AS r
  ON r.run_id=i.run_id
GROUP BY
    a.report_id,a.report_family,
    a.publication_state,a.content_audit_state
ORDER BY a.report_id;
```

**Kỳ vọng:** Sáu artifacts phụ thuộc ít nhất một `revenue-v2` run; `RPT-D07` chỉ phụ thuộc v1. Trong sáu đó:

- Ba report artifacts **đã xác nhận nội dung sai**.
- `RPT-COUNT08` có **count distinct đúng** ở metric đã kiểm.
- Hai artifacts **chưa audit**, không được gán nhãn sai hoặc đúng.

Điều này minh họa rằng **lineage tới build có lỗi là tập cần kiểm**, không đồng nghĩa tập đã xác nhận phải sửa.

### 15.2. Tránh dùng một source batch hai lần mà không có quy tắc

Nếu một report tham chiếu **hai replays của cùng một batch** nhưng định nghĩa report muốn tính batch **một lần**, phép `SUM` trên input runs sẽ bị nhân thêm lần nữa. Kiểm:

```sql
SELECT
    i.report_id,r.batch_id,
    COUNT(*) AS run_versions_for_same_batch,
    ARRAY_AGG(i.run_id ORDER BY i.run_id) AS runs
FROM dq_scope_report_inputs AS i
JOIN dq_scope_runs AS r ON r.run_id=i.run_id
GROUP BY i.report_id,r.batch_id
HAVING COUNT(*)>1;
```

**Kỳ vọng fixture:** 0 rows. Nếu có rows, phải chỉ rõ report dùng **các run như các kỳ khác nhau**, hay phải chọn **một approved final run per batch**. Không tự lấy `MAX(run_id)` theo từ điển để chọn phiên mới nhất.

### 15.3. Tính expected/target metric theo exact input runs

```sql
CREATE VIEW dq_scope_report_metric_audit AS
WITH source_input AS (
    SELECT DISTINCT
        i.report_id,
        r.batch_id,
        o.order_id,o.source_version_id,
        o.amount_cents
    FROM dq_scope_report_inputs AS i
    JOIN dq_scope_runs AS r
      ON r.run_id=i.run_id
    JOIN dq_scope_raw_orders AS o
      ON o.batch_id=r.batch_id
),
source_by_report AS (
    SELECT
        report_id,
        COUNT(*) AS source_order_n,
        SUM(amount_cents)::numeric AS source_cents
    FROM source_input
    GROUP BY report_id
),
published_input AS (
    SELECT
        i.report_id,
        r.batch_id,
        p.run_id,
        p.emission_id,
        p.order_id,p.source_version_id,
        p.amount_cents
    FROM dq_scope_report_inputs AS i
    JOIN dq_scope_runs AS r
      ON r.run_id=i.run_id
    JOIN dq_scope_published_rows AS p
      ON p.run_id=r.run_id
),
published_by_report AS (
    SELECT
        report_id,
        COUNT(*) AS published_row_n,
        COUNT(DISTINCT (
            batch_id,order_id,source_version_id
        )) AS published_distinct_order_n,
        SUM(amount_cents)::numeric AS published_cents
    FROM published_input
    GROUP BY report_id
),
metric_comparisons AS (
    SELECT
        a.report_id,
        a.report_family,
        a.artifact_version,
        a.publication_state,
        a.content_audit_state,
        a.metric_kind,
        a.observed_metric_value,
        s.source_order_n,
        s.source_cents,
        p.published_row_n,
        p.published_distinct_order_n,
        p.published_cents,
        CASE a.metric_kind
            WHEN 'REVENUE_USD_CENTS'
                THEN s.source_cents
            WHEN 'DISTINCT_ORDER_COUNT'
                THEN s.source_order_n::numeric
            ELSE NULL
        END AS expected_metric_value,
        CASE a.metric_kind
            WHEN 'REVENUE_USD_CENTS'
                THEN p.published_cents
            WHEN 'DISTINCT_ORDER_COUNT'
                THEN p.published_distinct_order_n::numeric
            ELSE NULL
        END AS computed_published_metric_value
    FROM dq_scope_report_artifacts AS a
    LEFT JOIN source_by_report AS s
      ON s.report_id=a.report_id
    LEFT JOIN published_by_report AS p
      ON p.report_id=a.report_id
)
SELECT
    c.*,
    c.observed_metric_value-c.expected_metric_value
        AS reported_delta_vs_source,
    CASE
        WHEN c.content_audit_state='UNASSESSED'
            THEN 'UNASSESSED_POTENTIALLY_EXPOSED'
        WHEN c.expected_metric_value IS NULL
          OR c.computed_published_metric_value IS NULL
            THEN 'INDETERMINATE_INPUT_METRIC'
        WHEN c.observed_metric_value
             IS DISTINCT FROM c.expected_metric_value
            THEN 'CONFIRMED_INCORRECT'
        ELSE 'VERIFIED_CORRECT_FOR_AUDITED_METRICS'
    END AS report_audit_state,
    CASE
        WHEN c.content_audit_state='UNASSESSED'
            THEN NULL
        ELSE c.observed_metric_value
             IS NOT DISTINCT FROM
             c.computed_published_metric_value
    END AS observed_matches_computed_target
FROM metric_comparisons AS c;
```

**Giải thích:**

- **Expected metric** được tính từ **raw source orders** của các runs đã khai báo, không lấy bản output đã lỗi làm oracle.
- **Computed published metric** được tính từ published emissions có cùng input runs.
- **Observed metric** là số **được ghi trong artifact** theo fixture giả lập.
- Nếu observed khác expected ở metric có authoritative contract ⇒ **CONFIRMED_INCORRECT**. Cột `observed_matches_computed_target` kiểm thêm report có phản ánh target run không; nếu không thì cần điều tra report query/lineage.
- Với `UNASSESSED` không có metric semantics/verified value ⇒ giữ **NULL/UNASSESSED**, không biến thành **correct=0**.

**Scope quan trọng:** Với nhiều currencies, revisions hoặc filtered report, không thể dùng trực tiếp nguồn `SUM(raw amount)` như một oracle chung; phải áp đúng **report contract: filters, exchange rates, status, date grouping, metric unit và version**. Fixture chỉ gồm một currency USD, các ngày khác IDs và một approved run/batch cho từng report.

### 15.4. Kết quả mong đợi theo artifact

```sql
SELECT
    report_id,publication_state,metric_kind,
    observed_metric_value,expected_metric_value,
    computed_published_metric_value,
    reported_delta_vs_source,
    report_audit_state
FROM dq_scope_report_metric_audit
ORDER BY report_id;
```

| Report | Expected metric | Observed metric | Delta | Audit state |
| --- | ---: | ---: | ---: | --- |
| RPT-D07 | 100.000 cents | 100.000 cents | 0 | VERIFIED_CORRECT |
| RPT-D08 | 100.000 cents | **120.000 cents** | **+20.000** | CONFIRMED_INCORRECT |
| RPT-D09 | 100.000 cents | **130.000 cents** | **+30.000** | CONFIRMED_INCORRECT |
| RPT-WEEK | 300.000 cents | **350.000 cents** | **+50.000** | CONFIRMED_INCORRECT |
| RPT-COUNT08 | 4 orders | 4 orders | 0 | VERIFIED_CORRECT |
| RPT-SALES08 | Chưa có metric đã kiểm | NULL | NULL | UNASSESSED |
| RPT-FEATURE09 | Chưa có metric đã kiểm | NULL | NULL | UNASSESSED |

Các labels trong bảng đã rút gọn; SQL trả nguyên chuỗi `VERIFIED_CORRECT_FOR_AUDITED_METRICS` và `UNASSESSED_POTENTIALLY_EXPOSED`. Không cộng metric `4 orders` vào USD cents.

### 15.5. Một report đúng dù dependency có lỗi

`RPT-COUNT08` dùng `COUNT(DISTINCT order_id,version)` (trong SQL tương đương `COUNT(DISTINCT (batch,order_id,version))` ở scope này). Vì duplicate output giữ **distinct keys=4**, reported count **vẫn đúng 4**. Suy luận “mọi artifact dùng RUN-08 đều phải sửa” là sai. Ngược lại, **một metric đúng chưa chứng minh toàn workbook đúng**; audit scope cần được ghi theo metric/page, không coi report đã chứng minh sạch mọi nội dung.

## 16. PostgreSQL: phân loại toàn bộ inventory và bound có điều kiện

### 16.1. Đếm số artifacts theo status của chứng cứ

```sql
SELECT
    report_audit_state,
    COUNT(*) AS artifact_n
FROM dq_scope_report_metric_audit
GROUP BY report_audit_state
ORDER BY report_audit_state;
```

**Kỳ vọng:**

```text
CONFIRMED_INCORRECT                    3
UNASSESSED_POTENTIALLY_EXPOSED       2
VERIFIED_CORRECT_FOR_AUDITED_METRICS 2
```

### 16.2. Trong ba report sai, loại nào đã gửi?

```sql
SELECT
    publication_state,
    COUNT(*) AS confirmed_incorrect_report_n,
    ARRAY_AGG(
        report_id ORDER BY report_id
    ) AS artifacts
FROM dq_scope_report_metric_audit
WHERE report_audit_state='CONFIRMED_INCORRECT'
GROUP BY publication_state
ORDER BY publication_state;
```

**Kỳ vọng:** `SENT=2` (RPT-D08/RPT-WEEK), `DRAFT=1` (RPT-D09). `DRAFT` sai **cần sửa trước phát hành**, không cần gửi “thu hồi” tới người chưa nhận.

### 16.3. Cận dưới/cận trên trong catalog đã biết

```sql
SELECT
    COUNT(*) AS catalog_artifact_n,
    COUNT(*) FILTER (
        WHERE report_audit_state='CONFIRMED_INCORRECT'
    ) AS confirmed_correction_needed_n,
    COUNT(*) FILTER (
        WHERE report_audit_state=
            'UNASSESSED_POTENTIALLY_EXPOSED'
    ) AS requires_audit_n,
    COUNT(*) FILTER (
        WHERE report_audit_state=
            'VERIFIED_CORRECT_FOR_AUDITED_METRICS'
    ) AS confirmed_metric_correct_n,
    COUNT(*) FILTER (
        WHERE report_audit_state='CONFIRMED_INCORRECT'
           OR report_audit_state=
              'UNASSESSED_POTENTIALLY_EXPOSED'
    ) AS potential_max_in_list_n
FROM dq_scope_report_metric_audit;
```

**Kỳ vọng:** catalog=7, confirmed correction needed=3, requires audit=2, verified correct=2, **conditional potential maximum=5**.

Lý giải cận:

\[
3 \leq N_{\mathrm{incorrect\ in\ catalog}}
\leq 3+2=5
\]

**Chỉ đúng khi** catalog có bảy artifacts, hai đã kiểm đúng **đúng những metrics thuộc phạm vi đánh giá**, và hai còn lại là tất cả unassessed artifacts **trong catalog đó**. Đây **không** là cận trên toàn bộ công ty nếu có exports/email/caches ngoài inventory hoặc reports chưa khai báo.

### 16.4. Audit coverage phải dùng mẫu số catalog

```sql
SELECT
    COUNT(*) AS catalog_n,
    COUNT(*) FILTER (
        WHERE content_audit_state='AUDITED'
    ) AS audited_n,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE content_audit_state='AUDITED'
        ) / NULLIF(COUNT(*),0),2
    ) AS audit_coverage_pct
FROM dq_scope_report_artifacts;
```

**Kỳ vọng:** `5/7=71.43%`. Trong 5 đã audited có 3 sai, nhưng **3/5=60%** là tỷ lệ trong **artifact sample đã kiểm của fixture**, không phải ước lượng ngẫu nhiên có ý nghĩa cho mọi reports production nếu hai unassessed khác biệt về loại và rủi ro.

### 16.5. SQL tìm artifacts tiềm năng cần điều tra

```sql
SELECT
    report_id,report_family,publication_state,
    metric_kind,report_audit_state
FROM dq_scope_report_metric_audit
WHERE report_audit_state=
    'UNASSESSED_POTENTIALLY_EXPOSED'
ORDER BY report_id;
```

**Kỳ vọng:** RPT-SALES08 (PUBLISHED) và RPT-FEATURE09 (MATERIALIZED). Cả hai có input thuộc các bad runs; cần kiểm artifact-level semantics/caches/access, **không đưa thẳng vào con số “confirmed reports needing correction”**.

## 17. PostgreSQL: đo phơi nhiễm phân phối mà không nhân retry

### 17.1. Tập delivery events của báo cáo sai đã kiểm

```sql
SELECT
    d.report_id,d.recipient_id,
    COUNT(*) AS attempts,
    COUNT(*) FILTER (
        WHERE d.delivery_status='SUCCEEDED'
    ) AS succeeded_attempts,
    ARRAY_AGG(
        d.delivery_attempt_id ORDER BY d.delivered_at
    ) AS attempt_ids
FROM dq_scope_deliveries AS d
JOIN dq_scope_report_metric_audit AS a
  ON a.report_id=d.report_id
WHERE a.report_audit_state='CONFIRMED_INCORRECT'
GROUP BY d.report_id,d.recipient_id
ORDER BY d.report_id,d.recipient_id;
```

**Kỳ vọng:** bốn report–recipient pairs: D08/FINANCE (1), D08/SALES (1), WEEK/EXECUTIVE (1), WEEK/FINANCE (**2 attempts**, một retry).

### 17.2. Tách năm attempts khỏi bốn nghĩa vụ gửi bản sửa

```sql
WITH affected_successes AS (
    SELECT
        d.report_id,d.recipient_id,
        d.delivery_attempt_id
    FROM dq_scope_deliveries AS d
    JOIN dq_scope_report_metric_audit AS a
      ON a.report_id=d.report_id
    WHERE a.report_audit_state='CONFIRMED_INCORRECT'
      AND d.delivery_status='SUCCEEDED'
)
SELECT
    COUNT(*) AS succeeded_delivery_attempt_n,
    COUNT(DISTINCT (
        report_id,recipient_id
    )) AS distinct_report_recipient_pair_n,
    COUNT(DISTINCT recipient_id)
        AS distinct_recipient_identity_n,
    COUNT(DISTINCT report_id)
        AS distinct_delivered_incorrect_report_n
FROM affected_successes;
```

**Kỳ vọng:** **5 attempts, 4 report–recipient pairs, 3 recipients, 2 incorrect reports delivered**. Khi gửi corrected versions cần xử lý **ít nhất** các bốn obligations đã quan sát theo chính sách. Không tuyên toàn bộ phân phối đã được kiểm nếu bảng log có gaps.

### 17.3. Không nhầm delivered với opened hay decided

```text
SUCCEEDED delivery attempt:
  accepted by configured transport/recipient endpoint

Report-recipient pair:
  one distinct targeted recipient of an artifact version

Read/open event:
  NOT provided in this fixture

Confirmed business decision:
  NOT provided in this fixture

Financial/customer harm:
  NOT ESTABLISHED by delivery metadata
```

Nếu recipient là một **mailing list** hoặc shared workspace, `recipient_id` có thể không bằng người thực; cần danh mục membership hoặc runtime access evidence có quyền trước khi tính human impact. Một retry thành công cùng artifact không tự tăng số distinct content versions needing correction.

### 17.4. Không phát sinh bản correction từ bảng attempts

Sai:

```sql
-- ANTI-PATTERN: gửi một bản corrected report
-- cho mỗi delivery attempt cũ -> gửi lại FINANCE 2 lần.
SELECT report_id,recipient_id
FROM dq_scope_deliveries
WHERE report_id='RPT-WEEK';
```

Đúng hơn, sau khi **lập đầy đủ danh sách recipients có authority** từ nhiều kênh, tạo **distinct corrected-report-version→recipient obligations** và một **idempotency key** cho mỗi obligation. Attempts có thể lặp nhưng **đừng tạo hai yêu cầu business notification** cho cùng recipient/version nếu policy muốn gửi đúng một lần.

## 18. Lập bảng quyết định: sửa ngay, kiểm trước, hay giữ nguyên?

### 18.1. Ma trận theo nội dung và trạng thái phân phối

| Audit state | Distribution state | Hành động đề xuất | Điều không nên làm |
| --- | --- | --- | --- |
| CONFIRMED_INCORRECT | SENT | **Regenerate → review/approve → reissue** bản đã gửi, thông báo thay thế | Không chỉ sửa warehouse mà quên email/export |
| CONFIRMED_INCORRECT | DRAFT | **Rebuild before send**, khóa draft/version sai | Không phát thông báo thu hồi cho recipient chưa được chứng minh |
| CONFIRMED_INCORRECT | PUBLISHED | Tạm ẩn/đánh dấu invalid và thay version theo policy | Không silently overwrite bản đã được truy cập |
| CONFIRMED_INCORRECT | MATERIALIZED | Recompute materialization, downstream validation | Không assume refresh tự động |
| VERIFIED_CORRECT | Any | Không sửa metric đã kiểm; ghi evidence/scope | Không rebuild vô nghĩa chỉ vì lineage phụ thuộc |
| UNASSESSED | PUBLISHED/MATERIALIZED | **Audit trước**, cân nhắc containment theo criticality | Không tự tuyên an toàn hoặc sai |
| UNASSESSED | SENT | Discovery, snapshot/download/receipts, audit urgent | Không coi delivery=proof nội dung sai |
| UNKNOWN NOT INVENTORIED | Unknown | Inventory discovery và telemetry gap assessment | Không gắn số 0 |

### 18.2. Chọn ưu tiên trên rủi ro, không chỉ tổng tiền

Một bản DRAFT sai $300 nhưng chưa gửi có thể được sửa trước deadline; một report SENT sai $200 nhưng đã vào quy trình phê duyệt tài chính có thể ưu tiên **cao hơn**. Một feature materialized chưa audit nhưng đưa vào quyết định tự động có thể cần containment ngay cả khi chưa biết field nào sai.

Các chiều quyết định:

- **Confirmed metric incorrectness**: có chứng cứ đến đúng file/version?
- **Distribution/exposure**: sent, published, cached, exported, read?
- **Business criticality**: finance control, audit, customer-facing decision, exploratory dashboard?
- **Deadline/irreversibility**: báo cáo chuẩn bị ký, settlement, retraining window?
- **Recompute cost**: có source/version còn lưu, phải rerun bao nhiêu jobs?
- **Dependency degree**: report có consumers downstream nào? Có multi-hop lineage không?
- **Ability to contain**: revoke/cache invalidation/tạm dùng last-known-good?
- **Evidence completeness**: có đủ source/metric definition để xác minh không?

**Severity của incident** và **thứ tự công việc correction** không bắt buộc giống nhau: một artifact confirmed wrong nhưng chưa gửi có thể ít gấp hơn một artifact unassessed đang cấp feature cho hệ quyết định quan trọng.

### 18.3. Dependency graph dùng để lên lịch khôi phục

```mermaid
flowchart TD
    A["Fix join grain + verified source snapshots"] --> B["Corrected RUN-08@v3"]
    A --> C["Corrected RUN-09@v3"]
    B --> D["RPT-D08@v2 corrected"]
    C --> E["RPT-D09@v2 corrected"]
    B --> F["RPT-WEEK@v2 corrected"]
    C --> F
    G["RUN-07 good verified"] --> F
    D --> H["Resend/notify FINANCE + SALES"]
    F --> I["Resend/notify FINANCE + EXECUTIVE"]
    E --> J["Approve draft before first send"]
    B --> K["Audit RPT-SALES08"]
    C --> L["Audit RPT-FEATURE09"]
```

Nếu report tuần giữ bản snapshot đã materialized, **sửa hai daily reports không tự cập nhật weekly**. Cần regenerate từng artifact phụ thuộc theo lineage có version và kiểm lại metric.

## 19. PostgreSQL: tạo correction manifest không ghi nhầm “unassessed = wrong”

### 19.1. Định nghĩa task cho từng artifact version

```sql
CREATE TABLE dq_scope_correction_tasks (
    task_id             TEXT PRIMARY KEY,
    report_id           TEXT NOT NULL
        REFERENCES dq_scope_report_artifacts(report_id),
    task_kind           TEXT NOT NULL
        CHECK (task_kind IN (
            'REBUILD_AND_REISSUE',
            'REBUILD_BEFORE_SEND',
            'AUDIT_DEPENDENCY'
        )),
    task_state          TEXT NOT NULL
        CHECK (task_state IN (
            'OPEN','IN_PROGRESS','REBUILT',
            'VERIFIED','APPROVED','CLOSED'
        )),
    priority_class      TEXT NOT NULL,
    owner_role          TEXT NOT NULL,
    correction_reason   TEXT NOT NULL,
    corrected_artifact_ref TEXT,
    created_at          TIMESTAMPTZ NOT NULL,
    UNIQUE(report_id,task_kind)
);
```

Task này **không thực hiện gửi thư hay sửa báo cáo**; nó là danh sách làm việc trong sandbox. Production cần approval, task event history và idempotency/recipient obligations riêng.

### 19.2. Chọn task theo trạng thái, không dùng một câu `WHERE impacted=true`

```sql
INSERT INTO dq_scope_correction_tasks (
    task_id,report_id,task_kind,task_state,
    priority_class,owner_role,correction_reason,
    corrected_artifact_ref,created_at
)
SELECT
    'TASK-' || report_id,
    report_id,
    CASE
        WHEN report_audit_state='CONFIRMED_INCORRECT'
         AND publication_state='SENT'
            THEN 'REBUILD_AND_REISSUE'
        WHEN report_audit_state='CONFIRMED_INCORRECT'
            THEN 'REBUILD_BEFORE_SEND'
        ELSE 'AUDIT_DEPENDENCY'
    END AS task_kind,
    'OPEN',
    CASE
        WHEN publication_state='SENT'
            THEN 'HIGH'
        WHEN report_audit_state=
             'UNASSESSED_POTENTIALLY_EXPOSED'
            THEN 'REVIEW_BY_CRITICALITY'
        ELSE 'MEDIUM'
    END,
    CASE
        WHEN report_id='RPT-FEATURE09'
            THEN 'feature_platform_owner'
        WHEN report_id='RPT-SALES08'
            THEN 'sales_data_owner'
        ELSE 'revenue_reporting_owner'
    END,
    report_audit_state,
    NULL,
    TIMESTAMPTZ '2026-12-10 04:00:00+00'
FROM dq_scope_report_metric_audit
WHERE report_audit_state IN (
    'CONFIRMED_INCORRECT',
    'UNASSESSED_POTENTIALLY_EXPOSED'
);
```

**Kỳ vọng:** **5 tasks**, nhưng **chỉ ba có xác nhận cần sửa nội dung**. Hai task `AUDIT_DEPENDENCY` là điều tra trước; nếu metric thực tế đúng có thể đóng với audit evidence mà không regenerate. Bảng task có thể dùng để báo **workload cần xử lý**, nhưng **không được hiển thị “5 confirmed wrong reports”**.

### 19.3. Kiểm tổng số task theo loại

```sql
SELECT
    task_kind,
    COUNT(*) AS task_n,
    ARRAY_AGG(
        report_id ORDER BY report_id
    ) AS reports
FROM dq_scope_correction_tasks
GROUP BY task_kind
ORDER BY task_kind;
```

**Kỳ vọng:**

| Task kind | Số | Artifacts |
| --- | ---: | --- |
| REBUILD_AND_REISSUE | 2 | RPT-D08, RPT-WEEK |
| REBUILD_BEFORE_SEND | 1 | RPT-D09 |
| AUDIT_DEPENDENCY | 2 | RPT-FEATURE09, RPT-SALES08 |

### 19.4. Tách data-run repair khỏi report repair

Hai runs bị lỗi `RUN-08` và `RUN-09` cần **corrected output versions**, nhưng không nhất thiết đúng **hai tasks gửi báo cáo**. Mô hình thực tế nên có:

```text
Data correction:
  corrected RUN-08 (source day 08)
  corrected RUN-09 (source day 09)

Report correction:
  RPT-D08 v2 from corrected RUN-08
  RPT-D09 v2 from corrected RUN-09
  RPT-WEEK v2 from RUN-07 + corrected RUN-08/09

Exposure/notification:
  distinct recipient obligations for SENT versions

Dependency audit:
  RPT-SALES08, RPT-FEATURE09
```

**Không tạo lại mọi report trong catalog bằng default**, vì những report đã được xác minh đúng có thể không cần correction. Nếu một report đúng nhưng sau repair cần refresh vì underlying contract thay, phải nêu **business reason riêng**.

## 20. Tạo corrected output đúng grain và kiểm cổng khôi phục

### 20.1. Tạo bản candidate không nhân revenue theo shipment

```sql
WITH shipments_by_order AS (
    SELECT
        batch_id,order_id,source_version_id,
        COUNT(*) AS shipment_n
    FROM dq_scope_shipments
    GROUP BY batch_id,order_id,source_version_id
),
corrected_order_grain AS (
    SELECT
        r.run_id,r.batch_id,
        o.order_id,o.source_version_id,
        o.currency,o.amount_cents,
        COALESCE(s.shipment_n,0) AS shipment_n
    FROM dq_scope_runs AS r
    JOIN dq_scope_raw_orders AS o
      ON o.batch_id=r.batch_id
    LEFT JOIN shipments_by_order AS s
      ON s.batch_id=o.batch_id
     AND s.order_id=o.order_id
     AND s.source_version_id=o.source_version_id
)
SELECT
    run_id,
    COUNT(*) AS candidate_order_rows,
    COUNT(DISTINCT (
        order_id,source_version_id
    )) AS candidate_distinct_orders,
    SUM(amount_cents)::numeric AS candidate_total_cents
FROM corrected_order_grain
GROUP BY run_id
ORDER BY run_id;
```

**Kỳ vọng:** mỗi run **4 rows, 4 distinct keys, 100.000 cents**. Đây chỉ là **candidate SELECT**, chưa tạo `RUN-08@v3` hoặc `RUN-09@v3` vật lý. Khi dùng production phải tạo **new immutable output versions**, đầy đủ schema/status/currency, event-time context và có approval.

### 20.2. Correction không được chỉ “trông có tổng đúng”

Một candidate có thể sai từng order nhưng tổng vẫn 100.000 nếu **+10.000 cents** ở order A và **−10.000 cents** ở order B. Cổng cần đồng thời:

1. Expected manifest identity set khớp corrected target identity set hai chiều.
2. Mỗi corrected order key xuất **đúng một final record**.
3. **Per-key** source amount, currency, customer, status/version và provenance khớp.
4. Required DQ results, reference readiness, rules và evidence được xác minh.
5. Dataset-level/aggregation metric khớp theo đúng currency và accounting policy.
6. Final publication approval cho **đúng corrected run version**.

### 20.3. Report correction phải gắn input version mới

```text
RPT-D08@v1 -> RUN-08 revenue-v2 (bad)
RPT-D08@v2 -> RUN-08@corrected-v3 (verified)

RPT-WEEK@v1 -> RUN-07 + RUN-08 + RUN-09 (bad)
RPT-WEEK@v2 -> RUN-07 + RUN-08@corrected-v3
                         + RUN-09@corrected-v3
```

Nếu chỉ sửa source mart mà không đổi **report artifact version**, recipients vẫn có thể dùng **PDF/XLSX/email cũ**. Nếu chỉ gửi một report mới nhưng không cập nhật downstream feature store, consumer khác vẫn có data sai.

### 20.4. Không overwrite run lỗi và xóa timeline

Mỗi correction nên có:

```json
{
  "correction_case_id": "CORR-20261210-01",
  "affected_run_refs": ["RUN-08", "RUN-09"],
  "corrected_run_refs": [
    "RUN-08@corrected-v3",
    "RUN-09@corrected-v3"
  ],
  "supersedes_report_versions": [
    "RPT-D08@v1",
    "RPT-D09@v1",
    "RPT-WEEK@v1"
  ],
  "required_gates": [
    "SOURCE_IDENTITY_COVERAGE",
    "ONE_ROW_PER_ORDER",
    "PER_ORDER_AMOUNT_FIDELITY",
    "DATASET_RECONCILIATION",
    "EVIDENCE_INTEGRITY",
    "APPROVED_PUBLICATION"
  ],
  "state": "PLANNED_NOT_EXECUTED"
}
```

JSON này là **kế hoạch giả lập**, không có output correction thực đã được tạo hay gửi. `supersedes` không xóa lịch sử `v1`; nó chỉ dẫn người tiêu thụ dùng version mới sau approval và xử lý copies cũ.

## 21. Tính cận, dự báo và bất định khi catalog chưa đủ

### 21.1. Cận deterministic trong scope đã biết

Đặt:

\[
C=\text{số artifacts confirmed incorrect},\quad
U=\text{số artifacts chưa audit trong catalog},
\]
\[
V=\text{số artifacts verified correct trong metric scope}.
\]

Với catalog giả lập:

\[
C=3,\quad U=2,\quad V=2,\quad C+U+V=7.
\]

Trong giả định catalog **đầy đủ** và 2 bản đúng đã được audit đủ scope:

\[
3\le N_{\text{incorrect}} \le 5.
\]

**Đây là cận logic**, không phải khoảng tin cậy xác suất. Nếu còn 20 reports ngoài catalog, không có cơ sở dùng 5 làm upper bound. Nếu audited metric chỉ là một trong mười sheets của workbook, không thể gọi toàn report “verified correct” khi chín sheets chưa kiểm.

### 21.2. Ba dạng tình trạng cần báo cùng lúc

```text
Confirmed required content corrections:       3
Known lineage-exposed artifacts to audit:     2
Potential inventory outside catalog:          UNKNOWN

Confirmed already-SENT wrong artifacts:       2
Distinct observed correction recipients:      3
Distinct observed report-recipient pairs:     4
Known transport retries included in attempts: 1
```

Nếu báo “tổng 5 báo cáo phải sửa” thì sai về mức bằng chứng: **2 trong số 5 mới cần audit**. Nếu báo “tối đa 5 trên toàn công ty” cũng sai khi inventory coverage chưa được xác nhận.

### 21.3. Khi không thể quét 100% artifacts: thiết kế sampling

Đôi khi có 100.000 report versions hoặc files xuất ra. Có thể lấy mẫu để **ước lượng**, nhưng yêu cầu:

- Có **population frame** của report artifact versions (không phải list file tải được từ một kênh bất kỳ).
- Chọn mẫu theo xác suất/đã biết inclusion probability; ghi random seed, strata và sampling units.
- Phân tầng theo **build, source day, report family, distribution channel, criticality**, tránh high-risk bị thiếu.
- Định nghĩa **“incorrect”** theo audit contract có version; không tính “không truy cập được” là correct.
- Không coi reports có lineage chồng chéo là quan sát độc lập nếu đang ước lượng **unique source impact**.
- Ưu tiên **census** cho critical financial/control reports, sampling cho long tail có rủi ro thấp hơn.

Ví dụ số học minh họa: một catalog có **500 report artifacts**; chọn **100 theo simple random sampling without replacement**, có **12 confirmed incorrect**:

\[
\hat p=\frac{12}{100}=12\%,\quad
\widehat N_{\mathrm{incorrect}}=500\times0.12=60.
\]

Với xấp xỉ standard error có finite-population correction:

\[
SE(\hat p)\approx
\sqrt{\frac{\hat p(1-\hat p)}{n}
\times\frac{N-n}{N-1}}
=\sqrt{\frac{0.12\times0.88}{100}
\times\frac{400}{499}}
\approx0.0291.
\]

Một khoảng **xấp xỉ** `\hat p ±1.96 SE` cho ra **6,3%–17,7%**, tương ứng khoảng **31–89 artifacts** trên 500. Đây chỉ là **minh họa thống kê**, không là cận chắc chắn; với tỷ lệ nhỏ, thiết kế phức tạp, clustering hoặc selection bias cần estimator/khoảng phù hợp hơn. Không áp phép ước lượng này cho catalog 7 artifacts trong fixture: tất cả 7 đã được phân loại audited/unassessed trực tiếp, nên cận deterministic có ý nghĩa hơn.

### 21.4. Sampling “các report có alert” không đại diện toàn population

Nếu chỉ chọn 100 reports **có tăng doanh thu bất thường**, thấy 12 reports sai, `12%` là tỷ lệ trong **alert-selected reports**. Không được nhân với 500 toàn bộ reports như một ước lượng xác suất nếu không có sampling design/weights. Với các thư mục còn tồn tại sau retention, **missing historical files** có thể tạo selection bias.

### 21.5. Không dùng khoảng xác suất để vô hiệu hóa critical gate

Cho dù ước lượng 1% reports sai, chỉ **một báo cáo settlement-critical đã xác nhận sai** có thể đủ điều kiện BLOCK/notify theo policy. Sampling interval hỗ trợ **capacity planning và discovery**, **không thay** kiểm xác minh tập critical artifacts.

## 22. Java 17+: một bộ đối soát độc lập cho phạm vi và report artifacts

Ví dụ sau dùng **JDK 17 thuần**, không cần database, broker hoặc package bên ngoài. Nó mô phỏng **cùng 12 orders/14 emissions/7 artifacts/5 delivery attempts** như PostgreSQL. Nó **không khẳng định đã thực sự đọc được hệ thống dữ liệu hoặc report files**: `AUDITED` là metadata giả lập với observed metric đã khai báo.

### 22.1. Những bất biến cần giữ

- Tạo **expected order key set độc lập** với output, kiểm raw nguồn có đủ expected keys.
- Giữ **List<PublishedRow> theo logical order key**; không ghi đè duplicate emissions khi tạo `Map`.
- Tính unique underlying reported delta **từ run/record grain**, không cộng revenue deviations của daily và weekly reports.
- Với report đã kiểm, so **observed report metric** với **source-derived expected metric**; không cho report “tự làm oracle”.
- Report `UNASSESSED` phải có **observed metric null**, giữ unknown.
- Phân biệt **report content classification** với **distribution status** và distinct recipient obligations.
- Tránh điều kiện kết luận cash loss từ published-metric delta hoặc delivery attempts.

### 22.2. Mã Java 17 hoàn chỉnh

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class AffectedReportsScopeDemo {
    record SourceKey(
        String batchId,
        String orderId,
        String sourceVersion
    ) {}

    record RawOrder(
        SourceKey key,
        String currency,
        long amountCents
    ) {}

    record Shipment(
        String shipmentId,
        SourceKey order
    ) {}

    record Run(
        String runId,
        String batchId,
        String build
    ) {}

    record PublishedRow(
        String emissionId,
        String runId,
        SourceKey key,
        String currency,
        long amountCents,
        String shipmentId
    ) {}

    enum MetricKind {
        REVENUE_USD_CENTS,
        DISTINCT_ORDER_COUNT,
        UNASSESSED
    }

    record ReportArtifact(
        String reportId,
        String distributionState,
        MetricKind metric,
        Long observedValue,
        boolean audited
    ) {}

    record ReportInput(
        String reportId,
        String runId
    ) {}

    record DeliveryAttempt(
        String attemptId,
        String reportId,
        String recipientId,
        boolean succeeded
    ) {}

    record ReportRecipient(
        String reportId,
        String recipientId
    ) {}

    record RunAudit(
        String runId,
        int expectedOrderKeys,
        int publishedRows,
        int distinctPublishedKeys,
        int affectedOrderKeys,
        int extraPublishedRows,
        long sourceCents,
        long publishedCents
    ) {
        long deltaCents() {
            return Math.subtractExact(
                publishedCents,sourceCents
            );
        }
    }

    record ReportAudit(
        String reportId,
        String distributionState,
        MetricKind metric,
        Long expectedValue,
        Long observedValue,
        Long computedPublishedValue,
        String classification
    ) {}

    record DeliverySummary(
        int successfulAttempts,
        int distinctReportRecipientPairs,
        int distinctRecipients,
        int distinctIncorrectReportsDelivered
    ) {}

    static String batchId(int day) {
        return String.format("B-202612%02d",day);
    }

    static String runId(int day) {
        return String.format("RUN-%02d",day);
    }

    static SourceKey key(int day,int i) {
        return new SourceKey(
            batchId(day),
            String.format("O-202612%02d-%02d",day,i),
            "V1"
        );
    }

    static Map<String,Set<SourceKey>> manifest() {
        Map<String,Set<SourceKey>> result =
            new LinkedHashMap<>();
        for (int day=7;day<=9;day++) {
            Set<SourceKey> keys = new HashSet<>();
            for (int i=1;i<=4;i++) {
                keys.add(key(day,i));
            }
            result.put(batchId(day),Set.copyOf(keys));
        }
        return Map.copyOf(result);
    }

    static List<RawOrder> rawFixture() {
        List<RawOrder> result = new ArrayList<>();
        for (int day=7;day<=9;day++) {
            for (int i=1;i<=4;i++) {
                result.add(new RawOrder(
                    key(day,i),"USD",i*10000L
                ));
            }
        }
        return List.copyOf(result);
    }

    static List<Shipment> shipmentsFixture() {
        List<Shipment> result = new ArrayList<>();
        for (int day=7;day<=9;day++) {
            for (int i=1;i<=3;i++) {
                result.add(new Shipment(
                    "S-" + key(day,i).orderId() + "-A",
                    key(day,i)
                ));
            }
        }
        result.add(new Shipment(
            "S-O-20261208-02-B",key(8,2)
        ));
        result.add(new Shipment(
            "S-O-20261209-03-B",key(9,3)
        ));
        return List.copyOf(result);
    }

    static List<Run> runsFixture() {
        return List.of(
            new Run(runId(7),batchId(7),"revenue-v1"),
            new Run(runId(8),batchId(8),"revenue-v2"),
            new Run(runId(9),batchId(9),"revenue-v2")
        );
    }

    static List<PublishedRow> publishFixture(
        List<Run> runs,
        List<RawOrder> raw,
        List<Shipment> shipments
    ) {
        Map<SourceKey,List<Shipment>> byOrder =
            new HashMap<>();
        for (Shipment s : shipments) {
            byOrder.computeIfAbsent(
                s.order(),ignored -> new ArrayList<>()
            ).add(s);
        }

        List<PublishedRow> output = new ArrayList<>();
        for (Run run : runs) {
            for (RawOrder source : raw) {
                if (!source.key().batchId().equals(
                        run.batchId())) {
                    continue;
                }
                List<Shipment> children = byOrder
                    .getOrDefault(source.key(),List.of());

                if ("revenue-v1".equals(run.build())
                        || children.isEmpty()) {
                    // v1 đúng grain; v2 no-shipment
                    // LEFT JOIN tạo một placeholder row.
                    output.add(new PublishedRow(
                        "E-" + run.runId() + "-"
                            + source.key().orderId()
                            + "-ONE",
                        run.runId(),source.key(),
                        source.currency(),
                        source.amountCents(),null
                    ));
                } else {
                    // CỐ Ý SAI: mỗi shipment tạo
                    // một bản sao amount ở order grain.
                    for (Shipment child : children) {
                        output.add(new PublishedRow(
                            "E-" + run.runId() + "-"
                                + source.key().orderId()
                                + "-" + child.shipmentId(),
                            run.runId(),source.key(),
                            source.currency(),
                            source.amountCents(),
                            child.shipmentId()
                        ));
                    }
                }
            }
        }
        return List.copyOf(output);
    }

    static Map<SourceKey,RawOrder> indexedRaw(
        List<RawOrder> raw,
        Map<String,Set<SourceKey>> sourceManifest
    ) {
        Map<SourceKey,RawOrder> indexed =
            new HashMap<>();
        for (RawOrder order : raw) {
            if (order==null || order.key()==null
                    || indexed.putIfAbsent(
                        order.key(),order
                    )!=null
                    || !"USD".equals(order.currency())
                    || order.amountCents()<0) {
                throw new IllegalStateException(
                    "Invalid or duplicate raw source"
                );
            }
        }
        Set<SourceKey> expected = new HashSet<>();
        for (Set<SourceKey> keys :
                sourceManifest.values()) {
            expected.addAll(keys);
        }
        if (!expected.equals(indexed.keySet())) {
            throw new IllegalStateException(
                "SOURCE_IDENTITY_FRAME_MISMATCH"
            );
        }
        return indexed;
    }

    static Map<String,List<PublishedRow>> byRun(
        List<PublishedRow> emitted
    ) {
        Map<String,List<PublishedRow>> result =
            new HashMap<>();
        Set<String> emissionIds = new HashSet<>();
        for (PublishedRow p : emitted) {
            if (p==null
                    || !emissionIds.add(p.emissionId())
                    || !"USD".equals(p.currency())
                    || p.amountCents()<0) {
                throw new IllegalStateException(
                    "Invalid/duplicate emission identity"
                );
            }
            result.computeIfAbsent(
                p.runId(),ignored -> new ArrayList<>()
            ).add(p);
        }
        return result;
    }

    static RunAudit auditRun(
        Run run,
        Set<SourceKey> expected,
        Map<SourceKey,RawOrder> raw,
        List<PublishedRow> rows
    ) {
        Map<SourceKey,List<PublishedRow>> byKey =
            new HashMap<>();
        long publishedSum=0;
        for (PublishedRow p : rows) {
            byKey.computeIfAbsent(
                p.key(),ignored -> new ArrayList<>()
            ).add(p);
            publishedSum = Math.addExact(
                publishedSum,p.amountCents()
            );
        }
        int affected=0;
        int extraRows=0;
        long sourceSum=0;

        for (SourceKey sourceKey : expected) {
            RawOrder source = raw.get(sourceKey);
            if (source==null) {
                throw new IllegalStateException(
                    "Missing expected raw source"
                );
            }
            sourceSum = Math.addExact(
                sourceSum,source.amountCents()
            );
            List<PublishedRow> actual =
                byKey.getOrDefault(sourceKey,List.of());
            if (actual.size()>1) {
                extraRows += actual.size()-1;
            }
            boolean bad = actual.size()!=1;
            for (PublishedRow p : actual) {
                if (!Objects.equals(
                        p.currency(),source.currency()
                    )
                    || p.amountCents()!=source.amountCents()) {
                    bad=true;
                }
            }
            if (bad) affected++;
        }

        for (SourceKey outputKey : byKey.keySet()) {
            if (!expected.contains(outputKey)) {
                throw new IllegalStateException(
                    "UNEXPECTED_PUBLISHED_ORDER"
                );
            }
        }
        return new RunAudit(
            run.runId(),expected.size(),
            rows.size(),byKey.size(),
            affected,extraRows,sourceSum,publishedSum
        );
    }

    static List<ReportArtifact> reportsFixture() {
        return List.of(
            new ReportArtifact(
                "RPT-D07","SENT",
                MetricKind.REVENUE_USD_CENTS,100000L,true
            ),
            new ReportArtifact(
                "RPT-D08","SENT",
                MetricKind.REVENUE_USD_CENTS,120000L,true
            ),
            new ReportArtifact(
                "RPT-D09","DRAFT",
                MetricKind.REVENUE_USD_CENTS,130000L,true
            ),
            new ReportArtifact(
                "RPT-WEEK","SENT",
                MetricKind.REVENUE_USD_CENTS,350000L,true
            ),
            new ReportArtifact(
                "RPT-COUNT08","SENT",
                MetricKind.DISTINCT_ORDER_COUNT,4L,true
            ),
            new ReportArtifact(
                "RPT-SALES08","PUBLISHED",
                MetricKind.UNASSESSED,null,false
            ),
            new ReportArtifact(
                "RPT-FEATURE09","MATERIALIZED",
                MetricKind.UNASSESSED,null,false
            )
        );
    }

    static Map<String,List<String>> reportInputs() {
        return Map.of(
            "RPT-D07",List.of("RUN-07"),
            "RPT-D08",List.of("RUN-08"),
            "RPT-D09",List.of("RUN-09"),
            "RPT-WEEK",List.of(
                "RUN-07","RUN-08","RUN-09"
            ),
            "RPT-COUNT08",List.of("RUN-08"),
            "RPT-SALES08",List.of("RUN-08"),
            "RPT-FEATURE09",List.of("RUN-09")
        );
    }

    static ReportAudit auditReport(
        ReportArtifact a,
        Map<String,List<String>> lineage,
        Map<String,Run> runs,
        Map<SourceKey,RawOrder> raw,
        Map<String,List<PublishedRow>> published
    ) {
        List<String> inputRuns = lineage.get(a.reportId());
        if (inputRuns==null || inputRuns.isEmpty()) {
            throw new IllegalStateException(
                "REPORT_INPUT_LINEAGE_MISSING"
            );
        }

        Set<String> distinctInputBatches =
            new HashSet<>();
        Set<SourceKey> sourceKeys = new HashSet<>();
        Set<SourceKey> publishedKeys = new HashSet<>();
        long sourceSum=0;
        long publishedSum=0;

        for (String runId : inputRuns) {
            Run run = runs.get(runId);
            if (run==null
                    || !distinctInputBatches.add(
                        run.batchId()
                    )) {
                throw new IllegalStateException(
                    "MISSING_RUN_OR_DUPLICATE_INPUT_BATCH"
                );
            }
            for (RawOrder source : raw.values()) {
                if (source.key().batchId().equals(
                        run.batchId()
                    ) && sourceKeys.add(source.key())) {
                    sourceSum = Math.addExact(
                        sourceSum,source.amountCents()
                    );
                }
            }
            for (PublishedRow p :
                    published.getOrDefault(
                        runId,List.of()
                    )) {
                publishedSum = Math.addExact(
                    publishedSum,p.amountCents()
                );
                publishedKeys.add(p.key());
            }
        }

        if (!a.audited()) {
            if (a.observedValue()!=null
                    || a.metric()!=MetricKind.UNASSESSED) {
                throw new IllegalStateException(
                    "Invalid unassessed report metadata"
                );
            }
            return new ReportAudit(
                a.reportId(),a.distributionState(),
                a.metric(),null,null,null,
                "UNASSESSED_POTENTIALLY_EXPOSED"
            );
        }

        if (a.observedValue()==null
                || a.metric()==MetricKind.UNASSESSED) {
            throw new IllegalStateException(
                "Audited report lacks metric"
            );
        }
        long expected = a.metric()
            ==MetricKind.REVENUE_USD_CENTS
                ? sourceSum : sourceKeys.size();
        long computedPublished = a.metric()
            ==MetricKind.REVENUE_USD_CENTS
                ? publishedSum : publishedKeys.size();
        String status = a.observedValue()==expected
            ? "VERIFIED_CORRECT_FOR_AUDITED_METRICS"
            : "CONFIRMED_INCORRECT";

        return new ReportAudit(
            a.reportId(),a.distributionState(),
            a.metric(),expected,a.observedValue(),
            computedPublished,status
        );
    }

    static List<DeliveryAttempt> deliveriesFixture() {
        return List.of(
            new DeliveryAttempt(
                "DEL-D08-FIN-1","RPT-D08","FINANCE",true
            ),
            new DeliveryAttempt(
                "DEL-D08-SAL-1","RPT-D08","SALES",true
            ),
            new DeliveryAttempt(
                "DEL-WK-FIN-1","RPT-WEEK","FINANCE",true
            ),
            new DeliveryAttempt(
                "DEL-WK-EXE-1","RPT-WEEK","EXECUTIVE",true
            ),
            new DeliveryAttempt(
                "DEL-WK-FIN-2","RPT-WEEK","FINANCE",true
            )
        );
    }

    static DeliverySummary auditDeliveries(
        List<DeliveryAttempt> attempts,
        Map<String,ReportAudit> audits
    ) {
        Set<String> attemptIds = new HashSet<>();
        Set<ReportRecipient> uniquePairs = new HashSet<>();
        Set<String> uniqueRecipients = new HashSet<>();
        Set<String> incorrectReportsSent = new HashSet<>();
        int successes=0;

        for (DeliveryAttempt d : attempts) {
            if (!attemptIds.add(d.attemptId())) {
                throw new IllegalStateException(
                    "Duplicate delivery attempt id"
                );
            }
            ReportAudit audit = audits.get(d.reportId());
            if (audit==null || !d.succeeded()
                    || !audit.classification().equals(
                        "CONFIRMED_INCORRECT"
                    )) {
                continue;
            }
            successes++;
            uniquePairs.add(new ReportRecipient(
                d.reportId(),d.recipientId()
            ));
            uniqueRecipients.add(d.recipientId());
            incorrectReportsSent.add(d.reportId());
        }

        return new DeliverySummary(
            successes,uniquePairs.size(),
            uniqueRecipients.size(),
            incorrectReportsSent.size()
        );
    }

    static void assertFixture(
        Map<String,RunAudit> runAudits,
        Map<String,ReportAudit> reportAudits,
        DeliverySummary deliveries
    ) {
        RunAudit day7 = runAudits.get("RUN-07");
        RunAudit day8 = runAudits.get("RUN-08");
        RunAudit day9 = runAudits.get("RUN-09");
        if (day7.publishedRows()!=4
                || day7.affectedOrderKeys()!=0
                || day8.publishedRows()!=5
                || day8.affectedOrderKeys()!=1
                || day8.deltaCents()!=20000
                || day9.publishedRows()!=5
                || day9.affectedOrderKeys()!=1
                || day9.deltaCents()!=30000) {
            throw new AssertionError(
                "Run fixture/audit mismatch"
            );
        }

        int bad=0,correct=0,potential=0;
        for (ReportAudit a : reportAudits.values()) {
            switch (a.classification()) {
                case "CONFIRMED_INCORRECT" -> bad++;
                case "VERIFIED_CORRECT_FOR_AUDITED_METRICS"
                    -> correct++;
                case "UNASSESSED_POTENTIALLY_EXPOSED"
                    -> potential++;
                default -> throw new AssertionError(
                    "Unrecognized classification"
                );
            }
        }
        if (bad!=3 || correct!=2 || potential!=2
                || deliveries.successfulAttempts()!=5
                || deliveries.distinctReportRecipientPairs()!=4
                || deliveries.distinctRecipients()!=3
                || deliveries.distinctIncorrectReportsDelivered()!=2) {
            throw new AssertionError(
                "Report/delivery fixture mismatch"
            );
        }
    }

    public static void main(String[] args) {
        Map<String,Set<SourceKey>> expected = manifest();
        List<RawOrder> rawList = rawFixture();
        Map<SourceKey,RawOrder> raw =
            indexedRaw(rawList,expected);
        List<Run> runs = runsFixture();
        Map<String,Run> runsById = new HashMap<>();
        for (Run run : runs) {
            runsById.put(run.runId(),run);
        }
        List<PublishedRow> output = publishFixture(
            runs,rawList,shipmentsFixture()
        );
        Map<String,List<PublishedRow>> published =
            byRun(output);

        Map<String,RunAudit> runAudits =
            new LinkedHashMap<>();
        for (Run run : runs) {
            runAudits.put(run.runId(),auditRun(
                run,expected.get(run.batchId()),raw,
                published.getOrDefault(
                    run.runId(),List.of()
                )
            ));
        }

        Map<String,ReportAudit> reportAudits =
            new LinkedHashMap<>();
        for (ReportArtifact artifact : reportsFixture()) {
            reportAudits.put(artifact.reportId(),
                auditReport(
                    artifact,reportInputs(),
                    runsById,raw,published
                )
            );
        }
        DeliverySummary sent = auditDeliveries(
            deliveriesFixture(),reportAudits
        );
        assertFixture(runAudits,reportAudits,sent);

        long uniqueSourceDelta = 0;
        int affectedKeys = 0;
        for (RunAudit a : runAudits.values()) {
            uniqueSourceDelta = Math.addExact(
                uniqueSourceDelta,a.deltaCents()
            );
            affectedKeys += a.affectedOrderKeys();
            System.out.printf(
                "%s: published=%d affected=%d extra=%d "
                    + "source=%d target=%d delta=%d cents%n",
                a.runId(),a.publishedRows(),
                a.affectedOrderKeys(),
                a.extraPublishedRows(),
                a.sourceCents(),a.publishedCents(),
                a.deltaCents()
            );
        }
        System.out.println(
            "unique_affected_orders=" + affectedKeys
            + " unique_reported_overstatement_cents="
            + uniqueSourceDelta
        );
        reportAudits.values().stream()
            .sorted(
                Comparator.comparing(
                    ReportAudit::reportId
                )
            )
            .forEach(a -> System.out.println(
                a.reportId() + ": " + a.classification()
                    + " / " + a.distributionState()
            ));
        System.out.println(
            "delivery_attempts=" + sent.successfulAttempts()
            + " report_recipient_pairs="
            + sent.distinctReportRecipientPairs()
            + " distinct_recipients="
            + sent.distinctRecipients()
        );
    }
}
```

### 22.3. Kết quả kỳ vọng khi chạy

```text
RUN-07: published=4 affected=0 extra=0 source=100000 target=100000 delta=0 cents
RUN-08: published=5 affected=1 extra=1 source=100000 target=120000 delta=20000 cents
RUN-09: published=5 affected=1 extra=1 source=100000 target=130000 delta=30000 cents
unique_affected_orders=2 unique_reported_overstatement_cents=50000
RPT-COUNT08: VERIFIED_CORRECT_FOR_AUDITED_METRICS / SENT
RPT-D07: VERIFIED_CORRECT_FOR_AUDITED_METRICS / SENT
RPT-D08: CONFIRMED_INCORRECT / SENT
RPT-D09: CONFIRMED_INCORRECT / DRAFT
RPT-FEATURE09: UNASSESSED_POTENTIALLY_EXPOSED / MATERIALIZED
RPT-SALES08: UNASSESSED_POTENTIALLY_EXPOSED / PUBLISHED
RPT-WEEK: CONFIRMED_INCORRECT / SENT
delivery_attempts=5 report_recipient_pairs=4 distinct_recipients=3
```

### 22.4. Tại sao code không cộng deltas của từng report?

`RunAudit.deltaCents()` là độ chênh theo **distinct processed runs trong đúng source accounting scope**: 0 + 20.000 + 30.000 = **50.000 cents**. `ReportAudit` chỉ phân loại nội dung từng artifact, **không** dùng `RPT-WEEK` + `RPT-D08` + `RPT-D09` để tính thêm một lần nguồn sai.

### 22.5. Các giới hạn của Java demo

| Giới hạn | Production phải bổ sung |
| --- | --- |
| Manifest và raw do code dựng | Producer attestation, immutable raw source snapshots, digest |
| Build v2 được cố ý mô phỏng | Deployed artifact/run lineage và controlled RCA |
| Không có transaction/sink | Durable emissions/attempts, idempotency và content conflict |
| Report metric values hardcode | Read artifact bytes, metric semantics/version, signature, access permissions |
| Report audit chỉ một metric/artifact | Workbook pages/sheets/charts/filters/hidden formulas |
| Không có delivery log khác | Mail/workspace/dashboard/export/cache discovery và event coverage |
| Recipients là service IDs | Mailing lists, human access/decision evidence |
| Không có multi-currency và returns | Accounting rules, exchange rate snapshots, refunds/tax/status |
| Không có sample survey | Probabilistic frame, stratification, interval estimation |
| Không có repair thực | New immutable run/report versions, gates, approval và notification |

**Đừng đưa kết quả Java vào biên bản production như thể đã xác minh hệ thật.** Nó chứng minh một **phương pháp đối soát ở fixture**. Chỉ khi input manifest, raw, output và artifact versions có authority, các con số mới có giá trị kiểm toán thực.

## 23. Những trường hợp khiến ước lượng phạm vi dễ sai

### 23.1. Bản ghi thiếu và bản ghi nhân có thể bù row count

Nếu expected 100 orders nhưng 1 order mất và một order khác bị phát hai lần:

```text
expected distinct keys: 100
actual output rows:    100
actual distinct keys:   99
missing expected keys:   1
extra duplicate rows:    1
```

`COUNT(*)=100` là **một PASS giả** nếu không có expected identity frame và hai chiều anti-join. Khi phạm vi đã xác minh chỉ là tập **captured output**, không được gọi đó là total source population.

### 23.2. Nhiều report versions của cùng một family

Giả sử `RPT-D08@v1` sai đã SENT, `RPT-D08@v2` đã được corrected và SENT, còn `RPT-D08@v3` đang DRAFT. Khi đếm:

- **Report families affected:** 1 (family DAILY-08).
- **Incorrect artifact versions observed:** 1 (v1).
- **Corrected versions:** 1 (v2) nếu đã verify.
- **Draft versions:** 1 (v3) nếu có.
- **Recipient obligations:** theo **corrected target artifact version**, không gộp mọi version thành một delivery.

Report inventory phải có immutable `artifact_id,version,created_at,status,supersedes_ref`. Nếu chỉ lưu bản `latest` thì mất lịch sử ai từng nhận bản sai.

### 23.3. Cùng source key có nhiều cập nhật hợp lệ

Với CDC, order O-01/V1 amount=$100, O-01/V2 được phép sửa thành $90, không phải **hai business orders**. Phải xác định:

```text
business identity        = order_id
source snapshot identity = order_id + source_version
CDC event identity       = source partition + offset/event_id
published logical entity = run_id + order_id
```

Một report as-of V1 đúng $100, report as-of V2 đúng $90 nếu policy công nhận correction. **Không** so output V2 với source V1 rồi gọi report V2 sai $10. Trên CDC event tombstone/DELETE, record vắng mặt có thể là đúng theo snapshot, không tự gán completeness FAIL.

### 23.4. Late events và restatement

Một source ngày 08 có event đến muộn ngày 10, report D08 v1 đã gửi trước đó. Khi backfill:

- Nếu hợp đồng báo cáo **provisional trước watermark**, v1 có thể hợp lệ theo as-of được công bố, dù v2 có số khác sau late correction.
- Nếu hợp đồng **FINAL by deadline** nhưng source đến muộn, có thể có **timeliness breach** và cần restatement.
- Phải ghi **observed_at/evaluation_as_of/source_event_at/watermark/version**.
- Correction v2 không xóa breach của cutoff cũ.

Đừng coi bất kỳ thay đổi số liệu giữa hai phiên bản là lỗi; **versioned report semantics** quyết định có cần sửa và thông báo hay không.

### 23.5. Report có nhiều metrics, filters, pages và bảng phụ

`RPT-COUNT08` trong fixture chỉ chứng minh **DISTINCT_ORDER_COUNT=4** là đúng. Một workbook cùng tên có thể còn chart doanh thu hoặc công thức nối data khác. Trong thực tế cần:

```text
artifact_version
sheet/page/dashboard_panel
metric_id + formula/query_version
input run/column lineage
filters/tenant/currency/calendar
observed_value + expected_value
audit_state + evidence_ref
```

Nếu chỉ kiểm một panel, classification đúng là **VERIFIED_CORRECT_FOR_AUDITED_METRICS**, không là **ALL_METRICS_VERIFIED**. Cận trên 5 artifacts trong ví dụ **phụ thuộc giả định** hai audited-correct thực sự không chứa các metrics khác chưa kiểm có ảnh hưởng.

### 23.6. Report không phải chỉ PDF hoặc email

Một materialized feature store, public API response cache, dashboard extract, embedded spreadsheet, external file share hoặc ML training dataset đều có thể là một **derived artifact** cần đánh giá. Data lineage phải ghi multi-hop:

```text
raw order -> published revenue run -> daily report
                                  -> weekly report
                                  -> dashboard cached extract
                                  -> forecast training dataset
                                  -> downstream decision feature
```

Chỉ tìm report file trong một folder sẽ bỏ sót hệ thống dùng data trực tiếp. **Không khẳng định đã khám phá hết** khi chưa đối soát registry/export/distribution logs và owners.

### 23.7. Streaming không có expected count chốt trước

Với stream chưa có producer manifest, không tự đặt expected=100 để tính source affected. Có thể dùng:

- Authoritative producer checkpoints, event sequence/capture ledger.
- Partition offsets và **broker semantics** (không giả offset delta bằng business row count trong mọi trường hợp).
- Watermark, late-arrival policy và window completeness.
- Trace source→processing→sink với record identity/correlation.
- Sampled audit có design để ước lượng không quan sát đầy đủ.

Nếu completeness không thể xác định, báo **SOURCE_FRAME_UNKNOWN**, tập **confirmed affected đã thấy** và phần ngoài phạm vi **UNKNOWN**, không tạo upper bound giả.

### 23.8. Source sai hoặc transform sai sẽ thay đổi correction plan

Nếu raw source amount đã sai từ producer, cần **source-correction version** và quét mọi output phát sinh từ nó. Nếu source đúng nhưng transform join fan-out, giữ source và sửa **derived outputs**; không biến producer thành owner chịu sửa giá trị đúng. Nếu report query sai dù published data đúng, sửa report metric logic. **Xác minh điểm lỗi đầu tiên trên lineage** quyết định chi phí và thứ tự rebuild.

## 24. Chọn thứ tự khắc phục theo business criticality và phụ thuộc

### 24.1. Một danh mục ưu tiên có thể biện giải

| Artifact/task | Trạng thái | Ưu tiên gợi ý | Lý do |
| --- | --- | --- | --- |
| Corrected RUN-08/09 | Confirmed wrong underlying output | **Blocker đầu tiên** | Mọi report sửa phải tham chiếu output mới đáng tin |
| RPT-D08 | Sai, SENT | **High** | Có recipients đã được delivery trong fixture |
| RPT-WEEK | Sai, SENT, nhiều input runs | **High** | Tổng hợp có nhiều dependencies/recipients |
| RPT-D09 | Sai, DRAFT | **Before first send** | Tránh phát tán sai, không phát thư thu hồi không có thật |
| RPT-SALES08 | PUBLISHED, chưa audit | **Risk-based urgent audit** | Có thể đang hiển thị nội dung sai |
| RPT-FEATURE09 | MATERIALIZED, chưa audit | **Risk-based urgent audit** | Có thể cấp đầu vào cho mô hình/decision |
| RPT-D07 | Audited metric correct | **No content repair** | Không có confirmed discrepancy trong scope |
| RPT-COUNT08 | Audited count correct | **No count correction** | Nhưng các metrics khác chưa được chứng minh |

Thứ tự được **đề xuất**, không phải severity chính thức. Nếu RPT-FEATURE09 cấp dữ liệu cho một hệ thống quyết định tiền ngay lập tức, **containment có thể ưu tiên trước** cả report SENT đã xác nhận sai dù nội dung feature còn chưa audit, theo chính sách rủi ro của chủ sở hữu.

### 24.2. Tách chi phí tính toán khỏi chi phí truyền thông

- **Recompute cost:** số runs, nguồn còn lưu, compute, reference snapshot cần pin, required tests.
- **Artifact production cost:** số reports, templates/queries, PDF/XLSX/export builds, approval.
- **Distribution cost:** distinct recipient obligations theo version, channels, acknowledgments, stale copies.
- **Downstream remediation cost:** caches, feature reprocessing, ML retraining, dashboards và decisions.
- **Governance cost:** audit/review, privacy/compliance, historical snapshots.

Nếu chỉ đếm **3 artifacts sai** sẽ thiếu effort của **2 corrected data runs** và hai **unassessed dependencies**. Nếu chỉ đếm **5 tasks** sẽ thiếu recipients/caches. Workload nên trình bày **theo task class và dependency graph**, không như một con số giờ công không có căn cứ.

### 24.3. Không tự điền chi phí/ETA khi chưa có benchmark

Không nên nói “sửa 3 reports mất 3 giờ” chỉ từ số artifacts. Thời gian phụ thuộc:

```text
raw snapshot available?
reference versions still retained?
build reproducible?
report generation automated or manual?
approval reviewers and schedules?
recipient channels reachable?
downstream caches/materializations auditable?
privacy restrictions?
```

Nếu cần ước lượng, dùng **capacity/rate đã đo** của các task tương đương, nêu assumptions, biến số và khoảng bất định; không ngụy tạo độ chính xác từ số đếm ban đầu.

## 25. Runbook: từ inventory hiện trạng đến correction đã xác nhận

### Bước 1 — Chốt “khung quan sát”

Ghi:

```text
incident_id
source/business scope + timezone/calendar
first confirmed bad / last known good
manifest and raw snapshot versions
deployed build/config/rule/reference versions
published run IDs/as-of/cutoff
report catalog snapshot time/completeness status
lineage collection time and coverage
access/distribution log coverage and retention
```

Nếu catalog chỉ là **partial crawl**, ghi rõ `INVENTORY_INCOMPLETE` ngay trong report; không tạo upper bound giả.

### Bước 2 — Xác minh bộ facts kỹ thuật trước khi đếm reports

1. Manifest expected→raw captured cùng source identity/version.
2. Published→source và source→published anti-joins.
3. Multiplicity per logical key và conflicting payload fingerprints.
4. Per-key amount/currency/field fidelity, nhất quán totals theo unit.
5. Required DQ rule coverage và evidence readiness, không dùng job SUCCESS thay PASS.
6. Xác định confirmed affected source keys, bad runs và source intervals.

Trong fixture kết luận là **2 affected order keys/2 bad runs/50.000 cents reported overstatement**, không phải “14 nguồn sai”.

### Bước 3 — Tạo report lineage inventory

- Dùng **artifact ID + immutable version**, không chỉ report family.
- Liệt kê exact input run IDs, source days, fields/metrics và query/report build.
- Phân biệt direct input, cached source, exported copy và downstream recursively.
- Đối chiếu reporting catalog với scheduler/BI exports/mail/workspaces/feature registry.
- Đánh dấu phần **chưa tìm thấy hoặc chưa thể truy hồi**.

Không bỏ artifacts chỉ vì chúng không có trong folder báo cáo tiêu chuẩn; không tự đưa một dependency mới phát hiện vào “đã sai” trước khi kiểm nội dung.

### Bước 4 — Audit content có evidence

Đối với từng artifact:

1. Xác minh content bytes/version/ACL và metric semantics.
2. Tính expected metric từ source of truth, cùng currency/business policy/as-of.
3. Đọc observed metric từ artifact đã phát hành, không từ output rebuild mới.
4. Kiểm report query/field lineage để giải thích mismatch.
5. Ghi `CONFIRMED_INCORRECT`, `VERIFIED_CORRECT_FOR_AUDITED_METRICS` hoặc `UNASSESSED`.
6. Đính evidence và reviewer, đủ để reproduce cùng artifact version.

RPT-SALES08 và RPT-FEATURE09 cần thực hiện bước này **trước khi gọi chúng là confirmed corrections**.

### Bước 5 — Xác định trạng thái phát hành từng artifact

```text
DRAFT         -> rebuild before send
SENT          -> recipients/receipt discovery + reissue
PUBLISHED     -> catalog/cache invalidation + versioned replacement
MATERIALIZED  -> recompute + downstream dependencies
UNAVAILABLE   -> evidence gap, cannot certify correction
```

Đếm **delivery attempts, distinct recipient pairs, distinct recipient identities** riêng. Không coi transport acknowledgement là người đã đọc. Nếu email distribution list có nhiều thành viên, cần quyền truy danh sách tại thời điểm gửi.

### Bước 6 — Cô lập rủi ro, không xóa dấu vết

Áp containment đúng policy: đánh dấu bad runs/artifact versions **INVALID/RETRACTED**, chặn build lỗi phát hành tiếp, giữ original evidence theo retention, thông báo stakeholders có quyền. Nếu dùng last-known-good hoặc provisional report, ghi rõ freshness/limitations. Không sửa in-place khiến historical access không giải thích được.

### Bước 7 — Sửa data run trước khi sửa downstream

Pin approved source snapshots và rule/reference/cutoff; triển khai corrected transform order grain; tạo **new run versions**, test identity/multiplicity/amount/schema/critical gates và publish approval. Không báo dữ liệu “đã sửa” khi chỉ mới thay code mà chưa có output version được verify.

### Bước 8 — Regenerate/reissue có idempotency

1. Regenerate RPT-D08, RPT-D09, RPT-WEEK theo exact corrected inputs.
2. Verify per-report metrics/filters, workbook pages, checksums và report version.
3. Xin approval các owners nghiệp vụ.
4. RPT-D09: thay DRAFT; không làm “retraction” không có người nhận.
5. RPT-D08/RPT-WEEK: reissue cho **distinct recipients có bằng chứng/được xác định bổ sung**.
6. Ghi notification receipts, invalidation/acknowledgment; không gửi một bản v2 hai lần vì một bản v1 từng được retry.
7. Rà two unassessed artifacts, xử lý tiếp theo evidence.

### Bước 9 — Xác minh đã khắc phục tới bản cuối

Một incident chỉ có thể tuyên **đã sửa content trong scope X** khi:

- Corrected source/published runs được xác minh.
- Những **confirmed incorrect report versions** đã có approved replacements hoặc documented restrictions.
- Distributions/caches/exports/feature materializations liên quan đã được rà soát.
- Recipients/consumers có hướng dẫn **phiên cũ không còn được dùng**; receipts và exceptions có owner.
- Những artifacts **chưa audit** có tình trạng minh bạch, không bị che trong tổng completed tasks.
- Historical bad-version and lateness/consumer exposure evidence còn theo retention.
- Root-cause preventive tests/monitors được giao owner, không lẫn với công việc sửa báo cáo.

**Đóng technical source fix**, **đóng report correction tasks** và **đóng consumer business impact** có thể là **ba mốc khác nhau**.

## 26. Báo cáo phạm vi cho kỹ thuật và nghiệp vụ

### 26.1. Mẫu scope report tại thời điểm điều tra

```json
{
  "incident_id": "INC-DQ-20261210-SCOPE",
  "data_product": "order_revenue_usd",
  "confirmed_source_scope": {
    "batches_audited": 3,
    "source_order_versions_audited": 12,
    "published_rows_observed": 14,
    "affected_order_versions": 2,
    "extra_published_rows": 2,
    "bad_run_ids": ["RUN-08", "RUN-09"],
    "source_currency": "USD",
    "source_total_cents": 300000,
    "published_total_cents": 350000,
    "unique_reported_overstatement_cents": 50000
  },
  "report_catalog_at_as_of": {
    "inventory_artifact_count": 7,
    "content_audited_count": 5,
    "confirmed_incorrect_count": 3,
    "verified_correct_for_audited_metric_count": 2,
    "unassessed_count": 2,
    "confirmed_incorrect_sent_count": 2,
    "confirmed_incorrect_draft_count": 1,
    "conditional_minimum_incorrect_count": 3,
    "conditional_maximum_in_catalog_count": 5,
    "outside_catalog_total": "UNKNOWN"
  },
  "delivery_audit_for_incorrect_reports": {
    "successful_delivery_attempts": 5,
    "distinct_report_recipient_pairs": 4,
    "distinct_recipient_identities": 3,
    "human_readers_or_decisions": "UNKNOWN"
  },
  "business_impact": {
    "reported_metric_discrepancy_usd_cents": 50000,
    "actual_cash_loss_usd_cents": "UNKNOWN",
    "confirmed_customer_double_charges": "UNKNOWN"
  },
  "correction_task_status": {
    "rebuild_and_reissue": 2,
    "rebuild_before_send": 1,
    "audit_dependency": 2,
    "corrected_runs_created": 0
  },
  "source_trust_state": "DEMO_NOT_EXTERNALLY_VERIFIED",
  "next_actions": [
    "BLOCK_OR_LABEL_AFFECTED_PUBLISHED_VERSIONS",
    "VERIFY_CATALOG_AND_DELIVERY_LOG_COVERAGE",
    "AUDIT_UNASSESSED_REPORT_ARTIFACTS",
    "REBUILD_AND_VALIDATE_CORRECTED_RUN_VERSIONS",
    "REISSUE_AND_CONFIRM_RELEVANT_DELIVERIES"
  ]
}
```

Đây là **JSON mô phỏng**, không phải incident ticket được gửi hoặc bằng chứng thực đã ký. Các con số chỉ đúng cho **fixture, inventory và as-of đã chỉ rõ**, không là kết luận về bất kỳ hệ thống doanh nghiệp cụ thể.

### 26.2. Thông điệp ngắn cho chủ sở hữu nghiệp vụ

> Trong phạm vi ba kỳ dữ liệu đã kiểm, hai kỳ có bản ghi doanh thu bị tính lặp do output không giữ đúng một dòng trên mỗi đơn hàng. Sai lệch tổng của dữ liệu doanh thu công bố trong phạm vi đó là **$500 so với nguồn đã dùng để đối chiếu**. Hiện xác nhận **ba báo cáo/artifacts có nội dung sai**, trong đó **hai bản đã gửi** và **một bản còn nháp**. Hai artifacts phụ thuộc khác **chưa kiểm đủ nội dung**, không được tính là chắc chắn sai hoặc chắc chắn đúng. Các bản đã gửi có **bốn cặp báo cáo–người nhận khác nhau** trong nhật ký minh họa; số người đã đọc hoặc ra quyết định và tác động tiền mặt **chưa được xác minh**. Các phiên sai cần được chặn sử dụng theo chính sách và thay bằng bản đã phê duyệt sau khi đối soát.

### 26.3. Không dùng thông điệp dễ gây hiểu lầm

| Cách nói sai | Vấn đề | Cách diễn đạt đúng |
| --- | --- | --- |
| “Bảy báo cáo bị lỗi” | Catalog 7 không có nghĩa cả 7 sai | 3 confirmed wrong, 2 verified for metric scope, 2 unassessed |
| “Năm báo cáo phải sửa” | 2 là audit tasks chưa có finding | 3 content corrections confirmed; 2 need verification |
| “Đã thiệt hại $1.000” | Cộng daily + weekly cùng nguồn | Unique underlying reported delta $500; actual cash impact unknown |
| “Năm khách hàng đã nhận sai” | Có 5 delivery attempts, retry | 4 distinct report–recipient pairs, 3 recipient identities |
| “Ba người đã đọc báo cáo sai” | Delivery không là read | 3 distinct recipients in transport log, reader count unknown |
| “Hôm 07 cũng cần sửa” | Report D07 audited correct trong metric scope | Không mặc định sửa chỉ vì cùng data product |
| “Sửa SQL là xong” | Còn materialized/external copies | Verify corrected runs, reports, distribution/caches |
| “Chắc chắn không còn report khác” | Inventory ngoài catalog chưa audit | Total outside inventory unknown |
| “Đã sửa lỗi lịch sử” | Correction không đổi việc từng phát hành sai | R1 invalid; R2 supersedes with audit trail |
| “RPT-COUNT08 hoàn toàn an toàn” | Chỉ một metric được audit | Verified correct **for audited count metric** |

### 26.4. Tách thông điệp theo đối tượng

- **Data engineers:** Cần source/run/build IDs, affected logical keys, data corrections, per-key evidence và test gates.
- **Data product owner:** Cần các report artifacts chính xác, trạng thái phát hành, criticality, deadline, decision/approval.
- **Consumers:** Cần nhận biết artifact version cũ không dùng, replacement version, cách kiểm cache/export và contact owner.
- **Security/compliance:** Cần retention/privacy, data disclosure, pháp lý nếu có bằng chứng.
- **Finance/business steward:** Cần metric units, source accounting definitions, actual/potential consequences và các khoản **chưa xác minh**.

Không đưa danh sách customer IDs/PII vào kênh thông báo chung chỉ để chứng minh hai order keys; dùng **restricted evidence reference**.

## 27. Độ tin cậy của inventory, an toàn và bảo mật

### 27.1. Khi catalog không đầy đủ, đừng tạo cận trên giả

Một inventory có thể thiếu:

- Email attachments được gửi từ tài khoản cá nhân hoặc distribution list.
- Dashboard snapshots/extracts trong tài khoản khác.
- SaaS/export/workbook được copy ra khỏi BI system.
- Cached API responses, object-store snapshots.
- Feature training datasets được materialized theo lịch khác.
- Các report versions đã qua retention hoặc bị xóa đúng policy.
- Một lineage edge do metric/query parser chưa theo dõi được.

**Để tuyên inventory complete**, cần kiểm scope các hệ đã khảo sát, quyền truy, query/lineage log coverage, thời gian, exporter/copy paths, và có **owner sign-off** nếu chính sách yêu cầu. Nếu không, báo “known catalog as-of” và **UNKNOWN outside**.

### 27.2. Hash và nguồn kiểm toán

Một report artifact cần:

```text
artifact_id and immutable version
source lineage exact run references
output object version + checksum representation
expected digest from approved manifest
metric formula/query build and filters
generation/publish/distribution timestamps
ACL/sensitivity and retention
reviewer/approver and evidence reference
```

SHA-256 của file do hệ sai tạo rồi hệ đó tự cho là “đúng” **không xác nhận business content**. Digest chỉ giúp verify **bytes tương ứng phiên đã ghi** khi có trusted expected digest/authority. Còn expected content đúng hay không vẫn cần source/reconciliation contract.

### 27.3. PII và recipient data phải có quyền riêng

Recipient identity, customer/order IDs, raw invoice amounts và nội dung báo cáo đều có thể nhạy cảm. Với dashboard chung:

```json
{
  "incident_id": "INC-DQ-20261210-SCOPE",
  "affected_order_key_count": 2,
  "confirmed_bad_report_count": 3,
  "unknown_report_count": 2,
  "distinct_delivery_obligation_count": 4,
  "evidence_ref": "restricted:incident-scope/20261210"
}
```

Mở danh sách từng source key hoặc recipient qua **RBAC/ABAC, audit access, data minimization**. Không dùng raw customer ID/email làm metric label hoặc đẩy toàn bộ report bytes vào alert log.

### 27.4. Không giữ dữ liệu quá retention vì cần RCA

Khả năng replay có thể bị giới hạn khi source raw, reports, delivery receipts hoặc logs hết hạn đúng policy. Khi đó:

```text
INVENTORY_PARTIAL_DUE_TO_RETENTION
ARTIFACT_EVIDENCE_EXPIRED
REPLAY_LIMITED
BUSINESS_IMPACT_UNVERIFIABLE_WITH_CURRENT_RECORDS
```

Không cố giữ bản sao trái policy để chứng minh mọi thứ; mô tả giới hạn và dùng synthetic/approved fixtures cho regression sau này. Với yêu cầu xóa dữ liệu cá nhân, tuân thủ vòng đời cho raw, reports, backups, DLQ, caches và correction versions.

### 27.5. Phân quyền task và phê duyệt

| Vai trò | Quyền điển hình | Không được mặc định |
| --- | --- | --- |
| Data engineering | Sửa transform, staging replay, tạo bản corrected candidate | Tự tuyên business harm và approve release |
| Data steward | Xác minh source/metric contract, affected scope | Đổi source truth không có authority |
| Reporting owner | Regenerate artifact, review nội dung | Xóa lịch sử bản đã gửi |
| Product/release owner | Chọn containment, release và communication policy | Bỏ critical DQ gates không audit |
| Consumer owner | Cập nhật caches, acknowledge replacement | Sửa producer source ledger |
| Security/audit | Review sensitive evidence, chain of custody, retention | Tuyên accounting totals đúng thay business owner |

Separation of duties phụ thuộc tổ chức, nhưng việc **cùng một actor tự tạo source oracle, chấp nhận diff và phê duyệt phát hành** làm giảm độ tin cậy RCA.

## 28. Sai lầm khi ước lượng phạm vi và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Đếm output rows làm source count | Duplicate che missing | Manifest identities + two-way anti-join |
| Đếm shipment như order | Fan-out làm tăng affected source count | Xác định parent/child grains |
| Một order 2 findings thành 2 orders | Đếm chồng affected entities | DISTINCT logical source keys |
| Cộng daily và weekly report deltas | Tính lại cùng source fact nhiều lần | Unique underlying source/run delta |
| Dùng số reports làm số customers | Hai population khác nhau | Metric riêng có labels/unit |
| Dùng catalog dependency làm confirmed wrong | Overestimate correction workload | Metric-level artifact audit |
| Dùng không có finding làm verified correct | Không được kiểm nên không có findings | UNASSESSED/unknown state |
| RPT-COUNT đúng ⇒ workbook hoàn toàn đúng | Audit một metric không phủ sheets khác | Ghi audit granularity |
| Dùng `latest` input cho RPT v1 | Mất thời điểm nguồn report thực sự dùng | Pin exact run/version/as-of |
| Đếm report family thay artifact version | Bỏ sót old distributed copies | Family+version identity |
| Retry tạo hai report-recipient obligations | Duplicate notifications | Distinct obligation + idempotent sends |
| Đếm transport attempts là người đọc | Overclaim human exposure | Receipt/open/decision evidence riêng |
| Một recipient là mailing list | Count người không chính xác | Membership/access audit có quyền |
| Đếm SENT nhưng bỏ cache/API exports | Underestimate blast radius | Multi-channel discovery |
| Chỉ tìm file theo tên report | Missing feature/materialization | Versioned lineage graph |
| Không có file trong catalog ⇒ report không tồn tại | Catalog incomplete | Query inventory coverage, unknown |
| Unassessed bị gán 0 metric | Unknown biến thành correct | NULL + explicit audit state |
| “3–5” coi upper bound toàn bộ công ty | Chưa phát hiện outside copies | Bounds only within complete known scope |
| Tính 3/5 như population error rate | Audited sample có thể bị chọn lệch | Sampling design/stratification |
| Lấy mẫu report vì đã alert | Selection bias | Probabilistic frame hoặc nói subset |
| Ngưỡng thống kê thay critical gate | Bỏ sót một critical report | Census high-risk assets |
| Một batch nguồn được link vào report 2 runs | Double count replay | One approved final run per batch |
| Source version thay mà vẫn so với v1 | False mismatches | Snapshot/version semantics |
| Late events bị coi ngay là bug | Restatement có thể đúng policy | Event time/watermark/final status |
| Cash loss = reported delta | Khẳng định chưa có payment proof | Verify settlement/payment/decision |
| Code sửa xong ⇒ reports đã sửa | Cached/static copies còn sai | New artifact versions/reissue |
| Xóa v1 khi tạo v2 | Mất evidence ai từng nhận sai | Immutable supersedes/history |
| Tự gửi corrected report tới mọi registered consumers | Có thể gửi thừa/sai quyền | Authorized recipient discovery |
| Không truy cập được raw ⇒ dùng target làm oracle | Circular verification | Source authority/unknown |
| `SUM(DISTINCT amount)` chữa fan-out | Có thể xóa legitimate orders | Correct grain, per-key fidelity |
| Tổng amount khớp ⇒ từng order đúng | Positive/negative errors bù nhau | Per-key amount reconciliation |
| Một trạng thái `fixed` cho mọi task | Che tasks pending/reissue | Versioned task lifecycle |
| Một alert severity chung cho mọi report | Không xét criticality | Priority by content/status/impact |
| Không giữ report query/metric version | Không kiểm lại được semantics | Reproducible query/build metadata |
| Không kiểm monitor freshness | Last-known green | Collector liveness, unknown state |
| Đưa source IDs/PII vào alerts | Privacy + cardinality risk | Aggregates + restricted refs |
| Tự hash report và coi đã certified | Không chứng minh oracle/authority | Trusted manifest + semantic check |
| Đóng incident khi report tổng đúng | Consumer caches và copy cũ vẫn sai | Verify downstream recovery/ack |

## 29. Ma trận kiểm thử ước lượng phạm vi và correction report

Mỗi test cần chỉ rõ **grain, authoritative frame, expected/actual versions, đơn vị, bằng chứng và trạng thái mong đợi**. Bảng dưới kiểm cả logic dữ liệu và việc phân loại phạm vi bằng chứng, tránh báo cáo có số đẹp nhưng không đáng tin.

| ID | Tình huống/mutation | Kỳ vọng |
| --- | --- | --- |
| T01 | RUN-07 nguồn 4 orders/build v1 | Output 4 rows, 4 distinct keys, delta 0 |
| T02 | RUN-08 nguồn 4/build v2 có order 02 hai shipments | Output 5 rows, affected one order, +20.000 cents |
| T03 | RUN-09 nguồn 4/build v2 có order 03 hai shipments | Output 5 rows, affected one order, +30.000 cents |
| T04 | Tổng ba runs | 12 source orders, 14 output rows, 12 distinct keys |
| T05 | Affected direct keys trên ba runs | 2, không 14 |
| T06 | Extra emissions từ fan-out | 2, không 4 |
| T07 | Chênh lệch reported source vs target | +50.000 USD cents, $500 |
| T08 | Relative delta ba runs | +16,67% so source 300.000 cents |
| T09 | Một order có thêm hai shipments mới | Extra rows tăng theo join, không tăng unique source orders |
| T10 | Order không có shipment | LEFT JOIN vẫn có 1 row placeholder |
| T11 | Manifest ngày 08 declared 4 nhưng listed 3 | Manifest inventory FAIL |
| T12 | Raw thiếu order 02 và xuất thêm order 99 | Two-way source identity anti-joins FAIL dù counts khớp |
| T13 | Published missing order 01 và duplicate order 02 | Count may match, expected→target + multiplicity FAIL |
| T14 | Source ID duplicate ở delivery attempts | Không tự tăng source entity count |
| T15 | Same-key source events có payload khác | Content conflict, not silent dedup |
| T16 | Source amount wrong but valid positive number | Cần authoritative accuracy reference, schema CHECK chưa đủ |
| T17 | Target currency EUR nhưng source USD | Currency fidelity FAIL, không cộng chung money |
| T18 | Target source_version khác manifest | Source/target version mismatch |
| T19 | Target 4 rows nhưng một key nhân, một key mất | Exact identity/reconciliation FAIL |
| T20 | Aggregate source=target nhưng O01 +10k/O02 −10k | Per-key amount fidelity FAIL |
| T21 | Duplicate order amount=0 | Uniqueness FAIL dù numeric delta 0 |
| T22 | Raw order 04 no shipment | Không bị mất khỏi revenue total |
| T23 | Publication schema chứa one-to-many rows không enforce uniqueness | Final sink gate FAIL |
| T24 | Dùng `SUM(DISTINCT amount)` với hai orders cùng amount | Mutation phát hiện mất legitimate row |
| T25 | Build v2 sau deployment trùng ngày bad run | Tương quan chưa đủ causal proof |
| T26 | Build v2 controlled replay tái hiện 5 rows trên đúng snapshot | Củng cố cơ chế với build evidence |
| T27 | Build v3 preaggregate shipments | 4 rows, 4 keys, 100k cents/run |
| T28 | Build v3 cho đúng total nhưng sai per-key | Correction gate vẫn FAIL |
| T29 | Source reference không available khi rebuild | REPLAY_LIMITED/INDETERMINATE, không APPROVED |
| T30 | RPT-D07 dùng RUN-07 | AUDITED CORRECT, không content correction |
| T31 | RPT-D08 dùng RUN-08 | CONFIRMED_INCORRECT +20k cents |
| T32 | RPT-D09 dùng RUN-09 | CONFIRMED_INCORRECT +30k cents |
| T33 | RPT-WEEK dùng 07+08+09 | CONFIRMED_INCORRECT +50k cents |
| T34 | RPT-COUNT08 dùng distinct orders của RUN-08 | VERIFIED_CORRECT_FOR_AUDITED_METRICS |
| T35 | RPT-SALES08 phụ thuộc RUN-08, chưa audit | UNASSESSED, không gọi wrong/correct |
| T36 | RPT-FEATURE09 phụ thuộc RUN-09, chưa audit | UNASSESSED, không gọi wrong/correct |
| T37 | Catalog đã khai báo 7 artifacts | 3 wrong, 2 metric-correct, 2 unassessed |
| T38 | Đếm report artifact families thay versions | Test yêu cầu versioned identity |
| T39 | Correction RPT-D08@v2 mới được phê duyệt | v1 vẫn giữ lịch sử invalid và supersedes ref |
| T40 | RPT-D08 + RPT-D09 + RPT-WEEK deltas | Không gọi +100k cents là unique underlying source impact |
| T41 | Distinct affected source keys qua daily+weekly | 2, không 4 |
| T42 | RPT-WEEK trộn một good run và hai bad runs | Rebuild với đúng input runs/versions |
| T43 | Report lineage trỏ tới `latest` không pinned | Reproducibility/integrity FAIL |
| T44 | Report link hai runs cùng source batch | Dedup/approved final run policy bắt buộc |
| T45 | Report sử dụng source ngày 08 nhưng bị ghi nguồn ngày 09 | Lineage/report scope mismatch |
| T46 | Report observed khác published target và source | Content/metric logic audit, không tự pass |
| T47 | Report observed bằng source nhưng target sai | Verified correct for audited metric, không auto mark wrong |
| T48 | Report chỉ audit count, có hidden revenue chart chưa kiểm | Partial coverage, không all-metrics verified |
| T49 | Report unassessed value NULL | Giữ unknown, không biến thành 0/correct |
| T50 | Report unassessed nhưng được gán observed=0 | Schema/contract reject |
| T51 | RPT-D08 SENT | REBUILD_AND_REISSUE |
| T52 | RPT-WEEK SENT | REBUILD_AND_REISSUE |
| T53 | RPT-D09 DRAFT | REBUILD_BEFORE_SEND |
| T54 | RPT-SALES08 PUBLISHED UNASSESSED | AUDIT_DEPENDENCY, risk-based containment |
| T55 | RPT-FEATURE09 MATERIALIZED UNASSESSED | AUDIT_DEPENDENCY, downstream trace |
| T56 | RPT-D07 verified correct | Không lập content correction chỉ vì cùng product |
| T57 | RPT-COUNT08 verified count correct | Không lập count correction từ lỗi revenue |
| T58 | Correction task count | 5 tasks, nhưng chỉ 3 confirmed wrong |
| T59 | Confirmed wrong artifacts vs unassessed | C=3,U=2,V=2 |
| T60 | Conditional bound trong catalog complete | 3 ≤ incorrect ≤ 5 |
| T61 | Có report ngoài catalog chưa tìm | Không dùng 5 làm global upper bound |
| T62 | Audit coverage của catalog | 5/7≈71,43% |
| T63 | Audited sample được chọn vì cảnh báo | Không ngoại suy error rate toàn catalog tùy tiện |
| T64 | Simple random 100/500, 12 incorrect | Point estimate 60, nêu sampling assumption/uncertainty |
| T65 | Một critical report không nằm trong mẫu | Census high-risk scope |
| T66 | RPT-D08 giao FINANCE/SALES | 2 distinct report–recipient pairs |
| T67 | RPT-WEEK giao FINANCE/EXECUTIVE | 2 distinct pairs |
| T68 | FINANCE được resend same RPT-WEEK v1 | Extra attempt, không thêm distinct obligation |
| T69 | Năm successful delivery attempts | 4 pairs, 3 recipient identities, 2 reports |
| T70 | Delivery succeeded nhưng không có open event | Human reader/decision count UNKNOWN |
| T71 | Recipient ID là mailing list | Không coi nó là một human |
| T72 | Registered dependency không có access log | Potential/unknown; không confirmed unaffected |
| T73 | Delivered report nằm trong cache mà chưa revoke | Business exposure task còn pending |
| T74 | Report DRAFT sai nhưng chưa gửi | Regenerate before send, không reissue giả |
| T75 | Published artifact chưa audit có consumer critical | Có thể containment trước khi biết metric cụ thể |
| T76 | Sửa source run nhưng không regenerate weekly PDF | Report correction chưa hoàn tất |
| T77 | Sửa daily reports nhưng feature materialization chưa audit | Downstream discovery vẫn mở |
| T78 | Sender dùng delivery attempts để gửi v2 | Idempotency test phải ngăn duplicate sends |
| T79 | Corrected run tạo v3 nhưng overwrite v2 | Historical evidence preservation FAIL |
| T80 | Report v2 tạo mới nhưng không link v1 | Versioned supersedes requirement FAIL |
| T81 | Business source version V1 được sửa hợp lệ thành V2 | Compare within proper as-of, không false error |
| T82 | Late data trong provisional report | Interpret via watermark/final policy, không auto incident |
| T83 | Stream không có authoritative expected count | Source frame UNKNOWN; không bịa 100% coverage |
| T84 | One source record có ba findings | affected record count vẫn 1 |
| T85 | Một dashboard workbook có nhiều pages | Audit metric/page scope, không whole report PASS |
| T86 | Một run có unknown evidence/integrity | Không gọi release-grade correction verified |
| T87 | Report bytes hết retention | REPLAY_LIMITED, không claim content exact verified |
| T88 | Alert chứa raw customer PII/recipient list | Privacy/security gate FAIL |
| T89 | Reported $500 delta bị gọi cash loss $500 | Incident narrative quality test FAIL |
| T90 | Report correction đã gửi nhưng recipient không ack | Reissue state != acknowledged; owner follow-up |

### 29.1. Ba mutation tests phải có trong CI

**Mutation missing + duplicate:** Một expected order mất, một order khác xuất hai lần. Tổng output rows **không đổi**, nhưng expected→actual missing và emission multiplicity phải FAIL.

**Mutation per-key amount swap:** Một order +10.000 cents, một order −10.000 cents; aggregate total **không đổi**, nhưng per-order fidelity phải FAIL.

**Mutation report double counting:** Giữ RPT-D08 delta20k, RPT-D09 delta30k, RPT-WEEK delta50k. Nếu aggregator incident trả `unique_source_delta_cents=100000`, test phải FAIL; expected **50.000 cents**.

### 29.2. Kiểm chính hệ thống đo phạm vi

Khi một query chỉ đếm `AUDITED` reports, nó có thể báo “100% đã kiểm” nếu **unassessed không có hàng** vì lỗi join. Dùng catalog làm denominator và **LEFT JOIN audit status**, không bắt đầu từ table findings. Tương tự, nếu một report version bị mất trong catalog, phát hiện bằng source scheduler/export logs hoặc version inventory; nếu không thể đối soát, trạng thái **CATALOG_COVERAGE_UNKNOWN**, không tự gán 0 missing reports.

## 30. Bài tập thực hành

### 30.1. Bài A — xác định đúng đối tượng cần đếm

1. Một incident có 14 published rows, 12 distinct order versions và 2 duplicated keys. Hãy nêu **ba metric** đang được đo và tại sao chúng không đồng nghĩa.
2. Mỗi source day có bốn orders với amounts 10.000, 20.000, 30.000 và 40.000 cents. Tính source total ba ngày, đúng đơn vị USD cents và USD.
3. Ngày 08 bị nhân order 02 hai lần, ngày 09 bị nhân order 03 hai lần. Tính unique reported overstatement hai ngày và tỷ lệ so với ba ngày source.
4. Tính tỷ lệ affected direct source order keys trong 12 keys và tỷ lệ extra output rows trong 14 rows. Vì sao không gọi chúng cùng một tỷ lệ lỗi?
5. Một order có ba findings gồm uniqueness, amount và consistency. Nên tính bao nhiêu affected orders và bao nhiêu findings?
6. Nếu một source order xuất bốn output rows, số duplicate logical groups và số extra rows là bao nhiêu?
7. Vì sao không dùng `COUNT(DISTINCT order_id)` làm phép duy nhất để xác nhận target đã giữ đúng one-row-per-order grain?
8. Một report tuần có ba input runs. Cần biết metadata nào để phân biệt **run đã dùng** với **run mới nhất sau correction**?

### 30.2. Bài B — SQL kiểm source và data scope

9. Viết PostgreSQL liệt kê expected source orders chưa có trong raw theo đúng `(batch_id,order_id,source_version_id)`.
10. Viết SQL tìm published rows không thuộc expected source manifest.
11. Viết SQL đếm duplicate published logical order keys theo run và emission multiplicity.
12. Viết SQL tính expected amount, published amount, delta theo run. Kết quả kỳ vọng?
13. Viết SQL liệt kê source order keys cần sửa trực tiếp trong RUN-08/RUN-09 kèm delta cents.
14. Viết SQL kiểm một batch có `declared_source_n` khác số bản kê expected IDs.
15. Một người đề xuất `SUM(DISTINCT amount_cents)` để chữa fan-out. Hãy đưa ra phản ví dụ.
16. Viết SQL corrected candidate tạo một row/order và thêm `shipment_n` mà không nhân amount; kỳ vọng mấy rows mỗi run?
17. Nếu RUN-08 có năm rows nhưng một order khác bị mất và một order hiện hai lần, phép kiểm nào bắt được dù total count trông có vẻ gần đúng?
18. Giải thích lý do kiểm **per-key amount** ngay cả khi source và target aggregate totals bằng nhau.

### 30.3. Bài C — phân loại report inventory

19. Liệt kê 7 report IDs, input runs, audit state và publication state của fixture.
20. Trong số bảy artifacts, bao nhiêu **confirmed incorrect**, **verified correct for audited metrics**, **unassessed**?
21. Tại sao RPT-COUNT08 có thể đúng dù đọc RUN-08 có duplicate published rows?
22. Vì sao không được tự gọi RPT-SALES08 và RPT-FEATURE09 là “cần sửa nội dung chắc chắn”?
23. Tính audit coverage trong catalog, nêu tử số/mẫu số.
24. Viết SQL liệt kê các báo cáo `CONFIRMED_INCORRECT` và hành động dựa trên `publication_state`.
25. RPT-D08 chênh +20.000 cents, RPT-D09 +30.000, RPT-WEEK +50.000. Nếu cộng tất cả ra +100.000, sai ở đâu?
26. Viết SQL tìm những reports có input run `RUN-08` và phân biệt phụ thuộc với confirmed incorrect.
27. Trong giả định catalog đủ bảy artifacts và hai bản audited-correct đủ metric scope, nêu cận số reports sai. Nếu catalog chưa đầy đủ thì sao?
28. Một workbook có ba sheets nhưng mới kiểm count sheet và thấy đúng. Có thể gọi toàn workbook “verified unaffected” không?

### 30.4. Bài D — phân phối, uncertainty và ước lượng

29. Bảng delivery cho hai reports sai có năm successful attempts. Có bao nhiêu distinct report–recipient pairs, distinct recipient identities, incorrect report artifacts đã được gửi?
30. RPT-WEEK gửi FINANCE hai lần do retry. Có cần gửi hai bản corrected report cho FINANCE không? Điều kiện nào có thể thay đổi quyết định này?
31. Delivery record trạng thái SUCCEEDED cho EXECUTIVE chứng minh những gì và chưa chứng minh những gì?
32. Vì sao số **three recipients** không phải số **three human decision-makers**?
33. Catalog có 7 artifacts, trong đó 3 confirmed wrong, 2 unassessed. Có thể viết “tối đa 5 reports sai trên toàn tổ chức” không? Vì sao?
34. Với catalog 500 artifacts, simple random sample 100 cho 12 incorrect, tính point estimate và nêu ít nhất ba điều kiện để ngoại suy hợp lệ.
35. Tại sao lấy mẫu chỉ từ những reports có cảnh báo bất thường không cho một error rate đại diện nếu không có phương pháp điều chỉnh?
36. Nếu một report cũ không còn bytes do retention, cách ghi kết luận và kế hoạch sửa như thế nào?

### 30.5. Bài E — khắc phục và truyền thông

37. Hãy liệt kê sự khác nhau giữa **corrected data runs**, **corrected report artifact versions** và **recipient delivery obligations** trong fixture.
38. RPT-D09 còn DRAFT nhưng sai; RPT-D08 đã SENT và sai. Hành động nào khác nhau?
39. Một stakeholder nói “đã mất $1.000 vì báo cáo ngày và tuần cộng lại”. Viết lại câu kết luận phù hợp với chứng cứ.
40. Tạo một báo cáo scope ngắn chứa số source keys/runs bị ảnh hưởng, báo cáo cần sửa/chưa kiểm, recipient observations, unknowns, owners và bước xác minh trước khi đóng sự cố.

## 31. Đáp án và giải thích

### 31.1. Đáp án A — câu 1–8

1. **Published rows=14** là số dòng emission ở output; **distinct order versions=12** là số khóa business/source trong các phiên đã kiểm; **duplicated logical keys=2** là hai khóa có multiplicity >1. Một logical source key có thể tạo nhiều rows, nên ba số không cùng đơn vị.
2. Mỗi ngày `10.000+20.000+30.000+40.000=100.000` USD cents (**$1.000**). Ba ngày có `300.000` USD cents = **$3.000**. Không trộn với shipment row count.
3. RUN-08 cộng dư **20.000 cents** và RUN-09 cộng dư **30.000 cents**. Tổng **50.000 USD cents=$500**. Tỷ lệ `50.000/300.000×100≈16,67%` theo source total ba ngày.
4. Tỷ lệ affected direct source keys `2/12≈16,67%`; tỷ lệ extra published rows `2/14≈14,29%`. Một số đo **nguồn có lỗi**, số kia đo **phần dòng output dư**; không suy cùng một tỷ lệ chất lượng.
5. **Một affected order**, **ba rule findings**. Một entity có thể cùng lúc vi phạm uniqueness, amount fidelity và consistency; không biến ba findings thành ba distinct orders.
6. **Một duplicate group**, **ba extra output rows** vì `COUNT(key)=4`, số extras=`4−1=3`. Nếu có hai group cùng bốn rows, mới có 2 groups và 6 extras.
7. `COUNT(DISTINCT order_id)=4` vẫn đúng khi một trong bốn orders bị nhân, published rows=5. Cần `GROUP BY logical key HAVING COUNT(*)>1`, expected/actual anti-joins và per-key data fidelity.
8. Cần **artifact ID/version, list exact input run IDs, source batch/versions, build/config, generated_as_of, report query/version, source snapshot, metric formula and filters**, không chỉ `latest`. Correction mới phải tạo report version mới và `supersedes` link.

### 31.2. Đáp án B — câu 9–18

9. Expected→raw anti-join:

```sql
SELECT
    e.batch_id,e.order_id,e.source_version_id
FROM dq_scope_expected_orders AS e
LEFT JOIN dq_scope_raw_orders AS o
  ON o.batch_id=e.batch_id
 AND o.order_id=e.order_id
 AND o.source_version_id=e.source_version_id
WHERE o.order_id IS NULL
ORDER BY e.batch_id,e.order_id;
```

**Kỳ vọng:** không có rows trong fixture. Nếu thiếu một source ID, không được lấy số output rows làm denominator thay manifest.

10. Published→expected anti-join:

```sql
SELECT DISTINCT
    p.run_id,p.order_id,p.source_version_id
FROM dq_scope_published_rows AS p
JOIN dq_scope_runs AS r ON r.run_id=p.run_id
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=r.batch_id
 AND e.order_id=p.order_id
 AND e.source_version_id=p.source_version_id
WHERE e.order_id IS NULL
ORDER BY p.run_id,p.order_id;
```

**Kỳ vọng:** 0 rows. Các key khác cùng amount vẫn là **unexpected**, không tự bù expected key khác bị thiếu.

11. Dùng logical grain thay vì total rows:

```sql
SELECT
    run_id,order_id,source_version_id,
    COUNT(*) AS emission_count
FROM dq_scope_published_rows
GROUP BY run_id,order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY run_id,order_id;
```

**Kỳ vọng:** RUN-08/O-20261208-02 và RUN-09/O-20261209-03, mỗi key có **2 emissions**.

12. Source và output phải tổng hợp **riêng trước khi join**:

```sql
WITH expected AS (
    SELECT
        r.run_id,
        SUM(o.amount_cents)::numeric AS source_cents
    FROM dq_scope_runs AS r
    JOIN dq_scope_raw_orders AS o
      ON o.batch_id=r.batch_id
    GROUP BY r.run_id
),
actual AS (
    SELECT
        run_id,
        SUM(amount_cents)::numeric AS output_cents
    FROM dq_scope_published_rows
    GROUP BY run_id
)
SELECT
    e.run_id,e.source_cents,a.output_cents,
    a.output_cents-e.source_cents AS delta_cents
FROM expected AS e
JOIN actual AS a ON a.run_id=e.run_id
ORDER BY e.run_id;
```

**Kỳ vọng:** RUN-07 `100000/100000/0`; RUN-08 `100000/120000/+20000`; RUN-09 `100000/130000/+30000`. Nếu actual run **không có hàng**, query `JOIN` này sẽ loại run đó; trong production phải dùng **LEFT JOIN expected→actual và explicit MISSING_RUN** thay vì coi missing là 0 hoặc PASS.

13. Tận dụng view audit:

```sql
SELECT
    run_id,order_id,source_version_id,
    expected_cents,published_cents,
    delta_cents,emission_n
FROM dq_scope_order_audit
WHERE run_id IN ('RUN-08','RUN-09')
  AND primary_audit_state<>'MATCH_METADATA_ONLY'
ORDER BY run_id,order_id;
```

**Kỳ vọng:** hai rows: RUN-08/O-20261208-02 delta +20.000, RUN-09/O-20261209-03 delta +30.000.

14. Manifest declared vs listed:

```sql
SELECT
    b.batch_id,
    b.declared_source_n,
    COUNT(e.order_id) AS listed_order_n
FROM dq_scope_batches AS b
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=b.batch_id
GROUP BY b.batch_id,b.declared_source_n
HAVING b.declared_source_n<>COUNT(e.order_id);
```

**Kỳ vọng:** 0 rows. Vẫn phải kiểm source manifest authority, vì cả declared và list có thể cùng sai nếu tạo từ actual received.

15. Hai source orders khác nhau cùng amount `10.000 cents`, đúng total `20.000`. `SUM(DISTINCT amount_cents)` trả `10.000`, xóa một giá trị hợp lệ vì **distinct theo value chứ không theo order key**. Dùng proper one-row-per-order transform và per-key checks.

16. Preaggregate shipments:

```sql
WITH s AS (
    SELECT
        batch_id,order_id,source_version_id,
        COUNT(*) AS shipment_n
    FROM dq_scope_shipments
    GROUP BY batch_id,order_id,source_version_id
)
SELECT
    r.run_id,o.order_id,o.source_version_id,
    o.amount_cents,
    COALESCE(s.shipment_n,0) AS shipment_n
FROM dq_scope_runs AS r
JOIN dq_scope_raw_orders AS o
  ON o.batch_id=r.batch_id
LEFT JOIN s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
ORDER BY r.run_id,o.order_id;
```

**Kỳ vọng:** **4 rows mỗi run**, **12 rows toàn fixture**, source total mỗi run **100.000 cents**; shipment counts bổ sung nhưng không nhân amount.

17. Cần so **expected source identity set→published logical set**, **published→expected** và **group multiplicity**. Nếu một missing và một duplicate bù tổng số rows, row count không đổi nhưng vẫn có **1 missing source key, 1 duplicate key group, 1 extra emission**. Đo theo đúng source/version/cutoff.
18. Hai orders có deltas `+10.000` và `−10.000` làm aggregate total bằng nhau, nhưng data **sai per-key**. Dashboard tổng chỉ là một phép kiểm; cần per-record amount/currency/customer/version fidelity và expected key coverage.

### 31.3. Đáp án C — câu 19–28

19. Danh mục:

| Report | Input runs | Audit | Publication |
| --- | --- | --- | --- |
| RPT-D07 | RUN-07 | VERIFIED_CORRECT | SENT |
| RPT-D08 | RUN-08 | CONFIRMED_INCORRECT | SENT |
| RPT-D09 | RUN-09 | CONFIRMED_INCORRECT | DRAFT |
| RPT-WEEK | RUN-07/08/09 | CONFIRMED_INCORRECT | SENT |
| RPT-COUNT08 | RUN-08 | VERIFIED_CORRECT **for distinct-count metric** | SENT |
| RPT-SALES08 | RUN-08 | UNASSESSED | PUBLISHED |
| RPT-FEATURE09 | RUN-09 | UNASSESSED | MATERIALIZED |

20. **3 confirmed incorrect**, **2 verified correct for audited metrics**, **2 unassessed potentially exposed**. Tổng 7 là catalog count, không là confirmed wrong count.
21. RUN-08 có 5 rows nhưng vẫn có **4 distinct order keys**. Báo cáo này dùng `DISTINCT_ORDER_COUNT`, nên kết quả **4** đúng theo nguồn, trong khi revenue `SUM` ở cùng run **sai**. Cần ghi metric scope, không phán cả workbook.
22. Vì mới có **lineage tới run lỗi**, chưa có verified observed content/metric semantics. Có thể chúng dùng field không bị ảnh hưởng hoặc có independent correction/filter; cũng có thể sai. Trạng thái đúng là **UNASSESSED_POTENTIALLY_EXPOSED**.
23. Đã audit 5 trên 7 artifacts: `5/7≈71,43%`. Không tính `3/5` như tỷ lệ lỗi toàn công ty khi audited set không được chọn ngẫu nhiên.
24. Có thể dùng:

```sql
SELECT
    report_id,publication_state,
    CASE publication_state
        WHEN 'SENT' THEN 'REBUILD_AND_REISSUE'
        WHEN 'DRAFT' THEN 'REBUILD_BEFORE_SEND'
        WHEN 'PUBLISHED' THEN 'REBUILD_AND_REPLACE'
        WHEN 'MATERIALIZED' THEN 'RECOMPUTE_AND_VERIFY'
    END AS corrective_action
FROM dq_scope_report_metric_audit
WHERE report_audit_state='CONFIRMED_INCORRECT'
ORDER BY report_id;
```

**Kỳ vọng:** RPT-D08/RPT-WEEK → reissue; RPT-D09 → rebuild before send. Các actions là **gợi ý theo policy**, không phải lệnh gửi hoặc cập nhật thật.
25. RPT-WEEK **đã bao gồm** deltas của hai ngày: 20.000+30.000=50.000 cents. Cộng thêm weekly 50.000 cho ra 100.000 cents **đếm lại cùng source facts hai lần**. Unique underlying report overstatement chỉ **50.000 cents=$500**; số khác chỉ có thể dùng nếu định nghĩa rõ metric “sum of displayed errors over artifacts”, không là cash loss.
26. Truy report lineage:

```sql
SELECT
    a.report_id,a.publication_state,
    m.report_audit_state
FROM dq_scope_report_inputs AS i
JOIN dq_scope_report_artifacts AS a
  ON a.report_id=i.report_id
JOIN dq_scope_report_metric_audit AS m
  ON m.report_id=a.report_id
WHERE i.run_id='RUN-08'
ORDER BY a.report_id;
```

**Kỳ vọng:** RPT-D08 **wrong**, RPT-WEEK **wrong**, RPT-COUNT08 **correct for audited metric**, RPT-SALES08 **unassessed**. Cùng dependency không đồng nghĩa cùng nội dung.
27. **3≤incorrect≤5** chỉ trong catalog bảy artifacts nếu hai bản verified correct đã phủ đủ metric scope và hai unassessed là phần còn lại. Nếu inventory thiếu file/export/cache, **không có cận trên toàn tổ chức từ bảy rows đó**.
28. Không. Một sheet count đúng chưa kiểm revenue, hidden formulas, charts, linked tables hay embedded extracts của workbook. Báo **VERIFIED_CORRECT_FOR_AUDITED_METRIC**, các sheet khác chưa kiểm là **scope limitation** hoặc separate audit tasks.

### 31.4. Đáp án D — câu 29–36

29. **5 successful delivery attempts**, **4 distinct report–recipient pairs**, **3 distinct recipient identities** (FINANCE, SALES, EXECUTIVE), **2 incorrect report artifacts đã có delivery events** (RPT-D08, RPT-WEEK).
30. Theo policy một corrected report version cần **một obligation cho FINANCE**, không tạo hai chỉ vì RPT-WEEK@v1 từng retry. Quyết định có thể khác nếu phải gửi tới **hai kênh/địa chỉ/nhóm pháp lý khác nhau** hoặc requirements riêng, nhưng cần explicit identifiers và quyền, không do số attempts mặc định.
31. `SUCCEEDED` chứng minh transport nhận/accept một bản gửi theo giả định log tin cậy, **không chứng minh recipient mở, xem nội dung, tiếp tục chuyển tiếp, chấp thuận hoặc ra business decision**. Cần open/read/audit/decision evidence.
32. Một recipient có thể là service account, mailing list hoặc shared folder; không có identity mapping và access logs tới từng human. Số người đã đọc và số quyết định vẫn **UNKNOWN**, không biến 3 thành 3.
33. Không. Cận trên 5 chỉ **có điều kiện trong catalog known complete**. Nếu có exports ngoài registry, số incorrect artifacts có thể lớn hơn 5; phải discovery và đánh dấu **outside_inventory_unknown**.
34. `\hat p=12/100=12%`, `\hat N=500×0.12=60` artifacts (point estimate). Cần **frame đủ 500 đúng versions, simple random selection thật, audit outcome đúng/same contract, không thiên lệch nonresponse/retention, sampling unit và dependence được xử lý**, và báo uncertainty thay vì tuyên chính xác 60.
35. Report có alert nhiều khả năng đã **được chọn vì rủi ro cao**, không phải ngẫu nhiên đại diện population. `12/100` chỉ mô tả alert-selected subsample; muốn ngoại suy phải có inclusion probabilities/weighting phù hợp hoặc dùng sampling mới.
36. Ghi `ARTIFACT_EVIDENCE_EXPIRED/REPLAY_LIMITED`, giữ known metadata hợp lệ và source-lineage risk, không tuyên exact content verified. Có thể kiểm surviving exports hoặc regenerate theo quyền/policy, nhưng **không** giả rằng bản tái dựng mới phản ánh chắc chắn bytes của phiên đã gửi cũ.

### 31.5. Đáp án E — câu 37–40

37. **Corrected data runs:** hai phiên thay RUN-08/09 v2 bằng v3 order-grain có kiểm source/amount/evidence. **Corrected report artifacts:** RPT-D08@v2, RPT-D09@v2, RPT-WEEK@v2 dùng exact corrected inputs, report query/version. **Delivery obligations:** bốn distinct bản corrected artifact–recipient pairs được quan sát ở hai phiên SENT, cộng recipients khác nếu discovery chứng minh. Ba loại **khác grain**.
38. RPT-D09 **DRAFT**: chặn gửi, regenerate v2, verify/approve trước phát hành; không thông báo thu hồi giả cho người chưa nhận. RPT-D08 **SENT**: bảo lưu v1 invalid, regenerate v2, verify/approve, reissue/notify recipients đã xác nhận, xử lý stale copies/ack.
39. Viết lại: **“Trong ba runs đã đối soát, doanh thu công bố bị cộng dư tổng cộng $500 so với source amount có cùng scope và USD cents. Chênh lệch này cũng xuất hiện trong các báo cáo ngày và tuần, nhưng không được cộng lặp thành $1.000; chưa có bằng chứng xác nhận bất kỳ tổn thất tiền mặt nào.”**
40. Một report đủ tối thiểu:

```text
Incident: INC-DQ-20261210-SCOPE
Data scope:
  3 source batches/run pairs audited
  12 expected source order versions; 14 published rows
  2 confirmed bad source keys in 2 bad runs
  underlying reported delta +50,000 USD cents

Artifact inventory (as-of fixture):
  7 catalog report versions
  3 confirmed incorrect
    RPT-D08 SENT; RPT-D09 DRAFT; RPT-WEEK SENT
  2 verified correct for audited metric scope
    RPT-D07; RPT-COUNT08
  2 unassessed potentially exposed
    RPT-SALES08; RPT-FEATURE09
  outside catalog: UNKNOWN

Observed distribution of confirmed wrong reports:
  5 successful delivery attempts
  4 distinct report-recipient pairs
  3 distinct recipient identities
  human readers/business decisions: UNKNOWN

Business/cash impact:
  reported metric discrepancy confirmed in fixture
  actual cash loss or double-charge: UNKNOWN

Action plan:
  fix RUN-08/09 as new approved versions
  rebuild & reissue RPT-D08/RPT-WEEK
  rebuild RPT-D09 before first send
  audit 2 unassessed dependencies
  verify caches/exports/recipients with owners

Required owners:
  data engineering, reporting owners,
  product/release owner, consumer owners,
  data steward, security/audit as appropriate

Closure evidence:
  corrected source-to-run key/amount checks
  approved artifact versions/supersedes links
  delivery/notification receipts
  known gaps and unresolved risk recorded
```

**Phạm vi của đáp án:** Đây là report minh họa dựa trên fixture. Trong môi trường thật cần actual source/report object versions, authority/approval, full log coverage, retained evidence và business impact confirmation. **Không ghi trạng thái “đã hoàn thành” cho các task mới chỉ có trong correction manifest.**

## 32. Checklist thực hiện trong một sự cố DATA_QUALITY

### 32.1. Xác định population và bằng chứng dữ liệu

- [ ] Định nghĩa rõ **source record grain** và **published logical row grain**.
- [ ] Có producer/source manifests đáng tin và expected keys/versions, không lấy data output làm oracle.
- [ ] Ghi source batch, tenant, source namespace, partition/event window và evaluation cutoff.
- [ ] Phân biệt **source delivery attempts** với distinct source records.
- [ ] Kiểm declared manifest count bằng danh sách expected IDs; kiểm authority/integrity độc lập.
- [ ] So **expected→raw** và **raw→expected** để không cho missing/extra keys bù tổng.
- [ ] So **expected→published** và **published→expected**, giữ bất kỳ unexpected source versions.
- [ ] Đếm **published rows, distinct source keys, duplicate groups, extra rows** riêng.
- [ ] Với một order có nhiều findings, đếm affected logical source key chỉ một lần.
- [ ] Kiểm **per-key amount/currency/customer/status/lineage**, không chỉ aggregate totals.
- [ ] Định nghĩa numeric units và accounting contract: USD cents, USD, tax, refunds, recognition day.
- [ ] Dùng `BIGINT/NUMERIC/BigDecimal` đúng precision và overflow policy, không dùng float cho money.
- [ ] Không dùng `SUM(DISTINCT amount)` hoặc `SELECT DISTINCT` để che fan-out/conflicting emissions.
- [ ] Phân biệt **confirmed wrong data** với **missing/unready data** và **measurement error**.
- [ ] Cố định rule/parser/reference/build versions và source snapshot khi đối soát.

### 32.2. Khoanh vùng runs, báo cáo và downstream

- [ ] Xác định **last-known-good**, **first-confirmed-bad**, **last-confirmed-bad** cùng evidence.
- [ ] Quét mọi runs trong deployment/risk window từ run registry có authority.
- [ ] Nếu run registry có gaps, báo **scope unknown**, không tự xác định cận trên.
- [ ] Tách **đã thực thi và đã publish** khỏi run mới chỉ scheduled/potentially at risk.
- [ ] Lập report artifact inventory theo **ID + version**, không theo filename/family đơn.
- [ ] Có direct và multi-hop lineage tới **exact input run IDs**, không dùng `latest`.
- [ ] Report input không được tính cùng source batch nhiều lần thiếu approved replay policy.
- [ ] Kiểm cả workbook sheets/pages/charts/hidden formulas/filters nếu muốn tuyên entire artifact verified.
- [ ] Phân loại **CONFIRMED_INCORRECT**, **VERIFIED_CORRECT_FOR_AUDITED_METRICS**, **UNASSESSED** và **UNKNOWN outside catalog**.
- [ ] Ghi **độ phủ audit trên toàn catalog**, không chỉ subset có findings.
- [ ] Nếu report metric đúng mặc dù upstream có lỗi, không tự lập content correction thiếu lý do.
- [ ] Nếu artifact unassessed, điều tra metric semantics và read bytes trước khi kết luận phải sửa.
- [ ] Có inventory exports/mail/BI/cache/feature/training datasets, không giới hạn report PDFs.
- [ ] Ghi completeness của report catalog và khả năng discovery đã được reviewer xác nhận hay chưa.

### 32.3. Định lượng và báo mức bất định

- [ ] Công bố từng số với **grain, unit, denominator, scope, as-of, method, evidence_ref**.
- [ ] Tính source-key impact, bad run count, extra emission rows và delta tách biệt.
- [ ] Không cộng delta của báo cáo ngày/tuần khi chúng cùng chứa underlying source facts.
- [ ] Nếu có multiple currencies, so từng currency hoặc theo approved FX snapshot.
- [ ] Nếu source total=0, relative delta là **N/A/undefined** theo policy; không chia 0.
- [ ] Dùng cận deterministic `confirmed ≤ possible ≤ confirmed + unassessed` **chỉ trong inventory đầy đủ có điều kiện**.
- [ ] Nếu catalog incomplete, đánh dấu upper bound toàn hệ thống **UNKNOWN**.
- [ ] Không ngoại suy tỷ lệ error từ nonrandom audited/alert-selected reports.
- [ ] Nếu dùng sampling, ghi frame, selection probabilities, strata, n, weights, nonresponse và uncertainty.
- [ ] Critical artifacts có thể cần census bất kể confidence interval tổng thể đẹp.
- [ ] Không dùng report metric overstatement làm actual cash/customer damage khi thiếu payment/settlement evidence.
- [ ] Severity theo criticality, actual/potential exposure, duration/deadline và reversibility.

### 32.4. Trạng thái phân phối và tác động người nhận

- [ ] Tách **DRAFT, SENT, PUBLISHED, MATERIALIZED** và version của từng artifact.
- [ ] Tách delivery attempts, distinct artifact-recipient pairs, recipient identities, human readers và business decisions.
- [ ] Khi có retry, một bản corrective version→recipient obligation không tự nhân đôi.
- [ ] Kiểm distribution logging coverage; thiếu log không mặc định không có người nhận.
- [ ] Với mailing list/shared recipients, không coi service ID là số người.
- [ ] Có owner và contact channel cho recipients/caches/exports cần reissue/invalidation.
- [ ] Report chưa gửi chỉ regenerate/approve trước send, không gửi “thu hồi” thiếu căn cứ.
- [ ] Report đã gửi sai cần correction notice/reissue theo policy, với receipt và instructions không dùng old version.
- [ ] Business consequence chỉ gọi **CONFIRMED** khi có decision/payment/settlement evidence.
- [ ] Notification không chứa PII/raw payload ngoài phạm vi quyền cho phép.

### 32.5. Kế hoạch khắc phục và xác minh khép kín

- [ ] Data-run fixes tạo **new version**, giữ bad run/version theo policy và audit.
- [ ] Sửa transform giữ đúng entity/order grain, preaggregate child tables trước parent join khi cần.
- [ ] Final sink có unique business key/idempotency và detect same-key content conflict.
- [ ] Correction run phải PASS source identity, per-key fidelity, aggregate, critical rules/evidence.
- [ ] Report correction version tham chiếu **đúng approved corrected inputs** và có `supersedes`.
- [ ] Report tuần/aggregate được regenerate khi input run đã đổi; không giả tự cập nhật PDF.
- [ ] Content audit của corrected report có metric semantics, output bytes/integrity và reviewer.
- [ ] Các task unassessed được xử lý theo evidence, không đóng giả thành content corrected.
- [ ] Reissue làm theo distinct approved recipients và có idempotency/receipt/acknowledgment.
- [ ] Caches/materializations/external copies được xử lý hoặc documented exceptions với owner.
- [ ] Lưu lịch sử nguồn sai, incident timeline, SLO breach và phiên đã thay thế.
- [ ] Đóng **source technical correction**, **report distribution correction** và **business remediation** theo các trạng thái riêng.
- [ ] Có regression test cố ý missing+duplicate, fan-out, per-key amount swap và report double count.
- [ ] Monitoring bắt duplicate groups, extra rows, per-key metrics, catalog audit coverage và stale evidence.
- [ ] Giữ privacy/retention/deletion policy cho raw, report bytes, delivery logs, backups và DLQ.
- [ ] Báo cáo cuối phân biệt **confirmed, verified correct, potential, unknown và unresolved** rõ ràng.

## 33. Ghi nhớ

**Ước lượng phạm vi dữ liệu cần sửa** phải bắt đầu từ **expected source identity và grain**, không từ số dòng output hoặc số findings. **Ước lượng báo cáo cần sửa** phải đi qua **versioned input lineage và phép kiểm nội dung thật của từng artifact**, không lấy mọi dependency làm confirmed incorrect. **Ước lượng phạm vi phân phối** dùng **distinct artifact-version→recipient obligations** cùng thông tin retry, không lấy số lần gửi làm số người đọc hoặc số quyết định đã bị ảnh hưởng.

Trong fixture của module **DATA_QUALITY**, ba runs có **12 source orders nhưng 14 published rows**, hai source keys trực tiếp bị nhân, **reported amount cao hơn $500** so với cùng nguồn **$3.000**. Một catalog bảy report artifacts có **3 confirmed incorrect**, **2 verified correct for audited metrics** và **2 unassessed**; hai trong ba report sai đã SENT, với **5 successful delivery attempts nhưng chỉ 4 distinct report–recipient pairs và 3 recipient identities**. Chênh lệch $500 xuất hiện lại trong báo cáo tuần nên **không được cộng lần nữa** thành $1.000 unique impact, và chưa có bằng chứng về thiệt hại tiền mặt hay quyết định downstream.

Một quy trình khắc phục đáng tin đi theo chuỗi **source manifest và dữ liệu có thẩm quyền → run-level/per-key reconciliation → time/version blast radius → artifact-level content audit → correction manifest theo trạng thái phát hành → new corrected runs và reports → thông báo/thu hồi/cập nhật bản sao downstream → xác minh, giữ audit trail và regression controls**. **Sự rõ ràng về điều đã kiểm, điều còn phải kiểm và điều chưa thể biết quan trọng hơn một con số “tổng báo cáo bị ảnh hưởng” không có mẫu số, ngữ nghĩa hay bằng chứng.**











