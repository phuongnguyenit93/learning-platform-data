# Viết hướng dẫn xử lý cache lỗi, điểm nóng và dữ liệu cũ

## 1. Mục tiêu của runbook: nhanh, đúng và không gây sự cố dây chuyền

Trong **DATA_CACHING**, cache giúp **giảm độ trễ và tải nguồn dữ liệu**, nhưng vẫn phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Khi cache gặp lỗi, một thao tác tưởng như có ích — `FLUSHALL`, tăng TTL, mở retry vô hạn hay chuyển toàn bộ traffic về database — có thể biến một lỗi nhỏ thành sự cố lớn.

Một hướng dẫn vận hành (*runbook*) phải trả lời được trong vài phút đầu:

1. Người dùng bị tác động thế nào: **chậm, lỗi, dữ liệu cũ hay dữ liệu không thuộc quyền**?
2. Lỗi ở đâu: **Caffeine local, Redis shared, connection pool, network, source loader, invalidation hay index**?
3. Điều gì được phép làm **ngay** để giảm tác động mà không làm sai dữ liệu?
4. Khi nào nên **bypass cache**, giới hạn fallback, vô hiệu hóa một region hoặc dừng một đợt rollout?
5. Làm sao chứng minh đã hồi phục bằng **HTTP SLO, source QPS, HIT/MISS/ERROR, version/freshness và các triệu chứng người dùng**?
6. Khi nào phải nâng cấp mức xử lý, gọi chủ sở hữu dữ liệu hoặc lập báo cáo sự cố bảo mật?

**Hợp đồng quan trọng nhất:** một cache có thể tạm thời không khả dụng, nhưng không được âm thầm biến Redis ERROR thành NOT_FOUND, dùng dữ liệu stale cho quyết định cần đúng tức thì, hoặc để user tenant A thấy data tenant B.

Bài học này không giả định một topology nhất định. Những ví dụ Redis, **Caffeine** và **Spring Cache** cần được chỉnh theo hạ tầng thực tế; mọi ngưỡng và số liệu trong bài là **minh họa huấn luyện**, không phải cấu hình production mặc định.

## 2. Runbook có hiệu lực với những thành phần nào?

~~~mermaid
flowchart TD
    U["Client / API gateway"] --> A["Spring Boot service"]
    A --> C{"Caffeine L1 nếu có"}
    C -->|"HIT"| H["Response"]
    C -->|"MISS"| R{"Redis L2 nếu có"}
    R -->|"HIT"| F["Fill L1 theo policy"]
    F --> H
    R -->|"MISS"| D["DB / Search / API nguồn"]
    R -->|"ERROR"| E{"Fallback policy"}
    E --> D
    D --> P["Cache fill / refresh"]
    P --> H
    W["UPDATE / INSERT / DELETE"] --> DB["Source transaction"]
    DB --> I["After-commit invalidation / outbox"]
    I --> R
    I --> C
~~~

Với từng vùng cache, người trực cần có **sơ đồ phụ thuộc**:

| Thành phần | Người chịu trách nhiệm | Cần biết |
| --- | --- | --- |
| API/application | Service on-call | HTTP SLO, timeout, retry, breaker, rollout |
| Redis cache | Platform/Redis on-call | Primary/replica, Sentinel/Cluster, maxmemory, ACL, TLS |
| Caffeine L1 | Application on-call | TTL, maximumSize/Weight, số JVM, heap/GC |
| Source DB/search | Data/source on-call | QPS, connection pool, lag, query latency |
| Event/outbox | Integration/event on-call | Pending, delivery lag, dead letters, replay |
| Security | Security/data owner | Tenant/permission isolation, PII, credential/key leak |

**Không tự động coi Redis là nguồn có thẩm quyền.** Với phần lớn ứng dụng cache-aside, database/service nguồn quyết định phiên bản đúng; Redis và Caffeine chứa bản sao phục vụ nhanh. Quyết định về quyền, thanh toán, giữ hàng hoặc số dư phải theo source/transaction contract của nghiệp vụ.

## 3. Điều kiện tiên quyết trước khi xảy ra sự cố

Một runbook chỉ hữu ích nếu đã chuẩn bị khi hệ khỏe:

- Có **cache catalog**: owner, cache names/regions, Redis prefixes, TTL, source, serializer/key schema, phân loại dữ liệu và đường invalidation.
- Dashboard có HTTP request p95/p99, 5xx, timeout, cache HIT/MISS/ERROR, Redis client latency, source QPS và saturation.
- Có **feature flags** hoặc chính sách điều chỉnh có kiểm soát: bypass một region, giảm cache prewarm, giới hạn source fallback, giảm deep-page admission.
- Có `CacheErrorHandler`/adapter xử lý rõ **MISS khác ERROR** và ngăn cache outage dẫn đến lỗi sai nghiệp vụ.
- Có circuit breaker/bulkhead hoặc giới hạn tương đương trên đường fallback.
- Có distributed tracing/sampled logs **không chứa raw key/token/PII**.
- Có phương án truy xuất **source version/watermark** cho các region cần freshness.
- Có runbook mở quyền tạm thời, xét duyệt lệnh Redis nguy hiểm, rollback deploy và liên hệ incident commander.
- Có sẵn môi trường test để fault injection, không dùng production làm nơi thử mạng partition.
- Có baseline theo thời gian và loại traffic (ngày/đêm, mùa bán hàng, đợt khuyến mại).

**Không viết mật khẩu, Sentinel secret, Redis connection URL có credential hoặc access token vào runbook**. Runbook chỉ mô tả nơi lấy secret an toàn và quyền nào cần xin qua quy trình tổ chức.

## 4. Mẫu thông tin mở một incident

Một mẫu có thể sao chép vào ticket/incident channel, với dữ liệu không nhạy:

~~~text
INCIDENT: cache-catalog-degradation
Severity: SEV-2 (mức minh họa)
First observed: <UTC timestamp>
Affected API/cache family: productDetailV3
Environment / region: prod / region-a
Symptoms: HTTP p99 high; Redis GET timeout rate up
Customer impact: 5xx / high latency / stale read (choose exact)
Source of truth: catalog database
Redis mode: standalone / Sentinel / Cluster
Current deploy, config and key-schema version: ...
Observed HTTP p99, error rate, source QPS: ...
Cache HIT / MISS / ERROR by layer: ...
Redis client pool/pending commands/network: ...
DB health / replication lag / source freshness: ...
Mitigation taken and exact time: ...
Risk of serving wrong data: yes / no / unknown
Next checkpoint / incident commander / owner: ...
~~~

Không dùng `userId`, email, token, raw search keyword, toàn Redis key hoặc JSON value chứa dữ liệu cá nhân làm incident labels. Nếu cần điều tra một item, sử dụng **opaque incident correlation ID**, quyền truy cập và retention phù hợp.

**Thời gian sự cố** nên dùng timestamp có timezone rõ (ví dụ UTC hoặc offset UTC+7); timestamps ở nhiều máy có thể lệch. Khi đo duration trong một process, dùng monotonic clocks. Đừng suy chắc chắn độ trễ commit→cache chỉ bằng hai wall-clocks chưa đồng bộ.

## 5. Phân loại mức độ nghiêm trọng theo tác động

Một ma trận hướng dẫn — điều chỉnh theo chính sách tổ chức:

| Mức | Ví dụ | Ưu tiên |
| --- | --- | --- |
| **SEV-1 / P0** | Cross-tenant cache HIT, lộ quyền/PII, dữ liệu stale gây giao dịch sai, outage diện rộng có hậu quả lớn | Chặn trả dữ liệu sai ngay; escalation security/business; nguồn authoritative |
| **SEV-2 / P1** | Redis outage làm phần lớn API 5xx, source DB gần quá tải, p99 vượt SLO diện rộng | Giảm tác động và ngăn cascading failure; phối hợp Redis/DB/on-call |
| **SEV-3 / P2** | Một region HIT giảm, hot key gây tail latency, refresh queue chậm, bounded stale trong contract | Khoanh vùng region, giảm tải, khôi phục trong budget |
| **SEV-4 / P3** | Key churn nhỏ, một cảnh báo memory dài hạn chưa tác động user | Lập việc cải tiến capacity/TTL và theo dõi |

**Mức độ cuối cùng phụ thuộc tác động nghiệp vụ, không phụ thuộc chỉ số đơn lẻ.** Hit rate giảm mạnh sau release nhưng HTTP p99 và nguồn ổn có thể thấp ưu tiên hơn một cache HIT rất nhanh nhưng trả dữ liệu đã bị thu hồi quyền.

Với SEV-1, **an toàn dữ liệu ưu tiên hiệu năng**: ngừng dùng region có khả năng sai và đọc nguồn/giới hạn endpoint khi cần. Không chờ đến khi dashboard p99 đỏ mới coi sai quyền là sự cố.

## 6. Thứ tự 0–5 phút đầu: quan sát, khoanh vùng, giảm tác động

**T0 — Ghi nhận tác động:**
- Có bao nhiêu requests/users bị ảnh hưởng? Các endpoints/regions/tenants/locations nào?
- HTTP 5xx, latency p95/p99, user-facing wrong response và retry từ gateway tăng thế nào?
- Bắt đầu sau deploy, change flag, expire wave, Redis failover hay một batch write?

**T1 — Phân loại hiện tượng:**
- `cache.error` tăng → client/Redis/network.
- `cache.miss` tăng nhưng error ổn → cold keys, TTL, invalidation, eviction, key schema.
- `cache.hit` vẫn cao nhưng data sai → stale/permission/key collision, cần consistency triage.
- Redis node CPU cao và chỉ một nhóm keys nóng → hot key, large value hoặc command pattern.
- Source QPS tăng dù HTTP không đổi → stampede, retry/amplification, bypass/cache down.

**T2 — Bảo vệ hệ còn khỏe:**
- Giới hạn source fallback, tránh queue vô hạn.
- Giảm concurrency của prewarm/refresh/jobs không thiết yếu.
- Dừng rollout gần nhất nếu có tương quan và rollback **an toàn về schema/permission**.
- Không tăng mọi timeout/retry hay clear toàn Redis để “thử”.

**T3 — Gọi đúng người:**
- Nếu ảnh hưởng quyền/data, gọi data owner/security.
- Nếu Redis failover/CPU/memory, gọi Redis on-call.
- Nếu database saturation, phối hợp source owner **trước** khi bypass cache hàng loạt.

**T4 — Đặt mốc kiểm tra:** ghi mọi thay đổi/time, theo dõi mỗi lần một thay đổi để không nhầm dấu hiệu hồi phục với thay đổi workload.

## 7. Cây quyết định chẩn đoán nhanh

