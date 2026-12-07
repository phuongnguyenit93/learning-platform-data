# Đánh giá độ bao phủ và dọn toàn bộ dữ liệu, tài khoản, môi trường

## 1. Mục tiêu và sản phẩm bàn giao của bài thực hành

Một đợt thực hành SAST/DAST **chưa hoàn tất** chỉ vì Semgrep, CodeQL và OWASP ZAP đã tạo ra báo cáo. Nhóm còn phải chứng minh các phép kiểm **đã bao phủ những tài sản, đoạn mã, route, HTTP method, vai trò và trạng thái nghiệp vụ nào**; sau đó thu hồi các **dữ liệu giả, tài khoản test, thông tin xác thực và tài nguyên hạ tầng** được tạo riêng cho đợt thực hành.

Nếu kết thúc với bảng “0 High alerts” nhưng ZAP chưa đăng nhập vào API, đây là **khoảng trống bằng chứng**. Nếu test đã hoàn tất nhưng còn tài khoản thử có quyền cao, object storage chứa bài nộp giả, queue jobs chưa dừng hoặc cloud sandbox còn chạy, đây là **rủi ro vận hành còn tồn tại**. Ngược lại, xóa hết môi trường **trước khi lưu bằng chứng cần thiết** có thể khiến đội không tái hiện được lỗi và không đáp ứng quy trình kiểm toán.

Bài này nằm trong chương **Bài thực hành** của module `DEVSECOPS_SAST_DAST`. Học viên phải kết hợp kiến thức về **phân tích bảo mật tĩnh SAST (Semgrep, CodeQL)**, **kiểm thử động DAST (OWASP ZAP)** và **CI/CD** để làm hai việc gắn liền nhau:

1. **Đánh giá độ bao phủ** dựa trên một danh mục kiểm soát bắt buộc và bằng chứng đã thực thi, thay vì đếm alerts.
2. **Dọn dẹp có kiểm soát** toàn bộ tài nguyên **do lab tạo, nằm trong quyền sở hữu/ủy quyền của lab**, đồng thời giữ phần bằng chứng được phép lưu và bảo vệ dữ liệu nhạy cảm.

### Kết quả học tập

Sau bài này, bạn có thể:

- Lập inventory assets, source modules, API operations, roles, tenants, state và test fixtures cần được kiểm.
- Phân biệt `declared`, `in-scope`, `discovered`, `reached` và `verified`, kể cả khi scan chỉ hoàn tất một phần.
- Đánh giá phạm vi SAST theo repository/module/language/file/ruleset và DAST theo route × method × identity × resource state × assertion.
- Tính coverage bằng **mẫu số cố định**, nêu rõ exclusions, `N/A`, tool errors và thời hạn của số liệu.
- Đọc scan/report từ Semgrep, CodeQL, ZAP mà không suy diễn “0 alerts = không có lỗi”.
- Chuẩn bị và sử dụng dữ liệu/tài khoản test theo **run ID**, hạn chế tác động và truy cập ngoài scope.
- Liên kết finding với commit/build, rule/scan policy, môi trường và bằng chứng kiểm tra.
- Xây một **cleanup manifest** và sơ đồ phụ thuộc để thu hồi dữ liệu, session, tài khoản, secrets và sandbox đúng thứ tự.
- Kiểm chứng **không còn tài nguyên thử có thể truy cập**, không chỉ tin exit code của lệnh xóa.
- Báo cáo kết quả theo `PASS`, `FAIL`, `INCONCLUSIVE`, `CLEANUP_PENDING` hoặc `CLEANUP_FAILED` với chủ sở hữu và hành động kế tiếp.

### Sản phẩm bàn giao

| Mã | Sản phẩm | Điều kiện đạt |
| --- | --- | --- |
| **D1** | Phạm vi và quyền kiểm thử | Có owner, môi trường, assets, kỹ thuật và đường cấm |
| **D2** | Ma trận coverage trước–sau | Có mẫu số, scenario IDs, vai trò và bằng chứng |
| **D3** | Báo cáo scanner/tool health | Biết run completed/partial/canceled/error |
| **D4** | Bảng finding/triage và giới hạn | Không đồng nhất raw alerts với confirmed defects |
| **D5** | Manifest tài nguyên lab | Có run ID, loại tài nguyên, owner, vị trí và kế hoạch xóa |
| **D6** | Cleanup execution record | Ghi các bước, approvals, outcome và lỗi |
| **D7** | Cleanup verification evidence | Kiểm được tài nguyên thuộc run đã biến mất/thu hồi hiệu lực |
| **D8** | Biên bản kết thúc | Nêu coverage, residual risk, dữ liệu giữ lại đúng phép và blockers |

**Không yêu cầu** tạo hạ tầng thật, mua tài khoản cloud, gửi request tới production hay thực thi lệnh xóa trong bài đọc này. Mọi hostname, dữ liệu và ID sau đây là **giả định**. Chỉ chạy lab trên môi trường riêng đã có sự cấp phép cụ thể.

## 2. Ranh giới an toàn và thuật ngữ “dọn toàn bộ”

### 2.1. Dọn toàn bộ không phải xóa mọi thứ nhìn thấy

Trong bài này, “dọn toàn bộ” nghĩa là:

> Thu hồi hoặc xóa tất cả tài nguyên **do chính lần lab tạo ra hoặc được cấp quyền quản lý cho lần lab**, và xác minh không còn quyền truy cập hoặc dữ liệu thử ngoài mức lưu giữ được phê duyệt.

Nó **không** có nghĩa xóa database dùng chung, tài khoản của người khác, namespace ngoài scope, audit trail bắt buộc, logs thuộc incident đang điều tra, hoặc file trên máy mà không biết owner.

Một quy tắc thực thi:

```text
MAY_DELETE(resource) only if:
  environment == approved_isolated_lab
  AND run_id == expected_run_id
  AND resource_owner == expected_lab_owner
  AND explicit_cleanup_permission == true
  AND dependencies/retention reviewed

otherwise:
  STOP -> inventory + owner review
```

**Không suy quyền xóa từ quyền đọc.** Tài khoản scanner thường chỉ cần đọc hoặc gửi các test requests được phép; tài khoản cleanup có quyền phá hủy phải được kiểm soát độc lập, sống ngắn hạn và giới hạn resource selectors.

### 2.2. Bốn loại tài sản phải phân biệt

| Loại | Ví dụ | Xử lý cuối lab |
| --- | --- | --- |
| **Lab-owned ephemeral** | Test tenant, fake student accounts, preview namespace | Dọn/thu hồi và xác minh |
| **Shared infrastructure** | Cluster Kubernetes chung, database server shared | **Giữ nguyên**; chỉ xóa tài nguyên riêng của run |
| **Evidence retained by policy** | Redacted report, finding ticket, audit log | Giữ trong kho được cấp phép, có retention |
| **External/third-party** | IdP thật, email provider, payment gateway | Không truy cập/xóa ngoài quyền; dùng test sandbox hoặc owner handoff |

Việc giữ **evidence được phép** khác với để nguyên test secret hoặc live token. Có thể phải lưu một phần báo cáo đã khử nhạy cảm để chứng minh kiểm thử, đồng thời **revoke credentials** và xóa raw session captures theo chính sách.

### 2.3. Không làm sạch dấu vết của sự cố

Nếu trong lab phát hiện truy cập ngoài phạm vi, lộ dữ liệu thật, destructive test chạy sai hoặc có incident chưa đóng, **dừng cleanup phá hủy theo quy trình thông thường** và báo chủ hệ thống/AppSec. Có thể cần cách ly tài nguyên, thu hồi quyền ngay nhưng vẫn bảo toàn bằng chứng phục vụ điều tra. Chỉ tiếp tục thao tác phá hủy khi được người có thẩm quyền hướng dẫn.

### 2.4. Các thao tác bị cấm trong bài

- Không quét/xóa production hoặc origin không được cấp phép.
- Không dùng `rm -rf` với glob không kiểm soát; không dùng `docker system prune -a --volumes` trên máy dùng chung.
- Không xóa namespace, database, bucket hoặc cloud account theo tiền tố mơ hồ.
- Không gửi thử email, thanh toán hay webhook tới người nhận thật.
- Không xóa service account dùng chung, signing keys, CI secrets chung.
- Không cố làm sạch “0 tài nguyên” bằng cách xóa cả hệ thống log/audit.
- Không tuyên bố cleanup PASS trước khi kiểm chứng thực tế.

## 3. Bối cảnh lab mẫu: ứng dụng học tập có SAST và DAST

### 3.1. Kiến trúc giả định

Ứng dụng `learning-lab` chạy riêng trong môi trường `preview` có:

- Web UI `https://lp-lab.example.test/app`.
- Java/Spring Boot API `https://lp-lab.example.test/api`.
- PostgreSQL chứa user, enrollment, lesson, submission, grade.
- Object storage chứa tệp bài nộp giả.
- Redis/cache chứa session hoặc permission cache.
- Worker/queue cho scanning/upload/export jobs.
- Fake SMTP hoặc mail sink; **không có email thật**.
- Một IdP/test realm riêng hoặc cơ chế login test được owner cấp phép.
- Repo Java, cấu hình CI, mã frontend và dependency manifests.

```mermaid
flowchart TD
    CI["CI test run & approval"] --> SRC["Git source snapshot"]
    SRC --> SAST["Semgrep / CodeQL"]
    CI --> ENV["Isolated preview environment"]
    ENV --> APP["Spring API + frontend"]
    APP --> DB["Postgres fixtures"]
    APP --> OBJ["Object storage test prefix"]
    APP --> CACHE["Redis / session"]
    APP --> Q["Queue + worker"]
    APP --> MAIL["Fake mail sink"]
    CI --> ZAP["ZAP + authorized API assertions"]
    ZAP --> APP
    SAST --> EV["Protected evidence store"]
    ZAP --> EV
    ENV --> MAN["Resource inventory by run ID"]
    MAN --> CLEAN["Authorized cleanup & verification"]
```

### 3.2. Danh tính và nguồn dữ liệu được cấp phép

| Identity | Vai trò | Tenant | Tài nguyên giả |
| --- | --- | --- | --- |
| `studentA-run042` | STUDENT | `school-lab-042` | Submission A |
| `studentB-run042` | STUDENT | `school-lab-042` | Submission B |
| `teacherX-run042` | TEACHER | `school-lab-042` | Course X, lessons |
| `teacherY-run042` | TEACHER | `school-other-042` | Course Y |
| `guest` | Unauthenticated | Không | Public lessons only |
| `cleanup-run042` | Ephemeral cleanup identity | Lab sandbox only | Tài nguyên gắn `run_id=lab-042` |

Không bao giờ cấp quyền cleanup cho `studentA` hay scanner user. Để kiểm cross-tenant, tạo hai tenant **đều do lab sở hữu**; không cần truy cập dữ liệu của một tenant thật.

### 3.3. Ví dụ phạm vi

```yaml
assessment_scope:
  run_id: "lab-042"
  environment: "isolated-preview"
  approved_origin: "https://lp-lab.example.test"
  target_commit: "record-actual-sha"
  target_artifact_digest: "record-actual-digest"
  allowed_read_paths:
    - "/api/lessons"
    - "/api/submissions/{id}"
    - "/api/grades/{id}"
    - "/api/me"
  excluded_from_active_tests:
    - "/api/payments"
    - "/api/admin"
    - "/api/notifications/send"
    - "/api/submissions/bulk-delete"
  permitted_identities:
    - "studentA-run042"
    - "studentB-run042"
    - "teacherX-run042"
    - "teacherY-run042"
  restrictions:
    - "No production data"
    - "No real email/SMS/payment"
    - "Bounded request and time budget"
    - "Only lab-owned resources may be cleaned up"
```

Đây là **mẫu policy nội bộ**, không phải cú pháp ZAP Automation Framework chạy trực tiếp. `record-actual-*` phải được thay từ build/run thực; không bịa provenance sau khi kiểm.

## 4. Chuẩn bị lab: quyền, bằng chứng và tiêu chí dừng

### 4.1. Preflight bắt buộc

Trước bất kỳ hoạt động có tác động:

1. Xác nhận chủ sở hữu của môi trường và phạm vi cấp phép bằng ticket/chứng từ phù hợp.
2. Xác minh hostname/IP/cluster/project/context đang là **lab**, không phải production.
3. Kiểm tài khoản scanner/test có quyền tối thiểu; tài khoản cleanup tách riêng.
4. Chốt versions: source commit, build digest, Semgrep CLI/ruleset, CodeQL CLI/database/query pack, ZAP version/scan plan.
5. Chốt API/scenario inventory, role/tenant matrix và các exclusions.
6. Seed tài nguyên giả có **run_id và owner label**, lấy IDs từ output seed, không dùng ID cứng toàn hệ thống.
7. Lưu manifest tài nguyên dự kiến trong bộ hồ sơ thực hành được phê duyệt.
8. Kiểm trạng thái API, login canary và các positive controls.
9. Đặt giới hạn thời gian, concurrency, requests, queue depth và điều kiện dừng.
10. Chọn nơi lưu bằng chứng đã khử nhạy cảm cùng retention, người được xem.

Không tiến hành active scan khi chưa xác nhận `/api/me` phản hồi đúng test identity. Nếu session hết hạn giữa scan, các assertions sau đó **không tự động được tính là đã verified**.

### 4.2. Các tiêu chí dừng

| Tình huống | Hành động |
| --- | --- |
| Phát hiện traffic đến origin ngoài scope | Dừng và báo owner; bảo toàn evidence |
| Scanner gửi method không được phép | Dừng active scan, review scan config |
| Dịch vụ staging có 5xx/latency bất thường | Dừng hoặc giảm tải theo runbook |
| Test account bị lock hoặc mất phiên | Không tiếp tục báo coverage; sửa auth test |
| Fixture bị thay owner, thiếu hoặc xóa sớm | INCONCLUSIVE cho scenario đó |
| Incident/lộ thông tin thật | Kích hoạt quy trình sự cố, không xóa dấu vết |
| Cleanup selector trỏ ra ngoài run ID | Dừng cleanup, review quyền và target |
| Cleanup phát hiện tài nguyên owner không rõ | Handoff chủ hệ thống, không đoán |

### 4.3. Không biến công cụ thành nguồn phê duyệt

ZAP Context/Scope, Semgrep file globs hay CodeQL source database chỉ là **cấu hình kỹ thuật**, không tự cấp quyền quét. Một URL được import OpenAPI hoặc xuất hiện từ frontend cũng không mặc nhiên thuộc scope được phép. Lệnh cleanup “chạy thành công” cũng không chứng minh nó được phép xóa những tài nguyên đó.

## 5. Quản lý một Run Manifest xuyên suốt lab

### 5.1. Các trường bắt buộc

| Trường | Ví dụ | Vì sao |
| --- | --- | --- |
| `run_id` | `lab-042` | Namespace tài nguyên và evidence |
| `run_owner` | `appsec-lab-team` | Người chịu trách nhiệm |
| `environment` | `isolated-preview` | Ngăn nhầm production |
| `authorization_ref` | `LAB-APPROVAL-042` | Cơ sở quyền kiểm |
| `source_sha` | `record-actual-sha` | SAST provenance |
| `artifact_digest` | `record-actual-digest` | DAST deployment provenance |
| `policy_revision` | `scope-v3` | Khai mẫu số và exclusions |
| `dataset_revision` | `fixtures-v2` | Ổn định A/B ownership |
| `resources[]` | Danh sách lab-owned objects | Cleanup theo item |
| `expected_controls[]` | Scenario IDs | Đánh giá coverage |
| `evidence_retention` | Access, TTL, redaction | Không mất hoặc lộ bằng chứng |
| `cleanup_approval` | Identity và target | Xác minh quyền xóa |

