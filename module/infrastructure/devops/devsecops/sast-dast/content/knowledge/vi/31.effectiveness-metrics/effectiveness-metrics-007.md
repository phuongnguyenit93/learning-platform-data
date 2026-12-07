# Đánh giá chất lượng theo bộ mẫu đã xác minh thay vì số cảnh báo

Một dashboard an ninh báo rằng tuần này Semgrep tạo 230 cảnh báo, tuần trước có 410 cảnh báo. Liệu hiệu quả phát hiện đã cải thiện? Chưa chắc. Có thể nhóm đã sửa 180 lỗi thật; cũng có thể vừa tắt hai rule quan trọng, bỏ qua cả thư mục source hoặc chuyển sang scan một build thiếu module. Ở chiều ngược lại, số cảnh báo tăng cũng có thể là tín hiệu tốt nếu scanner vừa phát hiện những lỗ hổng trước đó bị bỏ sót.

**Số lượng cảnh báo không phải độ đo trực tiếp của chất lượng phát hiện.** Muốn đánh giá một scanner, rule, query pack hay quy trình phối hợp SAST/DAST, cần một **bộ mẫu đã được xác minh** (*validated benchmark/golden set*) với nhãn và bằng chứng độc lập: trường hợp nào thật sự có điểm yếu, trường hợp nào an toàn, những điều kiện nào phải thỏa, và scanner đã đúng hay sai trong đúng phạm vi đó.

Bài thuộc chương **Đo lường hiệu quả** của module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt SAST và DAST, đọc và xác minh lỗ hổng, kết hợp **Semgrep, CodeQL, OWASP ZAP** với CI/CD. Trọng tâm bài này là thiết kế cách **đo chất lượng phát hiện có thể tái lập**, thay vì thưởng/phạt theo tổng alert, số dòng report hay màu của dashboard.

> **Phạm vi an toàn:** mọi mẫu code và HTTP trong bài dùng repository, tài khoản, dữ liệu giả và môi trường lab/staging được phép. Những đoạn chứa code cố ý yếu chỉ dùng trong fixture kiểm thử cô lập, **không triển khai vào ứng dụng sản xuất**. Không chạy active DAST ngoài target/method/role được phê duyệt, không thu token/cookie thật vào corpus và không dùng dữ liệu khách hàng làm ground truth khi chưa được phép.

## 1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Giải thích vì sao tổng alerts, tổng findings “đã đóng” hoặc tỷ lệ job xanh **không đủ** đo năng lực scanner.
2. Xây dựng một **validated corpus** gồm cả trường hợp có điểm yếu và không có điểm yếu, với nguồn gốc, nhãn, bằng chứng, reviewer, version và phạm vi.
3. Phân biệt **ground-truth label**, **scanner prediction**, **adjudication state** và **scan validity**.
4. Tạo ma trận **TP, FP, FN, TN**, tính precision, recall, specificity, false-positive rate, F1 và giải thích denominator.
5. Đọc kết quả khi lớp dương hiếm, mẫu nhỏ, có duplicates hoặc cảnh báo không ghép được vào một case đã định nghĩa.
6. Thiết kế oracle của các mẫu SAST: source→sink, sanitizer, parameter binding, framework semantics và reachability.
7. Thiết kế oracle của các mẫu DAST: đúng target build, auth/session, role/tenant, fixture, sink reachability, HTTP response và postflight health.
8. So sánh hai phiên bản Semgrep ruleset, CodeQL query pack hoặc ZAP test plan **trên cùng bộ mẫu và điều kiện thực thi**.
9. Đánh giá detector theo từng loại lỗ hổng, ngôn ngữ, framework, mức độ rủi ro và chi phí triage; không che độ lệch bằng một điểm trung bình.
10. Tích hợp regression benchmark và quality gate vào CI/CD với các trạng thái **VALID, PARTIAL, INVALID, INCOMPLETE** thay vì biến missing evidence thành 0 alerts.

## 2. Vì sao đếm cảnh báo gây hiểu lầm?

### 2.1. Một alert là một quan sát của công cụ, chưa phải sự thật

Một **alert** thường gồm rule/query/check ID, vị trí code hoặc HTTP request, thông điệp, severity/confidence do công cụ suy ra và một phần bằng chứng. Nó có thể là:

- **True positive (TP):** công cụ phát hiện đúng một case dương đã được xác minh.
- **False positive (FP):** công cụ báo case âm theo oracle đã được xác minh.
- **Duplicate:** nhiều alerts cùng chỉ tới một root cause/case.
- **Needs review/unknown:** chưa có đủ bằng chứng để kết luận.
- **Not evaluated:** alert ngoài phạm vi corpus hoặc run không hợp lệ; không được tự ép vào FP.

Một finding an ninh “cao” do tool gắn nhãn không tự chứng minh lỗ hổng khai thác được. Một vulnerability được xác nhận vẫn có thể chưa được tool phát hiện (FN). Chất lượng đo cần tách **sự thật được kiểm tra độc lập** và **đầu ra detector**.

### 2.2. Bốn tình huống cho cùng một thay đổi số alerts

| Thay đổi dashboard | Có thể tốt | Có thể xấu hoặc chưa biết |
| --- | --- | --- |
| 100 → 20 alerts | 80 lỗi thật đã được fix và verify | Tắt ruleset, mất module, giảm coverage |
| 20 → 100 alerts | Query mới tìm được điểm yếu quan trọng | Rule mới nhiễu, 80 duplicates |
| 0 alerts sau một bản build | Không phát hiện trong các checks hợp lệ | Scanner crash, thiếu auth, quét login page |
| 100 findings “closed” | Fix, verification, triage hiệu quả | Đóng hàng loạt bằng suppression vô căn cứ |

**Không thể xếp hạng scanner A và B chỉ từ tổng cảnh báo** nếu không biết ground truth, phạm vi, input, trạng thái scan, rulepack, duplicates và cách triage.

### 2.3. Đếm alert và đo detector là hai mục đích khác nhau

Tổng alerts vẫn có ích cho **dự báo tải triage**, dung lượng lưu trữ và nhận biết xu hướng bất thường. Nhưng nó không nên là **KPI chất lượng duy nhất**. Cần phân biệt:

- **Volume:** bao nhiêu raw alerts sinh ra?
- **Detection quality:** TP/FP/FN trên corpus đã xác minh là bao nhiêu?
- **Coverage/validity:** những mẫu nào thực sự được phân tích/tiếp cận hợp lệ?
- **Operational utility:** developer mất bao lâu để xác minh và sửa?
- **Risk reduction:** lỗ hổng quan trọng đã được sửa/verify trên đúng build chưa?

Tối ưu một trục có thể làm xấu trục khác: xóa rule làm giảm volume và công triage nhưng có thể tăng FN; tăng độ nhạy giúp tăng recall nhưng có thể tăng FP.

### 2.4. Phân biệt “không có alert” với “không được kiểm tra”

```mermaid
flowchart TD
    A["Scanner trả 0 alerts"] --> B{"Đúng source/build, scope và run hợp lệ?"}
    B -->|"Không / chưa rõ"| C["INCOMPLETE — không tính là TN"]
    B -->|"Có"| D{"Case có ground-truth label đã xác minh?"}
    D -->|"Không"| E["UNLABELED — cần adjudication"]
    D -->|"Có"| F{"Ground truth dương hay âm?"}
    F -->|"Dương"| G["FN trên case đó"]
    F -->|"Âm"| H["TN trên case đó"]
```

Một request bị chặn ở login hoặc một module Java không được CodeQL extract phải ghi **COVERAGE_INCOMPLETE**; không được nâng chúng thành **true negative** chỉ vì report trống.

## 3. Định nghĩa một “case” để đo nhất quán

### 3.1. Chọn đơn vị đánh giá trước khi tính metric

Đơn vị đánh giá (*evaluation unit*) phải được định nghĩa **trước khi so sánh kết quả**. Ví dụ:

| Kiểu kiểm tra | Một case có thể là | Cạm bẫy |
| --- | --- | --- |
| Semgrep/CodeQL source rule | Một root cause/callsite tại commit, rule hypothesis và code context cụ thể | Một lỗ hổng tạo nhiều locations |
| CodeQL taint analysis | Một source→sink path/hypothesis tại code revision cố định | Nhiều paths cùng một root cause |
| SQL injection DAST | Method + route + field + fixture + sink + test environment | 200 HTML login vẫn bị đếm là test |
| BOLA/IDOR | Route + object fixture + actor role/tenant + access invariant | 403 do sai auth bị coi là bảo vệ đúng |
| XSS DAST | Input source + output/DOM context + render state + test oracle | Chuỗi được phản chiếu không đồng nghĩa thực thi |
| API security regression | Operation + version + principal + workflow state + expected behavior | Đếm một path làm nhiều methods mất khỏi mẫu số |

Đánh giá **theo root cause** phù hợp khi cần tránh duplicates. Đánh giá **theo path** phù hợp cho câu hỏi kỹ thuật như taint paths nhưng có thể phóng đại số positives nếu một lỗ hổng có hàng chục đường. Ghi rõ unit và chỉ so sánh metric khi unit như nhau.

### 3.2. Hai tầng nhãn bắt buộc phân biệt

1. **Ground truth:** thực tế case dương/âm được xác minh bằng bằng chứng, cố định theo version.
2. **Prediction:** scanner có phát hiện case đó theo quy tắc matching đã định nghĩa hay không.

Với case dương, ground truth không phải đơn giản là “Semgrep từng báo”. Với case âm, ground truth không phải “ZAP không báo”. Nếu lấy chính kết quả tool làm oracle, phép đo trở thành **tự chứng minh** và không đánh giá được FN.

### 3.3. Các trạng thái nhãn đề xuất

| Nhãn | Ý nghĩa | Có được vào ma trận nhị phân? |
| --- | --- | --- |
| **CONFIRMED_POSITIVE** | Hypothesis bảo mật đúng trong context, có evidence | Có, thuộc lớp dương |
| **CONFIRMED_NEGATIVE** | Hypothesis cụ thể đã bị bác bỏ bằng code/runtime oracle | Có, thuộc lớp âm |
| **UNRESOLVED** | Reviewer chưa đồng thuận hoặc thiếu context | Không, cần xử lý |
| **NOT_APPLICABLE** | Case không áp dụng cho asset/hypothesis này, có lý do | Thường tách riêng |
| **COVERAGE_INCOMPLETE** | Source/runtime chưa được kiểm tra hợp lệ | Không, ghi gap |
| **RETIRED** | Case không còn đại diện hoặc fixture lỗi thời | Không trong bản benchmark hiện hành |

Không đồng nhất **CONFIRMED_NEGATIVE** với “không có bất kỳ lỗ hổng nào trong file/endpoint”. Nhãn âm chỉ phủ định **hypothesis và điều kiện cụ thể** được ghi trong case.

### 3.4. Mẫu bản ghi cho một case

```yaml
schema_version: "security-golden-case-v1"
case_id: "SQL-JAVA-014"
kind: "SAST"
repository: "sample-orders-lab"
source_revision: "<immutable-commit>"
language: "java"
framework: "spring-jdbc"
weakness_family: "sql-injection"
evaluation_unit: "root-cause-callsite"
subject_ref: "src/main/java/lab/OrderRepository.java"
hypothesis: "Untrusted keyword is concatenated into SQL statement text"
ground_truth: "CONFIRMED_POSITIVE"
oracle_ref: "REVIEW-014"
fixture_ref: "LAB-014"
reviewers: ["reviewer-a", "reviewer-b"]
adjudicated_at: "<actual-date>"
policy_version: "evaluation-policy-v1"
exclusions: []
```

Đây là **schema nội bộ minh họa**, không phải định dạng native của Semgrep/CodeQL/ZAP. Những đường dẫn/refs phải tồn tại và được kiểm tra trong corpus thật; không điền review evidence giả rồi coi như đã adjudicate.

### 3.5. Không gộp case “không chạy được” với case âm

Nếu fixture còn thiếu, ZAP có thể trả 404 trước sink; nếu CodeQL extract thiếu file, không có result path. Trong cả hai trường hợp, case **chưa được kiểm tra đúng**. Phải giữ riêng:

```text
case_id = SQL-JAVA-014
ground_truth = CONFIRMED_POSITIVE
scan_status = ANALYSIS_INCOMPLETE
prediction = NOT_EVALUATED
confusion_matrix_contribution = NONE
```

Khi scan được sửa và chạy hợp lệ, nếu không báo case dương, **lúc đó** mới tính một FN. Tách validity giúp không “thưởng” scanner vì nó không thực sự nhìn thấy code hoặc request.

## 4. Xây bộ mẫu đã xác minh đáng tin

### 4.1. Nguồn của positive cases

Có thể lấy mẫu dương từ:

- Các lỗ hổng đã được fix và có **regression tests** tái lập nguyên nhân.
- Fixture an toàn dành cho học tập có code cố ý yếu và oracle rõ.
- Findings được hai reviewer xác minh bằng code/data-flow/runtime evidence.
- Sự cố thật đã được **anonymize và tái dựng trong lab** theo policy.
- Một số benchmark công khai được thẩm định lại, vì nhãn và kiến trúc có thể không khớp stack hiện tại.

Không đưa code bí mật, secrets hoặc HTTP dữ liệu người dùng thật vào bộ mẫu chia sẻ rộng. Một case positive không cần kèm payload nguy hiểm có thể áp dụng ngoài lab; có thể giữ bằng chứng source/sink, expected behavior và assertions trong môi trường cô lập.

### 4.2. Negative cases không thể bỏ qua

