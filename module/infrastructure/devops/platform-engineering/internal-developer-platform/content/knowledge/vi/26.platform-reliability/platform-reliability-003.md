# Thiết lập SLI, SLO và điều kiện cảnh báo cho API và công việc nền tảng

Một developer gửi yêu cầu tạo service mới qua Internal Developer Platform (IDP). API trả HTTP 202 trong 120 ms, nên dashboard API latency vẫn xanh. Nhưng workflow nằm trong queue 18 phút, worker liên tục retry khi gọi cloud provider và database chỉ được tạo sau khi deadline onboarding đã qua. Ở tình huống khác, queue depth tăng gấp đôi nhưng tất cả job vẫn hoàn tất trước deadline vì worker đang xử lý một đợt tải lớn đã dự kiến. Nếu chỉ alert theo queue depth, đội vận hành nhận nhiều cảnh báo không có tác động; nếu chỉ đo API response, nền tảng có thể báo tốt trong khi developer không hoàn thành được công việc.

Để vận hành IDP đáng tin cậy, cần chuyển kỳ vọng của người dùng thành **Service Level Indicators (SLI)**, đặt mục tiêu bằng **Service Level Objectives (SLO)** và xác định điều kiện cảnh báo để người có trách nhiệm hành động đúng lúc. Các chỉ số cần phản ánh cả API đồng bộ lẫn workflow bất đồng bộ, bao gồm thời gian chờ, retry, provider dependency, trạng thái cuối và freshness của kết quả.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Các API và công việc nền tảng như service catalog, template rendering, provisioning, policy validation, secret binding, build/deploy, rollback, cleanup và observability onboarding trực tiếp quyết định developer có hoàn thành công việc hay không. Bài học này hướng dẫn xác định SLI/SLO, mẫu số, latency, error budget, alerting theo burn rate, queue và deadline, PromQL minh họa, dashboard, runbook và kiểm thử.

Các con số, metric names, YAML và truy vấn trong bài là **ví dụ thiết kế**, không phải cam kết hoặc ngưỡng production mặc định. Hãy chọn mục tiêu dựa trên baseline, user expectation, workload profile, dependency contract, criticality và chi phí vận hành.

## 1. SLI, SLO, SLA và alert là bốn khái niệm khác nhau

| Khái niệm | Ý nghĩa | Ví dụ trong IDP |
|---|---|---|
| **SLI** | Chỉ số đo một khía cạnh chất lượng dịch vụ | Tỷ lệ request tạo service hoàn tất đúng deadline |
| **SLO** | Mục tiêu cần đạt cho SLI trong cửa sổ thời gian | 99% provisioning journeys hoàn tất trong 15 phút |
| **SLA** | Cam kết dịch vụ với bên sử dụng, có thể kèm hệ quả khi vi phạm | Cam kết hỗ trợ hoặc service credit theo hợp đồng nội bộ |
| **Alert** | Thông báo cần người hoặc hệ thống hành động | Burn rate provisioning SLO tăng nhanh |

SLI là phép đo, SLO là mục tiêu, SLA là cam kết có tính quản trị/hợp đồng, còn alert là cơ chế phát hiện và điều phối hành động. Một alert không tự tạo ra SLO; một dashboard có metric cũng không có nghĩa là dịch vụ đã có mục tiêu reliability.

### 1.1. SLI phải đo điều người dùng nhận được

Một SLI tốt:
- Gắn với hành trình hoặc outcome có ý nghĩa.
- Có định nghĩa numerator, denominator và eligibility.
- Có unit, time window và nguồn dữ liệu.
- Có semantics khi thiếu dữ liệu hoặc query lỗi.
- Có owner và cách kiểm chứng.
- Có thể dẫn tới quyết định cải thiện.

Không chọn metric chỉ vì backend dễ thu thập. CPU, memory, pod count và queue depth rất hữu ích để chẩn đoán, nhưng thường là **leading indicators hoặc diagnostic signals**, không phải thước đo duy nhất cho chất lượng người dùng.

### 1.2. Một SLO cần có owner và hành động

SLO phải có một owner chịu trách nhiệm xem xét, giải thích và cải thiện. Nếu SLO vi phạm nhưng không có ai nhận alert, runbook hoặc quyền thay đổi, nó chỉ là con số báo cáo.

## 2. Bắt đầu từ API và workflow mà developer sử dụng

IDP thường có hai kiểu tương tác chính.

**API đồng bộ**
- Login/session exchange.
- Tìm kiếm service catalog hoặc template.
- Validate request và policy.
- Đăng ký metadata.
- Đọc workflow status.
- Query observability metadata.

**Workflow bất đồng bộ**
- Tạo repository và bootstrap pipeline.
- Provision database, queue, bucket hoặc namespace.
- Build, deploy, promote và rollback.
- Bind secrets/certificates.
- Reconcile resource với service catalog.
- Tạo preview environment và cleanup.
- Chạy scheduled maintenance hoặc policy scan.

| Loại tương tác | Phản hồi đầu tiên | Outcome thực sự |
|---|---|---|
| Catalog search | Kết quả trả về | Kết quả đúng scope, đủ mới và có thể dùng |
| Create service | API accepted | Repository, catalog, pipeline và quyền đã sẵn sàng |
| Provision database | Request ID/202 | Database Ready, credentials được bind và kết nối thành công |
| Deploy | Workflow accepted | Desired version được rollout và smoke test pass |
| Rollback | Action accepted | Version an toàn phục vụ traffic và SLI phục hồi |
| Cleanup preview | Delete accepted | Tài nguyên đã được thu hồi và catalog reconciled |

**HTTP 202 không phải workflow success.** API acceptance và terminal completion cần SLI riêng để không che thời gian chờ phía sau.

## 3. Thiết kế SLI cho API đồng bộ

API SLI thường tập trung vào availability và latency, nhưng cần xác định request nào thuộc phạm vi đo.

### 3.1. Availability SLI

Một cách định nghĩa:

\[
\text{API availability SLI} =
\frac{\text{Eligible requests trả kết quả tốt}}
{\text{Tổng eligible requests}}
\]

Good/bad cần được định nghĩa theo contract:
- Response đúng semantics và status thuộc nhóm thành công.
- Request không bị lỗi nội bộ hoặc dependency ngoài kiểm soát.
- API trả kết quả trong giới hạn latency nếu SLI là composite.
- Response body/schema hợp lệ khi đó là một phần của contract.

