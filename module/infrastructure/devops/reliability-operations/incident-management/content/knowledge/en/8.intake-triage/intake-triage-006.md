# Phân biệt nguyên nhân cục bộ với phụ thuộc dùng chung

Khi nhiều dịch vụ cùng timeout, đội trực thường đứng trước hai khả năng lớn: lỗi nằm trong một thành phần riêng của dịch vụ đang báo động, hay một **phụ thuộc dùng chung** đang gây tác động lan ra nhiều nơi? Một lỗi connection pool ở Checkout có thể chỉ ảnh hưởng Checkout; nhưng database dùng chung bị bão hòa có thể làm Checkout, Reporting và Billing cùng chậm. Một dịch vụ Auth có thể gặp lỗi cục bộ; nhưng nếu nhiều ứng dụng cùng mất khả năng lấy token từ một identity provider, dấu hiệu đó gợi ý một failure domain chung. Ngược lại, nhiều cảnh báo giống nhau không đủ chứng minh có một nguyên nhân chung.

**Phân biệt nguyên nhân cục bộ với phụ thuộc dùng chung** là năng lực dựng và kiểm tra giả thuyết về nơi phát sinh lỗi, đường truyền tác động và phạm vi chịu ảnh hưởng. Người triage cần biết dịch vụ nào trực tiếp gặp lỗi, phụ thuộc nào nằm trên critical path, những service nào chỉ đang báo triệu chứng thứ cấp, và bằng chứng nào phân biệt một lỗi local với một failure domain shared. Mục tiêu là đưa đúng owner vào Incident Command, tìm điểm giảm thiểu có blast radius phù hợp và tránh thay đổi một thành phần dùng chung theo suy đoán.

Bài học thuộc chương **Tiếp nhận và đánh giá** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung này tập trung vào **phân định failure domain trong giai đoạn intake/triage**; đây là hoạt động cô lập giả thuyết và impact, không thay thế điều tra root cause chuyên sâu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi cục bộ ở service với lỗi tại dependency hoặc hạ tầng dùng chung.
2. Vẽ request path, data path và control-plane dependency để tìm những điểm nhiều service cùng phụ thuộc.
3. Nhận diện fan-out, shared bottleneck, cascading failure và triệu chứng thứ cấp.
4. Dùng scope, timing, cohort, traces, metrics, logs, audit và dependency health để kiểm tra giả thuyết.
5. Phân biệt shared dependency thực sự với shared symptom, shared change hoặc hai incident độc lập.
6. Chọn kiểm tra cô lập an toàn, tránh tạo thêm tải hoặc phá mitigation của incident khác.
7. Phối hợp service owner, platform owner, dependency owner và các Incident Commander liên quan.
8. Ghi rõ facts, hypotheses, counter-evidence, unknowns, blast radius và next action trong incident record.

## 1. Hai lớp cần phân biệt: nơi thấy lỗi và nơi tạo ra lỗi

Một service phát alert không có nghĩa lỗi bắt đầu trong service đó. Hãy phân biệt:

- **Symptom location:** nơi quan sát được triệu chứng, chẳng hạn API Checkout timeout hoặc worker Reporting backlog.
- **Failure origin/domain:** thành phần, tài nguyên, cấu hình hoặc điều kiện có thể tạo ra lỗi.
- **Impact location:** hành trình, service, tenant hoặc người dùng thực sự chịu hậu quả.
- **Mitigation control point:** nơi có thể giảm thiểu an toàn, có thể nằm ở service bị ảnh hưởng hoặc ở dependency.

Ví dụ, Checkout ghi nhận timeout khi gọi Inventory. Triệu chứng nằm ở Checkout; failure origin có thể là Inventory, shared database của Inventory, network giữa hai vùng hoặc connection pool riêng của Checkout. Impact có thể lan tới người dùng Checkout nhưng không ảnh hưởng người dùng chỉ đọc Inventory cache. Mitigation có thể là bật fallback trong Checkout, giảm concurrency ở caller hoặc sửa capacity ở Inventory — mỗi lựa chọn có rủi ro khác nhau.

### 1.1. Local và shared là khái niệm theo failure domain

**Local failure** thường giới hạn trong một service, instance, shard, worker pool, route hoặc cohort có ownership riêng. Ví dụ:

- Một revision của Checkout có bug.
- Một worker pool có thread leak.
- Một tenant-specific configuration sai.
- Một shard riêng có lock contention.
- Một client version gửi request sai schema.

**Shared dependency failure** xảy ra tại thành phần hoặc tài nguyên được nhiều service/consumer dùng chung. Ví dụ:

- Shared database, cache, message broker hoặc DNS resolver.
- Identity provider, KMS, secrets service hoặc certificate authority.
- Network path, NAT gateway, load balancer, service mesh hoặc shared proxy.
- Payment/email/SMS provider dùng bởi nhiều service.
- Shared Kubernetes node pool, storage system hoặc control plane.

Ranh giới này phụ thuộc kiến trúc. Một database có thể shared với nhiều service nhưng chỉ một schema/tenant bị lỗi; một cluster riêng có thể shared với nhiều workload. Vì vậy cần nói rõ **shared với ai, ở lớp nào, trong phạm vi nào**.

### 1.2. Không phải lựa chọn nhị phân

Một incident có thể có nhiều tầng:

1. Dependency dùng chung bắt đầu suy giảm.
2. Một caller retry quá mức và làm tải tăng.
3. Một service khác dùng timeout ngắn nên lỗi sớm.
4. Queue backlog làm tác động kéo dài sau khi dependency phục hồi.

Trong trường hợp này, dependency là yếu tố chung; retry policy ở một caller là yếu tố khuếch đại cục bộ; backlog là tác động thứ cấp. Ghi một nguyên nhân duy nhất quá sớm sẽ làm mất cơ chế lan truyền.

## 2. Vẽ dependency graph theo đường đi thực tế

Dependency graph cần thể hiện không chỉ tên service mà cả **hướng gọi, loại phụ thuộc, criticality, ownership và phạm vi dùng chung**.

```mermaid
flowchart TD
    U["Người dùng / Client"] --> G["Shared API Gateway"]
    G --> C["Checkout"]
    G --> R["Reporting"]
    G --> B["Billing"]
    C --> I["Inventory"]
    C --> P["Payment Provider"]
    R --> Q["Shared Message Broker"]
    B --> Q
    C --> D["Shared Database Cluster"]
    R --> D
    B --> D
    C --> A["Shared Identity Provider"]
    R --> A
    B --> A
```

Trong sơ đồ, Database, Broker, Identity Provider và Gateway có thể là shared dependencies. Nhưng mỗi dependency có thể chỉ nằm trên một số operation path. Nếu Reporting dùng cache và không gọi Database trong một luồng đọc, Database incident có thể không tác động luồng đó.

### 2.1. Ghi loại dependency

