# Chặn vi phạm mới và lập kế hoạch giảm nợ theo rủi ro

Trong chương **Áp dụng dự án cũ** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, thách thức lớn nhất khi đưa phân tích tĩnh vào một codebase Java lâu năm thường không phải là bật công cụ, mà là **xử lý số lượng cảnh báo đã tích lũy mà không làm gián đoạn việc phát triển và không để nợ chất lượng tiếp tục tăng**.

Một dự án có thể có hàng nghìn findings sau lần quét đầu: null dereference tiềm tàng, resource leak, API misuse, SQL injection, code smell, quy ước style và những cảnh báo do framework/library chưa được mô hình hóa. Nếu yêu cầu sửa toàn bộ trước khi merge, nhóm có thể bị tê liệt hoặc bắt đầu tắt rules. Nếu chấp nhận tất cả cảnh báo vô thời hạn, chất lượng tiếp tục giảm và những lỗi mới bị chìm trong backlog cũ.

Một chiến lược thực tế có hai mục tiêu song song:

- **Chặn vi phạm mới:** mọi thay đổi mới phải tuân thủ ngưỡng chất lượng đã chọn; findings mới vượt policy không được âm thầm nhập vào nhánh chính.
- **Giảm nợ hiện hữu theo rủi ro:** ghi nhận, phân loại, ưu tiên và xử lý các findings cũ theo tác động, khả năng khai thác, mức phơi nhiễm, độ tin cậy và chi phí sửa.

Chiến lược này thường được gọi là **ratcheting** hoặc *quality ratchet*: tiêu chuẩn không đi lùi khi dự án tiến lên. Baseline giúp xác định tồn đọng ở một mốc; quality gate kiểm soát thay đổi; backlog/risk register giúp tổ chức xử lý những vấn đề đã biết. Các cơ chế ấy phải được dùng đúng mục đích, có owner, thời hạn và bằng chứng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao không nên yêu cầu một dự án legacy sửa toàn bộ findings trước khi áp dụng static analysis.
2. Phân biệt **baseline**, **new-finding gate**, **suppression**, **risk acceptance** và **remediation backlog**.
3. Thiết lập một mốc baseline có thể kiểm toán từ source snapshot, tool versions, rulesets và scan scope cụ thể.
4. Xây dựng quality ratchet để ngăn findings mới theo rule/severity/issue family.
5. Phân loại tồn đọng theo severity, exploitability, exposure, asset criticality, confidence và remediation cost.
6. Ưu tiên các lỗi có đường data-flow thực tế, chẳng hạn HTTP input tới SQL sink, cùng những lỗi có thể gây outage hoặc data loss.
7. Lập kế hoạch giảm nợ theo các đợt, owner, deadline và tiêu chí hoàn thành.
8. Đưa policy vào IDE, Gradle/Maven và CI mà vẫn phân biệt scan incomplete với scan sạch.
9. Quản lý ngoại lệ, suppression và risk acceptance có lý do, người chịu trách nhiệm và ngày hết hạn.
10. Đo xu hướng findings mới, findings đã xử lý, nợ theo rủi ro và chất lượng của chính quy trình phân tích.

## 2. Vì sao dự án legacy cần cách tiếp cận theo giai đoạn?

Giả sử một ứng dụng Java đã hoạt động nhiều năm. Lần scan đầu tiên cho kết quả:

~~~text
Critical:     12
High:        185
Medium:      760
Low:       1,900
Total:     2,857
Modules:       24
~~~

Đây là **số liệu giả định**. Nếu đặt ngay quality gate “không có bất kỳ finding nào”, mọi nhánh có thể đều thất bại, kể cả một thay đổi chỉ sửa lỗi giao diện nhỏ. Team có thể phản ứng bằng cách:

- Tắt toàn bộ analyzer;
- Exclude cả module có nhiều warnings;
- Thêm tất cả findings vào baseline mà không review;
- Suppress rộng ở package hoặc class;
- Không còn tin vào dashboard vì cảnh báo quá nhiều.

Khi đó công cụ tồn tại trong build nhưng không còn tạo ra giá trị.

Một cách tiếp cận khác bắt đầu bằng **đo hiện trạng**, rồi khóa không cho nợ tăng thêm. Các findings cũ được xử lý theo từng nhóm có rủi ro cao, còn thay đổi mới phải tuân theo policy ngay từ đầu.

### 2.1. Hai luồng công việc song song

| Luồng | Mục tiêu | Câu hỏi chính | Kết quả |
|---|---|---|---|
| **Quality ratchet** | Ngăn nợ mới | PR này có thêm finding vượt policy không? | Gate PASS/FAIL/INCOMPLETE |
| **Debt reduction** | Giảm nợ hiện hữu | Finding nào cần sửa trước và ai chịu trách nhiệm? | Backlog có owner, priority, deadline |
| **Risk governance** | Quản lý residual risk | Finding nào được tạm chấp nhận, bởi ai, đến khi nào? | Approval/exception có audit |
| **Analysis operations** | Bảo đảm kết quả đáng tin | Scan có hoàn tất đúng scope và đúng artifact không? | Scan manifest, status, reports |

Không nên dùng một metric duy nhất để thay thế cả bốn luồng. Ví dụ “new findings = 0” không có nghĩa backlog đã giảm; “backlog giảm 20%” không chứng minh PR mới không đưa lỗi vào.

## 3. Phân biệt baseline, gate, suppression và risk acceptance

Các khái niệm thường bị gộp vào một từ “ignore”, nhưng chúng có ý nghĩa khác nhau.

| Cơ chế | Chức năng | Finding còn tồn tại? | Có làm code an toàn hơn? |
|---|---|---|---|
| **Baseline** | Mốc nhận diện findings đã biết | Có | Không |
| **New-finding gate** | Chặn findings mới theo policy | Có thể có | Ngăn nợ mới, không tự sửa lỗi |
| **Suppression** | Ẩn hoặc bỏ qua finding ở một phạm vi | Có thể còn nguyên trong code | Không |
| **Risk acceptance** | Phê duyệt residual risk theo thẩm quyền | Có | Không; chỉ quản trị việc tạm giữ |
| **Remediation** | Sửa nguyên nhân gây finding | Có thể biến mất sau scan | Có thể, nếu sửa đúng |
| **Exclusion** | Loại một phần code/rules khỏi phân tích | Không được quan sát trong scan đó | Không |

### 3.1. Baseline là ảnh chụp tồn đọng

Baseline ghi nhận findings hiện có tại một mốc xác định. Mỗi lần scan sau, hệ thống so current findings với baseline để nhận diện:

- **Existing:** finding hiện tại khớp một finding đã biết;
- **New:** finding hiện tại chưa có trong baseline;
- **Absent/not matched:** baseline có record nhưng scan hiện tại không còn match;
- **Uncertain:** không đủ thông tin để xác định do scan partial, fingerprint đổi hoặc scope khác.

Một finding không còn match **chưa tự động là fixed**. Có thể module bị exclude hoặc scanner không hoàn tất.

### 3.2. New-finding gate là policy cho thay đổi

Gate thường tập trung vào findings mới phát sinh từ PR hoặc commit. Ví dụ:

- Không cho phép SQL injection mới ở mức High/Critical;
- Không cho phép null dereference mới trong module thanh toán;
- Không tăng số resource leaks mới;
- Yêu cầu scan hoàn tất trên tất cả modules bắt buộc;
- Cho phép một số findings Low mới trong giai đoạn chuyển đổi, nhưng theo dõi và đặt ngưỡng.

Policy phải chỉ rõ **new so với baseline nào**, ruleset nào, scope nào và severity mapping nào.

### 3.3. Suppression không phải remediation

Ví dụ:

~~~java
@SuppressWarnings("unchecked")
List<String> names = (List<String>) legacyValue;
~~~

Annotation có thể làm một checker bỏ qua cảnh báo unchecked cast ở phạm vi phù hợp, nhưng không kiểm tra dữ liệu runtime có thực sự là List<String> hay không. Suppression chỉ hợp lý khi có lý do cụ thể, phạm vi nhỏ và bằng chứng review. Không dùng annotation rộng để che tất cả warnings trong class/package.

### 3.4. Risk acceptance là quyết định quản trị

Nếu một finding thật chưa thể sửa ngay, risk acceptance cần ghi:

- Mô tả rủi ro và phạm vi affected;
- Lý do chưa remediation;
- Owner chịu trách nhiệm;
- Người có thẩm quyền phê duyệt;
- Biện pháp giảm thiểu tạm thời;
- Ngày hết hạn hoặc mốc xem xét lại;
- Điều kiện khiến approval bị thu hồi.

Baseline không tự tạo approval. Một finding cũ vẫn có thể cần risk acceptance, nhất là khi có exposure và hậu quả nghiêm trọng.

## 4. Đặt quality ratchet: tiêu chuẩn không đi lùi

