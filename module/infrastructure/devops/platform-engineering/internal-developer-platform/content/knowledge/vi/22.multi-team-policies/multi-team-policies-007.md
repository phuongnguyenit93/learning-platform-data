# Ngăn một nhóm gây cạn tài nguyên hoặc làm gián đoạn nhóm khác

## Nhiều nhóm dùng chung nền tảng cần có giới hạn và cơ chế công bằng

Internal Developer Platform (IDP) thường phục vụ nhiều team, product và tenant trên cùng control plane, Kubernetes cluster, cloud account, database, network, CI runner, artifact registry và observability backend. Dùng chung hạ tầng giúp giảm chi phí và tăng tốc cung cấp năng lực, nhưng cũng tạo ra rủi ro một nhóm tiêu thụ quá nhiều tài nguyên hoặc tạo quá nhiều request khiến nhóm khác bị chậm, lỗi hoặc mất khả năng triển khai.

Hiện tượng một workload hoặc tenant ảnh hưởng tiêu cực tới tenant khác thường được gọi là noisy neighbor. Nguyên nhân có thể là một batch job chiếm CPU và memory, một pipeline tạo hàng nghìn build đồng thời, một service phát sinh quá nhiều request, một tenant lưu log không giới hạn, hoặc một controller retry liên tục khi dependency gặp lỗi. Sự cố không nhất thiết xuất phát từ hành vi cố ý; cấu hình sai, traffic tăng đột biến hoặc vòng lặp tự động cũng có thể gây cạn tài nguyên.

Ngăn một nhóm gây cạn tài nguyên là bài toán kết hợp giữa capacity planning, quota, admission control, scheduling, rate limiting, isolation, observability và incident response. Mục tiêu không phải cấm sử dụng tài nguyên, mà bảo đảm mỗi nhóm có phần capacity phù hợp, có thể mở rộng theo policy và không làm mất khả năng phục vụ của các nhóm còn lại.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, policy đa nhóm cần được áp dụng xuyên suốt từ lúc developer tạo request, workflow xếp hàng, provisioner cấp tài nguyên, runtime thực thi cho tới khi cost và usage được báo cáo. Nếu chỉ đặt quota ở một lớp, workload có thể làm nghẽn lớp khác như API gateway, queue, database connection pool hoặc network.

Một mô hình bảo vệ cần trả lời:

- Những tài nguyên dùng chung nào có nguy cơ bị một tenant chiếm hết?
- Mức tiêu thụ nào được tính theo request, usage, concurrency hay capacity reservation?
- Quota được áp dụng ở organization, tenant, product, team, service và workload ra sao?
- Khi vượt giới hạn, request bị từ chối, xếp hàng hay giảm ưu tiên?
- Workload quan trọng được bảo vệ thế nào khi hệ thống quá tải?
- Làm sao phân biệt burst hợp lệ với hành vi gây cạn tài nguyên?
- Ai có quyền nâng quota, tạo exception và xử lý sự cố?
- Sau khi sự cố kết thúc, làm sao khôi phục fairness mà không gây thêm overload?

## Hiểu các dạng cạn tài nguyên và ảnh hưởng chéo

### Noisy neighbor không chỉ là CPU

Một nhóm có thể gây ảnh hưởng qua nhiều loại tài nguyên:

| Tài nguyên | Dấu hiệu tiêu thụ quá mức | Ảnh hưởng tới nhóm khác |
|---|---|---|
| CPU | CPU usage cao, throttling, run queue dài | Request latency tăng, worker xử lý chậm |
| Memory | Working set tăng, OOM kill, cache chiếm hết | Pod restart, node pressure, workload bị evict |
| Storage capacity | Volume đầy, object tăng không kiểm soát | Ghi dữ liệu thất bại, backup không hoàn tất |
| Storage IOPS/throughput | Read/write burst hoặc latency cao | Database và workload khác bị chậm |
| Network bandwidth | Egress/ingress lớn, packet loss | Timeout, queueing và giảm throughput |
| Connections | Cạn DB connection, file descriptor hoặc socket | Request mới không được phục vụ |
| API rate | Gọi control plane/cloud API quá nhanh | Throttling, quota provider bị dùng hết |
| Queue capacity | Message backlog và consumer lag | Workflow của tenant khác phải chờ |
| CI concurrency | Nhiều build/runner chiếm worker | Pipeline quan trọng bị xếp hàng |
| Control plane | Quá nhiều object, watch hoặc reconciliation | API server và controller chậm |
| Observability | Log/trace/metric volume tăng mạnh | Ingestion chậm, chi phí tăng, tín hiệu quan trọng bị mất |

CPU và memory thường dễ quan sát, nhưng các nút thắt như connection pool, IOPS, API rate và queue partition có thể gây gián đoạn dù node vẫn còn CPU. Vì vậy, cần inventory các shared bottleneck thay vì chỉ đặt giới hạn compute.

### Phân biệt capacity exhaustion và contention

Capacity exhaustion xảy ra khi tổng nhu cầu vượt năng lực cung cấp, ví dụ storage pool đã đầy. Contention xảy ra khi nhiều workload tranh chấp cùng một tài nguyên, dù tổng capacity chưa cạn; ví dụ một workload có burst lớn làm tăng latency của disk hoặc network.