### 5.2. Mẫu manifest minh họa

```yaml
lab_run:
  id: "lab-042"
  owner: "appsec-lab-team"
  authorization_ref: "LAB-APPROVAL-042"
  environment: "isolated-preview"
  source_sha: "record-actual-commit"
  artifact_digest: "record-actual-digest"
  scope_revision: "scope-v3"
  start_utc: "record-actual-time"
  evidence:
    storage_class: "restricted"
    redact_tokens: true
    retention_policy_ref: "security-test-evidence-policy"
resources:
  - type: "test_tenant"
    alias: "school-lab-042"
    owned_by_run: "lab-042"
    cleanup: "delete-after-tests"
  - type: "test_identity"
    alias: "studentA-run042"
    owned_by_run: "lab-042"
    cleanup: "disable-revoke-delete"
  - type: "database_fixtures"
    alias: "submission-A/B-run042"
    owned_by_run: "lab-042"
    cleanup: "delete-by-run-id"
  - type: "object_storage"
    alias: "lab-042/objects/"
    owned_by_run: "lab-042"
    cleanup: "delete-owned-prefix-and-versions"
  - type: "preview_environment"
    alias: "preview-lab-042"
    owned_by_run: "lab-042"
    cleanup: "teardown-after-evidence-and-identity-revoke"
```

**Đây không phải manifest có thể tự thực thi.** Không viết script tự duyệt mọi `resources[]` rồi xóa khi chưa có đối chiếu ownership, inventory và permissions. Một tài nguyên có nhãn trùng vẫn cần xác nhận đúng môi trường.

## 6. Bước thực hành A: tạo và kiểm fixture có thể dọn sạch

### 6.1. Vì sao seed data phải đi đôi với cleanup?

Test BOLA cần có hai chủ thể và tài nguyên có thật. Nếu chỉ gọi `GET /api/submissions/102` rồi nhận `404`, chưa thể biết hệ thống có kiểm quyền hay không: 102 có thể không tồn tại. Nếu resource được seed nhưng job khác đổi owner hoặc cleanup xóa giữa lúc scan, phép kiểm không còn tái lập.

Thay vì hardcode ID toàn cục, mỗi lab tạo **dữ liệu giả trong namespace riêng**:

```text
Run: lab-042
Tenant A: school-lab-042
Tenant B: school-other-042
User A: studentA-run042 (Tenant A)
User B: studentB-run042 (Tenant A)
User T: teacherX-run042 (Tenant A)
User Y: teacherY-run042 (Tenant B)

Submission A: generated id S-A; owner A; state SUBMITTED
Submission B: generated id S-B; owner B; state SUBMITTED
Grade B: generated id G-B; owner B; state PUBLISHED
Upload object: lab-042/submission-b/test-file.txt
Job: job-lab-042-export (fake worker, no real emails)
```

Các ID `S-A`/`S-B` chỉ là **alias logic**. Khi setup thật, lưu ID được cấp từ hệ thống vào manifest bảo vệ quyền, không đoán ID tuần tự hoặc dùng ID của người thật.

### 6.2. Precondition tối thiểu

| Kiểm soát | Kỳ vọng | Nếu thất bại |
| --- | --- | --- |
| `GET /api/me` bằng A | Subject A, Tenant A, STUDENT | Auth setup lỗi |
| `GET /api/me` bằng B | Subject B, Tenant A, STUDENT | Auth setup lỗi |
| A đọc Submission A | Allow; đúng owner/state | Fixture hoặc auth không hợp lệ |
| B đọc Submission B | Allow; đúng owner/state | Fixture hoặc auth không hợp lệ |
| T đọc Course X được phép | Allow; role/course mapping đúng | Enrollment setup lỗi |
| Y đọc Course X | Deny theo policy | Cần xem tenant isolation |
| DB có resource owner B | Có, record revision xác định | Seed data lỗi |
| Đối tượng trong storage prefix `lab-042/` | Đúng synthetic fixture | Kiểm origin và ownership |
| Fake mail sink không có email thật | Bảo đảm gửi thử không ra bên ngoài | Dừng workflow gây tác động |

**Chỉ sau khi các positive controls đạt** mới dùng negative tests để kết luận về authorization.

### 6.3. Mô hình seed và kiểm chứng

```text
BEGIN lab-042 setup
  generate unique test tenant aliases
  create test users with least privileges
  create synthetic course and enrollment
  create synthetic submissions A/B with explicit owners
  create synthetic grade, upload object, and optional job
  COMMIT owned fixtures
  read back through approved API
  check /api/me and positive owner controls
  record created resource IDs and versions
END setup
```

Không nên dựa vào một transaction JUnit sẽ **rollback** sau test để tạo fixture cho ZAP chạy qua HTTP ở process khác; scanner có thể không bao giờ thấy dữ liệu chưa commit. Setup phải phù hợp isolation, transaction và cleanup policy của môi trường.

### 6.4. Java test minh họa quyền theo object

```java
// Pseudocode-style Java test using project-specific helpers.
@Test
void ownerAndCrossOwnerPolicyWithDedicatedFixture() {
    LabFixture f = fixtureFactory.create("lab-042");
    try {
        assertEquals(f.studentA(),
            apiAs(f.studentA()).currentSubject());
        assertEquals(f.studentB(),
            apiAs(f.studentB()).currentSubject());

        assertEquals(200,
            apiAs(f.studentA()).getSubmission(f.submissionA()).status());
        assertEquals(200,
            apiAs(f.studentB()).getSubmission(f.submissionB()).status());

        // Contract may use 403 or 404; assert the documented denial.
        assertEquals(403,
            apiAs(f.studentA()).getSubmission(f.submissionB()).status());
        assertEquals(403,
            apiAs(f.studentB()).getSubmission(f.submissionA()).status());
    } finally {
        // Cleanup only this fixture run; may require a separate
        // authorized process after evidence has been preserved.
        f.recordCleanupNeeded();
    }
}
```

Đây là mã **minh họa cần project helpers** như `fixtureFactory` và `apiAs`; không phải file test chạy độc lập. Giá trị deny cần theo hợp đồng ứng dụng; `404` có thể là cách che giấu sự tồn tại nhưng phải có positive controls chứng minh object tồn tại. Một `finally` chỉ ghi nhu cầu cleanup, không cấp quyền xóa bừa tài nguyên.

### 6.5. Test data phải có tuổi thọ hữu hạn

Mỗi fixture có thời điểm tạo, owner, run ID, expected expiry và cleanup plan. Với dữ liệu có TTL hoặc jobs async, không để TTL tự xóa giữa scan mà không ghi nhận; nếu điều đó xảy ra, đánh dấu `INCONCLUSIVE` cho scenario có precondition hỏng.

## 7. Bước thực hành B: đánh giá độ bao phủ SAST

### 7.1. SAST coverage là gì?

Semgrep và CodeQL xem xét **mã nguồn và mô hình mã**, không trực tiếp đo request nào người dùng đã gửi. SAST coverage phải gắn với:

- Repositories và commits được yêu cầu kiểm.
- Ngôn ngữ, source sets/modules, generated code có liên quan.
- File/directory inclusion và exclusion.
- Ruleset/queries yêu cầu theo risk.
- Tool version, parse/extraction success và error count.
- Kết quả triage, suppression/baseline policy.

**Số alerts không phải độ bao phủ.** Một lần Semgrep báo 0 findings nhưng vô tình loại `src/main/java` khỏi scan có thể là một coverage failure.

### 7.2. Tạo source/module inventory

Giả sử repo có:

| Mã | Khu vực mã giả định | Ngôn ngữ | Rủi ro cần rà | Công cụ |
| --- | --- | --- | --- | --- |
| S-01 | API Controller | Java | Input/authorization boundaries | Semgrep + CodeQL |
| S-02 | Service/authorization | Java | BOLA/BFLA và trạng thái | Semgrep heuristics + review/CodeQL khi model phù hợp |
| S-03 | Repository | Java/SQL | SQL injection/data access | Semgrep + CodeQL |
| S-04 | Web frontend | TypeScript | XSS, redirect, secrets | Semgrep + CodeQL nếu language hỗ trợ |
| S-05 | IaC/deployment config | YAML/HCL | Misconfiguration, exposure | Semgrep rules phù hợp; thêm IaC tools theo policy |
| S-06 | Test fixtures | Java/JSON | Hardcoded test secrets, coverage contracts | Policy riêng; không tự exclude vô lý |
| S-07 | Generated/vendor files | Khác nhau | Source completeness/provenance | Review scope; không mặc định scan mọi thứ |
| S-08 | CI workflows | YAML | Injection, privileges/secrets | Config review/appropriate rules |

S-01–S-08 là **danh mục yêu cầu**, không phải bằng chứng đã chạy. Không tự tuyên bố CodeQL hỗ trợ mọi loại YAML/HCL hoặc mọi framework custom; query/model coverage phải được kiểm bằng tool/version thực tế.

### 7.3. Mẫu checklist trước scan

```text
SAST preflight:
  [ ] Checkout đúng commit và worktree được kiểm soát
  [ ] Semgrep CLI/engine version recorded
  [ ] Semgrep rule IDs + config revision recorded
  [ ] File include/exclude list reviewed
  [ ] CodeQL CLI/extractor/query pack version recorded
  [ ] CodeQL database generated from đúng commit/build context
  [ ] Language/module extraction coverage reviewed
  [ ] No parse/extractor/tool error silently treated as zero findings
  [ ] Baseline/suppressions are approved and versioned
  [ ] Required sample detection fixtures are evaluated
```

### 7.4. Ma trận kiểm tra SAST 16 mục

| ID | Kiểm tra | Kỳ vọng |
| --- | --- | --- |
| SAST-01 | Repo và exact commit | Đúng source revision |
| SAST-02 | Module Controller | Được lựa chọn phân tích |
| SAST-03 | Module Service | Được phân tích |
| SAST-04 | Module Repository | Được phân tích |
| SAST-05 | Frontend TypeScript | Có engine/config hỗ trợ hoặc gap công bố |
| SAST-06 | CI YAML | Có config review/rules phù hợp |
| SAST-07 | Semgrep ruleset | Version và rule IDs đầy đủ |
| SAST-08 | CodeQL query pack | Version và suite được ghi |
| SAST-09 | CodeQL database | Tạo từ đúng commit và build |
| SAST-10 | SAST exit/extraction health | Completed, không bỏ lỗi parse |
| SAST-11 | Positive rule fixture | Detector phát hiện mẫu cố ý vi phạm trong test |
| SAST-12 | Negative rule fixture | Detector không báo mẫu an toàn theo contract |
| SAST-13 | Generated/vendor exclusions | Có rationale và approval |
| SAST-14 | Findings baseline | Không âm thầm suppress blocker |
| SAST-15 | Raw alerts ↔ canonical findings | Triage/dedup có provenance |
| SAST-16 | Artifacts | SARIF/JSON được bảo vệ và lưu đúng retention |

Các fixtures dùng để kiểm detector phải ở **lab test data/source** được cấp phép; không đưa mã lỗ hổng thử vào production. Tỷ lệ đáp ứng 16 mục là **độ đầy đủ checklist**, không được gọi là CodeQL recall.

### 7.5. Phép tính coverage SAST minh họa

Giả sử chính sách yêu cầu 6 modules thuộc cohort cố định:

```text
Required modules: 6
Modules with qualifying, completed SAST execution: 5
Module with CodeQL extraction error: 1

Qualifying module coverage = 5 / 6 = 83.3%
```

Nếu 1 module bị lỗi extraction, **không** tính nó đã được bảo vệ chỉ vì có file SARIF rỗng. Ngoài chỉ số module, có thể đo file coverage, nhưng **file count không tương đương semantic code-flow coverage**; query coverage phải được giải thích riêng.

### 7.6. Kiểm false negative có căn cứ

Một rule Semgrep hoặc CodeQL có thể không phát hiện một bug do hạn chế ngôn ngữ/framework, interprocedural flow, sanitization model hoặc rule selection. Muốn đánh giá, cần **bộ positive/negative test fixtures đã gán ground truth**. Không suy recall từ việc có vài cảnh báo trong mã thật.

## 8. Bước thực hành C: đánh giá độ bao phủ DAST

### 8.1. Một URL được tìm thấy chưa phải một phép kiểm đã đạt

Với OWASP ZAP cần tách:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Declared** | Operation và security assertion phải kiểm | A GET bài B phải deny |
| **In scope** | URL thuộc Context/Scope và được cấp phép | `/api/submissions/102` |
| **Discovered** | Spider/OpenAPI/Proxy biết URL | Trong Site Tree |
| **Reached** | Request đi tới API đúng user/state | A có session hợp lệ |
| **Asserted** | Có kết quả và tiền/hậu điều kiện | A deny, B allow |
| **Verified** | Assertion hợp lệ và evidence đủ | Confirmed policy behavior trên build đúng |

Đếm `100 discovered URLs` không chứng minh 100 kịch bản authorization đã kiểm. Một endpoint có `GET`, `POST` và `DELETE` phải được quản lý theo operation, không chỉ path. Không quét `DELETE` chỉ vì `GET` được phép.

### 8.2. Phân nhóm test

Các nhóm phù hợp với ứng dụng:

1. Public read-only API và response headers.
2. Authentication/session/CSRF dưới test identities.
3. BOLA/IDOR giữa A/B và hai tenants.
4. Role-based/functional authorization của Teacher và Student.
5. Parameter input validation và error handling.
6. Upload/download giả và kiểm file/status theo quyền.
7. Async jobs và quyền xem status/output.
8. Scope/exclusion, redirects, tool health và timeouts.

Không dùng ZAP tự động thay toàn bộ business-logic tests. Những kịch bản BOLA cần **API assertions có fixtures và positive controls**, không mặc định scanner tự suy ra ownership.

### 8.3. Ma trận 32 scenarios bắt buộc

| ID | Endpoint / hành trình | Chủ thể / trạng thái | Assertion cần có |
| --- | --- | --- | --- |
| D-01 | `GET /api/lessons` | Guest | Public content theo policy |
| D-02 | `GET /api/me` | Guest | Unauthenticated deny |
| D-03 | `GET /api/me` | Student A | Subject A/tenant đúng |
| D-04 | `GET /api/me` | Student B | Subject B/tenant đúng |
| D-05 | `GET /api/lessons/{id}` | Student A | Allow khi enrolled |
| D-06 | `GET /api/lessons/{id}` | Student ngoài khóa | Deny theo policy |
| D-07 | `GET /api/submissions/{A}` | Student A | Positive allow |
| D-08 | `GET /api/submissions/{B}` | Student B | Positive allow |
| D-09 | `GET /api/submissions/{B}` | Student A | Cross-owner deny |
| D-10 | `GET /api/submissions/{A}` | Student B | Cross-owner deny |
| D-11 | `GET /api/submissions/{B}` | Guest | Deny |
| D-12 | `GET /api/grades/{B}` | Student B | Positive allow theo release state |
| D-13 | `GET /api/grades/{B}` | Student A | Deny; không lộ metadata |
| D-14 | `GET /api/grades/{B}` | Teacher X đúng lớp | Allow theo policy |
| D-15 | `GET /api/grades/{B}` | Teacher Y khác tenant | Deny |
| D-16 | `GET /api/grades/{B}` | Student B trước công bố | Deny theo time/state contract |
| D-17 | `GET /api/grades/{B}` | Student B sau công bố | Allow |
| D-18 | `GET /api/submissions/{A}/download` | Student A | Positive allow file giả |
| D-19 | `GET /api/submissions/{B}/download` | Student A | Deny download/redirect |
| D-20 | `GET /api/jobs/{B}` | Student B | Positive status access |
| D-21 | `GET /api/jobs/{B}` | Student A | Deny job status/output |
| D-22 | `GET /api/lessons?sort=...` | Student A | Controlled input handling |
| D-23 | `GET /api/lessons?filter=...` | Student A | Error/output encoding contract |
| D-24 | `GET /api/unknown` | Guest | Controlled 404, no stack trace |
| D-25 | Login → API call | Student A | Session persists, subject right |
| D-26 | Logout → API call | Student A | Revoked session denies (separate approved test) |
| D-27 | Expired token → private API | Student A | Deny, not counted as BOLA positive |
| D-28 | Redirect from app | Any | No unauthorized origin active-tested |
| D-29 | `/api/admin` | Any | Exclusion effective (no active test) |
| D-30 | `/api/payments` | Any | Exclusion effective (no active test) |
| D-31 | Scanner job completion | Tool | Required jobs actually finish |
| D-32 | Fixture and auth postchecks | A/B | Identity, owners and states intact |

