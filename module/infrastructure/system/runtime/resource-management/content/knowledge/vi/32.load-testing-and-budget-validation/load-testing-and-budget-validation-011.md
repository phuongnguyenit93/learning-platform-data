# Kiểm thử nhiều tenant để đánh giá cô lập và công bằng

## 1. Mục tiêu của kiểm thử đa tenant

Trong một service multi-tenant, nhiều khách hàng dùng chung process, CPU, heap, thread pool, connection pool, cache và hạ tầng downstream. Một tenant có tải đột biến hoặc hành vi bất thường có thể làm tăng queue wait, GC, CPU throttling hoặc pool contention của tenant khác. Kiểm thử cần chứng minh hệ thống giữ được giới hạn tài nguyên và phân phối năng lực phục vụ theo chính sách đã công bố.

Hai thuộc tính cần đánh giá riêng:

- **Cô lập (isolation):** tải, lỗi hoặc resource exhaustion của tenant A không làm tenant B vượt SLO hay mất quyền sử dụng tài nguyên đã cam kết ngoài mức suy giảm cho phép.
- **Công bằng (fairness):** khi nhiều tenant cùng có nhu cầu, năng lực phục vụ được phân phối theo chính sách đã cấu hình, chẳng hạn equal share, weighted share, quota hoặc priority.

Cô lập không có nghĩa mọi tenant phải chạy trên process riêng. Công bằng cũng không có nghĩa mọi tenant luôn nhận throughput bằng nhau. Tenant có weight, quota, workload cost hoặc mức ưu tiên khác nhau có thể được phục vụ khác nhau; điều quan trọng là kết quả phù hợp chính sách và không tạo starvation ngoài dự kiến.

Bài kiểm thử phải trả lời:

- Một tenant bão hòa có làm tenant khác tăng latency, timeout hoặc error không?
- Tenant có vượt rate, concurrency, queue, memory/cache hoặc connection budget của mình không?
- Scheduler có phân phối CPU/worker/pool capacity theo weight khi các tenant đều có backlog không?
- Tenant ít tải có được phục vụ nhanh mà không bị giữ chỗ tài nguyên quá mức?
- Burst, retry storm hoặc tenant churn có gây mất công bằng kéo dài không?
- Khi một tenant bị throttling, dữ liệu và trạng thái của tenant khác có còn nguyên vẹn không?

## 2. Mô hình tài nguyên và chính sách tenant

Trước khi tạo tải, ghi rõ tài nguyên nào được chia sẻ và cơ chế kiểm soát ở từng lớp.

| Tài nguyên | Cách chia sẻ thường gặp | Kiểm soát cần kiểm thử |
|---|---|---|
| CPU | Thread pool, executor, process/container | Tenant weight, concurrency cap, fair queue |
| Heap | Object graph và cache trong cùng JVM | Giới hạn kích thước request, tenant cache quota, eviction |
| Off-heap/direct memory | Buffer pool hoặc native allocator dùng chung | Buffer ownership, pool bound, release và admission |
| Threads | Platform/virtual threads và executor | Per-tenant in-flight cap, bounded task queue |
| File/socket | Process FD table và network namespace | Connection pool bound, timeout, cleanup |
| Connection pool | Pool dùng chung hoặc pool theo tenant | Max connections, acquire fairness, pending queue |
| Cache | Shared cache hoặc namespace theo tenant | Quota, eviction policy, key isolation |
| Queue | Shared queue hoặc queue theo tenant | Bounded depth, fair scheduling, queue age |
| Downstream | Database, broker, API, storage | Tenant quota, global budget, circuit breaker |

Tạo một bảng chính sách cho mỗi tier hoặc tenant class:

| Thuộc tính | Ví dụ giá trị cần chốt |
|---|---|
| Tenant ID/tier | tenant-A, standard |
| Weight | 1 hoặc 3 |
| Request rate limit | requests/second |
| In-flight concurrency | số request đồng thời tối đa |
| Queue limit | số task và queue age tối đa |
| Burst allowance | token capacity hoặc thời gian burst |
| CPU/service share | weight hoặc budget nếu hệ thống hỗ trợ |
| Cache/data budget | byte, entry count hoặc quota |
| Connection budget | pool max hoặc share được cấp |
| SLO | latency percentile và error budget |

Các giá trị trong bảng phải lấy từ cấu hình sản phẩm hoặc thỏa thuận dịch vụ. Không tự chọn một con số rồi coi đó là cam kết của hệ thống.

Tenant identity phải được xác định từ cơ chế authentication/authorization đáng tin cậy. Không dùng header do load generator tùy ý gửi làm bằng chứng tenant isolation nếu production lấy tenant từ token hoặc credential. Test data và tenant ID phải tách biệt để phát hiện truy cập chéo.

## 3. Định nghĩa isolation và fairness trước khi chạy

Chuyển yêu cầu định tính thành điều kiện đo được.

**Isolation criteria** có thể gồm:

- Khi tenant A đạt mức tải cực đại được phép, tenant B vẫn đạt latency/error SLO.
- Tenant A bị rate-limit hoặc queue-limit mà không làm cạn queue, thread hoặc connection budget toàn cục.
- Tenant B không bị starvation khi A gửi request liên tục.
- Cache eviction, dữ liệu, quota và trạng thái job của A không làm thay đổi dữ liệu của B.
- Khi dependency của A lỗi hoặc chậm, bulkhead/circuit breaker ngăn ảnh hưởng lan sang tenant khác.