~~~mermaid
flowchart TD
    A["API lỗi/chậm hoặc phản hồi cũ"] --> B{"Có nghi sai quyền/dữ liệu?"}
    B -->|"Có"| C["Khoanh vùng region; bypass/fail closed nếu cần; gọi security/data owner"]
    B -->|"Không rõ/không"| D{"Cache ERROR/timeout tăng?"}
    D -->|"Có"| E["Kiểm tra client pool, network, Redis health/failover"]
    D -->|"Không"| F{"HIT giảm/MISS tăng?"}
    F -->|"Có"| G["Xem TTL, eviction, new key version, source amplification"]
    F -->|"Không"| H{"Latency cao do hot key/large payload?"}
    H -->|"Có"| I["Đo command/payload/CPU, giảm hot spot an toàn"]
    H -->|"Không"| J["Kiểm tra source load, refresh, index lag, JVM GC, request queue"]
    E --> K["Giới hạn fallback, theo dõi 5xx/p99/QPS"]
    G --> K
    I --> K
    J --> K
    C --> K
    K --> L["Validate source version, user-facing SLO và phạm vi hội tụ"]
~~~

Cây quyết định là **điểm khởi đầu**, không thay điều tra tổng hợp. Có thể cùng lúc xảy ra Redis timeout, source DB saturation và stale reads. Khi một sự cố tác động nhiều tầng, ưu tiên **bảo vệ nguồn dữ liệu và quyền truy cập trước**, rồi mới tối ưu HIT rate.

## 8. Bộ dấu hiệu để tránh chẩn đoán nhầm

| Dấu hiệu | Không nên kết luận vội | Kiểm tra tiếp |
| --- | --- | --- |
| Redis `SLOWLOG` trống | Redis GET client không chậm | Pool wait, pending commands, network/TLS, serializer |
| HIT rate giảm | Redis server hỏng | Key schema rollout, eviction/TTL, request mix |
| Redis CPU bình thường | Không có hot key | Network egress, hot client key, large payload |
| Server GET nhanh | HTTP p99 nhanh | Source loader, thread pool, GC và queue |
| Cache `DEL` trả OK | Mọi L1/CDN đã sạch | Multi-JVM invalidation, version/probes |
| Cache MISS | Nguồn xác nhận không tồn tại | Source load và `NOT_FOUND` |
| Redis timeout sau SET | Server chưa ghi entry | Unknown outcome/ACK loss, version guard |
| Một node failover hoàn tất | API đã hồi phục | Driver discovery, reconnect, application latency |
| Redis used_memory giảm | Đã hết stale | Source version, TTL, keyspace và readers |
| Nâng TTL làm HIT cao | Dữ liệu đủ mới | Stale age, consistency SLO, invalidation lag |

**Đo end-to-end tại ứng dụng và đo chi tiết theo tầng.** Không cộng p95/p99 của cache GET và DB query rồi gọi kết quả là p99 HTTP; phải có histogram HTTP riêng.

## 9. Runbook A — Redis lỗi kết nối hoặc command timeout

**Trigger:** số lần `Cache.get` báo `timeout`, `connection refused`, `READONLY`, `MOVED/ASK` sai đường định tuyến hoặc lỗi pool tăng cùng HTTP p99/5xx.

### Quan sát trước khi can thiệp

1. Xem **phân bố lỗi** theo application instance, region/AZ, Redis node, command family và thời điểm deploy. Không gom `GET` với `SET`, `DEL`, script chạy lâu.
2. So **client-observed GET p95/p99** với Redis server execution latency. Một server response nhanh không loại trừ pool wait và network.
3. Đo thời gian **connection acquisition, connect/TLS handshake, pending command queue, command response**, không suy mọi lỗi là server CPU.
4. Xác định **timeout xảy ra lúc nào**: DNS, TCP connection, pool borrow, command in-flight, topology discovery, failover reconnect.
5. Kiểm tra client retry số lần, elapsed time và HTTP deadline. Một request timeout 200 ms với ba tầng retry có thể tạo nhiều commands hơn dự kiến.
6. Kiểm tra Redis primary/replica và failover events theo topology thực; đừng tự gửi writes sang replica để “thử”.

### Giảm tác động an toàn

- Dùng circuit breaker nếu đã được thiết kế: **mở breaker** để ngừng gửi các attempts chắc chắn lỗi, nhưng không tự động biến mọi request thành full-rate source fallback.
- Cho đường đọc public/không nghiêm ngặt có **fallback phù hợp policy**, luôn giới hạn DB concurrency và tổng deadline.
- Với dữ liệu quyền, inventory, balance hoặc giao dịch cần đúng, **fail closed / authoritative read** theo hợp đồng; không trả stale vì “cứu availability”.
- Giảm retry, ngừng prewarm/refresh không thiết yếu trong lúc backend lỗi.
- Nếu sự cố bắt đầu sau config/driver rollout, xem rollback về bản cấu hình **còn đúng key/value schema**.
- Chỉ phục hồi traffic dần và theo dõi source QPS/HTTP p99 sau khi Redis thật sự ổn.

**Không gọi Redis TIMEOUT là MISS.** MISS nghĩa cache lookup thành công nhưng không có value; ERROR phải có metric/error class riêng. Không cache `NOT_FOUND` khi source lookup cũng lỗi.

### Điều kiện chuyển cấp

Nếu Redis thất bại trên nhiều nodes, failover lặp lại, DB fallback gần bão hòa hoặc cache errors gây 5xx diện rộng, nâng severity và phối hợp Redis/source/platform on-call. Một vài lỗi thoáng qua có thể tự hồi phục; nhưng **tail latency và amplification** mới quyết định tác động.

## 10. Phân biệt connect timeout, command timeout và pool exhaustion

Ba trường hợp có vẻ đều là “Redis timeout” nhưng cách xử lý khác nhau:

| Giai đoạn | Dấu hiệu | Nguyên nhân thường gặp | Hành động |
| --- | --- | --- | --- |
| **Connect/DNS/TLS** | New connections fail/hang; existing connections có thể vẫn chạy | Network partition, DNS, TLS certificate, Redis listener | Kiểm tra network/cert/topology; giới hạn reconnect storm |
| **Pool acquisition** | Chờ lấy connection lâu, Redis server không bận tương ứng | Pool size thấp, leaked connection, blocking command, pending requests | Xem utilization/borrow wait; giảm concurrency và giải quyết leak |
| **Command response** | Connection có nhưng GET/SET không trả trong deadline | Network RTT, server queue/CPU, large payload, hot key | So driver/server metrics, payload size, command types |

Một latency budget minh họa:

~~~text
HTTP deadline:                       300 ms
Auth/validation:                      20 ms
Cache operation budget:               55 ms
Source fallback (nếu cho phép):      165 ms
Serialize/respond reserve:            35 ms
Scheduling/queue margin:             25 ms
Total:                               300 ms
~~~

`connect timeout=20ms` hoặc `command timeout=55ms` **không mặc nhiên làm cache operation dừng sau 55 ms**, nếu pool wait, topology discovery hoặc retries xảy ra ngoài phạm vi timeout. Thiết kế **absolute operation/request deadline** và lan truyền remaining budget tới fallback.

Nếu API hết HTTP deadline nhưng Redis future vẫn chạy, một phần công việc có thể tiếp tục chiếm resources. Hủy client-side future không có nghĩa Redis server đã **rollback command**; với SET/INCR/DEL cần hiểu unknown outcome và idempotency.

## 11. Lệnh quan sát Redis: ưu tiên read-only, có kiểm soát

Các lệnh sau là **ví dụ thao tác điều tra**, không phải yêu cầu chạy trên production. Chỉ dùng endpoint đã được xác thực và quyền phù hợp; hạn chế dữ liệu in ra console/ticket.

~~~redis
PING
INFO server
INFO clients
INFO stats
INFO memory
INFO persistence
INFO replication
INFO commandstats
INFO keyspace
LATENCY LATEST
SLOWLOG LEN
~~~

**Cách đọc:**

- `PING` chỉ cho thấy một đường Redis response tại thời điểm đo; **không chứng minh** application GET p99 hay source consistency ổn.
- `INFO clients`: nhìn connections, blocked clients và dấu hiệu pressure, đối chiếu pool/driver ở ứng dụng.
- `INFO stats`: command throughput, keyspace hits/misses, evictions/expired keys; các số này là **Redis server tổng**, không phải hit rate từng Spring region.
- `INFO memory`: used memory, fragmentation và pressure; Redis `maxmemory` là giới hạn theo instance/node, không tự chia quota theo prefix.
- `INFO replication`: role/link/offset; không suy replica luôn đã nhận mọi acknowledged write vì replication thường bất đồng bộ.
- `INFO commandstats`: CPU/time per command family có thể gợi ý vấn đề, nhưng không bao gồm mọi client-side wait.
- `LATENCY LATEST`, `SLOWLOG LEN`: tín hiệu server latency; không thay timer tại application.

`SLOWLOG GET` có thể tiết lộ command arguments/keys tùy lệnh/phiên bản; chỉ dùng khi được phép, **không dán nguyên output chứa PII** vào incident channel rộng.

Để kiểm tra đúng một key **trong môi trường test hoặc quy trình production được phê duyệt**, có thể dùng `TYPE`, `PTTL`, `MEMORY USAGE` trên **opaque key cụ thể**. Đừng dùng raw access token/email làm key hoặc ghi output raw vào log. Với Redis Cluster, lệnh phải tới node sở hữu slot và cách đọc còn phụ thuộc client/proxy.

**Không dùng** `KEYS *`, `MONITOR`, `FLUSHDB`, `FLUSHALL`, `DEBUG`, các script nặng hoặc `CONFIG SET` tùy tiện trên production để “xem thử”. Những thao tác này có thể lộ dữ liệu hoặc tạo outage. Một nhu cầu xem keys phải đi qua quy trình audited, bounded và phù hợp topology.

## 12. Redis Sentinel/Cluster failover: xử lý ở driver, không tự đoán node

Trong **Sentinel**, một hoặc nhiều Redis replicas có thể được promote khi primary mất; **Sentinel không phải proxy cho mọi GET/SET**. Application driver phải biết tìm primary mới qua Sentinel-aware configuration. Trong **Redis Cluster**, mỗi key thuộc hash slot; client có thể phải xử lý topology changes và `MOVED/ASK`.

Dấu hiệu khi failover:

~~~text
T0 Primary Redis cũ ngừng đáp ứng.
T1 Client GET timeout/connection reset; một số writes lỗi.
T2 Sentinel/Cluster thống nhất topology mới.
T3 Driver refresh topology và reconnect.
T4 Commands tới đúng primary/slot.
T5 HTTP error rate, latency và source QPS trở lại baseline.
~~~

**T4 không đồng nghĩa T5.** Application pool, DNS/TLS, retries và overloaded database có thể tiếp tục chậm sau khi Redis service đã hồi phục.

Checklist:

1. Xác định deployment thực: standalone, Sentinel hay Cluster; không dùng lệnh Cluster cho Sentinel.
2. Kiểm tra driver **Lettuce/Jedis** có topology-aware config và version phù hợp.
3. Đối chiếu Redis roles/health với client endpoints; không hardcode old primary address.
4. Với lỗi `READONLY` khi write gửi nhầm replica, xác minh routing/role rồi reconnect theo driver; đó **không phải MISS**.
5. Với `MOVED/ASK`, xác minh slot map/Cluster config; với `CROSSSLOT`, sửa key/tag/command design, **không** tăng timeout mù.
6. Đo application recovery-to-SLO, không chỉ đo Sentinel election.
7. Đánh giá Redis writes gần failover: replication bất đồng bộ có thể mất cached write đã ACK; source database/version vẫn có thẩm quyền.
8. Giới hạn retry và fallback để không chuyển sự cố Redis thành DB outage.

