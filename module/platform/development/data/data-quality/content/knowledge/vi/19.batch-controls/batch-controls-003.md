# Đối soát số dòng, tổng kiểm soát và phân vùng dữ liệu

## 1. Vì sao hai bảng có cùng số dòng vẫn chưa chắc đối soát đúng?

Một pipeline thuộc **DATA_QUALITY** nhận sự kiện bán hàng POS theo ngày. Manifest của nguồn thông báo kỳ ngày **09/12/2026** phải có **12 giao dịch logic**, tổng số tiền **2.050 VND** (số tiền nhỏ chỉ nhằm minh họa cách tính). Khi kiểm tra sau ingestion, người vận hành thấy:

- Số **event ID phân biệt** đã nhận: **12** — có vẻ khớp 12 kỳ vọng.
- Số **receipt vật lý** trong broker: **14** — nhiều hơn 2.
- Hai event ID đã nhận là bản redelivery của những giao dịch đã có.
- Có **một sự kiện expected chưa nhận** và **một event ID không thuộc manifest**.
- Tổng tiền trên các event ID phân biệt đã nhận là **2.799**, không phải 2.050.

Nếu dashboard chỉ công bố `COUNT(DISTINCT event_id)=12` và đánh dấu xanh, batch sẽ được chứng nhận dù **thiếu dữ liệu đúng, thừa dữ liệu sai phạm vi và có sự kiện lặp ở transport**. Đối soát đúng phải tách các câu hỏi:

1. **Số dòng có khớp không?** Tính ở grain nào: receipt, logical event, bản ghi đã hợp lệ hay bản ghi published?
2. **Đúng những dòng cần có không?** Có missing/unexpected IDs, duplicate, conflicting revisions hoặc partition sai không?
3. **Các tổng kiểm soát có khớp không?** Tổng tiền, số lượng, debit/credit, số record theo trạng thái có đúng metric, sign, currency và cutoff?
4. **Đúng từng phân vùng không?** Có thiếu cả partition, misrouting, late data, chênh lệch bị các nhóm khác bù trừ?
5. **Có thể chứng minh và chạy lại không?** Có manifest độc lập, source/run version, watermark, outcome chi tiết và evidence?

Trong chương **Kiểm soát theo lô**, bài này tập trung vào ba lớp phép kiểm: **row count reconciliation**, **control totals reconciliation** và **partition-level reconciliation**. Chúng hỗ trợ các chiều chất lượng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; không thay thế các phép kiểm từng bản ghi hoặc rule khác.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **grain, expected population, batch boundary, event-time cutoff, nguồn dữ liệu và tính độc lập của manifest**.
2. Đối soát counts ở các lớp raw receipts → normalized logical events → validated → quarantined → accepted/published.
3. Tính **missing, unexpected, duplicate receipt surplus, matched coverage**, không nhầm số count bằng nhau với hai tập ID bằng nhau.
4. Đối soát **control totals** bằng `NUMERIC/DECIMAL`, có currency, sign, đơn vị, aggregation contract và tolerance rõ ràng.
5. Thiết kế **partition keys** và đối soát theo channel, source, date/tenant; phát hiện partition thiếu, dư, đổi chỗ hoặc hoàn tất muộn.
6. Triển khai kiểm tra tự chứa bằng **PostgreSQL** và bộ đối soát bằng **Java 17 BigDecimal**, rồi xây quality gates, dashboard, alert và quy trình replay.

## 2. Chốt hợp đồng batch trước khi kiểm tra bất kỳ phép cộng nào

Khái niệm “batch” phải có **cửa sổ và thành viên** được xác định, không phải đơn giản là “mọi hàng hiện đang có”.

### 2.1. Định nghĩa một batch kiểm soát

Trong bài, giả định:

| Thuộc tính | Giá trị bài thực hành | Điều bắt buộc trong production |
|---|---|---|
| `batch_id` | `POS-2026-12-09-A` | Định danh ổn định, unique theo source/tenant. |
| `source_system` | `POS` | Có chứng thực dữ liệu là từ nguồn nào. |
| `tenant_id` | `training` | Không gộp batch của tenant khác. |
| `business_date` | `2026-12-09` | Lịch nghiệp vụ và timezone rõ. |
| Grain | Một logical `SALE` event theo source event ID/version cuối hợp lệ tại cutoff. | Retry khác revision/CDC correction. |
| Currency | `VND` | Không cộng trực tiếp nhiều currency. |
| Amount | `gross_amount` thập phân, có nghĩa contract. | Không gộp gross với net/tax/discount. |
| Partition key | `(business_date, channel)`. | Không tạo partition theo thời điểm ingestion nếu KPI theo business date. |
| Expected population | 12 event IDs nguồn đã chốt. | Manifest độc lập và đã được xác nhận hoàn tất. |
| Cutoff | Snapshot nguồn đã đóng; giả lập tại một `knowledge_cutoff` cố định. | Có watermark, allowed lateness và version. |
| Chính sách | `batch_control_rule_version=v1`. | Ghi quy tắc count/sum/currency/sign/tolerance/partition. |

**Quan trọng:** `business_date` trong bài là ngày nghiệp vụ **được xác định theo timezone/hợp đồng nguồn**. Nếu ingest qua UTC, phải chuyển bằng timezone có hiệu lực và business calendar đúng; không tự `DATE(ingested_at)` làm khóa partition rồi coi đó là ngày bán hàng.

### 2.2. Những grain thường dễ bị trộn

| Grain | Một dòng nghĩa là gì? | Rủi ro nếu dùng nhầm |
|---|---|---|
| **Transport receipt** | Một lần broker/connector giao message. | Retry làm `COUNT(*)` tăng dù không có sự kiện nghiệp vụ mới. |
| **Logical source event** | Một sự kiện với ID/phiên bản được nguồn định nghĩa. | Nhầm CDC revisions hoặc payload conflict thành duplicate thuần. |
| **Validated event** | Logical event đủ điều kiện chấm kiểm soát. | Nếu chỉ đếm bản hợp lệ, lỗi bị loại sẽ biến mất khỏi expected population. |
| **Quarantined event** | Logical event chưa thể publish, có reason/evidence. | Không đếm vào accepted nhưng phải được accounted. |
| **Published business effect** | Giao dịch đã commit ở consumer đúng idempotency. | Không luôn tương đương một raw event nếu có correction/tombstone. |
| **Expected manifest member** | Event/partition nguồn bảo đảm phải xuất hiện. | Chỉ dựa vào observed không phát hiện toàn bộ nguồn mất. |

Một receipt lặp không tự là một giao dịch bán hàng trùng. Một source event có version 2 hợp lệ cũng không tự là transport retry của version 1. Với cùng `event_id` và cùng source version nhưng payload mâu thuẫn, cần **quarantine/conflict**, không lấy `MAX(amount)` hoặc `DISTINCT` để làm sạch chỉ số.

### 2.3. Định nghĩa ba mẫu số

- **Expected:** những event/batch/partition phải có theo nguồn có thẩm quyền, sau khi chốt `as_of`, SLA và applicability.
- **Observed logical:** những event IDs đã nhận và được phân giải identity (cả event ngoài manifest, nếu nhận được).
- **Evaluated/eligible:** những event đã đủ dữ liệu để kiểm tra một metric/rule cụ thể, với lý do loại trừ/phụ thuộc còn thiếu.

Nếu expected không có danh sách event IDs mà chỉ có `expected_count=12`, có thể kiểm tra **count difference** và **sum difference**, nhưng **không thể biết đích danh event nào thiếu**. Không tự tạo danh sách expected IDs từ observed rồi tuyên bố 100% coverage.

### 2.4. Manifest phải độc lập với dữ liệu đang cần đối soát

Manifest do producer/ledger/control plane xuất sau khi batch hoàn tất có thể chứa:

```text
manifest_id / manifest_version / source_system / tenant_id
business_date / batch_id / partition_key / schema_version
expected_logical_count / expected_total_amount / currency
expected_event_ids_ref (nếu có) / expected_sequence_ranges
source_snapshot_id / source_watermark / closed_at
producer_approval / checksum_spec_version / signature
```

Một manifest được tạo bằng `SELECT COUNT(*) FROM destination` sau ingestion có thể bị thiếu đúng cùng những dòng đích đang thiếu; so với nó thường **luôn khớp vô nghĩa**. Phải có **nguồn kiểm soát đủ độc lập**: manifest source, CDC high watermark, sổ cái/totals theo cut, hoặc hợp đồng partition riêng. Cần lưu cả provenance/approval của control totals để tránh producer phát control số sai rồi pipeline xác nhận sai theo.

## 3. Bộ dữ liệu minh họa: số dòng bằng nhau nhưng không phải cùng sự kiện

Batch kỳ vọng **12 logical events**, chia vào ba partition cùng business date `2026-12-09`, source POS, tenant training và currency VND.

### 3.1. Manifest chi tiết có thẩm quyền trong ví dụ

| Expected event | Channel (partition) | Expected amount (VND) |
|---|---|---:|
| e01 | WEB | 100 |
| e02 | WEB | 150 |
| e03 | WEB | 200 |
| e04 | WEB | 250 |
| e05 | APP | 120 |
| e06 | APP | 180 |
| e07 | APP | 220 |
| e08 | STORE | 80 |
| e09 | STORE | 130 |
| e10 | STORE | 170 |
| e11 | STORE | 200 |
| e12 | STORE | 250 |
| **Tổng** | | **2.050** |

Tổng theo partition:

| Partition | Expected count | Expected control total |
|---|---:|---:|
| WEB | 4 | 700 |
| APP | 3 | 520 |
| STORE | 5 | 830 |
| **Tổng** | **12** | **2.050** |

Ở bài toán thực, một manifest có thể chỉ lưu **counts/totals** theo partition, không chứa expected amount từng event. Bảng expected detail ở đây là **golden dataset phục vụ việc so khớp ID và tính toán kiểm chứng**, giả định nó được nguồn có thẩm quyền cung cấp độc lập.

### 3.2. Raw ingress có 14 receipts

| Receipt | Event ID | Channel | Amount | Giải thích |
|---|---|---|---:|---|
| r01 | e01 | WEB | 100 | Bản nhận đầu. |
| r02 | e02 | WEB | 150 | Bản nhận đầu. |
| r03 | e03 | WEB | 200 | Bản nhận đầu. |
| r04 | e04 | WEB | 250 | Bản nhận đầu. |
| r05 | e05 | APP | 120 | Bản nhận đầu. |
| r06 | e06 | APP | 180 | Bản nhận đầu. |
| r07 | e07 | APP | 220 | Bản nhận đầu. |
| r08 | e08 | STORE | 80 | Bản nhận đầu. |
| r09 | e09 | STORE | 130 | Bản nhận đầu. |
| r10 | e10 | STORE | 170 | Bản nhận đầu. |
| r11 | e11 | STORE | 200 | Bản nhận đầu. |
| r12 | e03 | WEB | 200 | **Transport redelivery** cùng version/payload e03. |
| r13 | e09 | STORE | 130 | **Transport redelivery** cùng version/payload e09. |
| r14 | e99 | STORE | 999 | **Unexpected event ID** ngoài manifest. |
| *Không nhận* | **e12** | STORE | **250 expected** | **Missing expected event**. |

Hai receipt r12/r13 được giả định đã đối chiếu **cùng source/version, canonical payload và chữ ký** với receipt gốc. Trong SQL/Java demo, ta dùng các giá trị thống nhất để nhận diện. Không được coi mọi dòng cùng ID là retry khi payload/version mâu thuẫn.

### 3.3. Bốn con số “tổng số dòng” khác nhau

```text
Expected logical events:                12   (e01..e12)
Physical ingress receipts:              14   (r01..r14)
Distinct received logical event IDs:    12   (e01..e11, e99)
Matched expected event IDs:             11   (e01..e11)
Missing expected event IDs:              1   (e12)
Unexpected event IDs:                    1   (e99)
Verified duplicate receipt surplus:     2   (r12,r13)
```

Số expected **12** bằng distinct observed **12**, nhưng **hai tập ID không bằng nhau**:

\[
E=\{e01,e02,\ldots,e12\},\quad
O=\{e01,e02,\ldots,e11,e99\}.
\]

\[
|E|=|O|=12,\quad |E\cap O|=11,\quad
|E\setminus O|=|O\setminus E|=1.
\]

**Do đó `|E|=|O|` không suy ra `E=O`.** Cả missing và unexpected có thể bù trừ về count, kể cả khi đối soát **theo partition**.

### 3.4. Tổng kiểm soát theo những population khác nhau

| Population | Công thức | Tổng amount |
|---|---|---:|
| **Expected authoritative** | WEB 700 + APP 520 + STORE 830 | **2.050** |
| **Matched expected IDs, deduped** | e01–e11 | **1.800** |
| **Distinct received IDs, gồm e99** | e01–e11 + 999 | **2.799** |
| **Tất cả physical receipts** | 1.800 + 200 (r12) + 130 (r13) + 999 | **3.129** |

Chênh lệch:

\[
\Delta_{\text{matched}}=1800-2050=\boxed{-250}
\]

vì còn thiếu expected e12 amount 250.

\[
\Delta_{\text{distinct observed}}=2799-2050
=999-250=\boxed{+749}.
\]

\[
\Delta_{\text{raw receipts}}=3129-2050
=999+200+130-250=\boxed{+1079}.
\]

**Không** công bố `3.129` là “doanh số nhận được” vì nó cộng redelivery; **không** công bố `2.799` là “doanh số đúng trong batch” vì nó gồm e99 ngoài phạm vi. `1.800` chỉ là tổng đã khớp hiện tại, chưa đủ 12 expected events nên cũng **không phải** tổng cuối của batch.

### 3.5. Vì sao phân vùng STORE đặc biệt dễ gây kết luận sai?

| Channel | Expected count / sum | Observed unique count / sum | Matched IDs count / sum | Missing / unexpected |
|---|---|---|---|---|
| WEB | 4 / 700 | 4 / 700 | 4 / 700 | 0 / 0 |
| APP | 3 / 520 | 3 / 520 | 3 / 520 | 0 / 0 |
| STORE | **5 / 830** | **5 / 1.579** | **4 / 580** | **1 / 1** |
| **Tổng** | **12 / 2.050** | **12 / 2.799** | **11 / 1.800** | **1 / 1** |

Trong partition STORE, **observed unique count = expected count = 5** vì e99 bù e12. Ngay cả kiểm tra `COUNT(DISTINCT event_id)` theo từng partition cũng có thể **PASS sai** nếu không kiểm tra set membership/sequence/manifest. Tổng amount lộ ra sai lệch +749 nhưng vẫn chưa giải thích riêng được thiếu e12 và thừa e99; cần cả **count, control totals và ID reconciliation**.

## 4. Đối soát số dòng: đếm gì, vào lúc nào, theo trạng thái nào?

### 4.1. Công thức cơ bản theo tập sự kiện

Với `E` là expected IDs, `O` là observed logical IDs tại cutoff:

\[
\mathrm{Matched}=|E\cap O|,\qquad
\mathrm{Missing}=|E\setminus O|,\qquad
\mathrm{Unexpected}=|O\setminus E|.
\]

