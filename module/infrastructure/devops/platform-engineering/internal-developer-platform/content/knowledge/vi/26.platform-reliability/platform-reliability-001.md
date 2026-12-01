# Xác định các hành trình quan trọng cần đo độ sẵn sàng và thời gian đáp ứng

Một developer cần tạo dịch vụ mới trước buổi review. Họ mở Internal Developer Platform (IDP), tìm một template phù hợp, đăng ký service trong catalog, tạo repository, cấp database, triển khai lên staging rồi kiểm tra dashboard. Trang chủ vẫn mở nhanh, các pod của control plane đều Ready, nhưng thao tác tạo database cứ quay mãi ở trạng thái Pending. Một ngày khác, developer tạo được service nhưng không thể lấy credentials hoặc deploy vì policy engine phản hồi chậm. Các thành phần riêng lẻ có thể báo healthy trong khi **hành trình mà người dùng cần hoàn thành đang thất bại**.

Đo uptime của portal hay CPU của control plane không trả lời được câu hỏi quan trọng: developer có thể hoàn thành công việc của mình trong thời gian hợp lý hay không? IDP là một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Vì vậy, độ tin cậy của nền tảng phải được nhìn qua các hành trình thực tế: khám phá capability, tạo service, cấp tài nguyên, triển khai, truy cập secrets, quan sát, khắc phục và thu hồi tài nguyên.

Trong chương **Độ tin cậy nền tảng**, bài học này xác định các hành trình quan trọng cần đo, phân rã chúng thành bước và dependency, xây dựng SLI về availability và response time, lựa chọn percentile, định nghĩa SLO/error budget, thiết kế synthetic checks, dashboard, alert và kiểm thử end-to-end. Các ví dụ metric, ngưỡng, API và cấu hình là mô hình học tập; cần hiệu chỉnh theo service catalog, kiến trúc, user population và mức độ criticality của IDP thực tế.

## 1. Đo hành trình người dùng thay vì chỉ đo trạng thái thành phần

IDP thường có nhiều thành phần: portal, API gateway, identity provider, service catalog, template renderer, Git provider, policy engine, workflow orchestrator, secret manager, cloud/Kubernetes provider, deployment controller và observability backend. Mỗi thành phần có thể có dashboard riêng, nhưng developer không mua hoặc sử dụng từng thành phần độc lập. Họ muốn **hoàn thành một công việc có kết quả rõ ràng**.

| Góc nhìn đo lường | Ví dụ | Trả lời câu hỏi |
|---|---|---|
| **Component health** | API pod Ready, database CPU, queue depth | Một thành phần có dấu hiệu vận hành bất thường? |
| **API availability** | Tỷ lệ request endpoint trả response hợp lệ | API có nhận và xử lý request? |
| **Workflow availability** | Tỷ lệ request tạo database đi tới terminal success trong deadline | Developer có hoàn thành được công việc? |
| **Journey availability** | Tỷ lệ hành trình từ lúc bắt đầu đến kết quả mong đợi | Người dùng có đạt outcome đầu-cuối? |
| **Journey latency** | Thời gian từ hành động bắt đầu tới outcome có thể sử dụng | Người dùng phải chờ bao lâu? |
| **Business/product outcome** | Thời gian từ ý tưởng tới service đầu tiên chạy được | IDP có giúp developer làm việc nhanh hơn? |

Một API trả HTTP 202 Accepted có thể đã nhận yêu cầu nhưng resource vẫn chưa được cấp. Một trang portal trả HTTP 200 có thể chỉ tải được shell, trong khi dữ liệu service catalog lỗi. Một deployment controller có thể hoạt động bình thường nhưng pipeline không thể lấy artifact. Do đó, **component availability là bằng chứng cần thiết, nhưng không thay thế journey outcome**.

### 1.1. Bắt đầu từ công việc mà developer muốn hoàn thành

Hãy mô tả mỗi hành trình bằng động từ và kết quả quan sát được:

- Tìm một service hoặc template phù hợp và hiểu ai sở hữu nó.
- Tạo service mới với repository, metadata và quyền truy cập đúng.
- Cấp database, queue, bucket hoặc namespace theo policy.
- Deploy phiên bản mới lên môi trường được chọn.
- Xem trạng thái rollout và xác minh phiên bản đang phục vụ.
- Tìm logs, metrics, traces và runbook của service.
- Thực hiện rollback hoặc remediation được ủy quyền.
- Thu hồi preview environment và tài nguyên tạm khi hết vòng đời.

Một hành trình cần có **điểm bắt đầu, điều kiện đủ, outcome cuối, deadline, phạm vi lỗi và actor**. Nếu không xác định được outcome, không thể tính SLI có ý nghĩa.

### 1.2. Ba loại health không được trộn

1. **Platform health:** IDP và các dependency dùng chung có hoạt động không?
2. **Journey health:** actor có hoàn thành tác vụ trong phạm vi/thời gian đã cam kết không?
3. **Workload health:** service do developer tạo ra có hoạt động tốt với người dùng cuối không?

IDP có thể healthy nhưng workload vừa deploy bị lỗi; workload có thể healthy nhưng portal IDP đang outage. Dashboard cần giữ ba góc nhìn tách biệt và liên kết bằng service identity, deployment ID, workflow ID và thời gian.

## 2. Lập danh mục hành trình quan trọng

Không phải mọi thao tác có cùng mức độ quan trọng. Một request xem danh sách template không có tác động giống việc cấp production database hoặc deploy một bản sửa lỗi khẩn cấp.

### 2.1. Hành trình phổ biến của IDP

| Journey | Người dùng muốn đạt được | Outcome cuối có thể đo |
|---|---|---|
| **Discover service/template** | Tìm capability, owner và hướng dẫn | Kết quả phù hợp được tải và mở được |
| **Create service** | Khởi tạo service mới | Catalog record và repository được tạo, quyền/owner hợp lệ |
| **Provision resource** | Cấp database, queue, storage, namespace | Resource Ready, catalog đồng bộ, credentials an toàn được cấp |
| **Configure service** | Thiết lập policy, secrets, environment và dependencies | Configuration được validate và có hiệu lực |
| **Build and deploy** | Đưa artifact lên môi trường | Rollout thành công, desired version được xác minh |
| **Promote release** | Đưa phiên bản qua môi trường/approval | Promotion được chấp thuận và workload phục vụ đúng version |
| **Observe service** | Mở dashboard/logs/traces | Dữ liệu đúng scope, mới và có thể truy cập |
| **Recover service** | Rollback hoặc chạy action được phép | Workload phục hồi và SLI được xác minh |
| **Retire service** | Xóa hoặc archive service/tài nguyên | Cleanup hoàn tất, không còn resource mồ côi |
| **Create preview** | Có môi trường tạm cho pull request | Preview sẵn sàng trước deadline và được cleanup đúng TTL |

### 2.2. Chọn hành trình critical bằng tiêu chí

Đánh giá mỗi journey theo:

- **Tần suất:** có bao nhiêu developer/team sử dụng?
- **Tác động:** nếu thất bại, bao nhiêu người bị chặn và công việc nào dừng?
- **Urgency:** có liên quan incident, release hoặc deadline nghiệp vụ không?
- **Khả năng thay thế:** có đường đi khác an toàn và được hỗ trợ không?
- **Blast radius:** lỗi ở đây ảnh hưởng một service hay toàn bộ tenant/organization?
- **Thời gian chịu đựng:** người dùng có thể chờ bao lâu trước khi công việc bị gián đoạn đáng kể?
- **Khả năng phục hồi:** retry có an toàn, hay có nguy cơ tạo tài nguyên trùng/chi phí?

Một ma trận ưu tiên khởi đầu:

| Journey | Tần suất | Tác động khi hỏng | Mức criticality gợi ý |
|---|---|---|---|
| Login/identity | Rất cao | Chặn hầu hết thao tác | Tier 0 |
| Service catalog read | Cao | Cản onboarding và discovery | Tier 1 |
| Create service | Cao | Chặn khởi tạo công việc | Tier 1 |
| Provision resource | Cao | Chặn service readiness | Tier 1 |
| Deploy/rollback | Rất cao khi release/incident | Chặn thay đổi hoặc recovery | Tier 0/1 |
| Observe service | Cao, đặc biệt trong incident | Mất khả năng chẩn đoán | Tier 1 |
| Preview environment | Trung bình/cao | Ảnh hưởng developer workflow | Tier 2 |
| Retire service | Thấp hơn nhưng có rủi ro | Resource leak hoặc mất dữ liệu | Tier 1/2 |
| Read documentation | Cao | Có thể có workaround | Tier 2 |

Tier chỉ là cách phân loại nội bộ. Cần định nghĩa tiêu chí và giờ hỗ trợ cho từng tier, không suy ra SLO chỉ từ tên tier.

## 3. Xác định persona, điểm bắt đầu và kết quả cuối

Một journey có thể được sử dụng bởi nhiều persona với quyền và kỳ vọng khác nhau.

| Persona | Mục tiêu | Hành trình thường gặp |
|---|---|---|
| **Application developer** | Tạo service và deploy nhanh | Discover → Create → Provision → Deploy |
| **Service owner** | Quản lý metadata, policy và readiness | Catalog → Configure → Observe → Retire |
| **On-call engineer** | Khôi phục dịch vụ | Login → Find service → Diagnose → Rollback |
| **Platform operator** | Vận hành control plane và provider integrations | Platform dashboard → Triage → Mitigate |
| **Security approver** | Review quyền/approval nhạy cảm | Review request → Approve/deny → Audit |
| **Engineering manager** | Theo dõi onboarding, reliability và adoption | Catalog reports → Journey metrics → SLO review |

Cùng một journey có thể có SLI khác nhau theo actor. Ví dụ, một developer được cấp quyền staging có thể tạo database tự động; production database cần approval. Nếu tính chung cả hai mà không phân nhóm, latency sẽ phản ánh cả thời gian chờ phê duyệt của con người và hiệu năng provisioning của platform.

### 3.1. Định nghĩa journey contract

Mỗi journey cần một contract tối thiểu:

~~~yaml
journey:
  id: provision-managed-database
  owner: developer-platform
  primaryActor: application-developer
  startEvent: resource.request.accepted
  successEvent: resource.ready-and-catalog-synced
  failureEvents:
    - resource.provision.failed
    - resource.provision.timed-out
    - resource.provision.cancelled
  expectedScope:
    environments: [development, staging, production]
    resourceTypes: [postgresql]
  deadlineSeconds:
    development: 300
    staging: 600
    production: 1800
  exclusions:
    - request-rejected-by-user-policy-before-acceptance
    - explicitly-cancelled-by-requester
  dimensions:
    - environment
    - resource_type
    - region
~~~

Đây là pseudo-schema. Nền tảng phải định nghĩa event semantics, version, timestamp authority, retry/dedup behavior và cách xử lý requests bị hủy hoặc cần approval.

### 3.2. Chọn điểm bắt đầu công bằng

Có thể đo từ:
- Thời điểm user click Submit.
- Thời điểm API xác thực và chấp nhận request.
- Thời điểm workflow được đưa vào queue.
- Thời điểm worker bắt đầu thực thi.

Không chọn start time chỉ vì nó làm latency đẹp hơn. Với trải nghiệm người dùng, thường cần đo từ **user action/accepted request**; với hiệu năng provisioning engine, có thể đo riêng queue wait và execution duration.

## 4. Phân rã journey thành bước và dependency

Một hành trình IDP là chuỗi các bước đồng bộ và bất đồng bộ. Sơ đồ giúp xác định điểm đo, nơi có thể timeout và dependency có thể làm tăng latency.

### 4.1. Ví dụ hành trình tạo service

~~~mermaid
flowchart LR
    A["Developer submits request"] --> B["Authenticate and authorize"]
    B --> C["Validate template and policy"]
    C --> D["Create catalog entity"]
    D --> E["Create repository"]
    E --> F["Configure CI and secrets"]
    F --> G["Generate initial deployment"]
    G --> H["Run smoke checks"]
    H --> I["Service ready and discoverable"]
~~~

Nếu mỗi bước có thời gian \(t_i\), tổng thời gian đầu-cuối là:

\[
T_{\text{journey}} = \sum_{i=1}^{n} t_i + \sum_{j=1}^{m} w_j
\]

Trong đó \(w_j\) là thời gian chờ queue, approval, provider hoặc retry. Không được bỏ queue wait/approval khỏi trải nghiệm tổng thể chỉ vì nó không tiêu thụ CPU.

### 4.2. Phân loại từng bước

| Step | Kiểu | Điểm đo | Owner/Dependency |
|---|---|---|---|
| Authenticate | Sync | Auth duration, failure rate | Identity provider |
| Validate policy | Sync | Decision latency, deny reason | Policy engine |
| Create catalog entity | Sync/async | API + persistence completion | Catalog |
| Create repository | Async | Queue wait, provider duration, outcome | Git provider |
| Provision resource | Async | Queue wait, provider operation, Ready time | Cloud/Kubernetes provider |
| Deploy | Async | Build, scheduling, rollout, health check | CI/CD + runtime |
| Verify outcome | Sync/async | Smoke check and catalog reconciliation | Service/platform |

Một bước có thể chạy song song; khi đó tổng latency không đơn giản là tổng mọi duration. Journey trace cần biểu diễn dependency graph và critical path để tìm đoạn quyết định thời gian hoàn tất.

### 4.3. Critical path và fan-out

Nếu tạo service đồng thời tạo repository, secret namespace và CI pipeline, hành trình có thể chờ tất cả nhánh. Thời gian hoàn tất bị chi phối bởi nhánh chậm nhất cộng các bước tuần tự. Cần đo:
- Tổng elapsed time.
- Thời gian từng step.
- Queue wait.
- Provider execution.
- Retry/backoff.
- Critical-path duration.
- Thời gian reconciliation sau khi provider báo thành công.

