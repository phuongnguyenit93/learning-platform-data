# Quản lý năng lực của hệ thống thực thi công việc nền tảng

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai phần mềm qua những lộ trình chuẩn. Để các hành trình này hoàn tất đúng thời hạn, nền tảng cần một hệ thống thực thi công việc nền tảng có đủ năng lực: tiếp nhận request, xếp hàng, lập lịch, chạy worker, gọi API của nhà cung cấp, theo dõi trạng thái và hoàn tất các bước xác minh.

Hệ thống thực thi có thể gồm workflow engine, job queue, controller, worker pool, webhook processor, integration adapter, scheduler và các dịch vụ nền tảng dùng chung. Nhu cầu trên các thành phần này thay đổi theo số lượng team, service, pipeline, đợt release và hoạt động tự động hóa. Nếu năng lực thấp hơn nhu cầu trong thời gian dài, queue backlog tăng, thao tác self-service chậm và SLO suy giảm. Nếu cấp quá nhiều capacity cố định, chi phí compute và vận hành tăng trong khi tài nguyên nhàn rỗi.

Quản lý năng lực cần nối ba góc nhìn: nhu cầu công việc, năng lực xử lý thực tế và mục tiêu trải nghiệm người dùng. Mục tiêu là đáp ứng tải bình thường và đột biến trong giới hạn SLO, chi phí và blast radius đã định, đồng thời có cơ chế giảm tải an toàn khi hệ thống gần bão hòa.

## 1. Xác định phạm vi hệ thống thực thi công việc nền tảng

Trước khi tính capacity, hãy lập inventory các thành phần tham gia xử lý công việc. Một hệ thống IDP thường có nhiều loại tải với đặc tính khác nhau.

| Thành phần | Công việc | Tài nguyên hoặc giới hạn chính |
|---|---|---|
| API/request intake | Tiếp nhận yêu cầu tạo service, provision, deploy hoặc thao tác day-2 | Request rate, CPU, memory, connection pool, API rate limit |
| Workflow engine | Điều phối state machine, timeout, retry và dependency | Workflow concurrency, state storage, scheduler throughput |
| Queue/broker | Lưu công việc chờ xử lý và phân phối cho consumer | Message throughput, partition, storage, queue age |
| Worker pool | Thực thi tác vụ như tạo repository, gọi cloud API, render template | CPU, memory, I/O, concurrency và thời gian chạy |
| Controller/reconciler | So sánh desired state với observed state và thực hiện reconcile | Reconcile rate, API quota, cache, work queue |
| Webhook/event processor | Xác thực, lưu và xử lý event từ hệ thống tích hợp | Ingress rate, deduplication store, queue capacity |
| Integration adapter | Gọi Git, CI/CD, identity, cloud và secret manager | Provider rate limit, connection, retry budget |
| Scheduler | Chọn worker, phân bổ priority và giới hạn tenant | Scheduling throughput, fairness và queue partition |
| State/audit service | Lưu operation state, event, execution record và audit | Database IOPS, write throughput, retention và storage |

Không phải mọi thành phần đều cần autoscale độc lập. Một worker có thể bị giới hạn bởi quota của cloud API chứ không phải CPU; tăng số worker khi provider đã rate-limit chỉ làm retry và queue backlog tăng thêm. Inventory cần ghi rõ bottleneck và dependency của từng workload.

## 2. Phân loại workload theo đặc tính xử lý

Workload classification giúp tránh dùng một cấu hình worker cho mọi công việc. Tác vụ khác nhau về thời gian chạy, độ song song, độ nhạy latency, mức rủi ro và tài nguyên.

| Loại workload | Ví dụ trong IDP | Đặc tính | Chiến lược thực thi |
|---|---|---|---|
| Interactive/short | Tìm catalog, kiểm tra policy, validate request | Cần phản hồi nhanh, thời gian ngắn | API pool có giới hạn và latency SLO |
| Async provisioning | Tạo database, bucket, namespace, repository | Nhiều bước, có thể chờ provider | Durable queue, workflow state và worker pool riêng |
| Deployment/reconciliation | Rollout, sync desired state, kiểm tra health | Lặp lại, phụ thuộc controller và runtime | Controller có concurrency limit và retry có kiểm soát |
| Event processing | Webhook, directory sync, pipeline event | Có burst, duplicate và out-of-order | Queue partition, idempotency và consumer scaling |
| Batch/maintenance | Cleanup, inventory scan, report, backup metadata | Có thể chạy theo lịch, tiêu tốn I/O | Scheduled pool, quota và time window |
| High-risk operation | Restore, rotate credential, thay đổi production | Tác động lớn, có approval và guardrail | Queue riêng hoặc concurrency rất thấp, audit tăng cường |