Không mặc định coi mọi HTTP 2xx là good. Một API trả 200 với payload lỗi, trạng thái stale hoặc thiếu trường bắt buộc có thể không đạt outcome.

### 3.2. Phân loại status code

| Kết quả | Xử lý SLI gợi ý | Ghi chú |
|---|---|---|
| 2xx và response hợp lệ | Good | Nếu contract của endpoint xác nhận outcome |
| 3xx | Theo contract | Redirect có thể hợp lệ hoặc là lỗi cấu hình |
| 4xx do input không hợp lệ | Thường loại khỏi platform availability | Theo dõi riêng validation/user error |
| 401/403 do quyền thực sự không có | Policy outcome riêng | Không nhất thiết là platform failure |
| 401/403 do identity/policy integration lỗi | Bad | Người dùng hợp lệ bị chặn |
| 404 do resource không tồn tại đúng nghĩa | Theo contract | Có thể là kết quả nghiệp vụ bình thường |
| 409 do conflict/idempotency | Theo contract | Conflict có thể cần xử lý client |
| 429 do quota công bố rõ | Theo contract và quota SLI | Không được giấu throttling do capacity thiếu |
| 5xx | Bad | Server hoặc dependency failure |
| Timeout/connection reset | Bad | Dù không có HTTP status |
| Response sai schema hoặc sai scope | Bad | Lỗi correctness/security |
| Query không có dữ liệu kỳ vọng | UNKNOWN/MISSING | Không tự đổi thành good |

Không loại mọi 4xx/429 một cách tự động. Ví dụ, 403 vì actor không có quyền là policy outcome hợp lệ; 403 vì role mapping bị hỏng là platform failure. 429 do quota đã công bố có thể là expected policy outcome, nhưng nếu nền tảng throttling vượt quota hoặc không đúng contract thì đó là lỗi dịch vụ. Hãy có reason taxonomy để phân biệt.

### 3.3. Latency SLI

Latency có thể đo tỷ lệ request hoàn tất trong threshold:

\[
\text{Latency SLI} =
\frac{\text{Eligible requests hoàn tất trong } T}
{\text{Tổng eligible requests}}
\]

Ví dụ: 99% request catalog search hoàn tất dưới 500 ms trong rolling 30 ngày. Đây là **threshold-based latency SLI**. Nó khác với p95 latency, dù có thể dùng histogram để tính cả hai.

Một request timeout cần được tính là bad theo semantics, không biến mất khỏi histogram chỉ vì server không ghi duration cuối. Có thể ghi timeout outcome riêng và dùng request-start/timeout instrumentation.

### 3.4. Composite good event

Với một số API, good event cần đồng thời đáp ứng:
- Response đúng.
- Latency dưới threshold.
- Data scope đúng.
- Data freshness đạt yêu cầu.

Ví dụ dashboard status API trả nhanh nhưng trả trạng thái cache cũ hơn giới hạn đã công bố thì không nên tính good cho SLI của status freshness. Có thể tách SLI latency và correctness/freshness để phân tích nguyên nhân rõ hơn.

## 4. Chọn latency percentile và histogram

Latency thường có phân phối lệch. Average có thể đẹp trong khi một nhóm request bị chậm rất lâu.

| Thống kê | Ý nghĩa | Dùng khi |
|---|---|---|
| **p50** | Median, một nửa request nhanh hơn | Trải nghiệm điển hình |
| **p90** | 90% request nhanh hơn | Theo dõi nhóm chậm |
| **p95** | 95% request nhanh hơn | Dashboard/SLO tail phổ biến |
| **p99** | 99% request nhanh hơn | Endpoint critical, tail latency |
| **Max** | Request chậm nhất | Điều tra outlier |
| **Mean** | Tổng duration chia số mẫu | Theo dõi xu hướng bổ sung |

### 4.1. Dùng histogram để tổng hợp đúng

Histogram cho phép tổng hợp bucket từ nhiều replicas. Không tính global p95 bằng cách average p95 từng pod. Ví dụ metric:

~~~text
idp_api_request_duration_seconds_bucket{
  service="catalog-api",
  route="/v1/services",
  method="GET",
  le="0.5"
}
~~~

Labels cần bounded: service, normalized route, method, status class, region và workload profile khi hữu ích. Không dùng raw URL, user ID, request ID, trace ID hoặc error text làm labels.

### 4.2. Chọn threshold theo user expectation

Threshold nên dựa trên:
- Tác vụ có tương tác trực tiếp hay chạy nền.
- Thời gian người dùng có thể chờ.
- Dependency latency và network.
- Client timeout/retry behavior.
- Kết quả có thể hiển thị progress hay không.
- Mức độ criticality và chi phí tối ưu.

Không đặt threshold chỉ vì API hiện tại đang đạt. Nếu baseline p95 là 4 giây nhưng developer cần feedback trong 1 giây, mục tiêu cần được cải thiện theo roadmap; nếu endpoint tạo export nặng vốn mất vài phút, cần async workflow thay vì ép threshold vô lý.

## 5. Định nghĩa SLI cho background jobs và workflow

Công việc nền tảng thường có lifecycle dài và nhiều bước. SLI cần đo logical job/journey, không chỉ lần chạy worker.

### 5.1. Job completion SLI

Một định nghĩa cơ bản:

\[
\text{Job completion SLI} =
\frac{\text{Eligible logical jobs đạt terminal success}}
{\text{Eligible logical jobs đã đến hạn đánh giá}}
\]

Một job chỉ là good khi outcome cuối được xác minh. Với provisioning database, success có thể yêu cầu:
- Provider resource ở trạng thái Ready.
- Network/policy binding hợp lệ.
- Secret/credential được phân phối đúng.
- Service catalog đã đồng bộ.
- Smoke test kết nối thành công.

### 5.2. Completion within deadline SLI

Với workflow có deadline \(D\):

\[
\text{On-time completion SLI} =
\frac{\text{Eligible jobs hoàn tất trước deadline}}
{\text{Eligible jobs đã đủ điều kiện đánh giá}}
\]

Nếu job chưa tới deadline, chưa được coi là good chỉ vì chưa thất bại. Nếu deadline đã qua và job còn Pending, đó là bad/late theo contract. Đây là lý do cần cohort evaluator hoặc job lifecycle store.

### 5.3. Các trạng thái cần phân biệt