Điều này giúp tránh tối ưu một API 100 ms trong khi người dùng chờ provider 8 phút.

## 5. Định nghĩa availability của một journey

Availability cần trả lời một request hợp lệ có thể đạt outcome hay không trong một khoảng thời gian/deadline đã công bố.

Một định nghĩa đơn giản:

\[
\text{Journey availability} =
\frac{\text{Eligible journeys đạt outcome trong deadline}}
{\text{Tổng eligible journeys đã bắt đầu}}
\]

Mẫu số cần được định nghĩa cẩn thận. Không tính request bị từ chối đúng policy trước khi platform nhận trách nhiệm thực hiện như một platform failure; nhưng cũng không được loại các lỗi authorization do platform misconfiguration nếu người dùng đáng lẽ phải có quyền.

### 5.1. Good, bad và excluded outcomes

| Outcome | Cách tính gợi ý |
|---|---|
| Hoàn tất đúng outcome trong deadline | Good |
| Platform/internal error | Bad |
| Timeout do dependency do platform quản lý | Bad theo contract journey |
| Request hợp lệ nhưng queue không được xử lý | Bad |
| Provider báo success nhưng resource chưa dùng được | Bad |
| Policy từ chối đúng theo quyền của actor | Excluded hoặc policy outcome riêng |
| Policy engine outage khiến request hợp lệ bị block | Bad |
| Người dùng tự hủy trước khi platform thực thi | Excluded theo rule rõ |
| Request duplicate do retry cùng idempotency key | Một logical journey |
| Request bị người dùng bỏ quên nhưng workflow vẫn chạy | Theo contract; không tự exclude |

### 5.2. HTTP success không phải journey success

API có thể trả 202 Accepted. Đây chỉ là xác nhận request đã được tiếp nhận. Journey chỉ thành công khi outcome cuối được xác minh, ví dụ:
- Database tồn tại và Ready.
- Catalog chứa resource mapping chính xác.
- Credentials được tạo/ủy quyền an toàn.
- Developer có thể kết nối bằng smoke test.
- Workflow terminal state là SUCCEEDED.

Tương tự, deploy request trả 200 không có nghĩa rollout thành công. Cần kiểm tra desired version, available replicas, traffic readiness và smoke test.

### 5.3. Tách acceptance SLI và completion SLI

Có thể đo hai chỉ số riêng:

- **Request acceptance availability:** API có tiếp nhận request hợp lệ không?
- **Journey completion availability:** request đã được tiếp nhận có hoàn tất outcome trong deadline không?

Cả hai hữu ích. Acceptance đo control-plane responsiveness; completion đo giá trị mà developer nhận được. Không dùng một chỉ số để thay cả hai.

## 6. Định nghĩa response time cho thao tác đồng bộ và bất đồng bộ

“Response time” có nhiều nghĩa. Với API đồng bộ, đó thường là thời gian từ lúc request tới lúc server trả response. Với workflow bất đồng bộ, response đầu tiên có thể rất nhanh nhưng tác vụ thực tế mất nhiều phút.

| Metric | Start | End | Dùng để |
|---|---|---|---|
| **API latency** | Request accepted at gateway | Response sent | Đo phản hồi HTTP |
| **Queue wait** | Job enqueued | Worker claims job | Đo backlog/scheduling |
| **Execution time** | Worker starts | Provider operation completes | Đo xử lý |
| **Reconciliation time** | Provider reports success | Catalog/state verified | Đo consistency |
| **Time to ready** | User submits request | Resource usable | Đo outcome |
| **Time to first useful state** | User starts journey | Portal shows actionable progress | Đo feedback |
| **Time to recover** | Incident action begins | User-facing SLI recovers | Đo remediation outcome |

### 6.1. First response không phải thời gian hoàn thành

Ví dụ request provision database:
- POST trả 202 sau 180 ms.
- Queue wait 22 giây.
- Provider tạo database mất 4 phút.
- Secret binding mất 15 giây.
- Catalog reconciliation mất 8 giây.
- Connection smoke test mất 10 giây.

API latency 180 ms nhưng time-to-ready gần 5 phút. Nếu dashboard chỉ đo POST latency, platform có thể báo nhanh trong khi developer vẫn bị chặn.

### 6.2. Progress feedback cũng là một phần trải nghiệm

Một workflow lâu có thể chấp nhận được nếu user nhìn thấy trạng thái chính xác:
- Accepted.
- Queued.
- Waiting for approval.
- Provisioning.
- Configuring.
- Verifying.
- Ready hoặc Failed with next action.

Đo **time to first useful state** và độ mới của status update. Trạng thái “Loading…” trong 5 phút không tương đương tiến độ minh bạch, dù backend đang làm việc.

## 7. Percentiles và phân bố latency

Average latency có thể che trải nghiệm của nhóm người dùng bị chậm. Journey latency thường lệch phải vì provider, retries và queueing.

| Thống kê | Ý nghĩa | Sử dụng |
|---|---|---|
| **p50** | Một nửa journeys nhanh hơn giá trị này | Trải nghiệm điển hình |
| **p90** | 90% journeys hoàn tất nhanh hơn | Theo dõi phần chậm |
| **p95** | 95% journeys nhanh hơn | SLO phổ biến cho latency |
| **p99** | Đuôi rất chậm | Phát hiện tail latency/queue outliers |
| **Max** | Lần chậm nhất | Điều tra sự cố, không nên làm SLO duy nhất |
| **Mean** | Tổng duration chia số mẫu | Dùng bổ sung, dễ bị outlier ảnh hưởng |

Không tính percentile bằng cách lấy average của p95 theo pod/worker. Cần histogram buckets hoặc dữ liệu phân phối có thể tổng hợp đúng.

### 7.1. SLO latency theo deadline

Với journey có deadline, một SLI rõ ràng có thể là:

\[
\text{Latency SLI} =
\frac{\text{Eligible journeys hoàn tất trong } T_{\text{target}}}
{\text{Eligible journeys hoàn tất hoặc hết deadline}}
\]

Cần xác định cách xử lý journeys chưa hoàn tất:
- Nếu deadline đã qua, tính là bad.
- Nếu chưa hết deadline, chưa đưa vào mẫu số hoàn tất hoặc theo cohort đang mở.
- Nếu workflow bị hủy hợp lệ, áp dụng exclusion đã công bố.
- Nếu request còn Pending vô hạn, phải có timeout/terminal policy để không biến mất khỏi thống kê.

### 7.2. Phân nhóm latency

Phân tích theo environment, resource type, region, workload profile và operation class. Tránh labels có cardinality cao như user ID/request ID. Nếu một nhóm nhỏ có latency rất khác, có thể cần dashboard drill-down theo service/team với quyền phù hợp.

## 8. Chọn critical journeys theo tier và user impact

Một framework tiering giúp xác định mức đo và cách phản ứng.

