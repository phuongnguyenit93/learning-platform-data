# Định nghĩa bằng chứng để kết luận chiến lược đáp ứng mục tiêu sẵn sàng

Một chiến lược triển khai chỉ được xem là đáp ứng mục tiêu sẵn sàng khi có bằng chứng cho thấy hệ thống chuyển từ phiên bản cũ sang phiên bản mới trong giới hạn downtime, capacity, rủi ro và khả năng phục hồi đã thống nhất. Việc pipeline báo `success`, Pod ở trạng thái Ready hoặc load balancer báo target healthy chỉ xác nhận một phần của quá trình. Chúng chưa chứng minh người dùng thực hiện được giao dịch, dữ liệu vẫn nhất quán, traffic đã chuyển đúng tỷ lệ hay rollback có thể hoàn tất an toàn.

Vì vậy, cần định nghĩa trước **mục tiêu**, **cách đo**, **bằng chứng phải lưu** và **tiêu chí chấp nhận** cho từng chiến lược Recreate, Rolling Update, Blue-Green và Canary. Bằng chứng cần bao phủ cả kiểm thử trước release, diễn tập chuyển traffic, quan sát khi rollout, xác minh nghiệp vụ và thử rollback. Kết luận phải dựa trên dữ liệu quan sát được, có timestamp, release identity và phạm vi rõ ràng; thiếu dữ liệu phải được thể hiện là chưa đủ bằng chứng.

Bài học này áp dụng cho Kubernetes và cloud, bao gồm workload chạy trên Pod, VM, load balancer, function hoặc worker. Trọng tâm là cách kiểm chứng một deployment strategy có đạt mục tiêu readiness hay không, thay vì chỉ xác nhận các lệnh triển khai đã chạy xong.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển mục tiêu sẵn sàng thành SLI, ngưỡng và tiêu chí chấp nhận đo được.
2. Phân biệt bằng chứng triển khai, bằng chứng health, bằng chứng người dùng và bằng chứng dữ liệu.
3. Thiết kế test plan riêng cho Recreate, Rolling Update, Blue-Green và Canary.
4. Kiểm chứng downtime, capacity, traffic routing, health checks và release observation.
5. Xác minh tương thích schema, API, message, cache và side effect khi hai version cùng tồn tại.
6. Diễn tập rollback/roll-forward và đo thời gian phục hồi thực tế.
7. Đánh giá sample floor, observation window, telemetry freshness và tính đại diện.
8. Phân loại kết quả Pass, Warn, Hold, Fail hoặc Unknown dựa trên bằng chứng.
9. Tạo evidence bundle đủ để reviewer hiểu quyết định promote, pause hoặc rollback.

## 1. Xác định mục tiêu readiness trước khi kiểm thử

### 1.1. Readiness là khả năng phục vụ đúng yêu cầu

Readiness không chỉ là process đang chạy. Một service có thể trả HTTP 200 ở health endpoint nhưng vẫn không tạo được đơn hàng vì database connection pool chưa sẵn sàng, quyền truy cập bị sai hoặc message consumer chưa tương thích. Cần xác định readiness ở nhiều lớp:

- **Process/runtime:** process khởi động, listener hoạt động, không crash loop.
- **Routing:** instance được đưa vào đúng endpoint/pool và nhận traffic theo policy.
- **Service:** các route chính xử lý request trong SLO.
- **Dependency:** database, cache, queue và downstream còn đủ capacity.
- **Business:** giao dịch tạo ra kết quả đúng, không duplicate hoặc mất dữ liệu.
- **Recovery:** có thể dừng rollout, chuyển traffic và phục hồi trong giới hạn đã định.

### 1.2. Chuyển mục tiêu kinh doanh thành tiêu chí đo

Trước khi chọn strategy, ghi rõ mục tiêu cần đạt. Ví dụ:

| Mục tiêu | Chỉ báo | Ví dụ tiêu chí chấp nhận |
| --- | --- | --- |
| Duy trì khả năng truy cập | Availability/success rate | Không thấp hơn SLO đã cam kết trong cửa sổ rollout |
| Giới hạn downtime | Số giây không có endpoint phục vụ thành công | Không vượt maintenance budget hoặc downtime budget |
| Giữ latency | p95/p99 theo route | Không vượt hard threshold và regression budget |
| Giữ capacity | Healthy capacity, utilization, queue age | Còn headroom cho peak demand và một failure dự phòng |
| Chuyển traffic chính xác | Weight/target share thực tế | Sai lệch nằm trong tolerance đã định |
| Bảo vệ dữ liệu | Business invariant, reconciliation | Không có sai lệch critical; mọi ngoại lệ được điều tra |
| Rollback an toàn | Rollback duration và recovery result | Hoàn tất trong RTO, không vi phạm RPO/data invariant |
| Quan sát được release | Metrics/logs/traces có version | Telemetry fresh, đủ sample và truy vết được artifact |

Các con số cụ thể phải lấy từ SLO, hợp đồng dịch vụ, lịch sử tải và mức chấp nhận rủi ro của service. Không dùng một ngưỡng chung cho mọi ứng dụng.

### 1.3. Định nghĩa downtime có thể đo

Downtime không nhất thiết là lúc toàn bộ Pod hoặc VM dừng. Đo theo trải nghiệm của người dùng hoặc operation quan trọng. Ví dụ:

- Request hợp lệ không thể hoàn tất do không có backend healthy.
- Tỷ lệ success rate giảm dưới ngưỡng đã định trong một khoảng thời gian.
- Giao dịch quan trọng bị từ chối hoặc timeout.
- API trả response nhưng dữ liệu không được commit đúng.

Có thể đo downtime theo tổng thời gian vi phạm availability threshold:

\[
T_{downtime} = \sum \text{duration of intervals where availability < target}
\]

Với dịch vụ có nhiều route, cần đo route critical riêng và toàn service. Một route ít traffic nhưng rất quan trọng có thể bị che khuất bởi success rate tổng.

### 1.4. Xác định RTO, RPO và rollback objective

- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ sau sự cố.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian hoặc transaction boundary.
- **Rollback objective:** thời gian và trạng thái cần đạt khi quay lại version trước.

