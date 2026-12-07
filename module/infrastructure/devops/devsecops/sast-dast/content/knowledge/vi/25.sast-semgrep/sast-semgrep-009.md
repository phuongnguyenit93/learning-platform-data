# Quản lý bỏ qua cảnh báo có lý do và kiểm tra lại ngoại lệ

Một nhóm Java/Spring bật Semgrep trong pull request. Rule phát hiện chuỗi truy vấn có dấu hỏi và báo SQL injection tại một lời gọi JDBC. Developer kiểm tra thấy giá trị đã được truyền qua tham số bind đúng cách, nhưng rule nội bộ chưa mô hình hóa wrapper. Để PR tiếp tục, developer thêm comment **nosemgrep** vào một dòng. CI xanh ngay lập tức. Vài tuần sau, một đồng nghiệp copy cách làm ấy sang một query khác, lần này input thật sự bị nối vào SQL text. Cảnh báo nguy hiểm bị bỏ qua mà không ai biết.

Đây là lý do **bỏ qua một cảnh báo (suppression/ignore) phải là một quyết định có bằng chứng, giới hạn rõ và được xem xét lại**. Suppression có thể là công cụ hữu ích để xử lý false positive hoặc ngoại lệ kỹ thuật tạm thời. Nhưng nếu chỉ thêm một comment để làm CI xanh, không có người chịu trách nhiệm và không có ngày xem lại, suppression sẽ biến thành một đường tắt che khuất lỗ hổng.

Trong module **DEVSECOPS_SAST_DAST**, người học cần phân biệt SAST và DAST, chọn kỹ thuật phù hợp để phát hiện điểm yếu trong mã nguồn và ứng dụng đang chạy, đọc và xác minh kết quả, xử lý false positives, đưa Semgrep/CodeQL/ZAP vào CI/CD. Bài thuộc chương **SAST với Semgrep**, tập trung vào việc **quản lý bỏ qua cảnh báo có lý do và kiểm tra lại ngoại lệ** trong quy trình SAST, đặc biệt với Semgrep.

> **Nguyên tắc:** suppression không xóa bằng chứng gốc, không tự sửa nguyên nhân, không chứng minh ứng dụng an toàn và không được tồn tại vô thời hạn mà không có owner. Hãy xác minh finding trước, chọn phạm vi bỏ qua nhỏ nhất, ghi lý do có thể kiểm tra, rồi đặt cơ chế tự nhắc/xem lại.

Các ví dụ dưới đây dùng mã giả hoặc fixture trong repository lab được phép. Tên rule, đường dẫn, ID finding và ngày hết hạn là giá trị minh họa; phải thay bằng dữ liệu thực của dự án. Cú pháp suppression có thể phụ thuộc ngôn ngữ và phiên bản Semgrep, vì vậy cần kiểm chứng bằng đúng engine/ruleset đã pin trong CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **false positive, accepted risk, not applicable, duplicate, fixed, not tested và analysis incomplete**.
2. Xác minh một finding Semgrep từ rule ID, vị trí, source/sink, code flow và ngữ cảnh framework.
3. Chọn hình thức xử lý phù hợp: sửa code, cải thiện rule, suppression hẹp, loại trừ file/rule có kiểm soát hoặc ngoại lệ policy có thời hạn.
4. Dùng **nosemgrep** có rule ID cụ thể ở đúng vị trí khi có căn cứ, đồng thời hiểu giới hạn của inline suppression.
5. Viết lý do, owner, issue reference, expiry và bằng chứng để reviewer độc lập có thể kiểm tra.
6. Phân biệt comment suppression với registry ngoại lệ và risk acceptance do người có thẩm quyền phê duyệt.
7. Thiết kế CI để kiểm tra metadata suppression, phát hiện ngoại lệ hết hạn và không biến lỗi scanner thành PASS.
8. Tái kiểm tra suppression khi source, rulepack, framework, Semgrep engine hoặc threat model thay đổi.
9. Theo dõi số lượng, tuổi, phạm vi và chất lượng của suppressions để ngăn nợ kỹ thuật bảo mật tăng âm thầm.
10. Xử lý yêu cầu bỏ qua cảnh báo một cách nhất quán, có thể kiểm toán và không làm mất các phát hiện mới.

## 2. Suppression là gì và không phải là gì?

### 2.1. Định nghĩa vận hành

**Suppression** là một chỉ dẫn hoặc quyết định khiến một finding cụ thể không xuất hiện trong một kết quả, không chặn một gate hoặc không được chuyển tiếp tới một bước triage nhất định. Với Semgrep, cách phổ biến là comment **nosemgrep** trong source code; ngoài ra tổ chức có thể dùng cấu hình loại trừ file/rule hoặc một lớp policy/triage ở phía sau scanner.

Suppression chỉ thay đổi **cách hệ thống xử lý/hiển thị finding**. Nó không tự:

- thay đổi hành vi runtime của ứng dụng;
- chứng minh source/sink an toàn;
- sửa một lỗi injection, XSS hoặc authorization;
- chứng minh CodeQL/ZAP cũng không phát hiện cùng vấn đề;
- xóa báo cáo raw đã được scanner tạo trước đó;
- phê duyệt một rủi ro còn tồn tại;
- xác nhận rằng đường code sẽ vẫn an toàn sau lần refactor kế tiếp.

### 2.2. Phân biệt các trạng thái thường bị gọi nhầm là “ignore”

| Trạng thái | Ý nghĩa | Bằng chứng cần |
| --- | --- | --- |
| **FALSE_POSITIVE** | Hypothesis của rule sai tại vị trí được xét | Code path, framework semantics, barrier và reviewer |
| **ACCEPTED_RISK** | Finding được xác nhận hoặc còn khả năng tồn tại, nhưng được duyệt chấp nhận có điều kiện | Risk owner, impact, controls, approval, expiry |
| **NOT_APPLICABLE** | Rule không áp dụng với asset/kiến trúc hoặc phạm vi xác định | Thiết kế, source/runtime scope và owner |
| **DUPLICATE** | Nhiều alert cùng một root cause đã được liên kết | Logical finding ID và các raw alert refs |
| **FIXED_PENDING_VERIFICATION** | Code/config đã sửa nhưng chưa retest đủ | Fix commit và kế hoạch verification |
| **VERIFIED_FIXED** | Biện pháp sửa được kiểm tra trên đúng revision/build | Code evidence, regression tests, scanner/runtime retest |
| **NOT_TESTED** | Đáng lẽ thuộc phạm vi nhưng chưa được kiểm tra | Lý do, owner và kế hoạch |
| **ANALYSIS_INCOMPLETE** | Scanner không hoàn thành hoặc coverage không hợp lệ | Execution logs, parse/extraction/scope errors |
| **SUPPRESSED** | Finding bị ẩn/loại khỏi một output hoặc gate theo cơ chế được ghi | Suppression reference, scope, rationale, review state |

**SUPPRESSED** là trạng thái xử lý, không phải kết luận bảo mật. Một false positive có thể được suppress; một accepted risk có thể được miễn chặn bởi policy nhưng vẫn phải xuất hiện trong danh sách rủi ro. Một scan incomplete không được chuyển thành false positive chỉ vì scanner không tạo alert.

### 2.3. Cây quyết định trước khi bỏ qua

```mermaid
flowchart TD
    A[Semgrep finding] --> B{Đã xác minh đúng source/revision/rule?}
    B -->|Không| C[INVALID / NEEDS_REVIEW]
    B -->|Có| D{Hypothesis có đúng tại code path?}
    D -->|Có| E{Có thể sửa nguyên nhân?}
    E -->|Có| F[FIX + regression test + rerun]
    E -->|Chưa thể| G[Risk review / compensating control / expiry]
    D -->|Không| H{Có bằng chứng false positive hoặc N/A?}
    H -->|Có| I[Suppression hẹp + rationale + owner]
    H -->|Không rõ| J[NEEDS_REVIEW, không suppress vội]
    I --> K[CI metadata validation + periodic review]
    G --> K
```

Nếu chưa biết alert có thật hay không, trạng thái đúng thường là **NEEDS_REVIEW**. Đừng biến “chưa đủ thời gian điều tra” thành “false positive”.

## 3. Xác minh finding Semgrep trước khi thêm suppression

### 3.1. Đọc finding gốc

Trước khi chỉnh source, lấy ít nhất:

- **Rule ID** và rule message;
- severity/metadata do rule khai báo;
- file, dòng và vùng code được báo;
- source/sink hoặc pattern liên quan;
- code flow/taint trace nếu rule hỗ trợ;
- engine version, ruleset/config và source commit;
- scan status, parse errors, file exclusions và coverage;
- finding fingerprint/identifier nếu có;
- trạng thái triage trước đây và các suppression hiện hành.

Một alert trên **queryForList** không tự chứng minh SQL injection; cần biết SQL text được xây thế nào và input đi vào tham số bind hay statement text. Ngược lại, tên hàm **safeQuery**, comment “sanitized” hoặc test chỉ kiểm tra status 200 cũng không chứng minh an toàn.