\[
\mathrm{Observed}= \mathrm{Matched}+\mathrm{Unexpected},
\quad
\mathrm{Expected}= \mathrm{Matched}+\mathrm{Missing}.
\]

Do đó:

\[
\mathrm{Observed}-\mathrm{Expected}
=\mathrm{Unexpected}-\mathrm{Missing}.
\]

Trong ví dụ `12-12=1-1=0`. Phương trình chứng minh vì sao **net count difference bằng 0** có thể che hai sai lệch trái dấu.

**Matched coverage**:

\[
\mathrm{MatchedCoverage}
=\frac{|E\cap O|}{|E|}
=11/12\approx\boxed{91{,}67\%}.
\]

**Unexpected rate trên observed unique**:

\[
\mathrm{UnexpectedRate}=1/12\approx8{,}33\%.
\]

**Verified transport redelivery surplus rate**:

\[
\mathrm{RedeliverySurplusRate}
=\frac{14-12}{14}
=2/14\approx14{,}29\%.
\]

Ba mẫu số **khác nhau** và không thay thế được nhau. Khi có conflicting payload, không được tính tất cả receipt dư là **verified redelivery**; phải tách `same-key-conflict` khỏi retry đã xác minh.

### 4.2. Đếm và giữ lại các trạng thái downstream

Một pipeline thực có thể tiếp tục phân loại các event đã nhận thành:

- `ACCEPTED`: đủ quy tắc và được chấp nhận cho phạm vi consumer.
- `QUARANTINED`: bị cách ly do lỗi hợp đồng/identity/security.
- `RETRY_SCHEDULED`: phụ thuộc tạm thời chưa sẵn sàng.
- `REVIEW_PENDING`: cần quyết định nghiệp vụ.
- `NOT_EVALUATED`: chưa thể đánh giá một rule cụ thể.
- `UNEXPECTED`: đã nhận nhưng ngoài manifest/partition, cần reconcile.

Không suy `Matched=Accepted`. Một event expected đã nhận đúng ID nhưng amount vi phạm validity vẫn **MATCHED ở cấp presence**, đồng thời **FAIL một rule chất lượng** và có thể **QUARANTINED**. Các chiều chất lượng này phải độc lập.

Đối với một **ảnh chụp trạng thái nhất quán**, có thể áp bất biến:

\[
\mathrm{ReceivedLogicalEvents}
=\mathrm{Accepted}+\mathrm{Quarantined}
+\mathrm{RetryPending}+\mathrm{ReviewPending}
+\mathrm{OtherExplicitStates}
\]

**chỉ nếu** các trạng thái là phân hoạch, mỗi event có đúng một current disposition và snapshot được chốt tại cùng cutoff. Không cộng số attempts lịch sử hay trạng thái ban đầu với trạng thái hiện tại.

### 4.3. Hệ thống có thể thiếu cả một partition

Nếu expected có partition `(date=2026-12-09,channel=APP)` với 3 events nhưng connector không đọc partition này, một truy vấn chỉ `GROUP BY channel` trên bảng observed sẽ **không có dòng APP**, chứ không trả count 0. Hãy tạo **partition universe từ manifest**, rồi `LEFT JOIN` vào observed counts, `COALESCE(count,0)` trong metric. **Không sinh manifest từ observed** vì partition mất hoàn toàn sẽ không xuất hiện trong mẫu số.

### 4.4. Có thể không đủ thông tin để xác minh ID

Một số nguồn chỉ cung cấp counts per partition. Khi đó:

1. Chứng nhận được **counts/totals theo partition** trong phạm vi có bằng chứng.
2. Không được tuyên bố **ID-level completeness** nếu manifest không có IDs, sequence bounds hay nguồn đối soát độc lập.
3. Có thể dùng sequence gaps hoặc CDC offsets để phát hiện thiếu nếu contract bảo đảm sequence liên tục; biết rõ trường hợp gap hợp lệ.
4. Ghi `control_check_type=COUNT_ONLY/TOTAL_ONLY/KEY_SET` và `evidence_scope`.
5. Nếu rủi ro cao, yêu cầu producer bổ sung ID manifest hoặc đối soát sổ nguồn.

## 5. Tổng kiểm soát: đo giá trị, không chỉ đếm dòng

**Control total** là phép tổng hợp có định nghĩa, được nguồn và đích tính trên **cùng population, cùng đơn vị, cùng thời điểm và cùng quy tắc**. Một control total không nhất thiết là SUM tiền; tùy data product có thể dùng:

- `SUM(gross_amount)`, `SUM(net_amount)`, `SUM(quantity)` theo currency và event type;
- Số `DISTINCT order_id` và số receipt sau khi loại retry đã xác minh;
- Số `DELETE/INSERT/UPDATE` theo CDC operation;
- Số bản ghi bị quarantine/review, số khóa ngoài không khớp;
- `MIN/MAX(event_time)`, watermark, sequence lower/upper;
- Tổng debit/credit theo hệ thống sổ kép **với dấu đúng**, trong cùng phạm vi kế toán;
- **Hash/digest có contract** để so sánh tập giá trị/manifest ở cấp record; không nhầm hash cộng thô với bảo đảm không thể có xung đột.

### 5.1. Định nghĩa mẫu số, đơn vị và dấu trước khi SUM

Trước khi đối soát amount phải chốt:

| Kiểm tra | Ví dụ | Rủi ro nếu bỏ qua |
|---|---|---|
| Cột cụ thể | `gross_amount`, không phải `net_amount`. | Hai tổng cùng là “doanh số” nhưng khác ý nghĩa. |
| Currency | VND so với VND. | 100 USD + 100 VND không phải 200 VND. |
| Đơn vị scale | Đồng, nghìn đồng, cents hay fixed decimal. | Chênh lệch 1.000 lần dù số dòng khớp. |
| Dấu và event type | SALE dương, REFUND theo contract có dấu riêng. | Tự `ABS(refund)` làm sai doanh thu thuần. |
| Giá trị thiếu | `amount IS NULL` là thiếu eligible input. | `SUM` bỏ NULL âm thầm, tạo totals “có vẻ đúng”. |
| Rounding | Quy tắc làm tròn ở cấp record hay sau SUM. | Hai phía có thể lệch vài đơn vị do chính sách khác nhau. |
| Grain | Một logical event và đúng source version. | Retry/CDC làm tổng bị nhân đôi. |
| Event scope | Chỉ những event trong batch, timezone, cutoff đã chốt. | Lẫn ngày, batch và late corrections. |

Với PostgreSQL dùng `NUMERIC`; với Java dùng `BigDecimal`. **Không dùng floating-point binary** làm loại lưu tiền rồi so exact equality, vì sai số biểu diễn có thể làm kết quả đối soát thay đổi. Cần phân biệt **tolerance được duyệt** (ví dụ do rounding) với việc lấy một số bất kỳ để bỏ qua bất nhất.

### 5.2. Số đếm đúng nhưng amount sai

Trong ví dụ, distinct observed count bằng expected count (12), nhưng tổng:

\[
\Delta_{\mathrm{amount}}=2.799-2.050=+749.
\]

Ở STORE:

\[
\Delta_{\mathrm{STORE}}=1.579-830=+749.
\]

Nếu chỉ nhìn `SUM(amount)` raw receipts:

\[
3.129-2.050=+1.079.
\]

**Đừng “cân” chênh lệch bằng cách bỏ tùy tiện e99** và tuyên bố batch PASS. Sau khi tách e99, matched amount còn 1.800, vẫn thiếu e12 amount 250. Cần có cả **số và danh sách phần missing/unexpected**, không chỉ net delta.

### 5.3. Tổng bằng nhau cũng không chứng minh từng bản ghi đúng

Giả sử không có vấn đề missing/extra, nhưng ở partition APP:

| Event | Amount expected | Amount observed | Sai lệch |
|---|---:|---:|---:|
| e05 | 120 | 130 | +10 |
| e06 | 180 | 170 | −10 |
| e07 | 220 | 220 | 0 |
| **Tổng** | **520** | **520** | **0** |

`COUNT` đều bằng 3; `SUM` đều bằng 520. Nhưng **hai trong ba bản ghi sai giá trị** nếu manifest amounts là nguồn có thẩm quyền. Hai sai lệch **bù trừ**, nên không thể kết luận `ACCURACY_PASS` từ control totals. Cần thêm:

- So khớp `(event_id, version, amount)` ở cấp record.
- `SUM(ABS(observed_amount-expected_amount))` trên các ID matched, ở đây bằng **20**.
- Số mismatched rows: **2**.
- Bằng chứng nguồn, tolerance theo giá trị/currency và logic correction.

**Lưu ý:** tổng sai lệch tuyệt đối chỉ có nghĩa khi có reference amount từng event tương thích; không giả tạo reference per-ID nếu manifest chỉ có tổng partition.

### 5.4. Dùng hash để đối soát cần contract chặt

Một số pipeline dùng `CRC`/checksum/hash của nội dung. Không nên chỉ cộng các hash rows rồi coi hai tập bằng nhau là tuyệt đối giống nhau. Cần:

1. **Canonical serialization** rõ thứ tự trường, dấu phân cách/length prefix, Unicode normalization, NULL, decimal scale và timezone.
2. **Ordering** cố định theo khóa/sequence nếu tính một digest cho cả batch; hai bên phải cùng chuẩn.
3. **Algorithm và version** được chốt (ví dụ SHA-256) và lưu cùng run.
4. **Population** đã dedupe/revision đúng và không chứa extra/missing không được khai báo.
5. Xem digest là **control bổ trợ có xác suất va chạm rất thấp**, không phải bằng chứng duy nhất về mọi chiều chất lượng.

Nếu nguồn chỉ cung cấp `SUM(amount)`, không được mô tả phép kiểm như “đã xác nhận tất cả record values”. **Control total reconciliation = kiểm soát tổng theo contract; record-level accuracy = mục tiêu kiểm tra khác**.

### 5.5. Tolerance phải có phạm vi và lý do

Có thể dùng:

\[
\mathrm{AbsoluteDelta}
=|\mathrm{ObservedTotal}-\mathrm{ExpectedTotal}|.
\]

\[
\mathrm{RelativeDelta}
=\frac{|\mathrm{ObservedTotal}-\mathrm{ExpectedTotal}|}
{|\mathrm{ExpectedTotal}|}
\]

**chỉ khi mẫu số khác 0 và phù hợp nghiệp vụ**. Với expected total = 0, relative delta không xác định; không tự chia cho 1 rồi gọi đó là tỷ lệ sai lệch. Với tổng kế toán âm/dương triệt tiêu, relative delta cũng có thể thiếu ý nghĩa; cần kiểm tra gross debit/credit hoặc tổng trị tuyệt đối bên cạnh net total.

Gate ví dụ:

```text
amount_control_pass =
    expected_total is valid
    AND observed_total is valid
    AND expected_currency = observed_currency
    AND abs(observed_total - expected_total) <= approved_tolerance
```

**Không để tolerance 10 đơn vị cho phép hai event sai +10 và −10 vượt qua record-level checks.** Control total PASS chỉ là một kết quả riêng, không ghi đè FAIL của các rule chính xác/nhất quán khác.

## 6. Phân vùng dữ liệu: kiểm soát đến mức nào để không che lỗi?

### 6.1. Partition key từ business contract

Ví dụ phân vùng theo:

```text
(source_system='POS',
 tenant_id='training',
 business_date='2026-12-09',
 channel IN ('WEB','APP','STORE'),
 event_type='SALE',
 currency='VND')
```

Nếu một dashboard chỉ đếm theo `ingest_date`, sự kiện 23:59 ngày 09/12 gửi muộn sau nửa đêm có thể rơi vào ingest partition ngày 10/12, làm batch 09/12 thiếu và batch 10/12 thừa. Không đồng nhất event time, business time và ingestion time.

**Partition** có thể là thư mục/file, Kafka topic-partition, database shard, hoặc nhóm logic do manifest định nghĩa. Trong bài ta dùng **logical partition key**, không giả định luôn tương ứng một physical directory.

### 6.2. Khóa phân vùng phải ổn định và có version

Khi producer đổi channel `APP` thành `MOBILE_APP`:

- Nếu đổi tên theo taxonomy được duyệt, so trên mapping chung `taxonomy_version`.
- Nếu thực sự mở kênh mới, tạo partition mới có effective date và expected controls rõ.
- Nếu raw channel sai không khớp taxonomy, quarantine/flag unknown; không tự gom vào `OTHER` chỉ để tổng count khớp.
- Nếu cùng event ID đột nhiên chuyển partition giữa hai lần nhận cùng version, đánh identity/partition conflict trước khi đếm.

Một bản ghi **misrouted** từ STORE sang WEB có thể làm tổng batch count và sum **không đổi** nhưng từng partition sai. Nếu đồng thời hai event đổi chỗ và có cùng amount, ngay cả counts/sums từng partition cũng có thể bằng nhau: chỉ **event/partition membership** hoặc detail digest được định nghĩa đúng mới phát hiện.

### 6.3. Tạo partition universe từ expected manifest

Giả sử manifest kỳ vọng ba partition WEB, APP và STORE. Để tìm partition vắng hẳn:

```text
Expected partition universe: WEB, APP, STORE
Observed partition universe: WEB, STORE
Required reconciliation output: WEB, APP(count=0), STORE
```

Thực hiện `LEFT JOIN` từ expected universe để APP vẫn tồn tại trong kết quả với `observed_n=0`. Nếu muốn phát hiện **partition ngoài manifest**, cần thêm anti-join observed→expected, hoặc dùng `FULL OUTER JOIN` qua partition universe. Không chỉ dùng expected LEFT JOIN rồi bỏ qua source partition mới không hợp lệ.

### 6.4. Partition bị “bù trừ” có thể trông đạt

Trong ví dụ STORE:

```text
expected_count:        5
observed_unique_count: 5
matched_expected_ids:  4
missing_expected_ids:  1  (e12)
unexpected_ids:        1  (e99)
expected_amount:       830
observed_unique_amount:1579
matched_amount:        580
```

Nếu chỉ thấy expected=5 và actual=5 sẽ đánh PASS sai. Đúng hơn phải báo:

- `PARTITION_COUNT_MATCH = true` (chỉ phép so count).
- `PARTITION_KEY_SET_MATCH = false`.
- `PARTITION_TOTAL_MATCH = false`.
- `BATCH_READY_FOR_CERTIFICATION = false`.

**Một control PASS không có nghĩa mọi controls đều PASS**. Trạng thái tổng phải theo gate có contract và severity.

## 7. Thời gian chốt batch, dữ liệu đến muộn và correction

### 7.1. Ba mốc thời gian khác nhau

| Mốc | Ý nghĩa | Dùng để |
|---|---|---|
| `event_at` / business time | Giao dịch xảy ra khi nào theo nguồn. | Chọn business-date partition. |
| `ingested_at` | Broker/pipeline nhận được lúc nào. | Đo độ trễ, retry và freshness. |
| `knowledge_cutoff` / `as_of` | Tập thông tin nào được phép biết khi chấm batch. | Chạy lại đúng cùng kết quả, không đọc “tương lai”. |

