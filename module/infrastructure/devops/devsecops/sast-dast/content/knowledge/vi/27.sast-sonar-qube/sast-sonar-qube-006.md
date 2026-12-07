# Đọc vị trí phát hiện và hướng dẫn khắc phục

Một pipeline Java/Spring Boot báo SonarQube có **3 vấn đề Security, 5 vấn đề Reliability và 18 vấn đề Maintainability**. Kỹ sư mở issue đầu tiên tại `OrderService.java:87`, thấy dòng gọi `jdbc.query(sql, ...)` và nút “How can I fix it?”. Nếu chỉ sửa đúng dòng 87 bằng một suppression hoặc đổi cách ghép chuỗi để rule không còn match, nhóm có thể **không giải quyết nguyên nhân**: input từ HTTP vẫn đi tới SQL dưới dạng cú pháp. Ở vấn đề khác, SonarQube đánh dấu một cookie là **Security Hotspot**; kỹ sư tưởng đó là vulnerability xác nhận và tạo ticket critical, dù chính sách HTTPS và nơi thiết lập cookie còn cần được xem xét.

Điều quan trọng nhất khi đọc kết quả SAST là phân biệt **công cụ đang chỉ vào đâu**, **thông điệp của rule nói gì**, **dòng dữ liệu dẫn tới risk ra sao**, **điều kiện nào khiến finding đúng hoặc sai** và **đâu là bản sửa có thể được xác minh**. **Một vị trí được gạch chân không nhất thiết là nơi bắt nguồn lỗi**. Một issue được hệ thống chuyển sang `Fixed` sau lần phân tích mới cũng chưa tự chứng minh hành vi bảo mật đã an toàn nếu scan scope/ruleset đã thay đổi.

Bài thuộc chương **SAST với SonarQube** của module **DEVSECOPS_SAST_DAST**. Người học thực hành đọc vị trí phát hiện, lý do và hướng dẫn khắc phục SonarQube; phân biệt **SAST với DAST**; đọc/xác minh cảnh báo và false positives; phối hợp **Semgrep, CodeQL và OWASP ZAP**; và đưa việc xác minh sửa lỗi vào **CI/CD**.

> **Phạm vi và phiên bản:** Tên trường, loại issue, mức severity, vị trí các tab và hành động triage có thể khác theo **SonarQube Server/Cloud, phiên bản, edition, quyền người dùng, chế độ Standard Experience hoặc Multi-Quality Rule (MQR)**. Nội dung mô tả quy trình và thuật ngữ hiện dùng trong tài liệu SonarQube Server; khi thao tác phải đối chiếu giao diện và tài liệu đúng phiên bản. Các rule IDs, paths, API responses, số liệu và project trong ví dụ là **giả lập** trừ khi được ghi rõ. Không active scan ứng dụng hoặc chạy exploit ngoài staging/lab được ủy quyền; không lưu secrets/PII trong evidence.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Mở một issue trong SonarQube, xác định **project, branch/PR, revision, rule key, primary location, secondary locations, execution flow và issue status**.
2. Phân biệt **Bug, Vulnerability, Code Smell, Security Hotspot** trong Standard Experience với phân loại **Reliability, Security, Maintainability** ở MQR mode.
3. Hiểu **rule description** khác issue message và đọc các tab tương ứng `Where is the issue?`, `Why is this an issue?` và `How can I fix it?` (nếu có theo phiên bản).
4. Theo một đường **source→propagation→sink**, nhận ra input không đáng tin, wrapper, sanitizer/guard và vị trí root cause.
5. Phân biệt **primary location** với vị trí cần sửa; hiểu secondary locations có thể là **những điểm liên quan** chứ không phải lúc nào cũng là dataflow.
6. Diễn giải **severity/impact, technical debt hoặc effort estimates, CWE/OWASP tags, status, assignee** mà không suy mức khai thác chỉ từ một nhãn.
7. Xác minh finding theo **code, configuration, trust boundary, call graph, runtime evidence** và tránh kết luận vội false positive.
8. Viết patch sửa **SQL injection, resource leak, credential/config pitfalls, XSS/authorization weakness** theo nguyên tắc bảo mật phù hợp.
9. Phân biệt **issue lifecycle** `Open/Accepted/False positive/Fixed` với **Security Hotspot review** `To review/Acknowledged/Safe/Fixed`, theo phiên bản.
10. Dùng **SonarQube for IDE** ở connected mode khi phù hợp để tìm location trong code đúng revision; không coi IDE result thay server scan.
11. Kiểm **New Code vs Overall Code, Quality Profile vs Quality Gate, PR analysis vs branch analysis**, cũng như điều kiện làm alert “biến mất” không do sửa code.
12. Tạo bằng chứng **FIX_VERIFIED** gồm code change, kiểm thử, scan comparable và DAST bổ sung; tích hợp gate vào CI/CD mà không che lỗ hổng.

## 2. Bắt đầu từ *ngữ cảnh phân tích*, chưa phải dòng lỗi

Một screenshot màu đỏ trong dashboard không đủ để biết team nào, code nào hay release nào có vấn đề. Trước khi mở file, thu thập:

| Câu hỏi | Evidence cần | Vì sao quan trọng |
|---|---|---|
| Dự án nào? | Project key/repository mapping | Tránh sửa nhầm service cùng tên |
| Commit/build nào? | SCM revision/analysis timestamp | Server có thể phân tích code cũ |
| Branch hay PR? | Branch name/PR target/base | Issues new-code không bằng overall issues |
| Engine/ruleset nào? | Server/analyzer version, Quality Profile | Rule behavior/coverage thay đổi theo phiên bản |
| Scan đã hoàn thành? | Scanner result + server processing + analysis result | Upload/CE task chưa hoàn tất thì UI có thể stale |
| Ngôn ngữ/tệp? | File path, source roots, exclusions | File khác module có thể không được quét |
| Có quyền xem đầy đủ không? | Browse project, issue access, security permissions | Role giới hạn có thể không cho xem hotspot/source |
| Có dữ liệu runtime? | Staging/test fixture và endpoint mapping | SAST path không đồng nghĩa route đang reachable |

Ví dụ metadata giả:

```yaml
analysis:
  projectKey: lab-orders-api
  branch: feature/secure-search
  commit: abc1234
  analysisKind: pull-request
  analyzerMode: java-ruleset-reviewed
  qualityProfile: lab-java-security-v3
  serverVersion: recorded-by-ci
  serverProcessing: COMPLETED
  sourceScopeVerified: true
```

**Không coi metadata giả là báo cáo thực.** Trong pipeline thật, những giá trị này phải từ scanner/server SCM và policy store đáng tin, không điền tay cho dashboard đẹp.

### 2.1. Giao diện có thể hiển thị issue từ lần scan trước

Scanner CLI thường **gửi report lên server**, sau đó server xử lý và tính Quality Gate. Nếu mở UI quá sớm hoặc nhìn nhầm branch, người dùng có thể thấy issues của lần phân tích trước. Một lệnh scanner trả exit code 0 không chứng minh **server đã xử lý hoàn tất** hay gate đã PASS.

### 2.2. New Code chỉ là một lát cắt

Với PR, SonarQube có cơ chế xác định phần code thay đổi để hiển thị/gating issues trên **new code**. Điều này giúp ưu tiên code mới nhưng có thể bỏ qua hàng trăm issues cũ trên overall code, tùy Quality Gate. **New Code Clean ≠ toàn repository không còn vulnerabilities**.

## 3. Phân biệt loại issue trước khi quyết định sửa

Ở các cấu hình/phiên bản dùng **Standard Experience**, những nhãn quen thuộc là **Bug, Vulnerability, Code Smell, Security Hotspot**. Với **MQR mode**, issues có tác động tới các trục **Reliability, Security, Maintainability**, có thể đồng thời ảnh hưởng nhiều qualities. Phải kiểm instance mode trước khi so severity giữa dashboards.

| Loại/nhãn thường gặp | Ý nghĩa thực hành | Quy trình quyết định |
|---|---|---|
| **Bug / Reliability issue** | Khả năng code hoạt động sai, resource/logic issues | Xem điều kiện xảy ra và fix/test |
| **Vulnerability / Security issue** | Pattern/flow tiềm ẩn tác động an toàn bảo mật | Truy nguồn–sink, xác minh và khắc phục/triage |
| **Code Smell / Maintainability issue** | Khả năng bảo trì/đọc hiểu bị ảnh hưởng | Cân nhắc refactor có regression tests |
| **Security Hotspot** | Điểm mã nhạy cảm cần **review** theo threat model | Review context; kết luận Safe/Fixed/giữ theo workflow |
| **External issue import** nếu có | Finding từ tool bên ngoài nhập vào | Kiểm nguồn/tool và semantics, không đồng nhất với native analyzer |

### 3.1. Vulnerability và Security Hotspot **không giống nhau**

**Vulnerability** là cảnh báo về một vấn đề bảo mật được analyzer nhận diện; vẫn cần đánh giá tính đúng/khả năng khai thác trong code hiện có. **Security Hotspot** là điểm cần **người có trách nhiệm xem xét**; bản thân hotspot không khẳng định có lỗ hổng.

Ví dụ:

- SonarQube đánh dấu chỗ tạo cookie không khai báo `Secure`. Cần kiểm cookie có thật mang session data, TLS termination/ingress có bảo đảm HTTPS và cơ chế set cookie thực.
- Một đoạn mã dùng weak hashing cho **mật khẩu** có ý nghĩa bảo mật khác với checksum dữ liệu công khai; context quyết định cách khắc phục.
- Việc dùng regex không tối ưu có thể là maintainability/reliability, nhưng nếu xử lý input untrusted và gây ReDoS trên API, risk có thể nghiêm trọng hơn.

### 3.2. Không suy urgency chỉ từ loại issue

Một issue Security có thể không reachable ở environment hiện tại; một Reliability issue có thể gây outage ở luồng thanh toán. Đánh giá mức ưu tiên còn cần **exploit preconditions, asset criticality, exposure, data sensitivity, confidence, blast radius, business impact và fix cost**.

**Severity công cụ = một tín hiệu**, không tự là CVSS, không thay threat model hay risk acceptance có thẩm quyền.

### 3.3. MQR severity và Standard severity

Tùy mode/version, severity UI có thể hiển thị theo **software quality impacts** hoặc dạng severity quen thuộc của issue/rule. Khi tổng hợp nhiều dự án, lưu mode + severity source; không lấy một giá trị numeric hay chữ `Major/High` từ hai hệ phân loại khác nhau rồi mặc định tương đương.

