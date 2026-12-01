# Theo dõi phiên bản và sức khỏe của ứng dụng qua nhiều môi trường

## 1. Vì sao cần nhìn phiên bản và sức khỏe xuyên suốt vòng đời ứng dụng?

Một **Internal Developer Platform (IDP)** giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Khi một dịch vụ được triển khai ở development, staging và production, câu hỏi vận hành không dừng ở “pipeline có xanh không?”. Đội sở hữu cần biết **phiên bản nào đang chạy ở đâu, artifact có đúng nguồn và đã qua các kiểm tra cần thiết chưa, cấu hình môi trường khác nhau thế nào, và dịch vụ có thực sự khỏe theo mục tiêu nghiệp vụ hay không**.

Giả sử đội Checkout phát hành `orders-api`. Pipeline build thành công image, staging smoke test đạt, rồi production bắt đầu rollout. Trong lúc đó một nhóm consumer vẫn gọi revision cũ; một pod mới đã khởi động nhưng readiness chưa đạt; dashboard chỉ hiển thị “deployment complete”; service catalog lại ghi version theo Git tag đã bị thay đổi. Khi xảy ra lỗi, đội trực không xác định được **artifact digest, config revision, runtime profile, rollout step và health signals** nào liên quan.

Đó là lý do IDP cần một **hợp đồng theo dõi release và sức khỏe xuyên môi trường**. Hợp đồng này liên kết nguồn mã, build, artifact, cấu hình, policy, lần triển khai, trạng thái runtime và tín hiệu ứng dụng. Nó cũng giúp developer promote cùng một artifact qua các môi trường với cấu hình riêng biệt, đồng thời giữ bằng chứng để kiểm tra và phục hồi.

**Phiên bản và sức khỏe là hai chiều thông tin khác nhau.** Một bản phát hành có thể đã được deploy nhưng chưa khỏe; một service có thể đang khỏe ở revision cũ trong khi revision mới bị lỗi; một pipeline thành công không chứng minh production đã nhận đúng artifact.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt source revision, build, artifact digest, release, deployment revision và runtime observed version.
2. Thiết kế version identity có thể truy vết qua dev, staging và production.
3. Promote cùng artifact bất biến qua các môi trường, áp cấu hình và secret references theo từng environment.
4. Định nghĩa health contract, readiness, liveness, SLI/SLO và synthetic checks phù hợp từng loại workload.
5. Kết hợp rollout strategy, health gates, canary, rollback và xử lý database/schema compatibility.
6. Xuất version/health metadata vào service catalog và API tự phục vụ.
7. Phát hiện drift, đánh giá độ mới của dữ liệu và xử lý sự cố dựa trên bằng chứng thực tế.

## 2. Phân biệt source version, artifact version và deployed version

Từ “version” thường được dùng cho nhiều thứ khác nhau. Một tag như `v2.4.1` có thể là phiên bản sản phẩm, Git tag, Docker tag hoặc version của chart; chúng không mặc nhiên đồng nhất.

| Đối tượng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Source revision** | Git commit SHA | Nội dung source code và file build tại một revision |
| **Source tag/release** | `orders-api-v2.4.1` | Nhãn do quy trình release gán; có thể mutable nếu không bảo vệ |
| **Build run** | `build-91827` | Một lần chạy build với toolchain/inputs cụ thể |
| **Artifact identity** | Image digest `sha256:...` | Nội dung image bất biến theo digest |
| **SBOM/provenance** | SBOM và build attestation | Thành phần và nguồn gốc build của artifact |
| **Application config revision** | `config-prod-r52` | Cấu hình ứng dụng được chọn cho environment |
| **Runtime profile version** | `http-standard@3.2.0` | Hợp đồng resource/health/lifecycle được áp |
| **Release identity** | `release-2026.12.01.3` | Tập artifact/config/dependencies được phê duyệt |
| **Deployment revision** | `deployment-rev-142` | Lần áp desired state vào environment |
| **Observed runtime revision** | Image digest đang chạy trên các instances | Bằng chứng phiên bản thực tế đang hoạt động |

**Không dùng tag mutable làm định danh duy nhất của artifact.** Ví dụ tag `latest` hoặc `stable` có thể trỏ tới image khác theo thời gian. Để biết chính xác nội dung đã chạy, ghi digest bất biến và metadata build tương ứng.

### Một release có thể chứa nhiều phiên bản thành phần

Một ứng dụng có thể gồm API, worker, migration job, frontend và chart/config. Nếu catalog chỉ ghi một version string, người trực có thể không biết worker đang chạy revision nào hoặc frontend có tương thích với API hiện tại không. Release record nên chứa **danh sách artifact và dependency revisions**.

## 3. Mô hình version identity thống nhất

Một version identity hữu ích là một **bản ghi có cấu trúc**, không phải một chuỗi tùy ý. Nó liên kết service, source, artifact, config, runtime profile, environment, rollout và observed state.

### Ví dụ release manifest nội bộ

~~~yaml
# release-manifest.yaml - schema IDP minh họa, không phải Kubernetes API
apiVersion: idp.example/v1
kind: ApplicationRelease
metadata:
  releaseId: orders-api-2026.12.01.3
  serviceRef: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  source:
    repository: scm.example.internal/checkout/orders-api
    revision: 8f42a6d9e1c3
  build:
    runId: build-91827
    builderProfile: trusted-build@4.2.0
  artifact:
    image: registry.example.internal/checkout/orders-api
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  evidence:
    sbomRef: artifact-evidence/orders-api/91827/sbom
    provenanceRef: artifact-evidence/orders-api/91827/provenance
    signatureRef: artifact-evidence/orders-api/91827/signature
  runtime:
    profileRef: http-standard@3.2.0
    configSchemaVersion: orders-config/v5
~~~

Các giá trị là **minh họa**. Một hệ thống thật phải có digest, repository URI, identity và bằng chứng tồn tại, được xác thực bởi registry/CI; không ghi placeholder rồi xem là release hợp lệ.

### Vì sao cần nhiều revision?

- Source commit cho biết mã nào được build.
- Artifact digest cho biết bytes nào được triển khai.
- Config revision cho biết hành vi được cấu hình cho environment.
- Runtime profile version cho biết platform defaults và bounds nào được dùng.
- Deployment revision cho biết operation nào đã áp.
- Observed revision cho biết workload thực tế đang chạy gì.

Khi incident xảy ra, cần có khả năng trả lời **“production đang chạy artifact digest nào, với config nào, được rollout bởi operation nào và lần kiểm chứng sức khỏe gần nhất là khi nào?”**

## 4. Artifact bất biến và nguyên tắc promote cùng một bản build

Một đường phát hành an toàn nên **build một lần, promote cùng artifact qua nhiều môi trường**. Điều này giảm nguy cơ staging và production chạy những image khác nhau chỉ vì pipeline build lại từ cùng source tag ở hai thời điểm khác nhau.

~~~mermaid
flowchart LR
    S[Source commit] --> B[Trusted build]
    B --> A[Immutable artifact digest]
    B --> E[SBOM + provenance + signature]
    A --> D[Development deployment]
    E --> D
    D --> T[Staging verification]
    T --> P[Production approval]
    P --> R[Production deployment]
    A --> R
    E --> R
    R --> H[Observed health + version inventory]
~~~

### Quy tắc promotion

