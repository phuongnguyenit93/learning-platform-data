# Lập báo cáo giới hạn, độ chính xác và bằng chứng của lần phân tích

Một báo cáo phân tích tĩnh không chỉ là danh sách cảnh báo. Nó là bản ghi về **điều gì đã được phân tích, bằng công cụ và cấu hình nào, kết quả nào được quan sát, bằng chứng nào hỗ trợ kết luận, và phần nào vẫn chưa biết**. Nếu báo cáo chỉ ghi “0 lỗi nghiêm trọng” mà không cho biết module nào đã được quét, classpath có đầy đủ không, rule nào bị tắt, hay có module nào timeout, người đọc có thể hiểu nhầm một lần chạy chưa hoàn tất là bằng chứng code an toàn.

Tương tự, số lượng findings giảm không tự chứng minh chất lượng code tăng. Có thể nhóm đã sửa lỗi thật; cũng có thể profile đổi, scope bị thu hẹp, parser bỏ qua source mới, suppression rộng hơn hoặc analyzer dừng giữa chừng. Muốn so sánh có ý nghĩa, báo cáo phải giữ **provenance, coverage, trạng thái hoàn tất, evidence và các giới hạn** bên cạnh kết quả.

Bài thực hành này thuộc chương **Thực hành tổng hợp** của module CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS. Ta sẽ lập báo cáo cho một lần phân tích Java, định nghĩa các chỉ số coverage/precision/recall đúng cách, ghi lại trace và bằng chứng cho findings, phân biệt false positives/false negatives với trường hợp chưa phân tích, rồi tạo một mẫu báo cáo có thể dùng trong build, IDE, CI hoặc review bảo mật.

> **Nguyên tắc:** Báo cáo đáng tin phải nói rõ cả kết quả và giới hạn của kết quả. “Không tìm thấy finding” chỉ có ý nghĩa khi scope, rule, dependency, diagnostics và scan completeness được xác nhận.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Lập report có định danh lần chạy, commit, analyzer/rule versions, cấu hình, môi trường và scope.
2. Phân biệt **findings**, **diagnostics**, **coverage gaps**, **waivers/suppressions** và **scan status**.
3. Tính và diễn giải coverage, precision, recall và F1 trên tập đánh giá có ground truth.
4. Giải thích vì sao không thể suy ra recall hoặc “không có false negatives” chỉ từ report của analyzer.
5. Ghi nhận evidence của finding gồm primary/related locations, source-to-sink trace, path conditions và assumptions.
6. Phân biệt confidence của analyzer, severity của rủi ro và mức chắc chắn của reviewer.
7. Báo cáo false positive, confirmed issue, accepted risk, unresolved và not analyzed bằng trạng thái riêng.
8. Nhận diện giới hạn do thiếu classpath, unsupported language/bytecode, generated code, reflection, native methods, timeout và modeling gaps.
9. So sánh hai lần chạy trên cùng scope/config hoặc giải thích các khác biệt khi không thể giữ chúng giống nhau.
10. Tạo báo cáo ngắn gọn cho quản lý và phần evidence đủ sâu cho developer/security reviewer.

## 2. Báo cáo phân tích tĩnh trả lời những câu hỏi nào?

Một báo cáo tốt trả lời ít nhất sáu câu hỏi:

| Câu hỏi | Thông tin cần có |
| --- | --- |
| **Đã phân tích cái gì?** | Repository, commit, modules, source sets, file/class/method scope |
| **Phân tích bằng cách nào?** | Tool/version, rule pack, config, JDK, compiler, classpath, exclusions |
| **Lần chạy có hoàn tất không?** | Status, diagnostics, timeouts, failed targets, skipped files |
| **Đã tìm thấy gì?** | Findings theo rule, severity, location, status và fingerprint |
| **Bằng chứng mạnh đến đâu?** | Trace, path, source/sink, model, assumptions, reviewer disposition |
| **Chưa thể kết luận điều gì?** | Coverage gaps, unsupported features, missing models, limitations |

### 2.1. Ba lớp thông tin

Có thể tổ chức report thành ba lớp:

1. **Run facts:** các dữ kiện tái hiện lần chạy.
2. **Analysis results:** findings, diagnostics, metrics và dispositions.
3. **Interpretation:** kết luận có căn cứ, giới hạn, quyết định và hành động tiếp theo.

Không trộn dữ kiện với nhận định. Ví dụ:

- Dữ kiện: “18 trong 20 module được phân tích thành công.”
- Nhận định: “Kết quả chưa đủ để kết luận toàn repository không còn lỗi.”
- Hành động: “Khắc phục hai module lỗi build rồi chạy lại.”

### 2.2. Đối tượng đọc khác nhau

| Đối tượng | Điều họ cần |
| --- | --- |
| Developer | Rule, location, trace, cách tái hiện và hướng sửa |
| Reviewer | Evidence, assumptions, regression risk và test results |
| Security engineer | Source/sink path, trust boundary, sanitizer/model, exploitability context |
| Tech lead | Coverage, xu hướng, owner, blockers và ưu tiên |
| Engineering manager | Mức hoàn tất, rủi ro còn lại, tiến độ và quyết định cần hỗ trợ |
| Auditor | Provenance, policy, suppression/waiver history và artifacts |

Một report có thể có executive summary ngắn và technical appendix chi tiết. Không nên bỏ evidence chỉ để dashboard trông gọn; hãy liên kết summary với finding records có thể truy xuất.

## 3. Định danh lần chạy và provenance

Hai report chỉ có thể so sánh trực tiếp khi ta biết chúng được tạo từ những đầu vào nào. Hãy ghi lại các dữ kiện sau.

### 3.1. Source identity

- Repository/project identifier;
- Branch/tag hoặc pull request;
- Commit SHA chính xác;
- Trạng thái working tree (clean/dirty);
- Submodule revisions;
- Generated source revision hoặc generator inputs khi liên quan;
- File list/scope manifest nếu scan không bao phủ toàn repository.

Commit SHA rất quan trọng. Nếu working tree có thay đổi chưa commit, cần ghi rõ patch/diff identity hoặc đánh dấu kết quả không thể tái hiện chỉ bằng SHA.

### 3.2. Toolchain identity

- Analyzer name và version;
- Rule pack/plugin version;
- Rule IDs và configuration/profile;
- JDK chạy analyzer;
- Compiler version và source release;
- Target bytecode level;
- Preview flags;
- Build tool/wrapper và plugin versions;
- Classpath/module path hoặc dependency lock state.

### 3.3. Run configuration

- Timestamp bắt đầu/kết thúc và timezone;
- Runner/OS/container image;
- Command/task đã chạy;
- Included/excluded paths;
- Enabled/disabled rules;
- Suppression/baseline version;
- Timeout, memory và parallelism limits;
- Cache state nếu ảnh hưởng kết quả;
- Environment variables quan trọng, đã loại bỏ secret.

### 3.4. Ví dụ run manifest

Đây là cấu trúc minh họa, không phải schema native của một analyzer cụ thể:

```yaml
analysisRun:
  runId: "static-analysis-2026-12-14-pr-482"
  project: "orders-service"
  repositoryRevision:
    commit: "8f2c1a7..."
    branch: "feature/order-search"
    workingTree: "clean"
  toolchain:
    analyzer: "ExampleAnalyzer"
    analyzerVersion: "4.2.1"
    rulePackVersion: "2026.12"
    jdkRuntime: "21"
    sourceRelease: "17"
    targetBytecode: "17"
    buildTool: "Gradle Wrapper 8.x"
  configuration:
    profile: "java-security-and-correctness"
    configDigest: "sha256:..."
    suppressionDigest: "sha256:..."
  scope:
    modulesExpected: 20
    modulesIncluded: 20
    generatedCodePolicy: "analysis-context"
  execution:
    startedAt: "2026-12-14T09:00:00+07:00"
    completedAt: "2026-12-14T09:04:32+07:00"
    status: "complete"
    timedOutTargets: 0
```

