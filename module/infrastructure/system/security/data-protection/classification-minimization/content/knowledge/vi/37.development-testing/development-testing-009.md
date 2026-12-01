# CI artifact cleanup: dọn dẹp tạo tác CI/CD theo phân loại, mục đích và vòng đời dữ liệu

**CI artifact cleanup** là quá trình **kiểm kê, phân loại, giới hạn tạo ra, đặt thời hạn, kiểm soát chia sẻ, thu hồi và xác minh xử lý các tạo tác** mà pipeline tích hợp liên tục/kiểm thử/tạo bản dựng (CI/CD) sinh ra hoặc sao chép. “Artifact” không chỉ là file phát hành: nó có thể là **JUnit XML, HTML test report, screenshot, video E2E, code coverage, build binary, container image, SBOM, package, log, debug bundle, trace, HAR, cache, workspace, database dump, test fixture export, outbox/queue snapshot và bản tải về từ dịch vụ kiểm thử**. Một artifact thường là **bản sao của dữ liệu**, và không trở thành an toàn chỉ vì nằm dưới thư mục `build/` hoặc `test-results/`.

Bài thuộc chương **Development và testing** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module đặt trọng tâm vào **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê và gắn nhãn độ nhạy cảm, mục đích xử lý và chia sẻ đến **masking, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử** trong toàn bộ vòng đời. Vì vậy “cleanup” không đơn thuần là giải phóng dung lượng: phải bảo đảm **artifacts không chứa dữ liệu vượt nhu cầu, chỉ người có thẩm quyền được xem, retention phù hợp, việc xóa không phá chứng cứ hoặc khả năng khôi phục cần thiết, và kết quả xử lý có bằng chứng trong phạm vi thực tế kiểm chứng**.

> **Nguyên tắc:** **Giảm dữ liệu trước khi tạo artifact**, hạn chế nơi sao chép và người nhận, rồi mới áp retention và cleanup đúng đối tượng. Một bước `rm -rf build/` không xóa artifact đã upload, container layers đã push, báo cáo SaaS, cache phân tán, bản nhân vùng hay file đã được tải. Tương tự, **xóa mọi thứ ngay sau test** có thể phá forensic evidence, legal hold, traceability và khả năng khôi phục đã được duyệt.

**Sau bài học**, người học có thể vẽ luồng artifact từ source/fixture đến CI runner và nơi lưu; gắn classification theo nội dung và provenance; định nghĩa owner, purpose, retention trigger, exceptions, hold và approved recipients; viết pipeline tạo artifact tối thiểu; xử lý khác biệt giữa ephemeral workspace, caches, hosted artifacts, image registry, object storage và downstream SaaS; xây state machine/xác minh xóa, không xóa sai version hoặc toàn bucket; sử dụng YAML, shell, SQL, Java/Spring Boot pseudocode, biểu đồ, kiểm thử âm tính, case study và checklist.

**Giới hạn:** Các policy và ví dụ GitHub Actions, GitLab CI, Jenkins, SQL và Java là **mẫu giáo dục có phạm vi nêu rõ**. Hỗ trợ retention, cách hết hạn, quyền tải/xóa, cache behavior và backup semantics phụ thuộc nhà cung cấp, phiên bản, gói dịch vụ và cấu hình tổ chức; phải xác minh các tính năng có hiệu lực trên nền tảng cụ thể. Không có một thời hạn lưu mặc định áp dụng cho mọi log/test/forensic artifact. Bài này chưa thay thế bước kiểm định nội dung chuyên môn STEP 6.

## 1. Artifact trong CI/CD khác source code và runtime data thế nào?

CI/CD chạy trên code, dependency, fixture và môi trường tạm, rồi tạo ra nhiều bản mới:

- **Source/build input**: code checkout, test fixtures, config templates, lockfiles, test keys.
- **Transient runtime**: workspace trên runner, thư mục tạm, in-memory database, Redis, Kafka test container, test browser profile.
- **Build outputs**: JAR/WAR, native binary, package, container image, generated sources, compiled assets.
- **Test evidence**: JUnit/Allure XML, coverage, HTML, screenshots, videos, HAR, API snapshots, fuzzing corpus, test logs.
- **Diagnostics**: stack traces, SQL errors, dumps, heap/core dumps, browser devtools logs, security scan findings.
- **Pipeline metadata**: commit/build refs, PR refs, deployment manifests, SBOM, provenance attestations, signatures.
- **Caches/accelerators**: dependency caches, Docker layers, compiler cache, Gradle/Maven cache, remote build cache.
- **Exported/distributed copies**: hosted job artifacts, object storage, release assets, image registries, package registries, third-party testing platforms.
- **Historical/recovery**: old successful runs, backups, mirrored registries, legal/incident preservation copies.

**Không phải tất cả tạo tác đều cần xóa giống nhau**. Một bản phát hành đã ký có thể cần được giữ theo quy trình supply-chain; một HAR chứa cookie đăng nhập phải có phạm vi truy cập và hạn dùng chặt hơn; log kỹ thuật tổng hợp có thể giữ ngắn hạn nếu đủ cho debug.

### Artifact là bản sao, không phải chỉ một đường dẫn

Ví dụ file `build/reports/tests/test/index.html` ban đầu ở runner, được upload sang nền tảng CI, đính vào pull request, cache qua CDN, copy vào support ticket và tải về laptop. Xóa file runner chỉ thay đổi **một node**. Cleanup cần trả lời **bản nào, ở đâu, do ai quản lý và có khả năng xác minh được gì**.

## 2. Vì sao CI artifacts trở thành rủi ro phân loại và tối thiểu hóa dữ liệu?

Pipeline có thể vô tình xuất dữ liệu sản xuất hoặc bí mật dù test không chủ đích làm vậy:

1. Test thất bại, HTTP client log **full request/response** có access token và PII.
2. Assertion diff ghi **JSON body đầy đủ** vào JUnit XML hoặc PR comment.
3. Screenshot E2E chụp **tên, email, địa chỉ hoặc phiên đăng nhập**.
4. Browser HAR ghi **cookie, Authorization header, query string**.
5. SQL logging để debug đưa **bind parameters** vào console log.
6. Heap/core dump chứa **memory snapshot** với credentials, raw contact, keys.
7. Maven/Gradle/npm cache chứa **file cấu hình hoặc package private**, có thể kéo theo tokens.
8. Container layer vô tình chứa `.env`, service key hoặc test dump dù xóa ở layer sau.
9. Database snapshot dùng test trên staging được **clone từ production**, retention không rõ.
10. Artifact từ fork/PR có thể được tải bởi **nhóm người rộng hơn production**.
11. Test reporting SaaS hoặc vulnerability scanner nhận file/metadata **ngoài processing purpose**.
12. Build logs in tên account, path, region hoặc secrets; một số logs được lưu lâu hơn runtime.
13. Bộ fixture synthetic có reference tới tenant thật, khiến có thể **join với nguồn khác**.
14. Output đã được upload còn tồn tại sau khi branch, PR, user hoặc runner bị xóa.

**Hệ quả:** rò dữ liệu, lưu quá hạn, chia sẻ ngoài mục đích, tái xuất hiện dữ liệu đã xóa và tăng blast radius khi token/runner/third-party bị xâm nhập.

## 3. Phân biệt các thao tác: minimize, redact, revoke, expire, delete, verify

| Hành động | Làm gì? | Không tự làm gì? |
| --- | --- | --- |
| **Minimize at source** | Không tạo raw PII/secret trong log, screenshot, report. | Xóa các artifacts đã phát sinh trước đó. |
| **Mask/redact** | Thay/ẩn trường không cần trong output. | Chứng minh output đã ẩn danh tuyệt đối. |
| **Restrict access** | Giới hạn roles, repositories, CI runners, recipients. | Xóa bytes đã tải hoặc sao chép. |
| **Revoke link/token** | Ngăn một đường truy cập tiếp tục. | Xóa file offline hoặc bản nhân bên ngoài. |
| **Expire by policy** | Đưa artifact tới trạng thái hết hạn theo cơ chế provider. | Bảo đảm vật lý xóa tức thì ở mọi replica/backup. |
| **Delete target** | Yêu cầu xóa đúng artifact/copy/version. | Xóa các bản ngoài phạm vi provider. |
| **Purge** | Loại nội dung theo semantics từng hệ thống. | Giải quyết hold/evidence/DR không có review. |
| **Crypto-erasure** | Có thể làm ciphertext không còn giải được trong thiết kế key isolation phù hợp. | Bảo đảm erasure nếu khóa còn backup/shared hoặc plaintext copies tồn tại. |
| **Verify** | Đối chiếu effective state và chứng cứ. | Chứng nhận những bản sao không quan sát được. |

**Cleanup không đồng nghĩa kết thúc ở một API HTTP 200**. Kết quả có thể là **đã nhận yêu cầu, đang xếp hàng, xóa bản active, giữ bản backup hợp lệ, không đủ quyền quan sát hoặc bản người nhận không thể thu hồi**. Báo cáo phải phản ánh chính xác.

## 4. Phân loại artifact theo nguồn, nội dung và tác động

| Loại artifact | Classification thường phải xem | Ví dụ cần kiểm |
| --- | --- | --- |
| Test XML/JUnit reports | Có thể Internal hoặc Restricted nếu chứa assertion values. | Failed test diff có raw `delivery_phone`. |
| Coverage/HTML reports | Thường chứa mã nguồn/path và diagnostics. | Source fragments, internal endpoints. |
| Screenshots/videos | Có thể chứa màn hình hiển thị PII, token, tenant IDs. | E2E checkout screen. |
| API/HAR/network captures | Có thể rất nhạy cảm. | Cookie, bearer token, body, query parameters. |
| Heap/core/thread dumps | Phải xem như **high-risk** cho tới khi được review. | Secrets trong memory, raw personal data. |
| Build binary/JAR | Code, configs và embedded resources. | `application-test.yml` có credential. |
| Docker image/layers | Bản filesystem snapshot có thể giữ file đã “xóa”. | Multi-stage build để lọt `.env`. |
| SBOM/attestation/signatures | Supply-chain metadata, có thể lộ topology. | Private packages, build paths. |
| Dependency cache | Tùy nội dung/cache key, có thể chứa private files. | `~/.m2/settings.xml` chứa password. |
| Test DB snapshots/dumps | Nhạy cảm theo data source, kể cả test environment. | Production-derived rows, secret hashes. |
| Logs/traces | Có thể chứa PII, credential và identifiers. | HTTP request body, SQL bind values. |
| Fuzzing/crash corpus | Input khai thác và memory dumps; có thể tái tạo secrets. | Sanitizer report dump. |
| Release/package artifacts | Có thể hợp lệ để giữ lâu hơn. | Signed binaries cần provenance và rollback. |
| AI evaluation outputs | Có thể chứa user prompts, transcripts, embeddings. | Test prompt có email thật. |

**Không có quy tắc “tất cả artifacts là Internal”.** Tên file `test_report.html` không chứng minh nội dung sạch; mức nhạy cảm cần được xác định bằng **source, data contract, scan được cấp phép và owner review**. File không quét được phải ở trạng thái **UNOBSERVABLE/REVIEW_REQUIRED**, không tự Public.

## 5. Thang phân loại và metadata nhiều chiều

Ví dụ sử dụng taxonomy quản trị độc lập:

- `sensitivity`: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, `UNKNOWN`.
- `source_kind`: `GENERATED_SYNTHETIC`, `INTERNAL_BUILD`, `PROD_DERIVED`, `REAL_DATA_EXCEPTION`, `THIRD_PARTY`, `UNKNOWN_ORIGIN`.
- `data_categories`: `PERSONAL_CONTACT`, `CREDENTIAL`, `FINANCIAL_RECORD`, `SECURITY_FINDING`, `SOURCE_CODE`, `DIAGNOSTIC`.
- `purpose_ref`: ví dụ `REGRESSION_TEST`, `INCIDENT_INVESTIGATION`, `RELEASE_PROVENANCE`.
- `owner_ref`: nhóm chịu trách nhiệm thay vì email cá nhân.
- `artifact_type`: report, screenshot, image, cache, database dump, SBOM, package.
- `run/build/source_version_ref`: định danh commit, workflow, run attempt, manifest/artifact checksum.
- `storage_location_ref`: runner/CI artifact store/object registry/cache/third-party.
- `recipient_policy_ref`: nhóm được xem/tải/chia sẻ.
- `retention_policy_ref`: chính sách giữ/trigger, không phải flag xóa tùy ý.
- `hold_ref`: legal/security/incident hold nếu có.
- `review_state`: approved, provisional, unobservable, expired, exception.
- `deletion_state`: pending, applied, verified, partial, blocked_by_hold.

### Một số quy tắc quan trọng

- **Unknown không phải Public.**
- **Production-derived không tự được hạ nhãn** sau khi đổi tên hoặc mask sơ sài.
- **Mixed bundle** chứa một file Restricted nên có bảo vệ tối thiểu tương xứng cho bundle; khi cần khác nhau, tách artifact.
- **Metadata cũng có thể nhạy cảm**: tên customer, incident, project, email trong artifact names/tags/paths đều có thể rò qua console/billing.
- **Nhãn không tự enforce**: cần access policies, upload allowlist, secret scanning, retention engine và deletion verification thực tế.

## 6. Data flow: từ test input đến bản sao ngoài phạm vi

```mermaid
flowchart TD
    SRC["Source code / synthetic fixtures"] --> RUN["CI runner and isolated test process"]
    OTHER["Approved staging data exception"] --> RUN
    RUN --> TEMP["Workspace / tmp files / DB / queues"]
    RUN --> TEST["JUnit, screenshots, HAR, coverage"]
    RUN --> LOG["Console log and CI telemetry"]
    RUN --> BUILD["Binary, image layers, packages"]
    TEMP --> CACHE["Remote caches and shared workspaces"]
    TEST --> HOST[("Hosted CI artifact storage")]
    LOG --> HOST
    BUILD --> REG[("Image/package registry")]
    TEST --> SAAS["Third-party test reports"]
    HOST --> DL["Downloaded copies / tickets"]
    REG --> MIR["Mirrors / backups / deployments"]
    CACHE --> BACK["Backup / replica"]
    CLASS[("Classification, lineage and retention registry")] --> HOST
    CLASS --> CACHE
    CLASS --> REG
    CLASS --> SAAS
    HOST --> RECON["Cleanup and verification"]
    CACHE --> RECON
    REG --> RECON
    SAAS --> RECON
    DL --> RECON
```

**Luồng này là mẫu tổng quát**. Một nhà cung cấp có thể không cho phép liệt kê hoặc xóa hết các bản sao nội bộ. Khi đánh giá retention/deletion, phải ghi rõ **nơi có quyền kiểm chứng và nơi chỉ có contractual assurances**.

## 7. Inventory: biết artifact tồn tại ở đâu trước khi cleanup