Tách workload pool theo đặc tính giúp batch job không chiếm worker của thao tác tương tác hoặc incident response. Việc tách có thể ở mức queue, deployment, namespace hoặc resource quota tùy quy mô.

## 3. Đo nhu cầu công việc (demand)

Demand không chỉ là số request HTTP. Với workflow bất đồng bộ, cần đo số operation được tạo, số step phát sinh, thời gian chạy và mức tài nguyên trung bình của mỗi loại.

Các đại lượng hữu ích:

- Arrival rate: số operation hoặc message mới đến trong một đơn vị thời gian.
- Burst size: số operation đến trong một đợt ngắn, ví dụ sau khi mở đợt release.
- Work per operation: số step, API call, CPU-second, memory footprint và I/O.
- Service time: thời gian worker thực sự xử lý, không bao gồm thời gian nằm trong queue.
- Concurrency: số operation đang chạy đồng thời.
- Retry amplification: số lần thực thi phát sinh thêm do lỗi hoặc timeout.
- Fan-out: số tác vụ con được tạo từ một request.
- Peak-to-average ratio: tỷ lệ tải đỉnh so với tải trung bình.

Ví dụ, 100 yêu cầu tạo service có thể tạo ra 100 workflow nhưng mỗi workflow gọi Git provider, registry, cloud API và CI provider. Một yêu cầu tạo service vì vậy có thể tạo hàng chục bước thực thi. Capacity model phải tính theo workload thực tế ở tầng worker và dependency, không chỉ theo số lần người dùng nhấn nút.

## 4. Đo năng lực xử lý (capacity)

Capacity là lượng công việc hệ thống có thể xử lý trong một khoảng thời gian mà vẫn đáp ứng các giới hạn về latency, error rate, tài nguyên và dependency.

Capacity cần được đo theo nhiều chiều:

- Throughput: operation hoặc step hoàn tất mỗi giây/phút.
- Sustainable concurrency: số operation chạy đồng thời trong thời gian dài mà không suy giảm SLO.
- Queue drain rate: tốc độ giảm backlog khi không có thêm tải hoặc khi arrival rate thấp hơn throughput.
- Resource capacity: CPU, memory, disk, network, IOPS và connection pool.
- External capacity: quota, rate limit và concurrency limit của Git/cloud/CI/identity provider.
- State capacity: số workflow active, message retention, database write rate và kích thước execution history.

Không dùng mức sử dụng CPU đơn lẻ làm đại diện cho capacity. Worker có thể CPU thấp nhưng đang chờ API ngoài; queue có thể tăng do database lock; controller có thể chậm vì provider rate limit. Cần đo bottleneck ở từng lớp.

## 5. Dùng định luật Little để hiểu queue và thời gian chờ

Định luật Little mô tả quan hệ giữa số công việc trung bình trong hệ thống, tốc độ đến và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó:

- `L`: số operation trung bình đang ở trong hệ thống (bao gồm chờ và xử lý nếu ranh giới đo bao gồm cả hai).
- `λ`: arrival rate trung bình, ví dụ operation/giây.
- `W`: thời gian trung bình từ khi vào hệ thống đến khi rời hệ thống.

Nếu IDP tiếp nhận trung bình 2 operation mỗi giây và thời gian từ tiếp nhận đến hoàn tất trung bình là 30 giây, số operation trung bình trong hệ thống xấp xỉ 60. Đây là quan hệ trung bình trong điều kiện ổn định; nó không dự báo trực tiếp p95 hoặc hành vi khi queue không ổn định.

Nếu arrival rate liên tục lớn hơn completion rate, backlog tăng và thời gian chờ sẽ kéo dài. Tăng concurrency có thể cải thiện throughput cho đến khi chạm bottleneck ở database, provider quota hoặc resource limit. Sau điểm đó, tăng worker không còn giúp ích và có thể làm tình hình xấu hơn.

## 6. Tách queue wait khỏi execution time

Người dùng cảm nhận tổng thời gian từ lúc gửi request đến khi có kết quả. Để điều tra capacity, cần tách các thành phần thời gian.

