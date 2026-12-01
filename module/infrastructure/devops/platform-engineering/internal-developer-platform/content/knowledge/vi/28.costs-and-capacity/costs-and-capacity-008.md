# Quản lý năng lực của hệ thống thực thi công việc nền tảng

Một Internal Developer Platform (IDP) cung cấp self-service API để tạo database, khởi tạo repository, chạy policy checks, build image, triển khai ứng dụng và reconcile trạng thái hạ tầng. Khi một đợt onboarding diễn ra, hàng trăm yêu cầu được gửi gần như đồng thời. Provisioning workers bắt đầu chờ cloud API, build runners hết chỗ, deployment queue tăng và controller không theo kịp các thay đổi. Developer nhìn thấy trạng thái "đang xử lý" trong nhiều phút dù cluster ứng dụng vẫn còn CPU và memory.

Vấn đề ở đây là **năng lực thực thi của chính hệ thống nền tảng**. IDP không chỉ cấp capacity cho workloads của ứng dụng; nó còn phải có đủ worker slots, queue throughput, API concurrency, CPU, memory, network và khả năng gọi các hệ thống phụ thuộc để xử lý provisioning, build, deployment, policy evaluation và reconciliation.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các golden paths. Vì vậy, năng lực của control plane và execution plane ảnh hưởng trực tiếp đến thời gian chờ, độ tin cậy của self-service, chi phí vận hành và trải nghiệm developer.

Nguyên tắc cốt lõi:

> **Capacity của hệ thống thực thi phải được lập kế hoạch theo loại công việc, tốc độ đến, thời gian xử lý, concurrency và giới hạn của dependency. Đo cả queue time lẫn execution time; bảo vệ fairness và backpressure; không để một workload class làm nghẽn toàn bộ nền tảng.**

## 1. Phạm vi của platform execution capacity

Platform execution capacity là khả năng hệ thống nền tảng tiếp nhận và hoàn thành các công việc mà developer hoặc controller yêu cầu.

Những công việc phổ biến:

- Provisioning cloud resources và managed services.
- Tạo repository, branch, CI configuration và service metadata.
- Build container images và publish artifacts.
- Deploy, rollout, rollback và run migrations.
- Evaluate policies, scan security và validate configuration.
- Reconcile desired state với observed state.
- Chạy scheduled tasks, cleanup và lifecycle workflows.
- Đồng bộ service catalog, ownership và resource inventory.
- Gửi notifications, webhooks và audit events.
- Thực hiện backup orchestration, restore và operational workflows.

Mỗi loại có đặc tính khác nhau. Một build job có thể dùng CPU cao trong vài phút; một provisioning workflow có thể chờ provider API hàng chục giây; policy evaluation có thể rất ngắn nhưng xuất hiện với tần suất cao; reconciliation controller chạy liên tục theo event và resync interval.

## 2. Phân biệt control plane, execution plane và application workload

Ba vùng này có quan hệ nhưng có mục tiêu capacity khác nhau:

| Vùng | Trách nhiệm | Ví dụ capacity |
| --- | --- | --- |
| **Control plane** | Nhận request, xác thực, lập lịch, quản lý trạng thái và điều phối. | API concurrency, database connections, scheduler throughput. |
| **Execution plane** | Thực thi các bước công việc cụ thể. | Worker slots, runner CPU/memory, workflow concurrency. |
| **Application workload plane** | Chạy service do developer tạo. | App pods, database, cache và application network. |

Một platform có thể chạy control plane và execution workers trên cùng Kubernetes cluster, nhưng vẫn cần quota, priority và observability riêng. Nếu build runners chiếm hết node capacity, API và controllers có thể mất khả năng phản hồi.

### Ví dụ luồng request

~~~mermaid
flowchart LR
    DEV["Developer / API client"]
    API["Platform API"]
    SCHED["Admission + scheduler"]
    QUEUE["Work queues"]
    WORKER["Execution workers"]
    PROVIDER["Cloud / Git / CI / Registry APIs"]
    STATE["Workflow state + catalog"]
    DEV --> API --> SCHED --> QUEUE --> WORKER --> PROVIDER
    WORKER --> STATE
    STATE --> API
~~~

API nhận request không có nghĩa công việc đã bắt đầu. Nên phân biệt accepted, queued, running, waiting-on-dependency, retrying và completed để developer biết request đang tiêu thụ capacity ở đâu.

## 3. Phân loại workload theo đặc tính thực thi

