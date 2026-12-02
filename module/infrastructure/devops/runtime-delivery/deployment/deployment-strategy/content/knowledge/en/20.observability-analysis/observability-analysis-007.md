# Thiết kế bảng theo dõi theo giai đoạn triển khai và phạm vi ảnh hưởng

## 1. Mục tiêu của dashboard deployment

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Khi phát hành phiên bản mới, cùng một metric có thể mang ý nghĩa khác nhau tùy giai đoạn và phạm vi traffic.

Ví dụ, tỷ lệ 5xx tổng thể có thể vẫn thấp khi Canary mới nhận 1% request, nhưng toàn bộ request của một tenant quan trọng có thể đang lỗi. Một spike latency ở v2 có thể do code mới, traffic mix khác v1 hoặc dependency dùng chung đang quá tải. Nếu chỉ nhìn dashboard tổng hợp, nhóm khó xác định phiên bản nào lỗi, nhóm nào bị ảnh hưởng và có nên tiếp tục promote hay không.

Dashboard cho deployment cần trả lời bốn câu hỏi:

1. **Đang ở giai đoạn nào?** Deploy, startup, smoke, Canary, mở rộng traffic, cutover hay hậu kiểm?
2. **Phiên bản nào đang nhận traffic?** Tỷ lệ cấu hình và tỷ lệ thực tế của từng version có khớp không?
3. **Ai hoặc thành phần nào bị ảnh hưởng?** Region, cluster, tenant cohort, route, worker, dependency hay dữ liệu nào nằm trong blast radius?
4. **Có đủ bằng chứng để tiếp tục không?** Guardrail, business outcome, telemetry quality và rollback readiness có đạt không?

Một dashboard hữu ích không chỉ hiển thị nhiều biểu đồ. Nó giúp người vận hành ra quyết định đúng ở đúng thời điểm, nhìn được khác biệt giữa các cohort và biết khi nào dữ liệu chưa đủ tin cậy.

Sau bài học, bạn có thể thiết kế dashboard theo giai đoạn rollout, chọn dimensions và metrics, so sánh baseline/control, xác định blast radius, đặt alert và tạo cổng promote/hold/rollback cho Recreate, Rolling Update, Blue-Green, Canary hoặc Ring deployment.

## 2. Nguyên tắc thiết kế

### 2.1. Tách trạng thái release khỏi sức khỏe dịch vụ

Dashboard cần hai góc nhìn liên kết:

- **Release view:** release ID, version, stage, tỷ lệ traffic, thời gian bắt đầu, bước rollout, số replica và quyết định gần nhất.
- **Service health view:** lỗi, latency, throughput, saturation, business outcome và dependency health.

Deployment có thể hoàn tất nhưng service vẫn suy giảm. Ngược lại, một Pod chưa Ready trong lúc rollout có thể là hành vi dự kiến nếu availability và capacity còn đủ. Không suy ra sức khỏe chỉ từ trạng thái rollout của Kubernetes.

### 2.2. So sánh cùng loại traffic

Khi so sánh v1 và v2, cố gắng so sánh cùng route, region, tenant cohort, request class và thời gian. Nếu v2 nhận phần lớn request ghi dữ liệu còn v1 chủ yếu nhận request đọc, latency hoặc error rate tổng có thể không công bằng.

Ghi nhận tỷ lệ traffic thực tế, không chỉ tỷ lệ cấu hình. Tỷ lệ 5% request không đồng nghĩa 5% người dùng hoặc 5% giao dịch. Sticky session, retry, long-lived connection và traffic mix có thể làm phân phối khác dự kiến.

### 2.3. Đặt ngưỡng trước release

Định nghĩa trước SLO, guardrail critical, primary business outcome, mức suy giảm chấp nhận được, minimum sample, cửa sổ quan sát, điều kiện promote/hold/rollback và người có quyền dừng rollout. Không chọn ngưỡng sau khi nhìn thấy kết quả để hợp thức hóa việc promote.

Nếu metric chưa đủ mẫu hoặc telemetry không đáng tin cậy, trạng thái phải là Inconclusive/No data, không tự chuyển thành Healthy.

### 2.4. Mỗi panel phải dẫn tới một hành động

Panel quan trọng nên giúp người xem biết điều gì đang thay đổi, version/cohort nào bị ảnh hưởng, mức độ nghiêm trọng, log/trace/dependency nào cần kiểm tra tiếp và điều kiện nào yêu cầu dừng rollout. Tránh panel chỉ có một đường tổng hợp không thể drill down hoặc biểu đồ không gắn với quyết định release.

## 3. Metadata và dimensions dùng chung

Dashboard chỉ phân tích được theo version và blast radius nếu log, metric, trace và deployment event có metadata nhất quán.