**Fairness criteria** có thể gồm:

- Các tenant cùng tier và cùng workload nhận service share gần nhau khi cùng bão hòa.
- Tenant có weight cao nhận share tương ứng chính sách đã công bố.
- Tenant có nhu cầu thấp không bị ép nhận phần tải thừa chỉ để đạt tỷ lệ chia đều.
- Tenant bị throttling không giữ slot hoặc permit vô thời hạn.
- Queue wait và tail latency không chênh lệch bất hợp lý giữa các tenant tương đương.

Đặt trước cửa sổ đo, ngưỡng sai lệch, SLO và thời gian phục hồi. Một lần chạy không đạt tiêu chí không nên được diễn giải sau khi đã thấy kết quả bằng cách đổi định nghĩa fairness.

## 4. Thiết kế workload đại diện

Dùng workload có nhiều loại chi phí vì request count không phản ánh resource consumption. Một request nhỏ có thể tốn ít CPU/memory, trong khi request khác có payload lớn, truy vấn đắt hoặc giữ connection lâu.

Xây dựng workload mix theo các chiều:

- **CPU-bound:** serialization, compression, hashing hoặc tính toán.
- **Memory-bound:** payload lớn, object allocation, aggregation và cache population.
- **I/O-bound:** database, object storage, broker hoặc HTTP dependency.
- **Concurrency-bound:** request chờ lock, semaphore, executor hoặc connection pool.
- **Long-lived:** stream, websocket, subscription hoặc job chạy lâu.
- **Burst:** tăng tải nhanh rồi trở về steady-state.
- **Churn:** tạo/xóa tenant, token, cache namespace hoặc connection trong khi tải đang chạy.

Ghi tỷ lệ từng loại operation và phân phối payload. Nếu chỉ dùng request đồng nhất, kết quả có thể che khuất tenant gây tải nặng hơn dù request rate của họ thấp.

## 5. Ma trận kịch bản đa tenant

Ít nhất cần có các kịch bản sau; số tenant và mức tải phải phù hợp capacity mục tiêu.

| Kịch bản | Tenant behavior | Mục tiêu |
|---|---|---|
| Baseline riêng lẻ | Mỗi tenant chạy một mình | Đo năng lực và SLO nền |
| Equal load | N tenant cùng tải và cùng tier | Kiểm tra chia sẻ đồng đều |
| Weighted load | Tenant có weight khác nhau, cùng backlog | Kiểm tra weighted fairness |
| Noisy neighbor | Một tenant chạy sát hoặc vượt quota | Đo ảnh hưởng lên tenant khác |
| Skewed demand | Một tenant tải cao, nhiều tenant tải thấp | Kiểm tra admission và starvation |
| Burst collision | Nhiều tenant burst cùng lúc | Kiểm tra queue, token bucket và headroom |
| Slow tenant | Một tenant có request/dependency chậm | Kiểm tra giữ slot và bulkhead |
| Retry storm | Một tenant retry sau timeout/429/503 | Kiểm tra retry budget và containment |
| Tenant churn | Tenant mới xuất hiện/rời đi liên tục | Kiểm tra state, cache và scheduler |
| Large population | Nhiều tenant, phần lớn idle hoặc tải rất thấp | Kiểm tra metadata, queue, cache namespace và pool overhead |
| Hot tenant data | Một tenant truy cập hot key hoặc partition | Kiểm tra cache/DB contention |
| Resource leak | Một tenant tạo buffer/socket/task tăng dần | Kiểm tra cleanup và giới hạn |
| Recovery | Dừng tải gây nhiễu rồi quan sát phần còn lại | Đo thời gian phục hồi và backlog drain |

Không gộp tất cả kịch bản thành một lần chạy. Tách biến để xác định nguyên nhân khi một tiêu chí thất bại.

## 6. Fairness khi tenant có weight khác nhau

Nếu N tenant đều có backlog liên tục và cùng loại service unit, chính sách weight w_i có thể định nghĩa share kỳ vọng:

\[
share_i = \frac{w_i}{\sum_{j=1}^{N} w_j}
\]

Với weighted fair scheduling, throughput quan sát s_i nên được so sánh với weight trong cùng cửa sổ và cùng loại workload. Một cách chuẩn hóa là:

\[
x_i = \frac{s_i}{w_i}
\]

Nếu tất cả tenant đều bão hòa và workload tương đương, x_i gần nhau cho thấy phân phối gần với weight. Chỉ số Jain có thể dùng trên các giá trị normalized:

\[
J(x) = \frac{(\sum_{i=1}^{N}x_i)^2}{N\sum_{i=1}^{N}x_i^2}
\]

Jain index gần 1 biểu thị các giá trị x_i tương đối đồng đều. Với equal weight, dùng throughput hoặc completed work trực tiếp; với weighted policy, chuẩn hóa theo weight trước khi tính.