| Loại | Ví dụ | Câu hỏi khi triage |
|---|---|---|
| Synchronous request | HTTP/gRPC tới service khác | Caller có chờ response? Timeout/retry ra sao? |
| Data store | Database, cache, object storage | Read/write path nào, shard nào, consistency ra sao? |
| Messaging | Queue, stream, event bus | Accepted, delivered, processed, DLQ và retention? |
| Identity/security | Auth, KMS, secret, certificate | Token/key/cert được cache bao lâu? |
| Network/control | DNS, gateway, mesh, NAT, firewall | Shared path/region/route nào? |
| External provider | Payment, email, SMS, SaaS | Provider status, quota, callback và contract? |
| Runtime/platform | Node pool, scheduler, storage CSI | Workload nào cùng node/pool/zone? |
| Configuration/control plane | Feature flag, config service | Desired state và effective state có giống nhau? |

### 2.2. Request path và data path có thể khác nhau

Một API request có thể hoàn tất nhanh, nhưng event được gửi vào queue và xử lý sau. Khi broker lỗi, endpoint có thể vẫn trả 202 Accepted trong khi job không bao giờ hoàn tất. Ngược lại, một provider đã xử lý payment nhưng callback bị mất, khiến order status vẫn pending.

Vì vậy, vẽ cả:

- **Request path:** client → gateway → service → synchronous dependency.
- **Data path:** producer → broker → consumer → database/report.
- **Control path:** config/flag/identity/secrets/control plane → runtime.
- **Recovery path:** retry/replay/reconciliation/compensation và các owner chịu trách nhiệm.

Không kết luận service khỏe chỉ từ request path nếu business outcome phụ thuộc data path.

## 3. Tìm các dependency thực sự dùng chung

Một dependency chỉ có ý nghĩa trong triage khi có bằng chứng service/operation đang sử dụng nó trong khoảng liên quan.

Kiểm tra:

- Service inventory/catalog và owner.
- Runtime config, endpoint, connection string và route (không sao chép secret).
- Distributed trace/span và dependency metrics.
- Network flow/service mesh telemetry.
- Database connection, client identity, schema và shard.
- Queue topic, consumer group, partition và offset.
- DNS resolution, certificate chain và identity issuer.
- Vendor account, region, endpoint và quota.

### 3.1. Shared dependency map

| Dependency | Consumers đã xác nhận | Loại sử dụng | Phạm vi dùng chung |
|---|---|---|---|
| db-core-a | Checkout, Billing, Reporting | Read/write | Region A, nhiều schema |
| events-main | Billing, Reporting | Async events | Nhiều consumer group |
| idp-prod | Checkout, Billing, Admin | Token/authorization | Multi-region endpoint |
| DNS resolver pool | Nhiều service trong zone A | Name resolution | Zone A |
| Payment provider | Checkout | Payment API/callback | Chỉ payment journey |

Tên và dữ liệu trong bảng chỉ là ví dụ. Trong incident thực tế, không đoán consumers từ kiến trúc tài liệu cũ; xác minh runtime traffic và cấu hình hiện hành.

### 3.2. Shared theo control plane, không nhất thiết theo data plane

Nhiều service có thể dùng cùng config service để đọc flag, nhưng sau khi config được tải, runtime xử lý độc lập. Config control plane lỗi có thể ngăn cập nhật mới mà không làm request hiện tại lỗi ngay. Tương tự, một identity control plane có thể lỗi trong khi access token còn hiệu lực nên existing sessions vẫn hoạt động.

Hãy xác định dependency nằm ở:

- Startup/initialization.
- Mỗi request.
- Periodic refresh.
- Token/certificate renewal.
- Async background processing.
- Administrative/control operations.

Điều này giúp giải thích vì sao impact xuất hiện theo cohort hoặc có độ trễ.

## 4. Dấu hiệu gợi ý lỗi cục bộ

Những dấu hiệu sau làm giả thuyết local đáng kiểm tra hơn:

- Chỉ một service/revision/worker pool có symptom; consumers khác của dependency vẫn ổn.
- Lỗi tập trung ở một tenant, client version, shard hoặc route cụ thể.
- Dependency latency/health bình thường từ nhiều caller độc lập.
- Request lỗi xảy ra trước khi gọi dependency hoặc ở local queue/thread/connection pool.
- Một config/flag riêng của service thay đổi gần onset.
- Instance khác cùng service hoạt động bình thường và khác biệt có thể giải thích bằng revision/config.
- Rollback/disable một code path cục bộ làm symptom giảm trong cùng cohort, với các điều kiện khác tương đương.

### 4.1. Ví dụ: một worker pool bị cạn thread

Reporting worker pool A có queue age tăng và timeout; Checkout và Billing dùng cùng broker nhưng throughput bình thường. Trace cho thấy worker A không lấy được thread để xử lý message; broker vẫn nhận/deliver message bình thường.

Giả thuyết local được hỗ trợ bởi:

- Symptom tập trung worker pool A.
- Broker metrics và consumer groups khác bình thường.
- Process metrics cho thấy active threads gần giới hạn.
- Revision/config của pool A khác pool B.

Vẫn cần kiểm tra xem thread exhaustion có phải do một downstream shared dependency gây chờ lâu hay không. Local symptom không nhất thiết local origin.

## 5. Dấu hiệu gợi ý shared dependency failure

Những dấu hiệu sau làm giả thuyết shared đáng kiểm tra hơn:

- Nhiều consumer độc lập có symptom trong cùng khoảng hoặc theo một chuỗi độ trễ hợp lý.
- Các consumer có cùng dependency endpoint, cluster, resolver, provider hoặc network path.
- Dependency metrics cho thấy saturation, errors, failover, connection rejection hoặc latency tăng.
- Trace từ nhiều service cùng kết thúc tại một dependency/span.
- Các cohort không nhận cùng application change vẫn bị ảnh hưởng.
- Một mitigation ở dependency làm nhiều consumer thay đổi symptom đồng thời.
- Active incident khác đang điều phối chính dependency hoặc shared resource đó.

### 5.1. Ví dụ: database dùng chung bị bão hòa

Checkout, Billing và Reporting cùng tăng query latency. Trên database:

- Connection utilization gần giới hạn.
- Lock wait và queue time tăng.
- CPU/storage latency tăng hoặc replica lag kéo dài.
- Nhiều client identity có thời gian chờ tăng.

Các service có thể phát hiện symptom ở thời điểm khác nhau do timeout/retry policy khác nhau. Điều đó không bác bỏ shared failure. Cần đối chiếu database metrics, query class, connection pool và cohort.

### 5.2. Ví dụ: DNS resolver dùng chung

Nhiều service báo lỗi kết nối tới các host khác nhau. Ứng dụng ghi lỗi name resolution; network reachability tới IP đã biết vẫn tốt; một số zone dùng resolver pool khác không bị ảnh hưởng.

Các bằng chứng này gợi ý resolver/shared network path. Nhưng cần xác minh:

- Hostname nào, resolver nào, TTL và cache behavior.
- Lỗi NXDOMAIN, SERVFAIL, timeout hay stale answer.
- Service nào thực sự dùng resolver pool đó.
- Có thay đổi DNS record hoặc upstream authority không.
- Có ứng dụng dùng static endpoint/cache nên không chịu tác động không.

## 6. Nhận diện cascading failure và symptom fan-out

Một dependency chậm có thể tạo chuỗi khuếch đại:

1. Dependency tăng latency.
2. Caller giữ connection/thread lâu hơn.
3. Caller timeout và retry.
4. Retry làm tăng traffic tới dependency.
5. Connection pool và queue của caller bị cạn.
6. Downstream khác nhận ít capacity hoặc nhiều request trùng.
7. Nhiều service cùng phát alert dù origin chỉ có một hoặc vài điểm.

```mermaid
flowchart TD
    D["Shared dependency latency tăng"] --> W["Caller chờ lâu / giữ connection"]
    W --> T["Timeout"]
    T --> R["Retry tăng"]
    R --> S["Tải lên dependency tăng thêm"]
    S --> D
    W --> P["Thread/connection pool cạn ở caller"]
    P --> E["Caller service errors"]
    E --> Q["Queue/backlog tăng"]
    Q --> U["User journey chậm hoặc không hoàn tất"]
```

Đây là một vòng phản hồi. Một service có thể là **amplifier** dù không phải origin. Triage cần tìm cả:

- Failure origin có thể nằm ở đâu?
- Component nào khuếch đại tải?
- Nơi nào có thể containment nhanh nhất?
- Những consumer nào đang bị ảnh hưởng trực tiếp/gián tiếp?

### 6.1. Dấu hiệu fan-out

- Nhiều service có cùng dependency span latency hoặc error.
- Một service phát alert trước, các consumer khác xuất hiện sau độ trễ hợp lý.
- Tác động theo đường dependency graph, không chỉ theo application release.
- Retry/timeout/queue age tăng ở các tầng downstream.
- Mitigation upstream làm giảm symptom ở nhiều consumer.

### 6.2. Dấu hiệu có thể là nhiều lỗi cục bộ

- Các service có onset khác nhau không giải thích được bằng dependency delay.
- Failure path khác nhau và không dùng chung tài nguyên.
- Mỗi service có change/config riêng trùng cohort.
- Shared dependency health tốt và có request thành công từ các consumer độc lập.
- Một mitigation ở service A không làm thay đổi service B.

Một incident lớn vẫn có thể chứa nhiều lỗi đồng thời. Không ép tất cả symptom vào một giả thuyết shared.

## 7. Phân biệt shared dependency với shared symptom hoặc shared change

Các khái niệm này thường bị nhập làm một:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Shared dependency | Nhiều service thật sự phụ thuộc cùng tài nguyên/path | Nhiều service gọi cùng database |
| Shared symptom | Nhiều service thấy biểu hiện giống nhau | Nhiều API timeout |
| Shared change | Nhiều service cùng nhận một thay đổi | Cùng network policy rollout |
| Shared failure domain | Một vùng lỗi chung có thể ảnh hưởng các consumer | Zone, resolver pool, control plane |
| Common cause | Một nguyên nhân đã có evidence giải thích nhiều symptom | Một route update làm mất kết nối tới database |

Nhiều service timeout là shared symptom. Nếu chúng không cùng dependency, có thể chỉ là biểu hiện giống nhau. Một shared change cũng có thể không gây lỗi. Một shared dependency có thể khỏe trong khi lỗi local của từng caller tạo symptom tương tự.

### 7.1. Dùng ma trận để kiểm tra

| Quan sát | Local hypothesis | Shared dependency hypothesis |
|---|---|---|
| Chỉ một revision lỗi | Hỗ trợ nếu dependency cùng điều kiện vẫn khỏe | Không loại trừ nếu revision mới dùng dependency theo cách khác |
| Nhiều consumer lỗi | Có thể là nhiều local issues | Hỗ trợ shared nếu cùng dependency/path và timing phù hợp |
| Dependency metrics đỏ | Có thể là secondary symptom | Hỗ trợ shared origin, cần xác minh |
| Một cohort không dùng dependency vẫn lỗi | Hỗ trợ local/khác nguyên nhân | Phản đối dependency đó là nguyên nhân duy nhất |
| Dependency recovery, caller vẫn lỗi | Caller có thể còn backlog/state cục bộ | Shared origin có thể đã hết nhưng downstream residual vẫn tồn tại |
| Chỉ một tenant lỗi | Local config/cohort đáng kiểm tra | Shared service có thể có tenant-specific path/partition |

### 7.2. Không dùng “nhiều service cùng lỗi” làm kết luận cuối

Hãy ghi một câu chính xác:

> “Checkout, Billing và Reporting cùng tăng latency. Cả ba có đường phụ thuộc tới DB cluster A; database connection wait cũng tăng. Đây là bằng chứng ủng hộ shared database path, nhưng cần kiểm tra liệu connection pool cục bộ hoặc một change chung ở client có đang khuếch đại tác động.”

Câu này giúp IC hành động mà vẫn giữ giả thuyết mở.

## 8. Dùng timing và cohort để cô lập failure domain

### 8.1. So sánh onset

Nếu các consumer cùng dependency có onset gần nhau hoặc theo độ trễ phù hợp, shared hypothesis mạnh hơn. Tuy nhiên, không yêu cầu mọi service phát alert cùng giây:

- Caller có timeout 1 giây sẽ báo trước caller timeout 10 giây.
- Async consumer chỉ thể hiện impact khi backlog vượt ngưỡng.
- Token/connection cache có thể trì hoãn symptom.
- Batch consumer chỉ thấy lỗi ở lần chạy tiếp theo.

Ghi impact onset theo service/journey và so sánh với dependency event/effective time.

### 8.2. So sánh cohort

Đặt cạnh nhau:

- Service/revision dùng dependency và service không dùng.
- Region/zone dùng endpoint A và endpoint B.
- Tenant dùng shard/partition khác nhau.
- Consumer dùng resolver/pool khác nhau.
- Client có token/session còn hiệu lực và client cần refresh.

Nếu chỉ cohort cùng path bị ảnh hưởng, đó là bằng chứng hữu ích. Nhưng hãy kiểm tra mẫu đủ lớn và không có sampling bias.

### 8.3. Scope matrix theo failure domain

| Service/cohort | Dependency path | Symptom | Trạng thái |
|---|---|---|---|
| Checkout / region A | DB cluster A, pool checkout-1 | Query wait, timeout | Confirmed affected |
| Billing / region A | DB cluster A, pool billing-2 | Commit latency | Confirmed affected |
| Reporting / region A | DB cluster A, async worker | Backlog, stale report | Confirmed degraded |
| Search / region B | DB cluster B | Không thấy symptom trong cửa sổ đo | Checked unaffected |
| Admin / cached session | Identity provider A, token chưa refresh | Chưa có lỗi login hiện tại | Unknown khi token refresh |

## 9. Đánh giá shared resource và saturation

Shared dependency có thể bị giới hạn bởi nhiều loại tài nguyên:

- CPU, memory, disk IOPS/throughput.
- Connection count, thread count, file descriptors.
- Queue partitions, consumer slots, broker storage.
- Network bandwidth, packet drops, NAT ports, conntrack.
- DNS QPS, resolver capacity, cache hit.
- API quota, provider rate limits, concurrency caps.
- Lock contention, hot key, hot shard, leader bottleneck.

### 9.1. Không chỉ nhìn utilization trung bình

Một cluster CPU 40% vẫn có thể có một shard/leader bão hòa. Một database có tổng connection còn thấp nhưng một pool/role chạm limit. Một queue depth tổng nhỏ có thể che một partition có oldest age rất cao.

Phân đoạn theo:

- Instance/node/zone/region.
- Shard/partition/leader/replica.
- Client identity/pool/consumer group.
- Operation/query class.
- Tenant/hot key.
- Time window và peak.

### 9.2. Kiểm tra queueing và saturation

Dấu hiệu quan trọng:

- Wait time tăng trước khi execution time tăng.
- Queue age tăng dù throughput không đổi.
- Connection acquisition timeout.
- Retry/attempt ratio tăng.
- Consumer lag tăng trong một partition.
- Lock wait/blocked sessions tăng.
- Rejection/rate limit tăng ở provider.

Tách **service time** khỏi **queue/wait time**. Một dependency có execution latency bình thường nhưng request phải chờ connection slot vẫn gây timeout ở caller.

## 10. Vai trò của timeout, retry, circuit breaker và bulkhead

Các cơ chế bảo vệ có thể vừa giảm tác động vừa tạo symptom khác nhau.

### 10.1. Timeout

- Timeout quá dài giữ resource và thread, làm caller cạn pool.
- Timeout quá ngắn có thể tạo false failure khi dependency chậm nhẹ.
- Caller timeout không có nghĩa dependency đã dừng xử lý.
- Retry sau timeout có thể tạo duplicate side effect nếu thiếu idempotency.

### 10.2. Retry

- Exponential backoff và jitter giảm đồng bộ retry.
- Retry budget giới hạn khuếch đại.
- Retry chỉ an toàn với operation idempotent hoặc có idempotency key.
- Nhiều tầng retry có thể nhân số attempt.
- Retry storm có thể khiến một sự cố local trở thành shared overload.

### 10.3. Circuit breaker

- OPEN giảm traffic tới dependency, có thể làm metric downstream xanh trong khi chức năng không dùng được.
- HALF-OPEN probe cần kiểm soát số lượng.
- Breaker state có thể khác nhau giữa instance/region.
- Fallback phải có semantics rõ; stale data hoặc degraded result cần được ghi nhận.

### 10.4. Bulkhead và isolation

Bulkhead tách pool/queue/resource theo dependency hoặc workload. Nếu một dependency chiếm hết pool riêng, các workload khác có thể vẫn hoạt động. Nếu tất cả dùng chung pool, lỗi một nhánh có thể lan rộng.

Khi triage, hỏi:

- Pool/queue có tách theo dependency hoặc tenant không?
- Có quota và concurrency limit không?
- Có retry budget theo operation không?
- Breaker có đang OPEN hoặc HALF-OPEN?
- Fallback có trả kết quả đúng và an toàn không?

## 11. Chọn kiểm tra cô lập (fault isolation) an toàn

Mục tiêu của isolation test là tìm bằng chứng phân biệt local và shared mà **không tạo thêm tải hoặc mở rộng blast radius**.

### 11.1. Kiểm tra read-only trước

Ưu tiên:

- Xem dependency health và metrics theo instance/region/client.
- Đọc traces đã có, logs và audit.
- So sánh một consumer khỏe và một consumer lỗi.
- Kiểm tra route/config/flag effective state.
- Xem queue lag, pool utilization, connection errors và provider status.
- Kiểm tra active incident và mitigation owner.

Không bắt đầu bằng load test, replay hàng loạt, failover hoặc restart đồng loạt khi chưa có authority.

### 11.2. So sánh cohort tự nhiên

Nếu một canary/revision hoặc region chưa bị ảnh hưởng, dùng dữ liệu hiện có để so sánh:

- Cùng operation, gần cùng time window.
- Cùng tải hoặc điều chỉnh theo traffic volume.
- Cùng dependency nhưng caller/revision khác.
- Cùng caller nhưng dependency endpoint/region khác.
- Cùng tenant nhưng flag/config khác.

So sánh phải ghi rõ các yếu tố khác biệt. Một cohort khỏe có thể có traffic nhẹ hơn hoặc không dùng cùng code path.

### 11.3. Controlled probe

Chỉ thực hiện probe khi:

- Có IC/owner phê duyệt theo policy.
- Probe có giới hạn request, timeout và target.
- Không tạo side effect nghiệp vụ.
- Có thể dừng ngay và có người theo dõi.
- Không làm tăng tải lên dependency đang bão hòa.
- Kết quả được phân biệt với traffic production thông thường.

Ưu tiên synthetic/read-only endpoint hoặc health check được thiết kế cho mục đích này. Không gửi thử payment, create order, write data hoặc replay event nếu chưa có idempotency/approval.

### 11.4. Khi không nên thử cô lập

- Dependency đang ở tình trạng overload hoặc có nguy cơ data corruption.
- Incident khác đang thực hiện mitigation trên cùng tài nguyên.
- Probe có thể làm phát sinh transaction/side effect không đảo ngược.
- Chưa rõ quyền truy cập, tenant boundary hoặc data classification.
- Failover/rollback có thể gây split-brain, stale write hoặc mất consistency.

Trong trường hợp này, dùng evidence sẵn có và yêu cầu owner/IC quyết định bước tiếp theo.

## 12. Đánh giá local failure theo từng lớp

Khi dependency shared có vẻ khỏe, kiểm tra các lớp riêng của service:

### 12.1. Application/revision

- Lỗi chỉ xuất hiện trên một revision hoặc code path?
- Có exception, deadlock, memory leak hoặc thread starvation?
- Có config/flag riêng?
- Có request parsing/schema mismatch?
- Có local cache hoặc state corruption?

### 12.2. Runtime/instance

- Pod/node/worker nào bị ảnh hưởng?
- Resource limit, CPU throttling, GC pause, file descriptor hoặc ephemeral storage?
- Một instance có clock skew hoặc DNS cache khác?
- Restart/eviction/OOM có liên quan?

### 12.3. Client/pool/queue

- Connection pool riêng của service có chạm giới hạn?
- Queue nội bộ có backlog?
- Consumer group có partition assignment lệch?
- Retry policy riêng có khuếch đại?
- Local cache/session state có stale?

### 12.4. Tenant/configuration

- Chỉ một tenant có quota, schema, flag hoặc data shape đặc biệt?
- Một tenant tạo hot key/large payload?
- Routing pin tenant vào shard/region cụ thể?
- Có thay đổi entitlement hoặc policy riêng?

Một lỗi tenant-specific vẫn có thể phát sinh từ shared dependency có hot partition. Không dừng ở nhãn “local tenant issue” nếu shared resource đang bị ảnh hưởng.

## 13. Đánh giá shared dependency theo từng lớp

Khi nhiều service có cùng triệu chứng, kiểm tra dependency theo lớp:

| Lớp | Ví dụ kiểm tra | Dấu hiệu |
|---|---|---|
| Endpoint/service | Health, error, latency, provider status | Nhiều caller cùng timeout |
| Capacity | CPU, memory, IOPS, connection, quota | Saturation/rejection/queueing |
| Network | DNS, route, packet loss, NAT, TLS | Handshake/connection failure theo zone |
| Identity/security | Token issuer, KMS, certificate, policy | Token refresh/secret fetch fail |
| Data | Shard, lock, replication, consistency | Một số write/read path sai hoặc chậm |
| Messaging | Broker, partition, consumer lag, DLQ | Accepted nhưng chưa processed |
| Control plane | Config/flag/orchestration | Runtime không nhận state mới |
| Vendor | Provider region, quota, callback | External status và internal symptom trùng scope |

