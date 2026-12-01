# Hiển thị riêng trạng thái pipeline, đồng bộ và sức khỏe ứng dụng

Một developer mở portal và thấy dòng trạng thái **Deployment: Failed**. Nhưng điều gì thực sự thất bại? CI pipeline có thể đã build và publish image thành công; GitOps controller có thể đã đồng bộ manifest vào cluster; trong khi ứng dụng lại không khởi động được vì thiếu secret. Một tình huống khác: pipeline vẫn đang chạy, GitOps đã sync desired revision, nhưng canary đang trả lỗi HTTP tăng cao. Nếu IDP gộp tất cả vào một nhãn **Success/Failed**, developer không biết cần sửa code, chờ controller, kiểm tra cấu hình hay gọi đội vận hành.

Một **Internal Developer Platform (IDP)** đáng tin cậy phải hiển thị riêng ít nhất ba trạng thái:

1. **Pipeline status:** CI/CD workflow đã nhận, chạy build/test/package/publish hoặc các job liên quan tới đâu?
2. **Sync/reconciliation status:** hệ thống triển khai đã đọc desired state, áp dụng và hội tụ tài nguyên tới revision nào?
3. **Application health:** workload thực tế có sẵn sàng, phục vụ đúng và đáp ứng các tín hiệu vận hành cần thiết không?

Ba trạng thái có liên hệ nhưng trả lời ba câu hỏi khác nhau. Chúng có thể tiến triển với tốc độ khác nhau, có nguồn sự thật khác nhau và cần owner xử lý khác nhau. Portal có nhiệm vụ **tổng hợp có ngữ cảnh**, giữ nguyên nguồn và thời điểm quan sát, giúp developer hiểu điều gì đang xảy ra mà không tạo ra một kết luận xanh/đỏ giả.

Bài thuộc chương **Phân phối phần mềm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Module hướng tới việc thiết kế IDP như một sản phẩm nội bộ giúp developer tự tạo service, cấp tài nguyên và triển khai qua golden path, kết hợp service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm nhà phát triển. Bài này tập trung vào **trạng thái delivery có thể giải thích được**: pipeline, sync và application health được đo, lưu, hiển thị và xử lý như những miền trạng thái riêng.

Các resource, API và tên <code>idp.example/v1</code> dưới đây là **mô hình tham khảo**, không phải API chính thức của CI engine, GitOps controller, Kubernetes hay monitoring vendor cụ thể.

> **Nguyên tắc:** Pipeline xanh không có nghĩa ứng dụng khỏe; GitOps sync thành công không có nghĩa rollout hoàn tất; readiness tốt không chứng minh đúng artifact mới đang chạy. Mỗi trạng thái phải có **chủ sở hữu, nguồn dữ liệu, revision, thời điểm và điều kiện kết luận** riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trạng thái **pipeline execution**, **desired-state sync/reconciliation** và **application/runtime health**.
2. Giải thích vì sao ba miền trạng thái có thể khác nhau mà không mâu thuẫn.
3. Xác định source of truth và owner cho từng trạng thái, không để portal tự suy diễn thay backend.
4. Thiết kế state model với phase, condition, generation, revision, observedAt và reason code.
5. Phân biệt GitOps **Synced/OutOfSync**, CD **Progressing/Degraded** và ứng dụng **Ready/Unhealthy**.
6. Kết hợp readiness/liveness/startup probes với service-level signals, SLO và dependency health.
7. Xây dựng trang Delivery Status giúp developer trả lời “đang chờ gì, lỗi ở đâu, ai xử lý?”.
8. Xử lý event trùng/đến trễ, polling, stale observation, partial rollout và trạng thái Unknown.
9. Thiết kế aggregation rules tránh false green/false red, đặc biệt khi có nhiều replicas hoặc nhiều backend.
10. Thiết kế alert routing, error taxonomy, runbook và escalation theo ownership.
11. Viết contract tests cho state mapping, freshness, generation và health conditions.
12. Đo thời gian feedback, sync, rollout, application recovery và mức độ tự phục vụ.

## 2. Một tình huống: pipeline xanh nhưng service không khỏe

Giả sử component <code>booking-api</code> thuộc <code>team-rentals</code>. Developer merge commit C; CI chạy unit/contract tests, build image digest D và publish registry thành công. GitOps repository được cập nhật sang D; controller đọc commit G và apply Deployment. Tuy nhiên pod mới không Ready vì thiếu binding tới database secret.

| Lớp trạng thái | Kết quả | Nguồn xác nhận |
| --- | --- | --- |
| Pipeline | **Succeeded** | CI run và test/build reports |
| GitOps sync | **Synced** | GitOps controller |
| Rollout | **Progressing/Degraded** | CD/controller rollout status |
| Application health | **Unhealthy** | Runtime probes và telemetry |
| Developer action | Kiểm tra secret binding/config | Team owner + platform support |

Trong trường hợp này, nói “pipeline deploy failed” không đủ chính xác. Pipeline có thể đã kết thúc tốt; sync cũng có thể hoàn tất; vấn đề nằm ở **application rollout/health**.

Một trường hợp khác: CI pipeline đang chạy test lâu, nhưng GitOps vẫn đồng bộ revision cũ và ứng dụng cũ vẫn khỏe. Nếu portal hiển thị service **Healthy**, đó là đúng cho revision đang chạy nhưng không có nghĩa release mới đã triển khai.

### 2.1. Bốn câu hỏi trên màn hình

- **Pipeline:** Build/test/publish của commit và run nào? Đang ở stage nào?
- **Sync:** Desired revision nào đã được controller đọc và apply? Có drift hay lỗi reconcile không?
- **Rollout:** Bao nhiêu replicas đã cập nhật? Revision mới có đang nhận traffic không?
- **Health:** Ứng dụng đang phục vụ thế nào? Có đáp ứng readiness, error rate, latency và SLO không?

Tách các câu hỏi này giúp developer hành động đúng và support team nhận đúng loại incident.

## 3. Ba miền trạng thái và trách nhiệm riêng

| Miền | Đối tượng theo dõi | Câu hỏi chính | Nguồn có thẩm quyền |
| --- | --- | --- | --- |
| **Pipeline execution** | CI workflow, job, stage, artifact | Source đã được build/test/publish ra sao? | CI engine/test runner/registry |
| **Sync/reconciliation** | Desired revision và resource state | Controller đã áp dụng desired state chưa? | GitOps/CD controller |
| **Application health** | Pods/instances, service endpoints, SLI/SLO | Ứng dụng có hoạt động tốt không? | Runtime, health probes, telemetry/monitoring |
| **Release eligibility** | Artifact, evidence, approval, target | Artifact có được phép triển khai không? | Release policy/approval authority |

Release eligibility là gate liên quan nhưng không đồng nhất với pipeline, sync hoặc health. Một artifact có thể đã đủ điều kiện nhưng chưa deploy; ứng dụng cũ có thể khỏe trong khi artifact mới bị policy block.

### 3.1. Pipeline status không phải deployment status

CI run có thể kết thúc ở <code>Succeeded</code> sau khi publish image. Nếu pipeline còn có stage deploy, trạng thái tổng pipeline có thể bao gồm deploy stage; nhưng phải giữ **job/stage-level status** để biết bước nào hoàn tất. Không suy từ CI pipeline success rằng CD controller đã reconcile runtime.

### 3.2. Sync status không phải health status

GitOps controller có thể apply mọi resource thành công và đánh dấu <code>Synced</code>, trong khi ứng dụng crash loop hoặc không truy cập được database. Sync nói về **desired resource state**, health nói về **khả năng vận hành của workload/service**.

### 3.3. Health status không chứng minh release mới

Service cũ vẫn có thể phục vụ tốt trong lúc rollout revision mới thất bại. Một badge “Healthy” cấp service cần đi cùng revision/digest/observedAt để developer biết **phiên bản nào đang khỏe**.

## 4. Kiến trúc trạng thái delivery

~~~mermaid
flowchart TD
    SRC["Source commit C"] --> CI["CI engine"]
    CI --> PIPE["Pipeline run/job status"]
    CI --> REG["Artifact registry: digest D"]
    REG --> REL["Release policy / eligibility"]
    GIT["Desired Git revision G"] --> CD["GitOps/CD controller"]
    REL --> CD
    CD --> SYNC["Sync / reconciliation status"]
    CD --> RUNTIME["Runtime workloads"]
    RUNTIME --> HEALTH["Application health / SLI / SLO"]
    PIPE --> IDP["IDP delivery status projection"]
    SYNC --> IDP
    HEALTH --> IDP
    REL --> IDP
    IDP --> DEV["Developer / owner / on-call"]
~~~

IDP có thể xây **projection** tổng hợp để hiển thị trải nghiệm nhất quán, nhưng không trở thành source of truth cho CI, CD hoặc monitoring. Nó nên lưu liên kết đến native run, Git change, controller application, deployment revision và health dashboard.

### 4.1. Một thao tác deploy có thể gắn nhiều operation

Một request deploy có thể:

1. Tham chiếu một artifact đã được build trước đó.
2. Tạo GitOps PR hoặc gọi Deployment API.
3. Chờ approval.
4. Chờ controller sync.
5. Chờ rollout.
6. Chờ health analysis.

Không nên gộp tất cả thành một lần “pipeline run” giả nếu các backend thực thi độc lập. Dùng <code>deliveryOperationId</code> liên kết các sub-operations, giữ native IDs riêng.