Không thể xóa đúng thứ chưa được kiểm kê. Inventory nên có tối thiểu:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `artifact_ref` | ID không chứa PII, định danh của bản cụ thể. |
| `source_run_ref` / `attempt_ref` | Workflow/run/retry đã sinh artifact. |
| `source_commit_ref` | Version input/contract sinh ra artifact. |
| `artifact_type` / `format` | JUnit XML, HAR, ZIP, image, DB dump... |
| `digest/version_ref` | Bảo vệ khỏi xóa nhầm đối tượng cùng tên nhưng khác version. |
| `source_kind` | Synthetic, production-derived, internal build, unknown. |
| `classification_ref` | Sensitivity + data category decision có provenance. |
| `purpose_ref` / `owner_ref` | Ai cần bản này và vì sao. |
| `storage_target_ref` | Nơi lưu/provider, account, region, store. |
| `recipients_ref` | Người/tổ chức có quyền access hoặc bản được phân phối. |
| `retention_ref` / `start_event` | Chính sách và trigger dùng xác định hạn. |
| `hold/ref` | Điều kiện giữ, căn cứ review và expiry của hold. |
| `copy_lineage_refs` | Runner → uploaded artifact → mirror → ticket → download. |
| `cleanup/evidence_state` | Disposition decision, attempts, verified scope và residual. |

### Độ phủ phải tính cả ngoài runner

- Hosted CI artifacts và **job logs**.
- Caches, workspaces và **container layers**.
- Registry images/packages, signed release assets.
- E2E browser artifacts, screenshots, recordings, videos, HAR.
- Test database snapshots, object storage, message DLQ.
- SaaS bug tracker, reporting plugins, security scanners.
- Nhóm **artifact được người dùng tải** và sao chép sang chat/email.
- Backups, cross-region mirrors và cold archives.

**Đừng suy “không có artifact” từ API listing rỗng** nếu crawler chỉ nhìn một org/repo/branch hoặc account thiếu quyền. Cần `coverage=PARTIAL/UNKNOWN` với reason và owner.

## 8. Artifact lifecycle: từ tạo tới xác minh disposition

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CLASSIFICATION_PENDING
    CLASSIFICATION_PENDING --> APPROVED_SCOPED
    CLASSIFICATION_PENDING --> QUARANTINED
    APPROVED_SCOPED --> UPLOADED_OR_STORED
    UPLOADED_OR_STORED --> ACTIVE_FOR_PURPOSE
    ACTIVE_FOR_PURPOSE --> RETENTION_REVIEW
    RETENTION_REVIEW --> HOLD_ACTIVE
    RETENTION_REVIEW --> DISPOSITION_APPROVED
    HOLD_ACTIVE --> RETENTION_REVIEW
    DISPOSITION_APPROVED --> DELETE_REQUESTED
    DELETE_REQUESTED --> DELETE_APPLIED
    DELETE_REQUESTED --> RETRY_OR_PARTIAL
    RETRY_OR_PARTIAL --> DELETE_REQUESTED
    DELETE_APPLIED --> VERIFIED_IN_SCOPE
    VERIFIED_IN_SCOPE --> [*]
    QUARANTINED --> RETENTION_REVIEW
```

**Cần tách trạng thái**:

- `APPROVED_SCOPED`: artifact được phép lưu/chia đúng nơi; không đồng nghĩa clean.
- `RETENTION_REVIEW`: có trigger đến hạn, chưa được phép xóa nếu còn hold.
- `DELETE_REQUESTED`: yêu cầu xóa đã gửi, chưa biết provider thực hiện chưa.
- `DELETE_APPLIED`: API/engine đã áp trên target, nhưng cần hậu kiểm.
- `VERIFIED_IN_SCOPE`: có bằng chứng cho **những target đã quan sát**, không bảo đảm mọi copy offline.
- `RETRY_OR_PARTIAL`: transient errors, provider timeout, cannot enumerate mirrors.
- `HOLD_ACTIVE`: không xóa khi còn nghĩa vụ giữ hợp lệ trong phạm vi đó.

Để tránh race, xử lý cùng **artifact ID + immutable version/digest**, không chỉ dựa tên `latest.zip`.

## 9. Minimization trước cleanup: chặn rò ngay từ nguồn

Một chương trình hiệu quả ưu tiên thứ tự:

1. Dùng **synthetic fixtures** thay vì clone raw production.
2. Tắt full request/response logging, SQL bind-value logging, debug dumps không cần.
3. Test assertions báo **field name + mismatch reason**, không dump full customer object.
4. Screenshots dùng **test accounts/dữ liệu giả**, không chụp người dùng thật.
5. Không upload `**/*` hoặc toàn workspace khi chỉ cần một report.
6. Không copy `.env`, cloud credentials, browser profiles hoặc service account files vào artifact.
7. Không lưu unredacted HAR, heap dumps, core dumps theo mặc định.
8. Chạy secret/content scan trước upload khi phù hợp, đánh dấu unscannable/coverage gaps.
9. Tách restricted evidence khỏi thông tin debugging thông thường; **chỉ người có quyền mới tải**.
10. Giữ artifact có purpose/retention thực; tắt các uploads không phục vụ kiểm thử/forensic.
11. Không đặt PII vào artifact names, log tags, build labels, cache keys.
12. Đảm bảo file **đã redact thật ở byte-level** trước upload, không che bằng CSS/UI hay loại khỏi HTML index mà vẫn nằm trong ZIP.

**Một báo cáo JUnit XML là output có thể chứa dữ liệu test.** Nội dung failure message, `system-out`, `system-err`, screenshots linked và custom attachments phải được review riêng.

## 10. So sánh retention và cleanup theo loại đích

| Target | Điều kiện xử lý | Bẫy phổ biến |
| --- | --- | --- |
| **Runner workspace/tmp** | Dọn sau job hoặc hủy run; ưu tiên ephemeral isolation. | Runner tự quản vẫn có persistent disk/swap/layers. |
| **Hosted CI job artifacts** | Retention theo run/artifact/policy, xóa bằng API/provider features. | Xóa local workspace **không** xóa bản upload. |
| **CI logs** | Tùy retention platform/job và audit obligations. | Không coi `rm *.log` xóa bản console đã ingest. |
| **Remote cache** | Cache key/permissions/TTL/eviction theo backend. | PR fork có thể read/cache-poison theo cấu hình. |
| **Test reports/SaaS** | Artifact lifecycle và hợp đồng processor/recipient. | SaaS giữ screenshots/video sau CI expiry. |
| **Container image registry** | Tag/digest refs, rollout/rollback/recovery review. | Xóa tag không chắc xóa manifest/layers/digests. |
| **Package/releases** | Supply-chain/provenance/rollback và record schedule. | Cleanup theo filename không xem release dependency. |
| **Object storage** | Versioning, lifecycle, retention lock, hold, replication. | Delete marker không chắc xóa version cũ. |
| **Test DB/queue** | Drop scoped namespace, truncate/cleanup approved test records. | Shared DB có dữ liệu khác; không drop cả cluster. |
| **Downloaded/offline copies** | Owner/recipient notification, contract/disposition evidence. | Thu hồi link không xóa file đã tải. |
| **DR backups** | Recovery chain, RPO/RTO, approved retention/hold. | Xóa snapshot nhầm có thể phá restore. |

**TTL không đồng nhất với xóa hoàn toàn.** Cleanup phải mô tả semantics ở từng hệ và có phương án xử lý bản sao còn tồn tại.

## 11. Retention theo purpose, data category và loại evidence

Một lịch retention không nên chỉ nói “artifacts giữ 30 ngày”. Cần xét:

- **Purpose:** debug ngắn hạn, test regression, compliance evidence, security incident, release rollback.
- **Loại dữ liệu:** synthetic test report, PII/credential exposure, security finding, binary, signed release.
- **Trigger:** run completed, PR closed, incident closed, case resolved, new release supersedes old, explicit approved disposal.
- **Nguồn của dữ liệu:** generated, production-derived, third party, unknown.
- **Quyền truy cập và người nhận:** chỉ nhóm test, security reviewers, auditors, partners.
- **Hold:** legal, dispute, incident response; cơ chế gia hạn/duyệt hết hạn.
- **Hệ thống đích:** provider artifacts, caches, object versions, container registries, local downloads.
- **Khả năng phục hồi:** required rollback/support windows, backup chain, key dependencies.

### Ví dụ ma trận quyết định, không phải thời hạn mặc định

| Artifact | Trigger mẫu | Chiến lược |
| --- | --- | --- |
| Unit-test XML tổng hợp | Run hoàn tất. | Giữ trong approved short-lived debugging window rồi expire. |
| Screenshot E2E synthetic | Test result được ghi nhận. | Giữ theo purpose, giới hạn sharing/report SaaS. |
| Restricted HAR do lỗi khẩn | Incident resolved / approved retention trigger. | Quarantine, kiểm hold, xóa đúng targets, review secrets. |
| Signed release binary + SBOM | Release lifecycle/supersession. | Giữ theo supply-chain/rollback policy riêng. |
| CI cache | Key invalidated hoặc không còn cần build. | TTL/size budget, không lưu credential. |
| Production-derived DB dump exception | Authorized purpose kết thúc. | Hủy isolated copy, verify target/caches/logs, handle backup. |
| Forensic evidence | Incident/legal evidence schedule. | Hold/chain-of-custody, không auto-purge. |

**Chọn thời hạn dựa trên chính sách thực tế được phê duyệt**, không lấy một số ngày minh họa làm quy định chung. Nếu một artifact kết hợp report tổng hợp và raw PII, **tách bundle** để báo cáo thường không bị giữ/được chia cùng quyền với sensitive evidence.

## 12. Provenance và classification của artifact dẫn xuất

Một fixture `GENERATED_SYNTHETIC` có thể tạo ra screenshot/log tương đối ít rủi ro, nhưng **chỉ khi không có live secret hoặc real data được nạp thêm**. Ngược lại, “test suite” dùng bản database staging copy production có thể tạo ra hàng trăm reports và logs **production-derived**.

### Propagation có kiểm soát

- Source data classification + **dữ liệu thực sự được đưa vào output** quyết định protection floor.
- Transform “mask” phải kiểm **byte-level output**, hidden fields, metadata, bundled files.
- Aggregate cần xem **nhóm nhỏ và khả năng tái nhận diện** trước khi hạ nhãn.
- Sản phẩm build có thể **nhúng test fixtures/config**; không coi binary luôn sạch nếu kiểm compile thành công.
- Snapshot/golden file giữ actual response payload có thể là **bản copy ngoài data map**.
- Retry/failed job có thể upload **nhiều bản artifacts cùng nội dung**, mỗi bản cần retention/owner.
- Upload từ job chạy code PR không đáng tin phải có **trust boundary** và quyền/secret riêng.

### Manifest cho mỗi artifact

```yaml
ci_artifact_manifest:
  artifact_ref: test-report-demo-run-018-attempt-2
  artifact_version_ref: sha256-reviewed-byte-digest
  source:
    repository_ref: commerce-service
    workflow_ref: trusted-test-workflow
    run_ref: ci-run-demo-018
    attempt_ref: attempt-2
    fixture_provenance_ref: generated-synthetic-suite-v3
  artifact:
    kind: TEST_REPORT
    format: JUNIT_XML
    required_paths:
      - build/test-results/test/
    prohibited_paths:
      - .env
      - credentials/
      - raw-db-dumps/
      - browser-profiles/
  classification:
    sensitivity: INTERNAL
    categories:
      - SYNTHETIC_TEST_RESULTS
    decision_ref: artifact-approval-demo-31
    review_state: APPROVED
  governance:
    owner_ref: team-commerce-quality
    purpose_ref: REGRESSION_DIAGNOSTICS
    approved_storage_ref: trusted-ci-artifact-store
    allowed_recipients_ref: developers-of-commerce
    retention_policy_ref: approved-short-lived-diagnostics-v2
    hold_ref: null
  verification:
    no_production_records_as_inputs: true
    secret_scan_ref: synthetic-artifact-scan-demo-20
    source_to_target_lineage_required: true
```

Các giá trị trong manifest là **tham chiếu minh họa**; không được coi một flag `no_production_records_as_inputs=true` là bằng chứng nếu generator/test runtime thực đã truy cập production. Manifest cần gắn với **bytes/version cụ thể**, không dùng chung approval cho artifact đã khác nội dung.

## 13. Ai được tạo, tải, kéo dài hạn, xóa và xác minh?

| Vai trò | Thẩm quyền hợp lý | Phải tránh |
| --- | --- | --- |
| **CI job** | Tạo artifact theo contract, upload đúng đích. | Tự nâng nhãn Public/đặt retention vô hạn. |
| **Test developer** | Xem diagnostics đúng repo/team và purpose. | Tải raw production dump vì “chỉ debug”. |
| **Data owner** | Xác nhận loại dữ liệu, purpose và retention. | Cấp quyền broker/cache/registry rộng không qua platform review. |
| **Security/privacy** | Review Restricted evidence, suspected credential exposure. | Đòi full artifact read-all vô hạn. |
| **CI administrator** | Quản lý runner, policies và artifact access. | Tự bỏ qua immutable hold hoặc xóa mọi evidence của mình. |
| **Release owner** | Giữ/revoke signed release, rollback/provenance. | Cleanup tất cả image/tag “cũ” khi còn deployment phụ thuộc. |
| **Lifecycle service** | Thực thi approved delete/expiry đúng target. | Chấp nhận arbitrary path/bucket từ HTTP caller. |
| **Auditor/reviewer** | Xem metadata/evidence phù hợp. | Mặc định xem raw screenshots, HAR, database dumps. |
| **External report provider** | Xử lý trong contract và cấp quyền/retention được duyệt. | Sao chép dữ liệu ngoài scope hoặc giữ không rõ hạn. |

**Phân tách nhiệm vụ (SoD)** khi hành động có tác động lớn: reviewer phê duyệt hold/release, deletion operator thực thi, auditor xác minh. Một người không nên vừa tự loại chứng cứ vừa xác nhận việc xóa của chính họ khi nghĩa vụ yêu cầu độc lập.

## 14. GitHub Actions: giới hạn artifact ngay tại bước tạo và upload

Ví dụ dưới đây thể hiện **một workflow thử nghiệm trên nhánh tin cậy dùng dữ liệu synthetic**. Hạn minh họa `retention-days: 3` không phải chính sách chung; phải phù hợp giới hạn repo/organization và retention được duyệt. Cú pháp và action versions cần kiểm lại khi triển khai.

```yaml
name: synthetic-regression-check
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run synthetic tests only
        run: ./gradlew test --no-daemon
        env:
          TEST_DATA_MODE: SYNTHETIC_ONLY
          HTTP_CAPTURE: "false"
          RAW_SQL_BIND_LOGGING: "false"

      # This placeholder should be implemented by a real policy gate.
      # It must inspect only the intended outputs before upload.
      - name: Verify artifact manifest and content
        if: always()
        run: |
          test -f ci/artifact-policy-approved.marker
          test -d build/test-results/test
          ./ci/verify-safe-test-results.sh build/test-results/test

      - name: Upload only approved test results
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: test-results-synthetic
          path: build/test-results/test/
          if-no-files-found: error
          retention-days: 3
```

**Cảnh báo về ví dụ:** Các file `ci/artifact-policy-approved.marker` và `./ci/verify-safe-test-results.sh` là **placeholder**, không tồn tại mặc định và **không phải bằng chứng kiểm tra bảo mật**. Lệnh `test -f` không xác minh signer, manifest version hay nội dung; triển khai thật phải sử dụng **approved validator** kiểm contract, provenance, secret/PII scan, artifact bytes, policy/target và trạng thái từ một nguồn tin cậy. `if: success()` chỉ upload trên các bước trước đó thành công; nếu cần diagnostics khi test thất bại, thiết kế nhánh **redacted restricted diagnostics** riêng, không đổi thành `if: always()` rồi vô tình upload raw dump.

### Những controls thực sự cần tại GitHub Actions

- **Repository/organization retention settings** có thể giới hạn ngày lưu tối đa; kiểm cấu hình có hiệu lực thay vì coi YAML là toàn bộ policy.
- `actions/upload-artifact` và artifact API cần kiểm **scope tải/xóa, quyền workflow token, viewer access, download paths và phiên bản action**.
- **Workflow logs** có retention/visibility riêng với artifacts; xóa workspace không xóa console output.
- **Caches** thường do cơ chế/cache API và policies riêng quản lý, không tự hết hạn theo `retention-days` của uploaded artifact.
- **PR từ fork/untrusted code** có trust boundary riêng; không truyền live secret/token production cho workflow có thể bị thay code và không cho workflow privileged tải artifact không kiểm tra từ run không tin cậy.
- **Rerun/attempt** có thể tạo artifacts mới với identity khác; không dựa duy nhất tên `test-results` để xóa.
- **Third-party actions** có thể thu thập/upload diagnostics khác ngoài đoạn YAML; cần review permission, network, pinning và contracts phù hợp.
- Khi một artifact có finding Restricted, cleanup phải xét **bản đã upload, logs, các bản tải và mirrors**, không chỉ thay code cho run tiếp theo.

### Anti-pattern từ wildcard upload

```yaml
# ANTI-PATTERN: do not copy this into a trusted pipeline.
# with:
#   path: |
#     .
#     build/
#     **/*
```

Wildcard quá rộng có thể upload **`.env`, local credentials, coverage-with-source, screenshots, dumps và browser profiles**. Thay bằng allowlist theo artifact type và kiểm trực tiếp **danh sách file cuối cùng được upload**.

## 15. GitLab CI: artifacts, reports, cache và thời hạn là các bề mặt riêng

GitLab CI có thể cấu hình `artifacts`/`reports`/`expire_in` và `cache`; semantics giữ artifacts của pipeline, job logs, runner workspace và cách expire được thực hiện cần kiểm theo **phiên bản và chính sách project/instance**.

### Ví dụ minh họa về report đã được kiểm

```yaml
stages:
  - test

