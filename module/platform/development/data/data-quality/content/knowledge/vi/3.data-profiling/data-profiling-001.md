# Lập hồ sơ dữ liệu (data profiling) và câu hỏi cần trả lời

Một nguồn đơn hàng có **11 lượt giao dữ liệu**, nhưng khi lọc trùng theo mã sự kiện chỉ còn **10 sự kiện duy nhất**. Báo cáo từ pipeline lại cho biết **100% bản ghi đã được kiểm định định dạng**. Có thể kết luận dữ liệu đầy đủ và sẵn sàng sử dụng không? **Không.** Nguồn đã xác nhận cần có **12 sự kiện**; một sự kiện đến sau cutoff; có hai sự kiện khác ID nhưng cùng khóa nghiệp vụ; một giá trị tiền bằng 0; một currency khác hợp đồng; và một số trường chỉ bắt buộc trong từng tình huống.

Đây là lúc cần **data profiling – lập hồ sơ dữ liệu**: khảo sát có hệ thống về **cấu trúc, thành phần, phân bố, quan hệ, thời gian và mức tin cậy của dữ liệu**, nhằm biết *đang có gì*, *thiếu gì*, *điều gì khác kỳ vọng*, *điều gì còn chưa thể khẳng định* và *cần hỏi ai trước khi viết quy tắc*. Profiling không dừng ở đếm `NULL` hoặc kiểm tra định dạng; nó là cầu nối giữa **khám phá dữ liệu** và **thiết kế kiểm soát chất lượng theo mục đích sử dụng**.

Bài **“Lập hồ sơ dữ liệu (data profiling) và câu hỏi cần trả lời”** thuộc chương **Khảo sát dữ liệu**, mô-đun **DATA_QUALITY**. Phạm vi mô-đun gồm **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thực hành data profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline bằng **SQL và Java**. Các bản ghi, nguồn tham chiếu, tên tổ chức, ngưỡng và thời gian trong bài đều là **fixture giả định để học**, không phải dữ liệu hoặc quy định production.

> **Nguyên tắc:** Mỗi kết luận profiling cần ghi rõ **population/grain, thời điểm chụp, tử số/mẫu số, chính sách NULL/N/A/UNKNOWN, bằng chứng nguồn, phiên bản quy tắc và giới hạn đo lường**. Con số đẹp từ một tập dữ liệu không đầy đủ có thể gây quyết định sai.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích data profiling, phân biệt với validation, data quality testing, monitoring và root-cause analysis.
2. Đặt câu hỏi về **nguồn, chủ sở hữu, mục đích sử dụng, hợp đồng dữ liệu, đơn vị quan sát (grain), khóa, thời gian và reference** trước khi chạy truy vấn.
3. Chọn **population và denominator** đúng cho từng chỉ số; không dùng delivery attempts làm canonical event counts.
4. Phân tích **schema, kiểu dữ liệu, dữ liệu thiếu, miền giá trị, tính duy nhất, phân bố, độ mới, tính kịp thời, tính nhất quán và độ chính xác có bằng chứng**.
5. Tách `NULL`, blank, malformed, không áp dụng, chưa đo được và phụ thuộc chưa xác định.
6. Đối soát **expected source** với observed bằng verified manifest; phân biệt late arrival với never observed.
7. Khảo sát theo tenant/source/partition/time window để phát hiện **lỗi tập trung**, không chỉ nhìn tỷ lệ tổng.
8. Dùng thống kê mô tả như count, distinct, min/max, median, percentile, histogram và nhóm ngoại lệ mà không gọi ngay mọi outlier là lỗi.
9. Đánh giá **sampling/full scan, sai số xấp xỉ, tính đại diện và rủi ro bỏ sót sự kiện hiếm**.
10. Xây bộ câu hỏi khảo sát phù hợp từng dimension chất lượng và nguồn dữ liệu.
11. Tổ chức **profile report có thể tái lập** và chuyển các phát hiện thành **giả thuyết, quy tắc, tests và yêu cầu xác minh**.
12. Viết PostgreSQL 15+ SQL và Java 17 để khảo sát một fixture có manifest, retry, duplicate business key, conditional requiredness và reference.
13. Diễn giải đúng **90 rule observations = 73 PASS + 9 FAIL + 2 UNKNOWN + 6 N/A** trên 10 canonical events × 9 rules mà không nhầm với 9 sự kiện lỗi.
14. Thiết lập baseline/monitoring sau khi đã biết ý nghĩa chỉ số, giữ quyền riêng tư và bảo vệ evidence.
15. Giải các bài tập có lời giải, kiểm tra lại dữ liệu bằng các bảng kết quả kỳ vọng.

## 2. Data profiling là gì và **không** phải là gì?

**Data profiling** là hoạt động thăm dò có phương pháp để mô tả đặc tính thực tế của một tập dữ liệu và kiểm tra giả thuyết về nó. Kết quả thường gồm **thống kê và bằng chứng**, ví dụ:

- Tổng records, distinct identities, completeness theo partition và source manifest.
- Trường nào thiếu, rỗng, sai kiểu, sai miền, sai unit.
- Tập giá trị hợp lệ/giá trị xuất hiện mới; min, max, median, p90, tần suất.
- Khóa trùng, các nhóm many-to-one bất ngờ, tỷ lệ tham chiếu không khớp.
- Tỷ lệ đến muộn, khoảng trễ, watermark và freshness.
- Quan hệ giữa các trường: status và email, amount và currency, event-time và receipt-time.
- Chất lượng bằng chứng: nguồn authoritative hay chỉ là sample/ước lượng.

**Profiling chủ yếu nhằm phát hiện, mô tả và đặt câu hỏi**. Một phân bố có giá trị lớn có thể là giao dịch hợp lệ, không tự động là lỗi. Ngược lại, một trường có 0% NULL vẫn có thể có 100% giá trị sai ý nghĩa nghiệp vụ.

### 2.1. Phân biệt năm hoạt động thường bị gọi chung là “kiểm tra dữ liệu”

| Hoạt động | Câu hỏi trọng tâm | Đầu ra |
|---|---|---|
| **Profiling** | Dữ liệu thực tế có đặc điểm gì? | Hồ sơ, outliers, giả thuyết |
| **Contract/quality-rule design** | Điều kiện nào được phép/không được phép? | Business rule, metric contract |
| **Validation/testing** | Dữ liệu và engine có tuân hợp đồng? | PASS/FAIL/UNKNOWN có oracle |
| **Monitoring** | Chất lượng và khả năng đo có thay đổi theo thời gian? | Baseline, alert, run history |
| **Root-cause analysis** | Tại sao vi phạm xảy ra? | Timeline, evidence, causal hypothesis |

Một câu SQL `WHERE amount_minor=0` có thể giúp **profile** phát hiện giá trị 0; chỉ khi hợp đồng khẳng định số tiền đơn hàng đã xác nhận phải `>0` thì nó trở thành **vi phạm hợp lệ**. Profiling và rule design có quan hệ chặt chẽ nhưng không thay thế nhau.

### 2.2. Các ranh giới quan trọng

- **Format ≠ validity:** chuỗi `'2026-02-31'` trông giống ngày nhưng không phải ngày hợp lệ.
- **Validity ≠ accuracy:** số tiền `2000` đúng kiểu và dương nhưng ledger có thẩm quyền xác nhận `2500`.
- **Completeness trường ≠ completeness nguồn:** 100% event IDs trong bảng không NULL vẫn có thể thiếu hai sự kiện nguồn.
- **Uniqueness sự kiện ≠ uniqueness nghiệp vụ:** khác event IDs nhưng cùng order ID có thể trùng nghiệp vụ.
- **Freshness ≠ timeliness:** bảng vừa cập nhật không có nghĩa các event đã đến trước cutoff.
- **Một rule PASS ≠ record ready:** số tiền dương không khẳng định currency đúng.
- **Không phát hiện lỗi ≠ không có lỗi:** có thể đơn giản là chưa đo hoặc thiếu reference.

## 3. Bắt đầu bằng câu hỏi “Dữ liệu để làm gì?”

Trước một lệnh `SELECT COUNT(*)`, cần hỏi **mục tiêu của consumer**:

| Consumer/use case | Ưu tiên | Ví dụ câu hỏi |
|---|---|---|
| Finance settlement | Độ chính xác tiền, đầy đủ nguồn, duy nhất nghiệp vụ, cutoff | Có thiếu giao dịch hoặc nhân đôi tiền? |
| Customer 360 | Customer ID, referential integrity, entity matching | Có liên kết đúng mỗi order với customer? |
| Operational dashboard | Độ mới, số lượng, status hợp lệ | Hệ thống có phản ánh vận hành kịp thời? |
| Fraud investigation | Ngoại lệ, provenance, event time | Giá trị lớn là thật hay lỗi nguồn? |
| ML feature pipeline | Missingness, distribution/drift, leakage, training-serving parity | Feature có thay miền/mẫu không? |
| Audit/compliance | Lineage, lịch sử phiên bản, quyền truy cập | Có thể dựng lại snapshot và giải thích quyết định? |

Không có một ngưỡng chất lượng duy nhất phù hợp mọi consumer. Một dashboard exploratory có thể được phép đọc tập con có chú thích; Finance full-source có thể cần **zero critical duplicates** và manifest đầy đủ. **Profiling cần xác nhận mục đích**, không tự ban hành acceptance policy.

### 3.1. Sáu câu hỏi vào việc

1. Tập dữ liệu được dùng cho **quyết định nào** và ai chịu trách nhiệm nếu sai?
2. Cái gì là **một bản ghi logic**: HTTP attempt, event, order, line item hay fact?
3. Cái gì được xem là **nguồn đúng** cho kỳ vọng về số lượng, ngữ nghĩa, currency và timestamp?
4. Cần **mức đầy đủ/tính kịp thời** nào trước khi consumer sử dụng?
5. Các quy tắc nào đã được **business owner phê duyệt**, quy tắc nào mới là giả thuyết profiling?
6. Nếu phát hiện lỗi, ai có thể **sửa nguồn hoặc reference có thẩm quyền**?

## 4. Xác định grain trước khi đếm

Một sự kiện có thể tồn tại nhiều lần ở các tầng:

```text
source business event
          ↓
delivery attempts / retries
          ↓ identity and payload conflict check
canonical source event
          ↓ quality rule evaluations
event × rule observations
          ↓ consumer-specific disposition
accepted / quarantined / pending
          ↓ transformation/aggregation
fact rows / analytic records
```

**Không dùng số hàng của tất cả tầng làm cùng một mẫu số.**

| Grain | Khóa gợi ý | Câu hỏi thích hợp |
|---|---|---|
| Delivery attempt | `attempt_id` | Bao nhiêu lần đã giao? Retry rate? |
| Canonical source event | `(tenant,source,event_id)` | Bao nhiêu sự kiện duy nhất? |
| Business event | `(tenant,source,order_id,event_kind)` | Có duplicate nghiệp vụ? |
| Rule result | `(run,event_id,rule_id,rule_version)` | Đã kiểm đủ rule? |
| Ledger reference | `(reference_snapshot,event_id)` | Có bằng chứng accuracy? |
| Fact | `(publish_revision,business_grain)` | Dữ liệu chấp nhận đã materialize đúng? |

### 4.1. Duplicate transport khác duplicate business

Giả sử E008 có hai attempts D008 và D008R với cùng payload. Đó là **một** canonical event. Nhưng E007 và E009 khác event IDs, cùng order O007: contract cho `SALE_CONFIRMED` một event mỗi business key thì đó là **hai events trong một nhóm trùng nghiệp vụ**.

Chỉ chạy `COUNT(DISTINCT event_id)` trên attempts có thể làm ẩn **same-ID/different-payload conflict**. Nên kiểm payload hash/canonical business fields trước khi dedup; lưu mọi attempts để đối soát vận hành.

## 5. Chụp snapshot và thời gian trước khi đo

Một profile có thể thay đổi chỉ vì dữ liệu tiếp tục chảy vào trong lúc quét. Cần pin:

```text
dataset/source          ORDER_API
tenant                  T1
source snapshot         orders-profile-W0-v1
business event window   [10:00Z,10:10Z)
evaluation as-of        10:20Z
receipt cutoff         10:15Z (inclusive)
manifest version        manifest-W0-v1
reference snapshot      ledger-R1-verified
rule catalog            profile-rules-v1
normalization policy    ascii-blank-v1 (fixture)
timestamp semantics     UTC / Instant
```

Một phép đo ngày hôm qua với reference mới nhất hôm nay **không tương đương** với phép đo dùng historical reference đúng policy. Với nguồn stream, cần phân biệt **event time**, **ingestion/receipt time**, **processing time**, **publish time** và **knowledge-as-of**.

### 5.1. Time semantics nào là câu hỏi khảo sát?

- `event_at` do producer khai báo hay do server ghi?
- Đồng hồ nguồn có thể lệch bao nhiêu?
- Business window là nửa mở `[start,end)` hay hai đầu inclusive?
- Cutoff áp dụng cho first valid receipt hay last retry attempt?
- Event đến muộn có được tính vào eventual completeness không?
- Late event có giữ lịch sử vi phạm cutoff không?
- As-of là thời điểm nhận dữ liệu hay thời điểm chạy lại profiling?
- Source partition có phản ánh event-time partition hay ingestion-time partition?

Câu trả lời phải thành metadata rõ ràng, không dựa vào mặc định múi giờ của máy chạy.

## 6. Fixture thống nhất: 10 canonical events trong nguồn cần 12

Nguồn giả định là `ORDER_API`, tenant `T1`, event kind `SALE_CONFIRMED`. Manifest được xác minh:

```text
P0 expected canonical unique  6
P1 expected canonical unique  6
total expected               12

observed P0                   6
observed P1                   4
total observed               10

received before cutoff:
  P0                          6
  P1                          3
  total                       9

raw delivery attempts        11
identical retries             1 (E008)
canonical unique events      10
same-ID payload conflicts     0
```

Manifest chỉ chứa **counts theo partition**, không cho danh sách đầy đủ expected IDs. Vì vậy **hai IDs chưa nhận tại as-of là chưa xác định**: tuyệt đối không đặt tên hoặc suy số tiền cho chúng.