Rollback ứng dụng không tự động hoàn tác database migration, message đã publish hoặc side effect bên ngoài. Vì vậy, RPO cần gắn với loại dữ liệu và workflow, không chỉ với việc Pod cũ chạy lại.

### 1.5. Lập giả thuyết có thể kiểm chứng

Mỗi mục tiêu nên có giả thuyết rõ:

- “Khi rút một Pod khỏi Service, các Pod còn lại chịu được peak load mà p99 không vượt SLO.”
- “Sau khi Blue-Green cutover, routing đưa request mới tới Green trong thời gian dưới ngưỡng.”
- “Canary 5% không làm tăng duplicate order hoặc payment mismatch.”
- “Nếu candidate fail, rollback đưa success rate về baseline trong RTO.”

Giả thuyết phải đi kèm cách tạo tải, cách đo, sample floor, cửa sổ quan sát và điều kiện pass/fail.

```mermaid
flowchart TD
    A[Readiness goal và SLO] --> B[Giả thuyết có thể kiểm chứng]
    B --> C[Test plan và workload đại diện]
    C --> D[Triển khai theo strategy]
    D --> E[Health, routing và service metrics]
    E --> F[Sample, observation window và data checks]
    F --> G[Rollback/recovery evidence]
    G --> H{Đủ bằng chứng và đạt gate?}
    H -->|Có| I[Record decision và promote]
    H -->|Thiếu dữ liệu| J[Hold và bổ sung evidence]
    H -->|Không đạt| K[Pause / contain / rollback]
```

## 2. Phân loại bằng chứng cần có

### 2.1. Bốn lớp bằng chứng

| Lớp | Câu hỏi cần trả lời | Ví dụ bằng chứng |
| --- | --- | --- |
| Artifact/configuration | Đúng phiên bản và cấu hình đã được kiểm chứng chưa? | Image digest, package checksum, Git commit, config revision, signature |
| Platform/health | Workload có khởi động, Ready và được routing đúng không? | Pod/VM state, EndpointSlice, LB target health, rollout events, probe result |
| User/service behavior | Người dùng có hoàn tất request trong SLO không? | Synthetic test, success rate, latency percentile, request trace |
| Data/business/recovery | Dữ liệu và side effect có đúng, rollback có an toàn không? | Reconciliation, invariant checks, migration report, rollback drill |

Một lớp không thể thay thế lớp khác. Pod Ready không thay thế business check; dashboard xanh không chứng minh artifact đúng; rollout hoàn tất không chứng minh rollback đã được thử.

### 2.2. Evidence phải gắn với release identity

Mỗi bằng chứng cần liên kết tối thiểu với:

- Service và environment.
- Release ID và version.
- Git commit/build ID.
- Immutable artifact identity như image digest hoặc package checksum.
- Deployment revision/ReplicaSet/VM image/template revision.
- Config/feature flag/migration revision liên quan.
- Region/zone/cohort và thời điểm bắt đầu/kết thúc.

Nếu không phân biệt được Stable và Candidate, metric tổng có thể che lỗi candidate. Nếu tag image mutable, cần ghi digest thực tế của workload đang chạy.

### 2.3. Evidence có thể tái lập

Một evidence record hữu ích cần có:

| Trường | Nội dung |
| --- | --- |
| `evidenceId` | ID duy nhất |
| `testName` | Tên test/giả thuyết |
| `releaseId` | Release được kiểm tra |
| `artifactDigest` | Digest/checksum thực tế |
| `environment` | Dev/Staging/Production hoặc cluster/region |
| `startTime` / `endTime` | Timestamp UTC |
| `inputProfile` | Workload, route, cohort và traffic profile |
| `expected` | Ngưỡng/expected behavior đã định trước |
| `observed` | Giá trị đo được |
| `result` | Pass/Warn/Hold/Fail/Unknown |
| `source` | Dashboard, query, test report, trace hoặc audit log |
| `owner` | Người/team chịu trách nhiệm |

Không sửa expected threshold sau khi thấy kết quả chỉ để biến Fail thành Pass. Nếu policy thay đổi, ghi version mới, lý do và approver.

### 2.4. Evidence matrix theo mục tiêu

| Mục tiêu | Test trước release | Kiểm tra trong rollout | Bằng chứng sau rollout |
| --- | --- | --- | --- |
| Availability | Failure/restart rehearsal | Success rate, health target, endpoint count | SLO trong observation window |
| Downtime | Rehearsal với traffic mô phỏng | Synthetic request và failed interval | Tổng downtime đo được |
| Capacity | Load/stress test | CPU/memory/connection/queue saturation | Headroom tại peak và sau scale |
| Traffic shift | Routing test | Weight/target share và access logs | Distribution thực tế theo version |
| Data compatibility | Contract/migration test | Mixed-version reads/writes | Reconciliation và invariant result |
| Rollback | Rollback rehearsal | Pause/rollback trigger | RTO/RPO và service recovery |
| Observability | Telemetry validation | Freshness, labels, trace coverage | Evidence bundle và audit decision |

## 3. Thiết kế test plan chung cho mọi strategy

### 3.1. Test artifact và configuration trước deploy

- Xác minh đúng artifact digest/package checksum.
- Kiểm tra signature/provenance nếu policy yêu cầu.
- Chạy unit, integration, contract và end-to-end test bắt buộc.
- Kiểm tra config schema, secret reference và feature flag default.
- Xác minh migration có thể chạy trong thứ tự dự kiến.
- Ghi release manifest và rollback artifact identity.

Test report phải gắn với artifact cuối cùng được triển khai. Nếu build lại hoặc thay đổi artifact sau khi test, bằng chứng cũ không chứng minh artifact mới.

### 3.2. Kiểm thử startup và health check

Phân biệt:

- **Startup check:** ứng dụng đã hoàn tất khởi tạo chưa?
- **Readiness check:** instance có thể nhận traffic mới an toàn không?
- **Liveness check:** process còn sống và có khả năng tiếp tục chạy không?
- **Dependency check:** dependency có đủ khả năng phục vụ không?
- **Synthetic check:** luồng người dùng quan trọng có hoạt động không?

