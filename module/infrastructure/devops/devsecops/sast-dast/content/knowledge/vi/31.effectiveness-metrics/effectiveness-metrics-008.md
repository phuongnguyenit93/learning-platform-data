# Đối chiếu xu hướng trước và sau thay đổi quy tắc hoặc chính sách

## Mục tiêu và phạm vi bài học

Một nhóm AppSec sửa quy tắc Semgrep khiến số cảnh báo tăng từ 40 lên 90. Một nhóm khác nâng CodeQL query suite, số findings giảm từ 70 còn 25. Pipeline ZAP chuyển từ kiểm thử các trang public sang authenticated API nên phát hiện nhiều vấn đề hơn. **Những thay đổi số lượng này có nghĩa mức bảo mật tăng, giảm hay chỉ là hệ thống đo đã đổi?**

Không thể trả lời chỉ bằng hai con số. Khi **công cụ phát hiện, query pack, rule severity, triage policy, CI gate, scan scope hoặc hệ thống ứng dụng thay đổi**, kết quả đo có thể thay đổi dù không sửa một lỗi bảo mật nào. Muốn đối chiếu xu hướng có trách nhiệm phải phân biệt **thay đổi trong đối tượng được kiểm thử** với **thay đổi trong cách đo/đánh giá**.

Bài thuộc chương **Đo lường hiệu quả**, module **DEVSECOPS_SAST_DAST**: phân biệt **SAST và DAST**, đọc và xác minh lỗ hổng, kết hợp **Semgrep, CodeQL và OWASP ZAP trong CI/CD**. Chủ đề là đo **xu hướng trước–sau** khi sửa **quy tắc (rule/query/model)** hoặc **chính sách (triage, severity, scope, suppression, gating, cadence)**, sao cho kết quả giúp ra quyết định đúng và không che khuất rủi ro.

Ghi chú của Prime: **“Previous Knowledge 299 verified WRITTEN with nonempty Markdown.”** Thông tin này chỉ xác nhận bài học trước đã được viết, **không phải nguồn dữ liệu cho phép tính xu hướng**. Bài hiện tại tự chứa, không cần đọc hay sửa tài liệu trước.

Sau bài, người học có thể:

1. Giải thích tại sao **raw findings tăng/giảm** không đồng nghĩa số lỗ hổng thật tăng/giảm.
2. Định nghĩa **baseline, candidate/treatment, observation window, denominator, cohort, comparator và guardrails**.
3. Thiết kế **paired replay** cùng source/build/fixtures để cô lập tác động rule/query.
4. Tính **TP/FP/FN, precision, recall trên tập có ground truth, alert churn, coverage, triage lead time và quality metrics**.
5. So sánh đúng nghĩa giữa **Semgrep, CodeQL, ZAP** trong scope riêng của từng công cụ.
6. Phân biệt **rule change** và **policy change** khi đánh giá PR gate/block rate hay severity remapping.
7. Đọc time series, nhận diện seasonality, coverage drift và những yếu tố gây nhiễu.
8. Dùng dashboard, acceptance criteria, shadow rollout và rollback khi change gây regression.
9. Thực hiện PoC với case study, checklist, evidence và bài tập tự kiểm tra.

> **An toàn và giới hạn:** Mọi tài sản, kết quả, ngày, threshold và số học trong bài là **ví dụ tổng hợp**, không phải báo cáo thực tế. Chỉ chạy DAST trên staging/hệ thống được phép theo Rules of Engagement (ROE); không dùng account/token/dữ liệu khách hàng thật, không tự bật ZAP active scan trên production. Các ví dụ CLI/YAML/script mang tính minh họa, phụ thuộc tool version, rule pack, engine, license và CI integration. Một phép so sánh chỉ có thể khẳng định điều nó thực sự đo được khi **source, scope, denominator, ground truth, provenance và execution validity** đã kiểm chứng.

## 1. Hệ thống đo có thể thay đổi trước khi sản phẩm thay đổi

### 1.1. Ví dụ hai con số nhưng nhiều cách giải thích

Giả sử một repository Java/Spring giữ nguyên 100 source files:

| Lần quét | Semgrep rules | Raw alerts | Files evaluated | Findings xác minh |
| --- | --- | ---: | ---: | --- |
| Trước | R1 | 20 | 100 | Chưa đủ triage |
| Sau | R2 thêm rule | 37 | 100 | Chưa đủ triage |

**Không thể kết luận có 17 vulnerabilities mới.** R2 có thể phát hiện thêm **TP đã tồn tại**, tạo FP, sinh nhiều locations cho một root cause, hoặc đổi fingerprint và severity. Nếu cùng lúc 30 files bị loại khỏi scope thì so sánh càng kém tin cậy.

### 1.2. Những thứ quyết định output

~~~text
Observed detection results
 = f(source/build/runtime state,
     scanner engine and rule/query revisions,
     suppression/severity/triage policies,
     source/route/user coverage,
     authentication and test fixtures,
     timeouts, report parsing and ingestion,
     finding identity and deduplication)
~~~

Đây là **quan hệ khái niệm**, không phải phương trình cộng trừ hay xác suất. Thay một yếu tố cũng có thể thay số kết quả.

### 1.3. Bốn câu hỏi cần đo riêng

| Câu hỏi | Ví dụ | Cách đo |
| --- | --- | --- |
| **Detector tốt hơn?** | Semgrep rule mới tìm thêm unsafe sink? | Verified TP/FP, recall trên fixtures |
| **Chất lượng quét tốt hơn?** | CodeQL extract thêm module? | Actual vs planned coverage, errors |
| **Chính sách xử lý tốt hơn?** | Triage nhanh hơn, gate đúng? | SLA, false block/allow, exception |
| **Sản phẩm thật sự an toàn hơn?** | SQLi đã sửa và test lại? | Confirmed remediation trên đúng artifact |

Một rule update có thể tốt hơn nhưng alerts tăng. Một code fix có thể làm lỗ hổng giảm dù alert count tăng vì đồng thời mở rộng ruleset.

### 1.4. Đối chiếu có controls

~~~mermaid
flowchart TD
    A["Fixed source, staging, fixtures"] --> B["Baseline rule/policy R1"]
    A --> C["Candidate rule/policy R2"]
    B --> D["Findings + diagnostics + coverage"]
    C --> E["Findings + diagnostics + coverage"]
    D --> F["Normalize and match comparable evidence"]
    E --> F
    F --> G["Paired TP/FP/new/lost + resource metrics"]
    G --> H{"Guardrails and ground truth pass?"}
    H -->|Có| I["Staged rollout and monitor"]
    H -->|Không| J["Hold, tune or rollback"]
~~~

Nếu không thể cố định input, cần **observational time-series/cohort analysis** và công bố yếu tố gây nhiễu, không nói là thí nghiệm có kiểm soát.

## 2. Phân loại thay đổi trước khi đặt KPI

### 2.1. Rule/query thay đổi bộ dò

| Thay đổi | Output có thể đổi vì | Bằng chứng |
| --- | --- | --- |
| Semgrep thêm SQL rule | Detect thêm flow/FP | Positive/negative fixture |
| Semgrep bỏ ignore pattern | Quét thêm files | Scope manifest |
| Semgrep INFO → ERROR | Blocking count tăng | Severity mapping |
| CodeQL nâng query pack | Newly detected/lost results | Query revision + SARIF |
| CodeQL sửa source/sink/sanitizer | Data-flow path thay | Source–sink test fixtures |
| CodeQL đổi build mode | Modules được extract thay | Build/database diagnostics |
| ZAP thay passive rule | HTTP alerts thay | Same traffic/reproducible test |
| ZAP thêm authenticated context | API/role coverage thay | Valid principal/route/handler |

Một **engine upgrade** có thể đổi parser/data flow dù rule text không đổi. Cần phân biệt engine version, rule revision và configuration.

### 2.2. Policy đổi cách xử lý

Các thay đổi phổ biến:

- Severity → priority mapping.
- PR/release block thresholds.
- False-positive suppression/ignore/waiver.
- Triage SLA, ownership, dedup.
- Scan frequency, rule selection và minimum coverage.
- ZAP context/user/allowed scan modes.
- Risk acceptance approval và exception expiry.

Nếu policy chuyển từ `High alerts block PR` sang `Critical only`, tỷ lệ PR xanh có thể tăng ngay; **không chứng minh lỗ hổng High đã được khắc phục**.

### 2.3. Source/product thay đổi đối tượng quan sát

Một code fix tạo prepared query có thể giảm TP thật; một new endpoint tăng attack surface. Feature flags, gateway routes và deployed config có thể đổi runtime dù Git source không đổi. Cần trace **source commit → build artifact → target deployment**.

### 2.4. Thay nhiều thứ cùng lúc gây nhiễu

~~~text
Week 1: Semgrep R1, 200 files, API v3, 80 PRs
Week 2: Semgrep R2, 280 files, API v4, 130 PRs
~~~

Raw alerts tăng không thể tách do R2, thêm files/features hay nhiều PR. Để đo **rule effect**, dùng **paired replay cùng source**. Sau đó đo **operational effect** trong CI thật với caveats.

### 2.5. Hai giai đoạn đánh giá bổ trợ

1. **Controlled evaluation:** cùng code/fixtures/build, đổi đúng một rule/query/policy; xem tác động trực tiếp.
2. **Live CI process observation:** đánh giá các PRs/deployments khác nhau qua thời gian; xem tính hữu dụng thực tế nhưng chịu confounding.

Kết quả lab không tự chứng minh developer behavior/thời gian triage ngoài thực tế; kết quả sản xuất vận hành không tự chứng minh rule là nguyên nhân của biến động.

## 3. Xây evaluation charter trước khi xem kết quả

### 3.1. Giả thuyết có thể kiểm chứng

> “Rule R2 nhận thêm unsafe SQL flows có ground truth, không làm mất TP nghiêm trọng vốn có, FP review không vượt ngân sách và PR latency nằm trong SLO.”

Giả thuyết trên tốt hơn câu “R2 hiệu quả vì số alert tăng”.

### 3.2. Charter nội bộ minh họa

~~~yaml
# Schema evaluation nội bộ, không phải Semgrep/CodeQL/ZAP native config.
evaluation:
  id: "RULE-EVAL-042"
  owner: "appsec-detection"
  change: "semgrep rule R1 to R2"
  comparator: "paired replay on fixed Java fixture source"
  source_revision: "fixture-sha"
  engine_revision: "pinned-semgrep-version"
  baseline_rule: "R1"
  candidate_rule: "R2"
  primary_metric: "recall on labeled fixture set"
  secondary_metrics:
    - "precision on reviewed labeled alerts"
    - "triage minutes per confirmed issue"
  guardrails:
    - "no existing high-impact TP lost"
    - "FP within approved review budget"
    - "file/query coverage no regression"
    - "p95 execution within PR SLO"
  rollout: "shadow -> limited CI -> general"
  rollback: "restore R1 and preserve raw reports"
  approval: "authorized security rule owner"
~~~

Thay CI gate thì primary metric nên là **correct block/allow decisions** trên tập PR/issue đã gán nhãn. Không dùng một KPI cho mọi loại change.

### 3.3. Metric taxonomy

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Primary | Change có đạt mục đích? | Recall tăng theo target |
| Secondary | Trade-off ra sao? | FP, latency, triage workload |
| Guardrail | Điều gì tuyệt đối không được xấu? | Existing critical TP lost |
| Context | Biến nền nào thay? | PR count, KLOC, deployments |
| Decision | Chấp nhận hay rollback? | Approve/hold/revise |

Nếu primary cải thiện nhưng guardrail mất một confirmed auth vulnerability, **không tự approve** chỉ vì score trung bình tăng.

### 3.4. Mốc thời gian cần lưu

- **Effective-at:** lúc rule/policy R2 thật sự bắt đầu áp dụng.
- **Before window:** dữ liệu R1 hợp lệ.
- **After window:** dữ liệu R2 hợp lệ.
- **Burn-in:** thời gian test/cache/adoption ổn định, nếu áp dụng.
- **Decision checkpoint:** thời điểm và ngưỡng mẫu đã định trước.

Không trộn runs R1/R2 trong cùng time bucket mà không gắn version. Một cron thay config giữa tuần cần có **per-run rule revision**.

### 3.5. Chọn đúng đơn vị phân tích

Có thể là **finding/root cause, labeled fixture, PR, scan assessment, repository, endpoint/role case, ngày hoặc tuần**. Không đổi đơn vị giữa tử và mẫu số: `alerts/PR` không phải precision, `TP/files` không phải recall.

### 3.6. Khoanh population phù hợp

Rule Java chỉ đánh trên files/language/applicable sinks; ZAP cookie rule chỉ có ý nghĩa trên responses theo contract. Không chia mẫu số tùy tiện cho mọi static files để làm density có vẻ thấp.

## 4. Baseline, comparator và thiết kế đối chứng

### 4.1. Paired replay — cùng mẫu, hai lần đo

Một thí nghiệm tốt để đánh giá **riêng tác động của rule**:

~~~text
Fixed source revision X
Fixed scanner engine and global config
Fixed planned modules/files, same build inputs
Fixed labeled positive/negative fixtures

Run A: rules R1 on X
Run B: rules R2 on X

Normalize -> match cases -> compare TP/FP/FN/latency
~~~

Đây là **paired evaluation** vì mỗi fixture được đo bằng cả hai rule versions. Nếu cùng lúc đổi source, engine, exclusions hoặc build, không còn cô lập được rule effect.

### 4.2. Phân loại kết quả từng case

| Ground truth case | R1 | R2 | Ý nghĩa |
| --- | --- | --- | --- |
| TP-A: known vulnerable SQL | Detect | Detect | TP retained |
| TP-B: vulnerable SQL | Miss | Detect | New TP detected |
| TP-C: vulnerable SQL | Detect | Miss | **Lost TP / regression** |
| FP-D: safely parameterized SQL | Alert | No alert | FP removed |
| FP-E: safe code | No alert | Alert | New FP |

Một tổng TP tăng 1 nhưng mất **TP-C critical** vẫn có thể là regression không chấp nhận được. Cần review **risk weight và root cause**, không cộng trừ aggregate một cách máy móc.

