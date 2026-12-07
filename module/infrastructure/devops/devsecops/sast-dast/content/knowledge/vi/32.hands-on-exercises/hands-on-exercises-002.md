# Chạy SAST đầu tiên, xác nhận phạm vi và phân loại cảnh báo

## 1. Tình huống mở đầu: một báo cáo xanh có thể chưa phải phép quét thành công

Bạn vừa tham gia nhóm phát triển **Orders API**. Đội ngũ muốn bắt đầu dùng **Static Application Security Testing (SAST)** để phát hiện những mẫu code nguy hiểm trước khi hợp nhất pull request (PR). Một kỹ sư chạy Semgrep, thấy **0 findings** và đề xuất bật trạng thái **PASS**. Tuy nhiên, sau đó người khác phát hiện lệnh chỉ quét thư mục tài liệu, không quét lớp Java controller và repository. Báo cáo “sạch” không phản ánh phần mã cần được đánh giá.

Tình huống ngược lại cũng phổ biến: công cụ báo một dòng ghép chuỗi SQL ở lớp test fixture và người mới học lập tức đánh dấu **Critical SQL injection**. Một **pattern match** cho thấy cần kiểm tra, nhưng chưa đủ khẳng định dữ liệu từ HTTP đi tới điểm thực thi SQL, có được tham số hóa hay không và mã có chạy trong production hay không.

Bài thuộc chương **Bài thực hành** của module **DEVSECOPS_SAST_DAST**, nơi người học cần phân biệt **SAST và DAST**, đọc và xác minh lỗ hổng, sử dụng **Semgrep, CodeQL, OWASP ZAP** và đưa phép kiểm tra phù hợp vào **CI/CD**. Trọng tâm của bài là thực hành trọn vẹn lần chạy **SAST đầu tiên**: chuẩn bị scope, chạy scanner, đánh giá sức khỏe phép quét, phân loại cảnh báo bằng code và bằng chứng, rồi tạo đầu ra có thể dùng trong PR.

**Nguyên tắc xuyên suốt:** *Không có findings* chỉ có nghĩa **không có kết quả được báo theo tập quy tắc và mã đã phân tích thành công**; nó không chứng minh hệ thống hết lỗ hổng.

### 1.1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Xác định sự khác nhau giữa **SAST**, **DAST**, **SCA** và kiểm thử bảo mật theo hành vi.
2. Chuẩn bị repository lab có **mã lỗi, mã sửa và mẫu benign**.
3. Ghi lại **phạm vi mục tiêu**: commit, nhánh, modules, languages, excluded paths và rules.
4. Chạy **Semgrep** từ CLI với cấu hình local hoặc bộ quy tắc đã duyệt.
5. Đọc **stdout/JSON/SARIF** và các trạng thái scanner, không đánh đồng exit code với chất lượng bảo mật.
6. Đối chiếu **tệp thực sự được phân tích** với inventory dự kiến để phát hiện thiếu module.
7. Phân loại từng alert thành **confirmed TP, FP, needs verification, duplicate, not applicable** theo bằng chứng.
8. Xác nhận bản sửa bằng **re-scan và regression test**, không chỉ dismiss issue.
9. Ghi một **triage record** có rule ID, vị trí, source→sink, severity, confidence, owner.
10. Đề xuất bước tích hợp SAST đầu tiên vào CI/CD theo cách **không fail-open khi scanner lỗi**.

### 1.2. Đầu ra bắt buộc của lab

| Artifact nộp | Nội dung tối thiểu |
| --- | --- |
| **Scope manifest** | Repo/commit, các thư mục Java cần quét, loại trừ có lý do |
| **Run manifest** | Scanner/ruleset version, command, start/end, exit/status |
| **Scan result** | JSON hoặc SARIF được lưu trong khu vực kiểm thử, đã rà soát dữ liệu nhạy cảm |
| **Coverage evidence** | Dự kiến so với đã phân tích; các vùng chưa được quét |
| **Triage table** | Từng finding, giả thuyết, evidence, phân loại, owner |
| **Fix evidence** | Diff giữa vulnerable/fixed và phép kiểm hồi quy |
| **Gate decision** | PASS/FAIL/HOLD theo policy lab với hạn chế được ghi rõ |

Các giá trị đầu ra trong bài đều là **mẫu giả định**, không phải kết quả Semgrep hoặc CodeQL thực sự đã được chạy. Không dùng môi trường production, tài khoản người dùng thật hay dữ liệu nhạy cảm để hoàn thành bài.

## 2. Xác định SAST đang kiểm cái gì

**SAST** xem mã nguồn, bytecode hoặc biểu diễn trung gian mà không cần gửi request tới ứng dụng đang chạy. Một số engine dùng **pattern rules**, một số hỗ trợ **semantic/taint/dataflow analysis**, và khả năng cụ thể phụ thuộc ngôn ngữ, rule, cấu hình, gói tính năng và phiên bản.

| Câu hỏi | SAST | DAST | SCA | API authorization test |
| --- | --- | --- | --- | --- |
| Có cần ứng dụng chạy? | Thường không | Có | Thường không | Có |
| Quan sát chính | Mã, lời gọi, đường dữ liệu | HTTP/runtime behavior | Dependency và phiên bản | Actor–object–role–tenant |
| Ví dụ công cụ | Semgrep, CodeQL | OWASP ZAP, Burp | Công cụ dependency scanner | Test framework có identity/fixture |
| Ví dụ vấn đề | Input đi tới raw SQL sink | Response bất thường ở endpoint | Thư viện có advisory liên quan | User B đọc object A |
| Giới hạn thường gặp | Rule/model/scan scope chưa đủ | Cần auth/route/coverage hợp lệ | Không tự đánh giá mọi exploit path | Cần business policy đúng |

**Cảnh báo quan trọng:** Nếu Semgrep báo SQL concatenation, đó là **bằng chứng về mẫu mã đáng xét**, không tự là bằng chứng khai thác runtime. Nếu CodeQL không báo lỗ hổng, có thể query selection chưa có rule thích hợp hoặc database extraction chưa bao phủ code. Nếu ZAP tìm request 500, cũng chưa đủ kết luận SQL injection.

### 2.1. Hai điều kiện độc lập để kết luận một lượt SAST hợp lệ

~~~text
SCAN HEALTH
  -> Tool chạy đúng, hoàn tất, xuất được kết quả có thể đọc
  -> Không mất module/language/file bắt buộc
  -> Rule selection và phiên bản được ghi nhận

FINDING ASSESSMENT
  -> Phân tích từng rule match theo code và ngữ cảnh
  -> Xác minh source, sink, validation/sanitizer, reachability
  -> Phân biệt true positive, false positive, uncertain
~~~

Lượt chạy **health PASS** có thể tạo cảnh báo cần sửa. Ngược lại, **0 findings** với health FAIL phải được ghi **SCAN_FAILURE/PARTIAL_COVERAGE**, không được gọi “security PASS”.

## 3. Quy tắc an toàn, phạm vi và điều kiện bắt đầu

Mã có lỗi trong bài là **intentionally vulnerable training fixture** chỉ tồn tại trong sandbox. Không triển khai ứng dụng chứa mã lỗi lên public Internet hoặc reuse token/DB production. Việc scan mã của tổ chức cũng phải phù hợp quyền repository và chính sách chuyển mã sang dịch vụ SaaS bên thứ ba.

### 3.1. Môi trường lab khuyến nghị

- Một laptop hoặc runner cô lập có **Java/JDK** và **Semgrep CLI** được cài từ nguồn đã duyệt.
- Một repository thực hành riêng, không chứa secrets, dữ liệu khách hàng hoặc mã công ty chưa được phép chia sẻ.
- Dữ liệu minh họa đặt tên **orders-lab**, **user-a-lab**, **tenant-a**; không có thông tin nhận dạng thật.
- Quy tắc Semgrep có thể chạy **local**; nếu chọn rules từ registry, cần quyền sử dụng network và nguồn rules được phê duyệt.
- Nếu thử **CodeQL**, dùng CLI và query pack tương thích với hệ điều hành, ngôn ngữ và phiên bản công cụ.
- Nếu muốn kiểm DAST bổ trợ, chỉ dùng **staging được chủ sở hữu cho phép**, không tự quét active endpoint.

### 3.2. Preflight checklist

| Câu hỏi | Điều kiện đạt |
| --- | --- |
| Repo có được phép scan? | Có người quản lý và phạm vi rõ |
| Target revision là gì? | Ghi commit SHA/branch, không chỉ “mới nhất” |
| Cần quét phần nào? | Các production Java modules và utility shared libraries |
| Có loại trừ gì? | Generated/vendor/test files được ghi lý do và tác động |
| Quy tắc dùng từ đâu? | Config local hoặc registry pack đã duyệt |
| Có chấp nhận upload source không? | Được owner quyết định trước khi bật chức năng cloud |
| Output lưu ở đâu? | Artifact store có ACL và retention phù hợp |
| Ai triage? | Developer, AppSec reviewer và CI owner được phân công |
| Scan lỗi thì làm gì? | HOLD/FAIL, không cấp PASS |

### 3.3. Sơ đồ tổng thể bài thực hành

~~~mermaid
flowchart TD
    A["Xác nhận quyền và phạm vi"] --> B["Khóa source revision"]
    B --> C["Lập inventory: modules/files/languages"]
    C --> D["Chọn Semgrep ruleset"]
    D --> E["Chạy SAST và lưu manifest"]
    E --> F{"Scan health + scope đạt?"}
    F -->|Không| G["Fix config/extraction; chạy lại"]
    F -->|Có| H["Đọc findings và code"]
    H --> I["Phân loại TP/FP/needs verification"]
    I --> J["Sửa mã + regression"]
    J --> K["Re-scan cùng phạm vi; báo kết quả"]
    K --> L["Đề xuất CI gate an toàn"]
~~~

## 4. Thiết kế kho mã mẫu và inventory trước khi chạy

Tưởng tượng team đã chuẩn bị repository **orders-sast-lab** sau:

~~~text
orders-sast-lab/
├── src/
│   ├── main/
│   │   └── java/lab/
│   │       ├── OrdersController.java
│   │       ├── SafeOrdersRepository.java
│   │       ├── LegacyReportFormatter.java
│   │       └── SecurityConfiguration.java
│   └── test/
│       └── java/lab/
│           └── OrdersControllerTest.java
├── docs/
│   └── security-notes.md
├── generated/
│   └── generated-model.java
├── lab-semgrep.yml
└── reports/                      # Tạo tại lab, không commit raw secrets
~~~

Đây là **cấu trúc tham chiếu**, không phải các file đã được tạo tự động khi đọc bài. Bạn chỉ cần dùng một repository thử nghiệm có các chức năng tương ứng và được chủ lab cho phép. Nếu dự án thật dùng Gradle/Maven multi-module, phải ghi **đường dẫn và module thực tế**; không buộc mọi dự án vào layout này.