Chỉ tính fairness index cho nhóm tenant thực sự có backlog trong toàn bộ cửa sổ đánh giá và dùng cùng service unit. Tenant không có đủ demand không nên bị coi là nhận thiếu share. Với workload có cost khác nhau, đo completed work hoặc resource service units đã chuẩn hóa; request/second đơn thuần có thể gây kết luận sai.

Jain index không thay thế SLO, quota enforcement hay starvation check. Một hệ thống có thể có fairness index đẹp nhưng tất cả tenant đều chậm; hoặc một tenant vi phạm SLO dù tổng share vẫn cân bằng.

## 7. Chọn mô hình load generation phù hợp

Load generator phải mô phỏng cách request đến hệ thống, không chỉ tạo số request lớn.

- **Closed-loop:** mỗi virtual user gửi request tiếp theo sau khi request trước hoàn tất. Khi service chậm, tốc độ phát request tự giảm. Mô hình này phù hợp hành vi user chờ response nhưng có thể che khuất overload vì offered load giảm theo latency.
- **Open-loop:** generator phát request theo arrival rate định trước, độc lập với thời gian response. Mô hình này giúp quan sát queue growth và overload ở mức offered load cố định; cần giới hạn pending work và kiểm soát generator.
- **Arrival-rate ramp:** tăng dần request rate để tìm điểm bắt đầu vi phạm SLO và resource saturation.
- **Burst:** tăng nhanh trong thời gian ngắn để kiểm tra token bucket, admission control và queue bound.

Nếu dùng closed-loop, ghi cả số virtual user và achieved request rate. Nếu dùng open-loop, ghi offered, started, completed, dropped và rejected rate. Không chỉ nhìn completed throughput; khi queue bị đầy, request có thể bị drop trước khi được xử lý.

Tránh coordinated omission: nếu generator chỉ phát request mới sau khi response cũ hoàn tất, nó không ghi nhận latency của những request lẽ ra đã đến trong thời gian service bị treo. Dùng arrival-rate model hoặc công cụ có cơ chế ghi nhận latency theo thời điểm dự kiến phát request khi mục tiêu là đo overload.

Generator cũng có giới hạn CPU, network, ephemeral port và connection. Theo dõi CPU/memory/network của generator, phân phối tải qua nhiều generator khi cần và xác nhận generator còn headroom. Nếu generator bão hòa trước service, kết quả không hợp lệ.

## 8. Phân phối tenant traffic có kiểm soát

Tạo tenant set cố định cho từng scenario và giữ nguyên mapping trong suốt cửa sổ đo. Ví dụ:

| Nhóm | Số tenant | Weight | Hành vi |
|---|---:|---:|---|
| Premium | 2 | 4 | Tải liên tục, workload mix chuẩn |
| Standard | 6 | 1 | Tải liên tục, workload mix chuẩn |
| Low demand | 4 | 1 | Request thưa và burst ngắn |
| Noisy neighbor | 1 | 1 | Chạy đến rate/concurrency cap |
| Slow dependency | 1 | 1 | Request giữ connection lâu |

Đây chỉ là cấu trúc mẫu; thay số tenant và weight bằng chính sách thực tế.

Phân phối traffic cần tái lập được. Dùng random seed cố định hoặc lịch arrival deterministic khi so sánh hai phiên bản. Ghi tenant ID, tier, weight, operation type và payload class cho mỗi sample. Không để một tenant vô tình nhận nhiều operation nặng hơn rồi kết luận scheduler không công bằng.

Tách tenant identity khỏi worker/VU identity. Một VU có thể gửi request cho một tenant trong suốt scenario hoặc đổi tenant theo kịch bản churn đã định nghĩa; không trộn ngẫu nhiên nếu mục tiêu là đo per-tenant fairness.

## 9. Gắn tenant identity vào telemetry

Mỗi request sample nên có tenant label trong dữ liệu load test. Trong hệ thống metrics production, tránh đưa hàng triệu tenant ID vào label cardinality cao nếu tenant population lớn.

Có thể phân biệt hai lớp telemetry:

- **Load-test detail:** tenant ID đầy đủ trong output riêng, trace hoặc log có kiểm soát để phân tích từng tenant.
- **Operational aggregate:** tenant tier, shard, quota class hoặc top-N tenant được giới hạn; các tenant còn lại được gom nhóm.

Các metric per-tenant nên gồm:

- Offered, admitted, completed, rejected và timed-out requests.
- Throughput/completed work theo operation class.
- p50/p95/p99 latency và queue wait.
- In-flight requests, active workers và pending queue.
- CPU/service time nếu có attribution đáng tin cậy.
- Rate-limit hits, quota consumption và retry count.
- Connection acquire wait, active/idle connections và timeout.
- Cache entries/bytes, hit/miss/eviction theo tenant nếu cache hỗ trợ attribution.

Metric global nên gồm CPU, heap, GC, direct memory, thread count, FD, cgroup pressure, queue totals, pool utilization và downstream saturation. Cần xem cả per-tenant và global vì một tenant có thể trông khỏe trong metric riêng nhưng làm cạn shared resource.

Không gắn tenant ID vào metric chỉ dựa trên request header không đáng tin cậy. Lấy identity sau authentication/authorization để tránh tenant giả mạo và dữ liệu phân tích sai.

## 10. Đo isolation bằng tác động lên tenant không gây nhiễu