### 3.1. Metadata release tối thiểu

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| service | Dịch vụ được triển khai | checkout-api |
| environment | Môi trường | production |
| release_id | Định danh lần phát hành | checkout-2026-11-30-42 |
| version | Phiên bản/image digest hoặc build | v42 |
| deployment_strategy | Cách rollout | canary, blue-green, rolling, ring |
| rollout_stage | Giai đoạn hiện tại | canary-5-percent |
| region | Vùng triển khai | ap-southeast-1 |
| cluster / namespace | Phạm vi Kubernetes | prod-a / checkout |
| route | API route/operation | POST /checkout |
| tenant_cohort | Nhóm tenant hữu hạn | ring-1, early-access |
| change_id | PR/change/ticket | CHG-12345 |

Tên và giá trị cần thống nhất giữa pipeline, application instrumentation và monitoring backend. Không dùng tag version khác nhau giữa metric và log nếu muốn đối chiếu.

### 3.2. Kiểm soát cardinality

Service, environment, region, cluster, version, route template và rollout stage thường có số lượng giá trị giới hạn, phù hợp làm metric labels nếu được quản lý.

Không đưa các giá trị có cardinality rất cao vào metric labels như request_id, trace_id, synthetic_run_id, user/order/session ID, raw idempotency key, URL chứa path parameter hoặc payload. Các giá trị này phù hợp hơn với log/trace có phân quyền và retention phù hợp. Nếu cần drill down theo tenant, dùng cohort/tier có số lượng giới hạn trong metric; tra tenant cụ thể qua log/trace.

### 3.3. Gắn deployment event vào timeline

Dashboard cần annotation cho thời điểm bắt đầu deploy, kết thúc stage, thay đổi replica/image/config/feature flag, tăng giảm traffic, chuyển ring, migration/backfill, pause/resume/rollback và synthetic smoke test. Event cần timestamp chuẩn hóa, timezone rõ ràng và release ID.

Không có timeline thì khó phân biệt spike tự nhiên với spike bắt đầu ngay sau một thay đổi.

## 4. Nhóm metric cần có

| Nhóm | Metric ví dụ | Câu hỏi |
| --- | --- | --- |
| Traffic | Request rate, throughput, actual traffic share | Phiên bản mới nhận bao nhiêu request thực tế? |
| Errors | 4xx/5xx, timeout, retry, crash, business failure | Loại lỗi nào tăng sau deploy? |
| Latency | p50/p95/p99, duration theo route/step | Người dùng hoặc dependency chậm ở đâu? |
| Saturation | CPU, memory, throttling, connection pool, queue lag | Hệ thống còn capacity không? |
| Availability | Ready replicas, failed probes, uptime, synthetic success | Dịch vụ có sẵn sàng phục vụ? |
| Business | Checkout/payment success, duplicate, refund, conversion | Nghiệp vụ có đúng và hiệu quả? |
| Dependency | DB, cache, queue, identity, payment provider | Thành phần dùng chung nào đang ảnh hưởng? |
| Data quality | Freshness, missing series, sample count, scrape health | Dữ liệu có đủ tin cậy? |
| Rollout control | Desired/current replicas, traffic weight, ring membership | Release đang ở đúng stage và phạm vi? |

### 4.1. Golden signals, RED và USE

Với service xử lý request, bắt đầu bằng latency, traffic, errors và saturation. RED (Rate, Errors, Duration) phù hợp với service request/response. USE (Utilization, Saturation, Errors) hữu ích khi xem tài nguyên và hạ tầng. Đây là khung tổ chức metric, không phải danh sách duy nhất.

### 4.2. Metric nghiệp vụ phải có denominator

Tỷ lệ checkout thành công cần tính trên số checkout đủ điều kiện, không chỉ số request HTTP. Xác định rõ numerator, denominator, event window và quy tắc loại trừ. Nếu v2 có 2 giao dịch và cả hai thành công, tỷ lệ 100% chưa đủ bằng chứng nếu minimum sample chưa đạt.

Không gộp payment authorization, capture, refund và settlement thành một metric tổng vì đây là các bước nghiệp vụ khác nhau.

## 5. Cấu trúc dashboard nhiều lớp

Sắp xếp dashboard theo luồng từ release overview đến quyết định:

- Release overview.
- Stage and traffic control.
- Blast radius và cohort impact.
- Version comparison.
- Service và dependency health.
- Logs, traces và deployment events.
- Quyết định promote, hold, giảm exposure hoặc rollback.

### 5.1. Lớp 1 — Release overview

Hiển thị service, environment, release ID, version, strategy, stage, thời điểm bắt đầu, tỷ lệ traffic cấu hình/thực tế, desired/available replicas, Pod Ready, restart, SLO/error budget, guardrail, synthetic check, quyết định gần nhất và owner. Người trực cần hiểu tình trạng release trong vài giây.