Giá trị trong ví dụ chỉ minh họa. Report thực tế nên lưu exact version/build identifier và digest được tạo từ cấu hình đã chuẩn hóa; không tự điền một version chung chung như “latest”.

### 3.5. Không ghi secrets vào report

Report có thể chứa source snippets, absolute paths, query fragments hoặc environment metadata. Trước khi lưu artifact:

- Redact credentials, tokens, connection strings và personal data;
- Hạn chế source snippets theo quyền truy cập;
- Chuẩn hóa absolute paths khi có thể;
- Không đưa secret vào command line/report metadata;
- Kiểm soát thời hạn lưu trữ và quyền truy cập artifacts.

Evidence cần đủ để review nhưng không được làm lộ dữ liệu nhạy cảm.

## 4. Phân biệt findings, diagnostics và coverage gaps

Đây là ba loại record khác nhau.

### 4.1. Finding

Finding là một kết quả phân tích theo rule, ví dụ:

- Possible null dereference;
- SQL injection;
- Resource leak;
- Unchecked return value;
- Unsafe deserialization;
- Insecure cryptographic configuration.

Finding thường có rule ID, severity/level, location, message, evidence và fingerprint.

### 4.2. Diagnostic

Diagnostic cho biết analyzer hoặc build gặp vấn đề khi thực hiện phân tích:

- Source file không parse được;
- Type không resolve được;
- Missing classpath/module dependency;
- Bytecode version không hỗ trợ;
- Rule/model configuration lỗi;
- Internal analyzer error;
- Timeout hoặc out-of-memory;
- File bị skip vì giới hạn.

Diagnostic không tự động là finding bảo mật. Nhưng diagnostics có thể làm giảm độ tin cậy của kết quả và phải được báo cáo.

### 4.3. Coverage gap

Coverage gap là phần code/rule/path dự kiến cần phân tích nhưng không được phân tích đầy đủ:

- Module không nằm trong scope;
- Generated source bị loại dù có ảnh hưởng dataflow;
- Dependency thiếu body/summary;
- Native/reflection/dynamic dispatch không được model;
- Unsupported syntax hoặc bytecode;
- Method bị timeout;
- Rule cần thiết bị disable.

Không được chuyển coverage gap thành “zero findings”.

### 4.4. Một trạng thái tổng hợp cho lần chạy

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Complete** | Toàn bộ required scope đã chạy theo policy, không có gap chưa được chấp nhận |
| **Complete with limitations** | Đã chạy xong nhưng có giới hạn đã ghi nhận |
| **Partial** | Một phần required scope chưa được phân tích |
| **Failed** | Lần chạy không tạo được kết quả đáng tin theo yêu cầu |
| **Cancelled** | Bị dừng trước khi hoàn tất |

Một dự án có thể định nghĩa policy riêng cho “complete with limitations”. Cần ghi rõ gap nào được chấp nhận, ai phê duyệt và phạm vi kết luận bị giới hạn ra sao.

## 5. Đo coverage: mẫu số quan trọng hơn phần trăm

“Coverage 95%” không có ý nghĩa nếu không nói rõ 95% của cái gì.

### 5.1. Các chiều coverage

| Chiều | Mẫu số có thể dùng | Cần lưu ý |
| --- | --- | --- |
| Module coverage | Required modules | Module không build được vẫn phải xuất hiện trong denominator |
| File coverage | Eligible source files | Phải nêu generated/test/vendor exclusions |
| Class coverage | Expected compiled classes | Classpath và compile failures ảnh hưởng denominator |
| Method coverage | Eligible methods/bytecode methods | Bridge/synthetic methods có policy riêng |
| Rule coverage | Required rules enabled and executed | Enabled không đồng nghĩa rule chạy thành công trên mọi target |
| Language coverage | Source/bytecode versions supported | Unsupported syntax phải hiện thành gap |
| Dataflow coverage | Relevant paths/summaries modeled | Thường khó đo đầy đủ; phải định nghĩa proxy |
| Changed-code coverage | Changed files/lines analyzed | Không thay thế full repository coverage |

### 5.2. Công thức coverage cơ bản

Ví dụ với module:

\[
\text{Module coverage}
=
\frac{\text{Required modules analyzed successfully}}
{\text{Total required modules}}
\times 100\%.
\]

Nếu 18/20 required modules phân tích thành công:

\[
\frac{18}{20}\times 100\%=90\%.
\]

Report cần liệt kê hai module còn lại và nguyên nhân. Không nên chỉ hiển thị 90% mà giấu tên module bị bỏ qua.

### 5.3. Tránh denominator thay đổi âm thầm

Nếu lần trước denominator là 20 modules, lần sau còn 18 vì hai module bị exclude, coverage có thể tăng dù code thực tế được phân tích ít hơn. Do đó:

- Giữ expected scope manifest;
- Ghi exclusions cùng lý do và approver;
- So sánh denominator trước/sau;
- Phân biệt “out of scope by policy” với “failed/skipped unexpectedly”.

### 5.4. Coverage không phải completeness proof

100% file coverage không chứng minh mọi path đã được xét. Một file có thể được parse nhưng:

- Method bị timeout;
- Call graph thiếu dependency body;
- Reflection target không xác định;
- Native method không có model;
- Rule không hỗ trợ pattern tương ứng.

Vì vậy report nên có coverage theo nhiều chiều và diagnostics, không gom thành một phần trăm duy nhất.

## 6. Precision, recall và F1 cho static analysis

Các chỉ số này có ích khi có tập đánh giá với ground truth đáng tin.

### 6.1. Confusion matrix

| | Thực sự có issue | Thực sự không có issue |
| --- | --- | --- |
| Analyzer báo | True Positive (TP) | False Positive (FP) |
| Analyzer không báo | False Negative (FN) | True Negative (TN) |

- **TP:** Finding được xác nhận là lỗi/rủi ro thuộc rule.
- **FP:** Finding không áp dụng theo semantics và assumptions đã xác định.
- **FN:** Issue đã biết trong tập ground truth nhưng analyzer không phát hiện.
- **TN:** Trường hợp được xác minh không có issue và analyzer không báo.

Trong thực tế, ground truth của static analysis không dễ xây dựng. Một method không có finding không tự động là TN; nó có thể là FN hoặc chưa được kiểm tra.

### 6.2. Precision

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

Precision trả lời: trong các findings đã báo và được adjudicate, tỷ lệ nào là issue thật?

Ví dụ: 80 findings được review, 60 TP và 20 FP:

\[
\text{Precision}=\frac{60}{60+20}=75\%.
\]

### 6.3. Recall

\[
\text{Recall}=\frac{TP}{TP+FN}.
\]

Recall trả lời: trong các issues thực sự tồn tại trong tập ground truth, analyzer tìm được bao nhiêu?

Ví dụ: corpus có 75 issues đã xác nhận, analyzer tìm 60 và bỏ sót 15:

\[
\text{Recall}=\frac{60}{60+15}=80\%.
\]

**Không thể tính recall chỉ bằng danh sách findings.** Cần biết cả FN, tức những issue thật mà analyzer không báo. Có thể xây ground truth từ benchmark, seeded defects, code review độc lập, bug history hoặc manual audit có phương pháp.

### 6.4. F1 score

\[
F1=2\times\frac{\text{Precision}\times\text{Recall}}
{\text{Precision}+\text{Recall}}.
\]

Với precision 75% và recall 80%:

\[
F1=2\times\frac{0.75\times0.80}{0.75+0.80}
\approx 77.4\%.
\]

F1 cân bằng precision và recall, nhưng có thể che khác biệt về severity. Với security rules, false negatives có thể có chi phí cao hơn false positives; report nên giữ cả hai chỉ số và phân tích theo rule/risk category.

