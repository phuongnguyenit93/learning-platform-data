# Tích hợp SAST/DAST vào pipeline có cổng kiểm soát

## Mục tiêu và sản phẩm của bài thực hành

Trong module **DEVSECOPS_SAST_DAST**, **SAST** (*Static Application Security Testing*) kiểm tra mã nguồn/luồng dữ liệu trước hoặc không cần chạy ứng dụng, trong khi **DAST** (*Dynamic Application Security Testing*) kiểm tra hành vi một ứng dụng đang chạy bằng những request/response trong phạm vi được phép. Bài thực hành này kết hợp **Semgrep**, **CodeQL**, **OWASP ZAP** với quy trình **CI/CD có cổng kiểm soát chất lượng bảo mật (*security quality gate*)**.

Sau bài này, bạn có thể:

1. Thiết kế pipeline nhiều bước, tách **SAST nhanh trên pull request**, **CodeQL phân tích sâu**, **build/unit tests**, **deploy test ring**, **DAST có kiểm soát**, **triage**, **quality gate** và **cleanup**.
2. Lập hợp đồng dữ liệu giữa các bước (*stage contract*): mỗi công cụ xuất artifact, trạng thái hoàn thành và phạm vi quét để gate không phụ thuộc một exit code duy nhất.
3. Phân biệt **finding chưa xác minh**, **finding xác nhận cần sửa**, **false positive có bằng chứng**, **ngoại lệ có thời hạn** và **scanner failure**.
4. Viết quy tắc chặn việc đưa bản build tới môi trường tiếp theo khi **required scanner không chạy, scan thiếu coverage, authentication thất bại hoặc có rủi ro vượt ngưỡng**.
5. Cấu hình một thí nghiệm SAST và DAST với **dữ liệu giả, tài khoản test**, route/role/endpoint được phê duyệt, hạn chế tốc độ và phương án dọn dữ liệu.
6. Đọc các ví dụ **JSON/SARIF, request/response, policy và kết quả CI**, phát hiện lý do một job báo xanh giả.
7. Triển khai quy trình khử trùng lặp Semgrep/CodeQL/ZAP thành canonical finding và liên kết fix, deployment revision, regression test.
8. Tính **coverage** và theo dõi hiệu quả gate theo từng loại lỗi, không đánh đồng “0 alerts” với “không có lỗ hổng”.
9. Thực hành nhiều tình huống tự đánh giá và đối chiếu đáp án, bao gồm lỗi scanner, exception hết hạn, branch trust và thiếu xác thực ở ZAP.

**Sản phẩm cần nộp trong phòng lab** (có thể làm trên giấy hoặc trong test repository được cấp phép): sơ đồ pipeline, ma trận route/actor, hợp đồng đầu ra scanner, bảng policy gate, một bản plan CI mô phỏng, bảng kết quả cho các kịch bản kiểm thử và giải thích quyết định release. **Không cần gửi request tới bất kỳ hệ thống thật nào** để hoàn thành phần lý thuyết; các domain trong bài đều là ví dụ giả định.

### Học phần này đo năng lực gì?

Không chỉ là biết chạy ba lệnh quét. Một pipeline được coi thiết kế đúng khi:

- **Có bằng chứng rằng công cụ thực sự quét đúng artifact và đúng phạm vi**.
- **Không biến lỗi hạ tầng, lỗi quyền truy cập hoặc báo cáo rỗng thành PASS**.
- Chỉ chấp nhận rủi ro theo **quy trình và phê duyệt rõ**, không qua một wildcard ignore.
- Cho phép developer nhận phản hồi nhanh, nhưng giữ **cổng bảo vệ mạnh hơn ở bước phát hành**.
- Có đường truy vết từ finding → owner → fix → test → deployment → quyết định gate.

## 1. Phòng lab và bối cảnh nghiệp vụ

### 1.1. Ứng dụng giả định

Giả sử nhóm phát triển một dịch vụ Spring Boot Java gọi là **Reports API**, cùng một giao diện SPA:

~~~text
Repository: reports-service (mã nguồn mô phỏng)
Language: Java + Spring Boot
Default branch: main
CI: hệ thống tương tự GitHub Actions/GitLab CI
Container image: reports-api:<commit-sha>
Staging/test ring: https://reports.staging.example.test
Production: không thuộc phạm vi scan trong bài

Test identities:
  MEMBER_A, tenant T1, owns RPT-A
  MEMBER_B, tenant T1, owns RPT-B
  MEMBER_C, tenant T2, owns RPT-C

Read-only endpoints được chủ hệ thống cho phép:
  GET /api/me
  GET /api/reports
  GET /api/reports/{fixture-id}
  GET /health/ready

Không được tự động gửi:
  DELETE/PATCH, payment, bulk export, mail/SMS,
  account administration, login brute-force, external IdP scanning
~~~

**.example.test** ở đây là miền minh họa, không phải chỉ dẫn truy cập một endpoint đang tồn tại. Khi lab thực tế có test ring, người học dùng tên miền và account do người quản trị cấp.

### 1.2. Ba loại vấn đề cần nhận ra

| Nhóm | Tình huống minh họa | Công cụ/bằng chứng |
|---|---|---|
| Mã nguồn | Controller lấy reportId rồi gọi repository nhưng chưa rõ owner guard | Semgrep heuristic và CodeQL flow/code review |
| Ứng dụng đang chạy | MEMBER_B được đọc dữ liệu RPT-A của MEMBER_A trái policy | ZAP quan sát request/response + API authorization assertion |
| Cấu hình triển khai | API trả header thiếu bảo vệ hoặc lộ metadata | ZAP passive scan, kèm triage theo yêu cầu ứng dụng |

**Semgrep/CodeQL không thay thế thử nghiệm owner/tenant với hai principal.** Ngược lại, ZAP chỉ duyệt dưới MEMBER_A và không thấy alert không phủ định một code path SAST nghi ngờ. Một kịch bản bảo mật nghiệp vụ cần kiểm thử theo **actor–action–object–tenant**, không chỉ trang URL.

### 1.3. Ràng buộc trước khi được triển khai

Đối với DAST, chỉ thực hiện khi có:

- **Phê duyệt mục tiêu** gồm host, môi trường, endpoints, HTTP methods và test window.
- **Test accounts** quyền hạn thấp, credential cấp từ secret store, không dùng account của người dùng thật.
- **Fixture RPT-A/RPT-B/RPT-C** có owner/tenant rõ ràng, được dọn sau kiểm thử.
- **Rate/concurrency/time budget** và điều kiện dừng khi 429, 5xx tăng, login lockout, identity mismatch, scope violation.
- Quyết định về mức quét: **passive/baseline trước**, **active scan chỉ khi được duyệt riêng** trên test ring cô lập có kiểm soát side effects.
- Cách bảo vệ raw HTTP traffic và các artifact chứa token, cookie, dữ liệu phiên.

Việc có quyền sử dụng staging **không mặc nhiên cấp phép** dùng scanner chủ động gửi nhiều payload. Nếu chưa có scope hoặc dữ liệu, ghi **BLOCKED_SCOPE** và không “tăng cường quét” để vượt giới hạn.

## 2. Thiết kế pipeline: những cổng kiểm soát được đặt ở đâu?

### 2.1. Hai đường chạy cần tách

**Đường A — Pull request feedback nhanh, không cấp secret nhạy cảm:**

~~~text
Checkout source ở runner quyền thấp
  -> Detect source/build changes
  -> Semgrep SAST theo rule profile đã pin
  -> CodeQL SAST hoặc kết quả của check độc lập
  -> Unit/security unit tests
  -> Chuẩn hóa results + scanner-health
  -> PR gate: blocked confirmed new findings / missing required jobs
~~~

**Đường B — Controlled staging/release verification:**

~~~text
Artifact đã kiểm provenance và được phê duyệt
  -> Deploy chính artifact đó vào test ring
  -> Provision test users/fixtures
  -> Verify readiness, identity, API positive controls
  -> ZAP passive/baseline và guided requests trong phạm vi được duyệt
  -> Xác minh auth/route/role coverage
  -> Correlate findings và kiểm exception validity
  -> Release quality gate / approval
  -> Cleanup/revoke test assets
~~~

Lý do tách: một PR từ fork hoặc thay đổi chưa được kiểm duyệt có thể chứa build scripts, dependency hooks, workflow steps hoặc mã có khả năng đọc environment variables. **Không đưa DAST secrets vào job thực thi nội dung PR chưa đáng tin**. Cách cấp phép artifact và chạy môi trường của tổ chức phải chống việc artifact tự gửi secrets ra ngoài khi được chạy.

### 2.2. Sơ đồ tổng quan

~~~mermaid
flowchart TD
    A[PR / commit] --> B[Build + unit tests]
    A --> C[Semgrep SAST]
    A --> D[CodeQL SAST]
    B --> E[Static scan-health + findings normalization]
    C --> E
    D --> E
    E --> F{PR security gate}
    F -->|HOLD| G[Review / fix / authorized exception]
    F -->|PASS| H[Approved artifact + trusted deployment]
    H --> I[Staging deploy + lab fixtures]
    I --> J[Auth, health and route preflight]
    J --> K{DAST readiness?}
    K -->|Không| L[BLOCKED / INCONCLUSIVE]
    K -->|Có| M[ZAP passive + approved guided tests]
    M --> N[DAST scan-health, coverage and findings]
    N --> O{Release security gate}
    O -->|HOLD| P[Triage / fix / escalation]
    O -->|PASS| Q[Next release stage by authorized workflow]
    I --> R[Cleanup test fixtures and credentials]
    M --> R
    O --> R
~~~

Đường **cleanup** phải được chạy **kể cả khi DAST/gate thất bại**. Nếu một test có thao tác ghi làm hỏng fixture, cleanup failure cần được báo riêng và có thể làm release HOLD.

### 2.3. Cổng kiểm soát không chỉ là một điều kiện exit_code bằng 0

Một lệnh quét trả exit code 0 có thể chỉ có nghĩa công cụ **chạy xong về mặt tiến trình**, không phải **toàn bộ security acceptance criteria đạt**. Cần phân biệt tối thiểu:

| Loại tín hiệu | Kiểm tra | Ví dụ fail |
|---|---|---|
| **Tool execution** | Command/process có chạy thành công? | CodeQL process crash |
| **Output integrity** | Có report hợp lệ, đúng schema và revision? | JSON rỗng, SARIF parse fail |
| **Scan scope** | Đúng repo, files, build SHA, target, routes? | SAST exclude toàn bộ source |
| **Authentication health** | ZAP dùng đúng test principal, session còn hiệu lực? | ZAP chỉ nhìn trang login |
| **Coverage** | Các lớp route/actor/role bắt buộc đã được kiểm? | 0/16 private route pairs |
| **Finding policy** | Confirmed issues vượt ngưỡng? New vs baseline? | Critical mới chưa xử lý |
| **Exception governance** | Ngoại lệ còn hiệu lực và đúng scope? | Approval hết hạn hôm qua |
| **Decision propagation** | Branch protection/deploy thực sự chặn? | Dashboard đỏ nhưng job vẫn cho deploy |

Một **0 alerts** khi scan scope = 0 không phải “0 vulnerabilities”. Một finding HIGH do scanner gán cũng chưa phải bằng chứng khai thác; cần severity mapping, confidence, expected policy và triage.

### 2.4. Stage contract: mỗi job cần xuất gì?

| Job | Input | Output cần có | Lỗi phải hiển thị |
|---|---|---|---|
| Build/test | Commit + dependency lock | Artifact digest, test report, build status | BUILD_FAILED, TEST_FAILED |
| Semgrep | Commit + pinned rules | JSON/SARIF, scanned files, tool/rules version | SCAN_FAILED, ZERO_COVERAGE |
| CodeQL | Commit + language/build capture | SARIF, database/analysis status, query pack | SCAN_FAILED, ANALYSIS_INCOMPLETE |
| Deploy | Artifact digest + approved environment | Deployment attestation, URL, SHA | WRONG_ARTIFACT, DEPLOY_FAILED |
| ZAP | Test ring + Context + test users | HTTP/alert report, auth status, coverage | BLOCKED_AUTH, OUT_OF_SCOPE |
| Triage | Canonical findings + evidence | Issue state, owner, fix or exception ref | NEEDS_REVIEW |
| Gate | All validated stage reports + policy | PASS/HOLD + reasons | MISSING_REQUIRED_EVIDENCE |
| Cleanup | Fixture manifest + test credentials | Cleanup status | CLEANUP_FAILED |

**Không chỉ upload một file HTML/ZAP report mà bỏ các thông tin về job health và phạm vi.** Gate không thể xác minh báo cáo đó là kết quả của commit nào nếu không có metadata có nguồn đáng tin.

## 3. Chuẩn bị repository và dữ liệu kiểm thử

### 3.1. Cấu trúc đề xuất cho bài lab