### 6.1. Dữ liệu sự kiện

Cửa sổ sự kiện là `[2026-12-10T10:00:00Z,10:10:00Z)`. E001…E010 có event time 10:00Z…10:09Z. Mặc định first receipt sau event time 30 giây; E009 nhận 10:17Z (late), E010 nhận **đúng cutoff 10:15Z**. E008 có identical retry lúc 10:19Z.

| Event | Part | Order | Customer | Status | Email | Amount minor | Currency | Đặc điểm |
|---|---|---|---|---|---|---:|---|---|
| E001 | P0 | O001 | C001 | SUBMITTED | NULL | 1.000 | VND | Bình thường |
| E002 | P0 | O002 | C002 | FULFILLED | a@example.test | 2.000 | VND | Ledger ghi 2.500 |
| E003 | P0 | O003 | **'   '** | SUBMITTED | NULL | 3.000 | VND | Customer blank |
| E004 | P0 | O004 | C004 | SUBMITTED | NULL | **0** | VND | Nonpositive |
| E005 | P0 | O005 | C005 | FULFILLED | **NULL** | 5.000 | VND | Thiếu email có điều kiện |
| E006 | P0 | O006 | C006 | **PENDING_X** | NULL | 6.000 | VND | Status unknown |
| E007 | P1 | **O007** | C007 | SUBMITTED | NULL | 7.000 | VND | Trùng business key với E009 |
| E008 | P1 | O008 | C008 | FULFILLED | b@example.test | 8.000 | **USD** | Sai currency; có retry |
| E009 | P1 | **O007** | C009 | SUBMITTED | NULL | 9.000 | VND | Duplicate và late |
| E010 | P1 | O010 | C010 | SUBMITTED | NULL | 10.000 | VND | Nhận đúng cutoff |

**Amount minor** trong fixture được hiểu là đơn vị số nguyên của currency tương ứng; **không được cộng 8.000 USD với VND**. Với chín sự kiện VND, source ledger `ledger-R1-verified` có reference amount cho cả chín: riêng **E002: source 2.000, ledger 2.500 VND**, tám sự kiện VND còn lại khớp. E008 chưa có comparable VND reference nên **accuracy UNKNOWN**, không coi là FAIL vì chênh số học và cũng không cho PASS.

### 6.2. Kết quả nguồn và thời gian

| Partition | Expected | Observed as-of | By cutoff | Missing as-of | Missed cutoff |
|---|---:|---:|---:|---:|---:|
| P0 | 6 | 6 | 6 | 0 | 0 |
| P1 | 6 | 4 | 3 | **2** | **3** |
| **Tổng** | **12** | **10** | **9** | **2** | **3** |

\[
\text{source completeness as-of}
=\frac{10}{12}\times100\approx83{,}3333\%.
\]

\[
\text{source on-time completeness}
=\frac{9}{12}\times100=75\%.
\]

**Ba sự kiện lỡ cutoff** gồm E009 đã đến muộn và **hai source events chưa biết IDs**. Chúng không phải **ba missing-as-of events**. Nếu không có manifest, `10/10=100%` chỉ là mức “đã thấy bao nhiêu trong những gì đã thấy”, không phải source completeness.

## 7. Bộ 30 câu hỏi mở đầu trước khi profile

Đây là checklist dùng trong buổi khảo sát với producer, data steward và consumer. Mỗi câu cần có **owner trả lời, evidence và ghi chú chưa rõ**, không chỉ tick một ô.

| Nhóm | Câu hỏi khảo sát | Vì sao quan trọng |
|---|---|---|
| Nguồn | **Q01.** Data owner và producer là ai? | Quyền xác nhận contract/sửa dữ liệu |
| Nguồn | **Q02.** Nguồn là CDC, batch, API hay stream? | Dạng completeness, late/retry |
| Nguồn | **Q03.** Có source manifest/checksum/sequence không? | Expected count độc lập |
| Nguồn | **Q04.** Snapshot đã final/closed chưa? | Có thể tuyên bố FINAL không? |
| Grain | **Q05.** Một hàng logic đại diện điều gì? | Tránh đếm attempts như events |
| Grain | **Q06.** Khóa nguồn và khóa nghiệp vụ là gì? | Định nghĩa duplicate |
| Grain | **Q07.** Order có nhiều event kinds/versions hợp lệ không? | Không tạo false duplicate |
| Schema | **Q08.** Contract schema và phiên bản nào? | Schema drift |
| Schema | **Q09.** Field nào bắt buộc theo trạng thái? | Conditional completeness |
| Schema | **Q10.** NULL, blank, zero, sentinel có nghĩa khác nhau không? | Missing semantics |
| Domain | **Q11.** Status enum được định nghĩa ở đâu? | Validity |
| Domain | **Q12.** Unit/currency/time zone có cố định không? | Consistency |
| Domain | **Q13.** Amount scale/precision/rounding thế nào? | Monetary correctness |
| Reference | **Q14.** Accuracy đối chiếu nguồn nào có thẩm quyền? | Không tự claim chính xác |
| Reference | **Q15.** Reference có version/effective-time không? | Historical reproducibility |
| Reference | **Q16.** Thiếu reference là FAIL hay UNKNOWN? | Không gộp availability với absence |
| Time | **Q17.** Event time do ai ghi, clock skew bao nhiêu? | Timeliness validity |
| Time | **Q18.** Cutoff inclusive/exclusive? | Boundary |
| Time | **Q19.** First receipt hay last attempt dùng cho SLA? | Retry không che trễ |
| Time | **Q20.** Business window có timezone/mùa vụ gì? | Comparable periods |
| Coverage | **Q21.** Có expected partitions không có row nào? | Left join manifest |
| Coverage | **Q22.** Có quarantined rows bị loại khỏi profile không? | Survivorship bias |
| Profiling | **Q23.** Full scan hay sample? | Sai số/coverage |
| Profiling | **Q24.** Có cần stratify tenant/source/partition? | Lỗi tập trung |
| Profiling | **Q25.** Histogram/percentile nào phù hợp? | Phát hiện bất thường |
| Consumer | **Q26.** Ai dùng trường này và hậu quả khi sai? | Risk-aware thresholds |
| Consumer | **Q27.** Hard gate nào khác WARN? | Publication control |
| Operations | **Q28.** Khi thấy lỗi ai nhận incident? | Actionability |
| Operations | **Q29.** Có run/evidence retention và ACL không? | Audit/privacy |
| Lifecycle | **Q30.** Sau correction/replay ai xác minh đóng lỗi? | Không coi deploy là giải quyết |

### 7.1. Câu hỏi chưa trả lời không được giả định

Ví dụ chưa biết **source order ID có cho phép nhiều event kinds hợp lệ không**, hãy ghi `UNIQUENESS_CONTRACT_PENDING`. Có thể chạy profiling để thấy O007 trùng, nhưng **không phán quyết vi phạm nghiệp vụ** trước khi owner xác nhận uniqueness grain. Trong fixture này giả định `SALE_CONFIRMED` chỉ được một event cho một business key.

## 8. Chọn các cấp độ profiling

| Cấp | Đối tượng | Thống kê thường dùng |
|---|---|---|
| **Dataset** | Toàn nguồn/snapshot | Count, bytes, partitions, freshness, schema |
| **Column** | Một cột | NULL/blank/type/domain, min/max, top values, cardinality |
| **Cross-column** | Hai/nhiều cột cùng event | Conditional requiredness, consistency, correlations |
| **Cross-record** | Nhiều events | Unique keys, sequence gap, duplicates, outliers |
| **Cross-dataset** | Event ↔ ledger/dimension/fact | Referential integrity, reconciliations |
| **Time series** | Nhiều snapshots/windows | Baseline, drift, seasonality, late rates |
| **Operational evidence** | Pipeline/rule engine | Missing checks, idempotency, reference availability |

Một lỗi **schema parse** có thể khiến dòng không bao giờ vào bảng canonical; nếu chỉ profile những dòng parse thành công, tỷ lệ malformed có thể hiện bằng 0. Nên profile **ingest rejections** riêng và đối chiếu số raw attempts/records.

### 8.1. Mô hình câu hỏi tốt

Thay vì hỏi “cột này có tốt không?”, hỏi:

> “Trong snapshot W0 ở grain canonical source event, bao nhiêu event FULFILLED thiếu email sau khi trim, trên bao nhiêu FULFILLED events đã xác minh status, so với nguồn theo cutoff và theo mỗi partition?”

Câu hỏi đã định nghĩa **population, điều kiện áp dụng, phép đo, nhóm và thời gian**; câu SQL và metric contract mới có thể kiểm chứng.

## 9. Khảo sát cấu trúc và schema

Câu hỏi:

- Có đủ required fields, đúng logical types và nullability?
- Cột mới/mất cột có hợp đồng/compatibility không?
- Numeric amount có lẫn chuỗi `"1,000"`, `"1.000"` theo locale?
- Timestamp có offset/time zone, precision và khoảng hợp lý?
- Có unknown fields từ schema evolution hoặc nested repeated fields?
- Một schema version có lẫn nhiều semantic versions khác nhau không?

Bằng chứng:

```text
schema_contract_id
schema_version
source_payload_format
required field set
nullable / conditional requirements
logical type + unit
unknown field policy
parser error count by partition
actual observed type distribution
evidence sample IDs (redacted)
```

### 9.1. Physical type khác semantic type

`amount_minor BIGINT` đúng physical type chưa đủ nếu producer gửi amount theo **cents** nhưng consumer hiểu **đồng**. `event_at TEXT` có thể chứa ISO timestamp hợp lệ, nhưng schema nên xác định typed timestamp và timezone. `customer_id` trông như chuỗi bất kỳ nhưng semantic type là **định danh** có namespace và reference.

### 9.2. SQL metadata để khám phá – không tự coi là contract

```sql
-- Ví dụ nếu bảng thuộc schema kiểm thử "dq_stage".
SELECT column_name,data_type,is_nullable
FROM information_schema.columns
WHERE table_schema='dq_stage'
  AND table_name='order_events'
ORDER BY ordinal_position;
```

Đây là mẫu truy vấn trên bảng **giả định đã tồn tại**; không chạy được nếu không có `dq_stage.order_events`. `information_schema` cho **metadata thực tế**, không khẳng định dữ liệu tuân business contract. Đối chiếu catalog được phê duyệt trước khi kết luận drift.

## 10. Khảo sát completeness: có ba mẫu số khác nhau

**Completeness không chỉ là `NOT NULL`**. Phân biệt:

1. **Source completeness:** đã nhận đủ những gì nguồn cam kết chưa? Denominator = expected source population từ manifest có thẩm quyền.
2. **Attribute completeness:** trong observed canonical population, trường bắt buộc có present không? Denominator tùy unconditional/conditional applicability.
3. **Evaluation completeness:** số rule results đã có trên các event-rule pairs cần kiểm? Denominator = expected required pairs, không tự lấy actual checks làm expected.

### 10.1. Source completeness trên fixture

`expected=12`, `observed=10`, `onTime=9`:

- As-of `10/12≈83,33%`.
- Cutoff `9/12=75%`.
- Missing-as-of **2 by count**, **chưa biết identities/amounts**.
- Missed-cutoff **3 by count**, gồm E009 late và hai unseen.

### 10.2. Attribute completeness không có conditional domain

Customer required trên **10 canonical events**:

```text
present customer (nonblank): 9
missing/blank:               1 (E003)
completeness:              9/10 = 90%
```

E003 chứa `'   '`; kiểm `customer_id IS NOT NULL` đơn thuần sẽ đếm **sai** là present. Cần chính sách chuẩn hóa trim được version hóa, bao gồm xử lý Unicode/NBSP theo yêu cầu.

### 10.3. Conditional completeness của email

Fixture có **8/10 email NULL**, nhưng không nên kết luận “80% vi phạm email”. Rule chỉ yêu cầu email khi `status='FULFILLED'`:

| Status | Số events | Email present | Kết luận theo rule |
|---|---:|---:|---|
| FULFILLED | 3 (E002,E005,E008) | 2 | PASS2, FAIL1 |
| SUBMITTED | 6 | 0 | NOT_APPLICABLE6 |
| PENDING_X | 1 (E006) | 0 | UNKNOWN1 |

**Known-applicable email completeness**:

\[
\frac{2}{3}\times100\approx66{,}6667\%.
\]

**Raw non-null email share** là `2/10=20%`. Hai tỷ lệ khác nghĩa. E006 có status không xác định → **không đủ chứng cứ để biết email có bắt buộc**, do đó UNKNOWN, **không** N/A hoặc PASS.

## 11. Khảo sát validity: domain, range và quan hệ

Một giá trị có thể đúng kiểu nhưng sai ngữ nghĩa:

| Rule/điều kiện | Lỗi fixture | Câu hỏi tiếp theo |
|---|---|---|
| `amount_minor>0` | E004 amount0 | Có refund/free order hợp lệ không? |
| `status∈{SUBMITTED,FULFILLED}` | E006 PENDING_X | Enum mới hay producer bug? |
| `currency='VND'` | E008 USD | Source contract single-currency có đúng? |
| `event_at∈[start,end)` | Không có lỗi | Có event ngoài cửa sổ tại ingest rejects? |
| `email conditional` | E005 thiếu, E006 applicability unknown | Status mapping và policy nào? |

Profiling nên ghi **min/max và các giá trị lạ**, rồi hỏi owner xác nhận rule. Một amount0 có thể hợp lệ cho mô hình trial/free; trong fixture `SALE_CONFIRMED` đã quy định `>0`, nên nó là FAIL.

### 11.1. Bộ câu hỏi cần hỏi cho mỗi trường

- Present khác missing được định nghĩa ra sao?
- Các sentinel như `'N/A'`, `'UNKNOWN'`, `-1` là hợp lệ hay dữ liệu thiếu được mã hóa?
- Kiểu/tập giá trị nào thực sự cho phép? Có version thay đổi không?
- Điều kiện phải áp dụng trên mọi dòng hay chỉ subset?
- Boundary là `>` hay `>=`, có decimal scale/rounding không?
- Khi dependency/reference không sẵn sàng, kết quả là UNKNOWN hay ERROR?
- Vi phạm có chặn consumer hay chỉ cảnh báo?

