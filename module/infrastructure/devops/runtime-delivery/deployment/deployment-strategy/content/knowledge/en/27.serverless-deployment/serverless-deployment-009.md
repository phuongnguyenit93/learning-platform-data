# Xác minh giới hạn nền tảng trước khi áp dụng cùng chiến lược cho mọi dịch vụ

> **Chương:** Triển khai Serverless  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao không thể áp dụng cùng một chiến lược Recreate, Rolling Update, Blue-Green hoặc Canary cho mọi dịch vụ serverless.
2. Phân biệt version, revision, alias, deployment slot, route và trigger trong các mô hình serverless.
3. Kiểm tra nền tảng có hỗ trợ traffic splitting, warm-up, health gate, rollback và promotion theo đúng loại workload hay không.
4. Đánh giá quota, concurrency, timeout, memory, CPU, storage, payload, network và scaling trước release.
5. Phân biệt HTTP request traffic với event/message traffic, batch invocation và scheduled execution.
6. Thiết kế rollout cho function HTTP, worker bất đồng bộ, scheduled job và service chạy container serverless.
7. Nhận diện cold start, scale-to-zero, connection storm, retry, duplicate delivery và state compatibility.
8. Xác minh hành vi traffic split thực tế thay vì suy ra từ cấu hình weight.
9. Lập kế hoạch rollback có xét tới dữ liệu, side effect, event đã phát và credential.
10. Xây dựng platform capability matrix, preflight checklist và runbook theo từng service.

## 1. Vì sao không thể dùng một chiến lược triển khai cho mọi serverless service?

Serverless không phải một loại runtime duy nhất. Một ứng dụng có thể chạy dưới dạng function được gọi bằng HTTP, event consumer, scheduled function, container serverless hoặc edge worker. Các nền tảng cung cấp những primitive khác nhau để phát hành và chuyển traffic.

Một số nền tảng tạo version bất biến rồi cho phép chuyển alias hoặc route. Một số nền tảng tạo revision mới và hỗ trợ chia traffic giữa các revision. Một số nền tảng có deployment slot để swap môi trường. Một số loại function chỉ được gọi qua event source, không có HTTP endpoint để chia phần trăm request.

Vì vậy, cùng gọi là Canary nhưng cách thực hiện có thể khác nhau:

- Với HTTP service, có thể chia request tới revision mới.
- Với function được gọi qua alias, có thể chuyển một phần invocation tới version mới nếu loại invocation và routing primitive hỗ trợ.
- Với queue consumer, cần điều phối consumer version, subscription, concurrency, offset/checkpoint và retry.
- Với scheduled job, có thể chạy song song một bản thử trên input riêng hoặc chuyển lịch chạy; không có request traffic để chia 5%.
- Với edge worker, giới hạn CPU, thời gian thực thi, streaming và propagation có thể khác với function chạy trong region.

**Chiến lược triển khai phải dựa trên khả năng thực tế của nền tảng và semantics của workload.** Một cấu hình traffic weight có thể tồn tại ở một sản phẩm nhưng không áp dụng cho trigger khác, region khác hoặc generation khác.

## 2. Phân biệt chiến lược triển khai với primitive của nền tảng

### 2.1. Recreate

Recreate nghĩa là dừng phiên bản đang hoạt động rồi đưa phiên bản mới vào. Trong serverless, việc này không nhất thiết là xóa instance và tạo instance theo cách người vận hành kiểm soát; nền tảng có thể quản lý instance lifecycle.

Recreate có thể phù hợp khi:
- Một scheduled task hoặc singleton consumer cần bảo đảm chỉ có một owner.
- Không thể chạy đồng thời hai version do side effect hoặc protocol.
- Có maintenance window và downtime được chấp thuận.
- Có checkpoint và quy trình dừng/khởi động an toàn.

Rủi ro:
- Có khoảng trống xử lý event/request.
- Event có thể tích lũy trong queue.
- Job đang chạy có thể bị dừng giữa chừng.
- Retry có thể tạo side effect trùng lặp.
- Không có rollback dữ liệu chỉ bằng cách chạy lại version cũ.

### 2.2. Rolling Update

Rolling Update nghĩa là thay dần instance hoặc phần workload cũ bằng mới. Nhiều serverless platform ẩn việc thay instance sau một revision mới; người dùng không được điều khiển trực tiếp maxSurge/maxUnavailable như Kubernetes Deployment.

Một số nền tảng chỉ đảm bảo revision mới được triển khai rồi chuyển traffic theo cơ chế của nền tảng. Vì vậy cần phân biệt:
- Platform instance rollout: nền tảng thay instance của cùng revision.
- Application revision rollout: chuyển traffic giữa hai revision/version.
- Consumer rollout: thay nhóm worker đang đọc queue hoặc stream.

Không coi "deploy thành công" là bằng chứng đã có rolling rollout theo tỷ lệ mà người dùng mong muốn.

### 2.3. Blue-Green

Blue-Green giữ hai môi trường hoặc hai version riêng:
- Blue tiếp tục phục vụ.
- Green được triển khai, kiểm tra và warm-up.
- Traffic hoặc trigger được chuyển sang Green.
- Blue được giữ lại trong khoảng thời gian rollback.

Trong serverless, Blue và Green có thể là:
- Hai function version.
- Hai alias hoặc route target.
- Hai service revision.
- Hai deployment slot.
- Hai worker deployment/subscription.
- Hai bộ lịch hoặc job runner.