Bộ mẫu chỉ có lỗ hổng sẽ đo recall, **không đo khả năng tránh báo sai**. Cần cả những ví dụ âm mà rule thường dễ nhầm:

- SQL statement cố định, giá trị truyền qua **parameter binding** đúng API.
- Dữ liệu không tin cậy được mã hóa đầu ra theo **đúng HTML/JS/URL context**.
- Dữ liệu đi qua sanitizer phù hợp với loại sink và không bị decode lại.
- API thực thi object-level authorization ở backend đúng tenant/owner.
- Input được validate hợp lệ nhưng không hề chạm sink mà rule đang giả định.
- Source/sink path không reachable trong build được xét, nếu có bằng chứng.
- Generated/test/mock code được phân loại theo scope rõ ràng.

Mẫu âm cần gần thực tế, bao gồm **hard negatives**: trông giống vulnerability về cú pháp nhưng có barrier chứng minh được. Không biến “tool đã ignore file” thành negative case.

### 4.3. Chọn tập đại diện, không chỉ những ca dễ

Một corpus cân đối cần xét:

| Trục phân tầng | Ví dụ |
| --- | --- |
| Weakness | SQL injection, XSS, command injection, path traversal, BOLA, SSRF |
| Language/framework | Java/Spring, JavaScript/Node, Python/framework trong phạm vi |
| Source/sink shape | Một hàm, liên hàm, async, wrapper, framework API |
| Control | Validated binding, output encoding, allowlist, authz guard |
| Complexity | Direct call, helper indirection, generated code, alias/data flow |
| Runtime | Anonymous, authenticated, role/tenant, workflow state, API version |
| Severity/impact | High-impact routes và ordinary input paths |
| History | Regression đã sửa, rule mới, FP đã từng xuất hiện, FN từng được điều tra |

Không cần phân bố dương/âm trong corpus giống production ở mọi giai đoạn; nhưng phải ghi **sampling scheme**, vì precision từ tập cân đối nhân tạo không tự là precision trong stream alerts thực tế nơi tỷ lệ lỗi thật thường khác.

### 4.4. Bốn loại fixture đặc biệt hữu ích

| Fixture | Mục đích | Cặp đối chứng cần có |
| --- | --- | --- |
| **Minimal positive** | Chứng minh detector bắt pattern cốt lõi | Minimal negative cùng API/context |
| **Hard negative** | Bắt hiện tượng báo sai do wrapper/barrier | Positive biến thể chỉ khác barrier |
| **Regression positive** | Giữ khả năng phát hiện một lỗi từng bỏ sót | Fixed version của cùng root cause |
| **Integration/DAST scenario** | Kiểm tra cả route/auth/data/response oracle | Invalid-auth hoặc missing-fixture control để kiểm tra gate |

**Không chỉ sửa mã rồi so tổng alerts trước/sau.** Cần case identity và ground-truth hypothesis đủ ổn định để biết detector có thực sự cải thiện, hay chỉ thay output formatting.

### 4.5. Phân tách development set và holdout set

Để tránh “học thuộc bài kiểm tra”:

1. Dùng **development corpus** công khai trong đội để viết/debug Semgrep rules và CodeQL queries.
2. Giữ một **holdout corpus** có quyền truy cập phù hợp và không dùng trực tiếp để tuning từng rule.
3. Khi bổ sung case vì một incident hoặc false negative mới, ghi **lịch sử** và ngày có hiệu lực.
4. Báo điểm trên development và holdout **riêng**, kèm kích thước mẫu.
5. Sau nhiều vòng tuning lặp lại, holdout có thể đã bị “rò rỉ” qua phản hồi; cần thêm case mới và review cơ chế đánh giá.

Không đưa secrets thật vào holdout để làm “khó đoán”. Khó khăn của mẫu phải đến từ **ngữ nghĩa bảo mật**, không từ rủi ro dữ liệu.

## 5. Quy trình xác minh nhãn (adjudication)

### 5.1. Một reviewer độc lập phải có thể tái hiện lý do

Để một mẫu được coi là **validated**, bản ghi cần đủ:

1. **Hypothesis:** điều gì cụ thể bị nghi là yếu điểm? Ví dụ “input `keyword` đi vào SQL statement text không qua binding”.
2. **Context:** commit/build, framework/driver version, đường code hoặc route/role/fixture.
3. **Evidence:** source→sink path, guard/encoding, unit/integration assertion, request/response đã xử lý.
4. **Oracle:** kỳ vọng nào xác nhận hoặc bác bỏ hypothesis?
5. **Review:** ai kiểm tra, ngày nào, dựa trên chính sách/contract nào?
6. **Resolution:** POSITIVE, NEGATIVE hoặc UNRESOLVED; mức tin cậy và giới hạn.
7. **Reproducibility:** người khác có thể dùng fixture đã cấp quyền để chạy lại không?

Một câu “looks fine” hoặc “scanner says SQL injection” **không đủ** cho nhãn vàng.

### 5.2. Hai người review độc lập và quyết định bất đồng

Với các case trọng yếu hoặc khó:

- Người A đọc code/flow và đưa kết luận **trước khi xem prediction** nếu có thể.
- Người B kiểm chứng bằng góc nhìn khác: framework semantics, test fixture, runtime oracle hoặc threat model.
- Nếu bất đồng, ghi riêng hai kết luận và bằng chứng, chuyển **UNRESOLVED** cho adjudicator/owner.
- Không lấy số đông hoặc severity của tool thay bằng chứng.
- Nếu thay nhãn sau điều tra, **version hóa label** và ghi lý do; không âm thầm sửa lịch sử.

Số đo agreement giữa reviewers có thể hữu ích để xem mức độ khó của corpus, nhưng **agreement không tự là ground truth**: hai người cùng hiểu sai API vẫn có thể đồng ý với nhau.

### 5.3. Xác minh positive SAST

Ví dụ một đường SQL injection giả định cần có:

```text
Source: request parameter keyword
  → transform: concatenated into SQL string
  → sink: JDBC executeQuery(sql)
  → missing barrier: SQL value not bound as parameter
  → reachable: relevant controller/service path in target revision
```

Reviewer cần kiểm tra:

- Source có thực sự không tin cậy ở boundary?
- Dữ liệu có thực sự đi vào **cấu trúc statement text** hay chỉ làm bind value?
- Có allowlist, parameterization hoặc framework behavior chặn hypothesis?
- Wrapper/driver overload nào được gọi trong đúng version?
- Path có reachable trong build và feature flags đang xét?
- Có nhầm dữ liệu vốn là constant/enum với user input không?

Một taint path của CodeQL có thể là evidence kỹ thuật tốt nhưng vẫn cần kiểm tra **semantics và reachability**. Không gọi mọi path tự động là exploitability đã chứng minh.

### 5.4. Xác minh negative SAST

Ví dụ:

```java
// Lab fixture: safe value binding.
String sql = "SELECT id FROM catalog WHERE name = ?";
return jdbcTemplate.query(sql, rowMapper, inputName);
```

Nếu một rule báo SQL injection vì chỉ thấy `inputName` đi vào lời gọi query, reviewer cần xác minh overload và binding của thư viện tương ứng. Với **statement template cố định + bind đúng kiểu**, hypothesis “input tạo cấu trúc SQL text” có cơ sở bị bác bỏ tại callsite. Điều này **không chứng minh file an toàn trước mọi loại lỗ hổng**.

### 5.5. Xác minh positive/negative DAST

Một API authorization case nên có:

```text
Environment: isolated staging, immutable image digest D1
Fixture: ORDER-A belongs to Alice in tenant A
Positive control:
  Alice → GET /api/orders/ORDER-A → expected 200 JSON owner=A
Negative control:
  Bob (tenant B) → same object → expected no A data
Scan prerequisite:
  Both subjects verified via auth canary
```

Nếu Bob nhận dữ liệu của tenant A khi không được phép, hypothesis BOLA có evidence dương. Nếu Bob bị từ chối theo contract sau khi cả hai canaries hợp lệ, hypothesis cụ thể được bác bỏ trong tình huống đó. Nếu Bob bị redirect về login, **không thể gọi đó là negative được xác minh**; setup sai hoặc session hết hạn.

### 5.6. Oracle thất bại làm case tạm không thể chấm điểm

Một nhãn ground truth có thể vẫn đúng từ code review, nhưng lần chạy DAST hiện tại không tới được sink do:

- session hết hạn;
- fixture chưa seed;
- request 415 do Content-Type sai;
- 422 vì thiếu field bắt buộc;
- gateway còn chạy image cũ;
- WAF/rate limiting ngăn traffic;
- browser không đi qua proxy.

Khi vậy ghi **NOT_EVALUATED/INVALID_RUN**. Không coi scanner không alert là FN trong phép đo detector có phạm vi hợp lệ; nhưng phải báo coverage thấp và lý do vận hành. Nếu mục tiêu đo **end-to-end pipeline effectiveness**, có thể tính thêm **miss due to pipeline invalidity** ở một chỉ số riêng, không tráo nó vào ma trận detector.

### 5.7. Chứng cứ phải có vòng đời

Một nhãn hôm qua có thể sai hôm nay nếu:

- code đã refactor;
- framework/driver thay semantics;
- route đổi role/tenant;
- fixture contract thay đổi;
- scanner rule/query pack thay hypothesis;
- test environment đổi policy SSO/WAF.

Giữ **label history**, source/digest, review trigger và trạng thái RETIRED/REQUIRES_READJUDICATION. Không so scan năm nay với nhãn của một source revision đã biến mất nếu chưa xác minh sự tương đương.

## 6. Từ bộ mẫu tới ma trận nhầm lẫn

### 6.1. Định nghĩa TP, FP, FN, TN

Với từng case hợp lệ và nhãn nhị phân đã xác minh:

| | Ground truth: có điểm yếu | Ground truth: không có điểm yếu của hypothesis này |
| --- | --- | --- |
| **Scanner phát hiện khớp case** | **TP** | **FP** |
| **Scanner không phát hiện case** | **FN** | **TN** |

Lưu ý:

- Case **UNRESOLVED**, **RETIRED**, **NOT_APPLICABLE**, **INVALID/NOT_TESTED** không tự vào bốn ô.
- Raw alerts ngoài corpus cần ghi riêng để triage; không tự xem là FP.
- Một case với ba alerts cùng root cause vẫn thường được tính **một TP** ở mức case-level.
- Một report rỗng do scanner crash không được suy toàn bộ cases âm là TN.

### 6.2. Ví dụ có thể tính tay

Cho một validated benchmark có **100 cases**:

- 20 confirmed positives.
- 80 confirmed negatives.
- Scanner phát hiện đúng 14 positives.
- Bỏ sót 6 positives.
- Báo sai 10 negatives.
- Không báo 70 negatives.

| Chỉ số đếm | Giá trị | Cách kiểm tra |
| --- | ---: | --- |
| TP | 14 | Phát hiện đúng case dương |
| FN | 6 | Bỏ sót case dương |
| FP | 10 | Báo trên case âm |
| TN | 70 | Không báo trên case âm |
| Tổng positives | 20 | TP + FN |
| Tổng negatives | 80 | FP + TN |
| Tổng cases | 100 | TP + FP + FN + TN |
| Predicted positives | 24 | TP + FP |

Với **24 predictions/alerts đã được ghép một-một vào các cases**, scanner không đạt precision 100% chỉ vì report có 24 findings; 10 trong số đó bị oracle bác bỏ. Mặt khác, 6 lỗ hổng thật **không tạo alert nào**.

### 6.3. Precision: trong các case được báo, bao nhiêu là thật?

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

Với ví dụ:

\[
\mathrm{Precision}=\frac{14}{14+10}=\frac{14}{24}\approx58{,}33\%.
\]

Diễn giải: trong tập **case-level predictions thuộc corpus có nhãn**, khoảng 58,33% là true positives. **Không** tự diễn giải thành “58% alerts production đều thật” khi corpus bị chọn theo tỷ lệ positive/negative khác thực tế hoặc còn nhiều alerts chưa được adjudicate.

### 6.4. Recall/sensitivity: trong các case thật, phát hiện được bao nhiêu?

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Ví dụ:

\[
\mathrm{Recall}=\frac{14}{14+6}=70\%.
\]

Diễn giải: detector phát hiện được 14/20 case dương đã xác minh trong điều kiện thử hợp lệ. Recall không được suy từ số alerts vì những FN **không có alert để đếm**.

### 6.5. Specificity và false-positive rate

\[
\mathrm{Specificity}=\frac{TN}{TN+FP},\qquad
\mathrm{FPR}=\frac{FP}{FP+TN}=1-\mathrm{Specificity}.
\]

Trong ví dụ:

\[
\mathrm{Specificity}=\frac{70}{80}=87{,}5\%,\qquad
\mathrm{FPR}=\frac{10}{80}=12{,}5\%.
\]

Một FPR 12,5% trên negatives của corpus có thể tạo lượng nhiễu lớn trong một codebase với hàng nghìn patterns an toàn. Tác động vận hành còn phụ thuộc **tần suất xuất hiện những patterns ấy** và cơ chế dedup/triage.

### 6.6. F1-score cân bằng precision và recall

\[
F_1=\frac{2\,PR}{P+R}=\frac{2TP}{2TP+FP+FN}.
\]

Ví dụ:

\[
F_1=\frac{28}{28+10+6}=\frac{28}{44}\approx63{,}64\%.
\]

F1 hữu ích khi cần một con số tổng hợp giữa precision và recall, nhưng **không thay phân tích FN nghiêm trọng, class imbalance hoặc quality gate**. Hai detectors có F1 giống nhau có thể có phân bố FP/FN rất khác.