| Tier | Ví dụ journey | Đo lường gợi ý |
|---|---|---|
| **Tier 0 — Recovery/access foundation** | Login, authorization, deploy rollback, platform status | Synthetic liên tục, availability/latency chặt, alert paging |
| **Tier 1 — Core developer flow** | Create service, provision production resource, deploy | E2E completion SLI, p95/p99, workflow age |
| **Tier 2 — Important productivity** | Discover template, preview environment, dashboard access | Journey completion, latency và business-hour expectations |
| **Tier 3 — Convenience** | Documentation search, recommendations, noncritical reports | Availability best effort, feedback/product analytics |

Tiering cần căn cứ:
- Số người dùng bị ảnh hưởng.
- Khả năng chặn phát triển hoặc khôi phục production.
- Có workaround được hỗ trợ không.
- Mức độ phụ thuộc chung.
- Thời gian chịu đựng khi bị gián đoạn.

Một endpoint admin có thể ít traffic nhưng critical nếu dùng để revoke compromised credential. Không xếp tier chỉ dựa vào request volume.

## 9. Xây dựng SLI/SLO cho một journey thực tế

Ví dụ: journey cấp managed database cho service mới.

**Start:** API tiếp nhận request hợp lệ và tạo request ID.

**Good outcome:** database ở trạng thái Ready, policy/network binding hợp lệ, catalog đã đồng bộ và connection smoke test thành công trước deadline.

**Eligible population:** requests staging/production hợp lệ đã được chấp nhận, không tính request bị người dùng hủy trước khi platform bắt đầu provisioning theo quy tắc công bố.

**Target minh họa:**
- 99,5% journeys staging hoàn tất trong 10 phút.
- 99,0% journeys production hoàn tất trong 20 phút, không tính khoảng chờ approval bên ngoài nếu hợp đồng tách rõ.
- 99,9% request acceptance API phản hồi hợp lệ trong 1 giây.

Các mục tiêu chỉ minh họa; cần dùng baseline, provider contract, user expectation và chi phí error budget để chọn.

### 9.1. Phân tách thời gian

~~~text
journey_id = req_2042

request accepted       09:00:00.000
policy validation      09:00:00.120
queue enqueued         09:00:00.250
worker claimed         09:00:12.000
provider provisioned   09:04:30.000
secret binding ready   09:04:42.000
catalog reconciled     09:04:48.000
connection verified    09:04:58.000

API acceptance latency: 250 ms
Queue wait:             11.75 s
Provision execution:    4m18s
Post-provision checks:  28 s
Time to ready:          4m58s
~~~

Cần lưu timestamp từ cùng nguồn thời gian đáng tin hoặc đo duration bằng monotonic clock trong process; không trừ hai wall-clock timestamps từ hosts có clock skew lớn mà không kiểm tra.

### 9.2. Journey SLI không được double-count retry

Một request có thể retry provider operation nhiều lần. Đó vẫn là **một logical journey**, nhưng có thể có nhiều attempt. SLI đếm journey outcome; diagnostic metrics đếm attempts, retries và provider errors. Idempotency key và correlation ID giúp nối sự kiện mà không tăng số good journeys giả.

## 10. Đo journey bằng event model và correlation

Cần phát các sự kiện có ngữ nghĩa nhất quán, thay vì suy luận trạng thái từ log text.

Một event envelope minh họa:

~~~json
{
  "eventName": "idp.journey.step.completed",
  "journeyId": "journey_2042",
  "requestId": "req_2042",
  "stepId": "database.catalog.reconcile",
  "serviceId": "svc_billing_01",
  "actorType": "human",
  "environment": "staging",
  "resourceType": "postgresql",
  "attempt": 1,
  "outcome": "success",
  "eventTime": "2026-12-01T09:04:48Z",
  "durationMs": 8000,
  "contractVersion": "provision-db-v2"
}
~~~

Không đưa email, raw user ID hoặc secret vào event. Actor identity có thể được pseudonymize hoặc liên kết tới audit system có quyền riêng. Metric labels cần bounded dimensions; journey/request ID dùng cho logs/traces hoặc event store, không dùng làm time-series labels.

### 10.1. Các event tối thiểu

- journey.started
- request.accepted/rejected
- step.started/completed/failed
- approval.requested/approved/denied
- retry.scheduled/exhausted
- resource.created/ready
- catalog.reconciled
- deployment.rolled-out
- smoke-check.completed
- journey.succeeded/failed/cancelled/timed-out

Event semantics cần định nghĩa idempotency, ordering, duplicate handling và terminal state. Nếu event success phát trước khi hậu điều kiện được kiểm tra, SLI sẽ đánh giá quá lạc quan.

### 10.2. Journey trace

Có thể tạo root span cho journey và child spans cho các bước, mang journey ID trong trace context đã kiểm soát. Tuy nhiên, không phải mọi workflow kéo dài nhiều giờ nên giữ một span mở liên tục. Có thể nối trace segments bằng trace links/correlation IDs và lưu workflow event timeline.

## 11. SLI availability và latency cho từng hành trình

Một số mẫu:

| Journey | Availability outcome | Latency measurement |
|---|---|---|
| Login | Actor hợp lệ có session và claims cần thiết | Submit credentials → session usable |
| Catalog discovery | Search/list trả dữ liệu đúng quyền, không stale ngoài policy | Search submit → results actionable |
| Create service | Repo + catalog + baseline CI tạo xong | Submit → service ready for first deploy |
| Provision resource | Resource Ready + binding + catalog reconciliation | Submit → resource usable |
| Deploy | Desired version rollout và smoke checks pass | Deploy accepted → version serving |
| Rollback | Target version được phục hồi và traffic xác minh | Rollback accepted → SLI recovered |
| Observe service | Dashboard/query đúng scope và fresh | Open view → first useful data rendered |
| Retire service | Cleanup và catalog state hoàn tất | Retire accepted → resources reconciled |

### 11.1. Availability theo request cohort

Đối với async workflows, cohort theo thời điểm request accepted. Ví dụ mọi request bắt đầu trong một ngày chỉ được đánh giá sau khi deadline của chúng đã trôi qua. Nếu tính ngay khi request mới tạo, mẫu số và good count thay đổi theo thời gian, làm SLI không ổn định.

### 11.2. Một journey có nhiều outcome

Provision resource có thể có trạng thái:
- READY: thành công.
- FAILED: lỗi.
- CANCELLED: người dùng hủy.
- REJECTED: policy từ chối.
- TIMED_OUT: vượt deadline.
- NEEDS_ATTENTION: provider tạo resource nhưng reconciliation/cleanup không hoàn tất.

Không gộp NEEDS_ATTENTION vào READY chỉ vì cloud provider báo success. Outcome phải phản ánh resource có thể dùng an toàn hay không.

## 12. Synthetic monitoring: đo hành trình từ góc nhìn người dùng

Synthetic checks mô phỏng một hành trình hoặc phần quan trọng của nó theo lịch, với actor và dữ liệu test được quản lý.

