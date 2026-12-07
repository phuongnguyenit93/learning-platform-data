# Quản lý phụ thuộc giữa build, triển khai, dữ liệu và quét

Một pipeline DevSecOps có thể hiển thị ba dấu tích xanh: build thành công, SAST không báo lỗi nghiêm trọng và DAST trả về “0 alerts”. Tuy nhiên, kết quả DAST có thể đến từ **bản ứng dụng hôm qua**, tài khoản test đã hết hạn hoặc cơ sở dữ liệu chưa được seed nên các route đều trả 404. Trong trường hợp này, ba dấu tích xanh không chứng minh bản commit hiện tại đã được kiểm thử bảo mật. Lỗi không nằm hoàn toàn ở scanner mà nằm ở **quan hệ phụ thuộc giữa build, triển khai, dữ liệu và điều kiện quét**.

Trong module **DEVSECOPS_SAST_DAST**, người học phân biệt SAST với DAST, đọc và xác minh lỗ hổng, xử lý cảnh báo sai và đưa các phép kiểm tra với **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài thuộc chương **Tối ưu vận hành** và giải quyết một câu hỏi cốt lõi: **làm sao điều phối các công việc để mỗi kết quả bảo mật gắn với đúng nguồn mã, đúng artifact đang chạy, đúng dữ liệu/phiên và đúng phạm vi được phép?**

Quản lý phụ thuộc không chỉ là thêm `needs` hoặc `depends_on` vào YAML CI. Đó là thiết kế một **chuỗi bằng chứng** xuyên suốt từ source commit tới build, deployment, test fixtures, authentication, scan status, findings, policy decision và cleanup. Nếu một tiền điều kiện không đạt, pipeline phải thể hiện **INCOMPLETE/NO-GO** thay vì vô tình biến “chưa kiểm tra” thành “đã an toàn”.

> **Ranh giới an toàn:** ví dụ sử dụng repository, runner, ứng dụng và dữ liệu giả trong lab/staging có quyền. Không chạy active DAST trên production hoặc môi trường chứa giao dịch/người dùng thật khi chưa có phê duyệt, không đưa secrets vào artefact báo cáo hoặc PR, không mở rộng target ngoài allowlist. Những script và cấu hình có nhãn *minh họa/pseudocode* cần được hiện thực và kiểm tra trong CI thực tế trước khi dùng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phác họa đồ thị phụ thuộc giữa **source, dependency resolution, build, SAST, artifact, deployment, health, fixtures, authentication, DAST, verify, cleanup và release gate**.
2. Phân biệt **phụ thuộc dữ liệu, phụ thuộc trạng thái, phụ thuộc quyền và phụ thuộc thời gian**; biết phần nào có thể chạy song song và phần nào bắt buộc tuần tự.
3. Gắn mỗi lần quét với **commit SHA, artifact/image digest, target deployment, configuration, rulepack, test data version và scanner version**.
4. Thiết kế **preflight fail-closed** để tránh DAST chạy trên ứng dụng chưa sẵn sàng, sai build, sai role/tenant hoặc thiếu fixture.
5. Phân biệt **SAST scan validity** (parse/extraction/ruleset) với **DAST scan validity** (reachability, identity, fixture, target coverage).
6. Điều phối seed, snapshot, rollback và cleanup dữ liệu test có tính lặp lại (idempotent), không tạo tác động ra môi trường ngoài scope.
7. Xử lý race condition, shared staging, timeout, retry, cancellation và lỗi hạ tầng mà không làm báo cáo giả “0 findings”.
8. Thiết kế quality gate phân biệt **execution status, analysis validity, findings và policy decision**.
9. Đưa các thông tin vào CI/CD với Semgrep, CodeQL và ZAP theo khả năng của từng công cụ, có raw evidence và điều kiện dừng.
10. Phân tích độ trễ, chi phí và hiệu quả phát hiện để tối ưu pipeline mà **không cắt bỏ điều kiện bảo đảm tính hợp lệ**.

## 2. Một tình huống sai lệch điển hình

### 2.1. Bốn hệ thống báo xanh nhưng không kiểm thử cùng một đối tượng

Giả sử có repository `orders-api` và môi trường `orders-staging`:

| Bước | Điều pipeline báo | Điều thực tế |
| --- | --- | --- |
| Build | SUCCESS ở commit B | Ảnh container đã tạo đúng commit B |
| Semgrep | 0 findings ở commit B | Một thư mục quan trọng bị loại bởi config không được review |
| Deploy | SUCCESS | Gateway vẫn route 50% traffic tới image của commit A |
| ZAP | 0 alerts, HTTP 200 | Client follow redirect và chỉ nhận HTML login; order fixture chưa seed |

Không thể kết luận “commit B không có lỗ hổng”. Các bước **có trạng thái tiến trình thành công nhưng giá trị kiểm chứng bảo mật không hợp lệ**. Cần đặt điều kiện nhận diện coverage, artifact identity, authentication, test data và kết quả vào cùng một đồ thị.

### 2.2. Mọi dấu tích xanh cần đi kèm câu hỏi

- **Build xanh:** đúng source revision, lockfile, build environment và artifact digest nào?
- **SAST xanh:** scanner có đọc đủ file/rule, parse/extract đầy đủ, report có được tạo hợp lệ?
- **Deploy xanh:** artifact nào thực sự chạy qua load balancer/gateway; rollout đã hội tụ chưa?
- **Health xanh:** chỉ process sống hay backend dependency, readiness và database sẵn sàng?
- **Seed xanh:** dữ liệu giả có đúng schema/tenant, đã commit và nhìn thấy bởi app chưa?
- **Auth xanh:** request thật sự dùng subject/role/tenant test hay rơi về login?
- **DAST xanh:** đúng routes/methods và oracles nào được kiểm tra, passive hay active?
- **Gate xanh:** tất cả bằng chứng bắt buộc hợp lệ, hay script đã bỏ qua lỗi bằng `continue-on-error`?

Một quy trình tối ưu hóa vận hành cần trả lời được **cả tám câu hỏi**, không chỉ giảm tổng thời gian chạy.

## 3. Đồ thị phụ thuộc của pipeline

### 3.1. Phân chia luồng source và luồng runtime

```mermaid
flowchart TD
    A["Checkout commit + verified config"] --> B["Dependency resolution / build inputs"]
    B --> C["Compile/test + immutable artifact"]
    A --> S1["Semgrep scan + validity"]
    B --> S2["CodeQL analysis setup / build extraction"]
    C --> S2
    C --> P["Deploy isolated staging"]
    P --> H["Artifact identity + readiness/health"]
    H --> D["Seed synthetic fixtures + verify committed state"]
    D --> U["Create scoped test identities/session"]
    U --> V["Proxy reachability + auth/fixture canaries"]
    V --> Q{"Runtime preflight valid?"}
    Q -->|"No"| X["INCOMPLETE / NO-GO + diagnostics"]
    Q -->|"Yes"| Z["ZAP / approved DAST checks"]
    Z --> R["Report + coverage + postflight health"]
    R --> L["Cleanup / revoke credentials / evidence"]
    S1 --> G["Trusted security policy gate"]
    S2 --> G
    L --> G
    X --> G
    G --> O["PASS / WARN / BLOCK / INCOMPLETE"]
```

Sơ đồ là **mô hình logic**. Một số công đoạn có thể gộp hoặc tách tùy stack: Semgrep thường chạy được trên source mà không cần một binary triển khai; CodeQL với ngôn ngữ compiled có thể cần đúng build/extraction; ZAP cần **ứng dụng được triển khai và reachable**, chứ không chỉ source code. Tên option CLI và build mode của công cụ thay đổi theo phiên bản nên phải được kiểm chứng ở bản đã pin.

### 3.2. “Dependency” có nhiều loại khác nhau

| Loại phụ thuộc | Ví dụ | Lỗi khi bỏ qua |
| --- | --- | --- |
| **Data** | DAST cần fixture ORDER-A đã tồn tại | 404 được coi là bảo vệ thành công |
| **Artifact** | Deploy phải dùng digest của build vừa tạo | Scanner kiểm tra image cũ |
| **Control-flow** | Auth canary phải PASS trước protected endpoints | Quét toàn trang login |
| **Infrastructure** | DB/migration/queue phải sẵn sàng | 5xx/timeout do môi trường, không do lỗ hổng |
| **Identity/authorization** | Role A/B và tenant A/B chính xác | Kết luận sai về BOLA/IDOR |
| **Policy** | Active scan cần phê duyệt, scope và stop limits | Thử ngoài quyền, gây side effects |
| **Time** | Session còn hiệu lực; rollout đã hội tụ | Kết quả cũ, token hết hạn |
| **Evidence** | Gate cần raw report, run manifest, coverage | Report rỗng được hiểu là “0 lỗi” |

Các dependencies về **quyền** và **bằng chứng** không nhất thiết thể hiện qua job ordering, nhưng vẫn bắt buộc. Một job có thể chạy đúng thứ tự nhưng sai target hoặc thiếu permission.

### 3.3. Điều gì được phép chạy song song?

Sau khi checkout cùng source revision:

- **Semgrep SAST**, kiểm tra dependency/policy và một số unit tests có thể chạy song song khi không chia sẻ/ghi đè workspace.
- **Build artifact** và **Semgrep** có thể chạy song song, nhưng release gate phải nhận đủ hai kết quả.
- **CodeQL extraction** có thể là một phần của build job hoặc cần build tương ứng; không mặc định tách độc lập nếu điều đó làm mất files/modules cần extract.
- **DAST không thể bắt đầu hợp lệ** trước deploy, identity check, health, fixtures và auth/scope validation.
- **Cleanup dữ liệu và credential** phụ thuộc việc scan đã kết thúc hoặc bị hủy, nhưng phải có cơ chế TTL/owner khi runner chết cưỡng bức.
- Có thể chạy nhiều DAST test groups song song **nếu environment và fixtures thực sự cô lập**, có giới hạn tải và quyền.

Không song song hóa chỉ để giảm vài phút nếu hai job sẽ đụng cùng tenant, cùng dữ liệu thử hoặc cùng database snapshot. Hiệu năng phải đi cùng **tính quyết định (determinism)**.

## 4. Source, dependency lock và build phải nhất quán

### 4.1. Đóng đinh đầu vào từ commit

Một build có thể phụ thuộc:

- source commit và submodule revisions;
- lockfiles, package registries và dependency resolution;
- compiler/JDK/Node/toolchain version;
- build flags và profiles;
- generated source, annotation processing, environment config;
- base image và OS packages;
- build secrets (không được nhúng vào artifact);
- build cache;
- pipeline definition và rulesets.

Một tag như `latest` hoặc một tên nhánh có thể thay đổi. Khi đánh giá security cho release, ưu tiên **commit SHA và immutable artifact digest**; nếu cấu hình build thay đổi dù commit giống nhau, ghi thêm build environment/provenance để kết quả tái lập được.

### 4.2. Build không tự chứng minh đã deploy

Ví dụ:

```text
Source commit: C_2026_12_07
Build run: BUILD-104
Artifact digest: sha256:<measured-build-digest>
Deploy run: DEPLOY-104
Desired image: sha256:<measured-build-digest>
Observed pods/gateway: sha256:<measured-build-digest> on all relevant replicas
Target URL: https://orders.staging.example.test
```

Các giá trị trong dấu ngoặc là **placeholders**, không phải digest thật. Chỉ khi quan sát runtime thực mới có thể xác minh target đã chạy artifact dự kiến. Trường `desired_image` trong deployment manifest không đủ nếu pod còn CrashLoop, traffic đang route bản trước hoặc rollout chưa hoàn thành.

### 4.3. Kiểm tra nguồn build và dependency theo đúng đối tượng

Trong SAST, việc dùng cùng commit giúp các findings liên hệ đúng file/line. Với Java/Spring:

- Semgrep có thể quét source và framework patterns; coverage tùy ruleset, file inclusion và parser.
- CodeQL thường cần tạo database và phân tích mã với **build/extraction phù hợp** cho Java/Kotlin và dependencies; nếu extraction thiếu module, cần báo ANALYSIS_INCOMPLETE.
- Unit tests/integration tests có thể chứng minh semantics của wrapper, parameter binding hoặc access check mà rule chưa model đúng.

**Không dùng việc CI build thành công làm bằng chứng CodeQL database đã chứa toàn bộ module.** Đọc log extraction, checked modules và kết quả query pack.

### 4.4. Artifact provenance và quyền của job

Một manifest nên ghi source commit, artifact digest, runner/toolchain, CI run ID, build config, người/phương thức phê duyệt, thời gian và nơi lưu artifact. Với tổ chức cần supply-chain assurance, có thể áp dụng signing/attestation theo chính sách.

Không đưa signing key hoặc production secret vào job chạy source từ pull request không tin cậy. Tách **untrusted PR validation** và **trusted build/deploy/publisher** với token scopes và secret boundaries rõ. Hash của artefact chỉ xác nhận bytes so với một giá trị tham chiếu tin cậy; hash tự lấy từ nguồn không tin cậy không xác thực nhà phát hành.

## 5. Triển khai: “job succeeded” khác “đúng build đang phục vụ”

### 5.1. Bốn trạng thái triển khai