### 3.2. Kiểm tra source, transform và sink

Với một finding taint:

1. Xác định **source**: dữ liệu đến từ request, queue, file, environment hay nguồn tin cậy?
2. Theo dõi transform: validation, normalization, encoding, parameter binding hoặc wrapper nào được áp dụng?
3. Xác định **sink**: SQL execution, HTML/DOM output, file path, shell command, URL redirect hoặc API quyền cao.
4. Xem barrier nằm ở đâu và có được áp dụng cho mọi đường gọi không.
5. Xác minh framework/driver semantics trong đúng version.
6. Kiểm tra callsites khác dùng chung helper hoặc cùng dữ liệu.
7. Xem test hiện có có thật sự chứng minh invariant hay chỉ đi qua nhánh khác.

Ví dụ SQL:

```java
// Giá trị đầu vào được bind như một value.
String sql = "SELECT id, name FROM catalog WHERE item_id = ?";
return jdbcTemplate.query(sql, rowMapper, itemId);
```

Nếu một rule nội bộ chỉ tìm chuỗi **query(...)** gần input và không mô hình hóa overload bind parameters, nó có thể báo sai. Reviewer phải kiểm tra **signature thực, overload, driver và việc SQL text có bị nối input trước khi gọi hay không**. Nếu itemId bị đưa vào SQL string trước đó, comment suppression sẽ che một lỗi thật.

### 3.3. Phân biệt code evidence với runtime evidence

SAST có thể cho thấy pattern hoặc taint path trong source. DAST có thể kiểm tra hành vi của app đang chạy, nhưng chỉ khi đúng artifact, session, role, route và fixture.

Ví dụ:

- Semgrep báo SQL injection; ZAP không báo nhưng ZAP không đăng nhập được. Đây là **DAST coverage gap**, không phải bằng chứng false positive.
- Semgrep báo một wrapper bind query; code review xác nhận parameter binding và integration test kiểm tra lời gọi driver. Đây là bằng chứng tốt hơn để bác bỏ hypothesis tại sink đó.
- Semgrep không báo sau khi module bị exclude. Không thể gọi là fixed hoặc false positive; đây là **coverage regression**.

### 3.4. Kiểm tra kết quả lặp lại trước khi suppress

Chạy lại cùng scanner version, rulepack, config và source revision khi có thể. Ghi:

```text
Finding: F-SEM-042
Source commit: <full-commit-sha>
Semgrep engine: <captured-version>
Ruleset/config digest: <actual-digest>
Rule ID: company.java.sql-query-pattern
Location: src/main/java/.../CatalogRepository.java
Raw report: <restricted-artifact-reference>
Execution/analysis validity: VALID
Reviewer: <reviewer-reference>
```

Các giá trị trong khối là placeholder, không phải kết quả quét thực. Nếu finding không tái hiện do version/config khác, cần phân biệt **rule drift** với false positive. Không suppress dựa trên một log cũ mà không biết commit và rule ID.

## 4. Chọn mức suppression nhỏ nhất

### 4.1. Thứ tự ưu tiên

Một thứ tự xử lý thường hữu ích:

1. **Sửa code** nếu có điểm yếu thật.
2. **Sửa hoặc tinh chỉnh rule** nếu rule thiếu model/framework semantics và false positives có tính hệ thống.
3. **Suppress một finding cụ thể** nếu đã xác minh false positive tại một vị trí và chưa thể cải thiện rule ngay.
4. **Loại trừ rule/file/path** chỉ khi phạm vi không áp dụng đã được chứng minh, hẹp và được duyệt.
5. **Accepted-risk exception** nếu rủi ro còn tồn tại nhưng được người có thẩm quyền chấp nhận theo policy.

Không nên dùng global ignore vì một finding đơn lẻ. Nếu một rule liên tục báo sai trên nhiều callsites, cần xem lại rule, test corpus và model framework thay vì thêm hàng chục inline comments.

### 4.2. Các phạm vi suppression

| Phạm vi | Ví dụ cơ chế | Rủi ro | Khi cân nhắc |
| --- | --- | --- | --- |
| **Finding/line cụ thể** | Inline nosemgrep có rule ID | Thấp hơn nếu vị trí và rule ID chính xác | False positive cục bộ đã xác minh |
| **Một rule trong một file/path** | Rule-specific path filtering theo config hỗ trợ | Có thể bỏ sót findings tương lai cùng rule trong file | File/đoạn được chứng minh không áp dụng |
| **File khỏi scan** | Semgrep ignore file hoặc exclusion được cấu hình | Mọi rule có thể mất coverage trên file | Generated/vendor code hoặc asset có lý do rõ |
| **Rule khỏi một scope** | Config chỉ định rule/path scope phù hợp phiên bản | Toàn bộ loại phát hiện có thể biến mất trong vùng đó | Rule không phù hợp với một thành phần cụ thể |
| **Tắt rule toàn tổ chức** | Policy/ruleset global | Rủi ro rất cao, ảnh hưởng mọi repo | Chỉ sau review cấp cao và có control thay thế |
| **Risk acceptance** | Exception trong policy gate | Rủi ro vẫn còn và cần giám sát | Có approver, expiry, compensating controls |

Tên file/cú pháp cấu hình cụ thể có thể khác theo Semgrep engine và cách quản lý ruleset. Cần xác minh bằng **đúng version và test**. Dù cú pháp nào, phải ghi **đường dẫn/rule/commit/scope** bị ảnh hưởng để reviewer hiểu coverage đã mất ở đâu.

### 4.3. Inline suppression có rule ID cụ thể

Semgrep hỗ trợ comment suppression theo ngôn ngữ. Dạng thường gặp là comment **nosemgrep** trên dòng có finding; có thể gắn rule ID để giới hạn kết quả bị suppress. Ví dụ minh họa:

```java
// Một rule nội bộ báo pattern rộng, nhưng reviewer xác minh đây là bind API.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat
```

Với Python:

```python
# Query dùng placeholder và truyền giá trị riêng qua DB-API.
cursor.execute(
    "SELECT id FROM catalog WHERE item_id = %s",
    (item_id,),
)  # nosemgrep: company.python.sql-string-format
```

Hai rule ID trên là **ví dụ giả**. Dùng chính xác ID từ finding thực tế. Không copy comment sang một dòng khác chỉ vì code đã được format lại; sau khi thay đổi vị trí, kiểm tra scanner có còn suppress đúng finding hay không.

**Ưu tiên rule-specific suppression** hơn comment chung không có rule ID. Comment chung có thể ảnh hưởng nhiều rule cùng báo trên dòng đó. Nếu một dòng có nhiều finding độc lập, cần đánh giá từng rule và từng hypothesis riêng.

### 4.4. Phạm vi comment phải được kiểm tra bằng đúng engine

Vị trí Semgrep ghi nhận finding và vị trí comment có thể quan trọng, nhất là với pattern nhiều dòng hoặc taint flow. Không suy đoán comment ở đầu file, đầu hàm hay một dòng bất kỳ sẽ suppress đúng alert.

Quy trình:

1. Lấy line/range từ report của đúng Semgrep version.
2. Thêm comment có rule ID đúng tại vị trí theo cú pháp ngôn ngữ.
3. Chạy lại scanner trên fixture/revision trong lab.
4. Kiểm tra finding mục tiêu được xử lý như dự kiến.
5. Kiểm tra **các findings khác trên cùng dòng/file vẫn còn**.
6. Lưu raw report trước/sau và reviewer decision.

Không dùng suppression để “thử xem scanner có nghe lời không” trên code nguy hiểm đang chạy thật. Tạo fixture riêng hoặc nhánh test được kiểm soát.

### 4.5. Khi nào nên sửa rule thay vì thêm suppression?

Nếu cùng một wrapper bind query tạo false positives ở nhiều file, giải pháp bền hơn có thể là:

- thêm model/sanitizer semantics phù hợp cho rule taint;
- thu hẹp pattern để nhận diện sink đúng;
- thêm positive và negative fixtures;
- cải thiện message/remediation để developer hiểu finding;
- thay query/rulepack nếu logic cũ không còn phù hợp framework.

**Một suppression xử lý một finding; một rule correction có thể xử lý nguyên nhân của nhiều findings.** Tuy vậy, thay đổi rule ảnh hưởng phạm vi rộng nên cần review, test corpus và versioning. Không tự chỉnh rule để bỏ một alert thật.

## 5. Viết lý do, owner và thời hạn xem lại

### 5.1. Một suppression cần trả lời năm câu hỏi

| Trường thông tin | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Finding/rule** | Bỏ qua alert nào? | Rule ID và finding reference |
| **Rationale** | Vì sao hypothesis sai hoặc không áp dụng? | JDBC bind API truyền value riêng |
| **Evidence** | Người review kiểm tra gì? | Signature/driver, code path, test run |
| **Owner** | Ai chịu trách nhiệm nếu ngữ cảnh thay đổi? | Team/service owner |
| **Review/expiry** | Khi nào phải xem lại? | Ngày hết hạn hoặc ngày review tiếp theo |