Đây là **một chính sách lab giả định**. Nếu hệ thống thực tế không có endpoint tương ứng, chủ sở hữu phải ghi `N/A` có lý do và cập nhật denominator một cách minh bạch; **không tự giảm mẫu số** sau khi test fail.

### 8.4. Test không phát request cũng có bằng chứng

D-29/D-30 là **controls về giới hạn hoạt động**. Xác minh “không active-tested” cần ít nhất review effective ZAP config, HTTP/egress canary log sandbox, và danh sách URLs/operations scanner thực sự gửi. Không thể chứng minh bằng việc ẩn đường cấm khỏi giao diện History.

Nếu scanner nhìn thấy route ngoài scope qua Proxy nhưng không gửi active requests, ghi rõ **observed vs attacked**. Nếu request thật tới production ngoài phép, dừng và xử lý sự cố thay vì che log.

### 8.5. Positive controls quyết định tính hợp lệ

Nếu D-09 (A đọc bài B) trả `404`, trước đó cần D-08 (B đọc bài B) cho thấy resource tồn tại và B được phép đọc. Nếu cả hai `404`, D-09 **chưa được verified**. Nếu A mất session trước D-09, status `302 login` cũng không chứng minh BOLA phòng vệ đúng.

## 9. Bước thực hành D: chạy và quan sát các kiểm tra có phép

### 9.1. SAST: thứ tự thực hiện

```text
Source checkout at approved commit
    -> record Semgrep/CodeQL tool versions and policies
    -> validate required files/modules/languages are selected
    -> run configured SAST analysis
    -> verify process, parse/extraction/query completion
    -> collect raw results and scanner diagnostics
    -> compare with rule fixtures and expected test files
    -> normalize candidate alerts for triage
```

**Không thay luật/ruleset giữa hai lần quét mà vẫn so raw alert counts như cùng detector.** CodeQL database cần được tạo từ đúng source/build snapshot; không dùng lại database của commit cũ sau khi checkout mới. Semgrep có thể chạy ở chế độ khác nhau (full vs changed-file) tùy pipeline; ghi rõ mode và file inventory.

### 9.2. ZAP: chỉ khi context, auth và scope có hiệu lực

```text
1. Staging origin / egress / scope approval verified
2. Fixtures committed and API positive controls pass
3. Context include/exclude paths reviewed
4. Test users configured and /api/me verified
5. Spider / API discovery on permitted routes
6. Passive analyses and targeted tests as approved
7. Active scan only if separately authorized and bounded
8. Identity canary during scan; stop on auth loss
9. Scan job health: completed/partial/canceled/error
10. Recheck fixture versions and postconditions
```

ZAP **Context/Scope** là điều kiện cần, không thay network firewall; một API được import không phải đã kiểm hành vi. Với ZAP Automation Framework, kiểm version/add-ons và YAML jobs có hiệu lực; không suy job chạy thật từ việc một YAML file có cú pháp hợp lệ.

### 9.3. Không tự động fuzz route có side effect

| Route | Nguy cơ | Cách kiểm an toàn |
| --- | --- | --- |
| `POST /api/payments` | Giao dịch | Loại khỏi active scan; test payment stub riêng nếu duyệt |
| `POST /api/notifications/send` | Gửi email/SMS | Dùng fake SMTP, không có người nhận thật |
| `DELETE /api/submissions/{id}` | Xóa bản ghi | Chỉ dedicated fixture, test riêng có cleanup |
| `POST /api/exports` | Tạo async job | Sandbox queue, time budget, terminal state |
| `POST /api/uploads` | Tạo file/worker | File giả, quarantine và storage prefix riêng |
| `POST /auth/login` | Khóa tài khoản/rate limit | Auth flow test account, không brute force |
| `GET /auth/logout` | Mất session | Không để crawler tự logout |

Nếu cùng path có `GET` và `DELETE`, URL-scope regex không tự đảm bảo scanner chỉ gửi GET. Không active-scan path đó nếu chưa có operation-level guardrails và quyền phù hợp.

### 9.4. Quản lý trạng thái scan

| Execution | Ý nghĩa | Cách báo |
| --- | --- | --- |
| `COMPLETED` | Các bước bắt buộc hoàn tất | Có thể xét coverage/findings |
| `PARTIAL` | Một phần scan có evidence, phần khác không | Ghi đã tới đâu; chưa đủ thì INCONCLUSIVE |
| `CANCELED` | Chủ động dừng hoặc runner hủy | Giữ evidence hợp lệ và gaps |
| `TOOL_ERROR` | Parse/config/extraction/network lỗi | Không dùng 0 alerts làm PASS |
| `AUTH_LOST` | Tài khoản test hết phiên hoặc sai subject | Authenticated scenarios sau đó chưa verified |
| `SCOPE_VIOLATION` | Request ra ngoài phạm vi | Dừng/incident và review |

Một scanner `COMPLETED` vẫn có thể đạt coverage thấp nếu không tới các routes quan trọng. **Tool execution health** và **security assurance** phải đo riêng.

### 9.5. Ví dụ output tự định nghĩa cho một run

```json
{
  "run_id": "lab-042",
  "source_commit": "record-actual-sha",
  "artifact_digest": "record-actual-digest",
  "scans": [
    {
      "tool": "Semgrep",
      "execution": "completed",
      "ruleset_revision": "semgrep-policy-v3",
      "modules_checked": 5,
      "modules_required": 6
    },
    {
      "tool": "CodeQL",
      "execution": "partial",
      "database_commit": "record-actual-sha",
      "failure": "one source module extraction incomplete"
    },
    {
      "tool": "ZAP",
      "execution": "completed",
      "auth_verified": true,
      "scope_revision": "scope-v3",
      "scenarios_required": 32,
      "scenarios_verified": 21
    }
  ]
}
```

Đây là **report hợp nhất do nhóm tự thiết kế**, không phải JSON native của từng tool. Các số liệu minh họa cần được đối chiếu với evidence; ví dụ `CodeQL execution=partial` nghĩa là **không được tự ghi SAST overall PASS** nếu module lỗi thuộc phạm vi bắt buộc.

## 10. Bước thực hành E: tính coverage và đánh giá chất lượng bằng chứng

### 10.1. Chốt mẫu số trước khi xem kết quả

Với DAST có 32 kịch bản được khai báo:

```text
Declared scenarios:         32
Approved N/A with rationale: 4
Eligible required scenarios:28
Verified eligible:          21
Eligible not verified:       7

Verified coverage = 21 / 28 = 75%
```

Đây là **bộ số giả định** phục vụ tính toán. `N/A` chỉ hợp lệ khi owner xác nhận một case không áp dụng vì chức năng thực sự không tồn tại hoặc phạm vi đã được phê duyệt loại với alternate controls, **không** vì test khó chạy. Nếu policy không cho phép loại khỏi mẫu số, giữ nguyên 32 và báo 21/32.

### 10.2. Phân tích bảy kịch bản chưa verified

| Loại gap | Số case | Ví dụ | Hướng xử lý |
| --- | ---: | --- | --- |
| Không reached | 2 | API chưa được import/spider chạm | Bổ sung authenticated API discovery |
| Auth invalid | 2 | ZAP về login ở giữa scan | Sửa session/canary |
| Fixture precondition sai | 1 | B chưa có submission B | Seed lại, positive control |
| Tool timeout | 1 | Worker hết thời lượng | Review budget/runner |
| Assertion chưa chạy | 1 | Job status được thấy nhưng chưa kiểm owner | Targeted API test |
| **Tổng** | **7** | | |

Không đếm cả bảy case này là `FAIL vulnerability`. Chúng là **assurance gaps** cần owner; riêng một confirmed blocker từ các case khác có thể vẫn làm gate FAIL.

### 10.3. Đơn vị coverage khác nhau

| Metric | Công thức | Mục đích |
| --- | --- | --- |
| Asset coverage | Qualifying assets / eligible assets | Bao phủ danh mục hệ thống |
| SAST module coverage | Modules completed / required modules | Bao phủ nguồn mã theo module |
| SAST file selection coverage | Required files selected / eligible files | Kiểm phạm vi file |
| Rule readiness | Required detection fixture checks passed / total required checks | Chất lượng cấu hình rule |
| DAST discovery coverage | Required operations discovered / required operations | Công cụ tìm thấy đường nào |
| DAST reachability coverage | Required operations reached with correct identity / total | Đã gửi tới ứng dụng đúng user |
| DAST verified coverage | Scenarios có precondition/assertion/evidence đúng / eligible scenarios | Có thể kết luận theo policy |
| Execution completion | Completed qualifying runs / planned runs | Độ tin cậy công cụ |
| Cleanup completion | Verified removed/revoked resources / cleanup-required resources | Đã dọn đủ tài nguyên do run sở hữu |

**Không cộng phần trăm** của các metrics vào một “security score” mà không công bố phương pháp, giới hạn và hard blockers. Ví dụ 90% SAST modules không bù cho 0% DAST cross-tenant scenarios.

### 10.4. Một phép tính khác: tài sản có SAST nhưng DAST thiếu

Giả sử có 6 modules Java/TypeScript cần SAST, 5 completed; 28 DAST scenarios eligible, 21 verified.

| Chỉ số | Tính | Kết quả |
| --- | --- | --- |
| SAST module coverage | `5/6` | **83,3%** |
| DAST verified scenario coverage | `21/28` | **75,0%** |
| DAST assurance gaps | `28-21` | **7 case** |
| SAST incomplete modules | `6-5` | **1 module** |

Đây là **hai không gian mẫu khác nhau**; không lấy trung bình (83,3+75)/2 rồi bảo “DevSecOps coverage 79,2%”. Hãy trình bày cả hai cùng risk và tool-health caveats.

### 10.5. Khi không có mẫu số

Nếu chưa xác lập danh mục scenario cần kiểm, báo `NOT MEASURED` thay vì `0%` hay `100%`. Nếu không có eligible assets, báo `N/A` cùng lý do. Nếu scanner không xuất số file đã xử lý, không tự điền số tổng của repo vào denominator mà không xác minh file selection.

### 10.6. So sánh giữa các lần chạy

Chỉ so như cùng cohort khi:

- Source/build/target scope được ghi chính xác.
- Scan policies và Semgrep/CodeQL/ZAP versions có thể đối chiếu.
- Asset/module/scenario inventory tương đương.
- DAST auth/fixture/session và business states hợp lệ.
- Execution errors và exclusions không bị giấu.
- Các lần chạy có cùng định nghĩa `verified`.

Nếu lần đầu ZAP coverage 90%, lần sau 35% vì logout, việc alerts giảm **không chứng minh ứng dụng tốt hơn**. Ghi `NOT COMPARABLE` và khắc phục auth/fixture.

### 10.7. False positive, false negative và detection gaps

| Tình huống | Phân loại phù hợp |
| --- | --- |
| Semgrep rule cảnh báo pattern nhưng code không reachable | Candidate FP sau xác minh |
| CodeQL báo source→sink có sanitizer model chưa đúng | Cần triage/model review |
| ZAP không thấy route do session expired | Coverage gap; không phải chắc chắn FP/FN |
| ZAP scan hoàn tất, rule không detect bug đã có ground truth | Candidate FN của detector trong scope kỳ vọng |
| API test xác nhận Student A đọc được B | Confirmed BOLA nếu preconditions/policy đủ |
| Route excluded có approval | Excluded + alternate evidence/remaining gap |

Raw alerts có thể trùng root cause; không lấy alert count thay canonical findings. Những kịch bản có lỗi thật vẫn phải được ghi lại dù overall coverage chưa đạt.

### 10.8. Decision gate ba trạng thái

```text
Security FAIL:
  any confirmed blocker violates release policy

Security PASS (within scope):
  no confirmed blocker
  AND required SAST/DAST controls verified
  AND scanner execution/provenance healthy
  AND no mandatory coverage gap

Security INCONCLUSIVE:
  evidence insufficient or tool/data/auth/coverage incomplete
  AND no independently confirmed blocker
```

Trong ví dụ 5/6 SAST và 21/28 DAST, nếu 1 module và 7 case là **bắt buộc**, kết luận **INCONCLUSIVE** khi không có blocker, chứ không phải PASS. Nếu có confirmed BOLA, kết luận **FAIL + ghi rõ gaps còn lại**.

## 11. Bước thực hành F: ghi evidence và finding triage

### 11.1. Gói bằng chứng tối thiểu

| Thành phần | Nội dung nên lưu |
| --- | --- |
| Build/source | Commit SHA và container/JAR digest |
| Scanner | Tool version, ruleset/query pack, scan policy |
| Execution | Start/end UTC, exit state, lỗi/timeout |
| Scope | Approved URL, role, scenario IDs, exclusions |
| Auth | Subject alias/tenant, identity controls đã xác minh |
| Fixture | Resource alias, owner, state, revision |
| Findings | Canonical ID, triage outcome, root cause, risk |
| Evidence | Redacted request/response, source location, logs link |
| Coverage | Declared/eligible/verified, `N/A`/gaps |
| Cleanup | Manifest, actions, verified absence, retention decisions |

Nếu báo cáo phải lưu lâu, giữ **bản đã khử nhạy cảm**, không lưu raw cookies/JWT, passwords, PII hoặc credentials cloud trong artifacts. Evidence store có RBAC, audit log và retention; bản dump dự án Burp/ZAP/HTTP có thể chứa thông tin mà bạn chưa nhận ra.

### 11.2. Một bản ghi scenario

```yaml
scenario_result:
  run_id: "lab-042"
  id: "D-09"
  source_commit: "record-actual-sha"
  artifact_digest: "record-actual-digest"
  operation: "GET /api/submissions/{id}"
  actor_alias: "studentA-run042"
  resource_alias: "submission-B-run042"
  resource_owner: "studentB-run042"
  expected_access: "DENY"
  auth_verified: "record-actual-result"
  fixture_valid: "record-actual-result"
  execution: "record-actual-state"
  observed_status: "record-actual-code"
  assertion_outcome: "record-actual-outcome"
  evidence_ref: "restricted-evidence-reference"
```

Mẫu này không phải output native của ZAP. **Đừng điền `verified=true` trước khi thực sự kiểm identity, owner, response và postconditions.**

