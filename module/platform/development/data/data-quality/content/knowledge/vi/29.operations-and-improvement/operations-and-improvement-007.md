# Quản lý thay đổi quy tắc mà vẫn so sánh được chỉ số

Ngày 9, dashboard chất lượng dữ liệu báo **75% sự kiện có giá trị tiền hợp lệ**. Ngày 10, tỷ lệ chỉ còn **66,67%**. Đội vận hành kết luận nguồn đang xấu đi và phát cảnh báo cho producer. Nhưng trong khoảng đó quy tắc đã đổi từ **`amount > 0`** thành **`amount >= 100`**; đồng thời một bản ghi từng mang số tiền 99 được sửa có thẩm quyền thành 120. Nếu ghép hai điểm đo thuộc **hai định nghĩa khác nhau** vào một đường biểu diễn, kết luận “nguồn xấu đi 8,33 điểm phần trăm” có thể sai.

Chủ đề **“Quản lý thay đổi quy tắc mà vẫn so sánh được chỉ số”** thuộc chương **Vận hành và cải tiến**, mô-đun **DATA_QUALITY**. Mô-đun đánh giá chất lượng dữ liệu qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** thay vì chỉ định dạng; người học thực hành profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng bằng **SQL/Java**.

Bài tập trung vào cách **giữ chứng cứ lịch sử, version hóa ngữ nghĩa, chạy song song các phiên bản quy tắc trên cùng tập dữ liệu, xây cầu nối chỉ số (metric bridge), phân rã thay đổi do rule và do dữ liệu, và vận hành rollout/rollback có kiểm soát**. Một fixture 12 sự kiện xuyên suốt giúp kiểm bằng tay, SQL PostgreSQL và Java 17.

> **Nguyên tắc:** Khi định nghĩa quy tắc, mẫu số, population hoặc policy thay đổi, **không nối hai tỷ lệ thành một time series liên tục mà không có dấu mốc, version và phương pháp đối chiếu**. Rule mới có thể tốt hơn về kiểm soát rủi ro nhưng số liệu mới **không đương nhiên so trực tiếp** với số liệu cũ.

Mọi con số, ngưỡng, đối tượng, thời gian và policy trong bài là **fixture giả định**, không phải hợp đồng hay số liệu production. Code minh họa có thể sao chép vào dự án thực hành riêng; không thực hiện Content QA chuyên sâu của STEP 6 trong nhiệm vụ soạn bài này.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **phiên bản triển khai** với **phiên bản ngữ nghĩa quy tắc** và **phiên bản hợp đồng chỉ số**.
2. Nhận diện những thay đổi làm mất khả năng so sánh: ngưỡng, population, mẫu số, đơn vị, normalization, điều kiện áp dụng, lịch, reference, severity và cách xử lý UNKNOWN/N/A.
3. Thiết kế một `MetricContract` ghi đủ **metric ID, population grain, numerator/denominator, source/temporal scope, normalization, reference selection policy, rule semantics và unit**.
4. Tách **measurement outcome** khỏi **consumer release gate** và **operational alert**.
5. Đánh giá **same-data/different-rules** và **different-data/same-rule** bằng mô hình bốn ô.
6. Diễn giải **rule-first** và **data-first** decomposition; nhận diện **interaction** và tùy chọn **Shapley-style symmetric attribution**.
7. Giữ nguyên immutable observations của quy tắc cũ, không sửa `v1 FAIL` thành `v2 PASS`.
8. Đo **reclassification per event**: mới FAIL, mới PASS, không đổi; phát hiện hard blockers.
9. Xử lý sự kiện sửa dữ liệu, late arrivals, backfill, replay, reference changes và missing source manifest mà không đánh tráo nguyên nhân.
10. Triển khai shadow/dual-run, canary, rollback, approval và phased release.
11. Dùng SQL PostgreSQL 15+ để tái tính bốn ô, chuyển trạng thái theo event và lưu observations có nguồn gốc.
12. Dùng Java 17 bất biến để đánh giá hai rules trên hai snapshots và assert kết quả vàng.
13. Viết các test cases cho boundary, denominator, migration, idempotency và consumer readiness.
14. Giải các bài tập định lượng và lập runbook quản trị thay đổi.

## 2. Vì sao “tỷ lệ chất lượng” có thể thay ý nghĩa?

Xét hai quy tắc:

```text
Rule v1:
  rule_id        amount.minimum
  semantics      amountMinor > 0
  missing        FAIL
  currency       VND minor unit

Rule v2:
  rule_id        amount.minimum
  semantics      amountMinor >= 100
  missing        FAIL
  currency       VND minor unit
```

Nếu trước khi đổi rule có chín bản ghi PASS trên 12, mà sau khi đổi rule có tám PASS trên 12, thì phép trừ `8/12 - 9/12` **mô tả sự khác biệt giữa hai quan sát**, nhưng **không tự chứng minh chất lượng dữ liệu giảm**. Một phần chênh lệch đến từ tiêu chuẩn mới nghiêm hơn.

Một metric cần câu trả lời cho **ít nhất sáu** câu hỏi:

- Đếm **đối tượng nào**: delivery attempts, canonical event IDs, business keys, hay fact rows?
- **Phạm vi** nào: tenant, source, partition, business window, as-of?
- **Mẫu số** nào: tất cả bản ghi nhận được, applicable records, hay expected source population?
- **Điều kiện PASS/FAIL/UNKNOWN/N/A** nào và missing data được xử lý ra sao?
- **Phiên bản** rule, normalization, reference selection và implementation nào?
- **Bằng chứng đo** đã đủ/final chưa, source manifest có xác thực không?

Không thể đánh giá độ tương đương chỉ bằng việc cả hai số đều có nhãn hiển thị “Valid amount rate”.

### 2.1. Đúng code không đồng nghĩa cùng metric

Một bugfix làm kết quả đúng hơn có thể khiến số liệu thay đổi dù business rule trên giấy không đổi. Khi đó cần ghi **implementation revision** và backtest. Tùy mức tác động, có thể giữ semantic version của rule nhưng vẫn phải **annotate/correct historical measurements** bằng revision mới. Không âm thầm sửa dữ liệu lịch sử trong cùng observation ID.

### 2.2. Cùng phiên bản code chưa chắc so sánh được

Một rule dùng reference table có thể cho kết quả khác khi **reference snapshot**, effective-time policy hoặc đối tượng được tham chiếu thay. Một query vẫn giữ nguyên code nhưng đổi `WHERE received_at...` hoặc thay producer mapping cũng có thể đổi population. Code hash là **một thành phần provenance**, không phải định nghĩa đầy đủ của metric.

## 3. Phân loại thay đổi trước khi quyết định version

| Nhóm thay đổi | Ví dụ | Ảnh hưởng có thể có | Cách quản lý |
|---|---|---|---|
| **Rule semantics** | `>0` → `>=100` | PASS/FAIL chuyển nhóm | New semantic rule version, bridge |
| **Applicability** | Email required chỉ khi FULFILLED | Thay numerator/mẫu số | New rule và metric contract |
| **Denominator** | All received → eligible only | Rate thay dù raw data không đổi | New metric contract version |
| **Population** | P0 only → P0+P1 | Thay cohort/grain | Series boundary/backfill |
| **Missing/unknown policy** | NULL=N/A → FAIL | Outcome/coverage thay | New semantics + audit |
| **Normalization** | Trim ASCII → Unicode/case fold | Khóa duplicate/thành viên đổi | Version normalization + bridge |
| **Unit/precision** | Cents → đồng hoặc milliseconds → microseconds | Số đo lệch bội số | Version unit/conversion + tests |
| **Reference policy** | Reference latest → event-time snapshot | Accuracy khác theo thời điểm | Version reference selection |
| **Temporal logic** | End inclusive → exclusive | Phân vùng/late thay | Version window/cutoff semantics |
| **Aggregation** | Rule failures → distinct failed events | Mẫu số/numerator đổi bản chất | New metric version |
| **Severity/gate** | WARN → BLOCK | Consumer readiness đổi, raw rule result có thể giữ | Version consumer policy riêng |
| **Threshold cảnh báo** | Alert 1% → 2% | Alert khác, measurement giống | Version alert policy, không giả metric changed |
| **Bugfix thuần** | Fix integer overflow | Kết quả đo lịch sử có thể sai | Implementation revision + correction/replay |
| **Tối ưu không đổi semantics** | Vectorize evaluator | Kết quả kỳ vọng bất biến | Regression parity + build version |

**Đừng cấp semantic version mới cho mọi lần thay comment**, nhưng cũng đừng giữ nguyên metric-series ID khi numerator/mẫu số/điều kiện áp dụng đã đổi.

### 3.1. Ba nhóm metadata cần tách

- **Rule registry:** logic, điều kiện áp dụng, severity mặc định, business intent, owner, effective date, semantic version, tests.
- **Metric contract registry:** population, grain, numerator, denominator, unknown/N/A, units, temporal scope, rule selection, version.
- **Operational policies:** alert thresholds, dashboard views, consumer readiness/waivers, release gates và owners.

Thay **alert threshold** có thể không làm đổi quá khứ của measured rate. Thay **rule semantics** làm thay đổi kết quả đánh giá ngay cả khi raw events và code pipeline khác giữ nguyên.

## 4. Một hợp đồng chỉ số phải xác định được khả năng so sánh

Ví dụ hợp đồng đo:

```yaml
metric_id: dq.amount.valid_rate
metric_contract_version: 1
grain: canonical_source_event
population: SALE_CONFIRMED in fixed business window
source_scope: tenant=T1, source=ORDER_API
event_window: "[2026-12-10T10:00Z,2026-12-10T10:12Z)"
numerator: count(event-level amount.minimum = PASS)
denominator: count(all canonical events in population)
missing_amount_policy: FAIL
outcome_unknown_policy: separate_and_block_final_rate
outcome_not_applicable_policy: not_used_in_this_rule
currency_unit: VND_MINOR
normalization_version: amount-minor-v1
reference_selection_policy: not_applicable
rule_semantics_id: amount-minor-positive-v1
source_manifest_policy: verified_closed
```

Khi `rule_semantics_id` đổi từ positive-v1 sang min100-v2, **metric ID có thể giữ cùng tên gốc**, nhưng **chuỗi dữ liệu phải phân biệt theo rule-semantic series key** hoặc cấp metric version mới. Không cho dashboard truy vấn `GROUP BY date` và bỏ `rule_version`.

### 4.1. Semantic contract và measurement lineage

Phân biệt hai lớp:

```text
semantic_contract_key:
  metric_id
  population definition and grain
  numerator/denominator and applicability
  missing/unknown policy
  unit/normalization
  rule semantics ID
  reference selection/time-zone policy

measurement_lineage:
  data snapshot ID
  source manifest ID/version
  evaluation as-of
  reference snapshot actually used
  evaluator build
  raw evidence digest
  rule registry commit
  run ID / result revision
```

**Không buộc hai ngày phải có cùng source snapshot ID để so trend.** Khác snapshot chính là bản chất một chuỗi thời gian. Nhưng **chúng phải được đo bằng cùng semantic contract** và population comparability policy. Khi một nguồn tham chiếu evolve hợp lệ theo effective-date policy, actual reference snapshot có thể khác qua thời gian mà vẫn mang cùng semantic rule; vẫn cần lưu lineage để audit.

### 4.2. Comparability verdict

| Verdict | Khi nào | Hành động |
|---|---|---|
| **COMPARABLE** | Cùng semantic contract, cùng grain/denominator policy, đủ evidence | So sánh trực tiếp có scope |
| **BRIDGE_REQUIRED** | Rule semantics đổi nhưng có thể chạy cả hai trên các cohorts tương thích | Dual-run/backtest và bridge |
| **POPULATION_MISMATCH** | Cohort/denominator hoặc source finality không tương thích | Chuẩn hóa/recompute trước |
| **UNTRUSTED** | Manifest/ref/measurement missing | Không xuất kết luận biến động |
| **INCOMPARABLE** | Không thể backtest, unit/meaning thay triệt để | Tách series và chú thích khoảng đứt |

Một kết quả là **BRIDGE_REQUIRED** không có nghĩa triển khai mới sai; nó chỉ nghĩa **không nên so hai con số thiếu cầu nối**.

## 5. Fixture: 12 canonical events, hai phiên bản dữ liệu

Chúng ta cố định 12 source event IDs từ `E001` đến `E012` trên cùng business window. Tất cả là `SALE_CONFIRMED`, currency **VND**, amount lưu bằng **số nguyên đơn vị VND nhỏ nhất đã khai báo** (fixture giả định 1 minor = 1 VND). Không có delivery retries hoặc payload-identity conflicts trong canonical set.

Manifest được source owner xác minh:

```text
tenant / source       T1 / ORDER_API
business window      [2026-12-10T10:00Z, 10:12Z)
source cutoff        2026-12-10T10:15Z
manifest             M-W0-approved, closed+verified
P0 expected          6
P1 expected          6
total expected       12
source snapshots:
  A                  original at asOf 10:20Z
  B                  authorized correction at asOf 11:00Z
```

**Hai snapshots A/B là hai revision của cùng population 12 logical event IDs**, không phải hai ngày độc lập. Trong B, duy nhất amount của E003 được sửa có thẩm quyền từ 99 thành 120. Các IDs, partition, eventAt, currency và manifest counts giữ nguyên. Đây là ví dụ cô lập **data-correction effect**. Khi phân tích trend giữa hai ngày thật, phải lặp cross-evaluation trên những cohorts tương ứng rồi xác minh scope/seasonality.

### 5.1. Bảng dữ liệu đầy đủ

| ID | Partition | Amount A | Amount B | v1 trên A | v2 trên A | v1 trên B | v2 trên B |
|---|---|---:|---:|---|---|---|---|
| E001 | P0 | 0 | 0 | FAIL | FAIL | FAIL | FAIL |
| E002 | P0 | 50 | 50 | PASS | FAIL | PASS | FAIL |
| E003 | P0 | **99** | **120** | PASS | FAIL | PASS | **PASS** |
| E004 | P0 | **100** | 100 | PASS | PASS | PASS | PASS |
| E005 | P0 | 101 | 101 | PASS | PASS | PASS | PASS |
| E006 | P0 | 500 | 500 | PASS | PASS | PASS | PASS |
| E007 | P1 | 999 | 999 | PASS | PASS | PASS | PASS |
| E008 | P1 | 1.000 | 1.000 | PASS | PASS | PASS | PASS |
| E009 | P1 | -5 | -5 | FAIL | FAIL | FAIL | FAIL |
| E010 | P1 | **NULL** | NULL | FAIL | FAIL | FAIL | FAIL |
| E011 | P1 | 200 | 200 | PASS | PASS | PASS | PASS |
| E012 | P1 | 10.000 | 10.000 | PASS | PASS | PASS | PASS |
| **Tổng** | | **12** | **12** | **9 PASS** | **7 PASS** | **9 PASS** | **8 PASS** |

Rule v1: `amountMinor > 0`. Rule v2: `amountMinor >= 100`. Cả hai đều coi `amountMinor=NULL` là **FAIL/MISSING_AMOUNT**, không phải N/A, và giá trị ≤ ngưỡng không đạt reason `BELOW_MINIMUM_AMOUNT`. Không có UNKNOWN trong fixture đã tin cậy.

### 5.2. Kiểm toán nguồn và population

```text
Snapshot A:
  manifest expected 12
  canonical observed 12
  source completeness FINAL/PASS

Snapshot B:
  manifest expected 12
  canonical observed 12
  source completeness FINAL/PASS

Identities and source scope:
  12 same IDs, same partitions
  same tenant/source/business window
  same event kinds and event timestamps
  only authorized correction:
      E003 amount 99 → 120
```

Nếu **B chỉ chứa 10/12 events**, một tỷ lệ pass trên observed10 có thể tăng chỉ vì hai events lỗi biến mất. Bài **không** cho phép tính bridge trong tình huống source population không đối soát được; phải báo `SOURCE_INCOMPLETE/POPULATION_MISMATCH`.

## 6. Bốn ô: cùng dữ liệu/chạy hai quy tắc, cùng quy tắc/chạy hai dữ liệu

Đây là cấu trúc quan trọng nhất của bài:

| | **Rule v1: amount > 0** | **Rule v2: amount ≥ 100** |
|---|---:|---:|
| **Snapshot A (E003=99)** | **9/12 = 75,0000%** | **7/12 = 58,3333%** |
| **Snapshot B (E003=120)** | **9/12 = 75,0000%** | **8/12 = 66,6667%** |

Hàng A là **same-data/different-rules**. Hàng B cũng vậy. Cột v1 và cột v2 là **different-data/same-rule**. Chỉ nhìn đường chéo v1(A) → v2(B) khiến nguyên nhân biến động bị lẫn.

### 6.1. Kết luận an toàn

- Cùng A, từ v1 sang v2: mất hai PASS **E002 và E003**.
- Cùng B, từ v1 sang v2: chỉ mất một PASS **E002**.
- Cùng v2, A→B: E003 được sửa thành 120, chuyển **FAIL→PASS**.
- Cùng v1, A→B: E003 đã PASS từ trước, nên rate **không đổi**.
- **Chưa có bằng chứng producer đang suy giảm** từ việc v1(A)=75% và v2(B)=66,67%.

### 6.2. Một câu báo cáo tốt hơn

Thay vì:

> “Valid amount rate giảm 8,33 điểm phần trăm sau rollout.”

Nên báo:

> “Rule v2 nghiêm hơn làm giảm **2/12 PASS** trên snapshot A (tác động quy tắc); bản sửa E003 làm tăng **1/12 PASS** dưới rule v2 (tác động dữ liệu); chênh lệch ròng giữa v1(A) và v2(B) là **-1/12**, tương đương khoảng **-8,33 điểm phần trăm**. Hai chuỗi chỉ số được phân phiên bản và không coi là cùng baseline.”

## 7. Metric bridge theo thứ tự rule-first

Ký hiệu:

\[
M(r,d)=\frac{\operatorname{PASS}(r,d)}
                  {\operatorname{population}(d)} \times 100\%.
\]

Trong fixture, mẫu số đều bằng 12 và source đầy đủ. Đổi từ v1/A sang v2/B, ta phân tách:

\[
\Delta_{\text{observed}}=M(v2,B)-M(v1,A).
\]

**Rule-first decomposition**: đổi rule trên A trước, sau đó đổi data dưới v2.

\[
\Delta_{\text{rule at A}}
 = M(v2,A)-M(v1,A)
 = \frac{7-9}{12}\times100
 = -16.6667\ \text{điểm phần trăm}.
\]

\[
\Delta_{\text{data under v2}}
 = M(v2,B)-M(v2,A)
 = \frac{8-7}{12}\times100
 = +8.3333\ \text{điểm phần trăm}.
\]

\[
\Delta_{\text{observed}}
 = \frac{8-9}{12}\times100
 = -8.3333\ \text{điểm phần trăm}.
\]

Tổng các thành phần ở dạng phân số **chính xác** là `(-2+1)/12=-1/12`; nếu cộng các số đã làm tròn ở bốn chữ số thập phân có thể lệch **0,0001 điểm phần trăm**. Đừng coi sai số trình bày này là lỗi phân rã.

### 7.1. Đừng đổi thứ tự rồi gọi kết quả giống nhau

**Data-first decomposition**: trước hết so dữ liệu A→B dưới v1, rồi đổi rule trên B:

\[
\Delta_{\text{data under v1}}
 = M(v1,B)-M(v1,A)
 = (9-9)/12=0.
\]

\[
\Delta_{\text{rule at B}}
 = M(v2,B)-M(v1,B)
 = (8-9)/12=-8.3333\ \text{pp}.
\]

Hai thứ tự cho **tổng ròng như nhau**, nhưng phân bổ nguyên nhân **khác**. Vì E003 nằm trong vùng ngưỡng mới, **tác động dữ liệu phụ thuộc rule được dùng để đánh giá**. Không báo một con số “pure rule effect” duy nhất nếu chưa chọn quy ước attribution.

## 8. Attribution đối xứng cho trường hợp có interaction

Nếu cần một quy tắc phân bổ trung lập theo thứ tự, có thể dùng trung bình hai cách phân rã kiểu **Shapley cho hai yếu tố**.

\[
\Delta_{\text{rule, symmetrical}}
 = \frac{
 [M(v2,A)-M(v1,A)]
 +
 [M(v2,B)-M(v1,B)]
 }{2}.
\]

\[
= (-16.6667-8.3333)/2
= -12.5\ \text{pp}.
\]

\[
\Delta_{\text{data, symmetrical}}
 = \frac{
 [M(v1,B)-M(v1,A)]
 +
 [M(v2,B)-M(v2,A)]
 }{2}.
\]

\[
= (0+8.3333)/2
= +4.1667\ \text{pp}.
\]

Tổng `-12.5+4.1667≈-8.3333pp`. Phương pháp này **phân bổ interaction theo quy ước toán học**, không chứng minh nguyên nhân nhân quả trong thế giới thật. Với nhiều rules, nhiều nhóm population và thay đổi đồng thời, attribution có thể phức tạp hơn; cần owner phê duyệt phương pháp và trình bày residual/rounding.

### 8.1. Hai lưu ý

1. Phân rã trên **mẫu số cố định 12** dễ hiểu; nếu population khác, cách tính ratio change thêm thành phần denominator/mix.
2. B là snapshot đã có correction; đừng gọi sự thay đổi này là “tác động hoạt động producer theo ngày” nếu chưa có điều tra nguồn và chứng cứ correction.

## 9. Ma trận chuyển trạng thái từng bản ghi

Một bảng chuyển trạng thái quan trọng hơn chỉ số tổng:

| Chuyển trạng thái | A: v1→v2 | B: v1→v2 |
|---|---|---|
| PASS→PASS | 7 events | 8 events |
| PASS→FAIL | **E002,E003 (2)** | **E002 (1)** |
| FAIL→PASS | 0 | 0 |
| FAIL→FAIL | 3 events | 3 events |
| UNKNOWN/N/A | 0 | 0 |

Ở A, E001/E009/E010 FAIL ở cả hai versions; E004/E005/E006/E007/E008/E011/E012 PASS ở cả hai; E002/E003 bị nghiêm ngặt hóa. Ở B, E003 đã được sửa nên PASS cả v1 và v2.

Đây là **reclassification matrix**; nó trả lời ai sẽ bị quarantine mới, ai cần reprocess và consumer nào bị ảnh hưởng. Với rule uniqueness, một thay đổi normalization có thể làm **nhiều event IDs** đổi cùng lúc; đếm distinct events và affected business groups, không chỉ violation occurrences.

### 9.1. Các reclassification đặc biệt

- `PASS→FAIL`: sản phẩm có thể không còn sử dụng được; cần inventory impacted downstream facts.
- `FAIL→PASS`: không tự động publish historical quarantined rows; cần xử lý authorization/reprocess.
- `UNKNOWN→PASS`: đòi evidence mới, không coi đây là “data cải thiện” nếu chỉ connector hết timeout.
- `N/A→PASS/FAIL`: thay đổi **applicability/denominator**, cần metric contract mới.
- `ERROR→FINAL`: thay đổi **measurement availability**, không nhất thiết thay chất lượng nguồn.

## 10. Mẫu số, coverage và confidence phải đi cùng tỷ lệ

Trong fixture, `amountMinor=NULL` là **FAIL trên 12 canonical events**; vì vậy:

```text
v1(A):
  population = 12
  evaluated = 12
  applicable = 12
  PASS = 9
  FAIL = 3
  UNKNOWN = 0
  NOT_APPLICABLE = 0
  valid_amount_rate = 9/12 = 75%

v2(A):
  population = 12
  evaluated = 12
  applicable = 12
  PASS = 7
  FAIL = 5
  valid_amount_rate = 7/12 = 58.3333%
```

Đừng đổi ngầm `NULL` thành N/A ở v2 và chia cho 11: lúc đó tỷ lệ `7/11≈63,64%` mang **denominator khác** và không thể nối với `9/12`.

### 10.1. Công thức tổng quát

\[
\mathrm{passRate}_{\mathrm{applicable}}
=\frac{\mathrm{PASS}}
       {\mathrm{PASS}+\mathrm{FAIL}},
\]

chỉ khi outcome `UNKNOWN/ERROR` được **báo riêng**, applicability đã xác minh và contract định nghĩa PASS/FAIL là toàn bộ applicable outcomes. Một metric khác có thể dùng:

\[
\mathrm{passRate}_{\mathrm{population}}
=\frac{\mathrm{PASS}}
       {\mathrm{allCanonicalEvents}}.
\]

Cả hai hợp lệ theo mục đích khác nhau nhưng không hoán đổi. Cần thêm:

\[
\mathrm{evaluationCoverage}
 = \frac{\mathrm{completedRequiredChecks}}
        {\mathrm{expectedRequiredChecks}}.
\]

Một tỷ lệ PASS cao trên 5/12 records đã kiểm không chứng minh source ready. **Tách metric quality và metric coverage.**

### 10.2. Missing measurement không bằng 0 FAIL

Nếu evaluator không chạy trên partition P1, `fail_count=0` là số *không đo được*, không phải chứng cứ không lỗi. Kết quả phải `MISSING_MEASUREMENT/UNKNOWN` với affected scope, không phát `valid_amount_rate=100%` từ vài records còn lại.

## 11. Source completeness và metric comparability

Một rule versioning bridge chỉ có ý nghĩa khi **bốn ô dùng population tương thích**. Trước khi chạy:

- Verified source manifest expected counts/identities.
- Canonical source identity không chứa raw retry duplicates hoặc same-ID conflicting payload.
- Tenant, source, event kind, grain, partitions và business window đồng nhất.
- Snapshot A/B lineage có thẩm quyền; nếu dữ liệu đổi cần revision/correction record.
- Amount currency unit được xác minh.
- Reference/normalization/time policies đã pin.
- Evaluation measurement đã hoàn tất và có evidence.
- Không còn unexpected partitions hoặc silent exclusions.

Nếu A expected12/observed12 nhưng B expected12/observed10, **không so `PASS_B/10` với `PASS_A/12` như cùng population**. Có thể báo metric observed riêng, nhưng bridge phải chờ đủ nguồn hoặc chuẩn hóa cohort với giới hạn được công bố.

## 12. Quy tắc được version ở cấp nào?

Một chiến lược thực dụng:

```text
rule_id             amount.minimum
semantic_version    v1 / v2
business_intent     "min positive" / "min 100 VND"
predicate           >0 / >=100
applicability       SALE_CONFIRMED
missing_policy      FAIL
units               VND_MINOR
normalization       amount-minor-v1
severity_default    BLOCK for selected consumers
implementation_id   evaluator-build-...
effective_from      approved timestamp
owner_approval      CR-...
```

### 12.1. Semantic version vs implementation build

- **Semantic version** đổi khi kết quả mong đợi trên cùng input có thể đổi theo policy.
- **Implementation build/digest** đổi khi code đổi; cần regression parity nếu claim semantic-equivalent.
- **Metric contract version** đổi khi cách tính hoặc mẫu số thay đổi, kể cả một rule ID giữ nguyên.
- **Consumer policy version** đổi khi hard/soft gates hoặc waiver thay, không tự sửa rule outcome.
- **Reference snapshot/version** lưu vào measurement lineage; policy chọn reference cũng cần version.

Không giả định luôn dùng SemVer dạng X.Y.Z; quan trọng là **stable immutable identifiers và quy tắc tương thích**. Tên `v2` trong bài là ví dụ, không phải chuẩn bắt buộc.

### 12.2. Thay ngưỡng có thể là incompatible change

Nếu `amount >0` thành `amount>=100`, cùng label “valid” nhưng meaning đã thay. Dashboard muốn nối trend nên:
1. Dùng `rule v2` **backfill** cho lịch sử khi có đủ dữ liệu/evidence.
2. Hoặc giữ hai series `valid_amount_rate(rule=v1)` và `valid_amount_rate(rule=v2)`.
3. Thêm cầu nối tại thời điểm rollout và chú thích chênh do rule.

**Không đổi tên series rồi thay toàn bộ historical v1 values bằng v2 mà không lưu bản gốc/revision.**

## 13. Immutable history và replay đúng cách

Một observation lịch sử cần khóa:

```text
run_id
source_snapshot_id
data_as_of / business_window
rule_id + semantic_version
metric_id + contract_version
normalization/reference selection versions
source manifest ID and verified state
evaluator implementation build
evidence digest/URI
result revision and recorded_at
```

Nếu muốn tính lại v2 trên snapshot A, tạo **observation mới** với `ruleVersion=v2` và `replayOf=A`. Bản `v1(A)` vẫn còn để điều tra vì sao dashboard quá khứ hiển thị 75%.

Nếu phát hiện engine v1 sai, có thể ban hành **corrected measurement revision** có quan hệ `supersedes` và reason `BUGFIX_REPLAY`. Điều này **khác với xóa** lịch sử v1 và thay bằng một record không provenance.

### 13.1. Hai loại timeline

- **Business/effective time:** sự kiện được định nghĩa là xảy ra khi nào.
- **Knowledge/recorded time:** tổ chức biết kết quả hoặc correction khi nào.

Ví dụ E003 ban đầu được biết là 99 lúc 10:20, đến 11:00 có correction thành120. Cần giữ cả hai observation/revision để trả lời “lúc 10:20 tổ chức đã dựa vào thông tin gì?” và “sau correction kết quả hiện là gì?”. Đây là lý do hệ thống audit đôi khi dùng bitemporal model.

## 14. Thay đổi rule không đồng nghĩa thay dữ liệu

Ghi source of change rõ:

| Đối tượng | Trong fixture | Owner |
|---|---|---|
| Rule v1→v2 | Threshold `>0` → `>=100` | Data Owner/Steward |
| Snapshot A→B | E003 `99→120` có authority | Producer/Data Custodian |
| Manifest | Vẫn 6+6, verified | Source Owner |
| Metric contract | Giữ all-12 denominator, unit | Data Governance |
| Consumer gate | Có thể vẫn BLOCK vì hard failures | Finance Consumer Owner |
| Alert threshold | Nếu đổi phải version riêng | On-call/Service Owner |
| Code build | Tách khỏi rule meaning | Engineering |

Không “kết luận nguồn cải thiện” chỉ vì v2(B) > v2(A) nếu E003 correction không có bằng chứng hợp lệ. Ngược lại, không đổ lỗi cho producer khi metric drop vì rule threshold tăng.

## 15. Quy trình change request có thể kiểm toán

Một đề xuất đổi rule cần có:

1. **CR ID, người đề xuất, lý do kinh doanh và rủi ro giảm được**.
2. Rule hiện tại và đề xuất: **ID, semantic versions, SQL/Java predicates**, missing/applicability.
3. Populations/consumers bị ảnh hưởng, business windows, source schedule.
4. Dự kiến **số PASS→FAIL, FAIL→PASS, UNKNOWN/N/A changes**, theo tenant/source/partition.
5. Mẫu số, coverage và expected manifest evidence.
6. Backtest trên lịch sử có cùng semantic contract hoặc nêu rõ không khả thi.
7. Bốn ô dual-run và bridge tại cohorts đại diện.
8. Risk-aware thresholds và consumer policy review.
9. Dự kiến quarantine, reprocessing, reference needs, incident ownership.
10. Rollout plan: shadow, canary, dual-write observations, hard gate flip.
11. Rollback + correction/restatement strategy.
12. Tests, approvals, effective-from và retention/audit.

**Không approve chỉ vì “code review passed”**; người sở hữu data contract phải xác nhận mục đích sử dụng.

## 16. Backtest và dual-run

### 16.1. Backtest là gì?

Chạy **v2** trên các source snapshots **đã được đóng băng trong lịch sử** để hiểu:

- Mức thay đổi baseline nếu áp quy tắc mới trong quá khứ.
- Seasonality và partitions nhạy cảm.
- Những nhóm data sẽ bị quarantine mới.
- Ảnh hưởng đến downstream totals, SLA, consumer business logic.
- Khả năng tái lập từ raw evidence, reference versions và schema cũ.

Không được tự nạp reference “latest” vào quá khứ nếu contract yêu cầu effective-time lookup; nếu reference lịch sử thiếu, báo `NOT_REPLAYABLE` hoặc `UNKNOWN` thay vì tạo số giả.

### 16.2. Shadow/dual-run là gì?

Trong giai đoạn triển khai:

```text
same canonical source snapshot
       ├── evaluator v1 → existing production gate
       └── evaluator v2 → shadow observations
                         (no publish/gate change yet)
                  ↓
              compare outcomes,
              reasons, coverage, runtime,
              source/fact impact
```

Phải đảm bảo hai lanes:

- Đọc **cùng source snapshot** và versions đã pin.
- Không có side effects trùng (double publish, duplicate billing).
- Tách run IDs/result namespaces và rate-limit chi phí.
- Dùng deterministic Clock/as-of/reference snapshot.
- Giữ mọi rule outcomes và evidence, không chỉ tổng PASS%.

### 16.3. Canary cho consumer

Có thể bật policy v2 cho một tenant/partition được chọn có phê duyệt, nhưng dashboard phải **gắn rollout assignment**. Một nhóm dưới v1 và một nhóm dưới v2 có case mix khác nhau; không kết luận từ global blended rate nếu thiếu phân tầng.

## 17. Rollout với feature flag và trạng thái quan sát

Một state machine dễ kiểm soát:

```text
DRAFT
  ↓ review + tests
APPROVED_FOR_SHADOW
  ↓ same-snapshot dual-run/backtest
SHADOW_VALIDATED
  ↓ business/data owner accepts impact
CANARY
  ↓ metrics and incident checks
ENFORCED_V2
  ↓ v1 observation retained, not overwritten
DEPRECATED_V1
```

Có nhánh **PAUSED/ROLLED_BACK** với incident record. State thay đổi được audit; rule v2 có thể tồn tại trong registry trước khi **enforcement effective date**. Khi rollback enforcement về v1, **không xóa** v2 observations đã đo hoặc thay result version; consumer policy/routing đổi, không giả bộ v2 chưa từng được dùng.

### 17.1. Những tín hiệu cần theo dõi khi canary

- Source expected/observed coverage và freshness.
- Pairwise reclassification counts v1↔v2.
- Quarantine delta và exception backlog.
- Latency, CPU/memory, reference dependency errors.
- UNKNOWN/ERROR/NOT_APPLICABLE distribution.
- Accepted-only fact count/amount parity, consumer readiness.
- Per-tenant/partition bias và historical baseline comparability.
- Số hard blocks theo consumer policy version.
- Collector/monitor health để tránh **không đo** bị hiểu thành **không lỗi**.

## 18. Đừng đổi severity rồi gọi đó là chất lượng cải thiện

Ví dụ rule v2 vẫn trả `FAIL/BELOW_MINIMUM_AMOUNT` cho E002, nhưng Finance policy được đổi từ WARN sang BLOCK. **Measured outcome không đổi**, chỉ **disposition/readiness** đổi.

Mô hình:

```text
RuleResult:
  identity + outcome + reason + evidence

ConsumerPolicy:
  version + eligible population
  severity mapping + thresholds
  approved waivers + expiry

Decision:
  ACCEPTED / QUARANTINED / PENDING
  READY / BLOCK / UNKNOWN per consumer
```

Thay consumer policy phải version/audit riêng. Một approved waiver có thể cho limited use nhưng không sửa lịch sử `FAIL` thành `PASS`.

## 19. Java 17: mô hình rule/metric/snapshot/bridge bất biến

Ví dụ Java dưới đây là **một file chạy độc lập** `RuleChangeBridgeDemo.java` dùng JDK 17, không cần thư viện ngoài. Nó tạo hai source snapshots A/B, hai rule versions v1/v2, chạy bốn ô, kiểm expected values, event-level reclassification và tính attribution.

Thiết kế chính:

- `RuleSpec` có semantic ID, ngưỡng và kiểu so sánh.
- `MetricContract` khóa population/denominator/unit/normalization.
- `Manifest` giữ expected counts độc lập và verified flag.
- `SourceSnapshot` giữ run/snapshot ID, as-of, events và manifest.
- `Check` giữ outcome và reason theo event/rule/snapshot.
- `Observation` lưu numerator/denominator, measurement status, source coverage, checks.
- `Bridge` lưu bốn ô, delta rule/data và symmetric attribution.
- `requireComparableInputs` **từ chối** bridge khi thiếu trust, cohort/IDs khác hoặc contract lệch.
- `main` assert kết quả vàng bằng **counts nguyên** trước khi hiển thị số phần trăm làm tròn.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class RuleChangeBridgeDemo {

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE, ERROR
    }
    public enum Measurement {
        FINAL, PROVISIONAL, UNTRUSTED, MISSING
    }
    public enum SourceCoverage {
        PASS, FAIL, UNKNOWN
    }
    public enum CompareVerdict {
        COMPARABLE, BRIDGE_REQUIRED,
        POPULATION_MISMATCH, UNTRUSTED
    }

    public record Event(
        String eventId, String tenant, String source,
        String partition, String eventKind,
        Instant eventAt, Long amountMinor,
        String currency
    ) {
        public Event {
            require(eventId);
            require(tenant);
            require(source);
            require(partition);
            require(eventKind);
            Objects.requireNonNull(eventAt);
            // amount and currency are raw quality inputs.
        }
    }

    public record Manifest(
        String manifestId,
        Map<String,Integer> expectedByPartition,
        boolean closed, boolean verified
    ) {
        public Manifest {
            require(manifestId);
            expectedByPartition =
                Map.copyOf(expectedByPartition);
            for (var entry : expectedByPartition.entrySet()) {
                require(entry.getKey());
                if (entry.getValue()<0)
                    throw new IllegalArgumentException(
                        "NEGATIVE_EXPECTED");
            }
        }
        public int expected() {
            return expectedByPartition.values().stream()
                .mapToInt(Integer::intValue).sum();
        }
    }

    public record SourceSnapshot(
        String snapshotId,
        String cohortId,
        Instant evaluationAsOf,
        Manifest manifest,
        List<Event> events
    ) {
        public SourceSnapshot {
            require(snapshotId);
            require(cohortId);
            Objects.requireNonNull(evaluationAsOf);
            Objects.requireNonNull(manifest);
            events = List.copyOf(events);
        }
    }

    public record RuleSpec(
        String ruleId,
        String ruleVersion,
        String semanticsId,
        long thresholdMinor,
        boolean inclusiveLowerBound
    ) {
        public RuleSpec {
            require(ruleId);
            require(ruleVersion);
            require(semanticsId);
        }
    }

    public record MetricContract(
        String metricId,
        String contractVersion,
        String populationPolicy,
        String grain,
        String denominatorPolicy,
        String unit,
        String missingPolicy,
        String normalizationVersion
    ) {
        public MetricContract {
            require(metricId);
            require(contractVersion);
            require(populationPolicy);
            require(grain);
            require(denominatorPolicy);
            require(unit);
            require(missingPolicy);
            require(normalizationVersion);
        }
    }

    public record Check(
        String eventId,
        String snapshotId,
        String ruleVersion,
        Outcome outcome,
        String reason
    ) {}

    public record Observation(
        SourceSnapshot snapshot,
        RuleSpec rule,
        MetricContract contract,
        int passed,
        int failed,
        int unknown,
        int notApplicable,
        int denominator,
        Measurement measurement,
        SourceCoverage sourceCoverage,
        List<Check> checks
    ) {
        public Observation {
            checks = List.copyOf(checks);
        }
        public int total() {
            return passed+failed+unknown+notApplicable;
        }
        public BigDecimal passRatePercent() {
            if (denominator==0
                || measurement!=Measurement.FINAL
                || sourceCoverage!=SourceCoverage.PASS
                || unknown!=0
                || notApplicable!=0) {
                throw new IllegalStateException(
                    "UNTRUSTED_OR_DIFFERENT_DENOMINATOR");
            }
            return BigDecimal.valueOf(passed)
                .multiply(BigDecimal.valueOf(100))
                .divide(
                    BigDecimal.valueOf(denominator),
                    4,RoundingMode.HALF_UP);
        }
    }

    public record Bridge(
        Observation oldA, Observation newA,
        Observation oldB, Observation newB
    ) {
        public int denominator() {
            return oldA.denominator();
        }
        public int observedChangeCount() {
            return newB.passed()-oldA.passed();
        }
        public int ruleFirstCount() {
            return newA.passed()-oldA.passed();
        }
        public int dataUnderNewCount() {
            return newB.passed()-newA.passed();
        }
        public int dataUnderOldCount() {
            return oldB.passed()-oldA.passed();
        }
        public int ruleAtBCount() {
            return newB.passed()-oldB.passed();
        }

        // Arg = twice the count delta, allowing half-event
        // Shapley effects to be converted without doubles.
        private BigDecimal percentagePointsTwice(
            long twiceCount
        ) {
            return BigDecimal.valueOf(twiceCount)
                .multiply(BigDecimal.valueOf(50))
                .divide(
                    BigDecimal.valueOf(denominator()),
                    4,RoundingMode.HALF_UP);
        }

        public BigDecimal observedDeltaPP() {
            return percentagePointsTwice(
                2L*observedChangeCount());
        }
        public BigDecimal ruleFirstPP() {
            return percentagePointsTwice(
                2L*ruleFirstCount());
        }
        public BigDecimal dataUnderNewPP() {
            return percentagePointsTwice(
                2L*dataUnderNewCount());
        }
        public BigDecimal dataUnderOldPP() {
            return percentagePointsTwice(
                2L*dataUnderOldCount());
        }
        public BigDecimal ruleAtBPP() {
            return percentagePointsTwice(
                2L*ruleAtBCount());
        }
        public BigDecimal symmetricRulePP() {
            return percentagePointsTwice(
                ruleFirstCount()+ruleAtBCount());
        }
        public BigDecimal symmetricDataPP() {
            return percentagePointsTwice(
                dataUnderNewCount()+dataUnderOldCount());
        }
    }

    static void require(String text) {
        if (text==null || text.isBlank())
            throw new IllegalArgumentException(
                "MISSING_ID");
    }

    static void verify(boolean condition,String label) {
        if(!condition)
            throw new AssertionError(label);
    }

    static Instant time(String time) {
        return Instant.parse(
            "2026-12-10T"+time+"Z");
    }

    public static RuleSpec v1() {
        return new RuleSpec(
            "amount.minimum","v1",
            "amount-VND-minor-gt-zero",0L,false);
    }

    public static RuleSpec v2() {
        return new RuleSpec(
            "amount.minimum","v2",
            "amount-VND-minor-ge-100",100L,true);
    }

    public static MetricContract contract() {
        return new MetricContract(
            "dq.amount.valid_rate","contract-v1",
            "T1/ORDER_API/SALE_CONFIRMED/W0",
            "canonical_source_event",
            "ALL_CANONICAL_EVENTS",
            "VND_MINOR","NULL_IS_FAIL",
            "amount-minor-normalization-v1");
    }

    static List<Event> events(boolean correctedE003) {
        Long[] amounts = {
            0L,50L,99L,100L,101L,500L,
            999L,1000L,-5L,null,200L,10000L
        };
        if (correctedE003) amounts[2]=120L;
        List<Event> result=new ArrayList<>();

        for(int i=0;i<amounts.length;i++) {
            String n=String.format(
                java.util.Locale.ROOT,"%03d",i+1);
            String minute=String.format(
                java.util.Locale.ROOT,"%02d",i);
            result.add(new Event(
                "E"+n,"T1","ORDER_API",
                i<6?"P0":"P1","SALE_CONFIRMED",
                time("10:"+minute+":00"),
                amounts[i],"VND"));
        }
        return List.copyOf(result);
    }

    public static SourceSnapshot snapshotA() {
        return new SourceSnapshot(
            "snapshot-A","SALE-W0",
            time("10:20:00"),
            new Manifest(
                "manifest-W0-approved",
                Map.of("P0",6,"P1",6),true,true),
            events(false));
    }

    public static SourceSnapshot snapshotB() {
        return new SourceSnapshot(
            "snapshot-B-corrected-E003","SALE-W0",
            time("11:00:00"),
            new Manifest(
                "manifest-W0-approved",
                Map.of("P0",6,"P1",6),true,true),
            events(true));
    }

    public static Outcome ruleOutcome(
        Event e,RuleSpec rule
    ) {
        if (!"VND".equals(e.currency()))
            return Outcome.UNKNOWN;
        if (e.amountMinor()==null)
            return Outcome.FAIL;
        boolean pass=rule.inclusiveLowerBound()
            ? e.amountMinor()>=rule.thresholdMinor()
            : e.amountMinor()>rule.thresholdMinor();
        return pass?Outcome.PASS:Outcome.FAIL;
    }

    public static Observation evaluate(
        SourceSnapshot snapshot,
        RuleSpec rule,
        MetricContract contract
    ) {
        Set<String> eventIds=new HashSet<>();
        Map<String,Integer> partCounts=new HashMap<>();
        List<Check> results=new ArrayList<>();
        int passed=0,failed=0,unknown=0,na=0;

        for(Event e:snapshot.events()) {
            if(!"T1".equals(e.tenant())
                ||!"ORDER_API".equals(e.source())
                ||!"SALE_CONFIRMED".equals(e.eventKind()))
                throw new IllegalArgumentException(
                    "SCOPE_MISMATCH");
            if(!eventIds.add(e.eventId()))
                throw new IllegalArgumentException(
                    "DUPLICATE_EVENT_ID");
            partCounts.merge(
                e.partition(),1,Integer::sum);

            Outcome outcome=ruleOutcome(e,rule);
            String reason=null;
            switch(outcome) {
                case PASS -> passed++;
                case FAIL -> {
                    failed++;
                    reason=e.amountMinor()==null
                        ? "MISSING_AMOUNT"
                        : "BELOW_MINIMUM_AMOUNT";
                }
                case UNKNOWN -> {
                    unknown++;
                    reason="UNVERIFIED_CURRENCY_UNIT";
                }
                case NOT_APPLICABLE -> na++;
                case ERROR -> {
                    unknown++;
                    reason="EVALUATOR_ERROR";
                }
            }
            results.add(new Check(
                e.eventId(),snapshot.snapshotId(),
                rule.ruleVersion(),outcome,reason));
        }

        Manifest manifest=snapshot.manifest();
        boolean verified=manifest.closed()
            &&manifest.verified();
        boolean complete=verified
            &&snapshot.events().size()==manifest.expected()
            &&partCounts.equals(
                manifest.expectedByPartition());

        return new Observation(
            snapshot,rule,contract,
            passed,failed,unknown,na,
            snapshot.events().size(),
            verified?Measurement.FINAL:Measurement.UNTRUSTED,
            !verified?SourceCoverage.UNKNOWN
                :complete?SourceCoverage.PASS
                    :SourceCoverage.FAIL,
            results);
    }

    static Map<String,String> eventIdentityMap(
        SourceSnapshot snapshot
    ) {
        return snapshot.events().stream().collect(
            Collectors.toMap(Event::eventId,e->
                e.tenant()+"|"+e.source()
                +"|"+e.partition()+"|"
                +e.eventKind()+"|"+e.eventAt()));
    }

    public static CompareVerdict verdict(
        Observation left,Observation right
    ) {
        if(left.measurement()!=Measurement.FINAL
            ||right.measurement()!=Measurement.FINAL
            ||left.sourceCoverage()!=SourceCoverage.PASS
            ||right.sourceCoverage()!=SourceCoverage.PASS
            ||left.unknown()!=0||right.unknown()!=0
            ||left.notApplicable()!=0
            ||right.notApplicable()!=0)
            return CompareVerdict.UNTRUSTED;

        if(!left.contract().equals(right.contract())
            ||!left.snapshot().cohortId().equals(
                right.snapshot().cohortId())
            ||!eventIdentityMap(left.snapshot()).equals(
                eventIdentityMap(right.snapshot()))
            ||left.denominator()!=right.denominator())
            return CompareVerdict.POPULATION_MISMATCH;

        if(!left.rule().ruleId().equals(
                right.rule().ruleId()))
            return CompareVerdict.POPULATION_MISMATCH;

        return left.rule().semanticsId().equals(
            right.rule().semanticsId())
            ? CompareVerdict.COMPARABLE
            : CompareVerdict.BRIDGE_REQUIRED;
    }

    public static Bridge bridge(
        Observation oldA,Observation newA,
        Observation oldB,Observation newB
    ) {
        if(verdict(oldA,oldB)!=CompareVerdict.COMPARABLE
            ||verdict(newA,newB)
                !=CompareVerdict.COMPARABLE
            ||verdict(oldA,newA)
                !=CompareVerdict.BRIDGE_REQUIRED
            ||verdict(oldB,newB)
                !=CompareVerdict.BRIDGE_REQUIRED)
            throw new IllegalArgumentException(
                "BRIDGE_PRECONDITIONS_FAILED");

        if(!oldA.snapshot().snapshotId().equals(
                newA.snapshot().snapshotId())
            ||!oldB.snapshot().snapshotId().equals(
                newB.snapshot().snapshotId()))
            throw new IllegalArgumentException(
                "CROSS_RUN_WRONG_SOURCE_SNAPSHOT");

        return new Bridge(oldA,newA,oldB,newB);
    }

    public static Set<String> newlyFailed(
        Observation oldVersion,
        Observation newVersion
    ) {
        if(verdict(oldVersion,newVersion)
            !=CompareVerdict.BRIDGE_REQUIRED
            ||!oldVersion.snapshot().snapshotId().equals(
                newVersion.snapshot().snapshotId()))
            throw new IllegalArgumentException(
                "NOT_SAME_SNAPSHOT_DUAL_RUN");
        Set<String> oldPassed=oldVersion.checks().stream()
            .filter(c->c.outcome()==Outcome.PASS)
            .map(Check::eventId)
            .collect(Collectors.toSet());
        Set<String> newPassed=newVersion.checks().stream()
            .filter(c->c.outcome()==Outcome.PASS)
            .map(Check::eventId)
            .collect(Collectors.toSet());
        oldPassed.removeAll(newPassed);
        return Set.copyOf(oldPassed);
    }

    public static void main(String[] args) {
        MetricContract contract=contract();
        SourceSnapshot a=snapshotA(),b=snapshotB();
        RuleSpec v1=v1(),v2=v2();

        Observation oldA=evaluate(a,v1,contract);
        Observation newA=evaluate(a,v2,contract);
        Observation oldB=evaluate(b,v1,contract);
        Observation newB=evaluate(b,v2,contract);

        verify(oldA.passed()==9&&oldA.failed()==3,
            "v1(A) must be 9/12");
        verify(newA.passed()==7&&newA.failed()==5,
            "v2(A) must be 7/12");
        verify(oldB.passed()==9&&oldB.failed()==3,
            "v1(B) must be 9/12");
        verify(newB.passed()==8&&newB.failed()==4,
            "v2(B) must be 8/12");

        verify(oldA.total()==12&&newA.total()==12
            &&oldB.total()==12&&newB.total()==12,
            "no missing rule results");
        verify(oldA.denominator()==12
            &&newB.denominator()==12,
            "constant 12-event population");

        verify(verdict(oldA,newB)
            ==CompareVerdict.BRIDGE_REQUIRED,
            "do not directly splice oldA/newB");

        verify(newlyFailed(oldA,newA).equals(
            Set.of("E002","E003")),
            "reclassified on A");
        verify(newlyFailed(oldB,newB).equals(
            Set.of("E002")),
            "reclassified on B");

        Bridge result=bridge(
            oldA,newA,oldB,newB);
        verify(result.observedChangeCount()==-1,
            "naive change -1/12");
        verify(result.ruleFirstCount()==-2
            &&result.dataUnderNewCount()==1,
            "rule first -2 and data +1");
        verify(result.dataUnderOldCount()==0
            &&result.ruleAtBCount()==-1,
            "data first 0 and rule -1");
        verify(result.symmetricRulePP().compareTo(
            new BigDecimal("-12.5000"))==0,
            "symmetric rule -12.5pp");

        System.out.println(
            "A v1="+oldA.passRatePercent()
            +"% | A v2="+newA.passRatePercent()+"%");
        System.out.println(
            "B v1="+oldB.passRatePercent()
            +"% | B v2="+newB.passRatePercent()+"%");
        System.out.println(
            "Naive delta "+result.observedDeltaPP()
            +"pp; rule-first "+result.ruleFirstPP()
            +"pp; data-under-v2 "
            +result.dataUnderNewPP()+"pp");
        System.out.println(
            "Symmetric rule "
            +result.symmetricRulePP()
            +"pp; symmetric data "
            +result.symmetricDataPP()+"pp");
        System.out.println(
            "New FAILs under v2 on A="
            +newlyFailed(oldA,newA));
        System.out.println(
            "PASS: 4 cells, bridge, versions, "
            +"manifest, identities, reclassification");
    }
}
```

### 19.1. Điều code kiểm được và điều chưa kiểm được

Code minh họa bảo vệ:

- Mỗi source snapshot có **12 unique canonical event IDs**.
- Manifest expected P0/P1=6/6, verified/closed.
- Cùng business cohort và event identities giữa A/B.
- Một `RuleSpec` không bị mutate trong khi chạy.
- Missing amount là FAIL, currency khác VND là UNKNOWN.
- `Observation` giữ cả source coverage và measurement.
- `verdict` từ chối direct comparison nếu semantics khác hoặc scope/measurement không đáng tin.
- Bridge chỉ chạy khi **bốn ô** đủ preconditions.
- Java dùng **count diffs nguyên** cho attribution; BigDecimal chỉ để hiển thị pp.

Nó **chưa** kiểm cryptographic manifest signature, raw delivery conflicts, database transaction, reference effective-time, bản quyền owner, thread concurrency hay kiểm monetary accuracy bằng chứng đối tác. Do đó **demo assertion PASS không chứng minh production data READY**.

### 19.2. Cần bổ sung gì cho production?

Thêm:

- `ruleSpecDigest` và signed registry/approval.
- `sourceSnapshotDigest`, reference IDs, schema/normalization versions.
- `metricContractFingerprint` độc lập với actual snapshot ID.
- `Outcome.ERROR` riêng thay vì gộp cùng UNKNOWN khi evaluator thất bại.
- `evaluationCoverage` và `expectedRulePairs`.
- `tenant/source population scopes` không hardcode T1.
- Count/memory streaming cho dữ liệu lớn.
- Long-lasting immutable observation store và idempotent result digest.
- Consumer-specific impact report, evidence ACL, retention.

Các mục này là mở rộng có kiểm soát; không tự thêm vào demo rồi coi nó là quy trình governance đã được triển khai.

## 20. Java assertions độc lập và JUnit parameterized cases

Trong project thử nghiệm có JUnit Jupiter 5, sau khi đặt class trên vào `src/main/java`, có thể dùng `@ParameterizedTest` cho bốn ô. Dùng các **expected literal**, không tự tính expected từ code production.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class RuleChangeBridgeDemoTest {

    static Stream<Arguments> fourCells() {
        return Stream.of(
            Arguments.of("A","v1",9,3),
            Arguments.of("A","v2",7,5),
            Arguments.of("B","v1",9,3),
            Arguments.of("B","v2",8,4)
        );
    }

    @ParameterizedTest
    @MethodSource("fourCells")
    void exactGoldenCounts(
        String snapshot,String ruleVersion,
        int expectedPass,int expectedFail
    ) {
        var source=snapshot.equals("A")
            ? RuleChangeBridgeDemo.snapshotA()
            : RuleChangeBridgeDemo.snapshotB();
        var rule=ruleVersion.equals("v1")
            ? RuleChangeBridgeDemo.v1()
            : RuleChangeBridgeDemo.v2();

        var observation=RuleChangeBridgeDemo.evaluate(
            source,rule,RuleChangeBridgeDemo.contract());

        assertAll(
            ()->assertEquals(12,observation.denominator()),
            ()->assertEquals(expectedPass,
                observation.passed()),
            ()->assertEquals(expectedFail,
                observation.failed()),
            ()->assertEquals(
                RuleChangeBridgeDemo.SourceCoverage.PASS,
                observation.sourceCoverage())
        );
    }

    @Test
    void ruleChangeRequiresBridgeNotDirectSplicing() {
        var a=RuleChangeBridgeDemo.snapshotA();
        var b=RuleChangeBridgeDemo.snapshotB();
        var c=RuleChangeBridgeDemo.contract();
        var oldA=RuleChangeBridgeDemo.evaluate(
            a,RuleChangeBridgeDemo.v1(),c);
        var newB=RuleChangeBridgeDemo.evaluate(
            b,RuleChangeBridgeDemo.v2(),c);

        assertEquals(
            RuleChangeBridgeDemo.CompareVerdict.BRIDGE_REQUIRED,
            RuleChangeBridgeDemo.verdict(oldA,newB));
    }

    @Test
    void exactAffectedIdsOnSameSnapshot() {
        var a=RuleChangeBridgeDemo.snapshotA();
        var c=RuleChangeBridgeDemo.contract();
        var oldA=RuleChangeBridgeDemo.evaluate(
            a,RuleChangeBridgeDemo.v1(),c);
        var newA=RuleChangeBridgeDemo.evaluate(
            a,RuleChangeBridgeDemo.v2(),c);

        assertEquals(
            Set.of("E002","E003"),
            RuleChangeBridgeDemo.newlyFailed(oldA,newA));
    }

    @Test
    void authorizedCorrectionChangesOnlyNewRule() {
        var c=RuleChangeBridgeDemo.contract();
        var oldA=RuleChangeBridgeDemo.evaluate(
            RuleChangeBridgeDemo.snapshotA(),
            RuleChangeBridgeDemo.v1(),c);
        var oldB=RuleChangeBridgeDemo.evaluate(
            RuleChangeBridgeDemo.snapshotB(),
            RuleChangeBridgeDemo.v1(),c);
        var newA=RuleChangeBridgeDemo.evaluate(
            RuleChangeBridgeDemo.snapshotA(),
            RuleChangeBridgeDemo.v2(),c);
        var newB=RuleChangeBridgeDemo.evaluate(
            RuleChangeBridgeDemo.snapshotB(),
            RuleChangeBridgeDemo.v2(),c);

        assertEquals(0,oldB.passed()-oldA.passed());
        assertEquals(1,newB.passed()-newA.passed());
    }

    @Test
    void symmetricRuleEffectIsMinusTwelvePointFive() {
        var a=RuleChangeBridgeDemo.snapshotA();
        var b=RuleChangeBridgeDemo.snapshotB();
        var c=RuleChangeBridgeDemo.contract();

        var bridge=RuleChangeBridgeDemo.bridge(
            RuleChangeBridgeDemo.evaluate(
                a,RuleChangeBridgeDemo.v1(),c),
            RuleChangeBridgeDemo.evaluate(
                a,RuleChangeBridgeDemo.v2(),c),
            RuleChangeBridgeDemo.evaluate(
                b,RuleChangeBridgeDemo.v1(),c),
            RuleChangeBridgeDemo.evaluate(
                b,RuleChangeBridgeDemo.v2(),c));

        assertEquals(
            0,bridge.symmetricRulePP()
                .compareTo(new java.math.BigDecimal("-12.5000")));
        assertEquals(-1,bridge.observedChangeCount());
    }
}
```