## 12. Khảo sát accuracy: cần nguồn đối chiếu có thẩm quyền

**Accuracy không thể xác nhận chỉ từ một bảng** nếu thiếu independent trusted truth. Source amount2000 có thể hợp lệ về số học, nhưng ledger có thẩm quyền cho E002 là **2500 VND**.

Ledger fixture:

```text
source snapshot             orders-profile-W0-v1
reference snapshot          ledger-R1-verified
reference grain             (tenant,source,event_id)
reference currency          VND
known-comparable VND events 9
matching                   8
mismatching                1 (E002)
unknown due to wrong unit  1 (E008 USD)

E002:
 source amount 2000 VND
 ledger amount 2500 VND
 signed delta -500 VND
 absolute delta 500 VND
```

Known-comparable accuracy pass rate **8/9≈88,8889%**. PASS share trên toàn observed canonical population **8/10=80%**, nhưng phải kèm **1 UNKNOWN**. Hai tỷ lệ không thay thế nhau.

### 12.1. Câu hỏi bắt buộc trước khi đối chiếu

1. Ledger có thực sự authoritative cho đúng transaction và event-time không?
2. Một source event có thể map tới nhiều ledger entries (fees/refunds/splits) không?
3. Join key có đủ tenant/source và revision không?
4. Reference snapshot/effective-time nào được chọn?
5. Currency, minor units, scale/rounding có đồng nhất?
6. Nếu reference missing, đó là `NOT_FOUND` đã xác minh hay connector timeout?
7. Signed delta, absolute delta và confirmed loss khác nhau thế nào?
8. Có phụ thuộc producer/reference sửa dữ liệu hay chỉ cần re-evaluate rule?

**500 VND absolute discrepancy** chưa được quyền gọi là “thiệt hại”. Nếu reference sai hoặc có adjustment ngoài phạm vi snapshot, cần điều tra trước khi quy trách nhiệm.

## 13. Khảo sát consistency: cùng ý nghĩa có được biểu diễn thống nhất?

Consistency kiểm các dạng:

- **Trong cùng record:** status và email applicability; amount và currency.
- **Giữa records:** cùng customer ID nhưng thông tin đính kèm khác, event state transition không hợp lệ.
- **Giữa nguồn:** source amount vs ledger; source order IDs vs dimension.
- **Giữa tầng pipeline:** canonical event vs fact, timestamp conversions, aggregated sums.
- **Giữa kỳ:** code/reference/unit policy thay nhưng metric series không được version.

Ví dụ E008 amount8000 có `currency=USD`, trong khi hợp đồng nguồn nói chỉ VND. **Đừng tự quy đổi USD sang VND** hoặc coi 8000 là 8000 VND. Một kiểm tra positivity có thể PASS nhưng consistency FAIL, accuracy UNKNOWN.

### 13.1. Data contract cần có unit semantics

```yaml
field: amount_minor
physical_type: BIGINT
semantic_type: money
currency_field: currency_code
expected_currency: VND
minor_unit_policy: approved-currency-scale
rounding_policy: explicit
missing_policy: FAIL
source_contract_version: order-source-v1
```

Nếu không có unit semantics, min/max và SUM có thể hợp lệ với SQL nhưng **sai ý nghĩa nghiệp vụ**.

## 14. Khảo sát uniqueness và identity

Cùng `order_id` xuất hiện hai lần **chưa đủ** để kết luận sai: một đơn hàng có thể có nhiều line items hoặc nhiều event kinds. Phải xác định grain trước.

Fixture quy định **một `SALE_CONFIRMED` event per**:

```text
tenant + source_system
  + normalized_order_id + event_kind
```

Kết quả:

- **10** distinct canonical event IDs.
- **9** distinct business keys.
- **1** duplicate business-key group: O007.
- **2** affected canonical events: E007 và E009.
- **1** identical transport retry E008, **không** phải business duplicate.

### 14.1. Những câu hỏi để tránh false positives

- Cùng order nhưng khác event kind có được tồn tại hợp lệ không?
- Correction/CDC update có kế thừa event ID hay tạo event mới?
- Namespace tenant/source có nằm trong key không?
- Có chuẩn hóa case, dấu cách, Unicode, zero-padding trước khi so không?
- ID NULL/blank xử lý thế nào: invalid, unknown hay một key nhóm riêng?
- Có business key đi qua nhiều partitions không?
- Same-ID but changed payload được lưu thành conflict hay bị `DISTINCT` che?

**Đếm theo partition** có thể bỏ lọt O007 nếu E007 và E009 ở partitions khác nhau. Với uniqueness toàn scope, group theo **business key thực**, không group thêm partition không thuộc hợp đồng.

## 15. Khảo sát timeliness và freshness: hai câu hỏi khác nhau

Một bảng vừa ghi lúc 10:19 có thể chỉ là **retry E008**; nó không chứng minh sự kiện nghiệp vụ mới nhất đã đến.

Fixture:

```text
evaluation as-of                 10:20Z
source event window             [10:00Z,10:10Z)
latest event-time               10:09Z (E010)
latest canonical first receipt  10:17Z (E009)
latest raw attempt              10:19Z (E008 retry)
receipt cutoff                  10:15Z

event-time freshness at as-of  11 minutes
first-receipt recency           3 minutes
raw attempt recency             1 minute

E009 first received at 10:17Z
    → late by 2 minutes after cutoff

E010 first received at 10:15Z
    → on-time if cutoff inclusive
```

Những câu hỏi khác cần khảo sát:

- Độ mới theo **latest eventAt**, **latest first receipt**, hay **last successful batch**?
- SLA được tính theo lịch nguồn, ngày nghỉ, timezone, watermark?
- Có eventAt không hợp lý ở tương lai/quá khứ không?
- Có nhận sự kiện không đúng thứ tự?
- Late event được sửa/reprocess như thế nào?
- Doanh nghiệp phân biệt **on-time completeness** với **eventual completeness** ra sao?

Không dùng `now()` trong một đoạn replay khi muốn tái lập cùng snapshot/as-of; inject fixed clock hoặc tham số as-of.

## 16. Khảo sát phân bố: không biến outlier thành lỗi tự động

Phân bố amount của **9 VND canonical events** (loại E008 USD khỏi VND analysis):

```text
Sorted VND amount_minor:
0,1000,2000,3000,5000,6000,7000,9000,10000

count VND                 9
min                       0
median / p50           5000
continuous p90         9200
max                   10000
sum                   43000 VND
mean                 4777.7778 VND
nonpositive count         1
```

**Không cộng** E008 8000 USD vào 43000 VND. `PERCENTILE_CONT(0.9)` trong PostgreSQL nội suy giữa 9000 và10000: vị trí `1+(9-1)×0.9=8.2`, kết quả **9200**. `PERCENTILE_DISC` có thể chọn giá trị quan sát **10000**, nên ghi phương pháp.

### 16.1. Những đại lượng hữu ích khác

- **Cardinality:** `COUNT(DISTINCT)`, tỷ lệ distinct/population.
- **Top values/frequency:** status, country, category, source partition.
- **Null/blank rate:** loại missingness và điều kiện áp dụng.
- **Histogram/quantiles:** p50, p90, p99 theo đúng unit/segment.
- **Spread/skew:** IQR, standard deviation khi population đủ và giả thuyết phù hợp.
- **Cross-tab/correlation:** status×email, currency×amount, partition×late.
- **Distribution drift:** PSI/JS divergence/KS test khi có baseline và thiết kế phù hợp.
- **Cardinality drift:** giá trị mới/biến mất, distinct ratio, long-tail.
- **Arrival pattern:** số lượng theo phút/ngày, gaps, seasonal cadence.

### 16.2. Đừng suy quá nhiều từ 9 điểm

Median/p90 ở trên là **mô tả fixture**, không phải baseline đủ mạnh. Một amount10000 chưa chắc anomalous; giá trị lớn hợp lệ với nhóm khách hàng doanh nghiệp có thể bị báo nhầm nếu áp ngưỡng toàn cục. Cần profile theo **đối tượng tương đồng**, mùa vụ, kế hoạch nguồn và consumer risk.

## 17. Bộ kết quả kỳ vọng ở mức rule observation

Data profiling phát hiện candidate anomalies; sau khi **contract giả định** được xác nhận, có thể lượng hóa chín checks:

| Rule | PASS | FAIL | UNKNOWN | N/A | Ý nghĩa |
|---|---:|---:|---:|---:|---|
| CUSTOMER_REQUIRED | 9 | 1 | 0 | 0 | E003 blank |
| AMOUNT_POSITIVE | 9 | 1 | 0 | 0 | E004 zero |
| STATUS_DOMAIN | 9 | 1 | 0 | 0 | E006 PENDING_X |
| CURRENCY_EXPECTED | 9 | 1 | 0 | 0 | E008 USD |
| BUSINESS_UNIQUE | 8 | 2 | 0 | 0 | E007,E009 |
| RECEIPT_CUTOFF | 9 | 1 | 0 | 0 | E009 late |
| EMAIL_IF_FULFILLED | 2 | 1 | 1 | 6 | E005 missing, E006 unknown |
| LEDGER_ACCURACY | 8 | 1 | 1 | 0 | E002 mismatch, E008 unknown |
| EVENT_WINDOW | 10 | 0 | 0 | 0 | Tất cả in-window |
| **Tổng** | **73** | **9** | **2** | **6** | **90 observations** |

Công thức **90 = 10 canonical events × 9 required rules**. Đây là **90 lần đo**, không phải 90 source events. Có **9 FAIL occurrences** nhưng **8 unique event IDs có ít nhất một FAIL**:

```text
E002 ledger accuracy FAIL
E003 customer required FAIL
E004 amount positive FAIL
E005 conditional email FAIL
E006 status FAIL, email UNKNOWN
E007 business uniqueness FAIL
E008 currency FAIL, ledger accuracy UNKNOWN
E009 business uniqueness FAIL, cutoff FAIL

E001 and E010:
  all required checks PASS or proven N/A
```

E009 là **một event có hai FAIL**. Không dùng `9/10` làm tỷ lệ events lỗi; theo fixture đó là **8/10=80% observed canonical events có ít nhất một FAIL**, nếu chính sách chỉ nhìn hard FAIL. Chỉ **hai events E001,E010** không có hard FAIL/UNKNOWN, nhưng **điều đó không làm full-source data product READY** vì manifest thiếu hai events.

### 17.1. N/A và UNKNOWN phải đứng riêng

- E001 status SUBMITTED → email **NOT_APPLICABLE**, không phải PASS.
- E005 FULFILLED, email NULL → **FAIL**.
- E006 status PENDING_X chưa biết applicability → email **UNKNOWN**.
- E008 currency USD trái contract → **FAIL currency**; ledger accuracy **UNKNOWN**.
- E002 amount2000 dương → **PASS positivity**, nhưng reference **FAIL accuracy**.

## 18. Xây một profile report có thể tái lập

Một report nên tách **metadata, source coverage, profile cấp cột, cross-column findings, temporal, reference, outcome coverage và actions**.

```yaml
profile_id: dq-profile-W0-v1
module: DATA_QUALITY
source_scope:
  tenant: T1
  source: ORDER_API
  event_kind: SALE_CONFIRMED
snapshot_id: orders-profile-W0-v1
business_window_start: 2026-12-10T10:00:00Z
business_window_end: 2026-12-10T10:10:00Z
cutoff: 2026-12-10T10:15:00Z
evaluation_as_of: 2026-12-10T10:20:00Z
manifest:
  id: manifest-W0-v1
  closed: true
  verified: true
  expected_p0: 6
  expected_p1: 6
reference:
  id: ledger-R1-verified
  currency_policy: VND
grain: canonical_source_event
rule_catalog: profile-rules-v1
measurement_state: FINAL_FOR_OBSERVED_POPULATION
source_coverage:
  expected: 12
  observed: 10
  on_time: 9
  missing_as_of_by_count: 2
  missed_cutoff_by_count: 3
  overall_source_complete: false
rule_observations:
  expected: 90
  actual: 90
  pass: 73
  fail: 9
  unknown: 2
  not_applicable: 6
limitations:
  - missing_source_event_ids_unknown
  - missing_source_amounts_unknown
  - accuracy_unknown_for_wrong_currency
  - no_claim_of_production_readiness
```

Đây là **mẫu minh họa**, không có chữ ký manifest hay evidence store thực tế. Trong production, lưu `ruleVersion` và `normalizationVersion` cho từng rule, comparator as-of/reference selection, run ID, immutable evidence checksum và quyền truy cập.

## 19. SQL PostgreSQL 15+: truy vấn profile cột tự chứa

Query đầu tiên dùng `VALUES` để tránh sửa bất cứ bảng nào. Nó thống kê **10 canonical events**, không tính raw retry E008; nguồn manifest cần kiểm riêng.