### 5.2. Lớp 2 — Stage and traffic control

Hiển thị timeline stage, weighted routing, ring membership, feature flag và các lần thay đổi cấu hình. Mỗi stage cần trạng thái, thời gian quan sát, sample count, guardrail và điều kiện còn thiếu.

| Stage | Traffic dự kiến | Traffic thực tế | Sample | Guardrail | Quyết định |
| --- | ---: | ---: | ---: | --- | --- |
| Internal | Cohort nội bộ | 100% cohort | 420 request | Healthy | Completed |
| Canary 1% | 1% | 0,9% | 8.200 | Healthy | Completed |
| Canary 5% | 5% | 4,7% | 41.000 | Payment inconclusive | Hold |
| Canary 20% | 20% | — | — | Chưa chạy | Pending |

Số liệu trên chỉ minh họa. Cần phân biệt traffic share theo request với cohort share theo user/tenant.

### 5.3. Lớp 3 — Blast radius and cohort impact

Hiển thị ảnh hưởng theo region, cluster, route, tenant cohort, client version, dependency và loại workload. Cần cho thấy tổng số affected request/user/tenant nếu có nguồn dữ liệu phù hợp, cùng tỷ lệ lỗi và latency theo nhóm.

Dashboard cần phát hiện trường hợp metric tổng vẫn tốt nhưng một nhóm quan trọng bị lỗi, ví dụ một region hoặc một payment method có error rate cao hơn baseline.

### 5.4. Lớp 4 — Version comparison

So sánh N và N+1 theo cùng route/cohort/time window: request rate, actual traffic share, 5xx, timeout, p50/p95/p99, CPU/memory/throttling, DB/cache/queue, synthetic journey và business outcome. Hiển thị sample count và trạng thái uncertainty. Không so sánh p99 dựa trên vài chục request với p99 của hàng chục nghìn request mà không cảnh báo mẫu nhỏ.

### 5.5. Lớp 5 — Dependency and data integrity

Theo dõi database connection/lock/query latency/replication lag; cache hit/miss/eviction/serialization error; queue depth/oldest message age/consumer lag/retry/DLQ; identity/payment/object storage/external API; schema migration/backfill/CDC watermark/data mismatch.

Canary 1% vẫn có thể gây ảnh hưởng lớn nếu chạy migration, cache warmup hoặc truy vấn nặng trên dependency dùng chung.

### 5.6. Lớp 6 — Điều tra chi tiết

Từ panel lỗi/latency, cần drill down tới log, trace, Pod events, deployment event và dependency. Log/trace nên mang release ID, version, route và correlation ID. Không đưa raw payload hoặc định danh nhạy cảm vào dashboard.

## 6. Dashboard theo từng giai đoạn rollout

### 6.1. Trước deploy — Baseline và readiness

Mục tiêu là xác định trạng thái nền để so sánh sau deploy. Theo dõi SLO/error budget, request rate, error rate, p95/p99 theo route/region, business outcome baseline, CPU/memory, connection pool, queue lag, dependency health, incident đang mở, synthetic journey, data freshness và scrape health.

Gate trước deploy: dashboard/alert hoạt động; baseline đủ dài cho chu kỳ tải phù hợp; không có incident/migration làm baseline mất ý nghĩa; rollback owner và runbook đã sẵn sàng.

### 6.2. Deploy/startup — Kiểm tra workload mới

Theo dõi Pod pending, scheduling failure, image pull, startup duration, startup/readiness/liveness probe failures, CrashLoopBackOff, OOMKilled, restart rate, desired/current/available replicas, config/secret mount và application startup errors. Chạy synthetic smoke tới đúng version.

Không promote chỉ vì Deployment rollout complete. Xác minh route, dependency và smoke test sau khi Pod Ready.

### 6.3. Canary nhỏ — 1% hoặc cohort giới hạn

Theo dõi actual traffic share của v2, request count, 5xx, timeout, crash, retry, p95/p99, business critical errors như sai trạng thái/sai số tiền/duplicate, tác động lên v1 và dependency dùng chung, synthetic journey theo version và telemetry freshness.

Nếu sample nhỏ, tỷ lệ lỗi cao có thể do một vài sự kiện; nhưng tín hiệu critical đã xác minh vẫn cần dừng ngay. Không dùng “chưa thấy lỗi” làm bằng chứng promote nếu v2 chưa nhận đủ traffic.

### 6.4. Canary mở rộng — 5%, 10%, 25%, 50%

Mục tiêu là xác minh behavior khi tải và traffic mix tăng. Theo dõi error/latency theo version, route, cohort và region; capacity v2 và tác động lên v1; DB/cache/queue saturation; retry amplification/downstream quota; business outcome; actual routing share.