Đây là **mẫu test để người học chạy**, không phải kết quả CI đã chạy. Các negative tests quan trọng cần bổ sung: unverified manifest, source missing/extra partition, duplicate IDs, mismatched cohort, currency UNKNOWN, denominator changed, same rule version nhưng semantic digest drift và missing event-level evaluation.

## 21. PostgreSQL 15+: tái tính bốn ô từ 12 sự kiện

Một query CTE dùng `VALUES` để tránh tạo bảng trên môi trường production. Hai cột `amount_a` và `amount_b` mô tả **hai source snapshots**, với một correction E003; `rules` mô tả hai semantic versions.

```sql
WITH base(
    event_id,part_id,amount_a,amount_b
) AS (
    VALUES
      ('E001','P0',  0::BIGINT,    0::BIGINT),
      ('E002','P0', 50::BIGINT,   50::BIGINT),
      ('E003','P0', 99::BIGINT,  120::BIGINT),
      ('E004','P0',100::BIGINT,  100::BIGINT),
      ('E005','P0',101::BIGINT,  101::BIGINT),
      ('E006','P0',500::BIGINT,  500::BIGINT),
      ('E007','P1',999::BIGINT,  999::BIGINT),
      ('E008','P1',1000::BIGINT,1000::BIGINT),
      ('E009','P1', -5::BIGINT,   -5::BIGINT),
      ('E010','P1',NULL::BIGINT,NULL::BIGINT),
      ('E011','P1',200::BIGINT,  200::BIGINT),
      ('E012','P1',10000::BIGINT,10000::BIGINT)
),
snapshots(snapshot_id) AS (
    VALUES ('A'),('B')
),
rules(rule_version,operator_code,threshold_minor) AS (
    VALUES
      ('v1','GT',  0::BIGINT),
      ('v2','GE',100::BIGINT)
),
expanded AS (
    SELECT
      s.snapshot_id,b.event_id,b.part_id,
      CASE WHEN s.snapshot_id='A'
        THEN b.amount_a ELSE b.amount_b
      END AS amount_minor
    FROM base b CROSS JOIN snapshots s
),
checks AS (
    SELECT
      e.snapshot_id,e.event_id,e.part_id,
      r.rule_version,
      CASE
        WHEN e.amount_minor IS NULL THEN 'FAIL'
        WHEN r.operator_code='GT'
          AND e.amount_minor>r.threshold_minor
            THEN 'PASS'
        WHEN r.operator_code='GE'
          AND e.amount_minor>=r.threshold_minor
            THEN 'PASS'
        ELSE 'FAIL'
      END AS outcome
    FROM expanded e CROSS JOIN rules r
)
SELECT
    snapshot_id,
    rule_version,
    COUNT(*) AS denominator,
    COUNT(*) FILTER(WHERE outcome='PASS') AS pass_count,
    COUNT(*) FILTER(WHERE outcome='FAIL') AS fail_count,
    ROUND(
      100.0 * COUNT(*) FILTER(WHERE outcome='PASS')
      / NULLIF(COUNT(*),0),
      4
    ) AS pass_rate_percent
FROM checks
GROUP BY snapshot_id,rule_version
ORDER BY snapshot_id,rule_version;
```

Kết quả dự kiến:

| Snapshot | Rule | Denominator | PASS | FAIL | Rate |
|---|---|---:|---:|---:|---:|
| A | v1 | 12 | 9 | 3 | 75,0000% |
| A | v2 | 12 | 7 | 5 | 58,3333% |
| B | v1 | 12 | 9 | 3 | 75,0000% |
| B | v2 | 12 | 8 | 4 | 66,6667% |

### 21.1. Vì sao `COUNT(*)` là 12?

`checks` là **mỗi snapshot 12 canonical source events × mỗi rule version 1 result**, sau khi dữ liệu đã được canonicalize và manifest đã verified. Nếu dùng raw attempts và có retries, `COUNT(*)` có thể phình lên. Trong production phải verify source ID uniqueness, expected manifest và số result pairs trước aggregation.

### 21.2. Vì sao dùng `NULLIF(COUNT(*),0)`?

Một population rỗng cần kết quả tỷ lệ **không xác định**, không tự cho 100%. `NULLIF` tránh chia cho 0; policy quyết định valid-empty/unknown. Không suy `NULL` rate nghĩa là không có lỗi nguồn.

