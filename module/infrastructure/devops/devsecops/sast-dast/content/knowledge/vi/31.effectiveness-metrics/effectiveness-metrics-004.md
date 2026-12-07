# Theo dõi sai dương, bỏ sót đã biết và chi phí kiểm chứng

Một pipeline Java/Spring và TypeScript chạy **Semgrep, CodeQL và OWASP ZAP** trả về 240 cảnh báo trong tuần. Nhóm vận hành công bố “đã phát hiện 240 lỗ hổng” và xếp hạng hiệu quả dựa trên số lượng alerts. Sau khi kỹ sư xác minh, có 60 alerts trùng cùng root cause, 80 alerts không đúng theo claim của rule, 70 alerts còn thiếu bằng chứng và chỉ 30 observations đóng góp vào các lỗ hổng thật khác nhau. Trong khi đó, một bài kiểm thử phân quyền giữa hai tài khoản cùng role phát hiện **BOLA** mà cả ba scanners chưa chỉ ra. Cùng lúc, người review mất nhiều giờ để truy lại commit, đăng nhập staging và dựng dữ liệu thử nghiệm.

Vấn đề không nằm ở chỗ scanner nào “tốt” hay “xấu” mà ở **đơn vị đo, nguồn sự thật, độ bao phủ và chi phí xác minh**. Một báo cáo đáng tin phải phân biệt **alert**, **observation**, **logical finding**, **true positive (TP)**, **false positive (FP)**, **known false negative (FN đã biết)**, **chưa kết luận**, **không được quét**, **đã xử lý** và **đã kiểm chứng bản sửa**. Nếu không phân biệt, tỷ lệ false positive (FPR) hay recall có thể trông đẹp dù nhóm đang bỏ sót lỗi nghiêm trọng.

Bài thuộc chương **Đo lường hiệu quả** của module **DEVSECOPS_SAST_DAST**, phục vụ mục tiêu phân biệt **SAST** và **DAST**, đọc/xác minh lỗ hổng và triển khai **Semgrep, CodeQL, OWASP ZAP trong CI/CD**. Trọng tâm là **theo dõi sai dương, bỏ sót đã biết và chi phí kiểm chứng** để điều chỉnh kỹ thuật, rule, con người và gate mà không biến số liệu thành động cơ che lỗ hổng.

> **Quy ước:** Tên người dùng, dự án, đường dẫn, kết quả scan, chi phí, số liệu và phần lớn rule IDs trong bài là **dữ liệu giả lập**. Các lệnh/script là ví dụ cần chỉnh theo phiên bản và môi trường được cấp phép; không có phép scan nào thực sự chạy khi biên soạn. Chỉ test trên repository, staging và dữ liệu đã được cho phép; không đưa token, cookies, source bí mật hay PII vào bảng tính/report công khai. Với các tính năng phụ thuộc phiên bản/edition của Semgrep, CodeQL, ZAP, kiểm tài liệu chính thức và capability thực trước khi đưa số đo vào KPI.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **alert instance, scanner observation, logical vulnerability/root cause** và hiểu vì sao alert count không phải vulnerability count.
2. Định nghĩa **TP, FP, FN đã biết, TN chỉ trong tập có ground truth hữu hạn**, **UNKNOWN**, **INCONCLUSIVE**, **NOT_RUN** và **COVERAGE_GAP**.
3. Tính **precision/positive predictive value (PPV)** trên findings đã adjudicate và nêu rõ mẫu/denominator.
4. Tính **recall/sensitivity trên bộ ca có ground truth** nhưng không suy tỷ lệ bỏ sót của toàn production khi chưa có universe và phương pháp kiểm.
5. Phân biệt **FPR = FP/(FP+TN)** với **false discovery proportion = FP/(TP+FP)**; không gọi nhầm PPV complement là FPR.
6. Theo dõi **known false negatives** từ synthetic fixtures, red-team findings có xác minh, production escapes, manual review và các công cụ bổ trợ.
7. Đánh giá **coverage theo files, languages, rules, entrypoints, source–sink paths, identities/tenants/roles, API routes, scanner modes**.
8. Thiết kế **triage taxonomy**, evidence ledger, rule-level và tool-level metrics có provenance.
9. Đo **reviewer effort**, **cost per validated issue**, **cost of false positives**, chi phí tái hiện, remediation và retest.
10. Xây dashboard/report cảnh báo khi **FP tăng, known FN tăng, scanner coverage giảm hoặc chi phí kiểm chứng vượt ngân sách**.
11. Dùng kết quả đo để cải thiện custom models/rules, sampling, CI feedback và policy mà **không suppress lỗi để làm KPI đẹp**.
12. Tích hợp Semgrep/CodeQL/ZAP và QA API theo risk path, kiểm kết quả trước/sau một lần sửa.
13. Nhận diện **selection bias, verification bias, duplicate inflation, survivor bias, class imbalance và Simpson’s paradox** trong báo cáo hiệu quả.
14. Lập bộ mẫu kiểm thử an toàn, quy trình hai reviewers, SLA và quy tắc xử lý issue vẫn chưa có bằng chứng.

## 2. Đơn vị đo: alert, observation, logical issue và root cause

Trước khi tính tỷ lệ, thống nhất **đơn vị**. Một scanner có thể trả cùng cảnh báo ở nhiều URL, code locations, rules hoặc các lần chạy; dashboard có thể biến một lỗi thành nhiều mục.

| Đơn vị | Ví dụ | Mục đích | Bẫy |
|---|---|---|---|
| **Raw alert instance** | ZAP báo missing header ở 15 URLs | Quan sát kỹ thuật, đo noise/report volume | 15 URL không tự là 15 vulnerabilities |
| **SAST observation** | Semgrep match tại `OrderService.java:70` | Bằng chứng của một rule/location/path | Hai tools có thể thấy cùng một root cause |
| **Logical finding** | Một SQL injection từ request `q` tới raw SQL | Đơn vị triage và remediation | Đòi quy tắc grouping rõ |
| **Root cause** | API `RawQueryBuilder` cho phép nối SQL string | Nhóm các instances có thể sửa cùng một thay đổi | Không gộp các trust boundaries khác biệt nếu cần test riêng |
| **Vulnerable risk path** | HTTP→service→repository→SQL, cụ thể caller và sink | Đo liệu đường nguy hiểm được bao phủ | Không thể suy đủ path chỉ từ file scan |
| **Test scenario** | User A truy cập document private của B | Ground truth cho một điều kiện | Kết quả còn phụ thuộc identity/fixture |
| **Scan run** | Tool + version + ruleset + commit + config | Provenance và trend | Lặp quét cùng commit không tạo lỗi mới |
| **Security case** | Ticket có owner, severity, root cause, evidence | Theo dõi SLA và cost-to-fix | Không đồng nhất tracker ticket với scanner alert |

### 2.1. Vì sao không cộng số alerts của các tool?

Giả sử:

- Semgrep phát hiện chuỗi SQL không an toàn ở `OrderService.java:70`.
- CodeQL trả path `HTTP input → OrderService → JdbcTemplate`.
- ZAP thấy response bất thường của endpoint staging với marker test.
- SonarQube đưa issue tại JDBC call.

Bốn observations có thể thuộc **một logical SQLi finding**. Đếm 4 TP ở mức alert không sai nếu bảng ghi rõ “TP observations” nhưng **không được gọi 4 vulnerabilities độc lập**. Dùng hai cột riêng: số observations và số logical root causes được xác nhận.

### 2.2. Khi không được gộp nhầm?

Hai HTTP endpoints cùng tới một sink nhưng có **nguồn, quyền caller hoặc cách sanitize khác** có thể đại diện hai risk paths với kết luận khác. Một endpoint có owner guard, endpoint còn lại không. Nếu gộp chỉ theo file/line, đội có thể bỏ qua đường chưa sửa. Quy tắc grouping cần ghi **source class + sink semantics + entrypoint + affected asset/tenant policy + root-cause relationship**.

### 2.3. Bản đồ dữ liệu gợi ý

```mermaid
flowchart TD
    A["Raw tool runs\nSemgrep / CodeQL / ZAP"] --> B["Observations\nrule, path, URL, location"]
    B --> C["Normalize + deduplicate"]
    C --> D["Logical findings / risk paths"]
    D --> E["Manual adjudication\nTP / FP / UNKNOWN"]
    F["Verified known-vulnerable test scenarios"] --> G["Coverage + known FN register"]
    E --> H["Cost and effectiveness metrics"]
    G --> H
    H --> I["Rule/model tuning and CI policy"]
    I --> A
```

**Không dùng số lượng observation làm mẫu số thay cho số finding đã xác minh.**

## 3. Định nghĩa TP, FP, FN và kết quả chưa biết

Với một **giả thuyết phát hiện rõ** (rule claim) và một **universe có ground truth**, các nhãn cơ bản là:

| Ground truth | Scanner báo issue | Scanner không báo issue |
|---|---|---|
| **Vulnerable theo claim** | **TP**: đúng cảnh báo | **FN**: bỏ sót |
| **Không vulnerable theo claim** | **FP**: cảnh báo sai | **TN**: bỏ qua đúng |

Đây là confusion matrix đơn giản; trong các hệ SAST/DAST thực, **không thể liệt kê dễ dàng mọi “vị trí không có lỗ hổng” của repository**. Vì vậy nhiều tỷ lệ yêu cầu ground truth hữu hạn hoặc sampling đáng tin. Không có nhãn ground truth, ta chỉ có observations/chưa xác minh, **không thể đếm TN hay FN đúng nghĩa**.

### 3.1. TP: phát hiện đúng *claim*

Ví dụ rule CodeQL tìm data untrusted nối vào SQL raw. Nếu callsite thật sự tạo SQL syntax từ input qua một path có thể chạy, reviewer có bằng chứng code/driver hoặc sandbox test, observation là TP cho claim đó.

**Cần ghi:** mức độ xác minh (source confirmed, runtime reproduced hay policy confirmed), tool/rule version và unit of analysis. “TP theo structural rule chỉ báo dùng raw SQL API” khác “TP theo claim injection exploitable”.

### 3.2. FP: rule đưa ra claim sai trong ngữ cảnh cụ thể

Một scanner báo SQLi khi value được bind bằng prepared statement thật, hoặc coi method log tên `executeRaw` là SQL sink, có thể là FP theo claim injection. FP không có nghĩa mọi cảnh báo tương tự trên toàn ứng dụng là sai.

**Không đánh FP chỉ vì** endpoint nội bộ, có authentication, không exploit được trong một lần thử, có `@Valid`, ID là UUID, ZAP không báo hoặc việc sửa tốn công.

### 3.3. FN đã biết: có ground truth vulnerable nhưng không được detect

Ví dụ test fixture cố tình không an toàn:

```java
// Deliberately unsafe synthetic fixture; not for production.
@GetMapping("/search")
List<Order> search(@RequestParam String q) {
    return service.search(q);
}

// Another file, unchanged in PR:
List<Order> search(String q) {
    String sql = "SELECT id FROM orders WHERE name = '" + q + "'";
    return jdbc.query(sql, orderMapper);
}
```

Nếu **đã chứng minh risk path** (không được parameterized, có đường request hợp lệ) và required CodeQL taint query chạy trên code/baseline hợp lệ nhưng không báo, ghi **known FN** cho case cụ thể. Nếu scanner **chưa chạy/không trích xuất file**, phân loại riêng `NOT_RUN`/`COVERAGE_GAP` hoặc “FN do missing coverage” theo taxonomy; đừng trộn với logic rule không nhận diện path.

### 3.4. TN: chỉ tính khi có universe hữu hạn

Một safe fixture dùng `PreparedStatement` đúng cách không được báo có thể được tính **TN trong bộ fixture được gán nhãn**. Nhưng “3 triệu dòng code không bị báo” **không phải 3 triệu TN**. Đơn vị “dòng không báo” không tương ứng “một cơ hội phát hiện vulnerability” và làm FPR vô nghĩa.

### 3.5. Bốn trạng thái ngoài ma trận

| Trạng thái | Khi dùng | Xử lý metrics |
|---|---|---|
| `UNKNOWN` | Chưa có reviewer/ground truth | Không tự chuyển thành TP/FP |
| `INCONCLUSIVE` | Code/API/config không đủ bằng chứng | Theo dõi riêng và escalations |
| `NOT_RUN` | Scanner/test chưa chạy | Không tính là TN |
| `COVERAGE_GAP` | Tool không thấy file/route/identity hoặc thiếu parser/model | Không gọi là “true negative” |
| `DUPLICATE_OBSERVATION` | Nhiều alerts cùng logical issue | Không tính nhiều issue |
| `RISK_ACCEPTED` | Lỗ hổng thật được chấp nhận theo policy | Không đổi thành FP |
| `FIX_VERIFIED` | Bản sửa có code/test/scan evidence | Không thay nhãn TP lịch sử |