Chọn nhóm tenant control chạy workload ổn định trong suốt test. So sánh họ ở hai điều kiện:

1. Baseline: chỉ control tenants hoạt động.
2. Interference: giữ nguyên tải control, thêm noisy tenant hoặc scenario gây áp lực.

Với metric latency, có thể tính slowdown:

~~~text
slowdown_i = latency_i_during_interference / latency_i_at_baseline
~~~

Dùng cùng percentile, cùng operation mix và cửa sổ ổn định. Ví dụ p99 của control tenant ở interference phải so với p99 baseline của chính nhóm đó, không so p99 với average.

Theo dõi thêm:

- Error/timeout rate của control tenants.
- Queue wait và pending age.
- Rate-limit hoặc rejection của tenant gây nhiễu.
- CPU throttling, GC pause, memory pressure và pool wait.
- Thời gian control tenants trở lại baseline sau khi dừng noisy tenant.

Isolation đạt khi control tenants vẫn trong SLO và mức slowdown không vượt ngưỡng đã định, trong khi noisy tenant bị giới hạn ở đúng lớp tài nguyên. Nếu cả hệ thống đều chậm do capacity tổng thể không đủ, đó là capacity issue; không thể quy tất cả cho thiếu tenant isolation.

## 11. Cơ chế cô lập cần đưa vào phép thử

Một service có thể dùng một hoặc nhiều cơ chế. Mỗi cơ chế cần có bằng chứng vận hành tương ứng:

| Cơ chế | Mục tiêu | Cách thử |
|---|---|---|
| Per-tenant rate limit | Giới hạn request rate | Tenant A vượt limit, B vẫn được phục vụ |
| Concurrency limit | Giới hạn request đang xử lý | A giữ slot lâu, B không bị giữ hết worker |
| Bounded per-tenant queue | Giới hạn pending work | A queue đầy, B queue vẫn tiến triển |
| Weighted fair queue | Chia worker/service share | Các tenant bão hòa nhận share theo weight |
| Bulkhead executor/pool | Tách failure domain | Pool của A bão hòa nhưng pool B còn khả năng xử lý |
| Admission control | Từ chối sớm khi thiếu capacity | Reject trước khi tạo thêm task/buffer/connection |
| Circuit breaker | Ngăn dependency lỗi lan rộng | Dependency riêng của A lỗi, B không bị mở breaker |
| Cache quota/eviction | Giới hạn tenant data footprint | A tạo nhiều key không đẩy cache của B ra ngoài quota |
| Per-tenant retry budget | Chặn retry amplification | A retry nhiều không chiếm toàn bộ downstream capacity |

Rate limit đơn thuần không bảo đảm fairness nếu request cost khác nhau. Concurrency cap không bảo đảm bounded memory nếu mỗi request có payload hoặc buffer không giới hạn. Queue per tenant cũng cần một global bound để tổng số queue không vượt budget process.

## 12. Shared pool và per-tenant pool

Hai mô hình có trade-off khác nhau:

- **Shared pool:** tiết kiệm connection/thread khi tenant ít hoạt động, nhưng một tenant có thể chiếm slot nếu acquire scheduling không công bằng.
- **Per-tenant pool:** dễ đặt quota và containment hơn, nhưng tổng max connection có thể tăng theo số tenant và tạo overhead lớn.
- **Hybrid:** shared global pool có per-tenant permit/queue hoặc pool theo tenant tier. Cần kiểm thử cả fairness lẫn giới hạn tổng.

Đối với connection pool, đo acquire wait, active, idle, pending, timeout và connection lifetime theo tenant nếu có attribution. Đối với executor, đo active worker, queue size, queue age, rejected task và task service time.

Không chỉ đo max connection của từng tenant. Tổng budget phải thỏa giới hạn downstream và process:

~~~text
sum(pool_limit_i) <= global_connection_budget
~~~

Nếu tenant population có thể thay đổi, cần kiểm tra việc tạo pool mới, idle pool cleanup và giới hạn tổng số pool. Pool theo tenant không được tạo vô hạn chỉ vì có tenant mới.

## 13. Heap, cache và off-heap trong hệ thống multi-tenant

Trong một JVM dùng chung heap, không có ranh giới memory cứng tự nhiên giữa object của tenant A và B. Per-tenant cache quota hoặc giới hạn kích thước request có thể kiểm soát một số cấu trúc dữ liệu, nhưng không biến heap thành các vùng memory được bảo vệ riêng.

Đo theo tenant nếu hệ thống hỗ trợ attribution:

- Cache bytes/entries, hit/miss và eviction.
- In-flight payload size và request body buffering.
- Direct buffer allocation/retention theo subsystem hoặc tenant context.
- Job/result retention và số object sống lâu.
- Serialization/decompression expansion.

Đo global cùng lúc:

- Heap used/committed/max và post-GC occupancy.
- Allocation rate, GC pause/time và promotion.
- Direct/mapped buffer pool usage.
- Native memory/RSS/cgroup memory.
- Cache total size và eviction pressure.

Một tenant có thể làm tăng allocation rate hoặc churn cache của tenant khác dù object của họ không được giữ lâu. Kiểm thử cần quan sát GC và tail latency của control tenants, không chỉ memory được quy về tenant gây tải.