| State | Ý nghĩa | SLI treatment gợi ý |
|---|---|---|
| ACCEPTED | Request hợp lệ đã được tiếp nhận | Chưa phải completion |
| QUEUED | Đang chờ worker/dependency | Theo dõi queue age |
| RUNNING | Đang thực thi | Theo dõi elapsed/step duration |
| WAITING_APPROVAL | Chờ người có quyền | Đo riêng approval wait |
| SUCCEEDED | Outcome cuối đã xác minh | Good nếu trước deadline |
| FAILED | Lỗi terminal | Bad |
| TIMED_OUT | Quá deadline | Bad |
| CANCELLED | Người dùng hủy hợp lệ | Exclude theo rule |
| REJECTED | Policy từ chối | Policy outcome; phân loại reason |
| NEEDS_ATTENTION | Partial success hoặc cleanup/reconcile chưa xong | Không tính good |
| UNKNOWN | Không đủ dữ liệu để xác định | SLI evaluator degraded |

Không để workflow ở Pending vô hạn. Cần timeout, terminal state hoặc escalation.

## 6. Tách API acceptance, queue wait, execution và time-to-ready

Với async workflow, cần đo cả trải nghiệm đầu-cuối lẫn từng thành phần.

| Metric | Điểm bắt đầu | Điểm kết thúc | Ý nghĩa |
|---|---|---|---|
| API acceptance latency | Request tới gateway | API trả accepted/rejected | API responsiveness |
| Queue wait | Job được enqueue | Worker claim | Backlog/scheduling |
| Execution duration | Worker bắt đầu | Provider step hoàn tất | Thời gian xử lý |
| Approval wait | Approval được yêu cầu | Quyết định được ghi nhận | Human dependency |
| Provider duration | Provider call bắt đầu | Provider operation kết thúc | External integration |
| Reconciliation duration | Provider báo thành công | Catalog/state được xác minh | Eventual consistency |
| Time-to-ready | User submit | Resource dùng được | User outcome |
| Oldest pending age | Workflow còn pending | Thời điểm hiện tại | Nguy cơ deadline breach |

Ví dụ:

~~~text
Request accepted       09:00:00
Queue enqueued         09:00:00.200
Worker claimed         09:00:18
Provider ready         09:04:10
Secret binding ready   09:04:25
Catalog reconciled     09:04:38
Smoke test passed      09:04:48

API acceptance:        200 ms
Queue wait:            17.8 s
Provider execution:    3m52s
Post-provision checks: 38 s
Time-to-ready:         4m48s
~~~

API có thể đạt p95 300 ms trong khi time-to-ready là gần 5 phút. Nếu chỉ báo API latency, trải nghiệm provisioning bị che khuất.

## 7. Queue depth, queue age và backlog

Queue depth là số lượng job đang chờ; nó không nói trực tiếp người dùng phải chờ bao lâu. Một queue có 1.000 job có thể vẫn ổn nếu worker xử lý nhanh; queue 20 job có thể nghiêm trọng nếu job đầu tiên đã chờ 40 phút và deadline là 15 phút.

Theo dõi ít nhất:
- Queue depth theo job type/priority.
- Oldest queued age.
- p50/p95 queue wait.
- Arrival rate và completion/service rate.
- In-flight jobs.
- Retry count và retry age.
- Dead-letter count.
- Jobs approaching deadline.
- Worker concurrency/capacity.
- Provider throttling/error rate.

### 7.1. Backlog growth

Nếu arrival rate \(\lambda\) lớn hơn service rate \(\mu\) trong thời gian đủ dài, backlog tăng. Một biểu diễn đơn giản:

\[
\Delta Q \approx (\lambda - \mu) \times \Delta t
\]

Đây là xấp xỉ khi không xét priority, retry, cancellation và nhiều worker class. Nếu queue tăng nhưng oldest age vẫn thấp, có thể là burst ngắn; nếu oldest age tăng liên tục, workflow đang mất khả năng bắt kịp.

### 7.2. Queue alerts cần dựa trên deadline

Alert khi:
- Oldest age vượt warning/hard threshold.
- Dự báo jobs sẽ trễ deadline.
- Completion rate thấp hơn arrival rate kéo dài.
- Queue growth đi cùng worker saturation/provider errors.
- Dead-letter hoặc retry exhaustion tăng.
- Một priority class bị starvation.

Không page chỉ vì queue depth vượt một số cố định mà không xem workload profile, service rate và deadline.

## 8. SLI cho scheduled jobs và data freshness

Một số công việc nền tảng chạy theo lịch: policy scan, certificate inventory, cleanup, reconciliation, cost report hoặc catalog sync. Chúng cần SLI theo **lịch dự kiến và deadline**, không theo heartbeat liên tục.

### 8.1. On-time run SLI

\[
\text{On-time run SLI} =
\frac{\text{Scheduled runs hoàn tất đúng deadline}}
{\text{Scheduled runs đủ điều kiện đánh giá}}
\]

Cần định nghĩa:
- Lịch và timezone.
- Deadline và grace period.
- Run bị suspend/cancel hợp lệ.
- Retry có cùng logical run ID hay không.
- Output freshness/completeness.
- Source partitions/tenants dự kiến.

### 8.2. Freshness SLI

Với output cần mới trước thời điểm \(T\):

\[
\text{Data freshness SLI} =
\frac{\text{Cửa sổ có latest valid output age} \leq T}
{\text{Tổng cửa sổ được kỳ vọng}}
\]

Một job exit 0 nhưng output không cập nhật hoặc thiếu partition vẫn có thể là bad. Cần đối chiếu timestamp, watermark, expected inputs và output manifest.

### 8.3. Ví dụ job schedule contract

~~~yaml
scheduledJob:
  id: nightly-catalog-reconciliation
  schedule: "0 2 * * *"
  timezone: UTC
  expectedCompletionBy: "04:00"
  gracePeriodMinutes: 15
  requiredSignals:
    - run-start
    - run-complete
    - output-freshness
    - expected-tenant-coverage
  terminalSuccessRequires:
    - all-required-partitions-reconciled
    - catalog-drift-within-policy
~~~

Đây là pseudo-schema. Lịch thực cần xét timezone, daylight saving, maintenance windows và lịch chạy có thể thay đổi.

## 9. Chọn denominator và eligibility công bằng

Một SLI sai denominator có thể tạo cảm giác reliability giả.

### 9.1. Quy tắc chung