Điều kiện quan trọng là dữ liệu và side effect phải tương thích. Nếu cả hai cùng ghi một database hoặc xử lý cùng một message, cần có single-writer, deduplication hoặc replication strategy.

### 2.4. Canary

Canary đưa một phần workload vào version mới, quan sát rồi tăng dần exposure. Canary chỉ khả thi khi có cách xác định và kiểm soát phần workload đó.

Các hình thức:
- Tỷ lệ HTTP request.
- Tỷ lệ invocation qua alias.
- Routing theo header/cookie/tenant.
- Nhóm event/partition/consumer.
- Nhóm user hoặc account.
- Một phần batch input.
- Một nhóm region hoặc edge location.

Không phải trigger nào cũng có thể chia theo phần trăm. Với queue consumer, số message được xử lý bởi từng version phụ thuộc subscription, consumer group, partition assignment, visibility timeout và retry semantics.

## 3. Platform capability matrix trước khi thiết kế rollout

Trước khi chọn chiến lược, lập một ma trận capability theo đúng sản phẩm, generation, region và trigger.

| Capability | Câu hỏi cần xác minh | Tác động tới chiến lược |
|---|---|---|
| Immutable version/revision | Có thể tạo version mới mà không thay version đang chạy? | Cần cho Blue-Green/Canary dễ rollback |
| Traffic splitting | Có thể chia request giữa version/revision? | Điều kiện cho HTTP Canary |
| Split granularity | Weight áp dụng theo request, connection, session hay instance? | Quyết định độ chính xác của exposure |
| Trigger support | Alias/route có hỗ trợ HTTP, queue, stream, schedule như nhau? | Không giả định cùng behavior |
| Warm-up | Có thể khởi tạo candidate trước khi nhận traffic? | Giảm cold-start risk |
| Health gate | Có readiness/startup/health check và deployment gate? | Quyết định khi nào được promotion |
| Rollback | Có thể trỏ lại version/revision trước? | Cần cho Blue-Green và Canary |
| Scale limits | Min/max instances, concurrency và burst quota? | Capacity của candidate |
| Execution limits | Timeout, CPU, memory, payload, storage? | Tính khả thi của workload |
| Network | VPC, egress, private endpoint, IP allowlist? | Candidate có thể truy cập dependency |
| Observability | Có metric/log/trace theo version/revision? | Có thể đánh giá Canary |
| State | Local disk, memory, session và checkpoint tồn tại bao lâu? | Quyết định compatibility/rollback |
| Event retry | At-least-once, retry, DLQ, ordering? | Ngăn duplicate và mất event |
| Cost | Có tính phí cho idle/min instances hoặc duplicate environment? | Chi phí Blue-Green |
| Region availability | Capability/quotas có giống giữa region? | Multi-region promotion |

Ma trận phải được điền bằng tài liệu hiện hành và kiểm thử trong account/region thực tế. Một feature có trong tài liệu không có nghĩa đã bật trong subscription, plan, runtime version hoặc region của hệ thống.

## 4. Phân biệt các loại giới hạn nền tảng

### 4.1. Hard limit, quota và configured limit

Ba khái niệm thường bị nhầm:

- **Hard/service limit:** giới hạn do sản phẩm hoặc runtime áp đặt.
- **Quota:** hạn mức được cấp cho account, project, subscription hoặc region; đôi khi có thể yêu cầu tăng.
- **Configured limit:** giới hạn do người vận hành đặt, ví dụ max instances, concurrency hoặc timeout thấp hơn mức nền tảng cho phép.

Cần ghi lại cả ba. Nếu service có thể scale tới 1.000 instance theo cấu hình nhưng quota account chỉ cho phép 100 concurrent execution, rollout vẫn có thể throttling.

### 4.2. Giới hạn theo region và account

Quota có thể được tính theo:
- Account/project/subscription.
- Region.
- Function/service.
- Runtime hoặc SKU/plan.
- Concurrent execution.
- Requests per second.
- Provisioned/reserved capacity.
- Network, IP, storage hoặc API resource.

Không dùng số liệu quota của một môi trường staging để kết luận production có cùng capacity. Xác minh quota tại đúng account, region, plan và workload.

### 4.3. Giới hạn thay đổi theo thời gian

Quota, SKU, runtime generation và tính năng routing có thể thay đổi. Tài liệu học tập nên dạy quy trình xác minh thay vì ghi một con số cố định mà không có product/version context.

Khi cần con số cụ thể, ghi:
- Product và generation.
- Region.
- Plan/SKU.
- Ngày xác minh.
- Limit hiện tại và quota được cấp.
- Link tài liệu chính thức hoặc màn hình quota.
- Người xác nhận và kết quả load test.

## 5. Traffic splitting: cần biết weight áp dụng ở đâu

### 5.1. Request weight không nhất thiết là user weight

Một gateway có thể chia request theo weight. Nếu cùng một user gửi nhiều request, họ có thể được route sang cả hai version trừ khi có affinity hoặc stable assignment.

Nếu cần trải nghiệm nhất quán:
- Chọn unit assignment: user, tenant, session hoặc request.
- Dùng deterministic hash/consistent assignment nếu nền tảng hỗ trợ.
- Ghi nhận cohort để so sánh.
- Không đưa token/PII thô vào routing key.
- Xác định behavior khi user reconnect hoặc đổi region.

### 5.2. Connection và streaming

