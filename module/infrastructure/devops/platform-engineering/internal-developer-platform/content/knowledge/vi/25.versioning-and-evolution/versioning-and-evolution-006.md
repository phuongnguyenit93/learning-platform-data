# Cập nhật hàng loạt cấu hình dùng chung mà vẫn giới hạn phạm vi ảnh hưởng

Internal Developer Platform (IDP) thường quản lý các cấu hình được nhiều service cùng sử dụng: base runtime profile, logging policy, telemetry collector endpoint, trusted CA bundle, network policy baseline, deployment defaults, sidecar configuration, CI template, resource limits và integration settings. Khi một cấu hình dùng chung cần thay đổi, platform team có thể phải cập nhật hàng chục hoặc hàng trăm workload. Một thay đổi sai có thể làm gián đoạn toàn bộ service cùng lúc, khiến lỗi lan rộng trước khi đội vận hành kịp phát hiện.

Cập nhật hàng loạt an toàn đòi hỏi phải biết chính xác cấu hình nào đang được dùng, đối tượng nào sẽ nhận thay đổi, phiên bản cũ và mới khác nhau ở đâu, rollout theo thứ tự nào và điều kiện nào cho phép tiếp tục. Thay đổi cần có phạm vi được xác định trước, được thử nghiệm trên một nhóm nhỏ, mở rộng theo các đợt có kiểm soát và có đường rollback hoặc roll-forward rõ ràng.

Trong IDP, cấu hình dùng chung nên được quản lý như một sản phẩm có owner, schema, version, compatibility contract và lifecycle. Mỗi service tiêu thụ cấu hình qua một reference hoặc binding có phiên bản. Platform team phát hành revision mới, xác định cohort áp dụng và quan sát kết quả. Service owner có thể xem impact preview, biết khi nào workload của mình được cập nhật và nhận thông tin khi policy yêu cầu action.

## 1. Vì sao bulk configuration update có rủi ro

Một cấu hình có thể được dùng ở nhiều lớp:

- Organization hoặc domain baseline.
- Team-level defaults.
- Service template và Golden Path.
- Environment overlay.
- Kubernetes namespace hoặc workload.
- CI/CD pipeline và build runner.
- Runtime sidecar, agent hoặc collector.
- Cloud resource module và integration adapter.

Thay đổi một giá trị ở cấp dùng chung có thể ảnh hưởng nhiều service mà không cần sửa source code từng service. Đây là lợi thế của chuẩn hóa, nhưng cũng làm tăng blast radius.

Các rủi ro phổ biến:

- Schema mới không tương thích với consumer cũ.
- Giá trị mặc định thay đổi làm workload tiêu thụ nhiều CPU/memory hơn.
- Endpoint hoặc certificate bundle sai khiến nhiều service mất kết nối.
- Policy mới chặn traffic hợp lệ hoặc mở quyền ngoài dự kiến.
- Selector chọn nhầm service, environment hoặc tenant.
- Rollout đồng thời tạo tải đột biến lên cluster hoặc provider.
- Một số consumer không nhận được update nhưng control plane đánh dấu thành công.
- Rollback config không phục hồi được trạng thái do side effect đã xảy ra.

Bulk update cần trả lời trước hai câu hỏi: chính xác những workload nào sẽ bị tác động, và nếu cohort đầu tiên có vấn đề thì hệ thống sẽ dừng ở đâu và quay lại trạng thái nào?

## 2. Phân loại cấu hình dùng chung

Không phải cấu hình nào cũng có cùng mức rủi ro hoặc cách rollout.

| Loại cấu hình | Ví dụ | Rủi ro chính | Cách rollout phù hợp |
|---|---|---|---|
| Runtime defaults | CPU/memory, timeout, retry | Tăng tải hoặc thay đổi hành vi | Canary theo service và environment |
| Security baseline | RBAC, admission, network policy | Chặn workload hoặc mở quyền | Dry-run, shadow evaluation, cohort nhỏ |
| Trust configuration | CA bundle, TLS policy | Mất kết nối hoặc tin nhầm identity | Dual trust window, xác minh handshake |
| Observability | Collector endpoint, sampling, labels | Mất telemetry hoặc tăng chi phí | Canary collector/service, theo dõi signal |
| CI/CD templates | Build action, runner image | Pipeline fail hàng loạt | Test repository cohort và staged adoption |
| Integration settings | API endpoint, quota, auth scope | Mất kết nối provider hoặc vượt quota | Per-tenant canary, request budget |
| Deployment policy | Rollout strategy, probes | Deployment không sẵn sàng | Canary và health gates |
| Resource modules | Database tier, storage class | Thay đổi hạ tầng hoặc dữ liệu | Plan/preview, migration theo wave |

Trước khi thay đổi, xác định cấu hình thuộc loại nào, có side effect hay không, có cần restart/redeploy không và có thể revert chỉ bằng đổi version hay cần migration bổ sung.

### 2.1. Cấu hình declarative và imperative

Cấu hình declarative mô tả desired state, ví dụ replicas=3 hoặc policy profile=restricted. Controller liên tục reconcile trạng thái thực tế về desired state.