Cần thêm `source_watermark`/`manifest_closed_at` cho biết producer đã phát đủ các event dự kiến trong khoảng nào; `allowed_lateness` quy định mức trễ được chấp nhận. Một partition chưa qua watermark chỉ nên là `NOT_EVALUATED/IN_PROGRESS` đối với **final completeness**, thay vì tự `PASS` hoặc `FAIL` trước hạn.

### 7.2. State machine của một batch

```mermaid
stateDiagram-v2
    [*] --> EXPECTED
    EXPECTED --> RECEIVING: Manifest created
    RECEIVING --> WAITING_FOR_WATERMARK: Ingestion active
    WAITING_FOR_WATERMARK --> CLOSED: Source watermark / cutoff
    CLOSED --> RECONCILING: Snapshot frozen
    RECONCILING --> RECONCILED_PASS: All required controls pass
    RECONCILING --> RECONCILED_FAIL: Required controls fail
    RECONCILING --> NOT_EVALUATED: Missing reference/config/evidence
    RECONCILED_FAIL --> CORRECTION_PENDING: Producer fix / backfill
    CORRECTION_PENDING --> REEVALUATING: New run/version
    REEVALUATING --> RECONCILED_PASS: New controls pass
    REEVALUATING --> RECONCILED_FAIL: Still mismatched
    RECONCILED_PASS --> [*]
```

**Đây là logic cho các phiên bản đánh giá**, không yêu cầu ghi đè bản `RECONCILED_FAIL` cũ. Một batch có thể có version đánh giá đầu `FAIL` vì thiếu e12 và version mới `PASS` sau khi nguồn bổ sung đúng e12 và xử lý e99. Phải giữ cả hai và liên kết `replay_parent_run`/`comparison_version`.

### 7.3. Không vì “đến muộn” mà bỏ lỗi khỏi chất lượng

Khi e12 đến sau cutoff:

1. Ghi raw receipt và source version theo thời điểm thực nhận.
2. Tìm đúng business partition `2026-12-09/STORE` thay vì tự đẩy vào kỳ ngày nhận.
3. Kiểm tra ID/version, amount, currency, schema, uniqueness và security như các event khác.
4. Nếu policy cho phép correction sau khi batch được đóng, tạo **reconciliation run mới**, không thay lịch sử cũ.
5. Đối chiếu expected và received **theo cutoff mới**; xử lý e99 ngoài manifest, không chỉ lấp thiếu e12 là xong.
6. Thông báo downstream nếu một bản dữ liệu tạm đã publish cần backfill/retraction.

Với batch chưa tới SLA, có thể ghi `CHECK_PENDING_WATERMARK`. Sau SLA, thiếu partition/các event nên phát `SOURCE_PRESENCE_FAIL` nếu có đủ expected evidence, thay vì để pending vô thời hạn.

### 7.4. CDC và nhiều phiên bản event

Một nguồn có `INSERT/UPDATE/DELETE` có thể gửi nhiều change events cùng business key. Cần chốt **đơn vị đếm**:

- **Change-event count:** mỗi operation trong CDC stream là một event có sequence/offset; kiểm soát log completeness.
- **Current-state row count:** chỉ các row còn hiệu lực ở snapshot cuối theo version và tombstone; kiểm soát bảng đích.
- **Transaction/order count:** số giao dịch logic nghiệp vụ; revision/correction không tự tăng count.

Nếu đếm `INSERT + UPDATE` thành hai order nhưng manifest đếm một order, reconciliation sẽ FAIL giả. Nếu xóa tombstone để “khớp SUM” có thể làm current snapshot mất trạng thái DELETE. Phải version hóa `operation_semantics`, `snapshot_mode` và rule chọn representative, không so các grain khác nhau.

## 8. PostgreSQL: đối soát counts, sums, missing, unexpected ở từng partition

Truy vấn dưới đây **tự chứa và có thể chạy trực tiếp trên PostgreSQL**, không phụ thuộc bảng production. `expected` là manifest chi tiết của bài học; `raw_receipts` là 14 message lần nhận thực tế. Cùng source/tenant/batch/date, version `v1` và currency VND như đã chốt.

### 8.1. Truy vấn tự chứa

```sql
WITH
expected(event_id, channel, amount, currency) AS (
    VALUES
        ('e01'::text,'WEB'::text,100::numeric,'VND'::text),
        ('e02','WEB',150,'VND'),
        ('e03','WEB',200,'VND'),
        ('e04','WEB',250,'VND'),
        ('e05','APP',120,'VND'),
        ('e06','APP',180,'VND'),
        ('e07','APP',220,'VND'),
        ('e08','STORE',80,'VND'),
        ('e09','STORE',130,'VND'),
        ('e10','STORE',170,'VND'),
        ('e11','STORE',200,'VND'),
        ('e12','STORE',250,'VND')
),
raw_receipts(
    receipt_id, event_id, channel, amount,
    currency, source_version, payload_sig
) AS (
    VALUES
        ('r01'::text,'e01'::text,'WEB'::text,100::numeric,
         'VND'::text,'v1'::text,'sig01'::text),
        ('r02','e02','WEB',150,'VND','v1','sig02'),
        ('r03','e03','WEB',200,'VND','v1','sig03'),
        ('r04','e04','WEB',250,'VND','v1','sig04'),
        ('r05','e05','APP',120,'VND','v1','sig05'),
        ('r06','e06','APP',180,'VND','v1','sig06'),
        ('r07','e07','APP',220,'VND','v1','sig07'),
        ('r08','e08','STORE',80,'VND','v1','sig08'),
        ('r09','e09','STORE',130,'VND','v1','sig09'),
        ('r10','e10','STORE',170,'VND','v1','sig10'),
        ('r11','e11','STORE',200,'VND','v1','sig11'),
        ('r12','e03','WEB',200,'VND','v1','sig03'),
        ('r13','e09','STORE',130,'VND','v1','sig09'),
        ('r14','e99','STORE',999,'VND','v1','sig99')
),
receipt_profile AS (
    SELECT
        event_id,
        COUNT(*) AS receipt_n,
        COUNT(DISTINCT (
            channel, amount, currency, source_version, payload_sig
        )) AS payload_variants,
        MIN(receipt_id) AS representative_receipt
    FROM raw_receipts
    GROUP BY event_id
),
canonical AS (
    -- Chọn một representative CHỈ khi các receipts của cùng ID
    -- có cùng version, payload và các thuộc tính điều khiển.
    -- Conflict phải được gắn cờ qua receipt_profile; không bỏ im lặng.
    SELECT
        r.event_id, r.channel, r.amount,
        r.currency, r.source_version
    FROM raw_receipts AS r
    JOIN receipt_profile AS p
      ON p.event_id = r.event_id
     AND p.representative_receipt = r.receipt_id
    WHERE p.payload_variants = 1
),
partition_universe AS (
    SELECT channel FROM expected
    UNION
    SELECT channel FROM canonical
),
expected_partitions AS (
    SELECT channel, COUNT(*) AS expected_n,
           SUM(amount) AS expected_amount
    FROM expected
    GROUP BY channel
),
observed_partitions AS (
    SELECT channel, COUNT(*) AS observed_unique_n,
           SUM(amount) AS observed_unique_amount
    FROM canonical
    GROUP BY channel
),
matched_partitions AS (
    -- So cả event ID và partition assignment.
    SELECT e.channel, COUNT(*) AS matched_n,
           SUM(a.amount) AS matched_observed_amount
    FROM expected AS e
    JOIN canonical AS a
      ON a.event_id = e.event_id
     AND a.channel = e.channel
    GROUP BY e.channel
),
missing_partitions AS (
    SELECT e.channel, COUNT(*) AS missing_in_partition_n
    FROM expected AS e
    LEFT JOIN canonical AS a
      ON a.event_id = e.event_id
     AND a.channel = e.channel
    WHERE a.event_id IS NULL
    GROUP BY e.channel
),
unexpected_partitions AS (
    SELECT a.channel, COUNT(*) AS unexpected_in_partition_n
    FROM canonical AS a
    LEFT JOIN expected AS e
      ON e.event_id = a.event_id
     AND e.channel = a.channel
    WHERE e.event_id IS NULL
    GROUP BY a.channel
),
partition_result AS (
    SELECT
        u.channel,
        COALESCE(e.expected_n, 0) AS expected_n,
        COALESCE(o.observed_unique_n, 0) AS observed_unique_n,
        COALESCE(m.matched_n, 0) AS matched_n,
        COALESCE(x.missing_in_partition_n, 0)
            AS missing_in_partition_n,
        COALESCE(y.unexpected_in_partition_n, 0)
            AS unexpected_in_partition_n,
        COALESCE(e.expected_amount, 0::numeric)
            AS expected_amount,
        COALESCE(o.observed_unique_amount, 0::numeric)
            AS observed_unique_amount,
        COALESCE(m.matched_observed_amount, 0::numeric)
            AS matched_amount
    FROM partition_universe AS u
    LEFT JOIN expected_partitions AS e
      ON e.channel = u.channel
    LEFT JOIN observed_partitions AS o
      ON o.channel = u.channel
    LEFT JOIN matched_partitions AS m
      ON m.channel = u.channel
    LEFT JOIN missing_partitions AS x
      ON x.channel = u.channel
    LEFT JOIN unexpected_partitions AS y
      ON y.channel = u.channel
),
preflight AS (
    SELECT
        COUNT(*) FILTER (
            WHERE payload_variants > 1
        ) AS conflicting_event_ids,
        SUM(receipt_n) AS raw_receipts,
        SUM(receipt_n - 1) FILTER (
            WHERE payload_variants = 1
        ) AS verified_redelivery_surplus
    FROM receipt_profile
)
SELECT
    CASE WHEN GROUPING(p.channel) = 1
         THEN '__ALL__' ELSE p.channel END AS partition_name,
    SUM(p.expected_n) AS expected_n,
    SUM(p.observed_unique_n) AS observed_unique_n,
    SUM(p.matched_n) AS matched_n,
    SUM(p.missing_in_partition_n) AS missing_in_partition_n,
    SUM(p.unexpected_in_partition_n)
        AS unexpected_in_partition_n,
    SUM(p.expected_amount) AS expected_amount,
    SUM(p.observed_unique_amount) AS observed_unique_amount,
    SUM(p.matched_amount) AS matched_amount,
    SUM(p.observed_unique_amount) - SUM(p.expected_amount)
        AS observed_minus_expected_amount,
    pf.conflicting_event_ids,
    pf.raw_receipts,
    COALESCE(pf.verified_redelivery_surplus, 0)
        AS verified_redelivery_surplus
FROM partition_result AS p
CROSS JOIN preflight AS pf
GROUP BY ROLLUP(p.channel),
         pf.conflicting_event_ids,
         pf.raw_receipts,
         pf.verified_redelivery_surplus
ORDER BY GROUPING(p.channel), p.channel;
```

### 8.2. Kết quả cần kiểm tra

| Partition | Expected n | Observed unique n | Matched n | Missing | Unexpected | Expected amount | Observed unique amount | Matched amount | Delta observed−expected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| APP | 3 | 3 | 3 | 0 | 0 | 520 | 520 | 520 | 0 |
| STORE | 5 | 5 | 4 | **1** | **1** | 830 | 1.579 | 580 | **+749** |
| WEB | 4 | 4 | 4 | 0 | 0 | 700 | 700 | 700 | 0 |
| **__ALL__** | **12** | **12** | **11** | **1** | **1** | **2.050** | **2.799** | **1.800** | **+749** |

Các cột preflight giống nhau trên mọi partition: `conflicting_event_ids=0`, `raw_receipts=14`, `verified_redelivery_surplus=2`. Đây là **metadata toàn bộ ingress**, không cộng bốn lần chỉ vì được lặp trên các dòng kết quả.

**Lưu ý khi đọc kết quả:**

1. `GROUP BY ROLLUP` tạo dòng tổng `__ALL__`; nếu một channel thực sự có tên `__ALL__`, không được dựa vào text này để phân biệt tổng. Trong production nên xuất thêm `GROUPING(channel) AS is_total` hoặc dùng cấu trúc JSON/metric type riêng.
2. `partition_universe` lấy **hợp** các partition expected và observed nên phát hiện cả partition mới. Chỉ expected LEFT JOIN sẽ bỏ sót partition ngoài manifest nếu không có anti-join riêng.
3. `missing_in_partition_n` là thiếu **membership event+partition**, không nhất thiết event chưa đến: một event bị ghi sai channel có thể bị đếm missing ở partition dự kiến và unexpected ở partition đích dù ID tồn tại toàn cục. Để phân biệt, thêm rule **mispartitioned events** đối soát ID giữa hai phía.
4. `payload_variants>1` là **conflict**, không dùng `MIN(receipt_id)` chọn payload “đúng”. Bài giả lập có 0 conflict. Production bắt buộc **BLOCK/NOT_EVALUATED** phần ảnh hưởng nếu conflict chưa giải quyết, không tuyên bố canonical set đầy đủ chỉ vì query loại conflict.
5. `SUM` trên bảng canonical giả định amount/currency đã được kiểm tra không null và đồng nhất VND. Trong dữ liệu thật, cần có invalid/null controls riêng và không được tự `COALESCE(raw amount,0)` để khiến tổng có vẻ đúng.
6. Nếu manifest chỉ có expected total, không có danh sách event IDs, dùng truy vấn `COUNT/SUM` theo partition, **không** dùng bảng expected demo để suy ra ID gap không được nguồn chứng minh.

### 8.3. Một truy vấn nhỏ chứng minh “tổng bằng nhau vẫn sai”

Đoạn sau mô phỏng APP có hai event amount sai bù nhau:

```sql
WITH pairs(event_id, expected_amount, observed_amount) AS (
    VALUES
        ('e05'::text, 120::numeric, 130::numeric),
        ('e06', 180, 170),
        ('e07', 220, 220)
)
SELECT
    COUNT(*) AS matched_ids,
    SUM(expected_amount) AS expected_sum,
    SUM(observed_amount) AS observed_sum,
    SUM(observed_amount - expected_amount) AS signed_delta,
    SUM(ABS(observed_amount - expected_amount))
        AS absolute_row_delta_sum,
    COUNT(*) FILTER (
        WHERE observed_amount <> expected_amount
    ) AS mismatched_rows
FROM pairs;
```

Kết quả:

```text
matched_ids = 3
expected_sum = 520
observed_sum = 520
signed_delta = 0
absolute_row_delta_sum = 20
mismatched_rows = 2
```

Điều này chỉ có thể tính khi **expected_amount từng event** là bằng chứng đủ tin cậy và hai giá trị có cùng đơn vị/ý nghĩa. Nếu source và destination cùng tạo ra lỗi do một mapping chung, so với manifest cùng lỗi cũng không chứng minh **accuracy tuyệt đối**; khi độ rủi ro cao cần nguồn đối soát độc lập.

## 9. PostgreSQL trên dữ liệu thực: manifest là nguồn tạo mẫu số

Một hệ thống thật thường tách:

```text
dq_batch_manifest_partitions(
  run_id, source_system, tenant_id, business_date,
  channel, event_type, currency,
  expected_n, expected_amount,
  source_manifest_id, manifest_version,
  source_watermark, closed_at
)

dq_batch_canonical_events(
  run_id, source_system, tenant_id,
  event_id, source_event_version,
  business_date, channel, event_type, currency,
  amount, disposition, payload_digest,
  source_event_at, ingested_at
)

dq_batch_control_results(
  run_id, control_rule_version, partition_key,
  expected_n, observed_n, eligible_amount_n,
  expected_total, observed_total,
  count_outcome, amount_outcome, partition_outcome,
  reason_code, knowledge_cutoff, evaluated_at
)
```

Tất cả tables ở đây là **schema gợi ý để thực hành**, không giả định tồn tại sẵn. Trường `:run_id` là bind parameter của client/ứng dụng; các truy vấn dùng placeholder này cần được gọi qua driver hoặc thay bằng parameter binding trong môi trường thực hành.

### 9.1. Những ràng buộc trước khi aggregate

Trước khi tính tổng, xác minh:

- Manifest có **một dòng** cho mỗi `(run,source,tenant,business_date,channel,event_type,currency,manifest_version)` sau chọn đúng version; không có partition key null.
- Expected count không âm; expected amount có kiểu số, scale/currency/semantics đúng.
- Canonical state có **một representative hợp lệ** cho mỗi logical event tại cutoff, không duplicate identity/revision bất hợp lệ.
- Raw receipts và conflicts có audit riêng; một canonical row không đại diện cho nhiều logical events.
- `disposition` có outcome tường minh; quarantine và unexpected **không biến mất** chỉ vì chưa publish.
- Thời gian chốt `manifest.closed_at` và `source_watermark` đủ điều kiện so; dữ liệu đến sau cutoff thuộc replay/run version khác.
- `event_type` đồng nhất: không âm thầm gộp SALE và REFUND với quy tắc dấu khác nhau.

**Truy vấn tìm trùng partition manifest:**

```sql
SELECT
    run_id, source_system, tenant_id, business_date,
    channel, event_type, currency, manifest_version,
    COUNT(*) AS duplicated_manifest_rows
FROM dq_batch_manifest_partitions
WHERE run_id = :run_id
GROUP BY
    run_id, source_system, tenant_id, business_date,
    channel, event_type, currency, manifest_version
HAVING COUNT(*) > 1;
```

**Truy vấn tìm duplicate canonical event ở grain đã chốt** (giả định mỗi run chỉ có **một selected source version** cho mỗi event):

```sql
SELECT
    run_id, source_system, tenant_id, event_id,
    COUNT(*) AS conflicting_current_rows
FROM dq_batch_canonical_events
WHERE run_id = :run_id
GROUP BY run_id, source_system, tenant_id, event_id
HAVING COUNT(*) > 1;
```

Nếu pipeline giữ cả lịch sử CDC versions trong cùng bảng, truy vấn này phải áp vào **current snapshot view đã phân giải revision** chứ không chạy nguyên trên toàn bộ history rồi gọi mọi update là duplicate. Thiếu `event_id`/`source_system`/`tenant_id` cần một completeness rule riêng; `GROUP BY NULL` không tạo business identity hợp lệ.

### 9.2. Đối soát từng partition, kể cả partition ngoài manifest

```sql
WITH manifest AS (
    SELECT
        source_system, tenant_id, business_date,
        channel, event_type, currency,
        expected_n, expected_amount, closed_at
    FROM dq_batch_manifest_partitions
    WHERE run_id = :run_id
      AND manifest_version = :manifest_version
),
actual AS (
    SELECT
        source_system, tenant_id, business_date,
        channel, event_type, currency,
        COUNT(*) AS observed_n,
        COUNT(*) FILTER (
            WHERE amount IS NULL
        ) AS amount_missing_n,
        COUNT(*) FILTER (
            WHERE amount < 0 AND event_type = 'SALE'
        ) AS invalid_negative_sale_n,
        COUNT(*) FILTER (
            WHERE amount IS NOT NULL
              AND (event_type <> 'SALE' OR amount >= 0)
        ) AS amount_eligible_n,
        SUM(amount) FILTER (
            WHERE amount IS NOT NULL
              AND (event_type <> 'SALE' OR amount >= 0)
        ) AS observed_eligible_amount,
        COUNT(*) FILTER (
            WHERE disposition = 'ACCEPTED'
        ) AS accepted_n,
        COUNT(*) FILTER (
            WHERE disposition <> 'ACCEPTED'
               OR disposition IS NULL
        ) AS non_accepted_n
    FROM dq_batch_canonical_events
    WHERE run_id = :run_id
    GROUP BY
        source_system, tenant_id, business_date,
        channel, event_type, currency
),
paired AS (
    SELECT
        COALESCE(m.source_system,a.source_system) AS source_system,
        COALESCE(m.tenant_id,a.tenant_id) AS tenant_id,
        COALESCE(m.business_date,a.business_date) AS business_date,
        COALESCE(m.channel,a.channel) AS channel,
        COALESCE(m.event_type,a.event_type) AS event_type,
        COALESCE(m.currency,a.currency) AS currency,
        (m.source_system IS NOT NULL) AS has_manifest,
        (a.source_system IS NOT NULL) AS has_observed_partition,
        m.closed_at,
        m.expected_n, m.expected_amount,
        COALESCE(a.observed_n,0) AS observed_n,
        COALESCE(a.amount_missing_n,0) AS amount_missing_n,
        COALESCE(a.invalid_negative_sale_n,0) AS invalid_negative_sale_n,
        COALESCE(a.amount_eligible_n,0) AS amount_eligible_n,
        a.observed_eligible_amount,
        COALESCE(a.accepted_n,0) AS accepted_n,
        COALESCE(a.non_accepted_n,0) AS non_accepted_n
    FROM manifest AS m
    FULL OUTER JOIN actual AS a
      ON a.source_system = m.source_system
     AND a.tenant_id = m.tenant_id
     AND a.business_date = m.business_date
     AND a.channel = m.channel
     AND a.event_type = m.event_type
     AND a.currency = m.currency
)
SELECT
    source_system, tenant_id, business_date,
    channel, event_type, currency,
    expected_n, observed_n, amount_eligible_n,
    amount_missing_n, invalid_negative_sale_n,
    accepted_n, non_accepted_n,
    expected_amount, observed_eligible_amount,
    CASE
        WHEN NOT has_manifest THEN 'UNEXPECTED_PARTITION'
        WHEN closed_at IS NULL THEN 'NOT_EVALUATED_OPEN_MANIFEST'
        WHEN expected_n = observed_n THEN 'COUNT_MATCH'
        ELSE 'COUNT_MISMATCH'
    END AS count_control,
    CASE
        WHEN NOT has_manifest THEN 'UNEXPECTED_PARTITION'
        WHEN closed_at IS NULL THEN 'NOT_EVALUATED_OPEN_MANIFEST'
        WHEN amount_missing_n > 0 OR invalid_negative_sale_n > 0
            THEN 'NOT_EVALUATED_INVALID_AMOUNT'
        WHEN NOT has_observed_partition
         AND expected_n > 0 THEN 'AMOUNT_MISMATCH'
        WHEN COALESCE(observed_eligible_amount,0) =
             expected_amount THEN 'AMOUNT_MATCH'
        ELSE 'AMOUNT_MISMATCH'
    END AS amount_control
FROM paired
ORDER BY source_system, tenant_id, business_date,
         channel, event_type, currency;
```

**Ranh giới của truy vấn:**

1. Nó giả định `dq_batch_canonical_events` đã thật sự chứa đúng một row cho mỗi logical event và **không bị lọc bỏ quarantine/unexpected**. Nếu chỉ có ACCEPTED rows, phải thêm một reconciliation layer trước để theo dõi receipt/presence và rejected population.
2. `FULL OUTER JOIN` giữ cả partition vắng và partition lạ. Nhưng `has_manifest` là phép kiểm có row manifest, **không** chứng minh payload thuộc đúng source; cần preflight authentication, taxonomy và manifest validity.
3. Đo amount trong ví dụ hợp đồng SALE không âm; refund/adjustment cần quy tắc riêng. Nếu amount null/invalid, chặn kết luận amount match thay vì tự biến null thành 0.
4. `expected_n=0` có thể hợp lệ nếu manifest ghi rõ **partition rỗng đã chốt**; vẫn cần đối soát `observed_n=0`. Nếu không có manifest thì không nên tự cho PASS.
5. `closed_at IS NULL` minh họa trạng thái manifest chưa đóng. Trong production còn cần **watermark, cutoff, allowed lateness và nguồn đã đóng đúng batch**; chỉ closed timestamp không đủ.
6. Một partition có count/amount khớp vẫn **chưa chứng minh ID membership**. Nếu manifest chứa expected IDs, chạy key-level anti-joins; nếu chỉ có aggregate, công bố giới hạn đối soát.
7. `expected_amount` là một control total **độc lập**; dữ liệu có nhiều currency hoặc event type phải được tách theo scope. Không cộng các hàng currency khác nhau rồi tuyên bố tổng hợp tiền hợp lệ.
8. Dùng `observed_eligible_amount` trên dữ liệu chưa qua **accuracy/consistency** chỉ chứng minh tổng các giá trị eligible theo rule đã nêu. Amount sai nhưng không âm vẫn có thể được SUM.

### 9.3. Nếu có expected event IDs: anti-join theo khóa đầy đủ

Giả sử nguồn cung cấp bảng `dq_batch_expected_event_ids` và canonical view có cùng grain. Đây là cách phát hiện missing/unexpected mà count không phát hiện được:

```sql
WITH expected AS (
    SELECT
        source_system, tenant_id, event_id,
        business_date, channel, event_type, currency
    FROM dq_batch_expected_event_ids
    WHERE run_id = :run_id
),
observed AS (
    SELECT
        source_system, tenant_id, event_id,
        business_date, channel, event_type, currency
    FROM dq_batch_canonical_events
    WHERE run_id = :run_id
),
compared AS (
    SELECT
        COALESCE(e.source_system,o.source_system) AS source_system,
        COALESCE(e.tenant_id,o.tenant_id) AS tenant_id,
        COALESCE(e.event_id,o.event_id) AS event_id,
        e.business_date AS expected_date,
        o.business_date AS observed_date,
        e.channel AS expected_channel,
        o.channel AS observed_channel,
        CASE
            WHEN e.event_id IS NULL THEN 'UNEXPECTED_EVENT'
            WHEN o.event_id IS NULL THEN 'MISSING_EVENT'
            WHEN e.business_date IS DISTINCT FROM o.business_date
              OR e.channel IS DISTINCT FROM o.channel
              OR e.event_type IS DISTINCT FROM o.event_type
              OR e.currency IS DISTINCT FROM o.currency
                THEN 'MISPARTITIONED_EVENT'
            ELSE 'MATCHED_EVENT_AND_PARTITION'
        END AS reconciliation_status
    FROM expected AS e
    FULL OUTER JOIN observed AS o
      ON o.source_system = e.source_system
     AND o.tenant_id = e.tenant_id
     AND o.event_id = e.event_id
)
SELECT reconciliation_status, COUNT(*) AS event_count
FROM compared
GROUP BY reconciliation_status
ORDER BY reconciliation_status;
```

Kết quả của bộ ví dụ nếu nạp vào hai bảng đúng expected/canonical: `MATCHED_EVENT_AND_PARTITION=11`, `MISSING_EVENT=1`, `UNEXPECTED_EVENT=1`, `MISPARTITIONED_EVENT=0`. Cần preflight **unique ID** ở mỗi bảng, source/tenant không null, không có conflict chưa phân giải; nếu không `FULL JOIN` có thể nhân bản và tạo kết quả không đáng tin.

Nếu một event đổi partition, truy vấn **không** đếm nó là missing event global hay unexpected event global, mà gắn `MISPARTITIONED_EVENT` riêng. Điều này giúp phân biệt vấn đề nguồn không gửi với vấn đề mapping/ngày nghiệp vụ; ở phép so theo partition, event bị chuyển nơi vẫn làm cả expected/observed partition chênh lệch.

### 9.4. Quy tắc không làm mất số đếm khi JOIN

Truy vấn sai thường gặp:

```sql
-- SAI: missing expected IDs bị loại, unexpected observed cũng bị bỏ.
SELECT COUNT(*) AS looks_matching
FROM dq_batch_expected_event_ids AS e
INNER JOIN dq_batch_canonical_events AS o
  ON e.event_id = o.event_id
WHERE e.run_id = :run_id
  AND o.run_id = :run_id;
```

Truy vấn này còn **thiếu source/tenant**, có thể nối chéo event ID giống nhau ở các tenant khác. Một JOIN đúng cần full identity scope, version/cutoff semantics, preflight uniqueness và so cả hai phía. **Không dùng `COUNT(DISTINCT ...)` như cách chữa chung cho JOIN fanout** khi fanout xuất phát từ nhiều business records hợp lệ hoặc từ payload conflict cần điều tra.

## 10. Java 17: bộ đối soát theo event ID và partition

Trong service Java, hãy tách **bước kiểm tra/định danh event** khỏi **bước tính control metrics**. Ví dụ dưới đây nhận hai collections:

1. Danh sách expected records từ manifest đã được chốt.
2. Danh sách physical receipts đã nhận trong **cùng run, source, tenant, business date, event type, currency**, có source version và payload signature.

Hàm kiểm tra input, phát hiện receipt ID trùng, event ID trùng có payload mâu thuẫn, chọn **một đại diện kỹ thuật chỉ khi identical**, rồi đối soát theo expected/observed/partition. Kết quả có **observed unique count = expected count** nhưng vẫn báo missing/unexpected và tổng không khớp.