1. Build từ source revision đã xác định.
2. Tạo artifact và ghi digest; không ghi đè nội dung artifact cũ.
3. Tạo SBOM/provenance/signature theo policy của tổ chức.
4. Deploy artifact digest đó vào dev.
5. Chạy test và lưu evidence gắn với digest.
6. Promote **cùng digest** vào staging, áp environment config phù hợp.
7. Đạt các health/acceptance gates rồi phê duyệt production.
8. Deploy cùng digest vào production; chỉ config/secret references/environment bindings được khác theo contract.
9. Đọc lại observed digest từ runtime và so với release manifest.

**Promote cùng artifact không có nghĩa copy nguyên cấu hình dev sang production.** Environment config, workload identity, endpoints, quota và secret references có thể khác nhau, nhưng chúng phải được version hóa và kiểm tra riêng.

### Nếu phải build lại

Một số hệ thống cần build riêng theo environment hoặc nhúng cấu hình vào artifact. Nếu vậy, cần giải thích vì sao không thể externalize config, liên kết mỗi artifact với source/build inputs và chạy lại các gate cho đúng digest production. Không giả định hai build từ cùng commit sẽ tạo bytes giống hệt nhau nếu toolchain, dependency, timestamp hoặc build environment thay đổi.

## 5. Tag, semantic version và digest: dùng đúng vai trò

| Cơ chế | Hữu ích cho | Rủi ro |
| --- | --- | --- |
| Git commit SHA | Xác định source revision | Không tự chứng minh artifact được build từ commit đó |
| Semantic version | Giao tiếp API/release với con người | Có thể bị tái sử dụng hoặc gán sai |
| Container tag | Tìm artifact dễ đọc | Mutable nếu registry không enforce immutability |
| Container digest | Pin nội dung image | Khó đọc bằng mắt, cần metadata liên kết |
| Build ID | Điều tra pipeline | Phụ thuộc retention của CI |
| Release ID | Gom nhiều artifacts/config/evidence | Phải có schema và uniqueness |
| Deployment revision | Theo dõi lần apply | Không nhất thiết đại diện code version |

### Khuyến nghị

- Dùng **semantic version** khi sản phẩm có quy ước tương thích API hoặc phát hành công khai.
- Dùng **commit SHA** để liên kết source.
- Dùng **digest** làm định danh triển khai artifact.
- Dùng **release ID** để nhóm các thành phần và evidence.
- Dùng **deployment operation/revision** để truy lịch sử apply.
- Không lấy tên pod, ReplicaSet hash hoặc timestamp làm version nghiệp vụ chính.

Một image digest không tự mô tả API compatibility. Nếu consumer cần biết version API, expose metadata tương thích hoặc OpenAPI contract riêng, nhưng không công khai thông tin build nội bộ nhạy cảm ra endpoint public.

## 6. Provenance, SBOM và bằng chứng artifact

Theo dõi version xuyên môi trường còn cần trả lời **artifact được tạo ở đâu, từ source nào, bằng toolchain nào và có đáp ứng policy không**.

### Các loại evidence

- **Build provenance/attestation:** liên kết artifact với source revision, builder identity, build parameters và quy trình được tin cậy.
- **SBOM (Software Bill of Materials):** danh sách package/dependency được phát hiện trong artifact theo format và tool cụ thể.
- **Signature:** bằng chứng artifact được ký bởi identity được chấp nhận.
- **Vulnerability scan result:** kết quả quét gắn với digest, scanner/version và thời điểm.
- **Policy evaluation:** quyết định cho phép artifact vào environment dựa trên policy revision và evidence.
- **Test evidence:** unit/integration/contract/load/security test gắn với đúng artifact hoặc release candidate.

### Không dùng kết quả scan cũ như chứng nhận vĩnh viễn

Một digest bất biến nhưng threat intelligence và vulnerability database có thể thay đổi. Policy production có thể yêu cầu **đánh giá lại evidence** khi promote hoặc theo lịch. Cần lưu scanner version, database timestamp, exception và expiry; không chỉ ghi `scan=passed`.

### Ví dụ policy gate

~~~text
Allow production promotion only if:
  artifact digest is immutable and present in approved registry
  provenance identifies an approved builder and source revision
  signature verifies against trusted identity
  SBOM is available and policy-compatible
  vulnerability evaluation is within freshness window
  required tests are linked to the same artifact digest
  release approval is valid for this service and environment
~~~

Đây là **logic chính sách minh họa**, không phải câu lệnh chuẩn của một công cụ cụ thể. Tổ chức phải xác định mức độ nghiêm trọng, exception workflow và nguồn evidence đáng tin.

## 7. Cấu hình theo môi trường phải được version hóa độc lập

Một artifact có thể chạy ở dev, staging và production với các giá trị cấu hình khác nhau. Điều đó không làm mất tính tái lập nếu mỗi cấu hình có **revision, owner và schema**.

| Loại cấu hình | Dev | Staging | Production |
| --- | --- | --- | --- |
| API endpoint | Dependency sandbox/dev | Service staging | Production dependency |
| Database binding | DB dev riêng | DB staging có data sạch | DB production được phân quyền |
| Feature flags | Thử nghiệm có giới hạn | Pre-release validation | Controlled rollout |
| Resource profile | Chi phí thấp, quota hẹp | Production-like cho test | SLO/capacity-based |
| Secrets | Secret reference dev | Secret reference staging | Secret reference prod |
| Network exposure | Internal/test-only | Private test routes | Approved exposure |
| Telemetry | Debug phù hợp, retention ngắn | Load/acceptance evidence | SLO/incident retention policy |

### Không đưa secret value vào version record

Release record nên tham chiếu `secretRef` hoặc binding identity có quyền, không lưu plaintext token/password. Nếu secret rotation không đổi application artifact, catalog vẫn cần thể hiện **secret binding revision/rotation timestamp** ở mức an toàn để điều tra lỗi xác thực.

### Cấu hình phải qua cùng schema

Nếu dev cho `timeoutMs` là string nhưng production adapter hiểu integer, promotion có thể thất bại. Hãy dùng schema có version, validate trước khi deploy và test adapter cho từng environment. Không để một environment âm thầm bỏ qua field mà environment khác áp dụng.

## 8. Deployment revision và observed version

Một lần deploy có thể tạo nhiều resource hoặc tiến hành qua nhiều bước. Cần một **deployment record** để nối operation, desired state và observed runtime.

### Trường nên có

| Trường | Mục đích |
| --- | --- |
| `deploymentId` | ID duy nhất cho một lần apply |
| `serviceRef` / `environment` | Đối tượng và phạm vi |
| `releaseId` | Release được yêu cầu |
| `artifactDigest` | Artifact cần chạy |
| `configRevision` | Cấu hình environment |
| `runtimeProfileVersion` | Platform contract |
| `desiredRevision` | Desired state đã chấp nhận |
| `observedRevision` | Runtime state được đọc lại |
| `startedAt` / `completedAt` | Timeline |
| `actor` / `approvalRef` | Ai yêu cầu và quyền nào |
| `status` / `reason` | Trạng thái và nguyên nhân |
| `healthEvidenceRef` | Bằng chứng kiểm chứng sau deploy |

### Desired không đồng nghĩa observed

Ví dụ GitOps đã merge image digest mới nhưng pod cũ vẫn đang phục vụ vì pull image thất bại. Catalog cần hiển thị desired release mới và observed release cũ, cùng reason. Không cập nhật version trên trang service chỉ vì PR được merge.

### Ví dụ JSON deployment status

