# Đo khả năng phục hồi khi dependency hoạt động trở lại

Một dependency có thể đã trả health check thành công nhưng service phụ thuộc vẫn chưa phục hồi. Connection pool có thể còn giữ socket cũ, circuit breaker chưa cho request đi qua, retry queue đang tăng, DNS cache chưa cập nhật, consumer chưa xử lý backlog hoặc dependency vừa hoạt động lại đã bị quá tải bởi hàng loạt request đồng thời. Vì vậy, thời điểm dependency báo healthy không đồng nghĩa hành trình nghiệp vụ đã trở lại bình thường.

Kiểm thử độ tin cậy cần đo toàn bộ khoảng thời gian từ khi dependency phục hồi đến khi service gọi nó thành công ổn định, backlog được xử lý, dữ liệu hội tụ và SLI/SLO trở lại mục tiêu. Bài test phải tiếp tục workload qua cả outage lẫn recovery để phát hiện retry storm, connection storm, cache cold start và các lỗi xuất hiện sau khi dependency vừa mở lại.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, trong phạm vi timeout và retry. Nội dung tập trung vào cách đo recovery end-to-end, phân biệt health với readiness, thiết kế retry/backoff, quan sát circuit breaker và connection pool, kiểm tra backlog, xác minh invariant và đánh giá RTO/SLO sau khi dependency hoạt động trở lại.

## 1. Dependency healthy chưa có nghĩa service đã phục hồi

Khi dependency bắt đầu trả response thành công, nhiều lớp trong hệ thống vẫn cần thời gian để trở lại trạng thái ổn định:

- Health monitor cần đủ probe thành công để xác nhận trạng thái.
- Circuit breaker có thể đang OPEN và cần chuyển sang HALF_OPEN trước khi cho traffic bình thường.
- Client cần loại connection stale, resolve DNS hoặc thiết lập TLS/session mới.
- Retry scheduler cần chờ backoff hết hạn và phân phối lại operation.
- Queue/consumer cần xử lý backlog tích lũy trong thời gian dependency lỗi.
- Cache có thể lạnh hoặc thiếu dữ liệu sau restart/failover.
- Autoscaler cần thêm capacity; worker mới cần warm-up và kết nối dependency.
- Dependency vừa phục hồi có thể còn hạn chế capacity do replay, recovery hoặc compaction.

Do đó, báo cáo cần tách **dependency recovery** khỏi **service recovery** và **business recovery**.

| Trạng thái | Ý nghĩa | Bằng chứng phù hợp |
|---|---|---|
| Dependency responding | Endpoint bắt đầu trả response | Probe/transaction tổng hợp và dependency metric |
| Dependency stable | Dependency duy trì success, latency và capacity trong cửa sổ xác nhận | Success rate, p99, saturation và error budget |
| Client path restored | Caller thiết lập connection và gọi thành công | Client-side trace, connection pool và request result |
| Service SLI restored | Hành trình của service đạt lại SLO | End-to-end synthetic/user-facing SLI |
| Backlog recovered | Công việc tồn đọng đã drain về mức mục tiêu | Queue depth, oldest age, consumer lag |
| Data reconciled | Operation và dữ liệu cuối thỏa invariant | Operation ledger, event/transaction ID và reconciliation |

Không dùng một probe TCP hoặc HTTP `/health` làm bằng chứng duy nhất. Probe có thể đi qua đường mạng khác, không thực hiện thao tác nghiệp vụ hoặc không đại diện cho quyền truy cập, connection pool và payload thực tế của caller.

## 2. Định nghĩa recovery objective trước khi chạy

Một bài test có thể đo nhiều khoảng thời gian khác nhau. Trước khi chạy, định nghĩa rõ điểm bắt đầu, điểm kết thúc và điều kiện ổn định của từng phép đo.

Các duration thường dùng:

- `T_dependency_detected`: từ lúc dependency bắt đầu lỗi đến lúc caller/monitor phát hiện.
- `T_dependency_healthy`: từ lúc fault được loại bỏ đến khi dependency đạt health predicate.
- `T_client_reconnected`: từ lúc dependency phục hồi đến khi client path thiết lập connection dùng được.
- `T_first_success`: từ lúc dependency phục hồi đến response thành công đầu tiên của operation đại diện.
- `T_stable_success`: từ lúc dependency phục hồi đến khi success rate/latency đạt ngưỡng liên tục trong cửa sổ xác nhận.
- `T_backlog_drain`: từ lúc dependency phục hồi đến khi backlog về ngưỡng mục tiêu.
- `T_data_converged`: từ lúc dependency phục hồi đến khi replica/read model đạt consistency predicate.
- `T_business_recovered`: từ lúc fault bắt đầu hoặc kết thúc theo contract đến khi hành trình nghiệp vụ đạt lại SLO và invariant.

Ví dụ:

\[
T_{stable\_success} = t_{SLI\_stable} - t_{dependency\_restored}
\]

Nếu cần đo RTO, phải nêu rõ RTO bắt đầu tại thời điểm nào. Có thể đo từ fault onset đến khi business journey phục hồi, trong khi `T_stable_success` chỉ đo phần từ khi dependency được xác nhận hoạt động trở lại. Hai đại lượng trả lời hai câu hỏi khác nhau.

### 2.1. Cửa sổ xác nhận ổn định

Một response thành công đơn lẻ có thể là kết quả ngẫu nhiên hoặc chỉ đi qua một replica khỏe. Định nghĩa một stability window đủ đại diện, ví dụ một khoảng thời gian hoặc số lượng operation liên tiếp, trong đó:

- Success rate đạt ngưỡng.
- p95/p99 latency nằm trong mục tiêu.
- Error/timeout/retry rate không tăng bất thường.
- Connection pool không còn pending bất thường.
- Queue age/backlog giảm theo kế hoạch.
- Dependency không bị saturation do recovery traffic.

Không tự chọn cửa sổ sau khi nhìn thấy kết quả. Ngưỡng và thời lượng cần được phê duyệt theo SLO và business deadline.

## 3. Xây dựng consistency contract cho recovery

Trước khi retry operation hoặc drain backlog, cần biết kết quả nào đã commit và kết quả nào còn chưa rõ.

Hợp đồng nên nêu:

- Dependency xác nhận operation ở thời điểm nào.
- Caller timeout có thể xảy ra sau khi dependency đã commit hay không.
- Operation có idempotency key hoặc request identity ổn định không.
- Retry có thể tạo side effect trùng không.
- Queue ACK/offset được commit trước hay sau side effect bền vững.
- Operation nào được phép replay và operation nào cần reconciliation.
- Dữ liệu nào phải hội tụ sau recovery và trong thời hạn nào.

Một request timeout không chứng minh dependency chưa xử lý. Nếu server đã commit nhưng response bị mất, retry với ID mới có thể tạo giao dịch thứ hai. Với operation có side effect, dùng idempotency key ổn định và tra cứu trạng thái trước khi gửi lại khi kết quả không rõ.

Phân loại operation trong test:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Confirmed success | Có bằng chứng commit/response thành công | Không replay như operation mới |
| Confirmed rejected | Có bằng chứng bị từ chối trước side effect | Có thể retry theo policy nếu lỗi tạm thời |
| Timeout/unknown | Caller không biết dependency đã commit hay chưa | Tra cứu theo operation ID/idempotency key |
| Queued | Đã lưu bền vững để xử lý sau | Giữ thứ tự và replay theo policy |
| In-flight | Đang xử lý khi dependency lỗi | Xác định commit/rollback trước khi retry |
| Dead-lettered | Đã vượt retry policy hoặc lỗi không thể tự xử lý | Phân tích và replay có kiểm soát |

## 4. Các giai đoạn của dependency recovery

Một dependency có thể phục hồi qua nhiều giai đoạn. Đo riêng từng giai đoạn giúp tìm bottleneck.

1. **Fault removal:** fault injector ngừng tác động hoặc dependency được khôi phục.
2. **Process/service startup:** process, listener hoặc node khởi động.
3. **Internal recovery:** database replay log, broker phục hồi partition, cache nạp trạng thái hoặc service hoàn tất migration/recovery.
4. **Health confirmation:** probe kiểm tra dependency đạt điều kiện cơ bản.
5. **Capacity stabilization:** CPU, memory, disk, connection và queue trở lại vùng an toàn.
6. **Client reconnect:** caller loại connection lỗi, refresh DNS/discovery và tạo connection mới.
7. **Traffic admission:** circuit breaker hoặc routing cho phép traffic tăng dần.
8. **Retry/backlog replay:** operation tồn đọng được gửi lại và xử lý.
9. **Data convergence:** replica, consumer và read model bắt kịp.
10. **Business SLI restoration:** hành trình đạt lại SLO ổn định.