**Quy tắc:** Trạng thái nghiệp vụ “Accepted/Fixed” và nhãn đo “TP/FP” là hai trục khác nhau. Một vulnerability TP được sửa vẫn là TP ở historical evaluation của scanner.

## 4. Precision, recall và FPR: dùng đúng mẫu số

Định nghĩa trên tập có nhãn:

\[
\mathrm{Precision} = \mathrm{PPV} = \frac{TP}{TP+FP}
\]

\[
\mathrm{Recall} = \mathrm{Sensitivity} = \frac{TP}{TP+FN}
\]

\[
\mathrm{FPR} = \frac{FP}{FP+TN}
\]

\[
\mathrm{FDR} = \frac{FP}{TP+FP} = 1-\mathrm{Precision}
\]

Các tỷ lệ có ý nghĩa **chỉ khi mẫu số > 0**, tập đánh giá có định nghĩa nhất quán và tất cả TP/FP/FN/TN trong công thức thuộc **cùng đơn vị và ground truth corpus**. Tỷ lệ false discovery (FDR) không phải FPR, dù nhiều báo cáo nội bộ quen gọi “tỷ lệ cảnh báo sai” là FPR.

### 4.1. Ví dụ tính PPV trên observations đã adjudicate

Giả sử một tuần:

| Kết quả review | Số observations |
|---|---:|
| TP | 45 |
| FP | 15 |
| UNKNOWN/INCONCLUSIVE | 30 |
| DUPLICATE | 20 |
| Tổng raw observations | 110 |

PPV **trên 60 observations đã gán nhãn TP/FP**:

\[
\mathrm{PPV}_{reviewed}=\frac{45}{45+15}=75\%
\]

False discovery proportion trên cùng tập = `15/60 = 25%`. Không báo `45/110≈41%` là PPV, bởi 30 chưa adjudicate và 20 trùng phải được theo dõi riêng; cũng không mặc định 75% đại diện toàn bộ raw alerts nếu team chỉ review alerts có vẻ nghiêm trọng.

### 4.2. Example recall chỉ trong test corpus

Một bộ synthetic verified vulnerabilities có 20 scenarios. Scanner detect 16 và miss 4:

\[
\mathrm{Recall}_{fixtures}=\frac{16}{16+4}=80\%
\]

Đây là **fixture recall cho 20 scenarios cụ thể**, không phải “tool phát hiện 80% toàn bộ lỗ hổng production”. Nếu một scenario thuộc language/engine tool không hỗ trợ, có thể báo riêng in-scope và out-of-scope recall; không bí mật loại scenario khó để tăng KPI.

### 4.3. FPR cần TN có nghĩa

Trong bộ fixture có 20 unsafe (16 TP, 4 FN) và 30 safe (6 FP, 24 TN):

\[
\mathrm{FPR}_{fixtures}=\frac{6}{6+24}=20\%
\]

\[
\mathrm{Precision}_{fixtures}=\frac{16}{16+6}\approx72.7\%
\]

Đừng lấy `FP/(TP+FP)` rồi dán nhãn `FPR`. Trong dashboard SAST/DAST production không có ground-truth negative universe, **ưu tiên “FP share among adjudicated alerts”/PPV hơn FPR**, ghi rõ nguồn dữ liệu.

### 4.4. Khi mẫu số bằng 0 hoặc chưa đủ bằng chứng

- Không có TP+FP adjudicated ⇒ PPV = **undefined/NOT_ESTIMABLE**, không mặc định 100%.
- Không biết full set true vulnerabilities ⇒ production recall = **NOT_ESTIMABLE**.
- Không có labeled safe corpus ⇒ FPR = **NOT_ESTIMABLE**.
- Chưa chạy scan ⇒ mọi detection metric của run = **NOT_RUN**, không lấy 0 alerts/0 review thành 100%.

### 4.5. Accuracy và class imbalance

Accuracy trên benchmark là:

\[
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+TN+FN}
\]

Nếu 999/1000 tests là safe, một analyzer luôn trả “no issues” đạt 99.9% accuracy nhưng **recall bằng 0** cho một vulnerability. Vì vậy với security detection, ưu tiên recall theo class/risk path, precision/verification effort, và coverage thay vì accuracy đơn lẻ.

## 5. Ground truth: bằng chứng nào đủ gán nhãn?

Ground truth không phải comment “unsafe” hay câu trả lời của chính scanner cần đánh giá. Nó cần **thực tế code, policy, fixture và reviewer độc lập**.

### 5.1. Các nguồn ground truth theo độ tin cậy

| Nguồn | Điểm mạnh | Rủi ro |
|---|---|---|
| Synthetic known-vulnerable fixture + unsafe/safe pair | Kiểm một khả năng cụ thể lặp lại được | Có thể không đại diện complexity production |
| Integration test chứng minh behavior | Gần runtime semantics | Coverage giới hạn theo inputs/identities |
| Expert source review với trace | Thấy codepath dù chưa reachable trong lab | Có thể thiếu deployment context |
| Verified vulnerability ticket và patch | Gắn root cause thực với remediation | Historical evidence có thể không tái hiện được |
| Authorized adversarial/pentest report | Tìm unknown paths bị tool bỏ sót | Có selection/scope bias |
| Incident postmortem với root cause | Quan trọng về missed severe risks | Không đại diện tất cả lỗi |
| Public benchmark/CWE test suite | So reproducible fixtures | Version/language/framework khác production |
| Scanner A đồng ý scanner B | Hữu ích để ưu tiên review | **Không tự là ground truth** |

### 5.2. Review checklist trước khi gán TP hoặc FP

1. Rule claim cụ thể là gì? Structural policy, taint SQLi, missing header hay BOLA?
2. Tool nào, phiên bản nào, ruleset/threat model nào đã chạy?
3. Source/entrypoint có thuộc trust boundary và reachable context đúng không?
4. Sink thực thi semantic nguy hiểm hay có parameter binding/guard?
5. Có biến thể branch/tenant/role ảnh hưởng kết luận không?
6. Có code wrapper/sanitizer mà tool chưa model đúng không?
7. Nếu DAST, target/auth/route/response/side effects có đúng fixture?
8. Evidence nào hỗ trợ/ngược lại claim, có thể lặp lại trong lab?
9. Có một reviewer thứ hai khi impact cao hoặc disagreement không?
10. Kết luận chỉ ở phạm vi nào, những giả định nào chưa xác minh?

### 5.3. Chia adjudication thành cấp độ evidence

```yaml
evidenceLevelDefinitions:
  L0: "Raw scanner output; unreviewed"
  L1: "Code/location and rule claim examined"
  L2: "Independent source reasoning or synthetic tests support label"
  L3: "Authorized runtime reproduction/policy proof where applicable"
  L4: "Root cause patched and regression verified on comparable scans"
```

Đây là **taxonomy minh họa**. L4 phản ánh remediation, **không đổi TP thành TN** trong phép đo phát hiện lịch sử. Với một số static weaknesses không cần exploit runtime, L2 có thể đủ xác minh finding theo policy; yêu cầu L3 với mọi finding sẽ làm tăng chi phí vô lý và tạo verification bias.

## 6. Cảnh báo sai và bỏ sót thuộc các lớp lỗi khác nhau

Một false positive hoặc false negative có thể đến từ **scope, extractor/parser, model, rule, runtime assumptions hoặc human review**. Muốn cải thiện scanner, phải truy đúng tầng.

| Lớp | False positive ví dụ | Known false negative ví dụ |
|---|---|---|
| **Target/scope** | Scan sample/test module rồi hiểu là production | File controller thật không được scan |
| **Parser/extractor** | Call resolve sai method/overload | Generated handler không có trong CodeQL DB |
| **Source modeling** | Giá trị server constant bị coi remote input | HTTP header/cookie custom wrapper không được nhận là source |
| **Sink modeling** | `executeRaw` logger bị coi SQL sink | Custom SQL executor không được nhận là sink |
| **Propagation/summary** | Model gắn taint qua helper không liên quan | Library wrapper làm taint path đứt |
| **Sanitizer/guard** | Validator đúng không được hiểu | `trim()` bị model nhầm là SQL sanitizer |
| **Control flow** | Impossible path vẫn bị báo | Reflection/async path không được theo |
| **Runtime/test fixture** | Proxy staging thiếu header nhưng production có | ZAP không đăng nhập/không vào route |
| **Result filtering** | Duplicates làm count cao | Baseline/suppression ẩn finding mới |
| **Human triage** | Reviewer xác nhận sai finding | Reviewer đánh FP cho risk thật chưa thử |

**Một bảng “FP by rule” chưa cho biết nên sửa rule hay sửa pipeline coverage.** Ghi `rootCauseCategory` và link evidence để xác định hành động.

## 7. DAST và SAST có ground truth khác nhau

### 7.1. SAST Semgrep/CodeQL

SAST có thể tìm path trong mã, kể cả chưa chạy trên staging. TP theo **code-level rule claim** cần review source–sink/guard/semantics; DAST không phát hiện **không tự bác bỏ SAST**. Known FN có thể là một vulnerable path đã chứng minh mà rule không nhận vì thiếu source/sink/custom library modeling.

### 7.2. DAST ZAP

ZAP chỉ quan sát routes/requests/identities mà scanner thực gửi và responses thu được. Để gán FP/FN:

- **TP DAST:** Có HTTP behavior vi phạm policy/claim trên đúng target, evidence và control phù hợp.
- **FP DAST:** Rule diễn giải sai response/config/policy (ví dụ missing header không áp dụng ở resource context ấy).
- **Known FN DAST:** Một test scenario vulnerable đã được xác minh trong ứng dụng chạy, ZAP được kỳ vọng kiểm scenario nhưng không báo.
- **Coverage gap:** ZAP chưa tới route, không đăng nhập được, không import OpenAPI hoặc chỉ quét public homepage; **không nên trộn lẫn** với khả năng analyzer nhận diện trên request đã quan sát.

### 7.3. BOLA là ví dụ điển hình

User A và B cùng role VIEWER, mỗi người có tài liệu private. Generic ZAP passive scan không biết policy owner; một API regression test A→B có thể phát hiện lỗi BOLA mà SAST/DAST rules chung chưa có. Nếu không có rule kiểm owner policy, ghi **known gap ở capability** hoặc known FN so với scope đánh giá đã công bố; không coi generic ZAP “bỏ sót” một rule mà nó chưa cam kết hỗ trợ khi so sánh công bằng.

## 8. Quy trình triage chuẩn: gán nhãn có thể tái lập

Đo FP đáng tin đòi hỏi **quy trình adjudication có bằng chứng**. Không nên để người tạo ticket tùy ý bấm “False positive” để giảm backlog.

### 8.1. Vòng đời triage

```mermaid
flowchart TD
    A["Scanner observation"] --> B["Normalize / logical finding"]
    B --> C{"Duplicate?"}
    C -->|"Yes"| D["Link duplicate observation"]
    C -->|"No"| E["Read rule claim, path and context"]
    E --> F{"Evidence sufficient?"}
    F -->|"No"| G["UNKNOWN / INCONCLUSIVE"]
    F -->|"Yes"| H{"Claim supported?"}
    H -->|"Yes"| I["TP: valid finding"]
    H -->|"No"| J["FP: precise reason + reviewer"]
    I --> K["Remediate or govern risk acceptance"]
    J --> L["Model/rule tuning and fixtures"]
    G --> M["Gather missing source/runtime evidence"]
    K --> N["Comparable retest"]
    L --> N
    M --> E
```

### 8.2. Trách nhiệm trong nhóm

| Vai trò | Nhiệm vụ | Không được nhầm |
|---|---|---|
| Rule/model owner | Định nghĩa claim, sửa rules/source/sink | Tự coi tool report là ground truth |
| Developer | Giải thích code, fix, unit tests | Suppress vì quá khó sửa |
| AppSec reviewer | Triage, review trust boundary/impact | Đánh TP/FP chỉ vì một scanner khác đồng ý |
| CI/platform owner | Run provenance, scope, scan errors | Exit code 0 = full coverage |
| QA/API tester | Fixtures, roles, expected runtime behavior | DAST 0 alerts = BOLA protected |
| Risk owner | Risk acceptance có approval/expiry | Accepted = FP |
| Metrics owner | Sampling, denominator, quality audit | Đổi quy ước giữa các tuần mà không báo |

### 8.3. Reason codes cho FP/cases khác

