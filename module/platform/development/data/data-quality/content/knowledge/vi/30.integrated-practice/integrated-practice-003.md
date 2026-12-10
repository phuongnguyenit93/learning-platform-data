# Lập hồ sơ dữ liệu và danh sách vấn đề theo mức ảnh hưởng

Một hệ thống nhận **13 lượt giao dữ liệu** từ nguồn đơn hàng. Dashboard hiển thị 12 bản ghi duy nhất, có vẻ chỉ thiếu một bản ghi so với tổng lượt giao. Nhưng nguồn đã xác nhận phải có **14 sự kiện nghiệp vụ** trong cửa sổ xử lý: thực tế còn **hai sự kiện chưa đến**, một sự kiện đã đến **sau cutoff**, hai sự kiện có **chênh lệch sổ đối soát**, hai sự kiện cùng một **khóa nghiệp vụ**, và một số trường bị thiếu hoặc sai quy tắc. Nếu chỉ sắp danh sách vấn đề theo **số dòng lỗi**, nhóm xử lý có thể sửa một trường trạng thái nhỏ trước khi nhận ra dữ liệu quyết toán có nguy cơ sai.

Bài **“Lập hồ sơ dữ liệu và danh sách vấn đề theo mức ảnh hưởng”** thuộc chương **Thực hành tổng hợp**, mô-đun **DATA_QUALITY**. Mục đích không phải thu thập vài tỷ lệ null rồi chấm điểm chung, mà là kết nối các năng lực: **data profiling**, định nghĩa quy tắc, đo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, phát hiện bất thường, cách ly bản ghi lỗi, đối soát nguồn–đích, giám sát pipeline và quản trị danh sách vấn đề bằng **SQL và Java**.

Toàn bộ sự kiện, số tiền, tên nguồn và ngưỡng dưới đây là **fixture học tập giả định**. Các giá trị ảnh hưởng tiền tệ là ví dụ có giới hạn, **không phải thiệt hại đã xác nhận**. Mã minh họa dùng **PostgreSQL 15+** và **Java 17**, có expected output và bài tập để thực hành trong môi trường riêng. Việc viết bài này không chạy bước QA chuyên sâu của STEP 6.

> **Nguyên tắc trung tâm:** Hồ sơ dữ liệu trả lời **“Dữ liệu thực tế trông như thế nào, bằng chứng mạnh đến đâu?”**; danh sách vấn đề trả lời **“Sai ở đâu, ảnh hưởng tới ai, cần xử lý thứ tự nào, và điều kiện nào chứng minh đã khắc phục?”**. Số lần vi phạm quy tắc, số sự kiện bị ảnh hưởng, số sự kiện nguồn thiếu và tổng tiền có rủi ro là **bốn đại lượng khác nhau**.

## 1. Mục tiêu học tập và sản phẩm bàn giao

Sau bài này, người học có thể:

1. Xác lập **đơn vị quan sát (grain)** cho delivery attempt, canonical source event, business entity, rule observation và fact đã xuất bản.
2. Xây **hồ sơ cấu trúc, thiếu dữ liệu, miền giá trị, phân bố, độ đa dạng, khóa, độ mới, đối soát nguồn tham chiếu** có denominator minh bạch.
3. Xác nhận completeness bằng **manifest độc lập**, không lấy observed count tự đặt làm expected.
4. Phân biệt **retry cùng event ID/payload** với **hai event IDs khác nhau cùng business key**.
5. Xây quy tắc kiểm dữ liệu có kết quả `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, `ERROR`, kèm evidence và measurement state.
6. Tính đúng **96 lượt đánh giá = 86 PASS + 9 FAIL + 1 UNKNOWN** trên fixture 12 sự kiện × 8 quy tắc.
7. Suy **7 unique quarantined events**, **5 accepted events**, không nhầm 9 FAIL occurrences với 9 bản ghi lỗi.
8. Đo **source completeness 12/14**, **source on-time 11/14**, số sự kiện nguồn thiếu theo count, và nguyên nhân chậm giao.
9. So bản ghi với **reference/ledger snapshot có chứng cứ**, không chuyển currency sai đơn vị thành “accuracy PASS”.
10. Phân biệt **phân bố bất thường cần điều tra** với **vi phạm quy tắc đã có bằng chứng**.
11. Tạo **issue register** có fingerprint, phạm vi, impacted IDs, nguyên nhân giả thuyết, ảnh hưởng, evidence confidence, owner, SLA, action, trạng thái và phép kiểm đóng.
12. Xếp mức ưu tiên có chính sách: **consumer risk, phạm vi ảnh hưởng, tính khẩn cấp và bất định**, không dùng count-only.
13. Tránh **double counting** khi một sự kiện vi phạm nhiều rules hoặc một incident xuất hiện qua nhiều chỉ số.
14. Tính rõ **absolute ledger delta** và **gross value potentially affected**, không trình bày thành số tiền thất thoát.
15. Viết SQL PostgreSQL lập hồ sơ, kiểm uniqueness, expected-vs-observed, rule counts, reconciliation và issue score.
16. Viết Java 17 cho canonicalization, profiling, typed rules, source metric, decisions, issue ranking và fact parity.
17. Thiết kế tests, runbook ứng phó và tiêu chí hoàn tất một vòng khắc phục.
18. Diễn giải kết quả cho Source Owner, Finance Consumer, Data Steward, Engineering và on-call theo cùng một bộ bằng chứng.

**Sản phẩm đầu ra mong đợi** của bài thực hành:

- Một **profile report** có population/denominator, thời gian đo, nguồn bằng chứng và hạn chế.
- Một **rule-results table** ở grain `(sourceSnapshot,eventId,ruleId,ruleVersion)`.
- Một **source reconciliation report** theo partition và cutoff.
- Một **event disposition table**: accepted, quarantined hoặc pending.
- Một **issue register được xếp ưu tiên**, các issue có owner và cách chứng minh khắc phục.
- Một **consumer readiness decision** có lý do; không dựa chỉ vào “quality score tốt”.

## 2. Case study: nguồn đơn hàng cần phục vụ đối soát Finance

Tổ chức giả định có nguồn `ORDER_API` của tenant `T1` gửi các sự kiện `SALE_CONFIRMED`. Quy trình quyết toán nhận dữ liệu theo business window, kiểm schema và business rules, đối chiếu **ledger-R1** và đưa các sự kiện hợp lệ vào fact ứng viên.

**Hợp đồng fixture**:

```text
module/service               DATA_QUALITY
tenant/source                T1 / ORDER_API
event kind                   SALE_CONFIRMED
source snapshot              orders-W0-v1
reference snapshot           ledger-R1-verified
rule catalog                 dq-profile-v1
business event window        [2026-12-10T10:00:00Z,
                              2026-12-10T10:12:00Z)
receipt cutoff               2026-12-10T10:20:00Z
evaluation as-of             2026-12-10T10:30:00Z
timezone of all timestamps   UTC (Instant)
currency expectation         VND
money representation         integer minor units;
                              fixture: 1 minor=1 VND

source manifest              manifest-W0-v1
manifest state               CLOSED + VERIFIED
partition P0 expected        7 unique events
partition P1 expected        7 unique events
expected TOTAL               14 unique events

delivery attempts            13
canonical events             12
same-ID identical retry       1 (E008)
payload identity conflicts    0
observed P0/P1                7/5
on-time P0/P1                 7/4
observed by as-of            12
observed by cutoff           11
```

Manifest **chỉ bảo đảm số lượng theo partition**, không chứa tất cả expected IDs. Vì vậy có thể kết luận **P1 còn hai sự kiện chưa nhận tại as-of**, nhưng **không thể bịa ID, amount hoặc customer** của chúng.

### 2.1. Phân biệt ba loại “bản ghi”

```text
Transport/delivery attempt:
  D008   eventId E008 first received 10:07:30Z
  D008R  eventId E008 retry received 10:19:00Z
       ↓ identity/payload check
Canonical source event:
  E008   exactly one business event occurrence
       ↓ 8 rule evaluations
Rule observations:
  8 results for E008
       ↓ disposition
Accepted fact:
  at most one logical fact for E008
```

Nếu lấy raw attempts13 làm mẫu số mọi metric, một retry sẽ bị đếm hai lần. Nếu dùng `DISTINCT event_id` trước khi kiểm payload conflict, có thể che trường hợp cùng ID mang **nội dung khác nhau**. Luồng đúng là **kiểm xung đột, lưu tất cả attempts, sau đó canonicalize có kiểm soát**.

## 3. Fixture chuẩn: 12 sự kiện duy nhất

Sự kiện E001…E012 có `eventAt` lần lượt 10:00Z…10:11Z, thuộc cửa sổ nửa mở `[10:00,10:12)`. E001…E007 nằm ở P0; E008…E012 nằm ở P1. Mặc định nhận sau event time 30 giây. Riêng E011 nhận 10:25Z (**muộn**); E012 nhận **đúng cutoff 10:20Z**. E008 có thêm identical retry lúc 10:19Z nhưng first receipt vẫn là 10:07:30Z.

| Event ID | Part | Order | Customer | Status | Currency | Amount | Đặc điểm |
|---|---|---|---|---|---|---:|---|
| E001 | P0 | O001 | C001 | CAPTURED | VND | 12.000 | Hợp lệ |
| E002 | P0 | O002 | C002 | CAPTURED | VND | 20.000 | Hợp lệ |
| E003 | P0 | O003 | **NULL** | CAPTURED | VND | 15.000 | Thiếu customer |
| E004 | P0 | O004 | C004 | CAPTURED | VND | **0** | Amount sai; ledger ghi 30.000 |
| E005 | P0 | O005 | C005 | **UNKNOWN_STATUS** | VND | 9.000 | Status ngoài domain |
| E006 | P0 | O006 | C006 | CAPTURED | **USD** | 7.500 | Sai currency so với contract VND |
| E007 | P0 | **O007** | C007 | CAPTURED | VND | **500.000** | Trùng business key E012; ledger ghi 480.000 |
| E008 | P1 | O008 | C008 | CAPTURED | VND | 25.000 | Valid, có delivery retry |
| E009 | P1 | O009 | C009 | CAPTURED | VND | 40.000 | Hợp lệ |
| E010 | P1 | O010 | C010 | CAPTURED | VND | 60.000 | Hợp lệ |
| E011 | P1 | O011 | C011 | CAPTURED | VND | **300.000** | Nhận 10:25Z, sau cutoff |
| E012 | P1 | **O007** | C012 | CAPTURED | VND | **7.000** | Trùng business key E007; nhận đúng cutoff |

**Cảnh báo về đơn vị:** E006 có raw amount 7.500 **USD**, không thể cộng vào tổng VND hoặc quy đổi theo tỷ giá tự suy đoán. Phải làm rõ currency/contract và reference authority trước.

### 3.1. Ledger có thể kiểm định độ chính xác ở đâu?

Snapshot `ledger-R1-verified` có một reference amount theo **source event ID** cho **11 sự kiện có currency VND**. Đối với:

- E004: source amount **0 VND**, ledger amount **30.000 VND**.
- E007: source amount **500.000 VND**, ledger amount **480.000 VND**.
- Chín event VND còn lại: reference amount trùng source amount.
- E006: currency USD trái contract VND → **accuracy UNKNOWN do chưa xác nhận đơn vị/reference phù hợp**, không so số 7.500 với amount VND.

**Độ chính xác chỉ kiểm được khi có nguồn đối chiếu đáng tin**, effective-time/identity đúng và cùng đơn vị. Ledger mismatch là **sai lệch đã chứng minh theo reference**; chưa tự chứng minh producer là nguyên nhân gốc.

### 3.2. Cửa sổ thời gian và cutoff

```text
business window: [10:00Z,10:12Z)
   E001 at 10:00Z  → inside
   E012 at 10:11Z  → inside
   at 10:12Z       → outside (exclusive end)

receipt cutoff inclusive: 10:20Z
   E012 received 10:20:00Z → on-time
   E011 received 10:25:00Z → late

evaluation as-of: 10:30Z
   E011 is observed by as-of,
   but historical on-time remains FAIL.
```

Không dùng thời điểm hệ thống hiện tại làm cutoff của fixture, không sửa lịch sử nhận đúng hạn chỉ vì event đã đến về sau. Trong Java test dùng `Clock.fixed`; trong SQL dùng `TIMESTAMPTZ` với offset rõ.

## 4. Mô hình hồ sơ dữ liệu: đo gì và với mẫu số nào?

**Data profiling** không phải một truy vấn `COUNT(*)`. Cần nêu grain, population, phương thức canonicalize, phân nhóm, giới hạn truy vấn và bằng chứng.

| Nhóm profiling | Câu hỏi | Metric/đầu ra |
|---|---|---|
| Structure/schema | Cột nào có, kiểu nào? | Type/schema drift, parse errors |
| Completeness | Trường bắt buộc/nguồn có đủ? | Missing fields, manifest coverage |
| Validity | Giá trị có đúng domain/range? | Invalid amount/status/currency |
| Accuracy | Có khớp reference có thẩm quyền? | Mismatched IDs, absolute deltas, unknown |
| Consistency | Đơn vị, trạng thái, nguồn–đích thống nhất? | Currency contracts, cross-table parity |
| Uniqueness | Canonical/business keys có trùng? | Distinct IDs, conflict groups |
| Timeliness | Có đúng cutoff/freshness? | First receipt vs cutoff, latency |
| Distribution | Bất thường ở nhóm/giá trị? | Min/p50/p90/max, null/skew, candidate anomalies |
| Operational evidence | Có đo đầy đủ không? | Required check coverage, monitor health |
| Consumer readiness | Snapshot dùng được cho ai? | Hard gates, accepted-fact parity |

Mỗi metric cần: `populationId`, `sourceSnapshotId`, `asOf`, `ruleVersion`, `measurementState`, **numerator và denominator**, cùng `evidenceRef`. Một tỷ lệ “99%” mà không biết expected population hay đã loại NULL/UNKNOWN có thể gây hiểu lầm.

## 5. Hồ sơ cấp giao nhận: attempts, canonical và xung đột

Đầu tiên phải xác định có bao nhiêu sự kiện logic:

```text
raw delivery attempts                 13
distinct source event IDs             12
extra attempts relative to IDs         1
same-ID/same-payload retries           1
same-ID/conflicting-payload groups     0
distinct business keys                11
business-duplicate groups              1
business-duplicate affected events     2
```

Phân biệt:

1. **Transport retry:** D008 và D008R cùng `eventId=E008`, business payload giống; khác thời điểm *giao lại*. Chúng không tạo một sale mới.
2. **Payload identity conflict:** cùng `eventId` nhưng payload khác; cần quarantine/incident, **không tự chọn latest**.
3. **Business duplicate:** E007 và E012 có **khác event IDs** nhưng cùng business key `(T1,ORDER_API,O007,SALE_CONFIRMED)`. Do contract quy định chỉ một SALE_CONFIRMED/business key nên **cả hai FAIL** cho tới khi có correction authority.

Không tính transport attempt13 trong numerator/denominator của rule-level canonical event metric 12.

## 6. Hồ sơ độ đầy đủ nguồn: expected không thể suy từ observed

Source manifest đã xác minh **P0=7, P1=7**. Quan sát:

| Partition | Expected | Observed as-of | By cutoff | Missing as-of | Missed cutoff |
|---|---:|---:|---:|---:|---:|
| P0 | 7 | 7 | 7 | 0 | 0 |
| P1 | 7 | **5** | **4** | **2** | **3** |
| **Tổng** | **14** | **12** | **11** | **2** | **3** |

As-of completeness:

\[
\frac{12}{14}\times100 = 85.7143\%.
\]

On-time completeness:

\[
\frac{11}{14}\times100 = 78.5714\%.
\]

Số bị lỡ cutoff **3** gồm **hai sự kiện chưa biết ID** và **một sự kiện E011 đã đến muộn**. Không cộng thêm E011 vào missing-as-of2. Không giả định hai sự kiện nguồn thiếu có giá trị 0 VND.

### 6.1. Khi nào metric phải UNKNOWN?

Nếu manifest không CLOSED/VERIFIED, expected14 có thể chưa đáng tin: metric không được FINAL/PASS. Phải trả `UNKNOWN/UNTRUSTED_MANIFEST`. Nếu expected0/observed0, không tùy tiện ghi 100%; cần **valid-empty policy**. Nếu expected partition P1 xuất hiện nhưng observed0, phải báo thiếu7 thay vì bỏ khỏi phép nhóm.

### 6.2. Source coverage khác rule evaluation coverage

Một executor có thể đánh giá **đầy đủ 96/96 event-rule pairs trên 12 observed events**, nhưng nguồn vẫn thiếu **2/14**. Hai tỷ lệ khác nghĩa:

```text
evaluation coverage on observed:
  96/96 = 100%