Một ratchet tốt đặt quy tắc để **thay đổi mới không làm tình hình tệ hơn**, rồi dần siết policy khi nợ giảm.

~~~mermaid
flowchart TD
    A["Chốt baseline và scan scope"] --> B["Developer tạo PR"]
    B --> C["Chạy source/compiler/bytecode analysis"]
    C --> D{"Scan complete và đúng inputs?"}
    D -->|No| E["INCOMPLETE: chặn hoặc yêu cầu xử lý"]
    D -->|Yes| F["Normalize findings"]
    F --> G["Match baseline và exceptions"]
    G --> H["Đếm findings mới theo policy"]
    H --> I{"Có vi phạm gate?"}
    I -->|Yes| J["FAIL: sửa hoặc xin exception có kiểm soát"]
    I -->|No| K["PASS: merge theo policy"]
    K --> L["Cập nhật reports và backlog"]
~~~

Sơ đồ trên minh họa thứ tự logic. Tool cụ thể có thể xử lý suppression trước hoặc sau baseline, nhưng phải định nghĩa nhất quán để không đếm sai.

### 4.1. Gate không chỉ đếm warnings

Một gate có thể kiểm tra đồng thời:

- **Completeness:** scanner đã chạy hết scope bắt buộc chưa?
- **New critical/high:** có findings mới vượt ngưỡng không?
- **Severity policy:** có finding mới ở issue family bị cấm tuyệt đối?
- **Debt non-increase:** tổng tồn đọng có tăng không, nếu policy yêu cầu?
- **Exception validity:** exception có còn hiệu lực và đúng phạm vi?
- **Report validity:** report parse được, đúng commit/artifact không?

Không nên dùng điều kiện `newFindings == 0` duy nhất nếu một scanner bị skip. Nếu thiếu bytecode, missing report hoặc timeout, kết quả phải là **INCOMPLETE/UNKNOWN**, không phải PASS.

### 4.2. Các mức ratchet theo giai đoạn

| Giai đoạn | Policy ví dụ | Mục tiêu |
|---|---|---|
| **Observe** | Scan và công bố findings, chưa block | Hiểu noise, scope, tool quality |
| **Protect critical** | Block new Critical và các issue family bắt buộc | Ngăn rủi ro nghiêm trọng mới |
| **Protect high-risk** | Block new High ở module nhạy cảm | Mở rộng guardrails |
| **No new debt** | Block mọi new findings thuộc ruleset đã ổn định | Ổn định chất lượng |
| **Reduce existing debt** | Có quota/sprint target cho backlog | Giảm tồn đọng có kế hoạch |
| **Tighten policy** | Nâng thresholds, giảm ngoại lệ, tăng coverage | Cải thiện liên tục |

Không cần áp cùng tốc độ cho mọi module. Một payment module có thể cần gate nghiêm ngay từ đầu, trong khi một module báo cáo ít rủi ro có thể chuyển đổi theo lộ trình.

## 5. Baseline đáng tin cần được tạo như thế nào?

Baseline không nên chỉ là một file danh sách findings không rõ nguồn gốc. Nó phải gắn với một scan có thể tái lập.

### 5.1. Chốt snapshot và cấu hình

Ghi lại:

- Commit/source snapshot;
- JDK và compiler options;
- Dependency lockfile/classpath;
- Analyzer names và versions;
- Ruleset/configuration digest;
- Library/source/sink models;
- Modules, source sets và generated code;
- Exclusions và suppressions;
- Scan completion status;
- Report schema và fingerprint algorithm.

Ví dụ manifest:

~~~yaml
baseline:
  id: "legacy-baseline-2026-01"
  source_commit: "<immutable-commit>"
  jdk: "<pinned-jdk>"
  dependency_lock_digest: "<digest>"
  scope:
    modules:
      - web
      - service
      - persistence
    source_sets:
      - main
  analyzers:
    - name: "ExampleAnalyzer"
      version: "<actual-version>"
      ruleset_digest: "<digest>"
  scan:
    status: "COMPLETE"
    generated_sources: true
    excluded_paths: []
  findings_digest: "<digest>"
  created_at: "<timestamp>"
  owner: "<team-or-role>"
~~~

Đây là cấu trúc minh họa, không phải schema chung. Không tạo baseline từ scan partial, thiếu module hoặc artifact stale.

### 5.2. Baseline phải có phạm vi rõ

Nếu baseline chỉ bao gồm main source set, không được áp nó như thể đã bao phủ test classes. Nếu một module bị exclude, report phải nói rõ. Khi thêm module vào scan, findings xuất hiện có thể là **newly observed** chứ không nhất thiết là lỗi vừa được thêm vào source.

Có thể dùng baseline riêng theo module/issue family nếu công cụ hoặc quy trình hỗ trợ; quan trọng là việc matching có thể truy vết và không vô tình bỏ qua findings ở vùng mới được đưa vào scope.

### 5.3. Không cập nhật baseline tự động theo mọi PR

Nếu mỗi PR được phép tự thêm tất cả findings mới vào baseline, ratchet mất ý nghĩa. Baseline update cần:

- Review thay đổi thêm/bớt findings;
- Xác định nguyên nhân finding mới;
- Có owner và lý do nếu giữ lại;
- Có approval phù hợp cho rủi ro cao;
- Ghi lịch sử/audit;
- Không thay thế remediation bằng việc mở rộng baseline.

## 6. Tạo inventory nợ chất lượng hiện hữu

Sau baseline, cần chuyển findings thành **inventory có thể quản lý**, không chỉ dashboard tổng số.

Một record backlog nên có:

| Trường | Mục đích |
|---|---|
| Finding ID/fingerprint | Nhận diện record qua scans |
| Tool/rule/version | Biết quy tắc nào phát hiện |
| Module/file/symbol | Xác định vùng code |
| Issue family | Nullness, injection, resource, API misuse... |
| Severity và confidence | Mức độ/cơ sở cảnh báo |
| Exposure/entry point | Có thể tiếp cận từ đâu |
| Impact/asset criticality | Hậu quả nếu xảy ra |
| Trace/evidence | Đường đi và điều kiện liên quan |
| Owner | Team/cá nhân xử lý |
| Priority/due date | Thứ tự và kế hoạch |
| Status | Open, investigating, accepted, fixed, verified |
| Exception/approval | Nếu có, liên kết record |
| Last verified scan | Scan nào xác nhận trạng thái |

### 6.1. Phân loại trạng thái

Nên tách:

- **Open:** chưa điều tra hoặc chưa sửa;
- **Confirmed:** đã xác nhận issue thật;
- **False positive:** có bằng chứng đường lỗi không khả thi hoặc rule model không phù hợp;
- **Needs model/config fix:** analyzer thiếu contract/source/sink model hoặc config sai;
- **Accepted risk:** được phê duyệt tạm thời;
- **In remediation:** đang sửa;
- **Fixed pending verification:** đã sửa code, chờ scan xác nhận;
- **Verified fixed:** scan mới đúng scope không còn finding và có kiểm tra liên quan;
- **Not observed:** không còn xuất hiện nhưng nguyên nhân chưa rõ.

Không gộp False positive, Accepted risk và Fixed thành một trạng thái Closed. Chúng có ý nghĩa và yêu cầu kiểm toán khác nhau.
## 7. Ưu tiên nợ theo rủi ro, không chỉ theo số lượng

Severity do analyzer gán là tín hiệu hữu ích, nhưng không đủ để xếp thứ tự xử lý. Một finding Medium trên endpoint công khai xử lý dữ liệu thanh toán có thể đáng ưu tiên hơn một finding High trong code test không được deploy. Ngược lại, một cảnh báo High có confidence thấp và không có đường thực thi khả thi cần được triage trước khi lên lịch remediation.

Các yếu tố nên xem xét:

| Yếu tố | Câu hỏi |
|---|---|
| **Impact** | Nếu xảy ra, có thể gây data loss, account takeover, outage hay sai lệch dữ liệu? |
| **Exploitability** | Kẻ tấn công/người dùng có thể kích hoạt qua đường thực thi nào? |
| **Exposure** | Entry point có public, internal-only, privileged hay unreachable? |
| **Asset criticality** | Module xử lý payment, identity, secrets, PII hay nghiệp vụ ít nhạy cảm? |
| **Confidence/evidence** | Trace có khả thi, contracts đầy đủ, finding đã được xác minh chưa? |
| **Reachability** | Code có được deploy/gọi trong cấu hình production không? |
| **Blast radius** | Một lỗi có ảnh hưởng nhiều tenants/modules/transactions không? |
| **Compensating controls** | Có validation, authorization, WAF, isolation hoặc monitoring giảm thiểu? |
| **Remediation effort** | Sửa một method hay cần migration nhiều API/schema? |
| **Regression risk** | Thay đổi có thể gây downtime hoặc phá compatibility không? |

### 7.1. Severity không đồng nghĩa priority