```yaml
triageReasonCodes:
  falsePositive:
    - SOURCE_TRUST_WRONG
    - SINK_SEMANTICS_WRONG
    - SANITIZER_NOT_MODELED
    - GUARD_NOT_MODELED
    - INFEASIBLE_PATH_VERIFIED
    - RULE_TOO_BROAD
    - ENVIRONMENT_CONTEXT_MISMATCH
  separateOutcomes:
    - DUPLICATE_OBSERVATION
    - UNVERIFIED_RISK
    - RISK_ACCEPTED_NOT_FP
    - COVERAGE_GAP
```

Một alert trùng với observation khác của cùng TP **không trở thành FP**. Giữ trục duplicate tách khỏi nhãn TP/FP của claim.

### 8.4. Hai reviewers khi nào?

Các trường hợp Security High/Critical, cross-tenant, mô hình sanitizer có thể che nhiều paths, tool vs runtime conflict, bulk FP closing hoặc đổi rule làm hàng trăm alerts biến mất nên cần **second review** hoặc security owner approval. Ghi reviewer disagreement và lý do; kết luận không đủ bằng chứng phải là `INCONCLUSIVE` thay vì mặc định FP.

## 9. Sổ theo dõi findings: provenance, label và cost

Một bản ghi cần liên kết **scanner observation → logical issue → adjudication → remediation**. Giữ detection outcome lịch sử sau khi remediation kết thúc để metric không biến động sai.

### 9.1. Trường dữ liệu quan trọng

| Trường | Mục đích |
|---|---|
| `observationId`, `logicalFindingId` | Tách raw alert và root cause |
| `scanner`/`version`, `ruleId`, `packDigest` | Detection provenance |
| `repository`, `commitSha`, `analysisId` | Đúng source run |
| `language`, `mode`, `scope` | Parser/engine applicability |
| `location`, `sourceSink`, `endpointAlias` | Evidence/redacted path |
| `ruleClaim`/CWE/ASVS category | Câu hỏi cần xác minh |
| `triageStatus` (TP/FP/UNKNOWN) | Detection accuracy |
| `fpReason`, `confidence`, `evidenceLevel` | Giải thích nhãn |
| `coverageStatus`, `missingEvidence` | Bỏ sót vs not-run |
| `remediationStatus`, `riskAcceptanceExpiry` | Quản lý rủi ro riêng |
| `reviewer`, `reviewStart`/`end`, `handsOnMinutes` | Human cost |
| `toolComputeCost`, `environmentCost` | Infra cost |
| `linkedTests`/`artifactRef`/`dataPolicy` | Audit và privacy |

### 9.2. Bản ghi YAML giả lập

```yaml
findingEvaluation:
  exampleOnly: true
  observationId: semgrep-lab-001
  logicalFindingId: ORDERS-SQLI-001
  scanner: Semgrep
  scannerVersion: pinned
  ruleId: java/example/unsafe-sql
  rulepackDigest: reviewed
  sourceCommit: abc1234
  sourceLocation: "OrderService.java:70"
  ruleClaim: "HTTP input reaches raw SQL syntax"
  triageStatus: TP
  fpReason: null
  evidenceLevel: L2
  reviewer: appsec-reviewer-qa
  effortMinutes:
    readAndTrace: 7
    reproduceAndVerify: 12
    coordination: 4
    total: 23
  remediationStatus: OPEN
  relatedObservations:
    - codeql-lab-004
  evidenceRef: restricted-lab-case-882
```

**Không phải output Semgrep thật.** Với scanner thực, tool version/commit/rule phải lấy từ scan artifacts đáng tin. Không để developer tự sửa field `triageStatus: FP` trong một file PR để thao túng KPI.

### 9.3. Hai trục khác nhau

- **Detection history:** TP/FP/UNKNOWN cho phiên bản rule/scan được đo.
- **Remediation lifecycle:** OPEN/IN_PROGRESS/FIX_VERIFIED/RISK_ACCEPTED/EXPIRED_EXCEPTION.

Một TP SQLi được sửa tuần sau **vẫn là TP trong thống kê chất lượng phát hiện của tuần trước**. Nếu loại TP đã fixed ra khỏi numerator, PPV sẽ giảm giả khi team sửa nhanh.

## 10. Đo sai dương khi không thể review tất cả

Nếu chỉ review High alerts, PPV trên nhóm này không đại diện toàn bộ cảnh báo Low/Medium. **Selection bias** là nguồn sai số phổ biến trong effectiveness dashboards.

### 10.1. Population và reviewed sample

```text
Raw alerts in week:                   300
Deduplicated logical candidates:      120
Conclusively reviewed:                 70
  TP:                                   42
  FP:                                   28
UNKNOWN/INCONCLUSIVE:                  50
```

`PPV_reviewed = 42/70 = 60%`, `reviewed_coverage = 70/120 ≈ 58.3%`, `unresolved_share = 50/120 ≈ 41.7%`. Không báo “60% tất cả findings đúng” nếu mẫu đã review thiên lệch.

### 10.2. Lấy mẫu theo tầng

Tách theo:

- Tool/rule family, ngôn ngữ và framework.
- Severity/confidence, asset criticality.
- Scanner mode (structural/taint/passive/active).
- New/legacy issues, public/private endpoints.
- Tool/engine/rulepack version.
- Authenticated vs anonymous scenarios.

Review **toàn bộ blocking findings theo policy**, đồng thời lấy mẫu đại diện các tầng còn lại. Nếu muốn ước lượng population, ghi **sampling frame, xác suất chọn** và sample weights. Không để reviewer tự chọn chỉ cases dễ.

### 10.3. Ví dụ PPV weighted

| Tầng | Tổng unique cases | Random reviewed | TP reviewed | PPV mẫu |
|---|---:|---:|---:|---:|
| A, high risk | 40 | 20 | 18 | 90% |
| B, low risk | 160 | 40 | 16 | 40% |

Ước lượng có trọng số theo population:

\[
\widehat{PPV} =
\frac{40(18/20)+160(16/40)}{200}
=\frac{36+64}{200}=50\%
\]

PPV gộp thô của `60` reviewed = `(18+16)/60 ≈ 56.7%`; nó **không phải estimate đúng cho population** khi tỷ lệ lấy mẫu hai tầng khác nhau. Việc có sample ít cần confidence interval/uncertainty và kiểm representativeness; không tuyên bố 50% là ground truth tuyệt đối.

### 10.4. Độ không chắc chắn

Với tỷ lệ trên sample hữu hạn, báo numerator/denominator và confidence interval khi thích hợp (ví dụ Wilson interval cho Bernoulli hoặc bootstrap stratified). Tăng PPV từ 80% (8/10) lên 90% (9/10) một tuần chưa chứng minh scanner được cải thiện. Có thể do sampling noise, reviewer, version hoặc population shift.

### 10.5. Backlog đo song song precision

Nếu team chỉ xác minh alerts dễ và bỏ cases khó, PPV sẽ trông tốt nhưng backlog `UNKNOWN` tăng. Theo dõi:

- Unique open candidates chưa adjudicate theo tuổi.
- Unreviewed High/Critical quá SLA.
- `sampleReviewed / population` theo từng tầng.
- Reopened FPs, reviewer disagreements.
- Median/p95 time-to-first-review.
- Cases `INCONCLUSIVE` chưa đủ environment/source evidence.

## 11. Known false negatives: tìm từ nguồn độc lập

**Known FN** là một case **đã được chứng minh vulnerable** nhưng detector (trong phạm vi kỳ vọng) không báo. Hầu hết FN thực trong production chưa biết tới; không thể đo “toàn bộ FN” chỉ từ output scanner.

### 11.1. Bốn nguồn phát hiện FN

1. **Known-vulnerable synthetic fixtures** có unsafe/safe pairs.
2. **Independent manual security review hoặc penetration test được cấp phép**, xác minh root cause.
3. **Runtime regression/API A/B assertions** phát hiện behavior mà static/dynamic rules chưa có.
4. **Verified incident/production escape** có thể đối chiếu với source scan snapshot lúc issue đã tồn tại.

Scanner A đồng thuận scanner B chỉ là signal review, **không tự xác nhận ground truth**.

### 11.2. Chia nguyên nhân FN để sửa đúng

| Mã | Vì sao bỏ sót | Hành động |
|---|---|---|
| `FN_RULE_MISSED` | Pattern/query đã chạy nhưng không match | Update rule + regression |
| `FN_SOURCE_MODEL_GAP` | Custom wrapper không được nhận là source | Add source model |
| `FN_SINK_MODEL_GAP` | Custom raw SQL/command sink không được nhận | Add sink model |
| `FN_FLOW_SUMMARY_GAP` | Dataflow đứt qua thư viện | Add summary/interfile test |
| `FN_SANITIZER_OVERBROAD` | Barrier/guard sai che path | Fix sanitizer model |
| `FN_ENGINE_LIMIT` | Unsupported language/feature | Record capability gap and control |
| `FN_EXTRACTION_GAP` | Build/CodeQL DB thiếu method | Repair extraction |
| `FN_SCOPE_EXCLUSION` | Relevant file/rule không được scan | Fix input/ruleset policy |
| `FN_AUTH_GAP` | ZAP chưa đăng nhập/không vào route | Fix session/fixtures; mark coverage gap |
| `FN_REPORT_FILTER` | Finding bị baseline/suppression/UI ẩn | Fix ingestion/filters |
| `FN_HUMAN_TRIAGE` | Reviewer đánh FP cho TP | Reopen, train, second review |

Khi đo **detector quality**, tách missed-on-covered-cases và **not-observed-because-not-scanned**. Với chương trình AppSec tổng thể, cả hai đều quan trọng nhưng biện pháp cải thiện khác nhau.

### 11.3. Bản ghi known FN giả lập

```yaml
knownFalseNegative:
  exampleOnly: true
  caseId: FN-JAVA-TAINT-007
  family: sql-injection
  groundTruth: VERIFIED_VULNERABLE
  testedScanner: CodeQL
  queryPackVersion: pinned
  testedCommit: fixture-42
  requiredFilesExtracted: true
  expected: DETECT
  observed: NO_FINDING
  reason: FN_FLOW_SUMMARY_GAP
  owner: security-model-owner
  nextAction: "Model custom SQL builder and add positive test"
  regressionTest: cross-file-unsafe
  executionInThisLesson: NOT_RUN
```

### 11.4. Known FN count zero không có nghĩa recall 100%

Nếu `knownFnCount=0` mà `vulnerableFixturesTested=0`, detector ability là `NOT_ESTIMABLE`, không 100%. Nếu 40 fixtures được test và 5 misses, có thể báo **recall trên 40 fixtures**, không suy trực tiếp recall production.

### 11.5. Khi tool chưa có capability

Generic ZAP có thể không biết policy BOLA owner/tenant; nếu team không yêu cầu ZAP detect BOLA bằng rule thì không nên chê khả năng detector trên việc ngoài claim. Nhưng **AppSec program vẫn có coverage gap** cần targeted API tests. Báo đúng cả hai: scope detector và chương trình bảo vệ tổng hợp.

## 12. Regression fixtures: unsafe, safe và near-miss

### 12.1. Java/Spring SQL injection

```java
// Deliberately unsafe fixture:
String buildUnsafeQuery(String userInput) {
    return "SELECT id FROM orders WHERE name = '" + userInput + "'";
}

// Prepared/bound value, assuming JdbcTemplate overload semantics:
List<Long> safeQuery(JdbcTemplate jdbc, String userInput) {
    return jdbc.query(
        "SELECT id FROM orders WHERE name = ?",
        (rs, i) -> rs.getLong("id"),
        userInput
    );
}
```

`buildUnsafeQuery` chỉ tạo string; để chứng minh vulnerability cần fixture nối **HTTP source, propagation và SQL sink thực**. Tên `unsafe` không tự là ground truth. Positive fixture và safe negative phải được review trước khi chạy scanner.

### 12.2. TypeScript DOM XSS

```typescript
// Unsafe if raw is untrusted:
function renderUnsafe(target: HTMLElement, raw: string) {
  target.innerHTML = raw;
}

// Safe for plain text output:
function renderText(target: HTMLElement, raw: string) {
  target.textContent = raw;
}
```

Một structural rule match `innerHTML` không nhất thiết claim đã có untrusted input. Taint rule phải có source thật; negative control cần kiểm đúng **risk claim**.

### 12.3. API BOLA positive controls

```text
An (VIEWER, tenant Alpha) owns docA
Binh (VIEWER, tenant Alpha) owns docB
Chi (VIEWER, tenant Beta) owns docC

An → docA: ALLOW (positive control)
Binh → docB: ALLOW (positive control)
An → docB: DENY (horizontal negative)
An → docC: DENY (cross-tenant negative)
An → shared docB: ALLOW READ only if READ grant
```