Ở stage này cần phát hiện nonlinear behavior: CPU tăng nhanh, connection pool cạn, queue lag hoặc cache miss tăng khi traffic vượt ngưỡng.

### 6.5. Blue-Green cutover

Trước cutover, so sánh Blue và Green trong khi Green được kiểm tra bằng smoke/synthetic. Sau cutover, theo dõi traffic thực sự đã chuyển, request còn tới Blue, session/connection drain và dependency.

Panel quan trọng: Blue/Green readiness và capacity; actual traffic share theo pool; error/latency trước và sau cutover; session affinity/long-lived connection/in-flight requests; data/schema compatibility; khả năng chuyển traffic về Blue.

Không coi switch route thành công là bằng chứng rollback sẵn sàng. Blue phải còn chạy, đủ capacity và đọc được dữ liệu Green đã ghi nếu cần quay lại.

### 6.6. Rolling Update

Theo dõi replica cũ/mới, MaxSurge/MaxUnavailable, actual traffic theo version, mixed-version error, drain, readiness, Pod scheduling và capacity khi hai version cùng chạy. Theo dõi DB schema và event consumer vì request có thể đi tới cả N và N+1.

### 6.7. Ring deployment

Theo dõi ring membership, số tenant/device/cluster trong từng ring, version thực tế và tín hiệu theo cohort. Nếu dùng Canary weighted routing bên trong ring, hiển thị riêng phạm vi ring (nhóm nào đã vào release) và traffic weight trong ring (bao nhiêu request của nhóm tới v2).

Không cộng tỷ lệ ring và tỷ lệ traffic như thể chúng cùng mẫu số. Một ring có thể chứa 10% tenant nhưng traffic của ring chiếm 40% request toàn hệ thống.

### 6.8. Sau rollout — Post-deploy observation

Tiếp tục theo dõi qua cửa sổ bao phủ batch, queue, scheduled jobs, reconciliation, error/latency giờ cao điểm, data invariant, duplicate/refund/business completion, client/worker cũ, event replay, capacity/cost và synthetic journeys.

Không xóa phiên bản cũ hoặc compatibility path ngay khi traffic đã chuyển hết nếu vẫn còn cửa sổ rollback hoặc consumer cũ.

## 7. Thiết kế dashboard theo blast radius

Blast radius là phạm vi thành phần, người dùng hoặc dữ liệu có thể bị ảnh hưởng bởi một thay đổi hoặc sự cố. Dashboard cần nhìn được phạm vi trực tiếp và tác động lan truyền.

### 7.1. Các chiều phân tích

| Chiều | Ví dụ | Lỗi có thể phát hiện |
| --- | --- | --- |
| Region/zone | ap-southeast-1a, ap-southeast-1b | Network, DNS, capacity hoặc dependency theo vùng |
| Cluster/namespace | prod-a, prod-b, checkout | Scheduling, config hoặc network policy riêng |
| Service/dependency | checkout, orders, payments, Redis | Lỗi lan truyền qua service/shared dependency |
| Version/release | v41, v42 | Lỗi chỉ xuất hiện ở bản mới |
| Route/operation | login, create-order, refund | Lỗi tập trung ở một API/workflow |
| Tenant cohort/tier | internal, partner, enterprise | Lỗi phụ thuộc cấu hình hoặc nhóm khách hàng |
| Client version/platform | mobile-old, web-current, Android/iOS | Tương thích client và hành vi nền tảng |
| Data partition/type | shard, tenant partition, event schema | Sai lệch dữ liệu hoặc migration theo phạm vi |
| Workload type | API, worker, CronJob, stream consumer | Ảnh hưởng riêng tới tác vụ nền |

### 7.2. Blast radius trực tiếp và gián tiếp

- **Trực tiếp:** Pod v2 crash, route v2 trả 5xx, tenant ring 1 nhận sai response.
- **Gián tiếp:** v2 tạo query nặng làm database chậm, ảnh hưởng cả v1 và tenant chưa tham gia Canary.
- **Tích lũy:** queue lag tăng dần, retry storm hoặc connection pool cạn sau một thời gian.
- **Theo dữ liệu:** migration/event mới làm worker cũ lỗi dù API request vẫn thành công.

Dashboard nên có dependency map hoặc bảng dependency health liên kết với release. Khi lỗi ở dependency dùng chung, phạm vi ảnh hưởng có thể rộng hơn tỷ lệ Canary rất nhiều.

### 7.3. Bảng impact theo thành phần

| Thành phần | Dùng chung? | Phạm vi có thể ảnh hưởng | Tín hiệu cần theo dõi |
| --- | --- | --- | --- |
| Pod v2 | Không | Request được route tới v2 | v2 error, latency, restart |
| Database chính | Có | v1, v2 và worker | Lock wait, connection, query latency |
| Redis cache | Có một phần | Tenant dùng chung namespace/pool | Hit rate, eviction, serialization error |
| Queue order-events | Có | Producer/consumer nhiều version | Lag, oldest age, retry, DLQ |
| Payment provider | Có | Giao dịch từ nhiều release | Timeout, decline, quota, duplicate |
| Feature flag service | Có | Nhiều service/tenant | Evaluation error, stale config, propagation delay |