Với HTTP keep-alive, HTTP/2, WebSocket hoặc gRPC stream, gateway có thể chọn backend khi thiết lập connection. Nhiều request/message sau đó tiếp tục dùng cùng backend.

Cần xác minh weight áp dụng theo:
- Mỗi request.
- Mỗi connection.
- Mỗi session.
- Mỗi client/user.
- Mỗi instance.

Không suy ra 10% request từ 10% connection hoặc 10% instance. Đo actual request/message share theo version.

### 5.3. Traffic propagation

Khi cập nhật weight:
1. Ghi nhận route/revision hiện tại.
2. Cập nhật weight theo release ID.
3. Chờ control plane và data plane áp dụng.
4. Kiểm tra trạng thái accepted/ready/programmed nếu có.
5. Đo request thực tế theo version.
6. Chỉ tiếp tục khi route hội tụ và telemetry đủ.

Nếu route update có propagation delay, không phát hành liên tiếp nhiều thay đổi weight trước khi biết thay đổi trước đã có hiệu lực.

## 6. HTTP function và serverless container

### 6.1. HTTP function

HTTP function thường được gọi qua URL hoặc gateway. Cần kiểm tra:
- Có version/alias/revision endpoint riêng không?
- Có thể route theo weight tới từng version không?
- Có thể giữ candidate không nhận public traffic nhưng vẫn test nội bộ không?
- Timeout và response streaming giới hạn ra sao?
- Có giới hạn request/response body không?
- Có cold start khi scale from zero không?
- Có concurrency limit per instance không?
- Có min instance hoặc provisioned capacity không?
- Có startup/health check để loại instance lỗi không?

Nếu không có traffic split native, có thể dùng gateway hoặc router phía trước, nhưng thêm một lớp routing cũng thêm failure mode và latency.

### 6.2. Serverless container

Một nền tảng container serverless có thể tạo revision mới mỗi khi cấu hình hoặc image thay đổi. Revision thường bất biến sau khi tạo; traffic có thể được chuyển giữa revisions nếu sản phẩm hỗ trợ.

Cần kiểm tra:
- Revision có nhận traffic bằng URL/tag riêng không?
- Có thể chia weight giữa nhiều revision?
- Có thể giữ revision cũ không nhận traffic?
- Min instances có áp dụng theo service hay revision?
- Concurrency per instance có cấu hình được không?
- Startup probe và request timeout có phù hợp không?
- Revision có thể scale về zero khi không nhận traffic?
- Traffic split có giữ session affinity không?

Không nhầm revision traffic split với instance-level rolling update. Người dùng có thể kiểm soát phần trăm traffic giữa revisions nhưng không kiểm soát chính xác số instance cũ/mới đang tồn tại.

### 6.3. Ví dụ Cloud Run-style revision routing

Mô hình khái niệm:

```yaml
service: catalog-api
revisions:
  - name: catalog-v17
    traffic_percent: 95
  - name: catalog-v18
    traffic_percent: 5
promotion:
  next_step: 10
  require:
    - sufficient_samples
    - error_rate_within_guardrail
    - latency_within_slo
    - dependency_capacity_ok
```

Đây là pseudoconfiguration minh họa, không phải manifest chuẩn của một nhà cung cấp. Cú pháp và semantics cần lấy từ tài liệu sản phẩm đang sử dụng.

### 6.4. Function version và alias

Một số function platform hỗ trợ publish version bất biến và alias trỏ tới version. Weighted alias routing có thể hỗ trợ chuyển một phần invocation sang version khác.

Cần xác minh:
- Weighted routing hỗ trợ loại invocation nào?
- Trigger gọi function version, alias hay ARN/resource identifier nào?
- Có hỗ trợ thêm một hay nhiều candidate version?
- Weight được áp dụng cho mỗi invocation hay theo cách khác?
- Provisioned concurrency có gắn alias/version không?
- Event source mapping có thể trỏ alias không và có giới hạn gì?
- Rollback alias có ảnh hưởng invocation đang chạy không?

Không giả định mọi trigger tự động đi theo alias. HTTP API, event source mapping, schedule và direct invocation có thể có cấu hình target riêng.

## 7. Event-driven function và queue consumer

### 7.1. Event traffic khác HTTP traffic

Queue hoặc stream thường không có request router có thể đặt weight 95/5. Event source có thể phân phối theo:
- Consumer group.
- Partition assignment.
- Batch size.
- Poller concurrency.
- Subscription/filter.
- Visibility timeout.
- Offset/checkpoint.
- Retry/DLQ.

Chia số consumer hoặc số instance không đảm bảo chia chính xác tỷ lệ message. Một partition nóng có thể chiếm phần lớn workload.

### 7.2. Hai consumer version cùng đọc một queue

Nếu stable và candidate cùng đọc queue mà không có cơ chế partition/consumer group rõ:
- Message có thể được xử lý bởi version bất kỳ.
- Cả hai có thể xử lý cùng một logical event nếu nguồn cho phép redelivery.
- Ordering có thể thay đổi.
- Candidate có thể tạo side effect không tương thích.
- Rollback code không thể thu hồi event đã xử lý.

Cần thiết kế consumer ownership, idempotency key, deduplication và output versioning.

### 7.3. Canary cho queue worker

Một số lựa chọn:

**Shadow processing:** candidate nhận bản sao event và chỉ tạo kết quả so sánh ở nơi riêng; không ghi side effect production.

