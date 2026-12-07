# Tiếp nhận, phân công và xác nhận phát hiện bảo mật

Một pipeline DevSecOps có thể tạo hàng trăm cảnh báo từ **Semgrep, CodeQL, OWASP ZAP**, dependency scanner, kiểm thử thủ công và hệ thống vận hành. Nhưng **một cảnh báo không đồng nghĩa một lỗ hổng đã được xác nhận**. Nếu ba công cụ cùng chỉ ra một đường SQL không an toàn, đó có thể là một nguyên nhân với ba bằng chứng, không nhất thiết là ba việc sửa. Ngược lại, nếu scanner phát hiện ba nơi sử dụng cùng một hàm nguy hiểm nhưng mỗi nơi có điều kiện khai thác và team sở hữu khác nhau, việc gộp cả ba vào một ticket có thể làm mất dấu rủi ro.

Chủ đề **“Tiếp nhận, phân công và xác nhận phát hiện bảo mật”** là bước nối các tín hiệu kỹ thuật với hành động có trách nhiệm: **tiếp nhận đúng nguồn và phiên bản, chuẩn hóa, loại trùng, xác minh bằng chứng, gắn owner, phân loại rủi ro, sửa, tái kiểm và đóng hồ sơ**. Thiếu một bước, tổ chức dễ gặp backlog không người nhận, cảnh báo sai làm quá tải nhóm phát triển, hoặc lỗ hổng thật bị đóng vì scanner không còn báo sau một lần chạy lỗi.

Bài thuộc chương **Phân loại và ưu tiên** trong mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun giúp người học phân biệt **SAST** (phân tích bảo mật tĩnh) và **DAST** (kiểm thử động ứng dụng đang chạy), lựa chọn phương pháp tìm lỗ hổng trong mã nguồn lẫn runtime, đọc và xác minh kết quả, xử lý false positive và tích hợp kiểm tra vào CI/CD bằng **Semgrep, CodeQL, ZAP**. Bài này tập trung toàn bộ **workflow finding triage**, không chỉ là cách gán điểm severity.

**Mục tiêu học tập:** Sau khi hoàn thành, bạn có thể thiết kế kênh tiếp nhận findings từ nhiều scanner; ghi metadata/evidence có thể truy nguyên; xác định instance và nguyên nhân chung; phân công một owner chịu trách nhiệm và đường escalation; đọc source/sink/guard và bằng chứng runtime; phân biệt **confirmed, false positive, duplicate, inconclusive, accepted risk**; đánh giá CVSS/CWE/CVE/EPSS/KEV đúng phạm vi; quản lý việc sửa, deploy, retest và quality gate trong CI/CD.

> **Nguyên tắc an toàn:** Chỉ xác minh trên repository, build, endpoint, tenant, tài khoản và dữ liệu giả được cấp phép. Không dò tài nguyên khách hàng thật, tự khai thác production, mở scope của ZAP hoặc gửi payload tới máy chủ ngoài quyền để làm đẹp báo cáo. Nếu nghi có dữ liệu thật bị xâm phạm hoặc đang có hành vi tấn công, kích hoạt **incident response**; không coi đó đơn thuần là một ticket backlog.

## 1. Phân biệt alert, finding, vulnerability và ticket

| Khái niệm | Vai trò trong quy trình | Ví dụ | Không được suy ra |
|---|---|---|---|
| **Raw alert** | Kết quả chưa kiểm từ công cụ | Semgrep báo concatenated SQL | SQL injection đã được xác nhận |
| **Finding candidate** | Alert đã được tiếp nhận, có metadata | SEC-TRI-001, vị trí code | Tác động đã được xác minh |
| **Confirmed vulnerability** | Điểm yếu có đủ bằng chứng theo policy | Untrusted input đi đến raw SQL sink không có guard hợp lệ | Đã có người tấn công thực tế |
| **Observation** | Hành vi trực tiếp quan sát | ZAP thấy HTTP 500 | 500 tự là lỗ hổng |
| **Issue/ticket** | Đơn vị theo dõi người nhận, việc làm, deadline | APPSEC-128 | Đã sửa hoặc kiểm xong |
| **False positive** | Tool/suy luận không đúng về lỗ hổng ở ngữ cảnh đã xét | Rule báo XSS nhưng output encoding đúng context | Mọi route khác đều an toàn |
| **Duplicate** | Bản ghi khác đã phản ánh cùng vulnerability instance | CodeQL và Semgrep trỏ tới cùng SQL sink | Được phép xóa evidence nguồn |
| **Incident** | Dấu hiệu hoặc sự kiện xâm phạm cần ứng cứu | Access log có truy cập trái phép dữ liệu thật | Có thể để chờ sprint sau |

Tool có thể gọi kết quả là **alerts**, **issues** hoặc **findings** theo cách riêng. Trong quy trình này, một **raw alert** chỉ là tín hiệu; một **validated finding** phải có verdict và căn cứ.

### 1.1. Tách ba loại đánh giá

1. **Validity/confidence:** vấn đề được mô tả có thực hay không, bằng chứng chắc đến đâu?
2. **Severity/impact:** nếu xảy ra, ảnh hưởng tới bảo mật và tài sản nào?
3. **Remediation priority:** cần làm gì trước, với hạn và nguồn lực nào, theo bối cảnh tổ chức?

**Confidence không phải severity; severity không đồng nhất priority.** Một finding mức High của scanner có thể là false positive; một khả năng lộ dữ liệu nhiều tenant chưa chứng minh có thể cần xác minh sớm dù confidence thấp.

### 1.2. Không có alert không đồng nghĩa an toàn

Trước khi công nhận một lần scan, phải biết có quét **đúng commit/build, đúng rule set, đủ ngôn ngữ, đủ source paths, đủ role/endpoint, không timeout, không skip và có kết quả parse được** không. Một pipeline trả exit code 0 dù scanner không chạy phải được xem là **scan incomplete**, không phải “0 vulnerabilities”.

## 2. Chu trình tiếp nhận, phân công và xác nhận

~~~mermaid
flowchart TD
    A["Nguồn alert: SAST / DAST / thủ công"] --> B["Intake: source, version, evidence"]
    B --> C{"Scan hợp lệ và metadata đủ?"}
    C -- "Chưa" --> I["NEEDS_INFO hoặc SCAN_INCOMPLETE"]
    C -- "Đủ" --> D["Normalize, correlate, deduplicate"]
    D --> E["Gán owner và security triager"]
    E --> F["Xác minh code + runtime theo scope"]
    F --> G{"Triage verdict?"}
    G -- "Duplicate" --> U["Link canonical ticket"]
    G -- "False positive" --> H["Document reason, bounded suppression"]
    G -- "Confirmed" --> R["Đánh giá tác động, kế hoạch xử lý"]
    G -- "Inconclusive" --> I
    R --> M["Mitigation / code fix / deploy"]
    M --> T["Independent retest + regression"]
    T -- "Chưa đạt" --> R
    T -- "Đạt" --> Z["Close + evidence"]
~~~

**Nên theo dõi hai chiều trạng thái tách biệt:**

- **Verification verdict:** UNREVIEWED, INVESTIGATING, CONFIRMED, FALSE_POSITIVE, DUPLICATE, INCONCLUSIVE, NOT_APPLICABLE.
- **Remediation state:** UNASSIGNED, PLANNED, IN_PROGRESS, TEMPORARILY_MITIGATED, FIX_DEPLOYED, RETEST_PENDING, CLOSED_VERIFIED, REOPENED hoặc RISK_ACCEPTED_WITH_EXPIRY.

Ví dụ **CONFIRMED + RISK_ACCEPTED_WITH_EXPIRY** là một rủi ro được phê duyệt tạm thời, không phải false positive. **FIX_DEPLOYED** chưa có nghĩa test tái kiểm thành công.

### 2.1. Những mốc thời gian phải giữ riêng

~~~text
firstSeenAt         = lần đầu quan sát
lastSeenAt          = quan sát gần nhất
intakeAt            = lúc được đưa vào hệ thống
ownerAssignedAt     = lúc có chủ trách nhiệm
verificationAt      = lúc quyết định validity
priorityDecidedAt   = lúc phê duyệt mức ưu tiên
fixMergedAt         = lúc code được merge
fixDeployedAt       = lúc bản sửa lên đúng môi trường
retestAt            = lúc chạy tái kiểm
closedAt            = lúc hồ sơ đóng có bằng chứng
dueAt               = thời hạn theo chính sách
~~~

Đừng ghi đè **firstSeenAt** mỗi lần scan lại. Nếu cùng finding tái xuất hiện, cần biết **reopenedAt** và khoảng thời gian lỗi từng tồn tại.

## 3. Những nguồn tín hiệu phải được quản lý

| Nguồn | Bằng chứng có sẵn | Điều triager còn phải hỏi |
|---|---|---|
| **Semgrep** | Rule ID, severity, file/line, message, metadata | Pattern có reachable, code được deploy, guard thực sự? |
| **CodeQL** | Query ID, source/sink và path với một số queries | Nhánh chạy được, sanitization, quyền nghiệp vụ? |
| **ZAP** | Alert ID, URL, method, risk/confidence, evidence/HTTP | Đúng session/tenant, dữ liệu riêng, expected vs observed? |
| **SCA** | Dependency version, CVE/advisory, dependency path | Package có trong build đang chạy, điều kiện vulnerability áp dụng? |
| **IaC/container** | Misconfiguration/package/image | Triển khai thực tế, policy và compensating controls? |
| **Security test** | Assertions, fixture, build ID | Có đo đúng side effect và đủ coverage? |
| **Manual/pentest/VDP** | Steps, impact hypothesis, screenshots/log | Có quyền test, đủ scope/version, dữ liệu nhạy cảm đã redact? |
| **Runtime telemetry** | Network/app logs, events, alerts | Là vulnerability hay dấu hiệu security incident? |

**Một finding mới không được copy nguyên mô tả severity do người gửi như sự thật.** Tool output và user-supplied reports là dữ liệu chưa tin cậy, có thể chứa URL, shell command, prompt injection hoặc credential. Không chạy payload/code được gửi kèm, không mở URL ngoài scope hoặc đưa secret lên dịch vụ AI không được phê duyệt.

### 3.1. Vấn đề riêng của Semgrep, CodeQL và ZAP

- Semgrep có thể báo theo syntax, dataflow hoặc rule tùy cấu hình; cùng rule ID không đảm bảo cùng nguyên nhân trong mọi trường hợp.
- CodeQL có thể mô hình hóa đường dữ liệu rất tốt nhưng không mặc định hiểu toàn bộ **authorization, RLS, runtime gateway hoặc feature flags**.
- ZAP cảnh báo dựa trên HTTP; ngay cả khi trả 200, scanner có thể không biết dữ liệu thuộc tenant nào. **ZAP Risk và Confidence là hai thuộc tính riêng**; confidence **Confirmed** trong UI có thể do người dùng/filter thiết lập, không tự là bằng chứng kiểm toán.

