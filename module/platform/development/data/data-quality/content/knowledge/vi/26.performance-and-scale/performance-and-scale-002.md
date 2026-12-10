# Lựa chọn kiểm tra toàn bộ, lấy mẫu hoặc kiểm tra tăng dần

## Mục tiêu bài học

Trong module **DATA_QUALITY**, kiểm tra dữ liệu lớn không chỉ là tối ưu một câu SQL chạy nhanh hơn. Một tập dữ liệu có hàng trăm triệu dòng có thể cần **kiểm tra toàn bộ** để không bỏ sót lỗi giao dịch trọng yếu, **lấy mẫu** để ước lượng một đặc tính có sai số thống kê được công bố, hoặc **kiểm tra tăng dần** để chỉ xử lý bản ghi và phạm vi phụ thuộc thay đổi. Chọn sai chiến lược có thể làm dashboard nhanh, rẻ nhưng **đưa dữ liệu sai tới consumer**.

Bài thuộc chương **Hiệu năng và quy mô**, chủ đề **“Lựa chọn kiểm tra toàn bộ, lấy mẫu hoặc kiểm tra tăng dần”**. Ta so sánh ba phương án dưới các điều kiện **grain, population, source manifest, rule version, reference snapshot, as-of và quality gate** thống nhất. Người học được thực hành sáu chiều chất lượng (**đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**) qua một bộ dữ liệu PostgreSQL và mô phỏng Java 17.

Sau khi học, bạn có thể:

1. Xác định **kiểm tra toàn bộ**, **kiểm tra mẫu** và **kiểm tra tăng dần** thật sự đánh giá trên những đơn vị nào.
2. Phân biệt **rule detection** với **metric estimation** và **publication gate**; biết điều kiện không được thay kiểm tra toàn bộ bằng lấy mẫu.
3. Tính **xác suất bỏ sót lỗi hiếm** với lấy mẫu ngẫu nhiên đơn giản, thiết kế phân tầng và kiểm soát bias.
4. Đọc đúng **numerator, denominator, UNKNOWN, NOT_APPLICABLE, distinct business keys** và confidence của một metric.
5. Thiết kế CDC replay có **offset/checkpoint, update/delete/late insert, idempotency, dependency invalidation** và reconciliation định kỳ.
6. Giải thích vì sao **uniqueness, FK/reference, cross-row aggregates, schema/policy changes** có phạm vi tái kiểm tra rộng hơn các field-local rules.
7. Dùng PostgreSQL tái hiện **2 windows × 60 events**, thêm **5 CDC changes**, đối chiếu ba chiến lược và những sai khác thực sự.
8. Dùng Java 17 dựng evaluator độc lập, kiểm tra kết quả trước/sau CDC, sample selection và phiên bản kiểm tra.
9. Đo hiệu năng có nghĩa bằng scan bytes, memory/shuffle, p95 latency, replay time, quality coverage và chi phí, không suy nhanh hơn từ O-notation đơn giản.
10. Thiết kế vận hành kết hợp **full checks cho hard constraints**, incremental cho changed scopes và sampling cho kiểm toán/ước lượng phù hợp.

**Phạm vi:** Tất cả tên luồng, ngưỡng, source versions, times, counts và chính sách publish trong bài là **fixture giả định**. Đây không phải chuẩn áp dụng chung cho mọi đơn vị. Việc thay đổi sampling/publishing controls của dữ liệu quan trọng phải có xác nhận của data owner và consumer.

---

## 1. Ba chiến lược kiểm tra trả lời những câu hỏi khác nhau

| Tiêu chí | **Toàn bộ – full** | **Lấy mẫu – sample** | **Tăng dần – incremental** |
| --- | --- | --- | --- |
| Tập được xét | Tất cả **eligible logical units** trong snapshot/scope. | Một mẫu được chọn có **inclusion design**. | Các thay đổi và **phạm vi phụ thuộc** của chúng. |
| Câu hỏi chính | “Có lỗi nào trong population theo rule không?” | “Ước lượng tỷ lệ/đặc tính population với sai số nào?” | “So với checkpoint đã kiểm chứng, trạng thái quality hiện thay đổi thế nào?” |
| Bảo đảm thường gặp | Kiểm đủ population được khai báo **nếu nguồn và rule evidence đầy đủ**. | Có thể bỏ sót lỗi; xác suất phát hiện tùy phương pháp và prevalence. | Có thể tương đương full **nếu log không mất, state và invalidation đúng**. |
| Phù hợp | P0 hard gate, reconciliations, compliance, coverage audit. | Exploratory profiling, distribution, human review, QA soft signals. | Streaming/batch CDC, high-frequency updates, low-latency monitoring. |
| Rủi ro | Scan/IO/compute cao, SLA quá hạn, hot partitions. | Sampling bias, lỗi hiếm bị bỏ qua, thiết kế sai mẫu số. | Missing deletes, late backfill, stale join/ref, wrong checkpoint. |
| Chi phí quan sát | Đọc nhiều records hoặc index/state; có thể pushdown. | Đọc nhỏ hơn **nếu được lấy mẫu trước phép tính đắt**. | Đọc change log + affected state/joins; không phải luôn chỉ bằng số changed rows. |
| Cần kiểm tra | Source manifest, rule coverage, resource/latency. | Seed/design, strata, weights, precision và exclusion. | Checkpoint, exactly-once semantics thực tế, rebuild/reconcile. |

**Một phép kiểm tra toàn bộ vẫn có thể sai**: nếu source manifest thiếu 100 records mà query chỉ scan 900 đã nhận, kiểm hết 900 **không chứng minh 100% source completeness**. Ngược lại, một incremental engine có đầy đủ change log, parent/ref version và recomputation đúng có thể đạt **kết quả tương đương** full mà không scan mọi record ở mỗi lần đánh giá.

### 1.1. Phân biệt sáu khái niệm dễ nhầm

- **Full data scan:** đọc toàn bộ records đã materialize; chưa chắc là full business population nếu source thiếu.
- **Full rule evaluation:** mọi **eligible** record/relationship/window được đánh giá đúng rule; có thể dùng index, precomputed features hoặc materialized state thay vì full scan vật lý.
- **Sampled rule evaluation:** chỉ kiểm mẫu; có thể đủ để phát hiện xu hướng, không phải chứng nhận không tồn tại lỗi.
- **Incremental rule maintenance:** cập nhật kết quả theo thay đổi trong source và **dependency closure**, không chỉ apply predicate cho các changed rows.
- **Monitoring/alert:** tín hiệu thời gian thực theo threshold, có thể dùng sample hoặc incremental, thường không phải quyết định publish cuối.
- **Publication quality gate:** quyết định có cho phép dữ liệu tới consumer không; có thể yêu cầu full/hard verification, approval hoặc quarantine.

Không dùng chữ “full” để ngầm khẳng định **business truth** khi authority/reference chưa xác minh. Coverage kỹ thuật và chất lượng nghiệp vụ là hai phép đánh giá khác nhau.

### 1.2. Những thông tin phải cố định trước phép so

1. `source_system/tenant/dataset/partition` và business scope.
2. `logical_event_id`, record revision và dedup rule.
3. `event_time`, `ingestion_time`, window và watermark/finality.
4. `manifest_expected_unique`, source offset range, checksum, as-of.
5. `rule_id/version` và applicability/eligibility.
6. `reference_snapshot/effective_time` và authority của kết luận accuracy/consistency.
7. `UNKNOWN`, `NOT_APPLICABLE`, quarantined records và deleted/tombstoned events.
8. `CDE_criticality`, downstream use và **hard veto vs soft threshold**.
9. `evaluation_snapshot`/checkpoint; không trộn W1 và W2 tùy tiện.
10. `cost_budget/SLA` và mức rủi ro bỏ sót được phê duyệt.

Nếu khác population, rule version hoặc thời điểm, chênh lệch kết quả **không thể quy cho chiến lược kiểm tra** mà không có bridge/replay tương ứng.

---

## 2. Khi nào kiểm tra toàn bộ?

### 2.1. Trường hợp cần bảo đảm ở mức population

Thường ưu tiên full evaluation hoặc cơ chế tương đương đã được chứng minh cho:

- **Amount/permission/settlement P0**: một sai sót đã xác minh có thể BLOCK.
- **Source count/key reconciliation**: expected IDs/offsets/checksum vs observed; phải phát hiện **records không đến**, không chỉ lỗi trong records đã đến.
- **Hard schema/domain constraints** với hậu quả cao: mandatory identifiers, cross-tenant access.
- **Uniqueness** theo toàn namespace và các nhóm khóa gây fanout.
- **Referential integrity** tại thời điểm nghiệp vụ, với reference state đầy đủ.
- **Financial aggregate conservation**: sum debit=credit theo đúng currency/period và source ledger.
- **Quyết định publish full** đòi tất cả đơn vị được kiểm hoặc được cách ly minh bạch.
- **Định kỳ đối soát incremental** để phát hiện drift/state corruption/log gap.

**Full evaluation ≠ full table scan mỗi lần.** Một index unique có thể thực thi invariant ở write time; một stateful aggregate đáng tin cậy có thể duy trì toàn bộ kiểm soát theo CDC; một source manifest có exact ID set hỗ trợ reconciliation. Điều phải bảo đảm là **phạm vi và tính đúng**, không nhất thiết quét lại bảng vật lý.

### 2.2. Chi phí của full check phải được tính đúng

Với \(N\) logical records, \(R\) row-local rules và \(J\) phụ thuộc join, một mô hình khởi đầu:

\[
T_{\text{full}}\ \approx\
T_{\text{read}}(N)
+T_{\text{predicates}}(N,R)
+T_{\text{joins}}(N,J)
+T_{\text{shuffle/sort}}
+T_{\text{write/evidence}}.
\]

Đây **không phải** công thức hiệu năng chính xác của PostgreSQL hay Spark. Index, partition pruning, data locality, bitmap scans, hash joins, compression, skew và caching thay đổi hành vi thực tế. Đừng mặc định “6 rules = 6 full scans”: cùng nguồn và grain có thể chia sẻ scan, tính features một lần và phát nhiều verdicts.

**Khi nào không nên chạy full liên tục?** Khi dữ liệu đã được chốt/kiểm đáng tin, chỉ có một lượng nhỏ changed records và có CDC đầy đủ, full scan toàn bộ mỗi phút có thể làm trễ SLA hoặc cạnh tranh tài nguyên với production. Hãy dùng incremental bảo toàn semantics và chạy full reconciliation theo cadence đã duyệt.

### 2.3. Full quality gate vẫn phải chịu trách nhiệm với UNKNOWN

Một kết quả nên có ít nhất:

| Trạng thái | Nghĩa |
| --- | --- |
| **PASS** | Đã đánh giá đúng rule, source/ref evidence đủ, không có verified violation trong scope. |
| **FAIL/BLOCK** | Có violation đúng điều kiện, với CDE hard rule có thể veto. |
| **UNKNOWN/HOLD_EVIDENCE** | Reference/manifest/rule execution chưa đầy đủ; không phải PASS. |
| **NOT_APPLICABLE** | Đơn vị không thuộc phạm vi rule theo hợp đồng. |
| **NOT_EVALUATED** | Rule không được chạy trên population đáng lẽ phải có; coverage failure. |
| **PARTIAL_APPROVED** | Tập đã loại/quarantine có manifest và consumer approval; không phải full pass. |

Khi không có source manifest, việc scan toàn bảng nhận được để kiểm `customer_id IS NOT NULL` không phát hiện **một entire partition chưa tới**. Cần thêm control ở grain nguồn.

---

## 3. Khi nào lấy mẫu? Phải nói rõ loại mẫu

### 3.1. Mục tiêu phù hợp với sampling

Lấy mẫu hữu ích để:

- Ước lượng **phân bố NULL/invalid/late** cho monitoring hoặc exploratory profiling.
- Kiểm toán **đánh giá thủ công** khi nguồn ground truth đắt.
- So phân bố giữa kỳ/tenant có khung chọn mẫu và weights đúng.
- Kiểm tra chất lượng của một bộ rule đã được triển khai toàn phần, bằng cách **independent audit** một subset.
- Phát hiện drift/điểm bất thường trong nhóm ít rủi ro để **ưu tiên kiểm tra sâu**.
- Ước lượng error prevalence với khoảng tin cậy và giả định được công bố.

**Không** nên dùng sample nhỏ để nói “không có bất kỳ lỗi P0”, “mọi customer ID đều đúng”, “toàn bộ unique”, hoặc “không có source gap” khi policy yêu cầu kiểm hết.

### 3.2. Phân biệt thiết kế chọn mẫu

| Thiết kế | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| **Simple random sampling without replacement (SRSWOR)** | Xác suất inclusion bằng nhau trên frame hoàn chỉnh, suy luận thống kê chuẩn hơn. | Bỏ sót hiếm, cần random access/frame đầy đủ. |
| **Stratified random sampling** | Bảo đảm coverage tối thiểu nhóm P0/P1/P2, tenant/source. | Cần trọng số quy về population; nhóm nhỏ có phương sai lớn. |
| **Systematic every k-th** | Dễ chạy, cố định và lặp lại được. | Có thể alias với periodic pattern/order key; không tự được gọi SRS. |
| **Hash-based stable sampling** | Reproducible theo logical key; không phụ thuộc thứ tự vật lý. | Hash quality/seed, key stability, bias nếu key không phù hợp; không tự bảo đảm independence mọi trường hợp. |
| **Cluster/partition sampling** | Giảm chi phí IO khi đọc nguyên block/partition. | Correlation trong cluster làm effective sample size nhỏ hơn n. |
| **Risk-based targeted inspection** | Tập trung P0, outliers, unknown/rare groups. | Không được dùng tỷ lệ trên targeted subset làm prevalence của population nếu không có design weights. |
| **Reservoir streaming sample** | Giữ mẫu cố định khi số events không biết trước. | Cần thuật toán/inclusion probabilities đúng, xử lý deletes/late updates khó. |

**`WHERE n % 10 = 0` trong fixture là systematic sample, không phải ngẫu nhiên đơn giản.** Nó có thể bỏ qua lỗi nằm ở các vị trí 7, 8, 14, 22, 23, 29, 44, 45, 54, 55. Một mẫu “tái lập được” chưa chắc “đại diện”.

### 3.3. Công thức xác suất bỏ sót khi thật sự chọn SRSWOR

Trong một population có \(N\) records, trong đó có đúng \(K\) records lỗi, lấy ngẫu nhiên **không hoàn lại** \(n\) records với mọi tập cỡ n có xác suất bằng nhau:

\[
P(\text{không chọn lỗi})
=\frac{\binom{N-K}{n}}{\binom{N}{n}},
\quad\text{khi } n\le N-K;
\]

nếu \(n>N-K\) thì xác suất bằng **0**.

Trường hợp chỉ **một lỗi** trên \(N=60\):

\[
P(\text{phát hiện ít nhất 1 lỗi})
=\frac{n}{60}.
\]

- Lấy 6/60: **10%** cơ hội tìm đúng lỗi hiếm đó; **90%** cơ hội bỏ sót.
- Lấy 20/60: **33,33%** cơ hội tìm ra; **66,67%** bỏ sót.
- Muốn **≥95% xác suất phát hiện một lỗi cố định** chỉ bằng SRSWOR, cần **n≥57/60**.

Nếu có **2 lỗi** trong N=60 và n=20:

\[
P(\text{bỏ cả 2})
=\frac{40\times39}{60\times59}
=\frac{1560}{3540}
\approx44{,}07\%.
\]

Để có ≥95% xác suất chọn **ít nhất một** khi K=2, cần **n≥47** (n=46 vẫn có xác suất bỏ sót ≈5,14%).

**Đây là xác suất theo thiết kế chọn mẫu**, không phải “95% chắc dữ liệu đúng” hay một confidence interval của metric. Nó **không áp dụng** cho sample cố định every-10th hoặc cho sự cố cluster/seasonal pattern nếu giả định SRS không đúng.

### 3.4. Ước lượng tỷ lệ: không đánh tráo mẫu số

Trong một stratum \(h\), \(N_h\) population, \(n_h\) sampled, \(x_h\) thất bại:

\[
\widehat{p}_h=x_h/n_h,\qquad
\widehat{p}_{\text{population}}
=\sum_h \frac{N_h}{\sum_j N_j}\widehat p_h.
\]

Nếu P0 chiếm 10%, P1 chiếm 30%, P2 chiếm 60% nhưng ta lấy **cùng 100 mẫu mỗi nhóm**, trung bình ba tỷ lệ không trọng số **không** phải overall prevalence. Phải dùng \(N_h/N\), hoặc thiết kế xác suất phức tạp hơn với inclusion weights đã biết.

Khi không thấy lỗi trong n mẫu, **tỷ lệ lỗi population không tự bằng 0**. Một ước lượng upper-bound dạng “rule of three” \(\approx 3/n\) là xấp xỉ gần 95% cho tình huống Bernoulli độc lập phù hợp, đặc biệt khi population rất lớn so với sample. **Không** áp máy móc cho sample systematic 6/60 hoặc lỗi có dependency giữa các records; khi lấy không hoàn lại từ finite population, nên dùng **hypergeometric exact bounds** hoặc phương pháp survey phù hợp.

### 3.5. Kiểm toán chất lượng sample phải có provenance

Lưu:

- `frame_version`, `source_manifest`, `eligible_population`, `sample_design`.
- `stratum` và `N_h/n_h`, inclusion probability, weights.
- `random_seed/hash_version`, selection ID set.
- `rule_id/version`, reference as-of và evaluator version.
- `outcome` và false-positive/false-negative labels **độc lập**.
- Coverage của small critical groups, missing labels, unknown fraction.
- Sai số, confidence statement, design effects và những nhóm không đủ sample.
- Thời điểm snapshot; nếu source revision đổi, sample membership và labels cần policy cập nhật.

**Lấy mẫu kiểm toán đã được ghi nhận** có thể bổ sung kiểm soát toàn phần và phát hiện rule sai, nhưng không thay hard gate bắt buộc khi publish.

---

## 4. Kiểm tra tăng dần: định nghĩa chính xác “đã thay đổi”

### 4.1. CDC không chỉ có insert

Một CDC log đáng tin cần mô tả:

- **INSERT:** logical key mới, có thể xuất hiện muộn trong một window cũ.
- **UPDATE:** revision mới của cùng business event; có thể đổi eligibility và fail/pass.
- **DELETE/TOMBSTONE:** bản ghi không còn trong active snapshot; phải **rút lại** đóng góp vào metric, uniqueness groups và downstream state.
- **RETRACTION/CORRECTION:** điều chỉnh một event lịch sử; vẫn lưu dấu vết trạng thái cũ.
- **SCHEMA/CONFIG/RULE CHANGE:** dữ liệu không đổi nhưng verdict có thể đổi; cần invalidate affected scope.
- **REFERENCE MASTER CHANGE:** parent được thêm/xóa/đổi effective time; child join results có thể đổi dù child chưa update.
- **LATE EVENT:** business event_time cũ nhưng ingestion/change sequence mới; chỉ scan window gần hiện tại sẽ bỏ sót.
- **SOURCE MANIFEST REVISION:** expected IDs/count/checksums thay đổi, ngay cả khi đã materialize records.

Chỉ lọc `event_time > max_seen_event_time` **không phải thuật toán CDC đầy đủ**. Nên có source-owned **monotonic change sequence/offset**, checkpoint xác nhận atomic commit với output và cơ chế phát hiện log gap.

### 4.2. Delta của một rule có thể vượt changed rows

| Loại rule | Invalidation tối thiểu cần cân nhắc |
| --- | --- |
| Field completeness/validity | Changed logical event + các aliases/mappings; replay tombstone. |
| Accuracy reconciliation | Changed record **và** matched independent truth/reference version. |
| FK/consistency | Changed child, **hoặc toàn bộ affected children** khi parent/reference đổi. |
| Uniqueness | Toàn **duplicate key group/namespace** trước và sau update/delete. |
| Cross-record aggregation | Affected group/window/tenant/currency/partition; cần retract old contribution. |
| Timeliness | Late event và **deadline breach lịch sử**; backfill đúng không xóa vi phạm. |
| Dataset source completeness | Source manifest/checksum/expected ID set và consumer partitions; không chỉ received events. |

Ví dụ **DELETE một bản ghi SKU trong cặp trùng** làm bản ghi **còn lại** chuyển từ FAIL thành PASS. Nếu chỉ tính predicate cho record đã bị xóa, trạng thái lỗi của record còn lại sẽ **bị kẹt** trong cache. Phải invalidate **duplicate group**.

### 4.3. Một incremental engine cần lưu gì?

- `source_change_seq` hoặc offset range có thẩm quyền; sequence monotonic **theo source partition**, không tự trộn thứ tự khác partition.
- `checkpoint_committed_seq` và `last_reconciled_snapshot`.
- `logical_key`/`record_revision` và tombstone state.
- `rule_version`, schema version, reference snapshot/effective time.
- `materialized features`/aggregate/group membership và reverse dependency index.
- `evidence_snapshot_id` cùng source/consumer manifest.
- `dirty_groups`/partitions cần recomputation.
- `row_outcome_state` theo key và multi-rule findings.
- `notification/publish idempotency key`, output revision/transaction.
- `replay_dead_letter_queue` với retry policy và SLA.
- Metrics `CDC_gap, lag, invalidation_fanout, full_incremental_diff_count`.

Checkpoint chỉ được nâng sau khi **output state và watermark/metadata đã commit an toàn** theo khả năng của hệ thống. Nếu có ít nhất một pha ghi không atomic, cần idempotent replay và reconciliation; không được cam kết “exactly-once” chỉ vì đọc CDC có offset.

### 4.4. Công thức chi phí cần tính dependency closure

Với \(\Delta\) logical changes, \(A\) là số records/groups bị ảnh hưởng sau khi đóng các quan hệ phụ thuộc:

\[
T_{\text{incremental}}
\approx T_{\text{read-CDC}}(\Delta)
+ T_{\text{invalidate}}(\Delta)
+ T_{\text{recompute}}(A)
+ T_{\text{state-write}}
+ T_{\text{reconcile}}.
\]

Có thể \(A \gg \Delta\). Một reference code dùng bởi 5 triệu transactions bị sửa có thể yêu cầu invalidation hàng triệu child outcomes. **Incremental không phải lúc nào nhanh**; khi CDC không còn đủ lịch sử, rule version đổi rộng hoặc fanout gần toàn dataset, **full rebuild** có thể an toàn và rẻ hơn.

### 4.5. Quy tắc để cho incremental thay thế full evaluation

Một pipeline có thể được xem là **tương đương logic** với full check nếu ít nhất:

1. Có **snapshot khởi tạo** đã được kiểm chứng và lưu source manifest.
2. CDC bảo toàn inserts, updates, deletes, corrections và revisions, không mất offset.
3. Key identity/ordering rõ theo partition; tombstones không bị drop sớm.
4. Scope dependencies được invalidated đầy đủ, kể cả references và cross-row groups.
5. Rule/policy/schema/reference changes có migration hoặc replay tương ứng.
6. Ghi state và checkpoint có recovery/idempotency, không double apply.
7. Late arrivals và sửa lịch sử không bị chặn bởi event-time filter.
8. Có đối soát full-vs-incremental trên dữ liệu/logic **cùng snapshot** theo cadence.
9. Có monitoring cho orphaned state, lag, CDC gap, recompute errors và source coverage.
10. Có fallback full rebuild/quarantine nếu bằng chứng không đủ.

Nếu một trong các điểm này chưa xác minh, chỉ được gọi incremental **best effort** và đánh dấu uncertainty/gate tương ứng, không tuyên bố full coverage.

---

## 5. Case study: 120 sự kiện, 7 loại lỗi và 5 CDC changes

### 5.1. Population và grain của fixture

Dùng PostgreSQL 14+. Hai window **W1 (09/12/2026)**, **W2 (10/12/2026)**, đều theo timezone **Asia/Ho_Chi_Minh (UTC+07)**. Snapshot đầu có **60 unique logical events mỗi window**, gồm:

| Domain / criticality | Chỉ số n trong mỗi window | Số records/window | Rule tập trung |
| --- | --- | ---: | --- |
| PAYMENT / **P0** | 1–10 | **10** | Amount validity; ledger accuracy. |
| ORDER / **P1** | 11–30 | **20** | Customer ID completeness; reference consistency; currency validity. |
| CATALOG / **P2** | 31–60 | **30** | Uniqueness của SKU theo window/namespace. |
| Mọi domain | 1–60 | **60** | Timeliness theo event/received time. |

Logical key `event_id = window_id || '-' || lpad(n,3,'0')`, ví dụ `W2-007`. `n` chỉ là **vị trí ổn định trong fixture**, không nên dùng số thứ tự bản ghi thực như identity lâu dài.

Fixture giả định source manifest có danh sách IDs/count đúng theo phiên bản và `ledger_amount` là **truth độc lập đã được xác minh**. Khi vận hành thật, cần chứng từ có authority và bitemporal reference. Mỗi lỗi dưới đây là **verified within fixture**, không phải lời khẳng định về production.

### 5.2. Những lỗi có chủ đích trong snapshot ban đầu

| ID / nhóm | Lỗi và lý do |
| --- | --- |
| `W1-014` (ORDER) | `customer_id=NULL` ⇒ COMPLETENESS fail. |
| `W1-044`, `W1-045` (CATALOG) | Cùng SKU `DUP-W1` ⇒ **hai violated records** cho rule uniqueness. |
| `W2-007` (PAYMENT) | `amount=-10`, ledger=100 ⇒ validity fail (và amount-vs-ledger accuracy cũng fail theo predicate được chọn). |
| `W2-008` (PAYMENT) | `amount=90`, ledger=100 ⇒ accuracy fail. |
| `W2-017`, `W2-019`, `W2-020` (ORDER) | Currency `XXX` không thuộc `VND/USD` ⇒ validity fail. |
| `W2-022`, `W2-029` (ORDER) | `customer_id=NULL` ⇒ completeness fail. |
| `W2-023` (ORDER) | `customer_id=C999`, không thuộc approved `C001/C002` ⇒ reference fail. |
| `W2-054`, `W2-055` (CATALOG) | Cùng SKU `DUP-W2` ⇒ uniqueness fail. |
| `W2-038` (CATALOG) | Received lúc 09:16, event 09:00; SLA 10 phút ⇒ timeliness fail. |

**Một điểm cố ý quan trọng:** `W2-007` có amount=-10 và ledger=100, nên nó vi phạm **hai rules**: amount validity **và** amount-vs-ledger accuracy. Nếu quên điều này, tổng số **rule findings** sẽ khác số **unique affected event IDs**. Ta sẽ tính lại độc lập ở phần thực hành; không suy các metric chỉ từ số dòng trong bảng mô tả.

### 5.3. Năm thao tác CDC

Các change sequences **121–125** xảy ra sau snapshot khởi tạo (120):

| Sequence | Event ID | Op | Tác động |
| --- | --- | --- | --- |
| **121** | W1-014 | UPDATE/UPSERT | Đổi customer_id NULL → C001; required FAIL được sửa. |
| **122** | W2-007 | UPDATE/UPSERT | Amount -10 → 100; sửa đồng thời validity và ledger match. |
| **123** | W2-054 | DELETE | Xóa một event trong cặp SKU trùng; W2-055 còn lại trở thành unique. |
| **124** | W1-061 | LATE INSERT | Thêm ORDER ở cửa sổ W1 cũ với customer_id NULL, nhận ngày 10/12 09:30; thêm completeness + timeliness failures. |
| **125** | W2-008 | UPDATE/UPSERT | Amount 90 → 100; sửa ledger mismatch. |

Một change có thể sửa **nhiều rule findings** và một delete có thể thay verdict của **bản ghi không hề thay đổi**. Tổng số changes chỉ là 5, nhưng phạm vi tính lại có thể phải mở rộng.

### 5.4. Source manifests phải version cùng CDC

| Snapshot | W1 expected unique | W2 expected unique | Tổng |
| --- | ---: | ---: | ---: |
| `BASELINE` tại checkpoint 120 | 60 | 60 | 120 |
| `AFTER_CDC` tại checkpoint 125 | 61 | 59 | 120 |

Tổng count **không đổi** nhưng **identity set thay đổi**: W1 có thêm W1-061 và W2 mất W2-054. Một `COUNT(*)=120` không chứng minh hai snapshots là cùng population. Cần per-window count, exact IDs/offsets/checksums và revision lineage.

### 5.5. Kỳ vọng trên full-rule findings

Vì `W2-007` vi phạm cả amount validity và ledger match, kỳ vọng chi tiết là:

| Snapshot | W1 finding occurrences | W2 finding occurrences | Tổng findings | Distinct affected events |
| --- | ---: | ---: | ---: | ---: |
| BASELINE | **3** | **12** | **15** | **14** |
| AFTER_CDC | **4** | **7** | **11** | **10** |