| Trạng thái | Ví dụ tín hiệu | Điều chưa được chứng minh |
| --- | --- | --- |
| **Submitted** | CI chấp nhận lệnh deploy | Workload đã được tạo |
| **Applied** | Cluster nhận manifest/config | Pod đã Ready |
| **Ready** | Health/readiness probes ổn định | Gateway route tới đúng image/tenant |
| **Verified target** | Image digest + host/gateway + canary + readiness đều đúng | Business/security checks đã pass |

DAST chỉ có ý nghĩa cho artifact đang phục vụ ở **đúng URL và đúng môi trường**. Nếu rolling update còn hai phiên bản hoặc cache/gateway chưa hội tụ, request có thể được xử lý bởi nhiều builds khác nhau; từ đó báo cáo không tái lập.

### 5.2. Kiểm chứng rollout và gateway

Một danh sách preflight:

1. Desired image digest trùng artifact đầu ra của build run.
2. Workloads/replicas có digest thực tương ứng; không còn mixed-version ngoài plan.
3. Readiness probes đạt, không có crash loops.
4. Gateway/service discovery route tới đúng deployment.
5. Endpoint kiểm tra build/version (nếu app có) phản ánh đúng artifact; **không đưa secret vào version endpoint**.
6. Dependencies DB/queue/cache ở trạng thái tối thiểu để chạy fixture.
7. Network path từ **vị trí ZAP runner** đến target hoạt động.
8. Không có rollout khác ghi đè cùng namespace trong lúc quét.

Không suy từ **HTTP 200 ở homepage** rằng image digest đúng. Với load balancer, kiểm tra cả replica set hoặc cấu hình route/identity, không chỉ một request có thể may mắn trúng bản mới.

### 5.3. Một ví dụ ghi nhận deployment contract

```yaml
schema_version: "deployment-contract-demo-v1"
ci_run_id: "CI-104"
source_commit: "<full-sha>"
artifact_digest: "sha256:<actual-build-digest>"
environment_id: "orders-staging-ci-104"
target_base_url: "https://orders-ci-104.staging.example.test"
expected_replicas: 2
deployment_revision: "<orchestrator-revision>"
ready_replicas: 2
observed_image_digest: "sha256:<verified-runtime-digest>"
gateway_route_verified: true
verification_time_utc: "<recorded-time>"
```

Đây là **record minh họa**; không phải output mặc định của Kubernetes hay của ZAP. Các giá trị phải được đo từ runtime. Khi các replica có thể phục vụ khác digest, đánh dấu **TARGET_IDENTITY_MISMATCH** và chưa bắt đầu DAST.

### 5.4. Readiness không phải authorization readiness

Health GET trả 200 có thể chỉ nói web server đang hoạt động. Chưa chắc migration DB đã xong, user test tồn tại hoặc ID ORDER-A đã được seed. Vì vậy cần tách:

- **liveness:** process sống;
- **readiness:** có thể phục vụ traffic theo điều kiện deploy;
- **dependency health:** database/queue/service phụ trợ hoạt động;
- **test-fixture readiness:** dữ liệu test đã commit và ứng dụng đọc được;
- **security test readiness:** identity, role/tenant, scope và expected response đúng.

Không “bù” một precondition sai bằng cách tăng timeout scanner và hy vọng lần sau request đi qua.

## 6. Dữ liệu thử nghiệm: seed, phiên bản, isolation và cleanup

### 6.1. Tại sao dữ liệu là dependency?

Các phép kiểm tra injection, access control hoặc input validation thường cần **request hợp lệ** để đi qua authentication, schema, routing và workflow gates tới điểm cần quan sát. Nếu thiếu dữ liệu/ID/quan hệ sở hữu:

- app trả 404 trước khi tới business logic;
- update bị từ chối do state không phù hợp;
- API trả 422 vì schema/reference không hợp lệ;
- negative authorization test bị “pass” chỉ vì object không tồn tại;
- DAST gửi nhiều request nhưng không tới sink mong muốn.

Đây là **coverage gap**, không thể suy ứng dụng không có vulnerability.

### 6.2. Fixture contract theo từng test

Ví dụ test API quyền truy cập object:

```yaml
fixture_contract:
  schema_version: "orders-fixture-v3"
  dataset_id: "ci-104-orders-a-b"
  owner_run_id: "CI-104"
  tenant_a:
    user: "alice-ci-104"
    role: "customer"
    owned_order: "ORDER-A-104"
    status: "READABLE"
  tenant_b:
    user: "bob-ci-104"
    role: "customer"
    owned_order: "ORDER-B-104"
  required_preconditions:
    - "Alice can read ORDER-A-104"
    - "Bob can authenticate in tenant B"
    - "ORDER-A-104 exists before Bob negative test"
  teardown_policy: "run-owned-data-only"
```

Các tên là giả. Điều cần thiết là biết **ai sở hữu dữ liệu, dữ liệu thuộc run nào, liên hệ giữa role/tenant/object và test state nào được cho phép**.

### 6.3. Seed không chỉ là gọi một script thành công

Một job seed đáng tin phải:

1. Chỉ hoạt động trên **đúng environment ID/namespace/DB test**, từ chối production.
2. Dùng dữ liệu giả và credentials ngắn hạn, hạn chế quyền.
3. Tạo dữ liệu theo **schema version** tương thích migration hiện tại.
4. Tạo ID/namespace riêng cho run; tránh đụng fixtures của job khác.
5. Chờ **transaction commit/replication visibility** trước khi trả READY.
6. Kiểm tra từ **đường ứng dụng thực** rằng positive fixture đã tồn tại.
7. Lưu dataset ID, owner run, created resources và cleanup handle.
8. Có cơ chế retry không tạo duplicate gây hiểu nhầm hoặc side effects.

Một script trả exit code 0 vì đã gửi insert chưa đồng nghĩa scanner đọc được dữ liệu qua ứng dụng, nhất là khi database có replication lag/eventual consistency.

### 6.4. Idempotency: cùng run, cùng state mong muốn

Nếu CI retry seed vì timeout, không nên tạo hai ORDER-A với IDs khác nhau rồi test dùng sai object. Một chiến lược:

```text
seed(run_id, dataset_version)
  if target_environment != allowed_isolated_staging:
      abort
  if dataset_exists_for(run_id, dataset_version):
      verify_invariants_and_return_existing_dataset
  else:
      create_only_synthetic_run_scoped_data
      commit_transaction
      verify_readiness_via_application
      return dataset_reference
```

Đây là **pseudocode**, không phải script có sẵn. Với một lần tạo fixture dở dang, cần **compensation/reconciliation** thay vì chỉ dùng `exists` theo một cờ và giả định mọi dòng đều đã được tạo đủ.

### 6.5. Không chia sẻ fixture state-changing giữa nhiều scans

Hai DAST jobs cùng nhắm ORDER-A có thể:

- một job cập nhật state khiến job kia nhận 409;
- một job xóa record trước khi job kia test quyền đọc;
- token/session bị logout hoặc invalidated;
- rate limits bị kích hoạt vì tổng lưu lượng;
- false positives/false negatives sinh do race condition.

Đối với active DAST, chọn **namespace/tenant/database riêng theo run**, hoặc thực hiện tuần tự có lock và reset fixture giữa các jobs. Lock chỉ phù hợp nếu bao phủ **toàn tài nguyên dùng chung**; khóa một CI job nhưng quên DB/queue/email sandbox vẫn có race.

### 6.6. Chiến lược quản lý dữ liệu

| Mô hình | Ưu điểm | Điểm cần kiểm soát |
| --- | --- | --- |
| **Ephemeral environment + DB riêng** | Cô lập mạnh, dễ tái lập | Chi phí/capacity, TTL |
| **Shared staging với tenant riêng theo run** | Tận dụng hạ tầng | Isolation logic, quota, rate, migrations |
| **Snapshot/restore DB test** | Quay về baseline nhanh | Snapshot chứa PII? shared DB? restore đồng thời? |
| **Seed/reset fixture theo contract** | Linh hoạt, tường minh | Idempotency, orphan records, replication |
| **Mock/fake dependencies** | Kiểm soát side effects | Độ đại diện với production có giới hạn |

Không chọn mock cho mọi test rồi kết luận đã kiểm chứng toàn bộ behavior thực. Nhưng cũng không đưa một cổng thanh toán thật vào scan chỉ để môi trường “giống production hơn”. Cần mô tả **độ đại diện và giới hạn**.

### 6.7. Cleanup là một dependency hậu kiểm, không phải việc tùy hứng

Cleanup nên:

- xóa/thu hồi **đúng dữ liệu thuộc run ID**, không dùng lệnh delete-all trên DB shared;
- revoke test tokens/identities khi thích hợp;
- kiểm tra app health và trạng thái DB/queue/email sandbox;
- lưu diagnostic nếu cleanup thất bại;
- có **TTL sweeper/watchdog** độc lập phòng trường hợp runner bị kill, CI bị cancel hoặc mạng đứt;
- không xóa raw security evidence trước khi được lưu an toàn theo retention.

Các bước `always()/finally` trong CI giúp tăng khả năng cleanup nhưng **không bảo đảm tuyệt đối** khi runner chết cưỡng bức. Hệ thống phải biết báo **CLEANUP_FAILED/ORPHAN_RESOURCES** và xử lý bởi owner.

## 7. Preflight: điều kiện được phép bắt đầu quét

### 7.1. Tách preflight thành các lớp

| Lớp | Oracle minh họa | Trạng thái lỗi |
| --- | --- | --- |
| Build/source | Commit + digest đủ, artifact trusted | ARTIFACT_IDENTITY_INVALID |
| Deploy | Actual replicas/gateway phục vụ đúng digest | TARGET_BUILD_MISMATCH |
| Health | Ổn định N mẫu; downstream sẵn sàng | TARGET_UNHEALTHY |
| Data | Fixture version/owner/relations đúng | FIXTURE_INVALID |
| Auth | Subject/role/tenant test đúng | AUTH_FAILURE |
| Route | Đúng HTTP method, path, Content-Type, schema | ROUTE_OR_SCHEMA_MISMATCH |
| Permission | Target/method/active profile nằm trong scope duyệt | SCOPE_NOT_APPROVED |
| Scanner | Ruleset/add-ons/config/report destination hợp lệ | SCANNER_SETUP_INVALID |
| Data handling | Secrets/raw artefacts được giới hạn quyền | EVIDENCE_POLICY_BLOCKER |

**Tất cả hard gates bắt buộc phải đạt** theo loại test. Không cộng điểm để bù một target build sai hoặc một hành động ngoài phạm vi kiểm thử.

### 7.2. Positive control và negative control

Với API order, trước khi kiểm tra BOLA:

1. Alice, tenant A, đăng nhập và đọc ORDER-A thành công với expected JSON/ownership.
2. Bob, tenant B, đăng nhập và canary cho thấy đúng subject/tenant B.
3. Bob đọc ORDER-A và expected **không nhận dữ liệu của Alice**.

Nếu bước 1 trả 404 vì fixture chưa seed, bước 3 trả 403 **không chứng minh authorization đúng**. Nếu bước 2 thất bại và Bob thực chất anonymous, bước 3 cũng không phải phép thử BOLA hợp lệ.

### 7.3. HTTP 200 không đủ

Các client có thể tự follow redirect:

```text
GET /api/orders/ORDER-A  → 302 /login
GET /login               → 200 text/html
```

Một check chỉ so `status == 200` có thể báo preflight PASS trong khi scanner chưa vào được endpoint bảo vệ. Kiểm tra **redirect chain, Content-Type, JSON schema, subject, role, tenant và fixture**. Với endpoint không có `/api/me`, dùng canary tương đương do app owner xác nhận.

### 7.4. Nguyên tắc dừng trước khi gây tác động

Nếu không có target identity, scope/permission, synthetic fixture hoặc auth canary hợp lệ, **không chạy active DAST**. Có thể vẫn thu diagnostic an toàn hoặc thực hiện bước khác không phụ thuộc, nhưng đánh dấu runtime security coverage **INCOMPLETE/NO-GO**.

Một healthy baseline cũng phải được kiểm tra **trong và sau** scan vì app có thể suy giảm sau khi nhận request. Nếu có 429/5xx bất thường, queue lag, DB pressure hoặc side effects, dừng/chuyển trạng thái theo scan policy đã duyệt, không tăng concurrency để “chạy cho xong”.

## 8. Điều phối SAST của Semgrep và CodeQL trong chuỗi build

### 8.1. Semgrep phụ thuộc những gì?

Đối với phần lớn rule source-oriented, Semgrep có thể chạy ngay sau checkout cùng config/ruleset được pin. Những tiền điều kiện quan trọng:

- Đúng **source commit**, bao gồm source generated nếu thuộc scope.
- Đúng **ruleset/config version**, path inclusion/exclusion được review.
- Parser có thể đọc những ngôn ngữ/file mục tiêu, không âm thầm bỏ sót thư mục.
- Kết quả raw và exit status được bảo toàn.
- Baseline/suppressions được áp dụng theo policy, có reason/owner/expiry.

Ví dụ lệnh **minh họa** trên runner đã có Semgrep CLI tương thích:

```bash
semgrep scan \
  --config ./security/semgrep-rules \
  --json \
  --output semgrep-results.json \
  ./src
```