## 4. Intake record tối thiểu và bảo vệ evidence

Một finding được nhận nên có:

| Nhóm | Metadata | Mẫu |
|---|---|---|
| Nguồn | tool/version/ruleId/scanRunId | CodeQL, java/sql-injection, ci-001 |
| Asset | repo, service, environment | orders-api, staging |
| Phiên bản | commit, branch, build, deploy ID | abc123-test, build-42 |
| Vị trí | path/line/symbol hoặc URL/method/parameter | OrderService.java:82 |
| Phân loại | weakness candidate/CWE, status | CWE-89 candidate, INVESTIGATING |
| Evidence | code path hoặc HTTP request/response đã redact | trace SAN-001 |
| Context | user role, tenant, feature flag, config | test-user-A, tenant-A |
| Tác động | data class, reachability, business operation | invoice search |
| Ownership | service owner candidate, triager | orders-team, AppSec |
| Audit | firstSeen, decision, reviewer, links | SEC-TRI-001 |

Mẫu cấu trúc minh họa:

~~~yaml
id: SEC-TRI-001
title: "Potential SQL injection in order search"
source:
  tool: CodeQL
  queryId: java/sql-injection
  scanRunId: scan-demo-001
  commit: "abc123-test"
scope:
  service: orders-api
  environment: staging
  asset: OrderSearchService
evidence:
  restrictedRef: "evidence://SEC-TRI-001/redacted"
classification:
  cweCandidate: CWE-89
  verification: INVESTIGATING
  priority: UNDECIDED
ownership:
  coordinatingOwner: orders-team
  securityTriager: appsec-reviewer
~~~

Đây **không phải schema bắt buộc của CodeQL**; chỉ mô tả dữ liệu tối thiểu của hệ thống tracking. Giữ HTTP body/stack traces nhạy cảm ở kho evidence giới hạn quyền; ticket phổ thông chỉ chứa **liên kết được kiểm soát** và marker giả.

### 4.1. Source version không đồng nghĩa runtime version

SAST trên commit **A** và ZAP trên staging build **B** có thể mâu thuẫn vì **chạy khác code**. Production có thể dùng build **C**, còn gateway/config không nằm trong cùng repo. Mỗi quyết định xác minh phải ghi chính xác **phiên bản được kiểm**; không cộng chứng cứ từ nhiều phiên bản mà không giải thích liên hệ.

## 5. Kiểm scanner health trước khi đi vào từng finding

Trước khi phân loại, người tiếp nhận phải hỏi:

1. Tool có kết thúc thành công, artifacts parse được không?
2. Có bỏ qua thư mục, rule, language hoặc module nào không?
3. Semgrep ruleset/query packs và CodeQL extraction có đúng build?
4. ZAP có authentication verified, scope chính xác, đúng role?
5. Passive hay active scan thực sự chạy? Có approval tương ứng?
6. Tool có bị skip trong CI bằng continue-on-error hoặc condition không?
7. Scan report có timestamp, commit/build, tool version và config hash?
8. Finding bị thay đổi severity do update rules hay code thật?
9. Có khoảng thời gian không thể truy vết scanner health?
10. Các artifacts có secret, PII hoặc user input cần redact không?

**Nếu scan không chạy, không đánh dấu PASS cho security gate.** Đưa vào **SCAN_INCOMPLETE**, thông báo owner vận hành và retry đúng giới hạn.

### 5.1. Trường hợp tín hiệu sự cố thật

Nếu có dấu hiệu khai thác đang diễn ra, secret sống bị lộ, truy cập dữ liệu thật trái phép hoặc host bị chiếm: kích hoạt **incident response** và quy trình bảo toàn bằng chứng. Triage vulnerability vẫn cần thiết để tìm root cause nhưng không thay hoạt động containment, threat hunting và notification theo chính sách.

## 6. Deduplication: gộp finding chứ không xóa chứng cứ

Có thể có nhiều alerts của cùng một lỗi qua nhiều runs hoặc scanners. Nhưng **cùng CWE hoặc cùng dòng code không đủ để auto-merge**.

| Cặp cảnh báo | Quyết định sơ bộ |
|---|---|
| Semgrep và CodeQL cùng trỏ đúng raw SQL sink X | Gắn cùng canonical finding khi root cause được xác nhận |
| ZAP thấy SQL error ở route Y, CodeQL path tới sink X | Liên kết evidence; xác minh cùng build |
| Hai SQL sinks khác nhau cùng CWE-89 | Giữ hai instances, có thể nhóm epic |
| Một XSS reflected và một XSS stored trên cùng route | Có thể khác đường dữ liệu và fix |
| Nhiều scan runs trên cùng build/cùng sink | Giữ lịch sử occurrences, một issue active |
| Một package CVE lặp trong 5 services | Có thể một remediation campaign nhưng 5 deployment owners |
| 5 endpoints lộ cùng stack trace từ shared middleware | Nhóm root cause có affected-route list |

### 6.1. Ba cấp danh tính

- **Occurrence:** một alert từ một scan cụ thể.
- **Vulnerability instance:** điểm yếu tại asset/sink/resource cụ thể.
- **Root-cause group:** tập instances có cùng nguyên nhân ở shared component, có thể sửa chung.

Một fingerprint tham khảo kết hợp **rule family, service/repo, stable symbol, source/sink, route/resource, config và version**. Số dòng thay đổi khi refactor; không dùng **path:line** làm khóa duy nhất.

~~~text
onRawAlert(alert):
  normalized = normalizeAndRedact(alert)
  candidates = findSameServiceSinkAndRuleFamily(normalized)
  if noCandidate:
    createFindingCandidate(normalized)
  else:
    requireReviewOfRootCauseAndAffectedVersions()
    if sameVulnerabilityInstanceVerified:
      linkOccurrenceToCanonicalIssue()
    else:
      createDistinctIssueOrRelatedIssue()
  preserveSourceScanIdAndEvidence()
~~~

**Tự động hóa chỉ nên đề xuất gộp** khi không chắc chắn; findings nghiêm trọng hoặc khác owner cần kiểm thủ công để tránh che lỗi thứ hai.

## 7. Phân công ownership và trách nhiệm

**Owner không nhất thiết là người commit dòng code cuối cùng.** Phân biệt:

- **Coordinating owner:** một team/chủ thể chịu trách nhiệm ticket và bảo đảm tiến độ.
- **Service/runtime owner:** nhóm chịu trách nhiệm deploy, bảo mật vận hành và khắc phục.
- **Code maintainer:** nhóm sửa code, review và thêm tests.
- **Platform owner:** xử lý network, gateway, container, secret store, policy.
- **Security/AppSec triager:** xác minh validity, tác động và hướng dẫn retest.
- **Business/data owner:** giải thích classification, role/tenant policy.
- **Risk owner:** có thẩm quyền phê duyệt ngoại lệ/chấp nhận rủi ro.
- **Incident/SOC:** nhận sự việc khi có dấu hiệu xâm nhập thực.

**Mỗi finding phải có một coordinating owner rõ ràng**, kể cả khi nhiều team phải phối hợp.

### 7.1. RACI tham khảo

| Công việc | AppSec | Service owner | Developer | Platform | Risk owner |
|---|---|---|---|---|---|
| Intake, normalization, scanner health | **R** | C | I | C | I |
| Xác định đúng asset và owner | C | **A/R** | C | C | I |
| Code-path review | **R** | A | **R** | C | I |
| Runtime reproduction có quyền | **R** | **A** | C | C | I |
| Xác định remediation plan | C | **A** | **R** | R nếu infra | I |
| Fix, test, deploy | C | **A** | **R** | R khi cần | I |
| Independent retest | **R** | A | C | C | I |
| Risk acceptance | C | C | I | C | **A/R** |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Bảng là **ví dụ mô hình**, không phải quy định cứng; tổ chức có thể phân vai khác và cần đường escalation rõ.

### 7.2. Gán owner theo loại phát hiện

| Finding | Owner ban đầu gợi ý | Phối hợp |
|---|---|---|
| SQLi trong controller/service | API service team | AppSec, data team |
| BOLA/tenant authorization | Business service team | IAM/AppSec |
| CORS do gateway thêm | Platform/gateway team | API/frontend team |
| Debug stack trace do CDN error page | CDN/platform team | API team |
| SSRF ở async worker | Worker owner | Network/egress team |
| Vulnerable base image | Platform/container owner | Service owners |
| Secret trong Git | Repo owner + Security | Secret management/SOC |
| Shared helper sai dùng tại nhiều services | Shared library owner | Mỗi consuming service |

**Code ownership là tín hiệu, không phải chứng cứ ownership cuối cùng**. Repository có thể đã chuyển team, service production do đội khác vận hành.

## 8. Khi không tìm được owner: đừng để issue bị bỏ quên

1. Tra service catalog/asset inventory **được cấp quyền**, gắn repo với runtime artifact.
2. Kiểm đường API, deployment và team on-call chịu trách nhiệm.
3. Dùng CODEOWNERS/last maintainer chỉ làm dấu hiệu; **không tự gán người commit cuối**.
4. Escalate lên engineering manager/platform triage theo chính sách.
5. Khi nhiều team cùng sửa, chọn coordinating owner và linked subtasks.
6. Ghi lý do orphan, lần chuyển tuyến, thời hạn và người nhận.
7. Vẫn tính vào **unowned findings backlog**, không giấu vì chưa gán.

**Không có owner không làm rủi ro nhỏ đi**. Những findings có tác động lớn cần escalation theo quy trình an toàn, không để chờ sprint vô hạn.

## 9. Tách verdict xác minh và trạng thái sửa

| Verification verdict | Ý nghĩa | Evidence cần lưu |
|---|---|---|
| **UNREVIEWED** | Chưa kiểm | Source/run/commit |
| **INVESTIGATING** | Đang đối chiếu | Triager, câu hỏi còn mở |
| **CONFIRMED** | Có điểm yếu thật theo chính sách | Expected/observed, scope và cause |
| **FALSE_POSITIVE** | Tool suy sai về vulnerability instance | Guard, code/test evidence, reviewer |
| **DUPLICATE** | Cùng instance với canonical finding | Canonical issue ID |
| **NOT_APPLICABLE** | Asset/code không hiện diện/không áp dụng trong phạm vi phiên bản | Deployment/package evidence |
| **INCONCLUSIVE** | Đã thử nhưng chưa đủ kết luận | Lý do, next step, deadline |
| **OUT_OF_SCOPE** | Không có thẩm quyền kiểm | Routing/approval record |