**Dedicated canary subscription:** một nhóm event được route/copy tới subscription riêng. Cần bảo đảm không vô tình tiêu thụ hoặc acknowledge message production trước stable.

**Partition canary:** chọn partition hoặc shard dành cho candidate nếu hệ thống hỗ trợ assignment rõ.

**Controlled consumer rollout:** tăng candidate concurrency hoặc consumer share theo bước khi protocol và ordering cho phép.

Chọn phương án theo semantics của broker và event source. Không giả định một queue hỗ trợ routing theo phần trăm giống HTTP gateway.

### 7.4. Retry, duplicate và dead-letter

Event-driven rollout phải kiểm tra:
- Delivery semantics: at-most-once, at-least-once hoặc semantics khác của nguồn.
- Retry policy và maximum attempts.
- Visibility timeout/ack deadline.
- DLQ routing và redrive.
- Ordering guarantee.
- Batch failure behavior.
- Partial batch response.
- Idempotency/deduplication.
- Poison message handling.

Candidate lỗi có thể làm message retry nhiều lần, tăng queue age và gây tải lên downstream. Canary cần guardrail cho queue lag, retry count, DLQ growth và processing duration, không chỉ error rate của function.

## 8. Scheduled function và batch workload

### 8.1. Không có traffic percentage để chia

Một cron job chạy mỗi giờ không có 5% request để route. Có thể triển khai theo cách khác:
- Chạy candidate trên input sample.
- Chạy dry-run và so sánh output.
- Tạo lịch candidate riêng nhưng không publish side effect.
- Dùng feature gate cho một phần tenant/data partition.
- Chuyển schedule owner tại một thời điểm có kiểm soát.

### 8.2. Tránh chạy trùng

Nếu cả stable và candidate cùng nhận lịch, chúng có thể cùng:
- Gửi invoice.
- Tính lương.
- Phát thông báo.
- Xóa dữ liệu.
- Chốt settlement.
- Tạo report hoặc export.

Cần single-run lock, run ID, idempotency key và output publish gate. Một lịch chạy chỉ nên có owner rõ ràng cho cùng business window.

### 8.3. Batch canary

Ví dụ candidate xử lý 1% input hoặc một partition:
1. Chụp input manifest bất biến.
2. Chọn sample đại diện.
3. Chạy candidate với output staging riêng.
4. So sánh row count, checksum và business invariant.
5. Kiểm tra thời gian, memory, retry và dependency load.
6. Chỉ publish sau khi validation đạt.
7. Mở rộng input theo từng batch.
8. Lưu run ID và checkpoint để có thể resume.

Không chạy hai version cùng ghi output chính thức cho một input nếu không có cơ chế deduplication và ownership.

## 9. Cold start, warm-up và capacity

### 9.1. Cold start là một phần của rollout risk

Một candidate mới có thể chưa có instance warm. Lần gọi đầu tiên có thể phải:
- Tải package/image.
- Khởi tạo runtime.
- Nạp dependency.
- Thiết lập network.
- Tạo connection pool.
- Nạp model/cache.
- Chạy initialization code.

Canary traffic nhỏ có thể chỉ chạm một vài instance lạnh, khiến latency cao hơn baseline. Nếu min instances/provisioned capacity được hỗ trợ, có thể warm candidate trước khi tăng traffic.

### 9.2. Warm-up không được gây side effect

Warm-up endpoint hoặc initialization invocation phải:
- Không tạo order/payment.
- Không gửi event thật.
- Không ghi dữ liệu production ngoài ý muốn.
- Không kích hoạt scheduled job.
- Không tiêu thụ message thật nếu không có kế hoạch.
- Không bypass authorization.

Dùng health/readiness path an toàn hoặc test event được đánh dấu riêng.

### 9.3. Concurrency và scale-out

Concurrency per instance ảnh hưởng số instance cần thiết và mức tải trên mỗi instance.

Ví dụ:
- Concurrency quá cao có thể gây memory pressure, connection pool contention hoặc latency.
- Concurrency quá thấp có thể tạo nhiều instance và tăng cold start/cost.
- Max instances quá thấp có thể throttling.
- Max instances quá cao có thể làm database connection storm.
- Scale-to-zero có thể giảm cost nhưng tăng cold-start latency.

Capacity planning phải xem cả function concurrency và capacity của dependency như database, cache, API downstream, NAT, connection limit và message broker.

### 9.4. Candidate capacity riêng

Blue-Green thường cần capacity cho cả hai môi trường trong thời gian overlap. Canary cần đủ capacity cho candidate ở tỷ lệ traffic dự kiến và đủ stable capacity khi rollback.

Tính toán:
- Baseline peak RPS/invocations.
- Candidate traffic share.
- Concurrency và duration.
- Instance CPU/memory.
- Connection pool per instance.
- Dependency request rate.
- Burst/scale-up rate.
- Min/max instance và quota.
- Capacity cần cho rollback khi candidate bị loại.

Không chỉ nhân traffic percentage với số instance. Thời lượng execution và concurrency có thể làm nhu cầu tài nguyên thay đổi phi tuyến.

## 10. Giới hạn thời gian, tài nguyên và payload

### 10.1. Execution timeout

Một số serverless runtime có execution timeout cố định hoặc cấu hình được trong giới hạn plan. Nếu workload chạy lâu hơn:
- Request có thể bị terminate.
- Event có thể retry.
- Job có thể cần checkpoint/resume.
- Client có thể timeout trước runtime.
- Side effect có thể đã commit dù response bị mất.