| Workload class | Đặc điểm | Nút thắt thường gặp |
| --- | --- | --- |
| API/control operations | Nhanh, nhiều request nhỏ, cần latency thấp. | API threads, database, connection pools. |
| Provisioning workflows | Nhiều bước, chờ provider hoặc external APIs. | Dependency rate limits, worker concurrency. |
| Build/test jobs | CPU/memory/disk cao, thời gian dài. | Runner slots, cache, artifact network. |
| Deployment/rollout | Có burst theo release, cần thứ tự và coordination. | Cluster API, registry pulls, rollout controllers. |
| Policy/security checks | Nhiều tác vụ ngắn hoặc scan dài. | CPU, scanner capacity, external feeds. |
| Reconciliation loops | Liên tục đọc trạng thái và sửa drift. | API QPS, watch events, controller throughput. |
| Scheduled/cleanup jobs | Tập trung theo thời điểm hoặc TTL. | Scheduler bursts, provider throttling. |
| Notifications/webhooks | Nhỏ nhưng dễ bị retry hoặc recipient chậm. | Outbound rate limits và retry queues. |

Không nên gom tất cả vào một worker pool. Build/test jobs có thể chiếm CPU lâu; notification jobs cần xử lý nhanh; provisioning workflows cần concurrency theo provider; reconciliation cần giới hạn QPS để không gây tải lên API server.

## 4. Xác định demand: arrival rate và service time

Để lập kế hoạch, cần đo:

- **Arrival rate (\(\lambda\)):** số jobs đến trong một đơn vị thời gian.
- **Service time (S):** thời gian worker thực sự xử lý một job.
- **Queue wait:** thời gian job nằm chờ trước khi chạy.
- **Concurrency:** số jobs đang chạy cùng lúc.
- **Throughput:** số jobs hoàn tất trong một đơn vị thời gian.
- **Backlog:** số lượng hoặc tổng khối lượng công việc đang chờ.

Ví dụ, provisioning queue nhận trung bình 12 jobs/phút. Mỗi job chiếm worker trung bình 20 giây. Demand concurrency trung bình theo Little's Law là:

\[
L=\lambda W=0.2\text{ jobs/s}\times20\text{ s}=4\text{ jobs}
\]

Đây là concurrency trung bình trong trạng thái ổn định, không phải capacity đủ cho peak hoặc p95 latency. Nếu arrivals burst hoặc job durations biến động mạnh, cần headroom và mô hình phân phối.

## 5. Little's Law và ý nghĩa với queue

Little's Law:

\[
L=\lambda W
\]

Trong đó:

- \(L\): số công việc trung bình trong hệ thống.
- \(\lambda\): throughput/arrival rate ổn định.
- \(W\): thời gian trung bình trong hệ thống.

Nếu đo riêng queue:

\[
L_q=\lambda W_q
\]

với \(L_q\) là queue depth trung bình và \(W_q\) là queue wait trung bình.

Định luật này giúp kiểm tra tính nhất quán giữa queue depth, arrival/completion rate và latency. Nó không tự đưa ra sizing cho burst, tail latency, priority scheduling hay failure scenarios.

## 6. Tính worker concurrency ban đầu

Một ước lượng cơ bản:

\[
C\approx\frac{\lambda\times S}{\rho}
\]

Trong đó:

- \(C\): số worker slots/concurrency cần có.
- \(\lambda\): arrival rate theo jobs/giây.
- \(S\): thời gian worker bận trung bình mỗi job.
- \(\rho\): utilization mục tiêu nhỏ hơn 1.

Ví dụ, demand trung bình 0.5 jobs/giây, service time 30 giây, target utilization 0.65:

\[
C\approx\frac{0.5\times30}{0.65}\approx23.1
\]

Cần khoảng 24 worker slots cho mức demand trung bình theo giả định. Sau đó phải kiểm tra peak, job duration distribution, provider throttling, memory/CPU per worker và failure headroom. Không lấy con số này làm giới hạn production cuối cùng nếu chưa load test.

### Vì sao không chạy gần 100% utilization?

Khi hệ thống gần saturation, một burst nhỏ hoặc vài job dài có thể làm queue tăng nhanh. Worker không còn khoảng trống để hấp thụ variability, retries và scheduled tasks. Target utilization cần chừa headroom phù hợp với latency objective và workload variability.

## 7. Capacity phải dựa trên khối lượng công việc, không chỉ job count

Mười jobs không nhất thiết tương đương nhau:

- Một policy check có thể hoàn tất trong 200 ms.
- Một image build có thể chiếm 8 vCPU trong 6 phút.
- Một provisioning workflow có thể giữ worker slot khi chờ API.
- Một database migration có thể cần lock và exclusive execution.

Queue nên hỗ trợ:

- Job class/type.
- Estimated work units hoặc expected duration.
- Resource requirements.
- Priority và deadline.
- Dependency/concurrency key.
- Retry budget và idempotency key.

Có thể đo backlog bằng **estimated work seconds** thay vì chỉ đếm jobs. Một queue có 100 jobs nhỏ khác với queue có 100 builds lớn.

## 8. Chọn worker pool theo workload class

Một kiến trúc tham khảo:

| Pool | Công việc | Tài nguyên/đặc tính |
| --- | --- | --- |
| API workers | Request validation, catalog reads, status queries. | CPU nhẹ, latency thấp, scale nhanh. |
| Provisioning workers | Cloud resource creation, workflow steps. | Network/API concurrency, bounded waits. |
| Build runners | Build, test, package. | CPU/memory/disk cao, isolation mạnh. |
| Deployment workers | Apply manifests, rollout, release orchestration. | Cluster API limits, release coordination. |
| Policy workers | Policy evaluation, scanning. | CPU-bound hoặc external scanner capacity. |
| Reconciliation workers | Drift detection, state convergence. | API QPS budgets, fairness, continuous work. |
| Cleanup workers | Expiry, detach, delete, retention jobs. | Rate-limited provider operations. |

Pool riêng giúp đặt autoscaling, concurrency, retry policy và SLO khác nhau. Có thể chia sẻ compute substrate nhưng phải giữ isolation ở queue, scheduler và resource quota.

## 9. Queue topology và partitioning

Queue có thể partition theo:

- Workload class.
- Provider/region.
- Team/tenant.
- Priority.
- Resource class.
- Workflow stage.

### Trade-off

- Một queue toàn cục dễ vận hành nhưng dễ bị noisy neighbor.
- Queue theo team tăng isolation nhưng có thể gây fragmentation và nhiều idle pools.
- Queue theo dependency giúp kiểm soát provider rate limits.
- Queue theo priority hỗ trợ urgent jobs nhưng cần chống starvation.

Chọn partition theo bottleneck và fairness requirements. Không tạo quá nhiều queues nếu không có cách quản lý routing, retry, visibility và capacity riêng.

## 10. Worker sizing theo CPU, memory, disk và network

Mỗi job class cần resource profile:

- CPU request/limit.
- Memory request/limit.
- Ephemeral disk/cache.
- Network bandwidth/connections.
- Timeout/deadline.
- Max concurrent jobs per worker.
- Isolation/security class.

Ví dụ:

| Worker type | CPU request | Memory request | Ghi chú |
| --- | ---: | ---: | --- |
| API task | 0.25 vCPU | 512 MiB | Xử lý ngắn, stateless. |
| Provisioning | 0.5 vCPU | 1 GiB | Chờ external APIs, bounded concurrency. |
| Policy evaluation | 1 vCPU | 1 GiB | Có thể CPU-bound. |
| Container build | 4 vCPU | 8 GiB | Disk/cache lớn, isolation. |
| Image scan | 2 vCPU | 4 GiB | Phụ thuộc database/signature feeds. |

Các giá trị chỉ minh họa. Phải đo peak working set, CPU throttling, disk pressure và network. Một worker process chạy nhiều jobs đồng thời cần tính tổng resource envelope, không chỉ sizing mỗi job.

## 11. Worker concurrency và downstream limits

Worker capacity không chỉ bị giới hạn bởi compute. External systems có thể có:

- Cloud API request quotas.
- Git provider rate limits.
- Kubernetes API QPS/burst.
- Container registry pull limits.
- Database connection limits.
- Secret manager throttling.
- Scanner service concurrency.

Nếu tăng worker count mà dependency không tăng capacity, retries và throttling có thể làm hệ thống chậm hơn. Nên đặt concurrency limit theo dependency và operation type.

### Ví dụ

Provisioning worker pool có 40 workers nhưng cloud API chỉ cho 10 create operations đồng thời trong account/region. Có thể có 40 workers, nhưng semaphore/admission limit cho create operations phải giữ ở mức phù hợp; các workers còn lại có thể xử lý validation, wait hoặc công việc độc lập.

## 12. Backpressure và admission control

Khi demand vượt capacity, platform phải kiểm soát việc nhận thêm work:

- Reject sớm với reason code khi hard limit bị vượt.
- Queue request nếu SLA và queue retention cho phép.
- Giới hạn concurrency theo tenant/provider.
- Giảm tốc độ enqueue hoặc trả retry-after.
- Ưu tiên production-critical tasks theo policy.
- Từ chối job không còn deadline hợp lệ.
- Mở circuit breaker khi dependency đang unhealthy.

Backpressure bảo vệ control plane và dependency. Không nhận vô hạn requests rồi để queue phình ra khiến mọi request đều hết deadline.

## 13. Rate limits khác concurrency limits

Hai cơ chế này kiểm soát khác nhau:

- **Rate limit:** số operations được bắt đầu trong một khoảng thời gian, ví dụ 60 calls/phút.
- **Concurrency limit:** số operations được thực thi đồng thời, ví dụ tối đa 8 creates đang chạy.

Một API có rate limit thấp nhưng operation kéo dài có thể vẫn cần concurrency cap. Ngược lại, operations rất ngắn có thể cần rate limit để bảo vệ provider burst quotas.

Có thể áp dụng token bucket hoặc leaky bucket cho rate control, kết hợp semaphore/lease cho concurrency. Phải có scope theo provider account, region, tenant và operation.

## 14. Retry, timeout và idempotency

Retry giúp chịu lỗi tạm thời nhưng có thể khuếch đại tải:

- Nhiều workers cùng retry sau một outage.
- Retry không jitter tạo synchronized bursts.
- Job timeout nhưng operation phía provider vẫn chạy.
- Worker crash sau khi provider tạo resource nhưng trước khi ghi state.

Quy tắc cần có:

1. Exponential backoff với jitter.
2. Max attempts và retry budget.
3. Deadline tổng cho workflow.
4. Idempotency key cho create/update operations.
5. Checkpoint và persisted workflow state.
6. Reconcile provider state trước khi retry destructive/creating actions.
7. Dead-letter queue và operator review cho permanent failures.

Không retry mọi lỗi. Authorization denied, invalid configuration hoặc policy rejection thường là lỗi permanent cần developer sửa request.

## 15. Workflow dài và worker leases

Provisioning workflow có thể kéo dài nhiều phút hoặc hàng giờ. Không nên giữ một process/thread sống chỉ để chờ mọi bước.

Thiết kế bền vững có thể:

- Persist workflow state và step outputs.
- Tách activity thành jobs ngắn.
- Dùng event/callback để tiếp tục khi dependency hoàn tất.
- Worker claim job bằng lease có expiry.
- Heartbeat/renew lease khi job còn chạy.
- Khi worker chết, job được reclaim sau lease expiry.
- Checkpoint để không chạy lại bước đã hoàn tất.

Lease cần fencing/version để worker cũ không tiếp tục commit sau khi job đã được worker mới nhận. Mỗi external side effect cần idempotency hoặc reconciliation.

## 16. Fairness giữa teams và tenants

Một team onboarding hàng trăm services có thể chiếm hết build runners. Team khác cần deploy hotfix nhưng bị chờ sau hàng loạt jobs thông thường.

Fairness mechanisms:

- Per-team concurrency quotas.
- Weighted fair queuing.
- Per-tenant queue partitions.
- Priority classes với policy rõ.
- Max backlog/work units theo team.
- Reserved slots cho critical operations.
- Burst allowance có thời hạn.
- Aging để job chờ lâu tăng priority có kiểm soát.

Fairness không có nghĩa chia đều mọi worker slots. Nó phải phản ánh criticality, entitlement, SLO và nhu cầu hợp lệ; cần tránh starvation của low-priority jobs.

## 17. Priority và deadline scheduling

Priority có thể dựa trên:

- Production incident/hotfix.
- Release/deployment window.
- Security remediation.
- Standard provisioning.
- Preview/test jobs.
- Background reconciliation/cleanup.

Deadline cho biết công việc còn hữu ích đến khi nào. Một preview build có thể hết ý nghĩa sau khi PR đóng; một security remediation có deadline rõ; một cleanup job có thể chờ nhưng không được bỏ quên.

Scheduler nên:

- Validate priority từ trusted policy, không tin client tự đặt.
- Giới hạn số critical jobs để tránh lạm dụng.
- Dùng aging hoặc weighted scheduling để tránh starvation.
- Hủy/expire jobs không còn purpose.
- Tách deadline expiry với execution timeout.

## 18. Autoscaling worker pools

Worker pools có thể scale theo:

- Queue depth.
- Oldest job age.
- Estimated backlog work seconds.
- Arrival/completion rate.
- Worker utilization.
- CPU/memory saturation.
- Dependency throttling.
- Deadline miss risk.

Chỉ scale theo queue depth có thể sai nếu jobs có kích thước rất khác nhau. Chỉ scale theo CPU có thể không tăng capacity khi workers đang chờ network/API.

### Scale-up và scale-down

- Scale-up nhanh khi backlog/oldest age vượt target.
- Giữ warm workers cho latency-sensitive jobs.
- Scale-down chậm hơn scale-up để tránh oscillation.
- Không scale vượt downstream concurrency/rate budgets.
- Có minimum/maximum replicas và cost guardrails.
- Tách autoscaling theo worker class.

## 19. Warm pools và cold-start trade-off

Build runner hoặc deployment worker có thể cần thời gian tải image, toolchain, credentials và cache.

Warm pool giúp giảm startup latency nhưng có chi phí idle. Scale-to-zero giảm cost nhưng làm first job chậm hơn.

Chọn theo:

- Arrival predictability.
- Startup duration.
- Job SLO.
- Security patch cadence.
- Cache locality.
- Idle cost.
- Peak event schedule.

Có thể dùng scheduled warm capacity cho release windows và giữ một baseline nhỏ cho jobs cần phản hồi nhanh.

## 20. Capacity planning cho peak events

Peak demand có thể xuất hiện khi:

- Onboarding đợt lớn.
- Monorepo migration.
- Release train.
- Security patch rollout.
- CI backlog sau outage.
- Environment cleanup theo TTL cùng thời điểm.
- Scheduled load tests.

Planning nên sử dụng:

- Peak arrival rate theo class.
- Job service time distribution.
- Worker startup time.
- Downstream provider/API quotas.
- Retry amplification factor.
- Failure reserve.
- Queue deadline/SLO.

Không chỉ lấy daily average để sizing. Một hệ thống có average 10 jobs/phút nhưng peak 200 jobs/phút cần burst strategy hoặc admission control.

## 21. Tính queue capacity và backlog budget

Queue cần giới hạn:

- Maximum queued jobs.
- Maximum estimated work seconds.
- Maximum queue age.
- Per-tenant backlog.
- Job payload size/retention.
- Retry/dead-letter storage.

Queue không phải nơi lưu mọi yêu cầu vô hạn. Nếu một job đã hết deadline hoặc environment đã bị hủy, scheduler nên cancel hoặc expire nó để tránh tiêu thụ capacity vô ích.

### Backlog growth

\[
\text{Backlog growth rate}
=\text{Arrival rate}-\text{Completion rate}
\]

Nếu arrival rate lớn hơn completion rate trong thời gian dài, backlog tăng. Scale worker chỉ hữu ích khi bottleneck nằm ở worker capacity và downstream systems còn khả năng xử lý.

## 22. SLO cho platform execution

Nên định nghĩa SLO theo job class:

- API acceptance latency.
- Queue wait p50/p95/p99.
- Time to start.
- Execution duration.
- End-to-end workflow duration.
- Success rate.
- Deadline miss rate.
- Retry rate.
- Cancellation rate.
- Dependency throttling rate.

Ví dụ mục tiêu minh họa:

| Job class | Queue wait target | End-to-end target |
| --- | --- | --- |
| Policy check | p95 dưới 5 giây | p95 dưới 10 giây |
| Standard provisioning | p95 dưới 30 giây | p95 dưới 8 phút |
| Deployment orchestration | p95 dưới 20 giây | Theo rollout size/SLO |
| Build job | p95 dưới 2 phút | Theo build class |
| Cleanup | Trong 15 phút từ expiry | Theo provider lifecycle |

Không dùng một SLO cho tất cả classes. Build duration phụ thuộc codebase/cache; provisioning end-to-end phụ thuộc provider APIs; queue wait phản ánh capacity của execution platform.

## 23. Quan sát queue và worker saturation

Dashboard nên hiển thị:

- Queue depth theo class/tenant/priority.
- Oldest job age.
- Estimated backlog work seconds.
- Arrival, start và completion rates.
- Worker replicas/slots và busy/idle ratio.
- CPU/memory/disk/network saturation.
- Retry, timeout, dead-letter và cancellation.
- Downstream API latency/throttling.
- Deadline misses và SLO burn.

Một queue depth ổn định nhưng oldest age tăng có thể cho thấy job dài hoặc priority starvation. Worker CPU thấp nhưng queue tăng có thể do downstream API throttling hoặc workers bị block.

## 24. Phân biệt queue time, execution time và dependency wait

End-to-end duration:

\[
T_{total}=T_{queue}+T_{execution}+T_{dependency\ wait}+T_{finalization}
\]

Các thành phần cần được đo riêng:

- Queue time: chờ worker slot.
- Execution time: worker thực hiện logic.
- Dependency wait: chờ cloud/Git/registry/Kubernetes APIs.
- Finalization: ghi state, publish event, update catalog.

Nếu chỉ đo tổng duration, team có thể tăng worker count trong khi bottleneck thật là provider API hoặc database lock.

## 25. Failure modes và overload behavior

Platform cần định nghĩa hành vi khi:

- Worker pool mất một phần capacity.
- Queue broker/database unavailable.
- Cloud API throttling hoặc outage.
- Git provider rate limit.
- Registry pull chậm.
- Scheduler hoặc controller restart.
- Một tenant gửi burst bất thường.
- Retry storm sau khi dependency phục hồi.

Biện pháp:

- Circuit breaker và bounded retries.
- Per-dependency concurrency/rate budgets.
- Backpressure và queue admission.
- Bulkheads giữa workload classes.
- Dead-letter/replay có kiểm soát.
- Worker lease recovery và checkpoint.
- Reserved capacity cho critical control operations.
- Runbook và manual drain/pause khi cần.

## 26. Build runners và artifact pipelines

Build workload có thể chiếm phần lớn execution capacity:

- CPU compile/test.
- Memory cho compiler và test workers.
- Ephemeral disk cho source/build cache.
- Network để pull base images và push artifacts.
- Cache hit/miss và registry throughput.
- Job concurrency và per-repository limits.

Tách runner classes theo trust boundary và workload. Không chia sẻ host-level cache hoặc credentials giữa tenants nếu có nguy cơ data leakage. Build jobs từ untrusted pull requests cần isolation phù hợp.

### Tối ưu build capacity

- Cache dependency và image layers.
- Dùng runner images có version.
- Đo queue wait và build duration riêng.
- Giới hạn parallelism theo repository/team.
- Dọn workspace sau job.
- Dùng preemptible runners cho jobs có retry/checkpoint.
- Giữ warm capacity cho release-critical builds.