Nếu Redis được dùng làm **distributed lock, lease hoặc coordination state**, mất write sau failover có thể nguy hiểm hơn mất cache entry. Không khẳng định Sentinel/Cluster tự bảo đảm fencing/linearizability; chuyển bài toán đó cho owner của giao thức phân tán.

## 13. Runbook B — Redis memory pressure và eviction tăng bất thường

**Trigger:** `used_memory` gần giới hạn, `evicted_keys` tăng nhanh, cache MISS và source QPS tăng, latency tail xấu hoặc writes bị từ chối theo eviction policy.

Cần phân biệt **expiration** với **eviction**:

- **Expiration:** entry đến hạn TTL, có thể bị Redis loại bỏ khi truy cập hoặc bởi active expiry.
- **Eviction:** Redis chủ động loại entries khi memory pressure theo `maxmemory-policy`.
- **Application invalidation:** code DEL/clear do source thay đổi, không phải memory eviction.
- **Restart/restore:** cache cold dù chính sách TTL và key design không đổi.

Các bước:

1. Xác định `maxmemory`, `maxmemory-policy`, used memory và fragmentation qua thông tin được phép.
2. So số keys, eviction rate và entry value-size distribution với baseline.
3. Tìm region nào tăng cardinality: search long-tail, filter/page combinations, tenant-scope hoặc key schema mới.
4. Kiểm tra **no TTL**/TTL quá dài với regions vốn chỉ cần cache ngắn hạn.
5. Đo whether L1 Caffeine memory/GC tăng cùng Redis pressure.
6. Giảm **admission của deep pages/rare queries**, giới hạn payload và background warmup khi an toàn.
7. Cân nhắc tăng capacity chỉ khi biết workload và chi phí; không xem scale-up là giải pháp cho key design sai.
8. Chỉ thay TTL/eviction policy sau khi đánh giá freshness SLO và thí nghiệm có canary.

**Không clear toàn Redis** để “giải phóng memory”: cache cold có thể làm nguồn QPS tăng gấp nhiều lần. Một hot region bị mất có thể tạo cache stampede trong lúc database đang yếu.

## 14. Large key và large value: đừng chỉ nhìn số lượng keys

Một region có vài nghìn keys vẫn có thể chiếm nhiều GB nếu mỗi value là một JSON kết quả tìm kiếm với hàng nghìn items.

Dấu hiệu:

- Redis network egress lớn, client deserialize CPU cao.
- GET p95/p99 tăng theo payload size, dù server command execution không luôn chậm.
- Redis memory tăng nhưng unique key count không tăng tương ứng.
- Caffeine `maximumSize` có thể vẫn dưới limit trong khi heap/GC áp lực.
- Một `DEL`/clear của collection lớn tạo latency hoặc memory reclaim chậm, tùy cấu trúc và command.

Thao tác kiểm soát:

- Tách cache **page-limited** với projection cần thiết, không cache toàn bộ dataset dưới một key.
- Giới hạn page size, size của serialized value, và số filters/admission.
- Dùng `maximumWeight` trong Caffeine nếu cần, với weigher có đơn vị được định nghĩa rõ; `maximumSize` **không giới hạn heap bytes**.
- Với Redis, đo size mẫu bằng công cụ được phê duyệt; tránh `--bigkeys` hoặc scan toàn cluster trong giờ cao điểm nếu chưa đánh giá tác động.
- Bypass cache cho những truy vấn trả payload cực lớn/hiếm lặp khi lợi ích thấp.
- Bảo đảm client timeout phù hợp **kích thước payload được phép**, không tăng vô hạn.
- Theo dõi serializer compatibility; lỗi deserialize không phải cache MISS sạch.

**Giới hạn ở ứng dụng** thường bền hơn việc chỉ tăng Redis memory. Nếu backend bị memory pressure từ request tùy ý tạo triệu unique keys, cần key validation, rate limit và admission policy.

## 15. Runbook C — Hot key, hot shard và request skew

**Hot key** là key nhận số lượng operations hoặc dung lượng lớn không tương xứng, khiến một Redis node/slot, network path, application thread hoặc loader trở thành bottleneck. **Hot shard** là một vùng/slot group có traffic tập trung, có thể do nhiều hot keys.

~~~text
Total Redis GET: 100,000 / s trên 6 nodes.
Normal distribution: ~16,700 GET/s/node.
Nhưng một key product:HOT nhận 45,000 GET/s.
Node sở hữu slot đó có thể chịu phần tải không cân đối.
~~~

Các số chỉ là mô hình giả định, không phải giới hạn Redis.

### Chẩn đoán

1. So per-node command QPS, CPU, network, client pending queue và latency.
2. Xác định nghi vấn skew theo **cache family** trước, không công khai raw key chứa PII.
3. Kiểm tra read-heavy hot key, write-heavy counters hay large value: cách xử lý khác nhau.
4. Trong Redis Cluster, xem hot hash slot, đặc biệt nếu dùng cùng `{hash-tag}` cho quá nhiều keys.
5. Quan sát TTL của key nóng: có hết hạn đồng loạt và gây loader stampede?
6. So source load concurrency/retries của key nóng trên nhiều JVM.
7. Kiểm tra ứng dụng có tạo **hot singleton lock** hoặc serialized bottleneck khi load không.

### Hành động an toàn theo trường hợp

- **Read-heavy, public và ít thay đổi:** cân nhắc Caffeine L1 theo instance, client/request coalescing, hoặc controlled replicas; phải có invalidation/freshness contract.
- **Hot key hết TTL đồng loạt:** TTL jitter, preload trước expiry hoặc stale-while-revalidate **chỉ nếu nghiệp vụ cho phép**.
- **Write-heavy counter/coordination:** không nhân bản/partition key mù vì mất atomic semantics; dùng data model/coordination phù hợp.
- **Large hot value:** giảm projection/page size; nén có cân nhắc CPU và bảo mật, hoặc không cache.
- **Hash-tag gom quá nhiều keys:** review placement/slot design; không thay Redis Cluster tags trong sự cố mà thiếu migration plan.

**Đừng tạo các bản sao key ngẫu nhiên để chia tải** nếu hệ thống cần invalidation/đồng bộ version chặt. Nhiều bản sao tăng write fanout, nguy cơ stale và chi phí memory; phải đo total benefit và giới hạn consistency.

## 16. Runbook D — Cache stampede, thundering herd và penetration

Các hiện tượng liên quan nhưng khác nhau:

| Vấn đề | Đặc điểm | Biện pháp ưu tiên |
| --- | --- | --- |
| **Stampede** | Nhiều callers đồng thời MISS **cùng key đang hot** | Single-flight, loader concurrency bound, jitter |
| **Thundering herd** | Nhiều keys hết hạn cùng mốc, lượng loads bùng phát | TTL jitter, staggered warmup, admission control |
| **Cache penetration** | Truy vấn liên tục keys không tồn tại, luôn MISS | Validate/rate limit, negative cache khi policy cho phép |
| **Breakdown do hot key** | Một key nóng bị xóa/expired, QPS nguồn tăng mạnh | Prewarm/hot-key protection/version |
| **Retry storm** | Một logical request tạo nhiều attempts tại Redis/DB | Bounded retries, jittered backoff, breaker |

Một số tín hiệu:

~~~text
HTTP requests:             10,000 / s
Cache effective HIT:           90%
Normal source reads:        ~1,000 / s

Redis outage, unbounded full fallback:
Possible source reads:     ~10,000 / s
Source amplification:          10x
~~~

Đây là phép tính đơn giản nếu mỗi request fallback bằng một source read; concurrency coalescing, retries và negative caching làm số thực khác đi. **Đừng chỉ đếm cache misses để suy DB QPS**: một MISS có thể có nhiều retries hoặc nhiều callers cùng chờ một loader.

### Hành động khi đang có herd

1. Kiểm tra Redis ERROR vs MISS, source connection pool/queue và source QPS.
2. **Đặt hard ceiling** cho loader concurrency và queue length; shed/fail fast khi vượt.
3. Tạm dừng prewarm hoặc refresh không thiết yếu.
4. Với Caffeine/loader hỗ trợ, dùng single-flight nội JVM; muốn trên nhiều JVM phải có coordination hoặc cache protocol phù hợp.
5. Có thể trả stale public content **trong độ cũ cho phép**, không áp cho authz/checkout/balance.
6. Khi backend hồi phục, cho breaker **half-open probes hữu hạn**, tránh mọi instances cùng flush/reload.
7. Xác minh source QPS, HTTP p99 và stale-read đều trở lại budget.

**Một distributed lock không tự động giải quyết mọi stampede**: lease hết hạn, holder chết hoặc retry có thể cho nhiều loaders chạy; nếu dùng lock, cần expiry/fencing và test concurrency. Đôi khi bounded fallback + source scaling + stale policy đủ an toàn hơn một lock phức tạp.

## 17. Runbook E — Phát hiện dữ liệu cũ (*stale reads*)

Một response HTTP 200 và cache HIT nhanh **không chứng minh kết quả đúng**. Stale là thuộc tính so với một nguồn có thẩm quyền và **một hợp đồng độ mới**.

Ví dụ:

~~~text
Source DB product P42: price=120, version=8, committed T0.
Redis L2 product P42: price=100, version=7.
Caffeine L1 JVM B:   price=100, version=7.
GET sau commit:      trả v7, vượt stale budget.
~~~

### Triage khi có báo cáo “dữ liệu không cập nhật”

1. Xác nhận **product/resource, tenant/scope, loại API, timestamp** bằng opaque reference, không đưa PII/key thô vào ticket.
2. Đọc **nguồn có thẩm quyền** bằng request/transaction độc lập; xác định source version, commit status và delete/permission status.
3. Kiểm tra cached value/version ở **đúng region, key schema, L1/L2 và deployment cohort** theo công cụ được phê duyệt.
4. So mốc **source commit → index publish → invalidation enqueue → consumer complete → L1/CDN propagation → user observed result**.
5. Xác định hợp đồng: strong/read-your-writes, bounded eventual hoặc public best-effort. Một bản cũ trong ngân sách có thể hợp lệ; bản cũ gây sai quyền/giá chốt không hợp lệ.
6. Phân biệt **dữ liệu cũ** với một request truy vấn sai scope, serializer bug, rollout key-schema cũ, search index lag hoặc CDN cache stale.
7. Nếu có khả năng trả dữ liệu ngoài quyền hoặc làm sai giao dịch, **bypass/fail closed vùng liên quan ngay** theo policy; không chờ TTL.
8. Ghi nhận thời điểm cuối cùng còn phục vụ stale và xác nhận hội tụ bằng probes/transaction nguồn độc lập.