Không nhất thiết mọi dependency có đủ mười giai đoạn, nhưng báo cáo cần nêu những bước thực sự áp dụng. Một database có thể trả ping trong khi recovery replay chưa xong; một broker có thể nhận connection nhưng partition leader chưa ổn định.

## 5. Retry khi dependency vừa hoạt động trở lại

Retry giúp xử lý lỗi tạm thời, nhưng nếu mọi caller cùng retry ngay khi dependency phục hồi, lượng request có thể tăng đột biến. Dependency vừa thoát outage lại bị quá tải và rơi vào chu kỳ lỗi mới.

Một retry policy cần xác định:

- Loại lỗi được retry và loại lỗi không được retry.
- Maximum attempts hoặc retry budget theo operation/time window.
- Exponential backoff và jitter.
- Per-attempt timeout và end-to-end deadline.
- Idempotency semantics.
- Retry ở tầng nào: client, service, queue consumer hay gateway.
- Điều kiện dừng retry và dead-letter policy.
- Cách quan sát attempt count và kết quả cuối cùng.

Không retry mọi lỗi 4xx, validation error hoặc lỗi nghiệp vụ vĩnh viễn. Retry lỗi không thể tự hết sẽ làm tăng tải mà không tăng xác suất thành công.

### 5.1. Exponential backoff và jitter

Một policy thường tăng thời gian chờ theo số lần thử và giới hạn ở mức tối đa:

\[
delay_n = \min(cap, base \times 2^n)
\]

Thêm jitter để các caller không thức dậy cùng thời điểm. Ví dụ full jitter:

\[
sleep_n \sim Uniform(0, delay_n)
\]

Các công thức chỉ là mô hình; cần kiểm tra semantics cụ thể của thư viện. Nếu tất cả instance dùng cùng backoff không jitter, hàng nghìn request có thể retry đồng bộ, tạo thundering herd.

### 5.2. Retry budget và giới hạn nhiều tầng

Nếu một request được retry ở nhiều tầng, số lần gọi downstream có thể nhân lên. Ví dụ ba tầng mỗi tầng cho phép ba attempt có thể tạo tối đa nhiều lần gọi hơn dự kiến. Hãy xác định một budget end-to-end và tránh retry lặp ở client, gateway, service và queue mà không phối hợp.

Retry budget có thể giới hạn:

- Số attempt bổ sung trên tổng request.
- Tỷ lệ retry so với request mới.
- Số retry đồng thời.
- Số operation đang chờ retry.
- Thời gian tối đa operation được giữ trước khi hết deadline.

Khi budget cạn, trả lỗi có kiểm soát, lưu operation vào queue bền vững nếu phù hợp hoặc chuyển sang degraded mode. Không tạo retry vô hạn.

## 6. Circuit breaker và half-open recovery

Circuit breaker thường có ba trạng thái:

- **CLOSED:** request được phép đi qua; lỗi được ghi nhận.
- **OPEN:** request bị chặn hoặc fail-fast khi dependency đang không khỏe.
- **HALF_OPEN:** cho phép một số probe/operation giới hạn để xác minh dependency đã phục hồi.

Khi dependency vừa trở lại, half-open giúp tránh mở toàn bộ traffic ngay lập tức. Nếu probe thành công đủ điều kiện, breaker chuyển CLOSED; nếu thất bại, breaker quay lại OPEN theo policy.

Các điểm cần kiểm thử:

- Điều kiện mở breaker: failure ratio, consecutive errors, slow calls hoặc cửa sổ đo.
- Open duration và cách tính thời điểm thử lại.
- Số probe được phép ở HALF_OPEN.
- Probe có đại diện cho operation thực tế hay chỉ kiểm tra TCP/health endpoint.
- Khi probe thất bại, breaker có đóng/mở lại đúng không.
- Khi breaker đóng, traffic có được ramp-up hay dồn đồng loạt.
- Nhiều instance có breaker state độc lập hay chia sẻ.