Readiness không nên chỉ kiểm tra process mở port. Nó cần phản ánh trạng thái ứng dụng sẵn sàng phục vụ. Liveness không nên fail chỉ vì một dependency tạm thời chậm, nếu restart không giúp khôi phục.

### 3.3. Tạo workload đại diện

Test cần đại diện cho:

- Request rate trung bình và peak.
- Tỷ lệ read/write và kích thước payload.
- Route critical và route ít traffic.
- Client version cũ/mới.
- Region/zone và tenant/cohort quan trọng.
- Long-running request, streaming hoặc background job.
- Cache cold/warm, retry và dependency latency.

Không chỉ dùng một endpoint health check làm workload duy nhất. Một rollout có thể pass health check nhưng fail khi xử lý giao dịch thật.

### 3.4. Kiểm thử lỗi có kiểm soát

Trong môi trường an toàn, mô phỏng:

- Pod/VM candidate không khởi động.
- Readiness fail hoặc startup chậm.
- Một target mất kết nối khỏi LB.
- Database/cache/queue chậm hoặc tạm unavailable.
- Traffic tăng đột biến.
- Một zone hoặc instance bị mất.
- Telemetry pipeline stale hoặc mất dữ liệu.
- Rollback command/controller gặp lỗi.

Mục tiêu là xác minh policy dừng đúng lúc và hệ thống giữ được trạng thái an toàn, không phải gây sự cố production không kiểm soát.

### 3.5. Xác minh baseline trước khi rollout

Ghi baseline trong cùng loại workload và khoảng thời gian tương đương:

- Success/error rate theo route.
- p50/p95/p99 latency.
- Request rate và traffic mix.
- CPU, memory, connection pool và dependency saturation.
- Queue depth/age và processing duration.
- Business invariant và reconciliation counters.

So sánh Candidate với Stable trên cùng thời điểm và cùng loại traffic khi có thể. Nếu traffic mix khác nhau đáng kể, cần phân tầng hoặc chuẩn hóa so sánh; không kết luận regression chỉ từ metric tổng không cùng mẫu.

## 4. Bằng chứng riêng cho Recreate

### 4.1. Mục tiêu cần kiểm chứng

Recreate dừng workload cũ rồi mới chạy workload mới. Cần chứng minh:

- Downtime nằm trong maintenance/downtime budget đã duyệt.
- Có kế hoạch hiển thị trạng thái bảo trì hoặc failover nếu cần.
- Phiên bản mới khởi động trong startup timeout.
- Health và business smoke test pass trước khi mở traffic.
- Rollback có thể khôi phục service trong RTO.
- Migration/data state không làm bản cũ không thể chạy nếu phải rollback.

### 4.2. Test case đề xuất

| Test | Cách thực hiện | Evidence cần lưu | Pass condition |
| --- | --- | --- | --- |
| R-01: Baseline | Gửi traffic đại diện trước khi dừng | Baseline dashboard/query | Baseline nằm trong SLO |
| R-02: Planned stop | Dừng workload cũ theo runbook | Stop/start timestamps, synthetic results | Downtime không vượt budget |
| R-03: Startup | Khởi động candidate từ artifact đã pin | Startup log, probe result | Ready trước startup timeout |
| R-04: Smoke | Chạy luồng critical trước khi mở traffic | Request/trace/business result | Không có lỗi critical |
| R-05: Rollback | Diễn tập quay lại artifact cũ | Rollback duration, health, data checks | Phục hồi trong RTO |
| R-06: Data safety | Kiểm tra dữ liệu trước/sau thay đổi | Reconciliation report | Không mất/sai dữ liệu ngoài policy |

### 4.3. Kết luận Recreate

Recreate đạt mục tiêu khi downtime đo được nằm trong budget, candidate sẵn sàng trong startup deadline, smoke/business checks pass và rollback rehearsal đạt RTO/RPO. Nếu mục tiêu dịch vụ là không downtime, Recreate chỉ đạt khi có cơ chế phục vụ thay thế/failover trong thời gian dừng pool chính; không được suy luận từ việc deployment thành công.

## 5. Bằng chứng riêng cho Rolling Update

### 5.1. Mục tiêu cần kiểm chứng

Rolling Update thay từng phần workload. Cần chứng minh:

- Healthy capacity luôn trên mức tối thiểu.
- `maxSurge`/`maxUnavailable` hoặc batch policy đúng như thiết kế.
- Pod/VM mới chỉ nhận traffic sau khi health/readiness pass.
- Hai version cùng tồn tại vẫn tương thích API, schema, cache và message.
- Không có spike lỗi/latency khi thay từng batch.
- Rollback batch hoặc toàn release hoạt động đúng.

### 5.2. Test case đề xuất

| Test | Cách thực hiện | Evidence cần lưu | Pass condition |
| --- | --- | --- | --- |
| RU-01: Capacity | Rút số Pod/VM theo batch đã định dưới peak-like load | Available replicas/healthy targets, utilization | Capacity còn lại đáp ứng demand + headroom |
| RU-02: Readiness gate | Làm candidate startup chậm hoặc readiness fail | Pod conditions/LB target state | Không nhận traffic trước khi Ready |
| RU-03: Mixed version | Chạy v1 và v2 cùng lúc, gửi request/message qua cả hai | Contract results, error/latency theo version | Không có incompatibility critical |
| RU-04: Traffic continuity | Gửi synthetic request liên tục qua từng batch | Failed request intervals, access logs | Downtime/error budget không bị vượt |
| RU-05: Surge/unavailable | Kiểm tra rollout config ở mức capacity giới hạn | Deployment events, replica counts | Không vượt policy đã duyệt |
| RU-06: Batch rollback | Làm một batch fail và kích hoạt pause/rollback | Controller state, revision, recovery time | Dừng batch sau và phục hồi trong RTO |

### 5.3. Kiểm tra rollout Kubernetes

Các lệnh read-only có thể hỗ trợ thu thập evidence:

```bash
kubectl -n production rollout status deployment/orders-api
kubectl -n production rollout history deployment/orders-api
kubectl -n production get deployment,replicaset,pods -l app=orders-api -o wide
kubectl -n production get events --sort-by=.lastTimestamp
kubectl -n production get endpointslice \
  -l kubernetes.io/service-name=orders-api -o yaml
```

