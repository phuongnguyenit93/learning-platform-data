# Thiết kế môi trường thực hành tái hiện được các giai đoạn triển khai

> **Chương:** Kiểm thử chiến lược  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định các đặc tính làm cho môi trường thực hành có thể tái tạo giữa các lần chạy và giữa các thành viên trong nhóm.
2. Thiết kế các tầng môi trường từ local, integration, ephemeral đến staging/pre-production.
3. Khai báo hạ tầng, ứng dụng, cấu hình và dependency bằng mã, có version và có thể dựng lại.
4. Pin image digest, tool version, chart, provider và dữ liệu đầu vào để tránh thay đổi ngoài ý muốn.
5. Tạo dữ liệu seed/snapshot an toàn, có thể reset và đại diện cho các tình huống cần kiểm thử.
6. Cô lập namespace, database schema, queue, bucket, credentials và traffic giữa các lần thực hành.
7. Mô phỏng Recreate, Rolling Update, Blue-Green và Canary với cùng một artifact và cùng bộ dữ liệu.
8. Thu thập health check, metric, log, trace và sự kiện rollout theo từng release.
9. Tái hiện lỗi, pause, rollback, data compatibility và các điều kiện cạnh tranh một cách có kiểm soát.
10. Định nghĩa tiêu chí chấp nhận, cleanup, chi phí và runbook cho môi trường thực hành.

## 1. Môi trường thực hành tái hiện được là gì?

Một môi trường thực hành tái hiện được cho phép người học hoặc pipeline dựng lại một bối cảnh kiểm thử với các đầu vào, cấu hình, phiên bản và trạng thái dữ liệu đã biết. Khi chạy lại cùng một kịch bản, kết quả quan sát phải đủ tương đồng để có thể so sánh và giải thích.

"Tái hiện được" không có nghĩa mọi request đều trả cùng thời gian xử lý hoặc hệ thống phân tán luôn có cùng lịch scheduling. Nó có nghĩa ta kiểm soát được những yếu tố quan trọng, ghi nhận được những yếu tố biến động và không để các thay đổi ngầm làm sai kết luận.

Ví dụ, một bài Canary cần:
- Cùng image digest của stable và candidate.
- Cùng cấu hình baseline và candidate.
- Dữ liệu seed có kích thước và phân bố đã biết.
- Traffic generator có profile, duration và seed rõ ràng.
- Cùng routing implementation và policy.
- Dashboard có filter theo release/version.
- Guardrail và ngưỡng promotion được khai báo.
- Có cách reset dữ liệu, traffic và resource giữa các lần chạy.

Nếu lần đầu candidate nhận dữ liệu nhỏ, lần sau nhận dữ liệu lớn hơn, hoặc gateway controller đã đổi version, ta không thể quy kết khác biệt kết quả chỉ do code release.

**Một lần thực hành có thể tái hiện cần biết rõ: artifact nào, môi trường nào, cấu hình nào, dữ liệu nào, traffic nào, thời điểm nào và tiêu chí đánh giá nào.**

## 2. Xác định phạm vi của môi trường trước khi dựng

### 2.1. Môi trường cần kiểm chứng điều gì?

Không phải mọi bài thực hành đều cần một bản sao production đầy đủ. Hãy bắt đầu từ câu hỏi cần trả lời:

| Mục tiêu kiểm thử | Thành phần cần mô phỏng | Bằng chứng cần thu |
|---|---|---|
| Kiểm tra startup/readiness | Runtime, config, dependency tối thiểu | Startup time, readiness, restart |
| Kiểm tra Rolling Update | Controller, replicas, probes, Service | Availability, rollout duration, version skew |
| Kiểm tra Blue-Green | Hai backend, routing/cutover, shared data | Cutover time, rollback time, consistency |
| Kiểm tra Canary | Traffic split, stable/candidate, telemetry | Actual traffic share, error/latency theo version |
| Kiểm tra database migration | Database, schema cũ/mới, app version | Migration duration, lock, data integrity |
| Kiểm tra rollback | Artifact cũ, config, state đã thay đổi | Recovery time, data compatibility |
| Kiểm tra concurrency | Nhiều pipeline hoặc release cùng scope | Lock/queue behavior, lost update |
| Kiểm tra failure | Dependency hoặc instance bị lỗi có chủ đích | Detection time, pause/rollback decision |

### 2.2. Chọn mức độ tương đồng cần thiết

Có thể chia thành ba mức:

- **Functional fidelity:** API, contract, config và behavior chính giống môi trường đích; thích hợp cho unit/integration và bài học cơ bản.
- **Operational fidelity:** topology, controller, routing, health, metrics, autoscaling và dependency gần với production; cần cho rollout/rollback thực hành.
- **Capacity fidelity:** tải, dữ liệu, quota, network và resource gần với production; cần cho capacity/performance test.

Một môi trường có thể đủ functional fidelity nhưng không đủ capacity fidelity. Ví dụ local cluster chạy được Canary nhưng không thể đại diện cho latency của multi-region gateway hoặc quota production.

Không cần mô phỏng mọi thứ. Cần ghi rõ giới hạn nào được chấp nhận để người học không suy rộng kết quả quá mức.

### 2.3. Viết một Environment Contract

Trước khi tạo resource, định nghĩa hợp đồng môi trường:

- Tên và mục tiêu môi trường.
- Workload/service được kiểm thử.
- Kubernetes/cloud version và region.
- Artifact digest và dependency version.
- Network topology và routing implementation.
- Config schema và secret references.
- Database engine/version, schema và seed dataset.
- Queue/topic, bucket và external service.
- Traffic profile, duration và seed.
- Observability stack và dashboard.
- Quota/resource budget.
- Reset/cleanup procedure.
- Giới hạn không được mô phỏng.

Environment Contract giúp hai lần chạy có thể so sánh và giúp người review biết kết quả có thể áp dụng tới đâu.

## 3. Các tầng môi trường nên có

### 3.1. Local development