Nếu mỗi instance tự mở breaker và cùng chuyển HALF_OPEN, tổng số probe có thể vượt capacity dependency. Cần đo tổng probe rate trên toàn fleet.

## 7. Connection pool, DNS và client state sau recovery

Dependency phục hồi không tự làm mọi client connection trở nên hợp lệ. Các nguyên nhân khiến caller tiếp tục thất bại:

- Connection đã bị remote đóng nhưng pool vẫn giữ như idle/valid.
- DNS record hoặc service discovery cache còn endpoint cũ.
- TLS session/certificate hoặc connection authentication cần refresh.
- Keep-alive và maximum connection age không phù hợp.
- Client không reconnect sau network reset.
- Pool bị cạn vì connection cũ không được trả hoặc request vẫn giữ lease.
- Client-side timeout quá ngắn so với dependency warm-up.

Đo các metric:

- Active/idle/pending connection.
- Connection acquire wait và timeout.
- Connect/TLS handshake latency.
- Stale connection failure và reconnect count.
- DNS lookup/cache age và endpoint change.
- Connection creation rate và pool eviction.
- Request retry theo endpoint/instance.

Không chỉ restart toàn bộ client để làm xanh dashboard. Test cần chứng minh cơ chế connection validation, eviction, DNS refresh và reconnect hoạt động theo policy. Restart có thể là một bước recovery được duyệt, nhưng cần ghi tác động và thời gian của nó.

## 8. Backlog drain khi dependency trở lại

Trong outage, công việc có thể tích lũy ở queue, retry store, outbox hoặc client buffer. Khi dependency hoạt động lại, hệ thống phải xử lý request mới đồng thời với backlog.

Nếu backlog ban đầu là (B), tốc độ xử lý là μ và tốc độ công việc mới đến là λ, trong điều kiện ổn định với μ lớn hơn λ, thời gian drain xấp xỉ:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

Đây là ước lượng đơn giản. Thực tế còn phụ thuộc concurrency, payload, retry, partition skew, rate limit và capacity thay đổi theo thời gian. Nếu μ không lớn hơn λ, backlog không thể giảm bền vững.

Đo:

- Queue depth và oldest message age.
- Enqueue rate, processing rate và successful completion rate.
- Retry/dead-letter count và redelivery.
- Consumer concurrency và dependency capacity.
- Backlog theo partition/tenant để phát hiện skew.
- Thời điểm queue bắt đầu giảm và về ngưỡng mục tiêu.
- Số operation đã được replay, hoàn tất, bỏ qua hoặc cần xử lý thủ công.

Không coi queue depth bằng không là bằng chứng đầy đủ. Message có thể bị dead-letter, drop hoặc ACK sai. Đối chiếu ID và trạng thái nghiệp vụ cuối cùng.

## 9. Tránh thundering herd và retry storm

Sau outage, một lượng lớn client có thể cùng thức dậy, reconnect và retry. Điều này gây:

- Connection storm và TLS handshake spike.
- CPU tăng do authentication, parsing và JIT/cold cache.
- Database pool và broker connection bị chiếm đồng loạt.
- Retry làm request mới bị chậm, tạo thêm timeout và retry.
- Queue tăng nhanh hơn tốc độ drain.
- Autoscaler tạo instance mới nhưng mỗi instance lại mở thêm connection.

Các biện pháp giảm rủi ro:

- Exponential backoff với jitter.
- Retry budget và concurrency cap.
- Circuit breaker half-open với probe giới hạn.
- Gradual traffic ramp-up hoặc token bucket.
- Connection pool warm-up có giới hạn.
- Admission control và load shedding cho operation không thiết yếu.
- Giới hạn số consumer/worker tăng đồng thời.
- Ưu tiên operation theo business criticality và deadline.
- Tách recovery traffic khỏi request mới trong metric và capacity plan.

Test cần đo cả tổng request rate và tỷ lệ request mới/retry/probe. Chỉ nhìn QPS tổng có thể không thấy phần tải phát sinh do recovery.

## 10. Giữ workload liên tục qua outage và recovery