### 6.5. Không lấy “findings reviewed” làm ground truth hoàn chỉnh

Nếu nhóm chỉ review những findings analyzer đã báo, ta có thể ước lượng precision trên tập được review. Nhưng không có thông tin về FN nên **không thể suy ra recall**. Cũng không nên coi các findings chưa review là TP hay FP.

### 6.6. Tỷ lệ FP không đồng nghĩa precision

Nếu FP rate được định nghĩa là:

\[
\text{FP share}=\frac{FP}{TP+FP},
\]

thì với cùng tập findings đã adjudicate:

\[
\text{Precision}=1-\text{FP share}.
\]

Nhưng một số tool/nhóm dùng “false positive rate” theo định nghĩa thống kê:

\[
\text{FPR}=\frac{FP}{FP+TN}.
\]

Hai mẫu số khác nhau. Report phải ghi rõ công thức thay vì chỉ ghi “FP rate = 10%”.

## 7. Thiết kế tập đánh giá và ground truth

### 7.1. Các nguồn ground truth

- Benchmark có nhãn và methodology công khai;
- Seeded defects được cố ý cài vào fixture;
- Historical bugs đã được xác minh nguyên nhân;
- Manual review độc lập theo tiêu chí thống nhất;
- Security test cases có exploit/path evidence;
- Synthetic programs có semantics đủ đơn giản để kiểm chứng.

Mỗi nguồn có giới hạn riêng. Seeded defects có thể không đại diện cho bug thực tế; benchmark cũ có thể không phản ánh framework/version hiện tại; manual review có thể không phát hiện mọi issue.

### 7.2. Chọn mẫu có phân tầng

Nếu chỉ chọn một số findings dễ review, precision đo được có thể lệch. Nên phân tầng theo:

- Rule/category;
- Severity;
- Confidence;
- Module/language/framework;
- Finding mới hay cũ;
- Source-only hay interprocedural;
- Generated/reflection/framework-heavy code.

Ghi rõ sampling method, sample size, thời gian review và reviewer qualifications.

### 7.3. Không trộn trạng thái chưa review vào FP

Một finding có thể có trạng thái:

| Disposition | Ý nghĩa |
| --- | --- |
| Confirmed issue | Đã xác minh TP |
| Confirmed false positive | Đã xác minh FP |
| Unresolved | Chưa đủ bằng chứng |
| Accepted risk | Issue thật nhưng được chấp nhận có thời hạn |
| Duplicate | Cùng nguyên nhân với finding khác; cần quy tắc đếm |
| Not applicable | Rule không áp dụng theo scope/contract đã chứng minh |

Precision calculation nên dùng các records đã adjudicate theo policy. Báo riêng unresolved và duplicate; không âm thầm loại chúng khỏi report mà không nêu.

### 7.4. Đánh giá recall

Để ước lượng recall:

1. Xây corpus issues đã biết bằng nguồn độc lập với analyzer đang đo;
2. Đảm bảo corpus bao phủ các rule/path/framework quan trọng;
3. Chạy analyzer trên đúng source/config;
4. Match findings với ground-truth issues theo nguyên nhân, không chỉ line number;
5. Review các issue không được match để xác nhận FN;
6. Ghi rõ giới hạn corpus và cách chọn mẫu.

Recall trên benchmark là recall **trên benchmark đó**, không tự động đại diện cho toàn bộ repository hoặc production.

## 8. Severity, confidence và evidence là ba chiều khác nhau

Không nên dùng một nhãn duy nhất để diễn tả tất cả mức độ của finding.

### 8.1. Severity

Severity mô tả mức độ nghiêm trọng nếu issue đúng và có thể xảy ra:

- Critical/Blocker;
- High;
- Medium;
- Low;
- Informational.

Tên mức tùy tool/policy. Severity nên phản ánh impact, exploitability context và hậu quả, không chỉ độ dễ phát hiện.

### 8.2. Confidence

Confidence mô tả mức độ analyzer tin rằng pattern/đường dữ liệu thỏa rule. Một tool có thể gắn High/Medium/Low confidence, nhưng **không được tự hiểu nhãn này là xác suất thống kê** nếu nhà cung cấp không định nghĩa và hiệu chuẩn như vậy.

### 8.3. Reviewer confidence

Reviewer có thể đánh giá evidence:

- Đã xác minh;
- Có khả năng đúng;
- Cần thêm context;
- Có khả năng false positive;
- Đã xác minh false positive.

Đây là disposition của con người và nên được lưu riêng với confidence ban đầu của analyzer.

### 8.4. Ví dụ ba chiều

| Finding | Severity | Analyzer confidence | Reviewer disposition |
| --- | --- | --- | --- |
| Input request nối vào SQL sink | High | High | Confirmed issue |
| Possible null dereference trong code framework | Medium | Medium | Unresolved, cần model |
| Hard-coded test token trong fixture | High theo rule | High | Confirmed false positive theo scope test |

Một finding High severity nhưng confidence thấp vẫn cần được triage; một finding Low severity nhưng confidence cao vẫn có thể đáng sửa theo policy.

## 9. Bằng chứng cho finding: từ location tới đường dữ liệu

Một finding tốt cần giúp reviewer trả lời:

1. Rule nào phát hiện?
2. Vị trí chính xác là đâu?
3. Dữ liệu/điều kiện nào dẫn đến issue?
4. Đường đi có khả thi theo assumptions hiện tại không?
5. Tool đã dùng model nào?
6. Những phần nào chưa được chứng minh?

### 9.1. Các thành phần evidence

| Thành phần | Mục đích |
| --- | --- |
| Rule ID và rule version | Xác định semantics đang áp dụng |
| Primary location | Vị trí chính của finding |
| Related locations | Các điểm liên quan như source, propagation, sink |
| Code snippet/context | Cho reviewer thấy biểu thức/statement liên quan |
| Path/trace | Chuỗi bước dẫn đến finding |
| Path conditions | Điều kiện cần đúng trên đường đi |
| Type/overload resolution | Xác nhận API/method thực sự được gọi |
| Model references | Source, sink, sanitizer, ownership, nullness contracts |
| Assumptions | Giả định analyzer dùng khi suy luận |
| Limitations | Missing body, unknown call, timeout, reflection gap |

### 9.2. Primary location không phải toàn bộ bằng chứng

Với SQL injection, primary location có thể là lời gọi `executeQuery(sql)`. Nhưng reviewer cần thấy:

- Nguồn không tin cậy, ví dụ request parameter;
- Phép nối chuỗi hoặc propagation;
- Sink SQL;
- Sanitizer/binder có hoặc không có;
- Điều kiện/path tới sink.

Với null dereference, primary location là dereference; related locations có thể gồm parameter entry, assignment null và nhánh không có guard.

### 9.3. Trace cần đủ ngắn để đọc, đủ dài để kiểm chứng

Không nhất thiết đưa toàn bộ call graph vào summary. Có thể hiển thị đường liên quan:

```text
HTTP request parameter
  -> Controller.search(String query)
  -> SearchService.buildSql(String query)
  -> String concatenation
  -> Statement.executeQuery(String)
```

Technical appendix có thể giữ full trace, call sites, source spans và model IDs. Nếu trace bị cắt, report phải ghi rõ `truncated=true` hoặc giới hạn tương đương.

### 9.4. Path conditions

Ví dụ:

```text
values != null
index < values.length
total < limit
current >= 0
current <= 100
```

Path conditions giúp reviewer kiểm tra tính khả thi. Nếu tool bỏ bớt điều kiện do abstraction hoặc path merging, ghi rõ mức precision và assumption.

### 9.5. Evidence không đồng nghĩa exploit proof

Một source-to-sink trace cho thấy dữ liệu có thể truyền tới sink theo model. Nó chưa tự chứng minh:

- Attacker kiểm soát được source trong deployment thực tế;
- Authentication/authorization không chặn request;
- Query/context có thể bị khai thác;
- Runtime configuration và database driver đúng như model;
- Điều kiện môi trường cần thiết đều xảy ra.

Report nên phân biệt **static evidence**, **exploitability assessment** và **runtime validation**. Không gọi finding là “đã khai thác được” nếu chưa có bằng chứng phù hợp.

## 10. Ví dụ thực hành: báo cáo SQL injection

Xét hai method sau.

### 10.1. Đường có nguy cơ

```java
final class UserSearch {
    void search(java.sql.Connection connection, String requestName)
            throws java.sql.SQLException {
        String sql =
                "SELECT id FROM users WHERE name = '" + requestName + "'";
        try (java.sql.Statement statement = connection.createStatement()) {
            statement.executeQuery(sql);
        }
    }
}
```

Giả sử cấu hình analyzer:

- `requestName` là untrusted source;
- String concatenation giữ taint;
- `Statement.executeQuery(String)` là SQL sink;
- Chưa có sanitizer/binding phù hợp.

### 10.2. Đường bind parameter

```java
final class SafeUserSearch {
    void search(java.sql.Connection connection, String requestName)
            throws java.sql.SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (java.sql.PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setString(1, requestName);
            statement.executeQuery();
        }
    }
}
```

Ở ví dụ thứ hai, requestName vẫn là dữ liệu không tin cậy. Với JDBC model chính xác, giá trị được bind như parameter và không tham gia tạo SQL syntax. Không được đánh dấu input là “trusted” chỉ vì đã bind; trạng thái taint và context của sink cần được phân biệt.

### 10.3. Finding record minh họa

```yaml
finding:
  id: "F-2026-0042"
  ruleId: "JAVA.SQL.UNTRUSTED_CONCAT"
  ruleVersion: "3"
  severity: "high"
  analyzerConfidence: "high"
  message: "Untrusted data reaches a SQL text execution sink."
  primaryLocation:
    file: "src/main/java/example/UserSearch.java"
    line: 8
    column: 13
  relatedLocations:
    - kind: "source"
      file: "src/main/java/example/UserSearch.java"
      line: 2
      message: "requestName is configured as an untrusted source."
    - kind: "propagation"
      file: "src/main/java/example/UserSearch.java"
      line: 5
      message: "The value is concatenated into SQL text."
    - kind: "sink"
      file: "src/main/java/example/UserSearch.java"
      line: 8
      message: "Statement.executeQuery(String) receives the SQL text."
  pathConditions:
    - "search method is invoked"
    - "requestName reaches the concatenation"
  assumptions:
    - "JDBC Statement sink model is enabled."
    - "No context-appropriate sanitizer is applied."
  limitations:
    - "Deployment authentication/authorization was not evaluated."
  disposition: "unreviewed"
```

Số dòng và rule ID ở đây là ví dụ. Một report thực tế phải dùng source locations, model IDs và rule version của lần chạy thật.

### 10.4. Evidence review

Reviewer cần xác minh:

1. requestName có thật sự được kiểm soát từ request hay được caller giới hạn trước?
2. Helper/caller có validation hoặc transformation nào không?
3. Sink là overload nhận SQL string hay prepared statement đã bind?
4. Có dynamic identifiers không? Nếu có, chúng được allowlist thế nào?
5. Có framework wrapper làm thay đổi semantics JDBC không?
6. Finding có duplicate với một finding ở call path khác không?

### 10.5. Disposition sau review

| Kết quả kiểm tra | Disposition |
| --- | --- |
| Request value nối vào SQL text và tới sink | Confirmed issue |
| Input đã được bind qua PreparedStatement theo đúng model | Có thể là FP nếu tool vẫn báo |
| Caller validation không rõ hoặc model thiếu | Unresolved |
| Lỗ hổng có thật nhưng chờ release fix | Accepted risk với waiver |
| Module không build nên method không được phân tích | Not analyzed, không phải FP |

## 11. Báo cáo giới hạn và assumptions

Static analysis luôn dựa trên mô hình của chương trình và môi trường. Report cần ghi rõ giới hạn có thể ảnh hưởng kết luận.

### 11.1. Giới hạn về source và language

- Source syntax chưa được parser hỗ trợ;
- Preview features không bật đúng release;
- Annotation processing/generated sources không được chạy;
- Macro/code generation ngoài build không được tái hiện;
- Kotlin/Groovy/Scala hoặc language khác không thuộc scope Java analyzer;
- Source map hoặc debug line information không có.

### 11.2. Giới hạn về types và dependencies

- Missing classpath/module path;
- Unresolved external symbols;
- Dependency chỉ có binary nhưng thiếu model/body cần thiết;
- Version dependency trong local/CI khác nhau;
- Framework annotations/contracts chưa được nhận diện.

### 11.3. Giới hạn về control/data flow

- Reflection và dynamic class loading;
- Native methods/JNI;
- Dynamic dispatch không resolve hết targets;
- Interprocedural depth hoặc call graph truncation;
- Path explosion và widening làm mất precision;
- Heap/alias analysis bị giới hạn;
- Concurrency, thread scheduling và asynchronous callbacks;
- External state, environment variables và configuration runtime.

### 11.4. Giới hạn thực thi

- Timeout;
- Out-of-memory;
- Cancelled tasks;
- Partial module build;
- Incremental cache chưa invalidated;
- Analyzer internal errors;
- Network/dependency resolution failures.

### 11.5. Giới hạn của rule/model

- Source/sink/sanitizer model thiếu hoặc quá rộng;
- Ownership/nullness contracts không đầy đủ;
- Rule chỉ nhận diện pattern cụ thể;
- Rule chưa hỗ trợ overload hoặc framework wrapper;
- Severity mapping không xét deployment context;
- Suppression/baseline có thể làm findings không xuất hiện trong summary.

### 11.6. Cách diễn đạt giới hạn

Nên viết:

```text
The analyzer did not resolve 12 external methods in module billing.
Findings whose paths cross those methods may be incomplete.
The report therefore does not claim full interprocedural coverage
for billing.
```

Tránh viết:

```text
No issues found in billing.
```

khi module thực tế chưa được phân tích đầy đủ.

## 12. False positives, false negatives và unknowns

### 12.1. False positive

Analyzer báo issue nhưng sau review, đường lỗi không áp dụng. Ví dụ:

- Contract framework đảm bảo receiver non-null nhưng analyzer không biết;
- Data được bind vào SQL parameter nhưng sink model quá rộng;
- Resource ownership thuộc caller nhưng rule giả định callee phải đóng;
- Code fixture cố ý không an toàn để kiểm tra scanner.

### 12.2. False negative

Issue thật có trong ground truth nhưng analyzer không báo. Nguyên nhân có thể:

- Source/sink không được cấu hình;
- Propagation qua helper/field/alias bị bỏ sót;
- Call graph thiếu target;
- Rule không hỗ trợ overload/framework;
- Path bị mất do abstraction;
- File/module không nằm trong scope;
- Suppression che finding;
- Analyzer timeout hoặc internal failure.

### 12.3. Unknown/unresolved không phải FP hay FN

Khi reviewer không đủ evidence, ghi `unresolved`. Khi analyzer không chạy hoặc thiếu coverage, ghi `not analyzed`/`incomplete`. Không ép mọi record vào hai nhóm TP/FP.

### 12.4. Bảng disposition thống nhất

| Trạng thái | Có issue thật? | Analyzer có báo? | Cách tính metric |
| --- | --- | --- | --- |
| Confirmed TP | Có | Có | TP |
| Confirmed FP | Không | Có | FP |
| Confirmed FN | Có | Không | FN |
| Confirmed TN | Không | Không | TN |
| Unresolved finding | Chưa biết | Có | Chưa adjudicate |
| Not analyzed | Chưa biết | Không có kết quả | Coverage gap |
| Accepted risk | Có | Thường có | Vẫn là TP; waiver là disposition quản trị |
| Suppressed issue | Có thể có | Không hiện trong report thường | Cần kiểm tra raw/suppression-aware data |