### 13.1. Một dependency shared có thể có nhiều failure domains con

Ví dụ database cluster chung nhưng:

- Mỗi service dùng user/role và pool riêng.
- Tenant được route tới shard khác nhau.
- Read replica khác primary.
- Region A và B có connection proxy riêng.

Nếu chỉ một role bị revoke, nhiều service dùng role đó có thể lỗi trong khi các consumer khác vẫn khỏe. Phải xác định **shared dependency cụ thể đến endpoint, role, shard, route hoặc control plane nào**.

## 14. Phối hợp nhiều Incident Commander và owner

Khi shared dependency incident và service-level incident cùng tồn tại, cần command structure rõ ràng.

### 14.1. Mô hình phối hợp

- **Dependency IC:** điều phối incident tại shared dependency.
- **Service IC:** điều phối impact và recovery của từng service nếu cần record/response riêng.
- **Liaison:** trao đổi scope, mitigation, resource và decision giữa các IC.
- **Technical Lead:** phân tích cơ chế kỹ thuật; không tự thay quyền quyết định của IC.
- **Scribe:** duy trì timeline/decision/evidence và quan hệ giữa record.

Không phải tổ chức nào cũng cần nhiều IC. Với incident nhỏ, một IC có thể điều phối các workstream. Khi nhiều service có impact và owner độc lập, các incident record riêng cùng liaison có thể rõ ràng hơn. Làm theo policy hiện hành.

### 14.2. Thông tin cần đồng bộ

| Nội dung | Dependency owner/IC | Service owner/IC |
|---|---|---|
| Onset/scope | Dependency health và resource | User/business journey |
| Blast radius | Consumers, region, resource | Tenant/client/operation |
| Mitigation | Capacity, failover, restore | Fallback, retry, load shed |
| Side effects | Data/consistency ở dependency | Queue, pending, user state |
| Recovery gate | Dependency SLI/health | End-to-end business outcome |
| Communication | Platform/dependency status | Customer/product status |

### 14.3. Không tự thay đổi mitigation của dependency

Nếu Platform IC đang giảm connection quota để bảo vệ database, service team không tự tăng quota vì thấy Checkout chậm. Cần:

1. Báo impact và evidence cho dependency IC.
2. Nêu trade-off và giới hạn cụ thể.
3. Đề xuất phương án có guardrail, ví dụ ưu tiên critical operations hoặc tách pool.
4. Chờ authority quyết định theo incident command.
5. Ghi ai phê duyệt, thay đổi nào, effective time và verification.

## 15. Chọn điểm giảm thiểu phù hợp với failure domain

Một mitigation có thể đặt tại origin, caller, network hoặc user journey. Chọn điểm dựa trên khả năng giảm hại và rủi ro.

| Điểm can thiệp | Ví dụ | Rủi ro cần cân nhắc |
|---|---|---|
| Caller/local service | Giảm concurrency, retry budget, disable optional path | Có thể giảm throughput hoặc làm pending tăng |
| Shared dependency | Scale, failover, quota/connection change | Tác động nhiều consumer, data consistency |
| Network/routing | Traffic shift, route repair, DNS | Split traffic, TTL, asymmetric path |
| Feature/UX | Fallback, disable feature, show degraded state | Sai semantics hoặc dữ liệu stale |
| Async pipeline | Pause/reprioritize consumer, drain queue | TTL, ordering, duplicate, backlog |
| Tenant isolation | Rate limit/quarantine một cohort | Customer impact và fairness |

### 15.1. Nguyên tắc chọn mitigation

- Ưu tiên giảm hại cho critical user journeys.
- Không làm mất data safety hoặc tạo duplicate side effect.
- Giới hạn blast radius và có stop condition.
- Phối hợp với owner của shared resource.
- Giữ khả năng quan sát trước/sau.
- Định nghĩa recovery criteria cho từng service.
- Ghi tác động thứ cấp và residual risk.

### 15.2. Ví dụ: shared database overload

Các phương án có thể gồm:

- Giảm retry và concurrency ở caller gây khuếch đại.
- Tạm tắt query/feature phụ có fallback.
- Giới hạn workload không trọng yếu.
- Tách pool/priority class nếu thiết kế hỗ trợ.
- Scale/restore database nếu capacity và consistency cho phép.

Không tự động tăng mọi limit hoặc chuyển writer. Một thay đổi có thể giảm latency cho Checkout nhưng gây overload hoặc consistency risk ở nơi khác.

## 16. Ví dụ xuyên suốt: nhiều service cùng timeout

**Bối cảnh giả định:** Checkout, Billing và Reporting cùng báo latency tăng trong region A. Checkout timeout tới Database; Billing commit chậm; Reporting backlog tăng. Một incident Platform đã giảm connection quota để bảo vệ database sau khi storage latency tăng.

### 16.1. Giả thuyết ban đầu

| Giả thuyết | Bằng chứng cần tìm | Counter-evidence cần xem |
|---|---|---|
| Shared DB/storage degradation | Storage latency, connection wait, lock/queue, nhiều client | Một số service không dùng cluster vẫn lỗi? |
| Local Checkout pool exhaustion | Pool metrics, revision, thread wait | Billing/Reporting cũng có pool độc lập bị ảnh hưởng? |
| Platform quota mitigation khuếch đại | Change audit, effective quota, timing | Symptom bắt đầu trước quota change? |
| Shared network path lỗi | Packet loss, route, DNS, zone scope | DB metrics có cho thấy server-side saturation? |
| Nhiều lỗi độc lập | Local change/revision khác nhau | Có common resource đủ giải thích cả ba không? |

### 16.2. Trình tự kiểm tra

1. Ghi impact theo từng service: journey, onset, scope, magnitude và business outcome.
2. Xác minh cả ba service có thực sự kết nối tới cùng DB cluster/endpoint/route không.
3. Kiểm tra database metrics theo client identity, connection wait, storage latency, locks và shard.
4. Kiểm tra Platform incident: IC, mitigation, quota change và thời điểm có hiệu lực.
5. So sánh service/region không dùng DB path đó nếu có cohort tự nhiên.
6. Kiểm tra retry, pool utilization và queue age ở từng caller để tìm amplifier cục bộ.
7. Chia sẻ evidence và đề xuất mitigation cho Platform IC cùng service IC.
8. Đo recovery riêng ở database, từng service và business journey.

### 16.3. Kết luận tạm thời

> Ba service có symptom cùng thời gian và cùng dependency DB cluster A. Database connection wait và storage latency tăng; quota mitigation của Platform cũng có hiệu lực trong cửa sổ liên quan. Bằng chứng hiện tại ủng hộ shared database path, đồng thời Checkout retry ratio cao hơn các caller khác và có thể khuếch đại tải. Chưa đủ cơ sở kết luận quota change là nguyên nhân gốc. Platform IC và các service owner đang phối hợp kiểm tra.

## 17. Ví dụ: nhiều dịch vụ cùng lỗi nhưng nguyên nhân cục bộ

Checkout và Reporting cùng tăng HTTP 5xx lúc 11:00. Cả hai dùng shared gateway, nhưng:

- Gateway latency và upstream connection metrics bình thường.
- Checkout v2 vừa đổi serialization; lỗi chỉ xảy ra với payload có field mới.
- Reporting worker pool bị OOM sau khi một batch tạo report lớn.
- Hai service không có shared downstream trong failure path.

Kết luận triage phù hợp:

- Có **shared symptom** là 5xx và cùng detection window.
- Chưa có evidence về shared gateway/dependency failure.
- Có hai giả thuyết local độc lập với scope riêng.
- Tiếp tục hai workstream/incident theo policy, không gộp chỉ vì alert giống nhau.

## 18. Ví dụ: một dependency có thể khỏe nhưng một caller vẫn lỗi

Payment provider có health tốt và các service khác thanh toán thành công. Checkout gặp timeout vì:

- Connection pool của Checkout bị cạn.
- Timeout cấu hình ở Checkout thấp hơn thời gian xử lý thực tế.
- Retry không có jitter làm dồn request.
- Một tenant tạo payload lớn làm worker giữ thread lâu.

Provider khỏe không tự động chứng minh lỗi local, nhưng kết hợp với provider-side success, trace và caller pool metrics sẽ làm giả thuyết local mạnh hơn. Kiểm tra cả khả năng một route/credential riêng của Checkout đang khác các caller khác.

## 19. Ví dụ: shared identity dependency có tác động theo thời gian

Identity provider gặp sự cố. Existing access token vẫn còn hiệu lực nên người dùng đã đăng nhập tiếp tục hoạt động; token refresh và new login thất bại. Một số service chỉ phát alert khi token gần hết hạn.

Đánh giá:

- Shared dependency: issuer/token endpoint.
- Cohort: new login, refresh, existing session.
- Timing: onset khác nhau theo token TTL.
- Impact: một số journey bị chặn dần, không đồng thời.
- Local factors: cache policy, refresh concurrency và clock skew của từng service.
- Mitigation: token cache/fallback chỉ khi security policy cho phép; không kéo dài token tùy tiện.

Đây là ví dụ cho thấy shared origin có thể kết hợp với local configuration để tạo scope và thời điểm khác nhau.

## 20. Ví dụ: shared queue và tác động trễ

Billing và Reporting dùng cùng broker nhưng khác consumer group. Broker bắt đầu từ chối publish; Billing ghi nhận payment event pending, Reporting freshness giảm sau 15 phút. Một dashboard chỉ xem API response nên chưa báo lỗi.

Kiểm tra:

- Producer accepted/publish errors.
- Broker health, partition leader, disk và quota.
- Consumer lag, oldest message age, DLQ và retention.
- Event ordering, replay và idempotency.
- Mỗi consumer có thể recover/replay an toàn không?
- Các service có cần incident record và recovery gate riêng không?

Broker recovery không đồng nghĩa mọi business event đã được xử lý. Cần xác minh processed/ledger outcome ở từng consumer.

## 21. Ví dụ truy vấn để kiểm tra shared dependency

Các truy vấn dưới đây là pseudocode/minh họa. Thay schema, metric, label, dependency name và trạng thái bằng dữ liệu thực đã được xác minh. Không chạy query chỉ dựa trên tên mẫu.

### 21.1. PromQL: latency/error theo service và dependency

```promql
# Ví dụ: request duration tại client span, phân đoạn theo service và dependency.
histogram_quantile(
  0.95,
  sum by (le, service, dependency) (
    rate(dependency_request_duration_seconds_bucket{
      environment="production",
      dependency="db-core-a"
    }[5m])
  )
)
```

Metric minh họa cần có label dependency đúng nghĩa. Đối chiếu volume, errors, timeouts và connection wait; p95 đơn lẻ có thể không đại diện consumer ít traffic.

### 21.2. PromQL: so sánh nhiều caller tới một dependency

```promql
# Ví dụ minh họa: error ratio theo caller service.
sum by (service) (
  rate(dependency_requests_total{
    environment="production",
    dependency="identity-provider",
    outcome="error"
  }[5m])
)
/
sum by (service) (
  rate(dependency_requests_total{
    environment="production",
    dependency="identity-provider"
  }[5m])
)
```

Kiểm tra denominator và traffic volume theo caller. Một caller có tỷ lệ cao nhưng chỉ vài request cần được đọc cùng số lượng tuyệt đối và business impact.

### 21.3. SQL: so sánh consumer theo dependency và time window

```sql
-- Pseudocode: normalized dependency observations.
SELECT
    service_name,
    dependency_name,
    region,
    revision,
    COUNT(*) AS logical_calls,
    SUM(CASE WHEN outcome = 'error' THEN 1 ELSE 0 END) AS errors,
    SUM(CASE WHEN outcome = 'timeout' THEN 1 ELSE 0 END) AS timeouts,
    AVG(queue_wait_ms) AS avg_queue_wait_ms,
    AVG(service_time_ms) AS avg_service_time_ms
FROM dependency_call_summary
WHERE event_time >= TIMESTAMP '2026-12-01 09:00:00 UTC'
  AND event_time <  TIMESTAMP '2026-12-01 10:00:00 UTC'
  AND environment = 'production'
GROUP BY service_name, dependency_name, region, revision
ORDER BY errors DESC;
```

Nếu dữ liệu là sampled traces, COUNT(*) là số observation chứ không phải tổng logical calls. Ghi sampling và không dùng nó như mẫu số thật.

### 21.4. SQL: tìm consumer của một shared resource

```sql
-- Pseudocode: runtime dependency inventory/connection telemetry.
SELECT
    dependency_endpoint,
    service_name,
    workload,
    region,
    client_identity,
    active_connections,
    connection_wait_ms,
    observed_at
FROM runtime_dependency_usage
WHERE dependency_endpoint = 'db-core-a'
  AND observed_at >= TIMESTAMP '2026-12-01 09:00:00 UTC'
  AND observed_at <  TIMESTAMP '2026-12-01 10:00:00 UTC'
ORDER BY observed_at, service_name;
```

Kết quả cần được đối chiếu với inventory và quyền truy cập; một service không xuất hiện trong sample chưa chắc không có dependency path.

## 22. Mã giả tổng hợp bằng chứng local/shared

Đoạn Python sau chỉ hỗ trợ cấu trúc hóa bằng chứng đã được con người xác minh. Điểm số không phải xác suất nhân quả và không được dùng để tự động quyết định SEV hoặc mitigation.