Đánh dấu dependency shared hay isolated. Nếu dependency shared, không diễn giải exposure 1% như blast radius 1%.

## 8. Baseline và so sánh v1/v2

### 8.1. Baseline trước release

Chọn cửa sổ baseline bao phủ tải bình thường, giờ cao điểm và chu kỳ nghiệp vụ cần thiết. Ghi nhận deploy/config/incident khác trong cửa sổ đó. Nếu baseline chứa sự cố hoặc campaign bất thường, đánh dấu và chọn cách so sánh phù hợp.

### 8.2. Control đồng thời

Khi có thể, so sánh v1 và v2 trong cùng thời gian và cùng loại request. Đây thường là cách tốt hơn so sánh v2 hiện tại với v1 tuần trước vì tải và dependency có thể đã thay đổi.

Tuy nhiên, v1 và v2 phải nhận population tương đương hoặc được phân tầng theo route/cohort. Nếu v2 chỉ nhận tenant đơn giản còn v1 nhận toàn bộ tenant phức tạp, chênh lệch không phản ánh riêng tác động của version.

### 8.3. Định nghĩa numerator và denominator

Error ratio = số request lỗi / tổng request đủ điều kiện.

Checkout success = số checkout hoàn tất / số checkout bắt đầu hợp lệ.

Không trộn request bị hủy do client, health check, synthetic transaction và traffic thật nếu metric nhằm đo trải nghiệm người dùng. Định nghĩa exclusion trước và dùng nhất quán cho v1/v2.

### 8.4. Cẩn thận với p95/p99 và mẫu nhỏ

Percentile cần đủ quan sát để ổn định. Nếu Canary chỉ có vài chục request, p99 có thể gần như là giá trị lớn nhất và thay đổi mạnh theo từng request. Hiển thị sample count và cảnh báo minimum sample. Có thể dùng histogram bucket phù hợp hoặc cửa sổ dài hơn, nhưng không kéo dài đến mức che lỗi mới.

## 9. Ví dụ PromQL cho dashboard

Các query sau mang tính minh họa. Tên metric và label phải khớp instrumentation thực tế; kiểm tra counter, histogram, scrape health và denominator trước khi dùng làm release gate.

### 9.1. Request rate theo version

    sum by (version) (rate(http_requests_total{service="checkout-api",environment="production"}[5m]))

Dùng để xem v1/v2 đang nhận traffic bao nhiêu. Nếu v2 không có series, không diễn giải thành 0 lỗi; có thể v2 chưa nhận traffic, metric chưa scrape hoặc label sai.

### 9.2. Tỷ lệ 5xx theo version

    sum by (version) (rate(http_requests_total{service="checkout-api",status=~"5.."}[5m])) / sum by (version) (rate(http_requests_total{service="checkout-api"}[5m]))

Nếu denominator bằng 0 hoặc series thiếu, panel cần hiển thị No data/N/A. Không biến missing series thành 0% error nếu chưa xác minh version đó thực sự nhận traffic.

### 9.3. p95 latency theo version

    histogram_quantile(0.95, sum by (le, version) (rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])))

Histogram cần có bucket phù hợp và cùng đơn vị. Nên phân tách theo route nếu cardinality cho phép và route label là template, không phải URL chứa ID.

### 9.4. Tỷ lệ traffic thực tế của v2

    sum(rate(http_requests_total{service="checkout-api",version="v42"}[5m])) / sum(rate(http_requests_total{service="checkout-api"}[5m]))

Query đo tỷ lệ request có version label. Nếu retry hoặc synthetic request được tính vào counter, xác định có cần loại trừ chúng hay không. So sánh kết quả với weighted route config và cohort membership.

### 9.5. CPU theo Pod/version

    sum by (pod, version) (rate(container_cpu_usage_seconds_total{namespace="checkout",container!=""}[5m]))

Để đánh giá saturation, cần so với CPU limit/request và theo dõi throttling; CPU usage đơn lẻ không cho biết container đã bị giới hạn hay chưa.

### 9.6. Restart của Pod

    sum by (pod, version) (increase(kube_pod_container_status_restarts_total{namespace="checkout"}[15m]))

Metric phụ thuộc kube-state-metrics và label mapping. Kết hợp Pod events, OOMKilled và termination reason để xác định nguyên nhân.

### 9.7. Queue lag

    max by (consumer_group, topic) (kafka_consumergroup_lag)