Một case **CONFIRMED + TEMPORARILY_MITIGATED** vẫn cần remediation hoặc risk decision. **FIX_DEPLOYED + RETEST_PENDING** chưa phải CLOSED. **FALSE_POSITIVE** không bao gồm trường hợp lỗ hổng thật nhưng được chặn bằng một biện pháp bù trừ; trường hợp đó cần ghi rõ **mitigated** và đánh giá residual risk.

### 9.1. Trạng thái thực thi gợi ý

~~~text
NEW -> ASSIGNED -> FIX_PLANNED -> FIX_IN_PROGRESS
                      -> TEMPORARILY_MITIGATED
                      -> FIX_MERGED -> FIX_DEPLOYED
                      -> RETEST_PENDING -> CLOSED_VERIFIED
                      -> REOPENED (nếu tái kiểm fail/recur)

Alternative for confirmed risk:
  RISK_ACCEPTANCE_PENDING -> RISK_ACCEPTED_WITH_EXPIRY
~~~

## 10. SAST confirmation: đọc source, sink, guard và đường thực thi

**Semgrep** và **CodeQL** giúp tìm điểm nguy hiểm trong mã nguồn nhưng không mặc định biết bối cảnh runtime hoặc toàn bộ business policy.

### 10.1. Bảy câu hỏi xác minh SAST

1. Query/rule phát hiện **syntax pattern** hay **taint/data flow**?
2. **Source** dữ liệu chưa tin cậy là HTTP input, DB, message, file hay external API?
3. **Sink** thực sự có nguy cơ là SQL, command, HTML, HTTP client, path hoặc deserializer nào?
4. Flow có đi qua code path reachable, feature flag và branch không?
5. Guard/parameterization/encoding/authorization có bảo vệ **đúng giá trị và đúng sink** ở mọi nhánh không?
6. Code nằm trong artifact deployed của version đang xét hay chỉ test/example?
7. Caller có role/tenant nào, tài nguyên và tác động là gì?

Không coi tên hàm **validate()**, **sanitize()**, **authorize()** là bằng chứng tự động: phải đọc implementation và xem guard có bảo vệ trường hợp cần kiểm hay không.

### 10.2. Ví dụ triage đường SQLi

~~~java
String search(String input) {
    String sql =
        "SELECT id FROM orders WHERE code = '" + input + "'";
    return jdbcTemplate.queryForObject(sql, String.class);
}
~~~

Nếu input chưa tin cậy được nối vào SQL và đường code có thể chạy, đây là điểm cần sửa. Một cách sử dụng bind parameters:

~~~java
String search(String input) {
    String sql = "SELECT id FROM orders WHERE code = ?";
    return jdbcTemplate.queryForObject(sql, String.class, input);
}
~~~

**Bằng chứng triage:** request parameter đến input, đường service được gọi, query thật tới SQL execution, có/không có parameter binding, build version. Không dùng payload phá dữ liệu thật chỉ để “đạt confirmed”.

### 10.3. CodeQL path và Semgrep taint rule

~~~text
HTTP request.code
  -> Controller.search(code)
  -> OrderService.lookup(code)
  -> SQL string concatenation
  -> JdbcTemplate query execution
~~~

Trace này là **giả thuyết đường đi** cho đến khi kiểm implementation và guard. Với Semgrep taint mode, rule có thể định nghĩa source, propagator, sink và sanitizer. **Sanitizer được model sai** có thể làm công cụ bỏ sót lỗi (false negative). Không xem việc hàm được đặt tên validateTenant hoặc escapeSql là bằng chứng nó bảo vệ đúng.

### 10.4. False-positive và false-negative ở SAST

Có thể false positive nếu query dùng **bind parameters** ở nơi rule chưa mô hình hóa, resource thật sự public hoặc code không nằm trong build. Có thể false negative nếu parser không hiểu wrapper, dynamic calls, custom APIs hoặc ignore paths. **Không tái hiện được DAST** cũng chưa đủ để đóng SAST nếu session, route hoặc feature flag chưa được thiết lập đúng.

## 11. DAST confirmation: phiên xác thực, response và side effect

DAST quan sát runtime; **ZAP** có thể ghi URL, method, parameter, request/response, evidence, risk và confidence. Nhưng scanner không tự biết user có quyền với một hóa đơn hoặc một origin có đáng tin.

### 11.1. Quy trình đọc ZAP alert

1. Xác định alert ID, rule version, passive/active, scan policy.
2. Kiểm URL/route/method nằm trong phạm vi đã được cấp quyền.
3. Kiểm build/config, tài khoản, session, tenant, role và preconditions.
4. Đọc evidence thực tế ở header/body/redirect/response/callback.
5. So với **expected business security policy**, không chỉ mẫu scanner.
6. Kiểm body, status và **side effect** (DB/queue/events) đối với write.
7. Tái hiện bằng fixture và request tối thiểu; ghi trạng thái nếu không đủ.
8. Nếu tác động khác scanner claim, hiệu chỉnh classification và severity có căn cứ.

ZAP phân biệt **Risk** và **Confidence**. Confidence **Confirmed** có thể được đặt qua thao tác thủ công hoặc filter; một cảnh báo mới tự động không nên được hiểu là đã được nhân viên bảo mật xác minh.

### 11.2. Ví dụ kiểm BOLA bằng hai tenant giả

~~~text
Fixture:
  user-A1, tenant-A, invoice-A1
  user-B1, tenant-B, invoice-B1

Baseline:
  A1 GET invoice-A1 -> expected allowed
  B1 GET invoice-B1 -> expected allowed

Cross-tenant:
  A1 GET invoice-B1 -> expected denied
  B1 GET invoice-A1 -> expected denied
~~~

Chỉ kết luận **cross-tenant exposure** khi xác nhận phiên A thật, tài nguyên B tồn tại, A không có sharing grant, response/side effect lộ hoặc sửa dữ liệu B trái policy. Một 404 từ ID không tồn tại không chứng minh isolation.

### 11.3. Đừng chỉ nhìn status code

- **403 sau PATCH nhưng DB đã commit:** có thể là unauthorized modification.
- **500 có stack trace:** có thể là information disclosure.
- **200 với dữ liệu public:** không tự thành BOLA.
- **ZAP 0 alert:** có thể do thiếu xác thực/coverage.
- **OAST chỉ thấy DNS query:** chưa chứng minh HTTP, đọc secret hoặc khai thác mạng.
- **Một response 401:** có thể do token hết hạn, cần baseline lại.

Mọi active test phải dùng marker/test account, giới hạn request và có quyền rõ; tránh quét production, payload phá dữ liệu, credential thật, đích SSRF ngoài mạng thử nghiệm.

## 12. Mức độ xác nhận: cần bằng chứng gì trước verdict?

Tùy loại lỗ hổng, một finding được xác nhận bằng **code review, unit/integration tests, runtime response, control-flow evidence** hoặc tổ hợp những yếu tố đó. Không có yêu cầu bắt buộc phải khai thác production; điều quan trọng là **bằng chứng đủ hỗ trợ kết luận và được kiểm tra độc lập**.

### 12.1. Ma trận evidence theo loại vấn đề

| Nhóm lỗi | Bằng chứng tĩnh | Bằng chứng động phù hợp | Điều dễ ngộ nhận |
|---|---|---|---|
| SQL injection | Untrusted input đi vào raw SQL sink, không bind | Fixture query đọc/ghi có kiểm soát, SQL log/test | SQL error 500 tự chứng minh khai thác |
| XSS | Untrusted value vào HTML/JS/DOM sink sai context | Browser test với marker vô hại, đúng origin/role | Thấy chuỗi trong JSON đã là XSS |
| BOLA/IDOR | findById thiếu object/tenant guard trên đường reachable | Session A hỏi resource B đã tồn tại, không có grant | 404 với ID không tồn tại chứng minh an toàn |
| SSRF | URL từ người dùng tới HTTP client không có policy | HTTP stub/egress log trong sandbox, connect trái policy | DNS-only callback chứng minh exfiltration |
| XXE | XML parser có external resolution trong code path | Fixture XML an toàn + internal HTTP stub | Bật DTD một nơi đồng nghĩa mọi XML input bị tấn công |
| CSRF | Cookie-authenticated mutation thiếu CSRF defense | Browser thử trạng thái giả, kiểm side effect | CORS error nghĩa server không chạy mutation |
| Secret exposure | Secret thật trong code/config/build | Kiểm secret còn hiệu lực qua chủ sở hữu/rotation records | Chuỗi giống key luôn là secret thật |
| Vulnerable dependency | Component/version/advisory phù hợp | Build/SBOM/runtime và điều kiện lỗ hổng | CVE trong transitive dependency luôn exploitable |
| Misconfiguration | Config sai trong code/IaC/gateway | Header/network behavior trên deployment đúng | Config test-only = production issue |
| Rate limit/DoS | Thiếu quota/resource bound trong code | Test load nhỏ có quota trong lab | Cần làm sập production mới confirmed |

### 12.2. Tín hiệu “không tái hiện” cần giải thích

Nếu DAST không tái hiện một SAST finding:

- Endpoint đã đổi hoặc code path không được deploy?
- Token/role/tenant không đúng?
- CSRF/nonce/session đã hết hạn?
- Worker async chưa chạy, queue đang dừng?
- WAF/egress proxy chặn input trước sink?
- Parameter được canonicalize/bind ở library khác?
- Test fixture không đạt điều kiện trigger?
- Scan ban đầu ở build cũ?

**Không tái hiện được** có thể là **fixed, mitigated, false positive, out-of-scope hoặc inconclusive**. Chỉ chọn nhãn sau khi có evidence tương ứng.

### 12.3. Xác minh âm tính và dương tính

Một test âm tính cần có **baseline dương tính hợp lệ**. Chẳng hạn:

~~~text
B1 GET invoice-B1 -> 200 (baseline đúng)
A1 GET invoice-A1 -> 200 (baseline đúng)
A1 GET invoice-B1 -> 404/403 (test từ chối)

Không có baseline:
  cả ba request 401 vì token hết hạn -> TEST_INCOMPLETE
~~~

Dù response bị từ chối đúng, với write phải kiểm **không có side effect**. Kiểm cả dữ liệu, event queue, file, export và cache tùy bề mặt.

## 13. Chuẩn bằng chứng và cách viết reproduction steps

Một reproduction có thể tái kiểm nên có:

1. **Asset và build chính xác**: service, commit, deployment, feature flags.
2. **Preconditions**: tài khoản test, role, tenant, resource owner, network/URL scope.
3. **Expected result**: hành vi phải xảy ra theo policy.
4. **Observed result**: hành vi đã thấy, không suy từ tên scanner.
5. **Steps**: mỗi bước thay đúng một biến khi có thể, có thứ tự rõ.
6. **Evidence**: code path/HTTP trace/log/side effect đã làm sạch, timestamp.
7. **Impact statement**: data type, affected actions, scope, giới hạn xác nhận.
8. **Uncertainty/assumptions**: điều kiện còn thiếu, không gắn nhãn chắc chắn quá mức.
9. **Safety**: chỉ fixture và endpoint đã được cấp quyền, rollback.
10. **Regression case**: test sẽ FAIL trước sửa, PASS sau sửa khi hợp lý.

### 13.1. Mẫu reproduction ngắn

~~~text
Finding SEC-TRI-014
Build: orders-api staging build-42 (commit abc123-test)
Caller: user-A1, tenant-A, viewer
Resource: invoice-B1, tenant-B, exists in B fixture
Action: GET /api/v1/invoices/invoice-B1

Expected:
  Reject per cross-tenant policy; no B data in response

Observed:
  [from actual sanitized test]

Evidence:
  req-test-014, response-test-014
  fixture ownership attestation; audit trace
  no real PII/token stored in ticket

Security conclusion:
  [confirmed / inconclusive / false positive]
~~~

**Không điền Observed bằng kết quả giả định.** Nếu chưa thử, ghi **NOT_EXECUTED/NEEDS_INFO** thay vì bịa response.

### 13.2. Evidence sensitivity và chain-of-custody

- Raw HTTP có thể chứa **Authorization, Cookie, JWT, API keys, session ID, account numbers**. Redact khi xuất.
- Code snippet có thể chứa **secret, tên host nội bộ hoặc dữ liệu khách hàng**. Đưa vào kho hạn chế quyền.
- Screenshot có thể chứa PII hoặc dữ liệu tenant khác. Cắt/che trước khi chia sẻ.
- Dùng **immutable artifact ID, hash, timestamp và provenance** nếu quy trình yêu cầu kiểm toán.
- Ghi ai có quyền xem evidence và thời gian giữ, tránh chia sẻ vào public ticket.
- Không sửa evidence nguồn thành kết quả mong muốn; tạo **bản sanitized** riêng có liên kết bản gốc bảo vệ.
- Khi nghi có sự cố thật, theo chuẩn bằng chứng của incident response, không tự sao chép dữ liệu tùy tiện.

## 14. Dùng CWE, CVE, CVSS, EPSS và KEV đúng phạm vi

Các thuật ngữ thường xuất hiện trong scanner report nhưng trả lời **những câu hỏi khác nhau**.

| Tín hiệu | Trả lời điều gì? | Không trả lời |
|---|---|---|
| **CWE** | Loại điểm yếu, ví dụ CWE-89 SQL injection | Một instance chắc chắn exploitable |
| **CVE** | Định danh vulnerability được công bố trong sản phẩm/thành phần cụ thể | Tác động đã hiện diện ở deployment của mình |
| **CVSS v4.0** | Đặc tính mức nghiêm trọng kỹ thuật qua vector/score | Mức ưu tiên kinh doanh duy nhất |
| **EPSS** | Xác suất dự báo CVE được khai thác in the wild trong **30 ngày tới** | Tác động/thiệt hại riêng của tổ chức; áp cho app finding không CVE |
| **CISA KEV** | CVE nằm trong danh mục lỗi **đã được biết có khai thác** | Toàn bộ lỗ hổng nguy hiểm đều có trong KEV |
| **Asset criticality** | Tài sản/dữ liệu/service quan trọng tới đâu | Vulnerability đúng/sai |
| **Exposure/reachability** | Có đường tiếp xúc nào tới code/component | Mức tác động nếu bị khai thác |
| **Compensating control** | Lớp phòng vệ bù trừ hiện diện/được kiểm | Root cause đã sửa |

**Đừng tự gán một CVE cho một lỗi tự phát triển** khi chưa có định danh chính thức. **CWE là loại điểm yếu**, không phải mã lỗ hổng duy nhất.

### 14.1. CVSS 4.0 gồm bốn nhóm metric

Theo FIRST CVSS v4.0:

- **Base:** đặc tính vốn có về khả năng khai thác và ảnh hưởng (0–10).
- **Threat:** thông tin thay đổi theo thời gian, như exploit maturity.
- **Environmental:** bối cảnh hệ thống cụ thể, gồm requirements/mitigations.
- **Supplemental:** các đặc tính bổ sung, không làm thay đổi điểm cuối.

Nếu báo điểm CVSS cần ghi **version, vector string và metric group đã dùng** như CVSS-B, CVSS-BT, CVSS-BE hoặc CVSS-BTE. Không tự viết **CVSS 9.8** chỉ vì scanner hiển thị High; phải tính đúng từ vector theo calculator/specification.

**Đặc biệt:** CVSS không tự bao gồm mọi yếu tố chi phí kinh doanh hoặc hạn khắc phục của từng tổ chức. Một ứng dụng lõi chứa PII có thể cần ưu tiên khác một service public demo ngay cả khi có cùng Base vector.

### 14.2. EPSS không phải severity và không áp cho mọi finding

FIRST EPSS ước lượng **xác suất một CVE được khai thác trong thực tế trong 30 ngày tới**, công bố giá trị 0–1 và percentile, cập nhật theo ngày. Nó là tín hiệu **likelihood**, không phải severity, tác động hay kết quả triage.

- EPSS 0.20 nghĩa là khoảng **20% dự báo xác suất 30 ngày** theo mô hình, không phải “CVSS 20 điểm” hoặc “20% người dùng bị ảnh hưởng”.
- EPSS thấp **không chứng minh an toàn**, nhất là với lỗi app business logic không có CVE.
- Không suy ra EPSS bằng cách gán chung score cho **CWE-89**.
- Cần ghi **ngày quan sát** khi dùng EPSS trong quyết định, vì điểm có thể đổi.

### 14.3. CISA KEV: tín hiệu khai thác đã biết

Danh mục **Known Exploited Vulnerabilities** của CISA ghi các CVE có bằng chứng đã bị khai thác, là yếu tố quan trọng để ưu tiên kiểm applicability và remediation. Tuy nhiên:

- Chỉ tăng ưu tiên khi **CVE thật sự áp dụng cho asset/version đang chạy**.
- Không coi việc không nằm KEV là bằng chứng chưa bị khai thác.
- Thời hạn quy định cho **cơ quan liên bang Mỹ** không tự là SLA của mọi công ty; mỗi tổ chức cần áp chính sách và pháp luật phù hợp.
- Nếu có dấu hiệu khai thác trong hạ tầng của mình, dùng incident process ngay, không chỉ đổi priority.

## 15. Xếp mức ưu tiên: quyết định dựa trên nhiều yếu tố

Một mô hình có thể gồm:

~~~text
PriorityDecision =
    severity_and_impact
  + exposure_and_reachability
  + exploit_activity_and_threat_signals
  + asset_and_data_criticality
  + affected_users_and_tenants
  + effective_controls_and_detection
  + uncertainty_and_response_urgency
  + business_and_regulatory_constraints
~~~

Đây là **khung ra quyết định**, không phải phép cộng điểm toán học chính thức. Nếu tổ chức có scoring model riêng, hãy ghi weights/thresholds và người phê duyệt thay vì tự dùng công thức tùy ý.

### 15.1. Ma trận tình huống giả lập

| Finding | Tín hiệu chính | Quyết định hành động gợi ý |
|---|---|---|
| Confirmed BOLA lộ dữ liệu B qua API Internet | Có data exposure và nhiều tenants | Xử lý khẩn cấp; cân nhắc containment/incident |
| SQLi candidate do SAST, chưa reachable và endpoint admin | Chưa confirmed; impact nếu xảy ra cao | Ưu tiên xác minh source/guard, không auto close |
| CVE có KEV trong internet-facing deployed component | Known exploited + applicability | Ưu tiên containment/remediation theo policy |
| High CVSS trong dependency test-only, không đóng gói | Có CVE nhưng không ở runtime | Ghi NOT_APPLICABLE nếu chứng minh được |
| Misconfiguration ZAP Info ở public asset | Không dữ liệu riêng | Ghi low/accepted policy theo review |
| False positive đã có test guard đủ | Rule suy sai | Điều chỉnh rule/suppression với evidence |
| Secret thật trong artifact công khai | Exposure và credential impact | Hành động khẩn, rotation/incident assessment |

**Khẩn cấp không đòi phải khai thác để chứng minh.** Với rủi ro nghiêm trọng, security team có thể yêu cầu mitigation tạm thời trong khi tiếp tục xác minh.

### 15.2. Sự khác biệt giữa triage priority và remediation order

Một finding **chưa confirmed nhưng có thể tác động lớn** có thể có **verification priority = P1**; sau xác minh false positive thì **remediation priority** không còn. Ngược lại, một vulnerability **đã confirmed** nhưng cần thay kiến trúc có thể được giảm thiểu ngay, sau đó sửa triệt để theo roadmap có owner/risk signoff.

Không thay **verification confidence** bằng priority để tránh vòng lặp “P1 = chắc chắn lỗi”.

## 16. SLA, escalation và assignment acknowledgment

**SLA cần do tổ chức đặt**, phụ thuộc mức độ/asset và obligations. Bảng sau chỉ là **ví dụ quy ước nội bộ để minh họa**, không phải yêu cầu từ OWASP/NIST/CISA:

| Tầng xử lý | Phản hồi nhận việc ví dụ | Bắt đầu xác minh ví dụ | Quyết định kế hoạch |
|---|---|---|---|
| **P0 – khẩn** | Trong khung on-call hiện hành | Ngay, kết hợp incident response khi cần | Containment và owner tức thời |
| **P1 – cao** | Trong 1 ngày làm việc | Trong 2 ngày làm việc | Kế hoạch rõ, theo dõi thường xuyên |
| **P2 – trung bình** | Trong 3 ngày làm việc | Theo sprint/security queue | Có hạn theo policy |
| **P3 – thấp** | Trong chu kỳ triage định kỳ | Theo lịch được duyệt | Theo dõi backlog |
| **NEEDS_INFO** | Trong chu kỳ nhận ticket | Yêu cầu đúng dữ liệu còn thiếu | Nhắc/escalate khi quá hạn |

**Đây không phải SLA mặc định cho sản xuất.** Hạn khắc phục cuối cùng cần được phê duyệt theo severity, rủi ro và quy định tổ chức. Không tự áp SLA ở ví dụ vào hệ thống của người học.

### 16.1. Giao việc không kết thúc khi nhấn Assign