### 10.1. Bộ phân tích dùng `BigDecimal`

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class BatchControlReconciler {
    public record ExpectedEvent(
        String eventId, String channel, BigDecimal amount, String currency
    ) {}

    public record Receipt(
        String receiptId, String eventId,
        String channel, BigDecimal amount, String currency,
        String sourceVersion, String payloadSignature
    ) {}

    public record PartitionResult(
        String channel,
        long expectedN, long observedUniqueN, long matchedN,
        long missingInPartitionN, long unexpectedInPartitionN,
        BigDecimal expectedTotal, BigDecimal observedTotal,
        BigDecimal matchedObservedTotal
    ) {
        public BigDecimal observedDelta() {
            return observedTotal.subtract(expectedTotal);
        }
    }

    public record Report(
        int expectedEvents, int receivedUniqueEvents,
        int physicalReceipts, int verifiedRedeliverySurplus,
        int matchedEventsAndPartition,
        int missingEventIds, int unexpectedEventIds,
        int mispartitionedEventIds,
        BigDecimal expectedTotal,
        BigDecimal observedUniqueTotal,
        BigDecimal matchedObservedTotal,
        BigDecimal rawReceiptTotal,
        List<PartitionResult> partitions
    ) {
        public BigDecimal observedDelta() {
            return observedUniqueTotal.subtract(expectedTotal);
        }
    }

    private static final class Acc {
        long expectedN;
        long observedN;
        long matchedN;
        long missingN;
        long unexpectedN;
        BigDecimal expectedSum = BigDecimal.ZERO;
        BigDecimal observedSum = BigDecimal.ZERO;
        BigDecimal matchedSum = BigDecimal.ZERO;
    }

    private static boolean present(String s) {
        return s != null && !s.isBlank();
    }

    private static void validateAmount(BigDecimal value, String currency) {
        if (value == null || value.signum() < 0
                || !"VND".equals(currency)) {
            throw new IllegalArgumentException(
                "NOT_EVALUATED_AMOUNT_OR_CURRENCY_CONTRACT");
        }
    }

    private static void checkExpected(ExpectedEvent e) {
        Objects.requireNonNull(e);
        if (!present(e.eventId()) || !present(e.channel())) {
            throw new IllegalArgumentException("Invalid expected key");
        }
        validateAmount(e.amount(), e.currency());
    }

    private static void checkReceipt(Receipt r) {
        Objects.requireNonNull(r);
        if (!present(r.receiptId()) || !present(r.eventId())
                || !present(r.channel())
                || !present(r.sourceVersion())
                || !present(r.payloadSignature())) {
            throw new IllegalArgumentException(
                "Invalid receipt envelope / route to intake quarantine");
        }
        validateAmount(r.amount(), r.currency());
    }

    private static boolean sameLogicalPayload(
        Receipt left, Receipt right
    ) {
        return left.channel().equals(right.channel())
            && left.amount().compareTo(right.amount()) == 0
            && left.currency().equals(right.currency())
            && left.sourceVersion().equals(right.sourceVersion())
            && left.payloadSignature().equals(right.payloadSignature());
    }

    public static Report reconcile(
        List<ExpectedEvent> expectedEvents,
        List<Receipt> receipts
    ) {
        Objects.requireNonNull(expectedEvents);
        Objects.requireNonNull(receipts);
        if (expectedEvents.isEmpty()) {
            throw new IllegalArgumentException(
                "Missing expected population: no certification");
        }

        Map<String, ExpectedEvent> expectedById = new HashMap<>();
        for (ExpectedEvent e : expectedEvents) {
            checkExpected(e);
            if (expectedById.putIfAbsent(e.eventId(), e) != null) {
                throw new IllegalArgumentException(
                    "Duplicate manifest event ID: " + e.eventId());
            }
        }

        Map<String, List<Receipt>> byEventId = new HashMap<>();
        Set<String> receiptIds = new HashSet<>();
        BigDecimal rawSum = BigDecimal.ZERO;
        for (Receipt r : receipts) {
            checkReceipt(r);
            if (!receiptIds.add(r.receiptId())) {
                throw new IllegalArgumentException(
                    "Duplicate physical receipt ID");
            }
            rawSum = rawSum.add(r.amount());
            byEventId.computeIfAbsent(
                r.eventId(), ignored -> new ArrayList<>()).add(r);
        }

        Map<String, Receipt> canonical = new HashMap<>();
        int redeliverySurplus = 0;
        for (var entry : byEventId.entrySet()) {
            List<Receipt> group = entry.getValue();
            Receipt first = group.get(0);
            boolean conflict = group.stream()
                .anyMatch(r -> !sameLogicalPayload(first, r));
            if (conflict) {
                // Không chọn một bản đại diện khi cùng identity
                // nhưng source version/payload có mâu thuẫn.
                throw new IllegalStateException(
                    "NOT_EVALUATED_CONFLICTING_EVENT: "
                    + entry.getKey());
            }
            redeliverySurplus += group.size() - 1;
            Receipt representative = group.stream()
                .min(Comparator.comparing(Receipt::receiptId))
                .orElseThrow();
            canonical.put(entry.getKey(), representative);
        }

        TreeMap<String, Acc> partitions = new TreeMap<>();
        for (ExpectedEvent e : expectedById.values()) {
            Acc p = partitions.computeIfAbsent(
                e.channel(), ignored -> new Acc());
            p.expectedN++;
            p.expectedSum = p.expectedSum.add(e.amount());
        }
        for (Receipt r : canonical.values()) {
            Acc p = partitions.computeIfAbsent(
                r.channel(), ignored -> new Acc());
            p.observedN++;
            p.observedSum = p.observedSum.add(r.amount());
        }

        int globalMissing = 0;
        int globalUnexpected = 0;
        int mispartitioned = 0;
        int matched = 0;
        BigDecimal matchedSum = BigDecimal.ZERO;

        for (ExpectedEvent e : expectedById.values()) {
            Receipt r = canonical.get(e.eventId());
            if (r == null) globalMissing++;

            boolean samePartition = r != null
                && e.channel().equals(r.channel())
                && e.currency().equals(r.currency());
            if (samePartition) {
                partitions.get(e.channel()).matchedN++;
                partitions.get(e.channel()).matchedSum =
                    partitions.get(e.channel()).matchedSum
                        .add(r.amount());
                matched++;
                matchedSum = matchedSum.add(r.amount());
            } else {
                partitions.get(e.channel()).missingN++;
                if (r != null) mispartitioned++;
            }
        }
        for (Receipt r : canonical.values()) {
            ExpectedEvent e = expectedById.get(r.eventId());
            if (e == null) globalUnexpected++;
            if (e == null || !e.channel().equals(r.channel())
                    || !e.currency().equals(r.currency())) {
                partitions.get(r.channel()).unexpectedN++;
            }
        }

        BigDecimal expectedSum = BigDecimal.ZERO;
        BigDecimal observedSum = BigDecimal.ZERO;
        List<PartitionResult> output = new ArrayList<>();
        for (var entry : partitions.entrySet()) {
            Acc p = entry.getValue();
            expectedSum = expectedSum.add(p.expectedSum);
            observedSum = observedSum.add(p.observedSum);
            output.add(new PartitionResult(
                entry.getKey(),
                p.expectedN, p.observedN, p.matchedN,
                p.missingN, p.unexpectedN,
                p.expectedSum, p.observedSum, p.matchedSum
            ));
        }

        return new Report(
            expectedById.size(), canonical.size(), receipts.size(),
            redeliverySurplus, matched,
            globalMissing, globalUnexpected, mispartitioned,
            expectedSum, observedSum, matchedSum, rawSum,
            List.copyOf(output));
    }
}
```

### 10.2. Chạy golden dataset từ `main`

```java
import java.math.BigDecimal;
import java.util.List;

class BatchControlDemo {
    static BatchControlReconciler.ExpectedEvent expected(
        String id, String channel, String amount
    ) {
        return new BatchControlReconciler.ExpectedEvent(
            id, channel, new BigDecimal(amount), "VND");
    }

    static BatchControlReconciler.Receipt receipt(
        String receiptId, String eventId, String channel,
        String amount, String signature
    ) {
        return new BatchControlReconciler.Receipt(
            receiptId, eventId, channel, new BigDecimal(amount),
            "VND", "v1", signature);
    }

