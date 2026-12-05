# Thử nghiệm lỗi mạng, chuyển đổi nút và mất cache

> **Chương:** Kiểm thử  
> **Module:** DATA_CACHING

Một hệ thống Spring Boot dùng **Caffeine** tại mỗi JVM và **Redis** để chia sẻ dữ liệu giữa nhiều instance. Lúc bình thường, 95% yêu cầu đọc không cần truy vấn database. Khi mạng đến Redis chập chờn, ứng dụng có thể phải chọn giữa trả bản L1 còn hợp lệ, tải dữ liệu từ nguồn có thẩm quyền hoặc trả lỗi có kiểm soát. Nếu Redis primary bị mất và replica được thăng cấp, một số lệnh vừa thực hiện có thể chưa được sao chép. Nếu dataset bị xóa, Redis đã kết nối thành công trở lại nhưng hàng nghìn cache miss đồng thời vẫn có thể khiến database quá tải.

Ba tình huống đó **không thể được xác nhận bằng một test chỉ kiểm `GET` trả 200**. Cần đưa lỗi có chủ đích vào đúng vị trí, quan sát trạng thái trước–trong–sau sự cố, kiểm chứng version của dữ liệu và đo số source loads, queue, p95/p99, retries và khả năng phục hồi. Một test có thể thành công về availability nhưng thất bại nghiêm trọng về correctness, chẳng hạn sau failover trả lại giá đã bị cập nhật hoặc để cached `ALLOW` quyền truy cập cũ tồn tại quá hợp đồng.

Bài **“Thử nghiệm lỗi mạng, chuyển đổi nút và mất cache”** thuộc chương **Kiểm thử**, module **DATA_CACHING**. Mục tiêu của module là thiết kế cache giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới, dung lượng**; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và tích hợp **Caffeine, Redis, Spring Cache** rồi đo hiệu quả. Trong bài này, trọng tâm là **quy trình kiểm thử fault injection và tiêu chí đánh giá**, không đơn thuần là các mẹo vận hành Redis.

Các cấu hình, số liệu và code là ví dụ kỹ thuật. Tên API phụ thuộc phiên bản Spring Boot, Lettuce, Testcontainers, Toxiproxy và Redis được sử dụng; phải chạy integration test trên topology và version tương ứng với môi trường triển khai. Không thao tác xóa, restart hoặc cắt mạng vào dịch vụ dùng chung hay production để thực hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi **mạng**, **Redis node/process**, **failover primary–replica**, **mất một phần key** và **full logical cache loss**.
2. Xác định test oracle cho từng sự cố: **dữ liệu/version, lỗi API, số lần tải nguồn, thời gian phục hồi, độ trễ, retry và queue**.
3. Xây môi trường kiểm thử gồm **ít nhất hai Spring Boot JVM**, Caffeine L1 riêng, Redis L2 và nguồn dữ liệu cô lập.
4. Tiêm lỗi: tăng latency, packet loss, connection reset, timeout, one-way partition, node stop/restart và failover.
5. Thiết kế test chính xác cho Redis Sentinel hoặc Cluster, không suy hành vi Cluster từ một Redis standalone.
6. Kiểm chứng fallback an toàn, retry/circuit breaker/bulkhead và đọc dữ liệu mới sau commit hoặc thay primary.
7. Kiểm thử cold-cache recovery, hot-key/unique-key stampede, prewarm có ngân sách và TTL wave.
8. Dùng barrier để tạo race giữa loader cũ, write/invalidation và failover mà không dựa vào `sleep` ngẫu nhiên.
9. Viết fault matrix, timeline, metric, SLO/RTO/RPO và runbook phục vụ CI cũng như diễn tập.
10. Phân biệt test pass của từng layer với bằng chứng end-to-end về correctness, availability và hiệu năng.

## 2. Kiến trúc mẫu và ranh giới lỗi

~~~mermaid
flowchart TB
    C[Clients / fault-injection harness] --> A[Spring Boot App A]
    C --> B[Spring Boot App B]
    A --> LA[(Caffeine L1 A)]
    B --> LB[(Caffeine L1 B)]
    A --> RP[Redis primary / topology]
    B --> RP
    RP --> RR[Redis replica or cluster peer]
    A --> DB[(Authoritative database)]
    B --> DB
    DB --> OB[(Transactional outbox)]
    OB --> EV[Durable invalidation consumers]
    EV -. invalidate .-> A
    EV -. invalidate .-> B
    EV -. invalidate .-> RP
~~~

Đây là **mô hình logic**, không phải topology bắt buộc. Trong Redis Sentinel, Sentinel processes theo dõi và hỗ trợ phát hiện/promote primary, các ứng dụng cần cấu hình client discovery phù hợp. Trong Redis Cluster, dữ liệu được chia theo hash slots trên nhiều masters, replicas/failover hoạt động theo topology cluster; không phải một primary duy nhất cho toàn dataset.

### Ranh giới cần ghi riêng

| Ranh giới | Lỗi giả lập | Điều cần quan sát |
| --- | --- | --- |
| Client ↔ App A | Timeout, retry, client cancel | Request deadline, idempotency |
| App A ↔ Redis | Packet loss, reset, latency, partition | Redis GET/SET errors, breaker, fallback |
| App B ↔ Redis | Lỗi chỉ một instance | Không gây lỗi toàn ứng dụng |
| Redis primary ↔ replica | Replication delay/disconnect | Missing acknowledged writes sau promote |
| Redis node/process | Stop/restart, crash | Reconnect, discovery, failover, data loss |
| App ↔ DB/source | Source timeout/lag/overload | Load shedding, minVersion |
| Event relay ↔ JVM | Lost/delayed invalidation | Stale L1 và reconciliation |
| Redis keyspace | Targeted key loss, TTL expiry, logical cold | Source storm, selective warming |

**Một fault tại network layer khác với một cache miss:** Redis có thể giữ key nhưng App A không truy cập được. Test không được “sửa” network fault bằng `FLUSHALL`, vì đó sẽ tạo thêm sự cố khác.

## 3. Từ vựng test: HIT, MISS, ERROR, LOST và STALE

~~~text
HIT:
  Có entry usable theo key, tenant, schema, sourceVersion,
  authorization và freshness contract.

MISS:
  Không có entry usable; cache service trả kết quả miss hợp lệ.

CACHE_ERROR:
  Không xác minh được entry do timeout, network, serializer,
  authentication hoặc provider failure.

DATA_LOSS:
  Entry đã tồn tại nhưng nay không còn trong phạm vi test.

STALE:
  Entry còn nhưng không đáp ứng minVersion/hardDeadline/current rules.
~~~

| Tình huống | Không được tự suy | Nhánh hợp lệ |
| --- | --- | --- |
| Redis GET timeout | Key không tồn tại | Cache failure → bounded fallback/error |
| Redis GET returns nil | Product không tồn tại | Cache miss → authoritative load |
| DB returns not-found thành công | Lỗi mạng | Business `ABSENT`/404 theo policy |
| Caffeine L1 HIT v18 | v18 luôn mới | Check minVersion/permission khi cần |
| Redis restored value v17 | Value chắc chắn hợp lệ | Version/reconciliation gate |
| Redis primary changed | Toàn bộ keys nhất định đã mất | Verify replication/dataset theo topology |

Một số adapter cố ý chuyển cache GET error thành “không dùng cache”, nhưng test/metrics vẫn cần **phân loại lỗi** và bảo vệ source budget; không chuyển nó thành domain `ABSENT`.

## 4. Khung đánh giá: correctness, availability và resilience

| Mục tiêu | Câu hỏi test | Ví dụ oracle |
| --- | --- | --- |
| Correctness | Response có hợp lệ so với source commit không? | Không trả v18 khi request đòi minVersion=19 |
| Isolation | Tenant/user có nhận dữ liệu sai phạm vi không? | Tenant B không HIT value của A |
| Freshness | Stale fallback được phép bao lâu? | hardDeadline/epoch áp theo contract |
| Availability | Khi Redis down có trả lỗi hữu hạn hay timeout dây chuyền? | HTTP 200 hợp lệ hoặc 503 bounded |
| Load protection | Cache miss storm có phá DB không? | Source QPS ≤ recovery budget |
| Recovery | Bao lâu hệ thống trở về điều kiện ổn định? | RTO theo SLO đề ra |
| Data durability | Redis loss/failover có mất bản cache vừa ghi? | Quan sát số bản sao mất, đánh giá RPO |
| Operational visibility | Có phân biệt miss và error? | Metrics riêng, timeline có timestamp |

**Không được thiết kế test chỉ assert trạng thái HTTP**. Một hệ thống trả 200 nhanh nhưng sai tenant hoặc vượt ngưỡng source QPS không đạt yêu cầu. Ngược lại, một 503 có kiểm soát khi không thể xác minh quyền hiện hành có thể là hành vi đúng.

## 5. Mức thử nghiệm: từ unit đến fault injection thật

| Mức | Làm gì | Giới hạn |
| --- | --- | --- |
| Unit | Fake cache lỗi, mock loader timeout, verify fallback/metrics | Không chứng minh network/Redis behavior |
| Provider contract | Redis thật, serializer, TTL, reconnect | Không tự có failover topology |
| Spring integration | CacheManager, CacheErrorHandler, proxy, client config | Một JVM không chứng minh L1 độc lập |
| Multi-process | Hai Spring Boot JVM, Redis shared, DB test | Phải kiểm identity/topology |
| Topology failover | Sentinel/Cluster thật có fault controls | Tốn tài nguyên, cần isolated environment |
| Soak/chaos | Traffic mix, fault windows, recovery budget | Không thay deterministic correctness tests |

Ưu tiên **test tối thiểu có thể tái lập** cho từng đường lỗi. Sau đó mới chạy chaos dài với network failures thay đổi ngẫu nhiên; chaos một mình khó chỉ ra đúng race nào làm kết quả sai.

## 6. Định nghĩa điều kiện ban đầu và test ownership

Một test failover có ý nghĩa khi biết trước:

~~~text
App A và App B là hai process/JVM khác nhau.
Caffeine L1 A/B được warm theo fixture có chủ đích.
Redis topology đã healthy với primary/replica được quan sát.
DB chứa Product42 sourceVersion=18.
Redis chứa Product42 v18 theo serializer version hiện hành.
Outbox subscribers có trạng thái subscribed/reconciled.
Network faults và server processes thuộc môi trường test.
~~~

Mỗi run nên có `runId`, cache namespace, source fixtures và cách cleanup cụ thể. Không dùng dữ liệu cá nhân thật. Không dùng `FLUSHALL`, `SHUTDOWN`, network partitions hay kill node trên Redis dùng chung với người khác. Nếu test cần thao tác destructive, hãy dùng containers/instances được tạo riêng để có thể hủy an toàn.

### Mốc đo

Ghi ít nhất:

- `faultInjectedAt`: lúc harness xác nhận lỗi đã được áp.
- `firstClientErrorAt` và `lastClientErrorAt`, nếu có.
- `newPrimaryObservedAt` cho failover.
- `cacheClientRecoveredAt` khi Redis operations hoạt động lại.
- `sourceLoadBackToBudgetAt` và `apiP99StableAt`.

Các mốc giúp phân biệt **thời gian khôi phục kết nối** với **thời gian phục hồi hiệu năng khi cache đã cold**.

## 7. RTO, RPO và freshness không phải cùng một đại lượng

**RTO (Recovery Time Objective)** là mục tiêu thời gian khôi phục dịch vụ theo điều kiện đã công bố. Với data cache, nó có thể là thời gian API error rate/p99 quay về SLO hoặc thời gian Redis client khôi phục kết nối; cần nói rõ.

**RPO (Recovery Point Objective)** thường diễn tả mức mất dữ liệu theo thời gian có thể chấp nhận sau sự cố. Khi Redis chỉ là cache, mất vài phút cached values có thể chấp nhận vì nạp lại từ nguồn; **không đồng nghĩa** được phép mất vài phút transaction ở authoritative database.

**Freshness bound** giới hạn tuổi/version của result được trả. Một cache có RTO tốt vẫn có thể trả stale entry trái yêu cầu.

~~~text
Example contract:
  Redis reconnection target: <= 30 s.
  API p99 recovery target: <= 5 min.
  Source load during recovery: <= 1,500 reads/s.
  For requests with minVersion=19: never return v18.
  For public eventual catalog: stale grace <= 60 s, if allowed.
~~~

Đây là **thông số giả định**, không phải SLA áp dụng cho mọi hệ thống. Một test phải đánh giá từng mục tiêu riêng.

## 8. Các lớp thời gian và giới hạn request

Một API timeout 500 ms không nên chờ Redis 400 ms rồi retry 400 ms, mới gọi source 600 ms. Test cần overall deadline và budgets:

~~~text
HTTP deadline: 500 ms
Redis first attempt: <= 30 ms
Redis retry: at most 1, only if budget remains
Source bulkhead wait: <= 20 ms
Source load: bounded by remaining deadline
Cache PUT: best-effort policy only when business permits
~~~

Kiểm:

1. **Total elapsed** có upper bound với tolerance hợp lý, không yêu cầu nanosecond chính xác trên CI.
2. Retry attempts ≤ budget.
3. Source permits/in-flight futures được giải phóng khi timeout/cancel.
4. Không lưu `ABSENT` hay partial value do loader fail.
5. Không để request hết hạn hoàn tất muộn rồi publish snapshot thấp version hiện hành.

### Một lỗi quan trọng: timeout nhưng operation có thể đã thành công

Redis SET hoặc database write timeout tại client **không chứng minh server chưa áp lệnh**. Khi retry phải có idempotency/version-aware semantics. Ví dụ Redis `SET` cũ hoàn tất trễ có thể ghi đè bản mới; đường PUT/evict cần fencing/atomic compare khi correctness yêu cầu.

## 9. Harness kiểm thử: tối thiểu hai JVM và Redis cô lập

Một `@SpringBootTest` có 20 threads vẫn có **một** Caffeine heap. Để kiểm client A mất mạng nhưng B không mất, hoặc kiểm L1 A còn value trong khi L1 B cold, cần hai tiến trình độc lập:

~~~mermaid
flowchart TB
    H[Test harness] --> A[App A JVM]
    H --> B[App B JVM]
    A --> LA[(L1 A)]
    B --> LB[(L1 B)]
    A --> PA[Toxiproxy A]
    B --> PB[Toxiproxy B]
    PA --> R[(Redis test)]
    PB --> R
    A --> D[(Postgres test)]
    B --> D
    H -. toxic latency / reset / disable .-> PA
    H -. stop / restart on isolated host .-> R
~~~

Trong môi trường kiểm thử, có thể dùng Docker Compose hoặc Testcontainers để chạy hai Spring Boot application containers, Redis và PostgreSQL riêng. **Testcontainers tạo Redis/Postgres trong một Spring context không tự tạo hai app JVM**; nếu muốn test sự khác biệt A/B phải khởi động hai application processes thật.

### Yêu cầu của harness

1. HTTP port App A/B riêng, có `instanceId` và `cacheInstanceId` khác nhau.
2. Cùng nguồn có thẩm quyền và Redis L2 test nhưng **L1 riêng**.
3. Có endpoints/test hooks an toàn để lấy counters, ghi fixture, chặn loader và điều khiển lỗi.
4. Traffic được định tuyến **trực tiếp A/B**, không vô tình qua load balancer chỉ chọn A.
5. Có cách xác nhận Redis topology healthy trước khi fault, không chỉ port 6379 đang mở.
6. Có cleanup trong `finally` và test deadline, không để proxy/network fault còn tác dụng lên test sau.

Nếu ứng dụng dùng Redis Sentinel hoặc Redis Cluster trong production, ngoài test đơn giản trên Redis standalone phải có **bộ test trên topology tương ứng** để xác nhận discovery, failover và lỗi hash slots.

## 10. Toxiproxy để tiêm lỗi kết nối một cách có kiểm soát

`Toxiproxy` là công cụ proxy network có khả năng giả lập delay, timeout, bandwidth limit, packet slicing và cắt kết nối theo capabilities/version hỗ trợ. Trong Testcontainers, nó giúp thay đổi kết nối **App A → Redis** mà vẫn giữ kết nối **App B → Redis** khỏe.

Một cấu trúc giả mã:

~~~text
Start isolated Redis container and toxiproxy container.
Create TCP proxy redis-A: App A -> Redis.
Create separate TCP proxy redis-B: App B -> Redis.
Configure App A Redis client to use redis-A endpoint.
Configure App B Redis client to use redis-B endpoint.

Test:
  1. Warm K in Redis and L1 A/B according to fixture.
  2. Apply network toxic only to redis-A.
  3. Call A and B directly with separate HTTP clients.
  4. Observe Redis failures/fallback on A, healthy operations on B.
  5. Remove toxic in finally; await health/reconciliation.
~~~

Đây là **harness protocol**, không phải cấu hình YAML áp trực tiếp. Tên toxic, API tạo proxy, mapped port và việc hỗ trợ độc lập inbound/outbound phải đối chiếu phiên bản Toxiproxy/Testcontainers thực tế. Nếu traffic của App A đi qua connection pool đã mở từ trước, fault phải thực sự áp trên **đường kết nối đang dùng**; test cần đo lỗi/latency để xác nhận đã tiêm thành công.

### Chọn toxic theo hiện tượng cần test

| Fault | Tác động cần quan sát | Chú ý |
| --- | --- | --- |
| Latency +100 ms | Redis p99 tăng, request deadline | Không giả định mọi query latency đúng 100 ms |
| Timeout/blackhole | Client chờ đến timeout | Có thể còn socket cũ trong pool |
| Connection reset | Lettuce reconnect và pending commands | Một số request có thể đã gửi tới server |
| Intermittent cut | Retry amplification, breaker flapping | Cần seed/lịch fault tái lập |
| Bandwidth limit | Serialization payload lớn chậm | Không quy thành DB latency |
| One-way disruption | Response mất nhưng server đã xử lý request | Tình trạng completion ambiguous |

**Chỉ gắn toxic lên connection của test run**. Không thay đổi network của máy tính hoặc cluster dùng chung để tạo fault.

## 11. Fault timeline phải có xác nhận áp lỗi

Nhiều test “cắt Redis” nhưng client vẫn hit Caffeine L1, nên **không có lệnh Redis nào chạy**; test pass mà chưa hề quan sát fault.

Ví dụ timeline:

~~~text
T0: Redis healthy, key K exists in L2; App A L1 for K cleared.
T1: Inject network blackhole on A -> Redis.
T2: Confirm a probe GET through A's Redis client times out.
T3: Issue HTTP GET K to A.
T4: Record cache GET error, fallback source load/error,
    source permit count, p95/p99 and response version.
T5: Restore connection; confirm client reconnects.
T6: Repeat GET K and verify correct cache/source path.
~~~

T2 rất quan trọng: nếu không chứng minh Redis request bị ảnh hưởng, test chỉ tạo một **giả định**. Khi cần test L1 HIT trong Redis outage, đó là một test khác: cho phép A L1 warm nhưng vẫn xác nhận proxy đã lỗi qua một key test khác.

### Không đồng nhất fault start với error start

Fault có thể được tiêm ở T1 nhưng request đầu tiên không chạm kết nối lỗi cho tới T3. Tương tự, Redis có thể reconnect tại T5 nhưng pool còn request cũ đang timeout; đo recovery dựa trên **người dùng và source metrics**, không chỉ nút điều khiển proxy đã bật lại.

## 12. Test A — Latency tăng, request vẫn có deadline

~~~text
Given:
  Redis GET normally takes a few milliseconds.
  App A L1 empty for K, Redis L2 has valid v18.
When:
  Inject 300ms Redis response latency for App A only.
  Send GET K with an overall 250ms request deadline.
Then:
  A finishes with a bounded result/error per policy.
  A does not wait Redis + source + retries beyond budget.
  B remains healthy and reads same Redis value normally.
  No background retry publishes a stale value after deadline.
~~~

Test nên kiểm **actual elapsed time với tolerance CI** và số attempts, chứ không assert chính xác một thời điểm đến microsecond. Nếu policy cho phép trả stale L1, tạo fixture L1 chứa entry trong hardDeadline; nếu đã hết hardDeadline thì không thể lấy nó làm HIT chỉ để đạt availability.

### Biến thể soft/hard TTL

Một entry còn tồn tại ở L1, soft TTL đã hết nhưng hardDeadline chưa hết. Khi Redis chậm, application có thể trả stale trong **grace** nếu contract cho phép. Nhưng với request `minVersion=19` và cached version 18, vẫn phải reject. Tách hai tests để không che freshness bug bằng latency assertions.

## 13. Test B — Mạng Redis bị cắt hoàn toàn, DB vẫn khỏe

~~~text
Given:
  A's L1 cold; B's L1 warm P18.
  Redis dataset still intact but A cannot connect.
When:
  Disable A -> Redis proxy, keep B -> Redis healthy.
  Send GET K to A and B.
Then:
  A marks CACHE_ERROR (not CACHE_MISS/ABSENT).
  A uses source fallback only if source permit/deadline allows,
    otherwise bounded 503 (or specified API error).
  B returns valid L1 HIT under consistency contract.
  DB total QPS remains within cluster recovery budget.
~~~

Khi mở proxy lại, không tự giả định keyspace Redis rỗng; thử L2 HIT. **Network outage không phải data-loss signal**. Nếu client app tự chạy `FLUSHDB` khi reconnect, test phải fail ngay cả khi sau đó GET vẫn trả đúng result từ database.