### 4.2. Source of truth và owner

| Field | Source of truth | Owner xử lý khi lỗi |
| --- | --- | --- |
| CI phase/job | CI engine | CI operator hoặc service owner tùy stage |
| Test result | Test runner/evidence store | Service owner/test owner |
| Artifact existence/digest | Registry | Registry operator/CI |
| Desired Git revision | Git repository | Repo owner/release owner |
| Sync/drift | GitOps controller | CD/GitOps operator |
| Rollout progress | CD/runtime controller | Workload owner + CD operator |
| Readiness/restarts | Runtime/orchestrator | Service owner/platform runtime |
| Error rate/latency/SLO | Monitoring/telemetry | Service on-call |
| Release eligibility | Policy/approval service | Security/release authority |

Không chuyển mọi lỗi về đội platform chỉ vì portal hiển thị tất cả trên cùng một trang.

## 5. State model: phase, condition và revision

Một trạng thái dễ dùng nên có nhiều lớp:

- **Phase:** trạng thái tổng của đúng đối tượng (ví dụ <code>Running</code>, <code>Progressing</code>, <code>Ready</code>).
- **Conditions:** những kết luận độc lập như <code>Synced</code>, <code>RolloutComplete</code>, <code>Available</code>.
- **Reason:** mã nguyên nhân máy đọc được.
- **Message:** giải thích ngắn cho developer.
- **Revision/generation:** trạng thái này áp dụng cho desired revision nào.
- **Source/observedAt:** hệ thống nào xác nhận và khi nào.
- **Native reference:** link tới log, run, application hoặc dashboard.

### 5.1. Condition contract minh họa

~~~yaml
apiVersion: idp.example/v1
kind: DeliveryStatus
metadata:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/staging
spec:
  desired:
    artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    configRevisionRef: config-revision:org-rental/booking-staging-19
    generation: 12
status:
  observed:
    generation: 11
    artifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    configRevisionRef: config-revision:org-rental/booking-staging-18
  conditions:
    - type: PipelineSucceeded
      status: "True"
      reason: RequiredJobsPassed
      observedAt: "2026-12-01T09:00:00Z"
      sourceRef: ci-run:org-rental/build-381
    - type: Synced
      status: "True"
      reason: DesiredRevisionApplied
      observedAt: "2026-12-01T09:03:00Z"
      sourceRef: gitops-app:org-rental/booking-staging
    - type: RolloutComplete
      status: "False"
      reason: NewReplicasNotReady
      observedAt: "2026-12-01T09:04:00Z"
      sourceRef: deployment:org-rental/booking-staging
    - type: ApplicationHealthy
      status: "False"
      reason: ReadinessProbeFailing
      observedAt: "2026-12-01T09:04:00Z"
      sourceRef: health:org-rental/booking-staging
~~~

Đây là schema minh họa. Các điều kiện phải do hệ thống có thẩm quyền cập nhật, không nhận các giá trị <code>True</code> từ developer request.

### 5.2. True, False và Unknown

- **True:** source đã xác nhận điều kiện đúng cho revision tương ứng.
- **False:** source đã xác nhận điều kiện chưa đạt hoặc vi phạm.
- **Unknown:** không đủ dữ liệu, source unavailable hoặc dữ liệu quá cũ.

<code>Unknown</code> không đồng nghĩa <code>False</code>, và cũng không được tự xem như <code>True</code>. Nếu monitoring mất kết nối, ứng dụng có thể vẫn khỏe nhưng portal không có bằng chứng hiện tại.

### 5.3. Condition không thay phase

Một rollout có thể <code>Progressing</code> trong khi <code>Synced=True</code> và <code>ApplicationHealthy=Unknown</code>. Điều này không mâu thuẫn; từng condition nói về một khía cạnh khác nhau.

## 6. Pipeline status: theo dõi execution đến đúng artifact

Pipeline status cần giữ những thông tin quan trọng:

- Native pipeline/run ID và source commit.
- Trigger: pull request, push, tag, manual, schedule hoặc promotion.
- Build profile/workflow version.
- Job/stage hiện tại và phase.
- Test suites, kết quả và subject.
- Artifact digest/publish state.
- Started/finished/queue timestamps.
- Actor/requester và correlation ID.
- Native logs URL hoặc diagnostic reference theo quyền.

### 6.1. Pipeline phase gợi ý

| Phase | Ý nghĩa | Terminal? |
| --- | --- | --- |
| <code>Requested</code> | IDP đã nhận yêu cầu | Không |
| <code>Queued</code> | CI nhận run, đang chờ executor | Không |
| <code>Running</code> | Job/stage đang thực thi | Không |
| <code>Verifying</code> | Tổng hợp tests/evidence/artifact | Không |
| <code>Succeeded</code> | Required pipeline contract hoàn tất | Có |
| <code>Failed</code> | Job/pipeline thất bại | Có |
| <code>Cancelled</code> | CI xác nhận đã hủy | Có |
| <code>TimedOut</code> | Backend xác nhận timeout | Có |
| <code>Unknown</code> | Không xác minh được backend state | Không nên tự kết luận terminal |

### 6.2. Pipeline tổng có thể che mất job-level failure

Một workflow có lint, unit, integration, build và publish. Nếu integration test bị skip theo điều kiện, pipeline tổng có thể vẫn xanh; policy cần biết test đó **được skip hợp lệ hay bị bỏ qua ngoài ý muốn**. Portal nên hiển thị required/optional jobs và lý do skip.

### 6.3. Build succeeded nhưng artifact publish chưa xong

Nếu build stage hoàn tất nhưng registry push đang retry, pipeline chưa đạt <code>ArtifactPublished</code>. Tách condition <code>BuildSucceeded</code>, <code>TestsPassed</code>, <code>ArtifactPublished</code> và <code>ArtifactVerified</code>. Không dùng một dấu xanh để đại diện mọi bước.

### 6.4. Test result gắn với subject

Test report có thể gắn commit, build run, artifact digest hoặc deployment revision. Portal cần hiển thị đúng subject; unit tests trên source không tự chứng minh image đã smoke-tested. Evidence mismatch là lỗi release/policy, không chỉ là vấn đề trình bày.

## 7. Sync status: desired state đã hội tụ chưa?

Trong GitOps, controller quan sát Git revision và trạng thái resource. Những trạng thái quan trọng:

| Trạng thái | Ý nghĩa tham khảo |
| --- | --- |
| <code>Unknown</code> | Chưa đọc được trạng thái hiện tại |
| <code>OutOfSync</code> | Desired và live resource khác theo comparison rules |
| <code>Synced</code> | Resource được so sánh đang khớp desired revision theo controller |
| <code>Progressing</code> | Một số resource/rollout chưa đạt trạng thái ổn định |
| <code>Degraded</code> | Controller hoặc health evaluation xác định resource không khỏe |
| <code>Suspended</code> | Reconciliation bị tạm dừng |
| <code>Missing</code> | Resource mong muốn chưa tồn tại hoặc không quan sát được |

Tên trạng thái và semantics tùy controller. IDP cần **mapping theo provider adapter**, không giả định mọi backend định nghĩa giống nhau.

### 7.1. Sync khác rollout

Controller có thể apply Deployment spec với image D thành công và đánh dấu resource <code>Synced</code>. Kubernetes sau đó tạo ReplicaSet/pods; pod có thể Pending, ImagePullBackOff hoặc CrashLoopBackOff. Vì thế phải có rollout/health conditions riêng.

### 7.2. Desired revision và observed revision

Một GitOps application có thể đã đọc commit G12, nhưng một số resource chưa hội tụ; hoặc controller đang ở G11 trong khi Git đã có G12. Portal cần giữ:

- Desired Git commit/revision.
- Controller-observed revision.
- Last-applied revision nếu backend cung cấp.
- Resource-level sync conditions.
- Timestamp và lỗi reconcile.

Không nói “đã sync commit mới” chỉ vì PR đã merge.

### 7.3. Drift cần được diễn giải

Drift có thể do manual patch, controller khác, defaulting/mutating admission hoặc field ownership. Không phải mọi field diff đều là incident; cần biết field nào platform cho phép runtime controller tự quản lý. Nhưng drift trên image digest, secret binding hay security policy có thể rất quan trọng.

### 7.4. Sync API backend

Deployment API không nhất thiết có trạng thái <code>Synced</code>. Backend có thể cung cấp <code>Accepted</code>, <code>Dispatched</code>, <code>Applied</code>, <code>Progressing</code> hoặc native operation state. Adapter nên ánh xạ sang condition có ý nghĩa như <code>DesiredApplied</code>, đồng thời giữ native status và URL.

## 8. Application health: workload sống chưa chắc service khỏe

Application health có nhiều tầng:

1. **Process/container state:** process có chạy, restart hay crash?
2. **Startup/readiness/liveness probes:** ứng dụng đã khởi tạo, có thể nhận traffic và còn sống?
3. **Service routing:** endpoint/service discovery/ingress có route tới instances?
4. **Dependency health:** database, queue, cache, external API có đáp ứng?
5. **Functional health:** request thực hiện nghiệp vụ thành công?
6. **Service-level indicators:** error rate, latency, saturation, throughput.
7. **SLO/error budget:** trải nghiệm trong cửa sổ đo có đạt mục tiêu không?

Một pod <code>Running</code> chỉ nói container đang ở trạng thái runtime nhất định. Nó không đảm bảo readiness hoặc business function.