Một assignment chất lượng phải có:

- **Coordinating owner** rõ, có tên team/trách nhiệm (không chỉ follower).
- Owner xác nhận đã nhận và hiểu expected action.
- Người xác minh hoặc security reviewer được chỉ định.
- **Due date** và lý do ưu tiên.
- Đường escalation khi owner vắng mặt hoặc scope đổi.
- Evidence link an toàn và reproduction steps.
- Tiêu chí hoàn thành: fix deployed + retest + no regression.
- Các dependency/tickets liên quan.

Nếu owner không phản hồi hoặc chuyển team, ticket vẫn là **unowned/escalated**, không tính như “assigned hoàn tất”.

### 16.2. Escalation theo loại tình huống

| Tình huống | Hướng xử lý |
|---|---|
| Không xác định asset owner | Platform/engineering ownership triage |
| Team tranh chấp trách nhiệm | Coordinating owner + engineering manager |
| Có bằng chứng khai thác thực tế | SOC/incident response |
| AppSec và team không đồng ý validity | Peer review độc lập, thêm evidence |
| SLA sắp quá hạn | Remediation owner và risk owner |
| Cần ngoại lệ rủi ro | Chuyển người có thẩm quyền risk acceptance |
| Scanner hỏng khiến không có coverage | CI/platform owner, không giả PASS |
| DAST cần thử endpoint ngoài scope | Xin cấp quyền theo quy trình; không tự mở |

## 17. Peer review cho những quyết định khó

Một nhận định **FALSE_POSITIVE**, **NOT_APPLICABLE**, **RISK_ACCEPTED** hoặc giảm mức nghiêm trọng cao cần có cơ chế review phù hợp mức độ rủi ro. Ví dụ:

1. Triager mô tả đầy đủ code path, runtime evidence và guard.
2. Developer/service owner kiểm lại điều kiện và side effects.
3. Một security reviewer khác xem căn cứ khi có rủi ro đáng kể.
4. Nếu không đồng ý, ghi **disputed** và điều tra tiếp, không đóng một chiều.
5. Quyết định cuối có reviewer, ngày và phạm vi phiên bản.
6. Nếu giả định thay đổi (route công khai, guard bị bỏ, CVE vào KEV), mở lại finding.

**AI có thể hỗ trợ tóm tắt dataflow, tìm duplicates và gợi ý test**, nhưng không nên tự đóng hàng loạt findings là false positive chỉ vì LLM đánh giá “safe”. Cần evidence và người chịu trách nhiệm.

### 17.1. Quy tắc suppression có thời hạn

Nếu một rule gây false positive nhiều lần:

- Ghi rule ID, file/symbol hoặc exact fingerprint.
- Ghi lý do kỹ thuật, evidence và reviewer.
- Giới hạn **scope** của suppression, tránh ignore cả repository.
- Có owner và hạn đánh giá lại khi code/ruleset thay đổi.
- Kiểm suppressions không che findings mới có cùng CWE nhưng khác sink.
- Nếu tool hỗ trợ trạng thái dismissal, dùng đúng lý do (false positive, test-only, risk accepted ...) theo khả năng công cụ.

**Dismissed vì false positive không giống risk accepted**. Risk acceptance thừa nhận có vấn đề thật với residual risk.

## 18. Risk acceptance: một quyết định quản trị, không phải thủ thuật đóng ticket

**Chấp nhận rủi ro** chỉ hợp lệ khi người có thẩm quyền được tổ chức chỉ định xem xét:

- Finding đã confirmed và mô tả đúng affected assets.
- Severity và priority, dữ liệu và người dùng có thể bị ảnh hưởng.
- Lý do không sửa ngay và những phương án thay thế.
- **Compensating controls** nào đã triển khai và kiểm chứng.
- **Residual risk** còn lại sau mitigation.
- Owner, approver, phạm vi, ngày phê duyệt và **expiry/review date**.
- Conditions để mở lại ngay (threat signal mới, architecture change, control fail).
- Khả năng tuân thủ quy định/hợp đồng liên quan.

~~~text
Risk Acceptance Record:
  findingId: SEC-TRI-021
  verdict: CONFIRMED
  affectedService: orders-api
  acceptedScope: staging-only legacy endpoint
  riskOwner: [authorized business/security role]
  rationale: [documented, reviewed]
  compensatingControl: [deployed + verified evidence]
  expiry: [approved date]
  reopenTriggers: [conditions]
  reviewEvidence: [restricted location]
~~~

Đây là một **mẫu minh họa**, không phải dữ liệu thực tế. Không gắn **FALSE_POSITIVE** để tránh quy trình phê duyệt rủi ro. Một số rủi ro có thể **không được phép chấp nhận** theo chính sách/pháp luật; phải theo đúng cấp thẩm quyền.

## 19. Điều kiện “đã sửa” phải bao gồm deployment và kiểm lại

Một fix có thể ở nhiều trạng thái:

~~~text
Code patch proposed
  -> unit tests pass
  -> code review approved
  -> merged to branch
  -> built into artifact
  -> deployed to affected environment
  -> same vulnerable scenario retested
  -> regression / negative cases passed
  -> issue closed with evidence
~~~

**Merge thành công không chứng minh production đã sửa.** Một scan trên branch mới cũng không chứng minh mọi replica/gateway/worker ở runtime đã dùng version mới.

### 19.1. Tiêu chí đóng theo loại finding

| Loại | Cần kiểm sau sửa |
|---|---|
| SQLi | Query bind parameters, taint rule/test, runtime fixture an toàn |
| XSS | Encoding/safe DOM API đúng context, browser marker không thực thi |
| BOLA | A→B denied, B→A denied, own access allowed, no side effect |
| SSRF | URL registration/redirect/DNS/connect-time policy + egress deny |
| XXE | Parser hardening, external fetch blocked, internal fixtures valid |
| Authn/CSRF | Wrong credentials/tokens denied, valid workflow works |
| Secret | Remove exposure, rotate/revoke actual credential, check logs/artifacts |
| Vulnerable dependency | Update correct deployed component; SBOM/runtime check |
| CORS | Untrusted origin cannot read private data in actual browser context |
| Error disclosure | No stack/PII/SQL in final response incl gateway paths |

**Test phải bao gồm positive use case** để tránh sửa bằng cách tắt luôn chức năng hợp lệ.

### 19.2. Tái kiểm không hoàn toàn phụ thuộc scanner

Nếu một finding được phát hiện bởi Semgrep, cần chạy rule sau sửa nhưng cũng kiểm code và regression: scanner không báo có thể do rule bị disabled. Nếu ZAP từng tái hiện BOLA, cần test lại **đúng account, role, resource và build**; một lần ZAP 0 alerts không đủ.

### 19.3. Khi cần mở lại

Mở lại nếu:

- Đường khai thác cũ vẫn hoạt động trong bản được cho là đã fix.
- Regression test fail sau deploy.
- Finding xuất hiện ở service hoặc replica chưa được cập nhật.
- Code refactor tái tạo cùng vulnerability instance.
- Compensating control không còn hiệu lực hoặc hết hạn.
- Có threat intelligence mới khiến risk acceptance không còn phù hợp.
- Một suppression cũ che instance khác cần xử lý.

Lưu lịch sử **closedAt, reopenedAt, fixVersion, affectedVersion** thay vì tạo ticket mới mất mối liên hệ, trừ khi root cause thật sự là một lỗ hổng khác.

## 20. Ghi ticket sửa lỗi với Definition of Ready/Done

### 20.1. Definition of Ready cho team nhận việc

- Có owner chính và service/runtime version.
- Có phân loại validity và mức ưu tiên hoặc kế hoạch xác minh.
- Có context và evidence link đã được bảo vệ.
- Có expected/observed, steps an toàn, test fixture.
- Có phạm vi hành vi cần sửa.
- Có người phối hợp (platform/security/business) khi cần.
- Có deadline và escalation path.
- Có ghi assumptions/unknowns nếu chưa confirmed.

### 20.2. Definition of Done

- Root cause đã được giải thích và thay đổi phù hợp.
- Fix review, merged và triển khai vào **affected version/environment**.
- Test tái hiện lỗi trước sửa và không còn sau sửa.
- Positive/negative/security regression tests chạy đạt.
- Không còn side effect ngoài quyền hoặc dữ liệu leak qua đường đã test.
- SAST/DAST job chạy thành công, không âm thầm disable rule để “pass”.
- Những affected paths/deployments còn lại đã được kiểm hoặc ghi coverage gap.
- Evidence, reviewer, fix commit/deploy và retest kết luận được lưu.
- Ticket chỉ đóng ở **CLOSED_VERIFIED** hoặc lý do đóng riêng có thẩm quyền.

### 20.3. Khi không thể hoàn thành fix toàn diện ngay

Có thể tạm giảm thiểu bằng WAF rule, permission hạn chế, feature flag off, network egress chặn hoặc rotate secret, nhưng phải:

- Xác minh control thực sự có hiệu lực trên runtime.
- Ghi residual risk và phạm vi bảo vệ.
- Có owner và ngày hết hạn mitigation/đánh giá lại.
- Để remediation root cause là một việc riêng chưa hoàn tất.
- Không mô tả “fixed” nếu chỉ mitigation tạm thời.

## 21. Mẫu báo cáo triage hoàn chỉnh

~~~text
Finding ID: SEC-TRI-001
Title: Possible SQL injection in order search
Service: orders-api
Environment: isolated staging
Build/commit: build-42 / abc123-test
Source alerts:
  Semgrep: rule java.sql.concat-review, scan run S-001
  CodeQL: query java/sql-injection, scan run Q-001
  ZAP: alert ID [if applicable], scan run Z-001

Scope and preconditions:
  Route: GET /api/v1/orders/search
  Test identity: viewer-A
  Fixture: order-A-test
  Security scope: staging authorization approved

Expected:
  Input treated as data; queries parameterized

Observed:
  [actual reviewed code/runtime evidence only]

Trace:
  source -> transformations -> sink -> guards
  [restricted code or sanitized HTTP evidence]

Validation:
  verdict: INVESTIGATING / CONFIRMED / FALSE_POSITIVE
  confidence: [with evidence]
  reviewer: [name/role]

Impact and priority:
  weakness: CWE candidate, not assumed CVE
  affected data and routes: [verified]
  severity rationale: [technical]
  priority rationale: [business/exposure]
  threat signals: [if applicable]

Ownership:
  coordinating owner: orders-team
  security triager: AppSec
  assigned and acknowledged at: [timestamp]

Actions:
  mitigation: [if any]
  remediation: [safe parameterized query]
  due date: [policy-approved]
  fix commit/deployment: [only after release]
  regression ID: [test ID]
  retest: [pass/fail/pending]
  closure approval: [reviewer]