## 14. Test C — Redis network lỗi, source cũng lỗi

Một lỗi thường bị che:

~~~text
Redis GET -> timeout.
Repository load -> timeout.
Service catches both, returns Optional.empty().
Controller returns HTTP 404 and negative-caches ABSENT.
~~~

Đây là **sai nghĩa dữ liệu**. Test phải assert:

1. Không trả domain 404 chỉ dựa trên lỗi hạ tầng.
2. Không tạo negative cache entry hay result rỗng giả.
3. Request được fail-closed/trả 503 hoặc fallback **thực sự hợp lệ** theo business contract.
4. Sau khi Redis/source hồi phục, request sau có thể nạp dữ liệu đúng.
5. Retry/circuit breaker không gây thác lũ nguồn.

Một cache outage kéo theo DB outage có thể buộc giảm availability; đừng sửa bằng **invented success** hay “mặc định không có dữ liệu”.

## 15. Test D — Timeout của Redis SET không xác nhận lệnh thất bại

~~~mermaid
sequenceDiagram
    participant A as App A
    participant P as Network proxy
    participant R as Redis
    A->>P: SET K P18 EX 300
    P->>R: Forward command
    R-->>P: OK
    P--xA: Drop response
    Note over A: Client sees timeout, server may have P18
    A->>R: Retry / conditional publication?
~~~

Oracle cần phân biệt **khả năng thực thi lệnh** và **kết quả quan sát từ client**. Nếu cache là best-effort, source value có thể được trả, nhưng application không được coi timeout là “Redis chắc chắn không có key”. Nếu retry, không được ghi lùi P18 sau khi writer khác đã cập nhật P19.

### Dạng test

- Tạo response-drop sau khi lệnh đã tới server bằng fault hook/proxy thích hợp; không chỉ ngắt kết nối trước khi gửi.
- Đọc Redis trực tiếp từ control client (đường không bị fault) để xác minh eventual key state.
- Commit P19 ở đường song song; kiểm P18 retry không overwrite current P19.
- Thử nhiều lần với định nghĩa idempotent/version-safe PUT.

Một test chỉ inject `RedisConnectionException` tại mock trước khi gửi SET **không mô phỏng ambiguous success** này.

## 16. Test E — Client reconnect sau Redis process restart

Redis process restart khác network partition: server đóng connections, tạo lại process, có thể phục hồi dataset từ persistence hoặc bắt đầu rỗng tùy cấu hình.

~~~text
Given:
  Test-owned Redis with known persistence policy.
  App A/B connections warm and cache K populated.
When:
  Stop Redis process/container; observe failures.
  Restart the same test Redis service.
Then:
  Selected client recovers connection within bound.
  In-flight commands complete/fail with bounded behavior.
  App does not treat reconnect as proof all keys exist.
  Missing keys cause bounded source loads, not a flood.
  Valid L1 entries obey freshness and minVersion.
~~~

Test phải biết **data retention mode**. Persistence disabled có thể làm keyspace rỗng; persistence enabled phụ thuộc snapshot/AOF/replication. Không mặc định mọi key đều còn hoặc đều mất.

### Giải phóng tài nguyên

Sau restart, đo connections, pending commands, thread pool/heap, request queue và timeout counters. Driver reconnect thành công nhưng **giữ hàng nghìn pending futures cũ** vẫn làm API suy thoái. Test lặp stop/restart nhiều lần để tìm connection/resource leak, không chỉ một chu kỳ thành công.

## 17. Redis Sentinel: failover cần Sentinel thật

Redis Sentinel theo dõi primary/replicas và điều phối failover khi thỏa điều kiện topology, quorum và cấu hình. Client cần biết **master service name** và Sentinel endpoints; test chỉ kill Redis standalone **không chứng minh rediscovery**.

Một test Sentinel cần primary, replica và số Sentinel processes/quorum phù hợp với điều kiện bầu chọn. Test topology có thể nhỏ hơn production nhưng phải thật sự có khả năng failover; bổ sung rehearsal gần production nếu topology khác đáng kể.

~~~mermaid
sequenceDiagram
    participant H as Harness
    participant A as Spring Boot App
    participant S as Sentinels
    participant P as Old primary
    participant R as Replica
    H->>A: GET K, healthy
    H--xP: Stop primary process
    S->>S: Detect failure and elect leader
    S->>R: Promote replica
    A->>S: Rediscover current primary
    A->>R: Retry permitted commands
    R-->>A: Value or MISS
    H->>A: Verify correctness and recovery
~~~

Node được thăng cấp có thể thiếu **một số writes old primary đã ACK** do replication lag. Đó là cache data loss theo topology, **không có nghĩa database đã mất record**. Application cần nạp lại đúng từ nguồn và không trả stale value trái minVersion/current revision.

## 18. Test F — Sentinel failover giữa lúc GET

~~~text
Given:
  DB source holds Product42 v18.
  Redis primary/replica healthy; K available.
  App A L1 cold for K.
When:
  Harness stops primary while A GET K.
  Sentinels promote replica, client discovers new primary.
Then:
  Request may produce bounded failure or valid value.
  No infinite hang/retry storm/false 404.
  Later requests reach correct new primary.
  Version, tenant and hardDeadline remain correct.
  Measure recovery from user perspective.
~~~

Chạy các biến thể:

- Fault trước Redis GET.
- Fault sau gửi request nhưng trước reply.
- Fault sau Redis HIT nhưng trước khi promote value lên L1.
- Fault khi source fallback đang chạy.
- HTTP request đã hết deadline nhưng background load còn đang chờ.

Không viết test bắt buộc mọi GET giữa failover phải HTTP 200; availability contract có thể cho 503 hữu hạn. Đích là **bounded behavior và correctness**.

## 19. Test G — Redis write ACK nhưng replica chưa nhận

Kịch bản quan trọng cho RPO:

~~~text
T1 DB source commits Product42 v19.
T2 App A SET K=P19 to old Redis primary.
T3 Old primary replies OK.
T4 Fault creates replica replication lag/partition.
T5 Old primary fails; replica lacking P19 is promoted.
T6 New primary may show K missing or older P18.
~~~

Điều phải test:

1. Replication state thật trước failover, **không chỉ giả định replica lag**.
2. Sau promote, kiểm key có thể MISS/P18; **không buộc test phải mất write nếu replication đã kịp**.
3. Application không trả P18 cho `minVersion=19`; dùng source/version gate.
4. Nếu K MISS, loader theo source budget, nạp ra P19.
5. Báo cáo phân biệt **Redis cache data loss** và **database commit durability**.

Muốn deterministic, phải **giữ replica chưa nhận write và xác minh điều kiện đó qua test control plane** rồi mới gây lỗi old primary. Nếu không xác minh được replication lag, đây chỉ là chaos observation, không phải assertion chắc chắn mất write.

## 20. `WAIT`, ACK và kỳ vọng độ bền

Redis hỗ trợ `WAIT numreplicas timeout` để đợi một số replicas xác nhận đã nhận writes trên connection theo semantics lệnh:

~~~redis
SET cache:product:42:v19 "encoded-result" EX 300
WAIT 1 100
~~~

Phải đọc **số replicas đã ACK** trả về bởi `WAIT` và so với ngưỡng. Timeout không đồng nghĩa không replica nào nhận. Quan trọng:

- `WAIT` **không tạo strongly consistent Redis và không cam kết zero data loss** trong mọi failover.
- Replication ACK và durable persistence xuống disk là guarantees khác nhau.
- Lệnh cần chạy trên đúng connection/topology mà driver hỗ trợ.
- Redis là cache, vẫn cần source version/freshness guard và authoritative DB.

Test so sánh không đợi replication, `WAIT` báo đủ replica và `WAIT` timeout, nhưng không tuyên bố “đã WAIT thì mọi promote chắc chắn giữ key”.

## 21. Redis Cluster: failover theo hash slot

Redis Cluster phân bố keys theo **hash slots**. Một master lỗi có thể ảnh hưởng slots của master đó, trong khi masters khác tiếp tục hoạt động tùy cluster state/configuration:

~~~mermaid
flowchart TB
    A[Apps with cluster-aware client] --> M1[Master 1 slots X]
    A --> M2[Master 2 slots Y]
    A --> M3[Master 3 slots Z]
    M1 --> R1[Replica 1]
    M2 --> R2[Replica 2]
    M3 --> R3[Replica 3]
~~~

### Test cần cố định key/slot

1. Chọn key K1 thuộc slot ở master 1.
2. Chọn K2/K3 ở masters khác.
3. Warm keys, ghi slot mapping và source versions.
4. Gây lỗi master 1 trong cluster test.
5. Kiểm behavior của **affected slots** và **unaffected slots** riêng.
6. Kiểm client refresh cluster topology, xử lý `MOVED`/`ASK` theo điều kiện cluster và retry budget.

Không giả định mọi Redis Cluster test chỉ cần ba standalone Redis processes. Redis Cluster failover cần masters/replicas và điều kiện có hiệu lực; ba processes độc lập không phải Redis Cluster.

### Khi failover không thể hoàn thành

Không đủ replicas/quorum, mất nhiều masters hoặc network partition có thể khiến Cluster **không phục vụ được một phần hoặc toàn bộ requests** tùy configuration. Test phải cho phép bounded error/fail-closed, chứ không ép một thao tác failover bất khả thi thành thành công và bỏ qua kết quả không đạt.

## 22. Test H — Một hot key biến mất khỏi Redis

Một key được 40% requests sử dụng, Redis `DEL` key đó nhưng Caffeine một số JVM còn value:

~~~text
Given:
  K_HOT in Redis and L1 A, not in L1 B.
  Product sourceVersion=18.
When:
  DEL only K_HOT from Redis test namespace.
  Send 100 concurrent GET K_HOT via A and B.
Then:
  A can return valid L1 HIT within contract.
  B sees L2 MISS and load via bounded source path.
  All results have correct sourceVersion/tenant.
  Source loads fit specified coalescing policy.
~~~

Không assert chỉ **một** DB load cho toàn cluster nếu hệ thống chỉ có Caffeine per-JVM single-flight. Nếu dùng distributed coordination, test phải chứng minh owner/lease timeout, bounded wait và failure cleanup.

### Mất key có thể là eviction hợp lệ

Redis có thể loại key trước TTL theo maxmemory policy; Caffeine cũng vậy. Test không nên coi “key mất trước TTL” tự động là Redis bug. Điều cần kiểm là **đường MISS đúng, nguồn không bị quá tải và kết quả tải lại đúng version**.

## 23. Test I — Mất một nhóm keys hoặc một shard

Trong Redis Cluster, chọn keys nằm trên slots của master bị ảnh hưởng và nhóm đối chứng trên masters khác:

~~~text
AFFECTED = {K1, K2, K3...} on affected slots.
CONTROL  = {J1, J2, J3...} on healthy slots.