## 4. Mở issue và định vị: trình tự đọc cơ bản

Quy trình điển hình trong **SonarQube Server**:

1. Vào đúng **project** và **branch/PR**.
2. Mở danh sách **Issues** và chọn issue cần xem.
3. Xác định **rule key**, loại/quality impact, severity và status.
4. Mở chi tiết, tìm tab/phần **Where is the issue?** để xem message + **primary location**.
5. Nếu có **secondary locations**, mở từng vị trí liên quan và đọc message riêng.
6. Nếu có **execution flow**, theo các bước từ **source** tới **sink**, đừng nhảy ngay tới line cuối.
7. Xem **Why is this an issue?** và rule description để hiểu risk/vi phạm.
8. Xem **How can I fix it?** hoặc fix guidance theo phiên bản/rule; các ví dụ compliant/noncompliant là minh họa, không phải patch sẵn cho mọi app.
9. Đối chiếu code ở **commit thực tế** và branch phù hợp trước khi sửa.
10. Ghi lại evidence tối thiểu và đặt owner/trạng thái triage phù hợp.

Những tab/nhãn cụ thể có thể khác trong SonarQube Cloud, Server các versions hoặc IDE. Nếu không thấy flow, không tự suy “không có source”; rule có thể không cung cấp flow, quyền UI có thể giới hạn hoặc analyzer không mô hình đường đầy đủ.

### 4.1. Anatomy của một issue card

```text
Project/PR: lab-orders-api / PR-427
Rule key:   java:illustrative-sql-taint-rule
Impact:     Security / High (example; not real issue)
Status:     Open
Assignee:   order-service-owner
Primary:    src/main/java/lab/OrderService.java:87
Message:    User input may influence SQL command construction.
Secondary:
  - OrderController.java:42 : HTTP request parameter source
  - OrderService.java:76    : value propagated to query builder
Flow:
  source HTTP → service argument → concatenation → JDBC SQL sink
```

Các field này **được dựng để học cách đọc**, không phải SonarQube API JSON/screenshot nguyên bản; rule key/line chỉ minh họa.

## 5. Primary location: vị trí báo lỗi có phải nơi cần sửa?

**Primary location** thường là nơi message chính được gắn vào code — ví dụ expression thực thi sink, chỗ tạo đối tượng, statement có vi phạm rule. Nó **không bắt buộc là dòng phát sinh data untrusted hoặc nguyên nhân gốc**.

### 5.1. Ví dụ SQL injection Java/Spring

```java
// Đoạn code cố tình không an toàn — chỉ dùng lab.
@RestController
class OrderController {
    private final OrderService service;

    @GetMapping("/orders/search")
    List<Order> search(@RequestParam String customer) {
        return service.search(customer);  // HTTP source
    }
}

@Service
class OrderService {
    private final JdbcTemplate jdbc;

    List<Order> search(String customer) {
        String sql = "SELECT id FROM orders WHERE customer = '"
                   + customer + "'";     // Unsafe composition
        return jdbc.query(sql, orderMapper); // SQL sink
    }
}
```

Một analyzer có thể gắn **primary** tại `jdbc.query(...)`, nơi giá trị được đưa vào DB; nhưng sửa đúng phải **ngăn user input thành cú pháp SQL**. Chuyển vị trí query hoặc thêm comment không thay đổi root cause.

### 5.2. Primary ≠ root cause ≠ fix location

| Thành phần | Vai trò trong ví dụ | Có thể cần làm gì |
|---|---|---|
| HTTP controller `@RequestParam` | Source | Xác định trust boundary và validation |
| `OrderService` string concatenation | Propagation/root cause | Bỏ ghép input vào SQL |
| `jdbc.query(sql, ...)` | Sink/primary location khả dĩ | Chuyển sang parameterized API |
| Repository helper | Alternative fix location | Thiết kế API chỉ nhận bound values |
| Regression test | Evidence của bản sửa | Dùng test giữ nguyên chức năng và SQL safety |

Fix **tại API design layer** có thể tốt hơn vá hàng chục callsite, miễn là không đổi nhầm ngữ nghĩa hoặc chỉ giấu warning.

### 5.3. Xác minh một vị trí có còn áp vào HEAD không

SonarQube phân tích commit `A`; developer đang mở commit `B` đã đổi dòng, nên line 87 có thể không còn cùng logic. Trước khi nhận diện code bằng line number:

- So commit SHA và branch.
- Dùng đường path/file context, method signature và surrounding code.
- Xem issue details/SCM attribution và source/sink snippets nếu quyền cho phép.
- Dùng **Open in IDE**/**connected mode** khi phù hợp, nhưng vẫn verify branch matching.
- Nếu code đã đổi, re-scan đúng commit trước khi gọi issue fixed hoặc stale.

**Đừng sửa một line số học mà không xác định logical function.**

## 6. Secondary locations: vị trí phụ không luôn là flow

Một rule có thể báo thêm **secondary locations** vì nguyên nhân nằm ở nhiều điểm: declaration và use, call/open/close của resource, duplicate literal, source/sink steps, hoặc các statement cùng góp phần vi phạm.

### 6.1. Ví dụ resource lifecycle

```java
void readReport(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path); // Location A
    if (shouldReturnEarly()) {                      // Location B
        return;
    }
    consume(stream);                                 // Location C
    stream.close();                                  // Location D
}
```

Một issue về resource leak có thể chỉ vào **mở stream** hoặc **đường return sớm**, với vị trí phụ giải thích open/escape/close. Đây không phải source→sink taint của injection. Primary/secondary nhằm giải thích **quy tắc bị vi phạm**.

### 6.2. Cách điều hướng secondary locations

Đối với từng vị trí:

1. Đọc annotation/message của location đó, đừng chỉ nhìn số dòng.
2. Ghi vai trò: declaration, condition, path step, use, sink, fix candidate.
3. Kiểm liên hệ control flow: branch nào thực sự xảy ra?
4. Nếu code khác file, mở đúng module/callsite.
5. Kiểm path có ngoại lệ/return sớm hoặc cleanup trong `finally` không.
6. Giữ bằng chứng ở mức tối thiểu, không copy toàn bộ source vào ticket công khai.

**Secondary locations** có thể liệt kê nhiều điểm **không theo thứ tự dataflow**. Khi Sonar hiển thị **execution flow**, thứ tự các bước mới cần được đọc như một đường đi.

### 6.3. Một issue có thể có nhiều flow

Một lỗ hổng hoặc resource bug có thể có nhiều đường hợp lệ dẫn tới cùng primary location. Đừng sửa một path rồi kết luận toàn bộ issue được giải quyết nếu path khác vẫn tới sink hoặc vẫn thiếu cleanup. Kiểm toàn bộ flows được hiển thị và các đường thực tế có thể chưa được mô hình.

## 7. Execution flow: đọc từ *source* tới *sink*

Đối với issue có **dataflow/taint analysis**, SonarQube có thể thể hiện các bước từ nơi dữ liệu đến (**source**) qua xử lý trung gian tới nơi nhạy cảm (**sink**). Đó là bằng chứng static **candidate**, không phải request exploit đã thành công.

```mermaid
flowchart TD
    A["Source\nHTTP parameter customer"] --> B["OrderController.search(customer)"]
    B --> C["OrderService.search(customer)"]
    C --> D["SQL concatenation\nunsafe composition"]
    D --> E["Sink\nJdbcTemplate.query(sql, ...)"]
    E --> F["Candidate SQL injection"]
    S["Parameterized statement + bind values"] -.->|"Remediation"| E
```

### 7.1. Bốn câu hỏi bắt buộc với mỗi dataflow

1. **Source**: Dữ liệu có thể được kiểm soát bởi người dùng/tác nhân không tin cậy không? `@RequestParam`, JSON body, file upload, queue message, database stored content?
2. **Propagation**: Dữ liệu đã được biến đổi như thế nào? String concat, serialization, wrapper, alias, method call, async?
3. **Sanitizer/barrier**: Có guard thực sự ngăn đúng loại lỗi không? `trim()` không phải SQL sanitizer; HTML escape không biến string an toàn cho SQL.
4. **Sink**: API có dùng input thành cú pháp/đường dẫn/HTML/command nhạy cảm không? Có parameter binding hoặc escape đúng context không?

### 7.2. Flow không chứng minh cả exploitability lẫn tính khả thi

Static analyzer có thể không biết:

- Điều kiện branch/feature flag của deployment.
- Proxy/gateway/security filter khác module.
- Quyền caller/tenant trong runtime.
- Data đã được chuẩn hóa/sanitize bởi thư viện model chưa đủ.
- API wrapper có internal validation hoặc parameter binding thật không.
- Code có reachable trong version production không.
- Những đường liên service qua queue/HTTP có được mô hình không.

**Không dismiss finding chỉ vì không tái hiện ngay**; cần kiểm assumptions và coverage. Đồng thời đừng gắn “đã bị khai thác” chỉ từ path static.

### 7.3. Example path annotation template

```yaml
issueInvestigation:
  issueAlias: SQLI-ORDER-001
  analyzedCommit: abc1234
  primary:
    role: sink
    file: OrderService.java
    line: 87
  source:
    entrypoint: "GET /orders/search"
    input: "customer"
    trust: UNTRUSTED
  flow:
    - "Controller.search(customer)"
    - "Service.search(customer)"
    - "SQL string concatenation"
    - "JdbcTemplate.query(raw SQL)"
  sanitizerObserved: false
  frameworkGuardUncertainty: REVIEW_PENDING
  verdict: CANDIDATE_REQUIRES_VALIDATION
```

Đây là **schema do bài học tự thiết kế**, không phải SonarQube Web API output và không phải finding thực.

## 8. Rule key, message và hướng dẫn: đọc theo ba tầng

Một SonarQube rule có **định danh**, phần mô tả “vì sao”, ví dụ không tuân thủ/tuân thủ và cách sửa. Một issue là **lần áp dụng rule vào code cụ thể**.

| Tầng | Câu hỏi | Cần lưu ý |
|---|---|---|
| **Rule ID/key** | Quy tắc nào kích hoạt? | Không suy từ severity; phải mở mô tả |
| **Issue message/location** | Dòng nào và vì sao bị gắn cờ trong code này? | Message có thể chỉ vào một expression |
| **Rule rationale** | Cơ chế lỗi/ảnh hưởng thường gặp là gì? | Có thể mô tả trường hợp chung |
| **Fix guidance** | Cách sửa nào phù hợp từng ngữ cảnh? | Phải điều chỉnh theo framework và behavior |
| **Evidence thực** | Trong project, source/sink/guard có đúng không? | Cần code review và tests |
| **Runtime impact** | Endpoint/tenant/role có tạo nguy cơ không? | DAST/API test khi cần |

### 8.1. “Why is this an issue?” không thay root-cause review

Ví dụ rule về **weak hash function** có thể giải thích lý do MD5 không phù hợp cho lưu password; nhưng nếu code chỉ tạo nonsecurity checksum cho file công khai, thông điệp security cần được đọc trong bối cảnh thực. Đừng tự sửa mọi MD5 thành một API khác mà không xét protocol/compatibility; với mật khẩu cần password-hashing chuyên dụng (Argon2id/bcrypt/PBKDF2 theo policy), salt và migration.

### 8.2. “How can I fix it?” là hướng dẫn, không phải patch an toàn tuyệt đối

Một code sample fix có thể:

- Thiếu business validation để ngắn gọn.
- Không bao phủ exception/timeout handling.
- Không biết proprietary wrapper của dự án.
- Không giải quyết rollout/legacy-data migration.
- Chỉ đáp ứng một rule, không bảo đảm toàn threat model.

Dùng hướng dẫn để xác định **nguyên tắc**, sau đó viết regression tests, kiểm side effects và đánh giá code review.

### 8.3. AI CodeFix/AI-suggested fixes cần người review

Một số phiên bản/edition có tính năng đề xuất sửa bằng AI (có thể là tab `AI CodeFix`). Không mặc định mọi dự án có tính năng đó, hoặc patch được đề xuất đã bảo mật và compile. Với mã nguồn hạn chế chia sẻ, kiểm chính sách xử lý/đưa mã nguồn tới các dịch vụ liên quan trước khi bật. Reviewer phải kiểm semantics, tests, license/consent và security invariants.

## 9. Theo risk categories, không lấy một “cách sửa” cho mọi loại

| Nhóm cảnh báo | Primary location có thể ở | Root cause thường gặp | Hướng sửa đúng |
|---|---|---|---|
| SQL injection | SQL execution call | Ghép untrusted input vào query syntax | Bind parameters, allowlist identifiers |
| Command injection | Process execution | Ghép string vào shell command | Argument array, tránh shell, strict allowlist |
| Path traversal | File read/write | Client path vượt root hoặc symlink | Canonical root checks, OS permissions, safe handles |
| XSS | DOM/HTML rendering sink | Untrusted data thành active markup | Contextual output encoding/safe sinks |
| SSRF | HTTP client call | Untrusted URL fetch nội bộ | Destination allowlist, redirect/DNS/egress protections |
| Resource leak | New stream/connection/return | Không đóng trên mọi control path | Try-with-resources, finally đúng semantics |
| Null dereference | Dereference expression | Thiếu invariant/null check | Null-safe design và tests |
| Hardcoded secret | String literal/config | Credential nằm trong source | Revoke/rotate, secret manager, prevent recurrence |
| Weak crypto | Cipher/hash API | Algorithm/key/IV không phù hợp mục đích | Protocol/primitive an toàn theo context |
| Security Hotspot cookie | Cookie creation/header | Secure/SameSite/HttpOnly/transport context | Review cookie sensitivity + HTTPS policy |
| Authorization/BOLA | Unscoped object lookup | Role/owner/tenant checks thiếu | Trusted subject + object policy, A/B tests |
| Maintainability smell | Duplicated/complex code | Code structure gây khó sửa | Refactor có tests, không đổi security behavior |

**Đây là các điểm khởi đầu để điều tra**, không phải SonarQube luôn có rule/edition hỗ trợ mọi nhóm trên mỗi ngôn ngữ. DAST chỉ quan sát flow reachable; SAST có thể chỉ ra codepath chưa được scanner chạm tới.

## 10. Thực hành 1: sửa SQL injection ở đúng nguyên nhân

### 10.1. Mã trước sửa

```java
@Service
class OrderService {
    private final JdbcTemplate jdbc;

    List<Long> findIds(String customer) {
        String sql =
            "SELECT id FROM orders WHERE customer_name = '" +
            customer + "'";
        return jdbc.query(sql, (rs, rowNum) -> rs.getLong("id"));
    }
}
```

Lưu ý đây là **lab fixture cố tình không an toàn**. Không đưa method này vào service thật hoặc chạy trên dữ liệu khách hàng.

### 10.2. Bản sửa với bind parameters

```java
@Service
class OrderService {
    private final JdbcTemplate jdbc;

    List<Long> findIds(String customer) {
        return jdbc.query(
            "SELECT id FROM orders WHERE customer_name = ?",
            (rs, rowNum) -> rs.getLong("id"),
            customer
        );
    }
}
```

Ở đây query string cố định chứa placeholder `?`; `customer` được truyền làm **giá trị bind**, không ghép vào SQL syntax. Cần xác minh overload của `JdbcTemplate.query` thực sự hỗ trợ binding như minh họa với Spring version được sử dụng.

### 10.3. Vì sao regex/escaping bằng tay không phải lựa chọn ưu tiên?

- SQL có nhiều dialect và encoding, manual quote escaping dễ thiếu trường hợp.
- Chuyển `'` thành `''` trong một layer chưa chứng minh không thể SQL injection ở layer khác.
- Chỉ chặn một “payload nguy hiểm” không ngăn mọi injection classes.
- `trim()`, `replaceAll()`, HTML encoding không đảm bảo SQL safety.
- Parameter binding đúng cho **giá trị**; với **identifier/order-by** được chọn động, cần allowlist tên cột/hướng sắp xếp.

### 10.4. Test để xác minh

- **Positive behavior:** query với customer chứa dấu nháy vô hại vẫn được xử lý như literal value (không gây syntax error bất ngờ).
- **Result correctness:** records trả về theo đúng customer, không thay semantics search.
- **SQL execution:** integration test với DB xác minh driver nhận bind values thay string concatenation.
- **Security regression:** static rule vẫn nhận unsafe fixture, còn code đã sửa không có flow vào raw SQL sink.
- **Scanner comparable:** dùng cùng source scope/ruleset và đúng commit, tránh suppress.
- **DAST nếu cần:** staging synthetic data và test account có phép, không dùng destructive payloads.

### 10.5. Đừng “fix” bằng cách đổi tên method

Nếu SonarQube gắn rule vào `jdbc.query`, việc chuyển call sang `queryHelper(sql)` có thể làm finding biến mất nếu analyzer không theo helper; nhưng root cause vẫn tồn tại. **Finding disappearance ≠ vulnerability fixed**.

## 11. Thực hành 2: đọc secondary locations của resource leak

Một rule về resource không được đóng có thể đánh dấu vị trí **mở tài nguyên** rồi chỉ các **đường return/exception** là secondary locations. Mục tiêu không phải thêm `close()` đúng một dòng để hết cảnh báo, mà là bảo đảm lifecycle trên mọi control path.

### 11.1. Mã trước sửa

```java
void process(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path);

    if (shouldSkip()) {
        return; // Resource may stay open.
    }

    parse(stream);
    stream.close(); // Not reached when parse throws.
}
```

Ở đây `newInputStream` là resource acquisition; `return` bỏ qua cleanup; `parse` có thể ném exception; `close` không bảo vệ mọi path. Một Sonar rule có thể gắn primary/secondary tại những dòng khác nhau tùy engine và rule.

### 11.2. Bản sửa dùng try-with-resources

```java
void process(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        if (shouldSkip()) {
            return;
        }
        parse(stream);
    }
}
```

Try-with-resources bảo đảm `close` khi thoát scope theo semantics Java, kể cả khi method return/throw. Cần xem **ownership**: nếu stream đã giao cho consumer tiếp tục sử dụng thì không được đóng quá sớm.

### 11.3. Kiểm hồi quy

- Đường success dùng được data.
- Đường `shouldSkip` đóng tài nguyên.
- Khi `parse` ném exception, stream vẫn đóng.
- Không có double-close/early close gây lỗi cho client.
- Scan dùng cùng Java module/ruleset/source revision, không ignore file để “fix”.
- Review tất cả secondary paths, không chỉ một path được hiển thị.

**Primary location không tự là nơi cần sửa:** root cause là quản lý vòng đời resource thiếu đầy đủ.

## 12. Thực hành 3: Security Hotspot về cookie

Một hotspot về thiếu thuộc tính `Secure` cần xem **cookie chứa gì và browser/runtime thực sự gửi nó theo điều kiện nào**, không tự xem mọi cookie thiếu flag đều là confirmed exploitation.

### 12.1. Mã giả

```java
Cookie cookie = new Cookie("qa_session", sessionId);
cookie.setHttpOnly(true);
cookie.setPath("/");
response.addCookie(cookie);
```

Cookie có `HttpOnly` nhưng thiếu explicit `Secure`. Đội cần kiểm:

1. Nó có phải session credential nhạy cảm không?
2. Site có luôn dùng HTTPS không, và TLS termination ở đâu?
3. App/ingress/framework có gắn `Secure` trong response cuối không?
4. Browser có đường HTTP nào có thể gửi cookie không?
5. `SameSite`/Domain/Path/expiration có đáp ứng auth/CSRF policy không?
6. Có password reset/session fixation/logout behavior liên quan không?

### 12.2. Bản sửa nếu cookie cần Secure

```java
Cookie cookie = new Cookie("qa_session", sessionId);
cookie.setHttpOnly(true);
cookie.setSecure(true);
cookie.setPath("/");
response.addCookie(cookie);
```

Có thể nên cấu hình cookie tập trung qua Spring Boot/Spring Security thay vì từng controller, nhưng cách làm phải phù hợp deployment. `Secure` không thay thế HTTPS/HSTS/CSRF/session rotation; `SameSite=None` thường cần `Secure` theo browser hiện đại.

### 12.3. DAST xác minh header thực

```http
HTTP/1.1 200 OK
Set-Cookie: qa_session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Đây là response **minh họa**, không phải ZAP result thật. Khi chạy staging có phép, kiểm HTTP response cuối qua ingress/CDN/proxy và không lưu giá trị cookie. Nếu code chưa set `Secure` nhưng edge proxy đảm bảo giá trị an toàn, phải có **evidence runtime/config** trước khi review hotspot `Safe`. Không chọn `Safe` chỉ vì comment ghi “always HTTPS”.

## 13. Thực hành 4: path traversal và root boundary

```java
@GetMapping("/reports/{name}")
ResponseEntity<Resource> download(@PathVariable String name) {
    Path candidate = uploadRoot.resolve(name);
    return serveFile(candidate);
}
```

Một finding có thể chỉ `resolve` hoặc `serveFile`, nhưng root cause là client-controlled path có thể vượt vùng cho phép hoặc truy cập object của tenant khác.

### 13.1. Hướng sửa lexical boundary

```java
Path root = uploadRoot.toRealPath();
Path candidate = root.resolve(name).normalize();

if (!candidate.startsWith(root)) {
    throw new AccessDeniedException("Outside allowed root");
}

// Must also handle symlinks, TOCTOU and permissions in file-opening flow.
```

`normalize` + `startsWith` là bước bảo vệ **lexical path**, chưa đủ chống symlink, race condition, malicious zip extraction hoặc OS permission bypass. Cần canonical filesystem strategy/safe handles và test bên trong sandbox.

### 13.2. Path được phép không đồng nghĩa object được phép

Một tên file private của tenant B có thể nằm bên trong root hợp lệ. Khi A download được nó, vấn đề là **object-level authorization/BOLA**, không nhất thiết path traversal. Kết hợp source review và API A/B tests để xác minh tenant/owner policy.

## 14. Thực hành 5: Spring authorization và giới hạn finding

Ví dụ nhận diện candidate qua custom/external rule:

```java
@PreAuthorize("hasRole('VIEWER')")
@GetMapping("/documents/{id}")
DocumentView get(@PathVariable String id) {
    return service.findById(id);
}
```

**Không khẳng định SonarQube mặc định có rule phát hiện BOLA cho code trên.** Đây là ví dụ học cách đọc và giới hạn của SAST. `hasRole("VIEWER")` kiểm một phần **function-level authorization**, không chứng minh VIEWER An có quyền đọc private document của VIEWER Bình.

### 14.1. Những câu hỏi khi mở issue

- `id` có thực sự từ client không?
- `findById` có lọc `tenantId`/`ownerId` hoặc kiểm share grants không?
- Có policy khác trong service/filter/aspect/DB Row-Level Security không?
- Principal/tenant claims lấy từ trusted authentication hay header client tự khai?
- Với endpoint public/shared, expected policy khác private không?
- Rule có hiểu context này hay chỉ match name `findById`?

### 14.2. Ma trận API test

| User | Object | Expected |
|---|---|---|
| An VIEWER, tenant Alpha | Private doc An | ALLOW |
| Bình VIEWER, tenant Alpha | Private doc Bình | ALLOW |
| An VIEWER, tenant Alpha | Private doc Bình | DENY |
| An VIEWER, tenant Alpha | Shared doc Bình có READ grant | ALLOW READ |
| An VIEWER, tenant Alpha | Private doc tenant Beta | DENY |
| Anonymous | Private doc An | DENY |

**Positive controls** A→A và B→B phải pass. Nếu toàn bộ requests trả `401`, đó là `AUTH_NOT_VERIFIED`. Nếu B→B `404`, object B có thể thiếu; không suy A→B deny chứng minh policy.

### 14.3. Hướng sửa tại query boundary

```java
// Owner-only illustration; shared/tenant admin requires separate policy.
Optional<Document> findByIdAndTenantIdAndOwnerId(
    String id, String tenantId, String ownerId);
```

`tenantId` và `ownerId` phải từ principal đáng tin server-side, không từ body/query/header tự khai. Khi policy cho phép shared hoặc admin, mở rộng logic có kiểm soát, không fix bằng cách từ chối nhầm yêu cầu hợp lệ.

### 14.4. Khi nào là false positive?

Một heuristic “không thấy owner check tại controller” có thể báo sai nếu service hoặc RLS chặn đúng mọi paths. Nhưng phải chứng minh bằng source/config và runtime A/B negative/positive controls trước khi dismiss; nói “Spring Security lo hết” là chưa đủ.

## 15. Quy trình triage từ cảnh báo tới quyết định

```mermaid
flowchart TD
    A["SonarQube issue"] --> B["Verify project, branch, commit, scan"]
    B --> C["Read rule + primary/secondary/flow"]
    C --> D["Inspect source/sink/guard and API semantics"]
    D --> E{"Rule claim correct?"}
    E -->|"No, proven"| F["False-positive review\nreason/evidence"]
    E -->|"Yes"| G{"Fix now?"}
    G -->|"Yes"| H["Fix root cause + regression tests"]
    G -->|"Deferred with authority"| I["Accepted risk\nowner/expiry/control"]
    G -->|"Unclear"| J["More evidence\nINCONCLUSIVE"]
    H --> K["Comparable rescan + DAST if relevant"]
    K --> L{"Verified?"}
    L -->|"Yes"| M["FIX_VERIFIED"]
    L -->|"No"| J
```

### 15.1. Bốn nhãn không thể thay cho nhau

| Nhãn quyết định | Ý nghĩa | Không có nghĩa |
|---|---|---|
| **Valid issue** | Rule claim đúng và risk path có cơ sở | Đã exploit trong production |
| **False positive** | Analyzer nhận sai ngữ cảnh/risk claim | Toàn bộ rule family vô ích |
| **Accepted risk** | Rủi ro thật được hoãn theo thẩm quyền | Lỗ hổng đã sửa |
| **Fix verified** | Code và test cho thấy root cause đã khắc phục | Toàn hệ thống không còn lỗ hổng |
| **Inconclusive** | Evidence chưa đủ hoặc scan thiếu | False positive / fixed |

Không tự bấm `False positive` chỉ vì chưa có thời gian xử lý.

### 15.2. Phiếu điều tra giả lập

```yaml
triage:
  issueAlias: ORDER-SQL-001
  tool: SonarQube
  project: lab-orders-api
  analyzedCommit: abc1234
  branch: feature/secure-search
  ruleKey: java:illustrative-sqli
  primaryLocation: "OrderService.java:87"
  flow:
    source: "OrderController.search(customer)"
    propagation: "SQL concatenation"
    sink: "JdbcTemplate.query(raw text)"
  hypothesis: SQL_INJECTION
  confidence: NEEDS_VERIFICATION
  owner: orders-team
  reviewer: appsec-reviewer
  proposedFix: "Prepared/bound SQL query + regression tests"
```

**Schema do bài viết đặt ra**, không phải JSON gốc từ SonarQube. Hạn chế đưa raw private source/snippets/PII/token vào ticket công khai.

## 16. Issue lifecycle: Open, Accepted, False positive và Fixed

Theo SonarQube Server hiện đại, các **issue thông thường** có thể đi qua các trạng thái sau (tên và quyền thao tác phụ thuộc phiên bản/instance):

| Trạng thái | Ý nghĩa trong UI | Đánh giá bảo mật đúng |
|---|---|---|
| **Open** | Analyzer phát hiện issue đang cần xử lý | Cần triage theo rule/context |
| **Accepted** | Người được ủy quyền chọn trì hoãn/không sửa | Risk có thể vẫn tồn tại |
| **False positive** | Người được ủy quyền xác định analyzer nhận sai | Cần evidence và reviewer |
| **Fixed** | Server tự đánh giá issue không còn được detect sau analysis mới | Cần đối chiếu coverage và bản sửa |

Một số phiên bản cũ từng có trạng thái hoặc resolution khác như `Confirmed`; không dùng tài liệu UI cũ áp cho mọi version. Các thay đổi thủ công thường cần quyền quản lý issues tương ứng.

### 16.1. Accepted không phải cách “sửa” issue

Một số metrics/gate ratings có thể không tính issues đã `Accepted`; **đó là lựa chọn quản trị**, không phải loại bỏ vulnerability. Cần:

- Người sở hữu rủi ro và người có quyền approve.
- Bằng chứng exploit conditions, impact, phạm vi và thời gian.
- Lý do trì hoãn, biện pháp bù đắp.
- Hạn chót/rule đánh giá lại.
- Ticket gắn với root cause; bảo vệ audit trail.
- Trạng thái riêng `RISK_ACCEPTED` trong risk register.

Nếu hạn chót hết, phải reopen/reevaluate; đừng để accepted vô thời hạn.

### 16.2. False positive phải phản bác được claim của rule

Một rule phát hiện SQLi vì path source→sink thiếu binding. Nếu callsite dùng query **đã được parameterized thực**, analyzer có thể bị model false positive. Phải kiểm API implementation và test, không chỉ nhìn tên method có chữ `safe`. Nếu rule chỉ là maintainability policy (ví dụ cấm raw call), một match literal vẫn có thể đúng dù không là exploitable SQLi.

### 16.3. Fixed là dấu hiệu, không phải bằng chứng đầy đủ

SonarQube có logic nhận diện issue mới/cũ và tự đánh `Fixed` sau analysis nếu issue không còn xuất hiện. Tuy nhiên finding có thể biến mất do:

- File bị exclude/không được scanner phân tích.
- Rule/Quality Profile bị thay hoặc deactivate.
- Parser/analyzer thay đổi.
- Source code thuộc module không còn build/extract.
- Scan chạy nhầm branch/PR.
- Taint model không theo được helper mới.
- External report không được upload.
- Code chỉ được rename/move làm thay mapping.

Do đó phải có **FIX_VERIFIED** riêng: code change đúng root cause, regression tests pass, comparable scan và runtime tests khi cần.

### 16.4. Khi bulk triage

Nếu có 50 findings cùng rule, đừng bulk `False positive` hết trước khi phân cụm theo **method/route/source–sink**. Có thể 40 instance an toàn do parameter binding, nhưng 10 instance khác dùng raw SQL. Gắn finding identity theo root cause để không che nhiều paths.

## 17. Security Hotspot có vòng đời riêng

**Security Hotspot** đòi con người review code nhạy cảm để xác định cần sửa hay đã có biện pháp bảo vệ. Trên một số phiên bản SonarQube Server, vòng đời gồm **To review**, **Acknowledged**, **Fixed**, **Safe**.

### 17.1. Quy trình review hotspot

1. Mở hotspot ở đúng project/branch và commit.
2. Xem `What’s the risk?` và phân loại tác động.
3. Xem `Assess the risk`/`Ask Yourself Whether` theo UI hiện tại.
4. Kiểm môi trường và data sensitivity: cookie, crypto, authentication, remote calls...
5. Xem `How can I fix it?` hoặc secure coding practices.
6. Nếu kiểm thấy safe, ghi evidence và review status `Safe`.
7. Nếu cần sửa, tạo patch, kiểm behavior và review `Fixed`.
8. Nếu cần hành động nhưng chưa xong, dùng `Acknowledged`/`To review` theo workflow.
9. Ghi owner/reviewer/time và link tests; không để hotspot `To review` tồn đọng.
10. Nếu issue liên quan runtime header/session, xác minh qua staging/DAST.

### 17.2. Safe hotspot khác false positive vulnerability

Một hotspot có thể **đúng khi đánh dấu code cần kiểm**, nhưng risk context sau review là safe, không phải analyzer nhầm. Với vulnerability, `False positive` nghĩa conclusion của rule về instance này sai. Tách hai nhóm trong báo cáo, bởi các metrics và permission workflows khác nhau.

### 17.3. Review priority không phải điểm CVSS

Hotspots được xếp review priority theo loại risk/category giúp team ưu tiên **kiểm tra**, không phải khẳng định exploitable. Một hotspot High priority vẫn có thể Safe khi controls đã có và được chứng minh; ngược lại một hotspot Low priority có thể thành vấn đề lớn trong context cụ thể.

## 18. Phân tích cảnh báo sai và thiếu coverage

### 18.1. Bốn nguyên nhân false positive thường gặp

- **Sai source/trust:** Input được tool coi untrusted nhưng thực tế là enum/constant được cấp server-side.
- **Sai sink semantics:** Wrapper mang tên raw nhưng nội bộ parameterize, hoặc analyzer không phân biệt two overloads.
- **Thiếu sanitizer/guard model:** Guard đúng policy tồn tại ở layer khác.
- **Infeasible control flow:** Path chỉ nằm trong branch không thể reach với build/config đã xác minh.

Những khả năng này cần **chứng minh**, không chỉ đoán để dismiss.

### 18.2. Những câu chưa đủ để đánh false positive

| Lập luận | Vấn đề |
|---|---|
| “Chỉ API nội bộ” | Internal callers có thể không đáng tin |
| “Có authentication rồi” | Authentication không kiểm owner/tenant |
| “Có `@Valid`/regex validation” | Validation không thay SQL bind, SSRF allowlist hay authorization |
| “Không tìm thấy exploit” | Có thể test sai input/role/route |
| “ID dùng UUID” | Không thay object-level authorization |
| “ZAP 0 alerts” | DAST có thể chưa login/chạm endpoint |
| “CI xanh” | Gate có thể chỉ nhìn new code hoặc ruleset đã giảm |
| “Severity thấp” | Business impact riêng có thể cao |
| “IDE không báo” | Local rule scope khác server |
| “Đã Accepted” | Risk chưa bị loại bỏ |

### 18.3. False negative của scanner khác false positive của issue

Một issue cụ thể có thể false positive, trong khi **bộ phân tích vẫn bỏ sót** nhiều root causes khác. Nguyên nhân thiếu coverage:

- Java/Spring multi-module build thiếu source.
- Quality Profile không bật rule liên quan.
- Scanner exclude pattern quá rộng.
- AST parser/extractor không hiểu phiên bản syntax.
- Taint tracking không qua framework wrapper, async, reflection.
- Tool/edition không hỗ trợ một rule family.
- Source chỉ ở runtime config/secret manager.
- DAST thiếu protected sessions hoặc fixture.

Khi không thấy finding, đánh `NOT_OBSERVED_WITH_SCOPE`, không `SECURE`.

## 19. Triage theo risk chứ không chỉ severity

| Chiều đánh giá | Câu hỏi thực tế |
|---|---|
| Exposure | Public, private network, build-time hay test-only? |
| Auth required | Anonymous, VIEWER, ADMIN? |
| Data sensitivity | PII, tài chính, credentials, private tenant objects? |
| Source trust | User-controlled, header, queue, database stored value? |
| Reachability | Method có được route/feature flag kích hoạt? |
| Blast radius | Một account, nhiều tenants, toàn cluster? |
| Preconditions | Cần điều kiện đặc biệt hay input bình thường? |
| Existing controls | RLS, egress, allowlist, sanitizer, WAF, audit? |
| Confidence | Source→sink trace và runtime fixture đã chứng minh? |
| Fix cost | Local patch, API design, migration hay protocol change? |
| SLA | Critical business service, deadline, policy exceptions? |

Một SonarQube finding có severity thấp nhưng nằm trên workflow upload dữ liệu khách hàng có thể cần ưu tiên cao hơn smell trong test code. Ngược lại, một code smell nghiêm trọng về maintainability không tự là security-critical.

### 19.1. Một issue có nhiều tool observations

Semgrep chỉ vào SQL string concat, CodeQL cho trace HTTP→SQL, SonarQube đặt primary ở JDBC sink. Có thể là **một logical issue** với ba observations. Dedup theo root cause/risk path, giữ tool/rule/version evidence, không đơn giản cộng thành ba lỗ hổng.

### 19.2. Một sink có thể có nhiều đường rủi ro

Nếu hai endpoints khác nhau đều tới raw SQL sink nhưng guard và data transformation khác nhau, phải kiểm **cả hai paths**. Không dedup xóa mất evidence của một entrypoint còn dễ bị tấn công.

## 20. SonarQube for IDE: kết nối để đọc đúng code

SonarQube for IDE hỗ trợ hiển thị vấn đề trong editor và một số workflows **Connected Mode** để đồng bộ thông tin rule/project với SonarQube Server hoặc Cloud theo phiên bản/plugin.

### 20.1. Workflow đề xuất

1. Mở đúng repository và branch/commit.
2. Cấu hình project binding tới đúng instance.
3. Đồng bộ rule configuration nếu tính năng hỗ trợ.
4. Dùng `Open in IDE` từ issue detail khi khả dụng.
5. Đọc callsite và xung quanh, mở secondary locations nếu tool hiển thị.
6. Sửa root cause, chạy unit/integration tests.
7. Commit patch, để server scan/Quality Gate phân tích đúng revision.
8. Kiểm xác minh hậu sửa, không dựa chỉ IDE diagnostics.

### 20.2. Local IDE result không thay server scan

- IDE có thể đang ở HEAD còn server ở commit trước.
- Một số analyzer server-only/taint flows không hiện đầy đủ trong IDE.
- Branch matching có thể dùng heuristic.
- Local settings có thể khác Quality Profile trên server nếu không connected hoặc chưa sync.
- IDE không cho thấy toàn bộ CI build/extract context.
- Một finding không hiện ở IDE không chứng minh server issue false positive.

## 21. Quality Profile và Quality Gate: hai công cụ khác nhau

**Quality Profile** quyết định **những rule nào đang áp dụng cho một ngôn ngữ/dự án**. **Quality Gate** là **tập điều kiện chấp nhận kết quả** của analysis (ví dụ new-code quality/security/coverage theo chính sách).

| Khái niệm | Vai trò | Nếu thay đổi |
|---|---|---|
| Quality Profile | Bật/tắt/định mức rule theo ngôn ngữ | Findings có thể xuất hiện/mất mà code không đổi |
| Rule definition | Mô tả violation và cách fix | Semantic có thể đổi khi analyzer nâng cấp |
| Quality Gate | Định nghĩa điều kiện PASS/FAIL | Gate xanh/đỏ có thể thay dù issue count giống |
| New Code Definition | Định nghĩa ranh giới code mới | Phần issue đưa vào gate thay đổi |
| Analysis Scope | Include/exclude source/test/generated files | Scanner có thể bỏ qua risk path |
| Issue status | Open/Accepted/False positive/Fixed | Thay metric/triage mà code không đổi |
| Security Hotspot review | To review/Safe/Fixed... | Review metrics khác issue thường |

### 21.1. Bẫy “không còn issue” do deactivate rule

Ví dụ:

```text
Run A:
  Quality Profile: java-sec-v3
  Rule: SQLi taint enabled
  Issue: OrderService.java:87

Run B:
  Quality Profile: java-lite-v4
  Rule: SQLi taint disabled
  Issues: 0

Wrong:
  "SQLi has been fixed."

Correct:
  "Rule coverage reduced; remediation not proven."
```

### 21.2. New Code vs Overall Code

PR analysis thường tập trung thay đổi so với target branch, còn overall code chứa issue lịch sử. Một Quality Gate chỉ đặt điều kiện trên **new code** có thể PASS dù main branch còn accepted/legacy vulnerabilities. Dashboard nên phân biệt hai trục, đừng gọi Quality Gate PASS là **mọi issue đã khắc phục**.

## 22. Scanner execution, server processing và Quality Gate

SonarQube thường có ít nhất ba mốc cần phân biệt:

1. **Scanner:** nhận source/config, tạo và gửi analysis report.
2. **Server Compute Engine / processing:** xử lý report, gắn issue, tính metrics/gate.
3. **Consumer:** CI/PR decoration/dashboard nhận verdict từ server.

```mermaid
flowchart TD
    A["Checkout target commit"] --> B["Build and Sonar scanner"]
    B --> C["Upload report"]
    C --> D["Server processing task"]
    D --> E["Issues / metrics / Quality Gate"]
    E --> F["CI merge/release decision"]
    C -.->|"upload failed"| G["SCAN_FAILED"]
    D -.->|"task failed/stale"| G
    F --> H["AppSec review + remediation"]
```

### 22.1. Quality Gate wait

Một số SonarQube Scanner workflows hỗ trợ tham số:

```properties
sonar.qualitygate.wait=true
sonar.qualitygate.timeout=300
```

Theo tài liệu SonarQube Server, khi bật `sonar.qualitygate.wait`, scanner chờ Quality Gate status và có thể fail pipeline nếu gate fail; timeout cần được đặt theo workload. Nếu không bật và pipeline chỉ dựa exit code của scanner, có thể nhận **false PASS trước khi server xử lý xong**. Kiểm behavior/version CI plugin thật; quality gate wait không thay kiểm **scope và source revision**.

### 22.2. Ba trạng thái khác nhau

```text
scannerUploadStatus: COMPLETED
serverProcessingStatus: COMPLETED
qualityGateStatus: PASSED

Không đủ để nói:
  all security bugs fixed
  all critical files/rules covered
  accepted risks no longer exist
  runtime authorization confirmed
```

Nếu server processing timeout/error, phải `INCONCLUSIVE/SCAN_FAILED`, không tự biến thành `qualityGateStatus: PASSED`.

## 23. Đọc kết quả từ Web API mà không mất ngữ cảnh

Khi cần đưa findings vào issue tracker hoặc tạo báo cáo CI, SonarQube cung cấp **Web API** theo phiên bản/edition. Nên đọc **API documentation của chính instance**, bởi endpoint, schema, paging, authentication và fields có thể thay đổi qua phiên bản.

### 23.1. Các trường nên lấy ở mức ý nghĩa

| Trường cần trong báo cáo | Ý nghĩa | Lưu ý |
|---|---|---|
| Server/project/branch/PR | Nguồn analysis | Nếu trống hoặc sai → không gán finding |
| Issue key | Định danh observation trên Sonar | Không tự coi là root-cause ID vĩnh viễn |
| Rule key | Quy tắc phát hiện | Cần rule/profile version |
| Issue type/impacts | Security/reliability/maintainability | Có thể theo MQR/Standard mode |
| Severity | Tín hiệu xếp ưu tiên | Không tự là CVSS |
| Component/file path | Source file chứa primary | Không gửi path nhạy cảm nếu không cần |
| Primary text range | Vị trí bắt đầu/kết thúc | Line numbers có thể drift |
| Secondary locations/flows | Nguồn, đường truyền hoặc liên quan | Không có không chứng minh an toàn |
| Message | Lý do rule gắn cờ | Tách khỏi root cause |
| Status/assignee | Trạng thái triage | Accepted/False positive không phải Fixed |
| Analysis timestamp/revision | Provenance | So đúng branch/commit |
| Security Hotspot review | Riêng hotspot | Không gộp với issue lifecycle |
| Quality Gate status | CI policy outcome | Có thể chỉ trên new code |

### 23.2. Record JSON minh họa (không phải Web API schema chuẩn)

```json
{
  "illustrativeOnly": true,
  "project": "lab-orders-api",
  "analyzedCommit": "abc1234",
  "branch": "feature/secure-search",
  "issueKey": "FAKE-ISSUE-427",
  "rule": "java:illustrative-sqli",
  "status": "Open",
  "primary": {
    "component": "OrderService.java",
    "startLine": 87,
    "kind": "sink"
  },
  "secondary": [
    {
      "component": "OrderController.java",
      "line": 42,
      "kind": "source"
    },
    {
      "component": "OrderService.java",
      "line": 76,
      "kind": "propagation"
    }
  ],
  "triageDecision": "REVIEW_REQUIRED"
}
```

Nếu export thực từ API, không tự map mọi `secondary location` thành `source`. Với một số rules, secondary là nơi liên quan đến code smell hoặc resource lifecycle chứ **không phải taint flow**.

### 23.3. Bảo vệ dữ liệu khi đồng bộ

- Sử dụng API token có quyền tối thiểu, không đặt token vào URL.
- Chỉ truy vấn projects được phép; không dump issues mọi repo.
- Không log bearer token, cookies, raw source snippets hoặc PII.
- Dùng redacted summary cho dashboard công khai, raw evidence trong restricted store.
- Xử lý pagination/errors/rate limits theo API thực, không coi response rỗng do auth error là “0 findings”.
- Ghi source URL/commit/analysis ID để reviewer truy xuất khi có quyền.
- Khi dùng external analyzer reports (Semgrep/CodeQL SARIF), phải phân biệt **vấn đề gốc từ tool nào** và semantics rule khác nhau.

## 24. Cách xác minh bản sửa: ba lớp không được bỏ

Một patch được coi là khắc phục có thể qua **ba lớp độc lập**:

**Lớp 1 — Code-level correctness:** root cause không còn, API semantics an toàn, code review PASS.

**Lớp 2 — Static analysis validity:** SonarQube issue không còn ở scan **comparable**, Quality Profile/rules/analysis scope còn đầy đủ; Semgrep/CodeQL nếu là kiểm bắt buộc vẫn nhận ra fixture unsafe.

**Lớp 3 — Runtime security behavior:** integration/DAST/API tests trên staging đúng build, role/tenant và dữ liệu giả pass.

```mermaid
flowchart LR
    A["Original finding\nrule + primary + flow"] --> B["Root-cause patch"]
    B --> C["Unit/integration tests"]
    C --> D["Comparable SAST rescan"]
    D --> E["DAST/API checks if relevant"]
    E --> F["Reviewer evidence"]
    F --> G["FIX_VERIFIED"]
```

### 24.1. “Comparable” nghĩa là gì?

So hai runs cùng điều kiện:

- Cùng repository/project key và phạm vi module tương ứng.
- Old/new commits xác định rõ.
- Quality Profile/ruleset hoặc thay đổi rule được mô tả.
- Analyzer/engine version và capability tương đương hoặc có regression evidence.
- Source include/exclude và language support ổn định.
- Build profile/annotation-generated code không bị mất.
- Branch/new code definition được hiểu đúng.
- External tool import/report pipeline không bị tắt.
- Issue suppressions/risk acceptances không bị sửa trái phép.

Nếu rule thay đổi có lý do, **ghi khác biệt**, không ép hai runs tuyệt đối đồng nhất nhưng vẫn khẳng định đã fix.

### 24.2. Lặp lại minimal failing case

Với SQL injection:

```text
Before:
  Query concatenates HTTP input into SQL syntax.
  Synthetic input with quote causes unexpected parse behavior.
  SAST path links request parameter to SQL query.

After:
  Query uses prepared statement and bound parameter.
  Same input is treated as data, not SQL syntax.
  Unit/integration test validates expected results.
  SAST same risk rule/source scope no longer reports this flow.
  Positive unsafe fixture is still detected by scanner.
```

Chọn test input **không phá dữ liệu**, staging được cấp phép. DAST không phải nơi gửi payload phá hoại vào production để chứng minh.

### 24.3. Nếu finding biến mất nhưng không có code fix?

Đánh `COVERAGE_CHANGE` hoặc `INCONCLUSIVE_COVERAGE`, điều tra rule deactivation, ignore file, changed build, profile, issue tracking trước khi gọi FIX_VERIFIED.

### 24.4. Nếu finding vẫn còn nhưng code an toàn?

Đánh `REVIEW_REQUIRED`, kiểm API semantics, taint dataflow, runtime evidence. Nếu chứng minh analyser false positive, review issue theo workflow `False positive` với reason/evidence và thêm regression rule test nếu có. Không tự tắt toàn bộ security rule.

## 25. Dùng SonarQube cùng Semgrep, CodeQL, ZAP mà không nhân đôi vấn đề

| Công cụ | Bằng chứng mạnh | Giới hạn cần nhớ |
|---|---|---|
| **SonarQube** | Rule violations, vị trí issue, thứ cấp/flow khi có, maintainability/quality signals | Không biết mọi runtime context/owner policy |
| **Semgrep** | Pattern và taint rules theo language/engine, custom detection | Phụ thuộc rule/source-sink modeling, scan scope |
| **CodeQL** | Source-level queries, databases và dataflow paths | Phụ thuộc extraction, library models, query scope |
| **OWASP ZAP** | HTTP/browser/API observations trên ứng dụng đang chạy | Không tự biết business authorization; cần login/scope |
| **API/Playwright tests** | User-role/tenant/object policy và behavior fixtures | Chỉ bao phủ scenarios đã viết |
| **Manual code review** | Phân tích guards, invariants, business context | Cần repeatable evidence để giảm chủ quan |

### 25.1. Logical finding thay vì cộng alerts

Ví dụ ba scanners cùng chỉ về `OrderService.findIds` nối input vào SQL. Tạo **một root cause ticket** với references:

```yaml
logicalFinding:
  alias: ORDERS-SQLI-001
  rootCause: "HTTP input concatenated into SQL command"
  owner: orders-team
  observations:
    - tool: SonarQube
      position: "OrderService.java:87"
      kind: SAST_ISSUE
    - tool: Semgrep
      position: "OrderService.java:76"
      kind: SAST_PATTERN
    - tool: CodeQL
      path: "Controller -> Service -> JDBC"
      kind: SAST_DATAFLOW
    - tool: ZAP
      state: NOT_RUN
  fixStatus: REVIEW_PENDING
```

**Dữ liệu giả:** Không có tool nào thực sự được chạy. Mỗi observation có credibility/scope khác nhau; giữ nguyên evidence và không dùng tool count làm risk count.

### 25.2. Đừng để “ZAP không báo” phủ định finding tĩnh

ZAP có thể chưa chạm endpoint, chưa có auth, không seed dữ liệu hoặc chỉ chạy passive scan. Cần runtime **coverage evidence**: endpoint/method đã gọi, principal đúng, response body/side effect được assert. Nếu không, `NOT_RUN/INCONCLUSIVE`, không gọi static finding false positive.

### 25.3. Những thứ SAST không tự chứng minh

- Gateway/CSP/cookie header sau TLS termination.
- Tenant A/B policy và share grants khi app chạy.
- Database row-level access behavior.
- Dynamic environment secrets/feature flags.
- Interservice message/dataflow và workers chưa được scan.
- Exploitability phụ thuộc browser/HTTP response thật.

Phải chọn technique bổ sung theo **risk path**, không ép SonarQube cho kết luận ngoài phạm vi.

## 26. Tích hợp CI/CD và chất lượng dữ liệu phát hiện

### 26.1. Pipeline tham khảo

```text
1. Checkout intended commit
2. Build/test and verify source scope
3. Run Sonar scanner against approved instance
4. Wait for server analysis and quality gate verdict
5. Verify project/branch/revision/profile/required rules
6. Retrieve relevant new and overall issues
7. Triage blocking findings and risk exceptions
8. Run Semgrep/CodeQL tests for source-level coverage gaps
9. Run ZAP/API tests on authorized staging with test identities
10. Aggregate security verdict, redact artifacts, cleanup
```

### 26.2. Maven/SonarScanner illustrative commands

```bash
# Variables SONAR_HOST_URL/SONAR_TOKEN must be supplied via
# approved CI secret store; never echo their values.
# Repository already has Maven scanner plugin/configuration reviewed.
mvn -B -DskipTests=false verify

mvn -B sonar:sonar \
  -Dsonar.projectKey=lab-orders-api \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=300
```

Lệnh là **skeleton minh họa**, không có môi trường repo/Maven plugin thực trong bài. Ở dự án thật, versions, Java support, build stages, branch/PR metadata, URL, token và policy do CI cấu hình đáng tin. Không dùng `-Dsonar.login=plaintext` hoặc in secrets. Build/test scanner cần xem chính thức scanner plugin và server tương thích.

### 26.3. Các failure modes

| Khi nào | Kết luận đúng |
|---|---|
| Scanner process failed | `SCAN_FAILED` |
| Upload completed nhưng Compute Engine task chưa hoàn thành | `INCONCLUSIVE_PENDING_ANALYSIS` |
| Quality Gate fail vì new-code security issue | `FAIL_POLICY/FAIL_SECURITY` sau triage |
| Gate PASS nhưng security-required source file bị exclude | `INCONCLUSIVE_COVERAGE` |
| Gate PASS, accepted critical risk chưa hết hạn nhưng policy yêu cầu exception | `PASS_WITH_APPROVED_EXCEPTIONS` nếu được phê duyệt, không `NO_RISK` |
| Issue ở UI `Fixed` sau deactivate rule | `REMEDIATION_UNVERIFIED` |
| Scan đúng commit/rules pass, fix test và DAST pass | `FIX_VERIFIED_WITH_DECLARED_SCOPE` |
| ZAP auth failed, chỉ thấy login page | `DAST_AUTH_NOT_VERIFIED`, không “0 vulnerabilities” |

### 26.4. Quality Gate là điều kiện cần, không phải toàn bộ chương trình AppSec

Quality Gate có thể đo nhiều thứ (bugs, vulnerabilities, duplication, test coverage, maintainability...) nhưng **phạm vi đo phụ thuộc rule/profile/new-code definition**, còn runtime risk cần DAST/API/manual security tests. Một pipeline bảo mật đáng tin có **execution**, **coverage** và **risk** là ba chiều riêng.

## 27. Viết báo cáo đã kiểm chứng, tránh “dashboard xanh giả”

```yaml
securityAssessment:
  service: lab-orders-api
  commit: abc1234
  branch: feature/secure-search
  environment: synthetic-staging

  sonarqube:
    instanceVersion: recorded-by-ci
    ruleProfile: java-security-v3
    analysisTask: COMPLETED
    qualityGate: PASSED
    requiredSourceFilesAnalyzed: VERIFIED
    requiredSecurityRulesActive: VERIFIED
    issueAliasesReviewed:
      - ORDER-SQL-001
    issueStatusOnServer: Fixed
    remediationVerified: false

  remediation:
    changedCode: "parameterized JDBC query"
    rootCauseReviewed: true
    unitTests: PASS
    integrationTests: PASS
    comparableRescan: PASS

  dast:
    scanner: ZAP
    authorizedTarget: preview-lab
    authenticationVerified: NOT_RUN
    requiredEndpointCoverage: NOT_RUN
    findings: NOT_RUN

  decision:
    state: PENDING_RUNTIME_VERIFICATION
    owner: appsec-reviewer
    reason: "SAST fix evidence exists; required DAST proof absent"
```

Đây là **báo cáo giả lập có chủ ý**: SonarQube issue đã `Fixed` theo scan, nhưng `remediationVerified: false` và DAST bắt buộc chưa chạy nên verdict tổng thể là **PENDING_RUNTIME_VERIFICATION**, không PASS. Mọi dữ liệu phải được lấy từ CI/test/evidence thực và reviewer, không viết tay cờ PASS để vượt kiểm soát.

### 27.1. Evidence tối thiểu cần giữ

- Finding rule key, project, branch/commit và issue ID/URL có quyền.
- Primary và relevant secondary/flow ở mức đã redact.
- Rule claim, status, owner/reviewer.
- Code diff/root-cause remediation.
- Unit/integration test IDs và kết quả.
- Sonar analysis/task/quality gate trạng thái, effective Quality Profile.
- Semgrep/CodeQL coverage khi được yêu cầu.
- DAST target/identity/route coverage khi liên quan.
- Accepted-risk approval/expiry nếu chưa sửa.
- Source classification và retention của reports.

Không lưu credentials, cookie, bearer token, raw production data hoặc full private source vào ticket công khai.

## 28. Các tình huống dễ kết luận sai khi đọc vị trí SonarQube

### A — Primary location trỏ SQL sink, developer chỉ sửa controller

Developer thêm `customer.trim()` tại controller và khẳng định đã sanitize. Nhưng dữ liệu vẫn được nối vào SQL string. **Kết luận:** chưa fix SQL injection. Cần bind parameters; không coi `trim()` là sanitizer SQL.

### B — Một secondary location nằm ở file khác

Issue về resource không đóng có secondary location tại `return` trong service khác. Kỹ sư sửa riêng callsite được gạch chân, quên exception path. **Kết luận:** phải kiểm tất cả control paths và ownership.

### C — Security Hotspot bị chuyển thành confirmed critical vulnerability

Một cookie không có explicit `Secure` trong code, nhưng runtime proxy được cấu hình tập trung. **Kết luận:** review hotspot và verify header cuối qua HTTPS; không auto đánh exploitable hoặc auto Safe khi chưa có evidence.

### D — Issue biến mất sau khi chuyển sang helper

Source→sink không thay, chỉ thêm custom wrapper chưa được analyzer model. **Kết luận:** coverage giảm; chưa có FIX_VERIFIED. Bổ sung source review/test và nếu cần Semgrep/CodeQL custom model.

### E — Quality Profile bị thay khi sửa code

Rule SQLi được deactivate cùng PR; dashboard không còn issue. **Kết luận:** policy/regression failure; đối chiếu effective profile và require code-owner review.

### F — PR Quality Gate PASS nhưng main branch còn legacy issues

Gate chỉ đánh new code. **Kết luận:** PR đáp ứng new-code policy, không chứng minh overall code sạch. Accepted/legacy security risk còn owner và SLA riêng.

### G — SonarQube for IDE không hiển thị issue trên server

IDE đang ở commit mới, connected mode chưa bind hoặc local analyzer không có rule/server-only flow tương đương. **Kết luận:** phải đồng bộ branch/version/rules; không tự đánh issue server false positive.

### H — Finding ở test-only code

Một hardcoded credential trong test fixture giả vẫn có thể đúng coding policy. **Kết luận:** xác minh token có thật/được sử dụng ngoài scope và phân loại. Không gửi credentials lên ticket, nếu thật phải revoke/rotate.

### I — Rule code smell báo method quá phức tạp

Một refactor làm giảm cognitive complexity nhưng vô tình bỏ check tenant. **Kết luận:** maintainability fix phải có security regression; không ưu tiên metric đẹp hơn authorization policy.

### J — SonarQube báo Fixed nhưng scan file vừa bị exclude

Không có diff sửa SQL unsafe. **Kết luận:** `INCONCLUSIVE_COVERAGE`, khôi phục file vào scope và scan lại.

### K — ZAP không thấy lỗ hổng nhưng SonarQube báo taint flow

ZAP chỉ crawl trang public và không có test identity. **Kết luận:** DAST không đủ coverage để bác bỏ; cần authenticated API fixture và route evidence.

### L — Semgrep và SonarQube cùng báo lỗ hổng

Hai tools chỉ cùng một SQL sink từ một controller path. **Kết luận:** giữ cả observations, triage thành một logical finding nếu root cause trùng.

### M — Một issue có nhiều flows

Developer sửa chỉ flow đầu; flow khác qua request header vẫn tới sink. **Kết luận:** test và review tất cả flows; mỗi trust boundary có thể cần kiểm riêng.

### N — Accepted được dùng thay risk approval

Team đánh Accepted cho critical finding mà không có owner/time-limit. **Kết luận:** accepted status không có nghĩa organization risk owner đã chấp thuận; cần governance và review expiry.

### O — Imported SARIF không hiển thị

CodeQL có alert trong file SARIF nhưng SonarQube dashboard không có. **Kết luận:** kiểm import config/format, branch/profile và task processing; không suy lỗ hổng đã được sửa.

### P — Severity đổi vì MQR mode

Team so một issue `Major` ở dự án Standard với `High Security impact` ở dự án MQR và cộng điểm như nhau. **Kết luận:** trước khi so phải chuẩn hóa policy và giữ mode/version.

### Q — Source line drift

Server hiện issue ở line 87 của commit cũ; current branch line 87 đã là method khác. **Kết luận:** dùng commit/path/function context và reanalyze, không sửa theo line number mù.

### R — Issue SQLi đang ở sample module không deploy

Finding vẫn có thể vi phạm coding policy, nhưng runtime risk khác production endpoint. **Kết luận:** đánh đúng exposure/reachability và xác minh source scope; không tự dismiss là false positive nếu rule chỉ cấm unsafe API.

## 29. Bài tập thực hành và câu hỏi đối chiếu

### Bài 1 — Đọc issue card

Cho dữ liệu giả: project `lab-orders-api`, PR 427, rule SQL injection, primary `OrderService.java:87`, secondary `OrderController.java:42`.

**Yêu cầu:** Xác định nguồn dữ liệu, đích nhạy cảm, vị trí ghép SQL, điều chưa chứng minh và bằng chứng cần trước khi sửa.

**Định hướng:** Primary có thể là sink; secondary có thể là HTTP source. Kiểm source→sink và raw SQL semantics, không chỉ số dòng.

### Bài 2 — Secondary locations không có taint

Rule resource leak có 3 secondary lines tại open stream, return và parse. Hãy liệt kê các control paths cần test, chọn try-with-resources khi ownership phù hợp.

### Bài 3 — Search issue trong IDE

Server đang phân tích `abc1234`, local IDE ở `def5678`. Hãy mô tả cách tránh sửa nhầm, kiểm branch binding và khi nào cần chạy scan mới.

### Bài 4 — Rule description và message khác nhau

Rule chung nói “Use safe query APIs”; issue message chỉ vào `jdbc.query`. Hãy viết patch parameter binding và test với data có dấu nháy vô hại.

### Bài 5 — Đổi loại issue

Một báo cáo “High Security” ở MQR mode và “Vulnerability Major” ở Standard Experience. Có thể xếp tương đương ngay không?

**Định hướng:** Không; đọc rule impact, severity scale, instance mode và business context.

### Bài 6 — Hotspot về cookie

Đưa 3 quyết định: `Safe`, `Fixed`, `To review/Acknowledged`. Với mỗi quyết định, nêu bằng chứng HTTPS, sensitivity và response header.

### Bài 7 — False positive

Rule SQLi match `executeQuery` nhưng API wrapper thực bind values. Cần những bằng chứng nào để đánh `False positive`? Có cần integration test và review implementation không?

### Bài 8 — Accepted risk

Một issue có thật nhưng fix ảnh hưởng giao thức. Viết risk acceptance gồm owner, expiry, compensating control và audit evidence. Vì sao không là `Fixed`?

### Bài 9 — New Code Quality Gate

PR xanh, main có 14 legacy vulnerabilities. Viết kết luận đúng cho PR và các điều còn cần làm ở overall code.

### Bài 10 — False FIXED

Sau scan, issue cũ ở `AuthService.java` được đánh Fixed nhưng file đang nằm trong `sonar.exclusions`. Viết quy trình phân biệt fix thật với giảm scope.

### Bài 11 — Resource ownership

Method nhận `InputStream` từ caller và một method tự mở stream. Với method nào nên `close`? Trình bày vì sao try-with-resources không luôn áp cho mọi caller-owned resource.

### Bài 12 — BOLA same-role

Một controller `hasRole('VIEWER')` lookup bằng ID client. Tạo fixtures A/B cùng tenant và user C khác tenant. Định nghĩa positive controls và negative outcomes.

### Bài 13 — SonarQube + CodeQL duplicate

Hai tools báo cùng `OrderService` sink nhưng một tool nhận thêm source header path. Có nên coi là 1 hay 2 findings? Viết logic dựa root cause và trust boundary, giữ đủ evidence.

### Bài 14 — ZAP 0 alerts

Scanner chỉ crawl `/login`; SonarQube báo taint path tới `/api/search`. Nêu vì sao không thể dismiss và cách xác minh ZAP authenticated session.

### Bài 15 — Data protection

Issue flow chứa path cấu trúc nội bộ, JSON response có token. Thiết kế evidence đã redact và restricted report store; không đưa raw traces/credentials lên public ticket.

### Bài 16 — Scanner processing

CI scanner hoàn thành upload nhưng server analysis chưa xong. Script báo success và merge PR. Thiết kế quality gate wait/async check; định nghĩa `SCAN_FAILED` vs `INCONCLUSIVE_PENDING_ANALYSIS`.

### Bài 17 — Fix regression

Developer sửa SQL concat sang bind parameters, SonarQube Fixed. Viết checklist **FIX_VERIFIED** gồm source diff, tests, comparable scan và DAST, không chỉ status.

### Bài 18 — Phân tích một issue không có secondary

Một Code Smell chỉ có primary ở method phức tạp. Liệu thiếu secondary nghĩa rule thiếu source/sink? Nêu lý do không nên suy mọi issue là dataflow.

### Bài 19 — Phân loại security hotspot khác vulnerability

Một cookie không explicit `Secure` và một HTTP→SQL taint path. Với mỗi cảnh báo, nêu workflow, expected evidence và review decision.

### Bài 20 — Hồ sơ tổng hợp

Tạo một `securityAssessment` bao gồm commit, rule keys, primary/secondary locations, triage, owner, Quality Profile, Quality Gate, remediation, DAST coverage và accepted-risk expiry. Nếu DAST mandatory là `NOT_RUN`, gate tổng thể phải là gì?

## 30. Checklist đọc và khắc phục SonarQube findings

- [ ] Đã xác nhận đúng project key, branch/PR và analyzed commit.
- [ ] Scanner upload và server analysis/task đã hoàn thành.
- [ ] Đã kiểm SonarQube edition/version và Standard hay MQR mode.
- [ ] Có rule ID, message, severity/impact và status của issue.
- [ ] Không coi severity công cụ tự bằng CVSS/business impact.
- [ ] Đã xem primary location đúng code revision.
- [ ] Đã phân biệt primary với root cause và vị trí cần sửa.
- [ ] Đã mở mọi secondary location có liên quan.
- [ ] Không suy mọi secondary location đều là taint source.
- [ ] Đã xem mọi execution flow nếu issue hiển thị nhiều flows.
- [ ] Đã kiểm source là dữ liệu untrusted thật hay không.
- [ ] Đã kiểm propagation/wrapper/call path giữa các modules.
- [ ] Đã xác minh sanitizer, validation/guard đúng risk kind.
- [ ] Đã kiểm sink thực dùng input như cú pháp/command/path/markup.
- [ ] Đã đọc `Why is this an issue?` hoặc rule description.
- [ ] Đã đọc `How can I fix it?` nếu feature/version cung cấp.
- [ ] Không áp dụng sample fix mù quáng vào API thật.
- [ ] Nếu có AI CodeFix, patch vẫn được review và test như code người viết.
- [ ] Đã phân biệt Bug/Vulnerability/Code Smell và Security Hotspot.
- [ ] Security Hotspot có review riêng và evidence để quyết định Safe/Fixed.
- [ ] Không gọi hotspot mặc nhiên là confirmed vulnerability.
- [ ] Đã xem data sensitivity, exposure, privileges, tenants và blast radius.
- [ ] False positive phải có rule claim, code evidence và reviewer.
- [ ] Accepted risk có owner, approval, expiry và compensating controls.
- [ ] Không dùng Accepted/False positive chỉ để làm Quality Gate xanh.
- [ ] Không dùng `sonar.exclusions` hoặc deactivate rule làm bằng chứng fix.
- [ ] Quality Profile và active rules được xác minh qua các lần scan.
- [ ] New Code Quality Gate được tách khỏi Overall Code risks.
- [ ] Đã xem scanner/source analysis scope, parser/build và rule coverage.
- [ ] Đã sửa root cause thay vì đổi tên hàm hoặc suppression.
- [ ] Với SQLi, input được bind như value; identifier được allowlist nếu dynamic.
- [ ] Với resource leak, đã kiểm tất cả return/exception paths.
- [ ] Với cookie, kiểm response cuối qua ingress/HTTPS trong staging.
- [ ] Với path traversal, xem symlink/TOCTOU/authorization.
- [ ] Với BOLA, đã dùng principal/tenant/owner A/B positive/negative controls.
- [ ] Có unit/integration/regression tests của bản sửa.
- [ ] CodeQL/Semgrep observations được so theo logical root cause.
- [ ] DAST/ZAP evidence có đúng target, phiên đăng nhập và route coverage.
- [ ] Đã so scanner results ở hai runs tương đương và đúng commit.
- [ ] SonarQube `Fixed` được xác minh thêm trước khi đánh FIX_VERIFIED.
- [ ] Khi scanner/report/CE task lỗi, pipeline không tự trả PASS.
- [ ] Nếu rule/coverage bị giảm, verdict là INCONCLUSIVE_COVERAGE.
- [ ] Raw issue evidence, source snippets và token được bảo vệ theo policy.
- [ ] Báo cáo có owner, triage reason, risks, tests, revision và limitations.
- [ ] Không suy “0 alerts” hoặc “green Quality Gate” là ứng dụng không còn lỗ hổng.

**Kết luận:** Đọc SonarQube không chỉ là nhìn vị trí bị gạch chân rồi sửa để mất cảnh báo. **Primary location** cho biết nơi rule gắn message, **secondary locations** giúp hiểu các điểm liên quan và **execution flow** có thể chỉ đường dữ liệu từ **source tới sink**. Cần đọc **rule rationale và fix guidance**, rồi kiểm nguyên nhân thực tế theo ngôn ngữ, framework, identity và runtime context. **Security Hotspot** yêu cầu review riêng; **Accepted** không phải fixed và **Fixed trong UI** chưa tự là remediation được xác minh nếu scanner scope/rules thay đổi. Kết hợp **code review, regression tests, comparable SAST rescan bằng SonarQube/Semgrep/CodeQL và DAST/API checks bằng ZAP** sẽ tạo bằng chứng bảo mật trung thực cho CI/CD, thay vì chạy theo màu xanh của dashboard.

## Tài liệu tham khảo

- [SonarQube Server — Reviewing issues](https://docs.sonarsource.com/sonarqube-server/user-guide/issues/reviewing/) — primary, secondary locations và execution flow.
- [SonarQube Server — Issue introduction](https://docs.sonarsource.com/sonarqube-server/user-guide/issues/introduction/) — issue lifecycle, location và issue status.
- [SonarQube Server — Fixing issues](https://docs.sonarsource.com/sonarqube-server/user-guide/issues/fixing/) — fix suggestions, rule description, IDE integration và AI CodeFix theo edition.
- [SonarQube Server — Managing Security Hotspots](https://docs.sonarsource.com/sonarqube-server/2025.4/user-guide/security-hotspots/) — hotspot risk review và status Safe/Fixed/To review.
- [SonarQube Server — SonarQube rules](https://docs.sonarsource.com/sonarqube-server/quality-standards-administration/managing-rules/rules/) — phân loại rules, software qualities, MQR và Standard.
- [SonarQube Server — Quality standards and new code](https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code/) — Quality Profile, Quality Gate, new-code definitions, branch/PR.
- [SonarQube Server — Connected mode](https://docs.sonarsource.com/sonarqube-server/user-guide/connected-mode/) — mở issue trong IDE, synchronized rules.
- [SonarQube Server — Analysis parameters](https://docs.sonarsource.com/sonarqube-server/2026.1/analyzing-source-code/analysis-parameters/parameters-not-settable-in-ui/) — `sonar.qualitygate.wait`, timeout, external issue imports.
- [SonarQube Server — Issue management solution](https://docs.sonarsource.com/sonarqube-server/2025.4/user-guide/issues/solution-overview/) — issue tracking, auto status và code change recognition.
- [SonarQube Documentation](https://docs.sonarsource.com/) — chọn chính xác sản phẩm/phiên bản và Web API documentation từ instance.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử động và xác minh behavior.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA, property/function-level authorization và runtime API risk.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — prepared statements và parameter binding.
- [OWASP Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding/safe DOM sinks.
- [Semgrep Documentation](https://semgrep.dev/docs/) — structural/taint rules và source-level security findings.
- [CodeQL Documentation](https://codeql.github.com/docs/) — queries, dataflow, source–sink paths và code scanning evidence.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — active/passive DAST, auth, API testing và result interpretation.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — quy trình phát hiện, sửa và kiểm chứng phần mềm an toàn.