~~~json
{
  "deploymentId": "deploy-prod-1842",
  "serviceRef": "component:default/orders-api",
  "environment": "production",
  "releaseId": "orders-api-2026.12.01.3",
  "desired": {
    "imageDigest": "sha256:EXPECTED_DIGEST",
    "configRevision": "orders-config-prod-r52",
    "runtimeProfile": "http-standard@3.2.0"
  },
  "observed": {
    "imageDigest": "sha256:CURRENT_DIGEST",
    "readyReplicas": 2,
    "totalReplicas": 3
  },
  "status": "PROGRESSING",
  "reason": "One new replica is not ready"
}
~~~

Đây là JSON minh họa. Giá trị `CURRENT_DIGEST` có thể khác expected; điều đó phải được thể hiện như trạng thái rollout đang tiến hành, không được gán version desired cho toàn bộ instances.

## 9. Health là gì? Phân biệt process, workload và business health

Từ “healthy” có thể nói tới nhiều tầng:

| Tầng | Câu hỏi | Tín hiệu điển hình |
| --- | --- | --- |
| **Process health** | Tiến trình có sống và không ở trạng thái cần restart? | Liveness/process supervisor |
| **Instance readiness** | Instance có thể nhận công việc mới? | Readiness, ready endpoints |
| **Workload health** | Deployment/job có đủ instances và rollout tiến triển? | Available/ready replicas, failed jobs |
| **Service health** | Request/message có đạt latency, success và throughput? | SLI/API metrics, queue lag |
| **Business health** | Nghiệp vụ thực sự hoàn tất đúng? | Order completion, reconciliation correctness |
| **Dependency health** | DB, broker, gateway, identity có đáp ứng? | Dependency metrics, error rates |
| **Platform health** | DNS, CNI, gateway, scheduler và telemetry có hoạt động? | Platform SLI và controller status |

Một pod có liveness 200 nhưng trả HTTP 500 cho mọi request vẫn **không khỏe ở tầng service**. Một worker có CPU thấp và process alive nhưng queue lag tăng liên tục cũng không đạt mục tiêu nghiệp vụ. Một API không có traffic có thể không có error nhưng chưa được kiểm tra bằng synthetic request.

### Health phải gắn với mục tiêu của workload

- HTTP API: request success/latency/traffic/saturation.
- Worker: backlog, oldest message age, processing success, retry/DLQ và throughput.
- Scheduled job: last successful logical period, duration, deadline miss và output validation.
- Stateful data service: availability, replication lag, backup/restore evidence, storage pressure.
- Platform component: controller availability, DNS resolution, gateway route acceptance, telemetry ingestion.

Không ép mọi loại workload vào một health score dựa trên CPU.

## 10. Readiness và liveness không thay thế SLI/SLO

Với Kubernetes, readiness và liveness có hậu quả khác nhau: readiness ảnh hưởng khả năng nhận traffic; liveness fail liên tục có thể khiến container bị restart. Startup probe có thể trì hoãn các probe khác trong quá trình khởi động. Các probe phải phù hợp hành vi ứng dụng và runtime.

| Cơ chế | Mục tiêu | Điều không nên suy ra |
| --- | --- | --- |
| Startup probe | Cho phép khởi động trong budget đã định | Startup pass không chứng minh nghiệp vụ đúng |
| Readiness | Đưa instance ra/vào tập nhận công việc | Readiness pass không chứng minh p99 đạt |
| Liveness | Phát hiện process cần restart | Dependency outage không tự động là lý do restart |
| Synthetic check | Gọi một đường đi đại diện từ vantage point cụ thể | Một check không đại diện mọi user/region |
| SLI/SLO | Đo chất lượng dịch vụ trong cửa sổ | Không thay cho debug root cause |

### Tránh probe gây restart storm

Nếu liveness endpoint ping database, khi database outage mọi replica có thể restart cùng lúc và làm tải phục hồi tệ hơn. Liveness nên phản ánh tiến trình có thể phục hồi bằng restart; readiness có thể xét điều kiện nhận traffic theo contract; SLI đo ảnh hưởng thực tới người dùng.

### Health status phải có timestamp

Một dashboard hiển thị `Healthy` từ lần probe cách đây 40 phút mà không ghi độ mới là nguy hiểm. Mọi health observation nên có `observedAt`, source, scope, freshness window và trạng thái unknown khi dữ liệu stale/mất. **Không có metric không đồng nghĩa metric tốt.**

## 11. Thiết kế SLI/SLO cho online service

Với `orders-api`, các SLI phổ biến gồm:

- **Availability/success rate:** tỷ lệ request hợp lệ hoàn tất thành công theo định nghĩa rõ.
- **Latency:** p50/p95/p99 hoặc phân vị được chọn cho loại request.
- **Traffic:** request rate và phân bố theo route/consumer.
- **Saturation:** CPU, memory, connection pool, thread pool, queueing và dependency pressure.
- **Correctness:** kết quả nghiệp vụ hợp lệ, ví dụ đơn hàng được ghi nhận đúng.

SLO nên được chọn theo mức độ ảnh hưởng người dùng và khả năng đo. Không tự đặt một tỷ lệ availability cao chỉ vì dashboard có sẵn; cần có owner, cửa sổ đo, exclusions, target và cách dùng error budget.

### Không dùng uptime của pod làm availability của API

Một deployment có ba pod ready không đảm bảo request thành công nếu gateway, auth service hoặc database lỗi. Ngược lại một pod restart có thể không gây lỗi người dùng nếu còn đủ healthy replicas và traffic được chuyển đúng. SLI nên đo ở **điểm gần consumer/business outcome nhất có thể** và bổ sung telemetry tầng dưới để giải thích.

### Ví dụ định nghĩa SLI

~~~text
SLI: successful_orders_api_requests
Numerator:
  eligible HTTP requests that return an allowed successful outcome
Denominator:
  all eligible requests received by the service
Window:
  rolling 30 days
Exclusions:
  explicitly documented client cancellation/health probes
Owner:
  team-checkout
Source:
  gateway + application request metrics
~~~

Đây là định nghĩa mẫu cần được cụ thể hóa với nghiệp vụ. Không loại các lỗi 5xx do dependency khỏi denominator chỉ để làm SLI đẹp hơn nếu người dùng vẫn chịu ảnh hưởng.

## 12. Health contract cho worker và scheduled job

Health của workload nền thường không có URL request đơn giản. Cần theo dõi **tiến độ và thời hạn công việc**.

### Background worker

| SLI/metric | Câu hỏi |
| --- | --- |
| Queue depth/backlog | Còn bao nhiêu message chờ? |
| Oldest message age | Message cũ nhất đã chờ bao lâu? |
| Processing throughput | Worker hoàn tất bao nhiêu task mỗi đơn vị thời gian? |
| Success/retry/DLQ rate | Bao nhiêu task hoàn tất, lặp hoặc bị cách ly? |
| Consumer lag/partition health | Consumer có theo kịp broker không? |
| In-flight task duration | Có task bị treo hoặc timeout? |
| Business idempotency outcomes | Message redelivery có tạo side effect trùng? |

Một worker có thể alive/readiness tốt nhưng **business health xấu** nếu oldest message age vượt deadline. Cần alert theo age/lag và business objective, không chỉ CPU.

### Scheduled job

- `lastSuccessfulRunAt` và `lastSuccessfulBusinessPeriod`.
- `nextScheduledAt` và timezone.
- `runDuration`, `queueWait`, `deadlineMissed`.
- `attemptCount`, `retryReason`, `outputValidation`.
- `overlapPrevented` và `backfillStatus`.

Một job chưa tới lịch chạy có thể hoàn toàn bình thường. Một job đã chạy xong nhưng output sai hoặc kỳ dữ liệu bị bỏ qua không thể coi là healthy chỉ dựa vào exit code 0. **Kết quả nghiệp vụ cần có kiểm tra riêng.**