### 4.3. Fixed cohort — cố định asset trong cả hai kỳ

~~~text
Comparable core cohort =
  assets with valid baseline runs
  ∩ assets with valid candidate runs
  ∩ same required scanner scope/capabilities
~~~

Nếu có 5 services mới được đưa vào scan sau R2, để riêng nhóm **newly covered**. Không gộp vào paired core rồi quy tăng alerts cho detector.

### 4.4. Matched cohort nếu không thể đóng băng

Trong CI thực, ghép groups theo language/framework, repo size, business criticality, exposure, PR volume, developer team, scan mode và tool version. Kỹ thuật này giảm confounding nhưng không loại được mọi yếu tố không quan sát. Kết luận nên là **association under observed conditions**, không tuyên bố nhân quả chắc chắn.

### 4.5. Shadow evaluation — chưa thay required gate

~~~text
On same PR SHA:
  required old rule R1 -> normal CI decision
  shadow new rule R2 -> artifacts/diagnostics only
  compare both results under controlled normalization

No automatic:
  mute R1 findings
  weaken release rules
  expose sensitive findings to public PR
~~~

Shadow giảm rủi ro rollout, nhưng cần versioned separate artifacts để **không double-count alerts**. Nếu rule chạy trên untrusted PR, token/permission model phải an toàn.

### 4.6. A/A kiểm tra độ ổn định của phép đo

Trước A/B R1–R2, chạy R1 **hai lần** cùng source/fixture/config. Nếu outputs khác vì nondeterminism, scan timeout, cache, parser, random order hoặc unstable fingerprints, phải sửa **measurement reliability** trước khi diễn giải sự khác biệt nhỏ.

### 4.7. Đổi policy nên làm replay trên cùng data

Khi đổi threshold PR block:

1. Lưu tập normalized findings/technical verdicts thuộc cùng PR cohort.
2. Áp **old decision rule** và **candidate rule** trên cùng evidence.
3. So blocked/allowed/review outcomes.
4. Review mọi disagreement, nhất là **confirmed critical issue allowed**.
5. Chạy negative controls: scanner fail, waiver expired, report stale.
6. Chỉ đưa vào required gate sau approval.

So block rate tháng trước/tháng sau **không cô lập policy effect** vì mix PR và findings có thể đổi.

## 5. Chọn mẫu số và cửa sổ trước–sau đúng nghĩa

### 5.1. Số PR khác nhau làm raw alert count khó so

Tuần trước có 10 PR, tuần sau 200 PR. Raw alerts tăng 5 lần có thể đi cùng **alerts trên mỗi PR giảm**. Cần báo **counts, rates và exposure of opportunity**, không chỉ số thuận lợi.

### 5.2. Mẫu số thường dùng

| KPI | Tử số | Mẫu số | Hạn chế |
| --- | --- | --- | --- |
| Raw alert density | Unique candidates | KLOC source thực được quét | Code mix và generated code |
| TP yield / assessment | Verified TP | Valid comparable runs | Review selection bias |
| Alert load / PR | New in-scope candidates | Comparable PRs được scan hợp lệ | PR size/churn khác |
| FP share | Reviewed FP | Reviewed TP + reviewed FP | Không tính unknown; sampling bias |
| Valid assessment rate | Valid completed obligations | Required obligations due | Không đo code an toàn |
| Correct block rate | Correct blocks | Labeled must-block cases | Cần ground truth policy |
| DAST route coverage | Valid role-route-method cases | Planned authorized cases | Không đo vulnerability discovery |
| Fix verification rate | Verified remediations | Confirmed issues due for retest | Không biết tổng lỗi chưa phát hiện |

**KLOC** là nghìn dòng code, bị ảnh hưởng generated/vendor files; phải nêu cách đếm. Source files, code lines và application endpoints là đơn vị **khác nhau**, không cộng vào một denominator.

### 5.3. Một ví dụ count tăng nhưng density giảm

~~~text
Before:
  40 alerts / 200 evaluated KLOC = 0.20 alerts/KLOC
After:
  55 alerts / 400 evaluated KLOC = 0.1375 alerts/KLOC
~~~

Rate giảm không đủ chứng minh R2 tốt hơn; 200 KLOC thêm có thể là generated code hoặc modules rất ít sinks. Cần kiểm tra **same-cohort paired results** và module/sink mix.

### 5.4. Một run không phải đơn vị đồng nhất

Semgrep changed-file 15 giây khác CodeQL full 35 phút và ZAP public baseline khác authenticated role testing. Không tính `alerts/all scans` thành precision hay effectiveness. Phân tầng theo **tool/mode/language/revision/source scope** và quality.

### 5.5. Valid assessments và failed attempts cùng phải được báo

Giữ hai lớp:

~~~text
Detection effectiveness:
  comparable valid assessments
  reviewed cases and known fixtures

Operational reliability:
  all required obligations and attempts
  including FAILED, SKIPPED, CANCELLED, PARTIAL
~~~

Không đưa scanner fail vào mẫu precision, nhưng **không xóa failures khỏi operational dashboard**. Nếu chỉ báo valid runs, có thể 10/10 valid trong khi 90 jobs khác bị skipped.

### 5.6. Chốt observation windows trước

Ví dụ đặt **4 tuần trước, 4 tuần sau**, hoặc số case tối thiểu theo design. Ghi effective date, stabilization, release cycle, maintenance và exclusions. Tránh đổi window sau khi nhìn thấy outcome; mọi exclusion nên theo **quy tắc trước thí nghiệm**.

### 5.7. Mẫu số cho thay policy cần theo cơ hội quyết định

Một PR gate hoạt động mỗi PR; một full scan due obligation hoạt động theo service/interval; một finding SLA được đánh khi **case đã xác nhận và có due date**. Không lấy `blocked PRs / all tool alerts` làm tỷ lệ đúng quyết định.

## 6. Ground truth, TP/FP/FN và precision/recall

### 6.1. Các nhãn cần phân biệt

| Nhãn | Ý nghĩa | Nguồn chứng cứ |
| --- | --- | --- |
| **True Positive (TP)** | Scanner phát hiện trường hợp có lỗ hổng thật trong scope | Reviewer + vulnerable fixture/code/behavior |
| **False Positive (FP)** | Scanner cảnh báo nhưng trường hợp đã xác minh không vi phạm policy | Reviewer + safe context/negative fixture |
| **False Negative (FN)** | Vulnerable case trong benchmark không được scanner phát hiện | Known-positive ground truth và valid evaluation |
| **True Negative (TN)** | Safe case trong benchmark được test nhưng không bị cảnh báo | Known-negative fixture |
| **Unknown** | Chưa đủ evidence verdict | Needs investigation |
| **Not evaluated** | Chưa scan hợp lệ hoặc case không được covered | Coverage/quality gap |

Không gọi **Not evaluated = TN**, cũng không mặc định every raw alert = TP. Một run CodeQL extraction thiếu module không cho phép kết luận các vulnerabilities trong module đó là FN của detector; trước hết là **assessment coverage failure**.

### 6.2. Công thức precision

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

Tỷ lệ này đo trong **tập cảnh báo đã gán nhãn có phương pháp**, không phải “% công cụ chính xác trong toàn hệ thống” khi chỉ review alerts severity High. Nếu chỉ review high alerts, precision là **precision của tập được review**, và có selection bias.

### 6.3. Công thức recall

\[
\text{Recall}=\frac{TP}{TP+FN}.
\]

Recall chỉ ước lượng khi có **known-vulnerable population** hoặc thiết kế ground truth kiểm soát. Trong repo thực tế không biết tổng vulnerabilities, không thể lấy `TP / all alerts` làm recall. Không được tự công bố “CodeQL recall 99%” chỉ từ các alerts nó đã tìm thấy.

### 6.4. F1 và trade-off

\[
F_1=2\cdot\frac{Precision\cdot Recall}{Precision+Recall}.
\]

F1 là một chỉ số tổng hợp khi precision/recall có meaningful labeled sample. Nó **không phản ánh business impact** của một lost critical TP và không thay guardrail security. Tổ chức có thể xem **weighted risk/critical-case retention** riêng thay vì tối ưu F1 duy nhất.

### 6.5. Một ví dụ số học hoàn chỉnh

Giả sử bộ fixture có **30 vulnerable cases và 70 safe cases**, tất cả được gán nhãn trước. Từ kết quả normalized:

| Confusion outcome | R1 | R2 |
| --- | ---: | ---: |
| TP | 18 | 24 |
| FN | 12 | 6 |
| FP | 14 | 18 |
| TN | 56 | 52 |
| Total labeled cases | 100 | 100 |

Với R1:

\[
Precision_{R1}=\frac{18}{18+14}=56{,}25\%.
\]

\[
Recall_{R1}=\frac{18}{30}=60\%.
\]

Với R2:

\[
Precision_{R2}=\frac{24}{24+18}\approx57{,}14\%.
\]

\[
Recall_{R2}=\frac{24}{30}=80\%.
\]

R2 có recall tăng **20 điểm phần trăm** nhưng FP count tăng từ 14 lên 18. Không tự gọi 6 TP mới là 6 bugs vừa được giới thiệu: đây là **same-source fixture replay**, nghĩa là các vulnerable cases đã tồn tại, nay detector mới bắt được.

### 6.6. Không đánh giá detector chỉ bằng tập fixtures quá dễ

Benchmark cần:

- Positive fixtures đại diện code patterns/framework versions.
- Negative fixtures gồm sanitizer/validation/authorized guard.
- Variants dễ gây FP: safe wrapper, prepared statements, trusted constants.
- Variants dễ gây FN: interprocedural call chains, polymorphism, generated routes.
- Không chỉ benchmark samples được tác giả rule dùng để viết rule.
- Giữ **holdout fixtures** cho final assessment; tránh overfit.

Một rule đạt 100% trên 5 mẫu do chính người viết chọn **không đại diện cho toàn bộ ứng dụng**.

### 6.7. Mất một critical TP vẫn có thể không được chấp nhận

Giả sử R2 phát hiện 6 TP mới nhưng mất một confirmed SQL injection nghiêm trọng từ R1. Dù recall tổng tăng, security rule owner phải đánh giá **lost-case regression**, có thể hold/rollback hoặc fix query trước. **Severity/criticality guardrail không nên bị che bởi trung bình**.

### 6.8. Phân biệt FP rate và FP share

Trong benchmark có TN:

\[
\text{False Positive Rate}=\frac{FP}{FP+TN}.
\]

Còn `FP/(TP+FP)` là **false-discovery proportion** trong reviewed alerts, không phải FPR trên toàn safe population. Không dùng hai tên thay thế cho nhau, đặc biệt khi các negative cases không được thu thập đại diện.

### 6.9. Review sampling có thể tạo bias

Nếu chỉ triage những High alerts, tỷ lệ FP của tất cả alerts **không thể suy trực tiếp**. Có thể dùng **stratified sampling** theo severity/language/service/rule và báo confidence intervals nếu mẫu đủ và có phương pháp thống kê; với ít dữ liệu, ghi **descriptive estimate** và giới hạn rõ.

### 6.10. DAST có ground truth riêng

Với ZAP:

- Một missing security header alert cần xem actual response/context/policy.
- Authenticated scan phải dùng đúng test user và reach handler.
- BOLA needs A/B role/object tests; browser spider không chứng minh authorization.
- Cùng captured HTTP traffic có thể replay qua passive rules nếu ZAP/add-on/version hỗ trợ phương thức phù hợp; không mặc định mọi passive result replay hoàn hảo.
- Active tests chỉ trên staging/fixtures đã được ROE cho phép.

Đừng đặt recall của ZAP trên một set chỉ chứa HTTP response headers rồi kết luận nó đánh giá được business logic.

## 7. Bản ghi assessment: provenance và tính hợp lệ

### 7.1. Field nào cần có trước khi vẽ xu hướng?

~~~yaml
# Schema đo lường nội bộ, không phải native Semgrep/CodeQL/ZAP.
assessment:
  id: "ASSESS-042"
  tool: "semgrep"
  engine_version: "pinned-engine-R5"
  rule_revision: "ruleset-R2"
  policy_revision: "policy-P3"
  source_commit: "commit-sha-placeholder"
  build_artifact: "image-digest-if-applicable"
  target_environment: "source-only"
  assessment_type: "SAST_FULL"
  planned_scope:
    files: 200
    query_ids: ["RULE-01", "RULE-02"]
  observed_coverage:
    evaluated_files: 200
    rules_loaded: 2
    quality: "COMPLETE"
  execution:
    process: "COMPLETED"
    parser_errors: 0
    report_integrity: "VALID"
  results:
    raw_candidates: 14
    unique_cases: 9
    triage_status: "PARTIAL"
  evidence_ref: "restricted/assessments/042"
~~~

Nếu không có `rule_revision`, không thể phân đoạn time-series chính xác theo thời điểm policy đổi. Nếu không có `source_commit` và coverage, không biết alerts giảm vì code fix hay scan sai source.

### 7.2. CodeQL provenance bổ sung

Với CodeQL, lưu thêm:

- CLI/Action version, language/build mode.
- Database creation và **actual extraction modules**.
- Query pack name/revision và model dependencies.
- Query execution errors, warnings, timeouts.
- SARIF `runs[]`, `tool.driver.rules`, `results[]` cùng schema/consumer assumptions.
- Source path/line mapping, run commit.
- Upload status **tách** analysis status.

Một SARIF `results: []` nhưng payment module thiếu extraction không là dữ liệu tương đương cho trend full-repo.

### 7.3. ZAP provenance bổ sung

- Approved staging host/ROE, image/deployment digest.
- ZAP core/add-on/browser/driver version.
- Context includes/excludes, authentication method và test user/role.
- Planned vs HTTP-observed routes/methods.
- Handler reachability, 401/302/429/WAF conditions.
- Passive/active job types, rule revisions và report quality.
- Request budget, stop reason, cleanup outcome.

**Không lưu credentials/cookies/bearer tokens hoặc PII thật** trong dashboard phục vụ phân tích xu hướng.