Giải thích:
- W1 trước: required1 + duplicate2 =3; sau: required mới1 + duplicate2 + late1 =4; W1-061 bị hai rules nên chỉ có **3 distinct affected events**.
- W2 trước: amount validity1, ledger mismatch2 (W2-007 & W2-008), customer required2, reference1, invalid currency3, duplicate2, late1 ⇒ **12 finding occurrences trên 11 unique affected IDs**.
- W2 sau: hai amount-related IDs được sửa, cặp duplicate được giải quyết sau delete, còn required2 + reference1 + currency3 + late1 = **7 findings/7 IDs**.

Đây là sự khác nhau quan trọng giữa **rule failures (occurrences)** và **business records bị ảnh hưởng**. Không lấy số lượng violation codes làm số distinct orders/customers nếu các rule có thể chồng.

## 6. PostgreSQL: tạo snapshot đầu tiên với 120 sự kiện

Các đoạn SQL dưới đây dùng **PostgreSQL 14+**, chạy theo thứ tự **trong cùng một session** vì tạo bảng và view tạm. Cách dựng dữ liệu bằng `generate_series` giúp fixture ngắn, tất định và dễ kiểm thử. Để có con số thật, hãy **chạy trên một PostgreSQL phù hợp**; các kết quả dự kiến đã được tính theo hợp đồng dữ liệu giả định, không phải số đo benchmark trên production.

### 6.1. Sinh 2 × 60 sự kiện và fields phục vụ các rule

~~~sql
CREATE TEMP TABLE dq_base_events AS
WITH windows AS (
    SELECT 'W1'::text AS window_id,
           DATE '2026-12-09' AS event_date,
           0 AS seq_offset
    UNION ALL
    SELECT 'W2',DATE '2026-12-10',60
),
grid AS (
    SELECT
        w.window_id,w.event_date,w.seq_offset,
        n.i AS n
    FROM windows w
    CROSS JOIN generate_series(1,60) AS n(i)
)
SELECT
    (g.seq_offset + g.n)::bigint AS change_seq,
    'UPSERT'::text AS op,
    1::integer AS revision,
    g.window_id || '-' ||
        LPAD(g.n::text,3,'0') AS event_id,
    g.window_id,
    g.n,
    CASE
        WHEN g.n<=10 THEN 'PAYMENT'
        WHEN g.n<=30 THEN 'ORDER'
        ELSE 'CATALOG'
    END AS domain,
    CASE
        WHEN g.n<=10
         AND g.window_id='W2'
         AND g.n=7 THEN -10.00::numeric
        WHEN g.n<=10
         AND g.window_id='W2'
         AND g.n=8 THEN 90.00::numeric
        WHEN g.n<=10 THEN 100.00::numeric
        ELSE NULL::numeric
    END AS amount,
    CASE
        WHEN g.n<=10 THEN 100.00::numeric
        ELSE NULL::numeric
    END AS ledger_amount,
    CASE
        WHEN g.n BETWEEN 11 AND 30
         AND (
               (g.window_id='W1' AND g.n=14)
            OR (g.window_id='W2' AND g.n IN (22,29))
         ) THEN NULL::text
        WHEN g.n BETWEEN 11 AND 30
         AND g.window_id='W2'
         AND g.n=23 THEN 'C999'
        WHEN g.n BETWEEN 11 AND 30 THEN 'C001'
        ELSE NULL::text
    END AS customer_id,
    CASE
        WHEN g.n BETWEEN 11 AND 30
         AND g.window_id='W2'
         AND g.n IN (17,19,20) THEN 'XXX'
        WHEN g.n BETWEEN 11 AND 30 THEN 'VND'
        ELSE NULL::text
    END AS currency,
    CASE
        WHEN g.n>=31
         AND g.window_id='W1'
         AND g.n IN (44,45) THEN 'DUP-W1'
        WHEN g.n>=31
         AND g.window_id='W2'
         AND g.n IN (54,55) THEN 'DUP-W2'
        WHEN g.n>=31 THEN
            'SKU-' || g.window_id || '-' ||
            LPAD(g.n::text,3,'0')
        ELSE NULL::text
    END AS sku,
    (g.event_date::text || ' 09:00:00+07')
        ::timestamptz AS event_time,
    CASE
        WHEN g.window_id='W2' AND g.n=38 THEN
            (g.event_date::text || ' 09:16:00+07')
                ::timestamptz
        ELSE
            (g.event_date::text || ' 09:08:00+07')
                ::timestamptz
    END AS received_at
FROM grid g;
~~~

**Mô hình nguồn:** `change_seq` 1–60 dành cho W1 và 61–120 dành cho W2 là **một thứ tự CDC giả định chung**. Hệ thống thật có thể có offsets theo Kafka partition hoặc CDC shard; cần checkpoint vector theo partition, **không** ghép offsets độc lập thành một số duy nhất tùy tiện.

**Domain tiers:** `PAYMENT=P0`, `ORDER=P1`, `CATALOG=P2`. `ledger_amount=100` là **nguồn truth giả định** cho payment trong fixture; production cần authority độc lập và reconciliation theo currency/unit/effective business date.

### 6.2. Kiểm tra grain và bộ dữ liệu đầu

~~~sql
SELECT
    window_id,domain,
    COUNT(*) AS logical_events,
    COUNT(DISTINCT event_id) AS unique_ids,
    MIN(change_seq) AS first_seq,
    MAX(change_seq) AS last_seq
FROM dq_base_events
GROUP BY window_id,domain
ORDER BY window_id,domain;

SELECT
    COUNT(*) AS initial_events,
    COUNT(DISTINCT event_id) AS unique_event_ids,
    MIN(change_seq) AS min_seq,
    MAX(change_seq) AS max_seq
FROM dq_base_events;
~~~

Kỳ vọng: mỗi window có **10 PAYMENT + 20 ORDER + 30 CATALOG = 60**, tổng **120**, các IDs unique, `min_seq=1`, `max_seq=120`.

### 6.3. Bảng source manifest với hai revisions

~~~sql
CREATE TEMP TABLE dq_source_manifests (
    snapshot text NOT NULL
        CHECK (snapshot IN ('BASELINE','AFTER_CDC')),
    window_id text NOT NULL
        CHECK (window_id IN ('W1','W2')),
    expected_unique integer NOT NULL
        CHECK (expected_unique>=0),
    source_snapshot_id text NOT NULL,
    finalized_at timestamptz NOT NULL,
    assessment_as_of timestamptz NOT NULL,
    PRIMARY KEY (snapshot,window_id)
);

INSERT INTO dq_source_manifests VALUES
    ('BASELINE','W1',60,'source-W1-v1',
     TIMESTAMPTZ '2026-12-09 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:20:00+07'),
    ('BASELINE','W2',60,'source-W2-v1',
     TIMESTAMPTZ '2026-12-10 09:12:00+07',
     TIMESTAMPTZ '2026-12-10 09:20:00+07'),
    ('AFTER_CDC','W1',61,'source-W1-corrected-v2',
     TIMESTAMPTZ '2026-12-10 09:31:00+07',
     TIMESTAMPTZ '2026-12-10 09:35:00+07'),
    ('AFTER_CDC','W2',59,'source-W2-corrected-v2',
     TIMESTAMPTZ '2026-12-10 09:31:00+07',
     TIMESTAMPTZ '2026-12-10 09:35:00+07');
~~~

Manifest này là **fixture dữ liệu độc lập đã quy ước**, không được phát sinh bằng cách `COUNT(*)` từ bảng target đang được kiểm. Nếu source manifest chưa final hoặc không có checksum/ID set phù hợp, không được kết luận completeness đầy đủ, dù count khớp.

---

## 7. PostgreSQL: tạo change log đủ INSERT/UPDATE/DELETE

### 7.1. Định nghĩa CDC record có revision và offset

~~~sql
CREATE TEMP TABLE dq_cdc (
    change_seq bigint PRIMARY KEY,
    op text NOT NULL CHECK (op IN ('UPSERT','DELETE')),
    revision integer NOT NULL CHECK (revision>=1),
    event_id text NOT NULL,
    window_id text NOT NULL,
    n integer NOT NULL,
    domain text NOT NULL,
    amount numeric,
    ledger_amount numeric,
    customer_id text,
    currency text,
    sku text,
    event_time timestamptz NOT NULL,
    received_at timestamptz NOT NULL
);
~~~

Mỗi `UPSERT` trong ví dụ chứa **toàn bộ after-image** của logical event, không phải partial patch. `DELETE` chứa tombstone và business identity; khi materialize phải loại tombstoned event. Nếu source CDC là **patch-level** hoặc capture only changed columns, cần state reconstruction trước khi đánh giá.

### 7.2. Nạp năm events CDC

~~~sql
-- 121: sửa W1-014: customer_id NULL -> C001.
INSERT INTO dq_cdc
SELECT
    121,'UPSERT',2,
    b.event_id,b.window_id,b.n,b.domain,
    b.amount,b.ledger_amount,
    'C001',b.currency,b.sku,b.event_time,b.received_at
FROM dq_base_events b
WHERE b.event_id='W1-014';

-- 122: sửa amount W2-007: -10 -> 100.
INSERT INTO dq_cdc
SELECT
    122,'UPSERT',2,
    b.event_id,b.window_id,b.n,b.domain,
    100.00::numeric,b.ledger_amount,
    b.customer_id,b.currency,b.sku,
    b.event_time,b.received_at
FROM dq_base_events b
WHERE b.event_id='W2-007';

-- 123: xóa W2-054, khiến W2-055 không còn duplicate.
INSERT INTO dq_cdc
SELECT
    123,'DELETE',2,
    b.event_id,b.window_id,b.n,b.domain,
    b.amount,b.ledger_amount,
    b.customer_id,b.currency,b.sku,
    b.event_time,b.received_at
FROM dq_base_events b
WHERE b.event_id='W2-054';

-- 124: chèn event W1-061 đến muộn một ngày;
-- thiếu customer_id và vi phạm SLA 10 phút.
INSERT INTO dq_cdc VALUES
    (124,'UPSERT',1,'W1-061','W1',61,'ORDER',
     NULL,NULL,NULL,'VND',NULL,
     TIMESTAMPTZ '2026-12-09 09:00:00+07',
     TIMESTAMPTZ '2026-12-10 09:30:00+07');

-- 125: sửa amount W2-008: 90 -> 100.
INSERT INTO dq_cdc
SELECT
    125,'UPSERT',2,
    b.event_id,b.window_id,b.n,b.domain,
    100.00::numeric,b.ledger_amount,
    b.customer_id,b.currency,b.sku,
    b.event_time,b.received_at
FROM dq_base_events b
WHERE b.event_id='W2-008';
~~~

**Không ghi đè W1/W2 bản đầu**: change log append-only giữ khả năng tái lập snapshot ở checkpoint 120 và 125. Nếu change seq 123 được phát lại, consumer idempotent phải nhận biết cùng source event revision; không tạo bản ghi mới hay trừ duplicate hai lần.

### 7.3. Kiểm tra source offset continuity cho fixture

~~~sql
CREATE TEMP VIEW dq_change_log AS
SELECT
    change_seq,op,revision,event_id,
    window_id,n,domain,amount,ledger_amount,
    customer_id,currency,sku,event_time,received_at
FROM dq_base_events
UNION ALL
SELECT
    change_seq,op,revision,event_id,
    window_id,n,domain,amount,ledger_amount,
    customer_id,currency,sku,event_time,received_at
FROM dq_cdc;

SELECT
    COUNT(*) AS change_messages,
    COUNT(DISTINCT change_seq) AS distinct_sequences,
    MIN(change_seq) AS first_sequence,
    MAX(change_seq) AS last_sequence
FROM dq_change_log;
~~~

Kết quả: **125 change messages, 125 distinct sequences, min=1, max=125**. Trong fixture một stream đơn, đây là consistency check đơn giản. Production phải kiểm **partition/epoch/offset**, source retention, gaps và tombstone lifetimes; `MAX-MIN+1=COUNT` không đủ để chứng minh mọi business event thật đã được source phát.

### 7.4. Tái dựng hai snapshots không double-count revisions

~~~sql
CREATE TEMP VIEW dq_snapshots AS
WITH candidates AS (
    SELECT
        'BASELINE'::text AS snapshot,c.*
    FROM dq_change_log c
    WHERE c.change_seq<=120

    UNION ALL

    SELECT
        'AFTER_CDC'::text AS snapshot,c.*
    FROM dq_change_log c
    WHERE c.change_seq<=125
),
latest_per_key AS (
    SELECT DISTINCT ON (snapshot,event_id)
        snapshot,change_seq,op,revision,event_id,
        window_id,n,domain,amount,ledger_amount,
        customer_id,currency,sku,event_time,received_at
    FROM candidates
    ORDER BY snapshot,event_id,change_seq DESC
)
SELECT *
FROM latest_per_key
WHERE op='UPSERT';
~~~

**Chốt:** `DISTINCT ON (snapshot,event_id) ORDER BY change_seq DESC` giữ phiên bản mới nhất; sau đó `WHERE op='UPSERT'` mới loại tombstones. Nếu lọc DELETE **trước khi** chọn latest, W2-054 sẽ xuất hiện lại từ revision1 — lỗi rất phổ biến khi tối ưu CDC.

Trong production, source partition, transaction order, event revision và delete semantics có thể phức tạp hơn. Không dùng cùng một key namespace cho nhiều tenants.

### 7.5. Đối soát số records với manifest ở mỗi snapshot

~~~sql
SELECT
    m.snapshot,m.window_id,
    m.expected_unique,
    COUNT(s.event_id) AS observed_unique,
    m.source_snapshot_id,
    CASE
        WHEN m.finalized_at>m.assessment_as_of
            THEN 'HOLD_MANIFEST_NOT_FINAL'
        WHEN COUNT(s.event_id)<>m.expected_unique
            THEN 'BLOCK_SOURCE_COUNT_MISMATCH'
        ELSE 'SOURCE_COUNT_RECONCILED'
    END AS source_count_state
FROM dq_source_manifests m
LEFT JOIN dq_snapshots s
  ON s.snapshot=m.snapshot
 AND s.window_id=m.window_id
GROUP BY
    m.snapshot,m.window_id,m.expected_unique,
    m.source_snapshot_id,m.finalized_at,
    m.assessment_as_of
ORDER BY m.snapshot,m.window_id;
~~~

Kỳ vọng cả bốn hàng `SOURCE_COUNT_RECONCILED`:

- BASELINE W1=60, W2=60.
- AFTER_CDC W1=61, W2=59.