**Không sửa tay một Redis value** trong production nếu chưa kiểm tra source version, serializer và các writers khác: một SET thủ công có thể bị loader hoặc event cũ ghi đè và tạo cảm giác đã sửa xong.

## 18. Năm nguyên nhân chính của stale và dấu hiệu nhận biết

| Nguyên nhân | Dấu hiệu | Kiểm tra |
| --- | --- | --- |
| **TTL dài/không invalidation** | Source v8, cache v7 còn TTL | TTL policy, writer event, after-commit hooks |
| **Invalidation bị mất hoặc trễ** | Outbox pending, consumer errors, old key vẫn HIT | Event ID/version, DLQ, lag, retry |
| **Caffeine L1 ở JVM khác** | Redis đã v8/MISS nhưng chỉ một số replicas trả v7 | Per-instance L1 HIT/TTL, pubsub/invalidation fanout |
| **Late loader stale resurrection** | DEL thành công, sau đó key v7 xuất hiện lại | Concurrent MISS, source snapshot, SET order |
| **Search index/CDN chưa cập nhật** | DB v8, Redis query g8 chứa index g7 hoặc browser nhận old HTTP response | Index watermark, publication order, `Age`/`ETag`/Cache-Control |

Ngoài ra, có thể có:

- `@Cacheable` và `@CacheEvict` dùng **khác cacheName, manager hoặc key generator**.
- Negative cache NOT_FOUND vẫn tồn tại sau khi INSERT thành công.
- Redis replication bất đồng bộ làm mất một invalidation/write đã ACK trong failover.
- Spring `@Transactional` và AOP advice order khiến eviction xảy ra trước DB commit.
- Out-of-order event v8 tới sau v9 và write-through cache bị regress.
- Một batch update ảnh hưởng list/search/count nhưng code chỉ evict entity detail.

**Không “chữa stale” bằng cách giảm TTL mà không tìm nguyên nhân.** TTL ngắn có thể tăng source QPS/DB outage, trong khi cross-tenant HIT, late loader và publish generation sai vẫn xảy ra.

## 19. Phân biệt commit, invalidate ACK và user thật sự thấy bản mới

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant O as Outbox/Event
    participant R as Redis L2
    participant B as Caffeine L1 JVM B
    participant U as Reader
    W->>DB: UPDATE v8
    DB-->>W: COMMIT
    W->>O: Publish committed event
    O->>R: DEL key or publish generation g8
    R-->>O: ACK
    Note over R,B: B vẫn có v7 nếu event chưa tới
    U->>B: GET product
    B-->>U: v7 stale
    O->>B: Invalidate/update generation
    U->>B: GET lại
    B-->>U: v8 theo source
~~~

Có ít nhất **bốn mốc khác nhau**:

- **Source commit:** dữ liệu v8 đã được ghi bền theo DB transaction.
- **Event enqueued/delivered:** ý định invalidation đã được ghi/tiếp nhận.
- **Cache operation ACK:** một Redis DEL/SET đã được client xác nhận.
- **Consistency observed:** tất cả đường đọc thuộc phạm vi contract không còn trả v7.

Đối với bounded eventual consistency, cần đo propagation lag. Đối với read-your-writes, caller có thể mang **minimum sourceVersion** để bypass dữ liệu cache thấp hơn trong session hoặc đọc nguồn theo thiết kế; không chờ stale entry tự hết TTL.

**`@CacheEvict(beforeInvocation=false)` thường chỉ nghĩa sau khi method kết thúc bình thường**, không tự chứng minh after DB commit. `@TransactionalEventListener(AFTER_COMMIT)` bảo đảm timing khi transaction thực được quản lý, nhưng in-memory event có thể mất khi process crash sau commit. Outbox cải thiện độ bền, **không tự biến việc xóa Redis và Caffeine toàn cụm thành nguyên tử**.

## 20. Chẩn đoán key mismatch: xóa thành công nhưng sai entry

Một ví dụ:

~~~java
@Cacheable(cacheNames = "productDetailV3",
           cacheManager = "redisCacheManager",
           key = "@productKeys.of(#p0, #p1)")
public ProductSnapshot get(String tenantRef, String id) {
    return source.read(tenantRef, id);
}

@CacheEvict(cacheNames = "products", key = "#p1")
public void evict(String tenantRef, String id) {
    // WRONG REGION AND KEY: không chạm entry GET.
}
~~~

`ProductSnapshot` và bean `productKeys` là minh họa; đoạn EVICT được **cố ý viết sai** để nhận diện anti-pattern.

### Các bước xử lý

1. Dùng registry xác nhận logical region, `CacheManager` và **physical Redis prefix** đang dùng.
2. So exact **key factory** tại GET, PUT, EVICT, refresh và event consumer.
3. Xác định input scope có đủ tenant, locale, role, projection, sort/page và schema version.
4. Kiểm tra rolling deployment có cả V2/V3 readers/writers không; một region mới không tự xóa vùng cũ.
5. Test trên Redis cô lập với synthetic keys để thấy eviction đúng physical entry.
6. Không log/copy raw token/email/key thật để so sánh; dùng opaque test references và fingerprint đã được cho phép.
7. Sửa key/region mapping, rollout có canary và xem stale-version metrics.

**Mỗi lần clear region là một thao tác nguy hiểm về tải**, vì có thể đẩy mọi requests về nguồn. Khi cần khắc phục, ưu tiên invalidate exact affected keys/namespace theo kế hoạch, hoặc bypass temporary region, không FLUSHALL.

## 21. Late loader: vì sao DEL xong vẫn xuất hiện bản cũ?

Một race:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Redis
    participant S as DB/source
    participant B as Writer B
    A->>C: GET P42
    C-->>A: MISS
    A->>S: Load v7
    S-->>A: v7
    Note over A: A bị pause trước cache fill
    B->>S: COMMIT v8
    B->>C: DEL P42
    C-->>B: ACK
    A->>C: SET P42=v7
    Note over C: Cache v7 hồi sinh
~~~

Nếu incident có dạng **stale quay lại ngay sau khi vừa xóa**, kiểm tra concurrent source loaders, async cache fills, refresh jobs, TTL reset và thứ tự SET/DEL.

**Giảm tác động:** tạm thời bypass vùng hoặc dừng prewarm/refresh writers đáng nghi, giữ đường đọc source bounded; không liên tục DEL cùng một key vô hạn vì loader có thể lại ghi v7.

**Khắc phục bền:** một trong các chiến lược sau, tùy hợp đồng:

1. **Versioned keys/generation:** Reader capture generation g7 trước load, chỉ fill g7; writer commit v8 publish g8; readers sau commit dùng g8.
2. **Conditional write/fencing:** chỉ SET nếu version mới không thấp hơn active minimum version; compare/write phải nguyên tử theo backend/slot.
3. **Source validation trước publish:** so version hoặc revision khi cần tính đúng đắn; cân nhắc chi phí round-trip.
4. **Read-your-writes minimum version:** request có version tối thiểu không dùng cached value v7.
5. **TTL và stale budget:** chỉ áp khi nghiệp vụ cho phép eventual consistency và có thể sống với cửa sổ cũ.

Test bằng **CountDownLatch/barrier** để chặn reader giữa source load và cache fill, cho writer commit/invalidate, rồi nhả reader. Không dùng sleep ngẫu nhiên vì có thể bỏ sót interleaving.

## 22. Khi nào dữ liệu stale có thể được phục vụ?

Một runbook không nên trả lời đơn giản “Redis lỗi thì trả cache cũ”. Cần phân loại:

| Loại dữ liệu | Có thể stale? | Điều kiện |
| --- | --- | --- |
| Product description public | Có thể | Stale age bounded, không vi phạm pháp lý/visibility |
| Danh mục công khai ít thay đổi | Có thể | Cache policy đã công bố và có version/TTL |
| Search result có index lag | Có thể | Quy định ranking/visibility và publication lag rõ |
| Giá tham khảo không dùng chốt đơn | Tùy | Có ghi thời điểm giá; không dùng làm giá thanh toán |
| Giá checkout/giữ hàng | **Không** dùng stale để quyết định | Authoritative read/transaction |
| Tồn kho chốt đơn | **Không** dùng stale như cam kết | Source reservation protocol |
| Quyền truy cập/entitlement vừa revoke | **Không** khi cần revoke ngay | Authoritative authorization/version |
| Số dư, hạn mức thanh toán | **Không** dùng stale làm quyết định | Giao dịch có thẩm quyền |
| Reset token, OTP, credential | **Không** coi stale là hợp lệ | Security state/expiry/revocation |

Trong HTTP, `stale-if-error` có semantics ở tầng HTTP cache và có thể được CDN/browser hỗ trợ theo headers. **Nó không tự áp dụng cho Redis/Caffeine** nếu ứng dụng không triển khai policy tương đương. `stale-while-revalidate` cũng phải được đánh giá theo ranh giới và TTL của từng tầng.

Nếu một value đã bị Caffeine `expireAfterWrite` loại khỏi lookup thông thường, đừng giả định `getIfPresent` vẫn lấy được bản expired để trả stale. Muốn stale fallback có kiểm soát, thiết kế **separate retention/soft expiry/hard expiry** và kiểm tra đúng quyền trước khi trả.

## 23. Invalidation cho list/search/negative cache: tránh bỏ sót query

Sau khi sửa một sản phẩm, chỉ evict `productDetail` thường không đủ:

~~~text
Before: Product P42 ở category=office, price=100.
After:  Product P42 ở category=books, price=250.
~~~

Những vùng bị ảnh hưởng:

- Product detail `P42`.
- List `office`: P42 phải rời khỏi.
- List `books`: P42 phải xuất hiện.
- Price filters/ranges và trang sort theo price.
- Category counts, facets và aggregate summaries.
- Search result pages, ranking và index generation.
- Negative/empty query caches trước đây chưa có P42.
- Tenant/visibility-specific projections khi permission thay đổi.

**Không chỉ invalidate những pages đang chứa P42**: một query trước đây **không** chứa P42 có thể nay phải chứa nó.

### Kế hoạch khắc phục khi list stale

1. Xác định source transaction đã COMMIT và source/index generation đang queryable.
2. Tách **data source freshness** với **index publication lag**; không bump active generation khi index g8 chưa ready.
3. Liệt kê các cache families bị ảnh hưởng dựa trên dependency graph/registry.
4. Với query cache có cardinality cao, cân nhắc **category/index generation** thay vì quét từng query key.
5. Đặt deadline hội tụ và giới hạn tải warmup sau invalidation.
6. Kiểm tra rollback/outbox event để không tạo generation cho transaction đã rollback.
7. Test queries theo old/new category, sort/page boundaries, count/facets và negative caches.

**Một SQL UPDATE thành công không đồng nghĩa search index đã sẵn sàng cho result mới.** Cần đo source commit→index publish→cache read correct.

## 24. Multi-JVM Caffeine L1: Redis đã mới nhưng một số replicas vẫn cũ

Mẫu sự cố:

~~~text
JVM A: Caffeine L1 P42 v8
JVM B: Caffeine L1 P42 v7
Redis: P42 v8

Requests qua LB tới A -> đúng.
Requests qua LB tới B -> stale.
~~~

Dấu hiệu điển hình là **cùng endpoint thay phiên trả dữ liệu cũ/mới**, thường theo instance/AZ, trong khi Redis CLI cho thấy value đúng.

Các bước:

1. Xác nhận ứng dụng có Caffeine L1 và **mỗi JVM có cache riêng**, TTL riêng.
2. Đối chiếu source version và response version **theo instance**, dùng opaque trace/instance ID không chứa PII.
3. Kiểm tra invalidation fanout: pub/sub, message bus, version registry hoặc TTL-only policy.
4. Nếu event có thể bị mất khi JVM offline/redeploy, xác minh **reconciliation**, không chỉ push event một lần.
5. Tạm thời bypass L1 ở region có nguy cơ stale nếu policy cho phép và Redis/source còn capacity.
6. Nếu L1 phải được giữ, giảm stale window bằng version checks/short TTL theo contract; không tự tin rằng `Redis DEL` đã xử lý L1.
7. Kiểm tra Caffeine eviction/expiration, heap/GC và concurrency; invalidate toàn L1 có thể làm Redis QPS tăng đáng kể.
8. Sau remediation, active probes đọc qua **nhiều JVM** để xác nhận không còn stale, thay vì một GET từ operator laptop.

**`CompositeCacheManager` không tự cung cấp coherent L1/L2**, và cùng tên cache ở hai managers không biến chúng thành một object dùng chung. Cần explicit adapter, invalidation protocol và integration tests đa JVM.

## 25. Runbook F — Sai quyền truy cập hoặc lộ dữ liệu: ưu tiên ngăn rò rỉ

**Trigger SEV-1:** một request user/tenant A nhận cached value của B; cache HIT trả quyền đã bị thu hồi; key/trace chứa access token, số điện thoại, email hoặc dữ liệu nhạy không cần thiết; value private xuất hiện trong public CDN.

**Ưu tiên đầu tiên không phải làm HIT rate trở lại cao.**

1. **Cô lập đường cache bị ảnh hưởng:** tắt/bypass region hoặc route qua authoritative checks bằng flag đã được thiết kế. Nếu chưa an toàn, trả lỗi thích hợp **fail closed** cho operation nhạy.
2. Xác định affected endpoints, region names/key schema, tenant/permission dimensions và release/cohort; không phỏng đoán phạm vi chỉ từ một mẫu.
3. Gọi security/data owner và incident commander. Ghi lại quyết định có người chịu trách nhiệm.
4. Kiểm tra **authorization có chạy trước cached HIT không**. Spring `@Cacheable` có thể bỏ qua method body khi HIT; nếu repository là nơi duy nhất kiểm quyền, một HIT có thể bypass check.
5. So GET key factory với entity/service scope: thiếu tenant, role/policy version, locale hay visibility có thể tạo key collision logic.
6. Kiểm tra vùng public/private qua HTTP `Cache-Control` và CDN. Redis DEL không khiến edge cache tự xóa.
7. Xác định liệu raw token/PII đã có trong Redis key, logs, APM, RDB/AOF, backups và support ticket. Xử lý credential rotation/revocation theo playbook bảo mật khi cần.
8. Không đăng raw key/token vào incident channel. Chỉ dùng sanitized evidence và quyền truy cập giới hạn.
9. Fix code/key schema và cutover sang namespace an toàn. **Không dual-read** dữ liệu từ namespace cũ thiếu quyền cho tiện HIT.
10. Chỉ khôi phục cache sau khi test cross-tenant, role revoke và cache-hit authorization đều PASS.

**Chỉ xóa cache không khắc phục lỗi authorization trong code.** Nếu app tiếp tục dùng key thiếu scope, entries mới sẽ tiếp tục chia sai data.

## 26. Rollback transaction và outbox: tránh xử lý nhầm một sự cố cache

Một dữ liệu “không đúng như mong đợi” có thể do DB transaction **chưa commit hoặc đã rollback**, không phải Redis stale.

~~~text
T0 DB product P42 v7.
T1 Writer BEGIN UPDATE v8, chưa commit.
T2 Reader từ transaction khác có thể thấy v7 theo isolation.
T3 Writer ROLLBACK -> nguồn vẫn v7.
T4 GET trả v7 là ĐÚNG, không cần flush Redis.
~~~

Ngược lại:

~~~text
T0 DB COMMIT v8 và outbox event trong cùng transaction.
T1 Process crash trước khi consumer xử lý.
T2 Redis còn v7, outbox pending.
T3 Consumer retry/replay và invalidate.
~~~

Các kiểm tra cần làm:

- Source of truth đã **COMMIT** chưa? Dùng independent DB read, tránh đọc từ cùng transaction/persistence context writer.
- Spring `@CacheEvict(beforeInvocation=false)` **không tự đồng nghĩa** chạy sau commit; AOP advice ordering có thể gây eviction trước commit.
- `@TransactionalEventListener(AFTER_COMMIT)` có được gọi trong transaction thực không? In-memory event có thể mất nếu process crash sau commit.
- Outbox event có được **ghi cùng transaction DB**, chưa bị đánh dấu delivered sai, và có retry/backoff?
- Nếu event v9 được xử lý trước v8, value/cache generation có thể **giảm phiên bản** không?
- Nếu Redis DEL/SET timeout, ACK có thể bị mất sau khi server đã xử lý; **outcome không chắc chắn** cần retry idempotent/version-aware.
- Negative cache NOT_FOUND có bị giữ sau INSERT commit không? Event dùng key scope/region đúng không?

**Hành động khi outbox tắc:** giảm tốc consumer/retry storm nếu source/Redis bão hòa; xác nhận event ordering/version và replay theo idempotency policy; không tự “mark delivered” khi cache chưa hội tụ theo contract. Với quyền revoke tức thì, đừng trông chờ event bất đồng bộ mà thiếu authoritative gate.

## 27. Fallback có ngân sách: chống biến Redis outage thành DB outage

Khi cache không khả dụng, ứng dụng có thể đọc trực tiếp nguồn. Nhưng chuyển **100% HTTP traffic** xuống nguồn thường là bước nguy hiểm nhất nếu database được sizing cho mức MISS thấp.

Mô hình:

~~~text
10,000 req/s, cache effective HIT 90%:
  Normal DB load ~1,000 reads/s

Redis outage và mọi request fallback:
  Potential DB load ~10,000 reads/s

Tăng tải nguồn: xấp xỉ 10x, chưa kể retries.
~~~

Giới hạn cần rõ:

| Cơ chế | Bảo vệ điều gì? | Phần không tự giải quyết |
| --- | --- | --- |
| **Request deadline** | Không chờ vượt thời gian caller còn | Không giới hạn số requests đồng thời |
| **Bulkhead/semaphore** | Giới hạn source queries concurrent | Không bảo đảm value đúng |
| **Rate limit** | Giới hạn reads/s vào nguồn | Có thể phải từ chối requests |
| **Circuit breaker** | Ngừng liên tục gọi backend đang lỗi | Không cứu DB nếu fallback vẫn ồ ạt |
| **Single-flight** | Gom nhiều loads cùng key | Thường chỉ trong một JVM nếu không có protocol khác |
| **Bounded retry+backoff** | Tránh retries không ngừng | Không đảm bảo lệnh SET/INCR idempotent |
| **Stale fallback** | Giảm source pressure | Chỉ hợp lệ với data class/budget cho phép |
| **Load shedding** | Giữ hệ còn sống dưới quá tải | Một phần requests nhận lỗi |

Một pseudocode cho GET **không dùng được trực tiếp nếu chưa tích hợp policy/domain**:

~~~text
GET trustedKey with absoluteDeadline:
  authorize request at security boundary

  if cacheBreaker permits and remainingTime > minimumBudget:
      try cache GET within remaining operation budget
      on HIT:
          validate required scope/version
          return cached result
      on MISS:
          continue to source load
      on TIMEOUT/ERROR:
          increment cache_error; do not call it MISS

  if staleEligible AND businessPolicyAllows AND valueWithinHardStaleAge:
      return explicitly stale response with appropriate metadata

  if sourceBulkhead has no permit OR sourceRateLimit rejects:
      fail fast with documented error / service unavailable

  source = authoritativeRead with remaining deadline
  if source successful:
      optionally fill cache with version/fence and bounded TTL
      return source value (or valid NOT_FOUND)
  else:
      return source failure; NEVER synthesize NOT_FOUND from timeout
~~~

Nếu API có `read-your-writes` hoặc `minVersion`, cached/stale result thấp hơn minimum version **không hợp lệ**, kể cả thời gian stale còn dưới TTL.

**Không bật retry ba tầng** ở gateway+service+Redis driver mà không tính tổng attempts. Chỉ retry operations phù hợp, trong remaining deadline và có idempotency/unknown-outcome policy.

## 28. Bộ dashboard tối thiểu cho on-call

Một dashboard runbook nên hiển thị **cùng một cửa sổ thời gian**:

| Nhóm | Đồ thị/series | Cách đọc |
| --- | --- | --- |
| User impact | HTTP throughput, 5xx, p95/p99, timeout | Tác động thật tới caller |
| Cache path | HIT/MISS/ERROR theo `cache`, `layer` | Cache lạnh vs cache hỏng |
| Cache latency | GET/PUT/LOAD/REFRESH histogram | Giai đoạn nào gây p99 |
| Redis client | Pool wait, pending commands, connect/command failures | Chờ trước/ngoài server |
| Redis server | CPU, memory, evictions, `INFO` stats | Server/instance pressure |
| Topology | Primary/replica status, failover/reconnect | Thời gian recovery thực |
| Source DB | QPS, pool wait, query p99, saturation | Fallback có sắp gây outage |
| Cache correctness | Source/cache version mismatch, stale serve | Dữ liệu cũ/sai quyền |
| Invalidation | Outbox pending, lag, errors, replay attempts | Mất/trễ event |
| JVM | GC pause, heap, Caffeine stats/evictions | L1 làm chậm application |
| Rollout | Release, flags, key-schema version, region | Liên hệ thay đổi |

Các metric names tùy đội triển khai; một danh mục logical:

~~~text
app.cache.read.duration{cache,layer,outcome}
app.cache.write.duration{cache,layer,outcome}
app.cache.load.duration{cache,source,outcome}
app.cache.refresh.duration{cache,mode,outcome}
app.cache.invalidation.duration{cache,outcome}
app.cache.stale_serve.total{cache,policy}
app.cache.version_mismatch.total{cache,policy}
app.cache.fallback.total{cache,outcome}
app.cache.retry.total{cache,operation,error_class}
outbox.pending{event_family}
~~~

Trong Micrometer/Prometheus, tên series có thể được chuẩn hóa và có hậu tố `_seconds_bucket`, `_count`, `_sum`; **không giả định** tất cả metric có sẵn khi chưa thêm instrumentation.