Một comment chỉ ghi “false positive” không trả lời được câu hỏi thứ hai và thứ ba. Một ticket ID không có nội dung hoặc không còn truy cập được cũng không phải bằng chứng đầy đủ.

### 5.2. Comment source cần ngắn, lý do có thể đọc được

Ví dụ minh họa:

```java
// Reviewed: query uses a fixed SQL template and JDBC bind arguments.
// Evidence: test SEC-TEST-118 and review SEC-042.
// Owner: orders-api. Review by: 2027-03-01.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat
```

Comment suppression mà Semgrep nhận diện là phần **nosemgrep** theo cú pháp được hỗ trợ. Những dòng “Reviewed/Evidence/Owner/Review by” là **metadata cho con người**, không được mặc định Semgrep hiểu hoặc tự kiểm tra expiry. Muốn enforce chúng, cần custom linter/registry/CI validator riêng.

Không đưa token, thông tin khách hàng, query production có dữ liệu nhạy cảm hoặc URL nội bộ nhạy cảm vào comment. Dùng reference tới issue/evidence có quyền truy cập phù hợp.

### 5.3. Không dùng rationale chung cho mọi rule

Những lý do sau **không đủ**:

- “Semgrep báo sai.”
- “Code cũ.”
- “Chạy production lâu rồi không có incident.”
- “Team đã test.”
- “Không có thời gian sửa.”
- “Rule làm CI đỏ.”
- “ZAP không tìm thấy.”

Lý do có thể kiểm tra phải nêu **hypothesis cụ thể và bằng chứng bác bỏ/giảm rủi ro**. Ví dụ “input được bind ở tham số thứ ba của JDBC API này; SQL text không phụ thuộc input; integration test SEC-TEST-118 kiểm tra invocation” có thể review độc lập.

### 5.4. Owner và reviewer không nhất thiết là cùng người

Developer đề nghị suppression có thể cung cấp context. Nhưng với finding quan trọng, reviewer nên độc lập xác minh:

- code path/driver/framework semantics;
- mức ảnh hưởng nếu hypothesis vẫn đúng;
- suppression có đúng rule và đúng dòng không;
- evidence test có chạy trên code revision tương ứng không;
- các callsites khác có cùng điều kiện không;
- thời hạn và điều kiện mở lại.

Trong repo nhỏ, một người có thể kiêm vai nhưng cần ghi rõ. Với rủi ro cao, áp dụng **four-eyes review** hoặc luồng phê duyệt của security owner.

## 6. Registry ngoại lệ có cấu trúc

### 6.1. Vì sao cần registry bên cạnh inline comment?

Inline comment thuận tiện vì nằm gần code. Nhưng khó trả lời toàn hệ thống:

- Có bao nhiêu suppression đang hoạt động?
- Suppression nào đã quá hạn?
- Rule nào có tỷ lệ false positives cao?
- Team nào sở hữu finding?
- Suppression có còn áp dụng sau refactor?
- Finding nào là accepted risk chứ không phải false positive?

Một **registry có cấu trúc** giúp tổng hợp, kiểm tra và lập lịch review. Nó không thay thế raw report và cũng không phải tính năng Semgrep tự động cung cấp trong mọi cách triển khai; đây là một lớp governance do tổ chức thiết kế.

### 6.2. Mẫu registry false-positive suppression

```yaml
schema_version: "semgrep-suppression-registry-v1"
entries:
  - suppression_id: "SUP-SEM-0042"
    disposition: "FALSE_POSITIVE"
    tool: "semgrep"
    rule_id: "company.java.sql-query-concat"
    repository: "orders-api"
    path: "src/main/java/com/example/CatalogRepository.java"
    finding_ref: "F-SEM-042"
    fingerprint_ref: "<tool-fingerprint-if-available>"
    rationale: "SQL template is fixed; user value is passed through the JDBC bind API."
    evidence_refs:
      - "SEC-TEST-118"
      - "SEC-REVIEW-042"
    owner: "orders-api-team"
    reviewer: "security-reviewer-reference"
    created_at: "2026-12-07"
    expires_at: "2027-03-01"
    review_trigger:
      - "JDBC driver or framework upgrade"
      - "query helper implementation changes"
      - "Semgrep rule semantics change"
    status: "ACTIVE"
```

Các giá trị là ví dụ. Registry thật cần xác thực schema, timezone/ngày tháng, danh tính owner/reviewer, references có thể truy cập và nguồn approval đáng tin. Fingerprint có thể không ổn định qua refactor; không dùng fingerprint làm định danh duy nhất nếu tool không cam kết tính ổn định.

### 6.3. Mẫu accepted-risk exception khác false positive

```yaml
schema_version: "security-risk-exception-v1"
exceptions:
  - exception_id: "RISK-EX-0021"
    disposition: "ACCEPTED_RISK"
    finding_ref: "F-SEM-088"
    rule_id: "company.java.legacy-crypto"
    repository: "orders-api"
    affected_scope: "legacy export path"
    rationale: "Migration is scheduled; current exposure is constrained by an approved compensating control."
    risk_owner: "service-owner-reference"
    approver: "authorized-security-risk-approver"
    compensating_control_ref: "CONTROL-019"
    approved_at: "2026-12-07"
    expires_at: "2027-01-31"
    remediation_ticket: "SEC-PLAN-088"
    status: "ACTIVE"
```

Đây là **mẫu hồ sơ giả định**, không phải một approval thực. Accepted risk có nghĩa **finding vẫn tồn tại hoặc chưa được bác bỏ**; ngoại lệ chỉ cho phép một hành động trong điều kiện đã duyệt. Không nên gắn inline false-positive suppression để làm biến mất một risk finding khỏi inventory.

### 6.4. Trường dữ liệu tối thiểu và validation

Một registry hữu ích nên kiểm tra:

- suppression ID/exception ID duy nhất;
- tool và rule ID tồn tại trong inventory hoặc được đánh dấu retired;
- repo/path/scope hợp lệ;
- finding reference có thể truy xuất;
- disposition thuộc enum đã định nghĩa;
- rationale không rỗng và không phải cụm từ chung;
- owner và reviewer/approver có danh tính hợp lệ;
- ngày tạo, expiry và trạng thái phù hợp;
- evidence references còn truy cập được theo quyền;
- status không được sửa trực tiếp bởi một PR không có quyền.

Một trường expiry có định dạng đúng chưa đủ. Validator cần so sánh với **thời gian hiện tại theo UTC**, kiểm tra trạng thái exception và đảm bảo pipeline thực sự dùng kết quả validator trong gate.

### 6.5. Semgrep không tự enforce mọi metadata của tổ chức

Semgrep có thể nhận biết comment suppression theo cú pháp hỗ trợ, nhưng các khái niệm như **owner, issue, reviewer, expiry, risk acceptance, periodic review** là yêu cầu governance. Không được nói rằng chỉ cần thêm ngày hết hạn vào comment thì Semgrep tự động làm finding hiện lại vào ngày đó.

Nếu tổ chức cần expiry tự động:

1. Lưu suppression metadata trong registry hoặc format có schema.
2. Tạo validator kiểm tra ngày và scope.
3. Liên kết registry entry với finding/path/rule.
4. Cho CI thất bại hoặc chuyển NEEDS_REVIEW khi entry hết hạn.
5. Lưu output của validator và quyết định gate.
6. Có job định kỳ phát hiện entries sắp hết hạn dù repo không có commit mới.

## 7. Kiểm tra lại ngoại lệ: expiry và các trigger

### 7.1. Expiry không phải một ngày trang trí

Một suppression có thể hợp lệ khi được tạo nhưng mất hiệu lực sau:

- refactor hoặc đổi callsite;
- nâng Java/Spring/JDBC driver;
- thay wrapper, ORM hoặc sanitizer;
- thay query/rulepack hoặc Semgrep engine;
- thay đổi API/business flow làm source trở nên không tin cậy;
- chuyển endpoint từ internal sang public;
- thêm role/tenant mới;
- đổi deployment/config khiến barrier không còn áp dụng;
- evidence test bị xóa hoặc không còn phản ánh code.

Expiry là **mốc bắt buộc xem lại**, không tự động chứng minh finding đã trở thành true positive. Khi đến hạn, chuyển sang trạng thái **REVIEW_DUE/EXPIRED_PENDING_REVIEW** và yêu cầu owner tái xác minh.

### 7.2. Chọn thời hạn theo mức rủi ro

| Loại quyết định | Thời hạn tham khảo | Lý do |
| --- | --- | --- |
| False positive hẹp, rule ổn định, evidence rõ | Một chu kỳ review dài hơn theo policy | Vẫn cần xem khi framework/rule thay đổi |
| False positive do rule chưa model wrapper | Ngắn hơn, gắn kế hoạch cải thiện rule | Có thể được giải quyết khi model mới có |
| Accepted risk với control bù | Theo remediation plan/approval | Rủi ro vẫn còn, cần expiry nghiêm |
| Tạm miễn do scanner outage | Chỉ qua cửa sổ incident/khôi phục được duyệt | Không biến outage thành suppression lâu dài |
| Not applicable do kiến trúc | Xem lại khi kiến trúc hoặc exposure đổi | Điều kiện áp dụng có thể thay đổi |