Cấu hình imperative là lệnh hoặc hành động một lần, ví dụ rotate key, migrate database hoặc revoke certificate. Đổi file cấu hình không tự đảo ngược side effect của hành động imperative.

IDP nên phân biệt rõ hai loại. Một revision rollback có thể đưa desired state về phiên bản cũ, nhưng không thể tự khôi phục dữ liệu đã migrate hoặc credential đã revoke.

## 3. Quản lý cấu hình như một sản phẩm có phiên bản

Mỗi cấu hình dùng chung cần có định danh ổn định và version rõ ràng:

- Config ID: định danh logic của cấu hình.
- Config version: phiên bản được phát hành.
- Revision/digest: định danh nội dung bất biến.
- Schema version: phiên bản cấu trúc dữ liệu.
- Owner: team chịu trách nhiệm.
- Compatibility range: phiên bản consumer được hỗ trợ.
- Release channel: stable, preview hoặc deprecated.
- Lifecycle state: draft, tested, active, deprecated hoặc revoked.

Version giúp phân biệt tên cấu hình với nội dung cấu hình. Ví dụ, java-service-baseline là Config ID, 4.2.0 là version dễ đọc, còn digest xác định chính xác nội dung đã phát hành.

### 3.1. Immutable revision

Sau khi phát hành, revision nên bất biến. Không sửa nội dung dưới cùng version hoặc tag. Nếu cần thay đổi, tạo version/revision mới. Điều này giúp:

- So sánh diff chính xác.
- Xác định workload đang dùng nội dung nào.
- Tái tạo rollout.
- Rollback về revision đã biết.
- Audit ai phát hành và ai phê duyệt.

Một tag như stable có thể trỏ tới version hiện tại để thuận tiện, nhưng deployment record cần lưu version hoặc digest bất biến.

### 3.2. Config bundle

Một bundle có thể nhóm nhiều cấu hình cần phát hành cùng nhau, ví dụ runtime profile, health probes và telemetry settings. Bundle cần manifest chỉ rõ thành phần, version và dependency.

~~~yaml
apiVersion: platform.example/v1
kind: ConfigBundle
metadata:
  id: java-service-baseline
  version: 4.2.0
  owner: platform-runtime
spec:
  schemaVersion: 3
  compatibility:
    consumer:
      min: 2.4.0
      max: 3.x
  components:
    runtime:
      ref: config://runtime/java-defaults@4.2.0
      digest: sha256:111aaa...
    telemetry:
      ref: config://observability/java-agent@2.8.1
      digest: sha256:222bbb...
    probes:
      ref: config://health/http-probes@1.5.0
      digest: sha256:333ccc...
  releaseChannel: stable
~~~

Đây là ví dụ schema minh họa. Contract thực tế cần định nghĩa version comparison, dependency resolution, signature, validation và behavior khi thiếu component.

### 3.3. Version pinning và adoption policy

Consumer có thể pin một version cụ thể hoặc theo release channel. Pin version tăng khả năng tái lập nhưng có thể khiến service bỏ lỡ security fixes. Theo channel giúp adoption dễ hơn nhưng cần quy tắc promotion và rollout.

Một mô hình:

- Production service pin version đã được kiểm thử.
- Development environment có thể theo preview channel.
- Critical service dùng stable channel nhưng cần approval cho major update.
- Security-critical config có thể có minimum required version và deadline nâng cấp.

Không nên tự động nâng mọi consumer lên latest nếu không có compatibility và rollout controls.

## 4. Inventory và ownership của consumer

Không thể giới hạn blast radius nếu IDP không biết ai đang dùng cấu hình.

Mỗi binding cần ghi:

- Config ID và version/digest hiện tại.
- Service ID, team owner và application owner.
- Environment, region, cluster và namespace.
- Workload hoặc pipeline cụ thể.
- Consumer version và schema compatibility.
- Criticality tier hoặc SLO class.
- Update mode: automatic, scheduled hoặc manual approval.
- Last applied revision và observed state.

### 4.1. Consumer registry

Consumer registry là nguồn dữ liệu để truy vấn quan hệ giữa config và workload. Nó có thể được xây từ service catalog, deployment metadata, GitOps inventory và runtime observation.

Không chỉ dựa vào file khai báo trong Git. Một workload có thể đã drift khỏi desired state hoặc chạy ở cluster khác. Kết hợp desired-state inventory và observed-state inventory để có danh sách ảnh hưởng đáng tin cậy.

### 4.2. Owner và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Config owner | Định nghĩa schema, version, compatibility và release |
| Platform release manager | Chọn cohort, rollout schedule và stop criteria |
| Service owner | Xác nhận impact, test và service readiness |
| Environment operator | Theo dõi rollout ở môi trường được quản lý |
| Security reviewer | Duyệt thay đổi ảnh hưởng trust, access hoặc policy |
| IDP controller | Apply revision, theo dõi trạng thái và ghi audit |

Một service có thể có nhiều owner, nhưng cần xác định ai chịu trách nhiệm phản hồi khi rollout phát hiện lỗi.

## 5. Xác định phạm vi ảnh hưởng bằng selector

Selector xác định consumer nào đủ điều kiện nhận thay đổi. Selector có thể dựa trên:

- Service ID hoặc service group.
- Team/domain.
- Environment.
- Region/cluster.
- Runtime/platform version.
- Config version hiện tại.
- Criticality tier.
- Label do catalog quản lý.
- Capability hoặc feature adoption.

Ví dụ selector:

~~~yaml
target:
  environment:
    in: [development, staging]
  domain:
    equals: commerce
  runtime:
    family: java
    version:
      gte: 21
  configBinding:
    id: java-service-baseline
    currentVersion:
      in: ["4.0.x", "4.1.x"]
exclude:
  - serviceId: svc-checkout
  - criticality: tier-0
~~~

Selector chỉ là ví dụ. Hệ thống cần validate field, operator và label source. Không cho người yêu cầu gửi tùy ý selector rộng hơn quyền của họ.

### 5.1. Selector allow-list

Định nghĩa các thuộc tính được phép target và nguồn authoritative cho từng thuộc tính. Ví dụ team lấy từ service catalog; environment lấy từ deployment metadata; criticality do owner hoặc governance process phê duyệt.

Không dùng label do workload tự khai báo nếu workload có thể sửa label để né policy hoặc tự đưa mình vào cohort.

### 5.2. Include và exclude

Include xác định đối tượng mục tiêu; exclude loại trừ ngoại lệ đã biết. Cần hiển thị cả hai trong impact preview. Nếu selector không match đối tượng nào hoặc match nhiều hơn dự kiến, yêu cầu xác nhận hoặc từ chối.

### 5.3. Scope ceiling

Người yêu cầu có thể chọn một scope nhỏ hơn quyền được cấp, nhưng không được mở rộng vượt scope ceiling. Ví dụ team owner chỉ được bulk update service trong team; platform release manager có thể rollout theo domain; thay đổi organization-wide cần quyền và approval riêng.

## 6. Impact preview và dry-run

Trước khi apply, IDP cần tạo impact preview có thể review:

- Số consumer được chọn.
- Danh sách service/environment/workload.
- Owner và criticality.
- Config version hiện tại và version đích.
- Compatibility result.
- Consumer không đủ điều kiện.
- Exclusions và lý do.
- Ước lượng số workload cần restart/redeploy.
- Tài nguyên và quota cần dùng.
- Phạm vi có thể bị gián đoạn.

### 6.1. Dry-run

Dry-run đánh giá thay đổi mà không tạo side effect. Nó có thể:

- Render desired config cho từng consumer.
- Validate schema và policy.
- Tính diff giữa current và target revision.
- Kiểm tra compatibility.
- Chạy static analysis hoặc policy tests.
- Tạo execution plan và dự đoán rollout size.

Dry-run không thể bảo đảm mọi runtime behavior. Kết quả cần ghi rõ phần nào được mô phỏng và phần nào chỉ có thể xác minh sau khi deploy.

### 6.2. Preview phải có snapshot

Inventory có thể thay đổi giữa lúc preview và apply. Lưu snapshot hoặc fingerprint của target set, config revision và policy version. Khi apply, kiểm tra lại nếu membership hoặc config state đã thay đổi vượt ngưỡng.

Nếu target set khác preview, dừng để tạo preview mới hoặc yêu cầu approval lại. Không âm thầm mở rộng rollout.

### 6.3. Ví dụ impact report

~~~text
Config: java-service-baseline
From: 4.1.0
To:   4.2.0
Target snapshot: impact-01J9CFG

Selected: 42 services / 76 workloads
Eligible: 38 services / 68 workloads
Excluded: 4 services / 8 workloads
  - 2 services: consumer version incompatible
  - 1 service: tier-0 requires separate approval
  - 1 service: active incident freeze

Expected restart: 68 workloads
Canary cohort: 2 services / 4 workloads
Estimated rollout waves: 5
~~~

Đây là ví dụ cách trình bày, không phải số liệu từ môi trường thực tế.

## 7. Compatibility và schema evolution

Một cấu hình dùng chung thường được tiêu thụ bởi nhiều phiên bản ứng dụng hoặc platform agent. Cần định nghĩa compatibility trước khi rollout.

### 7.1. Backward-compatible changes

Thay đổi thường dễ tương thích:

- Thêm field optional có default an toàn.
- Thêm giá trị enum nếu consumer bỏ qua giá trị chưa biết theo contract.
- Thêm metadata không ảnh hưởng runtime.
- Tăng giới hạn trong phạm vi đã được kiểm thử.

Tuy nhiên, thêm field không luôn an toàn nếu consumer strict schema hoặc serializer từ chối unknown fields.

### 7.2. Breaking changes

Ví dụ:

- Xóa field hoặc đổi tên field.
- Đổi kiểu dữ liệu.
- Đổi default behavior.
- Thay đổi semantics của timeout/retry.
- Thay endpoint hoặc certificate trust.
- Thu hẹp permission khiến consumer không thể hoạt động.
- Đổi thứ tự hoặc semantics của policy evaluation.

Breaking change cần major version hoặc migration plan có thời hạn.

### 7.3. Expand-and-contract

Với thay đổi schema lớn:

1. Expand: thêm field/behavior mới nhưng giữ field cũ.
2. Migrate consumers: cập nhật từng cohort để hiểu field mới.
3. Observe: xác nhận không còn consumer cũ.
4. Contract: bỏ field cũ sau khi adoption đạt tiêu chí.

Không xóa field cũ ngay khi config owner đã phát hành version mới. Cần dựa trên observed consumer inventory.

### 7.4. Compatibility matrix

| Config version | Consumer 2.x | Consumer 3.x | Consumer 4.x |
|---|---|---|---|
| 4.0 | Supported | Supported | Unsupported |
| 4.1 | Supported | Supported | Supported |
| 4.2 | Unsupported | Supported | Supported |
| 5.0 | Unsupported | Migration required | Supported |

Bảng là ví dụ. Compatibility nên được kiểm tra tự động từ declared contract và test matrix.

## 8. Thiết kế staged rollout

Không áp dụng thay đổi cho tất cả consumer cùng lúc. Chia thành cohort và tăng dần phạm vi khi có bằng chứng ổn định.

Một chiến lược tham khảo:

1. Internal test services.
2. Development cohort nhỏ.
3. Một nhóm staging đại diện.
4. Canary production với service ít rủi ro.
5. Cohort production theo domain hoặc region.
6. Phần còn lại sau khi health gates đạt.

### 8.1. Chọn canary có tính đại diện

Canary không nên chỉ chọn service dễ nhất. Chọn nhóm nhỏ nhưng đại diện cho runtime, traffic, dependency, region và criticality khác nhau. Với config ảnh hưởng database connection, canary cần có service dùng đúng database driver và pool settings tương ứng.

### 8.2. Rollout theo wave

Mỗi wave có:

- Danh sách consumer đã snapshot.
- Max concurrency.
- Thời gian quan sát.
- Health gates.
- Stop conditions.
- Owner chịu trách nhiệm.

Chỉ bắt đầu wave tiếp theo khi wave hiện tại đạt điều kiện. Nếu một service fail nhưng các service khác pass, quyết định tiếp tục phải theo policy đã định trước; không bỏ qua lỗi nghiêm trọng chỉ để hoàn thành nhanh.

### 8.3. Canary duration

Thời gian quan sát cần đủ để thấy hành vi thực tế. Một config cho cron job chạy hàng giờ cần thời gian canary dài hơn config của API có traffic liên tục. Không kết thúc canary chỉ dựa trên thời gian nếu chưa có đủ request hoặc workload activity.

## 9. Giới hạn concurrency và tốc độ rollout

Bulk update có thể tạo nhiều restart, API calls, resource provisioning hoặc controller reconciliation. Cần giới hạn tải theo:

- Số consumer được apply đồng thời.
- Số rollout trên mỗi cluster/region.
- Số thao tác tới cloud/provider API.
- Số pod restart cùng lúc.
- Database migration concurrency.
- Team/tenant fairness.

### 9.1. Max unavailable và surge

Với workload Kubernetes, rollout strategy có thể dùng maxUnavailable và maxSurge. Bulk controller cũng cần giới hạn tổng số workload cùng mất khả năng phục vụ trên một cluster hoặc service group.

Không chỉ áp dụng limit cho từng Deployment riêng lẻ. Nếu 50 Deployment mỗi cái cho phép một pod unavailable, tổng số pod unavailable có thể rất lớn.

### 9.2. Token bucket cho rollout operations

Một token bucket có thể cấp permit theo cluster hoặc provider. Ví dụ chỉ cho phép tối đa 5 config applications mỗi phút và tối đa 3 restart đồng thời trên một cluster. Các giá trị phải dựa trên capacity và SLO.

### 9.3. Fairness

Nếu nhiều domain cùng có config update, queue nên có fairness để một đợt lớn không chặn emergency security update hoặc rollout của domain khác. Priority cần có guardrail và audit.

## 10. Health gates và điều kiện dừng

Health gates xác định rollout có thể tiếp tục hay cần dừng.

Tín hiệu có thể gồm:

- Deployment availability và readiness.
- Error rate và latency.
- Restart count, crash loop và OOM.
- CPU/memory saturation.
- Dependency error rate.
- Queue lag và message failure.
- SLO burn rate.
- Policy violation hoặc admission rejection.
- Provider 429/5xx rate.
- Telemetry completeness.

### 10.1. Baseline comparison

So sánh cohort mới với baseline trước update và control cohort chưa nhận update. Chỉ nhìn số lỗi tuyệt đối có thể gây hiểu nhầm khi traffic thay đổi. Dùng tỷ lệ theo request hoặc workload activity.

### 10.2. Stop conditions

Ví dụ:

- Error rate tăng hơn ngưỡng trong một cửa sổ liên tiếp.
- SLO burn rate vượt mức cho phép.
- Readiness failure vượt số lượng.
- Admission rejection tăng đột biến.
- Provider quota bị exhausted.
- Telemetry mất khiến không thể xác minh.
- Một critical service báo regression.

Stop conditions cần được định nghĩa trước khi rollout và áp dụng tự động nếu có thể.

### 10.3. Pause không đồng nghĩa rollback