Xác minh timeout của function, gateway, client, event source và downstream. End-to-end deadline phải tính toàn chuỗi, không chỉ runtime timeout.

### 10.2. CPU và memory

CPU có thể được cấp theo memory hoặc theo cấu hình plan. Một số runtime giới hạn CPU burst hoặc thời gian CPU riêng với wall-clock time.

Kiểm tra:
- Memory limit và behavior khi OOM.
- CPU allocation.
- CPU throttling/burst.
- Initialization time.
- Local ephemeral storage.
- Temporary file limit.
- File descriptor/process/thread limits.
- Package/image size.
- Architecture/runtime compatibility.

### 10.3. Payload và streaming

Serverless endpoint có thể có giới hạn:
- Request body.
- Response body.
- Event payload.
- Header size.
- Batch size.
- Streaming duration.
- WebSocket/session lifetime.
- Message size.

Nếu một release tăng payload hoặc bật streaming, cần xác minh mọi lớp trung gian: gateway, function runtime, event source, proxy, client và downstream.

### 10.4. Local filesystem và memory không phải durable state

Instance có thể bị terminate hoặc scale về zero. Local filesystem thường là ephemeral hoặc có giới hạn; memory chỉ tồn tại trong vòng đời instance.

Không lưu:
- Session state duy nhất.
- Checkpoint duy nhất.
- Durable queue offset.
- File cần tồn tại sau invocation.
- Lock quan trọng không có external coordinator.

Đưa state cần tồn tại lâu vào database, object storage, queue hoặc managed state store phù hợp. Nếu local cache được dùng, có fallback và cache invalidation rõ ràng.

## 11. Network, identity và security constraints

Một revision mới có thể chạy nhưng không truy cập được dependency vì network/identity khác.

Preflight cần kiểm tra:
- VPC/VNet attachment và subnet.
- NAT/egress capacity.
- Private endpoint/DNS resolution.
- Security group/firewall/network policy.
- Static egress IP nếu downstream allowlist.
- Managed identity/service account.
- IAM permission cho secret, database, queue và object storage.
- TLS trust store và certificate.
- Region và data residency.
- Secret version và rotation.
- Cross-account/project access.

Một candidate có thể Ready ở staging nhưng lỗi production do IAM role, private DNS hoặc quota network khác. Health gate phải kiểm tra dependency thật trong đúng environment.

## 12. Rollback semantics: đổi route không đảo ngược state

### 12.1. Rollback code/revision

Nếu nền tảng giữ version/revision bất biến, rollback có thể là:
- Chuyển alias về version trước.
- Đưa traffic weight candidate về 0.
- Chuyển service traffic về revision trước.
- Swap slot trở lại.
- Re-enable consumer version cũ.
- Khôi phục schedule owner.

Các thao tác này chỉ chuyển hướng workload mới. Invocation đang chạy, event đã acknowledge, stream đang mở hoặc side effect đã commit có thể không bị đảo ngược.

### 12.2. Rollback state

Cần đánh giá:
- Schema database có backward-compatible?
- Candidate đã ghi dữ liệu format mới?
- Event đã phát có consumer cũ đọc được?
- Message đã acknowledge có thể replay?
- Job đã publish output chưa?
- Cache key/serialization có thay đổi?
- Feature flag đã bật workflow không thể đảo?
- Credential cũ còn hiệu lực?
- Có cần compensation hoặc forward fix?

### 12.3. Rollback window

Giữ version cũ, config cũ và quyền truy cập cần thiết trong thời gian rollback hợp lý. Nhưng không giữ secret cũ vô thời hạn hoặc duy trì tài nguyên không cần thiết.

Định nghĩa:
- Thời gian giữ version.
- Điều kiện xóa revision cũ.
- Thời gian giữ output/checkpoint.
- Khi nào contract schema.
- Khi nào revoke credential.
- Ai quyết định đóng rollback window.

## 13. Ví dụ capability theo nhóm nền tảng

Bảng dưới đây dùng để định hướng câu hỏi preflight, không phải tuyên bố mọi sản phẩm hoặc plan có cùng tính năng.

| Nhóm nền tảng | Primitive thường gặp | Điều phải xác minh |
|---|---|---|
| Function platform có version/alias | Publish version, alias, weighted routing | Trigger nào hỗ trợ alias/weight, provisioned capacity, concurrency và rollback |
| Container serverless có revision | Revision bất biến, traffic allocation, min/max instances | Route semantics, session affinity, startup/readiness, request timeout |
| Platform có deployment slots | Slot riêng và swap | Slot availability theo plan, warm-up, swap behavior, sticky settings và external state |
| Event-driven functions | Event source mapping, consumer/subscription, retry | Concurrency, partitioning, ordering, batch retry, DLQ và duplicate |
| Edge/serverless worker | Version/route propagation, isolate runtime | CPU/time limit, global propagation, storage, streaming và region behavior |
| Scheduled/batch service | Job version, schedule, run ID | Concurrency policy, overlap, checkpoint, retry và output promotion |

### 13.1. AWS Lambda-style version và alias

Một số function platform cung cấp version bất biến và alias trỏ tới version. Cần kiểm tra routing configuration, invocation type, event source mapping, concurrency và provisioned capacity theo đúng cách trigger gọi function.

Không mặc định mọi event source hoặc schedule đều dùng weighted alias routing giống HTTP/API Gateway. Kiểm tra resource target thực tế và hành vi khi version lỗi.