Đường dẫn rule và source cần tồn tại trong repo thực; tùy version, execution mode, private rules, authentication và exit behavior có thể khác. **Một JSON report rỗng chỉ có giá trị nếu scanner thực sự load rules và phân tích đủ file**. Không suy PASS khi file bị loại bởi ignore hoặc job fail rồi CI tạo placeholder `[]`.

### 8.2. CodeQL và tính đúng đắn của build/extraction

CodeQL cần **database/extraction phù hợp ngôn ngữ và project**; với Java/Spring nhiều module, build tool, generated code và dependencies có thể quyết định các đường data flow được nhận diện. Một build job thành công không tự chứng minh database chứa đủ mã.

Một luồng kiểm tra logic:

```text
Select verified source commit and language
  → Resolve required dependencies in controlled runner
  → Create/extract CodeQL database with compatible build mode
  → Validate expected modules/source roots were captured
  → Run pinned query suite/packs
  → Export raw SARIF/report, provenance and diagnostics
  → Review findings + execution/analysis validity
```

Nếu database không có một module trọng yếu, nên báo **EXTRACTION_INCOMPLETE** chứ không coi “0 findings” là an toàn. Khi dùng CodeQL trên ngôn ngữ/build mode khác, đọc tài liệu tương ứng cho đúng phiên bản; không áp một lệnh build Java cho mọi project.

### 8.3. Bảng dependency riêng cho SAST

| Kiểm tra | Phụ thuộc bắt buộc | Có cần deploy? | Khi thiếu |
| --- | --- | --- | --- |
| Semgrep source rules | Source, config/rules, parser/target files | Thường không | CONFIG/PARSE/COVERAGE_INCOMPLETE |
| Semgrep taint/path rules | Source, models/rules, code context phù hợp | Thường không | Findings thiếu tin cậy hoặc không có |
| CodeQL Java analysis | Source, extraction database, build context, query packs | Không cần runtime deploy | DATABASE/EXTRACTION_INCOMPLETE |
| Unit security tests | Build/runtime dependencies, code fixtures | Không nhất thiết | TEST_FAILED/NOT_RUN |
| SAST policy gate | Raw reports, statuses, scope và suppressions | Không | EVIDENCE_INCOMPLETE |

SAST có thể kết thúc trước deploy nhưng phải được **gắn cùng source commit** với artifact mà DAST sẽ kiểm tra. Nếu SAST chạy trên PR commit C1 còn deploy chạy trên merge commit C2 khác nội dung, không được ghép hai kết quả thành chứng cứ cùng một release khi chưa xác minh tính tương đương.

### 8.4. Khi ruleset thay đổi giữa hai job

Hai pipeline chạy song song có thể tải các rulesets ở thời điểm khác nhau nếu dùng tag có thể di chuyển. Vì thế:

1. Pin Semgrep rules, CodeQL query packs và engine versions theo policy.
2. Ghi digest/version thực vào manifest.
3. Tránh sửa config/rules giữa các jobs một cách không có version.
4. Có regression corpus cho rule/model quan trọng.
5. Nếu rulepack thay đổi, phân biệt **detector drift** với source-code change.

Một finding biến mất có thể do rule không còn khớp hoặc file bị exclude, không nhất thiết do fix. Kết quả SAST phải có **phạm vi và phiên bản** như mọi dạng evidence khác.

### 8.5. Có nên chặn deploy khi SAST fail?

Nếu yêu cầu tổ chức là **không deploy staging cho active DAST khi SAST có lỗi nghiêm trọng đã xác nhận**, có thể dùng policy gate trước deploy. Nhưng có tổ chức vẫn cho phép deploy **môi trường cô lập** để thu thêm bằng chứng cho việc triage, trong khi chặn **production release**. Cần nêu rõ sự khác biệt:

- **Deploy into isolated lab for verification** có thể được phép theo policy.
- **Promote artifact to production** phụ thuộc security gate cuối cùng.
- **Scanner failure/analysis incomplete** không được coi như pass chỉ để giữ tốc độ.

Không gắn một mô hình duy nhất cho mọi đội. Phạm vi của job và quyền release là quyết định riêng.

## 9. Điều phối DAST với OWASP ZAP sau triển khai

### 9.1. Những tiền điều kiện không thể thay bằng thời gian chờ

ZAP hoặc DAST HTTP khác cần:

- Base URL trỏ đúng **artifact/deployment** đã verify.
- Test account/session có quyền hợp lệ; auth canary PASS.
- Host, route, method, action và cửa sổ thử nghiệm trong **approved scope**.
- Synthetic fixtures tồn tại và đạt business preconditions.
- Network path từ scanner runner tới app được phép và hoạt động.
- Health baseline, rate/concurrency/time/stop policy.
- Profile passive/active phù hợp với permission và khả năng app.
- Nơi lưu raw HTTP/report được bảo vệ.

Một lệnh `sleep 60` sau deploy không chứng minh các điều kiện này. Thay bằng **poll bounded + oracle**: chờ trong một ngân sách thời gian, kiểm tra trạng thái thực, thất bại có reason và dừng quét nếu không đạt.

### 9.2. Phân biệt passive với active

**Passive observation** xem lưu lượng đã có (dù khâu tạo lưu lượng bằng browser/replay vẫn gửi request tới app). **Active scan** gửi các request thử kiểm tra lỗ hổng theo profile; có thể thay đổi state và tăng tải. Việc import OpenAPI vào ZAP cũng chưa chứng minh ứng dụng thực có thể đáp ứng tất cả operations: thiếu auth, fixture hoặc workflow có thể khiến scanner chỉ gặp 4xx.

Trong pipeline, có thể chia hai lane:

| Lane | Phạm vi | Phụ thuộc |
| --- | --- | --- |
| **DAST passive + approved journey** | Quan sát traffic synthetic, headers, cookies, responses | Build/deploy/fixture/auth/path đã hợp lệ |
| **DAST active có giới hạn** | Kiểm tra động đã phê duyệt với stop controls | Tất cả trên + explicit permission, fixture rollback, rate/health monitoring |

Không tự chuyển từ passive sang active vì pipeline có thời gian rảnh hoặc runner được cấp nhiều CPU hơn.

### 9.3. Ví dụ lệnh Automation Framework mang tính định hướng

Một số phiên bản ZAP có **Automation Framework** cho phép chạy plan:

```bash
# Chỉ minh họa khi đã có plan hợp lệ được review và ZAP tương thích.
# Không có file 'approved-dast-plan.yaml' sẵn trong bài học này.
zap.sh -cmd -autorun /zap/wrk/approved-dast-plan.yaml
```

Đường dẫn, launcher, job schema, add-ons và exit/report behavior tùy phiên bản/image. **Cấu hình scan plan phải được kiểm chứng bằng bản ZAP đang pin**; đây không phải lời khuyên chạy active scan mặc định. Plan nên ghi context, target, auth method, type of scan, rate/timeout, allowed hosts, report output và điều kiện dừng theo khả năng tương ứng.

### 9.4. DAST quality và lỗi “login page xanh”

Một kiểm chứng cần ít nhất:

```text
GET /api/me
Expected: 200 application/json
Expected subject: alice-ci-104
Expected role: customer
Expected tenant: A

GET /api/orders/ORDER-A-104
Expected: 200 application/json + owned fixture

GET /api/orders/ORDER-A-104 as bob-ci-104
Expected: deny and no tenant-A data
```

Đây là **contract ví dụ**, không phải endpoints bắt buộc của mọi app. Nếu `/api/me` không tồn tại, chọn canary tương đương. Nếu một request bị redirect 302→200 HTML login, không gọi là route tested. Nếu fixture không có, không gắn negative test là pass vì nhận 404.

### 9.5. Đo coverage ở độ hạt đúng

Một đơn vị planned target:

```text
(scheme, host, port, method, normalized route, API version,
 role, tenant, fixture/workflow state, security check)
```

Ví dụ có 16 targets theo kế hoạch, trong đó 11 đạt preconditions và được check:

```text
Valid targets: 11/16
Missing due to auth: 2
Missing due to fixture: 2
Not authorized for active check: 1
Burp/ZAP HTTP messages: 1,200
```

**Không diễn giải “11/16 = 68,75% an toàn”** và không thay planned target denominator bằng 1.200 requests. Một high-impact route chưa được test cần được ghi nhận dù tổng HTTP requests rất lớn.

### 9.6. Hậu kiểm cũng là điều kiện của run validity

Sau DAST:

1. Kiểm tra health/readiness, latency/error rate, queue lag, database state.
2. Đối chiếu test fixtures có còn đúng và không tạo side effects ngoài dự kiến.
3. Xác nhận scans dừng, không còn tác vụ background gửi request.
4. Kiểm tra session/logout/cleanup/credential rotation.
5. Lưu raw reports, scan execution status, auth/coverage diagnostics.
6. Chỉ sau đó đưa kết quả vào final policy gate.

Nếu target bị degrade trong scan, một số kết quả đầu có thể vẫn hữu ích để điều tra, nhưng toàn run không nên được gắn **FULL_VALID**. Ghi **PARTIAL/ABORTED** và ranh giới thời gian đã hợp lệ.

## 10. Thiết kế hợp đồng giữa các jobs

### 10.1. Vì sao chỉ phụ thuộc exit code là chưa đủ?

Một job có thể trả 0 do đã chạy command thành công nhưng dữ liệu gửi cho job sau sai:

- build tạo artifact đúng nhưng deploy sử dụng tag cũ;
- seed script thành công nhưng chưa commit transaction;
- health endpoint trả 200 từ gateway cache;
- auth test trả 200 HTML login;
- scanner tạo JSON rỗng vì không load rule;
- report parser fail nhưng script dùng default empty list.

Vì vậy mỗi job cần **contract đầu vào/đầu ra** và một validator độc lập kiểm tra nội dung.

### 10.2. Ví dụ job contracts

| Job | Inputs | Outputs bắt buộc | Gate trước khi job sau chạy |
| --- | --- | --- | --- |
| Source checkout | Commit/ref được trust | Full SHA, revision manifest | Source immutable trong run |
| Build | SHA, lockfiles, toolchain | Artifact ref/digest, test/log status | Artifact tồn tại, provenance hợp lệ |
| Semgrep | SHA, ruleset, scope | Raw JSON, status, file/rule coverage | Scanner và report valid |
| CodeQL | SHA, build/extraction, queries | DB/extraction metrics, SARIF, status | Modules/queries expected |
| Deploy | Artifact digest, environment | Deployment/run ID, observed digest | Target identity/rollout hợp lệ |
| Seed | Environment, data schema, run ID | Dataset ref, commit/readiness status | Fixture positive oracle |
| Auth setup | Test identities, fixture | Session refs, canary evidence | Role/tenant verified |
| ZAP | Target, auth, scope, profile | Raw report, execution, coverage, health | Analysis validity + permission |
| Cleanup | Dataset/env/session refs | Cleanup status, resource reconciliation | Orphans được xử lý hoặc flagged |
| Release gate | Tất cả results + approvals | PASS/WARN/BLOCK/INCOMPLETE | Không bỏ qua required result |

Các fields và tên job là mô hình **do tổ chức quy định**. Chúng không phải một giao thức có sẵn mà mọi CI/CD platform hoặc scanner tự tuân thủ.

### 10.3. Manifest chung cho cả pipeline

```json
{
  "schema_version": "security-run-contract-v1",
  "run_id": "CI-104",
  "repository": "orders-api",
  "source_commit": "<actual-full-commit>",
  "build": {
    "job_status": "COMPLETED",
    "artifact_digest": "sha256:<actual-digest>",
    "toolchain_ref": "<captured-toolchain>"
  },
  "deployment": {
    "environment_id": "orders-ci-104",
    "expected_digest": "sha256:<actual-digest>",
    "observed_digest": "sha256:<actual-digest>",
    "readiness": "VERIFIED"
  },
  "test_data": {
    "dataset_ref": "ci-104-orders-a-b",
    "schema_version": "orders-fixture-v3",
    "readiness": "VERIFIED"
  },
  "sast": {
    "semgrep": {"status": "COMPLETED", "validity": "VALID", "raw_ref": "<restricted>"},
    "codeql": {"status": "COMPLETED", "validity": "VALID", "raw_ref": "<restricted>"}
  },
  "dast": {
    "tool": "ZAP",
    "status": "COMPLETED",
    "target_validity": "VALID",
    "authentication_validity": "VALID",
    "coverage_ref": "<restricted>",
    "raw_ref": "<restricted>"
  },
  "cleanup": {"status": "VERIFIED"},
  "policy": {"decision": "PENDING_EVALUATION"}
}
```

Đây là **mẫu minh họa**. Đừng đặt tất cả giá trị thành VALID chỉ để hoàn thiện schema. Nếu một field chưa được đo, dùng **UNKNOWN/NOT_CAPTURED** và nêu lý do; một report chính xác về thiếu dữ liệu tốt hơn kết luận PASS không có căn cứ.

### 10.4. Kiểm tra invariant xuyên jobs

Ngoài kiểm tra từng field, validator cần so:

```text
SAST.source_commit == Build.source_commit
Build.artifact_digest == Deploy.expected_digest
Deploy.observed_digest == Build.artifact_digest
Seed.environment_id == Deploy.environment_id
DAST.target_environment == Deploy.environment_id
DAST.run_id == Fixture.owner_run_id
Auth.role/tenant == PlannedTarget.role/tenant
DAST.coverage_targets are a subset of approved test scope
Every required raw_report_ref is available to trusted gate
```