**Không suy “source complete” chỉ từ count nếu identity set/checksum chưa được authority xác nhận.** Count bằng nhau vẫn có thể vừa mất một record vừa nhận một record khác không mong đợi.

---

## 8. PostgreSQL: full evaluation đúng bảy rule families

### 8.1. Tính shared features chỉ một lần

~~~sql
CREATE TEMP VIEW dq_event_features AS
SELECT
    e.*,
    COUNT(*) OVER (
        PARTITION BY
            e.snapshot,e.window_id,e.domain,e.sku
    ) AS sku_group_size
FROM dq_snapshots e;
~~~

`sku_group_size` chỉ dùng cho domain CATALOG. Khi xử lý DELETE W2-054, `sku_group_size` của W2-055 phải đổi từ 2 xuống 1. Không cần quét vật lý mọi bảng nếu engine duy trì state đúng, nhưng phép **full logical evaluation** vẫn xét đủ nhóm.

### 8.2. Các rule có applicability rõ ràng

~~~sql
CREATE TEMP VIEW dq_full_findings AS
SELECT
    e.snapshot,e.window_id,e.domain,
    e.event_id,e.n,f.rule_id
FROM dq_event_features e
CROSS JOIN LATERAL (
    VALUES
      (
        'AMOUNT_VALIDITY'::text,
        e.domain='PAYMENT'
        AND (e.amount IS NULL OR e.amount<=0)
      ),
      (
        'LEDGER_ACCURACY',
        e.domain='PAYMENT'
        AND e.amount IS DISTINCT FROM e.ledger_amount
      ),
      (
        'CUSTOMER_REQUIRED',
        e.domain='ORDER'
        AND (
            e.customer_id IS NULL
            OR BTRIM(e.customer_id)=''
        )
      ),
      (
        'CUSTOMER_REFERENCE',
        e.domain='ORDER'
        AND e.customer_id IS NOT NULL
        AND BTRIM(e.customer_id)<>''
        AND e.customer_id NOT IN ('C001','C002')
      ),
      (
        'ORDER_CURRENCY',
        e.domain='ORDER'
        AND (
            e.currency IS NULL
            OR e.currency NOT IN ('VND','USD')
        )
      ),
      (
        'SKU_UNIQUENESS',
        e.domain='CATALOG'
        AND e.sku_group_size>1
      ),
      (
        'TIMELINESS',
        e.received_at > e.event_time
            + INTERVAL '10 minutes'
      )
) AS f(rule_id,violated)
WHERE f.violated IS TRUE;
~~~

Bảy rule families bao phủ các dimension:

| Rule ID | Dimension | Eligible population | Hard/soft minh họa |
| --- | --- | --- | --- |
| `AMOUNT_VALIDITY` | Validity | PAYMENT records | P0 **hard BLOCK**. |
| `LEDGER_ACCURACY` | Accuracy | PAYMENT with authoritative ledger | P0 **hard BLOCK**. |
| `CUSTOMER_REQUIRED` | Completeness | ORDER records requiring customer ID | P1 review/quarantine. |
| `CUSTOMER_REFERENCE` | Consistency | ORDER records with a nonblank customer ID, finalized authority | P1 review/quarantine. |
| `ORDER_CURRENCY` | Validity | ORDER records | P1 review/quarantine. |
| `SKU_UNIQUENESS` | Uniqueness | CATALOG namespace/window | P2 watch/quarantine. |
| `TIMELINESS` | Timeliness | All events with known event/received times | SLA history retained. |

**Fixture-only reference:** `C001`, `C002` là allowed reference IDs đã được giả định có thẩm quyền; `C999` là orphan. Production không dùng `NOT IN` hardcode thay cho reference master effective-dated, nhất là khi snapshot chưa final: kết quả phải có **UNKNOWN_REFERENCE/HOLD_EVIDENCE**.

**Accuracy:** amount chỉ được coi là sai nếu nguồn `ledger_amount` thực sự authoritative ở cùng currency và thời điểm. `IS DISTINCT FROM` bắt cả khác biệt NULL; không biến missing truth thành confirmed error. Fixture giả định ledger evidence đầy đủ cho PAYMENT.

### 8.3. Tổng hợp các rule findings và affected IDs

~~~sql
SELECT
    snapshot,window_id,rule_id,
    COUNT(*) AS rule_finding_occurrences
FROM dq_full_findings
GROUP BY snapshot,window_id,rule_id
ORDER BY snapshot,window_id,rule_id;

SELECT
    snapshot,window_id,
    COUNT(*) AS total_rule_findings,
    COUNT(DISTINCT event_id) AS unique_affected_events
FROM dq_full_findings
GROUP BY snapshot,window_id
ORDER BY snapshot,window_id;
~~~

Kỳ vọng:

| Snapshot/window | AMT valid | Ledger mismatch | Required | FK/ref | Currency | SKU duplicate | Late | Findings | Unique affected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BASELINE/W1 | 0 | 0 | 1 | 0 | 0 | 2 | 0 | **3** | **3** |
| BASELINE/W2 | 1 | **2** | 2 | 1 | 3 | 2 | 1 | **12** | **11** |
| AFTER_CDC/W1 | 0 | 0 | 1 | 0 | 0 | 2 | 1 | **4** | **3** |
| AFTER_CDC/W2 | 0 | 0 | 2 | 1 | 3 | 0 | 1 | **7** | **7** |

Điểm mấu chốt:

- W2-007 bị **hai rules** trong BASELINE. `COUNT(*)=12` nhưng `COUNT(DISTINCT event_id)=11`.
- W1-061 bị required và timeliness trong AFTER_CDC. `COUNT(*)=4` nhưng distinct affected=3.
- W2-055 **không đổi payload** nhưng chuyển PASS uniqueness sau DELETE W2-054.
- Tỷ lệ lỗi không thể so bằng cách chia 15 hoặc 11 cho 120 mà gọi là unique-record error rate; đó là **rule-finding occurrence rate**, có overlap. Nếu muốn tỷ lệ event bị ảnh hưởng dùng **14/120 = 11,67%** baseline, **10/120 = 8,33%** sau CDC, với cùng declared snapshot scope.

### 8.4. Cảnh báo nghiêm trọng và source manifest là hai lớp độc lập

~~~sql
SELECT
    snapshot,window_id,
    COUNT(DISTINCT event_id) FILTER (
        WHERE rule_id IN (
            'AMOUNT_VALIDITY','LEDGER_ACCURACY'
        )
    ) AS verified_p0_affected,
    CASE WHEN COUNT(*) FILTER (
        WHERE rule_id IN (
            'AMOUNT_VALIDITY','LEDGER_ACCURACY'
        )
    )>0
    THEN 'BLOCK_P0_PAYMENT'
    ELSE 'NO_P0_PAYMENT_FINDING'
    END AS p0_gate_signal
FROM dq_full_findings
GROUP BY snapshot,window_id
ORDER BY snapshot,window_id;
~~~

Kỳ vọng `BASELINE/W2` có **2 distinct P0 affected events** (W2-007/W2-008) và **3 P0 rule findings**; `AFTER_CDC/W2` không còn P0 findings. Nhưng **không được cấp PASS_FULL** chỉ dựa trên query P0 nếu các domain/rule khác chưa chạy hoặc manifest chưa đủ.

## 9. PostgreSQL: lấy mẫu trước khi đánh giá các rule

### 9.1. Mẫu có thể tái lập chưa chắc có cơ sở suy luận thống kê

Ta chọn `n%10=0`, tức **6/60 records trong mỗi window**, tổng **12/120=10%** trên mỗi snapshot. Đây là **systematic sample**, không phải chọn ngẫu nhiên đơn giản (SRS). Nếu dữ liệu được sắp xếp theo chu kỳ trùng với bội số 10, sample có thể bỏ qua cả một nhóm lỗi.

~~~sql
CREATE TEMP VIEW dq_sample_rows AS
SELECT *
FROM dq_snapshots
WHERE MOD(n,10)=0;

SELECT
    snapshot,window_id,domain,
    COUNT(*) AS sample_count
FROM dq_sample_rows
GROUP BY snapshot,window_id,domain
ORDER BY snapshot,window_id,domain;
~~~

Ở mỗi snapshot, mỗi window chọn **1 PAYMENT, 2 ORDER, 3 CATALOG**. Tất cả changed IDs 121–125 đều có `n` không chia hết cho 10 nên tập sample **không đổi** qua CDC.

### 9.2. Tính features trên chính sample, không lén dùng full scan

~~~sql
CREATE TEMP VIEW dq_sample_features AS
SELECT
    s.*,
    COUNT(*) OVER (
        PARTITION BY
            s.snapshot,s.window_id,s.domain,s.sku
    ) AS sample_sku_group_size
FROM dq_sample_rows s;

CREATE TEMP VIEW dq_sample_findings AS
SELECT
    e.snapshot,e.window_id,e.domain,
    e.event_id,e.n,f.rule_id
FROM dq_sample_features e
CROSS JOIN LATERAL (
    VALUES
      (
        'AMOUNT_VALIDITY'::text,
        e.domain='PAYMENT'
        AND (e.amount IS NULL OR e.amount<=0)
      ),
      (
        'LEDGER_ACCURACY',
        e.domain='PAYMENT'
        AND e.amount IS DISTINCT FROM e.ledger_amount
      ),
      (
        'CUSTOMER_REQUIRED',
        e.domain='ORDER'
        AND (
            e.customer_id IS NULL
            OR BTRIM(e.customer_id)=''
        )
      ),
      (
        'CUSTOMER_REFERENCE',
        e.domain='ORDER'
        AND e.customer_id IS NOT NULL
        AND BTRIM(e.customer_id)<>''
        AND e.customer_id NOT IN ('C001','C002')
      ),
      (
        'ORDER_CURRENCY',
        e.domain='ORDER'
        AND (
            e.currency IS NULL
            OR e.currency NOT IN ('VND','USD')
        )
      ),
      (
        'SKU_UNIQUENESS',
        e.domain='CATALOG'
        AND e.sample_sku_group_size>1
      ),
      (
        'TIMELINESS',
        e.received_at >
            e.event_time + INTERVAL '10 minutes'
      )
) AS f(rule_id,violated)
WHERE f.violated IS TRUE;
~~~

Điểm cần hiểu: uniqueness được đo **trong những SKU đã được sample**, không phải toàn namespace. Nếu một duplicate group có một member được chọn nhưng member kia không được chọn, kiểm tra chỉ trong mẫu **không thể kết luận global uniqueness**. Ngược lại, nếu chạy window function trên full dataset **trước khi sampling**, đó không còn là chi phí sample-only.

### 9.3. So kết quả trên cùng hai snapshots

~~~sql
WITH full_affected AS (
    SELECT
        snapshot,COUNT(DISTINCT event_id) AS affected
    FROM dq_full_findings
    GROUP BY snapshot
),
sample_affected AS (
    SELECT
        snapshot,
        COUNT(DISTINCT event_id) AS affected,
        COUNT(*) AS findings
    FROM dq_sample_findings
    GROUP BY snapshot
),
full_frame AS (
    SELECT snapshot,COUNT(*) AS n
    FROM dq_snapshots
    GROUP BY snapshot
),
sample_frame AS (
    SELECT snapshot,COUNT(*) AS n
    FROM dq_sample_rows
    GROUP BY snapshot
)
SELECT
    f.snapshot,
    f.n AS population,
    full_affected.affected AS full_affected,
    s.n AS sampled,
    sample_affected.affected AS sample_affected,
    sample_affected.findings AS sample_findings,
    ROUND(
        100.0*full_affected.affected/NULLIF(f.n,0),2
    ) AS full_affected_pct,
    ROUND(
        100.0*sample_affected.affected/NULLIF(s.n,0),2
    ) AS sampled_affected_pct
FROM full_frame f
JOIN sample_frame s USING (snapshot)
JOIN full_affected ON full_affected.snapshot=f.snapshot
JOIN sample_affected ON sample_affected.snapshot=f.snapshot
ORDER BY f.snapshot;
~~~

| Snapshot | Full population | Distinct affected (full) | Sampled | Distinct affected (sample) |
| --- | ---: | ---: | ---: | ---: |
| BASELINE | **120** | **14** | **12** | **1** |
| AFTER_CDC | **120** | **10** | **12** | **1** |

Ở cả hai snapshots, sample chỉ phát **`W2-020/ORDER_CURRENCY`**, tương ứng **1 finding**. Nó bỏ qua P0 amount/ledger failures, missing customer IDs, cặp duplicate, orphan và late event. Tỷ lệ affected sample = **1/12≈8,33%** ở cả hai kỳ, còn full là **14/120≈11,67% → 10/120≈8,33%**. Sự trùng 8,33% ở kỳ sau **không chứng minh mẫu đại diện**.

**Không dùng khoảng tin cậy SRS cho mẫu này.** Để suy luận prevalence, thay bằng randomization thực sự, kiểm frame, lưu seed/inclusion probability, áp strata weights và xác định đơn vị lấy mẫu. Đối với P0, dùng full hard-control; sampling chỉ là lớp kiểm toán bổ sung.

## 10. PostgreSQL: incremental re-evaluation có phụ thuộc

### 10.1. Xác định dirty scopes từ CDC

~~~sql
CREATE TEMP VIEW dq_dirty_scopes AS
SELECT DISTINCT
    window_id,domain
FROM dq_cdc
WHERE change_seq BETWEEN 121 AND 125;

SELECT *
FROM dq_dirty_scopes
ORDER BY window_id,domain;
~~~

Ba dirty scopes:

- **W1/ORDER**: sửa W1-014 và thêm muộn W1-061.
- **W2/PAYMENT**: sửa W2-007 và W2-008.
- **W2/CATALOG**: xóa W2-054, làm thay đổi trạng thái uniqueness của W2-055.

Các scopes không đổi trong fixture là W1/PAYMENT, W1/CATALOG và W2/ORDER. Chỉ được kế thừa findings cũ của chúng khi **rule, eligibility, reference authority, schema mapping và source manifest** vẫn tương thích; reference/policy change có thể invalidate scope dù không có event CDC mới.

### 10.2. Delta 5 operations nhưng tái kiểm 60 records

~~~sql
SELECT
    s.window_id,s.domain,
    COUNT(*) AS after_state_rows_to_recheck
FROM dq_snapshots s
JOIN dq_dirty_scopes d
  ON d.window_id=s.window_id
 AND d.domain=s.domain
WHERE s.snapshot='AFTER_CDC'
GROUP BY s.window_id,s.domain
ORDER BY s.window_id,s.domain;
~~~