## 13. Health tổng hợp: tránh một màu xanh che mất vấn đề

Portal thường muốn hiển thị một badge duy nhất như Healthy/Degraded/Unhealthy. Điều này tiện cho việc quét nhanh nhưng có thể che nguyên nhân.

### Mô hình trạng thái tham khảo

| Trạng thái | Ý nghĩa |
| --- | --- |
| `HEALTHY` | Các health gates bắt buộc đang đạt, dữ liệu đủ mới |
| `DEGRADED` | Một số SLI/threshold cảnh báo nhưng dịch vụ còn phục vụ |
| `UNHEALTHY` | Điều kiện quan trọng vi phạm, có tác động hoặc không thể phục vụ |
| `DEPLOYING` | Release đang rollout; cần hiển thị health theo revision/traffic |
| `UNKNOWN` | Telemetry thiếu, stale hoặc verifier không chạy |
| `NOT_APPLICABLE` | Chỉ số không áp dụng cho loại workload |
| `MAINTENANCE` | Đang ở maintenance window đã được công bố |
| `BLOCKED` | Policy/capability/approval chặn operation |

Không tự gộp `UNKNOWN` thành `HEALTHY`. Cũng không nhất thiết coi một warning ở dev là sự cố production. Health aggregator phải ghi **policy version, threshold, environment và loại workload** đã dùng.

### Tách health theo revision

Trong canary, stable revision có thể healthy trong khi canary lỗi. Một badge ở cấp service có thể vẫn xanh nếu traffic canary nhỏ, nhưng portal cần hiển thị canary health riêng và rollout gate có quyền dừng. Không chỉ tổng hợp thành “service healthy” rồi bỏ qua phiên bản mới đang thử.

## 14. Health checks chủ động từ nhiều góc nhìn

Một synthetic check kiểm tra hành trình từ vị trí và danh tính cụ thể. Ví dụ:

- Internal probe từ namespace consumer kiểm tra DNS, TLS và gọi `orders-api`.
- Probe qua gateway kiểm tra hostname/path và authentication.
- Consumer contract test xác minh response/schema của API.
- Worker canary message kiểm tra broker binding, xử lý và ack.
- Scheduled job dry-run hoặc test period kiểm tra lịch và output.

### Vantage point quyết định ý nghĩa

Một request thành công từ cùng pod không chứng minh người dùng qua gateway có thể truy cập. Một private DNS lookup từ cluster-a không chứng minh workstation VPN hoặc cluster-b có cùng DNS view. Ghi rõ **probe location, network, identity, endpoint và thời gian**.

### Synthetic không nên gây side effect thật

Dùng health endpoint, test account, dữ liệu cô lập hoặc operation có thể idempotent. Không tạo đơn hàng thanh toán thật mỗi phút chỉ để đo availability. Nếu phải test hành trình nghiệp vụ, cần test mode và cleanup/retention rõ.

## 15. Version và health trong service catalog

Service catalog là điểm để developer và operator trả lời nhanh **dịch vụ nào đang chạy phiên bản gì, owner nào chịu trách nhiệm, và trạng thái của từng environment ra sao**.

### Thông tin nên hiển thị

| Nhóm | Trường gợi ý |
| --- | --- |
| Identity | Service ref, owner, tier/criticality, dependencies |
| Source | Repository, commit SHA, branch/tag theo release policy |
| Build | Build ID, builder profile, build timestamp |
| Artifact | Registry, digest, signature/evidence refs |
| Release | Release ID, approvals, changelog |
| Environment | Dev/staging/prod, config revision, runtime profile |
| Deployment | Desired/observed release, rollout ID, start/end time |
| Health | Healthy/degraded/unknown, SLI/SLO, last observation |
| Evidence | Test reports, SBOM, provenance, policy result |
| Operations | Dashboard, logs/traces, runbook, on-call route |
| Lifecycle | Current, deprecated, retiring, retired |

### Không biến catalog thành nơi lưu bí mật

Catalog nên lưu **reference và metadata có phân quyền**, không chứa token, private key, secret values, raw customer payload hoặc internal endpoints hiển thị cho mọi audience. Một endpoint private có thể chỉ hiện với user có quyền vào environment tương ứng.

### Metadata phải có nguồn và thời điểm

Một field `version=2.4.1` thiếu source có thể stale hoặc sai. Nên liên kết tới release/deployment records và cho biết `lastObservedAt`. Nếu catalog ingest từ nhiều hệ thống, cần định nghĩa source of truth cho từng field để tránh CI, GitOps và runtime controller cùng ghi đè.

## 16. Promotion dev → staging → production với gates rõ ràng

Một release pipeline có thể có các giai đoạn:

~~~mermaid
flowchart TD
    A[Commit + review] --> B[Build immutable artifact]
    B --> C[SBOM, provenance, signature]
    C --> D[Dev deploy]
    D --> E[Unit/integration/smoke tests]
    E --> F[Staging promotion cùng digest]
    F --> G[Contract, load, security, migration checks]
    G --> H{Staging gates pass?}
    H -->|No| X[Stop + investigate]
    H -->|Yes| I[Production approval]
    I --> J[Canary / progressive rollout]
    J --> K{Production health gates pass?}
    K -->|No| R[Pause / rollback / roll forward]
    K -->|Yes| L[Complete rollout + publish observed release]
~~~

### Gate nên dựa trên bằng chứng nào?

- Artifact digest, signature, provenance và SBOM hợp lệ.
- Unit/integration/contract tests gắn với đúng artifact.
- Environment config validate theo schema.
- Migration/backward compatibility được kiểm tra.
- Staging smoke/load tests đạt acceptance.
- Approval còn hiệu lực và đúng service/environment/release.
- Production canary SLI không vượt ngưỡng đã định.
- Runtime observed digest/config revision khớp desired sau rollout.

**Một gate phải có người sở hữu và lý do.** Không tạo hàng chục bước phê duyệt hình thức mà không có signal có ý nghĩa.

## 17. Deployment strategies và tác động tới health

| Chiến lược | Cách hoạt động | Health cần quan sát | Đánh đổi |
| --- | --- | --- | --- |
| Rolling update | Thay instance theo từng đợt | Ready/available, errors, capacity | Hai revision có thể cùng chạy |
| Blue-green | Chuẩn bị môi trường mới rồi chuyển traffic | Full smoke, routing, data compatibility | Cần capacity song song |
| Canary | Chuyển một phần traffic sang revision mới | SLI theo revision/traffic cohort | Cần traffic split và metrics đủ |
| Recreate | Dừng bản cũ rồi chạy bản mới | Downtime window, startup/restore | Có khoảng gián đoạn |
| Shadow traffic | Gửi bản sao request tới revision mới | Latency/errors/output comparison | Phải ngăn side effects |
| Feature flag rollout | Cùng artifact, bật chức năng theo cohort | Business metrics theo flag | Config/flag drift và tương thích |

### Rolling update không mặc nhiên zero downtime

Một Deployment có `maxUnavailable: 0` vẫn có thể kẹt nếu không đủ quota/node capacity để tạo pod mới; readiness sai có thể đưa instance chưa sẵn sàng vào route; database migration có thể làm revision cũ lỗi khi schema thay. Availability phụ thuộc cả **application behavior, runtime capacity, routing và dependencies**.

### Canary cần tiêu chí dừng