Với queue khác Kafka, metric có thể là queue depth, oldest message age hoặc unacked count. Không thay thế oldest age bằng depth: queue có ít message nhưng một message cũ bị kẹt vẫn có thể vi phạm SLA.

## 10. Alert và release gate

Alert vận hành và gate rollout có liên quan nhưng không hoàn toàn giống nhau:

- **Alert:** thông báo người trực về tình trạng cần điều tra hoặc hành động.
- **Release gate:** điều kiện quyết định có cho phép tăng exposure hoặc kết thúc release hay không.

Một alert có thể không cần rollback ngay; một release gate có thể hold khi dữ liệu chưa đủ dù chưa có alert. Hãy ghi rõ hai mục đích.

### 10.1. Nhóm alert nên có

| Nhóm | Ví dụ điều kiện | Phạm vi |
| --- | --- | --- |
| Critical business | Sai số tiền, duplicate charge, quyền truy cập sai | Dừng rollout ngay theo runbook |
| Service reliability | 5xx/timeout vượt ngưỡng trong cửa sổ đủ mẫu | Service/version/route |
| Latency/SLO | p95/p99 vi phạm SLO liên tục | Version/route/region |
| Capacity | CPU throttling, memory/OOM, DB pool saturation | Pod/service/dependency |
| Queue/background | Oldest message age, lag, DLQ hoặc retry tăng | Topic/consumer group |
| Data integrity | Mismatch, failed migration, CDC apply error | Table/partition/release |
| Telemetry quality | Scrape down, stale data, missing series | Monitor/target/metric pipeline |
| Rollout stalled | Pod không Ready, traffic không chuyển, stage quá hạn | Deployment/release |

### 10.2. Ma trận promote/hold/rollback

| Tình trạng | Quyết định |
| --- | --- |
| Dữ liệu hợp lệ, đủ mẫu, guardrail đạt, outcome đạt | Có thể promote theo kế hoạch |
| Guardrail critical vi phạm đáng tin cậy | Dừng tăng traffic; rollback/giảm exposure theo runbook |
| Metric thiếu hoặc stale | Hold; sửa telemetry và đánh giá lại |
| Mẫu chưa đủ | Hold trong giới hạn đã định, thu thập thêm |
| Metric mâu thuẫn | Hold và phân tích theo cohort/dependency |
| Chỉ báo mục tiêu xấu nhưng guardrail đạt | Hold/đánh giá sản phẩm; không tự động kết luận release lỗi |
| v2 tốt nhưng v1/dependency dùng chung xấu đi | Điều tra blast radius; không promote chỉ dựa trên v2 |

Một tín hiệu critical đã xác minh không cần chờ minimum sample. Duplicate charge hoặc sai quyền truy cập là đủ để dừng ngay.

### 10.3. Trạng thái chất lượng dữ liệu

Dashboard phải biểu diễn rõ:

- **No data:** không có series hoặc không có sample.
- **Stale:** dữ liệu quá thời gian freshness cho phép.
- **Invalid:** label/query/schema không hợp lệ hoặc exporter lỗi.
- **Insufficient sample:** có dữ liệu nhưng chưa đủ để đánh giá.
- **Healthy/Unhealthy:** chỉ áp dụng khi dữ liệu hợp lệ và điều kiện đánh giá đạt.

Không tô xanh panel chỉ vì query trả về 0 hoặc không có alert. Thiếu telemetry là trạng thái cần xử lý.

## 11. Dashboard theo từng chiến lược triển khai

### 11.1. Recreate

Recreate dừng phiên bản cũ trước khi tạo phiên bản mới theo cấu hình. Dashboard tập trung vào thời gian không có replica phục vụ, synthetic downtime, startup duration, readiness, lỗi cấu hình, queue backlog/request bị từ chối và thời gian khôi phục nếu rollout thất bại. Nếu ứng dụng phụ thuộc migration, xác nhận schema tương thích trước khi restart toàn bộ workload.

### 11.2. Rolling Update

Hiển thị replica cũ/mới, MaxSurge/MaxUnavailable, actual traffic theo version, mixed-version error, drain, readiness, Pod scheduling và capacity khi hai version cùng chạy. Theo dõi DB schema và event consumer vì request có thể đi tới cả N và N+1.

### 11.3. Blue-Green

Hiển thị Blue/Green health, capacity song song, traffic cutover, session drain, dependency và khả năng quay lại Blue. Sau cutover, xác minh traffic thực tế và các session/connection cũ đã kết thúc. Blue phải còn chạy, đủ capacity và đọc được dữ liệu Green đã ghi nếu cần rollback.

### 11.4. Canary

Hiển thị traffic weight cấu hình/thực tế, request count, version comparison, guardrail và sample sufficiency. Dashboard phải cho phép pause/rollback nhanh và tách lỗi v2 khỏi dependency shared.

### 11.5. Ring