### 7.4. Lỗi CI không trở thành zero findings

Các trường hợp:

| Trạng thái | Có dùng làm zero-result observation không? |
| --- | --- |
| Valid scan, required scope, 0 results | Có, trong scope được đánh giá |
| Semgrep ruleset failed to load | **Không** |
| CodeQL extraction missing required module | **Không cho full scope** |
| ZAP chỉ vào login, required API chưa tới | **Không cho protected scope** |
| Scanner timeout trước khi hoàn tất | **Không**; giữ partial evidence riêng |
| SARIF upload failed nhưng local analysis valid | Có cho local analysis với ghi ingestion failure; không coi UI empty là zero |
| Required job skipped | **Không** |

Một tool error làm giảm alerts trên chart nếu bị parser thay bằng `[]` sẽ tạo **false improvement**. Cần reject hoặc gắn gap công khai.

### 7.5. Chỉ so các observations cùng chất lượng

Một run R1 có 100% rules và source, run R2 chỉ 65% files: không nên so raw results như tương đương. Có thể:

1. Khôi phục coverage và rerun R2.
2. So **intersection scope** được cả hai đánh giá, đồng thời báo separate missing coverage.
3. Dừng quyết định nếu phần thiếu chứa critical components.

Không làm sạch chart bằng cách **xóa các modules khó scan** mà không ghi coverage loss.

### 7.6. Raw artifacts và access control

SARIF/JSON/HTTP History có thể chứa source snippets, URLs, test data, authentication headers. Dùng restricted artifact storage, redaction và retention policy. Dashboard nên tham chiếu **immutable evidence IDs** thay vì copy raw secrets vào PR comment.

## 8. Chuẩn hóa và so khớp finding trước khi so xu hướng

### 8.1. Raw alert, occurrence và root cause

Một SQL injection root cause có thể tạo:

- Nhiều locations vì gọi cùng unsafe helper ở các endpoints.
- Hai alert IDs từ Semgrep và CodeQL.
- Cùng finding lặp lại trong 20 PRs.
- Fingerprint mới do source code dịch dòng.
- Một cảnh báo mức High sau policy remapping dù trước chỉ là Medium.

Nếu cộng **mọi raw event**, dashboard sẽ phình to mà không phản ánh số unique root causes. Cần hai chỉ số riêng: **raw observations** và **normalized unique cases**.

### 8.2. Một khóa so khớp không chỉ có file + dòng

~~~yaml
# Finding normalization schema nội bộ.
finding:
  canonical_id: "CASE-SQL-042"
  detector:
    tool: "codeql"
    original_rule_id: "java/example-sql-query"
    rule_revision: "Q2"
  affected_component: "payment-service"
  source_location:
    path: "src/main/java/example/PaymentRepository.java"
    start_line: 80
  semantic_identity:
    source_kind: "request-parameter"
    sink_kind: "sql-execution"
    call_path: "controller-to-repository"
    vulnerable_fixture_id: "PAY-SQL-A"
  observation_id: "RUN-043-RESULT-2"
  technical_verdict: "CONFIRMED"
~~~

`canonical_id` cần review/correlation với source/sink/path và ownership. **Không lấy path+line làm duy nhất**, vì thêm import có thể làm line number đổi; cũng không gộp mọi SQL alerts cùng file thành một nếu sinks khác nhau.

### 8.3. Matrix matched/moved/new/lost

| Trạng thái | Điều kiện | Chỉ số cần báo |
| --- | --- | --- |
| **Retained** | Same semantic case ở R1 và R2 | Stable detection |
| **Newly detected** | Có ground truth ở source X, chỉ R2 phát hiện | Candidate detector improvement |
| **Lost** | R1 phát hiện confirmed case, R2 không | Regression candidate |
| **Resolved FP** | R1 cảnh báo safe case, R2 im lặng | Precision improvement |
| **Introduced FP** | R2 báo safe case, R1 không | Review burden |
| **Moved/renamed** | Same root cause nhưng line/rule/fingerprint đổi | Không tính newly introduced vulnerability |
| **Uncomparable** | Missing coverage/query/tool behavior | Quality gap, không đo delta |

Một newly detected case chưa có verdict thì ghi `NEW_UNTRIAGED`, không tự gọi TP.

### 8.4. Normalization không được làm mất severity/rule provenance

Giữ cả:

~~~text
originalRuleId, originalSeverity, originalMessage
normalizedCanonicalId, policyPriority, technicalVerdict
firstObservedAt, currentObservedAt
sourceCommit, rulePackRevision, scanScope
~~~

Nếu policy nâng High→Critical, **original severity** giúp giải thích biến động. Nếu người phân tích chỉ thấy normalized severity mới, không thể tách tác động của mapping và detector.

### 8.5. Phân biệt source fix và finding disappearance

Một case không còn ở R2 có thể do:

1. Code fix thật.
2. Rule logic đổi và không bắt.
3. Scanner không load rule.
4. Source/module bị exclude.
5. Cùng root cause đổi fingerprint/line.
6. Report ingest lỗi.
7. ZAP không authenticate hoặc không tới URL.

Trước khi gắn `FIXED_VERIFIED`, cần source/handler test và same-scope regression. Nếu so same fixed source X và R1 detect còn R2 miss thì đây là **lost detection**, không thể là “code đã fix”.

### 8.6. Dedup giữa Semgrep và CodeQL

Nếu Semgrep và CodeQL cùng phát hiện unsafe SQL construction:

~~~text
Semgrep observation: SEM-RUN-1-17
CodeQL observation: QL-RUN-2-04
Canonical finding: CASE-SQL-042 (one root cause)
~~~

Điều này **không** chứng minh hai tools có khả năng phát hiện giống nhau trên mọi cases. Dùng hai charts: per-detector results và canonical risk cases. Khi rule mới xuất hiện, giữ per-tool provenance và không double-count root cause trong remediation backlog.

### 8.7. Không gọi duplicates là false positives

Hai alerts cho một TP có thể là **duplicate observations**, không phải FP. Precision đo alert-level hoặc case-level cần định nghĩa trước. Nếu dedup R2 tốt hơn, raw alerts giảm nhưng **TP detector ability có thể giữ nguyên**.

## 9. Đối chiếu thay đổi quy tắc Semgrep

### 9.1. Những thứ phải giữ cố định trong paired test

- Semgrep CLI/engine mode/version.
- Same source revision và selected languages.
- Same planned files (không thay ignore patterns ngoài change under test).
- Same rules ngoại trừ R1/R2 đang đo.
- Same repository configuration, dependency context và parser behavior.
- Similar runner resource constraints.
- Same positive/negative fixtures và triage methodology.

Nếu thay đổi đúng là **thêm rule**, phải báo `new rule coverage`, không quảng cáo tỷ lệ precision của toàn ruleset khi chưa đánh giá lại các rules khác.

### 9.2. Ví dụ một rule thay đổi rõ ràng

Giả sử R1 tìm Java method string concatenation trực tiếp trước SQL execution. R2 bổ sung sanitizer/data-flow handling. Trên fixture:

~~~java
// Synthetic vulnerable fixture: unsafe string concatenation.
String sql = "SELECT id FROM orders WHERE id = '" + idFromRequest + "'";
Statement statement = connection.createStatement();
statement.executeQuery(sql);

// Synthetic safe negative fixture: parameterized query.
PreparedStatement safe = connection.prepareStatement(
    "SELECT id FROM orders WHERE id = ?");
safe.setString(1, idFromRequest);
safe.executeQuery();
~~~

Ví dụ này chỉ mô tả **ground truth học thuật**. Không cần khai thác database thật để kiểm chứng scanner. R2 phải nhận vulnerable case và không báo safe prepared statement, theo expected contract.

### 9.3. Fixture matrix nên có nhiều biến thể

| Fixture | Ground truth | Điều cần quan sát |
| --- | --- | --- |
| SQL-01 direct concat | Vulnerable | TP retained/new |
| SQL-02 helper method concat | Vulnerable | Data-flow reachability |
| SQL-03 prepared statement | Safe | FP avoidance |
| SQL-04 constant SQL only | Safe | FP avoidance |
| SQL-05 wrapped untrusted input | Vulnerable | Sanitizer/source model |
| SQL-06 validated whitelist for fixed field | Depends on exact contract | Reviewer-approved expectation |
| SQL-07 generated source | Depends on scanner scope | Coverage labels |
| SQL-08 same sink moved lines | Same case | Fingerprint stability |

Một rule chỉ pass SQL-01 nhưng fail SQL-02/05 không nên quảng cáo “SQLi được bao phủ toàn diện”.

### 9.4. Kết quả Semgrep cần tách engine và rulepack

Một change `semgrep-version 1.x→1.y` (giả định) và `ruleset R1→R2` cùng lúc có thể đổi parser/taint semantics. Thiết kế **factorial/simple replay** nếu đủ tài nguyên:

| Run | Engine | Rule | Mục tiêu |
| --- | --- | --- | --- |
| A | E1 | R1 | Baseline |
| B | E1 | R2 | Rule effect |
| C | E2 | R1 | Engine effect |
| D | E2 | R2 | Combined effect |

Không giả định mọi engine hỗ trợ mọi rule syntax; nếu combination không hỗ trợ, ghi **NOT_COMPARABLE**.

### 9.5. Không tối ưu rule chỉ bằng tắt findings “nhiễu”

Suppression có thể giảm review load nhưng cũng có thể che critical sink. Với mỗi `ignore`:

- Có reason, owner, scope và expiry/review trigger.
- Có negative fixture chứng minh safe case.
- Có positive control để không ignore vulnerable path rộng hơn.
- Có raw pre-suppression count và displayed count riêng.

Một xu hướng suppression tăng trong khi TP discovery giảm cần investigation, không tự coi đó là precision tốt.

### 9.6. PR latency và review workload

So:

~~~text
p50/p95 Semgrep execution on paired fixture PRs
New raw candidates per PR
Reviewed FP per 100 comparable PRs
Confirmed TP per 100 comparable PRs
Triage minutes per confirmed TP
Previously confirmed TP lost count
~~~

Nếu R2 tăng recall nhưng khiến PR p95 vượt SLO, có thể tune scheduling/engine or scope mà vẫn giữ **required critical checks**. Không tự hạ security policy để đạt performance score.

## 10. Đối chiếu CodeQL query pack, model và SARIF

### 10.1. Ba lớp dữ liệu CodeQL khác nhau

1. **Database extraction:** source/JDK/build/languages/modules đã được đưa vào code database chưa?
2. **Query analysis:** approved query suite, source/sink/sanitizer/guard model chạy thành công không?
3. **SARIF/consumer:** findings/locations/codeFlows được xuất và ingest/hiển thị đúng không?

Một chart `CodeQL alert count` không có ba lớp này rất dễ gây hiểu nhầm.

### 10.2. Ví dụ mất kết quả vì thiếu module

~~~text
Before (Q1):
  commit: X
  extracted modules: api, domain, payments
  queries: all required
  valid source findings: 12

After (Q2):
  commit: X
  extracted modules: api, domain
  queries: all required
  visible findings: 4
~~~

Không được nói “Q2 giảm 8 vulnerabilities” vì module `payments` bị thiếu. R2 output là **PARTIAL ASSESSMENT**; sửa extraction hoặc so intersection scope với coverage gap riêng.

### 10.3. Query/model update trên cùng database

Khi version cho phép, có thể phân tích **same compatible code database** lần lượt với Q1 và Q2; ghi:

- Database ID/source revision/extraction completeness.
- CLI version và query pack dependencies.
- Query suite names/revisions.
- Diagnostic errors/timeouts per query.
- SARIF original rule IDs/locations/codeFlows.

Nếu query pack đòi database schema/version khác, phải tạo databases tương thích rồi **xác minh equivalence**. Không ép chạy để tạo một con số giả.

### 10.4. SARIF có nhiều runs và results

Một SARIF có thể chứa nhiều `runs[]`, mỗi run có tools/rules/results. Normalizer phải:

- Parse đúng SARIF version/expected schema.
- Không chỉ lấy `runs[0]` rồi bỏ phần còn lại nếu plan dùng nhiều runs.
- Giữ original query IDs và file/line mapping.
- Xác minh result gắn current commit/source tree.
- Distinguish analysis result với upload/host ingestion.
- Không biến parse/upload error thành zero findings.

Đừng coi **SARIF valid** đồng nghĩa code database **complete**. Data integrity và scan coverage là hai kiểm tra khác nhau.

### 10.5. CodeQL data flow changes có thể cải thiện hoặc gây regression

Ví dụ update sanitizer model:

~~~text
Q1:
  12 TP, 9 FP on labeled benchmark
Q2:
  15 TP, 4 FP
  but 1 old critical TP no longer detected
~~~

Giữ danh sách `old-critical-case lost` và reviewer quyết định policy guardrail. Một query model tưởng là sanitizer có thể khiến flow thật bị coi đã được làm sạch, cần positive fixture.

### 10.6. Chỉ số CodeQL nên bao gồm

| Chỉ số | Ý nghĩa |
| --- | --- |
| Expected vs extracted modules | Scope validity |
| Successful required queries | Analysis completeness |
| New/retained/lost canonical cases | Detector change |
| Verified TP/FP on labeled set | Precision/recall estimate |
| Analysis CPU/time/memory | Operating cost |
| SARIF integrity and ingestion | Delivery quality |
| Findings linked to fix revisions | Remediation evidence |

Một query có 0 findings có thể hợp lệ; nhưng 0 do query **không chạy** hoặc source module **không trích xuất** thì không hợp lệ cho xu hướng.

### 10.7. Không suy từ CodeQL rằng runtime đã được test

CodeQL là **SAST**, không chứng minh REST handlers đã reachable trong deployment hay AuthZ runtime đúng. Chỉ đối chiếu với ZAP sau khi có mapping source→image→deployed revision và common issue taxonomy; vẫn phải báo **source coverage** và **runtime coverage** riêng.

## 11. Đối chiếu kết quả ZAP khi đổi rule hoặc scope

### 11.1. ZAP cần kiểm soát traffic đầu vào