**Không dùng user ID, tenant ID, raw key, access token hoặc từng HMAC digest làm metric labels**. Điều tra hot key dùng mô hình sampling và quyền phù hợp, không public per-key labels.

## 29. Truy vấn Prometheus minh họa để khoanh vùng sự cố

Giả sử application đã xuất `app_cache_read_duration_seconds_count` có labels `cache`, `layer`, `outcome`.

**Tỷ lệ ERROR theo vùng và tầng:**

~~~promql
sum by (cache, layer) (
  rate(app_cache_read_duration_seconds_count{outcome="error"}[5m])
)
/
clamp_min(
  sum by (cache, layer) (
    rate(app_cache_read_duration_seconds_count[5m])
  ),
  0.001
)
~~~

**MISS rate (không trộn lỗi thành MISS):**

~~~promql
sum by (cache, layer) (
  rate(app_cache_read_duration_seconds_count{outcome="miss"}[5m])
)
~~~

**p99 Redis L2 HIT latency từ classic histogram, nếu đã publish buckets:**

~~~promql
histogram_quantile(
  0.99,
  sum by (le, cache) (
    rate(app_cache_read_duration_seconds_bucket{
      layer="l2",outcome="hit"
    }[5m])
  )
)
~~~

**Giới hạn:** tên metric và histogram buckets chỉ mang tính minh họa; phải xác minh exposition thực. `histogram_quantile` là ước lượng phụ thuộc buckets và sample size. **Không lấy trung bình p99 từ từng JVM**; gộp histogram buckets rồi tính quantile trên fleet. Khi traffic thấp, percentile dễ nhiễu.

Tỷ lệ GET lỗi không phản ánh mọi lỗi `Cache.put/DEL`; xem operation-specific metrics riêng. Một tỷ lệ lỗi bằng 0 vì circuit breaker **đã ngừng gửi Redis calls** không chứng minh Redis khỏe — hãy xem traffic, breaker state và HTTP/source QPS song song.

## 30. Runbook dọn một vùng/key lỗi: exact-scope, dry run, throttled

Nếu đã xác định một region chứa dữ liệu không hợp lệ và cần cleanup, tránh hành động xóa mọi cache:

1. Xác nhận **cache family, owner, security classification** và source/fallback capacity.
2. Chọn scope nhỏ nhất: một key bị lỗi, một tenant partition đã được phê duyệt, một **region version** hoặc generation.
3. Với schema đổi không tương thích, ưu tiên **switch sang namespace mới** thay vì scan/delete hàng triệu keys ngay trong giờ cao điểm.
4. Dừng writers cũ và late async jobs trước cleanup; nếu không keys sẽ xuất hiện lại.
5. Dry-run phạm vi physical prefix trên Redis cô lập/được audit: dự kiến số keys, memory, cluster nodes, command impact.
6. Với nhiều keys, dùng **bounded SCAN** per applicable node và xác minh exact approved prefix; SCAN không phải snapshot nguyên tử.
7. Nếu được phê duyệt, `UNLINK` có thể giảm thời gian memory deallocation trên đường lệnh; logic key biến mất nhưng memory reclaim có thể trễ. `DEL`/batch chọn theo môi trường.
8. Giới hạn batch size/rate, dừng khi Redis CPU/p99 hoặc source QPS vượt ngưỡng.
9. Xác minh residual keys và **không còn writers**, theo dõi stale reads sau cleanup.
10. Ghi lại mốc cleanup, độ dài TTL cũ, retention của backup và điều kiện rollback/retirement.

**Không dùng `FLUSHALL`, `FLUSHDB`, `KEYS *` tùy tiện** để xóa một region. `Cache.clear()` của Spring Redis cũng cần được đánh giá batching/scan strategy, vì một region lớn có thể tạo tải. Quy trình cleanup yêu cầu explicit approval, không được gọi như phản ứng mặc định khi thấy stale.

## 31. Phục hồi sau Redis outage: tránh cold-cache stampede

Redis đã đáp ứng PING trở lại **không có nghĩa** ứng dụng nên lập tức nạp 100% traffic hay chạy toàn bộ prewarm jobs.

Thứ tự khôi phục:

1. Kiểm tra Redis topology/role ổn định và client reconnect/command errors giảm.
2. Xem nguồn DB/search hiện có backlog/connection saturation hay chưa; không mở breaker toàn bộ khi nguồn còn yếu.
3. Bật một lượng **half-open probes có giới hạn** để xác minh GET/SET/DEL và latency theo cache family.
4. Đảm bảo serializers, schema version và key/tenant scope vẫn hợp lệ sau failover/restart.
5. Cho một phần traffic quay lại Redis, tăng dần khi HTTP p95/p99 và DB QPS ổn.
6. Prewarm **hot set** theo budget; tránh warm toàn bộ keys deep-page, long-tail và personal query.
7. Dùng TTL jitter/coalescing để tránh ngay sau refill mọi entry lại hết hạn cùng lúc.
8. Theo dõi cache HIT/MISS/ERROR theo L1/L2, Redis memory, evictions, source QPS và retry traffic.
9. Kiểm tra **freshness/invalidation lag**: restored cache data cũ có thể được đọc nếu thiếu version/generation guard.
10. Chỉ đóng incident khi user-facing SLO, DB capacity và consistency probes đều PASS, không chỉ Redis metrics.

**Redis RDB/AOF restore có thể khôi phục snapshot cũ** trong một số tình huống; không được coi backup mới restore là source of truth. Nếu key chứa state của phiên bản cũ không còn phù hợp, chuyển namespace hoặc invalidate theo protocol đã kiểm tra.

## 32. Định nghĩa “đã khôi phục” bằng tiêu chí đo được

Một bản báo cáo “Redis OK” chưa đủ. Với một incident nghiêm trọng, **Definition of Recovered** nên có các điều kiện cụ thể:

~~~text
User-facing:
  HTTP 5xx and p95/p99 returned to agreed SLO for stable window.
  No confirmed cross-tenant/unauthorized reads.
  Public freshness window within published budget.

Cache:
  HIT/MISS/ERROR rates match workload-normal baseline or planned cold start.
  Redis client timeouts/retries/reconnects controlled.
  Caffeine L1 instances converge; no stale version after SLA.
  Cache writes/invalidations actually complete as designed.

Source:
  DB/search QPS, pool wait and saturation under safe capacity.
  No runaway fallback/prewarm/retry backlog.

Topology:
  Redis primary/replica or Cluster slots stable.
  No repeated failover or stuck client topology.

Delivery:
  Outbox/invalidation events not stuck beyond policy.
  Event version monotonic; no late-loader stale resurrection.

Operations:
  Flags/config and exact mitigation time documented.
  Temporary overrides have owner, rollback and expiry.
~~~

**Mỗi điều kiện cần gắn ngưỡng và khoảng quan sát theo hệ thống thực tế**, không cố định SLO 100 ms cho mọi sản phẩm. Nếu không có đủ telemetry để chứng minh một điều kiện, báo **chưa xác minh**, không đánh dấu pass bằng cảm giác.

Với một sự cố có khả năng lộ dữ liệu nhạy, cần hoàn thành thêm các bước **security incident response và credential/backup/log remediation** theo chính sách, ngay cả khi API latency đã bình thường.

## 33. Case study A — Redis outage kéo theo database quá tải

Giả sử hệ thống catalog có 12 Spring Boot replicas, Redis shared cache, HTTP traffic 6.000 req/s, effective HIT bình thường 92%. Nguồn DB được sizing theo baseline, không mặc định đủ sức nhận mọi request.

### Timeline minh họa

| Mốc | Tình huống | Dấu hiệu |
| --- | --- | --- |
| 09:00 | Redis primary bị mất kết nối | Redis client connection errors tăng |
| 09:01 | Application retry 3 lần mỗi GET | GET p99 và pending requests tăng |
| 09:02 | Mọi request chuyển xuống DB | Source QPS tăng từ khoảng 480 lên tới 6.000/s |
| 09:03 | DB pool chờ, timeout | HTTP 5xx tăng dù Redis failover đang tiến triển |
| 09:04 | Breaker mở, source fallback được giới hạn | DB query queue bắt đầu giảm |
| 09:06 | Sentinel/driver reconnect primary mới | Redis GET bắt đầu có replies |
| 09:08 | Half-open probes, traffic được tăng dần | Redis errors, DB saturation giảm |
| 09:12 | SLO API ổn trong cửa sổ quan sát | Khởi động bounded hot-key warmup |

Các mốc chỉ minh họa một **kịch bản huấn luyện**, không phải RTO bảo đảm của Redis/Sentinel.

### Bài toán và hành động

Nguồn trước incident:

\[
6000\times(1-0.92)=480\ \mathrm{reads/s}.
\]

Sau Redis outage, nếu không có giới hạn: khoảng **6.000 reads/s**, tăng **12,5 lần**. Retry ở DB có thể làm cao hơn, còn single-flight có thể giảm. **Không sử dụng một phép tính này thay load test.**

Thứ tự xử lý:
1. Xác định lỗi GET là **ERROR**, không phải cache MISS thật.
2. Dừng retries vô hạn và background warmup/refresh thừa.
3. Mở Redis breaker/giới hạn attempts theo deadline; bật source bulkhead/rate limit.
4. Với public descriptions đã được phép stale, áp policy stale có hard limit; với quyền/checkout, đọc nguồn hoặc fail closed.
5. Điều tra Sentinel/client topology và Redis server riêng; tránh manual promotion nếu chưa đủ thẩm quyền.
6. Khi Redis trở lại, khôi phục traffic **theo nhịp nguồn và cache**, không bật đồng loạt.
7. Kiểm tra read correctness và Redis replication/write loss trước khi kết luận đã phục hồi.

**Phản tác dụng cần tránh:** tăng Redis timeout từ 100 ms lên 10 giây khi HTTP deadline chỉ 300 ms; như vậy có thể giữ threads lâu hơn và khiến API thất bại trước khi fallback.

## 34. Tình huống B — Một sản phẩm hot gây tail latency và stampede

Giả sử một buổi phát hành sản phẩm có `P-HOT` được truy cập hàng chục nghìn lần/giây. Một key Redis có nhiều GET, value 300 KiB, TTL đúng bằng 5 phút; mỗi lần expire làm hàng chục replicas cùng MISS.

### Dấu hiệu

~~~text
Redis total QPS bình thường, nhưng một node/slot egress tăng mạnh.
Redis GET latency p99 tăng trên node sở hữu key nóng.
Source product read QPS tăng đột biến mỗi 5 phút.
Caffeine L1 mỗi JVM expire cùng thời điểm.
HTTP tail latency có chu kỳ đồng bộ với cache expiration.
~~~

### Quy trình xử lý