~~~text
reports-service/
  src/
    main/java/.../ReportController.java
    main/java/.../ReportService.java
    test/java/.../ReportSecurityTest.java
  build.gradle.kts
  .ci/
    semgrep-rules.yml
    security-policy.yml
    approved-zap-plan.yml
    gate-input.example.json
    evaluate-gate.py
  .github/workflows/
    pr-security.yml
    staging-security.yml
  artifacts/                (chỉ tạo trên CI runner, không commit)
    semgrep.json
    codeql.sarif
    zap.json
    scanner-health.json
    coverage.json
    gate-decision.json
~~~

Đây là **sơ đồ các file mà một dự án có thể cần**, không phải yêu cầu tạo các file này ở máy thật trong bài đọc. Việc tạo và chạy workflow phải theo chính sách repository, quyền truy cập, build system và phiên bản công cụ đã được duyệt.

### 3.2. Thông tin provenance phải nhất quán

Một ví dụ metadata logic:

~~~yaml
# Hợp đồng metadata nội bộ, không phải file scanner nhận trực tiếp.
run_id: "lab-run-2026-12-08-01"
source_commit: "c120-example"
build_artifact_digest: "sha256:<EXAMPLE_DIGEST>"
deployment_environment: "staging"
deployed_source_commit: "c120-example"
semgrep_rule_profile: "repo-rules-v2"
codeql_query_profile: "java-security-v1"
zap_policy_profile: "passive-readonly-v1"
security_gate_policy: "security-gate-v1"
report_as_of: "2026-12-08T00:00:00+07:00"
~~~

Một source SHA tự khai từ payload do PR tạo **không phải attestation đáng tin**. CI cần lấy source revision, image digest và deployment status từ những bước trusted. Chỉ so sánh finding của CodeQL trên c120 với ZAP trên c120 nếu thực sự **cùng code path và bản chạy tương ứng**.

### 3.3. Ma trận tài khoản và quyền

| Principal | Operation | Object | Expected |
|---|---|---|---|
| ANONYMOUS | GET /api/reports/RPT-A | RPT-A | Không lộ dữ liệu |
| MEMBER_A | GET /api/reports/RPT-A | Owner A/T1 | 200 với dữ liệu fixture A |
| MEMBER_B | GET /api/reports/RPT-B | Owner B/T1 | 200 với dữ liệu fixture B |
| MEMBER_B | GET /api/reports/RPT-A | Owner A/T1 | Từ chối theo owner policy |
| MEMBER_C | GET /api/reports/RPT-A | Owner A/T1 | Từ chối theo tenant policy |

Không thể dùng một admin account thay thế cho MEMBER_B/C khi kiểm thử quyền. **Positive control** A GET A và B GET B phải được xác nhận trước ca âm B GET A; nếu B không authenticated, một HTTP 401 không chứng minh quyền owner được thực thi. Tương tự, HTTP 403 do CSRF/WAF chặn trước service không tự xác minh business authorization.

### 3.4. Dataset có thể tái lập

Mỗi run nên có manifest fixture:

~~~json
{
  "run_id": "lab-run-01",
  "users": [
    {"id": "MEMBER_A", "tenant": "T1"},
    {"id": "MEMBER_B", "tenant": "T1"},
    {"id": "MEMBER_C", "tenant": "T2"}
  ],
  "reports": [
    {"id": "RPT-A", "owner": "MEMBER_A", "tenant": "T1", "state": "READY"},
    {"id": "RPT-B", "owner": "MEMBER_B", "tenant": "T1", "state": "READY"},
    {"id": "RPT-C", "owner": "MEMBER_C", "tenant": "T2", "state": "READY"}
  ]
}
~~~

Manifest trên là dữ liệu giả, **không chứa credentials**. Nếu dữ liệu được tạo qua API mutation, hãy dùng **fixture/setup job riêng** có quyền, namespace theo run, tính idempotent hoặc kiểm tra kết quả trước retry, rồi cleanup sau test. Không để crawler chủ động thử DELETE/PATCH khi chưa có scope.

### 3.5. Tiêu chí readiness của lab

Trước scan thực:

1. Staging báo bản chạy đúng artifact SHA.
2. API health trả expected readiness, không có 429/5xx bất thường.
3. Session mỗi MEMBER test hợp lệ và xác nhận đúng identity/tenant.
4. GET /api/reports/RPT-A dưới A trả đúng JSON fixture.
5. GET /api/reports/RPT-B dưới B trả đúng JSON fixture.
6. API routes/methods nằm trong allowlist đã duyệt; không có redirect đến host ngoài scope.
7. Runner có CPU/memory/time, secret controls và cleanup quyền tối thiểu.

**Bỏ qua readiness để chạy ZAP cho có report sẽ tạo coverage giả.** Nếu điều kiện cần chưa đạt, gắn FAIL_SETUP/BLOCKED_AUTH/BLOCKED_SCOPE và báo rõ lý do.

## 4. Bước SAST 1 — Semgrep: quét nhanh, có rule profile

### 4.1. Mục đích

Semgrep phù hợp để phát hiện nhiều mẫu mã không an toàn và enforce các quy tắc tổ chức ngay trên pull request. Tuy nhiên:

- **Pattern rule** có thể phát hiện dấu hiệu đáng xem, không tự xác nhận khả năng khai thác.
- Những rule về taint/data flow có phạm vi và khả năng khác nhau tùy engine/edition/version.
- Một rule chỉ match cú pháp có thể bỏ sót trường hợp wrapper, annotation, reflection hay policy động.
- Một finding cần đọc **source, sink, guard và context**, nhất là đối với authorization.

### 4.2. Ví dụ custom rule mang tính phát hiện ban đầu

Giả sử dự án muốn review chỗ cho phép rộng trên API:

~~~yaml
# .ci/semgrep-rules.yml — rule minh họa, cần kiểm thử trên source thực.
rules:
  - id: lab.spring.api-permit-all-review
    languages: [java]
    severity: WARNING
    message: "Review broad API permitAll: confirm all matched routes are public."
    pattern: $AUTH.requestMatchers("/api/**").permitAll()
    metadata:
      category: security
      cwe: "CWE-862: Missing Authorization"
~~~

**Đây chỉ là heuristic.** Nó tìm một dạng lời gọi cụ thể và không chứng minh cấu hình thực sự mở API, vì Spring Security có nhiều filter chains, matchers, method security và thứ tự áp dụng. Ngược lại, không match rule **không chứng minh mọi route đã có guard**. Trước khi đưa vào gate, tạo **positive và negative rule tests** theo framework/version sử dụng.

### 4.3. Lệnh Semgrep thường gặp

Giả sử công cụ đã được cài bằng phiên bản đã pin, trong runner test:

~~~bash
mkdir -p artifacts
semgrep scan \
  --config .ci/semgrep-rules.yml \
  --json \
  --output artifacts/semgrep.json
~~~

Lệnh trên chỉ minh họa **cách gọi CLI**, không thực thi trong bài học. Các flag, schema và quyền dùng ruleset có thể khác theo phiên bản; cần kiểm tra trên môi trường CI đã kiểm soát. Nếu runner Windows PowerShell, cách xuống dòng bằng dấu backslash như ví dụ Bash **không áp dụng nguyên xi**.

### 4.4. Thông tin bắt buộc ngoài số finding

Một stage record cần:

~~~json
{
  "tool": "semgrep",
  "required": true,
  "execution": "COMPLETE",
  "report_valid": true,
  "source_sha": "c120-example",
  "rule_profile": "repo-rules-v2",
  "source_files_expected": 120,
  "source_files_inspected": 120,
  "finding_count": 2
}
~~~

Các con số là **fixture minh họa**; Semgrep không tự xuất nguyên JSON stage contract này. CI adapter/collector phải lấy coverage từ nguồn phù hợp và có kiểm tra tính toàn vẹn. Một tool exit code thành công nhưng **source_files_inspected = 0** phải bị coi là SCAN_HEALTH_FAILED nếu quét nguồn là điều kiện bắt buộc.

### 4.5. Đưa Semgrep vào gate không nên đồng nhất số alerts với số lỗ hổng

Semgrep JSON có thể chứa location, rule ID, severity và finding metadata. Gate có thể ưu tiên **new findings trên changed code** để phản hồi PR nhanh, nhưng phải:

- Có baseline/rule version và triage state đáng tin.
- Không bỏ qua CRITICAL/HIGH đang tồn tại trên release nếu policy yêu cầu toàn bộ risk inventory.
- Không coi rule suppression là remediation.
- Không cho developer tự sửa policy file để disable mọi rule rồi nhận PASS mà không qua review.
- Gắn link evidence đến source SHA, path/line và canonical finding ID.

Trong một PR, biến mất một alert có thể do **đổi config, rename files, bỏ source khỏi scan** hoặc fix thật. Check source scope/rules before-after để phân biệt.

## 5. Bước SAST 2 — CodeQL: phân tích code path và build

### 5.1. Vai trò của CodeQL

CodeQL xây cơ sở dữ liệu chương trình và chạy các truy vấn phân tích source, control flow và data flow tùy ngôn ngữ, query suite và chế độ build/extraction. Với Java/Spring:

- Có thể hữu ích để xem đường dữ liệu từ request đến sink và điểm sanitization/authorization cần review.
- Không tự hiểu đầy đủ **policy owner/tenant nghiệp vụ** của tổ chức chỉ bằng một query chung.
- Chất lượng kết quả phụ thuộc **database được tạo đúng**, dependency/build hợp lệ và query pack.
- Một SARIF không có result không phải thành công nếu database chưa chứa source cần xét.

### 5.2. Hai cách tích hợp

| Cách | Khi dùng | Cần xác minh |
|---|---|---|
| **CodeQL CLI trên CI runner** | Muốn kiểm soát database, build và report nội bộ | CLI version, language, query suite, build command, output |
| **CodeQL official CI action/integration** | Nền tảng hỗ trợ workflow native | Action version đã duyệt, security permission, build capture, completion status |

Không suy rằng upload SARIF thành công **đồng nghĩa** CodeQL đã phân tích toàn bộ code. Gate cần trạng thái database/analysis và source scope cùng SHA.

### 5.3. Ví dụ CodeQL CLI dạng lệnh minh họa

Với CLI và Java query pack đã được cài/cấp quyền:

~~~bash
# Cú pháp mang tính ví dụ; kiểm tra lệnh với phiên bản CLI đang pin.
codeql database create build/codeql-db \
  --language=java \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes"

codeql database analyze build/codeql-db \
  <APPROVED_JAVA_QUERY_SUITE_OR_PACK> \
  --format=sarif-latest \
  --output=artifacts/codeql.sarif
~~~

Không thay chuỗi placeholder bằng một query suite tùy tiện rồi dùng làm production gate. Một số phương thức build/extraction hoặc ngôn ngữ không cần command như ví dụ Java; cấu hình phải theo dự án và version. Phải dùng đúng tool cache, JDK, dependencies, license/service policy và kết quả **database creation + analysis**.

### 5.4. Đọc SARIF đúng mức

SARIF thường thể hiện các cấu trúc như:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [
            {"id": "java/example-query", "shortDescription": {"text": "Example finding"}}
          ]
        }
      },
      "results": [
        {
          "ruleId": "java/example-query",
          "level": "warning",
          "message": {"text": "Review this potential security data flow"}
        }
      ]
    }
  ]
}
~~~

Đây là **SARIF rút gọn** để đọc concept; kết quả thực có locations, fingerprints, thread flows, rule metadata khác tùy query. **Một result không chứng minh exploitability**. Với BOLA, cần đối chiếu method-level authorization, service guard, owner/tenant và API tests. Một file SARIF có mảng runs rỗng hoặc report thiếu không tự được coi là “zero findings” khi CodeQL là required scanner.

### 5.5. Trạng thái CodeQL đưa vào gate

~~~text
Required inputs:
  source_sha == expected_sha
  language == Java / relevant project language
  database/extraction == success
  analysis == success
  query suite == approved version
  report parse == success
  coverage/source scope == expected

If any required precondition fails:
  CODEQL_SCAN_INCOMPLETE -> HOLD
Else:
  send findings to normalization and triage
~~~

Với nhánh chỉ đổi tài liệu không có code, policy có thể cho phép **skip được khai báo và xác minh**; điều này khác hoàn toàn với một CodeQL job bắt buộc biến mất khỏi workflow do PR sửa cấu hình.

## 6. Bước DAST — OWASP ZAP trên test ring

### 6.1. DAST khác SAST ở những phụ thuộc nào?

ZAP cần **ứng dụng thực chạy được, route được phép, dữ liệu hợp lệ và phiên xác thực** khi muốn kiểm API private. Nếu không có những điều kiện này, DAST có thể báo không có alert chỉ vì:

- Container deploy sai artifact hoặc service chưa ready.
- Scanner bị trỏ nhầm base URL/redirect sang login.
- API chỉ được gọi qua SPA sau JavaScript interaction; crawler không phát ra XHR.
- Không có RPT-A/RPT-B trong fixture, dẫn đến toàn 404.
- MEMBER_A không có cookie/token hoặc dùng token của MEMBER_B.
- Access token hết hạn giữa chừng và toàn bộ private API trả 401.
- Context thiếu include regex, hoặc scan job đã exclude các route quan trọng.