Các khoảng thời gian là do tổ chức quyết định; không có một con số chung phù hợp mọi repository. **High-impact/critical risk** thường cần thời hạn và review chặt hơn.

### 7.3. Trigger-based review quan trọng không kém ngày hết hạn

Một registry entry nên nêu sự kiện buộc review sớm:

| Trigger | Việc cần xác minh |
| --- | --- |
| Rule ID/logic thay đổi | Hypothesis mới có còn bị suppress nhầm? |
| Semgrep engine update | Comment syntax/line mapping/taint behavior có đổi? |
| Framework/driver update | Semantics bind/encoding/sanitizer còn đúng? |
| File hoặc function refactor | Suppression còn ở đúng finding hay che callsite khác? |
| Public exposure/role changes | Source có trở nên attacker-controlled hoặc dễ tới hơn? |
| Regression test fail | Barrier/invariant có bị phá? |
| Owner thay đổi | Có người tiếp nhận trách nhiệm và evidence? |
| Evidence reference hết hạn | Có test/review mới thay thế? |

### 7.4. Quy trình review khi sắp hết hạn

```mermaid
flowchart TD
    A[Registry job finds review due] --> B[Notify owner and reviewer]
    B --> C[Reproduce current finding on current commit/rules]
    C --> D{Original rationale still valid?}
    D -->|Yes| E[Renew narrowly with new evidence and approval]
    D -->|No| F{Finding is real?}
    F -->|Yes| G[Remove suppression, fix or risk review]
    F -->|Unknown| H[NEEDS_REVIEW / keep gate conservative]
    E --> I[Record next expiry and audit event]
    G --> I
    H --> I
```

Không gia hạn tự động chỉ vì owner chưa trả lời. Nếu không đủ người review, cần escalation theo risk policy; **thiếu người không phải bằng chứng false positive**.

### 7.5. Không xóa lịch sử khi renew hoặc revoke

Mỗi lần gia hạn, thu hồi hoặc chuyển disposition nên tạo một event:

```text
suppression_id: SUP-SEM-0042
event: RENEWED
previous_expiry: 2027-03-01
new_expiry: 2027-06-01
reviewer: <verified-reviewer>
reason: <new-code-and-test-evidence>
source_commit: <current-commit>
recorded_at_utc: <timestamp>
```

Tương tự, khi revoke cần lưu **ai, khi nào, vì sao**, không xóa entry cũ để dashboard trông như chưa từng có ngoại lệ. Audit trail giúp biết một suppression đã che finding trong thời gian nào và điều kiện nào thay đổi.

## 8. Tích hợp kiểm tra suppression vào CI/CD

### 8.1. Bốn bước độc lập

Một pipeline nên tách:

1. **Scan:** chạy Semgrep với engine/ruleset đã pin và lưu raw output/status.
2. **Inventory:** thu thập các inline suppressions, file/rule exclusions và registry entries.
3. **Validate:** kiểm tra rule ID, rationale, owner, expiry, scope, approval và bằng chứng theo policy.
4. **Gate:** đánh giá findings chưa suppress, suppressions không hợp lệ/hết hạn, accepted risks và scan validity.

Không gộp tất cả thành một câu “Semgrep passed”. Scanner có thể chạy thành công trong khi registry validator thất bại; ngược lại, registry hợp lệ nhưng scanner không phân tích đúng commit. **Cả hai đều cần được biểu diễn riêng.**

### 8.2. Những điều CI nên kiểm tra

| Kiểm tra | Điều kiện đạt | Khi không đạt |
| --- | --- | --- |
| Inline comment có rule ID | Suppression nhắm đúng rule, không dùng comment chung ngoài policy | NEEDS_REVIEW/BLOCK |
| Rationale | Có giải thích cụ thể, không chỉ “false positive” | BLOCK metadata validation |
| Owner | Team/person tồn tại và có trách nhiệm | Unowned suppression |
| Finding reference | Có raw finding hoặc registry evidence tương ứng | Orphan suppression |
| Scope | Repo/path/rule/line nằm trong phạm vi đã duyệt | BLOCK hoặc review |
| Expiry | Chưa hết hạn và đúng định dạng/thời gian | EXPIRED_PENDING_REVIEW |
| Approval | Có reviewer/approver hợp lệ theo disposition | Approval missing |
| Global exclusions | Thay đổi có owner, rationale, review và diff rõ | BLOCK unauthorized scope change |
| Scan validity | Đúng commit, ruleset, parse/coverage hợp lệ | ANALYSIS_INCOMPLETE |
| Raw evidence | Report/status được lưu theo classification | EVIDENCE_INCOMPLETE |

### 8.3. Pseudocode của suppression validator

Đây là **pseudocode**, không phải script có sẵn của Semgrep:

```text
for each suppression in source_inventory:
    require suppression.rule_id
    require suppression.rationale
    require suppression.owner
    require suppression.finding_or_review_reference
    require suppression.scope_is_narrow
    require suppression.expiry_or_review_date

    if suppression.expired:
        emit EXPIRED_PENDING_REVIEW
    if suppression.has_no_registered_evidence:
        emit ORPHAN_SUPPRESSION
    if suppression.is_global_or_file_wide:
        require elevated_approval

for each registry_exception:
    validate_schema_and_identity()
    validate_approval_source()
    validate_scope_and_expiry()
    validate_evidence_references()

if scanner_invalid or required_evidence_missing:
    gate = INCOMPLETE
else if invalid_or_expired_suppressions violate_policy:
    gate = BLOCK or NEEDS_REVIEW
else:
    evaluate_unsuppressed_findings_against_security_policy()
```

Để làm việc đáng tin, inventory phải nhận diện comment theo **ngôn ngữ/cú pháp**, không chỉ tìm chuỗi văn bản trong mọi file. Một chuỗi “nosemgrep” trong tài liệu hoặc test string không nhất thiết là suppression thực. Tương tự, validator cần kiểm tra những cách loại trừ file/rule khác, không chỉ inline comments.

### 8.4. Ví dụ cấu hình policy nội bộ

```yaml
schema_version: "suppression-policy-v1"
policy_id: "semgrep-suppression-governance"
inline:
  require_rule_specific_nosemgrep: true
  require_rationale: true
  require_owner: true
  require_finding_reference: true
  require_review_date: true
  forbid_bare_nosemgrep: true
scope:
  global_rule_disable_requires: "security-owner-approval"
  repository_wide_exclusion_requires: "security-and-service-owner"
expiry:
  expired_status: "EXPIRED_PENDING_REVIEW"
  auto_renew: false
accepted_risk:
  approval_source: "trusted-risk-workflow"
  require_expiry: true
  require_compensating_control: true
scan:
  invalid_analysis_status: "INCOMPLETE"
  preserve_raw_reports: true
```

Đây là **schema minh họa do tổ chức định nghĩa**, không phải cấu hình native Semgrep. Cần có parser/schema validator và test policy thực; chỉ tạo một YAML có các trường trên không tự enforce bất cứ điều gì.

### 8.5. Ví dụ workflow CI theo thứ tự

```yaml
# Pseudocode cho một CI platform; tên script chỉ là placeholder.
steps:
  - name: Capture source and scanner provenance
    run: ./ci/capture-sast-context.sh
  - name: Run Semgrep and preserve raw report
    run: ./ci/run-semgrep.sh
  - name: Inventory inline and config suppressions
    run: ./ci/inventory-suppressions.sh
  - name: Validate rationale, owner, scope and expiry
    run: ./ci/validate-suppressions.sh
  - name: Validate scan health and report completeness
    run: ./ci/validate-semgrep-run.sh
  - name: Evaluate findings and approved exceptions
    run: ./ci/evaluate-sast-policy.sh
  - name: Publish protected evidence and sanitized summary
    run: ./ci/publish-sast-evidence.sh
```

Các đường dẫn script là placeholder. Trong nền tảng thật, bước inventory/validator/publish phù hợp cần chạy theo cơ chế **always/finally** để thu diagnostic khi scanner fail. Tuy nhiên, không dùng continue-on-error để biến failure thành PASS. Nếu runner bị kill, trạng thái phải là UNKNOWN/CANCELLED hoặc INCOMPLETE theo khả năng control plane.

### 8.6. Kiểm soát thay đổi exclusions

Mỗi thay đổi vào **.semgrepignore**, CLI excludes hoặc rule-specific path configuration nên được xem như **thay đổi coverage**, không chỉ là chỉnh format:

- diff các file/module bị loại trước và sau;
- yêu cầu lý do theo loại generated/vendor/test artifact;
- kiểm tra module có chứa security-critical code không;
- ghi owner và thời hạn review nếu là ngoại lệ tạm;
- chạy đối chứng để phát hiện việc vô tình loại cả source files;
- lưu policy version và approval.

Không loại cả thư mục source, controllers hoặc security chỉ vì một file có false positive. Một exclusion lớn có thể khiến mọi rule im lặng trong phần quan trọng nhất.