### 8.1. Ba probe không giống nhau

| Probe | Câu hỏi | Hành động khi fail |
| --- | --- | --- |
| **Startup** | Ứng dụng đã hoàn tất khởi động chưa? | Runtime có thể chờ startup, chưa chạy các probe khác theo cấu hình |
| **Readiness** | Instance có thể nhận traffic không? | Ngừng route traffic tới instance theo orchestrator |
| **Liveness** | Process có bị kẹt/cần restart không? | Runtime có thể restart container |

Không dùng liveness để kiểm tra mọi dependency ngoài; database outage diện rộng mà liveness fail có thể khiến toàn bộ instances restart liên tục. Readiness có thể phản ánh khả năng phục vụ nhưng phải tránh tạo cascade khi một dependency chập chờn.

### 8.2. Probe endpoint không phải SLO

<code>/healthz</code> trả 200 có thể chỉ chứng minh process còn trả HTTP. <code>/ready</code> có thể kiểm tra những điều kiện cần để nhận request. Nhưng SLO về tỷ lệ booking thành công hoặc p95 latency cần dữ liệu telemetry/SLI, không thể suy ra từ probe đơn giản.

### 8.3. Business health

Với <code>booking-api</code>, service có thể Ready nhưng mọi yêu cầu tạo booking bị từ chối vì dependency hoặc business rule. Có thể cần synthetic checks hoặc business metrics như tỷ lệ booking success, nhưng phải tuân thủ privacy và không ghi dữ liệu khách hàng vào portal logs.

## 9. Dependency health: healthy local, degraded end-to-end

Một service có thể khỏe ở tầng process nhưng phụ thuộc đang lỗi:

~~~mermaid
flowchart TD
    USER["Client request"] --> API["booking-api"]
    API --> DB["PostgreSQL"]
    API --> QUEUE["Booking event queue"]
    API --> PAY["Payment API"]
    DB --> DBH["DB health"]
    QUEUE --> QH["Queue lag/availability"]
    PAY --> PH["Payment error/latency"]
    API --> APPH["Application health"]
    DBH --> SVC["End-to-end service view"]
    QH --> SVC
    PH --> SVC
    APPH --> SVC
~~~

### 9.1. Không cộng dependency health một cách máy móc

Nếu một dependency optional đang lỗi nhưng core booking vẫn hoạt động, service không nhất thiết phải <code>Unhealthy</code> hoàn toàn. Cần phân biệt:

- **Critical dependency:** service không thể thực hiện core function.
- **Degraded dependency:** một số tính năng bị ảnh hưởng.
- **Optional dependency:** có fallback/feature flag.
- **External dependency:** không do team service sở hữu; cần hiển thị owner/incident link.
- **Shared platform dependency:** có thể ảnh hưởng nhiều services cùng lúc.

### 9.2. Health propagation

Portal có thể biểu diễn service <code>Degraded</code> vì payment API lỗi, đồng thời chỉ ra dependency owner và ảnh hưởng. Nhưng không nên chuyển trạng thái dependency thành trạng thái pipeline. CI vẫn Succeeded; deployment có thể Ready theo Kubernetes; service-level availability có thể Degraded.

### 9.3. Tránh vòng phụ thuộc health

Nếu health check của service A gọi service B, còn health check của B gọi A, một lỗi có thể tạo vòng cascade. Health endpoint nên kiểm tra đúng dependency cần thiết và tránh tạo traffic lớn hoặc deadlock khi hệ thống đang sự cố.

## 10. Rollout health và application health là hai lớp gần nhau

CD controller theo dõi rollout: số replicas desired/updated/ready, progress deadline, canary steps, analysis results. Monitoring theo dõi application: error/latency/business SLIs, dependencies và SLO.

| Tình huống | Rollout | Application health |
| --- | --- | --- |
| Tất cả replicas mới Ready, nhưng business errors tăng | Có thể Complete | Degraded/Unhealthy |
| 2/3 replicas mới Ready, traffic vẫn phục vụ từ bản cũ | Progressing | Có thể Healthy theo service-level |
| Pods không pull được image | Failed/Progressing | Có thể service cũ vẫn Healthy |
| Canary mới khỏe, old replicas khỏe | Progressing | Có thể Healthy |
| HPA tăng replicas trong khi rollout hoàn tất | Có thể Complete | Đánh giá riêng |
| App Ready nhưng p99 latency vượt SLO | Complete | Degraded theo SLO |
| Controller mất kết nối, runtime vẫn phục vụ | Unknown/Stale | Có thể Healthy nếu monitoring còn dữ liệu |

### 10.1. Health scope phải ghi rõ

Một trạng thái health cần nói nó thuộc:

- Container/pod/instance.
- Workload/Deployment.
- Component/service.
- Environment/region.
- User journey/business capability.

Không so sánh <code>pod Ready</code> với <code>service SLO Healthy</code> như cùng một cấp.

### 10.2. Traffic distribution quan trọng

Trong rolling update, 2 replicas mới có thể Ready nhưng chưa nhận traffic; hoặc canary nhận 10% traffic trong khi phần còn lại dùng bản cũ. Application health cần ghi **revision/traffic scope** nếu kết luận chỉ áp dụng cho canary.

## 11. State aggregation: một nhãn tổng không được che sự thật

Developer muốn một trạng thái tổng quan, nhưng portal phải giữ các thành phần riêng.

### 11.1. Một ma trận diễn giải

| Pipeline | Sync | Rollout | App health | Cách diễn giải |
| --- | --- | --- | --- | --- |
| Running | Synced (old desired) | Stable old revision | Healthy | Release mới chưa xong; service cũ đang khỏe |
| Succeeded | OutOfSync | Not started | Healthy old revision | Artifact sẵn sàng, desired chưa hội tụ |
| Succeeded | Synced | Progressing | Healthy | Rollout đang thay phiên bản; app hiện phục vụ được |
| Succeeded | Synced | Complete | Unhealthy | Deploy đã apply nhưng ứng dụng có vấn đề |
| Failed | Synced (old) | Stable | Healthy | Pipeline mới thất bại; bản đang chạy vẫn khỏe |
| Succeeded | Unknown | Unknown | Stale | Không đủ dữ liệu sync/runtime |
| Succeeded | Synced | Complete | Healthy | Delivery target hiện đạt các điều kiện đã định nghĩa |
| Blocked | Synced old | Stable old | Healthy | Release bị policy block; service cũ vẫn hoạt động |
| Succeeded | Synced | Degraded | Degraded | Revision mới áp dụng nhưng rollout/health không đạt |

Bảng này không phải truth table tuyệt đối. Backend semantics và service contract quyết định chi tiết. Mục tiêu là **không suy ra một miền từ miền khác**.

### 11.2. Gợi ý trạng thái tổng hợp

Có thể hiển thị:

- **Deploying:** một operation đang chạy; kèm sub-status.
- **Attention required:** có condition False cần hành động.
- **Blocked:** policy/approval chặn hành động tiếp theo.
- **Healthy (current revision):** revision hiện tại đạt health, nhưng có thể không phải candidate mới nhất.
- **Unknown/Stale:** không đủ dữ liệu mới.
- **Ready for promotion:** artifact/policy đủ điều kiện nhưng chưa deploy target.

Không nên đặt một màu xanh duy nhất cho service nếu release mới chưa được apply hoặc dữ liệu health đã stale.

### 11.3. Ưu tiên điều kiện theo mục tiêu

Nếu câu hỏi là “service đang phục vụ người dùng thế nào?”, application health và SLO quan trọng hơn pipeline mới nhất. Nếu câu hỏi là “release 42 đã triển khai chưa?”, cần pipeline/evidence, desired revision, sync, rollout và observed digest/config. Dashboard cần phân biệt **service status** với **release operation status**.

### 11.4. Không dùng AND/OR đơn giản cho mọi condition

Một ứng dụng có optional dependency degraded không nhất thiết toàn service down. Ngược lại, tất cả pods Ready không có nghĩa SLO đạt. Định nghĩa health aggregation theo **service criticality, user journey, dependency importance và SLO**, có owner phê duyệt.

## 12. DeliveryStatus API và UI contract

Một API IDP có thể cung cấp các endpoint:

~~~http
GET /api/v1/components/{componentId}/delivery-status
GET /api/v1/environments/{environmentId}/components/{componentId}/status
GET /api/v1/pipeline-runs/{runId}
GET /api/v1/deployments/{deploymentId}/sync-status
GET /api/v1/deployments/{deploymentId}/health
GET /api/v1/operations/{operationId}
~~~

Các endpoint là ví dụ, không phải API chuẩn của vendor. Có thể cung cấp một endpoint tổng hợp, nhưng response cần tách phần <code>pipeline</code>, <code>sync</code>, <code>rollout</code>, <code>health</code> và <code>release</code>.

### 12.1. Response minh họa