| Thành phần | Định nghĩa | Tín hiệu cần theo dõi |
|---|---|---|
| Intake latency | Thời gian xác thực, validate và lưu yêu cầu | API p95/p99, DB write latency |
| Queue wait | Thời gian từ khi enqueue đến khi worker bắt đầu | Queue age, oldest message age |
| Execution time | Thời gian worker thực thi operation | Duration theo job type và provider |
| Dependency wait | Thời gian chờ API ngoài, lock hoặc resource | Provider latency, retry, throttling |
| Verification time | Thời gian kiểm tra hậu điều kiện và health gate | Verification duration, timeout rate |
| End-to-end time | Từ request hợp lệ đến outcome sử dụng được | Journey completion p50/p95/p99 |

Nếu queue wait tăng trong khi execution time ổn định, cần tăng năng lực consumer hoặc điều chỉnh scheduling. Nếu execution time tăng do provider chậm, thêm worker có thể chỉ tăng số request đang chờ ở provider. Nếu intake latency tăng, cần kiểm tra API/database trước khi thay worker pool.

## 7. Ước tính worker concurrency và throughput

Với workload có service time tương đối ổn định, một ước tính ban đầu cho throughput là:

\[
\text{Throughput} \approx \frac{C}{S}
\]

Trong đó `C` là số tác vụ có thể chạy đồng thời và `S` là thời gian xử lý trung bình của một tác vụ. Đây là mô hình đơn giản; thực tế còn phụ thuộc CPU, I/O, provider quota, lock và mức song song bên trong operation.

Ví dụ, nếu một worker pool có 20 slot concurrency và mỗi operation trung bình chiếm slot trong 40 giây, throughput lý thuyết xấp xỉ 0,5 operation/giây. Nếu mỗi operation cần 3 lần gọi cloud API tuần tự, quota provider có thể trở thành bottleneck trước khi worker hết CPU.

Khi sizing, cần dùng phân phối service time thay vì chỉ trung bình. Tác vụ provision database có thể mất 20 giây ở phần lớn trường hợp nhưng kéo dài nhiều phút khi provider đang bận. Tail latency làm slot bị chiếm lâu và giảm throughput thực tế.

## 8. Dự báo nhu cầu theo số lượng developer và hoạt động

Demand forecast nên dựa trên các driver nghiệp vụ có thể quan sát:

- Số developer active và số team onboard mới.
- Số service đang được quản lý và tốc độ tạo service mới.
- Số lần deploy theo ngày/giờ và lịch release.
- Số resource provision, resize, rotate hoặc deprovision.
- Số webhook/event từ Git, CI/CD, identity và cloud.
- Số test environment được tạo tự động.
- Số incident và hoạt động phục hồi trong giai đoạn cao điểm.
- Mức tăng của template, integration và policy complexity.

Không nên dự báo chỉ bằng tăng trưởng headcount. Một thay đổi trong golden path có thể làm số workflow trên mỗi service tăng đáng kể; một đợt migration có thể tạo tải lớn dù số developer không đổi.

Có thể xây dựng ba kịch bản: baseline, expected growth và peak/event. Kịch bản peak cần tính các đợt onboarding, release lớn, backfill sau outage và retry storm. Dùng lịch sử thực tế để hiệu chỉnh mô hình theo mùa vụ và tương quan giữa các loại job.

## 9. Xác định headroom và capacity reserve

Không nên vận hành worker pool ở mức 100% capacity bền vững. Cần headroom để hấp thụ burst, job chạy lâu, node mất hoặc dependency chậm.

Headroom có thể được xác định theo:

- Peak arrival rate so với sustainable throughput.
- Mức concurrency cần để giữ queue age dưới SLO.
- Năng lực còn lại khi mất một node hoặc một worker pool instance.
- Quota còn lại ở provider và API rate limit.
- Dung lượng queue/state storage khi có outage.
- Thời gian cần để autoscaler khởi tạo thêm capacity.

Capacity reserve không nhất thiết là một tỷ lệ CPU cố định. Với workload phụ thuộc cloud API, reserve có thể là quota provider và concurrency budget. Với queue-driven worker, reserve có thể là số slot xử lý có thể khởi động trong thời gian scale-up. Ghi rõ giả định và kiểm thử trong điều kiện một phần capacity bị mất.

## 10. Thiết kế worker pool theo workload class