~~~

Đây là **mẫu**, không phải một finding đã xác nhận. Nếu chưa có kết quả quan sát hoặc phiên bản chính xác, điền trạng thái cần thông tin, không bịa.

## 22. Case study: ba công cụ, một vấn đề hay nhiều vấn đề?

### 22.1. Bối cảnh giả lập

API **orders-api** trên staging có:

~~~text
GET /api/v1/orders/search?code=TEST-01
User A1, tenant A, viewer
Backend Java/Spring + PostgreSQL
~~~

Các tín hiệu:

| Nguồn | Finding |
|---|---|
| **Semgrep** | Rule phát hiện SQL string concatenation trong OrderService.search |
| **CodeQL** | Taint path từ request code đến JDBC query |
| **ZAP** | Trên một request fixture, response 500 với một phần SQL exception |

### 22.2. Không kết luận ngay

- SQL error 500 **có thể** xuất hiện từ những lỗi khác, không chứng minh injection.
- Semgrep pattern có thể thấy code chưa deploy.
- CodeQL flow có thể không xét một sanitizer/branch.
- ZAP staging có thể chạy một build khác.
- Severity labels từ các công cụ có thể khác nhau và không thống nhất.

### 22.3. Quy trình xử lý đúng

1. Intake ba alerts, ghi scan IDs và versions.
2. Kiểm build staging tương ứng commit có SQL sink.
3. Link các occurrences tới **SEC-TRI-001** nhưng giữ provenance.
4. Xác định orders-team là coordinating owner, AppSec làm triager.
5. Đọc source→sink, xác minh query thực sự nối input và thiếu parameterization.
6. Dùng request fixture an toàn và DB log/test để kiểm runtime theo scope.
7. Nếu confirmed, ghi CWE-89, data classification và phạm vi role/tenant.
8. Đánh giá severity và priority theo exposed data/reachability, không cộng ba alert thành severity cao hơn.
9. Giao developer sửa bằng bind parameters, thêm unit/integration regression.
10. Sau merge/deploy, rerun SAST và test runtime trên đúng build.
11. Đóng chỉ khi code, test và behavior đạt; nếu một đường raw query còn lại, mở instance khác hoặc giữ unresolved.

### 22.4. Trường hợp phải tách ticket

Nếu **search** dùng một raw SQL query còn **export worker** cũng dùng input tương tự trong một query khác, chúng có thể có **khác owner, invocation path và tác động**. Nên tạo hai instances hoặc một epic có subtasks, không gộp vào một ticket rồi chỉ sửa đường search.

## 23. Đọc scanner metadata mà không nhầm mức rủi ro với trạng thái triage

### 23.1. Semgrep

Một finding Semgrep có thể chứa **check_id, path, start/end, extra.message, extra.severity, metadata** và nhiều trường khác tùy định dạng xuất. Hãy dùng các trường được chính phiên bản scanner xuất ra thay vì giả định một schema bất biến cho mọi bản.

Điều cần giữ khi đưa vào ticket:

- Rule ID và **rule version/config snapshot**.
- Git commit/branch, file path và stable code symbol.
- Code snippet đã được xử lý để không lộ secret.
- Nếu rule taint/dataflow, mô tả **source, sink và guard assumptions**.
- Có chạy đủ language/parser không; có exclusions nào không.
- Rule là **review-only** hay một kiểm tra được phê duyệt để block PR.

Một rule severity **ERROR** không đồng nghĩa finding đã **CONFIRMED** hoặc phải là P0. Severity do rule đặt là **tín hiệu ban đầu** để triage.

### 23.2. CodeQL và SARIF

Nhiều quy trình CodeQL xuất hoặc trao đổi findings qua **SARIF (Static Analysis Results Interchange Format)**. Các khái niệm hữu ích gồm:

| Khái niệm | Vai trò |
|---|---|
| Tool driver và rule ID | Cho biết query nào báo |
| Result message | Mô tả issue |
| Physical location | File, vùng mã |
| Related locations/code flows | Vùng mã và đường đi liên quan nếu có |
| Fingerprints/partialFingerprints | Hỗ trợ correlate findings qua scans |
| Properties/metadata | Thông tin tùy tool, category/severity/precision |

**SARIF chỉ là format kết quả phân tích**, không phải bằng chứng độc lập rằng flaw có thể khai thác. Fingerprints hỗ trợ tracking nhưng không miễn bước review dedup trên root cause.

Với GitHub code scanning, **dismissal** có lý do và lịch sử; khi đóng một finding là false positive hay “won't fix”, phải chọn đúng lý do được tool hỗ trợ và ghi evidence. **Không dùng bulk dismiss một nhóm CWE chỉ vì vài cases đã được giải thích.**

### 23.3. ZAP

ZAP alert có các thuộc tính **Risk** (Informational, Low, Medium, High), **Confidence** (False Positive, Low, Medium, High, Confirmed), URL, parameter, attack/evidence cùng thông tin kỹ thuật tùy rule. Người triage phải kiểm:

- Alert thuộc **passive** hay **active**, add-on/rule nào.
- Evidence string có đến từ input test hay từ cấu hình thật.
- Scanner có quyền dùng method/payload ấy và đã đăng nhập đúng không.
- Confidence của ZAP là **tool-level confidence**, không phải verdict đã phê duyệt của tổ chức.
- Có test runtime riêng để xác nhận tác động; không tự tăng priority chỉ vì rule có Risk=High.

### 23.4. DAST và SAST có thể trái kết luận

| Trường hợp | Hành động |
|---|---|
| SAST báo nhưng DAST không thấy | Kiểm build, reachability, authentication, guard, coverage |
| DAST báo nhưng SAST không thấy | Review gateway/runtime config, native dependencies, business logic |
| Hai tool cùng báo và evidence trùng | Link occurrences, kiểm shared root cause |
| SAST path đúng nhưng WAF chặn | Ghi mitigation và residual risk, không tự gọi fixed |
| ZAP cảnh báo lỗi metadata public | Đánh giá data classification trước khi nâng impact |
| CI báo 0 alerts do scanner crash | SCAN_INCOMPLETE, không PASS |

## 24. Thiết kế workflow CI/CD cho intake và xác nhận

~~~mermaid
flowchart TD
    PR["Pull request / release candidate"] --> S["SAST Semgrep + CodeQL"]
    PR --> B["Unit + security regression"]
    S --> H["Scanner health + config/commit"]
    B --> H
    H --> N["Normalize + redact + dedup"]
    N --> G{"Có findings mới?"}
    G -- "Có" --> T["Create/update triage tickets + owners"]
    G -- "Không" --> V["Verify coverage and no skipped scans"]
    T --> R["Triager validates + priority + plan"]
    R --> C{"Policy release gate"}
    V --> C
    C -- "FAIL" --> X["Block / mitigate / seek approved exception"]
    C -- "PASS" --> D["Deploy staging approved scope"]
    D --> Z["ZAP bounded DAST + scenario tests"]
    Z --> E["Correlate runtime evidence"]
    E --> F["Retest findings with fixes"]
    F --> Q{"All required checks pass?"}
    Q -- "No" --> X
    Q -- "Yes" --> Y["Release with evidence and ownership"]
~~~

**Không dùng exit code của scanner làm kết luận duy nhất.** Pipeline nên tách:

1. Scanner **có chạy và phân tích được build**.
2. Rule/query nào được bật, những vùng chưa hỗ trợ.
3. Findings nào mới, cũ, sửa xong, chưa triage.
4. Có vulnerability đã confirmed và vượt ngưỡng policy không.
5. Có ngoại lệ rủi ro được duyệt, đang còn hạn và đúng scope không.
6. DAST có authentication/endpoint coverage và evidence đủ không.
7. Tái kiểm fix có chạy trên đúng artifact/environment không.

### 24.1. Pseudocode gate định hướng

~~~text
gate(run):
    if run.buildFailed:
        return INCOMPLETE("build unavailable")

    if run.semgrepFailed or run.codeqlExtractionFailed:
        return INCOMPLETE("SAST unavailable")

    if requiredDast and (run.zapFailed or not run.authVerified):
        return INCOMPLETE("DAST coverage unavailable")

    if anyConfirmedUnmitigatedBlockingRisk(run.findings):
        return FAIL("security policy violation")

    if anyExpiredRiskAcceptance(run.findings):
        return FAIL_OR_REVIEW("expired exception by policy")

    if anyNewCriticalUnreviewedFinding(run.findings):
        return REVIEW_OR_HOLD("urgent validation required")

    return PASS_FOR_DEFINED_SCOPE
~~~

**Đây là pseudo workflow, không phải script CI sẵn dùng.** Định nghĩa **blocking threshold, policy exception, mandatory scans và giới hạn triển khai** phải do tổ chức phê duyệt. Đặc biệt không chặn toàn hệ thống vô thời hạn vì scanner lỗi tạm thời nếu có quy trình ngoại lệ hợp lệ; nhưng không đánh dấu kiểm thử đó là PASS.

### 24.2. Chống việc “đóng cảnh báo để pipeline xanh”

Không chấp nhận các hành vi:

- Xóa rule hoặc ignore cả directory mà không có review.
- Gắn **FALSE_POSITIVE** cho lỗi thật để hạ số lượng alert.
- Đổi severity mà không ghi căn cứ.
- Bỏ unit test gây FAIL thay vì sửa.
- Chạy ZAP trong chế độ không auth rồi thông báo DAST sạch.
- Quét branch fix nhưng deploy branch khác.
- Tạo ticket không owner rồi coi như rủi ro đã được xử lý.
- Tự chấp nhận rủi ro thay cho người có thẩm quyền.
- Gắn remediation state CLOSED ngay sau khi merge, chưa deploy/retest.

## 25. Hàng đợi triage và cách ưu tiên công việc xác minh

Một hàng đợi tốt không phải FIFO tuyệt đối. Có thể phân lớp:

- **Urgent incident/active exploit indicators:** ngay lập tức chuyển on-call/incident.
- **High-impact unverified findings:** xác minh sớm vì hậu quả nếu đúng lớn.
- **Known exploited applicable CVEs:** ưu tiên xác định phiên bản/deployment và kế hoạch giảm thiểu.
- **Fresh high-confidence SAST/DAST findings:** xử lý theo owner và SLA.
- **Repeat alerts từ lỗi đã xác nhận:** link canonical, không tạo thêm backlog trùng.
- **No-owner findings:** escalation song song, không chờ vô hạn.
- **Older low-risk findings:** review theo lịch, không ẩn khỏi dashboard.
- **Scanner health/coverage gaps:** tạo ticket vận hành scanner độc lập.