Thay ZAP passive rule mà đồng thời đổi Spider/AJAX Browser traversal sẽ tạo confounding. Để đo rule effectiveness, ưu tiên **cùng request/response fixture** hoặc **controlled staging replay** khi ZAP/version hỗ trợ. Nếu không thể replay tương đương, ghi limitations và so matched routes/roles.

### 11.2. Một scan có hai “tổng”

~~~text
Number of unique HTTP requests/route-role cases observed
Number of alerts raised on observed traffic
~~~

Nếu authenticated browser thêm 20 APIs mới, alerts tăng có thể do **coverage expansion**, không phải passive rule xấu đi. Báo **alerts by route/role cohort** và **known previously unreachable paths** riêng.

### 11.3. Scope/context/user là biến đo lường

| Biến | Trước | Sau | Hệ quả |
| --- | --- | --- | --- |
| User | Anonymous | Customer-A fixture | Protected APIs có thể xuất hiện |
| Route scope | Public HTML | Public + authorized API | Denominator expanded |
| Browser | Traditional Spider | AJAX/scripted browser | More JS-generated requests |
| Passive rules | Default subset | Reviewed expanded set | New alert classes |
| Active scan | Not approved | Separately approved staging | Khác risk/traffic; không trộn |
| Backend deployment | R8 | R9 | Product behavior khác |

Một ZAP run sau thay đổi có thêm alerts không tự chứng minh có **new vulnerabilities**; trước đó các APIs có thể chưa được đánh giá.

### 11.4. Positive baseline cho authenticated traffic

Để so route `GET /api/v1/orders`:

- Target đúng staging artifact.
- Customer-A fixture authenticated.
- Profile endpoint trả identity A.
- Request Orders đã tới app handler và fixture data hợp lệ.
- ZAP History/passive scan chứa response đúng.
- Không bị SSO login HTML, WAF challenge hoặc 429.

Nếu baseline sai, **đừng đếm route như evaluated**. Những requests không tới handler làm denominator thiếu chính xác.

### 11.5. HTTP status và authorization

Một `403` trả bởi WAF khi B thử đọc object A **không đủ** chứng minh BOLA đã được chặn ở application. Phải có identity B đúng, object A tồn tại, authorized fixture, handler/policy evidence. Spider/passive rules không thay thế negative authorization tests.

### 11.6. Passive vs active trend cần tách

Passive scanning thường phân tích traffic đã có. Active scanning gửi payloads theo approved scope và có side effects. Không so **active findings sau** với **passive-only findings trước** rồi quy mọi chênh lệch cho rule pack.

Với active, cần ROE, test data, request budget, stop/cleanup. **Không tăng độ sâu active để làm sample lớn hơn** khi chưa được phép.

### 11.7. Metrics ZAP phù hợp

- Valid route/method/role coverage, không chỉ Site Tree URL count.
- Passive rule execution/progress và newly detected headers/cookie alerts.
- Confirmed vulnerability rate **trong tập có reviewer evidence**.
- Authentication baseline success và missing context counts.
- Rate-limited/timeout/WAF/out-of-scope stop events.
- DAST request volume, duration, server impact.
- Response fingerprint/target build drift.

Một tool run có 0 alerts mà chỉ chạm `/login` phải báo **COVERAGE_GAP**, không `DAST_CLEAN`.

## 12. Đối chiếu thay đổi CI/CD security policy

### 12.1. Policy là bộ quyết định, không phải detector

Một CI gate có thể dùng:

~~~text
Inputs:
  validated scanner assessments
  confirmed findings and severity/priority
  coverage requirements
  risk acceptance and waiver state
  source/build/deployment provenance

Decision:
  ALLOW / BLOCK / REVIEW / INCOMPLETE
~~~

Khi đổi threshold hoặc waiver rules, detector có thể không thay. Phải đánh giá **decision quality** thay vì alert count.

### 12.2. Một ví dụ threshold before–after

| PR case | Ground truth policy | Old gate P1 | New gate P2 |
| --- | --- | --- | --- |
| Confirmed Critical issue | Must block | Block | Block |
| Confirmed High issue, policy says block | Must block | Block | **Allow — wrong** |
| Verified FP only | Allow | Block | Allow |
| CodeQL extraction failed | Block/review quality | Block | **Allow — wrong** |
| Valid clean scans in approved scope | Allow | Allow | Allow |
| Waiver expired | Block/review | Block | Block |

P2 giảm false blocking ở FP, nhưng đồng thời **false-allow** High và scanner failure: không chấp nhận nếu policy yêu cầu chặn. Một **tỷ lệ PR xanh tăng** không đủ để approve.

### 12.3. Confusion matrix cho gate

Gán ground truth từng PR:

- **Must-block** theo approved security/quality policy.
- **Allowed** sau valid evaluation.
- **Review-required** theo quy trình.

Nếu mô hình hóa nhị phân chỉ Block vs Allow, cần quy định trước cách xử lý Review/Incomplete; không tự gán Review thành Allow để tăng accuracy. Đếm **false allow** và **false block** riêng, với guardrail cho confirmed critical.

### 12.4. Một replay có trọng số an toàn

~~~yaml
# Policy comparison fixture, không phải native CI config.
decision_test:
  pr_id: "PR-FIXTURE-07"
  source_sha: "fixture-sha"
  assessment_quality: "COMPLETE"
  confirmed_findings:
    - {id: "SEC-HIGH-01", priority: "HIGH", disposition: "OPEN"}
  old_decision: "BLOCK"
  proposed_decision: "ALLOW"
  expected_by_approved_policy: "BLOCK"
  verdict: "POLICY_REGRESSION_FALSE_ALLOW"
~~~

Không cần quét production để phát hiện logic này. Sử dụng **labeled synthetic findings** và offline policy evaluator để kiểm thử.

### 12.5. Triage SLA và ownership cũng cần đo trước–sau

Nếu policy chuyển ownership về đúng service team, kỳ vọng giảm:

- Time-to-first-triage.
- Time to technical verdict.
- Duplicates/incorrect ticket routing.
- Time to fix verification.

Nhưng phải xem PR/alert volume, severity mix và analyst capacity. Median giảm vì **các case khó bị suppress** không phải cải thiện thực.

### 12.6. Waiver không nên là cách làm số block giảm

Một policy mở rộng quyền tự động waiver có thể làm block rate giảm, nhưng:

- Waiver phải có approver độc lập, scope, expiry và controls.
- Scanner outage waiver khác accepted vulnerability risk.
- Expired waiver phải quay lại review/block theo policy.
- Confirmed TP vẫn được giữ trong backlog, không chuyển FP.

Dashboard nên tách **allowed after valid clean assessment** với **allowed under approved risk acceptance/assessment waiver**, không gộp thành “clean”.

### 12.7. Giới hạn khi so PR throughput

Nếu sau thay policy số PR/tuần tăng, có thể vì sprint/release cycle, staffing, automation khác. Không quy toàn bộ hiệu quả cho gate nếu thiếu **matched cohort/covariates**. Đánh giá policy correctness bằng replay trước, rồi throughput time-series sau.

## 13. Phân tích chuỗi thời gian và độ bất định

### 13.1. Hai tổng số là chưa đủ

~~~text
Before month: 120 alerts
After month:   80 alerts
Unsupported claim: "Security improved by 33%."
~~~

Chênh lệch raw alerts là `(80−120)/120 = −33,3%`, **không phải** mức giảm vulnerabilities. Nó có thể do ít PR, rules bị tắt, source bị exclude hoặc code fix thật.

### 13.2. Time buckets nên nhất quán

Mỗi tuần hãy báo **valid PR scans, unique comparable alerts, TP/FP/Unknown đã review, source/route coverage, tool failures, PR/release volume, rule/policy revision và reviewer capacity**. Không trộn tuần chỉ có 2 ngày với tuần đủ 7 ngày mà không ghi cửa sổ không hoàn chỉnh.

### 13.3. Bảng xu hướng giả định

| Tuần | Rule | Valid PR scans | Unique alerts | Alerts/100 valid scans | Tool failures |
| --- | --- | ---: | ---: | ---: | ---: |
| W−4 | R1 | 50 | 25 | 50,0 | 0 |
| W−3 | R1 | 60 | 27 | 45,0 | 1 |
| W−2 | R1 | 40 | 24 | 60,0 | 0 |
| W−1 | R1 | 50 | 24 | 48,0 | 0 |
| W+1 | R2 | 80 | 32 | 40,0 | 0 |
| W+2 | R2 | 90 | 36 | 40,0 | 2 |
| W+3 | R2 | 70 | 35 | 50,0 | 0 |
| W+4 | R2 | 80 | 40 | 50,0 | 0 |

Trước: **100 unique alerts / 200 valid scans = 50 alerts/100 scans**. Sau: **143 / 320 = 44,6875 alerts/100 scans**. Chỉ được nói **rate giảm trên dữ liệu mô phỏng này**; chưa chứng minh rule R2 tốt hơn hay lỗ hổng thật giảm.

### 13.4. Tool failures vẫn phải hiện trên dashboard

W+2 có hai scanner failures không nằm trong valid denominator. Chúng vẫn phải được tính trong **operational reliability**. Nếu một failure là required scan cho security-sensitive PR, CI policy có thể phải block/review; không coi đó là zero-alert run.

### 13.5. Interrupted time series ở mức khái niệm

Khi đủ điểm trước/sau, có thể mô hình:

\[
Y_t=\beta_0+\beta_1 t+\beta_2 I_{\mathrm{post},t}
 +\beta_3 (t-t_0)_+ + \varepsilon_t,
\]

với `Y_t` là metric rate định nghĩa trước, `β_1` là baseline trend, `β_2` là thay đổi mức tại mốc, `β_3` là thay đổi slope. Mô hình cần xem **autocorrelation, seasonality, concurrent interventions, sample size**; bốn điểm mỗi bên không đủ để đưa ra kết luận mạnh.

### 13.6. Difference-in-differences với control cohort

Khi một nhóm services áp R2 và một nhóm đủ tương đồng giữ R1:

\[
\Delta_{\mathrm{DiD}} =
(Y_{\mathrm{treated,after}}-Y_{\mathrm{treated,before}})
-
(Y_{\mathrm{control,after}}-Y_{\mathrm{control,before}}).
\]

Phải xem **parallel-trends assumption**, shared dependencies, spillover và composition. Không dùng DiD để tự tuyên bố nhân quả khi control group đã bị ảnh hưởng bởi R2 hoặc có những thay đổi khác cùng lúc.

### 13.7. Độ bất định và mẫu nhỏ

Một rule có 2 TP trong 3 reviewed alerts không nên công bố “precision 66,7% chắc chắn”. Báo:

- Count từng TP/FP/FN/Unknown và cách lấy mẫu.
- Cohort size, observation window và tool errors.
- Absolute percentage-point change và relative change.
- Confidence interval nếu phương pháp/mẫu phù hợp; nếu không, mô tả thận trọng.
- Critical-case lost dù aggregate improved.

**P-value không thay risk guardrail**: một confirmed critical TP bị mất cần review dù sample nhỏ.

### 13.8. Paired binary cases và McNemar (nâng cao)

Với cùng ground-truth cases, đếm `b` = R1 miss/R2 detect và `c` = R1 detect/R2 miss. McNemar test có thể dùng cho **paired binary outcomes** khi assumptions phù hợp; với số discordant pairs ít cần cân nhắc exact variant. Dù kiểm định nào, reviewer vẫn phải xét **từng case critical trong c** chứ không chỉ kết quả p-value.

### 13.9. Severity remapping làm chart đổi mà không đổi detector

Policy đổi Medium→High khiến High-alert count tăng dù không có canonical case mới. Giữ **original tool severity, policy priority và unique case count** riêng.

## 14. Sai lệch đo lường và những bẫy thống kê

### 14.1. Simpson’s paradox

Tổng precision có thể tăng trong khi từng service giảm, nếu sau policy nhóm vốn có ít FP chiếm tỷ trọng nhiều hơn. Báo **theo service/language/rule family/tier**, kèm paired cohort. Weighted aggregation chỉ dùng với trọng số được chốt trước và có căn cứ.

### 14.2. Survivorship bias

Chỉ lấy pipeline thành công sẽ bỏ những repo lớn, CodeQL extraction failures hoặc ZAP authenticated scans không tới API. Cần **quality-failure panel** và overdue obligations độc lập với detector panel.

### 14.3. Triage selection bias

Nếu chỉ review High alerts, precision chỉ áp cho **reviewed High sample**. Có thể làm stratified random sampling theo severity/service/rule để ước lượng rộng hơn; ghi Unknown và sampling method.

### 14.4. Regression to the mean

Nếu đổi rule ngay sau một tuần dị thường có nhiều alerts, tuần sau có thể tự giảm. Nên dùng nhiều time buckets, baseline trend và kiểm tra event windows, không so một điểm cao nhất với điểm thấp nhất.

### 14.5. Seasonality và releases

Release freeze, sprint cycles, staff changes, phụ thuộc hệ thống, build cache và deploy frequency đều có thể ảnh hưởng raw alerts, scan latency và triage. Ghi **release/deploy/PR volume** để hiểu biến động.

### 14.6. Burn-in được quyết định trước

Policy mới có thể gây alert spike do owners chưa quen. Có thể định nghĩa **burn-in** trước khi thu thập KPI ổn định; nhưng confirmed critical findings phát hiện trong burn-in vẫn phải xử lý theo policy, không loại khỏi security obligation.

### 14.7. Goodhart’s law

Khi “ít alerts” thành KPI, nhóm dễ suppress; khi “nhiều scans” thành KPI, nhóm dễ chạy empty scans; khi “PR nhanh” thành KPI, nhóm dễ bỏ deep SAST. Dùng **counterbalances**: valid coverage, TP retained, scanner errors, overdue, triage time và verified remediation.

### 14.8. Holdout leakage

Nếu rule author tune theo toàn bộ benchmark, kết quả cao có thể là overfit. Giữ holdout fixtures tách, variants và reviewer label độc lập. Ghi số rounds tuning để đánh giá evidence trung thực.

### 14.9. Cùng lúc rule update và code fix