```sql
WITH canonical(
  event_id,part_id,order_id,customer_id,
  status_code,email,amount_minor,currency_code
) AS (
  VALUES
  ('E001','P0','O001','C001','SUBMITTED',
   NULL::TEXT,1000::BIGINT,'VND'),
  ('E002','P0','O002','C002','FULFILLED',
   'a@example.test',2000::BIGINT,'VND'),
  ('E003','P0','O003','   ','SUBMITTED',
   NULL::TEXT,3000::BIGINT,'VND'),
  ('E004','P0','O004','C004','SUBMITTED',
   NULL::TEXT,0::BIGINT,'VND'),
  ('E005','P0','O005','C005','FULFILLED',
   NULL::TEXT,5000::BIGINT,'VND'),
  ('E006','P0','O006','C006','PENDING_X',
   NULL::TEXT,6000::BIGINT,'VND'),
  ('E007','P1','O007','C007','SUBMITTED',
   NULL::TEXT,7000::BIGINT,'VND'),
  ('E008','P1','O008','C008','FULFILLED',
   'b@example.test',8000::BIGINT,'USD'),
  ('E009','P1','O007','C009','SUBMITTED',
   NULL::TEXT,9000::BIGINT,'VND'),
  ('E010','P1','O010','C010','SUBMITTED',
   NULL::TEXT,10000::BIGINT,'VND')
)
SELECT
  COUNT(*) AS canonical_events,
  COUNT(DISTINCT event_id) AS distinct_event_ids,
  COUNT(DISTINCT BTRIM(order_id)) AS distinct_order_ids,
  COUNT(*) FILTER (
    WHERE NULLIF(BTRIM(customer_id),'') IS NULL
  ) AS missing_or_blank_customer,
  COUNT(*) FILTER (
    WHERE amount_minor IS NULL OR amount_minor<=0
  ) AS amount_nonpositive_or_missing,
  COUNT(*) FILTER (
    WHERE status_code IS NULL
       OR status_code NOT IN (
         'SUBMITTED','FULFILLED'
       )
  ) AS invalid_status,
  COUNT(*) FILTER (
    WHERE currency_code IS DISTINCT FROM 'VND'
  ) AS unexpected_currency,
  COUNT(*) FILTER (
    WHERE email IS NULL
  ) AS raw_null_email_count,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
  ) AS known_email_applicable_count,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
      AND NULLIF(BTRIM(email),'') IS NULL
  ) AS missing_required_email
FROM canonical;
```

Kết quả vàng:

```text
canonical_events              10
distinct_event_ids            10
distinct_order_ids             9
missing_or_blank_customer      1
amount_nonpositive_or_missing  1
invalid_status                 1
unexpected_currency            1
raw_null_email_count           8
known_email_applicable_count   3
missing_required_email         1
```

### 19.1. Vì sao dùng `NULLIF(BTRIM(customer_id),'')`?

`IS NULL` không phát hiện `'   '`. Trong demo dùng khoảng trắng ASCII; trong thực tế normalization/version phải quy định cả Unicode, NBSP, zero-width marks và locale. PostgreSQL `BTRIM` và Java `String.strip` không nhất thiết cho cùng kết quả mọi Unicode whitespace; cần cross-runtime golden tests.

### 19.2. Vì sao `NOT IN` cần xét NULL riêng?

`NULL NOT IN ('SUBMITTED','FULFILLED')` trả SQL UNKNOWN, không phải TRUE. `WHERE status_code NOT IN (...)` **không lấy** hàng NULL. Nếu NULL bị xem là invalid, phải viết `status_code IS NULL OR ...`.

## 20. SQL: profile per-status và conditional requiredness

Ví dụ standalone, rút gọn chỉ hai cột để minh họa **applicability**:

```sql
WITH events(event_id,status_code,email) AS (
  VALUES
  ('E001','SUBMITTED',NULL::TEXT),
  ('E002','FULFILLED','a@example.test'),
  ('E003','SUBMITTED',NULL::TEXT),
  ('E004','SUBMITTED',NULL::TEXT),
  ('E005','FULFILLED',NULL::TEXT),
  ('E006','PENDING_X',NULL::TEXT),
  ('E007','SUBMITTED',NULL::TEXT),
  ('E008','FULFILLED','b@example.test'),
  ('E009','SUBMITTED',NULL::TEXT),
  ('E010','SUBMITTED',NULL::TEXT)
),
evaluation AS (
  SELECT
    event_id,status_code,
    CASE
      WHEN status_code='FULFILLED'
       AND NULLIF(BTRIM(email),'') IS NULL
        THEN 'FAIL'
      WHEN status_code='FULFILLED'
        THEN 'PASS'
      WHEN status_code='SUBMITTED'
        THEN 'NOT_APPLICABLE'
      ELSE 'UNKNOWN'
    END AS outcome
  FROM events
)
SELECT
  outcome,COUNT(*) AS n
FROM evaluation
GROUP BY outcome
ORDER BY outcome;
```

Kỳ vọng **PASS2, FAIL1, NOT_APPLICABLE6, UNKNOWN1**. Đừng gộp UNKNOWN vào NOT_APPLICABLE để giảm denominator. Nếu status reference không truy vấn được, tách `ERROR/UNKNOWN` phù hợp evidence availability.

## 21. SQL: thống kê VND không trộn USD

```sql
WITH amounts(event_id,amount_minor,currency_code) AS (
  VALUES
    ('E001',1000::BIGINT,'VND'),
    ('E002',2000::BIGINT,'VND'),
    ('E003',3000::BIGINT,'VND'),
    ('E004',0::BIGINT,'VND'),
    ('E005',5000::BIGINT,'VND'),
    ('E006',6000::BIGINT,'VND'),
    ('E007',7000::BIGINT,'VND'),
    ('E008',8000::BIGINT,'USD'),
    ('E009',9000::BIGINT,'VND'),
    ('E010',10000::BIGINT,'VND')
)
SELECT
  COUNT(*) AS total_events,
  COUNT(*) FILTER (
    WHERE currency_code='VND'
  ) AS vnd_events,
  COUNT(*) FILTER (
    WHERE currency_code<>'VND'
  ) AS other_currency_events,
  MIN(amount_minor) FILTER (
    WHERE currency_code='VND'
  ) AS vnd_min,
  PERCENTILE_CONT(0.5)
    WITHIN GROUP (ORDER BY amount_minor)
    FILTER (WHERE currency_code='VND')
    AS vnd_median,
  PERCENTILE_CONT(0.9)
    WITHIN GROUP (ORDER BY amount_minor)
    FILTER (WHERE currency_code='VND')
    AS vnd_p90,
  MAX(amount_minor) FILTER (
    WHERE currency_code='VND'
  ) AS vnd_max,
  SUM(amount_minor) FILTER (
    WHERE currency_code='VND'
  ) AS vnd_sum
FROM amounts;
```

Expected **total10, VND9, other1, min0, median5000, p90=9200, max10000, sum43000 VND**. Với PostgreSQL, `PERCENTILE_CONT` là percentile nội suy; làm rõ liệu consumer muốn `PERCENTILE_DISC` hay continuous.

### 21.1. Khi thống kê tách currency còn chưa đủ

Nếu VND và USD có **different minor unit scale**, việc lấy mean trên amountMinor giữa các currencies càng sai. Với currency code thiếu/chưa được xác minh, đưa vào nhóm `UNKNOWN_UNIT`, không gán tiền tệ mặc định và không tự quy đổi theo tỷ giá live khi đang profiling historical snapshot.

## 22. SQL: source completeness theo verified manifest

Truy vấn minh họa cả partition không có dòng bằng cách **LEFT JOIN từ manifest**. Hai as-of/cutoff phải cố định.

```sql
WITH manifest(part_id,expected_unique) AS (
  VALUES ('P0',6),('P1',6)
),
canonical(event_id,part_id,first_received_at) AS (
  VALUES
  ('E001','P0',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('E002','P0',TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('E003','P0',TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('E004','P0',TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('E005','P0',TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('E006','P0',TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('E007','P1',TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('E008','P1',TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('E009','P1',TIMESTAMPTZ '2026-12-10T10:17:00Z'),
  ('E010','P1',TIMESTAMPTZ '2026-12-10T10:15:00Z')
),
asof_counts AS (
  SELECT
    part_id,
    COUNT(DISTINCT event_id) AS observed_asof,
    COUNT(DISTINCT event_id) FILTER(
      WHERE first_received_at<=
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
    ) AS observed_by_cutoff
  FROM canonical
  WHERE first_received_at<=
    TIMESTAMPTZ '2026-12-10T10:20:00Z'
  GROUP BY part_id
)
SELECT
  m.part_id,m.expected_unique,
  COALESCE(o.observed_asof,0) AS observed_asof,
  COALESCE(o.observed_by_cutoff,0)
    AS observed_by_cutoff,
  m.expected_unique-
    COALESCE(o.observed_asof,0) AS missing_asof,
  m.expected_unique-
    COALESCE(o.observed_by_cutoff,0) AS missed_cutoff
FROM manifest m LEFT JOIN asof_counts o
  ON o.part_id=m.part_id
ORDER BY m.part_id;
```

Expected:

```text
P0 expected6 observed6 cutoff6 missing0 missed0
P1 expected6 observed4 cutoff3 missing2 missed3

TOTAL expected12 observed10 cutoff9
```

**Giả định** manifest đã `CLOSED+VERIFIED`. Trong pipeline thật, phải kiểm chữ ký/authority và sự có mặt của expected partitions, unexpected partitions, duplicate event ID và payload conflict trước khi tuyên bố `FINAL`.

## 23. SQL: duplicate business key và same-ID retry

### 23.1. Business duplicate: hai event IDs cùng O007

```sql
WITH canonical(event_id,tenant,source,order_id,event_kind) AS (
  VALUES
  ('E001','T1','ORDER_API','O001','SALE_CONFIRMED'),
  ('E002','T1','ORDER_API','O002','SALE_CONFIRMED'),
  ('E003','T1','ORDER_API','O003','SALE_CONFIRMED'),
  ('E004','T1','ORDER_API','O004','SALE_CONFIRMED'),
  ('E005','T1','ORDER_API','O005','SALE_CONFIRMED'),
  ('E006','T1','ORDER_API','O006','SALE_CONFIRMED'),
  ('E007','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E008','T1','ORDER_API','O008','SALE_CONFIRMED'),
  ('E009','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E010','T1','ORDER_API','O010','SALE_CONFIRMED')
)
SELECT tenant,source,
  BTRIM(order_id) AS normalized_order,
  event_kind,
  COUNT(DISTINCT event_id) AS affected_events,
  ARRAY_AGG(event_id ORDER BY event_id)
    AS affected_ids
FROM canonical
GROUP BY tenant,source,BTRIM(order_id),event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

Expected **O007 → {E007,E009}, affected_events2**. Không group thêm partition vì O007 xuất hiện cross-partition. Với business event cho phép nhiều revisions hợp lệ, phải thêm revision/status semantics theo approved contract.

### 23.2. Raw retries: đếm trước khi canonicalize

```sql
WITH attempts(attempt_id,event_id,payload_digest) AS (
  VALUES
    ('D001','E001','h001'),
    ('D002','E002','h002'),
    ('D003','E003','h003'),
    ('D004','E004','h004'),
    ('D005','E005','h005'),
    ('D006','E006','h006'),
    ('D007','E007','h007'),
    ('D008','E008','h008'),
    ('D008R','E008','h008'),
    ('D009','E009','h009'),
    ('D010','E010','h010')
)
SELECT
  COUNT(*) AS attempt_count,
  COUNT(DISTINCT event_id) AS source_event_ids,
  COUNT(*)-COUNT(DISTINCT event_id)
    AS additional_attempts
FROM attempts;
```

Expected **11 attempts, 10 event IDs, 1 extra attempt**. Để xác minh identical retry, kiểm `COUNT(DISTINCT payload_digest)=1` theo `event_id`, nhưng **digest phải canonicalize đúng business payload**, không gồm receipt time. Với same-ID but different digest, cần giữ conflict evidence/quarantine; không chọn winner bằng `DISTINCT ON`.

## 24. SQL: profiling accuracy với reference có thẩm quyền

Ví dụ rút gọn giữ một record cho mỗi event ID, có source amount/currency và verified reference VND:

```sql
WITH source(event_id,amount_minor,currency_code) AS (
  VALUES
    ('E001',1000::BIGINT,'VND'),
    ('E002',2000::BIGINT,'VND'),
    ('E003',3000::BIGINT,'VND'),
    ('E004',0::BIGINT,'VND'),
    ('E005',5000::BIGINT,'VND'),
    ('E006',6000::BIGINT,'VND'),
    ('E007',7000::BIGINT,'VND'),
    ('E008',8000::BIGINT,'USD'),
    ('E009',9000::BIGINT,'VND'),
    ('E010',10000::BIGINT,'VND')
),
ledger(event_id,expected_amount_vnd) AS (
  VALUES
    ('E001',1000::BIGINT),
    ('E002',2500::BIGINT),
    ('E003',3000::BIGINT),
    ('E004',0::BIGINT),
    ('E005',5000::BIGINT),
    ('E006',6000::BIGINT),
    ('E007',7000::BIGINT),
    ('E009',9000::BIGINT),
    ('E010',10000::BIGINT)
),
comparison AS (
  SELECT s.event_id,
    CASE
      WHEN s.currency_code IS DISTINCT FROM 'VND'
        THEN 'UNKNOWN'
      WHEN l.event_id IS NULL
        THEN 'UNKNOWN'
      WHEN s.amount_minor IS NULL
        THEN 'UNKNOWN'
      WHEN s.amount_minor IS DISTINCT FROM
           l.expected_amount_vnd
        THEN 'FAIL'
      ELSE 'PASS'
    END AS outcome,
    CASE
      WHEN s.currency_code='VND'
       AND l.event_id IS NOT NULL
       AND s.amount_minor IS NOT NULL
      THEN s.amount_minor-l.expected_amount_vnd
      ELSE NULL
    END AS signed_delta
  FROM source s LEFT JOIN ledger l
    ON s.event_id=l.event_id
)
SELECT outcome,COUNT(*) AS events,
       SUM(ABS(signed_delta)) AS abs_delta_vnd
FROM comparison
GROUP BY outcome
ORDER BY outcome;
```

Expected **PASS8/FAIL1/UNKNOWN1**; FAIL absolute delta **500 VND**. Câu query dùng reference fixture `ledger-R1-verified`. Trong production, reference ID cần tenant/source, valid/effective time và revision; **missing reference do timeout** không phải `REFERENCE_NOT_FOUND` và không được cho PASS.

## 25. SQL: kiểm source và rule results không bị nhân/lọt

Khi triển khai evaluator thật, expected pairs = canonical events × số required rules applicable theo catalog.

```sql
-- Pattern trên bảng GIẢ ĐỊNH đã có.
-- Điều chỉnh khóa run/source/ruleVersion theo schema thật.
WITH expected AS (
  SELECT e.event_id,r.rule_id
  FROM dq_stage.canonical_events e
  CROSS JOIN dq_stage.required_rules r
  WHERE e.snapshot_id='orders-profile-W0-v1'
),
actual AS (
  SELECT event_id,rule_id,
         COUNT(*) AS result_rows
  FROM dq_stage.check_results
  WHERE snapshot_id='orders-profile-W0-v1'
  GROUP BY event_id,rule_id
)
SELECT e.event_id,e.rule_id,
       COALESCE(a.result_rows,0) AS actual_rows