Nếu A→A hoặc B→B trả 401/404, không tính A→B DENY là policy PASS: `AUTH_NOT_VERIFIED`/`SEED_INVALID`.

### 12.4. Manifest bộ fixtures

```yaml
testCorpus:
  version: security-fixtures-v3
  cases:
    - id: java-crossfile-unsafe
      claim: HTTP_TO_RAW_SQL
      truth: VULNERABLE
      expected: DETECT
    - id: java-prepared-safe
      claim: HTTP_TO_RAW_SQL
      truth: SAFE_FOR_THIS_CLAIM
      expected: NO_DETECT
    - id: ts-innerhtml-unsafe
      claim: USER_INPUT_TO_HTML_SINK
      truth: VULNERABLE
      expected: DETECT
    - id: api-bola-same-role
      claim: CROSS_OWNER_PRIVATE_DOC_DENIED
      truth: EXPECT_DENY
      expected: POLICY_ASSERTION
```

Đây **không phải định dạng test native** của Semgrep, CodeQL hoặc ZAP. Viết adapter phù hợp phiên bản và để protected source of truth cho ground truth; không chạy `test accept` hoặc cập nhật expected từ actual khi analyzer bỏ lỗ hổng chưa điều tra.

## 13. Coverage là mẫu số ngầm của mọi chỉ số phát hiện

Scanner không đọc file hoặc route thì không thể sinh alert; một kết quả `0 alerts` có thể chỉ là **thiếu quan sát**.

### 13.1. Ma trận coverage

| Chiều | SAST (Semgrep/CodeQL) | DAST (ZAP/API) | Bằng chứng |
|---|---|---|---|
| Source/version | Repo, commit, branch | Deployed build SHA | Manifest/CI provenance |
| Language/files | Parsed/scanned/ignored/generated | Không áp trực tiếp | Inventory, parser/extractor logs |
| Rules/queries | Active rule IDs, model packs, engine | ZAP passive/active rules/add-ons | Ruleset hash và mode |
| Risk paths | Controller→helper→sink, guard | Endpoint/operation/parameter | Path/route coverage plan |
| Authentication | Source code policy | Actual session/token/role | `/api/me`, positive controls |
| Tenant/owner | Code lookup/guard | A/B same-role tests | Allow/deny assertions |
| Runtime config | IaC/app config | Ingress headers, TLS, cookies | Response/config evidence |
| Completion | Query evaluation/report complete | Spider/passive/active jobs complete | Task status, timeout logs |
| Report ingestion | BQRS/SARIF server UI | JSON/HTML/HAR if allowed | Parsed artifact, timestamps |
| Coverage of safety checks | Known unsafe/safe fixtures | Seeded API risk scenarios | Expected vs observed matrix |

### 13.2. File count không đủ cho dataflow

Một CodeQL database có 100/100 Java files nhưng thiếu **method call graph** do build config sai có thể không theo source→sink. Ngoài file counts, dùng **smoke queries** kiểm types/methods, positive fixtures và engine modes. Semgrep cần biết rules executed, skipped/parse errors, language features; ZAP cần route, auth và HTTP method coverage.

### 13.3. Không thưởng cho scanner bị tắt

```text
Run A:
  raw alerts 30
  required source files parsed 100/100
  required rules active 120/120
  unsafe positive scenarios 18/18 detected

Run B:
  raw alerts 0
  required source files parsed 60/100
  required rules active 50/120
  unsafe scenarios 2/18 executed

Wrong: false positives eliminated / tool improved.
Correct: INCONCLUSIVE_COVERAGE; not comparable to A.
```

### 13.4. Manifest giả để theo dõi

```yaml
scanCoverage:
  exampleOnly: true
  sourceCommit: abc1234
  toolVersion: pinned
  requiredLanguages: [java, typescript]
  requiredFiles: 120
  scannedRequiredFiles: 120
  criticalParseErrors: 0
  requiredRulesEnabled: true
  expectedUnsafeFixtures: 15
  detectedUnsafeFixtures: 15
  expectedSafeFixtures: 8
  correctlyIgnoredSafeFixtures: 8
  protectedRoutesVisited: NOT_APPLICABLE_TO_SAST
  status: EXAMPLE_ONLY
```

Không hardcode `scannedRequiredFiles: 120` để PASS; con số phải đến từ protected inventory và actual scanner result.

## 14. Đọc số liệu theo tool/rule/service, tránh phép gộp đánh lừa

### 14.1. Phân nhóm hữu ích

- `scanner × ruleId/ruleFamily`: ví dụ Semgrep Java injection vs CodeQL Java taint.
- `language × framework`: Spring, JS/TS SPA, Python API.
- `repository × asset criticality`: payments/auth vs docs tooling.
- `new-code vs legacy` và cohort theo ngày phát hiện.
- `severity/confidence` của từng engine, không ngầm đồng nhất scales.
- `structural/taint/passive/active` cùng capability/version.
- `authenticated/anonymous` và production-like vs sandbox.
- `manual vs tool-assisted review` nếu process đo công khai.

### 14.2. Báo raw và unique cùng lúc

| Tool/mode | Raw obs | Unique candidates | TP adjudicated | FP adjudicated | Unresolved | PPV reviewed |
|---|---:|---:|---:|---:|---:|---:|
| Semgrep structural Java | 90 | 45 | 20 | 15 | 10 | 57.1% |
| CodeQL Java taint | 50 | 30 | 18 | 7 | 5 | 72.0% |
| ZAP passive staging | 100 | 55 | 9 | 21 | 25 | 30.0% |

Số liệu giả, trong đó `20+15+10=45`, `18+7+5=30`, `9+21+25=55`. PPV tính **trên TP+FP adjudicated**, không cộng unresolved; raw obs khác unique do dedup.

**Không xếp CodeQL “tốt hơn” ZAP chỉ từ 72% vs 30%**, bởi tập alerts, mục tiêu phát hiện, risk, môi trường, quyền truy cập và cách lấy mẫu khác nhau.

### 14.3. Simpson’s paradox và thay đổi mix

PPV tổng thể có thể giảm khi thêm nhiều rule heuristic phát hiện các risk classes mới, dù từng rule family không kém đi. Hoặc PPV tăng khi tắt những rules có nhiều FP nhưng cũng bỏ mất TP nghiêm trọng. Theo dõi composition và required coverage, không thưởng cho việc giảm alerts.

### 14.4. Ratio 100% trên một case không hơn 90/100

Rule có `1 TP/1 reviewed = 100%` nhưng n=1; rule khác `90 TP/100 = 90%` và detection yield lớn hơn. Luôn báo numerator/denominator, confidence interval khi cần và cases chưa review.

## 15. Định nghĩa và đo “chi phí kiểm chứng” thật sự

**Chi phí kiểm chứng** là effort để quyết định một observation đúng/sai và xác nhận remediation, không chỉ thời gian scanner chạy. Cần tách chi phí người, máy và môi trường.

### 15.1. Thành phần cost

| Thành phần | Ví dụ công việc | Đơn vị |
|---|---|---|
| **Triage intake** | Mở issue, xác nhận commit/rule/duplicate | Phút người |
| **Source review** | Đọc code, follow source→sink, guard | Phút người |
| **Reproduction** | Tạo fixture/test route, xác minh claim | Phút người + runtime |
| **Coordination** | Hỏi developer, security reviewer, QA | Phút người |
| **False-positive disposition** | Viết reason/evidence, approve narrow suppression | Phút người |
| **Fix design/code** | Thay API logic/query/authorization | Phút developer, **tách triage** |
| **Regression tests** | Unit/integration/API tests, CI reruns | Phút người + runner |
| **Retest/closure** | So comparable scans, kiểm status/behavior | Phút người |
| **Tool execution** | Runner CPU/VM/container time | Runner-minute/compute currency |
| **QA infrastructure** | DB fixtures, staging namespace, IdP stub | Phút/đồng tiền |
| **Governance/audit** | Exception owner/approval/SLA review | Phút người |
| **Opportunity cost** | Chờ PR, gián đoạn, context switching | Có thể ước lượng riêng, không double count |

### 15.2. Time-to-triage khác hands-on minutes

- `time_to_first_touch`: thời gian lịch từ alert tạo tới người bắt đầu kiểm.
- `reviewer_hands_on_minutes`: tổng effort thực tế.
- `time_to_adjudication`: lịch từ alert tạo tới nhãn TP/FP/INCONCLUSIVE.
- `time_to_fix_verified`: lịch đến khi patch/regression verified.
- `queue_wait_minutes`: chờ reviewer/environment/approvals.
- `scanner_runtime_minutes`: máy chạy scan.

Một finding mất 3 ngày mới triage nhưng reviewer chỉ làm 20 phút: **3 ngày là latency**, **20 phút là effort**. Nếu gộp, khó quyết định nên tăng reviewer capacity hay sửa rule.

### 15.3. Activity-based costing: đơn giá chỉ để mô phỏng

Giả sử tuần có 40 unique findings đã adjudicate: 12 TP, 28 FP. Trung bình:

- 12 TP × 40 phút xác minh = 480 phút.
- 28 FP × 18 phút xác minh = 504 phút.
- Tổng reviewer effort = 984 phút = **16.4 giờ**.
- Ở chi phí nội bộ giả lập **600.000 VND/giờ**, xác minh tốn **9.840.000 VND**.

Tách ra:

\[
C_{\mathrm{TP-review}} = 8\text{ giờ}\times600{,}000
=4{,}800{,}000 \ \mathrm{VND}
\]

\[
C_{\mathrm{FP-review}} = 8.4\text{ giờ}\times600{,}000
=5{,}040{,}000 \ \mathrm{VND}
\]

\[
C_{\mathrm{review-per-TP}} =
\frac{9{,}840{,}000}{12}=820{,}000\ \mathrm{VND}
\]

**Đây là dữ liệu giả**, chỉ bao gồm cost reviewer của 40 cases đã đóng nhãn; **không** gồm remediation, môi trường test, scanner infra, backlog hay severity/risk value. Nếu không review đủ representative sample, không suy per-TP cost này cho toàn công ty.

### 15.4. Công thức tổng quát

\[
C_{\mathrm{verification}} =
\sum_i \left(t_{i,\mathrm{review}}\cdot r_{\mathrm{reviewer}} +
t_{i,\mathrm{developer}}\cdot r_{\mathrm{developer}} \right)
+ C_{\mathrm{test-env}} + C_{\mathrm{CI}}
\]

Khi so hiệu suất, nêu ranh giới cost. **Không cộng lần hai** effort developer fix vào chi phí “triage” nếu dashboard đã có riêng `remediationCost`. Cần áp dụng exchange rate/fully loaded rate nhất quán và hạn chế log thông tin lương nhạy cảm.

### 15.5. Chi phí FP so với tác động FN

FP tiêu tốn thời gian reviewer, làm giảm tin tưởng và có thể kéo dài release. Nhưng **FN có thể dẫn tới tổn thất lớn hơn rất nhiều** và thường khó lượng hóa chính xác. Không xây ROI giả định “mỗi FN trị giá 100 triệu” nếu không có dữ liệu rủi ro/impact đáng tin; thay bằng risk severity, exposure, estimated consequence range và governance.

### 15.6. Pareto theo rule

Ví dụ 15 rules tạo 80% FP review time. Ưu tiên sửa **những rules tốn thời gian và ít actionable TP**, nhưng với mỗi rule phải cân nhắc security value và known FN. Không disable critical taint rule chỉ vì tốn effort; cải thiện sanitizer model, scope, UI evidence hoặc triage playbook trước.

## 16. Năng suất triage: làm nhanh hơn mà không đánh FP bừa

Một workflow kiểm chứng tốt giúp người review có đủ thông tin ngay ở issue:

- Link tới đúng commit/line/branch, rule ID và description.
- Source→sink/secondary locations và runtime route mapping.
- Confidence/mode, scanner/parser warnings, suppression history.
- Tài liệu API wrapper/sanitizer/authorization policy liên quan.
- Minimal safe repro/test fixture, không phải payload destructive.
- Bản sửa chuẩn hoặc coding guideline theo ngữ cảnh.
- Nút/đường thao tác gán outcome **kèm lý do và reviewer**.
- Tự liên kết duplicate observations từ nhiều tools.

### 16.1. Tự động hóa công việc hành chính, không tự adjudicate rủi ro

Có thể tự điền source SHA, rule metadata, duplicate candidates, owner mapping, ngày scan và CI links. Nhưng tự đánh **FP** vì “scanner khác không thấy” hoặc “file ở folder test” dễ gây FN. Mọi auto disposition phải có policy narrow, fixtures và audit, đặc biệt đối với security-critical patterns.