## 9. Kiểm thử để chứng minh suppression không che finding mới

### 9.1. Suppression phải có positive và negative controls

Giả sử một rule nội bộ báo nhầm lời gọi JDBC bind API. Bộ test cần ít nhất:

| Fixture | Mục đích | Kỳ vọng |
| --- | --- | --- |
| Safe bind call có suppression cụ thể | Kiểm tra ngoại lệ cục bộ | Finding dự kiến được suppress theo policy |
| Safe bind call không có suppression | Đánh giá rule có false positive hệ thống không | Kết quả được ghi để cân nhắc sửa rule |
| Unsafe SQL concatenation không suppression | Chứng minh rule vẫn phát hiện | Finding vẫn xuất hiện |
| Unsafe callsite khác cùng file | Đảm bảo suppression không che cả file | Finding thứ hai vẫn xuất hiện |
| Safe callsite khác rule | Đảm bảo chỉ rule ID đã chỉ định bị suppress | Rule khác vẫn hoạt động |
| Refactor vị trí/line | Kiểm tra suppression không lệch mục tiêu | Validator/retest yêu cầu review |

**Không chỉ kiểm tra rằng alert đã biến mất.** Cần chứng minh scanner vẫn phát hiện một mẫu nguy hiểm tương tự ở vị trí không được suppress.

### 9.2. Ví dụ fixture SQL an toàn và nguy hiểm

Mã dưới đây minh họa logic kiểm thử, không phải code production:

```java
// Safe fixture: SQL template cố định, value được bind.
String safeSql = "SELECT id FROM catalog WHERE item_id = ?";
jdbcTemplate.query(safeSql, rowMapper, itemId);

// Unsafe fixture: dữ liệu không tin cậy nối vào statement text.
String unsafeSql =
    "SELECT id FROM catalog WHERE item_id = '" + requestItemId + "'";
jdbcTemplate.query(unsafeSql, rowMapper);
```

Nếu rule báo nhầm safe fixture nhưng bắt đúng unsafe fixture, có thể cân nhắc **suppression hẹp cho safe callsite** trong khi cải thiện rule. Nếu comment ở safe fixture khiến unsafe fixture cùng rule cũng biến mất, phạm vi suppression quá rộng hoặc config có lỗi; không được rollout.

### 9.3. Kiểm tra rule-specific suppression

Ví dụ minh họa với comment Java:

```java
// Chỉ rule giả định này được nhắm tới ở dòng bind call.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat

// Một rule khác hoặc một callsite nguy hiểm khác vẫn phải được đánh giá.
String raw = "SELECT * FROM catalog WHERE name = '" + requestName + "'";
statement.executeQuery(raw);
```

Tên rule là giả. Khi kiểm thử, so sánh raw report và kết quả sau suppression để xác nhận **đúng rule ID, đúng finding và đúng phạm vi** bị ảnh hưởng. Nếu engine/rule version thay đổi, lặp lại test thay vì tin comment vẫn có hiệu lực giống cũ.

### 9.4. Unit test cho registry validator

Các ca tối thiểu:

- entry có rationale, owner, evidence và expiry hợp lệ;
- thiếu rule ID hoặc rationale;
- owner không còn tồn tại;
- expiry trong quá khứ;
- entry tham chiếu finding không tồn tại;
- entry dùng sai repo/path;
- global exclusion không có approval;
- accepted-risk thiếu approver hoặc compensating control;
- false-positive suppression bị nhầm thành accepted risk;
- source có comment suppression nhưng registry không có entry;
- registry entry tồn tại nhưng inline comment đã bị xóa;
- exception được renew nhưng audit event cũ bị ghi đè.

Validator phải **fail closed về quyết định**, nhưng vẫn cho phép thu log và evidence an toàn. Một lỗi parse registry không được biến thành “không có suppressions”.

### 9.5. Test sau cập nhật Semgrep

Sau khi đổi engine/rulepack:

1. Chạy corpus không có suppression để biết rule behavior cơ bản.
2. Chạy corpus có suppression để kiểm tra comment semantics.
3. Chạy validator để kiểm tra metadata/expiry.
4. So sánh findings, rule IDs, source/sink và fingerprints.
5. Kiểm tra negative controls không bị che.
6. Đối chiếu coverage và parse/execution status.
7. Review các suppression mới bị orphan hoặc finding đã biến mất.

Một finding không còn xuất hiện có thể do **đã sửa, rule thay đổi, module bị exclude hoặc suppression mới**. Chỉ trạng thái đầu tiên được xác minh bằng fix evidence mới có thể thành VERIFIED_FIXED.

## 10. Quy trình review một yêu cầu suppression trong pull request

### 10.1. Quy trình dành cho developer

1. Đọc finding và rule ID; kiểm tra source/sink.
2. Tạo test nhỏ hoặc dùng test hiện có để xác minh semantics.
3. Nếu điểm yếu thật, sửa code và viết regression test.
4. Nếu rule sai, đề xuất cải thiện rule với positive/negative fixtures.
5. Nếu false positive cục bộ, tạo yêu cầu suppression **có rule ID và rationale**.
6. Gắn owner, finding/evidence reference, ngày xem lại.
7. Chờ reviewer/approval theo policy trước khi merge.
8. Sau merge, kiểm tra CI validator và cập nhật registry có audit trail.

### 10.2. Quy trình dành cho reviewer

- Xác minh raw finding đến từ đúng commit/ruleset.
- Kiểm tra source→sink và framework/driver semantics.
- Xem lý do có thể được tái lập bởi người khác không.
- Xác định suppression có che nhiều findings hoặc rules khác không.
- Xác minh test evidence và negative control.
- Phân biệt false positive với accepted risk.
- Kiểm tra owner, expiry, approval và review triggers.
- Chấp thuận, từ chối hoặc yêu cầu thêm evidence; ghi decision event.

### 10.3. Mẫu nội dung pull request

```markdown
## Suppression request

- Finding ID:
- Semgrep rule ID:
- Source commit / scanner version:
- File and location:
- Disposition: FALSE_POSITIVE / NOT_APPLICABLE / ACCEPTED_RISK
- Rationale:
- Source/sink and barrier evidence:
- Test references:
- Scope of suppression:
- Owner:
- Reviewer / approver:
- Expiry / next review date:
- Trigger-based review conditions:
- Related rule improvement issue:

## Validation

- [ ] Raw finding preserved
- [ ] Suppression targets only the intended rule/finding
- [ ] Similar unsafe fixture still triggers
- [ ] No unintended file/rule exclusions
- [ ] CI suppression validator passes
- [ ] Registry/audit event updated
```

Không yêu cầu mọi low-risk finding có một hồ sơ dài như critical issue. Nhưng **trường tối thiểu và độ sâu review phải tương ứng rủi ro**, tránh biến mẫu thành thủ tục hình thức mà không kiểm tra code.

### 10.4. Mẫu comment inline ngắn

```java
// Rationale: SQL template is fixed; itemId is a JDBC bind value.
// Evidence: SEC-TEST-118; review: SEC-042.
// Owner: orders-api-team; review by: 2027-03-01.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat
```

Chỉ comment **nosemgrep** theo cú pháp scanner nhận diện mới là chỉ dẫn suppression. Các dòng rationale/evidence/owner là tài liệu cho người đọc; Semgrep không tự hiểu ngày review hoặc kiểm tra issue. Nếu cần enforce metadata, dùng registry/validator đã mô tả.

## 11. Những tình huống cần xử lý khác nhau

### 11.1. False positive cục bộ

**Tình huống:** rule báo injection tại một lời gọi bind API. Code review và integration test xác nhận SQL template cố định, value được truyền qua bind parameter. Các callsites khác vẫn cần kiểm tra.

**Xử lý:** ghi rule ID cụ thể, rationale, test reference, owner và ngày review; dùng inline suppression nhỏ nhất nếu rule chưa được sửa. Đồng thời tạo issue cải thiện rule nếu pattern lặp lại.

### 11.2. Accepted risk: lỗi thật nhưng chưa thể sửa ngay

**Tình huống:** finding đã xác nhận, nhưng migration lớn chưa thể hoàn thành trước release. Owner đưa ra một control bù tạm thời và người có thẩm quyền chấp nhận trong phạm vi hẹp.

**Xử lý:** giữ finding ở inventory; tạo risk exception riêng có impact, scope, approver, control bù, expiry và remediation ticket. Gate chỉ cho phép hành động cụ thể trong thời hạn duyệt. Không gắn nhãn false positive và không xóa raw alert.

### 11.3. Not applicable do code generated hoặc vendor

**Tình huống:** một thư mục generated code được tái tạo từ schema; sửa trực tiếp không bền vững. Nhóm muốn exclude cả thư mục.

**Xử lý:** xác minh nguồn tạo, cách cập nhật và có thể scan **schema/template/source generator** thay thế không. Nếu exclusion là phù hợp, giới hạn đúng thư mục, ghi coverage gap và owner; kiểm tra diff mỗi lần generator thay đổi. Không exclude thư mục chứa cả code viết tay.