Để đo recovery thực tế, workload generator nên tiếp tục hoạt động trong các pha đã định. Mỗi run cần chia:

1. Baseline trước outage.
2. Fault onset và phát hiện lỗi.
3. Dependency unavailable.
4. Dependency vừa phục hồi.
5. Client reconnect/circuit half-open.
6. Retry và backlog replay.
7. SLI ổn định trở lại.
8. Post-recovery steady state.

Ghi offered load và achieved throughput riêng. Với open-loop, generator tiếp tục phát theo arrival rate đã định; điều này giúp quan sát queueing và timeout. Với closed-loop, ghi concurrency và response time vì throughput có thể tự giảm khi service chậm.

Nếu workload được pause trong outage để bảo vệ dependency, báo cáo phải ghi chính xác. Khi resume, đo burst phát sinh và không coi thời gian pause là dependency recovery time.

## 11. Thiết kế fault scenario cho dependency recovery

Một bài test tốt không chỉ mô phỏng dependency chết hoàn toàn. Nhiều dependency phục hồi từng phần hoặc chập chờn.

| Scenario | Điều kiện | Câu hỏi cần trả lời |
|---|---|---|
| Hard outage rồi restore | Dependency không phản hồi trong một cửa sổ rồi hoạt động lại | Caller mất bao lâu để ổn định? |
| Partial recovery | Chỉ một số replica/endpoint khỏe | Routing có tránh node lỗi và phân phối tải đúng không? |
| Slow recovery | Dependency trả response nhưng latency cao | Breaker/retry có làm tăng tải không? |
| Flapping | Healthy/unhealthy xen kẽ | Breaker và health monitor có dao động gây retry storm không? |
| Capacity-limited recovery | Dependency khỏe nhưng chỉ chịu một phần peak load | Traffic ramp-up và admission control có bảo vệ dependency không? |
| Connection reset | Server restart làm socket cũ mất hiệu lực | Pool có loại stale connection và reconnect không? |
| DNS/service discovery change | Endpoint thay đổi khi phục hồi | Client có refresh record và ngừng gọi endpoint cũ không? |
| Queue backlog | Công việc tồn đọng trong outage | Backlog drain có nhanh hơn tốc độ công việc mới đến không? |
| Auth/TLS recovery | Credential/session/certificate được refresh | Client có thiết lập session hợp lệ sau recovery không? |

Fault injector phải được xác minh độc lập. Nếu kịch bản dự kiến partial outage nhưng mọi endpoint đều khỏe, kết quả không chứng minh được hành vi cần kiểm tra.

## 12. Metric và log cần thu

### 12.1. Dependency metrics

- Health/readiness theo endpoint và replica.
- Request success/error/timeout rate.
- p50/p95/p99 latency và saturation.
- Connection count, accept rate, pool usage và rejected connection.
- CPU, memory, thread/worker, disk/network và queue.
- Database connection/transaction, broker leader/consumer và cache hit/miss nếu liên quan.

### 12.2. Caller/retry metrics

- Retry attempts theo operation và attempt number.
- Retry budget consumed/exhausted.
- Backoff duration và scheduled retry count.
- Circuit breaker state transition và half-open probe result.
- Client connect/TLS/DNS latency.
- Pool active/idle/pending/acquire timeout.
- Timeout/cancellation và in-flight request count.
- Success rate theo first attempt và eventual success.

### 12.3. Recovery/business metrics

- Time to first successful request.
- Time to stable success rate và latency.
- Queue depth/oldest age và drain duration.
- Operation completed/unknown/dead-lettered.
- Data reconciliation và duplicate/missing side effect.
- SLI/SLO burn trong outage và recovery window.
- RTO theo end-to-end predicate.

Mỗi event nên gắn `test_run_id`, `scenario_id`, `fault_id`, `operation_id`, `attempt_id`, `trace_id` và dependency endpoint/instance. Dùng clock source thống nhất hoặc ghi clock skew; không suy ra thứ tự phân tán chỉ từ timestamp không đồng bộ.

## 13. Định nghĩa SLI/SLO cho recovery

SLI cần phản ánh cả operation đầu tiên và kết quả cuối cùng:

| SLI | Cách đo | Ý nghĩa |
|---|---|---|
| First-attempt success | Operation thành công ngay lần đầu / tổng operation | Mức gián đoạn caller trực tiếp |
| Eventual operation success | Operation hoàn tất cuối cùng trong deadline / tổng operation | Khả năng retry/recovery hoàn tất công việc |
| Retry amplification | Tổng downstream attempts / logical operations | Tải phát sinh do retry |
| Time to stable success | Từ dependency restored đến SLI ổn định | Recovery time của caller path |
| Backlog drain time | Từ restore đến queue về ngưỡng mục tiêu | Khả năng xử lý công việc tồn đọng |
| Data convergence time | Từ restore đến consistency predicate | Thời gian read model/replica bắt kịp |
| Duplicate/lost operation | Số operation bị trùng/mất theo invariant | Correctness và durability |

SLO cần nêu denominator, window, deadline và loại operation. Ví dụ minh họa: 99% operation có thể retry phải hoàn tất trong 30 giây sau khi dependency được khôi phục; p99 của request mới trở lại mục tiêu trong 2 phút; backlog drain trong 5 phút; không có side effect trùng. Đây chỉ là ví dụ, không phải mặc định cho mọi service.

Đừng chỉ đo tỷ lệ cuối cùng thành công. Một operation mất 10 phút retry có thể cuối cùng thành công nhưng vẫn vi phạm deadline nghiệp vụ. Báo cáo first-attempt success, eventual success và completion-within-deadline riêng.

## 14. Phân biệt recovery time với RTO/RPO

Các phép đo có liên quan nhưng không thay thế nhau:

- **Dependency recovery time:** dependency trở lại health/capacity predicate.
- **Client path recovery time:** caller thiết lập connection và thực hiện operation thành công ổn định.
- **Backlog drain time:** công việc tồn đọng được xử lý về ngưỡng mục tiêu.
- **Data convergence time:** replica/read model đạt consistency predicate.
- **RTO:** thời gian tối đa để hành trình/service trở lại mức hoạt động chấp nhận được theo contract.
- **RPO:** mức dữ liệu tối đa có thể mất theo recovery contract.

Ví dụ: dependency phục hồi sau 40 giây, client path thành công ổn định sau 55 giây, backlog drain sau 4 phút, read model hội tụ sau 6 phút. Nếu business RTO kết thúc khi request mới đạt lại SLO, RTO có thể là 55 giây; nếu contract yêu cầu cả backlog và read model hoàn tất, RTO end predicate sẽ muộn hơn. Phải nêu contract thay vì chọn mốc thuận lợi.

RPO cần đối chiếu operation đã ACK, event đã publish và trạng thái dữ liệu sau recovery. Không suy ra RPO từ thời gian retry hoặc queue drain.

## 15. Thiết kế test từng bước

Một quy trình thực hành:

1. **Chốt giả thuyết:** nêu dependency, loại outage, workload, hành vi mong đợi và recovery objective.
2. **Xác định contract:** consistency, idempotency, retryable errors, SLO, RTO/RPO và invariant.
3. **Chuẩn bị topology:** phiên bản dependency, replica, endpoint, routing, pool, circuit breaker và queue.
4. **Chuẩn bị workload:** request mix, arrival rate, concurrency, dataset, operation ID và generator capacity.
5. **Tạo baseline:** đo SLI, dependency capacity, pool, retry và queue trước fault.
6. **Tiêm lỗi:** gây outage/partial/slow/flapping theo plan; xác minh fault thực tế.
7. **Duy trì workload:** tiếp tục request theo profile; ghi first-attempt failure, timeout và retry.
8. **Khôi phục dependency:** loại bỏ fault; ghi health, capacity và endpoint state.
9. **Quan sát caller recovery:** circuit half-open, reconnect, DNS refresh, retry và success ổn định.
10. **Theo dõi backlog:** đo processing rate, oldest age, queue drain và saturation.
11. **Đối chiếu dữ liệu:** tra cứu operation unknown, kiểm tra idempotency và invariant.
12. **Đánh giá:** tính recovery durations, SLI/SLO, RTO/RPO và phân loại PASS/FAIL/INCONCLUSIVE.
13. **Lưu bằng chứng:** manifest, timeline, logs, metrics, traces, fault events và reconciliation.