### 12.1. Ví dụ synthetic journeys

- Login bằng synthetic identity và tải service catalog.
- Tìm template mẫu và xác minh kết quả.
- Tạo preview service trong tenant test.
- Cấp một ephemeral database hoặc resource giả lập.
- Deploy một sample workload.
- Chạy smoke test và mở dashboard.
- Thu hồi resource/preview để tránh phát sinh chi phí.

Không nên chạy synthetic provisioning production liên tục nếu nó tạo tài nguyên thật, dữ liệu thật hoặc chi phí lớn. Dùng sandbox, provider test mode hoặc resource có TTL và cleanup xác minh.

### 12.2. Synthetic không thay real-user monitoring

| Synthetic | Real-user monitoring (RUM) |
|---|---|
| Chạy theo lịch và kịch bản ổn định | Đo trải nghiệm thực tế của user |
| Phát hiện outage ngay cả khi ít traffic | Thể hiện thiết bị, mạng và hành vi đa dạng |
| Có thể kiểm soát actor/test data | Có thể bị ảnh hưởng bởi consent/privacy và sampling |
| Không đại diện mọi persona/permission | Phản ánh các cohort thực |
| Tốt cho critical path smoke checks | Tốt cho phân tích latency và usability thật |

Kết hợp synthetic, RUM, server-side workflow events và reconciliation để tránh blind spots.

### 12.3. Synthetic identity phải có quyền tối thiểu

Synthetic account chỉ có quyền cần cho journey test, dữ liệu test riêng, secret rotation, audit và giới hạn chi phí. Không dùng tài khoản admin production dùng chung. Nếu test deploy, chỉ deploy artifact sample vào môi trường cô lập.

## 13. Journey response time và trải nghiệm frontend

Portal có thể có API nhanh nhưng giao diện chậm vì JavaScript, rendering, polling hoặc dependency waterfall.

Nên đo:
- Time to first meaningful content.
- Time to interactive cho thao tác critical.
- Time to first useful status.
- API latency và client-side network time.
- Polling interval và trạng thái update.
- Error/retry count trong browser.
- Thời gian tải dashboard và render dữ liệu đầu tiên.

Không chỉ đo page load theo synthetic browser. Một trang shell nhanh nhưng button submit không phản hồi hoặc status không cập nhật vẫn là journey thất bại.

### 13.1. Phân biệt frontend và backend duration

Ví dụ:
- Browser submit lúc 09:00:00.
- Gateway nhận lúc 09:00:00.100.
- API trả 202 lúc 09:00:00.300.
- Portal hiển thị trạng thái Queued lúc 09:00:00.600.
- Resource Ready lúc 09:05:00.
- Portal cập nhật Ready lúc 09:05:03.

Có ít nhất ba trải nghiệm: response API 200 ms, first useful feedback 600 ms, task completion 5m03s. Đo cả ba để biết developer đang chờ vì platform hay vì UI.

## 14. Error budget và SLO cho journey

SLO chuyển expectation thành mục tiêu có thể quản lý. Với availability SLO 99,5% trong cửa sổ 30 ngày, error budget là 0,5% eligible journeys. Với latency SLO, budget có thể là tỷ lệ journeys vượt deadline cho phép.

### 14.1. Error budget cho async workflow

Nếu có 2.000 eligible provisioning journeys trong kỳ và 1.980 hoàn tất trong deadline:

\[
\text{SLI} = \frac{1980}{2000} = 99\%
\]

Nếu target là 99,5%, có 10 journeys vượt budget (20 bad so với allowance 10). Phân tích cần phân biệt:
- Platform queue delay.
- Provider quota/rate limit.
- Approval wait.
- User cancellation.
- Policy rejection.
- Resource created but verification failed.

Đừng loại lỗi provider khỏi SLI nếu provider là dependency mà IDP cam kết tích hợp. Có thể theo dõi dependency attribution riêng, nhưng trải nghiệm developer vẫn thất bại.

### 14.2. Error budget policy

- Khi budget khỏe: tiếp tục rollout và cải thiện tính năng.
- Khi burn tăng: ưu tiên reliability work, giảm thay đổi rủi ro.
- Khi exhausted: có thể hạn chế feature rollout hoặc tăng safeguards theo policy.
- Không dùng budget để trừng phạt team; dùng nó để quyết định trade-off reliability/feature.

### 14.3. Không tạo SLO cho mọi nút bấm

Chọn journey critical có user impact và volume đủ để đo. Với thao tác rất hiếm hoặc mang tính quản trị, dùng operational readiness checks, synthetic canary, timeout objectives hoặc review theo incident thay vì tạo SLO thống kê thiếu mẫu.

## 15. Đo thời gian chờ approval và dependency ngoài quyền kiểm soát

Một workflow production có thể chờ người phê duyệt. Cần minh bạch tổng thời gian người dùng chờ, đồng thời phân tích được phần nào thuộc platform.

Đề xuất đo hai chỉ số:
- **End-to-end elapsed time:** từ submit tới outcome cuối, bao gồm approval wait.
- **Platform-controlled processing time:** tổng thời gian queue/execution/reconciliation mà platform kiểm soát.

Có thể tách thêm:
- Approval wait.
- External provider wait.
- User action wait.
- Retry/backoff.
- Platform processing.

Không loại approval wait khỏi mọi báo cáo vì đó vẫn là thời gian người dùng cảm nhận. Hãy báo cả tổng journey và phân rã theo control boundary. Nếu approval service do một nhóm khác vận hành, dependency owner vẫn cần được thể hiện.

## 16. Dashboard cho critical journeys

Dashboard cấp nền tảng nên cho biết developer có thể hoàn thành việc quan trọng nào, không chỉ hiển thị CPU và pod count.

| Panel | Nội dung |
|---|---|
| Journey availability | Good/eligible journeys theo profile và tier |
| Journey latency | p50/p90/p95/p99 và deadline attainment |
| In-flight workflows | Số request theo trạng thái |
| Oldest pending age | Workflow đang chờ lâu nhất |
| Step duration | Queue, provider, policy, reconciliation |
| Failure reasons | Lỗi theo normalized reason code |
| Dependency health | Git, IAM, cloud provider, Kubernetes, secrets |
| Progress freshness | Thời gian từ event cuối tới status UI |
| Synthetic checks | Last result, region, journey, actor |
| Error budget | Remaining budget và burn rate |
| Cohort breakdown | Environment, region, resource type, workload profile |
| Ownership | Service/platform owner, on-call, runbook |

### 16.1. Hiển thị latency distribution, không chỉ average

Dashboard nên có histogram/percentile và số mẫu. Khi traffic thấp, p99 có thể không ổn định; hiển thị sample count và khoảng thời gian. Không gộp staging và production nếu mục tiêu và provider khác nhau.

### 16.2. Dashboard cần chỉ ra “đang chậm ở đâu”