### 11.4. Duplicate alerts

**Tình huống:** Semgrep có hai finding ở cùng source/sink và một rule khác báo cùng root cause.

**Xử lý:** liên kết các raw alert vào một logical finding nếu cùng hypothesis/impact; giữ nguyên rule IDs và report gốc. Không dùng một suppression rộng để che tất cả rule nếu chỉ một alert là duplicate. Reviewer phải xác định các callsites có độc lập hay không.

### 11.5. Scanner không hợp lệ

**Tình huống:** Semgrep không load được ruleset hoặc module bị loại khỏi scan.

**Xử lý:** ghi **ANALYSIS_INCOMPLETE/INVALID**, khắc phục setup và chạy lại. Không thêm suppression để dập lỗi CI; không biến “không có report” thành “không có findings”.

### 11.6. Finding đã được sửa

**Tình huống:** developer sửa SQL query bằng bind parameters và Semgrep không còn alert.

**Xử lý:** trạng thái ban đầu là FIXED_PENDING_VERIFICATION. Xác minh đúng commit/ruleset, test positive/negative và các callsites liên quan; khi đủ bằng chứng mới chuyển VERIFIED_FIXED. Có thể gỡ suppression cũ nếu không còn cần, nhưng lưu audit history.

### 11.7. Suppression đã hết hạn

**Tình huống:** registry entry hết hạn, owner chưa review và finding hiện không còn xuất hiện do một thay đổi code gần đây.

**Xử lý:** không tự gia hạn. Reproduce trên code hiện tại, xác minh finding và phạm vi; nếu false positive vẫn đúng thì tạo quyết định renew mới. Nếu chưa rõ, NEEDS_REVIEW; nếu điểm yếu đã lộ lại, thu hồi suppression và mở remediation.

## 12. Anti-patterns: cách bỏ qua làm giảm an toàn

| Anti-pattern | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| Comment suppression không có rule ID | Có thể che nhiều rule trên cùng dòng | Dùng rule-specific comment |
| Chỉ ghi “false positive” | Không có lý do để review lại | Ghi hypothesis và evidence |
| Suppress toàn file vì một finding | Mất coverage cho mọi rule/callsite trong file | Suppress finding cụ thể hoặc sửa rule |
| Exclude cả thư mục source | Tạo blind spot rộng và khó nhận ra | Giới hạn generated/vendor paths |
| Dùng accepted risk để gọi false positive | Che rủi ro còn tồn tại | Giữ finding, dùng exception workflow |
| Không có owner/expiry | Ngoại lệ tồn tại vô hạn | Registry và review schedule |
| Tự gia hạn nếu chưa có phản hồi | Mặc định hóa việc bỏ qua | Escalate, hết hạn thì review |
| Xóa raw report khi suppress | Mất bằng chứng và lịch sử | Raw immutable, disposition ở lớp riêng |
| Chỉ kiểm tra alert biến mất | Có thể scanner mất coverage | Positive/negative controls |
| Dùng ZAP 0 alerts để bác SAST | DAST có thể không auth hoặc không tới sink | Xác minh target/session/coverage |
| Thêm suppression để CI hết đỏ do scanner lỗi | Che analysis incomplete | Sửa pipeline và trạng thái |
| Copy suppression sang code mới | Context/barrier có thể đã đổi | Re-review từng callsite |
| Dùng global disable cho một rule nhiễu | Mất phát hiện trên mọi repo | Tuning rule, scope hẹp, canary |
| Đặt expiry trong comment nhưng không có validator | Không ai thực sự kiểm tra ngày | Registry/CI policy có enforcement |

### 12.1. Vì sao comment chung nguy hiểm?

Giả sử một dòng chứa hai pattern có thể bị hai rule khác nhau phát hiện. Comment chung có thể khiến reviewer không biết **rule nào được miễn**, còn một rule mới trong tương lai cũng có thể bị che ngoài ý muốn. Dùng rule ID cụ thể làm rõ ý định, nhưng vẫn phải kiểm thử semantics của đúng engine.

### 12.2. Vì sao suppressions rộng tạo nợ kỹ thuật?

Một suppression toàn file hoặc rule global có thể làm số alerts giảm mạnh mà không có sửa code nào. Khi code mới được thêm vào file ấy, nó kế thừa blind spot. Nợ này khó phát hiện vì dashboard thường chỉ hiển thị findings còn lại.

Để đo coverage, lưu **exclusion/suppression inventory** song song với scanner results. Một báo cáo chỉ đếm alerts không thể cho biết có bao nhiêu dòng/module đã bị loại khỏi đánh giá.

### 12.3. False negative khác với coverage gap

**False negative** là trường hợp có điểm yếu đã được xác minh, nhưng detector được kỳ vọng phát hiện không báo trong điều kiện nằm trong phạm vi hợp lệ. Ví dụ reviewer xác nhận một input không tin cậy được nối vào SQL statement text, Semgrep đã quét đúng file/rule và không có suppression/exclusion, nhưng rule không phát hiện do thiếu model cho wrapper.

**Coverage gap** là khi chưa có cơ sở nói detector đã kiểm tra đúng điều kiện: module bị loại, parser lỗi, rule không được load, sai commit hoặc DAST không đăng nhập. Khi ấy cần sửa phạm vi/thiết lập và chạy lại; chưa thể gọi đó là false negative của một finding cụ thể nếu chưa chứng minh có điểm yếu.

Suppression có thể làm một alert không xuất hiện, nhưng không nên dùng khái niệm false negative để hợp thức hóa một suppression đã được duyệt. Hãy ghi riêng **raw finding, suppression decision, current scanner output và evidence về code** để biết alert biến mất vì rule không phát hiện hay vì chính sách cố ý loại nó.

### 12.4. Revoke và rollback suppression

Thu hồi suppression khi:

- code path đã thay đổi hoặc barrier không còn đúng;
- reviewer xác định hypothesis thực ra là true positive;
- owner/evidence/approval không còn hợp lệ;
- exception hết hạn và không được duyệt mới;
- rule đã được sửa và không còn false positive;
- suppression che thêm một finding khác ngoài scope ban đầu.

Quy trình:

1. Ghi event REVOKED/EXPIRED với actor, thời điểm và lý do.
2. Gỡ inline comment hoặc config exclusion đúng phạm vi, nếu đã được review.
3. Chạy lại Semgrep trên đúng commit/ruleset; giữ raw report.
4. Nếu finding xuất hiện, triage như finding đang mở; không mặc định đó là regression do code mới.
5. Cập nhật dashboard/registry và thông báo owner.
6. Nếu rollback một thay đổi suppression gây block nhầm, rollback đúng entry/config và giữ nguyên audit history.

Không rollback bằng cách **tắt toàn rule hoặc xóa lịch sử**. Mục tiêu là khôi phục phạm vi kiểm tra đã được duyệt và giữ lại bằng chứng về quyết định trước đó.

## 13. Theo dõi chất lượng suppression

### 13.1. Chỉ số cần có

| Chỉ số | Cách tính gợi ý | Dùng để |
| --- | --- | --- |
| Active inline suppressions | Số suppression còn hiệu lực theo rule/repo | Biết phạm vi đang bị ẩn |
| Bare/generic suppressions | Số comment không có rule ID theo policy | Tìm cách bỏ qua quá rộng |
| Unregistered suppressions | Comment không có entry/evidence tương ứng | Tìm orphan entries |
| Expired suppressions | Entry hết hạn nhưng chưa review | Escalation và cleanup |
| Suppression age | Thời gian từ ngày tạo đến hiện tại | Ưu tiên review backlog |
| False-positive rate by rule | False positives có reviewer evidence / findings đã quyết định của rule | Cải thiện rule/model |
| Suppression revocation rate | Entries bị thu hồi sau review | Tìm rule/context thay đổi |
| Reopened findings | Finding tái xuất hiện hoặc suppression bị gỡ vì rủi ro thật | Đánh giá chất lượng quyết định cũ |
| Coverage exclusions | Modules/files/rules bị loại theo config | Hiển thị blind spots |
| Review lead time | Từ ngày đến hạn đến quyết định | Đánh giá quy trình ownership |

Không đặt KPI kiểu “giảm suppression 50%” mà không xem lý do. Có thể số suppression tăng vì **phát hiện được false positives** và giảm noise; cũng có thể tăng vì team đang che lỗi. Phải phân loại disposition, scope và evidence.

### 13.2. Dashboard tối thiểu

```text
Repository / Service
  Active false-positive suppressions
  Accepted-risk exceptions
  Not-applicable exclusions
  Unregistered inline comments
  Expired / review-due entries
  Global/rule-wide exclusions
  Suppressions by rule ID
  Owner and age
  Last validated commit / scanner version
  Evidence and approval references
```

Dashboard nên liên kết tới **raw report có quyền**, registry và decision event. Không đưa token, cookie, source snippet nhạy cảm hoặc toàn bộ HTTP request body lên màn hình chia sẻ rộng.

### 13.3. Đặt ngưỡng escalation theo rủi ro