Đây là pseudo-invariants. Một giá trị cùng chuỗi ID có thể bị giả từ job không tin cậy; hãy kiểm tra nguồn dữ liệu, quyền và **trust boundary** của từng field. Đừng để một PR tự khai `approved=true` trong YAML rồi bypass gate.

## 11. Thiết kế DAG CI/CD và điểm hội tụ quyết định

### 11.1. Từ sơ đồ logic tới các jobs

Một **Directed Acyclic Graph (DAG)** cho CI/CD cho phép ghi chính xác job nào phải đợi job nào. Có thể dùng tên:

```text
checkout
  ├── semgrep
  ├── build_and_unit_tests
  │     ├── codeql_extract_and_analyze
  │     └── deploy_ephemeral_staging
  │             └── verify_deployment
  │                   └── seed_and_verify_fixtures
  │                         └── auth_and_scope_preflight
  │                               └── dast
  │                                     └── postflight
  │                                           └── cleanup
  └──────────────────────────────────────────────┐
semgrep ─────────────────────────────────────────┤
codeql_extract_and_analyze ──────────────────────┤
cleanup + dast + preflight outcomes ─────────────┴──> final_gate
```

Đồ thị này là logic chung: nếu CodeQL cần instrument build thì phải cấu hình extraction phù hợp, thay vì cố dùng kết quả của build đã xảy ra trước khi thiết lập CodeQL. Một số pipelines sẽ thực hiện CodeQL trong cùng job build; một số dùng build mode có hỗ trợ khác. **Điểm hội tụ** ở final gate nhận tất cả kết quả bắt buộc và dấu hiệu job bị skip/timeout.

### 11.2. Pseudocode pipeline có trạng thái rõ

```yaml
# CẤU HÌNH MINH HỌA – không phải cú pháp có thể chạy của một CI cụ thể.
pipeline:
  source:
    checkout: "trusted source revision"
    capture_provenance: true

  jobs:
    semgrep:
      needs: [source]
      output: [semgrep_raw, scan_status, file_rule_coverage]

    build:
      needs: [source]
      output: [immutable_artifact_digest, build_status]

    codeql:
      needs: [source, build]
      notes: "Use compatible extraction/build integration"
      output: [codeql_sarif, extraction_coverage, scan_status]

    deploy:
      needs: [build]
      environment: "isolated-staging-per-run"
      output: [deploy_id, target_url, observed_artifact_digest]

    verify_deploy:
      needs: [deploy]
      requires: [matching_digest, ready_replicas, stable_health]

    seed:
      needs: [verify_deploy]
      requires: [isolated_dataset, schema_compatible, read_after_commit]
      output: [dataset_ref, dataset_version, teardown_handle]

    dast_preflight:
      needs: [seed]
      requires: [scope_approval, auth_canary, positive_fixture, allowed_profile]

    dast:
      needs: [dast_preflight]
      only_if: "all mandatory runtime preflight checks are valid"
      output: [raw_report, execution_status, coverage, health]

    cleanup:
      needs_outcomes_from: [deploy, seed, dast]
      run_on_failure_or_cancel_when_possible: true
      output: [cleanup_status, orphan_resources]

    final_gate:
      needs_outcomes_from: [semgrep, codeql, build, dast, cleanup]
      evaluate_skipped_and_failed_jobs: true
      output: [security_decision, reasons]
```

Giá trị `needs_outcomes_from` và `run_on_failure_or_cancel_when_possible` là **khái niệm**, không phải keyword chung của mọi hệ thống. Với GitHub Actions, GitLab CI, Jenkins, Azure Pipelines hoặc công cụ khác, phải chuyển sang cú pháp tương ứng và **thử kịch bản lỗi**; không copy YAML này rồi cho rằng job đã được cấu hình.

### 11.3. Mối quan hệ với `needs` và điều kiện job của CI

Ở nền tảng hỗ trợ DAG, hãy phân biệt:

- **Đợi job hoàn thành:** job downstream chờ upstream rồi đọc status/output.
- **Chỉ chạy nếu upstream thành công:** phù hợp với DAST khi preflight hợp lệ.
- **Chạy thu diagnostic/cleanup ngay cả khi job trước lỗi:** cần điều kiện `always/finally` tùy nền tảng.
- **Chạy final gate bất kể một required job thất bại:** để báo lý do chính xác, không để gate tự bị SKIPPED rồi coi toàn pipeline xanh.

Không thể coi “final gate job chạy” là “final gate PASS”. Nội dung job phải kiểm tra trạng thái từng dependency và fail-closed nếu mất kết quả bắt buộc.

### 11.4. Vấn đề khi cleanup và gate phụ thuộc lẫn nhau

Một lỗi thiết kế thường gặp là:

```text
gate waits for cleanup
cleanup waits for gate
```

Đây là **chu trình phụ thuộc** và không thể thực thi như DAG. Thiết kế đúng: cleanup được kích hoạt sau phần runtime hoặc failure, final gate đợi **cleanup outcome** khi policy yêu cầu; không bắt cleanup đợi release gate. Với resources có thể tồn tại lâu, TTL sweeper không nên phụ thuộc vào job final gate thành công.

### 11.5. Vì sao dùng ephemeral environment theo run?

Một môi trường riêng cho run giúp:

- tránh deploy A ghi đè build B khi hai PR chạy song song;
- tránh fixture collision;
- giới hạn dữ liệu/tokens/test identities;
- dễ gắn digest và hủy toàn bộ namespace theo TTL;
- có quyền network/scope rõ.

Tuy vậy, chi phí cấp phát môi trường có thể đáng kể; dùng **pool có lock/lease và reset hoàn chỉnh** cũng có thể hợp lý nếu rủi ro và khả năng cô lập được đánh giá. Không chọn ephemeral theo khẩu hiệu rồi bỏ qua việc quản lý secrets và cleanup.

### 11.6. Ghép kết quả SAST và DAST trên cùng đối tượng

Một báo cáo release có thể chứa kết quả song song với điều kiện:

```text
Semgrep source revision = C
CodeQL source revision  = C
Build source revision   = C
Build artifact digest   = D
Deployment observed     = D
ZAP target build        = D
Fixture dataset         = F, run-owned
Security policy version = P
```

Nếu một thành phần không thể chứng minh identity, phải ghi **mismatch/unknown**. Đừng âm thầm liên kết finding của commit cũ với HTTP response từ image mới rồi xem chúng là phép kiểm chứng đối chứng hoàn chỉnh.

## 12. Retry, timeout, failure và cancellation

### 12.1. Phân biệt lỗi thoáng qua với lỗi điều kiện

| Lỗi | Có thể retry tự động? | Điều kiện cần |
| --- | --- | --- |
| Registry/network timeout khi tải artifact | Có, giới hạn retry | Verify hash/source, không đổi artifact âm thầm |
| Deploy đang chờ ready | Poll có deadline | Kiểm tra đúng digest và rollout state |
| Seed transaction transient conflict | Có nếu idempotent/reconciled | Run-scoped IDs, không duplicate |
| Auth session expired | Không retry payload mù quáng | Refresh/re-auth trong scope, canary lại |
| Target build mismatch | Không | Deploy đúng artifact trước |
| Rulepack/config parse error | Không | Sửa config; report INCOMPLETE |
| 429/WAF hoặc app degraded | Không tăng tốc retry | Stop/slowdown và điều tra tải |
| DAST active side effect không rõ | Không retry tự động | Human review và reset fixture |
| Raw report missing/invalid | Không giả tạo report rỗng | Recover evidence hoặc INCOMPLETE |

**Retry an toàn** cần tính **idempotency và side effects**. Một GET chỉ đọc theo thiết kế có thể retry, nhưng một POST tạo đơn/payment hoặc một endpoint GET có side effects không thể tự retry tùy tiện.

### 12.2. Exponential backoff và deadline

Với một phép thăm dò readiness ít tác động, có thể dùng chiến lược:

```text
attempts: 1..N
delay_i = min(initial_delay * 2^(i-1), max_delay) + jitter
total_elapsed_time <= preflight_deadline
on valid readiness + correct digest: PASS
on deadline or mismatch: NO-GO
```

**Jitter** giúp nhiều jobs không đồng thời dồn request vào một dịch vụ. Nhưng deadline hữu hạn là bắt buộc; không dùng poll vô hạn cho job CI. Với mismatch build, không nên tiếp tục poll vô thời hạn khi không có rollout đang diễn ra.

### 12.3. Mẫu Bash kiểm tra HTTP health có giới hạn

Đoạn dưới chỉ minh họa **HTTP health check trong lab**, chưa xác minh digest/role/fixture. Giả sử biến môi trường chứa URL của endpoint health **đã được allowlist**:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${HEALTH_URL:?HEALTH_URL is required}"

max_attempts=8
sleep_seconds=2
ready=0

for ((attempt=1; attempt<=max_attempts; attempt++)); do
  if curl --fail --silent --show-error \
       --max-time 5 --output /dev/null "$HEALTH_URL"; then
    ready=1
    break
  fi
  sleep "$sleep_seconds"
done

if ((ready == 0)); then
  echo "PREFLIGHT_INCOMPLETE: health check did not pass" >&2
  exit 1
fi
echo "HEALTH_HTTP_CHECK_OK (not a full DAST preflight)"
```

**Lưu ý kỹ thuật:** dòng `: "..."` chỉ kiểm tra biến tồn tại/không rỗng; trong workflow thật cần **kiểm tra URL nằm trong allowlist bằng một bộ phân tích URL đáng tin cậy**, không tin input từ PR. Test `curl --fail` ở đây mới xác nhận một lớp HTTP status, **chưa xác minh JSON schema, đúng digest, auth hay business health**. Nếu health endpoint trả HTML 200 của proxy, kiểm tra này có thể PASS nhầm. Phần trước giải thích những gates bổ sung bắt buộc.

### 12.4. Timeout không bằng “không có lỗ hổng”

Một scan bị timeout sau khi kiểm tra 4/20 targets có thể chứa:

- finding thực được phát hiện trong bốn targets;
- 16 targets chưa được kiểm tra;
- cleanup chưa hoàn tất;
- traffic vẫn tiếp tục do child process sống;
- report chưa flush xong.

Đánh dấu **TIMEOUT/PARTIAL**; giữ raw đã thu theo policy, không đổi output thành danh sách rỗng. Release gate quyết định chặn/ngoại lệ theo mức rủi ro và policy chứ không gọi PASS.

### 12.5. Cancellation và tín hiệu kết thúc

Khi PR bị superseded hoặc người dùng hủy job:

1. Dừng phát thêm active requests nếu có thể.
2. Thu hồi lease/lock, credentials test.
3. Cố gắng cleanup run-owned fixtures.
4. Ghi **CANCELLED** trong manifest hoặc dựa trên control-plane event khi runner không ghi được.
5. TTL sweeper tiếp quản orphan resources.
6. Không dùng results của run bị hủy để chứng nhận commit mới.

Không giả định trap/finally sẽ chạy khi process bị kill hoặc node bị mất. Phải có **out-of-band reconciliation** cho trường hợp sự cố nghiêm trọng.

### 12.6. Quy tắc không retry active scanner mù quáng

Nếu một ZAP active job dừng giữa chừng, **không tự chạy lại ngay trên cùng fixture chưa reset**. Các payload trước có thể đã thay đổi state, tạo hàng đợi hoặc tăng tải; retry có thể nhân tác động lên hệ thống. Cần kiểm tra trạng thái/health, dọn hoặc tái tạo fixture, giới hạn scan window rồi mới quyết định chạy lại theo quyền.

## 13. Quản lý môi trường dùng chung và kiểm soát cạnh tranh

### 13.1. Một staging chung dễ tạo kết quả sai

Giả sử hai PR chạy gần nhau:

```text
Time     PR-A                                 PR-B
10:00    deploy image A to shared staging
10:01                                         deploy image B
10:02    seed ORDER-A
10:03                                         seed ORDER-B
10:04    DAST starts against "shared staging"
10:05                                         change DB schema
10:06    DAST GET ORDER-A → 500 / inconsistent response
```

Nếu không có deploy/fixture isolation, ZAP của PR-A có thể kiểm thử image B với schema đang đổi. Đây không chỉ là độ trễ; nó phá **attribution** của findings và có thể tạo false negatives/false positives. Với câu hỏi “commit A có an toàn không?”, kết quả không còn trả lời được.

### 13.2. Những tài nguyên cần phân biệt scope

| Tài nguyên | Có nguy cơ va chạm? | Cơ chế kiểm soát |
| --- | --- | --- |
| Kubernetes namespace/deployment | PR khác thay image/gateway | Ephemeral namespace hoặc deployment lease |
| Database/schema | Migration, seed/cleanup | DB riêng/tenant partition, run IDs |
| Queue/topic | Message do active tests tạo | Sandbox queue/prefix/TTL |
| Cache | Key giữa jobs ghi đè | Namespaced keys và cleanup |
| Identity provider test users | Logout/rotate token | Mỗi run dùng identities hoặc session độc lập |
| Email/SMS/webhook sandbox | Notification ra ngoài | Fake endpoints/sinks, chặn outbound thật |
| Rate limit/WAF | Nhiều scans cộng tải | Global quota, scheduling, stop metrics |
| CI artifact bucket | Báo cáo ghi trùng | Prefix theo run+tool, restricted ACL |
| Build cache | Cross-branch poisoning/leak | Cache policy và trust separation |

Một lock trên tên CI job không tự cô lập **mọi** tài nguyên downstream. Cần inventory shared state và cơ chế ownership/cleanup cho từng loại.

### 13.3. Khi dùng resource lock/lease

Nếu chỉ có một staging không thể nhân bản:

1. Mỗi scan phải có **exclusive lease** đối với deployment + DB/fixture (và dependencies dùng chung liên quan).
2. Lease gắn với run ID và thời hạn, được gia hạn bởi worker còn sống.
3. Khi mất lease, job **dừng quét** chứ không tiếp tục gửi traffic.
4. Trước khi trao quyền cho run kế tiếp, kiểm tra cleanup và environment reset.
5. Có watchdog phát hiện lease hết hạn/orphan processes.
6. Không khóa toàn tổ chức quá lâu vì một job treo; có bounded time và escalation.

Đối với lock có TTL, đặc biệt chú ý tình huống **job vẫn chạy nhưng lease đã hết hạn**: một run khác có thể nhận lock và cùng ghi DB. Scan job nên kiểm tra lease validity định kỳ và có fencing token khi kiến trúc hỗ trợ.

### 13.4. Thứ tự rollback/reset khi test thất bại

Không phải lúc nào cũng rollback image ngay lập tức khi DAST fail. Có thể cần giữ environment ở trạng thái đủ để chụp diagnostic (log, metrics, finding evidence) **trong thời gian được phép**, rồi cleanup.

Một thứ tự thường hợp lý:

```text
Stop new active traffic
  → Capture bounded diagnostic evidence
  → Preserve raw findings/manifest in restricted store
  → Revoke temporary identities/tokens
  → Reconcile test data / side effects
  → Remove ephemeral infrastructure or restore approved baseline
  → Release environment lease
  → Emit cleanup and residual-risk status