Lưu output cùng thời điểm và release ID. Cần kết hợp metrics theo version để xác minh traffic thực sự đã chuyển; số Pod Ready không chứng minh request được phân phối đúng.

### 5.4. Kết luận Rolling Update

Rolling Update đạt mục tiêu khi healthy capacity không xuống dưới threshold, không có khoảng downtime vượt budget, mixed-version test pass, candidate nhận traffic sau readiness và rollback diễn tập đạt RTO. Nếu capacity giảm do dependency shared hoặc batch quá lớn, strategy chưa đạt dù rollout controller báo Complete.

## 6. Bằng chứng riêng cho Blue-Green

### 6.1. Mục tiêu cần kiểm chứng

Blue-Green duy trì hai pool/version, kiểm tra Green rồi chuyển traffic. Cần chứng minh:

- Green có đủ capacity và đã warm-up trước cutover.
- Blue và Green có cấu hình/routing đúng, không nhầm môi trường.
- Smoke, contract và business checks trên Green pass.
- Cutover hoàn tất trong routing objective.
- Blue còn khả năng phục vụ rollback trong rollback window.
- Dữ liệu Green tạo ra không làm Blue lỗi khi quay lại.
- Chi phí giữ hai pool nằm trong budget đã duyệt.

### 6.2. Test case đề xuất

| Test | Cách thực hiện | Evidence cần lưu | Pass condition |
| --- | --- | --- | --- |
| BG-01: Green isolation | Deploy Green, chưa nhận user traffic | Artifact/config identity, health, network check | Green độc lập và không nhận traffic ngoài ý muốn |
| BG-02: Pre-cutover smoke | Gửi synthetic test trực tiếp vào Green | Test report, trace, business result | Luồng critical pass |
| BG-03: Capacity | Tải Green ở mức traffic dự kiến sau cutover | Load test, utilization, dependency metrics | Đủ capacity và headroom |
| BG-04: Cutover | Chuyển routing theo runbook | LB/route events, request distribution | Traffic chuyển trong objective |
| BG-05: Rollback | Chuyển routing về Blue trong rehearsal | Cutback duration, health, data checks | Phục hồi trong RTO, dữ liệu tương thích |
| BG-06: Rollback window | Giữ Blue trong thời gian policy quy định | Cost/health/compatibility evidence | Blue sẵn sàng và cost nằm trong budget |

### 6.3. Kiểm tra routing cutover

Không chỉ xác minh cấu hình load balancer đã đổi. Đo request thực tế theo target/version:

- Tỷ lệ request tới Green trước/sau cutover.
- Request còn đi tới Blue sau thời điểm cutover.
- Sticky session hoặc connection cũ còn tồn tại bao lâu.
- Health target và error/latency ở cả hai pool.
- Tình trạng DNS/cache nếu cutover dựa trên DNS.

Một số client có thể tiếp tục dùng connection cũ hoặc DNS cache trong một khoảng thời gian. Tiêu chí cần xác định rõ “cutover hoàn tất” theo semantics thực tế của hệ thống.

### 6.4. Kết luận Blue-Green

Blue-Green đạt mục tiêu khi Green vượt qua pre-cutover gate, cutover đạt routing objective, service SLO ổn định và Blue còn rollback-ready trong khoảng đã định. Kết luận rollback-ready cần có bằng chứng schema compatibility, health, capacity và routing rehearsal; chỉ giữ VM/Pod Blue chạy không đủ.

## 7. Bằng chứng riêng cho Canary

### 7.1. Mục tiêu cần kiểm chứng

Canary chuyển một phần traffic tới candidate rồi tăng dần. Cần chứng minh:

- Candidate thực sự nhận đúng traffic share/cohort.
- Sample đủ lớn và đại diện cho route/tenant/region cần kiểm tra.
- Error, latency, saturation và business invariant không vượt ngưỡng.
- Stable không bị ảnh hưởng bởi dependency shared.
- Mỗi bước promotion có observation window và quyết định rõ.
- Rollback giảm candidate exposure về mức an toàn trong RTO.

### 7.2. Test case đề xuất

| Test | Cách thực hiện | Evidence cần lưu | Pass condition |
| --- | --- | --- | --- |
| C-01: Traffic split | Gửi traffic và kiểm tra actual distribution | LB/service mesh metrics, access logs | Candidate share trong tolerance |
| C-02: Sample floor | Chờ đủ request/message theo từng route | Request count, window, traffic mix | Đủ mẫu và đại diện |
| C-03: Stable comparison | So sánh Candidate/Stable cùng thời điểm | Error/latency/saturation by version | Regression trong budget |
| C-04: Dependency guardrail | Quan sát DB/cache/queue khi candidate nhận traffic | Dependency metrics | Không gây saturation shared |
| C-05: Business invariant | Tạo giao dịch thử/đối soát aggregate | Duplicate/mismatch/reconciliation | Không có critical violation |
| C-06: Auto pause/rollback | Kích hoạt hard threshold trong test | Analysis/controller events | Dừng tăng traffic và giảm exposure đúng hạn |

### 7.3. Sample floor và observation window

Một Canary stage chỉ được đánh giá khi thỏa cả:

- Minimum duration.
- Minimum request/message sample.
- Telemetry freshness/completeness.
- Route/region/cohort coverage.
- Business-cycle coverage nếu cần.

Thời gian cần để đạt sample floor có thể ước lượng:

\[
T_{samples} = \frac{N_{required}}{R_{candidate}}
\]

Trong đó `N_required` là số mẫu cần thiết và `R_candidate` là tốc độ request hợp lệ candidate thực nhận. Observation window ít nhất bằng giá trị lớn nhất giữa minimum duration và thời gian đạt sample floor, cộng thời gian cần thiết để bao phủ chu kỳ nghiệp vụ. Không tăng traffic chỉ để đạt sample nếu cohort tăng thêm có risk khác.

### 7.4. Phân tích Candidate và Stable

So sánh cùng route, region, client class và time window nếu có thể. Theo dõi:

- Error rate tuyệt đối của candidate.
- Regression tương đối so với Stable.
- p95/p99 latency.
- Request volume và sample count.
- CPU/memory/connection pool/DB query/queue lag.
- Business invariant như duplicate order, payment mismatch và permission violation.

Metric tổng service có thể che lỗi ở candidate vì Stable chiếm phần lớn traffic. Ngược lại, traffic mix khác nhau có thể khiến so sánh thô sai lệch; cần phân tầng hoặc điều chỉnh cách đọc kết quả.

### 7.5. Kết luận Canary

Canary đạt mục tiêu khi traffic share thực tế đúng policy, sample/coverage đủ, candidate không vượt hard threshold hoặc business guardrail, shared dependency còn headroom và rollback được kiểm chứng. Nếu traffic nhỏ nhưng candidate gây lock contention trên database dùng chung, blast radius vẫn có thể lớn; không thể chỉ dựa vào phần trăm traffic để kết luận rủi ro thấp.

## 8. So sánh test coverage giữa bốn chiến lược

| Bằng chứng | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Downtime measurement | Bắt buộc | Bắt buộc | Đo cutover và residual traffic | Đo error/availability theo stage |
| Capacity/headroom | Capacity sau khi dừng pool cũ hoặc failover | Capacity sau mỗi batch | Capacity Green trước cutover và Blue trong rollback window | Candidate + Stable + shared dependency |
| Health/startup | Startup và smoke trước mở traffic | Readiness từng instance/batch | Health Green trước cutover | Health candidate theo cohort |
| Routing | Mở traffic sau startup | Traffic theo endpoint/instance | Cutover Blue → Green | Weighted/cohort split từng stage |
| Mixed-version compatibility | Thường ít overlap nhưng vẫn cần kiểm tra migration | Rất quan trọng | Blue/Green có thể cùng truy cập data | Rất quan trọng trong thời gian overlap |
| Observation | Sau khi version mới nhận traffic | Sau mỗi batch và toàn rollout | Trước/sau cutover | Mỗi traffic stage |
| Rollback | Redeploy/restore version cũ | Rollback batch hoặc toàn rollout | Route về Blue | Weight về Stable/0% |
| Cost evidence | Downtime và recovery cost | Surge/headroom và rollout duration | Dual-pool overlap cost | Candidate capacity + telemetry/on-call |

## 9. Kiểm chứng tương thích dữ liệu và side effect

### 9.1. Database schema

Trong Rolling, Blue-Green và Canary, hai version có thể cùng đọc/ghi database. Test cần chứng minh:

- Code cũ chạy được khi schema được expand.
- Code mới xử lý được dữ liệu cũ và mới.
- Backfill có checkpoint, retry và reconciliation.
- Không xóa cột/field cũ trước khi hết consumer cũ và rollback window.
- Rollback code không khiến dữ liệu mới trở nên unreadable.

Ưu tiên expand-migrate-contract. Migration destructive cần gate riêng và thường tách khỏi release chuyển traffic.

### 9.2. API và event schema

- Contract test cho consumer/client cũ và mới.
- Enum/field mới có default/fallback phù hợp.
- Event replay window vẫn được hỗ trợ.
- Queue message cũ không làm worker mới crash.
- Worker cũ không nhận payload mới mà không hiểu.
- DLQ/replay được thử với đúng consumer version.

### 9.3. Cache, session và file format

Kiểm tra cache key/serialization, session state, token, file output và object metadata. Nếu format mới không tương thích, dùng versioned key, adapter hoặc shared representation trong giai đoạn chuyển tiếp.

### 9.4. Business invariants

Ví dụ invariant:

| Luồng | Invariant | Evidence |
| --- | --- | --- |
| Đơn hàng | Một idempotency key tạo tối đa một đơn | Duplicate count và DB constraint report |
| Thanh toán | Amount/currency/order status khớp provider | Payment reconciliation |
| Tồn kho | Reservation không vượt tồn và không bị rò | Inventory invariant report |
| Phân quyền | Không truy cập chéo tenant | Authorization test/audit |
| Queue | Mỗi message tạo đúng side effect theo contract | Event ID, processed record, DLQ/replay report |

Một invariant critical fail phải dừng rollout ngay theo policy, dù HTTP success rate và latency vẫn tốt.

## 10. Kiểm thử rollback và recovery

### 10.1. Rollback drill phải thực sự chạy

Một tài liệu runbook chưa chứng minh rollback hoạt động. Cần diễn tập trong staging hoặc môi trường phù hợp:

1. Triển khai candidate bằng cùng quy trình production.
2. Tạo một failure có kiểm soát hoặc dùng rollback trigger giả lập.
3. Pause promotion và thực hiện rollback theo runbook.
4. Đo thời gian từ trigger tới service recovery.
5. Kiểm tra health, routing, SLO và business invariant.
6. Đối soát dữ liệu/message/side effect.
7. Ghi lại thao tác thủ công, lỗi automation và thời gian thực tế.

### 10.2. Đo RTO thực tế

\[
T_{recovery} = T_{detect} + T_{decision} + T_{execute} + T_{verify}
\]

Trong đó:

- `T_detect`: thời gian từ khi lỗi bắt đầu tới khi phát hiện.
- `T_decision`: thời gian đánh giá và quyết định.
- `T_execute`: thời gian chuyển traffic/triển khai lại.
- `T_verify`: thời gian xác minh SLO và business result.

Nếu chỉ đo thời gian command rollback mà bỏ qua detect/verify, RTO được báo cáo sẽ thấp hơn thực tế.

### 10.3. Kiểm tra rollback compatibility

Trước rollback, xác minh:

- Artifact cũ có thể chạy với schema hiện tại không?
- Message/event mới có tương thích với consumer cũ không?
- Config/secret contract có thay đổi không?
- Feature flag có thể tắt an toàn không?
- Payment/email/webhook hoặc side effect đã xảy ra chưa?
- Queue/worker có task in-flight hoặc lease không?
- Blue/Stable còn đủ capacity và health không?

Nếu rollback không an toàn, dùng containment và roll-forward/adapter/repair plan. Không rollback binary một cách máy móc.

### 10.4. RPO và reconciliation