- Mỗi logical request/job được tính một lần.
- Retry attempts là diagnostic metrics, không tạo thêm good journey.
- Request chưa đủ deadline không được tính good sớm.
- Request đã quá deadline mà còn pending phải được tính bad/late.
- User cancellation được exclude nếu policy định nghĩa rõ và không bị dùng để che lỗi.
- Policy rejection đúng được theo dõi riêng.
- Platform misconfiguration, identity outage hoặc policy engine error làm user hợp lệ bị chặn cần tính vào trải nghiệm.
- Không loại provider failure nếu provider nằm trong dependency mà IDP cam kết cung cấp.
- Không gộp staging, production và preview nếu objective khác nhau.

### 9.2. Reason taxonomy

| Reason | Ví dụ | Phân loại |
|---|---|---|
| INVALID_INPUT | Thiếu field bắt buộc | Client/input outcome |
| POLICY_DENIED | Actor không có quyền theo policy | Policy outcome |
| POLICY_ENGINE_UNAVAILABLE | Không thể quyết định do engine outage | Platform bad |
| QUOTA_EXCEEDED | Quota đã công bố bị vượt | Policy/capacity theo contract |
| PROVIDER_RATE_LIMITED | Cloud/Git API trả 429 | Dependency failure nếu thuộc cam kết |
| WORKER_TIMEOUT | Job vượt deadline | Bad |
| USER_CANCELLED | Người dùng hủy trước khi thực thi | Excluded theo rule |
| CATALOG_RECONCILE_FAILED | Resource tạo xong nhưng catalog sai | Bad/needs attention |
| UNKNOWN | Không có terminal evidence | Evaluator/data-quality issue |

Không để reason code là free-form label; dùng enum hữu hạn, có owner và version.

## 10. SLO window, target và error budget

SLO cần có:
- SLI definition/version.
- Target.
- Rolling hoặc calendar window.
- Eligible population.
- Exclusions.
- Data source và freshness requirement.
- Owner.

Ví dụ SLO availability 99,9% trong 30 ngày:
- Allowed bad fraction = \(1 - 0.999 = 0.001\), tức 0,1%.
- Nếu có 1.000.000 eligible requests, error budget tương ứng 1.000 bad requests.
- Nếu observed bad events là 2.000, objective đã vượt budget.

\[
\text{Error budget} = (1 - \text{SLO target}) \times \text{eligible events}
\]

Với SLO 99% cho workflow completion, allowed bad fraction là 1%; cần tính theo đúng target của journey.

### 10.1. Rolling window hay calendar window?

| Window | Ưu điểm | Lưu ý |
|---|---|---|
| Rolling 7/28/30 ngày | Phản ánh reliability gần đây liên tục | Cần query/evaluator chính xác |
| Calendar month | Dễ báo cáo theo kỳ | Đầu tháng reset có thể che xu hướng |
| Business hours | Phù hợp support workflow có giờ hoạt động | Cần timezone/lịch rõ |
| Per-run/per-release | Hợp với batch/deployment | Không thay thế long-term trend |

Không chọn window chỉ để làm dashboard dễ đọc. Hãy chọn theo tác động và cách ra quyết định.

### 10.2. Không đặt target 100% một cách tùy tiện

100% thường không thực tế với hệ thống phụ thuộc nhiều provider và network. Target quá cao có thể tạo chi phí lớn; target quá thấp có thể khiến người dùng chịu outage kéo dài. Dùng baseline và user impact để thương lượng mục tiêu.

## 11. SLO latency khác với p95 dashboard

Một dashboard hiển thị p95 400 ms không đồng nghĩa 95% request đạt SLO nếu:
- Threshold SLO là 300 ms.
- Một số request timeout không được ghi duration.
- Denominator khác nhau.
- Query chỉ tính successful requests.
- Dashboard gộp các route có objective khác nhau.

Có thể định nghĩa latency SLI theo tỷ lệ request dưới threshold và hiển thị p95/p99 như diagnostic percentile. Cả hai nên có semantics nhất quán.

### 11.1. Multi-window latency

Một API có thể có p95 tăng trong 5 phút nhưng SLO rolling vẫn còn nhiều budget. Không cần page mọi spike ngắn. Dùng symptom alert cho user-impact kéo dài hoặc SLO burn, kết hợp diagnostic alert cho saturation/dependency.

### 11.2. Tail latency và failed requests

Đừng chỉ tính latency của successful requests. Nếu request chậm bị timeout trước khi histogram observe, hệ thống có thể trông nhanh giả. Hãy:
- Ghi timeout/error duration.
- Theo dõi request count và timeout count riêng.
- Đo completion within deadline.
- Hiển thị latency theo outcome.
- Kiểm tra instrumentation khi server process bị kill.

## 12. Error budget và burn rate

Burn rate cho biết tốc độ tiêu thụ error budget so với tốc độ cho phép.

\[
\text{Burn rate} =
\frac{\text{Observed bad-event ratio}}
{1 - \text{SLO target}}
\]

Nếu target 99,9%, bad ratio hiện tại 1,44%, burn rate là 14,4 lần tốc độ cho phép. Nếu tốc độ đó kéo dài, budget sẽ cạn rất nhanh.

### 12.1. Vì sao dùng nhiều cửa sổ?

Một cửa sổ ngắn phản ứng nhanh nhưng dễ nhiễu. Một cửa sổ dài ổn định hơn nhưng phát hiện chậm. Kết hợp short window và long window giúp chỉ page khi:
- Tốc độ tiêu thụ budget đáng kể.
- Tác động kéo dài đủ lâu.
- Cửa sổ dài xác nhận đây không chỉ là spike rất ngắn.

### 12.2. Ví dụ burn-rate bands

| Mức | Burn rate minh họa | Phản ứng |
|---|---:|---|
| Fast burn | 14,4x | Page, điều tra ngay |
| High burn | 6x | Page hoặc urgent escalation tùy tier |
| Moderate burn | 3x | Ticket/working-hours alert |
| Slow burn | 1x kéo dài | Review trend và capacity |
| Healthy | Dưới 1x | Theo dõi định kỳ |

Các giá trị là ví dụ cho một số window/SLO patterns, không phải ngưỡng universal. Hãy tính theo error budget, cửa sổ và thời gian phản ứng mà tổ chức cần.

## 13. Thiết kế điều kiện cảnh báo cho API

Một alert API tốt thường kết hợp symptom và diagnostic signals.

### 13.1. Symptom alerts

- Availability SLI burn vượt ngưỡng.
- Latency SLI burn kéo dài.
- p95/p99 vượt objective trong khi traffic đủ mẫu.
- Tỷ lệ timeout hoặc 5xx tăng.
- Một critical route không có dữ liệu trong khi traffic/synthetic expected.
- Response correctness/schema failure tăng.