```python
def classify_failure_domain(evidence):
    """
    Boolean inputs must come from reviewed evidence.
    The output is a triage hypothesis, not a root-cause conclusion.
    """
    shared_signals = [
        evidence.get("multiple_consumers_affected", False),
        evidence.get("same_dependency_path", False),
        evidence.get("dependency_health_degraded", False),
        evidence.get("timing_consistent_with_fanout", False),
    ]
    local_signals = [
        evidence.get("single_service_or_cohort", False),
        evidence.get("local_resource_exhaustion", False),
        evidence.get("other_consumers_healthy", False),
        evidence.get("local_change_overlap", False),
    ]

    shared_score = sum(shared_signals)
    local_score = sum(local_signals)

    if shared_score >= 3 and local_score <= 1:
        hypothesis = "SHARED_DEPENDENCY_MORE_LIKELY"
    elif local_score >= 3 and shared_score <= 1:
        hypothesis = "LOCAL_FAILURE_MORE_LIKELY"
    elif shared_score >= 2 and local_score >= 2:
        hypothesis = "MIXED_OR_CASCADING_FAILURE"
    else:
        hypothesis = "INSUFFICIENT_OR_CONFLICTING_EVIDENCE"

    return {
        "triage_hypothesis": hypothesis,
        "shared_signals": shared_signals,
        "local_signals": local_signals,
        "shared_score": shared_score,
        "local_score": local_score,
        "causality_established": False,
        "requires_owner_review": True,
    }


example = {
    "multiple_consumers_affected": True,
    "same_dependency_path": True,
    "dependency_health_degraded": True,
    "timing_consistent_with_fanout": True,
    "single_service_or_cohort": False,
    "local_resource_exhaustion": True,
    "other_consumers_healthy": False,
    "local_change_overlap": False,
}
print(classify_failure_domain(example))
```

### Giới hạn

- Inputs có thể sai hoặc không độc lập.
- Một shared dependency có thể chỉ ảnh hưởng một consumer do route/cohort khác.
- Một local bottleneck có thể gây symptom cho nhiều downstream.
- Một incident có thể vừa shared origin vừa local amplifier.
- Không có evidence không đồng nghĩa bằng chứng phủ định.

Dùng kết quả để chọn câu hỏi tiếp theo; IC/Technical Lead vẫn phải xem evidence gốc.

## 23. Mẫu failure-domain assessment YAML

Mẫu sau là khung ghi nhận minh họa, không phải schema production. Ánh xạ tên field, status và relationship sang incident system thực tế.

```yaml
assessment:
  incident_id: "INC-EXAMPLE-006"
  service: "checkout"
  assessed_at: "2026-12-01T09:30:00Z"
  prepared_by: "Triage/Scribe"
  impact:
    journeys:
      - "create-order"
      - "payment-status"
    confirmed_scope:
      - "region-a / web-v5.8"
    magnitude:
      unit: "logical operations"
      failed: 180
      started: 1000
      pending_unknown: 70
    current_state: "ONGOING"

failure_domain:
  current_hypothesis: "MIXED_OR_CASCADING_FAILURE"
  confidence: "MEDIUM"
  local_candidates:
    - component: "checkout-worker-pool"
      signal: "Connection wait and retry ratio increased"
      evidence:
        - "EVD-CHECKOUT-POOL-01"
      owner: "Checkout Technical Lead"
  shared_candidates:
    - dependency: "db-core-a"
      type: "DATABASE_CLUSTER"
      consumers:
        - "checkout"
        - "billing"
        - "reporting"
      signal: "Connection wait and storage latency increased"
      evidence:
        - "EVD-DB-01"
        - "EVD-BILLING-01"
        - "EVD-REPORTING-01"
      owner: "Platform Database Owner"

dependency_paths:
  - caller: "checkout"
    dependency: "db-core-a"
    operation: "order-write"
    criticality: "CRITICAL"
    region: "region-a"
  - caller: "billing"
    dependency: "db-core-a"
    operation: "payment-ledger-write"
    criticality: "CRITICAL"
    region: "region-a"
  - caller: "reporting"
    dependency: "db-core-a"
    operation: "report-read"
    criticality: "IMPORTANT"
    region: "region-a"

other_incidents:
  - id: "INC-PLATFORM-210"
    service: "shared-database"
    status: "MITIGATING"
    incident_commander: "Platform IC"
    mitigation:
      summary: "Connection quota reduced"
      effective_at: "PENDING_VALIDATION"
    relationship:
      type: "POSSIBLE_SHARED_FAILURE_DOMAIN"
      confidence: "MEDIUM"

evidence_review:
  supporting:
    - "Multiple callers show increased wait time"
    - "Database storage latency is elevated"
  counter_evidence:
    - "Checkout retry ratio exceeds other callers"
  unknowns:
    - "Shard-level distribution"
    - "Exact effective time of quota change"
  next_checks:
    - owner: "Platform Database Owner"
      action: "Confirm shard, connection and storage saturation"
    - owner: "Checkout Technical Lead"
      action: "Quantify retry amplification and pool wait"
    - owner: "Billing Owner"
      action: "Verify ledger correctness and pending transactions"

coordination:
  primary_ic: "Checkout IC or policy-designated IC"
  dependency_ic: "Platform IC"
  liaison: "Named service/platform liaison"
  shared_channel: "Approved incident coordination channel"

mitigation:
  proposed: "PENDING_IC_DECISION"
  authority: "IC and resource owner per policy"
  guardrails:
    - "Protect database consistency"
    - "Do not increase shared quota without capacity review"
    - "Preserve payment idempotency"
  verification:
    dependency_health: "PENDING"
    checkout_business_outcome: "PENDING"
    billing_ledger: "PENDING"
    reporting_freshness: "PENDING"

audit:
  version: 1
  evidence_manifest: "Restricted evidence location"
  next_update: "Set by IC"
```

Không điền trạng thái caused-by chỉ vì hai record có cùng thời điểm. Nếu giả thuyết còn mở, dùng relationship như possible-shared-dependency hoặc nhãn tương đương theo hệ thống.

## 24. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Service phát alert bị coi là origin | Điều tra dừng ở caller | Tách symptom location và failure domain |
| Nhiều service cùng timeout = một dependency lỗi | Gộp các incident độc lập | Xác minh dependency path và evidence |
| Dependency health xanh = dependency không liên quan | Health check không đo mọi operation/tenant | Kiểm tra endpoint, role, shard, quota và data path |
| Một service khỏe = shared dependency khỏe | Service có thể dùng route/cache khác | So sánh consumer path và cohort |
| Chỉ xem CPU trung bình | Bỏ sót hot shard, queue, pool hoặc lock | Phân đoạn tài nguyên và wait time |
| Chỉ xem request path | Bỏ sót async/data side effects | Vẽ cả request, data và control path |
| Timeout = dependency đã hủy operation | Có thể commit rồi response mất | Kiểm tra idempotency và ledger |
| Retry được coi là giải pháp mặc định | Tạo retry storm/duplicate | Retry budget, backoff, jitter và idempotency |
| Circuit breaker OPEN làm dashboard xanh | Chức năng vẫn không khả dụng | Đo business outcome và fallback |
| Tự tăng shared quota | Làm hỏng mitigation hoặc overload | Phối hợp dependency IC/owner |
| Tự failover/rollback để thử | Gây data split-brain hoặc blast radius lớn | Read-only evidence trước, authority và guardrails |
| Không tính tác động trễ | Đóng service quá sớm | Theo dõi queue, callback, batch và token refresh |
| Gộp local amplifier vào shared origin | Không sửa được cơ chế khuếch đại | Ghi cả origin, amplifier và secondary impact |
| Không ghi counter-evidence | Giả thuyết trở thành kết luận | Ghi bằng chứng ủng hộ/phản đối |
| Dùng trace sample làm tổng traffic | Scope sai | Ghi sampling và đối chiếu business SLI |
| Không liên hệ IC đang điều phối dependency | Xung đột mitigation | Liaison và shared decision record |
| Một dependency incident đóng thì mọi caller tự đóng | Downstream residual impact bị bỏ sót | Recovery gate riêng theo service/journey |
| Gọi shared symptom là shared root cause | Postmortem sai | Giữ mức kết luận theo evidence |