    public static void main(String[] args) {
        var manifest = List.of(
            expected("e01","WEB","100"),
            expected("e02","WEB","150"),
            expected("e03","WEB","200"),
            expected("e04","WEB","250"),
            expected("e05","APP","120"),
            expected("e06","APP","180"),
            expected("e07","APP","220"),
            expected("e08","STORE","80"),
            expected("e09","STORE","130"),
            expected("e10","STORE","170"),
            expected("e11","STORE","200"),
            expected("e12","STORE","250")
        );
        var receipts = List.of(
            receipt("r01","e01","WEB","100","sig01"),
            receipt("r02","e02","WEB","150","sig02"),
            receipt("r03","e03","WEB","200","sig03"),
            receipt("r04","e04","WEB","250","sig04"),
            receipt("r05","e05","APP","120","sig05"),
            receipt("r06","e06","APP","180","sig06"),
            receipt("r07","e07","APP","220","sig07"),
            receipt("r08","e08","STORE","80","sig08"),
            receipt("r09","e09","STORE","130","sig09"),
            receipt("r10","e10","STORE","170","sig10"),
            receipt("r11","e11","STORE","200","sig11"),
            receipt("r12","e03","WEB","200","sig03"),
            receipt("r13","e09","STORE","130","sig09"),
            receipt("r14","e99","STORE","999","sig99")
        );
        var r = BatchControlReconciler.reconcile(manifest, receipts);
        System.out.println("expected=" + r.expectedEvents());
        // 12
        System.out.println("receivedUnique=" + r.receivedUniqueEvents());
        // 12
        System.out.println("physical=" + r.physicalReceipts());
        // 14
        System.out.println("redeliverySurplus="
            + r.verifiedRedeliverySurplus());
        // 2
        System.out.println("matched=" + r.matchedEventsAndPartition());
        // 11
        System.out.println("missing=" + r.missingEventIds());
        // 1
        System.out.println("unexpected=" + r.unexpectedEventIds());
        // 1
        System.out.println("mispartitioned=" + r.mispartitionedEventIds());
        // 0
        System.out.println("expectedTotal=" + r.expectedTotal());
        // 2050
        System.out.println("observedUniqueTotal="
            + r.observedUniqueTotal());
        // 2799
        System.out.println("matchedObservedTotal="
            + r.matchedObservedTotal());
        // 1800
        System.out.println("rawReceiptTotal=" + r.rawReceiptTotal());
        // 3129
        System.out.println("delta=" + r.observedDelta());
        // 749
        r.partitions().forEach(System.out::println);
        // APP:   expected=3 observed=3 matched=3 amount=520/520
        // STORE: expected=5 observed=5 matched=4 amount=830/1579
        // WEB:   expected=4 observed=4 matched=4 amount=700/700
    }
}
```

### 10.3. Diễn giải tính đúng của code Java

**Bộ phân tích này không tự làm mọi việc của một pipeline thật.** Nó giả định toàn bộ expected và receipts thuộc cùng source, tenant, run, business date, event type và currency. Nếu mở rộng tới nhiều nguồn, khóa map phải là `(source,tenant,event_id,source_event_version/snapshot policy)` chứ không dùng `event_id` trần. Với CDC, cách chọn selected event version phải được thực hiện **trước** hàm trên theo contract đã chốt.

Các bảo vệ trong ví dụ:

1. **Expected IDs unique:** duplicate manifest ID bị từ chối, không cộng thừa expected.
2. **Receipt IDs unique:** một technical receipt ID không được ghi hai payload khác nhau và bị đếm hai lần.
3. **Payload conflict không bị dedupe:** nếu cùng event ID mà amount/channel/version/signature khác, hàm từ chối toàn kết quả để tránh công bố score dựa trên representative tùy tiện.
4. **Representative chỉ dành cho các receipt identical:** `MIN(receiptId)` là cách chọn dấu vết kỹ thuật sau xác minh, không quyết định giá trị nghiệp vụ.
5. **Đếm missing và unexpected hai chiều:** khác biệt set không bị triệt tiêu vì `receivedUnique=expected`.
6. **Có partition membership:** một event tồn tại global nhưng ở sai channel được gắn `mispartitioned`, không biến thành expected matched.
7. **Dùng BigDecimal cho tiền:** không dùng `double` để cộng, làm tròn hay so exact sum.
8. **Kết quả deterministic:** thứ tự input không thay đổi sum, sets hay output partition đã sắp từ `TreeMap`.
9. **Không tự trộn error/outcome:** code demo từ chối amount null/âm/currency sai. Production phải ghi **input quality FAIL/quarantine** và đánh amount control `NOT_EVALUATED`, không âm thầm mất các receipt ấy.

### 10.4. Golden tests nên có

| Test | Kỳ vọng |
|---|---|
| Shuffle thứ tự receipts và expected. | Counts/sums/missing/unexpected như cũ. |
| Bỏ r12 (redelivery e03). | Physical=13, redelivery surplus=1; logical counts/sums không đổi. |
| Bỏ r14 (unexpected e99). | Received unique=11, unexpected=0, missing=1; observed unique total=1.800. |
| Thêm e12/STORE/250 (receipt mới). | Expected matched=12; nếu e99 vẫn tồn tại, unexpected=1. |
| Sửa r13 thành e09/STORE/131 với cùng version. | `NOT_EVALUATED_CONFLICTING_EVENT`, không lấy 130 hoặc 131 tùy tiện. |
| Chuyển receipt e10 từ STORE sang WEB nhưng giữ ID/version. | `mispartitioned=1`; cả WEB và STORE membership thay đổi. |
| Sửa e05 observed amount 130 và e06 observed amount 170 đồng thời. | APP sum vẫn 520, nhưng cần **record-level amount mismatch** với reference per-ID. |
| Thêm receipt có `event_id=e99` cùng payload. | Verified redelivery tăng, logical unexpected vẫn là 1. |
| Thêm expected ID trùng `e12`. | Reject invalid manifest, không làm denominator 13 giả. |
| Thêm amount null hoặc currency USD trong cùng contract VND. | Reject preflight/metric N/A, không coi null là 0 hay cộng USD+VND. |
| Expected list rỗng nhưng raw có dữ liệu. | Không công bố `100% control pass`; cần xác minh manifest. |

**Không dùng kết quả run này làm bằng chứng rằng Java code đã thực thi production; đây là mẫu để người học tự biên dịch/đối chiếu tại môi trường thực hành.** Vòng QA chuyên môn, test infrastructure và kiểm thử với dữ liệu thực thuộc các bước tiếp theo của quy trình nội dung.

## 11. Thiết kế các rule kiểm soát theo lô và quality gate

Một batch được đối soát qua **nhiều rule riêng**, mỗi rule có `rule_id`, `rule_version`, expected source, severity và evidence. Đừng ghép tất cả thành một câu `SUM(amount)=expected_total` rồi coi là “data quality pass”.

### 11.1. Bảng rule catalog minh họa

| Rule ID | Kiểm tra | Outcome khi dữ liệu đủ | Outcome khi thiếu điều kiện |
|---|---|---|---|
| `BC-MANIFEST-PRESENCE` | Manifest nguồn tồn tại, đúng run/partition và đã ký/đóng. | PASS hoặc FAIL nếu manifest bắt buộc vắng sau SLA. | NOT_EVALUATED trước SLA. |
| `BC-BATCH-TIMELINESS` | Source watermark và cutoff bảo đảm batch hoàn tất. | PASS/FAIL theo SLA. | NOT_EVALUATED nếu chưa đến hạn. |
| `BC-RECEIPT-IDEMPOTENCY` | Chỉ dedupe redelivery cùng ID/version/payload. | PASS nếu không có conflict. | FAIL/QUARANTINE khi ID conflict; không tự chọn. |
| `BC-LOGICAL-COUNT` | Observed unique count so expected count. | PASS/MISMATCH. | NOT_EVALUATED nếu identity chưa chốt. |
| `BC-EVENT-SET` | Missing/unexpected IDs trên manifest có danh sách ID. | PASS khi hai tập bằng nhau. | NOT_EVALUATED nếu không có danh sách reference. |
| `BC-PARTITION-COUNT` | Count theo source/tenant/date/channel/currency. | PASS/MISMATCH cho từng partition. | NOT_EVALUATED nếu partition/snapshot chưa đóng. |
| `BC-PARTITION-MEMBERSHIP` | Event nằm ở đúng partition theo source of truth. | PASS/MISMATCH. | NOT_EVALUATED nếu thiếu mapping hợp lệ. |
| `BC-AMOUNT-VALIDITY` | Amount đủ kiểu, đơn vị, miền và event type. | PASS/FAIL theo event. | NOT_EVALUATED khi parser/reference không sẵn. |
| `BC-CONTROL-TOTAL` | Tổng amount theo partition/currency với tolerance. | PASS/MISMATCH. | NOT_EVALUATED nếu có amount invalid hoặc reference không hợp lệ. |
| `BC-DOWNSTREAM-ACCOUNTING` | Accepted/quarantine/retry/review accounted đúng. | PASS/FAIL. | NOT_EVALUATED nếu current state không nhất quán. |

Một rule `BC-EVENT-SET` **không áp dụng được** nếu nguồn chỉ phát counts/totals. Khi đó cần công bố `CONTROL_UNAVAILABLE_NO_EXPECTED_IDS` cùng đánh giá rủi ro, **không chuyển thành PASS**. Có thể bổ sung kiểm tra sequence/offset nếu source contract cho phép.

### 11.2. Các trạng thái batch có nghĩa khác nhau

| Trạng thái | Khi nào dùng | Quyết định publish gợi ý |
|---|---|---|
| `PASS` | Mọi required controls pass, manifest/snapshot complete, không có critical issue. | Eligible for release; vẫn phải qua các rule DQ khác. |
| `FAIL` | Có mismatch đã xác định với reference đủ tin cậy sau cutoff. | HOLD/BLOCK affected scope; điều tra. |
| `NOT_EVALUATED` | Snapshot chưa chốt, expected control thiếu, identity conflict chưa giải quyết. | Không CERTIFY; có thể chờ hoặc provisional theo contract. |
| `IN_PROGRESS` | Đang nhận data, chưa đến allowed-lateness deadline. | Hiển thị tiến độ; chưa kết luận final completeness. |
| `PROVISIONAL` | Có số đo tạm, chưa đủ điều kiện chính thức. | Phải gắn nhãn rõ coverage/cutoff/limitations. |
| `WAIVED_WITH_APPROVAL` | Vi phạm còn đó nhưng business chấp thuận rủi ro có thời hạn. | Giữ raw FAIL, evidence và scope của waiver. |

Không lấy `COUNT_MATCH` để đổi cả batch sang `PASS` khi `EVENT_SET_MISMATCH` và `TOTAL_MISMATCH`. Trong ví dụ:

```text
BC-MANIFEST-PRESENCE:         PASS (theo giả định)
BC-BATCH-TIMELINESS:         PASS (snapshot đã chốt)
BC-RECEIPT-IDEMPOTENCY:      PASS (2 verified redeliveries)
BC-LOGICAL-COUNT:            PASS (12 unique observed = 12 expected)
BC-EVENT-SET:                FAIL (missing e12, unexpected e99)
BC-PARTITION-COUNT:          PASS ở cả 3 partition
BC-PARTITION-MEMBERSHIP:     FAIL ở STORE
BC-CONTROL-TOTAL:            FAIL ở STORE (+749 VND)
BATCH_FINAL_CONTROL_STATUS:  FAIL / HOLD (không chứng nhận)
```

Tình huống này nhấn mạnh: **các phép kiểm riêng lẻ có thể PASS, nhưng gate tổng FAIL**.

### 11.3. Quality gate theo mức độ rủi ro

Một hợp đồng phát hành có thể quy định:

1. **BLOCK/HOLD** nếu manifest không hợp lệ, critical event ID missing sau SLA, duplicate payload conflict, unexpected critical source event hoặc control total mismatch vượt tolerance.
2. **Không chứng nhận batch** khi watermark chưa hoàn tất; có thể chỉ cung cấp số liệu **provisional** với nhãn rõ và expected coverage.
3. **Cho phép publish theo partition** nếu consumer hỗ trợ tách biệt, có partition PASS độc lập và đảm bảo không dùng kết quả thiếu làm tổng toàn ngày; ghi cả partition bị HOLD.
4. **Quarantine** event ngoài manifest hoặc amount invalid, không tự drop khỏi audit; có thể sửa nguồn/manifest khi có approval.
5. **Waiver có scope**: chỉ cho đúng source/tenant/date/partition/rule/cutoff và hạn hiệu lực; không xóa `FAIL` gốc.
6. **Luôn giữ bằng chứng:** expected manifest version, actual snapshot, missing/extra IDs hoặc phần tổng chênh lệch, reviewer và quyết định.

Các threshold về **số lượng, tổng tiền và SLA** phải được thiết lập theo mức quan trọng consumer. Một sự kiện tiền lớn bị missing có thể đủ chặn thanh toán, dù count completeness 99,99%. Ngược lại, một lệch hiển thị do rounding ở báo cáo phân tích có thể được xử lý bằng approved tolerance có version — **không** áp tolerance tùy tiện để làm mất lỗi tài chính thực.

### 11.4. Một control không thể đánh giá không được ngầm coi là 0 lỗi

Ví dụ expected 1.000 nhưng observed 600 khi chưa qua watermark:

- `observed/expected = 60%` là tiến độ tiếp nhận, không chứng minh 40% event sai.
- `BC-BATCH-TIMELINESS` có thể `IN_PROGRESS`, `BC-LOGICAL-COUNT` provisional.
- Sau khi cutoff/SLA đóng, nếu 400 event vẫn chưa đến và source manifest xác thực kỳ vọng, `BC-SOURCE-PRESENCE` hoặc count control **FAIL**.
- Nếu không có manifest độc lập, không thể nói 600/600 = 100% source coverage; phải báo **expected unknown**.

**Không tô xanh `COUNT(*)=0` trong bảng errors khi cả nguồn vắng**. Mức lỗi phát hiện thấp có thể chỉ vì không có dữ liệu để chấm.

## 12. Audit, sự cố và chạy lại phép đối soát

### 12.1. Metadata của một reconciliation run

```text
run_id / batch_id / reconciliation_version / parent_run_id
source_system / tenant_id / business_date / event_type
source_manifest_id / manifest_version / signed_control_ref
source_snapshot_id / destination_snapshot_id
event_time_start/end / source_watermark
as_of / knowledge_cutoff / evaluated_at
timezone / calendar_version / allowed_lateness
logical_grain / idempotency_policy_version
cdc_snapshot_mode / revision_policy_version
partition_spec_version / taxonomy_version / currency
amount_semantics / scale / rounding_rule_version / tolerance_version
expected_n / observed_receipts_n / observed_logical_n
matched_n / missing_n / unexpected_n / duplicate_surplus_n
expected_total / observed_total / matched_total
amount_delta / absolute_row_delta / mismatch_count
rule_outcomes / overall_gate / reason_codes / evidence_refs
affected_partitions / owner / reviewer / remediation_ticket
replay_parent_run / downstream_backfill_reference
```

Với dữ liệu nhạy cảm, lưu **ID/token và control aggregates** trên dashboard; raw/chi tiết chứng từ phải ở kho có ACL, retention và audit access. Không gửi mọi customer ID, số tài khoản, địa chỉ hoặc raw receipts trong log cảnh báo công cộng.

### 12.2. Reproduce và re-evaluate

**Reproduce:** dùng lại chính source/destination snapshots, expected manifest version, source watermark, parser/schema version, policy chọn event version, business timezone và control rules/tolerance, để tính lại kết quả như lần chấm ban đầu.

**Re-evaluate:** e12 đến sau cutoff, e99 được chứng minh thuộc một batch khác, source correction thay amount, hoặc taxonomy/rule version được duyệt mới. Tạo **run/version mới**, giữ:

- Trước: `expected=12, observed unique=12, matched=11, missing=1, unexpected=1, observed_sum=2799`.
- Sau: đã bổ sung/sửa gì, event IDs nào được di chuyển hoặc correction, source approval nào, amount delta đổi thế nào.
- Quality gate của run cũ và mới, reason/diff, consumer nào cần backfill hoặc retract.

Không ghi đè run cũ khiến batch “chưa từng thiếu e12”. Nếu e99 thật sự là giao dịch đúng của ngày khác, phải chuyển **theo business-date source contract**, không sửa field của raw và không coi nó là e12.

### 12.3. Điều kiện đóng incident

Một incident count/total mismatch chỉ nên đóng khi:

1. Có root cause và bằng chứng **source/partition/event** rõ.
2. Correction hoặc manifest amendment được **owner** duyệt với version và thời gian hiệu lực.
3. Đã chạy lại đúng grain/cutoff, tính cả receipt surplus/extra/missing.
4. Các rule bắt buộc PASS hoặc có waiver đúng phạm vi và hạn.
5. Downstream đã được thông báo/backfill nếu trước đó có provisional publish.
6. Audit records trước và sau đầy đủ, không còn trạng thái pending “vô chủ”.

### 12.4. Không sửa bằng cách “ép số”

Những cách xử lý sai:

- Thêm một dòng giả 250 để totals khớp dù không có event e12 có thẩm quyền.
- Xóa e99 nhưng bỏ qua thiếu e12, sau đó chỉ so tổng matched với một control total bị thay đổi.
- Gán giá trị `NULL` amount thành 0 để không ảnh hưởng SUM.
- Lấy `ABS(amount)` để mọi giao dịch SALE dương theo rule.
- Bỏ tất cả quarantined/late events khỏi mẫu số expected.
- Thay tolerance từ 0 lên 1.000 sau khi thấy delta 749 mà không có approval.
- Ghi expected manifest bằng chính actual destination counts.

Các cách này có thể giúp dashboard đẹp nhưng **không đưa dữ liệu về trạng thái đúng, đầy đủ và nhất quán**.

## 13. Giám sát nhiều batch: số liệu nào và cảnh báo ra sao?

### 13.1. Dashboard tối thiểu

| Nhóm chỉ số | Công thức/đơn vị | Nguyên tắc mẫu số |
|---|---|---|
| **Manifest readiness** | Tỷ lệ partitions có manifest signed/closed. | Partitions kỳ vọng, kể cả partition không có raw. |
| **Logical event presence** | `matched expected IDs/expected IDs`. | Chỉ khi expected IDs có thẩm quyền. |
| **Receipt redelivery surplus** | Verified duplicate receipts / physical receipts. | Không trộn với duplicate conflicting payload. |
| **Count mismatch** | `observed_unique_n - expected_n`. | Cùng scope source/tenant/date/partition. |
| **Missing IDs** | `|E\\O|` count/rate. | Denominator expected IDs, không phải observed. |
| **Unexpected IDs** | `|O\\E|` count/rate. | Denominator observed IDs, có evidence nguồn. |
| **Mispartitioned events** | Matched ID nhưng partition sai. | Các ID cùng scope có phân loại expected/observed. |
| **Control total delta** | `observed_total - expected_total`. | Cùng currency/event type/scale/version. |
| **Absolute row difference** | `Σ ABS(actual-expected)` per ID. | Chỉ khi có expected amount từng ID độc lập. |
| **Partition closure lag** | Thời gian actual last arrival − source watermark/cutoff. | Theo business partition và SLA. |
| **Quarantine/review count** | Events ở trạng thái chưa publish. | Grain logical events, không phải receipt attempts. |
| **Backfill/replay backlog** | Partitions chưa reconcile sau correction. | Có owner, tuổi và severity. |
| **Unexpected partition count** | Partition có data nhưng manifest không có. | Partition universe là hợp hai phía. |

Nếu expected set chỉ có counts/totals, **không hiển thị matched ID coverage=100%** khi không có dữ liệu để tính. Ghi `NOT_EVALUATED_NO_ID_MANIFEST`. Dashboard cần thể hiện phiên bản manifest, cutoff, rule/tolerance và `last_successful_run`, tránh người dùng đọc nhầm kết quả cũ là trạng thái mới.

### 13.2. Phân loại cảnh báo

| Alert | Ví dụ | Điều tra trước |
|---|---|---|
| `MISSING_EXPECTED_BATCH` | Không có raw partition mặc dù manifest đã closed. | Ingestion/connector, offsets, ACL, source watermark. |
| `COUNT_MISMATCH` | Expected STORE 5, observed 4. | Missing/extra IDs, duplicate, events bị filter. |
| `KEY_SET_MISMATCH` | Expected STORE 5, observed STORE 5 nhưng e12 thiếu/e99 thừa. | Anti-join IDs, taxonomy/date assignment. |
| `CONTROL_TOTAL_MISMATCH` | STORE expected 830, observed 1.579. | Currency/unit, source corrections, extra/missing, row values. |
| `PARTITION_NOT_CLOSED` | Expected APP 3, snapshot APP chưa qua watermark. | Late arrival, cutoff/SLA; không tự gắn final FAIL quá sớm. |
| `RECEIPT_RETRY_SPIKE` | 14 receipts cho 12 logical IDs và tăng nhanh hơn lịch sử. | Transport redelivery, broker ACK, dependency outage. |
| `CDC_VERSION_CONFLICT` | Cùng ID/version payload khác. | Source sequence, revision contract, quarantine. |
| `UNKNOWN_CURRENCY_OR_EVENT_TYPE` | USD đi vào batch VND/SALE. | Source routing và hợp đồng chuyển đổi, không cộng gộp. |
| `MISSING_CONTROL_EVIDENCE` | Dashboard cho PASS nhưng không có manifest version/source signature. | Quy trình chốt và provenance của control total. |
| `BACKFILL_STILL_UNRECONCILED` | Retry hoàn tất nhưng total vẫn mismatch. | Re-evaluation/consumer state, idempotency và late correction. |

### 13.3. Hai tình huống không nên dùng cùng ngưỡng

- Một luồng tài chính yêu cầu **zero missing event IDs**, zero unexpected và **exact total** theo currency trước khi phát hành ledger. Một delta nhỏ có thể trọng yếu.
- Một dashboard exploratory có thể chấp nhận publish **partition PASS độc lập** hoặc provisional metrics với nhãn missing/coverage và kiểm soát backfill.

Không tồn tại “sai lệch dưới 1% luôn chấp nhận được” cho mọi dữ liệu. Ngưỡng phải được owner/consumer phê duyệt theo criticality, sample size, số tiền/tác động và contract nguồn, và được version hóa để tái hiện.

### 13.4. Tránh Simpson’s paradox và mix shift khi gộp partition

Một tỷ lệ quality pass chung có thể giảm vì tỷ trọng STORE tăng dù quality theo từng channel cải thiện. Do đó:

- Báo `expected_n, observed_n, matched_n` và control total **theo partition**.
- Báo `partition_share` và thay đổi cơ cấu nguồn giữa hai ngày.
- Không chỉ `AVG(partition_pass_rate)` rồi gọi là overall record pass rate; cần mẫu số đúng cho pooled rate.
- Nếu muốn so hiệu năng DQ nội tại, có thể chuẩn hóa theo **fixed reference mix** có version; giữ riêng tỷ lệ thực tế.
- Không dùng sự thay đổi cơ cấu hợp lệ để biện minh cho event IDs không khớp hoặc control total sai.

**Sự dịch chuyển phân bố là tín hiệu; sai lệch đối soát so với manifest có thẩm quyền là một phép kiểm khác.** Cả hai nên có mặt trên dashboard, không được tự biến một chỉ số thành kết luận cho chỉ số kia.

## 14. Bài thực hành

Các bài tập sử dụng golden dataset ở mục 3: expected `e01–e12` (12 events, tổng 2.050 VND), 14 receipts `r01–r14` với hai redelivery đã xác minh của e03/e09, một unexpected e99/999 và một missing e12/250. Các bản ghi còn lại có amount, currency và partition như manifest. Khi đề thay dữ liệu, đó là **kịch bản độc lập**, không tích lũy thay đổi giữa các bài nếu không nói rõ.

### Bài 1 — Count có thể đánh lừa như thế nào?

1. Tính expected logical count, physical receipt count, observed distinct event IDs, matched IDs, missing IDs và unexpected IDs.
2. Tại sao `COUNT(DISTINCT event_id)=expected_count` **không chứng minh** batch đầy đủ?
3. Liệt kê rõ `E∖O` và `O∖E`.
4. Tính matched coverage, unexpected rate trên observed và redelivery surplus rate trên raw receipts.
5. Nếu chỉ dùng `COUNT(*)` trên bảng raw receipts, batch lệch bao nhiêu dòng so với expected?
6. Nếu hai receipt trùng ID nhưng khác payload, có được đếm chúng thành verified redelivery surplus không?
7. Nếu nguồn chỉ có expected count 12, không có ID list, bạn có thể kết luận chính xác sự kiện nào bị thiếu không?

### Bài 2 — Control totals theo population

1. Tính expected amount theo WEB, APP, STORE và toàn batch.
2. Tính tổng amount trên **raw receipts**, **observed unique events**, và **matched expected events**.
3. Tính delta observed unique − expected, và matched − expected.
4. Giải thích ba thành phần làm raw total lệch expected: receipt trùng e03, receipt trùng e09, extra e99, thiếu e12.
5. Nếu chỉ loại e99 nhưng chưa nhận e12, total nào còn thiếu và thiếu bao nhiêu?
6. Có được dùng `ABS(amount)` và `COALESCE(amount,0)` mặc định để control total khớp không?
7. Hai kỳ dùng `USD` và `VND`. Có được cộng totals rồi báo một số chung không?

### Bài 3 — Đối soát partition và mapping sai

1. Lập bảng expected count/sum, observed unique count/sum và matched count/sum của WEB, APP, STORE.
2. Vì sao STORE expected count=5 và observed unique count=5 vẫn có sai lệch?
3. Nếu nguồn thay channel e10 từ STORE thành WEB (không có version change hợp lệ), những partition nào bị ảnh hưởng? Sự kiện còn được tính matched global theo ID không?
4. Nếu đổi tên APP thành MOBILE_APP theo taxonomy v2, cần làm gì để so với manifest taxonomy v1?
5. Nếu APP không có một event nào tới, query `GROUP BY channel` trên raw sẽ xử lý thế nào? Làm sao báo partition APP với observed=0?
6. Nếu e02 và e10 hoán đổi channel trong khi giữ event IDs và amount, `COUNT` trên WEB/STORE có đổi không? `SUM` trên WEB/STORE có đổi không?
7. Nếu có nhiều events cùng amount và hoán đổi partition sao cho counts/sums vẫn khớp, loại kiểm tra nào mới nhận ra sai membership?

### Bài 4 — SQL tự chứa và truy vấn production

1. Chạy CTE ở mục 8.1. Xác nhận bốn dòng gồm APP, STORE, WEB và `__ALL__`.
2. Đối chiếu `conflicting_event_ids=0`, `raw_receipts=14` và `verified_redelivery_surplus=2`.
3. Thay r13 amount từ 130 thành 131 nhưng giữ event ID e09/version v1, quan sát `payload_variants` và trạng thái preflight; có được công bố control totals chính thức không?
4. Bỏ e99 khỏi raw nhưng vẫn giữ e12 trong expected; STORE observed unique count/sum thay đổi ra sao?
5. Thêm receipt e12/STORE/250 khi vẫn giữ e99; count và sum phản ánh điều gì?
6. Trong truy vấn production, vì sao phải có `FULL OUTER JOIN` hoặc hai anti-joins để phát hiện partition ngoài manifest?
7. Bảng expected có duplicate key nhưng query vẫn JOIN được. Vì sao phải preflight trước khi đếm?
8. Nếu manifest chỉ cung cấp tổng count/amount theo partition, phần SQL ID-level ở mục 9.3 có thực sự áp dụng được không?

### Bài 5 — Java 17 và những bất biến

1. Chạy `BatchControlDemo` với manifest và receipts đã cho, đối chiếu kết quả với PostgreSQL.
2. Shuffle thứ tự 14 receipts. Kết quả counts và totals có thay đổi không?
3. Bỏ r12, xác định phần nào thay đổi và phần nào giữ nguyên.
4. Sửa r13 thành e09/STORE/131 với cùng version, tại sao Java không dùng `MIN(receipt_id)` để lấy 130?
5. Chuyển receipt e10 sang WEB, có bao nhiêu `mispartitionedEventIds`?
6. Thêm một expected ID trùng trong manifest. Điều gì phải xảy ra?
7. Bổ sung record có amount `NULL` ở một receipt. Nên xử lý thế nào và vẫn bảo toàn grain nào?
8. Nếu run chứa hai tenants cùng `event_id=e01`, việc index theo event ID trần trong Java dẫn đến vấn đề gì?

### Bài 6 — Chênh lệch cộng bù

Cho APP có ba matched events:

```text
event_id  expected_amount  observed_amount
e05      120              130
e06      180              170
e07      220              220
```

1. Tính count, SUM expected và SUM observed.
2. Tính signed total delta, sum absolute row differences và mismatched row count.
3. Những rule nào PASS và những rule nào FAIL nếu manifest amounts per-ID đủ tin cậy?
4. Vì sao hash/digest có thể bổ trợ nhưng không thay thế kiểm tra grain/canonicalization và expected manifest?
5. Nếu reference amounts thực ra được tính từ chính destination records bằng cùng mapping sai, liệu các totals khớp có chứng minh accuracy không?
6. Với expected total = 0, có được tính relative delta bằng cách chia cho 1 không?

### Bài 7 — Watermark, đến muộn và CDC

1. Một partition của ngày 09/12 chưa qua watermark và còn trong allowed lateness. Có nên kết luận final count FAIL ngay không?
2. Sau SLA, partition expected 100 events nhưng mới nhận 60. Tính presence và thiếu; trạng thái gợi ý?
3. e12 đến ngày 10/12 nhưng business_date là 09/12. Phải thuộc partition nào?
4. e99 là giao dịch thật của ngày 10/12 nhưng bị gắn nhãn batch 09/12. Có được đổi e99 thành e12 để tổng ngày 09/12 khớp không?
5. Một logical order phát `INSERT`, `UPDATE`, `DELETE`. Khi manifest đếm một order current state, có được lấy raw change count=3 để đối soát trực tiếp không?
6. Khi có correction version 2, bạn lưu những ID/cutoff/versions nào để chạy lại có thể kiểm toán?
7. Nếu một source không có expected manifest đã đóng, dashboard có nên báo `PASS`, `FAIL` hay `NOT_EVALUATED` cho final reconciliation?

### Bài 8 — Quality gate và vận hành

1. Dựa vào dataset gốc, đề xuất kết quả cho `BC-LOGICAL-COUNT`, `BC-EVENT-SET`, `BC-PARTITION-COUNT` và `BC-CONTROL-TOTAL`.
2. Nếu consumer hỗ trợ publish từng partition độc lập, partition nào có thể được xem xét phát hành? Điều kiện gì vẫn cần đáp ứng?
3. Nếu batch có tỷ lệ matched coverage 99,99% nhưng thiếu một event giá trị rất lớn, có được coi mặc định là PASS?
4. Nếu người vận hành tăng amount tolerance lên 1.000 để delta 749 được PASS, rủi ro là gì?
5. Nêu hai trường hợp `NOT_EVALUATED` hợp lý; nêu hai trường hợp `FAIL` sau khi đã có evidence.
6. Với một partition thiếu source data, owner cần kiểm tra những gì: manifest, offset, watermark, filter, ACL, source release?
7. Hãy viết một thông báo nội bộ, ngắn gọn, giải thích vì sao batch có counts bằng nhau vẫn bị HOLD.

### Bài 9 — Thiết kế dữ liệu giám sát và khả năng tái hiện

Một nhóm phát triển đề xuất chỉ có bảng:

```text
batch_quality(batch_id, expected_count, actual_count, is_pass)
```

1. Liệt kê ít nhất 12 thuộc tính/metadata còn thiếu để đối soát đáng tin cậy.
2. Thiết kế bảng chi tiết partition-level có khóa unique và số expected/observed/matched.
3. Nêu ba cách phát hiện mất **toàn bộ** một partition.
4. Nêu ba nguyên nhân khác nhau khiến raw count cao hơn expected count.
5. Nếu source bổ sung e12 và loại e99 theo correction, tính kết quả mới của count/sum/coverage; cần phát hành thông tin replay nào?
6. Vì sao không được overwrite quyết định FAIL cũ?
7. Viết tối thiểu năm dashboard metrics có **mẫu số rõ ràng**.

## 15. Đáp án và hướng dẫn giải

### 15.1. Bài 1 — Đếm theo đúng grain

| Metric | Kết quả |
|---|---:|
| Expected logical events | **12** |
| Physical receipts | **14** |
| Observed unique event IDs | **12** |
| Matched IDs | **11** |
| Missing expected IDs | **1**, e12 |
| Unexpected IDs | **1**, e99 |
| Verified redelivery surplus | **2**, r12 và r13 |

\[
E\setminus O=\{e12\},\qquad O\setminus E=\{e99\}.
\]

\[
\mathrm{MatchedCoverage}=\frac{11}{12}\approx91{,}67\%.
\]

\[
\mathrm{UnexpectedRate}=\frac{1}{12}\approx8{,}33\%,\quad
\mathrm{RedeliverySurplusRate}=\frac2{14}\approx14{,}29\%.
\]

Physical count trừ expected là `14−12=+2`, nhưng **hai receipt dư thực tế là redelivery**; đồng thời có một unexpected logical event và một expected event missing. Không suy ra có hai doanh số mới. Số observed unique bằng expected vì `+1 unexpected−1 missing=0`.

Nếu cùng event ID/version có payload khác, không tính “verified duplicate receipt”; phải đánh conflict và giữ evidence. Nếu chỉ có `expected_count=12` mà không có expected IDs, không có căn cứ chỉ rõ e12, cho dù số đếm đã khớp; phải báo hạn chế **COUNT_ONLY**.

### 15.2. Bài 2 — Các tổng theo population

Expected amount: WEB **700**, APP **520**, STORE **830**, toàn batch **2.050 VND**.

```text
Matched expected events:       1.800
Observed unique events:        2.799
Raw physical receipts:         3.129
Expected control total:        2.050