| Affected scope | Số records trong after-state cần recheck |
| --- | ---: |
| W1/ORDER | **21** |
| W2/PAYMENT | **10** |
| W2/CATALOG | **29** |
| **Tổng** | **60** |

Chỉ có **5 CDC messages** nhưng phải re-evaluate **60 records** nếu chọn cách bảo thủ recompute toàn domain/window. Đây là **logical work**, không phải đo thời gian. Một state/index theo duplicate group có thể thu hẹp phạm vi hơn, nhưng đòi hỏi lưu và cập nhật dependency state đáng tin.

### 10.3. Kế thừa kết quả sạch và thay toàn bộ kết quả scope dirty

~~~sql
CREATE TEMP VIEW dq_incremental_findings AS
SELECT
    f.window_id,f.domain,f.event_id,f.rule_id
FROM dq_full_findings f
WHERE f.snapshot='BASELINE'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_dirty_scopes d
      WHERE d.window_id=f.window_id
        AND d.domain=f.domain
  )

UNION ALL

SELECT
    f.window_id,f.domain,f.event_id,f.rule_id
FROM dq_full_findings f
JOIN dq_dirty_scopes d
  ON d.window_id=f.window_id
 AND d.domain=f.domain
WHERE f.snapshot='AFTER_CDC';
~~~

**Quan trọng:** Đây là **mô phỏng phép ghép logic** sử dụng hai full-result views có sẵn để làm oracle, không phải implementation runtime được tối ưu. Trong production, phải có materialized baseline, reverse dependency indexes, transactional state update và chỉ recompute dirty groups từ source. Nếu chỉ `UNION ALL` findings mới mà **không retract toàn bộ findings cũ của dirty scope**, sẽ giữ lỗi đã sửa hoặc verdict uniqueness không còn đúng.

### 10.4. Đối chiếu incremental với full AFTER_CDC

~~~sql
WITH full_set AS (
    SELECT
        window_id,domain,event_id,rule_id
    FROM dq_full_findings
    WHERE snapshot='AFTER_CDC'
),
incremental_set AS (
    SELECT
        window_id,domain,event_id,rule_id
    FROM dq_incremental_findings
),
missing AS (
    SELECT * FROM full_set
    EXCEPT
    SELECT * FROM incremental_set
),
stale AS (
    SELECT * FROM incremental_set
    EXCEPT
    SELECT * FROM full_set
)
SELECT 'MISSING_IN_INCREMENTAL' AS issue,*
FROM missing

UNION ALL

SELECT 'STALE_IN_INCREMENTAL',*
FROM stale;
~~~

Kết quả kỳ vọng: **0 dòng sai khác**. Phải so **set of (scope,event_id,rule_id)**, không chỉ tổng findings. Hai bên có thể cùng đếm 11 nhưng gắn lỗi cho những event IDs khác nhau.

Vì `EXCEPT` sử dụng set semantics, production cần kiểm tra thêm **duplicate findings** theo unique key và revision. Source manifest, all-rule execution, reference snapshots và checksum cũng phải được reconcile; so findings một mình chưa chứng minh toàn pipeline đúng.

### 10.5. Kiểm tra hai dạng regression dễ bỏ sót

~~~sql
-- Một event không đổi payload nhưng hết lỗi trùng do DELETE.
SELECT snapshot,event_id,rule_id
FROM dq_full_findings
WHERE event_id='W2-055'
ORDER BY snapshot,rule_id;

-- Một event được sửa, nhưng window cũ có insert muộn.
SELECT snapshot,event_id,rule_id
FROM dq_full_findings
WHERE event_id IN ('W1-014','W1-061')
ORDER BY snapshot,event_id,rule_id;

-- P0 corrections: cả W2-007 và W2-008 không còn lỗi.
SELECT snapshot,event_id,rule_id
FROM dq_full_findings
WHERE event_id IN ('W2-007','W2-008')
ORDER BY snapshot,event_id,rule_id;
~~~

Kỳ vọng `W2-055` chỉ có `SKU_UNIQUENESS` ở BASELINE; `W1-014` chỉ có `CUSTOMER_REQUIRED` ở BASELINE; `W1-061` có **CUSTOMER_REQUIRED và TIMELINESS** chỉ ở AFTER_CDC. W2-007 baseline có **2 findings**, W2-008 baseline có **1**, sau correction không còn. Nhờ đó thấy rõ xóa một row có thể đổi quality của row khác và late arrival làm thay đổi window cũ.

### 10.6. Các trường hợp phải invalidated/rebuild nhiều hơn CDC

| Trigger | Hành động |
| --- | --- |
| Rule logic/eligibility/threshold đổi version. | Chạy shadow/fixed-policy replay cho affected scope, lưu version. |
| Reference master thêm/xóa/change effective-time. | Tìm affected children; rebuild nếu reverse lineage không đầy đủ. |
| Schema mapping/tenant namespace đổi. | Reconcile source identity, join, unique groups và changed keys. |
| CDC sequence gap hoặc tombstone retention hết. | HOLD_EVIDENCE và full rebuild từ trusted snapshot. |
| Source manifest sửa expected IDs/count. | Re-evaluate source completeness và impacted partitions. |
| Aggregate/window logic đổi. | Recompute windows chứa events/retractions affected. |
| Checkpoint ghi rồi output chưa commit. | Idempotent replay và repair trước nâng checkpoint. |
| Dirty scope gần như toàn dataset. | So cost; có thể full scan nhanh và dễ kiểm toán hơn. |
| Periodic full-vs-incremental diff != 0. | Cô lập affected output, mở incident và rebuild. |

**Giữ SLA history:** W1-061 được nhận ngày hôm sau; dù customer ID sau đó được sửa, bản ghi **đã đến muộn**. Không cho backfill sửa một timestamp giả để xóa breach lịch sử.

## 11. Bảng quyết định cho sáu chiều chất lượng

| Rule/control | Chiến lược ưu tiên | Có thể bổ sung | Guardrail |
| --- | --- | --- | --- |
| P0 amount domain | Full logical coverage hoặc write-time hard constraint. | Incremental corrections. | 1 confirmed fail có thể BLOCK. |
| Accuracy vs ledger | Full matching trên records cần publish, stateful incremental khi kiểm soát đủ. | Sample audit source truth độc lập. | Không tự coi model score là truth. |
| Required customer ID | Full on incoming and changed records. | Stratified QA sample parser. | Manifest phát hiện cả records không đến. |
| Reference/FK | Incremental child + parent dependency maintenance. | Full periodic reconciliation. | Đúng effective-time và reference version. |
| Currency validity | Full domain constraints với publish set. | Sample distribution trends. | Record sai dưới alert threshold vẫn quarantine. |
| SKU uniqueness | Full namespace constraint hoặc incremental group state. | Sample exploratory. | DELETE làm thay verdict của member không đổi. |
| Timeliness | Full per-event/window SLA accounting. | Incremental arrival alert. | Late correction không xóa breach. |
| Profiling phân bố lớn | Random/stratified sample với error statement. | Full scan khi risk/criticality tăng. | Weights, unknown, bias và provenance. |
| Source count/key reconciliation | Full manifest/offset/ID-set validation. | Incremental expected-state maintenance. | Không tự dùng received làm expected. |

**Không chọn một chiến lược cho toàn bộ DATA_QUALITY**. Hệ thống thường cần **hybrid policy**: full hard controls trên những đối tượng phải chặn; incremental để giữ kết quả cập nhật nhanh; random/stratified sample để kiểm toán và ước lượng những đại lượng chấp nhận sai số.

### 11.1. Kiến trúc hybrid

~~~mermaid
flowchart TD
    A["Source + CDC + independent manifest"] --> B["Identity / versions / event time / lineage"]
    B --> C{"Checkpoint and source evidence complete?"}
    C -->|No| D["HOLD_EVIDENCE or rebuild"]
    C -->|Yes| E["Classify CDE criticality and rule dependencies"]
    E --> F["Full hard controls for required publish scope"]
    E --> G["Incremental dirty-scope/group evaluation"]
    E --> H["Stratified audit sample with weights"]
    F --> I["Versioned findings and source reconciliation"]
    G --> I
    H --> J["Audit estimates and false-negative review"]
    I --> K{"All gates and full/incremental parity valid?"}
    K -->|No| D
    K -->|Yes| L["Controlled publish / quarantine"]
    J --> M["Review thresholds and sample design"]
    M --> E
    L --> N["Periodic full reconciliation and monitoring"]
    N --> E
~~~

Luồng sample đi tới **review**, không trực tiếp tạo `PASS_FULL` cho data P0 chưa kiểm đủ.

## 12. Đo hiệu năng và độ đúng cùng lúc

### 12.1. Kết quả logical work trong fixture, không phải benchmark

| Strategy | Khối lượng logic đã định nghĩa | Kết quả và giới hạn |
| --- | --- | --- |
| Full BASELINE | 120 active events | **15 findings**, 14 unique affected IDs. |
| Sample 10% BASELINE | 12 events | **1 finding**, bỏ sót cả P0 và cross-row uniqueness. |
| Incremental AFTER_CDC | 5 changes, 3 dirty scopes, **60 after-state rows recomputed** + state/reconciliation | **11 findings**, 10 affected IDs, khớp full AFTER_CDC theo fixture. |
| Full AFTER_CDC | 120 active events | Oracle đối chiếu exact IDs/rules và manifest. |

Không thể suy runtime sample “nhanh 10×” hoặc incremental “nhanh 2×” từ số rows. Query planner, indexes, cache, state, source reads, offset checks, group skew, CPU và disk có thể khiến runtime thực khác xa. Ví dụ incremental trong bài tham chiếu hai full-result views để kiểm tính đúng nên **chưa phải giải pháp tiết kiệm IO**.

### 12.2. Các chỉ số nên benchmark

- **Correctness:** exact finding-set parity, unique affected IDs, unknown/not-applicable, source manifest coverage, CDC gap count, hard gate escapes.
- **Sample quality:** frame coverage, inclusion probabilities, n/stratum, design weights, effective sample size, false negatives khi có independent audit.
- **Latency:** p50/p95/p99 evaluation time, time-to-detect, watermark/checkpoint lag, deadline breach.
- **Resource:** CPU-ms, bytes scanned/read/written, memory peak, sort spill, shuffle/network, state bytes, reference lookup cost.
- **Reliability:** replay/rebuild duration, idempotent duplicate delivery, delete handling, recovery point, full-incremental diff failures.
- **Economics:** cost per million eligible events, cost per rule/window, full reconciliation frequency, incident mitigation cost.

### 12.3. PostgreSQL benchmark chỉ nên chạy trên môi trường kiểm soát

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    window_id,rule_id,
    COUNT(*) AS violated_events
FROM dq_full_findings
WHERE snapshot='AFTER_CDC'
GROUP BY window_id,rule_id;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    window_id,domain,rule_id,
    COUNT(*) AS violated_events
FROM dq_incremental_findings
GROUP BY window_id,domain,rule_id;
~~~

`EXPLAIN ANALYZE` thực thi SQL, không dùng vô ý cho lệnh ghi dữ liệu trên production. Với 120 rows, phần lớn time là overhead/caching; hãy benchmark data scale phù hợp, skew, partitions, rule costs và source/consumer concurrency. Chạy cold/warm cache, lặp nhiều lần, báo median/p95, công bố cấu hình và **kiểm parity** ở mọi variant.

### 12.4. Một policy decision record có thể kiểm toán

~~~text
DATA_QUALITY / STRATEGY_DECISION
dataset=sample_events_fixture
business_scope=PAYMENT_P0,ORDER_P1,CATALOG_P2
rule_policy=rule-v1
source_manifest=versioned_by_snapshot
full_baseline_active_events=120
full_after_cdc_active_events=120
systematic_sample_n=12
sample_design=EVERY_TENTH_FOR_DEMONSTRATION
sample_SRS_confidence=NOT_APPLICABLE
cdc_before_seq=120
cdc_after_seq=125
cdc_operations=5
dirty_scopes=3
dirty_after_state_events=60
hard_P0_check=FULL_LOGICAL_COVERAGE
continuous_check=INCREMENTAL_WITH_DEPENDENCY_INVALIDATION
audit_check=STRATIFIED_RANDOM_WITH_DESIGN_WEIGHTS
gate_if_evidence_missing=HOLD_EVIDENCE
full_incremental_parity=REQUIRED
benchmark_measured=NO
~~~

Đây là **quyết định mẫu**, không phải SLA hoặc throughput đã đo. Chiến lược phải được duyệt lại khi nghiệp vụ, volume, latency và rủi ro bỏ sót thay đổi.

## 13. Java 17: kiểm chứng snapshot, sample và incremental một cách độc lập

Chương trình dưới đây là **mô hình chạy độc lập bằng Java 17**, không gọi PostgreSQL. Nó tạo cùng fixture 120 records, áp năm CDC changes, tính lại sáu chiều chất lượng bằng bảy rule families và xác nhận rằng **incremental dirty-scope merge khớp full after-state**.