## 27. Provisioning và deployment workers

Provisioning/deployment jobs thường phụ thuộc nhiều API:

- Cloud resource manager.
- Kubernetes API server.
- Git provider.
- Container registry.
- Secret manager.
- DNS/network controllers.
- Policy and approval services.

Capacity model phải giới hạn theo từng dependency. Một workflow có thể chạy nhiều steps song song, nhưng concurrency fan-out cần bounded để không tạo API storm.

### Reconciliation controller

Controller nên:

- Dùng event/watch thay vì polling dày đặc khi phù hợp.
- Có resync interval hợp lý.
- Apply exponential backoff khi lỗi.
- Giới hạn workqueue retries.
- Tránh reconcile cùng resource đồng thời.
- Theo dõi queue depth, reconcile duration và error rate.

## 28. Security và tenant isolation

Execution capacity cũng là ranh giới bảo mật:

- Tách worker identity theo workload class.
- Short-lived credentials và least privilege.
- Isolate build sandboxes.
- Network egress policies.
- Secret mount theo job scope.
- Không tái sử dụng workspace nhạy cảm giữa tenants.
- Resource quotas và process/container limits.
- Audit mọi privileged operation.

Fairness và security cùng quan trọng. Không cho tenant tạo hàng loạt jobs để chiếm worker slots hoặc ép worker thực hiện thao tác ngoài quyền.

## 29. Cost model cho execution capacity

Chi phí execution platform có thể gồm:

- Always-on control plane.
- Warm worker baseline.
- On-demand worker burst.
- Build runner CPU/memory/disk.
- Artifact/cache storage và network.
- Queue broker/database.
- Workflow state store.
- Observability/logging.
- Licenses và managed service fees.

Có thể đo unit economics:

\[
\text{Cost per completed job}
=\frac{\text{Execution platform cost pool}}
{\text{Successful completed jobs}}
\]

Nhưng cần phân tách job classes. Một build nặng và một policy check ngắn không thể so sánh bằng count đơn thuần. Có thể dùng weighted work units hoặc cost per successful provisioning/deployment/build minute.

## 30. Tách platform baseline và variable execution costs

Baseline:

- API/scheduler minimum replicas.
- Queue broker/control plane.
- Minimum warm workers.
- Workflow database.
- Monitoring/alerting.

Variable:

- Burst workers.
- Build minutes.
- Image scanning.
- Artifact storage/transfer.
- Extra workflow executions.
- Peak event capacity.

Dashboard nên hiển thị idle warm capacity và utilization để cân bằng latency với cost. Không scale-to-zero mọi pool nếu startup latency làm vi phạm SLO.

## 31. Admission policy theo workload class

Trước khi nhận job, kiểm tra:

- Actor/team/service được phép gọi operation.
- Job class và priority hợp lệ.
- Per-tenant concurrency/backlog quota.
- Dependency rate/concurrency budget.
- Deadline còn đủ dài.
- Required worker class có capacity.
- Approval/reservation nếu cần.
- Idempotency key và request deduplication.

Admission response nên có request ID, queue class, estimated start/expiry hoặc reason code. Không nhận job rồi để nó nằm trong queue vô thời hạn.

## 32. API và trạng thái job

API có thể cung cấp:

- POST /platform-jobs: submit job.
- GET /platform-jobs/{id}: trạng thái và timeline.
- POST /platform-jobs/{id}/cancel: yêu cầu hủy.
- GET /execution-capacity: trạng thái capacity theo class.
- GET /queues: queue/backlog view theo scope được phép.
- POST /capacity-reservations: đặt trước capacity theo policy.

### Ví dụ job request

~~~json
{
  "jobType": "provision-environment",
  "serviceId": "orders-api",
  "environmentId": "orders-staging",
  "priorityClass": "standard",
  "deadlineAt": "2026-12-01T12:00:00Z",
  "idempotencyKey": "orders-staging-create-v3",
  "requirements": {
    "workerClass": "provisioning",
    "estimatedWorkSeconds": 90
  }
}
~~~

### Ví dụ status response

~~~json
{
  "jobId": "job-4821",
  "state": "queued",
  "queueClass": "provisioning-standard",
  "submittedAt": "2026-12-01T10:00:00Z",
  "estimatedWorkSeconds": 90,
  "deadlineAt": "2026-12-01T12:00:00Z",
  "attempt": 0,
  "reason": null
}
~~~

Ví dụ minh họa. ETA chỉ nên hiển thị khi có mô hình đủ tin cậy; nếu không, hiển thị queue position/oldest age hoặc trạng thái đang chờ.

## 33. Capacity reservation cho peak workloads

Release train, onboarding hoặc security rollout có thể cần capacity chắc chắn:

- Reserved build slots.
- Deployment concurrency window.
- Provisioning worker budget.
- Provider API quota allocation.
- Warm runner pool.
- Scheduled database migration slots.