Ví dụ chính sách:

- suppression cho rule critical/high cần security reviewer;
- accepted risk cần approver có quyền và expiry;
- global/file-wide exclusion cần review coverage;
- suppression hết hạn tự chuyển EXPIRED_PENDING_REVIEW;
- suppression không có owner hoặc evidence không được gia hạn;
- rule có false-positive rate tăng đột biến được chuyển về calibration/shadow, nhưng findings đã xác nhận vẫn giữ.

Đây là **ví dụ policy**, không phải ngưỡng bắt buộc chung. Tổ chức cần điều chỉnh theo số lượng repo, mức độ nhạy cảm, năng lực reviewer và yêu cầu kiểm toán.

## 14. Tình huống xuyên suốt: quản lý một suppression SQL trong Spring

### 14.1. Bối cảnh

Một service Spring Boot có endpoint xem trước báo cáo. Semgrep dùng rule nội bộ để tìm input có khả năng đi vào SQL query text. Một finding xuất hiện tại phương thức gọi JDBC:

```text
Rule: company.java.sql-query-concat
Finding: F-SEM-042
File: CatalogRepository.java
Location: line 58
Message: Untrusted data may influence SQL statement text
Commit: C_OLD
Scan status: VALID
```

Developer kiểm tra thấy query template cố định, giá trị được truyền qua bind argument. Tuy nhiên, rule chưa nhận diện đúng overload trong wrapper nội bộ.

### 14.2. Không thêm suppression ngay

Reviewer yêu cầu:

- xem implementation wrapper và driver API;
- tìm mọi callsite dùng wrapper;
- kiểm tra không có concatenation trước lời gọi;
- thêm integration test xác minh SQL template và bound value;
- tạo một unsafe fixture nối input vào SQL text để kiểm tra rule vẫn bắt;
- chạy Semgrep trên đúng commit/ruleset và lưu raw output.

Nếu những bằng chứng đó xác nhận false positive **tại đúng callsite**, có thể cân nhắc inline suppression rule-specific. Nếu wrapper dùng rộng và rule sai trên nhiều nơi, nên ưu tiên model/rule correction.

### 14.3. Tạo suppression hẹp

Ví dụ:

```java
// Reviewed: fixed SQL template; itemId is passed as a bind value.
// Evidence: SEC-TEST-118; review SEC-042.
// Owner: catalog-api-team; review by: 2027-03-01.
jdbcTemplate.query(sql, rowMapper, itemId); // nosemgrep: company.java.sql-query-concat
```

Tên rule và reference là giả. Inline comment phải đặt theo **vị trí suppression mà đúng phiên bản Semgrep hỗ trợ**; kiểm tra bằng cách chạy lại. Registry entry ghi finding, file/path, owner, reviewer, evidence, expiry và trigger.

### 14.4. Kiểm tra không che đường nguy hiểm khác

Trong cùng fixture, thêm một callsite cố tình nối input vào statement text. Kết quả kỳ vọng:

```text
Safe bind call:
  targeted rule finding suppressed as reviewed

Unsafe concatenation:
  same rule still reports a finding

Other rules on the safe line:
  remain visible unless separately reviewed

Scan:
  source commit and ruleset match
  raw report preserved
  suppression inventory validated
```

Nếu unsafe callsite không còn được báo, không merge suppression. Kiểm tra phạm vi comment, config exclusion, rule ID và report parser. Một finding biến mất vì file bị loại khỏi scan là **coverage failure**, không phải suppression thành công.

### 14.5. Re-review sau khi nâng framework

Ba tháng sau, nhóm nâng Spring/JDBC wrapper. Job registry báo suppression tới hạn. Reviewer:

1. xác minh wrapper/driver signature sau update;
2. chạy lại golden corpus;
3. kiểm tra callsite hiện tại và các callsite mới;
4. xem rulepack có model mới hay semantics thay đổi không;
5. quyết định revoke, renew hoặc thay bằng rule correction;
6. ghi event mới, không ghi đè quyết định cũ.

Nếu false positive đã được sửa trong ruleset, nên gỡ suppression sau khi xác minh rule mới bắt được unsafe fixture và không báo safe fixture. Nếu vẫn cần suppression, phải có evidence và expiry mới; không gia hạn chỉ vì comment đã tồn tại.

## 15. Bài tập thực hành có đáp án

Tất cả tình huống dùng code, tài khoản và fixture giả trong môi trường lab. Mỗi đáp án cần xác định **disposition, phạm vi, evidence, owner và bước tiếp theo**.

### Bài 1 — Một lời gọi JDBC bind bị báo SQL injection

Semgrep báo một rule nội bộ tại JDBC API. Reviewer xác nhận SQL template cố định và user input được truyền qua bind parameter. Integration test kiểm tra invocation; unsafe fixture tương tự vẫn bị rule phát hiện.

**Đáp án:** có cơ sở phân loại **FALSE_POSITIVE tại callsite**. Có thể dùng inline suppression rule-specific nếu chưa sửa rule; ghi rationale/evidence/owner/review date và kiểm tra lại bằng đúng engine. Không suppress toàn file.

### Bài 2 — Developer chỉ ghi “false positive”

PR thêm comment suppression nhưng không có rule ID, không có test hoặc reviewer.

**Đáp án:** yêu cầu bổ sung evidence và phạm vi. Comment chung có thể che nhiều rule. Trạng thái là **NEEDS_REVIEW**, không chấp thuận suppression chỉ để CI xanh.

### Bài 3 — SQL concatenation thật nhưng chưa thể sửa trước release

Code review xác nhận input đi vào SQL text. Team muốn suppress để release không bị chặn; service owner nói sẽ sửa sau.

**Đáp án:** đây không phải false positive. Giữ finding **CONFIRMED**; nếu policy cho phép ngoại lệ, tạo **ACCEPTED_RISK** với approver, scope/build, impact, compensating control, remediation ticket và expiry. Không dùng nosemgrep để xóa bằng chứng.

### Bài 4 — ZAP không tìm thấy nhưng session đã hết hạn

Semgrep báo SQL injection. ZAP 0 alerts nhưng log cho thấy request bảo vệ chuyển về trang login.

**Đáp án:** ZAP có **AUTH_FAILURE/COVERAGE_INCOMPLETE**. Không dùng kết quả này để bác bỏ SAST. Xác minh source/sink và sửa auth canary nếu cần DAST; suppression phải dựa vào code evidence độc lập.

### Bài 5 — Suppression hết hạn nhưng owner nghỉ việc

Registry có entry false positive đã hết hạn; owner không còn trong tổ chức.

**Đáp án:** chuyển **EXPIRED_PENDING_REVIEW/UNOWNED**, chỉ định owner mới và reviewer. Không tự renew. Reproduce finding trên source/rule hiện tại và đánh giá lại rationale.

### Bài 6 — Exclude toàn thư mục vì một file generated

Một file generated gây false positive, developer thêm cả thư mục source vào ignore list.

**Đáp án:** phạm vi quá rộng. Xác định đúng file generated và nguồn generator; xem có thể scan schema/template hay không. Giới hạn exclusion, ghi coverage gap/owner và test các file viết tay còn lại.

### Bài 7 — Rulepack mới báo thêm finding

Sau update ruleset, một finding xuất hiện tại callsite mới; developer muốn copy suppression cũ vì “cùng rule”.

**Đáp án:** không copy tự động. Đánh giá **hypothesis, source/sink, code path và framework barrier** ở callsite mới. Rule ID giống nhau không có nghĩa ngữ cảnh và evidence giống nhau.

### Bài 8 — Inline suppression còn nhưng registry entry đã xóa

Code có nosemgrep comment, nhưng registry không có entry; pipeline chỉ kiểm tra registry.

**Đáp án:** đây là **orphan inline suppression**. Inventory source và registry phải đối chiếu hai chiều; yêu cầu evidence/owner hoặc revoke comment. Không cho phép entry thiếu biến mất khỏi dashboard.

### Bài 9 — Registry có entry nhưng comment đã bị xóa

Một developer xóa comment suppression sau khi rule được sửa, nhưng registry vẫn ghi ACTIVE.

**Đáp án:** registry entry có thể đã stale. Re-run scanner và validator, xác minh finding đã trở lại hay không. Nếu không còn cần suppression, revoke entry bằng audit event; không giữ active record vô thời hạn.

### Bài 10 — Một comment che hai rule

Một dòng code có findings từ hai rule. Comment suppression chung làm cả hai biến mất.

**Đáp án:** kiểm tra đúng semantics của Semgrep và thay bằng rule-specific suppression chỉ khi một finding đã được xác minh false positive. Finding còn lại phải được triage riêng; nếu cả hai đều false positive thì ghi hai quyết định/evidence riêng.

### Bài 11 — Comment có ngày hết hạn nhưng CI không kiểm tra

Developer ghi “review by next quarter” cạnh suppression. Không có registry hay validator.

**Đáp án:** đây chỉ là ghi chú cho người đọc; **không phải expiry được enforce**. Thêm registry/CI check hoặc lịch review có owner và audit; kiểm tra expiry thực sự chặn/đưa vào NEEDS_REVIEW.