Dùng cho vòng lặp nhanh:
- Unit test và component test.
- Kiểm tra cấu hình.
- Chạy service cùng mock/stub dependency.
- Kiểm tra manifest cơ bản.
- Thử một thao tác deploy đơn giản.

Local thường không phù hợp để kết luận về load balancer, autoscaling, network policy production hoặc latency thực tế.

### 3.2. Integration environment

Dùng để kiểm tra tương tác giữa nhiều thành phần:
- API và database.
- Worker và queue.
- Service discovery.
- Authentication/authorization.
- Contract giữa producer/consumer.
- Migration và compatibility.

Nên có dataset tổng hợp và namespace/schema riêng cho từng pipeline nếu chạy song song.

### 3.3. Ephemeral environment theo pull request

Ephemeral environment được tạo cho một pull request, branch hoặc bài thực hành rồi hủy sau khi hoàn tất.

Ưu điểm:
- Mỗi lần chạy có scope riêng.
- Tránh người học ghi đè môi trường của nhau.
- Có thể thử migration/config mà không làm ảnh hưởng bài khác.
- Dễ gắn kết quả với commit và release ID.

Hạn chế:
- Tốn thời gian/cost tạo resource.
- Cần cleanup khi pipeline bị hủy.
- Không phải dependency nào cũng có thể tạo ephemeral.
- Database snapshot lớn có thể làm môi trường khởi tạo chậm.

Định danh nên chứa run ID duy nhất, không chỉ tên branch có thể bị tái sử dụng.

### 3.4. Shared staging

Staging dùng chung để xác minh integration và vận hành trên cấu hình gần production. Vì nhiều team có thể cùng dùng, cần:
- Deployment queue hoặc lock theo service/scope.
- Lịch sử release.
- Namespace/schema riêng khi có thể.
- Chính sách cleanup.
- Quyền hạn và audit.
- Cơ chế tránh thay đổi đồng thời cùng một route hoặc database.

Staging dùng chung không nên là nơi người học tự ý thử mọi lỗi phá hủy.

### 3.5. Pre-production

Pre-production phục vụ rehearsal cuối trước production:
- Cùng artifact digest dự kiến promote.
- Cùng loại controller, routing và policy.
- Cùng schema/protocol compatibility.
- Tương đồng về network/IAM.
- Load/capacity gần thực tế trong giới hạn.
- Runbook, rollback và alert đã được thử.

Pre-production vẫn có thể khác production về scale, dữ liệu và quota. Khác biệt phải được ghi rõ.

### 3.6. Bản đồ môi trường

```mermaid
flowchart LR
    A[Local] --> B[Integration]
    B --> C[Ephemeral PR environment]
    C --> D[Shared staging]
    D --> E[Pre-production rehearsal]
    E --> F[Production]
    C -. cleanup .-> X[Destroy ephemeral resources]
    D -. reset .-> Y[Restore baseline]
```

Không phải thay đổi nào cũng cần đi qua tất cả tầng. Pipeline chọn tầng theo rủi ro, nhưng artifact và bằng chứng cần nối được giữa các stage.

## 4. Infrastructure as Code và cấu trúc repository

### 4.1. Mọi thành phần quan trọng cần khai báo được

Infrastructure as Code (IaC) giúp dựng môi trường từ mô tả có version. Có thể dùng:
- Terraform/OpenTofu cho cloud resource.
- Kubernetes manifests/Kustomize/Helm cho cluster resource.
- Operator/Custom Resource cho service cần controller.
- Docker Compose cho local integration.
- Script seed/reset có kiểm soát.
- Pipeline configuration để thực hiện stage.

Không nên phụ thuộc vào thao tác thủ công không được ghi lại như click console để sửa route hoặc tạo secret.

### 4.2. Tách base và overlay

Ví dụ cấu trúc repository:

```text
deployment-lab/
  app/
    base/
      deployment.yaml
      service.yaml
      configmap.yaml
    overlays/
      local/
      integration/
      staging/
      preprod/
  platform/
    namespaces/
    quotas/
    network-policies/
    gateway/
  data/
    schema/
    migrations/
    seed/
    reset/
  tests/
    smoke/
    rollout/
    traffic/
    compatibility/
  observability/
    dashboards/
    alerts/
  scenarios/
    recreate/
    rolling/
    blue-green/
    canary/
  environment-contract.yaml
```

Base chứa cấu hình chung. Overlay chỉ thay đổi khác biệt có chủ đích như replica count, hostname, resource limit hoặc dependency endpoint.

Không tạo một bản manifest độc lập cho mỗi môi trường rồi để chúng drift theo thời gian.

### 4.3. Pin version và artifact

Để tái hiện:
- Pin container image bằng digest, không chỉ tag mutable.
- Pin Helm chart version.
- Pin Terraform/provider version.
- Pin Kubernetes API version/cluster version.
- Pin test tool và traffic generator.
- Ghi commit SHA và build provenance.
- Ghi schema/migration version.
- Ghi config revision và feature flag revision.

Ví dụ:

```yaml
release:
  id: catalog-lab-2026-11-30-r17
  source_commit: 7c1d8a4
  image: registry.example.com/catalog-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  config_revision: catalog-config-v8
  schema_version: 12
  environment: ephemeral-pr-482
  scenario: canary-10-percent
```

Digest minh họa không phải image thật. Trong thực hành, pipeline phải lấy digest từ build result và xác minh artifact đó được dùng xuyên suốt các stage.

### 4.4. Không build lại artifact ở mỗi stage

Nếu staging dùng image được build lại từ source còn production dùng một image khác có cùng tag, kết quả rehearsal không còn gắn chắc với artifact sẽ phát hành.

Quy trình nên là:
1. Build một artifact immutable.
2. Kiểm thử artifact đó.
3. Promote cùng digest qua các environment.
4. Thay config/environment binding có kiểm soát.
5. Lưu evidence theo digest và config revision.

Build once, promote many giúp tách khác biệt do code khỏi khác biệt do environment.