Reservation record cần owner, job class, amount, region, start/end, expiry và cancellation policy. Reservation không được giữ vô thời hạn; unused reservations phải được release sau window.

Không reserve worker slots mà bỏ qua downstream provider quotas. Một deployment slot không bảo đảm Kubernetes API hoặc registry còn capacity.

## 34. Tình huống thực tế: onboarding burst làm nghẽn IDP

Một công ty onboarding 80 services trong một buổi sáng. IDP có:

- 20 provisioning workers, mỗi job chiếm trung bình 45 giây.
- Cloud API giới hạn 8 create operations đồng thời.
- 12 build runners, mỗi build trung bình 6 phút.
- 40 build jobs được enqueue trong 5 phút.
- Deployment controller dùng chung Kubernetes API với reconciliation.
- Queue scheduler không phân tenant fairness.
- Retry sau provider throttling dùng fixed 5-second delay.
- API trả accepted nhưng không có deadline hoặc queue age.
- Một team gửi 50 preview requests và chiếm gần hết workers.
- Warm worker pool không đủ cho release-critical deployments.

### Nhiệm vụ

1. Ước lượng concurrency/throughput của provisioning và build pools.
2. Xác định bottleneck là worker capacity hay provider API.
3. Thiết kế queue partitions và per-team fairness.
4. Đặt provider concurrency/rate limits.
5. Sửa retry policy để tránh synchronized retry storms.
6. Thiết kế priority cho release-critical deployments.
7. Đặt backlog/deadline limits và admission responses.
8. Tách deployment traffic khỏi reconciliation budget.
9. Lập kế hoạch warm capacity cho onboarding/release window.
10. Chọn SLO và dashboard để phát hiện saturation.

### Một hướng giải quyết tham khảo

Provisioning workers có thể xử lý tối đa lý thuyết khoảng 20/45 = 0.444 jobs/giây nếu mỗi worker luôn bận và không chờ dependency; nhưng cloud API chỉ cho 8 create operations đồng thời nên concurrency gate phải tôn trọng giới hạn này. Build demand là 40 jobs trong 300 giây, tức arrival rate trung bình 0.133 jobs/giây trong cửa sổ; với 6 phút service time, concurrency demand theo Little's Law xấp xỉ 48 jobs. 12 runners không thể xử lý burst này ngay; queue wait sẽ tăng. Cần per-team quotas/weighted fair scheduling để team có 50 previews không chiếm toàn bộ slots; reserved deployment capacity giữ cho release-critical work. Retry dùng exponential backoff với jitter và retry budget. Tách Kubernetes API QPS budget cho deployment và reconciliation. Admission trả queued state cùng oldest age/deadline, reject hoặc expire jobs không còn hữu ích. Warm pool được tăng trước onboarding theo forecast, sau đó scale down theo cooldown. Đo queue wait p95, backlog work seconds, completion rate, provider throttling và deadline misses.

## 35. Lộ trình triển khai execution capacity management

### Giai đoạn 1 — Workload taxonomy và telemetry

- Phân loại API, provisioning, build, deployment, policy, reconcile và cleanup.
- Đo arrival rate, service time, queue wait và resource usage.
- Gắn tenant, job class, priority, deadline và dependency.

### Giai đoạn 2 — Queue và worker isolation

- Tách worker pools theo workload class.
- Partition queues theo bottleneck/tenant.
- Đặt concurrency, rate limits và resource profiles.
- Thiết lập fairness và priority policy.

### Giai đoạn 3 — Admission và resilience

- Backpressure và backlog budgets.
- Retry budget, jitter, idempotency và deadlines.
- Worker leases, checkpoints và dead-letter handling.
- Dependency circuit breakers.

### Giai đoạn 4 — Autoscaling và capacity planning

- Scale theo work backlog, oldest age và saturation.
- Warm pools cho latency-sensitive jobs.
- Forecast peak events và reserved capacity.
- Kiểm soát downstream quotas và cost.

### Giai đoạn 5 — SLO và continuous improvement

- SLO theo job class.
- Queue/worker/dependency dashboards.
- Cost per successful job.
- Fairness, capacity utilization và developer feedback.
- Review workload profiles và limits định kỳ.

~~~mermaid
flowchart LR
    TAX["Workload taxonomy"]
    MEASURE["Arrival, service time, queue and resource metrics"]
    POOLS["Isolated worker pools"]
    ADMIT["Admission, fairness and backpressure"]
    SCALE["Autoscale and reservations"]
    SLO["SLO, cost and DX feedback"]
    TAX --> MEASURE --> POOLS --> ADMIT --> SCALE --> SLO
    SLO -. "revisit profiles and policy" .-> TAX
~~~