Hiển thị membership và trạng thái theo ring, đồng thời tách tỷ lệ user/tenant khỏi tỷ lệ request. Có thể thêm panel cho từng ring hoặc bảng cohort drilldown. Tránh gộp mọi ring thành một metric tổng làm mất nhóm có lỗi.

## 12. Quy trình đọc dashboard trong một stage

Khi đến thời điểm đánh giá Canary/Ring/Blue-Green:

1. **Xác nhận release context:** service, release ID, image digest, stage, config và traffic weight.
2. **Kiểm tra routing thực tế:** version nào nhận request, cohort nào được chọn và tỷ lệ quan sát có khớp không.
3. **Kiểm tra telemetry:** freshness, scrape, labels, denominator, sample count và missing series.
4. **Đọc guardrail:** reliability, latency, saturation, data integrity và dependency.
5. **Đọc blast radius:** route, region, tenant cohort, v1/v2 và thành phần dùng chung.
6. **Đối chiếu business outcome:** primary metric và invariant nghiệp vụ.
7. **Điều tra mâu thuẫn:** dùng log, trace, Pod events, query và deployment annotations.
8. **Ra quyết định:** promote, hold, reduce exposure hoặc rollback theo điều kiện đã định.
9. **Ghi evidence:** sample, cửa sổ, metric, ngưỡng, owner và thời điểm đánh giá lại.

Không tăng traffic chỉ để tạo thêm mẫu nếu guardrail đang xấu hoặc telemetry thiếu. Tăng exposure là tăng rủi ro; chỉ thực hiện khi điều kiện an toàn đã đạt.

## 13. Thiết kế alert không gây nhiễu

### 13.1. Nhóm panel theo quyết định

Sắp xếp panel theo thứ tự người trực cần đọc: release context → routing → guardrails → blast radius → dependencies → business outcomes → data quality. Đừng sắp xếp theo tên metric hoặc datasource khiến người xem phải tự ghép bức tranh.

### 13.2. Giảm noise và alert fatigue

- Gộp alert cùng một incident/dependency khi có thể.
- Dùng for/consecutive failure cho tín hiệu nhiễu, nhưng không trì hoãn critical verified signal.
- Tách cảnh báo symptom (checkout fail) và cause (DB saturation).
- Có runbook link và owner cho alert actionable.
- Không alert trên mỗi Pod restart đơn lẻ nếu không ảnh hưởng availability; theo dõi tỷ lệ và xu hướng.
- Đặt alert theo SLO/error budget và mức độ ảnh hưởng thay vì chỉ một ngưỡng CPU cố định.

### 13.3. Phân biệt symptom và cause

Checkout 5xx tăng là symptom. DB connection wait tăng, pool exhausted hoặc payment provider timeout có thể là cause. Dashboard cần liên kết chúng qua trace/service dependency và cùng timeline. Không kết luận nguyên nhân chỉ vì hai metric tăng cùng lúc; cần kiểm tra request-level evidence.

## 14. Ví dụ phân tích dashboard checkout

Giả sử checkout-api triển khai v42 bằng Canary:

| Metric | v41 | v42 | Ngưỡng hoặc baseline |
| --- | ---: | ---: | --- |
| Actual request share | 95,2% | 4,8% | Canary stage 5% |
| Request count | 80.000 | 4.100 | Minimum sample 3.000 |
| HTTP 5xx | 0,3% | 0,4% | Guardrail dưới 1% |
| p99 latency | 510 ms | 820 ms | SLO dưới 700 ms |
| Checkout success | 98,7% | 97,9% | Không giảm quá 1 điểm % |
| DB connection wait | 15 ms | 88 ms | Cảnh báo từ 80 ms |
| Queue oldest age | 18 giây | 42 giây | SLA dưới 60 giây |
| Telemetry freshness | 20 giây | 20 giây | Tối đa 60 giây |

Sample count và freshness đạt. HTTP 5xx chưa vượt ngưỡng, nhưng p99 vượt SLO và DB connection wait vượt cảnh báo. Checkout success giảm 0,8 điểm phần trăm, vẫn trong ngưỡng nhưng cần quan sát. Không promote ngay chỉ vì error rate thấp. Giữ stage, điều tra query/connection pool, trace request chậm và tác động lên v1. Nếu p99/DB là hard guardrail đã định trước, giảm exposure hoặc rollback theo runbook.

Dashboard cần drill down p99 v42 theo route/region; DB wait theo connection pool/query/caller; trace để xác định v2 có gọi thêm dependency hoặc retry; error/latency v1 để biết dependency shared có bị ảnh hưởng; queue age theo consumer group/event type.

## 15. Bài thực hành: thiết kế dashboard cho Canary và blast radius