~~~json
{
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/staging",
  "desired": {
    "generation": 12,
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configRevisionRef": "config-revision:org-rental/booking-staging-19"
  },
  "pipeline": {
    "phase": "Succeeded",
    "nativeRunRef": "ci-run:org-rental/build-381",
    "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "observedAt": "2026-12-01T09:00:00Z"
  },
  "sync": {
    "phase": "Synced",
    "desiredRevision": "git-revision:org-rental/deploy-staging-19",
    "observedRevision": "git-revision:org-rental/deploy-staging-19",
    "observedAt": "2026-12-01T09:03:00Z"
  },
  "rollout": {
    "phase": "Progressing",
    "updatedReplicas": 2,
    "readyReplicas": 2,
    "desiredReplicas": 3,
    "observedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "observedAt": "2026-12-01T09:04:00Z"
  },
  "health": {
    "phase": "Degraded",
    "scope": "service",
    "reason": "DependencyErrorRateElevated",
    "observedAt": "2026-12-01T09:04:30Z",
    "sourceRef": "monitoring:org-rental/booking-staging"
  },
  "summary": {
    "phase": "AttentionRequired",
    "message": "Pipeline và sync đã hoàn tất; rollout còn 1 replica và service health đang degraded."
  }
}
~~~

Đây là dữ liệu giả định. Nếu <code>observedDigest</code> chưa được runtime xác nhận, API phải để null/Unknown, không copy giá trị desired.

### 12.2. Source và freshness trên từng miền

Pipeline có thể được quan sát lúc 09:00, sync lúc 09:03 và health lúc 09:04:30. Không gắn một timestamp chung làm người đọc tưởng mọi dữ liệu được xác minh cùng lúc. Mỗi miền có <code>sourceRef</code>, <code>observedAt</code> và <code>freshness</code> riêng.

### 12.3. Status endpoint không thay native diagnostics

Portal nên cung cấp deep link có quyền tới CI logs, GitOps application diff/events, CD rollout details và monitoring dashboard. Không proxy secrets/log thô vào một API công khai nội bộ chỉ để UI tiện hơn.

## 13. Error taxonomy: gắn lỗi với đúng stage và owner

| Reason code minh họa | Miền | Triệu chứng | Owner/next action |
| --- | --- | --- | --- |
| <code>BUILD_FAILED</code> | Pipeline | Compile/package lỗi | Service owner/CI job owner |
| <code>REQUIRED_TEST_FAILED</code> | Pipeline | Test suite không đạt | Developer/test owner |
| <code>RUNNER_UNAVAILABLE</code> | Pipeline | Job không có executor | CI operator |
| <code>ARTIFACT_PUBLISH_FAILED</code> | Pipeline/registry | Push/manifest lỗi | CI/registry operator |
| <code>ARTIFACT_EVIDENCE_MISSING</code> | Release | Thiếu provenance/test evidence | CI/security owner |
| <code>GIT_REVISION_NOT_OBSERVED</code> | Sync | Controller chưa đọc revision mới | GitOps operator |
| <code>RESOURCE_OUT_OF_SYNC</code> | Sync | Live và desired khác | CD/GitOps owner |
| <code>APPLY_PERMISSION_DENIED</code> | Sync | Controller không có quyền | Platform/IAM owner |
| <code>RESOURCE_MISSING</code> | Sync | Resource mong muốn chưa tồn tại | Deployment owner |
| <code>IMAGE_PULL_DENIED</code> | Rollout/runtime | Runtime không pull được image | Registry/runtime owner |
| <code>CONFIG_REFERENCE_NOT_FOUND</code> | Rollout/runtime | Config/secret binding thiếu | Service/platform owner |
| <code>READINESS_PROBE_FAILED</code> | Health/rollout | Instance chưa nhận traffic | Service owner |
| <code>RESTART_LOOP</code> | Health | Container restart liên tục | Service owner/on-call |
| <code>DEPENDENCY_UNAVAILABLE</code> | Application health | DB/queue/API lỗi | Dependency owner + service owner |
| <code>ERROR_RATE_BREACH</code> | Application health | SLI vượt ngưỡng | Service on-call |
| <code>LATENCY_SLO_BREACH</code> | Application health | Latency vượt SLO | Service on-call |
| <code>OBSERVATION_STALE</code> | Projection | Nguồn không cập nhật | IDP integration/observability |
| <code>STATUS_MAPPING_UNKNOWN</code> | Adapter | Backend phase chưa map | Platform integration owner |

### 13.1. Error envelope

~~~json
{
  "conditionType": "ApplicationHealthy",
  "status": "False",
  "reason": "DependencyUnavailable",
  "message": "booking-api không kết nối được database production.",
  "sourceSystem": "monitoring:org-rental/booking-production",
  "observedAt": "2026-12-01T09:04:30Z",
  "ownerRef": "team:org-rental/team-rentals",
  "supportRouteRef": "support:org-rental/booking-oncall",
  "relatedRefs": [
    "deployment:org-rental/booking-production",
    "config-revision:org-rental/booking-production-19"
  ],
  "nextActions": [
    "Kiểm tra database binding và network policy.",
    "Đối chiếu secret version đã được workload nạp."
  ]
}
~~~

Reason code cần ổn định cho máy và dashboard; message có thể thân thiện cho developer. Không đưa secret values, PII hoặc internal stack traces không được phép vào response.

### 13.2. Một lỗi có thể có nhiều owner phối hợp

Database outage có thể do database platform, nhưng service owner vẫn chịu trách nhiệm đánh giá ảnh hưởng và fallback. Portal nên hiển thị **primary owner và dependency owner**, tránh chuyển trách nhiệm vòng quanh.

## 14. Freshness và Unknown: trạng thái cũ không phải trạng thái hiện tại

Một dashboard có thể hiển thị health xanh từ 30 phút trước dù monitoring API đã mất kết nối. Nếu không có freshness, developer có thể tin một kết luận đã lỗi thời.

### 14.1. Mỗi nguồn có freshness policy riêng

| Nguồn | Freshness cần cân nhắc | Khi quá cũ |
| --- | --- | --- |
| CI terminal run | Thường không đổi sau terminal, nhưng cần giữ native record | Terminal result vẫn hợp lệ; không cần gọi là stale chỉ vì cũ |
| CI running job | Cần cập nhật progress/heartbeat | Running stale hoặc Unknown theo backend |
| GitOps sync | Cần biết controller reconcile revision mới chưa | Sync Unknown/Stale |
| Rollout | Cần theo dõi replica/conditions trong quá trình deploy | Progress Unknown/Stale |
| Runtime probes | Phụ thuộc chu kỳ scrape/health checks | Health Unknown/Stale |
| SLO/SLI window | Phải nêu cửa sổ đo và thời gian cập nhật | Incomplete/Stale window |
| External dependency | Theo telemetry/contract | Unknown nếu không thể xác minh |

Không có một TTL duy nhất đúng cho mọi loại trạng thái. **Terminal CI result** có thể giữ nguyên lịch sử lâu dài; health hiện tại cần freshness ngắn hơn.

### 14.2. Last observed và current status

Lưu:

- <code>lastObservedAt</code>: lần gần nhất source trả kết quả.
- <code>sourceUpdatedAt</code>: thời điểm event/source nói trạng thái xảy ra nếu có.
- <code>ingestedAt</code>: lúc IDP nhận/ghi event.
- <code>freshnessState</code>: Fresh, Stale hoặc Unknown.
- <code>observationAge</code>: tuổi dữ liệu tính tại thời điểm response.

Không nhầm thời gian event với thời gian ingest; event đến trễ có thể có <code>sourceUpdatedAt</code> cũ nhưng vừa được nhận.

### 14.3. Unknown không phải healthy và không phải failed

Nếu controller mất kết nối nhưng monitoring vẫn thấy app phục vụ bình thường, sync có thể Unknown trong khi app health vẫn Healthy. Nếu monitoring mất kết nối nhưng CD báo rollout complete, application health là Unknown, không nên tự gán Healthy từ rollout.

### 14.4. Terminal state và current state khác nhau

Pipeline run <code>Succeeded</code> từ tuần trước vẫn là lịch sử đúng. Application health <code>Healthy</code> tuần trước không chứng minh service hiện tại khỏe. UI cần gắn **thời điểm và revision** để tránh dùng kết quả lịch sử như current state.

## 15. Events, polling và state reconciliation

CI, GitOps, CD và monitoring thường gửi event; event có thể trùng, thiếu hoặc đến sai thứ tự.

~~~mermaid
sequenceDiagram
    participant CI as CI engine
    participant CD as GitOps/CD controller
    participant MON as Monitoring
    participant AD as IDP adapters
    participant DB as Status projection
    participant UI as Developer portal
    CI-->>AD: PipelineCompleted event
    CD-->>AD: Sync/rollout event
    MON-->>AD: Health/alert event
    AD->>AD: Verify source, scope, revision
    AD->>DB: Guarded update by object/revision
    UI->>DB: Query delivery status
    DB-->>UI: Per-domain state + source + freshness
    AD->>CI: Periodic authoritative query
    AD->>CD: Periodic reconciliation
    AD->>MON: Query current health window
~~~

### 15.1. Event handling tối thiểu

1. Xác thực sender bằng signature/mTLS hoặc phương thức provider hỗ trợ.
2. Kiểm tra tenant, component, environment và native object mapping.
3. De-duplicate theo event ID hoặc khóa có semantics rõ.
4. So revision/generation/sequence trước khi chuyển state.
5. Lưu source event time và ingest time.
6. Không cho event cũ downgrade terminal/current state.
7. Ghi audit các transition quan trọng.
8. Poll/reconcile khi event bị mất hoặc trạng thái quan trọng cần xác nhận.

### 15.2. Một event cũ đến sau event mới

Ví dụ <code>generation=12 Progressing</code> đã được nhận; sau đó event <code>generation=11 Ready</code> tới trễ. IDP không được gán Ready cho generation 12. Cần kiểm tra native generation/revision, không dựa timestamp đơn lẻ.