source as-of coverage:
  12/14 = 85.7143%

source on-time coverage:
  11/14 = 78.5714%
```

Không thay `sourceExpected=14` thành 12 để làm dashboard xanh.

## 7. Hồ sơ trường và phân bố

Định nghĩa missing/invalid theo contract, không theo cảm giác. Kết quả trên **12 canonical events**:

| Chỉ số | Tử số | Mẫu số | Tỷ lệ |
|---|---:|---:|---:|
| Customer không NULL/blank | 11 | 12 | 91,6667% |
| Amount dương | 11 | 12 | 91,6667% |
| Status trong miền | 11 | 12 | 91,6667% |
| Currency đúng VND | 11 | 12 | 91,6667% |
| Business key unique ở event level | 10 | 12 | 83,3333% |
| Ledger accuracy PASS (trong toàn bộ canonical) | 9 | 12 | 75,0000% |
| Ledger accuracy PASS **trong 11 events cùng đơn vị đã có evidence** | 9 | 11 | 81,8182% |
| Nhận đúng cutoff trên observed | 11 | 12 | 91,6667% |
| EventAt trong business window | 12 | 12 | 100,0000% |

**Không lấy 9/12 làm “accuracy rate trên applicable evidence” mà bỏ UNKNOWN**: 9/12 là PASS trên population toàn bộ, 9/11 là PASS trên 11 observations đã so được, trong đó có 2 FAIL. E006 là **UNKNOWN** và phải công bố riêng.

### 7.1. Phân bố amount trên 11 sự kiện VND

Loại **E006 USD** ra khỏi phân bố VND; giữ E004 amount0 vì đây là raw-profile value và phải thấy bất thường. Các amount VND đã sắp xếp:

```text
0, 7000, 9000, 12000, 15000, 20000,
25000, 40000, 60000, 300000, 500000
```

Các thống kê fixture:

| Metric | Giá trị |
|---|---:|
| Population VND events | 11 |
| NULL amount trong 11 VND | 0 |
| Nonpositive amount | 1 |
| Min | 0 VND |
| Median/p50 | 20.000 VND |
| Continuous p90 | 300.000 VND |
| Max | 500.000 VND |
| Sum of raw VND amount | 988.000 VND |
| Mean | 89.818,1818 VND |

Giá trị lớn E007 **500.000**, E011 **300.000** đáng rà soát theo nhóm hàng/tenant/seasonality, nhưng **“hiếm” không mặc nhiên là “sai”**. E007 được xác nhận FAIL accuracy vì **ledger lệch**, không phải đơn thuần do vượt p90.

### 7.2. Bẫy thống kê phổ biến

- So lượng USD với VND trong cùng histogram là sai unit.
- Chỉ tính distribution trên accepted events sẽ **che chính những trường lỗi** cần khám phá.
- Median/p90 trên 11 points là mô tả fixture, không phải seasonal baseline tin cậy.
- `PERCENTILE_CONT` nội suy; `PERCENTILE_DISC` chọn giá trị quan sát, hai hàm có thể khác.
- Nhiều null/0 có thể kéo p50 và các moments; ghi **population và missing policy**.
- Trộn tenant/partition có case-mix khác gây Simpson's paradox; profile theo nhóm rồi aggregate có weighting đúng.

## 8. Tám quy tắc kiểm dữ liệu bắt buộc

| Rule ID | Dimension | PASS | FAIL / UNKNOWN |
|---|---|---|---|
| CUSTOMER_REQUIRED | Completeness | Customer nonblank | FAIL E003 |
| AMOUNT_POSITIVE | Validity | Amount VND-unit amount>0; kiểm số dương trên raw typed amount | FAIL E004 |
| STATUS_DOMAIN | Validity | `CAPTURED` hoặc `REFUNDED` | FAIL E005 |
| CURRENCY_EXPECTED | Consistency/validity | `currency=VND` | FAIL E006 |
| BUSINESS_UNIQUE | Uniqueness | Một distinct event ID/business key | FAIL E007,E012 |
| LEDGER_ACCURACY | Accuracy | Amount khớp verified ledger cùng currency | FAIL E004,E007; UNKNOWN E006 |
| RECEIPT_CUTOFF | Timeliness | First receipt<=10:20Z | FAIL E011 |
| EVENT_WINDOW | Validity/timeliness | 10:00Z<=eventAt<10:12Z | 12 PASS |

Amount positivity là quy tắc typed numeric độc lập: E006 amount7500 là **số dương**, vì vậy `AMOUNT_POSITIVE=PASS` nhưng `CURRENCY_EXPECTED=FAIL` và `LEDGER_ACCURACY=UNKNOWN`. Điều này cho thấy **một rule PASS không chứng minh bản ghi sẵn sàng dùng**.

### 8.1. Measurement state riêng

Các outcomes:

```text
PASS             evidence checked, rule satisfied
FAIL             evidence checked, rule violated
UNKNOWN          dependency/unit/reference unresolved
NOT_APPLICABLE   applicability proved false
ERROR            evaluator could not complete
```

Measurement metadata:

```text
FINAL            completed and trusted
PROVISIONAL      not yet final
MISSING          no result produced
UNTRUSTED        source/reference evidence unreliable
```

Trong fixture, 96 observations đều đã được thực thi; E006 accuracy là **UNKNOWN được ghi nhận đầy đủ**, không phải một result bị mất. Nếu collector không chạy, đó là **missing measurement** và coverage không thể xem như 100%.

## 9. Oracle vàng: đếm quy tắc không đếm trùng sự kiện

Mỗi `(eventId,ruleId)` có **đúng một** result. Với 12 events ×8 rules:

\[
N_{\mathrm{expected\ checks}}=12\times8=96.
\]

| Rule | PASS | FAIL | UNKNOWN | N/A | Tổng |
|---|---:|---:|---:|---:|---:|
| CUSTOMER_REQUIRED | 11 | 1 | 0 | 0 | 12 |
| AMOUNT_POSITIVE | 11 | 1 | 0 | 0 | 12 |
| STATUS_DOMAIN | 11 | 1 | 0 | 0 | 12 |
| CURRENCY_EXPECTED | 11 | 1 | 0 | 0 | 12 |
| BUSINESS_UNIQUE | 10 | 2 | 0 | 0 | 12 |
| LEDGER_ACCURACY | 9 | 2 | 1 | 0 | 12 |
| RECEIPT_CUTOFF | 11 | 1 | 0 | 0 | 12 |
| EVENT_WINDOW | 12 | 0 | 0 | 0 | 12 |
| **Tổng** | **86** | **9** | **1** | **0** | **96** |

Có **9 FAIL occurrences** nhưng chỉ **7 unique event IDs có FAIL**:

```text
E003  CUSTOMER_REQUIRED
E004  AMOUNT_POSITIVE + LEDGER_ACCURACY
E005  STATUS_DOMAIN
E006  CURRENCY_EXPECTED
      + LEDGER_ACCURACY UNKNOWN
E007  BUSINESS_UNIQUE + LEDGER_ACCURACY
E011  RECEIPT_CUTOFF
E012  BUSINESS_UNIQUE
```

Các events còn lại **E001,E002,E008,E009,E010** đều không có FAIL/UNKNOWN trong tám rules và là **candidate accepted**. Chúng **chưa tự động** làm full-source Finance READY.

### 9.1. Ba số khác nhau cần cùng công bố

- `ruleViolations=9`: số lần rule FAIL.
- `distinctFailedEvents=7`: số source events có ít nhất một FAIL.
- `issues=8`: số nhóm vấn đề trong **issue register**, vì source completeness là vấn đề không thể gắn IDs đầy đủ, một event có thể xuất hiện trong nhiều issue, và issue có thể là monitoring/contract chứ không chỉ rule violation.

Không dùng tổng tám issue affected-event counts làm số unique failed events.

## 10. Accepted/quarantined và exact fact parity

Policy fixture: bất cứ hard FAIL → **QUARANTINED**; không có FAIL nhưng hard UNKNOWN/ERROR/missing result → **PENDING**; chỉ còn PASS/N/A với evidence FINAL → **ACCEPTED**. N/A cần có chứng cứ áp dụng, không phải default.

| Decision | Event IDs | Count |
|---|---|---:|
| ACCEPTED | E001,E002,E008,E009,E010 | **5** |
| QUARANTINED | E003,E004,E005,E006,E007,E011,E012 | **7** |
| PENDING | Không có trong nominal fixture | 0 |

Accepted-only facts:

```text
E001  O001  12000  VND  10:00Z
E002  O002  20000  VND  10:01Z
E008  O008  25000  VND  10:07Z
E009  O009  40000  VND  10:08Z
E010  O010  60000  VND  10:09Z

accepted facts  = 5 unique event IDs
accepted amount = 157000 VND
```

**Count5/sum157000 chưa đủ chứng minh parity**: phải đối so exact namespace, event ID, business key, timestamp, amount, currency, snapshot và publication revision. Một row bị thay bằng row khác, cùng số lượng và tổng tiền, vẫn sai.

### 10.1. Quarantined value không phải loss

Tổng **raw amount VND** trên sáu quarantined VND events (E003,E004,E005,E007,E011,E012) là:

\[
15000+0+9000+500000+300000+7000
 = 831000\ \mathrm{VND}.
\]

E006 **7.500 USD** bị loại khỏi tổng VND. 831.000 VND là **gross raw value thuộc các events đang bị chặn**, *không phải* tổn thất, khoản còn thiếu, hoặc số cần hoàn tiền. Có overlapping issues; **không cộng số này với 507.000 hoặc 50.000** để ra tổng thiệt hại.

## 11. Đối chiếu ledger: phần sai lệch nào xác nhận được?

Với 11 events VND có reference phù hợp:

```text
E004: source 0;      ledger 30000
      signed delta source-ledger = -30000
      absolute delta              = 30000 VND

E007: source 500000; ledger 480000
      signed delta source-ledger = +20000
      absolute delta              = 20000 VND

total confirmed absolute discrepancy
      = 30000 + 20000 = 50000 VND

net signed difference = -30000 + 20000
      = -10000 VND
```

**50.000 VND** là tổng **chênh lệch tuyệt đối** được xác minh trên hai keys, không phải số thất thoát. **-10.000 VND** là net signed delta nhưng có thể che các sai lệch ngược chiều. Báo **cả per-key và gross/net**, không chỉ net.

E007 cũng thuộc nhóm duplicate business key với E012. Chưa có quyền kết luận cả nhóm O007 là hai giao dịch thực hay một lỗi đồng bộ. **Mất tiền thực tế bằng bao nhiêu vẫn UNKNOWN** cho tới khi có kiểm tra giao dịch/settlement/ledger authority.

## 12. Lập danh sách vấn đề khác với dump tất cả lỗi

Một **row-level error table** có thể có chín hàng FAIL; **issue register** phục vụ xử lý có chủ sở hữu và ảnh hưởng:

```text
CheckResult:
  one event × one rule
  outcome/reason/evidence

IssueOccurrence:
  rule failure or missing expected source scope
  attributable subject/scope and firstSeen

Issue:
  stable fingerprint
  group of related occurrences
  impact and consumer blast radius
  priority and owner
  root-cause hypothesis vs verified cause
  containment/remediation/verification
  lifecycle and evidence
```

Nhóm vấn đề không phải một phép `GROUP BY reason_code` đơn giản. Cần giữ sự khác biệt: E004 vừa amount0 vừa accuracy mismatch; E007 vừa duplicate vừa accuracy mismatch; E011 vừa chậm giao vừa góp phần giảm on-time source coverage. Chúng có thể liên hệ **một hoặc nhiều incident gốc**. Chưa có điều tra thì không khẳng định chúng chung nguyên nhân.

### 12.1. Fingerprint issue phải bền qua retry

Ví dụ:

```text
issue fingerprint:
  tenant=T1
  source=ORDER_API
  business_window=W0
  issue_category=BUSINESS_KEY_DUPLICATE
  normalized_group_key=O007
  source_snapshot_family=orders-W0

occurrence references:
  E007, E012
  result run=dq-profile-v1
  evidence=restricted://...
```

Nếu mỗi delivery retry tạo issue mới, on-call sẽ nhận alert bão. Ngược lại, đừng gộp hai tenant/source khác nhau chỉ vì cùng `orderId=O007`.

## 13. Định nghĩa “mức ảnh hưởng” trước khi sắp ưu tiên

Một danh sách xếp theo **COUNT(errors)** thường đẩy issue có 100 lỗi nhẹ lên trên một sai lệch đối soát làm chặn settlement. Nhưng ranking chỉ dùng số tiền cũng không đủ: source thiếu hai IDs **chưa biết amount**, nên “exposure=0” là cách tính sai.

Thang điểm **minh họa, phải được owner phê duyệt**:

\[
\text{ImpactScore} = 6S + 3C + 2U + X.
\]

Các thành phần:

| Thành phần | Phạm vi | Giải thích |
|---|---|---|
| `S` – severity | 1…5 | Hậu quả business/consumer, hard contract |
| `C` – scope/critical reach | 1…5 | Phạm vi hệ thống, partitions, consumers |
| `U` – urgency | 1…5 | Deadline, cutoff, settlement/reporting |
| `X` – uncertainty risk | 0…3 | Thiếu bằng chứng để lượng hóa và xử lý |

Mục tiêu của `X` là **không đánh “source missing IDs, amount unknown” bằng zero risk**. Nó **không thay** measurement confidence; mỗi issue vẫn cần evidence status riêng.

Ánh xạ gợi ý cho fixture:

```text
P0: score >= 50  → incident/containment now
P1: 35..49       → urgent owner/SLA
P2: 20..34       → planned remediation + verification
P3: <20          → backlog/monitor

Override:
  consumer hard legal/safety/settlement BLOCK
  or validated materiality policy
  may force P0 even when score lower.
