# Biểu diễn chiến lược bằng các giai đoạn có đầu vào và điều kiện chuyển rõ ràng

## 1. Vì sao chiến lược triển khai cần được biểu diễn thành các giai đoạn?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; đồng thời thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một pipeline CI/CD không nên chỉ là danh sách lệnh chạy nối tiếp. Nó cần biểu diễn release như một quy trình có trạng thái, đầu vào, đầu ra và điều kiện chuyển tiếp. Mỗi giai đoạn phải trả lời được bốn câu hỏi:

1. **Đầu vào là gì?** Artifact, source revision, cấu hình, môi trường, dữ liệu kiểm thử hoặc bằng chứng nào được sử dụng?
2. **Giai đoạn thực hiện điều gì?** Build, test, scan, cập nhật desired state, deploy, chuyển traffic hay quan sát?
3. **Đầu ra là gì?** Artifact bất biến, report, trạng thái rollout, revision cấu hình hay quyết định gate?
4. **Điều kiện nào cho phép đi tiếp?** Điều kiện PASS, FAIL, WAIT, timeout và hành động khi không đạt là gì?

Nếu không định nghĩa rõ, pipeline có thể deploy nhầm artifact, promote khi chưa đủ mẫu quan sát, chạy migration nhiều lần hoặc báo thành công trước khi hệ thống thực sự phục vụ traffic.

**CI/CD** điều phối việc kiểm tra, tạo và phát hành artifact. **GitOps** quản lý trạng thái mong muốn của môi trường bằng version control và controller liên tục đối chiếu trạng thái thực tế với trạng thái được khai báo. Chúng có thể phối hợp trong cùng một quy trình: CI tạo artifact đã kiểm chứng, CD tạo yêu cầu promotion, GitOps controller reconcile desired state và các gate xác nhận rollout đã hoàn tất.

Sau bài học, người học có thể:

1. Mô hình hóa release thành state machine hoặc directed acyclic graph (DAG).
2. Định nghĩa input, action, output và exit criteria cho từng stage.
3. Phân biệt CI, CD orchestration và GitOps reconciliation.
4. Promote cùng một artifact digest qua nhiều môi trường.
5. Biểu diễn Recreate, Rolling Update, Blue-Green và Canary thành các nhánh rollout có gate.
6. Thiết kế trạng thái PASS, FAIL, WAIT, SKIP, pause và cancel.
7. Xử lý retry, idempotency, concurrency và release supersession.
8. Kết nối GitOps desired state, drift detection, reconciliation và rollback.
9. Lưu release record có thể kiểm toán từ source commit tới runtime.

## 2. Stage contract: hợp đồng của một giai đoạn

Một stage là một đơn vị công việc có ranh giới và kết quả xác định. Không nên coi một shell script dài hoặc một workflow job bất kỳ là stage hoàn chỉnh nếu không biết đầu vào và tiêu chí kết thúc.

### 2.1. Bốn phần của stage contract

| Phần | Nội dung cần định nghĩa | Ví dụ |
|---|---|---|
| Input | Dữ liệu và phiên bản cần có trước khi chạy | Commit SHA, image digest, environment, test report |
| Action | Công việc stage thực hiện | Build image, chạy contract test, cập nhật manifest |
| Output | Kết quả có thể lưu và truyền cho stage sau | Image digest, report ID, Git commit, rollout ID |
| Exit criteria | Điều kiện để stage kết thúc và chuyển trạng thái | Tất cả test bắt buộc PASS, target healthy, đủ sample |

Ngoài bốn phần chính, stage cần có owner, timeout, retry policy, quyền thực thi và bằng chứng audit.

### 2.2. Ví dụ hợp đồng stage build

- **Input:** source commit đã được review, dependency lockfile, build configuration và toolchain version.
- **Action:** build package/container theo quy trình đã định.
- **Output:** image digest, build metadata, SBOM và provenance/attestation nếu policy yêu cầu.
- **Exit criteria:** build thành công, artifact được lưu trong registry tin cậy và digest có thể truy xuất.
- **Failure action:** đánh dấu stage FAILED, lưu log và không tạo yêu cầu promotion.

Stage sau phải nhận digest làm input. Nó không nên build lại source theo một tag khác rồi giả định artifact tương đương.

### 2.3. Stage không được phụ thuộc vào trạng thái ngầm

Một stage đáng tin cậy không dựa vào:

- Tag mutable đang trỏ tới image nào đó.
- File tạm do một runner khác tạo nhưng không được lưu artifact.
- Biến môi trường không được khai báo.
- Một người nhớ phải bấm nút hoặc chạy lệnh thủ công.
- Cluster đang ở trạng thái nào đó nhưng không có snapshot hoặc kiểm tra.
- Thứ tự ngẫu nhiên của hai job chạy song song.

Mọi dependency cần được khai báo và version hóa hoặc được kiểm tra ngay trước khi sử dụng.

## 3. State machine và DAG trong CI/CD

### 3.1. State machine biểu diễn trạng thái release