## 5. Cấu hình môi trường và secret

### 5.1. Cấu hình cần khai báo rõ

Tách:
- Application config.
- Environment-specific config.
- Feature flags.
- Routing policy.
- Resource policy.
- Secret references.

Không nhúng secret thật vào Git, image, manifest mẫu hoặc log. Dùng secret manager hoặc cơ chế quản lý secret của nền tảng.

### 5.2. Secret test

Môi trường thực hành nên có:
- Credential riêng cho từng environment/run khi khả thi.
- Scope quyền tối thiểu.
- Thời hạn và rotation.
- Không tái sử dụng credential production.
- Không dump secret trong pipeline output.
- Cleanup/revoke khi ephemeral environment bị hủy.

Nếu bài cần mô phỏng rotation, tạo credential test có overlap và có thể thu hồi, không dùng khóa production.

### 5.3. Config revision

Mỗi lần chạy ghi lại:
- Desired config revision.
- Config được phân phối.
- Config app đã validate.
- Active config revision theo instance.
- Feature flag revision.
- Secret version/reference (không phải secret value).

Khi test rollout, phải biết stable và candidate đang dùng cấu hình nào. Nếu config đổi giữa hai lần chạy, không thể quy kết regression chỉ do image.

## 6. Dữ liệu kiểm thử có thể reset và có ý nghĩa

### 6.1. Dùng dữ liệu tổng hợp

Không sao chép production data nguyên trạng vào môi trường học tập. Dùng synthetic data hoặc dữ liệu đã được khử định danh và phê duyệt.

Dataset cần có:
- Số lượng record được xác định.
- Phân bố giá trị đại diện.
- Edge cases.
- Record hợp lệ/không hợp lệ.
- Quan hệ khóa ngoại.
- Trạng thái nghiệp vụ.
- Dữ liệu lớn để kiểm tra migration/performance nếu cần.
- Expected result hoặc invariant.

### 6.2. Seed có deterministic input

Ví dụ seed pseudocode:

```text
seed = 20261130
dataset_version = "catalog-fixture-v3"

reset_schema()
generate_customers(seed, count=1000)
generate_products(seed, count=5000)
generate_orders(seed, count=2000)
apply_migrations(target_schema_version=12)
record_fixture(dataset_version, seed)
```

Cùng seed và fixture version giúp tạo cùng phân bố dữ liệu. Tuy nhiên, nếu generator phụ thuộc thời gian hiện tại, random library version hoặc external API, kết quả vẫn có thể thay đổi. Pin những dependency đó hoặc inject clock/test input.

### 6.3. Snapshot và reset

Có thể dùng:
- Database snapshot đã chuẩn bị.
- Schema clone.
- Migration từ empty database.
- Fixture generator.
- Object storage prefix riêng.
- Queue/topic riêng cho từng run.
- Checkpoint store riêng.

Chọn phương pháp theo bài kiểm thử:
- Migration test cần bắt đầu từ schema version cũ.
- Rollback test cần dữ liệu đã được candidate ghi.
- Canary test cần đủ volume và phân bố.
- Blue-Green test cần state replication hoặc snapshot restore.
- Recreate test cần kiểm tra state tồn tại ngoài process.

### 6.4. Data reset phải có điều kiện bảo vệ

Reset script cần:
- Xác minh environment/run ID.
- Chỉ tác động schema/database/bucket test được chỉ định.
- Kiểm tra namespace hoặc account.
- Có dry-run hoặc preview.
- Ghi log resource bị reset.
- Từ chối khi target không mang label test/ephemeral.
- Không chứa lệnh xóa wildcard không giới hạn.

Không dùng chung database hoặc bucket với production. Không để cleanup job có quyền rộng hơn mức cần thiết.

## 7. Cô lập tài nguyên giữa các lần thực hành

### 7.1. Kubernetes namespace

Một namespace riêng cho mỗi run giúp cô lập phần lớn namespaced resource:
- Deployment/StatefulSet/Job.
- Service/ConfigMap/Secret.
- ServiceAccount/Role/RoleBinding.
- NetworkPolicy.
- ResourceQuota/LimitRange.

Namespace không phải ranh giới bảo mật tuyệt đối. Cluster-scoped resource, node resource, shared ingress, storage class, CRD và quyền cluster-wide vẫn có thể ảnh hưởng nhiều run.

### 7.2. ResourceQuota và LimitRange

Ví dụ quota cho một môi trường thực hành:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-budget
  namespace: lab-pr-482
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
    pods: "30"
    services: "10"
    persistentvolumeclaims: "5"