Ví dụ: nếu tỷ lệ lỗi hoặc p99 của canary vượt ngưỡng so với stable trong một cửa sổ đủ traffic, rollout pause. Ngưỡng cụ thể cần lấy từ SLO và baseline, không áp số tùy ý. Với traffic thấp, cần synthetic/contract checks bổ sung và không kết luận thống kê từ vài request.

## 18. Health gate: phân biệt lỗi rollout với lỗi môi trường

Một deployment mới có thể thất bại vì image sai, app startup lỗi, thiếu quota, dependency outage hoặc shared platform issue. Hệ thống phải phân loại nguyên nhân để người đúng xử lý.

| Triệu chứng | Dấu hiệu cần xem | Hướng điều tra |
| --- | --- | --- |
| Image pull failure | Registry auth, digest/tag, network | Artifact registry/identity |
| CrashLoopBackOff | App logs, exit code, OOM, config | Application/runtime |
| Pods Pending | Events, requests, quota, node constraints | Capacity/tenant/platform |
| Readiness fail | Endpoint, startup, dependencies | Application/health contract |
| Gateway 503 | Ready backends, route/controller | Runtime/network/gateway |
| Error rate chỉ ở canary | Release diff, config, dependency use | Application/release owner |
| Nhiều service cùng lỗi | DNS/CNI/gateway/identity change | Shared platform |
| Health telemetry mất | Collector/backend/permissions | Observability platform |
| SLO xấu dù probes xanh | Business path, downstream latency | Service/dependency owner |

### Không tự động rollback chỉ vì mọi metric đỏ

Nếu database outage làm tất cả revisions lỗi, rollback app có thể không giải quyết nguyên nhân và gây thêm load. Health gate cần **reason codes và fault-domain signals**. Một policy có thể pause rollout khi health data không đủ thay vì tuyên bố thành công hoặc rollback mù quáng.

## 19. Rollback, roll-forward và dữ liệu có trạng thái

Rollback code thường dễ hơn rollback dữ liệu. Nếu revision mới đã ghi schema hoặc side effects mà revision cũ không hiểu, chỉ đổi image digest có thể làm sự cố nặng hơn.

### Chiến lược database expand-and-contract

1. **Expand:** thêm cột/bảng/index tương thích với app cũ và mới.
2. **Deploy compatible code:** code mới có thể chạy với schema cũ/mới trong giai đoạn chuyển.
3. **Backfill:** chuyển dữ liệu theo batch, theo dõi correctness/lag.
4. **Switch reads/writes:** chuyển logic khi đã xác minh dữ liệu.
5. **Contract:** xóa schema cũ sau khi mọi consumer/worker cũ đã được nâng và retention/rollback window cho phép.

### Các câu hỏi trước khi rollback

- Revision cũ có đọc được schema hiện tại không?
- Worker revision mới đã xử lý message nào và side effect nào?
- Có event format mới được publish mà consumer cũ không hiểu?
- Feature flag đã bật và ghi dữ liệu theo định dạng mới chưa?
- Có thể rollback config mà không mất secret/binding hoặc policy?
- Cần roll-forward hotfix hay tắt feature flag thay vì quay image?

**Không tuyên bố rollback an toàn chỉ vì pipeline hỗ trợ redeploy image trước.** Cần compatibility contract và kế hoạch dữ liệu.

## 20. Release health cho worker: theo dõi cả revision và message correctness

Khi rollout worker, old/new consumers có thể cùng tham gia consumer group. Điều đó ảnh hưởng rebalance, partition ownership, throughput và message semantics.

### Gate cần có

- Artifact digest và config revision đúng.
- Queue/topic binding đúng environment và identity.
- Worker startup và consumer registration thành công.
- Lag/oldest message age không xấu đi bất thường.
- Retry/DLQ rate trong ngưỡng theo baseline.
- Idempotency và event schema compatibility được kiểm tra.
- Drain/ack behavior đúng khi scale down hoặc rollout.
- Downstream connection/transaction saturation không tăng quá giới hạn.

### Event schema compatibility

Một producer mới có thể thêm field hoặc đổi semantics. Consumer cũ và mới cùng chạy trong quá trình rollout; nên dùng schema evolution tương thích (ví dụ thêm field optional có default phù hợp) hoặc quy trình versioning/event migration riêng. Không dựa vào việc “mọi worker cập nhật cùng lúc” nếu deployment thực tế diễn ra dần.

### Business health

Worker không khỏe chỉ vì có exception. Hãy đo **tỷ lệ hoàn tất đúng, oldest age, số lần retry, DLQ và side effect correctness**. Một worker có thể xử lý message nhanh nhưng tạo duplicate payments; throughput cao khi đó là tín hiệu xấu.

## 21. Release health cho scheduled job

Scheduled job có một phiên bản được deploy nhưng chỉ chạy theo lịch. Health phải phân biệt **job definition**, **lịch đã đăng ký** và **mỗi lần thực thi**.

| Đối tượng | Version/state cần lưu |
| --- | --- |
| Job definition | Artifact digest, config revision, runtime profile |
| Schedule | Cron/timezone/concurrency policy và schedule revision |
| Run | Run ID, logical period key, start/end, attempt |
| Output | Destination, validation result, record counts theo phạm vi cho phép |
| Business completion | Kỳ nghiệp vụ hoàn tất, deadline và owner |

### Không gộp schedule healthy với run successful