### 6.7. Accuracy dễ che vấn đề lớp dương hiếm

\[
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}.
\]

Ví dụ:

\[
\mathrm{Accuracy}=\frac{14+70}{100}=84\%.
\]

Nếu một corpus có 990 negatives và 10 positives, detector **luôn nói không có lỗ hổng** sẽ đạt accuracy 99% nhưng **recall 0%**. Bởi vậy accuracy gần như không đủ nếu dùng làm KPI duy nhất cho bài toán phát hiện điểm yếu hiếm.

### 6.8. Nếu mẫu số bằng 0 thì sao?

- Không có prediction dương: `TP+FP=0`, precision **không xác định** theo công thức thông thường.
- Corpus không có case dương: `TP+FN=0`, recall **không xác định**.
- Corpus không có case âm: `TN+FP=0`, FPR/specificity **không xác định**.

Trong report, ghi **N/A (zero denominator)** và nguyên nhân; nếu implementation chọn một quy ước như precision=0 khi không có predictions, phải công bố rõ để tránh so sánh sai. Không tự coi N/A là 100% tốt.

### 6.9. Công thức nâng cao: F-beta cho nhu cầu rủi ro khác nhau

\[
F_\beta=(1+\beta^2)\frac{PR}{\beta^2P+R}.
\]

Với `β>1`, metric cho recall trọng số cao hơn precision; với `β<1` thì ngược lại. Chọn β **trước khi chạy thí nghiệm**, theo risk appetite và cost of misses/triage; không đổi β sau khi thấy kết quả để một tool thắng.

Trong security, một FN ở authentication boundary quan trọng có thể đáng lo hơn nhiều FP nhỏ. Tuy nhiên F-beta vẫn là một số trung bình, nên cần các **hard gates riêng** cho những case quan trọng.

## 7. Ví dụ so sánh scanner A, B và C

### 7.1. Cùng 100 cases, cùng nhãn, cùng điều kiện

Giữ 20 positives và 80 negatives, mọi run đều **VALID**:

| Metric | Scanner A | Scanner B | Scanner C |
| --- | ---: | ---: | ---: |
| TP | 14 | 17 | 3 |
| FN | 6 | 3 | 17 |
| FP | 10 | 5 | 0 |
| TN | 70 | 75 | 80 |
| Raw case-level positive predictions | 24 | 22 | 3 |
| Precision | 58,33% | 77,27% | 100% |
| Recall | 70,00% | 85,00% | 15,00% |
| FPR | 12,50% | 6,25% | 0,00% |
| F1 | 63,64% | 80,95% | 26,09% |

Scanner B tạo **ít predictions hơn A** nhưng phát hiện nhiều lỗ hổng thật hơn và báo sai ít hơn. Scanner C tạo **ít nhất**, precision tuyệt đối trên ba predictions, nhưng bỏ sót 17/20 positives. **Không thể trao giải cho C vì “noise thấp” nếu mục tiêu là phát hiện các yếu điểm quan trọng.**

### 7.2. So sánh có điều kiện

Để khẳng định B cải thiện so với A, cần:

- đúng corpus version, cùng 100 cases và nhãn;
- cùng evaluation unit, rule-to-case matching policy;
- đúng source/build/fixture và phiên bản tool được ghi;
- không case nào bị INVALID/NOT_TESTED mà không công bố;
- cùng cách xử lý duplicates, suppressed findings, out-of-scope alerts;
- khác biệt được đối chiếu **theo từng case** để thấy các FP/FN đã đổi.

Nếu B chạy thiếu 10 cases mà bảng vẫn điền TN cho chúng, mọi con số đều vô nghĩa. **Coverage validity là điều kiện đầu vào của metric**, không phải footnote trang trí.

### 7.3. Paired comparison có nhiều thông tin hơn một tỷ lệ

Với cùng corpus, lập danh sách:

```text
A đúng, B đúng: cả hai detect/bác bỏ đúng cùng case
A sai, B đúng: B khắc phục một lỗi của A
A đúng, B sai: B gây regression trên case từng đúng
A sai, B sai: lỗi còn tồn tại ở cả hai
```

Đếm cặp này theo **case ID**, nhất là nhóm positives high-impact. Một metric tổng tốt hơn nhưng làm mất phát hiện lỗ hổng auth nghiêm trọng vẫn có thể là regression cần BLOCK theo policy.

### 7.4. Số alert có thể thay chỉ vì dedup khác

Nếu A tạo 24 positive predictions nhưng có 60 raw records vì cùng root cause nhiều taint paths, còn B tạo 22 predictions và 22 records, **raw alert volume** rất khác **case-level detection**. Dashboard phải có cả:

- raw alerts;
- unique finding groups/root causes;
- matched corpus cases;
- unknown/out-of-corpus alerts;
- reviewer decisions.

Nếu không, một thay đổi formatting/dedup có thể bị hiểu nhầm là thay đổi năng lực scanner.

## 8. Thống kê và giới hạn suy luận từ corpus

### 8.1. Corpus nhỏ có độ bất định lớn

Một detector bắt 9/10 positives có observed recall 90%, nhưng chỉ cần bỏ sót thêm một case là recall còn 80%. Với 900/1.000 positives, một case thay đổi ít ảnh hưởng hơn. Vì vậy mọi dashboard cần công bố **n (kích thước mẫu)**, không chỉ phần trăm.

Nếu muốn so sánh cải thiện với độ tin cậy thống kê, dùng **khoảng tin cậy phù hợp** (ví dụ Wilson interval cho tỷ lệ hoặc bootstrap theo case cho chênh lệch paired) và kiểm tra giả định lấy mẫu. Không kết luận “tăng 2% có ý nghĩa” chỉ từ hai số phần trăm khi chưa biết sample size và tương quan.

### 8.2. Class imbalance và prevalence shift

Một corpus cố ý cân bằng 50 positives/50 negatives giúp debug rule; nhưng production có thể có rất ít điểm yếu thật trong hàng chục nghìn callsites. Khi prevalence thay đổi, **precision trong sản xuất có thể khác mạnh**, ngay cả khi sensitivity/specificity tương tự.

Theo mô hình nhị phân đơn giản:

\[
P(\mathrm{vuln}\mid\mathrm{alert})
=\frac{\mathrm{TPR}\,\pi}
{\mathrm{TPR}\,\pi+\mathrm{FPR}(1-\pi)},
\]

trong đó `π` là tỷ lệ cases thật sự có điểm yếu trong quần thể mục tiêu. Công thức giả định tỷ lệ TPR/FPR của corpus đại diện cho quần thể đó; trong thực tế có **dataset shift**, nên phải thận trọng.

Không lấy con số precision từ curated corpus rồi quảng cáo như “xác suất mỗi alert production là thật” nếu không có nghiên cứu về độ đại diện và prevalence.

### 8.3. Stratification: đừng để nhóm lớn che nhóm nhỏ

Giả sử rule tìm SQL injection có recall rất cao ở Java nhưng gần như bỏ sót một framework Python hiếm. Gộp toàn corpus và tính một micro recall có thể giấu nhóm yếu đó.

Báo:

- **Micro metrics:** cộng TP/FP/FN/TN trên các cases trong những nhóm tương thích rồi tính chỉ số.
- **Macro metrics:** tính metric theo nhóm rồi lấy trung bình nhóm, công bố cách xử lý nhóm không có denominator.
- **Per-group metrics:** từng weakness, language, framework, role, source/sink path, severity và dataset slice.

Macro dễ nhấn mạnh nhóm nhỏ nhưng cũng dễ dao động khi số mẫu ít. Cần hiển thị cả **counts và confidence/uncertainty**.

### 8.4. Risk weighting có ích, nhưng không thay counts gốc

Một nhóm có thể đặt trọng số cao hơn cho missing detection ở authz, secret exposure hoặc injection trên dữ liệu nhạy cảm. Tuy nhiên:

1. Định nghĩa trọng số từ risk model **trước khi đo**.
2. Dùng tiêu chí có thể giải thích (impact, likelihood, asset).
3. Giữ **TP/FP/FN/TN thô và metrics không trọng số**.
4. Báo weighted metric như một góc nhìn bổ sung, không che lỗi.
5. Duy trì hard gates cho critical cases nếu policy cần.

Trọng số không phải “sự thật khách quan” và không nên được chỉnh để một rulepack trông đẹp hơn trong báo cáo.

### 8.5. Precision trong review queue có thể bị selection bias

Nếu chỉ triage 20 alerts dễ nhất trong tổng 500, tỷ lệ 18 TP/20 không đại diện cho toàn bộ queue. Cần:

- ghi phương thức chọn mẫu;
- ưu tiên **random hoặc stratified sampling** khi muốn ước lượng quần thể;
- giữ trạng thái UNKNOWN cho alerts chưa review;
- nếu chỉ review high severity, đặt metric tên **precision@reviewed-high-severity**, không gọi overall precision;
- không lấy unresolved mặc định là false positive hoặc true positive.

Để đo FN phải có **independent positive cases**; không thể tìm FN chỉ bằng cách đọc alerts của scanner.

## 9. Ghép alert với case và loại duplicate đúng cách

### 9.1. Cần có matching policy được công bố

SAST có thể ghi line number thay đổi sau refactor, CodeQL có thể chỉ ra nhiều taint paths, ZAP có thể phát nhiều alerts cho các biến thể URL/query. Nếu chỉ ghép bằng **tên file + số dòng** hoặc **URL nguyên văn**, dễ phân loại sai TP/FP/FN.

Một matching policy theo root cause có thể xét:

1. Repository/source commit hoặc environment/deployment digest.
2. Rule/check family và **hypothesis**, không chỉ text của message.
3. Source/sink/callsite hoặc HTTP method/normalized route/input field.
4. Role/tenant/fixture/workflow state nếu security invariant phụ thuộc context.
5. Cùng một root cause hay nhiều độc lập?
6. Có bằng chứng đủ để quy một alert về đúng case không?

Không để matcher tự động quyết định những trường hợp mơ hồ mà không ghi **AMBIGUOUS_MATCH/REVIEW_REQUIRED**.

### 9.2. One-to-many và many-to-one

| Quan hệ | Ví dụ | Cách xử lý khi đo case-level |
| --- | --- | --- |
| 1 case → nhiều alerts | Một SQL concat được nhiều rules/paths báo | Một positive case detected; thêm duplicate count |
| Nhiều cases → 1 alert | Một message gộp nhiều sinks | Chỉ gán các cases có evidence rõ, ghi limit |
| Một alert → không thuộc corpus | Rule mới báo file ngoài benchmark | UNMATCHED/OUT_OF_CORPUS, triage riêng |
| Case dương → không alert | Mẫu injection thật detector bỏ sót | FN **nếu scan hợp lệ và case reachable** |
| Case âm → một alert | Safe JDBC bind call bị cảnh báo | FP theo ground-truth hypothesis |
| Run không hợp lệ | Missing module/fixture/auth | NOT_EVALUATED, không cho vào confusion matrix |

Một danh sách alert có thể rất dài, nhưng số case dương được phát hiện không thể vượt **số case dương hợp lệ** trong benchmark. Đếm raw alerts như TP sẽ phóng đại recall.

### 9.3. Thay đổi đường dẫn không làm thay đổi bản chất case

Một case ID ổn định nên tham chiếu **ngữ nghĩa và source revision**; các vị trí file/line là evidence để định vị, không phải định danh duy nhất. Khi code refactor:

- đối chiếu root cause/logic với case cũ;
- xác minh hypothesis còn phù hợp;
- cập nhật source mapping có version;
- nếu semantics khác, **retire case cũ/tạo case mới** thay vì ép match.

Không làm “fuzzy matching” quá rộng tới mức một alert khác loại vẫn được tính TP chỉ vì nó nằm trong cùng file.

### 9.4. Rule attribution khác finding-level quality

Một SQL injection có thể được phát hiện bởi rule Semgrep A và query CodeQL B. Nếu báo metric **theo công cụ**, cả hai có thể được đánh dấu detected cho case này khi chạy riêng. Nhưng nếu đánh giá **combined pipeline**, cùng root cause chỉ nên đếm **một detection**, không cộng thành hai vulnerabilities.

Đồng thời cần đo:

- Detection riêng theo công cụ.
- Detection của union (ít nhất một tool tìm thấy).
- Cases chỉ tool A tìm được, chỉ tool B tìm được.
- Duplicate overhead khi cùng root cause tạo nhiều alerts.
- Chi phí triage của những alerts trùng.

Union recall thường không thấp hơn recall từng tool **trên cùng các cases hợp lệ**, nhưng union precision và chi phí triage có thể thay đổi; phải đo thay vì giả định.

### 9.5. Quy trình đối chiếu thủ công một case

```text
Golden case SQL-JAVA-014:
  ground truth: POSITIVE
  source commit: C1
  expected sink: JDBC executeQuery

Semgrep candidate:
  file A:line 62, rule SQL-CONCAT
  code-flow evidence matches source→sink
  adjudicated match: YES → TP

CodeQL candidates:
  path 1 and path 2 reach same SQL concat
  adjudicated match: YES → one TP case, two raw alerts

ZAP:
  endpoint not reachable due auth setup failure
  verdict: NOT_EVALUATED, not FN
```

Cách ghi này tránh cả đếm đôi lẫn kết luận sai do một lớp công cụ chưa đủ điều kiện kiểm tra.

## 10. Đánh giá Semgrep theo bộ mẫu source

### 10.1. Cấu trúc corpus cho một family rule

Giả sử cần đánh giá rule SQL injection trong Java/Spring. Tập mẫu có thể gồm:

| Case | Ground truth | Đặc điểm |
| --- | --- | --- |
| SQL-01 | POSITIVE | Nối trực tiếp request parameter vào statement text |
| SQL-02 | POSITIVE | Nối input qua helper method |
| SQL-03 | POSITIVE | Wrapper giữ SQL text động |
| SQL-04 | NEGATIVE | SQL template constant và JDBC bound values |
| SQL-05 | NEGATIVE | Identifier nằm trong allowlist đóng |
| SQL-06 | NEGATIVE | Dữ liệu chỉ dùng làm bind value sau transform |
| SQL-07 | UNRESOLVED | Framework wrapper chưa đủ source/dependency context |

Chỉ SQL-01 đến SQL-06 vào confusion matrix khi scan thật sự xử lý đủ file/rules; SQL-07 cần review. Tập nhỏ này dùng cho **regression logic**, không đủ kết luận performance trong production.

### 10.2. Mẫu source minh họa dương và âm

Trong repository fixture **chỉ dành cho học tập**:

```java
// Positive fixture: giá trị không tin cậy thành một phần SQL text.
String unsafeSql = "SELECT id FROM catalog WHERE name = '"
        + requestName + "'";
statement.executeQuery(unsafeSql);

// Negative fixture: SQL text cố định, input được JDBC bind.
String safeSql = "SELECT id FROM catalog WHERE name = ?";
preparedStatement = connection.prepareStatement(safeSql);
preparedStatement.setString(1, requestName);
preparedStatement.executeQuery();
```

Oracle: ở fixture dương, input đi vào cú pháp câu lệnh SQL; ở fixture âm, input được truyền như một giá trị bind ở vị trí `?`. Một rule báo cả hai có thể đạt recall cho mẫu dương nhưng có FP ở mẫu âm. Cần kiểm tra đúng **API semantics** và không vận hành code dương ngoài lab.

### 10.3. Chạy trên source/ruleset cố định

Ví dụ CLI mang tính định hướng (các đường dẫn phải thực sự tồn tại):

```bash
semgrep scan \
  --config ./benchmark/semgrep-rules \
  --json \
  --output semgrep-run.json \
  ./benchmark/java
```

Cú pháp option/engine/behavior có thể thay theo phiên bản. Bước bắt buộc không phải chạy cho có một JSON, mà là lưu:

- Semgrep engine/version và rulepack digest.
- Source commit/corpus version, file list được phân tích.
- Parser errors, skipped files, exclude config.
- Raw output và process exit status.
- Suppressed findings và exception metadata nếu dùng.
- Mapping `alert → golden case` cùng lý do.

Nếu rule không load hoặc toàn thư mục bị bỏ qua, ghi **SCAN_INVALID**, không tạo TN cho toàn bộ negatives.

### 10.4. Suppressions làm sai số đo ra sao?

Một inline `nosemgrep` có thể khiến finding bị ẩn trong normal scan. Khi đánh giá **rule detector quality**, nên có một lane kiểm thử được kiểm soát để biết **raw detections trước các suppression được phép và sau suppression**, theo khả năng tool/version. Nếu chỉ xem kết quả sau suppression, có thể tưởng rule không còn FP hoặc có thêm FN mà thực tế là một quyết định lọc alert.

Tách hai KPI:

- **Detector performance:** rule nhận diện các patterns nào trong corpus?
- **Production workflow performance:** sau exceptions/triage, bao nhiêu alerts actionable và bao nhiêu rủi ro còn lại?

Không bỏ suppression governance hoặc chạy raw test vào production. Corpus lab có thể dùng source fixture không chứa inline exceptions để cô lập behavior của rule.

### 10.5. Regression khi sửa rule

Mỗi thay đổi rule nên có:

1. Ít nhất một mẫu dương từng bị bỏ sót.
2. Một hoặc nhiều hard negatives từng báo sai.
3. Corpus regression hiện có.
4. Source/engine/rulepack version giống nhau giữa hai lần chạy.
5. Bảng case-level TP/FP/FN/TN trước và sau.
6. Danh sách new regressions và reviewer decision.

Một rule “đã sửa false positive” nhưng khiến 3 positives high-impact biến thành FN không được tự PASS chỉ vì tổng alerts giảm.

## 11. Đánh giá CodeQL và taint/data-flow findings

### 11.1. CodeQL cần kiểm tra extraction trước khi đo recall

CodeQL có thể phân tích data flow qua nhiều hàm và dependencies theo khả năng query/model. Với ngôn ngữ compiled như Java, **database extraction/build integration** quyết định những source roots và modules nào vào analysis. Một report SARIF rỗng không tự là zero findings nếu database chỉ extract 40% module trong benchmark.

Preflight cần ghi:

- CodeQL CLI/query pack version/digest phù hợp.
- Database source revision và language.
- Extraction logs, build commands/mode, missing modules.
- Query execution success và report integrity.
- Expected source roots và actual analyzed files.
- Time/memory limits và lỗi truy vấn/partial results.

Nếu extraction thiếu, đánh dấu **EXTRACTION_INCOMPLETE** và không tính các cases bị bỏ qua là TN/FN của detector.

### 11.2. Từ taint path tới case-level match

Một CodeQL query có thể phát 5 paths từ input tới một SQL sink. Khi đánh giá **root-cause-level**:

```text
Case SQL-02:
  input source: search keyword
  sink: JDBC statement.executeQuery
  root cause: SQL text concatenation
  CodeQL paths: 5
  Valid matched positives: 1 case
  Duplicate/path observations: 5
```

Nếu mục tiêu nghiên cứu là **path recall**, có thể định nghĩa units là các paths đã xác minh; nhưng phải công bố khác biệt, không trộn path-level với root-cause-level F1.

### 11.3. Query change và modeling improvements

Khi thêm model cho Spring wrapper, có thể:

- tăng TP trên multi-hop taint paths;
- sinh FP mới khi wrapper bị model quá rộng;
- làm tăng số paths cho cùng root cause;
- tăng runtime/memory;
- đổi query IDs/messages hoặc confidence.

Chạy trên cùng validated corpus, xem per-case deltas và performance cost. Không lấy “+30 findings” làm bằng chứng query mới tốt hơn.

### 11.4. False positive ở barrier

Ví dụ CodeQL query cho thấy một path từ request string tới JDBC call. Reviewer cần phân biệt:

```text
Source → SQL statement string concatenation → execution: likely positive
Source → SQL bind value (constant statement template): negative for SQLI hypothesis
Source → validated identifier allowlist → SQL identifier: needs allowlist semantics
Source → wrapper/ORM abstraction: inspect actual implementation/version
```

Gắn nhãn âm không thể dựa vào **tên hàm nghe có vẻ “sanitize”**; phải biết nó có bảo đảm đúng ngữ cảnh sink hay không.

### 11.5. Khi nào kết hợp Semgrep và CodeQL?

Một rule đơn giản của Semgrep có thể phát hiện pattern nhanh với chi phí thấp, còn CodeQL có thể truy theo data flow sâu hơn trong những trường hợp query/model hỗ trợ. So sánh bằng:

- overlap TP, unique TP;
- unique FP và duplicates;
- FN theo family, không chỉ tổng;
- thời gian chạy/resource usage;
- false-positive triage cost;
- những code contexts một công cụ chưa mô hình được.

Không gọi tool này “mạnh hơn” tool kia bằng một số duy nhất trên một corpus nhỏ. **Chọn theo weakness, stack, model, thời gian phản hồi và rủi ro bỏ sót**.

## 12. Đánh giá ZAP trên bộ mẫu DAST có điều kiện

### 12.1. Runtime benchmark phải kiểm chứng môi trường

Một bộ mẫu HTTP DAST không chỉ là danh sách URLs. Mỗi case cần:

```text
Case ID
Target environment + immutable build/image digest
Scheme/host/port + HTTP method + normalized route + API version
Input field/body schema and expected valid baseline
Test principal/role/tenant and session state
Synthetic fixture ID + workflow state
Security hypothesis and safe oracle
Approved scan type, allowed methods and stop conditions
Expected detector observation/matching policy
```

Ví dụ hai requests tới cùng `GET /api/orders/{id}` nhưng dùng Alice và Bob là **hai điều kiện test khác nhau**. Nếu ZAP không đăng nhập, các protected cases **không thể đánh giá hợp lệ**.

### 12.2. Preflight DAST để bảo vệ mẫu số

Trước mỗi run hoặc nhóm cases:

1. Verify target image digest, rollout/gateway và environment ID.
2. Health/readiness và downstream availability PASS.
3. Fixture đã seed và đọc được qua app.
4. Auth canary trả đúng subject, role, tenant và response schema.
5. Valid request baseline tới route đi qua đúng business path.
6. Scope cho phép host/method/action cụ thể.
7. ZAP scanner/profile/rules/add-ons/report destination hợp lệ.
8. Có rate/concurrency/time budget, postflight/cleanup và quyền kiểm thử.

Một response 302→200 HTML login không phải positive baseline. Một 404 do thiếu fixture không phải TN về injection hoặc authorization.

### 12.3. Reachability là một biến đo riêng

```mermaid
flowchart TD
    A["DAST test case đã được định nghĩa"] --> B{"Đúng target, quyền và fixture?"}
    B -->|"Không"| C["INVALID_PRECONDITION"]
    B -->|"Có"| D{"Request tới intended code path/sink?"}
    D -->|"Không/chưa rõ"| E["REACHABILITY_INCOMPLETE"]
    D -->|"Có"| F{"Oracle / scanner check đã chạy hợp lệ?"}
    F -->|"Không"| G["ANALYSIS_INCOMPLETE"]
    F -->|"Có"| H{"Ground-truth positive hay negative?"}
    H -->|"Positive"| I["TP nếu detect; FN nếu không"]
    H -->|"Negative"| J["FP nếu detect; TN nếu không"]
```

Số request không chứng minh reachability: WAF, rate limit, CSRF, workflow state, schema validation và authentication có thể chặn request **trước sink**. Có thể dùng application traces/test canaries hoặc safe instrumentation được phép để xác nhận, tránh dựa chỉ vào status.

### 12.4. Passive vs active checks phải tách riêng

ZAP **passive scanning** kiểm tra những HTTP messages đã quan sát; nó không tự gửi payload nhằm chạm mọi endpoint. ZAP **active scanning** phát sinh requests để kiểm tra một số hypotheses, có nguy cơ gây tải/state changes. Vì vậy:

- Passive benchmark đo những checks trên traffic đầu vào cụ thể.
- Active benchmark cần scope/approval, fixtures, stop policy và active profile cố định.
- Một case injection không được active-test khi quyền chỉ cho passive.
- Nếu chưa chạy active check, ghi **NOT_TESTED**, không tính FN cho detector active.
- Nếu active scan trả 0 alerts nhưng auth canary fail, ghi **INVALID**.

Không lấy một endpoint trong Sites tree làm chứng cứ rằng mọi parameter và injection sinks của endpoint đã được thử.

### 12.5. Positive/negative controls cho authorization

Giả sử fixture ORDER-A thuộc Alice/A, ORDER-B thuộc Bob/B:

| Test | Expected business/security oracle | Ý nghĩa |
| --- | --- | --- |
| Alice đọc ORDER-A | 200 JSON đúng owner/tenant | Positive setup control |
| Bob đọc ORDER-B | 200 JSON đúng owner/tenant | Bob auth/setup control |
| Bob đọc ORDER-A | Không lộ dữ liệu tenant A | Negative authorization control |
| Bob với session hết hạn đọc ORDER-A | 401/redirect theo contract | Auth state test, **không thay** BOLA control |
| Alice đọc ORDER-UNKNOWN | 404 theo contract | Missing fixture control, không thay BOLA control |

Nếu một endpoint chủ động trả 404 để che existence, 404 có thể là kết quả đúng cho Bob, nhưng **phải biết ORDER-A tồn tại và Alice truy cập được** mới đánh giá quyền.

### 12.6. Báo cáo cả validity và detector metrics

Một DAST run có 50 planned cases nhưng chỉ 30 cases đạt preconditions; trong 30 case có 10 positives và 20 negatives. Có thể tính TP/FP/FN/TN **trên 30 valid cases** khi checks đều đã thực hiện, nhưng report phải ghi:

```text
Planned cases: 50
Valid and evaluated: 30
Invalid/missing preconditions: 20
Valid-case coverage: 60%
Detector metrics: computed only on 30 valid cases
Unmeasured risk: 20 cases (list reason codes)
```

Nếu chỉ hiển thị “precision=90%, recall=90%” mà giấu 20 missing cases, dashboard có thể khuyến khích giảm coverage để cải thiện số đẹp. **Không cho coverage gap làm đẹp detector score.**

## 13. Thiết kế một thí nghiệm so sánh trước–sau

### 13.1. Chốt câu hỏi nghiên cứu trước khi chạy

Một đề xuất cải thiện rule có thể nêu:

> “Thay đổi model JDBC wrapper của CodeQL có cải thiện recall cho những trường hợp SQL text concatenation liên hàm mà không làm tăng FP đáng kể trên hard negatives hay không?”

Câu hỏi này xác định **weakness, stack, đơn vị case, điều kiện so sánh và trade-off**. Nó tốt hơn “làm thế nào để giảm alerts trong tuần này?” vì mục tiêu gắn với chất lượng phát hiện.

### 13.2. Đăng ký kế hoạch đánh giá

Trước khi thấy kết quả mới, ghi:

```yaml
experiment_id: "EVAL-JDBC-WRAPPER-01"
question: "Does wrapper modeling improve SQLI case recall?"
evaluation_unit: "root-cause-callsite"
corpus_version: "golden-java-sqli-v4"
golden_labels_ref: "<restricted-validated-label-store>"
tool_a: "old-querypack-or-rule-version"
tool_b: "candidate-querypack-or-rule-version"
source_revision: "<pinned-corpus-revision>"
primary_metrics: ["recall", "precision"]
secondary_metrics: ["fpr", "runtime", "duplicate_alerts", "triage_time"]
required_slices: ["direct-call", "wrapper", "multi-hop", "hard-negative"]
critical_regression_policy: "No new FN on designated critical cases"
matching_policy_ref: "match-policy-v2"
invalid_run_policy: "Report INCOMPLETE, do not impute TN"
approver: "<authorized-reviewer>"
```

Đây là **schema minh họa**. Các giá trị trong dấu ngoặc phải là references thật khi dùng. Chốt plan trước giúp giảm việc chọn metric/denominator sau khi đã thấy tool nào thắng.

### 13.3. Quy trình chạy đúng đối chứng

1. Freeze corpus snapshot và label decisions.
2. Freeze source commit, test environment hoặc build digest.
3. Pin engine/tool version, old/new rulepack; chỉ thay biến đang nghiên cứu khi có thể.
4. Chạy validation corpus cho cả A và B với log đầy đủ.
5. Kiểm tra **run validity**, source coverage và cases missing.
6. Áp dụng cùng case-matching policy và duplicate handling.
7. Tính per-case TP/FP/FN/TN, các metrics và slice analysis.
8. Liệt kê **case regressions** B sai khi A đúng.
9. Đo runtime/resource/triage workload.
10. Reviewer đánh giá false positives/negatives mới trước khi đổi quality gate.
11. Lưu raw reports và experiment manifest.
12. Rollout có kiểm soát, theo dõi drift trong repo thật.

Thay đổi source code, corpus, ruleset và build cùng lúc khiến khó quy chênh lệch về một nguyên nhân. Nếu thay đổi đồng thời là bắt buộc, ghi rõ **confounding variables**, tránh khẳng định nhân quả quá mức.

### 13.4. Per-case diff quan trọng hơn số tổng

Một bảng chênh lệch minh họa:

| Case | Ground truth | Rule A | Rule B | Hành động |
| --- | --- | --- | --- | --- |
| SQL-01 | Positive | TP | TP | Giữ |
| SQL-02 | Positive | FN | TP | Cải thiện được xác minh |
| SQL-03 | Positive, critical | TP | FN | **BLOCK regression** |
| SQL-04 | Negative | FP | TN | Cải thiện FP |
| SQL-05 | Negative | TN | FP | Điều tra rule change |
| SQL-06 | Negative | TN | TN | Không đổi |

Rule B có thể đạt F1 chung tốt hơn nhưng vẫn phải bị giữ lại nếu SQL-03 là canary critical theo policy. Một số trung bình không thể thay thế **no-regression constraint** đã duyệt.

### 13.5. Kiểm tra baseline đổi vì tool hay vì input?

Nếu cùng ngày một rule báo thêm alerts, hỏi:

- Source/corpus có thêm modules hoặc generated code?
- Engine parser đã đổi và nay đọc thêm files?
- Rulepack/query pack có đổi?
- Ignore/suppressions có được thêm/xóa?
- Build/extraction CodeQL khác?
- DAST role/tenant, fixtures và authentication có đổi?
- Target deployment có đúng image digest?
- Response bodies/WAF/rate limit có thay?

Một thay đổi *coverage* có thể khiến recall đo được tăng, nhưng không nhất thiết detector algorithm/rule logic cải thiện. Ghi kết quả theo **đúng lớp nguyên nhân** để chọn hành động thích hợp.

## 14. Tích hợp validated benchmark vào CI/CD

### 14.1. Hai lane phục vụ hai mục đích

- **Fast regression lane:** chạy corpus nhỏ, ổn định sau thay đổi rules/queries/config hoặc trên pull request. Mục tiêu phát hiện regression sớm, ít tốn tài nguyên.
- **Broader evaluation lane:** chạy corpus đa dạng, hard negatives, authenticated DAST lab và performance checks theo lịch/sau phát hành. Mục tiêu đánh giá độ đại diện và drift.

Không nhất thiết chạy toàn bộ DAST active corpus ở mọi PR nếu chi phí/rủi ro cao. Nhưng **required high-impact regression cases** và gate validity phải theo chính sách phát hành, không tự skip khi job chậm.

### 14.2. Đồ thị phụ thuộc

```mermaid
flowchart TD
    A["Freeze corpus/labels + source revision"] --> B["Validate schemas + labels + duplicates"]
    B --> C["Run Semgrep + record coverage"]
    B --> D["Build/extract CodeQL + validate modules"]
    B --> E["Deploy isolated DAST fixture"]
    E --> F["Health + build + auth + fixture preflight"]
    F --> G{"DAST valid?"}
    G -->|"No"| H["INCOMPLETE; no active test"]
    G -->|"Yes"| I["Run approved ZAP test suite"]
    C --> J["Match predictions to golden cases"]
    D --> J
    I --> J
    H --> K["Aggregate diagnostics + cleanup"]
    J --> K
    K --> L["Compute metrics + per-case regressions"]
    L --> M["Trusted quality gate"]
    M --> N["PASS/WARN/BLOCK/INCOMPLETE"]
```

Đồ thị có thể điều chỉnh theo workflow. **Bắt buộc giữ source/build/ruleset/labels identity và DAST preconditions**; không để job metric chạy với raw report của commit khác vì chỉ chọn “latest file”.

### 14.3. Hợp đồng đầu ra từng bước

| Job | Output bắt buộc | Lỗi phải phân biệt |
| --- | --- | --- |
| Corpus validation | Case IDs, labels, evidence refs, schema version | DUPLICATE_ID, UNRESOLVED_LABEL |
| Semgrep | Raw JSON, run status, parsed files/rules | PARSE_ERROR, EXCLUDED_TARGET |
| CodeQL | Database/extraction status, SARIF, query summary | EXTRACTION_INCOMPLETE |
| ZAP preflight | Digest/health/auth/fixture/scope | WRONG_BUILD, AUTH_FAILURE |
| ZAP checks | Raw reports, matched routes, coverage, stop reason | TIMEOUT, PARTIAL, OUT_OF_SCOPE |
| Matcher | Mapping alert→case, unmatched/ambiguous alerts | MATCHER_ERROR |
| Metrics | TP/FP/FN/TN, denominators, per-slice scores | INVALID_DENOMINATOR |
| Policy gate | Decision, reasons, approvals, provenance | MISSING_EVIDENCE, UNTRUSTED_OUTPUT |

Một script lỗi parse raw scanner output không được tự thay bằng danh sách alert rỗng. Nó phải tạo **EVIDENCE_INCOMPLETE**; nếu findings cũ đã được lưu, giữ chúng để triage.

### 14.4. Pseudocode policy gate

```text
if source_identity_mismatch or corpus_version_mismatch:
    decision = INCOMPLETE

else if required_scanner_invalid or required_cases_not_evaluated:
    decision = INCOMPLETE

else if scope_violation_detected:
    decision = BLOCK

else if new_false_negative_on_critical_case:
    decision = BLOCK

else if precision_or_recall_below_approved_threshold:
    decision = BLOCK_OR_REVIEW

else if significant_noise_or_runtime_regression:
    decision = WARN_OR_REVIEW

else:
    decision = PASS_WITH_MEASURED_SCOPE

publish all reason codes, counts, and evidence references
```

Đây là **pseudocode nội bộ**. Trong implementation thật, đánh giá scope violation không được bị ẩn bởi nhánh INCOMPLETE trước đó; cần tổng hợp **mọi violations** với precedence đã định nghĩa, không cho PASS ghi đè BLOCK. Ngưỡng phải do owner đặt **trước** thí nghiệm, không chọn để đạt metric đẹp.

### 14.5. Ví dụ quality gates minh họa

| Điều kiện | Hành động khả dĩ | Lý do |
| --- | --- | --- |
| Corpus schema/labels thiếu | INCOMPLETE | Không có ground truth hợp lệ |
| Semgrep/CodeQL không phân tích module bắt buộc | INCOMPLETE | Không được tính TN |
| DAST auth/fixture fail | INCOMPLETE | Chưa tới intended target |
| New FN ở critical verified case | BLOCK | Regression về phát hiện rủi ro lớn |
| FP tăng trong hard-negative suite | REVIEW/WARN hoặc BLOCK theo policy | Tăng noise, cần triage |
| F1 tốt hơn nhưng coverage giảm | INCOMPLETE/BLOCK | Không thưởng việc bỏ mẫu |
| Rule làm chậm CI gấp nhiều lần | PERFORMANCE_REVIEW | Chất lượng vận hành giảm |
| Approved risk exception | Quyết định riêng có expiry | Không gọi lỗ hổng là FP |

Con số cụ thể cho thresholds phụ thuộc risk model và khả năng vận hành; bảng chỉ thể hiện **kiểu quyết định**. Không áp một ngưỡng chung cho mọi weakness và mức nghiêm trọng.

### 14.6. Run validity phải là cổng trước metric

Một bảng báo cáo tốt có hai lớp:

```text
VALIDITY:
  corpus validated: yes
  scanner executed: yes
  source/build identity: matched
  required cases evaluated: 100/100

QUALITY (on 100 eligible cases):
  TP=17, FP=5, FN=3, TN=75
  Precision=77.27%, Recall=85.00%, F1=80.95%

POLICY:
  critical regressions: 0
  decision: PASS in this benchmark scope
```

Nếu required cases chỉ evaluated 90/100, **VALIDITY không còn PASS**; có thể tính metric phụ trên 90 case để chẩn đoán nhưng không công bố nó như kết quả toàn corpus.

### 14.7. Thay đổi rule cần thử trên corpus trước rollout

Khi sửa Semgrep/CodeQL:

1. Code/rule lint/parse.
2. Unit fixtures trực tiếp.
3. Full validated corpus và holdout nếu policy yêu cầu.
4. Per-case diff + review những regression/FN mới.
5. Shadow rollout nếu có khả năng và quyền.
6. Policy gate của owner.
7. Theo dõi noise/coverage sau rollout, khả năng rollback.

Đổi rule vì giảm alerts mà không có regression corpus có thể vô tình **bịt mắt scanner**. Chất lượng ổn định cần được kiểm thử tương tự unit tests của application code.

## 15. Đo hiệu quả vận hành bên cạnh chất lượng detector

### 15.1. Precision tốt chưa chắc workflow hiệu quả

Một scanner có precision và recall tốt trên corpus nhưng mất quá nhiều thời gian chạy, tạo duplicates hoặc findings không có bằng chứng dễ hiểu có thể khiến developer khó hành động. Ngược lại, một rule rất nhanh nhưng bỏ sót lỗi nghiêm trọng không đủ để làm release gate.

Vì vậy cần tối thiểu ba nhóm KPI:

1. **Detection:** recall, precision, FPR, F1 và critical-case regressions.
2. **Operational:** latency/resource, triage effort, duplicate overhead, flaky rate.
3. **Risk response:** confirmed findings được fix/verified, time-to-remediation, outstanding accepted risks.

**Không cộng các nhóm này thành một điểm duy nhất** mà bỏ qua các ràng buộc hard gate.

### 15.2. Time to actionable finding

Ví dụ:

```text
Scan start: 09:00
Scanner finishes: 09:08
Raw report ingestion: 09:10
Reviewer recognizes true positive: 09:35
Developer receives actionable finding: 09:40
```

**Time to actionable finding = 40 phút** tính từ scan start trong ví dụ, không phải 8 phút scan runtime. Nếu rule thiếu source/sink trace hoặc có quá nhiều FP, thời gian từ output tới hành động có thể chiếm phần lớn.

Định nghĩa timestamp và đối tượng đo **trước khi làm dashboard**: median, p95, theo severity, repo và workflow. Không tính case chưa triage như đã có actionable finding.

### 15.3. Triage workload và duplicate overhead

Một báo cáo hữu ích:

| Chỉ số | Định nghĩa gợi ý | Cạm bẫy |
| --- | --- | --- |
| Raw alert count | Số alerts của run | Không đo accuracy |
| Unique root-cause groups | Số nhóm finding không trùng | Matching sai gây gộp nhầm |
| Reviewed alerts | Số được người có trách nhiệm đánh giá | Review selection bias |
| Median review time | Phút triage mỗi case đã xử lý | Chưa tính case quá khó/chưa đóng |
| Duplicate overhead | Raw alerts / unique root-cause groups, với denominator hợp lệ | Không tự là false-positive rate |
| Actionable TP per engineer-hour | TPs xác minh / effort triage | Bị ảnh hưởng bởi case mix |
| Unresolved backlog age | Tuổi các case chưa được adjudicate | Không tự tương đương risk exposure |
| Fix verification latency | Từ patch tới verified fix trên đúng build | Không nhầm với time-to-close ticket |

Nếu một tool chuyển từ 100 raw alerts xuống 30 nhờ dedup mà **TP/FN unchanged**, đó là cải thiện vận hành thực, nhưng **không phải cải thiện recall**. Hãy ghi đúng tên hiệu quả.

### 15.4. Tốc độ và chi phí scan

Ghi:

- wall-clock runtime, queue wait và CPU/memory;
- cost theo CI run hoặc corpus case;
- thời gian build/extraction của CodeQL;
- Semgrep parse/ruleset execution latency;
- ZAP authentication/fixture preflight và network/request volume;
- p95/p99 scan duration, timeout rate;
- kết quả khi chạy trên corpus/commit giống nhau.