Kiểm tra dữ liệu đã commit, event đã publish, request timeout nhưng có thể thành công, và task chưa ack. Reconciliation phải dùng nguồn dữ liệu có thẩm quyền, idempotency key và provider reference. Không suy luận giao dịch thất bại chỉ từ việc client không nhận response.

## 11. Đo traffic shifting và health checks

### 11.1. Desired weight và actual traffic

Nếu Canary cấu hình 10%, cần đo candidate thực nhận bao nhiêu request. LB/service mesh có thể phân phối theo connection, request, endpoint hoặc hash key; traffic share quan sát được có thể lệch desired weight trong cửa sổ ngắn.

Evidence cần:

- Desired weight và timestamp thay đổi.
- Actual request count theo version/target.
- Tỷ lệ trên cùng loại request/cohort.
- Connection/session tồn tại từ trước khi cutover.
- Routing error và fallback behavior.

### 11.2. Health check không phải business check

Health check nên kiểm tra trạng thái kỹ thuật nhẹ, ổn định và có timeout. Business smoke test nên kiểm tra các luồng thực tế với dữ liệu an toàn, không biến health endpoint thành chuỗi thao tác ghi có side effect.

Một bộ kiểm tra có thể gồm:

- Startup/readiness/liveness.
- LB target health và endpoint registration.
- Synthetic read-only request.
- Giao dịch thử trong sandbox hoặc dữ liệu canary được kiểm soát.
- Đối soát aggregate sau test.

### 11.3. Kiểm tra propagation và connection draining

Khi rút Pod/VM khỏi traffic, đo thời gian từ yêu cầu deregister tới khi không còn request mới tới target. Theo dõi active connection, in-flight request, WebSocket/gRPC stream và worker task. Không kết luận traffic đã dừng chỉ vì target state đổi hoặc endpoint biến mất khỏi một API.

## 12. Sample, observation window và độ tin cậy của kết luận

### 12.1. Sample floor

Định nghĩa trước số mẫu tối thiểu cho từng metric/route. Với tỷ lệ lỗi hiếm, sample nhỏ không đủ để kết luận rủi ro thấp. Nếu candidate nhận 2 request/giây và cần 3.600 request, riêng sample floor cần 30 phút.

### 12.2. Độ bất định của error rate

Nếu quan sát 0 lỗi trong một số lượng request hữu hạn, không thể kết luận xác suất lỗi bằng 0. Với quy tắc gần đúng “rule of three”, khi không thấy lỗi trong (n) lần thử độc lập, upper bound 95% cho tỷ lệ lỗi xấp xỉ (3/n). Ví dụ 0 lỗi trong 300 request vẫn tương ứng upper bound gần 1%; 0 lỗi trong 3.000 request gần 0,1%.

Đây là xấp xỉ thống kê, giả định các mẫu độc lập và cùng phân phối. Request thực tế có thể tương quan theo user, host, region hoặc time window; cần thận trọng khi diễn giải.

### 12.3. Observation window cần bao phủ traffic pattern

Chọn window theo:

- Minimum duration.
- Sample floor.
- Route/cohort/region coverage.
- Peak/low traffic nếu có behavior khác nhau.
- Cache/expiry/batch/queue cycle.
- Telemetry freshness và completeness.

Hết timer mà chưa đủ sample/coverage phải Hold. Không đủ telemetry cũng không phải Pass.

### 12.4. Nhiều cửa sổ liên tiếp

Có thể yêu cầu hai hoặc ba cửa sổ liên tiếp pass để giảm flapping, nhưng các rolling window chồng lấn không phải mẫu thống kê độc lập. Hard threshold hoặc critical business event vẫn phải kích hoạt stop ngay.

## 13. Evidence bundle và mẫu kết luận

### 13.1. Thành phần evidence bundle

Một bundle review nên có:

1. Release manifest: service, release ID, commit, digest, config và migration revision.
2. Test plan: mục tiêu, giả thuyết, workload, expected threshold và owner.
3. Pre-deploy test report: unit/integration/contract/security/performance.
4. Health/routing evidence: readiness, LB target, EndpointSlice, traffic weights.
5. Observability snapshot: success/error, p95/p99, saturation, dependency và business metrics.
6. Sample/window report: request count, duration, route/region/cohort coverage.
7. Data compatibility/reconciliation report.
8. Rollback drill: trigger, timestamps, recovery duration, RTO/RPO result.
9. Cost/capacity report: surge, overlap, headroom và observation cost.
10. Decision record: Pass/Warn/Hold/Fail, người quyết định, timestamp và lý do.

### 13.2. Mẫu decision record

```yaml
releaseDecision:
  service: orders-api
  releaseId: rel-2026-11-30-07
  strategy: canary
  artifactDigest: sha256:<verified-digest>
  environment: production
  stage: canary-10-percent
  observation:
    startedAt: "2026-11-30T08:00:00Z"
    endedAt: "2026-11-30T08:15:00Z"
    minDurationMet: true
    requestSamples: 12000
    sampleFloor: 10000
    telemetryFresh: true
  evidence:
    healthChecks: PASS
    trafficDistribution: PASS
    serviceSlo: PASS
    businessInvariants: PASS
    dataCompatibility: PASS
    rollbackDrill: PASS
    capacityHeadroom: PASS
  decision: PROMOTE
  approvedBy: release-owner
  recordedAt: "2026-11-30T08:16:00Z"
```

Đây là schema minh họa. Timestamp, sample và kết quả trong môi trường thật phải lấy từ hệ thống; không sao chép giá trị ví dụ thành evidence production. `PROMOTE` chỉ hợp lệ khi mọi gate bắt buộc đã đạt và approver có thẩm quyền.

### 13.3. Mẫu kết luận có giới hạn rõ

Một kết luận tốt nên nêu:

- Strategy và release identity đã kiểm tra.
- Môi trường, region/cohort và khoảng thời gian.
- Mục tiêu/threshold đã đạt hoặc chưa đạt.
- Sample count và giới hạn coverage.
- Data/rollback evidence.
- Chi phí/capacity quan sát được.
- Quyết định và điều kiện còn mở.