1. Xác nhận đây là hot **read** hay write-heavy counter, và key thuộc family nào.
2. Đo per-node network/CPU/latency; đừng lấy `SLOWLOG` thấp làm bằng chứng không có vấn đề.
3. Kiểm tra số bytes mỗi response, serializer cost, số callers cùng key và loader attempts.
4. Giảm payload bằng projection/page-limited response nếu nghiệp vụ cho phép.
5. Nếu data public/được phép stale, dùng L1 Caffeine/refresh policy **có version/invalidation**; không thêm bản sao local cho permission-sensitive value tùy tiện.
6. Dùng single-flight ở từng JVM và bounded distributed coordination nếu lợi ích đáng kể; test lease/fencing.
7. Tránh đồng bộ expiration bằng jitter/prewarm có ngân sách, phù hợp freshness SLO.
8. Nếu `{hash-tag}` ép nhiều keys vào cùng Redis Cluster slot, review placement với cluster owner và migration plan.
9. Sau thay đổi, so GET p99, node skew, source QPS, cache hit và stale age.

**Không tạo random suffix cho mỗi GET** để “chia hot key”: nó phá HIT rate và làm source queries tăng. Một giải pháp replication/sharding read-hot keys phải duy trì **tính tương đương value và invalidation**; nếu không, sự cố hiệu năng có thể biến thành stale data.

## 35. Tình huống C — Cache stale sau UPDATE và một JVM bỏ lỡ event

Một service bán hàng có Redis L2 và Caffeine L1 trên 8 replicas. Nguồn DB có sản phẩm v7, sau PATCH commit thành v8.

~~~text
T0 JVM A và JVM B L1 đều chứa v7.
T1 PATCH sản phẩm trên JVM A: DB COMMIT v8.
T2 Redis DEL P42 -> ACK.
T3 JVM A L1 invalidate P42.
T4 JVM B offline lúc invalidation event đến.
T5 JVM B trở lại, tiếp tục trả v7 từ local L1.
T6 User thấy bản mới/cũ xen kẽ theo load balancer.
~~~

Một operator chỉ xem Redis thấy key MISS/SET v8 rồi kết luận đã sửa xong sẽ **bỏ qua sự cố thực ở L1**.

### Quy trình xử lý

1. Đọc version/source commit qua transaction độc lập, xác minh v8 thực sự đã COMMIT.
2. Chạy probes qua nhiều instances/cohorts, đối chiếu response version an toàn.
3. Xác định TTL/Caffeine refresh policy và invalidation fanout; kiểm tra consumer offline/missed event.
4. Nếu hợp đồng yêu cầu tức thì, bypass L1 có kiểm soát hoặc dùng version gate; không chỉ đợi TTL.
5. Thiết kế reconciliation khi JVM reconnect/consumer resume, không dựa vào event fire-and-forget.
6. Test late loader: reader v7 bị pause trước cache fill, writer commit v8 rồi DEL, reader tiếp tục PUT v7. Cần version/fencing/generation.
7. Nếu list/search còn g7, kiểm tra **index publish** trước khi bump active generation.
8. Kiểm tra rollback update không phát value v8 chưa commit.
9. Đo stale-read duration, Redis GET/SET, L1 HIT/MISS và source QPS sau remediation.

**Định nghĩa đã sửa:** một request mới sau mốc bắt buộc theo contract không thể được phục vụ v7 từ bất kỳ JVM/region nào đã được cam kết nhất quán. Cần active probes và bằng chứng, không chỉ một lần Redis DEL.

## 36. Diễn tập định kỳ bằng fault injection có kiểm soát

Một runbook chưa được diễn tập có thể thiếu quyền truy cập, dashboard hoặc feature flag đúng lúc cần. Hãy tổ chức **game day** trên staging/test cluster, định kỳ theo nhu cầu rủi ro, với người chịu trách nhiệm, rollback plan và cách kết thúc an toàn.

| Diễn tập | Cách gây lỗi trong môi trường cô lập | Điều phải quan sát và khôi phục |
| --- | --- | --- |
| Redis connection refused | Tắt listener test | Error classification, bounded fallback |
| TCP blackhole | Proxy drop packets | Connect timeout khác refused, request deadline |
| Pool exhaustion | Giữ toàn connection test pool | Pool borrow wait, backpressure |
| Command timeout/ACK loss | Proxy delay/drop reply | Unknown write outcome, retry guard |
| Sentinel primary failover | Test primary crash/promote | Driver discovery, reconnect, RTO theo SLO |
| Redis Cluster slot movement | Test reshard/driver refresh | MOVED/ASK, đúng slot, không retry storm |
| Big value | Tạo bounded oversized payload | Deserialize/network/heap impact |
| Hot key expires | Nhiều concurrent requests cùng key | Loader amplification, source QPS |
| Thousands of keys expire | Fake clock/staged TTL | Jitter, source load shedding |
| Caffeine JVM misses event | Tắt consumer test khi writer commit | Stale window, reconnect reconciliation |
| Late loader | Latch giữa load và cache fill | Không resurrect old version |
| Outbox delayed/replayed | Pause consumer, gửi duplicate/out-of-order | Lag, idempotency/version |
| Search index lag | Chặn index publication test | Không cache g7 dưới g8 |
| Cross-tenant key collision | Synthetic tenants, same product ID | Không lộ dữ liệu ngoài quyền |
| Cache schema migration | Blue/green readers V2/V3 | Không deserialize nhầm, rollback an toàn |
| Redis cold restore | Restore test snapshot cũ | Không promote stale data sai version |

**Không dùng production Redis để chạy `FLUSHALL`, block network hoặc kill primary chỉ vì muốn diễn tập**, nếu không có quy trình chaos engineering riêng, phê duyệt và kế hoạch đảm bảo an toàn. Một test `connection refused` không thay thế silent blackhole vì thời gian chờ khác hẳn.

### Tiêu chí chấm điểm game day

- Người trực tìm đúng runbook/dashboard trong phạm vi phân quyền.
- Phân loại được lỗi cache, nguồn, hot key hay stale trong một khoảng mục tiêu.
- Không đưa raw PII/secrets vào ticket/log.
- Biện pháp giảm tải không đẩy source vượt budget.
- Không chấp nhận stale cho permission/checkout.
- Thực hiện rollback feature flag/schema nếu có, không xóa keyspace ngoài phạm vi.
- Có số liệu trước/sau: HTTP SLO, source QPS, cache error/HIT và freshness.
- Tổng kết những thao tác không rõ ràng vào runbook cùng owner và ngày review.

## 37. Các anti-pattern phải tránh khi xử lý incident

| Anti-pattern | Vì sao nguy hiểm? | Phương án tốt hơn |
| --- | --- | --- |
| Redis timeout ⇒ MISS | Che outage, làm nguồn bùng tải | Tách ERROR, bounded fallback |
| Tăng mọi timeout/retry khi Redis down | Giữ threads, retry storm | Absolute deadline, breaker/backoff |
| `FLUSHALL` vì một key stale | Cold cache toàn hệ, DB outage | Scoped invalidate/bypass |
| `KEYS *` hoặc `MONITOR` trên production không phê duyệt | High overhead/PII leak | Metrics và bounded audit |
| Thấy Redis DEL ACK ⇒ mọi L1 sạch | Caffeine từng JVM riêng | Fanout/version/probes |
| Tăng TTL để chữa DB overload | Dữ liệu có thể stale vượt SLA | Admission, source budget, correct invalidation |
| Dùng stale cho quyền/revocation/checkout | Sai nghiệp vụ hoặc security | Authoritative gate/fail closed |
| Redis `SLOWLOG` trống ⇒ client ổn | Pool/network/serializer có thể chậm | Driver & app timers |
| Pool wait cao ⇒ chỉ tăng pool size | Che leak, tăng concurrency | Chẩn đoán leak/backpressure |
| Hot key ⇒ thêm suffix random | Phá cache reuse/consistency | Coalescing, bounded replica strategy |
| Hot key ⇒ duplicate values không invalidate | Bản sao cũ gây wrong results | Versioned fanout/TTL policy |
| Outbox event cũ SET đè version mới | Stale regression | Monotonic version/fencing |
| Khi rollback DB, cache tự rollback | Redis writes độc lập DB transaction | After-commit/outbox protocol |
| Redis recover ⇒ bật 100% prewarm | Cold-start stampede | Gradual ramp/priority hot set |
| Xóa cache trước khi dừng old writer | Keys hồi sinh | Drain/cancel writers rồi scoped cleanup |
| Một request test OK ⇒ incident resolved | Chưa kiểm nhiều JVM/tenants/regions | Probes/fleet SLO |
| Dùng raw key/email làm metric label | Cardinality explosion/PII leak | Bounded family/outcome labels |
| Chỉ quan sát HIT rate | Che data stale, HTTP 5xx, source pressure | Latency+error+freshness+source QPS |
| Rollback sang V2 thiếu permission dimension | Cross-tenant leak tái diễn | Bypass/authoritative source |
| Coi `Cache.clear()` là thao tác nhẹ | Có thể quét/xóa nhiều keys | Evaluate writer/batch policy và load |
| Không dọn temporary flags | Hệ tiếp tục bypass, chi phí tăng | Owner, expiry và post-incident review |

## 38. Checklist dùng khi trực sự cố

~~~yaml
# Checklist runbook minh họa, không phải cấu hình Spring/Redis chạy trực tiếp.
service: DATA_CACHING
chapter: Vận hành
topic: Viết hướng dẫn xử lý cache lỗi, điểm nóng và dữ liệu cũ
incident:
  startTime: recorded-with-timezone
  severity: based-on-user-and-correctness-impact
  scope: cache-family-backend-region-cohort
  incidentCommander: named
  sourceOwnerAndCacheOwner: contacted
triage:
  httpLatencyAnd5xx: checked
  cacheHitMissError: distinguished
  clientPoolAndPending: checked
  redisTopologyAndMemory: checked
  sourceQpsAndPool: checked
  sourceVersionAndFreshness: verified
  hotKeysAndLargeValues: assessed-with-privacy
containment:
  dataAccessSafety: before-performance
  cacheBypass: scoped-only-if-safe
  sourceBulkhead: bounded
  retriesAndDeadlines: bounded
  backgroundWarmupRefresh: throttled-if-needed
  regionCleanup: no-unapproved-flushall
recovery:
  topologyAndClient: stable
  trafficRamp: gradual
  sourceCapacity: safe
  outboxAndL1Coherence: verified
  staleReads: within-contract
  apiSlo: restored-and-observed
communication:
  impactAndTimeline: documented
  secretsAndPiiInLogs: forbidden
  customerStatus: according-to-incident-process
followup:
  temporaryOverrides: tracked-with-expiry
  rootCauseHypotheses: evidence-backed
  regressionAndChaosTests: scheduled
  ownerAndRunbookReview: assigned
~~~

**Câu hỏi trước mỗi lệnh có thể gây tác động:**

1. Mục đích là giảm latency, giảm tải nguồn hay ngăn trả dữ liệu sai?
2. Tác động chỉ một region/key hay toàn Redis instance/Cluster?
3. Đã xác minh nguồn có thẩm quyền và customer/tenant scope chưa?
4. Người trực có quyền/approval phù hợp không?
5. Tác động tới DB/search QPS nếu cache đột ngột MISS là bao nhiêu?
6. Có cách rollback flag/config và điều kiện dừng thao tác không?
7. Lệnh này có thể lộ raw key/token hoặc chặn Redis không?
8. Có biết số replicas Caffeine và ứng dụng cũ còn đang ghi không?
9. Kiểm thử trước trên staging hoặc dùng dry run được không?
10. Metric nào sẽ chứng minh hành động vừa làm đã cải thiện hệ thống?