### 13.2. Azure Functions-style deployment slots/plans

Một số Azure Functions hosting plan hỗ trợ deployment slots; khả năng, số lượng slot và semantics có thể khác theo plan/runtime/generation. Cần xác minh slot có sẵn, setting nào sticky theo slot, connection/secret có được swap không và trigger listener hoạt động thế nào khi swap.

Không coi slot swap là transaction bao trùm database, queue hoặc external side effect.

### 13.3. Google Cloud Run-style revisions và function generations

Cloud Run service có mô hình revision và traffic allocation. Tuy nhiên, function product/generation, trigger và cách expose service có thể khác. Xác minh revision traffic split, tagged URL, min instances, concurrency, timeout, startup behavior và event integration cho sản phẩm cụ thể.

Không suy luận rằng mọi function trigger có thể nhận traffic percentage chỉ vì nền tảng container hỗ trợ chia traffic giữa revision.

### 13.4. Edge runtime

Edge runtime thường ưu tiên latency và phân phối code rộng, nhưng có thể có giới hạn khác về CPU time, memory, local storage, network API, streaming và rollout propagation.

Cần kiểm tra:
- Version propagation tới edge location.
- Có traffic split theo region/cohort không.
- Có thể rollback toàn cầu nhanh tới mức nào.
- Có eventual propagation window không.
- Log/trace có đủ phân giải theo version và location không.
- Có thể giữ candidate ở một tập location không.

## 14. Decision matrix chọn chiến lược serverless

| Điều kiện | Recreate | Rolling/gradual instance update | Blue-Green | Canary |
|---|---|---|---|---|
| HTTP stateless, có revision routing | Ít ưu tiên | Platform có thể tự quản lý instance | Phù hợp | Rất phù hợp nếu có weight |
| Function có alias/version | Có thể chuyển alias trực tiếp nhưng cần downtime plan | Tùy nền tảng | Phù hợp | Phù hợp nếu trigger hỗ trợ weighted routing |
| Queue consumer | Chỉ khi dừng/khởi động có kiểm soát | Thay consumer theo group/partition | Hai consumer group có isolation | Canary theo partition/subscription |
| Scheduled job | Có thể đổi owner tại boundary | Thay run version | Hai run/output staging | Canary input/sample |
| Stateful workflow | Rủi ro cao nếu không checkpoint | Chỉ khi mixed version tương thích | Cần state replication/ownership | Theo cohort hoặc workflow stage |
| Edge worker | Tùy khả năng route/version | Platform-managed propagation | Có thể giữ version cũ | Cần rollout scope/traffic split hỗ trợ |

### 14.1. Chọn Recreate khi

- Workload không thể chạy song song hai version.
- Có boundary dừng/chạy rõ như lịch batch.
- Có thể chấp nhận downtime hoặc backlog.
- Có checkpoint, retry và idempotency.
- Side effect đã được kiểm soát.

### 14.2. Chọn gradual/rolling khi

- Nền tảng quản lý instance replacement và health.
- Ứng dụng tương thích mixed version.
- Có thể theo dõi revision/instance rollout.
- Không cần điều khiển traffic share theo request.
- Runtime cung cấp semantics rollout phù hợp.

### 14.3. Chọn Blue-Green khi

- Có revision/slot/version riêng.
- Candidate có thể warm và test độc lập.
- Có route/alias/trigger cutover rõ.
- Capacity đủ để duy trì hai môi trường.
- State/data có compatibility hoặc replication.
- Cần rollback route nhanh.

### 14.4. Chọn Canary khi

- Có thể kiểm soát cohort hoặc traffic share.
- Có metrics theo version.
- Sample đủ để phát hiện regression.
- Có guardrail và promotion step.
- Candidate có capacity tương ứng.
- Rollback có thể giảm exposure mà không làm hỏng state.

Nếu không có native traffic split, có thể xây routing layer, nhưng phải tính thêm latency, availability, security, propagation và vận hành. Nếu không có routing cho event trigger, thiết kế canary theo partition/subscription hoặc sample thay vì giả lập một tỷ lệ HTTP.

## 15. Ví dụ thực hành: ba service, ba cách triển khai khác nhau

### 15.1. Service A — HTTP image metadata function

Đặc điểm:
- Nhận HTTP request ngắn.
- Không lưu state trong instance.
- Có revision/version riêng.
- Gateway hỗ trợ weighted routing.
- Metrics có label version.

Cách triển khai:
1. Publish candidate revision.
2. Warm candidate bằng health/test request an toàn.
3. Xác minh quota và min/max capacity.
4. Chuyển 1% traffic.
5. Quan sát error, p95/p99, CPU/memory và dependency.
6. Tăng 5%, 10%, 25%, 50% theo gate.
7. Đưa lên 100% khi đạt.
8. Giữ revision cũ trong rollback window.

### 15.2. Service B — queue-based invoice worker

Đặc điểm:
- Nhận message từ queue.
- Có side effect ghi invoice.
- Message có thể redeliver.
- Ordering theo account/partition quan trọng.

Không chia đơn giản 95/5 bằng HTTP weight. Cách triển khai:
1. Kiểm tra idempotency và invoice uniqueness.
2. Tạo candidate consumer group/subscription riêng hoặc partition canary nếu broker hỗ trợ.
3. Shadow một sample nếu có thể không publish invoice.
4. So kết quả tính toán và business invariant.
5. Chuyển một partition/cohort có giới hạn sang candidate.
6. Theo dõi queue age, retry, DLQ, duplicate và processing duration.
7. Mở rộng theo partition sau khi đạt.
8. Rollback consumer ownership; xử lý message đã acknowledge/side effect bằng compensation nếu cần.