Accepted risk không biến issue thành FP. Suppression cũng không chứng minh issue đã biến mất.

## 13. So sánh hai lần chạy

Khi report được dùng để theo dõi tiến độ, phải so sánh trên nền tương đương.

### 13.1. Điều kiện so sánh

Ưu tiên giữ giống nhau:

- Repository revision hoặc xác định rõ code changes;
- Analyzer/rule pack versions;
- Rule configuration;
- Scope manifest;
- JDK/source release/bytecode target;
- Classpath/dependency resolution;
- Suppression/baseline policy;
- Timeout/resource budgets;
- Report normalization and fingerprinting rules.

Nếu một chiều thay đổi, ghi rõ và tách ảnh hưởng. Ví dụ, nâng analyzer version cần chạy differential trên cùng commit trước khi so tiến độ code fixes.

### 13.2. New, fixed, unchanged và changed

| Nhóm | Ý nghĩa |
| --- | --- |
| New | Finding mới xuất hiện so với baseline |
| Fixed | Finding cũ không còn sau khi cùng rule/scope chạy thành công |
| Unchanged | Finding còn tồn tại với cùng nguyên nhân |
| Changed | Location/message/severity/path thay đổi; cần matching/review |
| Suppressed | Finding bị suppression theo policy |
| Not comparable | Run config/scope khác đến mức không thể kết luận trực tiếp |

Không coi finding biến mất là fixed nếu rule bị disable, file bị exclude hoặc scan incomplete.

### 13.3. Fingerprint

Fingerprint giúp nhận diện cùng một finding qua các lần chạy. Không nên chỉ hash line number vì formatting hoặc thêm dòng có thể làm location dịch chuyển. Một fingerprint có thể dựa trên:

- Rule ID/version mapping;
- Normalized repository-relative path;
- Symbol/method identity;
- Operation/sink/source identity;
- Stable semantic anchors;
- Trace structure hoặc finding-specific data.

Thiết kế fingerprint phụ thuộc tool. Khi rule ID hoặc semantics đổi, cần migration mapping và review để tránh merge hai findings khác nhau hoặc coi finding cũ là mới.

### 13.4. Baseline không phải danh sách được miễn vĩnh viễn

Baseline có thể giúp chỉ chặn findings mới trong legacy codebase. Nhưng cần:

- Pin baseline revision;
- Lưu owner và lý do;
- Review entries hết hạn/unused;
- Không tự nhận findings đã baseline là false positives;
- Có kế hoạch giảm baseline theo risk;
- So sánh raw findings trước suppression/baseline khi cần audit.

## 14. Chuẩn hóa evidence và report format

### 14.1. Finding record tối thiểu

Một finding record nên có:

```text
runId
findingId / fingerprint
ruleId and ruleVersion
severity and analyzerConfidence
message
primaryLocation
relatedLocations
trace / codeFlow (when available)
pathConditions and assumptions
disposition and reviewer
limitations / suppressions
```

### 14.2. SARIF ở mức khái niệm

SARIF (Static Analysis Results Interchange Format) là định dạng trao đổi kết quả phân tích tĩnh. Các thành phần thường gặp:

- `runs`: một hoặc nhiều lần chạy;
- `tool.driver`: thông tin tool và rules;
- `results`: findings;
- `ruleId` và `level`: định danh rule và mức kết quả;
- `message`: thông điệp;
- `locations`: vị trí chính;
- `relatedLocations`: vị trí liên quan;
- `codeFlows`/`threadFlows`: đường dữ liệu/luồng liên quan nếu tool hỗ trợ;
- `fingerprints`: định danh ổn định;
- `suppressions`: suppression metadata;
- `invocations`: thông tin lần chạy và execution success.

SARIF schema có nhiều trường và quy tắc version cụ thể. Ví dụ sau chỉ là **minh họa rút gọn**, không nên dùng làm file SARIF production nếu chưa validate với schema version tương ứng:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "version": "4.2.1",
          "rules": [
            {
              "id": "JAVA.SQL.UNTRUSTED_CONCAT",
              "shortDescription": {
                "text": "Untrusted data reaches SQL text."
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA.SQL.UNTRUSTED_CONCAT",
          "level": "error",
          "message": {
            "text": "Untrusted request data reaches a SQL execution sink."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/UserSearch.java"
                },
                "region": {
                  "startLine": 8,
                  "startColumn": 13
                }
              }
            }
          ],
          "partialFingerprints": {
            "primaryLocationLineHash": "example-fingerprint"
          }
        }
      ],
      "invocations": [
        {
          "executionSuccessful": true
        }
      ]
    }
  ]
}
```

Trong report thực, `executionSuccessful: true` cần phản ánh semantics của invocation và không thay thế việc kiểm tra diagnostics/coverage. Một invocation có thể kết thúc process thành công nhưng vẫn có target bị skip; cần giữ các diagnostics và scope facts riêng.

### 14.3. Không mất thông tin khi chuyển định dạng

Nếu analyzer xuất JSON riêng rồi chuyển sang SARIF:

- Giữ nguyên rule IDs hoặc cung cấp mapping;
- Không bỏ related locations/code flows nếu cần review;
- Giữ severity và confidence ở fields thích hợp;
- Ghi diagnostics/scan status;
- Không chuyển unknown thành pass;
- Kiểm tra URI/path normalization;
- Validate output với schema và consumer.

## 15. Viết executive summary có giới hạn rõ

Executive summary nên trả lời:

1. Lần chạy có complete không?
2. Scope bắt buộc nào đã/không được phân tích?
3. Có findings rủi ro cao nào đã xác nhận?
4. Findings nào còn unresolved/accepted risk?
5. Giới hạn nào làm kết luận yếu đi?
6. Hành động tiếp theo, owner và due date là gì?

### 15.1. Ví dụ summary tốt

```text
Run status: PARTIAL

Scope: 18 of 20 required modules analyzed successfully (90%).
Findings: 3 confirmed high-impact issues, 12 medium findings,
          7 confirmed false positives, 4 unresolved findings.
Diagnostics: 2 modules failed dependency resolution; one module
             has not been analyzed.

Conclusion:
The report confirms three issues in the analyzed scope.
It does not establish that the repository is free of similar issues
because two required modules were not analyzed.

Next actions:
1. Restore dependency resolution for billing and rerun.
2. Review the four unresolved findings.
3. Fix or formally accept the three confirmed high-impact issues.
```

### 15.2. Ví dụ summary gây hiểu nhầm

```text
Security scan passed.
Only 3 high findings remain.
All other code is clean.
```

Summary này không nói scope, diagnostics, ground truth, suppression hay trạng thái module. Nếu run partial, kết luận “all other code is clean” không có căn cứ.

## 16. Báo cáo limitations theo mức ảnh hưởng

Không phải mọi limitation đều có tác động như nhau. Có thể đánh giá:

| Mức | Ví dụ | Cách ghi |
| --- | --- | --- |
| Critical gap | Module chứa authentication/payment không được phân tích | Kết luận về khu vực đó không được đưa ra |
| High | Missing model trên đường source-to-sink chính | Findings qua API đó có thể thiếu |
| Medium | Reflection targets không resolve đầy đủ | Dynamic call paths chưa được chứng minh |
| Low | Source line mapping thiếu debug info | Finding vẫn có thể đúng nhưng location kém chính xác |
| Informational | Một số test/generated files bị exclude theo policy | Ghi scope exclusion và lý do |

Mức ảnh hưởng cần dựa trên business/security context. Một missing dependency ở module ít dùng có thể ít nghiêm trọng hơn missing model trong authentication boundary.

### 16.1. Limitation register

Mỗi limitation nên có:

- ID;
- Affected module/files/rules;
- Root cause;
- Potential impact on findings/coverage;
- Mitigation;
- Owner;
- Target date;
- Status;
- Approval nếu được chấp nhận.

### 16.2. Limitation không phải disclaimer chung

Không nên chỉ ghi “static analysis has limitations”. Cần cụ thể:

- Tool không phân tích JNI bodies;
- Reflection target resolution giới hạn trong configured classpath;
- 4 methods timeout tại module X;
- Rule pack chưa model API Y;
- Source level 21 preview không được hỗ trợ.

Một limitation cụ thể giúp nhóm hành động; một câu disclaimer chung không giúp người đọc hiểu kết quả.

## 17. Mẫu báo cáo một lần phân tích

Mẫu dưới đây là cấu trúc trung lập. Tổ chức có thể chuyển nó sang Markdown, HTML, JSON, SARIF appendix hoặc dashboard, nhưng cần giữ những trường quan trọng.

### 17.1. Report template

```markdown
# Static Analysis Report