### 15.3. Polling không phải thay thế event hoàn toàn

Polling giúp sửa projection khi webhook mất, nhưng có rate limits, pagination và độ trễ. Có thể kết hợp event-driven update và periodic reconciliation; với production action nhạy cảm, query source có thẩm quyền ngay trước quyết định nếu freshness yêu cầu.

### 15.4. Event health cần scope

Alert event có thể thuộc một pod, một region hoặc toàn service. Adapter phải map đúng scope. Không để pod restart đơn lẻ làm toàn bộ application <code>Unhealthy</code> nếu availability policy cho phép degraded nhưng phục vụ bình thường.

## 16. Rollout status: desired replicas, updated replicas và traffic

Với workload có nhiều replicas, một status tổng cần ghi rõ tiến trình:

~~~yaml
status:
  phase: Progressing
  desiredReplicas: 3
  updatedReplicas: 2
  readyReplicas: 2
  availableReplicas: 3
  oldRevisionReplicas: 1
  conditions:
    - type: UpdatedReplicasAvailable
      status: "True"
      reason: TwoNewReplicasReady
    - type: RolloutComplete
      status: "False"
      reason: OldRevisionStillServing
~~~

Trong ví dụ, 3 replicas vẫn available vì một replica cũ còn phục vụ. Service có thể Healthy ở cấp user traffic, nhưng rollout revision mới chưa hoàn tất.

### 16.1. Ready replica không luôn đồng nghĩa traffic active

Service mesh/ingress có thể chưa route traffic tới instance mới; canary controller có thể chỉ gửi một phần traffic. Cần đọc traffic split/routing state nếu release contract yêu cầu.

### 16.2. HPA và autoscaling

Desired replica count có thể thay đổi do HPA hoặc autoscaler. Không coi khác biệt giữa spec replica và observed replica là drift đơn giản nếu autoscaler sở hữu field đó. Field ownership và rollout controller phải được tách.

### 16.3. Stateful workloads

Database, queue broker và stateful sets có quorum/partition semantics. Không dùng công thức <code>readyReplicas == desiredReplicas</code> chung cho mọi loại service; cần health contract theo workload class.

## 17. Application health: từ probes tới SLO

Một health model có thể có nhiều tầng và cửa sổ:

| Tầng | Ví dụ tín hiệu | Phạm vi |
| --- | --- | --- |
| Process | Process alive, crash count | Instance |
| Probe | Startup/readiness/liveness | Container/pod |
| Workload | Ready/available replicas | Deployment/workload |
| Service endpoint | Endpoint availability, routing | Service/region |
| Dependency | DB connection, queue lag, payment API | Dependency |
| SLI | Request success ratio, latency, throughput | User traffic |
| SLO | Mục tiêu reliability theo cửa sổ | Service/user journey |
| Business outcome | Booking success, job completion | Business capability |

### 17.1. Không đặt health endpoint quá nặng

Probe chạy thường xuyên; nếu mỗi lần gọi phải thực hiện query phức tạp tới tất cả dependencies, health check có thể tạo thêm tải hoặc làm hệ thống cascade khi dependency lỗi. Phân biệt liveness, readiness và deep diagnostics.

### 17.2. SLO cần window và denominator

Một chỉ số “error rate 5%” phải nêu cửa sổ, request volume, loại lỗi và phạm vi. 1 lỗi trong 20 request khác 5.000 lỗi trong 100.000 request về quy mô, dù tỷ lệ bằng nhau. Không tổng hợp SLO mà bỏ mất volume và sampling.

### 17.3. Service health có thể degraded một phần

Nếu payment provider chậm nhưng booking vẫn tạo đơn ở chế độ pending, service có thể <code>Degraded</code> thay vì <code>Unhealthy</code>. Portal nên hiển thị capability bị ảnh hưởng và fallback, thay vì một nhãn khiến developer không biết tác động.

### 17.4. Không coi mọi alert là health state

Alert là tín hiệu/điều kiện đánh thức; health state là đánh giá theo contract. Một warning alert có thể chưa làm service unhealthy; một SLO burn có thể cần cảnh báo dù tất cả probes xanh.

## 18. Health policy và ngưỡng theo service class

Một service critical và một batch job có định nghĩa “healthy” khác nhau.

| Service class | Health signals phù hợp | Ví dụ trạng thái |
| --- | --- | --- |
| HTTP API | Readiness, success rate, latency, saturation, dependency | Healthy/Degraded/Unhealthy |
| Queue worker | Consumer lag, completion rate, retry/dead-letter, freshness | Healthy/Backlogged/Unhealthy |
| Scheduled batch | Last successful run, duration, output validation, schedule freshness | Healthy/Late/Failed |
| Stateful service | Quorum, replication lag, storage, failover status | Healthy/Degraded |
| Frontend/static | Availability, asset delivery, synthetic user journey | Healthy/Degraded |
| Internal tool | Availability, auth success, key workflows | Healthy/Unhealthy |

Không áp cùng health check HTTP cho một cron job không mở port. Service catalog/template nên khai báo **health profile** theo workload type.

### 18.1. SLO owner và approval

Service owner đề xuất SLI/SLO; platform cung cấp template/telemetry defaults; product/operations/security có thể đặt yêu cầu theo criticality. Không để portal tự sinh một ngưỡng tùy tiện rồi tuyên bố service đạt chuẩn.

### 18.2. Missing telemetry

Nếu service chưa instrument SLI, không nên hiển thị <code>Healthy</code> dựa trên việc không có alert. Trạng thái phù hợp có thể là <code>HealthUnknown</code> hoặc <code>TelemetryNotConfigured</code>, kèm hướng dẫn onboarding observability.

## 19. Một trang Delivery Status tốt nên hiển thị gì?

Gợi ý cấu trúc:

~~~text
Component: booking-api
Environment: staging
Owner: team-rentals

PIPELINE
  Run: build-381 / Succeeded
  Commit: 2e7b4a8...
  Tests: unit Passed, contract Passed
  Artifact: sha256:aaa... / Published and Verified

SYNC
  Desired revision: deploy-staging-19
  Controller observed: deploy-staging-19
  Sync: Synced
  Last observed: 09:03
  Native diff/events: [link]

ROLLOUT
  Updated replicas: 2/3
  Ready replicas: 2/3
  Phase: Progressing
  Reason: OldRevisionStillServing

APPLICATION HEALTH
  Phase: Degraded
  Error rate: above service target
  Dependency: database connection failures
  Last observed: 09:04:30
  Owner: team-rentals/on-call

NEXT ACTION
  Kiểm tra config/secret binding; xem rollout events.
~~~

### 19.1. Thứ tự ưu tiên thông tin

1. Tình trạng **đang ảnh hưởng người dùng** và mức độ mới của dữ liệu.
2. Revision/digest/config thực đang chạy.
3. Pipeline và release liên quan đến candidate mới.
4. Sync/rollout progress và nguyên nhân.
5. Native links, owner và next actions.

Không để badge “Pipeline succeeded” che mất application outage ở phần dưới màn hình.

### 19.2. Tách service view và release view

- **Service view:** hiện trạng runtime/health của service theo environment.
- **Release view:** hành trình của một candidate/operation từ pipeline đến rollout.
- **Pipeline view:** lịch sử CI run/job và artifact.
- **Environment view:** nhiều components và trạng thái tổng thể của target.

Một service có thể khỏe trong khi release mới thất bại; một release có thể thành công trong khi service bị degraded bởi dependency khác. Những view này trả lời câu hỏi khác nhau.

### 19.3. Có thể hiển thị nhiều trạng thái song song

Thay vì một badge duy nhất:

| Pipeline | Sync | Rollout | App health |
| --- | --- | --- | --- |
| Succeeded | Synced | Progressing | Degraded |

Đính kèm message: “Artifact đã publish và desired revision đã sync; rollout còn 1 replica; application health đang degraded do database connection errors.” Câu giải thích này giúp developer xác định hành động nhanh hơn.

## 20. Alerting và routing: gửi đúng người, đúng lúc

| Signal | Route gợi ý | Điều cần đính kèm |
| --- | --- | --- |
| Required CI test failed | Service owner/developer | Commit, run, test report |
| Shared runner unavailable | CI operator | Queue, runner pool, impact |
| Registry publish/pull outage | Registry operator + affected owners | Digest, repository, region |
| GitOps controller sync failure | CD/GitOps operator | App, desired revision, reason |
| Apply permission denied | Platform/IAM owner | Principal, target, policy decision |
| New replicas not Ready | Service owner + runtime platform | Deployment revision, events |
| Error rate/SLO burn | Service on-call | SLI window, affected revision, traffic |
| Shared dependency outage | Dependency owner + affected services | Dependency graph, blast radius |
| Health telemetry stale | Observability owner | Last sample, source, affected dashboards |

### 20.1. Alert không nên trùng lặp vô hạn

Một database outage có thể làm hàng chục services degraded. Cần correlation/grouping theo dependency/region/incident để tránh spam mỗi team một alert giống nhau. Tuy nhiên mỗi service vẫn cần có **impact context và owner**.

### 20.2. Ownership phải lấy từ catalog có xác minh

Nếu owner team không tồn tại hoặc on-call route stale, portal nên hiển thị <code>OwnerUnresolved</code> và escalation tới catalog/platform governance. Không tự gán mọi lỗi về team platform.

### 20.3. Developer feedback khác incident alert