Khi gate fail, bước đầu có thể là pause để ngăn cohort tiếp theo. Rollback chỉ thực hiện sau khi xác định revision cũ còn tương thích và rollback an toàn. Với breaking change hoặc migration, roll-forward có thể phù hợp hơn.

## 11. Rollback và roll-forward

Rollback đưa consumer về config revision trước đó. Roll-forward phát hành revision mới để sửa vấn đề. Lựa chọn phụ thuộc loại thay đổi và side effect.

### 11.1. Rollback declarative config

Nếu thay đổi chỉ ảnh hưởng desired state và revision cũ còn tương thích, controller có thể apply revision cũ. Cần ghi:

- Revision trước và sau.
- Consumer đã rollback.
- Thời điểm và lý do.
- Health sau rollback.
- Consumer không rollback được và lý do.

### 11.2. Rollback không luôn đảo ngược side effect

Ví dụ:

- Database schema đã migrate.
- Secret cũ đã revoke.
- Certificate trust anchor đã thay đổi.
- Resource đã bị xóa.
- Policy đã từ chối request và gây side effect downstream.

Trong các trường hợp này, cần compensation hoặc roll-forward. Migration nên dùng expand-and-contract; credential rotation cần overlap có thời hạn; trust change cần dual trust window nếu an toàn.

### 11.3. Rollback theo cohort

Không nhất thiết rollback mọi consumer nếu chỉ một cohort bị ảnh hưởng. Có thể rollback cohort lỗi, giữ cohort ổn định ở revision mới và pause phần còn lại. Tuy nhiên, cần kiểm tra compatibility giữa các cohort và dependency dùng chung.

### 11.4. Rollback plan trước khi apply

Mỗi change plan cần ghi rollback target, prerequisites, automation, expected duration và điều kiện không thể rollback. Nếu chưa có phương án phục hồi, change có thể cần staged rollout chặt hơn hoặc approval bổ sung.

## 12. Drift detection và observed state

Desired config có thể khác trạng thái thực tế do:

- Manual change ngoài GitOps/controller.
- Controller sync thất bại.
- Workload không restart hoặc reload.
- Consumer không hỗ trợ schema mới.
- Config cache chưa hết hạn.
- Một cluster offline hoặc bị partition.
- Policy chặn apply.

IDP cần phân biệt:

- Desired revision: revision được yêu cầu.
- Applied revision: revision controller đã apply.
- Observed revision: revision workload/runtime đang dùng.
- Verified revision: revision đã vượt qua health checks.

Không đánh dấu rollout hoàn tất chỉ vì config repository đã merge. Cần xác minh trạng thái thực tế.

### 12.1. Drift remediation

Khi phát hiện drift, có thể:

- Reconcile về desired state.
- Tạo exception có thời hạn.
- Tạm dừng rollout nếu drift ảnh hưởng an toàn.
- Mở incident hoặc task cho owner.
- Loại consumer khỏi cohort nếu không thể xác minh.

Không tự động ghi đè manual change nhạy cảm nếu chưa có policy và audit rõ.

## 13. Approval và separation of duties

Bulk update có thể ảnh hưởng nhiều service nên cần approval theo phạm vi và mức rủi ro.

| Thay đổi | Kiểm soát gợi ý |
|---|---|
| Dev-only config, backward compatible | Owner review hoặc auto-approve |
| Shared staging config | Platform owner review |
| Production runtime defaults | Staged approval và canary |
| Security baseline hoặc network policy | Security review và dry-run |
| CA/trust configuration | PKI/security approval và rollout plan |
| Organization-wide breaking change | Change approval, impact snapshot và migration plan |

### 13.1. Approval gắn với snapshot

Approval phải tham chiếu config revision, selector, target snapshot và policy version. Nếu một trong các thành phần thay đổi sau approval, hệ thống cần re-evaluate hoặc yêu cầu approval mới.

### 13.2. Separation of duties

Người tạo config change không nên tự phê duyệt rollout production có blast radius lớn nếu policy yêu cầu review độc lập. Người phê duyệt cần xem diff, impact preview, compatibility report, canary plan và rollback plan.

### 13.3. Emergency rollout

Security fix khẩn cấp có thể cần ưu tiên cao hơn rollout thông thường. Emergency path vẫn phải ghi owner, lý do, scope, health gates, audit và hậu kiểm. Không dùng emergency flag để bỏ qua target validation.

## 14. API và workflow cho bulk configuration update

IDP có thể cung cấp workflow theo các trạng thái:

Draft → Validated → Previewed → Approved → Canary → RollingOut → Verifying → Completed

Các trạng thái khác:

- Rejected: policy hoặc approval từ chối.
- Paused: rollout tạm dừng.
- Failed: rollout không thể tiếp tục.
- RollingBack: đang phục hồi cohort.
- PartiallyCompleted: một phần consumer chưa áp dụng được.
- Superseded: change plan được thay bằng revision mới.

### 14.1. Ví dụ API tạo change plan

~~~http
POST /platform/v1/config-changes
Content-Type: application/json
Idempotency-Key: cfg-change-java-4.2.0
~~~