Một CronJob có thể được cấu hình đúng nhưng run gần nhất thất bại. Một job chưa đến lịch chạy lần đầu không phải unhealthy chỉ vì chưa có last success. Dashboard cần thể hiện `NOT_RUN_YET`, `SCHEDULED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `MISSED_DEADLINE` hoặc `UNKNOWN` với semantics cụ thể.

### Re-run và backfill

Run lại cùng kỳ cần logical period key và idempotency để tránh ghi kết quả hai lần. Khi deploy revision mới, các job cũ đang chạy có thể tiếp tục hoặc bị terminate theo policy. Cần ghi **run artifact digest** riêng; catalog job definition mới không có nghĩa mọi historical run đã dùng revision mới.

## 22. Theo dõi dependency và compatibility giữa các dịch vụ

Một service khỏe riêng lẻ có thể phụ thuộc một API, database, queue hoặc schema registry đang lỗi. Release management cần lưu **dependency graph và compatibility information**.

### Service dependency record

- Consumer service ref và owner.
- Provider service/data resource ref.
- Contract/API/event schema version.
- Environment binding.
- Authentication/authorization profile.
- Network route và timeout/retry budget.
- Compatibility range hoặc supported versions.
- SLO/criticality và incident links.

### Không tạo một dependency graph chỉ từ hostname

Hostname có thể trỏ gateway, alias hoặc load balancer dùng chung; nó không nói API consumer đang dùng contract nào. Dựa trên explicit service references, catalog relations, runtime bindings và telemetry có kiểm soát. Tránh tự suy dependency từ mọi network connection vì có thể tạo dữ liệu sai và rò thông tin.

### Promotion cần kiểm tra consumer compatibility

Khi `orders-api` đổi response field hoặc event schema, staging gate nên kiểm tra consumer contracts. Một provider release có thể khỏe nhưng phá consumer. Version API, semantic compatibility và deprecation window phải được định nghĩa bởi service owner.

## 23. Health và version theo nhiều environment

Không nên chỉ có một cột `version` và `health` ở service catalog. Một service có thể chạy artifact digest A ở dev, B ở staging, A ở production trong quá trình rollback/canary. Cần **inventory theo environment và revision**.

### Bảng tổng hợp minh họa

| Environment | Desired release | Observed artifact | Rollout | Health | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| Development | `release-3.4.0` | Digest A | Complete | Healthy | Smoke pass |
| Staging | `release-3.4.0` | Digest A | Complete | Degraded | Latency gate cảnh báo |
| Production | `release-3.3.2` | Digest B | Stable | Healthy | Release mới chưa promote |
| Production canary | `release-3.4.0` | Digest A trên cohort nhỏ | Paused | Unhealthy | Error gate vượt ngưỡng |

Các giá trị chỉ minh họa cách biểu diễn. Không thể kết luận release `3.4.0` “đã production” chỉ vì một canary cohort đang chạy. Phải thể hiện **phần trăm traffic/instances**, cohort và stable revision.

### Promotion matrix

Mỗi môi trường có thể yêu cầu evidence khác nhau:

- Dev: build, unit, integration và smoke.
- Staging: consumer contract, load, migration, security và operational tests.
- Production: approval, policy freshness, canary SLI, rollout capacity và rollback readiness.

Không bỏ qua môi trường vì “đã deploy dev” hoặc “staging xanh” nếu production có policy/data/network khác.

## 24. API tự phục vụ cho version inventory và health status

IDP có thể cung cấp các thao tác query và promotion:

~~~text
GET  /v1/services/{serviceRef}/releases
GET  /v1/services/{serviceRef}/environments
GET  /v1/deployments/{deploymentId}
GET  /v1/services/{serviceRef}/health
POST /v1/releases/{releaseId}/promotions/validate
POST /v1/releases/{releaseId}/promotions/apply
GET  /v1/operations/{operationId}
~~~

Đây là endpoint **minh họa**. API thật cần authn/authz theo service/environment và trả metadata được phép xem.

### Response cần phân biệt

- **Requested:** user muốn promote release nào.
- **Approved:** release/evidence đã đạt policy gate chưa.
- **Desired:** control plane đang hướng runtime tới trạng thái nào.
- **Observed:** provider đang chạy artifact/config nào.
- **Health:** dữ liệu đo mới nhất và trạng thái theo SLI.
- **Freshness:** timestamp, nguồn, cửa sổ và dữ liệu thiếu.
- **Operation:** đang chờ, apply, verifying, ready, partial failure hoặc blocked.

### Idempotency và revision

Promotion retry cùng idempotency key/payload phải trả cùng operation; cùng key nhưng payload khác bị từ chối. Nếu production revision thay đổi sau khi plan được tạo, API cần conflict/re-plan. Approval phải gắn release, environment, diff và thời hạn, không tái sử dụng tùy ý.

## 25. Rollout status machine và health gate

Một deployment operation nên có state machine rõ:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATED
    VALIDATED --> APPROVAL_PENDING
    APPROVAL_PENDING --> APPLYING
    VALIDATED --> APPLYING
    APPLYING --> PROGRESSING
    PROGRESSING --> VERIFYING
    VERIFYING --> READY
    PROGRESSING --> PAUSED
    VERIFYING --> PAUSED
    PAUSED --> ROLLING_BACK
    PAUSED --> ROLLING_FORWARD
    ROLLING_BACK --> RECOVERED
    ROLLING_FORWARD --> VERIFYING
    APPLYING --> PARTIAL_FAILURE
    PROGRESSING --> PARTIAL_FAILURE
    PARTIAL_FAILURE --> RECONCILING
    RECONCILING --> VERIFYING
    VALIDATED --> BLOCKED
    APPROVAL_PENDING --> BLOCKED
~~~

Đây là **state model tham khảo**. Một hệ thống thật cần trạng thái terminal/cancelled và semantics retry phù hợp. Không chuyển `READY` chỉ vì controller báo apply success; health gates và observed version phải đạt.

### Gate cần có

- Desired artifact digest được provider quan sát.
- Các instance/replicas đạt readiness theo workload contract.
- Smoke/synthetic check từ network vantage phù hợp.
- SLI canary nằm trong ngưỡng đã định, với lượng traffic đủ.
- Dependency health không có dấu hiệu gây hại do release.
- Runtime config/schema revision đúng.
- Evidence đủ mới và approval còn hiệu lực.

Nếu telemetry mất hoặc stale, kết quả nên là `UNKNOWN`/`PAUSED` hoặc trạng thái cần xác minh, không tự coi pass.

## 26. Xử lý partial failure và reconcile

Một promotion có thể thành công một phần: desired state đã cập nhật nhưng một số pods chưa chạy; gateway đã chuyển traffic nhưng catalog chưa cập nhật; release record tạo xong nhưng health verifier timeout.

### Nguyên tắc

1. Ghi operation ID trước side effects.
2. Lưu resource IDs và từng step status.
3. Retry step idempotent thay vì chạy lại toàn bộ pipeline mù quáng.
4. Readback provider trước khi tạo lại resource.
5. Không xóa resource/data đã handoff chỉ vì một bước phụ thất bại.
6. Phân biệt app failure, platform failure, policy deny và telemetry unavailable.
7. Có timeout/escalation và owner cho operation stuck.

### Ví dụ

Nếu deployment đã chạy đúng digest nhưng catalog API timeout, operation có thể là `RUNTIME_VERIFIED_CATALOG_PENDING`. Sau khi catalog phục hồi, reconciler cập nhật metadata từ observed state. Không deploy lại chỉ để làm catalog xanh.

Nếu một pod không pull được image, observed state vẫn là digest cũ hoặc pod chưa có image; không gán desired release mới cho toàn service. Portal nên hiển thị số replicas theo revision và reason.

## 27. Rollback và phục hồi dựa trên health evidence

Rollback trigger nên được định nghĩa trước rollout:

- Error rate tăng vượt ngưỡng trong cửa sổ đủ traffic.
- Latency p95/p99 vượt SLO hoặc baseline đã phê duyệt.
- Canary business outcome giảm, ví dụ đơn hàng tạo thành công giảm.
- Worker oldest message age tăng liên tục, DLQ/retry bất thường.
- Job deadline miss hoặc output validation fail.
- Dependency saturation tăng do release.
- Security/policy violation xuất hiện.

### Quy trình quyết định

1. Pause rollout và giữ evidence theo revision/cohort.
2. Xác định sự cố do app revision, config, dependency hay shared platform.
3. Kiểm tra tương thích schema/dữ liệu trước khi rollback.
4. Nếu rollback an toàn, chuyển traffic/deploy revision cũ và quan sát.
5. Nếu rollback không an toàn, ưu tiên roll-forward/hotfix hoặc disable feature qua cơ chế hợp lệ.
6. Xác minh business recovery và update catalog/incident record.

**Không rollback một shared platform controller chỉ vì một app release lỗi** nếu bằng chứng không chỉ ra shared controller là nguyên nhân. Ngược lại, nếu nhiều service đồng thời lỗi sau platform rollout, phải đánh giá platform fault domain.

## 28. Drift và freshness: version hiển thị phải có thể tin cậy

Drift có thể xuất hiện giữa Git desired, release record, runtime observed và catalog. Một service catalog không có timestamp/source có thể tạo cảm giác chắc chắn giả.

| Trạng thái | Ví dụ | Xử lý |
| --- | --- | --- |
| Desired = observed | Digest/config đúng | Bình thường |
| Desired mới, observed cũ | Rollout chưa hoàn tất | Hiển thị progressing |
| Observed khác desired ngoài rollout | Manual mutation/controller drift | Reconcile và audit |
| Catalog stale | Catalog ingest lỗi | Đánh dấu freshness unknown |
| Runtime inventory thiếu | API provider lỗi/permission | Không tuyên bố version verified |
| Approved rollback | Observed quay về release cũ theo operation | Ghi lịch sử và reason |
| Canary cohort khác stable | Hai digest cùng tồn tại có chủ đích | Hiển thị theo cohort/traffic |

### Không xóa drift hợp lệ

HPA thay current replicas theo tải không phải drift của application release. Canary có hai digest cùng tồn tại là điều được thiết kế. Một approved exception có thể chạy config khác profile default. Hệ thống phải so sánh **đúng field owner và desired semantics**, không chỉ diff toàn bộ YAML.

### Độ mới dữ liệu

Mỗi observation nên có:
- `observedAt` và nguồn provider/collector.
- Environment, cluster/region và cohort.
- Artifact digest/config revision.
- Health signal và time window.
- Trạng thái telemetry: fresh, stale, missing hoặc delayed.

Nếu provider API không truy cập được, UI nên nói **không thể xác minh trạng thái hiện tại** thay vì giữ badge Healthy vô thời hạn.

## 29. Bảo mật và quyền truy cập vào version/health metadata

Release metadata có thể chứa thông tin nội bộ: repository, build topology, package vulnerabilities, internal endpoints, environment names hoặc incident details. Catalog và API cần phân quyền theo audience.

### Các nguyên tắc

- Public endpoint chỉ expose version information đã được phê duyệt; tránh tiết lộ commit/build internals không cần thiết.
- SBOM, provenance và vulnerability details chỉ hiển thị cho vai trò được phép.
- Không lưu secret values hoặc token trong release manifest, logs và evidence.
- Deployment approval phải ghi actor/approver thật, scope và expiry.
- Artifact signature verification dùng trust roots do platform quản lý.
- Health checks không tiết lộ stack trace, dependency credentials hoặc customer data.
- Metrics labels tránh thông tin nhận dạng cá nhân và cardinality không kiểm soát.
- Audit records có retention, integrity và access policy rõ.

### Health endpoint public

Một endpoint `/healthz` công khai có thể tiết lộ dependency names, cluster names hoặc trạng thái hệ thống. Cân nhắc public liveness đơn giản, internal readiness/dependency diagnostics và authenticated operations endpoint. Không dùng một endpoint debug chứa chi tiết nội bộ cho mọi consumer.

## 30. Metrics và dashboard: nhìn release, runtime và business cùng nhau

| Nhóm | Metric gợi ý | Câu hỏi |
| --- | --- | --- |
| Release flow | Build-to-dev, dev-to-staging, staging-to-prod duration | Promotion có bị tắc? |
| Deployment | Success/failure, duration, rollback rate, stuck operations | Runtime apply có đáng tin? |
| Version inventory | Desired/observed digest coverage, stale catalog count | Có biết phiên bản thật? |
| Artifact security | Signature/provenance/SBOM coverage, scan freshness | Artifact có đủ bằng chứng? |
| Online health | Request success, p95/p99, traffic, saturation | Người dùng có nhận dịch vụ tốt? |
| Worker health | Lag, oldest age, throughput, retry/DLQ | Công việc có hoàn tất kịp? |
| Job health | Last successful period, duration, missed deadline | Kỳ nghiệp vụ có bị bỏ? |
| Canary | Error/latency delta theo cohort | Release mới có gây regression? |
| Dependency | DB connections, broker throttle, downstream errors | Nguyên nhân nằm ở đâu? |
| Platform | DNS/gateway/collector availability | Shared capability có khỏe? |
| Developer experience | Time to first verified deployment, support tickets | Golden path có hữu ích? |

Định nghĩa metric phải thống nhất đơn vị, labels, aggregation và source. Tránh đếm deployment success chỉ bằng pipeline exit code. Một operation có thể thành công ở CI nhưng fail ở provider; một rollout có thể đạt runtime readiness nhưng business SLI xấu.

### Dashboard nên cho drill-down

- Service summary theo môi trường.
- Release timeline và artifact evidence.
- Deployment operation và từng revision/cohort.
- Health signals/SLI/SLO và thời điểm observation.
- Dependencies và platform capability versions.
- Runbook, incident và owner.

Không đưa raw order ID, customer ID, token hoặc request ID thành labels. Dùng correlation ID trong logs/traces có kiểm soát và phân quyền.

## 31. Kiểm thử release/version/health xuyên môi trường

### Ma trận kiểm thử

| Test | Bằng chứng mong đợi |
| --- | --- |
| Source-to-artifact linkage | Digest liên kết đúng commit/build |
| Immutable artifact promotion | Cùng digest được dùng ở dev/staging/prod |
| Signature/provenance | Xác minh builder/trust identity và source |
| SBOM/policy freshness | Evidence gắn digest và còn trong freshness window |
| Environment config validation | Schema và bindings đúng từng môi trường |
| Desired/observed inventory | Provider readback khớp sau rollout |
| Readiness/liveness | Semantics đúng, không tạo restart storm |
| Synthetic access | Đúng DNS/TLS/auth từ vantage được chọn |
| SLI canary | Gate theo traffic cohort và cửa sổ hợp lệ |
| Worker compatibility | Event schema, idempotency, redelivery |
| Scheduled job correctness | Logical period, deadline, output validation |
| Database migration | App cũ/mới tương thích trong giai đoạn chuyển |
| Rollback rehearsal | Code/config/data có phương án an toàn |
| Partial failure | Reconcile không tạo duplicate resources |
| Stale telemetry | Status chuyển UNKNOWN/PAUSED thay vì giả định pass |
| Catalog correctness | Version/health có source và observedAt |
| Access control | Consumer không được phép không xem metadata nhạy cảm |

### BDD: promote cùng digest

~~~text
Given: release R chứa artifact digest D và evidence đã được xác minh
And:   dev đã chạy D và đạt smoke/contract tests
When:  release R được promote sang staging rồi production
Then:  các môi trường quan sát cùng artifact digest D
And:   mỗi environment dùng config revision và secret bindings riêng
And:   mọi deployment lưu release ID, approval và observed revision
And:   promotion bị chặn nếu artifact digest thay đổi hoặc evidence không hợp lệ
~~~

### BDD: health gate canary

~~~text
Given: production stable đang chạy digest A
And:   canary cohort nhận digest B
And:   health gates theo SLO đã được định nghĩa
When:  canary error rate/latency/business outcome vượt ngưỡng
Then:  rollout tự pause theo policy
And:   catalog hiển thị A stable, B canary và reason
And:   operator có evidence để rollback hoặc roll forward
And:   release B không được đánh dấu production-wide READY
~~~

### BDD: telemetry mất

~~~text
Given: deployment đang trong giai đoạn verifying
And:   health collector không gửi dữ liệu mới trong freshness window
When:  gate cần đánh giá SLI canary
Then:  kết quả chuyển UNKNOWN hoặc PAUSED
And:   hệ thống không tuyên bố health PASS
And:   operation nêu nguồn telemetry và observedAt cuối cùng
~~~

Chạy load/fault tests trong sandbox/tenant giới hạn; production experiments cần chương trình riêng, blast-radius limits và phê duyệt.

## 32. Tình huống tổng hợp: release Checkout qua ba môi trường

**Bối cảnh:** đội Checkout sở hữu `orders-api` và `payment-events-worker`; Finance sở hữu `daily-reconciliation`. IDP cung cấp project templates, runtime profiles, service catalog, self-service promotion API và telemetry.

### Bước 1 — Build release

Commit `8f42a6d` được review và build bởi trusted builder. CI tạo image digest D, SBOM, provenance và signature. Release record `orders-api-2026.12.01.3` liên kết tất cả evidence.

### Bước 2 — Deploy dev

IDP deploy D vào development với database dev và workload identity dev. Smoke tests, health checks và consumer contract tests chạy. Catalog hiển thị desired/observed digest D, config dev revision và runtime profile. Nếu readiness fail, dev operation không được coi là verified chỉ vì build xanh.

### Bước 3 — Promote staging

Cùng digest D được promote vào staging. Config staging sử dụng endpoint/database riêng; không copy secret dev. Staging chạy load test, API contract, event compatibility, migration rehearsal và worker redelivery tests. Nếu p99 hoặc queue age vượt acceptance, promotion dừng.

### Bước 4 — Approval production

Production approval gắn release ID, digest D, config revision, change summary, risk, test evidence và thời hạn. Policy kiểm tra signature/provenance freshness, vulnerability exceptions, runtime profile, quota và dependency compatibility.

### Bước 5 — Canary production

Gateway chuyển một cohort nhỏ sang digest D hoặc rollout controller thay một phần instances. Catalog hiển thị stable digest cũ và canary digest D riêng. Health gate đo request error/latency, database saturation và business order outcomes. Nếu health data stale, rollout pause; không lấy kết quả xanh cũ để cho qua.

### Bước 6 — Hoàn tất hoặc phục hồi

Nếu gates đạt, tăng traffic và cập nhật observed production release. Nếu lỗi, pause và đánh giá rollback tương thích schema. Nếu migration đã thay đổi dữ liệu không thể đảo, roll-forward/hotfix có thể an toàn hơn. Catalog lưu cả history và recovery action.

### Bước 7 — Theo dõi sau release

Trong thời gian quan sát, theo dõi error budget, queue lag, DLQ, job deadline và dependency health. Release không kết thúc khi pipeline xanh; nó kết thúc khi **runtime và business outcomes đã được xác minh theo contract**.

## 33. Các phản mẫu thường gặp

| Phản mẫu | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Chỉ ghi tag `latest` | Không xác định chính xác bytes đang chạy | Pin digest + source/build metadata |
| Build lại ở mỗi environment | Dev/staging/prod có thể dùng artifact khác | Build once, promote immutable artifact |
| Pipeline xanh = production healthy | Bỏ qua provider/traffic/business failures | Runtime readback + SLI gates |
| Một field version duy nhất ở catalog | Che mất config/release/cohort khác nhau | Version inventory theo environment/revision |
| Readiness 200 = business healthy | API có thể trả lỗi nghiệp vụ | SLI và business outcome checks |
| Không ghi health timestamp | Badge stale nhưng vẫn xanh | Freshness và UNKNOWN |
| Rollback chỉ đổi image | Schema/data/event có thể không tương thích | Expand-contract và recovery plan |
| Canary tổng hợp với stable | Regression cohort bị che | Health theo revision/traffic split |
| Worker chỉ đo CPU | Lag/DLQ và correctness bị bỏ qua | Backlog, age, retry, idempotency |
| Job exit 0 = kỳ nghiệp vụ thành công | Output sai hoặc thiếu period | Output/business validation |
| Scan pass một lần là đủ | Threat/evidence cũ | Re-evaluate theo freshness policy |
| Catalog tự dựng URL/version | Metadata sai hoặc stale | Provider/CI source-of-truth ingest |
| Telemetry mất vẫn pass gate | Rollout không có bằng chứng | UNKNOWN/PAUSED |
| Rollback tự động mọi lỗi | Có thể làm dữ liệu hoặc dependency xấu hơn | Fault-domain classification |
| Ghi secret vào release manifest | Lộ credential trong catalog/logs | Secret references và workload identity |

## 34. Checklist triển khai theo dõi version và health xuyên môi trường

### Version và artifact

- [ ] Có source commit, build ID, immutable artifact digest và release ID.
- [ ] Artifact provenance, signature, SBOM và scan evidence gắn với digest.
- [ ] Cùng artifact được promote qua các môi trường hoặc có lý do rõ cho build khác.
- [ ] Application config/runtime profile/secret binding được version hóa riêng.
- [ ] Không dùng mutable tag làm bằng chứng duy nhất về version đang chạy.

### Deployment và promotion

- [ ] Deployment record có desired/observed revision, actor, approval và operation ID.
- [ ] Promotion gates theo environment, artifact evidence, compatibility và health.
- [ ] Canary/rolling/blue-green có SLI gates và tiêu chí pause/rollback.
- [ ] Database/event migration có compatibility và recovery plan.
- [ ] Partial failures có idempotency, reconciliation và resource readback.

### Health và observability

- [ ] Tách process, readiness, workload, service, business và platform health.
- [ ] Online, worker, job có health contract/SLI phù hợp.
- [ ] Synthetic checks ghi vantage point, identity, endpoint và timestamp.
- [ ] Health status có freshness; stale/missing data chuyển UNKNOWN.
- [ ] Canary health theo revision/cohort, không bị stable che khuất.
- [ ] Catalog hiển thị environment, artifact/config/runtime version, health và source.
- [ ] Metrics không chứa secrets/PII hoặc labels cardinality không kiểm soát.

### Governance và DX

- [ ] API phân biệt requested/approved/desired/observed/health.
- [ ] Approval gắn release, environment, diff, evidence và expiry.
- [ ] Developer có links tới logs, metrics, traces, runbook và owner.
- [ ] Service catalog chỉ công bố thông tin theo quyền và độ mới.
- [ ] Có tests cho promotion, canary, rollback, telemetry outage và drift.
- [ ] Có quy trình xử lý dependency/platform incidents riêng với app incidents.

### Câu hỏi tự luyện

1. Vì sao Git tag `v2.4.1` không đủ để chứng minh production đang chạy đúng nội dung đã kiểm thử?
2. Nếu dev và staging có cùng digest nhưng config revision khác, đó có phải vi phạm nguyên tắc promote cùng artifact không?
3. Một pod readiness pass nhưng API error rate tăng thì health tổng hợp nên hiển thị thế nào?
4. Tại sao một health check từ cluster không chứng minh endpoint public/private đang truy cập được từ mọi consumer?
5. Khi canary và stable chạy hai digest, catalog cần biểu diễn thông tin gì để không gây hiểu nhầm?
6. Vì sao database migration có thể khiến rollback image cũ không an toàn?
7. Nếu health telemetry mất trong rollout, tại sao gate không nên coi là pass?
8. Worker throughput tăng nhưng DLQ và duplicate side effects cũng tăng, release có healthy không?
9. Job chưa tới lịch chạy lần đầu nên được hiển thị trạng thái nào?
10. Làm thế nào để phân biệt desired version mới với observed version cũ sau image pull failure?

**Kết luận:** theo dõi phiên bản và sức khỏe của ứng dụng qua nhiều môi trường là khả năng nền tảng giúp **biết chính xác điều gì đã được phát hành, điều gì thực sự đang chạy và dịch vụ đang đáp ứng mục tiêu nào**. IDP cần liên kết source revision, artifact digest, evidence, config/runtime profile, deployment operation và observed health; hỗ trợ promote cùng artifact qua dev, staging và production; đồng thời cung cấp health gates phù hợp với API, worker và scheduled job. Khi version inventory, service catalog, SLI/SLO, rollout và recovery cùng dùng một hợp đồng có thể kiểm chứng, developer có thể tự phục vụ nhanh hơn và đội vận hành có đủ bằng chứng để phát hiện, khoanh vùng và phục hồi sự cố an toàn.