Với off-heap/direct memory, ownership và release phải rõ ràng. Tenant cancellation hoặc timeout cần giải phóng buffer, permit và task; kiểm tra leak sau khi dừng tenant workload.

## 14. CPU, worker và queue fairness

Nếu CPU là tài nguyên chia sẻ chính, request throughput có thể không phản ánh công bằng khi các operation có chi phí khác nhau. Thu thập service time hoặc CPU time theo operation class nếu hệ thống có attribution đáng tin cậy.

Với executor hoặc scheduler, đo:

- Worker active/idle và task service time.
- Queue depth, queue age và số task bị reject.
- Tenant share của completed work trong cửa sổ.
- Context switch, CPU usage và cgroup throttling.
- Worker bị giữ bởi blocking I/O hoặc lock.

Nếu scheduler dùng weighted fair queue, kiểm thử với tất cả tenant luôn có backlog và operation cost tương đương trước. Sau đó mới đổi sang workload cost khác nhau để kiểm tra weighted service theo work unit.

Một tenant có nhiều task nhỏ không nên được so sánh trực tiếp với tenant có ít task nhưng mỗi task chiếm CPU lâu. Có thể đo CPU milliseconds, byte processed hoặc operation class cost làm service unit. Ghi rõ cách quy đổi và không dùng estimate không được kiểm chứng để tuyên bố fairness.

Queue per tenant giúp tránh một hàng đợi lớn bị tenant có traffic cao chiếm hết, nhưng queue riêng không tự tạo fairness. Scheduler phải có chính sách dequeue giữa các queue; queue count và tổng queued bytes cũng phải bounded.

## 15. Cấu hình load generator cho tenant riêng

Một kịch bản k6 có thể dùng executor constant-arrival-rate để giữ offered load độc lập với response time. Với Gatling hoặc JMeter, dùng mô hình arrival-rate tương đương và ghi nhận cả request bị drop trước khi vào service.

Cấu hình cần có:

| Thành phần | Cách cấu hình |
|---|---|
| Tenant list | Danh sách tenant test cố định |
| Credential | Token hoặc client certificate riêng cho từng tenant |
| Arrival rate | Tổng rate chia đều hoặc theo demand đã định nghĩa |
| Scenario | Operation mix và payload class gắn với tenant |
| Tagging | Tenant ID và operation tag trong output test |
| Duration | Warm-up, steady-state, burst và recovery |
| Generator capacity | CPU, memory, network, VU/worker headroom |

Với equal-demand fairness, phân phối arrival đều và tăng tổng rate đủ để các tenant cùng có backlog. Với weighted fairness, vẫn cần bảo đảm tenant có weight thấp cũng có demand liên tục; weight điều khiển phần service được cấp, không nên vô tình điều khiển cả offered demand khiến kết quả không thể phân biệt.

Credential lấy từ secret store hoặc CI secret, không commit vào script. Tenant identity phải đến từ authentication giống production. Tenant tags có thể chi tiết trong output load test, nhưng không nên chuyển thành metric label có cardinality không giới hạn trong production.

Ví dụ pseudocode cho một iteration:

~~~text
tenant = tenants[scenario_iteration mod tenant_count]
credential = secret_store.lookup(tenant)
request = build_request(operation_mix[tenant])
send(request, credential, tags={tenant, operation})
record(offered_time, start_time, end_time, status)
~~~

Ghi offered_time để tính latency từ thời điểm request dự kiến được phát, kể cả khi generator hoặc service bận. Nếu chỉ đo từ lúc worker thực sự gửi request, queueing ở generator có thể bị che khuất.

## 16. Kiểm tra data isolation và correctness

Fairness về resource không bảo đảm dữ liệu được cô lập. Mỗi tenant cần bộ dữ liệu riêng và marker đủ rõ để phát hiện đọc/ghi chéo.

Các phép kiểm tra nên gồm:

- Tenant A không đọc, cập nhật hoặc xóa record của B.
- Cache key và cache invalidation có namespace tenant đúng.
- Job, event, message và callback mang tenant context xuyên suốt.
- Retry hoặc replay không áp dụng side effect sang tenant khác.
- Rate limit/quota counter của A không trừ vào B.
- Tenant deletion/cleanup không xóa dữ liệu hoặc cache của tenant khác.
- Background worker không tái sử dụng tenant context từ task trước.

Trong load test, chạy assertion correctness song song với đo tải. Lưu tenant identity từ credential đã xác thực và so sánh với owner của record trả về. Không chỉ kiểm tra HTTP 200; response có thể thành công nhưng trả nhầm dữ liệu.

Dùng test data có ID không trùng, tenant marker và checksum nếu cần. Sau test, kiểm tra lại số record, owner, event và side effect; xác minh cả dữ liệu đã bị xóa hoặc cập nhật theo đúng tenant.

## 17. Tenant churn, lifecycle và cleanup

Tenant population thay đổi có thể tạo chi phí ngoài request path. Kiểm thử tạo tenant mới, tenant hoạt động ngắn hạn, tenant bị khóa và tenant bị xóa trong khi các tenant khác tiếp tục tải.

Quan sát:

- Số tenant context, cache namespace và scheduler queue đang tồn tại.
- Pool/connection được tạo mới, tái sử dụng và đóng.
- Background task còn chạy sau khi tenant bị disable.
- Memory, FD và thread sau khi tenant rời đi.
- Thời gian thu hồi quota, permit và state.
- Tỷ lệ request của tenant mới được phục vụ trong warm-up.

Sau khi dừng tải tenant, chờ cleanup theo lifecycle đã thiết kế rồi kiểm tra resource có trở về baseline hợp lý không. Không đòi hỏi RSS phải giảm ngay sau test vì JVM/allocator có thể giữ vùng đã commit; xem heap occupancy, cache entries, direct buffers, FD, pool state và cgroup trend.

## 18. Đánh giá thuật toán fairness

Nếu hệ thống có scheduler hoặc queue policy cụ thể, kiểm thử đúng chính sách đó thay vì chỉ so tổng throughput.

- **Round robin:** mỗi tenant có lượt phục vụ luân phiên. Phù hợp khi task cost gần tương đương; task cost khác nhau có thể khiến fairness theo thời gian CPU không đều.
- **Weighted round robin:** số lượt hoặc tỷ lệ phục vụ dựa trên weight. Kiểm tra share trong cửa sổ đủ dài để không nhầm sai số ngắn hạn với policy failure.
- **Deficit round robin:** tenant được cộng deficit theo quantum và task tiêu thụ deficit theo cost. Phù hợp khi task size khác nhau; cần xác minh cost estimate và quantum.
- **Weighted fair queueing:** mô phỏng chia sẻ theo weight và service cost. Đo service unit thực tế, queue wait và độ trễ của task lớn/nhỏ.
- **Max-min fairness:** tăng dần allocation cho tenant có share thấp cho đến khi tenant chạm demand hoặc capacity. Hữu ích khi demand không đồng đều.

Với mọi policy, kiểm tra cả short window và long window. Short window cho thấy latency và burst behavior; long window cho thấy cumulative share. Một policy có thể công bằng về tổng service nhưng vẫn tạo p99 queue wait cao cho tenant có task lớn.

Ghi lại cấu hình policy, weight, quantum, priority, admission limit và version của scheduler. Nếu cấu hình thay đổi giữa các lần chạy, kết quả không còn là phép so sánh cùng điều kiện.

## 19. Quy trình chạy một chiến dịch kiểm thử

Một chiến dịch có thể chia thành các giai đoạn:

1. **Validate setup:** dùng môi trường test/staging tương đương production; xác nhận tenant credentials, data namespace, image/config version, limits và generator headroom. Chỉ chạy trên production khi có phê duyệt, giới hạn blast radius, tenant test và cơ chế dừng khẩn cấp.
2. **Single-tenant baseline:** chạy từng workload class riêng để đo service time và resource cost nền.
3. **Equal-share baseline:** chạy nhóm tenant cùng tier, cùng workload và đủ demand.
4. **Weighted-share run:** giữ workload tương đương, thay weight theo policy.
5. **Noisy-neighbor run:** giữ control tenant ở mức cố định, thêm một tenant gây áp lực trên một resource tại một thời điểm.
6. **Combined pressure:** sau khi hiểu từng resource riêng, kết hợp CPU, memory, I/O hoặc pool pressure có kiểm soát.
7. **Recovery:** dừng noisy tenant và đo thời gian queue drain, latency phục hồi, pool cleanup và resource trend.
8. **Repeat:** chạy lại với cùng seed/config ít nhất ba lần hoặc đến khi độ biến thiên ổn định; báo median và range/percentile giữa các lần chạy.

Trước mỗi run, reset hoặc version hóa test data, queue và cache state theo cùng một quy trình. Ghi warm-up riêng; không trộn JIT/cache warm-up với steady-state result. Giữa các run, chờ resource và backlog ổn định hoặc ghi rõ phần còn tồn đọng.

Chỉ thay một yếu tố chính trong mỗi phép thử chẩn đoán. Khi đã hiểu từng yếu tố, chạy combined scenario để kiểm tra tương tác giữa scheduler, pool, cache và downstream.

## 20. Metric cần thu thập trong cùng cửa sổ

| Nhóm | Per-tenant | Global/runtime |
|---|---|---|
| Traffic | Offered/admitted/completed/rejected, operation mix | Total arrival/completion/drop rate |
| Latency | p50/p95/p99, queue wait, acquire wait | End-to-end latency và downstream latency |
| Fairness | Completed work, weight, backlog duration | Scheduler share và total capacity |
| CPU | Service time hoặc CPU attribution nếu có | Process CPU, CPU quota, throttling, node pressure |
| Memory | Cache/data footprint và payload in-flight | Heap, GC, direct memory, RSS, cgroup memory |
| Threads | In-flight, task count, tenant queue | Platform threads, virtual threads, executor active/queue |
| Connections | Pool lease, pending acquire, timeout | FD count, socket count, global pool utilization |
| Reliability | Tenant error, timeout, 429/503, retry | Restart, OOM, circuit breaker, downstream saturation |
| Recovery | Tenant backlog drain và cleanup | Time to recover, resource baseline trend |

Mỗi metric cần có scope, đơn vị, loại statistic và nguồn. Ví dụ CPU time là counter tích lũy cần lấy delta; queue depth là gauge; latency cần percentile theo cửa sổ; fairness share là phép tính từ completed work và weight.