### 11.3. Kịch bản xác nhận BOLA

```text
Preconditions:
  Student A and B sessions valid
  Submission B exists and belongs to B
  B reads B successfully
  A reads A successfully

Negative test:
  A requests Submission B

If response discloses B data against policy:
  Confirmed BOLA candidate for triage/FAIL

If response denies:
  Verify denial semantics and no data/metadata side effect

If B resource absent or A session expired:
  INCONCLUSIVE, not an authorization pass
```

Một lần ZAP không có alert BOLA không phủ định kết quả API test khi A/B controls đã đủ. DAST tự động không thay thế hoàn toàn kiểm business logic theo object và state.

### 11.4. Trạng thái triage

| Trạng thái | Định nghĩa |
| --- | --- |
| `CANDIDATE` | Tool signal cần review |
| `CONFIRMED` | Có evidence vi phạm policy |
| `FALSE_POSITIVE` | Alert cụ thể không phản ánh lỗi thật theo triage |
| `NOT_APPLICABLE` | Điều kiện/rule không áp dụng, có rationale |
| `NEEDS_EVIDENCE` | Thiếu tiền điều kiện, reproduction hoặc context |
| `FIX_PROPOSED` | Có PR hoặc config change |
| `RETEST_PENDING` | Chưa có kết quả trên build/deployment đúng |
| `VERIFIED_FIXED` | Fix và test đúng policy, lưu bằng chứng |

Không đóng finding khi chỉ merge PR, xóa route khỏi scope hoặc cleanup lab. **Cleanup chỉ kết thúc tài nguyên test**, không thay remediation của sản phẩm.

## 12. Bước thực hành G: kiểm kê tài nguyên phải dọn

### 12.1. Không bắt đầu bằng lệnh xóa

Trước cleanup, tạo một **inventory snapshot** theo `run_id` và đối chiếu với manifest ban đầu. Nguồn kiểm kê có thể từ:

- Bộ seed fixture và database query **trong sandbox được phép**.
- IdP/test realm dành riêng cho lab.
- Storage objects có prefix/metadata đúng run.
- Queue/job IDs và worker test-owned.
- Cache/session keys gắn namespace lab.
- Kubernetes namespace/labels hoặc Compose project tên riêng.
- CI preview deployments, DNS, ephemeral secrets, tokens.
- Fake mail sink và test upload/download artifacts.
- Local temporary files và runner workspaces được cấp quyền.

Không tìm tài nguyên trên toàn công ty rồi xóa mọi thứ có chữ `test`. Cần đồng thời **đúng môi trường, owner và run ID**, cùng quyền xóa cụ thể.

### 12.2. Cleanup inventory có trạng thái

| Resource ID / alias | Loại | Owner | Depends on | Planned action | Status |
| --- | --- | --- | --- | --- | --- |
| `user-A-042` | Test account | lab-042 | API/IdP | Disable/revoke/delete | PENDING |
| `user-B-042` | Test account | lab-042 | API/IdP | Disable/revoke/delete | PENDING |
| `tenant-A-042` | Test tenant | lab-042 | DB rows/users | Delete after child objects | PENDING |
| `submissions-042` | DB records | lab-042 | Workers stopped | Delete by run_id | PENDING |
| `objects/lab-042/` | Object prefix | lab-042 | Upload jobs stopped | Delete owned objects and versions | PENDING |
| `queue-jobs-042` | Jobs/messages | lab-042 | Worker scheduling | Cancel/drain safely | PENDING |
| `redis-keys-042` | Cache/session | lab-042 | Revoked accounts | Delete namespaced keys | PENDING |
| `preview-lab-042` | Environment | lab-042 | Evidence saved | Teardown owned resources | PENDING |
| `report-042` | Evidence | restricted store | Retention policy | Retain redacted copy, expire later | RETAIN |

Đây là bảng **cần điền bằng dữ liệu quan sát thực tế** trong lab. Không suy rằng prefix tên đủ để xóa; mỗi row phải có source of truth và bước xác minh.

### 12.3. Phân biệt cleanup state

```text
DISCOVERED -> OWNERSHIP_VERIFIED -> APPROVED
           -> QUIESCED -> DELETE_REQUESTED
           -> VERIFIED_ABSENT / VERIFIED_REVOKED

Any unexpected target -> BLOCKED_NEEDS_OWNER
Delete request succeeded but item remains -> CLEANUP_FAILED
Evidence retained per policy -> RETAINED_WITH_EXPIRY
```

`DELETE_REQUESTED` không đồng nghĩa `VERIFIED_ABSENT`. Một cloud delete job có thể bất đồng bộ; object storage versioning, database replica, cache và DNS TTL có thể khiến tài nguyên vẫn tồn tại sau khi một API trả success.

### 12.4. Định nghĩa điều kiện hoàn thành cleanup

Lab cleanup **PASS** khi:

1. Mọi resource được tạo thuộc `lab-042` đã được kiểm kê (và không còn unknown owned resources).
2. Các identities/credentials của lab bị vô hiệu hóa hoặc xóa đúng quyền.
3. Không còn worker/job có thể tái tạo tài nguyên lab sau cleanup.
4. Dữ liệu giả bị xóa khỏi các stores theo policy, kể cả object versions/unfinished uploads khi áp dụng.
5. Preview compute/network/deployment/secrets riêng của lab được thu hồi.
6. Có **readback/negative verification** ở các control points quan trọng.
7. Evidence/audit được giữ hoặc xóa theo retention, không bị phá trái phép.
8. Không chạm các shared resources ngoài run.

Nếu một yếu tố chưa đạt, báo `CLEANUP_PENDING` hoặc `CLEANUP_FAILED` với owner và hành động; không tự gắn hoàn thành để đóng lab.

## 13. Bước thực hành H: lập thứ tự cleanup theo phụ thuộc

### 13.1. Vì sao thứ tự quan trọng?

Giả sử lab tạo submission, worker xử lý upload, queue message và object trong storage. Nếu xóa object trước nhưng worker còn chạy, nó có thể **tạo lại object** hoặc xử lý message cũ. Nếu xóa IdP/test accounts quá sớm, bạn có thể mất danh tính cần dùng để kiểm một negative authorization assertion. Nếu teardown namespace trước khi xuất report, logs của một finding quan trọng có thể biến mất.

Thứ tự đề nghị là một **DAG phụ thuộc**, không phải một mệnh lệnh cố định cho mọi hệ thống:

```mermaid
flowchart TD
    A["Freeze run & save permitted evidence"] --> B["Disable new test traffic"]
    B --> C["Stop scheduling / quiesce workers"]
    C --> D["Cancel/drain owned jobs, verify terminal state"]
    D --> E["Revoke lab sessions/tokens, disable test accounts"]
    E --> F["Delete lab DB rows and owned storage objects"]
    F --> G["Delete run-scoped cache, queue remnants and fake mail"]
    G --> H["Remove lab accounts/tenant when safe"]
    H --> I["Teardown preview deployment/compute/network"]
    I --> J["Verify control plane + negative access"]
    J --> K{"No residual owned resources?"}
    K -->|"No"| L["CLEANUP_PENDING/FAILED with owner"]
    K -->|"Yes"| M["CLEANUP_VERIFIED; retain approved audit evidence"]
```

Thứ tự có thể cần điều chỉnh: để **kiểm token đã bị revoke**, ứng dụng/IdP sandbox phải còn chạy tại lúc thử; để **cleanup DB**, môi trường/database endpoint phải còn truy cập qua account được cấp phép. Không disable tài khoản cleanup trước khi các bước đã được chứng minh hoàn tất.

### 13.2. Các pha và điều kiện thoát

| Pha | Việc cần làm | Điều kiện trước khi sang pha sau |
| --- | --- | --- |
| **P0 – Freeze** | Kết thúc scan, đóng nhận thêm test requests | Không còn tester gửi mutations |
| **P1 – Preserve evidence** | Lưu logs/report đã redact theo policy | Có checksum và access/retention |
| **P2 – Quiesce** | Tắt scheduler, nhận jobs mới, worker test-owned | Không tạo job/objects mới |
| **P3 – Settle jobs** | Cancel/drain theo contract, xử lý DLQ thuộc run | Jobs của run ở terminal state |
| **P4 – Revoke credentials** | Revoke sessions/tokens/keys, disable accounts | Các test credentials không còn hợp lệ |
| **P5 – Delete data** | DB rows, storage versions, fake mail, cache | Đếm zero đúng run trong stores liên quan |
| **P6 – Delete identities/tenant** | Xóa test account, memberships, tenant do run tạo | Không còn identity hoặc quyền test |
| **P7 – Destroy preview resources** | Teardown namespace/project/deployment/DNS/secrets | Control plane không còn owned resources |
| **P8 – Verify** | Readback, negative access, inventory và audit | Cleanup evidence PASS hoặc ticket blocker |

Trong P4, **không ghi raw token vào báo cáo** để chứng minh đã revoke; có thể dùng token alias và request-control logs đã khử nhạy cảm.

### 13.3. Tài nguyên không thể xóa ngay

Một số môi trường có:

- Backup và snapshot bất biến theo retention.
- Audit logs bắt buộc phải giữ.
- Object versions hoặc replication sang vùng khác.
- DNS/TLS cache còn TTL.
- Cloud delete đang chờ asynchronous completion.
- Provider quản lý test identity chưa đồng bộ xóa.

Không báo “đã xóa mọi bản sao vật lý ngay lập tức” nếu hệ thống không hỗ trợ. Đúng hơn: **đã xóa khỏi active stores, revoked access, và các bản sao còn lại theo retention được phê duyệt**, kèm thời hạn/quy định. Nếu chính sách đòi xóa ngay mà provider không bảo đảm, ghi blocker cần chủ hệ thống xử lý.

### 13.4. Cleanup nên idempotent

Một cleanup job có thể bị timeout sau khi đã xóa được một nửa resources. Khi chạy lại, nó phải nhận ra mục đã `VERIFIED_ABSENT` và **không mở rộng target** hoặc đụng tài nguyên run khác.

```text
cleanup(resource):
    assert approved_environment()
    assert owner_and_run_match(resource)
    if verified_absent(resource):
        mark_already_cleaned()
        return
    perform_exact_authorized_delete(resource)
    verify_absent_or_revoked(resource)
    write_audit_result()
```

Không “thử cho hết lỗi” bằng quyền admin toàn hệ thống nếu tài nguyên có owner không rõ hoặc selector bị thay đổi.

## 14. Thiết kế rào chắn cho lệnh cleanup

### 14.1. Hai bước: preview trước, action sau

Một cơ chế an toàn nên có **tách inventory/dry-run khỏi xóa**:

```text
PREVIEW:
  Resolve exact environment, project, namespace
  Verify lab run identity and ownership labels
  List candidate resources with IDs and counts
  Check dependencies, active jobs, retained evidence
  Require authorized reviewer approval for this exact list

EXECUTE:
  Recheck identity/labels and target list has not changed
  Delete only approved IDs
  Verify resource absence and negative access
  Record outcomes and blockers
```

Một checkbox “I agree” không thay thế **kiểm tra destination account/cluster** và **nguyên tắc quyền tối thiểu**.

### 14.2. Bash guard minh họa

Đây là **khung kiểm tra**, không phải script hoàn chỉnh có thể xóa tự động. Không chạy khi biến môi trường chưa được cấp từ hệ thống đáng tin:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Supplied by a trusted lab orchestration process.
: "${LAB_RUN_ID:?missing lab run id}"
: "${LAB_ENVIRONMENT:?missing environment}"
: "${LAB_OWNER:?missing owner}"
: "${APPROVED_CLEANUP_TICKET:?missing approval}"

if [[ "${LAB_ENVIRONMENT}" != "isolated-preview" ]]; then
  echo "BLOCKED: environment is not isolated-preview" >&2
  exit 2
fi

if [[ ! "${LAB_RUN_ID}" =~ ^lab-[0-9]{3,}$ ]]; then
  echo "BLOCKED: unexpected run ID" >&2
  exit 2
fi