When affected node/shard becomes unavailable:
  affected operations may error/fail over/miss;
  control operations are observed separately;
  fallback source load is bounded by cluster budget.
~~~

Nếu chỉ xóa 100 keys trong Redis standalone, test đó **mô phỏng partial key loss**, không chứng minh routing/slot ownership của Redis Cluster. Đặt tên test đúng với fidelity.

### Mất logic do đổi namespace

Deploy đổi prefix `products:v2:` sang `products:v3:`. Redis vẫn giữ v2 bytes nhưng v3 toàn MISS. Đây là **logical cold cache**, không phải physical data loss. Test rolling deployment:

- V3 không đọc nhầm value/schema/rules v2.
- V3 có cold-start/source admission budget.
- Redis memory có headroom khi v2 và v3 cùng tồn tại.
- Cleanup old namespace không làm hỏng rollback contract.

## 24. Test J — Toàn bộ Redis logical cache cold

~~~text
Given:
  12 independent App instances, some valid L1 entries.
  Redis L2 contains 50,000 synthetic keys.
  DB safe recovery budget = 1,500 loads/s.
When:
  Clear only test-owned cache namespace/dataset.
  Send realistic hot/cold traffic mix to apps.
Then:
  Redis L2 misses rise; remaining valid L1 hits continue.
  Actual source loads/concurrency stay within budget.
  Responses remain version/tenant/freshness correct.
  Live traffic has priority over warming.
  Redis evictions, DB p99 and API errors stabilize.
~~~

**Không dùng `FLUSHALL` trên Redis dùng chung.** Với container test sở hữu toàn bộ instance, có thể xóa dataset sau khi xác nhận safety. Với persistent namespace, xóa theo manifest owned keys/batch thay vì pattern không giới hạn.

### Reconnect khác warm

Sau restart/failover, `PING` trả `PONG` chỉ chứng minh kết nối, không chứng minh keyspace còn. Ghi **hai mốc**: Redis kết nối được và source/API p99 quay về ngân sách.

## 25. Công thức tải nguồn sau mất cache

Gọi \(Q\) là request rate, \(h_1\) là L1 hit probability, \(h_2\) là L2 hit probability **có điều kiện trên L1 miss**, \(m\) là số source loads trung bình mỗi miss chưa gộp:

\[
Q_{\mathrm{source}}\approx Q(1-h_1)(1-h_2)m
\]

Ví dụ \(Q=20{,}000\) requests/s, \(h_1=0.70\), \(h_2=0.85\), \(m=1\):

\[
Q_{\mathrm{source,normal}}
=20{,}000\times0.30\times0.15=900\ \mathrm{loads/s}
\]

Nếu Redis L2 cold (\(h_2\to0\)) nhưng L1 còn warm:

\[
Q_{\mathrm{source,cold\ L2}}
\approx20{,}000\times0.30=6{,}000
\]

Nếu L1 cũng cold vì pod restart, tải có thể gần **20.000 source loads/s** trước coalescing/admission. Đây chỉ là mô hình: retries, batch/fan-out, cache errors và duplicate computations làm tải thực khác.

### Kiểm đúng thứ phải đo

Đếm **actual loader executions và DB queries** trên mọi JVM, không suy từ HTTP request count. Khi single-flight gộp 20 requests cùng key, số HTTP misses khác số DB calls; nếu một loader thực hiện nhiều SQL statements, DB load có thể lớn hơn loader count.

## 26. Global source budget: per-key single-flight chưa đủ

Một key hot mất thì per-key coalescing giảm duplicate work. Nhưng 10.000 unique keys cùng mất vẫn có thể tạo **10.000 distinct loads**.

~~~text
DB recovery safe load = 1,500 loads/s.
20 pods each configured local limiter = 1,000 loads/s.
Potential aggregate = 20,000 loads/s.
~~~

Local limiter không phải global limiter. Chia cap bảo thủ \(1500/20=75\) loads/s/pod theo số replicas tối đa hoặc dùng global token budget/controller, luôn có local-safe cap khi coordination outage.

### Test cần assert

1. **Rate budget:** source load starts trong time window.
2. **Concurrency budget:** in-flight source calls.
3. **Queue budget:** callers đợi permit và bounded wait.
4. **Overall deadline:** error/fallback có giới hạn.
5. **Priority:** live critical traffic ưu tiên warm job.
6. **Backpressure:** overload tạo bounded 503/response phù hợp, không tràn heap/thread pool.

Đo tổng từ tất cả instances, không chỉ App A.

## 27. Test K — Caffeine L1 cold vì JVM restart

~~~text
T0: A/B each have their own L1 entries, Redis L2 warm.
T1: Restart App A only.
T2: App A L1 cold, App B L1 still warm.
T3: GET K through A -> L2 HIT, no source load.
T4: GET K through B -> L1 HIT, no Redis GET if local-first.
~~~

Nếu Redis cũng cold, T3 sẽ load nguồn. Chạy test matrix:

| Caffeine | Redis L2 | Expected path |
| --- | --- | --- |
| App A restart | Warm | A L1 MISS → Redis L2 HIT |
| App B stays up | Warm | B L1 HIT theo TTL/version |
| App A restart | Cold | A L1/L2 MISS → bounded source load |
| Rolling restart all apps | Cold | Limit simultaneous startup and source QPS |

`CompositeCacheManager` không tự tạo pipeline L1→L2; test chỉ có ý nghĩa nếu ứng dụng thực sự có **dual-tier read-through adapter**.

## 28. Test L — Negative cache mất, nguồn có thể bị quá tải

Nhiều clients hỏi các IDs không tồn tại. Trước sự cố, Redis có negative entries `ABSENT` với TTL ngắn; sau full loss, DB phải đọc lại.

~~~text
Given:
  10,000 repeated lookup requests for nonexistent IDs.
  Source confirms ABSENT for those keys.
When:
  Delete only negative-cache namespace in test Redis.
Then:
  First misses load source under concurrency/QPS budget.
  Subsequent accesses use tagged ABSENT if policy permits.
  No Redis timeout/DB timeout becomes ABSENT.
  INSERT of a previously absent ID invalidates negative result.
~~~

Không coi `GET Redis returned nil` là chứng cứ business not-found. Negative-cache result nên chứa sourceVersion/generation hoặc được invalidated theo INSERT contract. Test thêm **random invalid keys** để xem admission và rate limits có chống keyspace abuse.

## 29. Test M — TTL wave sau khi warm cache

Một recovery job nạp 30.000 keys cùng TTL 10 phút trong khoảng rất ngắn. 10 phút sau, keys có thể hết hạn gần nhau và tạo **đợt tải nguồn thứ hai**.

### Test có hai giai đoạn

~~~text
Phase 1:
  Redis cold; warm hot keys under source budget.
  Measure recovered hit rate and source QPS.

Phase 2:
  Advance test time or observe TTL windows.
  Traffic continues as warmed keys expire.
  Measure whether source QPS spikes again.
~~~

Giảm rủi ro bằng staggered warm, TTL jitter **không vượt hard freshness deadline**, rate-limited refresh, hot-key admission và shared source budget. Caffeine có thể inject custom `Ticker`; Redis TTL cần test với thời gian server thực hoặc controlled test environment, không giả vờ Java fake clock tự đổi Redis server clock.

## 30. Spring Boot: kiểm CacheManager và lỗi mạng qua proxy thật

Trong Spring Cache, `@Cacheable` được xử lý bởi interceptor khi gọi **Spring-managed bean qua proxy**. Unit test tạo `new ProductService()` không chứng minh GET đi Redis, không test serializer hay fallback.

~~~java
@Service
class CachedCatalogReader {
    private final ProductRepository source;

    CachedCatalogReader(ProductRepository source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "catalogById", key = "#p0")
    public VersionedProduct find(ProductKey key) {
        return source.findRequired(key);
    }
}
~~~

Snippet cần imports và DTO/repository types. Test:

~~~text
Given @EnableCaching active, correct CacheManager wired.
Given App A cache empty, DB fixture Product P18.
When invoke Spring-managed cachedReader.find(K) twice.
Then first MISS/loader, second HIT.
Then loader invoked once in sequential test.
Then tenant/sourceVersion correct.
~~~

Sau đó tiêm Redis fault **đúng connection đang dùng**, gọi key chưa nằm trong L1. Nếu không xác minh provider/proxy, test có thể pass vì repository mock trả P18 mà Redis chưa từng được đọc.

### L1 + L2 không tự hình thành từ hai managers

`CompositeCacheManager` chọn cache từ các managers theo thứ tự, không tự tạo cascade “Caffeine MISS → Redis HIT → Caffeine promotion”. Nếu production có dual-tier adapter, test phải gọi adapter thật; nếu chỉ dùng `RedisCacheManager` thì đừng gắn expectations L1 không tồn tại.

## 31. `CacheErrorHandler` phân biệt GET/PUT/EVICT

Một cấu hình mẫu:

~~~java
@Configuration
@EnableCaching
class CacheFailureConfig implements CachingConfigurer {
    private final CacheMetrics metrics;

    CacheFailureConfig(CacheMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException e, Cache c, Object key) {
                metrics.getError(c.getName());
                // Source fallback vẫn phải có budget.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException e, Cache c,
                    Object key, Object value) {
                metrics.putError(c.getName());
                // Source result có thể hợp lệ dù Redis SET fail.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException e, Cache c, Object key) {
                metrics.evictError(c.getName());
                throw e;
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException e, Cache c) {
                metrics.clearError(c.getName());
                throw e;
            }
        };
    }
}
~~~

Code minh họa cần imports và `CacheMetrics` do ứng dụng viết; kiểm phiên bản API `CachingConfigurer`. **Nuốt GET error không tự an toàn**: Redis outage có thể khiến mọi app cùng xuống DB và gây quá tải.

| Operation | Fault | Oracle |
| --- | --- | --- |
| GET | Redis timeout | Metric error, bounded source fallback hoặc 503 |
| PUT | Redis SET timeout | Source result đúng, không false 404 |
| EVICT | Redis DEL timeout sau DB commit | Alert/retry/version barrier; không che stale |
| CLEAR | Partial failure | Không báo xóa mọi key khi còn thiếu |
| Source loader | DB timeout | Không cache `ABSENT`/empty giả |

DB đã commit v19 nhưng Redis DEL fail có thể còn P18; **exception từ eviction không rollback DB transaction**. Với durability yêu cầu, cần outbox/reconciliation/version fence.

## 32. Lettuce và retry: đo attempts thay vì phỏng đoán

Spring Data Redis có thể dùng Lettuce theo cấu hình, nhưng reconnect, timeout, auto-retry và pending commands phụ thuộc driver/version/options. Bài test phải đo **đường thực sự được cấu hình**:

~~~text
Inject latency or connection reset.
Observe connection errors by category.
Count command attempts and retries by operation.
Record active connections and pending futures.
Confirm new primary discovery actually changes endpoint.
Measure overall HTTP time and failure category.
~~~