```

Nếu có dấu hiệu lộ dữ liệu hoặc side effect nghiêm trọng, áp dụng incident response của tổ chức. Không giữ environment mở vô thời hạn chỉ vì cần điều tra.

### 13.5. Đồng bộ migration và fixture

Nếu application migration chạy sau deploy, không nên seed dữ liệu theo schema mới khi migration chưa hoàn tất. Pipeline cần kiểm tra **migration version** trong DB thực; thậm chí version khớp vẫn cần positive app-read oracle vì read replicas/cache có thể chưa đồng bộ.

Không tự tắt migration validation để tăng tốc. Một DAST response 500 do schema mismatch là vấn đề test setup/operational health, chưa tự là security vulnerability của mã đang xét.

## 14. Quality gate: kết luận cần phản ánh cả tính hợp lệ

### 14.1. Bốn trục bắt buộc

Một báo cáo SAST/DAST đáng tin tách:

1. **Execution:** lệnh/tool có chạy và kết thúc? COMPLETED/FAILED/TIMEOUT/CANCELLED.
2. **Analysis validity:** đúng commit/target/rules/fixture/auth/coverage? VALID/PARTIAL/INVALID.
3. **Findings:** có những hypotheses/lỗ hổng nào, trạng thái triage và bằng chứng?
4. **Policy decision:** PASS/WARN/BLOCK/INCOMPLETE/APPROVED_EXCEPTION theo ràng buộc tổ chức.

Ví dụ:

| Execution | Validity | Findings | Quyết định đúng hướng |
| --- | --- | --- | --- |
| COMPLETED | VALID | Không có alert theo rules/checks đã chạy | Có thể PASS trong scope được đo |
| COMPLETED | VALID | High confirmed vulnerability | BLOCK hoặc exception có thẩm quyền |
| COMPLETED | PARTIAL | Không có alert | INCOMPLETE cho phần bắt buộc chưa được thử |
| TIMEOUT | PARTIAL | Một finding đáng chú ý | INCOMPLETE + vẫn triage finding |
| FAILED | INVALID | Report không tạo được | INCOMPLETE, không tạo report rỗng |
| COMPLETED | INVALID_TARGET | 0 alerts trên image cũ | INCOMPLETE |
| COMPLETED | AUTH_FAILURE | 0 alerts trên login page | INCOMPLETE cho protected routes |

**PASS là một quyết định policy có điều kiện**, không phải một từ khác của exit code 0.

### 14.2. Fail-closed không nhất thiết là dừng mọi bước

Khi preflight fail, không chạy active DAST. Nhưng job vẫn có thể:

- thu log và metrics an toàn;
- lưu SAST reports đã hợp lệ;
- thông báo owner với reason codes;
- thực hiện cleanup;
- mở issue để sửa hạ tầng/fixture;
- bảo toàn findings đã phát hiện trước timeout.

**Fail-closed về release/security decision** không có nghĩa phải ngăn việc thu diagnostic an toàn hoặc xóa sạch evidence.

### 14.3. Pseudocode đánh giá cuối

```text
required = [build, semgrep, codeql, deployment,
            fixture_preflight, auth_preflight, dast,
            postflight, cleanup]

for result in required:
    if result.missing_or_untrusted:
        emit INCOMPLETE(reason = "REQUIRED_EVIDENCE_MISSING")

if source_commit_mismatch or artifact_digest_mismatch:
    emit INCOMPLETE(reason = "TARGET_IDENTITY_MISMATCH")

if mandatory_sast_coverage_invalid:
    emit INCOMPLETE(reason = "SAST_COVERAGE_INVALID")

if required_dast_targets_not_reached or auth_canary_invalid:
    emit INCOMPLETE(reason = "DAST_COVERAGE_INVALID")

if unapproved_scope_or_action_detected:
    emit BLOCK(reason = "TEST_SCOPE_VIOLATION")

if confirmed_finding_exceeds_release_threshold:
    emit BLOCK(reason = "CONFIRMED_SECURITY_RISK")

if only_approved_timeboxed_exceptions_apply:
    emit APPROVED_EXCEPTION_WITH_TRACE