~~~json
{
  "configId": "java-service-baseline",
  "targetRevision": "sha256:abcd1234...",
  "selector": {
    "domain": ["commerce"],
    "environment": ["development", "staging"],
    "runtimeVersion": ">=21"
  },
  "rollout": {
    "strategy": "canary-waves",
    "canaryServices": 2,
    "maxConcurrentWorkloads": 4,
    "observationWindow": "20m"
  },
  "healthGates": {
    "maxErrorRateIncrease": "1%",
    "maxUnavailable": 1,
    "requireSloHealthy": true
  },
  "rollback": {
    "targetRevision": "sha256:prev9876...",
    "automaticOnCriticalGateFailure": true
  }
}
~~~

Server cần xác minh principal, config ownership, scope ceiling, selector, revision signature, compatibility và policy. Client không được tự khai báo approval hoặc owner để vượt kiểm soát.

### 14.2. Tách preview khỏi apply

Preview tạo target snapshot và execution plan. Apply tham chiếu đúng preview ID, revision và policy version. Nếu snapshot hết hạn hoặc inventory thay đổi, yêu cầu preview mới.

### 14.3. Idempotency

Mỗi config change có ID ổn định. Retry API không được tạo hai rollout song song. Controller phải reconcile operation state thay vì chạy lại toàn bộ side effect.

## 15. Controller và kiến trúc rollout

Một kiến trúc tham khảo:

~~~mermaid
flowchart TD
    A["Config author"] --> B["Config registry"]
    B --> C["Schema and compatibility validation"]
    C --> D["Impact preview and target snapshot"]
    D --> E["Approval and policy"]
    E --> F["Rollout controller"]
    F --> G["Cohort scheduler"]
    G --> H["GitOps / Config controller"]
    H --> I["Workloads"]
    I --> J["Runtime health and observed revision"]
    J --> K{"Health gates"}
    K -- "Pass" --> L["Next cohort"]
    K -- "Fail" --> M["Pause / rollback / roll-forward"]
    L --> N["Completion and audit record"]
    M --> N
~~~

### 15.1. Desired state store

Lưu config revision và binding theo service/environment. Store cần hỗ trợ version history, audit và query theo consumer.

### 15.2. Rollout controller

Controller quản lý state machine, cohort progression, concurrency, retry, pause và rollback. Nó cần reconcile sau restart để không mất tiến độ hoặc apply trùng.

### 15.3. Config delivery

Có thể dùng GitOps, API pull, sidecar/agent hoặc platform controller. Dù cách nào, cần có applied revision và observed revision để xác minh.

### 15.4. Reconciliation

Controller định kỳ so sánh desired state với observed state. Nếu consumer offline, rollout phải hiển thị pending/unknown thay vì completed. Khi consumer trở lại, controller tiếp tục theo policy và snapshot validity.

## 16. Bảo vệ rollout khỏi lỗi vận hành

### 16.1. Retry và rate limit

Config apply có thể gọi Kubernetes API, cloud API hoặc provider endpoint. Dùng retry có backoff/jitter, rate limit và idempotency. Không retry vô hạn khi policy validation hoặc schema check thất bại.

### 16.2. Queue và backpressure

Nếu consumer count lớn, queue giúp điều tiết. Đặt max queue age, concurrency và cancellation. Khi rollout bị pause, không tiếp tục enqueue hàng nghìn operation mới.

### 16.3. Lease và ownership

Chỉ một rollout controller nên điều phối cùng một config change/consumer scope tại một thời điểm. Dùng lease hoặc compare-and-swap revision để tránh hai rollout cạnh tranh ghi đè lẫn nhau.

### 16.4. Freeze window

Một số service hoặc environment có deployment freeze trong incident, peak traffic hoặc business event. Selector và policy cần tôn trọng freeze window, trừ emergency path được phê duyệt.

### 16.5. Partial failure

Bulk rollout có thể hoàn tất một phần. Ghi trạng thái theo từng consumer và tổng hợp ở change plan. Không đánh dấu toàn bộ Completed nếu còn consumer pending hoặc failed ngoài policy cho phép.

## 17. Security và integrity của cấu hình

Cấu hình dùng chung có thể thay đổi quyền truy cập, network, secret binding và trust. Cần bảo vệ cả nội dung lẫn quy trình phát hành.

- Chỉ config owner hoặc pipeline được phép tạo revision.
- Ký bundle hoặc lưu digest để xác minh integrity.
- Bảo vệ branch/repository và required reviews.
- Không chứa secret value trong config bundle.
- Dùng secret reference và workload identity.
- Kiểm tra policy trước khi rollout.
- Ghi audit mọi thay đổi selector, target snapshot, approval và rollout.
- Tách quyền config author, approver và operator.
- Giới hạn ai có thể thay đổi rollout scope.
- Giữ version history và provenance của bundle.

### 17.1. Config injection

Nếu selector, template variable hoặc config source có thể nhận input không tin cậy, validate và escape theo đúng format. Không nội suy trực tiếp input vào shell command, YAML template hoặc policy expression mà không kiểm tra.

### 17.2. Secret rotation trong bulk update