Một state machine xác định những trạng thái hợp lệ và sự kiện cho phép chuyển giữa chúng. Ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validating: change submitted
    Validating --> Built: required checks pass
    Validating --> Rejected: validation fails
    Built --> Verified: artifact and security verified
    Verified --> ReadyForPromotion: release approved
    ReadyForPromotion --> Reconciling: desired state updated
    Reconciling --> Deploying: controller observes revision
    Deploying --> Observing: candidate healthy
    Deploying --> Paused: health or telemetry uncertain
    Observing --> Promoting: guardrails pass
    Observing --> Paused: sample insufficient
    Observing --> Aborted: hard guardrail violated
    Paused --> Observing: evidence recovered
    Paused --> Aborted: timeout or operator decision
    Promoting --> PostDeploy: target scope reached
    PostDeploy --> Completed: stability and business gates pass
    PostDeploy --> Rollback: post-deploy gate fails
    Aborted --> [*]
    Rollback --> [*]
    Completed --> [*]
    Rejected --> [*]
~~~

Tên trạng thái là ví dụ. Tổ chức có thể dùng tên khác, nhưng cần phân biệt rõ “đã yêu cầu deploy”, “controller đã nhận desired state”, “Pod đã Ready”, “traffic đã chuyển” và “release đã được xác nhận thành công”.

### 3.2. DAG biểu diễn dependency giữa các công việc

DAG mô tả những stage nào có thể chạy song song và stage nào phải chờ stage khác. Ví dụ, unit test và security scan có thể chạy song song sau khi source được kiểm tra. Integration test cần artifact build xong. Promotion cần tất cả gate bắt buộc đạt.

~~~mermaid
flowchart TD
    A["Source revision accepted"] --> B["Lint and unit tests"]
    A --> C["Dependency and secret scan"]
    A --> D["Build immutable artifact"]
    D --> E["Image scan and provenance"]
    D --> F["Integration and contract tests"]
    B --> G{"Required checks pass?"}
    C --> G
    E --> G
    F --> G
    G -->|No| X["Reject release"]
    G -->|Yes| H["Create promotion request"]
    H --> I["Update GitOps desired state"]
    I --> J["Wait for reconciliation"]
    J --> K["Deployment and health gates"]
    K --> L["Progressive traffic rollout"]
    L --> M["Post-deployment verification"]
    M --> N["Release complete"]
~~~

DAG giúp tối ưu thời gian bằng cách chạy độc lập song song. State machine giúp quản lý trạng thái và quyết định. Một pipeline thực tế thường kết hợp cả hai.

### 3.3. Không đồng nhất stage hoàn tất với release hoàn tất

Ví dụ:

- Job cập nhật GitOps repository thành công chỉ chứng minh commit đã được tạo.
- GitOps controller sync thành công chỉ chứng minh desired state đã được áp dụng theo controller.
- Deployment Available chỉ chứng minh điều kiện availability của Kubernetes Deployment đã đạt.
- Canary analysis PASS chỉ chứng minh các metric trong cửa sổ đã định nghĩa đạt ngưỡng.
- Release Completed cần cả phạm vi rollout, health và business gate sau deploy đạt.

Mỗi trạng thái là một bằng chứng khác nhau. Pipeline cần chờ đúng trạng thái mà mục tiêu release yêu cầu.

## 4. Định nghĩa input chung cho một release

Một release manifest hoặc release record cần chứa đủ thông tin để các stage sau không phải tự suy đoán.

### 4.1. Nhận dạng source và artifact

- Service name.
- Source repository và commit SHA.
- Pull request/change reference.
- Build ID.
- Image/package name.
- Image digest bất biến.
- SBOM và provenance/attestation reference.
- Test report và security scan reference.
- Release version hoặc release ID.

Source commit xác định mã nguồn. Artifact digest xác định chính xác binary/container được phát hành. Hai định danh này cần được liên kết để chứng minh artifact được build từ source đã kiểm tra.

### 4.2. Nhận dạng môi trường và rollout

- Environment đích: dev, integration, staging hoặc production.
- Cluster, namespace, region hoặc account.
- Desired-state repository và path.
- Strategy: Recreate, Rolling Update, Blue-Green hoặc Canary.
- Initial scope/replica/traffic percentage.
- Stable release hoặc previous revision.
- Config/secret references.
- Health check và observability query references.
- Timeout, sample size và threshold policy.
- Rollback/forward-fix plan.

Không lưu secret value trực tiếp trong release manifest. Chỉ tham chiếu secret manager hoặc Secret resource được bảo vệ.

### 4.3. Nhận dạng thay đổi dữ liệu

Nếu release có database, event hoặc session changes, khai báo:

- Migration IDs.
- Schema compatibility result.
- Backfill job/version nếu có.
- Event/API contract version.
- Session format compatibility.
- Data integrity checks.
- Rollback compatibility notes.

Những trường này giúp stage promotion biết release có cần migration gate, consumer-first rollout hoặc giữ cửa sổ tương thích hay không.

## 5. Pre-deployment stages: từ thay đổi tới artifact có thể phát hành

### 5.1. Change validation

**Input:** source commit, pull request metadata, repository policy.

**Action:**

- Kiểm tra branch và commit policy.
- Chạy lint, formatting check và static analysis.
- Kiểm tra required review.
- Xác nhận thay đổi có owner.
- Phát hiện secret hoặc file ngoài phạm vi.
- Phân loại thay đổi API, schema, config và infrastructure.

**Output:** validation report gắn với commit SHA.

**Exit criteria:** mọi required check đạt và source revision được chấp nhận. Nếu fail, dừng trước build hoặc không cho artifact đi tiếp.

### 5.2. Build immutable artifact

**Input:** commit SHA, dependency lock, build toolchain và build parameters.

**Action:**

