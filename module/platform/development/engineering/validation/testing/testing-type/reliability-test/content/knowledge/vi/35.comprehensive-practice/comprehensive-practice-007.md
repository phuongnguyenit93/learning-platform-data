# Diễn tập failover dưới workload và đối chiếu dữ liệu

Failover là quá trình chuyển hoạt động từ thành phần đang phục vụ sang một thành phần dự phòng khi thành phần hiện tại không còn đáp ứng điều kiện vận hành. Một bài diễn tập chỉ kiểm tra được khả năng chịu lỗi khi workload vẫn tiếp tục trong lúc phát hiện sự cố, chuyển quyền phục vụ và phục hồi. Nếu dừng tải trước khi failover, nhóm không biết người dùng thực tế sẽ gặp bao nhiêu lỗi, request đang xử lý có được bảo toàn hay hệ thống có thể vừa nhận công việc mới vừa bắt kịp backlog hay không.

Sau failover, việc endpoint trả HTTP 200 chưa chứng minh dữ liệu đúng. Replica mới có thể thiếu các write đã được xác nhận, event có thể được phát lại, cache/read model có thể còn stale hoặc hai node có thể cùng nghĩ mình là writer. Vì vậy, diễn tập cần kết hợp **workload liên tục**, **đo thời gian chuyển đổi**, **kiểm tra SLI/SLO và RTO/RPO**, cùng **đối chiếu dữ liệu cuối cùng** từ nguồn có thẩm quyền.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào kiểm thử độ tin cậy qua SLI/SLO, fault injection, failover, tính nhất quán dữ liệu và khôi phục sau sự cố. Nội dung hướng dẫn thiết kế một buổi diễn tập failover có kiểm soát, thu bằng chứng và đưa ra kết luận có thể kiểm chứng.

## 1. Mục tiêu của diễn tập failover dưới tải

Một diễn tập failover nên trả lời đồng thời bốn nhóm câu hỏi:

1. **Availability:** hệ thống có tiếp tục phục vụ hành trình quan trọng khi một thành phần mất khả năng phục vụ không?
2. **Recovery:** hệ thống phát hiện lỗi, chọn thành phần thay thế, cập nhật routing và trở lại SLO trong bao lâu?
3. **Data correctness:** write đã ACK có được bảo toàn theo durability contract không; có mất, trùng hoặc đảo thứ tự side effect không?
4. **Capacity:** thành phần còn lại có chịu được workload hiện tại và backlog phát sinh trong recovery không?

Ví dụ giả thuyết:

> Khi primary database mất khả năng phục vụ trong lúc workload open-loop tiếp tục ở mức đã duyệt, hệ thống chọn một replica hợp lệ làm primary mới, khôi phục write path trong RTO, không làm mất write đã xác nhận vượt quá RPO, không tạo side effect trùng khi client retry và hoàn tất đối chiếu dữ liệu sau khi replication/event pipeline bắt kịp.

Giả thuyết cần gắn với topology và consistency contract cụ thể. Một lần diễn tập mất một pod không chứng minh khả năng chịu mất cả zone; failover một database không chứng minh toàn bộ ứng dụng, broker và cache đã phục hồi.

## 2. Xác định phạm vi và failure domain

Trước khi chạy, chọn đúng thành phần và phạm vi muốn kiểm chứng:

- **Process/instance:** một JVM, container hoặc application replica.
- **Node/host:** máy chạy một hay nhiều process.
- **Zone:** một failure domain hạ tầng hoặc availability zone.
- **Region:** toàn bộ vùng triển khai, routing và dependency liên quan.
- **Database role:** primary, replica, shard hoặc cluster endpoint.
- **Broker role:** leader, broker node, partition hoặc consumer group.
- **Service dependency:** một service downstream hoặc một cụm endpoint.

Ghi rõ thành phần nào bị lỗi, thành phần nào còn hoạt động, routing chuyển đi đâu và dependency nào dùng chung. Không gọi một lần restart process là “regional failover”. Kết luận phải giới hạn trong failure domain đã thực sự thử.

### 2.1. Lập sơ đồ topology trước khi gây lỗi

Sơ đồ tối thiểu nên chỉ ra:

- Các instance/replica và zone/region.
- Primary/leader và standby/replica trước test.
- Đường client đi qua load balancer, proxy, service discovery hoặc DNS.
- Connection pool và endpoint được cache ở client.
- Replication stream, broker, consumer và read model.
- Nguồn dữ liệu chuẩn cùng nơi lưu idempotency/checkpoint.
- Thành phần giám sát và fault injector.

Sơ đồ phải phản ánh topology thực tế tại thời điểm test. Nếu autoscaler, orchestrator hoặc managed service thay đổi node/leader trong lúc chạy, ghi sự kiện đó vào timeline.

## 3. Xác định consistency và durability contract

Trước khi đặt RPO hay đối chiếu dữ liệu, cần xác định một write được xem là thành công ở thời điểm nào và hệ thống hứa bảo toàn nó ra sao.

Ghi rõ:

- API trả success sau khi dữ liệu commit ở đâu?
- Commit được xác nhận ở primary, quorum hay durable log?
- Replication là synchronous hay asynchronous?
- Có thể đọc từ replica stale không? Read-your-writes được bảo đảm thế nào?
- Event/outbox được publish trong transaction hay theo tiến trình riêng?
- Client retry dùng idempotency key nào?
- Consumer ACK/offset được commit trước hay sau khi side effect bền vững?
- Các invariant nào phải đúng tức thời và invariant nào được phép hội tụ sau failover?

Không thể đánh giá RPO nếu không có định nghĩa write đã xác nhận và nguồn chuẩn. Một hệ thống có asynchronous replication có thể có replication lag; nếu primary mất trước khi replica nhận một số commit, các write đó có thể không xuất hiện trên primary mới. Báo cáo cần so sánh với contract và mục tiêu đã phê duyệt, không tự coi mọi write chưa thấy ngay là mất dữ liệu vĩnh viễn.

## 4. Thiết kế workload duy trì qua toàn bộ diễn tập

Workload phải đủ đại diện cho hành trình người dùng và tiếp tục trong các giai đoạn được kiểm tra. Nêu rõ:

- Open-loop hay closed-loop model.
- Offered arrival rate và achieved throughput.
- Concurrency, connection count và worker count.
- Tỷ lệ read/write và loại operation.
- Payload, tenant/key distribution và kích thước dữ liệu.
- Ramp-up, warm-up, baseline, fault, failover, recovery và post-recovery duration.
- Timeout, retry, backoff, jitter và client deadline.
- Load generator version, host capacity, scheduling delay và seed.

Với open-loop, arrival rate không tự giảm khi response chậm, phù hợp để thấy overload và queue buildup. Với closed-loop, throughput phụ thuộc response time; khi hệ thống chậm, generator có thể tự gửi ít request hơn và che giấu áp lực tải. Nếu dùng closed-loop, ghi rõ giới hạn diễn giải.

### 4.1. Giữ tải qua fault và recovery

Chia workload thành các cửa sổ:

1. **Baseline:** tải ổn định trước fault để xác định SLI và headroom.
2. **Fault onset:** workload tiếp tục khi lỗi được tiêm.
3. **Failover:** tiếp tục gửi request trong thời gian detection, election và routing.
4. **Recovery:** tiếp tục workload khi dependency kết nối lại, replica catch up và backlog drain.
5. **Post-recovery:** giữ tải đủ lâu để phát hiện restart loop, memory leak, retry storm hoặc residual lag.

Nếu phải giảm tải vì stop condition, ghi thời điểm và mức tải mới. Không so sánh recovery với baseline như thể offered rate không đổi.

## 5. Chuẩn bị dữ liệu và operation identity để đối chiếu

Đối chiếu sau failover cần biết chính xác những operation nào đã được gửi, nhận, commit, ACK và hoàn tất. Dùng ID duy nhất cho từng operation, không chỉ dựa vào tổng số request.

Một bộ dữ liệu kiểm thử có thể ghi:

| Trường | Ý nghĩa |
|---|---|
| `test_run_id` | Liên kết toàn bộ artifact của lần diễn tập |
| `operation_id` | Định danh một ý định nghiệp vụ duy nhất |
| `idempotency_key` | Nhận diện retry của cùng ý định |
| `request_id` / `trace_id` | Truy vết từng lần gọi và các span |
| `commit_id` / transaction ID | Bằng chứng commit ở nguồn chuẩn |
| `event_id` | Theo dõi event được phát và xử lý |
| `source_version` / sequence | Xác định thứ tự và điểm dữ liệu đã áp dụng |
| `client_outcome` | Success, timeout, connection reset hoặc unknown |
| `final_state` | Trạng thái nghiệp vụ sau reconciliation |

Một request timeout ở client có thể đã commit ở server nhưng response bị mất. Vì vậy, phân loại `unknown` và đối soát bằng operation ID trước khi retry là cần thiết. Retry không có idempotency có thể tạo side effect thứ hai.

## 6. Baseline trước khi gây lỗi

Baseline cung cấp mốc so sánh và xác nhận hệ thống đã sẵn sàng. Trước fault:

- Xác minh topology, leader/primary và replica health.
- Kiểm tra replication lag, broker lag và cache state.
- Chạy workload đến khi throughput, latency và resource tương đối ổn định.
- Ghi success/error rate, p95/p99, timeout, retry và queue depth.
- Ghi CPU, memory, connection pool, thread pool và disk/network utilization.
- Tạo tập operation ID và checkpoint đầu vào.
- Xác minh collector, clock source và fault injector hoạt động.
- Chụp manifest phiên bản ứng dụng, runtime, dependency và cấu hình hiệu lực.

Nếu baseline đã có lỗi hoặc lag tăng liên tục, cần xử lý nguyên nhân hoặc đánh dấu deviation trước khi tiếp tục. Một baseline không ổn định làm cho kết luận về tác động failover kém tin cậy.

## 7. Tiêm lỗi và xác minh fault thực tế

Fault plan phải chỉ rõ target, cách tác động, thời lượng, cường độ và điều kiện dừng. Ví dụ:

- Dừng primary process hoặc cô lập primary khỏi network.
- Chặn một đường client-to-primary nhưng giữ đường replication khác.
- Làm mất một zone trong môi trường diễn tập được phép.
- Restart broker leader hoặc làm consumer mất kết nối.
- Làm dependency trả lỗi hoặc timeout.

Không được suy ra fault đã xảy ra chỉ từ lệnh injector. Cần bằng chứng độc lập như process exit event, leader change, health transition, network probe, connection failure hoặc fault metric.

| Fault | Xác minh tối thiểu |
|---|---|
| Primary process chết | Process/container exit, health state và log lifecycle |
| Primary mất network | Probe theo từng hướng, connection errors và routing/flow telemetry |
| Zone mất khả năng phục vụ | Health/route của các instance trong zone và traffic shift |
| Broker leader đổi | Leader epoch, partition metadata và producer/consumer events |
| Dependency timeout | Caller span/error và metric ở proxy/dependency |

Ghi cả planned start/end và actual start/end. Nếu fault chỉ tác động một phần target, báo cáo phải nêu đúng phạm vi. Fault không được xác minh khiến kết quả INCONCLUSIVE cho giả thuyết tương ứng.

## 8. Các giai đoạn failover cần đo riêng

Failover là chuỗi bước. Đừng gộp tất cả thành “thời gian restart”.

1. **Failure detection:** health check, timeout hoặc quorum xác định primary không còn hợp lệ.
2. **Decision/election:** coordination layer chọn leader/primary mới.
3. **Promotion:** replica mới được nâng quyền và xác định log/sequence có thể phục hồi.
4. **Fencing:** ngăn primary cũ tiếp tục ghi hoặc nhận traffic.
5. **Discovery/routing:** client, proxy, DNS hoặc service registry chuyển sang endpoint mới.
6. **Reconnect:** connection pool tạo kết nối mới; stale connection được loại bỏ.
7. **Readiness:** write/read path đạt điều kiện phục vụ.
8. **Catch-up:** replication, consumer và read model xử lý backlog.
9. **Reconciliation:** đối chiếu dữ liệu và invariant cuối cùng.