### 16.2. Triage playbook theo rule family

| Rule family | Dữ liệu giúp giảm effort | Bẫy false positive |
|---|---|---|
| SQL injection | Query builder semantics, driver bind, taint path | Nhầm SQL raw và prepared value |
| SSRF | URL source, allowlist, redirects, DNS/egress policy | Chỉ kiểm hostname string, bỏ redirects |
| DOM XSS | Source, HTML vs JS context, DOM sink | Nhầm trusted markup và user input |
| File traversal | Canonical root, symlinks, filesystem permissions | Tin `normalize` giải mọi race |
| BOLA | Trusted principal/owner/tenant policy, A/B fixtures | Chỉ nhìn `@PreAuthorize` có role |
| Cookie/security headers | Final ingress HTTP response, proxy config | Chỉ nhìn source mà bỏ TLS termination |
| Weak crypto | Mục đích hash/cipher, data sensitivity | Checksum công khai bị coi password hashing |

### 16.3. So chi phí trước–sau

Nếu đưa vào triage template làm median source review giảm từ 20 xuống 11 phút nhưng **adjudication disagreement tăng mạnh**, không nên công bố thành công. Đo **quality**: reopened FP, corrected labels, escaped known FN, reviewer agreement, test reproduction và impacted risk.

### 16.4. Kiểm automation có làm tăng selection bias?

Một ML triage assistant có thể ưu tiên alerts “dễ xác nhận”, kéo PPV của reviewed sample lên nhưng để lại nhóm khó ngày càng cũ. Theo dõi age and sampling coverage ở tất cả strata. AI suggestions chỉ là tín hiệu; không tự ghi verdict chưa có reviewer và evidence.

## 17. Thời gian xác minh nên tách theo kết luận

| Outcome | Công việc thường phải làm | Chi phí gợi ý theo dõi |
|---|---|---|
| TP confirmed | Source trace + policy/runtime check | Reviewer effort to validate |
| FP confirmed | Đối chiếu guard/sanitizer, reason | Reviewer effort + rule tuning cost |
| Duplicate | Match root-cause identity | Dedup automation/reviewer minutes |
| UNKNOWN | Chờ code/docs/test fixtures | Queue time + investigation time |
| INCONCLUSIVE | Thiếu quyền/môi trường/session | Environment setup/retry |
| Risk accepted | Phê duyệt owner/expiry/controls | Governance review |
| Fix verified | Code review + regression scans/API tests | Remediation verification separate |
| NOT_RUN/COVERAGE_GAP | Sửa CI/config/build/scope | Pipeline recovery time |

### 17.1. Cách không đếm trùng effort

Một developer và một AppSec reviewer cùng xem màn hình 30 phút: tùy KPI, có thể tính **30 phút elapsed** nhưng **60 người-phút effort**. Nên ghi cả hai nếu tối ưu capacity. Nếu một scanner restart 3 lần, ghi compute retry cost; không tự gộp vào human review.

### 17.2. Phân biệt chi phí để ra quyết định

- Tối ưu scanner runtime nếu CI có CPU bottleneck.
- Tối ưu rule/message/path evidence nếu reviewer effort cao.
- Tối ưu authentication/seed/readiness nếu DAST không thể kiểm.
- Tối ưu duplicate grouping nếu raw alerts nhiều nhưng root cause ít.
- Tối ưu fixture regression nếu mỗi upgrade làm FNs xuất hiện.
- Tối ưu review SLA/ownership nếu queue delay cao dù effort thấp.

## 18. Metrics vận hành đi cùng FP/FN

Một bộ metrics cân bằng gồm **chất lượng phát hiện, chất lượng kiểm chứng, phạm vi và vận hành**.

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Detection | `PPV_reviewed` | Độ chính xác trong tập đã adjudicate |
| Detection | `fixture_recall` | TP/(TP+FN) trong known-vulnerable corpus |
| Detection | `known_FN_count_by_family` | Những misses đã biết cần sửa |
| Detection | `FP_share_by_rule` | Rule family gây noise |
| Coverage | `critical_files_parsed` | SAST source coverage |
| Coverage | `required_rules_enabled` | Security policy applicability |
| Coverage | `auth_and_route_coverage` | DAST thực đến endpoints/identities |
| Verification | `adjudication_rate` | Kết luận trên tổng unique candidates |
| Verification | `reviewer_hands_on_minutes` | Effort thực |
| Verification | `review_cost_per_verified_TP` | Cost trong boundary đã công bố |
| Verification | `UNKNOWN_age_p95` | Backlog khó/mất evidence |
| Remediation | `fix_verification_rate` | Findings sửa có retest thật |
| Remediation | `time_to_fix_verified_p95` | Risk resolution latency |
| Operations | `scanner_error_rate` | Stability |
| Operations | `full_scan_freshness` | Không dùng reports stale |
| Operations | `CI_p95_latency` | Developer feedback |
| Governance | `exception_expired_count` | Accepted risk governance |
| Governance | `reviewer_disagreement_rate` | Consistency của adjudication |

### 18.1. Tránh một điểm tổng hợp duy nhất

Một “SAST effectiveness score 92/100” không có definition và weighting có thể che FN critical hoặc zero coverage. Báo các metrics cạnh nhau; nếu có composite score, mô tả weights và **guardrail điều kiện bắt buộc**: có critical FN/coverage gap thì không được score green dù PPV cao.

### 18.2. Định nghĩa dữ liệu bằng schema và version

Nếu team đổi cách dedup (alert-level thành logical issue-level), PPV trend có **break in series**. Ghi `metricDefinitionVersion` và backfill/restate lịch sử nếu cần. Không so trực tiếp dashboard trước/sau khi đổi denominator mà không ghi chú.

## 19. Dashboard: đặt quality, coverage và cost cạnh nhau

Một dashboard dùng được để hành động phải thể hiện cùng lúc **hiệu quả phát hiện**, **khối lượng chưa biết**, **nguồn bỏ sót** và **chi phí kiểm chứng**.

### 19.1. Cấu trúc dashboard khuyến nghị

**Khối 1 — Tổng quan theo cohort**

| Metric | Giá trị mẫu | Diễn giải |
|---|---:|---|
| Raw observations | 240 | Noise/workload đầu vào, chưa dedup |
| Unique candidate findings | 90 | Khối lượng logic cần triage |
| Adjudicated TP | 25 | Findings đúng đã review |
| Adjudicated FP | 30 | Findings sai đã review |
| UNKNOWN/INCONCLUSIVE | 35 | Không được đưa vào PPV numerator/denominator |
| PPV on adjudicated | 45.5% | `25/(25+30)`, sample-dependent |
| Known vulnerable fixture detections | 10/12 | Recall trên corpus đó 83.3% |
| Critical source/rule coverage | 100/100 và 105/105 | Có thể đạt SAST coverage |
| Required authenticated DAST routes | 8/10 | DAST coverage **chưa đạt** |

Dữ liệu **giả lập và được tạo để tính nhất quán**: `25+30+35=90`; còn `240-90=150` là số quan sát dư so với unique candidates theo cách grouping này, **không mặc định 150 là false positives**. Bài học: SAST coverage đủ không xóa DAST route gap; tổng gate phải xét cả controls bắt buộc.

### 19.2. Các biểu đồ và cảnh báo hữu ích

- **Line chart:** `PPV_reviewed` theo tuần, có reviewed sample size và metric definition version.
- **Stacked bar:** TP/FP/UNKNOWN theo tool × rule family, không thiếu duplicate classification.
- **Heatmap:** known FN/coverage gaps theo CWE × language × rule × engine mode.
- **Histogram:** reviewer hands-on minutes theo outcome, median/p95.
- **Scatter:** PPV (trục X) và reviewer cost per finding (trục Y), marker size theo logical TP yield.
- **Control chart:** p95 time-to-triage và percent high-risk unresolved past SLA.
- **Coverage panel:** required Java files, QL packs, parser errors, ZAP protected routes và positive fixtures.
- **Governance panel:** accepted risks có expiry và known FNs chưa fix/retire.

### 19.3. Không dùng màu xanh cho dữ liệu trống

`PPV=NOT_ESTIMABLE`, `fixtureCount=0`, `scanStatus=FAILED` hoặc `DAST_AUTH_NOT_VERIFIED` cần được trình bày rõ **không đủ bằng chứng**, không là 0% FP hay 100% recall. Đối với risk-critical check, tổng verdict là `INCONCLUSIVE_COVERAGE` hoặc `FAIL_POLICY` theo quy tắc.

### 19.4. Drilldown phải trả lời được “vì sao”

Một click từ `FP rate high` phải tới:

1. Các rule IDs và scanner version.
2. Logical findings liên quan và duplicate mapping.
3. Root cause FP như source/sink/sanitizer.
4. Những code/API contexts gây vấn đề.
5. Reviewer minutes/cost.
6. Positive/negative fixtures sẵn có.
7. Owner và đề xuất rule/model improvement.
8. Expected risk khi đổi rule.
9. Known FNs có thể bị che do thay rule.

Nếu dashboard chỉ hiển thị “FP 23%” mà không có route đến ví dụ cụ thể, khó chuyển metric thành cải tiến.

## 20. Tính metrics từ sổ findings: tránh các lỗi join và denominator

### 20.1. Normalized data model

```text
scan_runs
  run_id, tool, version, commit_sha, rulepack_digest, scope, completed

observations
  observation_id, run_id, rule_id, location, logical_finding_id

logical_findings
  logical_finding_id, first_seen_commit, risk_path, owner

adjudications
  logical_finding_id, adjudication_version, reviewer, label,
  decision_time, reason_code, evidence_ref

review_events
  event_id, logical_finding_id, reviewer, activity, minutes

known_vulnerable_scenarios
  case_id, claim, language, ground_truth, version, required

scenario_results
  case_id, scan_run_id, observed, coverage_status

risk_exceptions
  logical_finding_id, approver, reason, expiry, controls
```

**Bảng là data contract khái niệm**, không phải database được tạo bởi bài viết. Nếu một observation thuộc nhiều paths hoặc một finding có nhiều observations, bảng liên kết có thể cần many-to-many; tránh join nhân đôi time/cost.

### 20.2. Query SQL minh họa: PPV on adjudicated unique cases

```sql
-- Illustration only; schema/version and label policy are internal.
-- latest_decision returns one currently valid label per logical finding.
SELECT
  COUNT(*) FILTER (WHERE label = 'TP') AS tp_count,
  COUNT(*) FILTER (WHERE label = 'FP') AS fp_count,
  COUNT(*) FILTER (WHERE label IN ('UNKNOWN', 'INCONCLUSIVE'))
    AS unresolved_count,
  CASE
    WHEN COUNT(*) FILTER (WHERE label IN ('TP', 'FP')) = 0
      THEN NULL
    ELSE
      COUNT(*) FILTER (WHERE label = 'TP')::numeric
      / COUNT(*) FILTER (WHERE label IN ('TP', 'FP'))
  END AS reviewed_ppv
FROM latest_decision
WHERE cohort_week = 'illustrative-week'
  AND measurement_unit = 'logical_finding';
```

Lưu ý cú pháp `FILTER` và `::numeric` thuộc SQL dialect như PostgreSQL; không phải mọi SQL DB hỗ trợ nguyên xi. `latest_decision` và `cohort_week` là bảng/view giả; phải xác định cohort theo first-seen time và versioned adjudication thật.

### 20.3. Vì sao join thẳng observations sang review_events sai?

Một logical finding có 4 observations từ 3 scanners và 5 review events. Join thẳng hai bảng có thể tạo **20 rows**, nhân effort lên gấp 4 hoặc 5. Tính:

1. Effort tổng theo `logicalFindingId` trong `review_events`.
2. Adjudication cuối hợp lệ theo `logicalFindingId`.
3. Observation count riêng, chỉ join aggregation kết quả.
4. Nếu đo theo rule, dùng attribution policy có tổng weights = 1 cho costs shared; hoặc báo multi-attributed cost và cảnh báo không cộng được.

### 20.4. Query kiểm cost theo outcome

```sql
-- Assumes one row per review event, not joined to raw observations.
SELECT
  outcome_at_event,
  COUNT(*) AS review_events,
  SUM(minutes) AS reviewer_minutes
FROM review_events
WHERE cohort_week = 'illustrative-week'
GROUP BY outcome_at_event;
```

Nếu outcome thay đổi khi review sau, cần version hoặc dùng current label tại thời điểm query nhất quán. Không tự gán toàn bộ cost lịch sử của một case đổi FP→TP thành cost của FP trong mọi trend mà không ghi rule.