Hai tình huống cần biện pháp khác nhau:

- Exhaustion cần giới hạn tổng, mở rộng capacity hoặc giảm nhu cầu.
- Contention cần scheduling, isolation, shaping, reservation hoặc phân tách workload.

### Ảnh hưởng trực tiếp và gián tiếp

Một tenant có thể không trực tiếp sử dụng CPU của tenant khác nhưng vẫn gây ảnh hưởng qua dependency chung. Ví dụ:

- Pipeline tạo quá nhiều image khiến artifact registry bị đầy.
- Một service ghi log quá lớn làm observability ingestion chậm.
- Controller retry cloud API liên tục khiến account-wide rate limit bị chạm.
- Batch job tạo nhiều connection làm database pool cạn.
- Một tenant tạo nhiều namespace khiến catalog, policy evaluation và Kubernetes API tăng tải.

Do đó, quota cần được đặt ở cả resource plane lẫn control plane. Một request tạo workload nhỏ vẫn có thể kích hoạt nhiều API call, policy evaluation và event.

### Blast radius và failure domain

Blast radius là phạm vi bị ảnh hưởng khi một thành phần hoặc tenant gặp lỗi. Nếu mọi team dùng chung một cluster, database, queue hoặc cloud credential, một sự cố có thể lan rộng. Có thể giảm blast radius bằng:

- Namespace, project hoặc account riêng.
- Queue partition hoặc worker pool riêng.
- Connection pool và rate limit theo tenant.
- Resource quota và priority class.
- Cluster hoặc node pool riêng cho workload quan trọng.
- Circuit breaker và bulkhead giữa dependency.

Không cần tách mọi thứ thành hạ tầng riêng. Cần chọn lớp cô lập theo mức độ rủi ro, chi phí và khả năng vận hành.

## Xây dựng mô hình quota phân cấp

### Quota giới hạn mức sử dụng trong một phạm vi

Quota là giới hạn lượng tài nguyên hoặc hoạt động mà một đơn vị được phép sử dụng trong một khoảng thời gian hoặc tại một thời điểm. Ví dụ:

- Tổng vCPU được cấp cho tenant.
- Số namespace hoặc database được tạo.
- Số build đồng thời của team.
- Số request mỗi phút cho một API.
- Dung lượng storage tối đa của service.
- Số workflow đang chạy của một tenant.

Quota cần gắn với resource dimension và scope cụ thể. Giới hạn 100 CPU-hours mỗi ngày khác với giới hạn 20 vCPU đồng thời. Giới hạn 1.000 API request/phút khác với giới hạn 10 operation đang chạy.

### Quota ở nhiều cấp

Một mô hình phân cấp có thể gồm:

- Organization: giới hạn tổng capacity hoặc chi phí.
- Tenant/product: phần capacity được phân bổ.
- Team: giới hạn sử dụng trong product.
- Service: giới hạn theo workload và criticality.
- Environment: giới hạn riêng cho production, staging, development hoặc preview.
- Operation: giới hạn burst, concurrency và retry.

Ví dụ, organization có pool 500 vCPU; tenant-commerce được phân bổ tối đa 180 vCPU; team-orders có 70 vCPU; orders-api production có request budget riêng và preview environment có quota nhỏ hơn.

Khi cấp resource, Platform cần kiểm tra tất cả ancestor quota liên quan. Một team còn quota không có nghĩa product hoặc organization còn capacity. Ngược lại, tenant có quota tổng nhưng một team con đã chạm quota thì request của team đó vẫn phải bị giới hạn.

### Hard quota và soft quota

Hard quota là giới hạn không được vượt trong điều kiện bình thường. Khi chạm hard quota, request mới bị từ chối hoặc phải chờ capacity được giải phóng.

Soft quota là ngưỡng cảnh báo hoặc ngưỡng khuyến nghị. Có thể cho phép vượt tạm thời trong một khoảng thời gian, nhưng cần alert, owner và chính sách xử lý.

Ví dụ:

| Loại | Ngưỡng minh họa | Hành vi |
|---|---:|---|
| Soft CPU allocation | 70 vCPU | Cảnh báo owner và hiển thị forecast |
| Hard CPU allocation | 80 vCPU | Không cấp thêm request vượt giới hạn |
| Burst allowance | 10 vCPU trong 15 phút | Cho phép spike ngắn nếu pool có capacity |
| Storage hard limit | 2 TB | Từ chối mở rộng volume nếu không có approval |

Soft quota không nên bị coi là hard quota trong code. Nếu hệ thống chỉ hiển thị cảnh báo nhưng không có owner xử lý, soft quota có thể trở thành một giới hạn vô nghĩa.

### Quota theo rate, concurrency và tổng lượng

Các giới hạn thường bị nhầm lẫn:

- **Rate limit**: số request trong một đơn vị thời gian.
- **Concurrency limit**: số công việc đồng thời.
- **Capacity quota**: tổng tài nguyên được giữ hoặc cấp.
- **Usage budget**: lượng tiêu thụ tích lũy trong kỳ.
- **Object quota**: số lượng resource/object được tạo.

Ví dụ, một team có thể được phép tạo 100 workspace trong tháng nhưng chỉ chạy tối đa 10 workspace đồng thời. Một pipeline có thể tạo 20 build/phút nhưng không chạy quá 5 build cùng lúc.