Rule đổi thứ Ba, source fix thứ Năm: weekly chart không tách hai tác động. Giữ **effective-at per run, rule revision, source commit và deployment identity**; dùng paired replay cho rule effect và fix regression cho product effect.

### 14.10. Feature flags và runtime drift

SPA route chưa bật feature flag ở R1 nhưng bật ở R2 có thể làm ZAP thấy API mới. Đây là **coverage/product-state change** trước khi là detector effect. Không tự gắn false negative cho R1 nếu route không nằm trong reachable authorized scope mà chưa kiểm tra conditions.

## 15. KPI đo độ hiệu quả của quy tắc và chính sách

### 15.1. Detection quality

| KPI | Định nghĩa | Điều kiện |
| --- | --- | --- |
| TP retention | Known TP R1 vẫn được R2 bắt | Same source/scope |
| Newly detected verified TP | Known vulnerable cases R2 bắt thêm | Reviewer/fixtures |
| Introduced FP | Safe cases chỉ R2 báo | Ground-truth negatives |
| Precision | TP/(TP+FP) | Reviewed sample |
| Recall | TP/(TP+FN) | Known-vulnerable benchmark |
| Critical-case regression | Confirmed high-impact TP mất | Separate guardrail |
| Rule completion | Required rules executed | Diagnostics/versions |
| Alert churn | Added/removed/moved cases | Canonical matching |

### 15.2. Assessment quality

| KPI | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| Valid assessment rate | Valid/required obligations | Scanner reliability |
| Query execution completeness | Required queries executed/expected | CodeQL/rules health |
| Module extraction | Actual/planned modules | CodeQL database coverage |
| Handler coverage | Evaluated/planned method-role routes | ZAP runtime coverage |
| Ingestion delivery | Received/valid reports requiring upload | Host feedback quality |
| Source provenance mismatch | Count of wrong SHA/deployment | Result relevance |
| Scope drift | Modules/routes/rules added/removed | Comparability |

### 15.3. Operational outcome

| KPI | Ý nghĩa | Cần xem thêm |
| --- | --- | --- |
| PR feedback p50/p95 | Developer latency | Same scan scope |
| Scanner compute cost | Runner CPU-minutes | Coverage/quality |
| Alerts per comparable PR | Triage volume | Severity/TP mix |
| Time to triage | Review throughput | Unknown backlog |
| Time to verified fix | Remediation performance | Same artifact/controls |
| Wrong gate decision count | False allow/block | Labeled policy cases |
| Waiver age | Governance debt | Approvals/expiry |
| DAST safe stops | ROE protection | Không disable stop để cải thiện metric |

### 15.4. CPU-minutes/TP phải được diễn giải thận trọng

Chi phí mỗi verified TP có thể hữu ích nhưng sẽ dao động mạnh nếu sample ít TP hoặc bằng 0. **Zero TP có thể là sản phẩm an toàn trong scope, hoặc scanner không đủ coverage**. Không xóa critical tests chỉ để chỉ số ROI đẹp hơn.

### 15.5. Closed issue count có nhiều nghĩa

~~~text
FIXED_VERIFIED: genuine remediation checked on correct artifact
REVIEWED_FP: safe finding, evidence/owner present
ACCEPTED_RISK: real issue, authorized exception with expiry
MERGED_DUPLICATE: same root cause, case remains tracked
UNKNOWN: still pending investigation
~~~

Không báo “100 findings fixed” nếu 80 được suppress hoặc mark FP. Phải tách disposition và technical verdict.

### 15.6. Phân tầng severity và criticality

Một rule nhận thêm 100 low-impact positives nhưng mất 1 confirmed critical TP không nên được chấp thuận tự động. Báo **lost/retained TP theo severity, criticality của service, exposure, exception**, không chỉ aggregate F1.

### 15.7. Scorecard một lần thay rule

~~~yaml
# Example internal scorecard.
comparison:
  baseline: "Semgrep R1"
  candidate: "Semgrep R2"
  cohort: "100 labeled fixtures"
  stable_source_and_engine: true
  tp_before: 18
  tp_after: 24
  fp_before: 14
  fp_after: 18
  recall_before: "60%"
  recall_after: "80%"
  new_fp: "review effort required"
  lost_critical_tp: "separate mandatory guardrail"
  production_process_result: "NOT_YET_EVALUATED"
  decision: "REVIEW_GUARDRAILS_BEFORE_ROLLOUT"
~~~

Đúng số học **chưa đủ** nếu sample bias, lost TP hoặc PR latency chưa được review.

## 16. Dashboard giải thích được xu hướng

### 16.1. Không gộp thành một “Security Score”

~~~text
Header: rule/policy change ID and effective date

Panel A — Comparability:
  cohort, source/engine/rule versions and coverage

Panel B — Detection:
  TP/FP/FN/Unknown, new/retained/lost, severity

Panel C — CI/Ops:
  PR p95, scanner failures, triage workload and cost

Panel D — Policy:
  false allow/block, waiver/acceptance, gate decisions

Panel E — Actual risk:
  confirmed open issues, verified fixes and scope gaps
~~~

Không tô xanh overall chỉ vì alert count giảm khi **Panel A coverage đang thất bại**. Dùng `NOT_EVALUATED` nếu thiếu evidence, không điền 0.

### 16.2. Timeline annotation

| Mốc | Event | Tác động |
| --- | --- | --- |
| T0 | Semgrep R2 shadow enabled | Candidate rule observations |
| T1 | Java module excluded | Comparability gap |
| T2 | CodeQL Q4 query pack deployed | New detection rules |
| T3 | Staging API R9 deployed | Runtime product changed |
| T4 | CI gate threshold changed | Decision semantics changed |
| T5 | Incident triggers targeted scans | Workload/cadence changed |

T0–T5 là mốc giả, không phải dữ liệu thật. Trong report thực cần timestamps UTC, source and rule revision mỗi run.

### 16.3. Mỗi chart cần data dictionary

~~~text
Metric title: Reviewed false-positive share in Java SQL alerts
Numerator: reviewed FP
Denominator: reviewed FP + reviewed TP
Unit: percent per weekly bucket
Included: comparable valid Semgrep Java assessments
Excluded: unreviewed, partial/failed assessments
Known bias: reviewed subset may be selective
Version: rule and normalizer revisions recorded
~~~

Không có denominator và exclusion notes, chart dễ tạo quyết định sai, nhất là khi policy đổi.

### 16.4. Giữ unknown findings ở cùng màn hình

Nếu R2 tạo 200 alerts chưa được triage, precision của 15 alerts đã review không đại diện toàn bộ. Hiển thị **Unknown count, age và severity mix**. Một dashboard chỉ có TP/FP có thể che backlog và gây false confidence.

### 16.5. Luôn truy vết từ một điểm trên biểu đồ

Đường trend cần link tới **assessment IDs, normalized case IDs, rule/query revision, source/deployment identity, coverage diagnostics và reviewer labels**. Không copy secrets/PII vào dashboard; dùng restricted raw evidence references và redaction.

## 17. Review và rollout quy tắc/chính sách mới

### 17.1. Một change request phải nêu tác động kỳ vọng

~~~yaml
# Internal governance example.
change_request:
  id: "SEC-RULE-2026-18"
  proposer: "detection-engineering"
  affected_tools: ["semgrep"]
  affected_rules: ["sql-sink-rule"]
  baseline_revision: "R1"
  candidate_revision: "R2"
  reason: "detect missed unsafe SQL flows"
  change_scope: "Java service repositories"
  comparator: "paired fixed-source benchmark"
  approval_required: "appsec-rule-owner"
  prerequisites:
    - "valid comparable scans"
    - "critical TP retention"
    - "FP/latency budget"
    - "safe CI permissions"
  staged_rollout: ["fixture", "shadow", "limited", "general"]
  rollback_ref: "reviewed R1 config"
~~~

Không cho PR từ untrusted source tự thay required rulepack hoặc security gate rồi tự approve.

### 17.2. Gate R2 qua bốn mức

1. **Fixtures:** syntax/query compile, positive/negative tests; source unchanged.
2. **Shadow:** chạy R1 và R2 trên cùng PR SHA, không thay existing release gate.
3. **Limited rollout:** một nhóm repositories có owner/capability đã review.
4. **General rollout:** khi guardrails và vận hành thực đạt, giữ rollback plan.

Mọi giai đoạn có **stop criteria**, không rollout chỉ vì đã đến deadline nếu critical regression chưa xử lý.

### 17.3. Acceptance criteria minh họa

| Điều kiện | Tiêu chí |
| --- | --- |
| Previously confirmed critical TP | Không bị mất |
| Rule/query execution | Required cases executed successfully |
| New TP | Được reviewer xác minh, không chỉ raw count |
| FP burden | Trong review budget đã được phê duyệt |
| Performance | PR p95 trong SLO đã định |
| Scope | Planned modules/routes không bị thu hẹp ngầm |
| Report ingestion | Feedback delivered theo requirement |
| Governance | Approver, revision, rollback và audit đầy đủ |

Ngưỡng cụ thể phải được **định trước theo mục tiêu của tổ chức**, không tự coi các ví dụ là chuẩn bắt buộc từ OWASP hoặc CodeQL.

### 17.4. Khi cần rollback

Kích hoạt review/rollback khi:

- Critical TP trước được rule mới bỏ qua.
- Required query/rule execution fail.
- Rule mới tạo FP burden vượt budget và làm triage nghẽn.
- Scope thay ngoài change request.
- False-allow gate dẫn tới confirmed blocking issue.
- SARIF/normalizer mất evidence hoặc ingestion sai.
- CI token permissions thay đổi thiếu kiểm soát.
- DAST automation gây out-of-scope/side effects.

Rollback **không có nghĩa xóa findings mới** đã phát hiện: giữ evidence và triage cases thực. Có thể tạm quay về R1 gate trong khi tune R2, nhưng kết quả bảo mật R2 đã lộ cần được xem xét.

### 17.5. Exception để rollout sớm

Nếu policy cho phép staged exception, phải có **risk owner, scope, expiry, compensating controls và điều kiện phục hồi**. Không dùng waiver để tự đánh FP hoặc bỏ qua confirmed critical issues. Kết quả đo nên phân loại **approved exception** khác **valid clean**.

### 17.6. Khi rule upgrade gây change về count, không tự điều chỉnh baseline

Nếu R2 tăng alerts, một cách xử lý sai là nâng threshold gấp đôi mà không triage. Cách đúng:

- Xác định new TP/FP và rule family.
- Điều chỉnh routing/ownership/dedup.
- Xem review capacity.
- Nếu thay gate threshold, làm **policy replay** riêng.
- Theo dõi effect của cả hai interventions tách biệt.

### 17.7. Rule changes cần gắn phiên bản và tài liệu kỹ thuật

Mỗi release rule/query nên ghi:

~~~text
revision and date
change rationale and affected sources/sinks
fixture tests and lost-case checks
expected new detections and FP risks
source/build/language support matrix
rollout decision, owner and rollback reference
~~~

Không cần lưu token hoặc actual production customer data để duy trì audit.

## 18. Chất lượng đo lường trong CI/CD: chặn false improvement

### 18.1. Data pipeline có nhiều điểm có thể tạo “0 alerts” giả

~~~mermaid
flowchart TD
    A["Source/build/runtime input"] --> B["Semgrep / CodeQL / ZAP"]
    B --> C{"Required scan actually valid?"}
    C -->|Không| D["ASSESSMENT_QUALITY_GAP"]
    C -->|Có| E["Raw report + diagnostics"]
    E --> F{"Schema, provenance and coverage valid?"}
    F -->|Không| D
    F -->|Có| G["Normalize and canonical match"]
    G --> H["Triage and ground-truth evidence"]
    H --> I["Time series / comparative scorecard"]
    I --> J{"Policy & regression guardrails"}
    J --> K["Approve / hold / rollback / review"]
    D --> L["Retry/fix/review; retain valid partial signals"]
~~~

Không chuyển `scanner failed`, `query disabled` hoặc `ZAP only login` thành một mốc zero-result trên chart. Nếu raw report có một finding hợp lệ nhưng một module thiếu coverage, **giữ finding và quality gap cùng lúc**.

### 18.2. Quality gate và security gate là hai tầng riêng

**Quality gate** hỏi: nguồn đúng chưa, tool/rules/query chạy đủ chưa, coverage đúng chưa, report parse được chưa?

**Security gate** hỏi: có **confirmed issues vượt policy**, urgent unknowns, exceptions hay risk acceptance cần xử lý không?

Ví dụ:

~~~yaml
# Internal result schema.
assessment_summary:
  run_id: "RUN-APPSEC-045"
  source_sha: "correct-source-placeholder"
  rule_revision: "R2"
  execution: "COMPLETED"
  coverage: "PARTIAL"
  quality_reasons:
    - "PAYMENTS_MODULE_NOT_EXTRACTED"
  confirmed_findings:
    - "SEC-APP-042"
  security_reasons:
    - "CONFIRMED_UNFIXED_SQL_INJECTION"
  comparison_eligible_for_full_scope: false
  decision: "BLOCK_QUALITY_AND_SECURITY"
~~~

Không return sớm sau một lý do rồi làm mất lý do còn lại. Mỗi gate cần evidence/owner và decision contract riêng.

### 18.3. Một công cụ hợp lệ nhưng delivery lỗi

CodeQL có thể phân tích đúng và tạo SARIF valid, nhưng upload GitHub code scanning không thành vì quyền/plan/API:

~~~text
Analysis validity: PASS
Local SARIF integrity: PASS
Code scanning ingestion: FAIL
PR feedback requirement: NOT SATISFIED if mandatory
Detector trend inclusion: possible using local valid artifact
Operational delivery trend: failed, must remain visible
~~~

Không tự xóa findings vì UI không có alerts. Một phân tích đúng **không đồng nghĩa** tích hợp CI/feedback đã thành công.

### 18.4. Rule revision phải được pin cùng policy revision

~~~text
Run A:
  Semgrep rules R1
  policy P1
  detector outcomes counted as R1
  gate outcomes evaluated as P1