## 21. Cảnh báo known FN và FP trong CI/CD

Một program đo lường chỉ có giá trị nếu metric ảnh hưởng quyết định kỹ thuật **đúng mức**, không tạo động cơ suppress.

### 21.1. Phân loại các loại gate

| Gate | Input | Fail khi |
|---|---|---|
| **Execution gate** | Scanner exit, parser/extractor, report parsing | Job fail, incomplete, stale |
| **Coverage gate** | Required files/rules/routes/identities | Critical coverage không đạt |
| **Rule regression gate** | Known unsafe/safe fixtures | Unsafe positive miss hoặc safe FP vượt policy |
| **Risk gate** | TP blocking/open candidates | Có confirmed critical, unreviewed critical hoặc expired exception |
| **Adjudication SLA gate** | Review backlog | High-risk unresolved quá SLA theo policy |
| **Cost guardrail** | Reviewer/runner cost | SLO vượt cần escalation/tuning, không tự tắt checks |
| **Governance gate** | Changes to rules/ignore/models | Chưa có protected approval và regression tests |

Chi phí cao có thể trigger review/tuning, **không cho phép tự tắt vulnerability classes** rồi coi release pass.

### 21.2. Verdict logic minh họa

```javascript
function evaluateMeasurementAwareGate(run) {
  if (!run.sourceRevisionValid || !run.rulesetProvenanceValid) {
    return "INVALID_PROVENANCE";
  }
  if (!run.scannersComplete || !run.reportsParsed) {
    return "SCAN_FAILED";
  }
  if (!run.requiredFilesScanned || !run.requiredRulesEnabled ||
      !run.requiredRoutesAndIdentitiesCovered) {
    return "INCONCLUSIVE_COVERAGE";
  }
  if (!run.unsafeControlTestsPassed || !run.safeControlTestsPassed) {
    return "DETECTOR_REGRESSION";
  }
  if (run.unresolvedKnownCriticalFalseNegatives > 0) {
    return "FAIL_REQUIRED_DETECTION";
  }
  if (run.confirmedBlockingFindings > 0) {
    return "FAIL_SECURITY";
  }
  if (run.unreviewedBlockingFindings > 0) {
    return "REVIEW_REQUIRED";
  }
  if (run.expiredRiskAcceptances > 0) {
    return "FAIL_POLICY";
  }
  return "PASS_WITH_DECLARED_SCOPE";
}
```

Đây là **pseudocode**, không phải Semgrep/CodeQL/ZAP function. Nó không yêu cầu mọi low-severity FP được sửa trước merge; policy phải định nghĩa required rules, blocking thresholds và exceptions. Đầu vào phải được lấy từ protected CI/test evidence, không từ file do tác giả PR tự viết.

### 21.3. Không gate dựa tỷ lệ FP thô

Nếu PPV giảm vì nhóm bật một detector mới cho risk family có coverage trước đây bằng 0, cắt detector để trả PPV lên cao có thể làm an ninh kém. Với FP tăng, mở investigation ticket/rule tests/owner; gate nên bám **critical cases, required coverage và known FN**, còn PPV/cost là **optimization signals** có review.

### 21.4. Trường hợp các tool bất đồng

Ví dụ CodeQL phát hiện taint path SQLi nhưng ZAP 0 alerts vì API auth failed. Kết luận đúng: CodeQL candidate cần review, DAST `AUTH_NOT_VERIFIED`; **không** tự đánh CodeQL FP. Nếu ZAP phát hiện cookie thiếu Secure qua ingress nhưng Semgrep không thấy trong Spring source, có thể header được cấu hình ngoài repo; SAST silence không bác runtime finding.

## 22. Case study: dashboard 240 alerts nhưng chỉ 25 TP được xác minh

### 22.1. Bối cảnh giả lập

`lab-commerce` gồm Java/Spring API, TypeScript SPA và staging ZAP. Một tuần scanner outputs:

```yaml
labWeeklyMetrics:
  exampleOnly: true
  timeWindow: illustrative-week
  rawObservations: 240
  uniqueCandidates: 90
  adjudicated:
    truePositive: 25
    falsePositive: 30
    unresolved: 35
  fixtureCorpus:
    knownVulnerableScenarios: 12
    detected: 10
    knownMissed: 2
    safeScenarios: 20
    incorrectlyAlerted: 3
    correctlyIgnored: 17
  requiredSastCoverage:
    criticalFiles: "100/100"
    requiredRules: "105/105"
  requiredDastCoverage:
    authenticatedOperations: "8/10"
  result: INCONCLUSIVE_COVERAGE
```

**Không có scan thật ở đây.** Hai scenario known FN và 2 authenticated operations chưa được kiểm làm chương trình cần điều tra trước khi tuyên bố an toàn.

### 22.2. Các phép tính hợp lệ

Production observed reviewed PPV:

\[
\frac{25}{25+30}\approx45.5\%
\]

Fixture recall:

\[
\frac{10}{10+2}\approx83.3\%
\]

Fixture FPR:

\[
\frac{3}{3+17}=15\%
\]

Fixture precision:

\[
\frac{10}{10+3}\approx76.9\%
\]

Không được so 45.5% reviewed PPV trên actual alerts với 76.9% PPV fixture rồi suy tool “đã tốt hơn trên production”: hai populations khác nhau.

### 22.3. Chi phí reviewer giả lập trong case study

Giả sử:

- TP 25 cases × 35 phút/case = 875 phút.
- FP 30 cases × 14 phút/case = 420 phút.
- Tổng đã adjudicate = **1.295 phút ≈ 21.58 giờ**.
- Với **400.000 VND/giờ** giả lập, reviewer cost ≈ **8.633.333 VND**.
- Chi phí FP review riêng = `420/60×400.000 = 2.800.000 VND`.
- Cost per verified TP (chỉ triage reviewed cases) ≈ `8.633.333/25 = 345.333 VND`.

Không gồm 35 unresolved, tool compute, remediation hoặc QA infrastructure. Báo boundary này ngay bên số liệu để người xem không tưởng chi phí tổng AppSec chỉ 8.6 triệu VND.

### 22.4. Kế hoạch cải thiện có kiểm soát

1. Dedup 240 raw observations thành logical 90 cases, giữ mapping.
2. Review 35 unresolved theo risk/age và sampling; không tự gọi FP.
3. Xác minh 2 known FN trên CodeQL/Semgrep rule tests và root-cause category.
4. Sửa ZAP auth/seed/route coverage để đạt 10/10 required operations.
5. Review top FP-producing rules, bổ sung safe negative fixtures.
6. Giữ high-value TP detection sau rule tuning.
7. Theo dõi review effort và time-to-adjudication trước/sau.
8. Run comparable scanner versions/source/corpus để so metric có ý nghĩa.
9. Báo tình trạng `INCONCLUSIVE_COVERAGE` cho tới khi các control bắt buộc đạt.
10. Không xóa accepted vulnerabilities khỏi historical TP metric.

### 22.5. Kết quả kỳ vọng sau cải thiện

Chỉ công bố **cải thiện đo được** nếu:

- Required files/rules/route/role paths vẫn được kiểm.
- Known unsafe cases tiếp tục được detect.
- Safe fixtures giảm false positives mà không làm tăng FN.
- PPV cải thiện trên population/sampling tương đương, có uncertainty.
- Reviewer time/cost giảm theo cùng case mix.
- Rule/engine versions và baseline provenance được ghi.
- Những risk exceptions và unknown backlog không bị che.

## 23. Đo hiệu quả qua thời gian: giữ cohort và định nghĩa ổn định

### 23.1. Cohort theo first-seen vs closure date

Nếu xem findings được “đóng trong tuần”, team sửa nhiều TP tồn đọng có thể khiến `TP_week` tăng dù scanner tuần ấy không phát hiện thêm gì. Để đánh giá detection, chọn **cohort theo thời điểm phát hiện/scan run**. Để đánh giá remediation, chọn **cohort theo ngày fix verified** hoặc survival/age analysis; không gộp hai trục.

### 23.2. Khi rule/tool version thay đổi

Một rule update làm 30 alerts mới xuất hiện có thể là **newly detected existing issues**, không phải 30 code regressions. Ngược lại, upgrade model làm 10 alerts biến mất có thể là false-negative regression. So bằng frozen corpus/positive controls và ghi changelog rule/engine, không so raw trend như cùng một cấu hình.

### 23.3. Review history và reclassification

Một case tuần 1 bị đánh FP, tuần 3 QA chứng minh TP. Cần:

- Audit trail quyết định cũ, evidence mới.
- `decisionVersion` và `reclassifiedAt`.
- Reopen logical issue và update owner/remediation.
- Update metric bằng restatement có chú thích thay vì âm thầm sửa quá khứ.
- Kiểm có cases cùng reason code bị đánh FP sai không.

### 23.4. Detection time và fix time

- `time_to_detect`: từ lúc vulnerability được introduced đến first valid scanner observation; đôi khi introduced time không xác định.
- `time_to_first_review`: từ observation tới review bắt đầu.
- `time_to_adjudication`: tới nhãn TP/FP.
- `time_to_remediate`: từ validated TP tới patch deployed.
- `time_to_fix_verify`: tới evidence xác nhận đầy đủ.
- `escape_time`: từ deployment tới discovery của FN (nếu có).

Không báo mean-to-detect nếu first introduction commit không xác định; có thể dùng time from release hoặc đánh `UNKNOWN_ORIGIN`.

## 24. Bộ câu hỏi audit để bảo vệ tính trung thực của metrics

Một reviewer độc lập nên có thể trả lời:

1. Có bao nhiêu raw observations và bao nhiêu unique logical candidates?
2. Quy tắc dedup hiện tại có làm mất risk paths khác nhau không?
3. Những cases nào có TP/FP **đủ bằng chứng**, ai quyết định?
4. UNKNOWN/INCONCLUSIVE là bao nhiêu, tuổi bao lâu?
5. Samples được chọn như thế nào, có selection bias không?
6. FPR nếu được báo có **TN universe** thật hay chỉ là FP share?
7. Known FN register lấy nguồn nào, có independent ground truth?
8. Có known FN/coverage gap bị xóa vì scanner không chạy không?
9. Có required files/rules/API routes bị exclude hoặc chưa được quét không?
10. Có scanner error/parse warning bị CI chuyển thành 0 alerts không?
11. Lệnh/engine/rulepack/version đã ghi để tái hiện chưa?
12. Review effort được tính người-phút hay elapsed time?
13. Có double counting khi join raw observations với review events không?
14. Cost per TP đã công bố gồm những chi phí nào và loại trừ gì?
15. Đã đổi định nghĩa/đơn vị metric mà không restate history chưa?
16. Rule tuning có test unsafe/safe và check known FN regression không?
17. Accepted risks có owner, approval, expiry không?
18. Có đầy đủ role/tenant positive controls trong DAST API tests không?
19. ZAP 0 alerts có đi kèm authenticated coverage evidence không?
20. Dashboard có thể drilldown từ metric về issue/test redacted an toàn không?

## 25. Cải thiện theo từng công cụ bằng số đo có nguyên nhân

### 25.1. Semgrep: false positive do pattern hay do taint config?

Với structural rule, reviewer cần biết rule claim là **“dùng API nguy hiểm”** hay **“có untrusted dataflow tới API”**. Một `pattern: executeRaw(...)` có thể match query literal an toàn; đó vẫn là TP nếu policy chỉ yêu cầu review mọi raw SQL use, nhưng có thể không là TP theo claim SQL injection.

Khi FP cao:

1. Lập danh sách 10–20 representative FP với cùng rule ID, đảm bảo có samples theo framework/method overload.
2. Review source/sink declarations, rule metavariables, `pattern-inside`, `pattern-not` và sanitizer semantics.
3. Đề xuất phiên bản rule hẹp có lý do; không thêm `pattern-not` chỉ vì alert khó xử lý.
4. Thêm safe negative fixture **và** unsafe positive fixture sử dụng cùng API family.
5. Chạy rule tests theo Semgrep syntax/version và scan một corpus ổn định.
6. Đối chiếu PPV, known FN và source/rule coverage trước/sau.
7. Ghi thay đổi rulepack digest và rule owner.

Ví dụ mục tiêu hợp lệ: giảm FP ở `AuditGateway.executeRaw` khi đó chỉ là log writer, **không** bỏ missed SQL sink `RawSqlGateway.executeRaw` dùng trong production.

### 25.2. CodeQL: bỏ sót do dataflow model, extraction hay query?

Khi một verified SQLi path không báo:

- Kiểm source/sink AST elements có trong CodeQL database không.
- Kiểm extractor/build/commit profile có đúng không.
- Kiểm QL suite và models-as-data đã load chưa; source/sink kinds có khớp?
- Kiểm local/global taint, `summaryModel`, `barrierModel`/guard semantics.
- So `.expected` và `.actual` trên query tests.
- Kiểm path-problem metadata, SARIF generation/upload, suppression/branch filters.
- Xác nhận query đang dùng model pack; custom query tự định nghĩa source/sink **không tự nhận** mọi data-extension row.
- Nếu limitation thuộc language/edition, ghi capability gap và compensating test, không ép analyzer tuyên bố hỗ trợ.

Đặc biệt, một `barrierModel` đánh `String.trim()` là SQL sanitizer có thể **làm recall fixture giảm** nhưng alert count cũng giảm; dashboard phải xem đó là regression, không phải thành tích false-positive reduction.

### 25.3. OWASP ZAP: false positives và missing HTTP coverage

Với ZAP:

- Xác minh final HTTP response từ đúng ingress; staging direct port có thể khác production gateway.
- Kiểm scanner đã gửi request tới đúng API route/operation/method.
- Xác minh Context auth, session expiration, user/tenant identity và positive controls.
- Phân biệt **passive rule** đọc traffic đã có với **active scanner** chủ động gửi test requests.
- Kiểm OpenAPI/GraphQL import, AJAX/browser navigation, excluded methods và redirects.
- Xem risk, confidence, evidence snippets đã redact, rule/add-on versions.
- Đừng coi `HTTP 200` của GraphQL là operation thành công nếu body có `errors`.
- Với BOLA/BOPLA/BFLA, dùng custom business-policy API tests, không suy generic ZAP có khả năng dự đoán owner/tenant policy.

Một ZAP alert về thiếu `Secure` cookie ở internal test endpoint có thể là FP so với policy kiểm final ingress, **hoặc** một cấu hình staging gap cần sửa. Chỉ quyết định sau khi có HTTP evidence và chính sách deploy tương ứng.

### 25.4. SonarQube: false positive review không giống Security Hotspot review

Nếu sử dụng SonarQube trong tổ chức:

- Issue **Vulnerability** có thể được adjudicate FP khi rule claim sai.
- **Security Hotspot** yêu cầu review thực tế và có thể được đánh **Safe**; Safe hotspot **không tương đương false positive**.
- Issue `Accepted` là governance/risk disposition, không phải FP.
- `Fixed` trong UI có thể do finding không còn được detect; cần comparable coverage và code fix để xác minh remediation.
- Quality Gate chỉ trên New Code không chứng minh legacy issues hết.
- Quality Profile/ruleset change có thể làm FP counts giảm mà source không đổi.

Khi tính metrics đa công cụ, không gộp `Safe hotspot count` thành FP count của vulnerability detection.

## 26. Thử nghiệm cải thiện rule: trước–sau có đối chứng

### 26.1. Không thay cả detector, population và reviewer cùng lúc

Nếu rule R được sửa cùng lúc với đổi Semgrep engine, migrate Java 17→21, thay codebase và đổi reviewer, thì PPV thay đổi khó quy cho rule. Để đo improvement:

- Giữ **frozen labeled corpus** với unsafe/safe/near-miss fixtures.
- Chạy phiên bản rule R0 và R1 trên cùng corpus/tool version và source revision.
- So TP/FP/FN/TN theo **cùng unit of analysis**.
- Đo wall time và triage effort trên sample representative mới khi rollout.
- Theo dõi escaped risks và capability gaps sau deployment.
- Có rollback nếu mất required detection.
- Công bố scope, uncertainty và rulepack diffs.

### 26.2. Ví dụ A/B rule test, số liệu giả

| Metric trên cùng fixture corpus | R0 | R1 |
|---|---:|---:|
| Unsafe cases (ground truth) | 25 | 25 |
| TP | 23 | 24 |
| FN | 2 | 1 |
| Safe cases | 40 | 40 |
| FP | 12 | 5 |
| TN | 28 | 35 |
| Recall | 92% | 96% |
| FPR | 30% | 12.5% |
| Precision | 65.7% | 82.8% |

Tính: R0 precision `23/(23+12)≈65.7%`; R1 precision `24/(24+5)≈82.8%`; R1 FPR `5/(5+35)=12.5%`. Với corpus 65 cases, đây là **bằng chứng cải thiện trên fixtures**, chưa chứng minh hiệu quả production; cần theo dõi tool applicability và review sample sau rollout.

### 26.3. Không “chấp nhận expected” mù quáng

Một rule change làm positive fixture không còn alert. Đổi test expected thành NO_DETECT có thể làm test xanh nhưng **biến regression thành baseline mới**. Trước khi accept change, kiểm ground truth có thực sự thay? Nếu không, roll back rule/model hoặc ghi known FN và compensating control.

### 26.4. Xác minh tác động chi phí

Giả sử R1 giảm FP trong một population tương tự; chi phí tiết kiệm nên tính bằng **số FP tránh được × reviewer minutes per FP + CI/runtime changes**, nhưng không gán “giá trị của mỗi missed vulnerability” theo một số tùy tiện. Nếu R1 tăng TP và giảm FP nhưng query runtime tăng đáng kể, có thể tách PR fast vs mandatory deep hoặc tune engine mà không bỏ detection.

## 27. Post-release escapes và các sự cố bỏ sót

Một **escaped vulnerability** là lỗ hổng có thật phát hiện sau một gate/release mà các kiểm soát trước đó đã không tìm được hoặc không xử lý. Đây là nguồn học quan trọng nhưng **không đại diện ngẫu nhiên cho mọi FN**.

### 27.1. Phân tích một escape

Ví dụ giả:

```text
Release R42 deployed.
Internal user An could fetch private document of Binh via GET /api/docs/{id}.
A/B authorization test was not part of release gate.
ZAP baseline reached /login, never an authenticated /api/docs route.
CodeQL had no custom business authorization query.
Semgrep ran valid rules but none asserted document ownership.

After discovery:
  Root cause: missing object ownership check.
  Detector claim gap: generic tool rules did not cover policy.
  DAST coverage gap: authenticated operation never visited.
  Program failure: mandatory A/B regression test absent.
```

**Không tự chấm tất cả scanners là FN theo cùng một definition**, vì mỗi tool có phạm vi công bố khác. Đối với **AppSec program**, đây là escape cần cải thiện coverage, rules và tests.

### 27.2. Root-cause review có hướng sửa

- Khôi phục commit và build ở thời điểm vulnerability tồn tại.
- Lấy original scanner versions/rulepacks/scan manifests.
- Xác minh lỗ hổng bằng synthetic principals và data trong sandbox; không khai thác production.
- Xem scanner có phân tích đúng source/route/identity không.
- Xác định missed rule path hay missing capability/coverage.
- Thêm positive vulnerable scenario và negative safe fixture.
- Sửa code (trusted principal + owner/tenant/share grants) và có integration/API regression.
- Đặt owner, timeline và review retro.
- Update known-FN register hoặc program coverage gap; không xóa finding lịch sử.
- Chạy lại exact corpus để xác nhận rule/model/test cải thiện.

### 27.3. Chỉ số escapes cần cẩn trọng

Có thể theo dõi **verified escapes per release**, **time-to-discovery**, risk severity và **percentage of escapes with regression test added**. Nhưng số escapes giảm có thể do không ai kiểm/thời gian quan sát ngắn, không chứng minh lỗ hổng thực giảm; so cùng exposure/review intensity và audit coverage.

### 27.4. Bảo mật dữ liệu khi audit escapes

Incident logs có thể chứa payload, token, request/response private và danh tính người dùng. Redact và cấp quyền theo least privilege. Metrics dashboard chỉ cần alias, risk family, impact, owner, status và evidence link restricted; không đưa raw exploit trace vào report public.

## 28. Bài tập thực hành: tính chỉ số và kiểm chứng kết luận

### Bài 1 — Alert không phải vulnerability

Semgrep 40 alerts, CodeQL 18 alerts, ZAP 22 alerts. Triage xác định có 19 logical root causes.

**Yêu cầu:** Giải thích vì sao không báo “80 lỗ hổng”. Thiết kế bảng observations→logical findings để tránh bỏ hai paths khác nhau vào một nhóm.

### Bài 2 — Gán nhãn theo claim

Một structural rule cấm mọi `executeRaw(...)` có alert trên SQL literal, trong khi taint rule tìm SQLi không báo.

**Câu hỏi:** Đâu là TP/FP theo từng **rule claim**? Vì sao không so PPV nếu chưa xác định cùng loại detection?

### Bài 3 — Phân biệt FDR và FPR

Có 18 TP, 12 FP trong các alerts đã review; trên safe test corpus có 10 FP và 90 TN.

**Yêu cầu:** Tính `PPV=18/30=60%`, `FDR=12/30=40%` và `FPR_fixtures=10/100=10%`. Không gọi 40% là FPR.

### Bài 4 — Không có TN universe

Một repo 100.000 dòng code với 5 FP và 20 TP. Team cho rằng 99.995 dòng là TN.

**Yêu cầu:** Giải thích vì sao mỗi dòng không là một negative test scenario; đề xuất safe fixtures có ground truth.

### Bài 5 — Recall trên known-vulnerable scenarios

Có 50 verified vulnerable fixtures, scanner nhận 38; 5 cases chưa được scanner chạy do parser failure.

**Yêu cầu:** Báo 38 detected, 7 missed-on-covered nếu các covered cases là 45, 5 coverage gaps, và hai dạng tỷ lệ có denominator tách biệt; không lặng lẽ ghi `38/45` là recall toàn corpus. Nếu chưa xác định covered set chính xác, verdict phải INCONCLUSIVE.

### Bài 6 — Selection bias

Team chỉ adjudicate 30/150 alerts có severity High và kết luận PPV=90% cho mọi alerts.

**Yêu cầu:** Đề xuất stratified sampling, công bố PPV_high riêng, unresolved share và uncertainty.

### Bài 7 — Weighted PPV

Tầng A có 20/40 reviewed, 18 TP; tầng B có 40/160 reviewed, 16 TP.

**Yêu cầu:** Tính weighted PPV=50%, giải thích vì sao raw reviewed PPV≈56.7% không phải population estimate.

### Bài 8 — Unknown không phải FP

Một CodeQL warning cần xác minh custom SQL builder nhưng source dependency không có.

**Yêu cầu:** Chọn UNKNOWN/INCONCLUSIVE; nêu evidence cần, owner và SLA. Có nên suppress để giảm FP dashboard không?

### Bài 9 — Accepted không phải false positive

Một high-risk SQLi đã xác minh được risk owner chấp nhận hoãn 14 ngày.

**Yêu cầu:** Lưu `triageStatus=TP`, `remediationStatus=RISK_ACCEPTED`, approver, expiry và compensating controls; không chuyển TP→FP.

### Bài 10 — Finding đã sửa vẫn là TP lịch sử

Scanner phát hiện đúng SQLi ở release R1, developer sửa trong R2.

**Yêu cầu:** Giải thích vì sao historical PPV của R1 vẫn giữ TP, còn remediation chuyển sang FIX_VERIFIED nếu retest đủ.

### Bài 11 — Known FN do wrapper

CodeQL query không phát hiện taint qua `TextTransforms.normalize` không có source; unsafe fixture đã có ground truth.

**Yêu cầu:** Tạo `FN_FLOW_SUMMARY_GAP`, kiểm DB/QL pack/model load trước khi thêm summary; yêu cầu positive/negative tests.

### Bài 12 — Known FN do scanner không chạy

Một critical Java package bị loại bởi glob ignore.

**Yêu cầu:** Phân biệt detector missed-on-covered-case với program coverage gap; viết gate để không báo recall 100%.

### Bài 13 — ZAP 0 alerts vì chưa đăng nhập

ZAP chỉ request `/login`; API/private documents không được truy cập.

**Yêu cầu:** Chọn `AUTH_NOT_VERIFIED`/`COVERAGE_GAP`, thiết kế positive controls A→A/B→B và protected route inventory.

### Bài 14 — BOLA không thuộc generic scanner claim

Một API A/B test xác minh A đọc B private document; ZAP baseline 0 alerts.

**Yêu cầu:** Ghi program coverage gap và đề xuất business authorization test, không tự chấm mọi rule của ZAP là FN khi không claim owner policy.

### Bài 15 — HTML vs SQL sanitizer

Một model coi `HtmlUtils.htmlEscape` là SQL injection barrier, làm alerts biến mất.

**Yêu cầu:** Đánh known FN do overbroad sanitizer nếu unsafe case không detect, viết regression fixture và rollback model.

### Bài 16 — False positive do staging proxy

ZAP quét internal service thấy thiếu `Secure` cookie; final public ingress set thêm `Secure`.