- **Severity** mô tả mức nghiêm trọng nếu property bị vi phạm.
- **Confidence** mô tả mức chắc chắn của finding hoặc trace theo tool/process.
- **Priority** là quyết định tổ chức về thứ tự xử lý, dựa trên rủi ro và bối cảnh.
- **Effort** là nguồn lực dự kiến để sửa, không phải mức độ nguy hiểm.

Không nên hạ severity của finding chỉ vì khó sửa. Hãy giữ raw severity và dùng priority/target date riêng để thể hiện kế hoạch.

### 7.2. Mô hình điểm rủi ro minh họa

Một nhóm có thể dùng thang điểm định tính 1–5 cho các yếu tố, ví dụ:

\[
RiskScore = Impact \times Exploitability \times Exposure \times Confidence
\]

Công thức trên **chỉ là heuristic nội bộ minh họa**, không phải chuẩn đo lường phổ quát. Việc nhân confidence có thể làm điểm của một rủi ro tiềm tàng giảm mạnh; với các issue nghiêm trọng, cần đặt **hard gates** độc lập thay vì để điểm tổng thấp che mất nguy cơ.

Một cách khác là dùng ma trận phân loại:

| Impact | Exposure/Exploitability | Nhóm xử lý gợi ý |
|---|---|---|
| Rất cao | Public/reachable, đường khai thác rõ | Critical: xử lý khẩn, escalation |
| Cao | Reachable qua authenticated flow | High: ưu tiên sprint gần nhất |
| Trung bình | Internal hoặc cần nhiều điều kiện | Medium: lên roadmap có owner |
| Thấp | Không reachable trong production hoặc tác động hạn chế | Low: xử lý khi chạm vùng code |
| Chưa rõ | Thiếu context/model/evidence | Investigate: làm rõ trước khi xếp hạng |

**Không gán Low chỉ vì analyzer chưa tìm thấy source.** Thiếu mô hình hoặc thiếu scope có thể là một khoảng trống kiểm tra.

### 7.3. Hard gates cho loại rủi ro bắt buộc

Một số issue families nên có policy riêng, ví dụ:

- SQL injection có source untrusted đi tới SQL execution;
- Authentication/authorization bypass;
- Secret exposure hoặc credential handling nghiêm trọng;
- Unsafe deserialization trong luồng nhận dữ liệu không tin cậy;
- Path traversal hoặc command injection có thể khai thác;
- Lỗi có thể gây mất dữ liệu hoặc làm hỏng integrity.

Danh sách này phải dựa trên threat model và nghiệp vụ thực tế. Hard gate có thể yêu cầu triage ngay cả khi finding là **existing**; baseline không phải lá chắn chống xử lý một rủi ro nghiêm trọng đã biết.

## 8. Triage theo evidence: xác nhận trước khi giao việc sửa

Một finding trong legacy code cần được hiểu trước khi biến thành ticket.

Quy trình triage gợi ý:

1. Xác nhận report thuộc đúng commit, module, JDK, classpath và tool version.
2. Kiểm tra rule ID và mô tả property.
3. Mở primary location và related locations.
4. Đọc CFG/call trace/source-to-sink path nếu tool cung cấp.
5. Kiểm tra branch conditions, exceptional edges và alias/heap effects.
6. Kiểm tra source/sink/sanitizer/contract models.
7. Xác định đường đi có reachable trong production config không.
8. Phân loại confirmed, false positive, model/config issue hoặc unknown.
9. Ghi impact, exposure, owner và kế hoạch.
10. Nếu sửa, tạo regression test/fixture để giữ hành vi an toàn.

### 8.1. Ví dụ SQL taint trong legacy application

~~~java
void search(Connection connection, String name)
        throws SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + name + "'";
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
~~~

Nếu `name` đến từ HTTP request, một taint analyzer có thể báo source-to-sink path. Khi triage cần kiểm tra:

- Request source thực tế;
- Controller/service/repository calls;
- Có sanitization đúng ngữ cảnh không;
- Sink có thực thi SQL dynamic không;
- Có framework model hoặc wrapper API bị thiếu không;
- Endpoint có được expose và có authorization nào không.

Một hướng remediation thường là parameterized query:

~~~java
void search(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.executeQuery();
    }
}
~~~

Binding tách SQL value khỏi query syntax. Nếu tên bảng/cột là dynamic identifier, placeholder thường không thay thế được identifier; cần allowlist và cấu trúc query an toàn phù hợp.

### 8.2. Ví dụ nullness và false positive

~~~java
String normalize(String input) {
    if (input == null) {
        return "";
    }
    return input.trim();
}

int length(String input) {
    return normalize(input).length();
}
~~~

Nếu analyzer báo dereference null tại `length`, cần kiểm tra:

- Có đúng method body/implementation được phân tích không?
- Có override hoặc dynamic dispatch khác không?
- Summary của `normalize` có được tính đúng không?
- Analyzer có thiếu library/framework contract hoặc cache stale không?
- Finding location có phải output từ bytecode cũ không?

Không suppress ngay trước khi xác minh call target và summary. Nếu checker không hiểu method contract, có thể bổ sung model/annotation phù hợp và kiểm thử lại.

### 8.3. Ví dụ resource leak

~~~java
InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
~~~

Method trả stream cho caller có thể **chuyển ownership** thay vì làm rò tài nguyên. Triage cần hiểu contract: caller chịu trách nhiệm đóng, hay method phải tự đóng? Rule chỉ nhìn thấy `open()` mà không có `close()` trong cùng method có thể báo potential leak nhưng không đủ context. Document ownership và kiểm tra callers trước khi phân loại.

## 9. Ưu tiên theo module và business criticality

Không phải mọi module có cùng mức phơi nhiễm.

Một bảng phân loại minh họa:

| Module | Vai trò | Mức ưu tiên mặc định gợi ý | Lý do cần xác minh |
|---|---|---|---|
| Identity/authentication | Login, tokens, authorization | Rất cao | Account takeover, privilege escalation |
| Payment/billing | Giao dịch và số dư | Rất cao | Financial integrity, fraud |
| Public API/web | Input từ bên ngoài | Cao | Attack surface rộng |
| Persistence | SQL, data mapping, transactions | Cao | Injection, corruption, data loss |
| Admin tooling | Quyền vận hành | Cao | Privileged actions |
| Internal batch | Scheduled processing | Theo data sensitivity | Có thể xử lý lượng dữ liệu lớn |
| Reporting | Read-only reports | Theo PII/exposure | Data leakage và privacy |
| Test utilities | Chỉ dùng test | Thấp hơn với production risk | Vẫn có thể ảnh hưởng CI/supply chain |

Bảng này chỉ giúp **định hướng triage**. Một test utility có thể vẫn chứa secret hoặc chạy trong pipeline đặc quyền; một internal batch có thể gây ảnh hưởng rất lớn nếu xử lý hàng triệu bản ghi.

### 9.1. Ownership theo code boundaries

Finding nên được giao cho team có khả năng sửa đúng module và hiểu contract. Có thể dùng CODEOWNERS, module ownership hoặc service ownership registry. Nếu finding đi xuyên module, cần một owner điều phối và các owner phụ trách từng boundary.

Không giao một ticket “fix all nullness findings” cho một nhóm không sở hữu các modules liên quan. Chia theo issue family/module có thể giúp thực thi, nhưng giữ liên kết đến **root cause chung** nếu nhiều findings xuất phát từ cùng một API contract.

## 10. Chia backlog theo nhóm remediation

Không phải mỗi finding là một task độc lập. Nhiều findings có thể được giải quyết bởi một thay đổi nền tảng:

- Bổ sung nullness contracts cho một library wrapper;
- Thay API dùng chung bằng prepared statements;
- Tạo helper quản lý resource theo try-with-resources;
- Chuẩn hóa authentication/authorization middleware;
- Nâng dependency đã có security fix;
- Sửa source/sink model để loại false positives;
- Tạo migration cho một API cũ có unsafe defaults.

### 10.1. Gom nhóm theo root cause

| Nhóm | Ví dụ | Lợi ích |
|---|---|---|
| **Rule family** | Nullness, taint, resource | Đào tạo và remediation chuyên biệt |
| **Shared API/root cause** | Wrapper trả nullable, unsafe query helper | Sửa một nơi, giảm nhiều findings |
| **Module/team** | Payment, identity, reporting | Rõ ownership và capacity |
| **Attack surface** | Public HTTP, admin endpoint | Ưu tiên exposure |
| **Migration wave** | Java version, dependency upgrade | Gắn với roadmap kỹ thuật |
| **Confidence/model gap** | Unresolved framework sources | Cải thiện analyzer trước khi sửa code |

Gom nhóm không được làm mất từng finding identity. Sau remediation phải scan lại để biết **những record nào thực sự biến mất**.

### 10.2. Phân biệt sửa code với sửa mô hình analyzer

Một finding có thể biến mất vì:

- Code được sửa đúng;
- Rule bị disable;
- File bị exclude;
- Suppression được thêm;
- Analyzer model được cập nhật và chứng minh đường báo là false positive;
- Scope scan bị thu hẹp.

Chỉ trường hợp đầu là remediation code. Trường hợp cập nhật model có thể là **remediation cho false positive**, nhưng phải lưu evidence và chạy regression tests. Các trường hợp còn lại thay đổi cách quan sát/hiển thị, không được tính như lỗi đã sửa.

## 11. Chặn findings mới trên pull request
Một cách triển khai phổ biến là phân tích trên toàn scope cần thiết, sau đó **đối chiếu findings hiện tại với baseline hoặc trạng thái của merge base** để nhận diện những findings mới. Không nên chỉ quét những dòng diff mà bỏ qua tác động liên phương thức.

### 11.1. Delta analysis không đồng nghĩa diff-only scanning

Giả sử PR thay đổi method `Repository.findUser`. Finding SQL injection có thể nằm ở một method khác trong cùng call chain hoặc ở caller. Một analyzer chỉ kiểm tra file diff có thể không thấy tác động này nếu không có incremental dependency analysis.

Cần phân biệt:

- **Diff-only scan:** chỉ đưa file/dòng thay đổi vào analyzer. Nhanh nhưng có thể bỏ lỡ tác động ngoài diff.
- **Whole-scope scan + baseline comparison:** phân tích toàn phạm vi, rồi phân loại new/existing. Tốn thời gian hơn nhưng dễ diễn giải.
- **Incremental dependency-aware scan:** phân tích phần bị ảnh hưởng theo dependency graph, có thể hiệu quả nếu engine bảo đảm invalidation đúng.
- **Changed-code finding policy:** chỉ block findings có location/trace liên quan vùng thay đổi. Cần định nghĩa liên quan thế nào, đặc biệt với multi-location findings.

Một finding có primary location cũ nhưng trace đi qua method vừa sửa vẫn có thể là **finding mới về mặt ngữ nghĩa**. Nếu gate chỉ so primary line, nó có thể bỏ sót.

### 11.2. Chọn baseline phù hợp cho pull request

Một PR thường so với merge base hoặc target branch. Cần quyết định:

- Baseline là snapshot gần nhất của target branch đã được scan hoàn tất?
- Baseline được tạo trên commit merge base hay một release snapshot?
- Nếu target branch tiến lên trong lúc PR mở, có rebase/recompute không?
- Nếu rule version đổi, baseline có migration hoặc full rescan không?
- Finding do thay đổi dependency/build config được phân loại new ra sao?

Không so với baseline bất kỳ chỉ vì nó là file gần nhất trong workspace. Phải ghi **baseline ID, source commit, analyzer/ruleset versions và scope**.

### 11.3. Ví dụ gate logic ở mức khái niệm

~~~text
if requiredScan.status != COMPLETE:
    gate = INCOMPLETE
else:
    findings = normalize(allRequiredReports)
    delta = compare(findings, approvedBaseline)
    violations = applyPolicy(delta.newFindings, gatePolicy)

    if violations is not empty:
        gate = FAIL
    else:
        gate = PASS
~~~

Đây là pseudocode. Trong hệ thống thực, cần xác định rõ suppression, exception và severity filtering được áp dụng ở bước nào. Không cho phép lỗi parse report, timeout hoặc missing module biến thành một danh sách findings rỗng.

### 11.4. Gate theo loại thay đổi

| Thay đổi | Gate gợi ý |
|---|---|
| Source code trong module payment | Không có new Critical/High security findings |
| Thay dependency/JDK | Scan rộng hơn và kiểm tra dependency-related findings |
| Thay build/analyzer config | Review scope/rule changes; không tự baseline findings mới |
| Thêm generated source | Bảo đảm generated output nằm trong scan scope |
| Chỉ sửa documentation | Có thể bỏ qua compile-dependent scan nếu policy xác định rõ, nhưng không bỏ qua required repository checks |
| Thay source/sink models | Re-evaluate affected findings và review baseline migration |

Không nên tạo ngoại lệ rộng dựa trên tên file hoặc commit message mà không có policy có thể kiểm toán.


## 12. Xác minh remediation và đóng nợ đúng cách

Một ticket không nên chuyển sang Verified fixed chỉ vì developer commit một bản sửa hoặc xóa dòng bị cảnh báo.

Quy trình:

1. Ghi finding fingerprint và baseline reference.
2. Sửa nguyên nhân trong code/config hoặc cập nhật analyzer model nếu đã xác minh false positive.
3. Viết unit/integration/security regression test phù hợp.
4. Chạy analyzer trên đúng commit và toàn bộ affected scope.
5. Xác nhận scan COMPLETE và report đúng artifact.
6. Kiểm tra finding không còn match.
7. Kiểm tra các related findings/callers không phát sinh vấn đề mới.
8. Cập nhật ticket và baseline lifecycle.
9. Giữ evidence: commit, test results, scan ID, reviewer.

### 12.1. “Không còn thấy” khác “đã fixed”

Một finding biến mất có thể do:

- Module bị loại khỏi scan;
- Rule bị disable;
- Severity threshold đổi;
- Fingerprint đổi;
- Scanner fail/timeout;
- Suppression mới;
- Code được sửa thật.

Chỉ đóng nợ sau khi biết nguyên nhân. Trạng thái `NOT_OBSERVED` phù hợp khi chưa xác minh; `VERIFIED_FIXED` cần bằng chứng scan/test.

### 12.2. Regression fixtures giữ chất lượng sau remediation

Khi sửa SQL injection, giữ fixture positive/negative cho source-to-sink path. Khi sửa resource leak, giữ test exceptional path. Khi sửa nullness, giữ case direct và interprocedural. Điều này giúp phát hiện lỗi tái phát khi nâng analyzer, refactor hoặc thay framework.

## 13. Metrics theo dõi ratchet và debt reduction

Không chỉ nhìn tổng findings. Một dashboard có thể chia:

| Metric | Ý nghĩa |
|---|---|
| Current total findings | Tồn đọng quan sát được trong scope |
| New findings per PR/release | Nợ mới phát sinh |
| Existing findings | Findings còn tồn tại và match baseline |
| Confirmed true issues | Findings đã được xác nhận là vấn đề thật |
| Verified fixed | Findings đã được scan/test xác nhận sửa |
| False-positive rate | Tỷ lệ finding được review là false positive, theo cách đếm đã định nghĩa |
| Accepted risks | Rủi ro còn tồn tại nhưng được phê duyệt |
| Expired exceptions | Ngoại lệ hết hạn chưa xử lý |
| Critical/high aging | Thời gian tồn tại của findings ưu tiên cao |
| Debt by risk band | Phân bố backlog theo rủi ro |
| Scan completeness | Tỷ lệ runs hoàn tất trên scope bắt buộc |
| Triage lead time | Thời gian từ finding tới disposition |
| Remediation lead time | Thời gian từ xác nhận tới verified fixed |
| Reopened findings | Findings tái xuất hiện sau khi đã đóng |

### 13.1. Đo xu hướng thay vì snapshot

Một báo cáo tháng nên cho biết:

~~~text
Opening confirmed debt: 420
New confirmed issues:   18
Verified fixed:         55
Reclassified false positive: 12
Accepted risks still active: 9
Closing confirmed debt: 383
~~~

Đây là ví dụ. Không tính `reclassified false positive` như remediation code. Cần thống nhất công thức:

\[
ClosingDebt = OpeningDebt + NewConfirmed - VerifiedFixed - ReclassifiedFP
\]

Nếu accepted risks vẫn là issue thật, chúng **vẫn nằm trong confirmed debt**. Không trừ accepted risks khỏi tổng debt chỉ vì approval còn hiệu lực.

### 13.2. Đặt guardrail chống gaming metrics

Một nhóm có thể làm số findings giảm bằng cách:

- Tắt rules;
- Mở rộng exclusions;
- Suppress hàng loạt;
- Đưa findings mới vào baseline;
- Thu hẹp scan scope;
- Nâng severity threshold;
- Không chạy scanner khi build fail.

Do đó, metrics phải đi cùng **scan scope, tool/ruleset versions, completion status, suppression/exclusion counts và baseline change audit**. Một biểu đồ giảm đẹp nhưng scope bị thu hẹp không phải tiến bộ chất lượng.

## 14. Tích hợp policy vào IDE, build và CI

Chiến lược legacy chỉ bền vững khi developer nhận feedback ở nơi họ làm việc, còn CI là nơi thực thi policy chung.

### 14.1. IDE và local feedback

- Bật các rule có noise thấp và feedback nhanh trước;
- Hiển thị finding tại source location cùng rule ID và hướng dẫn;
- Cho phép xem trace hoặc related locations khi tool hỗ trợ;
- Dùng suppression có lý do và phạm vi nhỏ;
- Không hiển thị baseline match như thể finding đã được sửa;
- Phân biệt cảnh báo local với gate cuối cùng trên toàn module.