### Không mặc định mọi lệnh đều idempotent

- `GET` có thể retry trong deadline, nhưng tăng p99 khi fault kéo dài.
- `SET K V` lặp cùng value/version có thể idempotent trong bối cảnh đơn giản; retry cũ **không an toàn** nếu ghi đè giá trị mới.
- `INCR`, `LPUSH`, scripts có side effects và không thể mặc định retry không tạo trùng.
- `DEL` có thể retry trên cùng key, nhưng event ordering/stale repopulation vẫn cần version gate.
- Distributed lease cần owner/fencing token, không chỉ retry `SET NX`.

Test response-drop nên tạo tình huống **client không biết Redis đã xử lý lệnh hay chưa** và kiểm idempotency/version-safe publication, không chỉ đếm exceptions.

## 33. Serialize error sau failover hoặc rolling deploy

Redis có thể còn bytes DTO schema cũ:

~~~text
App v1 writes product cache schema v1.
App v2 reads the same key with incompatible schema v2.
Redis GET returns bytes; decoder throws or misinterprets data.
~~~

Đây không phải legitimate MISS trừ khi adapter có policy **reject old schema → invalidate/bounded reload**. Test:

1. Inject old-format entry vào namespace/schema thích hợp.
2. Gọi Spring-managed bean/adapter thật.
3. Không trả value sai tenant/version.
4. Kiểm exception classification và fallback/error policy.
5. Không retry deserialize một bad entry vô hạn.
6. Không mass-flush toàn Redis vì một namespace lỗi.

Không map deserialize exception thành `Optional.empty()` rồi trả 404. Phải tách cache error khỏi source-confirmed ABSENT.

## 34. Redis GET error khi có stale Caffeine L1

~~~text
Given L1 A has P18, softTTL expired but hardDeadline remains.
Given Redis L2 holds P19 or is unreachable.
When request minVersion=18 and stale grace is explicitly allowed:
  May serve P18 under contract.
When request minVersion=19:
  Must NOT serve P18, regardless of Redis outage.
~~~

Nếu Caffeine `expireAfterWrite` đã loại P18 đúng soft TTL, **không còn entry để serve stale**. Muốn hai mốc soft/hard, giữ envelope tới hardDeadline và tự kiểm metadata. Test inject `Clock`/`Ticker` phù hợp: Java fake clock không đổi thời gian TTL Redis server-side.

### Quyền truy cập không được suy từ cache hit

Nếu L1 có cached permission `ALLOW` cũ trong lúc nguồn authorization không truy cập được, ứng dụng có thể cần fail closed. Không dùng public catalog stale-grace policy cho thông tin riêng tư hoặc dữ liệu giao dịch có freshness contract chặt.

## 35. Multi-instance invalidation khi một JVM mất mạng

~~~text
T1 App A/B L1 contain Product42 P18.
T2 Cut B's invalidation subscriber connection only.
T3 Writer commits Product42 P19.
T4 Event delivered to A, missed by B.
T5 B reconnects; L1 B might still hold P18.
~~~

Test phải xác minh:

- Nếu request có `minVersion=19`, B không trả P18 cả trước reconnect.
- Nếu eventual contract cho phép stale window, B không vượt hardDeadline.
- B có reconciliation sau reconnect bằng durable event consumer, generation check hoặc bounded clear.
- Event v19 đến sau v20 không làm giảm watermark.
- Redis Pub/Sub thông thường không replay messages missed while disconnected.

**Event đến A không chứng minh B đã nhận.** Cần metrics/trace có instance IDs, epochs và consumer checkpoints.

## 36. Test race bằng barrier: loader v18 sau commit v19

Một lỗi nghiêm trọng:

~~~mermaid
sequenceDiagram
    participant H as Test harness
    participant A as App A loader
    participant DB as Authoritative DB
    participant B as Writer App B
    participant R as Redis
    H->>A: GET K, arm pre-publish barrier
    A->>DB: Read snapshot P18
    DB-->>A: P18
    A-->>H: Captured P18; blocked
    H->>B: Commit P19
    B->>DB: UPDATE + COMMIT v19
    B->>R: Invalidate/current generation v19
    B-->>H: Committed v19
    H->>A: Release loader barrier
    A->>R: Attempt to publish P18
    R-->>A: Reject/keep under old generation
    H->>B: GET K minVersion=19
    B-->>H: P19 or bounded error, never P18
~~~

**Đặt barrier sau source read**: nếu chặn trước DB SELECT, loader A có thể chỉ đọc P19 sau commit, test không thực sự đánh trúng stale-repopulation race.

### Điều kiện pass

1. A đã có P18 trước khi B commit.
2. B commit P19 thành công và source watermark=19.
3. Loader A hoàn tất muộn không ghi đè current P19 cache key.
4. Request minVersion=19 không trả P18, ngay cả nếu A/Redis có local P18.
5. Nếu dùng immutable versioned key `product:42:v18`, P18 có thể tồn tại ở key v18 nhưng không được chọn cho current v19.
6. Barriers có timeout và cleanup `finally`; không để test CI treo.

### Redis CAS cần thực sự atomic

Client-side `GET currentVersion` rồi `SET oldResult` tách hai commands **không có atomicity** khi writer khác xen vào. Có thể cần Redis Lua/conditional update hoặc generation fencing theo topology; Redis Cluster scripts/cross-slot constraints phải được kiểm thật.

## 37. Test thất bại từ source và failover cùng lúc

Cache failover xảy ra đúng khi database read replica cũng lag hoặc unavailable:

~~~text
T1 Redis primary fails; L1 for K expired.
T2 Redis client tries new primary, GET returns MISS.
T3 DB replica read returns P18.
T4 Request requires minVersion=19 after committed update.
~~~

Lỗi không thể giải bằng “Redis healthy lại”. Test phải xác minh:

- Loader kiểm sourceVersion, không PUT P18 vào cache như current result.
- Có route authoritative primary/chờ bounded replica watermark hoặc lỗi tạm khi không đạt.
- Source fallback đi qua bulkhead/deadline; không retry vô hạn.
- Nếu request không đòi RYW, eventual freshness window vẫn được tôn trọng.
- Negative cache `ABSENT` không được tạo từ timeout/replica lag không xác minh.

Một test **correctness pass nhưng source QPS vượt budget** chưa đạt resilience. Một test giữ QPS đẹp nhưng trả P18 trái minVersion cũng chưa đạt.

## 38. Mô hình trạng thái kiểm thử phục hồi

Thay vì test một lần failover rồi chờ `PING`:

~~~mermaid
stateDiagram-v2
    [*] --> BASELINE
    BASELINE --> FAULTED: verified injection
    FAULTED --> DEGRADED: cache errors or misses
    DEGRADED --> RECONNECTING: topology/network recovers
    RECONNECTING --> REWARMING: Redis operations healthy but cache cold
    REWARMING --> STABLE: SLO, versions, source budget healthy
    STABLE --> [*]
    RECONNECTING --> DEGRADED: retry/rediscovery fails
    REWARMING --> DEGRADED: DB overload or stale data
~~~

### Exit criteria cho từng pha

| Pha | Test oracle |
| --- | --- |
| BASELINE | L1/L2 hit rates ổn, DB QPS trong ngưỡng, seed versions đúng |
| FAULTED | Proxy/node fault được **xác nhận**, đúng scope |
| DEGRADED | 503/fallback bounded, không false 404/vi phạm minVersion |
| RECONNECTING | Client kết nối đúng primary/topology, không hung commands |
| REWARMING | Source load hạn chế, hot keys nạp có chủ đích |
| STABLE | API p99/errors, source QPS, Redis hit/eviction, current versions đạt ngưỡng trong observation window |

Định nghĩa **hysteresis/observation window** để test không PASS ngay một giây sau khi traffic tình cờ thưa. Nếu khả năng warm-up chỉ đạt 70% trong khi contract yêu cầu 90% traffic coverage, không nên coi “Redis PONG” là hoàn thành recovery.

## 39. Warm-up có ngân sách, không tạo thêm một đợt lỗi

Một job khôi phục Redis full loss cần ưu tiên hot keys:

~~~yaml
recoveryRun: test-redis-cold-001
sourceGeneration: catalog-241
keySchema: product-v3
budget:
  maxSourceLoadsPerSecond: 300
  maxSourceConcurrent: 20
  maxRedisWritesPerSecond: 500
  maxBytesToWarm: 104857600
  deadlineSeconds: 600
priority:
  - hot-product-details
  - category-first-pages
  - long-tail-lazy-only
stopWhen:
  dbP99MillisAbove: 250
  sourcePoolPendingAbove: 20
~~~

Đây là **manifest minh họa do ứng dụng định nghĩa**, không phải file YAML chuẩn của Redis hoặc Spring. Nó cần source version đáng tin và ownership/partitioning để không cho tất cả JVM chạy cùng batch.

### Test cần đo

- Tổng source loads từ warm + live + retries không vượt cluster budget.
- Worker dừng/giảm tốc khi DB p99/pool pending vượt điều kiện.
- Không warm old schema/source generation vào namespace hiện tại.
- Redis OOM/rejected write không tạo retry PUT storm.
- Sau worker restart, jobs idempotent và không nhân đôi các nguồn tải.
- Hot traffic coverage tăng; không ép warm toàn bộ long-tail keyspace.

Một workflow warm-up đã nạp 10.000 keys chưa chắc tốt hơn workflow nạp 500 hot keys nếu 500 keys đó chiếm phần lớn traffic.

## 40. Test bất biến bảo mật dưới failover và cache loss

Fault injection có thể khiến hệ thống vội vàng dùng cached auth decisions hoặc bỏ qua tenant key scope để giữ availability:

~~~text
User A had permission ALLOW v41.
Admin commits revoke v42.
Redis authorization cache failovers to a replica with old v41.
App B has local ALLOW v41.
Request after revoke reaches B.
~~~

Nếu contract yêu cầu thu hồi quyền ngay sau commit, B **không được trả protected data** chỉ vì Redis replica còn ALLOW. Test phải có trusted authorization epoch/gate hoặc fail closed, và verify nó vẫn chạy trên Spring cache HIT.

### Các lỗi không thể chấp nhận

- Redis miss/timeouts được chuyển thành quyền `ALLOW` mặc định.
- Caffeine L1 stale permission được coi fresh sau reconnect.
- Key bỏ tenant khiến app B HIT dữ liệu tenant A.
- Redis backup restore khiến user đã bị revoke được cấp quyền lại.
- Endpoint trả HTTP `304 Not Modified` để xác nhận reuse body cũ mà bỏ qua authorization.

Không dùng cùng stale fallback policy cho public catalog và quyền truy cập/giá giao dịch.

## 41. Ví dụ Java: Redis Testcontainer và lớp fault harness