Một panel tổng time-to-ready cho biết trải nghiệm; step breakdown cho biết nguyên nhân. Ví dụ p95 tăng do queue wait 4 phút trong khi provider execution bình thường. Đây là bằng chứng cho capacity/scheduling issue, không cần scale provider resource trước khi kiểm tra worker concurrency.

## 17. Alerting theo hành trình và trạng thái workflow

Alert nên được phát khi có tín hiệu đủ chắc chắn về tác động hoặc nguy cơ vượt deadline.

| Alert | Trigger ví dụ | Owner |
|---|---|---|
| Journey completion SLO burn | Tỷ lệ provision/deploy hoàn tất trong deadline giảm | Journey owner |
| Oldest workflow too old | Pending age vượt hard deadline | Workflow/platform owner |
| Queue saturation | Queue depth/oldest age tăng | Platform operations |
| Provider failures | Quota/API errors vượt threshold | Integration owner |
| Reconciliation backlog | Resource tạo xong nhưng catalog chưa đồng bộ | Catalog/platform owner |
| Login failure spike | Identity journey failure tăng | Identity owner |
| Dashboard query degraded | Observe journey latency/error tăng | Observability platform |
| Rollback journey failure | Recovery workflow không đạt outcome | Deployment platform/on-call |

### 17.1. Không page từng request lỗi

Một request provisioning lỗi đơn lẻ có thể cần ticket hoặc thông báo cho requester. Page khi có systemic impact, SLO burn hoặc nguy cơ lớn tới nhiều developer/incident recovery. Alert cần grouping theo journey type, dependency, region và reason code.

### 17.2. Pending workflow cần timeout và owner

Một request không nên ở trạng thái Pending vô hạn. Phải có deadline, retry budget, terminal state hoặc escalation. Dashboard hiển thị oldest age và owner. Nếu người dùng cần hành động (approve, update quota, fix config), trạng thái phải nói rõ điều đó.

## 18. Failure modes: journey có thể hỏng dù component còn sống

| Failure mode | Vì sao component dashboard có thể xanh | Journey evidence |
|---|---|---|
| Policy engine trả deny sai | API và pods vẫn healthy | Request hợp lệ không thể provision |
| Queue worker không claim job | Queue service healthy, worker process Ready | Oldest pending age tăng |
| Provider tạo resource nhưng catalog không reconcile | Cloud API success | Resource không discoverable/usable |
| Secret binding lỗi | Resource Ready | Developer không thể connect |
| Git provider rate limit | Portal/API healthy | Create service không hoàn tất |
| CI runner hết capacity | Pipeline API up | Deploy time-to-ready vượt deadline |
| Deployment rollout stuck | Controller healthy | Desired version chưa serving |
| Dashboard query permission sai | Backend healthy | Observe journey trả 403 |
| Alert routing owner stale | Alert engine healthy | On-call không nhận đúng thông báo |
| Cleanup finalizer kẹt | API trả accepted | Resource tiếp tục tồn tại và phát sinh cost |
| Status cache stale | Workflow đã xong | Portal vẫn hiện Pending |
| Dependency outage một region | Tổng health trung bình ổn | Cohort region đó thất bại |

Điểm chung: **journey outcome cần được xác minh tại nơi người dùng tiêu thụ kết quả**. Provider báo tạo xong chưa đủ nếu catalog, secret binding hoặc smoke test còn lỗi.

## 19. Dependency graph và blast radius

Một journey có thể phụ thuộc nhiều shared services. Cần catalog dependency map để hiểu impact và route alert.

~~~mermaid
flowchart TD
    P["IDP Portal"] --> G["API Gateway"]
    G --> I["Identity / Authorization"]
    G --> C["Service Catalog"]
    G --> W["Workflow Orchestrator"]
    W --> Q["Queue / Worker"]
    W --> R["Policy Engine"]
    Q --> K["Kubernetes / Cloud Provider"]
    Q --> Git["Git Provider / CI"]
    Q --> S["Secret Manager"]
    K --> O["Runtime workload"]
    O --> Obs["Observability Pipeline"]
    C --> D["Developer Dashboard"]
    Obs --> D
~~~

### 19.1. Phân loại dependency

- **Critical synchronous:** identity, policy decision, catalog read trong thao tác bắt buộc.
- **Critical asynchronous:** queue, worker, provider operation.
- **Optional/degraded:** recommendations, analytics, noncritical docs.
- **Recovery-critical:** rollback, secret revocation, incident diagnostics.
- **Data consistency:** catalog reconciliation, status projection, audit event store.

Một dependency có thể không nằm trên đường tạo service nhưng lại nằm trên đường recovery. Vì vậy, critical journey inventory phải bao gồm cả **failure/recovery journeys**, không chỉ happy path onboarding.

### 19.2. Dependency SLO và journey SLO

Dependency owner có SLO riêng cho API/provider. Journey owner có SLO end-to-end. Nếu Git provider đáp ứng SLO nhưng rate limit theo một tenant, create-service journey vẫn có thể fail. Cần giữ cả dependency attribution và journey outcome.

## 20. Instrumentation và metrics cho journey

Nền tảng cần event model nhất quán, nhưng tránh biến mỗi request ID thành metric label.

### 20.1. Metrics khái niệm

~~~text
idp_journey_started_total{
  journey_type,
  environment,
  tier
}

idp_journey_completed_total{
  journey_type,
  environment,
  outcome
}

idp_journey_duration_seconds_bucket{
  journey_type,
  environment,
  outcome,
  le
}

idp_workflow_inflight{
  journey_type,
  environment,
  state
}

idp_workflow_oldest_pending_age_seconds{
  journey_type,
  environment
}

idp_journey_step_duration_seconds_bucket{
  journey_type,
  step_type,
  environment,
  le
}
~~~

Label phải có tập giá trị hữu hạn. Không thêm user ID, request ID, resource name động, raw error hoặc Git branch tùy ý. Các ID chi tiết dùng trong logs/traces/event store để điều tra có quyền.

### 20.2. Metric completion và denominator

Khi workflow chưa terminal, không thể chỉ nhìn counter completed để kết luận availability. Có thể dùng cohort evaluator:
- Tạo cohort khi journey bắt đầu.
- Theo dõi deadline.
- Khi terminal success/failure hoặc deadline hết, ghi outcome.
- Exclude theo contract đã công bố.
- Reconcile duplicate/retry.
- Xuất SLI series theo journey type/environment.

Evaluator phải tự được monitor; nếu evaluator dừng, SLI không được giữ màu xanh cũ.

### 20.3. PromQL minh họa cho completion ratio

Giả sử metric đã được xuất theo cửa sổ cohort và chỉ tính các journeys đã đủ điều kiện đánh giá:

~~~promql
sum(
  increase(idp_journey_completed_total{
    journey_type="provision-resource",
    environment="production",
    outcome="success"
  }[30d])
)
/
sum(
  increase(idp_journey_evaluated_total{
    journey_type="provision-resource",
    environment="production"
  }[30d])
)
~~~