Các mốc này giúp xác định bottleneck. Ví dụ, leader mới được bầu nhanh nhưng connection pool vẫn giữ endpoint cũ; hoặc API đã ready nhưng consumer lag chưa giảm.

## 9. Split-brain và fencing sau failover

Một rủi ro nghiêm trọng là primary cũ vẫn có thể nhận write sau khi primary mới được promote. Điều này có thể xảy ra khi network partition khiến hai phía không nhìn thấy nhau hoặc client còn giữ connection cũ.

Cần xác minh:

- Có một authority duy nhất xác định leader/primary hợp lệ.
- Epoch/term/generation tăng đơn điệu qua failover.
- Write từ leader cũ bị từ chối sau khi quyền đã chuyển.
- Client không gửi write đến endpoint stale sau routing update.
- Replica không tự promote khi không có quorum/điều kiện an toàn.
- Recovery không tạo hai nguồn dữ liệu cùng nhận write.

Fencing có thể dựa trên leader epoch, lease generation hoặc token tăng đơn điệu được kiểm tra tại resource. Chỉ thay DNS hoặc endpoint không đủ nếu primary cũ vẫn có thể ghi trực tiếp vào storage.

## 10. Đo SLI/SLO trong lúc failover

Các SLI cần được quan sát xuyên suốt baseline, impact, failover, recovery và post-recovery:

| Nhóm | SLI/metric | Câu hỏi |
|---|---|---|
| User journey | Success rate, error/timeout rate | Bao nhiêu operation hoàn tất thành công? |
| Latency | p50/p95/p99, timeout duration | Người dùng chờ bao lâu ở tail? |
| Traffic | Offered rate, achieved throughput, dropped request | Hệ thống có xử lý được tải đến không? |
| Database | Connection errors, transaction rate, replication lag | Write/read path phục hồi khi nào? |
| Broker | Consumer lag, oldest message age, redelivery, DLQ | Event backlog có được xử lý đầy đủ không? |
| Resource | CPU, memory, pool saturation, queue depth | Thành phần dự phòng có đủ capacity không? |
| Correctness | Missing/duplicate operation, invariant violation | Dữ liệu cuối có đúng không? |
| Recovery | Time to ready, time to SLO, time to converge | Khi nào dịch vụ thực sự phục hồi? |

SLO phải được xác định trước test, gồm population, denominator, time window và loại request được tính. Một health check thành công không thay thế SLI của hành trình người dùng. Không dùng average để che p99 hoặc outage ngắn nhưng nghiêm trọng.

## 11. Định nghĩa và đo RTO

RTO là thời gian tối đa chấp nhận được để khôi phục dịch vụ hoặc hành trình theo định nghĩa đã thống nhất. Cần xác định start và end predicate.

Ví dụ:

- Start: thời điểm fault làm hành trình quan trọng không còn đạt SLO.
- End: thời điểm success rate và latency của hành trình đạt lại mục tiêu liên tục trong một cửa sổ xác nhận.

Một số duration nên báo cáo riêng:

- `time_to_detect`: từ fault onset đến failure detection.
- `time_to_promote`: từ detection đến leader/primary mới sẵn sàng.
- `time_to_route`: từ promotion đến client traffic chuyển thành công.
- `time_to_ready`: từ fault onset đến readiness của service.
- `time_to_sli_restore`: từ fault onset đến khi hành trình đạt lại SLO.
- `time_to_converge`: thời gian các replica/read model đạt consistency predicate.
- `time_to_drain`: thời gian backlog trở về mức mục tiêu.

RTO của dịch vụ thường gắn với `time_to_sli_restore`, nhưng hợp đồng có thể định nghĩa khác. Báo cáo phải nêu chính xác cách đo; không lấy thời điểm process mới khởi động làm RTO nếu request path hoặc dữ liệu chưa phục hồi.

## 12. Định nghĩa và đánh giá RPO

RPO là mức dữ liệu tối đa có thể mất mà nghiệp vụ chấp nhận, thường được biểu diễn bằng khoảng thời gian dữ liệu trước sự cố. Để đánh giá, cần biết:

- Write nào đã được xác nhận cho client.
- Commit sequence/LSN hoặc transaction ID cuối cùng ở nguồn cũ.
- Recovery point/sequence của primary mới.
- Replication mode và lag ngay trước fault.
- Các operation đã ACK nhưng không tìm thấy sau failover.
- Các operation chưa rõ kết quả và cách reconciliation.

Không chỉ nhìn replication lag dashboard rồi kết luận RPO đạt. Hãy đối chiếu operation ID và commit evidence. Nếu một request timeout nhưng server đã commit, nó không thể được phân loại là write thất bại chỉ dựa trên client response.

Với asynchronous replication, một số write đã ACK có thể chưa được replica nhận. Nếu contract hứa durability mạnh hơn khả năng thực tế của topology, test cần ghi rõ vi phạm. Nếu contract cho phép một khoảng mất dữ liệu nhất định, đo loss window và so sánh với RPO đã duyệt.

## 13. Đối chiếu dữ liệu sau failover

Đối chiếu dữ liệu là phần bắt buộc để xác minh failover không làm sai trạng thái. Chọn nguồn chuẩn, operation identity và invariant trước khi chạy.

### 13.1. Phân loại operation

Mỗi operation nên được phân loại theo bằng chứng:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Confirmed committed | Có commit evidence ở nguồn chuẩn | Phải xuất hiện ở recovery state theo durability contract |
| Confirmed rejected | Có bằng chứng từ chối trước commit | Không được tạo side effect |
| Client timeout / unknown | Client không biết kết quả cuối | Tra cứu operation/idempotency key trước khi retry |
| In-flight at fault | Đang xử lý khi fault xảy ra | Kiểm tra transaction rollback/commit và replay semantics |
| Event published, consumer pending | Event đã bền vững nhưng chưa xử lý xong | Phải được replay/drain đúng một tác dụng nghiệp vụ |
| Dead-lettered | Event bị đưa vào DLQ | Cần ghi rõ và xử lý theo recovery policy |

### 13.2. Invariant cuối cùng

Ví dụ invariant:

- Mọi write đã ACK theo durability contract được bảo toàn.
- Không có operation ID bị mất hoặc áp dụng hai lần.
- Idempotency key cùng một ý định không tạo nhiều side effect.
- Ledger debit/credit cân bằng.
- Tồn kho/reservation không âm hoặc không vượt quy tắc nghiệp vụ.
- Version không quay lùi sau failover.
- Không có event đã ACK bị mất giữa producer và consumer.
- Read replica/cache/search projection hội tụ trong freshness bound.
- Tenant/authorization scope không bị trộn.

Không chỉ so sánh tổng row count. Một record mất và một record trùng có thể giữ nguyên số lượng. Dùng tập ID, transaction ledger, sequence, checksum logic hoặc aggregate theo partition để tìm sai lệch.

### 13.3. Xử lý trạng thái unknown

Khi client timeout đúng lúc failover, operation có thể đã commit hoặc chưa. Không retry bằng một operation ID mới. Tra cứu theo idempotency key hoặc operation ID, kiểm tra nguồn chuẩn và chỉ retry theo contract. Báo cáo phải ghi số operation unknown còn lại và kết quả giải quyết sau reconciliation.

## 14. Đối chiếu replication, event và read model

Failover thường ảnh hưởng nhiều đường dữ liệu cùng lúc:

- Database replication có thể cần catch up hoặc resynchronize.
- Broker partition có thể đổi leader và consumer group rebalance.
- Consumer có thể replay message chưa ACK.
- Cache có thể chứa entry từ primary cũ.
- Search index/read model có thể lag hoặc nhận event trùng.
- Outbox/inbox có thể có record pending.

Với từng pipeline, ghi sequence/offset/watermark trước và sau failover. Một consumer healthy không chứng minh đã xử lý hết backlog; queue depth bằng không cũng chưa đủ nếu event đã bị dead-letter hoặc mất. Đối chiếu event ID và business operation ID.

Nếu dữ liệu được phép eventual-consistent, xác định convergence predicate và deadline. Đừng đánh dấu toàn bộ test PASS ngay khi write path hoạt động nếu read model hoặc invariant vẫn chưa hội tụ.

## 15. Workload và backlog trong recovery

Sau failover, thành phần mới có thể phải xử lý đồng thời:

- Request mới từ client.
- Request retry từ client hoặc upstream.
- Transaction/event chưa hoàn tất trước fault.
- Replication catch-up.
- Consumer backlog và redelivery.
- Cache warming và background reconciliation.

Các dòng công việc này cạnh tranh CPU, memory, connection, disk và network. Một primary mới có thể hoạt động nhưng không đủ capacity để xử lý cả tải mới lẫn backlog.

Đo:

- Backlog size và oldest age.
- Arrival rate so với processing/drain rate.
- Consumer concurrency và database pool wait.
- Replication lag theo thời gian.
- Retry rate và duplicate delivery.
- CPU/memory/IO headroom của thành phần mới.
- Thời điểm backlog bắt đầu giảm và thời điểm về mức mục tiêu.

Nếu drain rate nhỏ hơn arrival rate mới, backlog sẽ không bao giờ giảm. Cần ghi nhận capacity limit và cách hệ thống admission control, rate limit hoặc scale worker để tránh recovery kéo dài.

## 16. Quy trình diễn tập từ đầu đến cuối

Một quy trình có thể dùng làm runbook:

1. **Phê duyệt phạm vi:** xác nhận môi trường, failure domain, target và điều kiện dừng.
2. **Chốt contract:** ghi consistency, durability, SLI/SLO, RTO/RPO và invariant.
3. **Chuẩn bị manifest:** version ứng dụng, runtime, topology, dependency, workload, fault plan và run ID.
4. **Baseline:** chạy workload ổn định, kiểm tra generator và thu metric/log/trace.
5. **Tạo operation ledger:** ghi operation ID, idempotency key, expected state và checkpoint.
6. **Arm fault:** kiểm tra injector target, rollback/disable procedure và stop condition.
7. **Inject fault:** kích hoạt đúng một failure mode theo kế hoạch; xác minh fault thực tế.
8. **Giữ workload:** tiếp tục request trong detection, failover và routing.
9. **Observe transition:** ghi election, fencing, reconnect, readiness, error và latency.
10. **Recovery:** tiếp tục tải khi replication, consumer, cache và dependency bắt kịp.
11. **Reconcile:** đối chiếu operation ledger, event, transaction và invariant.
12. **Post-recovery:** giữ tải thêm một cửa sổ để phát hiện lỗi tồn dư.
13. **Close fault:** xác nhận injector đã được loại bỏ và topology ổn định.
14. **Finalize evidence:** lưu timeline, metric, log, trace, state snapshots và artifact index.
15. **Conclude:** so sánh với acceptance criteria; phân loại PASS/FAIL/INCONCLUSIVE.

Không chạy nhiều fault độc lập cùng lúc nếu mục tiêu là quy nguyên nhân cho một failure mode. Nếu thử compound failure, phải nêu rõ giả thuyết và thứ tự fault trong kế hoạch riêng.

## 17. Điều kiện dừng và an toàn diễn tập

Failover test có thể gây mất dữ liệu hoặc ảnh hưởng tenant khác nếu scope không được cô lập. Trước khi chạy, phải có giới hạn rõ ràng và cách khôi phục.

Stop condition có thể gồm:

- Có dấu hiệu split-brain hoặc hai writer cùng nhận write.
- Mất write đã ACK vượt tiêu chí an toàn.
- Invariant tài chính/đơn hàng/tồn kho bị vi phạm.
- Error rate, p99 hoặc dependency saturation vượt ngưỡng dừng.
- Replication lag hoặc queue age vượt giới hạn được duyệt.
- Fault lan ra ngoài target hoặc môi trường dự kiến.
- Load generator/collector mất khả năng đo đáng tin cậy.
- Không thể xác định primary hợp lệ hoặc rollback path.

Khi dừng, ngừng fault theo runbook, giữ evidence, khôi phục một writer hợp lệ và chạy reconciliation. Không xóa queue, reset offset, ép promote hoặc xóa replica chỉ để đưa dashboard về xanh khi chưa hiểu tác động dữ liệu.

## 18. Báo cáo timeline và artifact

Mỗi lần diễn tập nên dùng `test_run_id` duy nhất và định danh riêng `fault_id`, `operation_id`, `trace_id`, `instance_id`.