```

Quota giúp ngăn một bài thực hành vô tình tiêu thụ hết tài nguyên cluster. Cần chọn giá trị phù hợp với node capacity và workload; quota không tạo ra capacity mới.

LimitRange có thể đặt default request/limit để Pod không khai báo tài nguyên không bị chạy ngoài budget. Kiểm tra tổng resource request của stable và candidate trong Blue-Green.

### 7.3. NetworkPolicy và identity

Mỗi run chỉ nên truy cập:
- Dependency test được chỉ định.
- DNS cần thiết.
- Image registry.
- Observability endpoint.
- Control plane/API cần cho pipeline.

Dùng NetworkPolicy và service identity nếu cluster hỗ trợ. Không cho namespace thực hành truy cập tùy ý tới production database, metadata endpoint hoặc internal admin service.

### 7.4. Cô lập dependency ngoài cluster

Nếu nhiều namespace dùng chung một database/queue:
- Cấp schema/database riêng.
- Cấp topic/subscription riêng.
- Cấp bucket prefix riêng.
- Gắn run ID vào resource.
- Giới hạn quyền theo resource.
- Cleanup theo TTL.
- Kiểm tra shared quota và connection pool.

Namespace riêng nhưng cùng ghi vào một bảng hoặc cùng consume một queue vẫn có thể xung đột.

## 8. Mô phỏng topology và dependency

### 8.1. Chọn dependency thật hay mock?

| Dependency | Mock/stub phù hợp khi | Dependency thật cần khi |
|---|---|---|
| Database | Test logic và contract cơ bản | Migration, lock, transaction, query plan |
| Queue | Test handler logic | Ordering, retry, visibility, partition, DLQ |
| Gateway | Test application route đơn giản | Weighted routing, affinity, propagation |
| Secret manager | Test config parsing | IAM, rotation, refresh behavior |
| Object storage | Test business logic | Multipart, consistency, lifecycle, permissions |
| External API | Test failure path | Quota, latency, auth và contract thật |
| DNS/network | Unit/integration đơn giản | Private endpoint, egress, failover |

Mock giúp nhanh và deterministic nhưng không chứng minh behavior của nền tảng thật. Ghi rõ test nào dùng mock và test nào dùng dependency thật.

### 8.2. Giữ topology đủ giống cho mục tiêu

Đối với rollout test:
- Có stable và candidate backend riêng.
- Có Service/Gateway đúng loại.
- Có health/readiness probe.
- Có metrics theo version.
- Có dependency shared để quan sát compatibility.
- Có route/alias/trigger tương ứng với production.

Không nhất thiết tạo đủ multi-region nếu bài chỉ kiểm tra selector/rollout của một Deployment. Nhưng nếu bài học về region failover, local single-cluster không đủ fidelity.

### 8.3. Dependency fault injection

Có thể mô phỏng:
- Database latency tăng.
- Queue chậm hoặc redelivery.
- Candidate trả 5xx.
- Readiness fail.
- Pod bị terminate.
- Secret version sai.
- Route propagation delay.
- Network timeout.
- Resource saturation.

Fault injection chỉ chạy trong scope lab được cô lập, có thời gian kết thúc và có cách phục hồi rõ. Không chạy chaos experiment trên shared/prod environment khi chưa có phê duyệt phù hợp.

## 9. Chuẩn hóa traffic generator

### 9.1. Một traffic profile phải có version

Ghi:
- Request rate hoặc concurrency.
- Duration.
- Ramp-up/ramp-down.
- Payload distribution.
- User/tenant distribution.
- Think time.
- Retry behavior.
- Header/cookie/session policy.
- Random seed.
- Expected status distribution.

Ví dụ profile:

```yaml
traffic:
  profile: catalog-mixed-v2
  seed: 4815
  duration: 15m
  ramp:
    start_rps: 5
    target_rps: 100
    ramp_seconds: 120
  mix:
    search: 70
    detail: 20
    update: 10
  session:
    mode: stable-cookie
  assertions:
    max_error_rate: 0.01
    p95_latency_ms: 300