Đây là ví dụ khái niệm. Không dùng số completed trong 30 ngày chia cho số started trong 30 ngày nếu các request gần cuối cửa sổ chưa hết deadline; cần cohort alignment để không thiên lệch.

### 20.4. PromQL cho latency histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, journey_type, environment) (
    rate(idp_journey_duration_seconds_bucket{
      journey_type="provision-resource",
      environment="production",
      outcome="success"
    }[15m])
  )
)
~~~

Percentile trên chỉ tính journeys thành công. Cần theo dõi failed/timed-out journeys riêng; nếu chỉ tính success latency, hệ thống có thể trông nhanh hơn bằng cách để các request chậm thất bại trước khi ghi duration. Một cách khác là ghi histogram duration cho mọi terminal outcome và phân tích theo outcome.

## 21. Idempotency, retries và trạng thái nhất quán

Journey đo đầu-cuối phải xử lý retries và event duplicates đúng.

- **Idempotency key:** một logical request không tạo hai resource khi client retry.
- **Attempt ID:** phân biệt mỗi lần worker/provider thử.
- **Journey ID:** nối toàn bộ steps/attempts.
- **Terminal state:** success/failure/cancelled/timed out/needs attention.
- **Compensation:** cleanup hoặc rollback khi một bước sau thất bại.
- **Reconciliation:** đối chiếu trạng thái provider và catalog.
- **Deadline:** ngăn workflow chờ vô hạn.
- **Status freshness:** UI biết trạng thái được cập nhật lúc nào.

Một request có thể tạo database thành công nhưng secret binding thất bại. Nếu retry toàn bộ workflow mà không idempotency, có thể tạo database thứ hai. SLI chỉ nên đánh dấu success sau outcome cuối và reconciliation; metrics retry giúp xác định nguyên nhân độ trễ.

## 22. Đo hành trình recovery và rollback

Một IDP đáng tin cần hỗ trợ developer khôi phục khi release lỗi. Recovery là journey quan trọng riêng, có thể cần SLO chặt hơn create-service.

### 22.1. Rollback journey

- Actor được xác thực và có quyền.
- Target deployment/version được xác minh.
- Policy/approval được áp dụng.
- Action được nhận và thực thi.
- Runtime phục vụ đúng target version.
- Synthetic/business SLI xác nhận impact đã giảm.
- Audit ghi actor, request, executor và kết quả.

Đo:
- Rollback request acceptance latency.
- Approval wait (nếu có).
- Execution duration.
- Time to serving previous version.
- Time to user-facing recovery.
- Tỷ lệ rollback thất bại/không an toàn.

### 22.2. Không đánh đồng action success và recovery success

API rollback có thể trả SUCCEEDED nhưng traffic vẫn lỗi do database migration không tương thích. Journey recovery chỉ thành công khi **user-facing outcome được xác minh**, hoặc runbook chuyển sang trạng thái khác có owner rõ ràng.

## 23. Quyền truy cập và cohort fairness

Không phải mọi developer có cùng quyền hoặc cùng provider quota. Journey metrics phải phân nhóm hợp lý để phân biệt platform failure với policy decision hợp lệ.

Ví dụ:
- Production resource cần approval, staging không cần.
- Team mới chưa được cấp quota có thể bị policy reject.
- Một region có provider capacity thấp.
- Synthetic identity có quyền khác người dùng thật.
- User không có role cần thiết nhưng UI vẫn cho submit.

Đo riêng:
- Policy rejection đúng.
- Policy engine error/latency.
- Approval wait.
- Provider throttling.
- Platform execution failure.
- Client misuse/invalid input.

Không loại mọi authorization failure khỏi SLI. Nếu lỗi do platform không đồng bộ group/role hoặc policy service down, đó vẫn là lỗi trải nghiệm của IDP. Cần có reason taxonomy và rule inclusion/exclusion minh bạch.

## 24. Journey ownership và RACI

Mỗi journey cần một owner chịu trách nhiệm về outcome và một số owner dependency. Platform Team có thể sở hữu orchestrator nhưng service catalog, policy hoặc provider team cũng tham gia.

| Hoạt động | Developer Platform | Identity/Policy | Provider integration | Service team/consumer |
|---|---|---|---|---|
| Journey definition | A/R | C | C | C |
| Portal/API availability | A/R | C | I | I |
| Identity decision | C | A/R | I | C |
| Workflow orchestration | A/R | C | R | I |
| Provider execution | C | I | A/R | I |
| Catalog reconciliation | A/R | C | R | C |
| Business readiness of created service | C | I | C | A/R |
| Journey SLI computation | A/R | C | C | C |
| Service workload SLI | I | I | C | A/R |
| Incident coordination | R/C | R/C | R/C | A/R theo journey |

RACI là điểm khởi đầu; cần xác định một Accountable cuối cùng cho mỗi journey trong catalog/operating model. Shared dependency incident có thể cần incident commander riêng.

## 25. Kiểm thử critical journeys end-to-end

Unit tests và component health checks không đủ. Cần test hành trình hoàn chỉnh với test identity, data và cleanup.

| Journey test | Kết quả mong đợi | Đo lường |
|---|---|---|
| Login + catalog browse | Actor vào được và thấy service được phép | Availability, p95 |
| Search template | Kết quả đúng profile và permission | Search latency |
| Create sample service | Repo + catalog + baseline CI sẵn sàng | Time to ready |
| Provision ephemeral DB | Ready + secret + catalog + smoke test | Completion SLI |
| Provider throttling | Retry có backoff, deadline và status rõ | Failure/retry/latency |
| Duplicate POST retry | Một logical resource | Idempotency |
| Policy engine unavailable | Fail-safe, không tạo resource trái phép | Journey availability |
| Approval pending | Status rõ và approval wait được đo | Progress freshness |
| Deploy sample workload | Version serving và smoke check pass | Deploy latency |
| Rollout stuck | Alert đúng owner và runbook | Oldest rollout age |
| Rollback | Version cũ serving, SLI hồi phục | Time to recovery |
| Dashboard access | Query đúng scope, fresh, có quyền | Observe journey latency |
| Telemetry backend degraded | Hiển thị blind spot, không báo healthy giả | Data freshness |
| Catalog reconciliation delay | Không đánh dấu journey ready quá sớm | Reconcile duration |
| Secret binding failure | Terminal needs-attention, không leak secret | Outcome correctness |
| Preview expiry | Cleanup hoàn tất và catalog cập nhật | Cleanup completion |
| Resource deletion partial failure | Orphan finding và retry/compensation | Time to clean |
| Region outage | Cohort region hiển thị failure riêng | Regional availability |
| Synthetic test account expired | Test failure được phân loại identity/test | Synthetic health |
| Workflow evaluator down | SLI state unknown, alert evaluator owner | Evaluator freshness |

### 25.1. Chaos/fault injection