### 13.2. Diagnostic alerts

- CPU/memory saturation.
- Connection pool exhaustion.
- Thread/worker pool queue.
- Database/provider latency.
- Dependency timeout.
- Rate limit/throttling.
- Pod restart/unschedulable.
- Network/DNS/TLS errors.

Diagnostic alert giúp tìm nguyên nhân; symptom alert xác định người dùng đang bị ảnh hưởng. Không page mọi diagnostic alert nếu chưa có tác động hoặc nguy cơ sắp xảy ra.

### 13.3. Ví dụ PromQL: API error ratio

Giả sử metric đếm request theo normalized route và status class:

~~~promql
sum(rate(idp_api_requests_total{
  service="catalog-api",
  environment="production",
  outcome="bad"
}[5m]))
/
clamp_min(
  sum(rate(idp_api_requests_total{
    service="catalog-api",
    environment="production"
  }[5m])),
  0.000001
)
~~~

Đây là tỷ lệ bad requests trong cửa sổ 5 phút. Outcome phải được gán theo contract, không chỉ dựa vào status code. Nếu không có traffic, kết quả fallback không được diễn giải là 0% lỗi; cần kiểm tra sample count/expected traffic và synthetic state riêng.

### 13.4. Ví dụ PromQL: p95 latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(idp_api_request_duration_seconds_bucket{
      service="catalog-api",
      environment="production"
    }[5m])
  )
)
~~~

Query cần histogram có bucket phù hợp và đủ mẫu. Với traffic thấp, p95 không ổn định; hiển thị request count và dùng synthetic/canary hoặc window dài hơn.

## 14. Điều kiện cảnh báo cho background jobs

Một job có thể không phát request liên tục. Alert phải dựa trên schedule, deadline và queue behavior.

### 14.1. Các signal quan trọng

| Signal | Ý nghĩa | Alert condition gợi ý |
|---|---|---|
| Queue oldest age | Job cũ nhất đang chờ | Vượt warning/hard deadline |
| Queue growth | Backlog đang tăng | Arrival rate cao hơn completion rate kéo dài |
| Completion ratio | Job đạt terminal success | SLO burn vượt ngưỡng |
| Job duration | Thời gian thực thi | p95/p99 tăng so với objective |
| Retry exhaustion | Không còn retry | Tăng theo job type |
| Dead-letter count | Job không thể tiếp tục | Có job critical hoặc tăng bất thường |
| Scheduled run freshness | Run/output mới nhất | Quá deadline/grace period |
| Reconciliation lag | Provider và catalog lệch nhau | Vượt consistency window |
| In-flight age | Job đang chạy quá lâu | Vượt max execution time |
| Worker availability | Có worker nhận job | Không có worker khi queue expected |

### 14.2. Queue depth không phải page condition độc lập

Ví dụ:
- Queue depth 2.000 trong đợt import đã lên lịch, oldest age 20 giây, completion rate cao: có thể chỉ cần theo dõi.
- Queue depth 50 nhưng oldest age 25 phút, deadline 10 phút: có thể là outage nghiêm trọng.
- Queue depth bằng 0 nhưng producer không gửi job trong khi expected traffic cao: có thể là upstream failure.

Alert phải xem queue age, arrival/completion rate, job deadline và workload schedule.

### 14.3. PromQL: oldest queued age

Giả sử exporter phát gauge tuổi job cũ nhất:

~~~promql
max by (queue, job_type, environment) (
  idp_queue_oldest_message_age_seconds{
    environment="production"
  }
)
~~~

Không dùng label job ID hoặc tenant ID tùy ý. Nếu cần tìm một job cụ thể, dùng workflow UI/logs có authorization.

### 14.4. PromQL: completion ratio

Giả sử evaluator chỉ ghi những logical jobs đã đủ điều kiện đánh giá:

~~~promql
sum(increase(idp_jobs_evaluated_total{
  job_type="provision-database",
  environment="production",
  outcome="good"
}[30d]))
/
clamp_min(
  sum(increase(idp_jobs_evaluated_total{
    job_type="provision-database",
    environment="production"
  }[30d])),
  1
)
~~~

Metric evaluator phải tính mỗi logical job một lần, bao gồm job quá deadline còn pending như bad. Không dùng completed_total chia started_total trong cùng cửa sổ nếu nhiều job chưa đủ deadline; điều đó tạo cohort bias.

## 15. Alerting cho scheduled jobs và freshness

Với nightly job, không có sample trước giờ chạy không phải incident. Alert nên dùng scheduler registry làm nguồn kỳ vọng.

Ví dụ:
- Run dự kiến lúc 02:00 UTC.
- Deadline 04:00 UTC.
- Grace period 15 phút.
- Sau 04:15 không có terminal success: phát alert late/missing.
- Có run complete nhưng output watermark cũ hoặc thiếu partition: phát alert data freshness/completeness.

Không dựa duy nhất vào heartbeat bên trong process; nếu process không khởi động thì heartbeat cũng không tồn tại. Scheduler hoặc control-plane registry phải cung cấp expected run độc lập.

### 15.1. Phân biệt run failure và output failure

| Tình huống | Run state | Data state |
|---|---|---|
| Job không khởi chạy | Missing run | Stale/missing output |
| Job chạy và exit non-zero | Failed | Output có thể không cập nhật |
| Job exit 0, thiếu partition | Succeeded process | Incomplete output |
| Job exit 0, output timestamp cũ | Succeeded process | Stale data |
| Job hoàn tất đúng hạn, output hợp lệ | Success | Fresh/complete |
| Job hoàn tất muộn nhưng output đúng | Late | Fresh now, timeliness SLI bad |

Đo cả execution reliability và output quality.

## 16. Alert policy: page, ticket, warning và informational

Không phải mọi vi phạm SLO đều cần page ngay.

| Mức | Khi dùng | Kênh/hành động |
|---|---|---|
| **Page** | User impact lớn, fast budget burn, critical workflow mất khả năng phục hồi | On-call ngay |
| **Urgent ticket** | Burn cao nhưng có workaround hoặc chưa tới mức page | Ticket có deadline xử lý |
| **Warning** | Diagnostic trend hoặc approaching threshold | Dashboard/chat notification theo policy |
| **Informational** | Expected maintenance, job skipped hợp lệ, policy rejection bình thường | Event/audit, không đánh thức on-call |
| **Unknown/degraded** | Evaluator/query/telemetry không đủ bằng chứng | Route tới owner của monitoring path |