```

Đây là ví dụ test profile, không phải cấu hình của một load testing vendor. Ngưỡng phải dựa trên SLO/baseline của workload.

### 9.2. Phân biệt traffic synthetic và user traffic

Synthetic traffic cần label rõ để không trộn với metric business. Khi test Canary:
- Đo request stable và candidate riêng.
- Loại health check khỏi denominator hoặc báo riêng.
- Ghi logical request và retry attempt.
- Không dùng cùng một client identity nếu test cohort targeting.
- Giữ seed để tái hiện phân bố.

### 9.3. Đủ sample mới ra quyết định

Một tỷ lệ lỗi 0% trên 5 request không chứng minh candidate an toàn. Định nghĩa minimum sample, observation window và độ tin cậy phù hợp. Với traffic thấp, kéo dài cửa sổ hoặc dùng synthetic test có mục tiêu.

Không tăng Canary chỉ vì timer hết nếu sample chưa đủ hoặc telemetry bị thiếu.

## 10. Observability được dựng cùng môi trường

### 10.1. Theo dõi release identity

Mỗi log/metric/trace nên gắn metadata có cardinality hợp lý:
- service.
- environment.
- release ID.
- application version.
- image digest hoặc rút gọn digest.
- config revision.
- deployment strategy.
- traffic cohort/track.
- region/cluster.

Không gắn user ID, token hoặc raw payload vào metric label.

### 10.2. Dashboard tối thiểu

Một dashboard cho rollout cần:
- Request rate theo version.
- Error rate theo version.
- p50/p95/p99 latency.
- Saturation CPU/memory.
- Pod/instance readiness và restart.
- Dependency error/latency.
- Queue lag/retry/DLQ nếu event-driven.
- Actual traffic share.
- Deployment events và route changes.
- Config revision đang active.

### 10.3. Log và trace

Trace cần cho biết request đi qua stable hay candidate, gọi dependency nào và có retry hay không. Log cần giữ release ID để đối chiếu với rollout event.

Dùng cùng correlation ID xuyên qua gateway, service và worker nếu kiến trúc hỗ trợ. Không ghi secret hoặc dữ liệu cá nhân nhạy cảm trong log lab.

### 10.4. Alert test

Alert cần được thử:
- Candidate error rate vượt ngưỡng.
- Readiness không đạt.
- Canary traffic share không hội tụ.
- Database connection saturation.
- Queue lag tăng.
- Rollout timeout.
- Candidate không có telemetry.
- Stable capacity không đủ khi rollback.

Alert không có ý nghĩa nếu chỉ tồn tại trên dashboard mà không được kiểm tra bằng kịch bản.

## 11. Thiết kế lab để tái hiện Recreate

### 11.1. Mục tiêu

Người học quan sát:
- Khoảng trống availability khi dừng stable.
- Thời gian startup của candidate.
- Readiness và thời điểm Service có endpoint mới.
- Tác động tới request đang chạy.
- Hành vi retry của client.
- Rollback nếu candidate không Ready.

### 11.2. Thành phần

- Một service stateless có endpoint /health và /ready.
- Stable và candidate image khác version.
- Một Service hoặc gateway.
- Traffic generator chạy liên tục.
- Metrics/log có version.
- Script kiểm tra endpoint count.
- Một dependency đơn giản để đo reconnect nếu cần.

### 11.3. Kịch bản

1. Dựng stable và seed data.
2. Chạy traffic baseline.
3. Ghi availability/error/latency.
4. Dừng stable theo Recreate.
5. Deploy candidate.
6. Đo khoảng thời gian không có endpoint Ready.
7. Chờ candidate readiness và kiểm tra response version.
8. Nếu candidate lỗi, thực hành restore stable.
9. So sánh downtime và recovery time.

Không chỉ đo thời gian lệnh deploy hoàn tất. Đo từ request cuối cùng được stable phục vụ tới request đầu tiên candidate phục vụ thành công.

## 12. Thiết kế lab để tái hiện Rolling Update

### 12.1. Mục tiêu

Quan sát:
- Pod cũ/mới cùng tồn tại.
- maxSurge và maxUnavailable.
- Readiness ảnh hưởng rollout.
- Version skew.
- Availability trong quá trình thay Pod.
- Rollout pause/resume và rollback.

### 12.2. Thành phần

- Deployment có nhiều replica.
- Service selector ổn định.
- Image v1 và v2 có response version.
- Readiness/liveness probe.
- PDB nếu bài học có voluntary disruption.
- Traffic generator.
- Dashboard theo version.
- Cấu hình maxSurge, maxUnavailable, minReadySeconds, progressDeadlineSeconds.

### 12.3. Kịch bản

1. Dựng v1 và xác minh mọi replica Ready.
2. Chạy baseline.
3. Cập nhật Pod template sang v2.
4. Theo dõi ReplicaSet, Pod Ready và traffic version.
5. Thử candidate readiness fail trong lab.
6. Quan sát rollout dừng hoặc không tiến triển.
7. Khắc phục hoặc rollback.
8. Lặp lại với maxUnavailable và maxSurge khác nhau.
9. So sánh availability, rollout duration và peak resource.

Giữ tổng capacity đủ để maxSurge có thể schedule. Nếu quota không đủ, kết quả có thể phản ánh thiếu tài nguyên của lab thay vì behavior của chiến lược.

## 13. Thiết kế lab để tái hiện Blue-Green

### 13.1. Mục tiêu

Kiểm tra:
- Hai môi trường chạy song song.
- Green được test trước cutover.
- Chuyển traffic atomically hoặc theo semantics của gateway.
- Blue được giữ để rollback.
- Shared database/state tương thích với cả hai version.
- Capacity và chi phí khi overlap.

### 13.2. Thành phần

- Deployment/Service Blue.
- Deployment/Service Green.
- Gateway/Ingress/route có backend target.
- Database chung hoặc bản sao có replication.
- Test client.
- Dashboard theo color/version.
- Cutover và rollback script.
- Release manifest ghi target.

### 13.3. Kịch bản

1. Blue phục vụ 100% traffic.
2. Deploy Green với candidate digest.
3. Chạy smoke/integration test trực tiếp vào Green.
4. Kiểm tra config, secret, database compatibility.
5. Chuyển traffic sang Green.
6. Theo dõi health.
7. Nếu có lỗi, chuyển traffic về Blue.
8. Kiểm tra data do Green tạo có đọc được bởi Blue.
9. Chỉ cleanup Blue sau rollback window.

Không dùng chung PVC writable cho hai môi trường nếu ứng dụng không hỗ trợ multi-writer. Với database, thiết kế replication hoặc schema compatibility rõ.

## 14. Thiết kế lab để tái hiện Canary

### 14.1. Mục tiêu

Kiểm tra:
- Traffic split có đúng semantics.
- Candidate nhận đúng cohort.
- Actual share khác configured weight như thế nào.
- Sample size và observation window.
- Guardrail tự động pause/rollback.
- Promotion theo từng bước.

### 14.2. Thành phần

- Stable và candidate backend riêng.
- Gateway/service mesh hỗ trợ weighted routing hoặc cơ chế tương đương.
- Traffic generator có seed và profile.
- Header/cookie/tenant cohort nếu cần.
- Metrics theo version.
- Analysis script/dashboard.
- Promotion gate và rollback action.

### 14.3. Kịch bản

1. Stable nhận 100%.
2. Candidate deploy và warm-up.
3. Chuyển 1% hoặc 5% traffic theo routing primitive.
4. Đo actual request share.
5. Đợi đủ sample và observation window.
6. So sánh error, latency, business metrics và dependency saturation.
7. Promote lên 10%, 25%, 50% theo gate.
8. Inject lỗi candidate và xác nhận pause/rollback.
9. Kiểm tra request mới không còn vào candidate sau khi weight về 0.
10. Kiểm tra connection/stream cũ được drain.

Nếu không có gateway hỗ trợ weighted routing, bài có thể mô phỏng bằng traffic cohort ở test client, nhưng phải ghi rõ đó là client-side experiment chứ không phải platform traffic splitting.

## 15. Kiểm thử compatibility và rollback

### 15.1. Version compatibility matrix

Môi trường cần có cách chạy đồng thời:
- App v1 với schema cũ.
- App v1 với schema expand.
- App v2 với schema expand.
- App v2 sau khi contract.

Kiểm tra:
- Old reader đọc dữ liệu mới.
- New reader đọc dữ liệu cũ.
- Old writer và new reader coexist nếu cần.
- Event schema tương thích.
- Rollback image không bị lỗi bởi state mới.
- Feature flag không bật code path mà stable không hiểu.

### 15.2. Migration test

Một migration test tái hiện được cần:
- Database engine/version pin.
- Starting schema version.
- Fixture version.
- Migration artifact.
- Dữ liệu đủ đại diện.
- Lock/timeout setting.
- Execution time measurement.
- Validation query/checksum.
- Restore/recovery path.

Chạy migration trên database trống không đủ để kiểm tra lock duration, backfill, data skew hoặc backward compatibility.

### 15.3. Rollback rehearsal

Rollback phải được thực hành trong môi trường tương ứng:
1. Tạo state ban đầu.
2. Deploy candidate.
3. Tạo một số dữ liệu bằng candidate.
4. Trigger rollback.
5. Xác minh version cũ hoạt động.
6. Kiểm tra dữ liệu và side effect.
7. Đo recovery time.
8. Ghi giới hạn rollback và điều kiện cần forward fix.

Không tuyên bố rollback thành công chỉ vì image cũ đã chạy. Kiểm tra business transaction và data integrity.

## 16. Tái hiện failure mode một cách có kiểm soát

Có thể tạo fault scenario trong lab:
- Candidate trả 5xx theo xác suất xác định.
- Readiness fail trong một khoảng thời gian.
- Dependency trả latency cao.
- Database connection bị giới hạn.
- Queue consumer bị dừng.
- Image pull bị lỗi.
- Secret version không hợp lệ.
- Gateway route chưa hội tụ.
- Network timeout.
- Resource saturation.

Mỗi fault cần khai báo:
- Fault ID.
- Target resource/run ID.
- Trigger và duration.
- Expected symptom.
- Expected alert.
- Expected operator action.
- Recovery action.
- Cleanup verification.

Fault injection chỉ chạy trong scope lab được cô lập, có thời gian kết thúc và có cách phục hồi rõ. Không tạo fault không có thời hạn hoặc không biết cách tắt. Không đưa fault injection vào production chỉ để làm bài tập.

### 16.1. Failure injection matrix

| Fault | Quan sát | Kết quả mong đợi |
|---|---|---|
| Candidate readiness fail | Updated replicas không Ready | Rollout pause/fail, stable còn phục vụ |
| Candidate 5xx | Error rate theo version | Canary không promote |
| Database latency | Dependency p95/p99, pool saturation | Guardrail phát hiện và dừng |
| Route propagation delay | Configured vs observed traffic share | Chờ hội tụ, không tăng weight tiếp |
| Image pull failure | Pod events và rollout progress | Deployment không promote |
| Secret invalid | Startup/auth errors | Candidate không Ready hoặc health fail |
| Queue redelivery | Retry/DLQ/duplicate count | Idempotency bảo vệ side effect |
| Stable capacity loss | Headroom và rollback readiness | Pause rollout, khôi phục capacity |

## 17. Kiểm soát tính tái hiện giữa các lần chạy

### 17.1. Ghi Run Manifest

Mỗi lần chạy nên sinh một record:

```yaml
run:
  id: lab-482-20261130-01
  scenario: canary-10-percent
  source_commit: 7c1d8a4
  stable_image_digest: sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  candidate_image_digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  config_revision: config-v8
  dataset_version: catalog-fixture-v3
  dataset_seed: 4815
  traffic_profile: catalog-mixed-v2
  traffic_seed: 90210
  cluster_version: "1.31"
  gateway_controller_version: "1.2.3"
  started_at: "2026-11-30T10:00:00Z"