### 4.1. Phân định phạm vi

| Vùng | Vai trò | Quyết định minh họa |
| --- | --- | --- |
| `src/main/java/lab/OrdersController.java` | HTTP entry point của ứng dụng | **IN SCOPE** |
| `src/main/java/lab/SafeOrdersRepository.java` | JDBC/data-access implementation | **IN SCOPE** |
| `src/main/java/lab/SecurityConfiguration.java` | Authentication/authorization config | **IN SCOPE** |
| `src/main/java/lab/LegacyReportFormatter.java` | Shared utility có thể bị gọi khi runtime | **IN SCOPE** dù tên là legacy |
| `src/test/java` | Test-only code | Có thể scan riêng; không nhầm production |
| `generated/` | Generated fixture đã được xác minh | Có thể loại trừ theo policy, ghi căn cứ |
| `docs/` | Tài liệu | Không mặc định là Java target |
| `reports/` | Output của scanner | **OUT OF INPUT SCOPE** để tránh scan chính báo cáo |

**Cảnh báo scope:** Một helper trong thư mục `legacy` vẫn có thể nằm trên đường thực thi production. Không được exclude chỉ vì tên thư mục có chữ **old, deprecated, legacy** mà chưa có bằng chứng nó không được dùng.

### 4.2. File inventory dự kiến

~~~yaml
# Manifest tham khảo, không phải cấu hình Semgrep.
scan_scope:
  repository: orders-sast-lab
  revision: record-git-commit-sha
  language: java
  required_paths:
    - src/main/java/lab/OrdersController.java
    - src/main/java/lab/SafeOrdersRepository.java
    - src/main/java/lab/SecurityConfiguration.java
    - src/main/java/lab/LegacyReportFormatter.java
  optional_paths:
    - src/test/java
  excluded_with_reason:
    - path: generated/
      reason: verified-generated-synthetic-code
  explicitly_not_scanned:
    - docs/
    - reports/
  owner: orders-api-training-team
~~~

**Không đánh giá chỉ theo tổng số files.** Nếu scanner xử lý 100 generated files nhưng thiếu **OrdersController**, tổng file count trông lớn vẫn không giúp đánh giá đúng security-sensitive path. So **required path set** với tệp được công cụ thực sự xử lý và các exclusions.

## 5. Đặt đường chuẩn cho lần quét: commit, branch và cấu hình

Một finding tại dòng 42 chỉ có ý nghĩa khi biết đó là **dòng 42 của commit nào**. Nếu bạn sửa source trong lúc scanner đang đọc, hoặc so hai runs dùng ruleset khác nhau, kết quả có thể biến động vì nhiều nguyên nhân.

### 5.1. Ghi source revision

~~~powershell
# Chạy tại thư mục gốc repository lab đã được cấp quyền.
git rev-parse HEAD
git status --short
git branch --show-current
~~~

Ghi **commit SHA**, branch và trạng thái working tree. Nếu đang có thay đổi chưa commit, phải ghi chúng thuộc phạm vi scan nào, hoặc dùng **checkout đã được chốt**. Không gọi `HEAD` là phiên bản ổn định nếu working tree chứa nội dung chưa đưa vào commit.

### 5.2. Nhận diện công cụ

~~~powershell
semgrep --version
~~~

Với lần chạy thực tế, lưu **version thực được in ra**, hệ điều hành/runner, thời điểm và nguồn rule. Tên options, cách exit code và mức hỗ trợ ngôn ngữ có thể thay đổi theo phiên bản Semgrep; nếu lệnh mẫu không hợp, xem **`semgrep scan --help`** của bản đã cài và sửa manifest trước khi kết luận scanner fail.

### 5.3. Vì sao cần khóa ruleset?

Một team sử dụng `--config auto` hoặc một tên ruleset registry không cố định có thể nhận **tập quy tắc thay đổi theo thời gian**, tùy phiên bản, kết nối và account. Khi học cách xác nhận phạm vi, dễ nhất là bắt đầu bằng **một rule local có nội dung đọc được**, ghi hash/commit của cấu hình, rồi bổ sung baseline ruleset được phê duyệt.

## 6. Chuẩn bị ba biến thể mã: vulnerable, fixed, benign

Thực hành triage đáng tin phải có cả **positive case**, **negative case** và trường hợp **dễ gây FP**. Một rule chỉ match được mẫu lỗi chưa chứng minh nó có precision tốt.

### 6.1. Biến thể lỗi — ghép dữ liệu HTTP vào SQL

~~~java
// VULNERABLE FIXTURE: chỉ dùng trong repository lab cô lập.
@GetMapping("/lab/orders/search")
List<OrderRow> search(@RequestParam String category) {
    return jdbcTemplate.query(
        "SELECT id, owner FROM lab_orders WHERE category = '" + category + "'",
        orderRowMapper
    );
}
~~~

Trong đoạn minh họa, `category` xuất phát từ **HTTP query parameter** và được ghép vào **SQL syntax**. Không được copy mẫu này vào production. Để code biên dịch trong project thật cần các imports, type, dependency và wiring tương ứng; mục tiêu ở đây là **nhận dạng dataflow**, không triển khai endpoint có lỗ hổng.

### 6.2. Biến thể đã sửa — bind value

~~~java
@GetMapping("/lab/orders/search")
List<OrderRow> search(@RequestParam String category) {
    return jdbcTemplate.query(
        "SELECT id, owner FROM lab_orders WHERE category = ?",
        orderRowMapper,
        category
    );
}
~~~

**Prepared parameter binding** phù hợp cho **SQL values**. Nếu câu SQL cần tên bảng, tên cột hoặc hướng `ORDER BY` động, không đưa identifier chưa kiểm soát vào câu lệnh; dùng **allowlist/mapping** được review. Mẫu sửa trên chỉ nhằm một trường value `category`.

### 6.3. Biến thể benign nhưng dễ gây cảnh báo

~~~java
// Giá trị được xây hoàn toàn từ constants nội bộ.
String sql = "SELECT id FROM lab_orders WHERE active = " + "1";
return jdbcTemplate.query(sql, orderRowMapper);
~~~

Việc **concatenate string** không tự đồng nghĩa khai thác được SQL injection. Đoạn này vẫn có thể được đề xuất chỉnh cho dễ đọc, nhưng không có input không tin cậy tham gia vào biểu thức; cần kiểm xem dữ liệu có thật sự được đưa từ source vào sink hay không. Trường hợp minh họa **không bao quát mọi cách an toàn**, và không chứng minh raw concatenation nói chung là một thiết kế tốt.

### 6.4. Bảng ground truth của người thiết kế bài

| Fixture | Input source | Điểm sử dụng | Đánh giá trước scan |
| --- | --- | --- | --- |
| Vulnerable | HTTP `category` | JDBC `query` SQL syntax | **Expected positive** khi rule nhận dạng được mẫu |
| Fixed | HTTP `category` | JDBC bound parameter | **Expected negative** cho mẫu raw concatenation |
| Benign | Hằng số nội bộ | JDBC `query` | **Không đủ cơ sở coi SQLi chỉ từ concat** |

Nếu tool không báo case lỗi do rule quá hẹp, đó là **detection gap của rule thử nghiệm**; không được viết “case này an toàn” chỉ vì không thấy alert.

## 7. Viết một quy tắc Semgrep local tối thiểu

Để học chính xác công cụ đang match gì, ta bắt đầu bằng **pattern rule có chủ ý hẹp**. Ví dụ file được học viên tạo trong repository lab tên `lab-semgrep.yml`:

~~~yaml
rules:
  - id: lab.java.jdbc-direct-string-concatenation
    languages: [java]
    severity: WARNING
    message: >-
      JDBC query uses a concatenated SQL expression.
      Review input source, argument binding and execution context.
    pattern: $JDBC.query($LEFT + $RIGHT, ...)
~~~

Đây là **rule kiểm kê lời gọi API có phép nối chuỗi**, không phải taint rule chứng minh input đến từ HTTP. Nó có thể báo false positive khi hai phần đều là hằng, và có thể **bỏ sót** SQL được ghép ở biến trung gian rồi mới truyền vào `query`. Vì vậy không nên đặt tên hoặc severity sao cho người đọc tưởng **mọi result là SQL injection confirmed**.

### 7.1. Tự kiểm rule trước khi mở rộng

| Kiểm tra | Dự kiến |
| --- | --- |
| Dòng gọi `jdbcTemplate.query("..." + category, mapper)` | Có thể match nếu AST đúng pattern |
| `jdbcTemplate.query("... ?", mapper, category)` | Không match pattern concat trực tiếp |
| `String sql = prefix + input; jdbcTemplate.query(sql, mapper)` | Có thể **không match**; giới hạn phải ghi |
| Tên receiver khác nhưng method `query` cùng signature | Có thể match, tăng nhiễu |
| Code chỉ nằm ngoài thư mục được scan | Không được rule đánh giá trong run này |

Khi Semgrep bản đang dùng cho kết quả khác mong đợi, kiểm **parser, AST shape, code formatting, rule correctness và path scope**. Đừng chỉnh expected result để khớp tool mà không đọc mã.

## 8. Chạy Semgrep lần đầu trên đúng source directory

Sau khi chuẩn bị code và rule local trong **repository lab**, hãy tạo thư mục output riêng. Các lệnh sau là ví dụ **PowerShell** cho môi trường Windows; cần đối chiếu với **`semgrep scan --help`** trên version đã được cài.

~~~powershell
# Chạy trong orders-sast-lab, chỉ trên dữ liệu được cấp phép.
New-Item -ItemType Directory -Force -Path .\reports | Out-Null