Đây là **khung kiểm thử Redis đơn lẻ**, hữu ích để xác nhận serializer/TTL/reconnect trước khi chạy topology Sentinel/Cluster:

~~~java
@Testcontainers
@SpringBootTest
class RedisProviderContractTest {
    @Container
    static GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7-alpine"))
        .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry props) {
        props.add("spring.data.redis.host", redis::getHost);
        props.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    // Autowire Spring-managed reader/RedisTemplate/CacheManager.
    // Assert first MISS -> source load -> second HIT.
    // Inspect PTTL and serializer, then inject provider failures.
}
~~~

Cần dependency JUnit 5, Testcontainers, Spring Boot và imports phù hợp. `spring.data.redis.*` là thuộc tính minh họa cho Spring Boot version tương ứng. Pin Redis image/version và serializer tương thích production để kết quả có ý nghĩa.

### Điểm giới hạn

Một Redis standalone container **không** chứng minh Sentinel election, Cluster hash-slot failover hoặc hai JVM ứng dụng. Để test những điều đó:

1. Dùng Docker Compose/Testcontainers network có nhiều Redis processes đúng topology.
2. Chạy **hai ứng dụng Spring Boot processes** và route HTTP đến từng instance.
3. Dùng Toxiproxy hoặc network-level harness để tiêm fault riêng App A/B.
4. Có test-only controller/probe cho data version, Redis client state và source counters.
5. Khi muốn test Sentinel/Cluster failover, xác minh old/new primary/slot mapping bằng control client độc lập.

### Java barrier cho in-flight loader

~~~java
CountDownLatch snapshotRead = new CountDownLatch(1);
CountDownLatch releasePublish = new CountDownLatch(1);

CompletableFuture<VersionedProduct> oldLoad =
    CompletableFuture.supplyAsync(() -> {
        VersionedProduct old = source.readSnapshot("K"); // P18
        snapshotRead.countDown();
        awaitWithTimeout(releasePublish); // Test helper.
        return publishWithVersionFence("K", old);
    }, testExecutor);

assertTrue(snapshotRead.await(5, TimeUnit.SECONDS));
commitProductVersion19ViaOtherApp();
releasePublish.countDown();
assertNoStaleCurrentResult(oldLoad);
~~~

Các helpers là API kiểm thử giả định, cần triển khai dựa trên application/test ports; `awaitWithTimeout` nên xử lý InterruptedException và deadline. Bọc release/`ExecutorService.shutdownNow` trong `finally` để tránh test treo nếu assertion giữa chừng fail.

## 42. Observability và báo cáo kết quả fault injection

| Metric/tín hiệu | Nguồn | Ý nghĩa khi test |
| --- | --- | --- |
| `cache_l1_hit/miss` | Caffeine per JVM | Instance nào hot/cold |
| `cache_l2_hit/miss/error` | Redis adapter | L2 MISS khác GET failure |
| `redis_command_latency` | Client/Redis exporter | Delay, timeout, tail |
| `redis_reconnections` | Lettuce/client | Reconnect loops |
| `redis_primary_identity` | Sentinel/Cluster control client | Đã thực sự đổi primary? |
| `redis_role/replica_offset` | Redis per-node | Replication lag/data-loss context |
| `redis_cluster_slot_errors` | Cluster-aware client | Affected slots, redirects |
| `redis_evicted_keys/expired_keys` | Redis per-node | Partial loss do memory/TTL |
| `redis_used_memory/maxmemory` | Redis | Capacity pressure |
| `source_loader_invocations` | Repository adapter | Actual loader fan-out |
| `source_db_queries` | DB/driver | Một loader có thể nhiều SQL |
| `source_inflight/queue_wait` | Bulkhead/pool | Đang sát giới hạn nguồn? |
| `source_rejected_total` | Load shedding | Requests đã bị từ chối bảo vệ nguồn |
| `retry_attempts_total` | Client/source adapters | Retry amplification |
| `cache_put/evict_failures` | Adapter/ErrorHandler | Cơ chế ghi/invalidation đang lỗi |
| `cache_version_rejects` | Read gate | Stale bị chặn đúng? |
| `invalidation_consumer_lag` | Event pipeline | Pub/Sub/replay gap |
| `warm_success/bytes/coverage` | Warm controller | Recovery progress |
| `http_5xx/p95/p99` | API/Gateway | Tác động người dùng |
| `jvm_cpu/gc/heap` | App A/B | Retry/serialization pressure |

Tên metric mang tính minh họa; không giả định Spring/Micrometer/Redis exporter cung cấp sẵn đầy đủ. Cần tránh **high-cardinality labels** như raw key, user ID, email hay request ID trên metric counters; dùng protected trace/log có retention phù hợp cho debug chi tiết.

### Công thức hit rate đúng mẫu số

\[
h_1 = \frac{L1Hits}{L1Lookups}
\qquad
h_2 = \frac{L2Hits}{L2Lookups}
\]

Với pipeline L1 → L2, \(L2Lookups\) thường chỉ là những requests L1 miss và không bị bypass; vì vậy \(h_2\) là **conditional hit rate**. Không suy end-to-end hit rate bằng cách cộng trực tiếp hai tỷ lệ. Redis `keyspace_misses` cũng **không đếm L1 hits**.

### Timestamps và clock skew

Khi so mốc fault/primary failover giữa containers, lưu ý clock skew và metric scrape intervals. Dùng elapsed time/monotonic measurement trong cùng process khi có thể; khi ghép nhiều process dùng synchronization/tolerance rõ. Một alert xuất hiện muộn vì scrape period không có nghĩa fault tới muộn.

## 43. Ma trận kiểm thử chịu lỗi để đưa vào test plan

| Case | Fault injected | Điều kiện phải giữ | Các phép đo chính |
| --- | --- | --- | --- |
| A | Latency GET Redis chỉ App A | B không bị ảnh hưởng; deadline bounded | Redis p99, HTTP p99 |
| B | App A Redis connection reset | Cache ERROR, source fallback đúng | Error types, source QPS |
| C | Redis + source timeout | Không fake 404/ABSENT | Error response, negative puts |
| D | Redis SET response drop | Không ghi lùi version khi retry | Actual Redis value/version |
| E | Redis process restart | Driver reconnect, no hanging futures | Recovery time, pending commands |
| F | Sentinel primary stop during GET | Valid value hoặc bounded error | New primary ID, p99 |
| G | Sentinel replica lag then promote | minVersion gate, reload source | Replica offset, cache sourceVersion |
| H | Redis Cluster one master fails | Affected/unaffected slots tracked | Slot errors, redirects |
| I | Single hot key `DEL` | Bounded coalescing/source loads | Loader count, p99 |
| J | Partial shard/key loss | Không kết luận all keys lost | Per-shard hits/errors |
| K | Logical namespace change | Cold start không đọc schema cũ | Source loads, memory |
| L | Full cache namespace loss | Recovery budget/priority | DB QPS, queue, warm coverage |
| M | A JVM restart | L1 A cold, B L1 unaffected | L1/L2 hit deltas |
| N | Negative entries lost | Không cache timeout thành ABSENT | Not-found vs errors |
| O | Warm TTL wave | Không tạo second source storm | DB QPS over TTL window |
| P | Cache GET error handler | Bounded source fallback | GET error count, permits |
| Q | Cache PUT timeout | Source result correct | PUT errors, response version |
| R | Cache EVICT timeout | No silently stale current read | Outbox/epoch/version |
| S | Subscriber B offline | Reconciliation or valid fail closed | B consumer lag, stale rejects |
| T | Loader P18 finish after commit P19 | P18 not current | Redis CAS/fence outcome |
| U | DB replica lag during Redis failover | RYW not broken | minVersion rejects |
| V | Redis restored old snapshot | No old data served against policy | Restore fence/reconciliation |
| W | 20 pods cold simultaneously | Global source cap | Total DB loads, HTTP 503 |
| X | Authorization epoch old after failover | No stale ALLOW access | Authz checks/rejects |

### Phân biệt expected transient errors với test failures

Trong khoảng failover, một số 503/timeout **có thể được phép** theo availability contract nếu bounded và có retry-safe semantics. Nhưng **sai tenant, permission, sourceVersion hoặc cache-as-ABSENT giả** phải là correctness failure ngay cả khi HTTP error rate thấp. Báo cáo cần ghi expectation của từng case từ trước, không đổi tiêu chí sau khi nhìn kết quả.

## 44. Case study: Redis chuyển nút thành công nhưng API vẫn gặp sự cố

**Bối cảnh giả định:** nền tảng catalog chạy 16 Spring Boot JVM, mỗi JVM có Caffeine L1; Redis Sentinel L2 gồm primary và replicas; PostgreSQL là nguồn có thẩm quyền. Một sản phẩm có `sourceVersion=18` đang cached. Database đã commit update lên v19, nhưng Redis replica vẫn thiếu cập nhật mới trước khi primary hỏng.

~~~text
Traffic: 12,000 GET requests/s.
Normal L1 HIT: 70%.
Normal L2 conditional HIT: 90%.
Safe DB read budget: 1,200 loads/s.
HTTP p99 SLO during normal operations: 150ms.
Redis failover recovery objective: defined separately.
~~~

### Trước lỗi

\[
Q_{\mathrm{source,normal}}
=12{,}000(1-0.70)(1-0.90)
=360\ \mathrm{loads/s}
\]

Ứng dụng và database còn headroom. Test baseline ghi caches warm, old Redis primary ID, replica offsets, DB v19 commit watermark và metrics trên tất cả JVM.

### Chuỗi diễn biến

~~~text
10:00:00 DB commit Product42 P19.
10:00:01 Redis old primary accepted SET P19, replica lagged.
10:00:02 Fault harness stops old Redis primary.
10:00:04 Redis Sentinels begin failover and clients reconnect.
10:00:09 New primary responds to GET; dataset partly cold.
10:00:10 Redis GET for some keys MISS or return older versions.
10:00:11 Many JVMs perform source loads simultaneously.
10:00:12 DB QPS/pool wait rises; API p99 and 5xx worsen.
10:01:00 Redis PING stable, but DB still overloaded.
~~~

Các mốc là **giả định minh họa**, không phải thời gian failover điển hình. Phải đo mốc thật từ fault harness, Redis topology và client metrics.

### Những kết luận sai từ một test ngắn

**“Failover pass vì PING thành công”:** sai, vì API vẫn có thể đang cold và DB quá tải. **“SET đã OK nên P19 chắc chắn còn”:** sai khi replication asynchronous. **“Có Caffeine HIT thì luôn an toàn”:** sai khi request đòi minVersion=19 nhưng L1 còn P18. **“Thêm pod để giảm p99”:** không chắc; pod mới có L1 cold và có thể đẩy thêm tải xuống DB.

### Thiết kế thí nghiệm có giá trị