### Reservation, limit và burst

Reservation dành trước capacity cho một workload hoặc tenant. Limit đặt mức tối đa. Burst cho phép sử dụng vượt mức cơ bản trong một thời gian ngắn nếu pool còn tài nguyên.

Ví dụ:

- Guaranteed reservation: 20 vCPU cho service critical.
- Baseline limit: 40 vCPU.
- Burst ceiling: 50 vCPU trong 10 phút.
- Organization hard cap: 500 vCPU.

Reservation giúp bảo vệ workload quan trọng nhưng có thể tạo idle capacity. Cần theo dõi utilization và review định kỳ để tránh giữ capacity mà không sử dụng.

### Quota phải có owner và vòng đời

Mỗi quota nên có:

- Scope và resource dimension.
- Giá trị, đơn vị và cửa sổ thời gian.
- Loại hard/soft/reservation/burst.
- Owner chịu trách nhiệm.
- Nguồn cấp và approval reference.
- Ngày hiệu lực và ngày hết hạn nếu là exception.
- Usage hiện tại và thời điểm cập nhật.
- Lịch sử thay đổi.

Không nên tạo quota exception vô thời hạn mà không có owner. Khi team đổi tenant hoặc service decommission, quota cần được rà soát và giải phóng.

## Admission control trước khi cấp tài nguyên

### Kiểm tra request trước khi đưa vào hệ thống

Admission control quyết định request có được tiếp nhận hoặc thực thi dựa trên policy và capacity. Nó có thể kiểm tra:

- Danh tính và membership.
- Tenant, team và service ownership.
- Resource type, size và environment.
- Quota hiện tại và capacity còn lại.
- Budget hoặc spending guardrail.
- Priority và workload criticality.
- Policy về region, data classification và isolation.
- Số operation đang chạy và dependency health.

Admission control nên được thực hiện trước side effect. Nếu request chưa đủ điều kiện, trả lý do rõ ràng để developer có thể thay đổi size, chọn môi trường khác hoặc yêu cầu quota increase.

### Admission không chỉ là kiểm tra quota một lần

Giữa thời điểm kiểm tra và lúc cấp resource, request khác có thể tiêu thụ phần capacity còn lại. Đây là race condition.

Có thể xử lý bằng:

- Reservation record được tạo atomically.
- Transaction hoặc compare-and-swap trên quota counter.
- Lease có thời hạn cho capacity reservation.
- Queue và scheduler quyết định tuần tự.
- Recheck trước bước thực thi nếu reservation hết hạn.

Không nên thực hiện SELECT usage, so sánh với limit rồi tạo resource mà không có cơ chế atomic reservation. Hai request đồng thời có thể cùng thấy còn capacity và vượt quota.

### Admission theo dependency health

Khi database hoặc cloud API đang bị quá tải, Platform có thể tạm giảm hoặc dừng nhận request mới cho loại resource phụ thuộc vào thành phần đó. Đây là load shedding có chủ đích.

Ví dụ:

- Khi cloud API trả 429, giảm concurrency provisioner.
- Khi queue lag vượt ngưỡng, tạm dừng nhận preview request.
- Khi database connection pool gần cạn, từ chối tác vụ reporting nặng.
- Khi artifact registry lỗi, giữ pipeline ở trạng thái waiting thay vì retry dồn dập.

Admission control cần phân biệt request critical với best-effort. Một incident rollback có thể được ưu tiên hơn việc tạo workspace mới.

### Lý do từ chối và retry guidance

Response nên chỉ ra:

- Quota nào đã chạm.
- Usage hiện tại và limit.
- Scope bị áp dụng.
- Thời điểm có thể thử lại nếu là rate limit.
- Cách yêu cầu quota increase.
- Request ID hoặc operation ID.

Không nên trả lỗi chung như “platform unavailable” cho mọi trường hợp. Thông tin rõ giúp developer không retry liên tục và giúp Platform giảm tải.

## Scheduling công bằng và ưu tiên workload

### Fair scheduling

Fair scheduling phân chia năng lực xử lý giữa nhiều tenant hoặc queue theo chính sách. Thay vì để tenant có nhiều request chiếm toàn bộ worker, scheduler có thể luân phiên hoặc phân bổ concurrency theo trọng số.

Các cách thường dùng:

- Round-robin giữa tenant.
- Weighted fair queueing.
- Per-tenant concurrency cap.
- Deficit round robin cho job có thời gian xử lý khác nhau.
- Separate queue cho priority class.
- Reservation cho workload cần SLA.

Ví dụ, ba team có trọng số 5:3:2 có thể được chia capacity worker tương ứng khi cùng có backlog. Trọng số phải được công bố và review theo mức độ quan trọng, không chỉ theo số lượng request.

### Priority class

Có thể phân loại workload:

- Critical production recovery.
- Production deployment thường lệ.
- Platform maintenance.
- Staging/test.
- Development workspace.
- Preview/batch/best-effort.

Priority cao hơn có thể được xử lý trước khi capacity khan hiếm. Tuy nhiên, cần tránh starvation của queue ưu tiên thấp. Có thể dùng aging để request chờ lâu dần được tăng ưu tiên hoặc dành một phần capacity tối thiểu cho best-effort.