IDE thường không có toàn bộ môi trường CI, vì vậy trạng thái “không thấy warning trong file đang mở” không chứng minh repository scan sạch.

### 14.2. Gradle/Maven build

Một pipeline Java có thể tổ chức:

~~~text
generate sources
    -> compile main/test
        -> source checks
        -> compiler-integrated checks
        -> bytecode analysis
            -> normalize reports
                -> baseline comparison
                    -> quality gate
~~~

Task dependencies phải theo đúng input của plugin:

- Source checker cần generated source nếu policy bao gồm code sinh;
- Compiler checker chạy trong compilation;
- Bytecode checker cần class files/JAR tương ứng;
- Baseline comparison cần report đã normalize;
- Gate cần status của mọi scanner bắt buộc.

Không mặc định mọi plugin dùng cùng task names hoặc đã tự gắn vào lifecycle `check`/`verify`. Kiểm tra plugin version, task graph và output paths thực tế.

### 14.3. Pull request CI và nightly/full scan

| Pipeline | Mục tiêu | Kết quả cần |
|---|---|---|
| IDE/local | Feedback sớm | Diagnostics nhanh, có hướng dẫn |
| PR | Chặn nợ mới | Delta findings, scan completeness, gate |
| Main branch | Xác nhận trạng thái sau merge | Report đầy đủ và cập nhật inventory |
| Nightly/weekly | Phân tích rộng, cập nhật nợ | Full-scope findings, trend và aging |
| Release | Xác minh rủi ro trước deploy | Full scan theo policy và review exceptions |

Nếu PR dùng incremental scan, nightly/full scan có thể kiểm tra lại toàn bộ modules và dependencies. Kết quả nightly không nên tự động thay baseline của PR nếu không có quy trình review.

### 14.4. Pseudocode cho quality gate

~~~text
requiredScans = runConfiguredAnalyzers()

if any(requiredScans.status != COMPLETE):
    publishReportsAndDiagnostics()
    return INCOMPLETE

current = normalize(requiredScans.reports)
delta = compareWithApprovedBaseline(current)

newCritical = delta.new where severity == CRITICAL
newHigh = delta.new where severity == HIGH
expiredExceptions = findExpiredExceptions()

if newCritical not empty:
    return FAIL
if policy.blocksNewHigh and newHigh not empty:
    return FAIL
if expiredExceptions not empty:
    return FAIL_OR_REVIEW according to policy

return PASS
~~~

Đây là pseudocode, không phải implementation cụ thể. Trong thực tế, phải xác định các exception hợp lệ có được áp dụng cho từng issue family hay không và hard gates nào không cho phép override.

## 15. Ví dụ policy theo giai đoạn

Một cấu hình minh họa có thể mô tả:

~~~yaml
quality_policy:
  version: "legacy-ratchet-v1"
  required_scan_status: "COMPLETE"
  baseline:
    id: "legacy-main-baseline"
    update_requires_review: true
  pull_request:
    block_new:
      - severity: "CRITICAL"
        families: ["security", "data-integrity"]
      - severity: "HIGH"
        families: ["security"]
        modules: ["web", "identity", "payment", "persistence"]
    warn_new:
      - severity: "MEDIUM"
        action: "create_or_update_backlog"
      - severity: "LOW"
        action: "report"
  exceptions:
    require_owner: true
    require_approver: true
    require_expiry: true
    max_scope: "finding"
  debt_targets:
    critical: "immediate_triage"
    high: "next_planned_sprint"
    medium: "risk_based_quarterly_plan"
~~~

Đây là **ví dụ chính sách**, không phải schema của Gradle, Maven hay scanner. Các giá trị thời hạn cần được tổ chức thống nhất theo threat model, SLA, release risk và capacity.

### 15.1. Tránh policy mâu thuẫn

Ví dụ policy vừa ghi `required_scan_status: COMPLETE`, vừa cho phép build PASS khi SpotBugs bị skip sẽ tự mâu thuẫn. Cần định nghĩa rõ:

- Scanner nào bắt buộc cho mỗi module;
- Khi nào một scanner được phép NOT_APPLICABLE;
- Ai phê duyệt việc thay đổi scope;
- Khi analyzer lỗi hạ tầng thì gate là FAIL hay INCOMPLETE;
- Khi nào retry được phép;
- Những issue families nào không thể override.

## 16. Kế hoạch 30/60/90 ngày (mẫu tham khảo)

| Giai đoạn | Công việc chính | Bằng chứng hoàn thành |
|---|---|---|
| **0–30 ngày** | Inventory, xác minh scope, baseline, triage critical, PR report-only | Baseline reviewed, owner map, scan manifest |
| **31–60 ngày** | Block new critical, remediation high-risk, exceptions có expiry | PR gate hoạt động, tickets có owner/deadline |
| **61–90 ngày** | Mở rộng high-risk rules, giảm systemic causes, full scan đối chứng | Debt trend giảm, completeness được theo dõi |
| **Sau 90 ngày** | Mở rộng policy theo issue family, giảm exceptions, nâng ruleset | Ratchet ổn định, roadmap cập nhật định kỳ |

Đây chỉ là nhịp tham khảo. Một hệ thống lớn hoặc có nhiều critical findings có thể cần lâu hơn; một dự án nhỏ đã có toolchain tốt có thể nhanh hơn. Đừng lấy mốc thời gian làm KPI nếu chưa xác định scope và năng lực nhóm.


Một cách triển khai phổ biến là phân tích trên toàn scope cần thiết, sau đó **đối chiếu findings hiện tại với baseline hoặc trạng thái của merge base** để nhận diện những findings mới. Không nên chỉ quét những dòng diff mà bỏ qua tác động liên phương thức.

### 11.1. Delta analysis không đồng nghĩa diff-only scanning

Giả sử PR thay đổi method `Repository.findUser`. Finding SQL injection có thể nằm ở một method khác trong cùng call chain hoặc ở caller. Một analyzer chỉ kiểm tra file diff có thể không thấy tác động này nếu không có incremental dependency analysis.

Cần phân biệt:

- **Diff-only scan:** chỉ đưa file/dòng thay đổi vào analyzer. Nhanh nhưng có thể bỏ lỡ tác động ngoài diff.
- **Whole-scope scan + baseline comparison:** phân tích toàn phạm vi, rồi phân loại new/existing. Tốn thời gian hơn nhưng dễ diễn giải.
- **Incremental dependency-aware scan:** phân tích phần bị ảnh hưởng theo dependency graph, có thể hiệu quả nếu engine bảo đảm invalidation đúng.
- **Changed-code finding policy:** chỉ block findings có location/trace liên quan vùng thay đổi. Cần định nghĩa liên quan thế nào, đặc biệt với multi-location findings.

Một finding có primary location cũ nhưng trace đi qua method vừa sửa vẫn có thể là **finding mới về mặt ngữ nghĩa**. Nếu gate chỉ so primary line, nó có thể bỏ sót.

### 11.2. Chọn baseline phù hợp cho pull request

Một PR thường so với merge base hoặc target branch. Cần quyết định:

- Baseline là snapshot gần nhất của target branch đã được scan hoàn tất?
- Baseline được tạo trên commit merge base hay một release snapshot?
- Nếu target branch tiến lên trong lúc PR mở, có rebase/recompute không?
- Nếu rule version đổi, baseline có migration hoặc full rescan không?
- Finding do thay đổi dependency/build config được phân loại new ra sao?

Không so với baseline bất kỳ chỉ vì nó là file gần nhất trong workspace. Phải ghi **baseline ID, source commit, analyzer/ruleset versions và scope**.

### 11.3. Ví dụ gate logic ở mức khái niệm

~~~text
if requiredScan.status != COMPLETE:
    gate = INCOMPLETE
else:
    findings = normalize(allRequiredReports)
    delta = compare(findings, approvedBaseline)
    violations = applyPolicy(delta.newFindings, gatePolicy)

    if violations is not empty:
        gate = FAIL
    else:
        gate = PASS
~~~

Đây là pseudocode. Trong hệ thống thực, cần xác định rõ suppression, exception và severity filtering được áp dụng ở bước nào. Không cho phép lỗi parse report, timeout hoặc missing module biến thành một danh sách findings rỗng.

### 11.4. Gate theo loại thay đổi

| Thay đổi | Gate gợi ý |
|---|---|
| Source code trong module payment | Không có new Critical/High security findings |
| Thay dependency/JDK | Scan rộng hơn và kiểm tra dependency-related findings |
| Thay build/analyzer config | Review scope/rule changes; không tự baseline findings mới |
| Thêm generated source | Bảo đảm generated output nằm trong scan scope |
| Chỉ sửa documentation | Có thể bỏ qua compile-dependent scan nếu policy xác định rõ, nhưng không bỏ qua required repository checks |
| Thay source/sink models | Re-evaluate affected findings và review baseline migration |