Một page cần có:
- Service/journey và environment.
- SLI/SLO và burn rate.
- Sample count, window và freshness.
- Impact/affected cohort.
- Current owner/on-call.
- Runbook và safe first actions.
- Links có scope tới dashboard/logs/traces.
- Thông tin dependency/related alerts.

## 17. Multi-window, multi-burn-rate alerting

Một mô hình tham khảo cho SLO rolling 30 ngày có thể dùng hai cửa sổ cho mỗi burn-rate threshold.

| Pattern minh họa | Long window | Short window | Mục đích |
|---|---|---|---|
| Fast burn | 1 giờ | 5 phút | Phát hiện budget bị tiêu thụ rất nhanh |
| High burn | 6 giờ | 30 phút | Phát hiện outage kéo dài |
| Moderate burn | 1 ngày | 2 giờ | Cảnh báo xu hướng cần xử lý |
| Slow burn | 3 ngày | 6 giờ | Theo dõi tiêu thụ budget dài hạn |

Một alert có thể yêu cầu cả long và short window vượt cùng ngưỡng. Cách này giảm page do spike ngắn. Các cửa sổ và ngưỡng cần tính từ SLO target, window, traffic volume và response expectation.

### 17.1. Đừng copy burn-rate rule mà không kiểm tra traffic

Với traffic thấp, một request lỗi có thể tạo error ratio rất cao nhưng chỉ ảnh hưởng một người. Có thể:
- Dùng minimum event count.
- Kết hợp synthetic checks.
- Dùng absolute failure count cho critical workflows.
- Dùng window dài hơn.
- Phân loại alert theo tier và user impact.

Ngược lại, không bỏ qua service ít traffic nếu mỗi request là critical, ví dụ credential revocation hoặc emergency rollback.

### 17.2. Burn rate không thay thế diagnostic alerts

Burn rate nói budget đang cạn nhanh; nó không cho biết do policy engine, provider hay queue worker. Dùng labels/links và correlated findings để hỗ trợ triage, nhưng không biến mọi nguyên nhân thành một alert khổng lồ.

## 18. Ví dụ SLO contract cho IDP

Một service có thể đăng ký nhiều SLO theo workload profile.

~~~yaml
# Pseudoconfiguration; cần validator và evaluator thực thi.
slos:
  - id: catalog-search-availability
    owner: developer-platform
    sli:
      type: request-success-ratio
      metric: idp_api_requests_total
      goodOutcome: valid-success
      eligiblePopulation: valid-authorized-requests
    target: 99.9
    window: 30d
    alertPolicy: slo-fast-burn-v1

  - id: provision-database-on-time
    owner: resource-provisioning
    sli:
      type: logical-job-completion-within-deadline
      metric: idp_jobs_evaluated_total
      goodOutcome: ready-and-catalog-reconciled
      deadlineSeconds: 900
    target: 99.0
    window: 30d
    alertPolicy: async-workflow-burn-v1

  - id: nightly-catalog-reconciliation
    owner: service-catalog
    sli:
      type: scheduled-run-on-time-and-complete
      deadline: "04:00 UTC"
      gracePeriodMinutes: 15
    target: 99.5
    window: 90d
    alertPolicy: scheduled-job-late-v1
~~~

Schema trên là minh họa. Production definition cần target theo unit/precision rõ, window semantics, eligibility, exclusion, missing-data behavior, source, version và owner. Tránh lưu target dưới dạng string không kiểm tra hoặc dùng một metric cho nhiều semantics.

## 19. Alert rule và routing contract

Một alert rule cần metadata để routing và runbook hoạt động.

~~~yaml
# Alert payload minh họa.
alert:
  id: idp.provision-db.slo-fast-burn
  severity: page
  ownerTeam: team-resource-provisioning
  serviceId: idp-resource-provisioner
  environment: production
  sloRef: slo://idp/provision-database-on-time
  condition:
    burnRateAbove: 14.4
    longWindow: 1h
    shortWindow: 5m
    requireBothWindows: true
    minimumEvaluatedJobs: 20
  annotations:
    summary: Database provisioning SLO is burning fast
    runbook: runbook://idp/provisioning/slo-burn
    action: Check queue age, provider throttling and reconciliation
  routing:
    primary: oncall://resource-provisioning
    fallback: oncall://developer-platform
~~~

Đây là pseudoconfiguration. Alert engine cần validate owner, policy, SLO reference và runbook trước khi enable. Nếu owner resolver thất bại, alert phải đi tới fallback và phát metadata-quality finding.

### 19.1. Routing theo failure domain

- API gateway/authentication → API/identity owner.
- Workflow queue/worker → workflow owner.
- Cloud/Git/Kubernetes provider integration → integration owner.
- Catalog reconciliation → catalog owner.
- SLO evaluator/alert engine → reliability/observability platform.
- Business SLI definition/source → service/domain owner.

Một alert có thể có secondary recipients, nhưng cần một primary owner chịu trách nhiệm điều phối.

## 20. Dashboard cho SLI/SLO

Một dashboard hữu ích nên có:
- Current SLI và target.
- Rolling window và sample count.
- Error budget remaining và burn rate.
- Availability/error ratio.
- Latency histogram, p50/p95/p99.
- Queue depth, oldest age, arrival/completion rate.
- In-flight jobs và deadline breaches.
- Job success/failure/retry/dead-letter.
- Scheduled run status và output freshness.
- Dependency latency/throttling.
- Evaluator/query freshness.
- Owner, on-call và runbook.

### 20.1. Tách overview và diagnostic views

Overview trả lời “developer có đang hoàn thành công việc không?”. Diagnostic view trả lời “bước nào gây lỗi?”. Không nhồi mọi metric vào một trang. Cần drill-down từ SLO → journey → step → dependency → logs/traces có quyền.

### 20.2. Hiển thị no-data đúng ngữ nghĩa

Nếu evaluator không có sample:
- Hiển thị UNKNOWN/NO DATA.
- Ghi last evaluation timestamp.
- Kiểm tra expected workload và traffic.
- Không hiển thị 100% good vì denominator bằng 0.
- Alert riêng nếu evaluator hoặc telemetry path stale.

## 21. Runbook khi SLO hoặc alert vi phạm

Một runbook tốt hướng người trực tới bằng chứng và hành động an toàn.

### 21.1. API SLO burn