Ví dụ: “Canary 10% của digest X đạt error/latency gate trong 15 phút với 12.000 request tại hai region; business invariant không phát hiện duplicate order. Rollback drill đạt RTO 4 phút. Route export chưa đủ sample nên tiếp tục Hold cho route đó; kết luận này chưa bao phủ export workflow.”

Không kết luận “release an toàn tuyệt đối”. Nêu rõ phạm vi bằng chứng và phần chưa được kiểm chứng.

## 14. Quality gate: Pass, Warn, Hold, Fail và Unknown

| Trạng thái | Điều kiện | Hành động |
| --- | --- | --- |
| `PASS` | Đủ sample/window/coverage; mọi hard và business gate đạt | Có thể promote theo policy |
| `WARN` | Có regression nhỏ trong tolerance hoặc tín hiệu cần theo dõi | Giữ stage hoặc yêu cầu review tùy policy |
| `HOLD` | Thiếu sample, chưa đủ thời gian, chưa qua business cycle hoặc cần thêm evidence | Không tăng traffic; chỉ định owner và thời điểm đánh giá lại |
| `FAIL` | Hard threshold vượt, critical invariant sai, security/capacity event nghiêm trọng | Pause/contain/rollback theo runbook |
| `UNKNOWN` | Telemetry stale, evaluator lỗi, version mapping sai hoặc nguồn dữ liệu không đáng tin | Không promote; khôi phục quan sát và đánh giá lại |

Không gộp nhiều metric thành một score trung bình nếu điều đó cho phép metric tốt bù cho lỗi critical. Một payment mismatch hoặc cross-tenant access có thể phải dừng ngay dù mọi metric latency đều xanh.

## 15. Tình huống kiểm thử và cách kết luận

### Tình huống A — Pod Ready nhưng user request thất bại

Candidate có readiness pass, nhưng request tạo đơn trả 500 do database permission sai.

**Bằng chứng cần:** readiness result, application trace, DB error, business smoke test và config revision.

**Kết luận:** readiness kỹ thuật chưa đủ; business/service gate fail. Giữ candidate ngoài traffic hoặc rollback/forward-fix theo policy.

### Tình huống B — Rolling Update hoàn tất nhưng capacity không đạt

Deployment báo Complete nhưng CPU trên các Pod còn lại tăng cao, p99 vượt SLO.

**Bằng chứng cần:** rollout events, replica availability, CPU/memory, request distribution, p99 và dependency saturation.

**Kết luận:** controller completion không đồng nghĩa readiness mục tiêu; release chưa đạt capacity/SLO gate.

### Tình huống C — Blue-Green cutover thành công nhưng rollback không an toàn

Green đã ghi dữ liệu theo schema mới; Blue vẫn healthy nhưng không đọc được dữ liệu mới.

**Bằng chứng cần:** migration report, schema compatibility test, data samples/reconciliation và rollback rehearsal.

**Kết luận:** Blue còn chạy không chứng minh rollback-ready. Cần adapter/roll-forward hoặc sửa compatibility trước khi tuyên bố rollback an toàn.

### Tình huống D — Canary 5% không đủ sample

Sau 10 phút candidate chỉ nhận 100 request, không có lỗi.

**Bằng chứng cần:** actual traffic share, request count, sample floor, route coverage và telemetry freshness.

**Kết luận:** Hold. Không kết luận tỷ lệ lỗi bằng 0; chờ thêm hoặc dùng test bổ sung có kiểm soát.

### Tình huống E — Canary làm shared database quá tải

Candidate chỉ nhận 5% traffic nhưng query mới làm database lock contention, Stable cũng timeout.

**Bằng chứng cần:** DB lock/query/connection metrics, versioned trace, Stable/Candidate error và routing share.

**Kết luận:** blast radius vượt traffic share; dừng candidate và đưa dependency guardrail vào policy.

### Tình huống F — Rollback command chạy nhưng RTO không đạt

Lệnh rollback hoàn tất trong 30 giây nhưng service mất thêm 8 phút để warm cache và phục hồi queue.

**Bằng chứng cần:** trigger, command duration, readiness, queue age, business recovery và end-to-end timestamps.

**Kết luận:** RTO phải đo tới khi service đạt tiêu chí phục hồi, không dừng ở thời điểm command kết thúc.

### Tình huống G — Telemetry mất trong observation window

Metrics exporter ngừng gửi dữ liệu, dashboard hiển thị error rate bằng 0.

**Bằng chứng cần:** scrape/ingestion freshness, missing series, exporter logs và source-of-truth request logs.

**Kết luận:** Unknown/Hold, không phải Pass. Khôi phục telemetry hoặc dùng nguồn đo độc lập đã được xác minh.

## 16. Runbook kiểm chứng strategy readiness

| Bước | Hành động | Evidence đầu ra |
| --- | --- | --- |
| 1. Define | Ghi SLO, downtime budget, RTO/RPO và business invariant | Readiness acceptance criteria |
| 2. Identify | Pin release ID, artifact digest, config và migration revision | Release manifest |
| 3. Baseline | Thu metrics và workload profile trước rollout | Baseline snapshot |
| 4. Rehearse | Test routing, health, capacity và failure path ở staging | Test reports và event timeline |
| 5. Rollout | Thực hiện strategy theo batch/weight/cutover policy | Controller/LB events và routing metrics |
| 6. Observe | Đạt sample floor, duration, coverage và telemetry freshness | Observation report |
| 7. Verify data | Kiểm tra schema, queue, side effect và business invariant | Compatibility/reconciliation report |
| 8. Recover drill | Thử pause/rollback/roll-forward theo runbook | RTO/RPO evidence |
| 9. Decide | Pass/Warn/Hold/Fail/Unknown theo policy | Signed/recorded decision |
| 10. Close | Lưu bundle và action items | Release evidence archive |

### 16.1. Điều kiện dừng rollout

Dừng tăng traffic hoặc batch khi:

- Availability/downtime vượt budget.
- Error/latency vượt hard threshold.
- Healthy capacity thấp hơn minimum.
- Dependency saturation đe dọa toàn hệ thống.
- Business invariant critical vi phạm.
- Artifact/config identity không xác minh được.
- Telemetry stale hoặc thiếu version mapping.
- Rollback/data compatibility chưa được chứng minh trong khi risk yêu cầu.