Trong môi trường staging:
- Tăng latency policy engine.
- Ngắt queue worker hoặc giảm concurrency.
- Giả lập provider 429/5xx.
- Làm catalog API unavailable sau khi resource đã tạo.
- Làm secret manager timeout.
- Dừng CI runner hoặc kéo dài rollout.
- Làm dashboard query backend trả 403/timeout.
- Gửi duplicate/out-of-order workflow events.
- Làm status projection cache stale.
- Khôi phục dependency và kiểm tra workflow resume/reconciliation.

Không inject lỗi trực tiếp vào production critical journey nếu chưa có scope, approval, blast-radius control và rollback plan.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ đo portal uptime | Workflow có thể thất bại sau khi trang mở | Journey completion SLI |
| HTTP 202 được tính thành success | Resource chưa Ready vẫn được coi thành công | Terminal outcome verification |
| Chỉ đo API latency | Bỏ qua queue/provider/approval | End-to-end time to ready |
| Dùng average latency | Che tail và nhóm bị chậm | Histogram p50/p95/p99 |
| Bỏ pending workflow khỏi denominator | SLI đẹp giả | Deadline-aware cohort evaluator |
| Retry được tính thành nhiều request | Mẫu số và outcome sai | Logical journey ID/idempotency |
| Exclude mọi provider failure | Che trải nghiệm developer | Journey SLI + dependency attribution |
| Không phân biệt policy reject và policy outage | SLI sai | Normalized reason codes |
| Synthetic chỉ kiểm tra login | Các bước provision/deploy vẫn hỏng | Critical journey synthetic coverage |
| Synthetic dùng admin account chung | Rủi ro bảo mật và kết quả không đại diện | Least-privilege synthetic identity |
| Không đo status freshness | UI giữ Pending sau khi hoàn tất | Progress update lag |
| Dashboard chỉ có component metrics | Không biết công việc nào bị chặn | Journey dashboard và dependency graph |
| Chỉ đo happy path | Không phát hiện rollback/cleanup lỗi | Failure/recovery journeys |
| SLO chung cho mọi resource type | Deadline không thực tế | Profile-specific objectives |
| Đếm success trước reconciliation | Catalog/resource mismatch bị che | Verify usable outcome |
| Không đo oldest pending age | Workflow treo vô hạn | Deadline, escalation, terminal states |
| Page từng request lỗi | Alert fatigue | SLO burn/systemic impact |
| Tối ưu p95 bằng cách drop request chậm | Availability giảm nhưng latency đẹp | Đo completion và failure cùng nhau |

## 27. Checklist xác định journey trước khi phát hành SLO

Với mỗi critical journey, hãy trả lời:

1. **Actor:** ai thực hiện, role/tenant/environment nào?
2. **Intent:** người dùng muốn hoàn thành công việc gì?
3. **Start event:** bắt đầu tính thời gian ở hành động nào?
4. **Success event:** outcome nào chứng minh tác vụ dùng được?
5. **Failure states:** failed, timed out, needs attention, cancelled và rejected được phân biệt ra sao?
6. **Eligibility:** request nào thuộc denominator, request nào được exclude và tại sao?
7. **Deadline:** thời gian phản hồi/hoàn tất nào phù hợp với kỳ vọng?
8. **Steps:** sync/async steps, queue wait, retries và critical path là gì?
9. **Dependencies:** IAM, policy, catalog, provider, Git, CI, secrets, runtime, observability?
10. **Metrics:** availability, latency, pending age, step duration, retry và progress freshness?
11. **Dimensions:** environment, resource type, region, workload profile có bounded không?
12. **Ownership:** journey owner, dependency owner, on-call và fallback?
13. **SLO:** target, window, error budget và burn-rate policy?
14. **Synthetic/RUM:** journey nào được mô phỏng, actor nào, data/test cleanup ra sao?
15. **Dashboard/alert:** có outcome, percentile, sample count, state, owner và runbook?
16. **Recovery:** rollback, retry, compensation, reconciliation và cleanup có đo?
17. **Data/access:** event có secret/PII? query có tenant scope và audit?
18. **Validation:** E2E/fault injection chứng minh cả success và failure semantics?

### Bài tập thực hành: chọn journey quan trọng cho IDP

Một IDP phục vụ 40 đội phát triển với các capability:
- Login/SSO và service catalog.
- Tạo service từ template.
- Provision PostgreSQL và message queue.
- Build/deploy lên staging và production.
- Mở dashboard/logs/traces.
- Rollback release.
- Tạo preview environment và cleanup theo TTL.

Trong một buổi release, developer báo: service creation mất 12 phút; API trả 202 trong 150 ms; queue worker chờ 4 phút; Git provider rate limit hai lần; catalog reconcile chậm thêm 90 giây. Cùng lúc đó, một rollback production cần hoàn thành nhanh nhưng dashboard query backend bị degraded.

Hãy thực hiện:

**A — Inventory:** lập danh mục ít nhất tám critical journeys, actor, intent, start event, success event, deadline và owner.

**B — Prioritization:** phân loại Tier 0–3 dựa trên impact, frequency, workaround, blast radius và recovery value.

**C — Decomposition:** vẽ dependency/critical path cho create-service, provision-resource, deploy và rollback; tách queue wait, provider time, approval, reconciliation.

**D — SLI/SLO:** định nghĩa journey availability, API acceptance, time-to-ready, p95 latency và deadline attainment; ghi numerator/denominator/exclusions.

**E — Instrumentation:** đề xuất journey event envelope, bounded metrics labels, trace correlation và logical journey ID/idempotency.

**F — Synthetic:** chọn journeys có thể chạy an toàn, test identity tối thiểu, sandbox resource, TTL và cleanup verification.

**G — Dashboard/alert:** thiết kế panel cho completion, latency distribution, oldest pending, step duration, dependency health, progress freshness và error budget.

**H — Incident drill:** mô phỏng queue worker stuck trong khi portal vẫn healthy; xác định owner, evidence, alert, mitigation và recovery criteria.

**I — Validation:** viết ít nhất mười lăm E2E/fault-injection tests gồm duplicate request, policy outage, provider 429, catalog lag, secret binding failure, rollout stuck, dashboard outage, rollback và cleanup.

Đầu ra cần có journey catalog, một journey contract YAML, sơ đồ critical path, SLI/SLO definitions, event/metric examples, dashboard layout, routing matrix và test matrix. Đánh giá thành công khi nhóm nền tảng trả lời được **developer nào đang bị chặn, hành trình nào thất bại, bước nào làm chậm, outcome nào chưa đạt và owner nào phải hành động**.

**Độ tin cậy của IDP phải được đo bằng khả năng developer hoàn thành công việc quan trọng một cách ổn định và đúng thời gian.** Khi nền tảng xác định journey từ ý định đến outcome, đo cả availability lẫn latency đầu-cuối, phân rã queue/provider/reconciliation, kiểm tra bằng synthetic và real-user evidence, đồng thời gắn mỗi journey với owner và runbook, các chỉ số reliability mới phản ánh đúng giá trị mà nền tảng cung cấp.