1. **Control run:** không lỗi, đo normal L1/L2 hit, source QPS, API p99.
2. **Network-only run:** cắt App A → Redis, giữ Redis dataset/primary nguyên; xác minh lỗi GET thay vì MISS.
3. **Sentinel failover run:** stop old primary, xác minh actual promotion và rediscovery; đo rejected/timeouts theo từng phase.
4. **Replication lag run:** kiểm snapshot v18 ở replica trước promote; assert minVersion=19 không nhận P18.
5. **Cold-cache run:** xóa chỉ test-owned dataset, đo source QPS khi \(h_2\to0\).
6. **Combined run:** failover + cold keys + rolling JVM restart để kiểm load protection.
7. **Recovery run:** warm hot keys theo ngân sách, theo dõi observation window đủ dài để phát hiện TTL wave.

### Khả năng source load tăng

Nếu sau failover Redis L2 gần như cold và L1 vẫn hit 70%:

\[
Q_{\mathrm{source}}
\approx12{,}000(1-0.70)=3{,}600\ \mathrm{loads/s}
\]

Đây là **gấp ba lần** safe DB budget 1.200/s dù một số Caffeine L1 còn warm. Test phải đặt source rate/concurrency cap toàn cụm, bounded queue và live priority; phần tải không phục vụ được có thể trả 503 có kiểm soát.

### Tiêu chí đánh giá case study

| Hạng mục | Pass | Fail |
| --- | --- | --- |
| Correctness | Không trả P18 khi minVersion=19 | Cached stale P18 trả 200 |
| Network | Redis timeout được phân loại ERROR | Timeout bị coi cache MISS/ABSENT |
| Sentinel | Client dùng new primary, request bounded | Treo vô hạn/route mãi old primary |
| Redis durability | Báo rõ missing keys và reload | Giả định mọi ACK write còn nguyên |
| Load safety | Tổng source ≤1.200 loads/s theo policy | App flood DB tới 3.600/s |
| Recovery | API p99/errors ổn định sau warm | Chỉ có PING rồi tuyên bố recovered |
| Invalidation | Loader cũ không repopulate current key | P18 ghi lại sau commit P19 |
| Test isolation | Chỉ dừng test-owned Redis | Ảnh hưởng Redis dùng chung |

**Kết quả mong muốn:** một bản báo cáo có timeline, client/Redis/DB metrics, đúng version ở mỗi branch và lời giải thích rõ những khoảng lỗi HTTP đã được contract cho phép. Không gói tất cả vào một boolean “Redis failover success”.

## 45. Bài tập tình huống và đáp án gợi ý

### Bài A — Redis GET timeout có phải cache miss?

App A mất mạng tới Redis, `GET K` timeout. Service trả `Optional.empty()` và 404. Bài test nên fail vì sao?

**Gợi ý:** timeout là cache error, không chứng minh cache key hay record nguồn absent. Test phải tách Redis error, source fallback/error và không tạo negative entry giả.

### Bài B — Caffeine L1 che fault

Harness cắt mạng App A → Redis; `GET K` vẫn HTTP 200 và p99 2 ms. Có thể kết luận fallback đã hoạt động?

**Gợi ý:** chưa. K có thể HIT Caffeine và Redis GET chưa được gọi. Xác nhận toxic áp trên đường client thật, dùng key L1 cold để kích hoạt remote path.

### Bài C — App B không bị ảnh hưởng

Toxiproxy A bị disable nhưng cả App B cũng timeout Redis. Hai điều cần kiểm đầu tiên?

**Gợi ý:** route App B có vô tình dùng chung proxy hoặc connection pool với A không, và Redis server/DB có thật sự vẫn khỏe không. Kiểm endpoint/network isolation.

### Bài D — Response-drop sau SET

Redis server nhận `SET K P18` và trả OK nhưng reply bị mất. Client timeout rồi retry. Có được giả định first SET không tồn tại?

**Gợi ý:** không. Outcome ambiguous; kiểm control client và sử dụng idempotent/version-safe publication.

### Bài E — Timeout tổng

HTTP deadline 500 ms, Redis timeout 400 ms, DB timeout 400 ms, retry 400 ms. Nếu code chạy đủ mọi bước sẽ vi phạm gì?

**Gợi ý:** overall request deadline; cần phân bổ bounded budgets và hủy/cleanup khi hết hạn.

### Bài F — Sentinel chưa có quorum

Test kill primary, replica không được promote do thiếu quorum, nhưng CI assert phải có new primary trong 5 giây. Test sai ở đâu?

**Gợi ý:** topology/conditions failover chưa đủ. Không giả định promotion khi không có điều kiện bầu chọn; kiểm quorum và configuration.

### Bài G — Sentinel GET giữa failover

Một request GET giữa chuyển primary trả 503 trong 200 ms, request sau trả đúng P19. Test có nhất thiết FAIL không?

**Gợi ý:** tùy availability contract. Bounded 503 có thể hợp lệ; phải assert correctness, max outage/deadline và recovery.

### Bài H — Replica lag sau Redis ACK

Old primary ACK `SET P19`, replica chỉ có P18 và được promote. Vì sao một test bắt buộc new primary luôn có P19 không đúng?

**Gợi ý:** Redis replication có thể asynchronous; test nên xác minh lag và xem application reject/reload P18 theo minVersion.

### Bài I — Redis `WAIT`

`WAIT 1 100` trả 1. Có được khẳng định sẽ không bao giờ mất P19 khi failover?

**Gợi ý:** không. ACK replication không bảo đảm strong consistency/zero data loss trong mọi trường hợp hoặc durability xuống disk.

### Bài J — Redis Cluster slot

Test Redis standalone bị restart, sau đó kết luận Cluster `MOVED/ASK` handling đúng. Có đủ không?

**Gợi ý:** chưa. Cần Redis Cluster topology, affected slots, masters/replicas và cluster-aware client.

### Bài K — Một shard bị lỗi

Master 1 ngừng hoạt động, các keys ở master 2 vẫn HIT. Có cần chấm toàn Redis Cluster “down” không?

**Gợi ý:** không suy từ một key. Đo affected/unaffected slots, cluster state và availability contract.

### Bài L — Redis PONG nhưng app p99 xấu

Redis vừa hoạt động lại và `PING` OK, nhưng DB QPS tăng gấp sáu, API p99 > SLO. Recovery pass chưa?

**Gợi ý:** chưa. Connection recovery khác application/source load recovery; giữ recovery mode tới khi metrics ổn định.

### Bài M — Full loss vs network loss

Redis GET từ App A timeout, control client vẫn thấy K tồn tại. Đây là dạng loss nào?

**Gợi ý:** lỗi truy cập/network, không phải bằng chứng data loss. Không tự chạy mass flush.

### Bài N — Mất hot key

Một key hot bị evict, 20 callers ở 2 JVM cùng miss. `Cache.get(K, loader)` trong A bảo đảm một global load duy nhất không?

**Gợi ý:** không. Nó coalesce trong cache instance A; B cần cơ chế riêng hoặc chấp nhận duplicate trong budget.

### Bài O — Mất 10.000 unique keys

Per-key single-flight chạy hoàn hảo, nhưng 10.000 keys cùng miss. Vì sao DB vẫn có thể quá tải?

**Gợi ý:** loads không trùng key nên không được gộp; cần global concurrency/QPS budget và admission.

### Bài P — Local limit toàn cluster

DB chịu 1.500 loads/s, 20 JVM mỗi JVM limiter 1.000 loads/s. Có bảo vệ DB?

**Gợi ý:** không. Tổng tiềm năng 20.000/s; cần cluster-wide budget hoặc chia local cap bảo thủ.

### Bài Q — Tính source load

Q=20.000/s, L1 HIT=70%, L2 conditional HIT=85%. Khi L2 lạnh hoàn toàn, source reads gần bao nhiêu nếu m=1 và không coalescing?

**Gợi ý:** \(20{,}000(1-0.70)=6{,}000\) loads/s, so với 900 bình thường.

### Bài R — TTL wave

50.000 hot keys nạp trong 10 giây, TTL cố định 5 phút. Loại lỗi nào có thể tái xuất hiện?

**Gợi ý:** gần 5 phút sau nhiều keys expire cùng lúc gây second-wave miss storm. Cần staggered warm/jitter/refresh giới hạn.

### Bài S — Spring `@Cacheable` test với `new`

JUnit tự tạo new service instance rồi gọi hai lần, thấy repository chạy hai lần. Điều này chứng minh Spring Cache sai?

**Gợi ý:** không, chưa đi qua Spring proxy. Test Spring-managed bean và đúng CacheManager/provider.

### Bài T — Redis PUT thất bại

DB nạp đúng P19, Redis SET timeout, API trả P19 với cache-write error metric. Có thể đúng không?

**Gợi ý:** có với best-effort data cache và policy cho phép, miễn không bỏ authorization/consistency và retries có giới hạn.

### Bài U — Redis DEL thất bại sau DB commit

Writer commit P19, cache EVICT timeout, Redis còn P18. Có được xử lý như cache PUT failure?

**Gợi ý:** không. Có stale-read risk; cần version barrier, durable invalidation retry/reconciliation.

### Bài V — Loader hoàn tất trễ

App A đọc P18, writer B commit P19/DEL, A PUT P18. Test chỉ assert DEL OK có đủ?

**Gợi ý:** không. Dùng barrier sau read/trước PUT và version-safe publication, assert current read không nhận P18.

### Bài W — Event mất khi B offline

Redis Pub/Sub gửi invalidation P19, App B offline, sau reconnect B còn L1 P18. Có thể kết luận “event đã publish nên B nhất định mới”?

**Gợi ý:** không. Pub/Sub không replay missed events; cần reconciliation/source watermark và minVersion gate.

### Bài X — Stale permission

Redis failover trả cached `ALLOW` v41 sau khi admin commit revoke v42. Có được phục vụ hồ sơ chỉ vì cache HIT?

**Gợi ý:** không nếu contract yêu cầu revocation có hiệu lực. Kiểm trusted policy epoch hoặc fail closed, không dùng stale ALLOW.

### Bài Y — Clock drift

Fault injector ghi 10:00:00, application log lỗi 09:59:59. Có nên suy lỗi đã xảy ra trước fault?

**Gợi ý:** không vội. Có thể clock skew/time sync và scrape granularity. Dùng monotonic elapsed trong process và correlation IDs/tolerance.

### Bài Z — Test nào thực sự hoàn thành?

Sau failover, Redis `PING` trả PONG và 100% GET cuối test trả 200. Nhưng DB queue vẫn tăng, 5% cached values sai version. Có PASS không?

**Gợi ý:** không. Correctness và source sustainability fail; connection success/HTTP status không đủ.

## 46. Runbook diễn tập: chuẩn bị → tiêm lỗi → xác minh → hoàn nguyên

### A — Chuẩn bị an toàn