### 15.3. Service C — daily settlement job

Đặc điểm:
- Chạy một lần mỗi ngày.
- Đọc input lớn và ghi output tài chính.
- Không có HTTP request traffic.
- Chạy lâu, cần checkpoint.

Cách triển khai:
1. Pin input manifest và run ID.
2. Chạy candidate trên sample hoặc một partition riêng.
3. Ghi output staging.
4. So checksum, row count và business totals với baseline.
5. Kiểm tra runtime, memory, retry và dependency quota.
6. Mở rộng từng partition.
7. Publish output chỉ sau validation và approval.
8. Nếu lỗi, dừng publish, giữ checkpoint và chạy compensation/forward recovery.

### 15.4. Bài học từ ba service

Cùng một module có thể chứa HTTP function, queue consumer và scheduled job. Cả ba đều là serverless nhưng primitive rollout khác nhau. Chọn chiến lược theo loại trigger, state, side effect và khả năng đo lường.

## 16. Preflight checklist trước mỗi serverless release

| Nhóm | Câu hỏi xác minh | Bằng chứng cần lưu |
|---|---|---|
| Product identity | Đúng product, generation, runtime, plan/SKU? | Platform inventory |
| Region/account | Đúng region và account/project/subscription? | Deployment target |
| Versioning | Có version/revision/slot bất biến? | Release metadata |
| Routing | Trigger có hỗ trợ traffic split? | Capability test |
| Split semantics | Weight theo request, connection, session hay event? | Routing test |
| Health | Có startup/readiness/health gate? | Health report |
| Warm-up | Có thể warm candidate an toàn? | Warm-up result |
| Quota | Concurrency, instance, request quota đủ? | Quota snapshot |
| Scaling | Min/max instance và scale-to-zero phù hợp? | Capacity plan |
| Runtime | Timeout, CPU, memory, storage đủ? | Load test |
| Payload | Body/event/batch/streaming limit đáp ứng? | Contract test |
| Network | VPC, DNS, egress, NAT và private endpoint hoạt động? | Connectivity test |
| Identity | IAM/service account đúng scope? | Permission test |
| Secrets | Version và rotation tương thích? | Secret reference/audit |
| State | Session, local disk, cache, checkpoint được xử lý? | State design |
| Events | Retry, ordering, DLQ, duplicate và replay? | Event contract |
| Observability | Metric/log/trace có version label? | Dashboard |
| Sample | Có đủ traffic/event để đánh giá? | Observation plan |
| Rollback | Có thể route về version cũ? State có tương thích? | Rollback rehearsal |
| Cost | Overlap/min instance/egress có nằm trong budget? | Cost estimate |
| Compliance | Region/data residency và retention đúng? | Compliance check |
| Concurrency | Có lock/owner cho trigger/job có side effect? | Coordination policy |
| Audit | Ai promote, khi nào, dựa trên evidence nào? | Release record |

## 17. Runbook: xác minh capability rồi mới chọn rollout

### Bước 1 — Mô tả workload

Ghi rõ:
- HTTP, event, queue, stream, schedule hay batch.
- Request/message duration.
- State và side effect.
- Ordering/deduplication requirement.
- Peak rate và concurrency.
- Dependency và data sensitivity.

### Bước 2 — Xác minh platform

Trong đúng account/region/plan:
- Tạo một revision/version candidate.
- Kiểm tra routing primitive và trigger target.
- Kiểm tra quota/concurrency.
- Kiểm tra timeout, payload, memory và storage.
- Kiểm tra warm-up và health gate.
- Kiểm tra rollback route/version.
- Kiểm tra event retry/ordering nếu có.

### Bước 3 — Thử nghiệm failure mode

- Candidate cold start.
- Candidate scale-out.
- Quota exhausted/throttling.
- Dependency unavailable.
- Route propagation delay.
- Event redelivery.
- Function timeout.
- Rollback khi invocation đang chạy.
- Secret/config revision mismatch.

### Bước 4 — Chọn chiến lược

Viết rõ:
- Strategy và lý do.
- Scope.
- Promotion steps.
- Sample/window.
- Capacity headroom.
- Guardrails.
- Rollback trigger.
- Data/side-effect recovery.

### Bước 5 — Release và lưu evidence

- Pin artifact digest/version.
- Ghi config/secret reference revision.
- Lưu quota snapshot và test result.
- Ghi traffic/event share thực tế.
- Ghi quyết định promote/pause/rollback.
- Giữ release lineage và audit.

## 18. Những sai lầm thường gặp