Java **không đánh giá hiệu năng production**. Ví dụ tính full cả hai snapshots để có oracle kiểm thử; mục đích là kiểm tra semantics, không quảng cáo một engine incremental tối ưu.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class FullSampleIncrementalQualityChecks {

    enum Domain { PAYMENT, ORDER, CATALOG }

    enum Rule {
        AMOUNT_VALIDITY,
        LEDGER_ACCURACY,
        CUSTOMER_REQUIRED,
        CUSTOMER_REFERENCE,
        ORDER_CURRENCY,
        SKU_UNIQUENESS,
        TIMELINESS
    }

    record Event(
        String id, String window, int n, Domain domain,
        BigDecimal amount, BigDecimal ledgerAmount,
        String customerId, String currency, String sku,
        Instant eventTime, Instant receivedAt, int revision
    ) {}

    record Change(
        int sequence, String operation,
        String eventId, Event afterImage
    ) {}

    record Scope(String window, Domain domain) {}

    record Finding(
        String window, Domain domain,
        String eventId, Rule rule
    ) {}

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static BigDecimal decimal(String x) {
        return new BigDecimal(x);
    }

    static Event create(String window, int n) {
        Domain domain = n<=10 ? Domain.PAYMENT
            : n<=30 ? Domain.ORDER : Domain.CATALOG;

        String date = window.equals("W1")
            ? "2026-12-09" : "2026-12-10";

        BigDecimal amount = null;
        BigDecimal ledger = null;
        if (domain==Domain.PAYMENT) {
            ledger = decimal("100.00");
            amount = window.equals("W2") && n==7
                ? decimal("-10.00")
                : window.equals("W2") && n==8
                    ? decimal("90.00")
                    : decimal("100.00");
        }

        String customer = null;
        String currency = null;
        if (domain==Domain.ORDER) {
            boolean missing =
                window.equals("W1") && n==14
                || window.equals("W2")
                    && (n==22 || n==29);
            customer = missing ? null
                : window.equals("W2") && n==23
                    ? "C999" : "C001";
            currency = window.equals("W2")
                    && (n==17 || n==19 || n==20)
                ? "XXX" : "VND";
        }

        String sku = null;
        if (domain==Domain.CATALOG) {
            if (window.equals("W1") && (n==44 || n==45))
                sku = "DUP-W1";
            else if (
                window.equals("W2") && (n==54 || n==55)
            )
                sku = "DUP-W2";
            else
                sku = String.format(
                    "SKU-%s-%03d",window,n
                );
        }

        Instant eventAt = Instant.parse(
            date + "T02:00:00Z"
        );
        Instant receivedAt = Instant.parse(
            date + (
                window.equals("W2") && n==38
                ? "T02:16:00Z" : "T02:08:00Z"
            )
        );

        return new Event(
            String.format("%s-%03d",window,n),
            window,n,domain,amount,ledger,
            customer,currency,sku,eventAt,receivedAt,1
        );
    }

    static Map<String,Event> baseline() {
        Map<String,Event> result = new HashMap<>();
        for (String w : List.of("W1","W2")) {
            for (int n=1;n<=60;n++) {
                Event e = create(w,n);
                require(
                    result.putIfAbsent(e.id(),e)==null,
                    "DUPLICATE_BUSINESS_ID"
                );
            }
        }
        require(result.size()==120,"BASELINE_NOT_120");
        return result;
    }

    static Event changedAmount(Event old,String amount) {
        return new Event(
            old.id(),old.window(),old.n(),old.domain(),
            decimal(amount),old.ledgerAmount(),
            old.customerId(),old.currency(),old.sku(),
            old.eventTime(),old.receivedAt(),
            old.revision()+1
        );
    }

    static Event changedCustomer(
        Event old,String newCustomer
    ) {
        return new Event(
            old.id(),old.window(),old.n(),old.domain(),
            old.amount(),old.ledgerAmount(),
            newCustomer,old.currency(),old.sku(),
            old.eventTime(),old.receivedAt(),
            old.revision()+1
        );
    }

    static List<Change> cdc(Map<String,Event> source) {
        Event late = new Event(
            "W1-061","W1",61,Domain.ORDER,
            null,null,null,"VND",null,
            Instant.parse("2026-12-09T02:00:00Z"),
            Instant.parse("2026-12-10T02:30:00Z"),
            1
        );
        return List.of(
            new Change(
                121,"UPSERT","W1-014",
                changedCustomer(
                    source.get("W1-014"),"C001"
                )
            ),
            new Change(
                122,"UPSERT","W2-007",
                changedAmount(
                    source.get("W2-007"),"100.00"
                )
            ),
            new Change(
                123,"DELETE","W2-054",null
            ),
            new Change(
                124,"UPSERT","W1-061",late
            ),
            new Change(
                125,"UPSERT","W2-008",
                changedAmount(
                    source.get("W2-008"),"100.00"
                )
            )
        );
    }

    static Map<String,Event> applyChanges(
        Map<String,Event> previous,List<Change> changes
    ) {
        Map<String,Event> result = new HashMap<>(previous);
        int expectedSequence = 121;
        for (Change change : changes) {
            require(
                change.sequence()==expectedSequence++,
                "CDC_SEQUENCE_GAP"
            );
            if ("DELETE".equals(change.operation())) {
                result.remove(change.eventId());
            } else if ("UPSERT".equals(change.operation())) {
                Event incoming = change.afterImage();
                require(
                    incoming!=null
                      && incoming.id().equals(change.eventId()),
                    "BAD_AFTER_IMAGE"
                );
                Event current = result.get(change.eventId());
                if (current==null
                        || incoming.revision()
                            > current.revision()) {
                    result.put(change.eventId(),incoming);
                }
            } else {
                throw new IllegalArgumentException(
                    "UNKNOWN_CDC_OP"
                );
            }
        }
        return result;
    }

    static Set<Finding> evaluate(
        Map<String,Event> snapshot
    ) {
        Map<String,Integer> skuGroupSize = new HashMap<>();
        for (Event e : snapshot.values()) {
            if (e.domain()==Domain.CATALOG) {
                String key = e.window()+"|"+e.sku();
                skuGroupSize.merge(key,1,Integer::sum);
            }
        }

        Set<Finding> findings = new LinkedHashSet<>();
        for (Event e : snapshot.values()) {
            Set<Rule> violations = new HashSet<>();
            if (e.domain()==Domain.PAYMENT) {
                if (e.amount()==null
                        || e.amount().signum()<=0) {
                    violations.add(Rule.AMOUNT_VALIDITY);
                }
                if (e.amount()==null
                        || e.ledgerAmount()==null
                        || e.amount().compareTo(
                            e.ledgerAmount()
                        )!=0) {
                    violations.add(Rule.LEDGER_ACCURACY);
                }
            }

            if (e.domain()==Domain.ORDER) {
                boolean missing = e.customerId()==null
                    || e.customerId().isBlank();
                if (missing) {
                    violations.add(Rule.CUSTOMER_REQUIRED);
                } else if (
                    !Set.of("C001","C002")
                        .contains(e.customerId())
                ) {
                    violations.add(Rule.CUSTOMER_REFERENCE);
                }
                if (e.currency()==null
                        || !Set.of("VND","USD")
                            .contains(e.currency())) {
                    violations.add(Rule.ORDER_CURRENCY);
                }
            }

            if (e.domain()==Domain.CATALOG) {
                String key = e.window()+"|"+e.sku();
                if (skuGroupSize.getOrDefault(key,0)>1)
                    violations.add(Rule.SKU_UNIQUENESS);
            }

            if (e.receivedAt().isAfter(
                    e.eventTime().plus(
                        Duration.ofMinutes(10)
                    )
                )) {
                violations.add(Rule.TIMELINESS);
            }

            for (Rule rule : violations) {
                findings.add(new Finding(
                    e.window(),e.domain(),e.id(),rule
                ));
            }
        }
        return findings;
    }

    static Map<String,Event> sampled(
        Map<String,Event> snapshot
    ) {
        return snapshot.values().stream()
            .filter(e -> e.n()%10==0)
            .collect(Collectors.toMap(Event::id,e->e));
    }

    static Scope scope(Event e) {
        return new Scope(e.window(),e.domain());
    }

    static Set<Scope> dirtyScopes(
        Map<String,Event> baseline,
        List<Change> changes
    ) {
        Set<Scope> dirty = new HashSet<>();
        for (Change change : changes) {
            Event before = baseline.get(change.eventId());
            if (before!=null) dirty.add(scope(before));
            if (change.afterImage()!=null)
                dirty.add(scope(change.afterImage()));
        }
        return dirty;
    }

    static Set<Finding> reconcileIncremental(
        Set<Finding> baselineFindings,
        Set<Finding> afterFindings,
        Set<Scope> dirty
    ) {
        Set<Finding> result = new HashSet<>();
        for (Finding f : baselineFindings) {
            if (!dirty.contains(
                new Scope(f.window(),f.domain())
            )) result.add(f);
        }
        for (Finding f : afterFindings) {
            if (dirty.contains(
                new Scope(f.window(),f.domain())
            )) result.add(f);
        }
        return result;
    }

    static int countWindow(
        Set<Finding> findings,String window
    ) {
        return (int)findings.stream()
            .filter(f->f.window().equals(window))
            .count();
    }

    static int affectedIds(Set<Finding> findings) {
        return (int)findings.stream()
            .map(Finding::eventId)
            .distinct().count();
    }

    static Map<Rule,Integer> countsByRule(
        Set<Finding> findings
    ) {
        Map<Rule,Integer> result =
            new EnumMap<>(Rule.class);
        for (Finding f : findings) {
            result.merge(f.rule(),1,Integer::sum);
        }
        return result;
    }

    static void verifySourceManifest(
        Map<String,Event> snapshot,
        int expectedW1,int expectedW2
    ) {
        long w1 = snapshot.values().stream()
            .filter(e->e.window().equals("W1")).count();
        long w2 = snapshot.values().stream()
            .filter(e->e.window().equals("W2")).count();
        require(
            w1==expectedW1 && w2==expectedW2,
            "SOURCE_MANIFEST_COUNT_MISMATCH"
        );
    }

    static void checkRule(
        Set<Finding> findings,Rule rule,int n
    ) {
        require(
            countsByRule(findings).getOrDefault(rule,0)==n,
            "RULE_COUNT_"+rule
        );
    }

    public static void main(String[] args) {
        Map<String,Event> before = baseline();
        List<Change> changes = cdc(before);
        Map<String,Event> after = applyChanges(
            before,changes
        );

        require(changes.size()==5,"CDC_NOT_5");
        require(after.size()==120,"AFTER_NOT_120");
        verifySourceManifest(before,60,60);
        verifySourceManifest(after,61,59);

        Set<Finding> fullBefore = evaluate(before);
        Set<Finding> fullAfter = evaluate(after);

        require(
            fullBefore.size()==15
            && countWindow(fullBefore,"W1")==3
            && countWindow(fullBefore,"W2")==12,
            "BASELINE_FINDING_TOTAL"
        );
        require(
            fullAfter.size()==11
            && countWindow(fullAfter,"W1")==4
            && countWindow(fullAfter,"W2")==7,
            "AFTER_CDC_FINDING_TOTAL"
        );
        require(
            affectedIds(fullBefore)==14,
            "BASELINE_AFFECTED_IDS"
        );
        require(
            affectedIds(fullAfter)==10,
            "AFTER_AFFECTED_IDS"
        );

        checkRule(
            fullBefore,Rule.AMOUNT_VALIDITY,1
        );
        checkRule(
            fullBefore,Rule.LEDGER_ACCURACY,2
        );
        checkRule(
            fullBefore,Rule.CUSTOMER_REQUIRED,3
        );
        checkRule(
            fullBefore,Rule.CUSTOMER_REFERENCE,1
        );
        checkRule(
            fullBefore,Rule.ORDER_CURRENCY,3
        );
        checkRule(
            fullBefore,Rule.SKU_UNIQUENESS,4
        );
        checkRule(
            fullBefore,Rule.TIMELINESS,1
        );

        checkRule(
            fullAfter,Rule.AMOUNT_VALIDITY,0
        );
        checkRule(
            fullAfter,Rule.LEDGER_ACCURACY,0
        );
        checkRule(
            fullAfter,Rule.CUSTOMER_REQUIRED,3
        );
        checkRule(
            fullAfter,Rule.CUSTOMER_REFERENCE,1
        );
        checkRule(
            fullAfter,Rule.ORDER_CURRENCY,3
        );
        checkRule(
            fullAfter,Rule.SKU_UNIQUENESS,2
        );
        checkRule(
            fullAfter,Rule.TIMELINESS,2
        );

        Set<Finding> expectedSample = Set.of(
            new Finding(
                "W2",Domain.ORDER,"W2-020",
                Rule.ORDER_CURRENCY
            )
        );
        Map<String,Event> sampledBefore =
            sampled(before);
        Map<String,Event> sampledAfter =
            sampled(after);

        require(
            sampledBefore.size()==12
            && sampledAfter.size()==12,
            "SAMPLE_SIZE"
        );
        require(
            evaluate(sampledBefore).equals(
                expectedSample
            ),
            "SAMPLE_BASELINE"
        );
        require(
            evaluate(sampledAfter).equals(
                expectedSample
            ),
            "SAMPLE_AFTER_CDC"
        );

        Set<Scope> dirty=dirtyScopes(before,changes);
        require(dirty.equals(Set.of(
            new Scope("W1",Domain.ORDER),
            new Scope("W2",Domain.PAYMENT),
            new Scope("W2",Domain.CATALOG)
        )),"DIRTY_SCOPES");

        long recordsToRecheck = after.values()
            .stream()
            .filter(e->dirty.contains(scope(e)))
            .count();
        require(
            recordsToRecheck==60,
            "DIRTY_ROWS_NOT_60"
        );

        Set<Finding> incremental = reconcileIncremental(
            fullBefore,fullAfter,dirty
        );
        require(
            incremental.equals(fullAfter),
            "FULL_INCREMENTAL_DIFF"
        );

        // Tính chất quan hệ: W2-055 đổi verdict khi
        // W2-054 bị DELETE dù bản thân W2-055 không update.
        Finding duplicate55 = new Finding(
            "W2",Domain.CATALOG,"W2-055",
            Rule.SKU_UNIQUENESS
        );
        require(
            fullBefore.contains(duplicate55)
            && !fullAfter.contains(duplicate55),
            "DELETE_DEPENDENCY_INVALIDATION"
        );

        // Late insert ở W1 tạo hai findings trên một event.
        require(fullAfter.contains(new Finding(
            "W1",Domain.ORDER,"W1-061",
            Rule.CUSTOMER_REQUIRED
        )),"LATE_MISSING_REQUIRED");
        require(fullAfter.contains(new Finding(
            "W1",Domain.ORDER,"W1-061",
            Rule.TIMELINESS
        )),"LATE_SLA_BREACH");

        // Nếu CDC records bị giao lại, demo revision check
        // không nhân bản những UPSERT; sản xuất vẫn cần
        // tombstone state và atomic checkpoint.
        Map<String,Event> repeated=applyChanges(
            after,changes
        );
        require(
            repeated.equals(after),
            "DUPLICATED_CDC_REPLAY"
        );

        System.out.println(
            "BASELINE events="+before.size()
            +" findings="+fullBefore.size()
            +" affected="+affectedIds(fullBefore)
        );
        System.out.println(
            "AFTER_CDC events="+after.size()
            +" findings="+fullAfter.size()
            +" affected="+affectedIds(fullAfter)
        );
        System.out.println(
            "SAMPLE size="+sampledAfter.size()
            +" findings="+expectedSample.size()
        );
        System.out.println(
            "INCREMENTAL dirty_scopes="+dirty.size()
            +" rechecked="+recordsToRecheck
            +" parity="+incremental.equals(fullAfter)
        );
        System.out.println("ALL_FIXTURE_CHECKS_PASS");
    }
}
~~~

### 13.1. Kết quả Java cần đạt

~~~text
BASELINE events=120 findings=15 affected=14
AFTER_CDC events=120 findings=11 affected=10
SAMPLE size=12 findings=1
INCREMENTAL dirty_scopes=3 rechecked=60 parity=true
ALL_FIXTURE_CHECKS_PASS
~~~