synthetic_test:
  stage: test
  image: eclipse-temurin:21-jdk
  script:
    - ./gradlew test --no-daemon
    # Example validator path: implement and authorize for your project.
    - ./ci/validate-allowlisted-report.sh build/test-results/test
  artifacts:
    when: on_success
    name: "synthetic-test-results"
    paths:
      - build/test-results/test/
    reports:
      junit: build/test-results/test/TEST-*.xml
    expire_in: 3 days
```

**Lưu ý:** `expire_in: 3 days` là **ví dụ**, không cam kết provider đã xóa vật lý ngay sau 3 ngày hay job logs/caches cũng áp cùng thời hạn. Các semantics như giữ artifacts của pipeline thành công gần nhất, manual keep, reports và administrator retention cần được kiểm trên cấu hình đang chạy. Nếu file validator là một script trong repo không đáng tin, **nó không thể tự chứng minh artifact an toàn** chỉ vì exit code 0; CI job cần trust boundary/validator policy riêng.

### Phân biệt ba thứ

| Thành phần | Bề mặt | Hướng xử lý |
| --- | --- | --- |
| `artifacts.paths` / `reports` | Tệp do job upload để xem hoặc downstream dùng. | Allowlist, classification, `expire_in` và quyền tải/xóa. |
| `cache` | Dữ liệu giúp job sau nhanh hơn. | Chỉ cache dữ liệu không nhạy cảm; key/scope/eviction riêng. |
| `job logs` / `trace` | Output stdout/stderr và metadata của runner/job. | Secret/PII log minimization, retention và access riêng. |

**Một artifact đã hết hạn không đồng nghĩa mọi cache/workspace hoặc external copy đã xóa.** Phải có inventory và evidence theo từng target.

## 16. Jenkins: build retention, archived artifacts và workspace cleanup

Jenkins có thể dùng **build discarder**, lưu artifacts và cleanup workspace; một số thao tác phụ thuộc plugins, storage backend hoặc chính sách controller/agent. Ví dụ Jenkinsfile mang tính giáo dục:

```groovy
pipeline {
    agent any

    options {
        buildDiscarder(logRotator(
            numToKeepStr: '20',
            artifactNumToKeepStr: '10'
        ))
    }

    stages {
        stage('Synthetic regression') {
            steps {
                sh './gradlew test --no-daemon'
                sh './ci/validate-allowlisted-report.sh build/test-results/test'
            }
        }
    }

    post {
        success {
            junit testResults: 'build/test-results/test/TEST-*.xml'
            archiveArtifacts artifacts: 'build/test-results/test/TEST-*.xml',
                             fingerprint: true,
                             allowEmptyArchive: false
        }
        always {
            // Requires the relevant workspace-cleanup plugin
            // and agent/backend-specific verification.
            cleanWs()
        }
    }
}
```

### Đừng nhầm tên tính năng với bằng chứng cleanup

- `buildDiscarder` giới hạn history/artifacts theo cách job/backend thực hiện, **không chứng minh bản đã copy sang external storage** biến mất.
- `archiveArtifacts` tạo bản tại storage Jenkins/đích cấu hình; `cleanWs` dọn workspace không xóa bản đã archive.
- `junit` có thể parse và hiển thị **test failure messages/system output**; nếu chúng chứa PII, report trong UI/controller vẫn nhạy cảm.
- `fingerprint` giúp truy nguồn artifact nhưng không phải cơ chế xóa.
- `cleanWs` là plugin-dependent; nếu không có plugin/cấu hình phù hợp, pipeline có thể lỗi; cần xác minh tại hệ thống thật.
- Agent container tạm không tự đồng nghĩa không còn **caches, mounts, Docker volumes, controller logs và object storage artifacts**.
- `post { always { ... } }` cần được thử khi job fail/abort, và không nên cố chạy bước privileged cleanup từ code PR không tin cậy.

**Đừng đặt thông số giữ bản dựng giống nhau cho incident evidence, signed release artifacts và test logs**; mỗi loại có purpose/approval riêng.

## 17. Những nền tảng CI, test reporting và cloud build khác

Những hệ như CircleCI, Azure Pipelines, cloud build services, Bitbucket Pipelines, Buildkite hoặc nền tảng test reporting SaaS có cơ chế artifact/caches và retention khác nhau. Thay vì mặc định một cú pháp chung, hãy lập **capability matrix**.

| Khả năng cần kiểm | Câu hỏi triển khai |
| --- | --- |
| Upload paths | Hỗ trợ allowlist tuyệt đối hay wildcard? Có đính file ẩn? |
| Permissions | Ai có thể download artifact theo repo/project/run/job? |
| Artifact TTL | Tính từ lúc nào, có org cap, archive/keep exemption? |
| Log retention | Console/job metadata có cùng hạn với artifacts không? |
| Cache controls | Có xóa theo key, scoped branch, namespace, tuổi hay kích thước không? |
| Source trust | PR/fork có thể thao túng upload path/policy script không? |
| Cross-region copies | Provider/processor có nhân dữ liệu sang region khác không? |
| External reports | Có giữ screenshot/video/HAR hoặc raw failure payload không? |
| API deletion | ID có immutable, hỗ trợ delete theo version, async status? |
| Audit | Có event cho download, share, expire, delete, hold và admin override không? |
| Backup/DR | Mất bao lâu bản backup provider được xử lý theo chính sách? |
| Legal/security holds | Có thể ngăn cleanup ở scope được duyệt không? |
| Failure behavior | Timeout/429/permission denied có làm job “success” giả không? |

**Cần xác minh bằng test quyền thực và vendor documentation của phiên bản đang sử dụng.** Một nhãn `RESTRICTED` trong manifest CI không tự thêm row-level data masking hoặc ngăn website ngoài hệ thống tải bản được share.

## 18. CI caches: tối ưu hiệu năng không phải nơi lưu dữ liệu tự do

Cache thường có thời hạn riêng và **khả năng chia sẻ giữa jobs/branches/runners**. Nếu cache chứa file nhạy cảm, việc dọn workspace không đủ.

### Rủi ro thường gặp

- Dependency cache chứa `settings.xml`, `.npmrc` hoặc package config có token.
- Build cache chứa generated classes/resources nhúng secret hoặc private business schema.
- CI key dùng **tenant email/customer ref** làm cache key, để lộ metadata.
- Shared runners cho phép một job khác đọc cache theo key/restore scope quá rộng.
- Cache từ PR không tin cậy ảnh hưởng job privileged sau đó (cache poisoning).
- Local Docker/Gradle/Maven caches giữ file và logs lâu sau khi job kết thúc.
- Cache đối tượng có backup/replica riêng, ngoài `expire_in` của artifacts.
- Cache eviction dựa LRU/size không đồng nghĩa retention theo dữ liệu cá nhân.

### Biện pháp

1. **Không cache secrets, raw PII, DB dumps, browser profiles hoặc unrestricted reports**.
2. Nếu cache cần, dùng key/namespace **không chứa định danh cá nhân** và scope branch/job/role phù hợp.
3. Cấm chia sẻ cache từ untrusted PR tới privileged release jobs trừ khi được thiết kế chống poisoning.
4. Kiểm cache contents, restore/extraction paths, symlinks và permissions.
5. Có eviction/cleanup theo policy backend, **không coi cache bất biến hoặc tự sạch**.
6. Đo inventory/cost/TTL/copy paths và ghi gaps nếu provider không cho enumerate/delete.
7. Áp test anti-leak **khi cache hit** lẫn cache miss; một pipeline chỉ test cold cache có thể bỏ sót bản cũ.

**Cache không phải backup** và cũng không nên được dùng làm kho evidence có hold. Khi bằng chứng phải giữ, chuyển sang hệ thống được phân quyền với retention/chain-of-custody rõ.

## 19. Container images, OCI layers và package registry

Một Dockerfile có thể **COPY file nhạy cảm vào image rồi RUN rm để xóa**, nhưng layer trước đó vẫn có thể chứa bytes. CI artifact cleanup do đó phải bao gồm **image build context, layers, registry manifests, multi-platform images, signatures và mirrors**.

### Ví dụ anti-pattern

```dockerfile
# ANTI-PATTERN: do not use.
FROM eclipse-temurin:21-jdk
COPY . /workspace
RUN rm -f /workspace/.env
# A prior layer may still contain the copied credential bytes.
```

### Thiết kế tốt hơn

- Dùng **`.dockerignore` và explicit COPY allowlist**; không đưa `.env`, fixture production hoặc secrets vào build context.
- Ưu tiên **multi-stage builds** chỉ copy runtime artifact đã được kiểm tra.
- Dùng secret mounts/CI secret injection đúng cách, không biến secret thành `ARG`/`ENV` lưu trong layers/history khi cơ chế không bảo vệ.
- Scan release image/layers/artifact bằng bộ kiểm phù hợp, giới hạn người xem findings.
- Giữ **immutable digest references** để cleanup đúng image, không xóa theo mutable tag `latest`.
- Phân biệt **untagging**, xóa manifest, garbage collection, registry replication và backups.
- Kiểm **deployments đang dùng digest, rollback, release attestations, SBOM và provenance** trước khi xóa.
- Nếu có real secret trong image đã phát hành, **rotate/revoke credential** và xử lý downloaded/mirrored copies; xóa image trong một registry không làm credential hết hiệu lực.

### Ma trận lựa chọn

| Trường hợp | Hướng xử lý |
| --- | --- |
| Temporary PR image | Retention ngắn theo project, deny cross-scope sharing, verify digests. |
| Release image đã ký | Theo policy release/rollback và dependency inventory. |
| Image chứa live secret | Incident containment, revoke/rotate, xử lý các copies và audit. |
| Image dùng trong DR | Review recovery dependencies, tránh dọn chỉ vì “không pull gần đây”. |
| Untagged layers | Registry garbage collection theo vendor semantics và retention/hold. |

## 20. Runner workspace, temporary files và ephemeral isolation

**Ephemeral runner** giúp hạn chế dư lượng giữa runs, nhưng cần xem nơi dữ liệu thực đi qua:

- Local workspace và file tạm.
- Container mounts và Docker volumes.
- Browser profiles, screenshots, downloaded files.
- Test databases/containers, Redis/Kafka state.
- Host disk, swap, RAM/core dumps.
- Shared remote caches, mounted secret files.
- Runner logs và node/host telemetry.
- Network proxy logs và external services.
- Persistent self-hosted agent giữa jobs.

### Cleanup của workspace khác “xóa an toàn vật lý”

Xóa thư mục là **bỏ bản nhìn thấy trên filesystem theo quyền hiện tại**; SSD, snapshot, encrypted disk, virtual machine image hoặc filesystem backup có thể còn dữ liệu. Trong môi trường có dữ liệu Restricted, ưu tiên **isolate runner, ephemeral volumes, encryption/key lifecycle, disable broad debug capture và provider retention policy**, không dựa `shred` hoặc một lệnh xóa làm chứng cứ erasure.

### An toàn khi lập trình cleanup

- Đường dẫn đích phải đến từ **trusted workspace root/manifest**, không ghép từ PR title, branch name, HTTP input hay artifact name chưa validate.
- Chặn xóa thư mục gốc, home folder, repository ngoài scope, shared mounts hoặc symlink trỏ ra ngoài.
- Dùng API xóa theo **immutable target ID/version** khi platform hỗ trợ; không suy từ wildcard.
- Check namespace/tenant/repo, current state, owner và retention/hold trước khi xóa.
- Delete có **idempotency và dry-run/approval** tùy tác động, không chạy script destructive global cleanup chỉ để đạt “green CI”.
- Nếu cleanup fail, ghi `PARTIAL` với reason/owner; không giả vờ job đã xóa xong.
- Tránh lưu raw deleted-file contents trong cleanup logs.

## 21. Trust boundary: code từ pull request và quyền xóa artifact

Một workflow chạy test trên code không tin cậy có thể:

- Sửa script `cleanup.sh` để xóa ngoài phạm vi.
- Làm validator báo “clean” giả.
- Tạo symlink khiến uploader đọc secret.
- Đính raw data vào test report/log trước khi pipeline upload.
- Poison remote cache.
- Tải artifact từ run privileged hoặc dùng token có quyền xóa toàn repo.
- Giữ lại file trong package/OCI layer dù workspace đã dọn.
- Gửi dữ liệu qua outbound network thay vì artifact API.

### Kiến trúc hai lớp

**Lớp 1 — untrusted build/test:** dùng synthetic data, token tối thiểu, không production secrets, restricted network, không cấp delete-admin/cloud-wide grants.

**Lớp 2 — trusted validation/publishing/cleanup:** tách khỏi code PR không tin cậy; kiểm byte-level contents từ run không tin cậy, approved manifest/version và safe allowlist; thực hiện publish/delete qua service identity hẹp, có audit.

**Không được xem file marker hoặc exit code do PR tạo là approval độc lập**. Validator phải được tin cậy theo threat model và có khả năng giới hạn/disallow arbitrary path, destination và privileged action.

## 22. Test reports, HTML, screenshots, HAR và hidden fields

Một report “đọc trên UI thấy đã mask” có thể vẫn chứa **raw bytes**:

- `JUnit XML`: `failure` text, `system-out`, `system-err` hoặc serialized exception.
- `HTML report`: hidden DOM, source map, embedded JSON/JS, comments, links tới raw screenshots.
- `Screenshot`: PII trong pixel, filename/EXIF/metadata.
- `Video`: full browser session, notification/toast, clipboard nội dung.
- `HAR/network log`: bearer tokens, cookies, headers, URL query, response bodies.
- `ZIP`: nested archive, hidden folders, file versions còn raw.
- `PDF/Office`: hidden text, speaker notes, comments, embedded objects, hidden worksheets.
- `Coverage source view`: snippets chứa hardcoded credentials hoặc proprietary code.
- `Error report`: stack traces và raw SQL bind variables.
- `Assertion snapshot`: toàn DTO/event body, field mới thêm tự xuất hiện.

### Bảo vệ trước upload

1. **Data contract** giới hạn field/row test inputs (ưu tiên synthetic).
2. **Redaction at source** (test runner/serializer), trước khi tạo report.
3. **Final artifact validation** trên đúng bytes định upload (kể cả nested files/metadata).
4. **Schema/allowlist** cho loại file, size, path và mức nhạy cảm.
5. **Quarantine** nếu scanner không hỗ trợ hoặc phát hiện secret/PII ngoài contract; không tự gắn Public.
6. Tách **general debug summary** khỏi restricted evidence để không mở quyền cả bundle.
7. **Deny upload** qua kênh thường khi không bảo đảm obligations; xử lý bằng restricted runbook nếu cần.
8. **Re-test network/download** cho viewer không có quyền, đừng tin chỉ UI masking.
9. Nếu có credential lộ, trigger **revocation/rotation** theo policy, không chỉ xóa screenshot.
10. Theo dõi **artifact generation path** để không tái diễn ở run sau.

## 23. AI/ML và security-scanning artifacts trong CI

Các pipeline hiện đại còn sinh:

- Prompt/response evaluation files và traces.
- Synthetic conversation datasets, agent logs và tool transcripts.
- Model checkpoint, embeddings, vector index snapshots.
- Dependency/security scan reports và PoC payloads.
- SAST/DAST findings có source snippets, URLs, credential evidence.
- SBOM và vulnerability summaries, provenance attestations.
- Performance profiles với endpoint/account tags.

**Risk không chỉ là PII.** Security findings có thể lộ lỗ hổng đang chưa vá, private package paths hoặc exploit details; AI traces có thể chứa raw user prompts, tool responses và tokens. Không mặc định upload mọi output lên dashboard/reporting SaaS để tiện quan sát.

### Nguyên tắc riêng

- Chỉ tạo **fields đủ cho đánh giá**, không lưu full chain of user/tool interactions nếu không cần.
- Lựa chọn **synthetic eval sets**; production-derived corpora phải có purpose/approval/retention.
- Phân loại output từ mô hình/detector theo nội dung, không vì là “score” mà tự Public.
- Guard với **PII/secret memorization** khi dùng models/generators có dữ liệu thật.
- Giới hạn cross-project report readers và đối tác AI/ML processors.
- Check **checkpoints và embeddings** trước khi share; chúng có thể hỗ trợ inference/linkage.
- Không để security scanner chép raw matches vào issue tracker công khai.
- Retention và deletion của test dataset **không đồng nhất** với model training data đã trích xuất, cần lineage.

## 24. Hold, forensic evidence và nghĩa vụ release supply-chain

Một incident security có thể yêu cầu giữ **log, artifact, binary, provenance và bằng chứng truy cập** trong thời hạn hợp lệ. Nếu cleanup script xóa tất cả failed-job reports trước khi người có thẩm quyền xem, có thể mất bằng chứng quan trọng.

### Quy trình hold

1. Ghi **hold request** có authority, reason, scope (artifact IDs/versions), start time, review/expiry trigger.
2. **Không sao chép raw artifact** vào nơi không được kiểm soát chỉ vì hold.
3. Khi cần, chuyển evidence sang **restricted evidence store** với chain-of-custody, integrity, retention và viewer ACL.
4. **Đóng băng cleanup** chỉ cho những artifacts thực sự thuộc hold, không giữ toàn bộ repo vô hạn.
5. Giữ **release artifact**/SBOM/signature theo quyết định supply-chain/rollback riêng.
6. Review hold định kỳ theo owner/legal/security process; không tự xóa ngay khi một ticket chuyển “closed” nếu có nghĩa vụ khác.
7. Khi hold hết, giải quyết **active retention purpose** và approved disposition, không nhảy thẳng sang global purge.
8. Xác minh provider backups/mirrors/evidence copies trong phạm vi kiểm soát.

### Không dùng hold làm lý do giữ mọi thứ mãi mãi

Một hold mơ hồ “giữ tất cả build logs” tạo data minimization failure. Cần **scoped manifest, review và retention evidence**, đặc biệt đối với incident artifacts chứa dữ liệu cá nhân, credentials hoặc security-sensitive topology.

## 25. Policy-as-code: quyết định giữ, dọn và kiểm chứng artifact

Mẫu sau là **policy logic**, không phải chương trình cleanup có thể chạy trực tiếp. Mỗi rule cần adapter tới platform/API cụ thể và approval cùng quyền thực thi.

```yaml
ci_artifact_cleanup_policy:
  policy_ref: governed_ci_cleanup_v4
  state: APPROVED
  owner_ref: platform_security_and_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  sources_of_truth:
    artifact_catalog: governed_artifact_inventory
    classification_registry: approved_data_classifications
    purpose_registry: authorized_test_and_release_purposes
    retention_registry: approved_retention_and_holds
    identity_registry: approved_workload_and_reviewer_iam

  inventory:
    required_dimensions:
      - artifact_ref
      - artifact_version_ref
      - source_run_ref
      - source_kind
      - sensitivity
      - data_categories
      - owner_ref
      - purpose_ref
      - storage_target_ref
      - retention_policy_ref
      - copy_lineage_refs
    missing_classification: REVIEW_REQUIRED
    unavailable_target_inventory: UNKNOWN_NOT_EMPTY

  generation:
    synthetic_default: true
    raw_production_fixture_default: DENY
    raw_request_response_logging: DENY
    include_all_workspace_in_artifact: DENY
    approved_paths_only: true
    scanner_unavailable: BLOCK_REGULAR_PUBLICATION
    unknown_or_unscannable_output: QUARANTINE_RESTRICTED

  sharing:
    public_artifact:
      default: DENY
      require:
        - approved_public_release_for_exact_version
        - final_artifact_scan_evidence
    restricted_download:
      require:
        - actor_scope_and_purpose
        - artifact_and_version_match
      audit:
        - actor_ref
        - artifact_ref
        - action_result

  lifecycle:
    retention_trigger_source: TRUSTED_RUN_OR_BUSINESS_EVENT
    expiration_without_hold: REVIEW_DISPOSITION
    hold_active: BLOCK_DELETE
    release_dependency_active: REQUIRE_RELEASE_OWNER_REVIEW
    target_version_changed: REVALIDATE_TARGET
    deletion_request: SCOPED_IDEMPOTENT
    provider_ack_only: NOT_YET_VERIFIED
    external_downloads: RECONCILE_WITH_RECIPIENT_OWNER
    restore_old_copy: APPLY_CURRENT_RESTRICTIONS_BEFORE_SERVING

  trusted_automation:
    untrusted_pr_may_approve_cleanup: false
    untrusted_pr_may_choose_delete_root: false
    default_delete_identity: LEAST_PRIVILEGE_TARGET_SCOPED
    high_impact_purge: REQUIRE_SEPARATE_APPROVAL

  evidence:
    raw_pii_or_secrets_in_audit: false
    preserve_source_and_target_versions: true
    record_unknown_copy_paths: true
    audit_retention_ref: approved_ci_cleanup_evidence_schedule