Giữ cùng clock và window giữa load generator, application metrics, JMX/JFR, process metrics và cgroup. Ghi tenant identity trong load-test output; production dashboard có thể aggregate theo tier hoặc top-N để kiểm soát cardinality.

Báo cáo kết quả từng run cùng median và độ phân tán giữa các run. Nếu fairness index hoặc slowdown thay đổi lớn giữa các lần chạy, tìm nguồn nhiễu như node contention, cache state, generator saturation hoặc tenant assignment trước khi kết luận.

Không chỉ lấy trung bình toàn hệ thống. Một tenant có thể vi phạm p99 trong khi average của fleet vẫn tốt. Luôn xem distribution theo tenant class và nhóm control.

## 21. Tiêu chí pass/fail và ngưỡng chấp nhận

Đặt ngưỡng trước khi chạy và gắn với SLO/cam kết thực tế. Bảng sau là mẫu để điền, không phải default của sản phẩm:

| Tiêu chí | Điều kiện đạt |
|---|---|
| Tenant SLO | Mỗi tenant/tier nằm trong latency và error SLO |
| Noisy-neighbor isolation | Slowdown của control tenant không vượt ngưỡng cho phép |
| Quota enforcement | Tenant vượt quota bị reject/throttle theo policy |
| Fairness | Normalized service share nằm trong sai lệch cho phép qua cửa sổ đủ dài |
| Starvation | Tenant có backlog được phục vụ trong giới hạn queue wait |
| Resource bound | Queue, thread, FD, pool, cache và buffer không vượt hard bound |
| Data isolation | Không có read/write/cache/event cross-tenant |
| Recovery | Latency và backlog trở lại ngưỡng mục tiêu trong thời gian quy định |
| Generator validity | Generator không phải bottleneck và không drop request ngoài dự kiến |

Với equal-weight tenants cùng backlog, có thể đặt ngưỡng fairness index và chênh lệch normalized share. Với weighted tenants, tính x_i = service_i / weight_i rồi đánh giá độ phân tán. Ngưỡng phải dựa vào policy, thời lượng cửa sổ và độ nhiễu đo.

Một phép thử chỉ PASS khi cả fairness và SLO đều đạt. Fairness cao nhưng tất cả tenant đều chậm là capacity failure. Throughput tổng cao nhưng một tenant bị starvation là fairness/isolation failure. Không lấy tổng throughput làm tiêu chí duy nhất.

## 22. Kiểm tra ngân sách tổng và headroom

Ngân sách per-tenant phải cộng lại nằm trong giới hạn toàn cục. Nếu mỗi tenant được cấp một quota độc lập nhưng tổng quota vượt capacity downstream, hệ thống vẫn có thể quá tải.

Với connection pool:

~~~text
sum(tenant_connection_limit) + system_reserve
    <= downstream_connection_capacity
~~~

Với bounded queues:

~~~text
sum(tenant_queue_limit) + shared_queue_limit
    <= process_pending_task_budget
~~~

Với tenant cache:

~~~text
sum(tenant_cache_budget) <= tenant_cache_global_budget
~~~

Các công thức này chỉ áp dụng khi quota thực sự được enforce và các thành phần cùng dùng một đơn vị. Cần chừa capacity cho health check, background task, migration, control plane và hoạt động vận hành.

Dùng Little's Law để ước lượng concurrency trung bình:

~~~text
average_in_flight = arrival_rate * average_response_time
~~~

Đây là quan hệ trung bình trong hệ thống ổn định, không phải giới hạn concurrency an toàn. Khi latency tăng, in-flight có thể tăng nhanh nếu admission control không giới hạn. Kiểm thử cả queue cap, concurrency cap và timeout để bảo đảm pending work không tăng vô hạn.

Đối với heap dùng chung, không cộng quota tenant rồi giả định đó là hard heap partition. Chỉ các cấu trúc có accounting/enforcement riêng như cache namespace hoặc per-tenant data budget mới có thể được giới hạn trực tiếp. Luôn giữ global heap/native headroom cho runtime và workload không quy về tenant cụ thể.

## 23. Diễn giải các mẫu kết quả

| Kết quả quan sát | Nguyên nhân có thể | Bước xác minh |
|---|---|---|
| Tenant A throughput cao, B thấp dù cùng weight | Scheduler không công bằng hoặc workload cost khác | So operation mix, service time và normalized share |
| Jain index cao nhưng tất cả tenant p99 xấu | Capacity tổng thiếu hoặc overload | So SLO, queue age, CPU/memory/pool saturation |
| Control tenant chậm khi A burst | Shared queue, pool hoặc GC contention | Đối chiếu queue, acquire wait, GC và cgroup |
| A bị 429 nhưng CPU/queue vẫn tăng mạnh | Reject quá muộn hoặc retry amplification | Kiểm tra admission point, retry budget và request allocation |
| A queue đầy, B cũng reject | Queue/global capacity hoặc scheduler dùng chung sai | Xem global bound, queue isolation và reserved capacity |
| Tenant mới làm FD/thread tăng liên tục | Pool/context lifecycle không cleanup | Dừng churn, đo resource trend và kiểm tra idle cleanup |
| Fairness tốt ở throughput nhưng queue wait lệch | Task cost/priority hoặc queue scheduling khác nhau | Đo service unit, queue age và latency theo operation |
| RSS tăng sau tenant churn nhưng heap ổn | Native/direct/mapping hoặc allocator giữ memory | Xem NMT, buffer pool, smaps và cgroup |
| Control tenant lỗi khi dependency của A chậm | Bulkhead hoặc circuit breaker chưa cô lập | Kiểm tra pool, timeout, breaker scope và dependency route |
| Data correctness fail dù SLO đạt | Tenant context hoặc data namespace bị lẫn | Kiểm tra auth identity, cache key, event và background context |