### Bài 12 — False positive do wrapper lặp lại nhiều lần

Cùng một rule báo sai ở 40 callsites dùng chung wrapper bind. Nhóm định thêm 40 suppression.

**Đáp án:** xem lại rule/model và tạo positive/negative fixtures cho wrapper. Sửa rule có thể bền vững hơn. Nếu cần suppression tạm, giữ scope từng finding có registry và thời hạn; không thêm hàng loạt comments không có kế hoạch.

### Bài 13 — Semgrep không parse được một module

Sau khi nâng runtime, Semgrep báo parser error và module không được scan. Developer thêm ignore để job thành công.

**Đáp án:** **ANALYSIS_INCOMPLETE**, không phải false positive hoặc accepted risk. Khắc phục parser/runtime/config và chạy lại. Suppression không được dùng để che scanner failure.

### Bài 14 — Finding đã sửa nhưng nosemgrep vẫn còn

Developer thay SQL concatenation bằng parameter binding, scanner không còn alert vì comment nosemgrep vẫn ở đó.

**Đáp án:** chưa thể chứng minh fix bằng scan hiện tại vì suppression có thể che alert. Trong lab/nhánh kiểm soát, kiểm tra rule với suppression được gỡ hoặc test fixture tương đương; xác minh positive/negative controls. Sau đó revoke suppression và lưu history, chuyển VERIFIED_FIXED khi đủ evidence.

### Bài 15 — Finding duplicate từ hai rule

Semgrep báo hai rule ở cùng một helper; reviewer xác định cùng root cause nhưng hai rule mô tả khía cạnh khác nhau.

**Đáp án:** có thể liên kết vào một logical finding nhưng giữ cả raw refs. Chỉ suppress alert thực sự duplicate theo policy; nếu rule thứ hai phát hiện một vấn đề khác, cần triage riêng. Đừng dùng comment chung để xóa cả hai.

### Bài 16 — Owner muốn renew nhưng framework đã đổi

Một suppression SQL bind đã tới hạn. Owner muốn gia hạn nhưng dự án vừa đổi ORM/driver và chưa chạy lại integration tests.

**Đáp án:** không đủ bằng chứng renew. Đặt **NEEDS_REVIEW**, kiểm tra semantics mới và các callsites, chạy fixture. Nếu chưa hoàn thành, không gia hạn vô điều kiện; dùng quy trình exception tạm theo risk policy nếu thật sự cần.

### Bài 17 — Accepted risk bị gắn nhãn false positive

Một finding crypto yếu đã được xác nhận nhưng risk owner chấp nhận trong 30 ngày. Registry ghi FALSE_POSITIVE để không xuất hiện trong dashboard.

**Đáp án:** phân loại sai. Đổi sang **ACCEPTED_RISK**, giữ finding, approver, compensating control, remediation ticket và expiry. Dashboard phải cho thấy rủi ro vẫn tồn tại.

### Bài 18 — Suppression comment nằm trong tài liệu

Một tài liệu Markdown chứa chuỗi “nosemgrep: rule-id” để giải thích cách dùng. Custom inventory regex đếm đây là suppression thật.

**Đáp án:** validator đang có false positive. Dùng parser nhận diện comment theo ngôn ngữ/source file và loại đúng documentation/test data theo policy. Không chỉ tìm substring trong mọi file.

### Bài 19 — Rule update làm finding cũ biến mất

Sau khi nâng Semgrep ruleset, finding không còn xuất hiện dù không có code change; module vẫn được scan.

**Đáp án:** điều tra **rule drift** và kiểm tra golden fixtures. Không tự chuyển VERIFIED_FIXED. Nếu rule mới đã thay đổi hypothesis, cập nhật triage; nếu finding vẫn có thật nhưng rule mất khả năng phát hiện, cân nhắc rule khác hoặc control thay thế.

### Bài 20 — Thiết kế quy trình suppression cho một repo

Chọn repository lab bạn được quyền quản lý và điền:

```text
Repository/service and owner:
Semgrep engine/ruleset/config versions:
Raw finding ID, rule ID, source/sink and commit:
Finding disposition and reviewer evidence:
Why code fix or rule correction is not the chosen immediate action:
Suppression scope and exact source location:
Inline syntax verified on the pinned engine:
Positive and negative fixtures:
Registry entry and audit reference:
Owner, reviewer/approver and expiry:
Trigger-based review conditions:
CI inventory/validator and failure behavior:
Global/file exclusions and coverage impact:
Dashboard metrics and escalation:
Next review and revocation criteria:
```

**Tiêu chí đạt:** reviewer độc lập có thể giải thích **finding nào bị suppress, vì sao, bằng chứng nào bác bỏ hypothesis, ai chịu trách nhiệm, khi nào xem lại và một lỗi tương tự ở callsite khác vẫn được phát hiện ra sao**.

## 16. Checklist trước khi chấp thuận suppression

### Finding và bằng chứng

- [ ] Đã xác định đúng repository, source commit, Semgrep version và ruleset?
- [ ] Có rule ID, location, message, source/sink và code flow khi khả dụng?
- [ ] Đã xác minh framework/driver/wrapper semantics trong đúng phiên bản?
- [ ] Đã kiểm tra callsites và security boundaries liên quan?
- [ ] Có bằng chứng false positive hoặc N/A cụ thể, không chỉ ý kiến?
- [ ] Đã phân biệt false positive với accepted risk, duplicate, not tested và analysis incomplete?
- [ ] Raw report gốc và run metadata vẫn được giữ theo policy?

### Phạm vi suppression

- [ ] Đã ưu tiên fix hoặc rule correction nếu phù hợp?
- [ ] Suppression dùng đúng rule ID, vị trí và ngôn ngữ comment?
- [ ] Đã kiểm thử bằng đúng engine/ruleset đã pin?
- [ ] Có tránh comment chung hoặc global ignore ngoài policy?
- [ ] Không exclude cả file/module nếu chỉ một finding bị sai?
- [ ] Các rule khác trên cùng dòng và callsites tương tự vẫn được kiểm tra?
- [ ] Exclusions được phản ánh vào coverage inventory?

### Rationale và ownership

- [ ] Rationale giải thích hypothesis cụ thể và lý do bác bỏ?
- [ ] Evidence references có thể truy cập và khớp source revision?
- [ ] Có owner và reviewer độc lập phù hợp rủi ro?
- [ ] Có ngày expiry/review và trigger-based conditions?
- [ ] Accepted risk có approver, impact, compensating control, remediation ticket?
- [ ] Approval đến từ nguồn tin cậy, không phải flag tự khai trong PR?
- [ ] Có audit event khi create, renew, revoke hoặc đổi disposition?

### CI và kiểm tra lại

- [ ] Inventory nhận diện inline suppressions và config exclusions?
- [ ] Validator kiểm tra metadata, owner, scope, expiry và approval?
- [ ] Entry hết hạn được đánh dấu review due, không tự gia hạn?
- [ ] Registry và source được đối chiếu hai chiều?
- [ ] Positive/negative fixtures chứng minh suppression không che finding mới?
- [ ] Scanner failure/parse/extraction errors không bị hiểu thành zero findings?
- [ ] Update Semgrep/ruleset/framework kích hoạt regression và re-review?
- [ ] Raw report không bị sửa khi triage false positive?
- [ ] Metrics theo dõi active, expired, unowned, global và orphan suppressions?
- [ ] Có quy trình xử lý suppression quá hạn và owner không còn?

## 17. Kết luận

**Quản lý bỏ qua cảnh báo có lý do và kiểm tra lại ngoại lệ** là một phần của chất lượng SAST, không phải thao tác dọn dashboard. Với Semgrep, inline **nosemgrep** có thể xử lý một finding cục bộ đã xác minh, nhưng comment cần **rule ID, vị trí chính xác, rationale, evidence, owner và review date** theo policy của tổ chức. Những metadata như expiry/approval không tự được Semgrep enforce; muốn kiểm tra phải có registry, validator và workflow CI đáng tin.

Điều quan trọng nhất là phân biệt **false positive** với **accepted risk**, **not applicable**, **duplicate** và **analysis incomplete**. False positive cần bằng chứng bác bỏ hypothesis; accepted risk vẫn là rủi ro được duyệt có điều kiện; not applicable cần căn cứ về scope; duplicate cần liên kết raw alerts; scan incomplete cần sửa điều kiện kiểm tra. Không dùng một nhãn ignore chung để xóa khác biệt đó.

Một quy trình tốt chọn **phạm vi suppression nhỏ nhất**, giữ raw evidence, thử positive/negative controls để chứng minh finding tương tự vẫn được phát hiện, kiểm tra ngoại lệ hết hạn và kích hoạt review khi code/framework/rule thay đổi. Khi suppression được quản lý như một quyết định có owner, thời hạn và lịch sử, nhóm có thể giảm false positives mà vẫn giữ được khả năng phát hiện lỗ hổng mới, kiểm toán và cải tiến ruleset theo thời gian.