Run B:
  Semgrep rules R2
  policy P1
  detector difference isolates R2 (if scope/source same)

Run C:
  Semgrep rules R2
  policy P2
  gate difference may be due P2
~~~

Nếu cả rule và policy đổi, phải giữ từng chiều để không quy **block-rate drop** cho rule quality.

### 18.5. Phân biệt stale report và new report

Một CI collector có thể đọc `last-successful-report.json` khi current scan lỗi. Khi đó observed alert count lặp y hệt, làm chart “ổn định” giả. Validator cần kiểm tra **run ID, current source SHA, tool config revision, generation timestamp và artifact integrity**, không chỉ file tồn tại.

### 18.6. DAST là hoạt động có tác động lên môi trường

Để so trước–sau trên ZAP:

- Chỉ chạy authorized staging fixtures.
- Dùng cùng target build/role/scope khi đo passive rule.
- Ghi rate limit, 5xx, WAF, login, abort reasons.
- Không gửi traffic vượt ROE để đạt sample count.
- Không đổi crawler từ public sang authenticated mà gọi đó là “rule performance”.
- Active scan cần phê duyệt riêng, có stop/rollback.

**An toàn của staging/production có thể là một guardrail**, không được bỏ để làm số kết quả đẹp.

### 18.7. Không tự làm giả dữ liệu khi thiếu ground truth

Nếu chưa review, trường đúng là `NEEDS_INVESTIGATION`. Nếu một module chưa quét, trường đúng là `NOT_EVALUATED`. Nếu tool lỗi, trạng thái `FAILED`. Một dashboard không có giá trị nên hiển thị **N/A + lý do** thay vì đổ 0 và tính vào tổng.

### 18.8. Bảo vệ policy-as-code

Một PR từ branch không đáng tin có thể sửa Semgrep rules, CodeQL query selection, ZAP context, severity thresholds hoặc normalizer. Cần:

- Protected policy repository/branch và required reviewers.
- Independent validation checks dùng trusted version.
- Least-privilege CI tokens và fork trust boundary.
- Testcases cho false allow, missing report, schema error.
- Audit change history/rollback.

**Điểm so sánh chỉ đáng tin khi chính hệ thống đo không bị tùy ý sửa để đạt KPI.**

## 19. Runbook 12 bước đối chiếu một thay đổi rule hoặc policy

### Bước 1 — Xác định change request

Ghi rule/query/policy nào đổi, lý do, owner, phạm vi ảnh hưởng, version before/after và ai có quyền approve. Một request “giảm false positives” phải có những **positive controls không được mất**.

### Bước 2 — Chọn mục tiêu và metrics

Viết **primary**, **secondary**, **guardrails** và decision criteria trước. Đặt đơn vị phân tích: fixture case, canonical finding, PR hay completed assessment. Không để mục tiêu duy nhất là giảm raw alert count.

### Bước 3 — Đóng băng baseline/candidate metadata

~~~text
Source SHA / deployed digest:
Scanner engine/version:
Rule/query version:
Policy revision:
Required files/modules/routes/roles:
Fixture/ground-truth labels:
Normalizer version:
Available runner resources:
Evaluation owner/date:
~~~

Nếu không thể freeze tất cả, ghi những yếu tố thay và **không gọi kết quả là isolated causal effect**.

### Bước 4 — Kiểm tra A/A reliability

Chạy R1 hai lần cùng nguồn để phát hiện nondeterministic output, cache drift, query timeout, report parsing/normalization mismatch. Nếu A/A không ổn, chưa nên kết luận R2 làm kết quả thay.

### Bước 5 — Chuẩn bị positive/negative fixtures

Mỗi rule family cần:

- Known vulnerable cases.
- Known safe cases.
- Edge cases và realistic source patterns.
- Holdout cases độc lập khi có thể.
- Reviewer/label provenance.

Đối với policy gate, chuẩn bị **labeled PR/assessment states** (confirmed blocker, FP, missing scan, expired waiver, valid clean).

### Bước 6 — Chạy paired R1/R2 hoặc offline policy replay

Giữ same source, planned scope, engine khi phù hợp. Tách result folders/artifact IDs, không cho R2 làm thay existing required gate trong **shadow phase**.

### Bước 7 — Validate assessment quality

Với Semgrep: rules loaded/files evaluated. CodeQL: database extraction/query execution/SARIF. ZAP: approved staging/role/handler/passive completion. Failed/partial phải được **ghi riêng**, không thành zero.

### Bước 8 — Normalize và match case

Gắn canonical IDs qua source/sink/route/role/root cause, giữ original tool IDs/locations và result revisions. Phân loại **retained/newly detected/lost/FP resolved/FP introduced/moved/uncomparable**.

### Bước 9 — Triage và tính chỉ số

Reviewer xác nhận TP/FP/Unknown. Tính precision/recall **chỉ trên ground-truth benchmark** và mẫu số được định nghĩa. Đo execution cost, PR latency và triage burden trên comparable scope.

### Bước 10 — Kiểm tra time-series và các yếu tố gây nhiễu

Xem PR count, releases, source churn, query/scope drift, holidays/maintenance, team capacity, incident/feature flags. Nếu có comparator cohort đủ tin cậy, phân tích xu hướng có caveats; không gán nhân quả vô điều kiện.

### Bước 11 — Review guardrails và quyết định

~~~text
PASS:
  primary goal achieved
  source/coverage/comparability valid
  no unacceptable lost critical TP
  FP/performance budget within approved threshold
  policy false allow guardrail passes

HOLD / TUNE:
  inconclusive sample, excessive FP, integration gaps

ROLLBACK:
  lost critical detection, false allow, unsafe DAST or major quality regression
~~~

Approved exception cần người có quyền và expiry. Không “đổi metric” sau khi thấy fail để hợp thức hóa change.

### Bước 12 — Rollout theo giai đoạn, đo tiếp và lưu audit

Lưu change record, baseline/candidate artifacts, labeled cases, scorecard, owner approval, effective-at, rollout cohort và rollback reference. Sau rollout, theo dõi **real CI PR latency/triage/alerts/coverage và confirmed fixes**, không tự suy lab precision bằng production security level.

### 19.1. Runbook áp dụng thế nào nếu chỉ đổi policy?

Các bước giữ nguyên, nhưng thay detector paired scan bằng **offline gate decision replay**; ground truth ở mức **must block/allow/review**. Chỉ số primary là false allow/block và correct decision rate. Có thể dùng raw findings R1/R2 cùng source để replay, nhưng giữ nguyên detector input khi muốn cô lập policy.

### 19.2. Runbook áp dụng thế nào nếu chỉ đổi ZAP rule?

Giữ target/responding fixtures, proxy traffic và ZAP tool/add-on version nhất quán khi khả thi; chỉ thay passive rule. Nếu phải dùng live crawling, giữ same approved staging build, role, route inventory và stop conditions; báo những differences không kiểm soát được.

## 20. Case study: Semgrep R2 phát hiện thêm TP nhưng làm tăng FP và mất hai TP cũ

### 20.1. Bối cảnh mô phỏng

Một đội Java/Spring maintain các repositories liên quan orders và payments. Semgrep rule R1 tìm các SQL construction patterns; candidate R2 mở rộng data-flow/sanitizer handling. Team đồng thời muốn đổi CI policy để giảm số PR bị block vì raw alerts.

Để tránh confounding, AppSec **không đổi cả rule và gate cùng lúc**. Thiết kế gồm:

1. **Paired rule evaluation** R1 vs R2 trên fixed source/fixture.
2. **Independent gate policy replay** P1 vs P2 trên fixed labeled PR cases.
3. **Operational observation** sau khi staged rollout, với scope và version ghi đủ.

### 20.2. Dataset có ground truth

~~~yaml
# Dataset mô phỏng, không phải dữ liệu production.
benchmark:
  id: "JAVA-SQL-100"
  code_revision: "fixed-source-X"
  labeled_vulnerable_cases: 30
  labeled_safe_cases: 70
  total: 100
  tool_engine: "fixed-semgrep-engine-version"
  rule_versions: ["R1", "R2"]
  scope: "same evaluated Java source fixtures"
  reviewers: ["appsec-reviewer-A", "appsec-reviewer-B"]
~~~

**Không lấy chính scanner output làm nhãn vulnerable**; fixtures đã có expected behavior và reviewer code-path verification.

### 20.3. Confusion matrices đo được

| Case outcome | R1 | R2 |
| --- | ---: | ---: |
| True Positive | 18 | 24 |
| False Negative | 12 | 6 |
| False Positive | 14 | 18 |
| True Negative | 56 | 52 |
| **Tổng** | **100** | **100** |

Kiểm tra `TP+FN=30`, `FP+TN=70` cho cả R1/R2. Đây là **cùng một population**; không có biến thiên source/deployment.

### 20.4. Phân rã matched cases

Giả sử canonical matching cho:

| Nhóm | Số cases | Cách đọc |
| --- | ---: | --- |
| Known TP retained | 16 | R1 và R2 cùng bắt |
| Known TP lost | **2** | R1 bắt, R2 bỏ sót |
| Known TP newly caught | 8 | R1 miss, R2 bắt |
| Known FP retained | 11 | Cả R1/R2 đều báo sai |
| Known FP resolved | 3 | Chỉ R1 báo |
| Known FP introduced | 7 | Chỉ R2 báo |

Đối chiếu: R1 TP=16+2=18, R2 TP=16+8=24; R1 FP=11+3=14, R2 FP=11+7=18. Hai TP bị mất **không bị che** bởi tám TP mới bắt được.

### 20.5. Tính precision/recall và F1

\[
Precision_{R1}=\frac{18}{32}=56{,}25\%,
\qquad
Recall_{R1}=\frac{18}{30}=60\%.
\]

\[
Precision_{R2}=\frac{24}{42}\approx57{,}14\%,
\qquad
Recall_{R2}=\frac{24}{30}=80\%.
\]

\[
F1_{R1}=\frac{2\cdot18}{2\cdot18+14+12}
=\frac{36}{62}\approx58{,}06\%.
\]

\[
F1_{R2}=\frac{2\cdot24}{2\cdot24+18+6}
=\frac{48}{72}\approx66{,}67\%.
\]

Kết luận số học: R2 cải thiện recall **20 điểm phần trăm**, precision khoảng **0,89 điểm phần trăm** và F1 khoảng **8,60 điểm phần trăm** trong benchmark. Nhưng **FP tăng từ 14 lên 18** và **mất hai TP cũ**.

### 20.6. Review hai lost TP theo criticality

Giả sử một lost case là SQL injection high-impact tại payment handler, case còn lại ở internal test helper. Quyết định không được chỉ dựa F1 tăng:

- Với payment handler, **critical TP retention guardrail fail** ⇒ không đưa R2 thành required replacement rule.
- Với internal helper, xem ground truth, fixture, source/sink model và scope.
- Có thể **giữ R1 + chạy R2 ở shadow** để tiếp tục tìm 8 TP mới trong lúc sửa lost-case model.
- Nếu R2 thực sự tạo newly detected TP hữu ích, giữ/tạo remediation tickets có chứng cứ; **rollback detector không được tự xóa findings đó**.

Một biện pháp khác là bổ sung **compensating approved query** hoặc refine R2 để giữ old positives; phải kiểm tra lại toàn fixture set.

### 20.7. So độ trễ và chi phí review

Số ví dụ:

~~~text
R1:
  32 alerted labeled cases
  p95 fixture scan duration: 2.1 min
  reviewer burden: 14 FP candidates

R2:
  42 alerted labeled cases
  p95 fixture scan duration: 3.4 min
  reviewer burden: 18 FP candidates
~~~

Thời gian chỉ giả định, không phải benchmark Semgrep. Nếu PR SLO là 3 phút trong setup này, **R2 p95 3,4 phút** cần optimize/schedule review trước rollout. Đừng bỏ validation để ép SLO.

### 20.8. Replay policy gate tách khỏi rule change

Trên **20 PR fixture cases** đã được security owner gán nhãn:

~~~text
Ground truth:
  must-block: 5
  allow: 15

Old policy P1:
  correctly blocks: 5/5
  incorrectly blocks allowed cases: 2
  false allows: 0
  total blocked: 7

Candidate P2:
  correctly blocks: 4/5
  incorrectly blocks allowed cases: 0
  false allows: 1
  total blocked: 4
~~~

Policy P2 giảm false block từ 2 xuống 0, nhưng **cho lọt một must-block**. Block rate giảm `7/20=35%` xuống `4/20=20%` **không phải cải thiện bảo mật**. Nếu false-allow guardrail phải bằng 0, **P2 fail**.

### 20.9. Quan sát vận hành sau shadow

R2 chạy shadow trên cùng PR source SHA với P1 required gate. Dashboard giả định:

| Điều cần theo dõi | R1 required | R2 shadow | Diễn giải |
| --- | --- | --- | --- |
| Coverage of intended PR files | Valid | Valid | Comparable |
| Engine/query validity | Valid | Valid | No tool failure |
| New TP candidates | Baseline | 8 on benchmark | Needs reviewer |
| Lost TP cases | 0 relative to self | 2 | Guardrail fail |
| PR p95 | 2.1 min | 3.4 min | Performance regression |
| Existing release gate | P1 | Unchanged | No silent weakening |

Shadow output phải có **riêng rule version và artifact IDs**. Không upload duplicate results vào cùng check rồi cho scanner report count tăng giả.

### 20.10. Kết luận case study

~~~yaml
# Mẫu quyết định an toàn.
evaluation_result:
  id: "RULE-EVAL-042"
  primary_recall_improved: true
  new_verified_tp_cases: 8
  lost_previously_detected_tp_cases: 2
  introduced_fp_cases: 7
  fixed_source_comparable: true
  critical_tp_retention_guardrail: "FAIL"
  pr_performance_guardrail: "NEEDS_OPTIMIZATION"
  gate_policy_replay:
    new_false_allow: 1
    outcome: "REJECT_AS_PROPOSED"
  rule_decision: "HOLD_REQUIRED_ROLLOUT; RETAIN_R1; TUNE_R2"
  policy_decision: "REJECT_P2_UNTIL_FALSE_ALLOW_FIXED"
  findings: "PRESERVE_AND_TRIAGE_ALL_VERIFIED_NEW_TP"