```

Các giá trị là ví dụ. Không đưa secret value vào Run Manifest. Chỉ lưu secret reference/version nếu cần đối chiếu.

### 17.2. Ghi sự kiện theo timeline

Ghi timestamp cho:
- Environment provisioned.
- Dataset seeded.
- Stable ready.
- Candidate deployed.
- Traffic weight changed.
- Candidate first request.
- Gate evaluated.
- Promotion/pause/rollback.
- Cleanup started/completed.

Dùng cùng timezone/clock source. Timeline giúp tính rollout duration, time-to-detect, time-to-rollback và thời gian hội tụ.

### 17.3. Kiểm soát drift

Trước và sau mỗi lần chạy:
- So sánh IaC revision.
- So sánh cluster/controller version.
- Kiểm tra config revision.
- Kiểm tra image digest.
- Kiểm tra resource quota.
- Kiểm tra route state.
- Kiểm tra dataset version.
- Ghi lại manual changes.

Nếu drift xuất hiện, đánh dấu run là không so sánh trực tiếp được hoặc dựng lại môi trường trước khi chạy lại.

### 17.4. Determinism có giới hạn

Các yếu tố khó tái hiện hoàn toàn:
- Scheduling của Kubernetes.
- Network jitter.
- Cloud capacity contention.
- Autoscaling reaction.
- External API variability.
- Clock skew.
- Background compaction/GC.
- Distributed race.

Không che giấu các yếu tố này. Dùng nhiều lần chạy, khoảng tin cậy và baseline; phân biệt functional correctness với performance reproducibility.

## 18. Pipeline dựng, kiểm tra và hủy môi trường

### 18.1. Luồng tham khảo

```mermaid
flowchart TD
    A[Create run manifest] --> B[Provision isolated environment]
    B --> C[Install pinned platform dependencies]
    C --> D[Seed deterministic data]
    D --> E[Deploy stable artifact]
    E --> F[Run baseline tests]
    F --> G[Deploy candidate and run scenario]
    G --> H[Collect evidence and evaluate gates]
    H --> I{Pass?}
    I -->|Yes| J[Promote or record success]
    I -->|No| K[Pause or rollback]
    J --> L[Archive evidence]
    K --> L
    L --> M[Cleanup and verify]
```

### 18.2. Pipeline pseudocode

```text
run = create_run_manifest(commit, scenario, artifact_digests)

try:
    env = provision_environment(run.id, pinned_iac_revision)
    assert environment_contract_matches(env, run)

    seed_dataset(env, run.dataset_version, run.dataset_seed)
    deploy_stable(env, run.stable_image_digest)
    wait_until_ready(env.stable)

    baseline = execute_baseline_traffic(env, run.traffic_profile)
    deploy_candidate(env, run.candidate_image_digest)

    result = execute_scenario(env, run.scenario, run.traffic_seed)
    evidence = collect_evidence(env, baseline, result)

    decision = evaluate_gates(evidence)
    if decision == "pass":
        promote_if_required(env)
    else:
        pause_or_rollback(env)

    archive_run_manifest_and_evidence(run, evidence, decision)
finally:
    cleanup_ephemeral_resources(run.id)
    verify_no_resources_remain(run.id)