Không nên tạo ngoại lệ rộng dựa trên tên file hoặc commit message mà không có policy có thể kiểm toán.

## 17. Lộ trình giảm nợ theo rủi ro

Sau khi baseline và gate đã hoạt động, cần một roadmap có thể thực hiện. Một kế hoạch minh họa:

~~~text
Wave 0 — Establish trust
  - Verify scan scope and tool configuration
  - Triage critical findings and obvious false positives
  - Create reviewed baseline and ownership map

Wave 1 — Protect new changes
  - Block new Critical security findings
  - Require scan completeness
  - Add PR feedback and exception process

Wave 2 — Address exposed high-risk debt
  - Public API, identity, payment, persistence
  - SQL injection, auth bypass, unsafe deserialization
  - Assign owners and due dates

Wave 3 — Reduce systemic causes
  - Shared unsafe APIs and library contracts
  - Resource lifecycle patterns
  - Dependency and framework migrations

Wave 4 — Expand quality ratchet
  - Block new High/Medium findings by family
  - Increase module coverage
  - Reduce exceptions and suppression scope

Wave 5 — Continuous improvement
  - Retire fixed baseline entries
  - Review risk acceptances and expired exceptions
  - Tune rules and measure trend
~~~

Lộ trình cần được điều chỉnh theo threat model, release calendar, team capacity và độ ổn định của analyzer. Không hứa xử lý một tỷ lệ findings cố định nếu chưa biết effort và dependencies.

### 17.1. Chia theo sprint và capacity

Một sprint có thể dành một phần capacity cố định cho nợ chất lượng, ví dụ:

- Một nhóm sửa critical/high security findings;
- Một nhóm xử lý root causes dùng chung;
- Các team module xử lý medium findings khi chạm vùng code;
- Một người phụ trách analyzer models/false-positive triage;
- CI owners bảo đảm reports và gates đáng tin.

Tỷ lệ capacity là quyết định quản lý, không có con số chung phù hợp mọi dự án. Nếu backlog không giảm dù team liên tục “đóng tickets”, hãy kiểm tra findings được đóng do remediation hay chỉ do suppression/exclusion/baseline changes.

### 17.2. Ưu tiên root cause có leverage cao

Ví dụ 40 SQL injection findings có thể đến từ một helper legacy nối chuỗi SQL. Sửa helper hoặc migration API đúng cách có thể loại bỏ nhiều findings và ngăn lỗi mới. Một nhóm 60 nullness warnings có thể xuất phát từ một wrapper trả nullable nhưng thiếu contract.

Ưu tiên root cause giúp giảm nợ nhanh hơn sửa từng dòng riêng lẻ, nhưng cần:

- Xác minh tất cả callers;
- Đánh giá backward compatibility;
- Viết tests cho behavior;
- Migration theo từng module nếu API dùng rộng;
- Scan lại toàn bộ affected scope;
- Giữ danh sách findings liên quan để xác nhận coverage.

## 18. Case study: áp dụng ratchet cho ứng dụng Java nhiều module

Giả sử một hệ thống thương mại điện tử có các module:

~~~text
identity/
web-api/
catalog/
checkout/
payment/
persistence/
batch/
reporting/
~~~

Lần scan đầu trên commit đã chốt có kết quả minh họa:

| Nhóm | Critical | High | Medium | Low | Tổng |
|---|---:|---:|---:|---:|---:|
| Security/data flow | 4 | 38 | 72 | 20 | 134 |
| Nullness/API misuse | 1 | 22 | 180 | 250 | 453 |
| Resource lifecycle | 0 | 12 | 68 | 94 | 174 |
| Code quality/style | 0 | 0 | 240 | 1,100 | 1,340 |
| **Tổng** | **5** | **72** | **560** | **1,464** | **2,101** |

Các con số chỉ dùng để minh họa. Scan phải complete và scope phải được ghi lại trước khi tạo baseline.

### 18.1. Bước đầu: xác minh những findings nghiêm trọng

Nhóm không lập tức chặn toàn bộ 2.101 findings. Họ ưu tiên:

1. Xác minh 5 Critical;
2. Triage 72 High;
3. Kiểm tra các đường từ public API/identity/payment đến database;
4. Xác định những findings do thiếu framework models;
5. Tách false positives có evidence khỏi findings chưa điều tra.

Nếu 2 trong 4 security findings có đường HTTP-to-SQL thực tế ở payment, chúng được xử lý khẩn. Nếu một finding resource leak là ownership transfer có contract rõ và caller đóng ở mọi paths, nó có thể được phân loại false positive sau review và regression fixture.

### 18.2. Bước hai: tạo baseline đã review

Baseline được tạo từ commit cố định với:

- 8 modules trong scope;
- Main source sets và bytecode outputs;
- JDK/dependency lockfile đã pin;
- Analyzer/ruleset versions;
- Generated sources policy;
- Exclusions được review;
- Report digest và scan status COMPLETE.

Những findings đã được xác minh không tự biến thành risk acceptance. Baseline chỉ cho biết chúng đã tồn tại ở mốc này.

### 18.3. Bước ba: bật gate theo rủi ro

Trong giai đoạn đầu:

- Block new Critical security/data-integrity findings ở mọi module production;
- Block new High security findings trong identity, web-api, checkout, payment và persistence;
- Yêu cầu scan complete trên modules bắt buộc;
- Các new Medium findings tạo backlog item có owner;
- New Low findings được báo cáo và theo dõi theo issue family;
- Mọi exception cần owner, approver, evidence và expiry.

Nhóm không block toàn bộ style findings ngay nếu ruleset chưa ổn định; họ bắt đầu ở report-only, xử lý noise và sau đó mở rộng ratchet.

### 18.4. Bước bốn: xử lý root causes

Review phát hiện:

- Nhiều SQL findings xuất phát từ một legacy query helper;
- Nhiều nullness warnings đến từ một adapter API thiếu contract;
- Resource findings tập trung trong một import pipeline;
- Style findings phân bố rộng nhưng có thể tự động sửa theo batch.

Roadmap:

| Đợt | Hạng mục | Tiêu chí hoàn thành |
|---|---|---|
| 1 | Thay query helper bằng parameter binding | Regression tests và full-scope scan không còn affected SQL findings |
| 2 | Bổ sung nullness contracts và sửa callers | Caller summaries cập nhật, false-positive fixtures pass |
| 3 | Chuẩn hóa resource ownership | Exceptional-path tests và scan xác nhận |
| 4 | Auto-format/lint theo module | Ruleset ổn định, new style findings bị gate |
| 5 | Xử lý Medium/Low theo ownership | Backlog aging giảm, exceptions được review |

### 18.5. Bước năm: đo kết quả đúng cách

Sau một chu kỳ, report có thể cho biết:

~~~text
Baseline findings:               2,101
New confirmed findings:             24
Verified fixed:                    310
Reclassified false positives:       45
Accepted risks still active:         7
Current confirmed debt:           1,770
Required scans complete:          100%
New Critical findings:                0
New High security findings:           0
~~~

Đây là số liệu giả định. `Reclassified false positives` không phải 45 bug đã sửa; `Accepted risks` vẫn là residual risk. Quan trọng hơn, scan scope và ruleset phải không bị thu hẹp để tạo ra xu hướng giảm giả.

## 19. Vai trò và trách nhiệm vận hành

Ratchet không thể chỉ thuộc về người quản trị scanner. Cần phân công rõ:

| Vai trò | Trách nhiệm |
|---|---|
| **Engineering lead** | Phê duyệt policy, capacity và hard gates |
| **Security/AppSec** | Định nghĩa threat model, review critical/high, source/sink models |
| **Module owner** | Triage và remediation backlog trong module |
| **Analyzer maintainer** | Tool versions, rulesets, models, false-positive tuning |
| **CI/build owner** | Task wiring, scan completeness, report publishing, gate behavior |
| **Risk approver** | Phê duyệt residual risk theo thẩm quyền và expiry |
| **Developer/PR author** | Sửa findings mới, cung cấp context và tests |

### 19.1. Quy tắc escalation

Một quy trình escalation nên chỉ rõ:

- Critical finding có đường khai thác rõ: thông báo ngay cho security owner và module owner;
- High finding trên public/auth/payment path: có deadline triage ngắn theo SLA nội bộ;
- Scan incomplete trên required scope: gate không được báo PASS;
- Exception sắp hết hạn: thông báo owner/approver và lên kế hoạch remediation;
- Baseline change lớn hoặc rule disable: cần review độc lập;
- Finding tái xuất hiện sau Verified fixed: mở lại ticket và điều tra regression.

Các SLA cụ thể phải do tổ chức đặt theo mức rủi ro, yêu cầu pháp lý, khách hàng và khả năng vận hành. Không có một bộ thời hạn đúng cho mọi sản phẩm.