- Build package hoặc container.
- Gắn metadata source/build.
- Tạo SBOM.
- Tạo provenance/attestation nếu policy yêu cầu.
- Push artifact vào registry.
- Ghi lại digest.

**Output:** artifact digest và build evidence.

**Exit criteria:** artifact tồn tại, digest đọc được và metadata liên kết đúng source revision.

Không sử dụng tag như `latest` làm định danh duy nhất. Tag có thể thay đổi; digest xác định nội dung cụ thể.

### 5.3. Test và verify artifact

**Input:** artifact digest, test suite, test environment.

**Action:**

- Chạy unit, component, integration và contract tests.
- Kiểm tra image/dependency vulnerability.
- Kiểm tra chữ ký và provenance.
- Validate Kubernetes manifests hoặc IaC.
- Chạy performance/resilience test theo risk policy.
- Test migration và mixed-version compatibility nếu có.

**Output:** test reports, scan reports và verification result.

**Exit criteria:** tất cả hard gate đạt; advisory findings được ghi nhận. Test phải gắn với digest được promote, không chỉ với source branch.

### 5.4. Staging promotion

**Input:** verified digest, staging config, deployment strategy và test evidence.

**Action:**

- Cập nhật desired state staging.
- Chờ GitOps reconcile hoặc CD deploy.
- Chờ startup/readiness/backend registration.
- Chạy smoke và end-to-end tests.
- Quan sát health và resource.
- Kiểm tra migration/data contract trong môi trường tương đương.

**Output:** staging release record và evidence.

**Exit criteria:** staging gate đạt. Nếu cần sửa artifact, tạo build mới và chạy lại các gate cần thiết; không thay nội dung artifact đã được ký sau khi kiểm thử.

## 6. Promotion giữa các môi trường

Promotion là việc đưa cùng một artifact đã xác minh tới một môi trường hoặc phạm vi traffic tiếp theo.

### 6.1. Build once, promote many

Một nguyên tắc quan trọng là build artifact một lần rồi promote cùng digest qua các môi trường. Cấu hình environment có thể khác nhau, nhưng binary được phát hành cần giữ nguyên.

Ví dụ:

| Môi trường | Artifact digest | Config | Kết quả |
|---|---|---|---|
| Integration | sha256:abc... | integration values | PASS |
| Staging | sha256:abc... | staging values | PASS |
| Production | sha256:abc... | production references | Awaiting gate |

Nếu staging và production dùng digest khác nhau, bằng chứng staging không còn trực tiếp chứng minh artifact production.

### 6.2. Environment-specific configuration

Cấu hình có thể thay đổi theo môi trường:

- Endpoint database/cache.
- Secret reference.
- Replica và resource limits.
- Feature flags.
- Ingress hostname.
- Network policy.
- Autoscaling.
- Observability destination.

Cấu hình cần validate theo schema và policy. Không nên tạo một image riêng chỉ vì endpoint database khác nhau; hãy inject config qua cơ chế được kiểm soát.

### 6.3. Promotion không có nghĩa là copy toàn bộ trạng thái

Một số trạng thái không được copy nguyên xi từ staging sang production:

- Secret và credential.
- Database data.
- Tenant configuration.
- Traffic weight.
- IAM permissions.
- Production-only feature flags.
- External integration keys.

Promotion truyền artifact, manifest version và bằng chứng; môi trường đích áp dụng cấu hình và quyền riêng của nó.

## 7. CI, CD orchestration và GitOps reconciliation

### 7.1. Continuous Integration

CI phản hồi khi source thay đổi:

- Validate source.
- Build artifact.
- Chạy test.
- Scan security/dependency.
- Tạo metadata và evidence.
- Xuất artifact bất biến.

CI không nên tự ý sửa production desired state khi một commit chưa qua policy promotion.

### 7.2. Continuous Delivery/Deployment

CD orchestration điều phối release:

- Chọn artifact đã verify.
- Xác định environment và strategy.
- Tạo promotion request.
- Chờ approval nếu policy yêu cầu.
- Cập nhật desired state hoặc gọi deploy controller.
- Theo dõi rollout và quality gates.
- Promote, pause hoặc abort.

Continuous Delivery có thể dừng trước production để chờ approval. Continuous Deployment tự động promote khi tất cả policy gate đạt. Cách gọi có thể khác giữa tổ chức; điều quan trọng là xác định ai hoặc hệ thống nào có quyền cho phép thay đổi môi trường.

### 7.3. GitOps reconciliation

Trong GitOps, repository lưu desired state. Controller trong cluster theo dõi revision và reconcile resource thực tế để hội tụ về desired state.

Luồng phổ biến:

1. CI build và verify image digest.
2. CD mở pull request cập nhật digest hoặc environment manifest.
3. Reviewer hoặc policy gate phê duyệt thay đổi.
4. Commit được merge vào desired-state repository.
5. GitOps controller phát hiện revision mới.
6. Controller sync resource theo policy.
7. Kubernetes controllers tạo/thay Pod.
8. Health và rollout gate kiểm tra trạng thái runtime.
9. Release record ghi lại revision đã áp dụng.

GitOps controller không thay thế health gate. Sync thành công không tự chứng minh traffic và nghiệp vụ ổn định.

### 7.4. Tách source repository và desired-state repository

Có thể dùng:

- Một repository chứa application source.
- Một repository hoặc thư mục riêng chứa environment manifests.
- Một artifact registry lưu image.
- Một GitOps controller theo dõi desired state.