```

Đây là pseudocode, không phải cú pháp của một CI vendor. Cleanup cần chạy idempotent và không được xóa resource ngoài run ID.

### 18.3. Cleanup và TTL

Ephemeral resource cần TTL:
- Namespace.
- Database schema.
- Queue/subscription.
- Bucket prefix.
- DNS record.
- Secret/test identity.
- Load balancer/gateway route.
- Dashboard/test run artifact nếu có retention.

Cleanup cần:
- Xác minh owner/run ID.
- Xóa theo thứ tự dependency.
- Chờ finalizer hoặc external resource hoàn tất.
- Ghi resource còn sót.
- Có sweeper dọn resource quá TTL.
- Không xóa evidence cần giữ cho review/audit.

## 19. Quản lý chi phí và năng lực môi trường

Blue-Green và Canary có thể tạm thời cần nhiều tài nguyên hơn baseline:
- Hai bộ application instances.
- Database clone/replica.
- Hai consumer group.
- Warm candidate/min instances.
- Traffic generator.
- Observability ingestion.
- Storage snapshot.
- Network egress.

Đặt budget cho mỗi run:
- CPU/memory request/limit.
- Max Pod/instance.
- Storage size.
- Database connection cap.
- Queue throughput.
- Runtime duration.
- Log/trace retention.
- Cloud spend ceiling.

Nếu quota không đủ, bài thực hành có thể fail do giới hạn môi trường thay vì lỗi chiến lược. Ghi rõ quota và không diễn giải sai kết quả.

## 20. Bảo mật và an toàn khi thực hành

- Chỉ dùng account/project/cluster dành cho lab.
- Không dùng production secret hoặc customer data.
- Cấp RBAC tối thiểu cho pipeline và người học.
- Cô lập network egress.
- Không mở public endpoint nếu không cần.
- Đặt TTL cho credential và resource.
- Giới hạn quyền reset database/storage.
- Audit thao tác deploy, traffic shift và cleanup.
- Có kill switch để dừng traffic generator và fault injection.
- Xác minh cleanup sau khi lab kết thúc.

Namespace riêng không bảo vệ khỏi cluster-scoped privilege hoặc shared infrastructure. Kiểm tra cả identity và network boundary.

## 21. Ví dụ lab tổng hợp: Catalog API với bốn chiến lược

### 21.1. Bối cảnh

Một Catalog API stateless có:
- Stable image v1.
- Candidate image v2.
- Database test có schema version 10.
- Config revision v4.
- Gateway có weighted routing.
- Synthetic dataset 5.000 product và 2.000 order.
- Traffic profile 100 RPS trong 15 phút.
- Metrics theo application version và release ID.

Mục tiêu là thực hành cả bốn chiến lược trên cùng một baseline.

### 21.2. Recreate

- Dừng v1.
- Deploy v2.
- Đo downtime, readiness và lỗi client.
- Khôi phục v1 nếu v2 không Ready.
- Ghi recovery time và data compatibility.

### 21.3. Rolling Update

- Dùng Deployment nhiều replica.
- Cấu hình maxSurge/maxUnavailable.
- Thay Pod template sang v2.
- Quan sát version skew, availability và resource peak.
- Inject readiness failure.
- Pause/rollback.

### 21.4. Blue-Green

- Dựng Green độc lập.
- Kiểm tra smoke test trực tiếp.
- Chuyển route 100% sang Green.
- Kiểm tra business result.
- Chuyển route về Blue.
- Xác minh Blue đọc được state Green đã ghi.

### 21.5. Canary

- Dựng candidate riêng.
- Warm-up.
- Chuyển 5% traffic.
- Đo actual share, error rate, p95/p99 và dependency load.
- Tăng 10%, 25%, 50% khi gate đạt.
- Inject lỗi ở 10%.
- Đưa weight về 0 và xác minh candidate không còn nhận request mới.

### 21.6. Bảng so sánh kết quả

| Chỉ số | Recreate | Rolling | Blue-Green | Canary |
|---|---|---|---|---|
| Downtime/availability gap | Đo trực tiếp | Đo trong rollout | Phụ thuộc cutover | Thường không cần downtime nếu route ổn định |
| Peak resource | Có thể thấp hơn | Surge theo policy | Thường cao do hai môi trường | Candidate bổ sung |
| Blast radius ban đầu | Toàn service khi switch | Tăng dần theo Pod | Toàn traffic khi cutover | Giới hạn theo cohort/weight |
| Rollback route/code | Deploy lại version cũ | Rollout ngược | Switch về Blue | Weight về 0 |
| Data rollback | Cần kiểm tra | Cần compatibility | Cần kiểm tra state giữa hai môi trường | Cần kiểm tra state candidate đã ghi |
| Độ phức tạp | Thấp-vừa | Vừa | Cao | Cao hơn khi có analysis/promotion gate |

Bảng là khung so sánh. Điền số đo thực tế của lab; không gán sẵn thời gian downtime hoặc resource cost cho mọi workload.

## 22. Tiêu chí chấp nhận môi trường thực hành

Một môi trường được coi là sẵn sàng khi:

- Có Environment Contract được version hóa.
- Hạ tầng có thể dựng từ IaC.
- Artifact được pin bằng digest.
- Tool/controller version được ghi lại.
- Dataset có version, seed và reset path.
- Secret test tách biệt và có TTL.
- Namespace/dependency được cô lập.
- Stable và candidate có thể phân biệt trong metrics/logs.
- Traffic profile có thể tái chạy.
- Health gate và promotion criteria được khai báo.
- Có rollback/forward recovery rehearsal.
- Cleanup có thể chạy lại và xác minh không còn resource.
- Run Manifest và evidence được lưu theo run ID.
- Các giới hạn fidelity được ghi rõ.

### 22.1. Định nghĩa "run hợp lệ"

Không tính một run là hợp lệ nếu:
- Artifact digest không xác định.
- Dataset hoặc traffic profile bị thay đổi giữa chừng mà không ghi nhận.
- Candidate không có telemetry.
- Route chưa hội tụ nhưng đã đánh giá.
- Có thao tác thủ công không được audit.
- Environment drift vượt ngưỡng.
- Cleanup đã xóa evidence cần review.

Run không hợp lệ nên được đánh dấu inconclusive và chạy lại sau khi khôi phục điều kiện.

## 23. Những sai lầm thường gặp

1. **Dùng staging thủ công không có IaC.** Mỗi lần chạy có cấu hình khác nhau; khai báo và version hóa môi trường.
2. **Build lại image ở mỗi stage.** Artifact không còn giống nhau; promote cùng digest.
3. **Dùng tag mutable như latest.** Không biết chính xác image nào đã chạy; pin digest.
4. **Dùng production data không được kiểm soát.** Rủi ro privacy và khó reset; dùng synthetic hoặc dữ liệu đã phê duyệt/khử định danh.
5. **Không version dataset.** Hai lần chạy khác input; lưu fixture version và seed.
6. **Chỉ tạo namespace mà dùng chung database/queue.** State vẫn xung đột; cô lập schema/topic/prefix.
7. **Cho rằng namespace là security boundary hoàn chỉnh.** Cluster-scoped resource và quyền rộng vẫn ảnh hưởng; dùng RBAC/network policy.
8. **Không pin controller/gateway version.** Routing behavior đổi giữa lần chạy; ghi version và test capability.
9. **Không phân biệt configured weight và actual traffic.** Canary có thể chưa hội tụ; đo request theo version.
10. **Traffic generator không có profile/seed.** Tải và phân bố không lặp lại; version hóa traffic profile.
11. **Chỉ đo deployment command duration.** Bỏ qua thời gian request lỗi/readiness; đo availability timeline.
12. **Không warm candidate khi cần.** Cold start làm sai kết quả; đo riêng cold/warm path.
13. **Dùng mock để kết luận platform behavior.** Mock không tái hiện controller/gateway; bổ sung test trên nền tảng thật.
14. **Không kiểm tra data compatibility.** Rollback code nhưng dữ liệu không đọc được; thực hành rollback sau candidate writes.
15. **Không test HPA/quota.** Lab thiếu capacity hoặc exposure thay đổi; ghi quota và autoscaling behavior.
16. **Không lưu Run Manifest.** Không biết artifact/config/data nào tạo ra kết quả; lưu metadata theo run ID.
17. **Cleanup không idempotent.** Pipeline retry có thể xóa nhầm; xác minh owner và scope trước khi xóa.
18. **Bỏ quên resource ngoài Kubernetes.** Database schema, DNS, bucket, IP hoặc cloud service còn tồn tại; dùng resource inventory và sweeper.
19. **Dùng một môi trường cho nhiều run đồng thời.** Các run ghi đè route/data; cô lập hoặc queue theo scope.
20. **Diễn giải kết quả local như production guarantee.** Fidelity khác nhau; ghi giới hạn và chạy rehearsal đúng môi trường trước release.

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Một môi trường tái hiện được cần ghi lại những đầu vào nào?

*Gợi ý trả lời:* Artifact digest, config revision, platform/controller version, dataset version/seed, traffic profile/seed, environment scope, routing policy và tiêu chí đánh giá.

**Câu 2.** Vì sao cần dùng cùng image digest xuyên qua staging và pre-production?

*Gợi ý trả lời:* Để kết quả kiểm thử gắn với đúng artifact sẽ promote, tránh build lại tạo ra binary khác dù cùng source tag.

**Câu 3.** Namespace riêng có đủ để cô lập hai lần thực hành không?

*Gợi ý trả lời:* Không nếu chúng vẫn dùng chung database, queue, bucket, gateway hoặc cluster-scoped resource. Cần cô lập cả dependency và quyền truy cập.

**Câu 4.** Vì sao dataset seed cần version và seed value?

*Gợi ý trả lời:* Để tái tạo phân bố/edge case và so sánh kết quả. Seed thôi chưa đủ nếu generator hoặc dependency thay đổi.

**Câu 5.** Khi nào mock không đủ?

*Gợi ý trả lời:* Khi cần kiểm tra semantics thực của gateway, controller, database lock, queue ordering/retry, IAM, network hoặc quota.

**Câu 6.** Vì sao Canary cần đo actual traffic share?

*Gợi ý trả lời:* Weight cấu hình có thể chưa hội tụ hoặc semantics theo connection/session; số request thực tế tới candidate có thể khác.

**Câu 7.** Vì sao rollback rehearsal phải để candidate ghi một số dữ liệu trước khi rollback?

*Gợi ý trả lời:* Để xác minh version cũ có đọc được state candidate tạo và side effect có thể xử lý hay không.

**Câu 8.** Khi nào một run nên được đánh dấu inconclusive?

*Gợi ý trả lời:* Khi artifact/dataset/traffic không xác định, telemetry thiếu, route chưa hội tụ, environment drift hoặc có thao tác thủ công không được ghi nhận.

## Kết luận

Môi trường thực hành tái hiện được bắt đầu từ một Environment Contract rõ ràng và một Run Manifest cho từng lần chạy. Version hóa hạ tầng, controller, artifact, cấu hình, dữ liệu và traffic; cô lập namespace cùng các dependency ngoài cluster; tạo seed/snapshot có thể reset; dựng observability và cleanup ngay từ đầu.

Dùng cùng baseline để thực hành Recreate, Rolling Update, Blue-Green và Canary giúp so sánh downtime, resource peak, blast radius, traffic distribution và rollback trên cùng điều kiện. Với mỗi kịch bản, đo trạng thái thực tế theo version, kiểm tra data compatibility và lưu timeline/evidence. Ghi rõ giới hạn fidelity để kết quả lab không bị hiểu thành bảo đảm production. Một môi trường chỉ thực sự hữu ích khi có thể dựng lại, quan sát được, reset an toàn và giải thích được kết quả.