Matched minus expected:         -250
Observed unique minus expected: +749
Raw receipts minus expected:  +1.079
```

Giải thích:

\[
3129-2050=+200\text{ (r12)}
+130\text{ (r13)}
+999\text{ (e99)}
-250\text{ (e12 missing)}
=1079.
\]

Nếu loại **e99** đúng bằng quyết định có bằng chứng nhưng vẫn chưa có **e12**, observed unique total chỉ còn **1.800**, thiếu **250** so với expected. Không tự tạo một event giả amount250 hoặc sửa control total cho khớp. `ABS(amount)` biến dấu có thể sai nghiệp vụ, `COALESCE(NULL,0)` biến missing thành giá trị 0 giả; cả hai cần rule riêng, không dùng để che lỗi. Không cộng USD và VND nếu chưa chuyển đổi tỷ giá/đơn vị theo contract được phê duyệt; thường nên đối soát **theo currency**.

### 15.3. Bài 3 — Partition membership

| Channel | Expected count/amount | Observed unique count/amount | Matched count/amount |
|---|---|---|---|
| WEB | 4 / 700 | 4 / 700 | 4 / 700 |
| APP | 3 / 520 | 3 / 520 | 3 / 520 |
| STORE | 5 / 830 | 5 / 1.579 | 4 / 580 |

STORE có e12 missing và e99 unexpected; hai sự kiện này **bù trừ count**, không bù trừ amount. Nếu e10 chuyển sai từ STORE sang WEB:

- Event e10 **vẫn có ID trong cả hai tập**, không phải missing global.
- `mispartitioned_event_count=1`, vì expected channel STORE nhưng observed WEB.
- WEB observed count tăng từ **4 lên 5**, amount từ **700 lên 870**.
- STORE observed count giảm từ **5 xuống 4**, amount từ **1.579 xuống 1.409**.
- Trong phép đối soát theo partition, e10 bị tính **missing in STORE** và **unexpected in WEB**; e12 vẫn missing, e99 vẫn unexpected.

Nếu APP đổi tên thành MOBILE_APP theo taxonomy v2, trước tiên xác minh mapping, effective date và source approval. Sau đó so trên **common taxonomy version** hoặc tách giai đoạn cutover; không được coi mọi APP biến mất là nguồn lỗi nếu chỉ là rename.

Nếu APP không có raw event nào, `GROUP BY observed channel` không tạo dòng APP. Phải dùng **manifest partition universe LEFT JOIN observed** để có APP với observed 0, expected3, expected amount520.

Nếu hoán đổi channel của e02 (WEB 150) và e10 (STORE 170), **số dòng theo mỗi partition không đổi**, nhưng:

- WEB amount tăng **+20** (700→720).
- STORE amount giảm **−20** (1.579→1.559 trên observed có e99).
- Global observed sum không đổi; membership sai ở hai IDs.

Nếu các amounts được hoán đổi cùng lúc hoặc bằng nhau, counts và sums theo partition **cũng có thể khớp**. Kiểm tra `(event_id, expected_partition)` hoặc digest canonical theo khóa mới phát hiện được.

### 15.4. Bài 4 — Kết quả CTE và thay đổi input

Truy vấn mục 8.1 trả APP, STORE, WEB và `__ALL__` theo `ORDER BY GROUPING,channel`. Tổng `expected_n=12, observed_unique_n=12, matched_n=11, missing=1, unexpected=1`, amount expected **2.050**, observed **2.799**, matched **1.800**. Preflight `conflicting_event_ids=0`, raw receipts **14**, verified redelivery surplus **2**.

Nếu r13 đổi amount thành 131 với cùng identity/version nhưng r09 vẫn 130, `payload_variants(e09)=2`. Query **không chọn representative e09**, preflight `conflicting_event_ids=1`. Dù truy vấn demo vẫn có thể trả một bảng số sau khi loại conflict, kết quả ấy **không được chứng nhận hoàn chỉnh**; phải quarantine e09 conflict và re-evaluate sau phân giải.

Bỏ r14/e99:

```text
Physical receipts:           13
Received unique events:      11
Matched expected IDs:        11
Missing expected IDs:         1
Unexpected IDs:               0
STORE observed unique:        4 / 580
Global observed unique sum:   1800
```

Thêm receipt e12/STORE/250 trong khi **vẫn giữ e99**:

```text
Physical receipts:           15
Received unique events:      13
Matched expected IDs:        12
Missing expected IDs:         0
Unexpected IDs:               1
Observed unique sum:          3049
Observed minus expected:      +999
```

Lấp missing e12 chưa đủ: phải xử lý extra e99. `FULL OUTER JOIN` hoặc hai anti-joins giúp giữ cả phân vùng expected không có actual và actual không có manifest. Duplicate expected keys tạo row multiplication hoặc làm mẫu số sai; phải reject preflight. Không có expected ID manifest thì **không chạy ID-level reconciliation như thể danh sách ấy tồn tại**; chỉ làm count/total hoặc xin thêm bằng chứng nguồn.

### 15.5. Bài 5 — Java 17

Kết quả `BatchControlDemo` đối chiếu PostgreSQL:

```text
expected=12
receivedUnique=12
physical=14
redeliverySurplus=2
matched=11
missing=1
unexpected=1
mispartitioned=0
expectedTotal=2050
observedUniqueTotal=2799
matchedObservedTotal=1800
rawReceiptTotal=3129
delta=749
```

Shuffle thứ tự không đổi kết quả vì dữ liệu được đưa vào maps theo ID và partition được xuất bằng `TreeMap`. Bỏ r12 làm physical receipts **13**, verified redelivery surplus **1**, raw receipt total **2.929**; expected/observed logical/missing/extra/totals trên canonical giữ nguyên.

Nếu r13 khác amount với r09, hàm từ chối `NOT_EVALUATED_CONFLICTING_EVENT` thay vì lấy min receipt ID. Chuyển e10 sang WEB làm `mispartitionedEventIds=1`. Expected ID trùng bị reject. Amount null/khác đơn vị là input contract error: trong production giữ raw receipt/evidence ở quarantine, ghi invalid count và đánh related amount control `NOT_EVALUATED` thay vì xóa record. Java demo fail-fast để không vô tình coi null bằng 0.

Hai tenant T1/T2 cùng e01 là **hai logical events riêng** nếu source ID scoped theo tenant; map bằng ID trần làm gộp sai hoặc báo conflict giả. Production phải dùng khóa composite `(source_system,tenant_id,event_id,source_version policy)`.

### 15.6. Bài 6 — Tổng cộng bù

| Metric | Kết quả |
|---|---:|
| Matched count | 3 |
| Expected SUM | 520 |
| Observed SUM | 520 |
| Signed total delta | **0** |
| Sum absolute row differences | **20** |
| Record mismatch count | **2** |

`COUNT_MATCH` và `CONTROL_TOTAL_MATCH` có thể PASS, nhưng **RECORD_AMOUNT_ACCURACY** phải FAIL cho e05/e06 nếu reference amounts đáng tin. Digest trên canonical rows có thể phát hiện khác biệt nếu cả hai phía cùng encoding, ordering và population, nhưng không thay thế khóa, source-independent manifest hay độ đúng về nghĩa nghiệp vụ. Hai phía cùng chịu một lỗi mapping vẫn có thể khớp **với nhau** nhưng cùng sai so với thực tế.

Expected total = 0 làm relative delta không xác định; dùng absolute delta, gross debit/credit totals hoặc các phép kiểm phù hợp, không tự chia cho 1.

### 15.7. Bài 7 — Timeliness và CDC

Trước khi qua watermark/allowed lateness, một partition chưa hoàn tất nên ở `IN_PROGRESS/NOT_EVALUATED` đối với **final completeness**; vẫn có thể hiển thị observed progress. Sau SLA với expected100 và received60, `presence=60/100=60%`, count gap **40**; nếu manifest có đủ ID list mới xác định được chính xác 40 ID thiếu. Trạng thái gợi ý là **FAIL** cho required presence/control sau khi nguồn chốt.

e12 đến vào ngày 10/12 nhưng thuộc **business_date 09/12**, nên cập nhật/replay logical partition ngày 09/12 trong một **run mới**, giữ ingestion timestamp của ngày 10/12. Không sửa e99 thành e12: ID là identity nguồn, không phải một giá trị để cân sổ.

Ba CDC messages `INSERT/UPDATE/DELETE` không được so trực tiếp với một current-state order count. Cần chọn **CDC change-event control** hoặc **current-state snapshot control**, có tombstone/version semantics. Khi correction version 2 xuất hiện, giữ `run_id,source_event_id,source_version,source_sequence,source_snapshot,knowledge_cutoff,manifest_version,rule_version,previous_result_ref`.

Nếu không có manifest/reference đã chốt, final reconciliation là **NOT_EVALUATED** (và alert source manifest missing sau SLA theo policy), không được lấy observed làm expected để công bố PASS.

### 15.8. Bài 8 — Quality gate và thông báo

Với dataset:

| Rule | Kết luận |
|---|---|
| Logical unique count | PASS: 12 = 12, nhưng đây chỉ là một control. |
| Event ID set | **FAIL**: e12 missing, e99 unexpected. |
| Partition unique counts | PASS theo số count ở WEB/APP/STORE. |
| Control totals | **FAIL**: STORE lệch +749; tổng batch lệch +749. |
| Final batch gate | **HOLD/FAIL**, không chứng nhận toàn batch. |

WEB và APP có thể là **ứng viên publish riêng** nếu nguồn xác nhận hai partition complete và độc lập, rule khác PASS, không có shared dependency/correction ảnh hưởng và consumer hỗ trợ partial release. STORE phải HOLD. Với consumer yêu cầu **toàn ngày đủ mọi partition**, vẫn không publish batch tổng.

Matched coverage 99,99% không tự làm thiếu một giao dịch tài chính trọng yếu trở nên chấp nhận được. Tăng tolerance lên 1.000 **sau khi nhìn delta 749** làm bỏ qua lỗi thật, có thể vi phạm hợp đồng consumer và làm mất tín hiệu; chỉ dùng tolerance có approval, hiệu lực và lý do nghiệp vụ rõ.

`NOT_EVALUATED` hợp lý khi source watermark chưa đóng hoặc không có manifest/currency mapping đủ tin cậy. `FAIL` hợp lý khi sau SLA còn e12 missing có ID manifest, hoặc khi STORE control total lệch +749 với snapshot nguồn/đích tương thích. Triage nên xem manifest/sequence/offsets, connector logs, upstream release, filters, null/invalid rows, retries, quarantine, source watermark, tenant ACL và downstream write status.

Thông báo gợi ý:

> “Batch POS ngày 09/12/2026 đã nhận 14 receipts, tương ứng 12 event IDs phân biệt, bằng số 12 expected. Tuy nhiên chỉ 11 ID khớp manifest: e12 còn thiếu và e99 nằm ngoài batch; hai receipts là redelivery đã xác minh. Tổng tiền theo unique observed là 2.799 VND, cao hơn control 2.050 VND đúng 749 VND, tập trung ở STORE. Vì key-set và amount controls FAIL, batch chưa đủ điều kiện chứng nhận; đề nghị kiểm tra nguồn e12, phân loại e99 và chạy lại reconciliation có version.”

### 15.9. Bài 9 — Schema, nguồn và replay

Bảng chỉ có `expected_count,actual_count,is_pass` thiếu: `run_id/source_system/tenant_id`, business date/timezone, manifest ID/version, cutoff/watermark/closed state, logical grain, source version, idempotency policy, partition key/spec, event type, currency/amount scale, expected/observed/matched sums, missing/extra/mispartitioned counts, tolerance/rule version, evidence, owner/reviewer, audit/replay linkage.

Bảng partition-level tối thiểu:

```text
(run_id, source_system, tenant_id,
 business_date, channel, event_type, currency,
 partition_spec_version, manifest_version)
  -> expected_n, observed_unique_n, matched_n,
     missing_n, unexpected_n,
     expected_amount, observed_amount, matched_amount,
     count_status, key_set_status, total_status,
     cutoff, reason_codes, evidence_ref