```

Không coi công thức này là chuẩn chung của mọi doanh nghiệp. Nếu Finance policy yêu cầu BLOCK bất kể score, **hard gate có quyền ưu tiên**.

### 13.1. Giải thích từng hệ số

`S` có trọng số lớn nhất để phản ánh mức nghiêm trọng về nghiệp vụ; `C` tiếp theo vì lỗi đa khách hàng/đa phân vùng có blast radius lớn; `U` phản ánh SLA/time; `X` giúp phân biệt thông tin đã đủ với tác động còn chưa thể lượng hóa. **Không** dùng score để suy ra số tiền hoặc thay risk acceptance authority.

## 14. Issue register được xếp theo ảnh hưởng

| Thứ tự | Issue | Bằng chứng/ảnh hưởng | S/C/U/X | Score | Mức |
|---:|---|---|---|---:|---|
| 1 | **DQ-001 Source incomplete** | Expected14, observed12; 2 IDs chưa nhận, on-time11/14; full-source BLOCK | 5/5/5/3 | **58** | **P0** |
| 2 | **DQ-002 Duplicate business O007** | E007/E012, raw amount VND **507.000** trong nhóm đang rủi ro | 5/4/5/1 | **53** | **P0** |
| 3 | **DQ-003 Ledger discrepancies** | E004/E007, verified absolute delta **50.000 VND** | 5/4/5/0 | **52** | **P0** |
| 4 | **DQ-004 Currency contract** | E006 ghi **7.500 USD**, không thể coi là VND; accuracy UNKNOWN | 4/3/4/3 | **44** | **P1** |
| 5 | **DQ-005 Late receipt** | E011 amount300.000 VND nhận 10:25Z, lỡ cutoff | 4/3/4/0 | **41** | **P1** |
| 6 | **DQ-006 Zero amount** | E004 amount0; cùng event với ledger mismatch DQ-003 | 4/2/4/0 | **38** | **P1** |
| 7 | **DQ-007 Missing customer** | E003 amount15.000 VND; khó join customer dimension | 3/2/3/0 | **30** | **P2** |
| 8 | **DQ-008 Invalid status** | E005 amount9.000 VND, status ngoài domain | 3/2/3/0 | **30** | **P2** |

**Điểm ưu tiên là công cụ sắp việc, không phải chứng minh thiệt hại.** DQ-001 không có event IDs/amount cụ thể cho phần thiếu; vẫn P0 do chặn full-source readiness. DQ-002 507.000 VND là **tổng raw amounts của một nhóm khóa đáng ngờ**, **không phải double charge đã xác nhận**. DQ-003 50.000 VND là absolute discrepancy, không phải lỗ.

### 14.1. Nguyên tắc xử lý đồng điểm

DQ-007 và DQ-008 cùng score30. Sắp ổn định theo **hard gate, deadline thực, phạm vi consumer, evidence confidence, first seen, issue ID** theo policy; nếu tất cả bằng nhau, dùng issue ID chỉ để deterministic ordering. Không tuyên bố missing customer luôn nghiêm trọng hơn invalid status.

### 14.2. Đừng cộng các issue impacts

E004 xuất hiện ở **DQ-003 và DQ-006**. E007 xuất hiện ở **DQ-002 và DQ-003**. E011 đã tác động vào **DQ-001 on-time gap** và **DQ-005 late event**. Vì vậy:

```text
SUM(issue_affected_event_count)
  != COUNT(DISTINCT affected_event_id)

SUM(issue_raw_amount_at_risk)
  != authoritative monetary loss

SUM(source_missing_count and late_event_count)
  may double count missed cutoff if not scoped
```

Muốn ước lượng portfolio risk, trước hết **deduplicate theo event, business-key group, incident/cause và consumer scope**, phân biệt overlapping/independent exposures. Với hai source IDs chưa biết, phần tổng rủi ro tiền tệ vẫn **UNKNOWN**, không tự điền zero.

## 15. Một bản ghi issue phải chứa gì?

Mẫu tối thiểu:

| Thuộc tính | Câu hỏi |
|---|---|
| `issueId, fingerprint` | Có nhận diện ổn định giữa retry/replay? |
| `tenant/source/window/snapshot` | Nguồn và population nào? |
| `dimension, ruleIds, ruleVersions` | Vi phạm hợp đồng nào? |
| `evidenceState, evidenceRef` | Đã xác minh hay mới là nghi ngờ? |
| `expected/observed` | Đếm trên population/mẫu số nào? |
| `affectedSubjectIds/count` | Những IDs nào biết được? |
| `unknownSubjectCount` | Có thiếu IDs chưa thể liệt kê? |
| `monetaryValueType, unit` | Actual loss, absolute delta, gross at-risk hay unknown? |
| `severity/scope/urgency/uncertainty` | Cách ra mức ưu tiên và override? |
| `consumerReadinessImpact` | Report/settlement nào phải BLOCK? |
| `owner, onCall, SLA, dueAt` | Ai chịu trách nhiệm và tới khi nào? |
| `hypothesis vs verifiedCause` | RCA đã có bằng chứng chưa? |
| `containment, fix, backfill, verification` | Làm gì để khắc phục và chứng minh? |
| `status, firstSeen, lastSeen, revision` | Vòng đời có kiểm toán? |
| `exception/waiverRef/expiry` | Có miễn trừ được duyệt không? |

### 15.1. Không lưu raw PII vào issue ticket

E003 thiếu customer; các events khác có customer IDs giả. Trong production, ticket nên chứa **opaque event IDs và restricted evidence refs**, không paste raw email, tên, số điện thoại hoặc nội dung thanh toán. Người có quyền truy cập evidence vault mới xem bản gốc; cần retention, audit và redaction policy.

## 16. Từ priority đến hành động khắc phục

| Issue | Owner gợi ý | Containment | Remediation | Verification để đóng |
|---|---|---|---|---|
| DQ-001 missing source | Source Ops | BLOCK full-source publish | Đối soát manifest, replay missing partitions | Verified14/14 và cutoff breach được ghi trung thực |
| DQ-002 duplicate O007 | Orders/Source Owner | Quarantine E007/E012; ngăn double fact | Xác nhận authoritative event/correction | Không còn unapproved duplicate; exact impacted IDs resolved |
| DQ-003 ledger mismatch | Finance/Data Steward | Block affected fact revisions | Xác minh ledger, sửa source hoặc reference theo quyền | Per-key exact parity, delta0 hoặc documented exception |
| DQ-004 currency E006 | Producer/Schema Owner | Quarantine, unit UNKNOWN | Sửa mapping/contract, xác minh tỷ giá nếu có policy | Currency policy PASS, accuracy FINAL |
| DQ-005 late E011 | Ingestion/SRE | Giữ on-time FAIL; reconcile eventual | Điều tra lag/backpressure, retry/replay | SLA windows kế tiếp đạt; incident đã giải |
| DQ-006 zero E004 | Producer | Quarantine; liên kết DQ-003 | Khôi phục amount có chứng cứ | Positive amount + ledger match |
| DQ-007 missing customer | Customer Data Owner | Quarantine nếu consumer hard | Bổ sung ID/reference có thẩm quyền | Requiredness/reference integrity PASS |
| DQ-008 invalid status | Producer/Contract Owner | Quarantine | Sửa enum/mapping hoặc version rule hợp lệ | Domain PASS, consumer re-evaluated |

**Không sửa số tiền hoặc gán customer tùy ý để test xanh.** Dữ liệu sửa phải có **source correction authority**, giữ revision/provenance và chạy lại các rules, facts, consumer gates.

## 17. Vòng đời issue: từ OPEN đến VERIFIED

Một workflow gợi ý:

```text
DETECTED
    ↓ evidence triage
OPEN / OWNER_ASSIGNED
    ↓ containment applied
INVESTIGATING
    ↓ root cause evidence
REMEDIATION_IN_PROGRESS
    ↓ replay/correction in new revision
PENDING_VERIFICATION
    ↓ rule + source + fact + consumer gates pass