~~~

Đây là trường hợp **một detector có cải thiện thực nhưng chưa đạt tiêu chí đưa vào chính sách**. Báo đúng trade-off, tránh kết luận nhị phân “R2 tốt hơn” hoặc “R2 tệ hơn” khi các chiều đo khác nhau.

### 20.11. Khi nào mới chuyển sang rollout?

Sau khi tune R2:

1. Chạy lại positive/negative/holdout fixtures trên same-source.
2. Xác nhận **không còn lost high-impact TP**.
3. FP/latency trong budget được duyệt.
4. CI policy replay không false allow blocking cases.
5. Các warnings/unknowns có owner và review plans.
6. Approver ghi change revision, rollout date và rollback procedure.
7. Theo dõi real CI operational metrics sau limited rollout.

**Không đổi R1→R2 và P1→P2 đồng thời** nếu muốn quy rõ nguyên nhân biến động. Nếu phải thực hiện cả hai vì ràng buộc vận hành, ghi **multi-intervention limitation**.

## 21. PoC 12 bước: đối chiếu rule và policy có thể nghiệm thu

PoC sử dụng **synthetic repositories, fixtures và CI test environment**. ZAP chỉ chạy nếu có **approved isolated staging và ROE**, không cần active scan để hoàn thành PoC.

### Bước 1 — Phạm vi và điều cấm

~~~yaml
# Nội bộ, không phải native Semgrep/CodeQL/ZAP config.
poc:
  name: "before-after-security-rule-and-policy-evaluation"
  target_source: "synthetic-java-repository"
  runtime: "approved isolated staging if authorized"
  detectors: ["semgrep", "codeql", "zap-passive-optional"]
  policies: ["gate-P1", "gate-P2"]
  prohibited:
    - "production active scanning without explicit ROE"
    - "real customer data/accounts/tokens"
    - "mutating actions outside test fixtures"
  deliverables:
    - "evaluation charter"
    - "source and scope manifests"
    - "R1 and R2 raw reports"
    - "normalized matched-case matrix"
    - "policy replay outcomes"
    - "scorecard and rollback decision"
~~~

Không có ROE thì ghi `ZAP_RUNTIME_NOT_EVALUATED` và vẫn có thể hoàn thành phần SAST/policy offline; **không tự mở rộng quyền**.

### Bước 2 — Freeze source và nhãn ground truth

Tạo repository fixture X với **30 known vulnerable cases, 70 known safe cases**, gồm direct/helper SQL flows, prepared statements, sanitizer and validation variants, changed-line fingerprints. Labels phải được thiết kế và review độc lập với R1/R2.

### Bước 3 — Pin môi trường

Ghi Semgrep engine/ruleset, CodeQL CLI/query pack/build mode, Java modules, normalizer version, CI runner, source commit; nếu ZAP được phép thì thêm staging image digest, add-ons, browser, role/context và ROE.

### Bước 4 — Chạy A/A baseline

Chạy R1 **hai lần** trên source X với cùng settings. So canonical results và diagnostics. Nếu khác do parser, cache, timeouts hoặc fingerprint drift, sửa measurement reliability trước khi R2 được đánh giá.

### Bước 5 — Chạy paired R1 và R2

~~~text
RUN-A: source X, engine E1, rules R1, config C1
RUN-B: source X, engine E1, rules R2, config C1

Validate: expected source scope, loaded rules,
          completed analysis, reports and provenance.
~~~

Không biến rule load failure thành empty findings. Lưu original outputs riêng theo run IDs.

### Bước 6 — Đo CodeQL Q1/Q2 khi có source Java

Với fixtures `api`, `domain`, `payments`:

1. Database extract cùng source commit.
2. Xác minh đủ expected modules.
3. Phân tích approved queries Q1/Q2 tương thích với database.
4. Lưu query diagnostics và SARIF.
5. Fault injection: bỏ `payments`; expected `COVERAGE_PARTIAL`, không tính CodeQL full comparison pass.

Một SARIF `results: []` không hợp lệ cho full-scope khi thiếu module.

### Bước 7 — ZAP passive rule A/B nếu được cấp phép

Dùng test staging R8, same route/role/HTTP fixture responses; thay đúng passive ruleset khi khả năng replay hoặc controlled retest của ZAP version hỗ trợ. Không chạy active scan ngoài ROE. Test session expired/WAF soft error; expected **not evaluated**, không phải secure.

### Bước 8 — Normalize và match cases

| Case | Ground truth | R1 | R2 | Classification |
| --- | --- | --- | --- | --- |
| SQL-01 | Vulnerable | Detect | Detect | Retained TP |
| SQL-02 | Vulnerable | Miss | Detect | Newly caught TP |
| SQL-03 | Vulnerable | Detect | Miss | Lost TP |
| SQL-04 | Safe | Alert | No alert | Resolved FP |
| SQL-05 | Safe | No alert | Alert | Introduced FP |

Giữ original rule IDs/locations, normalize root cause và nhận diện line moves; không tự gọi một result location mới là vulnerability mới.

### Bước 9 — Tính metrics và guardrails

~~~text
TP / FP / FN / TN
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
Newly caught, retained, lost TP per severity
Introduced and resolved FP
PR execution p50/p95, memory and triage cost
Source/query/route quality + actual coverage
~~~

Không tính `TP/(TP+Unknown)` thành precision hoặc dùng unknown làm negative; với real repo không biết toàn bộ vulnerabilities nên không tự công bố real-world recall.

### Bước 10 — Replay policy trên 20 PR cases

~~~text
Known must-block: 5
Known allowed after valid assessment: 15

Evaluate gate P1 on all 20
Evaluate gate P2 on exactly same inputs
Review all decision disagreements
Block candidate policy if it falsely allows must-block cases
~~~

Thêm case scanner skipped, malformed SARIF, wrong source SHA, expired waiver để đo **assessment-quality false allow**, không chỉ confirmed findings.

### Bước 11 — Quan sát shadow rollout

R2 chạy ở shadow mode trên **same PR SHA** với R1 vẫn là required gate. Theo dõi valid PR scan count, alerts per comparable PR, reviewed TP/FP/Unknown, lost cases, PR p95, ingestion failures và reviewer backlog. Ghi effective-at/rule version mỗi run.

### Bước 12 — Quyết định và rollback

~~~text
Evaluation ID, owner and approval:
Change type and rule/policy revisions:
Comparator and source/fixture provenance:
Tool/query/normalizer versions:
Matched-case counts and reviewed labels:
Precision/recall/critical TP retention:
Execution and triage budget:
Gate false allow/false block:
Quality failures and source/DAST coverage:
ROE and safe-stop status when relevant:
Decision: APPROVE / HOLD / TUNE / REJECT / ROLLBACK
Rollback reference, owners and follow-up:
~~~

PoC này kiểm chứng **quy trình đo lường và guardrails**, không bảo đảm detector có cùng recall/precision trên mọi ứng dụng thực tế.

### 21.1. Fault injection matrix

| Test | Synthetic fault | Expected |
| --- | --- | --- |
| Q01 | R2 ruleset không load | Invalid, not zero alerts |
| Q02 | CodeQL thiếu payments module | Full-scope comparison invalid |
| Q03 | SARIF nhiều runs, parser chỉ đọc run 0 | Parser test fail |
| Q04 | Source SHA khác giữa hai runs | Comparability gap |
| Q05 | Severity mapping đổi | Separate policy trend |
| Q06 | Suppression che known critical TP | Retention guardrail fail |
| Q07 | Finding line moved | Canonical case retained |
| Q08 | ZAP browser chỉ vào login | Protected role not evaluated |
| Q09 | WAF 403 thay handler response | Handler evidence missing |
| Q10 | PR gate cho phép required scanner skip | False allow regression |
| Q11 | R2 tạo FP flood | Review workload guardrail fail |
| Q12 | Expired waiver vẫn được allow | Policy regression |
| Q13 | Raw report upload 403 | Ingestion gap, findings retained |
| Q14 | A/A R1 không ổn định | Measurement reliability failed |

Mọi faults chỉ được inject trên **fixtures/test CI**, không phá hoạt động production hay truy cập hệ thống bên ngoài ROE.

## 22. Bài tập tình huống A–Z và gợi ý trả lời

Mỗi tình huống là mô phỏng. Hãy chỉ ra: **(1) điều gì thực sự thay đổi; (2) phép so nào công bằng; (3) metric/guardrail nào cần xem; (4) kết luận được phép phát biểu**.

### Tình huống A — Semgrep alerts tăng gấp đôi

R1 có 40 alerts, R2 có 80, cùng repository nhưng chưa đối chiếu source SHA.

**Gợi ý:** Chưa được kết luận 40 new vulnerabilities. Cố định source SHA, engine và file scope; normalize case IDs, review TP/FP/Unknown rồi mới nói rule effect.

### Tình huống B — New TP đã có trong source từ trước

R2 phát hiện một SQL injection trên commit X; R1 không thấy trên cùng commit X.

**Gợi ý:** `NEWLY_DETECTED_TP` trong paired replay, **không phải newly introduced bug**. Xác minh source→sink và lên remediation, lưu detection improvement.

### Tình huống C — Một confirmed critical TP biến mất

R2 có 10 TP mới nhưng miss một confirmed critical case trước R1 nhận.

**Gợi ý:** Critical TP retention guardrail fail. Hold/rollback R2 as required rule, giữ findings mới, tune sanitizer/source model rồi retest; aggregate recall tăng không xóa regression.

### Tình huống D — Raw alerts giảm do ignore toàn repo

Một PR thêm ignore pattern cho `src/**`, alert count từ 50 còn 2.

**Gợi ý:** Scope/coverage shrink, không là remediation. Reject false improvement, test required files actually scanned, protected review và re-run.

### Tình huống E — CodeQL không extract payments module

SARIF trả `results: []`; baseline đầy đủ 3 modules, candidate chỉ extract 2.

**Gợi ý:** `EXTRACTION_PARTIAL`. Không so full-scope alerts và không gắn zero clean. Sửa build/extraction hoặc report intersection scope với gap rõ.

### Tình huống F — Query pack được nâng

CodeQL Q2 tạo thêm 12 alerts, không có source changes, query suite có 5 rules mới.

**Gợi ý:** Tách new query coverage khỏi existing query matches; version query packs, review cases, giữ newly detected vs existing canonical case. Không gọi “12 lỗ hổng mới phát sinh”.

### Tình huống G — SARIF parser chỉ lấy run đầu

Baseline SARIF có 1 `runs[]`; R2 có 3 runs, parser chỉ đọc `runs[0]`.

**Gợi ý:** Report-normalization defect. Parse toàn required runs với schema tests; trend từ parser hiện tại invalid, không phải R2 giảm detection.

### Tình huống H — ZAP từ anonymous sang authenticated

ZAP public baseline trước thấy 10 routes, sau chạy login A thấy 50 routes.

**Gợi ý:** Scope/identity coverage expansion; không coi 40 routes mới là hiệu quả passive rule. So public intersection riêng và báo protected coverage mới cùng principal/handler evidence.

### Tình huống I — ZAP thấy login HTML 200

Protected API trả 200 HTML login page sau session expiry, dashboard tính route evaluated.

**Gợi ý:** Auth baseline invalid, `NOT_EVALUATED_FOR_PROTECTED_SCOPE`. Xác minh content type, fixture identity, handler và reset đúng ROE.

### Tình huống J — WAF 403 được tính AuthZ success

User B request object A, edge WAF chặn trước backend.

**Gợi ý:** Không chứng minh app AuthZ. Cần owned fixtures, đúng identity B, object A tồn tại và handler decision evidence; không bypass WAF không được phép.

### Tình huống K — PR gate block rate giảm

Sau thay policy, block rate từ 20% xuống 5%, developer vui nhưng unknown findings tăng.

**Gợi ý:** Tính correct/false block và false allow trên labeled cases, kiểm tra severity mapping, suppression, missing scans và unknown backlog. Block-rate thấp không chứng minh security tốt hơn.

### Tình huống L — False-positive suppression mới

Rule R2 có ít alerts hơn vì policy suppress mọi trường hợp `safe-helper`, trong đó có một path dễ bị bypass.

**Gợi ý:** Test positive/negative fixtures cho helper/guard; giữ raw pre-suppression results. Nếu suppress che TP, security regression fail; không gọi FP giảm là improvement khi chưa xác minh.

### Tình huống M — Result fingerprint đổi

Một import Java mới làm line dịch 20 dòng; scanner báo finding “mới” dù source–sink không đổi.

**Gợi ý:** Canonical matching theo semantic root cause/path/sink, không chỉ line number. Phân loại `MOVED`, tránh duplicate issue/remediation.

### Tình huống N — Hai công cụ cùng phát hiện một lỗi

Semgrep và CodeQL cùng báo unsafe SQL query ở một helper.

**Gợi ý:** Có thể là **hai observations của một canonical root cause**, không nhất thiết hai vulnerabilities. Giữ per-tool TP evidence và một remediation case khi reviewer xác minh.

### Tình huống O — Số alerts/PR giảm do PR tăng

Trước 100 alerts trong 100 PR; sau 150 trong 300 PR.

**Gợi ý:** Raw tăng 50%, rate giảm từ 1,0 xuống 0,5 alerts/PR. Chưa suy code an toàn hơn; xét scope, changes, severity, TP/FP, cohorts.

### Tình huống P — Sample chỉ review High

R2 có 1.000 alerts, team review 20 High và báo precision 95%.

**Gợi ý:** Precision chỉ cho **reviewed High subset**; 980 alerts unknown. Cần sampling method/strata và confidence, không tự ngoại suy.

### Tình huống Q — A/A cho kết quả khác nhau

R1 chạy hai lần cùng code, một lần 30 findings, lần sau 24.

**Gợi ý:** Measurement reliability chưa đạt. Kiểm tra engine/cache/timeout/fingerprint/normalizer/source identity trước khi so R1–R2.

### Tình huống R — Source thay giữa hai lần quét