FROM expected e LEFT JOIN actual a
 ON a.event_id=e.event_id AND a.rule_id=e.rule_id
WHERE COALESCE(a.result_rows,0)<>1;
```

Không chạy trực tiếp pattern này khi chưa có `dq_stage` schema. Nếu trả kết quả rỗng **và** `expected` thực sự chứa 90 pairs, coverage theo rule contract mới PASS. Nếu `expected` rỗng do source missing, không thể tuyên bố quality PASS; **source manifest gate** vẫn độc lập.

## 26. Java 17: hồ sơ dữ liệu bằng một chương trình tái lập

Lớp `ProfilingQuestionsDemo` dưới đây mô phỏng pipeline khám phá:

1. Tạo **11 raw attempts** từ fixture.
2. Canonicalize theo source identity, chỉ gộp E008 identical payload retry.
3. Bắt same-ID/different-payload conflict.
4. Pin `Clock.fixed`, manifest và ledger reference.
5. Tính expected/observed/cutoff counts và missingByCount.
6. Tính profile theo trường, status/currency/keys và thống kê VND.
7. Đánh giá **9 typed rule observations/event**.
8. Tính counts, per-rule outcomes và unique failed events.
9. In những câu hỏi chưa được trả lời, không biến profiling thành release approval.

Mã dùng **JDK 17**, đặt trong `ProfilingQuestionsDemo.java` của một dự án thực hành riêng. Chỉ dùng thư viện chuẩn.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class ProfilingQuestionsDemo {
    private ProfilingQuestionsDemo() {}

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE, ERROR
    }

    public enum Rule {
        CUSTOMER_REQUIRED, AMOUNT_POSITIVE,
        STATUS_DOMAIN, CURRENCY_EXPECTED,
        BUSINESS_UNIQUE, RECEIPT_CUTOFF,
        EMAIL_IF_FULFILLED, LEDGER_ACCURACY,
        EVENT_WINDOW
    }

    public record Event(
        String id,String tenant,String source,
        String partition,String orderId,String eventKind,
        String customerId,String status,String email,
        Long amountMinor,String currency,Instant eventAt
    ) {}

    public record Attempt(
        String attemptId,Event payload,Instant receivedAt
    ) {
        public Attempt {
            Objects.requireNonNull(attemptId);
            Objects.requireNonNull(payload);
            Objects.requireNonNull(receivedAt);
            if(attemptId.isBlank())
                throw new IllegalArgumentException(
                    "EMPTY_ATTEMPT_ID");
        }
    }

    public record Canonical(
        Event event,Instant firstReceivedAt,int attempts
    ) {}

    public record Manifest(
        String id,Map<String,Integer> expectedByPartition,
        boolean closed,boolean verified
    ) {
        public Manifest {
            Objects.requireNonNull(id);
            expectedByPartition=Map.copyOf(
                expectedByPartition);
            for(var e:expectedByPartition.entrySet()) {
                if(e.getKey().isBlank()||e.getValue()<0)
                    throw new IllegalArgumentException(
                        "INVALID_MANIFEST");
            }
        }
        public long expected() {
            return expectedByPartition.values().stream()
                .mapToLong(Integer::longValue).sum();
        }
    }

    public record Context(
        String snapshotId,
        Instant windowStart,Instant windowEnd,
        Instant cutoff,Instant asOf,
        Manifest manifest,String ledgerVersion,
        Map<String,Long> expectedVndAmount
    ) {
        public Context {
            Objects.requireNonNull(snapshotId);
            Objects.requireNonNull(windowStart);
            Objects.requireNonNull(windowEnd);
            Objects.requireNonNull(cutoff);
            Objects.requireNonNull(asOf);
            Objects.requireNonNull(manifest);
            Objects.requireNonNull(ledgerVersion);
            expectedVndAmount=Map.copyOf(
                expectedVndAmount);
            if(!windowStart.isBefore(windowEnd)
                ||cutoff.isBefore(windowEnd)
                ||asOf.isBefore(cutoff)) {
                throw new IllegalArgumentException(
                    "INVALID_TIME_CONTEXT");
            }
        }
    }

    public record BusinessKey(
        String tenant,String source,
        String orderId,String eventKind
    ) {}

    public record Check(
        String eventId,Rule rule,Outcome outcome,
        String reason
    ) {
        public Check {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            if((outcome==Outcome.FAIL
                ||outcome==Outcome.UNKNOWN
                ||outcome==Outcome.ERROR)
                &&(reason==null||reason.isBlank())) {
                throw new IllegalArgumentException(
                    "NONPASS_NEEDS_REASON");
            }
        }
    }

    public record Counts(
        long pass,long fail,long unknown,long na,long error
    ) {
        public long total() {
            return pass+fail+unknown+na+error;
        }
    }

    public record SourceProfile(
        long expected,long observed,long onTime,
        Map<String,Long> observedByPart,
        Map<String,Long> onTimeByPart,
        boolean manifestTrusted
    ) {
        public SourceProfile {
            observedByPart=Map.copyOf(observedByPart);
            onTimeByPart=Map.copyOf(onTimeByPart);
        }
    }

    static String norm(String raw) {
        if(raw==null)return null;
        String value=raw.strip();
        return value.isEmpty()?null:value;
    }

    static Instant time(String hhmmss) {
        return Instant.parse(
            "2026-12-10T"+hhmmss+"Z");
    }

    static String id(String prefix,int i) {
        return prefix+String.format(
            Locale.ROOT,"%03d",i);
    }

    static void verify(boolean ok,String message) {
        if(!ok)throw new AssertionError(message);
    }

    public static List<Attempt> fixture() {
        long[] amount={
            1000L,2000L,3000L,0L,5000L,
            6000L,7000L,8000L,9000L,10000L
        };
        List<Attempt> attempts=new ArrayList<>();

        for(int i=1;i<=10;i++) {
            boolean fulfilled=i==2||i==5||i==8;
            String status=i==6?"PENDING_X"
                :fulfilled?"FULFILLED":"SUBMITTED";
            String email=i==2?"a@example.test"
                :i==8?"b@example.test":null;
            Instant eventAt=time(String.format(
                Locale.ROOT,"10:%02d:00",i-1));
            Instant received=i==9?time("10:17:00")
                :i==10?time("10:15:00")
                    :eventAt.plusSeconds(30);

            Event e=new Event(
                id("E",i),"T1","ORDER_API",
                i<=6?"P0":"P1",
                i==9?"O007":id("O",i),
                "SALE_CONFIRMED",
                i==3?"   ":id("C",i),
                status,email,amount[i-1],
                i==8?"USD":"VND",eventAt);

            attempts.add(new Attempt(
                id("D",i),e,received));

            if(i==8) {
                // Retry: business payload identical;
                // receipt timestamp belongs to transport.
                attempts.add(new Attempt(
                    "D008R",e,time("10:19:00")));
            }
        }
        return List.copyOf(attempts);
    }

    public static List<Canonical> canonicalize(
        List<Attempt> attempts
    ) {
        Set<String> seenAttemptIds=new HashSet<>();
        Map<String,List<Attempt>> grouped=
            new HashMap<>();

        for(Attempt a:attempts) {
            if(!seenAttemptIds.add(a.attemptId()))
                throw new IllegalArgumentException(
                    "DUPLICATE_ATTEMPT_ID");
            grouped.computeIfAbsent(
                a.payload().tenant()+"|"
                +a.payload().source()+"|"
                +a.payload().id(),
                ignored->new ArrayList<>()).add(a);
        }

        List<Canonical> out=new ArrayList<>();
        for(var entry:grouped.entrySet()) {
            List<Attempt> batch=entry.getValue();
            Event payload=batch.get(0).payload();

            if(batch.stream().anyMatch(a->
                !a.payload().equals(payload))) {
                throw new IllegalArgumentException(
                    "SOURCE_EVENT_PAYLOAD_CONFLICT:"
                    +entry.getKey());
            }
            Instant first=batch.stream()
                .map(Attempt::receivedAt)
                .min(Comparator.naturalOrder())
                .orElseThrow();
            out.add(new Canonical(
                payload,first,batch.size()));
        }
        out.sort(Comparator.comparing(
            c->c.event().id()));
        return List.copyOf(out);
    }

    public static Context fixtureContext(Clock clock) {
        Map<String,Long> ledger=new HashMap<>();
        for(Canonical c:canonicalize(fixture())) {
            Event e=c.event();
            if("VND".equals(e.currency())) {
                ledger.put(e.id(),
                    e.id().equals("E002")
                        ?2500L:e.amountMinor());
            }
        }
        return new Context(
            "orders-profile-W0-v1",
            time("10:00:00"),time("10:10:00"),
            time("10:15:00"),clock.instant(),
            new Manifest("manifest-W0-v1",
                Map.of("P0",6,"P1",6),
                true,true),
            "ledger-R1-verified",ledger);
    }

    public static void validate(
        Context context,List<Canonical> events
    ) {
        Set<String> ids=new HashSet<>();
        for(Canonical c:events) {
            Event e=c.event();
            if(!"T1".equals(e.tenant())
                ||!"ORDER_API".equals(e.source())
                ||!"SALE_CONFIRMED".equals(
                    e.eventKind())) {
                throw new IllegalArgumentException(
                    "WRONG_SOURCE_SCOPE");
            }
            if(!ids.add(e.id()))
                throw new IllegalArgumentException(
                    "DUPLICATE_CANONICAL_EVENT_ID");
            if(c.firstReceivedAt().isAfter(
                context.asOf())) {
                throw new IllegalArgumentException(
                    "RECEIPT_AFTER_ASOF");
            }
        }
    }

    public static SourceProfile sourceProfile(
        Context context,List<Canonical> events
    ) {
        validate(context,events);
        Map<String,Long> observed=new HashMap<>();
        Map<String,Long> onTime=new HashMap<>();
        for(Canonical c:events) {
            observed.merge(
                c.event().partition(),1L,Long::sum);
            if(!c.firstReceivedAt().isAfter(
                context.cutoff())) {
                onTime.merge(
                    c.event().partition(),1L,Long::sum);
            }
        }
        long timely=onTime.values().stream()
            .mapToLong(Long::longValue).sum();

        return new SourceProfile(
            context.manifest().expected(),
            events.size(),timely,observed,onTime,
            context.manifest().closed()
                &&context.manifest().verified());
    }

    static Check check(
        Event e,Rule rule,Outcome outcome,
        String reason
    ) {
        return new Check(
            e.id(),rule,outcome,reason);
    }

    public static List<Check> evaluate(
        Context context,List<Canonical> events
    ) {
        validate(context,events);

        Map<BusinessKey,Long> groupSize=
            new HashMap<>();
        for(Canonical c:events) {
            Event e=c.event();
            if(norm(e.orderId())!=null) {
                BusinessKey key=new BusinessKey(
                    e.tenant(),e.source(),
                    norm(e.orderId()),e.eventKind());
                groupSize.merge(key,1L,Long::sum);
            }
        }

        List<Check> results=new ArrayList<>();
        for(Canonical c:events) {
            Event e=c.event();

            boolean customer=norm(e.customerId())!=null;
            results.add(check(e,Rule.CUSTOMER_REQUIRED,
                customer?Outcome.PASS:Outcome.FAIL,
                customer?null:"MISSING_CUSTOMER"));

            boolean amount=e.amountMinor()!=null
                &&e.amountMinor()>0;
            results.add(check(e,Rule.AMOUNT_POSITIVE,
                amount?Outcome.PASS:Outcome.FAIL,
                amount?null:"NON_POSITIVE_AMOUNT"));

            boolean knownStatus=
                "SUBMITTED".equals(e.status())
                ||"FULFILLED".equals(e.status());
            results.add(check(e,Rule.STATUS_DOMAIN,
                knownStatus?Outcome.PASS:Outcome.FAIL,
                knownStatus?null:"INVALID_STATUS"));

            boolean vnd="VND".equals(e.currency());
            results.add(check(e,Rule.CURRENCY_EXPECTED,
                vnd?Outcome.PASS:Outcome.FAIL,
                vnd?null:"UNEXPECTED_CURRENCY"));

            String order=norm(e.orderId());
            BusinessKey key=new BusinessKey(
                e.tenant(),e.source(),order,e.eventKind());
            boolean unique=order!=null
                &&groupSize.getOrDefault(key,0L)==1L;
            results.add(check(e,Rule.BUSINESS_UNIQUE,
                unique?Outcome.PASS:Outcome.FAIL,
                unique?null:"DUPLICATE_BUSINESS_KEY"));

            boolean timely=!c.firstReceivedAt()
                .isAfter(context.cutoff());
            results.add(check(e,Rule.RECEIPT_CUTOFF,
                timely?Outcome.PASS:Outcome.FAIL,
                timely?null:"LATE_RECEIPT"));

            if("FULFILLED".equals(e.status())) {
                boolean email=norm(e.email())!=null;
                results.add(check(
                    e,Rule.EMAIL_IF_FULFILLED,
                    email?Outcome.PASS:Outcome.FAIL,
                    email?null:"MISSING_FULFILLED_EMAIL"));
            } else if("SUBMITTED".equals(e.status())) {
                results.add(check(
                    e,Rule.EMAIL_IF_FULFILLED,
                    Outcome.NOT_APPLICABLE,null));
            } else {
                results.add(check(
                    e,Rule.EMAIL_IF_FULFILLED,
                    Outcome.UNKNOWN,
                    "UNRESOLVED_STATUS_APPLICABILITY"));
            }

            if(!vnd) {
                results.add(check(
                    e,Rule.LEDGER_ACCURACY,
                    Outcome.UNKNOWN,
                    "CURRENCY_NOT_COMPARABLE"));
            } else {
                Long reference=context
                    .expectedVndAmount().get(e.id());
                if(reference==null||e.amountMinor()==null) {
                    results.add(check(
                        e,Rule.LEDGER_ACCURACY,
                        Outcome.UNKNOWN,
                        "REFERENCE_UNAVAILABLE"));
                } else {
                    boolean equal=reference.equals(
                        e.amountMinor());
                    results.add(check(
                        e,Rule.LEDGER_ACCURACY,
                        equal?Outcome.PASS:Outcome.FAIL,
                        equal?null:"LEDGER_AMOUNT_MISMATCH"));
                }
            }

            boolean inWindow=e.eventAt()!=null
                &&!e.eventAt().isBefore(
                    context.windowStart())
                &&e.eventAt().isBefore(
                    context.windowEnd());
            results.add(check(e,Rule.EVENT_WINDOW,
                inWindow?Outcome.PASS:Outcome.FAIL,
                inWindow?null:"EVENT_OUTSIDE_WINDOW"));
        }
        return List.copyOf(results);
    }

    public static Map<Rule,Counts> rollup(
        List<Check> checks
    ) {
        Map<Rule,Counts> counts=
            new EnumMap<>(Rule.class);
        for(Rule rule:Rule.values()) {
            long p=0,f=0,u=0,na=0,err=0;
            for(Check c:checks) {
                if(c.rule()!=rule)continue;
                switch(c.outcome()) {
                    case PASS -> p++;
                    case FAIL -> f++;
                    case UNKNOWN -> u++;
                    case NOT_APPLICABLE -> na++;
                    case ERROR -> err++;
                }
            }
            counts.put(rule,new Counts(p,f,u,na,err));
        }
        return Map.copyOf(counts);
    }

    public static long vndTotal(
        List<Canonical> events
    ) {
        long sum=0;
        for(Canonical c:events) {
            Event e=c.event();
            if("VND".equals(e.currency())
                &&e.amountMinor()!=null) {
                sum=Math.addExact(sum,e.amountMinor());
            }
        }
        return sum;
    }

    public static double quantileVnd(
        List<Canonical> events,double q
    ) {
        if(q<0||q>1)
            throw new IllegalArgumentException(
                "INVALID_QUANTILE");
        List<Long> sorted=events.stream()
            .map(Canonical::event)
            .filter(e->"VND".equals(e.currency())
                &&e.amountMinor()!=null)
            .map(Event::amountMinor)
            .sorted().toList();

        if(sorted.isEmpty())return Double.NaN;
        double index=q*(sorted.size()-1);
        int lo=(int)Math.floor(index);
        int hi=(int)Math.ceil(index);
        return sorted.get(lo)+
            (index-lo)*(sorted.get(hi)-sorted.get(lo));
    }

    public static void main(String[] args) {
        Clock fixed=Clock.fixed(
            time("10:20:00"),ZoneOffset.UTC);
        Context context=fixtureContext(fixed);
        List<Attempt> attempts=fixture();
        List<Canonical> events=canonicalize(attempts);
        SourceProfile source=sourceProfile(
            context,events);
        List<Check> checks=evaluate(
            context,events);

        long pass=checks.stream().filter(
            c->c.outcome()==Outcome.PASS).count();
        long fail=checks.stream().filter(
            c->c.outcome()==Outcome.FAIL).count();
        long unknown=checks.stream().filter(
            c->c.outcome()==Outcome.UNKNOWN).count();
        long na=checks.stream().filter(
            c->c.outcome()==Outcome.NOT_APPLICABLE).count();

        Set<String> failingIds=checks.stream()
            .filter(c->c.outcome()==Outcome.FAIL)
            .map(Check::eventId)
            .collect(Collectors.toSet());

        Set<String> pairs=checks.stream()
            .map(c->c.eventId()+":"+c.rule())
            .collect(Collectors.toSet());

        verify(attempts.size()==11,
            "11 raw attempts");
        verify(events.size()==10,
            "10 canonical events");
        verify(events.stream().filter(
            c->c.attempts()==2).count()==1,
            "one identical retry");

        verify(source.manifestTrusted()
            &&source.expected()==12
            &&source.observed()==10
            &&source.onTime()==9,
            "verified source 12/10/9");

        verify(checks.size()==90
            &&pairs.size()==90,
            "90 unique event-rule observations");
        verify(pass==73&&fail==9
            &&unknown==2&&na==6,
            "73/9/2/6 exact counts");
        verify(failingIds.equals(Set.of(
            "E002","E003","E004","E005",
            "E006","E007","E008","E009")),
            "eight distinct failed events");
        verify(vndTotal(events)==43000L,
            "43000 VND raw total");
        verify(quantileVnd(events,0.5)==5000.0
            &&quantileVnd(events,0.9)==9200.0,
            "VND median/p90");

        System.out.println(
            "attempts=11 canonical=10 expected=12");
        System.out.println(
            "sourceAsOf=10/12 onTime=9/12");
        System.out.println(
            "checks=90 PASS="+pass+" FAIL="+fail
            +" UNKNOWN="+unknown+" N/A="+na);
        System.out.println(
            "uniqueFailedEvents="+failingIds.size());
        System.out.println(
            "VND total="+vndTotal(events)
            +" median="+quantileVnd(events,0.5)
            +" p90="+quantileVnd(events,0.9));
        System.out.println(
            "Finance full-source gate: NOT READY "
            +"(source incomplete and hard failures)");
    }
}
```