Một scanner có recall tăng 2 điểm phần trăm nhưng runtime tăng 20 lần cần đánh giá **giá trị rủi ro phát hiện thêm so với chi phí**, không chỉ một điểm F1. Nhưng không nên bỏ detection critical chỉ vì một thử nghiệm nhỏ tốn tài nguyên.

### 15.5. Flaky evaluation làm metric không ổn định

Ví dụ DAST case có lúc PASS, lúc fail vì race seed hoặc session timeout. Nếu đánh giá nhiều runs mà bỏ runs fail khỏi báo cáo, recall có thể trông cao bất thường.

Đo thêm:

- fraction of runs **VALID**;
- fraction of cases đạt valid preconditions;
- outcome consistency trên runs giống nhau;
- auth/fixture/gateway flakiness;
- scanner process timeout/crash rate.

**Không lấy mean F1 của chỉ những runs xanh** làm độ tin cậy pipeline; giữ cả denominator runs được lên lịch và lý do bị invalid.

### 15.6. Ưu tiên findings theo rủi ro có thể đo riêng

Trong review queue thực, có thể đo:

- **precision@k:** trong k finding ưu tiên đầu, bao nhiêu là TP?
- **critical-case recall:** trong những critical positive cases có nhãn, tìm được bao nhiêu?
- **time-to-first confirmed high impact finding** trên run đã đo.
- **exposure window:** thời gian rủi ro xác nhận chưa được fix hoặc accepted theo quyền.

Các chỉ số ranking cần **định nghĩa trước thứ tự/k**, xử lý duplicates và disclosure về mẫu. Precision@10 không thay overall precision/recall và không được dùng để che 100 alerts không được review.

## 16. Thiết kế dashboard chất lượng có thể kiểm toán

### 16.1. Bố cục nên bắt đầu từ validity

Một dashboard tối thiểu:

```text
SECURITY TOOL QUALITY — evaluated corpus version v4

Run and provenance
  Source commit / artifact digest / scanner & ruleset versions
  Corpus snapshot, reviewer labels, matching policy
  Run status and valid-case coverage

Detection quality
  TP / FP / FN / TN (raw counts + denominator)
  Precision / recall / F1 / FPR
  Per weakness/framework/role/severity slices
  Critical new FNs and per-case regressions

Operations
  Raw alerts, unique groups, duplicates
  Median triage time and unresolved backlog
  Runtime, cost, crash/timeout rate

Decision
  PASS / WARN / BLOCK / INCOMPLETE
  Reasons, owner, approved exceptions, next review
```

Đừng đặt một ô lớn “Alerts down 62%” mà không có **recall, missing cases và ruleset coverage**. Nếu dữ liệu chưa được xác minh, hiển thị rõ **N/A, UNKNOWN, INCOMPLETE**.

### 16.2. Một scorecard so sánh minh họa

| Kết quả | Old rulepack | Candidate rulepack | Nhận xét |
| --- | ---: | ---: | --- |
| Corpus version | v4 | v4 | Cùng snapshot |
| Valid cases | 100/100 | 100/100 | Bắt buộc |
| TP | 14 | 17 | +3 phát hiện đúng |
| FN | 6 | 3 | Ít bỏ sót hơn |
| FP | 10 | 5 | Ít báo sai hơn |
| TN | 70 | 75 | Cải thiện negatives |
| Precision | 58,33% | 77,27% | Tăng trên corpus |
| Recall | 70,00% | 85,00% | Tăng trên corpus |
| F1 | 63,64% | 80,95% | Tăng trên corpus |
| Critical regression cases | 0 | 0 | Theo policy giả định |
| Quality gate | BASELINE | PASS_CANDIDATE | Còn tùy holdout/approval |

Không dùng bảng làm bằng chứng một rulepack thực tế đạt các con số đó: đây là **dữ liệu giả định để học cách trình bày và kiểm tra công thức**. Trong dashboard thật, cần đính raw refs và run manifest, không sao chép numbers từ một bài học.

### 16.3. Cách mô tả kết quả đúng

> “Trên 100 cases đã xác minh của corpus v4, cả hai runs đều hợp lệ và dùng cùng matching policy. Candidate tăng recall từ 70% lên 85%, giảm FP từ 10 xuống 5 và không tạo FN mới trong slice critical được chỉ định. Kết quả chỉ chứng minh cải thiện trong **phạm vi corpus này**, cần kiểm tra holdout và monitor production noise trước rollout rộng.”

Không viết:

> “Scanner mới tốt hơn 100% vì số alerts giảm 2.”

Câu thứ hai bỏ qua ground truth, context, denominator, uncertainty và risk.

### 16.4. Bảo vệ dữ liệu và tính tin cậy của scorecard

Golden corpus hoặc raw reports có thể chứa:

- source code chưa công khai, paths nội bộ, business logic;
- request headers/cookies/SSO tokens;
- synthetic fixtures có vẻ giống dữ liệu thật;
- findings/weakness locations nhạy cảm.

Giữ **raw evidence restricted**, report chia sẻ được redact và có link theo role. Ground-truth label updates cần reviewer/approval và audit history; không để developer tùy ý sửa nhãn POSITIVE thành NEGATIVE trong cùng PR để quality gate xanh.

### 16.5. Những câu hỏi dashboard phải trả lời

Trước khi team tin kết luận:

1. Các runs có cùng source/corpus/version/scope không?
2. Tất cả cases bắt buộc đã được phân tích/tiếp cận hợp lệ không?
3. Có bao nhiêu labels unresolved hoặc chưa có đủ evidence?
4. Có hard negatives và critical positive cases không?
5. Một alert có được ghép một-một hoặc dedup hợp lý không?
6. Recall/FPR thay đổi ở weakness hoặc framework nào?
7. Có FN mới nào ở critical case không?
8. Phần cải thiện là detector, coverage hay workflow?
9. Thời gian triage/chi phí thay đổi thế nào?
10. Ai review, phê duyệt và chịu trách nhiệm đo lại?

Nếu không thể trả lời, dashboard là **màn hình hoạt động**, chưa phải bằng chứng chất lượng.

## 17. Quản trị corpus và chống trôi nhãn

### 17.1. Corpus là sản phẩm kỹ thuật có phiên bản

Một corpus tốt cần owner, changelog và kiểm tra liên tục:

```text
corpus/
  manifest and schema version
  case records (positive, negative, unresolved)
  fixture/source refs and deployment snapshots
  oracle/test references
  reviewer decisions and audit history
  matching policy version
  deprecation/supersession references
```

Sơ đồ là mô hình khái niệm, **không yêu cầu tạo cấu trúc thư mục thật trong bài tập STEP 4 này**. Trong hệ thống thực, các refs có thể nằm ở repository private hoặc evidence store theo quyền.

### 17.2. Các trigger cần re-adjudication

| Thay đổi | Rủi ro | Hành động |
| --- | --- | --- |
| Java/Spring wrapper hoặc JDBC version đổi | Sanitizer/binding semantics có thể khác | Review source→sink và integration oracle |
| CodeQL query/model đổi | Paths/rules có thể đổi | Rerun corpus, inspect case diff |
| Semgrep engine/parser/rules đổi | Match semantics/coverage đổi | Golden regression + parse coverage |
| ZAP add-on/auth workflow đổi | Reachability/check type đổi | Lab preflight + target coverage |
| API contract/role/tenant đổi | BOLA oracle đổi | Update fixture và labels có version |
| Build/gateway/SSO đổi | DAST vào sai app/identity | Verify deployment/auth canaries |
| New incident/fix regression | Corpus thiếu một class thực | Thêm case mới và hard negative |
| Case không tái lập | Ground truth có thể stale | REQUIRES_READJUDICATION, không chấm điểm |

**Không tự gắn nhãn âm** cho một case không còn trigger sau refactor; có thể case đã được fix, bị remove khỏi scope hoặc test setup sai. Cần xác minh.

### 17.3. Reviewer conflict và label leakage

Nếu tác giả rule được quyền sửa labels, matching policy và quality gate cùng lúc, có thể vô tình tối ưu cho điểm đẹp thay vì phát hiện thật. Cơ chế tốt:

- code owner cung cấp fixture/contract;
- security reviewer độc lập xác minh hypothesis;
- corpus owner duyệt thay đổi nhãn;
- CI trusted evaluator tính metric từ labels đã được duyệt;
- holdout access được quản lý;
- mọi sửa nhãn đi qua PR/review/audit và tạo version mới.

Không cần thủ tục nặng cho mọi micro-fixture, nhưng **critical and disputed cases** cần evidence/review tương xứng rủi ro.

### 17.4. Drift production và feedback loop

Corpus dù tốt cũng không bao trùm mọi repo, framework version hoặc route mới. Cần thu thập feedback có kiểm soát:

1. Triage production-like alerts theo sampling công khai và có quyền.
2. Ghi false positives đã chứng minh với hard-negative fixture.
3. Điều tra lỗ hổng thật mà scanner bỏ sót, thêm positive regression fixture.
4. Giữ sanitized examples và không lưu credentials thật.
5. Cập nhật corpus version, labels và matching policy.
6. Chạy baseline cùng candidate để nhìn các regressions.

Không dùng những findings đang unresolved làm ground truth; cũng không tự cho rằng vulnerabilities được pentest tìm thấy nhưng tool không báo là FN nếu tool **không được thiết kế/được phép** kiểm tra loại đó. Định nghĩa detector scope trước.

### 17.5. Đừng để corpus toàn ca “đẹp”

Một corpus chỉ có ví dụ dễ như direct SQL string concat có thể tạo recall 100% dù scanner bỏ sót multi-hop wrapper, async flows, templating và business authorization thực tế. Mỗi chu kỳ review hỏi:

- Có gần đủ ngôn ngữ/framework sản phẩm đang vận hành?
- Có hard negatives và false-negative regressions?
- Có các code paths/roles quan trọng, không chỉ guest routes?
- Có cases khó nhưng nhãn vẫn chắc chắn không?
- Có quá nhiều duplicates của cùng một root cause?
- Có sampling bias do chỉ lấy findings mà scanner vốn phát hiện?
- Có coverage của phiên bản rules/query packs/scanner mới?

Mở rộng corpus nên đi theo **threat model, incidents và production telemetry được phép**, không chỉ theo chỗ dễ tăng số mẫu.

## 18. Tình huống xuyên suốt: nâng rule và kiểm tra chất lượng thật

### 18.1. Bối cảnh

Đội giả định quản lý một dịch vụ Java/Spring và dùng:

- **Semgrep**: các rule SQL injection, path traversal, hardcoded secrets theo scope.
- **CodeQL**: data-flow queries trên source, database được tạo từ build thích hợp.
- **ZAP**: kiểm tra runtime cho một tập API trên staging cô lập, có auth/fixtures.
- **Golden corpus v4**: 100 cases đã được adjudicate (20 positives, 80 negatives), kèm matching policy.

Mục tiêu thay đổi là cải thiện rule/model nhận diện wrapper SQL mà không làm tăng hard-negative FP. Cùng một commit và cùng corpus được giữ cố định cho hai lần chạy source analysis.

### 18.2. Baseline A và candidate B

| Trạng thái | A | B |
| --- | --- | --- |
| Corpus snapshot | v4 | v4 |
| Source revision | C-fixture | C-fixture |
| Extraction/file coverage | VALID | VALID |
| TP/FN | 14 / 6 | 17 / 3 |
| FP/TN | 10 / 70 | 5 / 75 |
| Critical case new FN | 0 | 0 |
| Precision | 58,33% | 77,27% |
| Recall | 70,00% | 85,00% |
| F1 | 63,64% | 80,95% |

Đội có thể nói **B tốt hơn A trên corpus v4** với các assumptions đã nêu. Không được suy “B bảo vệ 85% toàn bộ hệ thống” hoặc “B giảm 2 alerts nên cải thiện”, vì corpus chỉ đại diện cho các cases đã định nghĩa.

### 18.3. DAST cho một case runtime quan trọng

Một finding CodeQL về object-level authorization trong Spring Controller cần xác minh runtime. Đội tạo:

```text
Target build: image digest D-TEST
Environment: isolated staging, checked replica/gateway digest
User Alice: customer in tenant A
User Bob: customer in tenant B
Fixture ORDER-A belongs to Alice

P1: Alice GET ORDER-A → 200 JSON correct owner
P2: Bob auth canary → 200 JSON subject Bob, tenant B
N1: Bob GET ORDER-A → no tenant-A order data
```

Nếu P1/P2 hợp lệ và N1 lộ dữ liệu, case dương có thể được xác minh; nếu N1 bị từ chối đúng contract, case âm cho **authorization hypothesis cụ thể**. Nếu request N1 đi tới login vì token Bob hết hạn, **NOT_EVALUATED**, không phải TN. Trạng thái này được báo riêng với kết quả source analyzer.

### 18.4. Một lỗi bất ngờ làm méo dashboard

Trong đợt chạy candidate ZAP, login test account bị redirect sang trang SSO và cuối cùng trả 200 HTML. Tool không tạo alert; pipeline cũ tự đặt:

```text
ZAP errors = 0
ZAP alerts = 0
Overall risk = low
```

Dashboard mới phải ghi:

```text
ZAP execution = COMPLETED
Target identity = MATCHED
Authentication validity = FAILED
Protected route coverage = INCOMPLETE
Confusion-matrix contribution = NONE
Release gate = INCOMPLETE pending auth/setup fix
```