R1 trên commit A, R2 trên commit B đã sửa SQL injection.

**Gợi ý:** Không cô lập rule effect. Paired replay R1/R2 trên cùng A hoặc B, còn fix verification đo riêng với artifact B.

### Tình huống S — Severity remapping làm High tăng

Rule text không đổi, policy chuyển 20 Medium alerts thành High.

**Gợi ý:** Original tool detections không đổi; priority distribution thay. So detector case trend và policy-mapped severity trend riêng.

### Tình huống T — SAST chỉ đánh changed files

R1 là full CodeQL, R2 chỉ chạy limited source paths; alerts giảm 70%.

**Gợi ý:** Không comparable full-scope. Same-scope rerun, hoặc report intersection + missing critical modules; không kết luận improved precision.

### Tình huống U — Scanner outage bị parse thành empty report

Semgrep không load rule pack, wrapper dùng `continue-on-error` rồi collector sinh `[]`.

**Gợi ý:** Assessment-quality failure, không zero findings. Gate chặn/review theo policy, báo outage và last-valid freshness; retry bounded sau sửa nguyên nhân.

### Tình huống V — PR p95 tăng sau rule change

R1 chạy p95 2 phút, R2 7 phút; benchmark TP tăng.

**Gợi ý:** Security detection improvement và performance regression cùng tồn tại. Xem PR SLO, queue/capacity, tune schedule hoặc staged rollout, không bỏ required critical rule chỉ để nhanh.

### Tình huống W — Fix verification bằng finding disappearance

Finding biến mất sau khi CodeQL query model thay, chưa sửa code.

**Gợi ý:** Không gọi `FIXED_VERIFIED`. Test same-source R1/R2 cho query regression, sau đó fix commit + regression trên đúng artifact.

### Tình huống X — Dashboard chọn tuần đẹp nhất

Team lấy tuần trước có 100 alerts (peak) và tuần sau 30 alerts (quiet week), bỏ 6 tuần còn lại.

**Gợi ý:** Selection bias/regression to mean. Dùng pre-registered windows, show all time buckets, PR/release volumes và outliers minh bạch.

### Tình huống Y — Policy waiver hết hạn vẫn cho allow

Candidate gate mới coi mọi waiver ở trạng thái accepted bất kể expiry.

**Gợi ý:** False allow policy regression. Offline replay với expired waiver fixture, enforce approval/scope/expiry; scanner outage waiver không tự là risk acceptance.

### Tình huống Z — Team muốn quét production để đủ DAST sample

ZAP staging có ít HTTP fixtures, nhóm đề xuất active scan production để tăng sample và dễ thấy trend.

**Gợi ý:** Không chạy ngoài ROE. Xây synthetic staging fixtures/approved recorded traffic, báo hạn chế sample; **tính hiệu lực đo không biện minh việc vượt quyền hoặc gây side effects**.

## 23. Checklist đánh giá xu hướng trước–sau

### 23.1. Xác định thay đổi

- [ ] Có change request, owner, rationale và approver.
- [ ] Biết thay **rule/query/model, tool engine, policy, scope hay source code**.
- [ ] Ghi baseline và candidate revisions, effective-at UTC.
- [ ] Có evaluation charter trước khi xem kết quả.
- [ ] Primary/secondary/guardrail metrics được định nghĩa rõ.
- [ ] Có pre-defined PASS/HOLD/ROLLBACK criteria.
- [ ] Có rollback reference và staged rollout plan.
- [ ] Không thay nhiều controls đồng thời mà không báo multi-intervention limitation.

### 23.2. Mẫu và ground truth

- [ ] Cùng source/deployment được dùng khi muốn đo rule-only effect.
- [ ] Paired cohort có cùng required scanner scope.
- [ ] Positive/negative fixtures phản ánh framework/code paths thực tế.
- [ ] Ground truth do reviewer/behavior verified, không từ scanner tự khai.
- [ ] Có holdout cases hoặc tránh overfit vào test fixture tác giả rule viết.
- [ ] Có known critical cases và guardrail TP retention.
- [ ] Có A/A baseline reliability test.
- [ ] DAST cases chỉ nằm trong authorized target/ROE.
- [ ] Sample size, sampling method và unknown labels được công bố.
- [ ] Không coi NOT_EVALUATED là TN hoặc zero finding.

### 23.3. Semgrep và CodeQL

- [ ] Semgrep engine/mode và ruleset version được pin/ghi.
- [ ] Semgrep actual files evaluated và ignore changes được xác minh.
- [ ] Rule syntax/parser/errors không được im lặng bỏ qua.
- [ ] CodeQL source SHA/build mode/JDK được lưu.
- [ ] CodeQL database extraction có expected vs actual modules.
- [ ] Required queries/query packs thực chạy đủ và diagnostics được xem.
- [ ] CodeQL model source/sink/sanitizer changes có regression fixtures.
- [ ] SARIF version, runs, rules, results và locations được parse đúng.
- [ ] Report empty chỉ được coi valid zero khi scope/query execution hợp lệ.
- [ ] SARIF upload/host ingestion outcome tách khỏi analysis outcome.
- [ ] Scanner lỗi hoặc query disabled không được hiểu là finding fixed.

### 23.4. ZAP và runtime

- [ ] DAST chỉ dùng staging/host được phép trong ROE.
- [ ] ZAP core/add-ons/browser/driver versions được ghi.
- [ ] Passive và active scan modes được phân biệt.
- [ ] Scope/host/route/method và role/context có comparable baseline.
- [ ] Approved test accounts có positive auth baseline.
- [ ] Application handler reached được xác minh khi cần.
- [ ] 200 login HTML, 302 auth redirect, 403 WAF, 429 không tính route evaluated.
- [ ] Browser/SPA route coverage khác HTTP backend operation coverage.
- [ ] Active DAST không tự bật vì muốn có nhiều mẫu.
- [ ] Có request budget, stop conditions, cleanup và no production secrets.
- [ ] New route coverage được báo riêng detector-effect matched cohort.

### 23.5. Normalization và triage

- [ ] Original tool rule IDs và severity được giữ.
- [ ] Canonical case identity xét root cause/source/sink/route.
- [ ] Line moves không bị counted newly introduced vulnerability.
- [ ] Cross-tool duplicates không làm remediation backlog tăng giả.
- [ ] Retained/new/lost/FP-resolved/FP-introduced/uncomparable phân loại đầy đủ.
- [ ] TP/FP/FN/TN tính trên labeled benchmark.
- [ ] Unknown/unreviewed count và age luôn hiển thị.
- [ ] Precision/recall có denominator đúng và sampling caveat.
- [ ] Không gọi reviewed FP share là false-positive rate trên safe population.
- [ ] Fix verification dùng same artifact/fixture/relevant rule và regression.
- [ ] Severity mapping changes được báo khác actual detector changes.

### 23.6. CI policy, gates và rollout

- [ ] Gate P1/P2 được offline replay trên cùng labeled PR cases.
- [ ] False allow/block và review-required decisions được tính riêng.
- [ ] Scanner failed/skipped/partial không trở thành silent allow.
- [ ] Waiver expired được test như required negative control.
- [ ] Accepted risk khác scanner outage waiver.
- [ ] Security gate tách assessment quality gate.
- [ ] Critical TP lost tạo HOLD/rollback dù aggregate metrics tăng.
- [ ] R2 shadow không che results/required gate R1.
- [ ] PR p50/p95, reviewer load và runtime costs nằm trong guardrails.
- [ ] Ruleset/threshold/suppression change có protected approvals.
- [ ] Rollback giữ newly detected genuine findings để triage.
- [ ] Reports và CI comments được redact/limited by ACL.

### 23.7. Trend, dashboard và quản trị

- [ ] Before/after windows và burn-in được chốt trước.
- [ ] Dashboard có metric dictionary/tử số/mẫu số/time unit.
- [ ] Đo cả counts và rates, không chọn số đẹp nhất.
- [ ] Service/language/rule family cohorts được phân tầng.
- [ ] PR/release/churn/feature flag/maintenance/incident events có annotation.
- [ ] Scanner failures, stale reports và missing coverage xuất hiện trên chart.
- [ ] Có cohort-size, uncertainty và sampling limitations.
- [ ] Không khẳng định causality khi nhiều biến không kiểm soát.
- [ ] Không dùng block-rate decrease hoặc low-alert count làm security quality score.
- [ ] Có owner action cho unknowns và incomplete cases.
- [ ] Mỗi plotted point truy xuất được raw run IDs và revisions.
- [ ] Quyết định final có APPROVE/HOLD/REJECT/ROLLBACK rõ ràng và lý do.

## 24. Tài liệu tham khảo và các giới hạn cần kiểm tra

Các đường dẫn sau là nguồn để người triển khai **đối chiếu phiên bản/tính năng thực**, không phải chứng nhận mọi ví dụ/lệnh trong bài đã chạy. Bài học này không thực thi Semgrep, CodeQL, ZAP, build Java hoặc data-analysis scripts.

1. [Semgrep Documentation](https://semgrep.dev/docs/) — rule syntax, scanning modes, configuration, findings và tích hợp.
2. [Semgrep Rules](https://semgrep.dev/docs/writing-rules/overview/) — nguồn, patterns và quy trình viết/kiểm thử rule theo version.
3. [Semgrep CI/CD](https://semgrep.dev/docs/semgrep-ci/overview/) — setup, mode, CI behavior và limitations.
4. [CodeQL Documentation](https://codeql.github.com/docs/) — databases, queries, models, query writing và results.
5. [CodeQL CLI Manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — commands và flags theo bản CLI.
6. [CodeQL Queries](https://codeql.github.com/docs/writing-codeql-queries/about-codeql-queries/) — cách hiểu rule/query và sources/sinks.
7. [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — SARIF ingestion, alert management, branch/PR mapping theo host/plan.
8. [OASIS SARIF 2.1.0 Specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — schema của runs, rules, results, locations, fingerprints.
9. [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — ZAP modes, reports, proxy và scanning concepts.
10. [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan jobs và constraints theo add-on.
11. [OWASP ZAP Passive Scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scan-rules/) — passive rules và version-specific coverage.
12. [OWASP ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged scan behavior và CI usage.
13. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử runtime, session và authorization.
14. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — xác minh source findings và root causes.
15. [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — control requirements, business authorization ground truth.
16. [OWASP SAMM](https://owaspsamm.org/) — chương trình verification, governance và maturity.
17. [NIST SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — secure development, verification và remediation.
18. [FIRST CVSS](https://www.first.org/cvss/) — severity technical scoring, không đồng nghĩa criticality hay raw alert count.
19. [GitHub Actions Documentation](https://docs.github.com/en/actions) — workflow triggers, permissions, required checks, CI outcomes.
20. [GitLab CI/CD Documentation](https://docs.gitlab.com/ci/) — pipeline config/artefacts, permissions, reporting tùy môi trường.
21. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — pipeline stages, failure handling, artifact provenance.
22. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/) — thống kê thực nghiệm, sampling, estimation và caveats.

### 24.1. Những điều không được mặc định

- **Semgrep engine/mode** nào cũng hỗ trợ cùng rule/taint semantics, JSON schema hoặc license capability.
- **CodeQL** nào cũng có same language/build mode/query pack hoặc SARIF ingestion trong mọi host.
- **ZAP passive replay** có thể thực hiện y hệt trên mọi add-on/version hoặc browser có sẵn trong mọi runner.
- **Source code scan** là tương đương với **runtime deployed API coverage**.
- **TP/FP review** luôn đại diện cho tất cả alerts chưa review.
- **Hai time-series thay đổi** chứng minh quan hệ nhân quả nếu còn confounders.
- **Một CI status xanh** chứng minh rules/queries/coverage/report đã hợp lệ.
- **Mức ít alerts hơn** đồng nghĩa ứng dụng có ít lỗ hổng thật hơn.

Với triển khai thật, gắn evidence cho mỗi điều kiện dưới dạng **SUPPORTED / NOT_SUPPORTED / NOT_TESTED / CONDITIONALLY_SUPPORTED** trên environment/version đã kiểm tra.

### 24.2. Tính riêng tư và quyền kiểm thử

SARIF/JSON reports, ZAP HTTP history, Java source snippets và PR annotations có thể chứa token/PII. Chỉ giữ logs/redacted evidence ở storage có ACL/retention phù hợp. Những negative authentication/authorization tests cần test identities và data fixtures do chủ sở hữu cho phép; không thử trên account người dùng thật. Đối chiếu trend **không bao giờ là lý do** để scan vượt ROE.

## 25. Ghi nhớ

**Đối chiếu xu hướng trước và sau thay đổi quy tắc hoặc chính sách là đánh giá một thay đổi của hệ thống đo lường và ra quyết định — không phải chỉ trừ hai tổng alert.** Hãy bắt đầu từ **change request, baseline/candidate revisions, fixed source/fixture hoặc comparable cohort, scope/denominator, thời điểm effective-at, ground truth và guardrails**. Với **Semgrep**, phân biệt rule/engine/exclusions; với **CodeQL**, kiểm tra database extraction/query packs/SARIF; với **ZAP**, kiểm soát target staging, role, traffic, passive/active mode và ROE. Chuẩn hóa **canonical cases**, tách **newly detected, lost TP, resolved/introduced FP, duplicates, unknown và not evaluated**. Tính **precision/recall chỉ khi có labeled benchmark**, nhìn **counts cùng rates** với mẫu số và thời gian phù hợp, đồng thời hiển thị **tool failures, coverage gaps, ingestion issues, PR latency, triage backlog và policy false allows**. Một rule có thể tăng recall nhưng chưa đạt rollout nếu mất critical TP; một gate cho phép nhiều PR hơn có thể xấu đi nếu allow confirmed blocker. **Không biến scanner failure thành zero results, không coi finding biến mất là fix, và không dùng ít alerts hơn như bằng chứng ứng dụng an toàn hơn.** Kết luận tốt phải nói rõ **điều gì cải thiện, điều gì xấu đi, điều gì chưa biết, evidence nào hỗ trợ và ai chịu trách nhiệm APPROVE, HOLD, TUNE hoặc ROLLBACK**.