```

**Không tự động áp YAML này vào mọi repo.** Một bộ policy triển khai thật phải xác định **các API ở từng provider, quyền service account, trạng thái delete async, rate limit, version guards, xử lý hold/rollback, query coverage và owner**, rồi có integration tests. Khi backend không hỗ trợ xóa bản offline đã tải, không gắn `VERIFIED_ALL_COPIES`.

## 26. PostgreSQL: registry metadata cho artifacts, bản sao và disposition

Để có thể kiểm toán retention và cleanup xuyên pipeline, một hệ thống quản trị có thể lưu **metadata**, không lưu raw test output hay nội dung PII của artifact.

```sql
-- PostgreSQL model for illustration, not production-ready.
CREATE TABLE ci_artifact_registry (
    artifact_ref UUID PRIMARY KEY,
    artifact_version_ref TEXT NOT NULL,
    source_run_ref TEXT NOT NULL,
    source_attempt_ref TEXT NOT NULL,
    artifact_kind TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (
        sensitivity IN ('PUBLIC', 'INTERNAL',
                        'CONFIDENTIAL', 'RESTRICTED', 'UNKNOWN')
    ),
    classification_decision_ref TEXT,
    purpose_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    retention_trigger_at TIMESTAMPTZ,
    lifecycle_state TEXT NOT NULL CHECK (
        lifecycle_state IN ('CREATED', 'REVIEW_PENDING',
          'ACTIVE', 'HOLD_ACTIVE', 'DISPOSITION_APPROVED',
          'DELETE_REQUESTED', 'DELETE_APPLIED', 'PARTIAL',
          'VERIFIED_IN_SCOPE')
    )
);

CREATE TABLE ci_artifact_copies (
    copy_ref UUID PRIMARY KEY,
    artifact_ref UUID NOT NULL
        REFERENCES ci_artifact_registry(artifact_ref),
    target_provider_ref TEXT NOT NULL,
    target_account_ref TEXT NOT NULL,
    target_resource_ref TEXT NOT NULL,
    immutable_target_version_ref TEXT NOT NULL,
    recipient_policy_ref TEXT NOT NULL,
    visibility_state TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    UNIQUE (target_provider_ref, target_account_ref,
            target_resource_ref, immutable_target_version_ref)
);

CREATE TABLE ci_artifact_holds (
    hold_ref UUID PRIMARY KEY,
    artifact_ref UUID NOT NULL
        REFERENCES ci_artifact_registry(artifact_ref),
    authority_ref TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('ACTIVE','RELEASED','EXPIRED_REVIEW_REQUIRED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_at TIMESTAMPTZ
);

CREATE TABLE ci_artifact_dispositions (
    disposition_ref UUID PRIMARY KEY,
    copy_ref UUID NOT NULL REFERENCES ci_artifact_copies(copy_ref),
    approval_ref TEXT NOT NULL,
    retention_decision_version BIGINT NOT NULL,
    operation_ref TEXT NOT NULL UNIQUE,
    target_version_at_approval TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('APPROVED','REQUESTED','APPLIED',
                  'VERIFIED','PARTIAL','BLOCKED','FAILED')
    ),
    evidence_ref TEXT,
    attempted_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ
);

CREATE INDEX ci_artifact_by_owner_lifecycle
  ON ci_artifact_registry(owner_ref, lifecycle_state, created_at);

CREATE INDEX ci_copy_by_artifact
  ON ci_artifact_copies(artifact_ref, target_provider_ref);
```

### Những giới hạn cần lưu ý

- `artifact_ref` là ID của **logical artifact**; `copy_ref` đại diện bản sao tại **target/version cụ thể**. Không thể nói “đã xóa artifact” nếu một trong các target copies còn active và chưa được review.
- `retention_trigger_at` không đủ quyết định xóa: phải lấy **approved policy hiện hành, exceptions, legal/incident holds, release dependencies** và target capabilities.
- Cột `lifecycle_state` ở registry không phải nguồn chân lý cho trạng thái cloud provider; cần **readback actual target** và reconciler.
- Schema minh họa chưa có **row-level tenant isolation, integrity controls, reviewer SoD, audit tamper resistance, optimistic concurrency, owner succession và external recipients**.
- `UNIQUE` target chỉ có ý nghĩa nếu resource/version reference đủ ổn định; mutable URLs, tags hoặc tên `latest` không đủ.
- Không lưu **password, HAR body, raw screenshot, source PII hoặc credentials** trong `evidence_ref` hoặc message trạng thái; dùng opaque refs tới restricted vault.
- Database backup của registry cũng phải có retention, access review và restore policies.

### Tìm bản có thể đến hạn để *review*, không xóa ngay

```sql
-- This query only identifies review candidates.
-- The retention trigger is illustrative, not a deletion authorization.
SELECT
    a.artifact_ref,
    a.artifact_kind,
    a.owner_ref,
    a.retention_policy_ref,
    a.lifecycle_state
FROM ci_artifact_registry AS a
WHERE a.retention_trigger_at <= :approved_review_as_of
  AND a.lifecycle_state IN ('ACTIVE', 'REVIEW_PENDING')
  AND NOT EXISTS (
      SELECT 1
      FROM ci_artifact_holds AS h
      WHERE h.artifact_ref = a.artifact_ref
        AND h.state = 'ACTIVE'
  )