1. **Cho rằng mọi serverless service đều hỗ trợ Canary theo phần trăm.** Event trigger hoặc scheduled job có thể không có request router; dùng partition, subscription hoặc sample.
2. **Nhầm version/revision với traffic split.** Có version bất biến chưa chắc có routing weight; xác minh primitive riêng.
3. **Cho rằng alias routing áp dụng cho mọi trigger.** HTTP và event source có thể trỏ resource khác nhau; kiểm tra target thực tế.
4. **Coi platform-managed instance rollout là RollingUpdate do mình kiểm soát.** Nền tảng có thể ẩn maxSurge/maxUnavailable; chỉ tuyên bố mức kiểm soát được expose.
5. **Không xác minh quota production.** Staging chạy được nhưng production throttling; kiểm tra account, region và plan.
6. **Tăng candidate traffic nhưng không có capacity.** Candidate bị throttle hoặc tạo dependency overload; load test và đặt max instance hợp lý.
7. **Bỏ qua cold start.** Candidate nhận request đầu tiên với latency cao; warm-up và đo cold-start distribution.
8. **Để min instances tạo chi phí ngoài dự kiến.** Blue-Green giữ hai revision warm; tính chi phí overlap.
9. **Nhầm instance share với request share.** Connection reuse và session affinity làm lệch tỷ lệ; đo request theo version.
10. **Cho stable và candidate cùng consume queue mà không có ownership.** Duplicate hoặc ordering sai; dùng consumer group/partition và idempotency.
11. **Dùng shadow processing nhưng vẫn phát side effect.** Tạo invoice/event thật hai lần; cô lập output và disable publish.
12. **Retry event mà không idempotency.** Side effect lặp; dùng key và deduplication.
13. **Chỉ rollback route mà không kiểm tra state.** Dữ liệu candidate tạo có thể không tương thích; kiểm tra schema/event/output.
14. **Không kiểm tra network/IAM của revision mới.** Candidate chạy nhưng không truy cập private dependency; chạy connectivity và permission test.
15. **Để config/secret không đồng bộ giữa revisions.** Version mới khởi động bằng secret/config khác kỳ vọng; pin revision và kiểm tra applied state.
16. **Coi warm-up invocation là request vô hại.** Có thể tạo dữ liệu thật; dùng health path/test event an toàn.
17. **Dùng scheduled candidate chạy trùng lịch production.** Side effect kép; dùng run lock và output staging.
18. **Không tính payload/timeout/streaming limit.** Release chỉ lỗi với input lớn hoặc request dài; test boundary.
19. **Không có metric theo version hoặc revision.** Không thể đánh giá Canary; gắn version vào logs, traces và metrics.
20. **Promotion liên tục trước khi route hội tụ.** Không biết weight nào đang hoạt động; chờ propagation và xác nhận actual share.
21. **Giữ version cũ quá lâu hoặc xóa quá sớm.** Một bên tốn cost, bên kia mất rollback; đặt retention và rollback window.
22. **Dùng một runbook cho function, worker và batch.** Khác semantics trigger/state; tạo runbook theo workload class.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao có version/revision chưa đủ để kết luận nền tảng hỗ trợ Canary?

*Gợi ý trả lời:* Version chỉ tạo artifact/revision bất biến. Canary còn cần primitive route/alias/trigger có thể phân phối một phần workload tới candidate và quan sát kết quả.

**Câu 2.** Vì sao không thể mặc định chia 5% message giống chia 5% HTTP request?

*Gợi ý trả lời:* Queue/stream dùng consumer group, partition, offset, batch và retry. Message distribution phụ thuộc assignment và semantics của broker, không nhất thiết có weighted router.

**Câu 3.** Quota khác configured limit thế nào?

*Gợi ý trả lời:* Quota là hạn mức được cấp ở account/project/region/plan; configured limit là giới hạn người vận hành đặt. Hard limit là giới hạn của sản phẩm/runtime.

**Câu 4.** Vì sao candidate cần được warm-up trước khi tăng traffic?

*Gợi ý trả lời:* Instance mới có thể cần tải code/image, khởi tạo runtime và kết nối dependency. Warm-up giúp đo cold start và tránh để request người dùng đầu tiên chịu toàn bộ chi phí khởi tạo.

**Câu 5.** Khi nào Blue-Green có thể gây connection storm?

*Gợi ý trả lời:* Khi cả hai revision có capacity warm và cùng tạo connection pool tới database hoặc downstream. Cần tính tổng instance và connection của cả hai môi trường.

**Câu 6.** Vì sao rollback route không đủ cho event-driven function?

*Gợi ý trả lời:* Event đã acknowledge hoặc side effect đã commit không tự quay lại. Cần replay/compensation, idempotency và compatibility của event/data.

**Câu 7.** Scheduled job nên Canary bằng cách nào khi không có request traffic?

*Gợi ý trả lời:* Chạy sample/partition hoặc dry-run với output staging, so sánh invariant rồi mở rộng input và publish theo gate.

**Câu 8.** Cần xác minh những gì trước khi dùng weighted routing?

*Gợi ý trả lời:* Trigger có hỗ trợ weight, weight áp dụng theo request/connection/session, route propagation, sticky behavior, retry, health, capacity và metrics theo version.

## Kết luận

Serverless không loại bỏ giới hạn triển khai; nó chuyển một phần quyền điều khiển instance và routing sang nền tảng. Trước khi chọn Recreate, Rolling Update, Blue-Green hoặc Canary, hãy xác minh product/generation, trigger, versioning, traffic split, health gate, quota, concurrency, timeout, resource, network, state và rollback semantics trong đúng account, region và plan.

HTTP service có thể dùng weighted revision routing, trong khi queue worker cần consumer/partition strategy và scheduled job cần input sample, checkpoint cùng output staging. Tách capacity khỏi exposure, đo actual workload theo version và kiểm tra side effect trước khi promotion. Một chiến lược chỉ phù hợp khi primitive nền tảng hỗ trợ, workload tương thích và đội vận hành có đủ evidence để dừng hoặc rollback an toàn.