Timeline tối thiểu:

- `baseline_stable`.
- `fault_injected` và `fault_verified`.
- `failure_detected`.
- `failover_started`.
- `new_primary_elected` / `leader_epoch_changed`.
- `old_primary_fenced`.
- `traffic_routed_to_new_primary`.
- `write_path_restored`.
- `sli_restored`.
- `replication_caught_up`.
- `backlog_drained`.
- `data_reconciled`.
- `invariants_verified`.

Một bundle artifact có thể gồm:

```text
failover-run-0042/
  manifest.json
  topology-before.json
  topology-after.json
  workload-profile.yaml
  operation-ledger.jsonl
  fault-events.jsonl
  timeline.json
  metrics/
    sli-by-phase.json
    replication-lag.json
    queue-drain.json
  logs/
    application.log
    database-events.log
    broker-events.log
  traces/
    sampled-traces.json
  reconciliation/
    missing-operations.json
    duplicate-side-effects.json
    invariant-results.json
  final-status.json
  checksums.sha256
```

Artifact thực tế cần tuân thủ chính sách dữ liệu và retention. Log/trace có thể chứa thông tin nhạy cảm; chỉ lưu các trường cần thiết, redaction secret và giới hạn quyền truy cập.

## 19. PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Fault được xác minh ở đúng failure domain.
- Workload đạt offered rate và tiếp tục qua failover/recovery theo kế hoạch.
- Hệ thống chọn một writer/leader hợp lệ; primary cũ bị fencing.
- SLI/SLO và RTO đạt mục tiêu đã định.
- RPO và durability contract được đáp ứng.
- Operation đã ACK được bảo toàn; unknown được reconciliation.
- Không có duplicate side effect hoặc invariant cuối cùng bị vi phạm.
- Replication, event pipeline và read model hội tụ trong giới hạn.
- Artifact đủ để truy lại timeline và kết luận.

**FAIL** khi có bằng chứng vi phạm acceptance criteria: outage vượt RTO, mất dữ liệu vượt RPO, split-brain, duplicate side effect, write acknowledged bị mất, stale version quay lại hoặc backlog không thể drain trong mục tiêu.

**INCONCLUSIVE** khi fault không được xác minh, load generator không đạt tải, telemetry thiếu, không có nguồn chuẩn để đối chiếu hoặc topology thực tế lệch khỏi phạm vi đến mức kết luận không còn hợp lệ; chưa có vi phạm bắt buộc khác được xác minh.

Không kết luận PASS chỉ vì endpoint mới trả success hoặc leader đã được bầu. Phải kiểm tra cả hành trình người dùng, durability, consistency và invariant dữ liệu.

## 20. Ví dụ thực hành: failover database cho dịch vụ đơn hàng

Một dịch vụ đơn hàng chạy trên ba application instance, dùng database primary/replica và broker để phát `OrderCreated`. Mục tiêu là kiểm tra failover database trong khi request tạo đơn và truy vấn đơn vẫn tiếp tục.

**Chuẩn bị:** mỗi request tạo đơn có `operation_id` và idempotency key ổn định. Ghi source commit sequence, transaction ID, event ID và trạng thái response client. Chốt SLO của hành trình, RTO/RPO và invariant: không mất đơn đã ACK, không có order ID trùng, event không tạo side effect hai lần.

**Baseline:** chạy workload open-loop theo request mix đã duyệt. Ghi offered/achieved rate, p99, DB connection pool, replication lag, broker lag và error rate. Xác minh replica ở trạng thái có thể promote theo policy.

**Fault:** cô lập primary theo đúng failure mode đã phê duyệt. Xác minh primary health thất bại và bắt đầu election. Workload vẫn chạy; client timeout được ghi là unknown cho đến khi đối chiếu.

**Failover:** ghi detection, promotion, leader epoch, old-primary fencing, endpoint discovery và connection pool reconnect. Đo thời gian write path restored và time to SLO. Không mở traffic write vào node mới trước khi authority xác nhận quyền primary.

**Recovery:** tiếp tục workload trong lúc replication và broker consumer bắt kịp. Theo dõi backlog, oldest event age, retry và capacity của primary mới.