### Không dùng priority để bỏ qua mọi quota

Một request critical có thể được ưu tiên scheduling nhưng vẫn cần giới hạn bảo vệ organization. Nếu priority cao có thể vượt mọi quota, nhiều nhóm sẽ gắn nhãn critical để được ưu tiên.

Nên định nghĩa:

- Ai được gán priority.
- Điều kiện và evidence cần có.
- Resource/action nào được ưu tiên.
- Mức capacity có thể reserve.
- Thời hạn priority.
- Audit và review sau khi sử dụng.

### Queue isolation

Một queue dùng chung có thể bị tenant gửi nhiều message chiếm backlog hoặc partition. Có thể dùng:

- Queue/partition theo tenant hoặc priority.
- Per-tenant message quota.
- Consumer concurrency cap.
- Fair polling.
- Dead-letter và retry queue riêng.
- Backpressure khi backlog vượt ngưỡng.

Nếu dùng queue riêng hoàn toàn cho mọi tenant, chi phí vận hành có thể tăng. Có thể bắt đầu bằng logical partition và consumer fairness, sau đó tách queue vật lý cho tenant critical hoặc workload có đặc tính khác biệt.

## Giới hạn request và bảo vệ control plane

### Rate limiting theo nhiều chiều

Rate limit có thể áp dụng theo:

- Principal hoặc user.
- Tenant hoặc team.
- Integration/client ID.
- API endpoint và operation type.
- Resource hoặc service.
- IP/network source như tín hiệu bổ sung.

Một giới hạn toàn cục không đủ khi một tenant có thể dùng hết token bucket. Nên có cả global limit và per-tenant limit để bảo vệ hệ thống và giữ fairness.

### Token bucket và leaky bucket

Token bucket cho phép burst trong giới hạn token tích lũy. Khi request tới, hệ thống tiêu thụ token; nếu không còn token, request bị delay hoặc từ chối. Leaky bucket xử lý request theo tốc độ ổn định, làm phẳng burst.

Ví dụ token bucket:

~~~text
capacity = 100 tokens
refill = 20 tokens/second
request cost = 1 token
~~~

Tenant có thể gửi burst tối đa 100 request nếu bucket đầy, sau đó duy trì trung bình 20 request/giây. Với thao tác provisioning nặng, request cost có thể lớn hơn 1 token theo resource size hoặc số bước workflow.

Rate limit cần gắn với operation cost. Một API đọc catalog và một API tạo cluster không nên tiêu thụ cùng một token cost nếu mức tài nguyên khác nhau đáng kể.

### Bảo vệ API và database

Control plane cần giới hạn:

- Request body size và pagination.
- Query complexity và thời gian query.
- Số connection theo tenant/service.
- Số operation đang chạy.
- Số subscription/watch.
- Retry và timeout.
- Batch size.
- Concurrent schema validation hoặc policy evaluation.

Database có thể dùng connection pool riêng hoặc pool có giới hạn theo workload class. Reporting và search query nặng không nên chiếm hết connection cần cho provisioning và authorization.

### Circuit breaker và load shedding

Circuit breaker tạm ngừng gọi dependency khi lỗi liên tục vượt ngưỡng. Sau thời gian cooldown, hệ thống thử lại có kiểm soát. Load shedding chủ động từ chối hoặc giảm request ít quan trọng khi capacity sắp cạn.

Hai cơ chế giúp tránh retry storm và bảo vệ phần còn khỏe. Khi circuit mở, response cần thông báo retry-after hoặc trạng thái pending phù hợp; không nên khiến client retry ngay lập tức.

## Cô lập tài nguyên ở runtime

### Kubernetes ResourceQuota và LimitRange

Trong Kubernetes, ResourceQuota giới hạn tổng resource trong namespace, ví dụ CPU, memory, số Pod, Service, PVC hoặc object. LimitRange đặt default request/limit và giới hạn cho từng container hoặc Pod.

Ví dụ minh họa:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-orders-quota
  namespace: team-orders
spec:
  hard:
    requests.cpu: "40"
    requests.memory: 80Gi
    limits.cpu: "80"
    limits.memory: 160Gi
    persistentvolumeclaims: "20"
    pods: "100"
~~~

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-limits
  namespace: team-orders
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "2"
        memory: 2Gi
      max:
        cpu: "8"
        memory: 16Gi
~~~

Các giá trị chỉ là ví dụ. ResourceQuota và LimitRange không tự bảo đảm performance isolation tuyệt đối; node-level contention, storage, network và shared control plane vẫn cần kiểm soát riêng.

### Requests, limits và throttling

CPU request giúp scheduler đặt Pod trên node có đủ allocatable capacity. CPU limit giới hạn mức CPU tối đa; workload có thể bị throttling khi vượt. Memory limit là ngưỡng quan trọng; container vượt giới hạn có thể bị OOM kill.

Đặt request quá thấp khiến scheduler overpack node và workload thiếu tài nguyên. Đặt request quá cao làm capacity bị giữ chỗ và gây lãng phí. Đặt limit không phù hợp có thể gây throttling hoặc OOM.

Platform nên cung cấp resource profile theo workload type, ví dụ small/standard/large, và cho phép override có kiểm soát. Profile cần dựa trên dữ liệu usage thực tế, không chỉ đặt con số mặc định tùy ý.