### 16.2. Điều kiện đóng kiểm thử

Chỉ đóng test khi evidence bundle đủ, mọi test bắt buộc có trạng thái rõ, các exception có owner/approval, kết luận ghi phạm vi và giới hạn, và release decision có timestamp. Test bị skipped hoặc không có dữ liệu phải được ghi là chưa xác minh.

## 17. Checklist evidence theo strategy

### Recreate

- [ ] Downtime budget và maintenance communication đã được xác định.
- [ ] Baseline và synthetic probe chạy xuyên suốt thời gian dừng.
- [ ] Startup/readiness và smoke test pass trước khi mở traffic.
- [ ] Migration/data compatibility và rollback artifact đã được kiểm tra.
- [ ] RTO/RPO được đo bằng diễn tập thực tế.

### Rolling Update

- [ ] Batch size và minimum healthy capacity được tính theo peak load.
- [ ] `maxSurge`/`maxUnavailable` hoặc batch policy đã được xác minh.
- [ ] Readiness/endpoint routing đúng với từng instance.
- [ ] Mixed-version contract và data compatibility pass.
- [ ] Error/latency/capacity được quan sát sau mỗi batch.
- [ ] Pause/rollback batch hoạt động đúng.

### Blue-Green

- [ ] Green health, smoke, capacity và config được xác minh trước cutover.
- [ ] Traffic distribution thực tế khớp cutover objective.
- [ ] Blue vẫn healthy và đủ capacity trong rollback window.
- [ ] Green data/schema không làm Blue không tương thích.
- [ ] Cutback rehearsal đạt RTO và reconciliation.
- [ ] Dual-pool cost nằm trong budget.

### Canary

- [ ] Actual traffic share/cohort được đo theo version.
- [ ] Sample floor, observation window và coverage đạt.
- [ ] Candidate/Stable được so sánh cùng traffic class.
- [ ] Shared dependency và business invariant có guardrail.
- [ ] Hard stop/auto-pause được thử nghiệm.
- [ ] Rollback giảm exposure trong RTO.

### Chung

- [ ] Release ID/digest/config/migration revision được ghi lại.
- [ ] Test report gắn với đúng artifact cuối cùng.
- [ ] Telemetry fresh và query có thể tái lập.
- [ ] Evidence có timestamp UTC, owner và source.
- [ ] Kết luận có Pass/Warn/Hold/Fail/Unknown và giới hạn rõ.
- [ ] Exception có người phê duyệt và thời hạn xử lý.

## 18. Bài tập thực hành

### Bài tập 1 — Viết acceptance criteria

Một API tạo đơn có SLO success rate 99,9%, p95 dưới 300 ms và không chấp nhận duplicate order. Hãy viết ít nhất năm tiêu chí readiness có thể đo cho một Canary release.

**Gợi ý:** tách success rate/error rate, p95/p99, sample floor/window, actual traffic share, dependency saturation, duplicate-order invariant, telemetry freshness và rollback RTO. Hard business invariant không được bù bởi latency tốt.

### Bài tập 2 — Đánh giá Rolling Update

Deployment báo Complete, tất cả Pod Ready, nhưng 5xx tăng gấp đôi và healthy capacity còn 65% trong lúc peak demand. Hãy xác định evidence còn thiếu và quyết định.

**Gợi ý:** kiểm tra traffic theo version/route, available replicas, CPU/DB saturation, p95/p99 và error budget. Nếu vượt hard threshold hoặc capacity minimum, Fail/Pause; controller Complete không đủ để promote.

### Bài tập 3 — Blue-Green rollback

Green đã nhận 100% traffic. Blue còn chạy nhưng migration đã contract cột mà code Blue cần. Hãy nêu bằng chứng cần có trước khi tuyên bố rollback-ready.

**Gợi ý:** schema compatibility, migration status, data written by Green, adapter/forward-fix plan, cutback rehearsal và reconciliation. Nếu Blue không đọc được schema hiện tại, giữ Blue running không đồng nghĩa rollback an toàn.

### Bài tập 4 — Canary sample floor

Candidate nhận 4 request/giây và cần 2.400 request hợp lệ, minimum observation duration là 8 phút. Tính thời gian tối thiểu theo sample floor và quyết định nếu timer 8 phút đã hết.

**Gợi ý:** 2.400 / 4 = 600 giây = 10 phút. Sau 8 phút chỉ có khoảng 1.920 request; phải Hold tới khi đủ mẫu/coverage hoặc dùng test bổ sung có kiểm soát.

### Bài tập 5 — RTO thực tế

Sau alert, mất 2 phút để phát hiện/đánh giá, 1 phút để quyết định, 40 giây để chuyển traffic về Stable và 4 phút để cache/queue phục hồi. Hãy tính recovery time và so với RTO 6 phút.

**Gợi ý:** tổng khoảng 7 phút 40 giây, vượt RTO 6 phút. Cần tối ưu detection, decision, cache warm-up hoặc queue recovery; không báo rollback hoàn tất ở mốc 40 giây.

## Ghi nhớ

- Readiness phải chứng minh service phục vụ đúng yêu cầu, không chỉ process/Pod ở trạng thái Ready.
- Định nghĩa SLO, downtime budget, capacity, data invariant và RTO/RPO trước khi kiểm thử.
- Bằng chứng cần gắn release ID, immutable digest, config/migration revision, environment và timestamp.
- Recreate cần đo downtime/startup/recovery; Rolling cần đo capacity và mixed-version behavior; Blue-Green cần đo cutover và rollback readiness; Canary cần đo actual exposure, sample và candidate-vs-Stable.
- Health check không thay thế synthetic test hoặc business invariant.
- Sample floor, observation duration, coverage và telemetry freshness cùng quyết định việc đủ bằng chứng.
- Rollback drill phải đo tới khi SLO và business workflow phục hồi, không chỉ đo thời gian command.
- Data/schema/message compatibility quyết định rollback có an toàn hay phải roll-forward.
- Dùng Pass/Warn/Hold/Fail/Unknown; thiếu dữ liệu không được coi là Pass.
- Evidence bundle và decision record giúp reviewer kiểm tra lại kết luận và giới hạn của nó.