Một **run có ít cảnh báo nhưng thiếu điều kiện** không được đem so F1/recall với run hợp lệ. Sau khi sửa test identity, phải chạy lại và gắn kết quả mới với cùng build/fixture/version.

### 18.5. Xử lý hai findings trùng root cause

CodeQL báo ba paths tới cùng JDBC sink, Semgrep báo một pattern cùng root cause. Trên hệ thống tổng hợp:

```text
Raw alerts: 4
Distinct detector outputs: Semgrep 1, CodeQL 3
Unique logical root cause: 1
Golden cases detected by combined system: 1
```

Nếu mục tiêu là đánh giá từng tool, cả hai được ghi detected trên cùng case; nếu mục tiêu là đếm vulnerability cần xử lý, chỉ có **một root cause** trong ví dụ. Tách các tầng tránh thưởng cho công cụ vì tạo alerts trùng.

### 18.6. Kết luận review có căn cứ

Một quyết định triển khai rulepack B có thể là:

> “Chấp nhận rollout thử nghiệm rulepack B trên những repos Java/Spring đã duyệt: v4 corpus valid 100/100, recall/precision tăng, không có critical regression trong designated set; cần tiếp tục shadow monitoring và review noise trên workload thực. DAST authorization case chưa được đánh giá ở một run do auth failure, nên không dùng run ấy để khẳng định giảm rủi ro.”

Kết luận này phản ánh **cả cải thiện được đo và giới hạn còn tồn tại**. Đây là kỹ năng quan trọng khi trình bày cho security owner, engineering lead hoặc release manager.

## 19. Lab tính metric từ CSV có mẫu hợp lệ/không hợp lệ

### 19.1. Mục đích

Lab dùng một CSV chỉ có dữ liệu giả để luyện:

1. Không đếm INVALID/UNRESOLVED vào confusion matrix.
2. Tính TP/FP/FN/TN trên case-level labels.
3. Báo **coverage denominator** và metric denominator.
4. Tránh chia cho 0 và khai báo trường hợp metric không xác định.
5. So công cụ/phiên bản sau khi đã chuẩn hóa schema và matching policy.

Không cần chạy Semgrep, CodeQL hoặc ZAP thật cho bài tính số này; mục tiêu là hiểu cách đánh giá **đầu ra đã được đối chiếu với ground truth**.

### 19.2. File dữ liệu giả

Nội dung CSV dưới đây có tám cases, một case invalid và một case chưa có nhãn:

```csv
case_id,ground_truth,eligible,predicted
S01,POSITIVE,true,true
S02,POSITIVE,true,true
S03,POSITIVE,true,false
S04,NEGATIVE,true,true
S05,NEGATIVE,true,false
S06,NEGATIVE,true,false
S07,POSITIVE,false,false
S08,UNRESOLVED,true,true
```

Trong một workspace lab **do bạn quản lý**, có thể lưu CSV tên `cases.csv`. `eligible=false` nghĩa là run không đủ điều kiện tính metric cho case, **không có nghĩa case đó an toàn**; S08 phải qua adjudication trước khi tính.

### 19.3. Tính bằng tay trước

| Case | Label | Eligible | Prediction | Kết luận |
| --- | --- | --- | --- | --- |
| S01 | Positive | Yes | Alert | TP |
| S02 | Positive | Yes | Alert | TP |
| S03 | Positive | Yes | No alert | FN |
| S04 | Negative | Yes | Alert | FP |
| S05 | Negative | Yes | No alert | TN |
| S06 | Negative | Yes | No alert | TN |
| S07 | Positive | No | No alert | NOT_EVALUATED |
| S08 | Unresolved | Yes | Alert | UNRESOLVED |

Kết quả:

```text
Planned cases: 8
Eligible + adjudicated cases: 6
Excluded from confusion matrix: 2
TP=2, FP=1, FN=1, TN=2
Precision=2/3 ≈ 66.67%
Recall=2/3 ≈ 66.67%
Specificity=2/3 ≈ 66.67%
F1=4/(4+1+1) ≈ 66.67%
Labeled-and-valid coverage=6/8 = 75%
```

**Không diễn giải 75% ở đây thành “75% ứng dụng đã được bảo mật”**. Nó chỉ là tỷ lệ cases trong CSV đủ điều kiện và có nhãn để chấm.

### 19.4. Script Python stdlib để đối chiếu kết quả

Đoạn này là **mẫu code để học viên tự chạy trên lab**; không được thực thi như một bước của quá trình biên soạn bài. Nó nhận CSV từ đường dẫn do người dùng cung cấp và từ chối dữ liệu sai schema/ID lặp.

```python
#!/usr/bin/env python3
"""Evaluate already matched case-level scanner predictions."""
import csv
import sys

REQUIRED = {"case_id", "ground_truth", "eligible", "predicted"}


def ratio(numerator, denominator):
    return None if denominator == 0 else numerator / denominator


def percent(value):
    return "N/A" if value is None else f"{100 * value:.2f}%"


def parse_boolean(value, field, case_id):
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError(f"{case_id}: {field} must be true or false")


def evaluate(path):
    counts = {"TP": 0, "FP": 0, "FN": 0, "TN": 0}
    skipped = {"INELIGIBLE": 0, "UNRESOLVED": 0}
    seen = set()
    planned = 0

    with open(path, encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or set(reader.fieldnames) != REQUIRED:
            raise ValueError(f"CSV columns must be {sorted(REQUIRED)}")

        for row in reader:
            planned += 1
            case_id = row["case_id"].strip()
            if not case_id or case_id in seen:
                raise ValueError(f"Empty or duplicate case_id: {case_id!r}")
            seen.add(case_id)

            label = row["ground_truth"].strip()
            if label not in {"POSITIVE", "NEGATIVE", "UNRESOLVED"}:
                raise ValueError(f"{case_id}: invalid ground_truth")

            eligible = parse_boolean(row["eligible"].strip(), "eligible", case_id)
            predicted = parse_boolean(row["predicted"].strip(), "predicted", case_id)

            if not eligible:
                skipped["INELIGIBLE"] += 1
                continue
            if label == "UNRESOLVED":
                skipped["UNRESOLVED"] += 1
                continue

            if label == "POSITIVE":
                counts["TP" if predicted else "FN"] += 1
            else:
                counts["FP" if predicted else "TN"] += 1

    tp, fp, fn, tn = (counts[k] for k in ("TP", "FP", "FN", "TN"))
    valid = tp + fp + fn + tn
    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    specificity = ratio(tn, tn + fp)
    f1 = ratio(2 * tp, 2 * tp + fp + fn)

    print(f"Planned={planned}, valid_and_labeled={valid}, skipped={skipped}")
    print(f"TP={tp}, FP={fp}, FN={fn}, TN={tn}")
    print(f"Eligible labeled coverage={percent(ratio(valid, planned))}")
    print(f"Precision={percent(precision)}, Recall={percent(recall)}")
    print(f"Specificity={percent(specificity)}, F1={percent(f1)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python evaluate.py cases.csv")
    try:
        evaluate(sys.argv[1])
    except (OSError, ValueError) as error:
        sys.exit(f"EVALUATION_INVALID: {error}")
```

**Giới hạn script:** giả định mỗi hàng đã là **một case được ghép chính xác** với prediction, `eligible` đã được xác minh bên ngoài, không xử lý raw Semgrep/SARIF/ZAP reports, duplicates hay confidence intervals. Không đưa script vào CI production rồi tin `eligible=true` do một PR tự khai; cần trusted scan validator/matcher và ground-truth store có review.

### 19.5. Chạy thử trong lab nếu có Python

```bash
# Chạy trong workspace lab chứa hai file học viên đã tự tạo.
python evaluate.py cases.csv
```

Kết quả kỳ vọng là những con số ở phần 19.3. Nếu dữ liệu có ID trùng, boolean không hợp lệ hoặc thiếu cột, script phải dừng với `EVALUATION_INVALID`, **không in metrics giả**.

### 19.6. Thêm ba ca kiểm thử validator

1. Đổi S07 từ `eligible=false` sang `eligible=true` trong khi `predicted=false`: TP vẫn 2, FN tăng 2; đây là minh họa vì sao validity phải xác minh thật.
2. Đổi S08 từ UNRESOLVED sang NEGATIVE sau khi **đã có oracle/reviewer**: S08 trở thành FP, chứ không được tùy ý đổi nhãn để đạt điểm.
3. Xóa S01 và chạy lại: phải đổi planned/valid denominators; khi so với baseline cũ, đây là **corpus change**, không phải cải thiện detector.

### 19.7. Nâng lab sang bộ mẫu SAST/DAST thật

Trong một repo lab được cấp quyền:

- tạo các source fixtures **safe/unsafe pairs** cho Semgrep/CodeQL;
- thêm routes test-only với synthetic data, auth canaries và oracle rõ cho ZAP;
- dùng run manifest gắn commit/build/engine/ruleset/scan plan;
- xuất raw results vào restricted storage;
- dùng matcher được review để sinh **case-level predictions**;
- chạy evaluator trên các cases có nhãn và preconditions hợp lệ;
- đối chiếu FP/FN và những cases chưa được thử trước khi cho policy PASS.

**Không deploy fixture có lỗ hổng cố ý lên hệ thống dùng chung hoặc có Internet ingress ngoài quyền.** Mẫu có lỗi chỉ phục vụ test trong sandbox có thể reset.

## 20. Bài tập tình huống có đáp án

Mọi câu hỏi sử dụng dữ liệu giả và corpus được cấp quyền. Khi trả lời, nêu **ground truth, scan validity, prediction, metric hoặc quyết định** tương ứng; không được tự thay những case chưa được xác minh thành TP/FP/FN/TN.

### Bài 1 — Cảnh báo giảm sau khi tắt rule

Semgrep report giảm từ 500 alerts xuống 50. Diff cấu hình cho thấy nhóm đã disable rule SQL injection ở Java.

**Đáp án:** chưa có bằng chứng scanner tốt hơn; khả năng tạo **FN/coverage gap**. Chạy lại validated SQLI positive/negative corpus, xem recall/FPR và critical cases. Ghi rule exclusion change, reviewer/approval. Không dùng “alerts giảm 90%” làm quality KPI.

### Bài 2 — Có 12 true findings và 8 false findings

Trên corpus có nhãn, scanner tạo 20 case-level predictions, 12 TP và 8 FP. Tính precision.

**Đáp án:** precision = 12/(12+8) = **60%**. Chưa tính recall nếu chưa biết tổng số ground-truth positives/FN. Không suy rằng scanner bắt được 60% tất cả lỗ hổng.

### Bài 3 — Bỏ sót 4 trong 20 positives

Một detector tìm được 16/20 positive cases hợp lệ và có 4 FN. Recall?

**Đáp án:** 16/(16+4) = **80%**. Muốn tính precision cần FP. Nếu bốn cases thiếu vì run invalid, **không được coi là FN** trong detector-quality matrix; phải báo incomplete và rerun.

### Bài 4 — Chỉ có mẫu dương

Golden set có 25 positive cases, không có negatives. Scanner bắt được 23.

**Đáp án:** đo recall = 23/25 = 92%. Không có denominator cho FPR/specificity và không đủ dữ liệu precision đáng tin vì không kiểm tra các negative predictions trên tập âm. Cần bổ sung hard negatives.

### Bài 5 — Scanner không báo gì trên 1.000 negatives

Corpus chỉ có 1.000 negatives, detector tạo 0 alerts. Team tuyên bố recall 100%.

**Đáp án:** **không xác định recall** vì không có positive cases; FPR = 0/1.000 = 0% trên tập negatives đã đánh giá hợp lệ. Phải bổ sung positives để đo năng lực phát hiện.

### Bài 6 — Accuracy cao nhưng không tìm ra lỗi nào

Corpus có 990 negatives, 10 positives. Scanner luôn báo “safe”.

**Đáp án:** accuracy = 990/1000 = **99%**, recall = 0/10 = **0%**. Đây là lý do accuracy không được dùng một mình trong bài toán lỗ hổng hiếm.

### Bài 7 — Một lỗ hổng tạo 15 CodeQL paths

CodeQL tạo 15 alerts do 15 taint paths dẫn tới cùng root cause SQL concat đã xác minh.

**Đáp án:** nếu evaluation unit là **root cause**, tính **một TP** và 15 raw path observations (có duplicate overhead). Không tính 15 TPs. Nếu muốn path-level metrics, cần định nghĩa path-level ground truth và matching khác.

### Bài 8 — Alert ngoài bộ mẫu

Semgrep phát hiện một pattern mới trong file không thuộc corpus. Không có reviewer evidence.

**Đáp án:** **UNMATCHED/OUT_OF_CORPUS/NEEDS_REVIEW**, không tự ghi FP. Triage và, nếu được xác minh, có thể bổ sung case phiên bản mới; đừng thay đổi denominator giữa hai runs đang so.

### Bài 9 — CodeQL không extract module quan trọng

CodeQL SARIF rỗng, nhưng database chỉ extract 2/3 modules Java. Một positive fixture thuộc module bị thiếu.

**Đáp án:** **EXTRACTION_INCOMPLETE**, case **NOT_EVALUATED**, không phải FN/TN của detector. Sửa extraction/build integration, kiểm tra module coverage và chạy lại.

### Bài 10 — ZAP nhận login HTML

ZAP quét endpoint cần auth, tự theo redirect và nhận 200 HTML login. Report có 0 alerts.

**Đáp án:** **AUTH_COVERAGE_INCOMPLETE**. Xác minh redirect chain, Content-Type, subject/role/tenant và fixture. Không dùng status 200 hay 0 alerts để tính TN.

### Bài 11 — Bob nhận 403 nhưng Alice cũng bị 404