**Đối chiếu:** so sánh operation ledger với database mới; tra cứu mọi request unknown theo idempotency key; kiểm tra order/event IDs, duplicate side effect, trạng thái đơn và read model. Đo convergence time và xác định write đã ACK nào không có trong recovery point.

**Kết luận:** PASS chỉ khi SLO/RTO/RPO và invariant đạt. Nếu API hoạt động trở lại nhanh nhưng một đơn đã ACK bị mất hoặc event được áp dụng hai lần, test FAIL theo correctness criteria.

## 21. Mẫu kế hoạch diễn tập

```yaml
failover_under_load_experiment:
  experiment_id: order-db-failover-01
  scope:
    failure_domain: database_primary
    target: approved_test_primary
    protected_journey: order_create_and_read
  contract:
    consistency_model: approved_model
    durability_ack_point: approved_commit_boundary
    rto_target: approved_duration
    rpo_target: approved_data_loss_window
    invariants:
      - no_acknowledged_order_loss
      - no_duplicate_order_side_effect
      - single_valid_writer
      - read_model_converges
  topology:
    application_instances: approved_count
    database_replicas: approved_topology
    broker_topology: approved_topology
  workload:
    model: open_loop
    offered_rate: approved_rate
    request_mix: approved_mix
    continue_during_failover: true
    continue_during_recovery: true
  fault:
    type: primary_isolation
    fault_id: db-primary-fault-01
    duration: approved_window
    verification: independent_health_and_network_evidence
  measurements:
    - success_and_error_rate_by_phase
    - p95_p99_latency
    - offered_and_achieved_throughput
    - time_to_detect_and_promote
    - time_to_write_path_restore
    - time_to_sli_restore
    - replication_lag_and_queue_drain
    - acknowledged_operation_reconciliation
    - duplicate_and_missing_side_effects
  acceptance:
    rto_within_target: true
    rpo_within_target: true
    all_invariants_pass: true
    recovery_within_slo: true
  stop_conditions:
    - split_brain_detected
    - acknowledged_write_loss
    - out_of_scope_impact
    - dependency_safety_threshold_exceeded
```

Các giá trị `approved_*` phải được thay bằng contract và capacity đã phê duyệt. Template không phải cấu hình production mặc định.

## 22. Những sai lầm thường gặp

- **Dừng workload trước failover.** Không đo được impact thật dưới tải.
- **Chỉ đo thời gian leader election.** Bỏ qua routing, reconnect, readiness và SLI restore.
- **Đánh đồng process ready với service restored.** Write path, consumer và data convergence có thể chưa xong.
- **Không ghi offered load.** Generator có thể giảm tải khi hệ thống chậm và che giấu overload.
- **Không có operation ID/idempotency key.** Không phân biệt được mất dữ liệu với request timeout hoặc retry trùng.
- **Chỉ so sánh row count.** Không phát hiện một record mất và một record trùng.
- **Bỏ qua primary cũ.** Có thể xảy ra split-brain hoặc stale write.
- **Chỉ xem replication lag.** Không đối chiếu operation đã ACK và recovery point thực tế.
- **Dừng test khi API xanh.** Backlog, cache, read model và invariant có thể chưa phục hồi.
- **Không giữ workload qua recovery.** Không biết hệ thống có capacity drain backlog đồng thời với tải mới.
- **Không ghi topology/fault thực tế.** Kết luận bị mở rộng quá phạm vi đã thử.
- **Không có stop condition.** Diễn tập có thể vượt phạm vi và ảnh hưởng dữ liệu ngoài dự kiến.

Diễn tập failover dưới workload và đối chiếu dữ liệu phải chứng minh cả khả năng tiếp tục phục vụ lẫn tính đúng đắn sau chuyển đổi. Workload liên tục làm lộ impact và capacity trong recovery; timeline tách detection, promotion, routing, readiness và convergence; operation ledger cùng invariant xác minh write đã ACK, retry và side effect. Chỉ khi SLI/SLO, RTO/RPO và đối chiếu dữ liệu đều đạt theo contract, nhóm mới có bằng chứng đáng tin cậy rằng failover đã phục hồi hệ thống an toàn.