Một unit test fail nên là feedback trong pipeline, không nhất thiết page on-call. Production SLO burn có thể cần alert severity cao. Mức độ và kênh phải theo policy service class.

## 21. RBAC và bảo vệ status/diagnostics

Status có thể tiết lộ source repo, artifact, environment topology, resource names, deployment errors và business metrics. Portal cần kiểm soát cả **xem trạng thái** lẫn **xem chi tiết diagnostics**.

| Hành động | Quyền gợi ý |
| --- | --- |
| Xem service-level health summary | Service/environment visibility |
| Xem native CI run/logs | Repository/build scope và log redaction |
| Xem GitOps sync/diff | Repo/environment permission |
| Xem runtime events | Cluster/namespace scoped read |
| Xem SLO/business metrics | Service data access/privacy policy |
| Xem secret reference metadata | Sensitivity-specific permission |
| Request deploy/retry/cancel | Action entitlement |
| Approve production | Release authority |
| Sửa status projection | Không cho client; chỉ trusted adapters/controllers |

### 21.1. Không gửi plaintext secret vào diagnostics

Khi config reference bị thiếu, message có thể nói secret ref không resolve được và chỉ ra owner/secret manager link theo quyền; không in giá trị secret hoặc token vào event.

### 21.2. Logs cần redaction

Native CI logs có thể chứa environment variables, command output hoặc test fixtures. Portal nên link tới hệ thống gốc với quyền tương ứng hoặc dùng sanitized diagnostics. Không copy toàn bộ log vào catalog để “tiện tìm kiếm”.

### 21.3. Status ingestion là privileged write

Chỉ adapter/service identity đã xác thực được phép ghi pipeline/sync/health conditions. Webhook không đáng tin hoặc user input không được cập nhật <code>ApplicationHealthy=True</code>.

## 22. Vận hành adapter: status mapping và capability

Một adapter kết nối provider với contract IDP. Nó cần khai báo:

- Provider/backend identity và version.
- Mapping native phase → IDP phase/condition.
- Native revision/generation/sequence nếu có.
- Event types và cách xác thực.
- Poll/query endpoints và rate limits.
- Freshness/timeout semantics.
- Unsupported capabilities.
- Native links và support owner.
- Retry/idempotency constraints.
- Version của adapter/schema.

### 22.1. Ví dụ mapping

| Native source | Native status | IDP condition/phase |
| --- | --- | --- |
| CI engine | queued | Pipeline=Queued |
| CI engine | running | Pipeline=Running |
| CI engine | success | PipelineSucceeded=True |
| GitOps | synced | Synced=True |
| GitOps | out-of-sync | Synced=False / DriftDetected |
| CD rollout | progressing | RolloutComplete=False |
| CD rollout | healthy/complete | RolloutComplete=True (nếu revision khớp) |
| Runtime probe | readiness failed | InstanceReady=False |
| Monitoring | SLO burn | ApplicationHealthy=Degraded theo policy |
| Monitoring API timeout | no current data | ApplicationHealthy=Unknown/Stale |

Native <code>Healthy</code> của GitOps controller có thể chỉ đánh giá resource health theo controller rules, không nhất thiết là application SLO. Adapter phải giữ native meaning và không nâng cấp kết luận quá mức.

### 22.2. Không map unknown thành success

Nếu backend có status mới mà adapter chưa biết, ghi <code>Unknown/UnmappedNativeState</code>, giữ raw native status trong diagnostic có quyền và báo adapter owner. Không fallback về Success để tránh lỗi UI.

### 22.3. Adapter versioning

Khi nâng cấp provider API, kiểm tra state mapping không đổi ngoài ý muốn. Contract tests cần dùng fixtures của native status versions được hỗ trợ, cùng test event duplicate/out-of-order.

## 23. Reliability: event, polling, cache và reconciliation

### 23.1. Caching

Có thể cache status để portal phản hồi nhanh, nhưng response cần ghi timestamp/freshness. Với hành động nhạy cảm như promotion/rollback, nên query authoritative source nếu dữ liệu cache quá cũ hoặc contract yêu cầu.

### 23.2. Polling có backoff

Khi rollout chạy, polling dày có thể gây tải lớn lên CD API. Dùng adaptive interval/backoff, ưu tiên event và query sâu hơn khi có trạng thái cần xử lý. Khi terminal, lưu lịch sử và giảm poll; nhưng application health current vẫn cần telemetry riêng.

### 23.3. Eventual consistency

Pipeline completed, registry verified và catalog artifact record có thể đến khác thời điểm. Tạm thời hiển thị <code>AwaitingArtifactEvidence</code> hoặc <code>SyncPending</code>, thay vì coi dữ liệu thiếu là artifact bị xóa. Sau timeout policy, phân loại thành failure/unknown và đưa ra next action.

### 23.4. Projection repair

Có thể rebuild projection từ native source nếu event store hỏng, nhưng cần idempotency và preserve audit. Không sửa tay database status thành green mà không đối chiếu source.

## 24. Incident runbooks: đọc đúng ba miền

### 24.1. Pipeline Failed, service vẫn Healthy

1. Xác định commit/run mới thất bại và stage/job cụ thể.
2. Kiểm tra test/build log và owner.
3. Xác nhận deployment đang phục vụ vẫn dùng digest/revision cũ.
4. Không khởi động rollback chỉ vì candidate pipeline thất bại nếu runtime hiện tại khỏe.
5. Sửa source/workflow, chạy lại theo idempotency policy.

### 24.2. Pipeline Succeeded, sync OutOfSync

1. Xác nhận artifact digest đã publish và release eligible.
2. Đọc desired Git revision và controller observed revision.
3. Kiểm tra PR/merge, repo path/branch, controller scope và permissions.
4. Xem diff/reconciliation errors.
5. Giao việc cho GitOps/CD owner nếu controller không đọc/apply desired.
6. Không patch runtime trực tiếp để “làm cho giống” khi GitOps còn quản lý.

### 24.3. Sync Synced, rollout Failed

1. Xác định resource đã apply revision nào.
2. Kiểm tra pod events, image pull, startup/readiness, config/secret binding.
3. Đối chiếu observed digest với desired digest.
4. Kiểm tra replicas, scheduling, quota và admission.
5. Xác định owner của config/runtime issue.
6. Pause/rollback nếu impact yêu cầu, theo known-good revision.

### 24.4. Rollout Complete, application SLO Degraded

1. Xác định traffic và revision đang được quan sát.
2. So sánh error/latency/throughput với baseline và window.
3. Kiểm tra dependencies, DB/queue/external API và feature flags.
4. Xác định liệu lỗi bắt đầu sau revision mới hay có từ trước.
5. Pause progressive rollout hoặc rollback/forward-fix theo policy.
6. Không đổi pipeline status; nó phản ánh build execution đã hoàn tất.

### 24.5. Health Unknown do monitoring outage

1. Xác định nguồn telemetry và thời điểm cuối.
2. Kiểm tra alternate signals/health endpoints nếu runbook cho phép.
3. Giữ status Unknown/Stale; không báo Healthy chỉ vì không có alert.
4. Gọi đúng observability owner nếu ingestion/dashboard lỗi.
5. Sau khôi phục, reconcile time window và ghi gap dữ liệu.

### 24.6. Portal và native status không khớp

1. Ghi request/operation ID, native IDs, revision và timestamp.
2. Query source of truth trực tiếp.
3. Kiểm tra webhook signature, event ordering, adapter mapping và cache.
4. Sửa projection qua reconciliation, không sửa source native để phù hợp portal.
5. Ghi incident và thêm contract fixture cho trường hợp.

## 25. Service catalog và template phải khai báo health contract

Một service catalog entry nên có:

~~~yaml
apiVersion: idp.example/v1
kind: ComponentDeliveryProfile
metadata:
  id: booking-api-delivery-profile
spec:
  componentRef: component:org-rental/booking-api
  pipelineBindingRef: pipeline-binding:org-rental/booking-api
  deploymentBindingRef: deployment-binding:org-rental/booking-staging
  healthProfileRef: health-profile:http-api-standard
  requiredConditions:
    - PipelineSucceeded
    - ArtifactVerified
    - Synced
    - RolloutComplete
    - ApplicationHealthy
  owners:
    serviceTeamRef: team:org-rental/team-rentals
    platformTeamRef: team:org-rental/team-platform-delivery
    onCallRef: support:org-rental/booking-oncall
~~~

Đây là contract minh họa; một số workload có health conditions khác nhau.

### 25.1. Template tạo observability từ đầu

Khi tạo service, template có thể cung cấp:

- Readiness/liveness/startup probe conventions.
- Structured logs với correlation IDs.
- Metrics endpoint và standard labels.
- Trace context propagation.
- Dashboard và alert defaults.
- Dependency declarations.
- SLO/SLI starter definitions.
- Runbook/support ownership metadata.
- Delivery status links trong catalog.

Không nên đợi service production mới hỏi “ai là owner?” hoặc “health được đo ở đâu?”.

### 25.2. Workload class quyết định condition

HTTP API, batch job, queue worker và stateful service cần profile riêng. Một batch job có thể healthy khi last scheduled run thành công và output hợp lệ, dù không có pod Ready lâu dài.

### 25.3. Thiếu health profile là một trạng thái

Nếu component chưa khai báo health contract, portal nên nói <code>HealthNotConfigured</code> hoặc <code>Unknown</code>, kèm đường onboarding. Không giả Healthy vì chưa có alert.