### 26.1. Kết quả in dự kiến

```text
attempts=11 canonical=10 expected=12
sourceAsOf=10/12 onTime=9/12
checks=90 PASS=73 FAIL=9 UNKNOWN=2 N/A=6
uniqueFailedEvents=8
VND total=43000 median=5000.0 p90=9200.0
Finance full-source gate: NOT READY
```

### 26.2. Những giới hạn cần biết

- Mã chạy trên in-memory fixture, **không** chứng minh SQL transaction isolation hay queue exactly-once.
- Fixture đã xác minh manifest/reference trong code; production phải có authority, signature và evidence ref.
- `Event.equals` dùng để phát hiện payload mismatch trong demo; production cần canonical serialization/digest và schema version.
- `String.strip()` có thể khác SQL `BTRIM()` trên Unicode.
- `quantileVnd` dùng `double` chỉ cho **thống kê mô tả**, không dùng floating point để đối soát tiền; money sum dùng `long` và `Math.addExact`, production nên cân nhắc `BigDecimal`/`NUMERIC` với currency policy.
- Code giữ `Outcome` nhưng không lưu đủ evidence/measurement revision; production nên tách `Measurement.FINAL/UNTRUSTED/MISSING` và source rule lineage.
- Không xây accepted/fact publication vì **profiling chưa phải quyết định materialize**; consumer-specific gate cần triển khai riêng.

## 27. JUnit Jupiter 5: kiểm golden profiling outcomes

Một bản profile đúng cần test chính **oracle độc lập**, không so expected từ cách gọi lại method đang kiểm. Với project Java17 có `junit-jupiter`, đặt đoạn sau trong `ProfilingQuestionsDemoTest.java`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ProfilingQuestionsDemoTest {
    ProfilingQuestionsDemo.Context context;
    List<ProfilingQuestionsDemo.Canonical> events;

    @BeforeEach
    void setup() {
        context=ProfilingQuestionsDemo.fixtureContext(
            Clock.fixed(
                ProfilingQuestionsDemo.time("10:20:00"),
                ZoneOffset.UTC));
        events=ProfilingQuestionsDemo.canonicalize(
            ProfilingQuestionsDemo.fixture());
    }

    @Test
    void manifestVsObservedAndCutoff() {
        var source=ProfilingQuestionsDemo.sourceProfile(
            context,events);
        assertAll(
            ()->assertTrue(source.manifestTrusted()),
            ()->assertEquals(12,source.expected()),
            ()->assertEquals(10,source.observed()),
            ()->assertEquals(9,source.onTime()),
            ()->assertEquals(6L,
                source.observedByPart().get("P0")),
            ()->assertEquals(4L,
                source.observedByPart().get("P1")),
            ()->assertEquals(3L,
                source.onTimeByPart().get("P1"))
        );
    }

    @Test
    void retryIsNotAnEleventhSourceEvent() {
        assertEquals(11,
            ProfilingQuestionsDemo.fixture().size());
        assertEquals(10,events.size());
        assertEquals(1,events.stream()
            .filter(c->c.attempts()==2).count());
    }

    @Test
    void allNineRulesRunOncePerCanonicalEvent() {
        var checks=ProfilingQuestionsDemo.evaluate(
            context,events);
        assertEquals(90,checks.size());
        assertEquals(90,checks.stream()
            .map(c->c.eventId()+":"+c.rule())
            .distinct().count());
    }

    @ParameterizedTest
    @CsvSource({
        "PASS,73",
        "FAIL,9",
        "UNKNOWN,2",
        "NOT_APPLICABLE,6"
    })
    void exactOutcomeCounts(String code,long expected) {
        var outcome=ProfilingQuestionsDemo.Outcome
            .valueOf(code);
        var count=ProfilingQuestionsDemo.evaluate(
            context,events).stream()
            .filter(c->c.outcome()==outcome)
            .count();
        assertEquals(expected,count);
    }

    @Test
    void accuracyUnknownForWrongCurrency() {
        var check=ProfilingQuestionsDemo.evaluate(
            context,events).stream()
            .filter(c->c.eventId().equals("E008")
                &&c.rule()==ProfilingQuestionsDemo
                    .Rule.LEDGER_ACCURACY)
            .findFirst().orElseThrow();
        assertEquals(
            ProfilingQuestionsDemo.Outcome.UNKNOWN,
            check.outcome());
        assertEquals(
            "CURRENCY_NOT_COMPARABLE",check.reason());
    }

    @Test
    void missingEmailAndUnknownApplicabilityDiffer() {
        var checks=ProfilingQuestionsDemo.evaluate(
            context,events);
        var outcomes=checks.stream()
            .filter(c->c.rule()==ProfilingQuestionsDemo
                .Rule.EMAIL_IF_FULFILLED)
            .collect(Collectors.toMap(
                ProfilingQuestionsDemo.Check::eventId,
                ProfilingQuestionsDemo.Check::outcome));
        assertAll(
            ()->assertEquals(
                ProfilingQuestionsDemo.Outcome.FAIL,
                outcomes.get("E005")),
            ()->assertEquals(
                ProfilingQuestionsDemo.Outcome.UNKNOWN,
                outcomes.get("E006")),
            ()->assertEquals(
                ProfilingQuestionsDemo.Outcome.NOT_APPLICABLE,
                outcomes.get("E001"))
        );
    }

    @Test
    void exactFailedEventIdentities() {
        var ids=ProfilingQuestionsDemo.evaluate(
            context,events).stream()
            .filter(c->c.outcome()==
                ProfilingQuestionsDemo.Outcome.FAIL)
            .map(ProfilingQuestionsDemo.Check::eventId)
            .collect(Collectors.toSet());

        assertEquals(Set.of(
            "E002","E003","E004","E005",
            "E006","E007","E008","E009"),ids);
    }

    @Test
    void currencySafeDistribution() {
        assertEquals(43000L,
            ProfilingQuestionsDemo.vndTotal(events));
        assertEquals(5000.0,
            ProfilingQuestionsDemo.quantileVnd(
                events,0.5));
        assertEquals(9200.0,
            ProfilingQuestionsDemo.quantileVnd(
                events,0.9));
    }

    @Test
    void alteredSameIdPayloadMustBeRejected() {
        var attempts=new ArrayList<>(
            ProfilingQuestionsDemo.fixture());
        var original=attempts.get(0).payload();
        var changed=new ProfilingQuestionsDemo.Event(
            original.id(),original.tenant(),
            original.source(),original.partition(),
            original.orderId(),original.eventKind(),
            original.customerId(),original.status(),
            original.email(),9999L,
            original.currency(),original.eventAt());

        attempts.add(new ProfilingQuestionsDemo.Attempt(
            "D001_MUTATED",changed,
            ProfilingQuestionsDemo.time("10:19:00")));

        assertThrows(IllegalArgumentException.class,
            ()->ProfilingQuestionsDemo.canonicalize(
                attempts));
    }
}
```

**Đây là code hướng dẫn người học**, không phải khẳng định test đã được biên dịch hoặc chạy. Khi chuyển sang project thật, thêm integration tests PostgreSQL, manifest verification, source identity conflicts, Unicode normalization, reference timeout, temporal boundary và scale/overflow.

## 28. Mẫu số, trạng thái đo và mức độ tin cậy

Một báo cáo cần trình bày **đúng mẫu số**:

| Phép đo | Numerator | Denominator | Nhận xét |
|---|---:|---:|---|
| Source observed completeness | 10 | 12 expected | Manifest verified |
| Source on-time completeness | 9 | 12 expected | Cutoff inclusive |
| Customer presence | 9 | 10 observed canonical | E003 blank |
| Known-applicable email presence | 2 | 3 FULFILLED | E006 applicability UNKNOWN |
| Currency VND conformance | 9 | 10 observed canonical | E008 USD |
| Unique event IDs | 10 | 10 canonical | Không kể attempts |
| Business key uniqueness at event level | 8 | 10 canonical | 2 affected IDs |
| Ledger accuracy among comparable | 8 | 9 comparable VND | E008 UNKNOWN |
| Rule evaluation coverage | 90 | 90 expected pairs | Chưa thay source gate |

### 28.1. Trạng thái kết quả và trạng thái đo

`Outcome=FAIL` có thể là **đã đo đầy đủ và xác nhận dữ liệu sai**. `Outcome=UNKNOWN` có thể nghĩa **có đánh giá nhưng thiếu đơn vị/reference/applicability**. `MISSING_MEASUREMENT` nghĩa phép đo **chưa chạy hoặc không ghi kết quả**.

```text
Evaluation result:
  PASS / FAIL / UNKNOWN / NOT_APPLICABLE / ERROR

Measurement state:
  FINAL / PROVISIONAL / MISSING / UNTRUSTED

Source evidence state:
  VERIFIED_CLOSED / UNVERIFIED / OPEN