Không chạy nhiều fault đồng thời nếu mục tiêu là quy nguyên nhân cho một dependency. Compound failure cần giả thuyết và acceptance riêng.

## 16. Ví dụ thực hành: Inventory API phục hồi sau outage

Một Order Service gọi Inventory API để reserve hàng. Trong outage, service lưu một số operation vào durable queue và retry các operation an toàn theo idempotency key.

**Giả thuyết:** sau khi Inventory API hoạt động lại, circuit breaker chuyển HALF_OPEN có giới hạn, caller reconnect thành công, retry không tạo reservation trùng và backlog drain trong recovery objective trong khi request mới vẫn được phục vụ.

**Chuẩn bị:** ghi version Inventory API, topology, client pool, timeout, retry policy, breaker threshold, queue config, workload profile và operation ledger. Mỗi reservation có order ID và idempotency key ổn định.

**Baseline:** chạy workload ổn định, đo first-attempt success, p99, pool usage, queue depth và Inventory capacity.

**Fault:** làm Inventory API trả timeout trong 90 giây. Xác minh caller nhận timeout, breaker mở và operation được phân loại đúng. Workload tiếp tục theo arrival rate đã duyệt.

**Recovery:** loại bỏ fault nhưng giới hạn capacity dependency ở mức thấp hơn peak trong giai đoạn đầu. Quan sát health, half-open probes, connection creation, retry rate và backlog. Sau đó tăng capacity theo kế hoạch.

**Đối chiếu:** đo thời gian first success, stable success, backlog drain và data convergence. Tra cứu operation timeout/unknown theo idempotency key; kiểm tra mỗi order chỉ có một reservation và không có operation bị mất.

**Kết luận:** PASS khi SLI/SLO và recovery objective đạt, retry amplification trong budget, backlog drain và invariant đúng. Nếu endpoint health xanh nhưng caller vẫn dùng connection stale hoặc retry storm làm Inventory quá tải, test FAIL theo acceptance criteria.

## 17. Mẫu kế hoạch đo dependency recovery

```yaml
dependency_recovery_experiment:
  experiment_id: inventory-api-recovery-under-load-01
  dependency:
    service: inventory_api
    endpoint_scope: approved_test_endpoints
    health_predicate: approved_health_and_capacity_check
  contract:
    retryable_errors:
      - timeout
      - selected_transient_5xx
    idempotency_key: stable_per_business_operation
    rto_target: approved_duration
    backlog_drain_target: approved_duration
    invariants:
      - no_duplicate_reservation
      - no_lost_acknowledged_operation
      - final_inventory_state_valid
  caller:
    timeout_policy: approved_deadline
    retry_policy: bounded_exponential_backoff_with_jitter
    retry_budget: approved_budget
    circuit_breaker: bounded_half_open_probes
    connection_pool: approved_limits
  workload:
    model: open_loop
    offered_rate: approved_rate
    request_mix: approved_mix
    continue_during_outage: true
    continue_during_recovery: true
  fault:
    type: dependency_timeout_then_restore
    fault_id: inventory-outage-01
    duration: approved_window
    recovery_capacity_ramp: approved_schedule
  measurements:
    - dependency_health_and_capacity
    - first_attempt_and_eventual_success
    - retry_amplification_and_budget
    - circuit_state_and_probe_result
    - connection_reconnect_and_pool_wait
    - time_to_first_success
    - time_to_stable_success
    - backlog_depth_oldest_age_and_drain_time
    - data_convergence_and_invariant_results
  acceptance:
    stable_sli_within_target: true
    retry_within_budget: true
    backlog_drained_within_target: true
    all_invariants_pass: true
  stop_conditions:
    - dependency_safety_threshold_exceeded
    - retry_storm_detected
    - duplicate_irreversible_side_effect
    - out_of_scope_impact
```

Các giá trị `approved_*` phải được thay bằng contract, capacity và SLO thực tế. Template không phải cấu hình production mặc định.