## 1. Run identity
- Run ID:
- Project/repository:
- Commit SHA:
- Branch/PR:
- Working tree:
- Started/completed:
- Analyzer/version:
- Rule pack/profile:
- JDK/compiler/source release:
- Target bytecode:
- Build tool:
- Configuration digest:
- Suppression/baseline digest:

## 2. Scope and execution
- Required modules:
- Included modules:
- Excluded modules and reasons:
- Files/classes/methods expected:
- Files/classes/methods analyzed:
- Generated code policy:
- Run status: COMPLETE / COMPLETE_WITH_LIMITATIONS / PARTIAL / FAILED
- Timeouts:
- Build/parser/type-resolution diagnostics:
- Unsupported language/bytecode:

## 3. Results
- Findings by rule:
- Findings by severity:
- New / fixed / unchanged / changed:
- Confirmed TP:
- Confirmed FP:
- FN in evaluated corpus:
- Unresolved:
- Accepted risks:
- Suppressed:

## 4. Metrics
- Coverage definitions and denominators:
- Module/file/class/method coverage:
- Precision and evaluation sample:
- Recall and ground-truth corpus:
- F1:
- Performance and memory:

## 5. Evidence
- Finding ID/fingerprint:
- Rule ID/version:
- Primary and related locations:
- Trace/code flow:
- Path conditions:
- Type/API/model references:
- Assumptions:
- Reviewer disposition:

## 6. Limitations and gaps
- Gap ID:
- Affected scope/rules:
- Root cause:
- Impact on conclusions:
- Mitigation:
- Owner/due date:

## 7. Conclusion and actions
- What the run establishes:
- What the run does not establish:
- Required follow-up:
- Owners and due dates:
- Approval/waiver references:

## 8. Artifacts
- Raw report:
- SARIF:
- Build/test logs:
- Scope manifest:
- Tool/config manifest:
- Evidence attachments:
```

### 17.2. Điền mẫu bằng ví dụ

Giả sử một run phân tích 18/20 module, báo 15 findings, trong đó 3 high-impact findings đã xác nhận, 7 FP đã xác minh và 4 findings unresolved. Hai module không phân tích được do dependency resolution.

Report phải ghi:

- Status là `PARTIAL`;
- Module coverage là 90% theo denominator 20;
- Hai module bị lỗi và diagnostics cụ thể;
- Precision chỉ tính trên findings đã adjudicate theo sample/method đã nêu;
- Recall chỉ được ghi nếu có ground-truth corpus độc lập;
- Kết luận chỉ áp dụng cho scope đã phân tích;
- Hành động tiếp theo là khôi phục dependency resolution, review unresolved và xử lý/waive các issue thật.

Không ghi “15 issues found” nếu 7 trong số đó là FP đã xác minh và 4 chưa được adjudicate. Hãy tách raw findings khỏi dispositions.

## 18. Quy trình lập report từ đầu đến cuối

```mermaid
flowchart TD
    A["Freeze source, tool and config identity"] --> B["Define required scope and denominators"]
    B --> C["Run analyzer and collect raw outputs"]
    C --> D["Collect diagnostics and scan status"]
    D --> E["Compute coverage and result counts"]
    E --> F["Attach locations, traces and assumptions"]
    F --> G["Review/adjudicate sampled findings"]
    G --> H["Measure precision/recall only with ground truth"]
    H --> I["Record limitations, gaps and waivers"]
    I --> J["Write conclusion and actions"]
    J --> K["Archive report and reproducibility artifacts"]