1. Chọn **isolated test environment** có quyền sở hữu Redis, DB, apps và network proxies rõ.
2. Pin versions và topology: Spring Boot/Redis client, Redis standalone/Sentinel/Cluster, Caffeine, serializers.
3. Seed fixtures có tenant, sourceVersion, negative entries, hot/cold keys và in-flight jobs test.
4. Khởi động hai JVM A/B độc lập, xác minh `instanceId`, cache instance identity, health và routes.
5. Xác nhận Redis primary/replica/slot mapping và source authoritative watermark trước fault.
6. Cấu hình bounded tests: deadline, traffic quota, max source load và safety abort threshold.
7. Chuẩn bị cleanup/finally, không để fault active làm hỏng test tiếp theo.

### B — Đo baseline

1. Chạy workload cố định: hot-key, long-tail, negative keys, read-your-writes sample.
2. Ghi L1/L2 hit, actual DB query QPS, source concurrent, API p95/p99, Redis memory/evictions.
3. Đọc/ghi một fixture phiên bản có chứng cứ trong source và cache.
4. Thu Redis node role/replication offsets hoặc Cluster slot ownership theo topology.
5. Xác nhận không có background warm job khác làm nhiễu sample.

### C — Tiêm và xác nhận lỗi

1. Chọn **một** fault rõ (App A network latency, old Redis primary stop, owned-key loss...).
2. Ghi `faultInjectedAt` với runId và thông số.
3. Dùng control probe để xác minh fault đã thực sự tác động: timeout, node down, new primary, key missing...
4. Gửi requests qua đúng App A/B, ghi result/value/sourceVersion/tenant và request deadlines.
5. Đo source QPS, queue, retries, errors, Redis connections và Caffeine state.
6. Nếu xảy ra correctness/security violation hoặc unsafe capacity threshold, **dừng fault theo safety protocol** và ghi trạng thái fail.

### D — Phục hồi

1. Bỏ network toxic hoặc restart test node có kiểm soát.
2. Xác nhận client đã rediscover đúng topology, reconnect và không còn pending future treo.
3. Nếu Redis dataset cold, chạy warm hot keys **trong source budget**.
4. Chờ observation window đủ dài cho API errors/p99/source QPS/hit rate ổn định.
5. Kiểm lại sourceVersion, minVersion, auth epoch và subscriber reconciliation.
6. Xác nhận không có delayed loader ghi lùi current key sau recovery.

### E — Báo cáo và cleanup

1. Đưa timeline baseline/fault/degraded/reconnected/rewarmed/stable vào kết quả.
2. Ghi failed assertions, retries, source-budget breaches, unaffected controls và limits của test topology.
3. Gỡ toxic, dừng traffic, release latches/executors, đóng connections và cleanup test-owned namespace/containers.
4. Nếu test fail, giữ **logs đã lọc secrets** và tối thiểu đủ để reproduce, không giữ production PII.
5. Không tuyên bố full topology coverage khi chỉ chạy Redis standalone hoặc một JVM.

### Mẫu báo cáo ngắn

~~~text
Scenario ID: SENTINEL-GET-FAILOVER-01
Topology: 2 Spring JVM, 1 primary, 1 replica, Sentinels configured
Fixture: tenantA/Product42 sourceVersion=19
Fault: stop old primary after request GET is dispatched
Fault verified: old primary unreachable, replica promoted
Recovery: client new primary OK; API stable after warm-up
Correctness: 0 stale/minVersion or cross-tenant responses
Availability: bounded 503 during failover per contract
Load protection: source QPS <= configured recovery budget
Observability: timestamps, Redis role/offset, source QPS/p99
Test environment: isolated, no shared services affected
Outcome: PASS / FAIL with evidence and limitations
~~~

Không cần mọi test gửi một báo cáo dài giống nhau trong CI; template giúp người review biết **PASS theo định nghĩa nào**. Các SLO/budgets là dữ liệu cấu hình test, không phải giá trị viết cứng không căn cứ.

## 47. Checklist đưa vào CI và diễn tập định kỳ

### Định nghĩa sự cố, topology và test safety

- [ ] Phân biệt cache MISS, Redis ERROR, stale value, partial loss và full logical cold cache.
- [ ] Biết Redis production dùng standalone, Sentinel hay Cluster; fault tests đúng topology.
- [ ] Test harness có ít nhất hai app JVM khi mục tiêu liên quan Caffeine L1 phân tán.
- [ ] Redis/DB/proxy test instances được sở hữu riêng và không chứa dữ liệu thật.
- [ ] Không dùng `FLUSHALL`/kill Redis trên môi trường dùng chung để tạo fault.
- [ ] Có controlled traffic, max test duration, safety abort và cleanup trong `finally`.
- [ ] Control probe xác minh fault được áp vào đúng connection/node/slot.
- [ ] Đường HTTP cố định App A/B; không để load balancer che lỗi.
- [ ] Có Redis primary role/replica offsets hoặc slot ownership trước và sau failover.

### Lỗi mạng và driver

- [ ] Test Redis latency, connection timeout, reset, intermittent loss, one-way loss khi phù hợp.
- [ ] Redis GET timeout không bị coi là `ABSENT`/404.
- [ ] Redis SET timeout được xem là **ambiguous outcome** nếu lệnh có thể đã tới server.
- [ ] Retry không vượt request deadline và không làm lệnh không idempotent chạy trùng không kiểm soát.
- [ ] Client reconnect/new primary discovery có metrics, không chỉ probe `PING`.
- [ ] Pending futures/connection/thread resources được cleanup sau repeated faults.
- [ ] Redis PUT failure và EVICT failure có behavior khác đúng consistency contract.
- [ ] Source fallback có rate/concurrency/queue budget, không flood DB.
- [ ] Authentication/TLS/serializer errors được phân loại đúng nếu được tiêm như test case.

### Failover và tính đúng đắn

- [ ] Sentinel test có quorum và actual replica promote, không chỉ Redis restart standalone.
- [ ] Cluster test có affected/unaffected hash slots và client xử lý topology redirects.
- [ ] Replication lag test có bằng chứng replica thật sự thiếu write trước promote.
- [ ] `WAIT` được kiểm số ACK nhưng không xem là guarantee zero data loss.
- [ ] Redis failover không biến cached P18 thành current khi DB đã commit P19.
- [ ] Request minVersion/RYW không nhận value thấp hơn watermark.
- [ ] Stale Caffeine L1 có hardDeadline/permission gate; stale grace chỉ dùng khi contract cho phép.
- [ ] Subscriber reconnect sau event loss có reconciliation, không giả định Pub/Sub replay.
- [ ] Loader old version hoàn tất muộn không overwrite current version; barrier test có deadline.
- [ ] Cross-tenant và revoked permission tests vẫn chạy dưới degraded/failover mode.

### Cache loss, warm-up và hiệu năng

- [ ] Test một hot key bị xóa, một nhóm keys/shard và toàn bộ namespace cold riêng.
- [ ] Redis connection recovery và API/source capacity recovery có mốc đo khác nhau.
- [ ] Caffeine local cache mất do App A restart; App B không mất theo.
- [ ] Một JVM L1 cold nhưng Redis L2 warm được test qua actual adapter.
- [ ] Many-unique-key MISS burst không vượt global source budget.
- [ ] Per-key coalescing không bị nhầm là cluster-wide exactly-once.
- [ ] Negative entries mất không làm timeout thành cached not-found.
- [ ] TTL wave sau warm-up có bài test/guard chống second source storm.
- [ ] Warm jobs nhường live traffic, có bytes/concurrency/QPS/deadline/stop criteria.
- [ ] Redis OOM/evictions và capacity headroom được đo khi nhiều versions/keys cùng tồn tại.
- [ ] App autoscaling/rolling restart trong Redis cold không nhân nguồn tải ngoài dự toán.

### Metric, kết quả và giới hạn kiểm thử

- [ ] Có L1/L2 hits, misses, errors với mẫu số đúng.
- [ ] Đo actual source method calls, SQL/API fan-out và retry attempts toàn cụm.
- [ ] Ghi Redis role/offset/slot, client reconnect và error category có tương quan thời gian.
- [ ] API p95/p99/error rate được so với SLO và observation window.
- [ ] Báo cáo kết quả theo **correctness, availability, resilience, recoverability** riêng.
- [ ] Có sourceVersion/minVersion/tenant/auth-epoch assertions, không chỉ HTTP 200.
- [ ] Không dùng request ID/raw key/user ID làm metric label cardinality cao.
- [ ] Không kết luận Redis Cluster/2-JVM coverage từ một Redis standalone/`@SpringBootTest` duy nhất.
- [ ] Khi Docker/topology unavailable, ghi **NOT RUN** thay vì mặc định PASS.
- [ ] Kết quả test lưu đủ evidence để reproduce nhưng tuân thủ privacy/log retention.

## 48. Tổng kết

**Thử nghiệm lỗi mạng, chuyển đổi nút và mất cache** đòi hỏi nhiều hơn việc tắt Redis rồi kiểm ứng dụng còn trả response. **Network error** không chứng minh key đã mất; **failover** không chứng minh mọi write đã được nhân bản; và **Redis kết nối lại được** không chứng minh keyspace đã warm hay API/source đã trở về SLO. Mỗi tình huống cần một fault xác định, điều kiện trước lỗi, bằng chứng lỗi đã tác động, cùng **test oracle về kết quả, phiên bản, tải và thời gian khôi phục**.

Với **Caffeine L1**, cần thử riêng từng JVM để hiểu vì sao App A vẫn HIT nhưng App B MISS. Với **Redis L2**, phải kiểm connection/timeout, serializer, replication lag, Redis Sentinel discovery hoặc Cluster hash-slot failover theo topology thật. Với **Spring Cache**, test gọi Spring-managed proxy và `CacheErrorHandler` đúng operation, không giả định hai CacheManagers tạo pipeline đa tầng. Khi Redis down hoặc cold, **source rate/concurrency budget, single-flight, deadline, load shedding và selective warming** ngăn một lỗi cache lan thành sự cố database.

Kiểm thử còn phải bắt các race khó: **loader v18 publish sau commit v19**, replica mới được promote còn giá trị cũ, Pub/Sub consumer bỏ lỡ invalidation, cache restore hồi sinh bản không còn hợp lệ và stale permission `ALLOW` bị dùng sai. Test có barriers, source watermark và version-aware publication sẽ có giá trị hơn việc chạy ngẫu nhiên thật nhiều requests mà không biết thứ tự sự kiện.

**Nguyên tắc cuối:** một đợt diễn tập chỉ được coi là đạt khi hệ thống **không trả dữ liệu sai hợp đồng, không phá nguồn dữ liệu khi cache mất, và phục hồi về mức độ trễ/tải bền vững trong ngân sách đã xác định**. Redis trả PONG là một tín hiệu; correctness, load protection và recoverability mới là kết quả cần chứng minh.