**Không thể trả lời các câu hỏi này** là dấu hiệu phải escalation, thay vì tự ý thao tác keyspace diện rộng.

## 39. Mẫu bàn giao và thông báo cập nhật tình trạng incident

Để nhiều người phối hợp, thông điệp cần đủ **dữ kiện và quyết định**, không chỉ “Redis đang lỗi” hoặc “đã restart xong”.

### Bản cập nhật nội bộ đầu tiên

~~~text
Incident: INC-CACHE-<ID tổng hợp>
Start: <timestamp + timezone>
Severity: <P0/P1/P2 theo tổ chức>
Affected: <API/cache family/backend/deployment cohort>
Customer impact: <latency/5xx/stale/scope>
Last known good source version / freshness budget: <verified>
Observations:
  HTTP p99 = ...
  cache GET ERROR/MISS/HIT = ...
  Redis client pool wait / reconnect = ...
  Source QPS and saturation = ...
Current containment:
  <bounded fallback/bypass/throttle/stop rollout>
Safety constraints:
  <No stale for authz/checkout; no FLUSHALL; no raw PII logging>
Owner / next checkpoint: <role/time>
Uncertainty: <what has NOT been verified>
~~~

### Bản cập nhật sau khi giảm tác động

~~~text
Action at <time>:
  <one scoped change>
Result measured at <time>:
  HTTP p99 before/after = ...
  Cache ERROR before/after = ...
  DB/source QPS before/after = ...
  Latest stale version observed / age = ...
Remaining risk:
  <old L1 values, pending outbox, unstable topology, etc>
Next action and safety gate:
  <gradual ramp, version probe, source verification>
~~~

Một thông báo bên ngoài cho khách hàng phải theo **quy trình truyền thông sự cố của tổ chức**, không công bố nội bộ chi tiết topology, token, Redis keys hoặc dữ liệu khách hàng. Nếu sự cố có rò dữ liệu, cần phối hợp legal/security owner theo chính sách.

### Sau sự cố: postmortem không đổ lỗi

Ghi lại:

1. Impact và customer-visible timeline, timestamp có timezone.
2. Trigger ban đầu và những điều kiện khiến tác động khuếch đại (retry storm, thiếu source bulkhead, stale L1...).
3. Detection gap: alert/metric nào không có hoặc báo muộn?
4. Mitigation nào có ích, cái nào làm source QPS xấu hơn?
5. Các câu lệnh/flags đã thay đổi, ai phê duyệt và khi nào revert.
6. Correctness: có stale vượt SLA, wrong-tenant/permission value hoặc loss of write không?
7. Workload/capacity trước–trong–sau, và RTO đo end-to-end.
8. Điều gì trong runbook không hoạt động/khó hiểu?
9. Regression tests, dashboards, owner và thời hạn follow-up.
10. Nếu có dữ liệu nhạy, kết quả incident response và retention remediation cần thiết.

**“Redis đã hồi phục” không phải root cause analysis**. Cần biết lỗi khởi phát, đường lan truyền và vì sao hệ thống không cô lập được hư hỏng.

## 40. Câu hỏi tự kiểm tra và bài tập diễn tập

1. Tại sao Redis TIMEOUT không được đếm là cache MISS?
2. Khi Redis GET p99 cao nhưng Redis `SLOWLOG` trống, ba vị trí cần kiểm tra tiếp là gì?
3. Phân biệt connect timeout, pool acquisition wait và command timeout.
4. Vì sao tăng timeout thường khiến outage nặng thêm khi HTTP deadline ngắn?
5. Nếu cache HIT 90% ở 10.000 req/s, tính source reads cơ bản trước/sau Redis outage và nêu giả định.
6. Bulkhead khác circuit breaker và rate limiter về trách nhiệm?
7. Nêu hai lý do không dùng `FLUSHALL` để sửa một region stale.
8. `SCAN MATCH` có cung cấp snapshot nguyên tử trên Redis Cluster không?
9. Redis `UNLINK` khác `DEL` ở bước reclaim memory ra sao?
10. Redis server CPU thấp có chứng minh không có hot key không?
11. Nếu một key nhận quá nhiều GET, những metric nào giúp phân biệt CPU, network, serializer và source load bottleneck?
12. Vì sao copy một hot key thành nhiều biến thể random có thể làm HIT rate tệ hơn?
13. Thế nào là cache stampede khác thundering herd?
14. TTL jitter có thể giảm hiện tượng gì nhưng không tự sửa vấn đề correctness nào?
15. `@Cacheable(sync=true)` có đảm bảo single-flight trên nhiều JVM không?
16. Khi Redis bị lỗi, vì sao stale fallback có thể cho public description nhưng không cho permission revoke?
17. Tại sao Caffeine L1 tại JVM B có thể tiếp tục trả v7 dù Redis đã DEL?
18. Mô tả late-loader race bằng các mốc GET MISS, source v7, writer commit v8, DEL và SET v7.
19. Dùng generation/version fence ngăn old loader ghi lại snapshot cũ như thế nào?
20. `@CacheEvict(beforeInvocation=false)` có bảo đảm after DB COMMIT không?
21. `@TransactionalEventListener(AFTER_COMMIT)` có tự bảo đảm event không mất sau process crash không?
22. Transactional outbox giúp gì và tại sao vẫn có cửa sổ stale sau commit?
23. Một event v8 tới sau v9 có thể làm cache regress nếu consumer SET trực tiếp không?
24. Khi INSERT product sau negative cache NOT_FOUND, phải làm gì?
25. Vì sao danh sách category cũ và mới đều có thể phải invalidate khi một product đổi category?
26. Nếu search index còn g7 mà code đã publish generation g8, lỗi gì có thể xảy ra?
27. Phân biệt Redis source version, key schema version và HMAC secret version.
28. Redis Sentinel failover hoàn tất có đủ chứng minh API đã hồi phục theo SLO không?
29. `MOVED/ASK`, `READONLY`, `CROSSSLOT` khác nhau thế nào về cách xử lý?
30. Khi khôi phục Redis, vì sao phải mở traffic dần và giới hạn prewarm?
31. Đặt một điều kiện recovery cho API, nguồn DB và độ mới thay vì chỉ PING Redis.
32. Khi phát hiện cross-tenant cache HIT, bước ưu tiên đầu tiên là gì?
33. Tại sao sửa bằng Redis DEL mà không sửa authorization/key scope là không đủ?
34. Kể ba nguồn có thể còn giữ PII trong key sau khi TTL live Redis kết thúc.
35. Một histogram p99 phải được aggregate giữa nhiều JVM như thế nào?
36. Vì sao không dùng raw key hoặc HMAC digest per-key làm metric label?
37. Cách chứng minh một sự cố chỉ ảnh hưởng L1 JVM B chứ không phải Redis toàn cụm?
38. Thiết kế fault injection phân biệt connection refused và silent blackhole.
39. Làm sao mô phỏng mất ACK sau Redis SET mà vẫn kiểm tra unknown outcome đúng?
40. Hãy thiết kế runbook 15 phút cho một endpoint có hot key, stale rate tăng và DB saturation cùng lúc.

### Bài thực hành nhóm: điều hành một incident ảo

Giảng viên có thể cấp cho nhóm các số liệu sau:

~~~text
08:59  HTTP p99=90ms; Redis GET error=0.1%; DB QPS=500.
09:00  Rollout key schema v5 lên 50% instances.
09:01  Redis MISS tăng mạnh; DB QPS=3,500.
09:02  Một hot category query hết TTL đồng loạt.
09:03  Search index vẫn g27; code publish generation g28.
09:04  Stale result xuất hiện ở một AZ có Caffeine L1 cũ.
09:05  DB pool wait tăng; HTTP p99=900ms; 5xx=7%.
~~~

**Yêu cầu thực hiện trên giấy, không thao tác hệ thống thật:**

- Phân loại ít nhất **ba nguyên nhân đồng thời**: rollout key schema/cold keys, herd/source saturation và generation/L1 coherence.
- Chọn mức severity dựa trên user impact và tính đúng đắn.
- Đề xuất chuỗi containment **không làm tăng DB QPS vô hạn** và không phục vụ index g27 dưới g28.
- Chỉ rõ flags/regions tạm bypass, điều kiện làm vậy an toàn, và khi nào phải fail closed.
- Xây timeline đo/checkpoint với nguồn/Redis/application owners.
- Nêu bằng chứng cần để tuyên bố API latency, source QPS và freshness đều phục hồi.
- Nêu ít nhất năm regression tests ngăn sự cố lặp lại.

**Tiêu chí đạt:** câu trả lời phân biệt lỗi cache với lỗi nguồn; không dùng FLUSHALL/tăng retry mù; giới hạn fallback; kiểm tra quyền và source generation; có rollback/cleanup owner và evidence-based exit criteria.

## 41. Kết luận: runbook phải bảo vệ cả nguồn và tính đúng đắn

**Viết hướng dẫn xử lý cache lỗi, điểm nóng và dữ liệu cũ** là một nhiệm vụ vận hành thiết yếu trong **DATA_CACHING**. Một runbook tốt dẫn người trực từ **tác động người dùng** đến **đúng điểm lỗi**, giúp phân biệt Redis timeout/pool wait, memory eviction, hot key/large value, stampede, invalidation lag, Caffeine L1 stale và race khiến loader ghi lại phiên bản cũ.

Khi cache bị lỗi, hãy **giữ deadline, giới hạn retry và source fallback**, phối hợp Redis/DB owners và phục hồi traffic có kiểm soát. Khi có hot spot, đo node/slot/network/payload/loader trước khi nhân bản hay chia nhỏ keys. Khi có stale, so **source commit/version với Redis/L1/search index/CDN**, kiểm tra permission scope và những sự kiện bị mất/đến muộn. Không coi một Redis DEL, PING hay cache HIT nhanh là bằng chứng mọi người dùng đã nhận dữ liệu đúng.

**Caffeine, Redis và Spring Cache** có vai trò khác nhau; cùng tên cache không tạo coherence giữa JVM, TTL không bảo đảm xóa bản cũ sau commit, còn transaction rollback không tự đảo ngược Redis SET. Hãy dùng observability đúng ranh giới, version/generation, after-commit/outbox khi cần, canary, fault injection và runbook cleanup exact-scope để ngăn sự cố lan rộng.

**Một hướng dẫn vận hành cache hiệu quả không chỉ chỉ ra “lệnh cần chạy”, mà còn nói rõ “khi nào tuyệt đối không được chạy”, dữ liệu nào phải được bảo vệ, cách giảm tác động và bằng chứng cần có trước khi tuyên bố hệ thống đã hồi phục.**