Tách worker pool giúp giới hạn ảnh hưởng chéo và chọn cấu hình phù hợp.

Ví dụ phân vùng:

| Pool | Công việc | Chính sách |
|---|---|---|
| Interactive | Validate, policy check, thao tác ngắn | Ưu tiên latency thấp, concurrency vừa phải |
| Provisioning | Tạo database, network, bucket, repository | Concurrency theo quota provider và service tier |
| Deployment | Apply release, rollout và health verification | Giới hạn theo cluster/namespace và protected environment |
| Event processing | Webhook, directory sync, catalog event | Partition theo source/tenant, dedup và retry |
| Batch/maintenance | Cleanup, inventory scan, report | Chạy theo lịch, giảm ưu tiên khi giờ cao điểm |
| Recovery/critical | Incident action, credential revoke, recovery workflow | Capacity reserve và quyền ưu tiên có kiểm soát |

Worker pool riêng có thể làm tăng chi phí nhàn rỗi. Có thể dùng chung compute cluster nhưng tách queue, deployment, resource quota và concurrency semaphore. Với workload có yêu cầu cô lập bảo mật cao, dùng node pool hoặc execution environment riêng.

## 11. Autoscaling dựa trên backlog và thời gian chờ

CPU-based autoscaling có thể không phản ánh đúng nhu cầu của worker I/O-bound. Worker có CPU thấp nhưng queue age tăng vì provider response chậm. Với queue-driven system, tín hiệu autoscaling nên gồm:

- Queue depth hoặc backlog theo workload class.
- Age của message lâu nhất.
- Arrival rate và completion rate.
- Số message trên mỗi worker/concurrency slot.
- Worker utilization và thời gian xử lý.
- Provider throttling/error rate và quota còn lại.
- Database connection/IO saturation.

Scale-out khi backlog/queue age tăng và downstream còn capacity. Scale-in khi backlog ổn định thấp, worker rảnh đủ lâu và không có operation quan trọng đang chạy. Cần có min/max replica, cooldown, stabilization window và giới hạn tốc độ scale để tránh dao động.

Autoscaler không nên chỉ nhìn queue depth. Nếu provider đã trả 429 liên tục, tăng worker sẽ tăng áp lực và retry. Khi downstream bão hòa, giảm concurrency hoặc áp dụng backpressure có thể tốt hơn scale-out.

## 12. Đặt concurrency limit theo dependency

Một workflow có thể gọi nhiều provider. Mỗi provider có quota, rate limit và mức chịu tải khác nhau. Cần concurrency budget theo dependency thay vì một giới hạn toàn cục.

Ví dụ:

- Git provider: giới hạn số thao tác tạo repository và webhook registration đồng thời.
- Cloud API: giới hạn theo account, region, resource type và quota.
- Kubernetes API: giới hạn request rate, client-side QPS/burst và số reconcile song song.
- Identity provider: giới hạn provisioning và group lookup để tránh throttling.
- Secret manager: giới hạn issuance/rotation theo tenant hoặc namespace.
- Database: giới hạn connection pool và transaction concurrency.

Một semaphore hoặc token bucket có thể kiểm soát concurrency/rate. Khi nhận 429 hoặc `Retry-After`, worker cần điều chỉnh lịch retry và không tiếp tục tạo request mới với tốc độ cũ. Giới hạn phải được chia sẻ giữa các replica; nếu mỗi worker tự áp một quota riêng mà không có global coordination, tổng tải có thể vượt giới hạn provider.

## 13. Quản lý queue và backpressure

Queue hấp thụ burst nhưng không tạo thêm capacity. Nếu arrival rate dài hạn cao hơn completion rate, queue chỉ trì hoãn thời điểm quá tải biểu hiện ra ngoài.

Backpressure là cơ chế điều tiết tốc độ nhận hoặc phát sinh công việc khi hệ thống không còn khả năng xử lý an toàn. Các biện pháp:

- Trả `429 Too Many Requests` hoặc `503 Service Unavailable` với retry guidance cho request có thể thử lại.
- Giới hạn số workflow pending theo tenant, service hoặc job class.
- Từ chối sớm request vượt quota hoặc không có capacity dự kiến.
- Giảm tốc độ poll/retry và dùng exponential backoff với jitter.
- Tạm dừng consumer hoặc hạ concurrency khi dependency bão hòa.
- Coalesce các event reconcile trùng cho cùng resource nếu semantics cho phép.
- Dùng queue riêng cho critical/recovery work để batch không chiếm hết capacity.