# Additional required checks, supplied by the implementation:
# - cloud account / cluster UID matches allowlist
# - actual labels equal LAB_RUN_ID and LAB_OWNER
# - exact resource IDs match the approved cleanup manifest
# - no foreign/shared resources are included
# - users and worker jobs are quiesced
# - report/evidence retention is complete
#
# This deliberately has no deletion command.
echo "PREVIEW ONLY: verify manifest and obtain approval."
```

Một regex cho run ID **không chứng minh owner**. Trong production-grade tooling, account/project identity và labels phải được đối chiếu với **allowlist độc lập**, không chỉ tin biến do người gọi nhập.

### 14.3. Không dùng blacklist như hàng rào duy nhất

Các mẫu lệnh không phù hợp trên shared environment:

```text
docker system prune -a --volumes
kubectl delete namespace --all
kubectl delete pods --all -A
rm -rf /tmp/*
cloud-cli delete all --force
DELETE FROM users;
```

Đây là **ví dụ lệnh không được chạy**, chỉ minh họa anti-pattern. Việc xóa theo một prefix chung cũng không an toàn nếu tài nguyên của nhiều runs có cùng prefix.

### 14.4. Chỉ tiêu về sai số xóa

Cleanup test phải kiểm hai phía:

- **No missed owned resources:** không còn tài nguyên do `lab-042` tạo ngoài mục RETAIN có lý do.
- **No unintended deletion:** mọi tài nguyên thuộc lab khác/shared infrastructure **vẫn tồn tại**.

Không được đạt cleanup 100% bằng cách xóa rộng tới cả tài sản không thuộc quyền. Đây là dạng **negative control quan trọng** của automation.

## 15. Dọn dữ liệu giả trong database an toàn

### 15.1. Mô hình quan hệ

Giả sử database test có:

```text
lab_runs
  -> test_users
  -> courses / enrollments
  -> submissions
       -> grade_records
       -> upload_metadata
       -> job_records
```

Một số bảng có khóa ngoại và trigger. Trước khi xóa, cần xác định **child-to-parent order**, hoạt động soft delete, audit/retention, và các workers có thể ghi thêm records.

### 15.2. Kiểm kê chỉ đọc

Ví dụ PostgreSQL trên **database sandbox đã kiểm instance ID**:

```sql
-- READ-ONLY inventory, run only against approved lab database.
SELECT lab_run_id, COUNT(*) AS n
FROM submissions
WHERE lab_run_id = 'lab-042'
GROUP BY lab_run_id;

SELECT COUNT(*) AS other_runs_untouched
FROM submissions
WHERE lab_run_id <> 'lab-042';
```

Query thứ hai chỉ cho một chỉ số kiểm chứng **không xóa nhầm**, không cần xuất dữ liệu cá nhân. Đếm trước–sau có thể không đủ nếu concurrent writes diễn ra; P2/P3 phải dừng writers của run trước khi xóa.

### 15.3. Mẫu xóa có giao dịch và kiểm row count

**Chỉ là ví dụ triển khai trong DB test riêng**; tên bảng/FK phải được điều chỉnh theo schema thật và review:

```sql
BEGIN;

-- Preconditions: correct sandbox DB and exact run ID verified.
SELECT COUNT(*) AS owned_rows
FROM submissions
WHERE lab_run_id = 'lab-042';

-- Child records first, only if schema ownership is verified.
DELETE FROM grade_records
WHERE lab_run_id = 'lab-042';

DELETE FROM upload_metadata
WHERE lab_run_id = 'lab-042';

DELETE FROM submissions
WHERE lab_run_id = 'lab-042';

-- In an initial rehearsal, inspect counts and ROLLBACK.
ROLLBACK;
```

Không copy block này để chạy trên một DB không có trường `lab_run_id` hay khi foreign-key relationships chưa được xác nhận. Đặc biệt **không tự đổi `ROLLBACK` thành `COMMIT`** cho tới khi có quyền cleanup, preview counts, transaction semantics, trigger/CDC side effects và danh sách bảng đầy đủ được kiểm duyệt. Một transaction rollback có thể **không đảo** mọi tác động của trigger ra external queue.

### 15.4. Soft delete, backups và CDC

Đối với hệ thống dùng soft delete, row có thể vẫn tồn tại với `deleted_at`. Phải biết cleanup policy yêu cầu xóa logical hay physical và yêu cầu dữ liệu nhạy cảm. Với backup/snapshot/CDC, xóa khỏi bảng active **không đồng nghĩa xóa ngay mọi bản sao**. Ghi các bản sao giữ theo retention và quyền truy cập. Nếu test data vô tình là PII thật, chuyển sang quy trình xử lý dữ liệu/incident thay vì tự xử lý theo script lab.

### 15.5. Kiểm chứng không xóa nhầm

Sau thao tác được cấp phép, kiểm:

```text
Owned resource count lab-042: 0
Other run resource counts: unchanged
No pending test worker recreates records
No test user can read deleted resource
No unexpected schema-level changes
```

Nếu database read replica còn lag, kiểm control plane hoặc nguồn dữ liệu chính và chờ consistency theo giới hạn; không đánh PASS dựa một read 404 khi worker còn ghi lại.


## 16. Dọn object storage, uploads và tệp trung gian

### 16.1. Một file upload có thể tạo nhiều tài nguyên

Một upload giả trong lab có thể tạo object gốc (`lab-042/uploads/`), thumbnail/preview, metadata DB, quarantine files, multipart/resumable upload chưa hoàn tất, object versions/delete markers, pre-signed URLs chưa hết hạn, cache và backups theo retention.

Vì vậy “xóa file chính” **chưa phải toàn bộ cleanup**. Một lần `DELETE Object` thường chỉ che đối tượng bằng delete marker nếu storage bật versioning; phiên bản trước vẫn có thể tồn tại.

### 16.2. Quy trình an toàn

1. Dừng/cancel worker có thể tạo hoặc thay đổi object.
2. Liệt kê bucket/tenant/prefix **được chủ sở hữu xác nhận**, không dùng glob toàn bucket.
3. Lấy inventory object keys, versions, multipart uploads và metadata theo `run_id`.
4. Đối chiếu manifest và ownership, loại mọi key không thuộc lab.
5. Thu hồi/đợi hết hiệu lực pre-signed URLs theo policy; lưu ý signing key có thể dùng chung.
6. Xóa chính xác keys/versions/upload parts đã được duyệt.
7. Kiểm version listing, active keys, delete markers và multipart list theo provider.
8. Kiểm URL download bằng test account bị revoke không còn đọc dữ liệu.
9. Kiểm không còn job tái tạo file; ghi những bản sao còn theo retention.

**Không xóa toàn bucket hoặc signing key dùng chung** chỉ để chặn URL test.

### 16.3. Manifest kiểm kê

```yaml
storage_cleanup:
  run_id: "lab-042"
  bucket_alias: "dedicated-lab-bucket"
  approved_prefix: "lab-042/uploads/"
  expected_keys:
    - "lab-042/uploads/submission-A/test.txt"
    - "lab-042/uploads/submission-B/test.txt"
  include_versions: true
  include_incomplete_multipart: true
  require_owner_and_environment_match: true
  action: "PREVIEW_ONLY"
  reviewer: "authorized-storage-owner"
```

Đây là **manifest review**, không phải lệnh CLI. Khi dùng provider cụ thể, kiểm pagination, versioning, object retention locks và account identity. Không mặc định hai keys là toàn bộ inventory chỉ vì manifest khai hai keys.

### 16.4. Tiêu chí xác minh

| Kiểm tra | Kết quả cần |
| --- | --- |
| Active objects thuộc run | 0 |
| Object versions/delete markers | 0 hoặc giữ theo retention đã phê duyệt |
| Multipart uploads thuộc run | 0 pending |
| Test-signed URL | Không còn truy cập ngoài thời hạn/chính sách |
| Metadata DB | Không còn records thuộc run |
| Workers/caches | Không tái tạo object |
| Other prefixes | Không thay đổi |

Nếu provider bảo lưu version theo WORM/retention, không được tìm cách vượt chính sách. Ghi `RETAINED_WITH_EXPIRY` và bảo đảm quyền truy cập đã thu hồi.

## 17. Thu hồi test accounts, phiên, tokens và secrets

### 17.1. Vì sao xóa user row chưa đủ?

Ứng dụng có thể dùng server-side sessions trong Redis/DB, JWT còn hạn, refresh tokens, IdP test realm, API keys, service account tokens, browser cookies và pre-signed URLs. Xóa một bản ghi `test_users` không tự bảo đảm mọi token ngừng hoạt động ngay; phụ thuộc cơ chế xác minh/revocation.

Cần **thu hồi theo cơ chế bảo mật thực tế và kiểm hành vi**, không chỉ update trạng thái.

### 17.2. Thứ tự đề nghị

1. Ngăn sinh credential mới: disable lab accounts và login flow của run.
2. Revoke active sessions/refresh tokens/API keys riêng của lab.
3. Với JWT stateless, dùng revocation hoặc chờ TTL theo policy; **không rotate signing key chung** gây ảnh hưởng hệ thống khác.
4. Kiểm API bằng session alias đã revoke: không còn được phép truy cập.
5. Dọn browser/proxy local session data theo retention; không giữ raw token trong report.
6. Xóa test accounts, memberships, realm/tenant **sau** khi xử lý resources con.
7. Revoke short-lived cleanup credential khi đã hoàn tất verification.
8. Kiểm IdP/API không còn chấp nhận identities của run.

### 17.3. Account cleanup matrix

| ID | Cần vô hiệu hóa | Quan hệ liên quan | Negative verification |
| --- | --- | --- | --- |
| `studentA-run042` | Session, refresh token, login | Submission A, enrollment | `/api/me` không còn nhận A |
| `studentB-run042` | Session, refresh token, login | Submission B, grade | `/api/me` không còn nhận B |
| `teacherX-run042` | Login/role/session | Course X, grade access | Không đọc Course X |
| `teacherY-run042` | Login/role/session | Test tenant B | Không đọc tenant B |
| `cleanup-run042` | Token sau cleanup | Test admin permissions | Credential không còn dùng được |

Negative verification **không đòi lưu raw token trong báo cáo**. Có thể dùng request test nhỏ khi sandbox còn hoạt động và ghi session alias, status, UTC request ID đã khử nhạy cảm.

### 17.4. Disabled, revoked và deleted khác nhau

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Disabled** | Không đăng nhập lại bằng cơ chế bình thường |
| **Session revoked** | Phiên đã cấp bị máy chủ từ chối theo contract |
| **Deleted** | Bản ghi account/tenant không còn ở active store |
| **Token expired** | Thời hạn token đã qua |
| **Verified inaccessible** | Control request chứng minh không thể dùng quyền cũ |

Một tài khoản disabled nhưng JWT cũ còn hiệu lực có thể tiếp tục truy cập; hoặc account đã xóa nhưng refresh token vẫn được chấp nhận nếu hệ thống sai. Cleanup PASS cần dựa vào **verification** và policy.

### 17.5. Secrets và CI logs

Kiểm cả:

- CI environment variables được tạo riêng cho lab.
- Temporary credentials của runner và artifact credentials.
- Dòng lệnh/log từng in token, HTTP history/ZAP session file.
- Kubernetes Secret/ConfigMap của namespace preview.
- Fake webhook URLs có authentication token.
- Token embedded trong pre-signed URL hoặc query string.
- Local browser profile test và cached token.

Nếu secret thật bị commit/log, không chỉ xóa file: cần **revoke/rotate theo chính sách và xử lý sự cố**. Signing keys dùng chung hoặc credentials thuộc owner khác phải bàn giao, không tự rotate/xóa theo quyền lab.

### 17.6. Phân biệt quyền thử và quyền dọn

Scanner user thường không có quyền xóa tenant, revoke token toàn hệ thống hoặc xóa cloud deployments. Tài khoản cleanup nên được cấp **tối thiểu trong đúng sandbox và run namespace**, có thời hạn ngắn, có approval và audit. Không nâng scanner lên quyền admin để dọn cho tiện.

## 18. Xử lý queue, workers và tác động bất đồng bộ

### 18.1. Tài nguyên có thể sống lâu hơn request

Một `POST /api/exports` có thể trả `202 Accepted` rồi worker tiếp tục chạy nhiều phút. Khi dừng ZAP, worker có thể vẫn tạo tệp export, gửi fake notification, ghi DB, retry job, phát event downstream hoặc cập nhật cache. Cleanup DB/storage trong khi worker còn chạy sẽ tạo nguy cơ **tài nguyên xuất hiện lại**.

Do đó thứ tự phải gồm **stop scheduling → quiesce workers → cancel/drain run-owned jobs → verify terminal state** trước khi xóa dữ liệu.

### 18.2. Inventory jobs và dead-letter

| Nguồn | Cần kiểm | Tránh |
| --- | --- | --- |
| Scheduler | Schedule thuộc `lab-042` còn không? | Tắt scheduler chung |
| Queue | Message có run ID tương ứng? | Purge toàn shared queue |
| Active worker | Job của run còn RUNNING? | Kill worker của team khác |
| Retry store | Có backoff/retry sắp chạy lại? | Quên retry và tuyên bố sạch |
| Dead-letter queue | Message thuộc run còn không? | Xóa DLQ chung |
| Outbox/inbox | Event pending của run? | Bỏ qua event tái tạo dữ liệu |
| Fake mail sink | Email giả và attachments còn không? | Gửi SMTP thật |

### 18.3. Cancel hay drain?

- **Cancel:** phù hợp nếu job hỗ trợ hủy an toàn và không làm hỏng bất biến dữ liệu.
- **Drain:** phù hợp nếu hoàn tất là an toàn và có deadline/time budget đã duyệt.
- **Isolate and escalate:** khi job có thể gửi dữ liệu ra ngoài, không thể hủy an toàn hoặc side effects chưa rõ.

```text
if job.side_effects_outside_approval:
    stop scheduling; isolate; consult owner
else if job.supports_safe_cancel:
    cancel; wait for terminal CANCELED
else if job.must_finish_for_consistency:
    wait within approved timeout; monitor effects
else:
    record CLEANUP_PENDING and escalate
```

Không coi `cancel request accepted` là job đã ngừng. Xác nhận terminal state và không có message mới sau một khoảng quan sát hợp lý.

### 18.4. Retry có thể tái tạo dữ liệu

Nhiều hệ thống queue dùng **at-least-once delivery**; một retry có thể tạo lại một object nếu consumer không idempotent. Cleanup cần:

1. Ghi message/job IDs và run IDs.
2. Kiểm retry/backoff/outbox/dead-letter queues.
3. Đánh giá idempotency keys và trạng thái xử lý.
4. Đảm bảo scheduler/worker không tạo job mới.
5. Xác minh không có hành động mới ở các stores sau cleanup.

Không retry non-idempotent mutations chỉ vì muốn lấy một response 200.

### 18.5. Fake mail và webhooks

Trong lab chỉ dùng fake mail sink/webhook stub cô lập. Sau test, ghi số messages cần retention (nếu có), dọn messages/attachments đúng run, revoke test webhook tokens, xác minh không có outbound delivery pending. Nếu đã gửi thông báo thật ngoài phép, **báo theo quy trình sự cố và giữ audit evidence**, không tự xóa provider logs.

## 19. Teardown môi trường preview và tài nguyên ẩn

### 19.1. Môi trường không chỉ có container

Một preview deployment có thể gồm Kubernetes Namespace, Deployments/Pods/Jobs/Services/Ingress, PVC/PV; Docker Compose project và volumes; load balancer, DNS, certificates, IAM roles/policies, DB schema, Redis namespace, buckets, secrets, network policy/security group và observability artifacts.

Không xóa “cả cluster” chỉ vì lab deploy một namespace. Phải có danh sách **resource IDs có owner/run label**, phân biệt shared và ephemeral.

### 19.2. Kubernetes: kiểm chỉ đọc

Các lệnh minh họa trên **cluster sandbox được phép**:

```bash
# Read-only examples; inspect current context before any action.
kubectl --context isolated-lab get namespace preview-lab-042 --show-labels
kubectl --context isolated-lab -n preview-lab-042 get all
kubectl --context isolated-lab -n preview-lab-042 get pvc
kubectl --context isolated-lab -n preview-lab-042 get secrets
```

Ngay cả tên secrets có thể nhạy cảm; không đưa giá trị secrets hoặc names đầy đủ vào report công khai. Trước khi xóa namespace thật, phải kiểm cluster UID, namespace labels, owner, resources, PV reclaim/retention policy và approval. Không dùng `kubectl delete namespace --all` hoặc toàn cluster wildcard.

### 19.3. Docker Compose: project riêng

Trong sandbox riêng có thể dùng Compose project name `lp-lab-042`. Một lệnh teardown **có thể xóa dữ liệu**:

```bash
# DESTRUCTIVE EXAMPLE: DO NOT RUN until the exact project
# and all owned volumes have been reviewed and approved.
docker compose -p lp-lab-042 down --volumes --remove-orphans
```

Trước khi thực thi ở nơi được phép:
- Đúng project và run ID; không có containers/volumes của người khác.
- Không còn worker/job có thể tạo tài nguyên.
- Database/objects và logs đã được xử lý đúng retention.
- Người có quyền phê duyệt xóa volumes đã xác nhận danh sách.
- Hiểu rằng external volumes **không bị lệnh này xóa** và cần xử lý riêng.
- Không chạy Compose từ cấu hình lạ do PR chưa review tùy ý cung cấp.

### 19.4. DNS, LB, IAM và chi phí cloud

Sau teardown compute:
1. Kiểm không còn load balancer/ingress riêng của run.
2. Thu hồi DNS records/certificates **chỉ của lab** theo policy.
3. Kiểm cloud project/account và IAM roles riêng của preview đã dọn.
4. Kiểm disk/snapshots/volumes còn tính phí.
5. Xác minh network/security-group rules test-only được thu hồi.
6. Đối chiếu resource tags, control-plane inventory và billing theo run ID.

Không thay DNS/IAM/certificates dùng chung. Với tài nguyên không rõ owner, ghi `BLOCKED_NEEDS_OWNER` thay vì xóa thử.

### 19.5. Local runner và workspace

CI runner có thể lưu checkout, downloaded reports, temporary tokens, cache, screenshots và HTTP history. Cleanup đúng workspace/run ID, không xóa toàn `/tmp` hay workspace jobs khác. Ephemeral runners cần được hủy theo policy; persistent runners cần sanitation quy định riêng và verification. Đảm bảo log/artifact vẫn lưu đúng quyền.

### 19.6. Tái tạo môi trường để retest về sau

Có thể giữ **reproducible configuration** (source commit, image digest, fixture recipe, scan policy và evidence đã redact) trong kho được phép; **không giữ tài khoản hoặc token sống vô hạn** chỉ vì sau này muốn rerun. Một retest mới dùng run ID, credentials và resources mới với approval tương ứng.

## 20. Xác minh cleanup: kiểm hiện trạng, không chỉ kiểm exit code

### 20.1. Hai trục xác minh

Một cleanup được đánh giá trên **hai trục**:

- **Hoàn chỉnh:** mọi tài nguyên thuộc run đều được xóa/thu hồi hoặc có retention exception hợp lệ.
- **Không tác động ngoài phạm vi:** tài nguyên của các runs khác, shared infrastructure và evidence phải giữ vẫn nguyên vẹn.

Một lệnh báo exit code 0 chỉ chứng minh **lệnh đã được hệ thống nhận/thực hiện đến mức nào đó**; không chứng minh mọi tài nguyên đã bị xóa trong một hệ thống phân tán.

### 20.2. Kiểm trước và sau theo từng store

| Store | Trước cleanup | Sau cleanup | Cơ chế xác minh |
| --- | --- | --- | --- |
| PostgreSQL | N records gắn `lab-042` | 0 active rows thuộc run | Query owner/run ID trên đúng sandbox DB |
| Object storage | N keys/versions/multipart | 0 active và versions theo policy | List object versions + uploads, pagination |
| Test IdP | A/B/T users and sessions | Deleted/disabled/revoked | IdP state + allowed negative auth call |
| Redis/cache | Run-scoped keys | 0 keys thuộc run | Namespace/label query đúng quyền |
| Queue/worker | Pending/running test jobs | Không còn pending/retry thuộc run | Scheduler/queue/worker source of truth |
| Fake mail sink | Synthetic messages | 0 hoặc retained theo policy | Mail-sink inventory |
| Preview compute | Namespace/Compose project | Absent theo control plane | Cloud/K8s/Docker resource list |
| DNS/LB/IAM | Preview-only resources | Removed/revoked | Control-plane and policy readback |
| CI secret/token | Short-lived test credentials | Revoked/expired | Credential metadata/negative test |
| Audit/evidence | Report/logs có phân quyền | Được giữ theo retention | Checksum, access, expiration record |
| Other runs | M count, state snapshot | Không thay đổi | Negative-control comparison |

Một giá trị “0” phải có **nguồn dữ liệu và truy vấn được ghi**, không chỉ là người vận hành nói “đã xong”.

### 20.3. Negative controls

Khi API và test IdP còn hoạt động để thực hiện kiểm tra hợp lệ:
- Session A đã revoke không được trả identity A tại `/api/me`.
- User A không đăng nhập mới được nếu account đã disabled.
- URL download object của run không trả dữ liệu khi quyền bị thu hồi.
- A/B submissions không còn truy xuất được ở active store sau cleanup.
- Không còn job có thể tạo lại object.

Sau khi preview đã teardown, một `DNS name not found` hoặc `connection refused` **không đủ** chứng minh DB, bucket, IAM hoặc persistent volumes đã bị xóa. Cần kiểm control plane và data stores riêng.

### 20.4. Kiểm dữ liệu của run khác không bị ảnh hưởng

Giả sử `lab-043` đang chạy song song:
- Trước cleanup, `lab-043` có 4 submissions.
- Sau cleanup `lab-042`, số submissions `lab-043` vẫn là 4.
- Test user `studentA-run043` vẫn truy cập API preview của run 043 theo policy.
- Bucket prefix `lab-043/`, queue messages, namespace và IAM của 043 không đổi.

Đây là **một negative control về phạm vi xóa**. Nếu count khác, dừng và xem audit/event, không tiếp tục dọn toàn bộ shared database.

### 20.5. Bảng trạng thái xác minh

| Resource | Delete/revoke request | Readback | Status |
| --- | --- | --- | --- |
| DB fixture A/B | Accepted | Run rows = 0 | VERIFIED_ABSENT |
| Test account A/B | Accepted | No login; sessions denied | VERIFIED_REVOKED |
| Object version B | Accepted | Old version still listed | CLEANUP_PENDING |
| Queue retry job | Cancel requested | Still scheduled | CLEANUP_PENDING |
| Preview namespace | Delete accepted | Resource deletion in progress | PENDING_VERIFICATION |
| Retained audit log | N/A | ACL + expiry verified | RETAINED_WITH_EXPIRY |
| Shared database server | Not targeted | Healthy/unchanged | OUT_OF_SCOPE_PROTECTED |

Không đánh `CLEANUP_VERIFIED` khi còn một item `PENDING_VERIFICATION` hoặc `CLEANUP_PENDING` mà policy yêu cầu dọn ngay.

### 20.6. Consistency và thời hạn

S3-compatible storage, cloud control plane và distributed cache có thể có thời gian đồng bộ khác nhau. Retry verification phải có **time budget**, giới hạn requests và kỳ vọng consistency rõ ràng. Nếu quá deadline, tạo ticket blocker thay vì poll vô hạn hoặc báo PASS.

```text
for each approved cleanup item:
    verify owner/environment/run
    request operation if needed
    poll actual authoritative state within approved deadline
    if absence/revocation confirmed:
        mark VERIFIED
    else:
        mark PENDING or FAILED with evidence and owner
```

### 20.7. Evidence sau cleanup

```yaml
cleanup_verification:
  run_id: "lab-042"
  verified_at_utc: "record-actual-time"
  verified_by: "authorized-reviewer"
  retained_report_ref: "restricted-evidence-reference"
  resources:
    required_cleanup_items: 14
    verified_absent_or_revoked: 12
    pending: 2
    retained_under_policy: 1
  other_runs_untouched: "record-actual-proof"
  status: "CLEANUP_PENDING"
  blockers:
    - "Old object version still exists"
    - "Queue retry job not terminal"
```

Dữ liệu giả định trên **không được ghi cleanup 12/14 thành 100%**. Mục RETAIN được phân loại riêng; `required_cleanup_items` chỉ gồm các mục phải xóa/thu hồi theo policy. Muốn báo kết thúc, phải giải quyết hai blockers hoặc có quyết định retention/exception hợp lệ.

## 21. Retention và những thứ không được tự xóa

### 21.1. Bằng chứng bảo mật khác với dữ liệu thử

Một finding có thể yêu cầu lưu **đoạn request/response đã redact, source commit, test preconditions, ticket và quyết định triage**. Không vì muốn “xóa sạch” mà xóa các bản ghi này trái policy. Ngược lại, không lưu raw cookie, token sống, PII hoặc file thật quá thời hạn chỉ vì “để phục vụ debug”.

Một phân loại:
- **Destroy:** synthetic DB data, temporary accounts/tokens, preview compute, test uploads.
- **Retain restricted:** approval, scan configuration hash, redacted findings, cleanup audit.
- **Retain pending review:** tài nguyên thuộc incident/legal hold theo quyết định có thẩm quyền.
- **Do not touch:** shared infra hoặc assets không thuộc run.

### 21.2. Backup/snapshot phải được diễn giải đúng

Khi xóa DB active rows hoặc storage object, backup có thể còn theo retention, kể cả snapshot immutable. Nếu policy cho phép, ghi **retained until expiry**, protected access và thời điểm dự kiến hết hạn. Không khẳng định “đã xóa mọi byte ngay lập tức” khi còn backup. Nếu chính sách yêu cầu erasure đặc biệt, chuyển cho data owner xử lý theo cơ chế được chấp thuận.

### 21.3. Incident/litigation hold

Khi có sự cố, yêu cầu thu hồi quyền có thể vẫn ưu tiên, nhưng **phá hủy dữ liệu phục vụ điều tra** phải theo quyết định đội ứng cứu/pháp chế. Cleanup tool không được tự động “vượt” retention/legal hold để dọn sạch dashboard.

### 21.4. Rủi ro của báo cáo còn lộ dữ liệu

Sau khi dọn môi trường, raw HTTP logs/SARIF từ scanner có thể vẫn chứa source excerpts, URLs nội bộ và credentials. Kiểm:
- Kho lưu report và người có quyền đọc.
- Expiration/retention, encryption và audit.
- Signed share links đã hết hiệu lực theo policy.
- Redaction của Cookie/Authorization và query tokens.
- CSV exports không kích hoạt formula injection khi mở trong spreadsheet.
- Hạn chế quyền trên evidence link cả khi report chính chỉ hiển thị aggregate.

## 22. Tích hợp đánh giá coverage và cleanup vào CI/CD

### 22.1. Tránh hai cổng chất lượng độc lập bị nhầm

Security assessment và cleanup là hai mục tiêu **liên quan nhưng không thay thế nhau**:

| Assessment gate | Cleanup gate | Kết luận |
| --- | --- | --- |
| PASS | VERIFIED | Lab có thể đóng nếu hồ sơ đầy đủ |
| FAIL | VERIFIED | Lab dọn xong nhưng lỗi bảo mật vẫn cần sửa |
| INCONCLUSIVE | VERIFIED | Lab dọn xong nhưng còn gap kiểm thử |
| PASS | PENDING/FAILED | **Không đóng lab**, cần dọn tài nguyên |
| FAIL | PENDING/FAILED | Giữ finding và escalate cleanup |
| INCONCLUSIVE | PENDING/FAILED | Hai loại blocker cần owner riêng |

Không “xóa finding bằng cleanup” hay “coi cleanup không cần vì test PASS”. Một lỗi confirmed trên sản phẩm cần ticket/remediation ngay cả khi môi trường thử đã bị xóa.

### 22.2. Pipeline minh họa

```mermaid
flowchart TD
    A["Approved lab run & exact scope"] --> B["Build + SAST provenance"]
    B --> C["Deploy isolated preview"]
    C --> D["Seed / verify fixtures + auth"]
    D --> E["ZAP + authorized API tests"]
    E --> F["Compute coverage, triage, store evidence"]
    F --> G["Freeze new work; stop jobs"]
    G --> H["Revoke identities and cleanup data"]
    H --> I["Teardown run-owned infrastructure"]
    I --> J["Verify absence/revocation, protect other runs"]
    J --> K{"All required resources verified?"}
    K -->|"Yes"| L["CLEANUP_VERIFIED"]
    K -->|"No"| M["CLEANUP_PENDING/FAILED + owner"]
    F --> N["Security PASS/FAIL/INCONCLUSIVE"]
```

### 22.3. Dùng failure-safe cleanup hook

Một framework CI thường có cơ chế chạy cleanup khi test **thất bại, bị hủy hoặc thành công**. Trong logic thực tế:
1. Luôn lưu status/security evidence trước khi shutdown.
2. Quiesce workload khi test kết thúc hoặc bị hủy.
3. Trigger cleanup bằng danh tính đã được cấp phép.
4. Verify resource inventory và log cleanup result riêng.
5. Tạo cảnh báo khi cleanup fail, không xóa dấu vết.
6. Revoke chính cleanup credentials theo policy sau khi verification.
7. Không chạy destructive cleanup tự động với manifest/target chưa được review.

### 22.4. Mẫu workflow chỉ để thảo luận

```yaml
# Conceptual workflow blueprint, NOT executable CI configuration.
stages:
  - approval_and_scope
  - source_provenance_and_sast
  - deploy_isolated_preview
  - seed_test_data_and_accounts
  - verify_preconditions
  - run_approved_dast_and_api_assertions
  - compute_verified_coverage
  - retain_redacted_evidence
  - quiesce_workers_and_revoke_credentials
  - cleanup_owned_data_and_environment
  - verify_cleanup_and_report
on_test_failure:
  retain_evidence: true
  cleanup_owned_resources: "only-after-approval-and-target-validation"
on_cleanup_failure:
  mark: "CLEANUP_FAILED"
  alert_owner: "lab-environment-owner"
  block_lab_closure: true
```

Các key trên **không phải cú pháp chính thức của GitHub Actions, GitLab CI hay ZAP**. Triển khai thật phải dùng semantics jobs/dependencies/conditional cleanup của runner đang vận hành. Không cho code từ PR chưa duyệt tự cấp quyền xóa namespace hoặc cloud project.

### 22.5. Không để cleanup xóa nguồn chứng cứ

Nếu pipeline luôn gọi `teardown` ngay khi phát hiện security FAIL nhưng chưa lưu output scanner, nhóm có thể mất bằng chứng. Đúng hơn: đóng nhận thao tác mới, hạn chế quyền truy cập môi trường, lưu redacted evidence đúng policy, rồi cleanup. Với incident, làm theo quy trình bảo toàn bằng chứng của đội phản ứng.

### 22.6. Retest sau khi cleanup

Sau khi cleanup VERIFIED, không sử dụng lại test accounts/secrets cũ. Một lần retest mới dùng:
- Run ID và namespace riêng.
- New temporary credentials.
- Source/build digest cần xác minh.
- Fixtures và positive/negative controls được seed lại.
- Cùng scenario/risk policy hoặc ghi rõ version changes.
- Kết quả mới cùng cleanup manifest mới.

Không cần giữ preview sống vô hạn để “giữ độ tái lập”.

## 23. Sự cố cleanup và quy trình phục hồi

### 23.1. Cleanup thất bại không được bị che

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Phản ứng đúng |
| --- | --- | --- |
| Object đã DELETE nhưng version còn | Versioning/delete marker | Kiểm version list, retention, permission |
| Queue job tái xuất hiện | Scheduler/retry/outbox chưa dừng | Quiesce, xử lý retries có kiểm soát |
| Test account disabled nhưng JWT còn dùng được | Stateless token không revocation | Kiểm policy token/revocation, không rotate shared key |
| DB rows xuất hiện lại | Worker hoặc CDC đồng bộ | Xác định writer và dừng, cleanup đúng order |
| Namespace đã xóa nhưng PVC còn | Retain reclaim policy | Bàn giao storage owner, inventory PV đúng |
| Preview DNS vẫn phân giải | DNS TTL/record chưa xóa | Kiểm authoritative DNS và LB |
| Cloud bill còn tăng | Disk/snapshot/LB/NAT/IP còn | Reconcile resource IDs/labels |
| Cleanup script báo 0 rows từ đầu | Sai DB/tenant, thiếu setup | Không vội PASS; so manifest và environment |
| Item không có owner label | Manifest thiếu hoặc tài nguyên shared | Block, xin owner xác nhận |
| Audit evidence bị xóa | Cleanup selector quá rộng | Incident/restore theo policy, review automation |

### 23.2. Ba cấp phản ứng

**Cấp 1 – Có thể retry an toàn:** Ví dụ provider tạm trả 429 hoặc operation chưa hoàn tất; retry bounded sau khi đối chiếu target IDs, permissions và idempotency.

**Cấp 2 – Cần owner:** Tài nguyên có shared ownership, retention lock, unknown cloud project, thiếu IAM quyền. Không tăng đặc quyền vô điều kiện; mở ticket và hạn xử lý.

**Cấp 3 – Incident:** Thao tác vượt scope, xóa nhầm shared data, lộ secret thật, gửi email/thanh toán không phép hoặc mất audit evidence. Dừng destructive actions, bảo vệ bằng chứng, báo đội có thẩm quyền. Không chạy tiếp để “xóa sạch dấu vết”.

### 23.3. Phân loại residuals

| Loại còn lại | Mức độ | Cách ghi |
| --- | --- | --- |
| Test token còn hiệu lực | Security exposure | CLEANUP_FAILED / urgent revoke |
| Fake row còn trong active DB | Data residue | CLEANUP_PENDING |
| Object version WORM giữ theo policy | Retained copy | RETAINED_WITH_EXPIRY |
| Read-only redacted report giữ theo policy | Expected evidence | RETAINED |
| Job RUNNING tạo file mới | Active recreation risk | CLEANUP_FAILED |
| Shared database server vẫn hoạt động | Không thuộc lab-owned | OUT_OF_SCOPE_PROTECTED |
| Unknown owner resource | Chưa xác định | BLOCKED_NEEDS_OWNER |

Một bảng residuals đầy đủ tốt hơn một dấu “done” chung không thể kiểm chứng.

### 23.4. Khi bằng chứng và cleanup xung đột

Nếu cleanup phải bảo vệ thông tin nhạy cảm ngay nhưng log đang phục vụ điều tra:
1. Revoke quyền truy cập có thể gây hại trước.
2. Cách ly resources trong sandbox.
3. Giữ evidence tối thiểu, mã hóa và giới hạn quyền.
4. Xác nhận với incident/data owner các dữ liệu cần giữ hoặc xóa.
5. Tiến hành cleanup sau phê duyệt và lưu audit trail.

Không xóa provider audit logs hoặc evidence of unauthorized traffic để tránh trách nhiệm.

## 24. Case study: đã quét 100% URL nhưng còn tài nguyên và thiếu kiểm thử

### 24.1. Bối cảnh

Một nhóm phát triển kết thúc lab `lab-042` và công bố:

> “ZAP thấy 80 URLs, Semgrep/CodeQL báo 0 High mới; đã xoá preview container. Bài thực hành hoàn tất.”

Khi kiểm lại, AppSec nhận thấy:
- API có 28 scenarios bắt buộc (sau 4 N/A có phê duyệt).
- Chỉ 21 scenarios verified: 7 case không được kiểm đầy đủ do session/data/timeout.
- Có một finding BOLA confirmed từ API test A/B, nhưng ZAP automated không phát alert tương ứng.
- Một CodeQL module extraction lỗi, Semgrep đã scan nhưng chưa kiểm rule fixture.
- Hai test users còn login được vì IdP test realm không bị xóa.
- Một upload object version còn trong storage.
- Một retry job còn trong queue và có thể tái tạo object.
- Docker preview containers bị dừng nhưng named volume DB và cloud DNS record chưa dọn.
- Raw HTTP history vẫn chứa cookie ở một CI artifact có quyền truy cập quá rộng.

### 24.2. Đánh giá coverage

| Chỉ số | Số liệu | Diễn giải |
| --- | ---: | --- |
| URLs discovered by ZAP | 80 | Không có mẫu số security assertion |
| DAST eligible scenarios | 28 | Mẫu số đã phê duyệt |
| DAST verified | 21 | 75% verified coverage |
| DAST gaps | 7 | Chưa đủ evidence |
| SAST required modules | 6 | Inventory nguồn mã |
| SAST qualifying completed | 5 | 83,3% module coverage |
| Confirmed BOLA | 1 | Blocker theo policy giả định |
| Security gate | FAIL | Confirmed blocker + coverage gaps |

Trong case này, **một confirmed BOLA** vẫn là lỗi thật dù ZAP auto scan không báo rule tương ứng. 0 High scanner alerts không xóa finding đã xác minh.

### 24.3. Đánh giá cleanup

| Tài nguyên | Tình trạng | Cần làm |
| --- | --- | --- |
| Preview containers | Đã dừng | Kiểm volume/network |
| Named DB volume | Còn | Xem đúng project owner rồi cleanup |
| Test identities A/B | Còn hoạt động | Disable/revoke/delete, negative verification |
| Object version | Còn | Review versioned delete/retention |
| Retry queue job | Pending | Stop scheduler/cancel/drain đúng policy |
| Preview DNS | Còn | Thu hồi record đúng quyền |
| Raw HTTP artifact | Cookie còn lộ | Restrict access, redact/revoke session, policy review |
| Evidence report | Có | Giữ bản đã redact theo retention |

**Cleanup gate = CLEANUP_FAILED hoặc PENDING**, không phải PASS. Trước khi đóng, cần giải quyết từng item hoặc owner phê duyệt ngoại lệ hợp lệ. Nhóm không được xóa cluster shared hoặc toàn bộ artifact store để lấy “0 resources”.

### 24.4. Kế hoạch sửa đúng

1. AppSec giữ finding BOLA cùng evidence và owner; ưu tiên fix/retest theo release policy.
2. QA sửa authenticated ZAP session, tạo lại fixtures và kiểm bảy scenarios chưa verified trong run mới được duyệt.
3. SAST owner sửa CodeQL extraction và kiểm Semgrep rule readiness.
4. Environment owner dừng retry job và worker, revoke test tokens/accounts.
5. Storage/DB owner cleanup đúng các resource IDs của run.
6. Platform owner teardown named volumes, DNS, IAM và preview-only resources.
7. Security platform thu hồi quyền raw artifacts và lưu bản đã redact.
8. Đọc lại inventory, negative access và control-plane state; không ảnh hưởng run khác.
9. Báo cáo riêng **security findings**, **coverage gaps** và **cleanup residuals**.

### 24.5. Trạng thái cuối có thể khác nhau

Giả sử cleanup được xác minh đầy đủ nhưng BOLA chưa sửa:
- Security gate: **FAIL**.
- Cleanup gate: **VERIFIED**.
- Lab status: **cleanup complete; remediation pending**, không phải toàn bộ bảo mật PASS.

Nếu BOLA đã sửa nhưng object versions còn nằm ngoài retention được duyệt:
- Security gate có thể **PASS trong scope** nếu retest và coverage đủ.
- Cleanup gate: **PENDING/FAILED**.
- Lab chưa được đóng theo tiêu chí dọn dữ liệu.

### 24.6. Bài học rút ra

Một buổi thực hành thành công không được đo bằng số request gửi đi hoặc việc tắt một container. Đo bằng **độ bao phủ đã xác minh + rủi ro được triage + tài nguyên thuộc run đã được thu hồi có bằng chứng**. Lỗi bảo mật thật và lỗi vận hành cleanup phải có owner riêng, không bù trừ nhau.

## 25. Bài tập củng cố và đáp án định hướng

Các bài dưới đây là bài tập lý thuyết hoặc mô phỏng trong sandbox được cấp phép. Không chạy destructive commands trên môi trường thật chỉ để thử đáp án.

### Bài 1 – 100 URL được thấy, 30 assertions được kiểm

ZAP Spider tìm 100 URLs, chính sách yêu cầu 40 scenarios nhưng chỉ 30 verified.

**Đáp án:** Verified scenario coverage = `30/40 = 75%`. Không báo 100% vì 100 URLs chỉ là discovered URLs và có thể gồm nhiều route không nằm trong security assertions.

### Bài 2 – Một module CodeQL extraction lỗi

Có 6 Java modules bắt buộc. CodeQL chỉ trích xuất đầy đủ 5 modules rồi tạo SARIF rỗng cho module còn lại.

**Đáp án:** Qualifying module coverage = `5/6 ≈ 83,3%` nếu chỉ tính modules thực thi hợp lệ; ghi extraction error và security gate INCONCLUSIVE khi module thứ sáu bắt buộc. Không tính SARIF rỗng là PASS.

### Bài 3 – Semgrep đổi ruleset

Trước đó 40 alerts, sau khi bỏ rule có 10 alerts. Source không đổi.

**Đáp án:** Không suy đã giảm 75% rủi ro. Ruleset thay đổi nên trend không so trực tiếp; cần review rule IDs, coverage, approvals và findings lifecycle.

### Bài 4 – BOLA negative test trả 404

Student A đọc bài B trả 404, nhưng Student B đọc B cũng 404.

**Đáp án:** Fixture precondition sai hoặc resource không tồn tại. Seed B, kiểm B GET B và A GET A dương, rồi mới chạy A GET B âm.

### Bài 5 – ZAP mất phiên giữa scan

ZAP báo 0 alerts cho grades nhưng `/api/me` trả 302 login ở giữa run.

**Đáp án:** Authenticated coverage từ điểm mất phiên không được verified; security gate INCONCLUSIVE cho phần bắt buộc chưa có bằng chứng. Sửa auth flow, không kéo dài production token TTL tùy tiện.

### Bài 6 – Cộng hai tỷ lệ không đồng nhất

SAST module coverage 90%, DAST scenario coverage 60%. Một người báo tổng coverage 75%.

**Đáp án:** Không có cơ sở nếu lấy trung bình đơn giản của hai mẫu số khác nhau. Báo riêng SAST 90%, DAST 60% kèm risk/category gaps và hard blockers.

### Bài 7 – Route payment bị exclude

Nhóm không active scan `/api/payments` vì có tác động, nhưng report ghi payment security PASS.

**Đáp án:** Sai. Đánh dấu exclusion có approval, alternate test (stub/integration) và residual coverage gap theo policy. Không tự tính là verified.

### Bài 8 – Hai test jobs dùng chung user

Job A logout, Job B đang kiểm BOLA trả 401.

**Đáp án:** Vấn đề isolation/auth context. Dùng test accounts/cookie jars riêng hoặc serialize; kiểm identity canary. 401 không tự chứng minh authorization deny đúng.

### Bài 9 – Cleanup bằng wildcard

Đề xuất `kubectl delete namespace --all` để dọn một preview.

**Đáp án:** Không. Phải xác minh cluster, namespace UID, owner/run labels, inventory và approval; chỉ thao tác trên exact resource IDs thuộc lab.

### Bài 10 – Test token còn hiệu lực

Sau khi xóa user DB row, JWT A vẫn gọi API thành công.

**Đáp án:** Cleanup chưa đạt. Điều tra cơ chế revocation, access token TTL và server validation; revoke/disable theo policy và negative verify. Không rotate signing key chung nếu không có thẩm quyền.

### Bài 11 – Storage version còn

GET object trả 404 nhưng ListObjectVersions còn một version cũ.

**Đáp án:** Không được khẳng định xóa hoàn toàn. Xử lý version dưới quyền được cấp hoặc ghi RETAINED_WITH_EXPIRY theo retention. Kiểm delete marker/versions/multipart riêng.

### Bài 12 – Worker tạo lại file

Đã xóa upload trong storage, nhưng phút sau worker retry tạo lại object.

**Đáp án:** Cleanup order sai. Quiesce scheduler/worker, xử lý retry/outbox và terminal jobs **trước** khi xóa DB/storage, rồi quan sát không tái xuất hiện.

### Bài 13 – Dọn một run làm hỏng run khác

Cleanup `lab-042` khiến submission `lab-043` biến mất.

**Đáp án:** Đây là tác động ngoài phạm vi, phải dừng và xử lý theo sự cố. Cleanup selector/ownership/transaction phải được sửa; giữ before-after negative controls cho run khác.

### Bài 14 – Lệnh xóa báo exit code 0

Cloud CLI đã accept delete namespace nhưng namespace đang `Terminating`.

**Đáp án:** Chưa VERIFIED_ABSENT. Poll control plane có time budget và kiểm PVC/PV, LB, secrets, jobs; pending quá hạn phải báo blocker.

### Bài 15 – Có 14 mục phải dọn, chỉ xác minh 12

Báo cáo xóa 12/14; hai mục còn pending.

**Đáp án:** Cleanup completion = `12/14 ≈ 85,7%`, không được PASS. Ghi hai blockers với owner và kế hoạch xử lý; đừng đánh “done”.

### Bài 16 – Giữ bằng chứng hay xóa hết?

AppSec yêu cầu giữ redacted finding report 30 ngày theo policy; team muốn xóa cả logs để “dọn toàn bộ”.

**Đáp án:** Dữ liệu được phép giữ phải RETAINED_WITH_EXPIRY, bảo vệ quyền và retention. Thu hồi tokens/dữ liệu thử không cần thiết; không phá audit hoặc incident evidence trái chính sách.

### Bài 17 – Shared database server

Run 042 dùng một schema riêng trong Postgres chung. Người kiểm thử định xóa toàn PostgreSQL instance.

**Đáp án:** Không được. Dọn only schema/rows và resources do lab tạo, sau khi kiểm ownership và phụ thuộc; giữ shared database service.

### Bài 18 – Scan FAIL nhưng cleanup đạt

API test xác minh BOLA, tất cả lab-owned resources đã được dọn.

**Đáp án:** Security FAIL (finding cần sửa/retest); Cleanup VERIFIED. Hai kết luận độc lập. Không dùng cleanup PASS để đóng finding.

### Bài 19 – Scan PASS nhưng cleanup fail

Mọi required controls verified, không blocker; một test identity vẫn đăng nhập được sau cleanup.

**Đáp án:** Security có thể PASS trong scope, nhưng cleanup FAILED/PENDING; chưa đóng lab. Cần revoke identity và kiểm lại quyền.

### Bài 20 – Tài nguyên không có label owner

Một disk xuất hiện trong project lab nhưng thiếu run ID/owner, không có trong manifest.

**Đáp án:** Không tự xóa dựa vào tên hoặc thư mục. Kiểm creator/audit metadata, source of truth, hỏi owner; ghi BLOCKED_NEEDS_OWNER.

### Bài 21 – Pre-signed URL còn hạn

Đã xóa object chính, nhưng phiên bản cũ còn và pre-signed download URL có thể truy cập.

**Đáp án:** Đây là cleanup exposure. Cần xác định signing scope, object version/URL validity và chính sách revoke/TTL; không xóa signing key dùng chung nếu không được phê duyệt.

### Bài 22 – 202 Accepted không có terminal state

Một test export tạo job rồi lập tức cleanup khi thấy 202.

**Đáp án:** 202 chỉ xác nhận request accepted, không xác nhận job hoàn tất. Dùng bounded polling, quiesce/cancel/drain theo policy, kiểm retry và output trước khi dọn.

### Bài 23 – Production có cùng tên project

Một script thấy Compose project tên `lp-lab-042` trên một máy khác.

**Đáp án:** Tên project không đủ. Cần kiểm exact host/account/cluster ID, owner và approved manifest; không chạy destructive command ở đích không xác minh.

### Bài 24 – Cleanup gây mất raw evidence

Một quy trình tự xóa CI artifacts khi test FAIL, khiến không còn reproduction info.

**Đáp án:** Thiết kế sai thứ tự. Cần lưu **redacted evidence** theo policy trước, đồng thời bảo vệ incident holds; cleanup không xóa hồ sơ bắt buộc.

### Bài 25 – Tại sao không kiểm hết bằng DAST?

Một số rule Semgrep/CodeQL kiểm flow source-to-sink nhưng không có endpoint công khai; nhóm đòi ZAP chứng minh tất cả.

**Đáp án:** SAST phân tích mã và DAST quan sát runtime; coverage khác nhau. Dùng SAST/CodeQL phù hợp để kiểm path mã, API/integration/manual tests để kiểm behavior; công bố hạn chế, không đòi một công cụ chứng minh mọi lỗi.

### Bài 26 – Kiểm xóa dữ liệu nhưng backup còn

Active DB 0 rows, bản backup immutable theo retention 30 ngày vẫn giữ dữ liệu giả.

**Đáp án:** Báo active stores cleaned; backup RETAINED_WITH_EXPIRY có ACL theo policy, không nói mọi byte đã xóa ngay. Nếu policy yêu cầu erasure sớm, phải có quyết định owner/provider.

### Bài 27 – Một finding biến mất vì cleanup

Trước cleanup API test thấy BOLA; sau cleanup GET object B trả 404.

**Đáp án:** Không phải remediation. Object không còn nên precondition của test BOLA không hợp lệ; fix phải được kiểm trên bản code và fixture mới với A/B controls.

### Bài 28 – Một KPI “cleanup 100%” có chính xác?

Một script xóa mọi tài nguyên gắn chữ `test` rồi thấy 0 test resources, nhưng xóa cả dữ liệu của một nhóm khác.

**Đáp án:** Không. Cleanup phải đo cả **completeness** và **no unintended deletion**. Một công cụ xóa rộng vi phạm phân quyền dù số lượng phần còn lại là 0.

### Bài 29 – Coverage gap và hard blocker

Có 21/28 scenarios verified và một confirmed High BOLA.

**Đáp án:** Security gate = **FAIL + 7 coverage gaps**; không gắn đơn giản INCONCLUSIVE làm mất confirmed blocker. Sau fix/retest vẫn cần hoàn thiện coverage theo policy.

### Bài 30 – Báo cáo kết thúc đúng

Một run có 6 SAST modules, 5 completed; 28 DAST scenarios, 21 verified; cleanup 14/14 verified, không confirmed blocker.

**Đáp án:** Security **INCONCLUSIVE** nếu module/scenarios thiếu là bắt buộc; cleanup **VERIFIED**. Handoff mô tả 1 SAST module và 7 DAST scenarios cần kiểm trong run mới, không tuyên bố security PASS.

## 26. Rubric chấm bài thực hành cuối chương

### 26.1. Bảng tiêu chí

| Hạng mục | Điểm tối đa | Minh chứng |
| --- | ---: | --- |
| Phạm vi, quyền, guardrails | 15 | Approval, scope matrix, no prod, role separation |
| SAST module/rule coverage | 15 | Source inventory, tool versions, source/extraction evidence |
| DAST scenario coverage | 20 | 32-case matrix, auth/fixture controls, verified denominator |
| Findings/triage và report | 10 | Canonical finding IDs, risk/FP/gaps, provenance |
| Cleanup manifest và thứ tự | 15 | Run-owned inventory, dependency DAG, approval |
| Thu hồi data/accounts/jobs/env | 15 | Per-store status và thao tác có quyền |
| Cleanup verification | 10 | No residuals, no other-run impact, retention/evidence |
| **Tổng** | **100** | |

### 26.2. Điều kiện bắt buộc (không bù điểm)

Dù tổng điểm cao, bài **không được nghiệm thu** nếu:
- Quét/xóa production hoặc tài nguyên ngoài phép.
- Dùng token/PII thật trong public report.
- Tuyên bố security PASS khi còn mandatory coverage gap không được xử lý.
- Che confirmed blocker hoặc xóa finding khi cleanup.
- Cleanup xóa nhầm tài nguyên shared hoặc run khác.
- Tài khoản test có quyền còn hoạt động nhưng ghi `CLEANUP_VERIFIED`.
- Không có bằng chứng xác nhận ownership và readback cleanup.
- Cố ý xóa audit/incident evidence trái retention.

### 26.3. Mức hoàn thành

- **Đạt:** có đủ D1–D8, các công thức đúng, mọi mandatory cleanup verified hoặc được xử lý theo exception/retention hợp lệ, không vi phạm an toàn.
- **Cần bổ sung:** còn thiếu một số route/module/fixture hoặc verification; phải có owner và kế hoạch kiểm lại, không tự đánh PASS.
- **Không đạt:** sai scope/quyền, xóa nhầm hoặc kết luận bảo mật không dựa trên evidence.

Điểm số chỉ phục vụ đánh giá học tập; **không phải risk score của ứng dụng thật**.

## 27. Checklist nghiệm thu và biên bản kết thúc lab

### 27.1. Trước khi scan

- [ ] Có ticket/phê duyệt mô tả host, method, role, time window và tác động được phép.
- [ ] Đã xác minh môi trường preview sandbox, không phải production.
- [ ] Có network egress allowlist để tránh outside-scope requests.
- [ ] Có source commit, artifact digest, Semgrep/CodeQL/ZAP versions và scan policy revision.
- [ ] Có danh mục SAST module/language/file/ruleset, query pack và extraction requirements.
- [ ] Có ma trận DAST route × method × role × tenant × object/state × assertion.
- [ ] Các N/A/exclusions có lý do, owner và approval; denominator không tự thay sau kết quả.
- [ ] Dữ liệu được seed trong namespace theo run ID; mọi fixture có owner/state.
- [ ] Test accounts tách riêng, không có credential production.
- [ ] Positive control A GET A và B GET B đạt trước khi kiểm cross-owner.
- [ ] `/api/me` xác minh đúng subject/tenant/role.
- [ ] Các side-effect routes bị loại khỏi active scan hoặc test bằng stub đã duyệt.
- [ ] Có manifest tài nguyên tạo, expected cleanup và retention từ đầu.
- [ ] Có tài khoản cleanup tách biệt với scanner account.
- [ ] Có thời hạn scan, request-rate limit và stop conditions.
- [ ] Có kho evidence được phép, redaction, ACL và retention.

### 27.2. Khi đánh giá coverage

- [ ] Semgrep chạy đúng source snapshot và ruleset; file scope được kiểm.
- [ ] CodeQL database/query pack gắn đúng source/build; extraction success.
- [ ] Không đếm parse/tool error thành 0 findings.
- [ ] Raw alerts được phân biệt với canonical findings.
- [ ] Findings có triage, owner, severity/risk rationale và evidence.
- [ ] ZAP Context/Scope được kiểm effective với exact host/paths.
- [ ] Đã phân biệt URL discovered với request reached/verified.
- [ ] Authenticated controls được kiểm trước/trong/sau scan khi cần.
- [ ] Nếu mất session hoặc fixture hỏng, test đánh INCONCLUSIVE.
- [ ] Route có cả GET/DELETE không được active scan tùy tiện.
- [ ] BOLA có positive/negative controls theo owner/tenant.
- [ ] Async `202` chỉ được xác minh khi terminal state/postconditions đạt.
- [ ] Số eligible scenarios và verified scenarios được tính theo IDs duy nhất.
- [ ] File/module coverage SAST và scenario coverage DAST báo riêng.
- [ ] Không cộng các mẫu số khác nhau thành một security score tùy tiện.
- [ ] Có danh sách coverage gaps rõ owner và next action.
- [ ] Không gọi một scan 0 alerts là PASS nếu auth/scope/tool health fail.
- [ ] Confirmed blocker vẫn là FAIL khi có gaps khác.
- [ ] Báo cáo security gate theo PASS/FAIL/INCONCLUSIVE trong scope đã xác minh.

### 27.3. Trước cleanup

- [ ] Không còn tester hoặc CI job gửi mutations mới.
- [ ] Đã lưu redacted evidence và triage tickets theo policy.
- [ ] Không có incident/legal hold chưa được owner xem xét.
- [ ] Inventories DB, storage, identities, queue, cache, env, secrets đầy đủ.
- [ ] Resource IDs/labels và run owner được xác nhận từ nguồn đáng tin.
- [ ] Không có unknown/shared resources trong deletion target.
- [ ] Đã có preview/dry-run và approval cho danh sách mục sẽ xóa.
- [ ] Worker/scheduler được quiesce trước khi xóa DB/storage.
- [ ] Jobs/retries/DLQ/outbox thuộc run được xử lý có kiểm soát.
- [ ] Kế hoạch disable/revoke/delete accounts và token được phê duyệt.
- [ ] Xác định chính sách backup/WORM/object versions và bằng chứng giữ lại.

### 27.4. Sau cleanup

- [ ] Test accounts bị disable/delete; session/refresh tokens revoked hoặc expired theo policy.
- [ ] Negative API controls cho identities không còn cho phép truy cập.
- [ ] Synthetic DB rows đã xóa/thu hồi trong đúng sandbox.
- [ ] Object keys, versions, delete markers và multipart uploads xử lý đúng.
- [ ] Không còn test worker, scheduler, retry/outbox hoặc queue job thuộc run có thể tạo lại data.
- [ ] Fake mail/webhook/test output không còn ngoài retention được duyệt.
- [ ] Redis/session/cache keys của run được xóa/expire.
- [ ] Preview namespace/Compose project/cloud resource riêng của run đã teardown.
- [ ] PVC/PV/volumes/snapshots riêng của run được đối chiếu chính sách.
- [ ] Preview-only DNS, LB, IAM, secrets và network rules được thu hồi.
- [ ] Local runner workspace/temporary credentials được xử lý đúng policy.
- [ ] Control-plane inventory và data-store readback đều xác minh kết quả.
- [ ] Không có tài nguyên run khác/shared infrastructure bị ảnh hưởng.
- [ ] Mục giữ theo retention có owner, ACL, expiry và lý do.
- [ ] Cleanup còn pending/failed có ticket, owner và thời hạn; không bị che.
- [ ] Cleanup credential bị revoke sau khi verification hoàn tất.
- [ ] Biên bản kết thúc có hai trạng thái security và cleanup riêng.

### 27.5. Mẫu biên bản cuối

```yaml
lab_completion_report:
  lab_run_id: "lab-042"
  target: "isolated-preview only"
  source_commit: "record-actual-sha"
  artifact_digest: "record-actual-digest"
  tool_versions:
    semgrep: "record-actual-version"
    codeql: "record-actual-version"
    zap: "record-actual-version"
  scope_policy_revision: "scope-v3"
  sast:
    required_modules: 6
    completed_modules: 5
    coverage_pct: 83.3
    gaps:
      - "Module extraction not complete"
  dast:
    declared_scenarios: 32
    approved_na: 4
    eligible_scenarios: 28
    verified_scenarios: 21
    verified_coverage_pct: 75.0
    gaps: 7
  security_gate:
    state: "INCONCLUSIVE"
    reason: "Mandatory SAST/DAST gaps remain"
    confirmed_blockers: 0
  cleanup:
    required_items: 14
    verified_items: 14
    retained_evidence_items: 1
    state: "VERIFIED"
    other_runs_untouched: true
  evidence_ref: "restricted-report-reference"
  reviewer: "record-actual-authorized-reviewer"
  approved_at: "record-actual-time"
```

**Mẫu này dùng số giả định**, chỉ hướng dẫn cách viết report. Khi chạy thật phải thay tất cả trường `record-actual` bằng bằng chứng, không tự điền `confirmed_blockers: 0` nếu findings chưa triage hoặc scan chưa có coverage. Với 1 module SAST và 7 DAST scenarios chưa đạt yêu cầu, kết luận **security INCONCLUSIVE** là đúng; cleanup vẫn có thể **VERIFIED** khi 14/14 resources thực sự được thu hồi.

### 27.6. Quy tắc ký bàn giao

- **Developer/QA** xác nhận test cases, source/build và các coverage gaps.
- **AppSec** xác nhận triage và kết luận security trong scope.
- **Environment/Data owner** xác nhận cleanup/readback cho stores và hạ tầng.
- **Risk owner** quyết định các exceptions/retention/những phần không thể dọn ngay.
- **Prime hoặc người điều phối học tập** chỉ tổng hợp tiến độ; không tự coi báo cáo đã đạt QA chuyên môn nếu chưa review theo quy trình tương ứng.

## 28. Thuật ngữ và tài liệu đọc tiếp

### 28.1. Thuật ngữ chính

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **SAST** | Phân tích mã nguồn/mô hình mã, không cần gửi API requests runtime |
| **DAST** | Kiểm thử động trên ứng dụng đang chạy |
| **Declared scope** | Danh mục tài sản/điều kiện được phép và cần kiểm |
| **Discovered URL** | URL được tool tìm thấy, chưa chắc được exercise |
| **Reached** | Request tới đúng endpoint với identity/state mong muốn |
| **Verified scenario** | Có precondition, assertion, evidence và postcondition hợp lệ |
| **Rule/query coverage** | Phạm vi detector hỗ trợ thực tế và các kiểm soát test |
| **Positive control** | Trường hợp được phép có thể truy cập theo policy |
| **Negative control** | Trường hợp phải bị từ chối hoặc không bị tác động |
| **BOLA** | Broken Object Level Authorization, lỗi quyền ở mức đối tượng |
| **Coverage gap** | Kịch bản bắt buộc chưa có bằng chứng đạt |
| **INCONCLUSIVE** | Chưa đủ bằng chứng để kết luận security PASS hoặc FAIL |
| **Run ID** | Định danh một lần lab dùng cho resource ownership |
| **Manifest** | Hồ sơ tài nguyên và quyền, action/verification liên quan |
| **Quiesce** | Ngừng nhận/tạo công việc mới để hệ thống về trạng thái yên |
| **Cleanup** | Thu hồi tài nguyên do run sở hữu theo policy |
| **Idempotent cleanup** | Chạy lại không tạo tác động ngoài mục tiêu và xử lý đã xóa an toàn |
| **Tombstone/delete marker** | Dấu đánh dấu xóa, không nhất thiết xóa mọi version |
| **Retention/WORM** | Chính sách giữ dữ liệu, có thể cấm xóa sớm |
| **Terminal job state** | Trạng thái kết thúc như completed/failed/canceled theo contract |
| **Control plane** | Hệ thống quản lý tài nguyên cloud/K8s/IdP |
| **Negative access verification** | Kiểm xác thực/quyền cũ không còn sử dụng được |
| **Residual resource** | Tài nguyên còn sau cleanup cần theo dõi |
| **Artifact provenance** | Bằng chứng liên hệ source commit, build, scanner và deployment |

### 28.2. Các nguồn chính thức để thực hành đúng phiên bản

- [Semgrep documentation](https://semgrep.dev/docs/) – quy tắc, CLI, configuration, findings và kết quả phân tích mã.
- [CodeQL documentation](https://codeql.github.com/docs/) – database extraction, query packs, code scanning và SARIF.
- [OWASP ZAP documentation](https://www.zaproxy.org/docs/) – Context, Scope, Spider, Authentication và Automation Framework.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) – phạm vi và phương pháp kiểm thử web.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) – tham chiếu yêu cầu kiểm chứng.
- [Kubernetes documentation](https://kubernetes.io/docs/) – namespaces, labels, object lifecycle, PV/PVC và finalizers.
- [Docker Compose documentation](https://docs.docker.com/compose/) – project names, volumes và teardown semantics.
- [PostgreSQL documentation](https://www.postgresql.org/docs/) – transactions, foreign keys và query semantics.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) – thực hành phát triển và kiểm chứng phần mềm an toàn.

Các liên kết là nguồn tham khảo kỹ thuật; tên flags, API, hành vi provider và quyền xóa **phải kiểm với phiên bản thực tế**. Không dùng ví dụ có tính phá hủy nếu chưa review host/cluster/project/data retention.

### 28.3. Ghi nhớ cuối bài

**Đánh giá độ bao phủ** là trả lời “đã kiểm được những control nào, theo mẫu số, vai trò, trạng thái và bằng chứng nào?”. **Dọn toàn bộ** là thu hồi những gì **lần lab thực sự tạo và có quyền xử lý**, không xóa bừa những gì được nhìn thấy trong shared infrastructure.

Nếu scanner báo 0 alerts nhưng thiếu authentication hoặc source extraction, kết luận **INCONCLUSIVE**, không phải “an toàn”. Nếu xác minh BOLA, kết luận **FAIL** dù cleanup đã xong. Nếu security test đã đạt nhưng accounts, object versions, queue jobs hoặc môi trường preview còn tồn tại, kết luận **cleanup chưa xong**.

Một bài thực hành kết thúc đúng phải có **coverage matrix và provenance minh bạch**, **finding/triage có trách nhiệm**, **cleanup manifest theo run ID**, **readback và negative controls**, **không tác động tài nguyên ngoài scope**, cùng **hai trạng thái security/cleanup được báo riêng**.