### Namespace, node pool và cluster isolation

Namespace và quota phù hợp với nhiều workload cùng trust domain. Node pool riêng có thể bảo vệ workload cần CPU/memory profile hoặc hardware đặc biệt. Cluster riêng hoặc cloud account riêng phù hợp với yêu cầu isolation cao, compliance hoặc blast radius lớn.

Mức isolation tăng chi phí và vận hành. Cần đánh giá:

- Mức tin cậy giữa tenant.
- Loại dữ liệu và secret.
- Yêu cầu network boundary.
- Khả năng noisy neighbor.
- Quyền cluster administrator.
- Chi phí capacity idle.
- Khả năng backup và disaster recovery.

Không nên xem namespace là ranh giới bảo mật duy nhất cho workload không tin cậy. Cần kết hợp RBAC, network policy, admission policy, runtime security và node hardening.

### PriorityClass và preemption

Kubernetes PriorityClass cho phép scheduler ưu tiên Pod có priority cao hơn. Preemption có thể evict Pod ưu tiên thấp để tạo chỗ cho Pod ưu tiên cao, nếu cấu hình cho phép.

Preemption cần được dùng cẩn thận:

- Chỉ workload có criticality rõ mới được cấp priority cao.
- Tránh preempt các Pod không thể gián đoạn hoặc stateful workload.
- Dùng PodDisruptionBudget và rollout policy phù hợp.
- Theo dõi số lần preemption và tenant bị ảnh hưởng.
- Không cấp priority cao cho toàn bộ workload production nếu mọi thứ đều trở thành ưu tiên cao.

PriorityClass không thay thế quota; một tenant vẫn cần giới hạn tổng tài nguyên.

## Cô lập database, storage và network

### Database connection và workload pools

Một service có thể mở quá nhiều connection, query dài hoặc transaction lớn làm ảnh hưởng tenant khác. Biện pháp:

- Connection pool cap theo service/tenant.
- Query timeout và statement limit.
- Workload class riêng cho interactive và batch.
- Read replica hoặc database riêng cho workload nặng.
- Resource group hoặc workload management nếu database hỗ trợ.
- Rate limit cho migration và reporting query.
- Giới hạn số job đồng thời.

Không nên để một batch analytics dùng chung pool với request production mà không có giới hạn. Khi database quá tải, cần ưu tiên query phục vụ traffic quan trọng và giới hạn tác vụ có thể chạy lại.

### Storage quota và I/O isolation

Storage cần giới hạn cả dung lượng lẫn IOPS/throughput khi nền tảng hỗ trợ. Một tenant ghi lượng dữ liệu lớn có thể làm volume đầy hoặc gây latency cho workload khác.

Có thể:

- Quota dung lượng theo tenant/service.
- Storage class theo performance tier.
- Snapshot và backup retention policy.
- IOPS cap hoặc throughput reservation.
- Lifecycle policy cho object và log.
- Alert volume usage và latency.
- Tách workload write-intensive sang pool riêng.

Quota dung lượng không ngăn được một workload gây I/O contention trước khi volume đầy. Cần theo dõi latency, queue depth và throughput.

### Network policy và bandwidth

NetworkPolicy giới hạn Pod được phép giao tiếp với workload nào, giúp giảm lateral movement và broadcast không cần thiết. Nó không nhất thiết giới hạn bandwidth; cần CNI, service mesh, gateway hoặc cloud network control hỗ trợ traffic shaping nếu cần.

Biện pháp gồm:

- Per-tenant egress policy.
- API gateway rate limit.
- Service mesh concurrency/connection limit.
- Network bandwidth shaping ở lớp hỗ trợ.
- Quota load balancer, NAT và public IP.
- Theo dõi egress, packet loss và connection count.

Không nên cho phép tenant tự tạo vô hạn LoadBalancer hoặc public IP. Resource count và chi phí network cần nằm trong admission policy.

## Bảo vệ CI/CD và hệ thống tích hợp

### CI runner concurrency

Một team có thể tạo nhiều build song song khiến runner pool bị chiếm hết. Cần:

- Per-team concurrent job limit.
- Queue fairness và priority.
- Timeout cho job không hoạt động.
- Giới hạn CPU/memory/disk cho runner.
- Cache quota và artifact retention.
- Tách runner cho production release nếu cần.
- Giới hạn job retry khi lỗi cấu hình.

Build có thể tiêu thụ disk và network lớn dù CPU thấp. Cần theo dõi cả cache, artifact storage và image pull.

### Artifact registry và package storage

Một repository có thể publish image hoặc package với tốc độ cao, giữ nhiều tag không được dọn và làm đầy storage. Cần:

- Quota storage theo tenant/project.
- Retention và garbage collection.
- Image size policy.
- Rate limit cho push/pull.
- Immutable artifact và tag policy cho release.
- Audit delete và retention exception.

Garbage collection cần hiểu tag, digest và dependency deployment; không xóa artifact đang được production tham chiếu.

### Webhook và event processing

Một integration có thể gửi webhook hoặc event với tốc độ cao. Cần:

- Authentication và signature validation.
- Per-integration rate limit.
- Event deduplication và idempotency.
- Queue partition/fairness.
- Bounded retry và dead-letter queue.
- Payload size limit.
- Worker concurrency cap.

Retry storm có thể gây cạn queue và API rate limit. Dùng exponential backoff, jitter và circuit breaker; không retry vô hạn.

## Quan sát mức tiêu thụ và phát hiện noisy neighbor

### Theo dõi theo tenant và workload

Metrics cần có dimensions phù hợp:

- Tenant, team, product và service.
- Environment và cluster/node pool.
- Resource type và workload class.
- Requested, limited, allocated và actual usage.
- Queue depth, request rate và concurrency.
- Error rate, throttling, eviction và latency.

Không nên chỉ quan sát tổng cluster. Tổng CPU 60% có thể che giấu một node bị quá tải hoặc một tenant chiếm 90% I/O của storage pool.

### Chỉ số cảnh báo

| Chỉ số | Dấu hiệu cần điều tra |
|---|---|
| CPU throttling ratio | Workload bị giới hạn CPU kéo dài |
| Memory pressure/OOM | Node hoặc container thiếu memory |
| Node allocatable headroom | Capacity còn lại thấp |
| PVC usage và I/O latency | Storage gần đầy hoặc contention |
| Network egress/packet loss | Một tenant tạo traffic lớn hoặc network suy giảm |
| API 429/5xx | Provider hoặc control plane bị throttling |
| DB connection utilization | Pool gần cạn |
| Queue lag/oldest message age | Một workload tạo backlog |
| Per-tenant concurrency | Tenant chạm giới hạn hoặc chiếm nhiều worker |
| CI queue wait time | Build của nhóm phải chờ lâu |
| Resource creation rate | Tenant tạo object quá nhanh |
| Retry rate | Vòng lặp retry gây thêm tải |

Alert nên xét thời lượng và baseline. Một spike ngắn trong deployment có thể bình thường; throttling kéo dài cùng latency tăng là tín hiệu mạnh hơn.

### Phân biệt nguyên nhân và triệu chứng

Nếu nhiều team cùng bị chậm, nguyên nhân có thể là shared dependency hoặc cluster capacity. Nếu chỉ một tenant bị ảnh hưởng, có thể quota hoặc workload của tenant đó. Nếu API latency tăng nhưng runtime khỏe, vấn đề có thể nằm ở control plane.

Điều tra nên đối chiếu:

- Resource usage theo tenant.
- Node/pool utilization.
- Dependency latency.
- Queue backlog và worker concurrency.
- Recent deployment/config changes.
- Quota decisions và admission rejects.
- Audit event cho thay đổi resource.

Không nên tự động kết luận team có usage cao là nguyên nhân; usage có thể tăng do traffic hợp lệ hoặc incident.

### Cost và capacity signals

Cost anomaly có thể là tín hiệu noisy neighbor nhưng không thay thế runtime metrics. Chi phí tăng có thể do giá, discount thay đổi hoặc billing adjustment. Kết hợp cost với usage, latency, error và resource inventory để tìm nguyên nhân.

Portal nên hiển thị quota usage, forecast, reservation và trạng thái exception theo tenant. Điều này giúp owner tự phát hiện tiêu thụ bất thường trước khi gây ảnh hưởng chéo.

## Xử lý khi một tenant gây quá tải

### Triage và giảm tải có kiểm soát

Khi có dấu hiệu noisy neighbor:

1. Xác định shared bottleneck và failure domain.
2. Xác định tenant/workload có liên quan bằng metrics và trace.
3. Kiểm tra traffic hợp lệ, thay đổi gần đây và retry behavior.
4. Bảo vệ workload critical bằng reservation hoặc priority.
5. Giảm concurrency/rate hoặc tạm dừng workload best-effort.
6. Tránh thao tác destructive trước khi xác định owner và dependency.
7. Theo dõi các tenant khác có phục hồi không.

Giải pháp đầu tiên thường là load shedding, rate limit hoặc giảm concurrency. Scale up có thể giúp nếu capacity thực sự thiếu, nhưng không giải quyết vòng lặp request hoặc workload runaway.

### Throttle, queue, reject hoặc isolate

Tùy loại workload:

- Throttle: giảm tốc độ tiếp nhận hoặc thực thi.
- Queue: trì hoãn request có thể chờ.
- Reject: từ chối request vượt hard quota.
- Shed load: loại bỏ request best-effort khi hệ thống quá tải.
- Isolate: chuyển workload sang pool hoặc cluster riêng.
- Suspend: tạm dừng workload gây rủi ro theo policy và approval.

Response cần có reason code và retry guidance. Nếu tenant bị throttle, Portal nên hiển thị quota và thời điểm đánh giá lại.

### Escalation và quota exception

Nếu workload cần vượt quota để xử lý incident hoặc release quan trọng, owner có thể yêu cầu exception. Exception cần:

- Scope tenant/service/environment.
- Resource dimension và mức tăng.
- Lý do và incident/change reference.
- Người phê duyệt.
- Thời gian hiệu lực và expiry.
- Tác động tới tenant khác.
- Kế hoạch thu hồi hoặc giảm capacity sau sự kiện.

Không nên cấp quota vô hạn để giải quyết một đợt spike. Khi exception hết hạn, Platform cần kiểm tra usage và thu hồi reservation hoặc giới hạn bổ sung.