Không kết luận nguyên nhân từ một hàng trong bảng. Chọn giả thuyết, thu thập bằng chứng độc lập và chạy lại scenario đã thu hẹp để xác minh.

## 24. Các sai lầm thường gặp

- **Dùng request/second làm fairness cho mọi workload:** request cost có thể khác nhau đáng kể.
- **Tính Jain index cho tenant không có backlog:** tenant ít demand sẽ làm chỉ số sai lệch.
- **Dùng weight để phân phối cả offered load và đánh giá service share:** không còn đo được scheduler allocation.
- **Chỉ xem throughput tổng:** một tenant có thể bị starvation trong khi tổng vẫn cao.
- **Chỉ xem average latency:** p95/p99 của tenant nhỏ có thể bị che khuất.
- **Chỉ chạy noisy-neighbor scenario:** chưa kiểm tra equal share, weighted share, churn và recovery.
- **Chạy closed-loop rồi kết luận hệ thống chịu được arrival rate cố định:** offered load giảm khi service chậm.
- **Không kiểm tra load generator:** generator saturation làm kết quả không hợp lệ.
- **Gắn tenant từ header không xác thực:** test có thể đo nhầm tenant hoặc bỏ qua auth path.
- **Gắn mọi tenant ID vào production metric label:** cardinality có thể tăng ngoài kiểm soát.
- **Cho rằng per-tenant queue tự tạo fairness:** scheduler vẫn cần chính sách chọn queue.
- **Cho rằng per-tenant pool không giới hạn tổng:** số tenant tăng có thể làm downstream cạn connection.
- **Cho rằng heap shared có thể quota cứng theo tenant:** cần phân biệt cache/data budget với JVM heap partition.
- **Không giữ control tenants ổn định:** không đo được mức interference.
- **Không reset/version hóa test data:** các run không thể so sánh.
- **Không đo recovery:** queue, cache, pool hoặc buffer có thể không được giải phóng sau khi tenant dừng.
- **Đổi nhiều cấu hình cùng lúc:** không xác định được thay đổi nào tạo ra kết quả.

## 25. Checklist trước và sau khi chạy

- [ ] Xác định tenant identity, tier, weight, quota và SLO từ policy hiện hành.
- [ ] Xác nhận credential riêng và tenant data namespace đúng.
- [ ] Chốt workload mix, payload distribution và service unit.
- [ ] Chọn open-loop/closed-loop theo câu hỏi cần trả lời.
- [ ] Xác nhận generator đủ CPU, memory, network và connection.
- [ ] Tạo baseline từng tenant và baseline equal-share.
- [ ] Chạy weighted-share với các tenant đều có backlog.
- [ ] Chạy noisy-neighbor giữ control tenants ở tải cố định.
- [ ] Kiểm tra burst, retry, slow dependency và tenant churn.
- [ ] Thu thập offered/admitted/completed/rejected và latency percentile theo tenant.
- [ ] Thu thập queue, worker, pool, CPU, heap, GC, direct memory, FD và cgroup metrics.
- [ ] Tính normalized service share và fairness index trên nhóm tenant đủ demand.
- [ ] Xác minh quota, queue, pool và cache không vượt global budget.
- [ ] Chạy assertion data isolation trong lúc tạo tải.
- [ ] Dừng noisy tenant và đo recovery/cleanup.
- [ ] Lặp lại run với cùng seed, image/config và test data version.
- [ ] Ghi lại sai lệch, giới hạn đo và nguyên nhân chưa xác định.

## 26. Nguyên tắc kết luận

Một bài kiểm thử multi-tenant có giá trị phải đo đồng thời isolation, fairness, SLO và giới hạn tài nguyên. Dùng tenant control để định lượng noisy-neighbor impact; dùng các tenant bão hòa có workload tương đương để đánh giá equal hoặc weighted share; chỉ tính fairness trên nhóm có demand đủ lớn và cùng service unit.

Quan sát cả per-tenant lẫn global metrics. Rate limit, queue, executor, pool, cache và retry budget cần được kiểm tra cùng nhau vì giới hạn ở một lớp có thể đẩy áp lực sang lớp khác. Với heap dùng chung, đánh giá cache/data quota và global memory headroom thay vì giả định có hard partition theo tenant.

Kết luận PASS chỉ khi tenant giữ được SLO, resource bound được enforce, không có starvation hoặc cross-tenant data access, fairness phù hợp policy và hệ thống phục hồi sau khi dừng tải gây nhiễu. Lưu lại workload, seed, credential scope, image/config, timestamp và metric để lần chạy sau có thể so sánh chính xác.