## 26. Kiểm thử: chứng minh mapping và aggregation đúng

| Test case | Kỳ vọng |
| --- | --- |
| CI run Running, app cũ Healthy | Pipeline Running, service view Healthy current revision |
| CI Succeeded, registry chưa có digest | ArtifactPublished/Verified chưa True |
| GitOps Synced, rollout replicas 0/3 | Sync=True, RolloutComplete=False |
| GitOps OutOfSync, app cũ vẫn phục vụ | Sync=False, health có thể Healthy |
| Rollout Complete, SLO error rate breach | Rollout=True, ApplicationHealthy=Degraded |
| Pod Running nhưng readiness fail | InstanceReady=False |
| Liveness fail, container restart | RestartLoop/Unhealthy theo policy |
| Optional dependency unavailable | Degraded feature hoặc warning theo health profile |
| Critical DB dependency unavailable | Service health degraded/unhealthy theo contract |
| Monitoring API timeout | Health Unknown/Stale, không Healthy giả |
| CI terminal result cũ | Pipeline history vẫn Succeeded; không dùng làm current health |
| Event duplicate | Không tạo duplicate condition transition |
| Event generation cũ đến trễ | Không downgrade current generation |
| Native status mới chưa map | Unknown/UnmappedNativeState |
| Portal cache cũ | Freshness cảnh báo; query source khi cần |
| 2/3 replicas updated, 1 old replica serving | Rollout Progressing, service có thể Healthy |
| Canary 10% traffic degraded | Canary degraded; không kết luận toàn service nếu scope khác |
| Service chưa khai health profile | HealthNotConfigured/Unknown |
| GitOps sync API unavailable, monitoring healthy | Sync Unknown, health vẫn theo monitoring |
| CI pipeline fail, deployment old revision healthy | Candidate failed; current service remains Healthy |
| User gửi ApplicationHealthy=True | API không nhận status từ client |
| Webhook giả mạo | Reject và audit |
| Dependency outage làm nhiều service degraded | Correlate alert theo dependency, giữ impact per service |
| Runtime digest khác desired digest | Observed revision mismatch; không Ready |
| SLO window thiếu traffic | Inconclusive/insufficient sample, không pass giả |

### 26.1. Property cần bảo toàn

- **Status separation:** không suy pipeline, sync và health từ nhau.
- **Source authority:** từng condition được cập nhật từ backend được chỉ định.
- **Revision binding:** status gắn đúng component/environment/generation/digest.
- **Freshness:** current state có source/time và stale semantics.
- **Unknown safety:** thiếu dữ liệu không biến thành success.
- **Scope correctness:** pod/rollout/service/region/business health không bị trộn.
- **No false Ready:** Ready yêu cầu observed target revision và conditions phù hợp.
- **Ownership:** reason code có owner/support route.
- **Event idempotency:** duplicate/out-of-order không làm hỏng trạng thái.
- **Authorization:** status/log/metrics chỉ hiển thị cho người có quyền.

### 26.2. End-to-end status test

Tạo component từ template, build/publish artifact, cập nhật GitOps/API desired revision, làm cho sync thành công nhưng readiness fail; xác nhận portal hiển thị pipeline xanh, sync xanh, rollout/health đỏ hoặc degraded đúng scope. Sau khi sửa config và rollout, kiểm tra status chuyển theo observed generation mới, không chỉ theo request.

## 27. Metrics: đo chất lượng feedback và vận hành

| Chỉ số | Định nghĩa tham khảo | Cải thiện điều gì |
| --- | --- | --- |
| **Time to first pipeline feedback** | Commit/PR đến lỗi/test đầu tiên có ích | Tốc độ feedback developer |
| **Pipeline duration/queue wait** | Thời gian job chờ và thực thi | CI capacity/toolchain |
| **Time from pipeline success to sync** | CI/artifact ready tới controller observed desired | Integration/registry/CD |
| **Sync convergence time** | Desired revision tới synced/observed | GitOps/controller performance |
| **Rollout completion time** | Start apply tới rollout contract complete | Deployment reliability |
| **Time to application healthy** | Deployment tới health/SLO đạt | Release quality |
| **Stale status rate** | % conditions quá freshness target | Adapter/observability |
| **Status mismatch rate** | Projection khác native source | Data mapping quality |
| **False green incidents** | Portal báo đạt nhưng target revision/health không đạt | Contract correctness |
| **Health profile coverage** | % services có probes/SLIs/owners | Observability adoption |
| **Actionable failure rate** | % failure có reason/owner/next action | Developer self-service |
| **MTTD/MTTR by failure domain** | Thời gian phát hiện/phục hồi theo CI/sync/app | Incident response |
| **Dependency-caused incident count** | Sự cố health gắn dependency | Resilience/coordination |
| **Support tickets per 100 deployments** | Escalation thủ công | Product friction |
| **Developer satisfaction** | Feedback sau build/deploy/diagnosis | DX |

### 27.1. Phân loại theo failure domain

Báo cáo riêng CI failure, artifact/registry, sync/reconcile, rollout, application health và telemetry. Nếu chỉ có một “deployment failure rate”, không biết cần đầu tư runner, GitOps, runtime hay observability.

### 27.2. Đo cả độ mới và độ đúng

Một status rất mới nhưng map sai native state vẫn không hữu ích. Một terminal pipeline result cũ nhưng chính xác vẫn có giá trị lịch sử. Metric freshness phải áp dụng theo **loại dữ liệu**, không dùng một TTL cho tất cả.

### 27.3. Không tối ưu bằng cách hạ tiêu chuẩn health

Giảm số lần báo degraded bằng cách nới readiness hoặc ngừng thu thập metrics không cải thiện reliability. Theo dõi false green, SLO breach và incident impact cùng các chỉ số thời gian.

## 28. Anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Một badge “Deployment Success” cho tất cả | Che stage thất bại | Tách pipeline/sync/rollout/health |
| CI xanh = app healthy | False green | Health từ runtime/telemetry |
| GitOps Synced = Ready | Pod có thể chưa chạy | Tách rollout/app health |
| Pod Running = service available | Readiness/traffic/dependency có thể fail | Probe + service SLI |
| Không ghi revision/digest trong health | Healthy có thể thuộc bản cũ | Bind status tới observed revision |
| Monitoring không có data = Healthy | Mất visibility khi outage | Unknown/Stale |
| Một TTL cho tất cả status | Terminal history bị stale vô nghĩa hoặc health quá cũ vẫn xanh | Freshness per source |
| Event đến trễ ghi đè state mới | Dashboard lùi generation | Revision guards |
| Adapter map status lạ thành Success | Sai trạng thái | Unknown/unmapped + alert |
| Health check gọi mọi dependency nặng | Cascade load/failure | Probe scope và dependency policy |
| Mọi dependency lỗi làm service Down | False red | Criticality/fallback model |
| Không có owner trong reason code | Developer hỏi sai đội | Catalog ownership/support route |
| Mọi lỗi đều route platform on-call | Alert fatigue | Failure-domain ownership |
| SLO chỉ dựa readiness probe | Không phản ánh user experience | SLI/SLO telemetry |
| Canary healthy = full rollout complete | Traffic/revision scope bị nhầm | Canary/full rollout states riêng |
| Pipeline status được sửa bằng tay trong portal | Mất source authority | Trusted adapter ingestion |
| Copy logs/secrets vào catalog | Rò rỉ | Deep link + redaction |
| Không có health profile trong template | Service mới thiếu observability | Golden-path defaults |
| HPA drift bị xem là lỗi GitOps | Reconcile tug-of-war | Field ownership |
| Dashboard chỉ hiển thị latest release | Không biết service hiện chạy revision nào | Service view + release view |
| Alert mỗi service cho cùng dependency outage | Alert storm | Correlation/grouping |
| Không test Unknown/stale | Green vô hạn khi backend chết | Freshness contract tests |

## 29. Bài thực hành: thiết kế Delivery Status cho booking-api

**Bối cảnh:** <code>booking-api</code> chạy staging trên Kubernetes. CI build từ commit C thành digest D, unit/contract tests pass. GitOps controller đã đọc desired commit G và đánh dấu Synced. Deployment có 3 replicas; 2 replicas mới Ready, 1 replica cũ còn phục vụ. Monitoring ghi nhận error rate tăng do database connection failures. Portal hiện tại chỉ hiển thị “Deployment succeeded”.

### 29.1. Nhiệm vụ A — Tách trạng thái

1. Xác định source of truth của pipeline, sync, rollout và application health.
2. Viết status projection có bốn miền và source/observedAt riêng.
3. Nêu pipeline status và test subject của report.
4. Phân biệt desired digest D với observed digest của từng revision/replica.
5. Viết thông điệp tổng quan cho developer không dùng một chữ “Failed” mơ hồ.
6. Giải thích tại sao service có thể đang phục vụ nhưng rollout chưa complete.

### 29.2. Nhiệm vụ B — Health contract

1. Định nghĩa startup/readiness/liveness cho API.
2. Xác định database là critical hay optional dependency và lý do.
3. Chọn SLI cho booking success, error rate và latency.
4. Nêu cách phân biệt pod readiness với business SLO.
5. Xác định health scope của canary/new revision và service-wide traffic.
6. Thiết kế trạng thái khi monitoring API unavailable.

### 29.3. Nhiệm vụ C — API và sự kiện