## 22. SQL: lấy đúng danh sách newly failed

Với dữ liệu cùng snapshot A, truy vấn chuyển `PASS(v1)→FAIL(v2)`:

```sql
WITH amount_a(event_id,amount_minor) AS (
    VALUES
      ('E001',0::BIGINT),
      ('E002',50::BIGINT),
      ('E003',99::BIGINT),
      ('E004',100::BIGINT),
      ('E005',101::BIGINT),
      ('E006',500::BIGINT),
      ('E007',999::BIGINT),
      ('E008',1000::BIGINT),
      ('E009',-5::BIGINT),
      ('E010',NULL::BIGINT),
      ('E011',200::BIGINT),
      ('E012',10000::BIGINT)
)
SELECT event_id,amount_minor
FROM amount_a
WHERE amount_minor>0
  AND NOT (amount_minor>=100)
ORDER BY event_id;
```

Expected **E002(50) và E003(99)**. Nếu thay A bằng B sau correction, expected chỉ **E002(50)**.

Đối với rules có UNKNOWN/N/A, không dùng biểu thức boolean SQL đơn giản mà quên **three-valued logic**. Nên materialize typed outcomes per event/rule/version rồi so cặp:

```sql
SELECT old.event_id,
       old.outcome AS old_outcome,
       new.outcome AS new_outcome
FROM dq_check_result old
JOIN dq_check_result new
  ON old.data_snapshot_id=new.data_snapshot_id
 AND old.event_id=new.event_id
 AND old.rule_id=new.rule_id
WHERE old.rule_version='v1'
  AND new.rule_version='v2'
  AND old.outcome IS DISTINCT FROM new.outcome;
```

Đây là **pattern schema minh họa**, giả định bảng `dq_check_result` đã tồn tại và khóa event/run rõ; trong production phải thêm tenant/source, measurement revision, contract/cutoff và xác nhận uniqueness trước join. Không chạy trực tiếp snippet này khi chưa tạo schema.

## 23. SQL: tính bridge và interaction

Từ bốn ô đã **đối soát với raw fixture**, có thể minh họa phép phân rã bằng:

```sql
WITH cells(snapshot_id,rule_version,pass_count,denom) AS (
  VALUES
    ('A','v1',9,12),
    ('A','v2',7,12),
    ('B','v1',9,12),
    ('B','v2',8,12)
),
wide AS (
  SELECT
    MAX(pass_count) FILTER (
      WHERE snapshot_id='A' AND rule_version='v1'
    ) AS v1_a,
    MAX(pass_count) FILTER (
      WHERE snapshot_id='A' AND rule_version='v2'
    ) AS v2_a,
    MAX(pass_count) FILTER (
      WHERE snapshot_id='B' AND rule_version='v1'
    ) AS v1_b,
    MAX(pass_count) FILTER (
      WHERE snapshot_id='B' AND rule_version='v2'
    ) AS v2_b,
    MIN(denom) AS common_denom,
    COUNT(DISTINCT denom) AS denom_versions,
    COUNT(*) AS cell_count
  FROM cells
)
SELECT
  CASE
    WHEN cell_count=4 AND denom_versions=1
      THEN ROUND(100.0*(v2_b-v1_a)/common_denom,4)
    ELSE NULL
  END AS observed_delta_pp,
  ROUND(100.0*(v2_a-v1_a)/common_denom,4)
    AS rule_first_pp,
  ROUND(100.0*(v2_b-v2_a)/common_denom,4)
    AS data_under_new_pp,
  ROUND(100.0*(v1_b-v1_a)/common_denom,4)
    AS data_under_old_pp,
  ROUND(100.0*(v2_b-v1_b)/common_denom,4)
    AS rule_at_b_pp,
  ROUND(
    50.0*((v2_a-v1_a)+(v2_b-v1_b))
      /common_denom,
    4
  ) AS symmetric_rule_pp,
  ROUND(
    50.0*((v1_b-v1_a)+(v2_b-v2_a))
      /common_denom,
    4
  ) AS symmetric_data_pp
FROM wide;
```

Expected:

```text
observed_delta_pp  -8.3333
rule_first_pp     -16.6667
data_under_new_pp  +8.3333
data_under_old_pp   0.0000
rule_at_b_pp       -8.3333
symmetric_rule_pp -12.5000
symmetric_data_pp  +4.1667
```

**Cẩn thận:** CTE `cells` trên là **bốn số đã xác minh** từ query phần 21, không phải một nguồn dữ liệu production. Ở môi trường thật, xây `cells` từ bảng evaluation results có source manifest và semantic contract fingerprints, kiểm mỗi cell unique và FINAL. `MIN(denom)` chỉ có nghĩa khi `COUNT(DISTINCT denom)=1` và bốn cells hiện diện; không dùng `MIN` để âm thầm hợp thức các mẫu số khác nhau.

## 24. Lưu lịch sử versioned observations bằng PostgreSQL

Một schema minh họa:

```sql
CREATE TABLE dq_metric_observation (
    run_id                 TEXT NOT NULL,
    data_snapshot_id       TEXT NOT NULL,
    source_manifest_id     TEXT NOT NULL,
    cohort_id              TEXT NOT NULL,
    business_window_start  TIMESTAMPTZ NOT NULL,
    business_window_end    TIMESTAMPTZ NOT NULL,
    evaluation_as_of       TIMESTAMPTZ NOT NULL,
    metric_id              TEXT NOT NULL,
    metric_contract_version TEXT NOT NULL,
    rule_id                TEXT NOT NULL,
    rule_version           TEXT NOT NULL,
    rule_semantics_id      TEXT NOT NULL,
    normalization_version  TEXT NOT NULL,
    population_grain       TEXT NOT NULL,
    denominator_policy     TEXT NOT NULL,
    currency_unit          TEXT NOT NULL,
    expected_source_count  BIGINT NOT NULL,
    observed_source_count  BIGINT NOT NULL,
    pass_count             BIGINT NOT NULL,
    fail_count             BIGINT NOT NULL,
    unknown_count          BIGINT NOT NULL,
    not_applicable_count   BIGINT NOT NULL,
    measurement_state      TEXT NOT NULL,
    source_coverage_state  TEXT NOT NULL,
    evidence_digest        TEXT NOT NULL,
    recorded_at            TIMESTAMPTZ NOT NULL
                           DEFAULT now(),

    CONSTRAINT pk_dq_metric_observation PRIMARY KEY (
        run_id,metric_id,rule_id,rule_version
    ),
    CONSTRAINT ck_window CHECK (
        business_window_start < business_window_end
    ),
    CONSTRAINT ck_counts CHECK (
        expected_source_count>=0
        AND observed_source_count>=0
        AND pass_count>=0
        AND fail_count>=0
        AND unknown_count>=0
        AND not_applicable_count>=0
        AND pass_count+fail_count+
            unknown_count+not_applicable_count
            =observed_source_count
    ),
    CONSTRAINT ck_measurement CHECK (
        measurement_state IN (
          'FINAL','PROVISIONAL','UNTRUSTED','MISSING'
        )
    ),
    CONSTRAINT ck_source_coverage CHECK (
        source_coverage_state IN (
          'PASS','FAIL','UNKNOWN'
        )
    )
);
```

Trong production, cần thêm explicit **tenant/source**, rule catalog FK, reference policy, result revision và partition-specific grain tùy dữ liệu thật. DDL này chỉ mô tả minimal event-level metric, nên `pass+fail+unknown+N/A=observed_source_count` **không áp dụng** cho một metric có nhiều checks mỗi event hoặc sample-based evaluations. Khi metric là *rule occurrences*, phải dùng `expected_rule_pairs/evaluated_rule_pairs` và constraint tương ứng.

### 24.1. Immutability không đến chỉ từ bảng

Primary key chặn trùng logical observation, **không tự bảo đảm append-only**. Cần quyền ghi append-only, immutable evidence digests, audit/revision/supersedes relation hoặc trigger/ledger phù hợp. Không tùy tiện:

```sql
-- Rủi ro: dùng latest row để ghi đè lịch sử.
INSERT INTO dq_metric_observation (...)
VALUES (...)
ON CONFLICT (...) DO UPDATE
SET pass_count=EXCLUDED.pass_count;
```

Nếu retry cùng key và cùng digest, có thể coi idempotent. Nếu cùng key **khác digest**, phải ghi conflict/incident hoặc tạo authorized revision, không im lặng overwrite/DO NOTHING làm mất bằng chứng.

### 24.2. Tránh rò rỉ dữ liệu

`evidence_digest` chỉ nên là fingerprint của evidence canonical và không expose raw customer/order/payment identifiers nhạy cảm. `evidence_ref` có ACL, retention và audit. Dashboard chứa aggregate; quyền xem impacted IDs cần có phân quyền riêng.

## 25. Java và SQL có thể bất đồng vì điều gì?

| Khả năng | Biểu hiện | Test/khắc phục |
|---|---|---|
| `NULL` SQL 3VL | Missing amount không được đếm FAIL | `IS NULL` explicit |
| Java BigDecimal vs SQL INTEGER | Rounding khác | Thống nhất unit/scale |
| Java `strip` vs SQL `BTRIM` | Unicode/whitespace khác | Golden normalization vectors |
| Event ID khác namespace | Duplicate/group khác | Source identity contract |
| Sample vs full population | Denominator khác | Source manifests + scope |
| Inclusive/exclusive boundary | Window membership khác | Boundary tests |
| Reference latest vs event-time | Accuracy drift | Pin effective-time policy |
| Clock/as-of khác | Future/late results khác | Clock.fixed/as-of metadata |
| Missing result vs true zero violations | FALSE PASS | Measurement status |
| SQL join làm nhân event rows | Ratio/count sai | Unique key/pair test |
| Same code, different dependencies | Reference/env drift | Dependency versions/digest |

Một **golden fixture** nên được thực thi cả Java và SQL với **expected outcomes viết độc lập**, không lấy SQL làm expected tự động cho Java nếu có khả năng cả hai cùng sai do chung ETL upstream.

## 26. Rollback và correction là hai hành động khác nhau

### 26.1. Rollback enforcement

Nếu v2 tạo quarantine backlog quá lớn hoặc có lỗi implementation, tạm **đổi consumer enforcement policy về v1** theo phê duyệt. Điều này không xóa v2 results đã sinh, không tự cho các records v2 FAIL là PASS. Lưu change request, người duyệt, effective time, ảnh hưởng consumer và thao tác khôi phục.

### 26.2. Correct source data

Snapshot B sửa E003 từ99→120. Đây là data correction, cần:

- evidence producer/authority;
- giữ source revision A và B;
- giữ event ID và business lineage;
- re-evaluate **cả v1 và v2** khi cần bridge;
- reconcile accepted/quarantined facts và publication revisions;
- cập nhật source quality observation mới **không overwrite** giá trị A ở 10:20;
- thông báo consumer nếu dữ liệu đã được xuất bản cần restatement.

### 26.3. Backfill historic rule outcomes

Backfill v2 trên A giúp tạo metric v2(A) để **so sánh trong cùng semantic series** với v2(B). Backfill không có nghĩa v2 đã được enforce tại thời điểm A. Lưu `evaluationMode=BACKTEST`, `dataAsOf` và `computedAt` khác nhau.

## 27. Consumer readiness phải được đánh giá riêng

Một quality pass rate 75% hay 66,67% không quyết định Finance READY. Consumer có thể yêu cầu:

```text
manifest expected == observed
source on-time coverage >= SLO threshold
critical amount failures == 0
reference accuracy fully evaluated
accepted facts exact key/value/time parity
approved processing/revision
no hard UNKNOWN/MISSING measurements
```

Trong fixture, cả rule versions đều có FAIL amount. Nếu Finance policy yêu cầu **zero critical invalid amounts**, cả A và B đều **BLOCK**. Ngay cả khi một dashboard đặt ngưỡng “pass rate ≥70%” và v1(A)=75% đạt band, **band này không phải giấy phép phát hành** khi critical violations chưa xử lý.

### 27.1. Thay gate policy không thay metric

Ví dụ tổ chức tạm cho phép amount từ50–99 dưới một waiver hạn chế để báo cáo exploratory. Đây là **approval/consumer policy riêng**, không sửa `v2(E002)=FAIL`. Mọi ngoại lệ có thời hạn, owner, purpose, audit, và không tự lan sang Finance full-source.

## 28. Giám sát rollout: đo cả rule lẫn measurement

Dashboard rollout nên hiển thị song song:

| KPI | Câu hỏi trả lời | Cách nhóm |
|---|---|---|
| `v1 valid amount rate` | Historical baseline là gì? | Rule v1 + metric contract |
| `v2 valid amount rate` | Policy mới nhìn cùng data thế nào? | Rule v2 + same contract |
| Reclassification rate | Bao nhiêu events đổi outcome? | Same snapshot ID |
| PASS→FAIL distinct events | Quarantine mới tăng bao nhiêu? | Tenant/source/partition |
| UNKNOWN/N/A/ERROR | Rule applicability/evaluator có ổn? | Rule/status |
| Evaluation coverage | Các required pairs có được kiểm đủ? | Expected vs observed checks |
| Source completeness | Có thiếu sự kiện nguồn? | Verified manifest vs canonical |
| Shadow-vs-active discrepancy | Implementation/policy khác có đúng kỳ vọng? | Run mode/version |
| Fact parity | Accepted events đi vào fact đúng không? | Snapshot/publish revision |
| Consumer readiness | Data product có thể dùng chưa? | Consumer policy version |
| Collector/monitor health | Không có lỗi hay không có đo? | Scheduled checks/heartbeats |
| Quarantine backlog/time-to-fix | Khả năng vận hành chịu tải? | Owner/severity |

Không dùng một line chart gồm v1 và v2 nhưng **bỏ series label**; thiết kế visual nên có vùng chuyển policy, khả năng lọc theo rule version và cảnh báo `BRIDGE_REQUIRED`.

## 29. Cảnh báo và baseline khi đổi rule

Một baseline v1 **không tự áp dụng** cho v2. Ví dụ:

```text
historical v1 pass rate: 75%
historical v2 backtest: 58.3333%
new v2 observed: 66.6667%
```

Nếu alert `valid rate below 70%` được thiết lập từ v1, v2 có thể luôn cảnh báo dù dữ liệu không suy giảm. Cần:

1. Dùng **v2 backtest** để tạo baseline mới theo cùng semantic definition.
2. Phân tầng theo tenant/source/partition/weekday/volume.
3. Phê duyệt alert thresholds dựa trên consumer risk, không chỉ giảm alert noise.
4. Gắn rule version với alert dedup/cooldown/hysteresis.
5. Kiểm alert vẫn nhạy với **actual data regressions** dưới v2.
6. Không tự thay hard business gate bằng statistical anomaly threshold.

**Baseline monitoring khác SLA contract**: threshold cảnh báo có thể chọn theo biến động lịch sử, nhưng hard quality acceptance phải do chủ sở hữu nghiệp vụ quy định.

## 30. Cách xử lý population mix và Simpson's paradox

Giả sử một ngày phần lớn events thuộc P0 với mức chất lượng cao, ngày sau phần lớn thuộc P1 với mức chất lượng thấp. Rate tổng có thể giảm dù **mỗi partition đều cải thiện**. Đây là vấn đề **population mix**, khác với rule semantics nhưng cùng gây nhầm lẫn.

Khi so thay đổi:

- Giữ **cohort/grain và partition mix** khi cần apples-to-apples.
- Báo both per-group rates và counts.
- Có thể dùng **fixed reference weights** để chuẩn hóa mix, nhưng phải version trọng số và công bố.
- Không giả source manifest expected trùng observed nếu nhóm nguồn biến mất.
- Phân biệt **weighted aggregate** với simple mean of per-partition rates.

Ví dụ `(PASS_P0+PASS_P1)/(N_P0+N_P1)` là event-weighted rate; `(rate_P0+rate_P1)/2` cho trọng số ngang nhau theo partitions, **không cùng metric**. Một thay đổi weight policy cần metric contract version mới.

## 31. Late data, reprocessing và window comparability

Một sự kiện đến muộn có thể làm:

- thay observed source completeness sau cutoff;
- thay event membership của historical window;
- thay denominator;
- tạo rule outcome mới hoặc correction revision;
- làm cần restate fact đã publish.

Để so hai thời điểm:

```text
business window       fixed
source manifest       verified
evaluation as-of      recorded
event-time watermark  recorded
late-arrival policy   versioned
data snapshot ID      pinned
rule version          pinned
reference snapshot    pinned
```

Không dùng dữ liệu đã đến lúc 11:00 để sửa observation `onTimeAt10:15` từ FAIL thành PASS. Có thể cập nhật eventual completeness trong revision, giữ historical on-time breach. Nếu hai metric run dùng **khác as-of finality**, có thể phải đánh `NOT_COMPARABLE_YET` thay vì attribution.

## 32. Governance và trách nhiệm phê duyệt

| Vai trò | Quyết định chính | Evidence |
|---|---|---|
| Source Owner | Expected manifest, source correction | Signed manifests/source revision |
| Data Steward | Rule meaning, dimension, normalization | Rule Spec và golden test cases |
| Data Owner | Business risk/acceptance | Change request, impact sign-off |
| Platform Engineer | Implementation, versions, replay safety | Build digest, CI parity |
| Data Custodian | Facts, lineage, reprocessing | Exact reconciliation |
| Consumer Owner | Readiness, hard gates, limited-use waivers | Policy version/approval |
| On-call/SRE | Monitoring, rollback, incident response | Alert/runbook timeline |
| Governance/Audit | Exceptions, retention, policy history | Immutable change registry |

Một người có thể giữ nhiều vai trò ở nhóm nhỏ, nhưng quyết định nào thuộc nghiệp vụ và quyết định nào thuộc kỹ thuật vẫn cần tách trong hồ sơ. Không tự cho phép engineering thay SLA acceptance chỉ để giảm số FAIL.

## 33. Mẫu change record có thể dùng trong vận hành

```yaml
change_id: DQ-AMOUNT-2026-004
rule_id: amount.minimum
from_semantics: amount-VND-minor-gt-zero
to_semantics: amount-VND-minor-ge-100
metric_id: dq.amount.valid_rate
metric_contract_version: contract-v1
population: T1/ORDER_API/SALE_CONFIRMED/W0
source_manifest: M-W0-approved
backtest_snapshots: [snapshot-A, snapshot-B-corrected-E003]
dual_run_status: VERIFIED_ON_FIXTURE
impact:
  v1_A_pass: 9
  v2_A_pass: 7
  v1_B_pass: 9
  v2_B_pass: 8
  newly_failed_on_A: [E002, E003]
  newly_failed_on_B: [E002]
  rule_first_effect_pp: -16.6667
  data_under_new_pp: 8.3333
  naive_observed_delta_pp: -8.3333
required_approvals:
  - data_owner
  - data_steward
  - finance_consumer_owner
release_strategy: shadow_then_canary_then_enforce
rollback: revert_enforcement_policy_not_delete_observations
note: "Fictional teaching fixture; not an actual approval."
```

Một record trong production còn cần **approved_by, approved_at, effective_from, evidence refs, code digest, baseline population IDs, waivers, reviewer decisions, rollback conditions và retention**. Không ghi `VERIFIED_ON_FIXTURE` như `VERIFIED_IN_PRODUCTION`.

## 34. Bộ kiểm thử 70 tình huống

Các IDs sau là **test design** cho unit/integration/operational contract, không phải 70 automated tests đã được chạy. Khi xây CI, test phải có exact expected/oracle và failures hữu ích.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| C01 | v1 amount=0 | FAIL |
| C02 | v1 amount=1 | PASS |
| C03 | v2 amount=99 | FAIL |
| C04 | v2 amount=100 | PASS |
| C05 | v2 amount=101 | PASS |
| C06 | NULL cả v1/v2 | FAIL missing |
| C07 | Amount âm | FAIL cả hai |
| C08 | Currency non-VND | UNKNOWN unit, not PASS |
| C09 | A v1 | 9 PASS/3 FAIL |
| C10 | A v2 | 7 PASS/5 FAIL |
| C11 | B v1 | 9 PASS/3 FAIL |
| C12 | B v2 | 8 PASS/4 FAIL |
| C13 | A→v2 newly failed IDs | E002,E003 |
| C14 | B→v2 newly failed IDs | E002 |
| C15 | v1 A→B data effect | 0 PASS count |
| C16 | v2 A→B data effect | +1 PASS count |
| C17 | Rule effect on A | -2 PASS count |
| C18 | Rule effect on B | -1 PASS count |
| C19 | Naive net change | -1/12 |
| C20 | Rule-first bridge | -2/12 +1/12 |
| C21 | Data-first bridge | 0/12 -1/12 |
| C22 | Symmetric rule effect | -12.5pp |
| C23 | Symmetric data effect | +4.1667pp |
| C24 | 4-cell bridge absent a cell | BLOCK/UNKNOWN |
| C25 | Metric contract differs | POPULATION_MISMATCH |
| C26 | Rule semantics differs | BRIDGE_REQUIRED |
| C27 | Same semantics same contract | COMPARABLE |
| C28 | Rule implementation build changes | Regression parity |
| C29 | Same rule ID but unapproved semantic digest | Version collision |
| C30 | Manifest expected6+6 | Expected12 |
| C31 | Source observed6+6 | Coverage12/12 |
| C32 | P1 missing two events | Source coverage FAIL |
| C33 | Unexpected P2 partition | Scope/manifest FAIL |
| C34 | Manifest unverified | UNTRUSTED |
| C35 | Duplicate canonical event ID | Reject input |
| C36 | Same-ID retry identical payload | One logical event |
| C37 | Same-ID payload conflict | Incident/quarantine |
| C38 | Snapshot A/B changed event ID | Cohort mismatch |
| C39 | Snapshot A/B changed eventAt | Cohort mismatch/qualified revision |
| C40 | Snapshot A/B only E003 amount changed | Authorized correction |
| C41 | Metric denominator all12 → applicable11 | Contract version change |
| C42 | NULL policy FAIL→N/A | Bridge/mixed denominator |
| C43 | PASS/FAIL count excludes UNKNOWN silently | Measurement issue |
| C44 | Missing evaluator runs | MISSING, not zero errors |
| C45 | Result retry same digest | Idempotent |
| C46 | Result key same, different digest | Conflict |
| C47 | Source correction after publication | New revision/restatement |
| C48 | Late arrival after cutoff | Preserve cutoff breach |
| C49 | Backtest v2 on A | Mark BACKTEST |
| C50 | Shadow v2 | No double publish |
| C51 | Canary assignment mixed versions | Label per segment |
| C52 | Rollback enforcement | Retain v2 observations |
| C53 | Rule v2 critical FAIL | Consumer gate BLOCK |
| C54 | Change WARN→BLOCK | Consumer policy version |
| C55 | Waiver limited use | Original FAIL unchanged |
| C56 | Alert baseline v1 reused for v2 | Reject/rebaseline |
| C57 | Partition mix shifts | Report stratified rates |
| C58 | Normalization Unicode changed | Rule/contract version review |
| C59 | Currency minor vs major changed | Unit mismatch |
| C60 | Reference selection latest vs effective-time | Semantic change |
| C61 | Event window boundary changed | Temporal policy version |
| C62 | SQL NULL comparison | FAIL/N/A intentional |
| C63 | SQL join multiplies source events | Coverage uniqueness alert |
| C64 | Java and SQL rounding differ | Compare exact counts/precision |
| C65 | 0/0 denominator | UNKNOWN, never auto100% |
| C66 | Shapley values calculated from rounded rates | Tolerance/residual check |
| C67 | Deleted historic v1 result | Audit violation |
| C68 | Corrected v1 bug measurement | New superseding revision |
| C69 | Source reference missing during replay | NOT_REPLAYABLE/UNKNOWN |
| C70 | Code tests green but data source fails | No consumer READY |

## 35. Mười tám bài tập có lời giải

### 35.1. Bài tập A — So hai điểm trên dashboard

Ngày trước v1(A)=75%, ngày sau v2(B)=66,6667%. Kết luận “data suy giảm” có đúng không?

**Đáp án A:** Chưa đủ cơ sở. Hai thời điểm dùng **khác semantic rule**. Cần chạy v1/v2 trên cùng A và B, kiểm population/manifest rồi làm metric bridge.

### 35.2. Bài tập B — Tính pass rate ở A

A có 12 events; v1 pass9, v2 pass7.

**Đáp án B:** v1(A)=9/12=75%; v2(A)=7/12≈58,3333%. Rule change ở A làm hai events **E002 và E003** chuyển PASS→FAIL.

### 35.3. Bài tập C — Tính pass rate ở B

B sửa E003 99→120, không thay các events khác.

**Đáp án C:** v1(B)=9/12=75%, v2(B)=8/12≈66,6667%. E003 đã PASS dưới v1 và trở thành PASS dưới v2 sau correction.

### 35.4. Bài tập D — Rule-first decomposition

Tính rule effect trên A và data effect dưới v2.

**Đáp án D:** Rule effect `(7-9)/12×100=-16,6667pp`; data effect `(8-7)/12×100=+8,3333pp`. Net `(8-9)/12×100=-8,3333pp`, có thể lệch0,0001pp nếu cộng các thành phần đã làm tròn.

### 35.5. Bài tập E — Data-first decomposition

Tính data effect dưới v1 và rule effect trên B.