semgrep scan `
  --config .\lab-semgrep.yml `
  --metrics=off `
  --json `
  --output .\reports\semgrep-first-run.json `
  .\src\main\java

# Kiểm tra exit code ngay sau lệnh scan, trước khi chạy lệnh khác.
$scanExitCode = $LASTEXITCODE
Write-Output "Semgrep process exit code: $scanExitCode"
~~~

**Giải thích:** `--config` trỏ tới rule local, `--json` yêu cầu định dạng machine-readable, `--output` đặt đường dẫn output, còn **target path cuối lệnh** giới hạn phần source cần scan. Flag **`--metrics=off`** nhằm tránh gửi số liệu usage trong bản CLI có hỗ trợ; đây không thay thế việc xem xét chính sách network/upload của scanner và registry. Nếu công cụ không hỗ trợ option theo ví dụ, phải điều chỉnh có ghi lại lý do.

### 8.1. Thông tin cần ghi sau khi chạy

~~~yaml
# Mẫu run manifest điền từ kết quả thực; không phải report scanner.
scan_run:
  id: SAST-LAB-001
  repository: orders-sast-lab
  git_revision: record_actual_sha
  dirty_worktree: record_yes_or_no
  tool: semgrep
  tool_version: record_actual_version
  config_file: lab-semgrep.yml
  config_checksum: record_actual_digest
  target: src/main/java
  exit_code: record_actual_code
  started_at: record_with_timezone
  finished_at: record_with_timezone
  output: reports/semgrep-first-run.json
  scope_verified: not_yet
  triage_completed: false
~~~

Không tự điền `scope_verified: true` chỉ vì đã có file JSON. **Kiểm scope là bước riêng**. Nếu JSON không được tạo hoặc không parse được, giữ logs lỗi **đã loại secrets**, đánh dấu run **INVALID_SCAN** và sửa setup trước khi đọc findings.

### 8.2. Cách đọc exit code cho đúng

Một lần Semgrep CLI có thể **kết thúc thành công về mặt thực thi nhưng vẫn có findings**; cơ chế trả exit code khi có alert phụ thuộc **mode và các flags như `--error`**. Ngược lại, parse error, invalid config, authentication/network issue hoặc tool crash có thể làm scan không hợp lệ.

| Tình huống | Cách hiểu |
| --- | --- |
| Process thành công, JSON hợp lệ, có results | Tool chạy, **còn findings cần triage** |
| Process thành công, JSON hợp lệ, 0 results, scope đủ | Không có kết quả theo **rules đã chạy**; không chứng minh an toàn tuyệt đối |
| Process lỗi, JSON thiếu/hỏng | **SCAN_FAILURE**, không PASS |
| Process thành công, chỉ scan `docs/` | **SCOPE_MISMATCH** |
| Process thành công, rule local bị thay đổi | So kết quả chỉ khi có **ruleset provenance** |

Trong policy CI, phải kiểm **scanner health** và **blocking findings** như hai trục độc lập. Không chỉ viết `if exitcode == 0 then secure`.

## 9. Đọc JSON kết quả một cách có phương pháp

Format thực tế có thể khác theo phiên bản Semgrep. Kết quả thường gồm các trường mô tả **rule ID, đường dẫn, dòng, message và severity**, có thể có metadata bổ sung. Ví dụ sau là **trích lược giả định phục vụ giải thích**, không phải cam kết schema đầy đủ của bản CLI cụ thể:

~~~json
{
  "results": [
    {
      "check_id": "lab.java.jdbc-direct-string-concatenation",
      "path": "src/main/java/lab/OrdersController.java",
      "start": { "line": 12, "col": 5 },
      "end": { "line": 15, "col": 6 },
      "extra": {
        "message": "JDBC query uses a concatenated SQL expression.",
        "severity": "WARNING"
      }
    }
  ]
}
~~~

### 9.1. Đọc đúng từng trường

| Thuộc tính | Diễn giải | Không được suy |
| --- | --- | --- |
| `check_id` | Quy tắc đưa ra finding | Đã xác minh exploitability |
| `path` | Vị trí trong mã được scan | File chắc chắn triển khai production |
| `start/end` | Khoảng dòng/column của match | Toàn bộ source→sink path đều nằm ở dòng đó |
| `message` | Giải thích của tác giả rule | Bằng chứng cuối cùng về impact |
| `severity` | Ưu tiên do ruleset/engine gắn | CVSS của asset hoặc confirmed severity |
| `extra/metadata` | Ngữ cảnh tùy rule và version | Luôn hiện diện hoặc cùng schema |

Với SAST, **đọc file nguồn quanh finding** quan trọng hơn chỉ đọc message. Có thể một match nằm trong helper nội bộ được gọi bởi controller public; hoặc code nằm trong một test fixture không triển khai. Phải kiểm **callers, source, sink, guard và deployment context** trước khi quyết định.

### 9.2. Phân loại “kết quả JSON hợp lệ” khác “report đủ”

Một file `{ "results": [] }` có thể parse hợp lệ nhưng thiếu thông tin **paths scanned, skipped, errors** trong bản export đang dùng. Để kết luận scope, đối chiếu thêm **verbose logs, scan summary và inventory độc lập**; không suy chắc chắn từ một trường JSON không tồn tại trong version của bạn.

### 9.3. Bảo vệ report

SAST results có thể chứa source snippets, secret literal, internal URLs và file paths. Lưu report trong vùng **được phép**, chỉ cấp quyền theo dự án, áp retention và redact trước khi chia sẻ. Không commit raw report vào repository nếu policy không cho phép.

## 10. Xác nhận phạm vi: dự kiến, thực tế và lý do bị bỏ qua

Đây là bước quan trọng nhất của bài. Phải trả lời **những tệp nào dự kiến được phân tích, những tệp nào scanner thực sự xử lý và vì sao có chênh lệch**.

### 10.1. Phân biệt bốn tập

~~~text
Expected source inventory (E):
  Các file/module thuộc chính sách SAST của project.

Discovered by tool (D):
  Files được walker/parser nhận diện trong target.

Scanned successfully (S):
  Files/rules có kết quả phân tích hợp lệ.

Skipped/excluded/failed (X):
  Files bị bỏ qua hoặc có lỗi, cần lý do.
~~~

Một điều kiện bao phủ tối thiểu là **mọi file bắt buộc trong E được phân tích đầy đủ theo mức hỗ trợ của tool**, hoặc có **exception được duyệt và kiểm bù**. Không nên chỉ so `|E|` và `|S|`: hai tập khác nội dung dù có cùng số lượng.

### 10.2. Bảng đối chiếu lab

| File bắt buộc | Dự kiến | Tool xử lý? | Diễn giải |
| --- | --- | --- | --- |
| `OrdersController.java` | Có | Cần xác minh | Bỏ sót làm mất HTTP entry point |
| `SafeOrdersRepository.java` | Có | Cần xác minh | Có code làm đối chứng fix |
| `SecurityConfiguration.java` | Có | Cần xác minh | Chứa security controls/config |
| `LegacyReportFormatter.java` | Có | Cần xác minh | Shared helper có thể reachable |
| `OrdersControllerTest.java` | Tùy policy | Cần ghi rõ | Không trộn với production vulnerabilities |
| `generated-model.java` | Được loại có lý do | Kiểm exclusion | Nếu có custom logic, phải xem lại |

Không điền bừa `Có` khi thực tế chưa chạy scan. **Inventory dự kiến** là baseline cho reviewer đánh giá report, không là output của scanner.

### 10.3. Đối chiếu độc lập bằng PowerShell

~~~powershell
# Minh họa tại thư mục gốc repo lab, không chạy trên repo chưa được phép.
Get-ChildItem -Path .\src\main\java -Recurse -File -Filter *.java |
  Select-Object -ExpandProperty FullName

# Khi cần so với tracked source ở revision hiện tại:
git ls-files -- "src/main/java/**/*.java"
~~~

Lưu ý: glob `git ls-files` có thể khác hành vi tìm đệ quy của shell tùy pattern/Git pathspec; đừng dùng một lệnh đơn lẻ để khẳng định hoàn chỉnh inventory. Kết hợp **build/module manifest, tracked/untracked files và scanner diagnostics**. Source ngoài git hoặc generated at build-time phải được quyết định theo policy.

### 10.4. Những lý do thường làm thiếu phạm vi

- Chạy nhầm **thư mục hiện hành** hoặc target cuối lệnh.
- `.gitignore`, `.semgrepignore`, rules của CI, explicit include/exclude hoặc tool defaults.
- Không nhận diện được extension/language do parser/version.
- File nằm trong **submodule**, symlink hoặc module không checkout.
- Scanner bị **timeout, OOM, file size limit, parse error**.
- Chỉ scan thay đổi PR nhưng policy đòi toàn bộ security-sensitive source.
- Generated source được tạo sau bước scan hoặc không nằm trong build path.
- Artifact rule/config chưa tải do network/token lỗi.

**Quan trọng:** Không tự tắt `.gitignore` hoặc mở rộng filesystem scan sang directories ngoài quyền chỉ để “quét hết”. Điều chỉnh scope phải được phê duyệt và có logs xác nhận.

## 11. Kiểm tra scan health trước khi đọc severity

Một pipeline có thể xuất JSON nhưng vẫn gặp lỗi rule, file parser, timeout hoặc thiếu module. Không nên cho PR PASS nếu những lỗi này làm mất **required security coverage**.

### 11.1. Run-health checklist

| Kiểm tra | Đạt khi |
| --- | --- |
| CLI hoạt động | Bản version thực được ghi; lệnh hoàn tất hợp lệ |
| Rule config | Parse/validate thành công, **rule ID dự kiến được chọn** |
| Language coverage | Java source được nhận diện và xử lý |
| Source inventory | Required controller/repository/security config có mặt |
| Skip diagnostics | Các file bị skip có lý do và được duyệt nếu ảnh hưởng scope |
| Parser/runtime errors | Không có lỗi khiến required rules/files không được phân tích |
| Output report | JSON/SARIF parse được và khớp run/version |
| Revision | Commit/working tree trạng thái được ghi chính xác |
| Provenance | Tool config, invocation, thời điểm và artifact digest có thể truy nguyên |

### 11.2. Các quyết định về tình trạng scanner

~~~text
HEALTHY:
  Required inputs + required rules analyzed successfully.

PARTIAL:
  Some required paths/rules missing or not analyzed.

FAILED:
  Scanner crashed / invalid config / no usable result.

NOT_APPLICABLE:
  No eligible source under an explicitly approved policy,
  with evidence supporting that conclusion.
~~~

Đây là **trạng thái quản trị nội bộ**, không phải JSON schema hoặc các status chính thức của Semgrep. Với run **PARTIAL/FAILED**, **blocking findings** có thể vẫn được xử lý, nhưng không được coi kết quả sạch của phần còn thiếu là đủ để merge.

### 11.3. Một lỗi phổ biến: scan `src/test` thay vì `src/main`

~~~text
Command used:
  semgrep scan --config lab-semgrep.yml src/test/java

Expected:
  src/main/java

Observed:
  Only unit tests and test fixtures.

Findings:
  0

Decision:
  SCOPE_MISMATCH -> rerun on approved production source.
~~~

Lệnh trên là **minh họa sai phạm vi**. Thông báo “0 findings” vẫn có thể đúng cho `src/test/java`, nhưng **không trả lời** câu hỏi bảo mật được giao cho `src/main/java`.

## 12. Phân loại cảnh báo: không chỉ có đúng hoặc sai

Khi đọc SAST, cần tách **độ tin cậy của giả thuyết**, **tác động nếu đúng** và **mức độ đã xác minh**. Một rule severity cao có thể tạo FP; một issue severity thấp ở thành phần rất nhạy cảm có thể cần xử lý nhanh hơn.

### 12.1. Taxonomy triage dùng trong bài

| Phân loại | Điều kiện | Hành động |
| --- | --- | --- |
| **Confirmed source-level issue / TP** | Code path và security property được xác minh theo phạm vi SAST | Fix, test, gắn owner, đánh giá impact |
| **False positive / FP** | Có bằng chứng cho thấy giả thuyết rule không đúng tại location đó | Ghi reasoning, reviewer; suppress hẹp khi cần |
| **Needs verification** | Thiếu dữ liệu về source/sink/guard, build hoặc threat model | Giao người xác minh, không tự đóng |
| **Duplicate observation** | Nhiều alerts cho cùng root cause | Liên kết canonical finding, giữ affected paths |
| **Not applicable** | Rule không áp dụng cho component/môi trường theo bằng chứng | Ghi căn cứ và điều kiện mở lại |
| **Scan/coverage problem** | Tool không phân tích được required code/rule | Sửa scan, không giải thích như FP |
| **Accepted risk** | Có rủi ro thật nhưng owner có thẩm quyền chấp nhận có hạn | Giữ ticket, control bù, expiry và approver |

**Không nhầm `Not reproduced` với FP.** Một runtime test không tái hiện có thể do auth, fixture, version hoặc môi trường khác; code risk vẫn cần review.

### 12.2. Các câu hỏi phải trả lời cho từng alert

1. **Rule nói gì?** ID, pattern, lý do cảnh báo và ví dụ rule mong đợi?
2. **Match ở đâu?** File/line, source revision, production hay test-only?
3. **Source là gì?** Input từ HTTP, message queue, config, constant hoặc code nội bộ?
4. **Sink là gì?** SQL, command execution, HTML render, file path, redirect, crypto?
5. **Có sanitizer hoặc validation phù hợp đúng ngữ cảnh không?**
6. **Dataflow có qua wrapper/framework mà rule chưa hiểu không?**
7. **Tuyến mã có khả năng được gọi trong runtime không?** Asset và trust boundary?
8. **Kết luận cần loại bằng chứng nào?** Source review, unit test, integration test hay authorized DAST?
9. **Có finding trùng root cause với cảnh báo khác không?**
10. **Ai chịu trách nhiệm xác minh, sửa và theo dõi?**

### 12.3. Tách severity khỏi triage state

| Trường | Ví dụ | Diễn giải |
| --- | --- | --- |
| `rule_severity` | WARNING | Giá trị do rule khai báo |
| `confidence` | Medium | Kỳ vọng false positive thấp/cao tùy rule và evidence |
| `asset_impact` | High | Nếu lỗi đúng trên service có dữ liệu nhạy cảm |
| `verification` | Needs verification | Chưa đủ bằng chứng kết luận |
| `priority` | Review before merge | Chính sách thực tế của team |

**Không suy severity bằng một phép trung bình** giữa số findings và coverage. Một confirmed SQLi trên endpoint quan trọng không được bù bởi nhiều rules đã pass.

## 13. Walkthrough TP: tại sao đoạn JDBC nối chuỗi là vấn đề?

Đọc lại biến thể lỗi ở mục 6.1. Trước khi đánh dấu TP, hãy vẽ **đường dữ liệu** trong code:

~~~text
HTTP GET /lab/orders/search?category=<value>
    |
    v
@RequestParam String category      [UNTRUSTED SOURCE]
    |
    v
"SELECT ..." + category           [SQL SYNTAX CONSTRUCTION]
    |
    v
jdbcTemplate.query(sql, mapper)    [SQL EXECUTION SINK]
~~~

Ở code minh họa, parameter `category` từ HTTP được dùng trực tiếp như một phần cú pháp SQL, không đi qua placeholder binding. Đó là **lỗi thiết kế ở mức source** mà ta có thể yêu cầu sửa, không cần cố dùng payload khai thác trên database thật.

### 13.1. Bằng chứng cần ghi

- **Source:** HTTP `category`; vì sao người dùng có thể điều khiển?
- **Sink:** lời gọi thực thi SQL; có đúng overload thực thi raw SQL không?
- **Biến đổi:** concatenation trực tiếp, không có parameter binding.
- **Guard:** có allowlist/conversion nào biến input thành một tập literal cố định không? Trong mẫu này, không có.
- **Context:** route thuộc bản build lab, không phải đoạn code dead/test-only.
- **Remediation:** đổi sang `?` và argument binding; test giữ chức năng.

Kết luận phù hợp: **“Confirmed unsafe SQL value concatenation in the provided source fixture; requires fix.”** Đừng ghi **“đã trích xuất được dữ liệu DB”** nếu chưa có kiểm chứng runtime. Một bằng chứng ở mức mã và một bằng chứng khai thác ở runtime là hai thứ khác nhau.

### 13.2. Nhìn từ Semgrep và CodeQL

Rule Semgrep local có thể chỉ match biểu thức `$LEFT + $RIGHT`. Nó không tự tạo **taint proof**. Với CodeQL query về SQLi phù hợp Java, hệ thống có thể cung cấp **path từ input HTTP tới SQL sink**, nhưng còn phụ thuộc database extraction, query packs, model và library version. Không coi sự vắng mặt của CodeQL alert là bác bỏ finding đã xác minh bằng source.

## 14. Walkthrough FP: trường hợp nối hai hằng số

Giả sử rule local match:

~~~java
String staticSql = "SELECT id FROM lab_orders WHERE active = " + "1";
return jdbcTemplate.query(staticSql, orderRowMapper);
~~~

Reviewer phải chứng minh **hai thành phần thực sự là literal trong build được phân tích**, không phải dữ liệu runtime. Nếu đúng, mẫu SQL này không nhận input người dùng ở vị trí concatenation và **không chứng minh SQL injection**. Tuy nhiên một rule trực tiếp chỉ match `query($A + $B, ...)` thậm chí **không thấy** chuỗi được nối ở biến trung gian; trong trường hợp ấy đây là **negative test không match**, chứ **không phải FP thực tế**.

### 14.1. Phân biệt FP với negative fixture

| Trường hợp | Diễn giải |
| --- | --- |
| Rule báo ở code chỉ có constants; reviewer chứng minh không có untrusted source | **FP candidate** của quy tắc quá rộng |
| Rule không báo ở code an toàn | **Expected negative**, không phải FP |
| Rule không báo ở code lỗi qua biến trung gian | **Possible false negative/coverage gap**, không phải code an toàn |
| Code thiếu context do file khác không được scan | **Needs verification / scope failure** |

Không tắt toàn bộ rule SQLi chỉ vì một false positive. Có thể chỉnh **metavariable constraints, taint tracking, path scoping hoặc suppression đúng occurrence** theo version/tool capability, và phải kiểm lại **positive + negative fixtures** sau thay đổi.

## 15. Walkthrough Needs Verification: wrapper tùy chỉnh

Đặt trường hợp có một class:

~~~java
String sql = queryBuilder.compose(category);
return sqlGateway.execute(sql);
~~~

Để kết luận, reviewer cần đọc **implementation của `compose` và `execute`**:

- `compose` tạo SQL cấu trúc bằng concat hay dùng fixed templates?
- `execute` nhận raw SQL hay một object giữ bound parameters?
- `category` đến từ HTTP/user input hay một enum đã whitelist?
- Có code khác biến `category` thành identifier hoặc command không?
- Có tenant/role guard bắt buộc ở tầng khác?

Nếu chưa có định nghĩa của hai helper, **không đánh dấu TP lẫn FP**. Ghi **Needs verification — custom query wrapper model missing** và giao người đọc code. Một SQL-related message không phải bằng chứng mọi wrapper đều nguy hiểm hoặc an toàn.

## 16. Lập bảng triage từ kết quả quét thực tế

Khi có nhiều findings, hãy mở rộng từ dữ liệu rule sang **một hồ sơ kết luận có căn cứ**. Đừng chỉ đếm ba alerts rồi báo “ba lỗ hổng”.

### 16.1. Bảng ví dụ để luyện phân loại

| ID | Rule/location | Quan sát | Phân loại sơ bộ | Evidence cần bổ sung |
| --- | --- | --- | --- | --- |
| SAST-LAB-A | JDBC concat ở `OrdersController` | HTTP input nối vào SQL syntax | **Confirmed source issue** | Implementation/commit và fix regression |
| SAST-LAB-B | Hardcoded SQL constant trong sample | Có phép nối nhưng không có untrusted input | **FP nếu rule thực sự báo** | Verify literal origins, caller/sink |
| SAST-LAB-C | Query qua `queryBuilder.compose` | Không thấy implementation helper | **Needs verification** | Đọc helper, model source/sink |
| SAST-LAB-D | Alert giống A từ rule khác | Cùng dòng và root cause | **Duplicate candidate** | So paths và affected code |
| SAST-LAB-E | Rule ở `generated/` đã được duyệt loại trừ | Khác policy/quy tắc | **Not applicable hoặc scope review** | Chứng cứ generated, test policy |

Bảng là **case giả định**, không phải output tool được chạy ở lượt này. Học viên phải dùng finding IDs thực từ report nếu có, đồng thời ghi các case *không xuất hiện* khi kiểm độ bao phủ của rule.

### 16.2. Biểu mẫu triage một finding

~~~yaml
# Record nội bộ minh họa, không phải schema chính thức của Semgrep.
finding:
  id: SAST-LAB-A
  rule_id: lab.java.jdbc-direct-string-concatenation
  location:
    file: src/main/java/lab/OrdersController.java
    line: record_actual_line
  source_revision: record_git_sha
  scope: production_java_source
  hypothesis: user_input_reaches_raw_sql
  source: HTTP_category_query_parameter
  sink: JDBC_query
  validation_or_sanitizer: none_observed_in_sample
  verification: confirmed_source_level_issue
  runtime_exploitation: not_tested
  severity: assess_asset_impact_separately
  owner: orders-api-lab
  reviewer: assigned_appsec_reviewer
  recommended_fix: parameterized_query
  evidence: reference_to_redacted_report
  regression_test: required
~~~

**Không dùng trường `verification` như lý do bỏ qua code review.** Các giá trị chỉ là trạng thái do team định nghĩa; cần chuyển chúng sang hệ thống issue tracking thực, không gán là các trạng thái Semgrep API có sẵn.

### 16.3. Thứ tự xử lý findings

Ưu tiên đánh giá:

1. Findings có **source từ người dùng → sink nguy hiểm** và asset nhạy cảm.
2. Findings ảnh hưởng authorization, secrets, crypto, command/SQL execution.
3. Findings có **đường đi chưa rõ**, cần người hiểu framework/custom helper.
4. Duplicates và false positives có bằng chứng để giảm nhiễu.
5. Các cảnh báo maintainability/general quality theo policy riêng.

Không quyết định bằng **alert count** hoặc **màu severity** duy nhất. Nếu tìm thấy một vấn đề có khả năng ảnh hưởng tenant khác, cần phối hợp owner theo chính sách trước khi tiếp tục tự kiểm runtime.

## 17. Xác nhận bản sửa bằng re-scan và test hồi quy

Sau khi sửa code, bước “finding biến mất” chỉ đáng tin khi biết **đã quét lại cùng phạm vi/ruleset**, scanner healthy và một test chứng minh thuộc tính cần bảo vệ.

### 17.1. Quy trình xác minh

1. Lưu **revision A** có vulnerable fixture, report và scope manifest.
2. Sửa `OrdersController` sang **SQL value parameter binding**.
3. Tạo **revision B**; kiểm branch/commit và biết working tree có thay đổi gì.
4. Chạy unit/integration tests có assertions đúng business contract trên synthetic DB.
5. Chạy lại Semgrep với **cùng rule/config, cùng source scope và compatible CLI**.
6. So findings tại **root cause** (không chỉ line number hoặc số alerts).
7. Xác minh no new scan errors/exclusions và expected files vẫn có mặt.
8. Nếu rule không báo nữa, ghi **evidence of remediation at source level**; vẫn cần API/runtime security tests theo policy.

### 17.2. Bảng before/after

| Thuộc tính | Revision A | Revision B |
| --- | --- | --- |
| Build source | Vulnerable code | Bound parameter code |
| Scanner/rule | Pin/record | Giữ tương đương |
| Target | `src/main/java` | `src/main/java` |
| `OrdersController` analyzed | Phải xác minh | Phải xác minh |
| Matching finding | Dự kiến có với rule tương ứng | Dự kiến không còn ở path đã sửa |
| SQL value binding | Không | Có |
| Security regression | Có case kiểm sự nguy hiểm | Có case bảo vệ thuộc tính |
| Run health | HEALTHY mới có kết luận | HEALTHY mới có kết luận |

Nếu finding biến mất vì `src/main/java` bị excluded hoặc rule bị xóa khỏi config, **không ghi FIXED**. Nếu CodeQL/Semgrep nâng phiên bản làm rule engine thay đổi, cần test lại fixtures và so query/rule IDs trước khi kết luận.

### 17.3. Tại sao phải có regression assertions?

Một unit test chỉ kiểm endpoint trả HTTP 200 cho category hợp lệ chưa chứng minh `category` được bind làm **SQL value**. Thực hành nên có test source/DAO hoặc integration instrumentation xác minh query dùng parameter binding, đồng thời test business behavior để tránh fix làm hỏng chức năng.

## 18. Duplicate, suppression và accepted risk

### 18.1. Duplicates không đồng nghĩa xóa bằng chứng

Semgrep và CodeQL có thể cùng báo một SQL source→sink path; hoặc nhiều Semgrep rules cùng match một expression. Khi gộp:

- Ghi **canonical issue ID** và **từng tool observation**.
- Kiểm các reports có thực sự cùng **root cause, source, sink, revision và affected module** không.
- Giữ các **đường đi/affected endpoints** độc lập nếu sửa một helper chưa bao phủ tất cả.
- Sau fix, re-run mọi required checks theo policy.

Không xóa cảnh báo trên module B chỉ vì module A có message tương tự. Hai cùng loại bug nhưng ở hai services có thể là **hai vấn đề cần khắc phục**.

### 18.2. Suppression chỉ nên hẹp

Nếu FP đã được xác minh:

~~~yaml
# Pseudocode quyết định loại trừ, không phải Semgrep ignore config.
suppression:
  finding_id: SAST-LAB-B
  rule_id: lab.java.jdbc-direct-string-concatenation
  scope: exact_location_and_revision_range
  reason: all_sql_fragments_are_compiled_constants
  evidence: reviewed_code_path
  reviewer: appsec-owner
  expires: review_by_policy
  reopen_on: code_or_rule_change
~~~

Không tắt toàn bộ ruleset chỉ để làm bảng findings bằng 0. Một false positive ở fixture không cho phép loại rule khỏi mọi controller.

### 18.3. Accepted risk không phải FP

**FP** là giả thuyết được bác bỏ bằng bằng chứng; **accepted risk** là rủi ro có thật nhưng được người có thẩm quyền chấp nhận trong phạm vi và thời hạn nhất định. **Fixed** là sửa và xác minh ở phiên bản liên quan. Cần để ba kết luận này tách riêng, và mọi accepted risk phải có owner, expiry, control bù và thẩm quyền phê duyệt.

## 19. Đưa kết quả về PR: người đọc cần thấy gì?

Một comment “Semgrep found 8 warnings” không giúp developer sửa. Một báo cáo PR hữu ích phải cho biết **lượt scan có hợp lệ không**, những findings nào mới, ai triage, có path bị bỏ qua không và hành động tiếp theo.

### 19.1. Mẫu tóm tắt PR

~~~text
Project: orders-sast-lab
Revision: <approved commit>
Scanner: Semgrep <actual version>
Ruleset: lab-semgrep.yml <recorded digest>
Target: src/main/java
Required source inventory: verified
Scan health: HEALTHY
Findings:
  Confirmed source-level issue: 1
  False positive with evidence: 1
  Needs verification: 1
  Duplicate observations: 1
Unreviewed high-impact findings: assigned to AppSec
Decision: HOLD until blocking issue fixed and scanner rerun
~~~

Tất cả số liệu trên là **minh họa**, không phải công cụ đã chạy. Nếu còn một required module không được scan, hãy ghi **PARTIAL** ngay cả khi các findings hiện hữu đã được reviewer phân loại.

### 19.2. Tối thiểu hóa bằng chứng chia sẻ

Trong PR chỉ cần **rule ID, code location, đoạn mã đã kiểm, giả thuyết, cách sửa và link bảo vệ tới report**. Không paste API key/secret, đầy đủ source ngoài phạm vi hoặc credentials từ DAST. Việc lưu báo cáo phải có **ACL, retention, data-location** và nguồn gốc commit tương ứng.

## 20. Mở rộng tự chọn: đối chiếu bằng CodeQL

Sau khi đã hiểu Semgrep pattern rule, người học có thể thử **CodeQL** để thấy điểm khác biệt giữa rule pattern và semantic/dataflow queries. Đây là **bài mở rộng**, không thay bước hoàn thành Semgrep nếu thiết bị không có CodeQL hoặc repository không đáp ứng extraction.

### 20.1. Điều kiện mở rộng

- CodeQL CLI được tải/cài đặt từ nguồn tổ chức cho phép, với version đã xác nhận.
- Java sources/build dependencies hiện diện trong **lab**, build tool được cấu hình.
- Có **query suite/pack tương thích Java** và được duyệt theo version CodeQL.
- Có quyền lưu CodeQL database trong workspace tạm **không public**.
- Không tự upload private source hoặc database cho dịch vụ bên ngoài.

### 20.2. Các bước logic

~~~text
1. Chốt exact source revision và module/build inventory.
2. Create CodeQL database cho Java theo CLI/version hỗ trợ.
3. Kiểm database extraction logs và source/module completeness.
4. Resolve approved query suite/pack IDs và dependencies.
5. Analyze database và xuất SARIF.
6. Xác minh query execution health, scan scope và SARIF validity.
7. Đọc source-to-sink path của SQLi nếu query phù hợp báo.
8. So case A/B (vulnerable/fixed) và giải thích khác biệt.
~~~

Các CLI commands của CodeQL có thể khác tùy **version, build mode, query packs và thư viện đã cài**. Không tự đoán đường dẫn pack hoặc khẳng định một query chạy được chỉ vì tên có chữ `security`. Trước khi triển khai, cần đối chiếu **`codeql database create --help`** và **`codeql database analyze --help`** của phiên bản được cấp.

### 20.3. Những khác biệt đáng quan sát

| Tình huống | Semgrep rule local mục 7 | CodeQL với query SQLi thích hợp |
| --- | --- | --- |
| Nối SQL trực tiếp trong đối số `query` | Pattern có thể match | Query dataflow có thể phát hiện nếu model đầy đủ |
| SQL được nối ở helper rồi truyền qua wrapper | Rule local có thể bỏ sót | Có thể theo path nếu custom wrapper/model được hỗ trợ |
| Nối hai hằng số | Rule pattern có thể nhiễu | Taint query có thể loại nếu không có source |
| Parameterized query | Rule direct concat thường không match | Query có model sanitizer/binding cần kiểm |
| Project thiếu module | Cả hai đều có scope gap | Database extraction gap có thể nghiêm trọng |

**Không tuyên bố CodeQL chắc chắn phát hiện mọi biến thể.** Khả năng thực tế phụ thuộc query suite, versions, language models và source corpus. Hai công cụ báo cùng root cause là **hai observations**, không tự là hai lỗ hổng độc lập.

## 21. DAST chỉ là bước bổ trợ được cấp quyền, không thay SAST

Nếu một finding cần xác minh runtime, nhóm có thể thiết kế bài kiểm thử **OWASP ZAP hoặc API integration tests** trong staging được phê duyệt. Nhưng bài hiện tại là **chạy SAST đầu tiên**, không yêu cầu người học chủ động quét hệ thống ngoài lab.

### 21.1. Khi nào cần DAST?

| Nghi vấn | Bằng chứng SAST | Bằng chứng runtime có thể bổ sung |
| --- | --- | --- |
| SQL string concatenation | Source→sink theo code | Truy vấn được bind đúng tại runtime; test trong synthetic DB |
| Missing object authorization | Code review thấy thiếu guard | User B không đọc object A bằng fixture A/B |
| Unsafe redirect | Source nhận `next` và trả `Location` | Endpoint chỉ cho chuyển tới route nằm trong allowlist |
| Output encoding | Source renderer không rõ context | Browser lab xác minh DOM/render behavior |
| Cookie policy | Source config có vẻ thiếu flag | Header `Set-Cookie` trên staging dưới TLS thật |

Một ZAP finding không đủ nếu **auth chưa setup, login page trả 200 hoặc operation chưa được crawl**. Cần scan health, phạm vi và positive/negative controls tương tự SAST. Nếu target chưa được owner cho phép, chỉ ghi **NOT_TESTED** và đề xuất test về sau theo quy trình hợp lệ.

### 21.2. Quan hệ bằng chứng

~~~mermaid
flowchart LR
    A["SAST code finding"] --> B["Source/code reviewer"]
    B --> C["Root-cause hypothesis"]
    C --> D["Fix + unit/integration tests"]
    C --> E["Authorized staging DAST if needed"]
    D --> F["Re-scan SAST"]
    E --> G["Observe controlled runtime behavior"]
    F --> H["Combined verified disposition"]
    G --> H
~~~

Không dùng **kết quả không tái hiện** từ một môi trường staging chạy bản cũ làm bằng chứng rằng code mới an toàn. Gắn mỗi report với **commit/image, account/role, route, fixture và timestamp**.

## 22. Thiết kế quality gate CI/CD tối thiểu cho SAST đầu tiên

Một khi đã có scope manifest và quy trình triage, có thể đưa SAST vào PR. Khi mới áp dụng, nên **pilot trên lab hoặc một tập repo được duyệt**, xác minh scan health rồi mới mở rộng gate.

### 22.1. Ba trục phải đánh giá riêng

| Trục | Câu hỏi | Trạng thái khi không hợp lệ |
| --- | --- | --- |
| **Execution health** | Scanner/rule config/report đã chạy và parse thành công? | FAIL/UNKNOWN |
| **Coverage health** | Required modules/languages/rules được phân tích? | PARTIAL/HOLD |
| **Finding policy** | Có new confirmed/blocking issues hoặc items phải triage? | FAIL/HOLD theo policy |

Một số team áp gate **new findings** để không chặn mọi PR bởi nợ legacy, nhưng vẫn cần quản lý **confirmed critical legacy risks** riêng và không được thay baseline để “xóa” issue mới.

### 22.2. Sơ đồ pipeline

~~~mermaid
flowchart TD
    A["PR checkout exact commit"] --> B["Validate source + module inventory"]
    B --> C["Semgrep approved config"]
    C --> D["Validate scanner exit, report, rule coverage"]
    D --> E{"Healthy + sufficient scope?"}
    E -->|Không| F["BLOCK/HOLD: SCAN_FAILURE or PARTIAL"]
    E -->|Có| G["Compare findings with reviewed baseline"]
    G --> H{"Blocking new issue?"}
    H -->|Có| I["Triage, fix or approved exception"]
    H -->|Không| J["Other mandatory security/test gates"]
    J --> K{"All gates valid for same commit?"}
    K -->|Không| F
    K -->|Có| L["Eligible for merge review"]
~~~

### 22.3. Policy pseudocode

~~~yaml
# Mô tả logic, không phải file CI/GitHub Actions có thể chạy.
pr_security_gate:
  repository: orders-sast-lab
  source_revision: exact_ci_commit
  required_paths: approved_scope_manifest
  sast:
    tool: semgrep
    rule_version: pinned_and_reviewed
    require_valid_report: true
    require_complete_required_scope: true
    require_zero_unapproved_blocking_new_issues: true
    require_triage_for_uncertain_high_impact_findings: true
  fail_safe:
    scanner_error: BLOCK
    missing_source_module: HOLD
    ruleset_missing: BLOCK
    stale_result: BLOCK
    report_parse_error: BLOCK
  artifacts:
    redacted_report_only: true
    scoped_access: true
    retention: approved_policy
~~~

Đừng copy file trên vào pipeline rồi coi policy đã hoạt động. Cần map sang **tính năng CI, rule engine, issue tracker và artifact store** thực, sau đó chạy **negative tests cho scanner failure, missing module và stale commit**.

### 22.4. Không để `continue-on-error` che mất yêu cầu bảo mật

Một pipeline có thể cho phép job Semgrep thất bại mà PR vẫn xanh nếu cấu hình scan như **non-blocking optional job** trong khi policy nói nó là required check. Cần thống nhất rõ:

- Khi nào scanner chỉ **informational/pilot**?
- Khi nào nó trở thành **merge-blocking**?
- Nếu report invalid, **ai nhận cảnh báo và ai được duyệt exception**?
- Có ai được **tắt job hoặc thay config ngay trong PR** hay không?

Không biến **mất kết nối registry**, **timeout** hoặc **invalid YAML** thành “0 findings”.

## 23. Đo chất lượng lần chạy đầu: nhiều cảnh báo chưa chắc tốt

Chạy SAST lần đầu thường tạo **baseline** cho các lần sau. Không nên đặt mục tiêu “càng nhiều alerts càng tốt” hoặc “càng ít alerts càng an toàn”. Điều cần đo là **phạm vi, khả năng phát hiện, chất lượng cảnh báo và thời gian xử lý**.

### 23.1. Bộ chỉ số tối thiểu

| Metric | Cách đo | Tránh hiểu nhầm |
| --- | --- | --- |
| **Required files analyzed** | So set file bắt buộc và report/diagnostics | Không chỉ đếm tất cả file |
| **Required rules active** | Ghi ID/version của ruleset được chọn | Cài pack không có nghĩa đã chạy |
| **Scan failure rate** | Số runs lỗi/tổng runs theo khoảng thời gian | Không loại lỗi khỏi mẫu số |
| **New security findings** | Findings mới sau baseline cùng policy | Không trộn nợ tồn đọng |
| **Confirmed/FP/uncertain** | Reviewer decisions trên findings được triage | Không tự chấm TP theo severity |
| **Median time to triage** | Thời gian từ issue đến reviewer decision | Không phải thời gian fix |
| **Fix verification rate** | Fixes có re-scan và test | Một alert biến mất chưa đủ |
| **Coverage gaps** | Modules/rules thiếu hoặc skipped | Không coi N/A khi thực ra FAILED |
| **Baseline drift** | Changes về rule/engine/source inventory | Đừng suy là code regression |
| **Policy exception aging** | Waivers sắp hết hạn/quá hạn | Tránh suppress vĩnh viễn |

### 23.2. Một báo cáo tổng hợp giả định

~~~text
Run SAST-LAB-001
  Required Java files:           4
  Analyzed required Java files:  4
  Selected lab rule IDs:         1
  Scanner errors:                0
  Findings needing triage:       3
  Confirmed source issues:       1
  False positives reviewed:     1
  Needs verification:           1
  Release decision:             HOLD

Reason:
  Confirmed SQL concatenation requires fix;
  one uncertain finding still needs a reviewer.
~~~

Các con số chỉ để minh họa cách ghi. Nếu còn file/rule bị missing, đổi trạng thái health thành **PARTIAL** và giải thích tác động. Một dashboard có 100% runs “xanh” khi mọi lỗi scanner bị bỏ qua có thể tệ hơn một dashboard trung thực phản ánh các lần bị HOLD.

## 24. Runbook xử lý các lỗi thực hành phổ biến

| Hiện tượng | Nguyên nhân có thể | Cách kiểm an toàn |
| --- | --- | --- |
| `semgrep` không tìm thấy | CLI chưa được cài, PATH sai | Dùng installation guide của bản được duyệt; không tải binary lạ |
| YAML không parse | Sai indent/cú pháp của rule | Kiểm bằng chức năng validate/help của đúng CLI |
| 0 findings ở fixture lỗi | Rule không match AST, scope sai hoặc source khác | Đọc code thực, rule pattern, diagnostics và revision |
| Warning xuất hiện ở code safe | Rule quá rộng/constant concatenation | Kiểm input origins; FP candidate hoặc tighten rule |
| JSON không tồn tại | Sai output path/quyền ghi hoặc scanner lỗi | Kiểm exit/log và thư mục output; không điền 0 |
| File bị skip | Ignore rules, file size, extension, parser, permissions | Đối chiếu inventory và ghi lý do |
| Tool scan quá lâu | Quá nhiều files, rule tốn tài nguyên, runner yếu | Kiểm logs, giới hạn scope được duyệt, không xóa security module |
| Report chứa private path/secret | Raw snippet/log chưa được lọc | Quarantine, redact và kiểm artifact policy |
| CodeQL 0 paths | Query không chạy, extraction thiếu, library model chưa đủ | Kiểm database/query manifest, không tuyên bố secure |
| PR report khác scan local | Commit, flags, ruleset, working tree, environment khác | So provenance trước khi đánh giá regression |
| Issue không còn sau fix | Đã sửa hoặc rule bị bỏ/scan thiếu | Chạy lại cùng scope/config và test |
| Reviewer không biết business context | Ownership/role/tenant policy chưa rõ | Giao AppSec/app owner, đánh Needs verification |

### 24.1. Quy tắc điều tra

~~~text
If scanner cannot parse report:
    status = SCAN_FAILURE
Else if required sources or rules are missing:
    status = PARTIAL_COVERAGE
Else:
    status = VALID_ANALYSIS
    triage every relevant finding

Only then:
    evaluate pass, fail, hold or accepted exceptions.
~~~

Đây là **pseudocode** để học logic, không phải script sẵn chạy. Không lược bỏ nhánh báo lỗi để tránh pipeline bị đỏ.

## 25. Case study tổng hợp: báo cáo 0 findings nhưng thiếu controller

### 25.1. Bối cảnh giả định

Một nhóm Java mới đưa Semgrep vào CI. Trong PR, kỹ sư vô tình scan:

~~~powershell
# Ví dụ sai scope trong phòng lab.
semgrep scan --config .\lab-semgrep.yml .\docs
~~~

Lệnh hoàn tất và không tìm thấy kết quả. Reviewer mới nhìn **0 findings**, nhưng inventory dự kiến có `OrdersController.java` trong `src/main/java`.

### 25.2. Dữ liệu đối chiếu

| Điều cần kiểm | Mong đợi | Thực tế giả định |
| --- | --- | --- |
| Scope | Java production sources | `docs/` |
| Ruleset | Lab Java SQL concat rule | Đã nạp nhưng không có file Java đúng phạm vi |
| Required controller | Phải được phân tích | **Không** |
| JSON result count | Không quyết định health | 0 |
| Run health | HEALTHY nếu đủ source | **SCOPE_MISMATCH** |
| Quyết định PR | Triage findings nếu có | **HOLD và chạy lại** |

Đây là lý do một **run with 0 results** có thể cần xử lý gấp hơn một run with several verified alerts: một lần quét bỏ sót toàn bộ controller không cung cấp bảo đảm gì về phần mã ấy.

### 25.3. Chạy lại đúng scope

Team cập nhật target sang `src/main/java`, khóa commit và xác nhận các required files có trong analysis. Rule local báo mẫu ghép SQL ở `OrdersController`. Reviewer đọc source, nhận ra HTTP input được nối vào SQL syntax, tạo ticket và sửa bằng parameter binding.

### 25.4. Trạng thái sau sửa

~~~text
Revision A:
  Source scope: complete
  SAST: one unsafe concatenation observed
  Verification: confirmed source-level issue
  Decision: FAIL/HOLD

Revision B:
  Source scope: complete
  SAST: previous matching unsafe construct no longer present
  Fix: query uses bound parameter
  Regression tests: verified
  Decision: eligible for remaining required gates
~~~

Không ghi “security fully passed” nếu **required API authorization tests hoặc DAST checks** khác vẫn chưa hoàn tất. Bài tập minh họa sự khác nhau giữa **SAST done** và **release security done**.

### 25.5. Bài học rút ra

- **Kiểm scope trước triage.**
- **Rule match không là exploit proof.**
- **Giảm alerts do sửa code khác giảm alerts do tắt rule.**
- **Bản sửa cần re-scan và regression test.**
- **Báo cáo PR phải nêu cả findings và scan coverage health.**

## 26. Bài thực hành có hướng dẫn: từ zero đến bản triage đầu tiên

### 26.1. Chuẩn bị

Học viên nhận một repository **Java/Spring lab** hoặc tạo một repository tổng hợp tương đương theo hướng dẫn của người phụ trách. Các file mẫu ở mục 4–7 là **nội dung minh họa để học viên đưa vào repo lab**, không phải tài nguyên đã có sẵn hoặc đã được công cụ tạo trong bài này.

**Không cần khởi động server hoặc thử payload khai thác** để hoàn thành phần SAST cơ bản. Bài này sử dụng source code và rule local; DAST chỉ là tùy chọn khi có staging và authorization riêng.

### 26.2. Nhiệm vụ A — Xác nhận quyền và inventory

1. Ghi **repo name, lab owner, source revision** và phạm vi cho phép.
2. Lập danh sách production Java files **cần phân tích**, không chỉ tổng số.
3. Liệt kê các **test/generated/vendor files** và lý do include/exclude.
4. Giải thích vì sao `OrdersController` và `SecurityConfiguration` thuộc scope.
5. Chỉ ra nơi lưu **scanner reports** an toàn và policy xóa cuối buổi.

**Điều kiện đạt:** Có bảng mapping expected paths và owner, không dùng câu “scan toàn repo” nhưng không chỉ ra tệp nào là bắt buộc.

### 26.3. Nhiệm vụ B — Dùng rule local và chạy scan

1. Chuẩn bị rule `lab.java.jdbc-direct-string-concatenation`.
2. Kiểm YAML hợp lệ trên CLI được cài.
3. Chạy Semgrep trên **`src/main/java`**, không quét `reports/`.
4. Ghi scanner version, command, start/end, exit và output.
5. Xuất JSON trong vùng được phép, mở report và ghi finding IDs/path/line.
6. Kiểm có **parser errors, skipped files hoặc rule selection gaps** không.

**Điều kiện đạt:** Một run có report, inventory, diagnostics và provenance. Không bắt buộc một số lượng alert nhất định vì kết quả thực phụ thuộc **fixtured code, rule match và version**.

### 26.4. Nhiệm vụ C — Xác minh phạm vi

So:

~~~text
E: expected Java production files
D: files discovered by scanner
S: files analyzed successfully
X: skipped/excluded/failed files
~~~

Điền bảng từng file. Nếu không lấy được per-file coverage từ một report JSON, dùng thêm **scanner logs/verbose diagnostics** và inventory độc lập; ghi rõ **độ chắc chắn và giới hạn của output**.

**Điều kiện đạt:** Không còn **required files/rules chưa được xử lý** hoặc có documented exception và compensating control. Nếu thiếu controller, nộp trạng thái **PARTIAL/SCOPE_MISMATCH**, không giả PASS.

### 26.5. Nhiệm vụ D — Phân loại ba trường hợp

Học viên xem:

| Case | Điều cần xác minh | Kết quả mong đợi theo ground truth lab |
| --- | --- | --- |
| Raw SQL concat trực tiếp | HTTP source → SQL syntax → query sink | TP ở mức source khi đường dữ liệu thực |
| Two constants joined | Có untrusted source không? | Không phải confirmed SQL injection chỉ từ phép nối |
| SQL query qua custom wrapper | Helper có binding/guards không? | Needs verification khi implementation chưa biết |

Ghi **đúng finding nào tool báo và finding nào không báo**. Không tự lập danh sách results như thể scanner đã phát hiện cả ba; thiếu match trên case custom wrapper là **rule limitation** cần được báo.

### 26.6. Nhiệm vụ E — Sửa và kiểm hồi quy

1. Dùng **parameterized query** thay raw string concatenation.
2. Chạy lại unit/integration tests nếu lab cung cấp.
3. Chạy lại Semgrep với cùng scope/config.
4. So **source revision, rule version, file inventory, finding location**.
5. Giải thích vì sao alert biến mất **do source fix**, không do đổi rule/exclusion.
6. Đặt finding thành **FIX VERIFIED** chỉ khi có đủ bằng chứng cho phạm vi đã đánh giá.

### 26.7. Nhiệm vụ F — Cố tình kiểm tra gate khi scanner hỏng

Không phá scanner hoặc hạ tầng dùng chung. Dùng **mock outputs hoặc một config file sai chỉ trong sandbox cá nhân** để diễn tập:

- Cấu hình rules không parse được.
- Target là `docs/` thay vì Java source.
- JSON report bị thiếu.
- Scanner result từ commit cũ.
- Một required file bị exclude.

Đối với từng trường hợp, học viên trình bày **hành động đúng** của gate: BLOCK/HOLD, báo nguyên nhân, rerun sau fix; **không PASS vì 0 findings**.

### 26.8. Nhiệm vụ G — Nộp báo cáo cuối

Nộp một báo cáo ngắn gồm:

1. **Scope/authority**: repo lab, revision, owner, modules và exclusions.
2. **Run evidence**: CLI, ruleset, command, exit/status, artifacts.
3. **Coverage evidence**: E/D/S/X và missing source nếu có.
4. **Findings**: rule, file/line, hypothesis, verification, priority.
5. **FP/unknown rationale**: lý do, evidence và reviewer.
6. **Fix**: before/after, unit/security regression và re-scan.
7. **Gate**: PASS/FAIL/HOLD, blockers và điều kiện chạy lại.
8. **Limitations**: rule local hẹp, chưa thay thế CodeQL/DAST khi cần.
9. **Evidence handling**: nơi lưu, quyền truy cập, redaction và retention.

Không dán raw secrets hoặc mã nguồn nhạy cảm vào báo cáo. Mọi snippet phải nằm trong phạm vi được phép chia sẻ.

## 27. Rubric đánh giá bài thực hành

Tổng điểm tham khảo **100**; có thể điều chỉnh theo năng lực lớp học và sản phẩm sử dụng. Điểm không thay việc đánh giá một **security blocker** thật.

| Tiêu chí | Điểm | Đạt yêu cầu khi |
| --- | ---: | --- |
| Quyền và scope manifest | 10 | Xác định đúng repo/commit/target/exclusions |
| Ground truth fixtures | 10 | Có vulnerable, fixed, benign và phân biệt rõ |
| Chạy Semgrep | 10 | Lệnh/config/version/exit/report có thể tái lập |
| Scan health | 10 | Không đánh đồng exit 0 và no vulnerabilities |
| Source coverage | 15 | Đối chiếu từng required file, giải thích skipped |
| Đọc findings | 10 | Hiểu rule/path/line/message, không suy severity tùy tiện |
| Triage | 15 | TP/FP/Needs verification có source–sink reasoning |
| Fix/re-scan | 10 | Cùng phạm vi, regression evidence và diff |
| Gate/CI proposal | 5 | Fail-safe cho invalid/missing/stale results |
| Evidence/security hygiene | 5 | Không rò secrets, ghi provenance và giới hạn |
| **Tổng** | **100** | |

### 27.1. Những lỗi dẫn đến chưa đạt dù điểm trình bày cao

- Dùng **source code hoặc repository ngoài phạm vi** được phép.
- Tự tạo kết quả **scanner đã chạy** khi thực tế chưa chạy.
- Đánh dấu **0 findings = secure** khi scope hoặc rule selection sai.
- Thay **source exclusions** để bypass alert mà không có review.
- Lưu private token/secret vào artifact công khai.
- Gọi **confirmed exploit** chỉ từ message hoặc HTTP 500 chưa được kiểm.
- Tắt required CI scanner job để PR xanh nhưng báo rằng gate đã đạt.

### 27.2. Đối chiếu người học – người đánh giá

Người học phải có thể giải thích **một alert cụ thể đã được phân loại thế nào**, cũng như **một file cụ thể đã được đưa vào scan ra sao**. Người đánh giá nên hỏi về **một negative case** (missing module, FP constant hoặc scanner crash) để xác minh học viên không chỉ học thuộc lệnh.

## 28. Những hiểu lầm thường gặp trong lần SAST đầu tiên

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “SAST là DAST nhưng chạy trên source.” | Hai kỹ thuật dùng chứng cứ và mô hình phạm vi khác nhau. |
| “Cài Semgrep là đã quét.” | Phải có ruleset, target, run hoàn tất và report hợp lệ. |
| “Một lệnh chạy từ repo root mặc định quét đủ mọi module.” | Ignore/scope/parser/build ảnh hưởng tệp thực sự được phân tích. |
| “0 findings đồng nghĩa an toàn.” | Chỉ không có results trong phần rules/source được đánh giá. |
| “JSON parse được nghĩa scan health đầy đủ.” | Có thể thiếu required modules, rules hoặc errors không nằm trong report. |
| “Severity ERROR chứng minh khai thác được.” | Severity là metadata/priority, còn xác minh đòi evidence. |
| “Nối chuỗi luôn là SQL injection.” | Cần untrusted source đi vào SQL syntax và sink tương ứng. |
| “Một code snippet bị flag là source→sink path hoàn chỉnh.” | Phải đọc caller, source, sink và sanitizer/guard. |
| “Rule không match wrapper nghĩa wrapper an toàn.” | Có thể rule quá hẹp hoặc model chưa hiểu. |
| “False positive là finding không tái hiện ở staging.” | Không tái hiện chưa đủ bác bỏ giả thuyết source-level. |
| “FP cần tắt cả rule.” | Cần suppression hẹp và regression tests. |
| “Một issue từ hai công cụ là hai lỗ hổng.” | Có thể là hai observations cùng root cause. |
| “Sửa message của rule làm alert biến mất là đã fix.” | Thay rule/config không sửa mã. |
| “Scanner process exit 0 nghĩa quality gate PASS.” | Phải tách execution health và finding policy. |
| “Cảnh báo legacy có thể bỏ hết khi new code sạch.” | Confirmed high-risk legacy issues vẫn cần risk process. |
| “CodeQL 0 alerts bác bỏ findings Semgrep.” | Query/extraction/model coverage khác nhau. |
| “DAST 200/500 tự xác nhận SAST finding.” | Cần business behavior và target/identity context. |
| “Generated/vendor files luôn được exclude.” | Phải đánh giá policy và nguy cơ code thực được deploy. |
| “Đẩy raw report lên PR là cách nhanh nhất để review.” | Có thể lộ source/secrets; cần redaction và ACL. |
| “CI scan fail thì cho bypass để đỡ chậm.” | Missing required analysis phải BLOCK/HOLD hoặc exception đúng thẩm quyền. |

## 29. Câu hỏi tự đánh giá

**Câu 1.** SAST khác DAST ở đối tượng đầu vào và kiểu bằng chứng như thế nào?

**Câu 2.** Vì sao output 0 findings chưa đủ chứng minh code an toàn?

**Câu 3.** Những trường nào của scope manifest giúp biết scanner có đúng commit không?

**Câu 4.** Vì sao `src/main/java` và `src/test/java` cần được phân biệt khi triage?

**Câu 5.** Generated code có luôn được loại khỏi SAST không?

**Câu 6.** Rule local `$JDBC.query($LEFT + $RIGHT, ...)` kiểm điều gì và không kiểm điều gì?

**Câu 7.** Vì sao cần vulnerable, fixed và benign fixtures?

**Câu 8.** Một biến HTTP `category` bị nối trực tiếp vào SQL query có security issue gì?

**Câu 9.** Cách xử lý đúng cho SQL values so với dynamic table/column names là gì?

**Câu 10.** Nếu Semgrep không match SQL concat xảy ra ở một biến trung gian, kết luận nào hợp lý?

**Câu 11.** Vì sao không nên coi `--config auto` là một ruleset bất biến?

**Câu 12.** Run manifest cần ghi những thứ gì ngoài JSON result?

**Câu 13.** Exit code 0 có tự cho biết không có findings không?

**Câu 14.** Trong JSON result, `check_id`, `path` và `start.line` phản ánh thông tin gì?

**Câu 15.** Khi report JSON hợp lệ nhưng không liệt kê skipped files, cần làm gì?

**Câu 16.** Các tập E, D, S và X trong xác minh scope khác nhau thế nào?

**Câu 17.** Vì sao số files đã scan bằng số dự kiến vẫn có thể là sai scope?

**Câu 18.** Nếu `OrdersController.java` bị skip do parser error, trạng thái health là gì?

**Câu 19.** TP ở mức source và confirmed runtime exploit khác nhau ở đâu?

**Câu 20.** Khi phát hiện một nối SQL gồm hai hằng số, có nên tự ghi Critical SQLi không?

**Câu 21.** Nếu `queryBuilder.compose` chưa có implementation trong scope, cần phân loại finding thế nào?

**Câu 22.** Severity/impact/confidence/verification khác nhau như thế nào?

**Câu 23.** False positive, not reproducible và accepted risk có tương đương không?

**Câu 24.** Hai findings Semgrep và CodeQL cùng source→sink path nên xử lý thế nào?

**Câu 25.** Một alert biến mất sau khi sửa. Điều kiện nào để ghi FIX VERIFIED?

**Câu 26.** Vì sao việc thay exclusions hoặc rule profile có thể khiến metrics “tốt hơn” giả?

**Câu 27.** Khi một PR scan thất bại nhưng không có report, CI gate đúng phải ra quyết định gì?

**Câu 28.** Làm thế nào để tránh áp status scan từ commit A lên commit B?

**Câu 29.** Có thể dùng kết quả ZAP không có authenticated coverage để bác bỏ finding thiếu authorization ở source không?

**Câu 30.** Một báo cáo SAST đầu tiên được chấp nhận cần chứa những gì?

### Gợi ý đáp án

1. SAST phân tích source/bytecode/semantic model, DAST quan sát ứng dụng chạy; cả hai có giới hạn coverage khác nhau.
2. Có thể quét sai folder, thiếu rule, parser lỗi, ignore file hoặc scan scope quá hẹp.
3. Repository, branch, commit SHA, trạng thái working tree, module inventory và thời gian run.
4. Test-only code có deployment/reachability khác production; có thể scan riêng nhưng không đồng nhất rủi ro.
5. Không. Phải xác minh có thực là generated, có code nguy hiểm và lý do chính sách cho phép exclude.
6. Kiểm phép nối chuỗi trực tiếp trong lời gọi `query`; không chứng minh input không tin cậy, không theo toàn bộ taint path.
7. Để bắt lỗi thật, kiểm hiệu quả bản sửa và tránh FP/negative expectation sai.
8. Untrusted input được chèn vào SQL syntax, cần parameterization và xác minh source→sink.
9. SQL values dùng bound parameters; identifiers cần allowlist/mapping cấu trúc, không truyền tùy ý.
10. Rule limitation/possible FN, phải đọc code và bổ sung rule/engine phù hợp trước khi đánh giá.
11. Registry, config resolution, tool version hoặc account capability có thể thay tập rule; cần pin/record.
12. Version scanner, config digest, target, commit, thời gian, exit, output, errors và scope health.
13. Không. Exit status phản ánh contract/mode/flags; có thể có alerts dù process thành công.
14. Rule ID, file location và vị trí match; chưa là source→sink hoặc exploit proof.
15. Đối chiếu scanner logs/summary/diagnostics với inventory và ghi các giới hạn không xác minh được.
16. E expected, D discovered, S successfully analyzed, X skipped/excluded/failed.
17. Vì hai tập có thể chứa những filenames khác nhau nhưng cùng count; so per-file identifiers.
18. PARTIAL_COVERAGE hoặc SCAN_FAILURE tùy policy; không full PASS.
19. Source TP xác nhận pattern/đường code nguy hiểm; runtime exploit cần behavior/điều kiện chạy được kiểm chứng riêng.
20. Không. Cần untrusted input, sink và guard context; constant join không đủ chứng minh SQLi.
21. Needs verification, ghi thiếu wrapper implementation/model và giao owner xác minh.
22. Severity nói về mức độ do rule/impact; confidence phản ánh chất lượng evidence; verification cho biết đã xác minh đến đâu.
23. Không. FP bác bỏ giả thuyết; not reproduced chưa đủ; accepted risk vẫn có rủi ro và cần approval có hạn.
24. Đối chiếu root cause, commit, paths và affected assets, giữ cả hai observations khi deduplicate.
25. Source đã sửa, same/compatible rule/scope chạy healthy, code/tests đạt và issue root cause đã được kiểm.
26. Có thể ẩn finding bằng cách giảm detection/coverage, không phải remediation.
27. BLOCK/HOLD/SCAN_FAILURE, không được coi không có findings là thành công nếu report thiếu.
28. Gắn analysis/report với exact source SHA, kiểm commit và dùng required status mới nhất cho PR head.
29. Không. DAST thiếu auth/coverage không cung cấp đối chứng hợp lệ cho business authorization.
30. Scope/owner/revision, scanner/ruleset/provenance, run health, required-file coverage, findings và triage evidence, fix/re-scan, gate status, limitations và cách lưu evidence an toàn.

## 30. Checklist nghiệm thu và kết luận

### 30.1. Checklist trước khi chấm lần SAST đầu tiên

| Hạng mục | Chỉ đạt khi |
| --- | --- |
| **Quyền thực hiện** | Repository, source và môi trường kiểm thử được cấp phép |
| **Source revision** | Git SHA và working tree được ghi rõ |
| **Scope manifest** | Các modules/files bắt buộc và exclusions có lý do |
| **Ruleset** | File config, rule IDs và version/hash có nguồn gốc |
| **Scanner** | Version/lệnh/exit/diagnostics được lưu |
| **Output** | Report JSON/SARIF thực sự tồn tại và parse được |
| **Execution health** | Không có lỗi phá vỡ required analysis |
| **Coverage health** | Required Java files và rules đã được xử lý |
| **Findings** | Rule/path/line/hypothesis được đọc trong code |
| **Source→sink** | Có reasoning về input, guard, sanitizer và sink |
| **Triage** | TP, FP, Needs verification, duplicate, N/A khác nhau |
| **Severity** | Không nhầm rule severity với verified business impact |
| **Fix** | Có chỉnh code đúng root cause và test regression |
| **Re-scan** | Cùng scope/ruleset hoặc đổi policy được giải thích |
| **CI gate** | Scanner failure/partial/stale không trở thành PASS |
| **DAST bổ trợ** | Chỉ chạy trên staging được cấp quyền, không coi thiếu scan là PASS |
| **Bằng chứng** | Redacted, scoped access, retention và provenance |
| **Owners** | Có developer/reviewer/CI owner và next action |
| **Hạn chế** | Rule hẹp, unknown wrappers, model/edition gaps được nêu |
| **Kết luận** | Có PASS/FAIL/HOLD có căn cứ, không chỉ alert count |

### 30.2. Mẫu kết luận cho người học

~~~text
EXERCISE: SAST-LAB-001
Target repository: orders-sast-lab
Source revision: <actual commit SHA>
Scanner and version: Semgrep <actual CLI version>
Ruleset: lab-semgrep.yml <actual checksum>
Target: src/main/java
Required file coverage: <verified / incomplete>
Run health: <HEALTHY / PARTIAL / FAILED>
Findings:
  - Confirmed source issues: <actual count>
  - False positives reviewed: <actual count>
  - Needs verification: <actual count>
  - Duplicate observations: <actual count>
Fix and regression: <evidence>
External SAST/DAST checks: <not required / done / pending>
Decision: <PASS / FAIL / HOLD under lab policy>
Blockers and owner: <list>
Evidence storage/retention: <approved location and deadline>
~~~

Không điền số liệu giả vào template rồi trình bày như đã chạy scanner. Trong bài thực hành, kết quả **HOLD vì scanner health chưa đạt** vẫn là một kết luận kỹ thuật đúng nếu được chứng minh bằng inventory và logs. Học viên cần hiểu **tại sao hệ thống chưa thể đưa ra quyết định**, thay vì ép báo cáo luôn có màu xanh.

### 30.3. Quy trình ngắn gọn để nhớ

~~~text
PREPARE
  Xác nhận quyền, commit, modules và rules.
SCAN
  Chạy Semgrep, lưu exit/log/report.
VERIFY SCOPE
  So required files/rules với thực tế analyzed.
TRIAGE
  Đọc code source→sink; TP, FP, uncertain, duplicate.
FIX
  Parameterization, guards hoặc control phù hợp; tạo tests.
RE-SCAN
  Giữ comparable scope và ghi provenance.
GATE
  Fail-safe khi invalid scan/coverage; không bypass security blockers.
REPORT
  Chia sẻ bằng chứng đã redact và next actions.
~~~

### 30.4. Kết luận

**Chạy SAST đầu tiên không chỉ là thực hiện một lệnh Semgrep và nhìn số lượng cảnh báo.** Một bài thực hành thành công cần chứng minh scanner đã phân tích **đúng mã nguồn, đúng revision, đúng tập quy tắc**, nhận diện được file/rule bị bỏ qua và có một phương pháp **đọc – xác minh – phân loại** alerts theo căn cứ source, sink, guard và business context.

Bắt đầu với **ba dạng mẫu code có ground truth** giúp nhìn rõ khác biệt giữa **detection**, **false positive** và **coverage gap**. Khi sửa lỗi, phải kiểm source fix và regression bằng **re-scan cùng phạm vi**, không lặng lẽ thay rule hoặc exclusions. Trong CI/CD, trạng thái **scanner lỗi, report thiếu, module bị bỏ qua hoặc kết quả từ commit cũ** phải được quản trị riêng với trạng thái **có hay không có findings**.

Trong module **DEVSECOPS_SAST_DAST**, Semgrep là bước thực hành SAST dễ bắt đầu; **CodeQL** bổ sung semantic/dataflow analysis khi có query và database hợp lệ, còn **OWASP ZAP và API tests** quan sát ứng dụng đang chạy trong phạm vi được cấp phép. Sự kết hợp này chỉ đáng tin khi mỗi công cụ có **scope, bằng chứng, giới hạn và người chịu trách nhiệm** rõ ràng. Nắm vững chu trình **quét đúng – đọc đúng – phân loại đúng – sửa đúng – kiểm lại đúng** là nền tảng để triển khai SAST/DAST lâu dài trong CI/CD.