### Không tự động xử phạt chỉ dựa trên usage

Một service critical có thể có usage cao vì phục vụ nhiều người dùng. Một batch job hợp lệ có thể tạo burst đã được phê duyệt. Enforcement nên dựa trên quota, priority, policy và tác động thực tế, không dựa trên một ngưỡng usage tùy tiện.

## Thiết kế policy đa nhóm trong IDP

### Policy as code

Guardrail nên được định nghĩa thành policy có version và được thực thi nhất quán tại API/admission point/runtime. Policy có thể gồm:

- Quota mặc định theo tenant tier.
- Giới hạn resource profile theo environment.
- Max replicas và max concurrent jobs.
- Allowed storage/network classes.
- Rate limit theo operation type.
- Priority class được phép sử dụng.
- Điều kiện exception và expiry.

Policy cần có owner, version, test case và audit. Không nên chỉ viết hướng dẫn trong tài liệu mà không có enforcement ở nơi request được thực thi.

### Tenant tier và service criticality

Có thể định nghĩa tenant tier hoặc service tier để áp dụng baseline:

- Sandbox: quota thấp, best-effort, TTL ngắn.
- Standard: quota và concurrency tiêu chuẩn.
- Critical: reservation và priority có điều kiện.
- Dedicated: pool riêng hoặc isolation cao hơn.

Tier phải dựa trên tiêu chí rõ ràng như business criticality, SLO, data classification và budget. Không nên để developer tự chọn tier cao hơn mà không có approval.

Service criticality cũng khác tenant tier. Một tenant có thể có service critical và service thử nghiệm; policy cần đánh giá theo service/environment thay vì gán một mức ưu tiên cho mọi workload trong tenant.

### Policy inheritance và override

Organization có thể đặt hard cap tổng. Tenant nhận quota phân bổ. Team có thể chia quota nội bộ. Service có resource profile cụ thể. Cấp dưới không được vượt hard cap của cấp trên.

Override cần:

- Người có quyền phê duyệt.
- Lý do và phạm vi.
- Thời hạn.
- Audit event.
- Đánh giá tác động capacity.
- Kế hoạch revert.

Không nên có flag bỏ qua toàn bộ quota cho tenant. Có thể tạo emergency reservation hoặc temporary pool có giới hạn.

### Công bố quota và quyền tự phục vụ

Developer Portal nên hiển thị:

- Quota limit và current usage.
- Reservation, burst allowance và remaining capacity.
- Lý do request bị từ chối.
- Thời gian reset nếu quota theo kỳ.
- Cách yêu cầu increase.
- Owner và approver.
- Exception đang hoạt động và expiry.

Minh bạch giúp team tự điều chỉnh resource request và giảm số ticket hỏi Platform.

## Ví dụ xuyên suốt: một team tạo build và preview quá mức

Một nhóm phát triển thay đổi pipeline để tạo preview environment cho mọi commit. Trong một giờ, hệ thống nhận hàng nghìn webhook; CI runner pool bị chiếm, artifact registry tăng nhanh và Kubernetes cluster bắt đầu thiếu CPU. Các team khác không thể chạy deployment staging đúng lịch.

**1. Phát hiện:** Dashboard cho thấy webhook rate và build concurrency của tenant-commerce tăng đột biến; CI queue wait time tăng; node pool có CPU pressure. Production orders-api vẫn khỏe nhưng staging của nhiều team bị chậm.

**2. Triage:** Platform xác định pipeline preview mới là nguồn tạo tải. Đây là hoạt động hợp lệ nhưng policy chưa có per-tenant concurrency và preview TTL đủ chặt.

**3. Giảm tải:** Admission control giới hạn build concurrency của tenant ở mức đã công bố, áp dụng rate limit cho webhook và tạm queue preview mới. Deployment production và incident recovery có priority riêng.

**4. Giới hạn tài nguyên:** Preview namespace có ResourceQuota, LimitRange, TTL và storage cap. CI runner dùng pool best-effort, không chiếm reservation của release pipeline. Artifact registry áp dụng retention theo PR.

**5. Khôi phục fairness:** Scheduler phân phối runner theo weighted fair queue. Các team staging khác được xử lý backlog theo priority và aging. Platform theo dõi queue lag, node headroom và error rate.

**6. Sửa nguyên nhân:** Team thay đổi pipeline để chỉ tạo preview khi cần, debounce event synchronize và hủy preview khi PR đóng. Policy mới đặt max active preview theo repository và tenant.

**7. Review:** Platform và team đánh giá chi phí, usage, wait time và tác động tới tenant khác. Quota exception tạm thời được đóng sau khi backlog xử lý xong.

~~~mermaid
flowchart TD
    A[Webhook burst from one team] --> B[Per-tenant rate limit]
    B --> C[Admission and concurrency check]
    C --> D{Within quota?}
    D -->|No| E[Queue, throttle or reject]
    D -->|Yes| F[Fair scheduler]
    F --> G[Dedicated priority pools]
    G --> H[Resource quota and runtime limits]
    H --> I[Preview environment]
    E --> J[Notify owner with retry guidance]
    I --> K[Usage and noisy-neighbor monitoring]
    K --> L[TTL cleanup and reconciliation]