```

**Unique key** trên bộ khóa bên trái chỉ đúng nếu mỗi run/version có một result cuối; history attempts phải tách bảng hoặc thêm `evaluation_attempt_id` và chọn final. Phát hiện partition mất hoàn toàn bằng (1) manifest universe LEFT JOIN observed, (2) expected partition file/sequence checklist, (3) source closed/watermark vs arrived-partition inventory.

Raw count cao hơn expected do **transport redelivery**, **extra events ngoài scope**, hoặc **multiple CDC revisions/duplicate logic**; cũng có thể do JOIN fanout. Cần phân biệt từng loại, không giảm chung bằng `DISTINCT`.

Nếu producer bổ sung e12 chính xác và xác nhận e99 thuộc batch khác, tập canonical của batch 09/12 sau correction là `e01–e12`:

```text
Expected logical events:    12
Observed logical events:    12
Matched:                    12
Missing:                     0
Unexpected:                  0
Expected total:           2050
Observed total:           2050
Matched coverage:         100%
STORE observed:          5 / 830
```

Phải tạo **run mới/correction record**, lưu `replay_parent_run`, reason, source/manifest/cutoff versions, raw evidence, approval và ảnh hưởng downstream. Không overwrite run cũ `FAIL` vì nó mô tả trạng thái đúng **tại cutoff ban đầu**, là bằng chứng quan trọng cho SLA/timeliness.

Dashboard ít nhất nên có: matched coverage `matched/expected`; unexpected rate `unexpected/observed unique`; redelivery surplus `verified duplicate receipts/raw receipts`; per-partition count delta và amount delta (cùng currency); missing partitions `missing_expected_partitions/required_partitions`; freshness/watermark lag; control failure count/rate trên **applicable partitions đã closed**; replay backlog theo owner và tuổi.

## 16. Checklist đưa đối soát batch vào vận hành

### 16.1. Hợp đồng nguồn và ranh giới thời gian

1. **Chốt batch ID và scope:** source, tenant, event type, business date và time zone.
2. **Có manifest độc lập:** expected counts/totals/partitions, source watermark, version và evidence nguồn.
3. **Chốt logical grain:** receipt, CDC event, current snapshot hay business order — không trộn.
4. **Bảo đảm identity:** khóa event/version và policy giải quyết retry, revision, conflict.
5. **Chốt knowledge cutoff:** không để lần chạy cũ tự thay đổi vì late arrival.
6. **Không chứng nhận khi nguồn chưa đóng:** thể hiện pending hoặc provisional với điều kiện hoàn tất rõ.

### 16.2. Count và partition reconciliation

7. **Tách counts:** expected, raw receipts, verified duplicate surplus, received unique, matched, missing, unexpected.
8. **So cả hai chiều ID:** expected→observed tìm missing, observed→expected tìm unexpected.
9. **Không đánh PASS chỉ vì counts bằng nhau:** kiểm tra set/partition membership nếu có nguồn expected IDs đáng tin.
10. **Manifest partition universe đầy đủ:** partition vắng phải có dòng count=0; partition ngoài manifest phải có cảnh báo.
11. **Giữ partition key semantics:** business date/time zone, channel taxonomy, source/tenant, currency và schema version.
12. **Không dùng `COUNT(DISTINCT)` để che conflict:** chỉ gộp redelivery đã xác minh, giữ event revision và payload khác.

### 16.3. Tổng kiểm soát và dữ liệu có kiểu

13. **Chốt total metric:** gross/net amount, quantity, debit/credit, sign, tax/refund và đơn vị.
14. **Dùng số thập phân chính xác:** PostgreSQL `NUMERIC`, Java `BigDecimal` cho tiền.
15. **Không cộng currency khác nhau:** tách theo currency hoặc dùng conversion được duyệt và version hóa.
16. **Theo dõi NULL/invalid:** không tự biến amount thiếu thành 0 hoặc loại khỏi tổng mà không ghi coverage.
17. **Có tolerance rõ:** absolute/relative, zero-denominator policy, scale, rounding và approval.
18. **Không suy accuracy từ `SUM` bằng nhau:** record-level mismatch/absolute error và digest có contract nếu cần.
19. **Không trộn chính xác với độ đầy đủ:** một event có ID khớp vẫn có thể FAIL validity/accuracy.

### 16.4. Quality gates, audit và recovery

20. **Rule catalog có version:** count, key-set, partition, amount, watermark và source presence có outcome riêng.
21. **Gate có severity:** critical missing, unexpected, conflict hoặc total mismatch không bị score tổng che.
22. **Giữ quarantine/retry/review:** mọi logical event đã nhận có disposition được kiểm toán, không chỉ accepted rows.
23. **Quản lý evidence:** manifest, source/destination snapshots, missing/extra IDs và lý do theo quyền phù hợp.
24. **Theo dõi SLA/age:** partition stale, missing after cutoff, replay backlog và owner.
25. **Reproduce trước khi re-evaluate:** chạy lại đúng source data/cutoff/policy, không đọc versions mới rồi giả bộ là kết quả cũ.
26. **Corrections có approval:** late data, đổi batch, taxonomy hay reference phải có run mới, before–after diff.
27. **Không sửa để “ép khớp”:** không bịa event, cắt bỏ extra vô bằng chứng, kéo tolerance tùy tiện hoặc overwrite manifest.
28. **Chỉ chứng nhận scope thực sự đủ:** PASS ở một partition không đương nhiên là PASS của cả batch.

### 16.5. Bốn câu hỏi kiểm tra nhanh

Trước khi phát hành một báo cáo đối soát, người thực hiện phải trả lời được:

1. **Nếu thiếu một event và thừa một event khác, số count có thể vẫn bằng nhau không?** Có — cần kiểm tra tập ID.
2. **Nếu hai giá trị tiền sai theo hai hướng bù trừ, tổng có thể vẫn khớp không?** Có — cần kiểm tra cấp record khi có reference.
3. **Nếu mất cả một partition, chỉ `GROUP BY` trên dữ liệu đã nhận có phát hiện không?** Không — cần partition universe từ manifest.
4. **Nếu đến dữ liệu trễ sau khi batch chốt, có được âm thầm sửa lịch sử sang PASS không?** Không — phải re-evaluate bằng run/version mới và giữ outcome cũ.

**Ghi nhớ:** **Đối soát theo lô** không chỉ là kiểm tra `COUNT(*)` hoặc `SUM(amount)`. Nó là việc chứng minh **đúng population, đúng sự kiện, đúng tổng, đúng phân vùng và đúng thời điểm**. Một batch có thể có 12 event IDs ở cả hai phía mà vẫn thiếu e12, thừa e99; có thể có tổng amount bằng nhau nhưng nhiều record sai; hoặc có partition hoàn toàn vắng mà dashboard không hề thấy. Khi kết hợp **manifest độc lập, kiểm soát grain/idempotency, SQL/Java đối soát hai chiều, total theo currency, watermark và quality gate có bằng chứng**, hệ thống **DATA_QUALITY** mới có cơ sở để phát hiện thiếu, thừa, sai lệch và xử lý theo lô một cách có thể tin cậy, giải thích và kiểm toán.