Vì vậy **DAST quality gate phải có phase preflight** chứ không chỉ chạy baseline/active scan rồi đọc số alerts.

### 6.2. Phạm vi đã được duyệt

~~~text
Allowed host: reports.staging.example.test
Allowed read-only paths:
  GET /api/me
  GET /api/reports
  GET /api/reports/RPT-A
  GET /api/reports/RPT-B
  GET /api/reports/RPT-C
  GET /health/ready

Not automatically allowed:
  DELETE /api/reports/*
  PATCH /api/reports/*
  POST /auth/login repeated attempts
  API admin routes
  third-party identity/payment domains
  production
~~~

**URL Context alone không luôn đủ** để giới hạn method nếu cùng một path có GET/PATCH/DELETE. Các bước gửi request phải được kiểm bằng **approved test harness/job policy/network controls**. Nếu browser hoặc crawler có thể theo link gây side effect, cần đánh giá trước khi chạy.

### 6.3. Preflight được kiểm chứng bằng positive controls

Một chuỗi hợp lệ:

~~~text
1. Check /health/ready and deployed artifact SHA.
2. Verify MEMBER_A authenticated:
   GET /api/me -> principal=MEMBER_A, tenant=T1.
3. Verify MEMBER_A positive:
   GET /api/reports/RPT-A -> 200 JSON, id=RPT-A.
4. Verify MEMBER_B authenticated:
   GET /api/me -> principal=MEMBER_B, tenant=T1.
5. Verify MEMBER_B positive:
   GET /api/reports/RPT-B -> 200 JSON, id=RPT-B.
6. Verify scope and traffic policy.
7. Only then start approved DAST collection/checks.
~~~

Nếu ở bước 3 scanner nhận 200 HTML của trang login thay vì JSON, **không coi positive control PASS**. Nếu ở bước 4 response principal là A thay vì B, phải dừng vì **IDENTITY_MISMATCH**. Cả hai tình huống phải ghi vào scan-health và ngăn việc công bố DAST coverage sai.

### 6.4. Passive/baseline trước, active theo approval riêng

OWASP ZAP có các cơ chế passive scanning và các job/tiện ích baseline tùy phiên bản/add-on. Một cú pháp script thường thấy trong container ZAP được cấp phép:

~~~bash
# Ví dụ trên một môi trường staging giả định đã được duyệt.
zap-baseline.py \
  -t https://reports.staging.example.test \
  -J artifacts/zap.json \
  -r artifacts/zap.html \
  -m 2
~~~

Ví dụ chỉ giới thiệu tham số thường gặp: target, JSON/HTML report và thời gian spider. **Không thực thi lệnh khi không có quyền và môi trường thật**. Baseline có thể phát request để khám phá URL, dù rule passive không tự phát payload tấn công; GET vẫn có thể gây side effect nếu ứng dụng thiết kế sai. Cần giới hạn Context, traffic và scope; các flag/exit semantics phải xác minh với image ZAP đã pin.

**Đừng thay sang full active-scan chỉ để vượt thiếu coverage.** Active scan gửi request thử nghiệm có thể gây tạo/sửa/xóa dữ liệu và làm quá tải dịch vụ; phải có test ring cô lập, approval, rollback, giới hạn tốc độ và test cases rõ.

### 6.5. ZAP không tự xác minh mọi BOLA/BFLA

Một test quyền cần biết **actor, action, object và policy**. Ví dụ:

| Case | Session | Request | Expected | Trạng thái |
|---|---|---|---|---|
| P1 | A, đã verify | GET RPT-A | 200 + JSON của A | Positive control |
| P2 | B, đã verify | GET RPT-B | 200 + JSON của B | Positive control |
| N1 | B, đã verify | GET RPT-A | Không lộ JSON của A | Negative authorization |
| N2 | C, đã verify | GET RPT-A | Không lộ dữ liệu tenant T1 | Negative authorization |
| N3 | Anonymous | GET RPT-A | Không lộ dữ liệu | Anonymous control |

Một generic crawler không tự biết **RPT-A thuộc A**. Có thể dùng API/integration assertion được phê duyệt để gửi các request đúng session, đồng thời thu traffic bằng ZAP để phân tích. **401 do mất auth** không phải PASS của N1; **403 do CSRF/WAF** không tự xác minh guard owner.

### 6.6. DAST coverage là một contract độc lập

~~~json
{
  "tool": "zap",
  "execution": "COMPLETE",
  "report_valid": true,
  "environment": "staging",
  "deployed_sha": "c120-example",
  "approved_scope": true,
  "authenticated_users_verified": ["MEMBER_A", "MEMBER_B", "MEMBER_C"],
  "required_actor_route_pairs": 12,
  "valid_actor_route_pairs": 12,
  "blocked_auth": 0,
  "out_of_scope_requests": 0,
  "passive_alerts": 3
}
~~~

Đây là **kết quả chuẩn hóa của test harness**, không phải định dạng JSON mà ZAP tự xuất giống hệt. **passive_alerts = 0** có thể chấp nhận khi đã có coverage hợp lệ và không tìm thấy alert theo rules đã chạy; nếu **valid_actor_route_pairs = 0** thì kết luận duy nhất có căn cứ là **chưa có assurance cho các route đó**.

### 6.7. Stop conditions và cleanup

Ngừng/giảm tải khi:

- Response 429 hoặc 503 tăng do scanner.
- Account bị lock hoặc có dấu hiệu thử login lặp.
- Runner phát request sang host ngoài scope.
- Phiên đang gắn nhãn MEMBER_B nhưng trả principal MEMBER_A.
- Có request ghi/xóa ngoài test plan.
- Dữ liệu thật hoặc thông tin cá nhân xuất hiện trong logs.

Sau scan: lưu **report đã redact, version, coverage và reason codes**; cleanup fixtures theo run, revoke test credentials khi phù hợp; không upload thô ZAP session chứa cookie/bearer lên artifact công khai.

## 7. Chuẩn hóa kết quả và lập chính sách quality gate

### 7.1. Vì sao không ghép JSON scanner bằng phép cộng?

Mỗi công cụ có cách gắn **severity, confidence, location, fingerprint và result** khác nhau. Một cùng root cause có thể xuất hiện trong Semgrep, CodeQL và trong traffic ZAP/API tests. Không nên:

- Cộng mọi alert của cả ba thành số **confirmed vulnerabilities**.
- Quy đổi mọi WARNING thành HIGH rồi chặn mọi build mà không triage.
- Giảm severity của một lỗ hổng thực chỉ vì scanner confidence thấp.
- So report của các rule profiles khác nhau rồi suy “đã sửa 10 issues”.
- Bỏ qua tất cả alerts được đặt tên “existing” mà không kiểm review và policy.

Thay vào đó dùng **adapter** theo tool/schema đã pin để chuyển sang **canonical finding model**, giữ nguyên source evidence.

### 7.2. Mô hình canonical finding

~~~json
{
  "id": "SEC-142",
  "root_cause": "report-owner-guard-review",
  "asset": "reports-api",
  "environment": "staging",
  "source_sha": "c120-example",
  "status": "CONFIRMED",
  "severity": "HIGH",
  "introduced_in_change": true,
  "owner": "team-reports",
  "sources": [
    {"tool": "semgrep", "rule": "lab.spring.api-permit-all-review"},
    {"tool": "codeql", "rule": "java/example-query"},
    {"tool": "api-test", "case": "MEMBER_B_READ_RPT_A"}
  ],
  "exception_ref": null,
  "verification_evidence_ref": "restricted-evidence/SEC-142"
}
~~~

Đây là **model nội bộ cho bài thực hành**, không phải output native của bất kỳ scanner nào. Root-cause grouping cần người hoặc logic review có bằng chứng: hai findings ở asset/tenant khác có thể cùng CWE nhưng không cùng scope remediation. Đừng bỏ source links sau khi dedup.

### 7.3. Các trạng thái triage

| Trạng thái | Cơ sở | Tác động tới gate |
|---|---|---|
| **NEW/NEEDS_REVIEW** | Tool báo nhưng chưa xác minh | Với severity/impact cao, thường HOLD để triage theo policy |
| **CONFIRMED** | Có evidence đủ về vi phạm policy | Xét severity và scope để BLOCK/exception |
| **FALSE_POSITIVE** | Có review chứng minh không phải lỗi trong context | Không tự chặn theo finding đó; cần lưu evidence và reviewer |
| **DUPLICATE** | Đã map vào canonical finding khác | Tránh đếm lại, vẫn giữ source trace |
| **REMEDIATED_UNVERIFIED** | Có PR/fix nhưng chưa verify đúng artifact | Không được coi CLOSED |
| **CLOSED_VERIFIED** | Đã sửa và test/review đạt trong scope | Không còn là rủi ro mở trong gate tương ứng |
| **ACCEPTED_TEMPORARILY** | Ngoại lệ có approval, expiry, scope, mitigation | Chỉ cho phép nếu policy chấp nhận loại rủi ro đó và điều kiện còn hợp lệ |

Không coi suppression/dismissal riêng của Semgrep hoặc CodeQL là **approval chấp nhận rủi ro**. Một exception có hạn đối với staging không tự hợp lệ cho production.

### 7.4. Ba tầng cổng kiểm soát

**Tầng A — Evidence/scan health:**

- Required stages đã chạy; output parse được; đúng source SHA, build và rule profile.
- Semgrep/CodeQL có source scope phù hợp.
- DAST có target đúng, test user đúng, auth health và coverage theo policy.
- Không có out-of-scope requests, lỗi data fixture hoặc thiếu dữ liệu bắt buộc.

**Tầng B — Finding policy:**

- Confirmed high/critical risk mở phải được sửa, hoặc có ngoại lệ phù hợp nếu policy cho phép.
- Finding high-impact chưa triage có thể phải HOLD theo quy trình.
- False positive có evidence riêng, không chỉ nút Ignore.
- Baseline và exceptions có phạm vi, hạn và người phê duyệt.

**Tầng C — Propagation:**

- Kết quả **HOLD** làm job bắt buộc không thành công hoặc phát quyết định chặn thực sự.
- Protected branch, environment approval hay deploy controller **phải kiểm kết quả đúng artifact**.
- Không thể bỏ qua required check bằng cách đổi tên workflow, xóa job hoặc tạo report PASS do PR cung cấp.

### 7.5. Ma trận kết quả điển hình

| Scan health | Finding state | Exception | Quyết định gợi ý |
|---|---|---|---|
| PASS, coverage đạt | Không có blocker đã xác minh | N/A | **PASS trong scope**, còn xét các gate khác |
| PASS, coverage đạt | Confirmed HIGH mới | Không | **HOLD_SECURITY** |
| PASS, coverage đạt | Confirmed HIGH | Approved, valid, đúng scope, policy cho phép | **EVALUATE_REMAINING_CONTROLS** |
| PASS, coverage đạt | Confirmed CRITICAL | Có exception nhưng policy cấm ngoại lệ CRITICAL | **HOLD_SECURITY** |
| FAIL CodeQL extraction | 0 findings | Bất kỳ | **HOLD_EVIDENCE** |
| ZAP auth failure | 0 alerts | Bất kỳ | **HOLD_EVIDENCE** |
| ZAP private coverage 0/12 | 0 alerts | Bất kỳ | **HOLD_EVIDENCE** |
| PASS | HIGH pending triage | Không rõ | **HOLD_REVIEW** theo policy |
| PASS | Fix merged nhưng chưa verified | N/A | **NOT_VERIFIED_CLOSED** |
| PASS | Confirmed HIGH | Exception đã hết hạn | **HOLD_SECURITY** |
| PASS | Không blocker | N/A nhưng cleanup thất bại | **HOLD_OPERATIONS** nếu cleanup là required |

Từ **PASS trong scope** không suy “ứng dụng an toàn tuyệt đối”. Nó chỉ xác nhận những **required checks đã thực hiện và đạt** theo policy, rule versions và coverage đã công bố.

### 7.6. Policy mẫu không phụ thuộc công cụ

~~~yaml
# MÔ HÌNH CHÍNH SÁCH, KHÔNG PHẢI CẤU HÌNH CHẠY ĐƯỢC CỦA ZAP/CI.
policy_version: "gate-v1"
required_on_pull_request:
  - build
  - unit_tests
  - semgrep
  - codeql
required_on_staging_release:
  - build_provenance
  - semgrep
  - codeql
  - test_deployment
  - zap_auth_and_coverage
  - zap_passive_review
  - fixture_cleanup
block_if:
  - required_scan_missing_or_invalid
  - source_or_deployment_sha_mismatch
  - required_coverage_below_threshold
  - confirmed_unaccepted_high_or_critical
  - unresolved_high_impact_candidate_pending_review
  - exception_expired_or_scope_mismatch
  - cleanup_failed
exceptions:
  must_be_approved_by_authorized_risk_owner: true
  must_have_expiry: true
  match_exact_finding_asset_environment: true
  critical_default: not_eligible_for_exception
~~~

Ở hệ thống thật, phải xem **ngưỡng rủi ro, trường hợp skip, quyền phê duyệt, stage required và phương thức enforce** với owner. Bảng YAML này chỉ là hợp đồng để triển khai bằng policy engine/test harness tương ứng.

## 8. Thực hành xây bộ đánh giá gate có kết quả kiểm chứng được

### 8.1. Input đã chuẩn hóa

Giả sử một trusted CI adapter đã kiểm tra raw reports và tạo **gate-input.json**:

~~~json
{
  "run": {
    "phase": "release",
    "source_sha": "c120-example",
    "deployed_sha": "c120-example",
    "asset": "reports-api",
    "environment": "staging",
    "as_of": "2026-12-08T00:00:00+07:00"
  },
  "stages": {
    "semgrep": {"status": "COMPLETE", "report_valid": true, "coverage_ok": true, "sha": "c120-example"},
    "codeql": {"status": "COMPLETE", "report_valid": true, "coverage_ok": true, "sha": "c120-example"},
    "zap": {"status": "COMPLETE", "report_valid": true, "coverage_ok": true, "sha": "c120-example"}
  },
  "dast": {
    "scope_ok": true,
    "identity_ok": true,
    "required_actor_route_pairs": 12,
    "valid_actor_route_pairs": 12,
    "out_of_scope_requests": 0
  },
  "findings": [
    {
      "id": "SEC-142",
      "status": "CONFIRMED",
      "severity": "HIGH",
      "asset": "reports-api",
      "environment": "staging"
    }
  ],
  "exceptions": []
}
~~~

Mẫu input này mô tả **một lỗi HIGH đã xác minh và chưa có exception**, nên dù scanner reports đủ, release gate phải **HOLD_SECURITY**. Khi giả lập case không có finding, cho mảng findings rỗng nhưng **không xóa required stage**.

### 8.2. Phân biệt input minh họa với nguồn tin đáng tin

Trong thực tế, không nên để một PR tự đưa một gate-input.json chứa **coverage_ok: true** rồi coi là bằng chứng. Giá trị:

- build SHA phải lấy từ trusted build/deploy attestation;
- scanner status phải lấy từ runner/tool invocation và báo cáo đã validate;
- DAST identity/coverage phải lấy từ test harness đã thực thi assertions;
- severity/triage/exception phải lấy từ nguồn quản trị được phân quyền;
- policy phải là bản được security owner duyệt, không bị code PR tùy ý sửa;
- evidence có version, timestamp và quyền truy cập.

Bộ đánh giá sau đây giúp **học cơ chế gating**; để triển khai production cần bổ sung xác minh chữ ký/provenance, schema nghiêm ngặt, quyền CI, test adversarial và audit.

### 8.3. Thứ tự các phép kiểm

~~~mermaid
flowchart TD
    A[Load validated gate-input] --> B{Input schema + provenance OK?}
    B -->|Không| C[HOLD_EVIDENCE]
    B -->|Có| D{Required scanners and coverage OK?}
    D -->|Không| C
    D -->|Có| E[Normalize and resolve canonical findings]
    E --> F{Confirmed blocker / review required?}
    F -->|Không| G[PASS this security gate]
    F -->|Có| H{Allowed exception valid and scoped?}
    H -->|Không| I[HOLD_SECURITY]
    H -->|Có| J{Risk category eligible for exception?}
    J -->|Không| I
    J -->|Có| G
~~~

**Exception chỉ có thể được xem xét sau khi scanner health đạt**; một exception cho một finding không sửa được lỗi CodeQL không chạy hay ZAP mất authentication.

### 8.4. Chuẩn hóa reason codes

| Code | Ý nghĩa | Gợi ý xử lý |
|---|---|---|
| BUILD_MISMATCH | Scanner hoặc deployment khác SHA | Deploy/quét lại đúng artifact |
| MISSING_REQUIRED_STAGE | Không có record stage bắt buộc | Kiểm workflow và quyền |
| REPORT_INVALID | Report hỏng, parse không được | Khắc phục adapter/tool |
| ZERO_SAST_COVERAGE | Không quét file nguồn cần thiết | Sửa include/exclude, build extraction |
| BLOCKED_AUTH | ZAP không giữ đúng session | Sửa flow và identity assertions |
| PARTIAL_DAST_COVERAGE | Thiếu actor–route pairs bắt buộc | Bổ sung fixture/seed, rerun |
| OUT_OF_SCOPE | Scanner phát request ngoài scope | Dừng, rà soát plan và thông báo owner |
| CONFIRMED_BLOCKER | Rủi ro vượt ngưỡng policy | Fix hoặc risk review |
| EXCEPTION_EXPIRED | Approval đã quá hạn | Escalation/reapproval hợp lệ |
| EXCEPTION_SCOPE_MISMATCH | Approval không bao phủ asset/env | Không tự mở rộng acceptance |
| NEEDS_REVIEW | Finding high-impact chưa triage | Security reviewer đánh giá |
| CLEANUP_FAILED | Tài nguyên test chưa được dọn | Thu hồi/dọn và báo owner |

Reason codes phải **ổn định và có thể test**. Gate decision cần gồm cả **human-readable summary** lẫn mã máy để branch protection, dashboard và quy trình xử lý sự cố hoạt động thống nhất.

### 8.5. Mã đánh giá tối giản bằng Python để học cách quyết định

Đoạn dưới là **reference evaluator cho dữ liệu fixture đã được chuẩn hóa và xác thực**, không phải policy engine production. Nó phân biệt **HOLD_EVIDENCE** (thiếu bằng chứng), **HOLD_SECURITY** (có rủi ro không được chấp nhận hợp lệ) và **PASS**.

~~~python
# evaluate-gate.py — mô hình giáo dục, không dùng trực tiếp production.
import json
import sys
from datetime import datetime


REQUIRED_STAGES = ("semgrep", "codeql", "zap")
REVIEW_STATES = {
    "NEW", "NEEDS_REVIEW", "CONFIRMED",
    "REMEDIATED_UNVERIFIED", "ACCEPTED_TEMPORARILY",
}
KNOWN_STATES = REVIEW_STATES | {
    "FALSE_POSITIVE", "DUPLICATE", "CLOSED_VERIFIED",
}
SEVERITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}


def parse_time(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("Gate time must include timezone offset")
    return dt


def has_valid_exception(finding, exceptions, run_time):
    for item in exceptions:
        if item.get("finding_id") != finding["id"]:
            continue
        if item.get("asset") != finding["asset"]:
            continue
        if item.get("environment") != finding["environment"]:
            continue
        if item.get("status") != "APPROVED":
            continue
        if not item.get("approved_by"):
            continue
        if item.get("mitigations_verified") is not True:
            continue
        until = parse_time(item["valid_until"])
        if until >= run_time:
            return True
    return False


def evaluate(report):
    run = report["run"]
    expected_sha = run["source_sha"]
    run_time = parse_time(run["as_of"])
    errors = []
    blockers = []

    if run["phase"] != "release":
        errors.append("WRONG_GATE_PHASE")
    if run["deployed_sha"] != expected_sha:
        errors.append("BUILD_MISMATCH")
    if not expected_sha or not run["asset"] or not run["environment"]:
        errors.append("MISSING_PROVENANCE")

    for name in REQUIRED_STAGES:
        stage = report["stages"].get(name)
        if not isinstance(stage, dict):
            errors.append("MISSING_REQUIRED_STAGE:" + name)
            continue
        if stage.get("status") != "COMPLETE":
            errors.append("SCAN_INCOMPLETE:" + name)
        if stage.get("report_valid") is not True:
            errors.append("REPORT_INVALID:" + name)
        if stage.get("coverage_ok") is not True:
            errors.append("COVERAGE_INVALID:" + name)
        if stage.get("sha") != expected_sha:
            errors.append("SCANNER_SHA_MISMATCH:" + name)

    dast = report["dast"]
    expected = dast["required_actor_route_pairs"]
    valid = dast["valid_actor_route_pairs"]
    if not isinstance(expected, int) or expected <= 0:
        errors.append("INVALID_COVERAGE_DENOMINATOR")
    elif not isinstance(valid, int) or valid < expected:
        errors.append("PARTIAL_DAST_COVERAGE")
    if dast["scope_ok"] is not True:
        errors.append("OUT_OF_SCOPE")
    if dast["identity_ok"] is not True:
        errors.append("BLOCKED_AUTH")
    if dast["out_of_scope_requests"] != 0:
        errors.append("OUT_OF_SCOPE_REQUESTS")

    findings = report["findings"]
    exceptions = report["exceptions"]
    if not isinstance(findings, list) or not isinstance(exceptions, list):
        raise ValueError("Findings and exceptions must be arrays")

    for finding in findings:
        required = ("id", "status", "severity", "asset", "environment")
        if any(key not in finding for key in required):
            raise ValueError("Incomplete canonical finding")
        state = finding["status"]
        severity = finding["severity"]
        if state not in KNOWN_STATES or severity not in SEVERITIES:
            raise ValueError("Unknown state or severity")
        if finding["asset"] != run["asset"]:
            errors.append("FINDING_ASSET_SCOPE_MISMATCH")
        if finding["environment"] != run["environment"]:
            errors.append("FINDING_ENV_SCOPE_MISMATCH")
        if severity not in ("HIGH", "CRITICAL") or state not in REVIEW_STATES:
            continue
        if state in ("NEW", "NEEDS_REVIEW", "REMEDIATED_UNVERIFIED"):
            blockers.append("NEEDS_REVIEW:" + finding["id"])
            continue
        # Policy giả định không cho exception đối với CRITICAL.
        if severity == "CRITICAL":
            blockers.append("CRITICAL_BLOCKER:" + finding["id"])
            continue
        if not has_valid_exception(finding, exceptions, run_time):
            blockers.append("HIGH_UNACCEPTED:" + finding["id"])

    if errors:
        return 2, "HOLD_EVIDENCE", errors
    if blockers:
        return 1, "HOLD_SECURITY", blockers
    return 0, "PASS", ["REQUIRED_CHECKS_VALID_IN_SCOPE"]


def main():
    try:
        with open(sys.argv[1], "r", encoding="utf-8") as source:
            report = json.load(source)
        exit_code, decision, reasons = evaluate(report)
    except (OSError, IndexError, KeyError, TypeError, ValueError) as exc:
        print(json.dumps({
            "decision": "HOLD_EVIDENCE",
            "reasons": ["INVALID_INPUT", type(exc).__name__],
        }))
        return 2
    print(json.dumps({"decision": decision, "reasons": reasons}))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
~~~

Lệnh chạy trong **một sandbox lab đã kiểm soát** khi người học tự tạo script và input:

~~~bash
python .ci/evaluate-gate.py artifacts/gate-input.json
~~~

**Quy ước exit code của ví dụ:** 0 = PASS; 1 = HOLD_SECURITY; 2 = HOLD_EVIDENCE. Đây là **quy ước do bài lab định nghĩa**, không phải exit code native của Semgrep/CodeQL/ZAP.

### 8.6. Điều gì trong mã ví dụ chưa đủ cho production?

Mặc dù ví dụ kiểm các điều kiện cốt lõi, một hệ thống production còn phải:

- Dùng **strict JSON schema** và kiểm dữ liệu typed/có chữ ký từ trusted pipeline; không chỉ kiểm một số trường.
- Chống **PR tự thay policy/evaluator**, giả mạo source SHA, sửa report hoặc cung cấp fake coverage.
- Bắt buộc stage **build, test, deploy attestation, cleanup**, không chỉ ba scanner như script học thuật.
- Xử lý approval revocation, time-bound scope theo từng release, mitigation state, các exception category không được phép và quyền approver.
- Kiểm danh sách **all canonical findings** từ nguồn đáng tin, không chỉ findings mà job hiện tại tùy ý gửi.
- Có rule cho severity MEDIUM, low-risk exceptions, baseline/new code, waiver và pending-review theo policy thực.
- Đảm bảo **exit code không thành công thật sự làm required check đỏ**, chặn promotion; không chỉ in chữ HOLD.
- Có unit tests với input hỏng, missing fields, wrong SHA, timezone mismatch, version mismatch, expired exceptions và negative permission tests.

Đặc biệt, một **exception còn hiệu lực** chỉ áp dụng cho finding/scope cho phép; nó **không được phép chữa lỗi scanner health** hoặc tự làm một CRITICAL hợp lệ nếu policy cấm ngoại lệ.

### 8.7. Thí nghiệm nhập một ngoại lệ hợp lệ

Giả sử SEC-142 là **HIGH** và security risk owner có quyền phê duyệt ngoại lệ riêng cho staging. Thêm vào mảng exceptions của JSON đã chuẩn hóa:

~~~json
[
  {
    "finding_id": "SEC-142",
    "asset": "reports-api",
    "environment": "staging",
    "status": "APPROVED",
    "approved_by": "AUTHORIZED_TEST_RISK_OWNER",
    "mitigations_verified": true,
    "valid_until": "2026-12-31T23:59:59+07:00"
  }
]
~~~

Với các stage đầy đủ và coverage đạt, **reference evaluator có thể PASS** theo policy giả lập. Hãy thử đổi environment sang production hoặc valid_until thành ngày trước report time: kết quả phải **HOLD_SECURITY**. Trong thực tế, approval phải lấy từ **hệ thống quản trị ngoại lệ có audit**, không từ một JSON mà người tạo PR tự sửa.

### 8.8. Định nghĩa trễ và rollback

Một lỗi gate do tool timeout có thể được retry có giới hạn, nhưng **không fail-open** sau số lần retry tối đa. Nếu test đã thay đổi fixture hoặc chạy một request có side effect trước timeout, hãy kiểm tra trạng thái server trước khi retry để tránh nhân đôi thao tác. Ghi lại:

~~~text
run_id, source SHA, deployment digest, stage name,
last completed action, retry count, current auth status,
reason code, cleanup status, owner and evidence link.
~~~

**Không chạy các job đặc quyền trên PR không tin cậy chỉ vì job thường xuyên timeout**. Sửa tài nguyên runner, workflow và policy thay vì giảm rào chắn bảo mật.

## 9. Ghép các job CI/CD thành một quy trình có thể kiểm toán

### 9.1. Phân tách trách nhiệm của runner và branch

| Nguồn thay đổi | Quyền gợi ý | Công việc phù hợp | Điều không nên cấp |
|---|---|---|---|
| PR từ fork hoặc nội dung chưa tin cậy | Read-only, không có secret triển khai | Lint, unit tests cô lập, SAST theo profile được kiểm soát | Production/staging admin tokens |
| Trusted branch/build workflow | Quyền tối thiểu để tạo artifact | Build, provenance, static gate | Không tự deploy khi required checks còn đỏ |
| Trusted staging test workflow | Quyền hạn chế tới test ring + lab credentials | Provision fixtures, ZAP, integration authz tests | Không cấp quyền production hoặc tự quét IdP |
| Release controller | Quyền promote artifact cụ thể | Kiểm mọi required statuses và approvals | Không chấp nhận result file do untrusted PR tự viết |
| Security risk approver | Quyền phê duyệt case ngoại lệ | Scope, expiry, conditions, audit | Không tự xóa lịch sử scanner để tạo PASS |

Một thực hành nguy hiểm là chạy workflow từ PR chưa review với secret và chế độ **pull_request_target** hoặc cơ chế tương đương khiến code từ fork được thực thi với quyền repository cao. Bài học ưu tiên **trusted code + untrusted artifact boundary được kiểm soát**, approvals và environment protections.

### 9.2. CI-neutral job plan

~~~yaml
# KHÔNG PHẢI YAML CHẠY TRỰC TIẾP CỦA GITHUB/GITLAB/ZAP.
# Đây là đồ thị phụ thuộc mô hình để người học chuyển sang CI cụ thể.
workflow: secure-reports-service
source:
  branch_policy: protected-main
  artifact: signed-immutable-build
jobs:
  - id: build_and_tests
    trust: low_privilege
    produces: [build_report, artifact_digest]

  - id: semgrep_sast
    trust: low_privilege
    needs: [build_and_tests]
    produces: [semgrep_json, semgrep_health]

  - id: codeql_sast
    trust: approved_static_runner
    needs: [build_and_tests]
    produces: [codeql_sarif, codeql_health]

  - id: pr_gate
    needs: [semgrep_sast, codeql_sast, build_and_tests]
    required_check: true

  - id: deploy_staging
    trust: trusted_release
    needs: [pr_gate]
    requires_approval: true

  - id: fixture_preflight
    needs: [deploy_staging]
    requires_secrets: test_only

  - id: zap_and_authz_tests
    needs: [fixture_preflight]
    target: staging_only
    produces: [zap_report, auth_health, coverage]

  - id: release_gate
    needs: [zap_and_authz_tests, semgrep_sast, codeql_sast]
    required_check: true

  - id: cleanup
    needs: [fixture_preflight, zap_and_authz_tests, release_gate]
    run_even_on_failure: true
~~~

Đây là **plan khái niệm**, không chứa cú pháp ghép artifacts, secret expressions hay container tags native. Trên một CI thật phải xác minh dependency graph, conditional execution, protected environments, permissions, SHA pinning và cách required status được publish. **Không** coi YAML này là template có thể copy vào repository và chạy.

### 9.3. Gắn phiên bản/cấu hình công cụ

Một pipeline tái lập cần pin:

- Semgrep CLI version, config/rule revision, path include/exclude.
- CodeQL CLI/action version, query suite/pack version, language và build mode.
- ZAP container digest hoặc version và các add-ons/scripts được phê duyệt.
- Baseline/allowlist/security policy version và schema của adapter.
- Source commit, image digest và deployment identity.
- Ngày giờ báo cáo, timezone nếu expiry/exception có thời hạn.

Nếu update ruleset tạo thêm finding mà code không đổi, pipeline cần thể hiện **detection baseline changed** thay vì mô tả tất cả là lỗ hổng mới do PR. Với DAST, thay đổi crawler seeds, login hoặc coverage cũng có thể làm số alert tăng/giảm.

### 9.4. Điều kiện allowlist và exception khi release

Một ngoại lệ hợp lệ cần có:

~~~text
Canonical finding ID
Asset, environment, release/route scope
Risk severity, rationale, current exposure
Risk owner and independent approver
Approval date and expiry timestamp
Mitigations to remain effective
Remediation owner and due date
Evidence references, audit event history
~~~

Chấp nhận ngoại lệ cho SEC-142 trên **reports-api/staging** không cho phép wildcard các findings mới cùng CWE, không tự hợp lệ cho **production**, và không tự cho phép vượt một policy cấm ngoại lệ CRITICAL. Nếu approval hết hạn, request gia hạn **đang chờ duyệt** không phải approval mới.

### 9.5. Không dùng kết quả của bản build khác để mở gate

~~~text
PR security checks:
  source SHA c120
Trusted image:
  source SHA c120 / digest d120
Staging deployment:
  source SHA c118 / digest d118
ZAP:
  target staging c118
~~~

Kết luận: **BUILD_MISMATCH / HOLD_EVIDENCE**. Một ZAP report tốt trên c118 không chứng minh c120 đạt. Cần deploy đúng artifact, kiểm deployment attestation và chạy lại required DAST tests trong scope.

### 9.6. Kết quả phải đi tới nhánh được bảo vệ

Một check chỉ viết:

~~~bash
echo "SECURITY_GATE=HOLD"
exit 0
~~~

**không phải một gate thực sự**, vì hệ thống CI có thể xem job thành công. Trong production, gate cần:

1. Publish status/check với **tên ổn định** được branch/environment protection yêu cầu.
2. Trả exit code nonzero hoặc quyết định có hiệu lực khi HOLD.
3. Không cho PR thay evaluator/trusted policy để vô hiệu hóa gate.
4. Giới hạn việc override cho authorized reviewers và lưu reason/audit.
5. Áp quyết định trên **đúng artifact digest** trước promotion.

Nếu một required job bị skip ngoài ý muốn, policy phải phân biệt **approved skip** với **missing required check**. Không làm xanh release vì thiếu hẳn kết quả.

### 9.7. Report và cleanup khi fail

Giữ tối thiểu:

~~~text
security-decision.json  (PASS/HOLD + reasons)
scanner-health.json     (build, Semgrep, CodeQL, ZAP)
coverage.json           (routes, users, fixture controls)
canonical-findings.json (đã triage, không chứa secrets)
run-metadata.json       (artifact digests, policy and tool versions)
cleanup-result.json     (test data and accounts disposed)
~~~

Raw artifacts như ZAP HTTP messages/HAR/SARIF có thể chứa source paths hoặc dữ liệu nhạy cảm; chia sẻ theo quyền. **Không để toàn bộ report public chỉ vì CI cần đọc vài con số**.

## 10. Thực hành kiểm thử chính quality gate

### 10.1. Một gate phải tự có unit tests

Trong phòng lab, không cần cố tạo lỗi bảo mật trên production để test gate. Hãy dựng **fixture input JSON** cho evaluator và xác minh **decision + exit code**:

| Test ID | Biến đổi so với input chuẩn | Expected |
|---|---|---|
| G01 | Không có findings, mọi stage khỏe, coverage đủ | PASS / exit 0 |
| G02 | Có confirmed HIGH SEC-142 chưa có exception | HOLD_SECURITY / exit 1 |
| G03 | CodeQL stage vắng mặt | HOLD_EVIDENCE / exit 2 |
| G04 | CodeQL analysis INCOMPLETE | HOLD_EVIDENCE / exit 2 |
| G05 | Semgrep coverage_ok=false | HOLD_EVIDENCE / exit 2 |
| G06 | ZAP valid actor-route pairs = 0/12 | HOLD_EVIDENCE / exit 2 |
| G07 | ZAP identity_ok=false | HOLD_EVIDENCE / exit 2 |
| G08 | Staging deployed SHA khác source SHA | HOLD_EVIDENCE / exit 2 |
| G09 | HIGH có exception đã hết hạn | HOLD_SECURITY / exit 1 |
| G10 | HIGH có exception đúng asset/env/hạn/mitigation | PASS (theo policy demo) |
| G11 | HIGH có exception khác environment | HOLD_SECURITY / exit 1 |
| G12 | CRITICAL confirmed, dù có exception | HOLD_SECURITY / exit 1 |
| G13 | Finding HIGH đang NEEDS_REVIEW | HOLD_SECURITY / exit 1 |
| G14 | Report JSON không hợp lệ / thiếu trường | HOLD_EVIDENCE / exit 2 |

Đây là kỳ vọng theo **reference evaluator section 8**; policy production có thể khác, nhưng kiểm tra scan health fail-closed và scope của exception vẫn là nguyên tắc quan trọng.

### 10.2. Mỗi negative test phải kiểm cả hệ thống phát hành

Việc evaluator trả HOLD chưa đủ nếu:

~~~text
evaluator printed HOLD
CI step ignored its exit code
deploy job still started
~~~

Một bài integration test phải chứng minh **required status đỏ → promotion không được thực hiện**, đúng commit/digest. Khi một job thất bại nhưng nhánh được bảo vệ vẫn cho merge, đó là lỗi cấu hình **gate propagation** chứ không chỉ lỗi scanner.

### 10.3. Mutation testing cho quyết định

Đổi từng trường có ý nghĩa bảo mật để xem gate có bị qua mặt:

1. Đặt findings rỗng nhưng giữ scanner status FAIL.
2. Đặt source SHA sai và report_valid=true.
3. Đổi exception environment sang staging nhưng run target production.
4. Xóa approved_by khỏi exception.
5. Đặt valid_until ở quá khứ.
6. Đánh status của confirmed finding là CLOSED_VERIFIED mà không có evidence trong canonical source.
7. Đổi policy file ở PR, nhưng trusted evaluator phải dùng **policy đã duyệt**.
8. Cắt số expected routes từ 12 xuống 0 trong untrusted report.

Một evaluator mẫu không chống được mọi kiểu giả mạo nếu **dữ liệu đầu vào không đáng tin**. Đó là lý do **stage adapter + provenance + permissions** quan trọng ngang với câu lệnh kiểm tra Boolean.

### 10.4. Khả năng phục hồi mà không fail-open

| Trở ngại | Hành động được phép | Không nên làm |
|---|---|---|
| Tool download tạm thời thất bại | Retry có giới hạn từ nguồn đáng tin, dùng cache đã pin | Tắt required scanner |
| ZAP auth token hết hạn | Reauthenticate đúng user trong sandbox, verify lại | Tính 401 thành authz PASS |
| Staging chưa ready | Retry readiness có giới hạn và health threshold | Chạy active scan vào service đang lỗi |
| Fixture biến mất | FAIL_SETUP, provision lại có kiểm soát | Dùng ID thật từ production |
| Scanner report parse failed | Giữ raw artifact hạn chế quyền, sửa adapter | Tự đổi report_valid=true |
| Exception hết hạn | Escalate/reapprove theo policy | Gia hạn ngày bằng PR không phê duyệt |
| Cleanup thất bại | Dừng, báo owner, dọn thủ công có audit nếu cần | Bỏ mặc test data và vẫn công bố release PASS |

Trong mọi trường hợp, để trạng thái **INCONCLUSIVE/BLOCKED** khi chưa có bằng chứng đúng sẽ tốt hơn việc ngầm tuyên bố đã kiểm thử an toàn.

## 11. Đọc kết quả thực tế: điều gì khiến một pipeline xanh giả?

### 11.1. Một bảng scorecard tối thiểu

| Nhóm | KPI | Quy tắc đọc |
|---|---|---|
| Execution health | Required stages completed / expected | 2/3 không được PASS dù scanner chạy được 2 |
| Static coverage | Source files analyzed / source files expected | 0/100 không phải zero vulnerabilities |
| DAST coverage | Actor–route pairs verified / required pairs | 4/12 không đủ để xác minh hết quyền |
| Auth health | Identity checks matching expected principal | Đánh rơi phiên giữa scan gây gap |
| Canonical findings | Confirmed new or unresolved blockers | Không cộng trùng theo scanner |
| Exceptions | Valid approvals / risk cases requiring exception | Hết hạn/mismatch không tự qua gate |
| Fix verification | Verified fixed issues / issues claimed fixed | PR merged khác verified closure |
| Gate enforcement | HOLD trials that actually block promotion | In chữ HOLD nhưng exit 0 không đủ |

Luôn kèm **mẫu số, rule/tool versions, source SHA, target environment, thời điểm chốt** khi so tỷ lệ giữa các kỳ. DAST nên ghi cả **scope not covered/blocked**, không lấy báo cáo có 0 alerts làm mẫu số coverage.

### 11.2. Tình huống A — CodeQL không có database nhưng report rỗng

~~~text
Semgrep: COMPLETE, 0 blocking findings
CodeQL: database creation ERROR, output SARIF absent
ZAP: not applicable to PR stage
Build: PASS
Console prints: no CodeQL results
~~~

**Quyết định:** Nếu CodeQL là required PR check, **HOLD_EVIDENCE**; không dịch “không có CodeQL results” thành “không có issues”. Sửa DB extraction, JDK/dependencies, query suite hoặc runner. Nếu policy có approved skip cho một loại PR, phải có **reason + xác minh scope** do trusted workflow quyết định.

### 11.3. Tình huống B — Semgrep rules bị loại khỏi scan

~~~text
Expected Java files: 120
Semgrep inspected: 0
Semgrep JSON: {"results":[]}
Exit code: 0
~~~

Một file JSON hợp lệ không đủ. **HOLD_EVIDENCE / ZERO_SAST_COVERAGE** cho scope bắt buộc. Kiểm file include/exclude và config change. Không mở gate vì kết quả mới “0 findings”.

### 11.4. Tình huống C — ZAP thấy login page chứ không phải API private

~~~text
ZAP alerts: 0
ZAP process exit: normal
Private actor-route coverage: 0 / 12
GET /api/me with MEMBER_A: 302 /login
~~~

**HOLD_EVIDENCE / BLOCKED_AUTH.** Cần sửa authentication method/session, cookies/bearer và positive controls. Không dùng 302 tới login hoặc 200 HTML login làm bằng chứng private API được kiểm tra.

### 11.5. Tình huống D — Một lỗi BOLA có ba sources

~~~text
Semgrep suspicious authorization pattern
CodeQL query points to repository data access
Integration/DAST evidence:
  MEMBER_B verified
  GET RPT-A owner A -> JSON data of A
~~~

Tạo **một canonical issue** nếu root cause, asset và deployment scope trùng; giữ ba evidence references. Có bằng chứng vi phạm quyền trong test phù hợp thì việc fix cần kiểm guard owner/tenant và regression test A→A, B→A, C/T2→A. **Không nhân ba risk cases chỉ vì ba công cụ**.

### 11.6. Tình huống E — Có exception nhưng không đúng scope

~~~text
Risk: SEC-142 HIGH
Approval: reports-api/staging through 31/12
Release target: production
Run status: static and DAST health PASS
~~~

**HOLD_SECURITY / EXCEPTION_SCOPE_MISMATCH** nếu lỗ hổng còn tồn tại ở production. Không hợp thức hóa production bằng approval của staging. Cần xử lý issue hoặc risk review đúng scope/thẩm quyền.

### 11.7. Tình huống F — Build mismatch

~~~text
Semgrep and CodeQL source SHA: c150
Staging deployment source SHA: c140
ZAP target: staging c140
Canonical finding on c150: no matching alert
~~~

**HOLD_EVIDENCE / BUILD_MISMATCH**. Không đóng finding c150 chỉ vì ZAP c140 không thấy. Ghép đúng artifact, deploy và rerun, kiểm code diff nếu cần.

### 11.8. Tình huống G — Quality gate in HOLD nhưng release vẫn chạy

~~~text
gate-decision.json: HOLD_SECURITY
CI job final exit: 0
deployment job condition: always
production promotion: started
~~~

Đây là **cổng kiểm soát thất bại ở tầng enforce**. Cần cấu hình nonzero exit/required checks/protected environment và kiểm trạng thái gắn với đúng artifact digest. Không chỉ sửa dashboard màu đỏ.

### 11.9. Tình huống H — Retest làm alert biến mất nhưng route không được kiểm

~~~text
Original ZAP alert: missing protective header on /api/reports/RPT-A
Follow-up run:
  requests only /login
  report has no header alert
~~~

Không có bằng chứng fix. Kết luận đúng là **NOT_RETESTED / INCONCLUSIVE**, vì endpoint/response cần kiểm chưa xuất hiện. Dùng seed hợp lệ và verified session để retest, ghi route/revision trước và sau.

## 12. Quy trình thực hành từ thiết kế đến kiểm chứng

Mỗi bước trong lab phải có đầu vào, bằng chứng và trạng thái rõ ràng; không xem việc chỉ chạy lệnh scanner là hoàn thành cổng kiểm soát.

### 12.1. Bước 0 — Xác nhận scope và owner

| Thuộc tính | Lab giả định |
|---|---|
| Repository / source SHA | reports-service / c120-example |
| Staging | https://reports.staging.example.test |
| Allowed methods | GET trên routes test đã duyệt |
| Actors / data | MEMBER_A, MEMBER_B, MEMBER_C; RPT-A/B/C |
| Scanners | Semgrep, CodeQL, ZAP passive/baseline |
| Owner | team-reports; security-reviewer |
| Stop conditions | 429, 5xx, lockout, sai principal, ngoài scope |
| Gate policy | Required stages + coverage + severity/exception review |

**Không thử nghiệm ngoài môi trường được phê duyệt.** Người học có thể mô phỏng toàn bộ bài bằng JSON fixtures và pseudo-workflow, không gửi request mạng.

### 12.2. Bước 1 — Lập inventory kiểm thử

Giả sử có 6 lớp operation cần kiểm cho mỗi user A/B, tức **12 actor–operation pairs bắt buộc**:

~~~text
GET /api/me                 identity control
GET /api/reports            list control
GET /api/reports/RPT-A      detail/owner control
GET /api/reports/RPT-B      detail/non-owner control
GET /api/reports/RPT-C      cross-tenant control
GET /health/ready           readiness control
~~~

Mỗi cặp phải có **principal, object, expected response, fixture state**. Không gộp positive và negative controls chỉ vì cùng URL. Nếu B không đăng nhập, ca B GET RPT-A không thể kết luận owner guard đã được kiểm.

### 12.3. Bước 2 — Nhận diện một mẫu Java cần review

~~~java
// Cấu hình đáng nghi minh họa; không tự gọi là lỗ hổng đã xác nhận.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .anyRequest().authenticated()
);
~~~

Semgrep rule từ mục 4 có thể đề nghị review lời gọi permitAll rộng. CodeQL/query review có thể gợi ý đường request ID đến repository khi phù hợp. Cần đọc **filter-chain order, method security, controller/service owner guard, actual endpoint policy** trước khi triage. Một cách tiếp cận giảm bề mặt mở:

~~~java
// Chỉ minh họa phần route policy, không phải cấu hình hoàn chỉnh.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/health/ready").permitAll()
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll()
);
~~~

**authenticated() vẫn chưa kiểm ownership/tenant**. Giải pháp đầy đủ cần guard ở tầng thích hợp và regression tests A→A, B→A, C/T2→A.

### 12.4. Bước 3 — Thu artifact SAST

Kết quả mong đợi từ runner/quy trình mô phỏng:

~~~text
Semgrep:
  source=c120; files 120/120; execution COMPLETE
  report valid; findings=2; rule profile reviewed
CodeQL:
  source=c120; database and analysis COMPLETE
  SARIF parse valid; findings=1; query suite reviewed
~~~

**Chỉ những trường được xác thực từ CI mới được dùng trong gate**. Một file JSON chứa dòng khẳng định COMPLETE nhưng không có run attestation **không đủ**. Nếu Semgrep thực tế quét 0 file hoặc CodeQL DB fail, stage health phải HOLD ngay cả khi report results rỗng.

### 12.5. Bước 4 — Deploy đúng artifact và chuẩn bị fixture

Ghi **source SHA, image digest, deployed SHA** từ các bước trusted. Nếu mismatch, dừng trước DAST. Tạo RPT-A owner A/T1, RPT-B owner B/T1 và RPT-C owner C/T2 trong test ring; mỗi run có namespace và kế hoạch cleanup riêng.

~~~text
Deploy checks:
  source_sha == c120-example
  deployed_sha == c120-example
  approved environment == staging

Fixtures:
  RPT-A: MEMBER_A/T1/READY
  RPT-B: MEMBER_B/T1/READY
  RPT-C: MEMBER_C/T2/READY
~~~

Không dùng ID thật từ production chỉ vì fixture bị mất. Nếu dữ liệu không đạt preflight, ghi **FAIL_FIXTURE**, không tính positive coverage của detail endpoint.

### 12.6. Bước 5 — Verify login và test API read-only

Thực hiện theo flow đã được owner phê duyệt:

~~~text
Login MEMBER_A -> verify /api/me == MEMBER_A
A GET RPT-A -> expected 200 JSON + owner A
Login MEMBER_B in separate state -> verify /api/me == MEMBER_B
B GET RPT-B -> expected 200 JSON + owner B
B GET RPT-A -> expected no A data (authorization negative)
Login MEMBER_C -> verify /api/me == MEMBER_C / tenant T2
C GET RPT-A -> expected no T1 data
Verify identities after the batch
~~~

Response mẫu cho positive:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"RPT-A","owner":"MEMBER_A","tenant":"T1"}
~~~

Trong report chia sẻ không lưu raw bearer/cookie; dùng **label user test** và secured evidence reference. Nếu MEMBER_B vô tình mang token của A, dừng và ghi **IDENTITY_MISMATCH**; không xem request đó là phép thử BOLA hợp lệ.

### 12.7. Bước 6 — ZAP quan sát traffic và thu findings

ZAP có thể phân tích những request/response thật qua proxy hoặc chạy baseline/spider được phép. Với bài thực hành, ưu tiên passive hoặc read-only fixtures; không bật active scan trên các route mutation, IdP, thanh toán hoặc dữ liệu thật. Kết quả bổ sung vào:

~~~text
zap.json:
  alert ID, risk, confidence, URI, evidence reference
zap-health.json:
  target SHA, Context/host, auth state, route pairs
  out-of-scope count, report validity, scan completion
~~~

Một request DAST trả 200 HTML là SPA/login shell thay vì JSON endpoint phải bị loại khỏi **verified API coverage**. Một HTTP 403 có thể do WAF/CSRF nên cần xem nguồn trả response, không tự kết luận business authorization đã đúng.

### 12.8. Bước 7 — Correlate findings và đánh giá gate

~~~text
Semgrep: COMPLETE, 2 candidate alerts
CodeQL: COMPLETE, 1 candidate alert
ZAP: COMPLETE, private coverage 12/12, 3 passive alerts
Canonical issue SEC-142: CONFIRMED HIGH, still open
Approved exception: NONE
Expected: HOLD_SECURITY
~~~

Nếu cả Semgrep, CodeQL và API test đều liên quan **một owner guard lỗi**, có thể gộp thành một canonical issue sau review mà vẫn giữ ba nguồn evidence. Không mặc định 2 + 1 + 3 alerts là **6 vulnerabilities**.

### 12.9. Bước 8 — Test gate và cleanup

Thử **xóa CodeQL stage**, đổi **identity_ok=false**, đổi **deployed_sha**, thêm exception đúng scope và đặt **valid_until quá khứ**. Lưu mỗi kết quả theo **reason code, decision, exit status, blocked promotion**. Kết thúc luôn phải cleanup fixtures, revoke sessions phù hợp, ghi kết quả và xử lý ngay nếu phát sinh side effects.

**Bài thực hành chưa đạt** nếu evaluator tính HOLD nhưng required CI check vẫn xanh hoặc deployment job vẫn chạy. Phải kiểm tầng enforcement, không chỉ thuật toán.

## 13. Bộ bài tập tự thực hành

### 13.1. Dữ liệu chung cho bài tập

Giả sử một release staging giả lập trên **reports.staging.example.test**, bản **c120** có:

~~~text
Required stages: build, unit tests, Semgrep, CodeQL, ZAP
Semgrep source expected: 120 Java files
CodeQL language: Java
DAST coverage required: 12 actor-route pairs
Target user fixtures: A/T1/RPT-A, B/T1/RPT-B, C/T2/RPT-C
Release blocker: unresolved CONFIRMED HIGH/CRITICAL
Exception: chỉ HIGH, approved đúng scope và chưa hết hạn
CRITICAL: không được exception theo policy giả lập
As-of: 2026-12-08T00:00:00+07:00
~~~

Phần này có thể làm **hoàn toàn bằng dữ liệu giả**, không cần chạy công cụ hoặc truy cập mạng. Hãy ghi **scan-health decision, security decision, next action** cho mỗi case.

### 13.2. Nhiệm vụ A — Chọn thứ tự các job

Bạn nhận được các hoạt động sau (đang bị xáo trộn):

~~~text
Release gate
Semgrep scan
Provision test users
Build with source SHA
CodeQL analyze
Deploy staging image
ZAP passive + guided authorization tests
PR gate
Cleanup fixtures
Publish evidence and remediation issue
~~~

Hãy đặt chúng vào **workflow PR** và **workflow trusted staging**, chỉ rõ job nào chạy song song, job nào bắt buộc có secret và điều kiện nào phải có trước khi chạy ZAP.

### 13.3. Nhiệm vụ B — Phân biệt scanner failure và finding

Cho bốn trường hợp:

1. Semgrep CLI không tìm được rule file, exit nonzero, không có report.
2. Semgrep chạy thành công, 120/120 source files, có hai warnings cần review.
3. CodeQL database creation fail, nhưng một file SARIF rỗng cũ vẫn có trên artifact store.
4. CodeQL chạy đúng source SHA, query suite, report parse hợp lệ và zero results.

Với mỗi trường hợp, xác định **HOLD_EVIDENCE**, **NEEDS_REVIEW/HOLD_SECURITY** hay **PASS stage health**. Trường hợp nào chỉ có thể kết luận sau triage?

### 13.4. Nhiệm vụ C — Tính coverage DAST

~~~text
Expected actor-route pairs: 12
Verified pairs under correct principal: 8
Pairs sent after MEMBER_B token expired: 3
Pairs never attempted: 1
ZAP alerts: 0
~~~

Tính tỷ lệ valid coverage; có được tính ba request sau expiry vào tử số không? Nếu required coverage là **100%**, kết quả gate nào phù hợp? Vì sao 0 alerts không đủ để PASS?

### 13.5. Nhiệm vụ D — Nhận diện đúng BOLA

~~~text
Test A:
  MEMBER_A verified; GET RPT-A -> 200 + data A
Test B:
  MEMBER_B verified; GET RPT-B -> 200 + data B
Test C:
  MEMBER_B verified; GET RPT-A -> 200 + data A
Policy:
  RPT-A owner A, no sharing grant to B
~~~

Đây là alert tĩnh, ứng viên hay finding runtime có bằng chứng mạnh? Muốn xác nhận cuối cùng còn cần kiểm điều gì? Đề xuất regression cases sau fix.

### 13.6. Nhiệm vụ E — Dedup ba công cụ

Semgrep phát 2 alerts, CodeQL phát 3, ZAP/API tests phát 2. Qua triage:

~~~text
Four alerts relate to one BOLA root cause R1.
Two alerts relate to one insecure config root cause R2.
One alert is confirmed false positive.
~~~

Tính **scanner alert count**, **canonical confirmed risks**, và **risk exception cases** nếu chỉ R1 được phê duyệt tạm thời với scope staging. Có được chuyển approval R1 sang R2 hay production không?

### 13.7. Nhiệm vụ F — Thử logic gate từ JSON fixture

Với gate-input ở mục 8:

1. Chạy tư duy với SEC-142 HIGH confirmed, không có exception.
2. Xóa finding khỏi mảng và giữ stage health/coverage đạt.
3. Giữ finding nhưng thêm exception HIGH đúng asset/env, người duyệt, mitigation, hạn 31/12.
4. Đổi exception valid_until sang 07/12.
5. Đổi finding severity sang CRITICAL, giữ exception.
6. Đổi valid_actor_route_pairs sang 0 mà bỏ mọi findings.

Ghi **decision và exit code** từ reference evaluator cho cả sáu ca. Vì sao trường hợp 6 không thể PASS?

### 13.8. Nhiệm vụ G — Phân ranh giới trust của PR

Một nhóm muốn chạy job từ PR fork có thể sửa file build.gradle và scripts, sau đó inject secret ZAP account vào biến môi trường cùng job. Tài khoản ZAP có quyền tới staging.

Hãy nêu **ít nhất ba nguy cơ** và đề xuất cách chia workflow để người ngoài không thể lấy secret, thay rule/gate policy hoặc tự phát traffic sang host khác.

### 13.9. Nhiệm vụ H — Báo cáo không chứng minh scan

~~~text
Semgrep stage: COMPLETE but scanned_files=0 of 120
CodeQL stage: COMPLETE, correct SHA and report
ZAP stage: COMPLETE, 0 alerts
ZAP positive /api/me: 302 redirect to login
Private route coverage: 0/12
~~~

Chọn đúng **scan-health status**, điều được phép báo và bước kế tiếp. Có được gọi release là “đã quét SAST/DAST không phát hiện lỗ hổng” không?

### 13.10. Nhiệm vụ I — Source/build mismatch

~~~text
Semgrep/CodeQL analyzed: source c150
Artifact labeled: reports-api:c150
Trusted deploy attestation: running c140
ZAP report target: staging c140
Risk SEC-150 appears only in c150 source
~~~

Đề xuất decision, danh sách evidence cần bổ sung và cách rerun. Vì sao không dùng ZAP report c140 để đóng SEC-150?

### 13.11. Nhiệm vụ J — Exception hết hạn và exception sai scope

Giả sử SEC-142 là confirmed HIGH:

| Trường hợp | Approval |
|---|---|
| J1 | reports-api/staging, hết hiệu lực ngày 07/12 |
| J2 | reports-api/production, hết hiệu lực ngày 31/12 |
| J3 | reports-api/staging, hết hiệu lực ngày 31/12 nhưng thiếu approved_by |
| J4 | reports-api/staging, được duyệt tới 31/12, mitigations verified |
| J5 | Tương tự J4 nhưng severity đã tăng thành CRITICAL |

Với report date 08/12 và target staging, điều kiện nào có thể cho HIGH đi qua gate demo? Vì sao các case còn lại phải HOLD? Gia hạn đang REQUESTED có tính là APPROVED không?

### 13.12. Nhiệm vụ K — Chặn phát hành thật sự

Gate script in:

~~~text
decision=HOLD_SECURITY
reason=HIGH_UNACCEPTED:SEC-142
exit_status=0
required CI check=success
deployment job=started
~~~

Hãy xác định **lỗi ở tầng nào**, sửa điều kiện nào và đề xuất một **integration test** chứng minh deploy thực sự bị ngăn khi gate HOLD.

### 13.13. Nhiệm vụ L — Bảo vệ report và dữ liệu phiên

Trong raw ZAP session xuất hiện:

~~~http
Authorization: Bearer <LAB_ACCESS_TOKEN>
Cookie: sid=<LAB_SESSION>
X-CSRF-Token: <LAB_NONCE>
~~~

Hãy thiết kế cách **redact, lưu artifact, giới hạn quyền, retention, revoke khi nghi lộ**. Những trường provenance nào vẫn cần giữ để security reviewer có thể tái hiện vấn đề mà không cần token gốc?

### 13.14. Nhiệm vụ M — So sánh chỉ số CI đúng mẫu số

Hai run:

~~~text
Run A: 16 actor-route pairs expected; 16 valid; 2 scanner alerts.
Run B: 16 actor-route pairs expected; 4 valid; 0 scanner alerts.
~~~

Tính valid coverage từng run. Có thể kết luận B an toàn hơn A vì 0 alerts? Nếu B được chạy trên release artifact khác, cần ghi thêm metadata gì?

### 13.15. Nhiệm vụ N — Vẽ một pipeline kết thúc không thành công

Từ một sequence giả:

~~~text
SAST PASS -> Build PASS -> Deploy staging PASS
Fixture preflight PASS -> ZAP BLOCKED_AUTH -> Release HOLD
Cleanup FAIL
~~~

Hãy nêu **hai lỗi độc lập** phải ghi vào decision/report, chủ thể cần xử lý và liệu có thể cho release tiếp tục không nếu ZAP sau đó được chạy lại thành công nhưng cleanup vẫn chưa giải quyết.

## 14. Đáp án và hướng dẫn tự đối chiếu

### 14.1. Đáp án A — Thứ tự job

Một workflow hợp lý:

~~~text
PR path (low privilege):
  Checkout trusted context for tooling
  -> Build/unit tests, Semgrep SAST, CodeQL SAST
  -> Aggregate scan-health + canonical findings
  -> Required PR gate

Trusted release path:
  Approved artifact and deployment permissions
  -> Deploy exact artifact to staging
  -> Provision fixtures / verify environment and identities
  -> Approved ZAP passive/guided authz tests
  -> DAST scan-health, coverage and findings
  -> Release gate with exceptions checked
  -> Cleanup/revoke always
~~~

SAST jobs có thể **chạy song song** nếu không phụ thuộc build output; CodeQL Java mode cần tích hợp build capture phù hợp. Staging secrets chỉ ở trusted workflow sau approval, không đưa vào untrusted PR. **ZAP không chạy trước khi environment, fixture và positive auth controls đạt.**

### 14.2. Đáp án B — Scanner stage và finding

1. Rule file thiếu → **HOLD_EVIDENCE**; Semgrep chưa quét đúng.
2. Scan 120/120 và hai warnings → **stage health PASS**; findings vẫn **NEEDS_REVIEW**. Gate cuối theo severity/policy sau triage, không tự gán exploitability.
3. CodeQL database fail, SARIF cũ → **HOLD_EVIDENCE**; report không gắn đúng run, không hợp lệ để làm bằng chứng.
4. CodeQL report hợp lệ, source đúng và 0 result → **stage health PASS**; không chứng minh code hoàn toàn an toàn, nhưng không có result theo query suite/scope đã chạy.

### 14.3. Đáp án C — Coverage DAST

\[
\text{Valid coverage}=\frac{8}{12}\times100\%\approx66{,}7\%
\]

Ba cặp request sau token expiry **không được tính**; một cặp chưa chạy cũng không đạt. Required 12/12 nên **HOLD_EVIDENCE / PARTIAL_DAST_COVERAGE**, dù ZAP 0 alerts. Sửa session, xác minh đúng principal và rerun những ca thiếu trong scope.

### 14.4. Đáp án D — Finding BOLA

Test A/B dương cho biết fixtures và identities hoạt động. Test C trả dữ liệu A cho B **trái policy**, nên đây là **bằng chứng runtime mạnh về khả năng BOLA**, không chỉ một cảnh báo mã tĩnh.

Trước khi chốt CONFIRMED cần kiểm **identity B chưa bị đổi, response không do cache lẫn, RPT-A đúng owner, không có sharing grant, deployment và policy đúng**. Sau sửa cần regression A→A allow, B→B allow, B→A deny, C/T2→A deny, anonymous→A không lộ data.

### 14.5. Đáp án E — Alerts và canonical issues

Tổng alerts = **2 + 3 + 2 = 7**. Sau triage có **2 confirmed canonical risks** (R1, R2), còn 1 false positive. Nếu chỉ R1 có acceptance thì có **1 approved exception case**; acceptance này chỉ áp dụng cho **R1/staging** theo phạm vi, không tự cho R2 hoặc production đi qua.

### 14.6. Đáp án F — Gate reference evaluator

| Case | Decision | Exit |
|---|---|---:|
| F1 Confirmed HIGH, không exception | **HOLD_SECURITY** | 1 |
| F2 Findings rỗng, tất cả required checks đạt | **PASS** | 0 |
| F3 HIGH có approved exception còn hạn, đúng scope | **PASS** theo demo | 0 |
| F4 Exception đã hết hạn | **HOLD_SECURITY** | 1 |
| F5 Confirmed CRITICAL dù exception có hạn | **HOLD_SECURITY** | 1 |
| F6 Zero valid DAST coverage dù 0 findings | **HOLD_EVIDENCE** | 2 |

**F6 không thể PASS** vì không có bằng chứng những private actor–route pairs đã được kiểm. Không có alert quan sát được khác với không tồn tại lỗ hổng.

### 14.7. Đáp án G — Trust boundary

Nguy cơ khi job PR fork có secret:

- Build scripts, unit tests hoặc dependency hooks do attacker sửa có thể **đọc và gửi secret** ra ngoài.
- PR có thể sửa **Semgrep rules, CodeQL suite, gate policy** và tạo report giả để vượt checks.
- DAST credential bị dùng để gửi request ngoài test plan, gây side effect hoặc thu thập dữ liệu không thuộc phạm vi.
- Nếu runner/network rộng, mã PR có thể tiếp cận nhiều service nội bộ hơn cần thiết.

Cách thiết kế: dùng **runner PR quyền thấp**, không có DAST secrets; protected branch/trusted workflow riêng để deploy bản đã review và xác minh provenance; test account quyền tối thiểu, network allowlist; gate evaluator và policy thuộc trusted context, không thực thi workflow/commands từ untrusted report. Cần review các cấu hình tương tự pull_request_target trước khi dùng.

### 14.8. Đáp án H — Scanner xanh giả

Semgrep **0/120 source files** và ZAP **0/12 private coverage, login 302**: **HOLD_EVIDENCE** với ít nhất hai reasons **ZERO_SAST_COVERAGE, BLOCKED_AUTH**. CodeQL khỏe không bù hai required stages lỗi. Báo **unverified security assurance**, sửa config source include và auth/session, rerun; không viết “không có lỗ hổng”.

### 14.9. Đáp án I — Mismatch

**HOLD_EVIDENCE / BUILD_MISMATCH** vì source c150 không phải runtime c140. Cần lấy trusted source/build SHA và image digest, xác nhận app đang chạy, deploy c150 vào staging được duyệt, chạy lại ZAP positive controls và test liên quan. ZAP trên c140 không cho phép kết luận về finding SEC-150 của c150.

### 14.10. Đáp án J — Exceptions

| Trường hợp | Kết quả demo | Lý do |
|---|---|---|
| J1 | **HOLD_SECURITY** | Approval hết hạn |
| J2 | **HOLD_SECURITY** | Scope production không bao phủ staging |
| J3 | **HOLD_SECURITY** | Thiếu người phê duyệt hợp lệ |
| J4 | **PASS theo policy HIGH demo** | Đúng scope, hạn, mitigation, approval |
| J5 | **HOLD_SECURITY** | CRITICAL không đủ điều kiện ngoại lệ |

Một request gia hạn **chưa được duyệt** không được tính là approved. Trong production, J4 còn phải kiểm các điều kiện ngoài mô hình minh họa, như provenance của approval và quyết định release của owner.

### 14.11. Đáp án K — Gate propagation

Gate đã tính HOLD nhưng **exit 0, required check success** nên deploy vẫn chạy: lỗi ở **tầng enforcement/integration**, không phải chỉ thiếu một nhãn cảnh báo. Cần status check/exit code nonzero phù hợp, branch protection và dependency gate đúng artifact. Integration test: đưa fixture **confirmed HIGH không exception**, xác nhận required check đỏ và **không có deployment/provenance promotion event**.

### 14.12. Đáp án L — Secrets và report

- Redact **Authorization, Cookie, Set-Cookie, refresh token, CSRF nonce, personal data** khỏi bản chia sẻ.
- Raw ZAP session/HAR chỉ để ở kho hạn chế quyền nếu thật sự cần, có audit và retention; không commit source hay upload public.
- Secret của test account phải lấy từ secret manager với quyền tối thiểu, rotate/revoke khi nghi lộ.
- Giữ metadata hữu ích: **method, route template, test principal label, tenant fixture, expected/observed status/schema, source SHA, deployed digest, time, tool/rule version và evidence reference**.
- Không xóa hết evidence đến mức security reviewer không thể xác minh finding.

### 14.13. Đáp án M — So sánh coverage

Run A: **16/16 = 100%** valid actor–route coverage; Run B: **4/16 = 25%**. Không được gọi Run B an toàn hơn chỉ vì có 0 alerts; B thiếu phần lớn yêu cầu kiểm thử. Muốn so hai build cần ghi **source/deploy SHA, scanner/rule versions, fixture identity, user/route scope, environment và scan time**.

### 14.14. Đáp án N — Hai lỗi độc lập

**ZAP BLOCKED_AUTH** làm DAST không đủ assurance; **CLEANUP_FAILED** nghĩa test data/tài khoản chưa được dọn theo chính sách. Security/test owner xử lý session/fixtures, platform/environment owner xử lý cleanup và hậu quả. Nếu sau đó DAST PASS nhưng cleanup vẫn FAIL, **không tự mở release** nếu cleanup là required control; cần cleanup hoàn tất hoặc quyết định ngoại lệ vận hành có thẩm quyền.

### 14.15. Tiêu chí tự chấm

Người học hoàn thành khi:

- Tự phân loại đúng **scan-health failure, finding blocker và exception**.
- Tính **8/12 = 66,7%**, **16/16 = 100%**, **4/16 = 25%** và giải thích đúng mẫu số.
- Không xem 401 do hết auth là negative BOLA PASS.
- Biết một root cause có thể liên quan nhiều alerts từ nhiều tool.
- Biết exception HIGH theo demo không cho phép bỏ qua CRITICAL hoặc production.
- Chỉ cho release khi **required checks trên đúng artifact** đã đạt và không còn blocker.
- Chứng minh branch/environment protection thực sự ngăn promotion.
- Đưa ra kế hoạch dọn fixture và bảo vệ secrets ngay cả khi kiểm thử thất bại.

## 15. Checklist triển khai và nghiệm thu quality gate

### A. Kiểm soát nguồn, artifact và quyền CI

- [ ] Mỗi job công bố source SHA và tool/rule profile có version.
- [ ] Build artifact có digest; deployment attestation đúng digest sẽ kiểm.
- [ ] PR từ fork chạy trong runner quyền thấp, **không nhận staging/production credentials**.
- [ ] Policy, scanner config và evaluator quan trọng được security/repository owner bảo vệ.
- [ ] Required check không thể bị bỏ qua bằng cách xóa tên job hoặc sửa script trong PR chưa duyệt.
- [ ] Promotion/merge áp dụng trạng thái gate trên **đúng artifact**, không chỉ in status trong log.
- [ ] Có đường xử lý ngoại lệ phê duyệt có audit, không self-approve và không wildcard.
- [ ] Dependencies/build scripts từ nguồn chưa tin cậy không chạy trong job giữ secrets quyền cao.

### B. Semgrep

- [ ] Semgrep version đã pin, ruleset được review, đúng directory include/exclude.
- [ ] Tool thực thi thành công, JSON report parse hợp lệ.
- [ ] Có bằng chứng source files expected/inspected; không chấp nhận zero coverage.
- [ ] Cảnh báo được review theo source/flow; không gán exploitability chỉ từ pattern match.
- [ ] Test rules có **positive và negative code samples** phù hợp dự án.
- [ ] Suppression/ignore có lý do và review, không tự thay approval.
- [ ] New findings được so với baseline cùng phạm vi và method version.

### C. CodeQL

- [ ] Database extraction/build cho đúng ngôn ngữ và commit, không lỗi âm thầm.
- [ ] Query pack/suite và CodeQL version đã pin/duyệt.
- [ ] SARIF parse hợp lệ, có run/tool metadata và expected scope.
- [ ] Missing database hoặc missing analysis tạo **HOLD_EVIDENCE**, không zero findings.
- [ ] Flow alerts được triage với code guard/policy, không đóng chỉ vì scanner khác không thấy.
- [ ] CodeQL job không tự chuyển trạng thái PASS khi không có output mới.

### D. ZAP/DAST

- [ ] Test ring có approval, host/route/method, time/rate/concurrency budget.
- [ ] DAST không dùng production customer data hoặc real user credentials.
- [ ] Context/allowlist được kiểm bằng **actual requests**, không chỉ cấu hình URL.
- [ ] Authentication đúng user; positive control A GET A, B GET B đạt.
- [ ] Negative owner/tenant tests có actor authenticated đúng trước khi đánh giá.
- [ ] Private coverage tính theo **actor–route** hợp lệ, không chỉ URLs trong site tree.
- [ ] HTTP 200 login HTML, 302 login, 401 expired không được tính là API positive.
- [ ] 403 do WAF/CSRF không tự chứng minh owner/tenant guard.
- [ ] Passive/baseline traffic được kiểm soát; active scan chỉ khi được duyệt riêng.
- [ ] ZAP report, auth health, target SHA và coverage đều hiện diện.
- [ ] Session loss, 429/503, out-of-scope traffic hoặc identity mismatch làm scan dừng/không đạt.

### E. Finding, exception và policy gate

- [ ] Có canonical finding ID và nguồn Semgrep/CodeQL/ZAP tương ứng.
- [ ] Severity/triage status được xác minh, không chỉ scanner label.
- [ ] **CONFIRMED, NEEDS_REVIEW, FALSE_POSITIVE, DUPLICATE, CLOSED_VERIFIED** có quy tắc xử lý.
- [ ] PR fix merged khác với việc đã deploy và verified.
- [ ] Exception có đúng finding ID, asset, environment, approved_by, expiry và mitigation.
- [ ] Exception hết hạn, revoked hoặc sai scope không được auto-pass.
- [ ] Rủi ro không đủ điều kiện exception theo policy vẫn phải BLOCK.
- [ ] Scan/data health fail không được chữa bằng ngoại lệ cho finding.
- [ ] Gate có ít nhất các status PASS, HOLD_EVIDENCE và HOLD_SECURITY, kèm reason codes.
- [ ] Denominator coverage thiếu hoặc data không hợp lệ tạo DATA_INCOMPLETE, không trả 0% “an toàn”.

### F. Vận hành và đo hiệu quả

- [ ] CI gate test G01–G14 đã bao phủ các tình huống thành công/thất bại cốt lõi.
- [ ] Một integration test chứng minh **HOLD → không promote/merge**, dù job khác PASS.
- [ ] Tool failure được retry có giới hạn, không fail-open hoặc chặn bảo vệ production.
- [ ] Raw traffic/artifacts có secrets được phân quyền, redact và retention.
- [ ] Có cleanup/revoke fixtures ngay cả khi workflow fail, và kiểm tra cleanup result.
- [ ] Report chỉ rõ build SHA, tool profile, scope, sample size, verified coverage và gaps.
- [ ] Các quyết định override/exception có authorized approver và audit.
- [ ] Theo dõi số findings đã **verified remediated**, không chỉ số alerts giảm.

## 16. Bảng quyết định nhanh của một pipeline

| Quan sát | Status đúng | Không được suy |
|---|---|---|
| Semgrep báo 0, source quét 0/120 | HOLD_EVIDENCE | Code an toàn |
| CodeQL không có SARIF mới | HOLD_EVIDENCE | Không có findings |
| ZAP 0 alerts, private coverage 0/12 | HOLD_EVIDENCE | API private an toàn |
| ZAP thấy 302 về /login | BLOCKED_AUTH | Chức năng private được kiểm |
| B verified đọc A trái owner policy | Suspected/confirmed BOLA theo evidence | Một status 200 đã đủ kết luận khi thiếu identity |
| Semgrep/CodeQL cùng root cause | Dedup + giữ source references | Hai alert nghĩa là hai lỗ hổng |
| HIGH confirmed, no approved exception | HOLD_SECURITY | Có thể ignore vì là existing |
| HIGH approved đúng scope nhưng scanner lỗi | HOLD_EVIDENCE | Exception thay thế scanner |
| CRITICAL confirmed và policy cấm exception | HOLD_SECURITY | Approval tùy ý có thể pass |
| Source SHA và staging SHA khác | BUILD_MISMATCH | DAST xác minh cho source khác |
| Fix PR merged, chưa verified | NOT_VERIFIED_CLOSED | Finding đã được sửa theo policy |
| Gate viết HOLD, job exit 0 | ENFORCEMENT_FAILURE | Cổng đã chặn thành công |
| ZAP PASS nhưng cleanup fail | HOLD_OPERATIONS nếu required | Không còn rủi ro vận hành |

## Tổng kết

**Tích hợp SAST/DAST vào pipeline có cổng kiểm soát** không phải là ghép ba công cụ rồi đếm alerts. **Semgrep** cung cấp phát hiện nhanh từ pattern/rules, **CodeQL** hỗ trợ phân tích luồng chương trình và mã, còn **OWASP ZAP** quan sát ứng dụng đang chạy trong phạm vi được cấp phép. Mỗi công cụ có những giới hạn và preconditions khác nhau; cần **stage contract, scan-health, phạm vi, đúng artifact và bằng chứng đủ** để dùng kết quả.

Trong bài lab, pipeline tách **PR checks quyền thấp** khỏi **staging scan có test secrets**, khởi tạo dữ liệu giả, xác minh identity và negative authorization controls, chuẩn hóa findings rồi đánh giá qua **quality gate có chính sách và exception được phê duyệt**. Một report không alert khi Semgrep quét 0 file, CodeQL thiếu database hoặc ZAP chỉ nhìn login page phải dẫn tới **HOLD_EVIDENCE**, không phải PASS. Một **HIGH/CRITICAL confirmed không được xử lý hợp lệ** phải được quản lý bằng **HOLD_SECURITY**, theo mức rủi ro và chính sách rõ ràng.

Gate chỉ có giá trị khi **kết quả thật sự ngăn merge hoặc promotion đúng artifact**. Do vậy bài thực hành yêu cầu kiểm thử chính evaluator, trust boundary, branch protection, cleanup, bảo mật secrets và cách đọc các trường hợp xanh giả. Mục tiêu cuối cùng là **phát hiện sớm, xác minh có căn cứ và ngăn đưa rủi ro vượt chính sách vào bản phát hành**, chứ không phải làm dashboard của scanner luôn xanh.