## 25. Bài tập tình huống

**Tình huống A — Ba service cùng tăng latency.** Checkout, Billing và Reporting đều chậm; cả ba dùng DB cluster A, connection wait và storage latency tăng.

*Gợi ý:* Shared DB path là giả thuyết mạnh. Kiểm tra shard/role/client identity, onset từng service và retry amplification ở mỗi caller.

**Tình huống B — Hai service cùng 5xx nhưng khác nguyên nhân.** Checkout có serialization bug; Reporting worker OOM. Gateway vẫn khỏe.

*Gợi ý:* Shared symptom không đủ chứng minh shared dependency. Giữ hai workstream nếu evidence và recovery độc lập.

**Tình huống C — Chỉ một tenant lỗi trên shared database.** Tenant X có hot partition và lock wait cao; tenant Y hoạt động.

*Gợi ý:* Dependency vẫn có thể là shared cluster, nhưng failure domain cụ thể là shard/partition/tenant workload. Xác định phạm vi và không khái quát mọi tenant.

**Tình huống D — Identity provider lỗi nhưng session cũ hoạt động.** New login thất bại; existing session hoạt động tới khi token refresh.

*Gợi ý:* Shared origin với impact theo token lifecycle và local cache policy. Theo dõi cohort/TTL và tuân thủ security policy.

**Tình huống E — Broker publish lỗi, API vẫn trả 202.** Billing và Reporting không nhận event; queue lag tăng.

*Gợi ý:* Kiểm tra data path, accepted/delivered/processed, DLQ và retention. HTTP 202 không chứng minh business processing hoàn tất.

**Tình huống F — Provider khỏe nhưng Checkout timeout.** Billing dùng cùng provider vẫn thành công; Checkout pool cạn và retry tăng.

*Gợi ý:* Local caller pool/retry là giả thuyết ưu tiên; xác minh route/credential riêng và idempotency.

**Tình huống G — DNS lỗi ở một zone.** Nhiều service trong zone A không resolve được hostname; zone B hoạt động.

*Gợi ý:* Kiểm tra resolver, DNS path, TTL, cache và endpoint. Scope theo zone và caller.

**Tình huống H — Platform IC giảm quota.** Database an toàn hơn nhưng Checkout và Reporting chậm.

*Gợi ý:* Đây có thể là secondary impact có chủ đích. Liên hệ Platform IC, đánh giá trade-off, không tự tăng quota.

**Tình huống I — Circuit breaker OPEN.** Error rate downstream giảm về 0 nhưng người dùng không thể hoàn tất checkout.

*Gợi ý:* Breaker đã ngăn request tới dependency nhưng không đồng nghĩa business journey phục hồi. Đo fallback và user outcome.

**Tình huống J — Worker queue chỉ lỗi sau 20 phút.** Database outage đã hết nhưng consumer pause làm queue age và TTL xấu.

*Gợi ý:* Dependency recovery và service recovery là hai mốc. Kiểm tra backlog, DLQ, replay safety và report freshness.

**Tình huống K — Nhiều service cùng deploy một library.** Sau rollout, lỗi TLS tăng ở tất cả service nhận library mới.

*Gợi ý:* Có thể là shared change hơn là shared runtime dependency. So sánh cohort revision, TLS handshake và service không nhận library.

**Tình huống L — Chỉ một caller có lỗi, dependency metric bình thường.** Một service gọi API với payload lớn và timeout ngắn; caller khác dùng payload nhỏ.

*Gợi ý:* Kiểm tra local timeout/payload/workload và endpoint-specific behavior. Dependency health tổng thể không loại trừ một path/operation cụ thể.

**Tình huống M — Shared network nhưng chỉ một route lỗi.** Nhiều service cùng cluster, chỉ traffic qua NAT gateway A bị packet loss.

*Gợi ý:* Failure domain là shared network path theo route, không phải toàn cluster. Segment source/destination/zone và flow.

**Tình huống N — Shared dependency incident đã Monitoring.** Provider báo healthy nhưng callback consumer vẫn lag và order status pending.

*Gợi ý:* Xác minh data path và downstream recovery riêng. Monitoring ở provider không tự đóng incident của caller.

## 26. Checklist phân biệt local failure và shared dependency

**Kiến trúc và phạm vi**

- [ ] Đã xác định symptom location, impact location và failure domain giả định.
- [ ] Đã vẽ request path, data path và control path cần thiết.
- [ ] Đã xác minh dependency thực tế bằng runtime evidence/config, không chỉ dựa vào sơ đồ cũ.
- [ ] Biết service/consumer nào dùng cùng endpoint, shard, queue, resolver, provider hoặc resource.
- [ ] Đã phân đoạn region, tenant, revision, client, operation và time window.

**Bằng chứng local/shared**

- [ ] So sánh nhiều consumer độc lập của dependency.
- [ ] Kiểm tra dependency health, saturation, wait/queue time, errors và side effects.
- [ ] Kiểm tra local revision, pool, thread, queue, config và tenant-specific behavior.
- [ ] Tách shared dependency, shared symptom, shared change và shared failure domain.
- [ ] Ghi timing/cohort overlap cùng evidence ủng hộ và counter-evidence.
- [ ] Đánh giá cascading failure, retry amplification, breaker và bulkhead.
- [ ] Phân biệt request path với async/data/control path.

**Cô lập và an toàn**

- [ ] Ưu tiên read-only checks và so sánh cohort tự nhiên.
- [ ] Controlled probe có authority, giới hạn tải, stop condition và không tạo side effect.
- [ ] Không tự restart/failover/replay/đổi quota khi chưa có authority.
- [ ] Đánh giá idempotency, consistency, backlog, TTL và downstream impact.

**Điều phối**

- [ ] Đã xác định dependency owner, service owner và IC đang điều phối.
- [ ] Có liaison/record links nếu nhiều incident cùng phụ thuộc resource.
- [ ] Mitigation có owner, guardrail và verification cho dependency lẫn từng service.
- [ ] Unknowns có người phụ trách và next update.
- [ ] Recovery được xác minh theo user/business outcome của từng service.

## Ghi nhớ

**Nơi phát hiện lỗi không nhất thiết là nơi phát sinh lỗi; nhiều service cùng có triệu chứng cũng chưa đủ chứng minh chúng có chung nguyên nhân.** Hãy dựng dependency graph thực tế, xác định request/data/control path, so sánh consumer và cohort, kiểm tra saturation cùng các cơ chế timeout/retry/circuit breaker, rồi ghi bằng chứng ủng hộ và phản đối cho từng failure-domain hypothesis.

Một incident có thể gồm shared origin, local amplifier và secondary impact. Điều phối qua đúng IC/owner, ưu tiên kiểm tra an toàn, không tự thay đổi shared mitigation và đo recovery riêng ở dependency lẫn từng user journey. Cách phân định này giúp đội giảm thiểu đúng điểm, bảo vệ các consumer khác và giữ được kết luận trung thực cho điều tra, postmortem và cải tiến runbook.