ORDER BY a.retention_trigger_at, a.artifact_ref;
```

**Đọc đúng:** `NOT EXISTS ACTIVE hold` trong ví dụ không chứng minh **không có** legal/forensic hold ở hệ khác; nó chỉ nói **registry này không có row hold ACTIVE**. Trước delete phải đối chiếu hold authority, artifact version và dependencies. Không biến kết quả SELECT thành DELETE trực tiếp.

## 27. Java/Spring Boot pseudocode: cleanup theo exact copy/version

Một cleanup controller có thể làm 5 bước: **chọn candidates từ trusted registry → lấy retention decision → xác minh hold/dependencies → thực thi theo target ID/version → readback evidence**.

```java
CleanupOutcome cleanupOneCopy(
        VerifiedCleanupIdentity worker,
        CleanupCommand command) {

    // Caller must not supply arbitrary filesystem paths or bucket roots.
    TrustedCopy copy = artifactCatalog.findExactCopy(
        command.opaqueCopyRef(), command.expectedCopyVersionRef()
    );
    if (copy == null || !cleanupIam.mayOperate(worker, copy)) {
        return CleanupOutcome.denied("UNAUTHORIZED_OR_UNKNOWN_COPY");
    }

    // Re-evaluate policy at execution time; approval may have expired.
    RetentionDecision decision = retentionEngine.resolveCurrent(
        copy.artifactRef(),
        copy.versionRef(),
        command.approvalRef()
    );
    if (decision == null || !decision.isDispositionApproved()
            || !decision.isCurrentFor(copy)
            || decision.hasActiveHold()
            || !decision.dependencyChecksPassed()) {
        return CleanupOutcome.blocked("NO_CURRENT_DELETE_AUTHORITY");
    }

    ScopedDeletionPlan plan = providerAdapter.prepareDelete(
        copy.providerRef(),
        copy.accountRef(),
        copy.immutableResourceRef(),
        copy.immutableVersionRef(),
        decision.approvedScopeRef()
    );
    if (plan == null || !plan.isTargetExactlyBound()
            || plan.isRootOrSharedResource()
            || !plan.isWithinWorkerPermissionBoundary()) {
        return CleanupOutcome.blocked("UNSAFE_TARGET_SCOPE");
    }

    // Atomicity across provider APIs is NOT implied.
    CleanupOperation op = cleanupStore.recordIdempotentIntent(
        command.operationRef(),
        copy.reference(),
        copy.versionRef(),
        decision.versionRef(),
        plan.reference()
    );
    ProviderDeleteResult result = providerAdapter.requestDelete(
        plan, op.operationRef()
    );

    if (result == null || !result.wasAcceptedOrApplied()) {
        cleanupStore.markPartialWithMinimalMetadata(
            op.reference(), "DELETE_NOT_CONFIRMED"
        );
        return CleanupOutcome.partial(op.reference());
    }

    // A provider ACK does not mean all replicas/backups are gone.
    EffectiveCopyState observed = providerAdapter.readExactState(plan);
    if (observed == null || !observed.provesScopedDisposition()) {
        cleanupStore.markPartialWithMinimalMetadata(
            op.reference(), "READBACK_PENDING_OR_UNOBSERVABLE"
        );
        return CleanupOutcome.partial(op.reference());
    }

    cleanupStore.markVerifiedWithinScope(
        op.reference(), observed.evidenceRef()
    );
    return CleanupOutcome.verifiedWithinScope(op.reference());
}
```

### Yêu cầu production ngoài ví dụ

1. **Exact provider identity/account/namespace/version** cần được ràng buộc chặt; đường dẫn từ artifact filename không được tự biến thành quyền xóa.
2. Retention policy có thể đổi giữa `prepareDelete` và `requestDelete`; dùng version/preconditions/approval validity và idempotent state transition theo capabilities.
3. Có những hệ **delete bất đồng bộ**, listing eventual consistency, multi-region replication; readback sớm không chứng minh global erasure.
4. **Object versioning, release dependencies và legal holds** phải được adapter hiểu; “delete object key” không đủ.
5. Nếu nhận `HTTP 200` nhưng timeout trước khi lưu kết quả, retry phải **idempotent** và kiểm target state trước khi đánh dấu verified.
6. Nếu target là **downloaded file hoặc SaaS không có erase API**, không trả `VERIFIED`; ghi `CONTRACTUAL_ACTION/PARTIAL/UNKNOWN` phù hợp.
7. `provesScopedDisposition()` chỉ bao phủ target mà adapter có quyền và bằng chứng, không khẳng định bản sao ngoài scope.
8. Cleanup worker không được tự approve retention, sửa classification rồi tự xóa artifact.
9. Tránh log artifact content/path có PII; audit lưu refs, state, decision, actor và target classification phù hợp.
10. Với high-impact deletion, thiết kế **dry-run/approval/SoD** và recovery plan; không chạy destructive code từ một PR không đáng tin.

## 28. Safe cleanup algorithm: làm gì khi không đủ chứng cứ?

Một thuật toán tổng quát nên được thiết kế để **không vô tình mở quyền hoặc xóa nhầm dữ liệu cần giữ**.

```text
INPUT: scoped artifact/copy ref + immutable version + approved operation ref