Nếu config change thay secret reference, cần phối hợp secret manager và consumer rollout. Cấp secret version mới, cập nhật binding, verify consumer rồi revoke version cũ theo overlap policy. Rollback config không thể làm secret cũ hoạt động lại nếu nó đã bị revoke.

## 18. Observability và báo cáo rollout

Mỗi change plan cần dashboard cho:

- Target count, eligible count và excluded count.
- Consumer state theo cohort.
- Desired/applied/observed/verified revision.
- Rollout duration và queue age.
- Apply success/failure rate.
- Restart, unavailable replica và health gates.
- Error rate, latency và SLO burn rate.
- Drift count.
- Retry, throttling và controller errors.
- Rollback/roll-forward status.

### 18.1. Metrics gợi ý

| Metric | Ý nghĩa |
|---|---|
| config_change_targets | Số consumer trong snapshot |
| config_change_applied_total | Số consumer đã apply revision |
| config_change_failed_total | Số consumer apply thất bại |
| config_rollout_duration_seconds | Thời gian rollout |
| config_rollout_queue_age_seconds | Tuổi operation đang chờ |
| config_revision_drift | Consumer lệch desired revision |
| config_health_gate_failures_total | Số lần health gate fail |
| config_rollback_total | Số lần rollback |
| config_rollback_duration_seconds | Thời gian rollback |
| config_compatibility_rejections_total | Consumer bị loại do incompatibility |

Không dùng raw service ID hoặc workload ID làm label nếu số lượng lớn và không có giới hạn. Dùng dashboard/query theo catalog hoặc log/traces để drill down.

### 18.2. Change report

Sau rollout, report nên ghi revision, target snapshot, policy version, approvals, cohort results, exceptions, observed revision và unresolved consumers. Đây là bằng chứng để audit và lập kế hoạch adoption tiếp theo.

## 19. Ví dụ end-to-end: cập nhật Java runtime baseline

Platform team cần cập nhật java-service-baseline từ 4.1.0 lên 4.2.0 để đổi default memory request, timeout và telemetry agent.

**Bước 1: Phát hành revision.** Config owner tạo bundle 4.2.0, giữ schema tương thích với consumer 3.x và ký revision.

**Bước 2: Validate.** Pipeline kiểm tra schema, policy, compatibility matrix và render config cho các runtime profile.

**Bước 3: Impact preview.** IDP tìm các service Java 21 trong Commerce development/staging đang dùng 4.0.x hoặc 4.1.x. Preview phát hiện 42 service, trong đó 4 service bị loại do incompatibility, criticality hoặc incident freeze.

**Bước 4: Approval.** Platform owner duyệt preview snapshot, diff, rollout waves, health gates và rollback target.

**Bước 5: Canary.** Hai service đại diện được cập nhật trước. Controller giới hạn tối đa bốn workload đồng thời, theo dõi restart, latency, error rate và SLO trong observation window.

**Bước 6: Expand.** Khi canary đạt gate, controller tiếp tục các wave còn lại. Nếu một cluster bị quá tải, queue dừng cấp operation mới cho cluster đó.

**Bước 7: Pause khi có regression.** Một service có error rate tăng vượt ngưỡng. Controller pause wave tiếp theo, đánh dấu service lỗi và thu thập applied/observed revision.

**Bước 8: Rollback có chọn lọc.** Nếu lỗi do memory default, rollback cohort bị ảnh hưởng về 4.1.0; các service đã ổn định có thể giữ 4.2.0 nếu compatibility và dependency cho phép. Config owner tạo hotfix 4.2.1.

**Bước 9: Resume.** Sau khi hotfix qua validation và canary, rollout tiếp tục từ consumer còn lại. Snapshot được cập nhật nếu membership đã thay đổi và cần approval lại.

**Bước 10: Verify.** IDP xác nhận desired, applied và observed revision cho từng consumer; các service không online được giữ trạng thái pending. Change report ghi đầy đủ kết quả và ngoại lệ.

~~~mermaid
sequenceDiagram
    participant Owner as Config Owner
    participant Registry as Config Registry
    participant IDP as IDP Change Service
    participant Approver as Platform Approver
    participant RC as Rollout Controller
    participant W as Workloads
    participant Obs as Observability
    Owner->>Registry: Publish bundle 4.2.0
    Registry-->>IDP: Revision and digest
    IDP->>IDP: Validate schema and compatibility
    IDP->>IDP: Build target snapshot and dry-run
    IDP->>Approver: Impact report and rollout plan
    Approver-->>IDP: Approve snapshot
    IDP->>RC: Start canary cohort
    RC->>W: Apply revision 4.2.0
    W-->>RC: Applied/observed status
    RC->>Obs: Evaluate health gates
    Obs-->>RC: Canary passes
    RC->>W: Apply next wave
    W-->>RC: One service regresses
    RC->>RC: Pause rollout
    RC->>W: Roll back affected cohort
    RC-->>IDP: Partial result and change report
~~~

Ví dụ cho thấy rollout có thể tiếp tục một phần, pause và rollback theo cohort. Mọi quyết định phụ thuộc compatibility, dependency và health evidence chứ không chỉ trạng thái apply của controller.

## 20. Những sai lầm thường gặp