Không nên trả `202 Accepted` cho số lượng công việc vô hạn nếu nền tảng không có giới hạn queue, retention và cơ chế từ chối. ACK tạo kỳ vọng rằng request đã được tiếp nhận và có thể theo dõi.

## 14. Đặt quota và fairness giữa các team

Một team hoặc tenant có thể tạo burst lớn và chiếm worker, làm các team khác phải chờ. Fairness giúp phân bổ capacity theo policy và tránh noisy neighbor.

Các lựa chọn:

- Per-tenant concurrency cap.
- Queue partition theo tenant hoặc project.
- Weighted fair scheduling theo tier hoặc mức cam kết.
- Quota theo loại resource hoặc operation.
- Reservation cho workload critical hoặc incident response.
- Burst allowance có giới hạn và refill theo thời gian.

Quota cần minh bạch trong portal/API. Khi request bị giới hạn, người dùng cần biết quota nào đã chạm, thời điểm có thể thử lại hoặc cách yêu cầu nâng giới hạn. Không nên ưu tiên một team chỉ dựa trên số lượng request; service tier, impact và cam kết nội bộ cần được định nghĩa.

## 15. Thiết kế priority mà không gây starvation

Priority queue giúp công việc khẩn cấp được xử lý trước, nhưng nếu job ưu tiên cao liên tục đến, job bình thường có thể bị đói tài nguyên (starvation).

Một mô hình có thể gồm:

- Critical: revoke credential, incident recovery và hành động giảm tác động đang diễn ra.
- High: production deployment được phê duyệt và thao tác vận hành có thời hạn.
- Normal: provisioning và deployment thường ngày.
- Low: batch report, cleanup không khẩn cấp và inventory scan.

Priority cần có policy xác định ai được gán, dựa trên incident ID hoặc service tier nào và có audit. Dùng aging để tăng dần ưu tiên của job chờ lâu, hoặc reserved capacity để critical work không chiếm toàn bộ pool. Không cho người dùng cuối tự đặt priority cao tùy ý.

## 16. Giới hạn tài nguyên của worker

Worker cần resource request/limit phù hợp với workload. Cấu hình quá thấp gây throttling, OOM kill và retry; cấu hình quá cao gây lãng phí và giảm mật độ worker trên node.

Các giới hạn cần xem xét:

- CPU request/limit và CPU throttling.
- Memory request/limit, heap, cache và peak memory.
- Ephemeral storage, temporary files và artifact staging.
- Network bandwidth và connection count.
- File descriptors, process/thread count và socket limit.
- Database connection pool và transaction duration.
- Container image pull time và startup latency.
- Provider/API rate limit.

Với tác vụ chạy lâu, cần xác định timeout và cancellation semantics. Worker bị timeout nhưng external operation vẫn chạy có thể khiến retry tạo thao tác trùng. Cần lưu external operation ID và kiểm tra trạng thái trước khi retry.

## 17. Tránh retry storm và khuếch đại tải

Retry có thể biến một lỗi dependency nhỏ thành quá tải toàn hệ thống. Ví dụ cloud API chậm khiến worker timeout; mỗi workflow retry ba lần; queue backlog tăng; worker scale-out làm số request tới cloud API tăng tiếp.

Các biện pháp:

- Exponential backoff và jitter.
- Retry budget theo dependency và operation class.
- Phân loại lỗi retryable và permanent.
- Circuit breaker khi dependency liên tục lỗi.
- Giới hạn concurrency trong trạng thái degraded.
- Dead-letter queue cho poison job.
- Idempotency key và kiểm tra external operation trước khi retry.
- Giảm tốc độ tạo job mới khi backlog vượt ngưỡng.

Không retry mọi lỗi 4xx hoặc policy denial. Retry chỉ có ích khi lỗi có thể tự phục hồi; nếu cấu hình sai hoặc thiếu quyền, cần trả lỗi rõ để người dùng hoặc operator sửa nguyên nhân.

## 18. Đặt timeout theo từng bước và deadline tổng

Một workflow dài nên có timeout theo step và deadline end-to-end. Nếu chỉ có timeout tổng, một bước có thể giữ worker quá lâu; nếu mỗi step tự retry vô hạn, workflow có thể không bao giờ kết thúc.