~~~

Ví dụ cho thấy fairness cần nhiều lớp. Rate limit bảo vệ webhook receiver; concurrency cap bảo vệ runner; ResourceQuota bảo vệ cluster; TTL và retention bảo vệ storage; scheduler bảo đảm nhóm khác vẫn có cơ hội sử dụng capacity.

## Những sai lầm thường gặp

- **Chỉ đặt CPU limit**: storage, network, connection và API quota vẫn có thể cạn. Hãy inventory mọi shared bottleneck.
- **Chỉ có quota toàn cluster**: một tenant vẫn có thể chiếm phần lớn pool. Hãy áp dụng quota phân cấp.
- **Kiểm tra quota không atomic**: request đồng thời có thể cùng vượt giới hạn. Hãy reserve capacity bằng transaction hoặc scheduler.
- **Dùng rate limit thay cho concurrency limit**: job chạy lâu vẫn chiếm hết worker. Hãy kiểm soát cả rate và in-flight work.
- **Đặt hard limit quá thấp**: workload hợp lệ bị từ chối và developer tìm đường bypass. Hãy dùng usage history, forecast và exception có kiểm soát.
- **Đặt quota quá rộng rồi chỉ cảnh báo**: không bảo vệ được capacity. Hãy xác định hard/soft quota và owner xử lý.
- **Dùng priority để bỏ qua mọi giới hạn**: tenant gắn nhãn critical có thể chiếm hết pool. Hãy ràng buộc priority với approval và reservation.
- **Không dành capacity cho platform overhead**: control plane và agent có thể thiếu tài nguyên. Hãy tính system workload trong capacity plan.
- **Dùng namespace như ranh giới isolation duy nhất**: không bảo vệ hết network, storage và control plane. Hãy kết hợp nhiều lớp.
- **Không phân biệt request với usage**: quota có thể không phản ánh capacity đã giữ chỗ. Hãy hiển thị reservation và actual usage.
- **Retry vô hạn khi dependency lỗi**: tạo retry storm và làm quá tải nặng hơn. Hãy dùng backoff, jitter, circuit breaker và retry budget.
- **Scale up mọi khi quá tải**: runaway workload tiếp tục tiêu thụ capacity mới. Hãy xác định nguyên nhân và load shed trước.
- **Không có fairness giữa queue**: tenant có backlog lớn chặn các nhóm khác. Hãy dùng per-tenant concurrency và fair scheduling.
- **Tự động xóa resource khi vượt quota**: có thể mất dữ liệu hoặc gián đoạn production. Hãy throttle/reject trước và cleanup theo lifecycle policy.
- **Không hiển thị quota trong Portal**: developer không biết vì sao request bị từ chối và tiếp tục retry. Hãy công bố usage, limit và hướng dẫn.

## Checklist ngăn một nhóm gây cạn tài nguyên hoặc làm gián đoạn nhóm khác

- [ ] Inventory shared bottleneck gồm CPU, memory, storage, IOPS, network, connection, API, queue và control plane.
- [ ] Phân biệt capacity exhaustion, contention và dependency failure.
- [ ] Xác định blast radius và isolation tier theo tenant/workload.
- [ ] Có quota phân cấp từ organization tới tenant, team, service và environment.
- [ ] Phân biệt hard quota, soft quota, reservation, burst và usage budget.
- [ ] Giới hạn rate, concurrency, capacity và object count theo đúng loại operation.
- [ ] Quota reservation được tạo atomically để tránh race condition.
- [ ] Admission control kiểm tra identity, policy, quota, budget và dependency health.
- [ ] Có fair scheduler, queue isolation và priority class có kiểm soát.
- [ ] Tránh starvation bằng aging hoặc capacity tối thiểu cho workload best-effort.
- [ ] API gateway có per-tenant rate limit và global protection.
- [ ] Database có connection/query limits và workload class.
- [ ] Kubernetes có ResourceQuota, LimitRange, request/limit và node capacity policy.
- [ ] Storage có quota dung lượng, IOPS/throughput và retention.
- [ ] Network có policy, rate/bandwidth control và giới hạn resource count.
- [ ] CI runner, artifact registry và webhook có concurrency, retention và retry controls.
- [ ] Metrics theo tenant/service phản ánh requested, allocated và actual usage.
- [ ] Alert noisy neighbor dựa trên duration, baseline và impact.
- [ ] Runbook có throttle, queue, reject, isolate, suspend và escalation.
- [ ] Quota exception có owner, approval, scope, expiry và kế hoạch revert.
- [ ] Portal hiển thị usage, limit, remaining capacity và retry guidance.
- [ ] Reconciliation phát hiện resource drift, orphaned resource và quota counter sai.
- [ ] Capacity review định kỳ điều chỉnh quota theo usage, SLO và tăng trưởng.

Ngăn một nhóm gây cạn tài nguyên hoặc làm gián đoạn nhóm khác là điều kiện để IDP mở rộng self-service mà vẫn giữ được độ tin cậy. Khi quota phân cấp, admission control, scheduling công bằng, isolation runtime và observability được kết hợp, mỗi team có thể sử dụng capacity theo trách nhiệm của mình trong khi workload quan trọng và các tenant còn lại vẫn được bảo vệ.