Tách riêng giúp kiểm soát quyền và review. Không bắt buộc phải có hai repository; một monorepo cũng có thể áp dụng GitOps nếu ownership, path và promotion policy rõ.

### 7.5. Drift detection và self-healing

Drift xảy ra khi trạng thái cluster khác desired state đã lưu. Ví dụ, ai đó sửa replica count trực tiếp trong cluster nhưng Git vẫn khai báo giá trị cũ.

GitOps controller có thể:

- Phát hiện drift.
- Cảnh báo.
- Reconcile để khôi phục desired state.
- Yêu cầu người vận hành cập nhật Git nếu thay đổi là chủ ý.

Nếu break-glass thay đổi trực tiếp cluster, cần ghi lại và đồng bộ vào desired-state repository theo quy trình. Nếu không, controller có thể ghi đè thay đổi đó.

## 8. Biểu diễn rollout strategy thành các stage có gate

Một strategy có thể được mô hình hóa thành sub-workflow. Các stage chung như build, verify và release record vẫn dùng lại; chỉ phần deploy/traffic khác nhau.

### 8.1. Recreate

**Input:** verified digest, config revision, maintenance/downtime plan, capacity và compatibility evidence.

**Stages:**

1. Preflight: xác nhận artifact, config, migration và downtime.
2. Stop old: dừng phiên bản cũ theo lịch.
3. Deploy new: tạo instance mới.
4. Startup/warm-up: chờ startup và readiness.
5. Register: chờ endpoint/backend healthy.
6. Smoke: kiểm tra request cơ bản.
7. Open traffic: mở traffic production.
8. Observe: theo dõi health và business metric.

**Transition gate:** không mở traffic cho tới khi instance mới Ready, backend registered và smoke test đạt. Nếu fail, khôi phục instance/config cũ theo runbook.

### 8.2. Rolling Update

**Input:** verified digest, rollout parameters, capacity, mixed-version compatibility.

**Stages:**

1. Preflight: kiểm tra maxSurge/maxUnavailable và schema compatibility.
2. Create batch: tạo Pod candidate.
3. Warm-up: chờ startup/readiness.
4. Endpoint update: xác nhận candidate đủ điều kiện nhận traffic.
5. Observe batch: kiểm tra error/latency/resource.
6. Retire old batch: drain Pod cũ.
7. Repeat: tiếp tục batch kế tiếp.
8. Verify: xác nhận toàn bộ replica chạy digest mới.

**Transition gate:** mỗi batch chỉ tiến khi Pod mới healthy, capacity đủ và metric trong ngưỡng. Khi fail, pause rollout; rollback về revision trước nếu tương thích.

### 8.3. Blue-Green

**Input:** stable pool, candidate digest, route policy, extra capacity và data/session compatibility.

**Stages:**

1. Deploy Green song song Blue.
2. Warm-up và register Green.
3. Run synthetic smoke trên Green.
4. Chuyển một phần traffic thử nghiệm nếu policy cho phép.
5. Verify health và business metric.
6. Cutover route sang Green.
7. Observe stability window.
8. Giữ Blue trong rollback window.
9. Close release và dọn Blue theo retention policy.

**Transition gate:** không cutover khi Green chưa healthy hoặc chưa đủ capacity. Nếu lỗi sau cutover, route rollback về Blue nếu Blue còn healthy và tương thích với trạng thái dữ liệu hiện tại.

### 8.4. Canary

**Input:** stable/candidate pools, cohort/weight policy, baseline, minimum sample và guardrails.

**Stages:**

1. Deploy candidate.
2. Warm-up và verify target health.
3. Chạy synthetic test.
4. Mở candidate cho cohort hoặc tỷ lệ nhỏ.
5. Thu thập metric đủ sample.
6. Canary analysis.
7. Promote lên bước traffic tiếp theo hoặc pause/abort.
8. Lặp tới 100% theo policy.
9. Post-deployment stability check.

**Transition gate:** mỗi bước cần đủ sample, thời gian và business/reliability guardrail. Nếu telemetry thiếu, kết quả là WAIT; nếu hard threshold vi phạm, abort hoặc đưa traffic về stable.

### 8.5. Bảng so sánh stage và transition

| Strategy | Đơn vị tiến triển | Gate quan trọng | Hành động khi fail |
|---|---|---|---|
| Recreate | Toàn bộ instance/service | New instance Ready và smoke pass | Dựng lại instance cũ hoặc giữ traffic đóng |
| Rolling Update | Từng batch Pod | Batch health, capacity và compatibility | Pause/undo rollout |
| Blue-Green | Pool và route cutover | Green healthy, registered, synthetic pass | Route về Blue |
| Canary | Cohort/traffic percentage | Sample size, metric và business guardrail | Weight về 0, pause hoặc abort |

## 9. Transition conditions: viết điều kiện chuyển rõ ràng

Một stage chỉ được chuyển khi có đủ bằng chứng. Điều kiện nên cụ thể, có thể kiểm tra và không mơ hồ.

### 9.1. Ví dụ điều kiện chuyển