## 36. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **Một worker pool cho mọi job.** | Build có thể chặn provisioning và API tasks. | Pool isolation theo workload class. |
| **Chỉ đo CPU.** | Bỏ sót queue wait và dependency throttling. | Đo end-to-end và từng phase. |
| **Sizing theo average jobs/day.** | Không chịu được burst và tail latency. | Peak arrival, service time distribution và headroom. |
| **Queue vô hạn.** | Jobs hết deadline vẫn chiếm storage và gây latency. | Backlog budget, expiry và admission control. |
| **Worker concurrency vượt provider quota.** | Throttling và retry storm. | Per-dependency semaphores/rate limits. |
| **Retry fixed interval.** | Synchronized bursts khi dependency phục hồi. | Exponential backoff, jitter và retry budget. |
| **Không có idempotency.** | Duplicate resources khi retry/worker crash. | Idempotency keys và reconciliation. |
| **Priority do client tự đặt.** | Lạm dụng urgent lane. | Trusted policy mapping và quota. |
| **Không có tenant fairness.** | Một team chiếm hết workers. | Per-tenant limits và weighted scheduling. |
| **Scale theo queue depth duy nhất.** | Job sizes khác nhau làm scale sai. | Estimated work seconds và oldest age. |
| **Scale-to-zero mọi pool.** | Cold-start phá SLO. | Warm baseline theo class. |
| **Không có worker lease/fencing.** | Hai workers cùng thực thi side effects. | Lease, fencing token và idempotency. |
| **Gộp queue time vào execution time.** | Không tìm được bottleneck. | Instrument từng phase. |
| **Không dự phòng failure capacity.** | Mất một phần workers làm queue sụp đổ. | Failure reserve và degraded mode. |

## 37. Checklist vận hành

### Workload và sizing

- [ ] Job classes có workload profile, owner và SLO riêng.
- [ ] Arrival rate, service time, queue wait và throughput được đo.
- [ ] Worker CPU/memory/disk/network được sizing theo job class.
- [ ] Concurrency tính cả downstream provider/API limits.
- [ ] Peak, burst, failure reserve và warm capacity được lập kế hoạch.

### Queue và resilience

- [ ] Queue có backlog/work-time limits và deadline expiry.
- [ ] Tenant fairness, priority và anti-starvation được định nghĩa.
- [ ] Backpressure/admission có reason codes và retry-after.
- [ ] Retry có exponential backoff, jitter và retry budget.
- [ ] Idempotency, checkpoints, leases và fencing bảo vệ side effects.
- [ ] Dead-letter/replay và partial failure có runbook.

### Autoscaling, security và cost

- [ ] Autoscaling theo work backlog, oldest age và saturation.
- [ ] Warm pools/min/max replicas và cooldown có policy.
- [ ] Worker identities, sandbox và network egress được cô lập.
- [ ] Dependency rate/concurrency budgets được quan sát.
- [ ] Cost per completed job được đo theo workload class.
- [ ] SLO, deadline misses, fairness và DX được review định kỳ.

## 38. Ghi nhớ

- **Platform execution capacity** là năng lực tiếp nhận và hoàn thành provisioning, build, deployment, policy, reconciliation và các jobs nền tảng.
- **Control plane, execution plane và application workload plane** có mục tiêu capacity khác nhau; cần isolation để workload nặng không làm nghẽn self-service.
- **Arrival rate, service time, queue wait, concurrency và throughput** là cơ sở lập kế hoạch.
- **Little's Law** liên kết số jobs, throughput và thời gian trong hệ thống; nó không thay thế peak planning và load testing.
- **Worker capacity phải tính theo workload class và work units**, không chỉ job count.
- **Downstream rate/concurrency limits** có thể là bottleneck dù worker CPU còn dư.
- **Backpressure, backlog budgets và deadlines** ngăn queue vô hạn và công việc hết giá trị.
- **Retry cần jitter, retry budget, idempotency và reconciliation** để không khuếch đại outage hoặc tạo duplicate side effects.
- **Fairness, priority, aging và reservations** bảo vệ release-critical jobs mà không để tenant starvation.
- **Autoscaling nên xem estimated backlog, oldest age và dependency health**, đồng thời giữ warm capacity khi SLO yêu cầu.
- **Queue time, execution time và dependency wait** phải được đo riêng để tìm đúng bottleneck.
- **IDP là sản phẩm nội bộ:** execution capacity trực tiếp quyết định tốc độ self-service, độ tin cậy của golden paths và developer experience.

**Câu hỏi tự ôn tập:** Một IDP nhận đồng thời provisioning, build, deployment và reconciliation jobs; một team tạo burst previews, cloud API bắt đầu throttling, retry tăng và release-critical deployments bị chờ. Hãy thiết kế **workload taxonomy, Little's Law/concurrency sizing, queue partitioning, tenant fairness, dependency limits, backpressure, retry/idempotency, warm pools, autoscaling, SLO và cost metrics**. Làm thế nào xác định bottleneck thật và bảo đảm một workload class không làm nghẽn toàn bộ platform?