emit PASS_WITH_MEASURED_SCOPE
```

Đây là **mô tả chính sách minh họa**, không phải code có thể chạy nguyên văn. Trong implementation thật, không chỉ emit nhiều quyết định rồi lấy quyết định cuối cùng; cần **một bộ tổng hợp có thứ tự ưu tiên**, ví dụ scope violation/confirmed risk > incomplete mandatory checks > approved exceptions > valid pass. Kết quả cuối cùng phải giữ **tất cả reason codes**, không được ghi đè một BLOCK bằng PASS.

### 14.4. Tránh ghép report từ các run khác nhau

Một hệ thống dashboard có thể vô tình đọc “report Semgrep mới nhất” và “report ZAP mới nhất” mà hai report đến từ hai commits. Cần khớp **run ID, source commit, image digest và environment**; không query `latest` một cách mơ hồ.

Nếu scanner A hoàn thành nhưng scanner B bị cancel:

- kết quả A vẫn là evidence hợp lệ cho revision đó;
- toàn bộ gate của release cần B (nếu policy quy định) là **INCOMPLETE**;
- không thay B bằng một report cũ cùng tên project.

### 14.5. Quy trình risk acceptance riêng

Một lỗi bảo mật được xác nhận nhưng chưa thể sửa có thể được xét **exception** với risk owner, approver, phạm vi, artifact/build, controls bù, thời hạn và kế hoạch remediation. Việc này **khác** một scanner missing evidence, false positive hoặc fixture setup failure.

Không cho phép một PR tự điền `accepted: true` rồi release. Approval phải đến từ workflow tin cậy, có review và expiry; nếu risk condition vượt scope, exception không còn áp dụng.

### 14.6. Không nhầm một method không áp dụng với scan thất bại

Một background worker không có HTTP ingress có thể có **DAST HTTP NOT_APPLICABLE có căn cứ**, thay bằng SAST và integration/contract tests cho queue/file/SQL. Ngược lại, web API có HTTP ingress nhưng ZAP chưa auth được phải là **NOT_TESTED/INCOMPLETE**, không phải N/A.

N/A cần **phạm vi asset, lý do và người xác minh**, không dùng để làm giảm mẫu số coverage khi gặp case khó.

## 15. Quan sát vận hành và tối ưu thời gian không làm giảm bảo đảm

### 15.1. Đo critical path thay vì chỉ tổng thời gian

Pipeline có thể mất:

```text
Checkout           1 minute
Semgrep            4 minutes (parallel with build)
Build              8 minutes
CodeQL             7 minutes (after/supported by build)
Deploy             5 minutes
Health + fixture   4 minutes
Auth preflight     2 minutes
DAST               12 minutes
Postflight/cleanup 3 minutes
Gate               1 minute
```

Đây là số giả định. Không cộng mọi thời gian rồi coi đó là duration nếu có branches song song. Hãy đo **critical path** từ DAG, queue wait, external services và p95/p99 runtime; tìm xem build, deploy, auth setup hay DAST mới thật sự chi phối.

### 15.2. Những tối ưu hóa thường an toàn hơn

| Tối ưu | Lợi ích | Điều kiện không được vi phạm |
| --- | --- | --- |
| Cache dependencies theo lockfile/trust | Giảm build time | Cache provenance, không cross-PR secret leak |
| Chạy Semgrep song song build | Tăng tốc feedback | Cùng commit và config pinned |
| Tái sử dụng compiled outputs cho CodeQL khi hỗ trợ | Giảm thao tác dư | Extraction/database completeness |
| Dùng ephemeral environment templates | Giảm provision time | Đúng image digest và data isolation |
| Seed fixtures incremental/idempotent | Giảm setup time | State/oracle phải được xác minh |
| Targeted DAST cho PR, broader suite định kỳ | Feedback nhanh | Risk-based coverage plan, mandatory paths không bị bỏ |
| Test sharding trên environments riêng | Tăng thông lượng | Rate/fixture isolation và aggregation |
| Giới hạn passive/active scan window | Kiểm soát tải | Báo rõ phần chưa thử, không giả full coverage |
| Skip scan khi asset thật sự không thay đổi | Tiết kiệm compute | Xác minh dependency/route/config changes và policy |

**Không được tối ưu bằng cách xóa bước auth canary, bỏ seed hoặc dùng scan report từ build khác.** Giảm độ trễ phải giữ được điều kiện gắn kết bằng chứng.

### 15.3. Triage noise cũng là chi phí

Một pipeline nhanh nhưng tạo hàng trăm false positives có thể làm chậm developer hơn pipeline quét lâu hơn nhưng cho tín hiệu tốt. Đo:

- thời gian đến first actionable finding;
- reviewer-confirmed true/false positives theo rule;
- duplicate findings và time-to-triage;
- số lần rerun vì lỗi setup;
- số lần bị chặn bởi flaky gate;
- độ tin cậy của coverage và scanner completion;
- chi phí runner, staging, network và evidence storage.

Không thưởng cho việc **suppress toàn rule** để dashboard xanh. Tối ưu đúng là sửa rule/model, tăng chất lượng fixtures và giữ raw evidence + quyết định reviewer.

### 15.4. Các chỉ số cần theo dõi theo thời gian

| Chỉ số | Mẫu số/nguồn | Ý nghĩa |
| --- | --- | --- |
| Build reproducibility | Cùng input tạo artifact digest phù hợp | Độ tin cậy source→artifact |
| Deploy identity mismatch | Số run sai digest / tổng run | Nguy cơ quét nhầm build |
| Valid SAST rate | SAST runs parse/extract đầy đủ / expected runs | Chất lượng setup Semgrep/CodeQL |
| Valid DAST preflight rate | PASS preflights / scheduled DAST runs | Chất lượng fixture/auth/deploy |
| Planned target coverage | Valid checks / planned target units | Độ bao phủ có mẫu số |
| Flaky preflight | Retry/fail do setup / runs | Rào cản vận hành |
| 429/5xx during scan | Cùng baseline và scan window | Tác động DAST lên app |
| Cleanup success/orphans | Run-owned resources reconciled | Rủi ro dữ liệu/chi phí |
| Median/p95 critical path | CI telemetry theo loại workflow | Hiệu năng thật |
| Confirmed findings & fix verification | Reviewer/test evidence | Giá trị bảo mật |

Mọi chỉ số cần **phân biệt scope/phiên bản**. Một tỷ lệ DAST pass tăng vì bỏ đi toàn bộ protected targets là **regression về quality**, không phải thành công.

### 15.5. Chi phí và capacity của staging

Nếu nhóm có 30 PR/ngày, mỗi DAST chiếm một môi trường 20 phút với 2 vCPU, số **vCPU-minutes theo giả định**:

\[
30 \times 20 \times 2 = 1200 \text{ vCPU-minutes/ngày}.
\]

Đây chỉ là phép tính công suất lý thuyết, chưa gồm queue, DB/cache, registry, storage, idle capacity hay retries. Nếu shared staging, số CPU có thể thấp hơn nhưng **chi phí coordination, collisions và false test outcomes** cao hơn.

Một tối ưu được chấp nhận cần so **TCO + risk + validity**, không chỉ giá thuê runner hoặc thời gian quét.

### 15.6. Chọn trigger theo độ thay đổi

Ví dụ:

- **Mỗi PR:** Semgrep, unit/security tests và SAST/code checks phù hợp, không cần active DAST cho mọi thay đổi docs-only nếu policy cho phép.
- **Khi merge/deploy staging:** CodeQL/full SAST và DAST authenticated regression theo build đã verify.
- **Lịch định kỳ:** broader coverage trên staging có test fixtures và scope được duyệt, có thể test các routes ít thay đổi.
- **Sau nâng scanner/rules/infra/SSO:** golden corpus, preflight regression, auth/fixture check và shadow scan.
- **Sau security fix:** retest đúng commit/image và giữ negative/positive controls.

Đây là một **chiến lược minh họa**, không phải lịch tối ưu cho mọi tổ chức. Đừng dùng một scheduler chạy hằng đêm trên staging sai build để thay kiểm tra bắt buộc trước release.

## 16. Tình huống xuyên suốt: một release của orders-api

### 16.1. Bối cảnh lab

Một đội giả định vận hành:

| Thành phần | Công nghệ | Trách nhiệm |
| --- | --- | --- |
| `orders-api` | Spring Boot, PostgreSQL | REST APIs, object-level authorization |
| `admin-web` | TypeScript SPA | UI quản trị test |
| `report-worker` | Background queue consumer | Tạo báo cáo, không có HTTP ingress trực tiếp |
| CI runner | Linux test runner | Build, Semgrep, CodeQL, reports |
| Staging | Ephemeral namespace per run | Deploy artifact và DB riêng |
| ZAP runner | Mạng được cho phép truy cập staging | Passive + targeted active theo policy |

Kế hoạch giả định gồm **12 mục tiêu DAST** theo role/route/fixture, hai test users Alice/Bob và dataset A/B. SAST dùng Semgrep rules và CodeQL queries được pin; DAST cần một image digest xác minh tại gateway.

### 16.2. Run A: build thành công nhưng deployment không hội tụ

```text
Run: CI-A
Source commit: C-A
Build artifact: D-A
Semgrep: COMPLETED/VALID
CodeQL: COMPLETED/VALID, all planned Java modules extracted
Deploy desired: D-A
Deploy observed: D-OLD on one serving replica
Health: HTTP 200
Fixture: not started
DAST: not started
Gate: INCOMPLETE — TARGET_BUILD_MISMATCH
```

**Quyết định đúng:** không chạy DAST vì một số request có thể vào image cũ. Kiểm tra rollout/gateway, xác minh tất cả serving replicas, rồi tiếp tục nếu cùng run vẫn hợp lệ hoặc rerun từ đầu nếu deployment context đã thay đổi. Kết quả Semgrep/CodeQL hợp lệ vẫn được giữ để triage, nhưng không chứng nhận toàn bộ release.

### 16.3. Run B: build đúng nhưng seed không hợp lệ

Sau khi sửa rollout:

```text
Run: CI-B
Source commit: C-B
Build/deploy digest: D-B (matched)
Health: PASS
Seed script exit: 0
Dataset expected: ORDER-A-B and ORDER-B-B
Application GET /api/orders/ORDER-A-B: 404
Auth Alice: 200 with correct role/tenant
DAST: not started
Gate: INCOMPLETE — FIXTURE_INVALID
```

Seed exit 0 có thể nghĩa là **insert đã được lên lịch** chứ chưa thấy trong read replica, hoặc ID/schema sai. Kiểm tra transaction commit, migration version, propagation và visibility qua API; không chấp nhận 404 là negative authorization control. Với dữ liệu giả, có thể seed lại idempotently nếu đã xác minh không tạo orphan/duplicate.

### 16.4. Run C: auth canary sai role

Dataset đã sẵn sàng, nhưng môi trường test identity service trả cookie của guest thay vì Alice:

```text
POST test-login: response indicates success
GET /api/me: 200 application/json, role=guest
Expected: role=customer, tenant=A
GET /api/orders/ORDER-A: 302 /login
DAST protected targets: NO-GO
```

Không kết luận scanner phát hiện “không có lỗi access control”. Đây là **AUTH_CONTEXT_INVALID**. Sửa test user provisioning, cookie/session handling hoặc SSO config, canary lại rồi mới chạy protected tests.

### 16.5. Run D: tất cả preflight hợp lệ, DAST có finding

```text
Run: CI-D
Commit: C-D
Artifact expected/observed: D-D / D-D
SAST validity: VALID (Semgrep + CodeQL)
Health: PASS
Fixture: VALID (dataset F-D)
Auth: PASS (Alice/A and Bob/B)
Planned DAST targets: 12
Validated target checks: 12
Execution: COMPLETED
Postflight health: PASS
Cleanup: VERIFIED
ZAP raw findings: 1 candidate authorization anomaly
Reviewer triage: NEEDS_REVIEW
Gate: according to policy (e.g., WARN/BLOCK until disposition)
```

Đây mới là run đủ điều kiện để **xem xét security result**. Tuy nhiên “candidate anomaly” chưa tự là confirmed vulnerability; reviewer cần đối chiếu role/tenant, ownership fixture, response evidence và business contract. Nếu confirmed, sửa code rồi retest đúng build fix. Nếu false positive, lưu lý do và evidence thay vì xóa raw alert.

### 16.6. Run E: thành công nhưng cleanup thất bại

Một active test hoàn thành, positive/negative controls đều có dữ liệu hợp lệ, nhưng job cleanup không xóa được tenant test vì DB khóa:

```text
DAST execution: COMPLETED
DAST validity: VALID
Finding status: reviewed
Cleanup: FAILED
Orphan dataset: F-E
TTL sweeper: scheduled / unconfirmed
Final run: OPERATIONAL_INCOMPLETE or BLOCK per policy
```

Không xóa kết quả DAST đã có, nhưng cũng không phát hành một **run-wide PASS** nếu chính sách yêu cầu cleanup; để owner xử lý orphan và kiểm chứng TTL sweeper. Nếu môi trường có thể cô lập hoàn toàn và auto-expire, policy có thể phân loại khác, nhưng phải ghi biện pháp kiểm soát và bằng chứng thực.

### 16.7. Rút ra điều gì từ năm run?

| Run | Điểm chặn | Có được dùng “0 alerts” làm bằng chứng an toàn? | Hành động |
| --- | --- | --- | --- |
| A | Sai artifact runtime | Không | Xác minh rollout/gateway |
| B | Fixture chưa nhìn thấy | Không | Fix seed/read-after-commit |
| C | Sai auth context | Không | Re-auth/canary, rerun |
| D | Preflight đạt | Trong phạm vi đúng, sau triage | Review findings và decision |
| E | Cleanup chưa hoàn tất | Findings vẫn có giá trị; gate tổng theo policy | Reconcile/cleanup và giữ evidence |

Vấn đề vận hành được ghi thành **reason codes có thể hành động**, không biến mọi lỗi thành “DAST failed” chung chung.

### 16.8. Áp dụng với report-worker không có HTTP

Với `report-worker`, HTTP DAST trực tiếp có thể không áp dụng. Nhưng còn:

- Semgrep/CodeQL source analysis cho SQL/file/command sinks;
- integration tests với queue messages giả và path constraints;
- kiểm tra quyền giữa worker và DB/storage;
- kiểm tra output encoding/escape trong báo cáo;
- kiểm tra side effects và data retention.

Ghi **HTTP_DAST_NOT_APPLICABLE** có giải thích về kiến trúc, không coi worker là “an toàn” chỉ vì không có URL để ZAP gọi.

## 17. Secrets, quyền CI và an toàn bằng chứng qua nhiều job

### 17.1. Quyền truy cập phải bám theo bước

| Job | Quyền cần | Quyền không nên có |
| --- | --- | --- |
| PR SAST | Read checkout, config/rules đã review | Production deploy/signing secrets |
| Trusted build | Build registry write theo scope | Test-user token ngoài nhu cầu |
| Deploy staging | Permission vào namespace/run cụ thể | Quyền cluster-wide không cần thiết |
| Seed fixtures | DB sandbox access theo run/tenant | Production DB write hoặc delete-all |
| Auth setup | Tạo test identities/session ngắn hạn | Credential người dùng thật |
| ZAP DAST | HTTP allowlist target, restricted report upload | Open proxy ra Internet, admin secrets |
| Cleanup | Chỉ xóa run-owned resources | Xóa toàn namespace shared không theo owner |
| Policy gate | Read trusted reports/approvals, publish decision | Quyền sửa findings/raw history |

Không để một PR tùy ý sửa scan plan để trỏ sang host khác rồi chạy bằng token có egress rộng. Chính sách scope, quyền runner và approval phải do **trusted boundary** cưỡng chế, không chỉ do một biến môi trường do PR khai.

### 17.2. Truyền identity không truyền secret qua artifacts

Output của job có thể chứa:

```text
run_id: CI-104
environment_ref: orders-ci-104
artifact_digest: sha256:<verified>
dataset_ref: ci-104-orders-a-b
auth_identity_ref: alice-ci-104
```

Không truyền raw password, bearer token, session cookie hoặc private key qua logs/job outputs có quyền đọc rộng. Tốt hơn dùng **secret manager** có short-lived credentials, workload identity/OIDC khi phù hợp, tách quyền theo environment và rotate/revoke sau run.

### 17.3. Raw scanner output có thể chứa secrets

Semgrep/CodeQL findings có thể chứa code snippets/paths; ZAP History và báo cáo có thể chứa Authorization headers, cookies, PII, GraphQL variables hoặc lỗi ứng dụng trả về secret. Bởi vậy:

- raw reports vào **restricted evidence store**;
- PR comment/dashboard dùng **sanitized derived summary**;
- lưu provenance/raw digest và link truy vết có RBAC;
- kiểm tra redaction trên query, path, headers, body, redirect Location và nested JSON;
- có retention/TTL và quy trình ứng phó lộ data;
- không upload secrets qua artifacts để “dễ debug” khi job fail.

Một report đã loại Authorization header nhưng vẫn có access token trong query string **chưa được redact đầy đủ**.

### 17.4. Scan policy và approval cũng cần integrity

Không chỉ scanner binary mà **scan config/rules/targets/quality thresholds** có thể bị thao túng. Vì vậy:

1. Pin scanner, rulepacks và action/plugins theo khả năng/tổ chức.
2. Review thay đổi scope, exclusions và gate logic như thay đổi bảo mật.
3. Không cho untrusted PR tự tắt DAST hoặc đặt severity threshold thấp.
4. Lưu policy version/digest trong manifest.
5. Kiểm thử negative gate: thiếu report, lỗi parser, fixture sai phải tạo INCOMPLETE/BLOCK.
6. Giữ approval ở workflow có xác thực; không tự khai field `approved` trong source.

### 17.5. Ranh giới egress của ZAP và test identities

DAST nên bị giới hạn ở approved host/port/protocol từ **network layer** khi có thể; Context của ZAP là một lớp cấu hình quan trọng nhưng không thay firewall/network allowlist. Hạn chế scan worker gửi request sang IdP/CDN ngoài quyền. Với OAuth/SSO test, chỉ quan sát luồng đăng nhập cần thiết theo permission, không active-test identity provider của bên thứ ba.

### 17.6. Quy trình phát hiện leakage trong một run

Nếu scan vô tình đưa token/PII vào raw report hoặc chia sẻ ngoài quyền:

- dừng chia sẻ/publication, thu hồi quyền link ngay;
- xác định loại dữ liệu, phạm vi truy cập và lưu giữ;
- rotate/revoke test tokens theo policy;
- báo người chịu trách nhiệm security/privacy;
- xử lý artifacts/cache/backups theo retention/incident procedure;
- cập nhật redaction fixture, dashboard và quyền job.

Không công bố raw evidence chứa secret chỉ để chứng minh đã phát hiện sự cố. Có thể dùng sanitized evidence và restricted incident reference.

## 18. Runbook vận hành và xử lý sự cố theo đúng dependency

### 18.1. Trước khi bắt đầu một run

**Checklist trách nhiệm của release/test owner:**

1. Xác định **source commit, pipeline version, loại run** (PR, release candidate, nightly, hotfix).
2. Xác định artifact/registry trust và quyền deploy staging.
3. Chọn environment strategy: ephemeral namespace hoặc shared staging có lease.
4. Chọn dataset schema/version, owners, seed scripts, fixture cleanup method.
5. Xác minh test identity provider, roles/tenants và token lifecycle.
6. Lấy approved scope/action matrix và scan mode từ nguồn tin cậy.
7. Ghi Semgrep/CodeQL/ZAP engine, rules/query packs/add-ons, config digest.
8. Đặt timeout/retry/stop policy, artifact retention, owner khi cleanup fail.
9. Ghi planned target matrix và mandatory coverage.
10. Kiểm tra quyền network, CI secrets và nơi lưu raw report.

Nếu một input bắt buộc chưa có, đổi sang **NEEDS_SETUP** với người xử lý rõ; không để pipeline tự suy các giá trị từ một môi trường chung mà không có provenance.

### 18.2. Trong run: bám theo dấu vết từ đầu đến cuối

Một log có cấu trúc nên ghi:

```text
[source]    commit, lockfile/config refs
[build]     build ID, artifact digest, provenance, test summary
[sast]      engine + ruleset/query pack, analysis validity, raw refs
[deploy]    environment lease, expected and observed digests, replicas
[health]    readiness + downstream health + time window
[fixtures] dataset ID, schema version, read-after-commit evidence
[auth]      test identity, role, tenant, positive canary result
[dast]      tool/profile, scope, planned/observed/valid checks, raw refs
[post]      health, data consistency, side effects
[cleanup]   deleted/reconciled resource refs and remaining orphans
[gate]      final decision and all reason codes
```

Không ghi auth token/cookie/DB password vào log. Những mục trên có thể là các **references và trạng thái đã được làm sạch**; raw nằm trong restricted store.

### 18.3. Triage theo “dependency đầu tiên sai”

Khi DAST báo 0 alerts hoặc nhiều 4xx/5xx, điều tra theo thứ tự:

```mermaid
flowchart TD
    A["DAST outcome unexpected"] --> B{"Same commit and artifact digest?"}
    B -->|"No"| C["Fix deployment identity; do not interpret DAST"]
    B -->|"Yes"| D{"Target/health stable?"}
    D -->|"No"| E["Stop; inspect deployment/downstream health"]
    D -->|"Yes"| F{"Fixture committed and visible?"}
    F -->|"No"| G["Repair seed/schema/replication"]
    F -->|"Yes"| H{"Auth/role/tenant canary valid?"}
    H -->|"No"| I["Repair test identity/session"]
    H -->|"Yes"| J{"Scope and route/method checks valid?"}
    J -->|"No"| K["Fix scan plan / mark coverage gap"]
    J -->|"Yes"| L["Review findings, false positives and detector limits"]