VERIFIED_CLOSED
```

Có các nhánh:

- `FALSE_POSITIVE_CONFIRMED`: có bằng chứng rule/measurement sai; sửa implementation/contract với version, **không xóa occurrence**.
- `ACCEPTED_RISK`: exception/waiver có owner, purpose, expiry và scope; **không đổi FAIL thành PASS**.
- `REOPENED`: regression/replay cho kết quả fail.
- `BLOCKED_EXTERNAL`: phụ thuộc source/reference authority; cập nhật SLA/next action.

### 17.1. Điều kiện đóng không chỉ là “đã deploy fix”

Ví dụ DQ-003 không đóng chỉ vì producer sửa code. Phải có **source snapshot revision**, actual corrected amounts có authority, rerun ledger accuracy cho đúng affected events, exact accepted fact parity và consumer decision mới. Giữ lịch sử discrepancy cũ cho audit.

## 18. SQL PostgreSQL: kiểm attempts và retry trước canonicalization

Ví dụ SQL chạy trên CTE fixture nhỏ; không tạo/sửa database production. Để kiểm **raw delivery attempts13** và distinct event IDs12, không cần đủ payload; ở môi trường thật phải lưu payload digest/identity để phân biệt retry với conflict.

```sql
WITH attempts(delivery_id,event_id,received_at) AS (
  VALUES
  ('D001','E001',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('D002','E002',TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('D003','E003',TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('D004','E004',TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('D005','E005',TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('D006','E006',TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('D007','E007',TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('D008','E008',TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('D008R','E008',TIMESTAMPTZ '2026-12-10T10:19:00Z'),
  ('D009','E009',TIMESTAMPTZ '2026-12-10T10:08:30Z'),
  ('D010','E010',TIMESTAMPTZ '2026-12-10T10:09:30Z'),
  ('D011','E011',TIMESTAMPTZ '2026-12-10T10:25:00Z'),
  ('D012','E012',TIMESTAMPTZ '2026-12-10T10:20:00Z')
)
SELECT
  COUNT(*) AS delivery_attempts,
  COUNT(DISTINCT event_id) AS distinct_source_ids,
  COUNT(*) - COUNT(DISTINCT event_id)
    AS additional_attempts
FROM attempts;
```

Expected **13 / 12 / 1**. Query này **không tự chứng minh retry identical**. Để kiểm, so **payload fingerprint cho business fields cùng event ID**, loại transport headers/receivedAt khỏi digest payload. Nếu digest khác, bảo vệ evidence và tạo identity conflict; không dùng `DISTINCT ON` chọn winner trước khi kiểm conflict.

### 18.1. First receipt vs last receipt

E008 có first receipt10:07:30Z và retry10:19Z. SLA theo **first valid receipt**, không tự dùng last retry để làm E008 có latency cao hơn. Có thể theo dõi last-attempt và retry count ở operational metrics, nhưng **đừng thay semantics của original arrival timestamp**.

## 19. SQL: fixture canonical và ledger dùng chung

Đây là query **tự chạy độc lập** minh họa 12 canonical events và 11 authoritative ledger references. Trong ví dụ SQL, source identity `tenant/source` đều cố định; production phải lấy từ cột thật và kiểm mixed namespaces.

```sql
WITH canonical(
    event_id,part_id,order_id,customer_id,
    status_code,currency_code,amount_minor,
    event_at,first_received_at
) AS (
  VALUES
  ('E001','P0','O001','C001','CAPTURED','VND',
   12000::BIGINT,TIMESTAMPTZ '2026-12-10T10:00:00Z',
   TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('E002','P0','O002','C002','CAPTURED','VND',
   20000::BIGINT,TIMESTAMPTZ '2026-12-10T10:01:00Z',
   TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('E003','P0','O003',NULL::TEXT,'CAPTURED','VND',
   15000::BIGINT,TIMESTAMPTZ '2026-12-10T10:02:00Z',
   TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('E004','P0','O004','C004','CAPTURED','VND',
   0::BIGINT,TIMESTAMPTZ '2026-12-10T10:03:00Z',
   TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('E005','P0','O005','C005','UNKNOWN_STATUS','VND',
   9000::BIGINT,TIMESTAMPTZ '2026-12-10T10:04:00Z',
   TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('E006','P0','O006','C006','CAPTURED','USD',
   7500::BIGINT,TIMESTAMPTZ '2026-12-10T10:05:00Z',
   TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('E007','P0','O007','C007','CAPTURED','VND',
   500000::BIGINT,TIMESTAMPTZ '2026-12-10T10:06:00Z',
   TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('E008','P1','O008','C008','CAPTURED','VND',
   25000::BIGINT,TIMESTAMPTZ '2026-12-10T10:07:00Z',
   TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('E009','P1','O009','C009','CAPTURED','VND',
   40000::BIGINT,TIMESTAMPTZ '2026-12-10T10:08:00Z',
   TIMESTAMPTZ '2026-12-10T10:08:30Z'),
  ('E010','P1','O010','C010','CAPTURED','VND',
   60000::BIGINT,TIMESTAMPTZ '2026-12-10T10:09:00Z',
   TIMESTAMPTZ '2026-12-10T10:09:30Z'),
  ('E011','P1','O011','C011','CAPTURED','VND',
   300000::BIGINT,TIMESTAMPTZ '2026-12-10T10:10:00Z',
   TIMESTAMPTZ '2026-12-10T10:25:00Z'),
  ('E012','P1','O007','C012','CAPTURED','VND',
   7000::BIGINT,TIMESTAMPTZ '2026-12-10T10:11:00Z',
   TIMESTAMPTZ '2026-12-10T10:20:00Z')
),
ledger(event_id,expected_amount_minor) AS (
  VALUES
  ('E001',12000::BIGINT),
  ('E002',20000::BIGINT),
  ('E003',15000::BIGINT),
  ('E004',30000::BIGINT),
  ('E005',9000::BIGINT),
  ('E007',480000::BIGINT),
  ('E008',25000::BIGINT),
  ('E009',40000::BIGINT),
  ('E010',60000::BIGINT),
  ('E011',300000::BIGINT),
  ('E012',7000::BIGINT)
),
prepared AS (
  SELECT
    c.*,
    l.expected_amount_minor,
    COUNT(*) OVER (
      PARTITION BY BTRIM(c.order_id)
    ) AS business_group_size
  FROM canonical c
  LEFT JOIN ledger l ON l.event_id=c.event_id
),
checks AS (
  SELECT
    p.event_id,
    r.rule_id,
    r.outcome
  FROM prepared p
  CROSS JOIN LATERAL (
    VALUES
    (
      'CUSTOMER_REQUIRED',
      CASE WHEN NULLIF(BTRIM(p.customer_id),'') IS NULL
           THEN 'FAIL' ELSE 'PASS' END
    ),
    (
      'AMOUNT_POSITIVE',
      CASE WHEN p.amount_minor IS NULL
                OR p.amount_minor<=0
           THEN 'FAIL' ELSE 'PASS' END
    ),
    (
      'STATUS_DOMAIN',
      CASE WHEN p.status_code IS NULL OR
                p.status_code NOT IN ('CAPTURED','REFUNDED')
           THEN 'FAIL' ELSE 'PASS' END
    ),
    (
      'CURRENCY_EXPECTED',
      CASE WHEN p.currency_code='VND'
           THEN 'PASS' ELSE 'FAIL' END
    ),
    (
      'BUSINESS_UNIQUE',
      CASE WHEN p.business_group_size=1
           THEN 'PASS' ELSE 'FAIL' END
    ),
    (
      'LEDGER_ACCURACY',
      CASE
        WHEN p.currency_code IS DISTINCT FROM 'VND'
          THEN 'UNKNOWN'
        WHEN p.expected_amount_minor IS NULL
          THEN 'UNKNOWN'
        WHEN p.amount_minor IS NULL
          THEN 'UNKNOWN'
        WHEN p.amount_minor
             IS DISTINCT FROM p.expected_amount_minor
          THEN 'FAIL'
        ELSE 'PASS'
      END
    ),
    (
      'RECEIPT_CUTOFF',
      CASE WHEN p.first_received_at <=
        TIMESTAMPTZ '2026-12-10T10:20:00Z'
        THEN 'PASS' ELSE 'FAIL' END
    ),
    (
      'EVENT_WINDOW',
      CASE WHEN p.event_at >=
          TIMESTAMPTZ '2026-12-10T10:00:00Z'
        AND p.event_at <
          TIMESTAMPTZ '2026-12-10T10:12:00Z'
        THEN 'PASS' ELSE 'FAIL' END
    )
  ) AS r(rule_id,outcome)
)
SELECT
  rule_id,
  COUNT(*) AS evaluated,
  COUNT(*) FILTER (WHERE outcome='PASS') AS pass_count,
  COUNT(*) FILTER (WHERE outcome='FAIL') AS fail_count,
  COUNT(*) FILTER (WHERE outcome='UNKNOWN') AS unknown_count
FROM checks
GROUP BY rule_id
ORDER BY rule_id;
```

Đầu ra mong đợi đúng bảng tám rules ở phần 9. Query là demo trên một tenant/source/event-kind; nếu chạy trên nhiều tenant/source, business duplicate group phải là `PARTITION BY tenant,source,normalized_order_id,event_kind`, không chỉ orderId.

### 19.1. Vì sao có 96 observations?

`prepared` có 12 canonical events; `CROSS JOIN LATERAL VALUES` sinh **8 rule rows/event**. Kết quả trước `GROUP BY` phải có **96 rows và 96 distinct `(event_id,rule_id)`**. Không tự đặt expected=`COUNT(checks)` nếu evaluator có khả năng bỏ rule; cần catalog count × source identity count độc lập.

## 20. SQL: profile phân bố tiền mà không trộn currency

Ví dụ CTE thu gọn chỉ gồm `currency_code,amount_minor`; vẫn giữ 12 source events:

```sql
WITH amounts(event_id,currency_code,amount_minor) AS (
  VALUES
    ('E001','VND',12000::BIGINT),
    ('E002','VND',20000::BIGINT),
    ('E003','VND',15000::BIGINT),
    ('E004','VND',0::BIGINT),
    ('E005','VND',9000::BIGINT),
    ('E006','USD',7500::BIGINT),
    ('E007','VND',500000::BIGINT),
    ('E008','VND',25000::BIGINT),
    ('E009','VND',40000::BIGINT),
    ('E010','VND',60000::BIGINT),
    ('E011','VND',300000::BIGINT),
    ('E012','VND',7000::BIGINT)
)
SELECT
  COUNT(*) AS all_canonical_events,
  COUNT(*) FILTER (WHERE currency_code='VND')
    AS vnd_events,
  COUNT(*) FILTER (WHERE currency_code<>'VND'
                       OR currency_code IS NULL)
    AS unexpected_currency_events,
  COUNT(*) FILTER (WHERE currency_code='VND'
                     AND amount_minor<=0)
    AS nonpositive_vnd_events,
  MIN(amount_minor) FILTER (WHERE currency_code='VND')
    AS vnd_min,
  PERCENTILE_CONT(0.5)
    WITHIN GROUP (ORDER BY amount_minor)
    FILTER (WHERE currency_code='VND')
    AS vnd_p50,
  PERCENTILE_CONT(0.9)
    WITHIN GROUP (ORDER BY amount_minor)
    FILTER (WHERE currency_code='VND')
    AS vnd_p90,
  MAX(amount_minor) FILTER (WHERE currency_code='VND')
    AS vnd_max,
  SUM(amount_minor) FILTER (WHERE currency_code='VND')
    AS vnd_sum
FROM amounts;
```

Expected:

```text
all_canonical_events       12
vnd_events                 11
unexpected_currency         1
nonpositive_vnd_events      1
vnd_min                     0
vnd_p50                 20000
vnd_p90                300000
vnd_max                500000
vnd_sum                988000
```

Với amountMinor kiểu `BIGINT`, `PERCENTILE_CONT` trả numeric-like continuous result theo implementation PostgreSQL; giá trị fixture đúng ngay trên ordered values. Nếu dùng `SUM` lớn hơn phạm vi downstream integer, kiểm overflow/precision; dùng `NUMERIC` hoặc `BigDecimal` theo contract.

## 21. SQL: manifest source theo partition và cutoff

```sql
WITH manifest(part_id,expected_unique) AS (
  VALUES ('P0',7),('P1',7)
),
canonical(event_id,part_id,first_received_at) AS (
  VALUES
  ('E001','P0',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('E002','P0',TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('E003','P0',TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('E004','P0',TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('E005','P0',TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('E006','P0',TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('E007','P0',TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('E008','P1',TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('E009','P1',TIMESTAMPTZ '2026-12-10T10:08:30Z'),
  ('E010','P1',TIMESTAMPTZ '2026-12-10T10:09:30Z'),
  ('E011','P1',TIMESTAMPTZ '2026-12-10T10:25:00Z'),
  ('E012','P1',TIMESTAMPTZ '2026-12-10T10:20:00Z')
),
counts AS (
  SELECT part_id,
    COUNT(DISTINCT event_id) AS observed_asof,
    COUNT(DISTINCT event_id) FILTER (
      WHERE first_received_at <=
        TIMESTAMPTZ '2026-12-10T10:20:00Z'
    ) AS observed_cutoff
  FROM canonical
  WHERE first_received_at <=
    TIMESTAMPTZ '2026-12-10T10:30:00Z'
  GROUP BY part_id
)
SELECT
  m.part_id,m.expected_unique,
  COALESCE(c.observed_asof,0) AS observed_asof,
  COALESCE(c.observed_cutoff,0) AS observed_cutoff,
  m.expected_unique-COALESCE(c.observed_asof,0)
    AS missing_asof,
  m.expected_unique-COALESCE(c.observed_cutoff,0)
    AS missed_cutoff
FROM manifest m LEFT JOIN counts c
  ON c.part_id=m.part_id
ORDER BY m.part_id;
```

Expected **P0(7,7,7,0,0), P1(7,5,4,2,3)**. CTE này giả định manifest CLOSED/VERIFIED; production phải có trạng thái/evidence xác minh. Cần kiểm unexpected partitions bằng anti-join thêm, không chỉ left join expected→observed.

## 22. SQL: hai loại đối soát tiền phải tách biệt

Trước hết, **absolute ledger discrepancy** dùng hai mismatches đã được xác minh, không cần giả nguồn ledger sai hay đúng vì reference đã được pin `ledger-R1`:

```sql
WITH differences(
  event_id,source_amount_minor,ledger_amount_minor
) AS (
  VALUES
    ('E004',0::BIGINT,30000::BIGINT),
    ('E007',500000::BIGINT,480000::BIGINT)
)
SELECT
  event_id,
  source_amount_minor-ledger_amount_minor
    AS signed_delta,
  ABS(source_amount_minor-ledger_amount_minor)
    AS absolute_delta
FROM differences
ORDER BY event_id;
```

Expected E004 signed -30.000/abs30.000, E007 signed +20.000/abs20.000. `SUM(ABS(...))=50000` và `SUM(source-ledger)=-10000` nếu tổng hợp các dòng. **Không tự đổi abs delta thành confirmed financial loss.**

Tiếp theo là **potential gross value của duplicate group O007**:

```sql
WITH duplicate_group(
  event_id,order_id,amount_minor,currency
) AS (
  VALUES
  ('E007','O007',500000::BIGINT,'VND'),
  ('E012','O007',  7000::BIGINT,'VND')
)
SELECT
  order_id,
  COUNT(DISTINCT event_id) AS affected_events,
  SUM(amount_minor) AS raw_gross_involved_vnd
FROM duplicate_group
WHERE currency='VND'
GROUP BY order_id;
```

Kết quả **2 events, 507.000 VND**. Đây chỉ là **raw gross amount liên quan đến một duplicate business-key group**. Không khẳng định duplicated settlement 507.000 VND hay cộng nó với ledger discrepancy để công bố “thiệt hại tổng”.

## 23. SQL: xếp thứ tự issue một cách có thể kiểm

Một query dùng `VALUES` làm registry minh họa; score được tính bằng công thức công khai:

```sql
WITH issues(
  issue_id,title,severity,scope,urgency,uncertainty,
  owner,status
) AS (
  VALUES
  ('DQ-001','SOURCE_INCOMPLETE',5,5,5,3,
   'SOURCE_OPS','OPEN'),
  ('DQ-002','DUPLICATE_ORDER',5,4,5,1,
   'ORDER_OWNER','OPEN'),
  ('DQ-003','LEDGER_MISMATCH',5,4,5,0,
   'FINANCE','OPEN'),
  ('DQ-004','CURRENCY_CONTRACT',4,3,4,3,
   'PRODUCER','OPEN'),
  ('DQ-005','LATE_RECEIPT',4,3,4,0,
   'INGESTION_SRE','OPEN'),
  ('DQ-006','ZERO_AMOUNT',4,2,4,0,
   'PRODUCER','OPEN'),
  ('DQ-007','MISSING_CUSTOMER',3,2,3,0,
   'CUSTOMER_OWNER','OPEN'),
  ('DQ-008','INVALID_STATUS',3,2,3,0,
   'CONTRACT_OWNER','OPEN')
),
scored AS (
  SELECT *,
    6*severity+3*scope+2*urgency+uncertainty
      AS impact_score
  FROM issues
)
SELECT issue_id,title,impact_score,
  CASE
    WHEN impact_score>=50 THEN 'P0'
    WHEN impact_score>=35 THEN 'P1'
    WHEN impact_score>=20 THEN 'P2'
    ELSE 'P3'
  END AS provisional_priority,
  owner,status
FROM scored
ORDER BY impact_score DESC,issue_id;
```

Expected scores **58,53,52,44,41,38,30,30**. `provisional_priority` là đề xuất scoring, **không tự thay hard consumer gates/owner approval**. Trong production, lưu `scoringPolicyVersion`; nếu trọng số/threshold đổi, so priority lịch sử phải biết version.

## 24. SQL: accepted facts và exact parity

Một CTE tự chạy dùng các expected accepted rows và materialized candidate facts. `FULL OUTER JOIN` kiểm ID và field values; production cần namespace/snapshot/revision trong join keys.

```sql
WITH expected_accepted(
  event_id,order_id,event_at,amount_minor,currency_code
) AS (
  VALUES
  ('E001','O001',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   12000::BIGINT,'VND'),
  ('E002','O002',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   20000::BIGINT,'VND'),
  ('E008','O008',
   TIMESTAMPTZ '2026-12-10T10:07:00Z',
   25000::BIGINT,'VND'),
  ('E009','O009',
   TIMESTAMPTZ '2026-12-10T10:08:00Z',
   40000::BIGINT,'VND'),
  ('E010','O010',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',
   60000::BIGINT,'VND')
),
actual_facts(
  event_id,order_id,event_at,amount_minor,currency_code
) AS (
  VALUES
  ('E001','O001',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   12000::BIGINT,'VND'),
  ('E002','O002',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   20000::BIGINT,'VND'),
  ('E008','O008',
   TIMESTAMPTZ '2026-12-10T10:07:00Z',
   25000::BIGINT,'VND'),
  ('E009','O009',
   TIMESTAMPTZ '2026-12-10T10:08:00Z',
   40000::BIGINT,'VND'),
  ('E010','O010',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',
   60000::BIGINT,'VND')
),
diff AS (
  SELECT
    COALESCE(e.event_id,a.event_id) AS event_id,
    CASE
      WHEN e.event_id IS NULL THEN 'EXTRA_FACT'
      WHEN a.event_id IS NULL THEN 'MISSING_FACT'
      WHEN e.order_id IS DISTINCT FROM a.order_id
        OR e.event_at IS DISTINCT FROM a.event_at
        OR e.amount_minor IS DISTINCT FROM a.amount_minor
        OR e.currency_code IS DISTINCT FROM a.currency_code
        THEN 'VALUE_MISMATCH'
      ELSE 'MATCH'
    END AS parity
  FROM expected_accepted e FULL OUTER JOIN actual_facts a
    ON a.event_id=e.event_id
)
SELECT parity,COUNT(*) AS event_ids
FROM diff GROUP BY parity ORDER BY parity;
```

Expected **MATCH=5**, no other status. Để tránh `FULL OUTER JOIN` nhân rows do fact ID trùng, production phải kiểm **unique key** trước khi join. Một count5/sum157000 chỉ là kiểm phụ; exact key/time/amount/currency là kiểm chính.

## 25. Java 17: mô hình pipeline thực hành tích hợp

Mã dưới đây dùng **một file `IntegratedDataProfileDemo.java`**, chỉ JDK17, không cần database. Nó tách:

- `Delivery`: raw attempt và thời điểm giao.
- `Event`: payload business bất biến, không chứa transport receipt.
- `Canonical`: event + first receipt + số attempts.
- `Manifest` và `Context`: expected source, cutoff, as-of, reference.
- `Check`: outcome, rule, reason.
- `SourceMetric`: completeness theo partition.
- `Decision`: row disposition có reasons.
- `Fact` và `Parity`: accepted-only candidate facts.
- `Issue`: trọng số, owner, impacted IDs, risk evidence và score.

Điểm quan trọng: **canonicalize chỉ được phép gộp same-ID attempts nếu payload hoàn toàn giống**; receivedAt có thể khác vì retry. Bất cứ same-ID/different-payload nào phải tạo conflict, không “last write wins”.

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
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class IntegratedDataProfileDemo {
    private IntegratedDataProfileDemo() {}

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE, ERROR
    }
    public enum Measurement {
        FINAL, PROVISIONAL, MISSING, UNTRUSTED
    }
    public enum Disposition {
        ACCEPTED, QUARANTINED, PENDING
    }
    public enum Readiness {
        READY, BLOCK, UNKNOWN
    }
    public enum Rule {
        CUSTOMER_REQUIRED,
        AMOUNT_POSITIVE,
        STATUS_DOMAIN,
        CURRENCY_EXPECTED,
        BUSINESS_UNIQUE,
        LEDGER_ACCURACY,
        RECEIPT_CUTOFF,
        EVENT_WINDOW
    }

    public record Event(
        String id,String tenant,String source,
        String partition,String orderId,
        String kind,String customerId,
        String status,String currency,
        Long amountMinor,Instant eventAt
    ) {}

    public record Delivery(
        String attemptId,Event event,Instant receivedAt
    ) {
        public Delivery {
            Objects.requireNonNull(attemptId);
            Objects.requireNonNull(event);
            Objects.requireNonNull(receivedAt);
            if (attemptId.isBlank())
                throw new IllegalArgumentException(
                    "BLANK_ATTEMPT_ID");
        }
    }

    public record Canonical(
        Event event,Instant firstReceipt,int attempts
    ) {}

    public record Manifest(
        String id,Map<String,Integer> expectedByPart,
        boolean closed,boolean verified
    ) {
        public Manifest {
            Objects.requireNonNull(id);
            expectedByPart=Map.copyOf(expectedByPart);
            for(var e:expectedByPart.entrySet()) {
                if(e.getKey().isBlank()||e.getValue()<0)
                    throw new IllegalArgumentException(
                        "INVALID_MANIFEST");
            }
        }
        public long expected() {
            return expectedByPart.values().stream()
                .mapToLong(Integer::longValue).sum();
        }
    }

    public record Context(
        String runId,String snapshotId,
        Instant windowStart,Instant windowEnd,
        Instant cutoff,Instant asOf,
        Manifest manifest,
        String referenceVersion,
        Map<String,Long> verifiedLedgerVnd
    ) {
        public Context {
            Objects.requireNonNull(runId);
            Objects.requireNonNull(snapshotId);
            Objects.requireNonNull(windowStart);
            Objects.requireNonNull(windowEnd);
            Objects.requireNonNull(cutoff);
            Objects.requireNonNull(asOf);
            Objects.requireNonNull(manifest);
            Objects.requireNonNull(referenceVersion);
            verifiedLedgerVnd =
                Map.copyOf(verifiedLedgerVnd);
            if(!windowStart.isBefore(windowEnd)
                ||cutoff.isBefore(windowEnd)
                ||asOf.isBefore(cutoff)) {
                throw new IllegalArgumentException(
                    "INVALID_TIME_CONTEXT");
            }
        }
    }

    public record BusinessKey(
        String tenant,String source,String order,
        String kind
    ) {}

    public record Check(
        String eventId,Rule rule,Outcome outcome,
        String reason,Measurement measurement
    ) {
        public Check {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(measurement);
            if(outcome==Outcome.PASS
                &&measurement!=Measurement.FINAL)
                throw new IllegalArgumentException(
                    "PASS_NEEDS_FINAL_EVIDENCE");
            if((outcome==Outcome.FAIL
                ||outcome==Outcome.UNKNOWN
                ||outcome==Outcome.ERROR)
                &&(reason==null||reason.isBlank()))
                throw new IllegalArgumentException(
                    "NONPASS_NEEDS_REASON");
        }
    }

    public record SourceMetric(
        long expected,long observed,long byCutoff,
        Map<String,Long> observedByPart,
        Map<String,Long> ontimeByPart,
        Measurement measurement,Outcome outcome
    ) {
        public SourceMetric {
            observedByPart=Map.copyOf(observedByPart);
            ontimeByPart=Map.copyOf(ontimeByPart);
        }
    }

    public record Decision(
        String eventId,Disposition disposition,
        List<String> reasons
    ) {
        public Decision {
            reasons=List.copyOf(reasons);
        }
    }

    public record Fact(
        String snapshotId,String eventId,
        String orderId,Instant eventAt,
        long amountMinor,String currency
    ) {}

    public record Parity(
        boolean exact,long totalMinor,
        List<String> differences
    ) {
        public Parity {
            differences=List.copyOf(differences);
        }
    }

    public record Issue(
        String id,String title,String owner,
        int severity,int scope,
        int urgency,int uncertainty,
        Set<String> knownAffectedIds,
        String impactEvidence
    ) {
        public Issue {
            knownAffectedIds=
                Set.copyOf(knownAffectedIds);
            if(severity<1||severity>5
                ||scope<1||scope>5
                ||urgency<1||urgency>5
                ||uncertainty<0||uncertainty>3)
                throw new IllegalArgumentException(
                    "INVALID_IMPACT_INPUTS");
        }
        public int score() {
            return 6*severity+3*scope
                +2*urgency+uncertainty;
        }
        public String priority() {
            return score()>=50?"P0"
                :score()>=35?"P1"
                :score()>=20?"P2":"P3";
        }
    }

    static Instant time(String hhmmss) {
        return Instant.parse(
            "2026-12-10T"+hhmmss+"Z");
    }

    static String id(String prefix,int i) {
        return prefix+String.format(
            java.util.Locale.ROOT,"%03d",i);
    }

    static String normalize(String raw) {
        if(raw==null) return null;
        String normalized=raw.strip();
        return normalized.isEmpty()?null:normalized;
    }

    static void verify(boolean condition,String label) {
        if(!condition)
            throw new AssertionError(label);
    }

    public static List<Delivery> fixtureDeliveries() {
        long[] values={
            12000L,20000L,15000L,0L,
            9000L,7500L,500000L,25000L,
            40000L,60000L,300000L,7000L
        };
        List<Delivery> attempts=new ArrayList<>();

        for(int i=1;i<=12;i++) {
            Event event=new Event(
                id("E",i),"T1","ORDER_API",
                i<=7?"P0":"P1",
                i==12?"O007":id("O",i),
                "SALE_CONFIRMED",
                i==3?null:id("C",i),
                i==5?"UNKNOWN_STATUS":"CAPTURED",
                i==6?"USD":"VND",
                values[i-1],
                time(String.format(
                    java.util.Locale.ROOT,
                    "10:%02d:00",i-1))
            );

            Instant received=i==11
                ? time("10:25:00")
                :i==12
                    ? time("10:20:00")
                    :event.eventAt().plusSeconds(30);

            attempts.add(new Delivery(
                id("D",i),event,received));

            if(i==8) {
                // Same business payload, later transport retry.
                attempts.add(new Delivery(
                    "D008R",event,time("10:19:00")));
            }
        }
        return List.copyOf(attempts);
    }

    public static List<Canonical> canonicalize(
        List<Delivery> deliveries
    ) {
        Set<String> attemptIds=new HashSet<>();
        Map<String,List<Delivery>> groups=new HashMap<>();

        for(Delivery attempt:deliveries) {
            if(!attemptIds.add(attempt.attemptId()))
                throw new IllegalArgumentException(
                    "DUPLICATE_ATTEMPT_ID");
            groups.computeIfAbsent(
                attempt.event().id(),
                ignored->new ArrayList<>()
            ).add(attempt);
        }

        List<Canonical> result=new ArrayList<>();
        for(var entry:groups.entrySet()) {
            List<Delivery> batch=entry.getValue();
            Event first=batch.get(0).event();

            if(batch.stream().anyMatch(
                a->!first.equals(a.event()))) {
                throw new IllegalArgumentException(
                    "SAME_ID_PAYLOAD_CONFLICT:"
                    +entry.getKey());
            }
            Instant earliest=batch.stream()
                .map(Delivery::receivedAt)
                .min(Comparator.naturalOrder())
                .orElseThrow();

            result.add(new Canonical(
                first,earliest,batch.size()));
        }

        result.sort(Comparator.comparing(
            c->c.event().id()));
        return List.copyOf(result);
    }

    public static Context fixtureContext(Clock clock) {
        Map<String,Long> ledger=new HashMap<>();
        for(Canonical c:canonicalize(
                fixtureDeliveries())) {
            Event e=c.event();
            if("VND".equals(e.currency())) {
                ledger.put(e.id(),
                    e.id().equals("E004")?30000L
                    :e.id().equals("E007")?480000L
                    :e.amountMinor());
            }
        }

        return new Context(
            "dq-W0-profile-v1","orders-W0-v1",
            time("10:00:00"),time("10:12:00"),
            time("10:20:00"),clock.instant(),
            new Manifest(
                "manifest-W0-v1",
                Map.of("P0",7,"P1",7),
                true,true),
            "ledger-R1-verified",ledger);
    }

    public static void validate(
        Context ctx,List<Canonical> events
    ) {
        Set<String> ids=new HashSet<>();
        for(Canonical c:events) {
            Event e=c.event();
            if(!ids.add(e.id()))
                throw new IllegalArgumentException(
                    "DUPLICATE_CANONICAL_ID");
            if(!"T1".equals(e.tenant())
                ||!"ORDER_API".equals(e.source())
                ||!"SALE_CONFIRMED".equals(e.kind()))
                throw new IllegalArgumentException(
                    "SCOPE_MISMATCH");
            if(c.firstReceipt().isAfter(ctx.asOf()))
                throw new IllegalArgumentException(
                    "RECEIPT_AFTER_ASOF");
        }
    }

    static Check check(
        Event e,Rule rule,Outcome o,String reason
    ) {
        return new Check(
            e.id(),rule,o,reason,Measurement.FINAL);
    }

    public static List<Check> evaluate(
        Context ctx,List<Canonical> events
    ) {
        validate(ctx,events);
        Map<BusinessKey,Long> groupSizes=
            new HashMap<>();

        for(Canonical c:events) {
            Event e=c.event();
            String order=normalize(e.orderId());
            if(order!=null) {
                groupSizes.merge(
                    new BusinessKey(
                        e.tenant(),e.source(),
                        order,e.kind()),
                    1L,Long::sum);
            }
        }

        List<Check> out=new ArrayList<>();

        for(Canonical c:events) {
            Event e=c.event();

            // 1. Completeness.
            boolean customer=normalize(
                e.customerId())!=null;
            out.add(check(
                e,Rule.CUSTOMER_REQUIRED,
                customer?Outcome.PASS:Outcome.FAIL,
                customer?null:"MISSING_CUSTOMER"));

            // 2. Numeric positivity, regardless of unit.
            boolean positive=e.amountMinor()!=null
                &&e.amountMinor()>0;
            out.add(check(
                e,Rule.AMOUNT_POSITIVE,
                positive?Outcome.PASS:Outcome.FAIL,
                positive?null:"NON_POSITIVE_AMOUNT"));

            // 3. Typed business domain.
            boolean status="CAPTURED".equals(e.status())
                ||"REFUNDED".equals(e.status());
            out.add(check(
                e,Rule.STATUS_DOMAIN,
                status?Outcome.PASS:Outcome.FAIL,
                status?null:"INVALID_STATUS"));

            // 4. Currency contract.
            boolean vnd="VND".equals(e.currency());
            out.add(check(
                e,Rule.CURRENCY_EXPECTED,
                vnd?Outcome.PASS:Outcome.FAIL,
                vnd?null:"UNEXPECTED_CURRENCY"));

            // 5. Uniqueness at business grain.
            String order=normalize(e.orderId());
            BusinessKey key=new BusinessKey(
                e.tenant(),e.source(),order,e.kind());
            boolean unique=order!=null
                &&groupSizes.getOrDefault(key,0L)==1;
            out.add(check(
                e,Rule.BUSINESS_UNIQUE,
                unique?Outcome.PASS:Outcome.FAIL,
                unique?null:"DUPLICATE_OR_MISSING_BUSINESS_KEY"));

            // 6. Accuracy against verified VND ledger.
            if(!vnd) {
                out.add(check(
                    e,Rule.LEDGER_ACCURACY,
                    Outcome.UNKNOWN,
                    "UNIT_INCOMPATIBLE_FOR_LEDGER"));
            } else {
                Long expected=ctx.verifiedLedgerVnd()
                    .get(e.id());
                if(expected==null||e.amountMinor()==null) {
                    out.add(check(
                        e,Rule.LEDGER_ACCURACY,
                        Outcome.UNKNOWN,
                        "MISSING_COMPARABLE_LEDGER_VALUE"));
                } else {
                    boolean same=expected.equals(
                        e.amountMinor());
                    out.add(check(
                        e,Rule.LEDGER_ACCURACY,
                        same?Outcome.PASS:Outcome.FAIL,
                        same?null:"LEDGER_AMOUNT_MISMATCH"));
                }
            }

            // 7. Source cutoff inclusive.
            boolean timely=!c.firstReceipt().isAfter(
                ctx.cutoff());
            out.add(check(
                e,Rule.RECEIPT_CUTOFF,
                timely?Outcome.PASS:Outcome.FAIL,
                timely?null:"LATE_SOURCE_RECEIPT"));

            // 8. Event-time half-open business window.
            boolean inWindow=e.eventAt()!=null
                &&!e.eventAt().isBefore(
                    ctx.windowStart())
                &&e.eventAt().isBefore(ctx.windowEnd());
            out.add(check(
                e,Rule.EVENT_WINDOW,
                inWindow?Outcome.PASS:Outcome.FAIL,
                inWindow?null:"OUTSIDE_EVENT_WINDOW"));
        }

        return List.copyOf(out);
    }

    public static SourceMetric sourceMetric(
        Context ctx,List<Canonical> events
    ) {
        validate(ctx,events);
        Map<String,Long> observed=new HashMap<>();
        Map<String,Long> onTime=new HashMap<>();
        for(Canonical c:events) {
            observed.merge(
                c.event().partition(),1L,Long::sum);
            if(!c.firstReceipt().isAfter(ctx.cutoff())) {
                onTime.merge(
                    c.event().partition(),1L,Long::sum);
            }
        }

        long expected=ctx.manifest().expected();
        long arrived=events.size();
        long timely=onTime.values().stream()
            .mapToLong(Long::longValue).sum();

        if(!ctx.manifest().closed()
            ||!ctx.manifest().verified()) {
            return new SourceMetric(
                expected,arrived,timely,
                observed,onTime,
                Measurement.UNTRUSTED,Outcome.UNKNOWN);
        }

        boolean unexpected=observed.keySet().stream()
            .anyMatch(p->!ctx.manifest()
                .expectedByPart().containsKey(p));
        boolean exactAsOf=ctx.manifest()
            .expectedByPart().entrySet()
            .stream().allMatch(e->
                observed.getOrDefault(
                    e.getKey(),0L)==e.getValue());
        boolean exactOnTime=ctx.manifest()
            .expectedByPart().entrySet()
            .stream().allMatch(e->
                onTime.getOrDefault(
                    e.getKey(),0L)==e.getValue());

        boolean complete=!unexpected&&exactAsOf
            &&exactOnTime&&expected>0
            &&arrived==expected&&timely==expected;

        return new SourceMetric(
            expected,arrived,timely,observed,onTime,
            Measurement.FINAL,
            complete?Outcome.PASS:Outcome.FAIL);
    }

    public static Map<Rule,Map<Outcome,Long>> rollup(
        List<Check> checks
    ) {
        Map<Rule,Map<Outcome,Long>> out=
            new EnumMap<>(Rule.class);

        for(Rule rule:Rule.values()) {
            Map<Outcome,Long> counts=
                new EnumMap<>(Outcome.class);
            for(Outcome o:Outcome.values())
                counts.put(o,0L);
            for(Check c:checks)
                if(c.rule()==rule)
                    counts.put(c.outcome(),
                        counts.get(c.outcome())+1);
            out.put(rule,Map.copyOf(counts));
        }
        return Map.copyOf(out);
    }

    public static List<Decision> decide(
        List<Canonical> events,List<Check> checks
    ) {
        Map<String,List<Check>> perEvent=
            checks.stream().collect(
                Collectors.groupingBy(Check::eventId));
        List<Decision> decisions=new ArrayList<>();

        for(Canonical c:events) {
            List<Check> group=perEvent
                .getOrDefault(c.event().id(),List.of());
            long distinctRules=group.stream()
                .map(Check::rule).distinct().count();

            if(group.size()!=Rule.values().length
                ||distinctRules!=Rule.values().length) {
                decisions.add(new Decision(
                    c.event().id(),Disposition.PENDING,
                    List.of("INCOMPLETE_RULE_COVERAGE")));
                continue;
            }

            boolean failed=false,unknown=false;
            List<String> reasons=new ArrayList<>();

            for(Check check:group) {
                if(check.outcome()==Outcome.FAIL) {
                    failed=true;
                    reasons.add(check.reason());
                } else if(check.outcome()==Outcome.UNKNOWN
                    ||check.outcome()==Outcome.ERROR
                    ||check.measurement()
                        !=Measurement.FINAL) {
                    unknown=true;
                    reasons.add(check.reason()!=null
                        ?check.reason()
                        :"UNTRUSTED_MEASUREMENT");
                }
            }

            decisions.add(new Decision(
                c.event().id(),
                failed?Disposition.QUARANTINED
                  :unknown?Disposition.PENDING
                    :Disposition.ACCEPTED,
                reasons));
        }
        return List.copyOf(decisions);
    }

    public static List<Fact> acceptedFacts(
        Context ctx,List<Canonical> events,
        List<Decision> decisions
    ) {
        Set<String> accepted=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.ACCEPTED)
            .map(Decision::eventId)
            .collect(Collectors.toSet());
        Set<BusinessKey> used=new HashSet<>();
        List<Fact> facts=new ArrayList<>();

        for(Canonical c:events) {
            Event e=c.event();
            if(!accepted.contains(e.id())) continue;
            BusinessKey key=new BusinessKey(
                e.tenant(),e.source(),
                normalize(e.orderId()),e.kind());
            if(!used.add(key)||e.amountMinor()==null
                ||e.amountMinor()<=0
                ||!"VND".equals(e.currency())) {
                throw new IllegalStateException(
                    "INVALID_ACCEPTED_FACT");
            }
            facts.add(new Fact(
                ctx.snapshotId(),e.id(),
                normalize(e.orderId()),e.eventAt(),
                e.amountMinor(),e.currency()));
        }
        return List.copyOf(facts);
    }

    public static Parity parity(
        Context ctx,List<Canonical> events,
        List<Decision> decisions,List<Fact> facts
    ) {
        Map<String,Event> byId=events.stream()
            .map(Canonical::event).collect(
                Collectors.toMap(Event::id,e->e));
        Set<String> accepted=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.ACCEPTED)
            .map(Decision::eventId)
            .collect(Collectors.toSet());

        Map<String,Fact> actual=new TreeMap<>();
        List<String> differences=new ArrayList<>();
        for(Fact f:facts) {
            if(actual.putIfAbsent(f.eventId(),f)!=null)
                differences.add(
                    "DUPLICATE_FACT:"+f.eventId());
        }
        for(String id:accepted) {
            Event e=byId.get(id);
            Fact f=actual.get(id);
            if(e==null||f==null) {
                differences.add("MISSING_FACT:"+id);
            } else if(!ctx.snapshotId().equals(
                f.snapshotId())
                ||!Objects.equals(
                    normalize(e.orderId()),f.orderId())
                ||!Objects.equals(
                    e.eventAt(),f.eventAt())
                ||!Objects.equals(
                    e.amountMinor(),f.amountMinor())
                ||!Objects.equals(
                    e.currency(),f.currency())) {
                differences.add("FACT_MISMATCH:"+id);
            }
        }
        for(Fact f:facts)
            if(!accepted.contains(f.eventId()))
                differences.add(
                    "UNAPPROVED_FACT:"+f.eventId());

        long sum=0;
        for(Fact f:facts)
            sum=Math.addExact(sum,f.amountMinor());
        return new Parity(
            differences.isEmpty(),sum,differences);
    }

    public static List<Issue> issueRegister() {
        List<Issue> issues=List.of(
            new Issue(
                "DQ-001","SOURCE_INCOMPLETE",
                "SOURCE_OPS",5,5,5,3,Set.of(),
                "2 missing expected IDs; values unknown"),
            new Issue(
                "DQ-002","DUPLICATE_O007",
                "ORDER_OWNER",5,4,5,1,
                Set.of("E007","E012"),
                "507000 VND gross involved; not loss"),
            new Issue(
                "DQ-003","LEDGER_MISMATCH",
                "FINANCE",5,4,5,0,
                Set.of("E004","E007"),
                "50000 VND absolute delta; not loss"),
            new Issue(
                "DQ-004","CURRENCY_CONTRACT",
                "PRODUCER",4,3,4,3,
                Set.of("E006"),
                "7500 USD; cannot sum with VND"),
            new Issue(
                "DQ-005","LATE_RECEIPT",
                "INGESTION_SRE",4,3,4,0,
                Set.of("E011"),
                "300000 VND delayed; part of source missed cutoff"),
            new Issue(
                "DQ-006","ZERO_AMOUNT",
                "PRODUCER",4,2,4,0,
                Set.of("E004"),
                "Overlaps DQ-003; ledger says 30000 VND"),
            new Issue(
                "DQ-007","MISSING_CUSTOMER",
                "CUSTOMER_OWNER",3,2,3,0,
                Set.of("E003"),
                "15000 VND raw event pending join"),
            new Issue(
                "DQ-008","INVALID_STATUS",
                "CONTRACT_OWNER",3,2,3,0,
                Set.of("E005"),
                "9000 VND raw event quarantined")
        );
        return issues.stream()
            .sorted(Comparator
                .comparingInt(Issue::score).reversed()
                .thenComparing(Issue::id))
            .toList();
    }

    public static void main(String[] args) {
        Clock clock=Clock.fixed(
            time("10:30:00"),ZoneOffset.UTC);
        Context ctx=fixtureContext(clock);
        List<Delivery> attempts=fixtureDeliveries();
        List<Canonical> events=canonicalize(attempts);

        verify(attempts.size()==13,"13 attempts");
        verify(events.size()==12,"12 canonical IDs");
        verify(events.stream()
            .mapToInt(Canonical::attempts).sum()==13,
            "preserve retry attempts");
        verify(events.stream().filter(
            c->c.attempts()==2).count()==1,
            "one identical retry");

        SourceMetric source=sourceMetric(ctx,events);
        verify(source.expected()==14
            &&source.observed()==12
            &&source.byCutoff()==11,
            "source completeness 14/12/11");
        verify(source.observedByPart()
            .getOrDefault("P0",0L)==7
            &&source.observedByPart()
                .getOrDefault("P1",0L)==5,
            "P0/P1 as-of 7/5");
        verify(source.ontimeByPart()
            .getOrDefault("P1",0L)==4,
            "P1 ontime4");

        List<Check> checks=evaluate(ctx,events);
        verify(checks.size()==96,"12x8 checks");
        long pass=checks.stream().filter(
            c->c.outcome()==Outcome.PASS).count();
        long fail=checks.stream().filter(
            c->c.outcome()==Outcome.FAIL).count();
        long unknown=checks.stream().filter(
            c->c.outcome()==Outcome.UNKNOWN).count();

        verify(pass==86&&fail==9&&unknown==1,
            "86 PASS 9 FAIL 1 UNKNOWN");

        Set<String> errorIds=checks.stream()
            .filter(c->c.outcome()==Outcome.FAIL)
            .map(Check::eventId)
            .collect(Collectors.toSet());
        verify(errorIds.equals(Set.of(
            "E003","E004","E005","E006",
            "E007","E011","E012")),
            "7 unique failed source IDs");

        List<Decision> decisions=decide(events,checks);
        verify(decisions.stream().filter(
            d->d.disposition()==Disposition.ACCEPTED)
            .count()==5,"5 accepted");
        verify(decisions.stream().filter(
            d->d.disposition()==Disposition.QUARANTINED)
            .count()==7,"7 quarantined");

        List<Fact> facts=acceptedFacts(
            ctx,events,decisions);
        Parity parity=parity(ctx,events,decisions,facts);
        verify(parity.exact()
            &&facts.size()==5
            &&parity.totalMinor()==157000L,
            "5 facts 157000 VND parity");

        List<Issue> ranked=issueRegister();
        int[] expectedScores={
            58,53,52,44,41,38,30,30
        };
        for(int i=0;i<expectedScores.length;i++)
            verify(ranked.get(i).score()==expectedScores[i],
                "issue priority "+i);

        System.out.println(
            "attempts="+attempts.size()
            +" canonical="+events.size()
            +" expected="+source.expected()
            +" ontime="+source.byCutoff());
        System.out.println(
            "checks="+checks.size()
            +" pass="+pass+" fail="+fail
            +" unknown="+unknown);
        System.out.println(
            "acceptedFacts="+facts.size()
            +" totalVND="+parity.totalMinor()
            +" parity="+parity.exact());
        for(Issue issue:ranked)
            System.out.println(
                issue.id()+" "+issue.priority()
                +" score="+issue.score()
                +" owner="+issue.owner()
                +" evidence="+issue.impactEvidence());
        System.out.println(
            "Finance full-source: BLOCK "
            +"(source incomplete, critical failures)");
    }
}
```

### 25.1. Kết quả kỳ vọng của Java demo

```text
attempts=13 canonical=12 expected=14 ontime=11
checks=96 pass=86 fail=9 unknown=1
acceptedFacts=5 totalVND=157000 parity=true

DQ-001 P0 score=58 ...
DQ-002 P0 score=53 ...
DQ-003 P0 score=52 ...
DQ-004 P1 score=44 ...
DQ-005 P1 score=41 ...
DQ-006 P1 score=38 ...
DQ-007 P2 score=30 ...
DQ-008 P2 score=30 ...

Finance full-source: BLOCK
```

Trong demo, `main` dùng `verify` để ném `AssertionError` khi fixture lệch. Đây là **self-check** nhỏ nhằm làm bài dễ chạy; test suite chuyên nghiệp nên dùng JUnit với oracle độc lập, negative cases và integration scenarios.

### 25.2. Những giới hạn không được che

- Java in-memory không chứng minh database constraints/concurrency hay queue exactly-once.
- `Event.equals` so toàn bộ business fields của demo, nhưng production payload digest phải có canonical serialization/version/PII policy.
- Rule `LEDGER_ACCURACY` tin `ledger-R1` do fixture đã pinned; không kiểm authority signature/reference effective-time.
- Context dùng tenant/source hardcoded trong demo; production cần đa tenant/currency, kiểm source identity grain.
- `acceptedFacts` là candidate projection, **không publish** và không cấp Finance READY.
- Issue `severity/scope/urgency/uncertainty` do **giả định policy**, không phải thuật toán khách quan đo từ logs.
- Không tự quy đổi E006 USD sang VND hoặc tính monetary impact cho hai IDs nguồn chưa nhận.
- Đối với production, cần measurement per-run as-of/provenance, rule registry, audit, retry receipts, correction revisions và ACL.

## 26. JUnit 5: biến oracle thành regression tests

Trong một project Java 17 có `org.junit.jupiter:junit-jupiter`, có thể tạo `IntegratedDataProfileDemoTest.java`. Những expected constants được xác định từ **fixture và business contract**, không tính bằng cách gọi lại một method production để làm oracle.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.ZoneOffset;
import java.util.*;
import java.util.stream.Collectors;

import org.junit.jupiter.api.*;
import org.junit.jupiter.params.*;
import org.junit.jupiter.params.provider.*;

class IntegratedDataProfileDemoTest {
    IntegratedDataProfileDemo.Context ctx;
    List<IntegratedDataProfileDemo.Canonical> events;

    @BeforeEach
    void init() {
        ctx=IntegratedDataProfileDemo.fixtureContext(
            Clock.fixed(
                IntegratedDataProfileDemo.time(
                    "10:30:00"),
                ZoneOffset.UTC));
        events=IntegratedDataProfileDemo.canonicalize(
            IntegratedDataProfileDemo.fixtureDeliveries());
    }

    @Test
    void sourceInventoryAndCutoffAreDistinct() {
        var source=IntegratedDataProfileDemo.sourceMetric(
            ctx,events);
        assertAll(
            ()->assertEquals(14,source.expected()),
            ()->assertEquals(12,source.observed()),
            ()->assertEquals(11,source.byCutoff()),
            ()->assertEquals(
                IntegratedDataProfileDemo.Outcome.FAIL,
                source.outcome())
        );
    }

    @Test
    void oneTransportRetryDoesNotIncreaseCanonicalCount() {
        var attempts=IntegratedDataProfileDemo
            .fixtureDeliveries();
        assertEquals(13,attempts.size());
        assertEquals(12,events.size());
        assertEquals(1,events.stream()
            .filter(e->e.attempts()==2).count());
    }

    @Test
    void exactRuleRollupOracle() {
        var checks=IntegratedDataProfileDemo.evaluate(
            ctx,events);
        assertEquals(96,checks.size());
        assertEquals(96,checks.stream()
            .map(c->c.eventId()+":"+c.rule())
            .distinct().count());

        assertAll(
            ()->assertEquals(86,checks.stream()
                .filter(c->c.outcome()
                    ==IntegratedDataProfileDemo.Outcome.PASS)
                .count()),
            ()->assertEquals(9,checks.stream()
                .filter(c->c.outcome()
                    ==IntegratedDataProfileDemo.Outcome.FAIL)
                .count()),
            ()->assertEquals(1,checks.stream()
                .filter(c->c.outcome()
                    ==IntegratedDataProfileDemo.Outcome.UNKNOWN)
                .count())
        );
    }

    @Test
    void exactAffectedEventIdsNotFailureOccurrences() {
        var errors=IntegratedDataProfileDemo.evaluate(
            ctx,events).stream()
            .filter(c->c.outcome()
                ==IntegratedDataProfileDemo.Outcome.FAIL)
            .map(IntegratedDataProfileDemo.Check::eventId)
            .collect(Collectors.toSet());

        assertEquals(Set.of(
            "E003","E004","E005","E006",
            "E007","E011","E012"),errors);
    }

    @Test
    void ledgerUnknownIsNotPassForWrongCurrency() {
        var accuracy=IntegratedDataProfileDemo.evaluate(
            ctx,events).stream()
            .filter(c->c.eventId().equals("E006")
                &&c.rule()
                    ==IntegratedDataProfileDemo.Rule.LEDGER_ACCURACY)
            .findFirst().orElseThrow();

        assertEquals(
            IntegratedDataProfileDemo.Outcome.UNKNOWN,
            accuracy.outcome());
        assertEquals(
            "UNIT_INCOMPATIBLE_FOR_LEDGER",
            accuracy.reason());
    }

    @Test
    void duplicateOrderFailsBothDistinctEventIds() {
        var unique=IntegratedDataProfileDemo.evaluate(
            ctx,events).stream()
            .filter(c->c.rule()
                ==IntegratedDataProfileDemo.Rule.BUSINESS_UNIQUE
                &&c.outcome()
                    ==IntegratedDataProfileDemo.Outcome.FAIL)
            .map(IntegratedDataProfileDemo.Check::eventId)
            .collect(Collectors.toSet());
        assertEquals(Set.of("E007","E012"),unique);
    }

    @Test
    void exactAcceptedFactsAndImpactOrdering() {
        var checks=IntegratedDataProfileDemo.evaluate(
            ctx,events);
        var decisions=IntegratedDataProfileDemo.decide(
            events,checks);
        var facts=IntegratedDataProfileDemo.acceptedFacts(
            ctx,events,decisions);
        var parity=IntegratedDataProfileDemo.parity(
            ctx,events,decisions,facts);

        assertAll(
            ()->assertEquals(5,facts.size()),
            ()->assertEquals(Set.of(
                "E001","E002","E008","E009","E010"),
                facts.stream()
                    .map(IntegratedDataProfileDemo.Fact::eventId)
                    .collect(Collectors.toSet())),
            ()->assertTrue(parity.exact()),
            ()->assertEquals(157000L,parity.totalMinor()),
            ()->assertEquals(List.of(
                58,53,52,44,41,38,30,30),
                IntegratedDataProfileDemo.issueRegister()
                    .stream()
                    .map(IntegratedDataProfileDemo.Issue::score)
                    .toList())
        );
    }

    @Test
    void conflictingSameIdPayloadMustNotPickWinner() {
        var attempts=new ArrayList<>(
            IntegratedDataProfileDemo.fixtureDeliveries());
        var first=attempts.get(0);
        var e=first.event();
        var altered=new IntegratedDataProfileDemo.Event(
            e.id(),e.tenant(),e.source(),
            e.partition(),e.orderId(),e.kind(),
            e.customerId(),e.status(),e.currency(),
            999999L,e.eventAt());

        attempts.add(new IntegratedDataProfileDemo.Delivery(
            "D001_ALT",altered,
            IntegratedDataProfileDemo.time("10:19:30")));

        assertThrows(
            IllegalArgumentException.class,
            ()->IntegratedDataProfileDemo.canonicalize(
                attempts));
    }
}
```

### 26.1. Nên thêm những test boundary nào?

- E012 nhận đúng cutoff10:20:00Z → PASS; cutoff+1ns → FAIL.
- EventAt đúng windowEnd10:12:00Z → FAIL, đúng start10:00Z → PASS.
- Manifest unverified → UNKNOWN, không PASS dù counts khớp.
- Reference bị timeout hoặc missing → UNKNOWN/ERROR, không biến thành accuracy PASS.
- Dup rule result hoặc thiếu một trong 8 rules/event → PENDING.
- Same-ID/same-payload retry → one logical event; same-ID/different-payload → conflict.
- Unknown E006 phải giữ ngoài known-applicable ledger denominator.
- Thay amount/time/currency trong accepted fact → exact parity FAIL.
- Thay trọng số scoring policy phải tạo version mới và regression expected order.
- Source returned0 rows nhưng manifest expected14 → missing14, không `0/0=100%`.
- Replay sau source correction phải có new revision, không ghi đè evidence cũ.

## 27. Pseudocode kiểm sự cố trước khi xác lập mức ưu tiên

Một executor thực tế có thể gồm nhiều tầng:

```text
1. ingest raw attempts
2. validate source identity/digest conflicts
3. canonicalize idempotently
4. verify manifest and expected schedule
5. capture immutable as-of/reference/rule context
6. run profile statistics on canonical snapshot
7. evaluate all required checks
8. assert exact event × rule coverage
9. compute per-rule numerator/denominator/outcomes
10. reconcile ledger/reference and source counts
11. decide row disposition
12. project accepted candidate facts
13. compare exact accepted-to-fact parity
14. generate issue occurrences
15. group by stable issue fingerprint
16. attach impact evidence and unknown exposure
17. apply versioned priority policy + hard gate
18. route owner/on-call and containment
19. publish dashboards/alerts with provenance
20. verify remediation before closing issues
```

### 27.1. Không cho bước 14 tự suy lỗi nguồn thiếu theo ID

Source manifest chỉ cho biết expected P1=7, observed P1=5. Sự cố `SOURCE_INCOMPLETE` cần giữ **missingByCount=2**; nếu source manifest không cung cấp expected IDs, **không bịa hai row-level errors**. Đây là khác biệt quan trọng giữa **source-level issue** và **event-level issue**.

## 28. Đánh giá mức độ ảnh hưởng theo người sử dụng

Một lỗi có thể nghiêm trọng với Finance nhưng ít ảnh hưởng đến báo cáo khám phá:

| Consumer | Mục đích | Tiêu chí chính |
|---|---|---|
| **Finance settlement** | Quyết toán đầy đủ, không trùng tiền | Expected source complete/on-time, critical accuracy/uniqueness0, exact parity |
| **Operations alerting** | Theo dõi số đơn và lag | Source freshness, status, monitoring completeness |
| **Customer 360** | Liên kết order–customer | Customer completeness, referential integrity, identity |
| **Exploratory analytics** | Thử phân bố tổng quát | Có thể dùng subset có nhãn giới hạn nếu được duyệt |
| **Compliance/audit** | Truy xuất đúng lịch sử | Provenance, immutable results, versioning/retention |

Cùng sự kiện E003 thiếu customer có thể BLOCK Customer 360 và Finance theo contract, nhưng một báo cáo inventory không dùng customer dimension có thể được phép limited-use **nếu có approval**. Không sửa E003 từ FAIL thành PASS để tạo view đó.

### 28.1. Quyết định fixture

Với Finance full-source, **READY=BLOCK** vì:

1. Expected14 nhưng nhận mới12, đúng cutoff11.
2. Các hard violations chưa xử lý: ledger discrepancies và duplicate business key.
3. Có data contract mismatch currency và các quarantine rows.
4. Accepted-only fact parity PASS **không** chứng minh full-source ledger reconciliation.

**Không lấy “5 accepted facts đúng” làm bằng chứng toàn bộ 14 expected events đã sẵn sàng.**

## 29. Evidence confidence và giả thuyết nguyên nhân

Một issue cần phân biệt:

```text
CONFIRMED_MEASUREMENT:
  source manifest verified
  event+rule output FINAL
  reference ledger-R1 verified

CONFIRMED_VIOLATION:
  e.g. E004 amount=0 vs >0,
       E007 vs E012 business key conflict

ROOT_CAUSE_HYPOTHESIS:
  e.g. source mapping bug,
       duplicate submit,
       queue backlog

VERIFIED_ROOT_CAUSE:
  only after traces, replay,
  producer acknowledgement and evidence
```

Phát hiện E004=0 không tự chứng minh producer đã làm tròn sai. E011 late không tự chứng minh mạng bị chậm; cần inspect source publish time, queue lag, consumer offsets, backpressure và availability với clock uncertainty. Confidence thấp thường tăng nhu cầu điều tra nhưng **không phải lý do cho việc tự gán amount=0 và coi rủi ro bằng 0**.

## 30. Sampling vs full scan trong profiling

Trên fixture 12 events, kiểm toàn bộ là đơn giản. Trên nguồn hàng tỷ rows:

- **Hard constraints** như uniqueness, source completeness, referential integrity, accepted-fact parity nên có cơ chế full-scope hoặc kiểm phủ được chứng minh.
- Sampling có ích cho **profile distribution, exploratory anomalies, manual accuracy verification**, nhưng phải có sampling method/seed/strata/confidence và ghi rõ **estimated**, không trình bày như số chính xác toàn bảng.
- Đối với rare but high-impact events, random sample có thể bỏ lỡ; dùng **risk-based stratification** và full-scope policy cho các phân đoạn critical.
- Approximate distinct sketches (HLL) có sai số; không dùng để quyết định **hard unique business-key violation** mà thiếu exact verification.
- Partition pruning giúp tối ưu, nhưng không được bỏ **expected partitions** khi chúng không có observed rows.
- Cần kiểm source snapshot consistency, tránh count thay đổi trong lúc scan.

### 30.1. Hai báo cáo cần phân biệt

```text
Observed sample finding:
  "estimated null rate 1.2% ±..."
  confidence depends on method

Full snapshot DQ result:
  "1 of 12 observed canonical events missing customer"
  verified within fixed snapshot
```

Không so sample estimate với full-scan exact counts như cùng metric mà không ghi phương pháp.

## 31. Profiling theo nhóm để phát hiện thiếu có hệ thống

Tỷ lệ tổng có thể che lỗi tập trung theo source/partition:

- P0 observed7/expected7, nhưng có **customer/amount/status/currency/accuracy/uniqueness failures**.
- P1 observed5/expected7, có **late event và business duplicate**, cùng missing source2.
- Source incomplete chỉ ở P1; nếu dashboard chỉ nhìn P0 sẽ báo sai “complete 100%”.
- Record E007 thuộc P0 và E012 thuộc P1 nhưng cùng business key: chỉ kiểm uniqueness **trong từng partition** sẽ bỏ lọt cross-partition duplicates.

Điều này cho thấy **phân vùng kiểm source completeness** và **phân vùng kiểm business uniqueness** không nhất thiết giống nhau. Contract key có thể vượt partition boundary.

### 31.1. Simpson's paradox và mix

Nếu P0 có nhiều high-quality events còn P1 có nhiều low-quality events, tổng tỷ lệ có thể đổi chỉ do tỷ trọng partition. Cần báo per-partition numerator/denominator và lựa chọn weighting rõ; không lấy trung bình hai tỷ lệ partitions khi mục tiêu là event-weighted rate.

## 32. Data quality score không thay issue priority

Có thể chuẩn hóa điểm sáu dimensions để theo dõi xu hướng, nhưng quyết định phục vụ consumer cần:

- **Hard gates:** source completeness, critical accuracy, uniqueness, legal/financial integrity.
- **Soft signals:** distribution skew, moderate null rate, anomaly candidates.
- **Evidence/coverage:** số rules đã chạy, reference availability, source manifest verified.
- **Business exposure:** severity, scope, urgency, unknowable missing cases.

Một tổng score80/100 có thể cao dù một duplicate settlement critical tồn tại. Ngược lại, nhiều WARN hình thức có thể làm score giảm nhưng data product vẫn phù hợp cho use case đã phê duyệt. **Score là tín hiệu, không phải waiver cho hard FAIL.**

## 33. Xử lý dữ liệu lỗi và reprocessing có kiểm soát

Các bước thực dụng:

1. Lưu **raw delivery evidence** và identity conflicts.
2. Quarantine những canonical events có hard FAIL; giữ all reasons.
3. Gắn issue IDs/fingerprints và owner; không tự sửa dữ liệu chưa có authority.
4. Với source missing2, yêu cầu producer/manifest inventory; khi nhận bổ sung, phân biệt historical cutoff failure và eventual completeness.
5. Với duplicate O007, source owner xác định original/correction/duplicate submit. Chỉ publish winner theo approved policy, giữ bản bị loại có lineage.
6. Với accuracy E004/E007, xác nhận reference ledger version và time; nếu source phải sửa, tạo **new source revision**.
7. Với currency E006, xác nhận là USD hợp lệ theo new contract hay mapping sai; **không đo accuracy bằng so unit khác**.
8. Chạy lại đúng rules trên corrected snapshot, không ghi đè old outcomes.
9. Rebuild accepted facts có idempotency và exact key/value/time parity.
10. Consumer owner ký quyết định release/limited-use, audit exemptions.
11. Theo dõi 7/12 quarantined giảm theo revision, không đánh tráo denominator.
12. Đóng issue chỉ sau **verification queries + evidence + owner approval**.

**Quarantine không phải tự động giải quyết source missing**; và **reprocess một event không sửa source timeliness breach lịch sử**.

## 34. Giám sát pipeline và monitor-of-monitor

Hệ thống vận hành cần đo **khả năng đo**:

```text
expected source partitions     P0,P1
expected source events         14
observed canonical events      12
expected rule checks           12*8 = 96
observed rule checks           96
rule evaluation coverage       100% of observed
source as-of completeness      12/14
source cutoff completeness     11/14
reference coverage (VND)      11/11 verified
accuracy measurement UNKNOWN   1 (E006 unit)
quarantine unique events       7
accepted unique facts          5
accepted fact parity           PASS
Finance full-source gate       BLOCK
```

Nếu monitoring collector dừng gửi kết quả, `alert_count=0` hoặc `fail_count=0` **không chứng minh dữ liệu tốt**. Phải sinh `MISSING_MEASUREMENT`/incident, kiểm expected evaluation schedule, rule catalog, event population, heartbeat và reference availability.

## 35. Viết ticket/runbook cho tám issue

Ví dụ với DQ-003:

```yaml
issue_id: DQ-003
fingerprint: T1/ORDER_API/W0/LEDGER_MISMATCH/ledger-R1
source_snapshot_id: orders-W0-v1
reference_snapshot_id: ledger-R1-verified
rule_id: LEDGER_ACCURACY
rule_version: dq-profile-v1
measurement: FINAL
affected_event_ids: [E004, E007]
affected_unique_events: 2
metric:
  mismatch_count: 2
  known_applicable_count: 11
  unknown_count: 1
financial_evidence:
  amount_type: CONFIRMED_ABSOLUTE_REFERENCE_DELTA
  currency: VND
  value_minor: 50000
  net_signed_delta_minor: -10000
  disclaimer: not_confirmed_loss
impact:
  severity: 5
  scope: 4
  urgency: 5
  uncertainty: 0
  policy_version: triage-illustrative-v1
  score: 52
  priority: P0
owner: FINANCE
status: OPEN
containment: quarantine_affected_fact_candidates
root_cause: NOT_VERIFIED
verification:
  - source_reference_per_key_equality
  - reprocess_corrected_revision
  - accepted_fact_exact_parity
  - consumer_policy_recheck
evidence_ref: restricted://demo/dq/ledger-R1
```

Đây là **mẫu giả định**, không phải ticket production thật. Tạo ticket cho DQ-001 cần lưu `missingByCount=2` và `unknownExpectedEventIds=true`, không điền bừa E013/E014.

## 36. Bảng kiểm chất lượng trước khi giao báo cáo

Một báo cáo profile/issue register **đủ tin cậy** cần đáp ứng:

- Grain và scope rõ, reference đúng time/currency.
- Source manifest expected tách khỏi observed và được verified.
- Delivery attempt/retry/canonical counts không trộn.
- Population và denominator được pin theo snapshot/as-of.
- Null, invalid, N/A, UNKNOWN, ERROR tách biệt.
- Required rule pair coverage được đối soát độc lập.
- Business-key duplicate group bao gồm cross-partition members.
- Accuracy dùng authoritative reference, chưa so được phải UNKNOWN.
- Amount distributions không trộn currencies, có min/p50/p90/max.
- Impact money nêu loại: raw gross, absolute delta, signed delta, confirmed loss hoặc unknown.
- Issue register có owners, SLAs, evidence refs, stable fingerprints.
- Priority score có policy version; hard gates có override.
- Không cộng chồng issues/impacted events/exposures.
- Quarantine vs accepted/pending theo policy và all reasons.
- Accepted-only fact parity exact keys/values.
- Consumer readiness được quyết định theo mục đích, không theo overall score.
- Fix có authorization, revision, replay/verification và audit.

## 37. Ma trận 80 ca kiểm thử đề xuất

Đây là **test design**, không khẳng định 80 automated tests đã chạy. Các mã T01–T80 giúp nhóm thực hành chuyển thành JUnit parameterized, SQL integration, consumer contract và runbook verification.

| ID | Tình huống | Oracle / kỳ vọng |
|---|---|---|
| T01 | Manifest expected P0=7,P1=7 | Total14 |
| T02 | Manifest unverified | UNKNOWN/UNTRUSTED |
| T03 | Manifest expected0 observed0 | Valid-empty policy/UNKNOWN |
| T04 | Expected P1 nhưng không có received | Missing7 count |
| T05 | Unexpected source partition | Scope violation |
| T06 | 13 raw delivery attempts | Attempts13 |
| T07 | E008 identical retry | One canonical E008 |
| T08 | E008 retry later transport time | First receipt unchanged |
| T09 | Same-ID conflicting payload | Reject/quarantine |
| T10 | Duplicate delivery attempt ID | Reject |
| T11 | 12 canonical unique source IDs | Canonical12 |
| T12 | Observed P0/P1=7/5 | As-of12 |
| T13 | By cutoff P0/P1=7/4 | On-time11 |
| T14 | Source as-of completeness | 12/14 |
| T15 | Source on-time completeness | 11/14 |
| T16 | Missing as-of IDs not enumerated | Count2 only |
| T17 | E011 late but eventually observed | Timeliness FAIL, as-of included |
| T18 | E012 exactly cutoff | On-time PASS |
| T19 | Cutoff +1ns | FAIL late |
| T20 | EventAt exactly window start | PASS |
| T21 | EventAt exactly endExclusive | FAIL |
| T22 | 12 events x 8 rules | 96 checks |
| T23 | 96 distinct event-rule pairs | No missing/duplicate |
| T24 | Total PASS | 86 |
| T25 | Total FAIL | 9 |
| T26 | Total UNKNOWN | 1 |
| T27 | Total N/A | 0 |
| T28 | Customer E003 NULL | FAIL |
| T29 | Customer blank after normalization | FAIL |
| T30 | Customer nonblank | PASS |
| T31 | E004 amount0 | FAIL positivity |
| T32 | Amount negative | FAIL positivity |
| T33 | Amount NULL | FAIL positivity |
| T34 | E005 status UNKNOWN_STATUS | FAIL domain |
| T35 | Status CAPTURED/REFUNDED | PASS |
| T36 | E006 currency USD | FAIL contract |
| T37 | E006 numeric amount positive | Positivity PASS |
| T38 | E006 accuracy with incompatible unit | UNKNOWN, not PASS |
| T39 | E004 source0 vs ledger30000 | Accuracy FAIL |
| T40 | E007 source500k vs ledger480k | Accuracy FAIL |
| T41 | Ledger matching source | Accuracy PASS |
| T42 | Ledger unavailable/timeout | UNKNOWN/ERROR |
| T43 | Accuracy PASS count | 9 |
| T44 | Accuracy FAIL count | 2 |
| T45 | Accuracy UNKNOWN count | 1 |
| T46 | E007/E012 same business O007 | Both uniqueness FAIL |
| T47 | Same order different tenant | Distinct business key |
| T48 | Same order different source | Distinct business key |
| T49 | Same order different eventKind | Scope-dependent distinct key |
| T50 | Uniqueness checked only within partitions | Cross-partition bug detected |
| T51 | 9 FAIL occurrences | 7 unique failed IDs |
| T52 | Quarantine exact IDs | E003,E004,E005,E006,E007,E011,E012 |
| T53 | Accepted exact IDs | E001,E002,E008,E009,E010 |
| T54 | Accepted facts count | 5 |
| T55 | Accepted amount VND | 157000 |
| T56 | Accepted fact key/time/amount parity | PASS |
| T57 | Fact amount +1 mutation | Parity FAIL |
| T58 | Missing accepted fact E001 | Parity FAIL |
| T59 | Unauthorized fact E007 | Parity FAIL |
| T60 | Raw VND sum | 988000 |
| T61 | VND events count | 11 |
| T62 | Mixed currency added to VND sum | Reject |
| T63 | VND median | 20000 |
| T64 | VND continuous p90 | 300000 |
| T65 | E007/E011 high amounts | Candidate anomalies, not auto FAIL |
| T66 | E004/E007 absolute ledger deltas | 50000 VND |
| T67 | E004/E007 signed net delta | -10000 VND |
| T68 | Duplicate group raw gross | 507000 VND at risk, not loss |
| T69 | Source missing two IDs | Monetary exposure UNKNOWN |
| T70 | Overlapping issues E004/E007 | No double counting |
| T71 | Impact score DQ-001 | 58/P0 |
| T72 | Impact score DQ-002 | 53/P0 |
| T73 | Impact score DQ-003 | 52/P0 |
| T74 | Impact score DQ-004 | 44/P1 |
| T75 | Impact score DQ-005 | 41/P1 |
| T76 | Impact scores DQ-006,7,8 | 38,30,30 |
| T77 | Missing mandatory rule result | PENDING not ACCEPTED |
| T78 | Monitor offline/no results | MISSING_MEASUREMENT |
| T79 | Finance accepted facts parity PASS but source FAIL | Finance BLOCK |
| T80 | Corrected event/replay with same old ID | New revision, audit retained |

## 38. Hai mươi bài tập có lời giải

### 38.1. Bài tập A — Phân biệt attempt và canonical

Có 13 attempts, trong đó E008 xuất hiện hai lần với payload identical.

**Đáp án A:** **12 canonical source events**, **1 extra delivery attempt**. Không đếm retry thành business event hoặc canonical duplicate. Nếu same-ID content khác, phải giữ evidence conflict và không tự chọn bản được nhận sau.

### 38.2. Bài tập B — Source completeness

Manifest P0=7,P1=7; observed P0=7,P1=5.

**Đáp án B:** Expected14, observed12, missing-asOf2 theo count. As-of completeness `12/14≈85,7143%`. Không giả định hai source event IDs còn thiếu.

### 38.3. Bài tập C — On-time completeness

Trong 12 observed, E011 đến sau cutoff; E012 nhận đúng cutoff.

**Đáp án C:** By-cutoff11, on-time source completeness `11/14≈78,5714%`. Missed cutoff3 (hai missing-asOf + một E011 late). Historical on-time của E011 vẫn FAIL khi nó đến muộn.

### 38.4. Bài tập D — Hồ sơ missing customer

E003 có customer NULL, 11 events còn lại nonblank.

**Đáp án D:** Requiredness PASS11/12≈91,6667%, FAIL1/12. Metric này khác source completeness 12/14; không gộp hai mẫu số.

### 38.5. Bài tập E — Currency không khớp

E006 amount7500, currency USD, source contract chỉ VND.

**Đáp án E:** Currency rule FAIL; positivity PASS vì 7500>0; ledger accuracy UNKNOWN vì unit không xác minh. Không cộng 7500 USD vào amount VND, không tự quy đổi.

### 38.6. Bài tập F — Accuracy được kiểm trên mẫu số nào?

Chín VND events ledger match, hai mismatch, một USD unknown.

**Đáp án F:** Accuracy checks: PASS9, FAIL2, UNKNOWN1. Known-comparable rate `9/(9+2)=9/11≈81,8182%`; PASS share trên toàn canonical `9/12=75%`. Công bố cả unknown/coverage, không báo “100% accuracy” sau khi loại mismatches.

### 38.7. Bài tập G — Business duplicate

E007 thuộc P0, E012 thuộc P1; cùng order O007.

**Đáp án G:** Cả hai `BUSINESS_UNIQUE=FAIL` trong scope tenant+source+event-kind. Chỉ group by partition sẽ bỏ qua cross-partition conflict.

### 38.8. Bài tập H — Tính outcome tổng

Có tám rules cho 12 events. Counts PASS86, FAIL9, UNKNOWN1, N/A0.

**Đáp án H:** Tổng **96**. Một engine chỉ emit95 checks hoặc emit duplicate pair phải bị đánh measurement/executor error, không tự ACCEPT event thiếu rule.

### 38.9. Bài tập I — Events lỗi duy nhất

E004 có hai FAIL, E007 hai FAIL; những events khác có một FAIL.

**Đáp án I:** **9 FAIL occurrences** nhưng **7 distinct event IDs có FAIL**: E003,E004,E005,E006,E007,E011,E012. Không suy 9/12 quarantine rate; thực tế **7/12≈58,3333%**.

### 38.10. Bài tập J — Accepted-only amount

E001,E002,E008,E009,E010 có amounts 12000,20000,25000,40000,60000 VND.

**Đáp án J:** Accepted facts5, total **157.000 VND**. Đây là subset accepted, không phải tổng được phép quyết toán toàn 14 source expected events.

### 38.11. Bài tập K — Raw amount VND

Có 11 currency VND events, một USD. Tổng VND raw amount theo fixture là bao nhiêu?

**Đáp án K:** **988.000 VND** trên 11 events, gồm zero E004 và high-value E007/E011. Không cộng 7.500 USD. Median VND20.000, continuous p90=300.000.

### 38.12. Bài tập L — Absolute và signed ledger deltas

E004 source0/ledger30000; E007 source500000/ledger480000.

**Đáp án L:** Absolute deltas 30000+20000=**50000 VND**, signed net -30000+20000=**-10000 VND**. Không gọi cả hai là confirmed loss; net có thể che sai lệch đối chiều.

### 38.13. Bài tập M — Duplicate gross at-risk

O007 có E007500000 VND và E0127000 VND.

**Đáp án M:** Raw gross involved **507.000 VND**, affected IDs2; đây không chứng minh double charge, overstatement hoặc loss. Cần root-cause/settlement verification.

### 38.14. Bài tập N — Xếp ưu tiên không dùng count-only

DQ-001 chỉ thiếu hai event IDs chưa biết amount, nhưng DQ-007 thiếu customer một event có amount15k.

**Đáp án N:** DQ-001 vẫn **P0/score58** do full-source settlement impact + scope/urgency/uncertainty. Không dùng monetary unknown=0 để đẩy thấp; score là policy minh họa, hard gate luôn được kiểm riêng.

### 38.15. Bài tập O — Tính điểm DQ-003

Severity5, scope4, urgency5, uncertainty0. Score?

**Đáp án O:** `6×5+3×4+2×5+0=52`, mức P0. Việc tính score phải lưu `scoringPolicyVersion` và evidence (hai verified ledger mismatches); không coi score52 là 52.000 VND.

### 38.16. Bài tập P — Cộng impacts có hợp lệ?

Một báo cáo cộng 831000 VND rejected gross + 507000 VND duplicate gross + 50000 VND ledger delta để ra exposure.

**Đáp án P:** **Không.** E007/E012/E004 xuất hiện trong nhiều phép đo và chúng mang loại nghĩa khác nhau. Phải deduplicate theo event/group/cause, phân biệt **raw held value, potential duplicate gross, verified discrepancy, unknown missing-source value**; không tạo tổng thiệt hại giả.

### 38.17. Bài tập Q — Profile distribution vs anomaly

E007=500000 VND, E011=300000 VND; median20k, p90=300k.

**Đáp án Q:** Hai events là **candidates** để phân tích theo tenant/category/seasonality, không FAIL chỉ vì high amount. E007 accuracy FAIL có bằng chứng ledger, E011 timeliness FAIL có bằng chứng cutoff. DQ issue cần lý do đúng, không suy “outlier = sai”.

### 38.18. Bài tập R — Missing expected IDs

Producer chỉ ký manifest P1 expected7, nhưng chỉ nhận5; không có expected event key list.

**Đáp án R:** Tạo source-level issue `missingByCount=2`, giữ monetary exposure UNKNOWN. Không tự dựng E013/E014 hoặc gán amount=0. Yêu cầu source owner cung cấp inventory/replay có authority.

### 38.19. Bài tập S — Source đã sửa, issue có được đóng?

Producer sửa amount E004 thành30000 nhưng chưa có snapshot revision hoặc đối soát fact mới.

**Đáp án S:** **Chưa.** Cần approved source correction, re-evaluate amount/accuracy, update quarantine disposition, exact accepted fact parity, consumer policy decision và audit link giữa old/new revisions. Không overwrite old observation.

### 38.20. Bài tập T — Quyết định Finance READY

Tám rules thực thi đầy đủ, accepted subset5 facts và parity PASS; nhưng source observed12/expected14, on-time11, duplicate O007 và ledger mismatch còn tồn tại.

**Đáp án T:** **Finance full-source BLOCK.** Software/test/accepted-parity xanh không thay **source completeness và hard quality gates**. Issue register giữ P0 DQ-001/002/003 với owners; các correction cần chứng minh trước khi release.

## 39. Runbook thực hành cuối bài

1. **Chốt bài toán consumer:** Finance full-source hay limited-use.
2. **Cố định metadata:** tenant, source, event kind, business window, cutoff, as-of, rule/reference versions.
3. **Xác minh manifest** expected partitions/IDs hoặc expected counts.
4. **Kiểm raw attempts**: count, delivery IDs, duplicate event IDs, payload digests.
5. **Canonicalize có kiểm soát** và giữ evidence của retries/conflicts.
6. **Kiểm completeness nguồn** trước khi diễn giải row-level quality rate.
7. **Profile schema/NULL/domain/amount/currency/distribution** theo cùng snapshot.
8. **Kiểm business uniqueness** cross-partition theo exact composite key.
9. **Đối soát ledger/reference** với unit/effective time và evidence trạng thái.
10. **Chạy mọi required rules** trên canonical events.
11. **Kiểm 96 distinct event-rule pairs**, không bỏ/multiply results.
12. **Tổng hợp PASS/FAIL/UNKNOWN/N/A** theo rule và population.
13. **Tính distinct affected event IDs**, không dùng FAIL occurrences làm row count.
14. **Quarantine, accept, pending** theo hard gates và trust evidence.
15. **Tạo accepted-only facts**, kiểm exact key/time/value/currency parity.
16. **Dựng issue occurrences** từ rule failures và source-level missing conditions.
17. **Group issue fingerprints**, giữ per-event evidence và links tới related issues.
18. **Đánh giá mức ảnh hưởng** theo consumer, scope, deadline, uncertainty.
19. **Xếp priority** bằng versioned scoring policy và hard overrides.
20. **Gán owner/SLA/containment**: P0 không đợi sửa field nhẹ.
21. **Điều tra root cause** với producer/ledger/source logs thay vì đoán.
22. **Sửa có authority** và tạo correction/reprocessing revision.
23. **Chạy lại full verification**: manifest, rules, impacted IDs, parity, consumer gates.
24. **Cập nhật issue lifecycle/alerts/dashboards** và lưu lịch sử.
25. **Báo cáo đúng giới hạn**: “value at risk”, “absolute discrepancy”, “missing amount unknown” khác confirmed loss.

### 39.1. Scorecard fixture sau profile

```text
SERVICE_NAME                 DATA_QUALITY
tenant/source                T1/ORDER_API
snapshot                     orders-W0-v1
reference                    ledger-R1-verified
asOf                         2026-12-10T10:30:00Z
source cutoff                2026-12-10T10:20:00Z

SOURCE:
 expected unique             14 (P0=7,P1=7)
 raw attempts                13
 canonical unique            12 (P0=7,P1=5)
 identical retries            1 (E008)
 identity conflicts           0
 received by cutoff          11 (P0=7,P1=4)
 missing at asOf              2 by count
 missed cutoff                3 by count
 asOf completeness           85.7143%
 ontime completeness         78.5714%

RULE EXECUTION:
 required rules               8
 canonical events            12
 expected checks             96
 actual checks               96
 PASS                        86
 FAIL                         9
 UNKNOWN                      1
 NOT_APPLICABLE               0
 distinct failed event IDs    7

DECISIONS:
 ACCEPTED                     5
  E001,E002,E008,E009,E010
 QUARANTINED                  7
  E003,E004,E005,E006,E007,E011,E012
 PENDING                      0

FINANCIAL EVIDENCE:
 11 VND canonical events
 raw VND total           988000
 median VND               20000
 p90 VND                 300000
 known ledger abs delta   50000 (not loss)
 known ledger net delta  -10000 (not loss)
 O007 gross involved     507000 (not loss)
 missing source IDs           2 (amount unknown)
 USD raw E006             7500 USD (not summed)

FACT:
 accepted unique facts         5
 accepted total VND       157000
 accepted exact parity      PASS

ISSUES:
 DQ-001  P0 score58 Source incomplete
 DQ-002  P0 score53 Duplicate O007
 DQ-003  P0 score52 Ledger mismatch
 DQ-004  P1 score44 Currency contract
 DQ-005  P1 score41 Late receipt
 DQ-006  P1 score38 Zero amount
 DQ-007  P2 score30 Missing customer
 DQ-008  P2 score30 Invalid status

Finance full-source readiness: BLOCK
```

## 40. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách đúng |
|---|---|---|
| Dùng raw attempts13 làm canonical count | Retry E008 bị đếm hai lần | Identity-aware canonicalization |
| `DISTINCT event_id` trước khi so payload | Che same-ID conflicting values | Check payload digest then dedup |
| Dùng observed12 làm expected | Source tự báo 100% | Verified manifest14 |
| Không LEFT JOIN expected partitions | P1 missing bị bỏ | Manifest→observed left join |
| Gán amount0 cho hai IDs chưa nhận | Fake evidence | Missing count, value UNKNOWN |
| Coi E011 late là missing-asOf | Double count | Separate cutoff vs asOf |
| Coi E012 exact cutoff là late | Off-by-one | Inclusive cutoff boundary |
| Chỉ kiểm uniqueness trong P0/P1 | Bỏ trùng O007 cross-partition | Business grain global scope |
| Thêm event ID vào business key | Duplicate biến mất | Contract-defined business key |
| Coi customer NULL là lỗi accuracy | Sai dimension | Completeness vs reference accuracy |
| Coi USD amount7500 là VND7500 | Sai đơn vị và tiền | Separate currency, UNKNOWN accuracy |
| Cộng USD vào histogram VND | Distribution sai | Per-unit profiling |
| Lấy outlier là FAIL đương nhiên | False positive | Anomaly review + verified rule |
| Coi ledger latest luôn đúng | Reference temporal drift | Pin verified reference snapshot |
| Ledger missing thành PASS | False green | UNKNOWN/ERROR evidence |
| Đếm 9 FAIL thành 9 events | Duplicate E004/E007 | Distinct failed IDs7 |
| Đếm 8 issues thành 8 failed events | Source issue không có IDs | Issue/event grains separate |
| Cộng 831k+507k+50k | Overlap + unlike measures | Deduplicate, label exposure type |
| Net signed delta -10k là loss | Che offsetting errors | Per-key + absolute discrepancy |
| Gọi 507k duplicate loss | Không có proof settlement | Gross involved, verify root cause |
| Score dựa count-only | Low-count critical issue bị hạ | Consumer risk model |
| Score là approval để publish | Hard gates bị bỏ | Versioned policy + owner |
| Mất collector nhưng FAIL=0 | Missing measurement báo sạch | Monitor-of-monitor |
| Tính pass rate trên checked subset | Biased denominator | Coverage + population |
| Profiling chỉ accepted rows | Quarantine issues biến mất | Raw/canonical profile |
| Fact count/sum khớp là parity | Keys/time/currency sai | Exact keyed reconciliation |
| Reprocess mà overwrite lịch sử | Không audit được | Immutable revision/evidence |
| Sửa dữ liệu không có authority | Có thể làm xấu source of truth | Approved correction |
| Mở ticket không có owner/verify | Backlog vô hạn | Issue lifecycle và SLA |
| Log PII trong evidence ticket | Rò rỉ dữ liệu | Opaque IDs/restricted refs |
| Dashboard overall score cao → READY | Critical accuracy/uniqueness FAIL | Consumer-specific hard gates |
| JUnit xanh → dữ liệu sạch | Test có thể PASS khi phát hiện FAIL | Separate code/data readiness |

## 41. Ghi nhớ

**Lập hồ sơ dữ liệu và danh sách vấn đề theo mức ảnh hưởng** là một chuỗi kiểm soát đầu cuối: **xác định population → xác minh manifest → tách attempts/canonical/business grain → profile theo dimension → đánh giá quy tắc và evidence → đối soát reference/nguồn–đích → đưa ra disposition → lập issue register → xếp priority có owner/SLA → xử lý và xác minh**.

Fixture có **14 expected source events**, **13 delivery attempts**, **12 canonical events** và **11 đến trước cutoff**. Trên 12 canonical events, tám rules tạo **96 observations = 86 PASS + 9 FAIL + 1 UNKNOWN**; có **7 unique quarantined**, **5 accepted** với tổng accepted fact **157.000 VND** và exact parity PASS. Dù vậy, **Finance full-source vẫn BLOCK** vì nguồn thiếu hai sự kiện theo count, một event late, duplicate business key và ledger mismatches.

Danh sách tám vấn đề được xếp theo **severity, scope, urgency, uncertainty**, nhưng score không thay bằng chứng: **50.000 VND absolute ledger delta**, **507.000 VND gross duplicate-group amount** và **hai missing-source IDs có value UNKNOWN** là **ba dạng ảnh hưởng không được cộng làm “thiệt hại tổng”**. Giá trị của công việc profiling không nằm ở số lượng biểu đồ hay rule FAIL mà ở khả năng **chỉ đúng chỗ sai, giải thích mức ảnh hưởng một cách không phóng đại, giao đúng người khắc phục và chứng minh dữ liệu đủ an toàn cho mục đích sử dụng cụ thể**.