### 25.1. Triage backlog cần hai “tuổi”

- **Alert age:** thời gian kể từ lần đầu phát hiện.
- **Owner/verification latency:** thời gian chưa được gán hoặc chưa có kết luận.

Một ticket đã có tuổi 60 ngày không tự thành Critical, nhưng **độ trễ do không có owner** cần được đo và chuyển cấp. Khi một CVE mới được đưa vào KEV hoặc dữ liệu business thay đổi, đánh giá priority lại ngay thay vì chờ chu kỳ thường lệ.

### 25.2. Đừng ưu tiên chỉ theo lượng findings

Một module có 200 warnings INFO có thể ít rủi ro hơn một API có **một BOLA confirmed** làm lộ dữ liệu khách hàng. Mục tiêu không phải “đóng nhiều alert nhất” mà là **giảm rủi ro thực, cải thiện coverage và ngăn tái phát root cause**.

## 26. Chỉ số theo dõi quy trình finding triage

| Chỉ số | Cách đọc | Bẫy cần tránh |
|---|---|---|
| **Time to assign** | Từ intake đến owner nhận trách nhiệm | Ticket auto-assign vào hộp thư không ai đọc |
| **Time to validate** | Từ intake đến verdict có evidence | Tăng tốc bằng cách auto false-positive |
| **Confirmed findings open** | Rủi ro thật chưa giải quyết | Không tính risk accepted là đã fix |
| **False positive rate** | Tỷ lệ alerts thực sự sai sau review | Mẫu không đại diện, thiếu verification |
| **Duplicate ratio** | Alerts trùng root cause đã gộp có căn cứ | Auto-merge che nhiều instances |
| **Time to mitigate** | Đến khi compensating control verified | Mitigation không là root fix |
| **Time to remediate** | Đến khi fix deploy/verified | Đóng sau merge làm số đẹp giả |
| **Reopen rate** | Tỷ lệ fixes tái kiểm fail hoặc tái phát | Phụ thuộc coverage/retest rigor |
| **Overdue confirmed risks** | Lỗ hổng quá hạn theo policy | SLA không áp cho mọi asset giống nhau |
| **Scanner health/coverage** | Tool success, supported paths, auth roles | 0 alert sau scan lỗi |
| **Evidence completeness** | Ticket có build, steps, expected/observed | Đủ metadata nhưng thiếu impact |
| **Owner acknowledgment rate** | Ticket được owner phản hồi đúng hạn | Auto acknowledgment |
| **Accepted-risk expiry rate** | Ngoại lệ còn hạn/đã review | Ngoại lệ vĩnh viễn không owner |

### 26.1. Công thức đo đúng theo tập xác định

~~~text
AssignmentWithinSLO =
    count(findings acknowledged within approved owner SLO)
    -------------------------------------------------------
    count(findings requiring assignment in that time window)

VerificationCompleteness =
    count(findings with reviewed verdict and evidence)
    -------------------------------------------------
    count(findings requiring verification)

ScannerCoverage =
    count(required scanner/test jobs successfully executed)
    -------------------------------------------------------
    count(required jobs in scoped pipeline)
~~~

**Mỗi mẫu số phải được giải thích.** Không cộng những case **OUT_OF_SCOPE** hoặc **NOT_APPLICABLE** vào “đã xác minh lỗ hổng” một cách sai lệch; có thể theo dõi chúng bằng chỉ số riêng.

### 26.2. Ví dụ dashboard giả lập

~~~text
Period: demo sprint 1
Intake: 30 raw alerts
  8 linked to existing canonical issues
  4 false positives with reviewed evidence
  2 scanner incomplete / missing context
  6 confirmed findings
  10 still investigating

Owner status:
  24 have acknowledged coordinating owner
  6 awaiting assignment/escalation

Remediation:
  2 confirmed fixes deployed and retested
  1 temporarily mitigated, not root-fixed
  3 planned/in progress
~~~

**Không lấy số liệu giả trên làm benchmark.** Trong thực tế, dashboard phải hiển thị **raw occurrences và canonical findings** riêng để tránh đếm trùng.

## 27. Kiểm soát thay đổi severity, owner và verdict

Mỗi thay đổi có thể làm lệch báo cáo và release gate, do đó cần:

1. **Ai** thay đổi, quyền gì.
2. **Từ giá trị nào sang giá trị nào**, thời điểm.
3. **Vì sao** có căn cứ mới.
4. **Evidence link** hoặc policy exception.
5. **Reviewer/approver** khi chuyển từ confirmed sang false positive hoặc hạ rủi ro.
6. **Những scan runs, deployments và services** bị ảnh hưởng.
7. **Escalation/notification** tới team liên quan.
8. **Khả năng revert/reopen** khi evidence thay đổi.

**Không cho phép status suppression ẩn khỏi audit log**. Một thay đổi rule pack cũng cần version và test rule regression.

### 27.1. Người dùng báo lỗi và team phản đối

Nếu service team khẳng định “không có khả năng khai thác” còn AppSec chưa thấy proof:

- Yêu cầu **điều kiện bảo vệ cụ thể** (authorization, configuration, transaction, egress, parameterization).
- Kiểm **tất cả đường đi** của guard, không chỉ happy path.
- Tái hiện bằng fixture/role đúng.
- Dùng peer review đối với findings rủi ro lớn.
- Không mặc định “security đúng vì scanner nói vậy” hoặc “developer đúng vì biết code”.
- Ghi quyết định với reviewer và phần chưa biết.

## 28. Các sai lầm phổ biến trong tiếp nhận và xác minh

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Đếm mỗi alert thành một lỗ hổng | Backlog phình, trùng việc | Correlate occurrences/instances |
| Gộp mọi alert cùng CWE | Che bug ở nhiều sink | Review root cause và affected asset |
| Chỉ dựa severity của scanner | Ưu tiên lệch | Severity + exposure + threat + business |
| Tự hạ High vì DAST không tái hiện | Có thể thiếu role/feature/worker | Ghi INCONCLUSIVE, kiểm preconditions |
| 403 được coi là PASS cho write | Có thể DB đã commit | Assert side effects |
| Dismiss false positive vì đã bật WAF | Root vulnerability vẫn có thể tồn tại | Ghi mitigated và residual risk |
| Để ticket không owner | Không ai sửa hoặc retest | Escalation và coordinating owner |
| Gán người commit cuối là owner | Sai trách nhiệm triển khai | Service catalog/on-call mapping |
| Đóng ngay khi merge PR | Runtime chưa cập nhật | Deploy + retest |
| Scanner crash nhưng gate xanh | Coverage giả | SCAN_INCOMPLETE |
| Chấp nhận rủi ro không có hạn | Ngoại lệ vĩnh viễn | Phê duyệt, expiry, review |
| Paste token/PII vào ticket | Tạo security incident mới | Redact + restricted evidence |
| Đồng nhất EPSS với CVSS | Sai ý nghĩa likelihood/severity | Ghi định nghĩa và version |
| Coi CWE là CVE | Gắn sai danh mục | Tách weakness class vs identifier |
| CVE nằm KEV nhưng package không deploy | Báo ưu tiên sai | Kiểm applicability |
| Chạy active scan ngoài scope | Gây tác động không được phép | Scope + approval + test lab |
| Không làm positive baseline | Negative tests 401 giả PASS | Dùng hai identities/fixtures |
| Rule suppression quá rộng | Ẩn lỗi mới | Scope hẹp, owner, review date |
| Có kết quả AI thì tự đóng finding | False negative nghiêm trọng | Human approval + evidence |

## 29. Bài tập tình huống và hướng giải

### Bài A — Ba scanners báo cùng SQL sink

**Tình huống:** Semgrep và CodeQL báo cùng một hàm nối SQL, ZAP thấy lỗi SQL ở endpoint tương ứng.

**Đáp án:** Kiểm cùng build và flow. Có thể gộp thành **một canonical vulnerability instance** với ba occurrences nhưng giữ đủ provenance, không tự lấy ba cảnh báo làm mức severity cao hơn.

### Bài B — Finding không có owner

**Tình huống:** Team cũ đã giải thể, code owner còn nhưng production do team khác chạy.

**Đáp án:** Xác minh service catalog/deployment và gán coordinating owner chịu trách nhiệm sản xuất, escalation cho engineering manager nếu chưa rõ. Không giao tự động cho người commit cuối.

### Bài C — DAST không tái hiện XSS SAST báo

**Tình huống:** ZAP dùng session guest, XSS chỉ ở admin workflow.

**Đáp án:** Test chưa đủ precondition. Ghi **INCONCLUSIVE/COVERAGE_GAP**, không false positive; thiết kế test tài khoản admin giả nếu được cấp quyền.

### Bài D — BOLA trả 403 nhưng dữ liệu B đổi

**Tình huống:** User A gửi PATCH B, API trả 403 nhưng event queue vẫn có job update B.

**Đáp án:** **CONFIRMED unauthorized side effect** nếu policy không cho và đã xác minh ownership. Ưu tiên theo tác động, sửa ordering guard và retest DB/queue.

### Bài E — Rule xem URL parameter là SSRF

**Tình huống:** Có client HTTP lấy URL từ DB, nhưng egress proxy chỉ cho exact test sink, không theo redirect.

**Đáp án:** Xem risk: code path có thể vulnerable-by-design nhưng có effective compensating controls. Ghi evidence mitigation; không auto false positive hoặc khẳng định source an toàn cho mọi deployment.

### Bài F — CVE high CVSS nằm trong test dependency

**Tình huống:** Library vulnerable chỉ được dùng trong test runner, không nằm trong production artifact.

**Đáp án:** Xác minh SBOM/build/deploy. Nếu chính xác không áp dụng production, ghi **NOT_APPLICABLE** cho deployment ấy, nhưng vẫn kiểm security của test infrastructure khi liên quan.

### Bài G — EPSS thấp với BOLA tự phát triển

**Tình huống:** Trưởng nhóm hỏi điểm EPSS của lỗi BOLA chưa có CVE.

**Đáp án:** EPSS là mô hình cho **CVE**, không có điểm EPSS tự động cho một CWE hoặc logic bug chưa có CVE. Đánh giá theo impact/reachability/asset và policy.

### Bài H — Finding đã merged fix

**Tình huống:** Developer merge patch, scanner PR xanh, nhưng staging/prod vẫn build cũ.

**Đáp án:** Để **FIX_MERGED**; không đóng. Sau deploy đúng artifact, independent retest mới tiến tới CLOSED_VERIFIED.

### Bài I — Team chấp nhận rủi ro qua comment

**Tình huống:** Developer ghi “won't fix” nhưng không có risk owner/expiry.