```

Đây không phải lời khuyên bỏ qua mọi finding khi có operational error. Nếu một finding nghiêm trọng đã xuất hiện trước khi run bị abort, **giữ và triage evidence đó**; đồng thời ghi phần coverage không hoàn thành.

### 18.4. Ma trận người sở hữu lỗi

| Reason code | Owner chính gợi ý | Tài liệu/bằng chứng |
| --- | --- | --- |
| BUILD_ARTIFACT_MISSING | Build/platform owner | Artifact store, build logs |
| SAST_PARSER_INVALID | Security tooling + app owner | Rule/config, parse errors, file manifest |
| CODEQL_EXTRACTION_INCOMPLETE | App build + security tooling | Extraction summary, module list |
| TARGET_BUILD_MISMATCH | Deploy/platform owner | Workload/gateway digest |
| TARGET_UNHEALTHY | App/SRE owner | Readiness, error metrics, dependencies |
| FIXTURE_INVALID | Test-data/app owner | Seed transaction, fixture contract |
| AUTH_FAILURE | Identity/test automation owner | Canary, session logs |
| SCAN_SCOPE_VIOLATION | Security/test owner | Approved target matrix, network logs |
| DAST_COVERAGE_INCOMPLETE | Security/test owner + app owner | Planned target matrix, request evidence |
| EVIDENCE_MISSING | CI/tooling owner | Raw artefacts, storage ACL, process exit |
| CLEANUP_FAILED | Environment/test-data owner | Orphan resources, reconciliation |

Không dùng bảng để đẩy trách nhiệm cho một người không có quyền sửa. Mỗi code cần **một accountable owner** theo cơ cấu tổ chức và kênh escalation nếu liên quan nhiều nhóm.

### 18.5. Sau run: đánh giá hai kết quả riêng

**Kết quả bảo mật:** những vulnerability hypotheses nào được phát hiện, đã xác minh, còn chưa thử, hoặc được miễn theo policy?

**Kết quả vận hành:** run có reproducible không, có tuân scope/đúng build, app healthy không, fixtures/credentials đã dọn chưa, chi phí/thời gian có chấp nhận được không?

Một finding thật vẫn cần sửa dù cleanup đã thất bại; một DAST report sạch vẫn không được PASS nếu nó đến từ build sai. Hai nhóm kết quả cùng quan trọng nhưng **không thay thế nhau**.

### 18.6. Phương án khôi phục khi một dependency hỏng

| Hỏng ở bước | Cách tiếp tục an toàn |
| --- | --- |
| Registry tạm lỗi trước build | Retry bounded, xác minh digest |
| CodeQL extractor lỗi | Giữ Semgrep result; đánh dấu SAST required coverage incomplete |
| Deploy rollout treo | Stop preflight, rollout/rollback và kiểm chứng lại |
| Fixture seed dở | Reconcile/delete run-owned data, seed lại idempotently |
| Auth service lỗi | Không quét protected routes; test auth sau khi khôi phục |
| ZAP runner chết | Ghi TIMEOUT/FAILED; stop remote scan, cleanup + TTL |
| Report parser lỗi | Giữ raw; sửa adapter, không mặc định zero findings |
| Cleanup job bị kill | Watchdog/TTL và owner xử lý orphan |
| Policy gate unavailable | Không auto-promote; lưu trạng thái PENDING/INCOMPLETE |

Tách **phục hồi kỹ thuật** với **risk acceptance**. Một ngoại lệ do hạ tầng unavailable có thời hạn không biến security risk thành false positive.

### 18.7. Kiểm thử chính pipeline bằng fault injection trong lab

Để xác minh các contracts thật sự hoạt động, hãy chủ động tạo lỗi **chỉ trong lab được phép**:

- sai image digest ở một replica;
- tạm thiếu ORDER-A fixture;
- auth canary trả role/tenant không đúng;
- ruleset Semgrep thiếu file hoặc config parse lỗi;
- CodeQL database bỏ một module test;
- ZAP report không được tạo;
- job cleanup bị fail nhưng TTL sweeper còn hoạt động;
- một target path nằm ngoài approved scope.

Mỗi ca cần có expected **reason code và gate decision**, không chỉ “job failed”. Sau test, khôi phục environment và xác minh không còn side effects.

### 18.8. Diễn đạt hạn chế của bằng chứng trong báo cáo

Một mẫu kết luận đúng:

> “SAST đã hoàn thành hợp lệ trên commit C với rule/query packs P; DAST thử 11/16 planned targets của image D. Năm targets chưa hợp lệ do auth và fixture; run có trạng thái PARTIAL/INCOMPLETE và không chứng minh các route chưa được kiểm tra là an toàn.”

Một mẫu sai:

> “Build xanh; ZAP 0 alerts; toàn hệ thống không có lỗi bảo mật.”

**Tường minh về giới hạn** cho phép nhóm lựa chọn bước tiếp theo chính xác hơn: fix runner, seed data, auth, re-run hoặc triage finding.

## 19. Bài tập tình huống có đáp án tham khảo

Tất cả bài tập dùng **hệ thống/fixtures giả định trong lab có quyền**. Với mỗi câu, hãy xác định **dependency nào chưa đạt, trạng thái cần báo, hành động an toàn và bằng chứng để đóng vấn đề**. Không cần gửi payload vào hệ thống thật.

### Bài 1 — Build B, gateway còn phục vụ A

CI build image B thành công; deploy job trả SUCCESS. Một replica phía gateway vẫn phục vụ image A, nhưng ZAP bắt đầu và report 0 alerts.

**Đáp án:** **TARGET_BUILD_MISMATCH/INCOMPLETE**. Kiểm tra observed digests của toàn bộ serving replicas/gateway, chờ hội tụ hoặc rollback theo policy, rồi mới quét. Không dùng HTTP 200 hay deploy exit 0 để chứng minh đã kiểm tra B.

### Bài 2 — Semgrep 0 findings nhưng ignore cả thư mục security

Semgrep trả JSON với không có alerts, nhưng config mới loại thư mục chứa authentication middleware. Build và DAST đều chạy bình thường.

**Đáp án:** SAST **COVERAGE_INCOMPLETE**. Review diff config/rules, xác minh file manifest và rerun trên source đầy đủ. Findings thiếu không tương đương false negatives đã xác minh hoặc code an toàn. Final gate theo policy phải yêu cầu SAST coverage hợp lệ.

### Bài 3 — CodeQL chỉ extract 2/4 Java modules

CI build tất cả Java modules, nhưng CodeQL database chỉ có hai module vì build extraction setup lỗi.

**Đáp án:** **CODEQL_EXTRACTION_INCOMPLETE** dù build thành công. Kiểm tra CodeQL build mode, runner, dependencies, generated code và extraction logs; chạy lại query sau khi đảm bảo đủ modules. Không lấy SARIF rỗng của database thiếu để kết luận an toàn.

### Bài 4 — Seed exit code 0, API trả 404

Job seed báo SUCCESS. Alice gọi GET ORDER-A trả 404; Bob gọi ORDER-A cũng trả 404. Người kiểm thử muốn đánh dấu BOLA PASS.

**Đáp án:** **FIXTURE_INVALID**. Chưa có positive control chứng minh ORDER-A tồn tại và thuộc Alice. Kiểm tra transaction, replica visibility, schema/version và ID, seed/reconcile lại. Không dùng hai kết quả 404 làm kiểm chứng phân quyền.

### Bài 5 — Session hết hạn giữa quét ZAP

Auth canary PASS lúc đầu, 6/20 targets sau đó 302 tới login; ZAP báo 0 alerts.

**Đáp án:** DAST **PARTIAL/AUTH_COVERAGE_INCOMPLETE**. Phân biệt targets đã thật sự hợp lệ với targets redirect, reset session qua cơ chế được phép, kiểm tra canary giữa các nhóm và rerun phần thiếu. Không ghi full PASS.

### Bài 6 — Hai PR cùng seed một tenant

PR-A và PR-B cùng dùng tenant TEST, cùng ID ORDER-1. Job A xóa fixture khi B đang kiểm tra.

**Đáp án:** **DATA_ISOLATION_FAILURE**. Cần DB/tenant/ID riêng theo run hoặc lock/lease bao phủ dữ liệu, test users và cleanup. Seed idempotent, cleanup theo run ID; sau đó chạy lại trên state sạch. Không sửa bằng cách tự tăng retries active scan.

### Bài 7 — Active ZAP bị 429 rồi auto-retry

Runner liên tục retry active plan sau 429 và khiến queue lag tăng, mặc dù app health cảnh báo suy giảm.

**Đáp án:** kích hoạt **stop/slowdown policy**, ghi PARTIAL và health impact. Không tăng concurrency hoặc retry mù quáng; kiểm tra tác động và fixture state, reset theo quyền trước khi lập scan window mới.

### Bài 8 — Scanner time out nhưng có một finding thật

ZAP active job bị timeout sau 4/15 targets. Raw partial report chứa bằng chứng có khả năng lộ dữ liệu cross-tenant.

**Đáp án:** execution **TIMEOUT**, validity **PARTIAL**, gate **INCOMPLETE** cho mục bắt buộc chưa thử. Nhưng vẫn **giữ và triage finding đã xuất hiện**, không vứt report hoặc gọi 0 findings. Dừng traffic, cleanup, bổ sung kiểm tra phần còn thiếu sau khi khôi phục.

### Bài 9 — Final gate bị skip vì job DAST fail

CI platform mặc định skip downstream job khi dependency thất bại. Không có job gate chạy để ghi lý do; dashboard chỉ hiện một số job xanh.

**Đáp án:** thiết kế gate/collector dùng điều kiện phù hợp nền tảng để **đọc outcome cả job fail/skip/cancelled**, rồi kết luận INCOMPLETE hoặc BLOCK. Không coi gate SKIPPED như PASS. Kiểm thử điều kiện job bằng một failure injection trong lab.

### Bài 10 — Cleanup phải đợi gate, gate đợi cleanup

Một pipeline khai báo `cleanup → gate` và `gate → cleanup`. CI không thể lập DAG.

**Đáp án:** phá chu trình. Cho cleanup phụ thuộc **runtime jobs/outcomes**, còn final gate phụ thuộc cleanup outcome khi policy yêu cầu; dùng independent TTL sweeper cho orphan resource. Không bắt cleanup chờ release approval.

### Bài 11 — Dùng report Semgrep cũ cho commit mới

Dashboard dùng Semgrep report commit C1 và ZAP report của image build từ C2.

**Đáp án:** EVIDENCE_PROVENANCE_MISMATCH. Khớp run ID, source SHA và digest; không tổng hợp reports khác revision. Quét lại phần còn thiếu trước khi quyết định release.

### Bài 12 — Retry seed tạo thêm đơn hàng mỗi lần

Mỗi lần mạng lỗi, script tạo ORDER-A mới với ID khác; sau ba retries, app có ba objects còn test chỉ đọc một.

**Đáp án:** seed **không idempotent**. Dùng run-scoped deterministic keys hoặc ledger, kiểm tra partial transaction và reconciliation, sau đó dọn đúng dữ liệu thuộc run. Không xóa toàn bộ DB staging hoặc tiếp tục test trên fixture không rõ ownership.

### Bài 13 — Build cache của PR không tin cậy dùng trong release

Một untrusted PR có thể thay cache của trusted build. Release job dùng cache mà không kiểm tra provenance.

**Đáp án:** rủi ro **cache poisoning/supply chain**. Tách trust boundary, quyền cache read/write và kiểm chứng toolchain/artifact provenance. SAST PASS không bù được một đường build không đáng tin.

### Bài 14 — Job auth nhận 200 nhưng sai tenant

GET `/api/me` trả 200 JSON, nhưng principal thuộc tenant B trong khi plan cần Alice/A. ZAP vẫn có thể gửi request.

**Đáp án:** **AUTH_CONTEXT_INVALID**. Kiểm tra subject/role/tenant, không chỉ status/schema; re-auth với identity được phép, canary lại rồi mới chạy protected targets. Không dùng response 403/404 ngẫu nhiên làm negative authorization PASS.

### Bài 15 — No alerts nhưng report parser crash

Tool tạo raw JSON với findings, nhưng adapter chuyển sang dashboard crash; một đoạn fallback tạo object với mảng findings rỗng và policy PASS.

**Đáp án:** **EVIDENCE_VALIDATION_FAILED/INCOMPLETE**. Giữ raw report, original exit/status và diagnostics, sửa schema mapping, test adapter contract. Không thay lỗi parse thành “0 findings”.

### Bài 16 — Giảm thời gian bằng cách bỏ mọi auth canary

Team đo auth canary tốn ba phút nên đề xuất bỏ để giảm p95 pipeline. ZAP chạy nhanh hơn nhưng protected routes thường trả login.

**Đáp án:** tối ưu sai vì mất **test validity**. Xem lại cách provision test identities, refresh tokens hợp lệ và loại trừ bước thừa; vẫn phải xác minh đúng subject/role/tenant với tần suất theo rủi ro và session lifecycle. Không dùng latency làm lý do bỏ một hard gate.

### Bài 17 — DAST worker gửi request ngoài scope

Một CI input do PR thay đổi target từ staging sang host bên thứ ba. Context ZAP chưa cấm toàn bộ egress.

**Đáp án:** **SCOPE_VIOLATION/BLOCK**. Dừng, điều tra và báo owner; dùng **trusted target allowlist ở CI và network** và không cho untrusted PR override scan plan/credentials. Scope UI một mình không thay permission/network restriction.

### Bài 18 — Báo cáo 100% coverage từ 2.000 requests

ZAP gửi 2.000 requests tới homepage và asset public. Plan có 14 protected route/role targets nhưng chỉ ba đạt positive controls.

**Đáp án:** mẫu số đúng là **planned target units**, trong ví dụ có 3/14 valid preconditions (nếu cả ba được test theo plan), không phải 2.000 requests. Mười một targets còn lại PARTIAL/NOT_TESTED/INCOMPLETE theo nguyên nhân; không diễn giải 3/14 thành “21% an toàn”.

### Bài 19 — Runner bị kill trước cleanup

DAST runner chết cưỡng bức và không thực hiện `finally`. Test data và token tạm vẫn tồn tại, môi trường không có owner.

**Đáp án:** cần **control-plane cancellation status**, TTL sweeper/watchdog và resource ledger run-owned. Thu hồi tokens/cleanup đúng scope, ghi orphan status và owner; không tuyên bố đã cleanup chỉ vì pipeline có handler `finally`.

### Bài 20 — Thiết kế DAG cho một service lab

Chọn một service lab có quyền quản lý. Lập thiết kế và điền:

```text
Service, owner, source repository and commit identity:
Build toolchain, dependency locks and artifact digest:
Semgrep ruleset/source coverage requirements:
CodeQL extraction/database and expected modules:
Deployment environment, gateway and observed image:
Health/readiness/DB migration preflight:
Dataset schema, seed/commit/read oracle, run ownership:
Roles/tenants, auth canary and positive/negative fixtures:
DAST approved target/method/action matrix:
Scan mode, rate/concurrency/time/stop limits:
Job dependencies and safe parallel branches:
Retry/timeout/cancellation behavior per job:
Cleanup, TTL sweeper and orphan owner:
Raw evidence, data handling and retention:
Gate statuses and reason precedence:
Three fault-injection cases with expected decisions:
Critical path, cost and ongoing metrics:
```

**Tiêu chí đạt:** reviewer độc lập có thể giải thích **vì sao scan A đã kiểm tra đúng build B với dữ liệu C**, điều gì xảy ra nếu một precondition thất bại và vì sao kết quả cuối là PASS, WARN, BLOCK hay INCOMPLETE. Không cần quyền production hoặc active scanning ngoài phạm vi để hoàn thành bài.

## 20. Checklist quản lý phụ thuộc build–deploy–data–scan

### A. Source và build

- [ ] Pipeline đã ghi source commit đầy đủ, không chỉ branch hoặc tag có thể đổi?
- [ ] Toolchain/lockfiles/dependency inputs của build được quản lý và kiểm chứng?
- [ ] Artifact tạo ra có immutable digest và reference có thể truy xuất?
- [ ] Build cache không cho untrusted PR ghi đè nguồn của trusted release?
- [ ] Build/report manifest ghi CI run, version và pipeline/config revision?
- [ ] Không nhúng production credentials hoặc signing keys vào artifact/PR runner?
- [ ] SAST được chạy trên đúng source revision của artifact sẽ triển khai?

### B. Semgrep và CodeQL

- [ ] Semgrep engine/config/ruleset đã được pin hoặc ghi version thực?
- [ ] Rules và target files đã load; exclusions được review?
- [ ] Lỗi parser/file skipped được phản ánh là coverage gap?
- [ ] CodeQL database/extraction đã có đầy đủ expected modules/source roots?
- [ ] Build mode của CodeQL phù hợp với Java/Kotlin hoặc stack được quét?
- [ ] Query packs và report formats có provenance và contract tests?
- [ ] False positives, suppressions và accepted risks có lý do/owner/expiry?
- [ ] SARIF/JSON raw được giữ riêng khỏi quyết định triage?
- [ ] SAST failure không bị thay bằng report rỗng hoặc “0 findings”?

### C. Deployment và môi trường

- [ ] Môi trường DAST là staging/lab được phép, không trỏ ngoài scope?
- [ ] Deployment đã hội tụ, expected digest trùng observed serving digest?
- [ ] Load balancer/gateway không route traffic vào image cũ?
- [ ] Không có rollout song song đang ghi đè cùng environment?
- [ ] Health/readiness kiểm tra cả downstream dependencies cần cho test?
- [ ] DB migration/schema tương thích với build và fixture?
- [ ] Network path từ vị trí ZAP runner tới target đã được kiểm chứng?
- [ ] Môi trường dùng chung có lock/lease/fencing hoặc isolation thực?

### D. Fixture, state và identities

- [ ] Dataset được tạo bằng dữ liệu synthetic, theo đúng schema/version?
- [ ] Seed job giới hạn quyền vào môi trường/tenant lab?
- [ ] Fixture gắn với run ID, có ownership và cleanup handle?
- [ ] Retry seed idempotent/reconciled, không tạo duplicates ngoài ý muốn?
- [ ] Đã kiểm tra commit và read-after-write từ đường app thực?
- [ ] Positive fixture tồn tại trước negative authorization control?
- [ ] Auth canary kiểm tra đúng subject, role, tenant, schema và response?
- [ ] Client không bị 302/200 HTML login mà vẫn được gọi PASS?
- [ ] Token/session test có thời hạn, bảo vệ secrets và revoke khi kết thúc?
- [ ] DAST jobs không dùng chung mutable fixture nếu chưa có cách cô lập?

### E. Scope và DAST

- [ ] DAST profile chỉ chạy những host/method/action được cấp quyền?
- [ ] Có tách passive observation với active payload-based checks?
- [ ] Có approved scan window, rate/concurrency/time limits và stop conditions?
- [ ] ZAP Context/scope được kiểm tra, không tự include IdP/CDN ngoài quyền?
- [ ] Có planned target matrix theo route/method/version/role/tenant/fixture?
- [ ] Các targets chưa vào được vì auth/fixture được ghi INCOMPLETE?
- [ ] Không dùng số HTTP requests hay “0 alerts” làm chứng cứ full coverage?
- [ ] Có giám sát health trong scan và dừng khi target suy giảm?
- [ ] Postflight kiểm tra app/DB/queue state và unintended side effects?

### F. DAG và xử lý lỗi

- [ ] Build và Semgrep có thể song song mà vẫn dùng cùng commit?
- [ ] CodeQL extraction được gắn với build mode tương thích?
- [ ] Deploy chỉ dùng artifact có provenance được phê duyệt?
- [ ] Seed chỉ bắt đầu sau target identity/migration/readiness?
- [ ] Auth/fixture/scope preflight phải PASS trước active DAST?
- [ ] Không có vòng lặp dependency giữa cleanup và final gate?
- [ ] Retry chỉ dùng cho thao tác an toàn/idempotent và có bounded deadline?
- [ ] Timeout/cancellation/runner death tạo status riêng, không biến thành PASS?
- [ ] Job cleanup cố gắng chạy trên failure/cancel và có TTL watchdog độc lập?
- [ ] Lease/resource lock được giải phóng sau kiểm tra orphan/cleanup?
- [ ] Gate xử lý upstream SKIPPED/FAILED/TIMEOUT chứ không tự skip thành xanh?

### G. Evidence và quality gate

- [ ] Manifest nối source commit → artifact digest → observed deployment digest?
- [ ] SAST và DAST results đều ghi tool/version/config/run ID?
- [ ] Raw reports, execution statuses và coverage được lưu trước khi policy evaluation?
- [ ] Scanner validity được đánh giá tách biệt với số lượng findings?
- [ ] Có các trạng thái PASS/WARN/BLOCK/INCOMPLETE và reason codes?
- [ ] Mọi required job missing/untrusted tạo INCOMPLETE theo policy?
- [ ] Confirmed vulnerability vẫn được triage dù scan partial/timeout?
- [ ] Accepted risk có approver/expiry và không bị gọi false positive?
- [ ] NOT_APPLICABLE cần căn cứ về kiến trúc, không che NOT_TESTED?
- [ ] Không ghép “latest report” của hai commits hoặc image digests khác nhau?
- [ ] PR không tự bypass trusted policy/approvals?

### H. Tối ưu và duy trì

- [ ] Đã đo critical path và p95, không chỉ cộng durations?
- [ ] Có telemetry về build/deploy mismatch, SAST extraction và DAST preflight validity?
- [ ] Có theo dõi coverage có mẫu số và lý do missing?
- [ ] Có số liệu CPU/runner/storage và chi phí triage false positives?
- [ ] Tối ưu parallelism chỉ khi shared state/fixture isolation đủ?
- [ ] Có golden corpus cho scanner update và regression tests cho gate?
- [ ] Đã fault-inject ít nhất lỗi digest, fixture, auth và report parser trong lab?
- [ ] Có owner/backup owner cho build, scanner, DB, auth, environment và release?
- [ ] Có runbook, TTL cleanup và quy trình re-review khi stack thay đổi?
- [ ] Kết luận cuối ghi đầy đủ những gì **đã, chưa và không được phép** kiểm tra?

## 21. Kết luận

**Quản lý phụ thuộc giữa build, triển khai, dữ liệu và quét** là điều kiện để kết quả SAST/DAST có thể tin cậy và tái lập. Một pipeline không đủ tốt chỉ vì từng công đoạn trả exit code 0. Muốn biết một lỗ hổng có tồn tại trong release candidate hay không, phải chứng minh **Semgrep/CodeQL đã phân tích đúng source**, **artifact đã build thực sự được triển khai**, **ZAP đã kiểm tra đúng deployment**, và **những route/role/fixture cần thiết thật sự đạt điều kiện chạy phép thử**.

Hãy thiết kế quy trình dưới dạng **DAG có các hợp đồng đầu vào/đầu ra**, trong đó:

1. Source commit, toolchain, rules/query packs và immutable artifact có provenance.
2. Deployment được xác nhận bằng **observed digest, readiness và gateway routing**, không chỉ trạng thái apply manifest.
3. Dữ liệu giả được seed theo run/schema, **idempotent, read-after-commit, cô lập và có cleanup**.
4. Identity/role/tenant, scope và positive/negative controls được xác minh **trước khi active DAST**.
5. SAST và những phép kiểm tra không phụ thuộc có thể song song; DAST được chạy khi đúng các preconditions và tải cho phép.
6. Retry, timeout, cancellation, hạ tầng dùng chung và thất bại cleanup đều có trạng thái/reason codes riêng.
7. Gate tổng hợp **execution + analysis validity + findings + policy decision** và không biến missing evidence thành “0 findings”.

Việc tối ưu thời gian CI/CD nên tập trung vào **critical path, caching có nguồn tin cậy, song song hóa hợp lệ, fixture cô lập và báo cáo đúng độ hạt**, thay vì bỏ qua kiểm tra target digest, auth canary hoặc postflight health. Một result không đầy đủ nhưng được ghi **INCOMPLETE kèm nguyên nhân** có giá trị vận hành hơn một nhãn PASS không chứng minh được điều gì.

Cuối cùng, công cụ chỉ có ý nghĩa trong **chuỗi kiểm chứng hoàn chỉnh**. Semgrep/CodeQL giúp phát hiện khả năng có điểm yếu trong source; ZAP quan sát ứng dụng đang chạy trong giới hạn traffic và các checks đã thực hiện; CI/CD kết nối chúng qua build, deployment, dữ liệu và quyền. Khi chuỗi này có bằng chứng, owner và cơ chế phục hồi, nhóm DevSecOps mới có thể phân biệt **lỗi bảo mật thực, cảnh báo sai và khoảng trống kiểm thử** để đưa ra quyết định phát hành đúng mức tin cậy.