```

Không biến `MISSING_MEASUREMENT` thành `PASS`, không tự cho tỷ lệ là 100% khi expected population=0 và chưa có policy valid-empty. Đôi khi report chỉ nên hiện **“not computable / UNKNOWN”** thay vì một con số.

## 29. Sampling hay full scan?

Với 10 canonical events, full scan là hợp lý. Với hàng tỷ events, cần phân biệt:

| Phương pháp | Phù hợp | Giới hạn |
|---|---|---|
| Full-scope deterministic | Hard uniqueness, critical completeness/reconciliation | Chi phí có thể cao |
| Stratified sample | Ước lượng profile theo tenant/partition/risk | Cần weights/confidence |
| Random sample | Khám phá nhanh phân bố lớn | Dễ bỏ sót rare high-impact errors |
| Systematic sample | Có pattern thời gian, audit | Có thể trùng chu kỳ nguồn |
| Approximate sketches/HLL | Ước lượng cardinality theo khối lượng lớn | Không thay exact hard gate |
| Reservoir/stream sample | Dữ liệu luồng dài hạn | Distribution phụ thuộc sampling design |
| Incremental profile | Cập nhật từ partitions mới | Corrections/retractions phải xử lý |

### 29.1. Bẫy “sample sạch”

Một sample 100 events không có lỗi không chứng minh toàn bộ billion events không có lỗi. Nếu cần confidence interval hoặc sampling error, phải biết **cách chọn mẫu**; không lấy `sample PASS rate` làm guarantee hard quality acceptance.

### 29.2. Các chỉ số cần ghi khi sample

```text
population ID and size
sampling frame
strata and inclusion probabilities
sample size by group
seed / deterministic selection rule
as-of / snapshot
estimator and weighting
confidence method / uncertainty
missingness and exclusions
limitations
```

Nếu source partition P1 chỉ có bốn observed events nhưng manifest expected sáu, sampling từ observed **không thể khám phá** hai missing IDs; phải đối soát source metadata riêng.

## 30. Profiling theo nhóm: để không che lỗi tập trung

Dữ liệu có thể có quality rate tốt ở P0 nhưng source incomplete ở P1:

```text
P0 expected6 observed6 ontime6
   source observed completeness 100%

P1 expected6 observed4 ontime3
   source observed completeness 66.6667%
   on-time completeness          50.0000%

Global observed completeness
   10/12 = 83.3333%
```

Phân tầng thêm theo:

- Tenant, source system, entity type.
- Business window, event day/weekday/hours.
- Producer version/schema version, connector, pipeline release.
- Region, country, currency và channel nếu hợp đồng cho phép.
- First-time vs existing customer, order value band.
- Reference data version và data correction revision.

### 30.1. Simpson's paradox và trọng số

`(pass_P0+pass_P1)/(n_P0+n_P1)` là event-weighted rate; trung bình `(rate_P0+rate_P1)/2` cho trọng số ngang nhau cho mỗi partition. Hai công thức chỉ trùng trong vài trường hợp. Nếu population mix thay đổi theo thời gian, tổng rate có thể xấu đi dù rate của mỗi nhóm đều cải thiện. Cần công bố **group denominators và weighting policy**.

## 31. Từ hồ sơ một lần đến baseline

Một profile ngày đầu cung cấp **đường cơ sở ban đầu**, không nhất thiết đã là baseline ổn định. Để dựng baseline:

1. Chọn metric contract và giữ rule/normalization versions.
2. Thu đủ nhiều business windows/cycles có lịch nguồn đại diện.
3. Kiểm gaps, retry/late corrections, historical reference availability.
4. Phân tầng theo nguồn, tenant, weekday, seasonality, producer version.
5. Tách **known incidents** và legitimate seasonal swings.
6. Tính median/MAD/quantiles hoặc các mô hình phù hợp; ghi training window.
7. Đề nghị thresholds theo **consumer impact** và owner approvals.
8. Theo dõi monitor-of-monitor để phân biệt **không lỗi** với **không đo được**.
9. Khi rule semantics đổi, tạo baseline mới hoặc chạy backtest/bridge; đừng nối series thầm lặng.

### 31.1. Khi nào nên cảnh báo?

- Hard rule violation phát hiện rõ, đặc biệt uniqueness/accuracy/reference.
- Source manifest thiếu partitions hoặc completeness dưới hợp đồng.
- Timeliness breaching lịch nguồn/cutoff.
- Drift/outlier đủ bằng chứng theo baseline và business segment.
- Collector không báo đo đúng lịch, reference unavailable hoặc số evaluations thiếu.

Không đặt ngưỡng chỉ để giảm noise mà bỏ qua rủi ro consumer. Statistical anomaly là tín hiệu điều tra; hard contract fail là sự kiện kiểm soát có độ ưu tiên khác.

## 32. Biến một phát hiện thành câu hỏi điều tra

Một kết quả profiling tốt bao gồm **điều thấy, evidence, tác động có thể có và câu hỏi mở**.

| Phát hiện | Điều đã biết | Điều chưa biết | Câu hỏi với owner |
|---|---|---|---|
| P1 missing2 by count | Verified expected6 vs observed4 | IDs/amount của hai events | Source có sequence inventory/replay? |
| E003 customer blank | Requiredness không đạt | Mapping nào làm blank? | Có upstream NULL/sentinel? |
| E004 amount0 | Numeric value invalid theo fixture contract | Free order exception? | Contract có cho zero không? |
| E006 status PENDING_X | Ngoài approved domain | Enum mới hay producer bug? | Schema change request ở đâu? |
| E008 USD | Currency sai contract | Unit mapping/source exception? | Ai có quyền sửa amount/currency? |
| O007 E007/E009 | Hai IDs cùng business key | Duplicate submit hay correction? | Event semantics/revision thế nào? |
| E009 late | First receipt10:17 > cutoff10:15 | Producer/queue lag root cause | Traces/clock skew? |
| E002 ledger mismatch500 | So được và khác reference | Source hay ledger revision sai? | Ledger effective-time và owner? |
| Email E005 missing | FULFILLED + email NULL | Email được giao từ nguồn nào? | Có conditional exemption hợp lệ? |

**Không ghi root cause là “producer bug” chỉ từ rule FAIL.** Có thể xác nhận violation trước, còn nguyên nhân cần trace/replay và evidence bổ sung.

## 33. Ưu tiên những câu hỏi nào trước?

Có thể dùng thứ tự khảo sát:

1. **Can we trust the measurement?** Manifest/source snapshot/collector có đầy đủ không?
2. **What is the consumer risk?** Missing source, settlement duplicates, monetary mismatches có hard impact?
3. **What is the affected scope?** Distinct event IDs, partitions, tenants, business groups.
4. **Can we safely isolate?** Quarantine/hold only impacted scope, không cắt cả pipeline nếu không cần.
5. **Who can verify the cause?** Source owner/reference owner/engineering.
6. **What evidence closes the question?** New source revision, exact reconciliation, next-window monitoring.

Một dashboard chỉ xếp lỗi theo `COUNT(rule_failures)` có thể ưu tiên sai: một mismatch tiền quan trọng không nhất thiết tạo nhiều rule rows. Đặt severity/scope/urgency/uncertainty theo policy đã phê duyệt; không gọi “amount potentially affected” là confirmed loss.

## 34. Vòng đời của một profiling report

```text
SOURCE CONTRACT + BUSINESS QUESTION
             ↓
     VERIFIED SNAPSHOT/AS-OF
             ↓
      GRAIN + POPULATION
             ↓
 STRUCTURE / COLUMN / RELATION PROFILE
             ↓
  MANIFEST / REFERENCE / TEMPORAL CHECK
             ↓
  EVIDENCE + UNKNOWN / N/A EXPLICIT
             ↓
  FINDINGS + ROOT-CAUSE HYPOTHESES
             ↓
  RULE PROPOSALS + OWNER REVIEW
             ↓
  GOLDEN TESTS + VERSIONED METRICS
             ↓
  MONITORING + REPLAY/CORRECTIONS
