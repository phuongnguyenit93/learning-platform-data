# Tạo ngoại lệ hẹp, baseline đã rà soát và cổng chất lượng có kiểm chứng

Trong bài thực hành này, bạn sẽ đưa một module Java legacy từ trạng thái “có report nhưng chưa thể tin cậy” sang một quy trình có thể kiểm tra: finding được phân loại, baseline chỉ giữ nợ cũ đã rà soát, ngoại lệ gắn với đúng một logical finding và quality gate phân biệt rõ **PASS**, **FAIL** và **INCOMPLETE**.

Bài tập mô phỏng tình huống một nhóm đang bật static analysis cho module billing. Lần quét đầu có finding cũ, một cảnh báo nullness là false positive đã chứng minh, một resource warning cần xác minh ownership, và một SQL taint finding có thể là lỗi thật. Bạn sẽ chuẩn bị bằng chứng, tạo baseline có chọn lọc, viết waiver hẹp cho trường hợp đủ điều kiện, rồi kiểm thử gate bằng các lần chạy giả lập.

Đây là bài thực hành tổng hợp thuộc chương **Thực hành tổng hợp** của module CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS. Bài dùng ví dụ Java và cấu trúc metadata minh họa, không phụ thuộc một sản phẩm analyzer cụ thể. Hãy thay tên task, rule ID và report field theo tool/version thực tế của dự án.

> **Kết quả cần đạt:** một gói bằng chứng cho lần quét, danh sách baseline đã adjudicate, tối đa một waiver mẫu có phạm vi hẹp, một policy gate có trạng thái rõ và bộ ca kiểm tra chứng minh gate không cho finding mới lọt qua hoặc scan chưa hoàn tất bị coi là sạch.

## Mục tiêu thực hành

Sau bài này, bạn có thể:

1. Đọc log và report để xác định scan có hoàn tất đúng scope không.
2. Phân biệt finding instance với logical defect và ghép finding trùng có bằng chứng.
3. Phân loại finding thành confirmed bug, false positive, accepted risk hoặc needs investigation.
4. Tạo baseline từ finding cũ đã rà soát, gắn với commit và ruleset.
5. Viết waiver chỉ áp dụng cho đúng logical finding, có owner, approver, evidence, mitigation và expiry.
6. Kiểm tra suppression không che finding mới cùng file hoặc cùng rule.
7. Xây logic gate xử lý finding mới, finding cũ, waiver hết hạn và scan incomplete.
8. Thiết kế test matrix cho PASS, FAIL, INCOMPLETE và REQUIRE_TRIAGE.
9. Lưu raw report, normalized report, config và source inventory để reviewer có thể tái hiện.
10. Viết quyết định rollout có căn cứ và nêu rõ giới hạn còn lại.

## 1. Bối cảnh lab và quy ước

Bạn đang phụ trách module billing trong một ứng dụng Java nhiều module. Repository có source set main và test; CI chạy analyzer sau khi compile. Nhóm muốn chặn finding mới có rủi ro cao, đồng thời quản lý dần nợ cũ.

Thông tin giả lập của lab:

| Thuộc tính | Giá trị |
|---|---|
| Repository | shop-platform |
| Module | billing |
| Baseline commit | C0 = 7a91c2e |
| Candidate commit | C1 = 8b42d10 |
| Java target | 17 |
| Build | Gradle wrapper của repository |
| Analyzer | ExampleAnalyzer 4.2 |
| Ruleset | config/static-analysis/rules.xml |
| Required groups | nullness, taint, resource |
| Expected scope | billing/main |
| Gate target | PR validation |

Các tên, commit và số liệu trong bài là dữ liệu giả lập để luyện quy trình. Không copy chúng vào dự án thật.

### 1.1. Định nghĩa trạng thái của lab

| Trạng thái | Ý nghĩa trong bài |
|---|---|
| NEW | Không khớp finding đã biết trong baseline |
| UNCHANGED_BASELINE | Khớp logical finding cũ được theo dõi theo chính sách baseline |
| UPDATED | Location, trace, sink, severity hoặc ngữ cảnh thay đổi và cần triage |
| RESOLVED_CANDIDATE | Không còn xuất hiện trong scan hiện tại, đang chờ xác minh scope và fix |
| FALSE_POSITIVE | Rule báo sai theo bằng chứng đã review |
| WAIVED | Rủi ro còn tồn tại nhưng được chấp thuận có thời hạn |
| EXPIRED_WAIVER | Waiver hết hạn hoặc không còn thỏa điều kiện |
| INCOMPLETE | Scan thiếu scope, lỗi hoặc không hoàn tất |
| DUPLICATE | Finding cùng logical defect với finding chính |

Các trạng thái này thuộc mô hình lab. Tool có thể dùng trạng thái khác; hãy map rõ thay vì giả định tên field giống nhau.