Thiết kế cần:

- Timeout connect/read cho từng API dependency.
- Step deadline và giới hạn retry.
- Workflow deadline theo loại operation.
- Cancellation propagation đến worker và provider nếu hỗ trợ.
- Ghi trạng thái `timed_out`, `cancel_requested` hoặc `partially_completed`.
- Xác minh side effect trước khi đánh dấu thất bại cuối cùng.

Timeout cần dựa trên phân phối thực tế và contract của provider. Không nên đặt timeout thấp hơn thời gian hoàn tất bình thường của resource type; cũng không nên giữ worker vô hạn chỉ vì provider không trả kết quả.

## 19. Tách năng lực control plane và execution plane

IDP có thể tách control plane (portal, API, policy, catalog, scheduler) khỏi execution plane (worker, runner, controller thực thi). Việc tách giúp bảo vệ khả năng tiếp nhận và quan sát ngay cả khi tác vụ provisioning đang quá tải.

Control plane cần capacity cho:

- Đăng nhập, xem catalog và trạng thái operation.
- Nhận request, validate và authorize.
- Tra cứu metadata và hiển thị queue status.
- Điều phối và quản lý quota.

Execution plane cần capacity cho:

- Provision, deploy, reconcile và cleanup.
- Tích hợp Git/CI/cloud/identity/secret manager.
- Retry, polling và verification.
- Batch job, maintenance và recovery action.

Khi execution plane bão hòa, control plane vẫn nên cho phép người dùng xem trạng thái, hủy yêu cầu nếu an toàn hoặc nhận thông báo backpressure. Không nên để worker hết connection database khiến portal và API read-only cũng không hoạt động.

## 20. Dự phòng và khả năng chịu lỗi khi mất capacity

Capacity plan cần xem xét tình huống một phần hệ thống bị mất:

- Một worker node hoặc availability zone ngừng hoạt động.
- Một queue partition không khả dụng.
- Database chuyển primary hoặc connection pool giảm.
- Provider API bị throttling hoặc outage.
- Một tenant tạo burst lớn.
- Một worker pool bị lỗi do image hoặc deployment mới.

Có thể dùng replica đa vùng, worker pool dự phòng, queue replication và capacity reserve. Tuy nhiên, nhiều replica không giúp ích nếu tất cả cùng phụ thuộc một quota hoặc database duy nhất. Cần xác định failure domain và thử nghiệm failover.

Trong degraded mode, ưu tiên các chức năng quan trọng: xem trạng thái, thu hồi credential, xử lý incident và thao tác recovery. Có thể tạm hoãn batch, report hoặc provisioning không khẩn cấp. Chính sách degraded mode cần được công bố và audit.

## 21. Đo capacity bằng SLI/SLO của workflow

Capacity nên được đánh giá theo ảnh hưởng đến người dùng, không chỉ phần trăm sử dụng tài nguyên.

Các SLI hữu ích:

- Queue age p95/p99 theo workload class.
- Tỷ lệ workflow hoàn tất trong deadline.
- End-to-end completion time của journey như tạo service hoặc deploy.
- Queue backlog và tốc độ drain.
- Worker saturation và concurrency utilization.
- Retry/throttling rate theo provider.
- Tỷ lệ operation bị từ chối do quota/backpressure.
- Tỷ lệ partial failure và workflow cần can thiệp thủ công.

Ví dụ SLO minh họa:

| Workload | SLI | Mục tiêu minh họa |
|---|---|---|
| Interactive validation | API latency p95 | Dưới 500 ms |
| Standard provisioning | Workflow completion | 95% hoàn tất trong 10 phút |
| Deployment orchestration | Queue wait p95 | Dưới 60 giây |
| Credential revoke | Time to enforce revocation | 99% hoàn tất trong 2 phút |
| Cleanup | Resource teardown | 99% tài nguyên test được dọn trong 30 phút sau khi kết thúc |

Các con số phải được hiệu chỉnh theo baseline và contract thực tế. Một SLO về queue wait không thay thế SLO end-to-end; operation có thể vào worker nhanh nhưng bị provider chậm trong nhiều phút.

## 22. Theo dõi saturation và tín hiệu cảnh báo sớm

Saturation cho biết hệ thống đang gần chạm giới hạn ở đâu. Một số tín hiệu sớm:

- Queue age tăng liên tục trong khi completion rate không tăng.
- Backlog/worker tăng và số worker đã chạm max replica.
- CPU throttling hoặc memory pressure tăng.
- Database connection pool gần đầy, lock wait hoặc IOPS cao.
- Provider 429/5xx tăng và retry budget bị tiêu thụ.
- Workflow active state tăng nhanh hoặc execution history storage gần đầy.
- Job duration p95 tăng dù arrival rate không đổi.
- Số operation timed out hoặc partial completion tăng.

Alert nên có ngưỡng theo workload class và service tier. Queue batch có thể chấp nhận age dài hơn interactive provisioning; credential revoke cần ngưỡng nghiêm ngặt hơn. Kết hợp symptom alert như journey completion SLO với cause alert như provider throttling để người trực xác định hành động.

## 23. Dự báo chi phí và đơn vị tiêu thụ

Chi phí hệ thống thực thi gồm compute, memory, storage, network, database, message broker, logging, monitoring và chi phí API/provider nếu có. Cần hiểu chi phí theo workload để biết tăng capacity ở đâu và ai tạo ra nhu cầu.

Đơn vị tiêu thụ có thể là:

- Chi phí trên mỗi workflow hoàn tất.
- Chi phí trên mỗi service onboard.
- Chi phí trên mỗi deployment.
- Chi phí trên mỗi giờ ephemeral environment.
- Chi phí trên mỗi nghìn webhook/event.
- Chi phí trên mỗi tenant hoặc service tier.

Ví dụ, nếu một worker pool tốn 1.000 đơn vị chi phí/tháng và hoàn tất 20.000 workflow, chi phí đơn giản là 0,05 đơn vị/workflow. Tuy nhiên, cần phân bổ chi phí shared infrastructure, idle reserve, retry và job thất bại. Không nên so sánh team chỉ dựa trên tổng chi phí nếu workload và mức dịch vụ khác nhau.

Showback giúp team nhìn thấy mức sử dụng; chargeback có thể phân bổ chi phí thực tế theo policy tài chính. Cần ghi rõ phương pháp phân bổ và phần chi phí nền tảng dùng chung.

## 24. Tối ưu capacity mà không làm giảm độ tin cậy

Một số hướng tối ưu:

- Giảm số lần gọi provider bằng batching hoặc cache metadata có TTL phù hợp.
- Coalesce reconcile event trùng cho cùng resource.
- Chạy song song các step độc lập nhưng giữ concurrency cap.
- Dùng worker image nhẹ và startup nhanh.
- Tách queue theo workload class để tránh head-of-line blocking.
- Dùng backoff và circuit breaker thay vì retry dày.
- Điều chỉnh resource request/limit theo profiling thực tế.
- Dọn workflow history và artifact theo retention policy.
- Dùng autoscaling theo queue age/backlog và downstream capacity.
- Tái sử dụng connection pool có giới hạn thay vì tạo connection liên tục.

Không tối ưu bằng cách bỏ qua validation, policy, audit hoặc health gate. Một thao tác nhanh nhưng tạo tài nguyên sai, cấp quyền rộng hoặc cần rollback thường có chi phí tổng thể cao hơn.

## 25. Kiểm thử capacity và load trước khi mở rộng

Capacity testing cần mô phỏng tải thực tế và các failure mode, không chỉ gửi request đơn giản đến một endpoint.

Các loại kiểm thử:

- **Load test:** tải dự kiến trong điều kiện bình thường.
- **Stress test:** tăng tải đến khi SLO suy giảm để tìm giới hạn.
- **Spike test:** burst ngắn như sau một đợt release hoặc onboarding.
- **Soak test:** tải kéo dài để phát hiện memory leak, queue growth hoặc storage exhaustion.
- **Failover test:** mất node, queue partition hoặc provider dependency.
- **Retry storm test:** dependency trả lỗi và worker thực hiện retry.
- **Noisy neighbor test:** một tenant tạo burst để kiểm tra fairness và isolation.

Đo throughput, queue age, completion latency, error rate, resource utilization, provider throttling và chi phí. Dữ liệu test cần synthetic; tài nguyên tạo ra phải có owner, TTL và cleanup workflow. Không chạy stress test vào production dependency nếu chưa có phạm vi và approval phù hợp.

## 26. Quy trình capacity planning định kỳ

Capacity planning nên là hoạt động liên tục, gắn với thay đổi sản phẩm và tăng trưởng usage.

Một chu kỳ tham khảo:

1. Thu thập arrival rate, service time, queue age, concurrency và resource metrics.
2. Phân loại workload và xác định bottleneck theo dependency.
3. So sánh demand hiện tại với sustainable capacity và SLO.
4. Dự báo baseline, expected growth và peak scenarios.
5. Xác định headroom, quota provider và failure reserve.
6. Chọn giải pháp: scale, partition, tối ưu code, tăng quota hoặc backpressure.
7. Ước tính chi phí và phân bổ owner.
8. Kiểm thử trong staging/load environment.
9. Triển khai theo giai đoạn và quan sát SLI/SLO.
10. Cập nhật forecast và capacity assumptions sau mỗi thay đổi lớn.

Capacity review nên diễn ra trước các sự kiện như onboarding nhiều team, migration nền tảng, mở region mới hoặc thay đổi workflow tạo thêm nhiều step.

## 27. Ví dụ: scale workflow engine khi số lượng service tăng

Một IDP hiện xử lý trung bình 600 workflow provisioning mỗi giờ. Mỗi workflow chiếm worker slot trung bình 45 giây; giờ cao điểm có thể đạt 1.200 workflow/giờ. Worker pool có 12 slot concurrency và provider cloud cho phép tối đa 30 request đồng thời trong project.

Ở tải trung bình, arrival rate là khoảng 0,167 workflow/giây. Với service time 45 giây, concurrency trung bình theo mô hình Little xấp xỉ 7,5 operation. Pool 12 slot có headroom vừa phải. Trong giờ cao điểm, arrival rate tăng lên khoảng 0,333 workflow/giây; nhu cầu concurrency trung bình có thể lên khoảng 15 slot nếu service time giữ nguyên. Pool 12 slot không đủ để duy trì queue age mục tiêu.

Nhóm không tăng worker vô hạn. Họ kiểm tra cloud API quota, database connection và loại operation. Sau load test, pool được mở rộng lên 20 slot, dưới giới hạn 30 request đồng thời của provider; concurrency semaphore theo resource type ngăn một loại API chiếm hết quota. Autoscaler dựa trên queue age và backlog, có max replica và cooldown. Batch cleanup chạy ở pool ưu tiên thấp; incident recovery có reserved slot.

Dashboard theo dõi queue wait p95, completion time, provider 429, worker utilization và cost per workflow. Khi provider bắt đầu throttling, autoscaler ngừng scale-out và giảm concurrency, đồng thời backoff retry. Sau triển khai, nhóm xác minh provisioning SLO đạt trong giờ cao điểm và chi phí trên mỗi workflow nằm trong ngân sách.

## 28. Mẫu rà soát năng lực hệ thống thực thi

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Workload inventory | Những loại job, workflow, event và controller nào đang chạy? |
| Demand | Arrival rate, burst, fan-out, retry và service time là bao nhiêu? |
| Capacity | Throughput bền vững, concurrency và queue drain rate là gì? |
| Dependency | Provider quota, database, broker và API rate limit giới hạn ở đâu? |
| Queue | Queue age, backlog, retention và partition được theo dõi thế nào? |
| Worker pools | Workload class nào cần pool hoặc concurrency riêng? |
| Autoscaling | Scale signal, min/max, cooldown và downstream guardrail là gì? |
| Fairness | Tenant quota, priority, aging và reserved capacity được áp dụng ra sao? |
| Backpressure | Khi bão hòa, request được giới hạn, từ chối hoặc trì hoãn thế nào? |
| Resource limits | CPU, memory, I/O, connection và timeout có phù hợp không? |
| Reliability | SLO, headroom, failure reserve và degraded mode là gì? |
| Cost | Chi phí trên mỗi workflow/service/deploy được tính thế nào? |
| Testing | Load, spike, soak, failover và noisy-neighbor test được thực hiện ra sao? |
| Operations | Alert, runbook, capacity review và owner đã được xác định chưa? |

Quản lý năng lực của hệ thống thực thi công việc nền tảng giúp IDP duy trì trải nghiệm tự phục vụ khi số lượng developer, service và workflow tăng lên. Khi demand được đo theo loại công việc, capacity được đánh giá qua throughput và queue latency, còn autoscaling, quota, fairness và backpressure được phối hợp với SLO và chi phí, nền tảng có thể hấp thụ burst mà không để một workload hoặc dependency làm suy giảm toàn bộ hệ thống.