```

### 34.1. Đừng sửa dữ liệu ngay từ profiling script

Profiling nên **read-only**. Nếu thấy E002 lệch ledger500, không chạy `UPDATE source_amount=2500` trực tiếp. Cần owner xác định authority, correction revision, data lineage, quarantine và consumer impact. Profile mới chạy trên corrected snapshot nên có **revision mới**; không overwrite historical evidence.

### 34.2. Data quality score là phụ trợ

Có thể tổng hợp dimension scores theo business weights, nhưng một điểm 95/100 không làm source manifest tự đủ hay duplicate settlement tự hết. Consumer readiness phải xét **hard gates** và measurement trust, không dựa duy nhất vào composite score.

## 35. Quyền riêng tư và an toàn khi khảo sát

Profiling thường tiếp cận trực tiếp dữ liệu thô. Trước khi chạy:

- Chỉ profile **phạm vi được cấp quyền**, không export toàn bộ raw PII.
- Dùng **aggregate counts, hashed/opaque event IDs, restricted evidence refs**.
- Giới hạn sample rows trong báo cáo; redact email/phone/payment information.
- Giữ retention, purpose limitation, access/audit và encryption theo policy.
- Không đưa payload bí mật vào log SQL/Java/JUnit/CI.
- Không dùng live production UPDATE/DELETE hoặc temp table thiếu chính sách.
- Truy vấn có query timeout/resource budgets, chạy trên read replica/test snapshot nếu cho phép.
- Nếu dùng approximate stats, gắn nhãn estimated và sai số.
- Hạn chế suy thông tin cá nhân từ các nhóm quá nhỏ khi publish report.

Trong fixture, email `a@example.test` và `b@example.test` chỉ là dữ liệu giả định; trong báo cáo thật chỉ nên hiển thị **counts** hoặc evidence refs.

## 36. Hiệu năng: profiling quy mô lớn mà vẫn tin cậy

Với hàng tỷ rows:

### 36.1. Phân loại scan

- **Cheap metadata:** schema, partition inventory, file size, manifests; nhanh nhưng không thay row-level profile.
- **Partition-scope aggregation:** daily/hourly, tenant/source segments; tận dụng pruning.
- **Exact critical checks:** identity conflicts, uniqueness trên business grain, source/fact parity.
- **Approximate exploratory checks:** sampled histogram, top-k, distinct estimates khi mục tiêu chỉ là tìm giả thuyết.
- **Incremental maintained profile:** cập nhật theo partitions; cần xử lý late data, corrections, deletions, SCD revisions.

### 36.2. Query design

- Chỉ SELECT các cột cần profile; tránh `SELECT *`/full raw export.
- Đảm bảo một snapshot nhất quán khi chạy nhiều truy vấn liên quan.
- Dùng statistics/`EXPLAIN` để hoạch định, nhưng không coi optimizer stats là con số kiểm toán chính xác.
- Giới hạn grouping cardinality; danh sách full distinct values có thể cực lớn.
- Ghi query hash, snapshot ID, row counts, predicates, normalized keys, durations.
- Đừng dùng `LIMIT 1000` rồi báo global NULL rate; nó chỉ mô tả 1000 rows được chọn.
- Kết quả kiểm hard uniqueness cần chính xác hoặc có final exact verify, không dựa độc nhất vào HLL.

## 37. Ma trận kiểm thử 60 câu hỏi

Các ID là **đề xuất test cases**, không phải khẳng định đã chạy 60 automated tests.

| ID | Tình huống | Expected / câu trả lời |
|---|---|---|
| P01 | Nhận đúng 11 raw attempts | `attempt_count=11` |
| P02 | Retry E008 identical payload | One canonical E008 |
| P03 | Same-ID changed payload | Conflict, never silent dedup |
| P04 | Duplicate attempt ID | Reject |
| P05 | Canonical unique source IDs | 10 |
| P06 | Distinct business keys | 9 |
| P07 | Duplicate group O007 | E007,E009 |
| P08 | Duplicate qua partitions | Vẫn phát hiện |
| P09 | Same order khác tenant | Khác namespace |
| P10 | Same order khác event kind | Theo business contract |
| P11 | Verified manifest expected | 12 |
| P12 | P0 expected/observed | 6/6 |
| P13 | P1 expected/observed | 6/4 |
| P14 | Missing as-of | 2 by count |
| P15 | Source as-of rate | 10/12 |
| P16 | Source on-time rate | 9/12 |
| P17 | E009 nhận muộn | FAIL cutoff |
| P18 | E010 đúng cutoff inclusive | PASS |
| P19 | Cutoff+1ns | FAIL |
| P20 | EventAt exactly windowStart | PASS |
| P21 | EventAt exactly windowEnd | FAIL |
| P22 | Manifest unverified | UNKNOWN/UNTRUSTED |
| P23 | Expected partition không observed | Missing count, không bỏ |
| P24 | Manifest expected0 | Valid-empty policy |
| P25 | E003 customer whitespace | Missing after trim |
| P26 | Customer null | Missing |
| P27 | Customer nonblank | Present |
| P28 | E004 amount0 | Nonpositive |
| P29 | Amount -1 | Invalid theo contract |
| P30 | Amount positive USD E008 | Positivity PASS, currency FAIL |
| P31 | E006 status PENDING_X | Domain FAIL |
| P32 | SQL NOT IN with NULL | Xử lý IS NULL riêng |
| P33 | Email raw NULL | 8/10 |
| P34 | Email known applicable | 3 |
| P35 | Email present applicable | 2 |
| P36 | Email conditional FAIL | E005 |
| P37 | Email conditional UNKNOWN | E006 |
| P38 | Email N/A on SUBMITTED | 6 events |
| P39 | Ledger VND comparable | 9 |
| P40 | Ledger PASS | 8 |
| P41 | Ledger FAIL | E002, abs delta500 |
| P42 | Ledger accuracy UNKNOWN | E008 |
| P43 | Reference timeout | UNKNOWN/ERROR, not NOT_FOUND |
| P44 | Event-rule count | 10×9=90 |
| P45 | Rule PASS count | 73 |
| P46 | Rule FAIL count | 9 |
| P47 | Rule UNKNOWN count | 2 |
| P48 | Rule N/A count | 6 |
| P49 | Distinct failed events | 8 |
| P50 | Missing rule result | Evaluation coverage failure |
| P51 | Duplicate rule-result pair | Executor/result conflict |
| P52 | VND events | 9 |
| P53 | VND raw total | 43000 |
| P54 | VND median | 5000 |
| P55 | VND continuous p90 | 9200 |
| P56 | USD included in VND SUM | Reject unit mixing |
| P57 | Raw retry at10:19 | Không làm event freshness mới |
| P58 | Missing two source IDs | IDs/amounts UNKNOWN |
| P59 | Profile score cao, hard source FAIL | Consumer not READY |
| P60 | Correction/replay | New revision, old evidence retained |

## 38. Hai mươi bài tập có lời giải

### 38.1. Bài A — Mục đích của profiling

Một người chạy `COUNT(*)` và `COUNT(col)` rồi nói đã kiểm xong chất lượng dữ liệu. Nhận xét?

**Lời giải:** Chưa đủ. Cần grain, verified expected source, schema/domain, distributions, cross-column conditional rules, uniqueness, timeliness, accuracy reference, evidence/coverage và consumer purpose. Count/null là **một phần** của profiling.

### 38.2. Bài B — 11 attempts, 10 events

Nguồn có 11 delivery attempts; E008 được gửi hai lần cùng payload.

**Lời giải:** Canonical unique events **10**, extra transport attempt **1**. Không dùng 11 làm denominator event quality. Same-ID/different-payload phải giữ conflict chứ không bỏ.

### 38.3. Bài C — Source completeness

Manifest P0=6,P1=6; as-of observed P0=6,P1=4.

**Lời giải:** Expected12, observed10, missing2 theo count. Completeness `10/12≈83,3333%`. Không giả định hai missing IDs là E011/E012 nếu manifest không có inventory.

### 38.4. Bài D — On-time khác as-of

E009 nhận 10:17Z sau cutoff10:15Z; E010 nhận đúng cutoff. Hai source IDs còn thiếu as-of.

**Lời giải:** On-time9/12=75%, missed-cutoff3: E009 late+hai unseen. As-of observed10/12; E009 vẫn thuộc observed-asOf.

### 38.5. Bài E — Blank khác NULL

E003 customer chứa ba dấu cách.

**Lời giải:** Theo normalization fixture, `NULLIF(BTRIM(customer_id),'') IS NULL`; customer completeness **9/10**. `IS NOT NULL` đơn thuần sẽ bỏ sót blank.

### 38.6. Bài F — Email raw missing

Tám events email NULL; trong đó chỉ E005 FULFILLED thiếu email. E006 status invalid.

**Lời giải:** Raw email NULL share **8/10=80%**; conditional requiredness PASS2/FAIL1/N/A6/UNKNOWN1; known-applicable completeness **2/3≈66,6667%**. Không gọi 80% là tỷ lệ vi phạm.

### 38.7. Bài G — UNKNOWN hay N/A?

E006 status `PENDING_X` chưa được xác định là SUBMITTED hay FULFILLED, email NULL.

**Lời giải:** Status validity FAIL; email applicability **UNKNOWN**, vì chưa đủ chứng cứ email bắt buộc hay không. Không tự N/A để nâng rate.

### 38.8. Bài H — Positivity và currency

E008 amount8000, currency USD nhưng nguồn chỉ kỳ vọng VND.

**Lời giải:** Amount positivity PASS, currency contract FAIL và ledger accuracy UNKNOWN do không cùng unit/reference. Không cộng 8000 USD với VND.

### 38.9. Bài I — Accuracy có bằng chứng

E002 amount2000 VND; reference ledger-R1 xác nhận2500 VND.

**Lời giải:** FAIL accuracy, signed delta -500 VND, absolute delta500 VND. Không gọi đó là confirmed financial loss; cần nguồn authoritative và transaction semantics.

### 38.10. Bài J — Một nhóm trùng, hai affected IDs

E007/E009 khác source IDs nhưng cùng order O007, cùng event kind.

**Lời giải:** Một duplicate business-key group, **hai affected events**; distinct business keys9/10. Nếu contract là một SALE_CONFIRMED/order, cả E007 và E009 vi phạm uniqueness.

### 38.11. Bài K — Rollup rule outcomes

Chín required rules trên 10 canonical events.

**Lời giải:** Expected90 observations: **73 PASS + 9 FAIL + 2 UNKNOWN + 6 N/A**. Phải kiểm 90 **unique event-rule pairs**, không chỉ count90.

### 38.12. Bài L — Có bao nhiêu unique failed events?

E009 fail uniqueness và cutoff; E006 fail status và email UNKNOWN; E008 fail currency và ledger UNKNOWN.

**Lời giải:** **8 unique failed event IDs**: E002,E003,E004,E005,E006,E007,E008,E009. Có 9 FAIL occurrences vì E009 hai FAIL; UNKNOWN không cộng vào FAIL.

### 38.13. Bài M — Distribution đúng đơn vị

Chín VND amounts: 0,1000,2000,3000,5000,6000,7000,9000,10000.

**Lời giải:** Min0, median5000, continuous p90=9200, max10000, sum43000 VND. E008 USD không thuộc sum/histogram VND.

### 38.14. Bài N — Outlier có phải sai?

E010 amount10000 là giá trị lớn nhất.

**Lời giải:** **Không tự kết luận sai.** Nó là điểm cần khảo sát theo segment/baseline. Rule positive và ledger của E010 PASS trong fixture; outlier flag phải được xem là tín hiệu, không phải chứng cứ accuracy FAIL.

### 38.15. Bài O — Freshness đo cái gì?

Tại as-of10:20Z, raw retry cuối lúc10:19Z, canonical first receipt muộn nhất10:17Z, eventAt muộn nhất10:09Z.

**Lời giải:** Raw attempt recency1 phút, first-receipt recency3 phút, event-time freshness11 phút. Ba metric có đối tượng khác nhau; retry không làm nguồn có event mới.

### 38.16. Bài P — Profile không đầy đủ

Một dashboard tính rule success trên 10 observed events và thấy evaluator chạy90/90 checks. Có thể nói source quality đã đạt100%?

**Lời giải:** Không. **Evaluation coverage90/90=100% trên observed**, nhưng source completeness10/12≈83,33%. Hai sự kiện chưa nhận không thể được evaluator đánh giá.

### 38.17. Bài Q — SQL NULL trap

Một query dùng `WHERE status NOT IN ('SUBMITTED','FULFILLED')` để lấy invalid status.

**Lời giải:** Với NULL, `NOT IN` cho UNKNOWN; query có thể bỏ sót. Dùng `status IS NULL OR status NOT IN (...)` và pin contract xử lý blank/sentinel.

### 38.18. Bài R — Sampling trên partition lỗi

Một sample từ P0 cho thấy expected=observed6. Người học tuyên bố toàn nguồn đầy đủ.

**Lời giải:** Sai. P1 expected6, observed4. Cần manifest by partition và full source coverage; sample P0 không thể suy ra P1.

### 38.19. Bài S — Bất đồng SQL và Java

PostgreSQL `BTRIM` cho một chuỗi Unicode là present, Java `strip` cho blank.

**Lời giải:** Có **normalization mismatch**. Viết golden test vectors theo Unicode/locale, version normalization policy và bảo đảm SQL/Java dùng cùng ngữ nghĩa trước khi so metrics.

### 38.20. Bài T — Sau profiling, ai quyết định READY?

Profile có hai events nguồn thiếu, một late, business duplicate và ledger mismatch. Consumer Finance muốn full-source settlement.

**Lời giải:** **Không READY/BLOCK** theo hard source and financial gates giả định, dù một số checks PASS. Profiling phải trình bày evidence, risks và unresolved questions; business/data consumer owner phê duyệt policy/waiver, không phải người viết SQL tùy ý.

## 39. Runbook 20 bước: từ câu hỏi tới kết quả có thể sử dụng

1. Xác định use case, owner và **hậu quả khi dữ liệu sai**.
2. Ghi rõ source contract, versions, schema, source/canonical/business grain.
3. Chụp immutable source snapshot, event window, cutoff, as-of, timezone.
4. Đọc verified manifest: expected partitions/counts/IDs nếu có.
5. Kiểm raw attempts, retries, payload conflicts **trước** canonicalize.
6. Kiểm source expected vs observed và unexpected/missing partitions.
7. Profile schema/parse rejects và field physical/logical types.
8. Định nghĩa missingness: NULL, blank, malformed, sentinel, N/A.
9. Profile column-level counts, distinct, min/max/top values.
10. Tách unit/currency trước histogram/sum/percentiles.
11. Kiểm cross-column conditional requirements.
12. Kiểm business uniqueness trên đúng namespace/grain, gồm cross-partition.
13. Kiểm event-time/receipt-time và inclusive/exclusive boundaries.
14. Đối chiếu reference có thẩm quyền, lưu UNKNOWN khi chưa so được.
15. Kiểm expected rule results và measurement completeness.
16. Phân tầng findings theo tenant/source/partition/window.
17. Tách **confirmed violation** khỏi **outlier** và **root-cause hypothesis**.
18. Soạn profile report có numerator/denominator, source/evidence/limitation.
19. Review với producer/data steward/consumer để chốt rules, actions và hard gates.
20. Lưu profile lineage, thiết lập baseline/monitoring, replay có revision khi correction.

### 39.1. Mẫu câu tóm tắt kết quả cho stakeholder

> “Trên snapshot `orders-profile-W0-v1`, manifest xác minh 12 sự kiện nguồn nhưng mới nhận 10 tại as-of10:20Z, trong đó 9 trước cutoff10:15Z. Trên 10 canonical events, 9 rule checks/event tạo 90 kết quả (73 PASS, 9 FAIL, 2 UNKNOWN, 6 N/A). Có một business-key duplicate group liên quan E007/E009; accuracy VND có một mismatch E002 với absolute delta500 VND và một trường hợp không thể so E008 do currency USD. Chưa đủ chứng cứ để sử dụng nguồn này cho full-source Finance settlement; cần producer/ledger owner xác minh các khoản thiếu, lỗi và chính sách xử lý.”

Đây là **kết luận theo fixture**, không đại diện dữ liệu production.

## 40. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Bắt đầu bằng COUNT mà không xác định grain | Counts không so được | Contract + population trước |
| Dùng raw attempts làm event count | Retry tăng giả số events | Canonicalize có evidence |
| `DISTINCT` trước check payload conflict | Che source identity conflict | Digest verification |
| Dùng observed làm expected | Source tự100% | Verified manifest |
| Không LEFT JOIN expected partitions | Bỏ missing P1 | Manifest→observed join |
| Báo missing IDs khi chỉ biết count | Bịa evidence | Unknown identities |
| Gộp late với missing-as-of | Double count | Tách cutoff/as-of |
| Dùng latest retry làm newest event | Freshness sai | EventAt/first receipt riêng |
| Trộn UTC/local date không pin timezone | Window lệch | Typed Instant/TIMESTAMPTZ |
| Bỏ endExclusive boundary | Hai windows trùng rows | Nửa mở `[start,end)` |
| NULL only, bỏ blank/sentinel | Under-count missing | Version normalization |
| Email NULL toàn cột = FAIL | False conditional errors | Applicable denominator |
| Status unknown → email N/A | Che dependency | UNKNOWN |
| UNKNOWN/ERROR → PASS | False green | Typed outcomes/evidence |
| Currency USD cộng vào VND | Sai số tiền | Segment unit |
| Positivity PASS → Accuracy PASS | Sai dimension | Verified ledger/reference |
| Reference timeout → not found | Sai nguyên nhân | UNKNOWN/ERROR |
| Dùng COUNT(DISTINCT order) để chọn winner | Che business duplicate | Affected group evidence |
| Nhầm 9 FAIL với 9 events lỗi | Đếm trùng E009 | Distinct failed IDs |
| P90 không nêu thuật toán | SQL/Java lệch | CONT/DISC documented |
| Outlier tự thành data error | False positive | Owner review + context |
| Profile chỉ trên accepted facts | Che quarantined anomalies | Profile canonical/raw separately |
| Sample xanh → entire source sạch | Bỏ rare errors | Scope/confidence |
| LIMIT1000 → global metric | Selection bias | Sample contract |
| Approx distinct dùng làm hard uniqueness gate | Sai số sketch | Exact verify |
| Một kết quả có code version nhưng thiếu reference | Không replay được | Full lineage |
| So metric khác rule version như một series | False trend/drift | Metric contract version |
| Collector không chạy → fail_count0 | Không đo thành sạch | MISSING_MEASUREMENT |
| Đăng raw PII vào ticket | Leak | Opaque IDs/restricted refs |
| Profile script tự UPDATE production | Mất audit/source authority | Read-only, approved correction |
| Overall score cao → Finance READY | Bỏ source/financial hard gates | Consumer-specific readiness |

## 41. Ghi nhớ

**Lập hồ sơ dữ liệu (data profiling) bắt đầu bằng việc đặt đúng câu hỏi**, không phải bằng một biểu đồ hay một câu SQL. Trước khi đo, phải biết **ai dùng dữ liệu, một dòng nghĩa là gì, tập nguồn được kỳ vọng có bao nhiêu, trạng thái nguồn đã final chưa, những trường nào bắt buộc theo điều kiện nào, unit/time/reference có thẩm quyền là gì**.

Trên fixture, **11 raw attempts chỉ tương ứng 10 canonical events**, trong khi manifest kỳ vọng **12**; **10/12** đã nhận ở as-of và **9/12** đúng cutoff. Chín checks mỗi event tạo **90 kết quả = 73 PASS + 9 FAIL + 2 UNKNOWN + 6 NOT_APPLICABLE**, nhưng chỉ **8 unique event IDs** có ít nhất một FAIL. Accuracy đã xác minh trên chín VND events là **8/9 PASS**; E008 USD vẫn UNKNOWN. VND distribution có **sum43.000, median5.000, continuous p90=9.200**, không trộn USD.

Giá trị lớn nhất của data profiling là **biết điều gì đã được chứng minh và điều gì chưa thể kết luận**. Những câu hỏi tiếp theo sẽ trở thành **hợp đồng quy tắc, bài kiểm thử, hành động khắc phục và tín hiệu giám sát có mẫu số, bằng chứng và chủ sở hữu rõ ràng**. Khi đó DATA_QUALITY mới giúp người dùng đưa ra quyết định an toàn, thay vì chỉ xác nhận dữ liệu “đúng định dạng”.