```

### 18.1. Trước khi chạy

1. Chốt commit/source tree;
2. Chốt toolchain, rule profile và suppression policy;
3. Chốt required scope và expected denominator;
4. Kiểm tra dependency/classpath;
5. Xác định timeout/resource budget;
6. Ghi run ID và artifact destination.

### 18.2. Trong khi chạy

Thu thập:

- Raw findings;
- Build/parser/type diagnostics;
- Per-module completion status;
- Timeouts, OOM và cancelled tasks;
- Rule execution status nếu tool cung cấp;
- Performance/resource metrics;
- Exact command, config và environment identity.

### 18.3. Sau khi chạy

1. Xác định run status từ required scope và diagnostics;
2. Tính coverage với denominator đã chốt;
3. Normalize/fingerprint findings;
4. Attach evidence và model references;
5. Review/adjudicate findings theo sampling policy;
6. Tính precision/recall chỉ khi đủ ground truth;
7. Ghi limitations và kết luận có giới hạn;
8. Lưu raw artifacts, report và approval records.

## 19. Review chất lượng evidence

Có thể dùng rubric sau để kiểm tra finding trước khi dùng nó làm căn cứ cho quyết định.

| Mức evidence | Đặc điểm | Cách sử dụng |
| --- | --- | --- |
| **E0 — Message only** | Chỉ có rule/message, không có location đáng tin | Cần điều tra; không dùng làm proof |
| **E1 — Location** | Có primary location và source context | Có thể định vị nhưng chưa giải thích đường lỗi |
| **E2 — Semantic context** | Có type/overload, related locations và assumptions | Có thể review rule applicability |
| **E3 — Trace** | Có source/propagation/sink hoặc path conditions có thể kiểm tra | Bằng chứng tĩnh mạnh hơn; vẫn cần đánh giá khả thi |
| **E4 — Independently validated** | Trace được review độc lập, test/reproducer hoặc runtime evidence bổ trợ | Có căn cứ mạnh cho disposition cụ thể |

Đây là rubric nội bộ minh họa, không phải chuẩn SARIF hay thang đo chung của mọi analyzer.

### 19.1. Evidence checklist cho SQL taint

- Source có đúng trust boundary?
- Data propagation có giữ đúng value/alias?
- Sanitizer/binder có đúng context?
- Sink có đúng overload/type owner?
- Dynamic dispatch/helper path có được giải quyết?
- Path conditions có khả thi?
- Missing models/unknown calls có ảnh hưởng?
- Có duplicate hoặc trace truncation?

### 19.2. Evidence checklist cho nullness

- Variable/receiver nào có thể null?
- Definition gần nhất nào có thể reach dereference?
- Guard có dominate điểm dùng không?
- Branch correlation có được giữ?
- Method contract/annotation/framework guarantee có được model?
- Field/alias có thể bị mutate bởi call khác?
- Exception path hoặc concurrency có làm thay đổi state?

### 19.3. Evidence checklist cho resource leak

- Ai tạo resource?
- Ai sở hữu trách nhiệm đóng?
- Resource có được transfer sang caller/field không?
- Tất cả normal/exception paths có đóng?
- Close có thể ném exception?
- Resource có bị đóng hai lần hoặc dùng sau close?
- Framework/container có quản lý lifecycle?

## 20. Cách trình bày metrics mà không gây hiểu nhầm

### 20.1. Báo cả numerator và denominator

Thay vì:

```text
Module coverage: 90%
```

hãy ghi:

```text
Module coverage: 18 / 20 required modules (90%)
Not analyzed: billing-api, legacy-reporting
Reasons: dependency resolution failed in both modules
```

### 20.2. Báo sample size và khoảng tin cậy khi phù hợp

Nếu precision được ước lượng bằng review mẫu, ghi:

- Sampling frame;
- Sampling method;
- Sample size;
- TP/FP/unresolved counts;
- Confidence interval nếu cách lấy mẫu cho phép;
- Reviewer/methodology.

Không nên trình bày 95% precision từ 20 findings được chọn thuận tiện như thể đó là con số đại diện chắc chắn cho mọi rule và module.

### 20.3. Tách metrics theo rule/category

Một aggregate precision có thể che:

- SQL taint rule có precision cao;
- Nullness rule có nhiều FP;
- Resource ownership rule chưa có model;
- Một rule security quan trọng chưa có ground-truth evaluation.

Hãy report per-rule/per-category khi sample đủ. Nếu sample nhỏ, ghi “insufficient sample” thay vì xếp hạng quá tự tin.

### 20.4. Không so số finding thô khi rule/config khác

Số finding có thể thay đổi vì:

- Rule mới được bật;
- Severity mapping đổi;
- Finding deduplication thay đổi;
- Fingerprint algorithm đổi;
- Suppression/baseline khác;
- Scope hoặc parser support khác.

Khi đó, so sánh cần normalization/migration mapping hoặc đánh dấu `not comparable`.

## 21. Gắn report vào build và CI

### 21.1. Artifact phải gắn với commit

Mỗi report nên có:

- Commit SHA;
- Run ID;
- Analyzer/rule version;
- Scope/config digest;
- Timestamp;
- Artifact checksum nếu có;
- Execution status.

Điều này giúp biết report nào thuộc PR commit nào và tránh dùng nhầm artifact cũ.

### 21.2. Quality gate cần kiểm tra scan health

Một gate có thể xét:

1. Required targets có được phân tích đầy đủ?
2. Có parser/type errors ngoài policy cho phép?
3. Có timeout/OOM/failed module?
4. Rule bắt buộc có enabled và executed?
5. Có findings mới vượt policy?
6. Waivers/suppressions còn hiệu lực và đúng scope?

Không nên pass gate chỉ vì finding count bằng zero.

### 21.3. Phân biệt exit code và scan status

Một process exit code 0 có thể chỉ nói task hoàn thành theo quy ước của plugin. Nó không tự đảm bảo:

- Mọi module đều được scan;
- Không có target bị skip;
- Mọi required rules đã chạy;
- Không có warnings/diagnostics;
- Không có suppression làm ẩn finding.

Đọc cả machine-readable report, diagnostics và plugin semantics.

### 21.4. Lưu report theo policy

Artifacts có thể chứa source snippets, paths và security details. Xác định:

- Ai được đọc;
- Bao lâu thì xóa;
- PR public/private có khác policy không;
- Có cần redact snippets;
- Raw report có được giữ lâu hơn dashboard summary;
- Waiver/reviewer records có retention riêng.

## 22. Những lỗi báo cáo thường gặp

| Lỗi | Vì sao gây hiểu nhầm | Cách sửa |
| --- | --- | --- |
| Ghi “0 issues” khi scan partial | Không phân tích hết required scope | Ghi PARTIAL và module gaps |
| Chỉ báo phần trăm coverage | Không có denominator | Ghi numerator, denominator và exclusions |
| Tính recall từ findings đã review | Không biết FN | Dùng ground-truth corpus độc lập |
| Coi unresolved là FP | Chưa có kết luận | Giữ trạng thái unresolved |
| Coi accepted risk là FP | Issue thật vẫn tồn tại | Giữ TP và ghi waiver |
| Không lưu tool/config version | Không tái hiện được | Run manifest và config digest |
| Chỉ giữ summary, bỏ raw report | Mất evidence và diagnostics | Archive raw artifact có quyền truy cập |
| Chỉ lưu primary location | Không thấy đường lỗi | Related locations/code flow |
| Dùng severity làm confidence | Trộn impact với certainty | Báo hai trường riêng |
| Coi trace là exploit proof | Static path chưa chứng minh runtime exploitability | Ghi assumptions và validation riêng |
| Fingerprint chỉ dựa line number | Format làm đổi identity | Semantic anchors/mapping |
| Finding biến mất được coi là fixed | Có thể do rule/scope/suppression | So run identity và scan health |
| Không ghi limitations cụ thể | Người đọc suy diễn quá mức | Limitation register theo module/rule |
| Để report lộ secrets | Rủi ro dữ liệu | Redaction và access controls |

### 22.1. Cảnh báo khi dashboard hiển thị màu xanh

Một dashboard xanh có thể chỉ biểu thị không có finding vượt ngưỡng hoặc job exit 0. Trước khi diễn giải là “an toàn”, xem:

- Scan status;
- Required scope;
- Diagnostics;
- Rule/profile version;
- Suppression/waiver counts;
- Coverage gaps;
- Run freshness và commit identity.

## 23. Bài tập thực hành có đáp án

### Bài 1. Report rỗng nhưng có timeout

Analyzer không báo finding nào, nhưng 3 module timeout.

**Câu hỏi:** Có thể ghi kết quả “clean” không?

**Đáp án:** Không. Lần chạy phải là partial hoặc complete with limitations tùy policy; liệt kê 3 module và timeout. Không kết luận các module đó không có issue.

### Bài 2. Coverage 90%

18 trong 20 required modules được phân tích thành công.

**Câu hỏi:** Cần ghi thêm gì ngoài 90%?

**Đáp án:** Numerator/denominator, hai module không hoàn tất, nguyên nhân, rule/scope bị ảnh hưởng và hành động tiếp theo. Nếu denominator đổi giữa runs, ghi rõ.

### Bài 3. Precision từ 60 TP và 20 FP

**Câu hỏi:** Precision bằng bao nhiêu?

**Đáp án:** 60/(60+20) = 75%. Đây chỉ là precision trên tập findings đã được adjudicate, nếu sample và review method được nêu.

### Bài 4. Recall không có ground truth

Nhóm review 100 findings, 80 TP và 20 FP, nhưng không kiểm tra code paths khác.

**Câu hỏi:** Có thể ghi recall 80% không?

**Đáp án:** Không. 80% là precision. Recall cần biết số FN trong một ground-truth set độc lập.

### Bài 5. F1

Precision là 75%, recall là 80%.

**Câu hỏi:** F1 xấp xỉ bao nhiêu?

**Đáp án:** 2 × 0,75 × 0,80 / (0,75 + 0,80) ≈ 77,4%.

### Bài 6. FP share và FPR

Có TP=60, FP=20, TN=120.

**Câu hỏi:** FP share và statistical FPR khác nhau thế nào?

**Đáp án:** FP share = 20/(60+20)=25%; statistical FPR = 20/(20+120)≈14,3%. Phải ghi rõ công thức và denominator.

### Bài 7. Unresolved finding

Reviewer không xác định được framework có đảm bảo parameter non-null hay không.

**Câu hỏi:** Có nên gắn FP để giảm noise?

**Đáp án:** Không. Ghi unresolved, bổ sung framework contract/model hoặc yêu cầu owner xác minh. Chỉ gắn FP khi có evidence chứng minh rule không áp dụng.

### Bài 8. Accepted risk

Một SQL injection đã xác nhận nhưng chưa thể sửa trước release.

**Câu hỏi:** Khi tính precision, issue này là FP hay TP?

**Đáp án:** TP. Accepted risk là disposition quản trị cho issue thật, không thay đổi ground truth.

### Bài 9. Suppressed finding

Một finding biến mất khỏi dashboard sau khi thêm suppression.

**Câu hỏi:** Có thể báo fixed không?

**Đáp án:** Không. Ghi suppressed và giữ raw/suppression-aware report. Chỉ báo fixed sau khi cùng rule/scope chạy thành công và issue không còn.

### Bài 10. Finding biến mất sau khi exclude module

Module có 10 findings bị loại khỏi scope, dashboard giảm 10.

**Câu hỏi:** Có phải 10 findings đã được sửa?

**Đáp án:** Không. Chúng không được phân tích trong run mới. Ghi not comparable hoặc not analyzed theo mapping; không ghi fixed.

### Bài 11. Severity và confidence

Một finding có severity High, analyzer confidence Low.

**Câu hỏi:** Có mâu thuẫn không?

**Đáp án:** Không. Severity nói về impact nếu issue đúng; confidence nói mức chắc chắn của analyzer. Cần triage theo cả hai, không gộp thành một score tùy tiện.

### Bài 12. Trace bị cắt

Tool chỉ hiển thị 5 bước đầu của call path vì giới hạn report.

**Câu hỏi:** Report cần ghi gì?

**Đáp án:** Ghi trace truncated, số bước/giới hạn nếu có, lưu raw artifact hoặc full trace ở nơi truy cập được. Không trình bày 5 bước như toàn bộ đường dữ liệu.

### Bài 13. Missing classpath

Analyzer không resolve 12 external methods trong module billing.

**Câu hỏi:** Kết luận phù hợp là gì?

**Đáp án:** Các findings có đường đi qua các method đó có thể không đầy đủ. Ghi affected scope, diagnostics và không tuyên bố full interprocedural coverage cho billing.

### Bài 14. SARIF execution success

SARIF có executionSuccessful=true nhưng một target bị skip.

**Câu hỏi:** Có thể bỏ qua diagnostics vì invocation thành công không?

**Đáp án:** Không. Invocation success không tự chứng minh mọi target đã được scan. Ghi diagnostics, skipped targets và scope facts riêng.

### Bài 15. Fingerprint sau format

Sau formatter, finding cùng method chuyển từ dòng 80 sang dòng 96.

**Câu hỏi:** Có nên coi là finding mới?

**Đáp án:** Không chỉ dựa line number. Dùng semantic fingerprint/matching theo rule, path, method và operation; xác minh location mới. Nếu không đủ dữ liệu, đánh dấu changed/needs review.

### Bài 16. Recall trên benchmark

Analyzer phát hiện 90 trong 100 seeded defects của benchmark.

**Câu hỏi:** Có thể tuyên bố recall production là 90% không?

**Đáp án:** Không. Có thể báo recall 90% trên benchmark và mô tả benchmark/methodology. Không suy rộng tự động sang production codebase.

### Bài 17. Generated code exclusion

Generated mapper bị loại khỏi source findings nhưng vẫn cần cho dataflow.

**Câu hỏi:** Report nên mô tả policy ra sao?

**Đáp án:** Ghi rõ generated code bị loại khỏi một loại reporting nhưng vẫn được giữ làm analysis context nếu tool hỗ trợ. Nếu bị loại khỏi cả dataflow, ghi coverage gap và ảnh hưởng source-to-sink.

### Bài 18. Precision sample thiên lệch

Nhóm chỉ review findings High severity vì dễ ưu tiên.

**Câu hỏi:** Precision tổng thể có đại diện không?

**Đáp án:** Không nhất thiết. Sample bị phân tầng lệch theo severity. Ghi sampling frame/method và báo precision cho nhóm High; muốn estimate tổng thể cần thiết kế sample phù hợp.

### Bài 19. So sánh analyzer version

Run B nâng rule pack và thêm 10 rules; finding count tăng 15%.

**Câu hỏi:** Có thể kết luận code quality giảm không?

**Đáp án:** Không trực tiếp. Cần chạy differential trên cùng commit, phân tích rule additions/semantic changes, giữ scope/config comparable và phân loại findings mới.

### Bài 20. Viết kết luận có giới hạn

18/20 module hoàn tất; 3 SQL issues đã xác nhận; 4 findings chưa review; 2 module thiếu dependencies.

**Câu hỏi:** Viết kết luận nào chính xác?

**Đáp án:** “Lần chạy phân tích thành công 18/20 required modules (90%). Ba SQL issues đã được xác nhận trong scope đã phân tích; bốn findings còn unresolved. Hai module chưa được phân tích do dependency resolution failure. Vì vậy, report xác nhận các issue đã nêu nhưng không chứng minh toàn repository không còn issue tương tự. Cần khôi phục dependencies và chạy lại hai module.”

## 24. Checklist trước khi phát hành report

1. **Run identity:** Có commit SHA, working tree state, run ID và timestamp?
2. **Toolchain:** Có analyzer/rule pack, JDK, compiler, source/target levels và build versions?
3. **Configuration:** Có profile/config/suppression digests và enabled/disabled rules?
4. **Scope:** Có required/included/excluded targets và lý do?
5. **Completion:** Có trạng thái complete/partial/failed, timeouts và diagnostics?
6. **Coverage:** Có numerator, denominator, exclusions và nhiều chiều coverage?
7. **Findings:** Có rule ID, severity, confidence, locations và fingerprints?
8. **Evidence:** Có related locations, trace, path conditions, models và assumptions?
9. **Disposition:** TP/FP/FN/TN chỉ dùng khi adjudicated; unresolved/accepted/not analyzed tách riêng?
10. **Metrics:** Precision/recall/F1 có ground truth, sample method và denominator?
11. **Limitations:** Có ghi missing classpath, reflection, native, timeout, unsupported syntax/model?
12. **Comparison:** Baseline và current run có comparable scope/config không?
13. **Suppressions:** Có raw counts, scope, owner, expiry và approval?
14. **SARIF/report schema:** Output đã validate và không mất diagnostics/evidence?
15. **Security/privacy:** Secrets và personal data đã được redact; access/retention phù hợp?
16. **Conclusion:** Phân biệt điều report xác nhận với điều chưa thể kết luận?
17. **Actions:** Mỗi gap/finding quan trọng có owner và due date?
18. **Artifacts:** Raw report, logs, manifests và checksums được lưu?

## 25. Tổng kết

1. Báo cáo phân tích tĩnh là bản ghi về **source, toolchain, configuration, scope, execution status, results, evidence và limitations**.
2. Findings, diagnostics và coverage gaps phải được giữ thành các loại record riêng.
3. Coverage cần có denominator rõ và không chứng minh mọi path đã được phân tích.
4. Precision đo tỷ lệ issue thật trong findings đã báo; recall cần ground-truth issues độc lập để biết cả false negatives.
5. Severity, analyzer confidence và reviewer disposition là ba chiều khác nhau.
6. Evidence nên có primary/related locations, trace, path conditions, type/overload resolution, models và assumptions.
7. Static trace không tự chứng minh exploitability; runtime validation và deployment context là bằng chứng riêng.
8. False positive, false negative, unresolved, accepted risk, suppressed và not analyzed không được gộp.
9. So sánh runs cần cùng scope/config hoặc mapping có giải thích; finding biến mất không mặc nhiên là fixed.
10. Một report tốt nói rõ **điều gì đã được chứng minh, điều gì chưa được phân tích và ai cần làm gì tiếp theo**.

**Kết luận:** Lập báo cáo giới hạn, độ chính xác và bằng chứng của lần phân tích là bước biến output của analyzer thành thông tin có thể dùng để ra quyết định. Khi report giữ được provenance, denominator, diagnostics, trace và trạng thái review, nhóm có thể đánh giá findings có căn cứ, không phóng đại precision/recall, nhận ra những vùng chưa được phân tích và ưu tiên xử lý rủi ro tiếp theo. Một lần chạy chỉ đáng tin khi cả kết quả lẫn giới hạn của nó đều được trình bày trung thực.