**Đáp án:** Chưa phải risk acceptance hợp lệ. Cần phê duyệt có thẩm quyền, scope, residual risk, compensating controls và ngày xem lại.

### Bài J — ZAP confidence High

**Tình huống:** ZAP đánh confidence High cho một error disclosure trên trang tài liệu demo.

**Đáp án:** High confidence của tool không tự thành confirmed vulnerability. Kiểm nội dung public và xem đó là literal tutorial hay live error.

### Bài K — Scan không có alerts

**Tình huống:** CodeQL database extraction bị lỗi nhưng CI job vẫn xanh nhờ continue-on-error.

**Đáp án:** **SCAN_INCOMPLETE**; sửa pipeline và không ghi “CodeQL 0 findings”.

### Bài L — Lỗi nghiêm trọng nhưng chưa đủ bằng chứng

**Tình huống:** SAST nghi có cross-tenant data leak, chưa có tenant B fixture.

**Đáp án:** Đánh **verification priority cao**, tạo fixture được phê duyệt, có owner và hạn. Không gắn CONFIRMED giả hoặc FALSE_POSITIVE vội.

### Bài M — Security và Dev không thống nhất

**Tình huống:** AppSec thấy đường XSS; dev cho rằng template auto escaping đã xử lý.

**Đáp án:** Đọc cụ thể output context, template API và rendered browser result; dùng marker vô hại, có peer review và lưu evidence. Không giải quyết bằng bỏ phiếu theo chức danh.

### Bài N — Fix một shared helper

**Tình huống:** Shared SQL helper đã được sửa, nhưng một service còn dùng version thư viện cũ.

**Đáp án:** Kiểm từng consuming service và deploy artifact; không đóng group trước khi tất cả affected instances có retest hoặc ngoại lệ được phê duyệt.

### Bài O — Triage thấy dấu hiệu truy cập dữ liệu thật

**Tình huống:** Khi phân tích bug report, log production cho thấy tài khoản lạ đã đọc hóa đơn không thuộc quyền.

**Đáp án:** Chuyển **incident response** ngay theo chính sách, bảo vệ evidence. Vẫn mở vulnerability root-cause ticket, nhưng không tiếp tục tự khai thác production.

## 30. Câu hỏi tự đánh giá

**Câu 1.** Alert khác confirmed vulnerability thế nào?

**Đáp án:** Alert là tín hiệu; confirmed vulnerability có bằng chứng đủ trong context và policy.

**Câu 2.** Vì sao severity và priority phải tách?

**Đáp án:** Severity đánh tác động kỹ thuật; priority xét reachability, threat, asset, urgency và nguồn lực theo policy.

**Câu 3.** Có thể merge findings chỉ vì cùng CWE không?

**Đáp án:** Không, phải xác minh cùng vulnerability instance hoặc root cause.

**Câu 4.** Một assignment được coi hoàn tất khi nào?

**Đáp án:** Khi có coordinating owner xác nhận nhận việc, scope, next action, deadline và escalation path.

**Câu 5.** CodeQL trace tự chứng minh exploitability không?

**Đáp án:** Không; phải xem reachable path, guard và runtime context.

**Câu 6.** ZAP Risk=High có nghĩa triage CONFIRMED không?

**Đáp án:** Không. Risk và Confidence khác nhau, verdict cần evidence.

**Câu 7.** Tại sao cần positive baseline cho negative authz test?

**Đáp án:** Để biết đúng session/resource tồn tại; tránh toàn bộ requests lỗi 401/404 giả PASS.

**Câu 8.** EPSS đo điều gì?

**Đáp án:** Dự báo xác suất một CVE được khai thác trong thực tế trong 30 ngày tới theo mô hình FIRST.

**Câu 9.** CWE khác CVE thế nào?

**Đáp án:** CWE là loại điểm yếu; CVE là định danh lỗ hổng công bố cụ thể.

**Câu 10.** Fix merged đã đủ close finding chưa?

**Đáp án:** Chưa, cần deploy đúng version và retest theo scope.

**Câu 11.** Chấp nhận rủi ro có phải false positive?

**Đáp án:** Không; xác nhận rủi ro thật và chấp nhận với thẩm quyền, lý do, hạn, residual risk.

**Câu 12.** Scanner không chạy nhưng pipeline xanh có được tính 0 finding không?

**Đáp án:** Không. Đó là scan incomplete hoặc coverage gap.

**Câu 13.** Khi nào phải ưu tiên incident process?

**Đáp án:** Khi có dấu hiệu khai thác/xâm phạm thực tế hoặc bí mật thật bị lộ, theo policy ứng cứu.

**Câu 14.** Triage ticket cần bảo vệ evidence thế nào?

**Đáp án:** Redact tokens/PII, restricted link, version và timestamps, lưu người review.

**Câu 15.** Sau false positive dismissal, thay ruleset/code thì nên làm gì?

**Đáp án:** Review suppression, evidence và assumptions; mở lại nếu không còn đúng.

## 31. Checklist tiếp nhận, phân công và xác nhận

- [ ] Xác định đúng module, service, repository/deploy, build, commit và environment.
- [ ] Xác nhận Semgrep/CodeQL/ZAP jobs đã chạy thành công; có scan ID và ruleset.
- [ ] Ghi rõ tool version, query/rule ID, source location hoặc URL/method/parameter.
- [ ] Không suy 0 alerts thành an toàn khi coverage thiếu.
- [ ] Bảo vệ raw evidence; không paste secrets/PII vào public tickets.
- [ ] Raw reports được coi là dữ liệu không tin cậy, không tự chạy payload.
- [ ] Đã chuẩn hóa weakness candidate, severity, confidence và status riêng.
- [ ] Đã kiểm hiện tượng giống nhau có cùng root cause hay không.
- [ ] Mọi duplicate link về canonical issue, không xóa scan provenance.
- [ ] Có **một coordinating owner** thực sự nhận trách nhiệm.
- [ ] Ownership có service/runtime owner, code maintainer và security triager.
- [ ] Nếu chưa có owner, có escalation owner/timebox.
- [ ] Có reproduction steps, preconditions, expected và observed rõ ràng.
- [ ] Có baseline dương tính cho negative authorization tests.
- [ ] SAST source→sink→guard được kiểm trên build phù hợp.
- [ ] DAST request/response/session/role/tenant và side effects được kiểm.
- [ ] Không dùng payload phá dữ liệu thật hoặc quét ngoài scope.
- [ ] Verdict false positive có evidence, reviewer và suppression hữu hạn.
- [ ] Inconclusive/needs info có người phụ trách và bước tiếp theo.
- [ ] CWE/CVE/CVSS/EPSS/KEV được dùng đúng định nghĩa và applicability.
- [ ] Severity, confidence, verification priority, remediation priority được tách.
- [ ] SLA/triage deadlines chỉ dùng theo chính sách tổ chức.
- [ ] Risk acceptance có approver, scope, residual risk, expiry và triggers.
- [ ] Fix có root-cause correction và regression tests.
- [ ] Version deployed đúng asset bị ảnh hưởng, không chỉ merged.
- [ ] Retest độc lập đã chạy trên đúng build và kịch bản.
- [ ] No unauthorized side effect và positive use case vẫn hoạt động.
- [ ] CI/CD gate phân biệt FAIL, REVIEW, INCOMPLETE, PASS và exception.
- [ ] Đóng finding có evidence và lịch sử, có thể reopen.
- [ ] Scanner health, time to assign, time to validate và unresolved risks được theo dõi.
- [ ] Nếu có dấu hiệu incident, đã dùng quy trình IR thay vì backlog thường.

## Tài liệu tham khảo

- [NIST SP 800-218 — Secure Software Development Framework (SSDF) 1.1](https://csrc.nist.gov/pubs/sp/800/218/final) — các practice **Respond to Vulnerabilities** và phản hồi theo quy trình SDLC.
- [NIST NCCoE — Mapping SSDF to DevSecOps](https://pages.nist.gov/nccoe-devsecops/mapping-ssdf.html) — RV.1 xác định/xác nhận, RV.2 đánh giá/ưu tiên/khắc phục, RV.3 phân tích root cause.
- [OWASP DSOMM — Simple false positive treatment](https://dsomm.owasp.org/activity-description?activityName=Simple+false+positive+treatment&dimension=Test+and+Verification&level=1&subDimension=Consolidation&uuid=c1acc8af-312e-4503-a817-a26220c993a0) — triage false positives và tài liệu quyết định.
- [FIRST — CVSS v4.0 Specification](https://www.first.org/cvss/v4.0/specification-document) — Base, Threat, Environmental, Supplemental và vector.
- [FIRST — CVSS v4.0 User Guide](https://www.first.org/cvss/v4.0/user-guide.html) — áp metrics trong context.
- [FIRST — Exploit Prediction Scoring System (EPSS)](https://www.first.org/epss/) — dự báo xác suất khai thác CVE trong 30 ngày.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — các CVEs đã được xác định có khai thác.
- [MITRE CWE](https://cwe.mitre.org/) — danh mục loại điểm yếu.
- [CVE Program](https://www.cve.org/) — định danh lỗ hổng công bố.
- [OWASP ZAP — Alerts](https://www.zaproxy.org/docs/desktop/start/features/alerts/) — Risk/Confidence, evidence và các alert fields.
- [OWASP ZAP — Alert Details](https://www.zaproxy.org/docs/alerts/) — rule IDs, phạm vi passive/active.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — xác định scope, jobs và scan state.
- [Semgrep Documentation](https://semgrep.dev/docs/) — kết quả SAST/rules/triage.
- [CodeQL Documentation](https://codeql.github.com/docs/) — data-flow, query và findings.
- [GitHub — Resolving code scanning alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) — dismissal reasons và audit trail.
- [SARIF Specification — OASIS](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — định dạng trao đổi kết quả static analysis.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — lập kế hoạch và bằng chứng kiểm thử bảo mật.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — mặc định từ chối và quyền ở server.

**Ghi nhớ:** **tiếp nhận** là đảm bảo alert có provenance, version và bằng chứng; **phân công** là xác định người chịu trách nhiệm, hạn và tuyến escalation; **xác nhận** là đối chiếu source, sink, guards, runtime behavior và policy trước khi gắn verdict. Đừng nhập nhằng **confidence, severity, priority**, đừng xóa bằng chứng khi deduplicate, đừng gọi mitigation tạm là fix và đừng đóng chỉ sau khi merge. Quy trình hiệu quả dùng **Semgrep/CodeQL** làm tín hiệu phân tích mã và **ZAP/integration tests** để chứng minh hành vi trong môi trường được phép, rồi theo dõi fix, deploy, independent retest và quality gates CI/CD với trạng thái có thể kiểm toán.