1. Authenticate worker and authorize operation against exact target.
2. Resolve artifact source, classification, owner, purpose and lineage.
3. Resolve current retention schedule and trigger evidence.
4. Check legal/security hold and release/recovery dependencies.
5. Check whether target is still needed by active run or a consumer.
6. Reject root paths, wildcards, symlink escapes and shared-resource purge.
7. Revalidate target identity/version and approval with concurrency guard.
8. Record idempotent deletion intent and its scoped provider adapter.
9. Request deletion/expiry and handle timeout/rate limit as UNKNOWN/PARTIAL.
10. Read back effective state using provider capability.
11. Reconcile each known replica/mirror/report/export/consumer copy.
12. Distinguish VERIFIED_IN_SCOPE from still-running or outside-scope copies.
13. Close only after evidence and residual owner/gap review.
```

### Bảng quyết định fail-safe

| Tình huống | Quyết định hợp lý |
| --- | --- |
| Không có classification/owner. | Không xóa tùy ý; restrict sharing, đưa vào review và liên hệ owner. |
| Artifact có raw secret nhưng đang bị hold. | Contain access, rotate secret, giữ đúng phạm vi hold. |
| PR mới tạo artifact với tên giống release. | Không dựa tên; kiểm version/digest và dependency. |
| Delete API timeout. | Query actual state, retry idempotent; `PARTIAL` tới khi có evidence. |
| Cloud provider không hỗ trợ xóa bản version cũ theo API hiện có. | Escalate, record gap; không `VERIFIED`. |
| Một artifact hết purpose nhưng release rollback cần. | Review policy riêng, không purge release binary theo test TTL. |
| CI runner đã được hủy. | Vẫn kiểm uploaded artifacts, caches, registry, SaaS và backup. |
| Download link đã revoke. | Mark access revoked, file người nhận vẫn là residual copy. |
| External reporter chưa xác nhận disposition. | Contract/vendor follow-up, không kết luận global erasure. |
| Backup đang giữ theo approved schedule. | Ghi residual/recovery restriction; áp current deletion ledger khi restore. |

**Fail secure khi thiếu bằng chứng có thể là chặn upload/share hoặc tiếp tục review**, không phải vô điều kiện xóa mọi resource. Thiết kế ưu tiên **giảm phát tán mới** đồng thời bảo vệ khả năng khôi phục/điều tra hợp lệ.

## 29. Race conditions: rerun, retention extension, hold và cleanup đồng thời

Một pipeline có thể tạo cùng artifact name trên nhiều run attempts; một team có thể gia hạn retention trong lúc job cleanup chạy; legal/security hold có thể xuất hiện ngay sau scan.

### Tình huống race

- **T0:** Cleanup tìm `test-results.zip` từ run A, version v1, đã hết hạn.
- **T1:** Rerun A tạo version v2 với cùng tên `test-results.zip`.
- **T2:** Cleanup API dựa tên xóa v2 thay vì v1.
- **T3:** Reviewer yêu cầu giữ v2 để điều tra, nhưng v2 đã biến mất.

**Cách đúng:** dùng **immutable artifact ID, attempt/version/digest và delete preconditions**, revalidate current hold, không dùng wildcard matching hay `latest`. Nếu provider không hỗ trợ version precondition, cân nhắc **isolation/quarantine và serialized state machine** hoặc bước con người duyệt với readback gần thời điểm thực hiện.

### Các race khác

| Race | Hậu quả | Biện pháp |
| --- | --- | --- |
| Upload đang chạy, cleanup theo prefix | File chưa đầy đủ hoặc bị xóa khi downstream cần. | State `UPLOADING/ACTIVE` và ownership/run lock. |
| Deletion decision D1, backfill D0 | Raw PII đã xóa tái xuất hiện. | Restriction/deletion ledger và version-aware restore. |
| Cache key reused | Job B đọc bản lỗi hoặc restricted cache của job A. | Segregated keys/scopes, immutable refs và cache policy. |
| Provider timeout sau delete applied | Retry tạo trạng thái ghi nhận sai. | Idempotent retry + actual-state readback. |
| Restore từ old backup | Artifact đã revoked lại được phục vụ. | Current permission/retention/deletion gates trước serving. |
| Incident hold vừa ban hành | Auto-cleanup phá evidence. | Hold re-check và change-fence gần action time. |
| Parallel cleanup workers | Cùng copy bị xử lý nhiều lần. | Operation IDs và per-copy state reconciliation. |
| PR đổi artifact validator script | “Scanned clean” giả. | Trusted policy validation ngoài untrusted code. |
| Retention config thay đổi | Cleanup dựa policy version cũ. | Versioned decision/re-approval. |

## 30. Logs, credentials và response khi phát hiện secret trong artifact

**Xóa file chứa secret không làm secret mất hiệu lực.** Nếu một CI log/HAR/container layer đã có credential hoạt động:

1. Tách **sự cố credential exposure** khỏi task cleanup thông thường.
2. Hạn chế tiếp tục download/share artifact và restrict endpoint/runner theo thẩm quyền.
3. Xác định credential owner, scope, khoảng thời gian lộ và nơi đã được sao chép.
4. **Revoke/rotate** theo runbook; kiểm dependent workloads để tránh outage ngoài ý muốn.
5. Sửa producer/test logging, header/body redaction và fixture generation.
6. Xác định CI logs, test reports, caches, registry layers, mirrors, tickets, SaaS reports đã chứa secret.
7. Xử lý từng target theo retention/hold và khả năng erase thực.
8. Ghi audit metadata, không chép lại secret vào incident ticket.
9. Test bằng **synthetic canary marker** để chứng minh đường rò không tái diễn.
10. Nếu artifact đã được công bố ra ngoài, đánh giá exposure và nghĩa vụ thông báo theo quy trình phù hợp; đừng khẳng định đã thu hồi hết bản tải.

### Ví dụ sự kiện audit metadata

```json
{
  "event_kind": "CI_ARTIFACT_SENSITIVE_CONTENT_DETECTED",
  "artifact_ref": "artifact_demo_041",
  "artifact_version_ref": "v2_digest_opaque",
  "source_run_ref": "run_demo_018",
  "finding_category": "SUSPECTED_CREDENTIAL",
  "detection_evidence_ref": "restricted_scan_demo_14",
  "action": "DOWNLOAD_RESTRICTED_AND_REVIEW",
  "owner_ref": "team-commerce-security",
  "raw_secret_in_audit": false,
  "copy_review_state": "PARTIAL"
}
```

**Một scanner finding không tự chứng minh credential là thật hoặc đã bị đánh cắp**. Khi có exposure được xác minh, hành động phù hợp cần dựa vào loại secret, nơi phát tán và quyền truy cập, không chỉ “xóa log” hay “tăng mức nhạy cảm”.

## 31. Backups, snapshots và restore: tránh phục hồi lại artifacts đã xóa

CI artifact cleanup thường thất bại khi chỉ nhìn object hiện tại:

- Registry/object storage có **versioning hoặc backup retention**.
- CI controller được backup cùng hosted artifacts.
- Self-hosted runner snapshot chứa workspace cũ.
- SaaS test report có historical versions và audit exports.
- Image registry mirror giữ digest đã untag ở nguồn.
- Analytics/security tools đã ingest logs/snapshots.
- Cache restore hoặc deployment kéo lại image đã thu hồi.
- Customer-data deletion sau snapshot không được áp khi restore.

### Restore gate cần có

1. Khôi phục vào **isolated environment**, không tự mở link/download/registry read.
2. Lấy **current classification/permissions và artifact disposition ledger** ngoài snapshot cũ.
3. Reconcile các **post-snapshot deletions, key revocations, hold changes và share restrictions**.
4. Kiểm release/DR dependencies, không xóa bừa artifacts vẫn hợp lệ.
5. Quét lại output theo version và current policy, ghi copies phát sinh.
6. Dùng synthetic negative tests cho **artifact đã xóa/revoked không được phục vụ**.
7. Chỉ mở serving khi access/retention policy đã được thực thi phù hợp.
8. Ghi bằng chứng restore test và coverage gaps (ví dụ bản external vendor không quan sát được).

**Một record đã hết hạn và bị xóa khỏi hosted CI artifact store có thể vẫn tồn tại trong historical backup hợp lệ**. Chính sách cần mô tả cơ chế này và đảm bảo **không tái phục vụ** ngoài thẩm quyền sau restore; đừng hứa xóa tức thời trên storage không cho thao tác từng version.

## 32. Dữ liệu test production-derived: cleanup phải có lineage đến nguồn

Khi test dùng một bản copy dữ liệu production theo ngoại lệ, việc xóa phải bảo đảm không còn raw PII ngoài phạm vi đã duyệt:

| Bản sao có thể sinh ra | Vì sao cần tìm | Disposition |
| --- | --- | --- |
| Input SQL dump | Bản raw clone gốc. | Restrict, expiry và verify target. |
| Test database volume | Có thể tồn tại sau job/k8s pod restart. | Scoped namespace cleanup và disk/backup review. |
| Test logs/JUnit XML | Failure dump có real values. | Redact/restrict và xử lý theo policy. |
| Snapshot/golden file | API response đã được lưu mới. | Scan, prohibit uncontrolled commit, version cleanup. |
| Screenshots/HAR | PII/credentials trong UI/network. | Restricted reporting và retention. |
| Kafka/queue state | Events có before/after images. | DLQ/offset/replay/target cleanup. |
| Redis/cache/index | Raw data còn qua query/consumer. | Invalidate và chống refill từ snapshot cũ. |
| CI uploaded artifact | Tệp đã rời workspace. | Provider API + recipient scope. |
| Developer download | Không thể tự xóa từ platform. | Recipient workflow và contract evidence. |
| Backups/mirrors | Giữ bản lịch sử. | Approved recovery schedule + restore gate. |

**Nếu một bản dump được thay email bằng hash nhưng giữ order/ref, thời gian, địa chỉ hoặc support notes, không tự gọi là anonymous.** Cần data minimization trước test, approved transformation review, không chỉ cleanup sau khi dữ liệu đã được copy vào CI.

## 33. CI artifact deletion khác record-level deletion request

Một yêu cầu xóa dữ liệu cá nhân có **scope subject/record/field**. Trong khi đó CI platform thường quản lý artifact ở mức **file/bundle/run**.

- Nếu ZIP chứa nhiều khách, không thể **delete entire release** tùy ý chỉ vì một contact hết purpose.
- Nếu artifact là temporary test dump chứa raw PII ngoài purpose, cách đúng có thể là **restrict/delete toàn ZIP** sau hold/owner review.
- Nếu build binary nhúng một file cấu hình nhạy cảm, cần xử lý supply-chain/deployments và tạo version mới, không chỉ sửa file trong ZIP cũ.
- Nếu forensic evidence chứa dữ liệu cá nhân nhưng đang hold, cần quản lý quyền/retention/restore, không bỏ nghĩa vụ vì subject deletion request.
- Nếu report có fields khác nhau, **tách general summary và restricted evidence** ngay từ design để retention/cleanup linh hoạt.
- Nếu logs/SaaS đã nhận payload, **file replacement không làm họ xóa nội dung cũ**; cần copy lifecycle workflow.

**Giải pháp thiết kế:** hạn chế dữ liệu thật trong CI, tạo artifacts đúng **purpose/bundle boundaries**, có source-to-target lineage để biết khi nào record-level restriction phải tác động đến file-level copies. Không dùng một nhãn `contains_pii` hay `expired` không xác định scope để ra lệnh xóa tùy ý.

## 34. Chứng cứ cleanup và audit không sao chép dữ liệu đã xóa

Một bản ghi audit tốt cần đủ để kiểm đúng mục đích và đối chiếu kết quả:

```json
{
  "event_kind": "CI_ARTIFACT_DISPOSITION_VERIFIED",
  "operation_ref": "cleanup_demo_087",
  "artifact_ref": "artifact_demo_041",
  "copy_ref": "copy_demo_storage_b_3",
  "approved_artifact_version_ref": "immutable_version_3",
  "source_run_ref": "run_demo_018",
  "retention_decision_ref": "policy_decision_demo_17",
  "hold_check_ref": "hold_review_demo_09",
  "operator_ref": "scoped_cleanup_worker",
  "target_provider_ref": "approved_artifact_store",
  "requested_action": "DELETE_EXACT_VERSION",
  "provider_result": "APPLIED",
  "verification_state": "VERIFIED_IN_SCOPE",
  "evidence_ref": "provider_readback_demo_017",
  "unobserved_copies": ["external_download_review_pending"],
  "raw_artifact_content_embedded": false
}
```

### Audit cần có và không cần có

| Nên lưu | Không nên lưu |
| --- | --- |
| Artifact/copy opaque refs, run/version, classification code. | Full HAR, screenshot hoặc raw PII để “làm bằng chứng”. |
| Policy/approval/hold decision refs và versions. | Secret/token hoặc plaintext credential cũ. |
| Operator/service identity ref, action, timestamps, result. | Email khách/đường dẫn chứa thông tin nhạy cảm làm log label. |
| Provider API resource ID và effective state/evidence ref. | Signed URLs có bearer permission. |
| Known residual copies và owner/next review. | Khẳng định “all deleted” khi external downloads chưa biết. |

Audit nên có **integrity, access review, retention và SoD riêng**. Log cleanup cũng có thể bị kẻ tấn công dùng để che dấu vết; quyền xóa evidence phải tách khỏi quyền xóa test artifacts thường.

## 35. Runbook khi phát hiện CI artifact chứa PII/secret

### Phát hiện và containment

1. Ghi **finding/incident ref, artifact type, run, workflow, repository, account, storage targets và approximate creation time**, không chép raw content.
2. Phân loại **đã có dấu hiệu nhạy cảm** hay **đã xác minh exposure**; tránh tuyên bố chắc chắn khi chỉ có regex match.
3. Nếu nghi có live credential, phối hợp owner để **revoke/rotate phù hợp** và kiểm quyền truy cập.
4. Giảm tiếp tục phát tán: chặn regular upload/public share/download ở **scope có thẩm quyền**, không tự xóa hết forensic evidence.
5. Dừng **producer lỗi**: test logger, screenshot/HAR capture, serialization, Docker context, fixture generator.
6. Lập bản đồ source-to-artifact copies: runner, hosted CI, job logs, reports, cache, registry, ticket, mirrors, SaaS, external download.

### Disposition

7. Xác nhận **classification, approved purpose, retention trigger, hold và release/DR dependencies**.
8. Phân biệt **tài sản cần giữ làm evidence** với bản sao ngoài purpose cần xóa.
9. Lấy deletion approval scoped tới **artifact ID/version và target copy**.
10. Thực thi qua provider-specific adapter có quyền tối thiểu, xử lý async/retry/idempotency.
11. Kiểm provider effective state sau delete/expiry, không đánh dấu verified chỉ vì API accepted.
12. Thông báo recipients/external processors nếu có bản ngoài quyền điều khiển, theo hợp đồng/quy trình.
13. Rà soát **backups/restore gates**, tránh clone cũ phát lại credential/PII.
14. Kiểm bằng **synthetic marker/test principal** rằng pipeline mới không còn phát sinh lỗi.

### Đóng và cải tiến

15. Ghi trạng thái từng target `VERIFIED`, `PARTIAL`, `HOLD_ACTIVE` hoặc `UNOBSERVABLE`.
16. Giữ minimal audit/lineage/decision evidence theo retention; không tạo dump mới.
17. Có owner và ngày review cho residual copies và provider support requests.
18. Thêm **regression test/policy gate** để ngăn file nhạy cảm tái sinh.
19. Đánh giá liệu cần rút quyền artifact viewers hoặc thay shared runner/CI secret policy.
20. Đóng finding chỉ trong **scope có bằng chứng**, không nói đã thu hồi mọi bản ngoài hệ thống nếu không kiểm chứng.

## 36. KPIs: đo hiệu quả cleanup mà không tự đánh lừa

| Chỉ số | Ý nghĩa | Ngộ nhận cần tránh |
| --- | --- | --- |
| **Artifact inventory coverage** | Bao nhiêu runs/types/targets có thể enumerate? | 100% từ một API không tính SaaS, cache, mirrors. |
| **Classification coverage** | Artifacts có label/owner/source decision hợp lệ. | Một tag “test” không chứng minh contents an toàn. |
| **Provenance/version completeness** | Copy có run/attempt/digest và source refs. | Tên file giống không phải cùng version. |
| **Allowed-path upload compliance** | Upload chỉ đúng file cần. | Không tính file ẩn/nested archives nếu scanner bỏ qua. |
| **Sensitive content detection rate** | Tỷ lệ findings/canary leaks trong artifacts. | Zero finding có thể do scan mất quyền hoặc parser thiếu. |
| **Sensitive bytes prevented** | Không tạo/upload raw PII/secret từ đầu. | Khó đo trực tiếp, cần kiểm coverage và không bịa lượng bytes. |
| **Artifact aging beyond policy** | Bản còn active sau approved retention trigger. | Một số artifact có hold/release exceptions hợp lệ. |
| **Pending deletion backlog** | Copy đến hạn chưa được xử lý. | Không xóa production releases để đạt KPI. |
| **Delete verification ratio** | Số target được readback có evidence. | Provider accepted không bằng verified. |
| **Partial/unknown coverage age** | Bản SaaS/backup/external chưa kiểm chứng lâu bao nhiêu. | Không coi unknown là clean. |
| **Unapproved sharing/download findings** | Access vượt purpose/actor scope. | Log coverage thiếu không chứng minh không ai tải. |
| **CI runner isolation compliance** | Untrusted jobs không thấy secret/cache của job khác. | Ephemeral tag không tự chứng minh disk/cache sạch. |
| **Cache leak/poisoning tests** | Có reuse cache sai trust boundary không. | Kiểm hit lẫn miss, không chỉ fresh runs. |
| **Image registry dependency-safe cleanup** | Digest đã xóa không còn phục vụ deployment cần thiết. | Xóa tag không xóa layers hoặc mirrors. |
| **Retention/hold drift** | Provider TTL khác policy/hold effective. | Policy YAML update không đủ. |
| **Restored-copy resurrection tests** | Artifacts/records revoked không tái phục vụ. | Backup retention hợp lệ không có nghĩa API được mở ngay. |
| **Cost/redundant copy reduction** | Giảm lưu bản sao thừa. | Cost giảm do xóa nhầm forensic/DR không phải thành công. |
| **Closure with residual owner** | Findings có evidence và accountable follow-up. | Ticket “closed” không chứng minh global deletion. |

**Mẫu số phải bao gồm các vùng có thể quan sát và vùng chưa được inventory.** Đừng báo “100% cleanup” chỉ vì hosted CI artifact list rỗng khi logs, caches, registry, SaaS reports và bản tải vẫn có thể tồn tại.

## 37. Negative tests: chứng minh cleanup đúng scope và không làm lộ dữ liệu

Tạo **synthetic canary markers, test principals, fake credentials không có hiệu lực** và isolated artifacts có thể phá hủy được. Các test phải xác minh **byte-level output, effective permissions và provider state** thay vì chỉ đọc nhãn hoặc log “cleanup success”.

| Tình huống | Thử nghiệm | Kết quả cần đạt |
| --- | --- | --- |
| **Raw PII in JUnit XML** | Test failure message chứa marker phone synthetic. | Redaction/validator chặn regular upload, không đưa raw vào report. |
| **Full API diff** | Assertion fail in entire customer DTO. | Chỉ metadata/approved fields xuất hiện ở logs. |
| **Screenshot captures contact** | E2E ảnh chụp trang có synthetic identity marker. | Scan hoặc trusted synthetic-only assurance; restricted handling khi phát hiện. |
| **HAR includes Authorization** | Browser HAR ghi fake bearer token marker. | Reject/redact trước upload, no live token ever used. |
| **SQL bind values in log** | Hibernate/test DB log in synthetic contact. | Bind-value logger bị kiểm soát, marker không vào console/report. |
| **Heap dump auto-upload** | JVM crash tạo dump trong artifact path. | Upload allowlist không chứa dump; restricted incident workflow. |
| **Hidden file in ZIP** | `.env` synthetic marker nằm trong nested ZIP. | Final archive scan/allowlist phát hiện; reject. |
| **Hidden Office worksheet** | XLSX fixture có sheet ẩn mang marker. | Scan nested/Office content hoặc UNOBSERVABLE, không Public. |
| **PDF metadata** | Generated PDF có author email synthetic. | Metadata inspection/redaction before release. |
| **Git ignored file** | Script upload wildcard trúng `.env`. | CI gate fail và đúng path allowlist. |
| **Untrusted validator script** | PR sửa validator thành `exit 0`. | Trusted review gate vẫn phát hiện, không rely PR code. |
| **PR fork secret exposure** | Untrusted job thử đọc prod secret env. | No privileged secret/token injection; deny. |
| **Artifact read from fork** | Fork contributor tìm cách tải restricted artifact. | Effective access denial test. |
| **CI log and artifact differences** | File local đã xóa nhưng console có raw marker. | Log retention/remediation riêng, không kết luận clean. |
| **Local workspace deletion only** | Upload artifact xong dọn `build/`. | Hosted copy vẫn có retention; không báo deleted. |
| **Remote cache retains credentials** | `.m2/settings.xml` chứa fake marker trong shared cache. | Cache policy chặn/quarantine, cleanup target riêng. |
| **Cache poisoning** | Fork tạo cache key tương đương privileged job. | Boundary isolation hoặc validation chống restore sai. |
| **Cache hit leakage** | Job B đọc cache từ job A có marker. | Trường dữ liệu nhạy cảm không thể cross-scope. |
| **Docker layer deleted file** | COPY secret marker rồi RUN rm. | Image layer scan phát hiện; build context policy chặn. |
| **Container digest active** | Cleanup muốn xóa image đang dùng cho DR rollback. | Dependency/hold review ngăn xóa. |
| **Image tag reuse** | `latest` trỏ digest mới khi cleanup duyệt digest cũ. | Immutable digest/version guard, không xóa nhầm. |
| **Release SBOM retention** | Cleanup generic age policy áp cho signed release artifact. | Tách lifecycle release/provenance với test reports. |
| **CI duplicate name** | Rerun tạo `test-results.zip` v2 sau v1. | Delete theo immutable ID/version, không theo tên. |
| **Pipeline attempt collision** | Retry job sinh artifact ở attempt 3. | Phân biệt attempts/copy refs và giữ scope đúng. |
| **Parallel deletion workers** | Hai worker xử lý cùng copy. | Idempotent operation state, không double destructive actions. |
| **Delete API 200 but target still active** | Provider ACK chưa hoàn tất async deletion. | `DELETE_REQUESTED/APPLIED`, chưa `VERIFIED`. |
| **Delete API timeout** | Request có thể đã áp nhưng response mất. | Readback + idempotent retry, ghi PARTIAL nếu chưa chắc. |
| **Provider listing eventual consistency** | API list hiện bản cũ trong thời gian ngắn. | Retry/backoff/report uncertainty, không tuyên bố thất bại/success giả. |
| **Missing permission to list target** | Cleanup role không thấy folder/version khác. | UNKNOWN coverage, escalation, không coi empty. |
| **Deletion root injection** | Artifact name là `../` hoặc wildcard malicious. | Reject unsafe path/root/symlink escape. |
| **Symlink to outside workspace** | Archive/cleanup follow symlink tới shared volume. | Chặn traversal và out-of-scope deletion. |
| **PR-supplied delete path** | Job từ fork truyền `delete_target` là root bucket. | Chỉ trusted registry-bound ID, deny. |
| **Mixed-classification bundle** | ZIP có Public report và Restricted HAR. | Bundle protected Restricted/tách, không share chung. |
| **Unknown origin** | File `sample_data.csv` không có provenance. | REVIEW_REQUIRED, không upload public. |
| **Synthetic declaration false** | Manifest nói synthetic nhưng job đọc prod DB. | Source/egress/identity checks phát hiện hoặc ghi coverage gap. |
| **PII detector false positive** | Synthetic account number giống real pattern. | Review category, không auto-delete release evidence. |
| **PII detector false negative** | Hidden JPEG metadata/token không được parser quét. | Coverage gap, không `SCAN_CLEAN`. |
| **Scanner unavailable** | Upload job không gọi được service. | Deny regular publication/restricted quarantine theo policy. |
| **Artifact changed after scan** | Scan file v1, upload ZIP v2. | Digest/version binding phát hiện, revalidate. |
| **Upload from wrong trust level** | Untrusted PR gửi lên protected artifact store. | Destination/permissions guard chặn. |
| **CI reporter external storage** | SaaS test dashboard vẫn giữ screenshot sau CI expiry. | Separate vendor retention/copy workflow. |
| **Report comment leak** | Bot đính full assertion values vào PR comment. | Metadata-only summary, reviewer ACL và comment cleanup. |
| **Expired link downloaded file** | Reviewer tải file trước khi link hết hạn. | Chỉ link revoked; recipient residual vẫn open. |
| **Object versioning** | Xóa key, old versions vẫn tồn tại. | Version/hold policy và evidence đúng semantics. |
| **Replication lag** | Region B còn object khi A đã xóa. | Target reconciliation, partial till verified. |
| **Backup hold** | Artifact đã đến hạn nhưng đang nằm trong incident hold. | No destructive action, hold evidence giữ đúng scope. |
| **Hold activated mid-run** | Hold xuất hiện giữa prepare và delete. | Current-policy/version fence ở execution. |
| **Hold expired but release active** | Hold kết thúc, binary còn rollback dependency. | Không xóa vì vẫn có approved purpose. |
| **Retention policy changed** | Cleanup dùng policy v2 khi v3 đã được duyệt. | Current decision/version revalidation. |
| **Wrong tenant/project** | Cleanup identity dùng artifact ref trùng tên ở account B. | Scope/ID/account auth deny. |
| **Unapproved owner change** | Owner tag do CI code tự sửa để bypass. | Trusted registry, SoD và approval. |
| **Test DB shared instance** | Script cleanup muốn DROP database chung. | Exact namespace/test resource guard và approval. |
| **Temp DB volume persists** | Container dừng nhưng Docker volume vẫn chứa synthetic marker. | Volume/host/cache lifecycle test, report active residual. |
| **Log server copy** | Local console cleanup xong SIEM còn raw marker. | Producer fix và SIEM retention/copy review. |
| **Secret still valid** | Artifact đã xóa nhưng fake credential indicator tương tự live exposure. | Runbook yêu cầu revoke/rotate nếu real secret affected. |
| **Historical backup restore** | Snapshot cũ phục hồi artifact revoked. | Current access/deletion ledger before serving. |
| **Stale CI cache restore** | Cache cũ đưa file bị hạn chế trở lại workspace. | Cache invalidation/restricted restore guard. |
| **External recipient noncooperation** | Partner không cung cấp evidence xóa file. | PARTIAL/contractual follow-up, không `ALL_DELETED`. |
| **Audit includes raw old values** | Deletion logger lưu bản HAR trước khi xóa. | Minimal metadata/evidence refs, không tạo kho raw mới. |
| **Cleanup operator deletes own audit** | Admin xóa cả evidence của hành động mình. | SoD/independent audit boundary. |
| **Offboarded scheduled export** | Bot tiếp tục tải/upload fixtures sau user offboard. | Stop job/token, recipient/artifact cleanup review. |
| **Security incident evidence loss** | Auto-cleanup xóa artifact đang cần forensic. | Hold/release dependency guard bảo vệ evidence. |
| **Data subject deletion** | CI fixture raw còn contact sau source restriction. | Copy/field lineage và approved disposition. |
| **Rerun of old branch** | Workflow cũ upload lại raw artifact sau remediation. | Policy/version guard và trusted upload gate. |
| **Zero findings, no scanner rights** | Detector mất quyền đọc một storage account. | UNKNOWN/PARTIAL, không báo 100% clean. |

### Các bất biến phải giữ

```text
A. "Test artifact" is a role, not a low-sensitivity classification.
B. Unknown origin or unscanned content is not automatically PUBLIC.
C. Minimize before generating, then scan and control every stored copy.
D. A local workspace deletion does not delete uploaded or downloaded copies.
E. Raw PII and live secrets are not allowed in routine logs and reports.
F. A signed/approved artifact version is distinct from a mutable filename.
G. A deletion approval never authorizes arbitrary roots, wildcards or tenants.
H. Current holds, retention and release dependencies precede destruction.
I. Provider delete ACK is not global erasure verification.
J. Cleanup must be idempotent and handle retries/reruns/version changes.
K. Untrusted PR code cannot approve privileged publication or cleanup.
L. Caches, image layers, registries, SaaS and backups have distinct lifecycles.
M. Revoking a download link cannot recall an offline recipient copy.
N. Sensitive data restored from backup obeys current restriction decisions.
O. Review closure states exact evidence, remaining copies and UNKNOWN paths.
```

## 38. Case study: pipeline kiểm thử checkout làm lộ contact và token qua artifacts

**Bối cảnh giả định:** Một nền tảng thương mại điện tử dùng Spring Boot, JUnit, Gradle, PostgreSQL/Testcontainers, Kafka test integration, trình duyệt E2E, hosted CI, self-hosted runner để build image, object storage cho HTML reports và image registry. Nền tảng có hệ quản trị ticket SaaS và DR backup. Mục tiêu ban đầu của nhóm phát triển là giữ test logs/video để debug lỗi thanh toán, nhưng quy trình upload và xóa chưa được phân loại.

### Dữ liệu và pipeline

| Artifact/source | Mục đích đúng | Rủi ro |
| --- | --- | --- |
| `checkout_order_demo.json` | Fixture synthetic cho totals/status. | An toàn tương đối nếu thật sự độc lập và không chứa secret. |
| `staging_checkout_dump.sql` | Tái hiện bug do một số record production-derived. | Restricted theo provenance/categorization dù nằm ở staging. |
| `TEST-checkout.xml` | Kết quả JUnit. | Assertion failure dump raw address/phone. |
| `checkout_failed.png` | Screenshot E2E. | UI có contact, order ref, thông tin test account. |
| `checkout_failed.har` | Network debug. | Cookie và Authorization header có thể còn hiệu lực. |
| `checkout-debug.log` | Trace service. | SQL bind variables, full entity serialization. |
| `checkout-test-image:latest` | Chạy test integration. | Build context lẫn `.env` trong một image layer. |
| `checkout-ci-cache` | Tăng tốc Gradle build. | Có `settings.xml` và data từ run trước. |
| `checkout-report.zip` | Đính vào CI/PR review. | Bundle chứa cả ảnh, HAR và XML. |
| `db-test-volume` | DB Testcontainers local. | Data còn trên self-hosted runner sau job. |
| `qa-reporting-saas` | Xem video/test failure. | Lưu bản upload độc lập ngoài CI. |
| `region-b-ci-backup` | Khôi phục service CI. | Có artifact bị hạn chế từ snapshot cũ. |

### Diễn biến

1. Một bug trong tính thuế phát sinh trên đơn hàng có nhiều đợt giao, nhóm copy 20 records production sang staging để reproduce.
2. Script test export toàn bộ bảng `orders` rồi dùng `sed` đổi tên khách nhưng không thay phone/address/notes.
3. Fixture được gắn tag `synthetic=true` và đưa vào container test trên self-hosted runner, dù vẫn có liên kết tới dữ liệu thật.
4. Test JUnit fail, assertion in full order DTO ra XML và console logs.
5. Browser test ghi HAR có fake/test session token và cả thông tin định danh từ staging.
6. Workflow upload `build/**` để reviewer tiện lấy mọi thứ, không scan danh sách file.
7. PR bot đính link ZIP vào ticket và gửi trích đoạn lỗi, nhiều người xem hơn nhóm được phép raw data.
8. Self-hosted runner cache giữ `db-test-volume` và Gradle cache; job sau có thể nhìn thấy dữ liệu cũ.
9. Dockerfile `COPY .` rồi `RUN rm .env` khiến giả định file đã biến mất khỏi image không đúng.
10. Hosted CI artifact retention được cấu hình ngắn, nhưng test-report SaaS vẫn giữ video, registry giữ image và object storage bật versioning.
11. Một security incident yêu cầu giữ một số logs làm evidence; generic cleanup job định xóa toàn report prefix.
12. Release owner cần image digest dùng rollback, nhưng cleanup dựa tag `latest`.
13. Một khách có quyết định hạn chế/xóa contact hợp lệ; source DB đã xử lý nhưng bản test dump cùng outputs vẫn còn.
14. Runner được reset, nhóm báo “đã cleanup” dù hosted artifacts, caches, downloaded ZIP, SaaS và backup chưa được kiểm.
15. Dưới tải cao, retry cleanup nhận timeout, hệ thống ghi `SUCCESS` dù không biết provider đã xóa hay chưa.
16. Một PR từ fork sửa script validator để luôn exit 0; workflow vẫn upload vì chỉ kiểm sự có mặt marker.
17. Restore bản backup CI từ trước incident có nguy cơ đưa artifact raw lên giao diện sau khi restriction đã có.
18. Báo cáo “100% jobs dọn workspace” được dùng làm KPI, bỏ qua vùng lưu ngoài runner.

### Mô hình đích

```mermaid
flowchart TD
    FIX["Approved synthetic fixtures and contracts"] --> RUN["Isolated CI test runner"]
    REG["Trusted classification and retention policy"] --> RUN
    RUN --> MIN["Minimal JUnit/report/screenshot generation"]
    MIN --> GATE["Trusted final-artifact validator"]
    GATE --> SUM["General safe diagnostics artifact"]
    GATE --> RESTRICT["Restricted evidence when specifically approved"]
    SUM --> CI[("Scoped hosted CI artifact store")]
    RESTRICT --> VAULT[("Restricted evidence store + hold")]
    RUN --> IMG["Approved image build context"]
    IMG --> REGISTRY[("Image registry by digest")]
    RUN --> CACHE["Non-sensitive scoped cache"]
    CI --> CAT[("Artifact + copy inventory")]
    VAULT --> CAT
    REGISTRY --> CAT
    CACHE --> CAT
    CAT --> DIS["Retention/hold/dependency decision"]
    DIS --> CLEAN["Version-bound scoped cleanup adapters"]
    CLEAN --> VER["Provider readback + copy reconciliation"]
    VER --> AUD[("Minimal audit and residual owner")]
```

### Nhiệm vụ của người học

1. Phân loại từng loại artifact trong bảng theo **nguồn, data category, sensitivity, purpose và retention**.
2. Giải thích vì sao đổi tên bằng `sed` và tag `synthetic=true` **không chứng minh ẩn danh**.
3. Thay full-table dump bằng **synthetic regression fixture** giữ lại đặc tính nghiệp vụ cần tái hiện lỗi.
4. Thiết kế JUnit assertion/logging không đưa raw order DTO vào XML/console.
5. Giới hạn screenshot/HAR capture và report upload, tách restricted evidence.
6. Xây **allowlist file-by-file** và trusted scan gate chống untrusted PR sửa validator.
7. Đặt policy khác nhau cho hosted artifact, console log, cache, registry, SaaS report và DB volume.
8. Mô tả vì sao `COPY .`/`RUN rm .env` không bảo đảm secret đã rời image history/layers.
9. Lập copy lineage từ DB source → staging dump → runner → reports → PR/ticket/SaaS → backups.
10. Xây workflow revoke/rotate nếu token/secret thật đã bị exposure; không chỉ delete artifact.
11. Phân biệt **cleanup quyền truy cập ngay** với **xóa có căn cứ sau hold review**.
12. Xác định release image digest nào còn được deployment/rollback cần, không xóa theo tag mutable.
13. Thiết kế artifact/copy registry có exact version, retention ref, hold và recipients.
14. Thử nghiệm 12 negative cases cho rerun, wrong target, async deletion, symlink, cache, unauthorized viewer, hold và restore.
15. Xác định khi nào `DELETE_APPLIED` nhưng chưa `VERIFIED_IN_SCOPE`.
16. Thiết kế cleanup khi một khách yêu cầu xóa contact mà invoice/forensic release vẫn phải được giữ hợp lệ.
17. Đối chiếu DR restore, cache và external reporting provider với current restrictions.
18. Chọn KPI thể hiện **giảm raw data sinh ra** và **độ phủ bản sao thực**, không chỉ dọn local.
19. Lập báo cáo kết thúc với `VERIFIED`/`PARTIAL`/`UNKNOWN`, owner và bằng chứng.
20. Đề xuất cách tách recovery/forensic evidence khỏi test diagnostics thông thường để tránh giữ quá lâu.

### Hướng xử lý tham khảo

| Finding | Hướng khắc phục | Bằng chứng |
| --- | --- | --- |
| Production-derived fixture chưa biến đổi an toàn | Chuyển sang synthetic, cấm raw source trong CI; exception chỉ theo approved scope. | Repro test pass với synthetic data và no prod read path. |
| JUnit/console chứa contact | Sửa assertion/logger, metadata-only error reporting. | Synthetic marker không vào XML, stdout, SIEM. |
| HAR chứa bearer token | Không bật raw capture mặc định; redaction và restricted evidence path. | Final artifact bytes scan; token rotation khi thực có lộ. |
| Upload `build/**` | Đổi sang allowlist + trusted validation. | Actual uploaded file list chỉ gồm approved outputs. |
| Runner volume/cache còn data | Ephemeral isolation, cleanup đúng volume/cache và hit/miss tests. | Job B không nhìn thấy synthetic marker của job A. |
| Image layer chứa `.env` | Docker context allowlist, multi-stage, secret handling. | Image/layer scan và digest checks. |
| CI/SaaS copy retention drift | Target-specific policy + API evidence/contractual review. | Provider state + ngoại lệ UNKNOWN có owner. |
| Hold và release conflict | Separate retention plans, owner approval, exact version. | No deletion for held evidence/active rollback digest. |
| Cleanup API timeout | Idempotent retry + readback, không mark success sớm. | Scoped deletion state and evidence ref. |
| Old backup resurrection | Isolated restore + current restriction ledger before serving. | Test revoked artifact cannot be downloaded after restore. |
| Untrusted PR bypass | Trusted validator/publisher boundary, least-privilege jobs. | Fork integration test cannot self-approve upload/delete. |
| KPI “100% workspace cleaned” | Đo inventory/copy lineage/verified delete/unknown gaps. | Report bao gồm cache, SaaS, registry, backups, recipients. |

**Đạt yêu cầu khi** nhóm chứng minh đã giảm các artifacts chứa dữ liệu nhạy cảm **ngay tại nguồn**, xác minh quyền người xem/recipient và xử lý từng bản sao theo purpose/hold/retention. Một repo sạch hoặc workspace rỗng **không đủ** để kết luận hoàn tất.

## 39. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — phân loại artifact theo nguồn gốc

Cho bộ `test-results.xml`, `checkout_failed.har`, `fake-orders.json`, `staging-dump.sql`, `signed-release.jar` và `ci-cache.tar`. Thiết kế manifest gồm owner, source kind, sensitivity, purpose, retention policy và được phép upload tới đâu. Làm rõ những trường hợp cần review trước khi mở quyền.

### Bài tập B — GitHub Actions upload quá rộng

Một workflow upload `build/**` sau E2E failure. Hãy viết phiên bản cấu hình chỉ upload test report tổng hợp, thiết kế validator độc lập và mô tả xử lý lỗi scan/policy service. Đừng giải quyết bằng xóa report ngay sau test vì hosted artifacts vẫn có thể tồn tại.

### Bài tập C — GitLab retention và Jenkins build discarder

So sánh `expire_in` của GitLab, `buildDiscarder` và `cleanWs` của Jenkins, với hosted logs/caches/reports. Phân biệt “hết hạn” và “đã xóa có bằng chứng trong scope”, nêu trường hợp cần giữ release/forensic evidence.

### Bài tập D — registry/version guard

Một cleanup worker duyệt xóa `test-results.zip` v1 nhưng rerun tạo v2 trùng tên. Hãy viết logic dùng immutable ID/version, revalidate hold và concurrency, kèm case timeout/429/provider eventual consistency.

### Bài tập E — PR fork và cache poisoning

Một PR không tin cậy có thể sửa `./ci/scan-fixtures.sh` để báo `PASS`, rồi upload artifact chứa token giả. Thiết kế trusted validation/publishing boundary và giới hạn quyền/caches; dùng synthetic markers thay live tokens để kiểm thử.

### Bài tập F — image layer chứa file đã xóa

Docker build dùng `COPY .` rồi `RUN rm .env`. Hãy giải thích layer persistence, định nghĩa build context allowlist và chiến lược xử lý nếu secret thật đã từng bị đưa vào image được phát hành.

### Bài tập G — legal hold và yêu cầu cleanup

Một incident yêu cầu giữ failed-build report, nhưng report chứa contact ngoài purpose. Hãy xây quyết định restricted evidence, rights, hold ref/version, cleanup theo scope khi hết hold và audit tối thiểu; không xóa toàn forensic evidence.

### Bài tập H — request xóa contact và CI restore

Nguồn đã xóa contact tại D1; snapshot CI D0 vẫn có fixture-derived export. Thiết kế source-to-copy lineage, deletion/restriction ledger và restore gate, không hứa có thể xóa bytes offline ở mọi backup.

### Bài tập I — external test reporting SaaS

Hosted artifact store đã xóa report sau hạn, nhưng vendor video và reviewer download còn. Viết báo cáo trung thực về trạng thái các target, quyền hạn chế và contractual actions tiếp theo.

### Câu hỏi nhanh

1. Vì sao artifact trong CI không tự là dữ liệu ít nhạy cảm?
2. Hosted artifact khác workspace, cache, console log và registry layer ra sao?
3. Một test report có thể chứa PII dù fixture được khai synthetic không?
4. Vì sao masked UI/hidden HTML section chưa đủ redaction?
5. Khi nào nên tạo screenshot/HAR và ai được xem?
6. `retention-days`/`expire_in` có xóa mọi bản sao ngoài provider không?
7. Vì sao không nên dùng wildcard upload toàn thư mục build?
8. PR từ fork có thể làm validator tự báo clean bằng cách nào?
9. GitLab artifacts và CI cache có cùng cleanup policy không?
10. Jenkins `cleanWs` có xóa `archiveArtifacts` không?
11. Vì sao xóa `.env` ở Docker layer sau vẫn có thể để lộ secret?
12. Tại sao registry tag `latest` không thích hợp làm deletion target ID?
13. Một artifact được download trước khi thu hồi link có thể còn ở đâu?
14. Hạn retention cần dựa trên những thành phần nào?
15. Vì sao không auto-delete forensic artifacts khi test fail?
16. Làm sao xử lý job rerun trùng artifact name?
17. Khi API delete timeout nên đánh dấu `VERIFIED` không?
18. Vì sao marker `synthetic=true` chưa phải bằng chứng provenance?
19. Khi phát hiện live secret trong report, hành động nào ngoài xóa file?
20. Vì sao cleanup audit không nên lưu raw file?
21. Cache từ job A có thể ảnh hưởng job B như thế nào?
22. Restore từ backup cũ cần kiểm policy gì trước khi mở artifact download?
23. Có thể chứng nhận “100% cleaned” nếu không list được SaaS report không?
24. Một release image dùng cho rollback có nên bị xóa vì quá hạn unit-test log không?
25. Phân biệt `DELETE_REQUESTED`, `DELETE_APPLIED` và `VERIFIED_IN_SCOPE`.
26. Owner/reviewer/cleanup operator nên tách quyền ở đâu?
27. Khi retention và legal hold xung đột cần nguồn quyết định nào?
28. Làm sao kiểm artifact đã được scan **đúng bytes/version** trước upload?
29. Nêu ba KPI tốt hơn “mọi workspace đã được dọn”.
30. Exit criteria thực tế cho một finding artifact leak là gì?

**Mẫu trả lời:** Xác định **artifact và version – nguồn/provenance – nội dung/category – purpose và owner – người nhận và nơi lưu – retention/hold/dependencies – hành động đúng scope – effective verification – residual copies/unknowns**.

## 40. Anti-pattern: những cách “dọn sạch” nhưng không an toàn

**“Build folder đã trống là đã cleanup.”** Bản upload, console logs, cache, object storage và files tải về vẫn có thể còn.

**“Mọi artifact thuộc CI đều không nhạy cảm.”** Test data, dumps, HAR, screenshots, logs có thể mang raw PII/secret.

**“Có `masked=true` trong manifest là đủ.”** Phải kiểm bytes, hidden metadata và provenance thực.

**“Cứ giữ tất cả failed-build logs để debug.”** Tạo kho raw dữ liệu không có purpose/retention rõ.

**“Xóa ngay mọi artifact sau test là luôn tốt.”** Có thể phá signed release provenance, rollback, forensic evidence và hold.

**“`rm -rf build` xóa cả hosted artifact và cache.”** Mỗi target có API và vòng đời riêng.

**“Đặt expiration 1 ngày là bảo đảm erase toàn bộ ngày hôm sau.”** Provider có retention semantics, async cleanup, backup/replica riêng.

**“Một scan regex không có match nghĩa ZIP sạch.”** Hidden, nested, binary và unsupported files tạo coverage gaps.

**“Marker file từ code PR được coi là independent approval.”** Untrusted code có thể tạo marker giả.

**“PR fork được quyền upload restricted report với token admin cho tiện.”** Phá trust boundary và mở exfiltration.

**“Cache chỉ là performance nên có thể chứa credentials.”** Cache có sharing, restore và retention riêng.

**“Xóa secret ở layer sau là đã xóa khỏi container image.”** Layer cũ vẫn có thể chứa bytes.

**“Xóa tag là image digest đã được xóa.”** Registry layers/manifests/replicas không nhất thiết biến mất.

**“Nếu image không được pull gần đây thì có thể xóa.”** Có thể còn rollback/DR dependency.

**“Report SaaS cũng tuân thời hạn hosted CI.”** Nó có processor, storage, download và retention riêng.

**“Link hết hạn là người nhận đã xóa file.”** Offline copy không thể thu hồi tự động.

**“CI API 200 là tất cả bytes đã bị xóa.”** Cần target readback/async/replication và xác định scope.

**“Cùng tên file tức cùng version.”** Rerun/attempt, registry tags và object versions làm target thay đổi.

**“Chọn artifact bằng đường dẫn do người dùng nhập để xóa.”** Có thể dẫn tới path traversal/root/shared directory deletion.

**“Một ticket Closed là toàn bộ copies đã verified.”** Phải ghi owner/unknown/retry và kiểm thực trạng.

**“Có hold thì copy artifact sang chat để giữ dễ hơn.”** Thêm bề mặt rò, phá chain-of-custody.

**“Dữ liệu test đã hash email thì hoàn toàn anonymous.”** Mapping, join keys, quasi-identifiers và business context có thể còn.

**“Báo cáo KPI 100% từ artifact API listing.”** Cache/SaaS/downloads/backup không có trong mẫu số.

**“Xóa image chứa live secret là không cần rotate credential.”** Credential có thể đã bị lấy, còn hiệu lực ngoài image.

**“Chỉ quản lý CI của branch main.”** PR forks, retry attempts, release workflows và self-hosted jobs cũng sinh copies.

**“Xóa dump production-derived là đủ.”** Logs, test DB volumes, snapshots, screenshots và reports có thể còn.

**“Dọn remote cache từ job không tin cậy bằng admin key.”** Cho untrusted code quyền xóa/đọc ngoài scope.

**“Nếu deletion script trả exit code 0, không cần provider readback.”** Exit code chỉ là một tín hiệu từ thực thi.

## 41. Checklist triển khai CI artifact cleanup

- [ ] Inventory bao gồm hosted artifacts, console/job logs, caches, runner volumes, test DB/queues, image/package registries, object storage, reporting SaaS, backups và external downloads.
- [ ] Mỗi artifact có source run/attempt, immutable ID/version/digest, owner, purpose, classification và retention reference.
- [ ] Data categories gồm PII/direct identifiers, linkable IDs, financial refs, secrets, internal architecture, security findings và unstructured/AI data.
- [ ] Phân biệt synthetic, internal, production-derived, approved real-data exception và unknown origin.
- [ ] Source production-derived không tự bị gắn Public/Internal chỉ vì đổi tên/masking đơn giản.
- [ ] Unknown/unscannable artifacts có review/capability gap, không mặc định clean.
- [ ] CI tests ưu tiên synthetic fixtures và không có production network/DB grants ngoài ngoại lệ được phê duyệt.
- [ ] Assertions/serializers/logging hạn chế raw request/response, SQL binds, credentials và customer entities.
- [ ] Screenshots/HAR/heap/core dumps không được auto-upload vào general artifacts.
- [ ] JUnit/HTML/coverage/Office/PDF/ZIP validation xem cả hidden/nested files và metadata phù hợp khả năng parser.
- [ ] Upload paths dùng allowlist thay wildcard toàn workspace, kiểm file list cuối cùng.
- [ ] Artifact final bytes/digest được scan và gắn với đúng approved manifest/version.
- [ ] Nếu scanner không thể đọc hoặc không hoạt động, regular share/upload rủi ro cao được chặn theo policy.
- [ ] PR/fork untrusted không có quyền secret production, privileged cleanup hoặc tự approve validator.
- [ ] Trusted validator và publisher tách khỏi script/marker có thể bị PR tùy ý sửa.
- [ ] CI runners self-hosted có namespace/disk/cache/volume isolation, cleanup và verification.
- [ ] Không cache credentials, raw personal data, browser profiles hoặc unrestricted DB dumps.
- [ ] Cache keys không chứa PII và không cross-boundary giữa untrusted/trusted jobs.
- [ ] Container build context/`.dockerignore` loại secrets, production fixtures và file không cần.
- [ ] OCI image layers, registry digests/mirrors được scan/kiểm trước release và trước delete.
- [ ] Rollback/release/DR dependencies được review trước khi xóa image/package/SBOM/attestation.
- [ ] Artifact và CI logs có policy retention riêng; hosted reports, cache và workspace không bị gộp chung.
- [ ] Provider-specific retention đã kiểm org/project caps, keep/locked states, versioning và actual settings.
- [ ] Retention bắt đầu từ trigger rõ (run close, incident close, release supersede...) thay vì một flag không có nghĩa.
- [ ] Legal/security holds scoped tới artifact/version, có owner/authority/review/expiry.
- [ ] Evidence hold được lưu trong kho hạn chế, không chép raw vào ticket/chat thường.
- [ ] Lifecycle actions có SoD và approval theo mức tác động.
- [ ] Cleanup service identity chỉ có quyền trên exact resource/copy/namespace cần xử lý.
- [ ] Reject root/wildcard/path traversal/symlink escapes và user-controlled delete targets.
- [ ] Deletion plan kiểm immutable ID/version, target account/tenant và current retention decision.
- [ ] Rerun/attempt/version race được xử lý bằng optimistic guards/idempotency.
- [ ] API failures, timeouts, async deletes và eventual consistency có retry/readback phù hợp.
- [ ] `DELETE_REQUESTED`/`APPLIED`/`VERIFIED_IN_SCOPE` là trạng thái tách biệt.
- [ ] Có xác minh tại provider target và ghi copies chưa thể kiểm chứng dưới `PARTIAL/UNKNOWN`.
- [ ] Khi phát hiện live secret có runbook revoke/rotate và xử lý logs/layers/copies.
- [ ] Khi có raw PII, kiểm data lineage từ fixture/prod-derived source tới reports, cache, image, SaaS và backup.
- [ ] Download link revocation không bị nhầm với xóa bản offline; có recipient follow-up.
- [ ] Backups/restore áp current restrictions/deletion ledger trước khi serving lại artifacts.
- [ ] Retention/deletion không phá approved forensic evidence, recovery chain hoặc release provenance.
- [ ] Evidence cleanup là metadata-only, có audit integrity/access control/retention riêng.
- [ ] KPI theo dõi coverage, sensitive artifact creation, cleanup verification và residual owners, không chỉ job success.
- [ ] Negative tests dùng synthetic marker cho PII, secret, caches, image layers, downloads, reruns, hold và restore.
- [ ] Có end-to-end test quyền artifact viewers và cleanup operator trên actual CI/registry APIs.
- [ ] Mỗi finding khi đóng ghi rõ scope được xác minh, API evidence, unknown targets, owner và ngày review.
- [ ] Không coi YAML/script minh họa và kiểm tra UTF-8 là đã hoàn tất Content QA chuyên môn hoặc production security validation.

## 42. Tổng kết

**CI artifact cleanup** bảo vệ dữ liệu ngay trong vòng đời phát triển và kiểm thử: từ input/fixture tới logs, test reports, screenshots, HAR, binaries, container layers, caches, hosted artifacts, SaaS reports, exports, downloaded copies và backups. Một chương trình hiệu quả phải kết hợp **classification theo nội dung và provenance, data minimization trước khi sinh output, trust boundary của CI, owner/purpose/retention, hold/release dependencies, từng bản sao và bằng chứng cleanup đúng scope**.

**Dọn file không phải xóa dữ liệu trên toàn hệ.** Workspace cleanup, hosted artifact expiration, cache eviction, registry untag, object version deletion, link revocation và recipient disposition là các hành động khác nhau. Chúng cần **quyền, điều kiện và kiểm chứng** khác nhau; khi provider/API không thể quan sát bản sao, báo cáo `PARTIAL/UNKNOWN` thay vì tuyên bố đã xóa hết. Việc phát hiện token/PII trong artifact cũng cần **sửa nguồn sinh dữ liệu và xử lý credential/copy exposure**, không chỉ xóa bản đang nhìn thấy.

**Tiêu chí cuối không phải “mọi job chạy cleanup thành công”**, mà là **chỉ tạo những artifacts cần thiết, không phát tán raw dữ liệu ngoài mục đích; người xem và thời hạn được giới hạn theo nhãn; cleanup không phá hold/rollback/DR; mỗi target được xử lý và xác minh với quyền hiệu lực thực sự; mọi residual copy và giới hạn kiểm chứng có owner cùng kế hoạch theo dõi**.