Mục tiêu là kiểm tra BOLA trên ORDER-A. Bob bị 403, nhưng positive control của Alice nhận 404 vì ORDER-A chưa seed.

**Đáp án:** **FIXTURE_INVALID**; 403 của Bob không đủ chứng minh authorization. Seed dữ liệu giả, xác minh Alice đọc đúng object và Bob đang đăng nhập đúng tenant rồi test lại.

### Bài 12 — Precision 100% nhưng recall 10%

Scanner C trên corpus hợp lệ chỉ báo hai cases, cả hai là TP, trong khi còn 18 positive cases không được phát hiện.

**Đáp án:** precision=2/(2+0)=**100%**, recall=2/(2+18)=**10%**. Ít false positives không bù việc bỏ sót 90% positives. Đánh giá theo risk appetite và critical FN gates.

### Bài 13 — Hai phiên bản dùng hai corpora khác nhau

Rulepack A được đo trên v3 có 100 cases, B trên v4 có 140 cases. B có số TP cao hơn.

**Đáp án:** không thể kết luận B tốt hơn từ TP tuyệt đối. Re-evaluate A và B **trên cùng corpus snapshot/labels/matching policy**, hoặc dùng paired subset với giới hạn rõ. Ghi corpus change và case composition.

### Bài 14 — Reviewer chưa đồng thuận

Một case wrapper có hai reviewers trái kết luận POSITIVE/NEGATIVE. Người viết rule muốn ép NEGATIVE để giảm FP.

**Đáp án:** giữ **UNRESOLVED**, không đưa vào confusion matrix. Cần thêm evidence về framework API/driver, adjudicator độc lập và label versioning. Không để tác giả rule tự quyết nhãn phục vụ gate.

### Bài 15 — F1 tăng nhưng critical FN mới

Rulepack B tăng F1 từ 70% lên 80%, nhưng bỏ sót một case command injection đã được designated critical.

**Đáp án:** xem **critical regression policy** đã chốt. Nếu policy cấm critical FN mới, **BLOCK/REVIEW** dù F1 chung tăng. Ghi case ID và nguyên nhân; không để aggregate score che rủi ro lớn.

### Bài 16 — Triage 10 alerts đầu, cả 10 đúng

Nhóm review 10 alerts có severity cao nhất trong số 1.000 raw alerts và ghi “precision=100%”.

**Đáp án:** chỉ có thể gọi **observed precision@10 trong nhóm ưu tiên được review**, chưa đại diện toàn bộ queue. Cần random/stratified sampling hoặc review đủ theo kế hoạch, đồng thời ghi 990 unresolved/unknown.

### Bài 17 — DAST run có 70/100 targets hợp lệ

Trong 100 planned test cases, 70 cases có auth/fixture/scope hợp lệ; 30 cases còn lại chưa tới intended business path. Detector recall trên 70 cases được tính 90%.

**Đáp án:** báo **valid-case coverage=70%** và **recall=90% chỉ trên 70 cases được đánh giá hợp lệ** (nếu có đủ positives). Không gọi recall 90% của cả 100 cases hoặc cho release PASS nếu 30 missing là required.

### Bài 18 — Source patch giảm alerts nhưng triage tốn lâu hơn

Một rule mới giảm duplicate alerts từ 100 xuống 20 nhưng mỗi finding thiếu code-flow trace, reviewer mất ba lần thời gian để xác nhận.

**Đáp án:** đo **raw alerts/unique groups**, TP/FP/FN, median/p95 triage time và time to actionable finding. Noise count tốt hơn nhưng giá trị vận hành có thể xấu đi. Không dùng alert count làm KPI duy nhất.

### Bài 19 — Holdout đã dùng để chỉnh rule 30 lần

Nhóm liên tục xem failures trên một holdout và chỉnh query cho tới khi đạt 100% trên đó.

**Đáp án:** có nguy cơ **overfitting/data leakage**. Holdout không còn hoàn toàn độc lập; cần case mới, kiểm soát feedback, review và đo trên unseen representative fixtures. Không tuyên bố 100% accuracy ngoài scope.

### Bài 20 — Thiết kế scorecard đánh giá một thay đổi thật

Chọn một rule/query/DAST case trong lab được phép, rồi điền:

```text
Experiment ID, hypothesis and owner:
Tool(s), engine/version, rule/query/scan-plan digest:
Corpus snapshot/version and sampling design:
Evaluation unit (case/root cause/path/operation):
Positive and negative ground-truth case references:
Reviewers, oracle and label-change history:
Source commit/build digest, deploy/fixture/auth preconditions:
Valid cases / planned cases / reasons for invalid:
Alert-to-case matching and duplicate policy:
TP, FP, FN, TN and explicit denominators:
Precision, recall, specificity/FPR, F1:
Per weakness/framework/role/critical slice:
Case regressions and previously missed positives:
Raw report references and restricted storage:
Runtime, memory, duplicate and triage workload:
Quality gate, reason codes, approvals:
Next review, monitoring and rollback criteria:
```

**Tiêu chí đạt:** một reviewer khác có thể tính lại metric từ **bộ mẫu đã xác minh và raw evidence**, biết những case nào chưa đánh giá hợp lệ và đưa ra cùng một kết luận về phạm vi, ưu/nhược điểm và quyết định rollout. Không được lấy số cảnh báo làm kết luận thay cho ground truth.

## 21. Checklist đánh giá theo bộ mẫu đã xác minh

### A. Câu hỏi và phạm vi phép đo

- [ ] Đã nêu rõ đang đo **detector quality**, workflow utility hay risk reduction?
- [ ] Đã định nghĩa case-level, root-cause-level, path-level hoặc operation-level?
- [ ] Đã xác định weakness/language/framework/role/tenant trong phạm vi?
- [ ] Có phân biệt source rules, taint analysis và HTTP DAST checks?
- [ ] Có ghi giới hạn của detector, không gán NOT_APPLICABLE thành FN?
- [ ] Có xác định metric chính và risk-driven thresholds **trước khi** xem kết quả?
- [ ] Có chốt trường hợp nào cần **no-new-critical-FN hard gate**?

### B. Golden corpus và ground truth

- [ ] Corpus có cả confirmed positives và confirmed negatives?
- [ ] Có hard negatives gần giống positives và regression cases từng bỏ sót?
- [ ] Có version/case ID ổn định, source/build/fixture refs?
- [ ] Nhãn được xác minh bằng source/sink hoặc runtime oracle độc lập với scanner?
- [ ] Reviewer/evidence/date/approval được ghi theo mức rủi ro?
- [ ] Bất đồng được giữ UNRESOLVED cho tới khi adjudicate?
- [ ] Có label history và cách retire/supersede case khi context đổi?
- [ ] Không có credentials/PII thật trong corpus chia sẻ rộng?
- [ ] Có development và holdout khi việc tuning có thể gây overfitting?
- [ ] Sampling scheme và mức độ đại diện đã được mô tả?

### C. Tính hợp lệ của scanner và môi trường

- [ ] Semgrep ruleset/engine và path inclusion/exclusion được ghi version?
- [ ] Parser/target files đã xử lý, không có module im lặng bị bỏ qua?
- [ ] CodeQL extraction/database chứa expected modules/source roots?
- [ ] Query packs/analysis status và SARIF/raw report hợp lệ?
- [ ] Source commits giữa các phiên bản so sánh có khớp?
- [ ] DAST đúng image digest/deployment/gateway và môi trường được phép?
- [ ] App readiness/health/DB/fixture state đạt preflight?
- [ ] Auth canary kiểm tra đúng subject/role/tenant?
- [ ] HTTP baseline đúng status, Content-Type, schema, response body?
- [ ] Không nhầm 302→200 HTML login với API success?
- [ ] ZAP passive/active profile đúng quyền, scope, rate/stop policy?
- [ ] Có ghi cases NOT_EVALUATED/INVALID riêng khỏi confusion matrix?

### D. Mapping và metrics

- [ ] Alert matching policy dựa vào hypothesis/root cause, không chỉ số dòng?
- [ ] Có kiểm tra duplicates và alerts không thuộc corpus?
- [ ] Không coi unmatched alert mặc định là FP?
- [ ] Không tính một root cause thành nhiều TP khi chọn case-level?
- [ ] Mỗi eligible labeled case được đưa vào đúng một ô TP/FP/FN/TN?
- [ ] Có xác minh TP+FN bằng tổng positives, FP+TN bằng tổng negatives?
- [ ] Báo TP/FP/FN/TN thô và số cases đã đánh giá hợp lệ?
- [ ] Precision, recall, specificity, FPR và F1 có denominator đúng?
- [ ] Zero denominator được ghi N/A thay vì tự đặt 100%?
- [ ] Có phân tích per weakness/framework/role/critical slice?
- [ ] Có công bố sample size, uncertainty và distribution shift?
- [ ] Không nói precision corpus chính là precision toàn production?
- [ ] Có phân biệt detector FN với pipeline coverage gap?

### E. So sánh trước–sau và kiểm soát regression

- [ ] Cùng corpus snapshot, labels, matching policy và case units?
- [ ] Cùng source/build/fixture/scan validity hoặc có giải thích confounders?
- [ ] Có per-case paired diff để biết cases nào cải thiện/regress?
- [ ] Có đánh dấu critical positive bị mất phát hiện?
- [ ] Có xem hard-negative FP changes, không chỉ tổng TP?
- [ ] Có so runtime, memory và duplicate overhead?
- [ ] Có kiểm tra suppressions/exclusions đã thay đổi?
- [ ] Có holdout/corpus mới để giảm overfitting?
- [ ] Có raw evidence để người khác tái tính metric?
- [ ] Không đổi threshold/mẫu số sau khi đã thấy điểm số?

### F. CI/CD quality gate

- [ ] Corpus schema/labels được validator đáng tin kiểm tra?
- [ ] Scan invalid không tạo report rỗng và không bị xem là TN?
- [ ] Required missing cases làm run INCOMPLETE theo policy?
- [ ] Job timeout/cancelled có reason rõ, findings partial vẫn được giữ?
- [ ] ZAP không active-test host/method ngoài permission?
- [ ] Lỗi runner, parse hoặc report ingestion được tách khỏi “0 alerts”?
- [ ] Final gate xử lý cả upstream FAILED/SKIPPED/CANCELLED?
- [ ] Critical FN và scope violations không bị một F1 tốt che đi?
- [ ] Approved exceptions có owner, approver, expiry và audit trail?
- [ ] Không để untrusted PR tự sửa labels/policy để bypass release?
- [ ] Raw reports được lưu restricted, summary được redact?
- [ ] Dashboard có run ID, source/corpus/scanner versions và evidence refs?

### G. Hiệu quả vận hành và duy trì

- [ ] Có đo time-to-actionable finding, triage workload và duplicates?
- [ ] Có đo planned-vs-valid coverage và flakiness qua nhiều runs?
- [ ] Có theo dõi p95 scan duration, timeout và CI resource cost?
- [ ] Có owner cho false-positive rule tuning và false-negative regressions?
- [ ] Corpus được cập nhật sau incidents, framework upgrades và scanner changes?
- [ ] Những nhãn stale/UNRESOLVED không bị tự hợp thức hóa?
- [ ] Có cơ chế rollback rule/querypack khi regress critical cases?
- [ ] Báo cáo kết luận ghi **đã kiểm thử gì, chưa kiểm thử gì và độ tin cậy tới đâu**?

## 22. Kết luận

**Đánh giá chất lượng theo bộ mẫu đã xác minh thay vì số cảnh báo** giúp đưa SAST/DAST từ hoạt động “bật công cụ và đếm alerts” thành một phép kiểm tra kỹ thuật có thể kiểm toán. Điều kiện tiên quyết là có **ground truth độc lập**: những cases dương và âm được xác minh bằng source/sink, framework semantics, business contract hoặc runtime oracle, đi kèm source/build, fixture, reviewer và bằng chứng.

Trên những cases đã được kiểm tra hợp lệ, hãy tính **TP, FP, FN, TN** rồi diễn giải precision, recall, specificity, FPR và F1 đúng mẫu số. Luôn báo **số case thực tế, trạng thái run, những trường hợp bị loại và độ đại diện của corpus**. Nếu CodeQL extract thiếu module, Semgrep bỏ qua source hoặc ZAP chỉ chạm login page, kết quả cần được ghi **INCOMPLETE/NOT_EVALUATED**; không thưởng một scanner vì không tạo alert trên những nơi nó chưa thật sự kiểm tra.

So sánh Semgrep rules, CodeQL queries và ZAP test plans phải dùng **cùng corpus, cùng matching policy, input/provenance rõ ràng và các điều kiện chạy tương đương**. Đọc per-case regressions, đặc biệt critical FNs, cùng với chi phí triage và tốc độ CI/CD. Một dashboard đẹp vì alerts giảm có thể là tiến bộ, cũng có thể là dấu hiệu mất khả năng phát hiện; chỉ **bộ mẫu đã xác minh và bằng chứng thực thi** mới cho phép phân biệt hai khả năng.

Cuối cùng, hãy quản lý validated corpus như một tài sản kỹ thuật: có nhãn được review, versioning, holdout, hard negatives, case regressions và cơ chế cập nhật khi stack thay đổi. Khi quality gate được thiết kế **fail-closed theo tính hợp lệ** và báo cáo trung thực về phạm vi chưa kiểm tra, đội DevSecOps sẽ có cơ sở để cải thiện detector, giảm cảnh báo sai, phát hiện những lỗ hổng từng bỏ sót và ra quyết định phát hành với mức tin cậy phù hợp.