| Chuyển trạng thái | Điều kiện tối thiểu |
|---|---|
| Source accepted → Build | Review và required source checks đạt |
| Build → Verify | Artifact digest tồn tại và gắn với commit |
| Verify → Promotion request | Test, scan, provenance và policy đạt |
| Promotion request → Reconcile | Approval và environment policy đạt |
| Reconcile → Deploy observed | Controller đã áp dụng đúng desired-state revision |
| Deploy → Candidate ready | Startup, warm-up, readiness và backend health đạt |
| Candidate ready → Traffic | Smoke test và routing policy đúng |
| Canary step → Next step | Minimum sample, window và guardrails đạt |
| Traffic complete → Release complete | Stability, business và data checks đạt |

### 9.2. Điều kiện phải có sample và time window

Một điều kiện như “error rate nhỏ hơn 1%” chưa đủ. Cần xác định:

- Error rate của route/version nào.
- So với baseline nào.
- Đo trong bao lâu.
- Có bao nhiêu request tối thiểu.
- Loại lỗi nào được tính.
- Query telemetry có dữ liệu mới không.
- Nếu traffic thấp thì làm gì.

Ví dụ: candidate chỉ được promote khi có ít nhất N request thuộc các route quan trọng trong cửa sổ T, error rate dưới threshold và p95 latency không vượt guardrail so với stable. N và T cần được service owner chọn dựa trên traffic và SLO.

### 9.3. WAIT phải là trạng thái thật

WAIT dùng khi:

- Canary chưa đủ sample.
- Target đang được đăng ký với load balancer.
- Warm-up chưa hoàn tất.
- GitOps controller chưa reconcile.
- Telemetry backend đang gián đoạn.
- Migration hoặc backfill đang chạy.

WAIT cần có timeout và owner. Hết timeout phải tạo quyết định rõ: tiếp tục chờ có kiểm soát, pause, fail hoặc yêu cầu người vận hành can thiệp. Không tự đổi WAIT thành PASS.

### 9.4. SKIP cần lý do

Có thể SKIP một gate khi không áp dụng theo metadata đã khai báo, ví dụ release không có database migration thì migration stage được đánh dấu not applicable. Cần lưu lý do và điều kiện khiến gate được skip.

Không SKIP vì stage thất bại, thiếu dữ liệu hoặc pipeline muốn hoàn tất nhanh.

## 10. Idempotency, retry và concurrency

### 10.1. Retry không được nhân đôi tác động

Pipeline có thể retry do runner mất kết nối hoặc timeout. Nếu stage đã thực hiện một phần, retry phải biết cách nhận diện trạng thái trước đó.

Ví dụ:

- Build có thể tạo artifact trùng; dùng build ID/digest để nhận diện.
- GitOps PR có thể đã được tạo; kiểm tra branch/commit trước khi tạo lần nữa.
- Migration cần ledger và lock để không chạy đồng thời hoặc áp dụng hai lần.
- Traffic promotion cần ghi lại weight hiện tại và release ID.
- Notification/audit event cần idempotency key.

Một thao tác được gọi lại với cùng input không nên tạo ra trạng thái sai hoặc lặp side effect.

### 10.2. Timeout không đồng nghĩa thao tác thất bại

Nếu API update route timeout, thao tác có thể đã được áp dụng nhưng response bị mất. Trước khi retry, phải đọc trạng thái thực tế và xác định operation ID hoặc revision.

Tương tự, CD job có thể timeout trong lúc GitOps controller vẫn đang reconcile. Không nên tạo commit promotion thứ hai mà chưa kiểm tra desired state đã được cập nhật hay chưa.

### 10.3. Chống hai release tranh chấp cùng môi trường

Hai pipeline có thể cùng promote một service vào production. Nếu chạy đồng thời:

- Release B có thể ghi đè desired state của release A.
- Một pipeline có thể quan sát metric của candidate khác.
- Rollback của A có thể vô tình đưa B về version cũ.
- Migration hoặc route policy có thể chạy sai thứ tự.

Cần concurrency policy theo service/environment:

- Serialize promotion cho cùng service/environment.
- Dùng release ID và desired-state revision.
- Hủy hoặc supersede release cũ theo policy.
- Dùng lock/lease có timeout khi cần.
- Kiểm tra expected revision trước khi ghi.
- Không để rollback của release cũ ghi đè release mới hơn.

### 10.4. Retry có giới hạn và backoff

Retry nên có:

- Số lần tối đa.
- Exponential backoff và jitter.
- Timeout riêng cho mỗi lần.
- Phân loại lỗi retryable/non-retryable.
- Alert khi retry exhaustion.
- Evidence cho mọi lần thử.

Lỗi cấu hình, permission hoặc compatibility thường không tự hết khi retry. Retry liên tục chỉ tạo tải và làm khó điều tra.

## 11. GitOps promotion workflow

### 11.1. Luồng promotion qua Git

Một cách triển khai thường gặp:

1. CI tạo artifact digest và evidence.
2. CD tạo pull request trong desired-state repository để cập nhật image digest.
3. PR bao gồm release ID, source commit, test references và thay đổi config.
4. Policy kiểm tra environment, approval và compatibility.
5. PR được merge.
6. GitOps controller quan sát commit mới.
7. Controller reconcile resource.
8. Rollout controller tạo Pod và cập nhật trạng thái.
9. CD/observer chờ health, traffic và business gate.
10. Release record được đánh dấu hoàn tất.

Đây là GitOps pull model: cluster controller lấy desired state từ repository. Pipeline không nhất thiết cần quyền ghi trực tiếp vào Kubernetes API.

### 11.2. Ví dụ desired-state manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 6
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        release: rel-2026-11-30-042
    spec:
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:APPROVED_DIGEST
~~~