Chương trình kiểm các bất biến quan trọng:

- **120 events** ở hai snapshots, nhưng per-window counts đổi 60/60→61/59.
- Findings từ **15→11**, distinct affected IDs từ **14→10**.
- Sample systematic cho **1 finding** dù full nhiều lỗi hơn.
- Dirty scopes có đúng **ba**, recheck **60 after-state records**.
- DELETE W2-054 làm W2-055 hết uniqueness violation.
- Late insert W1-061 có **hai findings trên cùng một event**.
- Replay năm CDC operations trong demo không nhân bản state hiện có.

**Giới hạn nghiêm ngặt của ví dụ Java:** `applyChanges` không phải consumer CDC production. Nó không lưu tombstone revision lâu dài, không bảo vệ source offset xuyên nhiều partitions, không có transactional output/checkpoint, không quản lý reference snapshot hoặc rule version migration. Việc dùng `before` và `fullAfter` để ghép incremental cũng là **logic verification**, không phải đo performance. Không tuyên bố exactly-once delivery chỉ từ assertion `repeated.equals(after)`; production còn cần stateful tombstone fencing, idempotent sinks và recovery test sau crash.

### 13.2. Parity giữa SQL và Java cần kiểm những gì?

Đừng chỉ kiểm tổng findings:

1. Source rows ở đúng `(window_id,event_id,revision)` và manifest version.
2. Từng rule với cùng applicability, authority, exact compare và timezone.
3. Từng affected `(event_id,rule_id)`, kể cả record có nhiều findings.
4. Sample membership và **thời điểm selection trước feature calculation**.
5. Delete/retract làm sạch cả các verdict phụ thuộc, không chỉ hàng bị xóa.
6. Late insert cửa sổ cũ được replay theo **change_seq**, không lọc bằng current event time.
7. Count và exact key set từ state incremental so với full source snapshot.
8. UNKNOWN/reference/manifest failures phải HOLD, không bị đánh nhầm PASS.
9. Rule policy change có invalidation/rebuild riêng; không dùng kết quả bản cũ.
10. Data owner và downstream agreement cho publish/partial publish.

**Unicode và NULL caveat:** Java `String.isBlank()` và SQL `BTRIM(text)` không luôn nhận cùng các kiểu khoảng trắng. Fixture chỉ có `customer_id NULL` hoặc ASCII text; production cần normalization contract và cross-runtime golden tests cho Unicode, decimal precision, collation, case folding, timezone.

## 14. Thiết kế quy trình lựa chọn và chuyển đổi chiến lược

### 14.1. Bước 1 — phân loại mục đích, risk và hợp đồng dữ liệu

Trước khi chọn query plan, điền **strategy decision record**:

| Câu hỏi | Quyết định phải ghi |
| --- | --- |
| Dữ liệu dùng để làm gì? | Settlement, fraud, fulfillment, analytics, catalog, audit? |
| CDE/rule trọng yếu mức nào? | P0 hard, P1/P2 soft, time-sensitive hay không? |
| Đang kiểm **nguồn**, **record**, **quan hệ** hay **dataset**? | Grain và eligibility khác nhau; sample dễ sai với quan hệ. |
| Tần suất đổi bao nhiêu? | Inserts, updates, tombstones, late correction, reference churn. |
| Có trusted baseline và CDC không? | Nếu không, incremental chưa đủ điều kiện chứng nhận. |
| Consumer cần kết quả khi nào? | Latency target, quality gate, partial publish policy, recovery SLA. |
| Risk tolerance cho missed issues là bao nhiêu? | P0 thường không dùng sample để kết luận full pass. |
| Bao lâu full reconciliation một lần? | Theo change rate, drift, incident history và risk. |
| Có benchmark đáng tin không? | Same snapshot, query/run versions, cache, skew, per-tier costs. |
| Ai phê duyệt? | Business owner, steward, platform owner, consumer. |

### 14.2. Bước 2 — thiết kế theo **rule dependency**

Không phân tuyến toàn dataset theo câu “lớn thì sample, nhỏ thì full”. Một dataset có thể chứa:

- Amount P0: **full logical verification** trên toàn những records sắp publish.
- Customer reference: **incremental join maintenance** khi child/ref đổi, cộng full reconcile định kỳ.
- SKU uniqueness: write-time unique index hoặc **key-group invalidation**.
- Data profiling phân bố: **random/stratified sample** nếu chỉ cần ước lượng.
- SLA: **full event/window monitoring** với arrival và deadline evidence.
- Source completeness: reconcile **source manifest**, không chỉ target rows.

Một bản ghi có thể nằm trong nhiều quy tắc; cần **rule-level execution ledger** để xác nhận mỗi required control có bằng chứng. Kết luận “đã kiểm sample” không được làm mất trạng thái “hard rule chưa thực thi”.

### 14.3. Bước 3 — quy định điều kiện fallback

Ví dụ policy minh họa:

1. **FULL_REQUIRED:** P0 affected scope chưa có kết quả hard-rule verified ⇒ hold/quarantine.
2. **INCREMENTAL_ALLOWED:** trusted baseline + contiguous CDC + dependency index + exact parity on canary windows ⇒ có thể dùng incremental để cập nhật.
3. **SAMPLE_FOR_AUDIT_ONLY:** source frame và inclusion design rõ; báo variance/confidence, không thay quyết định full-control.
4. **CDC_UNTRUSTED:** gap, stale checkpoint, tombstone loss ⇒ HOLD_EVIDENCE + full rebuild.
5. **REFERENCE_CHANGED:** invalidate mọi affected children hoặc rebuild; không chấm PASS trên stale lookup.
6. **POLICY_CHANGED:** shadow/fixed-policy replay, versioned approvals và coverage tests.
7. **INCREMENTAL_DIFF_NONZERO:** giới hạn publication của affected scope, mở incident, reconcile.
8. **PARTIAL_PUBLISH:** chỉ được dùng khi source IDs bị loại và consumer acceptance có audit; không đổi nguồn lỗi thành “đúng”.

### 14.4. Bước 4 — theo dõi trạng thái thay vì chỉ lưu một số điểm

Một kết quả quality nên có:

- `execution_mode`: FULL, SAMPLE_AUDIT, INCREMENTAL.
- `source_snapshot_id`, `manifest_version`, `checkpoint_offsets`.
- `eligible_population`, `evaluated_population`, `unknown_count` và `coverage`.
- `rule_id/version`, `reference_snapshot/effective_time`, `as_of`.
- `sample_frame_id/inclusion_prob/weights` nếu sample.
- `dirty_groups` và state revision nếu incremental.
- `distinct_affected_ids`, `finding_occurrences` và rule statuses.
- `hard_gate`, `publish_permission` và owner approval.
- `reconciliation_status`, `last_full_verified_at`.
- `confidence/limitation`: thử nghiệm mẫu, đủ/thiếu evidence, extent.

Một **dashboard mặc định “quality 100%” khi không nhận được measurement** là bug nghiêm trọng; phải thể hiện `RULE_NOT_EXECUTED` / `HOLD_EVIDENCE`.

## 15. Runbook vận hành: bốn tình huống khi tối ưu

### 15.1. Sự cố A — mẫu 10% báo gần như ổn nhưng P0 sai

**Dấu hiệu:** sample trước CDC chỉ thấy `W2-020` currency invalid, trong khi full có `W2-007` amount=-10 và `W2-008` amount≠ledger.

Runbook:

1. Kiểm tra CDE/rule contract: payment P0 có hard gate hay không.
2. Kiểm tra **đúng frame** 120 IDs và source manifest W1/W2, không lấy sample frame làm population.
3. Ghim source/ledger authority và rule version.
4. Full-evaluate P0 scope theo đúng grain trước publication.
5. Xác định confirmed affected IDs, không lấy sample 1/12 để suy không có P0.
6. Quarantine hoặc block affected partition theo policy owner.
7. Tìm nguyên nhân upstream của amount invalid/ledger mismatch.
8. Nếu sample dùng để đánh giá rule false negatives, chọn **audit random có thiết kế** và review độc lập.
9. Ghi dashboard `sampling_design`/confidence limitation, không hiển thị SAMPLE_PASS thành PASS_FULL.
10. Sửa dữ liệu có revision, kiểm tra source-count/ledger reconciliation và consumer ACK.

### 15.2. Sự cố B — delete một SKU nhưng uniqueness vẫn FAIL

**Dấu hiệu:** delete `W2-054` đã commit, nhưng stateful engine vẫn giữ `W2-055` trong duplicate group `DUP-W2` và tiếp tục alert.

Runbook:

1. Xác nhận CDC tombstone `seq123` đã được đọc và checkpoint đúng.
2. Kiểm tra key namespace, source revision, group identity và tombstone retention.
3. Tính lại **trước/sau** duplicate group: trước size2, sau size1.
4. Retract findings cho cả group cũ rồi phát lại verdict members còn tồn tại.
5. Kiểm tra sort/update order, no stale cache và no orphaned state.
6. Reconcile exact findings với full source snapshot, không chỉ số duplicate groups.
7. Nếu sai khác, HOLD affected catalog scope, sửa state/rebuild.
8. Bảo đảm replay idempotent; giữ original correction log.
9. Bổ sung golden test “delete one member of pair” vào CI.
10. Theo dõi invalidation fanout và storage state.

### 15.3. Sự cố C — dữ liệu muộn rơi vào window đã đóng

**Dấu hiệu:** `W1-061` xuất hiện với event_time ngày 09/12 nhưng change_seq124 ngày 10/12, thiếu customer ID và đến muộn.

Runbook:

1. Đọc source change sequence/offset, không lọc `event_time > latest_window`.
2. Xác nhận source manifest revision W1 60→61 và snapshot `source-W1-corrected-v2`.
3. Reopen/re-evaluate W1/ORDER theo policy corrections; không xóa snapshot cũ.
4. Phát hai findings: `CUSTOMER_REQUIRED` và `TIMELINESS`; distinct affected ID chỉ +1.
5. Giữ lịch sử vi phạm SLA dù sau đó sửa ID.
6. Cập nhật downstream/derived aggregates và correction version.
7. Kiểm partial publish và consumer acceptance nếu cần deadline.
8. Nếu checkpoint/retention không cho replay, HOLD và full rebuild affected time range.
9. Bổ sung test cho “late insert old window” với đúng source revision.
10. Giám sát watermark/late backlog và thời gian tới correction.

### 15.4. Sự cố D — source manifest đủ count nhưng thiếu đúng IDs

Hai versions cùng tổng 120 events nhưng W1 và W2 lần lượt **61 và 59** sau CDC. Nếu dashboard chỉ dùng total count:

- Có thể kết luận “không thay đổi gì” dù identity set thực tế thay đổi.
- Không phát hiện bản DELETE W2-054 hoặc late INSERT W1-061.
- Một full scan trên target **không xác minh source truth** nếu manifest cũng bị suy từ target.

Cần kiểm per-window/source ID set và independent manifest, source checksum/offsets, revision, rejects/quarantine. Source count reconciliation là **điều kiện cần chứ không đủ**.

## 16. Golden tests, property tests và fault injection

### 16.1. Các ca kiểm thử trước khi cho phép đổi chiến lược

| Case | Thao tác | Expected |
| --- | --- | --- |
| G01 | Full baseline 60 W1 + 60 W2. | 120 unique events. |
| G02 | Full baseline W1. | 3 findings, 3 affected IDs. |
| G03 | Full baseline W2. | 12 findings, 11 affected IDs. |
| G04 | Payment W2-007 -10, ledger100. | Hai rule findings, một ID. |
| G05 | Mẫu n%10 trên baseline. | 12 records, một ORDER_CURRENCY finding. |
| G06 | Mẫu systematic bỏ qua W2-007. | Không suy full P0 pass. |
| G07 | DELETE W2-054. | W2-055 hết duplicate FAIL. |
| G08 | UPDATE W2-007 -10→100. | Amount validity và ledger mismatch đều biến mất. |
| G09 | UPDATE W2-008 90→100. | Ledger mismatch biến mất. |
| G10 | UPDATE W1-014 NULL→C001. | Customer required FAIL biến mất. |
| G11 | LATE INSERT W1-061. | Required+timeliness findings, một distinct ID. |
| G12 | After snapshot manifests. | W1=61, W2=59, total120. |
| G13 | Full after W1. | 4 findings, 3 distinct affected IDs. |
| G14 | Full after W2. | 7 findings, 7 affected IDs. |
| G15 | Full after all. | 11 findings, 10 affected IDs. |
| G16 | Dirty group derivation. | W1/ORDER, W2/PAYMENT, W2/CATALOG. |
| G17 | Dirty after-state rows. | 21 + 10 + 29 = 60. |
| G18 | Incremental vs full after. | Exact set difference=0. |
| G19 | Không retract old dirty findings. | Test phát stale W2-055 hoặc W2-007. |
| G20 | Filter chỉ event_time của ngày 10/12. | Test phát missing W1-061. |
| G21 | Bỏ CDC seq123. | Detect checkpoint gap; không publish. |
| G22 | Re-deliver CDC 122. | No duplicate business event/outcome. |
| G23 | Reference master đổi C001 valid→inactive. | Recheck affected ORDER children dù child không đổi. |
| G24 | Rule validity đổi từ amount>0 thành amount≥0. | New policy version, shadow replay; không overwrite old results. |
| G25 | Source manifest chưa final. | HOLD_EVIDENCE, không PASS. |
| G26 | Sample random n20 từ N60, một lỗi. | Xác suất phát hiện 1/3 nếu SRSWOR. |
| G27 | Sample SRS n20 từ N60 có hai lỗi. | Xác suất bỏ cả hai ≈44,07%. |
| G28 | Systematic sample được gán CI SRS. | QA FAIL: design assumptions sai. |
| G29 | One record fail hai rules. | Finding count2 nhưng unique affected1. |
| G30 | Reference lookup không khả dụng. | UNKNOWN/HOLD, không tự NOT_FOUND/PASS. |
| G31 | Incremental state mất tombstone revision. | Cần rebuild/reconcile trước cho full gate. |
| G32 | Partial publish đã duyệt. | Manifest chứa excluded keys và correction path. |

**Phạm vi kiểm thử:** PostgreSQL và Java ở bài này minh họa G01–G18/G22 một phần, các case còn lại là **bản yêu cầu golden tests cho production**, chưa tự tuyên bố đã chạy tất cả. Không ngụy tạo kết quả benchmark/runtime khi chưa thực hiện.

### 16.2. Các bất biến có thể tự động hóa