## 18. PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Fault và thời điểm dependency phục hồi được xác minh độc lập.
- Workload đạt mục tiêu và tiếp tục qua recovery theo kế hoạch.
- Dependency đạt health/capacity predicate đã định.
- Client reconnect, circuit breaker và retry hoạt động theo policy.
- Retry amplification và probe traffic nằm trong budget.
- SLI/SLO phục hồi trong thời hạn; backlog drain và data convergence đạt mục tiêu.
- Operation đã ACK được bảo toàn; operation unknown được reconciliation.
- Không có duplicate side effect hoặc invariant bị vi phạm.
- Artifact đủ để tái dựng timeline và tính các recovery duration.

**FAIL** khi:

- Dependency healthy nhưng caller path không phục hồi trong objective.
- Retry storm/connection storm làm dependency tái suy giảm.
- Circuit breaker đóng quá sớm hoặc half-open probe vượt capacity.
- Backlog không giảm vì processing rate không vượt arrival rate.
- Operation đã ACK bị mất, side effect trùng hoặc dữ liệu không hội tụ.
- SLI/SLO hoặc RTO không đạt theo contract.

**INCONCLUSIVE** khi fault không được xác minh, workload generator không đạt, telemetry thiếu, không có operation ledger để đối chiếu hoặc health predicate không phản ánh dependency path thực; chưa có vi phạm bắt buộc khác được xác minh.

Không kết luận PASS chỉ vì health endpoint xanh hoặc một request thử thành công. Cần xác minh service path ổn định, backlog và dữ liệu cuối cùng.

## 19. Điều kiện dừng và an toàn

Recovery test có thể làm dependency vừa phục hồi bị quá tải lần nữa. Chốt stop condition trước khi chạy:

- Dependency error/latency/saturation vượt ngưỡng dừng.
- Retry amplification hoặc concurrent retry vượt budget.
- Backlog/oldest age vượt capacity hoặc retention limit.
- Có duplicate side effect không thể đảo ngược.
- Operation đã ACK có dấu hiệu mất hoặc sai trạng thái.
- Fault lan ra ngoài endpoint/namespace test.
- Load generator hoặc telemetry mất khả năng đo đáng tin cậy.
- Không thể loại bỏ fault hoặc rollback recovery schedule an toàn.

Khi dừng, giảm hoặc dừng recovery traffic theo runbook, giữ lại operation ledger và fault timeline, bảo vệ dependency và thực hiện reconciliation. Không xóa queue hoặc reset retry state chỉ để làm backlog biến mất khi chưa xác định tác động dữ liệu.

## 20. Những sai lầm thường gặp

- **Dùng health check làm end time.** Dependency có thể healthy nhưng caller chưa reconnect hoặc backlog chưa drain.
- **Chỉ đo first successful request.** Một request thành công không chứng minh SLI đã ổn định.
- **Retry tất cả lỗi.** Lỗi vĩnh viễn và lỗi nghiệp vụ không tự hết khi retry.
- **Không có jitter.** Caller đồng loạt retry và gây thundering herd.
- **Retry ở nhiều tầng.** Attempt count nhân lên ngoài dự kiến.
- **Không dùng idempotency.** Timeout sau commit có thể tạo side effect trùng.
- **Đóng breaker cho toàn fleet cùng lúc.** Probe/traffic burst có thể làm dependency quá tải.
- **Chỉ đo queue depth.** Bỏ qua oldest age, DLQ và operation bị mất.
- **Dừng workload trong recovery.** Không đo được khả năng xử lý backlog cùng traffic mới.
- **Không phân biệt dependency time với business RTO.** Chọn sai mốc kết thúc recovery.
- **Không kiểm tra capacity sau khi dependency lên lại.** Dependency có thể khỏe nhưng chưa chịu được peak load.
- **Không đối chiếu operation unknown.** Retry có thể mất hoặc nhân đôi nghiệp vụ.

Đo khả năng phục hồi khi dependency hoạt động trở lại đòi hỏi quan sát toàn bộ đường đi từ dependency health đến caller success ổn định, backlog drain và dữ liệu hội tụ. Retry có giới hạn, backoff có jitter, circuit breaker half-open, connection refresh và admission control giúp recovery không tạo thêm outage. Khi workload tiếp tục qua recovery và operation được đối chiếu bằng ID cùng invariant, nhóm có thể chứng minh hệ thống thực sự phục hồi theo SLI/SLO và RTO/RPO thay vì chỉ thấy một health check chuyển xanh.