Manifest minh họa cách gắn release metadata và dùng image digest. Trong môi trường thực tế, cần bổ sung probes, resource limits, security context, ServiceAccount, config references, strategy và policy cần thiết.

### 11.3. Reconciliation gate

CD không nên đánh dấu stage deploy thành công ngay khi PR được merge. Nó cần xác nhận:

- GitOps controller đã quan sát đúng revision.
- Sync/reconcile không lỗi.
- Resource desired và live state hội tụ theo policy.
- Deployment đã tiến triển.
- Pod đúng digest đã Ready.
- Endpoint/target registration đạt.
- Smoke test và health gate đạt.

Nếu controller báo degraded hoặc sync error, stage cần FAILED hoặc WAIT theo nguyên nhân, không được tự đánh dấu PASS.

### 11.4. Drift và manual change

Nếu có người thay đổi trực tiếp cluster, GitOps controller có thể phát hiện drift và tự sửa. Pipeline cần biết sự khác biệt giữa:

- Drift không được phép: cảnh báo và reconcile về desired state.
- Break-glass: thay đổi khẩn cấp có owner, thời hạn và audit.
- Desired change hợp lệ: phải được commit vào repository.

Sau break-glass, cập nhật desired state để tránh controller đảo ngược thay đổi cần giữ.

## 12. Quản lý config và secret trong pipeline

Cấu hình cần được version hóa nhưng secret value không được đưa vào Git thông thường.

Stage config validation có thể kiểm tra:

- Schema và required keys.
- Reference tới secret manager.
- Environment-specific values.
- Resource/replica bounds.
- Feature flag default.
- Route và health check.
- Compatibility giữa config và image.

Secret được tham chiếu qua external secret controller, sealed/encrypted secret mechanism hoặc Kubernetes Secret có quy trình bảo vệ phù hợp. Pipeline chỉ cần xác minh reference và quyền truy cập, không cần in secret ra log.

Nếu config thay đổi, hãy xác định có cần restart Pod hay ứng dụng hỗ trợ reload. ConfigMap/Secret được cập nhật không đồng nghĩa mọi process đã nạp giá trị mới.

## 13. Rollback và roll-forward như các transition của release

Rollback là một nhánh trạng thái có chủ đích, không phải một lệnh bất kỳ được chạy sau khi pipeline fail.

### 13.1. Rollback transition

Một rollback stage cần:

- Release hiện tại và release ổn định trước.
- Desired-state revision hoặc route policy mục tiêu.
- Compatibility evidence.
- Capacity của backend đích.
- Data/event/session state.
- Drain và connection plan.
- Health/business verification sau quay lui.

Trong GitOps, rollback có thể là revert commit hoặc tạo commit mới trỏ về image digest trước. Controller sẽ reconcile desired state đó. Không xóa lịch sử hoặc sửa commit đã merge.

### 13.2. Roll-forward transition

Nếu schema/data đã thay đổi và binary cũ không tương thích, pipeline có thể chuyển sang fix-forward:

1. Giữ hoặc cô lập candidate.
2. Tạo source change sửa lỗi.
3. Build artifact mới.
4. Chạy lại test, scan và compatibility gates.
5. Promote artifact sửa lỗi.
6. Reconcile desired state.
7. Xác nhận runtime và business gate.

Roll-forward là một release mới có traceability riêng, không phải sửa image đang chạy mà không có artifact.

### 13.3. Không tự động rollback mọi lỗi

Một số lỗi cần pause để điều tra thay vì rollback ngay:

- Telemetry mất dữ liệu.
- Canary chưa đủ sample.
- Dependency ngoài đang incident.
- Candidate chưa warm-up.
- GitOps controller chưa reconcile.
- Backend stable chưa đủ capacity.

Một số lỗi cần hard abort ngay:

- Rò rỉ dữ liệu hoặc authorization failure.
- Corruption hoặc sai lệch giao dịch nghiêm trọng.
- Artifact provenance không hợp lệ.
- Hard SLO/business guardrail vi phạm.

Policy cần phân biệt WAIT, pause, abort và rollback theo mức độ chắc chắn của bằng chứng.

## 14. Quan sát và release evidence xuyên suốt stage

Mỗi stage cần phát ra bằng chứng có thể liên kết với release ID.

| Stage | Evidence cần lưu |
|---|---|
| Source validation | Commit SHA, PR review, required check report |
| Build | Build ID, toolchain, image digest, SBOM |
| Verification | Test report, scan report, signature/provenance |
| Promotion | Environment, desired-state commit, approver |
| Reconciliation | Controller revision, sync status, live resource status |
| Deployment | Replica status, Pod digest, readiness, target health |
| Traffic | Route weight, candidate request count, cohort |
| Canary | Query range, sample size, baseline, analysis result |
| Post-deploy | Stability window, business metrics, data reconciliation |
| Rollback | Target revision, action, health result, incident reference |

### 14.1. Log và metric cần có release context

Gắn release ID, service, environment, artifact digest hoặc version vào log/trace/metric với cardinality hợp lý. Không dùng user ID, session ID hoặc token thô làm label metric.

Cần theo dõi:

- Thời gian từng stage.
- Tỷ lệ stage fail/retry.
- Thời gian từ commit tới artifact.
- Thời gian từ promotion tới serving.
- Reconciliation lag.
- Time-to-ready và time-to-first-request.
- Canary sample size và gate result.
- Rollback frequency và recovery duration.