1. Xác minh service, route, environment, cohort và sample count.
2. Kiểm tra freshness của metrics/evaluator.
3. Phân loại 4xx, 429, 5xx, timeout và correctness failures.
4. Xem dependency latency/error và deployment markers.
5. Kiểm tra saturation, connection pools và rate limits.
6. Xác định blast radius và user impact.
7. Thực hiện mitigation được phê duyệt: rollback, failover, traffic shaping hoặc disable feature.
8. Xác minh SLI phục hồi qua verification window.
9. Ghi nhận budget impact và follow-up.

### 21.2. Background workflow SLO burn

1. Xem oldest pending age và số job gần deadline.
2. Phân biệt queue wait, execution, approval, provider và reconciliation.
3. Kiểm tra arrival rate, worker capacity và retry storm.
4. Kiểm tra provider throttling/quota.
5. Kiểm tra dead-letter và partial resource state.
6. Dừng retry không an toàn hoặc giảm concurrency nếu provider đang quá tải.
7. Reconcile trước khi replay để tránh resource trùng.
8. Ưu tiên job critical theo policy.
9. Xác minh terminal outcomes và queue age sau recovery.

### 21.3. Không tự động scale chỉ vì queue depth tăng

Nếu provider rate limit là bottleneck, tăng worker concurrency sẽ làm nhiều request 429 hơn và kéo dài recovery. Chọn action dựa trên limiting dependency: scale worker khi worker capacity là bottleneck; giảm concurrency/backoff khi provider throttling; sửa catalog khi reconciliation kẹt.

## 22. Kiểm thử SLI, SLO và alert rules

Alert rule cần được kiểm thử như code. Kiểm tra cả firing, pending, resolve, no-data và owner routing.

| Test case | Dữ liệu/kịch bản | Kết quả mong đợi |
|---|---|---|
| API success baseline | Request hợp lệ trả outcome tốt | Good event |
| API 5xx spike | Server errors tăng | Error SLI bad, burn alert |
| API 4xx invalid input | Input sai | User/input outcome riêng |
| Identity outage | User hợp lệ bị 401/403 | Platform bad |
| Policy deny đúng | Actor không có quyền | Policy outcome, không che bằng generic success |
| API timeout | Request không hoàn tất | Bad/timeout count |
| Latency threshold | Request vượt T | Latency SLI bad |
| No traffic | Không có request nhưng synthetic healthy | No-data/low-traffic, không auto 100% |
| Query/evaluator outage | SLI data không cập nhật | UNKNOWN và monitoring alert |
| Job success | Logical job hoàn tất đúng hạn | Một good outcome |
| Job retry | Nhiều attempt cho một job | Một logical journey |
| Job pending past deadline | Không terminal success | Bad/late |
| User cancellation | Hủy theo rule | Excluded và audit |
| Provider 429 | Dependency throttle | Dependency reason, journey impact |
| Queue depth burst | Depth tăng nhưng age thấp | Không page chỉ từ depth |
| Queue oldest age breach | Job cũ vượt deadline | Workflow alert |
| Scheduled job late | Không hoàn tất sau grace | Late/missing alert |
| Job exit 0, output stale | Process success, data cũ | Freshness SLI bad |
| Duplicate event | Event replay | Dedup, không double-count |
| Owner resolver failure | Catalog thiếu on-call | Fallback routing |
| Burn-rate short spike | Short window vượt, long window không | Không page theo multi-window policy |
| Sustained burn | Cả hai cửa sổ vượt | Alert firing |
| Alert recovery | SLI phục hồi ổn định | Resolve sau verification |
| Low sample count | Một request lỗi trên traffic thấp | Policy xử lý minimum sample/synthetic |
| Histogram aggregation | Nhiều replicas | Global percentile tính từ bucket sum |
| Deadline evaluator drift | Job cohort đánh giá sai thời điểm | Contract test fail |

### 22.1. Unit và rule tests

- Kiểm thử mapping status/reason → good/bad/excluded.
- Kiểm thử eligibility và cohort deadline.
- Kiểm thử retry/idempotency và duplicate event.
- Kiểm thử PromQL/recording rules với fixture.
- Kiểm thử multi-window alert firing/resolve.
- Kiểm thử no-data và evaluator stale.
- Kiểm thử owner routing/fallback/runbook links.

### 22.2. End-to-end fault injection

Trong staging:
- Tạo provider latency và 429.
- Dừng worker trong khi queue nhận job.
- Tạo dead-letter và retry exhaustion.
- Làm catalog reconciliation chậm.
- Làm policy engine timeout.
- Tạo batch trễ qua deadline.
- Gửi duplicate/out-of-order workflow events.
- Dừng SLO evaluator.
- Làm metrics backend stale.
- Phục hồi dependency và xác minh queue drain không tạo retry storm.

Không inject fault production nếu chưa có scope, approval, abort condition và blast-radius control.

## 23. Ownership và governance của SLO

| Hoạt động | Owner chính | Vai trò phối hợp |
|---|---|---|
| Định nghĩa API SLI | API/service owner | Platform reliability |
| Định nghĩa job outcome | Workflow/domain owner | Provider integration |
| Chọn SLO target | Service owner/product stakeholders | Platform/SRE |
| Instrumentation và metric schema | Platform cung cấp chuẩn; service team phát semantics | Observability |
| SLI evaluator/recording rules | Reliability/observability platform | Service owner |
| Alert rule business | Journey/service owner | On-call |
| Alert engine/routing | Observability platform | Catalog owner |
| Runbook | Alert owner | Dependency owner |
| Error budget review | Service owner | Engineering leadership |
| Exception/exclusion approval | SLO governance owner | Security/data owner khi liên quan |
| SLO versioning | SLI owner | Platform tooling |

Platform Team có thể cung cấp framework và validator, nhưng không tự định nghĩa good outcome cho business workflow. Service owner chịu trách nhiệm về semantics, denominator và hành động khi budget burn.

### 23.1. SLO review cadence

- Theo dõi burn và critical alerts liên tục.
- Review SLI/SLO theo chu kỳ vận hành (ví dụ hàng tháng).
- Review sau incident lớn hoặc thay đổi contract.
- Kiểm tra exclusions và data quality.
- So sánh target với baseline và developer feedback.
- Điều chỉnh target có version/effective date, không thay lịch sử âm thầm.

### 23.2. Không dùng SLO như bảng xếp hạng