### 19.2. Chính sách thay đổi baseline và ruleset

Baseline/ruleset là một phần của quality control, vì vậy thay đổi cần review:

- Ai được phép cập nhật baseline?
- Có yêu cầu giải thích cho mỗi finding mới được thêm không?
- Ai phê duyệt disable/exclude rule?
- Có lưu diff giữa baseline trước/sau?
- Có chạy full scan khi thay analyzer version?
- Có test fixtures để xác minh rule behavior?
- Có thể rollback nếu gate bị noisy hoặc bỏ sót?

Không để người sửa finding tự phê duyệt việc baseline chính finding ấy nếu policy yêu cầu separation of duties.

## 20. Quản lý exceptions có thời hạn



Không phải mọi finding mới đều có thể sửa ngay trong PR. Tuy nhiên, ngoại lệ cần hẹp, minh bạch và có thời hạn.

Một exception record minh họa:

~~~yaml
exception:
  id: "EX-2026-0042"
  finding_fingerprint: "<finding-id>"
  rule_id: "POSSIBLE_RESOURCE_LEAK"
  scope:
    module: "legacy-import"
    symbol: "Importer.openLegacyStream"
  reason: "Ownership is transferred to caller under documented API contract"
  evidence: "Caller closes stream in all supported paths"
  owner: "import-platform-team"
  approver: "engineering-security-owner"
  compensating_controls:
    - "Caller lifecycle regression test"
  created_at: "<date>"
  expires_at: "<date>"
  review_trigger:
    - "API ownership contract changes"
    - "Module migration completes"
~~~

Đây là ví dụ minh họa, không phải schema chung. Với finding thật có severity cao, exception cần approval đúng thẩm quyền và có kiểm soát rủi ro.

### 20.1. Exception phải có phạm vi nhỏ

Ưu tiên theo thứ tự:

1. Finding fingerprint cụ thể;
2. Method/symbol cụ thể;
3. File cụ thể nếu không có identity tốt hơn;
4. Module/rule scope chỉ khi có lý do và thời hạn rõ.

Tránh suppress cả package/module cho một finding đơn lẻ. Scope càng rộng thì càng dễ che những findings mới không liên quan.

### 20.2. Hết hạn phải có hành vi xác định

Khi exception hết hạn:

- Finding trở lại gate theo policy;
- Owner được thông báo trước thời hạn;
- Có thể gia hạn chỉ sau review và bằng chứng cập nhật;
- Không tự động kéo dài vô thời hạn vì ticket chưa hoàn thành.

Nếu platform không hỗ trợ expiry tự động, cần job/report kiểm tra expiry và người chịu trách nhiệm.

### 20.3. Risk acceptance không nên dùng để né hard gate

Một risk acceptance hợp lệ là quyết định có thẩm quyền về **residual risk**, không phải cách làm cho một finding biến mất khỏi báo cáo. Với các vấn đề Critical, policy có thể không cho phép exception ở một số điều kiện; điều này phải được xác định bởi threat model và governance của tổ chức.
## 21. Anti-patterns khi áp dụng static analysis vào dự án cũ

Những cách làm sau thường khiến ratchet mất tác dụng hoặc tạo ra cảm giác an toàn sai:

1. **Bật tất cả rules và block ngay:** backlog quá lớn làm mọi PR thất bại; nhóm dễ tắt công cụ thay vì xử lý có lộ trình.
2. **Baseline mọi findings mà không triage:** finding nghiêm trọng mới có thể bị coi là existing hoặc được hợp thức hóa mà không review.
3. **Chỉ quét diff:** bỏ qua tác động liên phương thức và thay đổi dependency có thể tạo lỗi ở caller khác.
4. **Coi finding biến mất là fixed:** có thể do exclude, suppression, đổi fingerprint hoặc scan incomplete.
5. **Dùng severity làm priority duy nhất:** bỏ qua exposure, asset criticality và exploitability.
6. **Suppress rộng:** một annotation/package exclusion có thể che findings mới không liên quan.
7. **Exception không expiry:** risk acceptance tạm thời trở thành trạng thái vĩnh viễn.
8. **Không có owner:** backlog tồn tại nhưng không ai chịu trách nhiệm.
9. **Không có full-scope verification:** incremental scan thiếu invalidation có thể bỏ sót lỗi.
10. **Đếm false positives như remediation:** dashboard giảm nhưng code không thay đổi.
11. **Tắt rules để giảm noise:** số liệu đẹp hơn nhưng coverage giảm.
12. **Cho phép gate PASS khi scanner skip:** missing results bị hiểu nhầm thành clean scan.
13. **Không giữ raw reports:** khó điều tra baseline matching hoặc rule upgrades.
14. **Không review baseline changes:** PR có thể thêm finding mới vào baseline để né gate.
15. **Đánh đồng risk acceptance với bug fix:** quyết định quản trị không loại bỏ nguyên nhân kỹ thuật.

### 21.1. Những tín hiệu cho thấy ratchet đang bị gaming

- Findings mới gần như bằng 0 nhưng exclusions/suppressions tăng mạnh;
- Tổng nợ giảm đúng lúc scan scope bị thu hẹp;
- Critical findings chuyển sang Low mà không có evidence thay đổi;
- Baseline được cập nhật thường xuyên nhưng không có reviewer;
- Tỷ lệ scan complete giảm hoặc report thiếu;
- Ticket đóng nhanh nhưng không có commit/test/scan evidence;
- Exception hết hạn liên tục được gia hạn mà không có kế hoạch remediation.

Khi thấy những tín hiệu này, review **cấu hình và governance** trước khi kết luận codebase đã cải thiện.

## 22. Bài tập thực hành

### Bài 1 — Baseline hay remediation?

Một finding SQL injection có trong baseline. PR mới không sửa method đó và CI phân loại nó là existing.

**Hỏi:** Finding đã được khắc phục chưa? Backlog và gate nên thể hiện gì?

### Bài 2 — New Critical trong code legacy

Một PR chỉ sửa UI nhưng full scan phát hiện một SQL injection Critical mới trong module persistence do thay đổi ở shared helper.

**Hỏi:** Có thể cho merge vì finding nằm ngoài file UI không? Cần kiểm tra đường ảnh hưởng nào?

### Bài 3 — Scan incomplete

SpotBugs bị skip vì compilation thất bại, nhưng source scanner hoàn tất và báo 0 findings.

**Hỏi:** Overall gate nên là PASS, FAIL hay INCOMPLETE? Vì sao?

### Bài 4 — Severity và priority

Một finding High nằm trong code test không deploy; một finding Medium ở public API xử lý PII có trace đáng tin.

**Hỏi:** Có thể ưu tiên finding nào trước? Những thông tin nào còn cần xác minh?

### Bài 5 — False positive do ownership

Một method mở InputStream và trả cho caller. Caller đóng stream trong mọi paths theo API contract.

**Hỏi:** Trước khi suppress resource leak, cần evidence nào? Nên dùng trạng thái backlog nào?

### Bài 6 — Exception quá rộng

Một team suppress toàn bộ rule RESOURCE_LEAK trong package import để xử lý một finding.

**Hỏi:** Rủi ro của scope này là gì? Cách thay thế?

### Bài 7 — Baseline update không review

Một PR thêm 15 fingerprints mới vào baseline, không có tickets hoặc approval.

**Hỏi:** Vì sao điều này phá ratchet? Cần quy trình nào?

### Bài 8 — Root cause chung

Có 35 SQL injection findings do cùng một helper nối chuỗi SQL được dùng ở nhiều module.

**Hỏi:** Nên lập 35 task độc lập hay tìm một remediation có leverage? Cần kiểm tra callers ra sao?

### Bài 9 — Changed-code gate

Primary location của finding nằm ở method cũ, nhưng trace đi qua callee vừa sửa trong PR.

**Hỏi:** Nếu gate chỉ so line trong diff thì có thể xảy ra gì? Nên xử lý identity/trace thế nào?

### Bài 10 — Finding biến mất

Sau một PR, 100 findings không còn xuất hiện. Cùng lúc đó, module bị exclude khỏi scan.

**Hỏi:** Có được tính 100 findings là verified fixed không? Report cần nêu gì?

### Bài 11 — Risk acceptance hết hạn

Một SQL injection đã được phê duyệt tạm thời. Ngày expiry đã qua, code chưa sửa.

**Hỏi:** Baseline match có cho phép gate tiếp tục PASS không? Cần hành động gì?

### Bài 12 — Giảm backlog bằng false-positive reclassification

Một đợt review xác nhận 20 findings là false positives do thiếu framework models. Code không đổi, model được bổ sung và regression fixtures chứng minh đường báo không khả thi.

**Hỏi:** Có thể giảm confirmed issue debt không? Cần giữ metrics/evidence nào?

### Bài 13 — Ratchet theo module

Identity và payment có rủi ro cao; reporting ít phơi nhiễm hơn nhưng chứa PII.