### 14.2. Gate phải kiểm tra chất lượng telemetry

Nếu Prometheus hoặc hệ thống telemetry mất kết nối, query rỗng không có nghĩa là error rate bằng 0. Stage phân tích cần kiểm tra dữ liệu có mới, đủ mẫu và đúng release không.

Thiếu bằng chứng quan trọng nên chuyển WAIT hoặc FAIL theo policy.

## 15. Ví dụ mô tả pipeline theo stage contract

Một định nghĩa pipeline khái quát:

~~~yaml
releasePipeline:
  service: orders-api
  strategy: canary
  artifact:
    sourceCommit: abcdef123456
    imageDigest: sha256:APPROVED_DIGEST
  stages:
    - id: validate-source
      input:
        - sourceCommit
        - pullRequest
      action: run-required-checks
      output:
        - validationReport
      transition:
        pass: build
        fail: rejected

    - id: build
      input:
        - sourceCommit
        - dependencyLock
      action: build-and-publish
      output:
        - imageDigest
        - sbom
      transition:
        pass: verify-artifact
        fail: rejected

    - id: verify-artifact
      input:
        - imageDigest
        - testPolicy
      action: test-scan-and-attest
      output:
        - verificationEvidence
      transition:
        pass: staging-promotion
        fail: rejected

    - id: canary
      input:
        - imageDigest
        - baseline
        - guardrails
        - minimumSample
      action: deploy-and-analyze
      output:
        - rolloutRevision
        - canaryReport
      transition:
        pass: promote
        wait: hold
        fail: abort

    - id: post-deployment
      input:
        - releaseId
        - businessSlo
      action: observe-and-reconcile
      output:
        - releaseEvidence
      transition:
        pass: completed
        fail: rollback-or-fix-forward
~~~

Đây là schema minh họa, không phải định dạng YAML chuẩn của GitHub Actions, GitLab CI, Argo CD hay Flux. Trong pipeline thực tế, mỗi action cần implementation riêng, timeout, quyền, retry và cách lưu evidence.

### 15.1. Điều gì còn thiếu nếu chỉ có tên stage?

Một pipeline không đủ rõ nếu chỉ có:

~~~text
build
test
deploy
monitor
~~~

Cần bổ sung input, output và exit criteria, ví dụ:

~~~text
deploy-candidate
  input:
    imageDigest
    environment
    strategyParameters
    previousRelease
  action:
    updateDesiredState
    waitForReconciliation
    waitForReadiness
  output:
    desiredStateRevision
    rolloutId
    targetHealthEvidence
  exit:
    correctDigestIsServing
    backendHealthPass
    smokeTestPass
  onFail:
    pauseAndCollectEvidence
~~~

Nhờ vậy, người vận hành biết stage đang chờ điều gì, lỗi nằm ở đâu và có thể tiếp tục từ bước nào.

## 16. Bài thực hành: mô hình hóa CI/CD và GitOps cho orders-api

### Mục tiêu

Thiết kế một release pipeline cho orders-api theo Canary. Pipeline phải tạo artifact bất biến, promote qua staging và production, cập nhật GitOps desired state, chờ reconciliation và chỉ tăng traffic khi các gate đạt.

### Chuẩn bị

- Source repository có ứng dụng orders-api.
- CI runner và artifact registry thử nghiệm.
- Kubernetes cluster hoặc môi trường tương đương.
- GitOps desired-state repository.
- GitOps controller như Argo CD, Flux hoặc giải pháp tương đương.
- Stable và candidate Deployment/Service.
- Dashboard metric phân biệt release.
- Bộ test và synthetic checkout.
- Release record mẫu.

### Bước 1 — Định nghĩa release contract

Khai báo:

- Service và source commit.
- Build ID và image digest.
- Strategy Canary.
- Environment đích.
- Desired-state path.
- Stable release.
- Traffic step và sample window.
- Health/business guardrails.
- Rollback revision và owner.

Đảm bảo secret chỉ là reference, không xuất hiện trong file.

### Bước 2 — Tạo CI stages

1. Validate source và review.
2. Chạy lint/unit test.
3. Build image một lần.
4. Ghi image digest.
5. Tạo SBOM/provenance theo policy.
6. Chạy image/dependency scan.
7. Chạy integration và contract tests.
8. Lưu report gắn với digest.

Thử làm một test fail và xác nhận pipeline không tạo promotion request.

### Bước 3 — Promotion staging

1. Cập nhật desired state staging bằng digest đã verify.
2. Tạo PR hoặc commit.
3. Merge theo policy.
4. Chờ GitOps controller reconcile.
5. Xác nhận Pod đang chạy đúng digest.
6. Chờ readiness và target health.
7. Chạy smoke/E2E test.
8. Ghi staging evidence.

Không build lại image cho staging.

### Bước 4 — Promotion production

1. Tạo promotion request cho đúng digest staging.
2. Kiểm tra production config và secret references.
3. Chờ approval nếu risk policy yêu cầu.
4. Cập nhật desired state production.
5. Chờ controller reconcile.
6. Deploy candidate nhưng chưa mở traffic thật.
7. Chạy synthetic test.
8. Xác nhận candidate health.

### Bước 5 — Canary state transitions

Mô phỏng các trạng thái:

- Candidate Ready nhưng chưa có traffic: WAIT.
- 1% traffic và chưa đủ sample: WAIT.
- Đủ sample, guardrails đạt: PASS và promote 5%.
- Error rate vượt hard threshold: FAIL và abort.
- Telemetry mất dữ liệu: WAIT/FAIL theo policy.
- Stable không đủ capacity: giữ ở bước hiện tại, không promote.

Ghi rõ input, evidence và action của mỗi chuyển trạng thái.

### Bước 6 — GitOps rollback

1. Sau khi candidate nhận traffic, mô phỏng lỗi.
2. Pause promotion.
3. Xác minh stable còn healthy và đủ capacity.
4. Tạo desired-state commit trỏ về digest stable hoặc điều chỉnh route weight về stable.
5. Chờ GitOps reconcile.
6. Xác minh traffic và business metric.
7. Lưu rollback evidence và incident reference.

Nếu schema hoặc event đã thay đổi, xác định liệu stable có tương thích không trước khi route rollback.

### Bảng ghi stage contract

| Stage | Input | Output | Exit criteria | Kết quả |
|---|---|---|---|---|
| Validate source |  |  |  |  |
| Build artifact |  |  |  |  |
| Verify artifact |  |  |  |  |
| Promote staging |  |  |  |  |
| Reconcile staging |  |  |  |  |
| Promote production |  |  |  |  |
| Canary |  |  |  |  |
| Post-deployment |  |  |  |  |
| Rollback |  |  |  |  |

### Câu hỏi phân tích

- Vì sao build và deploy phải dùng artifact digest giống nhau?
- CI khác CD orchestration và GitOps reconciliation ở đâu?
- Vì sao PR merge chưa chứng minh release đang serving?
- Làm thế nào phân biệt WAIT với FAIL?
- Nếu GitOps controller sync nhưng Pod chưa Ready, stage nào đang chưa đạt?
- Làm sao ngăn hai release đồng thời ghi đè desired state?
- Retry một promotion request cần idempotency như thế nào?
- Khi rollback, vì sao phải kiểm tra schema/event/session compatibility?
- Khi nào pipeline nên pause thay vì tự động rollback?
- Release record cần những bằng chứng nào để audit?

### Tiêu chí hoàn thành

- Có state machine hoặc DAG thể hiện các giai đoạn.
- Mỗi stage có input, action, output và exit criteria.
- CI tạo một artifact digest bất biến.
- Cùng digest được promote qua staging và production.
- GitOps controller reconcile desired state và được xác minh.
- Canary có WAIT/PASS/FAIL và minimum sample.
- Có concurrency/idempotency policy.
- Có nhánh rollback hoặc roll-forward rõ ràng.
- Release record liên kết source, artifact, environment, gates và evidence.

## 17. Checklist thiết kế pipeline theo stage contract

- [ ] Release có ID duy nhất và liên kết source commit.
- [ ] Artifact có digest bất biến.
- [ ] Mỗi stage có input được khai báo.
- [ ] Mỗi stage có action và quyền thực thi rõ.
- [ ] Mỗi stage có output/evidence có thể truy xuất.
- [ ] Exit criteria có threshold và timeout.
- [ ] PASS, FAIL, WAIT và SKIP có semantics riêng.
- [ ] WAIT không tự động thành PASS khi hết timeout.
- [ ] DAG chỉ chạy song song các stage độc lập.
- [ ] State machine có các transition hợp lệ và nhánh lỗi.
- [ ] CI build/test/scan artifact một lần.
- [ ] CD promotion cùng digest qua các environment.
- [ ] Environment config được validate riêng.
- [ ] GitOps desired state được review/version hóa.
- [ ] Reconciliation được xác minh trước khi đánh dấu deploy hoàn tất.
- [ ] Runtime readiness, backend registration và traffic có gate.
- [ ] Recreate/Rolling/Blue-Green/Canary có sub-workflow phù hợp.
- [ ] Canary có baseline, minimum sample và guardrail.
- [ ] Retry có giới hạn, backoff và idempotency.
- [ ] Promotion cùng service/environment được serialize hoặc có concurrency control.
- [ ] Secret chỉ được tham chiếu qua cơ chế bảo vệ.
- [ ] Drift và break-glass có audit/reconcile.
- [ ] Rollback/roll-forward có compatibility check và evidence.
- [ ] Post-deployment gate xác nhận business và data correctness.
- [ ] Release record lưu đầy đủ quyết định và bằng chứng.

## 18. Tự đánh giá

Người học hoàn thành bài khi có thể biến một chiến lược triển khai thành quy trình có trạng thái và hợp đồng stage rõ ràng. Với mỗi giai đoạn, người học phải chỉ ra input nào được sử dụng, action nào diễn ra, output nào được tạo và điều kiện nào cho phép đi tiếp.

**Sai lầm cần tránh:** chỉ liệt kê tên các job mà không định nghĩa điều kiện chuyển; build lại artifact ở mỗi môi trường; coi merge PR hoặc GitOps sync là bằng chứng release đã phục vụ; promote Canary khi chưa đủ sample; retry thao tác không idempotent; cho phép hai release tranh chấp desired state; và rollback mà không kiểm tra dữ liệu.

Kết quả cuối cùng là một pipeline có thể giải thích, vận hành và kiểm toán: source được kiểm tra, artifact được tạo và xác minh, desired state được promote có kiểm soát, GitOps reconcile, rollout đi qua các gate phù hợp và release chỉ hoàn tất khi runtime cùng kết quả nghiệp vụ đã được xác nhận.