SLO phục vụ quyết định reliability và trade-off. Một service ít traffic, một batch job và một API công khai có population/impact khác nhau. So sánh phần trăm đơn thuần có thể khuyến khích loại request khó hoặc đặt target thấp. Đánh giá cần có ngữ cảnh và user impact.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ đo API response 202 | Workflow treo vẫn bị tính success | Completion SLI |
| Denominator không định nghĩa | SLI thay đổi theo query | Eligibility contract |
| Retry được tính thành nhiều jobs | Good/bad ratio sai | Logical job ID |
| Job pending không tính bad sau deadline | SLI đẹp giả | Cohort/deadline evaluator |
| Mọi 4xx đều bị loại | Platform auth/config lỗi bị che | Reason taxonomy |
| Mọi 429 đều coi expected | Capacity/rate-limit failure bị che | Quota contract |
| Chỉ dùng average latency | Tail latency bị che | Histogram/percentiles |
| Average p95 của từng pod | Global percentile sai | Aggregate histogram buckets |
| Chỉ alert queue depth | False positive/false negative | Oldest age + rates + deadlines |
| Page mỗi job lỗi | Alert fatigue | SLO burn và systemic impact |
| Chỉ tính successful latency | Timeout/chậm bị loại | Completion and timeout SLI |
| Scheduled job không có heartbeat bị page mọi lúc | Alert ngoài lịch | Schedule-aware expectation |
| SLO evaluator không được monitor | SLI cũ vẫn xanh | Evaluator freshness SLI |
| Empty vector thành 100% | No data giả thành healthy | UNKNOWN/no-data semantics |
| Copy burn rate không xét traffic | Alert nhiễu ở low-volume | Minimum sample/synthetic |
| Exclude provider failure | Che trải nghiệm end-to-end | Journey SLI + attribution |
| Không có owner/runbook | Alert không dẫn tới hành động | Catalog validation |
| Target đổi không version | Báo cáo lịch sử sai | Versioned SLO contract |
| Budget hết nhưng không có policy | Không biết ưu tiên feature/reliability | Error budget policy |
| Alert cause thay symptom | Nhiều cảnh báo nhưng không rõ impact | Symptom + diagnostic layers |

## 25. Checklist phát hành SLI/SLO và alert policy

Trước khi bật SLO cho một API hoặc job nền tảng, hãy xác nhận:

1. **User outcome:** SLI đo kết quả nào mà developer cần?
2. **Scope:** service, route, job type, environment, region và workload profile?
3. **Eligibility:** numerator/denominator, exclusions và policy outcomes?
4. **Correctness:** response/job success có được xác minh theo semantics?
5. **Latency:** API response, queue wait, execution, approval, reconciliation và time-to-ready?
6. **Deadline:** job nào có deadline, grace period và terminal state?
7. **Retries:** logical request, attempt, idempotency và duplicate handling?
8. **Freshness:** event, ingest, evaluator và query data có đủ mới?
9. **Histogram:** bucket phù hợp, sample count và aggregation đúng?
10. **SLO:** target, window, owner, version và error budget?
11. **Alert:** page/ticket/warning, burn rate, multi-window và minimum sample?
12. **No data:** UNKNOWN, NOT_EXPECTED, zero và absent được phân biệt?
13. **Queue:** oldest age, arrival/completion rate, backlog và worker capacity?
14. **Scheduled jobs:** schedule/timezone/deadline và output completeness?
15. **Routing:** primary owner, fallback, runbook và escalation?
16. **Dashboard:** SLI, target, burn, latency, queue, freshness và dependencies?
17. **Testing:** rule tests, fault injection, firing/resolution và no-data?
18. **Governance:** review cadence, exclusions, exception và change history?

### Bài tập thực hành: thiết lập SLO cho service provisioning và catalog API

IDP phục vụ 40 đội phát triển. Các thao tác chính gồm:
- GET service catalog và template search.
- POST tạo service, trả 202 rồi chạy workflow.
- Provision PostgreSQL và message queue.
- Deploy service lên staging/production.
- Cleanup preview environment.
- Nightly catalog reconciliation lúc 02:00 UTC.

Trong một tháng, API catalog có p95 350 ms nhưng một số request timeout. Provisioning API trả 202 trong 100 ms, song 4% jobs chờ quá 15 phút; provider 429 tăng trong hai ngày. Nightly reconciliation exit 0 nhưng một region không cập nhật. Queue depth có lúc tăng 5 lần trong đợt onboarding theo kế hoạch nhưng oldest age vẫn thấp.

Hãy thiết kế:

**A — SLI inventory:** định nghĩa availability/latency cho catalog API, request acceptance, provisioning completion, deploy completion, cleanup và nightly reconciliation.

**B — Eligibility:** phân loại success, 4xx, 403 policy deny, policy outage, 429, timeout, user cancel, retry, duplicate và pending past deadline.

**C — SLO:** chọn target/window, deadline, error budget và owner cho từng critical workflow; giải thích trade-off.

**D — Instrumentation:** đề xuất bounded metrics, histogram buckets, logical job IDs, attempts, queue age, provider latency và output freshness.

**E — PromQL:** viết query cho API error ratio, p95 latency, job completion ratio, oldest queue age và burn rate; xử lý no-data đúng semantics.

**F — Alerting:** thiết kế page/ticket/warning với multi-window burn, minimum sample, queue deadline, provider throttle và scheduled job freshness.

**G — Dashboard/runbook:** thể hiện SLI, SLO, budget, queue, latency, retry, dependency, owner và first actions.

**H — Validation:** lập ít nhất mười lăm test cho API 5xx, 4xx, timeout, low traffic, job retry, pending deadline, duplicate, provider 429, queue burst, scheduled run late, output stale, evaluator outage, burn firing/resolution và owner fallback.

Đầu ra cần có SLI catalog, SLO YAML, metric/event contract, PromQL examples, alert policy, routing matrix, dashboard outline, runbook và test matrix. Đánh giá thành công khi đội nền tảng có thể trả lời **API có phản hồi đúng không, workflow có hoàn tất đúng hạn không, error budget còn bao nhiêu, nguyên nhân nằm ở đâu và ai cần hành động**.

**SLI, SLO và alert chỉ có giá trị khi chúng phản ánh đúng outcome của developer và dẫn tới hành động cụ thể.** Với API, hãy đo response correctness, availability và latency; với công việc nền tảng, hãy đo logical completion, queue wait, deadline, retries và reconciliation. Khi denominator rõ, error budget có owner, burn-rate alert được kiểm thử và no-data được xử lý trung thực, IDP có thể ưu tiên reliability dựa trên bằng chứng thay vì phản ứng với những con số thành phần rời rạc.