1. Viết response DeliveryStatus gồm pipeline/sync/rollout/health.
2. Thiết kế event handling khi generation cũ đến sau generation mới.
3. Định nghĩa freshness cho running pipeline, terminal pipeline, sync, rollout và health.
4. Nêu cách polling/reconciliation sửa projection bị mất webhook.
5. Viết reason code, owner và next action cho database connection failure.
6. Thiết kế RBAC cho xem CI logs, GitOps diff, runtime events và business metrics.

### 29.4. Nhiệm vụ D — Vận hành và kiểm thử

1. Viết runbook khi CI Failed nhưng app cũ Healthy.
2. Viết runbook khi sync Synced nhưng pod không Ready.
3. Viết runbook khi rollout Complete nhưng SLO Degraded.
4. Chọn 10 contract tests, bao gồm Unknown/stale, duplicate event và false Ready.
5. Chọn 5 metric đo feedback và diagnosis.
6. Đề xuất nội dung dashboard giúp developer tự tìm đúng owner.

### 29.5. Đáp án định hướng

**Trạng thái:** Pipeline Succeeded; GitOps Synced; rollout Progressing (2/3 replicas mới); application Degraded vì database errors. Summary là **Attention required**, ghi rõ service vẫn có revision cũ phục vụ nếu điều đó được quan sát.

**Health:** Readiness xác nhận instance có thể nhận traffic theo contract; liveness xác định process cần restart; business SLO đo booking success/error/latency theo traffic. Database là critical nếu không thể hoàn tất core booking mà không có nó; nếu có fallback, mô tả degraded mode.

**Freshness:** Mỗi miền có source và timestamp riêng. Terminal CI result giữ nguyên lịch sử; health hiện tại cần freshness phù hợp với scrape/alert window. Monitoring outage dẫn tới Unknown/Stale.

**Ownership:** CI test fail thuộc service/CI job owner; GitOps sync lỗi thuộc CD owner; DB outage phối hợp service on-call và database owner; status mapping stale thuộc integration/observability owner.

**Metrics:** time-to-first-feedback, sync convergence time, time-to-application-healthy, status mismatch/stale rate và support tickets per 100 deployments.

## 30. Câu hỏi tự kiểm tra

**Câu 1.** CI pipeline Succeeded có nghĩa application Healthy?  
**Đáp án:** Không. CI phản ánh execution/test/build; health cần runtime và telemetry.

**Câu 2.** GitOps Synced có nghĩa tất cả replicas đã Ready?  
**Đáp án:** Không. Sync và rollout là các điều kiện riêng.

**Câu 3.** Pod Running có nghĩa service nhận được traffic?  
**Đáp án:** Không. Readiness, routing và dependency có thể chưa đạt.

**Câu 4.** Application Healthy có chứng minh candidate pipeline mới đã triển khai?  
**Đáp án:** Không. Có thể đó là revision cũ đang phục vụ.

**Câu 5.** Monitoring API timeout có thể map thành Healthy vì không thấy alert?  
**Đáp án:** Không. Trả Unknown/Stale khi không có bằng chứng hiện tại.

**Câu 6.** Một terminal CI result cũ có cần trở thành Stale?  
**Đáp án:** Không nhất thiết. Lịch sử terminal vẫn đúng; freshness khác với trạng thái hiện tại của service.

**Câu 7.** Một service có thể Synced=True nhưng ApplicationHealthy=False?  
**Đáp án:** Có. Desired resource đã apply nhưng app có thể lỗi runtime/dependency.

**Câu 8.** Rollout Progressing có thể đi cùng service Healthy?  
**Đáp án:** Có. Revision cũ có thể vẫn phục vụ trong lúc revision mới rollout.

**Câu 9.** Readiness probe và SLO có thể thay thế nhau?  
**Đáp án:** Không. Probe thường là instance-level gate; SLO đo user/service outcomes theo window.

**Câu 10.** Optional dependency lỗi luôn khiến service Unhealthy?  
**Đáp án:** Không. Cần criticality/fallback và service contract.

**Câu 11.** Có nên cho user gửi <code>ApplicationHealthy=True</code> qua self-service API?  
**Đáp án:** Không. Đây là condition do trusted monitoring/runtime source cập nhật.

**Câu 12.** Event generation 10 Ready đến sau generation 11 Progressing có thể set current Ready?  
**Đáp án:** Không. Revision/generation guard phải giữ trạng thái mới.

**Câu 13.** Nếu adapter chưa hiểu native state mới, nên fallback thành Success?  
**Đáp án:** Không. Dùng Unknown/Unmapped và điều tra mapping.

**Câu 14.** Tại sao cần cả <code>sourceUpdatedAt</code> và <code>ingestedAt</code>?  
**Đáp án:** Để phân biệt lúc event xảy ra và lúc IDP nhận, phát hiện delay/reordering.

**Câu 15.** Nếu 2/3 replicas mới Ready và replica cũ còn phục vụ, service có thể Healthy không?  
**Đáp án:** Có thể, nhưng rollout chưa complete; phải hiển thị cả hai.

**Câu 16.** Một health check gọi database, queue, payment và mọi external API mỗi giây có luôn tốt?  
**Đáp án:** Không. Có thể tạo tải/cascade; cần scope và tần suất hợp lý.

**Câu 17.** Alert firing có luôn đồng nghĩa health state Unhealthy?  
**Đáp án:** Không. Alert severity/threshold và health contract có quan hệ nhưng không đồng nhất.

**Câu 18.** Ai chịu trách nhiệm khi runner unavailable?  
**Đáp án:** CI operator; service owner cần được thông báo nếu release bị ảnh hưởng.

**Câu 19.** Tại sao status tổng hợp cần native links?  
**Đáp án:** Để developer điều tra nguồn gốc và chi tiết mà không mất source authority.

**Câu 20.** Có thể dùng một badge “Healthy” cho service và release candidate không?  
**Đáp án:** Không nên. Service health và release readiness trả lời hai câu hỏi khác nhau.

## 31. Checklist triển khai status pipeline, sync và application health

- [ ] Pipeline, sync, rollout, application health và release eligibility được mô hình hóa riêng.
- [ ] Mỗi condition có source of truth, owner, revision và timestamp.
- [ ] Native provider status được map theo contract, giữ native refs.
- [ ] Pipeline status có job/stage-level detail và test subject.
- [ ] Artifact publish/verify tách khỏi build success.
- [ ] GitOps desired revision, controller-observed revision và last-applied được phân biệt.
- [ ] Sync không bị hiểu nhầm là rollout complete.
- [ ] Runtime health phân biệt instance, workload, service, region và business capability.
- [ ] Startup/readiness/liveness có mục đích và dependency scope phù hợp.
- [ ] SLI/SLO có window, denominator, owner và service class.
- [ ] Optional/critical dependencies có semantics rõ.
- [ ] Rollout hiển thị desired/updated/ready replicas và traffic scope.
- [ ] Unknown/Stale được xử lý an toàn; không false green.
- [ ] Freshness được định nghĩa riêng cho từng nguồn/loại dữ liệu.
- [ ] Events xác thực, dedupe, chống out-of-order và có reconciliation.
- [ ] API response tách miền trạng thái, source, observedAt và reason.
- [ ] Status ingestion chỉ cho trusted adapters/controllers.
- [ ] Error code có owner/support route và next action.
- [ ] Dashboard tách service view, release view và pipeline view.
- [ ] Native logs/diff/events/metrics có deep links và RBAC.
- [ ] Template tạo probes, telemetry, health profile và ownership.
- [ ] Alert routing theo failure domain, tránh spam dependency outage.
- [ ] Contract/E2E tests bao gồm false green, stale, partial rollout và backend outage.
- [ ] Metrics đo time-to-feedback, sync, health, mismatch, diagnosis và DX.
- [ ] Content STEP 4/readback không được xem là bằng chứng production health controls đã triển khai.

## 32. Tổng kết

**Hiển thị riêng trạng thái pipeline, đồng bộ và sức khỏe ứng dụng** là thiết kế một **hợp đồng quan sát delivery có thể giải thích được**. Pipeline trả lời CI đã build/test/publish ra sao; sync trả lời desired revision đã được controller đọc và áp dụng tới đâu; rollout cho biết bao nhiêu phần của revision mới đang hoạt động; application health trả lời service thực tế có phục vụ người dùng và đáp ứng SLI/SLO hay không.

Một IDP tốt không cố nén tất cả thành một nhãn xanh/đỏ. Nó giữ **nguồn có thẩm quyền, owner, revision, condition, timestamp và freshness** cho từng miền; tổng hợp thành lời giải thích cùng next action. Vì vậy pipeline có thể Succeeded trong khi application Degraded; GitOps có thể Synced khi pods chưa Ready; service có thể Healthy nhờ revision cũ trong khi release mới vẫn Progressing. Những tổ hợp này đều có ý nghĩa và cần được thể hiện chính xác.

Khi service catalog/template tạo sẵn health contract và ownership, adapter giữ nguyên native status, event/polling reconciliation sửa projection stale, dashboard phân biệt service với release, và platform đo được thời gian feedback cũng như thời gian đưa ứng dụng về trạng thái khỏe, **Internal Developer Platform trở thành sản phẩm nội bộ giúp developer tự phục vụ và tự chẩn đoán tốt hơn**. Tốc độ phân phối phần mềm khi đó đi cùng độ tin cậy của trạng thái và khả năng vận hành thực tế.