**Hỏi:** Có nên áp cùng gate/severity thresholds cho mọi module? Hãy đề xuất policy phân tầng.

### Bài 14 — Nâng analyzer version

Sau khi nâng tool, findings tăng 40% dù source không đổi.

**Hỏi:** Những yếu tố nào cần kiểm tra trước khi tạo baseline mới hoặc block merge?

### Bài 15 — Đóng ticket

Developer sửa null dereference và unit test pass. Analyzer không còn finding nhưng scan chỉ chạy module khác.

**Hỏi:** Có thể chuyển Verified fixed không? Cần scan nào?

### Bài 16 — Debt metric

Đầu tháng có 500 confirmed issues. Tháng đó phát sinh 30 new confirmed, sửa verified 70, reclassify 10 false positives, còn 5 accepted risks.

**Hỏi:** Closing confirmed debt là bao nhiêu nếu accepted risks vẫn là issue thật? Có trừ 5 accepted risks không?

### Bài 17 — Chọn hard gate

Một dự án muốn block new Critical/High. Nhưng tool chỉ hoàn tất source scan, bytecode scan chưa chạy trên module payment.

**Hỏi:** Có thể coi policy đã được thực thi đầy đủ không? Cần trạng thái gì?

### Bài 18 — Lập roadmap

Một module legacy có 400 Medium findings, nhiều findings tập trung vào một API wrapper. Team có capacity hạn chế.

**Hỏi:** Nên bắt đầu từ đâu để giảm nợ hiệu quả mà vẫn tránh phát sinh nợ mới?

## 23. Gợi ý lời giải

**Bài 1.** Chưa. Finding vẫn tồn tại; ghi existing trong gate nhưng giữ trong backlog confirmed debt với owner/priority. Chỉ verified fixed sau sửa và scan xác nhận.

**Bài 2.** Không tự động cho merge. Cần xem shared helper/callers, data-flow path từ untrusted source đến SQL sink và policy hard gate. Finding mới Critical phải xử lý theo policy dù primary location ngoài UI.

**Bài 3.** INCOMPLETE. Bytecode scan bắt buộc chưa chạy; 0 source findings không chứng minh bytecode scope sạch.

**Bài 4.** Có thể ưu tiên public API Medium vì exposure và PII; nhưng cần xác minh reachability, impact, authentication, data sensitivity và confidence. Không tự hạ severity High của code test nếu nó có thể được đóng gói/chạy trong pipeline.

**Bài 5.** Cần API ownership contract, call sites, mọi normal/exceptional paths đóng stream, tests và đúng source/artifact. Sau review có thể ghi False positive hoặc model/config correction, không phải Fixed.

**Bài 6.** Có thể che nhiều leaks thật trong package. Dùng suppression theo fingerprint/method cụ thể hoặc sửa ownership/try-with-resources; exception phải có lý do và expiry.

**Bài 7.** Findings mới bị hợp thức hóa thành existing, gate mất khả năng chặn nợ mới. Yêu cầu diff baseline, ticket, reason, owner, reviewer và approval; hard-gate issues không tự được thêm.

**Bài 8.** Ưu tiên root cause helper, xác minh tất cả callers/overloads, thay bằng parameterized query hoặc API an toàn, thêm tests và scan tất cả affected modules. Giữ liên kết từng finding để xác nhận.

**Bài 9.** Finding mới có thể bị bỏ qua vì primary location cũ. Gate nên xét related locations/trace và dependency-aware impact, không chỉ line diff.

**Bài 10.** Không. Module bị exclude làm scope thay đổi. Ghi findings not observed do scope change, không phải verified fixed; chạy lại module trong scope để xác minh.

**Bài 11.** Không. Approval hết hạn cần quay lại gate hoặc review escalation theo policy. Owner phải remediation hoặc xin gia hạn mới với evidence/approver.

**Bài 12.** Có thể giảm confirmed issue debt sau khi review xác nhận false positive. Giữ raw findings, model version, reviewer decision, regression fixtures và scan evidence; không tính là code remediation.

**Bài 13.** Có thể phân tầng. Identity/payment cần hard gates nghiêm cho security/data integrity; reporting vẫn phải kiểm soát PII exposure. Policy dựa trên asset/exposure, không chỉ tên module.

**Bài 14.** Kiểm tra default rules, ruleset digest, severity mapping, scan scope, classpath, generated code, tool bug fixes, report schema, suppression/baseline matching và execution completeness. Chạy corpus/golden fixtures trước khi đổi baseline.

**Bài 15.** Chưa. Cần scan hoàn tất trên module chứa method, đúng commit/artifact, cùng ruleset và affected callers. Unit test pass là evidence bổ sung, không thay static-analysis verification.

**Bài 16.** Closing debt = 500 + 30 - 70 - 10 = 450. Không trừ 5 accepted risks vì chúng vẫn là confirmed issues đang tồn tại.

**Bài 17.** Không. Required bytecode scan chưa complete. Gate phải INCOMPLETE/blocked theo policy; cần hoàn thành scan hoặc phê duyệt thay đổi scope theo quy trình.

**Bài 18.** Trước hết xác minh 400 findings và tìm root cause wrapper. Sửa API ở phạm vi nhỏ, migrate callers theo wave, viết regression tests, giữ new-finding gate và scan affected modules. Ưu tiên các callers có exposure/impact cao trước.
## 24. Checklist vận hành dự án legacy

Trước khi đưa ratchet vào nhánh chính, xác nhận:

1. **Baseline:** source commit, JDK, dependencies, tool/ruleset versions và scope có được pin?
2. **Completeness:** baseline được tạo từ scan COMPLETE trên mọi module bắt buộc?
3. **Inventory:** findings có rule, location, evidence, status, owner và priority?
4. **Risk:** critical/high issues có được triage theo exposure, impact và exploitability?
5. **Ground truth:** false positives được review, không chỉ suppress theo cảm tính?
6. **New-finding gate:** baseline reference và changed-code semantics có được định nghĩa?
7. **Dependency awareness:** scan có xét caller/callee, generated code và module dependencies?
8. **Hard gates:** issue families bắt buộc có policy riêng?
9. **Exceptions:** có scope nhỏ, reason, owner, approver, expiry và compensating controls?
10. **Remediation:** ticket đóng chỉ sau regression tests và scan đúng scope?
11. **CI behavior:** scan missing/timeout/parse failure không bị coi là zero findings?
12. **Metrics:** new/existing/fixed/FP/accepted/expired và completeness được báo riêng?
13. **Governance:** baseline/ruleset/exclusion changes có review và audit?
14. **Roadmap:** backlog được chia theo root cause, risk band, module và capacity?
15. **Review cadence:** full scan, analyzer upgrades và policy tightening có lịch rõ?

## 25. Tổng kết

- Dự án legacy cần **chặn nợ mới và giảm nợ cũ song song**; không nên block mọi findings ngay từ lần scan đầu nếu backlog quá lớn và ruleset chưa được xác minh.
- **Baseline** ghi nhận tồn đọng tại một mốc; **new-finding gate** kiểm soát thay đổi; **suppression** ẩn finding; **risk acceptance** phê duyệt residual risk; chỉ **remediation đã xác minh** mới được tính là lỗi đã sửa.
- Ratchet phải dựa trên scan **đúng commit, đúng scope và COMPLETE**. Scan partial, missing report hoặc stale artifact không được biến thành PASS.
- Ưu tiên backlog theo **impact, exploitability, exposure, asset criticality, confidence, reachability và remediation effort**, đồng thời giữ hard gates cho rủi ro bắt buộc.
- Triage cần đọc rule, source/sink trace, CFG/call graph, ownership contracts và framework models trước khi kết luận false positive.
- Chia backlog theo **root cause** có thể giúp xử lý nhiều findings cùng lúc; vẫn phải giữ từng finding identity để xác nhận remediation.
- Exception và risk acceptance cần **owner, approver, evidence, scope và expiry**; baseline không phải approval vô thời hạn.
- PR gate cần xem tác động liên phương thức; diff-only scan có thể bỏ lỡ findings có primary location ngoài vùng thay đổi.
- Đo cả **new findings, verified fixed, confirmed debt, false positives, accepted risks, expired exceptions và scan completeness**; không để exclusions/suppressions làm đẹp số liệu.
- Kế hoạch theo wave/sprint cần có capacity, ownership, regression tests, full-scope verification và lịch siết policy.
- Một ratchet bền vững vừa bảo vệ thay đổi mới, vừa giúp nhóm xử lý nợ kỹ thuật theo rủi ro mà vẫn duy trì khả năng phát triển sản phẩm.

**Câu hỏi then chốt:** “Thay đổi mới có đang đưa thêm rủi ro vào hệ thống không, và trong số các vấn đề cũ còn tồn tại, vấn đề nào cần được xử lý trước dựa trên bằng chứng, exposure và tác động thực tế?”