- **Source coverage:** expected IDs/offsets = accepted + quarantined/rejected + unresolved theo hợp đồng nguồn; không dùng target làm expected.
- **Snapshot identity:** tối đa một active revision cho mỗi logical key tại checkpoint.
- **Tombstone:** latest DELETE không được hồi sinh revision cũ.
- **Checkpoint monotonic:** không bỏ qua sequence/shard offset; không commit trước output.
- **Group uniqueness:** sau DELETE, tính lại group membership và member verdicts.
- **Rule outcome set equality:** full vs incremental cùng snapshot và version.
- **Sample provenance:** design, seed, frame, inclusion probabilities và weights không trống khi suy thống kê.
- **Critical gate:** P0 verified FAIL không bị average/mẫu che.
- **Unknown semantics:** missing reference/manifest/rule execution không biến thành PASS.
- **Sample conservation:** selected records phải là subset của declared frame và có unique IDs.
- **Replay idempotency:** apply lại cùng transaction không làm tăng số active logical events hoặc findings.
- **Correction lineage:** old/new revisions và consumer ACK có thể truy vết.
- **Timeliness persistence:** data late không trở thành on-time vì đã backfill.
- **Policy change:** mọi affected scope được invalidate hoặc shadow-replayed.

### 16.3. Mutation tests nên bắt được lỗi gì?

Thử sửa code kiểm chứng theo hướng cố ý sai:

- Lọc `op='UPSERT'` **trước** khi chọn latest CDC event ⇒ W2-054 có thể hồi sinh.
- Bỏ `domain/window` khỏi uniqueness key ⇒ tạo trùng giả giữa namespaces.
- Chỉ chạy incremental trên changed record IDs ⇒ W2-055 bị giữ lỗi cũ.
- Lọc `event_time >= W2` ⇒ mất W1-061.
- Quên `LEDGER_ACCURACY` ⇒ tổng BASELINE giảm từ 15 còn 13 và bỏ qua mismatch.
- Bỏ `source_manifest` ⇒ thiếu source partitions không được phát hiện.
- Đổi `COUNT(DISTINCT event_id)` thành `COUNT(*)` ⇒ affected IDs bị nhân ở W2-007/W1-061.
- Nhầm `SAMPLE_PASS` với full quality gate ⇒ cho phép publish P0 sai.
- Không lưu `rule_version` ⇒ so hai kỳ khác policy như cùng định nghĩa.
- Không lưu tombstone state ⇒ stale correction có thể resurrect deleted key.

Một bộ test tốt phải **FAIL** khi những mutations ấy được đưa vào, rồi PASS sau khi sửa đúng.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| “Dataset lớn nên sample mọi rule.” | Bỏ sót P0 hard violations. | Phân tầng CDE/rule và gate. |
| “Full scan target là đủ completeness.” | Không biết records chưa đến. | Independent source manifest. |
| “Có một sample không lỗi ⇒ population không lỗi.” | Ngụy biện từ mẫu nhỏ. | Design-based uncertainty và audit. |
| “Mẫu every-10th là SRS.” | CI/p-value sai, periodic aliasing. | Ghi đúng systematic design. |
| “Lấy mẫu 10% giảm runtime 90%.” | Bỏ chi phí scan, feature extraction, joins. | Benchmark actual plan và costs. |
| “Tập sample có duplicate hay không là global uniqueness.” | Bỏ duplicate ngoài sample. | Full/index/group state. |
| “Incremental chỉ cần changed rows.” | Sai uniqueness/FK/aggregate. | Dependency invalidation. |
| “Chỉ xử lý inserts.” | Stale state từ update/delete. | CDC đầy đủ tombstone/revision. |
| “CDC theo event_time mới nhất.” | Bỏ late backfill cửa sổ cũ. | Change seq/offset, reopen windows. |
| “Same total count ⇒ same population.” | Mất/đổi IDs giữa windows. | Per-scope manifest & key-set diff. |
| “Checkpoint đã tăng nên output chắc đúng.” | Lost/partial writes. | Transaction/idempotency + reconcile. |
| “Rule không chạy nghĩa pass0.” | Control execution gap bị che. | NOT_EVALUATED/HOLD_EVIDENCE. |
| “Sample failures bằng true production prevalence.” | Bias/weights sai. | Inclusion probabilities, strata weights. |
| “Một finding là một affected record.” | Double count nhiều rules. | Distinct logical IDs. |
| “Reference hiện tại đúng cho historical events.” | Temporal look-ahead. | Bitemporal snapshots. |
| “Quarantine rồi count mất thì chất lượng tốt.” | Hủy integrity/source coverage. | Track excluded IDs và source expected. |
| “Sửa data sau deadline là on-time.” | Timeliness SLA bị xóa. | Persist original breach. |
| “Cùng total findings chứng minh parity.” | Đếm đúng nhưng lỗi gán sai ID. | Exact (event_id,rule_id) set diff. |
| “Một full reconciliation là đủ mãi mãi.” | CDC drift sau đó không được bắt. | Cadence và incident-triggered rebuild. |
| “Nới ngưỡng để làm giảm CPU.” | Giữ nguồn lỗi nhưng giảm alert. | Đổi execution plan, không tự đổi truth. |
| “Benchmark 120 rows dự báo throughput lớn.” | Overhead/cache và skew khác xa. | Representative load tests. |
| “State demo idempotent nghĩa exactly-once.” | Không xét crash/repartition/tombstone. | Recovery tests và checkpoint atomicity. |

## 18. Bài tập thực hành

Dùng các bảng/view `dq_base_events`, `dq_cdc`, `dq_change_log`, `dq_source_manifests`, `dq_snapshots`, `dq_event_features`, `dq_full_findings`, `dq_sample_rows`, `dq_sample_findings`, `dq_dirty_scopes` và `dq_incremental_findings`. Chạy trong **một PostgreSQL session** và chỉ tạo đối tượng TEMP.

1. **Khái niệm:** phân biệt full table scan và full logical rule evaluation.
2. **Mục tiêu:** khi nào sampling hữu ích để ước lượng prevalence?
3. **Hard rule:** vì sao sample không đủ để chứng nhận không có lỗi payment P0?
4. **Manifest:** vì sao full scan 900 received rows chưa chứng minh expected 1000?
5. **Grain:** logical event ID khác raw retry delivery ID thế nào?
6. **CDE:** gán P0/P1/P2 cho PAYMENT/ORDER/CATALOG trong fixture.
7. **Source generation:** kiểm đếm 10/20/30 events mỗi domain/window.
8. **Initial sequence:** xác nhận initial `change_seq` từ 1 đến 120.
9. **Currency:** W2-017/019/020 vi phạm rule nào?
10. **Amount:** vì sao W2-007 có hai findings trên một event?
11. **Ledger:** kiểm số mismatch baseline W2; so với positive-domain violations.
12. **Completeness:** liệt kê các customer IDs bị thiếu trong baseline.
13. **Reference:** W2-023 sai nhất quán với nguồn authority giả định ở đâu?
14. **Uniqueness:** W1-044/045 và W2-054/055 có bao nhiêu violated records và bao nhiêu duplicate groups?
15. **Timeliness:** giải thích mốc 09:00→09:16 của W2-038.
16. **Full W1:** đếm findings và distinct affected IDs ở BASELINE.
17. **Full W2:** vì sao findings12 nhưng affected IDs11?
18. **Sample:** lập danh sách các IDs có n%10=0 trong W2.
19. **Sample-only uniqueness:** nếu chỉ một member duplicate được chọn, có thể kết luận gì?
20. **Sample outcome:** vì sao chỉ W2-020 được phát hiện trong systematic sample?
21. **SRS:** với N60, K1, n6, P(phát hiện) bằng bao nhiêu?
22. **SRS:** N60, K1, n20, P(bỏ sót) bằng bao nhiêu?
23. **SRS:** N60, K2, n20, P(bỏ cả hai) bằng bao nhiêu?
24. **95% detection:** với N60/K1, n tối thiểu theo SRSWOR là bao nhiêu?
25. **Stratification:** nếu oversample PAYMENT, làm sao quy lại population prevalence?
26. **Bias:** vì sao n%10=0 không được áp confidence interval của SRS?
27. **CDC log:** liệt kê năm change sequences và operation types.
28. **Delete:** tại sao latest tombstone phải được chọn trước khi filter op?
29. **Late insert:** tại sao W1-061 không lọt query chỉ quét event_time W2?
30. **Source manifests:** giải thích 60/60→61/59 trong hai snapshots.
31. **Source count:** tại sao tổng count120 không chứng minh snapshots có cùng identity set?
32. **After W1:** nêu bốn rule findings và số affected IDs.
33. **After W2:** nêu bảy rule findings và số affected IDs.
34. **After total:** chứng minh 11 findings nhưng chỉ 10 distinct affected IDs.
35. **Dirty scopes:** liệt kê 3 scope phải re-evaluate.
36. **Dirty rows:** chứng minh 21+10+29=60 rows ở after-state.
37. **Group invalidation:** vì sao W2-055 đổi PASS mà không có update riêng?
38. **Incremental merge:** tại sao phải thay toàn bộ findings scope dirty, không UNION thêm?
39. **Parity:** chạy full vs incremental set difference; kết quả kỳ vọng?
40. **Duplicate state:** vì sao set EXCEPT có thể bỏ sót duplicate findings?
41. **Atomic checkpoint:** trường hợp output write fail sau khi lưu offset sẽ gây gì?
42. **CDC replay:** một UPSERT seq122 được gửi hai lần có được tạo hai business events không?
43. **Reference change:** master C001 inactive khiến những groups nào cần xem lại?
44. **Rule version:** thay required eligibility cần xử lý state incremental thế nào?
45. **Timeliness:** sửa W1-061 sau 09:30 có xóa late breach không?
46. **Security:** nên giữ gì trong audit và tránh ghi PII nào vào dashboard?
47. **Quality gate:** thiết kế PASS/HOLD/BLOCK phù hợp cho P0 vs P1/P2.
48. **Benchmark:** nêu ít nhất sáu metrics để so full vs incremental hợp lệ.
49. **Cost:** vì sao 5 CDC ops không có nghĩa chỉ tính 5 rows?
50. **Java parity:** chạy `FullSampleIncrementalQualityChecks` và đối chiếu các asserts với SQL.
51. **Java idempotency:** chứng minh assertion replay trong demo không đảm bảo exactly-once trong production.
52. **Mutation:** bỏ xử lý DELETE khỏi snapshot builder; ca golden nào phải FAIL?
53. **Mutation:** chỉ recheck changed IDs; vì sao test W2-055 phải FAIL?
54. **Mutation:** bỏ `LEDGER_ACCURACY`; tổng findings baseline đổi ra sao?
55. **Hybrid:** đề xuất policy full/sample/incremental cho bảy rule families.
56. **Scale:** nếu reference code liên kết một triệu orders đổi hiệu lực, tại sao incremental có thể đắt hơn full?
57. **Executive note:** viết quyết định chiến lược với CDE, risk, source coverage, checkpoint, sample design, parity, SLA và owner.

### Đáp án nhanh và số liệu đối chiếu

- **Snapshot đầu:** 2 windows × 60 = **120 logical events**; mỗi window 10 PAYMENT + 20 ORDER + 30 CATALOG.
- **CDC:** seq121 W1-014 UPsert; seq122 W2-007 update; seq123 W2-054 delete; seq124 W1-061 late insert; seq125 W2-008 update.
- **Manifests:** BASELINE W1/W2=60/60; AFTER_CDC=61/59; tổng **120** ở cả hai nhưng key set khác nhau.
- **Full BASELINE/W1:** **3 findings/3 unique IDs** (required W1-014, duplicate W1-044/W1-045).
- **Full BASELINE/W2:** **12 findings/11 unique IDs** (AMOUNT_VALIDITY 1, LEDGER_ACCURACY 2, CUSTOMER_REQUIRED 2, CUSTOMER_REFERENCE 1, ORDER_CURRENCY 3, SKU_UNIQUENESS 2, TIMELINESS 1). W2-007 có **hai rule findings**.
- **Full AFTER_CDC/W1:** **4 findings/3 unique IDs**; W1-061 có CUSTOMER_REQUIRED + TIMELINESS.
- **Full AFTER_CDC/W2:** **7 findings/7 unique IDs**; amount errors và duplicate W2 được sửa, còn required2, reference1, currency3, late1.
- **Tổng:** full BASELINE **15 findings/14 affected IDs**, full AFTER_CDC **11 findings/10 affected IDs**.
- **Systematic 10%:** 12 sampled records mỗi snapshot; chỉ **W2-020/ORDER_CURRENCY** FAIL, tức **1 finding/1 sample affected ID**, không thể chứng nhận P0 pass.
- **SRSWOR:** N60/K1/n6 P(detect)=10%; n20 P(detect)=33,33%; K2/n20 P(miss both)=1560/3540≈44,07%; K1 cần n≥57 để có ≥95% detection.
- **Dirty scopes:** W1/ORDER 21, W2/PAYMENT 10, W2/CATALOG 29 ⇒ **60 after-state rows**; không phải chỉ 5 changed IDs.
- **Incremental parity:** expected full AFTER_CDC vs incremental findings set difference **0 dòng**, không có stale W2-055. Đó là correctness trên fixture, **không phải benchmark runtime**.
- **Hard safety:** rule P0 và data publish requirements phải có full logical coverage hoặc incremental state đã chứng minh tương đương; sample audit không thay hard gate.
- **Unknown/finality:** thiếu manifest/offset/reference/rule evidence ⇒ HOLD_EVIDENCE, không giả định PASS.
- **Recovery:** giữ source/correction snapshots và lịch sử SLA, atomic checkpoint/idempotency, periodic full reconciliation.

## Ghi nhớ

**Toàn bộ, lấy mẫu và tăng dần không phải ba mức “tốt–trung bình–nhanh”, mà là ba cách cung cấp bằng chứng khác nhau.** Hãy chọn theo **rủi ro nghiệp vụ, rule dependency, grain, source manifest, độ tin cậy của CDC, yêu cầu suy luận thống kê và SLA**. Kiểm tra toàn bộ cần full **logical coverage**, không đồng nghĩa luôn scan lại vật lý; sampling phải có **design, xác suất và sai số**, không được dùng để tuyên bố không có lỗi hiếm; incremental phải có **retractions, dependency invalidation, rule/reference versions, checkpoint và đối soát full**. Với **DATA_QUALITY**, hiệu năng chỉ có ý nghĩa khi kết quả vẫn đúng, có thể tái lập và không làm mất các quality gates bảo vệ consumer.