## 2. Bộ dữ liệu ban đầu

Giả sử scan tại C0 hoàn tất trên billing/main, có sáu finding sau:

| ID tạm | Rule | Vị trí | Mô tả | Nhận định ban đầu |
|---|---|---|---|---|
| F-01 | NULL_DEREF | NameFormatter.java:18 | Có thể dereference giá trị null | Có thể false positive |
| F-02 | RESOURCE_LEAK | LegacyStreamFactory.java:27 | Stream chưa đóng tại return | Cần xác minh ownership |
| F-03 | SQL_TAINT | InvoiceRepository.java:61 | Input có thể đi tới SQL sink | Nghiêm trọng, cần điều tra |
| F-04 | NULL_DEREF | InvoiceService.java:104 | Dereference nullable result | Có vẻ là bug thật |
| F-05 | RESOURCE_LEAK | LegacyStreamFactory.java:27 | Cùng đường đi với F-02 | Có thể duplicate |
| F-06 | EMPTY_CATCH | InvoiceMapper.java:39 | Catch block không xử lý exception | Maintainability/correctness |

Trước khi tạo baseline, bạn phải phân loại từng finding bằng evidence. Không được coi toàn bộ sáu finding là “legacy noise”.

### 2.1. Quy tắc gán nhãn

Dùng các nhãn sau:

- CONFIRMED_BUG: có đường đi hoặc điều kiện vi phạm được xác minh.
- CONFIRMED_NOT_BUG: có bằng chứng đủ cho thấy rule không áp dụng trong trường hợp này.
- DUPLICATE_OF:F-xx: cùng logical defect, liên kết về finding chính.
- UNDETERMINED: chưa đủ bằng chứng để kết luận.
- ACCEPTED_RISK: vấn đề có thật hoặc chưa loại trừ, được chấp thuận tạm thời bằng waiver.

Không ép UNDETERMINED thành false positive. Không đổi CONFIRMED_BUG thành ACCEPTED_RISK nếu chưa có risk owner phê duyệt.

## 3. Thu bằng chứng cho lần quét C0

Trước khi thay đổi code, ruleset hoặc baseline, lưu một evidence bundle:

```text
evidence/C0/
  run-summary.txt
  build.log
  analyzer.log
  command.txt
  expected-sources.csv
  observed-sources.csv
  effective-config.yml
  ruleset.xml
  raw-report.sarif
  normalized-findings.csv
  dependency-resolution.txt
  artifact-checksums.txt
```

Không phải tool nào cũng xuất đủ các file. Nếu thiếu, ghi UNAVAILABLE và lý do. Không tự tạo số liệu giả để điền cho đủ biểu mẫu.

### 3.1. Run summary mẫu

```yaml
runId: "billing-C0-001"
commit: "7a91c2e"
module: "billing"
sourceSet: "main"
jdk: "17"
analyzer:
  name: "ExampleAnalyzer"
  version: "4.2"
rulesetHash: "sha256:example-rules"
execution:
  status: "COMPLETE"
  expectedFiles: 184
  analyzedFiles: 184
  skippedFiles: 0
  unresolvedTypes: 0
report:
  format: "SARIF"
  path: "build/reports/static-analysis/billing.sarif"
```

Đây là manifest tự định nghĩa cho bài tập, không phải schema SARIF. COMPLETE chỉ được ghi khi log và inventory cùng xác nhận mọi đơn vị bắt buộc đã chạy.

### 3.2. Lệnh chạy

Dùng wrapper của repository và task thực tế. Ví dụ tên task giả lập:

```bash
./gradlew :billing:compileJava
./gradlew :billing:staticAnalysisMain --info
```

Sau khi chạy, ghi lại command, working directory, exit code, task outcome và report path. Nếu task kết thúc exit code 0 nhưng báo timeout hoặc skipped source, đánh dấu INCOMPLETE.

## 4. Thực hành phân loại finding

Đọc các đoạn code sau và quyết định nhãn cho từng finding. Hãy viết ngắn gọn lập luận, không chỉ ghi “tool sai” hoặc “code cũ”.

### 4.1. F-01: nullness có guard