**Yêu cầu:** Kiểm claim, target topology, headers cuối và policy trước khi quyết định FP hay environment mismatch; giữ evidence đã redact.

### Bài 17 — Chi phí reviewer

Một cohort có 12 TP × 40 phút và 28 FP × 18 phút, đơn giá reviewer giả lập 600.000 VND/giờ.

**Yêu cầu:** Tính 16.4 giờ và 9.840.000 VND, FP review 5.040.000 VND, review cost per TP 820.000 VND. Liệt kê những chi phí chưa tính.

### Bài 18 — Thời gian chờ khác effort

Issue được tạo thứ Hai, reviewer bắt đầu thứ Tư, làm 25 phút và kết luận thứ Sáu.

**Yêu cầu:** Định nghĩa time-to-first-review, time-to-adjudication và reviewer hands-on; đề xuất SLO cho queue vs effort.

### Bài 19 — Double counting trong SQL join

Một logical finding có 3 scanner observations và 4 review events. Join bảng không aggregate thành 12 records.

**Yêu cầu:** Thiết kế aggregation riêng theo `logicalFindingId` và minh họa vì sao sum(minutes) bị nhân ba.

### Bài 20 — A/B rule tuning

Rule R1 giảm 12 FP xuống 4 FP nhưng cũng tăng 3 FN lên 5 FN trên same corpus.

**Câu hỏi:** Có nên deploy vì PPV cao hơn? Giải thích risk-weighted decision, critical positive fixtures và policy guardrails.

### Bài 21 — Query test accept

CodeQL upgrade làm positive SQLi fixture không còn report; test FAIL. Developer chạy `codeql test accept` để update expected.

**Yêu cầu:** Phân tích vì sao đó là regression bị che, đưa ra quy trình sửa model/query và retest.

### Bài 22 — CI thành green khi coverage thấp

Run A có 20 alerts, critical files 100/100; Run B chỉ 2 alerts, critical files 40/100 do parser timeout.

**Yêu cầu:** Chọn `INCONCLUSIVE_COVERAGE`, không tính FP reduction; đề xuất coverage guardrail.

### Bài 23 — Simpson’s paradox

PPV theo từng rule family giữ ổn định, nhưng overall PPV giảm vì bật thêm nhiều heuristics low-confidence.

**Yêu cầu:** Vẽ decomposition theo rule/version/population và phân biệt model quality với distribution shift.

### Bài 24 — Escaped vulnerability sau release

Incident chứng minh missing tenant check; các scans trước đó không có BOLA rule và ZAP chưa có authenticated fixtures.

**Yêu cầu:** Viết postmortem dựa root cause, capability gap, required tests và hành động CI; không gọi scanner luôn sai khi chưa có claim.

### Bài 25 — Bảo vệ report

SARIF/ZAP HTTP evidence chứa internal URL, bearer token và document content.

**Yêu cầu:** Thiết kế redaction, least privilege, TTL, restricted artifact storage và dashboard aggregate an toàn.

### Bài 26 — Xây dashboard đủ chiều

Thiết kế panel PPV with reviewed denominator, fixture recall, known FN register, UNKNOWN backlog, critical source/rule/route coverage, reviewer cost, time-to-adjudication và accepted-risk expiry. Nếu một required panel chưa có dữ liệu, tổng gate có được green không?

### Bài 27 — So chi phí giữa hai cách xác minh

Cách A giảm scanner runtime 4 phút nhưng làm reviewer xác minh thêm 10 giờ mỗi tuần; cách B tăng scanner runtime 2 phút và giảm reviewer 8 giờ.

**Yêu cầu:** Xác định cost boundary và quy đổi runner cost/human cost nhất quán; không lựa chọn chỉ bằng thời gian scanner.

### Bài 28 — Case study tổng hợp

Cho tuần giả có 240 raw observations, 90 unique candidates, 25 TP, 30 FP, 35 UNKNOWN, known-vulnerable fixtures 10/12 DETECT, 20 safe fixtures có 3 FP, authenticated routes 8/10.

**Yêu cầu:** Tính production reviewed PPV≈45.5%, fixture recall≈83.3%, fixture FPR=15%, unresolved share≈38.9% và giải thích vì sao **overall verdict là INCONCLUSIVE_COVERAGE** dù SAST rules/files đầy đủ.

## 29. Checklist đo lường hiệu quả SAST/DAST trung thực

- [ ] Đã thống nhất unit of analysis: raw alert, observation, logical finding, root cause và test scenario.
- [ ] Không gọi raw alert count là số vulnerabilities.
- [ ] Duplicate observations được liên kết, không tự gán FP vì trùng.
- [ ] Không gộp khác biệt trust boundary/source/tenant vào một issue nếu cần tests riêng.
- [ ] Rule claim được ghi rõ trước khi gán TP/FP.
- [ ] Ground truth đến từ code review/fixtures/runtime evidence độc lập với scanner.
- [ ] Có nhãn TP/FP/UNKNOWN/INCONCLUSIVE/NOT_RUN/COVERAGE_GAP riêng.
- [ ] Không dùng accepted risk hoặc fixed status thay nhãn detection history.
- [ ] PPV chỉ dùng TP/(TP+FP) trên tập đã adjudicate có định nghĩa rõ.
- [ ] FDR=FP/(TP+FP) không bị gọi nhầm là FPR.
- [ ] FPR chỉ tính khi có TN corpus thật với cùng unit/claim.
- [ ] Recall chỉ báo trên verified vulnerable corpus và scope phù hợp.
- [ ] Không báo production recall khi unknown vulnerabilities chưa có sampling method.
- [ ] Zero denominator được ghi NOT_ESTIMABLE, không mặc định 100%.
- [ ] Accuracy không thay thế precision/recall trong dữ liệu security class-imbalanced.
- [ ] Có sample size, sampling frame và confidence/uncertainty.
- [ ] Reviewed sample được phân tầng theo severity, tool, rule, language, scope.
- [ ] UNKNOWN/INCONCLUSIVE backlog có tuổi và reviewer owner.
- [ ] Critical unreviewed findings có SLA và escalation.
- [ ] Reopened/incorrect FP labels có audit trail và correction process.
- [ ] Reviewer agreement/disagreement được theo dõi khi cần.
- [ ] Known FN được lấy từ independent ground truth/fixtures/reviews/incidents.
- [ ] Known FN register chứa expected/observed và tool/rule/commit versions.
- [ ] Không coi knownFnCount=0 khi testCorpus=0 là recall 100%.
- [ ] Known FN do rule/model khác coverage gap do scanner không chạy.
- [ ] Có root cause categories cho FN_SOURCE/SINK/SUMMARY/BARRIER/EXTRACTION.
- [ ] Tất cả required unsafe positive fixtures vẫn được detect.
- [ ] Safe negative fixtures không bị rule báo sai claim.
- [ ] Near-miss fixtures kiểm same-name API/overloads/safe code.
- [ ] Rule tuning có corpus trước/sau bất biến và test regression.
- [ ] Không update expected test results theo scanner actual mà không review ground truth.
- [ ] Source SHA, branch, scanner version, rulepack digest, mode và analysis ID được lưu.
- [ ] SAST critical files parsed và required rules/queries executed được verify.
- [ ] CodeQL database thực thuộc đúng commit và có relevant methods.
- [ ] Semgrep effective includes/excludes, modes và parser errors được ghi.
- [ ] ZAP target build, auth/session, route/operation coverage đã được kiểm.
- [ ] API object authorization có positive controls A→A/B→B và negative A→B.
- [ ] 401/403/404 cho mọi request không tự được coi policy PASS.
- [ ] Scanner timeout/parse/report error không được chuyển thành zero vulnerabilities.
- [ ] Security Hotspot Safe không bị cộng như FP vulnerability.
- [ ] SonarQube Accepted và Fixed không được coi giống false positive/remediation proof.
- [ ] Có critical requirement cho known FN regression ở CI.
- [ ] Gate xét execution, coverage, positive fixtures và blocking risk tách biệt.
- [ ] PPV tăng không được dùng để biện hộ cho giảm required rule coverage.
- [ ] Historical TP labels còn giữ sau remediation.
- [ ] Accepted risks có owner, approver, expiry và controls.
- [ ] Effort tách time-to-review, hands-on minutes, queue wait, compute cost.
- [ ] Review events được aggregate trước join với nhiều observations.
- [ ] Cost per verified TP nói rõ tính những gì, loại những gì.
- [ ] Chi phí FN không bị định giá tùy tiện nếu thiếu impact evidence.
- [ ] Báo median/p95 review effort và age backlog, không chỉ averages.
- [ ] Dashboard drilldown được tới reason codes/fixtures với quyền truy cập thích hợp.
- [ ] Khi đổi rule/version/dedup definition, metrics trend có restatement/chú thích.
- [ ] Raw source traces, token, cookie, PII được redact/lưu restricted với TTL.
- [ ] Evidence/review owner có thể kiểm toán nhưng không lộ dữ liệu nhạy cảm.
- [ ] Có postmortem cho verified escapes và regression tests chống tái diễn.
- [ ] Không đánh “0 alerts” hoặc “0 known FN” thành “ứng dụng an toàn”.

## 30. Kết luận: đo chất lượng của quyết định, không đo độ đẹp của dashboard

Theo dõi **sai dương** giúp phát hiện rules quá rộng, model sai và chi phí review không cần thiết; theo dõi **bỏ sót đã biết** giúp thấy các khoảng trống thật trong taint model, extraction, parsing, scopes và API authentication; theo dõi **chi phí kiểm chứng** giúp quyết định nên cải thiện scanner performance, rule evidence, fixtures, triage capacity hay CI process.

Một chương trình đo hiệu quả SAST/DAST vững cần bốn điều:

1. **Định nghĩa rõ:** Alert ≠ logical vulnerability; TP/FP theo rule claim; FPR ≠ false discovery rate; recall chỉ đúng trên universe có ground truth.
2. **Chứng cứ đủ:** Scanner đúng commit/ruleset, required source/route/identity được kiểm, positive/negative fixtures còn hiệu lực, unresolved vẫn hiện ra.
3. **Chi phí có ngữ cảnh:** Người-phút, queue delay, CI compute, môi trường test và cost-to-fix được báo riêng, không dùng một số runner-minute che gánh nặng triage.
4. **Phản hồi thành hành động:** Fix source/sink/sanitizer models, bổ sung known-FN regression tests, bảo vệ runtime API policies bằng ZAP và custom A/B tests, giữ governance cho accepted risks, nâng chất lượng CI gate.

Với module **DEVSECOPS_SAST_DAST**, Semgrep và CodeQL là các quan sát **tĩnh** trên source/dataflow, OWASP ZAP là quan sát **động** trên routes/runtime behaviors; mỗi công cụ có strength và blind spot. **“Không phát hiện” không đồng nghĩa “không tồn tại”**—đặc biệt khi scanner chưa vào được file/endpoint hoặc rule chưa có capability. Mục tiêu cuối cùng là **ít lỗ hổng bị lọt hơn, ít cảnh báo sai tốn công hơn và quyết định release dựa trên chứng cứ**, chứ không phải chạy theo một tỷ lệ FP hoặc dashboard màu xanh.

## Tài liệu tham khảo

- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — yêu cầu và kiểm soát giúp định nghĩa claim/ground truth theo ứng dụng.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm runtime behavior và evidence.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — BOLA/BOPLA/BFLA và phân quyền API theo object/policy.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — semantics parameter binding, hỗ trợ review FP/FN SQLi.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — HTML/JS contexts và safe sinks.
- [Semgrep Documentation](https://semgrep.dev/docs/) — structural/taint scanning, rule writing, rule tests, parser/CI behavior.
- [Semgrep Writing Rules](https://semgrep.dev/docs/writing-rules/overview) — điều chỉnh rules với positive/negative samples.
- [CodeQL Documentation](https://codeql.github.com/docs/) — queries, dataflow, query testing, Java/Spring library modeling.
- [CodeQL Dataflow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — sources, sinks, local/global flows và taint.
- [GitHub Docs: Testing custom CodeQL queries](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/test-custom-queries) — `.qlref`, `.expected` và `codeql test run`.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — alerts, risk/confidence, passive/active scans, Context/authentication và API import.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — quét có repeatable scan plan, reports và tests.
- [SonarQube Server Documentation](https://docs.sonarsource.com/sonarqube-server/) — issue status, Security Hotspots, Quality Profile/Quality Gate và new-code scope.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — kiểm thử, quản lý phát hiện và remediation trong SDLC.
- [OASIS SARIF 2.1.0 Specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — mô hình reporting findings và code locations.
- [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security controls, assessment/monitoring governance.