Một nền tảng SaaS triển khai orders-api v42 bằng Canary 5%. Hệ thống có ba region, 80 tenant, một database dùng chung, Redis cache và queue order-events. Sau 10 phút, dashboard hiện:

| Chỉ báo | v41 | v42 | Ghi chú |
| --- | ---: | ---: | --- |
| Actual request share | 95,1% | 4,9% | Gần cấu hình 5% |
| 5xx | 0,2% | 0,3% | Dưới ngưỡng 1% |
| p95 latency | 240 ms | 310 ms | SLO dưới 350 ms |
| DB lock wait | 12 ms | 95 ms | Cảnh báo từ 80 ms |
| Redis serialization errors | 0 | 17 | Chỉ xuất hiện ở tenant cohort B |
| Queue oldest message age | 22 giây | 70 giây | SLA dưới 60 giây |
| Sample count | 60.000 | 3.100 | Minimum 3.000 |
| Telemetry freshness | 25 giây | 25 giây | Hợp lệ |

Hãy thực hiện:

1. Thiết kế các lớp dashboard cho release overview, stage, version comparison và blast radius.
2. Xác định vì sao metric tổng 5xx và p95 chưa đủ để promote.
3. Drill down lỗi Redis theo tenant cohort, route và version.
4. Phân tích DB lock wait và queue oldest age có thể liên quan thế nào.
5. Xác định v1/tenant chưa vào Canary có thể bị ảnh hưởng hay không.
6. Đưa ra quyết định promote, hold, reduce exposure hay rollback.
7. Nêu log/trace/metric cần thu thập để xác định nguyên nhân.
8. Đề xuất alert và evidence record cho stage này.

### Hướng xử lý tham khảo

Không promote. Sample count và telemetry freshness đủ cho các metric đang có, nhưng Redis serialization errors tập trung ở cohort B và queue oldest age vượt SLA. DB lock wait cũng vượt cảnh báo, có thể ảnh hưởng tenant chưa vào Canary vì database dùng chung. Giữ stage, dừng tăng traffic và xác định tenant/route/cache key format bị lỗi. Kiểm tra v1 có đọc được cache do v2 ghi không, cache namespace có bị dùng chung và lỗi serialization có gây retry hoặc queue backlog không.

Nếu lỗi gây dữ liệu sai hoặc ảnh hưởng v1, giảm exposure hoặc rollback v42 theo runbook. Nếu có thể cô lập cache namespace và không có side effect, vẫn cần xử lý blocker trước khi promote. Dashboard cần panel theo tenant_cohort, version, route, region, Redis error class, DB lock wait và queue age. Dùng trace để nối request v42 với thao tác cache/DB và event được enqueue.

## 16. Checklist trước khi dùng dashboard làm release gate

### Context và dimensions

- [ ] Có release ID, version/image digest, strategy, stage và deployment annotations.
- [ ] Có dimensions service, environment, region, cluster, route và cohort cần thiết.
- [ ] Metric labels không chứa request/user/order ID hoặc dữ liệu nhạy cảm.
- [ ] Traffic share cấu hình và thực tế được hiển thị riêng.

### Metrics và baseline

- [ ] Có rate, errors, latency và saturation theo version.
- [ ] Có business outcome và invariant quan trọng.
- [ ] Có dependency shared như DB, cache, queue và external provider.
- [ ] Có baseline/control phù hợp và sample count.
- [ ] Có freshness, scrape health, missing series và No data state.

### Blast radius và quyết định

- [ ] Có thể drill down theo region, route, cohort, version và dependency.
- [ ] Có theo dõi cả v1 và v2 trong giai đoạn overlap.
- [ ] Có alert cho critical business, SLO, capacity, data và telemetry.
- [ ] Có điều kiện promote/hold/reduce/rollback được định nghĩa trước.
- [ ] Có owner, runbook và evidence record cho quyết định.
- [ ] Có dashboard hậu triển khai qua chu kỳ batch/queue/client cũ cần thiết.

## 17. Nguyên tắc vận hành cần nhớ

Dashboard deployment cần phản ánh đồng thời giai đoạn rollout, version thực tế nhận traffic và phạm vi ảnh hưởng. Bắt đầu từ release overview, sau đó drill down theo stage, cohort, region, route và dependency. Kết hợp golden signals, business outcomes, data integrity và telemetry quality; hiển thị sample count cùng trạng thái No data để tránh kết luận sai.

Canary nhỏ không đồng nghĩa blast radius nhỏ nếu database, cache, queue hoặc provider được dùng chung. Rolling Update cần quan sát mixed-version traffic; Blue-Green cần theo dõi cutover và khả năng quay lại; Ring cần phân biệt membership với traffic weight. Chỉ promote khi dữ liệu hợp lệ, guardrail đạt, cohort quan trọng không bị che bởi metric tổng và người vận hành có thể hành động theo runbook.