**Đáp án E:** Data effect `(9-9)/12=0pp`; rule effect trên B `(8-9)/12×100=-8,3333pp`. Net vẫn -8,3333pp nhưng phân bổ khác rule-first vì có interaction.

### 35.6. Bài tập F — Phân bổ đối xứng

Tính symmetric rule/data effects.

**Đáp án F:** Rule `(-16,6667-8,3333)/2=-12,5pp`; data `(0+8,3333)/2≈+4,1667pp`; tổng≈-8,3333pp. Đây là **quy ước attribution**, không chứng minh quan hệ nhân quả.

### 35.7. Bài tập G — Ranh giới v2

Rule v2 `amount>=100`. Amount99,100,101 và NULL được đánh thế nào?

**Đáp án G:** 99 FAIL, 100 PASS, 101 PASS; NULL FAIL/MISSING_AMOUNT theo missing policy bài này. Không dùng N/A cho NULL nếu metric contract vẫn all canonical events.

### 35.8. Bài tập H — Thay mẫu số

Một developer đề xuất không tính E010 NULL vào denominator, lấy `7/11` thay `7/12` của v2(A).

**Đáp án H:** Đây là **metric contract khác** (applicable-only), không nối trực tiếp; `7/11≈63,6364%` và `7/12≈58,3333%` trả lời hai câu hỏi khác nhau. Cần version denominator, rebaseline/bridge.

### 35.9. Bài tập I — Rule ID giữ nguyên, semantics đổi

Đội chỉ thay ngưỡng trong config mà giữ `ruleVersion=v1`.

**Đáp án I:** Vi phạm audit/contract. Trên cùng input E002/E003 đổi outcome, nên phải cấp semantic version mới và kiểm compatibility, không để cùng ID/version biểu thị hai meanings.

### 35.10. Bài tập J — Source mới nhận 10/12

Snapshot B thiếu hai event IDs nhưng pass8/10. Có nên nói B tốt hơn v2(A)=7/12?

**Đáp án J:** **Không.** Source completeness FAIL, denominator/cohort lệch. Báo coverage10/12 và missing identities; đối soát/chuẩn hóa trước khi bridge. 8/10=80% không chứng minh cải thiện.

### 35.11. Bài tập K — UNKNOWN bị coi PASS

Một reference lookup timeout làm rule UNKNOWN, dashboard vẫn đếm PASS và ghi tỷ lệ100%.

**Đáp án K:** Sai. UNKNOWN là measurement/semantic uncertainty; phải báo coverage và chặn hard gate nếu thiếu bằng chứng, không coi UNKNOWN hoặc ERROR là PASS.

### 35.12. Bài tập L — Reclassification theo event

Ở A, những bản ghi nào mới fail khi chuyển v1→v2?

**Đáp án L:** E002=50, E003=99. E001=0, E009=-5, E010=NULL đã fail dưới v1; không tính lại ba event đó thành “newly failed”.

### 35.13. Bài tập M — Severity đổi, outcome giữ

Consumer đổi rule v2 FAIL từ WARN sang BLOCK; có cần sửa stored CheckResults?

**Đáp án M:** Không. Rule `FAIL` giữ nguyên; version `ConsumerPolicy`/readiness gate, lưu approval, không mutate measurement.

### 35.14. Bài tập N — Rollback

Sau canary, phát hiện một lỗi triển khai v2 và quay enforcement về v1.

**Đáp án N:** Thay policy routing/effective assignment, giữ mọi observations v2 đã chạy cùng issue/reason; không xóa audit hoặc xóa incident; nếu cần correction, tạo revision có link.

### 35.15. Bài tập O — Rule mới không backtest được

Một rule accuracy v2 dùng historical reference snapshot không tồn tại.

**Đáp án O:** Không bịa số bridge. Báo `NOT_REPLAYABLE/UNKNOWN`, tách series, ghi limitation và lấy dữ liệu/proxy có provenance nếu policy cho phép; không dùng current reference giả làm historical truth.

### 35.16. Bài tập P — SQL/Java khác 1 PASS

SQL dùng `NULLIF` loại NULL khỏi denominator, Java coi NULL FAIL.

**Đáp án P:** Hai phía khác metric contract. So per-event outcomes, population, missing policy, denominator và precision; sửa để đồng nhất spec, version nếu thay meaning.

### 35.17. Bài tập Q — Đổi baseline alert

Alert “PASS dưới70%” vốn được hiệu chỉnh từ v1, sau rollout v2(A)=58,33% phát liên tục.

**Đáp án Q:** Không tự nới hard gate. Backtest v2 historical source snapshots, thiết kế baseline/alert theo version, phân tầng groups và phê duyệt risk tolerance. Rule outcome vẫn giữ.

### 35.18. Bài tập R — Báo cáo change review hoàn chỉnh

Một change request chỉ ghi “v2 stricter; canary green” có đủ chưa?

**Đáp án R:** Chưa. Cần semantic/metric/policy versions, manifest/denominator/source coverage, paired shadow runs, exact impacted IDs, four-cell bridge, effect attribution, unknown/N/A and collector health, consumer impact, authorizations, rollback, evidence/retention và regression tests. Trên fixture phải báo **75%,58,3333%,75%,66,6667%**, net **-8,3333pp** và nguyên nhân phân tách.

## 36. Runbook vận hành thay đổi quy tắc

1. **Tạo change request** với business purpose và source/consumer scope.
2. **Xác định loại thay đổi**: semantics, implementation bugfix, denominator, population, units, normalization, reference, severity hay alert.
3. **Chụp hợp đồng hiện hành**: rule/metric/policy versions, query/grain/missing policy.
4. **Định nghĩa phiên bản mới**: rule predicate, applicability, tolerance, reason codes.
5. **Khóa nguồn để đánh giá**: verified manifest, snapshots, business window, as-of, event identity.
6. **Xây golden oracle** gồm records có chủ đích quanh boundary/NULL/UNKNOWN.
7. **Chạy old/new trên same snapshot**: per-event results, 1 result per required pair.
8. **Kiểm reclassification matrix** PASS→FAIL/FAIL→PASS/UNKNOWN/N/A.
9. **Chạy backtests trên cohorts lịch sử**, không thay historical observations.
10. **Nếu có data corrections**, chạy thêm same-rule across A/B và four-cell bridge.
11. **Xác minh population/denominator compatibility**, đánh UNTRUSTED nếu nguồn không đủ.
12. **Tính impact**: rule-first/data-first/symmetric nếu được duyệt.
13. **Phân tích theo groups**: tenant/source/partition/consumer/seasonality.
14. **Kiểm downstream**: quarantine, accepted→fact exact parity, report amounts.
15. **Đánh giá consumer gates** và waivers tách khỏi measured outcomes.
16. **Review và approvals** từ owner/steward/consumer/engineering.
17. **Chạy shadow dual-run** với cùng source snapshot/as-of/reference selection.
18. **Canary** có assignment, audit và kill-switch/rollback.
19. **Enforce new version** với effective timestamp và compatibility announcement.
20. **Rebaseline alerts và dashboards** bằng semantic version mới.
21. **Giữ old/new series và bridge evidence**; không splice thầm lặng.
22. **Giám sát monitor-of-monitor**, errors, unknowns, pending, missing source.
23. **Rollback/correct có revision**; không mutate raw evidence hoặc hard FAIL.
24. **Post-change review**: impact thực tế vs dự kiến, incident backlog và audit.

### 36.1. Checklist release có thể áp dụng

```text
[ ] Data owner approved semantic change
[ ] Metric owner approved denominator/population
[ ] Manifest and source snapshots verified
[ ] Same-snapshot dual-run completed
[ ] Exact event-level transitions reviewed
[ ] Unknown/error/N/A coverage reported
[ ] SQL/Java golden oracle checked
[ ] Four-cell bridge or explicit incomparable verdict
[ ] Consumer readiness/waiver policies reviewed
[ ] Shadow had no production side effects
[ ] Canary monitoring and rollback tested
[ ] Historical observations retained
[ ] Dashboard version labels and baseline updated
[ ] On-call, data steward, consumers informed
```

## 37. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Nối v1 và v2 thành một series | False data deterioration | Semantic version labels/bridge |
| Giữ ruleVersion khi ngưỡng đổi | Audit collision | New immutable semantics |
| Gán thay code = thay semantics | Over-version vô nghĩa | Tách implementation build |
| Cho rằng same code = same metric | Reference/population drift | Full contract + lineage |
| Cập nhật pass_count lịch sử trực tiếp | Không tái lập được | New result revision |
| Backfill v2 rồi xóa v1 | Mất decision evidence | Retain dual observations |
| Dùng latest reference cho mọi lịch sử | False accuracy changes | Effective-time reference policy |
| Không kiểm manifest | Missing events làm rate đẹp | Expected vs observed |
| Coi raw delivery attempts là source events | Retry double count | Canonical identity |
| `DISTINCT` che payload conflict | Mất evidence | Preserve and quarantine |
| Đổi NULL FAIL thành N/A không version | Denominator lẫn | Metric contract change |
| Đếm UNKNOWN như PASS | False green | Separate outcome/coverage |
| Collector missing mà FAIL=0 | Không đo bị hiểu là sạch | MISSING_MEASUREMENT |
| Chỉ kiểm aggregate pass rate | Bỏ affected business IDs | Reclassification matrix |
| Cộng violation count thành row count | Duplicate event attribution | Distinct keys |
| Rule-first effect gọi là nhân quả tuyệt đối | Sai interaction attribution | Report chosen method |
| Cộng số pp làm tròn rồi đòi khớp tuyệt đối | False calculation incident | Fraction/exact counts |
| Bỏ data-first interaction | Attribution tùy tiện | Compare both/symmetric |
| Snapshot A/B khác cohort nhưng vẫn bridge | Không cùng population | Cohort identity check |
| Đổi currency minor→major không annotate | Scale/precision drift | Unit version/decimal policy |
| SQL `NULL` bị lọc khỏi numerator/denominator | Java/SQL lệch | Explicit NULL semantics |
| SQL join nhân nhiều rule rows | PASS count sai | Unique result key checks |
| Alert threshold v1 dùng thẳng cho v2 | False incidents | Rebaseline |
| Hạ hard gate để tránh alert | Rủi ro consumer | Separate SLO/alert gates |
| Shadow v2 publish thật | Double side effects | No-write shadow mode |
| Canary không gắn version per cohort | Mix không giải thích được | Versioned assignment |
| Rollback xóa v2 results | Mất audit | Retain observations |
| Waiver sửa FAIL thành PASS | False lineage | Approved limited-use exception |
| Rule tests xanh = Finance READY | Bỏ source/business gates | Consumer-specific readiness |
| Không lưu changed event IDs | Không biết reprocess gì | Impact manifest |
| Không có effective_from | Consumer áp version mơ hồ | Registry transition |
| Xử lý E003 correction như rule change | RCA sai | Separate data revision |
| Bỏ monitor-of-monitor | Silent missing measurements | Expected evaluation schedule |
| Log raw PII vào change request | Leak dữ liệu | ACL/restricted evidence refs |

## 38. Ghi nhớ

**Quản lý thay đổi quy tắc mà vẫn so sánh được chỉ số** đòi hỏi nhiều hơn gắn nhãn `v1/v2` vào code. Cần bảo toàn **semantic contract** gồm population, grain, numerator/denominator, missing/applicability, unit, normalization, temporal/reference policy; lưu **measurement lineage** gồm source snapshot, manifest, as-of, rule/metric versions và evidence. Khi rule đổi meaning, giữ hai series hoặc tạo **backtest/bridge** trên cohorts tương thích, không nối lặng lẽ các rates khác định nghĩa.

Với fixture 12 sự kiện, rule v1 `amount>0` cho **9/12 PASS=75%** ở cả A/B; rule v2 `amount>=100` cho **7/12=58,3333% trên A** và **8/12=66,6667% trên B**. E003 correction từ99→120 làm một bản ghi FAIL→PASS dưới v2. Chênh ròng v1(A)→v2(B) **-8,3333 điểm phần trăm** gồm tác động rule-first **-16,6667pp** và tác động dữ liệu dưới v2 **+8,3333pp**; phân bổ đối xứng là **-12,5pp rule** và **+4,1667pp data**. Đây là **phân rã có quy ước trên nguồn đã kiểm chứng**, không phải kết luận nhân quả cho mọi nguồn dữ liệu.

Khi vận hành, cần **shadow/dual-run, impacted-ID inventory, approval, canary, rollback, alert rebaseline và immutable history**. Một con số chất lượng giảm có thể do chuẩn đo nghiêm hơn; một con số tăng có thể do dữ liệu thiếu hoặc mẫu số bị đổi. **Chỉ có định nghĩa, tập dữ liệu, bằng chứng và phiên bản được kiểm soát mới làm cho việc so sánh có ý nghĩa.**