- **Sửa cấu hình dưới cùng version:** mất khả năng tái lập và rollback chính xác.
- **Không có consumer inventory:** không biết ai sẽ bị ảnh hưởng.
- **Selector dựa trên label không tin cậy:** workload có thể tự đưa mình vào hoặc né cohort.
- **Không tạo impact preview:** phát hiện scope quá rộng sau khi đã apply.
- **Preview và apply dùng target set khác nhau:** approval không còn áp dụng cho đúng phạm vi.
- **Rollout đồng thời toàn bộ workload:** tăng blast radius và tải đột biến.
- **Chọn canary không đại diện:** lỗi chỉ xuất hiện ở runtime hoặc dependency chưa được thử.
- **Không đặt health gates:** rollout tiếp tục dù SLO đang xấu đi.
- **Chỉ nhìn desired state:** không biết workload thực tế đã nhận revision chưa.
- **Rollback mọi consumer:** có thể làm các cohort ổn định bị ảnh hưởng thêm.
- **Giả định rollback đảo ngược migration/rotation:** side effect vẫn tồn tại.
- **Không giới hạn concurrency theo cluster:** nhiều rollout riêng lẻ cộng lại gây outage.
- **Retry vô hạn khi provider throttling:** kéo dài sự cố và cạn worker.
- **Không xử lý partial failure:** change plan báo thành công dù consumer còn pending.
- **Không có owner cho excluded consumers:** service bị bỏ lại không được xử lý.
- **Không audit approval và snapshot:** khó giải thích vì sao workload nhận update.

## 21. Checklist thiết kế

Trước khi phát hành bulk config change, hãy xác nhận:

- [ ] Config có owner, ID, version, digest và schema version.
- [ ] Revision đã phát hành là immutable.
- [ ] Compatibility range và migration strategy được xác định.
- [ ] Consumer inventory bao gồm desired và observed state.
- [ ] Selector chỉ dùng thuộc tính authoritative.
- [ ] Include/exclude và scope ceiling được validate.
- [ ] Impact preview hiển thị target, exclusions và expected side effects.
- [ ] Preview snapshot được gắn với approval và policy version.
- [ ] Dry-run kiểm tra schema, policy, diff và compatibility.
- [ ] Canary cohort có tính đại diện.
- [ ] Rollout chia wave và giới hạn concurrency theo cluster/provider.
- [ ] Health gates và stop conditions được định nghĩa trước.
- [ ] Controller hỗ trợ pause, resume và reconcile sau restart.
- [ ] Desired, applied, observed và verified revision được phân biệt.
- [ ] Rollback target và non-reversible side effects được ghi rõ.
- [ ] Partial failure và pending consumer có trạng thái riêng.
- [ ] Secret/trust changes có workflow phối hợp phù hợp.
- [ ] Approval tách biệt author/operator theo risk.
- [ ] Audit ghi revision, snapshot, selector, approvals và outcomes.
- [ ] Dashboard theo dõi drift, rollout health, SLO và rollback.

## 22. Lộ trình triển khai trong IDP

1. **Chuẩn hóa config registry:** định danh config, version, digest, schema, owner và lifecycle.
2. **Xây consumer inventory:** liên kết config binding với service, environment và workload.
3. **Thiết kế selector contract:** allow-list attribute, authoritative source và scope ceiling.
4. **Tạo impact preview:** snapshot target set, diff, compatibility và side effects.
5. **Chuẩn hóa rollout state machine:** draft, validate, preview, approve, canary, waves, verify và complete.
6. **Triển khai concurrency controls:** queue, per-cluster limits, fairness và backpressure.
7. **Đưa health gates vào controller:** SLO, availability, error rate, resource saturation và policy violations.
8. **Bổ sung rollback/recovery:** revision history, cohort rollback, compensation và roll-forward.
9. **Tích hợp GitOps/runtime observation:** xác nhận applied và observed revision.
10. **Bổ sung governance:** approval, audit, emergency path và exception expiry.
11. **Đo lường và cải tiến:** theo dõi adoption, drift, rollout failure, recovery time và unresolved consumers.

Nên bắt đầu với một cấu hình runtime backward-compatible ở development/staging. Sau khi inventory, preview, canary và observed-state verification hoạt động tốt, mở rộng sang production và các cấu hình có tác động bảo mật hoặc trust. Những thay đổi breaking cần migration plan riêng và adoption deadline rõ.

## 23. Kết luận

Cập nhật hàng loạt cấu hình dùng chung an toàn cần kết hợp versioning, inventory, selector, impact preview, compatibility, staged rollout, health gates và recovery. Version bất biến giúp biết chính xác nội dung; consumer registry xác định đối tượng bị ảnh hưởng; snapshot gắn approval với phạm vi; canary và wave rollout giới hạn blast radius; observed-state verification xác nhận workload thực sự dùng revision mới.

Rollback cần được thiết kế theo loại thay đổi vì config revision không thể tự đảo ngược mọi side effect. Khi IDP có controller điều phối, giới hạn concurrency, phát hiện drift và báo cáo theo từng consumer, platform team có thể cập nhật chuẩn dùng chung trên quy mô lớn mà vẫn giữ được khả năng kiểm soát, giải thích và phục hồi.