```java
final class NameFormatter {
    static int safeLength(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

Giả định value là local parameter, không bị gán lại giữa guard và dereference. Không có callback hoặc alias nào thay đổi local reference.

**Kết luận mong đợi:** CONFIRMED_NOT_BUG cho finding này nếu trace chỉ ra đúng local tại dòng dereference. Bằng chứng gồm guard, nhánh null kết thúc bằng return, và local không thay đổi sau guard. Nếu analyzer đang báo trên field mutable hoặc getter được gọi lại, kết luận này không áp dụng.

### 4.2. F-02: resource ownership chưa rõ

```java
final class LegacyStreamFactory {
    static InputStream openForCaller(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
```

Method trả stream cho caller. Việc không đóng trước return có thể đúng nếu contract chuyển ownership cho caller. Nhưng chỉ nhìn method này chưa chứng minh caller thực hiện close.

**Kết luận mong đợi:** UNDETERMINED cho đến khi xác minh contract và callers. Nếu API contract quy định caller sở hữu resource và các caller được kiểm tra lifecycle, finding có thể là false positive trong phạm vi đã xác minh. Nếu không, cần sửa hoặc đánh giá rủi ro.

### 4.3. F-03: SQL taint

```java
final class InvoiceRepository {
    ResultSet findByOwner(Connection connection, String owner)
            throws SQLException {
        String sql = "SELECT id FROM invoice WHERE owner = '" + owner + "'";
        Statement statement = connection.createStatement();
        return statement.executeQuery(sql);
    }
}
```

Giả định owner đến từ request chưa tin cậy và trace cho thấy giá trị được nối vào command text.

**Kết luận mong đợi:** CONFIRMED_BUG nếu source, propagation, sink và path đã được xác minh. Cách sửa điển hình là parameterized query với PreparedStatement. Đây không phải ứng viên baseline miễn trừ chỉ vì đã tồn tại tại C0.

### 4.4. F-04: nullness không có guard

```java
static String invoiceLabel(Invoice invoice) {
    return invoice.getCustomer().getDisplayName().trim();
}
```

Nếu contract cho phép getCustomer() hoặc getDisplayName() trả null, finding cần được xác minh với contract và call path. Nếu null thực sự có thể đến receiver, phân loại CONFIRMED_BUG; nếu thiếu contract, UNDETERMINED.

### 4.5. F-05: duplicate

Nếu F-05 có cùng rule, source-to-sink/resource path và logical root cause với F-02, liên kết DUPLICATE_OF:F-02. Không tính nó thành một defect thứ hai. Giữ raw finding để truy vết.

### 4.6. F-06: empty catch

```java
try {
    mapper.copy(source, target);
} catch (MappingException ignored) {
    // Continue with partially populated target.
}
```

Cần hiểu contract của mapper.copy, trạng thái target sau exception và liệu việc tiếp tục có gây sai dữ liệu hay không. Có thể là bug correctness, hoặc behavior được thiết kế nhưng thiếu logging/contract. Chưa có bằng chứng thì giữ UNDETERMINED.

### 4.7. Bảng adjudication cần hoàn thành

| Finding | Nhãn | Evidence bắt buộc | Owner | Next action |
|---|---|---|---|---|
| F-01 |  | Guard/path review |  |  |
| F-02 |  | Ownership contract + caller lifecycle |  |  |
| F-03 |  | Source/propagation/sink/path |  |  |
| F-04 |  | Nullness contract + call path |  |  |
| F-05 |  | Logical fingerprint/trace comparison |  |  |
| F-06 |  | Exception semantics + target state |  |  |

Không tạo baseline cho đến khi bảng này có nhãn và owner cho từng finding. Với UNDETERMINED, giữ finding trong backlog điều tra.

## 5. Tạo baseline đã rà soát

Baseline là snapshot các logical finding được phép tiếp tục theo dõi theo chính sách adoption. Nó không phải danh sách mọi warning ở lần chạy đầu và không xác nhận các finding là an toàn.

### 5.1. Điều kiện đưa finding vào baseline

Một finding chỉ được đưa vào baseline nếu:

1. Thuộc commit baseline đã ghi.
2. Nằm trong module/rule scope được xác minh.
3. Có logical identity đủ ổn định.
4. Có disposition rõ ràng.
5. Có owner và backlog/decision link.
6. Không vi phạm risk override bắt buộc.
7. Không phải duplicate chưa được liên kết.
8. Không phải kết quả của scan incomplete.

Một CONFIRMED_BUG có thể được theo dõi như nợ cũ trong baseline nếu policy cho phép, nhưng vẫn phải có owner, priority và deadline. Finding security-critical có thể bị risk override và phải xử lý ngay.

### 5.2. Ví dụ baseline record

```yaml
baseline:
  repository: "shop-platform"
  module: "billing"
  commit: "7a91c2e"
  analyzerVersion: "4.2"
  rulesetHash: "sha256:example-rules"
  scope:
    sourceSets:
      - "main"
    expectedFiles: 184
    analyzedFiles: 184
  findings:
    - id: "BASE-NULL-001"
      ruleId: "NULL_DEREF"
      logicalLocation: "billing.NameFormatter#safeLength"
      fingerprint: "fp-null-001"
      disposition: "FALSE_POSITIVE"
      evidenceRef: "review/F-01.md"
      owner: "billing-team"
    - id: "BASE-RESOURCE-001"
      ruleId: "RESOURCE_LEAK"
      logicalLocation: "billing.LegacyStreamFactory#openForCaller"
      fingerprint: "fp-resource-001"
      disposition: "NEEDS_INVESTIGATION"
      evidenceRef: "review/F-02.md"
      owner: "billing-team"
```

Ví dụ trên minh họa record; nếu F-02 còn NEEDS_INVESTIGATION, policy có thể yêu cầu giữ nó trong backlog điều tra thay vì dùng baseline để miễn gate. Quyết định này phải được ghi rõ.

### 5.3. Không baseline F-03 một cách im lặng

F-03 là SQL taint có đường tới sink. Nếu được xác nhận, cần sửa hoặc escalates theo security policy. Việc finding tồn tại tại C0 không biến nó thành ngoại lệ. Nếu tổ chức có quy trình risk acceptance, phải tạo waiver riêng và phê duyệt đúng thẩm quyền.

### 5.4. Fingerprint phải đủ hẹp

Không dùng riêng ruleId + filePath làm identity. Một finding mới có thể xuất hiện ở cùng file. Identity nên kết hợp các trường ổn định mà tool cung cấp: rule ID, logical symbol/location, source/sink hoặc resource trace identity, fingerprint và provenance. Khi matching mơ hồ, trạng thái là REQUIRE_TRIAGE, không tự nhận là finding cũ.

## 6. Tạo một waiver hẹp

Trong lab, giả sử review độc lập xác nhận F-02 là API ownership transfer hợp lệ:

- Contract của openForCaller nói caller sở hữu stream sau return.
- Caller production đã được kiểm tra.
- Các caller đóng stream trên normal và exceptional path.
- Test lifecycle xác minh contract.
- Không có caller ngoài phạm vi đã kiểm tra.

Nếu các điều kiện trên không có bằng chứng, không tạo waiver giả định; giữ UNDETERMINED.

### 6.1. Waiver record

```yaml
waiverId: "WAIVER-BILLING-RESOURCE-001"
status: "APPROVED"
finding:
  tool: "ExampleAnalyzer"
  ruleId: "RESOURCE_LEAK"
  module: "billing"
  logicalLocation: "billing.LegacyStreamFactory#openForCaller"
  fingerprint: "fp-resource-001"
decision:
  disposition: "FALSE_POSITIVE"
  justification: "Ownership is transferred to the caller by the documented API contract."
  evidence:
    - "docs/api/stream-ownership.md"
    - "tests/LegacyStreamFactoryLifecycleTest.java"
owner: "billing-module-owner"
approver: "designated-code-quality-reviewer"
createdAt: "2026-12-14"
expiresAt: "2027-03-31"
mitigation: "Caller lifecycle tests cover all production call sites."
reviewTriggers:
  - "A new production caller is added."
  - "The ownership contract changes."
  - "The analyzer model or rule version changes."
```

Schema trên là ví dụ nội bộ. FALSE_POSITIVE là disposition sau review; một waiver không tự biến confirmed bug thành false positive. Nếu finding là risk thật được chấp thuận tạm thời, dùng disposition ACCEPTED_RISK và mô tả mitigation/repair plan.

### 6.2. Phạm vi waiver phải là một finding logic

Waiver không được áp dụng cho toàn bộ billing, mọi finding RESOURCE_LEAK, tất cả finding trong LegacyStreamFactory.java, finding có fingerprint khác hoặc finding xuất hiện sau khi caller/contract thay đổi.

Nếu tool chỉ hỗ trợ suppression ở class/package scope, hãy giữ waiver ở hệ thống policy bên ngoài và viết adapter gate kiểm tra exact fingerprint. Đừng mở rộng suppression để vừa với giới hạn của tool.

### 6.3. Kiểm tra hiệu lực waiver

Waiver hợp lệ khi tất cả điều kiện sau đúng:

- Status là approved.
- Finding identity khớp.
- Tool/rule mapping còn tương thích.
- Current date chưa vượt expiry.
- Owner và approver còn hợp lệ theo policy.
- Evidence/mitigation chưa bị vô hiệu bởi code change.
- Không có review trigger nào chưa xử lý.

Waiver hết hạn hoặc fingerprint không khớp phải được xem là finding cần triage/gate theo policy.

## 7. Viết policy cho quality gate

Gate cần phân biệt ba kết quả chính:

- PASS: scan hoàn tất, đúng commit/scope/ruleset, không có finding mới vi phạm policy, waiver hợp lệ.
- FAIL: có finding mới hoặc finding rủi ro cao vi phạm policy và không có ngoại lệ hợp lệ.
- INCOMPLETE: task không chạy, thiếu module/source set, timeout, parser error quan trọng, report không thuộc commit hoặc không xác minh được scope.

Có thể thêm REQUIRE_TRIAGE khi fingerprint matching mơ hồ hoặc finding cũ thay đổi trace/severity.

### 7.1. Input gate

Gate không nên chỉ nhận một file report. Nó cần run manifest, expected scope inventory, observed scope inventory, effective ruleset/config hash, raw/normalized findings, reviewed baseline, approved waiver registry, policy về severity/rule/risk override, commit SHA và artifact provenance.

### 7.2. Logic tham chiếu

```text
evaluate(scan, expectedScope, baseline, waivers, policy):

    if scan.commit is missing:
        return INCOMPLETE

    if scan.commit != expectedScope.commit:
        return INCOMPLETE

    if scan.status != COMPLETE:
        return INCOMPLETE

    if observedScope does not cover expectedScope:
        return INCOMPLETE

    if requiredRules are missing or disabled:
        return INCOMPLETE

    for finding in scan.findings:
        match = matchLogicalFinding(finding, baseline)

        if match is ambiguous:
            return REQUIRE_TRIAGE

        if hasValidExactWaiver(finding, waivers):
            continue

        if violatesPolicy(finding, policy):
            return FAIL

        if match is unchanged baseline:
            continue

    return PASS
```

Đây là pseudocode mô tả policy, không phải code chạy trực tiếp. Trong triển khai thật, hãy xác định precedence rõ: risk override critical phải được kiểm tra trước baseline exemption, để baseline không thể che rủi ro bắt buộc escalates.

### 7.3. Thứ tự ưu tiên an toàn

1. Xác minh provenance và completeness.
2. Kiểm tra risk override bắt buộc.
3. Kiểm tra waiver exact-match và expiry.
4. Ghép finding với baseline.
5. Áp dụng policy cho finding mới/updated.
6. Chỉ PASS khi mọi điều kiện bắt buộc đã được thỏa mãn.

Không cho waiver hoặc baseline biến scan incomplete thành PASS.

## 8. Bộ ca kiểm thử cho gate

Tạo bảng kiểm thử trước khi bật gate trong CI:

| Ca | Scan | Finding | Baseline/waiver | Kết quả mong đợi |
|---|---|---|---|---|
| G-01 | Complete, scope đủ | Không có finding | Baseline hợp lệ | PASS |
| G-02 | Complete, scope đủ | Finding mới High | Không có waiver | FAIL |
| G-03 | Complete, scope đủ | Finding cũ unchanged | Baseline match | PASS hoặc advisory theo policy |
| G-04 | Complete, scope đủ | Exact finding đã waiver | Waiver approved, chưa hết hạn | PASS theo policy |
| G-05 | Complete, scope đủ | Finding khác cùng file/rule | Waiver của finding cũ | FAIL nếu vi phạm policy |
| G-06 | Complete, scope đủ | Waiver đã hết hạn | Expired waiver | FAIL hoặc REQUIRE_TRIAGE |
| G-07 | Partial/timeout | Report rỗng | Baseline có sẵn | INCOMPLETE |
| G-08 | Complete nhưng thiếu module | Không có finding ở module thiếu | Baseline hợp lệ | INCOMPLETE |
| G-09 | Commit mismatch | Bất kỳ | Bất kỳ | INCOMPLETE |
| G-10 | Complete, scope đủ | Finding fingerprint mơ hồ | Baseline candidate | REQUIRE_TRIAGE |
| G-11 | Complete | Critical risk trong baseline | Không có approved risk waiver | FAIL/escalate |
| G-12 | Complete, scope đủ | Finding đã sửa, không còn xuất hiện | Baseline cũ | RESOLVED_CANDIDATE, verify trước khi đóng |

G-03 chỉ PASS nếu policy cho phép baseline unchanged và không có risk override. G-04 chỉ PASS nếu waiver thực sự hợp lệ. Không hard-code PASS chỉ vì report chứa waiver ID.

### 8.1. Test negative là bắt buộc

Các test G-05, G-06, G-07, G-08 và G-11 chứng minh gate không miễn nhầm finding mới, waiver hết hạn, scan chưa hoàn tất, module thiếu hoặc critical risk. Chỉ test happy path G-01/G-04 không đủ.

## 9. Kiểm thử bằng tình huống thay đổi commit C1

Giả sử C1 có các thay đổi:

1. F-01 không còn báo vì analyzer nhận ra guard.
2. F-02 vẫn báo, nhưng exact waiver còn hiệu lực.
3. F-03 vẫn báo SQL taint.
4. F-04 đã sửa bằng null check và test.
5. F-05 vẫn là duplicate của F-02.
6. Một finding mới F-07 xuất hiện tại InvoiceRepository.java với cùng rule SQL nhưng source khác.
7. Scan hoàn tất trên billing/main.

Kết quả kỳ vọng:

- F-01: RESOLVED_CANDIDATE hoặc false-positive disposition đã lưu, tùy cách quản lý finding.
- F-02: được miễn đúng finding nếu waiver exact-match còn hợp lệ.
- F-03: gate FAIL hoặc escalates theo security policy.
- F-04: chỉ đóng sau test/rerun và xác minh đúng scope.
- F-05: liên kết duplicate, không đếm thành defect riêng.
- F-07: finding mới; waiver của F-02 không được áp dụng dù cùng file hoặc rule.

Gate của C1 phải **FAIL** do F-03 và/hoặc F-07 nếu chúng vi phạm policy. Việc F-01/F-04 biến mất không bù trừ cho finding mới.

## 10. Kiểm thử scope loss và scan incomplete

Tạo ba biến thể của run:

### Biến thể A — Module bị bỏ qua

Expected scope gồm billing/main và identity/main, nhưng observed chỉ có billing/main.

Kết quả: INCOMPLETE. Report không có finding ở identity không phải bằng chứng identity sạch.

### Biến thể B — Rule taint timeout

Task kết thúc exit code 0, nhưng taint analysis báo timeout và completion là PARTIAL.

Kết quả: INCOMPLETE. Không cho baseline hoặc waiver biến trạng thái thành PASS.

### Biến thể C — Include pattern bị thu hẹp

Ruleset vẫn bật, nhưng source manifest cho thấy chỉ package billing/shared được quét thay vì toàn bộ billing/main.

Kết quả: INCOMPLETE do observed scope không bao phủ expected scope. PR thay include pattern cần review như thay đổi giảm coverage.

## 11. Kiểm tra waiver không lan sang finding mới

Tạo finding giả lập cùng rule/file nhưng khác method hoặc source:

```java
final class LegacyStreamFactory {
    static InputStream openForCaller(Path path) throws IOException {
        return Files.newInputStream(path);
    }

    static int readAndCount(Path path) throws IOException {
        InputStream input = Files.newInputStream(path);
        int count = input.read();
        input.close();
        return count;
    }
}
```

Nếu read ném exception, close không chạy. Finding resource leak tại readAndCount là một logical issue khác với ownership transfer ở openForCaller.

Test bắt buộc:

- Waiver của openForCaller không match readAndCount.
- Cùng rule ID không đủ để miễn.
- Cùng file path không đủ để miễn.
- Cùng class không đủ để miễn.
- Chỉ exact logical finding đã được review mới được waiver.

## 12. Thực hành suppression hẹp

Nếu analyzer hỗ trợ suppression tại method, chỉ suppress đúng method sau khi contract và callers đã được review. Nếu tool chỉ hỗ trợ class-level annotation, không dùng nó khi class còn chứa finding khác; chuyển sang external waiver matching hoặc sửa model.

Ví dụ minh họa, cú pháp phải xác minh với tool:

```java
@SuppressWarnings("ExampleAnalyzer:RESOURCE_LEAK")
static InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Đừng copy annotation này nếu analyzer không hỗ trợ. Mục tiêu của bài tập là kiểm tra **phạm vi hiệu lực**, không phải thuộc lòng một cú pháp suppression.

Sau khi thêm suppression, chạy test G-05 để chứng minh finding khác cùng file vẫn được phát hiện. Nếu không thể chứng minh, suppression chưa đủ an toàn để merge.

## 13. Quy trình review PR thay đổi baseline/waiver/gate

Một PR dạng này phải có baseline commit và ruleset hash, danh sách finding thêm/xóa/đổi disposition, evidence link cho false positive/duplicate, waiver ID/fingerprint/owner/approver/expiry, expected/observed scope, completion status, test matrix, raw report trước/sau, lý do thay đổi policy và impact, người review độc lập cùng kế hoạch rollback.

### 13.1. Checklist reviewer

- [ ] Baseline không chứa finding chưa adjudicate.
- [ ] Critical/security finding không bị miễn chỉ vì cũ.
- [ ] False positive có path/contract evidence.
- [ ] Duplicate liên kết về finding gốc.
- [ ] Waiver exact-match, có expiry và approver.
- [ ] Waiver không áp dụng theo rule/file rộng.
- [ ] Finding mới cùng file vẫn bị phát hiện.
- [ ] Scan incomplete trả INCOMPLETE.
- [ ] Module/rule inventory bao phủ expected scope.
- [ ] Raw report và normalized report cùng provenance.
- [ ] Test negative chứng minh gate từ chối các trường hợp rủi ro.
- [ ] Thay đổi baseline/config được review bởi đúng owner.

## 14. Evidence bundle bàn giao

Khi lab hoàn tất, gói bàn giao có thể gồm:

```text
practice-result/
  C0/
    run-summary.yml
    build.log
    analyzer.log
    expected-sources.csv
    observed-sources.csv
    effective-config.yml
    raw-report.sarif
  review/
    adjudication.csv
    F-01-nullness-review.md
    F-02-ownership-review.md
    F-03-sql-taint-review.md
    duplicate-links.csv
  policy/
    baseline.yml
    waivers.yml
    quality-gate-policy.yml
  tests/
    gate-test-matrix.csv
    G-01-pass.txt
    G-05-new-finding.txt
    G-07-incomplete.txt
  C1/
    run-summary.yml
    raw-report.sarif
    normalized-findings.csv
  decision/
    rollout-decision.md
```

Đây là cấu trúc gợi ý. Giữ raw report và log gốc theo retention/access policy. Redact secret trước khi đưa evidence vào PR hoặc nơi chia sẻ rộng.

## 15. Mẫu quyết định rollout

Một quyết định rollout nên trả lời:

1. Module và rule group nào đã được xác minh?
2. Expected scope có được phân tích đầy đủ không?
3. Baseline gồm bao nhiêu logical finding, theo disposition nào?
4. Có finding critical còn mở không?
5. Waiver nào đang active, sắp hết hạn hoặc hết hạn?
6. Gate đã qua các test positive và negative nào?
7. Ai chịu trách nhiệm duy trì baseline, waiver và policy?
8. Điều kiện nào khiến gate chuyển về INCOMPLETE hoặc rollback?

Ví dụ quyết định:

```text
Decision: PILOT_ONLY
Scope: billing/main
Required groups: nullness, taint, resource
Analysis completion: verified
Baseline: reviewed; unresolved findings remain assigned
Waivers: one exact finding waiver, expires 2027-03-31
Gate tests: positive and negative cases executed
Open critical findings: one SQL taint finding
Next action: fix or escalate critical finding before enforcement
Owner: billing module owner
Review: security reviewer + platform owner
```

Với một critical finding còn mở, quyết định phù hợp trong ví dụ này là chưa bật enforcement rộng. Có thể giữ advisory/pilot cho tới khi risk policy được đáp ứng.

## 16. Bài tập tự làm

Hoàn thành các yêu cầu sau trên giấy, fixture hoặc repository lab:

### Bài A — Adjudicate

Gán nhãn cho F-01 đến F-06. Với mỗi finding, ghi rule, logical location, evidence, owner và next action. Đánh dấu trường hợp nào chưa đủ điều kiện vào baseline.

### Bài B — Baseline

Tạo baseline cho C0 với commit, tool version, ruleset hash, scope, logical fingerprint và disposition. Giải thích vì sao từng finding được thêm hoặc bị loại.

### Bài C — Waiver

Tạo một waiver cho một finding đã chứng minh đủ điều kiện. Ghi exact identity, justification, evidence, owner, approver, mitigation, expiry và review trigger.

### Bài D — Gate

Viết policy hoặc pseudocode để phân biệt PASS, FAIL, INCOMPLETE, REQUIRE_TRIAGE. Đảm bảo risk override được kiểm tra trước baseline exemption.

### Bài E — Negative tests

Chạy hoặc mô phỏng G-05, G-06, G-07, G-08 và G-11. Ghi kết quả mong đợi và kết quả quan sát. Nếu không có analyzer thật, dùng fixture/report giả lập có cấu trúc và đánh dấu rõ là simulated.

### Bài F — C1 review

Đối chiếu C1 với baseline C0. Xác định finding nào resolved candidate, unchanged, waived, duplicate, updated và new. Đưa ra gate decision cuối cùng.

### Bài G — Handover

Tạo evidence bundle và một quyết định rollout ngắn có owner, phạm vi, giới hạn, blocker và bước tiếp theo.

## 17. Gợi ý đáp án và tiêu chí chấm

| Bài | Đáp án/đầu ra đạt yêu cầu |
|---|---|
| A | F-01 có thể CONFIRMED_NOT_BUG; F-02 ban đầu UNDETERMINED; F-03 CONFIRMED_BUG khi source/sink đã xác minh; F-04 cần contract/path review; F-05 duplicate của F-02 nếu trace/root cause khớp; F-06 cần review exception semantics |
| B | Baseline có commit C0, scope complete, rule/config hash và logical identity; không tự đưa unknown hoặc critical risk vào danh sách miễn gate |
| C | Waiver chỉ cho exact F-02 sau khi caller ownership được chứng minh; có expiry, approver và review triggers |
| D | Provenance/completeness trước; risk override; exact waiver validity; baseline matching; policy cho new/updated; chỉ PASS nếu tất cả điều kiện thỏa |
| E | Finding mới cùng file không được waiver; waiver hết hạn không có hiệu lực; timeout/thiếu module trả INCOMPLETE; critical baseline vẫn escalates |
| F | F-03 và F-07 khiến gate FAIL nếu policy chặn SQL taint; F-02 chỉ waived đúng identity; F-04 cần verify trước khi đóng |
| G | Có raw report, log, source inventory, effective config, baseline, waiver, gate tests và quyết định rollout có người chịu trách nhiệm |

### 17.1. Thang đánh giá

Chấm mỗi tiêu chí 0–2 điểm:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Evidence | Không có | Có nhưng thiếu provenance | Đầy đủ, tái hiện được |
| Adjudication | Nhãn tùy tiện | Có lập luận một phần | Nhãn + evidence + owner |
| Baseline | Bao gồm mọi warning | Có lọc nhưng identity yếu | Chỉ finding đã review, identity rõ |
| Waiver | Rộng hoặc thiếu hạn | Có owner nhưng thiếu điều kiện | Exact match, approver, expiry, mitigation |
| Gate logic | Chỉ xét report | Có scope nhưng chưa xét completeness | PASS/FAIL/INCOMPLETE và risk override |
| Negative tests | Không có | Chỉ happy path | Kiểm tra scope loss, expiry, finding mới |
| Handover | Không có | Có report ngắn | Bundle, quyết định và trách nhiệm rõ |

Tổng tối đa 14 điểm. Mục tiêu đạt từ 11 điểm trở lên và **không có lỗi nghiêm trọng** ở waiver scope hoặc incomplete handling. Nếu gate cho phép scan partial thành PASS hoặc waiver rộng miễn finding mới, bài chưa đạt dù tổng điểm cao.

## 18. Lỗi thường gặp trong bài thực hành

1. Đưa toàn bộ finding C0 vào baseline mà không triage.
2. Gọi UNDETERMINED là false positive.
3. Dùng baseline để miễn SQL injection critical.
4. Gắn waiver vào rule ID hoặc file path thay vì logical finding.
5. Quên expiry hoặc không kiểm tra review trigger.
6. Chỉ test PASS, không test waiver hết hạn và scope loss.
7. Coi exit code 0 là scan complete.
8. Không so expected với observed source inventory.
9. Dùng suppression class-level dù class có finding khác.
10. Đóng finding chỉ vì nó biến mất sau khi exclude source.
11. Refresh baseline ngay sau tool upgrade mà không đối chiếu rule semantics.
12. Không giữ raw report và log.
13. Để người viết waiver tự phê duyệt rủi ro ngoài thẩm quyền.
14. Gộp duplicate làm mất liên kết tới finding gốc.

## 19. Checklist hoàn tất lab

- [ ] Có run manifest cho C0 và C1.
- [ ] Có command, log, exit code, report path và toolchain provenance.
- [ ] Expected và observed source inventory được đối chiếu.
- [ ] C0 scan được xác nhận complete.
- [ ] F-01 đến F-06 có adjudication hoặc trạng thái điều tra.
- [ ] Duplicate được liên kết, không đếm thành defect mới.
- [ ] Baseline chỉ có logical finding đã review và có owner.
- [ ] Critical risk không được baseline miễn tự động.
- [ ] Waiver có exact fingerprint/location, justification và evidence.
- [ ] Waiver có owner, approver, mitigation, expiry và review trigger.
- [ ] Finding mới cùng file/rule không được waiver cũ che.
- [ ] Gate phân biệt PASS, FAIL, INCOMPLETE và REQUIRE_TRIAGE.
- [ ] Risk override chạy trước baseline exemption.
- [ ] Có test waiver hết hạn, scan partial, thiếu module và commit mismatch.
- [ ] C1 được đối chiếu với C0 và có quyết định gate.
- [ ] Raw report, normalized report và config được lưu có provenance.
- [ ] Evidence đã redact secret.
- [ ] Quyết định rollout có owner, scope, giới hạn và bước tiếp theo.

## 20. Tổng kết

Bài lab đưa ba cơ chế thường bị trộn lẫn vào một quy trình có thể kiểm chứng. **Baseline** quản lý finding đã tồn tại tại một commit; **waiver** chấp thuận một rủi ro hoặc ngoại lệ cụ thể trong phạm vi và thời hạn xác định; **quality gate** quyết định thay đổi hiện tại có đáp ứng policy hay không. Chúng không thay thế nhau.

Baseline chỉ được tạo sau adjudication và phải có logical identity, provenance cùng owner. Waiver phải exact-match, có evidence, approver, mitigation, expiry và review trigger. Gate phải kiểm tra completeness và risk override trước khi miễn finding cũ. Một report rỗng, task bị skip hoặc rule timeout luôn cần được xem là chưa đủ bằng chứng.

Khi hoàn thành bài, bạn cần chứng minh bằng test rằng finding mới không bị waiver cũ che, waiver hết hạn không còn hiệu lực, finding critical không biến mất trong baseline và scan thiếu scope không thể trả PASS. Đó là tiêu chuẩn để ngoại lệ hẹp, baseline đã rà soát và cổng chất lượng trở thành một quy trình có thể review, tái hiện và duy trì.
